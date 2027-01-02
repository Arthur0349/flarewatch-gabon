# rule-v2 on past Nightfire nights: fixed before the data was seen (2 Jan 2027)

Can the Nightfire alarm catch stops that are already known? Waiting for live data would take until late April 2027 before
the first answer. This test uses past nights instead. It is exploratory: the events are known, and it does not replace
the live test in [PREREGISTRATION.md](PREREGISTRATION.md). Code: `analysis/nightfire_backtest.py`.

## What is tested
- **Rule:** rule-v2 exactly as frozen on 5 Dec 2026: same code, same settings.
- **Nights:** every night from 1 Feb 2025 to 4 Dec 2026, NOAA-20 only. The rule needs 148 days of history, so alarms count
  from **28 Jun 2025**. The last night is the day before rule-v2 went live.
- **Gabon:** rule-v2's own site list. Scored fields: Dussafu and Ezanga. Etame is not scored
  ([why](CORRECTION_ETAME.md)).
- **Nigeria:** the upstream flares of EOG's 2012-21 catalog between 3 and 6 N, 4 and 8.6 E, joined into one unit when less
  than 8 km apart, the smallest gap between two Gabon units. 212 flares, 120 units. Scored fields: Agbami, Erha, Bonga, Usan, Abo, Yoho, Akpo.
  The list stays local because it comes from EOG's catalog. Its SHA-256 is in the code.
- **One field left out**, before any past night was seen: its only known drop has no public explanation and its recent output
  was not found, so its alarms could not be checked.

## Events: nine
`data/reference/nightfire_backtest_events.csv`, with sources. Three in Gabon, six in Nigeria.

| Field | Event window | What happened |
| --- | --- | --- |
| Dussafu | 1 Jul to 30 Sep 2025 | Three weeks of maintenance, month not stated |
| Yoho | from 27 Sep 2025 | Platform fire, offline for about a year |
| Usan | Sep and Oct 2025 | Output down to 69%, then 19% of normal |
| Erha | Nov and Dec 2025 | Planned maintenance |
| Agbami | Nov and Dec 2025 | Planned maintenance |
| Ezanga | Nov and Dec 2025 | Pipeline problems: a cut, not a stop |
| Bonga | 1 Feb to 6 Mar 2026 | Planned maintenance |
| Erha | 8 to 31 Jul 2026 | Loading buoy damaged |
| Dussafu | Oct 2026 | Two weeks of maintenance |

A single year of nights would allow alarms only from late April or May 2026 and leave two of these nine.

## Scoring
- **Caught:** a "drop" alarm on that field starts between 3 days before the window and 21 days after it. An alarm that
  started earlier does not count, even if it is still running.
- **Observable:** on at least one day in that period the rule could have raised a drop (at least 4 clear passes in 28 days,
  20 in the baseline, flare normally seen on at least 40% of them). Other events are neither caught nor missed.
- **False alarm:** any other drop alarm on the nine scored fields, whatever the explanation. Rises are not scored.
- **Chance:** the other flares of the same country, on the same dates. If clouds or the change of file version make many
  flares drop at once, chance goes up by as much. Some of those flares may really have stopped, which makes the test stricter.

## Pass mark
**Pass** needs all three:
1. at least half of the observable events caught;
2. less than a 5% probability of catching that many by chance;
3. at least 30% of drop alarms matching an event, the share the live test asks for.

**Inconclusive** if fewer than 6 events are observable. **Fail** otherwise.

- If it passes: rule-v2 also runs live on the Nigerian fields, as a separate trial.
- If it fails: it does not run there. rule-v2 goes on unchanged in Gabon, where its live test is already registered.
- "Better than the free NASA data" needs at least **6 events caught**. rule-v1 on FIRMS catches 5 of these nine under
  the same definition (Dussafu 2025, Erha twice, Usan, Yoho), with 10 drop alarms.
- It is scored once. No setting changes afterwards, and the result is published either way, as totals.

## Two file versions
EOG changed its processing during the period: v30 files up to 7 Dec 2025, v40 from 8 Dec 2025. They are not equivalent:
- v40 corrects for the atmosphere and has new detectors meant to find weaker sources
  ([EOG](https://eogdata.mines.edu/products/vnf/vnf_v40.html)). If v40 sees more, a stop is harder to catch for a while after the change.
- In the two sample files, every v40 detection has a temperature, against 56% in v30 (82% in West Africa). rule-v2 counts
  detections without one. The 1,400 K variant does not, and is reported beside it for information only.
- Both name files by UTC day, so a night has the same date in both.

The two samples are 15 months apart, so they cannot show whether v40 sees the same flare more often. Few nights, if any, exist
in both versions. So the check is built into the scoring:
- From 8 Dec 2025 to 3 May 2026 the alarm compares v40 nights with some v30 nights. If the unscored flares raise drops in that period
  at more than **twice** their usual rate, its alarms and events are left out. Five events would remain: inconclusive.

## Why one satellite
On simulated nights with these event dates, NOAA-20 alone passed as often as NOAA-20 and NOAA-21 together (29 and 27 times
of 30 when the alarm worked, 0 of 30 when nothing stopped), with about half the false alarms and half the files. In two
cloudier simulations both were mostly inconclusive. The simulation used no real detections, and the 30% mark was chosen with its help. The live rule-v2
uses both satellites, so its false alarm rate can be higher than the one measured here.

## What was already known
- The Nigerian stops were used on 1 Jan 2027 to test rule-v1 on FIRMS. Their dates in the sky, and that several flares went dark,
  were known when this was written. Usan's window starts in September because official output had already fallen; FIRMS also showed it dark then.
- rule-v2's settings come from rule-v1 and were not changed for Nigeria.
- About 40 NOAA-20 nights of the period were already downloaded and looked at for Gabon, one night in twelve, to find and check flares.
- The flares and events were picked because they can be checked. Nine events cannot prove the alarm works everywhere.

## Running it
1. Download: `python3 tools/vnf_session.py --from 2025-02-01 --to 2026-12-04 --sats j01`
2. Add Nigeria to the nights stored with Gabon only: `python3 tools/vnf_session.py --widen --to 2026-12-04 --sats j01`
3. `PYTHONPATH=src python analysis/nightfire_backtest.py --check` counts the files and shows no result.
4. `PYTHONPATH=src python analysis/nightfire_backtest.py` scores once and refuses a second run.

Every planned night must be held or marked "Absent". `python -m flarewatch.rule_v2` is not run between steps 1 and 4.
The past nights also end the live rule's warm-up, as amendment 2 allows.

## Amendment 1 (2 Jan 2027, files downloaded, nothing scored yet)
1. **Readiness check only.** The check refused to start because 16 nights held no detection outside Gabon. It took them for
   nights stored with the old Gabon box. Most had just been downloaded with the wider box and have nothing there. They are
   now recognised from the download log. Such a night counts as not clear in Nigeria, so it cannot create an alarm there. The rule, events, chance
   test and pass mark are unchanged.
2. **Nights without data.** 28 of the 672 nights are marked absent. For 14 of them EOG has a file with no detection at all:
   3-5, 11-13, 15-17 and 19-21 February, 20 March and 26 May 2026. Twelve fall inside Bonga's stop (1 Feb to 6 Mar 2026), which is
   therefore harder to catch. No other satellite is added to make up for it.

## Amendment 2 (2 Jan 2027, still nothing scored)
The first scoring run stopped with an error while reading the Nigerian detections, before any result was computed or shown: the
reader could not handle a file without detections. Fixed in the reader, with a test. Nothing else changed.

## Result: fail (scored once, 2 Jan 2027, 08:08 UTC)
| | Needed | rule-v2 |
| --- | --- | --- |
| Observable events | 6 | 8 of 9 (Bonga was not) |
| Caught | at least half | **5 of 8** |
| Probability of doing as well by chance | under 5% | **2.7%** (2.1 expected) |
| Drop alarms matching an event | at least 30% | **5 of 17 (29%)** |

- **The third condition is missed by one alarm, so the test fails.** rule-v2 does not go live in Nigeria. It goes on unchanged in
  Gabon.
- **No better than the free data:** rule-v1 on FIRMS also catches 5 of the nine events, with 10 drop alarms instead of 17.
- **By country:** Nigeria 4 caught of 5 observable, 13 alarms. Gabon 1 of 3, 4 alarms.
- **Version change:** the other flares dropped at 1.07 times their usual rate around it, well under the limit of 2.
- **1,400 K variant, for information only:** 5 of 7 caught, 6 of 17 alarms matching (35%). It would have passed, but it was
  declared beforehand as information, so it does not change the verdict.

Seen afterwards, so an idea and not a finding: 9 of the 12 unmatched alarms start between mid-May and the end of August 2026.
Cloud in the Nigerian rainy season is a possible cause. It was not tested, and those alarms were not checked against output figures.
Alarm dates are not published: they come from nightly VNF data.

*This product was made utilizing VIIRS Nightfire (VNF) nightly data produced by the Earth Observation Group, Payne Institute for
Public Policy, Colorado School of Mines.*
