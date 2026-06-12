-- ============================================================
-- SAP Supply Chain Analytics — SQL Query Library
-- Author  : Portfolio Project (Supply Chain Analyst)
-- Engine  : SQLite (mirrors SAP MM/PP table structure)
-- Tables  : LFA1, EKKO, EKPO, EKET, MARD
-- ============================================================


-- ────────────────────────────────────────────────────────────
-- 1. SUPPLIER ON-TIME DELIVERY (OTD) RATE
--    KPI: What % of deliveries arrive on or before promised date?
--    Business use: Vendor scorecard, contract renewals
-- ────────────────────────────────────────────────────────────
SELECT
    l.vendor_id,
    l.vendor_name,
    l.country,
    COUNT(e.po_number)                                              AS total_deliveries,
    SUM(CASE WHEN e.delivery_status IN ('ON_TIME','EARLY') THEN 1 ELSE 0 END)
                                                                    AS on_time_count,
    ROUND(
        100.0 * SUM(CASE WHEN e.delivery_status IN ('ON_TIME','EARLY') THEN 1 ELSE 0 END)
              / COUNT(e.po_number), 1
    )                                                               AS otd_rate_pct,
    ROUND(AVG(CASE WHEN e.delay_days IS NOT NULL THEN e.delay_days END), 1)
                                                                    AS avg_delay_days
FROM EKET e
JOIN EKKO k  ON e.po_number = k.po_number
JOIN LFA1 l  ON k.vendor_id = l.vendor_id
WHERE e.delivery_status != 'PENDING'
GROUP BY l.vendor_id, l.vendor_name, l.country
ORDER BY otd_rate_pct DESC;


-- ────────────────────────────────────────────────────────────
-- 2. PURCHASE ORDER SPEND ANALYSIS BY CATEGORY
--    KPI: Where is the money going?
--    Business use: Spend categorisation, budget allocation
-- ────────────────────────────────────────────────────────────
SELECT
    p.category,
    COUNT(DISTINCT p.po_number)                 AS po_count,
    COUNT(*)                                    AS line_items,
    ROUND(SUM(p.total_value), 2)                AS total_spend_usd,
    ROUND(AVG(p.total_value), 2)                AS avg_line_value_usd,
    ROUND(
        100.0 * SUM(p.total_value)
              / SUM(SUM(p.total_value)) OVER (), 1
    )                                           AS spend_share_pct
FROM EKPO p
JOIN EKKO k ON p.po_number = k.po_number
WHERE k.po_status != 'CANCELLED'
GROUP BY p.category
ORDER BY total_spend_usd DESC;


-- ────────────────────────────────────────────────────────────
-- 3. INVENTORY RISK — STOCK BELOW REORDER POINT
--    KPI: Which plant/material combinations are at risk?
--    Business use: Replenishment triggers, stockout prevention
-- ────────────────────────────────────────────────────────────
SELECT
    m.plant,
    m.material_id,
    m.material_desc,
    m.unrestricted_stock,
    m.safety_stock,
    m.reorder_point,
    CASE
        WHEN m.unrestricted_stock = 0               THEN '🔴 STOCKOUT'
        WHEN m.unrestricted_stock < m.safety_stock  THEN '🟠 CRITICAL'
        WHEN m.unrestricted_stock < m.reorder_point THEN '🟡 REORDER NOW'
        ELSE                                             '🟢 OK'
    END                                             AS stock_status,
    m.reorder_point - m.unrestricted_stock          AS shortfall_units
FROM MARD m
ORDER BY
    CASE
        WHEN m.unrestricted_stock = 0              THEN 1
        WHEN m.unrestricted_stock < m.safety_stock THEN 2
        WHEN m.unrestricted_stock < m.reorder_point THEN 3
        ELSE 4
    END,
    m.plant;


-- ────────────────────────────────────────────────────────────
-- 4. MONTHLY PO TREND (last 12 months)
--    KPI: Procurement volume over time
--    Business use: Seasonal planning, budget burn rate
-- ────────────────────────────────────────────────────────────
SELECT
    STRFTIME('%Y-%m', k.po_date)                AS month,
    COUNT(DISTINCT k.po_number)                 AS po_count,
    COUNT(p.line_item)                          AS line_items,
    ROUND(SUM(p.total_value), 2)                AS total_spend_usd
FROM EKKO k
JOIN EKPO p ON k.po_number = p.po_number
WHERE k.po_date >= DATE('now', '-12 months')
  AND k.po_status != 'CANCELLED'
GROUP BY month
ORDER BY month;


-- ────────────────────────────────────────────────────────────
-- 5. TOP 10 MATERIALS BY TOTAL SPEND
--    Business use: Identify high-value items for negotiation
-- ────────────────────────────────────────────────────────────
SELECT
    p.material_id,
    p.material_desc,
    p.category,
    COUNT(*)                        AS times_ordered,
    SUM(p.quantity)                 AS total_qty,
    ROUND(SUM(p.total_value), 2)    AS total_spend_usd,
    ROUND(AVG(p.unit_price), 2)     AS avg_unit_price
FROM EKPO p
JOIN EKKO k ON p.po_number = k.po_number
WHERE k.po_status != 'CANCELLED'
GROUP BY p.material_id, p.material_desc, p.category
ORDER BY total_spend_usd DESC
LIMIT 10;


-- ────────────────────────────────────────────────────────────
-- 6. VENDOR PERFORMANCE SCORECARD (combined KPIs)
--    Joins OTD + Spend for executive-level vendor ranking
-- ────────────────────────────────────────────────────────────
WITH vendor_spend AS (
    SELECT k.vendor_id,
           ROUND(SUM(p.total_value), 2) AS total_spend
    FROM EKKO k
    JOIN EKPO p ON k.po_number = p.po_number
    WHERE k.po_status != 'CANCELLED'
    GROUP BY k.vendor_id
),
vendor_otd AS (
    SELECT k.vendor_id,
           COUNT(*)  AS deliveries,
           ROUND(
               100.0 * SUM(CASE WHEN e.delivery_status IN ('ON_TIME','EARLY') THEN 1 ELSE 0 END)
                     / COUNT(*), 1
           ) AS otd_pct,
           ROUND(AVG(CASE WHEN e.delay_days IS NOT NULL THEN e.delay_days END), 1) AS avg_delay
    FROM EKET e
    JOIN EKKO k ON e.po_number = k.po_number
    WHERE e.delivery_status != 'PENDING'
    GROUP BY k.vendor_id
)
SELECT
    l.vendor_id,
    l.vendor_name,
    l.country,
    l.category                  AS vendor_type,
    vs.total_spend              AS total_spend_usd,
    vo.deliveries,
    vo.otd_pct                  AS otd_rate_pct,
    vo.avg_delay                AS avg_delay_days,
    CASE
        WHEN vo.otd_pct >= 95 AND vs.total_spend > 100000 THEN 'STRATEGIC'
        WHEN vo.otd_pct >= 85                              THEN 'PREFERRED'
        WHEN vo.otd_pct >= 70                              THEN 'APPROVED'
        ELSE                                                    'REVIEW'
    END                         AS vendor_tier
FROM LFA1 l
JOIN vendor_spend vs ON l.vendor_id = vs.vendor_id
JOIN vendor_otd   vo ON l.vendor_id = vo.vendor_id
ORDER BY vo.otd_pct DESC, vs.total_spend DESC;


-- ────────────────────────────────────────────────────────────
-- 7. OPEN PO AGING REPORT
--    Business use: Flag overdue open orders, escalate to buyers
-- ────────────────────────────────────────────────────────────
SELECT
    k.po_number,
    l.vendor_name,
    k.plant,
    k.buyer,
    k.po_date,
    CAST(JULIANDAY('now') - JULIANDAY(k.po_date) AS INTEGER)  AS age_days,
    ROUND(SUM(p.total_value), 2)                               AS po_value_usd,
    CASE
        WHEN JULIANDAY('now') - JULIANDAY(k.po_date) > 180 THEN 'CRITICAL (>180d)'
        WHEN JULIANDAY('now') - JULIANDAY(k.po_date) > 90  THEN 'HIGH (>90d)'
        WHEN JULIANDAY('now') - JULIANDAY(k.po_date) > 30  THEN 'MEDIUM (>30d)'
        ELSE                                                     'NORMAL'
    END                                                        AS aging_bucket
FROM EKKO k
JOIN LFA1 l  ON k.vendor_id = l.vendor_id
JOIN EKPO p  ON k.po_number = p.po_number
WHERE k.po_status = 'OPEN'
GROUP BY k.po_number, l.vendor_name, k.plant, k.buyer, k.po_date
ORDER BY age_days DESC
LIMIT 20;
