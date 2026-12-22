"""Dépendances communes : sécurité par clé d'API et filtres."""

import secrets
from datetime import date
from typing import Annotated, Literal

from fastapi import Depends, Header, HTTPException, Query, status

from app.core.config import Settings, get_settings
from app.services.analytics import Filtres


def verifier_cle_api(
    x_api_key: Annotated[str | None, Header()] = None,
    settings: Settings = Depends(get_settings),
) -> None:
    """Exige X-API-Key si une clé est configurée (comparaison à temps constant)."""
    if not settings.api_key:  # None ou chaîne vide (API_KEY= dans .env) : auth désactivée
        return
    if x_api_key is None or not secrets.compare_digest(x_api_key, settings.api_key):
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            detail="Clé d'API absente ou invalide",
            headers={"WWW-Authenticate": "ApiKey"},
        )


def filtres(
    date_debut: Annotated[date | None, Query(description="Date de début (AAAA-MM-JJ)")] = None,
    date_fin: Annotated[date | None, Query(description="Date de fin (AAAA-MM-JJ)")] = None,
    categorie: Annotated[str | None, Query(description="Catégorie de produit")] = None,
    id_magasin: Annotated[str | None, Query(description="Identifiant du magasin, ex. M01")] = None,
) -> Filtres:
    if date_debut and date_fin and date_debut > date_fin:
        raise HTTPException(
            422,
            detail="date_debut doit être antérieure ou égale à date_fin",
        )
    return Filtres(date_debut, date_fin, categorie, id_magasin)


Lang = Annotated[
    Literal["fr", "en"],
    Query(description="Langue des textes renvoyés : fr (défaut) ou en"),
]
