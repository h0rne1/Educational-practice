#!/usr/bin/env python3
"""
main_gui.py — Tkinter GUI для системы «Быстрая доставка».

Запуск:
    python main_gui.py [--db sqlite|tinydb]
"""
from __future__ import annotations

import argparse
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from datetime import date
from typing import List, Optional

from database import get_db, BaseDB
from models import Customer, Order, OrderItem, VALID_STATUSES
from data_export import export_orders, import_orders
from logger_config import setup_logger
from tkinter import filedialog

logger = setup_logger("gui")


# ──────────────────────────────────────────────────────────────────────────────
# Диалог добавления / редактирования заказа
# ──────────────────────────────────────────────────────────────────────────────

class OrderDialog(tk.Toplevel):
    """Форма для создания / редактирования заказа."""

    def __init__(self, parent, db: BaseDB, order: Optional[Order] = None):
        super().__init__(parent)
        self.db = db
        self.order = order
        self.result: Optional[Order] = None
        self.title("Редактировать заказ" if order else "Новый заказ")
        self.resizable(False, False)
        self.grab_set()
        self._build()
        if order:
            self._fill(order)

    def _build(self):
        pad = {"padx": 8, "pady": 4}
        frame = ttk.Frame(self, padding=12)
        frame.pack(fill=tk.BOTH, expand=True)

        # Клиент
        ttk.Label(frame, text="Клиент:").grid(row=0, column=0, sticky="w", **pad)
        customers = self.db.get_customers()
        self._customer_map = {f"{c.name} (id={c.id})": c.id for c in customers}
        self._cust_var = tk.StringVar()
        self._cust_cb = ttk.Combobox(frame, textvariable=self._cust_var,
                                     values=list(self._customer_map.keys()), state="readonly",
                                     width=30)
        self._cust_cb.grid(row=0, column=1, **pad)

        # Дата
        ttk.Label(frame, text="Дата (YYYY-MM-DD):").grid(row=1, column=0, sticky="w", **pad)
        self._date_var = tk.StringVar(value=date.today().isoformat())
        ttk.Entry(frame, textvariable=self._date_var, width=15).grid(row=1, column=1,
                                                                       sticky="w", **pad)

        # Статус
        ttk.Label(frame, text="Статус:").grid(row=2, column=0, sticky="w", **pad)
        self._status_var = tk.StringVar(value=VALID_STATUSES[0])
        ttk.Combobox(frame, textvariable=self._status_var, values=list(VALID_STATUSES),
                     state="readonly", width=15).grid(row=2, column=1, sticky="w", **pad)

        # Итоговая сумма
        ttk.Label(frame, text="Сумма (руб.):").grid(row=3, column=0, sticky="w", **pad)
        self._total_var = tk.StringVar(value="0.0")
        ttk.Entry(frame, textvariable=self._total_var, width=12).grid(row=3, column=1,
                                                                        sticky="w", **pad)

        # Товары
        ttk.Label(frame, text="Товары:").grid(row=4, column=0, sticky="nw", **pad)
        items_frame = ttk.Frame(frame)
        items_frame.grid(row=4, column=1, **pad)

        self._items_tree = ttk.Treeview(items_frame,
                                        columns=("name", "qty", "price"),
                                        show="headings", height=5)
        self._items_tree.heading("name", text="Товар")
        self._items_tree.heading("qty", text="Кол-во")
        self._items_tree.heading("price", text="Цена")
        self._items_tree.column("name", width=160)
        self._items_tree.column("qty", width=60)
        self._items_tree.column("price", width=80)
        self._items_tree.pack(side=tk.LEFT)

        btn_frame = ttk.Frame(items_frame)
        btn_frame.pack(side=tk.LEFT, padx=4)
        ttk.Button(btn_frame, text="+ Добавить", command=self._add_item).pack(pady=2)
        ttk.Button(btn_frame, text="- Удалить", command=self._del_item).pack(pady=2)

        # Кнопки
        btn_row = ttk.Frame(frame)
        btn_row.grid(row=5, column=0, columnspan=2, pady=8)
        ttk.Button(btn_row, text="Сохранить", command=self._save).pack(side=tk.LEFT, padx=4)
        ttk.Button(btn_row, text="Отмена", command=self.destroy).pack(side=tk.LEFT, padx=4)

    def _fill(self, order: Order):
        for label, cid in self._customer_map.items():
            if cid == order.customer_id:
                self._cust_var.set(label)
                break
        self._date_var.set(order.order_date)
        self._status_var.set(order.status)
        self._total_var.set(str(order.total))
        for item in order.items:
            self._items_tree.insert("", "end",
                                    values=(item.product_name, item.quantity, item.price))

    def _add_item(self):
        name = simpledialog.askstring("Товар", "Название товара:", parent=self)
        if not name:
            return
        qty = simpledialog.askinteger("Количество", "Количество:", parent=self, minvalue=1)
        if qty is None:
            return
        price = simpledialog.askfloat("Цена", "Цена за единицу (руб.):", parent=self,
                                      minvalue=0)
        if price is None:
            return
        self._items_tree.insert("", "end", values=(name, qty, price))

    def _del_item(self):
        sel = self._items_tree.selection()
        if sel:
            self._items_tree.delete(sel[0])

    def _save(self):
        label = self._cust_var.get()
        if not label:
            messagebox.showerror("Ошибка", "Выберите клиента", parent=self); return
        customer_id = self._customer_map[label]
        try:
            total = float(self._total_var.get())
        except ValueError:
            messagebox.showerror("Ошибка", "Некорректная сумма", parent=self); return

        items = []
        for row_id in self._items_tree.get_children():
            vals = self._items_tree.item(row_id, "values")
            items.append(OrderItem(product_name=vals[0], quantity=int(vals[1]),
                                   price=float(vals[2])))

        order = Order(
            id=self.order.id if self.order else None,
            customer_id=customer_id,
            order_date=self._date_var.get(),
            status=self._status_var.get(),
            total=total,
            items=items,
        )
        try:
            order.validate()
        except ValueError as e:
            messagebox.showerror("Ошибка", str(e), parent=self); return

        self.result = order
        self.destroy()


# ──────────────────────────────────────────────────────────────────────────────
# Диалог клиентов
# ──────────────────────────────────────────────────────────────────────────────

class CustomerDialog(tk.Toplevel):
    def __init__(self, parent, db: BaseDB, customer: Optional[Customer] = None):
        super().__init__(parent)
        self.db = db
        self.customer = customer
        self.result: Optional[Customer] = None
        self.title("Редактировать клиента" if customer else "Новый клиент")
        self.resizable(False, False)
        self.grab_set()
        self._build()
        if customer:
            self._fill(customer)

    def _build(self):
        pad = {"padx": 8, "pady": 4}
        frame = ttk.Frame(self, padding=12)
        frame.pack(fill=tk.BOTH, expand=True)
        fields = [("Имя*:", "_name"), ("Телефон:", "_phone"), ("Адрес:", "_address")]
        self._vars = {}
        for i, (label, key) in enumerate(fields):
            ttk.Label(frame, text=label).grid(row=i, column=0, sticky="w", **pad)
            var = tk.StringVar()
            ttk.Entry(frame, textvariable=var, width=30).grid(row=i, column=1, **pad)
            self._vars[key] = var
        btn_row = ttk.Frame(frame)
        btn_row.grid(row=len(fields), column=0, columnspan=2, pady=8)
        ttk.Button(btn_row, text="Сохранить", command=self._save).pack(side=tk.LEFT, padx=4)
        ttk.Button(btn_row, text="Отмена", command=self.destroy).pack(side=tk.LEFT, padx=4)

    def _fill(self, c: Customer):
        self._vars["_name"].set(c.name)
        self._vars["_phone"].set(c.phone)
        self._vars["_address"].set(c.address)

    def _save(self):
        name = self._vars["_name"].get().strip()
        if not name:
            messagebox.showerror("Ошибка", "Имя обязательно", parent=self); return
        self.result = Customer(
            id=self.customer.id if self.customer else None,
            name=name,
            phone=self._vars["_phone"].get().strip(),
            address=self._vars["_address"].get().strip(),
        )
        self.destroy()


# ──────────────────────────────────────────────────────────────────────────────
# Главное окно
# ──────────────────────────────────────────────────────────────────────────────

class App(tk.Tk):
    def __init__(self, db: BaseDB):
        super().__init__()
        self.db = db
        self.title("Быстрая доставка")
        self.geometry("900x540")
        self.resizable(True, True)
        self._build_menu()
        self._build_toolbar()
        self._build_tree()
        self._build_statusbar()
        self.refresh_orders()

    # ── Интерфейс ─────────────────────────────────────────────────────────────

    def _build_menu(self):
        menubar = tk.Menu(self)
        # Файл
        file_menu = tk.Menu(menubar, tearoff=False)
        file_menu.add_command(label="Экспорт заказов…", command=self.do_export)
        file_menu.add_command(label="Импорт заказов…", command=self.do_import)
        file_menu.add_separator()
        file_menu.add_command(label="Выход", command=self.quit)
        menubar.add_cascade(label="Файл", menu=file_menu)
        # Клиенты
        cust_menu = tk.Menu(menubar, tearoff=False)
        cust_menu.add_command(label="Список клиентов", command=self.show_customers)
        cust_menu.add_command(label="Добавить клиента", command=self.add_customer)
        menubar.add_cascade(label="Клиенты", menu=cust_menu)
        # Отчёт
        menubar.add_command(label="Показать отчёт", command=self.show_report)
        self.config(menu=menubar)

    def _build_toolbar(self):
        tb = ttk.Frame(self, relief=tk.RAISED, padding=4)
        tb.pack(side=tk.TOP, fill=tk.X)

        ttk.Button(tb, text="➕ Добавить заказ", command=self.add_order).pack(side=tk.LEFT, padx=2)
        ttk.Button(tb, text="✏️ Редактировать", command=self.edit_order).pack(side=tk.LEFT, padx=2)
        ttk.Button(tb, text="🗑️ Удалить", command=self.delete_order).pack(side=tk.LEFT, padx=2)
        ttk.Separator(tb, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=6)
        ttk.Button(tb, text="👤 Клиенты", command=self.show_customers).pack(side=tk.LEFT, padx=2)
        ttk.Separator(tb, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=6)

        ttk.Label(tb, text="Статус:").pack(side=tk.LEFT)
        self._filter_var = tk.StringVar(value="Все")
        cb = ttk.Combobox(tb, textvariable=self._filter_var,
                          values=["Все"] + list(VALID_STATUSES), state="readonly", width=14)
        cb.pack(side=tk.LEFT, padx=4)
        cb.bind("<<ComboboxSelected>>", lambda _: self.refresh_orders())

        ttk.Button(tb, text="📊 Показать отчёт", command=self.show_report).pack(side=tk.RIGHT, padx=4)

    def _build_tree(self):
        frame = ttk.Frame(self)
        frame.pack(fill=tk.BOTH, expand=True, padx=8, pady=4)

        cols = ("id", "date", "customer", "status", "total")
        self._tree = ttk.Treeview(frame, columns=cols, show="headings", selectmode="browse")
        headers = {"id": ("ID", 50), "date": ("Дата", 100), "customer": ("Клиент", 200),
                   "status": ("Статус", 110), "total": ("Сумма, руб.", 110)}
        for col, (heading, width) in headers.items():
            self._tree.heading(col, text=heading,
                               command=lambda c=col: self._sort_by(c))
            self._tree.column(col, width=width, anchor="w")

        vsb = ttk.Scrollbar(frame, orient=tk.VERTICAL, command=self._tree.yview)
        self._tree.configure(yscrollcommand=vsb.set)
        self._tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        vsb.pack(side=tk.RIGHT, fill=tk.Y)
        self._tree.bind("<Double-1>", lambda _: self.edit_order())
        self._sort_reverse = False

    def _build_statusbar(self):
        self._status_var = tk.StringVar(value="Готово")
        ttk.Label(self, textvariable=self._status_var, relief=tk.SUNKEN,
                  anchor="w").pack(side=tk.BOTTOM, fill=tk.X)

    # ── Данные ────────────────────────────────────────────────────────────────

    def refresh_orders(self):
        status = self._filter_var.get()
        orders = self.db.get_orders(status=None if status == "Все" else status)
        self._tree.delete(*self._tree.get_children())
        for o in orders:
            self._tree.insert("", "end", iid=str(o.id),
                              values=(o.id, o.order_date, o.customer_name or "—",
                                      o.status, f"{o.total:.2f}"))
        self._status_var.set(f"Заказов: {len(orders)}")

    def _sort_by(self, col: str):
        items = [(self._tree.set(k, col), k) for k in self._tree.get_children("")]
        items.sort(reverse=self._sort_reverse)
        for i, (_, k) in enumerate(items):
            self._tree.move(k, "", i)
        self._sort_reverse = not self._sort_reverse

    def _selected_order_id(self) -> Optional[int]:
        sel = self._tree.selection()
        return int(sel[0]) if sel else None

    # ── Заказы ───────────────────────────────────────────────────────────────

    def add_order(self):
        if not self.db.get_customers():
            messagebox.showinfo("Информация",
                                "Сначала добавьте хотя бы одного клиента"); return
        dlg = OrderDialog(self, self.db)
        self.wait_window(dlg)
        if dlg.result:
            try:
                self.db.add_order(dlg.result)
                self.refresh_orders()
                logger.info("GUI: добавлен заказ")
            except Exception as e:
                messagebox.showerror("Ошибка", str(e))

    def edit_order(self):
        oid = self._selected_order_id()
        if oid is None:
            messagebox.showinfo("Информация", "Выберите заказ"); return
        order = self.db.get_order(oid)
        if not order:
            return
        dlg = OrderDialog(self, self.db, order)
        self.wait_window(dlg)
        if dlg.result:
            try:
                self.db.update_order(dlg.result)
                self.refresh_orders()
                logger.info("GUI: обновлён заказ id=%s", oid)
            except Exception as e:
                messagebox.showerror("Ошибка", str(e))

    def delete_order(self):
        oid = self._selected_order_id()
        if oid is None:
            messagebox.showinfo("Информация", "Выберите заказ"); return
        if messagebox.askyesno("Подтверждение", f"Удалить заказ #{oid}?"):
            self.db.delete_order(oid)
            self.refresh_orders()

    # ── Клиенты ──────────────────────────────────────────────────────────────

    def show_customers(self):
        win = tk.Toplevel(self)
        win.title("Клиенты")
        win.geometry("600x360")
        cols = ("id", "name", "phone", "address")
        tree = ttk.Treeview(win, columns=cols, show="headings")
        for col, heading, width in [("id","ID",50),("name","Имя",180),
                                     ("phone","Телефон",120),("address","Адрес",200)]:
            tree.heading(col, text=heading)
            tree.column(col, width=width)
        tree.pack(fill=tk.BOTH, expand=True, padx=8, pady=4)

        def reload():
            tree.delete(*tree.get_children())
            for c in self.db.get_customers():
                tree.insert("", "end", iid=str(c.id),
                            values=(c.id, c.name, c.phone, c.address))

        btn_frame = ttk.Frame(win)
        btn_frame.pack(fill=tk.X, padx=8, pady=4)

        def add():
            dlg = CustomerDialog(win, self.db)
            win.wait_window(dlg)
            if dlg.result:
                self.db.add_customer(dlg.result)
                reload()

        def edit():
            sel = tree.selection()
            if not sel: return
            cid = int(sel[0])
            c = self.db.get_customer(cid)
            dlg = CustomerDialog(win, self.db, c)
            win.wait_window(dlg)
            if dlg.result:
                self.db.update_customer(dlg.result)
                reload()

        def delete():
            sel = tree.selection()
            if not sel: return
            cid = int(sel[0])
            if messagebox.askyesno("Подтверждение", f"Удалить клиента #{cid}?", parent=win):
                try:
                    self.db.delete_customer(cid)
                    reload()
                except ValueError as e:
                    messagebox.showerror("Ошибка", str(e), parent=win)

        ttk.Button(btn_frame, text="Добавить", command=add).pack(side=tk.LEFT, padx=4)
        ttk.Button(btn_frame, text="Редактировать", command=edit).pack(side=tk.LEFT, padx=4)
        ttk.Button(btn_frame, text="Удалить", command=delete).pack(side=tk.LEFT, padx=4)
        reload()

    def add_customer(self):
        dlg = CustomerDialog(self, self.db)
        self.wait_window(dlg)
        if dlg.result:
            self.db.add_customer(dlg.result)
            self._status_var.set(f"Клиент '{dlg.result.name}' добавлен")

    # ── Отчёт ────────────────────────────────────────────────────────────────

    def show_report(self):
        win = tk.Toplevel(self)
        win.title("Отчёт")
        win.geometry("420x400")
        win.resizable(False, False)

        text = tk.Text(win, font=("Courier New", 11), wrap=tk.WORD, padx=10, pady=10)
        text.pack(fill=tk.BOTH, expand=True)

        lines = ["═══ ОТЧЁТ ═══\n"]
        lines.append("— Заказы по статусам —")
        for status, cnt in self.db.count_by_status().items():
            lines.append(f"  {status}: {cnt}")
        lines.append("")
        lines.append("— Топ-3 клиента —")
        for i, row in enumerate(self.db.top_customers(3), 1):
            lines.append(f"  {i}. {row['name']} — {row['total']:.2f} руб.")
        lines.append("")
        lines.append("— Выручка —")
        for period, label in [("day", "За сегодня"), ("week", "За неделю"),
                               ("month", "За месяц")]:
            rev = self.db.revenue_for_period(period)
            lines.append(f"  {label}: {rev:.2f} руб.")

        text.insert("1.0", "\n".join(lines))
        text.config(state=tk.DISABLED)

    # ── Экспорт / Импорт ─────────────────────────────────────────────────────

    def do_export(self):
        path = filedialog.asksaveasfilename(
            title="Экспорт заказов",
            filetypes=[("XML файл", "*.xml"), ("JSON файл", "*.json")],
            defaultextension=".xml",
        )
        if not path:
            return
        try:
            orders = self.db.get_orders()
            export_orders(orders, path)
            messagebox.showinfo("Экспорт", f"Экспортировано {len(orders)} заказов\n{path}")
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))

    def do_import(self):
        path = filedialog.askopenfilename(
            title="Импорт заказов",
            filetypes=[("XML/JSON файлы", "*.xml *.json"), ("Все файлы", "*.*")],
        )
        if not path:
            return
        try:
            orders = import_orders(path)
            imported = 0
            for o in orders:
                o.id = None
                for item in o.items:
                    item.id = None
                try:
                    self.db.add_order(o)
                    imported += 1
                except Exception:
                    pass
            messagebox.showinfo("Импорт", f"Импортировано {imported} из {len(orders)} заказов")
            self.refresh_orders()
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))


# ──────────────────────────────────────────────────────────────────────────────
# Точка входа
# ──────────────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="GUI системы доставки")
    parser.add_argument("--db", choices=["sqlite", "tinydb"], default="sqlite")
    args = parser.parse_args()

    db = get_db(args.db)
    app = App(db)
    app.mainloop()


if __name__ == "__main__":
    main()
