import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("WE_THE_PEOPLE_DATA", tempfile.mkdtemp())

from core import backup


class BackupTests(unittest.TestCase):
    def test_only_the_newest_week_of_dumps_is_kept(self):
        folder = Path(tempfile.mkdtemp())
        for day in range(1, 11):
            (folder / f"congress-2026-12-{day:02d}.dump").write_bytes(b"x")
        (folder / "notes.txt").write_text("keep me")
        kept = backup.prune(folder)
        self.assertEqual(kept, [f"congress-2026-12-{d:02d}.dump" for d in range(4, 11)])
        self.assertTrue((folder / "notes.txt").exists())


if __name__ == "__main__":
    unittest.main()
