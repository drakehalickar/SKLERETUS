import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from skleretus.core import Archive

class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "archive.sqlite3"
        self.a = Archive(self.path)
        self.h = self.a.add("Thermal storage", "Store heat in ceramic blocks",
                            ["Heat", "ceramic"], "Insufficient measurements", "thermal conductivity")

    def test_persistence(self):
        self.assertEqual(Archive(self.path).get(self.h)["tags"], ["ceramic", "heat"])

    def test_match_and_no_auto_reactivation(self):
        r = self.a.observe("Measured ceramic conductivity", ["ceramic", "HEAT"], "lab notebook")
        self.assertEqual(r["suggestions"][0]["id"], self.h)
        self.assertEqual(r["suggestions"][0]["explanation"]["shared_tags"], ["ceramic", "heat"])
        self.assertEqual(self.a.suggestions(r["observation_id"])[0]["hypothesis_id"], self.h)
        self.assertEqual(self.a.get(self.h)["status"], "DORMANT")

    def test_no_match(self):
        self.assertEqual(self.a.observe("Unrelated zebras", ["zebras"])["suggestions"], [])

    def test_status_and_history(self):
        self.a.set_status(self.h, "REACTIVATED", "New measurements available")
        self.assertEqual(self.a.history(self.h)[-1]["old_status"], "DORMANT")
        self.assertEqual(self.a.observe("ceramic heat", ["ceramic"])["suggestions"], [])
        self.assertEqual(self.a.search("ceramic heat", ["ceramic"])[0]["id"], self.h)

    def test_validation(self):
        with self.assertRaises(ValueError): self.a.add(" ", "body")
        with self.assertRaises(ValueError): self.a.set_status(self.h, "VALIDATED", "")
        with self.assertRaises(ValueError): self.a.observe("heat", threshold=0)
        with self.assertRaises(ValueError): self.a.get(999)
        with self.assertRaises(ValueError): self.a.suggestions(999)
        with self.a.connect() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM observations").fetchone()[0], 0)

    def test_unicode_and_literal_sql(self):
        h = self.a.add("Гипотеза", "Керамика", ["ТЕСТ", "тест", "x'); DROP TABLE hypotheses;--"])
        self.assertEqual(self.a.get(h)["tags"][1], "тест")
        self.assertEqual(self.a.search("керамика", ["тест"])[0]["id"], h)

    def test_order_and_limit(self):
        other = self.a.add("Thermal storage", "Store heat in ceramic blocks", ["heat", "ceramic"],
                           "Insufficient measurements", "thermal conductivity")
        result = self.a.search("ceramic heat", ["ceramic", "heat"], limit=1)
        self.assertEqual(result[0]["id"], self.h)
        self.assertNotEqual(other, self.h)

    def test_cli(self):
        r = subprocess.run([sys.executable, "-m", "skleretus", "--db", str(self.path), "show", str(self.h)],
                           capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(r.stdout)["title"], "Thermal storage")

if __name__ == "__main__":
    unittest.main()
