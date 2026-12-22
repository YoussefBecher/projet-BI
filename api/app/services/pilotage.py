"""Pilotage : empreinte des données, prévisions de CA et alertes.

Les prévisions sont volontairement simples et explicables : tendance linéaire
(moindres carrés) éventuellement corrigée d'une saisonnalité multiplicative. Le
modèle est choisi par rétro-test sur les derniers mois complets, et la fiabilité
(erreur moyenne en %) est toujours renvoyée avec la prévision.
"""

from statistics import mean, pstdev

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import i18n
from app.core.i18n import t
from app.db.models import Magasin, Produit, Vente
from app.services import analyses, analytics, qualite
from app.services.analytics import Filtres

FENETRE_MOIS = 36
BACKTEST_MOIS = 6
MIN_HISTORIQUE = 12
MIN_SAISON = 24
Z_80 = 1.2816


# --- Empreinte (rafraîchissement automatique) ----------------------------------------
def empreinte(db: Session) -> dict:
    """Résumé léger de l'entrepôt : le tableau de bord ne se recharge que s'il change."""
    derniere, nb, ca = db.execute(
        select(
            func.max(Vente.date_vente), func.count(Vente.id_vente), func.sum(Vente.montant_vente)
        )
    ).one()
    ca = round(float(ca or 0), 2)
    nb = int(nb or 0)
    return {
        "derniere_vente": derniere,
        "nb_ventes": nb,
        "ca_total": ca,
        "empreinte": f"{derniere}|{nb}|{ca}",
    }


# --- Séries mensuelles ----------------------------------------------------------------
def _mois_suivant(a: int, m: int) -> tuple[int, int]:
    return (a + (m == 12), m % 12 + 1)


def serie_mensuelle(
    db: Session, categorie: str | None = None, id_magasin: str | None = None
) -> list[dict]:
    """CA par mois COMPLET, sans trou (un mois sans vente vaut 0).

    Le premier mois est écarté s'il est incomplet (les données démarrent en cours de mois),
    ainsi que le dernier si les données s'arrêtent avant sa fin.
    """
    f = Filtres(None, None, categorie, id_magasin)
    annee = func.extract("year", Vente.date_vente)
    mois = func.extract("month", Vente.date_vente)
    stmt = analytics._filtrer(
        select(annee, mois, func.sum(Vente.montant_vente)).select_from(Vente), f
    ).group_by(annee, mois)
    ca = {(int(a), int(m)): float(v or 0) for a, m, v in db.execute(stmt)}
    debut_donnees = db.scalar(select(func.min(Vente.date_vente)))
    fin_donnees = analytics.derniere_vente(db)
    if not ca or debut_donnees is None or fin_donnees is None:
        return []
    premier = (debut_donnees.year, debut_donnees.month)
    if debut_donnees.day > 1:
        premier = _mois_suivant(*premier)
    dernier = (fin_donnees.year, fin_donnees.month)
    if analytics._est_partiel(*dernier, fin_donnees):
        dernier = (dernier[0] - (dernier[1] == 1), 12 if dernier[1] == 1 else dernier[1] - 1)
    serie, cle = [], premier
    while cle <= dernier:
        serie.append({"annee": cle[0], "mois": cle[1], "ca": round(ca.get(cle, 0.0), 2)})
        cle = _mois_suivant(*cle)
    return serie


# --- Modèles de prévision --------------------------------------------------------------
def _ols(y: list[float]) -> tuple[float, float]:
    """Pente et ordonnée à l'origine de y = a·t + b (t = 0..n-1)."""
    n = len(y)
    tm, ym = (n - 1) / 2, mean(y)
    var = sum((t - tm) ** 2 for t in range(n))
    a = sum((t - tm) * (v - ym) for t, v in enumerate(y)) / var if var else 0.0
    return a, ym - a * tm


def _indices_saison(y: list[float], mois: list[int], a: float, b: float) -> dict[int, float]:
    rapports: dict[int, list[float]] = {}
    for k, (v, m) in enumerate(zip(y, mois, strict=True)):
        base = a * k + b
        if base > 0:
            rapports.setdefault(m, []).append(v / base)
    brut = {m: mean(r) for m, r in rapports.items()}
    moy = mean(brut.values()) if brut else 1.0
    return {m: brut.get(m, moy) / moy for m in range(1, 13)}


def _ajuster(y: list[float], mois: list[int], saison: bool):
    a, b = _ols(y)
    idx = _indices_saison(y, mois, a, b) if saison else dict.fromkeys(range(1, 13), 1.0)

    def predire(t: int, m: int) -> float:
        return max((a * t + b) * idx[m], 0.0)

    return a, b, predire


def _mape(reels: list[float], prevus: list[float]) -> float | None:
    pairs = [(r, p) for r, p in zip(reels, prevus, strict=True) if r > 0]
    return mean(abs(r - p) / r for r, p in pairs) * 100 if pairs else None


def previsions(
    db: Session, horizon: int, categorie=None, id_magasin=None, lang: str = "fr"
) -> dict | None:
    """Prévision du CA mensuel ; None si l'historique est insuffisant."""
    serie = serie_mensuelle(db, categorie, id_magasin)[-FENETRE_MOIS:]
    if len(serie) < MIN_HISTORIQUE:
        return None
    y = [s["ca"] for s in serie]
    mois = [s["mois"] for s in serie]
    n = len(y)

    # Rétro-test : on cache les derniers mois, on les prévoit, on mesure l'erreur.
    candidats = {"tendance": False}  # codes stables : « tendance », « tendance_saisonnalite »
    if n >= MIN_SAISON:
        candidats["tendance_saisonnalite"] = True
    scores: dict[str, float | None] = {}
    if n - BACKTEST_MOIS >= MIN_HISTORIQUE - 3:
        appr, test = y[:-BACKTEST_MOIS], y[-BACKTEST_MOIS:]
        for nom, saison in candidats.items():
            *_, predire = _ajuster(appr, mois[:-BACKTEST_MOIS], saison)
            prevus = [predire(len(appr) + i, mois[len(appr) + i]) for i in range(BACKTEST_MOIS)]
            scores[nom] = _mape(test, prevus)
    valides = {k: v for k, v in scores.items() if v is not None}
    modele = min(valides, key=valides.get) if valides else "tendance"
    erreur = valides.get(modele)

    a, b, predire = _ajuster(y, mois, candidats.get(modele, False))
    residus = [v - predire(t, mois[t]) for t, v in enumerate(y)]
    sigma = pstdev(residus) if len(residus) > 1 else 0.0

    a_, m_ = serie[-1]["annee"], serie[-1]["mois"]
    prev = []
    for h in range(1, horizon + 1):
        a_, m_ = _mois_suivant(a_, m_)
        centre = predire(n - 1 + h, m_)
        prev.append(
            {
                "annee": a_,
                "mois": m_,
                "libelle": f"{i18n.mois(lang, m_)} {a_}",
                "ca": round(centre, 2),
                "bas": round(max(centre - Z_80 * sigma, 0.0), 2),
                "haut": round(centre + Z_80 * sigma, 2),
            }
        )
    moyenne = mean(y)
    variation_an = a * 12 / moyenne * 100 if moyenne else 0.0
    sens = "stable" if abs(variation_an) < 2 else ("hausse" if variation_an > 0 else "baisse")
    if erreur is None:
        fiabilite = "indeterminee"
    elif erreur < 20:
        fiabilite = "bonne"
    elif erreur < 40:
        fiabilite = "moyenne"
    else:
        fiabilite = "faible"
    return {
        "modele": modele,
        "modele_libelle": t(
            lang, "prev.modele.saison" if "saison" in modele else "prev.modele.tendance"
        ),
        "mois_historique": n,
        "historique": [
            {**s, "libelle": f"{i18n.mois(lang, s['mois'])} {s['annee']}"} for s in serie
        ],
        "previsions": prev,
        "tendance": {
            "pente_mensuelle": round(a, 2),
            "variation_annuelle_pct": round(variation_an, 1),
            "sens": sens,
            "sens_libelle": t(lang, f"prev.sens.{sens}"),
        },
        "erreur_moyenne_pct": round(erreur, 1) if erreur is not None else None,
        "fiabilite": fiabilite,
        "fiabilite_libelle": t(lang, f"prev.fiab.{fiabilite}"),
        "intervalle": "80 %" if lang == "fr" else "80%",
        "avertissement": t(lang, "prev.avertissement"),
    }


# --- Alertes --------------------------------------------------------------------------
def _tnd(lang: str, v: float) -> str:
    return f"{i18n.nombre(lang, v)} TND"


ORDRE = {"critique": 0, "attention": 1, "info": 2}


def _alerte(code, niveau, titre, detail, valeur=None, seuil=None) -> dict:
    return {
        "code": code,
        "niveau": niveau,
        "titre": titre,
        "detail": detail,
        "valeur": valeur,
        "seuil": seuil,
    }


def _mois_avant(a: int, m: int) -> tuple[int, int]:
    return (a - (m == 1), 12 if m == 1 else m - 1)


def alertes(
    db: Session,
    objectif: float,
    categorie: str | None,
    id_magasin: str | None,
    seuil_attention: float,
    seuil_critique: float,
    objectif_critique: float,
    lang: str = "fr",
) -> dict | None:
    cible = analytics.dernier_mois(db, categorie, id_magasin)
    if cible is None:
        return None
    a, m = cible
    libelle = f"{i18n.mois(lang, m)} {a}"
    liste: list[dict] = []
    ca, _ = analytics._ca_mois(db, a, m, categorie, id_magasin)
    pa, pm = _mois_avant(a, m)
    prec, _ = analytics._ca_mois(db, pa, pm, categorie, id_magasin)
    ref = f"{i18n.mois(lang, pm)} {pa}"
    pct = lambda v, signe=False: i18n.nombre(lang, v, 1, signe)  # noqa: E731

    # 1. Objectif mensuel
    if objectif:
        taux = ca / objectif * 100
        niv = "critique" if taux < objectif_critique else "attention" if taux < 100 else None
        if niv:
            liste.append(
                _alerte(
                    "objectif",
                    niv,
                    t(lang, "al.objectif.titre"),
                    t(
                        lang,
                        "al.objectif.detail",
                        p=libelle,
                        taux=pct(taux),
                        ca=_tnd(lang, ca),
                        obj=_tnd(lang, objectif),
                    ),
                    round(taux, 1),
                    100.0,
                )
            )

    # 2. Baisse des ventes vs mois précédent
    if prec > 0:
        var = (ca - prec) / prec * 100
        niv = (
            "critique"
            if var <= -seuil_critique
            else "attention"
            if var <= -seuil_attention
            else None
        )
        if niv:
            liste.append(
                _alerte(
                    "baisse_mensuelle",
                    niv,
                    t(lang, "al.baisse.titre"),
                    t(lang, "al.baisse.detail", p=libelle, v=pct(var, True), ref=ref),
                    round(var, 1),
                    -(seuil_critique if niv == "critique" else seuil_attention),
                )
            )

    # 3. Trois baisses mensuelles consécutives
    serie = [s["ca"] for s in serie_mensuelle(db, categorie, id_magasin)]
    if len(serie) >= 4 and serie[-1] < serie[-2] < serie[-3] < serie[-4]:
        liste.append(
            _alerte(
                "baisses_consecutives",
                "attention",
                t(lang, "al.consec.titre"),
                t(lang, "al.consec.detail"),
                3,
                3,
            )
        )

    # 4. Magasins et catégories en forte baisse (uniquement hors filtre correspondant)
    def chute(portee):
        res = []
        for nom, c, mg in portee:
            cur, _ = analytics._ca_mois(db, a, m, c, mg)
            av, _ = analytics._ca_mois(db, pa, pm, c, mg)
            if av > 0 and (cur - av) / av * 100 <= -seuil_critique:
                res.append((nom, (cur - av) / av * 100))
        return sorted(res, key=lambda x: x[1])[:3]

    def ajouter_chutes(code, cle_titre, portee):
        for nom, v in chute(portee):
            liste.append(
                _alerte(
                    code,
                    "attention",
                    t(lang, cle_titre, nom=nom),
                    t(lang, "al.baisse.detail", p=libelle, v=pct(v, True), ref=ref),
                    round(v, 1),
                    -seuil_critique,
                )
            )

    if not id_magasin:
        mags = db.execute(select(Magasin.id_magasin, Magasin.nom_magasin)).all()
        ajouter_chutes(
            "magasin_en_baisse", "al.magasin.titre", [(n, categorie, i) for i, n in mags]
        )
    if not categorie:
        cats = db.scalars(select(Produit.categorie).distinct()).all()
        ajouter_chutes(
            "categorie_en_baisse", "al.categorie.titre", [(c, c, id_magasin) for c in cats if c]
        )

    # 5. Part de clients inactifs
    ref_date = analyses.date_reference_par_defaut(db)
    if ref_date:
        seg = analyses.segmenter_clients(
            db, ref_date, categorie=categorie, id_magasin=id_magasin, lang=lang
        )
        inactifs = next((s for s in seg["segments"] if s["segment"] == "inactif"), None)
        if seg["total_clients_actifs"] and inactifs and inactifs["part_pct"] > 50:
            liste.append(
                _alerte(
                    "clients_inactifs",
                    "attention",
                    t(lang, "al.inactifs.titre"),
                    t(
                        lang,
                        "al.inactifs.detail",
                        v=pct(inactifs["part_pct"]),
                        j=seg["jours_inactif"],
                    ),
                    inactifs["part_pct"],
                    50.0,
                )
            )

    # 6. Qualité des données
    rapport = qualite.controler(db, lang)
    c = rapport["comptes"]
    if c["erreur"] or c["avertissement"]:
        liste.append(
            _alerte(
                "qualite_donnees",
                "attention" if c["erreur"] else "info",
                t(lang, "al.qualite.titre"),
                t(
                    lang,
                    "al.qualite.detail",
                    e=c["erreur"],
                    w=c["avertissement"],
                    n=rapport["nb_controles"],
                    s=pct(rapport["score_pct"]),
                ),
                rapport["score_pct"],
            )
        )

    # 7. Information sur les données
    fin = analytics.derniere_vente(db)
    if fin and analytics._est_partiel(fin.year, fin.month, fin):
        liste.append(
            _alerte(
                "mois_partiel",
                "info",
                t(lang, "al.partiel.titre"),
                t(lang, "al.partiel.detail", fin=i18n.jour(lang, fin), p=libelle),
            )
        )

    liste.sort(key=lambda x: ORDRE[x["niveau"]])
    comptes = {n: sum(1 for x in liste if x["niveau"] == n) for n in ORDRE}
    statut = "critique" if comptes["critique"] else "attention" if comptes["attention"] else "ok"
    return {
        "periode": libelle,
        "annee": a,
        "mois": m,
        "statut": statut,
        "comptes": comptes,
        "alertes": liste,
    }
