# Results v3: is the alarm better than chance? (Dec 2026)

v1 and v2 scored events picked after the fact. v3 builds the truth list first, runs one fixed
rule over every field and month, and compares the score with random dates.

## Truth
`data/reference/outage_truth.csv`: 13 dated events from operator disclosures (Vaalco, BW Energy,
Maurel & Prom), 2014-2024 for scoring: full-field shutdowns, major cuts (strikes, pipeline and
terminal incidents) and one start-up. Each row has its source and the date it was announced.

## Rule (`src/flarewatch/outages.py`)
EOG Nightfire monthly data, one unit per field, past data only. Three corrections were needed:
missing months (EOG drops zero-detection months, which hid full outages), a Gabon-wide common-mode
correction (October detection is ~1/3 lower everywhere), and a two-month window.

## Score (`analysis/score_outages.py`)
| | Real dates | Random dates (2,000 draws) |
| --- | --- | --- |
| Events caught (Etame, Dussafu, Ezanga) | 4 of 12 | 2.0 on average |
| Alarm episodes that match an event | 4 of 17 (24%) | 11% |
| Chance of doing as well by luck | p = 0.11 | |

Caught: Dussafu first oil (Sep 2018, alarm Oct), Dussafu maintenance (Jan-Feb 2022), Etame
full-field maintenance (Aug 2019), Ezanga pipeline shutdown (Sep 2015).
Missed: Etame 2014 (two 6-day stops), 2019 strike (1 day), Sep 2020 (6 days), Sep-Oct 2022 FSO
swap (3 weeks, in the cloudy season); Ezanga strikes 2016 and 2017 (partial cuts), Cap Lopez
terminal incident 2022 (cut to 4,000 bopd for ~2 weeks).

Verdict: about twice as good as chance, but not proven (p = 0.11), and optimistic, since the three
corrections were chosen while looking at these events. **Monthly data cannot make this an indicator.**

## National test (`analysis/national_check.py`)
Gabon flaring vs JODI crude production, 2016-2023 (68 month-on-month changes): same direction
40-47% of the time, rank correlation about zero. National flaring says nothing about national output.

## Why, and what would change it
1. **Time resolution.** Most outages last 6-20 days. In a monthly total they are a dent, not a gap.
2. **Clouds.** September to November gives 1-5 clear looks per field per month.
3. **Sensor product.** Per clear look, EOG Nightfire (SWIR band) sees Ezanga's flare 81% of the
   time, Etame's 88-97%. NASA FIRMS (fire product, 375 m) sees Ezanga 29%, Dussafu 38%. A flare seen
   one time in three cannot be called 'off' from a handful of looks.

Next: EOG Nightfire **nightly** detections (free account) at weekly resolution, and the offshore
FIRMS history (custom-box download) to test the same rule nightly on Etame and Dussafu.
