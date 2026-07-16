"""
SAP Supply Chain Analytics Dashboard
=====================================
A Power-BI-style interactive dashboard built with Streamlit.
Demonstrates: SQL querying, KPI design, BI visualisation,
               large-dataset analysis — all skills requested
               in a Supply Chain Analyst role.

Run:  streamlit run app.py
"""

import sqlite3
import os
import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

# ─── Page config ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="SAP Supply Chain Analytics",
    page_icon="🏭",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─── DB path ──────────────────────────────────────────────────────────────────
BASE    = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE, "supply_chain.db")

if not os.path.exists(DB_PATH):
    from generate_sap_data import build_database
    with st.spinner("First run — generating SAP sample database…"):
        build_database()


@st.cache_data(ttl=60)
def query(sql: str) -> pd.DataFrame:
    conn = sqlite3.connect(DB_PATH)
    df   = pd.read_sql_query(sql, conn)
    conn.close()
    return df


# ─── Sidebar ──────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("# 🏭 SAP Analytics")
    st.markdown("## 🏭 Supply Chain Analytics")
    st.caption("Simulated SAP MM/PP data · SQLite backend")
    st.divider()
    page = st.radio(
        "Navigate",
        ["📊 Executive Overview",
         "🚚 Supplier Performance",
         "📦 Inventory Risk",
         "💰 Spend Analysis",
         "📋 Open PO Aging"],
    )
    st.divider()
    st.caption("SAP Tables: EKKO · EKPO · LFA1 · EKET · MARD")


# ════════════════════════════════════════════════════════════════════════════════
# PAGE 1 — Executive Overview
# ════════════════════════════════════════════════════════════════════════════════
if page == "📊 Executive Overview":

    st.title("📊 Executive Supply Chain Overview")
    st.caption("Source: SAP MM/PP — tables EKKO, EKPO, EKET, LFA1, MARD")
    st.divider()

    # ── KPI cards ─────────────────────────────────────────────────────────────
    kpi_spend = query("""
        SELECT ROUND(SUM(p.total_value)/1e6, 2) AS total_spend_m
        FROM EKPO p JOIN EKKO k ON p.po_number=k.po_number
        WHERE k.po_status != 'CANCELLED'
    """)
    kpi_otd = query("""
        SELECT ROUND(100.0*SUM(CASE WHEN delivery_status IN ('ON_TIME','EARLY') THEN 1 ELSE 0 END)
                    /COUNT(*),1) AS otd
        FROM EKET WHERE delivery_status != 'PENDING'
    """)
    kpi_open = query("""
        SELECT COUNT(*) AS open_pos FROM EKKO WHERE po_status='OPEN'
    """)
    kpi_risk = query("""
        SELECT COUNT(*) AS at_risk
        FROM MARD WHERE unrestricted_stock < reorder_point
    """)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("💵 Total Spend (USD)", f"${kpi_spend.iloc[0,0]}M")
    c2.metric("🚚 On-Time Delivery",  f"{kpi_otd.iloc[0,0]}%")
    c3.metric("📄 Open POs",          int(kpi_open.iloc[0,0]))
    c4.metric("⚠️ Inventory Alerts",  int(kpi_risk.iloc[0,0]))

    st.divider()

    # ── Monthly spend trend ───────────────────────────────────────────────────
    df_trend = query("""
        SELECT STRFTIME('%Y-%m', k.po_date) AS month,
               ROUND(SUM(p.total_value)/1000,1) AS spend_k
        FROM EKKO k JOIN EKPO p ON k.po_number=p.po_number
        WHERE k.po_status != 'CANCELLED'
          AND k.po_date >= DATE('now','-12 months')
        GROUP BY month ORDER BY month
    """)
    fig_trend = px.area(
        df_trend, x="month", y="spend_k",
        title="Monthly Procurement Spend (last 12 months, USD '000s)",
        labels={"month":"Month","spend_k":"Spend (USD '000s)"},
        color_discrete_sequence=["#CC0000"],
    )
    fig_trend.update_layout(showlegend=False)
    st.plotly_chart(fig_trend, width="stretch")

    # ── OTD by vendor ─────────────────────────────────────────────────────────
    df_otd = query("""
        SELECT l.vendor_name,
               ROUND(100.0*SUM(CASE WHEN e.delivery_status IN ('ON_TIME','EARLY') THEN 1 ELSE 0 END)
                         /COUNT(*),1) AS otd_pct
        FROM EKET e JOIN EKKO k ON e.po_number=k.po_number
                    JOIN LFA1 l ON k.vendor_id=l.vendor_id
        WHERE e.delivery_status != 'PENDING'
        GROUP BY l.vendor_name ORDER BY otd_pct
    """)
    fig_bar = px.bar(
        df_otd, x="otd_pct", y="vendor_name", orientation="h",
        title="On-Time Delivery Rate by Vendor (%)",
        labels={"otd_pct":"OTD %","vendor_name":""},
        color="otd_pct",
        color_continuous_scale=["#CC0000","#FF8800","#00AA44"],
        range_color=[50,100],
    )
    fig_bar.add_vline(x=90, line_dash="dash", line_color="grey",
                      annotation_text="90% target")
    fig_bar.update_layout(coloraxis_showscale=False)
    st.plotly_chart(fig_bar, width="stretch")


# ════════════════════════════════════════════════════════════════════════════════
# PAGE 2 — Supplier Performance
# ════════════════════════════════════════════════════════════════════════════════
elif page == "🚚 Supplier Performance":

    st.title("🚚 Supplier Performance Scorecard")
    st.caption("SAP tables: EKET (delivery schedules) · EKKO (PO headers) · LFA1 (vendor master)")
    st.divider()

    df = query("""
        WITH vendor_spend AS (
            SELECT k.vendor_id, ROUND(SUM(p.total_value),2) AS total_spend
            FROM EKKO k JOIN EKPO p ON k.po_number=p.po_number
            WHERE k.po_status != 'CANCELLED' GROUP BY k.vendor_id
        ),
        vendor_otd AS (
            SELECT k.vendor_id,
                   COUNT(*) AS deliveries,
                   ROUND(100.0*SUM(CASE WHEN e.delivery_status IN ('ON_TIME','EARLY') THEN 1 ELSE 0 END)/COUNT(*),1) AS otd_pct,
                   ROUND(AVG(CASE WHEN e.delay_days IS NOT NULL THEN e.delay_days END),1) AS avg_delay
            FROM EKET e JOIN EKKO k ON e.po_number=k.po_number
            WHERE e.delivery_status != 'PENDING' GROUP BY k.vendor_id
        )
        SELECT l.vendor_name, l.country, l.category AS vendor_type,
               vs.total_spend, vo.deliveries, vo.otd_pct, vo.avg_delay,
               CASE
                   WHEN vo.otd_pct>=95 AND vs.total_spend>100000 THEN 'STRATEGIC'
                   WHEN vo.otd_pct>=85 THEN 'PREFERRED'
                   WHEN vo.otd_pct>=70 THEN 'APPROVED'
                   ELSE 'REVIEW'
               END AS vendor_tier
        FROM LFA1 l
        JOIN vendor_spend vs ON l.vendor_id=vs.vendor_id
        JOIN vendor_otd   vo ON l.vendor_id=vo.vendor_id
        ORDER BY vo.otd_pct DESC
    """)

    # Colour tiers
    tier_colour = {"STRATEGIC":"🔵","PREFERRED":"🟢","APPROVED":"🟡","REVIEW":"🔴"}
    df["tier_label"] = df["vendor_tier"].map(tier_colour) + " " + df["vendor_tier"]

    col1, col2 = st.columns([3,2])
    with col1:
        fig = px.scatter(
            df, x="avg_delay", y="otd_pct",
            size="total_spend", color="vendor_tier",
            hover_name="vendor_name",
            title="Vendor Matrix: OTD Rate vs Average Delay",
            labels={"avg_delay":"Avg Delay (days)","otd_pct":"OTD Rate (%)"},
            color_discrete_map={
                "STRATEGIC":"#0066CC","PREFERRED":"#00AA44",
                "APPROVED":"#FF8800","REVIEW":"#CC0000"
            },
        )
        fig.add_hline(y=90, line_dash="dash", line_color="grey",
                      annotation_text="90% OTD target")
        st.plotly_chart(fig, width="stretch")
    with col2:
        st.markdown("#### Vendor Scorecard")
        show_cols = ["vendor_name","otd_pct","avg_delay","vendor_tier"]
        styled = df[show_cols].rename(columns={
            "vendor_name":"Vendor","otd_pct":"OTD %",
            "avg_delay":"Avg Delay","vendor_tier":"Tier"
        })
        st.dataframe(styled, width="stretch", hide_index=True)

    # Delivery status breakdown
    df_status = query("""
        SELECT l.vendor_name, e.delivery_status, COUNT(*) AS cnt
        FROM EKET e JOIN EKKO k ON e.po_number=k.po_number
                    JOIN LFA1 l ON k.vendor_id=l.vendor_id
        GROUP BY l.vendor_name, e.delivery_status
    """)
    fig2 = px.bar(
        df_status, x="vendor_name", y="cnt", color="delivery_status",
        title="Delivery Status Breakdown by Vendor",
        labels={"cnt":"Deliveries","vendor_name":"","delivery_status":"Status"},
        color_discrete_map={"ON_TIME":"#00AA44","EARLY":"#0066CC",
                            "LATE":"#CC0000","PENDING":"#AAAAAA"},
        barmode="stack",
    )
    st.plotly_chart(fig2, width="stretch")


# ════════════════════════════════════════════════════════════════════════════════
# PAGE 3 — Inventory Risk
# ════════════════════════════════════════════════════════════════════════════════
elif page == "📦 Inventory Risk":

    st.title("📦 Inventory Risk Dashboard")
    st.caption("SAP table: MARD (material stock per plant)")
    st.divider()

    df = query("""
        SELECT plant, material_id, material_desc,
               unrestricted_stock, safety_stock, reorder_point,
               CASE
                   WHEN unrestricted_stock = 0              THEN 'STOCKOUT'
                   WHEN unrestricted_stock < safety_stock   THEN 'CRITICAL'
                   WHEN unrestricted_stock < reorder_point  THEN 'REORDER'
                   ELSE 'OK'
               END AS stock_status,
               reorder_point - unrestricted_stock AS shortfall
        FROM MARD ORDER BY
               CASE WHEN unrestricted_stock=0 THEN 1
                    WHEN unrestricted_stock<safety_stock THEN 2
                    WHEN unrestricted_stock<reorder_point THEN 3
                    ELSE 4 END
    """)

    # Summary counts
    status_counts = df["stock_status"].value_counts()
    cols = st.columns(4)
    for i, (status, colour, emoji) in enumerate([
        ("STOCKOUT","#CC0000","🔴"),("CRITICAL","#FF4400","🟠"),
        ("REORDER","#FF8800","🟡"),("OK","#00AA44","🟢")
    ]):
        cnt = status_counts.get(status, 0)
        cols[i].metric(f"{emoji} {status}", cnt)

    st.divider()

    col1, col2 = st.columns(2)
    with col1:
        fig_pie = px.pie(
            df, names="stock_status",
            title="Stock Status Distribution",
            color="stock_status",
            color_discrete_map={"STOCKOUT":"#CC0000","CRITICAL":"#FF4400",
                                 "REORDER":"#FF8800","OK":"#00AA44"},
        )
        st.plotly_chart(fig_pie, width="stretch")

    with col2:
        risk_items = df[df["stock_status"].isin(["STOCKOUT","CRITICAL","REORDER"])]
        fig_bar = px.bar(
            risk_items.head(15), x="unrestricted_stock", y="material_desc",
            orientation="h", color="stock_status",
            title="At-Risk Materials — Stock vs Reorder Point",
            color_discrete_map={"STOCKOUT":"#CC0000","CRITICAL":"#FF4400","REORDER":"#FF8800"},
        )
        st.plotly_chart(fig_bar, width="stretch")

    st.markdown("#### 📋 Full Inventory Register")
    st.dataframe(
        df.rename(columns={"plant":"Plant","material_desc":"Material",
                            "unrestricted_stock":"Stock","safety_stock":"Safety",
                            "reorder_point":"Reorder Pt","stock_status":"Status",
                            "shortfall":"Shortfall"}),
        width="stretch", hide_index=True,
    )


# ════════════════════════════════════════════════════════════════════════════════
# PAGE 4 — Spend Analysis
# ════════════════════════════════════════════════════════════════════════════════
elif page == "💰 Spend Analysis":

    st.title("💰 Procurement Spend Analysis")
    st.caption("SAP tables: EKPO (line items) · EKKO (PO headers) · LFA1 (vendor master)")
    st.divider()

    df_cat = query("""
        SELECT p.category,
               COUNT(DISTINCT p.po_number) AS po_count,
               ROUND(SUM(p.total_value),2) AS total_spend,
               ROUND(100.0*SUM(p.total_value)/SUM(SUM(p.total_value)) OVER(),1) AS share_pct
        FROM EKPO p JOIN EKKO k ON p.po_number=k.po_number
        WHERE k.po_status != 'CANCELLED'
        GROUP BY p.category ORDER BY total_spend DESC
    """)

    df_vendor = query("""
        SELECT l.vendor_name, l.country,
               ROUND(SUM(p.total_value),2) AS spend
        FROM EKPO p JOIN EKKO k ON p.po_number=k.po_number
                    JOIN LFA1 l ON k.vendor_id=l.vendor_id
        WHERE k.po_status != 'CANCELLED'
        GROUP BY l.vendor_name, l.country ORDER BY spend DESC
    """)

    col1, col2 = st.columns(2)
    with col1:
        fig1 = px.pie(df_cat, names="category", values="total_spend",
                      title="Spend by Category",
                      color_discrete_sequence=px.colors.qualitative.Set2)
        st.plotly_chart(fig1, width="stretch")
    with col2:
        fig2 = px.bar(df_vendor, x="vendor_name", y="spend",
                      color="country",
                      title="Spend by Vendor",
                      labels={"spend":"USD","vendor_name":""},
                      color_discrete_sequence=px.colors.qualitative.Pastel)
        fig2.update_layout(xaxis_tickangle=-30)
        st.plotly_chart(fig2, width="stretch")

    # Top materials
    df_mat = query("""
        SELECT p.material_desc, p.category,
               SUM(p.quantity) AS total_qty,
               ROUND(SUM(p.total_value),2) AS total_spend,
               ROUND(AVG(p.unit_price),2) AS avg_price
        FROM EKPO p JOIN EKKO k ON p.po_number=k.po_number
        WHERE k.po_status != 'CANCELLED'
        GROUP BY p.material_desc, p.category
        ORDER BY total_spend DESC LIMIT 8
    """)
    fig3 = px.treemap(df_mat, path=["category","material_desc"],
                      values="total_spend",
                      title="Spend Treemap — Category → Material",
                      color="total_spend",
                      color_continuous_scale="Reds")
    st.plotly_chart(fig3, width="stretch")


# ════════════════════════════════════════════════════════════════════════════════
# PAGE 5 — Open PO Aging
# ════════════════════════════════════════════════════════════════════════════════
elif page == "📋 Open PO Aging":

    st.title("📋 Open Purchase Order Aging")
    st.caption("SAP tables: EKKO (PO headers) · EKPO (line items) · LFA1 (vendor master)")
    st.divider()

    df = query("""
        SELECT k.po_number, l.vendor_name, k.plant, k.buyer,
               k.po_date,
               CAST(JULIANDAY('now')-JULIANDAY(k.po_date) AS INTEGER) AS age_days,
               ROUND(SUM(p.total_value),2) AS po_value,
               CASE
                   WHEN JULIANDAY('now')-JULIANDAY(k.po_date)>180 THEN 'CRITICAL >180d'
                   WHEN JULIANDAY('now')-JULIANDAY(k.po_date)>90  THEN 'HIGH >90d'
                   WHEN JULIANDAY('now')-JULIANDAY(k.po_date)>30  THEN 'MEDIUM >30d'
                   ELSE 'NORMAL'
               END AS aging_bucket
        FROM EKKO k JOIN LFA1 l ON k.vendor_id=l.vendor_id
                    JOIN EKPO p ON k.po_number=p.po_number
        WHERE k.po_status='OPEN'
        GROUP BY k.po_number,l.vendor_name,k.plant,k.buyer,k.po_date
        ORDER BY age_days DESC
    """)

    bucket_counts = df["aging_bucket"].value_counts()
    cols = st.columns(4)
    for i, (bucket, colour) in enumerate([
        ("CRITICAL >180d","#CC0000"),("HIGH >90d","#FF4400"),
        ("MEDIUM >30d","#FF8800"),("NORMAL","#00AA44")
    ]):
        cols[i].metric(bucket, bucket_counts.get(bucket, 0))

    st.divider()

    col1, col2 = st.columns(2)
    with col1:
        fig1 = px.histogram(df, x="age_days", nbins=20,
                            title="Distribution of PO Age (days)",
                            color_discrete_sequence=["#CC0000"],
                            labels={"age_days":"Age (days)"})
        st.plotly_chart(fig1, width="stretch")
    with col2:
        fig2 = px.bar(
            df.groupby("aging_bucket")["po_value"].sum().reset_index(),
            x="aging_bucket", y="po_value",
            title="Total Value by Aging Bucket (USD)",
            color="aging_bucket",
            color_discrete_map={"CRITICAL >180d":"#CC0000","HIGH >90d":"#FF4400",
                                 "MEDIUM >30d":"#FF8800","NORMAL":"#00AA44"},
        )
        st.plotly_chart(fig2, width="stretch")

    st.markdown("#### 📋 Open PO Register (Top 30 Oldest)")
    st.dataframe(
        df.head(30).rename(columns={
            "po_number":"PO #","vendor_name":"Vendor","plant":"Plant",
            "buyer":"Buyer","po_date":"PO Date","age_days":"Age (days)",
            "po_value":"Value (USD)","aging_bucket":"Bucket"
        }),
        width="stretch", hide_index=True,
    )
