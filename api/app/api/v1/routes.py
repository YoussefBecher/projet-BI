"""Routes de l'API v1."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import filtres, verifier_cle_api
from app.db.models import Client, Magasin, Produit, Vente
from app.db.session import get_db
from app.schemas.models import (
    CaAnnee,
    CaCategorie,
    CaClient,
    CaMagasin,
    CaMois,
    ClientOut,
    ErrorOut,
    ImpactRemise,
    KpisOut,
    MagasinOut,
    Page,
    ProduitOut,
    VenteOut,
)
from app.services import analytics
from app.services.analytics import Filtres

router = APIRouter(
    prefix="/api/v1",
    dependencies=[Depends(verifier_cle_api)],
    responses={401: {"model": ErrorOut}, 422: {"model": ErrorOut}},
)

DB = Annotated[Session, Depends(get_db)]
F = Annotated[Filtres, Depends(filtres)]
Limit = Annotated[int, Query(ge=1, le=200, description="Taille de page")]
Offset = Annotated[int, Query(ge=0, description="Décalage")]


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
def get_top_clients(
    db: DB, f: F, limit: Annotated[int, Query(ge=1, le=100)] = 10
):
    return analytics.top_clients(db, f, limit)


@router.get("/remises/impact", response_model=list[ImpactRemise], tags=["Analyses"])
def get_impact_remises(db: DB, f: F):
    return analytics.impact_remises(db, f)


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
