"""Get A backend — setup stage (health + menu only)."""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.staff.auth import router as staff_router
from app.core.db import connect, init_db
from app.customer.orders import router as orders_router
from app.staff.history import router as staff_history_router
from app.staff.menu import router as staff_menu_router
from app.staff.status import router as staff_orders_router
from app.staff.queue import router as staff_queue_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """At startup, create missing tables and add missing columns (PLAN step 22), so an older
    database works without re-seeding. Never deletes or rewrites existing orders."""
    conn = connect()
    try:
        init_db(conn)
    finally:
        conn.close()
    yield


app = FastAPI(title="Get A API", lifespan=lifespan)
app.include_router(staff_router)
app.include_router(orders_router)
app.include_router(staff_history_router)
app.include_router(staff_orders_router)
app.include_router(staff_queue_router)
app.include_router(staff_menu_router)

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
    """Drinks ordered by category then name, each with all its variants.

    Sold-out variants are listed too, with available false (step 18), so the customer page can
    show them as "Sold out". A drink is available when at least one of its variants is.
    """
    conn = connect()
    try:
        rows = conn.execute(
            """
            SELECT i.id AS item_id, i.name, i.name_th, i.category,
                   v.id AS variant_id, v.temperature, v.size, v.price_baht, v.available
            FROM menu_items i
            JOIN menu_variants v ON v.menu_item_id = i.id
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
                "available": False,
                "variants": [],
            },
        )
        available = bool(row["available"])
        drink["available"] = drink["available"] or available
        drink["variants"].append(
            {
                "id": row["variant_id"],
                "temperature": row["temperature"],
                "size": row["size"],
                "price_baht": row["price_baht"],
                "available": available,
            }
        )
    return list(drinks.values())
