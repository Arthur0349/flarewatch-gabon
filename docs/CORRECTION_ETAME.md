# Correction: the "Etame" flares are M'Bya (2 Jan 2027)

Complex **C01** (sites 1367, 1306, 1294, 1257) was published as Vaalco's Etame Marin platforms. It is
**M'Bya, operated by Perenco**. The frozen alarms on "Etame" therefore followed one company's flares and were
checked against another company's news. The alarm code has not changed; the published scores on Etame do not stand.

## Evidence
| Test | The four C01 flares | Real Etame |
| --- | --- | --- |
| Distance to the two Vaalco platforms surveyed by Friedlander et al. (2014, [table 1](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC4118950/)) | 38 to 64 km | 11 and 15 km from site 1281 |
| Distance to the coast | about 8 to 13 km | Vaalco: about 20 miles (32 km) offshore ([2016 10-K](https://www.sec.gov/Archives/edgar/data/894627/000089462717000017/egy-20161231x10k.htm)) |
| M'Bya oil terminal, [listed position](https://taxprice.org/ports/gabon/m-bya-oil-terminal/) (source not stated there) | 3 to 9 km | 47 km |
| World Bank flare list 2012-2025 | M'Bya, Perenco | |
| Offshore magazine field maps, 2004 and 2012 | inside or within about 1 km of M'Bya | |

Two more points agree. Avouma and Ebouri lie about 10 miles south-east and 7 miles north-west of Etame
([Offshore Technology](https://www.offshore-technology.com/projects/etameoffshorefield/)): the two surveyed Vaalco
platforms sit at those places around site 1281. And site 1281 went dark in October 2022, when Etame's production
ship left. Real Etame sites: 1281 (the former ship), 90009, and probably 1260. No Perenco document with coordinates
was found, and the field maps were aligned by hand to about 1 to 2 km.

Origin of the error: the platforms were matched to Etame from their general area ("offshore Mayumba") and from a
dim spell in late 2022. The operator was rated "probable" and the check on a Vaalco map was still open when the
rules were frozen.

## What changes
Reproduce with `PYTHONPATH=src python analysis/etame_correction.py` (about 10 minutes). Chance is the same-season null, 2,000 draws.

| Nightly alarm, rule-v1 | As published | Corrected |
| --- | --- | --- |
| Events listed before the alarm review | 4 of 16 (p = 0.012) | 1 of 16 (p = 0.14) |
| Reviewed list | 5 of 23 (p = 0.021) | 2 of 23 (p = 0.008) |
| Reviewed, without the event found after its alarm | 4 of 22 (p = 0.12) | 1 of 22 (p = 0.15) |
| Dussafu and Ezanga only, same three lists | | 1 of 10 (p = 0.15), 2 of 13 (p = 0.006), 1 of 12 (p = 0.15) |

The low p on the reviewed list rests on Hibiscus first oil, an event found only because the alarm pointed to it.
Without it, **the historical record does not show that the alarm beats chance**. The three "caught" Etame events
(August 2019, September 2020, September 2022) were alarms on M'Bya and are withdrawn.

**FIRMS cannot watch Etame.** The catalog's real Etame sites (C25) are seen on 1.7% of clear passes, against 40% for
M'Bya. rule-v1 needs a baseline of 40% before it can raise a drop, so none of Etame's ten events was testable.

**Monthly version** (`score_outages.py`): 4 of 12 events caught before and after the correction, and the August 2019
Etame stop shows on the real site. Chance falls from 2.0 to 0.8 because there are fewer alarms (p = 0.11 to 0.004). On the longer
reviewed list it is 4 of 20 (p = 0.10), down from 8 of 20. These are after-the-fact scores on a faint flare, not a new result.

| Scored event | Before | Now |
| --- | --- | --- |
| Etame production ship removed, 2022 (site 1281) | Caught | Caught: this site is the real one |
| Etame shut-in, late 2022 (C01) | Caught | Withdrawn |
| Etame output -9%, 2025 (C01 heat +24%) | Wrong direction | Withdrawn |

Not affected: every Dussafu, Ezanga and Atora result, including the 2025 Dussafu maintenance, and the cloud rule's
failure. In [NIGHTFIRE.md](NIGHTFIRE.md) the row "Etame" counts M'Bya's flares; the comparison of the two sensors holds.

## What does not change
rule-v1, rule-v2, `alerts.csv` and the historical truth list are as they were. The log keeps calling C01 "Etame", because
field names are part of the freeze; the dashboard shows M'Bya. How the live test is scored from now on is in
[PREREGISTRATION.md](PREREGISTRATION.md), amendment 4.
