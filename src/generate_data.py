"""Generate deterministic synthetic FinTech payment data for PayFlow Africa.

Creates a normalized SQLite database (`data/payflow.db`) and raw CSV extracts
(`data/raw/`) with four intentional, analytically verifiable signals:
  1. Channel reliability gap (Bank Transfer/Mobile Wallet >> USSD, worse on >$50 & evening peak)
  2. August 10-21, 2026 Card gateway timeout outage (failure spike + latency jump)
  3. Merchant cohort retention stratification (Enterprise/Mid-Market >> Micro/SMB)
  4. Category dispute/chargeback risk (Digital Goods & Travel & Ticketing >> Essentials)
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
DB_PATH = DATA_DIR / "payflow.db"
SCHEMA_PATH = ROOT / "sql" / "01_schema.sql"

SEED = 42
START_DATE = pd.Timestamp("2025-01-01")
END_DATE = pd.Timestamp("2026-11-30")
INCIDENT_START = pd.Timestamp("2026-08-10")
INCIDENT_END = pd.Timestamp("2026-08-21")

CATEGORIES = [
    "Retail",
    "Food & Delivery",
    "Logistics",
    "Digital Goods",
    "Education",
    "Healthcare",
    "Travel & Ticketing",
    "Utilities",
]
CAT_PROBS = [0.22, 0.16, 0.11, 0.14, 0.08, 0.09, 0.10, 0.10]

TIERS = ["Micro", "SMB", "Mid-Market", "Enterprise"]
TIER_PROBS = [0.42, 0.34, 0.17, 0.07]
TIER_FEE_BPS = {"Micro": 190, "SMB": 165, "Mid-Market": 140, "Enterprise": 115}
TIER_WEIGHT = {"Micro": 0.45, "SMB": 1.15, "Mid-Market": 2.9, "Enterprise": 7.5}
TIER_RETENTION_MONTHS = {
    "Micro": (3, 10),
    "SMB": (5, 16),
    "Mid-Market": (10, 23),
    "Enterprise": (16, 23),
}

CITIES = ["Lagos", "Abuja", "Ibadan", "Port Harcourt", "Kano", "Diaspora"]
CITY_PROBS = [0.38, 0.19, 0.13, 0.12, 0.10, 0.08]

MERCHANT_PREFIXES = {
    "Retail": ["Kola", "Naija", "Prime", "Metro", "Zaria", "Bayside", "Swift", "Crown"],
    "Food & Delivery": ["Buka", "Chop", "Spice", "Fresh", "Eko", "Suya", "Bowl", "Bite"],
    "Logistics": ["Haul", "Relay", "Pulse", "Cargo", "Route", "Drop", "Fleet", "Link"],
    "Digital Goods": ["Cloud", "Pixel", "Byte", "Stream", "Nova", "Code", "App", "Vault"],
    "Education": ["Bright", "Apex", "Scholars", "Learn", "Edu", "Mentor", "Prep", "Skill"],
    "Healthcare": ["Care", "Medi", "Vital", "Well", "Health", "Clinic", "Pulse", "Life"],
    "Travel & Ticketing": ["Aero", "Jet", "Trip", "Pass", "Fly", "Stay", "Voyage", "Go"],
    "Utilities": ["Grid", "Volt", "Power", "Fiber", "Aqua", "Bill", "Pay", "Utility"],
}


def build_merchants(rng: np.random.Generator, n_merchants: int = 600) -> pd.DataFrame:
    categories = rng.choice(CATEGORIES, size=n_merchants, p=CAT_PROBS)
    tiers = rng.choice(TIERS, size=n_merchants, p=TIER_PROBS)
    cities = rng.choice(CITIES, size=n_merchants, p=CITY_PROBS)

    # Spread signups from Jan 2025 through Sep 2026 (weighted slightly earlier)
    total_days = (pd.Timestamp("2026-09-30") - START_DATE).days
    raw_u = rng.beta(1.2, 1.5, size=n_merchants)
    signup_offsets = (raw_u * total_days).astype(int)
    signup_dates = [START_DATE + pd.Timedelta(days=int(d)) for d in signup_offsets]

    names = []
    for idx, cat in enumerate(categories, start=1):
        prefix = rng.choice(MERCHANT_PREFIXES[cat])
        short_cat = cat.split("&")[0].strip().split()[0]
        names.append(f"{prefix} {short_cat} #{idx:03d}")

    active_days = []
    statuses = []
    for tier, sdate in zip(tiers, signup_dates):
        max_avail_months = max(1, (END_DATE.year - sdate.year) * 12 + (END_DATE.month - sdate.month) + 1)
        lo, hi = TIER_RETENTION_MONTHS[tier]
        if tier in ("Micro", "SMB") and rng.random() < 0.42:
            span_m = int(rng.integers(1, min(4, max_avail_months + 1)))
        elif tier == "Enterprise" and rng.random() < 0.85:
            span_m = max_avail_months
        elif tier == "Mid-Market" and rng.random() < 0.68:
            span_m = max_avail_months
        else:
            span_m = int(rng.integers(lo, max(lo + 1, min(hi, max_avail_months) + 1)))
            span_m = min(span_m, max_avail_months)
        active_end = min(END_DATE, sdate + pd.Timedelta(days=int(span_m * 30)))
        active_days.append(active_end)
        if active_end >= END_DATE - pd.Timedelta(days=45):
            statuses.append("Active")
        elif rng.random() < 0.08:
            statuses.append("Suspended")
        else:
            statuses.append("Inactive")

    df = pd.DataFrame(
        {
            "merchant_id": [f"M{idx:04d}" for idx in range(1, n_merchants + 1)],
            "merchant_name": names,
            "business_category": categories,
            "tier": tiers,
            "city": cities,
            "signup_date": [d.strftime("%Y-%m-%d") for d in signup_dates],
            "fee_rate_bps": [TIER_FEE_BPS[t] for t in tiers],
            "account_status": statuses,
            "_active_end": active_days,
        }
    )
    return df


def build_customers(rng: np.random.Generator, n_customers: int = 12000) -> pd.DataFrame:
    cities = rng.choice(CITIES, size=n_customers, p=CITY_PROBS)
    acq_channels = rng.choice(
        ["Organic", "Merchant Referral", "Social Ads", "Partner API", "App Store"],
        size=n_customers,
        p=[0.32, 0.25, 0.21, 0.12, 0.10],
    )
    kyc_tiers = rng.choice(["Tier 1", "Tier 2", "Tier 3"], size=n_customers, p=[0.36, 0.44, 0.20])
    total_days = (END_DATE - START_DATE).days
    offsets = rng.integers(0, total_days + 1, size=n_customers)
    created_dates = [(START_DATE + pd.Timedelta(days=int(d))).strftime("%Y-%m-%d") for d in offsets]

    return pd.DataFrame(
        {
            "customer_id": [f"C{idx:06d}" for idx in range(1, n_customers + 1)],
            "city": cities,
            "acquisition_channel": acq_channels,
            "created_date": created_dates,
            "kyc_tier": kyc_tiers,
        }
    )


def build_transactions(
    rng: np.random.Generator,
    merchants: pd.DataFrame,
    customers: pd.DataFrame,
    target_txns: int = 56000,
) -> pd.DataFrame:
    months = pd.date_range(START_DATE, END_DATE, freq="MS")
    n_months = len(months)
    # Realistic growth curve with slight dip in Aug 2026 & bump in Nov 2026
    growth = np.linspace(0.55, 1.48, n_months)
    growth[19] *= 0.96  # Aug 2026 outage month drag
    growth[22] *= 1.07  # Nov 2026 seasonal lift
    month_counts = np.round(target_txns * growth / growth.sum()).astype(int)

    m_signup = pd.to_datetime(merchants["signup_date"]).to_numpy()
    m_end = pd.to_datetime(merchants["_active_end"]).to_numpy()
    m_weights = merchants["tier"].map(TIER_WEIGHT).to_numpy(dtype=float)
    m_ids = merchants["merchant_id"].to_numpy()
    m_bps = merchants["fee_rate_bps"].to_numpy(dtype=float)
    m_cats = merchants["business_category"].to_numpy()
    c_ids = customers["customer_id"].to_numpy()

    cat_ticket_mu = {
        "Retail": 3.7,
        "Food & Delivery": 2.9,
        "Logistics": 3.9,
        "Digital Goods": 3.4,
        "Education": 4.4,
        "Healthcare": 4.1,
        "Travel & Ticketing": 4.7,
        "Utilities": 3.3,
    }

    channels = np.array(["Card", "Bank Transfer", "USSD", "Mobile Wallet"])
    channel_probs = np.array([0.44, 0.28, 0.14, 0.14])

    tx_records: list[dict] = []
    tx_counter = 1

    for m_start, count in zip(months, month_counts):
        m_finish = (m_start + pd.offsets.MonthEnd(0)).normalize()
        eligible_mask = (m_signup <= np.datetime64(m_finish)) & (m_end >= np.datetime64(m_start))
        eligible_idx = np.where(eligible_mask)[0]
        if len(eligible_idx) == 0:
            continue

        ew = m_weights[eligible_idx]
        ew = ew / ew.sum()
        chosen_m_idx = rng.choice(eligible_idx, size=count, p=ew)
        chosen_c_idx = rng.integers(0, len(c_ids), size=count)
        chosen_ch = rng.choice(channels, size=count, p=channel_probs)

        days_in_month = (m_finish - m_start).days + 1
        day_offsets = rng.integers(0, days_in_month, size=count)
        hours = rng.choice(
            np.arange(24),
            size=count,
            p=np.array(
                [
                    0.01, 0.01, 0.01, 0.01, 0.01, 0.02,
                    0.03, 0.04, 0.05, 0.06, 0.06, 0.06,
                    0.06, 0.06, 0.06, 0.06, 0.06, 0.07,
                    0.08, 0.07, 0.05, 0.03, 0.02, 0.01,
                ]
            ),
        )
        minutes = rng.integers(0, 60, size=count)
        seconds = rng.integers(0, 60, size=count)

        # Ensure timestamps never precede merchant signup date
        signup_days = np.maximum(0, (pd.to_datetime(m_signup[chosen_m_idx]) - m_start).days.to_numpy())
        for i in range(count):
            d_off = int(day_offsets[i])
            if d_off < signup_days[i]:
                d_off = int(rng.integers(signup_days[i], days_in_month))
            ts = m_start + pd.Timedelta(
                days=d_off, hours=int(hours[i]), minutes=int(minutes[i]), seconds=int(seconds[i])
            )
            mi = chosen_m_idx[i]
            cat = m_cats[mi]
            ch = chosen_ch[i]

            amt = float(np.clip(rng.lognormal(mean=cat_ticket_mu[cat], sigma=0.72), 2.50, 2800.0))
            amt = round(amt, 2)
            fee = round(amt * (m_bps[mi] / 10000.0), 2)

            # Determine failure probability based on channel, ticket, hour, and outage window
            in_incident = (ch == "Card") and (INCIDENT_START <= ts.normalize() <= INCIDENT_END)
            if ch == "Bank Transfer":
                fail_p = 0.052
                base_ms = 1850
            elif ch == "Mobile Wallet":
                fail_p = 0.068
                base_ms = 1420
            elif ch == "USSD":
                fail_p = 0.165
                if amt > 50:
                    fail_p += 0.045
                if 18 <= hours[i] <= 21:
                    fail_p += 0.040
                base_ms = 4200
            else:  # Card
                fail_p = 0.075
                base_ms = 1620
                if in_incident:
                    fail_p = 0.285
                    base_ms = 6400

            roll = rng.random()
            if roll < fail_p:
                status = "REVERSED" if rng.random() < 0.11 else "FAILED"
                if in_incident:
                    reason = rng.choice(
                        ["GATEWAY_TIMEOUT", "NETWORK_ERROR", "ISSUER_DECLINE", "INSUFFICIENT_FUNDS"],
                        p=[0.66, 0.16, 0.11, 0.07],
                    )
                elif ch == "USSD":
                    reason = rng.choice(
                        ["SESSION_TIMEOUT", "TELCO_DROP", "INSUFFICIENT_FUNDS", "INVALID_PIN"],
                        p=[0.46, 0.27, 0.17, 0.10],
                    )
                elif ch == "Bank Transfer":
                    reason = rng.choice(
                        ["BANK_SWITCH_DELAY", "INSUFFICIENT_FUNDS", "ACCOUNT_LIMIT", "INVALID_ACCOUNT"],
                        p=[0.39, 0.31, 0.18, 0.12],
                    )
                elif ch == "Mobile Wallet":
                    reason = rng.choice(
                        ["INSUFFICIENT_FUNDS", "USER_CANCELLED", "OTP_EXPIRED", "WALLET_LIMIT"],
                        p=[0.38, 0.28, 0.21, 0.13],
                    )
                else:  # Card normal
                    reason = rng.choice(
                        ["INSUFFICIENT_FUNDS", "ISSUER_DECLINE", "GATEWAY_TIMEOUT", "3DS_AUTH_FAILED"],
                        p=[0.37, 0.29, 0.18, 0.16],
                    )
                proc_ms = int(np.clip(rng.normal(base_ms * 1.45, base_ms * 0.30), 400, 18000))
            else:
                status = "SUCCESS"
                reason = None
                proc_ms = int(np.clip(rng.normal(base_ms, base_ms * 0.22), 250, 12000))

            tx_records.append(
                {
                    "transaction_id": f"TX{tx_counter:07d}",
                    "merchant_id": m_ids[mi],
                    "customer_id": c_ids[chosen_c_idx[i]],
                    "created_at": ts.strftime("%Y-%m-%d %H:%M:%S"),
                    "payment_channel": ch,
                    "amount_usd": amt,
                    "fee_usd": fee,
                    "status": status,
                    "failure_reason": reason,
                    "processing_ms": proc_ms,
                }
            )
            tx_counter += 1

    return pd.DataFrame(tx_records)


def build_disputes(
    rng: np.random.Generator,
    transactions: pd.DataFrame,
    merchants: pd.DataFrame,
) -> pd.DataFrame:
    succ = transactions.loc[transactions["status"] == "SUCCESS", ["transaction_id", "merchant_id", "created_at", "amount_usd"]].copy()
    succ = succ.merge(merchants[["merchant_id", "business_category"]], on="merchant_id", how="left")

    cat_dispute_rate = {
        "Digital Goods": 0.032,
        "Travel & Ticketing": 0.029,
        "Retail": 0.011,
        "Logistics": 0.010,
        "Food & Delivery": 0.0085,
        "Education": 0.006,
        "Healthcare": 0.005,
        "Utilities": 0.004,
    }
    rates = succ["business_category"].map(cat_dispute_rate).to_numpy(dtype=float)
    selected = succ.loc[rng.random(len(succ)) < rates].reset_index(drop=True)

    records: list[dict] = []
    for idx, row in selected.iterrows():
        tx_date = pd.Timestamp(row["created_at"]).normalize()
        open_lag = int(rng.integers(2, 24))
        opened = min(END_DATE, tx_date + pd.Timedelta(days=open_lag))
        cat = row["business_category"]

        if cat in ("Digital Goods", "Travel & Ticketing"):
            status = rng.choice(["LOST", "WON", "OPEN"], p=[0.66, 0.24, 0.10])
            reason = rng.choice(
                ["UNAUTHORIZED_CHARGE", "SERVICE_NOT_RENDERED", "DUPLICATE_BILLING", "PRODUCT_NOT_AS_DESCRIBED"],
                p=[0.42, 0.31, 0.14, 0.13],
            )
        else:
            status = rng.choice(["LOST", "WON", "OPEN"], p=[0.36, 0.54, 0.10])
            reason = rng.choice(
                ["DUPLICATE_BILLING", "PRODUCT_NOT_AS_DESCRIBED", "SERVICE_NOT_RENDERED", "UNAUTHORIZED_CHARGE"],
                p=[0.36, 0.28, 0.20, 0.16],
            )

        if opened >= END_DATE - pd.Timedelta(days=10):
            status = "OPEN"

        resolved = None
        if status in ("WON", "LOST"):
            res_date = min(END_DATE, opened + pd.Timedelta(days=int(rng.integers(4, 21))))
            resolved = res_date.strftime("%Y-%m-%d")

        records.append(
            {
                "dispute_id": f"DP{idx + 1:05d}",
                "transaction_id": row["transaction_id"],
                "merchant_id": row["merchant_id"],
                "opened_date": opened.strftime("%Y-%m-%d"),
                "resolved_date": resolved,
                "reason": reason,
                "dispute_status": status,
                "chargeback_amount_usd": round(float(row["amount_usd"]), 2),
            }
        )

    return pd.DataFrame(records)


def main() -> None:
    rng = np.random.default_rng(SEED)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    print("Generating PayFlow Africa synthetic dataset...")
    merchants_full = build_merchants(rng, n_merchants=600)
    customers = build_customers(rng, n_customers=12000)
    transactions = build_transactions(rng, merchants_full, customers, target_txns=56000)
    disputes = build_disputes(rng, transactions, merchants_full)

    merchants = merchants_full.drop(columns=["_active_end"])

    # Export raw CSV snapshots
    merchants.to_csv(RAW_DIR / "merchants.csv", index=False)
    customers.to_csv(RAW_DIR / "customers.csv", index=False)
    transactions.to_csv(RAW_DIR / "transactions.csv", index=False)
    disputes.to_csv(RAW_DIR / "disputes.csv", index=False)

    # Load into normalized SQLite database
    if DB_PATH.exists():
        DB_PATH.unlink()

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        merchants.to_sql("merchants", conn, if_exists="append", index=False)
        customers.to_sql("customers", conn, if_exists="append", index=False)
        transactions.to_sql("transactions", conn, if_exists="append", index=False)
        disputes.to_sql("disputes", conn, if_exists="append", index=False)

        fk_issues = conn.execute("PRAGMA foreign_key_check;").fetchall()
        if fk_issues:
            raise RuntimeError(f"Foreign key integrity failed: {fk_issues[:5]}")

    print(
        f"Loaded {DB_PATH.name} successfully | "
        f"merchants={len(merchants):,}, customers={len(customers):,}, "
        f"transactions={len(transactions):,}, disputes={len(disputes):,} | "
        f"FK violations=0"
    )


if __name__ == "__main__":
    main()
