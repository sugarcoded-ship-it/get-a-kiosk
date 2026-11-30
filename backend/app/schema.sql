-- Get A schema: menu (drinks + priced variants), staff accounts and sessions,
-- orders with daily queue numbers, and order items with sweetness.
-- Timestamps are ISO 8601 UTC text. queue_date is the Bangkok date of paid_at.

CREATE TABLE IF NOT EXISTS menu_items (
    id        TEXT PRIMARY KEY,
    name      TEXT NOT NULL,
    name_th   TEXT NOT NULL,
    category  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS menu_variants (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    menu_item_id  TEXT NOT NULL REFERENCES menu_items(id),
    temperature   TEXT NOT NULL CHECK (temperature IN ('HOT', 'ICED', 'BLENDED')),
    size          TEXT NOT NULL CHECK (size IN ('ONE', 'M', 'L')),
    price_baht    INTEGER NOT NULL CHECK (price_baht >= 0),
    available     INTEGER NOT NULL DEFAULT 1 CHECK (available IN (0, 1)),
    UNIQUE (menu_item_id, temperature, size)
);

CREATE TABLE IF NOT EXISTS staff_users (
    username      TEXT PRIMARY KEY,
    password_hash TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS staff_sessions (
    token       TEXT PRIMARY KEY,
    username    TEXT NOT NULL REFERENCES staff_users(username),
    created_at  TEXT NOT NULL,   -- ISO 8601 UTC
    expires_at  TEXT NOT NULL    -- ISO 8601 UTC (login + 8 h, set by code later)
);

CREATE TABLE IF NOT EXISTS orders (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    status         TEXT NOT NULL DEFAULT 'PENDING_PAYMENT'
                   CHECK (status IN ('PENDING_PAYMENT', 'PAYMENT_FAILED', 'PAID',
                                     'PREPARING', 'READY', 'COLLECTED', 'CANCELLED')),
    customer_name  TEXT NOT NULL
                   CHECK (length(trim(customer_name)) >= 1 AND length(customer_name) <= 20),
    customer_token TEXT NOT NULL UNIQUE,
    total_baht     INTEGER NOT NULL CHECK (total_baht >= 0),
    queue_date     TEXT,      -- YYYY-MM-DD, Bangkok date of paid_at; NULL until paid
    queue_number   INTEGER CHECK (queue_number > 0),
    created_at     TEXT NOT NULL,
    paid_at        TEXT,
    ready_at       TEXT,
    collected_at   TEXT,
    cancelled_at   TEXT,
    -- Step 22: why "Can't make" was pressed, and whether the (simulated) payment was given back.
    -- Written as column constraints so core/db.py can add the same definitions to an existing
    -- database with ALTER TABLE (keep both in sync; a test compares them).
    cancel_reason  TEXT CHECK (cancel_reason IS NULL OR
                   (cancel_reason IN ('SOLD_OUT', 'SHOP_CLOSING', 'OTHER') AND status = 'CANCELLED')),
    refund_status  TEXT NOT NULL DEFAULT 'NONE'
                   CHECK (refund_status IN ('NONE', 'PENDING', 'REFUNDED')
                          AND (refund_status = 'NONE' OR status = 'CANCELLED')),
    refunded_at    TEXT CHECK ((refunded_at IS NULL) = (refund_status <> 'REFUNDED')),
    UNIQUE (queue_date, queue_number),
    CHECK ((queue_date IS NULL) = (queue_number IS NULL))
);

CREATE TABLE IF NOT EXISTS order_items (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id          INTEGER NOT NULL REFERENCES orders(id),
    variant_id        INTEGER NOT NULL REFERENCES menu_variants(id),
    quantity          INTEGER NOT NULL CHECK (quantity BETWEEN 1 AND 10),
    sweetness_percent INTEGER NOT NULL DEFAULT 100
                      CHECK (sweetness_percent IN (0, 25, 50, 100)),
    unit_price_baht   INTEGER NOT NULL CHECK (unit_price_baht >= 0),
    line_total_baht   INTEGER NOT NULL CHECK (line_total_baht >= 0)
);

CREATE INDEX IF NOT EXISTS idx_menu_variants_menu_item_id ON menu_variants(menu_item_id);
CREATE INDEX IF NOT EXISTS idx_orders_status ON orders(status);
CREATE INDEX IF NOT EXISTS idx_orders_paid_at ON orders(paid_at);
CREATE INDEX IF NOT EXISTS idx_order_items_order_id ON order_items(order_id);
CREATE INDEX IF NOT EXISTS idx_order_items_variant_id ON order_items(variant_id);
