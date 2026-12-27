import argparse
import logging
from pathlib import Path

from src.client import ApiClient
from src.config import (
    BASE_API_URL,
    BASE_SITE_URL,
    DEFAULT_CATEGORY_ID,
    DEFAULT_DELAY,
    DEFAULT_PAGE_SIZE,
    LISTINGS_ENDPOINT,
)
from src.exporter import save_to_csv, save_to_xlsx
from src.parser import parse_car_item
from src.storage import ScraperStorage


def setup_logging(output_dir: Path) -> None:
    if logging.getLogger().handlers:
        return

    output_dir.mkdir(parents=True, exist_ok=True)
    log_file = output_dir / "scraper.log"

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(log_file, encoding="utf-8"),
        ],
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Mashina.kg Catalog JSON API Scraper"
    )
    parser.add_argument(
        "--start-page",
        type=int,
        default=None,
        help="Page to start scraping from (default: resume from last checkpoint)",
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
        default=DEFAULT_PAGE_SIZE,
        help=f"Number of listings per API request (default: {DEFAULT_PAGE_SIZE})",
    )
    parser.add_argument(
        "--category-id",
        type=int,
        default=DEFAULT_CATEGORY_ID,
        help=f"Vehicle category ID (default: {DEFAULT_CATEGORY_ID} = passenger cars)",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=DEFAULT_DELAY,
        help=f"Base delay in seconds between requests (default: {DEFAULT_DELAY})",
    )
    parser.add_argument(
        "--proxy",
        type=str,
        default=None,
        help="Optional HTTP/SOCKS5 proxy URL or comma-separated list (e.g. http://p1:8080,http://p2:8080)",
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default="output",
        help="Directory for SQLite database, logs, and exported files (default: output)",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Reset saved checkpoint progress for the selected category and start from page 1",
    )
    parser.add_argument(
        "--purge",
        action="store_true",
        help="Delete previously saved listings for the selected category before scraping (implies --reset)",
    )
    return parser.parse_args()


def run(
    start_page: int | None = None,
    max_pages: int | None = None,
    page_size: int = DEFAULT_PAGE_SIZE,
    category_id: int = DEFAULT_CATEGORY_ID,
    delay: float = DEFAULT_DELAY,
    proxy: str | None = None,
    output_dir: str = "output",
    reset: bool = False,
    purge: bool = False,
) -> None:
    out_dir = Path(output_dir)
    setup_logging(out_dir)

    storage = ScraperStorage(str(out_dir / "mashina_cars.db"))
    client = ApiClient(
        base_url=BASE_API_URL,
        delay=delay,
        referer=f"{BASE_SITE_URL}/",
        proxies=proxy,
    )

    try:
        if reset or purge:
            storage.reset_state(category_id, purge_data=purge)
            logging.info(
                f"Checkpoint reset for category {category_id}. Starting from page 1."
            )

        if start_page is not None:
            current_page = start_page
        else:
            last_saved = storage.get_last_page(category_id, page_size=page_size)
            current_page = last_saved if last_saved > 0 else 1
            if last_saved > 0:
                existing_count = storage.count_cars(category_id)
                logging.info(
                    f"Checkpoint found (category {category_id}, size {page_size}): "
                    f"resuming from page {current_page} ({existing_count} unique cars already in DB)."
                )

        pages_processed = 0

        while True:
            if max_pages is not None and pages_processed >= max_pages:
                break

            params = {
                "category_id": category_id,
                "sort_by": "id",
                "order": "asc",
                "page": current_page,
                "size": page_size,
            }

            try:
                data = client.get_json(LISTINGS_ENDPOINT, params=params)
            except Exception as e:
                saved_page = storage.get_last_page(category_id, page_size=page_size)
                logging.error(
                    f"Error on page {current_page}: {e}. "
                    f"Last saved checkpoint in DB: page {saved_page}."
                )
                break

            items = data.get("items") or []
            total_pages = data.get("pages", 1)
            total_ads = data.get("total", 0)

            if not items:
                logging.info("No more items returned. Finishing scraping.")
                break

            parsed_batch = [
                item
                for raw in items
                if (item := parse_car_item(raw, category_id=category_id)).get("id") is not None
            ]
            if not parsed_batch:
                raise ValueError(
                    f"API returned {len(items)} items on page {current_page}, "
                    f"but 0 had a valid 'id'. API response schema may have changed."
                )
            storage.save_checkpoint(
                parsed_batch, current_page, category_id, page_size=page_size
            )
            pages_processed += 1

            logging.info(
                f"Page {current_page}/{total_pages} | Saved batch: {len(parsed_batch)} | "
                f"Unique in DB (cat {category_id}): {storage.count_cars(category_id)} "
                f"(total on site: {total_ads})"
            )

            if current_page >= total_pages:
                break

            current_page += 1

        csv_path = out_dir / f"mashina_cars_cat_{category_id}.csv"
        xlsx_path = out_dir / f"mashina_cars_cat_{category_id}.xlsx"

        exported_csv = save_to_csv(
            storage.iter_cars(category_id=category_id), str(csv_path)
        )
        exported_xlsx = save_to_xlsx(
            storage.iter_cars(category_id=category_id), str(xlsx_path)
        )

        if exported_csv or exported_xlsx:
            logging.info(
                f"Done! Exported {exported_xlsx} unique records for category {category_id} "
                f"to '{out_dir}/' (CSV and XLSX)."
            )
        else:
            logging.info(
                f"Finished run for category {category_id}, but no records were available to export."
            )
    finally:
        storage.close()
        client.close()


if __name__ == "__main__":
    args = parse_args()
    run(
        start_page=args.start_page,
        max_pages=args.max_pages,
        page_size=args.size,
        category_id=args.category_id,
        delay=args.delay,
        proxy=args.proxy,
        output_dir=args.output_dir,
        reset=args.reset,
        purge=args.purge,
    )
