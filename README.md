# GeoErosion AI — Assam Soil Erosion Risk Mapping & Monitoring (NESFIC-D-07)

Full-stack prototype for **Stream 1 · NESFIC-D-07 (Soil Conservation Department, Government of Assam)**, ready for both **Cloudflare Workers + D1** deployment and **local Python FastAPI** development.

## 1. Cloudflare Workers + Static Assets + D1 Deployment
- **Worker & API:** [src/index.ts](src/index.ts) + [src/rusle.ts](src/rusle.ts)
- **Config:** [wrangler.jsonc](wrangler.jsonc) (serves `./static` via Workers Static Assets + `/api/*` via Worker + D1 SQLite)
- **D1 Migrations:** [migrations/0001_init.sql](migrations/0001_init.sql)

```bash
npm install
npx wrangler login
npx wrangler d1 create geoerosion-db
# Copy the returned database_id into wrangler.jsonc
npm run db:migrate:remote
npm run cf-typegen
npm run typecheck
npm run deploy
```

For local Cloudflare Worker simulation:
```bash
npm run db:migrate:local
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
