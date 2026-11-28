"""UI adapters for prescription extraction, accounting and reimbursement proof."""
import asyncio
import os
import re
from dataclasses import dataclass
from decimal import Decimal

from ui.game_state import cents


def ai_configured():
    return bool(os.getenv("LLM_API_KEY"))


def normalise(medicines):
    if not isinstance(medicines, list) or not 1 <= len(medicines) <= 20:
        raise ValueError("Enter between 1 and 20 medication lines.")
    clean = []
    for row in medicines:
        try:
            name = row["name"].strip()
            quantity, price, rate = (
                Decimal(str(row[key])) for key in ("quantity", "unit_price", "reimbursement_rate")
            )
            valid = (
                all(value.is_finite() for value in (quantity, price, rate))
                and 1 <= quantity <= 100 and quantity == int(quantity)
                and Decimal("0.01") <= price <= 10000 and price == Decimal(cents(price)) / 100
                and 0 <= rate <= 1
                and 1 <= len(name) <= 100
            )
        except (KeyError, ValueError, TypeError, AttributeError, ArithmeticError):
            valid = False
        if not valid:
            raise ValueError("Check medication names, whole quantities, prices and rates from 0 to 1.")
        clean.append({
            "name": {"Amoxicilline 1g": "Amoxicillin 1 g", "Crème cicatrisante": "Healing cream"}.get(name, name),
            "quantity": int(quantity),
            "unit_price": float(price),
            "reimbursement_rate": float(rate),
        })
    return clean


def analyse(text, demo=False):
    from ai.read_prescription import _read_demo_prescription, read_prescription

    # The public entry point selects the local parser when no API key is set.
    # Explicit demo recovery calls that parser without changing process-wide configuration.
    live = not demo and ai_configured()
    reading = _read_demo_prescription(text) if demo else read_prescription(text)
    explanation = reading["explanation"]
    if not isinstance(explanation, str) or not explanation.strip():
        raise ValueError("The prescription explanation is missing.")
    return {
        "medicines": normalise(reading["medicines"]),
        "explanation": explanation.strip(),
    }, "AI extraction" if live else "Offline demo"


def calculate(medicines, balance):
    from ai.calculations import compute

    medicines = normalise(medicines)
    result = {key: cents(value) for key, value in compute(
        {"medicines": medicines}, balance / 100
    ).items()}
    # Keep the game's half-up policy if the shared float rounding differs by a cent.
    reimbursement = cents(sum(
        row["quantity"] * Decimal(str(row["unit_price"])) * Decimal(str(row["reimbursement_rate"]))
        for row in medicines
    ))
    if reimbursement != result["reimbursement"]:
        result.update(
            reimbursement=reimbursement,
            remaining_to_pay=result["total"] - reimbursement,
            balance_after_reimbursement=result["balance_after_payment"] + reimbursement,
        )
    return medicines, result


@dataclass(frozen=True)
class Proof:
    status: str
    reference: str = ""
    amount: int = 0
    demo: bool = False

    @property
    def accepted(self):
        return self.status == "verified" and bool(self.reference)


def kaspa_mode():
    address = os.getenv("PATIENT_ADDRESS", "").strip()
    network = os.getenv("KASPA_NETWORK", "testnet-10")
    if not address or address == "kaspatest:your_patient_address":
        return "Offline demo"
    if not address.startswith("kaspatest:") or not re.fullmatch(r"testnet(?:-\d+)?", network):
        return "Invalid testnet configuration"
    try:
        from kaspa import RpcClient
        from kaspa_link.watch_payment import wait_for_reimbursement
    except ImportError:
        return "Offline demo"
    return "Kaspa testnet"


def verify(amount):
    mode = kaspa_mode()
    if mode == "Offline demo":
        return Proof("verified", "demo:adult-visit", amount, demo=True)
    if mode != "Kaspa testnet":
        return Proof("invalid")
    from kaspa_link.watch_payment import wait_for_reimbursement

    expected = Decimal(amount) / 100
    # The watcher multiplies by sompi per KAS and truncates; Decimal preserves all sompi.
    async def watch():
        return await asyncio.wait_for(wait_for_reimbursement(expected, timeout_s=25), timeout=35)

    try:
        result = asyncio.run(watch())
    except TimeoutError:
        return Proof("not found")
    if not isinstance(result, dict):
        return Proof("invalid")
    if result.get("received") is False:
        return Proof("not found")
    reference = result.get("tx_id")
    try:
        matches = Decimal(str(result.get("amount_kas"))) == expected
    except ArithmeticError:
        matches = False
    if (
        result.get("received") is not True
        or not matches
        or result.get("recipient") != os.environ["PATIENT_ADDRESS"].strip()
        or not isinstance(reference, str)
        or not re.fullmatch(r"[a-fA-F0-9]{64}", reference)
    ):
        return Proof("invalid")
    if not asyncio.run(asyncio.wait_for(confirm_network(), timeout=10)):
        return Proof("invalid")
    return Proof("verified", reference.lower(), amount)


async def confirm_network():
    """Check the network exposed by the same RPC configuration used by the watcher."""
    from kaspa_link.watch_payment import _client

    client = _client()
    await client.connect()
    try:
        info = await client.get_server_info()
        return info.get("networkId") == os.getenv("KASPA_NETWORK", "testnet-10")
    finally:
        await client.disconnect()
