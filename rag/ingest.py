"""Chunk scraped product rows into text, embed each chunk with Ollama, and persist the vector DB.

One chunk per product: title, brand, price, rating and description folded into a short
paragraph, so each embedding represents one whole product rather than a fragment of it.
"""

import sys
from pathlib import Path

import ollama

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scraper"))
from db import get_connection, fetch_all_products  # noqa: E402

from store import save_vector_db  # noqa: E402

EMBEDDING_MODEL = "hf.co/CompendiumLabs/bge-base-en-v1.5-gguf"


def product_to_chunk(product: dict) -> str:
    parts = [
        f"Product: {product.get('title', 'Unknown')}",
        f"Brand: {product.get('brand')}" if product.get("brand") else None,
        f"Category: {product.get('category')}" if product.get("category") else None,
        f"Price: {product.get('price')}" if product.get("price") else None,
        f"Rating: {product.get('rating')} ({product.get('num_ratings')} ratings)"
        if product.get("rating") else None,
        f"Description: {product.get('description')}" if product.get("description") else None,
        f"URL: {product.get('url')}",
    ]
    return "\n".join(p for p in parts if p)


def build_vector_db() -> int:
    conn = get_connection()
    products = fetch_all_products(conn)
    conn.close()

    if not products:
        print("No products found in database. Run the scraper first.")
        return 0

    entries = []
    for i, product in enumerate(products):
        chunk = product_to_chunk(product)
        embedding = ollama.embed(model=EMBEDDING_MODEL, input=chunk)["embeddings"][0]
        entries.append({"chunk": chunk, "embedding": embedding, "url": product.get("url", "")})
        print(f"Embedded {i + 1}/{len(products)}: {product.get('title', '')[:60]}")

    save_vector_db(entries)
    print(f"Saved {len(entries)} embeddings to vector DB.")
    return len(entries)


if __name__ == "__main__":
    build_vector_db()
