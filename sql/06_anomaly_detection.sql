-- 06_anomaly_detection.sql
-- Daily Card failure rate vs 7-day rolling prior baseline to detect gateway outages.

WITH daily_card AS (
    SELECT
        date(created_at) AS txn_date,
        COUNT(*) AS card_txns,
        SUM(CASE WHEN status IN ('FAILED', 'REVERSED') THEN 1 ELSE 0 END) AS failed_txns,
        ROUND(100.0 * SUM(CASE WHEN status IN ('FAILED', 'REVERSED') THEN 1 ELSE 0 END) / COUNT(*), 2) AS failure_rate_pct,
        ROUND(SUM(CASE WHEN status IN ('FAILED', 'REVERSED') THEN amount_usd ELSE 0 END), 2) AS failed_gmv_usd,
        ROUND(AVG(processing_ms), 0) AS avg_processing_ms
    FROM transactions
    WHERE payment_channel = 'Card'
    GROUP BY date(created_at)
),
with_baseline AS (
    SELECT
        txn_date,
        card_txns,
        failed_txns,
        failure_rate_pct,
        ROUND(
            AVG(failure_rate_pct) OVER (
                ORDER BY txn_date
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            ),
            2
        ) AS baseline_7d_failure_pct,
        failed_gmv_usd,
        avg_processing_ms
    FROM daily_card
)
SELECT
    txn_date,
    card_txns,
    failed_txns,
    failure_rate_pct,
    baseline_7d_failure_pct,
    ROUND(failure_rate_pct - baseline_7d_failure_pct, 2) AS delta_vs_baseline_pp,
    failed_gmv_usd,
    avg_processing_ms,
    CASE
        WHEN baseline_7d_failure_pct IS NOT NULL
         AND card_txns >= 20
         AND failure_rate_pct >= 20.0
         AND (failure_rate_pct - baseline_7d_failure_pct) >= 8.0
        THEN 1
        ELSE 0
    END AS is_anomaly
FROM with_baseline
ORDER BY txn_date;
