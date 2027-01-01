import unittest

from src.parser import (
    build_listing_url,
    cast_float,
    cast_int,
    extract_original_price,
    extract_text_field,
    get_nested,
    guess_model,
    normalize_brand,
    parse_car_item,
)


class TestParser(unittest.TestCase):
    def test_helpers_nested_and_casts(self):
        data = {"a": {"b": [10, {"c": "ok"}]}}
        self.assertEqual(get_nested(data, "a", "b", 1, "c"), "ok")
        self.assertEqual(get_nested(data, "a", "b", 5, fallback="def"), "def")
        self.assertIsNone(get_nested(None, "a"))

        self.assertEqual(cast_int("1500.9"), 1500)
        self.assertIsNone(cast_int("invalid"))
        self.assertEqual(cast_float("2.5"), 2.5)
        self.assertIsNone(cast_float(""))

    def test_brand_and_multiword_models(self):
        self.assertEqual(normalize_brand("bmw"), "BMW")
        self.assertEqual(normalize_brand("mercedes-benz"), "Mercedes-Benz")
        self.assertEqual(normalize_brand(None), "")
        self.assertEqual(guess_model("Land Rover Range Rover 2021", "Land Rover"), "Range Rover")
        self.assertEqual(guess_model("Toyota Land Cruiser 200 2019 г.", "Toyota"), "Land Cruiser 200")
        self.assertEqual(guess_model("Hyundai Santa Fe 2018", "Hyundai"), "Santa Fe")
        self.assertEqual(guess_model("Toyota", "Toyota"), "")
        self.assertEqual(guess_model("Peugeot 2008", "Peugeot"), "2008")
        self.assertEqual(guess_model("Peugeot 2008 2021", "Peugeot"), "2008")
        self.assertEqual(guess_model("Mercedes-Benz 190", "Mercedes-Benz"), "190")


    def test_build_listing_url_and_extractors(self):
        expected = "https://mashina.kg/details/bmw-x5-12345"

        self.assertEqual(build_listing_url("bmw-x5-12345"), expected)
        self.assertEqual(build_listing_url("/details/bmw-x5-12345/"), expected)
        self.assertEqual(build_listing_url(None), "")

        rec = {
            "prices": [
                {"amount": 2900000, "currency": "KGS", "is_original": False},
                {"amount": 35000, "currency": "USD", "is_original": True},
            ],
            "analytics_params": {"transmission": "Automatic"},
            "city": {"name": "Bishkek"},
        }

        self.assertEqual(extract_original_price(rec), (35000, "USD"))
        self.assertEqual(extract_text_field(rec, "transmission", "gearbox"), "Automatic")
        self.assertEqual(extract_text_field(rec, "city"), "Bishkek")
        self.assertEqual(
            extract_original_price({"price": 10000, "currency": {"code": "USD"}}),
            (10000, "USD"),
        )
        self.assertEqual(
            extract_original_price({"price": 10000, "currency": ["USD"]}),
            (10000, ""),
        )

   
    def test_parse_full_item(self):
        raw = {
            "id": 12345,
            "title": "Toyota Land Cruiser 200 2020",
            "slug": "toyota-land-cruiser-200-12345",
            "prices": [
                {"amount": 4500000, "currency": "KGS", "is_original": False},
                {"amount": 52000, "currency": "USD", "is_original": True},
            ],
            "analytics_params": {
                "brand": "toyota",
                "year": 2020,
                "mileage": 65000,
                "engine_volume": 4.5,
                "transmission": "Automatic",
                "body_type": "SUV",
                "city": "Bishkek",
            },
        }
        parsed = parse_car_item(raw, category_id=1)

        self.assertEqual(parsed["id"], 12345)
        self.assertEqual(parsed["category_id"], 1)
        self.assertEqual(parsed["brand"], "Toyota")
        self.assertEqual(parsed["model"], "Land Cruiser 200")
        self.assertEqual(parsed["year"], 2020)
        self.assertEqual(parsed["price"], 52000.0)
        self.assertEqual(parsed["currency"], "USD")
        self.assertEqual(parsed["mileage_km"], 65000)
        self.assertEqual(parsed["engine_volume"], 4.5)
        self.assertEqual(parsed["transmission"], "Automatic")
        self.assertEqual(parsed["body_type"], "SUV")
        self.assertEqual(parsed["city"], "Bishkek")
        self.assertEqual(parsed["url"], "https://mashina.kg/details/toyota-land-cruiser-200-12345")
        self.assertTrue(parsed["scraped_at"].endswith("Z"))

    def test_parse_missing_and_invalid_fields_without_crash(self):
        raw = {
            "id": "999",
            "title": "Toyota Camry 2015",
            "brand": "toyota",
            "price": "договірна",
            "year": "N/A",
        }
        parsed = parse_car_item(raw, category_id=2)

        self.assertEqual(parsed["id"], 999)
        self.assertEqual(parsed["category_id"], 2)
        self.assertEqual(parsed["brand"], "Toyota")
        self.assertEqual(parsed["model"], "Camry")
        self.assertIsNone(parsed["price"])
        self.assertEqual(parsed["currency"], "")
        self.assertIsNone(parsed["year"])
        self.assertIsNone(parsed["mileage_km"])
        self.assertIsNone(parsed["engine_volume"])
        self.assertEqual(parsed["transmission"], "")
        self.assertEqual(parsed["url"], "")

    def test_parse_item_from_attributes_array(self):
        raw = {
            "id": 10210915,
            "title": "Kia Sorento 2.0d AT",
            "slug": "kia-sorento-10210915",
            "prices": [{"currency": "KGS", "amount": 1268025, "is_original": True}],
            "attributes": [
                {"slug": "year", "value_number": 2019.0},
                {"slug": "mileage", "value_number": 167000.0},
                {"slug": "engine_volume", "value_number": 2.0},
                {"slug": "gearbox", "value_text": "автомат"},
                {"slug": "body_type", "value_text": "внедорожник 5 дв."},
                {"slug": "city", "value_text": "Кочкор-Ата"},
            ],
            "analytics_params": {"brand": "kia", "city": "kochkor-ata"},
        }
        parsed = parse_car_item(raw)
        self.assertEqual(parsed["year"], 2019)
        self.assertEqual(parsed["mileage_km"], 167000)
        self.assertEqual(parsed["engine_volume"], 2.0)
        self.assertEqual(parsed["transmission"], "автомат")
        self.assertEqual(parsed["model"], "Sorento")
        self.assertEqual(parsed["body_type"], "внедорожник 5 дв.")
        self.assertEqual(parsed["city"], "Кочкор-Ата")

    def test_edge_numbers_brand_aliases_and_ev_battery(self):
        self.assertIsNone(cast_float("inf"))
        self.assertIsNone(cast_float("nan"))
        self.assertIsNone(cast_int("inf"))
        self.assertEqual(cast_float("35 000"), 35000.0)
        self.assertEqual(normalize_brand("land-rover"), "Land Rover")
        self.assertEqual(guess_model("Chevrolet Trax I Рестайлинг 1.6d AT 2018", "Chevrolet"), "Trax I Рестайлинг")

        ev_raw = {
            "id": 777,
            "title": "Hyundai Ioniq 5 2022",
            "brand": "hyundai",
            "mileage": 0,
            "engine_volume": 77.4,
            "fuel_type": "электро",
        }
        parsed_ev = parse_car_item(ev_raw)
        self.assertEqual(parsed_ev["mileage_km"], 0)
        self.assertIsNone(parsed_ev["engine_volume"])
        self.assertEqual(parsed_ev["battery_kwh"], 77.4)

        petrol_typo_raw = {
            "id": 778,
            "title": "Toyota Camry 2020",
            "brand": "toyota",
            "engine_volume": 20,
            "fuel_type": "бензин",
        }
        parsed_petrol = parse_car_item(petrol_typo_raw)
        self.assertEqual(parsed_petrol["engine_volume"], 20.0)
        self.assertIsNone(parsed_petrol["battery_kwh"])


if __name__ == "__main__":
    unittest.main()
