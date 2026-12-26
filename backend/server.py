"""Flask backend: serves the frontend and exposes scrape / ingest / ask as JSON APIs."""

import sys
from pathlib import Path

import requests
from flask import Flask, jsonify, request, send_from_directory

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scraper"))
sys.path.insert(0, str(ROOT / "rag"))

from db import fetch_all_products, get_connection  # noqa: E402
from flipkart_scraper import is_flipkart_url, scrape_url  # noqa: E402
from ingest import build_vector_db  # noqa: E402
from qa import get_answer  # noqa: E402

app = Flask(__name__, static_folder=str(ROOT / "frontend"), static_url_path="")


@app.get("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.post("/api/scrape")
def api_scrape():
    data = request.get_json(force=True) or {}
    url = (data.get("url") or "").strip()
    limit = int(data.get("limit", 10))

    if not url:
        return jsonify({"error": "No URL provided."}), 400
    if not is_flipkart_url(url):
        return jsonify({"error": "That doesn't look like a flipkart.com link."}), 400

    try:
        products = scrape_url(url, limit=limit)
    except requests.Timeout:
        return jsonify({"error": (
            "Flipkart didn't respond in time. If this is a dl.flipkart.com share link, open it in "
            "your browser, copy the full www.flipkart.com address, and paste that here instead."
        )}), 504
    except Exception as e:  # noqa: BLE001
        return jsonify({"error": f"Scraping failed: {e}"}), 500

    if not products:
        return jsonify({"error": "No products found on that page. Try a product, search or category link."}), 422

    return jsonify({
        "scraped": len(products),
        "products": [{"title": p["title"], "price": p["price"], "url": p["url"]} for p in products],
    })


@app.post("/api/ingest")
def api_ingest():
    try:
        count = build_vector_db()
    except Exception as e:  # noqa: BLE001
        return jsonify({"error": f"Ingestion failed: {e}"}), 500
    return jsonify({"embedded": count})


@app.post("/api/ask")
def api_ask():
    data = request.get_json(force=True) or {}
    query = (data.get("question") or "").strip()
    if not query:
        return jsonify({"error": "No question provided."}), 400

    try:
        result = get_answer(query)
    except Exception as e:  # noqa: BLE001
        return jsonify({"error": f"Q&A failed: {e}"}), 500
    return jsonify(result)


@app.get("/api/products")
def api_products():
    conn = get_connection()
    products = fetch_all_products(conn)
    conn.close()
    return jsonify({"products": products})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
