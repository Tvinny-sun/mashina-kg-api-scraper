import sqlite3
from collections.abc import Iterator
from pathlib import Path


class ScraperStorage:

    def __init__(self, db_path: str = "output/mashina_cars.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.db_path, timeout=30.0)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL;")
        self.conn.execute("PRAGMA synchronous=NORMAL;")
        self._init_tables()

    def _init_tables(self) -> None:
        with self.conn:
            self.conn.execute("""
                CREATE TABLE IF NOT EXISTS cars (
                    id INTEGER PRIMARY KEY,
                    category_id INTEGER,
                    brand TEXT,
                    model TEXT,
                    year INTEGER,
                    title TEXT,
                    price REAL,
                    currency TEXT,
                    url TEXT,
                    scraped_at TEXT
                )
            """)
            self.conn.execute("""
                CREATE TABLE IF NOT EXISTS state (
                    key TEXT PRIMARY KEY,
                    value TEXT
                )
            """)
            self._migrate_schema()

    def _migrate_schema(self) -> None:
        cur = self.conn.execute("PRAGMA table_info(cars)")
        existing_cols = {row["name"] for row in cur.fetchall()}
        if "category_id" not in existing_cols:
            self.conn.execute("ALTER TABLE cars ADD COLUMN category_id INTEGER DEFAULT 1")
        if "scraped_at" not in existing_cols:
            self.conn.execute("ALTER TABLE cars ADD COLUMN scraped_at TEXT")

    @staticmethod
    def _state_key(category_id: int, page_size: int = 50) -> str:
        return f"last_page_cat_{category_id}_size_{page_size}"

    def get_last_page(self, category_id: int = 1, page_size: int = 50) -> int:
        cur = self.conn.execute(
            "SELECT value FROM state WHERE key = ?",
            (self._state_key(category_id, page_size),),
        )
        row = cur.fetchone()
        return int(row["value"]) if row else 0

    def save_checkpoint(
        self,
        cars: list[dict],
        page: int,
        category_id: int = 1,
        page_size: int = 50,
    ) -> None:
        with self.conn:
            for car in cars:
                if not car.get("id"):
                    continue
                row_data = {"category_id": category_id, **car}
                self.conn.execute(
                    """
                    INSERT INTO cars (
                        id, category_id, brand, model, year,
                        title, price, currency, url, scraped_at
                    )
                    VALUES (
                        :id, :category_id, :brand, :model, :year,
                        :title, :price, :currency, :url, :scraped_at
                    )
                    ON CONFLICT(id) DO UPDATE SET
                        category_id = excluded.category_id,
                        brand = excluded.brand,
                        model = excluded.model,
                        year = excluded.year,
                        title = excluded.title,
                        price = excluded.price,
                        currency = excluded.currency,
                        url = excluded.url,
                        scraped_at = excluded.scraped_at
                    """,
                    row_data,
                )
            self.conn.execute(
                """
                INSERT INTO state (key, value)
                VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
                """,
                (self._state_key(category_id, page_size), str(page)),
            )

    def reset_state(
        self, category_id: int | None = None, purge_data: bool = False
    ) -> None:
        with self.conn:
            if category_id is not None:
                self.conn.execute(
                    "DELETE FROM state WHERE key LIKE ? OR key = ?",
                    (f"last_page_cat_{category_id}_size_%", f"last_page_cat_{category_id}"),
                )
                if purge_data:
                    self.conn.execute(
                        "DELETE FROM cars WHERE category_id = ?",
                        (category_id,),
                    )
            else:
                self.conn.execute(
                    "DELETE FROM state WHERE key LIKE 'last_page_cat_%' OR key = 'last_page'"
                )
                if purge_data:
                    self.conn.execute("DELETE FROM cars")

    def get_all_cars(self, category_id: int | None = None) -> list[dict]:
        return list(self.iter_cars(category_id=category_id))

    def iter_cars(
        self,
        batch_size: int = 5000,
        category_id: int | None = None,
    ) -> Iterator[dict]:
        if category_id is not None:
            cur = self.conn.execute(
                "SELECT * FROM cars WHERE category_id = ? ORDER BY id ASC",
                (category_id,),
            )
        else:
            cur = self.conn.execute("SELECT * FROM cars ORDER BY id ASC")

        while batch := cur.fetchmany(batch_size):
            for row in batch:
                yield dict(row)

    def count_cars(self, category_id: int | None = None) -> int:
        if category_id is not None:
            cur = self.conn.execute(
                "SELECT COUNT(*) AS cnt FROM cars WHERE category_id = ?",
                (category_id,),
            )
        else:
            cur = self.conn.execute("SELECT COUNT(*) AS cnt FROM cars")
        return int(cur.fetchone()["cnt"])

    def close(self) -> None:
        self.conn.close()
