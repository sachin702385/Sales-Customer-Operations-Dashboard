-- ============================================================================
-- Sales & Customer Operations Performance Analytics (SQLite / ANSI SQL)
-- Author: Sachin Kumar
-- ============================================================================

-- 1. Monthly Revenue & Deal Conversion Trend
SELECT
    deal_month,
    COUNT(*) AS total_deals,
    SUM(CASE WHEN stage = 'Closed Won' THEN 1 ELSE 0 END) AS won_deals,
    ROUND(SUM(CASE WHEN stage = 'Closed Won' THEN 1.0 ELSE 0.0 END) * 100.0 / COUNT(*), 2) AS conversion_rate_pct,
    SUM(CASE WHEN stage = 'Closed Won' THEN deal_value_inr ELSE 0 END) AS closed_won_revenue_inr
FROM sales_deals
GROUP BY deal_month
ORDER BY deal_month ASC;

-- 2. Regional Sales & Conversion Breakdown
SELECT
    region,
    COUNT(*) AS total_deals,
    ROUND(SUM(CASE WHEN stage = 'Closed Won' THEN 1.0 ELSE 0.0 END) * 100.0 / COUNT(*), 2) AS win_rate_pct,
    SUM(CASE WHEN stage = 'Closed Won' THEN deal_value_inr ELSE 0 END) AS won_revenue_inr
FROM sales_deals
GROUP BY region
ORDER BY won_revenue_inr DESC;

-- 3. Customer Churn vs. Support Resolution Time Correlation
SELECT
    CASE WHEN c.is_churned = 1 THEN 'Churned' ELSE 'Retained' END AS customer_status,
    COUNT(DISTINCT c.customer_id) AS customer_count,
    ROUND(AVG(t.resolution_hours), 2) AS avg_resolution_hours,
    ROUND(AVG(t.sla_breached) * 100.0, 2) AS sla_breach_rate_pct,
    ROUND(AVG(t.csat_score), 2) AS avg_csat
FROM customers c
LEFT JOIN support_tickets t ON c.customer_id = t.customer_id
GROUP BY c.is_churned;

-- 4. High-Risk Enterprise Accounts (High MRR + SLA Breaches)
SELECT
    customer_id,
    company_name,
    region,
    plan_tier,
    monthly_mrr_inr,
    total_tickets,
    breached_tickets,
    avg_resolution_hrs
FROM vw_customer_health
WHERE is_churned = 0 AND breached_tickets >= 2
ORDER BY monthly_mrr_inr DESC, breached_tickets DESC;
