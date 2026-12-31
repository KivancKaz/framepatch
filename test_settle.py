import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import framepatch as fp


class Recent(unittest.TestCase):
    def test_recent_writes_break_windows(self):
        with tempfile.TemporaryDirectory() as root:
            for i, age in enumerate([31, 30, 29, 0, -10]):
                path = Path(root, str(i))
                path.write_bytes(b"x" if i in (0,3) else b"")
                stamp = 1700000000-age
                os.utime(path, (stamp, stamp))
            with patch("framepatch.time.time_ns", return_value=1700000000 * 10**9):
                r = fp.audit(root,"#",0,5,settle=30)
            self.assertEqual(r["recent"], [2,3,4])
            self.assertEqual(r["inspect"], r["recent"])
            self.assertEqual(fp.plan(r), "1,5")
            self.assertIsNone(fp.rescue(r,5,anchor=2)["bounds"])
            self.assertIsNone(fp.minimum_repairs(r,3)["bounds"])
            self.assertIn("Recent writes",fp.report(r))
            with self.assertRaises(ValueError):
                fp.compare(r,fp.audit(root,"#",0,5))

    def test_invalid_settle(self):
        with self.assertRaises(ValueError):
            fp.audit(".","#",0,2,settle=-1)
