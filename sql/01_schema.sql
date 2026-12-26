-- 01_schema.sql
-- Normalized SQLite schema for PayFlow Africa payment gateway analytics.

PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS disputes;
DROP TABLE IF EXISTS transactions;
DROP TABLE IF EXISTS customers;
DROP TABLE IF EXISTS merchants;

CREATE TABLE merchants (
    merchant_id       TEXT PRIMARY KEY,
    merchant_name     TEXT NOT NULL,
    business_category TEXT NOT NULL CHECK (business_category IN (
        'Retail', 'Food & Delivery', 'Logistics', 'Digital Goods',
        'Education', 'Healthcare', 'Travel & Ticketing', 'Utilities'
    )),
    tier              TEXT NOT NULL CHECK (tier IN (
        'Micro', 'SMB', 'Mid-Market', 'Enterprise'
    )),
    city              TEXT NOT NULL,
    signup_date       TEXT NOT NULL,
    fee_rate_bps      INTEGER NOT NULL CHECK (fee_rate_bps > 0),
    account_status    TEXT NOT NULL CHECK (account_status IN ('Active', 'Inactive', 'Suspended'))
);

CREATE TABLE customers (
    customer_id         TEXT PRIMARY KEY,
    city                TEXT NOT NULL,
    acquisition_channel TEXT NOT NULL,
    created_date        TEXT NOT NULL,
    kyc_tier            TEXT NOT NULL CHECK (kyc_tier IN ('Tier 1', 'Tier 2', 'Tier 3'))
);

CREATE TABLE transactions (
    transaction_id   TEXT PRIMARY KEY,
    merchant_id      TEXT NOT NULL,
    customer_id      TEXT NOT NULL,
    created_at       TEXT NOT NULL,
    payment_channel  TEXT NOT NULL CHECK (payment_channel IN (
        'Card', 'Bank Transfer', 'USSD', 'Mobile Wallet'
    )),
    amount_usd       REAL NOT NULL CHECK (amount_usd > 0),
    fee_usd          REAL NOT NULL CHECK (fee_usd >= 0),
    status           TEXT NOT NULL CHECK (status IN ('SUCCESS', 'FAILED', 'REVERSED')),
    failure_reason   TEXT,
    processing_ms    INTEGER NOT NULL CHECK (processing_ms > 0),
    FOREIGN KEY (merchant_id) REFERENCES merchants(merchant_id),
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
);

CREATE TABLE disputes (
    dispute_id            TEXT PRIMARY KEY,
    transaction_id        TEXT NOT NULL UNIQUE,
    merchant_id           TEXT NOT NULL,
    opened_date           TEXT NOT NULL,
    resolved_date         TEXT,
    reason                TEXT NOT NULL,
    dispute_status        TEXT NOT NULL CHECK (dispute_status IN ('WON', 'LOST', 'OPEN')),
    chargeback_amount_usd REAL NOT NULL CHECK (chargeback_amount_usd >= 0),
    FOREIGN KEY (transaction_id) REFERENCES transactions(transaction_id),
    FOREIGN KEY (merchant_id) REFERENCES merchants(merchant_id)
);

-- Analytical indexes
CREATE INDEX idx_tx_created_at       ON transactions(created_at);
CREATE INDEX idx_tx_merchant_status  ON transactions(merchant_id, status);
CREATE INDEX idx_tx_channel_status   ON transactions(payment_channel, status);
CREATE INDEX idx_disputes_merchant   ON disputes(merchant_id, dispute_status);
