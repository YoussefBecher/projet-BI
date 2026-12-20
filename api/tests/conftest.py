"""Jeu de données minimal et déterministe (SQLite en mémoire)."""

from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings, get_settings
from app.db.models import Base, Client, Magasin, Produit, Temps, Vente
from app.db.session import get_db
from app.main import create_app

MOIS = [
    "Janvier",
    "Février",
    "Mars",
    "Avril",
    "Mai",
    "Juin",
    "Juillet",
    "Août",
    "Septembre",
    "Octobre",
    "Novembre",
    "Décembre",
]

# (id, date, magasin, client, produit, prix, quantité, remise)
VENTES = [
    ("V1", date(2024, 1, 15), "M01", "C001", "P001", 1000, 2, 0.00),  # 2000
    ("V2", date(2024, 2, 10), "M01", "C002", "P002", 500, 1, 0.10),  # 450
    ("V3", date(2025, 1, 20), "M02", "C001", "P001", 1000, 1, 0.20),  # 800
    ("V4", date(2025, 3, 5), "M02", "C003", "P002", 500, 4, 0.00),  # 2000
    ("V5", date(2025, 3, 18), "M01", "C001", "P002", 500, 2, 0.10),  # 900
]


@pytest.fixture()
def session_factory():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as s:
        s.add_all(
            [
                Magasin(id_magasin="M01", nom_magasin="TechStore", ville="Lyon"),
                Magasin(id_magasin="M02", nom_magasin="Mobilia", ville="Nice"),
                Produit(
                    produit_id="P001",
                    nom_produit="PC",
                    categorie="Informatique",
                    sous_categorie="PC",
                    prix=1000,
                    devise="TND",
                ),
                Produit(
                    produit_id="P002",
                    nom_produit="Table",
                    categorie="Maison",
                    sous_categorie="Meubles",
                    prix=500,
                    devise="TND",
                ),
                Client(id_client="C001", nom_client="Alice", ville="Paris"),
                Client(id_client="C002", nom_client="Bob", ville="Lyon"),
                Client(id_client="C003", nom_client="Chloe", ville="Paris"),
            ]
        )
        for d in {v[1] for v in VENTES}:
            s.add(
                Temps(
                    id_temps=int(d.strftime("%Y%m%d")),
                    date=d,
                    annee=d.year,
                    trimestre=f"T{(d.month - 1) // 3 + 1}",
                    mois=d.month,
                    nom_mois=MOIS[d.month - 1],
                    jour=d.day,
                )
            )
        for i, d, m, c, p, prix, q, r in VENTES:
            s.add(
                Vente(
                    id_vente=i,
                    date_vente=d,
                    id_magasin=m,
                    client_id=c,
                    produit_id=p,
                    prix_unitaire_tnd=prix,
                    quantite=q,
                    remise=r,
                    montant_vente=round(prix * q * (1 - r), 2),
                )
            )
        s.commit()
    return factory


def build_client(session_factory, api_key=None) -> TestClient:
    app = create_app()

    def _db():
        with session_factory() as s:
            yield s

    app.dependency_overrides[get_db] = _db
    app.dependency_overrides[get_settings] = lambda: Settings(api_key=api_key)
    return TestClient(app)


@pytest.fixture()
def client(session_factory):
    return build_client(session_factory)


@pytest.fixture()
def secured_client(session_factory):
    return build_client(session_factory, api_key="secret")
