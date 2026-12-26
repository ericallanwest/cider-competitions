"""Build data/out/producers.csv - one row per producer.

A producer in the World Cider Map is one row however many names it was entered
under, and takes its name, coordinates and links from the map. identity.py
decides which award belongs to whom. Refresh the map with update_map.py; this
stage only reads committed files, so CI rebuilds byte-identical output.

Producers the map does not have are still emitted, one row per name - they
appear in tables and counts, they just get no pin and no permanent page.
Nothing is invented.
"""
import collections
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lib
from identity import Resolver, load_countries, match_key

# Links the World Cider Map carries for a producer. website and google also
# arrive on award rows from the competition sheets; the map wins where both
# have one, being the place producer identity is actually maintained.
LINKS = {"website": "Website", "facebook": "Facebook", "instagram": "Instagram",
         "google": "Google", "untappd": "Untappd", "yelp": "Yelp",
         "tripadvisor": "TripAdvisor"}
FIELDS = (["producer_id", "producer_name", "also_entered_as", "wid", "awards", "medals",
           "first_year", "last_year", "competitions",
           "town", "region", "country", "latitude", "longitude", "geo_source"]
          + list(LINKS))


def slug(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", lib.clean(name).casefold()).strip("-")
    return s or "unknown"


def producer_key(award: dict, resolve: Resolver) -> str:
    """What makes two awards the same producer: the map ID, else the name."""
    return resolve(award) or "name:" + match_key(award["producer_name"])


def main() -> None:
    awards = lib.read_csv(lib.OUT / "awards.csv")
    resolve = Resolver(awards)
    countries = load_countries()

    agg: dict[str, dict] = {}
    for r in awards:
        key = producer_key(r, resolve)
        p = agg.setdefault(key, {
            "wid": "" if key.startswith("name:") else key, "awards": 0, "medals": 0,
            "names": collections.Counter(), "years": set(), "comps": set(),
            "places": {"town": [], "region": [], "country": []},
            "latitude": "", "longitude": "", "geo_source": "none",
            **{k: "" for k in LINKS},
        })
        p["names"][r["producer_name"]] += 1
        p["awards"] += 1
        if r["award_kind"] in ("medal", "place"):
            p["medals"] += 1
        if r["year"]:
            p["years"].add(int(r["year"]))
        p["comps"].add(r["competition_id"])
        for field, seen in p["places"].items():
            if r.get(field) and r[field] not in seen:
                seen.append(r[field])
        for field in ("website", "google"):
            p[field] = p[field] or r.get(field, "")

    for p in agg.values():
        on_map = {}
        if p["wid"]:
            m = resolve.world[p["wid"]]
            country = lib.clean(m["Country"])
            p["producer_id"], p["producer_name"] = p["wid"], lib.clean(m["Name"])
            on_map = {"town": lib.clean(m["Town_City"]), "region": lib.clean(m["Region"]),
                      "country": countries.get(country.casefold(), country)}
            if m["Latitude"] and m["Longitude"]:
                p["latitude"], p["longitude"] = m["Latitude"], m["Longitude"]
                p["geo_source"] = "world_cider_map"
            for k, col in LINKS.items():
                p[k] = lib.clean(m[col]) or p[k]
        else:
            p["producer_name"] = p["names"].most_common(1)[0][0]
            p["producer_id"] = slug(p["producer_name"])
        # The results' own designation stands, as the README explains. Where they
        # give several ("Wisconsin", then the judging region "Central"), take
        # the one the map agrees with, else the first.
        for field, seen in p["places"].items():
            mapped = on_map.get(field, "")
            p[field] = mapped if mapped in seen or not seen else seen[0]
        # Every other name on the results, so a search for one finds them.
        shown = {match_key(p["producer_name"])}
        others = []
        for name, _ in p["names"].most_common():
            if match_key(name) not in shown:
                shown.add(match_key(name))
                others.append(name)
        p["also_entered_as"] = "; ".join(others)
        p["first_year"] = min(p["years"]) if p["years"] else ""
        p["last_year"] = max(p["years"]) if p["years"] else ""
        p["competitions"] = len(p["comps"])

    rows = sorted(agg.values(), key=lambda p: (-p["medals"], p["producer_name"], p["producer_id"]))
    lib.write_csv(lib.OUT / "producers.csv", rows, FIELDS)
    mapped = sum(1 for p in rows if p["wid"])
    placed = sum(1 for p in rows if p["latitude"])
    print(f"producers.csv: {len(rows)} producers, {mapped} in the World Cider Map, {placed} geocoded")

    conflicts = resolve.conflicts(awards)
    lib.write_csv(lib.REPORTS / "producer_id_conflicts.csv", conflicts,
                  ["producer_name", "wid", "wid_is", "name_belongs_to", "competition_id", "awards"])
    if conflicts:
        print(f"  {len(conflicts)} name(s) carry the WID of a different producer - "
              f"see reports/producer_id_conflicts.csv")


if __name__ == "__main__":
    main()
