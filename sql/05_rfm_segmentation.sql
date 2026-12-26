-- 05_rfm_segmentation.sql
-- Merchant RFM segmentation on successful transactions relative to 2026-11-30.

WITH ref_date AS (
    SELECT MAX(date(created_at)) AS max_date
    FROM transactions
),
rfm_base AS (
    SELECT
        m.merchant_id,
        m.tier,
        CAST(julianday(rd.max_date) - julianday(MAX(date(t.created_at))) AS INTEGER) AS recency_days,
        COUNT(t.transaction_id) AS frequency,
        ROUND(SUM(t.amount_usd), 2) AS monetary_usd,
        ROUND(SUM(t.fee_usd), 2) AS fee_revenue_usd
    FROM merchants m
    JOIN transactions t
        ON m.merchant_id = t.merchant_id
    CROSS JOIN ref_date rd
    WHERE t.status = 'SUCCESS'
    GROUP BY m.merchant_id, m.tier, rd.max_date
),
rfm_scored AS (
    SELECT
        *,
        -- Lower recency_days is better -> invert NTILE ordering
        5 - NTILE(4) OVER (ORDER BY recency_days ASC) AS r_score,
        NTILE(4) OVER (ORDER BY frequency ASC) AS f_score,
        NTILE(4) OVER (ORDER BY monetary_usd ASC) AS m_score
    FROM rfm_base
),
segmented AS (
    SELECT
        *,
        CASE
            WHEN r_score >= 3 AND f_score >= 3 AND m_score >= 3 THEN 'Champions'
            WHEN r_score >= 3 AND (f_score >= 2 OR m_score >= 2) THEN 'Loyal Growth'
            WHEN r_score <= 2 AND (f_score >= 3 OR m_score >= 3) THEN 'At-Risk High Value'
            WHEN r_score >= 3 THEN 'Needs Activation'
            ELSE 'Dormant'
        END AS segment
    FROM rfm_scored
),
totals AS (
    SELECT
        COUNT(*) AS all_merchants,
        SUM(monetary_usd) AS all_gmv,
        SUM(fee_revenue_usd) AS all_fees
    FROM segmented
)
SELECT
    s.segment,
    COUNT(*) AS merchant_count,
    ROUND(100.0 * COUNT(*) / MAX(tot.all_merchants), 2) AS merchant_share_pct,
    ROUND(AVG(s.recency_days), 1) AS avg_recency_days,
    ROUND(AVG(s.frequency), 1) AS avg_frequency,
    ROUND(SUM(s.monetary_usd), 2) AS total_gmv_usd,
    ROUND(100.0 * SUM(s.monetary_usd) / MAX(tot.all_gmv), 2) AS gmv_share_pct,
    ROUND(SUM(s.fee_revenue_usd), 2) AS net_fee_revenue_usd
FROM segmented s
CROSS JOIN totals tot
GROUP BY s.segment
ORDER BY total_gmv_usd DESC;
