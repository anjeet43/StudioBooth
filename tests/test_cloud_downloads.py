import json
import unittest
from unittest.mock import patch
from PIL import Image
from booth import cloud_downloads


class CloudDownloadTests(unittest.TestCase):
    def test_publish_records_expiry_uploads_and_signs(self):
        calls = []
        def request(method, endpoint, data=None, content_type="application/json"):
            calls.append((method, endpoint, data, content_type))
            if "/object/sign/" in endpoint:
                return b'{"signedURL":"/object/sign/booth-photos/photo.png?token=example"}'
            return b""
        with patch.object(cloud_downloads, "settings", return_value=(
            "https://example.supabase.co", "example", "booth-photos")), \
             patch.object(cloud_downloads, "request", side_effect=request):
            url = cloud_downloads.publish(Image.new("RGB", (600, 1800)))
        self.assertTrue(url.startswith("https://example.supabase.co/storage/v1/object/sign/"))
        self.assertIn("download=Ahouba-photo-strip.png", url)
        self.assertEqual(calls[0][1], "/rest/v1/booth_download_expirations")
        self.assertEqual(calls[1][3], "image/png")
        self.assertEqual(json.loads(calls[2][2])["expiresIn"], 21600)

    def test_missing_configuration_does_not_publish(self):
        with patch.object(cloud_downloads, "settings", return_value=("", "", "booth-photos")):
            self.assertFalse(cloud_downloads.configured())
            with self.assertRaises(cloud_downloads.CloudError):
                cloud_downloads.publish(Image.new("RGB", (10, 10)))
