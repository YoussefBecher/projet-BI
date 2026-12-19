"""Requêtes analytiques sur le modèle en étoile.

Toutes les fonctions acceptent les mêmes filtres (période, catégorie, magasin),
comme les filtres du tableau de bord Tableau. Le SQL reste portable (MySQL,
MariaDB, SQLite pour les tests) : aucune fonction propre à un moteur.
"""

from dataclasses import dataclass
from datetime import date

from sqlalchemy import Select, distinct, func, select
from sqlalchemy.orm import Session

from app.db.models import Client, Magasin, Produit, Temps, Vente


@dataclass(frozen=True)
class Filtres:
    date_debut: date | None = None
    date_fin: date | None = None
    categorie: str | None = None
    id_magasin: str | None = None


def _f(value) -> float:
    return round(float(value or 0), 2)


def _filtrer(stmt: Select, f: Filtres, *, join_produit: bool = False) -> Select:
    """Applique les filtres. La jointure Produit n'est ajoutée qu'une fois ici."""
    if join_produit or f.categorie:
        stmt = stmt.join(Produit, Produit.produit_id == Vente.produit_id)
    if f.date_debut:
        stmt = stmt.where(Vente.date_vente >= f.date_debut)
    if f.date_fin:
        stmt = stmt.where(Vente.date_vente <= f.date_fin)
    if f.categorie:
        stmt = stmt.where(Produit.categorie == f.categorie)
    if f.id_magasin:
        stmt = stmt.where(Vente.id_magasin == f.id_magasin)
    return stmt


def kpis(db: Session, f: Filtres) -> dict:
    stmt = _filtrer(
        select(
            func.sum(Vente.montant_vente),
            func.count(Vente.id_vente),
            func.count(distinct(Vente.client_id)),
            func.sum(Vente.prix_unitaire_tnd * Vente.quantite * Vente.remise),
        ).select_from(Vente),
        f,
    )
    ca, nb, clients, remises = db.execute(stmt).one()
    nb = int(nb or 0)
    return {
        "ca_total": _f(ca),
        "nb_ventes": nb,
        "panier_moyen": _f(float(ca or 0) / nb) if nb else 0.0,
        "clients_actifs": int(clients or 0),
        "remises_accordees": _f(remises),
    }


def ca_par_annee(db: Session, f: Filtres) -> list[dict]:
    stmt = _filtrer(
        select(
            Temps.annee,
            func.sum(Vente.montant_vente),
            func.count(Vente.id_vente),
        )
        .select_from(Vente)
        .join(Temps, Temps.date == Vente.date_vente)
        .group_by(Temps.annee)
        .order_by(Temps.annee),
        f,
    )
    return [
        {"annee": a, "ca": _f(ca), "nb_ventes": n} for a, ca, n in db.execute(stmt)
    ]


def ca_par_mois(db: Session, f: Filtres) -> list[dict]:
    """Cumul de toutes les années par mois (saisonnalité)."""
    stmt = _filtrer(
        select(
            Temps.mois,
            Temps.nom_mois,
            func.sum(Vente.montant_vente),
            func.count(Vente.id_vente),
        )
        .select_from(Vente)
        .join(Temps, Temps.date == Vente.date_vente)
        .group_by(Temps.mois, Temps.nom_mois)
        .order_by(Temps.mois),
        f,
    )
    return [
        {"mois": m, "nom_mois": nm, "ca": _f(ca), "nb_ventes": n}
        for m, nm, ca, n in db.execute(stmt)
    ]


def ca_par_magasin(db: Session, f: Filtres) -> list[dict]:
    total = func.sum(Vente.montant_vente)
    stmt = _filtrer(
        select(Magasin.id_magasin, Magasin.nom_magasin, total, func.count(Vente.id_vente))
        .select_from(Vente)
        .join(Magasin, Magasin.id_magasin == Vente.id_magasin)
        .group_by(Magasin.id_magasin, Magasin.nom_magasin)
        .order_by(total.desc()),
        f,
    )
    return [
        {"id_magasin": i, "nom_magasin": nom, "ca": _f(ca), "nb_ventes": n}
        for i, nom, ca, n in db.execute(stmt)
    ]


def ca_par_categorie(db: Session, f: Filtres) -> list[dict]:
    total = func.sum(Vente.montant_vente)
    stmt = _filtrer(
        select(Produit.categorie, Produit.sous_categorie, total)
        .select_from(Vente)
        .group_by(Produit.categorie, Produit.sous_categorie)
        .order_by(Produit.categorie, total.desc()),
        f,
        join_produit=True,
    )
    return [
        {"categorie": c, "sous_categorie": sc, "ca": _f(ca)}
        for c, sc, ca in db.execute(stmt)
    ]


def top_clients(db: Session, f: Filtres, limit: int) -> list[dict]:
    total = func.sum(Vente.montant_vente)
    stmt = _filtrer(
        select(Client.id_client, Client.nom_client, total, func.count(Vente.id_vente))
        .select_from(Vente)
        .join(Client, Client.id_client == Vente.client_id)
        .group_by(Client.id_client, Client.nom_client)
        .order_by(total.desc(), Client.id_client)
        .limit(limit),
        f,
    )
    return [
        {"id_client": i, "nom_client": nom, "ca": _f(ca), "nb_ventes": n}
        for i, nom, ca, n in db.execute(stmt)
    ]


def impact_remises(db: Session, f: Filtres) -> list[dict]:
    total = func.sum(Vente.montant_vente)
    nb = func.count(Vente.id_vente)
    stmt = _filtrer(
        select(Vente.remise, nb, total).select_from(Vente)
        .group_by(Vente.remise)
        .order_by(Vente.remise),
        f,
    )
    return [
        {
            "remise": _f(r),
            "nb_ventes": n,
            "ca": _f(ca),
            "panier_moyen": _f(float(ca or 0) / n) if n else 0.0,
        }
        for r, n, ca in db.execute(stmt)
    ]


def lister_ventes(db: Session, f: Filtres, limit: int, offset: int) -> tuple[int, list[Vente]]:
    base = _filtrer(select(Vente).select_from(Vente), f)
    total = db.scalar(select(func.count()).select_from(base.order_by(None).subquery()))
    items = db.scalars(
        base.order_by(Vente.date_vente.desc(), Vente.id_vente).limit(limit).offset(offset)
    ).all()
    return int(total or 0), list(items)
