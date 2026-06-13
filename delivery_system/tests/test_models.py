"""
test_models.py — тесты для models.py
"""
import pytest
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from models import Customer, Order, OrderItem, VALID_STATUSES


class TestOrderItem:
    def test_subtotal(self):
        item = OrderItem(product_name="Пицца", quantity=3, price=500.0)
        assert item.subtotal == 1500.0

    def test_to_dict(self):
        item = OrderItem(product_name="Суши", quantity=2, price=200.0, id=1, order_id=5)
        d = item.to_dict()
        assert d["product_name"] == "Суши"
        assert d["quantity"] == 2
        assert d["price"] == 200.0
        assert d["id"] == 1

    def test_from_dict(self):
        d = {"product_name": "Бургер", "quantity": "4", "price": "150.5"}
        item = OrderItem.from_dict(d)
        assert item.product_name == "Бургер"
        assert item.quantity == 4
        assert item.price == 150.5

    def test_from_dict_with_ids(self):
        d = {"id": 10, "order_id": 3, "product_name": "Рис", "quantity": 1, "price": 100}
        item = OrderItem.from_dict(d)
        assert item.id == 10
        assert item.order_id == 3


class TestCustomer:
    def test_defaults(self):
        c = Customer(name="Иван")
        assert c.phone == ""
        assert c.address == ""
        assert c.id is None

    def test_to_dict(self):
        c = Customer(id=1, name="Мария", phone="+7999", address="Москва")
        d = c.to_dict()
        assert d == {"id": 1, "name": "Мария", "phone": "+7999", "address": "Москва"}

    def test_from_dict(self):
        d = {"id": 2, "name": "Петр", "phone": "+7000", "address": "СПб"}
        c = Customer.from_dict(d)
        assert c.id == 2
        assert c.name == "Петр"

    def test_from_dict_optional_fields(self):
        c = Customer.from_dict({"name": "Анна"})
        assert c.phone == ""
        assert c.address == ""


class TestOrder:
    def _make_order(self, status="новый", total=1000.0):
        return Order(customer_id=1, order_date="2025-01-01", status=status, total=total)

    def test_validate_ok(self):
        o = self._make_order()
        o.validate()  # нет исключений

    def test_validate_bad_status(self):
        o = self._make_order(status="неизвестный")
        with pytest.raises(ValueError, match="Недопустимый статус"):
            o.validate()

    def test_validate_negative_total(self):
        o = self._make_order(total=-1.0)
        with pytest.raises(ValueError, match="отрицательной"):
            o.validate()

    def test_all_statuses_valid(self):
        for s in VALID_STATUSES:
            o = self._make_order(status=s)
            o.validate()

    def test_to_dict(self):
        o = Order(id=5, customer_id=2, order_date="2025-06-01",
                  status="выполнен", total=2500.0)
        d = o.to_dict()
        assert d["id"] == 5
        assert d["status"] == "выполнен"
        assert d["items"] == []

    def test_from_dict(self):
        d = {
            "id": 3,
            "customer_id": 1,
            "order_date": "2025-03-15",
            "status": "в доставке",
            "total": "1800",
            "items": [{"product_name": "Торт", "quantity": 1, "price": 1800}],
        }
        o = Order.from_dict(d)
        assert o.id == 3
        assert o.status == "в доставке"
        assert len(o.items) == 1
        assert o.items[0].product_name == "Торт"

    def test_from_dict_no_items(self):
        d = {"customer_id": 1, "order_date": "2025-01-01",
             "status": "новый", "total": 500}
        o = Order.from_dict(d)
        assert o.items == []
