"""Chunking + BM25 retrieval over SQLite.

Lewis et al. (2020) split Wikipedia into disjoint 100-word passages and retrieve
the top-k with a dense retriever (DPR). Here: same chunking, BM25 as a sparse baseline.
The Retriever interface is deliberately tiny so a dense version can replace it later.
"""
import math
import re
from collections import Counter

CHUNK_WORDS = 100
TOKEN = re.compile(r"[a-z0-9]+")


def tokenize(text):
    return TOKEN.findall(text.lower())


def build_chunks(conn):
    """(Re)build disjoint ~100-word chunks for any document not yet chunked."""
    docs = conn.execute(
        "SELECT id, text FROM documents WHERE id NOT IN (SELECT DISTINCT doc_id FROM chunks)"
    ).fetchall()
    n = 0
    for d in docs:
        words = d["text"].split()
        for i in range(0, len(words), CHUNK_WORDS):
            conn.execute(
                "INSERT INTO chunks (doc_id, idx, text) VALUES (?,?,?)",
                (d["id"], i // CHUNK_WORDS, " ".join(words[i:i + CHUNK_WORDS])),
            )
            n += 1
    conn.commit()
    return n


class BM25Retriever:
    """Non-parametric memory: p(z|x) is approximated by a normalised BM25 score over chunks."""

    def __init__(self, conn, k1=1.5, b=0.75):
        self.k1, self.b = k1, b
        rows = conn.execute(
            "SELECT c.id, c.text, d.url, d.title FROM chunks c JOIN documents d ON d.id = c.doc_id"
        ).fetchall()
        self.rows = rows
        self.tfs = [Counter(tokenize(r["text"])) for r in rows]
        self.lens = [sum(tf.values()) for tf in self.tfs]
        self.avg_len = (sum(self.lens) / len(self.lens)) if self.lens else 0
        df = Counter()
        for tf in self.tfs:
            df.update(tf.keys())
        n = len(rows)
        self.idf = {t: math.log(1 + (n - c + 0.5) / (c + 0.5)) for t, c in df.items()}

    def retrieve(self, query, k=5):
        q = tokenize(query)
        scored = []
        for i, tf in enumerate(self.tfs):
            s = 0.0
            for t in q:
                if t in tf:
                    f = tf[t]
                    s += self.idf[t] * f * (self.k1 + 1) / (
                        f + self.k1 * (1 - self.b + self.b * self.lens[i] / self.avg_len))
            if s > 0:
                scored.append((s, i))
        scored.sort(reverse=True)
        top = scored[:k]
        total = sum(s for s, _ in top) or 1.0
        return [
            {"score": s, "p_z_given_x": s / total,
             "text": self.rows[i]["text"], "url": self.rows[i]["url"], "title": self.rows[i]["title"]}
            for s, i in top
        ]
