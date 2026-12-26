"""Copy the producer list from a World Cider Map release.

    python pipeline/update_map.py                    # latest release
    python pipeline/update_map.py --release 2026.12.26
    python pipeline/update_map.py --dry-run

https://github.com/ericallanwest/ciderguide owns who a producer is: name,
place, coordinates, links and status. This repo owns their results. The two
meet only at the map's ID, so nothing here edits what comes back.

The release is committed as data/reference/world_cider_map.csv, which keeps
builds identical on every machine. It needs no credentials. Run it whenever
the map has changed, then run_all.py.
"""
import argparse
import csv
import io
import json
import os
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lib
from identity import MAP

API = "https://api.github.com/repos/ericallanwest/ciderguide/releases/"
VERSION = MAP.with_suffix(".json")
COLUMNS = ["ID", "Name", "Alternate_Name", "Status", "Town_City", "Region", "Country",
           "Latitude", "Longitude", "Coord_Source", "Affiliation",
           "Website", "Facebook", "Instagram", "Google", "Untappd", "Yelp", "TripAdvisor"]


def get(url: str) -> bytes:
    headers = {"User-Agent": "cider-competitions"}
    # GitHub's shared runners often use up the anonymous limit.
    if os.environ.get("GITHUB_TOKEN") and url.startswith("https://api.github.com/"):
        headers["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.read()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--release", help="release tag; the latest if omitted")
    ap.add_argument("--dry-run", action="store_true", help="report, change nothing")
    args = ap.parse_args()

    release = json.loads(get(API + (f"tags/{args.release}" if args.release else "latest")))
    url = next((a["browser_download_url"] for a in release["assets"]
                if a["name"] == "producers.csv"), None)
    if not url:
        sys.exit(f"Release {release['tag_name']} has no producers.csv.")
    rows = list(csv.DictReader(io.StringIO(get(url).decode("utf-8-sig"))))

    missing = [c for c in COLUMNS if not rows or c not in rows[0]]
    if missing:
        sys.exit(f"Release {release['tag_name']} lacks {', '.join(missing)}. Nothing changed.")
    new = {r["ID"]: r for r in rows}
    old = {r["ID"]: r for r in lib.read_csv(MAP)} if MAP.exists() else {}
    # Pages are addressed by ID, so one that disappears is a broken link.
    gone = [i for i in old if i not in new]
    if gone:
        sys.exit(f"Release {release['tag_name']} has lost {len(gone)} ID(s), such as "
                 f"{', '.join(gone[:5])}. IDs are permanent, so nothing changed.")

    changed = sum(1 for i, r in new.items()
                  if i in old and any(r[c] != old[i].get(c, "") for c in COLUMNS))
    print(f"World Cider Map {release['tag_name']}: {len(new)} producers, "
          f"{len(new) - len(old)} new, {changed} changed")
    if args.dry_run:
        return 0
    lib.write_csv(MAP, rows, COLUMNS)
    VERSION.write_text(json.dumps({"release": release["tag_name"], "url": release["html_url"]},
                                  indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {MAP.relative_to(lib.ROOT).as_posix()}. Now run python pipeline/run_all.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
