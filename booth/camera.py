import threading
import time
import cv2


class Camera:
    def __init__(self, index, flip_horizontal=False):
        self.index = index
        self.flip_horizontal = flip_horizontal
        self.lock = threading.Lock()
        self.frame = None
        self.last_frame = 0.0
        self.start_lock = threading.Lock()
        self.stop_event = threading.Event()
        self.thread = None

    def start(self):
        with self.start_lock:
            if not self.thread or not self.thread.is_alive():
                self.stop_event.clear()
                self.thread = threading.Thread(target=self._run, daemon=True)
                self.thread.start()

    def _run(self):
        while not self.stop_event.is_set():
            cap = cv2.VideoCapture(self.index)
            try:
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
                while not self.stop_event.is_set() and cap.isOpened():
                    ok, frame = cap.read()
                    if not ok:
                        break
                    if self.flip_horizontal:
                        frame = cv2.flip(frame, 1)
                    with self.lock:
                        self.frame = frame
                        self.last_frame = time.monotonic()
                    time.sleep(0.01)
            finally:
                cap.release()
                with self.lock:
                    self.frame = None
            self.stop_event.wait(1)

    def snapshot(self):
        with self.lock:
            return None if self.frame is None or time.monotonic()-self.last_frame > 2 else self.frame.copy()

    def close(self):
        self.stop_event.set()
        if self.thread:
            self.thread.join(timeout=3)
        with self.lock:
            self.frame = None
