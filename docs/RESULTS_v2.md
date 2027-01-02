# Results v2: NASA FIRMS, June 2024 to Dec 2026

## Headline
Flares catch **big on/off events**, not production levels or moderate disruptions.

| Test | Expected | Satellite shows | Verdict |
| --- | --- | --- | --- |
| Tortue (Dussafu) first oil, Sept 2018 | New flare | Site 1347 lights up Sept 2018 | Caught |
| Etame production-ship removal, 2022 | Flare stops | Site 1281 dark from Oct 2022 | Caught |
| Etame shut-in for FSO hook-up, late 2022 | Flares dim | C01 is M'Bya, not Etame ([correction](CORRECTION_ETAME.md)) | Withdrawn (was: Caught) |
| Dussafu output +20%, 2025 vs 2024 | More flaring | Heat per clear pass +80% | Right direction |
| Etame output -9%, 2025 vs 2024 | Less flaring | Heat +24%, but on M'Bya ([correction](CORRECTION_ETAME.md)) | Withdrawn (was: Wrong direction) |
| Ezanga pipeline problems, Nov-Dec 2025 (-15% q/q) | Flare dims | Same as Nov-Dec 2024 | Not caught |
| Dussafu annual maintenance (3 weeks), Q3 2025 | Flare dims | Seen on 1 of 23 clear passes in Aug, 0 of 5 in Sep (vs ~50% Jun-Jul) | Caught, ~6 weeks before disclosure |
| Dussafu well shut in (pump failure), most of Q3 2026 | Less flaring | Heat per clear pass 1.6 MW (Feb) down to 0.1 MW (Aug) | Right direction |
| Dussafu maintenance moved to Oct 2026 | Flare dims | 0 of 5 clear passes in Oct | Caught (thin sample), no lead |

## Lead time (added Dec 2026)
BW Energy first disclosed the 2025 maintenance in its Q3 operational update of 15 Oct 2025. The Q2 results press
release (1 Aug 2025) does not mention it; the full Q2 report PDF is still to be checked. Counting from the end of
August (when the monthly signal is complete), the satellite led by about 6 weeks. The maintenance is annual, so the
market knew it would happen: the satellite gave its timing. In 2026 the operator disclosed the October maintenance
mid-month, so no lead.

## Start-up tests (to run: `analysis/startups.py`)
Two onshore fields started recently, both at operators that publish far less than BW Energy:
- Autour (KOREG, first Gabonese private operator), first oil 27 Nov 2025 (World Oil, 28 Nov 2025).
- Grand N'Gongui (Assala, owned by Gabon Oil Company since 2024), first oil reported 16 Apr 2026 (World Oil).
The script looks for new persistent hot spots that appear around those dates, and for known flares that get busier.

Results (Dec 2026):
- Grand N'Gongui: catalog site 1319 (complex C19, -2.42 / 9.87) was dark from Sep 2025 to Apr 2026 (0-3% of clear
  passes), then lit up in May 2026 (21%, 20-29% through July) and faded from September (15%, 10%, 4% in Nov). The
  same months of 2025 were at 4-6%, and the median site shows no change, so this is not seasonal or sensor drift.
  Timing fits a start-up; location does not yet (press puts GNG south of Gamba, 1319 is ~30 km NNW of it).
  Site identified Dec 2026 on Google satellite imagery: 1319 is Assala's ATORA production facility (processing
  plant, camp, lagoon jetty, cluster well pad, and two flare pits 300 m north with a visible flame). Atora (Atora II
  licence) borders Mutamba Iroru II, the GNG licence: Assala's Magoga-A well (Mar 2026) was drilled from one into
  the other. So GNG output or gas may be routed through Atora, but that is not confirmed.
  Rated 'Probable' until the link to GNG is confirmed. No lead: Assala announced first oil in mid-April.
  The autumn fade is worth watching: either gas handling came on line, or the ramp-up stalled.
- Autour (KOREG): nothing usable. Expected start rate was ~1,000 b/d, probably too small a flare for FIRMS, and
  sources disagree on its province. The one new hot spot near the date (-3.85 / 13.14) was seen on 9 nights only.
- Also noted: C09 site 1326 heats up from Sep 2025 (peaks Dec-Feb), then turns erratic; not a clean step. C03 site
  1277 rises May-Jul 2026 but did the same in 2025: seasonal, not an event.

## What we learned
- Operators change how much gas they flare (gas reinjection, fuel use, reduction programmes), so flaring drifts
  away from oil output. Moderate changes (5-20%) are drowned by that drift and by cloud noise.
- Start-ups, shut-downs and facility swaps are large, binary changes: those show clearly.
- Ezanga match is now doubtful: M&P reports +24% flaring in 2025, site 1339 is flat. Either Ezanga flares
  elsewhere too, or 1339 is not Ezanga. Location stays medium (map label at the site); the signal match is low.
  `data/reference/field_matches.csv` carries this rating and the dashboard reads it from there.
- MaBoMo (Dussafu, 2024) has no flare of its own: its oil is piped to FPSO BW Adolo, where gas is flared.
- Two new persistent hot spots near oil areas (Cap Lopez area; 4-5 km from complex C09) for OSINT.

## Method notes
Night detections from three VIIRS satellites, matched to the 2012-2021 EOG catalog within 1 km.
A pass is 'clear' for a site if a frequently-seen oil flare within 150 km was detected on it (FIRMS has no cloud flag).
Etame's cloud proxy rests on a single reference flare: weakest of the three.

Reproduce: put FIRMS CSVs in data/raw/firms/, then `PYTHONPATH=src python analysis/firms_tests.py`.
