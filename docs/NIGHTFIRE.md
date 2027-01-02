# VIIRS Nightfire: first look (Dec 2026)

> **Correction, 2 Jan 2027:** the unit called Etame (C01) is M'Bya, a Perenco field. The "Etame" row below counts M'Bya's flares;
> the comparison of the two sensors still holds. See [CORRECTION_ETAME.md](CORRECTION_ETAME.md).

*This product was made utilizing VIIRS Nightfire (VNF) nightly data produced by the Earth Observation Group,
Payne Institute for Public Policy, Colorado School of Mines.*

## Licence: what is and is not in this repository
The nightly VNF data are used under an EOG academic licence (December 2026, one year). The licence forbids
redistributing the data in machine-readable form (1b) and publishing nightly time series finer than weekly
outside static publications or an EOG-approved region (1f). So:
- **Not committed:** any VNF file, and any nightly table built from one. Files stay in `data/raw/vnf/` on the
  author's computer. `.gitignore` blocks VNF file names anywhere, and `tests/test_vnf.py` fails if a tracked
  file has a VNF name or VNF column headers.
- **Committed:** the reader (`src/flarewatch/vnf.py`), the comparison script (`analysis/vnf_compare.py`) and
  aggregate results such as the totals below.
- **Asked of EOG (4 Dec 2026):** whether scripted download is covered, approval of the region for the
  public dashboard (1f iii), and whether alarm dates derived from nightly data may be published.
- **Status, 2 Jan 2027: waiting for EOG's written confirmation.** An earlier version of this page said that EOG had agreed; that answer
  could not be found, so the statement is withdrawn and the question has been put to EOG again. The dashboard is a beta until they reply.
  It shows weekly totals and alarm dates for the scored fields, in `data/nightfire/`, which will be removed if EOG asks
  (`analysis/export_nightfire.py`). Nightly files and detections still stay local, and downloads stay manual.

## Versions on the EOG server
| Version | Period | Satellites | File used |
| --- | --- | --- | --- |
| v21 | 2012 to about 2018 | S-NPP | `VNF_npp_dYYYYMMDD_noaa_v21.ez.csv.gz` |
| v30 | about 2018 to Dec 2025 | S-NPP, NOAA-20, NOAA-21 | `VNF_<sat>_dYYYYMMDD_noaa_v30-ez.csv.gz` |
| v40 | 8 Dec 2025 onwards | S-NPP, NOAA-20, NOAA-21 | `VNF_<sat>_dYYYYMMDD_eog_v40.easy.csv` |

v40's first usable night is 8 Dec 2025 (the 5 Dec file is an empty test); v30 covers the first days of December.
rule-v2 was scored once on past nights and failed its fixed pass mark: [NIGHTFIRE_BACKTEST.md](NIGHTFIRE_BACKTEST.md).

The whole pre-registered test window (from 3 Dec 2026) falls in v40. A 2012 to 2026 history would join three
versions, and each change of version can shift detection rates: the nights early in December 2025 that exist
in both v30 and v40 will be used to measure that before any long backtest.

## First comparison: NOAA-20, 25 nights
29 nights from 8 Dec 2025 to 21 Nov 2026, one every 12 days (v40, NOAA-20); 25 of them also have a NOAA-20 pass
in FIRMS. Same satellite, same passes. Count of nights with at least one detection on the field's sites:

| Field | Nightfire | FIRMS |
| --- | --- | --- |
| Etame | 18 | 6 |
| Diga5 | 17 | 10 |
| PG2 | 15 | 7 |
| Rabi | 14 | 7 |
| Dussafu | 12 | 2 |
| Atora | 11 | 2 |
| Ezanga | 9 | 3 |
| **All 38 catalog complexes** | **312** | **95** |

- Nightfire sees our flares about 3 times as often, and **every FIRMS detection is also in Nightfire** (0 nights
  seen by FIRMS only). The largest gains are on the faint flares that FIRMS currently marks "too faint":
  Dussafu (2 to 12 nights), Atora (2 to 11), Ezanga (3 to 9).
- **Temperature separates flares from other heat.** Catalog flares have median temperatures of 1,600 to
  1,850 K. Of 244 detections below 1,300 K in the region, 2 fall on catalog oil sites: the rest are fires and
  industry, which the 1,400 K flare test removes.
- **The cloud flag is not usable over flares:** many clearly detected flares carry the "confident cloudy" value.
  Nightfire, like FIRMS, records detections only, so a cloudy night still leaves no trace and the visibility
  proxy is still needed.

## Hot sources not in the EOG 2012-24 catalog
Recurring (3 or more of the 27 nights with detections in the region) and above 1,400 K, then checked on
imagery (4 Dec 2026). All five are real flare sites; they are now in `data/reference/extra_sites.csv`.

| Candidate | Approx. position | Nights | Imagery |
| --- | --- | --- | --- |
| N1 | -1.846, 10.007 (onshore) | 10 | Cleared site with a round flare pit (Copernicus, blurry). Hottest source, about 1,940 K, 13 km from any catalog site |
| N2 | -0.724, 8.734 (near Cap Lopez) | 11 | Fenced site with a flare pit (Google). First ruled out as waste burning from FIRMS and Sentinel-2: corrected |
| N3 | -1.321, 8.838 (offshore) | 8 | Platform with a clear orange flame (Sentinel-2) |
| N4 | around -1.79, 9.81 | up to 8 | Flare pit next to "Camp vie de Ganga (Diga)" (Google): real flares 1.1 to 1.3 km beyond the Diga5 catalog sites |
| N5 | -3.763, 10.504 (offshore) | 5 | Small platform, faint orange point, a tanker alongside (Copernicus), near the former Etame FPSO site |

The EOG catalog therefore misses at least four active flares in Gabon, plus pads around Diga5 that a 1 km match
radius does not reach. Adding them as sites (rather than widening the radius everywhere) avoids attaching
neighbouring sources to the wrong site.

## Limits
25 nights from one satellite show that Nightfire sees more; they do not show that an alarm built on it works
better. That needs the full year from three satellites, then a rule-v2 run beside the frozen rule-v1 and
evaluated separately (docs/PREREGISTRATION.md). The licence runs for one year, so a Nightfire-based rule-v2
would need a renewal within the two-year test window; rule-v1 uses only NASA FIRMS data and is not affected.

## Site check on imagery (4-5 Dec 2026)
Every complex was checked on Sentinel-2 (Copernicus SWIR) and Google imagery, then compared with a year of
Nightfire (51 files, Dec 2025 to Dec 2026). Results are in `data/reference/site_checks.csv`:
- **Active although FIRMS calls them dark:** C26, C33, C35 (Nightfire hot in 6 to 8 of 51 files; C35 has a
  burning flare pit on Google and has never been seen by FIRMS). Most "weak" complexes (C06, C07, C10, C12,
  C14, C18, C20, C27) also show a flame on Sentinel-2: their flares are simply small for FIRMS.
- **Unclear:** C22, C23, C30, C32, C36 look bright on Sentinel-2 SWIR but Nightfire never saw them. A white
  spot without an orange halo can be a roof or a tank; a second image date is needed.
- **Inactive:** C37 (plant and pad without flare), C38.
- **Excluded:** C34 is the SOGARA refinery in Port-Gentil. Its flare follows refining, not field output, so
  Nightfire field signals leave it out. rule-v1 is frozen and still alarms on C34: read those as refinery events.
- **Named:** C20 fits Lucina / M'Bya (Perenco) by location; C18 sits by the map label 'Cite Batanga'.
- **New sites** (`extra_sites.csv`, 90016 to 90020): two Rabi flares (central station, a pad 12 km south),
  Batanga's second pit, a flare 3.5 km north of C12, a platform 6.4 km west of C23.

**Foreign flares in the region box.** The box also covers offshore Equatorial Guinea (Ceiba / Okume area),
onshore Congo (Kouilou) and a large Congo platform at 4.42 S, 11.04 E, the most regular unknown source in
the Nightfire year. `flarewatch.area` now marks each detection `in_gabon` from Natural Earth land polygons
and two approximate sea rules (`data/reference/gabon_area.json`); Nightfire field signals use Gabon only.

## Getting the files (manual download, automated around it)
EOG's academic licence covers downloading by hand; scripted download is a paid subscription ($900 for 6 months,
$1,600 for a year, EOG email of Dec 2026). `tools/vnf_session.py` therefore never requests an EOG address: it does
everything except the click.
- **Plans the files:** `--weekly` (default) asks for every night since the latest one held, on NOAA-20 and NOAA-21
  (S-NPP is not in v40); `--targeted` asks for nights around the start of each event in `outage_truth.csv` (one night in two, from
  14 days before to 14 after, best-dated and most recent events first: 360 files in all, so stop at any point);
  `--from/--to` for any range. The version (v21, v30, v40) and file name follow the date.
- **Local page** (`http://127.0.0.1:8765`): one button per file in order, Enter for the next, "Absent" for nights
  EOG does not have (remembered in `data/raw/vnf/absent_on_eog.txt`; a night under 3 days old is asked
  again, since EOG can publish a day or two late).
- **Watches `~/Downloads`:** waits for each file to finish, rejects the HTML login page EOG returns when the session
  has expired, keeps only the rows in the download box, saves that in `data/raw/vnf/` under the
  EOG name and deletes the global file (a few MB down to a few KB). `data/raw/vnf/ingest_log.csv` records each one.
- **Download box** (`vnf_download.box`, since 1 Jan 2027): 2 to 15.5 E, 13 S to 7.5 N, which holds every upstream
  flare of EOG's 2012-21 catalog in Nigeria, Cameroon, Equatorial Guinea, Gabon, Congo and Angola. Before, only the
  Gabon region plus 0.5 degree was stored. This changes what is stored, not what is read: `flarewatch.vnf` still cuts
  to the Gabon `region`, so rule-v2 gets the same detections. `--widen` lists the nights stored with Gabon only;
  downloading one again adds the rows outside Gabon and leaves its Gabon rows exactly as they were.
- Standard library only: runs with the macOS `python3`. On a Mac, double-click `scripts/nightfire_semaine.command`
  or `scripts/nightfire_evenements.command`.
- The direct-link pattern (`vnf_download.url_template` in `config/settings.yaml`) is not yet checked against the
  server. If a button gives a 404, each row also has a button that copies the filter text for the EOG browser.

## rule-v2: the shadow alarm on Nightfire
rule-v1's alarm, unchanged, run on Nightfire passes and the cleaned catalog: `python -m flarewatch.rule_v2`
after each download session. Fixed on 5 Dec 2026 (amendment 2 of [PREREGISTRATION.md](PREREGISTRATION.md)).
On the 54 files of 5 Dec 2026, detection rates on clear passes are 0.42 to 0.80 for the seven named fields
(Ezanga 0.42 against 0.28 in FIRMS), so all seven can be judged for drops once warmed up: each field needs
20 clear passes in its 120-day baseline. The episode log stays local; only salted SHA-256 hashes of
new episodes are committed (`data/alerts/rule_v2_commitments.csv`), which timestamps them without revealing them.
Since 2 Jan 2027 the alarms and their salts are in `data/nightfire/live_alarms.csv` (beta, under review with EOG, see the licence section), where anyone can check them against the hashes.

## Run it
Put VNF easy files in `data/raw/vnf/`, then `PYTHONPATH=src python analysis/vnf_compare.py`.

## References
- Elvidge, C. D., Zhizhin, M., Hsu, F.-C., Baugh, K. E. (2013). VIIRS Nightfire: Satellite pyrometry at night.
  *Remote Sensing* 5(9), 4423-4449. https://doi.org/10.3390/rs5094423
- Elvidge, C. D., Zhizhin, M., Baugh, K., Hsu, F.-C., Ghosh, T. (2016). Methods for global survey of natural gas
  flaring from Visible Infrared Imaging Radiometer Suite data. *Energies* 9(1), 14. https://doi.org/10.3390/en9010014
