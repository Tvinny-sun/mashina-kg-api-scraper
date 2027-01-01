import sqlite3
from collections.abc import Iterator
from pathlib import Path

from src.config import ITEMS_SCHEMA, PROJECT_NAME


class ScraperStorage:
    def __init__(
        self,
        db_path: str = f"output/{PROJECT_NAME}.db",
        schema: dict[str, str] = ITEMS_SCHEMA,
        table_name: str = "items",
    ):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.schema = schema
        self.table_name = table_name
        self.columns = list(schema.keys())

        self.conn = sqlite3.connect(self.db_path, timeout=30.0)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL;")
        self.conn.execute("PRAGMA synchronous=NORMAL;")
        self._init_tables()

    @staticmethod
    def _quote_ident(name: str) -> str:
        escaped = name.replace('"', '""')
        return f'"{escaped}"'

    def _init_tables(self) -> None:
        tbl = self._quote_ident(self.table_name)
        idx = self._quote_ident(f"idx_{self.table_name}_category")
        cat_col = self._quote_ident("category_id")
        cols_sql = ",\n                ".join(
            f"{self._quote_ident(col)} {col_type}" for col, col_type in self.schema.items()
        )
        with self.conn:
            self.conn.execute(f"""
                CREATE TABLE IF NOT EXISTS {tbl} (
                    {cols_sql}
                )
            """)
            self.conn.execute("""
                CREATE TABLE IF NOT EXISTS state (
                    key TEXT PRIMARY KEY,
                    value TEXT
                )
            """)
            self._migrate_schema()
            if "category_id" in self.schema:
                self.conn.execute(
                    f"CREATE INDEX IF NOT EXISTS {idx} "
                    f"ON {tbl}({cat_col})"
                )

    def _migrate_schema(self) -> None:
        tbl = self._quote_ident(self.table_name)
        cur = self.conn.execute(f"PRAGMA table_info({tbl})")
        existing_cols = {row["name"] for row in cur.fetchall()}
        for col, col_type in self.schema.items():
            if col not in existing_cols:
                clean_type = col_type.replace("PRIMARY KEY", "").strip()
                col_ident = self._quote_ident(col)
                self.conn.execute(
                    f"ALTER TABLE {tbl} ADD COLUMN {col_ident} {clean_type}"
                )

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

    def _build_upsert_sql(self) -> str:
        tbl = self._quote_ident(self.table_name)
        id_col = self._quote_ident("id")
        cols_str = ", ".join(self._quote_ident(col) for col in self.columns)
        placeholders = ", ".join(f":{col}" for col in self.columns)
        update_cols = [col for col in self.columns if col != "id"]
        updates = ", ".join(
            f"{self._quote_ident(col)} = excluded.{self._quote_ident(col)}"
            for col in update_cols
        )
        return f"""
            INSERT INTO {tbl} ({cols_str})
            VALUES ({placeholders})
            ON CONFLICT({id_col}) DO UPDATE SET {updates}
        """

    def save_checkpoint(
        self,
        items: list[dict],
        page: int,
        category_id: int = 1,
        page_size: int = 50,
        update_checkpoint: bool = True,
    ) -> None:
        upsert_sql = self._build_upsert_sql()
        has_cat = "category_id" in self.schema

        rows_to_upsert: list[dict] = []
        for item in items:
            if item.get("id") is None:
                continue
            row_data = {col: item.get(col) for col in self.columns}
            if has_cat and row_data.get("category_id") is None:
                row_data["category_id"] = category_id
            rows_to_upsert.append(row_data)

        with self.conn:
            if rows_to_upsert:
                self.conn.executemany(upsert_sql, rows_to_upsert)
            if update_checkpoint:
                self.conn.execute(
                    """
                    INSERT INTO state (key, value)
                    VALUES (?, ?)
                    ON CONFLICT(key) DO UPDATE SET value = excluded.value
                    """,
                    (self._state_key(category_id, page_size), str(page)),
                )

    def has_all_ids(
        self, item_ids: list[int | str], category_id: int | None = None
    ) -> bool:
        unique_ids = list(set(item_ids))
        if not unique_ids:
            return False

        tbl = self._quote_ident(self.table_name)
        id_col = self._quote_ident("id")
        cat_col = self._quote_ident("category_id")

        found = 0
        chunk_size = 500
        has_cat = category_id is not None and "category_id" in self.schema

        for i in range(0, len(unique_ids), chunk_size):
            chunk = unique_ids[i : i + chunk_size]
            placeholders = ", ".join("?" for _ in chunk)
            if has_cat:
                cur = self.conn.execute(
                    f"SELECT COUNT({id_col}) AS cnt FROM {tbl} "
                    f"WHERE {cat_col} = ? AND {id_col} IN ({placeholders})",
                    (category_id, *chunk),
                )
            else:
                cur = self.conn.execute(
                    f"SELECT COUNT({id_col}) AS cnt FROM {tbl} WHERE {id_col} IN ({placeholders})",
                    tuple(chunk),
                )
            found += int(cur.fetchone()["cnt"])

        return found == len(unique_ids)

    def reset_state(
        self, category_id: int | None = None, purge_data: bool = False
    ) -> None:
        tbl = self._quote_ident(self.table_name)
        cat_col = self._quote_ident("category_id")
        with self.conn:
            if category_id is not None:
                self.conn.execute(
                    "DELETE FROM state WHERE key LIKE ? OR key = ?",
                    (f"last_page_cat_{category_id}_size_%", f"last_page_cat_{category_id}"),
                )
                if purge_data and "category_id" in self.schema:
                    self.conn.execute(
                        f"DELETE FROM {tbl} WHERE {cat_col} = ?",
                        (category_id,),
                    )
            else:
                self.conn.execute(
                    "DELETE FROM state WHERE key LIKE 'last_page_cat_%' OR key = 'last_page'"
                )
                if purge_data:
                    self.conn.execute(f"DELETE FROM {tbl}")

    def get_all_items(self, category_id: int | None = None) -> list[dict]:
        return list(self.iter_items(category_id=category_id))

    def iter_items(
        self,
        batch_size: int = 5000,
        category_id: int | None = None,
    ) -> Iterator[dict]:
        tbl = self._quote_ident(self.table_name)
        id_col = self._quote_ident("id")
        cat_col = self._quote_ident("category_id")
        if category_id is not None and "category_id" in self.schema:
            cur = self.conn.execute(
                f"SELECT * FROM {tbl} WHERE {cat_col} = ? ORDER BY {id_col} ASC",
                (category_id,),
            )
        else:
            cur = self.conn.execute(f"SELECT * FROM {tbl} ORDER BY {id_col} ASC")

        while batch := cur.fetchmany(batch_size):
            for row in batch:
                yield dict(row)

    def count_items(self, category_id: int | None = None) -> int:
        tbl = self._quote_ident(self.table_name)
        cat_col = self._quote_ident("category_id")
        if category_id is not None and "category_id" in self.schema:
            cur = self.conn.execute(
                f"SELECT COUNT(*) AS cnt FROM {tbl} WHERE {cat_col} = ?",
                (category_id,),
            )
        else:
            cur = self.conn.execute(f"SELECT COUNT(*) AS cnt FROM {tbl}")
        return int(cur.fetchone()["cnt"])

    def close(self) -> None:
        self.conn.close()

    def __enter__(self) -> "ScraperStorage":
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()

