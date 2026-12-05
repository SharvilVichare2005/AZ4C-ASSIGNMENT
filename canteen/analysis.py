"""Part A: clean the canteen's orders and answer the manager's questions.

Write each function so it does exactly what its docstring says. `load_menu` is done for you.
You may use the standard library, or pandas if you prefer (add it to requirements.txt).
"""
from __future__ import annotations

import csv
import re
from collections import Counter, defaultdict
from datetime import datetime
from math import fsum
from pathlib import Path

PAYMENTS = ("cash", "upi", "card")
TIMESTAMP_FORMATS = (
    (re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}"), "%Y-%m-%d %H:%M"),
    (re.compile(r"[0-9]{2}/[0-9]{2}/[0-9]{4} [0-9]{2}:[0-9]{2}"), "%d/%m/%Y %H:%M"),
)


def load_menu(path: str | Path) -> dict[str, dict]:
    """The menu as {item: {"category": str, "price": float}}. Done for you."""
    with open(path, newline="", encoding="utf-8") as f:
        return {r["item"]: {"category": r["category"], "price": float(r["price"])} for r in csv.DictReader(f)}


def load_orders(path: str | Path) -> list[dict]:
    """Every row of the raw orders CSV as a dict of strings (keys = the CSV's header), in file order."""
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f, restval="")
        headers = reader.fieldnames or []
        return [{header: row[header] for header in headers} for row in reader]


def item_key(name: str) -> str:
    """Match menu names regardless of capitalization and spacing."""
    return " ".join(name.split()).casefold()


def _parse_timestamp(value: str) -> datetime:
    for pattern, date_format in TIMESTAMP_FORMATS:
        if pattern.fullmatch(value):
            return datetime.strptime(value, date_format)
    raise ValueError("Unrecognized order timestamp")


def clean(rows: list[dict], menu: dict[str, dict]) -> list[dict]:
    """The orders you can trust, in file order. For each raw row:

    - an order_id seen before is a duplicate: keep only the first;
    - the timestamp is "YYYY-MM-DD HH:MM" or "DD/MM/YYYY HH:MM"; anything else: drop the row;
    - qty must be a whole number above 0, else drop the row;
    - the item name may have extra spaces or odd capitals ("  SAMOSA", "vada  pav"): tidy it to the menu's name
      (single spaces, Title Case); an item not on the menu: drop the row;
    - payment is cash, upi or card in any case, with spaces around it: store it lower case; anything else: drop;
    - ignore the raw price column: the price is the menu's.

    Each clean order is a dict with exactly these keys:
    {"order_id": str, "ts": datetime, "student_id": str, "item": str, "qty": int, "payment": str, "price": float}
    """
    menu_names = {item_key(name): name for name in menu}
    seen = set()
    cleaned = []
    for row in rows:
        order_id = row.get("order_id") or ""
        if not order_id.strip() or order_id in seen:
            continue
        seen.add(order_id)

        student_id = row.get("student_id") or ""
        item = menu_names.get(item_key(row.get("item") or ""))
        payment = (row.get("payment") or "").strip().lower()
        quantity = (row.get("qty") or "").strip()
        if not student_id.strip() or item is None or payment not in PAYMENTS:
            continue
        if not re.fullmatch(r"\+?[0-9]+", quantity):
            continue
        try:
            qty = int(quantity)
            ts = _parse_timestamp(row.get("timestamp") or "")
        except ValueError:
            continue
        if qty <= 0:
            continue

        cleaned.append({
            "order_id": order_id,
            "ts": ts,
            "student_id": student_id,
            "item": item,
            "qty": qty,
            "payment": payment,
            "price": float(menu[item]["price"]),
        })
    return cleaned


def total_revenue(orders: list[dict]) -> float:
    """The money taken: the sum of qty * price, rounded to 2 decimals."""
    return round(fsum(order["qty"] * order["price"] for order in orders), 2)


def top_items(orders: list[dict], n: int = 3) -> list[tuple[str, int]]:
    """The n items sold most, as (item, total quantity), most first; a tie goes in alphabetical order."""
    quantities = Counter()
    for order in orders:
        quantities[order["item"]] += order["qty"]
    return sorted(quantities.items(), key=lambda pair: (-pair[1], pair[0]))[:max(0, n)]


def busiest_hour(orders: list[dict]) -> int:
    """The hour of the day (0-23) with the most orders (count orders, not quantity); a tie gives the earlier hour."""
    counts = Counter(order["ts"].hour for order in orders)
    return min(counts, key=lambda hour: (-counts[hour], hour), default=0)


def revenue_by_day(orders: list[dict]) -> dict[str, float]:
    """Money taken per day as {"YYYY-MM-DD": revenue rounded to 2 decimals}, in date order."""
    subtotals = defaultdict(list)
    for order in orders:
        subtotals[order["ts"].date()].append(order["qty"] * order["price"])
    return {day.isoformat(): round(fsum(subtotals[day]), 2) for day in sorted(subtotals)}
