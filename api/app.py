"""Part C (stretch): a small API over your cleaned data.

    uvicorn api.app:app --reload      then open http://127.0.0.1:8000/docs
"""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException

from canteen.analysis import busiest_hour, clean, item_key, load_menu, load_orders, top_items, total_revenue

ROOT = Path(__file__).resolve().parents[1]
app = FastAPI(title="Canteen")


def orders(menu: dict[str, dict] | None = None) -> list[dict]:
    if menu is None:
        menu = load_menu(ROOT / "data" / "menu.csv")
    return clean(load_orders(ROOT / "data" / "orders.csv"), menu)


@app.get("/summary")
def summary() -> dict:
    """{"total_revenue": float, "busiest_hour": int, "top_items": [{"item": str, "qty": int}, ...] (the top 3)}"""
    cleaned = orders()
    return {
        "total_revenue": total_revenue(cleaned),
        "busiest_hour": busiest_hour(cleaned),
        "top_items": [{"item": name, "qty": qty} for name, qty in top_items(cleaned)],
    }


@app.get("/items/{name}")
def item(name: str) -> dict:
    """{"item": str, "qty": int, "revenue": float} for one menu item (any capitals); 404 when it isn't on the menu."""
    menu = load_menu(ROOT / "data" / "menu.csv")
    names = {item_key(menu_item): menu_item for menu_item in menu}
    canonical_name = names.get(item_key(name))
    if canonical_name is None:
        raise HTTPException(404, "Item is not on the menu")

    sold = [order for order in orders(menu) if order["item"] == canonical_name]
    return {"item": canonical_name, "qty": sum(order["qty"] for order in sold), "revenue": total_revenue(sold)}
