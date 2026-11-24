"""Get A backend — setup stage (health + menu only)."""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.staff.auth import router as staff_router
from app.core.db import connect
from app.customer.orders import router as orders_router
from app.staff.history import router as staff_history_router
from app.staff.status import router as staff_orders_router
from app.staff.queue import router as staff_queue_router

app = FastAPI(title="Get A API")
app.include_router(staff_router)
app.include_router(orders_router)
app.include_router(staff_history_router)
app.include_router(staff_orders_router)
app.include_router(staff_queue_router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/menu")
def menu():
    """Drinks ordered by category then name, each with its available variants.

    Drinks with no available variant are left out.
    """
    conn = connect()
    try:
        rows = conn.execute(
            """
            SELECT i.id AS item_id, i.name, i.name_th, i.category,
                   v.id AS variant_id, v.temperature, v.size, v.price_baht
            FROM menu_items i
            JOIN menu_variants v ON v.menu_item_id = i.id
            WHERE v.available = 1
            ORDER BY i.category, i.name, i.id, v.id
            """
        ).fetchall()
    finally:
        conn.close()

    drinks: dict[str, dict] = {}
    for row in rows:
        drink = drinks.setdefault(
            row["item_id"],
            {
                "id": row["item_id"],
                "name": row["name"],
                "name_th": row["name_th"],
                "category": row["category"],
                "variants": [],
            },
        )
        drink["variants"].append(
            {
                "id": row["variant_id"],
                "temperature": row["temperature"],
                "size": row["size"],
                "price_baht": row["price_baht"],
            }
        )
    return list(drinks.values())
