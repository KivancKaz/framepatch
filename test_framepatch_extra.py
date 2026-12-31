import tempfile
import unittest
from pathlib import Path
import framepatch as fp


class Safety(unittest.TestCase):
    def test_link_never_retried(self):
        with tempfile.TemporaryDirectory() as root:
            folder = Path(root) / "frames"
            folder.mkdir()
            target = folder.parent / "external"
            target.touch()
            try:
                (folder / "1").symlink_to(target)
                (folder / "2").symlink_to(folder.parent / "absent")
            except OSError as e:
                self.skipTest(str(e))
            result = fp.audit(folder, "#", 0, 3)
            self.assertEqual(result["inspect"], [1, 2])
            self.assertEqual(fp.batches(result, 100), [dict(count=2, argument="0,3")])

    def test_batch_bounds(self):
        for size, chars in [(0, 7), (1, 6), (True, 10), (1, 8193)]:
            with self.assertRaises(ValueError):
                fp.batches({}, size, chars)

    def test_full_range(self):
        result = dict(missing=list(range(948575, 1048575)), small=[])
        self.assertEqual(fp.batches(result, 100000),
                         [dict(count=100000, argument="948575..1048574")])
