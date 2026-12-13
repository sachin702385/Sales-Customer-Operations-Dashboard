# Sales & Customer Operations Performance Dashboard

A full-stack, live Data & Business Operations Analytics Web Application** built with **Python, Flask, Pandas, SQLite, SQL Views, and Chart.js**. It ingests multi-sheet raw Excel records (`Customers`, `Sales_Pipeline`, `Support_Tickets`), cleans duplicates and missing values via an automated ETL pipeline, loads a relational **SQLite** database (`operations_analytics.db`), and serves an interactive drill-down dashboard with live database writes and CSV/JSON exports.

Developed by: [Sachin Kumar](https://sachin702385.github.io) | [GitHub](https://github.com/sachin702385) | [LinkedIn](https://www.linkedin.com/in/sachin-kumar-1a29682b7/) | `sachin702385@gmail.com`

---

## Architecture & Real Workflow
1. Multi-Sheet Excel Ingestion & ETL (`etl_pipeline.py`):**
   - Reads `data/raw/sales_and_support_raw.xlsx` (3 sheets: `Customers`, `Sales_Pipeline`, `Support_Tickets`).
   - Deduplicates records, imputes missing regional/numerical values, standardizes deal stages, computes ticket resolution hours and SLA breach flags, and exports clean CSVs (`data/processed/`) ready for Power BI / Excel.
2. Real Relational Database (`database/operations_analytics.db`):**
   - Stores normalized `customers`, `sales_deals`, and `support_tickets` tables with indexes and a unified SQL View (`vw_customer_health`).
   - Supports live database inserts** (`POST /add-deal`) and on-demand ETL refresh** (`POST /run-etl`) directly from the UI.
3. Interactive Live BI Web App (`app.py` + `templates/dashboard.html`):**
   - Real-time SQL queries powering **Closed-Won Revenu Deal Conversion Rate**, Customer Churn Rate**, and **Average Support Resolution (MTTR)** KPIs.
   - Interactive drill-down filters by **Region** and **Customer Segment**, Chart.js visualizations, `/export-csv` report download, and `/api/kpis` JSON endpoint.

## Visual Snapshots
![Monthly Revenue Trend](charts/monthly_revenue_trend.png)
![Regional Conversion](charts/regional_conversion.png)

## Project Structure
```text
Sales-Customer-Operations-Dashboard/
├── app.py                              # Live Flask web app, SQL KPI queries & REST API
├── etl_pipeline.py                     # Multi-sheet Excel cleaning & SQLite loader
├── data/
│   ├── raw/sales_and_support_raw.xlsx  # Multi-sheet raw dataset (Customers, Sales, Support)
│   └── processed/                      # Cleaned CSVs ready for Power BI / Excel
├── database/
│   └── operations_analytics.db         # Live relational SQLite DB with SQL Views & Indexes
├── sql/
│   └── analytics_queries.sql           # Business SQL queries (Revenue, Churn, SLA, Risk)
├── templates/
│   └── dashboard.html                  # Bootstrap 5 + Chart.js interactive dashboard UI
├── charts/                             # Generated analytical charts
├── Procfile                            # Production deployment config (Render / Railway)
├── requirements.txt
└── README.md