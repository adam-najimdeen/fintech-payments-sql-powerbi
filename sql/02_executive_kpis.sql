-- 02_executive_kpis.sql
-- Monthly executive KPIs (Jan 2025 - Nov 2026) with MoM GMV growth using LAG().

WITH monthly AS (
    SELECT
        strftime('%Y-%m', created_at) AS month,
        COUNT(*) AS total_txns,
        SUM(CASE WHEN status = 'SUCCESS' THEN 1 ELSE 0 END) AS successful_txns,
        SUM(CASE WHEN status IN ('FAILED', 'REVERSED') THEN 1 ELSE 0 END) AS failed_or_reversed_txns,
        ROUND(100.0 * SUM(CASE WHEN status = 'SUCCESS' THEN 1 ELSE 0 END) / COUNT(*), 2) AS success_rate_pct,
        ROUND(SUM(CASE WHEN status = 'SUCCESS' THEN amount_usd ELSE 0 END), 2) AS gmv_usd,
        ROUND(SUM(CASE WHEN status = 'SUCCESS' THEN fee_usd ELSE 0 END), 2) AS net_fee_revenue_usd,
        ROUND(AVG(CASE WHEN status = 'SUCCESS' THEN amount_usd END), 2) AS avg_ticket_usd,
        COUNT(DISTINCT CASE WHEN status = 'SUCCESS' THEN merchant_id END) AS active_merchants
    FROM transactions
    GROUP BY strftime('%Y-%m', created_at)
)
SELECT
    month,
    total_txns,
    successful_txns,
    failed_or_reversed_txns,
    success_rate_pct,
    gmv_usd,
    net_fee_revenue_usd,
    ROUND(10000.0 * net_fee_revenue_usd / NULLIF(gmv_usd, 0), 1) AS effective_take_rate_bps,
    avg_ticket_usd,
    active_merchants,
    ROUND(
        100.0 * (gmv_usd - LAG(gmv_usd) OVER (ORDER BY month))
        / NULLIF(LAG(gmv_usd) OVER (ORDER BY month), 0),
        2
    ) AS mom_gmv_growth_pct
FROM monthly
ORDER BY month;
