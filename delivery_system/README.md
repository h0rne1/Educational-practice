# Быстрая доставка — система учёта заказов

Учебный проект (практика, Python 3.8+). Поддерживает два бэкенда БД — **SQLite** и **TinyDB** — с возможностью переключения через флаг `--db`.

---

## Структура проекта

```
delivery_system/
├── main_cli.py          # CLI-точка входа (argparse)
├── main_gui.py          # GUI-точка входа (Tkinter)
├── database.py          # Слой БД: SQLiteDB, TinyDBManager, get_db()
├── models.py            # Датаклассы: Customer, Order, OrderItem
├── data_export.py       # Экспорт/импорт XML и JSON
├── logger_config.py     # Настройка логирования
├── tests/
│   ├── test_database.py
│   ├── test_models.py
│   └── test_export.py
├── logs/                # Логи (создаётся автоматически)
├── data/
│   ├── delivery.db      # SQLite-файл (создаётся автоматически)
│   └── tinydb.json      # TinyDB-файл (создаётся автоматически)
├── requirements.txt
└── README.md
```

---

## Установка

```bash
# 1. Клонировать репозиторий
git clone <URL>
cd delivery_system

# 2. Установить зависимости
pip install -r requirements.txt
```

Стандартная библиотека Python покрывает sqlite3, tkinter, logging, argparse, json, xml.etree — дополнительно нужен только **tinydb** (и pytest для тестов).

---

## Запуск CLI

Флаг `--db` задаёт бэкенд: `sqlite` (по умолчанию) или `tinydb`.

### Отчёт

```bash
python main_cli.py report --period month
python main_cli.py report --period week
python main_cli.py report --period day
```

### Экспорт / Импорт

```bash
# Экспорт в XML
python main_cli.py export --file orders_backup.xml

# Экспорт в JSON
python main_cli.py export --file orders_backup.json

# Импорт из XML
python main_cli.py import --file orders_new.xml

# Импорт из JSON
python main_cli.py import --file orders_new.json
```

### Клиенты

```bash
python main_cli.py customers list
python main_cli.py customers add --name "Иван Петров" --phone "+79001234567" --address "Москва"
python main_cli.py customers edit --id 1 --name "Иван Сидоров"
python main_cli.py customers delete --id 1
```

### Заказы

```bash
python main_cli.py orders list
python main_cli.py orders list --status выполнен
python main_cli.py orders list --from 2025-01-01 --to 2025-06-30
python main_cli.py orders add --customer-id 1 --date 2025-06-08 --status новый --total 1500
python main_cli.py orders edit --id 3 --status "в доставке"
python main_cli.py orders delete --id 3
```

### TinyDB-бэкенд

Добавьте `--db tinydb` к любой команде:

```bash
python main_cli.py --db tinydb report --period month
python main_cli.py --db tinydb customers list
```

---

## Запуск GUI

```bash
python main_gui.py              # SQLite (по умолчанию)
python main_gui.py --db tinydb  # TinyDB
```

Возможности GUI:
- Список заказов с сортировкой по колонкам
- Фильтр по статусу
- Добавление / редактирование / удаление заказов через форму
- Управление клиентами (меню «Клиенты»)
- Отчёт в отдельном окне (кнопка «Показать отчёт» или меню)
- Экспорт / импорт через диалог выбора файла (меню «Файл»)

---

## Тесты

```bash
# Запуск всех тестов
pytest tests/ -v

# С отчётом покрытия
pytest tests/ -v --cov=. --cov-report=term-missing
```

Покрытие ≥ 60 % обеспечивается тестами в `tests/test_models.py`, `tests/test_database.py`, `tests/test_export.py`.

---

## Форматы экспорта

### JSON

```json
[
  {
    "id": 1,
    "customer_id": 1,
    "order_date": "2025-06-01",
    "status": "новый",
    "total": 1500.0,
    "items": [
      {"product_name": "Пицца", "quantity": 2, "price": 750.0}
    ]
  }
]
```

### XML

```xml
<?xml version='1.0' encoding='utf-8'?>
<orders>
  <order>
    <id>1</id>
    <customer_id>1</customer_id>
    <order_date>2025-06-01</order_date>
    <status>новый</status>
    <total>1500.0</total>
    <items>
      <item>
        <product_name>Пицца</product_name>
        <quantity>2</quantity>
        <price>750.0</price>
      </item>
    </items>
  </order>
</orders>
```

---

## Статусы заказа

| Статус     | Описание           |
|------------|--------------------|
| новый      | Заказ принят       |
| в доставке | Передан курьеру    |
| выполнен   | Доставлен          |
| отменён    | Отменён            |

---

## Технологический стек

| Компонент  | Технология                    |
|------------|-------------------------------|
| Язык       | Python 3.8+                   |
| БД         | SQLite (sqlite3) + TinyDB     |
| GUI        | Tkinter                       |
| Тесты      | pytest + pytest-cov           |
| Логи       | logging (RotatingFileHandler) |
| CLI        | argparse                      |
| Экспорт    | xml.etree.ElementTree + json  |
