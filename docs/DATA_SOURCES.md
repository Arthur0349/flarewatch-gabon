# Data provenance

One line per committed dataset: where it comes from, how it was made, and what it cannot tell you.
"Added" is the first commit of the file. Update this table in the same commit as any new or rebuilt dataset.

## Satellite inputs

| File | Source | Coverage | Made by | Added | Known limits |
| --- | --- | --- | --- | --- | --- |
| `data/processed/night_site_detections.csv.gz` | NASA FIRMS VIIRS 375 m, archive (SP) for history, near-real-time (NRT) appended daily; S-NPP, NOAA-20, NOAA-21 | 20 Jan 2012 onwards, night passes, box 7.5,-4.5,14.6,2.4 | `analysis/build_history.py`, then `flarewatch.live` (daily) | 2026-12-03 | Fire product, not a flare product: faint flares seen on few clear passes (Ezanga ~29%). NRT and SP processing differ: see `data/alerts/parity.json` |
| `data/processed/night_passes.csv.gz` | Same as above | Same | Same | 2026-12-03 | A pass is only recorded if it has at least one detection in the box, so fully cloudy nights are missing (handled by the clear-pass proxy) |
| `data/reference/gabon_sites.csv` | EOG VIIRS Nightfire multiyear flare catalog (Payne Institute, Colorado School of Mines) | Gabon, 2012-2024 | Catalog extract, plus OSINT columns | 2026-12-01 | Catalog positions are multiyear means; new flares after 2024 are not in it (`new_sites_firms_2024_2026.csv`) |
| `data/reference/gabon_monthly_2012_2024.csv` | EOG VIIRS Nightfire monthly site data | 2012-2024 | `eog_monthly` loader | 2026-12-01 | EOG drops zero-detection months; they are restored as missing in `outages.py` |
| `data/reference/new_sites_firms_2024_2026.csv` | NASA FIRMS | 2024-2026 | Clustering of FIRMS night detections away from catalog sites | 2026-12-01 | Candidate hot spots, not confirmed flares |
| `data/reference/firms_monthly_fields.csv` | NASA FIRMS | 2024-2026 | `analysis/export_firms_monthly.py` | 2026-12-02 | Summary for the online dashboard only |
| `data/raw/vnf/` (local only, never committed) | EOG VIIRS Nightfire nightly easy files, v40 (and v30 for history), academic licence Dec 2026 | Nightly, Dec 2025 onwards (v40) | `src/flarewatch/vnf.py` | not in git | Licence forbids redistribution and public nightly series (1b, 1f); cloud flag unusable over flares; versions differ (see docs/NIGHTFIRE.md) |

## Identification and truth

| File | Source | Made by | Added | Known limits |
| --- | --- | --- | --- | --- |
| `data/reference/field_matches.csv` | Sentinel-2 imagery (contains modified Copernicus Sentinel data 2024-2026), map labels, GEM extraction tracker (CC BY 4.0), OpenStreetMap (ODbL), Wikimapia (CC BY-SA), listed positions on MarineLink and ShipNext, operator releases | Manual OSINT, evidence and source per row | 2026-12-01, names extended 2027-01-01 | Facility and attribution confidence are separate. Most offshore names rest on one listed position, so they are medium. Third-party coordinates are not copied: only distance and link. Display only, no frozen rule reads it |
| `data/reference/extra_sites.csv` | Nightfire v40 sample (positions of recurring hot sources) and Sentinel-2 / Google imagery (OSINT) | Manual, one row per site, IDs 90001+ | 2026-12-04 | Display and Nightfire matching only; not used by rule-v1. Positions are static locations, not VNF data |
| `data/reference/osm_candidates.csv` | OpenStreetMap (ODbL), Geofabrik Gabon extract | `analysis/osm_candidates.py` | 2026-12-02 | OSM coverage of Gabon's oil facilities is sparse |
| `data/reference/outage_truth.csv` | Operator disclosures (Vaalco, BW Energy, Maurel & Prom), source per row | Manual, `found_via` says how each event was found | 2026-12-03 | Only events the operators chose to disclose; dates known to the day, month or quarter (`date_confidence`) |
| `data/reference/events.csv` | Same disclosures, plus the satellite reading | Manual | 2026-12-02 | Dashboard table: mixes monthly and nightly readings, see the `satellite` column |
| `data/truth/production_quarterly.csv` | Operator quarterly and annual reports | Manual, source per row | 2026-12-01 | Net vs gross and operated vs working-interest bases differ (`basis`) |
| `data/truth/flaring_reported.csv` | Operator sustainability and annual reports | Manual, source per row | 2026-12-01 | Annual, operator-wide scope |
| `data/truth/jodi_gabon_crude.csv` | JODI Oil World Database | Download | 2026-12-03 | National, monthly, revised over time |

## Outputs

| File | Made by | Notes |
| --- | --- | --- |
| `data/alerts/alerts.csv` | `flarewatch.live`, daily GitHub Action | Append-only. `logged_on = backfill` rows are rule-v1 run on history |
| `data/alerts/alert_review.csv` | Manual review, rules in `docs/PREREGISTRATION.md` | One row per reviewed alarm |
| `data/alerts/status.json` | `flarewatch.live` | Overwritten daily |
| `data/alerts/parity.json` | `analysis/parity_check.py`, monthly | NRT vs archive comparison |
