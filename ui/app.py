"""PharmaLife Streamlit entry point."""
import sys
from html import escape
from pathlib import Path
from zoneinfo import ZoneInfo

import streamlit as st
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ui.components import art, chapter_progress, dashboard, html, journey, panel, scene
from ui.game_state import Game, Stage, euros
from ui.integrations import ai_configured, analyse, calculate, kaspa_mode, verify
from ui.scenes import DIALOGUE

st.set_page_config(page_title="PharmaLife", page_icon="✚", layout="wide")
load_dotenv(ROOT / ".env")
st.html(Path(__file__).with_name("styles.css"))

if "pharmalife" not in st.session_state:
    st.session_state.pharmalife = Game()
game = st.session_state.pharmalife


def navigate(screen):
    if screen == "Journey":
        game.started = True
    game.screen = screen


def advance():
    if game.chapter == 0:
        if game.dialogue < len(DIALOGUE[0]) - 1:
            game.dialogue += 1
            return
        game.finish_chapter(0, "Childhood pharmacy visit completed.")
        game.visit(1)
    elif game.chapter == 1 and game.reserve_choice is not None:
        game.finish_chapter(1, "Healthcare budgeting lesson completed.")
        game.visit(2)
    elif game.chapter == 2 and game.stage == Stage.REIMBURSEMENT_RECEIVED:
        game.complete()
    elif game.chapter == 2 and game.stage == Stage.COMPLETED:
        navigate("Journal")


def header():
    columns = st.columns([3.6, .9, 1.15, 1.3, 1.18, 1.38, 2.05], vertical_alignment="center")
    with columns[0]:
        html(f'<div class="brand">{art("icons/logo", "", "brand-logo")}'
             '<div><b>Pharma<span>Life</span></b><small>Pharmacy simulation</small></div></div>')
    with columns[1]:
        html('<div class="hearts" aria-hidden="true">' + art("icons/heart") * 3 + '</div>')
    for column, screen, icon in zip(columns[2:6], ("Home", "Journey", "Journal", "Challenges"),
                                    ("🏠", "💊", "📖", "🏆")):
        column.button(screen, icon=icon, key="nav_" + screen, width="stretch",
                      type="primary" if game.screen == screen else "secondary",
                      on_click=navigate, args=(screen,))
    with columns[-1]:
        html(f'<div class="xp"><span>Level {1 + game.xp // 100}</span><span>{game.xp} / 300 XP</span></div>'
             f'<div class="xp-track" role="progressbar" aria-label="Experience" aria-valuemin="0" '
             f'aria-valuemax="300" aria-valuenow="{game.xp}"><i style="width:{game.xp / 3}%"></i></div>')


def home():
    left, right = st.columns([1, 2], vertical_alignment="center")
    with left:
        html(f'<div class="hero">{art("icons/home", css="icon")}{art("decor/spark", css="icon")}'
             '<h1>PharmaLife</h1><p>Follow Alex through three pharmacy visits. '
             'Read a prescription, plan a healthcare budget and see what a reimbursement changes.</p>'
             '<small>Fictional prescriptions and game funds for education. No medical advice.</small></div>')
        st.button("Continue Game" if game.started else "Start Game", type="primary", width="stretch",
                  on_click=navigate, args=("Journey",))
    with right:
        scene(2, home=True)


def request_analysis(demo=False):
    try:
        with st.spinner("Reading the fictional prescription…"):
            reading, source = analyse((ROOT / "data" / "prescription_adult.txt").read_text(encoding="utf-8"),
                                      demo=demo)
        game.analyse(reading, source)
        st.session_state.pop("analysis_error", None)
        st.rerun()
    except Exception:
        st.session_state.analysis_error = True


def adult_actions():
    if game.stage == Stage.NOT_ANALYSED:
        if st.button("Analyse prescription with AI", icon="🔎", type="primary", width="stretch"):
            request_analysis()
        st.button("Confirm payment", icon="🪙", disabled=True, width="stretch")
        st.button("Verify reimbursement on Kaspa", icon="↗️", disabled=True, width="stretch")
        if st.session_state.get("analysis_error"):
            st.error("AI analysis could not be completed. Retry or load the offline demo prescription.")
            if st.button("Load offline demo", width="stretch"):
                request_analysis(demo=True)
    elif game.stage == Stage.ANALYSED:
        if not game.amounts:
            with st.form("review"):
                st.markdown("**Review the extracted prescription**")
                edited = st.data_editor(
                    game.reading["medicines"], key="prescription_editor", width="stretch", height="auto",
                    column_config={
                        "name": st.column_config.TextColumn("Medication", required=True),
                        "quantity": st.column_config.NumberColumn("Quantity", min_value=1, max_value=100, step=1),
                        "unit_price": st.column_config.NumberColumn("Unit price (€)", min_value=0.01, step=0.01),
                        "reimbursement_rate": st.column_config.NumberColumn("Rate (0–1)", min_value=0.0,
                                                                            max_value=1.0, step=0.01),
                    },
                )
                if st.form_submit_button("Validate and calculate", type="primary", width="stretch"):
                    try:
                        medicines, game.amounts = calculate(edited, game.balance)
                        game.reading["medicines"] = medicines
                        st.rerun()
                    except ValueError as error:
                        st.error(str(error))
        else:
            affordable = game.amounts["total"] <= game.balance
            if not affordable:
                st.warning("Alex’s available balance cannot cover this upfront payment. Review the prescription.")
            pay_col, edit_col = st.columns([2, 1])
            if pay_col.button(f"Confirm payment · {euros(game.amounts['total'])}", type="primary",
                              width="stretch", disabled=not affordable):
                game.pay()
                st.rerun()
            if edit_col.button("Edit prescription", width="stretch"):
                game.amounts = {}
                st.rerun()
            st.button("Verify reimbursement on Kaspa", icon="↗️", disabled=True, width="stretch")
    elif game.stage == Stage.REIMBURSEMENT_PENDING:
        mode = kaspa_mode()
        label = "Simulate reimbursement verification"
        if mode == "Kaspa testnet":
            label = "Verify reimbursement on Kaspa"
            amount = f"{game.amounts['reimbursement'] / 100:.2f}"
            st.info(f"Start verification first. Once the watcher is listening, send {amount} test KAS "
                    "to the configured patient address during the verification window. "
                    "The game uses a fictional 1-to-1 mapping to its euro amounts.")
        elif mode == "Invalid testnet configuration":
            st.error("Set a testnet network and a testnet patient address before verifying.")
        else:
            st.info("Offline demo · Simulated verification credits fictional euros in this visit.")
        if st.button(label, icon="↗️", type="primary", width="stretch",
                     disabled=mode == "Invalid testnet configuration"):
            try:
                with st.spinner("Verification in progress…"):
                    proof = verify(game.amounts["reimbursement"])
                if proof.accepted:
                    game.receive(proof)
                else:
                    game.verification_status = {
                        "not found": "No matching transaction found. Start a new verification to retry.",
                        "invalid": "Transaction rejected · invalid reimbursement proof.",
                    }[proof.status]
            except ValueError:
                game.verification_status = "Transaction rejected · invalid or already used reimbursement."
            except Exception:
                game.verification_status = "Verification failed. Check the testnet connection and retry."
            st.rerun()
        if game.verification_status:
            st.warning(game.verification_status)
    else:
        st.success(f"{'Visit complete' if game.stage == Stage.COMPLETED else game.verification_status}. "
                   f"Final balance {euros(game.balance)} · Out-of-pocket cost "
                   f"{euros(game.amounts['remaining_to_pay'])}.")


def scene_dialogue():
    if game.chapter == 0:
        return DIALOGUE[0][game.dialogue]
    if game.chapter == 1:
        return DIALOGUE[1][game.dialogue]
    lines = {
        Stage.NOT_ANALYSED: ("Alex", f"I have {euros(game.balance)} for this visit. Can we check my prescription?"),
        Stage.ANALYSED: ("Pharmacist Rowan", "Check the reading against the prescription. Then we can work out what you pay today."),
        Stage.REIMBURSEMENT_PENDING: ("Alex", "I’ve paid at the counter. Let’s check whether my reimbursement has arrived."),
        Stage.REIMBURSEMENT_RECEIVED: ("Pharmacist Rowan", "The visit is settled. Check what the visit cost and how much Alex has left."),
        Stage.COMPLETED: ("Alex", "Now I know how much to keep available before my next visit."),
    }
    return lines[game.stage]


def choose_reserve(choice):
    game.reserve_choice = choice
    game.record("◈", "Budgeting decision · " + ("Set aside a healthcare reserve." if choice else
                                                "Kept funds in the everyday budget."))


def play():
    left, centre, right = st.columns([20, 52, 28])
    with left:
        journey(game)
    with centre:
        speaker, dialogue = scene_dialogue()
        with st.container(key="pharmacy_board"):
            scene(game.chapter, speaker, dialogue)
            with st.container(key="scene_actions"):
                if game.chapter == 1 and game.dialogue == 1:
                    if game.reserve_choice is None:
                        st.markdown("**What should Alex do with this month’s allowance?**")
                        choices = st.columns(2)
                        choices[0].button("Set aside a reserve", type="primary", width="stretch",
                                          on_click=choose_reserve, args=(True,))
                        choices[1].button("Keep it in everyday funds", width="stretch",
                                          on_click=choose_reserve, args=(False,))
                    elif game.reserve_choice:
                        st.success("A reserve makes it easier to cover a bill while you wait for money back.")
                    else:
                        st.info("A separate reserve can help keep money available for a pharmacy bill.")
                elif game.chapter == 2:
                    adult_actions()
    with right:
        dashboard(game, kaspa_mode(), ai_configured())

    previous, progress, next_step = st.columns([1.1, 2, 1.1])
    previous.button("← Previous visit", width="stretch", disabled=game.chapter == 0,
                    on_click=game.visit, args=(game.chapter - 1,))
    with progress:
        chapter_progress(game)
    if game.chapter == 1 and game.dialogue == 0:
        next_step.button("Continue →", type="primary", width="stretch", on_click=set_teen_dialogue)
    else:
        blocked = ((game.chapter == 1 and game.reserve_choice is None)
                   or (game.chapter == 2 and game.stage < Stage.REIMBURSEMENT_RECEIVED))
        label = "Open journal →" if game.stage == Stage.COMPLETED and game.chapter == 2 else "Continue →"
        next_step.button(label, type="primary", width="stretch", disabled=blocked, on_click=advance)


def set_teen_dialogue():
    game.dialogue = 1


def journal():
    st.title("Patient journal")
    events = "".join(
        f'<div class="journal"><span>{escape(icon)}</span><strong>{escape(message)}</strong>'
        f'<time>{when.astimezone(ZoneInfo("Europe/Paris")):%H:%M · %d %b}</time></div>'
        for when, icon, message in game.journal
    )
    panel("Alex’s visits", events or "Visit the pharmacy to add the first journal entry.")
    st.button("Return to journey", on_click=navigate, args=("Journey",))


def challenges():
    st.title("Challenges")
    for index, (title, task) in enumerate(zip(
        ("First pharmacy visit", "Plan ahead", "Settle the bill"),
        ("Learn why some bills are paid upfront.", "Make a healthcare budgeting decision.",
         "Review a prescription and settle the adult visit."),
    )):
        panel(title, f"<strong>{'✓ Completed' if index in game.completed else '○ Open'}</strong><p>{task}</p>")
    st.button("Return to journey", on_click=navigate, args=("Journey",))


header()
{"Home": home, "Journey": play, "Journal": journal, "Challenges": challenges}[game.screen]()
