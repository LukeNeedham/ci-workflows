import json
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(TOOLS / "scripts"))
import app_id as a


class AppId(unittest.TestCase):
    def setUp(self):
        self.path = Path(tempfile.mkdtemp()) / "apps.json"
        self.path.write_text(json.dumps([{"repo": "o/Android-Dock", "id": "android-dock"}, {"repo": "o/NoId"}]))

    def test_a_listed_repo_gets_its_id_whatever_the_case(self):
        self.assertEqual("android-dock", a.app_id("o/Android-Dock", self.path))
        self.assertEqual("android-dock", a.app_id("O/android-dock", self.path))

    def test_a_repo_without_an_id_or_not_listed_is_an_error_never_its_name(self):
        with self.assertRaises(LookupError):
            a.app_id("o/NoId", self.path)
        with self.assertRaises(LookupError):
            a.app_id("o/Other", self.path)

    def test_every_real_entry_resolves_to_its_own_id(self):
        for entry in json.loads((TOOLS / "apps.json").read_text()):
            self.assertEqual(entry["id"], a.app_id(entry["repo"]))


if __name__ == "__main__":
    unittest.main()
