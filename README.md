# Flarewatch Gabon

**Can gas flares seen from space tell a commodity desk what is happening on Gabon's oil fields?**

This project matches 14 years of night-time satellite flare detections (2012-2026) to Gabon's oil
fields, identifies the fields on satellite imagery, and tests the flare signal against production
reported by the operators.

## Findings

Flares reveal **big on/off events**, not production levels or moderate disruptions.

| Event | What the satellite shows | Result |
| --- | --- | --- |
| Dussafu (BW Energy) first oil, Sept 2018 | A new flare appears that month | Caught |
| Etame (Vaalco) production ship removed, 2022 | Its flare goes dark for good | Caught |
| Etame shut-in to connect a new storage vessel, late 2022 | All 4 platform flares go quiet | Caught |
| Dussafu output +20%, 2025 | Flare heat +80% | Right direction |
| Etame output -9%, 2025 | Flare heat +24% | Wrong direction |
| Ezanga (Maurel & Prom) pipeline problems, Nov-Dec 2025 | No change | Missed |

Estimating barrels from flare heat does worse than a naive average (32-43% error against 16-23%):
operators keep changing how much gas they flare rather than reuse, so flaring drifts away from oil output.
Details: [`docs/RESULTS_v1.md`](docs/RESULTS_v1.md) (2012-2023) and [`docs/RESULTS_v2.md`](docs/RESULTS_v2.md) (2024-2026).

## Sites identified (OSINT)

| Field | Operator | How it was identified |
| --- | --- | --- |
| Etame Marin platforms (C01) | Vaalco (probable) | Platform + flare structure seen at all 4 sites on Sentinel-2 |
| Dussafu, FPSO BW Adolo (C28) | BW Energy | Flare first appears the month of first oil |
| Ezanga central production facility (C11) | Maurel & Prom | Map label "Centre de Production M&P" at the site |
| PG2, Port-Gentil peninsula (C13) | Total Gabon per map label | Map label at the site |

Full evidence: [`data/reference/field_matches.csv`](data/reference/field_matches.csv). One new hot spot near
Port-Gentil was checked and ruled out (bare plot, likely waste burning).

## Run it

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
PYTHONPATH=src pytest -q                                 # test
PYTHONPATH=src python analysis/first_calibration.py      # 2012-2023 results
PYTHONPATH=src python analysis/firms_tests.py            # 2024-2026 results (needs FIRMS CSVs, below)
streamlit run app/streamlit_app.py                       # dashboard
```

FIRMS data: request a VIIRS archive download for the box `7.5,-4.5,14.6,2.4` (lon/lat) at
[NASA FIRMS](https://firms.modaps.eosdis.nasa.gov/download/) and put the CSVs in `data/raw/firms/` (not tracked by git).

## Repository

| Path | Contents |
| --- | --- |
| `src/flarewatch/` | Loaders (`eog_monthly`, `firms`), clustering and model code |
| `analysis/` | Scripts that reproduce the results |
| `data/reference/` | Flare sites and monthly data for Gabon, field matches, new hot spots |
| `data/truth/` | Production and flaring reported by operators, with sources |
| `docs/` | Results notes, OSINT guide, Google Earth layer |
| `app/` | Streamlit dashboard |

## Data sources and credits

- **VIIRS Nightfire** multiyear flare catalog and monthly site data, Earth Observation Group, Payne Institute,
  Colorado School of Mines (Elvidge et al., 2013, *Remote Sensing* 5(9)). Subject to EOG's data terms.
- **NASA FIRMS** VIIRS active fire detections (S-NPP, NOAA-20, NOAA-21).
- **Copernicus Sentinel-2** imagery, via Copernicus Browser.
- **Production and flaring:** annual reports of BW Energy, Maurel & Prom and Vaalco Energy (10-K).

## Limits and next steps

Small samples (3 scored fields, a few years each); cloud cover handled by proxy for FIRMS; operator scope
and reporting bases differ. Next: nightly VNF data under an EOG licence, more fields, then the Niger Delta,
where crude theft and illegal refining add a second signal.

Code: MIT licence. Data remain under their providers' terms.
