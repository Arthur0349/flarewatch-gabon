# Cloud pilot (01 Sep 2026 to 31 Dec 2026, NOAA-20)

122 nights, 6 steady units (C02, Rabi, Diga5, PG2, C16, C17), 732 unit-nights.

## How well each method separates nights the flare was seen from nights it was not
AUC: 0.5 is chance, 1.0 is perfect.

| Method | AUC |
| --- | --- |
| rule-v1 proxy (clear or not) | 0.63 |
| Cloud mask: share of confident-clear pixels in the ring | 0.69 |
| Cloud mask: share of clear pixels in the ring | 0.74 |
| Cloud mask: mean clear-sky confidence in the ring | 0.80 |

## Detection rate of steady flares by clear-sky confidence

| Mean clear-sky confidence in the ring | Unit-nights | Flare seen |
| --- | --- | --- |
| (-0.01, 0.1] | 432 | 6% |
| (0.1, 0.3] | 67 | 24% |
| (0.3, 0.5] | 61 | 31% |
| (0.5, 0.7] | 40 | 30% |
| (0.7, 0.9] | 40 | 48% |
| (0.9, 1.0] | 92 | 46% |

Seen on nights the mask calls cloudy (confidence < 0.1): 6% (a high share means flares shine through cloud the mask counts as cloud, so the yes/no mask alone would throw away useful nights).
