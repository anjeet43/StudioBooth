import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
import base64
import io
import cv2
import numpy as np
from PIL import Image
from booth.downloads import DownloadStore, qr_data_uri


class DownloadTests(unittest.TestCase):
    def test_six_hour_expiry_and_cleanup(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = DownloadStore(tmp, hours=6)
            with patch("booth.downloads.time.time", return_value=1000):
                token = store.save(Image.new("RGB", (20, 30)))
                self.assertTrue(store.lookup(token).is_file())
            with patch("booth.downloads.time.time", return_value=1000 + 6 * 3600 + 1):
                self.assertIsNone(store.lookup(token))
                store.cleanup()
            self.assertFalse((Path(tmp) / (token + ".png")).exists())

    def test_qr_encodes_download_url(self):
        url = "http://192.168.1.20:5001/d/abcdefghijklmnopqrstuvwxyzABCDEF"
        uri = qr_data_uri(url)
        image = Image.open(io.BytesIO(base64.b64decode(uri.split(",")[1])))
        decoded, _, _ = cv2.QRCodeDetector().detectAndDecode(np.asarray(image))
        self.assertEqual(decoded, url)
