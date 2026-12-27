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
  model = analytics.get("model") or item.get("model") or ""
  year = analytics.get("year") or item.get("year") or ""
  title = item.get("title", "")

  if not brand and title:
    parts = title.split()
    brand = parts[0] if len(parts) > 0 else ""
    if not model and len(parts) > 1:
      model = parts[1]

  slug = item.get("slug", "")
  ad_id = item.get("id", "")
  ad_url = f"https://mashina.kg{slug}" if slug else ""

  return {
      "id": ad_id,
      "brand": brand,
      "model": model,
      "year": year,
      "title": title,
      "price": price_amount,
      "currency": price_currency,
      "url": ad_url,
  }
