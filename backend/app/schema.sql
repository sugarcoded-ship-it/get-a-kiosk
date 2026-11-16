-- Setup-stage schema. The orders table is intentionally NOT defined yet;
-- it will be designed later in PLAN.md.

CREATE TABLE IF NOT EXISTS menu_items (
    id          TEXT PRIMARY KEY,
    name        TEXT NOT NULL,
    price_baht  INTEGER NOT NULL CHECK (price_baht >= 0),
    available   INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS staff_users (
    username      TEXT PRIMARY KEY,
    password_hash TEXT NOT NULL
);
