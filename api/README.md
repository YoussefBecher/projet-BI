# API Ventes BI

API REST (FastAPI) en lecture seule sur l'entrepôt MySQL/MariaDB `dw_ventes`, alimenté par le projet ETL Talend.
Elle expose les mêmes indicateurs et filtres que le tableau de bord Tableau Public.

```
Excel bruts → Talend (ETL) → fichiers *_clean.xlsx → MySQL dw_ventes → API FastAPI → applications / BI
```

## Fonctionnalités
- **Tableau de bord web** sur `/` (thème sombre) : 5 KPI, 7 graphiques, bloc **Performance mensuelle** (objectif, taux de réalisation, écart, comparaison avec le mois précédent et l'année précédente, évolution en %), classement des catégories les moins performantes, boutons d'export PDF et Excel, filtres période / catégorie / magasin, vue « Tableau » accessible sur chaque graphique ; il consomme l'API `/api/v1`, sans données en dur et sans CDN (Chart.js embarqué, licence MIT)
- 9 endpoints analytiques (KPI, CA par année / mois / magasin / catégorie, top clients, impact des remises, performance mensuelle, catégories les moins performantes)
- Exports serveur `/export/pdf` et `/export/excel` (mêmes filtres ; le classeur Excel contient un onglet Performance avec formules recalculables et le détail des ventes)
- Filtres communs : `date_debut`, `date_fin`, `categorie`, `id_magasin`
- Consultation paginée des ventes, clients, produits, magasins
- Authentification optionnelle par clé (`X-API-Key`), CORS configurable, lecture seule (GET uniquement)
- Santé : `/health` (liveness) et `/health/ready` (teste la base) ; journaux avec `X-Request-ID` et durée
- Erreurs JSON cohérentes (401, 404, 422, 503) ; documentation OpenAPI automatique sur `/docs`
- 39 tests automatisés, lint `ruff`, CI GitHub Actions, image Docker non-root

## Prérequis
Python 3.11+ et la base `dw_ventes` chargée (scripts dans `sql/`).

## Démarrage local (Windows / XAMPP)
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt   # inclut openpyxl et reportlab (exports)
copy .env.example .env
uvicorn app.main:app --reload
```
Démarrer MySQL dans XAMPP avant. Ouvrir http://127.0.0.1:8000 (tableau de bord) ou http://127.0.0.1:8000/docs (documentation interactive).

Charger la base si besoin :
```powershell
& "C:\xampp\mysql\bin\mysql.exe" -u root --default-character-set=utf8mb4 -e "source sql/01_schema.sql"
& "C:\xampp\mysql\bin\mysql.exe" -u root --default-character-set=utf8mb4 -e "source sql/02_donnees.sql"
```

## Docker
```bash
docker compose up --build        # base + API sur http://localhost:8000
```

## Endpoints (préfixe `/api/v1`)
| Méthode | Route | Description |
|---|---|---|
| GET | `/kpis` | CA total, nb ventes, panier moyen, clients actifs, remises |
| GET | `/ventes/par-annee` · `/par-mois` · `/par-magasin` · `/par-categorie` | CA agrégé |
| GET | `/clients/top?limit=10` | Meilleurs clients |
| GET | `/remises/impact` | Effet du taux de remise |
| GET | `/performance/mensuelle?annee=&mois=&objectif=` | CA du mois, taux de réalisation, écart, comparaison mois précédent et année précédente (dernier mois complet par défaut) |
| GET | `/categories/moins-performantes?limit=3&niveau=categorie` | Catégories ou sous-catégories au plus faible CA |
| GET | `/export/pdf`, `/export/excel` | Rapport PDF / classeur Excel (filtres + `annee`, `mois`, `objectif`) |
| GET | `/ventes`, `/ventes/{id}` | Ventes paginées / détail |
| GET | `/clients`, `/clients/{id}`, `/produits`, `/magasins` | Référentiels |

Exemples :
```bash
curl "http://127.0.0.1:8000/api/v1/kpis"
curl "http://127.0.0.1:8000/api/v1/ventes/par-annee?categorie=Informatique"
curl -H "X-API-Key: MA_CLE" "http://127.0.0.1:8000/api/v1/clients/top?limit=5&id_magasin=M01"
```
L'objectif mensuel par défaut se règle avec `OBJECTIF_MENSUEL` dans `.env` (130 000 TND) ; les données sources ne contiennent aucun objectif, c'est une hypothèse à adapter. Un mois dont les données s'arrêtent avant la fin est signalé « partiel ».

Valeurs attendues sans filtre : CA 7 770 823 TND, 1 000 ventes, 428 clients actifs.

## Tests et qualité
```bash
pytest -q        # 25 tests, base SQLite en mémoire, jeu de données déterministe
ruff check .
```

## Structure
```
app/
  main.py            création de l'app, middleware, gestion d'erreurs, santé
  core/config.py     configuration par variables d'environnement
  db/                modèles ORM (étoile) et session
  schemas/           contrat de l'API (Pydantic)
  services/          requêtes analytiques portables (MySQL / MariaDB / SQLite)
  api/               dépendances (sécurité, filtres) et routes v1
  static/            tableau de bord web (HTML, CSS, JS, Chart.js)
tests/  sql/  Dockerfile  docker-compose.yml  .github/workflows/ci.yml
```

## Sécurité et exploitation
- Ne jamais versionner `.env` ; utiliser un utilisateur MySQL en lecture seule en production (`GRANT SELECT ON dw_ventes.*`).
- Définir `API_KEY` et restreindre `CORS_ORIGINS` hors développement ; placer l'API derrière HTTPS (reverse proxy).
- Toutes les requêtes passent par l'ORM : paramètres liés, pas de SQL construit à la main.
