import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from count import count_crossings, direction_names  # noqa: E402

A, B = (0, 50), (100, 50)


def path(i, kind, *points):
    return [[[i, kind, x, y]] for x, y in points]


class CountTest(unittest.TestCase):
    def test_both_directions(self):
        frames = path(1, "car", (10, 40), (10, 60)) + path(2, "truck", (20, 60), (20, 40))
        r = count_crossings(frames, A, B)
        self.assertEqual(r["xuống"], {"car": 1})
        self.assertEqual(r["lên"], {"truck": 1})

    def test_same_id_counted_once(self):
        r = count_crossings(path(1, "car", (10, 40), (10, 60), (10, 40), (10, 60)), A, B)
        self.assertEqual(sum(r["xuống"].values()) + sum(r["lên"].values()), 1)

    def test_outside_segment_ignored(self):
        r = count_crossings(path(1, "car", (150, 40), (150, 60)), A, B)
        self.assertEqual(sum(r["xuống"].values()), 0)

    def test_gap_between_frames(self):
        frames = path(1, "bus", (10, 40)) + [[]] + path(1, "bus", (10, 60))
        self.assertEqual(count_crossings(frames, A, B)["xuống"], {"bus": 1})

    def test_label_is_majority_not_crossing_frame(self):
        frames = path(1, "car", (10, 30), (10, 40)) + path(1, "truck", (10, 60)) + path(1, "car", (10, 70))
        self.assertEqual(count_crossings(frames, A, B)["xuống"], {"car": 1})


class DirectionNamesTest(unittest.TestCase):
    def test_horizontal_line_keeps_up_down(self):
        self.assertEqual(direction_names((0, 70), (100, 80))["xuống"], "xuống")

    def test_vertical_line_names_match_real_movement(self):
        # Xe đi từ trái sang phải qua vạch đứng, vẽ từ trên xuống lẫn từ dưới lên.
        frames = [[[1, "car", 40, 50]], [[1, "car", 60, 50]]]
        for a, b in (((50, 0), (50, 100)), ((50, 100), (50, 0))):
            hit = [d for d, c in count_crossings(frames, a, b).items() if c]
            self.assertEqual(direction_names(a, b)[hit[0]], "sang phải")


if __name__ == "__main__":
    unittest.main()
