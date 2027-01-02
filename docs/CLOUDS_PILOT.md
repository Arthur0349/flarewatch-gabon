# Cloud pilot (08 May 2023 to 31 Dec 2026, NOAA-20)

888 nights, 4 steady units (Etame, C02, Rabi, Diga5), 3499 unit-nights.

## How well each method separates nights the flare was seen from nights it was not
AUC: 0.5 is chance, 1.0 is perfect.

| Method | AUC |
| --- | --- |
| rule-v1 proxy (clear or not) | 0.68 |
| Cloud mask: share of confident-clear pixels in the ring | 0.68 |
| Cloud mask: share of clear pixels in the ring | 0.73 |
| Cloud mask: mean clear-sky confidence in the ring | 0.84 |

## Detection rate of steady flares by clear-sky confidence

| Mean clear-sky confidence in the ring | Unit-nights | Flare seen |
| --- | --- | --- |
| (-0.01, 0.1] | 2180 | 6% |
| (0.1, 0.3] | 359 | 21% |
| (0.3, 0.5] | 247 | 43% |
| (0.5, 0.7] | 157 | 50% |
| (0.7, 0.9] | 191 | 52% |
| (0.9, 1.0] | 365 | 65% |

Seen on nights the mask calls cloudy (confidence < 0.1): 6% (a high share means flares shine through cloud the mask counts as cloud, so the yes/no mask alone would throw away useful nights).
