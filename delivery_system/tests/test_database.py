"""
test_database.py — тесты слоя базы данных (SQLite).
Используется временная БД в памяти / tmp-файле.
"""
import os
import sys
import tempfile
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from database import SQLiteDB
from models import Customer, Order, OrderItem


@pytest.fixture
def db():
    """Создаём временную SQLite БД для каждого теста."""
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        path = f.name
    db = SQLiteDB(db_path=path)
    yield db
    os.unlink(path)


@pytest.fixture
def sample_customer(db):
    c = Customer(name="Иван Иванов", phone="+79001234567", address="Москва, ул. Ленина 1")
    return db.add_customer(c)


@pytest.fixture
def sample_order(db, sample_customer):
    order = Order(
        customer_id=sample_customer.id,
        order_date="2025-06-01",
        status="новый",
        total=1500.0,
        items=[OrderItem(product_name="Пицца", quantity=2, price=750.0)],
    )
    return db.add_order(order)


# ── Клиенты ──────────────────────────────────────────────────────────────────

class TestCustomersCRUD:
    def test_add_and_get(self, db):
        c = db.add_customer(Customer(name="Мария", phone="+70000000000", address="СПб"))
        assert c.id is not None
        fetched = db.get_customer(c.id)
        assert fetched.name == "Мария"
        assert fetched.phone == "+70000000000"

    def test_get_all(self, db):
        db.add_customer(Customer(name="Алиса"))
        db.add_customer(Customer(name="Боб"))
        customers = db.get_customers()
        assert len(customers) == 2

    def test_update(self, db, sample_customer):
        sample_customer.name = "Изменённое имя"
        sample_customer.address = "Новый адрес"
        db.update_customer(sample_customer)
        updated = db.get_customer(sample_customer.id)
        assert updated.name == "Изменённое имя"
        assert updated.address == "Новый адрес"

    def test_delete_without_orders(self, db):
        c = db.add_customer(Customer(name="Временный"))
        db.delete_customer(c.id)
        assert db.get_customer(c.id) is None

    def test_delete_with_orders_raises(self, db, sample_customer, sample_order):
        with pytest.raises(ValueError, match="заказы"):
            db.delete_customer(sample_customer.id)

    def test_get_nonexistent(self, db):
        assert db.get_customer(9999) is None


# ── Заказы ───────────────────────────────────────────────────────────────────

class TestOrdersCRUD:
    def test_add_and_get(self, db, sample_customer):
        order = Order(customer_id=sample_customer.id, order_date="2025-01-15",
                      status="новый", total=800.0,
                      items=[OrderItem(product_name="Суши", quantity=1, price=800.0)])
        o = db.add_order(order)
        assert o.id is not None
        fetched = db.get_order(o.id)
        assert fetched.total == 800.0
        assert len(fetched.items) == 1
        assert fetched.items[0].product_name == "Суши"

    def test_get_all(self, db, sample_customer):
        for i in range(3):
            db.add_order(Order(customer_id=sample_customer.id,
                               order_date=f"2025-0{i+1}-01",
                               status="новый", total=100.0 * (i + 1)))
        orders = db.get_orders()
        assert len(orders) == 3

    def test_filter_by_status(self, db, sample_customer):
        db.add_order(Order(customer_id=sample_customer.id, order_date="2025-02-01",
                           status="выполнен", total=500.0))
        db.add_order(Order(customer_id=sample_customer.id, order_date="2025-02-02",
                           status="новый", total=300.0))
        completed = db.get_orders(status="выполнен")
        assert len(completed) == 1

    def test_filter_by_date(self, db, sample_customer):
        db.add_order(Order(customer_id=sample_customer.id, order_date="2025-01-10",
                           status="новый", total=100.0))
        db.add_order(Order(customer_id=sample_customer.id, order_date="2025-06-10",
                           status="новый", total=200.0))
        filtered = db.get_orders(date_from="2025-06-01")
        assert len(filtered) == 1
        assert filtered[0].total == 200.0

    def test_update(self, db, sample_order):
        sample_order.status = "выполнен"
        sample_order.total = 2000.0
        db.update_order(sample_order)
        updated = db.get_order(sample_order.id)
        assert updated.status == "выполнен"
        assert updated.total == 2000.0

    def test_delete(self, db, sample_order):
        oid = sample_order.id
        db.delete_order(oid)
        assert db.get_order(oid) is None

    def test_invalid_status_raises(self, db, sample_customer):
        with pytest.raises(ValueError):
            db.add_order(Order(customer_id=sample_customer.id, order_date="2025-01-01",
                               status="неверный", total=100.0))

    def test_get_nonexistent(self, db):
        assert db.get_order(9999) is None


# ── Аналитика ────────────────────────────────────────────────────────────────

class TestAnalytics:
    def test_count_by_status(self, db, sample_customer):
        db.add_order(Order(customer_id=sample_customer.id, order_date="2025-01-01",
                           status="новый", total=100.0))
        db.add_order(Order(customer_id=sample_customer.id, order_date="2025-01-02",
                           status="выполнен", total=200.0))
        counts = db.count_by_status()
        assert counts["новый"] == 1
        assert counts["выполнен"] == 1
        assert counts["в доставке"] == 0

    def test_top_customers(self, db):
        c1 = db.add_customer(Customer(name="Богатый"))
        c2 = db.add_customer(Customer(name="Бедный"))
        db.add_order(Order(customer_id=c1.id, order_date="2025-01-01",
                           status="выполнен", total=9999.0))
        db.add_order(Order(customer_id=c2.id, order_date="2025-01-01",
                           status="выполнен", total=10.0))
        top = db.top_customers(2)
        assert top[0]["name"] == "Богатый"
        assert top[0]["total"] == 9999.0

    def test_revenue_invalid_period(self, db):
        with pytest.raises(ValueError):
            db.revenue_for_period("quarter")
