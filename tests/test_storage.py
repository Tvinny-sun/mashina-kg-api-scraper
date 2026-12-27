import unittest

from src.storage import ScraperStorage


class TestScraperStorage(unittest.TestCase):
    def setUp(self):
        self.schema = {
            "id": "INTEGER PRIMARY KEY",
            "category_id": "INTEGER",
            "title": "TEXT",
            "price": "REAL",
        }
        self.storage = ScraperStorage(db_path=":memory:", schema=self.schema)

    def tearDown(self):
        self.storage.close()

    def test_save_checkpoint_and_upsert(self):
        batch_1 = [
            {"id": 101, "title": "Item A", "price": 1000.0},
            {"id": 102, "title": "Item B", "price": 2000.0},
        ]
        self.storage.save_checkpoint(batch_1, page=1, category_id=1, page_size=50)

        self.assertEqual(self.storage.count_items(category_id=1), 2)
        self.assertEqual(self.storage.get_last_page(category_id=1, page_size=50), 1)

        # Оновлення існуючого запису (id=101) + додавання нового (id=103)
        batch_2 = [
            {"id": 101, "title": "Item A Updated", "price": 1500.0},
            {"id": 103, "title": "Item C", "price": 3000.0},
        ]
        self.storage.save_checkpoint(batch_2, page=2, category_id=1, page_size=50)

        self.assertEqual(self.storage.count_items(category_id=1), 3)
        items = self.storage.get_all_items(category_id=1)
        self.assertEqual(items[0]["title"], "Item A Updated")
        self.assertEqual(items[0]["price"], 1500.0)

    def test_has_all_ids(self):
        batch = [
            {"id": 1, "title": "First", "price": 10.0},
            {"id": 2, "title": "Second", "price": 20.0},
        ]
        self.storage.save_checkpoint(batch, page=1, category_id=1)

        self.assertTrue(self.storage.has_all_ids([1, 2]))
        self.assertFalse(self.storage.has_all_ids([1, 2, 3]))
        self.assertFalse(self.storage.has_all_ids([]))

    def test_reset_and_purge(self):
        batch = [{"id": 55, "title": "Test", "price": 500.0}]
        self.storage.save_checkpoint(batch, page=3, category_id=1)

        # Скидаємо лише чекпоінт, дані лишаються
        self.storage.reset_state(category_id=1, purge_data=False)
        self.assertEqual(self.storage.get_last_page(category_id=1), 0)
        self.assertEqual(self.storage.count_items(category_id=1), 1)

        # Повне очищення категорії
        self.storage.reset_state(category_id=1, purge_data=True)
        self.assertEqual(self.storage.count_items(category_id=1), 0)


if __name__ == "__main__":
    unittest.main()
