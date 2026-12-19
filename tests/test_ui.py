import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from ui import reason, summary


class UiTest(unittest.TestCase):
    def test_reason_matches_each_level(self):
        self.assertIn("ít hơn ngưỡng 8", reason("vắng", 3.0, 1.0, 8, 0.5))
        self.assertIn("chậm hơn ngưỡng 0.5", reason("kẹt", 10.0, 0.1, 8, 0.5))
        self.assertIn("chưa chậm hơn", reason("đông", 10.0, 0.9, 8, 0.5))
        self.assertIn("chưa đo được tốc độ", reason("đông", 10.0, None, 8, 0.5))

    def test_summary_only_uses_windows_of_that_level(self):
        windows = [{"level": "đông", "count": 10.0, "speed": 0.8},
                   {"level": "đông", "count": 12.0, "speed": None},
                   {"level": "vắng", "count": 1.0, "speed": 3.0}]
        self.assertEqual(summary(windows, "đông"), (11.0, 0.8))


if __name__ == "__main__":
    unittest.main()
