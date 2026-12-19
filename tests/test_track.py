import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from track import summarize  # noqa: E402


class SummarizeTest(unittest.TestCase):
    def test_counts_ids_and_lengths(self):
        s = summarize([[1, 2], [1], [1, 3], []], short=2)
        self.assertEqual(s["frames"], 4)
        self.assertEqual(s["ids"], 3)
        self.assertEqual(s["median_len"], 1)
        self.assertEqual(s["short_ids"], 2)
        self.assertEqual(s["avg_per_frame"], 1.25)

    def test_no_vehicles(self):
        s = summarize([])
        self.assertEqual((s["ids"], s["median_len"], s["avg_per_frame"]), (0, 0, 0))


if __name__ == "__main__":
    unittest.main()
