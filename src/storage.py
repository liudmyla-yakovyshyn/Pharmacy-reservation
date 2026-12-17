"""Database container for Pharmacy Reservation (SQLite).

Schema mirrors the ERD in docs/2-structure/README.md.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

DDL_SCRIPT = """
CREATE TABLE IF NOT EXISTS branches (
    id            INTEGER PRIMARY KEY,
    name          TEXT NOT NULL,
    address       TEXT NOT NULL,
    opening_hours TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS pharmacists (
    id             INTEGER PRIMARY KEY,
    branch_id      INTEGER NOT NULL REFERENCES branches (id),
    full_name      TEXT NOT NULL,
    license_number TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS medicines (
    id                    INTEGER PRIMARY KEY,
    name                  TEXT NOT NULL,
    dosage_form           TEXT NOT NULL,
    unit_price            REAL NOT NULL CHECK (unit_price > 0),
    requires_prescription INTEGER NOT NULL CHECK (requires_prescription IN (0, 1))
);

CREATE TABLE IF NOT EXISTS categories (
    id   INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS medicine_categories (
    medicine_id INTEGER NOT NULL REFERENCES medicines (id),
    category_id INTEGER NOT NULL REFERENCES categories (id),
    PRIMARY KEY (medicine_id, category_id)
);

CREATE TABLE IF NOT EXISTS branch_stocks (
    id               INTEGER PRIMARY KEY,
    branch_id        INTEGER NOT NULL REFERENCES branches (id),
    medicine_id      INTEGER NOT NULL REFERENCES medicines (id),
    quantity_on_hand INTEGER NOT NULL CHECK (quantity_on_hand >= 0),
    UNIQUE (branch_id, medicine_id)
);

CREATE TABLE IF NOT EXISTS patients (
    id        INTEGER PRIMARY KEY,
    full_name TEXT NOT NULL,
    phone     TEXT NOT NULL UNIQUE,
    email     TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS reservations (
    id              INTEGER PRIMARY KEY,
    patient_id      INTEGER NOT NULL REFERENCES patients (id),
    branch_stock_id INTEGER NOT NULL REFERENCES branch_stocks (id),
    pharmacist_id   INTEGER REFERENCES pharmacists (id),
    quantity        INTEGER NOT NULL CHECK (quantity BETWEEN 1 AND 5),
    pickup_code     TEXT NOT NULL UNIQUE,
    created_at      TEXT NOT NULL,
    ready_at        TEXT,
    status          TEXT NOT NULL CHECK (
        status IN ('Requested', 'Ready', 'PickedUp', 'Cancelled', 'Expired')
    )
);
"""

SEED_SCRIPT = """
INSERT INTO branches (id, name, address, opening_hours) VALUES
    (1, 'Central Pharmacy', '14 Nezalezhnosti St', '08:00-21:00'),
    (2, 'Parkview Pharmacy', '72 Shevchenka Ave', '08:00-20:00');

INSERT INTO pharmacists (id, branch_id, full_name, license_number) VALUES
    (1, 1, 'Iryna Savchenko', 'PH-LIC-1042'),
    (2, 2, 'Mykola Hrytsenko', 'PH-LIC-2089');

INSERT INTO categories (id, name) VALUES
    (1, 'Pain Relief'),
    (2, 'Cold and Flu'),
    (3, 'Vitamins');

INSERT INTO medicines (id, name, dosage_form, unit_price, requires_prescription) VALUES
    (1, 'Ibuprofen 400mg', 'Tablets, 20 pcs', 95.50, 0),
    (2, 'Paracetamol 500mg', 'Tablets, 12 pcs', 54.00, 0),
    (3, 'Vitamin D3 2000 IU', 'Capsules, 60 pcs', 240.00, 0),
    (4, 'Amoxicillin 500mg', 'Capsules, 16 pcs', 185.00, 1);

INSERT INTO medicine_categories (medicine_id, category_id) VALUES
    (1, 1),
    (2, 1),
    (2, 2),
    (3, 3),
    (4, 2);

INSERT INTO branch_stocks (id, branch_id, medicine_id, quantity_on_hand) VALUES
    (1, 1, 1, 6),
    (2, 1, 2, 10),
    (3, 1, 3, 2),
    (4, 2, 1, 4),
    (5, 2, 4, 5);

INSERT INTO patients (id, full_name, phone, email) VALUES
    (1, 'Oksana Melnychenko', '+380500000101', 'oksana.m@example.test'),
    (2, 'Roman Koval', '+380500000102', 'roman.k@example.test'),
    (3, 'Sofiia Bondarenko', '+380500000103', 'sofiia.b@example.test');
"""


def open_db(db_path: str | Path = "pharmacy.db", seed: bool = False) -> sqlite3.Connection:
    """Open SQLite connection with foreign keys enabled, creating tables and optional demo data."""
    conn = sqlite3.connect(str(db_path), isolation_level=None, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(DDL_SCRIPT)
    if seed and conn.execute("SELECT COUNT(*) FROM branches").fetchone()[0] == 0:
        conn.executescript(SEED_SCRIPT)
    return conn
