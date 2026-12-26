# Flipkart RAG

Scrape products from Flipkart, then ask questions about them in plain English. Answers come from a language model running on your own machine through [Ollama](https://ollama.com), so no API keys or paid services are needed.

The retrieval part is written from scratch: embeddings are stored in a JSON file and compared with cosine similarity, with no vector database or RAG framework.

## How it works

1. **Scrape:** fetches product pages with `requests` and BeautifulSoup, and saves them to SQLite (`data/products.db`).
2. **Ingest:** turns each product into one text chunk, embeds it with Ollama, and saves the result to `data/vector_db.json`.
3. **Ask:** embeds your question, finds the 5 most similar products, and passes them to the language model to write an answer.

## Requirements

- Python 3.10 or newer
- [Ollama](https://ollama.com/download), installed and running
- Internet access for scraping and for downloading the models

## Setup

These commands are for Linux and macOS.

**1. Clone the repo**

```bash
git clone https://github.com/Rahul0880/RAG-Flipkart.git
cd RAG-Flipkart
```

**2. Create a virtual environment and install the dependencies**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

On Windows, activate it with `.venv\Scripts\activate` instead.

**3. Download the models**

```bash
ollama pull hf.co/CompendiumLabs/bge-base-en-v1.5-gguf
ollama pull hf.co/bartowski/Llama-3.2-1B-Instruct-GGUF
```

If Ollama isn't already running, start it with `ollama serve` in another terminal.

**4. Start the app**

```bash
python backend/server.py
```

Open <http://localhost:5000>.

> The server listens on all network interfaces and has no login, so other devices on your network can reach it. To limit it to your own machine, change `host="0.0.0.0"` to `host="127.0.0.1"` in `backend/server.py`.

## Using the app

The repo doesn't include any product data, so scrape some first:

1. Paste a Flipkart link (product, search or category page) and click **Scrape link**.
2. Click **Rebuild knowledge base**. Do this again whenever you scrape more products.
3. Ask a question, such as "Which laptop has the most RAM?"

## Command line

You can also run each step without the web app:

```bash
python scraper/flipkart_scraper.py "laptop" 10   # search keyword, max products
python rag/ingest.py                             # build the knowledge base
python rag/qa.py                                 # ask questions; type 'exit' to quit
```

## API

| Method | Endpoint | JSON body | What it does |
| --- | --- | --- | --- |
| `POST` | `/api/scrape` | `{"url": "...", "limit": 10}` | Scrapes a Flipkart link (`limit` is optional) |
| `POST` | `/api/ingest` | none | Rebuilds the knowledge base |
| `POST` | `/api/ask` | `{"question": "..."}` | Returns an answer and the products it was based on |
| `GET` | `/api/products` | none | Lists the scraped products |

## Project structure

```
backend/server.py             Flask server and API
frontend/                     Web interface (HTML, CSS, JavaScript)
rag/ingest.py                 Builds the embeddings
rag/store.py                  Vector store and similarity search
rag/qa.py                     Retrieval and answer generation
scraper/flipkart_scraper.py   Flipkart scraper
scraper/db.py                 SQLite storage
data/                         Created when you scrape; not in git
```

## Troubleshooting

- **"Ingestion failed" or "Q&A failed":** check that Ollama is running and that `ollama list` shows both models.
- **A `dl.flipkart.com` share link times out:** open it in your browser and paste the full `www.flipkart.com` address instead.
- **No products found:** try a different product, search or category link. The scraper depends on Flipkart's page layout, so it can break if the site changes.
- **Wrong or incomplete answers:** the default model is small. To use a larger one, pull it with Ollama and change `LANGUAGE_MODEL` in `rag/qa.py`.

## Note

This project is for learning and isn't affiliated with Flipkart. Check Flipkart's terms of use before scraping, and keep your request volume low.
