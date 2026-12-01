# OSINT guide: matching heat sites to fields

1. Open `gabon_flares.kml` in Google Earth Pro (free desktop app) or Google Earth web (Projects > Import KML).
   Red = oil-related heat sites (60). Grey/blue/green = sawmills, industry, unknown (ignore for now).
2. Labels read `site_id [complex]`. A complex groups oil sites within ~8 km (likely one field or facility).
   C01 is the biggest flarer over 2012-2024, C38 the smallest.
3. For each complex, starting with C01:
   - zoom in: platform, FPSO (ship shape offshore), or onshore plant with pads and roads?
   - search the operator's maps and reports (BW Energy, Vaalco, Maurel & Prom, Perenco, Gabon Oil Company)
     for the field at those coordinates
   - fill `field`, `operator`, `osint_status` (located / confirmed) in `data/reference/gabon_sites.csv`
4. Priority: the three fields with public production (Dussafu, Etame Marin, Ezanga).
   Those are the ones the model can be tested on.
