# Power BI DAX Measures — PayFlow Africa

Create a blank table named **`_Measures`** (*Home → Enter Data → name it `_Measures` → Load*) and paste each measure below into the folder shown.

---

## 01. Volume & Revenue

```dax
Total Transactions =
COUNTROWS ( fact_transactions )

Successful Transactions =
CALCULATE ( [Total Transactions], fact_transactions[status] = "SUCCESS" )

Failed or Reversed Txns =
CALCULATE (
    [Total Transactions],
    fact_transactions[status] IN { "FAILED", "REVERSED" }
)

Total GMV =
CALCULATE (
    SUM ( fact_transactions[amount_usd] ),
    fact_transactions[status] = "SUCCESS"
)

Net Fee Revenue =
CALCULATE (
    SUM ( fact_transactions[fee_usd] ),
    fact_transactions[status] = "SUCCESS"
)

Effective Take Rate (bps) =
DIVIDE ( [Net Fee Revenue], [Total GMV], 0 ) * 10000

Average Ticket Size =
DIVIDE ( [Total GMV], [Successful Transactions], 0 )

Active Merchants =
CALCULATE (
    DISTINCTCOUNT ( fact_transactions[merchant_id] ),
    fact_transactions[status] = "SUCCESS"
)
```

---

## 02. Time Intelligence

```dax
GMV Prior Month =
CALCULATE ( [Total GMV], DATEADD ( dim_date[date_key], -1, MONTH ) )

GMV MoM % =
DIVIDE ( [Total GMV] - [GMV Prior Month], [GMV Prior Month], BLANK () )

Fee Revenue YTD =
TOTALYTD ( [Net Fee Revenue], dim_date[date_key] )
```

---

## 03. Reliability & Anomaly Diagnostics

```dax
Payment Success Rate =
DIVIDE ( [Successful Transactions], [Total Transactions], 0 )

Failure Rate =
DIVIDE ( [Failed or Reversed Txns], [Total Transactions], 0 )

Failed GMV =
CALCULATE (
    SUM ( fact_transactions[amount_usd] ),
    fact_transactions[status] IN { "FAILED", "REVERSED" }
)

Avg Processing Latency (ms) =
AVERAGE ( fact_transactions[processing_ms] )

Rolling 7D Failure Rate =
VAR LastDateVisible = MAX ( dim_date[date_key] )
RETURN
    CALCULATE (
        [Failure Rate],
        DATESINPERIOD ( dim_date[date_key], LastDateVisible, -7, DAY )
    )
```

---

## 04. Disputes & Chargeback Risk

```dax
Total Disputes =
COUNTROWS ( fact_disputes )

Dispute Rate =
DIVIDE ( [Total Disputes], [Successful Transactions], 0 )

Lost Disputes =
CALCULATE ( [Total Disputes], fact_disputes[dispute_status] = "LOST" )

Won Disputes =
CALCULATE ( [Total Disputes], fact_disputes[dispute_status] = "WON" )

Dispute Win Rate =
DIVIDE ( [Won Disputes], [Won Disputes] + [Lost Disputes], 0 )

Chargeback Loss USD =
CALCULATE (
    SUM ( fact_disputes[chargeback_amount_usd] ),
    fact_disputes[dispute_status] = "LOST"
)

Chargeback Loss Rate (bps) =
DIVIDE ( [Chargeback Loss USD], [Total GMV], 0 ) * 10000
```
