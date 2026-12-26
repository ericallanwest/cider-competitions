# Cider Competitions

Results from major hard cider competitions worldwide, compiled by Eric West.

**Site:** https://ericallanwest.github.io/cider-competitions/

## How this works

Google Sheets is the **authoring surface** — results are entered and maintained there,
one sheet per competition. This repo is the **publishing pipeline**: it reads those
sheets, normalizes them into a single tidy table, validates the result, and emits
static JSON for the site.

```
Google Sheets ──fetch──> data/snapshot/ ──normalize──> data/out/awards.csv
                                                              │
World Cider Map release ──update_map──> data/reference/ ──> producers.csv
                                                              │
                                                        build │
                                                              v
                                         site/data/*.json, site/producer/<ID>/
```

`fetch.py` and `update_map.py` are run by hand. `fetch.py` needs Google
credentials; `update_map.py` needs only the internet. Everything in `run_all.py` works from committed inputs
only, so CI rebuilds byte-identical output and fails the build if it drifts.

Run the whole thing:

```bash
python -m venv .venv && .venv/Scripts/pip install -r requirements.txt
python pipeline/run_all.py
```

## Producers and permanent links

The [World Cider Map](https://github.com/ericallanwest/ciderguide) owns who a
producer is: name, place, coordinates, links and status. This repo owns their
results. The two share one key, the map's `ID`, written here as `WID`.

| Address | What |
|---|---|
| `producer/<ID>/` | A producer's permanent page. It never changes, even if the producer is renamed |
| `data/producers_by_id.json` | Every ID with a page, its award count and years. The map reads this to link here |
| `#/producer?q=<name>` | Older links by name. They redirect to the permanent page, or show producers the map does not have |

A producer is one row and one page however many names it was entered under.
`pipeline/identity.py` decides which award belongs to whom: a confirmed alias,
then the row's `WID`, then an exact name match, never a guess. A name carrying
another producer's `WID` is listed in `reports/producer_id_conflicts.csv`.

The **Update from World Cider Map** workflow picks up the map's newest release
every Monday, with a second try on Tuesday, and commits and deploys only if everything passes. GitHub
pauses scheduled workflows after 60 days without repository activity. To do it
by hand:

```bash
python pipeline/update_map.py   # latest release
python pipeline/run_all.py
```

`data/reference/world_cider_map.json` records which release is in use. The map
data is licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/),
except coordinates marked `google`.

## A note on regions and countries

`region` and `country` record the **meaningful place designation** for each producer,
which is deliberately mixed in granularity: `Basque Country`, `Herefordshire`,
`Vale of Glamorgan`, and England / Wales / Scotland appear as distinct values
alongside plain country names.

**This is intentional and these values are preserved exactly.** They matter to the
cider community. Normalization is limited to true spelling variants of the same
designation, and those are resolved in an editable crosswalk — never inferred by code.

## Layout

| Path | What |
|---|---|
| `config/sources.csv` | competition → sheet id, tab, parser, status |
| `data/snapshot/` | raw pull from Sheets (provenance, diffable) |
| `data/out/` | canonical `awards.csv`, `producers.csv`, site JSON |
| `archive/` | last export of the retired ciderguide.com TablePress tables |
| `pipeline/` | the ETL |
| `data/reference/` | producers from a World Cider Map release, committed so every machine agrees |
| `reports/` | validator output, committed so regressions show in diffs |
| `tests/` | `python -m unittest discover tests` |
| `reports/parsed_producer_review.csv` | producers a parser introduced, for WID review |
| `site/` | the GitHub Pages site (vanilla HTML/JS/CSS, no build step) |
