"""Reusable game panels and local artwork."""
from base64 import b64encode
from functools import lru_cache
from html import escape
from pathlib import Path

import streamlit as st

from ui.game_state import euros, Stage
from ui.scenes import ADULT_PRESCRIPTION, AGES, CHAPTERS

ASSETS = Path(__file__).with_name("assets")


@lru_cache
def image(name):
    for extension, mime in (("webp", "image/webp"), ("svg", "image/svg+xml")):
        path = ASSETS / f"{name}.{extension}"
        if path.is_file():
            return f"data:{mime};base64," + b64encode(path.read_bytes()).decode()
    return ""


def art(name, alt="", css=""):
    source = image(name)
    return f'<img class="{css}" src="{source}" alt="{escape(alt)}">' if source else ""


def html(content):
    st.html(content)


def panel(title, body, css=""):
    html(f'<section class="game-panel {css}"><h3>{title}</h3><div class="panel-body">{body}</div></section>')


def rows(items):
    return "".join(f"<div class='stat'><span>{escape(label)}</span><strong>{escape(value)}</strong></div>"
                   for label, value in items)


def journey(game):
    cards = []
    for index, label in enumerate(CHAPTERS):
        active = "active" if index == game.chapter else ""
        mark = '<span class="visit-check" aria-label="Completed">✓</span>' if index in game.completed else ""
        cards.append(
            f'<div class="chapter-card {active}">{art("patients/" + label.lower(), f"Alex at age {AGES[index]}")}'
            f'<div><strong>{label}</strong><small>Alex · Age {AGES[index]}</small></div>{mark}</div>'
        )
    panel(art("icons/prescription", css="icon") + " Patient journey",
          '<p>One patient through<br>three stages of life.</p><div class="chapter-path">'
          + "".join(cards) + "</div>", "journey")
    panel(art("icons/wallet", css="icon") + " Current balance",
          f'<div class="balance">{euros(game.balance)}</div>{art("icons/coins", css="balance-coins")}'
          f'<small>{("Reserve set aside in Chapter 2" if game.reserve_choice else "Fictional game funds")}</small>',
          "wallet")


def scene(chapter, speaker="", dialogue="", home=False):
    patient = art("patients/" + CHAPTERS[chapter].lower(), f"Alex at age {AGES[chapter]}", "patient")
    rowan = art("characters/rowan", "Pharmacist Rowan", "rowan")
    bubble = (f'<div class="dialogue"><b>{escape(speaker)}</b>'
              f'<p>{escape(dialogue)}</p></div>') if dialogue else ""
    background = image("pharmacy/sunlit-counter") or image("pharmacy/pharmacy")
    html(f'<div class="scene {"home-scene" if home else ""}" style="background-image:url({background})" '
         f'role="group" aria-label="Sunlit pixel-art pharmacy">{rowan}{patient}{bubble}</div>')


def dashboard(game, mode, ai_live):
    if game.chapter < 2:
        panel("Visit notes", "Explore how pharmacy bills work." if game.chapter == 0 else
              "Plan for the full bill before counting on a reimbursement.")
        return
    items = [(row["name"], f"×{row['quantity']}") for row in game.reading.get("medicines", [])]
    extraction = game.analysis_source or ("AI ready · Fictional prescription" if ai_live else
                                          "Offline demo · Fictional prescription")
    panel(art("icons/prescription", css="icon") + " Prescription",
          rows(items or ADULT_PRESCRIPTION) + f'<small>{escape(extraction)}</small>',
          "prescription")
    amounts = game.amounts
    labels = (("Upfront payment", "total"), ("Expected reimbursement", "reimbursement"),
              ("Out-of-pocket cost", "remaining_to_pay"))
    explanation = game.reading.get("explanation", "")
    panel(art("decor/spark", css="icon") + " Analysis &amp; calculations",
          rows((label, euros(amounts[key]) if amounts else "—") for label, key in labels)
          + (f'<small class="explanation">{escape(explanation)}</small>' if explanation else ""), "financial")
    balances = (("Before payment", "balance_before"), ("After payment", "balance_after_payment"),
                ("After reimbursement", "balance_after_reimbursement"))
    panel(art("icons/wallet", css="icon") + " Patient budget", rows((label, euros(amounts[key]) if amounts else
                                  euros(game.balance) if key == "balance_before" else "—")
                                 for label, key in balances) +
          ("<small>Projected balances until each step is completed</small>"
           if amounts and game.stage < Stage.REIMBURSEMENT_RECEIVED else ""))
    status = game.verification_status or (
        "Reimbursement pending" if game.stage == Stage.REIMBURSEMENT_PENDING else "Awaiting payment"
    )
    if game.stage == Stage.REIMBURSEMENT_PENDING and game.verification_status:
        status = "Reimbursement pending · " + status
    if game.verification_status == "Simulated verification":
        mode = "Offline demo"
    elif game.tx_id:
        mode = "Kaspa testnet"
    if game.stage >= Stage.REIMBURSEMENT_RECEIVED and game.amounts["reimbursement"]:
        status += " · Reimbursement received"
    tx = f'<div class="tx">Transaction ID<br>{escape(game.tx_id)}</div>' if game.tx_id else ""
    steps = ("Payment", "Transaction verified", "Reimbursement received")
    if game.verification_status == "Simulated verification" or (
        mode == "Offline demo" and game.stage == Stage.REIMBURSEMENT_PENDING
    ):
        steps = ("Payment", "Demo verification", "Reimbursement received")
    if game.verification_status == "No reimbursement due":
        steps = ("Payment", "No verification needed", "No reimbursement due")
    progress = "".join(
        f'<div><span class="{"reached" if reached else ""}">{"✓" if reached else "○"}</span>{label}</div>'
        for label, reached in zip(steps, (
            game.stage >= Stage.PAID,
            game.stage >= Stage.REIMBURSEMENT_RECEIVED,
            game.stage >= Stage.REIMBURSEMENT_RECEIVED,
        ))
    )
    panel(art("icons/kaspa", css="icon") + " Kaspa reimbursement",
          f'<div class="kaspa-progress">{progress}</div><span class="mode">{escape(mode)}</span>'
          f'<p>{escape(status)}</p>{tx}', "kaspa")


def chapter_progress(game):
    marks = "".join(
        f'<span class="{"reached" if i in game.completed else "current" if i == game.chapter else ""}">'
        f'{"✓" if i in game.completed else "●" if i == game.chapter else "○"}</span>'
        for i in range(3)
    )
    html(f'<div class="bottom-progress"><div class="chapter-marks" aria-hidden="true">{marks}</div>'
         f'<strong>{game.chapter + 1} / 3 · {CHAPTERS[game.chapter]}</strong></div>')
