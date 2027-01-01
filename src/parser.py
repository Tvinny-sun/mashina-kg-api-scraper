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
    year_match = re.match(
        r"^(.+?)(?:[\s,]+(?:19|20)\d{2}(?:\s*(?:г\.?|года?|р\.?))?)$",
        cleaned,
        flags=re.IGNORECASE,
    )
    if year_match:
        cleaned = year_match.group(1).strip()
    return cleaned

def build_listing_url(raw_slug: Any) -> str:
    slug = str(raw_slug or "").strip("/")
    if not slug:
        return ""
    if slug.startswith("details/"):
        return f"{BASE_SITE_URL}/{slug}"
    return f"{BASE_SITE_URL}/details/{slug}"


def extract_original_price(record: dict) -> tuple[Any, str]:
    prices = record.get("prices")
    raw_curr: Any = record.get("currency")
    raw_cost: Any = record.get("price")

    if isinstance(prices, list) and prices:
        chosen = next(
            (p for p in prices if isinstance(p, dict) and p.get("is_original") is True),
            prices[0] if isinstance(prices[0], dict) else None,
        )
        if chosen and chosen.get("amount") is not None:
            raw_cost = chosen.get("amount")
            raw_curr = chosen.get("currency")

    if isinstance(raw_curr, dict):
        raw_curr = raw_curr.get("code") or raw_curr.get("name") or ""
    elif not isinstance(raw_curr, str):
        raw_curr = ""

    return raw_cost, raw_curr.strip()

def extract_attribute(record: dict, *slugs: str) -> Any:
    attrs = record.get("attributes")
    if not isinstance(attrs, list):
        return None
    for slug in slugs:
        for attr in attrs:
            if isinstance(attr, dict) and attr.get("slug") == slug:
                val = attr.get("value_number")
                if val is not None:
                    return val
                val_text = attr.get("value_text")
                if val_text not in (None, ""):
                    return val_text
    return None

def extract_text_field(record: dict, *keys: str) -> str:
    attr_val = extract_attribute(record, *keys)
    if attr_val not in (None, ""):
        return str(attr_val).strip()
    for key in keys:
        val = get_nested(record, "analytics_params", key)
        if val is None:
            val = record.get(key)
        if isinstance(val, dict):
            val = val.get("name") or val.get("title") or val.get("label")
        if val not in (None, ""):
            return str(val).strip()
    return ""

def parse_car_item(record: dict, category_id: int = 1) -> dict:
    cost, curr = extract_original_price(record)
    raw_make = get_nested(record, "analytics_params", "brand") or record.get("brand") or ""
    raw_year = (
        extract_attribute(record, "year")
        or get_nested(record, "analytics_params", "year")
        or record.get("year")
    )
    raw_mileage = (
        extract_attribute(record, "mileage", "run")
        or get_nested(record, "analytics_params", "mileage")
        or record.get("mileage")
        or record.get("run")
    )
    raw_volume = (
        extract_attribute(record, "engine_volume", "volume")
        or get_nested(record, "analytics_params", "engine_volume")
        or get_nested(record, "analytics_params", "volume")
        or record.get("engine_volume")
        or record.get("volume")
    )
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
        "mileage_km": cast_int(raw_mileage),
        "engine_volume": cast_float(raw_volume),
        "transmission": extract_text_field(record, "transmission", "gearbox"),
        "body_type": extract_text_field(record, "body_type", "body"),
        "city": extract_text_field(record, "city", "town", "region"),
        "url": build_listing_url(record.get("slug")),
        "scraped_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
