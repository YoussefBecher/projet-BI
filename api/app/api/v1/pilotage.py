"""Pilotage : empreinte des données, prévisions et alertes."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import Lang
from app.core.config import Settings, get_settings
from app.core.i18n import t
from app.db.session import get_db
from app.schemas.models import Alertes, Empreinte, ErrorOut, PrevisionsCa, RapportQualite
from app.services import pilotage, qualite

router = APIRouter(tags=["Pilotage"])

DB = Annotated[Session, Depends(get_db)]
Categorie = Annotated[str | None, Query(description="Catégorie de produit")]
Magasin = Annotated[str | None, Query(description="Identifiant du magasin, ex. M01")]


@router.get(
    "/meta",
    response_model=Empreinte,
    summary="Empreinte des données (pour le rafraîchissement automatique)",
)
def get_meta(db: DB):
    return pilotage.empreinte(db)


@router.get(
    "/previsions",
    response_model=PrevisionsCa,
    summary="Prévision du chiffre d'affaires mensuel et tendance",
    responses={422: {"model": ErrorOut}},
)
def get_previsions(
    db: DB,
    horizon: Annotated[int, Query(ge=1, le=12, description="Nombre de mois à prévoir")] = 6,
    categorie: Categorie = None,
    id_magasin: Magasin = None,
    lang: Lang = "fr",
):
    res = pilotage.previsions(db, horizon, categorie, id_magasin, lang)
    if res is None:
        raise HTTPException(
            422,
            detail=t(lang, "prev.insuffisant", n=pilotage.MIN_HISTORIQUE),
        )
    return res


@router.get(
    "/alertes",
    response_model=Alertes,
    summary="Alertes intelligentes sur le dernier mois complet",
    responses={404: {"model": ErrorOut}},
)
def get_alertes(
    db: DB,
    settings: Annotated[Settings, Depends(get_settings)],
    objectif: Annotated[float | None, Query(ge=0, description="Objectif mensuel (TND)")] = None,
    categorie: Categorie = None,
    id_magasin: Magasin = None,
    lang: Lang = "fr",
):
    res = pilotage.alertes(
        db,
        settings.objectif_mensuel if objectif is None else objectif,
        categorie,
        id_magasin,
        settings.alerte_baisse_attention_pct,
        settings.alerte_baisse_critique_pct,
        settings.alerte_objectif_critique_pct,
        lang,
    )
    if res is None:
        raise HTTPException(404, detail=t(lang, "err.aucune_vente"))
    return res


@router.get(
    "/qualite",
    response_model=RapportQualite,
    summary="Contrôle de la qualité des données (doublons, manquants, erreurs, cohérence)",
)
def get_qualite(db: DB, lang: Lang = "fr"):
    return qualite.controler(db, lang)
