# Mashina.kg Catalog API Scraper

[![Python](https://img.shields.io/badge/python-%233670A0.svg?style=for-the-badge&logo=python&logoColor=ffdd54)](https://www.python.org/)
[![Requests](https://img.shields.io/badge/Requests-2CA5E0?style=for-the-badge&logo=python&logoColor=white)](https://requests.readthedocs.io/en/latest/)
[![SQLite](https://img.shields.io/badge/sqlite-%2307405e.svg?style=for-the-badge&logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![OpenPyXL](https://img.shields.io/badge/OpenPyXL-Excel-217346?style=for-the-badge&logo=microsoft-excel&logoColor=white)](https://openpyxl.readthedocs.io/en/stable/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=for-the-badge)](LICENSE)

A fast, resilient Python scraper for extracting vehicle listings from **[mashina.kg](https://mashina.kg)** via direct requests to its internal JSON API (`requests.Session`), eliminating the overhead of headless browser automation. Built with a modular, schema-driven architecture for rapid adaptation to custom API extraction workflows.

## Key Features

- **Direct JSON API Extraction:** Collects clean, normalized vehicle attributes straight from backend endpoints (`GET`/`POST`) without browser rendering overhead.
- **Schema-Driven SQLite Storage & Checkpoints:** Dynamically builds tables, indexes, and automatic migrations from `ITEMS_SCHEMA` (`src/config.py`) with `id`-based upsert deduplication and per-category checkpoints.
- **Network & Proxy Resilience:** Maintains persistent HTTP sessions with custom headers, randomized request delays, HTTP/SOCKS5 proxy rotation, immediate `403` detection, and automatic retries for transient errors (`429`, `500`, `502`, `503`, `504`).
- **Dual Logging:** Streams real-time progress to both the console and `output/scraper.log` for unattended runs.
- **Multi-Format Fail-Safe Export:** Outputs category-filtered datasets to SQLite (`.db`), UTF-8 BOM `.csv`, styled `.xlsx`, `.json`, and `.jsonl` inside `output/`—even if a run is interrupted mid-scrape.

## Technologies

- **Python 3.11+**
- **Requests (`requests[socks]`)** — session persistence, HTTP/SOCKS5 proxy routing, pagination, and retry backoff
- **SQLite3** — relational storage, dynamic schema migration, indexed filtering, atomic checkpoints, and deduplication
- **OpenPyXL** — automated single-pass formatting and `write_only` streaming for large Excel deliverables
- **Unittest** — unit and integration tests for data normalization, edge-case JSON payloads, and SQLite storage

## Output Data Schema

| Column | Type | Description | Example |
| :--- | :--- | :--- | :--- |
| `id` | `int` | Unique listing identifier | `1234567` |
| `category_id` | `int` | Vehicle category ID (`1` = passenger cars) | `1` |
| `brand` | `str` | Normalized vehicle make | `BMW`, `Mercedes-Benz` |
| `model` | `str` | Vehicle model name | `X5` |
| `year` | `int \| null` | Production year | `2020` |
| `title` | `str` | Original listing title | `BMW X5 2020` |
| `price` | `float \| null` | Numeric listing price | `35000.0` |
| `currency` | `str` | Price currency code | `USD`, `KGS` |
| `mileage_km` | `int \| null` | Vehicle mileage in kilometers | `85000` |
| `engine_volume` | `float \| null` | Engine displacement in liters (`null` for EVs) | `3.0` |
| `battery_kwh` | `float \| null` | Battery capacity in kWh (electric vehicles) | `77.4` |
| `transmission` | `str` | Gearbox / transmission type | `Automatic` |
| `body_type` | `str` | Vehicle body style | `SUV` |
| `city` | `str` | Listing location city | `Bishkek` |
| `url` | `str` | Direct link to the listing page | `https://mashina.kg...` |
| `scraped_at` | `str` | UTC extraction timestamp (ISO 8601) | `2026-12-27T14:05:12Z` |


## Project Structure

```text
mashina-kg-api-scraper/
├── assets/
│   └── excel_preview.png   # Sample screenshot of formatted spreadsheet
├── src/
│   ├── __init__.py         # Marks src as a Python package
│   ├── config.py           # Centralized URLs, DB schema, query params, and export styles
│   ├── client.py           # HTTP session, proxy rotation, custom headers, and retry backoff
│   ├── parser.py           # Raw JSON normalization into structured dicts
│   ├── storage.py          # Dynamic SQLite persistence, indexing, checkpoints, and deduplication
│   └── exporter.py         # Export routines for CSV, styled XLSX, JSON, and JSONL files
├── tests/
│   ├── __init__.py         # Enables unittest test discovery
│   ├── test_client.py      # Unit tests for HTTP session, proxy rotation, and retries
│   ├── test_exporter.py    # Unit tests for CSV, styled/streaming XLSX, JSON, and JSONL
│   ├── test_main.py        # Unit tests for CLI args, checkpoints, exports, and exit codes
│   ├── test_parser.py      # Unit tests for parser normalization and missing fields
│   └── test_storage.py     # Unit tests for dynamic SQLite schema, upserts, and checkpoints
├── output/                 # Auto-created directory for DB, logs, and exports (gitignored)
├── main.py                 # CLI entry point with argument parsing and fail-safe export
├── requirements.txt        # Python package dependencies
├── LICENSE                 # MIT License
└── README.md               # Project overview and usage guide
```

## Console Output

```text
2027-01-01 17:14:08 | INFO | Checkpoint reset for category 1. Starting from page 1.
2027-01-01 17:14:08 | INFO | Page 1/1058 | Saved batch: 50 | Unique in DB (cat 1): 50 (total on site: 52864)
2027-01-01 17:14:10 | INFO | Page 2/1058 | Saved batch: 50 | Unique in DB (cat 1): 100 (total on site: 52864)
2027-01-01 17:14:12 | INFO | Page 3/1058 | Saved batch: 50 | Unique in DB (cat 1): 150 (total on site: 52864)
2027-01-01 17:14:13 | INFO | Export complete: 150 unique records for category 1 saved to 'output/' (CSV, XLSX).
```

## Example Output

![Styled Excel Output](assets/excel_preview.png)

## How to Run

1. Clone the repository and navigate to the project folder:
   ```bash
   git clone https://github.com/Tvinny-sun/mashina-kg-api-scraper
   cd mashina-kg-api-scraper
   ```
2. Create and activate a virtual environment:
   ```bash
   python -m venv .venv
   ```
   For Windows:
   ```bash
   .venv\Scripts\activate
   ```
   For macOS/Linux:
   ```bash
   source .venv/bin/activate
   ```
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Run the scraper (database, logs, and exported files will be saved in `output/`):
   ```bash
   python main.py
   ```
5. Run unit tests:
   ```bash
   python -m unittest discover -s tests
   ```

### Supported CLI Arguments

- `--start-page` — page number to begin scraping from (overrides saved checkpoint).
- `--max-pages` — maximum number of pages to fetch during the current run.
- `--size` — number of listings requested per API page (default: `50`).
- `--category-id` — numeric category identifier on the target platform (default: `1`).
- `--delay` — base delay in seconds between API requests (default: `1.1`).
- `--proxy` — optional HTTP/SOCKS5 proxy URL or comma-separated list for rotation (e.g. `http://p1:8080,http://p2:8080`).
- `--output-dir` — custom directory path for saving SQLite DB, logs, and exported files (default: `output/`).
- `--formats` — output export formats: `csv`, `xlsx`, `json`, `jsonl` (default: `csv xlsx`).
- `--stop-on-existing` — starts from page 1, updates existing records (e.g., prices), and stops early once a full page of already-saved listings is reached without overwriting the full-pass checkpoint.
- `--reset` — clears saved SQLite checkpoint state for the selected category to restart from page 1.
- `--purge` — deletes all previously saved listings for the selected category from SQLite before scraping (implies `--reset`) and removes stale export files if no new records are found.

## Disclaimer

This project was created strictly for educational and portfolio demonstration purposes. The author assumes no responsibility for any misuse of the code or violation of third-party website policies. Before running the scraper, ensure that your actions comply with the target website's Terms of Service and do not place excessive load on its servers.
