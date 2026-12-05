"""Part D: forecast how much of each item the canteen will sell, and turn it into a cooking plan.

Write `forecast` and `cooking_plan` so they do exactly what their docstrings say. `mae` is done for you: use it in
RESEARCH.md to compare your methods on a held-back last week of your own data.
You may use the standard library, numpy or pandas (add what you use to requirements.txt).
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, timedelta
from statistics import mean


def calendar_days(start: date, end: date) -> list[date]:
    """Include both endpoints and any dates with no orders."""
    return [start + timedelta(days=offset) for offset in range((end - start).days + 1)]


def daily_quantities(orders: list[dict]) -> dict[date, Counter]:
    """Count portions sold by date and item, before filling gaps in the calendar."""
    by_day = defaultdict(Counter)
    for order in orders:
        by_day[order["ts"].date()][order["item"]] += order["qty"]
    return dict(by_day)


def weekday_predictions(
    history: dict[date, Counter], targets: list[date], *, trend: bool = False
) -> dict[str, dict[str, int]]:
    """Estimate each item's weekday average, with an optional linear daily trend."""
    weekdays = defaultdict(list)
    for day in history:
        weekdays[day.weekday()].append(day)

    origin = min(history)
    offsets = {day: (day - origin).days for day in history}
    centers = {weekday: mean(offsets[day] for day in dates) for weekday, dates in weekdays.items()}
    centered_time = {day: offset - centers[day.weekday()] for day, offset in offsets.items()}
    time_variation = sum(offset ** 2 for offset in centered_time.values())

    predictions: dict[str, dict[str, int]] = {day.isoformat(): {} for day in targets}
    items = sorted({item for quantities in history.values() for item in quantities})
    for item in items:
        quantities = {day: sold.get(item, 0) for day, sold in history.items()}
        averages = {weekday: mean(quantities[day] for day in dates) for weekday, dates in weekdays.items()}
        fallback = mean(quantities.values())
        slope = 0.0
        if trend and len(history) >= 21 and time_variation:
            # Compare Mondays to Mondays, etc. so weekend demand cannot create a false trend.
            slope = sum(centered_time[day] * qty for day, qty in quantities.items()) / time_variation

        for day in targets:
            weekday = day.weekday()
            estimate = averages.get(weekday, fallback)
            if weekday in centers:
                estimate += slope * ((day - origin).days - centers[weekday])
            predictions[day.isoformat()][item] = max(0, round(estimate))
    return predictions


def forecast(orders: list[dict], days: int = 7) -> dict[str, dict[str, int]]:
    """Predict how many of each item will be sold on each of the `days` days after the last order date.

    `orders` are clean orders (what Part A's clean() returns). Return
    {"YYYY-MM-DD": {item: quantity, ...}, ...} with:

    - exactly `days` dates: the day after the last order date, the day after that, and so on, in date order;
    - every item that appears in `orders`, on every date;
    - each quantity a whole number (int), 0 or more.

    A day between the first and last order date with no orders counts as 0 sold.
    """
    if not orders or days <= 0:
        return {}

    totals = daily_quantities(orders)
    last_day = max(totals)
    history = {day: totals.get(day, Counter()) for day in calendar_days(min(totals), last_day)}
    targets = calendar_days(last_day + timedelta(days=1), last_day + timedelta(days=days))
    return weekday_predictions(history, targets)


def cooking_plan(fc: dict[str, dict[str, int]]) -> list[str]:
    """One line per item for the cook, items in alphabetical order.

    `fc` is what forecast() returns. Each line starts with "<item>: cook <total> over the next <n> days", where
    <total> is the sum of that item's forecast and <n> is the number of dates in `fc`. After that, add anything that
    helps the cook, for example the busiest day:
    "Samosa: cook 84 over the next 7 days, most on Wed 2026-09-16 (16)"
    """
    items = sorted({item for quantities in fc.values() for item in quantities})
    days = sorted(fc)
    lines = []
    for item in items:
        by_day = {day: fc[day].get(item, 0) for day in days}
        peak = max(days, key=by_day.__getitem__)
        label = date.fromisoformat(peak).strftime("%a")
        lines.append(
            f"{item}: cook {sum(by_day.values())} over the next {len(days)} days, "
            f"most on {label} {peak} ({by_day[peak]})"
        )
    return lines


def mae(fc: dict[str, dict[str, int]], actual: dict[str, dict[str, int]]) -> float:
    """Mean absolute error: the average of |forecast - actual| over every (date, item) in `actual`. Done for you.

    A date or item missing from `fc` counts as a forecast of 0. Lower is better.
    """
    errors = [abs(fc.get(d, {}).get(i, 0) - q) for d in actual for i, q in actual[d].items()]
    return sum(errors) / len(errors)
