"""Analyses avancées : périodes, produits, magasins, segments de clients."""

from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import Lang, filtres
from app.core.i18n import t
from app.db.session import get_db
from app.schemas.models import (
    ClientSegment,
    ComparaisonPeriodes,
    ErrorOut,
    MagasinClasse,
    PerformanceProduits,
    SegmentationClients,
)
from app.services import analyses
from app.services.analytics import Filtres

router = APIRouter(tags=["Analyses avancées"])

DB = Annotated[Session, Depends(get_db)]
F = Annotated[Filtres, Depends(filtres)]
Categorie = Annotated[str | None, Query(description="Catégorie de produit")]
Magasin = Annotated[str | None, Query(description="Identifiant du magasin, ex. M01")]
Reference = Annotated[
    date | None,
    Query(description="Date de référence (AAAA-MM-JJ) ; défaut : date de la dernière vente"),
]
Segment = Literal["nouveau", "fidele", "occasionnel", "inactif"]


def _reference(db: Session, ref: date | None, lang: str = "fr") -> date:
    resolue = ref or analyses.date_reference_par_defaut(db)
    if resolue is None:
        raise HTTPException(404, detail=t(lang, "err.aucune_vente_entrepot"))
    return resolue


class _Seuils:
    """Seuils de segmentation des clients (paramètres de requête)."""

    def __init__(
        self,
        jours_nouveau: Annotated[int, Query(ge=7, le=365, description="Fenêtre « nouveau »")] = 90,
        jours_inactif: Annotated[int, Query(ge=30, le=730, description="Seuil « inactif »")] = 365,
        min_achats: Annotated[int, Query(ge=2, le=20, description="Achats pour être fidèle")] = 3,
    ):
        if jours_inactif <= jours_nouveau:
            raise HTTPException(422, detail="jours_inactif doit être supérieur à jours_nouveau")
        self.jours_nouveau, self.jours_inactif, self.min_achats = (
            jours_nouveau,
            jours_inactif,
            min_achats,
        )


Seuils = Annotated[_Seuils, Depends()]


@router.get(
    "/performance/comparaison",
    response_model=ComparaisonPeriodes,
    summary="Comparer jour, semaine, mois ou année",
    responses={404: {"model": ErrorOut}},
)
def get_comparaison(
    db: DB,
    granularite: Annotated[Literal["jour", "semaine", "mois", "annee"], Query()] = "mois",
    date_reference: Reference = None,
    categorie: Categorie = None,
    id_magasin: Magasin = None,
    lang: Lang = "fr",
):
    """Compare la période en cours à la précédente et à la même période l'an passé.
    Les périodes sont cumulées jusqu'à la date de référence et de durée identique."""
    ref = _reference(db, date_reference, lang)
    return analyses.comparer_periodes(db, granularite, ref, categorie, id_magasin, lang)


@router.get(
    "/produits/performance",
    response_model=PerformanceProduits,
    summary="Top et flop des produits",
)
def get_performance_produits(
    db: DB,
    f: F,
    critere: Annotated[Literal["quantite", "ca"], Query()] = "quantite",
    limit: Annotated[int, Query(ge=1, le=50)] = 10,
):
    return analyses.performance_produits(db, f, critere, limit)


@router.get(
    "/magasins/classement",
    response_model=list[MagasinClasse],
    summary="Classement des magasins par chiffre d'affaires",
)
def get_classement_magasins(db: DB, f: F):
    return analyses.classement_magasins(db, f)


@router.get(
    "/clients/segments",
    response_model=SegmentationClients,
    summary="Nouveaux clients, clients fidèles, occasionnels et inactifs",
    responses={404: {"model": ErrorOut}},
)
def get_segments_clients(
    db: DB,
    seuils: Seuils,
    date_reference: Reference = None,
    categorie: Categorie = None,
    id_magasin: Magasin = None,
    lang: Lang = "fr",
):
    ref = _reference(db, date_reference, lang)
    return analyses.segmenter_clients(
        db,
        ref,
        seuils.jours_nouveau,
        seuils.jours_inactif,
        seuils.min_achats,
        categorie,
        id_magasin,
        lang,
    )


@router.get(
    "/clients/segments/{segment}",
    response_model=list[ClientSegment],
    summary="Clients d'un segment (du plus gros chiffre d'affaires au plus petit)",
    responses={404: {"model": ErrorOut}},
)
def get_clients_du_segment(
    segment: Segment,
    db: DB,
    seuils: Seuils,
    limit: Annotated[int, Query(ge=1, le=200)] = 20,
    date_reference: Reference = None,
    categorie: Categorie = None,
    id_magasin: Magasin = None,
):
    ref = _reference(db, date_reference)
    return analyses.clients_du_segment(
        db,
        segment,
        ref,
        seuils.jours_nouveau,
        seuils.jours_inactif,
        seuils.min_achats,
        categorie,
        id_magasin,
        limit,
    )
