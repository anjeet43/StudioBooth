import io
import threading
import time
import uuid
from pathlib import Path

import cv2
from flask import Flask, Response, jsonify, render_template, request, send_file
from PIL import Image
import config
from booth.camera import Camera
from booth.imaging import FILTERS, grade
from booth.printing import print_file
from booth import supplied as themes
from booth import payments
from booth import downloads

app = Flask(__name__)
camera = Camera(config.CAMERA_INDEX, flip_horizontal=config.FLIP_CAMERA)
sessions = {}
camera_owner = None
camera_watchdog = None
lock = threading.RLock()
config.PHOTO_DIR.mkdir(exist_ok=True)
ledger = payments.Ledger(config.PHOTO_DIR / "payments.sqlite3")
download_store = downloads.DownloadStore(config.DOWNLOAD_DIR, config.DOWNLOAD_HOURS)



def jpeg(image):
    buf = io.BytesIO()
    image.save(buf, "JPEG", quality=94, subsampling=0)
    return buf.getvalue()


def cleanup():
    cutoff = time.time() - config.RETENTION_HOURS * 3600
    with lock:
        for key in list(sessions):
            if sessions[key]["created"] < cutoff:
                del sessions[key]
        protected = ledger.pending_images()
        for path in config.PHOTO_DIR.glob("*.png"):
            if path not in protected and path.stat().st_mtime < cutoff:
                path.unlink(missing_ok=True)


@app.get("/")
def home():
    return render_template("index.html")


@app.get("/api/config")
def settings():
    return jsonify(event=config.EVENT, filters=FILTERS, countdown=config.COUNTDOWN,
                   reset=config.RESET_SECONDS, pose_delay=3, simulate_print=config.SIMULATE_PRINT,
                   prices=payments.PRICES_PAISE, themes=[dict(id=k, label=v["label"]) for k,v in themes.THEMES.items()])


@app.post("/api/session")
def new_session():
    cleanup()
    key = uuid.uuid4().hex
    with lock:
        sessions[key] = dict(created=time.time(), photos=[], count=0, printed=False, theme="cream-maroon")
    return jsonify(id=key)


@app.post("/api/session/<key>/layout")
def layout(key):
    data = request.get_json(silent=True) or {}
    count = data.get("count")
    theme = data.get("theme", "cream-maroon")
    with lock:
        s = sessions.get(key)
        if not s or count not in (3, 4) or theme not in themes.THEMES or s["photos"]:
            return jsonify(error="Invalid session or layout"), 400
        s["count"] = count
        s["theme"] = theme
    return jsonify(ok=True)


@app.get("/api/camera/status")
def camera_status():
    return jsonify(ready=camera.snapshot() is not None)


@app.post("/api/session/<key>/camera/start")
def start_camera(key):
    global camera_owner
    with lock:
        if key not in sessions:
            return jsonify(error="Session unavailable"), 404
        if camera_owner not in (None, key):
            return jsonify(error="Camera is in use"), 409
        camera_owner = key
        camera.start()
        touch_camera(key)
    return jsonify(ok=True)


@app.post("/api/session/<key>/camera/stop")
def stop_camera(key):
    release_camera(key)
    return jsonify(ok=True)


def touch_camera(key):
    global camera_watchdog
    with lock:
        if camera_owner != key:
            return
        if camera_watchdog:
            camera_watchdog.cancel()
        camera_watchdog = threading.Timer(45, release_camera, args=(key,))
        camera_watchdog.daemon = True
        camera_watchdog.start()


def release_camera(key):
    global camera_owner, camera_watchdog
    with lock:
        if camera_owner == key:
            if camera_watchdog:
                camera_watchdog.cancel()
                camera_watchdog = None
            camera.close()
            camera_owner = None


@app.get("/stream")
def stream():
    def frames():
        while not camera.stop_event.is_set():
            frame = camera.snapshot()
            if frame is None:
                time.sleep(.25)
                continue
            ok, data = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 78])
            if ok:
                yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + data.tobytes() + b"\r\n"
            time.sleep(.06)
    return Response(frames(), mimetype="multipart/x-mixed-replace; boundary=frame")


@app.post("/api/session/<key>/capture")
def capture(key):
    index = (request.get_json(silent=True) or {}).get("index")
    with lock:
        s = sessions.get(key)
        if s and isinstance(index, int) and 0 <= index < len(s["photos"]):
            return jsonify(index=index)
    frame = camera.snapshot()
    if frame is None:
        return jsonify(error="Camera unavailable. Check the connection and camera permission."), 503
    image = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    with lock:
        s = sessions.get(key)
        if not s or not s["count"] or len(s["photos"]) >= s["count"] or (index is not None and index != len(s["photos"])):
            return jsonify(error="Session cannot capture"), 400
        s["photos"].append(image)
        saved_index = len(s["photos"])-1
        complete = len(s["photos"]) == s["count"]
    if complete:
        release_camera(key)
    else:
        touch_camera(key)
    return jsonify(index=saved_index)


@app.get("/api/session/<key>/photo/<int:index>")
def photo(key, index):
    with lock:
        s = sessions.get(key)
        if not s or index >= len(s["photos"]):
            return jsonify(error="Photo unavailable"), 404
        image = s["photos"][index]
    name = request.args.get("filter", "Original")
    if name not in FILTERS:
        return jsonify(error="Unknown filter"), 400
    image = image.copy()
    image.thumbnail((480, 480))
    return Response(jpeg(grade(image, name)), mimetype="image/jpeg")


def render_strip(key, name):
    with lock:
        s = sessions.get(key)
        if not s or not s["count"] or len(s["photos"]) != s["count"] or name not in FILTERS:
            raise ValueError("Complete the session and choose a valid filter")
        if "renders" not in s:
            s["renders"] = {}
        if name not in s["renders"]:
            s["renders"][name] = themes.compose_supplied(s["photos"], s["theme"], name)
        return s["renders"][name].copy()


@app.get("/api/theme/<theme>/preview/<int:count>")
def theme_preview(theme, count):
    if theme not in themes.THEMES or count not in (3, 4):
        return jsonify(error="Invalid theme or layout"), 400
    path = themes.DIRECTORY / f"{theme}-{count}-preview.jpg"
    return Response(path.read_bytes(), mimetype="image/jpeg")


@app.get("/api/session/<key>/strip")
def strip(key):
    try:
        image = render_strip(key, request.args.get("filter", "Original"))
        return Response(jpeg(image), mimetype="image/jpeg")
    except ValueError as exc:
        return jsonify(error=str(exc)), 400


@app.post("/api/session/<key>/payment")
def start_payment(key):
    copies = (request.get_json(silent=True) or {}).get("copies", 1)
    if type(copies) is not int or copies not in payments.PRICES_PAISE:
        return jsonify(error="Choose one, two or three copies."), 400
    with lock:
        s = sessions.get(key)
        if not s or s["printed"]:
            return jsonify(error="Session unavailable or already printed"), 409
        if s.get("order_id") and s.get("copies") != copies:
            return jsonify(error="This order already has a fixed copy count. Check the existing payment."), 409
        if not payments.configured():
            return jsonify(error="Razorpay is not configured. Ask the booth operator."), 503
        if config.SIMULATE_PRINT and not payments.checkout_key().startswith("rzp_test_"):
            return jsonify(error="Print simulation requires Razorpay Test Mode keys."), 400
        try:
            image = render_strip(key, "Original")
            path = config.PHOTO_DIR / (key + ".png")
            if not s.get("order_id"):
                image.save(path, dpi=(config.DPI, config.DPI))
                order_id = payments.create_order(key, copies)
                ledger.record(key, order_id, path, copies)
                s["order_id"] = order_id
                s["copies"] = copies
                s["print_state"] = "created"
            return jsonify(key_id=payments.checkout_key(), order_id=s["order_id"],
                           amount=payments.PRICES_PAISE[s["copies"]], currency=payments.CURRENCY, copies=s["copies"])
        except ValueError as exc:
            return jsonify(error=str(exc)), 400
        except payments.PaymentError as exc:
            return jsonify(error=str(exc)), 503


@app.get("/api/session/<key>/payment/status")
def payment_status(key):
    with lock:
        s = sessions.get(key)
        if not s or not s.get("order_id"):
            return jsonify(error="Payment order unavailable"), 404
        try:
            state = payments.payment_state(s["order_id"], s["copies"])
            paid = state == "captured"
            if paid and s.get("print_state") == "created":
                s["print_state"] = "paid"
                ledger.state(key, "paid")
            return jsonify(paid=paid, pending=state == "pending", printed=s["printed"])
        except payments.PaymentError as exc:
            return jsonify(error=str(exc)), 503


@app.post("/api/session/<key>/print")
def print_session(key):
    with lock:
        s = sessions.get(key)
        if not s or s["printed"] or s.get("print_state") in ("submitting", "review"):
            return jsonify(error="Session unavailable or print already submitted. Ask the operator if unsure."), 409
        if not s.get("order_id"):
            return jsonify(error="Payment is required before printing."), 402
        try:
            if not payments.is_captured(s["order_id"], s["copies"]):
                return jsonify(error="Payment has not been captured yet."), 402
            s["print_state"] = "paid"
            ledger.state(key, "paid")
            path = config.PHOTO_DIR / (key + ".png")
            if config.SIMULATE_PRINT and not payments.checkout_key().startswith("rzp_test_"):
                return jsonify(error="Print simulation requires Razorpay Test Mode keys."), 400
            if config.SIMULATE_PRINT:
                s["printed"] = True
                s["print_state"] = "simulated"
                ledger.state(key, "simulated")
                result = {"simulated": True}
            else:
                s["print_state"] = "submitting"
                ledger.state(key, "submitting")
                job = print_file(path, copies=s["copies"])
                s["printed"] = True
                s["print_state"] = "submitted"
                ledger.state(key, "submitted")
                result = {"job": job}
            # The printer has accepted the job, or the simulation has completed.
            if not config.SIMULATE_PRINT:
                try:
                    path.unlink(missing_ok=True)
                except OSError:
                    app.logger.warning("Could not remove a temporary print file")
            s["photos"] = []
            s.pop("renders", None)
        except payments.PaymentError as exc:
            return jsonify(error=str(exc)), 503
        except Exception:
            # A printer timeout can leave the job's outcome unknown.
            import subprocess
            exc = __import__("sys").exc_info()[1]
            state = "review" if isinstance(exc, subprocess.TimeoutExpired) else "paid"
            s["print_state"] = state
            ledger.state(key, state)
            message = ("Print status is uncertain. Ask the operator before retrying."
                       if state == "review" else "Printer failed. Check the printer and retry printing.")
            return jsonify(error=message), 503
    return jsonify(ok=True, **result)


@app.delete("/api/session/<key>")
def end_session(key):
    release_camera(key)
    with lock:
        sessions.pop(key, None)
    return jsonify(ok=True)


if __name__ == "__main__":
    stop_cleanup = threading.Event()
    downloads.start_cleanup(download_store, stop_cleanup)
    try:
        app.run(host="127.0.0.1", port=5000, threaded=True, use_reloader=False)
    finally:
        stop_cleanup.set()
        camera.close()
