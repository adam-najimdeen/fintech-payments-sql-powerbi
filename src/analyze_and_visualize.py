"""Run statistical hypothesis tests and render publication-grade FinTech charts."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd
import seaborn as sns
from scipy import stats

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "payflow.db"
TABLES_DIR = ROOT / "reports" / "tables"
FIG_DIR = ROOT / "reports" / "figures"
STATS_PATH = ROOT / "reports" / "statistical_tests.json"

# Consistent FinTech palette
NAVY = "#0B2545"
TEAL = "#0D9488"
BLUE = "#2563EB"
RED = "#DC2626"
AMBER = "#D97706"
SLATE = "#64748B"
LIGHT_BG = "#F8FAFC"

plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "text.parse_math": False,
        "axes.edgecolor": "#CBD5E1",
        "axes.linewidth": 0.8,
        "axes.titlesize": 12.5,
        "axes.titleweight": "bold",
        "axes.labelsize": 10,
        "xtick.labelsize": 8.8,
        "ytick.labelsize": 8.8,
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "savefig.dpi": 180,
    }
)


def run_statistical_tests(conn: sqlite3.Connection) -> dict:
    # 1. Chi-Square Test: Payment Channel vs Transaction Outcome
    tx_ch = pd.read_sql_query(
        """
        SELECT
            payment_channel,
            CASE WHEN status = 'SUCCESS' THEN 'SUCCESS' ELSE 'NOT_SUCCESS' END AS outcome
        FROM transactions
        """,
        conn,
    )
    ct_ch = pd.crosstab(tx_ch["payment_channel"], tx_ch["outcome"])
    chi2_ch, p_ch, dof_ch, _ = stats.chi2_contingency(ct_ch)

    ussd_fail = float(ct_ch.loc["USSD", "NOT_SUCCESS"] / ct_ch.loc["USSD"].sum())
    bank_fail = float(ct_ch.loc["Bank Transfer", "NOT_SUCCESS"] / ct_ch.loc["Bank Transfer"].sum())

    # 2. Outage Window Test: Aug 10-21, 2026 Card vs Normal Card Days
    card = pd.read_sql_query(
        """
        SELECT
            date(created_at) AS txn_date,
            status,
            amount_usd,
            fee_usd,
            processing_ms
        FROM transactions
        WHERE payment_channel = 'Card'
        """,
        conn,
    )
    in_outage = (card["txn_date"] >= "2026-08-10") & (card["txn_date"] <= "2026-08-21")
    outage_df = card.loc[in_outage]
    normal_df = card.loc[~in_outage]

    n1, f1 = len(outage_df), int((outage_df["status"] != "SUCCESS").sum())
    n0, f0 = len(normal_df), int((normal_df["status"] != "SUCCESS").sum())
    p1, p0 = f1 / n1, f0 / n0
    ct_out = np.array([[f1, n1 - f1], [f0, n0 - f0]])
    chi2_out, p_out, _, _ = stats.chi2_contingency(ct_out)

    u_stat, p_mw = stats.mannwhitneyu(
        outage_df["processing_ms"], normal_df["processing_ms"], alternative="greater"
    )
    excess_failed_txns = float(n1 * (p1 - p0))
    avg_card_amt = float(normal_df.loc[normal_df["status"] == "SUCCESS", "amount_usd"].mean())
    avg_card_fee = float(normal_df.loc[normal_df["status"] == "SUCCESS", "fee_usd"].mean())
    est_lost_gmv = round(excess_failed_txns * avg_card_amt, 2)
    est_lost_fee = round(excess_failed_txns * avg_card_fee, 2)

    # 3. High-Risk Categories vs Other Categories on Dispute Rate
    disp_data = pd.read_sql_query(
        """
        SELECT
            m.business_category,
            CASE WHEN d.dispute_id IS NOT NULL THEN 1 ELSE 0 END AS is_disputed
        FROM transactions t
        JOIN merchants m ON t.merchant_id = m.merchant_id
        LEFT JOIN disputes d ON t.transaction_id = d.transaction_id
        WHERE t.status = 'SUCCESS'
        """,
        conn,
    )
    high_risk_cats = {"Digital Goods", "Travel & Ticketing"}
    risk_group = disp_data["business_category"].isin(high_risk_cats).map({True: "High-Risk", False: "Other"})
    ct_disp = pd.crosstab(risk_group, disp_data["is_disputed"])
    chi2_disp, p_disp, dof_disp, _ = stats.chi2_contingency(ct_disp)

    hr_rate = float(ct_disp.loc["High-Risk", 1] / ct_disp.loc["High-Risk"].sum())
    ot_rate = float(ct_disp.loc["Other", 1] / ct_disp.loc["Other"].sum())

    # Aggregate portfolio totals for convenience
    kpi_df = pd.read_sql_query("SELECT * FROM (SELECT COUNT(*) AS total_txns, SUM(CASE WHEN status='SUCCESS' THEN 1 ELSE 0 END) AS succ_txns, SUM(CASE WHEN status='SUCCESS' THEN amount_usd ELSE 0 END) AS gmv_usd, SUM(CASE WHEN status='SUCCESS' THEN fee_usd ELSE 0 END) AS fee_usd FROM transactions)", conn)

    report = {
        "portfolio_totals": {
            "total_transactions": int(kpi_df.loc[0, "total_txns"]),
            "successful_transactions": int(kpi_df.loc[0, "succ_txns"]),
            "overall_success_rate_pct": round(100.0 * kpi_df.loc[0, "succ_txns"] / kpi_df.loc[0, "total_txns"], 2),
            "total_gmv_usd": round(float(kpi_df.loc[0, "gmv_usd"]), 2),
            "total_net_fee_revenue_usd": round(float(kpi_df.loc[0, "fee_usd"]), 2),
        },
        "test_1_channel_vs_outcome": {
            "test": "Chi-Square Test of Independence",
            "chi2_statistic": round(float(chi2_ch), 2),
            "dof": int(dof_ch),
            "p_value": float(p_ch),
            "ussd_failure_rate_pct": round(100.0 * ussd_fail, 2),
            "bank_transfer_failure_rate_pct": round(100.0 * bank_fail, 2),
            "ussd_vs_bank_relative_risk": round(ussd_fail / bank_fail, 2),
        },
        "test_2_card_outage_aug_2026": {
            "window": "2026-08-10 to 2026-08-21",
            "outage_txns": n1,
            "normal_txns": n0,
            "outage_failure_rate_pct": round(100.0 * p1, 2),
            "normal_failure_rate_pct": round(100.0 * p0, 2),
            "failure_rate_lift_pp": round(100.0 * (p1 - p0), 2),
            "chi2_statistic": round(float(chi2_out), 2),
            "chi2_p_value": float(p_out),
            "outage_median_ms": round(float(outage_df["processing_ms"].median()), 0),
            "normal_median_ms": round(float(normal_df["processing_ms"].median()), 0),
            "mann_whitney_u": round(float(u_stat), 1),
            "mann_whitney_p_value": float(p_mw),
            "estimated_excess_failed_txns": round(excess_failed_txns, 1),
            "estimated_lost_gmv_usd": est_lost_gmv,
            "estimated_lost_fee_revenue_usd": est_lost_fee,
        },
        "test_3_category_dispute_risk": {
            "test": "Chi-Square Test of Independence",
            "high_risk_categories": sorted(high_risk_cats),
            "high_risk_dispute_rate_pct": round(100.0 * hr_rate, 2),
            "other_dispute_rate_pct": round(100.0 * ot_rate, 2),
            "relative_risk_ratio": round(hr_rate / ot_rate, 2),
            "chi2_statistic": round(float(chi2_disp), 2),
            "dof": int(dof_disp),
            "p_value": float(p_disp),
        },
    }

    STATS_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def plot_monthly_gmv_revenue(kpi: pd.DataFrame) -> None:
    df = kpi.copy()
    df["dt"] = pd.to_datetime(df["month"] + "-01")
    x = np.arange(len(df))

    fig, ax1 = plt.subplots(figsize=(11, 5.2))
    bar_colors = [RED if m == "2026-08" else NAVY for m in df["month"]]
    ax1.bar(x, df["gmv_usd"] / 1e3, color=bar_colors, alpha=0.88, width=0.68, label="Successful GMV ($K)")
    ax1.set_ylabel("Successful GMV ($ Thousands)", color=NAVY, fontweight="bold")
    ax1.tick_params(axis="y", labelcolor=NAVY)
    ax1.yaxis.set_major_formatter(mtick.StrMethodFormatter("${x:,.0f}K"))
    ax1.grid(axis="y", linestyle="--", alpha=0.35)
    ax1.set_axisbelow(True)

    ax2 = ax1.twinx()
    ax2.plot(x, df["net_fee_revenue_usd"], color=TEAL, linewidth=2.4, marker="o", markersize=4.5, label="Net Fee Revenue ($)")
    ax2.set_ylabel("Net Fee Revenue (USD)", color=TEAL, fontweight="bold")
    ax2.tick_params(axis="y", labelcolor=TEAL)
    ax2.yaxis.set_major_formatter(mtick.StrMethodFormatter("${x:,.0f}"))
    ax2.spines["top"].set_visible(False)
    ax1.spines["top"].set_visible(False)

    # Annotate Aug 2026 outage
    aug_idx = df.index[df["month"] == "2026-08"].tolist()
    if aug_idx:
        ai = aug_idx[0]
        ax1.annotate(
            "Aug 2026 Card\nGateway Incident",
            xy=(ai, df.loc[ai, "gmv_usd"] / 1e3),
            xytext=(ai - 4.0, df["gmv_usd"].max() / 1e3 * 1.01),
            arrowprops={"arrowstyle": "->", "color": RED, "lw": 1.4},
            fontsize=8.5,
            fontweight="bold",
            color=RED,
            bbox={"boxstyle": "round,pad=0.3", "fc": "#FEF2F2", "ec": RED, "lw": 0.8},
        )

    ax1.set_xticks(x[::2])
    ax1.set_xticklabels(df["month"].iloc[::2], rotation=35, ha="right")
    ax1.set_ylim(0, df["gmv_usd"].max() / 1e3 * 1.18)
    ax2.set_ylim(0, df["net_fee_revenue_usd"].max() * 1.24)

    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc="upper left", frameon=True, facecolor="white", edgecolor="#CBD5E1", fontsize=8.8)

    fig.suptitle("PayFlow Africa: Monthly Successful GMV & Net Fee Revenue (Jan 2025 – Nov 2026)", fontsize=13.5, fontweight="bold", color=NAVY, y=0.98)
    plt.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(FIG_DIR / "01_monthly_gmv_and_revenue.png")
    plt.close(fig)


def plot_channel_diagnostics(ch: pd.DataFrame, conn: sqlite3.Connection) -> None:
    ch_sorted = ch.sort_values("success_rate_pct", ascending=True).copy()

    reasons = pd.read_sql_query(
        """
        SELECT failure_reason, COUNT(*) AS cnt
        FROM transactions
        WHERE status IN ('FAILED', 'REVERSED') AND failure_reason IS NOT NULL
        GROUP BY failure_reason
        ORDER BY cnt DESC
        LIMIT 8
        """,
        conn,
    ).sort_values("cnt", ascending=True)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 4.9), gridspec_kw={"width_ratios": [1.05, 1.0]})

    colors = [RED if s < 85 else (AMBER if s < 91 else TEAL) for s in ch_sorted["success_rate_pct"]]
    bars = ax1.barh(ch_sorted["payment_channel"], ch_sorted["success_rate_pct"], color=colors, height=0.55)
    ax1.set_xlim(65, 102)
    ax1.set_xlabel("Success Rate (%)")
    ax1.set_title("Success Rate & GMV Share by Channel", color=NAVY, pad=10)
    ax1.grid(axis="x", linestyle="--", alpha=0.35)
    ax1.set_axisbelow(True)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    for bar, (_, row) in zip(bars, ch_sorted.iterrows()):
        ax1.text(
            bar.get_width() + 0.5,
            bar.get_y() + bar.get_height() / 2,
            f"{row['success_rate_pct']:.1f}%  ({row['gmv_share_pct']:.0f}% GMV)",
            va="center",
            fontsize=8.4,
            fontweight="bold",
            color=NAVY,
        )

    r_colors = [RED if "TIMEOUT" in r else NAVY for r in reasons["failure_reason"]]
    rbars = ax2.barh(reasons["failure_reason"].str.replace("_", " ").str.title(), reasons["cnt"], color=r_colors, alpha=0.88, height=0.62)
    ax2.set_xlabel("Failed / Reversed Transactions")
    ax2.set_title("Top Failure Reasons Across All Channels", color=NAVY, pad=10)
    ax2.set_xlim(0, reasons["cnt"].max() * 1.2)
    ax2.grid(axis="x", linestyle="--", alpha=0.35)
    ax2.set_axisbelow(True)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    for bar in rbars:
        w = bar.get_width()
        ax2.text(w + reasons["cnt"].max() * 0.02, bar.get_y() + bar.get_height() / 2, f"{int(w):,}", va="center", fontsize=8.2, color=NAVY)

    fig.suptitle("Payment Channel Reliability Diagnostics", fontsize=13.5, fontweight="bold", color=NAVY, y=0.98)
    plt.tight_layout(rect=[0, 0, 1, 0.93])
    fig.savefig(FIG_DIR / "02_channel_reliability_diagnostics.png")
    plt.close(fig)


def plot_cohort_heatmap(cohort: pd.DataFrame) -> None:
    pivot = cohort.pivot(index="cohort_month", columns="months_since_first", values="retention_rate_pct")
    # Keep 12 representative mature cohorts for clean readability
    target_rows = [m for m in pivot.index if "2025-05" <= m <= "2026-04"]
    pivot = pivot.loc[target_rows].copy()
    sizes = cohort.drop_duplicates("cohort_month").set_index("cohort_month")["cohort_size"]
    pivot.index = [f"{m} (n={int(sizes.loc[m])})" for m in pivot.index]
    pivot.columns = [f"M{int(c)}" for c in pivot.columns]

    fig, ax = plt.subplots(figsize=(9.8, 5.8))
    sns.heatmap(
        pivot,
        annot=True,
        fmt=".0f",
        cmap="YlGnBu",
        vmin=25,
        vmax=100,
        linewidths=0.6,
        linecolor="white",
        cbar_kws={"label": "Active Merchant Retention (%)"},
        ax=ax,
        annot_kws={"size": 8.5, "weight": "bold"},
    )
    ax.set_title("Merchant Monthly Cohort Retention (%) — M0 through M6", fontsize=13, fontweight="bold", color=NAVY, pad=12)
    ax.set_xlabel("Months Since First Successful Transaction")
    ax.set_ylabel("Merchant Cohort Month (Cohort Size)")
    plt.yticks(rotation=0)
    plt.tight_layout()
    fig.savefig(FIG_DIR / "03_merchant_cohort_retention.png")
    plt.close(fig)


def plot_anomaly_detection(anom: pd.DataFrame, stats_report: dict) -> None:
    df = anom.copy()
    df["dt"] = pd.to_datetime(df["txn_date"])
    # Focus on Apr–Nov 2026 for razor-sharp visual storytelling around the Aug outage
    sub = df.loc[df["dt"] >= "2026-04-01"].copy()
    spikes = sub.loc[sub["is_anomaly"] == 1]

    fig, ax = plt.subplots(figsize=(11.2, 4.9))
    ax.axvspan(pd.Timestamp("2026-08-10"), pd.Timestamp("2026-08-21"), color=RED, alpha=0.12, label="Outage Window (Aug 10–21)")
    ax.plot(sub["dt"], sub["failure_rate_pct"], color=SLATE, alpha=0.55, linewidth=1.1, label="Daily Card Failure Rate (%)")
    ax.plot(sub["dt"], sub["baseline_7d_failure_pct"], color=NAVY, linewidth=2.0, label="7-Day Rolling Baseline (%)")
    ax.scatter(spikes["dt"], spikes["failure_rate_pct"], color=RED, s=42, zorder=5, label=f"Flagged Anomalies (n={len(spikes)} days)")

    t2 = stats_report["test_2_card_outage_aug_2026"]
    callout = (
        f"Aug 10–21 Gateway Timeout Incident\n"
        f"• Failure Rate: {t2['outage_failure_rate_pct']:.1f}% vs {t2['normal_failure_rate_pct']:.1f}% normal (+{t2['failure_rate_lift_pp']:.1f} pp)\n"
        f"• Median Latency: {t2['outage_median_ms']:,.0f} ms vs {t2['normal_median_ms']:,.0f} ms\n"
        f"• Est. Lost GMV: ${t2['estimated_lost_gmv_usd']:,.0f} | Fees: ${t2['estimated_lost_fee_revenue_usd']:,.0f}"
    )
    ax.text(
        0.02,
        0.95,
        callout,
        transform=ax.transAxes,
        va="top",
        ha="left",
        fontsize=8.4,
        color=NAVY,
        bbox={"boxstyle": "round,pad=0.45", "fc": "#FEF2F2", "ec": RED, "lw": 0.9},
    )

    ax.xaxis.set_major_locator(mdates.MonthLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    ax.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
    ax.set_ylabel("Card Failure Rate (%)")
    ax.set_xlabel("")
    ax.set_ylim(0, max(sub["failure_rate_pct"].max() * 1.18, 42))
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(loc="upper right", frameon=True, facecolor="white", edgecolor="#CBD5E1", fontsize=8.3)
    ax.set_title("Daily Card Failure Rate Anomaly Detection (Apr – Nov 2026)", fontsize=13.5, fontweight="bold", color=NAVY, pad=12)
    plt.tight_layout()
    fig.savefig(FIG_DIR / "04_daily_failure_anomaly_detection.png")
    plt.close(fig)


def plot_chargeback_risk(disp: pd.DataFrame) -> None:
    df = disp.sort_values("loss_rate_bps", ascending=True).copy()
    overall_avg = float(10000.0 * df["chargeback_loss_usd"].sum() / df["successful_gmv_usd"].sum())

    colors = [RED if cat in ("Digital Goods", "Travel & Ticketing") else TEAL for cat in df["business_category"]]
    fig, ax = plt.subplots(figsize=(10.2, 4.9))
    bars = ax.barh(df["business_category"], df["loss_rate_bps"], color=colors, height=0.58)
    ax.axvline(overall_avg, color=NAVY, linestyle="--", linewidth=1.5, zorder=1, label=f"Portfolio Avg ({overall_avg:.1f} bps)")

    ax.set_xlim(0, df["loss_rate_bps"].max() * 1.38)
    for bar, (_, row) in zip(bars, df.iterrows()):
        ax.text(
            bar.get_width() + df["loss_rate_bps"].max() * 0.018,
            bar.get_y() + bar.get_height() / 2,
            f"{row['loss_rate_bps']:.1f} bps  (${row['chargeback_loss_usd']:,.0f} loss | {row['win_rate_pct']:.0f}% win)",
            va="center",
            fontsize=8.2,
            fontweight="bold",
            color=NAVY,
            zorder=4,
            bbox={"fc": "white", "ec": "none", "alpha": 0.9, "pad": 1.2},
        )

    ax.set_xlabel("Chargeback Loss Rate (Basis Points of Successful GMV)")
    ax.set_title("Chargeback Loss Exposure by Merchant Business Category", fontsize=13.2, fontweight="bold", color=NAVY, pad=12)
    ax.grid(axis="x", linestyle="--", alpha=0.35)
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(loc="lower right", frameon=True, facecolor="white", edgecolor="#CBD5E1", fontsize=8.8)
    plt.tight_layout()
    fig.savefig(FIG_DIR / "05_category_chargeback_risk.png")
    plt.close(fig)


def main() -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    kpi = pd.read_csv(TABLES_DIR / "02_executive_kpis.csv")
    ch = pd.read_csv(TABLES_DIR / "03_channel_reliability.csv")
    cohort = pd.read_csv(TABLES_DIR / "04_cohort_retention.csv")
    anom = pd.read_csv(TABLES_DIR / "06_anomaly_detection.csv")
    disp = pd.read_csv(TABLES_DIR / "07_disputes_and_risk.csv")

    with sqlite3.connect(DB_PATH) as conn:
        stats_report = run_statistical_tests(conn)
        plot_channel_diagnostics(ch, conn)

    plot_monthly_gmv_revenue(kpi)
    plot_cohort_heatmap(cohort)
    plot_anomaly_detection(anom, stats_report)
    plot_chargeback_risk(disp)

    print(f"Saved statistical tests -> {STATS_PATH.name}")
    print(f"Saved 5 PNG charts -> {FIG_DIR}")
    print(json.dumps(stats_report, indent=2))


if __name__ == "__main__":
    main()
