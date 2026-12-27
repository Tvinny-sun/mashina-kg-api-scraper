import sqlite3
from collections.abc import Iterator
from pathlib import Path


class ScraperStorage:

    def __init__(self, db_path: str = "output/mashina_cars.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        self._init_tables()

    def _init_tables(self) -> None:
        with self.conn:
            self.conn.execute("""
                CREATE TABLE IF NOT EXISTS cars (
                    id INTEGER PRIMARY KEY,
                    brand TEXT,
                    model TEXT,
                    year INTEGER,
                    title TEXT,
                    price REAL,
                    currency TEXT,
                    url TEXT
                )
            """)
            self.conn.execute("""
                CREATE TABLE IF NOT EXISTS state (
                    key TEXT PRIMARY KEY,
                    value TEXT
                )
            """)

    @staticmethod
    def _state_key(category_id: int) -> str:
        return f"last_page_cat_{category_id}"

    def get_last_page(self, category_id: int = 1) -> int:
        cur = self.conn.execute(
            "SELECT value FROM state WHERE key = ?",
            (self._state_key(category_id),),
        )
        row = cur.fetchone()
        return int(row["value"]) if row else 0

    def save_checkpoint(
        self,
        cars: list[dict],
        page: int,
        category_id: int = 1,
    ) -> None:
        with self.conn:
            for car in cars:
                if not car.get("id"):
                    continue
                self.conn.execute(
                    """
                    INSERT INTO cars (id, brand, model, year, title, price, currency, url)
                    VALUES (:id, :brand, :model, :year, :title, :price, :currency, :url)
                    ON CONFLICT(id) DO UPDATE SET
                        brand = excluded.brand,
                        model = excluded.model,
                        year = excluded.year,
                        title = excluded.title,
                        price = excluded.price,
                        currency = excluded.currency,
                        url = excluded.url
                    """,
                    car,
                )
            self.conn.execute(
                """
                INSERT INTO state (key, value)
                VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
                """,
                (self._state_key(category_id), str(page)),
            )

    def reset_state(self, category_id: int | None = None) -> None:
        with self.conn:
            if category_id is not None:
                self.conn.execute(
                    "DELETE FROM state WHERE key = ?",
                    (self._state_key(category_id),),
                )
            else:
                self.conn.execute(
                    "DELETE FROM state WHERE key LIKE 'last_page_cat_%' OR key = 'last_page'"
                )

    def get_all_cars(self) -> list[dict]:
        cur = self.conn.execute("SELECT * FROM cars ORDER BY id DESC")
        return [dict(row) for row in cur.fetchall()]

    def iter_cars(self, batch_size: int = 5000) -> Iterator[dict]:
        cur = self.conn.execute("SELECT * FROM cars ORDER BY id DESC")
        while batch := cur.fetchmany(batch_size):
            for row in batch:
                yield dict(row)

    def count_cars(self) -> int:
        cur = self.conn.execute("SELECT COUNT(*) AS cnt FROM cars")
        return int(cur.fetchone()["cnt"])

    def close(self) -> None:
        self.conn.close()
