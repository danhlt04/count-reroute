import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from level import analyze, inside, outline, overall  # noqa: E402


def video(cars, frames, dx):
    """`cars` xe rộng 20 px, mỗi khung dịch dx px; 10 khung = 1 giây."""
    return [[[i, "car", 100 * i + dx * n, 50, 20] for i in range(cars)] for n in range(frames)]


class LevelTest(unittest.TestCase):
    def test_speed_in_vehicle_widths(self):
        w = analyze(video(2, 50, 4), fps=10)[0]
        self.assertAlmostEqual(w["speed"], 2.0)  # 40 px/giây : 20 px

    def test_region_keeps_only_vehicles_inside(self):
        frames = [[[1, "car", 50, 50, 20], [2, "car", 500, 50, 20]]]
        square = [(0, 0), (100, 0), (100, 100), (0, 100)]
        self.assertEqual([d[0] for d in inside(frames, square)[0]], [1])
        self.assertIs(inside(frames, square[:2]), frames)

    def test_region_does_not_depend_on_click_order(self):
        # Bấm chéo nhau thành hình nơ: xe ở giữa cạnh trái vẫn phải được tính.
        bowtie = [(0, 0), (100, 100), (100, 0), (0, 100)]
        frames = [[[1, "car", 10, 50, 20], [2, "car", 90, 50, 20], [3, "car", 50, 10, 20]]]
        self.assertEqual(len(inside(frames, bowtie)[0]), 3)
        self.assertEqual(len(outline(bowtie)), 4)

    def test_region_separates_jammed_side_from_moving_side(self):
        # 8 xe đứng yên ở trên, 8 xe chạy nhanh ở dưới.
        frames = [[[i, "car", 100 * i, 50, 20] for i in range(8)]
                  + [[100 + i, "car", 100 * i + 10 * n, 500, 20] for i in range(8)] for n in range(50)]
        top = [(-10, 0), (2000, 0), (2000, 100), (-10, 100)]
        bottom = [(-10, 400), (2000, 400), (2000, 600), (-10, 600)]
        self.assertEqual(overall(analyze(inside(frames, top), 10)), "kẹt")
        self.assertEqual(overall(analyze(inside(frames, bottom), 10)), "đông")

    def test_levels(self):
        self.assertEqual(overall(analyze(video(2, 50, 0), 10, busy=8)), "vắng")
        self.assertEqual(overall(analyze(video(10, 50, 4), 10, busy=8)), "đông")
        self.assertEqual(overall(analyze(video(10, 50, 0), 10, busy=8)), "kẹt")

    def test_windows_and_short_video(self):
        w = analyze(video(10, 65, 0), 10, window=5)
        self.assertEqual([(x["start"], x["end"]) for x in w], [(0.0, 5.0), (5.0, 6.5)])
        short = analyze(video(10, 5, 0), 10)[0]
        self.assertIsNone(short["speed"])
        self.assertEqual(short["level"], "đông")

    def test_empty(self):
        self.assertIsNone(overall(analyze([], 10)))


if __name__ == "__main__":
    unittest.main()
