import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from evaluate import compare


class CompareTest(unittest.TestCase):
    def test_diff_and_percent(self):
        rows = compare({"car": 10, "motorcycle": 0, "bus": 0, "truck": 4}, {"car": 8, "truck": 5})
        self.assertEqual(rows[0], ("Ô tô", 10, 8, -2, -20.0))
        self.assertEqual(rows[1], ("Xe máy", 0, 0, 0, None))
        self.assertEqual(rows[3], ("Xe tải", 4, 5, 1, 25.0))
        self.assertEqual(rows[4][:4], ("Tổng", 14, 13, -1))


if __name__ == "__main__":
    unittest.main()
