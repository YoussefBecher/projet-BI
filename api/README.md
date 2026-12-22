# API Ventes BI

🇫🇷 Français · 🇬🇧 [English version](README.en.md)

API REST (FastAPI) en lecture seule sur l'entrepôt MySQL/MariaDB `dw_ventes`, alimenté par le projet ETL Talend.
Elle expose les mêmes indicateurs et filtres que le tableau de bord Tableau Public.

```
Excel bruts → Talend (ETL) → fichiers *_clean.xlsx → MySQL dw_ventes → API FastAPI → applications / BI
```

## Fonctionnalités
- **Tableau de bord web** sur `/` (thème sombre) : 5 KPI, graphiques, filtres période / catégorie / magasin, vue « Tableau » accessible sur chaque graphique ; il consomme l'API `/api/v1`, sans données en dur et sans CDN (Chart.js embarqué, licence MIT). Blocs :
  - **Alertes intelligentes** : objectif non atteint, baisse des ventes, trois baisses consécutives, magasin ou catégorie en forte chute, clients inactifs, anomalies de données (niveau écrit en toutes lettres, seuils configurables)
  - **Performance mensuelle** (objectif, taux de réalisation, écart, comparaison avec le mois précédent et l'année précédente) et **comparaison des périodes** jour / semaine / mois / année
  - **Prévisions du chiffre d'affaires** à 3, 6 ou 12 mois (tendance + saisonnalité choisies par rétro-test, intervalle à 80 %, fiabilité affichée)
  - Top 10 et produits les moins vendus, classement des magasins, clients nouveaux / fidèles / occasionnels / inactifs, catégories les moins performantes
  - **Qualité des données** : doublons, valeurs manquantes, erreurs de valeurs, cohérence entre tables (19 contrôles, score global)
  - **Actualisation automatique** (30 s, 1 min, 5 min) qui ne recharge que si les données ont changé
  - Export **PDF professionnel** (logo, période, graphiques, points clés rédigés automatiquement, commentaire libre) et **Excel** (formules recalculables, onglets d'analyse)
- **Bilingue français / anglais** : bouton FR / EN dans le tableau de bord (choix mémorisé), paramètre `lang=fr|en` sur l'API (alertes, prévisions, qualité, libellés), PDF et Excel dans la langue choisie
- 26 endpoints en lecture seule (voir le tableau ci-dessous)
- Exports serveur `/export/pdf` et `/export/excel` (mêmes filtres ; le classeur Excel contient un onglet Performance avec formules recalculables et le détail des ventes)
- Filtres communs : `date_debut`, `date_fin`, `categorie`, `id_magasin`
- Consultation paginée des ventes, clients, produits, magasins
- Authentification optionnelle par clé (`X-API-Key`), CORS configurable, lecture seule (GET uniquement)
- Santé : `/health` (liveness) et `/health/ready` (teste la base) ; journaux avec `X-Request-ID` et durée
- Erreurs JSON cohérentes (401, 404, 422, 503) ; documentation OpenAPI automatique sur `/docs`
- 68 tests automatisés, lint `ruff`, CI GitHub Actions, image Docker non-root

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
| GET | `/performance/comparaison?granularite=jour\|semaine\|mois\|annee` | Période en cours comparée à la précédente et à l'an passé (durées identiques) |
| GET | `/produits/performance?critere=quantite\|ca&limit=10` | Top et flop produits, produits sans vente |
| GET | `/magasins/classement` | Classement par CA, part, panier moyen |
| GET | `/clients/segments`, `/clients/segments/{segment}` | Clients nouveaux, fidèles, occasionnels, inactifs (seuils réglables) |
| GET | `/previsions?horizon=6` | Prévision du CA mensuel, tendance, intervalle, fiabilité |
| GET | `/alertes` | Alertes sur le dernier mois complet |
| GET | `/qualite` | Contrôles de qualité des données |
| GET | `/meta` | Empreinte des données (actualisation automatique) |
| GET | `/export/pdf`, `/export/excel` | Rapport PDF / classeur Excel (filtres + `annee`, `mois`, `objectif`, `lang` ; PDF : `commentaire`) |
| GET | `/ventes`, `/ventes/{id}` | Ventes paginées / détail |
| GET | `/clients`, `/clients/{id}`, `/produits`, `/magasins` | Référentiels |

Exemples :
```bash
curl "http://127.0.0.1:8000/api/v1/kpis"
curl "http://127.0.0.1:8000/api/v1/ventes/par-annee?categorie=Informatique"
curl -H "X-API-Key: MA_CLE" "http://127.0.0.1:8000/api/v1/clients/top?limit=5&id_magasin=M01"
```
L'objectif mensuel par défaut se règle avec `OBJECTIF_MENSUEL` dans `.env` (130 000 TND) ; les données sources ne contiennent aucun objectif, c'est une hypothèse à adapter. Un mois dont les données s'arrêtent avant la fin est signalé « partiel ». Les seuils d'alerte (`ALERTE_*`) et le logo du PDF (`LOGO_PATH`, PNG ou JPG) se règlent aussi dans `.env` ; les prévisions sont une aide à la décision, pas une garantie.

Les textes générés (alertes, prévisions, qualité, exports) suivent `lang=fr` (défaut) ou `lang=en` ; les codes techniques (`fiabilite`, `niveau`, `segment`…) ne changent jamais.

Valeurs attendues sans filtre : CA 7 770 823 TND, 1 000 ventes, 428 clients actifs.

## Tests et qualité
```bash
pytest -q        # 68 tests, base SQLite en mémoire, jeu de données déterministe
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
