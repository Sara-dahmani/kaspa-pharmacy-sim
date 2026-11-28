"""AI reads a fictional prescription and returns structured data + a simple explanation.

Uses any OpenAI-compatible API (OpenAI, Mistral, DeepSeek...). Set in .env:
  LLM_API_KEY, LLM_BASE_URL, LLM_MODEL
Without a key, returns a fixed fallback so the demo still runs.
"""
import json
import os

PROMPT = """You read a FICTIONAL French prescription for an educational game.
Return ONLY JSON with this shape:
{"medicines":[{"name":str,"quantity":int,"unit_price":float,"reimbursement_rate":float}],
 "explanation":str}
Read the reimbursement rate written next to each medicine (e.g. 100 % -> 1.0, 50 % -> 0.5).
The explanation is 2-3 simple sentences for a teenager. Do NOT compute totals.

Prescription:
"""

FALLBACK = {
    "medicines": [
        {"name": "Amoxicilline 1g", "quantity": 1, "unit_price": 10.0, "reimbursement_rate": 1.0},
        {"name": "Crème cicatrisante", "quantity": 2, "unit_price": 15.0, "reimbursement_rate": 0.5},
    ],
    "explanation": "You pay the full price at the pharmacy first. "
    "Health insurance then pays back part of it. What it doesn't pay back stays for you to pay.",
}


def read_prescription(text: str) -> dict:
    key = os.getenv("LLM_API_KEY")
    if not key:
        return FALLBACK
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
