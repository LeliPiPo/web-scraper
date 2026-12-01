"""Generation step: condition a generator on the query x plus each retrieved passage z.

Lewis et al.: p(y|x) ~ sum_{z in top-k} p_eta(z|x) * p_theta(y|x,z)   (RAG-Sequence)
The paper marginalises over z inside a fine-tuned BART. Here the generator is a frozen,
off-the-shelf LLM, so we only do the 'retrieve -> condition' part (no joint training, no marginalisation yet).
"""

PROMPT = """Answer the question using ONLY the passages below. If they don't contain the answer, say so.
Cite passages like [1], [2].

{context}

Question: {question}
Answer:"""


def build_prompt(question, passages):
    context = "\n\n".join(f"[{i}] ({p['title']} - {p['url']})\n{p['text']}" for i, p in enumerate(passages, 1))
    return PROMPT.format(context=context, question=question)


def generate(prompt):
    """TODO: wire up a real generator (e.g. Anthropic API or a local model)."""
    raise NotImplementedError


def answer(retriever, question, k=5):
    passages = retriever.retrieve(question, k)
    prompt = build_prompt(question, passages)
    try:
        return generate(prompt), passages
    except NotImplementedError:
        return "[generator not wired up yet - showing retrieval prompt]\n\n" + prompt, passages
