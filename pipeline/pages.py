"""Write the permanent page for each producer, and the list other sites link from.

    site/producer/<World Cider Map ID>/index.html
    site/data/producers_by_id.json

The address is the map's ID and nothing else, so renaming a producer never
breaks a link. Each page is the ordinary site shell with its own title and
summary, which lets search engines and link previews read it. It holds no
results: the site's own code fills them in.

The pages are rebuilt from committed data on every deploy, so they are ignored
by git. producers_by_id.json is committed and is what the World Cider Map
reads to decide which producers have results to link to.
"""
import html
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lib

SITE = lib.ROOT / "site"
SITE_URL = "https://ericallanwest.github.io/cider-competitions/"


def plural(n: int, word: str) -> str:
    return f"{n:,} {word}{'' if n == 1 else 's'}"


def summary(p: dict) -> str:
    place = ", ".join(x for x in (p["town"], p["region"], p["country"]) if x)
    years = p["first_year"] and (p["first_year"] if p["first_year"] == p["last_year"]
                                 else f"{p['first_year']}\u2013{p['last_year']}")
    return (f"{plural(int(p['awards']), 'award')} from {plural(int(p['competitions']), 'competition')}"
            f"{', ' + years if years else ''}.{' ' + place + '.' if place else ''}")


def swap(text: str, old: str, new: str) -> str:
    """Replace exactly once, so a change to index.html cannot quietly break the pages."""
    if text.count(old) != 1:
        sys.exit(f"site/index.html should contain {old!r} exactly once")
    return text.replace(old, new)


def page(shell: str, p: dict) -> str:
    name, about = html.escape(p["producer_name"]), html.escape(summary(p))
    url = f"{SITE_URL}producer/{p['wid']}/"
    out = swap(shell, '<html lang="en">', f'<html lang="en" data-producer="{p["wid"]}">')
    # base makes every relative link and data file resolve from the site root.
    out = swap(out, '<meta charset="utf-8">', '<meta charset="utf-8">\n<base href="../../">')
    out = swap(out, "<title>Cider Competition Results</title>",
               f"<title>{name}: cider competition results</title>\n"
               f'<link rel="canonical" href="{url}">\n'
               f'<meta property="og:title" content="{name}: cider competition results">\n'
               f'<meta property="og:description" content="{about}">\n'
               f'<meta property="og:url" content="{url}">')
    out = swap(out, "Medal results from major hard cider competitions worldwide.", about)
    return swap(out, '<p class="sub">Loading&hellip;</p>',
                f'<h2>{name}</h2><p class="sub">{about}</p>')


def redirect(target: str) -> str:
    url = f"{SITE_URL}producer/{target}/"
    return ('<!doctype html>\n<meta charset="utf-8">\n<title>Moved</title>\n'
            f'<link rel="canonical" href="{url}">\n'
            f'<meta http-equiv="refresh" content="0; url=../{target}/">\n'
            f'<p>This producer has moved to <a href="../{target}/">{url}</a>.</p>\n')


def write_pages(producers: list[dict], resolve) -> None:
    shell = (SITE / "index.html").read_text(encoding="utf-8")
    root = SITE / "producer"
    if root.exists():
        shutil.rmtree(root)
    pages = {p["wid"]: page(shell, p) for p in producers if p["wid"]}
    # A record the map marks as a duplicate sends its old address to the one kept.
    moved = 0
    for wid, r in resolve.world.items():
        target = resolve.canonical(wid)
        if r["Status"] == "Duplicate" and target != wid and target in pages and wid not in pages:
            pages[wid] = redirect(target)
            moved += 1
    for wid, text in pages.items():
        (root / wid).mkdir(parents=True)
        (root / wid / "index.html").write_text(text, encoding="utf-8", newline="\n")

    listed = {p["wid"]: [int(p["awards"]), int(p["first_year"] or 0), int(p["last_year"] or 0)]
              for p in sorted((p for p in producers if p["wid"]), key=lambda p: int(p["wid"]))}
    (SITE / "data" / "producers_by_id.json").write_text(json.dumps({
        "about": "World Cider Map ID: [awards, first year, last year]",
        "page": SITE_URL + "producer/{id}/",
        "producers": listed,
    }, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
    print(f"  producer/: {len(pages) - moved} pages, {moved} redirects from duplicate records")
