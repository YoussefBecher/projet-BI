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
