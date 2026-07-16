# 🏭 SAP Analytics — Supply Chain Dashboard

> **End-to-end supply chain analytics project:**  
> SAP data modelling → SQL analytics → Interactive BI dashboard

---

## 📌 What This Project Demonstrates

| Skill | How it's shown here |
|---|---|
| **SAP MM/PP knowledge** | Simulated real SAP tables: EKKO, EKPO, LFA1, EKET, MARD |
| **SQL analytics** | 7 production-grade queries: OTD, spend, aging, inventory risk |
| **BI / dashboarding** | 5-page Streamlit dashboard (Power BI equivalent) |
| **Large dataset analysis** | 400 POs, ~1,000 delivery lines, 32 inventory positions |
| **Analyst storytelling** | KPI cards, executive overview, drill-down pages |

---

## 🗂️ Project Structure

```
sap-analytics/
├── generate_sap_data.py   # Generates realistic SAP-like SQLite DB
├── supply_chain.db        # SQLite database (auto-generated)
├── analytics_queries.sql  # 7 analytical SQL queries with comments
├── app.py                 # Streamlit BI dashboard (5 pages)
├── sap_table_guide.md     # SAP MM/PP table reference guide
├── requirements.txt
└── README.md
```

---

## 🗄️ SAP Table Reference (MM/PP Module)

These are **real SAP table names** used in production environments:

| Table | Description | Key Fields |
|---|---|---|
| `EKKO` | Purchase Order Header | PO number, vendor, plant, date, status |
| `EKPO` | PO Line Items | Material, quantity, price, category |
| `LFA1` | Vendor Master Data | Vendor ID, name, country, payment terms |
| `EKET` | Delivery Schedule Lines | Promised date, actual date, delay days |
| `MARD` | Material Stock per Plant | Unrestricted stock, safety stock, reorder point |

---

## 📊 Dashboard Pages

### 1. 📊 Executive Overview
- Total spend, OTD rate, open POs, inventory alerts
- 12-month spend trend (area chart)
- OTD rate by vendor (horizontal bar with target line)

### 2. 🚚 Supplier Performance
- Vendor matrix: OTD Rate vs Average Delay (bubble chart)
- Delivery status breakdown (stacked bar)
- Vendor scorecard with tier: STRATEGIC / PREFERRED / APPROVED / REVIEW

### 3. 📦 Inventory Risk
- Stock status by plant/material: STOCKOUT → CRITICAL → REORDER → OK
- At-risk materials bar chart
- Full inventory register

### 4. 💰 Spend Analysis
- Spend by category (pie chart)
- Spend by vendor (bar chart)
- Treemap: Category → Material drill-down

### 5. 📋 Open PO Aging
- Aging buckets: NORMAL / MEDIUM (>30d) / HIGH (>90d) / CRITICAL (>180d)
- Age distribution histogram
- Open PO register sorted by oldest first

---

## 🚀 How to Run

```bash
# 1. Clone the repo
git clone https://github.com/YOUR_USERNAME/sap-analytics.git
cd sap-analytics

# 2. Install dependencies
pip install -r requirements.txt

# 3. Launch the dashboard (sample data is generated automatically on first run)
streamlit run app.py

# Optional: regenerate the SAP sample data from scratch
python generate_sap_data.py
```
Opens at `http://localhost:8501`

---

## 🔍 Key SQL Patterns Used

```sql
-- Supplier OTD Rate (CASE + Aggregation)
ROUND(
    100.0 * SUM(CASE WHEN delivery_status IN ('ON_TIME','EARLY') THEN 1 ELSE 0 END)
          / COUNT(*), 1
) AS otd_rate_pct

-- Spend Share (Window Function)
ROUND(100.0 * SUM(p.total_value) / SUM(SUM(p.total_value)) OVER (), 1) AS share_pct

-- PO Aging (Date arithmetic)
CAST(JULIANDAY('now') - JULIANDAY(k.po_date) AS INTEGER) AS age_days

-- Vendor Scorecard (CTE + multi-table join)
WITH vendor_spend AS (...), vendor_otd AS (...)
SELECT ... FROM LFA1 l JOIN vendor_spend ... JOIN vendor_otd ...
```

---

## 🛠️ Tech Stack

| Layer | Tool | SAP Equivalent |
|---|---|---|
| Data source | SQLite | SAP HANA / Oracle |
| Query layer | SQL (SQLite dialect) | SAP SE16N / ABAP / ODBC |
| BI / Viz | Streamlit + Plotly | SAP Analytics Cloud / Power BI |
| Language | Python 3.10+ | — |

---

## 📄 License
MIT — free to use, fork, and build on.
