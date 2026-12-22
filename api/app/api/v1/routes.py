"""Routes de l'API v1."""

from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import Lang, filtres, verifier_cle_api
from app.api.v1 import analyses as analyses_routes
from app.api.v1 import pilotage as pilotage_routes
from app.core.config import Settings, get_settings
from app.core.i18n import t
from app.db.models import Client, Magasin, Produit, Vente
from app.db.session import get_db
from app.schemas.models import (
    CaAnnee,
    CaCategorie,
    CaClient,
    CaMagasin,
    CaMois,
    CategorieFaible,
    ClientOut,
    ErrorOut,
    ImpactRemise,
    KpisOut,
    MagasinOut,
    Page,
    PerformanceMensuelle,
    ProduitOut,
    VenteOut,
)
from app.services import analytics, exports, rapport
from app.services.analytics import Filtres

router = APIRouter(
    prefix="/api/v1",
    dependencies=[Depends(verifier_cle_api)],
    responses={401: {"model": ErrorOut}, 422: {"model": ErrorOut}},
)

# Inclus en premier : /clients/segments doit être déclaré avant /clients/{id_client}.
router.include_router(analyses_routes.router)
router.include_router(pilotage_routes.router)

DB = Annotated[Session, Depends(get_db)]
F = Annotated[Filtres, Depends(filtres)]
Limit = Annotated[int, Query(ge=1, le=200, description="Taille de page")]
Offset = Annotated[int, Query(ge=0, description="Décalage")]
Annee = Annotated[int | None, Query(ge=2000, le=2100, description="Année du mois analysé")]
Mois = Annotated[int | None, Query(ge=1, le=12, description="Mois analysé (1 à 12)")]
Objectif = Annotated[
    float | None,
    Query(ge=0, description="Objectif mensuel (TND) ; défaut : OBJECTIF_MENSUEL (.env)"),
]
Config = Annotated[Settings, Depends(get_settings)]


def _cible(annee: int | None, mois: int | None) -> tuple[int, int] | None:
    if (annee is None) != (mois is None):
        raise HTTPException(422, detail="annee et mois doivent être fournis ensemble")
    return (annee, mois) if annee is not None else None


# --- Analyses (mêmes indicateurs que le tableau de bord Tableau) -------------
@router.get("/kpis", response_model=KpisOut, tags=["Analyses"], summary="Indicateurs clés")
def get_kpis(db: DB, f: F):
    return analytics.kpis(db, f)


@router.get("/ventes/par-annee", response_model=list[CaAnnee], tags=["Analyses"])
def get_ca_par_annee(db: DB, f: F):
    return analytics.ca_par_annee(db, f)


@router.get("/ventes/par-mois", response_model=list[CaMois], tags=["Analyses"])
def get_ca_par_mois(db: DB, f: F):
    return analytics.ca_par_mois(db, f)


@router.get("/ventes/par-magasin", response_model=list[CaMagasin], tags=["Analyses"])
def get_ca_par_magasin(db: DB, f: F):
    return analytics.ca_par_magasin(db, f)


@router.get("/ventes/par-categorie", response_model=list[CaCategorie], tags=["Analyses"])
def get_ca_par_categorie(db: DB, f: F):
    return analytics.ca_par_categorie(db, f)


@router.get("/clients/top", response_model=list[CaClient], tags=["Analyses"])
def get_top_clients(db: DB, f: F, limit: Annotated[int, Query(ge=1, le=100)] = 10):
    return analytics.top_clients(db, f, limit)


@router.get("/remises/impact", response_model=list[ImpactRemise], tags=["Analyses"])
def get_impact_remises(db: DB, f: F):
    return analytics.impact_remises(db, f)


@router.get(
    "/performance/mensuelle",
    response_model=PerformanceMensuelle,
    tags=["Analyses"],
    summary="Performance d'un mois : objectif, écart, comparaisons",
    responses={404: {"model": ErrorOut}},
)
def get_performance_mensuelle(
    db: DB,
    config: Config,
    annee: Annee = None,
    mois: Mois = None,
    objectif: Objectif = None,
    categorie: Annotated[str | None, Query(description="Catégorie de produit")] = None,
    id_magasin: Annotated[str | None, Query(description="Identifiant du magasin")] = None,
    lang: Lang = "fr",
):
    """CA du mois, taux de réalisation de l'objectif, écart, et évolution par rapport
    au mois précédent et au même mois de l'année précédente.
    Sans `annee` ni `mois`, le dernier mois complet ayant des ventes est analysé."""
    cible = _cible(annee, mois) or analytics.dernier_mois(db, categorie, id_magasin)
    if cible is None:
        raise HTTPException(404, detail=t(lang, "err.aucune_vente"))
    return analytics.performance_mensuelle(
        db,
        cible[0],
        cible[1],
        config.objectif_mensuel if objectif is None else objectif,
        categorie,
        id_magasin,
        lang,
    )


@router.get(
    "/categories/moins-performantes",
    response_model=list[CategorieFaible],
    tags=["Analyses"],
    summary="Catégories (ou sous-catégories) au plus faible chiffre d'affaires",
)
def get_categories_faibles(
    db: DB,
    f: F,
    limit: Annotated[int, Query(ge=1, le=50)] = 3,
    niveau: Annotated[Literal["categorie", "sous_categorie"], Query()] = "categorie",
):
    return analytics.categories_faibles(db, f, limit, niveau)


# --- Exports -----------------------------------------------------------------
def _nom_export(extension: str) -> str:
    return f"ventes_bi_{date.today():%Y%m%d}.{extension}"


@router.get(
    "/export/excel",
    tags=["Exports"],
    summary="Export Excel (.xlsx) des analyses filtrées",
    response_class=Response,
    responses={200: {"content": {exports.XLSX: {}}, "description": "Classeur Excel"}},
)
def export_excel(
    db: DB,
    f: F,
    config: Config,
    annee: Annee = None,
    mois: Mois = None,
    objectif: Objectif = None,
    lang: Lang = "fr",
):
    _cible(annee, mois)
    data = exports.collecter(
        db, f, annee, mois, config.objectif_mensuel if objectif is None else objectif, lang
    )
    return Response(
        exports.construire_excel(db, f, data),
        media_type=exports.XLSX,
        headers={"Content-Disposition": f'attachment; filename="{_nom_export("xlsx")}"'},
    )


@router.get(
    "/export/pdf",
    tags=["Exports"],
    summary="Export PDF du rapport de performance",
    response_class=Response,
    responses={200: {"content": {exports.PDF: {}}, "description": "Document PDF"}},
)
def export_pdf(
    db: DB,
    f: F,
    config: Config,
    annee: Annee = None,
    mois: Mois = None,
    objectif: Objectif = None,
    commentaire: Annotated[
        str | None, Query(max_length=1000, description="Commentaire ajouté au rapport")
    ] = None,
    lang: Lang = "fr",
):
    _cible(annee, mois)
    data = exports.collecter(
        db, f, annee, mois, config.objectif_mensuel if objectif is None else objectif, lang
    )
    return Response(
        rapport.construire_rapport(data, commentaire, config.logo_path),
        media_type=exports.PDF,
        headers={"Content-Disposition": f'attachment; filename="{_nom_export("pdf")}"'},
    )


# --- Ventes ------------------------------------------------------------------
@router.get("/ventes", response_model=Page[VenteOut], tags=["Ventes"])
def get_ventes(db: DB, f: F, limit: Limit = 50, offset: Offset = 0):
    total, items = analytics.lister_ventes(db, f, limit, offset)
    return Page[VenteOut](
        total=total,
        limit=limit,
        offset=offset,
        items=[VenteOut.model_validate(v) for v in items],
    )


@router.get(
    "/ventes/{id_vente}",
    response_model=VenteOut,
    tags=["Ventes"],
    responses={404: {"model": ErrorOut}},
)
def get_vente(id_vente: str, db: DB):
    vente = db.get(Vente, id_vente)
    if vente is None:
        raise HTTPException(404, detail=f"Vente {id_vente} introuvable")
    return vente


# --- Référentiels ------------------------------------------------------------
@router.get("/magasins", response_model=list[MagasinOut], tags=["Référentiels"])
def get_magasins(db: DB):
    return db.scalars(select(Magasin).order_by(Magasin.id_magasin)).all()


@router.get("/produits", response_model=Page[ProduitOut], tags=["Référentiels"])
def get_produits(
    db: DB,
    limit: Limit = 50,
    offset: Offset = 0,
    categorie: str | None = None,
):
    stmt = select(Produit)
    if categorie:
        stmt = stmt.where(Produit.categorie == categorie)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    items = db.scalars(stmt.order_by(Produit.produit_id).limit(limit).offset(offset)).all()
    return Page[ProduitOut](
        total=total,
        limit=limit,
        offset=offset,
        items=[ProduitOut.model_validate(p) for p in items],
    )


@router.get("/clients", response_model=Page[ClientOut], tags=["Référentiels"])
def get_clients(
    db: DB,
    limit: Limit = 50,
    offset: Offset = 0,
    ville: str | None = None,
):
    stmt = select(Client)
    if ville:
        stmt = stmt.where(Client.ville == ville)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    items = db.scalars(stmt.order_by(Client.id_client).limit(limit).offset(offset)).all()
    return Page[ClientOut](
        total=total,
        limit=limit,
        offset=offset,
        items=[ClientOut.model_validate(c) for c in items],
    )


@router.get(
    "/clients/{id_client}",
    response_model=ClientOut,
    tags=["Référentiels"],
    responses={404: {"model": ErrorOut}},
)
def get_client(id_client: str, db: DB):
    client = db.get(Client, id_client)
    if client is None:
        raise HTTPException(404, detail=f"Client {id_client} introuvable")
    return client
