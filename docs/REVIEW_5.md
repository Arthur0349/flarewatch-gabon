# Review 5: second ChatGPT review, Mistral's check of it, Claude (Dec 2026)

ChatGPT reviewed the repository after review 4; Mistral checked that review against the code; Claude checked
both. Code-level claims were verified in the repository before being accepted.

## Consensus
- **Verdict (all three):** a well-engineered, self-critical prototype whose predictive value is promising but not
  established. Statistical evidence stays at 6/10.
- **The honest p-value is a range:** 0.02 to 0.12 depending on the null. Mistral is right that ChatGPT's "considerably
  weaker" merges two separate corrections: same-season alone gives p = 0.021 on the reviewed list; 0.116 needs
  the after-alarm event removed as well.
- **Day-dated events (Mistral):** significance rests on long stops known to the month or quarter. On events dated
  to the day the alarm is no better than chance (v3 list 1 of 10, p = 0.34; reviewed list 2 of 12, same-season
  p = 0.25). Already in RESULTS_v3; it confirms the "a week or more" limit.
- **No more historical tuning.** This is the last methodology round before the prospective window. From here,
  changes are new data (Nightfire, quarterly sweep) or a separately logged rule-v2, never edits to rule-v1.

## ChatGPT points accepted and done
| Point | Verified | Done |
| --- | --- | --- |
| Parity check drops passes missing from one version (inner join) | Yes, `how="inner"` in `parity_check.py` | Outer joins, one-sided passes counted (`src/flarewatch/parity.py`, `tests/test_parity.py`) |
| Classifications overwrite each other | Yes, one row per alarm | `alert_review.csv` append-only with `reviewer` and `reason`; latest row is current (amendment 1.2) |
| Three alarms may not be three observations; report uncertainty | | Distinct events and a Clopper-Pearson interval in the report; "supports" needs 2 distinct events (amendment 1.3) |
| Location confidence is not operator confidence | Partly: mixed in one text column | `facility_confidence` and `attribution_confidence` columns in `field_matches.csv` |

## Found while checking, missed by both reviews
**The frozen tag did not cover the code the robot runs.** `rule-v1` points to `f0693f9`, before `live.py` existed,
and `nightly.py` changed after it (an output column and a scoring filter, not the alarm logic). Mistral noted the
tag's commit and called it fine. Formally it was not: nothing stopped the live rule from drifting away from the
tag. Now `tests/test_rule_freeze.py` makes CI fail unless the current code reproduces all 177 backfilled
rule-v1 episodes, and the live code gets its own tag, `rule-v1-live` (amendment 1.1).

## Accepted, deferred on purpose
- **Visibility proxy (ChatGPT P0).** A pass exists only if something in the box was detected, and "clear" for a
  field is inferred from its neighbours. A real concern, but rule-v1 cannot change during the window. What can
  be done now is done: "not observable" is defined (fewer than 4 clear passes, amendment 1.4) and the daily
  status already separates `cloudy` from `normal`. Satellite cloud masks belong to a rule-v2 run in parallel,
  together with Nightfire once the licence arrives (Nightfire already counts clear observations per month).
- **Independent benchmark of shutdowns (ChatGPT).** Mistral's objection holds: a list built after the fact
  inherits the same selection problem. The pre-registered quarterly sweep (`found_via = prospective_sweep`) is the
  defensible version.

## Changes in this review
`src/flarewatch/parity.py`, `src/flarewatch/prospective.py`, `analysis/parity_check.py`,
`analysis/prospective_report.py`, `data/alerts/alert_review.csv`, `data/reference/field_matches.csv`,
`docs/PREREGISTRATION.md` (amendment 1), tests `test_parity.py`, `test_prospective.py`, `test_rule_freeze.py`,
`test_alert_review.py`, `test_reference_data.py`.
