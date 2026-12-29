import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PHOTO_DIR = ROOT / "photos"
CAMERA_INDEX = int(os.getenv("BOOTH_CAMERA", "0"))
FLIP_CAMERA = os.getenv("BOOTH_FLIP_CAMERA", "1") == "1"
PRINTER = os.getenv("BOOTH_PRINTER", "")
WIDTH_IN = float(os.getenv("BOOTH_WIDTH", "2"))
HEIGHT_IN = float(os.getenv("BOOTH_HEIGHT", "6"))
DPI = 300
# Set to True to test without a printer using Razorpay Test Mode.
SIMULATE_PRINT = True
EVENT = os.getenv("BOOTH_EVENT", "Ahouba TechFest")
EVENT_DATE = os.getenv("BOOTH_DATE", "2026")
COUNTDOWN = max(1, int(os.getenv("BOOTH_COUNTDOWN", "3")))
RESET_SECONDS = 120
DOWNLOAD_DIR = ROOT / "downloads"
DOWNLOAD_HOURS = 6
DOWNLOAD_PORT = int(os.getenv("BOOTH_DOWNLOAD_PORT", "5001"))
# Optional LAN URL override, for example http://192.168.1.20:5001
DOWNLOAD_BASE_URL = os.getenv("BOOTH_DOWNLOAD_BASE_URL", "")
RETENTION_HOURS = 1
