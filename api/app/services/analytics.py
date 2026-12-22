"""Requêtes analytiques sur le modèle en étoile.

Toutes les fonctions acceptent les mêmes filtres (période, catégorie, magasin),
comme les filtres du tableau de bord Tableau. Le SQL reste portable (MySQL,
MariaDB, SQLite pour les tests) : aucune fonction propre à un moteur.
"""

from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import Select, distinct, func, select
from sqlalchemy.orm import Session

from app.core import i18n
from app.db.models import Client, Magasin, Produit, Temps, Vente

MOIS_FR = [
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
    return [{"annee": a, "ca": _f(ca), "nb_ventes": n} for a, ca, n in db.execute(stmt)]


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
    return [{"categorie": c, "sous_categorie": sc, "ca": _f(ca)} for c, sc, ca in db.execute(stmt)]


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
        select(Vente.remise, nb, total)
        .select_from(Vente)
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


# --- Performance mensuelle et catégories faibles -------------------------------
def _bornes_mois(annee: int, mois: int) -> tuple[date, date]:
    debut = date(annee, mois, 1)
    suivant = date(annee + (mois == 12), mois % 12 + 1, 1)
    return debut, suivant - timedelta(days=1)


def _ca_mois(
    db: Session, annee: int, mois: int, categorie: str | None, id_magasin: str | None
) -> tuple[float, int]:
    debut, fin = _bornes_mois(annee, mois)
    stmt = _filtrer(
        select(func.sum(Vente.montant_vente), func.count(Vente.id_vente)).select_from(Vente),
        Filtres(debut, fin, categorie, id_magasin),
    )
    ca, nb = db.execute(stmt).one()
    return _f(ca), int(nb or 0)


def derniere_vente(db: Session) -> date | None:
    """Date de la vente la plus récente de tout l'entrepôt (fin des données)."""
    return db.scalar(select(func.max(Vente.date_vente)))


def _est_partiel(annee: int, mois: int, fin_donnees: date | None) -> bool:
    """Vrai si le mois contient la fin des données sans aller jusqu'à son dernier jour."""
    if fin_donnees is None or (fin_donnees.year, fin_donnees.month) != (annee, mois):
        return False
    return fin_donnees < _bornes_mois(annee, mois)[1]


def dernier_mois(
    db: Session, categorie: str | None = None, id_magasin: str | None = None
) -> tuple[int, int] | None:
    """(année, mois) du dernier mois COMPLET ayant des ventes, ou None s'il n'y en a aucune.

    Un mois dont les données s'arrêtent avant la fin du mois est écarté : le comparer
    à un mois entier donnerait une baisse artificielle.
    """
    stmt = _filtrer(
        select(func.max(Vente.date_vente)).select_from(Vente),
        Filtres(None, None, categorie, id_magasin),
    )
    d = db.scalar(stmt)
    if d is None:
        return None
    annee, mois = d.year, d.month
    if _est_partiel(annee, mois, derniere_vente(db)):
        annee, mois = (annee - 1, 12) if mois == 1 else (annee, mois - 1)
    return annee, mois


def _variation(annee: int, mois: int, ca_ref: float, ca: float, lang: str = "fr") -> dict:
    return {
        "periode": f"{i18n.mois(lang, mois)} {annee}",
        "ca": ca_ref,
        "ecart": round(ca - ca_ref, 2),
        # Pas de pourcentage si la période de référence n'a aucune vente (division par 0).
        "variation_pct": round((ca - ca_ref) / ca_ref * 100, 1) if ca_ref else None,
    }


def performance_mensuelle(
    db: Session,
    annee: int,
    mois: int,
    objectif: float,
    categorie: str | None = None,
    id_magasin: str | None = None,
    lang: str = "fr",
) -> dict:
    ca, nb = _ca_mois(db, annee, mois, categorie, id_magasin)
    pa, pm = (annee - 1, 12) if mois == 1 else (annee, mois - 1)
    ca_prec, _ = _ca_mois(db, pa, pm, categorie, id_magasin)
    ca_an, _ = _ca_mois(db, annee - 1, mois, categorie, id_magasin)
    fin_donnees = derniere_vente(db)
    return {
        "annee": annee,
        "mois": mois,
        "nom_mois": i18n.mois(lang, mois),
        "ca": ca,
        "nb_ventes": nb,
        "objectif": round(float(objectif), 2),
        "taux_realisation_pct": round(ca / objectif * 100, 1) if objectif else None,
        "ecart_objectif": round(ca - objectif, 2),
        "partiel": _est_partiel(annee, mois, fin_donnees),
        "donnees_jusqu_au": fin_donnees,
        "mois_precedent": _variation(pa, pm, ca_prec, ca, lang),
        "annee_precedente": _variation(annee - 1, mois, ca_an, ca, lang),
    }


def categories_faibles(
    db: Session, f: Filtres, limit: int, niveau: str = "categorie"
) -> list[dict]:
    """Catégories (ou sous-catégories) au plus faible chiffre d'affaires, en premier."""
    total = func.sum(Vente.montant_vente)
    cols = [Produit.categorie]
    if niveau == "sous_categorie":
        cols.append(Produit.sous_categorie)
    stmt = _filtrer(
        select(*cols, total, func.count(Vente.id_vente))
        .select_from(Vente)
        .group_by(*cols)
        .order_by(total.asc(), *cols)
        .limit(limit),
        f,
        join_produit=True,
    )
    rows = db.execute(stmt).all()
    ca_total = kpis(db, f)["ca_total"]
    out = []
    for row in rows:
        ca, nb = row[-2], row[-1]
        out.append(
            {
                "categorie": row[0] or "Non classé",
                "sous_categorie": (row[1] or "Non classé") if niveau == "sous_categorie" else None,
                "ca": _f(ca),
                "nb_ventes": int(nb or 0),
                "part_ca_pct": round(float(ca or 0) / ca_total * 100, 1) if ca_total else 0.0,
            }
        )
    return out
