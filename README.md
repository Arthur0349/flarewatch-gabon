# Flarewatch Gabon

Estimating Gabon oil field output from space: nightly satellite flare detections
(VIIRS Nightfire) mapped to fields, calibrated against operators' reported production.
Pilot for a wider West African supply-risk monitor (Nigeria next).

## Setup

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
PYTHONPATH=src pytest -q          # synthetic test, should pass before any real data
```

## Workflow

1. Download VIIRS Nightfire nightly CSVs (free account at eogdata.mines.edu) into `data/raw/`.
   Start with ONE month. Check the header against `vnf_columns` in `config/settings.yaml`.
2. `PYTHONPATH=src python -m flarewatch.pipeline` builds `data/processed/` (sites, nightly, monthly, dark sites).
3. Open `data/processed/sites.csv`, find each site on imagery, and record it in `config/fields.yaml` (OSINT).
4. Add reported production to `data/truth/production_quarterly.csv`, converted to a gross basis.
5. Fit and score with `flarewatch.model.fit_and_score` (train on older quarters, test on newer).
6. `streamlit run app/streamlit_app.py`

## Structure

| Path | Role |
| --- | --- |
| `config/settings.yaml` | Region box, column names, filters, thresholds |
| `config/fields.yaml` | Flare-to-field map (the OSINT file) |
| `data/truth/` | Reported production with sources |
| `src/flarewatch/` | ingest, cluster, aggregate, model, pipeline |
| `app/` | Streamlit dashboard |
| `tests/` | Synthetic end-to-end test |

## Known limits

- A night with no detection may be cloud, not a dead flare: dark flags are "to check" until a cloud mask is added.
- Gas capture (for example LNG projects) cuts flaring without cutting oil: the model will drift; watch the error per field.
- Operator figures mix gross, working-interest and net bases: convert to gross before fitting.
