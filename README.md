# Flarewatch West Africa

[![ci](https://github.com/Arthur0349/flarewatch-gabon/actions/workflows/ci.yml/badge.svg)](https://github.com/Arthur0349/flarewatch-gabon/actions/workflows/ci.yml)

**Live dashboard:** [flarewatch-gabon.streamlit.app](https://flarewatch-gabon.streamlit.app/)

**When an oil field stops, its gas flare goes dark. Can satellites show it, and can they show it early?**

Flarewatch names 448 gas flares in seven countries, from Nigeria to Angola, and tests alarms on them against 40 dated field stops.
Every test was written down and published before its data was scored, and the failures are published too.
It started in Gabon, hence the address.

## Results so far

| Alarm | Data | Tested on | Stops caught | Alarms matching a stop | Verdict |
| --- | --- | --- | --- | --- | --- |
| [rule-v1](docs/PREREGISTRATION.md) | NASA FIRMS | Gabon, 2012-2026 | 2 of 13 | | No better than luck (p = 0.15). Still runs daily, as registered |
| [Cloud-aware](docs/CLOUD_RULE.md) | NASA FIRMS and cloud mask | Gabon, 2024-2026 | 0 of 5 | 0 of 3 | Failed, dropped |
| [rule-v2](docs/NIGHTFIRE_BACKTEST.md) | VIIRS Nightfire | Nigeria and Gabon, 2025-2026 | 5 of 8 | 5 of 17 | Failed by one alarm |
| [rule-v3](docs/RULE_V3.md) | VIIRS Nightfire | Four countries, 2022-2024 | 7 of 8 | 7 of 15 | Passed (1.4 expected by chance) |

**What the pass does not show.** Most of those stops were planned and announced, alarms came weeks after the stop began, and half of them matched
nothing known. rule-v3 detects stops. Whether it is ever ahead of public news is the question of its
[live trial](docs/RULE_V3_LIVE.md): ten fields, January to November 2027, one reading in January 2028.

Flares do not measure barrels: estimating output from flare heat does worse than a naive average ([RESULTS_v1](docs/RESULTS_v1.md)).

> **Correction (2 Jan 2027):** four flares first published as Etame (Vaalco) are **M'Bya (Perenco)**, so the alarm had been checked against the
> wrong company's news. rule-v1's score was 5 of 23 before, 2 of 13 after ([what went wrong](docs/CORRECTION_ETAME.md)).

## The open data

| File | Contents |
| --- | --- |
| [`west_africa_flares.csv`](data/reference/west_africa_flares.csv) | 448 flares and 6 platforms: position, field, operator, how sure the name is and why |
| [`west_africa_volumes.csv`](data/reference/west_africa_volumes.csv), [`country_flaring.csv`](data/reference/country_flaring.csv) | Gas flared per year, 2012-2025, by flare and by country (World Bank) |
| [`field_stops.csv`](data/reference/field_stops.csv) | 40 stops and deep cuts at 20 fields, 2020-2026, with dates, cause and source |
| [`nigeria_output.csv`](data/truth/nigeria_output.csv) | Monthly output of the eight Nigerian fields in the live trial, 2020-2026 |

**Names.** 343 are confirmed: a facility is visible on satellite images and an independent source places the field there (Dussafu is the one exception, confirmed
by the date its flare first lit). 91 are probable, 7 weak, 7 unnamed. A name is our match between a flare and published sources, not a statement by the operator.
Corrections are welcome as GitHub issues. Every file's origin and limits: [DATA_SOURCES.md](docs/DATA_SOURCES.md). Gabon site by site: [GABON.md](docs/GABON.md).

## Run it

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[app,osm,dev]"                         # installs the flarewatch package and its tools
pytest -q                                                # test
python analysis/score_nightly.py          # nightly alarm vs three random-date nulls (runs from committed history)
python analysis/prospective_report.py     # prospective test, scored as pre-registered (interim until 31 Mar 2029)
python analysis/vnf_compare.py            # Nightfire vs FIRMS, same satellite and nights (needs licensed VNF files in data/raw/vnf/)
python -m flarewatch.regional             # daily watch on the eight Nigerian fields, display only (needs FIRMS_MAP_KEY)
python -m flarewatch.rule_v2              # rule-v2: rule-v1's alarm on Nightfire (after each download session; log stays local)
python3 tools/vnf_session.py              # Nightfire download session: one click per file, the rest automatic (or scripts/*.command on a Mac)
PYTHONPATH=src:analysis python analysis/rule_v3_live.py      # rule-v3 live trial, after each download session
PYTHONPATH=src:analysis python analysis/export_nightfire.py  # public Nightfire extract (weekly totals, alarms) in data/nightfire/
python analysis/score_outages.py          # v3: monthly version
python analysis/first_calibration.py      # 2012-2023 results
python analysis/firms_tests.py            # 2024-2026 results (needs FIRMS CSVs, below)
python analysis/export_firms_monthly.py   # small FIRMS summary for the online dashboard
python analysis/startups.py              # look for the 2025-26 onshore start-ups in FIRMS
python analysis/osm_candidates.py         # OSM features near unidentified sites (needs the Geofabrik file, below)
streamlit run app/streamlit_app.py                       # dashboard
```

FIRMS data: request a VIIRS archive download for the box `7.5,-4.5,14.6,2.4` (lon/lat) at
[NASA FIRMS](https://firms.modaps.eosdis.nasa.gov/download/) and put the CSVs in `data/raw/firms/` (not tracked by git).
The dashboard reads them if present, otherwise the committed summary `data/reference/firms_monthly_fields.csv`.

Settings (clustering, FIRMS matching and cloud-proxy thresholds) live in `config/settings.yaml`. Field site IDs,
confidence and evidence live in `data/reference/field_matches.csv`; dated events and how the satellite scored on
them in `data/reference/events.csv`. Code and dashboard read both, nothing is hard-coded.

## Repository

| Path | Contents |
| --- | --- |
| `app/` | Streamlit dashboard: `streamlit_app.py` (menu), `ui.py` (style and loaders), `views/` (one file per page) |
| `src/flarewatch/` | Loaders, the frozen alarm rules, the daily robot (`live`) and the West Africa tables (`regional`) |
| `analysis/` | Scripts that reproduce the results |
| `data/reference/` | Flares, volumes, stops, field matches, events |
| `data/truth/` | Output and flaring reported by operators and regulators, with sources |
| `data/alerts/` | Daily alert log (append-only), reviews, hashes of the Nightfire alarms, daily status |
| `data/nightfire/` | Public Nightfire extract: weekly totals and alarm dates, never nightly files |
| `docs/` | Protocols, results, corrections, data provenance |
| `tests/` | Unit tests, including ones that fail if a frozen rule changes |

## Data sources and credits

- **VIIRS Nightfire:** *This product was made utilizing VIIRS Nightfire (VNF) nightly data produced by the Earth Observation Group, Payne Institute
  for Public Policy, Colorado School of Mines.* Flare positions come from EOG's multiyear catalogs. This is a beta:
  what may be published is under review with EOG, and anything they object to will be removed. Nightly files are not redistributed ([docs/NIGHTFIRE.md](docs/NIGHTFIRE.md)). Elvidge et al., 2013, *Remote Sensing* 5(9); 2016, *Energies* 9(1).
- **NASA FIRMS** VIIRS active fire detections (S-NPP, NOAA-20, NOAA-21).
- **World Bank, Global Flaring and Methane Reduction Partnership:** flaring volumes by flare, 2012-2025 (CC BY 4.0).
- **Nigerian output:** Nigerian Upstream Petroleum Regulatory Commission (NUPRC) monthly files, through the copy by
  [ProperTofu](https://github.com/ProperTofu/nuprc-production-data).
- **Copernicus Sentinel-2** imagery. Contains modified Copernicus Sentinel data 2024-2026.
- **Global Energy Monitor**, Global Oil and Gas Extraction Tracker, March 2026 (CC BY 4.0); **OpenStreetMap** contributors (ODbL);
  [Wikimapia](http://wikimapia.org/) (CC BY-SA); [MarineLink](https://ports.marinelink.com/) and [ShipNext](https://shipnext.com/), consulted for positions that are not copied here.
- **Operators' reports:** BW Energy, Maurel & Prom, Vaalco Energy, and the releases cited row by row in the stops table.

## Limits

- Few stops per field, so every score rests on small numbers.
- Satellites cannot see a flare through thick cloud; the alarms estimate this from neighbouring flares.
- Angola, Congo, Cameroon, Equatorial Guinea and DR Congo are on the map but not in the live trial: no monthly output by field was found to check alarms against.
- Nightfire files are downloaded by hand, so its alarms are weekly at best, and the EOG licence runs for one year.

Code: MIT licence. Data remain under their providers' terms.
