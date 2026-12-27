import re
from typing import Any

BASE_SITE_URL = "https://mashina.kg"


def safe_get(data: Any, *keys: str | int, default: Any = None) -> Any:
    current = data
    for key in keys:
        if isinstance(current, dict) and isinstance(key, str):
            current = current.get(key)
        elif isinstance(current, list) and isinstance(key, int):
            if 0 <= key < len(current):
                current = current[key]
            else:
                return default
        else:
            return default
        if current is None:
            return default
    return current


def to_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (ValueError, TypeError):
        return None


def to_int(value: Any) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(float(value))
    except (ValueError, TypeError):
        return None


def extract_model(title: str, brand: str) -> str:
    if not title:
        return ""
    clean_title = title.strip()
    if brand:
        pattern = re.compile(
            rf"^{re.escape(brand.replace('-', ' '))}\s+|^{re.escape(brand)}\s+",
            re.IGNORECASE,
        )
        clean_title = pattern.sub("", clean_title, count=1).strip()
    parts = clean_title.split()
    return parts[0] if parts else ""


def parse_car_item(item: dict) -> dict:
    price_amount = safe_get(item, "prices", 0, "amount")
    price_currency = safe_get(item, "prices", 0, "currency")

    if price_amount is None:
        price_amount = item.get("price")
        price_currency = item.get("currency") or ("USD" if price_amount is not None else "")

    brand = safe_get(item, "analytics_params", "brand") or item.get("brand") or ""
    year = safe_get(item, "analytics_params", "year") or item.get("year")
    title = str(item.get("title") or "").strip()

    model = (
        safe_get(item, "analytics_params", "model")
        or item.get("model")
        or extract_model(title, str(brand))
    )

    slug = str(item.get("slug") or "").strip("/")
    if slug.startswith("details/"):
        ad_url = f"{BASE_SITE_URL}/{slug}"
    elif slug:
        ad_url = f"{BASE_SITE_URL}/details/{slug}"
    else:
        ad_url = ""

    return {
        "id": item.get("id"),
        "brand": str(brand).strip().capitalize(),
        "model": str(model).strip(),
        "year": to_int(year),
        "title": title,
        "price": to_float(price_amount),
        "currency": str(price_currency or "").strip(),
        "url": ad_url,
    }
