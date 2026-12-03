# Review 4: three external reviews reconciled (Dec 2026)

The repository was reviewed independently by ChatGPT and Mistral, then by Claude, each reading the others'
reports. Where they disagreed on a fact about the data, the question was settled by running the test
(`analysis/score_nightly.py`) instead of by argument.

## Points of agreement
1. **p = 0.006 is evidence worth following up, not proof.** The truth list, the corrections and the settings
   were chosen with the events in view, and four settings were tried. Only the prospective record can settle it.
2. **The random-date test needs a matched null.** Uniform random dates ignore when alarms and events happen.
3. **Prospective validation is the next milestone** and needs written rules: frozen rule, timestamped alarms,
   no historical truth added during the window, independent classification, a fixed scoring date.
4. **An alarm is worth something only if it comes before what the operator told the market.**
5. **Alarms need a status**, not just a yes/no match, so that "unexplained" is never read as "undisclosed outage".
6. **The commercial sections of the ChatGPT review (customer table, fusion architecture) are not what this
   project needs now.** They are not wrong, but they are generic and do not help prove the signal.

## Disagreements and how they were settled

| Question | ChatGPT | Mistral | Claude | Settled by |
| --- | --- | --- | --- | --- |
| Does a seasonal null raise or lower the p-value? | Direction not stated | Probably lowers it (events in the cloud season make the test conservative) | Raises it | **Raises it.** Same-season null: p 0.006 to 0.021 on the reviewed list, 0.116 without the after-alarm event. Planned maintenance and alarms both cluster in Aug-Nov, so random same-season dates hit alarms more often |
| Is the bias about clouds? | Yes (clear-pass matching) | Yes | Unknown | **No.** A null matched on clear passes gives the same answer as the uniform one (p = 0.003). The bias is the operators' maintenance calendar, not observation quality |
| How strong is the lead-time evidence? | Not mentioned | Strongest commercial evidence in the repo | One case | **One clean case out of five hits.** Dussafu Q3 2025: alarm 15 Aug, first disclosure 15 Oct (+61 days; not in the 1 Aug H1 release). The other four were announced before the alarm (three planned maintenances flagged in advance, and a first-oil release published four weeks before the alarm). The OPEC+ curtailment of late 2020 was seen 89-127 days before Vaalco reported it, but it is a partial match |
| Is the NRT/archive parity check missing? | Not raised | Essential, add it | | **Already in place** (`parity.yml`, monthly since 3 Dec 2026). Now a written validity condition in the pre-registration |
| Statistical validation score | 6/10 | 6.5-7/10 | | **6/10.** The same-season result removes the margin Mistral gave it credit for |
| Angola or Nigeria first? | Angola (cleaner test) | Not decided | Nigeria, for the number of events | **Open.** What matters is operators that disclose field-level stops. Check Angolan operators' disclosures before choosing |
| Will six months of live alarms settle it? | Yes | Yes | No | **No.** rule-v1 gives 0.9 alarms a year on the three scored fields. Two years will probably give 1-3. Hence the pre-registered "inconclusive" outcome and the case for more fields |

## Changes made in this review
- `src/flarewatch/nulls.py`: same-season and clear-pass-matched nulls (the rule in `nightly.py` is untouched).
- `analysis/score_nightly.py`: three nulls on three event lists, from the committed history.
- `data/reference/outage_truth.csv`: new `found_via` column (`disclosure_search`, `alarm_review`, `after_alarm`).
- `data/alerts/alert_review.csv`: a status and `lead_days` for each of the 14 historical alarms on the scored fields.
- `docs/PREREGISTRATION.md`: window, classification, recall sweep, data validity and success criteria.
- `docs/DATA_SOURCES.md`: provenance for every committed dataset.
- README and RESULTS_v3: headline restated with the range of p-values; Dussafu October 2026 corrected from
  "caught" to "seen, no alarm" (rule-v1 did not fire: too few clear passes).

## Not done, on purpose
- A rule-v2 with a seasonal threshold: it can only be tested on data after the rule-v1 freeze.
- Commercial architecture (API, multi-source fusion, customer segments): after the signal is proven.
- A stricter split of model and dashboard: useful later, no effect on the evidence.
