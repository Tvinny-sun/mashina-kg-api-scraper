import re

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
  analytics = item.get("analytics_params") or {}
  prices = item.get("prices") or []

  price_amount = ""
  price_currency = ""
  if isinstance(prices, list) and prices:
    price_amount = prices[0].get("amount", "")
    price_currency = prices[0].get("currency", "")
  elif item.get("price"):
    price_amount = item.get("price", "")
    price_currency = item.get("currency", "USD")

  brand = analytics.get("brand") or item.get("brand") or ""
  year = analytics.get("year") or item.get("year") or ""
  title = item.get("title", "")

  model = (
      analytics.get("model")
      or item.get("model")
      or extract_model(title, str(brand))
  )
  
  slug = str(item.get("slug", "")).strip("/")
  if slug.startswith("details/"):
    ad_url = f"https://mashina.kg/{slug}"
  elif slug:
    ad_url = f"https://mashina.kg/details/{slug}"
  else:
    ad_url = ""

  return {
      "id": item.get("id", ""),
      "brand": str(brand).capitalize(),
      "model": model,
      "year": year,
      "title": title,
      "price": price_amount,
      "currency": price_currency,
      "url": ad_url,
  }
