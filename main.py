"""CLI:  python main.py crawl | index | ask "your question" """
import argparse

import db
from crawler import crawl
from index import build_chunks, BM25Retriever
from rag import answer


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("crawl")
    c.add_argument("--seeds", default="seeds.txt")
    c.add_argument("--max-pages", type=int, default=50)
    c.add_argument("--max-depth", type=int, default=2)
    c.add_argument("--delay", type=float, default=2.0)
    sub.add_parser("index")
    a = sub.add_parser("ask")
    a.add_argument("question")
    a.add_argument("-k", type=int, default=5)
    args = ap.parse_args()

    conn = db.connect()
    if args.cmd == "crawl":
        seeds = [l.strip() for l in open(args.seeds) if l.strip() and not l.startswith("#")]
        crawl(conn, seeds, args.max_pages, args.max_depth, args.delay)
    elif args.cmd == "index":
        print(f"created {build_chunks(conn)} new chunks")
    elif args.cmd == "ask":
        text, _ = answer(BM25Retriever(conn), args.question, args.k)
        print(text)


if __name__ == "__main__":
    main()
