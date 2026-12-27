# Cloud pilot (01 Sep 2026 to 30 Nov 2026, NOAA-20)

91 nights, 6 steady units (C02, Rabi, Diga5, PG2, C16, C17), 546 unit-nights.

## How well each method separates nights the flare was seen from nights it was not
AUC: 0.5 is chance, 1.0 is perfect.

| Method | AUC |
| --- | --- |
| rule-v1 proxy (clear or not) | 0.67 |
| Cloud mask: share of confident-clear pixels in the ring | 0.72 |
| Cloud mask: share of clear pixels in the ring | 0.76 |
| Cloud mask: mean clear-sky confidence in the ring | 0.80 |

## Detection rate of steady flares by clear-sky confidence

| Mean clear-sky confidence in the ring | Unit-nights | Flare seen |
| --- | --- | --- |
| (-0.01, 0.1] | 295 | 5% |
| (0.1, 0.3] | 52 | 17% |
| (0.3, 0.5] | 50 | 24% |
| (0.5, 0.7] | 30 | 33% |
| (0.7, 0.9] | 36 | 42% |
| (0.9, 1.0] | 83 | 47% |

Seen on nights the mask calls cloudy (confidence < 0.1): 5% (a high share means flares shine through cloud the mask counts as cloud, so the yes/no mask alone would throw away useful nights).
