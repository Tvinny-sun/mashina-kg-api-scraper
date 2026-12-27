import argparse
import logging
from pathlib import Path

from src.client import ApiClient
from src.exporter import save_to_csv, save_to_xlsx
from src.parser import parse_car_item
from src.storage import ScraperStorage

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%H:%M:%S",
)

BASE_API_URL = "https://mashina.kg/api/mbank-proxy/v1"
REFERER_URL = "https://mashina.kg/"
LISTINGS_ENDPOINT = "ads/listings"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Mashina.kg Catalog JSON API Scraper"
    )
    parser.add_argument(
        "--start-page",
        type=int,
        default=None,
        help="Page number to start from (defaults to last saved checkpoint + 1)",
    )
    parser.add_argument(
        "--max-pages",
        type=int,
        default=None,
        help="Maximum number of pages to scrape in this run (None = all pages)",
    )
    parser.add_argument(
        "--size",
        type=int,
        default=50,
        help="Number of listings per API request (default: 50)",
    )
    parser.add_argument(
        "--category-id",
        type=int,
        default=1,
        help="Vehicle category ID (1 = passenger cars)",
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default="output",
        help="Directory for SQLite database and exported files (default: output)",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Reset saved checkpoint progress for the selected category and start from page 1",
    )
    return parser.parse_args()


def run(
    start_page: int | None = None,
    max_pages: int | None = None,
    page_size: int = 50,
    category_id: int = 1,
    output_dir: str = "output",
    reset: bool = False,
) -> None:
    out_dir = Path(output_dir)
    storage = ScraperStorage(str(out_dir / "mashina_cars.db"))
    client = ApiClient(base_url=BASE_API_URL, delay=1.1, referer=REFERER_URL)

    if reset:
        storage.reset_state(category_id)
        logging.info(
            f"Checkpoint reset for category {category_id}. Starting from page 1."
        )

    if start_page is not None:
        current_page = start_page
    else:
        last_saved = storage.get_last_page(category_id)
        current_page = last_saved + 1
        if last_saved > 0:
            logging.info(
                f"Checkpoint found (category {category_id}): resuming from page {current_page} "
                f"({storage.count_cars()} unique cars already in DB)."
            )

    pages_processed = 0

    try:
        while True:
            if max_pages is not None and pages_processed >= max_pages:
                break

            params = {
                "category_id": category_id,
                "sort_by": "created_at",
                "order": "desc",
                "page": current_page,
                "size": page_size,
            }

            try:
                data = client.get_json(LISTINGS_ENDPOINT, params=params)
            except Exception as e:
                logging.error(
                    f"Error on page {current_page}: {e}. Progress safely saved at page {current_page - 1}."
                )
                break

            items = data.get("items") or []
            total_pages = data.get("pages", 1)
            total_ads = data.get("total", 0)

            if not items:
                logging.info("No more items returned. Finishing scraping.")
                break

            parsed_batch = [parse_car_item(item) for item in items]
            storage.save_checkpoint(parsed_batch, current_page, category_id)
            pages_processed += 1

            logging.info(
                f"Page {current_page}/{total_pages} | Unique in DB: {storage.count_cars()}"
                f" (total on site: {total_ads})"
            )

            if current_page >= total_pages:
                break

            current_page += 1

        exported_csv = save_to_csv(
            storage.iter_cars(), str(out_dir / "mashina_cars.csv")
        )
        exported_xlsx = save_to_xlsx(
            storage.iter_cars(), str(out_dir / "mashina_cars.xlsx")
        )

        if exported_csv or exported_xlsx:
            logging.info(
                f"Done! Successfully exported {exported_xlsx} unique records to '{out_dir}/' (CSV and XLSX)."
            )
    finally:
        storage.close()


if __name__ == "__main__":
    args = parse_args()
    run(
        start_page=args.start_page,
        max_pages=args.max_pages,
        page_size=args.size,
        category_id=args.category_id,
        output_dir=args.output_dir,
        reset=args.reset,
    )
