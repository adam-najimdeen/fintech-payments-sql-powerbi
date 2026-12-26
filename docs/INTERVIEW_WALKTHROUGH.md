# Interview Walkthrough — PayFlow Africa Payments Analytics

Use this sheet before Data Analyst / Data Science interviews to explain every SQL, statistics, and business decision behind this project concisely and accurately.

---

## 60-Second Elevator Pitch

> "I built an end-to-end payment gateway analytics project modeled on an African FinTech processor—**56,001 transactions**, **$3.29M in successful GMV**, **$44,555 in net fee revenue**, 600 merchants, and 690 disputes stored in a normalized 4-table SQLite database. I wrote 6 production-style SQL scripts using CTEs, `LAG()`, `NTILE(4)` RFM segmentation, and rolling window frames; ran Chi-Square and Mann-Whitney U tests in Python to quantify significance and effect sizes; exported a live-formula Excel KPI report and a 5-table Power BI star schema with DAX measures; and verified the entire pipeline with `pytest`.
>
> Three findings stood out: **USSD fails 3.81× more often than Bank Transfer** (19.50% vs 5.12%), a **12-day Card gateway outage in August 2026** spiked failures from 7.21% to 29.89% and latency from 1.6s to 7.0s (costing ~$7,812 in lost GMV), and **Digital Goods + Travel & Ticketing drive 3.79× higher dispute rates** (~195–197 bps chargeback loss vs ~16–34 bps across essentials)."

---

## Key Verified Numbers Cheat Sheet

- **Portfolio:** 56,001 total transactions · 51,223 successful (**91.47%** success rate) · **$3,292,025.76 GMV** · **$44,555.44 net fee revenue**
- **Channels:**
  - `Bank Transfer`: 94.88% success (29.07% GMV) — top failure: `BANK_SWITCH_DELAY`
  - `Mobile Wallet`: 93.01% success (14.08% GMV) — top failure: `INSUFFICIENT_FUNDS`
  - `Card`: 92.30% success (44.71% GMV) — top failure: `INSUFFICIENT_FUNDS`
  - `USSD`: **80.50%** success (12.13% GMV) — top failure: `SESSION_TIMEOUT`
- **Channel Chi-Square Test:** χ² = **1,492.20** (dof = 3, `p < 1e-300`); USSD vs Bank Transfer relative risk = **3.81×**
- **Aug 10–21, 2026 Card Gateway Outage:**
  - Failure rate: **29.89%** vs **7.21%** normal (**+22.68 pp**; χ² = **373.35**, `p = 3.49e-83`)
  - Median latency: **7,037 ms** vs **1,647 ms** normal (Mann-Whitney U = **12,834,876**, `p < 1e-300`)
  - Estimated excess failed txns: **120.6** · Lost GMV: **$7,811.90** · Lost fee revenue: **$105.72**
- **RFM Concentration (Pareto):**
  - `Champions`: 208 merchants (**34.67%**) generate **$2,811,265.38 GMV (85.40%)** and **$36,322.13 net fee revenue**
  - `At-Risk High Value`: 96 merchants (**16.00%**) representing **$316,390.49 historical GMV (9.61%)** — top win-back priority!
  - `Dormant`: 204 merchants (**34.00%**), 3.01% GMV
- **Chargeback Exposure:**
  - `Digital Goods`: **197.09 bps** loss rate (3.02% dispute rate, 26.80% win rate, **$4,605.08** loss)
  - `Travel & Ticketing`: **194.91 bps** loss rate (3.24% dispute rate, 28.22% win rate, **$15,584.29** loss)
  - High-risk vs other categories Chi-Square: χ² = **356.71** (dof = 1, `p = 1.46e-79`), **3.79×** relative risk

---

## 6 Likely Interview Questions & Strong Sample Answers

### 1. *"Why did you use `ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING` instead of including `CURRENT ROW`?"*
Including `CURRENT ROW` leaks the anomaly into its own baseline and hides spikes. Excluding the current day compares today's failure rate strictly against the prior 7 days.

### 2. *"Wait — why did your anomaly chart only flag 5 dots inside a 12-day outage window?"*
Great catch—that's classic **baseline poisoning**. Once days 1–5 of the outage were inside the prior 7-day window, the rolling baseline rose from **7.64%** (Aug 10) to **29.93%** (Aug 17), masking later outage days. In production monitoring, I'd fix that by using a **median/MAD baseline**, a **28-day lag-safe window**, or freezing baseline updates while an incident alert is open.

### 3. *"Why did you run both Chi-Square and Mann-Whitney U on the outage?"*
They test different failure modes: **Chi-Square** tests whether the binary *failure proportion* changed (29.89% vs 7.21%). **Mann-Whitney U** tests whether *processing latency* shifted upward without assuming normality (latency is heavily right-skewed during timeouts—median jumped 4.3× from 1,647 ms to 7,037 ms).

### 4. *"Your p-values are tiny (`1e-79`). Does that automatically mean the finding matters?"*
No—with 56,000+ rows, even a tiny 0.2 pp difference can produce a small p-value. That's why I report **effect sizes and business impact** alongside p-values: **3.81× relative failure risk**, **+22.68 pp failure lift**, **$7,812 lost GMV**, and **195–197 bps chargeback loss** vs 16–34 bps.

### 5. *"How did you design the Power BI data model?"*
I exported a clean **star schema** rather than one flat table: 3 dimension tables (`dim_date`, `dim_merchants`, `dim_customers`) connected `1:*` single-direction to 2 fact tables (`fact_transactions`, `fact_disputes`). That keeps DAX measures fast, prevents ambiguous filter paths, and lets executives slice by tier, category, channel, or date effortlessly.

### 6. *"What would you build first with engineering if you joined PayFlow tomorrow?"*
1. **Channel smart-routing:** Automatically nudge USSD payers >$50 (and 6–9 PM evening traffic) toward Bank Transfer / Mobile Wallet to recover failed checkout volume.
2. **Real-time gateway failover + fixed baseline alerting:** Trigger circuit breakers when failure rate exceeds a lag-safe 28-day baseline by >8 pp.
3. **Dispute evidence automation for `Travel & Ticketing` & `Digital Goods`:** Require stronger KYC/3DS and automated fulfillment receipts—those two categories alone drive **$20,189.37 (78.0%)** of total chargeback losses.
