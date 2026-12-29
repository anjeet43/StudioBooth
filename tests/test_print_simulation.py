import unittest
from unittest.mock import patch
from PIL import Image
import app
from booth import payments


class SimulationTests(unittest.TestCase):
    def test_test_mode_simulates_without_printer(self):
        client = app.app.test_client()
        key = client.post("/api/session").json["id"]
        base = "/api/session/" + key
        app.sessions[key].update(count=3, photos=[Image.new("RGB", (640, 480))]*3)
        with patch.object(app.config, "SIMULATE_PRINT", True), \
             patch.object(payments, "checkout_key", return_value="rzp_test_example"), \
             patch.object(payments, "configured", return_value=True), \
             patch.object(payments, "create_order", return_value="order_test"), \
             patch.object(payments, "is_captured", return_value=True), \
             patch.object(app, "ledger"), patch.object(app, "print_file") as printer:
            self.assertEqual(client.post(base + "/payment").status_code, 200)
            self.assertTrue(client.post(base + "/print").json["simulated"])
            printer.assert_not_called()
        (app.config.PHOTO_DIR / (key + ".png")).unlink(missing_ok=True)
        client.delete(base)
