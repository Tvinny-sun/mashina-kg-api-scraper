# Mashina.kg Catalog API Scraper

[![Python](https://img.shields.io/badge/python-%233670A0.svg?style=for-the-badge&logo=python&logoColor=ffdd54)](https://www.python.org/)
[![Requests](https://img.shields.io/badge/Requests-2CA5E0?style=for-the-badge&logo=python&logoColor=white)](https://requests.readthedocs.io/en/latest/)
[![OpenPyXL](https://img.shields.io/badge/OpenPyXL-Excel-217346?style=for-the-badge&logo=microsoft-excel&logoColor=white)](https://openpyxl.readthedocs.io/en/stable/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=for-the-badge)](LICENSE)

A fast, resilient Python scraper for extracting vehicle listings from **mashina.kg** via direct requests to its internal JSON API (`requests.Session`), eliminating the overhead of headless browser automation.

## Key Features
* **Direct JSON API Extraction:** Fetches structured listing data—including brand, model, manufacture year, price, mileage, and direct listing URLs—straight from API endpoints.
* **Network & Rate-Limit Resilience:** Uses persistent HTTP sessions with custom headers, controlled request delays, and automatic retry logic for temporary server or rate-limit errors (`429`, `500`, `502`, `503`).
* **Clean Modular Architecture:** Separates HTTP transport, JSON payload parsing, and file export into dedicated modules for easy maintenance and scaling.
* **Business-Ready Export:** Saves extracted records into `.csv` (encoded in `UTF-8 with BOM` for seamless opening in Excel) and structured `.xlsx` spreadsheets inside the `output/` directory.

## Technologies
* **Python 3.11+**
* **Requests** — HTTP session management, custom headers, pagination parameters, and retries
* **OpenPyXL** — structured Excel (`.xlsx`) spreadsheet generation

## Project Structure
```text
mashina-kg-api-scraper/
├── main.py              # Entry point to configure and run the scraper
├── src/
│   ├── client.py        # HTTP client with session setup, headers, and retry handling
│   ├── parser.py        # Transforms raw JSON responses into clean, structured records
│   └── exporter.py      # Exports parsed data to CSV (UTF-8-SIG) and XLSX formats
├── output/              # Generated CSV and Excel files (ignored by Git)
├── requirements.txt     # Direct project dependencies
├── LICENSE              # MIT License
└── README.md            # Project documentation
```

## Console Output
```text
13:20:18 | INFO | Page 1/1071 | Collected: 51 (total on site: 53512)
13:20:21 | INFO | Page 2/1071 | Collected: 101 (total on site: 53512)
13:20:24 | INFO | Page 3/1071 | Collected: 151 (total on site: 53512)
13:20:25 | INFO | Done! Successfully saved 151 records to the output/ folder.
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

## Disclaimer
This project was created strictly for educational and portfolio demonstration purposes. The author assumes no responsibility for any misuse of the code or violation of third-party website policies. Before running the scraper, ensure that your actions comply with the target website's Terms of Service and do not place excessive load on its servers.
