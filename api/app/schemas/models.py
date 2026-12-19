"""Schémas Pydantic (contrat de l'API)."""

from datetime import date
from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Page(BaseModel, Generic[T]):
    total: int = Field(description="Nombre total d'éléments correspondant aux filtres")
    limit: int
    offset: int
    items: list[T]


# --- Entités ---------------------------------------------------------------
class ClientOut(ORMModel):
    id_client: str
    nom_client: str
    email: str | None = None
    genre: str | None = None
    ville: str | None = None
    pays: str | None = None
    date_naissance: date | None = None
    age: int | None = None
    date_inscription: date | None = None


class ProduitOut(ORMModel):
    produit_id: str
    nom_produit: str
    categorie: str | None = None
    sous_categorie: str | None = None
    marque: str | None = None
    prix: float | None = Field(default=None, description="Prix en TND")
    devise: str | None = None
    date_lancement: date | None = None


class MagasinOut(ORMModel):
    id_magasin: str
    nom_magasin: str
    ville: str | None = None
    responsable: str | None = None
    date_ouverture: date | None = None


class VenteOut(ORMModel):
    id_vente: str
    date_vente: date
    id_magasin: str
    client_id: str
    produit_id: str
    prix_unitaire_tnd: float
    quantite: int
    remise: float
    montant_vente: float


# --- Analyses --------------------------------------------------------------
class KpisOut(BaseModel):
    ca_total: float = Field(description="Chiffre d'affaires total (TND)")
    nb_ventes: int
    panier_moyen: float
    clients_actifs: int
    remises_accordees: float = Field(description="Montant total des remises (TND)")


class CaAnnee(BaseModel):
    annee: int
    ca: float
    nb_ventes: int


class CaMois(BaseModel):
    mois: int
    nom_mois: str
    ca: float
    nb_ventes: int


class CaMagasin(BaseModel):
    id_magasin: str
    nom_magasin: str
    ca: float
    nb_ventes: int


class CaCategorie(BaseModel):
    categorie: str
    sous_categorie: str | None = None
    ca: float


class CaClient(BaseModel):
    id_client: str
    nom_client: str
    ca: float
    nb_ventes: int


class ImpactRemise(BaseModel):
    remise: float
    nb_ventes: int
    ca: float
    panier_moyen: float


class HealthOut(BaseModel):
    status: str
    version: str
    database: str | None = None


class ErrorOut(BaseModel):
    detail: str
    request_id: str | None = None
