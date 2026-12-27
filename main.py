import logging
from src.client import ApiClient
from src.exporter import save_to_csv, save_to_xlsx
from src.parser import parse_car_item

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%H:%M:%S",
)

BASE_API_URL = "https://mashina.kg/api/mbank-proxy/v1"
LISTINGS_ENDPOINT = "ads/listings"


def run(
    start_page: int = 1,
    max_pages: int | None = 3,
    page_size: int = 21,
    category_id: int = 1,
):
  client = ApiClient(base_url=BASE_API_URL, delay=1.1)
  all_cars = []
  current_page = start_page

  while True:
    if max_pages is not None and current_page > (start_page + max_pages - 1):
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
      logging.error(f"Error on page {current_page}: {e}")
      break

    items = data.get("items") or []
    total_pages = data.get("pages", 1)
    total_ads = data.get("total", 0)

    if not items:
      logging.info("Listing items are empty. Finishing scraping.")
      break

    for item in items:
      all_cars.append(parse_car_item(item))

    logging.info(
        f"Page {current_page}/{total_pages} | Collected: {len(all_cars)}"
        f" (total on site: {total_ads})"
    )

    if current_page % 50 == 0 and all_cars:
      save_to_csv(all_cars, "output/mashina_cars_backup.csv")

    if current_page >= total_pages:
      break

    current_page += 1

  if all_cars:
    save_to_csv(all_cars, "output/mashina_cars.csv")
    save_to_xlsx(all_cars, "output/mashina_cars.xlsx")
    logging.info(
        f"Done! Successfully saved {len(all_cars)} records to the output/ folder."
    )


if __name__ == "__main__":
  run(start_page=1, max_pages=3, page_size=50, category_id=1)
