# Shared data format

Everyone uses this format between the parts.

## 1. `ai/` returns (prescription reading)

```json
{
  "patient_age_stage": "adult",
  "medicines": [
    {"name": "Amoxicilline 1g", "quantity": 1, "unit_price": 10.0, "reimbursement_rate": 1.0},
    {"name": "Crème cicatrisante", "quantity": 2, "unit_price": 15.0, "reimbursement_rate": 0.5}
  ],
  "explanation": "Simple-words explanation shown to the player"
}
```

## 2. Code computes (never the AI)

```json
{
  "total": 40.0,
  "reimbursement": 25.0,
  "remaining_to_pay": 15.0,
  "balance_before": 50.0,
  "balance_after_payment": 10.0,
  "balance_after_reimbursement": 35.0
}
```

## 3. `kaspa_link/` returns

```json
{
  "received": true,
  "tx_id": "…",
  "amount_kas": 25.0,
  "recipient": "kaspatest:…"
}
```

Convention for the demo: **1 test KAS = 1 €** of reimbursement.
