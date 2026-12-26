-- 03_channel_reliability.sql
-- Payment channel reliability, GMV share, latency, and primary failure reason breakdown.

WITH totals AS (
    SELECT
        COUNT(*) AS all_txns,
        SUM(CASE WHEN status = 'SUCCESS' THEN amount_usd ELSE 0 END) AS all_gmv
    FROM transactions
),
failure_rank AS (
    SELECT
        payment_channel,
        failure_reason,
        COUNT(*) AS reason_count,
        ROW_NUMBER() OVER (
            PARTITION BY payment_channel
            ORDER BY COUNT(*) DESC
        ) AS rn
    FROM transactions
    WHERE status IN ('FAILED', 'REVERSED')
      AND failure_reason IS NOT NULL
    GROUP BY payment_channel, failure_reason
)
SELECT
    t.payment_channel,
    COUNT(*) AS total_txns,
    ROUND(100.0 * COUNT(*) / MAX(tot.all_txns), 2) AS txn_share_pct,
    SUM(CASE WHEN t.status = 'SUCCESS' THEN 1 ELSE 0 END) AS successful_txns,
    ROUND(SUM(CASE WHEN t.status = 'SUCCESS' THEN t.amount_usd ELSE 0 END), 2) AS successful_gmv_usd,
    ROUND(
        100.0 * SUM(CASE WHEN t.status = 'SUCCESS' THEN t.amount_usd ELSE 0 END)
        / NULLIF(MAX(tot.all_gmv), 0),
        2
    ) AS gmv_share_pct,
    ROUND(SUM(CASE WHEN t.status = 'SUCCESS' THEN t.fee_usd ELSE 0 END), 2) AS net_fee_revenue_usd,
    ROUND(100.0 * SUM(CASE WHEN t.status = 'SUCCESS' THEN 1 ELSE 0 END) / COUNT(*), 2) AS success_rate_pct,
    ROUND(100.0 * SUM(CASE WHEN t.status IN ('FAILED', 'REVERSED') THEN 1 ELSE 0 END) / COUNT(*), 2) AS failure_rate_pct,
    ROUND(AVG(CASE WHEN t.status = 'SUCCESS' THEN t.amount_usd END), 2) AS avg_ticket_usd,
    ROUND(AVG(t.processing_ms), 0) AS avg_processing_ms,
    COALESCE(MAX(CASE WHEN fr.rn = 1 THEN fr.failure_reason END), 'NONE') AS top_failure_reason,
    COALESCE(MAX(CASE WHEN fr.rn = 1 THEN fr.reason_count END), 0) AS top_failure_count
FROM transactions t
CROSS JOIN totals tot
LEFT JOIN failure_rank fr
    ON t.payment_channel = fr.payment_channel AND fr.rn = 1
GROUP BY t.payment_channel
ORDER BY successful_gmv_usd DESC;
