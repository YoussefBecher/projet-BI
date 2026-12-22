"""Analyses avancées : comparaison de périodes, produits, magasins, segments de clients.

Comme le reste de l'API, tout le SQL reste portable (MySQL, MariaDB, SQLite) : les dates
limites sont calculées en Python et passées en paramètres, aucune fonction propre à un moteur.
"""

from datetime import date, timedelta

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.core import i18n
from app.db.models import Client, Magasin, Produit, Vente
from app.services.analytics import Filtres, _f, _filtrer, derniere_vente

GRANULARITES = ("jour", "semaine", "mois", "annee")


# --- Arithmétique de dates --------------------------------------------------------
def _decaler_annees(d: date, n: int) -> date:
    try:
        return d.replace(year=d.year + n)
    except ValueError:  # 29 février -> 28 février
        return d.replace(year=d.year + n, day=28)


def _decaler_mois(d: date, n: int) -> date:
    m = d.month - 1 + n
    annee, mois = d.year + m // 12, m % 12 + 1
    dernier = (date(annee + (mois == 12), mois % 12 + 1, 1) - timedelta(days=1)).day
    return date(annee, mois, min(d.day, dernier))


def _libelle(debut: date, fin: date, lang: str = "fr") -> str:
    if debut == fin:
        return i18n.jour(lang, debut)
    return i18n.t(lang, "periode.du_au", a=i18n.jour(lang, debut), b=i18n.jour(lang, fin))


def _ca_entre(
    db: Session, debut: date, fin: date, categorie: str | None, id_magasin: str | None
) -> tuple[float, int]:
    stmt = _filtrer(
        select(func.sum(Vente.montant_vente), func.count(Vente.id_vente)).select_from(Vente),
        Filtres(debut, fin, categorie, id_magasin),
    )
    ca, nb = db.execute(stmt).one()
    return _f(ca), int(nb or 0)


# --- Comparaison de périodes --------------------------------------------------------
def _periodes(granularite: str, ref: date) -> tuple[tuple, tuple, tuple | None]:
    """(courante, précédente, même période l'an passé), toutes « cumulées jusqu'à ref »."""
    if granularite == "jour":
        return (ref, ref), (ref - timedelta(days=1),) * 2, (_decaler_annees(ref, -1),) * 2
    if granularite == "semaine":
        debut = ref - timedelta(days=ref.weekday())  # lundi
        sept = timedelta(days=7)
        an = timedelta(days=364)  # 52 semaines : même jour de la semaine
        return (debut, ref), (debut - sept, ref - sept), (debut - an, ref - an)
    if granularite == "mois":
        prec, an = _decaler_mois(ref, -1), _decaler_annees(ref, -1)
        return ((ref.replace(day=1), ref), (prec.replace(day=1), prec), (an.replace(day=1), an))
    prec = _decaler_annees(ref, -1)  # année
    return (date(ref.year, 1, 1), ref), (date(prec.year, 1, 1), prec), None


def comparer_periodes(
    db: Session,
    granularite: str,
    ref: date,
    categorie: str | None = None,
    id_magasin: str | None = None,
    lang: str = "fr",
) -> dict:
    """Compare la période en cours (cumulée jusqu'à `ref`) à la précédente et à l'an passé.

    On compare des durées identiques (ex. 1er-9 novembre contre 1er-9 octobre), de sorte
    qu'une période inachevée ne fait pas apparaître une baisse artificielle.
    """
    cour, prec, an = _periodes(granularite, ref)

    def mesure(p):
        ca, nb = _ca_entre(db, p[0], p[1], categorie, id_magasin)
        return {
            "debut": p[0],
            "fin": p[1],
            "libelle": _libelle(*p, lang),
            "ca": ca,
            "nb_ventes": nb,
        }

    c = mesure(cour)

    def comparee(p):
        m = mesure(p)
        m["ecart"] = round(c["ca"] - m["ca"], 2)
        m["variation_pct"] = round((c["ca"] - m["ca"]) / m["ca"] * 100, 1) if m["ca"] else None
        return m

    return {
        "granularite": granularite,
        "date_reference": ref,
        "courante": c,
        "precedente": comparee(prec),
        "annee_precedente": comparee(an) if an else None,
    }


# --- Produits ---------------------------------------------------------------------
def performance_produits(
    db: Session, f: Filtres, critere: str = "quantite", limit: int = 10
) -> dict:
    qte = func.sum(Vente.quantite)
    ca = func.sum(Vente.montant_vente)
    base = _filtrer(
        select(
            Produit.produit_id,
            Produit.nom_produit,
            Produit.categorie,
            Produit.marque,
            qte,
            ca,
            func.count(Vente.id_vente),
        )
        .select_from(Vente)
        .group_by(Produit.produit_id, Produit.nom_produit, Produit.categorie, Produit.marque),
        f,
        join_produit=True,
    )
    cle, autre = (qte, ca) if critere == "quantite" else (ca, qte)

    def lignes(ordre):
        res = db.execute(base.order_by(*ordre, Produit.produit_id).limit(limit))
        return [
            {
                "produit_id": i,
                "nom_produit": nom,
                "categorie": cat,
                "marque": marque,
                "quantite": int(q or 0),
                "ca": _f(c),
                "nb_ventes": int(n or 0),
            }
            for i, nom, cat, marque, q, c, n in res
        ]

    vendus = select(Vente.produit_id).select_from(Vente).distinct()
    vendus = _filtrer(vendus, f)
    catalogue = select(func.count()).select_from(Produit)
    if f.categorie:
        catalogue = catalogue.where(Produit.categorie == f.categorie)
    total = int(db.scalar(catalogue) or 0)
    sans_vente = int(db.scalar(catalogue.where(Produit.produit_id.not_in(vendus))) or 0)
    return {
        "critere": critere,
        "top": lignes((cle.desc(), autre.desc())),
        "flop": lignes((cle.asc(), autre.asc())),
        "total_produits": total,
        "produits_vendus": total - sans_vente,
        "produits_sans_vente": sans_vente,
    }


# --- Magasins -----------------------------------------------------------------------
def classement_magasins(db: Session, f: Filtres) -> list[dict]:
    total = func.sum(Vente.montant_vente)
    stmt = _filtrer(
        select(Magasin.id_magasin, total, func.count(Vente.id_vente))
        .select_from(Vente)
        .join(Magasin, Magasin.id_magasin == Vente.id_magasin)
        .group_by(Magasin.id_magasin),
        f,
    )
    ventes = {i: (_f(ca), int(n or 0)) for i, ca, n in db.execute(stmt)}
    magasins = select(Magasin.id_magasin, Magasin.nom_magasin, Magasin.ville)
    if f.id_magasin:
        magasins = magasins.where(Magasin.id_magasin == f.id_magasin)
    lignes = []
    for i, nom, ville in db.execute(magasins):  # les magasins sans vente restent classés
        ca, n = ventes.get(i, (0.0, 0))
        lignes.append(
            {"id_magasin": i, "nom_magasin": nom, "ville": ville, "ca": ca, "nb_ventes": n}
        )
    lignes.sort(key=lambda x: (-x["ca"], x["nom_magasin"]))
    somme = sum(x["ca"] for x in lignes)
    moyenne = somme / len(lignes) if lignes else 0
    for rang, x in enumerate(lignes, start=1):
        x["rang"] = rang
        x["part_ca_pct"] = round(x["ca"] / somme * 100, 1) if somme else 0.0
        x["panier_moyen"] = round(x["ca"] / x["nb_ventes"], 2) if x["nb_ventes"] else 0.0
        x["ecart_moyenne_pct"] = round((x["ca"] - moyenne) / moyenne * 100, 1) if moyenne else None
    return lignes


# --- Segments de clients ---------------------------------------------------------------
SEGMENTS = ("nouveau", "fidele", "occasionnel", "inactif")


def _definitions(jn: int, ji: int, k: int, lang: str = "fr") -> dict[str, str]:
    return {
        "nouveau": i18n.t(lang, "seg.def.nouveau", jn=jn),
        "inactif": i18n.t(lang, "seg.def.inactif", ji=ji),
        "fidele": i18n.t(lang, "seg.def.fidele", k=k),
        "occasionnel": i18n.t(lang, "seg.def.occasionnel", k=k),
    }


def _par_client(f_scope: Filtres):
    return _filtrer(
        select(
            Vente.client_id.label("client_id"),
            func.min(Vente.date_vente).label("premier"),
            func.max(Vente.date_vente).label("dernier"),
            func.count(Vente.id_vente).label("nb"),
            func.sum(Vente.montant_vente).label("ca"),
        )
        .select_from(Vente)
        .group_by(Vente.client_id),
        f_scope,
    ).subquery()


def _expr_segment(sq, ref: date, jours_nouveau: int, jours_inactif: int, min_achats: int):
    """Segments exclusifs, évalués dans cet ordre : nouveau, inactif, fidèle, occasionnel."""
    return case(
        (sq.c.premier >= ref - timedelta(days=jours_nouveau), "nouveau"),
        (sq.c.dernier < ref - timedelta(days=jours_inactif), "inactif"),
        (sq.c.nb >= min_achats, "fidele"),
        else_="occasionnel",
    )


def segmenter_clients(
    db: Session,
    ref: date,
    jours_nouveau: int = 90,
    jours_inactif: int = 365,
    min_achats: int = 3,
    categorie: str | None = None,
    id_magasin: str | None = None,
    lang: str = "fr",
) -> dict:
    scope = Filtres(None, ref, categorie, id_magasin)  # rien après la date de référence
    sq = _par_client(scope)
    seg = _expr_segment(sq, ref, jours_nouveau, jours_inactif, min_achats)
    rows = db.execute(select(seg, func.count(), func.sum(sq.c.ca)).group_by(seg)).all()
    par = {s: (int(n), _f(ca)) for s, n, ca in rows}
    total = sum(n for n, _ in par.values())
    ca_total = sum(ca for _, ca in par.values())
    defs = _definitions(jours_nouveau, jours_inactif, min_achats, lang)
    segments = []
    for cle in SEGMENTS:
        n, ca = par.get(cle, (0, 0.0))
        segments.append(
            {
                "segment": cle,
                "libelle": i18n.t(lang, f"seg.{cle}"),
                "definition": defs[cle],
                "nb_clients": n,
                "part_pct": round(n / total * 100, 1) if total else 0.0,
                "ca": ca,
                "part_ca_pct": round(ca / ca_total * 100, 1) if ca_total else 0.0,
            }
        )
    sans_achat = None
    if not categorie and not id_magasin:  # sans filtre seulement : sinon la notion n'a pas de sens
        sans_achat = int(db.scalar(select(func.count()).select_from(Client)) or 0) - total
    return {
        "date_reference": ref,
        "jours_nouveau": jours_nouveau,
        "jours_inactif": jours_inactif,
        "min_achats": min_achats,
        "total_clients_actifs": total,
        "clients_sans_achat": sans_achat,
        "segments": segments,
    }


def clients_du_segment(
    db: Session,
    segment: str,
    ref: date,
    jours_nouveau: int,
    jours_inactif: int,
    min_achats: int,
    categorie: str | None,
    id_magasin: str | None,
    limit: int,
) -> list[dict]:
    sq = _par_client(Filtres(None, ref, categorie, id_magasin))
    seg = _expr_segment(sq, ref, jours_nouveau, jours_inactif, min_achats)
    stmt = (
        select(
            Client.id_client,
            Client.nom_client,
            Client.ville,
            sq.c.nb,
            sq.c.premier,
            sq.c.dernier,
            sq.c.ca,
        )
        .join(sq, sq.c.client_id == Client.id_client)
        .where(seg == segment)
        .order_by(sq.c.ca.desc(), Client.id_client)
        .limit(limit)
    )
    return [
        {
            "id_client": i,
            "nom_client": nom,
            "ville": ville,
            "nb_achats": int(nb),
            "premier_achat": premier,
            "dernier_achat": dernier,
            "ca": _f(ca),
            "jours_depuis_dernier_achat": (ref - dernier).days,
        }
        for i, nom, ville, nb, premier, dernier, ca in db.execute(stmt)
    ]


def date_reference_par_defaut(db: Session) -> date | None:
    """Fin des données : la date de la dernière vente de l'entrepôt."""
    return derniere_vente(db)
