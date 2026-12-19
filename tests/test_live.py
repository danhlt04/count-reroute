import sys
import tempfile
import time
import unittest
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from live import LatestFrame, Meter, Watch, parse_source  # noqa: E402


def feed(meter, cars, speed, seconds=6, fps=5):
    result = None
    for n in range(seconds * fps):
        found = [[i, "car", i * 30 + speed * n / fps, 50, 20] for i in range(cars)]
        result = meter.add(n / fps, found)
    return result


class LiveTest(unittest.TestCase):
    def test_levels(self):
        self.assertEqual(feed(Meter(), 2, 0)["level"], "vắng")
        self.assertEqual(feed(Meter(), 10, 0)["level"], "kẹt")
        self.assertEqual(feed(Meter(), 10, 100)["level"], "đông")
        self.assertAlmostEqual(feed(Meter(), 10, 100)["speed"], 5.0)

    def test_needs_a_few_seconds_first(self):
        self.assertIsNone(feed(Meter(), 10, 0, seconds=2))

    def test_old_frames_are_forgotten(self):
        meter = Meter()
        feed(meter, 10, 0)
        for n in range(30, 70):
            result = meter.add(n / 5, [])
        self.assertEqual((result["level"], result["count"]), ("vắng", 0))

    def test_source(self):
        self.assertEqual(parse_source(" 0 "), 0)
        self.assertEqual(parse_source("http://may/video"), "http://may/video")

    def test_reader_keeps_latest_frame_and_ends(self):
        with tempfile.TemporaryDirectory() as temp:
            path = str(Path(temp) / "a.mp4")
            writer = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"mp4v"), 50, (64, 48))
            for _ in range(10):
                writer.write(np.zeros((48, 64, 3), np.uint8))
            writer.release()
            reader = LatestFrame(path)
            for _ in range(100):
                reader.latest()
                if reader.ended:
                    break
                time.sleep(0.05)
            self.assertTrue(reader.ended)
            self.assertEqual(reader.latest()[0], 10)
            reader.close()

    def test_watch_processes_in_background(self):
        with tempfile.TemporaryDirectory() as temp:
            path = str(Path(temp) / "a.mp4")
            writer = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"mp4v"), 50, (64, 48))
            for _ in range(200):
                writer.write(np.zeros((48, 64, 3), np.uint8))
            writer.release()
            start = time.monotonic()
            watch = Watch(LatestFrame(path), lambda f: (f, []), Meter())
            watch.thread.join(timeout=20)
            self.assertTrue(watch.ended)
            self.assertIsNone(watch.error)
            self.assertAlmostEqual(time.monotonic() - start, 4.0, delta=1.0)  # đúng thời gian thực
            self.assertEqual(watch.latest()[1]["level"], "vắng")

    def test_watch_reports_errors(self):
        def broken(frame):
            raise RuntimeError("hỏng")

        with tempfile.TemporaryDirectory() as temp:
            path = str(Path(temp) / "a.mp4")
            writer = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"mp4v"), 50, (64, 48))
            writer.write(np.zeros((48, 64, 3), np.uint8))
            writer.release()
            watch = Watch(LatestFrame(path), broken, Meter())
            watch.thread.join(timeout=20)
            self.assertEqual(watch.error, "hỏng")

    def test_bad_source(self):
        with self.assertRaises(ValueError):
            LatestFrame("khong-co-file.mp4")


if __name__ == "__main__":
    unittest.main()
