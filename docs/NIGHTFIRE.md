# VIIRS Nightfire: first look (Dec 2026)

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
- **Asked of EOG (4 Dec 2026):** whether scripted download is covered, approval of Gabon as the region for the
  public dashboard (1f iii), and whether alarm dates derived from nightly data may be published.

## Versions on the EOG server
| Version | Period | Satellites | File used |
| --- | --- | --- | --- |
| v21 | 2012 to about 2018 | S-NPP | `VNF_npp_dYYYYMMDD_noaa_v21.ez.csv.gz` |
| v30 | about 2018 to Dec 2025 | S-NPP, NOAA-20, NOAA-21 | `VNF_<sat>_dYYYYMMDD_noaa_v30-ez.csv.gz` |
| v40 | Dec 2025 onwards | S-NPP, NOAA-20, NOAA-21 | `VNF_<sat>_dYYYYMMDD_eog_v40.easy.csv` |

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

## Run it
Put VNF easy files in `data/raw/vnf/`, then `PYTHONPATH=src python analysis/vnf_compare.py`.

## References
- Elvidge, C. D., Zhizhin, M., Hsu, F.-C., Baugh, K. E. (2013). VIIRS Nightfire: Satellite pyrometry at night.
  *Remote Sensing* 5(9), 4423-4449. https://doi.org/10.3390/rs5094423
- Elvidge, C. D., Zhizhin, M., Baugh, K., Hsu, F.-C., Ghosh, T. (2016). Methods for global survey of natural gas
  flaring from Visible Infrared Imaging Radiometer Suite data. *Energies* 9(1), 14. https://doi.org/10.3390/en9010014
