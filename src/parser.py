from datetime import datetime, timezone
import re
from typing import Any

from src.config import BASE_SITE_URL

UPPER_BRANDS = {"bmw", "kia", "byd", "gac", "jac", "mg", "uaz", "vaz", "gaz"}


def get_nested(obj: Any, *path: str | int, fallback: Any = None) -> Any:
    node = obj
    for step in path:
        if isinstance(node, dict) and isinstance(step, str):
            node = node.get(step)
        elif isinstance(node, list) and isinstance(step, int) and 0 <= step < len(node):
            node = node[step]
        else:
            return fallback
    return fallback if node is None else node


def cast_float(val: Any) -> float | None:
    if val in (None, ""):
        return None
    try:
        return float(val)
    except (ValueError, TypeError):
        return None


def cast_int(val: Any) -> int | None:
    if val in (None, ""):
        return None
    try:
        return int(float(val))
    except (ValueError, TypeError):
        return None


def normalize_brand(raw: Any) -> str:
    text = str(raw or "").strip()
    if not text:
        return ""
    if text.lower() in UPPER_BRANDS:
        return text.upper()
    return "-".join(seg.capitalize() for seg in text.split("-"))


def guess_model(heading: str, make: str) -> str:
    cleaned = heading.strip()
    if not cleaned or not make:
        return ""
    make_variants = {make.strip(), make.replace("-", " ").strip()}
    pattern = "|".join(re.escape(v) for v in sorted(make_variants, key=len, reverse=True) if v)
    rx = re.compile(rf"^(?:{pattern})(?:\s+|$)", re.IGNORECASE)
    cleaned = rx.sub("", cleaned, count=1).strip()
    cleaned = re.sub(r"[\s,]+(?:19|20)\d{2}(?:\s*(?:г\.?|года?|р\.?))?$", "", cleaned, flags=re.IGNORECASE).strip()
    return cleaned


def build_listing_url(raw_slug: Any) -> str:
    slug = str(raw_slug or "").strip("/")
    if not slug:
        return ""
    if slug.startswith("details/"):
        return f"{BASE_SITE_URL}/{slug}"
    return f"{BASE_SITE_URL}/details/{slug}"


def extract_original_price(record: dict) -> tuple[Any, Any]:
    prices = record.get("prices")
    if isinstance(prices, list) and prices:
        chosen = next(
            (p for p in prices if isinstance(p, dict) and p.get("is_original") is True),
            prices[0] if isinstance(prices[0], dict) else None,
        )
        if chosen and chosen.get("amount") is not None:
            return chosen.get("amount"), chosen.get("currency")
    return record.get("price"), record.get("currency")


def parse_car_item(record: dict, category_id: int = 1) -> dict:
    cost, curr = extract_original_price(record)

    raw_make = get_nested(record, "analytics_params", "brand") or record.get("brand") or ""
    raw_year = get_nested(record, "analytics_params", "year") or record.get("year")
    heading = str(record.get("title") or "").strip()
    raw_model = (
        get_nested(record, "analytics_params", "model")
        or record.get("model")
        or guess_model(heading, str(raw_make))
    )

    return {
        "id": cast_int(record.get("id")),
        "category_id": category_id,
        "brand": normalize_brand(raw_make),
        "model": str(raw_model).strip(),
        "year": cast_int(raw_year),
        "title": heading,
        "price": cast_float(cost),
        "currency": str(curr or "").strip(),
        "url": build_listing_url(record.get("slug")),
        "scraped_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
