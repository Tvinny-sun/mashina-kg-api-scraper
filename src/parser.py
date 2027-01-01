from datetime import datetime, timezone
import re
import math
from typing import Any
from src.config import BASE_SITE_URL, BRAND_ALIASES, UPPER_BRANDS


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


def _clean_numeric_str(val: Any) -> Any:
    if isinstance(val, str):
        return val.replace("\xa0", "").replace(" ", "").replace(",", ".").strip()
    return val

def cast_float(val: Any) -> float | None:
    if val in (None, "") or isinstance(val, bool):
        return None
    try:
        num = float(_clean_numeric_str(val))
        return num if math.isfinite(num) else None
    except (ValueError, TypeError):
        return None

def cast_int(val: Any) -> int | None:
    num = cast_float(val)
    if num is None:
        return None
    try:
        return int(num)
    except (ValueError, TypeError, OverflowError):
        return None

def normalize_brand(raw: Any) -> str:
    text = str(raw or "").strip()
    if not text:
        return ""
    lowered = text.lower()
    if lowered in BRAND_ALIASES:
        return BRAND_ALIASES[lowered]
    if lowered in UPPER_BRANDS:
        return text.upper()
    return "-".join(seg.capitalize() for seg in text.split("-"))


def guess_model(heading: str, make: str) -> str:
    cleaned = heading.strip()
    if not cleaned or not make:
        return ""
    make_variants = {make.strip(), make.replace("-", " ").strip()}
    pattern = "|".join(re.escape(v) for v in sorted(make_variants, key=len, reverse=True) if v)
    cleaned = re.sub(rf"^(?:{pattern})(?:\s+|$)", "", cleaned, count=1, flags=re.IGNORECASE).strip()
    cleaned = re.sub(
        r"(?:[\s,]+(?:19|20)\d{2}(?:\s*(?:г\.?|года?|р\.?))?)$", "", cleaned, flags=re.IGNORECASE
    ).strip()
    cleaned = re.sub(
        r"(?:\s+\d+(?:[.,]\d+)?\s*(?:л|l|d|i|t|td|tdi|tsi|fsi|gdi|crdi|квт|kw)\s*(?:AT|MT|CVT|AMT|DCT|АКПП|МКПП)?)$",
        "",
        cleaned,
        flags=re.IGNORECASE,
    ).strip()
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

def _first_not_none(*values: Any) -> Any:
    for val in values:
        if val is not None and val != "":
            return val
    return None


def _is_electric(record: dict, heading: str, volume: float | None) -> bool:
    fuel = extract_text_field(record, "fuel_type", "engine_type", "fuel").lower()
    if fuel:
        if any(tag in fuel for tag in ("бензин", "дизел", "gas", "petrol", "diesel", "гибрид", "hybrid", "газ")):
            return False
        if any(tag in fuel for tag in ("электр", "electr", "ev")):
            return True
    if re.search(r"(?:^|\b)(?:электро|electric|ev)(?:\b|$)", heading, re.IGNORECASE):
        return True
    return volume is not None and volume > 10.0


def parse_car_item(record: dict, category_id: int = 1) -> dict:
    cost, curr = extract_original_price(record)
    raw_make = _first_not_none(get_nested(record, "analytics_params", "brand"), record.get("brand")) or ""
    brand = normalize_brand(raw_make)
    raw_year = _first_not_none(
        extract_attribute(record, "year"),
        get_nested(record, "analytics_params", "year"),
        record.get("year"),
    )
    raw_mileage = _first_not_none(
        extract_attribute(record, "mileage", "run"),
        get_nested(record, "analytics_params", "mileage"),
        record.get("mileage"),
        record.get("run"),
    )
    raw_volume = _first_not_none(
        extract_attribute(record, "engine_volume", "volume"),
        get_nested(record, "analytics_params", "engine_volume"),
        get_nested(record, "analytics_params", "volume"),
        record.get("engine_volume"),
        record.get("volume"),
    )
    raw_battery = _first_not_none(
        extract_attribute(record, "battery_capacity", "battery"),
        get_nested(record, "analytics_params", "battery_capacity"),
        record.get("battery_capacity"),
    )
    heading = str(record.get("title") or "").strip()
    volume_val = cast_float(raw_volume)
    battery_val = cast_float(raw_battery)
    if _is_electric(record, heading, volume_val):
        if battery_val is None and volume_val is not None:
            battery_val = volume_val
        volume_val = None
    raw_model = _first_not_none(
        get_nested(record, "analytics_params", "model"),
        record.get("model"),
        guess_model(heading, brand or str(raw_make)),
    )
    return {
        "id": cast_int(record.get("id")),
        "category_id": category_id,
        "brand": brand,
        "model": str(raw_model or "").strip(),
        "year": cast_int(raw_year),
        "title": heading,
        "price": cast_float(cost),
        "currency": str(curr or "").strip(),
        "mileage_km": cast_int(raw_mileage),
        "engine_volume": volume_val,
        "battery_kwh": battery_val,
        "transmission": extract_text_field(record, "transmission", "gearbox"),
        "body_type": extract_text_field(record, "body_type", "body"),
        "city": extract_text_field(record, "city", "town", "region"),
        "url": build_listing_url(record.get("slug")),
        "scraped_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
