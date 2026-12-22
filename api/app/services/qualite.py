"""Contrôle de la qualité des données de l'entrepôt.

Chaque contrôle renvoie un nombre d'anomalies, le total d'éléments contrôlés et quelques
exemples. Le SQL reste portable (MySQL, MariaDB, SQLite) : pas de fonction propre à un moteur.
"""

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.core.i18n import t
from app.db.models import Client, Magasin, Produit, Temps, Vente

EXEMPLES = 3
TOLERANCE_MONTANT = 0.01
FAMILLES = ("doublons", "manquants", "erreurs", "coherence")


def _controle(code, famille, libelle, nb, sur, severite, exemples=None, detail=None) -> dict:
    nb = int(nb or 0)
    return {
        "code": code,
        "famille": famille,
        "libelle": libelle,
        "severite": severite if nb else "ok",
        "nb_anomalies": nb,
        "nb_controles": int(sur or 0),
        "exemples": [str(x) for x in (exemples or [])][:EXEMPLES],
        "detail": detail or {},
    }


def _compter(db: Session, table) -> int:
    return int(db.scalar(select(func.count()).select_from(table)) or 0)


def _ids(db: Session, stmt) -> list:
    return list(db.scalars(stmt.limit(EXEMPLES)))


def _vide(col):
    return or_(col.is_(None), func.trim(col) == "")


def _doublons(db: Session, cle_groupe, id_col, nb_total: int, where=None):
    """(lignes en trop, exemples d'identifiants) pour un regroupement de colonnes."""
    base = select(func.count(id_col).label("n"), func.min(id_col).label("ex")).group_by(*cle_groupe)
    if where is not None:
        base = base.where(where)
    sous = base.having(func.count(id_col) > 1).subquery()
    en_trop = db.scalar(select(func.coalesce(func.sum(sous.c.n - 1), 0)))
    exemples = list(db.scalars(select(sous.c.ex).limit(EXEMPLES)))
    return en_trop, exemples


def controler(db: Session, lang: str = "fr") -> dict:
    nb_c, nb_p, nb_m, nb_v = (_compter(db, t) for t in (Client, Produit, Magasin, Vente))
    liste: list[dict] = []
    ajouter = liste.append

    # --- Doublons -----------------------------------------------------------------------
    n, ex = _doublons(
        db, [func.lower(Client.email)], Client.id_client, nb_c, where=~_vide(Client.email)
    )
    ajouter(
        _controle(
            "doublon_email",
            "doublons",
            "Clients avec une adresse e-mail en double",
            n,
            nb_c,
            "avertissement",
            ex,
        )
    )
    n, ex = _doublons(db, [Produit.nom_produit, Produit.marque], Produit.produit_id, nb_p)
    ajouter(
        _controle(
            "doublon_produit",
            "doublons",
            "Produits en double (même nom et même marque)",
            n,
            nb_p,
            "avertissement",
            ex,
        )
    )
    n, ex = _doublons(
        db,
        [
            Vente.date_vente,
            Vente.id_magasin,
            Vente.client_id,
            Vente.produit_id,
            Vente.quantite,
            Vente.prix_unitaire_tnd,
        ],
        Vente.id_vente,
        nb_v,
    )
    ajouter(
        _controle(
            "doublon_vente",
            "doublons",
            "Lignes de vente identiques en double",
            n,
            nb_v,
            "erreur",
            ex,
        )
    )

    # --- Valeurs manquantes ---------------------------------------------------------------
    def manquants(code, libelle, table, colonnes, id_col, total):
        par_col, exemples = {}, []
        for nom, col in colonnes.items():
            nb = int(db.scalar(select(func.count()).select_from(table).where(_vide(col))) or 0)
            if nb:
                par_col[nom] = nb
                if len(exemples) < EXEMPLES:
                    exemples += _ids(db, select(id_col).where(_vide(col)))
        ajouter(
            _controle(
                code,
                "manquants",
                libelle,
                sum(par_col.values()),
                total * len(colonnes),
                "avertissement",
                exemples[:EXEMPLES],
                par_col,
            )
        )

    manquants(
        "manquants_clients",
        "Valeurs manquantes (clients)",
        Client,
        {
            "Email": Client.email,
            "Genre": Client.genre,
            "Ville": Client.ville,
            "Pays": Client.pays,
            "Date de naissance": Client.date_naissance,
            "Date d'inscription": Client.date_inscription,
        },
        Client.id_client,
        nb_c,
    )
    manquants(
        "manquants_produits",
        "Valeurs manquantes (produits)",
        Produit,
        {
            "Catégorie": Produit.categorie,
            "Sous-catégorie": Produit.sous_categorie,
            "Marque": Produit.marque,
            "Prix": Produit.prix,
            "Date de lancement": Produit.date_lancement,
        },
        Produit.produit_id,
        nb_p,
    )
    manquants(
        "manquants_magasins",
        "Valeurs manquantes (magasins)",
        Magasin,
        {
            "Ville": Magasin.ville,
            "Responsable": Magasin.responsable,
            "Date d'ouverture": Magasin.date_ouverture,
        },
        Magasin.id_magasin,
        nb_m,
    )

    # --- Erreurs de valeurs -----------------------------------------------------------------
    def simple(code, famille, libelle, cond, table, id_col, total, severite="erreur"):
        nb = db.scalar(select(func.count()).select_from(table).where(cond))
        ajouter(
            _controle(
                code, famille, libelle, nb, total, severite, _ids(db, select(id_col).where(cond))
            )
        )

    simple(
        "email_invalide",
        "erreurs",
        "Adresses e-mail invalides",
        and_(~_vide(Client.email), or_(~Client.email.like("%_@_%._%"), Client.email.like("% %"))),
        Client,
        Client.id_client,
        nb_c,
        "avertissement",
    )
    simple(
        "age_incoherent",
        "erreurs",
        "Âges impossibles (négatifs ou supérieurs à 110 ans)",
        or_(Client.age < 0, Client.age > 110),
        Client,
        Client.id_client,
        nb_c,
    )
    simple(
        "quantite_invalide",
        "erreurs",
        "Quantités nulles ou négatives",
        Vente.quantite <= 0,
        Vente,
        Vente.id_vente,
        nb_v,
    )
    simple(
        "prix_invalide",
        "erreurs",
        "Prix unitaires nuls ou négatifs",
        Vente.prix_unitaire_tnd <= 0,
        Vente,
        Vente.id_vente,
        nb_v,
    )
    simple(
        "remise_invalide",
        "erreurs",
        "Remises hors de l'intervalle 0 à 100 %",
        or_(Vente.remise < 0, Vente.remise > 1),
        Vente,
        Vente.id_vente,
        nb_v,
    )
    ecart = func.abs(
        Vente.montant_vente - Vente.prix_unitaire_tnd * Vente.quantite * (1 - Vente.remise)
    )
    simple(
        "montant_incoherent",
        "erreurs",
        "Montants différents de prix × quantité × (1 − remise)",
        ecart > TOLERANCE_MONTANT,
        Vente,
        Vente.id_vente,
        nb_v,
    )

    # --- Cohérence entre tables ----------------------------------------------------------------
    def jointure(code, libelle, cible, cle, cond, severite="avertissement"):
        stmt = select(Vente.id_vente).join(cible, cle).where(cond)
        nb = db.scalar(select(func.count()).select_from(stmt.subquery()))
        ajouter(_controle(code, "coherence", libelle, nb, nb_v, severite, _ids(db, stmt)))

    jointure(
        "vente_avant_inscription",
        "Ventes datées avant l'inscription du client",
        Client,
        Client.id_client == Vente.client_id,
        Vente.date_vente < Client.date_inscription,
    )
    jointure(
        "vente_avant_lancement",
        "Ventes datées avant le lancement du produit",
        Produit,
        Produit.produit_id == Vente.produit_id,
        Vente.date_vente < Produit.date_lancement,
    )
    jointure(
        "vente_avant_ouverture",
        "Ventes datées avant l'ouverture du magasin",
        Magasin,
        Magasin.id_magasin == Vente.id_magasin,
        Vente.date_vente < Magasin.date_ouverture,
    )

    def orphelines(code, libelle, cible, cle_cible, cle_vente):
        stmt = (
            select(Vente.id_vente)
            .outerjoin(cible, cle_cible == cle_vente)
            .where(cle_cible.is_(None))
        )
        nb = db.scalar(select(func.count()).select_from(stmt.subquery()))
        ajouter(_controle(code, "coherence", libelle, nb, nb_v, "erreur", _ids(db, stmt)))

    orphelines(
        "vente_sans_client",
        "Ventes dont le client n'existe pas",
        Client,
        Client.id_client,
        Vente.client_id,
    )
    orphelines(
        "vente_sans_produit",
        "Ventes dont le produit n'existe pas",
        Produit,
        Produit.produit_id,
        Vente.produit_id,
    )
    orphelines(
        "vente_sans_magasin",
        "Ventes dont le magasin n'existe pas",
        Magasin,
        Magasin.id_magasin,
        Vente.id_magasin,
    )
    orphelines(
        "vente_hors_calendrier",
        "Ventes dont la date est absente de la table Temps",
        Temps,
        Temps.date,
        Vente.date_vente,
    )

    for c in liste:  # textes dans la langue demandée (les codes restent stables)
        c["libelle"] = t(lang, f"q.{c['code']}")
        c["detail"] = {t(lang, f"q.col.{k}"): v for k, v in c["detail"].items()}

    nb_ok = sum(1 for c in liste if c["severite"] == "ok")
    comptes = {
        s: sum(1 for c in liste if c["severite"] == s) for s in ("erreur", "avertissement", "ok")
    }
    statut = (
        "erreur" if comptes["erreur"] else "avertissement" if comptes["avertissement"] else "ok"
    )
    return {
        "statut": statut,
        "nb_controles": len(liste),
        "nb_reussis": nb_ok,
        "score_pct": round(nb_ok / len(liste) * 100, 1) if liste else 100.0,
        "comptes": comptes,
        "familles": {f: t(lang, f"q.fam.{f}") for f in FAMILLES},
        "controles": liste,
    }
