# SAP MM/PP Table Reference Guide

This guide explains the real SAP tables replicated in this project.
In a live SAP environment, you access these via **SE16N** (table browser)
or extract them through **ODBC / RFC connectors** into SQL/BI tools.

---

## EKKO — Purchase Order Header

**Transaction**: ME23N (display PO)  
**Key fields used**:

| Field | Description |
|---|---|
| EBELN | Purchase Order Number |
| LIFNR | Vendor ID (joins to LFA1) |
| WERKS | Plant |
| BEDAT | PO Creation Date |
| LOEKZ | Deletion indicator (status) |

---

## EKPO — Purchase Order Line Items

**One PO (EKKO) has many line items (EKPO)**  
**Key fields used**:

| Field | Description |
|---|---|
| EBELN | PO Number (FK to EKKO) |
| EBELP | Line Item Number |
| MATNR | Material Number |
| MENGE | Ordered Quantity |
| NETPR | Net Unit Price |
| WERKS | Plant |

---

## LFA1 — Vendor Master (General Data)

**Transaction**: XK03  

| Field | Description |
|---|---|
| LIFNR | Vendor ID |
| NAME1 | Vendor Name |
| LAND1 | Country Code |
| KTOKK | Account Group |

---

## EKET — Scheduling Agreement Delivery Schedule

Used for tracking **promised vs. actual delivery dates**:

| Field | Description |
|---|---|
| EBELN | PO Number |
| EBELP | Line Item |
| EINDT | Delivery Date (promised) |
| WAMNG | Goods Receipt Quantity |

---

## MARD — Storage Location Stock per Material

**Transaction**: MB52 (warehouse stocks report)

| Field | Description |
|---|---|
| WERKS | Plant |
| MATNR | Material Number |
| LGORT | Storage Location |
| LABST | Unrestricted-use stock |
| MINBE | Reorder Point |
| EISBE | Safety Stock |

---

## Connecting SAP to SQL / Power BI

In enterprise environments, data flows from SAP to BI tools via:

1. **SAP ODBC Connector** → direct SQL queries against SAP tables
2. **SAP RFC/BAPI** → function modules called from Python/Java
3. **SAP BW/HANA** → pre-aggregated data warehouse layer
4. **File export** (SE16N → CSV) → loaded into SQL/Power BI

This project simulates option 4 — the most common pattern in mid-size companies.
