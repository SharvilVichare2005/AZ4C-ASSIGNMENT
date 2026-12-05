import csv
import sqlite3
from contextlib import closing
from datetime import datetime

from fastapi.testclient import TestClient

from api import app as api_module
from canteen.analysis import busiest_hour, clean, load_orders, revenue_by_day, top_items, total_revenue
from canteen.forecast import cooking_plan, forecast
from sql.load_db import build
from sql.run_queries import read_queries

MENU = {
    "Chai": {"category": "Drinks", "price": 10.0},
    "Lassi": {"category": "Drinks", "price": 25.0},
    "Kulfi": {"category": "Desserts", "price": 30.0},
    "Samosa": {"category": "Snacks", "price": 20.0},
}


def raw_order(order_id, **changes):
    return {
        "order_id": order_id, "timestamp": "2026-08-03 10:00", "student_id": "S001",
        "item": "Samosa", "qty": "1", "payment": " UPI ", "price": "999.99", **changes,
    }


def test_load_orders_preserves_file_order_and_text(tmp_path):
    path = tmp_path / "orders.csv"
    path.write_text('order_id,qty,feedback\n2,01,"great, thanks"\n1,3\n', encoding="utf-8-sig")
    assert load_orders(path) == [
        {"order_id": "2", "qty": "01", "feedback": "great, thanks"},
        {"order_id": "1", "qty": "3", "feedback": ""},
    ]


def test_clean_keeps_first_duplicate_and_rejects_bad_fields():
    rows = [
        raw_order("duplicate", timestamp="2026-02-30 14:00"),
        raw_order("duplicate"),
        raw_order("bad-time", timestamp="2026-08-03 10:00:30"),
        raw_order("bad-qty", qty="2.0"),
        raw_order("bad-payment", payment="wallet"),
        raw_order("first", timestamp="03/08/2026 10:00", item=" saMOSA  ", qty="2"),
        raw_order("first", qty="999"),
    ]
    assert clean(rows, MENU) == [
        {"order_id": "first", "ts": datetime(2026, 8, 3, 10), "student_id": "S001",
         "item": "Samosa", "qty": 2, "payment": "upi", "price": 20.0},
    ]


def test_summary_counts_orders_by_hour_and_sorts_ties_and_days():
    orders = clean([
        raw_order("latter", timestamp="2026-08-04 14:00", qty="5"),
        raw_order("earlier", item="Chai", qty="5"),
    ], MENU)

    assert busiest_hour(orders) == 10
    assert top_items(orders) == [("Chai", 5), ("Samosa", 5)]
    assert list(revenue_by_day(orders).items()) == [("2026-08-03", 50.0), ("2026-08-04", 100.0)]
    assert total_revenue(orders) == 150.0


def test_forecast_includes_days_with_zero_orders_and_items_with_sparse_sales():
    orders = clean([
        raw_order("later", timestamp="2026-08-10 10:00", qty="8"),
        raw_order("first", qty="4"),
        raw_order("chai", item="Chai", qty="6"),
    ], MENU)
    result = forecast(orders)

    assert list(result)[0] == "2026-08-11"
    assert result["2026-08-11"] == {"Chai": 0, "Samosa": 0}
    assert result["2026-08-17"] == {"Chai": 3, "Samosa": 6}
    assert forecast([]) == {}


def test_cooking_plan_uses_earlier_date_when_peak_is_tied():
    predictions = {"2026-08-04": {"Chai": 3}, "2026-08-03": {"Chai": 3}}
    assert cooking_plan(predictions) == ["Chai: cook 6 over the next 2 days, most on Mon 2026-08-03 (3)"]


def test_sql_queries_return_the_expected_columns_and_results(tmp_path):
    orders = clean([
        raw_order("1", student_id="S002", qty="2", payment="cash"),
        raw_order("2", student_id="S003", item="Chai"),
        raw_order("3", student_id="S003", item="Chai", payment="card"),
        raw_order("4", timestamp="2026-08-04 10:00", qty="2", payment="cash"),
        raw_order("5", timestamp="2026-08-04 10:00", student_id="S004", item="Chai", qty="3"),
    ], MENU)
    expected = {
        1: (("category", "revenue"), [("Snacks", 80.0), ("Drinks", 50.0)]),
        2: (("student_id", "spent"), [("S001", 40.0), ("S002", 40.0), ("S004", 30.0), ("S003", 20.0)]),
        3: (("item",), [("Kulfi",), ("Lassi",)]),
        4: (("day", "item", "qty"), [("2026-08-03", "Chai", 2), ("2026-08-04", "Chai", 3)]),
        5: (("payment", "pct"), [("cash", 40.0), ("upi", 40.0), ("card", 20.0)]),
    }
    queries = read_queries()
    assert queries.keys() == expected.keys()
    with closing(sqlite3.connect(build(tmp_path / "canteen.db", MENU, orders))) as db:
        for number, query in queries.items():
            columns, rows = expected[number]
            cursor = db.execute(query)
            assert tuple(column[0] for column in cursor.description) == columns
            assert cursor.fetchall() == rows


def test_api_reports_sales_for_known_items_and_404_for_unknown_items(tmp_path, monkeypatch):
    data = tmp_path / "data"
    data.mkdir()
    with (data / "menu.csv").open("w", encoding="utf-8", newline="") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=["item", "category", "price"])
        writer.writeheader()
        writer.writerows({"item": name, **details} for name, details in MENU.items())
    order = raw_order("1", qty="2")
    with (data / "orders.csv").open("w", encoding="utf-8", newline="") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=order.keys())
        writer.writeheader()
        writer.writerow(order)
    monkeypatch.setattr(api_module, "ROOT", tmp_path)

    with TestClient(api_module.app) as client:
        assert client.get("/summary").json() == {
            "total_revenue": 40.0, "busiest_hour": 10, "top_items": [{"item": "Samosa", "qty": 2}],
        }
        assert client.get("/items/sAmOsA").json() == {"item": "Samosa", "qty": 2, "revenue": 40.0}
        assert client.get("/items/Lassi").json() == {"item": "Lassi", "qty": 0, "revenue": 0.0}
        assert client.get("/items/Pizza").status_code == 404
