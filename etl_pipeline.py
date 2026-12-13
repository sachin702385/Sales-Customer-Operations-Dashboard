import os
import sqlite3
import pandas as pd
import numpy as np

RAW_XLSX = os.path.join("data", "raw", "sales_and_support_raw.xlsx")
PROCESSED_DIR = os.path.join("data", "processed")
DB_PATH = os.path.join("database", "operations_analytics.db")


def run_etl():
    os.makedirs(PROCESSED_DIR, exist_ok=True)
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)

    # Read multi-sheet Excel workbook
    xls = pd.ExcelFile(RAW_XLSX)
    customers = pd.read_excel(xls, "Customers")
    sales = pd.read_excel(xls, "Sales_Pipeline")
    tickets = pd.read_excel(xls, "Support_Tickets")

    raw_counts = (len(customers), len(sales), len(tickets))

    # Clean Customers
    customers.drop_duplicates(subset=["customer_id"], inplace=True)
    customers["region"] = customers["region"].fillna("Unknown").str.strip()

    # Clean Sales Pipeline
    sales.drop_duplicates(subset=["deal_id"], inplace=True)
    sales["stage"] = sales["stage"].astype(str).str.strip().str.title()
    sales["region"] = sales["region"].fillna(sales["customer_id"].map(customers.set_index("customer_id")["region"]))
    median_val = sales["deal_value_inr"].median()
    sales["deal_value_inr"] = sales["deal_value_inr"].fillna(median_val)
    sales["deal_month"] = pd.to_datetime(sales["deal_date"]).dt.strftime("%Y-%m")

    # Clean Support Tickets
    tickets.drop_duplicates(subset=["ticket_id"], inplace=True)
    tickets["created_dt"] = pd.to_datetime(tickets["created_at"])
    tickets["resolved_dt"] = pd.to_datetime(tickets["resolved_at"])
    calc_hrs = (tickets["resolved_dt"] - tickets["created_dt"]).dt.total_seconds() / 3600.0
    tickets["resolution_hours"] = tickets["resolution_hours"].fillna(calc_hrs).round(2)
    tickets["sla_breached"] = np.where(tickets["resolution_hours"] > tickets["sla_target_hours"], 1, 0)
    tickets["ticket_month"] = tickets["created_dt"].dt.strftime("%Y-%m")

    # Export cleaned CSVs for Power BI / Excel
    customers.to_csv(os.path.join(PROCESSED_DIR, "clean_customers.csv"), index=False)
    sales.to_csv(os.path.join(PROCESSED_DIR, "clean_sales.csv"), index=False)
    tickets.drop(columns=["created_dt", "resolved_dt"]).to_csv(os.path.join(PROCESSED_DIR, "clean_tickets.csv"), index=False)

    # Load into real SQLite relational database with indexes & views
    conn = sqlite3.connect(DB_PATH)
    customers.to_sql("customers", conn, if_exists="replace", index=False)
    sales.to_sql("sales_deals", conn, if_exists="replace", index=False)
    tickets.drop(columns=["created_dt", "resolved_dt"]).to_sql("support_tickets", conn, if_exists="replace", index=False)

    conn.executescript("""
        CREATE INDEX IF NOT EXISTS idx_sales_region ON sales_deals(region);
        CREATE INDEX IF NOT EXISTS idx_sales_month ON sales_deals(deal_month);
        CREATE INDEX IF NOT EXISTS idx_tickets_cust ON support_tickets(customer_id);
        CREATE INDEX IF NOT EXISTS idx_tickets_pri ON support_tickets(priority);

        DROP VIEW IF EXISTS vw_customer_health;
        CREATE VIEW vw_customer_health AS
        SELECT
            c.customer_id,
            c.company_name,
            c.region,
            c.segment,
            c.plan_tier,
            c.monthly_mrr_inr,
            c.is_churned,
            COALESCE(SUM(CASE WHEN s.stage = 'Closed Won' THEN s.deal_value_inr ELSE 0 END), 0) AS total_won_revenue,
            COUNT(DISTINCT t.ticket_id) AS total_tickets,
            ROUND(COALESCE(AVG(t.resolution_hours), 0), 2) AS avg_resolution_hrs,
            COALESCE(SUM(t.sla_breached), 0) AS breached_tickets
        FROM customers c
        LEFT JOIN sales_deals s ON c.customer_id = s.customer_id
        LEFT JOIN support_tickets t ON c.customer_id = t.customer_id
        GROUP BY c.customer_id;
    """)
    conn.commit()
    conn.close()

    clean_counts = (len(customers), len(sales), len(tickets))
    print(f"ETL Complete! Raw rows: {raw_counts} -> Clean rows: {clean_counts}")
    print(f"SQLite Database updated at: {DB_PATH}")


if __name__ == "__main__":
    run_etl()
