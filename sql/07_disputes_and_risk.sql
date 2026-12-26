-- 07_disputes_and_risk.sql
-- Dispute and chargeback loss exposure by merchant business category.

WITH tx_by_cat AS (
    SELECT
        m.business_category,
        COUNT(*) AS successful_txns,
        ROUND(SUM(t.amount_usd), 2) AS successful_gmv_usd
    FROM transactions t
    JOIN merchants m ON t.merchant_id = m.merchant_id
    WHERE t.status = 'SUCCESS'
    GROUP BY m.business_category
),
disp_by_cat AS (
    SELECT
        m.business_category,
        COUNT(d.dispute_id) AS total_disputes,
        SUM(CASE WHEN d.dispute_status = 'LOST' THEN 1 ELSE 0 END) AS lost_disputes,
        SUM(CASE WHEN d.dispute_status = 'WON' THEN 1 ELSE 0 END) AS won_disputes,
        SUM(CASE WHEN d.dispute_status = 'OPEN' THEN 1 ELSE 0 END) AS open_disputes,
        ROUND(SUM(CASE WHEN d.dispute_status = 'LOST' THEN d.chargeback_amount_usd ELSE 0 END), 2) AS chargeback_loss_usd
    FROM disputes d
    JOIN merchants m ON d.merchant_id = m.merchant_id
    GROUP BY m.business_category
),
tot_loss AS (
    SELECT COALESCE(SUM(chargeback_loss_usd), 0) AS all_loss_usd
    FROM disp_by_cat
)
SELECT
    tc.business_category,
    tc.successful_txns,
    tc.successful_gmv_usd,
    COALESCE(dc.total_disputes, 0) AS total_disputes,
    ROUND(100.0 * COALESCE(dc.total_disputes, 0) / tc.successful_txns, 2) AS dispute_rate_pct,
    COALESCE(dc.lost_disputes, 0) AS lost_disputes,
    COALESCE(dc.won_disputes, 0) AS won_disputes,
    COALESCE(dc.open_disputes, 0) AS open_disputes,
    ROUND(
        100.0 * COALESCE(dc.won_disputes, 0)
        / NULLIF(COALESCE(dc.won_disputes, 0) + COALESCE(dc.lost_disputes, 0), 0),
        2
    ) AS win_rate_pct,
    COALESCE(dc.chargeback_loss_usd, 0.0) AS chargeback_loss_usd,
    ROUND(10000.0 * COALESCE(dc.chargeback_loss_usd, 0.0) / tc.successful_gmv_usd, 2) AS loss_rate_bps,
    ROUND(100.0 * COALESCE(dc.chargeback_loss_usd, 0.0) / NULLIF(tl.all_loss_usd, 0), 2) AS share_of_total_loss_pct
FROM tx_by_cat tc
LEFT JOIN disp_by_cat dc ON tc.business_category = dc.business_category
CROSS JOIN tot_loss tl
ORDER BY loss_rate_bps DESC;
