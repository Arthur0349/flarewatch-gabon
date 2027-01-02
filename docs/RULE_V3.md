# rule-v3: fewer false alarms. Fixed before its test nights were downloaded (2 Jan 2027)

rule-v2 caught 5 of 8 known stops on past Nightfire nights, but 12 of its 17 alarms matched nothing, and it
[failed](NIGHTFIRE_BACKTEST.md). rule-v3 tries to keep the catches and drop the false alarms. rule-v1 and rule-v2 stay frozen and
keep running: nothing changes in their live test ([PREREGISTRATION.md](PREREGISTRATION.md)).

Code: `src/flarewatch/rule_v3.py` (the rule), `analysis/rule_v3_design.py` (how it was chosen), `analysis/rule_v3_test.py` (the test).

## The rule
rule-v2 with three changes. Every other setting is the same. It raises drops only.
- **Haze.** The sightings expected in the last 28 days follow how well the neighbouring flares were seen on the same passes.
  rule-v2 expects as much from a barely clear pass as from a perfectly clear one.
- **Hot.** Only detections at or above 1,400 K count.
- **Hold.** The drop must last 7 days in a row. The alarm is dated on the 7th day, so it comes about 6 days later.

## How it was chosen
The 8 combinations of these changes were run on the nights already scored with rule-v2 (1 Feb 2025 to 4 Dec 2026). The choice was
written in the script before it ran: among versions catching at least 5 of those stops, the fewest drops on the unscored flares;
within 10% of the best, the fewest changes. All three changes together won.

| Version | Stops observable | Caught | Alarms on scored fields | Matching a stop | Drops per 1,000 testable days, unscored flares |
| --- | --- | --- | --- | --- | --- |
| rule-v2 | 8 | 5 | 17 | 5 | 5.21 |
| hold | 8 | 5 | 10 | 5 | 2.80 |
| hot | 7 | 5 | 17 | 6 | 4.89 |
| hot + hold | 7 | 5 | 9 | 5 | 2.63 |
| haze | 8 | 5 | 13 | 5 | 3.25 |
| haze + hold | 8 | 5 | 9 | 5 | 2.01 |
| haze + hot | 7 | 5 | 12 | 6 | 3.46 |
| **haze + hot + hold = rule-v3** | 7 | 5 | 8 | 5 | **1.77** |

**This table is not evidence that rule-v3 works.** The rule was picked on these nights, so it looks better on them than it is.

## The test
- **Nights:** 6 Apr 2022 to 30 Jun 2024, NOAA-20, 817 files, all in the same version (v30). Alarms count from 1 Sep 2022, after
  148 days of history.
- **Flares:** Gabon as in rule-v2. Nigeria and Zafiro: the 120 units of the previous test. Angola, Congo and DR Congo between
  8.5 and 4.3 S, 10.5 and 13.5 E: 120 flares, 58 units, joined the same way. The list comes from EOG's catalog, so it stays local; its
  SHA-256 is in the code.
- **Stops:** nine decide (`data/reference/rule_v3_events.csv`, with sources).

| Field | Country | Window | What happened |
| --- | --- | --- | --- |
| Zafiro | Equatorial Guinea | 15 Sep to 13 Oct 2022 | Water in the production ship, no full return |
| Agbami | Nigeria | Dec 2022 | Planned maintenance |
| Dalia | Angola | 20 Feb to 23 Mar 2023 | Planned maintenance |
| BBLT | Angola | 3 Mar to 8 Apr 2023 | Planned maintenance |
| Abo | Nigeria | Apr and May 2023 | Output near zero until August |
| Usan | Nigeria | 17 Apr to 31 May 2023 | Strike, then output at 12% of usual |
| EA | Nigeria | Feb and Mar 2024 | No output, cause not found |
| Akpo | Nigeria | 15 Mar to 15 Apr 2024 | Planned maintenance |
| Dussafu | Gabon | 10 May to 10 Jun 2024 | Planned maintenance |

- **Two stops are reported but do not decide**, because this project already knew what satellites saw: Etame (Sep and Oct 2022, known to
  go dark in FIRMS) and Dussafu in February 2023 (found by looking into a rule-v1 alarm).
- **Left out** of the scored and of the compared flares: fields with a shorter, partial or badly dated stop in the period, or whose
  alarms could not be checked. Bonga's 2022 maintenance is one: its flare was too rarely seen in the previous test.

**Caught, observable and chance** mean the same as in the [previous test](NIGHTFIRE_BACKTEST.md): a drop starting from 3 days before the
window to 21 days after it; a field the rule could have raised a drop on in that period; the other flares of the same area on
the same dates.

## Pass mark
**Pass** needs all three:
1. at least half of the observable stops caught;
2. less than a 5% probability of catching that many by chance;
3. on the compared flares, at most **half** as many drops per testable day as rule-v2 on the same nights.

**Inconclusive** if fewer than 6 of the nine are observable. **Fail** otherwise.

- If it passes: rule-v3 runs live beside rule-v2, as a separate trial with its own registration.
- If it fails: it is dropped. No setting is changed to try again on these nights.
- The share of alarms matching a stop is reported but does not decide. The period was picked because it is full of stops, which flatters it.
- It is scored once, and the totals are published either way.

## What nine stops can show
If the rule really catches 5 stops in 8, and chance catches 11% (rule-v3's rate on the design nights), it meets marks 1 and 2 in 78% of
cases with nine observable stops, 76% with seven and 85% with six. At 26%, rule-v2's rate, that falls to 55%, 48% and 60%. A failure on
mark 1 or 2 alone would therefore not prove the rule useless. Mark 3 rests on about 200 flares and is much firmer.

## What was already known
- The idea came from rule-v2's failure: most unmatched alarms began in the rainy season, and the 1,400 K version did better.
- The stops were known, and picked because they are long and documented. No Nightfire night of the test period had been downloaded.
- FIRMS covers the same period. Its Gabon data was used to test rule-v1, so what it showed at Dussafu in 2022-24 was known. Its
  Nigerian data was used from January 2024 to test rule-v1, Akpo included (no alarm during its 2024 stop). EA was not looked at.
- Nigerian monthly output comes from a public copy of the regulator's files, not from its own site.

## Running it
1. Publish this page and the code. Then download: `python3 tools/vnf_session.py --from 2022-04-06 --to 2024-06-30 --sats j01`
2. `PYTHONPATH=src:analysis python analysis/rule_v3_test.py --check` counts the files and shows no result.
3. `PYTHONPATH=src:analysis python analysis/rule_v3_test.py` scores once and refuses a second run.

Every night must be held or marked "Absent". The download page now marks a night absent by itself when EOG's file holds no detection.

## Result: pass (scored once, 2 Jan 2027, 09:09 UTC)
All 817 nights were held.

| | Needed | rule-v3 |
| --- | --- | --- |
| Observable stops | 6 | 8 of 9 (BBLT was not) |
| Caught | at least half | **7 of 8** |
| Probability of doing as well by chance | under 5% | **under 0.01%** (1.4 expected) |
| Drops on the compared flares, against rule-v2 | at most half | **0.38 times** (2.02 against 5.26 per 1,000 testable days) |

- **By area:** Nigeria and Equatorial Guinea 5 of 6, Angola 1 of 1, Gabon 1 of 1.
- **Reported only:** of the two stops that do not decide, one was caught.
- **Most alarms still match nothing known:** 15 drop alarms on the scored fields, 7 matching a stop (47%), in a period picked because it is
  full of stops. Expect a lower share in normal use. The other 8 were not investigated.
- **The alarms come late.** They came about three to seven weeks after the stop began, one of them after it had ended. Several start
  dates are only known to the month. Most of these stops were planned. The test shows that the rule sees stops, not that it sees them before
  the market does.
- **The chance test treats the stops as independent.** Abo and Usan overlap in time. Counted as one, the probability is still under 0.1%.

As fixed above, rule-v3 goes on to a live trial beside rule-v2, with its own registration. Alarm dates are not published: they come from nightly VNF data.

*This product was made utilizing VIIRS Nightfire (VNF) nightly data produced by the Earth Observation Group, Payne Institute for
Public Policy, Colorado School of Mines.*
