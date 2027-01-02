"""How names, sightings and alarms are made, and who made them."""

import streamlit as st
import ui

ui.head("Method", "How a light seen from space becomes a named field, and how a dark flare becomes an alarm.")
a, b = st.columns(2, gap="large")
a.markdown("""
#### From a light to a name
1. Flare positions come from the Earth Observation Group's catalog, plus a few found since in Gabon.
2. Each one is looked at on Sentinel-2 images: is there a ship, a platform or a plant?
3. Published positions, maps and lists are compared with it.
4. A name is **confirmed** when the facility is visible and an independent source puts that field within about 1.5 km, or draws it there. With one source it stays **probable**. Dussafu is the one exception: its flare first lit in the month of first oil.

A confirmed name is a match between a flare and published sources. The operators did not confirm it.

#### From a flare to an alarm
1. A satellite pass counts as **clear** when enough neighbouring flares were seen on it.
2. Over 28 days, the flare's sightings are compared with its own previous 120 days.
3. If it is seen far less than usual, the rule raises an alarm.
4. rule-v3 also allows for haze, counts only hot detections (1,400 K and above) and waits for seven days in a row.
""")
b.markdown(f"""
#### How it is kept honest
- **Rules are frozen.** Once published, a rule never changes. A better idea gets a new number.
- **Tests are written first.** What counts as caught, and the pass mark, are public before the data is downloaded.
- **Every test is scored once** and published, including the failures.
- **Alarms are timestamped.** The fingerprint of each alarm is public before anyone can check it.
- **Mistakes stay visible.** See the [Etame correction]({ui.DOCS}CORRECTION_ETAME.md).

#### What it cannot do
- Measure output: operators change how much gas they burn.
- See stops shorter than about two weeks, or faint flares under cloud.
- Explain a stop. Only news and official figures can.
- Warn in real time: Nightfire is downloaded weekly and the alarm needs about three weeks of dark nights.
""")
ui.html(f"""<div class="panel about"><div class="who">Arthur Lesbaudy</div>
<div class="what">Business graduate (UTS Sydney, 2026), joining CMA CGM in Abidjan in 2027, then INSEAD's Master in Management. Flarewatch is an independent
project with one question: can open satellite data show what African oil fields are doing, early enough to matter to a commodity desk?<br>
<a href="{ui.LINKEDIN}" target="_blank">LinkedIn</a><a href="{ui.GITHUB}" target="_blank">Code on GitHub</a></div></div>""")
