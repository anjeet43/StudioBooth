import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from booth import payments
import app


class PaymentTests(unittest.TestCase):
    def test_captured_status_requires_matching_order_and_amount(self):
        with patch.object(payments, "request_api", return_value={"items": [
            {"order_id": "order_other", "amount": 10000, "currency": "INR", "status": "captured"},
            {"order_id": "order_test", "amount": 10000, "currency": "INR", "status": "authorized"},
        ]}):
            self.assertFalse(payments.is_captured("order_test"))
        with patch.object(payments, "request_api", return_value={"items": [
            {"order_id": "order_test", "amount": 10000, "currency": "INR", "status": "captured"},
        ]}):
            self.assertTrue(payments.is_captured("order_test"))

    def test_ledger_preserves_unsubmitted_images(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger = payments.Ledger(Path(tmp) / "ledger.sqlite3")
            image = Path(tmp) / "strip.png"
            ledger.record("session", "order_test", image)
            self.assertIn(image, ledger.pending_images())
            ledger.state("session", "submitted")
            self.assertNotIn(image, ledger.pending_images())

    @patch.object(app.config, "SIMULATE_PRINT", False)
    def test_unpaid_never_prints_and_failed_print_can_retry(self):
        client = app.app.test_client()
        key = client.post("/api/session").json["id"]
        base = "/api/session/" + key
        with app.lock:
            app.sessions[key].update(count=3, photos=[app.Image.new("RGB", (640,480))]*3)
        with patch.object(payments, "configured", return_value=True), \
             patch.object(payments, "create_order", return_value="order_test"), \
             patch.object(app, "ledger"), patch.object(app, "print_file") as printer:
            self.assertEqual(client.post(base+"/payment").status_code, 200)
            with patch.object(payments, "is_captured", return_value=False):
                self.assertEqual(client.post(base+"/print").status_code, 402)
                printer.assert_not_called()
            with patch.object(payments, "is_captured", return_value=True):
                printer.side_effect = FileNotFoundError()
                self.assertEqual(client.post(base+"/print").status_code, 503)
                printer.side_effect = None
                printer.return_value = "job"
                self.assertEqual(client.post(base+"/print").status_code, 200)
                self.assertEqual(client.post(base+"/print").status_code, 409)
        (app.config.PHOTO_DIR / (key+".png")).unlink(missing_ok=True)
        client.delete(base)
