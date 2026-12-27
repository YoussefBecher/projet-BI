# Pipeline BI Ventes : Talend → MySQL → API FastAPI → Dashboards

🇫🇷 Français · 🇬🇧 [English](api/README.en.md) : tableau de bord, API et exports PDF / Excel bilingues (bouton FR / EN).

Projet académique (mini-projet BI), étendu avec un entrepôt MySQL et une API REST pour couvrir toute la chaîne décisionnelle.

```mermaid
flowchart LR
  A["Excel bruts"] --> B["Talend ETL"]
  B --> C["Fichiers clean"]
  C --> D[("MySQL dw_ventes")]
  D --> E["API FastAPI"]
  E --> F["Dashboard web"]
  C --> G["Tableau Public"]
```

## Aperçu

![Tableau de bord (français)](docs/dashboard_fr.png)
![Dashboard (English)](docs/dashboard_en.png)
![Performance mensuelle](docs/bloc_performance_en.png)
![Qualité des données](docs/bloc_qualite_en.png)
![Prévisions](docs/previsions_en.png)
![Rapport PDF](docs/rapport_pdf_en-1.png)
## Ce que fait chaque étape

| Étape | Outil | Contenu |
|---|---|---|
| ETL | Talend Open Studio 6.3 | 50 doublons clients supprimés (550 → 500), âges calculés, genres normalisés, 4 formats de dates harmonisés, conversion EUR → TND (1 € = 3,4 TND), identifiants magasins générés, `Montant_Vente = Prix × Quantité × (1 − Remise)`, dimension Temps (2 192 jours) |
| Entrepôt | MySQL / MariaDB | 1 table de faits (`fact_ventes`) et 4 dimensions, clés étrangères, scripts de création, de chargement et de contrôle (`api/sql/`) |
| API | FastAPI, SQLAlchemy | 17 endpoints en lecture seule, filtres période / catégorie / magasin, pagination, performance mensuelle (objectif, écart, comparaisons), exports PDF et Excel, clé d'API optionnelle, 39 tests |
| Interface | HTML, CSS, JS, Chart.js | Tableau de bord sombre servi par l'API : filtres, suivi de l'objectif mensuel, catégories les moins performantes, exports, vue « Tableau » accessible |
| Reporting | Tableau Public | 4 KPI, 6 visuels, 3 filtres interactifs |

## Tableau Public

Dashboard interactif publié :
[Tableau de bord des ventes](https://public.tableau.com/app/profile/youssef.becher/viz/Classeur1_17976670036080/Tableaudeborddesventes)

## Résultats de référence

Identiques dans Python, MySQL, Tableau et l'API : **CA total 7 770 823 TND**, 1 000 ventes, 428 clients actifs, panier moyen 7 771 TND.

## Lancer l'API et le tableau de bord

```powershell
cd api
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
copy .env.example .env
uvicorn app.main:app --reload
```

Prérequis : MySQL ou MariaDB démarré, base chargée avec `api/sql/01_schema.sql` puis `api/sql/02_donnees.sql`.
Tableau de bord : http://127.0.0.1:8000 · Documentation OpenAPI : http://127.0.0.1:8000/docs

Avec Docker : `cd api && docker compose up --build`. Détails complets dans [api/README.md](api/README.md).

## Structure

```
api/       API FastAPI, tableau de bord web, scripts SQL, tests, Dockerfile
talend/    projet Talend exporté
docs/      captures d'écran
.github/   intégration continue (ruff + pytest)
```

## Limites assumées

- Les données viennent de l'énoncé et sont volontairement imparfaites (pas de contexte de production).
- L'objectif mensuel est une hypothèse de configuration (`OBJECTIF_MENSUEL`) : les données sources n'en contiennent pas.
- Les données s'arrêtent le 09/11/2025 : novembre 2025 est signalé comme mois partiel.
- Tableau Public lit les fichiers Excel nettoyés : il ne se connecte ni à MySQL ni à l'API.
- Pas d'historisation des changements (SCD) ni de chargement incrémental.



