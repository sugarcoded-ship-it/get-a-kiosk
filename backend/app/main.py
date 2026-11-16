"""Get A backend — setup stage (health + menu only)."""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.db import connect

app = FastAPI(title="Get A API")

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
    conn = connect()
    try:
        rows = conn.execute(
            "SELECT id, name, price_baht FROM menu_items WHERE available = 1 ORDER BY rowid"
        ).fetchall()
    finally:
        conn.close()
    return [dict(row) for row in rows]
