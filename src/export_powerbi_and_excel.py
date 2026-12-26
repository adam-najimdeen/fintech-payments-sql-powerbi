"""Export Power BI star-schema CSVs and build formatted Executive Excel KPI workbook."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "payflow.db"
PBI_DIR = ROOT / "data" / "powerbi_star_schema"
TABLES_DIR = ROOT / "reports" / "tables"
EXCEL_PATH = ROOT / "reports" / "PayFlow_Executive_KPI_Report.xlsx"


def export_star_schema(conn: sqlite3.Connection) -> None:
    PBI_DIR.mkdir(parents=True, exist_ok=True)

    dim_merchants = pd.read_sql_query("SELECT * FROM merchants ORDER BY merchant_id", conn)
    dim_customers = pd.read_sql_query("SELECT * FROM customers ORDER BY customer_id", conn)
    fact_transactions = pd.read_sql_query(
        """
        SELECT
            transaction_id,
            date(created_at) AS date_key,
            created_at,
            merchant_id,
            customer_id,
            payment_channel,
            amount_usd,
            fee_usd,
            status,
            failure_reason,
            processing_ms
        FROM transactions
        ORDER BY created_at
        """,
        conn,
    )
    fact_disputes = pd.read_sql_query("SELECT * FROM disputes ORDER BY opened_date", conn)

    dates = pd.date_range("2025-01-01", "2026-11-30", freq="D")
    dim_date = pd.DataFrame(
        {
            "date_key": dates.strftime("%Y-%m-%d"),
            "year": dates.year,
            "quarter": "Q" + dates.quarter.astype(str),
            "month_num": dates.month,
            "month_name": dates.strftime("%b"),
            "year_month": dates.strftime("%Y-%m"),
            "day_of_week": dates.strftime("%a"),
            "is_weekend": (dates.dayofweek >= 5).astype(int),
        }
    )

    dim_date.to_csv(PBI_DIR / "dim_date.csv", index=False)
    dim_merchants.to_csv(PBI_DIR / "dim_merchants.csv", index=False)
    dim_customers.to_csv(PBI_DIR / "dim_customers.csv", index=False)
    fact_transactions.to_csv(PBI_DIR / "fact_transactions.csv", index=False)
    fact_disputes.to_csv(PBI_DIR / "fact_disputes.csv", index=False)

    print(
        f"Exported 5 star-schema CSVs to {PBI_DIR} | "
        f"dim_date={len(dim_date):,}, dim_merchants={len(dim_merchants):,}, "
        f"dim_customers={len(dim_customers):,}, fact_txns={len(fact_transactions):,}, "
        f"fact_disputes={len(fact_disputes):,}"
    )


def build_excel_report() -> None:
    kpi = pd.read_csv(TABLES_DIR / "02_executive_kpis.csv")
    ch = pd.read_csv(TABLES_DIR / "03_channel_reliability.csv")
    cohort = pd.read_csv(TABLES_DIR / "04_cohort_retention.csv")
    rfm = pd.read_csv(TABLES_DIR / "05_rfm_segmentation.csv")
    disp = pd.read_csv(TABLES_DIR / "07_disputes_and_risk.csv")

    cohort_piv = (
        cohort.pivot(index="cohort_month", columns="months_since_first", values="retention_rate_pct")
        .rename(columns=lambda c: f"M{int(c)}")
        .reset_index()
    )

    with pd.ExcelWriter(EXCEL_PATH, engine="xlsxwriter") as writer:
        wb = writer.book

        title_fmt = wb.add_format({"bold": True, "font_size": 16, "font_color": "#0B2545"})
        sub_fmt = wb.add_format({"italic": True, "font_size": 10, "font_color": "#475569"})
        kpi_label_fmt = wb.add_format({"bold": True, "font_size": 9, "font_color": "#FFFFFF", "bg_color": "#0B2545", "align": "center", "valign": "vcenter", "border": 1})
        kpi_val_curr = wb.add_format({"bold": True, "font_size": 13, "font_color": "#0B2545", "bg_color": "#F1F5F9", "num_format": "$#,##0", "align": "center", "border": 1})
        kpi_val_int = wb.add_format({"bold": True, "font_size": 13, "font_color": "#0B2545", "bg_color": "#F1F5F9", "num_format": "#,##0", "align": "center", "border": 1})
        kpi_val_pct = wb.add_format({"bold": True, "font_size": 13, "font_color": "#0D9488", "bg_color": "#F1F5F9", "num_format": "0.00%", "align": "center", "border": 1})
        hdr_fmt = wb.add_format({"bold": True, "font_color": "#FFFFFF", "bg_color": "#0B2545", "border": 1, "align": "center", "valign": "vcenter"})
        note_fmt = wb.add_format({"font_size": 9.5, "font_color": "#1E293B", "text_wrap": True})

        curr_fmt = wb.add_format({"num_format": "$#,##0.00"})
        int_fmt = wb.add_format({"num_format": "#,##0"})
        pct_num_fmt = wb.add_format({"num_format": "0.00"})

        # Sheet 1: Executive_Summary (live Excel formulas pulling from Monthly_KPIs & Disputes_Risk)
        ws = wb.add_worksheet("Executive_Summary")
        ws.hide_gridlines(2)
        ws.set_column("A:A", 3)
        ws.set_column("B:F", 22)
        ws.write("B2", "PayFlow Africa — Executive KPI Report", title_fmt)
        ws.write("B3", "Payments Reliability, Merchant Revenue & Dispute Risk (Jan 2025 – Nov 2026) | Prepared by Adam Najimdeen", sub_fmt)

        last_kpi_row = len(kpi) + 1
        last_disp_row = len(disp) + 1

        cards = [
            ("B", "TOTAL TRANSACTIONS", f"=SUM(Monthly_KPIs!B2:B{last_kpi_row})", kpi_val_int),
            ("C", "OVERALL SUCCESS RATE", f"=SUM(Monthly_KPIs!C2:C{last_kpi_row})/SUM(Monthly_KPIs!B2:B{last_kpi_row})", kpi_val_pct),
            ("D", "TOTAL GMV (USD)", f"=SUM(Monthly_KPIs!F2:F{last_kpi_row})", kpi_val_curr),
            ("E", "NET FEE REVENUE (USD)", f"=SUM(Monthly_KPIs!G2:G{last_kpi_row})", kpi_val_curr),
            ("F", "CHARGEBACK LOSS (USD)", f"=SUM(Disputes_Risk!J2:J{last_disp_row})", kpi_val_curr),
        ]
        ws.set_row(4, 24)
        ws.set_row(5, 30)
        for col, label, formula, vfmt in cards:
            ws.write(f"{col}5", label, kpi_label_fmt)
            ws.write_formula(f"{col}6", formula, vfmt)

        ws.write("B8", "Workbook Contents", wb.add_format({"bold": True, "font_size": 11, "font_color": "#0B2545"}))
        guide = [
            "• Monthly_KPIs — 23-month transaction volume, success rate, GMV, fee revenue, take rate (bps), and MoM growth.",
            "• Channel_Reliability — Card, Bank Transfer, USSD, and Mobile Wallet reliability, GMV share, latency, and top failure drivers.",
            "• Cohort_Retention — Merchant monthly retention pivot (M0–M6) with conditional heatmap shading.",
            "• RFM_Segments — Merchant value segmentation (Champions, Loyal Growth, At-Risk High Value, Needs Activation, Dormant).",
            "• Disputes_Risk — Chargeback exposure, win rate, and loss rate (bps of GMV) across all 8 business categories.",
        ]
        for i, line in enumerate(guide, start=9):
            ws.merge_range(f"B{i}:F{i}", line, note_fmt)
            ws.set_row(i - 1, 19)

        # Helper to write styled dataframe tabs
        def write_df_sheet(df: pd.DataFrame, name: str, money_cols: set[str] = set(), int_cols: set[str] = set()) -> object:
            df.to_excel(writer, sheet_name=name, index=False, startrow=0)
            s = writer.sheets[name]
            s.freeze_panes(1, 0)
            s.set_row(0, 24)
            for col_idx, col_name in enumerate(df.columns):
                s.write(0, col_idx, col_name, hdr_fmt)
                max_len = max(len(str(col_name)), int(df[col_name].astype(str).str.len().max()) if len(df) else 8)
                width = min(max(max_len + 3, 12), 28)
                if col_name in money_cols:
                    s.set_column(col_idx, col_idx, width, curr_fmt)
                elif col_name in int_cols:
                    s.set_column(col_idx, col_idx, width, int_fmt)
                elif col_name.endswith("_pct") or col_name.endswith("_bps"):
                    s.set_column(col_idx, col_idx, width, pct_num_fmt)
                else:
                    s.set_column(col_idx, col_idx, width)
            return s

        write_df_sheet(
            kpi,
            "Monthly_KPIs",
            money_cols={"gmv_usd", "net_fee_revenue_usd", "avg_ticket_usd"},
            int_cols={"total_txns", "successful_txns", "failed_or_reversed_txns", "active_merchants"},
        )
        write_df_sheet(
            ch,
            "Channel_Reliability",
            money_cols={"successful_gmv_usd", "net_fee_revenue_usd", "avg_ticket_usd"},
            int_cols={"total_txns", "successful_txns", "avg_processing_ms", "top_failure_count"},
        )
        s_coh = write_df_sheet(cohort_piv, "Cohort_Retention")
        s_coh.conditional_format(
            1, 1, len(cohort_piv), len(cohort_piv.columns) - 1,
            {"type": "3_color_scale", "min_color": "#FEE2E2", "mid_color": "#FEF3C7", "max_color": "#A7F3D0"},
        )
        write_df_sheet(
            rfm,
            "RFM_Segments",
            money_cols={"total_gmv_usd", "net_fee_revenue_usd"},
            int_cols={"merchant_count"},
        )
        s_disp = write_df_sheet(
            disp,
            "Disputes_Risk",
            money_cols={"successful_gmv_usd", "chargeback_loss_usd"},
            int_cols={"successful_txns", "total_disputes", "lost_disputes", "won_disputes", "open_disputes"},
        )
        loss_col_idx = disp.columns.get_loc("loss_rate_bps")
        s_disp.conditional_format(
            1, loss_col_idx, len(disp), loss_col_idx,
            {"type": "2_color_scale", "min_color": "#D1FAE5", "max_color": "#FCA5A5"},
        )

    print(f"Saved Excel workbook -> {EXCEL_PATH}")


def main() -> None:
    with sqlite3.connect(DB_PATH) as conn:
        export_star_schema(conn)
    build_excel_report()


if __name__ == "__main__":
    main()
