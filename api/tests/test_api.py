import pytest

API = "/api/v1"


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"
    assert "X-Request-ID" in r.headers


def test_kpis(client):
    assert client.get(f"{API}/kpis").json() == {
        "ca_total": 6150.0,
        "nb_ventes": 5,
        "panier_moyen": 1230.0,
        "clients_actifs": 3,
        "remises_accordees": 350.0,
    }


def test_par_annee(client):
    data = client.get(f"{API}/ventes/par-annee").json()
    assert data == [
        {"annee": 2024, "ca": 2450.0, "nb_ventes": 2},
        {"annee": 2025, "ca": 3700.0, "nb_ventes": 3},
    ]


def test_par_mois_ordre_et_cumul(client):
    data = client.get(f"{API}/ventes/par-mois").json()
    assert [(d["mois"], d["ca"]) for d in data] == [(1, 2800.0), (2, 450.0), (3, 2900.0)]
    assert data[1]["nom_mois"] == "Février"


def test_par_magasin_trie_decroissant(client):
    data = client.get(f"{API}/ventes/par-magasin").json()
    assert [(d["id_magasin"], d["ca"]) for d in data] == [("M01", 3350.0), ("M02", 2800.0)]


def test_par_categorie(client):
    data = client.get(f"{API}/ventes/par-categorie").json()
    assert {(d["categorie"], d["ca"]) for d in data} == {
        ("Informatique", 2800.0),
        ("Maison", 3350.0),
    }


def test_top_clients_et_limite(client):
    data = client.get(f"{API}/clients/top", params={"limit": 2}).json()
    assert [(d["id_client"], d["ca"], d["nb_ventes"]) for d in data] == [
        ("C001", 3700.0, 3),
        ("C003", 2000.0, 1),
    ]


def test_impact_remises(client):
    data = client.get(f"{API}/remises/impact").json()
    assert data[0] == {"remise": 0.0, "nb_ventes": 2, "ca": 4000.0, "panier_moyen": 2000.0}
    assert [d["remise"] for d in data] == [0.0, 0.1, 0.2]


@pytest.mark.parametrize(
    "params, ca, nb",
    [
        ({"categorie": "Maison"}, 3350.0, 3),
        ({"id_magasin": "M02"}, 2800.0, 2),
        ({"date_debut": "2025-01-01"}, 3700.0, 3),
        ({"date_fin": "2024-12-31"}, 2450.0, 2),
        ({"categorie": "Maison", "id_magasin": "M01", "date_debut": "2024-02-01"}, 1350.0, 2),
        ({"categorie": "Inconnue"}, 0.0, 0),
    ],
)
def test_filtres_combines(client, params, ca, nb):
    kpis = client.get(f"{API}/kpis", params=params).json()
    assert (kpis["ca_total"], kpis["nb_ventes"]) == (ca, nb)


def test_filtres_appliques_aux_visuels(client):
    data = client.get(f"{API}/ventes/par-annee", params={"categorie": "Informatique"}).json()
    assert data == [
        {"annee": 2024, "ca": 2000.0, "nb_ventes": 1},
        {"annee": 2025, "ca": 800.0, "nb_ventes": 1},
    ]


def test_periode_invalide(client):
    r = client.get(f"{API}/kpis", params={"date_debut": "2025-01-01", "date_fin": "2024-01-01"})
    assert r.status_code == 422


def test_date_mal_formee(client):
    assert client.get(f"{API}/kpis", params={"date_debut": "hier"}).status_code == 422


def test_pagination_ventes(client):
    page = client.get(f"{API}/ventes", params={"limit": 2, "offset": 1}).json()
    assert page["total"] == 5 and page["limit"] == 2 and len(page["items"]) == 2
    assert [v["id_vente"] for v in page["items"]] == ["V4", "V3"]  # tri par date décroissante


def test_limite_hors_bornes(client):
    assert client.get(f"{API}/ventes", params={"limit": 1000}).status_code == 422


def test_vente_et_client_introuvables(client):
    assert client.get(f"{API}/ventes/V1").json()["montant_vente"] == 2000.0
    r = client.get(f"{API}/ventes/V999")
    assert r.status_code == 404 and "V999" in r.json()["detail"]
    assert client.get(f"{API}/clients/C999").status_code == 404


def test_referentiels(client):
    assert len(client.get(f"{API}/magasins").json()) == 2
    assert client.get(f"{API}/produits", params={"categorie": "Maison"}).json()["total"] == 1
    assert client.get(f"{API}/clients", params={"ville": "Paris"}).json()["total"] == 2
    assert client.get(f"{API}/clients/C001").json()["nom_client"] == "Alice"


def test_cle_api_requise(secured_client):
    assert secured_client.get(f"{API}/kpis").status_code == 401
    assert secured_client.get(f"{API}/kpis", headers={"X-API-Key": "faux"}).status_code == 401
    ok = secured_client.get(f"{API}/kpis", headers={"X-API-Key": "secret"})
    assert ok.status_code == 200
    assert secured_client.get("/health").status_code == 200  # santé toujours publique


def test_lecture_seule(client):
    assert client.post(f"{API}/kpis").status_code == 405
    assert client.delete(f"{API}/ventes/V1").status_code == 405


def test_cle_vide_desactive_l_authentification(session_factory):
    from tests.conftest import build_client

    c = build_client(session_factory, api_key="")  # équivalent de « API_KEY= » dans .env
    assert c.get(f"{API}/kpis").status_code == 200


def test_interface_web_servie(client):
    page = client.get("/")
    assert page.status_code == 200 and "Performance des ventes" in page.text
    assert client.get("/static/app.js").status_code == 200
    assert client.get("/static/vendor/chart.umd.js").status_code == 200


# --- Performance mensuelle ---------------------------------------------------
def test_performance_objectif_et_comparaisons(client):
    d = client.get(f"{API}/performance/mensuelle?annee=2025&mois=1&objectif=1000").json()
    assert (d["ca"], d["nb_ventes"], d["nom_mois"]) == (800.0, 1, "Janvier")
    assert d["objectif"] == 1000.0
    assert d["taux_realisation_pct"] == 80.0
    assert d["ecart_objectif"] == -200.0
    # Janvier : le mois précédent est décembre de l'année d'avant (aucune vente).
    assert d["mois_precedent"] == {
        "periode": "Décembre 2024",
        "ca": 0.0,
        "ecart": 800.0,
        "variation_pct": None,
    }
    # Même mois, année précédente : 2000 -> 800 = -60 %.
    assert d["annee_precedente"] == {
        "periode": "Janvier 2024",
        "ca": 2000.0,
        "ecart": -1200.0,
        "variation_pct": -60.0,
    }


def test_performance_hausse_vs_mois_precedent(client):
    d = client.get(f"{API}/performance/mensuelle?annee=2024&mois=2&objectif=400").json()
    assert d["ca"] == 450.0
    assert d["taux_realisation_pct"] == 112.5 and d["ecart_objectif"] == 50.0
    # 2000 en janvier -> 450 en février = -77,5 %
    assert d["mois_precedent"]["variation_pct"] == -77.5
    assert d["annee_precedente"]["variation_pct"] is None  # février 2023 : aucune vente


def test_performance_par_defaut_dernier_mois_complet_et_objectif_config(client):
    # Les données s'arrêtent le 18/03/2025 : mars est partiel, on analyse donc février.
    d = client.get(f"{API}/performance/mensuelle").json()
    assert (d["annee"], d["mois"], d["ca"], d["partiel"]) == (2025, 2, 0.0, False)
    assert d["objectif"] == 130000.0  # valeur par défaut de la configuration
    assert d["taux_realisation_pct"] == 0.0


def test_performance_mois_partiel_signale(client):
    d = client.get(f"{API}/performance/mensuelle?annee=2025&mois=3&objectif=2000").json()
    assert d["ca"] == 2900.0 and d["taux_realisation_pct"] == 145.0
    assert d["partiel"] is True and d["donnees_jusqu_au"] == "2025-03-18"
    complet = client.get(f"{API}/performance/mensuelle?annee=2025&mois=1").json()
    assert complet["partiel"] is False and complet["donnees_jusqu_au"] == "2025-03-18"


def test_performance_objectif_zero(client):
    d = client.get(f"{API}/performance/mensuelle?annee=2025&mois=3&objectif=0").json()
    assert d["taux_realisation_pct"] is None and d["ecart_objectif"] == 2900.0


def test_performance_filtree_par_categorie(client):
    d = client.get(
        f"{API}/performance/mensuelle?annee=2025&mois=1&categorie=Informatique&objectif=1000"
    ).json()
    assert d["ca"] == 800.0 and d["annee_precedente"]["ca"] == 2000.0
    maison = client.get(f"{API}/performance/mensuelle?annee=2025&mois=1&categorie=Maison").json()
    assert maison["ca"] == 0.0


def test_performance_erreurs(client):
    assert client.get(f"{API}/performance/mensuelle?id_magasin=M99").status_code == 404
    assert client.get(f"{API}/performance/mensuelle?annee=2025").status_code == 422
    assert client.get(f"{API}/performance/mensuelle?annee=2025&mois=13").status_code == 422
    assert client.get(f"{API}/performance/mensuelle?objectif=-5").status_code == 422


# --- Catégories les moins performantes -----------------------------------------
def test_categories_moins_performantes(client):
    d = client.get(f"{API}/categories/moins-performantes").json()
    assert [(x["categorie"], x["ca"], x["nb_ventes"], x["part_ca_pct"]) for x in d] == [
        ("Informatique", 2800.0, 2, 45.5),
        ("Maison", 3350.0, 3, 54.5),
    ]
    assert d[0]["sous_categorie"] is None
    un = client.get(f"{API}/categories/moins-performantes?limit=1").json()
    assert [x["categorie"] for x in un] == ["Informatique"]


def test_sous_categories_moins_performantes_et_filtres(client):
    d = client.get(f"{API}/categories/moins-performantes?niveau=sous_categorie").json()
    assert [(x["sous_categorie"], x["ca"]) for x in d] == [("PC", 2800.0), ("Meubles", 3350.0)]
    d = client.get(f"{API}/categories/moins-performantes?date_debut=2025-01-01").json()
    assert [(x["categorie"], x["ca"]) for x in d] == [("Informatique", 800.0), ("Maison", 2900.0)]
    assert client.get(f"{API}/categories/moins-performantes?niveau=x").status_code == 422
    assert client.get(f"{API}/categories/moins-performantes?limit=0").status_code == 422


# --- Exports -------------------------------------------------------------------
def test_export_excel(client):
    from io import BytesIO

    from openpyxl import load_workbook

    r = client.get(f"{API}/export/excel?annee=2025&mois=1&objectif=1000&id_magasin=M02")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("application/vnd.openxmlformats")
    disposition = r.headers["content-disposition"]
    assert "attachment" in disposition and ".xlsx" in disposition
    wb = load_workbook(BytesIO(r.content))
    assert wb.sheetnames[:2] == ["Résumé", "Performance mensuelle"]
    assert "Moins performantes" in wb.sheetnames and "Ventes" in wb.sheetnames
    for feuille in (
        "Comparaison périodes",
        "Top produits",
        "Classement magasins",
        "Segments clients",
    ):
        assert feuille in wb.sheetnames
    perf = wb["Performance mensuelle"]
    assert perf["B4"].value == 800.0 and perf["B5"].value == 1000.0
    assert perf["B6"].value.startswith("=IF(")  # le taux reste recalculable dans Excel
    # Magasin M02 : V3 (800) + V4 (2000) = 2800 ; le détail respecte le filtre.
    resume = wb["Résumé"]
    valeurs = [c.value for row in resume.iter_rows() for c in row]
    assert 2800.0 in valeurs
    assert wb["Ventes"].max_row == 4 + 2  # titre + en-tête + 2 ventes


def test_export_pdf(client):
    r = client.get(f"{API}/export/pdf?annee=2025&mois=3&objectif=2000")
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf"
    assert r.content.startswith(b"%PDF") and len(r.content) > 2000
    assert ".pdf" in r.headers["content-disposition"]


def test_export_sans_vente_ne_plante_pas(client):
    assert client.get(f"{API}/export/pdf?id_magasin=M99").status_code == 200
    assert client.get(f"{API}/export/excel?id_magasin=M99").status_code == 200


def test_export_valide_les_parametres(client):
    assert client.get(f"{API}/export/pdf?annee=2025").status_code == 422
    inverse = "date_debut=2025-02-01&date_fin=2025-01-01"
    assert client.get(f"{API}/export/excel?{inverse}").status_code == 422


def test_nouveaux_endpoints_exigent_la_cle(secured_client):
    for chemin in (
        "/performance/mensuelle",
        "/categories/moins-performantes",
        "/export/pdf",
        "/export/excel",
    ):
        assert secured_client.get(f"{API}{chemin}").status_code == 401
    ok = secured_client.get(f"{API}/export/pdf", headers={"X-API-Key": "secret"})
    assert ok.status_code == 200


def test_page_et_fichiers_statiques_ne_sont_pas_mis_en_cache(client):
    for chemin in ("/", "/static/app.js", "/static/app.css"):
        assert client.get(chemin).headers["cache-control"] == "no-cache"
    assert "cache-control" not in client.get(f"{API}/kpis").headers


# --- Lot 1 : comparaison de périodes ----------------------------------------------
def test_decalages_de_dates_avec_bornes():
    from datetime import date

    from app.services.analyses import _decaler_annees, _decaler_mois

    assert _decaler_mois(date(2025, 3, 31), -1) == date(2025, 2, 28)
    assert _decaler_mois(date(2025, 1, 15), -1) == date(2024, 12, 15)
    assert _decaler_annees(date(2024, 2, 29), -1) == date(2023, 2, 28)


def test_comparaison_mois_a_duree_egale(client):
    url = f"{API}/performance/comparaison?granularite=mois&date_reference=2024-02-20"
    d = client.get(url).json()
    assert (d["courante"]["debut"], d["courante"]["fin"]) == ("2024-02-01", "2024-02-20")
    assert d["courante"]["ca"] == 450.0
    # Janvier est comparé du 1er au 20 (même durée) : 2000 -> 450 = -77,5 %
    assert (d["precedente"]["debut"], d["precedente"]["fin"]) == ("2024-01-01", "2024-01-20")
    assert d["precedente"]["ca"] == 2000.0 and d["precedente"]["variation_pct"] == -77.5
    assert d["annee_precedente"]["ca"] == 0.0 and d["annee_precedente"]["variation_pct"] is None


def test_comparaison_annee_cumulee(client):
    d = client.get(f"{API}/performance/comparaison?granularite=annee").json()
    assert d["date_reference"] == "2025-03-18"  # dernière vente par défaut
    assert d["courante"]["ca"] == 3700.0 and d["courante"]["nb_ventes"] == 3
    assert d["precedente"]["ca"] == 2450.0 and d["precedente"]["variation_pct"] == 51.0
    assert d["annee_precedente"] is None


def test_comparaison_semaine_et_jour(client):
    s = client.get(
        f"{API}/performance/comparaison?granularite=semaine&date_reference=2025-03-06"
    ).json()
    assert (s["courante"]["debut"], s["courante"]["fin"]) == ("2025-03-03", "2025-03-06")
    assert s["courante"]["ca"] == 2000.0
    assert (s["precedente"]["debut"], s["precedente"]["fin"]) == ("2025-02-24", "2025-02-27")
    j = client.get(f"{API}/performance/comparaison?granularite=jour").json()
    assert j["courante"]["ca"] == 900.0 and j["precedente"]["ca"] == 0.0


def test_comparaison_filtre_et_validation(client):
    d = client.get(f"{API}/performance/comparaison?granularite=annee&categorie=Informatique").json()
    assert d["courante"]["ca"] == 800.0
    assert client.get(f"{API}/performance/comparaison?granularite=decennie").status_code == 422


# --- Lot 1 : produits, magasins ------------------------------------------------------
def test_produits_top_et_flop(client):
    d = client.get(f"{API}/produits/performance?limit=1").json()
    assert d["critere"] == "quantite"
    assert (d["top"][0]["produit_id"], d["top"][0]["quantite"]) == ("P002", 7)
    assert (d["flop"][0]["produit_id"], d["flop"][0]["quantite"]) == ("P001", 3)
    assert (d["total_produits"], d["produits_vendus"], d["produits_sans_vente"]) == (2, 2, 0)
    ca = client.get(f"{API}/produits/performance?critere=ca&limit=2").json()
    assert [p["produit_id"] for p in ca["top"]] == ["P002", "P001"]
    assert [p["produit_id"] for p in ca["flop"]] == ["P001", "P002"]


def test_produits_sans_vente_selon_la_periode(client):
    d = client.get(f"{API}/produits/performance?date_debut=2025-03-01").json()
    assert d["produits_sans_vente"] == 1 and d["produits_vendus"] == 1
    assert [p["produit_id"] for p in d["top"]] == ["P002"]


def test_classement_magasins(client):
    d = client.get(f"{API}/magasins/classement").json()
    assert [(m["rang"], m["id_magasin"], m["ca"]) for m in d] == [
        (1, "M01", 3350.0),
        (2, "M02", 2800.0),
    ]
    assert d[0]["part_ca_pct"] == 54.5 and d[0]["panier_moyen"] == 1116.67
    assert d[0]["ecart_moyenne_pct"] == 8.9 and d[1]["ecart_moyenne_pct"] == -8.9


def test_classement_magasins_garde_ceux_sans_vente(client):
    d = client.get(f"{API}/magasins/classement?date_fin=2024-12-31").json()
    assert [(m["id_magasin"], m["ca"], m["panier_moyen"]) for m in d] == [
        ("M01", 2450.0, 1225.0),
        ("M02", 0.0, 0.0),
    ]


# --- Lot 1 : segments de clients ---------------------------------------------------
def test_segments_clients(client):
    d = client.get(f"{API}/clients/segments").json()
    assert (d["jours_nouveau"], d["jours_inactif"], d["min_achats"]) == (90, 365, 3)
    assert d["total_clients_actifs"] == 3 and d["clients_sans_achat"] == 0
    seg = {s["segment"]: s for s in d["segments"]}
    assert [s["segment"] for s in d["segments"]] == ["nouveau", "fidele", "occasionnel", "inactif"]
    assert (seg["nouveau"]["nb_clients"], seg["nouveau"]["ca"]) == (1, 2000.0)  # C003
    assert (seg["fidele"]["nb_clients"], seg["fidele"]["ca"]) == (1, 3700.0)  # C001
    assert (seg["inactif"]["nb_clients"], seg["inactif"]["ca"]) == (1, 450.0)  # C002
    assert seg["occasionnel"]["nb_clients"] == 0
    assert seg["nouveau"]["part_pct"] == 33.3 and seg["fidele"]["part_ca_pct"] == 60.2


def test_segments_clients_avec_filtre_et_seuils(client):
    d = client.get(f"{API}/clients/segments?categorie=Maison").json()
    seg = {s["segment"]: s["nb_clients"] for s in d["segments"]}
    assert seg == {"nouveau": 2, "fidele": 0, "occasionnel": 0, "inactif": 1}
    assert d["clients_sans_achat"] is None  # non significatif avec un filtre
    court = client.get(f"{API}/clients/segments?jours_inactif=30&jours_nouveau=7").json()
    assert {s["segment"]: s["nb_clients"] for s in court["segments"]}["inactif"] == 1


def test_clients_d_un_segment(client):
    from datetime import date

    d = client.get(f"{API}/clients/segments/inactif").json()
    assert [c["id_client"] for c in d] == ["C002"]
    assert d[0]["jours_depuis_dernier_achat"] == (date(2025, 3, 18) - date(2024, 2, 10)).days
    fideles = client.get(f"{API}/clients/segments/fidele").json()
    premier = fideles[0]
    assert (premier["id_client"], premier["nb_achats"], premier["ca"]) == ("C001", 3, 3700.0)


def test_segments_validation(client):
    assert client.get(f"{API}/clients/segments/vip").status_code == 422
    incoherent = f"{API}/clients/segments?jours_nouveau=100&jours_inactif=50"
    assert client.get(incoherent).status_code == 422
    assert client.get(f"{API}/clients/C001").status_code == 200  # la route /{id} reste accessible


def test_lot1_exige_la_cle(secured_client):
    for chemin in (
        "/performance/comparaison",
        "/produits/performance",
        "/magasins/classement",
        "/clients/segments",
        "/clients/segments/fidele",
    ):
        assert secured_client.get(f"{API}{chemin}").status_code == 401


# --- Lot 2 : pilotage ---------------------------------------------------------------
def test_meta_empreinte_change_avec_les_donnees(client):
    d = client.get(f"{API}/meta").json()
    assert d["derniere_vente"] == "2025-03-18"
    assert d["nb_ventes"] == 5 and d["ca_total"] == 6150.0
    assert d["empreinte"] == "2025-03-18|5|6150.0"


def test_serie_mensuelle_sans_trou_ni_mois_incomplets(session_factory):
    from app.services import pilotage

    with session_factory() as db:
        serie = pilotage.serie_mensuelle(db)
    # Janvier 2024 (début en cours de mois) et mars 2025 (fin en cours de mois) sont écartés.
    assert (serie[0]["annee"], serie[0]["mois"]) == (2024, 2)
    assert (serie[-1]["annee"], serie[-1]["mois"]) == (2025, 2)
    assert len(serie) == 13
    assert sum(1 for s in serie if s["ca"] > 0) == 2  # V2 (févr. 2024) et V3 (janv. 2025)
    assert pilotage._ols([1.0, 2.0, 3.0]) == pytest.approx((1.0, 1.0))


def test_previsions_forme_et_bornes(client):
    r = client.get(f"{API}/previsions?horizon=3")
    assert r.status_code == 200
    d = r.json()
    assert len(d["previsions"]) == 3 and d["mois_historique"] == 13
    assert d["previsions"][0]["libelle"] == "Mars 2025"
    for p in d["previsions"]:
        assert 0 <= p["bas"] <= p["ca"] <= p["haut"]
    assert d["tendance"]["sens"] in {"hausse", "baisse", "stable"}
    assert d["fiabilite"] in {"bonne", "moyenne", "faible", "indeterminee"}
    assert "avertissement" in d


def test_previsions_validation_et_historique_insuffisant(client):
    assert client.get(f"{API}/previsions?horizon=0").status_code == 422
    assert client.get(f"{API}/previsions?horizon=13").status_code == 422
    r = client.get(f"{API}/previsions?id_magasin=M99")
    assert r.status_code == 422 and "insuffisant" in r.json()["detail"]


def test_alertes_objectif_et_mois_partiel(client):
    d = client.get(f"{API}/alertes?objectif=1000").json()
    assert d["periode"] == "Février 2025"  # mars 2025 est partiel : dernier mois complet
    codes = {a["code"] for a in d["alertes"]}
    assert "objectif" in codes and "mois_partiel" in codes
    assert d["statut"] == "critique" and d["comptes"]["critique"] >= 1
    niveaux = [a["niveau"] for a in d["alertes"]]
    assert niveaux == sorted(niveaux, key=["critique", "attention", "info"].index)
    sans = client.get(f"{API}/alertes?objectif=0").json()
    assert "objectif" not in {a["code"] for a in sans["alertes"]}
    assert client.get(f"{API}/alertes?id_magasin=M99").status_code == 404


def test_pilotage_protege_par_cle(secured_client):
    for chemin in ("meta", "previsions", "alertes"):
        assert secured_client.get(f"{API}/{chemin}").status_code == 401


# --- Lot 3 : qualité des données ----------------------------------------------------
def _par_code(r):
    return {c["code"]: c for c in r.json()["controles"]}


def test_qualite_jeu_propre_signale_seulement_les_manquants(client):
    r = client.get(f"{API}/qualite")
    assert r.status_code == 200
    d = r.json()
    assert d["nb_controles"] == len(d["controles"]) >= 15
    assert d["nb_reussis"] == d["comptes"]["ok"]
    par = _par_code(r)
    # 3 clients × 5 champs non renseignés dans le jeu de test.
    assert par["manquants_clients"]["nb_anomalies"] == 15
    assert par["manquants_clients"]["detail"]["Email"] == 3
    for code in ("doublon_vente", "quantite_invalide", "montant_incoherent", "vente_sans_client"):
        assert par[code]["severite"] == "ok" and par[code]["nb_anomalies"] == 0
    assert d["statut"] == "avertissement" and 0 < d["score_pct"] < 100


def test_qualite_detecte_les_anomalies_injectees(client, session_factory):
    from datetime import date

    from app.db.models import Client, Vente

    with session_factory() as s:
        s.get(Client, "C001").email = "a@x.com"
        s.get(Client, "C002").email = "A@X.COM"  # doublon, insensible à la casse
        s.get(Client, "C003").email = "pas-un-email"
        s.get(Client, "C002").date_inscription = date(2024, 3, 1)  # V2 (10/02/2024) est avant
        s.add(
            Vente(
                id_vente="V9",
                date_vente=date(2024, 1, 15),
                id_magasin="M01",
                client_id="C999",
                produit_id="P001",
                prix_unitaire_tnd=100,
                quantite=0,
                remise=1.5,
                montant_vente=5,
            )
        )
        s.commit()
    par = _par_code(client.get(f"{API}/qualite"))
    assert par["doublon_email"]["nb_anomalies"] == 1
    assert par["email_invalide"]["exemples"] == ["C003"]
    assert par["quantite_invalide"]["exemples"] == ["V9"]
    assert par["remise_invalide"]["nb_anomalies"] == 1
    assert par["montant_incoherent"]["nb_anomalies"] >= 1
    assert par["vente_sans_client"]["exemples"] == ["V9"]
    assert par["vente_avant_inscription"]["exemples"] == ["V2"]
    assert par["vente_sans_client"]["severite"] == "erreur"
    d = client.get(f"{API}/qualite").json()
    assert d["statut"] == "erreur" and d["comptes"]["erreur"] >= 3


def test_qualite_proteger_et_alimente_les_alertes(client, secured_client):
    assert secured_client.get(f"{API}/qualite").status_code == 401
    codes = {a["code"] for a in client.get(f"{API}/alertes").json()["alertes"]}
    assert "qualite_donnees" in codes


def test_pdf_rapport_avec_commentaire_et_logo_inexistant(client):
    r = client.get(f"{API}/export/pdf?commentaire=Bon%20mois%0Aligne%202%20%3Cb%3E")
    assert r.status_code == 200 and r.content.startswith(b"%PDF")
    assert client.get(f"{API}/export/pdf?commentaire={'x' * 1001}").status_code == 422
    from app.services import rapport

    assert rapport._t("a<b>\u2212") == "a&lt;b&gt;-"  # échappement et signe moins sûr


def test_commentaires_automatiques_reposent_sur_les_chiffres(client, session_factory):
    from app.api.v1.routes import exports
    from app.services import rapport
    from app.services.analytics import Filtres

    with session_factory() as db:
        data = exports.collecter(db, Filtres(), None, None, 1000)
    pts = rapport.commentaires(data)
    assert "6\xa0150 TND" in pts[0] and "5 ventes" in pts[0]
    assert any("TechStore" in p or "Mobilia" in p for p in pts)
    assert any("Qualité des données" in p for p in pts)


# --- Bilingue FR / EN ------------------------------------------------------------------
def test_langue_par_defaut_francais_et_valeur_invalide(client):
    assert client.get(f"{API}/alertes?objectif=1000").json()["periode"] == "Février 2025"
    assert client.get(f"{API}/alertes?lang=de").status_code == 422


def test_textes_api_en_anglais(client):
    d = client.get(f"{API}/alertes?objectif=1000&lang=en").json()
    assert d["periode"] == "February 2025"
    assert any("target" in a["titre"].lower() for a in d["alertes"])
    p = client.get(f"{API}/previsions?horizon=2&lang=en").json()
    assert p["previsions"][0]["libelle"] == "March 2025"
    assert p["fiabilite"] in {"bonne", "moyenne", "faible", "indeterminee"}  # code stable
    assert p["fiabilite_libelle"] in {"good", "medium", "low", "undetermined"}
    q = client.get(f"{API}/qualite?lang=en").json()
    assert q["familles"] and all(c["libelle"] for c in q["controles"])
    s = client.get(f"{API}/clients/segments?lang=en").json()
    assert {x["segment"] for x in s["segments"]} == {
        x["segment"] for x in client.get(f"{API}/clients/segments").json()["segments"]
    }
    m = client.get(f"{API}/performance/mensuelle?annee=2025&mois=1&lang=en").json()
    assert m["nom_mois"] == "January"
    assert client.get(f"{API}/previsions?id_magasin=M99&lang=en").status_code == 422


def test_exports_en_anglais(client):
    from io import BytesIO

    from openpyxl import load_workbook

    r = client.get(f"{API}/export/excel?annee=2025&mois=1&objectif=1000&lang=en")
    assert r.status_code == 200
    noms = load_workbook(BytesIO(r.content)).sheetnames
    assert "Summary" in noms and "Monthly performance" in noms and "Résumé" not in noms
    assert all(len(n) <= 31 for n in noms)
    fr = load_workbook(BytesIO(client.get(f"{API}/export/excel?objectif=1000").content))
    assert "Résumé" in fr.sheetnames
    pdf = client.get(f"{API}/export/pdf?annee=2025&mois=1&objectif=1000&lang=en")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
