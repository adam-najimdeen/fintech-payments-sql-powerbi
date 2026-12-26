"""Execute all analytical SQL queries against `data/payflow.db` and export CSV tables."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "payflow.db"
SQL_DIR = ROOT / "sql"
TABLES_DIR = ROOT / "reports" / "tables"

QUERY_FILES = [
    "02_executive_kpis.sql",
    "03_channel_reliability.sql",
    "04_cohort_retention.sql",
    "05_rfm_segmentation.sql",
    "06_anomaly_detection.sql",
    "07_disputes_and_risk.sql",
]


def main() -> None:
    if not DB_PATH.exists():
        raise FileNotFoundError(f"{DB_PATH} not found. Run `python -m src.generate_data` first.")

    TABLES_DIR.mkdir(parents=True, exist_ok=True)
    results: dict[str, pd.DataFrame] = {}

    with sqlite3.connect(DB_PATH) as conn:
        for qfile in QUERY_FILES:
            sql_text = (SQL_DIR / qfile).read_text(encoding="utf-8")
            df = pd.read_sql_query(sql_text, conn)
            out_path = TABLES_DIR / qfile.replace(".sql", ".csv")
            df.to_csv(out_path, index=False)
            results[qfile] = df
            print(f"Exported {out_path.name} ({len(df):,} rows)")

    # Print crisp executive summary
    kpi = results["02_executive_kpis.sql"]
    ch = results["03_channel_reliability.sql"]
    anom = results["06_anomaly_detection.sql"]
    disp = results["07_disputes_and_risk.sql"]

    total_txns = int(kpi["total_txns"].sum())
    succ_txns = int(kpi["successful_txns"].sum())
    total_gmv = float(kpi["gmv_usd"].sum())
    total_rev = float(kpi["net_fee_revenue_usd"].sum())
    anom_days = anom.loc[anom["is_anomaly"] == 1, "txn_date"].tolist()

    print("\n=== PAYFLOW AFRICA EXECUTIVE SUMMARY ===")
    print(f"Total Transactions     : {total_txns:,}")
    print(f"Overall Success Rate   : {100.0 * succ_txns / total_txns:.2f}%")
    print(f"Total Successful GMV   : ${total_gmv:,.2f}")
    print(f"Net Fee Revenue        : ${total_rev:,.2f}")
    print(f"Detected Anomaly Days  : {len(anom_days)} ({anom_days[:3]} ... {anom_days[-2:] if len(anom_days) > 3 else ''})")
    print("\nTop Channels by Success Rate:")
    print(ch[["payment_channel", "total_txns", "success_rate_pct", "gmv_share_pct", "top_failure_reason"]].to_string(index=False))
    print("\nDispute Loss Rate (bps) by Category:")
    print(disp[["business_category", "dispute_rate_pct", "win_rate_pct", "chargeback_loss_usd", "loss_rate_bps"]].to_string(index=False))


if __name__ == "__main__":
    main()
