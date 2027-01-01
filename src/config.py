BASE_SITE_URL = "https://mashina.kg"
BASE_API_URL = "https://mashina.kg/api/mbank-proxy/v1"
PROJECT_NAME = "mashina_cars"
LISTINGS_ENDPOINT = "ads/listings"
DEFAULT_DELAY = 1.1
DEFAULT_TIMEOUT = 20
DEFAULT_PAGE_SIZE = 50
DEFAULT_CATEGORY_ID = 1
RETRY_TOTAL = 4
RETRY_BACKOFF = 2.0
RETRY_STATUS_FORCELIST = [429, 500, 502, 503, 504]
MAX_RETRY_WAIT = 15.0
MAX_STYLED_ROWS = 150_000
EXCEL_CENTERED_COLS = (
    "year",
    "mileage_km",
    "engine_volume",
    "battery_kwh",
    "currency",
    "id",
    "category_id",
    "scraped_at",
)
EXCEL_PRICE_COLS = ("price", "mileage_km")
EXCEL_URL_COLS = ("url",)


USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:133.0) Gecko/20100101 Firefox/133.0",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
]

DEFAULT_HEADERS = {
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "ru-RU,ru;q=0.9,uk;q=0.8,en-US;q=0.7",
}

ITEMS_SCHEMA = {
    "id": "INTEGER PRIMARY KEY",
    "category_id": "INTEGER",
    "brand": "TEXT",
    "model": "TEXT",
    "year": "INTEGER",
    "title": "TEXT",
    "price": "REAL",
    "currency": "TEXT",
    "mileage_km": "INTEGER",
    "engine_volume": "REAL",
    "battery_kwh": "REAL",
    "transmission": "TEXT",
    "body_type": "TEXT",
    "city": "TEXT",

    "url": "TEXT",
    "scraped_at": "TEXT",
}

DEFAULT_QUERY_PARAMS = {
    "sort_by": "id",
    "order": "desc",
}

UPPER_BRANDS = {"bmw", "kia", "byd", "gac", "jac", "mg", "uaz", "vaz", "gaz", "gmc", "ram"}

BRAND_ALIASES = {
    "land-rover": "Land Rover",
    "alfa-romeo": "Alfa Romeo",
    "aston-martin": "Aston Martin",
    "great-wall": "Great Wall",
    "mercedes-benz": "Mercedes-Benz",
    "rolls-royce": "Rolls-Royce",
}

