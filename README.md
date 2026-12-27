# Mashina.kg Catalog API Scraper

[![Python](https://img.shields.io/badge/python-%233670A0.svg?style=for-the-badge&logo=python&logoColor=ffdd54)](https://www.python.org/)
[![Requests](https://img.shields.io/badge/Requests-2CA5E0?style=for-the-badge&logo=python&logoColor=white)](https://requests.readthedocs.io/en/latest/)
[![OpenPyXL](https://img.shields.io/badge/OpenPyXL-Excel-217346?style=for-the-badge&logo=microsoft-excel&logoColor=white)](https://openpyxl.readthedocs.io/en/stable/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=for-the-badge)](LICENSE)

A fast, resilient Python scraper for extracting vehicle listings from **mashina.kg** via direct requests to its internal JSON API (`requests.Session`), eliminating the overhead of headless browser automation.

## Key Features

- **Direct JSON API Extraction:** Collects clean vehicle attributes (make, model, production year, price, mileage, and listing link) straight from backend endpoints.
- **Incremental SQLite Storage & Checkpoints:** Persists records with `id`-based upsert deduplication and tracks page state in a local database, allowing interrupted runs to resume seamlessly.
- **Network & Rate-Limit Resilience:** Maintains persistent HTTP sessions with custom headers, configurable delays, and automatic retries for transient server or throttling responses (`429`, `500`, `502`, `503`).
- **Flexible CLI Control:** Supports command-line flags to customize starting page, page limits, batch size, category filtering, or database state resets.
- **Multi-Format Export:** Outputs deduplicated datasets to SQLite (`.db`), UTF-8 BOM `.csv`, and styled `.xlsx` workbooks inside `output/`.

## Technologies

- **Python 3.11+**
- **Requests** — session persistence, custom headers, pagination, and retry backoff
- **SQLite3** — relational storage, atomic page checkpoints, and record deduplication
- **OpenPyXL** — automated formatting for commercial Excel deliverables

## Project Structure

```text
mashina-kg-api-scraper/
├── assets/
│   └── excel_preview.png   # Sample screenshot of formatted spreadsheet
├── src/
│   ├── client.py           # HTTP session, custom headers, and retry backoff
│   ├── parser.py           # Raw JSON normalization into structured dicts
│   ├── storage.py          # SQLite persistence, checkpoints, and deduplication
│   └── exporter.py         # Export routines for CSV and styled XLSX files
├── output/                 # Local database and exported spreadsheets (gitignored)
├── main.py                 # CLI entry point with argument parsing
├── requirements.txt        # Python package dependencies
├── LICENSE                 # MIT License
└── README.md               # Project overview and usage guide
```

## Console Output

```text
14:05:10 | INFO | Resuming from checkpoint page 1 | Category: 1 | Batch size: 50
14:05:12 | INFO | Page 1/1071 | Saved: 50 | Unique in DB: 50 (site total: 53512)
14:05:15 | INFO | Page 2/1071 | Saved: 50 | Unique in DB: 100 (site total: 53512)
14:05:16 | INFO | Export complete: 100 unique records written to output/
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
   # For Windows:
   .venv\Scripts\activate
   # For macOS/Linux:
   source .venv/bin/activate
   ```
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Run the scraper (output files will be saved in the `output/` folder):
   ```bash
   python main.py
   ```

Supported CLI arguments:
- `--start-page` — page number to begin scraping from (overrides saved checkpoint).
- `--max-pages` — maximum number of pages to fetch during the current run.
- `--size` — number of listings requested per API page.
- `--category-id` — numeric category identifier on the target platform.
- `--output-dir` — custom directory path for saving the SQLite database and exported CSV/XLSX files (default: `output/`).
- `--reset` — clears saved SQLite checkpoint state for the selected category to restart from page 1.

## Disclaimer
This project was created strictly for educational and portfolio demonstration purposes. The author assumes no responsibility for any misuse of the code or violation of third-party website policies. Before running the scraper, ensure that your actions comply with the target website's Terms of Service and do not place excessive load on its servers.
