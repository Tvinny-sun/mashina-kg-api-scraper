import sqlite3
import tempfile
from pathlib import Path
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
            {"id": None, "title": "Invalid", "price": 500.0},
            {"id": 102, "title": "Item B", "price": 2000.0},
        ]
        self.storage.save_checkpoint(batch_1, page=1, category_id=1, page_size=50)
        self.assertEqual(self.storage.count_items(category_id=1), 2)
        self.assertEqual(self.storage.get_last_page(category_id=1, page_size=50), 1)

        batch_2 = [
            {"id": 101, "title": "Item A Updated", "price": 1500.0},
            {"id": 103, "title": "Item C", "price": 3000.0},
        ]
        self.storage.save_checkpoint(batch_2, page=2, category_id=1, page_size=50)
        self.assertEqual(self.storage.count_items(category_id=1), 3)

        items = self.storage.get_all_items(category_id=1)
        self.assertEqual(items[0]["title"], "Item A Updated")
        self.assertEqual(items[0]["price"], 1500.0)

    def test_has_all_ids_with_large_batch_over_sqlite_limit(self):
        large_batch = [{"id": i, "title": f"Car {i}", "price": float(i)} for i in range(1, 1205)]
        self.storage.save_checkpoint(large_batch, page=1, category_id=1)

        all_ids: list[int | str] = list(range(1, 1205))
        self.assertTrue(self.storage.has_all_ids(all_ids))
        self.assertFalse(self.storage.has_all_ids([*all_ids, 99999]))
        self.assertFalse(self.storage.has_all_ids([]))

    def test_schema_migration_and_iter_items(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_file = Path(tmpdir) / "migrate.db"
            old_schema = {"id": "INTEGER PRIMARY KEY", "title": "TEXT"}
            s1 = ScraperStorage(db_path=str(db_file), schema=old_schema)
            s1.save_checkpoint([{"id": 1, "title": "Old"}], page=1)
            s1.close()

            new_schema = {"id": "INTEGER PRIMARY KEY", "title": "TEXT", "city": "TEXT"}
            s2 = ScraperStorage(db_path=str(db_file), schema=new_schema)
            s2.save_checkpoint([{"id": 2, "title": "New", "city": "Bishkek"}], page=2)
            rows = list(s2.iter_items(batch_size=1))
            s2.close()

            self.assertEqual(len(rows), 2)
            self.assertIsNone(rows[0]["city"])
            self.assertEqual(rows[1]["city"], "Bishkek")

    def test_reset_and_purge(self):
        batch = [{"id": 55, "title": "Test", "price": 500.0}]
        self.storage.save_checkpoint(batch, page=3, category_id=1)

        self.storage.reset_state(category_id=1, purge_data=False)
        self.assertEqual(self.storage.get_last_page(category_id=1), 0)
        self.assertEqual(self.storage.count_items(category_id=1), 1)

        self.storage.reset_state(category_id=1, purge_data=True)
        self.assertEqual(self.storage.count_items(category_id=1), 0)

    def test_zero_id_is_saved_and_updated(self):
        self.storage.save_checkpoint(
            [{"id": 0, "title": "Zero ID Car", "price": 100.0}],
            page=1,
            category_id=1,
        )
        self.assertEqual(self.storage.count_items(category_id=1), 1)
        self.assertTrue(self.storage.has_all_ids([0], category_id=1))

        self.storage.save_checkpoint(
            [{"id": 0, "title": "Zero ID Updated", "price": 250.0}],
            page=2,
            category_id=1,
        )
        items = self.storage.get_all_items(category_id=1)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["id"], 0)
        self.assertEqual(items[0]["title"], "Zero ID Updated")
        self.assertEqual(items[0]["price"], 250.0)

    def test_reserved_sql_keywords_in_table_and_columns(self):
        reserved_schema = {
            "id": "INTEGER PRIMARY KEY",
            "category_id": "INTEGER",
            "order": "INTEGER",
            "group": "TEXT",
        }
        with ScraperStorage(
            db_path=":memory:",
            schema=reserved_schema,
            table_name="select",
        ) as custom_storage:
            custom_storage.save_checkpoint(
                [{"id": 1, "order": 10, "group": "SUV"}],
                page=1,
                category_id=1,
            )
            self.assertEqual(custom_storage.count_items(category_id=1), 1)
            self.assertTrue(custom_storage.has_all_ids([1], category_id=1))

            rows = custom_storage.get_all_items(category_id=1)
            self.assertEqual(rows[0]["order"], 10)
            self.assertEqual(rows[0]["group"], "SUV")

            custom_storage.reset_state(category_id=1, purge_data=True)
            self.assertEqual(custom_storage.count_items(category_id=1), 0)

if __name__ == "__main__":
    unittest.main()

