# Flarewatch Gabon

[![ci](https://github.com/Arthur0349/flarewatch-gabon/actions/workflows/ci.yml/badge.svg)](https://github.com/Arthur0349/flarewatch-gabon/actions/workflows/ci.yml)

**Live dashboard:** [flarewatch-gabon.streamlit.app](https://flarewatch-gabon.streamlit.app/)

**Can gas flares seen from space tell a commodity desk what is happening on Gabon's oil fields?**

This project matches 14 years of night-time satellite flare detections (2012-2026) to Gabon's oil
fields, identifies the fields on satellite imagery, and tests the flare signal against production
reported by the operators.


> **Correction (2 Jan 2027):** the four flares published as Etame (Vaalco) are **M'Bya (Perenco)**. The alarm was checked against the wrong company's news, so its Etame hits are withdrawn ([what went wrong and what changes](docs/CORRECTION_ETAME.md)).
>
> **Status (Jan 2027):** on the two fields that can be checked, Dussafu and Ezanga, the nightly alarm caught 2 of 13 documented stops and start-ups. One of the two was found only because the alarm pointed to it; without it, 1 of 12, which luck could explain (p = 0.15 against random dates in the same season). The published figure was 5 of 23. The remaining hit came before any public disclosure (Dussafu Q3 2025, alarm 61 days before BW Energy's update). Frozen as rule-v1 and running daily since 3 Dec 2026; the prospective test and its success criteria are fixed in advance in [PREREGISTRATION.md](docs/PREREGISTRATION.md), with this correction as amendment 4.

## Findings

Flares reveal **big on/off events**, not production levels or moderate disruptions.

| Event | What the satellite shows | Result | Lead vs announcement |
| --- | --- | --- | --- |
| Dussafu (BW Energy) first oil, Sept 2018 | A new flare appears that month | Caught |  |
| Etame (Vaalco) production ship removed, 2022 | Its flare goes dark for good | Caught |  |
| Etame shut-in to connect a new storage vessel, late 2022 | The 4 flares are M'Bya's, not Etame's | Withdrawn (was: Caught) |  |
| Dussafu output +20%, 2025 | Flare heat +80% | Right direction |  |
| Etame output -9%, 2025 | The heat measured was M'Bya's | Withdrawn (was: Wrong direction) |  |
| Ezanga (Maurel & Prom) pipeline problems, Nov-Dec 2025 | No change | Missed |  |
| Dussafu annual maintenance (3 weeks), Q3 2025 | Flare almost dark Aug-Sep (1 of 23 clear passes in Aug) | Caught | ~6 weeks (BW Energy disclosed it 15 Oct 2025) |
| Dussafu well shut in (pump failure), Q3 2026 | Flare heat falls through the summer | Right direction | |
| Dussafu maintenance moved to October 2026 | No detection in October, but only 5 clear passes: rule-v1 raised no alarm | Seen, no alarm | None (disclosed mid-month) |

Lead time is counted conservatively, from the end of the month the satellite shows the event. Note the 2025
maintenance was annual, so its occurrence was expected: the satellite pinned down its timing.

Estimating barrels from flare heat does worse than a naive average (32-43% error against 16-23%):
operators keep changing how much gas they flare rather than reuse, so flaring drifts away from oil output.
Details: [`docs/RESULTS_v1.md`](docs/RESULTS_v1.md) (2012-2023) and [`docs/RESULTS_v2.md`](docs/RESULTS_v2.md) (2024-2026).

## Sites identified (OSINT)

72 oil flare sites are tracked: 58 from the EOG 2012-24 catalog (the SOGARA refinery group, 2 more, is left out) and
14 found since (Nightfire nightly data or
Sentinel-2, each checked on imagery; [`data/reference/extra_sites.csv`](data/reference/extra_sites.csv)).
Two confidence levels are kept apart: is it an oil facility, and which field and operator is it.

| Field | Operator | How it was identified | Confidence (field) |
| --- | --- | --- | --- |
| M'Bya platforms (C01), first published as Etame | Perenco (World Bank list) | Platform at all 4 sites; World Bank flare list and two published field maps | Medium |
| Etame Marin, former production ship (C25) | Vaalco | Flare dark since the ship left in October 2022 | Medium |
| Dussafu, FPSO BW Adolo (C28) | BW Energy | Flare first appears the month of first oil | High |
| Ezanga central production facility (C11) | Maurel & Prom | Map label "Centre de Production M&P" at the site | Medium |
| Atora production facility (C19) | Assala / Gabon Oil Company | Operator maps | High |
| Rabi, Rabi-Kounga licence (C03) | Assala Gabon per GEM | Field point in GEM's extraction tracker 0.8 km from the site | Medium |
| Toucan (C17) | Assala (map label) | Map label on the plant, large flare | Medium |
| Mboumba (C16) | Gabon Oil Company (map label) | Map label "Site Onshore MBOUMBA GOC" | Medium |
| Gonelle (C06), Grondin (C21), Barbier (C24), Mandaros (C27), Pageau (C30), Hylia (X03) | Perenco | Platform seen at the flare, listed position of the field 0.2 to 0.9 km away | Medium |
| Oguendjo platforms B and C (C23, X07) | Perenco | Platform at each flare, listed platform positions 0.9 and 0.4 km away | Medium |
| Tchatamba (C08) | Perenco | Two platforms at the flare, listed position 0.8 km away | Medium |
| Baudroie (C04) | TotalEnergies EP Gabon | Platform at the flare, listed position 0.4 km away | Medium |
| Baliste (C04), Pelican (C05), Octopus (C30) | to check | Platform at the flare, listed position 0.2 to 0.4 km away | Medium (operator low) |
| Torpille (C05) | TotalEnergies EP Gabon | Platforms 0.4 km from the flare, listed position 1.7 km away: probable | Medium |
| Etame Marin, platform N5 (X05) | Vaalco (probable) | Platform and ship near the flare, listed terminal 2.2 km away: probable | Medium |
| Koula (C02) | Assala / Gabon Oil Company | Plant at the flare, Wikimapia label 0.4 km away | Medium |
| Rabi outlying pads (C03) | Assala Gabon per GEM | Pads run on from the central station: probable | Medium |
| Batanga (C18) | Perenco | Plant next to the label "Cite Batanga", listed in Perenco's 2023 report | Medium |
| Avocette (C15) | to check | Map label on the plant, flare pit | Medium |
| Coucal (C29) | Perenco or Maurel & Prom (two labels) | Map labels on two plants 1 km apart; Perenco reports a turbine at Coucal | Medium (operator low) |
| Ganga / Diga well pads (C09) | Perenco (public sources) | Flare pit next to "Camp vie de Ganga (Diga)" | Medium |
| Diga5 (C09) | Perenco (probable) | OpenStreetMap label 0.2 km from the flare | Medium |
| Gamba terminal (C31) | to check | Tank farm with a flare: reflects several fields, not one | Medium |
| PG2, Port-Gentil peninsula (C13) | Total Gabon per map label | Map label at the site | High (location) |

Another 19 oil facilities (23 flare sites) are confirmed on imagery but not tied to a field: offshore platforms C04
(2 sites), C07 (Anguille area, unconfirmed), C10, C12, C22, C25b, C36, C38, P2 and X06, onshore sites C02 (2 sites),
C03 (1 site), C09 (1 site), C14, C26, C33 and C35, and new flare sites N1 and N2. Four weak catalog sites have no
identification yet.
A name here is a match between a flare and a published position or map label, not a confirmation by the operator,
so nothing matched that way is rated above medium. Weak guesses are marked "unconfirmed" or left out.
**Correction (Dec 2026):** the coastal hot spot near Cap Lopez, first ruled out as waste burning, is a
flare: Nightfire measures about 1,580 K there and imagery shows a flare pit. Full evidence:
[`data/reference/field_matches.csv`](data/reference/field_matches.csv). The extra sites are used for display and
Nightfire only: the frozen rule-v1 still uses the EOG catalog alone, so its alarms are unchanged. No frozen rule
reads `field_matches.csv`.

Position references: [MarineLink](https://ports.marinelink.com/), [ShipNext](https://shipnext.com/),
[GEM](https://globalenergymonitor.org/) (CC BY 4.0), OpenStreetMap contributors (ODbL) and
[Wikimapia](http://wikimapia.org/) (CC BY-SA). Their coordinates are not copied here, only the distance to our flare
and a link. Contains modified Copernicus Sentinel data 2024-2026.

## Run it

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[app,osm,dev]"                         # installs the flarewatch package and its tools
pytest -q                                                # test
python analysis/score_nightly.py          # nightly alarm vs three random-date nulls (runs from committed history)
python analysis/prospective_report.py     # prospective test, scored as pre-registered (interim until 31 Mar 2029)
python analysis/vnf_compare.py            # Nightfire vs FIRMS, same satellite and nights (needs licensed VNF files in data/raw/vnf/)
python -m flarewatch.rule_v2              # rule-v2: rule-v1's alarm on Nightfire (after each download session; log stays local)
python3 tools/vnf_session.py              # Nightfire download session: one click per file, the rest automatic (or scripts/*.command on a Mac)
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
| `src/flarewatch/` | Loaders (`eog_monthly`, `firms`, `fields`), clustering and model code |
| `analysis/` | Scripts that reproduce the results |
| `data/reference/` | Flare sites and monthly data for Gabon, field matches, events, new hot spots, FIRMS summary |
| `data/truth/` | Production and flaring reported by operators, with sources |
| `docs/` | Results notes, alarm review, reviews 4 and 5, pre-registration, data provenance, OSINT guide, Google Earth layer |
| `data/alerts/` | Daily alert log (append-only), alarm review with status and lead time, daily status, NRT/archive parity |
| `app/` | Streamlit dashboard |
| `tests/` | Unit tests (cloud proxy, model split, reference data) and a synthetic end-to-end test |

## Data sources and credits

- **VIIRS Nightfire** multiyear flare catalog and monthly site data, Earth Observation Group, Payne Institute,
  Colorado School of Mines (Elvidge et al., 2013, *Remote Sensing* 5(9)). Subject to EOG's data terms.
- **VIIRS Nightfire nightly data** (v40, under an EOG academic licence; files kept local, never committed):
  *This product was made utilizing VIIRS Nightfire (VNF) nightly data produced by the Earth Observation Group,
  Payne Institute for Public Policy, Colorado School of Mines.* First results in [docs/NIGHTFIRE.md](docs/NIGHTFIRE.md)
  (Elvidge et al., 2013; Elvidge et al., 2016, *Energies* 9(1)).
- **NASA FIRMS** VIIRS active fire detections (S-NPP, NOAA-20, NOAA-21).
- **Copernicus Sentinel-2** imagery, via Copernicus Browser.
- **Global Energy Monitor**, Global Oil and Gas Extraction Tracker, March 2026 release (CC BY 4.0). Only 2 Gabon fields
  listed; its Ezanga point is offshore near Mayumba, about 320 km from the onshore facility, so not used for Ezanga.
- **OpenStreetMap** contributors (ODbL), via the Geofabrik Gabon extract (`analysis/osm_candidates.py`; put
  `gabon-latest.osm.pbf` from download.geofabrik.de/africa in `data/raw/`).
- **Production and flaring:** annual reports of BW Energy, Maurel & Prom and Vaalco Energy (10-K).

## Limits and next steps

Small samples (2 fields that can be scored, a few years each); cloud cover handled by proxy for FIRMS; operator scope
and reporting bases differ. Nightfire nightly data (licensed Dec 2026) see our flares about 3 times as often as FIRMS on the same passes
([docs/NIGHTFIRE.md](docs/NIGHTFIRE.md)); a Nightfire rule-v2 is the next step. Then more fields, then the Niger Delta,
where crude theft and illegal refining add a second signal.

Code: MIT licence. Data remain under their providers' terms.
