# Gabon in detail

The project began in Gabon, where operators publish when a field stops. This page keeps the first findings there and the evidence for each
site. The names now used everywhere are in [`west_africa_flares.csv`](../data/reference/west_africa_flares.csv): where the two differ,
that table is the later one.

## First findings (monthly heat and dated events)

Flares reveal **big on/off events**, not production levels or moderate disruptions.

| Event | What the satellite shows | Result | Lead vs announcement |
| --- | --- | --- | --- |
| Dussafu (BW Energy) first oil, Sept 2018 | A new flare appears that month | Caught |  |
| Etame (Vaalco) production ship removed, 2022 | Its flare goes dark for good | Caught |  |
| Etame shut-in to connect a new storage vessel, late 2022 | The 4 flares are M'Bya's, not Etame's | Withdrawn (was: Caught) |  |
| Dussafu output +20%, 2025 | Flare heat +80% | Right direction |  |
| Etame output -9%, 2025 | The heat measured was M'Bya's | Withdrawn (was: Wrong direction) |  |
| Ezanga (Maurel & Prom) pipeline problems, Nov-Dec 2025 | No change | Missed |  |
| Dussafu annual maintenance (3 weeks), Q3 2025 | Flare almost dark Aug-Sep (1 of 23 clear passes in Aug) | Caught | ~6 weeks (BW Energy disclosed it 15 Oct 2025) |
| Dussafu well shut in (pump failure), Q3 2026 | Flare heat falls through the summer | Right direction | |
| Dussafu maintenance moved to October 2026 | No detection in October, but only 5 clear passes: rule-v1 raised no alarm | Seen, no alarm | None (disclosed mid-month) |

Lead time is counted conservatively, from the end of the month the satellite shows the event. Note the 2025
maintenance was annual, so its occurrence was expected: the satellite pinned down its timing.

Estimating barrels from flare heat does worse than a naive average (32-43% error against 16-23%):
operators keep changing how much gas they flare rather than reuse, so flaring drifts away from oil output.
Details: [`RESULTS_v1.md`](RESULTS_v1.md) (2012-2023) and [`RESULTS_v2.md`](RESULTS_v2.md) (2024-2026).

## Sites identified (OSINT)

72 oil flare sites are tracked: 58 from the EOG 2012-24 catalog (the SOGARA refinery group, 2 more, is left out) and
14 found since (Nightfire nightly data or
Sentinel-2, each checked on imagery; [`data/reference/extra_sites.csv`](../data/reference/extra_sites.csv)).
Two confidence levels are kept apart: is it an oil facility, and which field and operator is it.

| Field | Operator | How it was identified | Confidence (field) |
| --- | --- | --- | --- |
| M'Bya platforms (C01), first published as Etame | Perenco (World Bank list) | Platform at all 4 sites; World Bank flare list and two published field maps | Medium |
| Etame Marin, former production ship (C25) | Vaalco | Flare dark since the ship left in October 2022 | Medium |
| Dussafu, FPSO BW Adolo (C28) | BW Energy | Flare first appears the month of first oil | High |
| Ezanga central production facility (C11) | Maurel & Prom | Map label "Centre de Production M&P" at the site | Medium |
| Atora production facility (C19) | Assala / Gabon Oil Company | Operator maps | High |
| Rabi, Rabi-Kounga licence (C03) | Assala Gabon per GEM | Field point in GEM's extraction tracker 0.8 km from the site | Medium |
| Toucan (C17) | Assala (map label) | Map label on the plant, large flare | Medium |
| Mboumba (C16) | Gabon Oil Company (map label) | Map label "Site Onshore MBOUMBA GOC" | Medium |
| Gonelle (C06), Grondin (C21), Barbier (C24), Mandaros (C27), Pageau (C30), Hylia (X03) | Perenco | Platform seen at the flare, listed position of the field 0.2 to 0.9 km away | Medium |
| Oguendjo platforms B and C (C23, X07) | Perenco | Platform at each flare, listed platform positions 0.9 and 0.4 km away | Medium |
| Tchatamba (C08) | Perenco | Two platforms at the flare, listed position 0.8 km away | Medium |
| Baudroie (C04) | TotalEnergies EP Gabon | Platform at the flare, listed position 0.4 km away | Medium |
| Baliste (C04), Pelican (C05), Octopus (C30) | to check | Platform at the flare, listed position 0.2 to 0.4 km away | Medium (operator low) |
| Torpille (C05) | TotalEnergies EP Gabon | Platforms 0.4 km from the flare, listed position 1.7 km away: probable | Medium |
| Etame Marin, platform N5 (X05) | Vaalco (probable) | Platform and ship near the flare, listed terminal 2.2 km away: probable | Medium |
| Koula (C02) | Assala / Gabon Oil Company | Plant at the flare, Wikimapia label 0.4 km away | Medium |
| Rabi outlying pads (C03) | Assala Gabon per GEM | Pads run on from the central station: probable | Medium |
| Batanga (C18) | Perenco | Plant next to the label "Cite Batanga", listed in Perenco's 2023 report | Medium |
| Avocette (C15) | to check | Map label on the plant, flare pit | Medium |
| Coucal (C29) | Perenco or Maurel & Prom (two labels) | Map labels on two plants 1 km apart; Perenco reports a turbine at Coucal | Medium (operator low) |
| Ganga / Diga well pads (C09) | Perenco (public sources) | Flare pit next to "Camp vie de Ganga (Diga)" | Medium |
| Diga5 (C09) | Perenco (probable) | OpenStreetMap label 0.2 km from the flare | Medium |
| Gamba terminal (C31) | to check | Tank farm with a flare: reflects several fields, not one | Medium |
| PG2, Port-Gentil peninsula (C13) | Total Gabon per map label | Map label at the site | High (location) |

Another 19 oil facilities (23 flare sites) are confirmed on imagery but not tied to a field: offshore platforms C04
(2 sites), C07 (Anguille area, unconfirmed), C10, C12, C22, C25b, C36, C38, P2 and X06, onshore sites C02 (2 sites),
C03 (1 site), C09 (1 site), C14, C26, C33 and C35, and new flare sites N1 and N2. Four weak catalog sites have no
identification yet.
A name here is a match between a flare and a published position or map label, not a confirmation by the operator,
so nothing matched that way is rated above medium. Weak guesses are marked "unconfirmed" or left out.
**Correction (Dec 2026):** the coastal hot spot near Cap Lopez, first ruled out as waste burning, is a
flare: Nightfire measures about 1,580 K there and imagery shows a flare pit. Full evidence:
[`data/reference/field_matches.csv`](../data/reference/field_matches.csv). The extra sites are used for display and
Nightfire only: the frozen rule-v1 still uses the EOG catalog alone, so its alarms are unchanged. No frozen rule
reads `field_matches.csv`.

Position references: [MarineLink](https://ports.marinelink.com/), [ShipNext](https://shipnext.com/),
[GEM](https://globalenergymonitor.org/) (CC BY 4.0), OpenStreetMap contributors (ODbL) and
[Wikimapia](http://wikimapia.org/) (CC BY-SA). Their coordinates are not copied here, only the distance to our flare
and a link. Contains modified Copernicus Sentinel data 2024-2026.
