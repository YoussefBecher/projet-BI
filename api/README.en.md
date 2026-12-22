# Sales BI API

🇫🇷 [Version française](README.md) · 🇬🇧 English

Read-only REST API (FastAPI) on the MySQL/MariaDB `dw_ventes` warehouse, loaded by the Talend ETL project.
It exposes the same indicators and filters as the Tableau Public dashboard.

```
Raw Excel → Talend (ETL) → *_clean.xlsx files → MySQL dw_ventes → FastAPI API → apps / BI
```

## Features
- **Bilingual French / English**: FR / EN switch in the dashboard (choice remembered), `lang=fr|en` query parameter on the API (alerts, forecasts, data quality, labels), PDF and Excel exports in the chosen language
- **Web dashboard** at `/` (dark theme): 5 KPIs, charts, period / category / store filters, an accessible "Table" view on every chart. It consumes the `/api/v1` API, with no hard-coded data and no CDN (Chart.js is vendored, MIT). Blocks:
  - **Smart alerts**: target missed, sales drop, three consecutive declines, store or category dropping sharply, inactive customers, data anomalies (level always spelled out, configurable thresholds), with a show/hide button
  - **Monthly performance** (target, achievement rate, gap, comparison with previous month and previous year) and **period comparison** day / week / month / year
  - **Revenue forecast** for 3, 6 or 12 months (trend + seasonality chosen by backtest, 80 % interval, reliability shown)
  - Top 10 and worst-selling products, store ranking, new / loyal / occasional / inactive customers, weakest categories
  - **Data quality**: duplicates, missing values, value errors, cross-table consistency (19 checks, overall score)
  - **Automatic refresh** (30 s, 1 min, 5 min) that reloads only when data has changed
  - **Professional PDF** export (logo, period, charts, auto-written key points, free comment) and **Excel** export (recalculable formulas, analysis sheets)
- 26 read-only endpoints (see table below)
- Common filters: `date_debut`, `date_fin`, `categorie`, `id_magasin`
- Optional API-key authentication (`X-API-Key`), configurable CORS, read-only (GET only)
- Health checks: `/health` (liveness) and `/health/ready` (checks the database); logs with `X-Request-ID` and duration
- Consistent JSON errors (401, 404, 422, 503); automatic OpenAPI documentation at `/docs`
- 68 automated tests, `ruff` lint, GitHub Actions CI, non-root Docker image

## Requirements
Python 3.11+ and the loaded `dw_ventes` database (scripts in `sql/`).

## Local start (Windows / XAMPP)
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
copy .env.example .env
uvicorn app.main:app --reload
```
Start MySQL in XAMPP first, then open http://127.0.0.1:8000 (dashboard) or http://127.0.0.1:8000/docs (interactive docs).

## Docker
```bash
docker compose up --build        # database + API on http://localhost:8000
```

## Language
Add `lang=en` (default `fr`) to any endpoint that returns text:
```bash
curl "http://127.0.0.1:8000/api/v1/alertes?lang=en"
curl -o report.pdf "http://127.0.0.1:8000/api/v1/export/pdf?lang=en"
curl -o report.xlsx "http://127.0.0.1:8000/api/v1/export/excel?lang=en"
```
Generated texts follow `lang`; technical codes (`fiabilite`, `niveau`, `segment`, …) never change. Data values (store, product and customer names) are shown as stored in the warehouse.

## Endpoints (prefix `/api/v1`)
| Method | Route | Description |
|---|---|---|
| GET | `/kpis` | Total revenue, sales count, average basket, active customers, discounts |
| GET | `/ventes/par-annee` · `/par-mois` · `/par-magasin` · `/par-categorie` | Aggregated revenue |
| GET | `/clients/top?limit=10` | Top customers |
| GET | `/remises/impact` | Effect of the discount rate |
| GET | `/performance/mensuelle?annee=&mois=&objectif=` | Month revenue, achievement rate, gap, comparison (last complete month by default) |
| GET | `/categories/moins-performantes?limit=3&niveau=categorie` | Weakest categories or subcategories |
| GET | `/performance/comparaison?granularite=jour\|semaine\|mois\|annee` | Current period vs previous and last year (equal durations) |
| GET | `/produits/performance?critere=quantite\|ca&limit=10` | Top and flop products, products never sold |
| GET | `/magasins/classement` | Ranking by revenue, share, average basket |
| GET | `/clients/segments`, `/clients/segments/{segment}` | New, loyal, occasional, inactive customers |
| GET | `/previsions?horizon=6` | Monthly revenue forecast, trend, interval, reliability |
| GET | `/alertes` | Alerts on the last complete month |
| GET | `/qualite` | Data-quality checks |
| GET | `/meta` | Data fingerprint (automatic refresh) |
| GET | `/export/pdf`, `/export/excel` | PDF report / Excel workbook (filters + `annee`, `mois`, `objectif`, `lang`; PDF: `commentaire`) |
| GET | `/ventes`, `/ventes/{id}` | Paginated sales / detail |
| GET | `/clients`, `/clients/{id}`, `/produits`, `/magasins` | Reference data |

The default monthly target is set with `OBJECTIF_MENSUEL` in `.env` (130,000 TND). The source data contains no target: it is a working assumption to adapt. Alert thresholds (`ALERTE_*`) and the PDF logo (`LOGO_PATH`, PNG or JPG) are also set in `.env`. Forecasts are a decision aid, not a guarantee.

Expected values with no filter: revenue 7,770,823 TND, 1,000 sales, 428 active customers.

## Tests and quality
```bash
pytest -q        # 68 tests, in-memory SQLite, deterministic dataset
ruff check .
```

## Security and operations
- Never commit `.env`; use a read-only MySQL user in production (`GRANT SELECT ON dw_ventes.*`).
- Set `API_KEY` and restrict `CORS_ORIGINS` outside development; put the API behind HTTPS (reverse proxy).
- All queries go through the ORM: bound parameters, no hand-built SQL.
