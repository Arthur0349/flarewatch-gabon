# Results v2: NASA FIRMS, June 2024 to Dec 2026

## Headline
Flares catch **big on/off events**, not production levels or moderate disruptions.

| Test | Expected | Satellite shows | Verdict |
| --- | --- | --- | --- |
| Tortue (Dussafu) first oil, Sept 2018 | New flare | Site 1347 lights up Sept 2018 | Caught |
| Etame production-ship removal, 2022 | Flare stops | Site 1281 dark from Oct 2022 | Caught |
| Etame shut-in for FSO hook-up, late 2022 | Flares dim | All 4 C01 platforms weak or silent Sep-Dec 2022 | Caught |
| Dussafu output +20%, 2025 vs 2024 | More flaring | Heat per clear pass +80% | Right direction |
| Etame output -9%, 2025 vs 2024 | Less flaring | Heat per clear pass +24% | Wrong direction |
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
