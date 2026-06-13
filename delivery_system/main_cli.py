#!/usr/bin/env python3
"""
main_cli.py — CLI-интерфейс для системы доставки «Быстрая доставка».

Использование:
    python main_cli.py --db sqlite <команда> [параметры]

Команды:
    report   --period {day,week,month}
    export   --file <путь.xml|.json>
    import   --file <путь.xml|.json>
    customers list
    customers add --name ИМЯ [--phone ТЕЛ] [--address АДРЕС]
    customers edit --id ID --name ИМЯ [--phone ТЕЛ] [--address АДРЕС]
    customers delete --id ID
    orders list [--status СТАТУС] [--from ДАТА] [--to ДАТА]
    orders add --customer-id ID --date ДАТА --status СТАТУС --total СУММА
    orders edit --id ID --customer-id ID --date ДАТА --status СТАТУС --total СУММА
    orders delete --id ID
"""
import argparse
import sys

from database import get_db
from data_export import export_orders, import_orders
from models import Customer, Order, VALID_STATUSES
from logger_config import setup_logger

logger = setup_logger("cli")


# ──────────────────────────────────────────────────────────────────────────────
# Команды
# ──────────────────────────────────────────────────────────────────────────────

def cmd_report(args, db):
    period = args.period
    print(f"\n=== Отчёт за период: {period} ===")
    print("\n[Заказы по статусам]")
    for status, cnt in db.count_by_status().items():
        print(f"  {status}: {cnt}")
    print("\n[Топ-3 клиента по сумме заказов]")
    for i, row in enumerate(db.top_customers(3), 1):
        print(f"  {i}. {row['name']} — {row['total']:.2f} руб.")
    revenue = db.revenue_for_period(period)
    print(f"\n[Выручка за период] {revenue:.2f} руб.\n")
    logger.info("Отчёт за период=%s выполнен", period)


def cmd_export(args, db):
    orders = db.get_orders()
    export_orders(orders, args.file)
    print(f"Экспортировано {len(orders)} заказов → {args.file}")


def cmd_import(args, db):
    orders = import_orders(args.file)
    imported = 0
    for order in orders:
        # Обнуляем id чтобы БД назначила новый
        order.id = None
        for item in order.items:
            item.id = None
        try:
            db.add_order(order)
            imported += 1
        except Exception as e:
            print(f"[WARN] Пропущен заказ (customer_id={order.customer_id}): {e}")
    print(f"Импортировано {imported} из {len(orders)} заказов из {args.file}")


def cmd_customers(args, db):
    sub = args.customers_cmd
    if sub == "list":
        customers = db.get_customers()
        if not customers:
            print("Клиентов нет.")
            return
        print(f"\n{'ID':<5} {'Имя':<25} {'Телефон':<15} {'Адрес'}")
        print("-" * 70)
        for c in customers:
            print(f"{c.id:<5} {c.name:<25} {c.phone:<15} {c.address}")

    elif sub == "add":
        c = Customer(name=args.name, phone=args.phone or "", address=args.address or "")
        db.add_customer(c)
        print(f"Клиент добавлен: id={c.id}, имя={c.name}")

    elif sub == "edit":
        c = db.get_customer(args.id)
        if not c:
            print(f"Клиент id={args.id} не найден"); return
        c.name = args.name or c.name
        c.phone = args.phone if args.phone is not None else c.phone
        c.address = args.address if args.address is not None else c.address
        db.update_customer(c)
        print(f"Клиент id={args.id} обновлён")

    elif sub == "delete":
        try:
            db.delete_customer(args.id)
            print(f"Клиент id={args.id} удалён")
        except ValueError as e:
            print(f"Ошибка: {e}")


def cmd_orders(args, db):
    sub = args.orders_cmd
    if sub == "list":
        orders = db.get_orders(
            status=args.status,
            date_from=args.from_date,
            date_to=args.to_date,
        )
        if not orders:
            print("Заказов не найдено.")
            return
        print(f"\n{'ID':<5} {'Дата':<12} {'Клиент':<20} {'Статус':<12} {'Сумма':>10}")
        print("-" * 65)
        for o in orders:
            print(f"{o.id:<5} {o.order_date:<12} {(o.customer_name or ''):<20} "
                  f"{o.status:<12} {o.total:>10.2f}")

    elif sub == "add":
        order = Order(
            customer_id=args.customer_id,
            order_date=args.date,
            status=args.status,
            total=args.total,
        )
        try:
            db.add_order(order)
            print(f"Заказ добавлен: id={order.id}")
        except ValueError as e:
            print(f"Ошибка: {e}")

    elif sub == "edit":
        o = db.get_order(args.id)
        if not o:
            print(f"Заказ id={args.id} не найден"); return
        o.customer_id = args.customer_id or o.customer_id
        o.order_date = args.date or o.order_date
        o.status = args.status or o.status
        o.total = args.total if args.total is not None else o.total
        try:
            db.update_order(o)
            print(f"Заказ id={args.id} обновлён")
        except ValueError as e:
            print(f"Ошибка: {e}")

    elif sub == "delete":
        db.delete_order(args.id)
        print(f"Заказ id={args.id} удалён")


# ──────────────────────────────────────────────────────────────────────────────
# Парсер
# ──────────────────────────────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="main_cli.py",
        description="Система учёта заказов «Быстрая доставка»",
    )
    parser.add_argument(
        "--db", choices=["sqlite", "tinydb"], default="sqlite",
        help="Бэкенд базы данных (по умолчанию: sqlite)",
    )

    sub = parser.add_subparsers(dest="command", required=True)

    # ── report ────────────────────────────────────────────────────────────────
    p_report = sub.add_parser("report", help="Показать отчёт")
    p_report.add_argument("--period", choices=["day", "week", "month"],
                          default="month", help="Период (по умолчанию: month)")

    # ── export ────────────────────────────────────────────────────────────────
    p_export = sub.add_parser("export", help="Экспорт заказов в файл")
    p_export.add_argument("--file", required=True, metavar="FILE.xml|.json",
                          help="Путь к файлу экспорта (.xml или .json)")

    # ── import ────────────────────────────────────────────────────────────────
    p_import = sub.add_parser("import", help="Импорт заказов из файла")
    p_import.add_argument("--file", required=True, metavar="FILE.xml|.json",
                          help="Путь к файлу импорта (.xml или .json)")

    # ── customers ─────────────────────────────────────────────────────────────
    p_cust = sub.add_parser("customers", help="Управление клиентами")
    cust_sub = p_cust.add_subparsers(dest="customers_cmd", required=True)

    cust_sub.add_parser("list", help="Список клиентов")

    p_cadd = cust_sub.add_parser("add", help="Добавить клиента")
    p_cadd.add_argument("--name", required=True)
    p_cadd.add_argument("--phone", default="")
    p_cadd.add_argument("--address", default="")

    p_cedit = cust_sub.add_parser("edit", help="Редактировать клиента")
    p_cedit.add_argument("--id", type=int, required=True)
    p_cedit.add_argument("--name")
    p_cedit.add_argument("--phone")
    p_cedit.add_argument("--address")

    p_cdel = cust_sub.add_parser("delete", help="Удалить клиента")
    p_cdel.add_argument("--id", type=int, required=True)

    # ── orders ────────────────────────────────────────────────────────────────
    p_ord = sub.add_parser("orders", help="Управление заказами")
    ord_sub = p_ord.add_subparsers(dest="orders_cmd", required=True)

    p_olist = ord_sub.add_parser("list", help="Список заказов")
    p_olist.add_argument("--status", choices=VALID_STATUSES)
    p_olist.add_argument("--from", dest="from_date", metavar="YYYY-MM-DD")
    p_olist.add_argument("--to", dest="to_date", metavar="YYYY-MM-DD")

    p_oadd = ord_sub.add_parser("add", help="Добавить заказ")
    p_oadd.add_argument("--customer-id", type=int, required=True, dest="customer_id")
    p_oadd.add_argument("--date", required=True, metavar="YYYY-MM-DD")
    p_oadd.add_argument("--status", required=True, choices=VALID_STATUSES)
    p_oadd.add_argument("--total", type=float, required=True)

    p_oedit = ord_sub.add_parser("edit", help="Редактировать заказ")
    p_oedit.add_argument("--id", type=int, required=True)
    p_oedit.add_argument("--customer-id", type=int, dest="customer_id")
    p_oedit.add_argument("--date", metavar="YYYY-MM-DD")
    p_oedit.add_argument("--status", choices=VALID_STATUSES)
    p_oedit.add_argument("--total", type=float)

    p_odel = ord_sub.add_parser("delete", help="Удалить заказ")
    p_odel.add_argument("--id", type=int, required=True)

    return parser


# ──────────────────────────────────────────────────────────────────────────────
# Точка входа
# ──────────────────────────────────────────────────────────────────────────────

def main():
    parser = build_parser()
    args = parser.parse_args()

    try:
        db = get_db(args.db)
    except ImportError as e:
        print(f"Ошибка инициализации БД: {e}")
        sys.exit(1)

    dispatch = {
        "report": cmd_report,
        "export": cmd_export,
        "import": cmd_import,
        "customers": cmd_customers,
        "orders": cmd_orders,
    }

    handler = dispatch.get(args.command)
    if handler:
        try:
            handler(args, db)
        except Exception as e:
            logger.exception("Ошибка в команде %s", args.command)
            print(f"Ошибка: {e}")
            sys.exit(1)


if __name__ == "__main__":
    main()
