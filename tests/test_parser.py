import unittest

from src.parser import build_listing_url, guess_model, normalize_brand, parse_car_item


class TestParser(unittest.TestCase):
    def test_brand_normalization(self):
        self.assertEqual(normalize_brand("bmw"), "BMW")
        self.assertEqual(normalize_brand("mercedes-benz"), "Mercedes-Benz")
        self.assertEqual(normalize_brand("toyota"), "Toyota")
        self.assertEqual(normalize_brand(None), "")

    def test_guess_model_from_title(self):
        self.assertEqual(guess_model("BMW X5 2020", "BMW"), "X5")
        self.assertEqual(
            guess_model("Mercedes-Benz E-Class 2018", "Mercedes-Benz"), "E-Class"
        )
        self.assertEqual(guess_model("Toyota", "Toyota"), "")
        self.assertEqual(guess_model("", "BMW"), "")

    def test_build_listing_url(self):
        expected = "https://mashina.kg/details/bmw-x5-12345"
        self.assertEqual(build_listing_url("bmw-x5-12345"), expected)
        self.assertEqual(build_listing_url("/details/bmw-x5-12345/"), expected)
        self.assertEqual(build_listing_url(None), "")

    def test_parse_full_item(self):
        raw = {
            "id": 12345,
            "title": "BMW X5 2020",
            "slug": "bmw-x5-12345",
            "prices": [{"amount": 35000, "currency": "USD"}],
            "analytics_params": {"brand": "bmw", "model": "X5", "year": 2020},
        }
        parsed = parse_car_item(raw, category_id=1)

        self.assertEqual(parsed["id"], 12345)
        self.assertEqual(parsed["category_id"], 1)
        self.assertEqual(parsed["brand"], "BMW")
        self.assertEqual(parsed["model"], "X5")
        self.assertEqual(parsed["year"], 2020)
        self.assertEqual(parsed["price"], 35000.0)
        self.assertEqual(parsed["currency"], "USD")
        self.assertEqual(parsed["url"], "https://mashina.kg/details/bmw-x5-12345")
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
        self.assertEqual(parsed["url"], "")


if __name__ == "__main__":
    unittest.main()
