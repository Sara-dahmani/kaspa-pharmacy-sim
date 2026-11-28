# Kaspa Pharmacy Sim

> Build AI on Kaspa hackathon — EPITA × ESIEA, 28 November 2026

A short educational game: the player is a pharmacist who meets the same patient at three ages (child, teenager, adult). At each visit the player reads a fictional prescription, explains the costs, and sees how paying upfront and getting reimbursed affects the patient's budget.

## The problem

Teenagers and young adults often don't understand health costs: how much they pay upfront, how much is reimbursed, and what remains to pay. The game makes them practise this and replay a scene to compare outcomes.

## How it works

```
Fictional prescription ──► AI reads it ──► Player validates ──► Code computes amounts
                                                                     │
                                       Kaspa testnet reimbursement ◄─┘
                                       (amount + recipient verified, tx id shown)
```

| Part | Role |
|---|---|
| `ai/` | The AI extracts medicines and prices from the fictional prescription and explains the amounts in simple words. **The AI never computes the money**: the player validates the reading, then code does the maths. |
| `kaspa_link/` | Watches the patient's testnet address. When a transaction arrives, it checks the **amount** and the **recipient**, then the game shows "Reimbursement received" with the transaction ID. |
| `ui/` | The playable scene (Streamlit). |
| `data/` | Fictional prescriptions and the shared data format. |

**Privacy:** the prescription and patient data stay off-chain. Only the test reimbursement transaction goes on Kaspa.

## Why Kaspa

- **Speed:** Kaspa produces 10 blocks per second, so the reimbursement is visible in about a second. With a 10-minute block time, every scene would stall.
- **Proof:** the reimbursement is a real, verifiable transaction, not a fake button. The game shows its ID.

## Demo scene (adult)

| Step | Balance |
|---|---|
| Available budget (with savings reserve) | 50 € |
| Pays the pharmacy upfront | −40 € → 10 € |
| Reimbursement verified on Kaspa | +25 € → 35 € |
| **Remaining to pay** | **15 €** |

## Run it

```bash
pip install -r requirements.txt
cp .env.example .env        # fill in your values
streamlit run ui/app.py
```

## Team

- Interface and journey: _name_
- Prescription reading and calculations: _name_
- Kaspa integration: _name_

## Next steps

- Lock the teenager's health reserve in a Kaspa covenant so it can only be spent at a pharmacy.
- Refuse a second reimbursement for the same prescription (prescription hash linked to the transaction).
