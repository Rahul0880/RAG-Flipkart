"""Free Flipkart scraper using plain requests + BeautifulSoup. No paid service needed.

Strategy:
  1. Fetch a Flipkart search results page and pull product URLs from the
     `div[data-id]` product cards.
  2. Fetch each product page and parse the schema.org Product JSON that Flipkart
     embeds in `window.__INITIAL_STATE__` (reliable: real CSS class names are
     hashed/auto-generated and change often, but this JSON block doesn't).
  3. Normalize and save each product into SQLite.
"""

import json
import re
import sys
import time
from urllib.parse import parse_qs, quote, urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from db import get_connection, upsert_product

BASE_URL = "https://www.flipkart.com"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-IN,en;q=0.9",
}
REQUEST_DELAY_SECONDS = 1.5
PRODUCTS_PER_CATEGORY = 3

session = requests.Session()
session.headers.update(HEADERS)


def is_flipkart_url(url: str) -> bool:
    parsed = urlparse(url)
    host = parsed.hostname or ""
    return parsed.scheme in ("http", "https") and (
        host == "flipkart.com" or host.endswith(".flipkart.com")
    )


def is_product_url(url: str) -> bool:
    return "/p/itm" in url


def extract_listing_product_urls(html: str, limit: int = 10) -> list[str]:
    soup = BeautifulSoup(html, "lxml")
    urls = []
    seen = set()
    for card in soup.select("div[data-id]"):
        a = card.find("a", href=re.compile(r"/p/itm"))
        if not a or not a.get("href"):
            continue
        href = a["href"]
        if href in seen:
            continue
        seen.add(href)
        urls.append(BASE_URL + href if href.startswith("/") else href)
        if len(urls) >= limit:
            break
    return urls


def extract_store_product_urls(html: str, limit: int = 10) -> list[str]:
    """Storefront landing page -> products linked directly, then products from its category lists."""
    soup = BeautifulSoup(html, "lxml")
    links = [urljoin(BASE_URL, a["href"]) for a in soup.select("a[href]")]
    links = list(dict.fromkeys(u for u in links if is_flipkart_url(u)))

    found = {}

    def add(url: str) -> None:
        pid = parse_qs(urlparse(url).query).get("pid", [urlparse(url).path])[0]
        if len(found) < limit:
            found.setdefault(pid, url)

    for url in links:
        if is_product_url(url):
            add(url)

    for url in links:
        if len(found) >= limit:
            break
        if not urlparse(url).path.endswith("/pr"):
            continue
        time.sleep(REQUEST_DELAY_SECONDS)
        try:
            resp = session.get(url, timeout=15)
            resp.raise_for_status()
        except requests.RequestException as e:
            print(f"  Category list failed: {e}")
            continue
        for product_url in extract_listing_product_urls(resp.text, PRODUCTS_PER_CATEGORY):
            add(product_url)

    return list(found.values())


def search_product_urls(keyword: str, limit: int = 10) -> list[str]:
    url = f"{BASE_URL}/search?q={quote(keyword)}"
    resp = session.get(url, timeout=15)
    resp.raise_for_status()
    return extract_listing_product_urls(resp.text, limit)




def extract_initial_state(html: str) -> dict | None:
    match = re.search(r"window\.__INITIAL_STATE__\s*=\s*(\{.*?\});\s*</script>", html, re.S)
    if not match:
        return None
    return json.loads(match.group(1))


def extract_product_schema(state: dict) -> dict | None:
    try:
        schemas = state["multiWidgetState"]["pageDataResponse"]["seoData"]["schema"]
    except (KeyError, TypeError):
        return None
    for schema in schemas:
        if schema.get("offers"):
            return schema
    return None


def fetch_product(url: str) -> dict | None:
    resp = session.get(url, timeout=15)
    resp.raise_for_status()
    return parse_product(resp.text, resp.url)


def parse_product(html: str, url: str) -> dict | None:
    state = extract_initial_state(html)
    if not state:
        return None
    schema = extract_product_schema(state)
    if not schema:
        return None

    offers = schema.get("offers", {})
    rating = schema.get("aggregateRating", {})
    brand = schema.get("brand", {})
    reviews = [
        f"{r.get('reviewRating', {}).get('ratingValue', '?')}/5 - {r.get('name', '')}: {r.get('reviewBody', '')}"
        for r in schema.get("review", [])[:5]
    ]

    return {
        "url": url,
        "title": schema.get("name", ""),
        "brand": brand.get("name", "") if isinstance(brand, dict) else "",
        "category": schema.get("category", ""),
        "price": offers.get("price", ""),
        "original_price": "",
        "discount": "",
        "rating": rating.get("ratingValue", ""),
        "num_ratings": rating.get("ratingCount", ""),
        "description": schema.get("description", ""),
        "specifications": {"sample_reviews": reviews},
    }


def scrape_keyword(keyword: str, limit: int = 10) -> int:
    print(f"Searching Flipkart for '{keyword}' (limit {limit})...")
    urls = search_product_urls(keyword, limit)
    return _fetch_and_save(urls)


def scrape_url(url: str, limit: int = 10) -> list[dict]:
    """Scrape any pasted Flipkart link: a single product page, or a search/category
    listing page (scrapes up to `limit` products found on it). Returns the saved
    product dicts (empty list if nothing could be scraped)."""
    resp = session.get(url, timeout=15)
    resp.raise_for_status()
    if not is_flipkart_url(resp.url):
        raise ValueError(f"link redirected outside Flipkart to {urlparse(resp.url).hostname}")

    # Classify by the final URL: dl.flipkart.com share links hide the page type until redirected.
    if not is_product_url(resp.url):
        product_urls = extract_listing_product_urls(resp.text, limit)
        if product_urls:
            return _fetch_and_save(product_urls, return_products=True)

    product = parse_product(resp.text, resp.url)
    if not product:
        if is_product_url(resp.url):
            return []
        return _fetch_and_save(extract_store_product_urls(resp.text, limit), return_products=True)
    conn = get_connection()
    upsert_product(conn, product)
    conn.close()
    return [product]


def _fetch_and_save(urls: list[str], return_products: bool = False):
    conn = get_connection()
    saved = 0
    products = []
    for i, url in enumerate(urls):
        try:
            product = fetch_product(url)
            if product:
                upsert_product(conn, product)
                saved += 1
                products.append(product)
                print(f"  [{i + 1}/{len(urls)}] Saved: {product['title'][:70]}")
            else:
                print(f"  [{i + 1}/{len(urls)}] Skipped (no schema found): {url[:80]}")
        except requests.RequestException as e:
            print(f"  [{i + 1}/{len(urls)}] Request failed: {e}")
        time.sleep(REQUEST_DELAY_SECONDS)

    conn.close()
    print(f"Saved {saved} products.")
    return products if return_products else saved


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python flipkart_scraper.py <keyword> [limit]")
        sys.exit(1)

    keyword = sys.argv[1]
    limit = int(sys.argv[2]) if len(sys.argv) > 2 else 10
    scrape_keyword(keyword, limit)
