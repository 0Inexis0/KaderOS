"""Released updaters must keep accepting every newer release."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "system"))
import update_custom


class ReleasedUpdaterTests(unittest.TestCase):
    def released(self):
        lines = (ROOT / "tests/released-update-files.txt").read_text(encoding="utf-8").splitlines()
        return [line for line in lines if line and not line.startswith("#")]

    def test_files_required_by_released_updaters_still_exist(self):
        missing = [name for name in self.released() if not (ROOT / name).exists()]
        self.assertEqual(missing, [])

    def test_current_updater_requirements_are_recorded(self):
        current = set(update_custom.REQUIRED) | {source for source, _, _ in update_custom.INTEGRATIONS}
        self.assertEqual(sorted(current - set(self.released())), [],
                         "Add new required files to tests/released-update-files.txt")


if __name__ == "__main__":
    unittest.main()
