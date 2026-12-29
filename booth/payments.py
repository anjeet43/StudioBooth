"""Razorpay order and payment status integration."""
from contextlib import contextmanager
import base64
import json
import os
import sqlite3
import urllib.error
import urllib.request
from pathlib import Path

try:
    import razorpay_config
except ImportError:
    razorpay_config = None

PRICES_PAISE = {1: 10000, 2: 15000, 3: 20000}
PRICE_PAISE = PRICES_PAISE[1]
CURRENCY = "INR"


class PaymentError(Exception):
    pass


def credentials():
    key = os.getenv("RAZORPAY_KEY_ID") or getattr(razorpay_config, "RAZORPAY_KEY_ID", "")
    secret = os.getenv("RAZORPAY_KEY_SECRET") or getattr(razorpay_config, "RAZORPAY_KEY_SECRET", "")
    return key, secret


def configured():
    return all(credentials())


def request_api(method, path, body=None):
    if not configured():
        raise PaymentError("Razorpay is not configured. Ask the booth operator.")
    key, secret = credentials()
    auth = (key + ":" + secret).encode()
    headers = {"Authorization": "Basic " + base64.b64encode(auth).decode(),
               "Content-Type": "application/json"}
    req = urllib.request.Request("https://api.razorpay.com/v1/" + path,
        data=json.dumps(body).encode() if body is not None else None,
        headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=15) as response:
            return json.load(response)
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        raise PaymentError("Razorpay is unavailable. Please try again or ask the operator.") from exc


def create_order(session_id, copies=1):
    amount = PRICES_PAISE[copies]
    order = request_api("POST", "orders", {
        "amount": amount, "currency": CURRENCY, "receipt": session_id,
    })
    if not order.get("id") or order.get("amount") != amount or order.get("currency") != CURRENCY:
        raise PaymentError("Razorpay returned an unexpected order.")
    return order["id"]


def payment_state(order_id, copies=1):
    # Read the provider's records for the order stored by this booth.
    result = request_api("GET", f"orders/{order_id}/payments")
    matching = [p for p in result.get("items", []) if p.get("order_id") == order_id
                and p.get("amount") == PRICES_PAISE[copies] and p.get("currency") == CURRENCY]
    if any(p.get("status") == "captured" and p.get("amount_refunded", 0) == 0 for p in matching):
        return "captured"
    if any(p.get("status") == "authorized" for p in matching):
        return "pending"
    return "unpaid"


def is_captured(order_id, copies=1):
    return payment_state(order_id, copies) == "captured"


def checkout_key():
    return credentials()[0]


class Ledger:
    """Local record for operator reconciliation if the app stops mid-session."""
    def __init__(self, path):
        self.path = Path(path)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path)
        db.execute("""CREATE TABLE IF NOT EXISTS orders (
            session_id TEXT PRIMARY KEY, order_id TEXT UNIQUE NOT NULL,
            image_path TEXT NOT NULL, state TEXT NOT NULL)""")
        columns = {row[1] for row in db.execute("PRAGMA table_info(orders)")}
        if "copies" not in columns:
            db.execute("ALTER TABLE orders ADD COLUMN copies INTEGER NOT NULL DEFAULT 1")
        if "amount" not in columns:
            db.execute("ALTER TABLE orders ADD COLUMN amount INTEGER NOT NULL DEFAULT 10000")
        try:
            with db:
                yield db
        finally:
            db.close()

    def record(self, session_id, order_id, image_path, copies=1):
        with self.connect() as db:
            db.execute("INSERT INTO orders (session_id, order_id, image_path, state, copies, amount) VALUES (?, ?, ?, ?, ?, ?)",
                       (session_id, order_id, str(image_path), "created", copies, PRICES_PAISE[copies]))

    def state(self, session_id, state):
        with self.connect() as db:
            db.execute("UPDATE orders SET state = ? WHERE session_id = ?", (state, session_id))

    def pending_images(self):
        if not self.path.exists():
            return set()
        with self.connect() as db:
            return {Path(row[0]) for row in db.execute(
                "SELECT image_path FROM orders WHERE state NOT IN ('submitted', 'simulated')")}
