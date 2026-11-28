# GeoErosion AI — Assam Soil Erosion Risk Mapping & Monitoring (NESFIC-D-07)

Full-stack prototype for **Stream 1 · NESFIC-D-07 (Soil Conservation Department, Government of Assam)**.

## Features
- **Modified RUSLE + Gradient Boosting Engine** ([app/rusle_engine.py](app/rusle_engine.py)): Computes $R \times K \times LS \times C \times P$ across 24 Assam micro-watersheds (including 12 pilot watersheds in Kamrup Rural, Goalpara, and Karbi Anglong) over 4 seasonal epochs, with 5-fold cross-validated Gradient Boosting risk classification and BFAST-style NDVI trend detection.
- **FastAPI Backend & SQLite Persistence** ([app/main.py](app/main.py), [app/database.py](app/database.py)): Serves overview KPIs, watershed drill-down time-series, OGC-ready GeoJSON & CSV exports, field verification task assignments, offline-synced geo-tagged observations, and audit logs.
- **GIS Web Dashboard & Offline-First Field Companion** ([static/index.html](static/index.html), [static/app.js](static/app.js)): Interactive Leaflet polygon risk map, priority ranking table, Chart.js trajectory charts, native `<dialog>` task assignment, and an offline-capable Mobile Field Companion that queues observations in `localStorage` and recalibrates the ML model on sync.
- **Proof of Work PDF** ([Proof_of_Work_NESFIC_D07.pdf](Proof_of_Work_NESFIC_D07.pdf)): Generated via [scripts/generate_pow_pdf.py](scripts/generate_pow_pdf.py).

## Run Locally
```bash
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
```
Open `http://127.0.0.1:8000` in your browser.

## Run Tests
```bash
.venv/bin/python -m unittest tests/test_api.py -v
```
