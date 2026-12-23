import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from srt_check import check, stamp


class Tests(unittest.TestCase):
    def test_examples(self):
        self.assertEqual(list(check(Path("examples/clean.srt").read_text())), [])
        self.assertEqual(list(check(Path("examples/overlap.srt").read_text())),
                         [{"block": 2, "issue": "overlap", "with": 1, "overlap_ms": 100}])

    def test_nested_and_touching(self):
        text = """1
00:00:01,000 --> 00:00:04,000
A

2
00:00:02,000 --> 00:00:02,200
B

3
00:00:04,000 --> 00:00:05,000
C"""
        self.assertEqual(list(check(text)), [
            {"block": 2, "issue": "overlap", "with": 1, "overlap_ms": 200}
        ])

    def test_range(self):
        self.assertEqual(stamp("01:01:01,010"), 3661010)
        with self.assertRaises(ValueError):
            stamp("00:60:00,000")

    def test_minimum_duration(self):
        text = """1
00:00:00,000 --> 00:00:00,499
A

2
00:00:00,498 --> 00:00:00,998
B

3
00:00:00,998 --> 00:00:01,499
C

4
00:00:01,499 --> 00:00:01,499
D"""
        existing = [{"block": 2, "issue": "overlap", "with": 1, "overlap_ms": 1},
                    {"block": 4, "issue": "nonpositive-duration"}]
        self.assertEqual(list(check(text)), existing)
        self.assertEqual(list(check(text, min_ms=500)), [
            {"block": 1, "issue": "short-duration", "duration_ms": 499},
            *existing,
        ])

    def test_minimum_option(self):
        def run(minimum):
            return subprocess.run(
                [sys.executable, "srt_check.py", "--min-ms", minimum, "examples/clean.srt"],
                capture_output=True, text=True)

        result = run("1500")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout), [
            {"block": 2, "issue": "short-duration", "duration_ms": 1000}
        ])
        result = run("-1")
        self.assertEqual(result.returncode, 2)
        self.assertIn("--min-ms must be nonnegative", result.stderr)

    def test_timings(self):
        def issues(*pairs):
            text = "\n\n".join(f"{i}\n00:00:0{a},000 --> 00:00:0{b},000\nCaption"
                               for i, (a, b) in enumerate(pairs, 1))
            return list(check(text))
        self.assertEqual(issues((1, 8), (2, 3), (4, 5))[-1]["with"], 1)
        self.assertEqual(issues((2, 3), (1, 2))[0]["issue"], "out-of-order")
        self.assertEqual(issues((1, 1))[0]["issue"], "nonpositive-duration")

    def test_unsorted_disjoint_cues(self):
        text = "1\n00:00:08,000 --> 00:00:09,000\nA\n\n2\n00:00:01,000 --> 00:00:02,000\nB\n\n3\n00:00:03,000 --> 00:00:04,000\nC"
        self.assertEqual(list(check(text)), [{"block": 2, "issue": "out-of-order"}])

    def test_invalid(self):
        for text in ("", "1\nbad\nhello", "x\n1\n2"):
            with self.assertRaises(ValueError):
                list(check(text))

    def test_mixed_caption_folder(self):
        def run(status):
            result = subprocess.run(
                [sys.executable, "srt_check.py", "--min-ms", "500", str(root)],
                capture_output=True, text=True)
            self.assertEqual(result.returncode, status)
            self.assertEqual(result.stderr, "")
            return json.loads(result.stdout)

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "notes.txt").write_text("ignore")
            self.assertEqual(run(2), [])

            (root / "fr").mkdir()
            (root / "fr/intro.srt").write_bytes(Path("examples/clean.srt").read_bytes())
            clean = {"path": "fr/intro.srt", "issues": []}
            self.assertEqual(run(0), [clean])

            (root / "en").mkdir()
            (root / "en/intro.SRT").write_bytes(Path("examples/overlap.srt").read_bytes())
            overlap = {"path": "en/intro.SRT", "issues": [
                {"block": 2, "issue": "overlap", "with": 1, "overlap_ms": 100}]}
            self.assertEqual(run(1), [overlap, clean])

            (root / "de").mkdir()
            (root / "de/intro.srt").write_text("1\nbad timing\nCaption")
            self.assertEqual(run(2), [
                {"path": "de/intro.srt", "error": "invalid captions"},
                overlap,
                clean,
            ])
