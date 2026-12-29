import io
import unittest
from unittest.mock import patch
from PIL import Image
import numpy as np
import app
import config
from booth.imaging import FILTERS, grade, compose


class BoothTests(unittest.TestCase):
    def setUp(self):
        self.client = app.app.test_client()
        self.image = Image.fromarray(np.random.default_rng(3).integers(0, 256, (480, 640, 3), dtype=np.uint8))

    def test_filters_preserve_original(self):
        before = self.image.tobytes()
        for name in FILTERS:
            result = grade(self.image, name)
            self.assertEqual(result.size, self.image.size)
        self.assertEqual(before, self.image.tobytes())
        with self.assertRaises(ValueError):
            grade(self.image, "invalid")

    def test_print_dimensions(self):
        strip = compose([self.image]*3, "Retro Film", config)
        self.assertEqual(strip.size, (round(config.WIDTH_IN*300), round(config.HEIGHT_IN*300)))
        buf = io.BytesIO()
        strip.save(buf, "PNG", dpi=(300, 300))
        buf.seek(0)
        self.assertAlmostEqual(Image.open(buf).info["dpi"][0], 300, places=1)

    @patch.object(app.config, "SIMULATE_PRINT", False)
    def test_session_and_preview(self):
        key = self.client.post("/api/session").json["id"]
        base = "/api/session/" + key
        self.assertEqual(self.client.post(base+"/layout", json={"count": 3}).status_code, 200)
        with patch.object(app.camera, "snapshot", return_value=np.asarray(self.image)[:, :, ::-1].copy()):
            for _ in range(3):
                self.assertEqual(self.client.post(base+"/capture").status_code, 200)
            self.assertEqual(self.client.post(base+"/capture").status_code, 400)
        original_size = app.sessions[key]["photos"][0].size
        for name in FILTERS:
            self.assertEqual(self.client.get(base+"/photo/0", query_string={"filter": name}).status_code, 200)
        self.assertEqual(app.sessions[key]["photos"][0].size, original_size)
        self.assertEqual(self.client.get(base+"/strip?filter=Warm").status_code, 200)
        with patch.object(app.payments, "configured", return_value=True), \
             patch.object(app.payments, "create_order", return_value="order_test"), \
             patch.object(app.payments, "is_captured", return_value=True), \
             patch.object(app, "ledger") as ledger, \
             patch.object(app, "print_file", return_value="test-job"):
            ledger.pending_images.return_value = set()
            self.assertEqual(self.client.post(base+"/print").status_code, 402)
            self.assertEqual(self.client.post(base+"/payment").status_code, 200)
            self.assertEqual(self.client.post(base+"/print").status_code, 200)
            self.assertEqual(self.client.post(base+"/print").status_code, 409)
        (config.PHOTO_DIR / (key+".png")).unlink(missing_ok=True)
        self.client.delete(base)


if __name__ == "__main__":
    unittest.main()

class ThemeTests(unittest.TestCase):
    def test_theme_previews_and_idempotent_capture(self):
        client = app.app.test_client()
        for theme in app.themes.THEMES:
            for count in (3, 4):
                response = client.get(f"/api/theme/{theme}/preview/{count}")
                self.assertEqual(response.status_code, 200)
                self.assertEqual(Image.open(io.BytesIO(response.data)).size, (600, 1800))
        key = client.post("/api/session").json["id"]
        base = "/api/session/" + key
        self.assertEqual(client.post(base+"/layout", json={"count": 4, "theme": "maroon-bookmark"}).status_code, 200)
        frame = np.zeros((480, 640, 3), dtype=np.uint8)
        with patch.object(app.camera, "snapshot", return_value=frame):
            for index in range(4):
                for _ in range(2):
                    self.assertEqual(client.post(base+"/capture", json={"index": index}).json["index"], index)
        self.assertEqual(len(app.sessions[key]["photos"]), 4)
        self.assertEqual(client.get(base+"/strip?filter=Original").status_code, 200)
        client.delete(base)

class SuppliedDesignTests(unittest.TestCase):
    def test_all_designs_render_both_counts(self):
        frame = Image.new("RGB", (640, 480), "#348b91")
        for theme in app.themes.THEMES:
            for count in (3, 4):
                with self.subTest(theme=theme, count=count):
                    strip = app.themes.compose_supplied([frame] * count, theme)
                    self.assertEqual(strip.size, (600, 1800))

    def test_camera_does_not_start_on_status_and_stops_after_capture(self):
        client = app.app.test_client()
        key = client.post("/api/session").json["id"]
        base = "/api/session/" + key
        client.post(base + "/layout", json={"count": 3, "theme": "receipt"})
        frame = np.zeros((480, 640, 3), dtype=np.uint8)
        with patch.object(app.camera, "start") as start, patch.object(app.camera, "close") as close, patch.object(app.camera, "snapshot", return_value=frame):
            client.get("/api/camera/status")
            start.assert_not_called()
            client.post(base + "/camera/start")
            start.assert_called_once()
            for index in range(3):
                client.post(base + "/capture", json={"index": index})
            close.assert_called_once()
        client.delete(base)
