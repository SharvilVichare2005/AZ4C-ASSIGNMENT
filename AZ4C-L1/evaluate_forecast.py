"""Compare forecast methods on the last seven observed days and earlier weeks."""
from collections import Counter, defaultdict
from datetime import timedelta
from pathlib import Path
from statistics import mean

from canteen.analysis import clean, load_menu, load_orders
from canteen.forecast import calendar_days, daily_quantities, mae, weekday_predictions

DATA = Path(__file__).resolve().parent / "data"
WEEK = timedelta(days=7)


def evaluate_week(totals, end):
    cutoff = end - WEEK
    history = {day: totals.get(day, Counter()) for day in calendar_days(min(totals), cutoff)}
    targets = calendar_days(cutoff + timedelta(days=1), end)
    items = sorted({item for day in [*history, *targets] for item in totals.get(day, {})})
    actual = {day.isoformat(): {item: totals.get(day, {}).get(item, 0) for item in items} for day in targets}
    last_week = {day.isoformat(): history.get(day - WEEK, {}) for day in targets}
    return targets, {
        "Last week's same day": mae(last_week, actual),
        "Same-weekday average": mae(weekday_predictions(history, targets), actual),
        "Same-weekday average with trend": mae(weekday_predictions(history, targets, trend=True), actual),
    }


def main():
    orders = clean(load_orders(DATA / "orders.csv"), load_menu(DATA / "menu.csv"))
    totals = daily_quantities(orders)
    if not totals:
        raise SystemExit("At least 14 calendar days of clean orders are needed for this comparison.")
    days = calendar_days(min(totals), max(totals))
    if len(days) < 14:
        raise SystemExit("At least 14 calendar days of clean orders are needed for this comparison.")

    quantities = {day: sum(totals.get(day, {}).values()) for day in days}
    weekdays = defaultdict(list)
    for day, qty in quantities.items():
        weekdays[day.weekday()].append(qty)
    print(f"{len(orders)} clean orders across {len(days)} days ({days[0]} to {days[-1]})")
    print("Average portions per day:")
    for weekday in sorted(weekdays):
        label = (days[0] + timedelta(days=(weekday - days[0].weekday()) % 7)).strftime("%a")
        print(f"  {label}: {mean(weekdays[weekday]):.1f}")
    early = mean(quantities[day] for day in days[:14])
    recent = mean(quantities[day] for day in days[-14:])
    print(f"Mean daily portions in first / last 14 days: {early:.1f} / {recent:.1f}")

    earlier_scores = defaultdict(list)
    for weeks_ago in range(min(3, (len(days) - 14) // 7), -1, -1):
        targets, scores = evaluate_week(totals, days[-1] - weeks_ago * WEEK)
        print(f"\nMAE for {targets[0]} to {targets[-1]}")
        for method, score in scores.items():
            print(f"  {method}: {score:.4f}")
            if weeks_ago:
                earlier_scores[method].append(score)
    if earlier_scores:
        print("\nMean MAE across earlier validation weeks")
        for method, scores in earlier_scores.items():
            print(f"  {method}: {mean(scores):.4f}")


if __name__ == "__main__":
    main()
