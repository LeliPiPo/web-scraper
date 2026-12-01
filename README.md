# Economics Web Crawler with RAG (work in progress)

**Goal:** answer questions about monetary policy (e.g. *"How did the ECB's guidance on rates change between 2022 and 2024?"*) using
**cited passages from primary sources** (central bank publications) instead of a language model's memory alone.

This is a hands-on way to learn retrieval-augmented generation (Lewis et al., 2020, *Retrieval-Augmented Generation for
Knowledge-Intensive NLP Tasks*) by building the pipeline end to end.

## The idea from the paper

Lewis et al. combine two memories:

- **Parametric memory**: a seq2seq generator (BART) whose weights store knowledge from pre-training.
- **Non-parametric memory**: a dense index of Wikipedia (split into disjoint 100-word passages) queried by a retriever (DPR).

For a query *x*, the retriever returns the top-k passages *z*, and the generator produces *y* conditioned on both.
In RAG-Sequence this is marginalised over the retrieved passages:

    p(y|x) ≈ Σ_{z ∈ top-k} p_η(z|x) · p_θ(y|x, z)

The motivation is that the non-parametric memory can be **inspected and updated** (swap the index, not retrain the model) and
reduces hallucination on knowledge-intensive tasks. That matters for economics, where facts change with every policy meeting.

## How this project maps to the paper

| Paper | This project (current) | Planned |
|---|---|---|
| Wikipedia corpus | Central bank pages, collected by `crawler.py` | Add PDFs (statements, minutes, working papers) |
| 100-word disjoint passages | Same chunking (`index.build_chunks`) | Test overlap and sentence-aware splits |
| Dense retriever (DPR, bi-encoder + MIPS) | **BM25** sparse baseline (`index.BM25Retriever`) | Sentence-embedding retriever + FAISS; compare against BM25 |
| p_η(z\|x) over top-k | Normalised BM25 scores (a rough stand-in) | Softmax over dense similarity |
| BART generator, fine-tuned end-to-end | Frozen LLM, prompt-conditioned (`rag.py`) | Wire up generator |
| Marginalise over z (RAG-Sequence / RAG-Token) | Not yet: passages are concatenated into one prompt | Generate per passage and marginalise, or rerank |

Honest differences: no joint training of retriever and generator, and sparse rather than dense retrieval for now.

## Crawler design

- `robots.txt` honoured per host (unreachable robots.txt = don't crawl; honours `Crawl-delay` if set)
- Per-host throttling (default 2s floor), identifying User-Agent
- Duplicate handling at two levels: normalised URL (frontier) and SHA-256 of page text (documents)
- SQLite-backed frontier, so a crawl can be stopped and resumed
- Scoped to the seed domains, with depth and page limits

## Run it

    pip install -r requirements.txt
    # edit USER_AGENT in crawler.py (add your contact) and seeds in seeds.txt
    python main.py crawl --max-pages 30
    python main.py index
    python main.py ask "What did the Fed say about inflation expectations?"

## Roadmap

- [x] Polite crawler -> SQLite
- [x] 100-word chunking + BM25 retrieval
- [x] Prompt assembly with passage citations
- [ ] Plug in a generator (`rag.generate`)
- [ ] PDF ingestion
- [ ] Dense retriever + FAISS; BM25 vs dense comparison
- [ ] Evaluation: ~30 hand-written questions with known source passages, measure retrieval recall@k
- [ ] Store publication date and institution as metadata; filter retrieval by date range
- [ ] RAG-Sequence-style marginalisation or a reranker
