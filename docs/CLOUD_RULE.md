# Cloud-aware alarm: fixed before it is scored (1 Jan 2027)

> **Correction, 2 Jan 2027:** the unit called Etame (C01) is M'Bya, a Perenco field. The Etame event below could not be tested on it;
> the rule's failure stands. See [CORRECTION_ETAME.md](CORRECTION_ETAME.md).

Written before the alarm was run or scored on any event. Code: `analysis/cloud_rule.py`. Exploratory: the events are
already known, and rule-v1 and rule-v2 do not change.

## Data
- FIRMS night detections (the committed history), NOAA-20 and Suomi NPP only. There is no cloud data here for NOAA-21.
- NASA cloud mask from the same satellite, `cloud_sites.csv.gz`. Both satellites are needed: NASA's catalog has no
  NOAA-20 cloud files over Gabon from 21 Dec 2024 to 8 Dec 2025, apart from 4 to 8 Sep 2025.
- Cloud period: 1 Sep 2023 to 31 Dec 2026. Suomi NPP ends on 2 Nov 2026.

## Rule
1. **Overpass.** One look by one satellite at one field. Cloud files of the same satellite within 30 minutes are merged.
   The field is "seen" if FIRMS has a detection on one of its sites within 15 minutes of the overpass.
2. **Visibility weight.** From the mean clear-sky confidence in the ring around the field's sites. The weights are the
   detection rates in `CLOUDS_PILOT.md` divided by the best one (66%):

   | Confidence | to 0.1 | to 0.3 | to 0.5 | to 0.7 | to 0.9 | above 0.9 |
   | --- | --- | --- | --- | --- | --- | --- |
   | Weight | 0.09 | 0.33 | 0.65 | 0.76 | 0.79 | 1 |

3. **Baseline.** Over the 120 days before the window: times seen divided by the sum of weights, capped at 0.98.
   The sum of weights must be at least 20.
4. **Drop.** Window of 28 days. Each overpass has an expected chance of baseline x weight. Alarm if the baseline is at
   least 0.40 and the chance of so few sightings is below 0.005 (exact Poisson-binomial).
5. **Rise.** Baseline at most 0.08, at least 3 sightings, and a chance of so many below 0.005, with the baseline set to at
   least 0.03.
6. **Episodes.** `nightly.episodes`, unchanged.

The window, baseline length and thresholds are rule-v1's. Only the handling of cloud is new.

## Events in the cloud period: five
| Field | Event | Kind |
| --- | --- | --- |
| Dussafu | 10 May to 10 Jun 2024 | full stop |
| Dussafu | Q3 2025, three weeks | full stop |
| Etame | July 2025 | full stop, in stages |
| Ezanga | Nov to Dec 2025 | major cut, not a stop |
| Dussafu | Oct 2026, two weeks | full stop |

Five events cannot prove that the alarm works. They can show that it is clearly worse, or good enough to run live
beside the others.

## Comparison
- Alarms that start from 27 Jan 2024 (first day with a full window and baseline) to 31 Dec 2026.
- Against rule-v1 as it runs (three satellites), and rule-v1 on NOAA-20 and Suomi NPP only.
- Same events, fields and scoring window (`nightly.score`). Same-season chance test (`nulls.matched_permutation`),
  2,000 draws; the uniform test is also shown. The same-season test has only two other years to draw from.

## Decision, fixed now
- **Run it live as a separate shadow alarm** if it catches at least as many events as rule-v1 as it runs, with fewer
  unmatched alarms on the three fields.
- **Drop it** otherwise. No setting is changed after the run.
- It is scored once, and only if every month from Sep 2023 to Dec 2026 has cloud data on at least 20 nights.

## Known weaknesses
- The weights come from NOAA-20 over the same period, with Etame among the four steady fields. This can favour the rule a little.
- Suomi NPP is assumed to follow the same curve.

## Result (2 Jan 2027): failed, dropped
Scored once, on the data of commit 6f281e7, with the rule published in commit 0317a1b.

| Jan 2024 to Dec 2026 | Cloud-aware | rule-v1 as it runs | rule-v1, same two satellites |
| --- | --- | --- | --- |
| Events caught, of 5 | 0 | 1 (Dussafu 2025) | 1 (Dussafu 2025) |
| Alarms on the three fields | 3 | 2 | 7 |
| Alarms matching no event | 3 | 1 | 6 |
| Caught by luck, random dates | 0.19 | 0.39 (p = 0.33) | 0.68 (p = 0.54) |

- The decision fixed above applies: dropped, with nothing tuned.
- The same-season chance test gave 0.00 for all three. With so few alarms it has nothing to land on, so its p-values mean nothing here.
- One deviation, made before any score was seen: the code also asked for 20 Suomi NPP nights in every month, a condition not written above. July 2024
  has 19, so that check was lowered to 19. Every month has at least 28 nights of cloud data overall, so the written condition is met.
- The three fields include M'Bya, then called Etame (see the correction at the top).
