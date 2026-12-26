# PayFlow Africa — FinTech Payments, Merchant Revenue & Dispute Risk Analytics

**End-to-end SQL + Python + Excel + Power BI analytics case study** examining **56,001 transactions**, **600 merchants**, **12,000 customers**, and **690 disputes** ($3.29M GMV, Jan 2025 – Nov 2026) across a normalized relational payment-gateway database.

> *Note: This portfolio project uses a fully deterministic, synthetically generated dataset (`seed=42`) modeled on realistic African payment gateway dynamics (Card, Bank Transfer, USSD, Mobile Wallet). No real customer or merchant data is included.*

---

## Executive Snapshot

| Metric | Value | Notes |
|--------|------:|-------|
| **Total Transactions** | **56,001** | 23 months (Jan 2025 – Nov 2026) |
| **Overall Success Rate** | **91.47%** | 51,223 successful · 4,778 failed/reversed |
| **Successful GMV** | **$3,292,025.76** | Grew steadily except Aug 2026 Card incident |
| **Net Fee Revenue** | **$44,555.44** | Tiered pricing: 115–190 bps |
| **Champions Share of GMV** | **85.40%** | 208 merchants (34.67%) drive $2.81M GMV |
| **Total Chargeback Loss** | **$25,871.25** | 78.0% concentrated in 2 high-risk categories |

---

## Key Analytical Findings & Statistical Verification

### 1. Monthly Growth & Outage Drag
![Monthly Successful GMV and Net Fee Revenue](reports/figures/01_monthly_gmv_and_revenue.png)

Monthly GMV grew consistently across 2025–2026, dipping sharply in **August 2026** due to a 12-day Card gateway timeout incident before recovering strongly into Q4 2026.

### 2. Channel Reliability Gap (`USSD` fails 3.81× more often than `Bank Transfer`)
![Payment Channel Reliability Diagnostics](reports/figures/02_channel_reliability_diagnostics.png)

| Channel | Transactions | Success Rate | GMV Share | Top Failure Reason |
|---------|-------------:|-------------:|----------:|--------------------|
| **Bank Transfer** | 15,766 | **94.88%** | 29.07% | `BANK_SWITCH_DELAY` |
| **Mobile Wallet** | 7,721 | **93.01%** | 14.08% | `INSUFFICIENT_FUNDS` |
| **Card** | 24,659 | **92.30%** | 44.71% | `INSUFFICIENT_FUNDS` |
| **USSD** | 7,855 | **80.50%** | 12.13% | `SESSION_TIMEOUT` |

- **Statistical Test (Chi-Square of Independence):** `χ² = 1,492.20`, `dof = 3`, `p < 1e-300`
- **Effect Size:** USSD failure rate (**19.50%**) vs Bank Transfer (**5.12%**) → **3.81× relative risk**

### 3. Merchant Cohort Retention & RFM Value Concentration
![Merchant Monthly Cohort Retention Heatmap](reports/figures/03_merchant_cohort_retention.png)

| RFM Segment | Merchants | % Merchants | Avg Recency (d) | Total GMV | % GMV | Net Fee Revenue |
|-------------|----------:|------------:|----------------:|----------:|------:|----------------:|
| **Champions** | 208 | 34.67% | 23.8 | $2,811,265.38 | **85.40%** | $36,322.13 |
| **At-Risk High Value** | 96 | 16.00% | 383.9 | $316,390.49 | **9.61%** | $5,236.27 |
| **Dormant** | 204 | 34.00% | 356.3 | $99,090.42 | 3.01% | $1,805.27 |
| **Loyal Growth** | 61 | 10.17% | 81.2 | $57,389.76 | 1.74% | $1,044.17 |
| **Needs Activation** | 31 | 5.17% | 88.9 | $7,889.71 | 0.24% | $147.60 |

Retention softens sharply between **M2 and M4** among smaller cohorts—making early onboarding reliability and win-back outreach to **96 `At-Risk High Value` merchants ($316K historical GMV)** high-ROI levers.

### 4. Automated Anomaly Detection: August 10–21, 2026 Card Gateway Incident
![Daily Card Failure Rate Anomaly Detection](reports/figures/04_daily_failure_anomaly_detection.png)

Using a SQL rolling 7-day baseline window (`ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING`) requiring `card_txns >= 20`, `failure_rate >= 20%`, and `delta >= +8 pp`, the detector isolated the **August 10–21, 2026 Card outage** with zero false positives during Apr–Nov 2026:

- **Failure Rate:** **29.89%** during outage vs **7.21%** normal (**+22.68 pp**; `χ² = 373.35`, `p = 3.49e-83`)
- **Median Latency:** **7,037 ms** vs **1,647 ms** normal (Mann-Whitney `U = 12,834,876`, `p < 1e-300`)
- **Estimated Business Impact:** **120.6 excess failed txns** · **$7,811.90 lost GMV** · **$105.72 lost fee revenue**
- **Engineering Note (Baseline Poisoning):** After day 5, outage days entered the trailing 7-day average, pulling the baseline up from **7.64%** to **29.93%**. In production, pair rolling alerts with a **28-day median/MAD baseline** or freeze baseline updates during active incidents.

### 5. Dispute & Chargeback Risk Exposure
![Chargeback Loss Exposure by Category](reports/figures/05_category_chargeback_risk.png)

- **High-Risk Categories (`Digital Goods` + `Travel & Ticketing`):** **3.13%** dispute rate vs **0.83%** for all other categories (**3.79× relative risk**, `χ² = 356.71`, `p = 1.46e-79`).
- **Chargeback Concentration:** `Travel & Ticketing` (**$15,584.29**, 194.91 bps, 28.22% win rate) and `Digital Goods` (**$4,605.08**, 197.09 bps, 26.80% win rate) account for **$20,189.37 (78.0%)** of all chargeback losses despite lower dispute win rates than `Retail` (62.24%) or `Logistics` (60.00%).

---

## Prioritized Business Recommendations

1. **Smart Checkout Routing:** Nudge USSD transactions >$50 (and 6–9 PM evening traffic) toward **Bank Transfer** (94.88% success) or **Mobile Wallet** (93.01% success) to cut `SESSION_TIMEOUT` drop-offs.
2. **Gateway Failover & Alerting:** Add automatic backup acquirer failover and lag-safe (28-day median) Card timeout alerts to prevent multi-day incidents like August 10–21, 2026.
3. **High-Risk Underwriting & Evidence Automation:** Enforce stronger 3DS/device verification and automated fulfillment receipts for **`Travel & Ticketing`** and **`Digital Goods`** to lift dispute win rates from ~27% toward the ~60% portfolio norm.
4. **Targeted Merchant Retention:** Launch automated win-back sequences for the **96 `At-Risk High Value` merchants** and early-friction outreach for Micro/SMB cohorts between **M1 and M3**.

---

## Repository Structure

```text
fintech-payments-sql-powerbi/
├── sql/
│   ├── 01_schema.sql                       # Normalized 4-table schema + FK/CHECK constraints + indexes
│   ├── 02_executive_kpis.sql               # Monthly KPIs + MoM GMV growth via LAG()
│   ├── 03_channel_reliability.sql          # Channel success, GMV share, latency & top failure reasons
│   ├── 04_cohort_retention.sql             # Monthly merchant cohort retention (M0–M6)
│   ├── 05_rfm_segmentation.sql             # NTILE(4) RFM merchant segmentation
│   ├── 06_anomaly_detection.sql            # Rolling 7-day baseline outage detector
│   └── 07_disputes_and_risk.sql            # Category chargeback loss (bps) & win rate
├── src/
│   ├── generate_data.py                    # Deterministic synthetic FinTech data generator (seed=42)
│   ├── run_sql_analysis.py                 # Executes SQL suite -> reports/tables/*.csv
│   ├── analyze_and_visualize.py            # Hypothesis tests + 5 publication-grade PNG charts
│   └── export_powerbi_and_excel.py         # Exports star-schema CSVs + formatted Excel KPI workbook
├── powerbi/
│   ├── DAX_MEASURES.md                     # 17+ production DAX measures organized in display folders
│   └── POWERBI_BUILD_GUIDE.md              # 20-minute guide to build the 3-page dashboard
├── reports/
│   ├── PayFlow_Executive_KPI_Report.xlsx   # 6-sheet Excel report with live formulas & conditional formatting
│   ├── statistical_tests.json              # Exact hypothesis test outputs & effect sizes
│   ├── tables/                             # Exported CSV results of all 6 SQL queries
│   └── figures/                            # 5 PNG charts embedded above
├── docs/
│   └── INTERVIEW_WALKTHROUGH.md            # Elevator pitch + 6 sample interview Q&As
├── tests/
│   └── test_pipeline.py                    # Automated pytest integrity & statistical verification
└── requirements.txt
```

---

## Reproduce Everything in 4 Commands

```bash
pip install -r requirements.txt
python -m src.generate_data
python -m src.run_sql_analysis
python -m src.analyze_and_visualize
python -m src.export_powerbi_and_excel
pytest -v
```

*Built by **Adam Najimdeen** — [Portfolio](https://najimdeen-adam-portfolio.netlify.app) · [GitHub](https://github.com/adam-najimdeen) · [LinkedIn](https://www.linkedin.com/in/adam-najimdeen-63b155458)*
