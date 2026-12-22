import sqlite3
from decimal import Decimal

SCHEMA = """
CREATE TABLE IF NOT EXISTS products (
    id     INTEGER PRIMARY KEY,
    url    TEXT NOT NULL UNIQUE,
    name   TEXT NOT NULL,
    target TEXT
);
CREATE TABLE IF NOT EXISTS prices (
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    price      TEXT NOT NULL,
    currency   TEXT NOT NULL,
    seen_at    TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_prices_product ON prices(product_id, seen_at);
"""


class DuplicateUrl(Exception):
    pass


class Storage:
    """Fiyatlar float yuvarlamasından etkilenmesin diye metin olarak saklanır."""

    def __init__(self, path):
        self._db = sqlite3.connect(path)
        self._db.row_factory = sqlite3.Row
        self._db.execute("PRAGMA foreign_keys = ON")
        self._db.executescript(SCHEMA)

    def close(self):
        self._db.close()

    def add(self, url, product, target, seen_at):
        try:
            with self._db:
                cursor = self._db.execute(
                    "INSERT INTO products (url, name, target) VALUES (?, ?, ?)",
                    (url, product.name, None if target is None else str(target)),
                )
                self._insert_price(cursor.lastrowid, product, seen_at)
        except sqlite3.IntegrityError as error:
            raise DuplicateUrl(url) from error
        return cursor.lastrowid

    def record(self, product_id, product, seen_at):
        with self._db:
            self._insert_price(product_id, product, seen_at)

    def _insert_price(self, product_id, product, seen_at):
        self._db.execute(
            "INSERT INTO prices VALUES (?, ?, ?, ?)",
            (product_id, str(product.price), product.currency, seen_at.isoformat(timespec="seconds")),
        )

    def remove(self, product_id):
        with self._db:
            return self._db.execute("DELETE FROM products WHERE id = ?", (product_id,)).rowcount == 1

    def products(self):
        """Her ürünü son kaydedilen fiyatıyla döndürür."""
        rows = self._db.execute(
            """
            SELECT p.id, p.url, p.name, p.target, r.price, r.currency, r.seen_at
            FROM products p
            JOIN prices r ON r.rowid = (SELECT MAX(rowid) FROM prices WHERE product_id = p.id)
            ORDER BY p.id
            """
        )
        return [
            {**row, "price": Decimal(row["price"]), "target": Decimal(row["target"]) if row["target"] else None}
            for row in map(dict, rows)
        ]

    def history(self, product_id):
        rows = self._db.execute(
            "SELECT price, currency, seen_at FROM prices WHERE product_id = ? ORDER BY rowid", (product_id,)
        )
        return [(Decimal(row["price"]), row["currency"], row["seen_at"]) for row in rows]
