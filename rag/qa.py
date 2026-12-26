"""Retrieve relevant product chunks and generate an answer with Ollama. CLI Q&A loop."""

import ollama

from store import load_vector_db, retrieve

EMBEDDING_MODEL = "hf.co/CompendiumLabs/bge-base-en-v1.5-gguf"
LANGUAGE_MODEL = "hf.co/bartowski/Llama-3.2-1B-Instruct-GGUF"


def build_instruction_prompt(retrieved: list[dict]) -> str:
    context = "\n\n".join(f"- {entry['chunk']}" for entry in retrieved)
    return (
        "You are a helpful shopping assistant for Flipkart product data.\n"
        "Use only the following product information to answer the question. "
        "Don't make up prices, ratings or specifications that aren't given below. "
        "If the context doesn't contain the answer, say so.\n\n"
        f"{context}\n"
    )


def get_answer(query: str, top_n: int = 5) -> dict:
    """Non-streaming, structured version for API use: returns the full answer text
    plus the retrieved products, instead of printing a live stream to stdout."""
    entries = load_vector_db()
    if not entries:
        return {"answer": "No products in the knowledge base yet. Scrape some first.", "retrieved": []}

    query_embedding = ollama.embed(model=EMBEDDING_MODEL, input=query)["embeddings"][0]
    retrieved = retrieve(query_embedding, entries, top_n=top_n)

    response = ollama.chat(
        model=LANGUAGE_MODEL,
        messages=[
            {"role": "system", "content": build_instruction_prompt(retrieved)},
            {"role": "user", "content": query},
        ],
        stream=False,
    )

    return {
        "answer": response["message"]["content"],
        "retrieved": [
            {
                "title": entry["chunk"].splitlines()[0].replace("Product: ", ""),
                "similarity": round(entry["similarity"], 3),
                "url": entry.get("url", ""),
            }
            for entry in retrieved
        ],
    }


def answer(query: str, top_n: int = 5) -> None:
    entries = load_vector_db()
    if not entries:
        print("Vector DB is empty. Run ingest.py after scraping some products first.")
        return

    query_embedding = ollama.embed(model=EMBEDDING_MODEL, input=query)["embeddings"][0]
    retrieved = retrieve(query_embedding, entries, top_n=top_n)

    print("\nRetrieved products:")
    for entry in retrieved:
        title_line = entry["chunk"].splitlines()[0]
        print(f"  (similarity: {entry['similarity']:.2f}) {title_line}")

    stream = ollama.chat(
        model=LANGUAGE_MODEL,
        messages=[
            {"role": "system", "content": build_instruction_prompt(retrieved)},
            {"role": "user", "content": query},
        ],
        stream=True,
    )

    print("\nAnswer:")
    for part in stream:
        print(part["message"]["content"], end="", flush=True)
    print()


if __name__ == "__main__":
    print("Flipkart RAG Q&A. Type 'exit' to quit.")
    while True:
        query = input("\nAsk a question: ").strip()
        if query.lower() in ("exit", "quit"):
            break
        if query:
            answer(query)
