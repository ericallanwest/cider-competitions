"""python -m unittest discover tests"""
import csv
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
import pages  # noqa: E402
from identity import Resolver, match_key  # noqa: E402


def entry(name, alt="", status="Active", affiliation=""):
    return {"Name": name, "Alternate_Name": alt, "Status": status, "Affiliation": affiliation}


WORLD = {
    "1": entry("Bauman's Cider"),
    "2": entry("Bold Rock"),
    "3": entry("Bold Rock Mills River"),
    "4": entry("Twin"), "5": entry("Twin"),
    "6": entry("Les Celliers", "Val de Rance, Galipette"),
    "7": entry("Old Kermabo", status="Duplicate", affiliation="8"),
    "8": entry("Kermabo"),
    "9": entry("Kermabo", status="Duplicate"),
}


def award(name, wid="", comp="x"):
    return {"producer_name": name, "wid": wid, "competition_id": comp}


class Identity(unittest.TestCase):
    def resolve(self, name, wid="", others=(), aliases=None):
        a = award(name, wid)
        return Resolver([a, *others], WORLD, aliases or {})(a)

    def test_the_wid_on_the_row_wins_over_the_name(self):
        self.assertEqual(self.resolve("Bold Rock", "3"), "3")
        self.assertEqual(self.resolve("Bold Rock", "2"), "2")

    def test_an_alias_wins_over_the_wid(self):
        self.assertEqual(self.resolve("Bold Rock", "3", aliases={"bold rock": "2"}), "2")

    def test_no_wid(self):
        self.assertEqual(self.resolve("Bauman’s Cider"), "1")
        self.assertEqual(self.resolve("bauman's cider", "X"), "1")
        self.assertEqual(self.resolve("Galipette"), "6")
        self.assertEqual(self.resolve("Harvest Moon", others=[award("Harvest Moon", "6")]), "6")
        self.assertEqual(self.resolve("Nobody"), "")

    def test_a_name_two_entries_share_is_not_guessed(self):
        self.assertEqual(self.resolve("Twin"), "")
        self.assertEqual(self.resolve("Twin", others=[award("Twin", "5")]), "5")

    def test_duplicates_go_to_the_record_kept(self):
        self.assertEqual(self.resolve("Whatever", "7"), "8")
        self.assertEqual(self.resolve("Whatever", "9"), "8")

    def test_conflicts_are_reported_until_an_alias_settles_them(self):
        rows = [award("Bold Rock", "3")]
        self.assertEqual(Resolver(rows, WORLD, {}).conflicts(rows)[0]["name_belongs_to"], "2")
        self.assertEqual(Resolver(rows, WORLD, {"bold rock": "2"}).conflicts(rows), [])


class Published(unittest.TestCase):
    """The committed files that links from other sites depend on."""

    @classmethod
    def setUpClass(cls):
        with open(ROOT / "data/out/producers.csv", encoding="utf-8", newline="") as f:
            cls.producers = list(csv.DictReader(f))
        cls.listed = json.loads((ROOT / "site/data/producers_by_id.json").read_text(encoding="utf-8"))

    def test_one_row_per_id_and_every_id_listed(self):
        ids = [p["wid"] for p in self.producers if p["wid"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(set(ids), set(self.listed["producers"]))
        self.assertIn("{id}", self.listed["page"])

    def test_no_award_is_lost(self):
        with open(ROOT / "data/out/awards.csv", encoding="utf-8", newline="") as f:
            total = sum(1 for _ in csv.DictReader(f))
        self.assertEqual(sum(int(p["awards"]) for p in self.producers), total)

    def test_ace_and_a1a_are_different_companies(self):
        by_id = {p["wid"]: p for p in self.producers}
        self.assertEqual(by_id["179"]["region"], "California")
        self.assertEqual(by_id["3129"]["region"], "Florida")
        self.assertNotIn("ace cider", match_key(by_id["3129"]["also_entered_as"]))

    def test_page_escapes_names(self):
        shell = (ROOT / "site/index.html").read_text(encoding="utf-8")
        p = {"producer_name": 'A <b> & "C"', "wid": "12", "awards": "1", "competitions": "1",
             "first_year": "2020", "last_year": "2020", "town": "", "region": "", "country": "USA"}
        text = pages.page(shell, p)
        self.assertNotIn("A <b>", text)
        self.assertIn('data-producer="12"', text)
        self.assertIn("1 award from 1 competition, 2020. USA.", text)


if __name__ == "__main__":
    unittest.main()
