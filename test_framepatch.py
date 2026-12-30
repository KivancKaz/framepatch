import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import framepatch as fp


class TestSequence(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.args = [str(self.root), "s_###.png", "1", "4"]

    def scan(self, minimum=1):
        return fp.audit(self.root, self.args[1], 1, 4, minimum)

    def test_boundaries(self):
        (self.root / "s_002.png").write_bytes(b"x")
        (self.root / "s_003.png").touch()
        (self.root / "s_04.png").touch()
        r = self.scan()
        self.assertEqual(r["missing"], [1, 4])
        self.assertEqual(r["small"], [3])
        self.assertEqual(fp.plan(r), "1,3..4")

    def test_minimum(self):
        (self.root / "s_001.png").write_bytes(b"ab")
        self.assertEqual(self.scan(2)["passed"], 1)
        self.assertEqual(self.scan(3)["small"], [1])

    def test_manual_review(self):
        (self.root / "s_003.png").mkdir()
        self.assertEqual(self.scan()["inspect"], [3])
        self.assertEqual(fp.plan(self.scan()), "1..2,4")

    def test_validation(self):
        for pattern in ["../#", "a##b##", "file", "a\\#", "C:#", "#" * 13]:
            with self.assertRaises(ValueError):
                fp.audit(self.root, pattern, 0, 10)
        for bounds in [(-1, 1), (3, 2), (0, 100000)]:
            with self.assertRaises(ValueError):
                fp.audit(self.root, "#", *bounds)

    def test_json(self):
        with contextlib.redirect_stdout(io.StringIO()) as stream:
            self.assertEqual(fp.main(self.args + ["--json"]), 1)
        self.assertEqual(json.loads(stream.getvalue())["retry"], [[1, 4]])

    def test_protect_report(self):
        path = self.root / "test.html"
        path.write_text("keep")
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as err:
            fp.main(self.args + ["--html", str(path)])
        self.assertEqual(err.exception.code, 2)
        self.assertEqual(path.read_text(), "keep")

    def test_complete(self):
        for n in range(1, 5):
            (self.root / f"s_{n:03}.png").write_bytes(b"ok")
        self.assertFalse(self.scan()["retry"])
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(fp.main(self.args), 0)

    def test_escape(self):
        r = self.scan()
        r["pattern"] = "<script>#"
        self.assertNotIn("<script>", fp.report(r))
        self.assertNotIn(str(self.root), fp.report(r))
