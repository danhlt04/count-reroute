import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from merge_data import TEST_CAMS, VAL_CAMS, remap, split_of, spread, vn3_keep  # noqa: E402
from score import match  # noqa: E402


class MergeTest(unittest.TestCase):
    def test_remap_to_shared_classes(self):
        # xe máy: cantho 2, vn3 1, ngày 0, đêm 4 -> đều là 2
        for source, cls in (("cantho", 2), ("vn3", 1), ("day", 0), ("night", 4)):
            self.assertEqual(remap(f"{cls} .5 .5 .1 .1\n", source), "2 .5 .5 .1 .1\n")
        self.assertEqual(remap("", "day"), "")
        with self.assertRaises(ValueError):
            remap("4 .5 .5 .1 .1", "day")

    def test_cameras_do_not_leak(self):
        self.assertFalse(TEST_CAMS & VAL_CAMS)
        self.assertEqual([split_of(c) for c in ("07", "06", "01")], ["test", "val", "train"])

    def test_spread_and_vn3_filter(self):
        self.assertEqual(spread(list(range(10)), 5), [0, 2, 4, 6, 8])
        self.assertEqual(spread([1, 2], 5), [1, 2])
        self.assertTrue(vn3_keep("482_jpg.rf.abc.jpg"))
        self.assertFalse(vn3_keep("900_jpg.rf.abc.jpg"))


class MatchTest(unittest.TestCase):
    def test_each_truth_matched_once_and_class_must_agree(self):
        box = (0, 0, 10, 10)
        truth = [("car", box)]
        self.assertEqual(match(truth, [("car", box, .9), ("car", box, .8)]), [(0, 0)])
        self.assertEqual(match(truth, [("bus", box, .9)]), [])
        self.assertEqual(match(truth, [("car", (20, 20, 30, 30), .9)]), [])


if __name__ == "__main__":
    unittest.main()
