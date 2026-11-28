"""SQLite 저장/불러오기/삭제."""
import sqlite3
from contextlib import contextmanager
from datetime import datetime

import pandas as pd

from config import DB_NAME


@contextmanager
def get_conn():
    """성공 시 commit, 예외 시 rollback, 항상 close."""
    conn = sqlite3.connect(DB_NAME)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def initialize_db():
    with get_conn() as conn:
        conn.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            units_per_case INTEGER,
            box_l REAL, box_w REAL, box_h REAL,
            box_weight REAL,
            cost_krw REAL,
            updated_at TEXT
        )""")
        conn.execute("""
        CREATE TABLE IF NOT EXISTS logistics (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            factory_truck REAL, terminal_fee REAL, export_fee REAL,
            freight_usd REAL, insurance_usd REAL, customs_usd REAL,
            us_inland_usd REAL, warehouse_usd REAL, duty_pct REAL,
            updated_at TEXT
        )""")


PRODUCT_FIELDS = ["name", "units_per_case", "box_l", "box_w", "box_h", "box_weight", "cost_krw"]
LOGISTICS_FIELDS = ["name", "factory_truck", "terminal_fee", "export_fee", "freight_usd",
                    "insurance_usd", "customs_usd", "us_inland_usd", "warehouse_usd", "duty_pct"]


def _upsert(table, fields, data):
    name = str(data.get("name", "")).strip()
    if not name:
        raise ValueError("이름을 입력해주세요.")
    values = [name if f == "name" else data[f] for f in fields]
    cols = ", ".join(fields)
    marks = ", ".join("?" * (len(fields) + 1))
    updates = ", ".join(f"{f}=excluded.{f}" for f in fields[1:] + ["updated_at"])
    with get_conn() as conn:
        conn.execute(
            f"INSERT INTO {table} ({cols}, updated_at) VALUES ({marks}) "
            f"ON CONFLICT(name) DO UPDATE SET {updates}",
            values + [datetime.now().isoformat(timespec="seconds")],
        )


def _load(table):
    with get_conn() as conn:
        return pd.read_sql_query(f"SELECT * FROM {table} ORDER BY name", conn)


def _delete(table, name):
    with get_conn() as conn:
        conn.execute(f"DELETE FROM {table} WHERE name = ?", (name,))


def save_product(data):
    _upsert("products", PRODUCT_FIELDS, data)


def load_products():
    return _load("products")


def delete_product(name):
    _delete("products", name)


def save_logistics(data):
    _upsert("logistics", LOGISTICS_FIELDS, data)


def load_logistics():
    return _load("logistics")


def delete_logistics(name):
    _delete("logistics", name)
