"""
SAP Supply Chain Data Generator
================================
Simulates real SAP MM/PP module tables:
  - EKKO  : Purchase Order Headers
  - EKPO  : Purchase Order Line Items
  - LFA1  : Vendor Master Data
  - MARD  : Inventory / Stock per Plant
  - EKET  : Delivery Schedules (promised vs actual dates)

This mimics exactly what an analyst would extract from SAP
via SE16N table browser or an ODBC/RFC connector.
"""

import sqlite3
import random
import os
from datetime import datetime, timedelta

random.seed(42)

# ─── Configuration ────────────────────────────────────────────────────────────
DB_PATH = os.path.join(os.path.dirname(__file__), "supply_chain.db")

VENDORS = [
    ("V001", "Tanaka Industrial Parts",  "Japan",      "Electronics"),
    ("V002", "SteelCraft GmbH",          "Germany",    "Raw Materials"),
    ("V003", "LogiTrans Asia",           "Singapore",  "Logistics"),
    ("V004", "AutoComponents Ltd",       "USA",        "Automotive"),
    ("V005", "TechSupply Co",            "South Korea","Electronics"),
    ("V006", "EuroMetals AG",            "Austria",    "Raw Materials"),
    ("V007", "Pacific Sourcing Inc",     "Taiwan",     "Electronics"),
    ("V008", "MidWest Fabricators",      "USA",        "Manufacturing"),
]

MATERIALS = [
    ("M001", "Circuit Board A-Class",  "Electronics",   250.00),
    ("M002", "Steel Rod 10mm",         "Raw Materials",  18.50),
    ("M003", "Bearing Assembly 6205",  "Mechanical",     42.00),
    ("M004", "Copper Wire Spool 1kg",  "Raw Materials",  95.00),
    ("M005", "Hydraulic Seal Kit",     "Mechanical",    130.00),
    ("M006", "PCB Resistor Pack",      "Electronics",    12.75),
    ("M007", "Aluminum Sheet 2mm",     "Raw Materials",  67.00),
    ("M008", "Motor Controller Unit",  "Electronics",  520.00),
]

PLANTS = ["P001-Tokyo", "P002-Berlin", "P003-Chicago", "P004-Singapore"]


def random_date(start_days_ago=365, end_days_ago=0):
    days_ago = random.randint(end_days_ago, start_days_ago)
    return (datetime.today() - timedelta(days=days_ago)).strftime("%Y-%m-%d")


def build_database():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    # ── Drop & recreate ────────────────────────────────────────────────────────
    for tbl in ["EKET", "EKPO", "EKKO", "LFA1", "MARD"]:
        cur.execute(f"DROP TABLE IF EXISTS {tbl}")

    # ── LFA1: Vendor Master ────────────────────────────────────────────────────
    cur.execute("""
        CREATE TABLE LFA1 (
            vendor_id       TEXT PRIMARY KEY,
            vendor_name     TEXT,
            country         TEXT,
            category        TEXT,
            payment_terms   INTEGER,   -- days
            active          INTEGER    -- 1 / 0
        )
    """)
    for v in VENDORS:
        cur.execute("INSERT INTO LFA1 VALUES (?,?,?,?,?,1)",
                    (*v, random.choice([30, 45, 60, 90])))

    # ── EKKO: PO Headers ──────────────────────────────────────────────────────
    cur.execute("""
        CREATE TABLE EKKO (
            po_number       TEXT PRIMARY KEY,
            vendor_id       TEXT,
            plant           TEXT,
            po_date         TEXT,
            po_status       TEXT,   -- OPEN / CLOSED / CANCELLED
            buyer           TEXT,
            FOREIGN KEY (vendor_id) REFERENCES LFA1(vendor_id)
        )
    """)
    buyers = ["Tanaka R.", "Schmidt A.", "Patel N.", "Chen W.", "Garcia M."]
    po_records = []
    for i in range(1, 401):
        po_num  = f"PO{i:05d}"
        vendor  = random.choice(VENDORS)[0]
        plant   = random.choice(PLANTS)
        po_date = random_date(400, 10)
        status  = random.choices(["OPEN","CLOSED","CANCELLED"],[0.3,0.6,0.1])[0]
        buyer   = random.choice(buyers)
        po_records.append((po_num, vendor, plant, po_date, status, buyer))
        cur.execute("INSERT INTO EKKO VALUES (?,?,?,?,?,?)",
                    (po_num, vendor, plant, po_date, status, buyer))

    # ── EKPO: PO Line Items ───────────────────────────────────────────────────
    cur.execute("""
        CREATE TABLE EKPO (
            po_number       TEXT,
            line_item       INTEGER,
            material_id     TEXT,
            material_desc   TEXT,
            category        TEXT,
            quantity        INTEGER,
            unit_price      REAL,
            total_value     REAL,
            currency        TEXT,
            PRIMARY KEY (po_number, line_item)
        )
    """)
    for po_num, vendor, plant, po_date, status, buyer in po_records:
        n_lines = random.randint(1, 4)
        chosen  = random.sample(MATERIALS, min(n_lines, len(MATERIALS)))
        for idx, mat in enumerate(chosen, 1):
            qty   = random.randint(10, 500)
            price = mat[3] * random.uniform(0.85, 1.15)
            cur.execute("INSERT INTO EKPO VALUES (?,?,?,?,?,?,?,?,?)",
                        (po_num, idx, mat[0], mat[1], mat[2],
                         qty, round(price,2), round(qty*price,2), "USD"))

    # ── EKET: Delivery Schedules (promised vs actual) ─────────────────────────
    cur.execute("""
        CREATE TABLE EKET (
            po_number           TEXT,
            line_item           INTEGER,
            promised_date       TEXT,
            actual_delivery     TEXT,
            quantity_delivered  INTEGER,
            quantity_ordered    INTEGER,
            delivery_status     TEXT,   -- ON_TIME / LATE / EARLY / PENDING
            delay_days          INTEGER,
            PRIMARY KEY (po_number, line_item)
        )
    """)
    cur.execute("""
        SELECT p.po_number, p.line_item, p.quantity, k.po_date
        FROM EKPO p JOIN EKKO k ON p.po_number = k.po_number
    """)
    lines = cur.fetchall()
    for po_num, line_item, qty_ordered, po_date in lines:
        # promised delivery = PO date + vendor lead time (1-8 weeks)
        po_dt       = datetime.strptime(po_date, "%Y-%m-%d")
        promised_dt = po_dt + timedelta(days=random.randint(7, 56))
        promised    = promised_dt.strftime("%Y-%m-%d")

        # 70% chance delivered, 30% still pending; future-dated promises stay pending
        if promised_dt <= datetime.today() and random.random() < 0.70:
            delay   = int(random.gauss(3, 6))
            delay   = max(-5, min(30, delay))
            actual_dt   = promised_dt + timedelta(days=delay)
            actual      = actual_dt.strftime("%Y-%m-%d")
            qty_del     = int(qty_ordered * random.uniform(0.85, 1.0))
            if   delay <= 0:  dstatus = "EARLY"
            elif delay <= 2:  dstatus = "ON_TIME"
            else:              dstatus = "LATE"
        else:
            actual  = None
            qty_del = 0
            delay   = None
            dstatus = "PENDING"

        cur.execute("INSERT INTO EKET VALUES (?,?,?,?,?,?,?,?)",
                    (po_num, line_item, promised, actual,
                     qty_del, qty_ordered, dstatus, delay))

    # ── MARD: Inventory per Plant ─────────────────────────────────────────────
    cur.execute("""
        CREATE TABLE MARD (
            plant           TEXT,
            material_id     TEXT,
            material_desc   TEXT,
            unrestricted_stock  INTEGER,
            safety_stock    INTEGER,
            reorder_point   INTEGER,
            last_updated    TEXT,
            PRIMARY KEY (plant, material_id)
        )
    """)
    for plant in PLANTS:
        for mat in MATERIALS:
            stock   = random.randint(0, 2000)
            safety  = random.randint(50, 200)
            reorder = safety + random.randint(20, 100)
            cur.execute("INSERT INTO MARD VALUES (?,?,?,?,?,?,?)",
                        (plant, mat[0], mat[1], stock,
                         safety, reorder,
                         datetime.today().strftime("%Y-%m-%d")))

    conn.commit()
    conn.close()
    print(f"✅  Database created at: {DB_PATH}")
    print(f"    Tables: LFA1, EKKO, EKPO, EKET, MARD")

    # Quick row counts
    conn = sqlite3.connect(DB_PATH)
    for tbl in ["LFA1","EKKO","EKPO","EKET","MARD"]:
        n = conn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
        print(f"    {tbl}: {n:,} rows")
    conn.close()


if __name__ == "__main__":
    build_database()
