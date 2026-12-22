"""Exports PDF et Excel du tableau de bord (mêmes filtres que l'API).

Les deux formats partagent la même collecte de données, de sorte que les chiffres
d'un export sont identiques à ceux affichés à l'écran.
"""

from datetime import date, datetime
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.units import cm
from reportlab.platypus import Table, TableStyle
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import i18n
from app.core.config import get_settings
from app.core.i18n import tr
from app.db.models import Magasin, Vente
from app.services import analyses, analytics, pilotage, qualite
from app.services.analytics import Filtres

EXPORT_MAX_VENTES = 50_000  # plafond de lignes de détail dans l'export Excel

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
PDF = "application/pdf"


# --- Collecte ---------------------------------------------------------------------
def collecter(
    db: Session,
    f: Filtres,
    annee: int | None,
    mois: int | None,
    objectif: float,
    lang: str = "fr",
) -> dict:
    i18n.utiliser(lang)
    lang = i18n.courante()
    cible = (
        (annee, mois) if annee and mois else analytics.dernier_mois(db, f.categorie, f.id_magasin)
    )
    perf = (
        analytics.performance_mensuelle(
            db, cible[0], cible[1], objectif, f.categorie, f.id_magasin, lang
        )
        if cible
        else None
    )
    magasin = db.get(Magasin, f.id_magasin) if f.id_magasin else None
    ref = analyses.date_reference_par_defaut(db)
    comparaisons = (
        {
            g: analyses.comparer_periodes(db, g, ref, f.categorie, f.id_magasin, lang)
            for g in analyses.GRANULARITES
        }
        if ref
        else {}
    )
    produits = analyses.performance_produits(db, f, "ca", 10)
    cfg = get_settings()
    debut = db.scalar(select(func.min(Vente.date_vente)))
    return {
        "lang": lang,
        "date_debut": f.date_debut,
        "date_fin": f.date_fin,
        "plage_donnees": (debut, analytics.derniere_vente(db)) if debut else None,
        "previsions": pilotage.previsions(db, 6, f.categorie, f.id_magasin, lang),
        "alertes": pilotage.alertes(
            db,
            objectif,
            f.categorie,
            f.id_magasin,
            cfg.alerte_baisse_attention_pct,
            cfg.alerte_baisse_critique_pct,
            cfg.alerte_objectif_critique_pct,
            lang,
        ),
        "qualite": qualite.controler(db, lang),
        "genere_le": datetime.now(),
        "filtres": _decrire_filtres(f, magasin.nom_magasin if magasin else None),
        "kpis": analytics.kpis(db, f),
        "perf": perf,
        "par_annee": analytics.ca_par_annee(db, f),
        "par_mois": analytics.ca_par_mois(db, f),
        "par_magasin": analytics.ca_par_magasin(db, f),
        "par_categorie": analytics.ca_par_categorie(db, f),
        "faibles": analytics.categories_faibles(db, f, 5, "categorie"),
        "faibles_sous": analytics.categories_faibles(db, f, 5, "sous_categorie"),
        "top_clients": analytics.top_clients(db, f, 10),
        "remises": analytics.impact_remises(db, f),
        "date_reference": ref,
        "comparaisons": comparaisons,
        "produits": produits,
        "produits_qte": analyses.performance_produits(db, f, "quantite", 10),
        "classement": analyses.classement_magasins(db, f),
        "segments": (
            analyses.segmenter_clients(
                db, ref, categorie=f.categorie, id_magasin=f.id_magasin, lang=lang
            )
            if ref
            else None
        ),
    }


def _jour(d: date) -> str:
    return i18n.jour(i18n.courante(), d)


def _decrire_filtres(f: Filtres, nom_magasin: str | None) -> list[tuple[str, str]]:
    if f.date_debut and f.date_fin:
        periode = tr("du {a} au {b}", a=_jour(f.date_debut), b=_jour(f.date_fin))
    elif f.date_debut:
        periode = tr("à partir du {a}", a=_jour(f.date_debut))
    elif f.date_fin:
        periode = tr("jusqu'au {a}", a=_jour(f.date_fin))
    else:
        periode = tr("toutes les dates")
    magasin = tr("tous")
    if f.id_magasin:
        magasin = f"{nom_magasin} ({f.id_magasin})" if nom_magasin else f.id_magasin
    return [
        (tr("Période"), periode),
        (tr("Catégorie"), f.categorie or tr("toutes")),
        (tr("Magasin"), magasin),
    ]


def _nombre(v: float, decimales: int = 0) -> str:
    return i18n.nombre(i18n.courante(), v, decimales)


def _signe(v: float, decimales: int = 0) -> str:
    return ("+" if v > 0 else "") + _nombre(v, decimales)


def _pct(v: float | None) -> str:
    return tr("n/d") if v is None else f"{_signe(v, 1)}{i18n.pct_suffixe()}"


# --- Excel ------------------------------------------------------------------------
_ENTETE = PatternFill("solid", start_color="0F2231")
_SAISIE = PatternFill("solid", start_color="FFF2CC")
_FINE = Side(style="thin", color="D0D7DE")


def _titre(ws, texte: str, sous_titre: str = "") -> int:
    ws["A1"] = texte
    ws["A1"].font = Font(size=16, bold=True, color="0F2231")
    if sous_titre:
        ws["A2"] = sous_titre
        ws["A2"].font = Font(italic=True, color="5B6B79")
    return 4


def _tableau(
    ws, ligne: int, entetes: list[str], lignes: list[list], formats: dict[int, str]
) -> int:
    """Écrit un tableau à partir de `ligne` (1-indexé) et renvoie la ligne suivante."""
    for j, h in enumerate(entetes, start=1):
        c = ws.cell(row=ligne, column=j, value=h)
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = _ENTETE
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    for i, r in enumerate(lignes, start=ligne + 1):
        for j, v in enumerate(r, start=1):
            c = ws.cell(row=i, column=j, value=v)
            c.border = Border(bottom=_FINE)
            if j in formats:
                c.number_format = formats[j]
    return ligne + len(lignes) + 2


def _largeurs(ws) -> None:
    for col in ws.columns:
        lettre = get_column_letter(col[0].column)
        longueur = max(
            (
                len(str(c.value))
                for c in col
                if c.value is not None and not str(c.value).startswith("=")
            ),
            default=8,
        )
        ws.column_dimensions[lettre].width = min(max(longueur + 3, 12), 42)


_NIVEAUX = {
    "critique": lambda: tr("Critique"),
    "attention": lambda: tr("Attention"),
    "info": lambda: tr("Information"),
}
_SEVERITES = {
    "erreur": lambda: tr("Erreur"),
    "avertissement": lambda: tr("Avertissement"),
    "ok": lambda: tr("Ok"),
}
_GRANULARITE = {
    "jour": lambda: tr("Jour"),
    "semaine": lambda: tr("Semaine"),
    "mois": lambda: tr("Mois"),
    "annee": lambda: tr("Année"),
}


def _date_heure(d: datetime) -> str:
    if i18n.courante() == "fr":
        return d.strftime("%d/%m/%Y %H:%M")
    return f"{i18n.jour('en', d.date())} {d:%H:%M}"


def construire_excel(db: Session, f: Filtres, data: dict) -> bytes:
    wb = Workbook()
    TND = "#,##0.00"
    nd = tr("n/d")
    ENT = "#,##0"
    i18n.utiliser(data.get("lang"))
    gen = _date_heure(data["genere_le"])

    # Résumé
    ws = wb.active
    ws.title = tr("Résumé")
    r = _titre(
        ws,
        tr("Ventes BI : export du tableau de bord"),
        tr("Généré le {gen} · montants en TND", gen=gen),
    )
    ws.cell(row=r, column=1, value=tr("Filtres appliqués")).font = Font(bold=True)
    for i, (k, v) in enumerate(data["filtres"], start=r + 1):
        ws.cell(row=i, column=1, value=k)
        ws.cell(row=i, column=2, value=v)
    k = data["kpis"]
    r = _tableau(
        ws,
        r + 5,
        [tr("Indicateur"), tr("Valeur")],
        [
            [tr("Chiffre d'affaires (TND)"), k["ca_total"]],
            [tr("Nombre de ventes"), k["nb_ventes"]],
            [tr("Panier moyen (TND)"), k["panier_moyen"]],
            [tr("Clients actifs"), k["clients_actifs"]],
            [tr("Remises accordées (TND)"), k["remises_accordees"]],
        ],
        {2: TND},
    )
    ws["B" + str(r - 5)].number_format = ENT  # nombre de ventes
    ws["B" + str(r - 3)].number_format = ENT  # clients actifs
    _largeurs(ws)

    # Performance mensuelle : le taux et les écarts sont des formules, pour que
    # l'objectif (cellule jaune) puisse être modifié directement dans Excel.
    p = data["perf"]
    if p:
        ws = wb.create_sheet(tr("Performance mensuelle"))
        note = tr("L'objectif (cellule jaune) peut être modifié : les formules se recalculent.")
        if p["partiel"]:
            note = (
                tr("Mois partiel : données jusqu'au {jour}. ", jour=_jour(p["donnees_jusqu_au"]))
                + note
            )
        _titre(ws, tr("Performance de {mois} {annee}", mois=p["nom_mois"], annee=p["annee"]), note)
        lignes = [
            (tr("Chiffre d'affaires (TND)"), p["ca"]),
            (tr("Objectif mensuel (TND)"), p["objectif"]),
            (tr("Taux de réalisation"), '=IF(B5=0,"' + nd + '",B4/B5)'),
            (tr("Écart objectif / résultat (TND)"), "=B4-B5"),
        ]
        for i, (lib, val) in enumerate(lignes, start=4):
            ws.cell(row=i, column=1, value=tr(lib)).font = Font(bold=True)
            ws.cell(row=i, column=2, value=val)
        ws["B4"].number_format = ws["B5"].number_format = ws["B7"].number_format = TND
        ws["B6"].number_format = "0.0%"
        ws["B5"].fill = _SAISIE
        mp, ap = p["mois_precedent"], p["annee_precedente"]
        _tableau(
            ws,
            9,
            [
                tr("Comparaison"),
                tr("Période"),
                tr("CA de référence (TND)"),
                tr("Écart (TND)"),
                tr("Évolution"),
            ],
            [
                [
                    tr("Mois précédent"),
                    mp["periode"],
                    mp["ca"],
                    "=$B$4-C10",
                    '=IF(C10=0,"' + nd + '",$B$4/C10-1)',
                ],
                [
                    tr("Année précédente"),
                    ap["periode"],
                    ap["ca"],
                    "=$B$4-C11",
                    '=IF(C11=0,"' + nd + '",$B$4/C11-1)',
                ],
            ],
            {3: TND, 4: "+#,##0.00;-#,##0.00;0.00", 5: "+0.0%;-0.0%;0.0%"},
        )
        _largeurs(ws)

    def feuille(nom, titre, entetes, lignes, formats):
        w = wb.create_sheet(tr(nom))
        r0 = _titre(w, titre, tr("Filtres : ") + " · ".join(f"{a} {b}" for a, b in data["filtres"]))
        _tableau(w, r0, entetes, lignes, formats)
        w.freeze_panes = w.cell(row=r0 + 1, column=1)
        _largeurs(w)

    feuille(
        "Par année",
        tr("Chiffre d'affaires par année"),
        [tr("Année"), tr("CA (TND)"), tr("Ventes")],
        [[x["annee"], x["ca"], x["nb_ventes"]] for x in data["par_annee"]],
        {2: TND, 3: ENT},
    )
    feuille(
        "Par mois",
        tr("Chiffre d'affaires par mois (toutes années)"),
        [tr("Mois"), tr("CA (TND)"), tr("Ventes")],
        [[x["nom_mois"], x["ca"], x["nb_ventes"]] for x in data["par_mois"]],
        {2: TND, 3: ENT},
    )
    feuille(
        "Par magasin",
        tr("Chiffre d'affaires par magasin"),
        [tr("Code"), tr("Magasin"), tr("CA (TND)"), tr("Ventes")],
        [[x["id_magasin"], x["nom_magasin"], x["ca"], x["nb_ventes"]] for x in data["par_magasin"]],
        {3: TND, 4: ENT},
    )
    feuille(
        "Par catégorie",
        tr("Chiffre d'affaires par catégorie"),
        [tr("Catégorie"), tr("Sous-catégorie"), tr("CA (TND)")],
        [[x["categorie"], x["sous_categorie"], x["ca"]] for x in data["par_categorie"]],
        {3: TND},
    )
    if data["comparaisons"]:
        lignes = []
        for g, d in data["comparaisons"].items():
            for nom, p in (
                (tr("En cours"), d["courante"]),
                (tr("Précédente"), d["precedente"]),
                (tr("Année précédente"), d["annee_precedente"]),
            ):
                if p:
                    lignes.append(
                        [
                            _GRANULARITE[g](),
                            nom,
                            p["libelle"],
                            p["ca"],
                            p["nb_ventes"],
                            p.get("ecart"),
                            p.get("variation_pct"),
                        ]
                    )
        feuille(
            "Comparaison périodes",
            tr("Comparaison des périodes au {jour}", jour=_jour(data["date_reference"])),
            [
                tr("Granularité"),
                tr("Période"),
                tr("Dates"),
                tr("CA (TND)"),
                tr("Ventes"),
                tr("Écart (TND)"),
                tr("Variation (%)"),
            ],
            lignes,
            {4: TND, 5: ENT, 6: "+#,##0.00;-#,##0.00;0.00", 7: "+0.0;-0.0;0.0"},
        )
    ent_p = [
        tr("Produit"),
        tr("Catégorie"),
        tr("Marque"),
        tr("Quantité"),
        tr("CA (TND)"),
        tr("Ventes"),
    ]
    ligne_p = lambda x: [  # noqa: E731
        x["nom_produit"],
        x["categorie"],
        x["marque"],
        x["quantite"],
        x["ca"],
        x["nb_ventes"],
    ]
    fmt_p = {4: ENT, 5: TND, 6: ENT}
    feuille(
        "Top produits",
        tr("Top 10 produits (par chiffre d'affaires)"),
        ent_p,
        [ligne_p(x) for x in data["produits"]["top"]],
        fmt_p,
    )
    feuille(
        "Top produits qté",
        tr("Top 10 produits (par quantité)"),
        ent_p,
        [ligne_p(x) for x in data["produits_qte"]["top"]],
        fmt_p,
    )
    feuille(
        "Produits les moins vendus",
        tr(
            tr("Produits les moins vendus ({sans} sans aucune vente sur {total})"),
            sans=data["produits"]["produits_sans_vente"],
            total=data["produits"]["total_produits"],
        ),
        ent_p,
        [ligne_p(x) for x in data["produits_qte"]["flop"]],
        fmt_p,
    )
    feuille(
        "Classement magasins",
        tr("Classement des magasins par chiffre d'affaires"),
        [
            tr("Rang"),
            tr("Magasin"),
            tr("Ville"),
            tr("CA (TND)"),
            tr("Ventes"),
            tr("Part du CA (%)"),
            tr("Panier moyen"),
            tr("Écart / moyenne (%)"),
        ],
        [
            [
                x["rang"],
                x["nom_magasin"],
                x["ville"],
                x["ca"],
                x["nb_ventes"],
                x["part_ca_pct"],
                x["panier_moyen"],
                x["ecart_moyenne_pct"],
            ]
            for x in data["classement"]
        ],
        {4: TND, 5: ENT, 6: "0.0", 7: TND, 8: "+0.0;-0.0;0.0"},
    )
    if data["segments"]:
        feuille(
            "Segments clients",
            tr("Segments de clients au {jour}", jour=_jour(data["segments"]["date_reference"])),
            [
                tr("Segment"),
                tr("Définition"),
                tr("Clients"),
                tr("Part (%)"),
                tr("CA (TND)"),
                tr("Part du CA (%)"),
            ],
            [
                [
                    x["libelle"],
                    x["definition"],
                    x["nb_clients"],
                    x["part_pct"],
                    x["ca"],
                    x["part_ca_pct"],
                ]
                for x in data["segments"]["segments"]
            ],
            {3: ENT, 4: "0.0", 5: TND, 6: "0.0"},
        )
    pv = data.get("previsions")
    if pv:
        feuille(
            "Prévisions",
            tr(
                tr("Prévisions du CA mensuel (modèle : {modele}, fiabilité {fiab})"),
                modele=pv["modele_libelle"],
                fiab=pv["fiabilite_libelle"],
            ),
            [tr("Mois"), tr("Prévision (TND)"), tr("Bas 80 % (TND)"), tr("Haut 80 % (TND)")],
            [[x["libelle"], x["ca"], x["bas"], x["haut"]] for x in pv["previsions"]],
            {2: TND, 3: TND, 4: TND},
        )
    al = data.get("alertes")
    if al:
        feuille(
            "Alertes",
            tr("Alertes sur {periode}", periode=al["periode"]),
            [tr("Niveau"), tr("Alerte"), tr("Détail")],
            [[_NIVEAUX[a["niveau"]](), a["titre"], a["detail"]] for a in al["alertes"]],
            {},
        )
    q = data.get("qualite")
    if q:
        feuille(
            "Qualité des données",
            tr(
                tr("Qualité : score {score} % ({ok}/{n})"),
                score=_nombre(q["score_pct"], 1),
                ok=q["nb_reussis"],
                n=q["nb_controles"],
            ),
            [
                tr("Famille"),
                tr("Contrôle"),
                tr("Niveau"),
                tr("Anomalies"),
                tr("Éléments contrôlés"),
                tr("Exemples"),
            ],
            [
                [
                    q["familles"][c["famille"]],
                    c["libelle"],
                    _SEVERITES[c["severite"]](),
                    c["nb_anomalies"],
                    c["nb_controles"],
                    ", ".join(c["exemples"]),
                ]
                for c in q["controles"]
            ],
            {4: ENT, 5: ENT},
        )
    feuille(
        "Moins performantes",
        tr("Catégories les moins performantes"),
        [tr("Catégorie"), tr("CA (TND)"), tr("Ventes"), tr("Part du CA (%)")],
        [[x["categorie"], x["ca"], x["nb_ventes"], x["part_ca_pct"]] for x in data["faibles"]],
        {2: TND, 3: ENT, 4: "0.0"},
    )
    feuille(
        "Sous-cat. faibles",
        tr("Sous-catégories les moins performantes"),
        [tr("Catégorie"), tr("Sous-catégorie"), tr("CA (TND)"), tr("Ventes"), tr("Part du CA (%)")],
        [
            [x["categorie"], x["sous_categorie"], x["ca"], x["nb_ventes"], x["part_ca_pct"]]
            for x in data["faibles_sous"]
        ],
        {3: TND, 4: ENT, 5: "0.0"},
    )
    feuille(
        "Top clients",
        tr("Top 10 clients"),
        [tr("Code"), tr("Client"), tr("CA (TND)"), tr("Ventes")],
        [[x["id_client"], x["nom_client"], x["ca"], x["nb_ventes"]] for x in data["top_clients"]],
        {3: TND, 4: ENT},
    )
    feuille(
        "Remises",
        tr("Impact des remises"),
        [tr("Remise"), tr("Ventes"), tr("CA (TND)"), tr("Montant moyen (TND)")],
        [[x["remise"], x["nb_ventes"], x["ca"], x["panier_moyen"]] for x in data["remises"]],
        {1: "0%", 2: ENT, 3: TND, 4: TND},
    )

    total, ventes = analytics.lister_ventes(db, f, EXPORT_MAX_VENTES, 0)
    w = wb.create_sheet(tr("Ventes"))
    note = (
        tr("{total} ventes", total=total)
        if total <= EXPORT_MAX_VENTES
        else tr("{max} ventes sur {total} (plafond d'export)", max=EXPORT_MAX_VENTES, total=total)
    )
    r0 = _titre(w, tr("Détail des ventes"), note)
    _tableau(
        w,
        r0,
        [
            tr("Vente"),
            tr("Date"),
            tr("Magasin"),
            tr("Client"),
            tr("Produit"),
            tr("Prix unitaire (TND)"),
            tr("Quantité"),
            tr("Remise"),
            tr("Montant (TND)"),
        ],
        [
            [
                v.id_vente,
                v.date_vente,
                v.id_magasin,
                v.client_id,
                v.produit_id,
                float(v.prix_unitaire_tnd),
                v.quantite,
                float(v.remise),
                float(v.montant_vente),
            ]
            for v in ventes
        ],
        {2: tr("dd/mm/yyyy"), 6: TND, 8: "0%", 9: TND},
    )
    w.freeze_panes = w.cell(row=r0 + 1, column=1)
    w.auto_filter.ref = f"A{r0}:I{r0 + len(ventes)}"
    _largeurs(w)

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


# --- PDF --------------------------------------------------------------------------
_BLEU = colors.HexColor("#338ced")
_NUIT = colors.HexColor("#0f2231")
_GRIS = colors.HexColor("#5b6b79")


def _tableau_pdf(
    entetes: list[str], lignes: list[list], largeurs: list[float], gauche: int = 1
) -> Table:
    """`gauche` : nombre de colonnes de texte alignées à gauche (les autres sont des nombres)."""
    # Les cellules peuvent être des Paragraph (texte long qui passe à la ligne).
    data = [entetes] + [[c if hasattr(c, "wrap") else str(c) for c in r] for r in lignes]
    t = Table(data, colWidths=largeurs, repeatRows=1)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), _NUIT),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("ALIGN", (gauche, 0), (-1, -1), "RIGHT"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f2f6fa")]),
                ("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.HexColor("#d0d7de")),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return t


def _graphique_annees(rows: list[dict]) -> Drawing:
    d = Drawing(16.5 * cm, 5.2 * cm)
    ch = VerticalBarChart()
    ch.x, ch.y, ch.width, ch.height = 55, 22, 16.5 * cm - 70, 5.2 * cm - 40
    ch.data = [[r["ca"] for r in rows]]
    ch.categoryAxis.categoryNames = [str(r["annee"]) for r in rows]
    ch.categoryAxis.labels.fontName = ch.valueAxis.labels.fontName = "Helvetica"
    ch.categoryAxis.labels.fontSize = 8
    ch.valueAxis.labels.fontSize = 8
    ch.valueAxis.valueMin = 0
    ch.valueAxis.labelTextFormat = lambda v: _nombre(v)
    ch.valueAxis.visibleGrid = True
    ch.valueAxis.gridStrokeColor = colors.HexColor("#d0d7de")
    ch.bars[0].fillColor = _BLEU
    ch.bars[0].strokeColor = None
    ch.barWidth = 18
    d.add(ch)
    return d
