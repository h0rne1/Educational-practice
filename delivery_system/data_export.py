"""
data_export.py — экспорт и импорт заказов в XML и JSON.

Функции:
    export_orders(orders, file_path)  — определяет формат по расширению
    import_orders(file_path, db)      — определяет формат по расширению

Поддерживаемые форматы: .xml, .json
"""
from __future__ import annotations

import json
import os
import xml.etree.ElementTree as ET
from typing import List

from models import Order, OrderItem, VALID_STATUSES
from logger_config import setup_logger

logger = setup_logger("export")


# ──────────────────────────────────────────────────────────────────────────────
# JSON
# ──────────────────────────────────────────────────────────────────────────────

def export_to_json(orders: List[Order], file_path: str) -> None:
    data = [o.to_dict() for o in orders]
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    logger.info("Экспорт JSON: %d заказов → %s", len(orders), file_path)


def import_from_json(file_path: str) -> List[Order]:
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Файл не найден: {file_path}")
    with open(file_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError("JSON должен содержать список заказов")
    orders = []
    for i, item in enumerate(data):
        _validate_order_dict(item, index=i)
        orders.append(Order.from_dict(item))
    logger.info("Импорт JSON: %d заказов из %s", len(orders), file_path)
    return orders


# ──────────────────────────────────────────────────────────────────────────────
# XML
# ──────────────────────────────────────────────────────────────────────────────

def export_to_xml(orders: List[Order], file_path: str) -> None:
    root = ET.Element("orders")
    for o in orders:
        order_el = ET.SubElement(root, "order")
        _set_sub(order_el, "id", str(o.id or ""))
        _set_sub(order_el, "customer_id", str(o.customer_id))
        _set_sub(order_el, "order_date", o.order_date)
        _set_sub(order_el, "status", o.status)
        _set_sub(order_el, "total", str(o.total))
        items_el = ET.SubElement(order_el, "items")
        for item in o.items:
            item_el = ET.SubElement(items_el, "item")
            _set_sub(item_el, "product_name", item.product_name)
            _set_sub(item_el, "quantity", str(item.quantity))
            _set_sub(item_el, "price", str(item.price))
    tree = ET.ElementTree(root)
    ET.indent(tree, space="  ")
    tree.write(file_path, encoding="utf-8", xml_declaration=True)
    logger.info("Экспорт XML: %d заказов → %s", len(orders), file_path)


def import_from_xml(file_path: str) -> List[Order]:
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Файл не найден: {file_path}")
    try:
        tree = ET.parse(file_path)
    except ET.ParseError as e:
        raise ValueError(f"Ошибка разбора XML: {e}")
    root = tree.getroot()
    orders = []
    for i, order_el in enumerate(root.findall("order")):
        d = {
            "id": _get_text(order_el, "id"),
            "customer_id": _get_text(order_el, "customer_id"),
            "order_date": _get_text(order_el, "order_date"),
            "status": _get_text(order_el, "status"),
            "total": _get_text(order_el, "total"),
            "items": [],
        }
        items_el = order_el.find("items")
        if items_el is not None:
            for item_el in items_el.findall("item"):
                d["items"].append({
                    "product_name": _get_text(item_el, "product_name"),
                    "quantity": _get_text(item_el, "quantity"),
                    "price": _get_text(item_el, "price"),
                })
        _validate_order_dict(d, index=i)
        orders.append(Order.from_dict(d))
    logger.info("Импорт XML: %d заказов из %s", len(orders), file_path)
    return orders


# ──────────────────────────────────────────────────────────────────────────────
# Диспетчеры
# ──────────────────────────────────────────────────────────────────────────────

def export_orders(orders: List[Order], file_path: str) -> None:
    ext = os.path.splitext(file_path)[1].lower()
    if ext == ".json":
        export_to_json(orders, file_path)
    elif ext == ".xml":
        export_to_xml(orders, file_path)
    else:
        raise ValueError(f"Неизвестное расширение: {ext!r}. Поддерживаются: .json, .xml")


def import_orders(file_path: str) -> List[Order]:
    ext = os.path.splitext(file_path)[1].lower()
    if ext == ".json":
        return import_from_json(file_path)
    elif ext == ".xml":
        return import_from_xml(file_path)
    else:
        raise ValueError(f"Неизвестное расширение: {ext!r}. Поддерживаются: .json, .xml")


# ──────────────────────────────────────────────────────────────────────────────
# Вспомогательные функции
# ──────────────────────────────────────────────────────────────────────────────

def _set_sub(parent: ET.Element, tag: str, text: str) -> ET.Element:
    el = ET.SubElement(parent, tag)
    el.text = text
    return el


def _get_text(el: ET.Element, tag: str) -> str:
    child = el.find(tag)
    return (child.text or "").strip() if child is not None else ""


def _validate_order_dict(d: dict, index: int = 0) -> None:
    required = ("customer_id", "order_date", "status", "total")
    for field in required:
        if not str(d.get(field, "")).strip():
            raise ValueError(f"Заказ #{index}: отсутствует обязательное поле '{field}'")
    if d["status"] not in VALID_STATUSES:
        raise ValueError(
            f"Заказ #{index}: недопустимый статус {d['status']!r}. "
            f"Допустимые: {VALID_STATUSES}"
        )
    try:
        float(d["total"])
    except (TypeError, ValueError):
        raise ValueError(f"Заказ #{index}: поле 'total' должно быть числом")
    try:
        int(d["customer_id"])
    except (TypeError, ValueError):
        raise ValueError(f"Заказ #{index}: поле 'customer_id' должно быть целым числом")
