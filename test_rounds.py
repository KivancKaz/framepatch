"""Reproducible filesystem tests. Run a case with unittest test_rounds.Rounds.test_001."""
import contextlib
import io
import json
import random
import tempfile
import unittest
from pathlib import Path

import framepatch as fp


def expand(argument):
    ids = []
    for part in argument.split(","):
        ends = list(map(int, part.split("..")))
        ids.extend(range(ends[0], ends[-1] + 1))
    return ids


class Rounds(unittest.TestCase):
    def run_case(self, seed):
        rng = random.Random(seed)
        start = [0, 9, 97, 999, 99999, 1048400][seed % 6]
        step = 1 if seed % 3 else 2 + seed % 13
        length = rng.randint(1, 160)
        stop = start + length - 1
        width = 1 + seed % 12
        minimum = rng.randint(1, 8)
        size = rng.randint(1, 55)
        chars = 7 + seed % 29
        only = seed % 2 == 0
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            ids = list(range(start, stop + 1, step))
            original = {i: rng.choice("pmis") for i in ids}
            current = {i: rng.choice("pmis" if seed % 7 else "m") for i in ids}
            pattern = "İ_" + "#" * width + ".png"

            def scan(states):
                for i, state in states.items():
                    path = folder / f"İ_{i:0{width}d}.png"
                    if path.is_dir():
                        path.rmdir()
                    elif path.exists():
                        path.unlink()
                    if state == "i":
                        path.mkdir()
                    if state in "ps":
                        path.write_bytes(b"x" * (minimum - int(state == "s")))
                return fp.audit(folder, pattern, start, stop, minimum, step)

            previous = scan(original)
            now = scan(current)
            baseline = folder / "baseline.json"
            baseline.write_text(json.dumps(previous), encoding="utf-8-sig")
            args = [tmp, pattern, str(start), str(stop), "--step", str(step), "--min-bytes", str(minimum),
                    "--baseline", str(baseline), "--batch-size", str(size), "--max-chars",
                    str(chars), "--fail-on-regression", "--json", "--html", str(folder / "out.html")]
            if only:
                args.append("--missing-only")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = fp.main(args)
            result = json.loads(buf.getvalue())
            diff = result["comparison"]
            old = {i for i in ids if original[i] != "p"}
            new = {i for i in ids if current[i] != "p"}
            self.assertEqual(code, int(bool(new - old)))
            self.assertEqual(diff["unresolved"], len(old & new))
            for key, expected in [("regressed", new-old), ("recovered", old-new),
                                  ("changed", {i for i in old & new if original[i] != current[i]})]:
                self.assertEqual([i for a,b in diff[key] for i in range(a,b+1)], sorted(expected))
            self.assertEqual(now["passed"], len(ids)-len(new))
            found = []
            html = (folder / "out.html").read_text(encoding="utf8")
            for job in result["batches"]:
                values = expand(job["argument"])
                self.assertTrue(0 < len(values) <= size)
                self.assertEqual(len(values), job["count"])
                self.assertLessEqual(len(job["argument"]), chars)
                self.assertIn("-f " + job["argument"], html)
                found.extend(values)
            self.assertEqual(found, [i for i in ids if current[i] in ("m" if only else "ms")])
            with self.assertRaises(ValueError):
                fp.compare(now, dict(previous, missing=[start, start]))
            with self.assertRaises(ValueError):
                fp.compare(now, dict(previous, pattern="other#"))


for seed in range(1, 301):
    setattr(Rounds, f"test_{seed:03}", lambda self, n=seed: self.run_case(n))
