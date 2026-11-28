"""Regression checks for the playable flow and integration boundaries."""
import json
import os
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from streamlit.testing.v1 import AppTest

from ui.game_state import Game, Stage
from ui.integrations import Proof, analyse, calculate, verify

APP = Path(__file__).resolve().parents[1] / "app.py"
PRESCRIPTION = (APP.parents[1] / "data" / "prescription_adult.txt").read_text(encoding="utf-8")


def pending():
    game = Game()
    reading, source = analyse(PRESCRIPTION, demo=True)
    game.analyse(reading, source)
    _, game.amounts = calculate(reading["medicines"], game.balance)
    game.pay()
    return game


class Accounting(unittest.TestCase):
    def test_payment_and_credit_are_single_use(self):
        game = pending()
        self.assertEqual(game.balance, 1000)
        with self.assertRaises(ValueError):
            game.pay()
        with self.assertRaises(ValueError):
            game.receive(Proof("invalid"))
        self.assertEqual(game.balance, 1000)
        proof = Proof("verified", "demo:adult-visit", 2500, demo=True)
        game.processed_ids.add(proof.reference)
        with self.assertRaises(ValueError):
            game.receive(proof)
        game.processed_ids.clear()
        game.receive(proof)
        self.assertEqual(game.balance, 3500)
        self.assertIsNone(game.tx_id)
        with self.assertRaises(ValueError):
            game.receive(proof)
        game.complete()
        self.assertEqual(game.stage, Stage.COMPLETED)

    def test_insufficient_balance(self):
        game = Game(balance=3900)
        reading, source = analyse(PRESCRIPTION, demo=True)
        game.analyse(reading, source)
        _, game.amounts = calculate(reading["medicines"], game.balance)
        with self.assertRaises(ValueError):
            game.pay()
        self.assertEqual(game.balance, 3900)
        self.assertEqual(game.stage, Stage.ANALYSED)

    def test_exact_rounding(self):
        item = {"name": "Fixture", "quantity": 1, "unit_price": 0.01, "reimbursement_rate": 0.5}
        _, result = calculate([item], 5000)
        self.assertEqual(result["reimbursement"], 1)

    @patch.dict(os.environ, {"PATIENT_ADDRESS": "kaspatest:fixture"})
    @patch("ui.integrations.kaspa_mode", return_value="Kaspa testnet")
    @patch("ui.integrations.confirm_network", new_callable=AsyncMock, return_value=True)
    @patch("kaspa_link.watch_payment.wait_for_reimbursement", new_callable=AsyncMock)
    def test_watcher_result_validated(self, watcher, network, _mode):
        receipt = {"received": True, "tx_id": "a" * 64, "amount_kas": 25,
                   "recipient": "kaspatest:fixture"}
        for changes, status in [
            ({"recipient": "kaspatest:another"}, "invalid"),
            ({"amount_kas": 24}, "invalid"),
            ({"tx_id": "broken"}, "invalid"),
            ({"received": False}, "not found"),
            ({}, "verified"),
        ]:
            watcher.return_value = {**receipt, **changes}
            self.assertEqual(verify(2500).status, status)
        network.return_value = False
        self.assertEqual(verify(2500).status, "invalid")


class TeamModules(unittest.TestCase):
    @patch.dict(os.environ, {"LLM_API_KEY": ""})
    def test_public_offline_parser_reads_updated_input(self):
        reading, source = analyse(PRESCRIPTION.replace("2 tubes", "3 tubes"))
        self.assertEqual(source, "Offline demo")
        self.assertIn("local demo mode", reading["explanation"])
        self.assertEqual(reading["medicines"][1]["quantity"], 3)
        _, amounts = calculate(reading["medicines"], 6000)
        self.assertEqual((amounts["total"], amounts["reimbursement"]), (5500, 3250))

    @patch.dict(os.environ, {"LLM_API_KEY": "fixture-key", "LLM_MODEL": "fixture-model"})
    @patch("openai.OpenAI")
    def test_configured_reader_propagates_correctable_extraction(self, client):
        response = client.return_value.chat.completions.create.return_value
        response.choices = [unittest.mock.Mock()]
        response.choices[0].message.content = json.dumps({
            "medicines": [{"name": "Fixture", "quantity": 1, "unit_price": 20, "reimbursement_rate": 0.5}],
            "explanation": "Fixture explanation from the team reader.",
        })
        reading, source = analyse(PRESCRIPTION)
        self.assertEqual(source, "AI extraction")
        self.assertEqual(reading["explanation"], "Fixture explanation from the team reader.")
        reading["medicines"][0]["quantity"] = 2
        _, amounts = calculate(reading["medicines"], 5000)
        self.assertEqual((amounts["total"], amounts["reimbursement"]), (4000, 2000))

    @patch.dict(os.environ, {"KASPA_NETWORK": "testnet-10", "PATIENT_ADDRESS": "kaspatest:fixture"})
    @patch("ui.integrations.kaspa_mode", return_value="Kaspa testnet")
    @patch("kaspa_link.watch_payment._client")
    def test_real_watcher_on_stub_rpc(self, rpc, _mode):
        client = rpc.return_value
        client.connect = AsyncMock()
        client.disconnect = AsyncMock()
        client.get_server_info = AsyncMock(return_value={"networkId": "testnet-10"})
        client.get_utxos_by_addresses = AsyncMock(side_effect=[
            {"entries": []},
            {"entries": [{"address": "kaspatest:fixture", "outpoint": {"transactionId": "b" * 64, "index": 0},
                          "utxoEntry": {"amount": 2_500_000_000}}]},
        ])
        proof = verify(2500)
        self.assertTrue(proof.accepted)
        self.assertEqual(proof.reference, "b" * 64)


class StreamlitFlow(unittest.TestCase):
    def click(self, label):
        next(button for button in self.app.button if button.label == label).click().run()
        self.assertFalse(self.app.exception)

    @patch("ui.integrations.kaspa_mode", return_value="Offline demo")
    @patch("ui.integrations.analyse", wraps=analyse)
    @patch("ui.integrations.verify", wraps=verify)
    def test_full_journey_with_errors_and_rerun(self, verification, extraction, _mode):
        self.app = AppTest.from_file(str(APP)).run()
        self.assertFalse(self.app.exception)
        self.click("Start Game")
        for _ in range(4):
            self.click("Continue →")
        self.click("Set aside a reserve")
        self.click("Continue →")
        game = self.app.session_state["pharmalife"]
        self.assertEqual((game.chapter, game.balance), (2, 5000))
        extraction.side_effect = RuntimeError("fixture secret")
        self.click("Analyse prescription with AI")
        self.assertEqual(game.stage, Stage.NOT_ANALYSED)
        self.assertIn("could not be completed", self.app.error[0].value)
        self.assertNotIn("fixture secret", self.app.error[0].value)
        extraction.side_effect = None
        self.click("Load offline demo")
        self.click("Validate and calculate")
        self.click("Confirm payment · €40.00")
        self.assertEqual(game.balance, 1000)
        self.app.run()
        self.assertEqual(game.balance, 1000)
        verification.return_value = Proof("invalid")
        self.click("Simulate reimbursement verification")
        self.assertEqual(game.stage, Stage.REIMBURSEMENT_PENDING)
        self.assertEqual(game.balance, 1000)
        self.assertIn("Transaction rejected", self.app.warning[0].value)
        verification.side_effect = lambda amount: verify(amount)
        self.click("Simulate reimbursement verification")
        self.assertEqual(game.balance, 3500)
        self.click("Continue →")
        self.click("Open journal →")
        self.assertEqual(game.stage, Stage.COMPLETED)
        self.assertEqual(game.completed, {0, 1, 2})
        self.assertTrue(any("+€25.00" in message for _, _, message in game.journal))


if __name__ == "__main__":
    unittest.main()
