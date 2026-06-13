"""
database.py — слой доступа к данным.

Поддерживает два бэкенда:
  - "sqlite"  → SQLiteDB  (sqlite3, файл data/delivery.db)
  - "tinydb"  → TinyDBManager (tinydb, файл data/tinydb.json)

Использование:
    from database import get_db
    db = get_db("sqlite")   # или "tinydb"
"""
from __future__ import annotations

import os
import sqlite3
from abc import ABC, abstractmethod
from datetime import datetime, date, timedelta
from typing import List, Optional, Dict, Any

from models import Customer, Order, OrderItem, VALID_STATUSES
from logger_config import setup_logger

logger = setup_logger("db")

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
SQLITE_PATH = os.path.join(DATA_DIR, "delivery.db")
TINYDB_PATH = os.path.join(DATA_DIR, "tinydb.json")


# ──────────────────────────────────────────────────────────────────────────────
# Абстрактный интерфейс
# ──────────────────────────────────────────────────────────────────────────────

class BaseDB(ABC):
    # ── Клиенты ──────────────────────────────────────────────────────────────
    @abstractmethod
    def add_customer(self, customer: Customer) -> Customer: ...

    @abstractmethod
    def get_customers(self) -> List[Customer]: ...

    @abstractmethod
    def get_customer(self, customer_id: int) -> Optional[Customer]: ...

    @abstractmethod
    def update_customer(self, customer: Customer) -> None: ...

    @abstractmethod
    def delete_customer(self, customer_id: int) -> None: ...

    # ── Заказы ───────────────────────────────────────────────────────────────
    @abstractmethod
    def add_order(self, order: Order) -> Order: ...

    @abstractmethod
    def get_orders(self, status: Optional[str] = None,
                   date_from: Optional[str] = None,
                   date_to: Optional[str] = None) -> List[Order]: ...

    @abstractmethod
    def get_order(self, order_id: int) -> Optional[Order]: ...

    @abstractmethod
    def update_order(self, order: Order) -> None: ...

    @abstractmethod
    def delete_order(self, order_id: int) -> None: ...

    # ── Аналитика ─────────────────────────────────────────────────────────────
    @abstractmethod
    def count_by_status(self) -> Dict[str, int]: ...

    @abstractmethod
    def top_customers(self, n: int = 3) -> List[Dict[str, Any]]: ...

    @abstractmethod
    def revenue_for_period(self, period: str) -> float: ...


# ──────────────────────────────────────────────────────────────────────────────
# SQLite реализация
# ──────────────────────────────────────────────────────────────────────────────

class SQLiteDB(BaseDB):
    def __init__(self, db_path: str = SQLITE_PATH):
        os.makedirs(DATA_DIR, exist_ok=True)
        self._path = db_path
        self._init_schema()
        logger.info("SQLiteDB инициализирована: %s", db_path)

    def _connect(self):
        conn = sqlite3.connect(self._path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def _init_schema(self):
        with self._connect() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS customers (
                    id      INTEGER PRIMARY KEY AUTOINCREMENT,
                    name    TEXT NOT NULL,
                    phone   TEXT DEFAULT '',
                    address TEXT DEFAULT ''
                );
                CREATE TABLE IF NOT EXISTS orders (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    customer_id INTEGER NOT NULL REFERENCES customers(id) ON DELETE RESTRICT,
                    order_date  TEXT NOT NULL,
                    status      TEXT NOT NULL CHECK(status IN
                                    ('новый','в доставке','выполнен','отменён')),
                    total       REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS order_items (
                    id           INTEGER PRIMARY KEY AUTOINCREMENT,
                    order_id     INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
                    product_name TEXT NOT NULL,
                    quantity     INTEGER NOT NULL,
                    price        REAL NOT NULL
                );
            """)

    # ── Клиенты ──────────────────────────────────────────────────────────────

    def add_customer(self, customer: Customer) -> Customer:
        with self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO customers (name, phone, address) VALUES (?, ?, ?)",
                (customer.name, customer.phone, customer.address),
            )
            customer.id = cur.lastrowid
        logger.info("Добавлен клиент id=%s name=%s", customer.id, customer.name)
        return customer

    def get_customers(self) -> List[Customer]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM customers ORDER BY name").fetchall()
        return [Customer(id=r["id"], name=r["name"], phone=r["phone"], address=r["address"])
                for r in rows]

    def get_customer(self, customer_id: int) -> Optional[Customer]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM customers WHERE id=?", (customer_id,)).fetchone()
        if not row:
            return None
        return Customer(id=row["id"], name=row["name"], phone=row["phone"], address=row["address"])

    def update_customer(self, customer: Customer) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE customers SET name=?, phone=?, address=? WHERE id=?",
                (customer.name, customer.phone, customer.address, customer.id),
            )
        logger.info("Обновлён клиент id=%s", customer.id)

    def delete_customer(self, customer_id: int) -> None:
        with self._connect() as conn:
            has_orders = conn.execute(
                "SELECT 1 FROM orders WHERE customer_id=? LIMIT 1", (customer_id,)
            ).fetchone()
            if has_orders:
                raise ValueError("Нельзя удалить клиента — у него есть заказы")
            conn.execute("DELETE FROM customers WHERE id=?", (customer_id,))
        logger.info("Удалён клиент id=%s", customer_id)

    # ── Заказы ───────────────────────────────────────────────────────────────

    def add_order(self, order: Order) -> Order:
        order.validate()
        with self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO orders (customer_id, order_date, status, total) VALUES (?,?,?,?)",
                (order.customer_id, order.order_date, order.status, order.total),
            )
            order.id = cur.lastrowid
            for item in order.items:
                ic = conn.execute(
                    "INSERT INTO order_items (order_id, product_name, quantity, price) "
                    "VALUES (?,?,?,?)",
                    (order.id, item.product_name, item.quantity, item.price),
                )
                item.id = ic.lastrowid
                item.order_id = order.id
        logger.info("Добавлен заказ id=%s customer_id=%s", order.id, order.customer_id)
        return order

    def _load_items(self, conn, order_id: int) -> List[OrderItem]:
        rows = conn.execute(
            "SELECT * FROM order_items WHERE order_id=?", (order_id,)
        ).fetchall()
        return [OrderItem(id=r["id"], order_id=r["order_id"], product_name=r["product_name"],
                          quantity=r["quantity"], price=r["price"]) for r in rows]

    def get_orders(self, status: Optional[str] = None,
                   date_from: Optional[str] = None,
                   date_to: Optional[str] = None) -> List[Order]:
        sql = ("SELECT o.*, c.name AS customer_name "
               "FROM orders o LEFT JOIN customers c ON c.id=o.customer_id WHERE 1=1")
        params: list = []
        if status:
            sql += " AND o.status=?"; params.append(status)
        if date_from:
            sql += " AND o.order_date>=?"; params.append(date_from)
        if date_to:
            sql += " AND o.order_date<=?"; params.append(date_to)
        sql += " ORDER BY o.order_date DESC"
        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
            orders = []
            for r in rows:
                items = self._load_items(conn, r["id"])
                orders.append(Order(
                    id=r["id"], customer_id=r["customer_id"],
                    order_date=r["order_date"], status=r["status"],
                    total=r["total"], items=items,
                    customer_name=r["customer_name"],
                ))
        return orders

    def get_order(self, order_id: int) -> Optional[Order]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT o.*, c.name AS customer_name "
                "FROM orders o LEFT JOIN customers c ON c.id=o.customer_id WHERE o.id=?",
                (order_id,),
            ).fetchone()
            if not row:
                return None
            items = self._load_items(conn, order_id)
        return Order(id=row["id"], customer_id=row["customer_id"],
                     order_date=row["order_date"], status=row["status"],
                     total=row["total"], items=items, customer_name=row["customer_name"])

    def update_order(self, order: Order) -> None:
        order.validate()
        with self._connect() as conn:
            conn.execute(
                "UPDATE orders SET customer_id=?, order_date=?, status=?, total=? WHERE id=?",
                (order.customer_id, order.order_date, order.status, order.total, order.id),
            )
            conn.execute("DELETE FROM order_items WHERE order_id=?", (order.id,))
            for item in order.items:
                ic = conn.execute(
                    "INSERT INTO order_items (order_id, product_name, quantity, price) "
                    "VALUES (?,?,?,?)",
                    (order.id, item.product_name, item.quantity, item.price),
                )
                item.id = ic.lastrowid
        logger.info("Обновлён заказ id=%s", order.id)

    def delete_order(self, order_id: int) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM orders WHERE id=?", (order_id,))
        logger.info("Удалён заказ id=%s", order_id)

    # ── Аналитика ─────────────────────────────────────────────────────────────

    def count_by_status(self) -> Dict[str, int]:
        result = {s: 0 for s in VALID_STATUSES}
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT status, COUNT(*) AS cnt FROM orders GROUP BY status"
            ).fetchall()
        for r in rows:
            result[r["status"]] = r["cnt"]
        return result

    def top_customers(self, n: int = 3) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT c.name, SUM(o.total) AS total "
                "FROM orders o JOIN customers c ON c.id=o.customer_id "
                "GROUP BY c.id ORDER BY total DESC LIMIT ?", (n,)
            ).fetchall()
        return [{"name": r["name"], "total": r["total"]} for r in rows]

    def revenue_for_period(self, period: str) -> float:
        today = date.today()
        if period == "day":
            date_from = today.isoformat()
        elif period == "week":
            date_from = (today - timedelta(days=7)).isoformat()
        elif period == "month":
            date_from = today.replace(day=1).isoformat()
        else:
            raise ValueError(f"Неизвестный период: {period!r}. Допустимые: day, week, month")
        with self._connect() as conn:
            row = conn.execute(
                "SELECT COALESCE(SUM(total),0) AS rev FROM orders WHERE order_date>=?",
                (date_from,),
            ).fetchone()
        return float(row["rev"])


# ──────────────────────────────────────────────────────────────────────────────
# TinyDB реализация
# ──────────────────────────────────────────────────────────────────────────────

class TinyDBManager(BaseDB):
    def __init__(self, db_path: str = TINYDB_PATH):
        try:
            from tinydb import TinyDB, Query
            from tinydb.storages import JSONStorage
            from tinydb.middlewares import CachingMiddleware
        except ImportError:
            raise ImportError("Установите tinydb: pip install tinydb")

        os.makedirs(DATA_DIR, exist_ok=True)
        self._db = TinyDB(db_path, sort_keys=True, indent=2, separators=(',', ': '))
        self._customers = self._db.table("customers")
        self._orders = self._db.table("orders")
        self._Query = Query
        logger.info("TinyDBManager инициализирован: %s", db_path)

    def _next_id(self, table) -> int:
        rows = table.all()
        return max((r.get("id", 0) for r in rows), default=0) + 1

    # ── Клиенты ──────────────────────────────────────────────────────────────

    def add_customer(self, customer: Customer) -> Customer:
        customer.id = self._next_id(self._customers)
        self._customers.insert(customer.to_dict())
        logger.info("TinyDB: добавлен клиент id=%s", customer.id)
        return customer

    def get_customers(self) -> List[Customer]:
        return sorted(
            [Customer.from_dict(r) for r in self._customers.all()],
            key=lambda c: c.name,
        )

    def get_customer(self, customer_id: int) -> Optional[Customer]:
        Q = self._Query()
        rows = self._customers.search(Q.id == customer_id)
        return Customer.from_dict(rows[0]) if rows else None

    def update_customer(self, customer: Customer) -> None:
        Q = self._Query()
        self._customers.update(customer.to_dict(), Q.id == customer.id)
        logger.info("TinyDB: обновлён клиент id=%s", customer.id)

    def delete_customer(self, customer_id: int) -> None:
        Q = self._Query()
        if self._orders.search(Q.customer_id == customer_id):
            raise ValueError("Нельзя удалить клиента — у него есть заказы")
        self._customers.remove(Q.id == customer_id)
        logger.info("TinyDB: удалён клиент id=%s", customer_id)

    # ── Заказы ───────────────────────────────────────────────────────────────

    def add_order(self, order: Order) -> Order:
        order.validate()
        order.id = self._next_id(self._orders)
        for i, item in enumerate(order.items, start=1):
            item.id = i
            item.order_id = order.id
        self._orders.insert(order.to_dict())
        logger.info("TinyDB: добавлен заказ id=%s", order.id)
        return order

    def get_orders(self, status: Optional[str] = None,
                   date_from: Optional[str] = None,
                   date_to: Optional[str] = None) -> List[Order]:
        rows = self._orders.all()
        result = []
        for r in rows:
            if status and r["status"] != status:
                continue
            if date_from and r["order_date"] < date_from:
                continue
            if date_to and r["order_date"] > date_to:
                continue
            order = Order.from_dict(r)
            # подгружаем имя клиента
            c = self.get_customer(order.customer_id)
            order.customer_name = c.name if c else "—"
            result.append(order)
        return sorted(result, key=lambda o: o.order_date, reverse=True)

    def get_order(self, order_id: int) -> Optional[Order]:
        Q = self._Query()
        rows = self._orders.search(Q.id == order_id)
        if not rows:
            return None
        order = Order.from_dict(rows[0])
        c = self.get_customer(order.customer_id)
        order.customer_name = c.name if c else "—"
        return order

    def update_order(self, order: Order) -> None:
        order.validate()
        Q = self._Query()
        self._orders.update(order.to_dict(), Q.id == order.id)
        logger.info("TinyDB: обновлён заказ id=%s", order.id)

    def delete_order(self, order_id: int) -> None:
        Q = self._Query()
        self._orders.remove(Q.id == order_id)
        logger.info("TinyDB: удалён заказ id=%s", order_id)

    # ── Аналитика ─────────────────────────────────────────────────────────────

    def count_by_status(self) -> Dict[str, int]:
        result = {s: 0 for s in VALID_STATUSES}
        for r in self._orders.all():
            s = r.get("status")
            if s in result:
                result[s] += 1
        return result

    def top_customers(self, n: int = 3) -> List[Dict[str, Any]]:
        totals: Dict[int, float] = {}
        for r in self._orders.all():
            cid = r["customer_id"]
            totals[cid] = totals.get(cid, 0.0) + r["total"]
        ranked = sorted(totals.items(), key=lambda x: x[1], reverse=True)[:n]
        result = []
        for cid, total in ranked:
            c = self.get_customer(cid)
            result.append({"name": c.name if c else str(cid), "total": total})
        return result

    def revenue_for_period(self, period: str) -> float:
        today = date.today()
        if period == "day":
            date_from = today.isoformat()
        elif period == "week":
            date_from = (today - timedelta(days=7)).isoformat()
        elif period == "month":
            date_from = today.replace(day=1).isoformat()
        else:
            raise ValueError(f"Неизвестный период: {period!r}")
        total = sum(
            r["total"] for r in self._orders.all()
            if r.get("order_date", "") >= date_from
        )
        return float(total)


# ──────────────────────────────────────────────────────────────────────────────
# Фабрика
# ──────────────────────────────────────────────────────────────────────────────

def get_db(backend: str = "sqlite") -> BaseDB:
    """
    backend: "sqlite" или "tinydb"
    """
    backend = backend.lower()
    if backend == "sqlite":
        return SQLiteDB()
    elif backend == "tinydb":
        return TinyDBManager()
    else:
        raise ValueError(f"Неизвестный бэкенд: {backend!r}. Допустимые: sqlite, tinydb")
