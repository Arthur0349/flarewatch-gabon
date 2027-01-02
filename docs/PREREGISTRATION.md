# Pre-registration: prospective test of rule-v1 (written 3 Dec 2026)

The historical tests cannot settle whether the alarm works: the truth list, the corrections and the
settings were all chosen with the 2012-2026 events in view (docs/RESULTS_v3.md, docs/REVIEW_4.md). This file
fixes, before any prospective alarm exists, what will be counted, when, and what counts as success.
It is changed only by appending dated amendments at the bottom, never by editing the text above them.

## 1. What is frozen
- **Rule:** git tag `rule-v1` (commit `f0693f9`, 3 Dec 2026). `nightly.field_passes`, `nightly.alarms`,
  `nightly.episodes`, the site catalog and the field names used by `python -m flarewatch.live` do not change
  during the test window. A rule-v2 may run beside it, logged with `rule = rule-v2`, and is evaluated separately.
- **Log:** `data/alerts/alerts.csv` is append-only. Rows with `logged_on = backfill` are history; prospective
  alarms are the rows with a real `logged_on` date. The GitHub issue opened for each alarm is its timestamp.
- **Historical truth list:** `data/reference/outage_truth.csv` rows dated before 3 Dec 2026 are not edited or
  added to during the window.

## 2. Window and dates
- **Alarms counted:** episodes whose first alarm falls between 3 Dec 2026 and 2 Dec 2028 (two years).
- **Interim report:** 30 Jun 2027 and 31 Jan 2028. Descriptive only: no success or failure call, no rule change.
- **Final classification:** by 31 Mar 2029, after the operators' Q4 2028 updates.

## 3. Fields
- **Primary:** Etame (Vaalco), Dussafu (BW Energy), Ezanga (Maurel & Prom). These operators publish
  field-level operational news, so an alarm can be checked.
- **Secondary:** all other units. Reported (status counts, alarms per year) but not part of the success call,
  because most have no operator disclosure to check against.

## 4. How alarms are classified (`data/alerts/alert_review.csv`)
Each alarm gets one status, with the evidence and the date of the review:

| Status | Meaning |
| --- | --- |
| `pending` | Not yet reviewed, or the operator has not reported on that quarter yet |
| `confirmed` | An operator disclosure, independent of the satellite, dates a full stop or start-up inside the scoring window (3 days before to 21 days after the event) |
| `partial` | Operator documents a real but partial change (curtailment, some wells shut in) |
| `corroborated` | No operator statement, but other independent evidence (output change, press, vessel movements) supports an event |
| `unexplained` | Nothing found after checking the operator's next quarterly update |
| `false_alarm` | The operator documents normal operations over the window |
| `observation_artifact` | Too few clear passes or a known sensor problem explains the alarm |

`first_disclosure` is the first public statement by anyone (operator, press, regulator) that the event was
planned or under way; `lead_days = first_disclosure - first_alarm`. Positive means the satellite was first.
Advance guidance of a planned maintenance counts as a disclosure.

## 5. How events are found (recall)
Every quarter, within 30 days of the last of the three operators' operational updates, the updates are read
in full and every stop, start-up or curtailment of 5 days or more on the three fields is added to
`outage_truth.csv` with `found_via = prospective_sweep`. An event found only by checking an alarm is added with
`found_via = after_alarm`: it can confirm that alarm (precision) but is left out of recall.

## 6. Data
Lead time is measured on what the daily run actually produced (NRT data). The monthly NRT/archive check
(`analysis/parity_check.py`, `data/alerts/parity.json`) is a validity condition: if a primary field's
detection rate on clear passes differs by more than 0.10 between NRT and archive, or an alarm episode appears
in one and not the other, that period is re-scored on archive data and both results are reported.

## 7. Success criteria (primary fields)
Chance reference, from the historical same-season null: 14% of alarms match an event by luck.

- **Supports the alarm:** at least 3 alarms, at least 30% `confirmed`, and at least one `confirmed` alarm
  with positive `lead_days`.
- **Against the alarm:** at least 3 alarms and 14% or fewer `confirmed`; or at least 3 `prospective_sweep`
  full stops of a week or more on Etame or Dussafu with clear observations, none caught.
- **Inconclusive:** anything else, including fewer than 3 alarms.

Expected volume, stated honestly: rule-v1 raised 0.9 alarms a year on the three primary fields in 2012-2026
(about 12 a year across all 37 units). Two years will probably give 1 to 3 primary alarms, so "inconclusive"
is the most likely outcome. That is why section 3 reports the secondary fields, and why more fields
(Nightfire, Niger Delta) matter for sample size and not only for showing that the method transfers.

## Amendments

### Amendment 1 (3 Dec 2026, before any prospective alarm; after the second ChatGPT and Mistral reviews, docs/REVIEW_5.md)
1. **What "frozen" means in code.** The tag `rule-v1` (`f0693f9`) predates `live.py`, which the daily run uses.
   Between the tag and today, `nightly.py` gained an output column (`satellite`) and a scoring filter; the
   alarm logic did not change. The freeze is now enforced by `tests/test_rule_freeze.py`: CI fails if the
   current code stops reproducing every backfilled rule-v1 episode in `alerts.csv` (177 on 3 Dec 2026).
   The operational code is tagged `rule-v1-live`.
2. **Review history.** `alert_review.csv` is append-only. A reclassification is a new row with `reviewer` and
   `reason`; the latest row per alarm is its current status; the status on 31 Mar 2029 is the one scored.
3. **Reporting.** Precision is reported with an exact 95% interval (Clopper-Pearson), and the number of distinct
   events behind the confirmed alarms is reported next to the number of alarms. "Supports the alarm" also
   requires the confirmed alarms to cover **at least 2 distinct events**: three alarms on one stop are one
   observation.
4. **Observable.** A missed stop counts against the alarm (section 7) only if the field had **at least 4 clear
   passes** in the scoring window, the rule's own minimum. Misses with fewer are reported as "not observable".
5. **Parity.** `parity_check.py` compares passes with outer joins: passes and clear field-passes present in only
   one version are counted and reported, not dropped. The 0.10 detection-rate condition of section 6 is unchanged.
6. **Mechanical scoring.** `analysis/prospective_report.py` computes the outcome as written here
   (`src/flarewatch/prospective.py`, tested in `tests/test_prospective.py`). Before 31 Mar 2029 it prints the
   verdict as interim, for information only.

### Amendment 2 (5 Dec 2026, before any rule-v2 alarm): rule-v2, the Nightfire shadow alarm
1. **Rule.** `src/flarewatch/rule_v2.py`, tagged `rule-v2`. It is rule-v1 with two inputs changed and nothing
   else: (a) the data are VIIRS Nightfire v40 nightly files (NOAA-20 and NOAA-21), one file being one pass;
   (b) the sites are the Nightfire catalog of 5 Dec 2026 (EOG 2012-24 sites plus `extra_sites.csv`, Gabon only,
   the SOGARA refinery excluded per `site_checks.csv`). The clear-pass proxy, `nightly.alarms` and
   `nightly.episodes` run with rule-v1's own parameters; `tests/test_rule_v2.py` fails if they differ. No
   parameter was tuned on Nightfire: 51 nights existed when it was written, too few to tune anything.
2. **rule-v1 is untouched** and remains the primary test of this document. rule-v2 is scored separately, with the
   same fields, window end (2 Dec 2028), classification (section 4), recall sweep (section 5) and success
   criteria (section 7 and amendment 1). Its window starts on 5 Dec 2026: only episodes whose first alarm is on
   or after that date are logged.
3. **Data are collected by hand**, because scripted download is a paid EOG service. Every night downloaded is
   kept and used; a downloaded file is never deleted or left out. Nights not downloaded are simply missing
   passes, which the rule already handles (fewer clear passes, no alarm). Missing data can hide an event, never
   create one. Backfilled nights before 5 Dec 2026 serve only as baseline.
4. **Timestamp.** An alarm can only be logged after the files are downloaded, so lead time is counted from the
   date the episode's hash was committed to `data/alerts/rule_v2_commitments.csv` (the git commit date), not
   from the satellite night.
5. **Licence.** The episode log (unit, kind, dates) is built from nightly VNF data, so it stays local
   (`data/raw/vnf/rule_v2_alerts.csv`) until EOG agrees that alarm dates may be published. Each line carries a
   random salt; the public file holds SHA-256(salt | rule | unit | kind | first alarm). Revealing the salt and
   the line later proves the episode was logged on the commit date. If EOG refuses publication, rule-v2 is
   reported only as counts and classifications, with the hashes as evidence.
6. **Warm-up.** A field needs 20 clear passes in the 120-day baseline before rule-v2 can raise an alarm on it;
   until then its status reads "warming up". This is a property of the rule, not a choice made now.

### Amendment 3 (5 Dec 2026, before any rule-v2 alarm; after the third ChatGPT and Mistral reviews)
1. **Licence horizon.** The EOG academic licence covers one year (to about December 2027); the window runs to
   2 Dec 2028. If Nightfire access ends, rule-v2's window ends on the last night downloaded and it is reported as
   truncated, with the coverage file below. rule-v1 is unaffected. A renewal will be requested from EOG.
2. **Coverage is public.** After each run, `python -m flarewatch.rule_v2` rewrites
   `data/alerts/rule_v2_coverage.csv`: nights downloaded per month and satellite (counts only, no VNF content).
   A missed event is scored "not observable" for rule-v2 if the field had fewer than 4 clear Nightfire passes in
   its scoring window (amendment 1, point 4), and the coverage file shows why.
3. **Declared secondary variant.** `rule-v2-1400k` is rule-v2 counting only detections at or above 1,400 K (the
   Nightfire flare test). It is logged and hashed like rule-v2 under its own name and reported beside it, never
   in its place. On the 54 files of 5 Dec 2026, 1,205 of 1,220 oil-site detections pass the test; the 15 others
   are at 1,133-1,396 K and decide 7 of 528 field-passes, none on the seven named fields.
4. **Lead times of rule-v1 and rule-v2 are not comparable.** rule-v2's clock starts at the commit of the hash
   (amendment 2, point 4), after a manual download; rule-v1's at the daily run. The two are reported separately.

### Amendment 4 (2 Jan 2027, before any prospective rule-v1 alarm): the "Etame" unit is M'Bya
1. **Error.** Unit C01, registered as Etame (Vaalco), is M'Bya (Perenco). Evidence and effect on the historical
   scores: [CORRECTION_ETAME.md](CORRECTION_ETAME.md). Found after the historical scores were known. At that date
   rule-v1 had raised no prospective alarm; rule-v2 episodes had been committed as hashes (`rule_v2_commitments.csv`).
2. **Nothing frozen changes.** Code, site catalog, unit names and thresholds of rule-v1 and rule-v2 stay as registered.
   The log goes on writing "Etame" for C01, including the former Etame ship (C25) merged into it.
3. **Scoring.** An alarm on C01 is an alarm on M'Bya: it is never matched with a Vaalco event. M'Bya joins the
   secondary fields (section 3).
4. **Primary fields** are now Dussafu and Ezanga. Etame is reported as "not observable": FIRMS sees its real sites on
   1.7% of clear passes, and the frozen rules do not judge them as a unit of their own. Its stops are still collected by the quarterly
   sweep, but a missed one does not count against the alarm. No field is added in its place.
5. **Success criteria** (section 7, amendment 1) are unchanged and apply to the two remaining fields. This makes
   "inconclusive" more likely still.
6. **Both readings are published.** `analysis/prospective_report.py` prints the corrected score, used for the verdict, and the
   score as first registered, for transparency.

### Amendment 5 (2 Jan 2027): rule-v2 alarms are published
Correction, same day: this amendment first said that EOG had agreed (amendment 2, point 5). That is not confirmed in writing, and EOG has been asked again.
Meanwhile rule-v2's logged alarms are published, as a beta that will be removed if EOG asks, with their salts in
`data/nightfire/live_alarms.csv`, and each can be checked against the hash committed earlier. Rule, log, lead-time clock (the commit of the hash)
and scoring do not change.
