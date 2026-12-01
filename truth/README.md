# Truth data

- `production_quarterly.csv`: reported production. Always model on `gross_bopd` (field total), never on working-interest figures.
- `flaring_reported.csv`: operator-reported flaring, to check EOG's flared-volume estimates (`bcm`) per operator.

Coverage gap: satellite monthly data runs to May 2024, these reports cover 2024-2025.
To calibrate we need EITHER older reports (2019-2023: BW Energy and Maurel & Prom annual reports,
same investor-relations pages) OR the nightly VIIRS data for mid-2024 onwards.

Locating hints from the reports (for OSINT):
- Dussafu: ~50 km offshore; FPSO BW Adolo (Tortue field, producing since 2018) and the MaBoMo platform
  (start-up 2024), linked by a 20 km pipeline. MaBoMo started after the 2012-2021 catalog, so it is
  probably NOT in our site list: expect it only in nightly data.
- Ezanga: onshore; M&P names the Onal and Coucal sites; oil leaves by an export pipeline.
