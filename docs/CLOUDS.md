# Clouds: reading visibility from the cloud mask (research)

**Question.** rule-v1 and rule-v2 decide that a pass is "clear" for a field when enough nearby active flares
are seen on it. Clouds are local, so this proxy is coarse. Does the VIIRS cloud mask of the same overpass
tell better whether a flare *could* have been seen?

**Data.** NASA's VIIRS cloud mask continuity product (`CLDMSK_L2_VIIRS_NOAA20`, 6-minute swaths, 750 m),
public, downloaded with a NASA Earthdata token. One night granule (about 01:00 UTC) covers all of Gabon.
`flarewatch.clouds` keeps, for each site and pass, a ring from 1.5 to 8 km around it: the share of
"confident clear" and "clear" pixels and the mean clear-sky confidence. The flare pixel is left out, since
the mask tends to call a hot flare "cloud".

**First look (one night, 20 Dec 2026, NOAA-20).** The mask called the rings of 57 of 60 sites cloudy
(no clear pixel), yet FIRMS saw flares that night at Rabi, PG2 and Diga5. Either flares shine through cloud
the mask counts as opaque, or the cloud was thin. One night proves nothing; it says the yes/no mask alone is
probably too strict, and the continuous confidence is the thing to test.

**Pilot.** Run the `cloud-backfill` workflow (Actions tab) for September to November 2026, then
`analysis/cloud_eval.py` writes `docs/CLOUDS_PILOT.md`: for steady flares, how well the proxy and the mask
separate nights the flare was seen from nights it was not (AUC), and the detection rate by clear-sky
confidence. If the mask beats the proxy clearly, a rule-v3 that weights each night by its visibility will be
written, frozen and tested live like the others. rule-v1 and rule-v2 do not change. Any backtest of a v3 on
past events is exploratory, since those events are already known.
