import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import level_eval as ev


def frames(cars, move, n=50, fps=10):
    """`cars` xe rộng 10 px, mỗi khung dịch `move` px."""
    return [[[i, "car", n_ * move, 20 * i, 10] for i in range(cars)] for n_ in range(n)]


def make_video(path, count, fps=10):
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (64, 48))
    for _ in range(count):
        writer.write(np.zeros((48, 64, 3), np.uint8))
    writer.release()


def length(path):
    cap = cv2.VideoCapture(str(path))
    n = 0
    while cap.grab():
        n += 1
    cap.release()
    return n


class LevelEvalTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_cut_keeps_labels(self):
        video = self.root / "a.mp4"
        make_video(video, 260)  # 26 giây: hai đoạn đủ, đoạn cuối 6 giây vẫn giữ
        folder = self.root / "nhan"
        self.assertEqual(ev.cut([video], folder), 3)
        self.assertEqual([length(folder / f"a-00{i}.mp4") for i in range(3)], [100, 100, 60])
        labels = ev.read_labels(folder)
        labels["a-000.mp4"] = ("a.mp4", "kẹt")
        ev.write_labels(folder, labels)
        self.assertEqual(ev.cut([video], folder), 0)
        self.assertEqual(ev.read_labels(folder)["a-000.mp4"], ("a.mp4", "kẹt"))

    def test_cut_drops_short_tail_and_spreads(self):
        video = self.root / "b.mp4"
        make_video(video, 540)  # 54 giây: 5 đoạn, đoạn 4 giây cuối bỏ
        folder = self.root / "nhan"
        self.assertEqual(ev.cut([video], folder, most=2), 2)
        self.assertEqual(sorted(ev.read_labels(folder)), ["b-000.mp4", "b-002.mp4"])
        self.assertEqual(length(folder / "b-002.mp4"), 100)

    def test_label_saves_each_answer_and_can_stop(self):
        video = self.root / "a.mp4"
        make_video(video, 300)
        folder = self.root / "nhan"
        ev.cut([video], folder)
        answers = iter(["vắng", None])
        with mock.patch.object(ev.cv2, "destroyAllWindows"):
            self.assertEqual(ev.label(folder, lambda path, title: next(answers)), (1, 2))
        self.assertEqual(sorted(x for _, x in ev.read_labels(folder).values()), ["", "", "vắng"])

    def test_play_returns_key(self):
        make_video(self.root / "a.mp4", 5)
        for key, want in ((ord("3"), "kẹt"), (ord("0"), "bỏ"), (ord("q"), None)):
            with mock.patch.object(ev.cv2, "imshow"), \
                    mock.patch.object(ev.cv2, "waitKey", side_effect=[-1] * 7 + [key]), \
                    mock.patch.object(ev.cv2, "getWindowProperty", return_value=1):
                self.assertEqual(ev.play(self.root / "a.mp4", "1/1"), want)

    def test_thresholds(self):
        self.assertEqual(ev.predict(frames(3, 0), 10), "vắng")
        self.assertEqual(ev.predict(frames(10, 0), 10), "kẹt")
        self.assertEqual(ev.predict(frames(10, 3), 10), "đông")
        # Người chấm coi 5 xe đứng yên là kẹt: phải hạ ngưỡng số xe mới đúng.
        items = [("a", "kẹt", frames(5, 0), 10), ("b", "kẹt", frames(5, 0), 10),
                 ("c", "vắng", frames(2, 3), 10)]
        busy, slow = ev.best(items)
        self.assertEqual(ev.accuracy(items, busy, slow), 1.0)
        self.assertLessEqual(busy, 5)
        self.assertLess(ev.accuracy(items, 8, 0.5), 1.0)
        self.assertIsNone(ev.cross_check(items[:1]))
        self.assertEqual(ev.cross_check(items), 1.0)

    def test_report(self):
        text = ev.report([("x", "kẹt", "kẹt"), ("y", "đông", "vắng")])
        self.assertIn("Đúng 1/2 đoạn = 50%", text)
        self.assertIn("sai: y - bạn chấm đông, app báo vắng", text)


if __name__ == "__main__":
    unittest.main()
