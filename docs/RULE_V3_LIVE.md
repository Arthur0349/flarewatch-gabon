# rule-v3 live: registration (2 Jan 2027, before any live night)

rule-v3 passed its test on past nights ([RULE_V3.md](RULE_V3.md)). That test showed that it sees stops, late and with false
alarms. This trial asks two new questions: does it still work on nights nobody has seen, and is it ever earlier than public news?
It runs beside rule-v1 and rule-v2 and changes nothing for them ([PREREGISTRATION.md](PREREGISTRATION.md)).

## What runs
- **Rule:** `src/flarewatch/rule_v3.py`, as tested. NOAA-20 only, as tested, with the same flare list.
- **File version:** live nights are v40. The test used v30 only; the rule was chosen on both. v40 may behave a little differently.
- **When:** after each manual download session, `analysis/rule_v3_live.py`.
- **Window:** alarms first raised from 3 Jan to 30 Nov 2027. It stops there because the EOG licence covers one year. If access ends
  earlier, the window ends with the last night downloaded.
- **Scored fields:** in Gabon, Dussafu and Ezanga. In Nigeria, Agbami, Erha, Bonga, Usan, Abo, Yoho, Akpo and EA. Nigeria's regulator
  publishes output for each of these eight every month, so every alarm there can be checked.
- **Other flares:** their alarms are logged too, and give the chance rate. Angola and Zafiro are reported only: no monthly figure by
  field was found for them.
- **Not testable at the start:** Yoho, offline since a fire in September 2025, until its flare is back.

## Timestamps
Alarm dates come from nightly VNF data, so the log stays local. For each new alarm, `data/alerts/rule_v3_commitments.csv` receives
SHA-256(salt | rule | unit | kind | first alarm). The commit date is the date of the alarm for any claim of being early.

*Added 2 Jan 2027, before any live night:* publication of alarm dates awaits EOG's written confirmation (this note first said that they had
agreed). In the meantime, as a beta that will be removed if EOG asks, alarms on the ten scored fields are also published
with their salts in `data/nightfire/live_alarms.csv`; alarms on other flares stay hashes, with their number given. Rule, scoring and clock do not change.

## What counts as a stop
Searched every quarter for all ten fields, whether or not an alarm was raised:
- **Nigeria:** a month with output at or below 60% of the median of the six months before it. Months in a row are one stop. The window is
  the calendar months, or the exact days if a public source gives them.
- **Gabon, and Nigeria where a source gives dates:** a stop or major cut of at least 10 days stated by the operator, a partner or
  the press.

Caught, observable and chance mean the same as in RULE_V3.md.

## Reading
One reading, in January 2028, with totals published either way.

**Pass** needs all three:
1. at least half of the observable stops caught;
2. less than a 5% probability of catching that many by chance;
3. at least 30% of the alarms on scored fields matching a stop.

**Inconclusive** with fewer than 5 observable stops. That is a real possibility: the same kind of count gave nine events in 17 months
on nine of these fields in 2025-26. **Fail** otherwise.

**Being early is reported separately**, for each caught stop: days between the commit of its hash and the first public mention found.
It does not decide the verdict. Claiming an information edge needs at least 3 unplanned stops caught before any public mention.

Any count given before January 2028 is a progress report, not a verdict.
