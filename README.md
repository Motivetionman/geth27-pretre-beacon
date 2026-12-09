# GeTH27 Pre-TRE & Beacon Explorer

End-to-end **100% synthetic** genomics QC, airlock privacy validation, and aggregate Beacon-style API + dashboard built in preparation for **Genomics Thailand Hackathon 2027** (Track F / Track G — zero real patient data).

## Architecture

```text
[1. Synthetic VCF] --> [2. QC / PCA (Python / Nextflow)] --> [3. Airlock Validator]
                                                                       |
                                                           (aggregate JSON only)
                                                                       v
[5. Vite + Tailwind Dashboard] <-- [4. FastAPI Beacon API + Guard] <---+
```

## Quickstart (Local)

### 1. Run Synthetic Pipeline + Airlock
```bash
pip install -r api/requirements.txt
python -m pipeline.run_pipeline
```
Generates an airlock-approved aggregate summary at `pipeline/data/airlock_export/aggregate_summary.json` (raw VCF & manifest remain excluded from git and never cross the airlock).

### 2. Start Beacon-Style Aggregate API
```bash
uvicorn api.main:app --reload --port 8000
```
Endpoints: `/health`, `/airlock/status`, `/summary/qc`, `/summary/pca`, `/beacon/query`, `/summary/report?lang=th|en`.

### 3. Start Web Dashboard
```bash
cd web
npm install
npm run dev
```

### 4. Run Automated Tests
```bash
python -m pytest pipeline/tests api/tests -v
cd web && npm run build
```

## Structure

- `pipeline/` — Synthetic VCF generator, QC & PCA computation, Airlock privacy validator, Nextflow DSL2 (`main.nf`), `Dockerfile`, and unit tests
- `api/` — FastAPI Beacon-style aggregate REST API with runtime Airlock guard, synthetic reference comparison, and plain-language summary endpoint
- `web/` — Vite + React + TypeScript + Tailwind CSS dashboard for QC metrics, anonymized PCA cluster plot, and Beacon variant queries
- `.github/workflows/ci.yml` — Automated CI running Python tests, pipeline execution, and frontend production build
- `PROJECT_PLAN.md` — Application checklist, GCP certificate links, and schedule
