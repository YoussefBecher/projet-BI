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


class Variation(BaseModel):
    periode: str = Field(description="Période de référence, ex. « Novembre 2024 »")
    ca: float = Field(description="CA de la période de référence (TND)")
    ecart: float = Field(description="CA du mois moins CA de référence (TND)")
    variation_pct: float | None = Field(
        description="Évolution en % (+ hausse / - baisse) ; null si la référence est à 0"
    )


class PerformanceMensuelle(BaseModel):
    annee: int
    mois: int = Field(ge=1, le=12)
    nom_mois: str
    ca: float = Field(description="Chiffre d'affaires du mois (TND)")
    nb_ventes: int
    objectif: float = Field(description="Objectif mensuel de CA (TND)")
    taux_realisation_pct: float | None = Field(
        description="CA / objectif en % ; null si l'objectif est 0"
    )
    ecart_objectif: float = Field(description="CA moins objectif (TND) ; négatif = sous l'objectif")
    partiel: bool = Field(
        description="Vrai si les données s'arrêtent avant la fin de ce mois : "
        "les comparaisons avec des mois entiers sont alors à interpréter avec prudence"
    )
    donnees_jusqu_au: date | None = Field(description="Date de la dernière vente de l'entrepôt")
    mois_precedent: Variation
    annee_precedente: Variation


class CategorieFaible(BaseModel):
    categorie: str
    sous_categorie: str | None = None
    ca: float
    nb_ventes: int
    part_ca_pct: float = Field(description="Part du CA total filtré, en %")


# --- Analyses avancées -------------------------------------------------------
class PeriodeCa(BaseModel):
    debut: date
    fin: date
    libelle: str
    ca: float = Field(description="Chiffre d'affaires de la période (TND)")
    nb_ventes: int


class PeriodeComparee(PeriodeCa):
    ecart: float = Field(description="CA de la période en cours moins celui-ci (TND)")
    variation_pct: float | None = Field(
        description="Évolution en % (+ hausse / - baisse) ; null si cette période est à 0"
    )


class ComparaisonPeriodes(BaseModel):
    granularite: str
    date_reference: date = Field(description="Les périodes sont cumulées jusqu'à cette date")
    courante: PeriodeCa
    precedente: PeriodeComparee
    annee_precedente: PeriodeComparee | None = Field(
        description="Même période un an plus tôt ; null pour la granularité « annee »"
    )


class ProduitVendu(BaseModel):
    produit_id: str
    nom_produit: str
    categorie: str | None = None
    marque: str | None = None
    quantite: int
    ca: float
    nb_ventes: int


class PerformanceProduits(BaseModel):
    critere: str
    top: list[ProduitVendu]
    flop: list[ProduitVendu] = Field(
        description="Produits vendus au moins une fois, du moins vendu au plus vendu"
    )
    total_produits: int
    produits_vendus: int
    produits_sans_vente: int


class MagasinClasse(BaseModel):
    rang: int
    id_magasin: str
    nom_magasin: str
    ville: str | None = None
    ca: float
    nb_ventes: int
    part_ca_pct: float
    panier_moyen: float
    ecart_moyenne_pct: float | None = Field(
        description="CA par rapport à la moyenne des magasins, en %"
    )


class SegmentClients(BaseModel):
    segment: str
    libelle: str
    definition: str
    nb_clients: int
    part_pct: float
    ca: float
    part_ca_pct: float


class SegmentationClients(BaseModel):
    date_reference: date
    jours_nouveau: int
    jours_inactif: int
    min_achats: int
    total_clients_actifs: int
    clients_sans_achat: int | None = Field(
        description="Clients inscrits sans achat ; null si un filtre catégorie ou magasin est actif"
    )
    segments: list[SegmentClients]


class ClientSegment(BaseModel):
    id_client: str
    nom_client: str
    ville: str | None = None
    nb_achats: int
    premier_achat: date
    dernier_achat: date
    ca: float
    jours_depuis_dernier_achat: int


class HealthOut(BaseModel):
    status: str
    version: str
    database: str | None = None


class ErrorOut(BaseModel):
    detail: str
    request_id: str | None = None


class Empreinte(BaseModel):
    derniere_vente: date | None = None
    nb_ventes: int
    ca_total: float
    empreinte: str


class PointMensuel(BaseModel):
    annee: int
    mois: int
    libelle: str
    ca: float


class PointPrevu(PointMensuel):
    bas: float
    haut: float


class TendanceCa(BaseModel):
    pente_mensuelle: float
    variation_annuelle_pct: float
    sens: str
    sens_libelle: str


class PrevisionsCa(BaseModel):
    modele: str
    modele_libelle: str
    mois_historique: int
    historique: list[PointMensuel]
    previsions: list[PointPrevu]
    tendance: TendanceCa
    erreur_moyenne_pct: float | None = None
    fiabilite: str
    fiabilite_libelle: str
    intervalle: str
    avertissement: str


class Alerte(BaseModel):
    code: str
    niveau: str
    titre: str
    detail: str
    valeur: float | None = None
    seuil: float | None = None


class ComptesAlertes(BaseModel):
    critique: int
    attention: int
    info: int


class Alertes(BaseModel):
    periode: str
    annee: int
    mois: int
    statut: str
    comptes: ComptesAlertes
    alertes: list[Alerte]


class ControleQualite(BaseModel):
    code: str
    famille: str
    libelle: str
    severite: str
    nb_anomalies: int
    nb_controles: int
    exemples: list[str]
    detail: dict[str, int]


class ComptesQualite(BaseModel):
    erreur: int
    avertissement: int
    ok: int


class RapportQualite(BaseModel):
    statut: str
    nb_controles: int
    nb_reussis: int
    score_pct: float
    comptes: ComptesQualite
    familles: dict[str, str]
    controles: list[ControleQualite]
