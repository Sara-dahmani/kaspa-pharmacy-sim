"""Money calculations. The AI never does these: only this code does."""


def compute(reading: dict, balance_before: float) -> dict:
    total = 0.0
    reimbursement = 0.0
    for med in reading["medicines"]:
        line = med["quantity"] * med["unit_price"]
        total += line
        reimbursement += line * med["reimbursement_rate"]

    total = round(total, 2)
    reimbursement = round(reimbursement, 2)
    after_payment = round(balance_before - total, 2)
    return {
        "total": total,
        "reimbursement": reimbursement,
        "remaining_to_pay": round(total - reimbursement, 2),
        "balance_before": balance_before,
        "balance_after_payment": after_payment,
        "balance_after_reimbursement": round(after_payment + reimbursement, 2),
    }


if __name__ == "__main__":
    demo = {
        "medicines": [
            {"name": "Amoxicilline 1g", "quantity": 1, "unit_price": 10.0, "reimbursement_rate": 1.0},
            {"name": "Crème cicatrisante", "quantity": 2, "unit_price": 15.0, "reimbursement_rate": 0.5},
        ]
    }
    print(compute(demo, 50.0))
