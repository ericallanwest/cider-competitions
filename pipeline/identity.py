"""Decide which World Cider Map producer each award belongs to.

The map's ID is the permanent key shared with the ciderguide repo: it names
the producer's page (producer/<ID>/) and it is what the map uses to link back.
So the decision is made once, here, per award rather than per name - two
companies can be entered under one name, and one company under several.

In order:

  1. a confirmed alias in crosswalks/producer_aliases.csv
  2. the WID on the award row, which is a person's decision
  3. for a row with no WID, or 'X': the WID the same name carries elsewhere,
     then the one map entry with that name, then the one with that alternate name

Nothing fuzzy happens here. A name that matches two map entries stays unmatched.
"""
import collections
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lib

MAP = lib.ROOT / "data" / "reference" / "world_cider_map.csv"
ALIASES = lib.ROOT / "crosswalks" / "producer_aliases.csv"
COUNTRIES = lib.ROOT / "crosswalks" / "countries.csv"


def match_key(name: str) -> str:
    """Lookup key that ignores typographic variation only.

    Curly and straight apostrophes are the same character to a reader, and
    differ constantly between sources ("Oliver's" vs "Oliver’s"). Folding them
    here fixes the join without touching the authored name in awards.csv.
    """
    text = lib.clean(name)
    for ch in "‘’ʼ´`":
        text = text.replace(ch, "'")
    return text.replace("“", '"').replace("”", '"').casefold()


def alternates(row: dict) -> list[str]:
    """Alternate_Name holds one name or a comma-separated list of them."""
    whole = lib.clean(row.get("Alternate_Name", ""))
    parts = [p.strip() for p in whole.split(",") if p.strip()]
    return list(dict.fromkeys([whole, *parts])) if whole else []


def load_map() -> dict[str, dict]:
    """World Cider Map ID -> its row. Refresh the file with update_map.py."""
    return {r["ID"]: r for r in lib.read_csv(MAP)}


def load_countries() -> dict:
    """Spelling variants of one designation only. Never merges designations."""
    if not COUNTRIES.exists():
        return {}
    return {lib.clean(r["raw"]).casefold(): lib.clean(r["canonical"])
            for r in lib.read_csv(COUNTRIES) if lib.clean(r.get("raw", ""))}


def load_aliases() -> dict:
    """Hand-confirmed producer -> World Cider Map ID. Decided once, kept forever."""
    if not ALIASES.exists():
        return {}
    return {match_key(r["producer_name"]): lib.clean(r["wid"])
            for r in lib.read_csv(ALIASES) if lib.clean(r.get("wid", ""))}


def reference() -> list[dict]:
    """One row per name the map knows, for the matching tools."""
    return [{"name": name, "wid": r["ID"], "town": r["Town_City"],
             "region": r["Region"], "country": r["Country"]}
            for r in lib.read_csv(MAP) if r["Status"] != "Duplicate"
            for name in dict.fromkeys([lib.clean(r["Name"]), *alternates(r)]) if name]


class Resolver:
    def __init__(self, awards: list[dict], world: dict | None = None, aliases: dict | None = None):
        self.world = load_map() if world is None else world
        self.aliases = load_aliases() if aliases is None else aliases
        self.names, self.alts = collections.defaultdict(set), collections.defaultdict(set)
        for i, r in self.world.items():
            if r["Status"] == "Duplicate":
                continue
            self.names[match_key(r["Name"])].add(i)
            for alt in alternates(r):
                self.alts[match_key(alt)].add(i)
        self.used = collections.defaultdict(set)
        for a in awards:
            if wid := self.canonical(a["wid"]):
                self.used[match_key(a["producer_name"])].add(wid)

    def canonical(self, wid: str) -> str:
        """The ID to use for `wid`: itself, the record it duplicates, or ''.

        The map marks a duplicate rather than deleting it, so its ID still
        turns up on old rows. Affiliation names the record to use instead;
        failing that, the only other entry with the same name.
        """
        r = self.world.get(wid)
        if not r or r["Status"] != "Duplicate":
            return wid if r else ""
        target = lib.clean(r.get("Affiliation", ""))
        if target in self.world and self.world[target]["Status"] != "Duplicate":
            return target
        same = self.names.get(match_key(r["Name"]), set())
        return next(iter(same)) if len(same) == 1 else wid

    def __call__(self, award: dict) -> str:
        key = match_key(award["producer_name"])
        if wid := self.canonical(self.aliases.get(key, "")) or self.canonical(award["wid"]):
            return wid
        for found in (self.used, self.names, self.alts):
            ids = found.get(key, ())
            if len(ids) == 1:
                return next(iter(ids))
        return ""

    def conflicts(self, awards: list[dict]) -> list[dict]:
        """Rows whose WID and name point at different map entries, unless an alias settled it."""
        tally = collections.Counter()
        for a in awards:
            key, wid = match_key(a["producer_name"]), self.canonical(a["wid"])
            named = self.names.get(key, set())
            if wid and named and wid not in named and key not in self.aliases:
                tally[(a["producer_name"], wid, ", ".join(sorted(named)), a["competition_id"])] += 1
        return [{"producer_name": n, "wid": w, "wid_is": lib.clean(self.world[w]["Name"]),
                 "name_belongs_to": o, "competition_id": c, "awards": k}
                for (n, w, o, c), k in tally.most_common()]
