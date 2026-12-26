-- 04_cohort_retention.sql
-- Merchant monthly cohort retention (M0 through M6) based on first successful transaction month.

WITH merchant_months AS (
    SELECT DISTINCT
        merchant_id,
        strftime('%Y-%m', created_at) AS active_month
    FROM transactions
    WHERE status = 'SUCCESS'
),
cohorts AS (
    SELECT
        merchant_id,
        MIN(active_month) AS cohort_month
    FROM merchant_months
    GROUP BY merchant_id
),
activity AS (
    SELECT
        c.cohort_month,
        mm.merchant_id,
        (CAST(substr(mm.active_month, 1, 4) AS INTEGER) - CAST(substr(c.cohort_month, 1, 4) AS INTEGER)) * 12
        + (CAST(substr(mm.active_month, 6, 2) AS INTEGER) - CAST(substr(c.cohort_month, 6, 2) AS INTEGER))
        AS months_since_first
    FROM cohorts c
    JOIN merchant_months mm
        ON c.merchant_id = mm.merchant_id
),
cohort_sizes AS (
    SELECT
        cohort_month,
        COUNT(DISTINCT merchant_id) AS cohort_size
    FROM cohorts
    GROUP BY cohort_month
)
SELECT
    a.cohort_month,
    cs.cohort_size,
    a.months_since_first,
    COUNT(DISTINCT a.merchant_id) AS active_merchants,
    ROUND(100.0 * COUNT(DISTINCT a.merchant_id) / cs.cohort_size, 2) AS retention_rate_pct
FROM activity a
JOIN cohort_sizes cs
    ON a.cohort_month = cs.cohort_month
WHERE a.months_since_first BETWEEN 0 AND 6
  AND (
      (2026 - CAST(substr(a.cohort_month, 1, 4) AS INTEGER)) * 12
      + (11 - CAST(substr(a.cohort_month, 6, 2) AS INTEGER))
  ) >= a.months_since_first
GROUP BY a.cohort_month, cs.cohort_size, a.months_since_first
ORDER BY a.cohort_month, a.months_since_first;
