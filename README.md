# GeoErosion AI — Assam Soil Erosion Risk Mapping & Monitoring (NESFIC-D-07)

Full-stack prototype for **Stream 1 · NESFIC-D-07 (Soil Conservation Department, Government of Assam)**, ready for **zero-setup Cloudflare Workers** deployment (using Workers Static Assets + browser `localStorage`) as well as **local Python FastAPI** development.

## 1. Cloudflare Workers + Static Assets Deployment (Zero DB Setup)
- **Worker & API:** [src/index.ts](src/index.ts) + [src/rusle.ts](src/rusle.ts)
- **Config:** [wrangler.jsonc](wrangler.jsonc) (serves `./static` via Workers Static Assets + `/api/*` via Worker)
- **Persistence:** Field verification tasks, observations, offline queue, and audit logs persist in browser `localStorage` with seeded pilot data.

```bash
npm install
npx wrangler login
npm run cf-typegen
npm run typecheck
npm run deploy
```

For local Cloudflare Worker preview:
```bash
npm run dev
```

## 2. Python FastAPI & Proof-of-Work PDF (Local ML)
- **Modified RUSLE + Gradient Boosting Engine:** [app/rusle_engine.py](app/rusle_engine.py)
- **FastAPI Backend & SQLite:** [app/main.py](app/main.py), [app/database.py](app/database.py)
- **Proof of Work & Proposal PDFs:** [Proof_of_Work_NESFIC_D07.pdf](Proof_of_Work_NESFIC_D07.pdf), [Proposal_NESFIC_D07.pdf](Proposal_NESFIC_D07.pdf)

```bash
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
.venv/bin/python -m unittest tests/test_api.py -v
```
