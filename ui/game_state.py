"""Session-local pharmacy visit and deterministic accounting."""
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from enum import IntEnum


class Stage(IntEnum):
    NOT_ANALYSED = 0
    ANALYSED = 1
    PAID = 2
    REIMBURSEMENT_PENDING = 3
    REIMBURSEMENT_RECEIVED = 4
    COMPLETED = 5


def cents(value):
    return int((Decimal(str(value)) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def euros(value):
    return f"€{Decimal(value) / 100:,.2f}"


@dataclass
class Game:
    screen: str = "Home"
    started: bool = False
    chapter: int = 0
    dialogue: int = 0
    completed: set = field(default_factory=set)
    balance: int = 5000
    reserve_choice: bool | None = None
    stage: Stage = Stage.NOT_ANALYSED
    reading: dict = field(default_factory=dict)
    analysis_source: str = ""
    amounts: dict = field(default_factory=dict)
    verification_status: str = ""
    tx_id: str | None = None
    processed_ids: set = field(default_factory=set)
    journal: list = field(default_factory=list)
    xp: int = 0

    def record(self, icon, message):
        self.journal.append((datetime.now(timezone.utc), icon, message))

    def visit(self, chapter):
        if 0 <= chapter <= min(len(self.completed), 2):
            self.chapter = chapter
            self.dialogue = 0

    def finish_chapter(self, chapter, message):
        if chapter not in self.completed:
            self.completed.add(chapter)
            self.xp += 100
            self.record("✦", message)

    def analyse(self, reading, source):
        if self.stage != Stage.NOT_ANALYSED:
            raise ValueError("This prescription has already been analysed.")
        self.reading = reading
        self.analysis_source = source
        self.stage = Stage.ANALYSED
        self.record("✚", f"Prescription analysed ({source}).")

    def pay(self):
        if self.stage != Stage.ANALYSED or not self.amounts:
            raise ValueError("Review the prescription before paying.")
        charge = self.amounts["total"]
        if charge > self.balance:
            raise ValueError("Alex cannot cover the upfront payment with the available balance.")
        self.balance -= charge
        self.stage = Stage.PAID
        self.record("◈", f"Payment completed · −{euros(charge)}")
        if self.amounts["reimbursement"]:
            self.stage = Stage.REIMBURSEMENT_PENDING
            self.record("⌛", "Reimbursement pending.")
        else:
            self.stage = Stage.REIMBURSEMENT_RECEIVED
            self.verification_status = "No reimbursement due"

    def receive(self, proof):
        if self.stage != Stage.REIMBURSEMENT_PENDING:
            raise ValueError("There is no pending reimbursement.")
        if not proof.accepted or proof.amount != self.amounts["reimbursement"]:
            raise ValueError("The reimbursement proof was rejected.")
        if proof.reference in self.processed_ids:
            raise ValueError("This reimbursement has already been processed.")
        self.processed_ids.add(proof.reference)
        self.tx_id = None if proof.demo else proof.reference
        self.verification_status = "Simulated verification" if proof.demo else "Transaction verified"
        self.record("✓", self.verification_status + ".")
        self.balance += proof.amount
        self.stage = Stage.REIMBURSEMENT_RECEIVED
        self.record("◈", f"Reimbursement received · +{euros(proof.amount)}")

    def complete(self):
        if self.stage != Stage.REIMBURSEMENT_RECEIVED:
            raise ValueError("Resolve the reimbursement before finishing.")
        self.stage = Stage.COMPLETED
        self.finish_chapter(2, f"Adult visit completed · Final out-of-pocket cost {euros(self.amounts['remaining_to_pay'])}.")
