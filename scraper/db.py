"""SQLite storage for scraped Flipkart product data."""

import json
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "products.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    url TEXT UNIQUE NOT NULL,
    title TEXT,
    brand TEXT,
    category TEXT,
    price TEXT,
    original_price TEXT,
    discount TEXT,
    rating TEXT,
    num_ratings TEXT,
    description TEXT,
    specifications TEXT,
    raw_json TEXT,
    scraped_at TEXT DEFAULT CURRENT_TIMESTAMP
);
"""


def get_connection() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute(SCHEMA)
    return conn


def upsert_product(conn: sqlite3.Connection, product: dict) -> None:
    conn.execute(
        """
        INSERT INTO products (url, title, brand, category, price, original_price,
                               discount, rating, num_ratings, description, specifications, raw_json)
        VALUES (:url, :title, :brand, :category, :price, :original_price,
                :discount, :rating, :num_ratings, :description, :specifications, :raw_json)
        ON CONFLICT(url) DO UPDATE SET
            title=excluded.title,
            brand=excluded.brand,
            category=excluded.category,
            price=excluded.price,
            original_price=excluded.original_price,
            discount=excluded.discount,
            rating=excluded.rating,
            num_ratings=excluded.num_ratings,
            description=excluded.description,
            specifications=excluded.specifications,
            raw_json=excluded.raw_json,
            scraped_at=CURRENT_TIMESTAMP
        """,
        {
            "url": product.get("url", ""),
            "title": product.get("title", ""),
            "brand": product.get("brand", ""),
            "category": product.get("category", ""),
            "price": product.get("price", ""),
            "original_price": product.get("original_price", ""),
            "discount": product.get("discount", ""),
            "rating": product.get("rating", ""),
            "num_ratings": product.get("num_ratings", ""),
            "description": product.get("description", ""),
            "specifications": json.dumps(product.get("specifications", {})),
            "raw_json": json.dumps(product),
        },
    )
    conn.commit()


def fetch_all_products(conn: sqlite3.Connection) -> list[dict]:
    cur = conn.execute(
        "SELECT url, title, brand, category, price, original_price, discount, "
        "rating, num_ratings, description, specifications FROM products"
    )
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, row)) for row in cur.fetchall()]
