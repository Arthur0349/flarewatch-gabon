# Results v3: is the alarm better than chance? (Dec 2026)

> **Correction, 2 Jan 2027:** the unit called Etame (C01) is M'Bya, a Perenco field. The text below is kept as published, but its
> Etame results and its overall scores do not stand. Corrected scores: [CORRECTION_ETAME.md](CORRECTION_ETAME.md).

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

## Nightly test (`analysis/score_nightly.py`), added after the offshore FIRMS history arrived
Same truth (16 events 2014-2026 on Etame, Dussafu, Ezanga), NASA FIRMS night detections 2012-2026
(Suomi NPP, NOAA-20, NOAA-21), one unit per field, rolling 28-day window, past data only.

| | Real dates | Random dates (1,000 draws) |
| --- | --- | --- |
| Events caught | 4 of 16 | 0.7 on average |
| Alarm episodes that match an event | 4 of 14 (29%) | 5% |
| Chance of doing as well by luck | **p = 0.003** | |

Caught: Etame maintenance Aug 2019 (alarm 26 Aug), Etame 6-day turnaround Sep 2020 (alarm 28 Sep),
Etame FPSO-to-FSO swap (alarm 29 Sep 2022, three days after the FPSO was disconnected), Dussafu Q3 2025
maintenance (alarm 15 Aug 2025; BW Energy disclosed it on 15 Oct, two months later).
Missed: every Ezanga event (FIRMS sees that flare on only ~28% of clear passes), events shorter than a
week, Dussafu Jan 2022 and Oct 2026 (too few clear passes), Dussafu May 2024 (shutdown began before the
3-satellite era), the 2018 Dussafu start-up (alarm 29 Oct, 8 days outside the scoring window).
Unmatched alarms on these fields: 10, mostly Etame in September to November (cloudy season), some of
which may be real stops that were never disclosed.

Robustness, events dated to the day only (`date_confidence` exact/approx in the truth file): 1 of 10
caught (random 0.4, p = 0.34). Three of the four hits are events known only to the month or quarter.
The main p-value is still fair, because random dates keep each event's window length, but the
significance rests on longer, full-field stops; the day-dated set is mostly short or Ezanga events,
which the alarm cannot see.

Caveat: four window/threshold settings were tried (14, 21, 28 days; alpha 0.005 and 0.01) and the
best is reported. Even with a correction for four tries, p stays below 0.02.

Remaining overfitting risk: the design choices (field pooling, 250 km reference radius, 25% visibility)
were made with these events in view. With 16 events a clean split is not possible. The clean test is
forward: the rule is frozen as tag `rule-v1`, and every alarm from now on is logged before operators
report. That out-of-sample record is what will confirm or kill the result.

**First result that beats chance with statistical significance: a nightly, field-level alarm works for
large flares (Etame, Dussafu) and stops of about a week or more. It does not work for faint flares.**

## Why, and what would change it
1. **Time resolution.** Most outages last 6-20 days. In a monthly total they are a dent, not a gap.
2. **Clouds.** September to November gives 1-5 clear looks per field per month.
3. **Sensor product.** Per clear look, EOG Nightfire (SWIR band) sees Ezanga's flare 81% of the
   time, Etame's 88-97%. NASA FIRMS (fire product, 375 m) sees Ezanga 29%, Dussafu 38%. A flare seen
   one time in three cannot be called 'off' from a handful of looks.

Next: EOG Nightfire **nightly** detections (free account) at weekly resolution, and the offshore
FIRMS history (custom-box download) to test the same rule nightly on Etame and Dussafu.

## Matched nulls (review 4, Dec 2026, `analysis/score_nightly.py`, `src/flarewatch/nulls.py`)
The uniform random-date test above ignores when things happen. Two matched nulls, 2,000 draws each:
**season** keeps each event at the same time of year (+/- 15 days) in another year; **clear** places it on dates
whose scoring window holds about as many clear passes for that field.

| Event list | Caught | Uniform | Same season | Similar clear passes |
| --- | --- | --- | --- | --- |
| v3 list, built before the alarm review (16) | 4 | p = 0.003 | **p = 0.013** | p = 0.002 |
| Reviewed list (23) | 5 | p = 0.007 | p = 0.021 | p = 0.003 |
| Reviewed, without the event found after its alarm (22) | 4 | p = 0.024 | **p = 0.116** | p = 0.022 |

Chance precision under the same-season null is 9-14% (alarms matching an event by luck), against 5-9% uniform.

What it means:
- **Clouds are not the problem.** Matching on clear passes changes nothing.
- **The calendar is.** Etame and Dussafu do their planned maintenance in Aug-Oct, and that is also when most
  alarms fire, true or false. A desk that simply expects "Etame turnaround in Q3" already gets part of what
  the alarm gives. The satellite's added value is the timing within the season, and stops outside it.
- The most defensible figure is the v3 list against the same-season null: p = 0.013, about 0.05 after a
  Bonferroni correction for the four settings tried. A borderline signal, not proof.
- Only one of the five hits came before any public disclosure (Dussafu Q3 2025, +61 days). The other four
  were planned events flagged in advance, or a first-oil release published before the alarm
  (`data/alerts/alert_review.csv`).

The prospective test that decides is defined in [PREREGISTRATION.md](PREREGISTRATION.md).
