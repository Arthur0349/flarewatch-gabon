# Review of the unexplained alarms (Dec 2026)

> **Correction, 2 Jan 2027:** the unit called Etame (C01) is M'Bya, a Perenco field. The text below is kept as published, but its
> verdicts on Etame alarms used Vaalco's news and do not stand. See [CORRECTION_ETAME.md](CORRECTION_ETAME.md).

`rule-v1` raised 14 alarm episodes on Etame, Dussafu and Ezanga (2012-2026); 4 matched the v3 truth
list, 10 did not. Each of the 10 was checked against operator filings and press for the 28-day window
before the alarm. Rule for counting: an event only enters the truth list if it is documented
independently of the satellite, and every documented event found during the search was added,
including the ones the alarm missed.

## The 10 alarms

| Alarm (window end) | Field | Finding | Verdict |
| --- | --- | --- | --- |
| 3 Sep - 7 Oct 2013 | Etame | Q3 2013: multi-well drilling and workover programme; Vaalco curtails platform production during rig moves. No dated stop found. | Unexplained |
| 20 Sep 2018 (1 day) | Etame | Q3 2018 production above guidance after the Avouma workovers. Nothing found. | False alarm |
| 9 Oct - 5 Nov 2019 | Etame | Jack-up rig on the Etame platform (Etame 9P appraisal, Sep-Oct 2019) and three wells shut in (Etame 10H, 4H, N. Tchibala 2H). Real activity, but no field stop. | Partial, plausible |
| 2 - 27 Nov 2020, 10 - 12 Dec 2020 | Etame | Vaalco curtailed Q4 2020 production to support Gabon's OPEC+ quota. | Partial, documented |
| 18 Oct - 6 Nov 2024 | Etame | Vaalco: the July 2025 shutdown was the first full-field maintenance since the 2022 FSO; Oct-Nov 2024 liftings normal. | False alarm |
| 2 - 9 Nov 2019 | Ezanga | M&P: no production interruption in 2019. | False alarm |
| 29 Oct - 18 Nov 2018 (rise) | Dussafu | Tortue first oil, September 2018: the known start-up, caught 8 days after the scoring window. | Known event, late |
| 8 - 10 May, 17 - 30 Jun 2023 (rise) | Dussafu | BW Adolo maintenance in February 2023 and tie-in works kept Q1 output low; Hibiscus / Ruche first oil on 10 April 2023, second well mid-June, Q2 output more than doubled. | **Real event** (missing from the list) |

Four of the six clear false or unexplained alarms fall in September to November, the cloudiest months.

## Events added to the truth list
Found while searching, all documented by the operator: Etame 6-day turnaround July 2017, Etame
7-day turnaround September 2021, Etame 6-day FPSO stop early October 2021, Etame staged platform
shutdowns July 2025, Dussafu maintenance Q2 2021 (month not stated), Dussafu maintenance February
2023, Hibiscus / Ruche first oil April 2023. Two partial curtailments are recorded as context and
not scored (`kind = partial`): Ezanga export limits mid-May to August 2018, Etame OPEC+ curtailment Q4 2020.

## Score after the review (`analysis/score_nightly.py`)
| | v3 list (16) | Reviewed list (23) |
| --- | --- | --- |
| Events caught | 4 (random 0.7, p = 0.003) | 5 (random 1.3, p = 0.006) |
| Alarm episodes matching an event | 4 of 14 (29%, random 5%) | 5 of 14 (36%, random 10%) |

The one new hit (Hibiscus start-up) was found after seeing the alarm, which flatters the score; the six
new misses work the other way. The rule itself did not change.

## What it teaches
- Etame's planned turnarounds of 6-7 days are mostly missed (2017, 2021 twice, July 2025 staged).
  Caught: 9 days (2019), 6 days with OPEC+ cuts (2020), 3 weeks (2022). One week is the practical floor.
- Start-ups and returns from long stops are seen well (Tortue 2018, Hibiscus 2023, Atora 2026).
- Most false alarms come from the September-November cloud season: the first candidate for rule-v2 is
  a seasonal threshold, to be tested on data after the rule-v1 freeze, not on these events.

Statuses and lead times for each alarm are now kept in `data/alerts/alert_review.csv`; matched-null results in RESULTS_v3 and docs/REVIEW_4.md.
