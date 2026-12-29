import time
import unittest
from unittest.mock import patch
import numpy as np
from booth.camera import Camera


class FakeCapture:
    def __init__(self, index):
        pass

    def set(self, *args):
        pass

    def isOpened(self):
        return True

    def read(self):
        return True, np.zeros((20, 30, 3), dtype=np.uint8)

    def release(self):
        pass


class CameraTests(unittest.TestCase):
    def test_fresh_frames_are_available(self):
        camera = Camera(0)
        with patch("booth.camera.cv2.VideoCapture", FakeCapture):
            camera.start()
            try:
                deadline = time.monotonic() + 2
                while camera.snapshot() is None and time.monotonic() < deadline:
                    time.sleep(.02)
                self.assertIsNotNone(camera.snapshot())
            finally:
                camera.close()

class AsymmetricCapture(FakeCapture):
    def read(self):
        frame = np.zeros((20, 30, 3), dtype=np.uint8)
        frame[:, 0] = (10, 20, 30)
        return True, frame


class OrientationTests(unittest.TestCase):
    def test_flip_applied_to_shared_frame(self):
        camera = Camera(0, flip_horizontal=True)
        with patch("booth.camera.cv2.VideoCapture", AsymmetricCapture):
            camera.start()
            try:
                deadline = time.monotonic() + 2
                frame = None
                while frame is None and time.monotonic() < deadline:
                    frame = camera.snapshot()
                    time.sleep(.01)
                self.assertIsNotNone(frame)
                np.testing.assert_array_equal(frame[0, -1], [10, 20, 30])
                np.testing.assert_array_equal(frame[0, 0], [0, 0, 0])
            finally:
                camera.close()
