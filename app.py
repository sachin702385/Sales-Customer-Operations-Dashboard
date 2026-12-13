import os
import io
import csv
import sqlite3
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, Response
from etl_pipeline import run_etl, DB_PATH

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "sales_ops_analytics_2026")

if not os.path.exists(DB_PATH):
    run_etl()


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


@app.route("/")
def dashboard():
    region = request.args.get("region", "All")
    segment = request.args.get("segment", "All")

    conn = get_db()

    where_sales = ["1=1"]
    params_sales = []
    if region != "All":
        where_sales.append("region = ?")
        params_sales.append(region)
    if segment != "All":
        where_sales.append("segment = ?")
        params_sales.append(segment)
    sales_clause = " AND ".join(where_sales)

    kpi_sales = conn.execute(f"""
        SELECT
            COUNT(*) AS total_deals,
            COALESCE(SUM(CASE WHEN stage = 'Closed Won' THEN deal_value_inr ELSE 0 END), 0) AS won_revenue,
            ROUND(COALESCE(SUM(CASE WHEN stage = 'Closed Won' THEN 1.0 ELSE 0.0 END) * 100.0 / NULLIF(COUNT(*), 0), 0), 1) AS conversion_rate
        FROM sales_deals
        WHERE {sales_clause}
    """, params_sales).fetchone()

    where_cust = ["1=1"]
    params_cust = []
    if region != "All":
        where_cust.append("c.region = ?")
        params_cust.append(region)
    if segment != "All":
        where_cust.append("c.segment = ?")
        params_cust.append(segment)
    cust_clause = " AND ".join(where_cust)

    kpi_ops = conn.execute(f"""
        SELECT
            COUNT(DISTINCT c.customer_id) AS total_customers,
            ROUND(COALESCE(AVG(c.is_churned) * 100.0, 0), 1) AS churn_rate,
            COUNT(t.ticket_id) AS total_tickets,
            ROUND(COALESCE(AVG(t.resolution_hours), 0), 2) AS avg_resolution_hrs,
            ROUND(COALESCE(AVG(t.sla_breached) * 100.0, 0), 1) AS sla_breach_pct
        FROM customers c
        LEFT JOIN support_tickets t ON c.customer_id = t.customer_id
        WHERE {cust_clause}
    """, params_cust).fetchone()

    monthly_trend = conn.execute(f"""
        SELECT deal_month,
               ROUND(SUM(CASE WHEN stage = 'Closed Won' THEN deal_value_inr ELSE 0 END) / 100000.0, 2) AS won_lakhs,
               COUNT(*) AS deals
        FROM sales_deals
        WHERE {sales_clause}
        GROUP BY deal_month
        ORDER BY deal_month ASC
    """, params_sales).fetchall()

    regional_perf = conn.execute(f"""
        SELECT region,
               COUNT(*) AS deals,
               ROUND(SUM(CASE WHEN stage = 'Closed Won' THEN 1.0 ELSE 0.0 END) * 100.0 / NULLIF(COUNT(*), 0), 1) AS win_rate,
               ROUND(SUM(CASE WHEN stage = 'Closed Won' THEN deal_value_inr ELSE 0 END) / 100000.0, 2) AS won_lakhs
        FROM sales_deals
        WHERE {sales_clause}
        GROUP BY region
        ORDER BY won_lakhs DESC
    """, params_sales).fetchall()

    churn_by_plan = conn.execute(f"""
        SELECT c.plan_tier,
               COUNT(*) AS customers,
               SUM(c.is_churned) AS churned,
               ROUND(AVG(c.is_churned) * 100.0, 1) AS churn_pct,
               ROUND(COALESCE(AVG(t.resolution_hours), 0), 2) AS avg_res_hrs
        FROM customers c
        LEFT JOIN support_tickets t ON c.customer_id = t.customer_id
        WHERE {cust_clause}
        GROUP BY c.plan_tier
        ORDER BY churn_pct DESC
    """, params_cust).fetchall()

    top_accounts = conn.execute(f"""
        SELECT * FROM vw_customer_health c
        WHERE {cust_clause}
        ORDER BY total_won_revenue DESC
        LIMIT 12
    """, params_cust).fetchall()

    customers_list = conn.execute("SELECT customer_id, company_name, region, segment, plan_tier FROM customers ORDER BY customer_id LIMIT 100").fetchall()
    conn.close()

    return render_template(
        "dashboard.html",
        region=region,
        segment=segment,
        kpi_sales=kpi_sales,
        kpi_ops=kpi_ops,
        monthly_trend=[dict(r) for r in monthly_trend],
        regional_perf=[dict(r) for r in regional_perf],
        churn_by_plan=[dict(r) for r in churn_by_plan],
        top_accounts=top_accounts,
        customers_list=customers_list
    )


@app.route("/add-deal", methods=["POST"])
def add_deal():
    customer_id = request.form.get("customer_id", "").strip()
    stage = request.form.get("stage", "Closed Won").strip()
    deal_value = float(request.form.get("deal_value_inr", 0) or 0)
    deal_date = request.form.get("deal_date") or datetime.now().strftime("%Y-%m-%d")

    conn = get_db()
    cust = conn.execute("SELECT * FROM customers WHERE customer_id = ?", (customer_id,)).fetchone()
    if cust and deal_value > 0:
        count = conn.execute("SELECT COUNT(*) FROM sales_deals").fetchone()[0]
        deal_id = f"DEAL-{6001 + count}"
        deal_month = deal_date[:7]
        conn.execute("""
            INSERT INTO sales_deals (deal_id, customer_id, region, segment, plan_tier, deal_date, stage, deal_value_inr, deal_month)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (deal_id, customer_id, cust["region"], cust["segment"], cust["plan_tier"], deal_date, stage, deal_value, deal_month))
        conn.commit()
        flash(f"New deal {deal_id} saved to SQLite database and KPIs updated!", "success")
    else:
        flash("Invalid customer or deal amount.", "danger")
    conn.close()
    return redirect(url_for("dashboard"))


@app.route("/run-etl", methods=["POST"])
def trigger_etl():
    run_etl()
    flash("ETL Pipeline executed: Raw multi-sheet Excel cleaned & synced to SQLite DB!", "info")
    return redirect(url_for("dashboard"))


@app.route("/export-csv")
def export_csv():
    conn = get_db()
    rows = conn.execute("SELECT * FROM vw_customer_health ORDER BY total_won_revenue DESC").fetchall()
    conn.close()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Customer_ID", "Company", "Region", "Segment", "Plan", "MRR_INR", "Churned", "Won_Revenue_INR", "Tickets", "Avg_Resolution_Hrs", "SLA_Breaches"])
    for r in rows:
        writer.writerow([
            r["customer_id"], r["company_name"], r["region"], r["segment"], r["plan_tier"],
            r["monthly_mrr_inr"], r["is_churned"], r["total_won_revenue"], r["total_tickets"],
            r["avg_resolution_hrs"], r["breached_tickets"]
        ])
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=customer_operations_health.csv"}
    )


@app.route("/api/kpis")
def api_kpis():
    conn = get_db()
    row = conn.execute("""
        SELECT
            (SELECT COUNT(*) FROM customers) AS customers,
            (SELECT COUNT(*) FROM sales_deals) AS deals,
            (SELECT SUM(deal_value_inr) FROM sales_deals WHERE stage = 'Closed Won') AS closed_won_inr,
            (SELECT COUNT(*) FROM support_tickets) AS tickets,
            (SELECT ROUND(AVG(resolution_hours), 2) FROM support_tickets) AS avg_resolution_hrs
    """).fetchone()
    conn.close()
    return jsonify(dict(row))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 5000)), debug=True)
