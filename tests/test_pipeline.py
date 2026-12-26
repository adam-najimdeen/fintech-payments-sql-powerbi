# Test suite for PayFlow Africa payments analytics pipeline.

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "payflow.db"
TABLES_DIR = ROOT / "reports" / "tables"
FIG_DIR = ROOT / "reports" / "figures"
PBI_DIR = ROOT / "data" / "powerbi_star_schema"
STATS_PATH = ROOT / "reports" / "statistical_tests.json"
EXCEL_PATH = ROOT / "reports" / "PayFlow_Executive_KPI_Report.xlsx"


def test_sqlite_schema_and_foreign_keys() -> None:
    assert DB_PATH.exists(), "data/payflow.db missing; run python -m src.generate_data"
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("PRAGMA foreign_keys = ON;")
        assert conn.execute("PRAGMA foreign_key_check;").fetchall() == []

        for tbl, min_rows in [
            ("merchants", 500),
            ("customers", 10000),
            ("transactions", 50000),
            ("disputes", 400),
        ]:
            cnt = conn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
            assert cnt >= min_rows, f"{tbl} has too few rows: {cnt}"

        null_amts = conn.execute(
            "SELECT COUNT(*) FROM transactions WHERE amount_usd IS NULL OR amount_usd <= 0"
        ).fetchone()[0]
        assert null_amts == 0


def test_sql_output_tables_and_bounds() -> None:
    expected = [
        "02_executive_kpis.csv",
        "03_channel_reliability.csv",
        "04_cohort_retention.csv",
        "05_rfm_segmentation.csv",
        "06_anomaly_detection.csv",
        "07_disputes_and_risk.csv",
    ]
    for fname in expected:
        fpath = TABLES_DIR / fname
        assert fpath.exists(), f"Missing {fname}"
        df = pd.read_csv(fpath)
        assert len(df) > 0, f"Empty {fname}"

    kpi = pd.read_csv(TABLES_DIR / "02_executive_kpis.csv")
    assert len(kpi) == 23
    assert kpi["success_rate_pct"].between(0, 100).all()

    cohort = pd.read_csv(TABLES_DIR / "04_cohort_retention.csv")
    m0 = cohort.loc[cohort["months_since_first"] == 0, "retention_rate_pct"]
    assert (m0 == 100.0).all(), "M0 retention must equal 100%"

    anom = pd.read_csv(TABLES_DIR / "06_anomaly_detection.csv")
    flagged = anom.loc[anom["is_anomaly"] == 1, "txn_date"]
    aug_hits = flagged.loc[(flagged >= "2026-08-10") & (flagged <= "2026-08-21")]
    assert len(aug_hits) >= 5, f"Expected >=5 flagged days in Aug 2026 outage, got {len(aug_hits)}"


def test_statistical_tests_significant() -> None:
    assert STATS_PATH.exists(), "statistical_tests.json missing"
    data = json.loads(STATS_PATH.read_text(encoding="utf-8"))
    assert data["test_1_channel_vs_outcome"]["p_value"] < 0.001
    assert data["test_2_card_outage_aug_2026"]["chi2_p_value"] < 0.001
    assert data["test_2_card_outage_aug_2026"]["mann_whitney_p_value"] < 0.001
    assert data["test_3_category_dispute_risk"]["p_value"] < 0.001
    assert data["test_2_card_outage_aug_2026"]["estimated_lost_gmv_usd"] > 0


def test_artifacts_and_star_schema_exports() -> None:
    charts = [
        "01_monthly_gmv_and_revenue.png",
        "02_channel_reliability_diagnostics.png",
        "03_merchant_cohort_retention.png",
        "04_daily_failure_anomaly_detection.png",
        "05_category_chargeback_risk.png",
    ]
    for c in charts:
        cp = FIG_DIR / c
        assert cp.exists() and cp.stat().st_size > 15000, f"Chart missing or tiny: {c}"

    assert EXCEL_PATH.exists() and EXCEL_PATH.stat().st_size > 10000

    for sc in [
        "dim_date.csv",
        "dim_merchants.csv",
        "dim_customers.csv",
        "fact_transactions.csv",
        "fact_disputes.csv",
    ]:
        sp = PBI_DIR / sc
        assert sp.exists() and sp.stat().st_size > 1000, f"Star schema CSV missing: {sc}"

    with sqlite3.connect(DB_PATH) as conn:
        db_tx = conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]
    pbi_tx = len(pd.read_csv(PBI_DIR / "fact_transactions.csv"))
    assert db_tx == pbi_tx
