"""AI reads a fictional prescription and returns structured data + a simple explanation.

Uses any OpenAI-compatible API (OpenAI, Mistral, DeepSeek...). Set in .env:
  LLM_API_KEY, LLM_BASE_URL, LLM_MODEL
Without a key, parses the fictional prescription locally in demo mode.
"""
import json
import os
import re

PROMPT = """You read a FICTIONAL French prescription for an educational game.
Return ONLY JSON with this shape:
{"medicines":[{"name":str,"quantity":int,"unit_price":float,"reimbursement_rate":float}],
 "explanation":str}
Read the reimbursement rate written next to each medicine (e.g. 100 % -> 1.0, 50 % -> 0.5).
The explanation is 2-3 simple sentences for a teenager. Do NOT compute totals.

Prescription:
"""

DEMO_PRODUCT_LINE = re.compile(
    r"-\s+(?P<name>[^—]+?)\s*—\s*"
    r"(?P<quantity>[0-9]+)\s+[^\s—]+\s*—\s*"
    r"(?P<unit_price>[0-9]+,[0-9]{2})\s*€(?:\s+(?:le|la)\s+[^\s()]+)?\s*"
    r"\(remboursée?\s+à\s+(?P<rate>[0-9]{1,3})\s*%\s+dans ce jeu\)"
)


def _read_demo_prescription(text: str) -> dict:
    medicines = []
    for line_number, line in enumerate(text.splitlines(), start=1):
        line = line.strip()
        if not line.startswith("-"):
            continue

        match = DEMO_PRODUCT_LINE.fullmatch(line)
        if match is None:
            raise ValueError(
                f"Local demo mode could not read the product on line {line_number}. "
                "Expected a name, quantity with unit, unit price with a decimal comma, "
                "and a reimbursement percentage."
            )

        name = match["name"].strip()
        quantity = int(match["quantity"])
        rate = int(match["rate"])
        if not name or quantity < 1 or rate > 100:
            raise ValueError(
                f"Invalid product on line {line_number} in local demo mode. "
                "Use a product name, a positive quantity, and a reimbursement rate from 0 to 100%."
            )

        medicines.append({
            "name": name,
            "quantity": quantity,
            "unit_price": float(match["unit_price"].replace(",", ".")),
            "reimbursement_rate": rate / 100,
        })

    if not medicines:
        raise ValueError("Local demo mode found no products. Start each product line with '- '.")

    return {
        "medicines": medicines,
        "explanation": "This prescription was read in local demo mode. "
        "You pay the full price first, and health insurance reimburses the share shown for each product.",
    }


def read_prescription(text: str) -> dict:
    key = os.getenv("LLM_API_KEY")
    if not key:
        return _read_demo_prescription(text)
    from openai import OpenAI

    client = OpenAI(api_key=key, base_url=os.getenv("LLM_BASE_URL") or None)
    resp = client.chat.completions.create(
        model=os.getenv("LLM_MODEL", "gpt-4o-mini"),
        messages=[{"role": "user", "content": PROMPT + text}],
        response_format={"type": "json_object"},
    )
    return json.loads(resp.choices[0].message.content)


if __name__ == "__main__":
    with open(os.path.join(os.path.dirname(__file__), "..", "data", "prescription_adult.txt"), encoding="utf-8") as f:
        print(json.dumps(read_prescription(f.read()), indent=2, ensure_ascii=False))
