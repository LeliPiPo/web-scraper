"""A polite crawler: robots.txt compliance, per-host throttling, URL + content dedupe."""
import hashlib
import time
from datetime import datetime, timezone
from urllib.parse import urljoin, urlparse, urlunparse, parse_qsl, urlencode
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup

USER_AGENT = "EconRAGBot/0.1 (learning project; contact: you@example.com)"  # TODO: your real contact
DEFAULT_DELAY = 2.0   # seconds between requests to the same host (floor)
TIMEOUT = 15


def normalise(url: str) -> str:
    """Canonical form so the same page isn't queued twice (drop fragment, sort query, lowercase host)."""
    p = urlparse(url)
    query = urlencode(sorted(parse_qsl(p.query)))
    path = p.path or "/"
    return urlunparse((p.scheme, p.netloc.lower(), path, "", query, ""))


class PoliteFetcher:
    def __init__(self, delay=DEFAULT_DELAY):
        self.delay = delay
        self._robots = {}      # host -> RobotFileParser (None = couldn't load, treated as allow-all)
        self._last_hit = {}    # host -> timestamp of last request
        self.session = requests.Session()
        self.session.headers["User-Agent"] = USER_AGENT

    def _robots_for(self, url):
        p = urlparse(url)
        host = f"{p.scheme}://{p.netloc}"
        if host not in self._robots:
            rp = RobotFileParser()
            try:
                resp = self.session.get(f"{host}/robots.txt", timeout=TIMEOUT)
                if resp.status_code == 200:
                    rp.parse(resp.text.splitlines())
                elif resp.status_code in (401, 403):
                    rp.disallow_all = True      # be conservative
                else:
                    rp.allow_all = True         # no robots.txt -> allowed
            except requests.RequestException:
                rp.disallow_all = True          # can't verify -> don't crawl
            self._robots[host] = rp
        return self._robots[host]

    def allowed(self, url):
        return self._robots_for(url).can_fetch(USER_AGENT, url)

    def _throttle(self, url):
        host = urlparse(url).netloc
        crawl_delay = self._robots_for(url).crawl_delay(USER_AGENT) or 0
        wait = max(self.delay, crawl_delay) - (time.time() - self._last_hit.get(host, 0))
        if wait > 0:
            time.sleep(wait)
        self._last_hit[host] = time.time()

    def get(self, url):
        self._throttle(url)
        return self.session.get(url, timeout=TIMEOUT)


def extract(html: str, base_url: str):
    """Return (title, clean_text, outgoing_links)."""
    soup = BeautifulSoup(html, "html.parser")
    links = [normalise(urljoin(base_url, a["href"])) for a in soup.find_all("a", href=True)]
    for tag in soup(["script", "style", "nav", "footer", "header", "aside", "form"]):
        tag.decompose()
    title = soup.title.get_text(strip=True) if soup.title else ""
    text = " ".join(soup.get_text(separator=" ").split())
    return title, text, links


def crawl(conn, seeds, max_pages=50, max_depth=2, delay=DEFAULT_DELAY):
    fetcher = PoliteFetcher(delay)
    allowed_domains = {urlparse(s).netloc.lower() for s in seeds}

    for s in seeds:
        conn.execute("INSERT OR IGNORE INTO frontier (url, depth) VALUES (?, 0)", (normalise(s),))
    conn.commit()

    fetched = 0
    while fetched < max_pages:
        row = conn.execute(
            "SELECT url, depth FROM frontier WHERE status='pending' ORDER BY depth, rowid LIMIT 1"
        ).fetchone()
        if row is None:
            break
        url, depth = row["url"], row["depth"]

        def mark(status):
            conn.execute("UPDATE frontier SET status=? WHERE url=?", (status, url))
            conn.commit()

        if not fetcher.allowed(url):
            print(f"[robots] blocked  {url}")
            mark("blocked")
            continue
        try:
            resp = fetcher.get(url)
        except requests.RequestException as e:
            print(f"[error]  {url}: {e}")
            mark("error")
            continue
        if resp.status_code != 200 or "text/html" not in resp.headers.get("Content-Type", ""):
            mark("skipped")   # TODO: PDFs (a lot of central bank content lives there)
            continue

        title, text, links = extract(resp.text, url)
        content_hash = hashlib.sha256(text.encode()).hexdigest()
        try:
            conn.execute(
                "INSERT INTO documents (url, domain, title, text, content_hash, fetched_at) VALUES (?,?,?,?,?,?)",
                (url, urlparse(url).netloc, title, text, content_hash,
                 datetime.now(timezone.utc).isoformat()),
            )
            fetched += 1
            print(f"[saved]  ({fetched}/{max_pages}) {title[:60]!r} {url}")
        except Exception:   # sqlite3.IntegrityError -> duplicate content
            print(f"[dupe]   {url}")
        mark("done")

        if depth < max_depth:
            for link in links:
                if urlparse(link).netloc.lower() in allowed_domains and link.startswith("http"):
                    conn.execute("INSERT OR IGNORE INTO frontier (url, depth) VALUES (?, ?)", (link, depth + 1))
            conn.commit()
