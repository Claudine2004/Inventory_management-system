import os
import sqlite3
from pathlib import Path

from werkzeug.security import generate_password_hash


DATABASE = Path(os.environ.get("IMS_DATABASE", Path(__file__).with_name("inventory.db")))


def connect_db():
    DATABASE.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DATABASE, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 10000")
    return connection


def create_tables():
    connection = connect_db()
    try:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT '',
                price REAL NOT NULL CHECK (price >= 0),
                quantity INTEGER NOT NULL DEFAULT 0 CHECK (quantity >= 0),
                min_stock INTEGER NOT NULL DEFAULT 5 CHECK (min_stock >= 0)
            );

            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE RESTRICT,
                type TEXT NOT NULL CHECK (type IN ('stock_in', 'stock_out')),
                quantity INTEGER NOT NULL CHECK (quantity > 0),
                date TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE INDEX IF NOT EXISTS idx_products_name ON products(name);
            CREATE INDEX IF NOT EXISTS idx_transactions_date ON transactions(date);
            """
        )
        user = connection.execute(
            "SELECT id FROM users WHERE username = ?", ("Claudine",)
        ).fetchone()
        if user is None:
            connection.execute(
                "INSERT INTO users (username, password_hash) VALUES (?, ?)",
                ("Claudine", generate_password_hash("password")),
            )
        connection.commit()
    finally:
        connection.close()


def change_stock(product_id, transaction_type, quantity):
    if transaction_type not in {"stock_in", "stock_out"} or quantity <= 0:
        raise ValueError("Choose stock in or stock out and enter a positive quantity.")

    connection = connect_db()
    try:
        connection.execute("BEGIN IMMEDIATE")
        product = connection.execute(
            "SELECT quantity FROM products WHERE id = ?", (product_id,)
        ).fetchone()
        if product is None:
            raise ValueError("Product not found.")
        if transaction_type == "stock_out" and quantity > product["quantity"]:
            raise ValueError("Stock out quantity cannot exceed the available quantity.")

        difference = quantity if transaction_type == "stock_in" else -quantity
        connection.execute(
            "UPDATE products SET quantity = quantity + ? WHERE id = ?",
            (difference, product_id),
        )
        connection.execute(
            "INSERT INTO transactions (product_id, type, quantity) VALUES (?, ?, ?)",
            (product_id, transaction_type, quantity),
        )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
