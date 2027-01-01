import argparse
import logging
from pathlib import Path
import sys

from typing import Any
from src.client import ApiClient
from src.config import (
    BASE_API_URL,
    BASE_SITE_URL,
    DEFAULT_CATEGORY_ID,
    DEFAULT_DELAY,
    DEFAULT_PAGE_SIZE,
    DEFAULT_QUERY_PARAMS,
    LISTINGS_ENDPOINT,
    PROJECT_NAME,
)
from src.parser import parse_car_item
from src.exporter import save_to_csv, save_to_json, save_to_jsonl
from src.storage import ScraperStorage


logger = logging.getLogger(PROJECT_NAME)

def setup_logging(output_dir: Path) -> logging.Logger:
    output_dir.mkdir(parents=True, exist_ok=True)
    log_file = output_dir / "scraper.log"

    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()

    logger.setLevel(logging.INFO)
    logger.propagate = False

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)

    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setFormatter(formatter)

    logger.addHandler(stream_handler)
    logger.addHandler(file_handler)
    return logger

def _positive_int(value: str) -> int:
    parsed = int(value)
    if parsed <= 0:
        raise argparse.ArgumentTypeError(f"must be a positive integer (> 0), got {value}")
    return parsed


def _non_negative_float(value: str) -> float:
    parsed = float(value)
    if parsed < 0 or parsed != parsed or parsed in (float("inf"), float("-inf")):
        raise argparse.ArgumentTypeError(f"must be a finite non-negative number (>= 0), got {value}")
    return parsed


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Universal Catalog JSON API Scraper"
    )
    parser.add_argument(
        "--start-page",
        type=_positive_int,
        default=None,
        help="Page to start scraping from (default: resume from last checkpoint)",
    )
    parser.add_argument(
        "--max-pages",
        type=_positive_int,
        default=None,
        help="Maximum number of pages to scrape in this run (None = all pages)",
    )
    parser.add_argument(
        "--size",
        type=_positive_int,
        default=DEFAULT_PAGE_SIZE,
        help=f"Number of listings per API request (default: {DEFAULT_PAGE_SIZE})",
    )
    parser.add_argument(
        "--category-id",
        type=_positive_int,
        default=DEFAULT_CATEGORY_ID,
        help=f"Category ID (default: {DEFAULT_CATEGORY_ID})",
    )
    parser.add_argument(
        "--delay",
        type=_non_negative_float,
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
        "--formats",
        nargs="+",
        default=["csv", "xlsx"],
        choices=["csv", "xlsx", "json", "jsonl"],
        help="Output export formats (default: csv xlsx)",
    )
    parser.add_argument(
        "--stop-on-existing",
        action="store_true",
        help="Stop scraping early if all items on the current page already exist in DB",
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


def export_data(
    storage: ScraperStorage,
    out_dir: Path,
    category_id: int,
    formats: list[str],
) -> bool:
    base_name = f"{PROJECT_NAME}_cat_{category_id}"
    exporters: dict[str, tuple[Path, Any]] = {
        "csv": (out_dir / f"{base_name}.csv", save_to_csv),
        "json": (out_dir / f"{base_name}.json", save_to_json),
        "jsonl": (out_dir / f"{base_name}.jsonl", save_to_jsonl),
    }
    if "xlsx" in formats:
        from src.exporter import save_to_xlsx

        exporters["xlsx"] = (out_dir / f"{base_name}.xlsx", save_to_xlsx)


    exported_summary: list[str] = []
    failed: list[str] = []
    exported_count = 0

    for fmt in formats:
        if fmt not in exporters:
            continue
        filepath, export_fn = exporters[fmt]
        try:
            count = export_fn(storage.iter_items(category_id=category_id), str(filepath))
        except PermissionError:
            logger.error(
                f"Cannot write '{filepath}' (file is open in another program). Skipping {fmt.upper()}."
            )
            failed.append(fmt.upper())
            continue
        if count > 0:
            exported_count = count
            exported_summary.append(fmt.upper())
        else:
            try:
                filepath.unlink(missing_ok=True)
            except PermissionError:
                logger.warning(f"Cannot remove stale '{filepath}' (file is open in another program).")

    if exported_summary:
        logger.info(
            f"Export complete: {exported_count} unique records for category {category_id} "
            f"saved to '{out_dir}/' ({', '.join(exported_summary)})."
        )
        return True
    if failed:
        logger.error(f"Export failed for all requested formats: {', '.join(failed)}.")
        return False
    logger.info(
        f"Finished run for category {category_id}, but no records were available to export."
    )
    return True


def run(
    start_page: int | None = None,
    max_pages: int | None = None,
    page_size: int = DEFAULT_PAGE_SIZE,
    category_id: int = DEFAULT_CATEGORY_ID,
    delay: float = DEFAULT_DELAY,
    proxy: str | None = None,
    output_dir: str = "output",
    formats: list[str] | None = None,
    stop_on_existing: bool = False,
    reset: bool = False,
    purge: bool = False,
) -> None:
    out_dir = Path(output_dir)
    setup_logging(out_dir)
    active_formats = formats or ["csv", "xlsx"]

    had_error = False
    try:
        with (
            ScraperStorage(str(out_dir / f"{PROJECT_NAME}.db")) as storage,
            ApiClient(
                base_url=BASE_API_URL,
                delay=delay,
                referer=f"{BASE_SITE_URL}/",
                proxies=proxy,
            ) as client,
        ):
            if reset or purge:
                storage.reset_state(category_id, purge_data=purge)
                logger.info(
                    f"Checkpoint reset for category {category_id}. Starting from page 1."
                )

            if stop_on_existing:
                current_page = 1
                if start_page is not None and start_page != 1:
                    logger.warning(
                        "--start-page is ignored when --stop-on-existing is enabled; starting from page 1."
                    )
                logger.info(
                    "Incremental mode (--stop-on-existing): starting from page 1 to check newest listings."
                )
            elif start_page is not None:
                current_page = start_page
            else:
                last_saved = storage.get_last_page(category_id, page_size=page_size)
                current_page = last_saved + 1 if last_saved > 0 else 1
                if last_saved > 0:
                    existing_count = storage.count_items(category_id)
                    logger.info(
                        f"Checkpoint found (category {category_id}, size {page_size}): "
                        f"resuming from page {current_page} ({existing_count} unique items already in DB)."
                    )

            pages_processed = 0

            try:
                while True:
                    if max_pages is not None and pages_processed >= max_pages:
                        break

                    params = {
                        **DEFAULT_QUERY_PARAMS,
                        "category_id": category_id,
                        "page": current_page,
                        "size": page_size,
                    }

                    data = client.get_json(LISTINGS_ENDPOINT, params=params)
                    if not isinstance(data, dict):
                        raise ValueError(f"Expected dict response on page {current_page}, got {type(data).__name__}.")

                    raw_items = data.get("items")
                    raw_pages = data.get("pages")
                    if not isinstance(raw_items, list) or isinstance(raw_pages, bool) or not isinstance(raw_pages, int):
                        raise ValueError(f"Unexpected API schema on page {current_page}: missing valid 'items' or 'pages'.")
                    total_pages = raw_pages
                    total_ads = data.get("total", 0)

                    if not raw_items:
                        logger.info("No more items returned. Finishing scraping.")
                        break

                    parsed_batch = [
                        item
                        for raw in raw_items
                        if isinstance(raw, dict)
                        and (item := parse_car_item(raw, category_id=category_id)).get("id") is not None
                    ]
                    if not parsed_batch:
                        raise ValueError(
                            f"API returned {len(raw_items)} items on page {current_page}, "
                            f"but 0 had a valid 'id'. API response schema may have changed."
                        )

                    all_existing = stop_on_existing and storage.has_all_ids(
                        [x["id"] for x in parsed_batch],
                        category_id=category_id,
                    )

                    storage.save_checkpoint(
                        parsed_batch,
                        current_page,
                        category_id,
                        page_size=page_size,
                        update_checkpoint=not stop_on_existing,
                    )
                    pages_processed += 1

                    logger.info(
                        f"Page {current_page}/{total_pages} | Saved batch: {len(parsed_batch)} | "
                        f"Unique in DB (cat {category_id}): {storage.count_items(category_id)} "
                        f"(total on site: {total_ads})"
                    )

                    if all_existing:
                        logger.info(
                            f"Page {current_page}: all {len(parsed_batch)} items already existed in DB "
                            "(updated). Stopping early."
                        )
                        break

                    if current_page >= total_pages:
                        if not stop_on_existing:
                            storage.reset_state(category_id, purge_data=False)
                            logger.info(
                                f"Full catalog pass completed for category {category_id}. "
                                "Checkpoint reset to page 1 for future runs."
                            )
                        break
                    current_page += 1

            except Exception as e:
                saved_page = storage.get_last_page(category_id, page_size=page_size)
                logger.exception(
                    f"Error on page {current_page}: {e}. "
                    f"Last saved checkpoint in DB: page {saved_page}."
                )
                had_error = True

            finally:
                if not export_data(storage, out_dir, category_id, active_formats):
                    had_error = True
    finally:
        for handler in list(logger.handlers):
            logger.removeHandler(handler)
            handler.close()

    if had_error:
        sys.exit(1)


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
        formats=args.formats,
        stop_on_existing=args.stop_on_existing,
        reset=args.reset,
        purge=args.purge,
    )
