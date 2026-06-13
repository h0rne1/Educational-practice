"""
test_export.py — тесты экспорта/импорта XML и JSON.
"""
import json
import os
import sys
import tempfile
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from data_export import (
    export_to_json, import_from_json,
    export_to_xml, import_from_xml,
    export_orders, import_orders,
    _validate_order_dict,
)
from models import Order, OrderItem


# ── Фикстуры ─────────────────────────────────────────────────────────────────

@pytest.fixture
def sample_orders():
    return [
        Order(
            id=1, customer_id=1, order_date="2025-06-01",
            status="новый", total=1500.0,
            items=[OrderItem(product_name="Пицца", quantity=2, price=750.0)],
        ),
        Order(
            id=2, customer_id=2, order_date="2025-06-02",
            status="выполнен", total=800.0,
            items=[],
        ),
    ]


@pytest.fixture
def tmp_path_file(tmp_path):
    """Фабрика путей к временным файлам."""
    def _make(ext):
        return str(tmp_path / f"test_orders{ext}")
    return _make


# ── JSON ─────────────────────────────────────────────────────────────────────

class TestJSON:
    def test_export_creates_file(self, sample_orders, tmp_path_file):
        path = tmp_path_file(".json")
        export_to_json(sample_orders, path)
        assert os.path.exists(path)

    def test_export_content(self, sample_orders, tmp_path_file):
        path = tmp_path_file(".json")
        export_to_json(sample_orders, path)
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        assert len(data) == 2
        assert data[0]["status"] == "новый"
        assert data[0]["items"][0]["product_name"] == "Пицца"

    def test_import_roundtrip(self, sample_orders, tmp_path_file):
        path = tmp_path_file(".json")
        export_to_json(sample_orders, path)
        loaded = import_from_json(path)
        assert len(loaded) == 2
        assert loaded[0].total == 1500.0

    def test_import_file_not_found(self, tmp_path_file):
        with pytest.raises(FileNotFoundError):
            import_from_json(tmp_path_file(".json"))

    def test_import_invalid_json(self, tmp_path_file):
        path = tmp_path_file(".json")
        with open(path, "w") as f:
            f.write("not json!")
        with pytest.raises(Exception):
            import_from_json(path)

    def test_import_wrong_structure(self, tmp_path_file):
        path = tmp_path_file(".json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"not": "a list"}, f)
        with pytest.raises(ValueError, match="список"):
            import_from_json(path)


# ── XML ──────────────────────────────────────────────────────────────────────

class TestXML:
    def test_export_creates_file(self, sample_orders, tmp_path_file):
        path = tmp_path_file(".xml")
        export_to_xml(sample_orders, path)
        assert os.path.exists(path)

    def test_export_content(self, sample_orders, tmp_path_file):
        path = tmp_path_file(".xml")
        export_to_xml(sample_orders, path)
        with open(path, encoding="utf-8") as f:
            content = f.read()
        assert "<orders>" in content
        assert "<status>новый</status>" in content
        assert "Пицца" in content

    def test_import_roundtrip(self, sample_orders, tmp_path_file):
        path = tmp_path_file(".xml")
        export_to_xml(sample_orders, path)
        loaded = import_from_xml(path)
        assert len(loaded) == 2
        assert loaded[0].status == "новый"

    def test_import_file_not_found(self, tmp_path_file):
        with pytest.raises(FileNotFoundError):
            import_from_xml(tmp_path_file(".xml"))

    def test_import_invalid_xml(self, tmp_path_file):
        path = tmp_path_file(".xml")
        with open(path, "w") as f:
            f.write("<broken xml")
        with pytest.raises(ValueError, match="XML"):
            import_from_xml(path)


# ── Диспетчеры ───────────────────────────────────────────────────────────────

class TestDispatcher:
    def test_export_json_by_extension(self, sample_orders, tmp_path_file):
        path = tmp_path_file(".json")
        export_orders(sample_orders, path)
        assert os.path.exists(path)

    def test_export_xml_by_extension(self, sample_orders, tmp_path_file):
        path = tmp_path_file(".xml")
        export_orders(sample_orders, path)
        assert os.path.exists(path)

    def test_export_unknown_extension(self, sample_orders, tmp_path_file):
        with pytest.raises(ValueError, match="расширение"):
            export_orders(sample_orders, tmp_path_file(".csv"))

    def test_import_json_by_extension(self, sample_orders, tmp_path_file):
        path = tmp_path_file(".json")
        export_to_json(sample_orders, path)
        loaded = import_orders(path)
        assert len(loaded) == 2

    def test_import_xml_by_extension(self, sample_orders, tmp_path_file):
        path = tmp_path_file(".xml")
        export_to_xml(sample_orders, path)
        loaded = import_orders(path)
        assert len(loaded) == 2

    def test_import_unknown_extension(self, tmp_path_file):
        with pytest.raises(ValueError, match="расширение"):
            import_orders(tmp_path_file(".txt"))


# ── Валидация ────────────────────────────────────────────────────────────────

class TestValidation:
    def _valid(self):
        return {
            "customer_id": "1",
            "order_date": "2025-01-01",
            "status": "новый",
            "total": "1000",
        }

    def test_valid_passes(self):
        _validate_order_dict(self._valid())

    def test_missing_field(self):
        d = self._valid()
        del d["customer_id"]
        with pytest.raises(ValueError, match="customer_id"):
            _validate_order_dict(d)

    def test_invalid_status(self):
        d = self._valid()
        d["status"] = "плохой"
        with pytest.raises(ValueError, match="статус"):
            _validate_order_dict(d)

    def test_invalid_total(self):
        d = self._valid()
        d["total"] = "не_число"
        with pytest.raises(ValueError, match="total"):
            _validate_order_dict(d)

    def test_invalid_customer_id(self):
        d = self._valid()
        d["customer_id"] = "abc"
        with pytest.raises(ValueError, match="customer_id"):
            _validate_order_dict(d)
