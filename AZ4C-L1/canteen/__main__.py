"""Show the canteen's order summary, forecast, and cooking plan."""
import json
from pathlib import Path

from canteen.analysis import busiest_hour, clean, load_menu, load_orders, top_items, total_revenue
from canteen.forecast import cooking_plan, forecast


def main():
    data = Path(__file__).resolve().parents[1] / "data"
    try:
        orders = clean(load_orders(data / "orders.csv"), load_menu(data / "menu.csv"))
    except FileNotFoundError:
        raise SystemExit("Run data/generate.py with your invitation email first.") from None

    print(f"Clean orders: {len(orders):,}")
    print(f"Total revenue: Rs {total_revenue(orders):,.2f}")
    print(f"Busiest hour: {busiest_hour(orders):02d}:00")
    print("Top items:", ", ".join(f"{item} ({qty})" for item, qty in top_items(orders)))

    predictions = forecast(orders)
    print("\nNext seven days (portions sold per item):")
    print(json.dumps(predictions, indent=2, ensure_ascii=False))
    print("\nCooking plan")
    for line in cooking_plan(predictions):
        print(line)


if __name__ == "__main__":
    main()
