"""Adult scene. Run: streamlit run ui/app.py"""
import asyncio
import os
import sys

import streamlit as st

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, ROOT)
from ai.calculations import compute  # noqa: E402
from ai.read_prescription import read_prescription  # noqa: E402

try:
    from dotenv import load_dotenv

    load_dotenv(os.path.join(ROOT, ".env"))
except ImportError:
    pass

st.title("💊 Kaspa Pharmacy Sim")
st.caption("Adult visit — Alex, 30, has 50 € available thanks to the reserve saved as a teenager.")

with open(os.path.join(ROOT, "data", "prescription_adult.txt"), encoding="utf-8") as f:
    prescription = f.read()

st.subheader("1. Read the prescription")
st.code(prescription)

if st.button("🤖 Let the AI read it"):
    st.session_state.reading = read_prescription(prescription)

if "reading" in st.session_state:
    reading = st.session_state.reading
    st.table(reading["medicines"])
    st.info(reading["explanation"])

    st.subheader("2. Validate the reading")
    if st.checkbox("I checked the AI's reading against the prescription"):
        r = compute(reading, 50.0)
        st.session_state.result = r
        c1, c2, c3 = st.columns(3)
        c1.metric("Total paid upfront", f"{r['total']} €")
        c2.metric("Expected reimbursement", f"{r['reimbursement']} €")
        c3.metric("Remaining to pay", f"{r['remaining_to_pay']} €")
        st.metric("Balance after paying", f"{r['balance_after_payment']} €", f"-{r['total']} €")

        st.subheader("3. Reimbursement on Kaspa")
        if st.button("⏳ Wait for the reimbursement"):
            from kaspa_link.watch_payment import wait_for_reimbursement

            with st.spinner("Watching Kaspa testnet..."):
                res = asyncio.run(wait_for_reimbursement(r["reimbursement"]))
            if res["received"]:
                st.success("✅ Reimbursement received")
                st.metric("New balance", f"{r['balance_after_reimbursement']} €", f"+{r['reimbursement']} €")
                st.write("Transaction ID:", res["tx_id"])
            else:
                st.error("No matching reimbursement found (amount or recipient).")
