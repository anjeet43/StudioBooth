import unittest
from unittest.mock import patch
from PIL import Image
import app
from booth import payments
from booth.printing import print_file


class CopyPricingTests(unittest.TestCase):
    def test_order_amounts_and_matching_payments(self):
        for copies, amount in ((1, 10000), (2, 15000), (3, 20000)):
            with self.subTest(copies=copies):
                with patch.object(payments, "request_api", return_value={
                    "id": "order_test", "amount": amount, "currency": "INR"
                }) as api:
                    payments.create_order("session", copies)
                    self.assertEqual(api.call_args.args[2]["amount"], amount)
                with patch.object(payments, "request_api", return_value={"items": [{
                    "order_id": "order_test", "amount": amount, "currency": "INR",
                    "status": "captured"
                }]}):
                    self.assertTrue(payments.is_captured("order_test", copies))
                    self.assertFalse(payments.is_captured("order_test", copies % 3 + 1))

    @patch.object(app.config, "SIMULATE_PRINT", False)
    def test_quantity_fixed_after_order_and_sent_to_printer(self):
        client = app.app.test_client()
        key = client.post("/api/session").json["id"]
        base = "/api/session/" + key
        app.sessions[key].update(count=3, photos=[Image.new("RGB", (640, 480))]*3)
        with patch.object(payments, "configured", return_value=True), \
             patch.object(payments, "create_order", return_value="order_test") as order, \
             patch.object(payments, "is_captured", return_value=True), \
             patch.object(app, "ledger"), patch.object(app, "print_file") as printer:
            result = client.post(base + "/payment", json={"copies": 2})
            self.assertEqual(result.json["amount"], 15000)
            order.assert_called_once_with(key, 2)
            self.assertEqual(client.post(base + "/payment", json={"copies": 3}).status_code, 409)
            printer.return_value = "job"
            self.assertEqual(client.post(base + "/print").status_code, 200)
            self.assertEqual(printer.call_args.kwargs["copies"], 2)
        (app.config.PHOTO_DIR / (key + ".png")).unlink(missing_ok=True)
        client.delete(base)

    def test_cups_copy_count(self):
        with patch("booth.printing.subprocess.run") as run:
            print_file("strip.png", copies=3)
            self.assertEqual(run.call_args.args[0][:3], ["lp", "-n", "3"])
            with self.assertRaises(ValueError):
                print_file("strip.png", copies=4)
