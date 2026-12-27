# Mashina.kg Catalog API Scraper

[![Python](https://img.shields.io/badge/python-%233670A0.svg?style=for-the-badge&logo=python&logoColor=ffdd54)](https://www.python.org/)
[![Requests](https://img.shields.io/badge/Requests-2CA5E0?style=for-the-badge&logo=python&logoColor=white)](https://requests.readthedocs.io/en/latest/)
[![SQLite](https://img.shields.io/badge/sqlite-%2307405e.svg?style=for-the-badge&logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![OpenPyXL](https://img.shields.io/badge/OpenPyXL-Excel-217346?style=for-the-badge&logo=microsoft-excel&logoColor=white)](https://openpyxl.readthedocs.io/en/stable/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=for-the-badge)](LICENSE)

A fast, resilient Python scraper for extracting vehicle listings from **[mashina.kg](https://mashina.kg)** via direct requests to its internal JSON API (`requests.Session`), eliminating the overhead of headless browser automation.

## Key Features

- **Direct JSON API Extraction:** Collects clean, normalized vehicle attributes straight from backend endpoints without browser rendering overhead.
- **Incremental SQLite Storage & Checkpoints:** Persists records with `id`-based upsert deduplication and per-category page checkpoints, allowing interrupted runs to resume seamlessly.
- **Network & Proxy Resilience:** Maintains persistent HTTP sessions with custom headers, randomized request delays, HTTP/SOCKS5 proxy support, immediate `403` detection, and automatic retries for transient errors (`429`, `500`, `502`, `503`, `504`).
- **Dual Logging:** Streams real-time progress to both the console and `output/scraper.log` for unattended runs.
- **Multi-Format Export:** Outputs category-filtered datasets to SQLite (`.db`), UTF-8 BOM `.csv`, and styled `.xlsx` workbooks inside `output/`.

## Technologies

- **Python 3.11+**
- **Requests** — session persistence, proxy routing, pagination, and retry backoff
- **SQLite3** — relational storage, automatic schema migration, atomic checkpoints, and deduplication
- **OpenPyXL** — automated formatting and `write_only` streaming for large Excel deliverables
- **Unittest** — unit tests for data normalization and edge-case JSON payloads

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
| `url` | `str` | Direct link to the listing page | `https://mashina.kg...` |
| `scraped_at` | `str` | UTC extraction timestamp (ISO 8601) | `2026-12-27T14:05:12Z` |

## Project Structure

```text
mashina-kg-api-scraper/
├── assets/
│   └── excel_preview.png   # Sample screenshot of formatted spreadsheet
├── src/
│   ├── __init__.py         # Marks src as a Python package
│   ├── config.py           # Centralized URLs, headers, timeouts, and retry settings
│   ├── client.py           # HTTP session, proxy support, custom headers, and retry backoff
│   ├── parser.py           # Raw JSON normalization into structured dicts
│   ├── storage.py          # SQLite persistence, auto-migration, checkpoints, and deduplication
│   └── exporter.py         # Export routines for CSV and styled XLSX files
├── tests/
│   ├── __init__.py         # Enables unittest test discovery
│   └── test_parser.py      # Unit tests for parser normalization and missing fields
├── output/                 # Auto-created directory for DB, logs, and exports (gitignored)
├── main.py                 # CLI entry point with argument parsing and dual logging
├── requirements.txt        # Python package dependencies
├── LICENSE                 # MIT License
└── README.md               # Project overview and usage guide
```

## Console Output

```text
2026-12-27 14:05:10 | INFO | Checkpoint found (category 1): resuming from page 2 (50 unique cars already in DB).
2026-12-27 14:05:12 | INFO | Page 2/1071 | Saved batch: 50 | Unique in DB (cat 1): 100 (total on site: 53512)
2026-12-27 14:05:15 | INFO | Page 3/1071 | Saved batch: 50 | Unique in DB (cat 1): 150 (total on site: 53512)
2026-12-27 14:05:16 | INFO | Done! Exported 150 unique records for category 1 to 'output/' (CSV and XLSX).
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
   # For Windows:
   ```bash
   .venv\Scripts\activate
    ```
   # For macOS/Linux:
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
- `--output-dir` — custom directory path for saving SQLite DB, logs, and exported CSV/XLSX files (default: `output/`).
- `--reset` — clears saved SQLite checkpoint state for the selected category to restart from page 1.
- `--purge` — deletes all previously saved listings for the selected category from SQLite before scraping (implies `--reset`).

## Disclaimer

This project was created strictly for educational and portfolio demonstration purposes. The author assumes no responsibility for any misuse of the code or violation of third-party website policies. Before running the scraper, ensure that your actions comply with the target website's Terms of Service and do not place excessive load on its servers.
