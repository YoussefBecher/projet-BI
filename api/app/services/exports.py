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
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from app.db.models import Magasin
from app.services import analyses, analytics
from app.services.analytics import Filtres

EXPORT_MAX_VENTES = 50_000  # plafond de lignes de détail dans l'export Excel

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
PDF = "application/pdf"


# --- Collecte ---------------------------------------------------------------------
def collecter(
    db: Session, f: Filtres, annee: int | None, mois: int | None, objectif: float
) -> dict:
    cible = (
        (annee, mois) if annee and mois else analytics.dernier_mois(db, f.categorie, f.id_magasin)
    )
    perf = (
        analytics.performance_mensuelle(db, cible[0], cible[1], objectif, f.categorie, f.id_magasin)
        if cible
        else None
    )
    magasin = db.get(Magasin, f.id_magasin) if f.id_magasin else None
    ref = analyses.date_reference_par_defaut(db)
    comparaisons = (
        {
            g: analyses.comparer_periodes(db, g, ref, f.categorie, f.id_magasin)
            for g in analyses.GRANULARITES
        }
        if ref
        else {}
    )
    produits = analyses.performance_produits(db, f, "ca", 10)
    return {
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
            analyses.segmenter_clients(db, ref, categorie=f.categorie, id_magasin=f.id_magasin)
            if ref
            else None
        ),
    }


def _jour(d: date) -> str:
    return d.strftime("%d/%m/%Y")


def _decrire_filtres(f: Filtres, nom_magasin: str | None) -> list[tuple[str, str]]:
    if f.date_debut and f.date_fin:
        periode = f"du {_jour(f.date_debut)} au {_jour(f.date_fin)}"
    elif f.date_debut:
        periode = f"à partir du {_jour(f.date_debut)}"
    elif f.date_fin:
        periode = f"jusqu'au {_jour(f.date_fin)}"
    else:
        periode = "toutes les dates"
    magasin = "tous"
    if f.id_magasin:
        magasin = f"{nom_magasin} ({f.id_magasin})" if nom_magasin else f.id_magasin
    return [("Période", periode), ("Catégorie", f.categorie or "toutes"), ("Magasin", magasin)]


def _nombre(v: float, decimales: int = 0) -> str:
    return f"{v:,.{decimales}f}".replace(",", "\u00a0").replace(".", ",")


def _signe(v: float, decimales: int = 0) -> str:
    return ("+" if v > 0 else "") + _nombre(v, decimales).replace("-", "-")


def _pct(v: float | None) -> str:
    return "n/d" if v is None else f"{_signe(v, 1)} %"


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


def construire_excel(db: Session, f: Filtres, data: dict) -> bytes:
    wb = Workbook()
    TND = "#,##0.00"
    ENT = "#,##0"
    gen = data["genere_le"].strftime("%d/%m/%Y %H:%M")

    # Résumé
    ws = wb.active
    ws.title = "Résumé"
    r = _titre(ws, "Ventes BI : export du tableau de bord", f"Généré le {gen} · montants en TND")
    ws.cell(row=r, column=1, value="Filtres appliqués").font = Font(bold=True)
    for i, (k, v) in enumerate(data["filtres"], start=r + 1):
        ws.cell(row=i, column=1, value=k)
        ws.cell(row=i, column=2, value=v)
    k = data["kpis"]
    r = _tableau(
        ws,
        r + 5,
        ["Indicateur", "Valeur"],
        [
            ["Chiffre d'affaires (TND)", k["ca_total"]],
            ["Nombre de ventes", k["nb_ventes"]],
            ["Panier moyen (TND)", k["panier_moyen"]],
            ["Clients actifs", k["clients_actifs"]],
            ["Remises accordées (TND)", k["remises_accordees"]],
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
        ws = wb.create_sheet("Performance mensuelle")
        note = "L'objectif (cellule jaune) peut être modifié : les formules se recalculent."
        if p["partiel"]:
            note = f"Mois partiel : données jusqu'au {_jour(p['donnees_jusqu_au'])}. " + note
        _titre(ws, f"Performance de {p['nom_mois']} {p['annee']}", note)
        lignes = [
            ("Chiffre d'affaires (TND)", p["ca"]),
            ("Objectif mensuel (TND)", p["objectif"]),
            ("Taux de réalisation", '=IF(B5=0,"n/d",B4/B5)'),
            ("Écart objectif / résultat (TND)", "=B4-B5"),
        ]
        for i, (lib, val) in enumerate(lignes, start=4):
            ws.cell(row=i, column=1, value=lib).font = Font(bold=True)
            ws.cell(row=i, column=2, value=val)
        ws["B4"].number_format = ws["B5"].number_format = ws["B7"].number_format = TND
        ws["B6"].number_format = "0.0%"
        ws["B5"].fill = _SAISIE
        mp, ap = p["mois_precedent"], p["annee_precedente"]
        _tableau(
            ws,
            9,
            ["Comparaison", "Période", "CA de référence (TND)", "Écart (TND)", "Évolution"],
            [
                [
                    "Mois précédent",
                    mp["periode"],
                    mp["ca"],
                    "=$B$4-C10",
                    '=IF(C10=0,"n/d",$B$4/C10-1)',
                ],
                [
                    "Année précédente",
                    ap["periode"],
                    ap["ca"],
                    "=$B$4-C11",
                    '=IF(C11=0,"n/d",$B$4/C11-1)',
                ],
            ],
            {3: TND, 4: "+#,##0.00;-#,##0.00;0.00", 5: "+0.0%;-0.0%;0.0%"},
        )
        _largeurs(ws)

    def feuille(nom, titre, entetes, lignes, formats):
        w = wb.create_sheet(nom)
        r0 = _titre(w, titre, "Filtres : " + " · ".join(f"{a} {b}" for a, b in data["filtres"]))
        _tableau(w, r0, entetes, lignes, formats)
        w.freeze_panes = w.cell(row=r0 + 1, column=1)
        _largeurs(w)

    feuille(
        "Par année",
        "Chiffre d'affaires par année",
        ["Année", "CA (TND)", "Ventes"],
        [[x["annee"], x["ca"], x["nb_ventes"]] for x in data["par_annee"]],
        {2: TND, 3: ENT},
    )
    feuille(
        "Par mois",
        "Chiffre d'affaires par mois (toutes années)",
        ["Mois", "CA (TND)", "Ventes"],
        [[x["nom_mois"], x["ca"], x["nb_ventes"]] for x in data["par_mois"]],
        {2: TND, 3: ENT},
    )
    feuille(
        "Par magasin",
        "Chiffre d'affaires par magasin",
        ["Code", "Magasin", "CA (TND)", "Ventes"],
        [[x["id_magasin"], x["nom_magasin"], x["ca"], x["nb_ventes"]] for x in data["par_magasin"]],
        {3: TND, 4: ENT},
    )
    feuille(
        "Par catégorie",
        "Chiffre d'affaires par catégorie",
        ["Catégorie", "Sous-catégorie", "CA (TND)"],
        [[x["categorie"], x["sous_categorie"], x["ca"]] for x in data["par_categorie"]],
        {3: TND},
    )
    if data["comparaisons"]:
        lignes = []
        for g, d in data["comparaisons"].items():
            for nom, p in (
                ("En cours", d["courante"]),
                ("Précédente", d["precedente"]),
                ("Année précédente", d["annee_precedente"]),
            ):
                if p:
                    lignes.append(
                        [
                            g.capitalize(),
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
            f"Comparaison des périodes au {_jour(data['date_reference'])}",
            [
                "Granularité",
                "Période",
                "Dates",
                "CA (TND)",
                "Ventes",
                "Écart (TND)",
                "Variation (%)",
            ],
            lignes,
            {4: TND, 5: ENT, 6: "+#,##0.00;-#,##0.00;0.00", 7: "+0.0;-0.0;0.0"},
        )
    ent_p = ["Produit", "Catégorie", "Marque", "Quantité", "CA (TND)", "Ventes"]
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
        "Top 10 produits (par chiffre d'affaires)",
        ent_p,
        [ligne_p(x) for x in data["produits"]["top"]],
        fmt_p,
    )
    feuille(
        "Top produits qté",
        "Top 10 produits (par quantité)",
        ent_p,
        [ligne_p(x) for x in data["produits_qte"]["top"]],
        fmt_p,
    )
    feuille(
        "Produits les moins vendus",
        f"Produits les moins vendus ({data['produits']['produits_sans_vente']} sans aucune vente "
        f"sur {data['produits']['total_produits']})",
        ent_p,
        [ligne_p(x) for x in data["produits_qte"]["flop"]],
        fmt_p,
    )
    feuille(
        "Classement magasins",
        "Classement des magasins par chiffre d'affaires",
        [
            "Rang",
            "Magasin",
            "Ville",
            "CA (TND)",
            "Ventes",
            "Part du CA (%)",
            "Panier moyen",
            "Écart / moyenne (%)",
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
            f"Segments de clients au {_jour(data['segments']['date_reference'])}",
            ["Segment", "Définition", "Clients", "Part (%)", "CA (TND)", "Part du CA (%)"],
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
    feuille(
        "Moins performantes",
        "Catégories les moins performantes",
        ["Catégorie", "CA (TND)", "Ventes", "Part du CA (%)"],
        [[x["categorie"], x["ca"], x["nb_ventes"], x["part_ca_pct"]] for x in data["faibles"]],
        {2: TND, 3: ENT, 4: "0.0"},
    )
    feuille(
        "Sous-cat. faibles",
        "Sous-catégories les moins performantes",
        ["Catégorie", "Sous-catégorie", "CA (TND)", "Ventes", "Part du CA (%)"],
        [
            [x["categorie"], x["sous_categorie"], x["ca"], x["nb_ventes"], x["part_ca_pct"]]
            for x in data["faibles_sous"]
        ],
        {3: TND, 4: ENT, 5: "0.0"},
    )
    feuille(
        "Top clients",
        "Top 10 clients",
        ["Code", "Client", "CA (TND)", "Ventes"],
        [[x["id_client"], x["nom_client"], x["ca"], x["nb_ventes"]] for x in data["top_clients"]],
        {3: TND, 4: ENT},
    )
    feuille(
        "Remises",
        "Impact des remises",
        ["Remise", "Ventes", "CA (TND)", "Montant moyen (TND)"],
        [[x["remise"], x["nb_ventes"], x["ca"], x["panier_moyen"]] for x in data["remises"]],
        {1: "0%", 2: ENT, 3: TND, 4: TND},
    )

    total, ventes = analytics.lister_ventes(db, f, EXPORT_MAX_VENTES, 0)
    w = wb.create_sheet("Ventes")
    note = (
        f"{total} ventes"
        if total <= EXPORT_MAX_VENTES
        else f"{EXPORT_MAX_VENTES} ventes sur {total} (plafond d'export)"
    )
    r0 = _titre(w, "Détail des ventes", note)
    _tableau(
        w,
        r0,
        [
            "Vente",
            "Date",
            "Magasin",
            "Client",
            "Produit",
            "Prix unitaire (TND)",
            "Quantité",
            "Remise",
            "Montant (TND)",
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
        {2: "dd/mm/yyyy", 6: TND, 8: "0%", 9: TND},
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
    data = [entetes] + [[str(c) for c in r] for r in lignes]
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


def construire_pdf(data: dict) -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=2 * cm,
        rightMargin=2 * cm,
        topMargin=1.8 * cm,
        bottomMargin=1.8 * cm,
        title="Ventes BI : rapport",
        author="API Ventes BI",
    )
    base = getSampleStyleSheet()
    h1 = ParagraphStyle(
        "h1", parent=base["Title"], alignment=0, fontSize=20, textColor=_NUIT, spaceAfter=2
    )
    h2 = ParagraphStyle(
        "h2", parent=base["Heading2"], fontSize=13, textColor=_NUIT, spaceBefore=14, spaceAfter=6
    )
    meta = ParagraphStyle("meta", parent=base["Normal"], fontSize=9, textColor=_GRIS, leading=13)
    corps = ParagraphStyle("corps", parent=base["Normal"], fontSize=9.5, leading=14)
    L = 17 * cm

    el = [
        Paragraph("Ventes BI : rapport de performance", h1),
        Paragraph(
            f"Généré le {data['genere_le'].strftime('%d/%m/%Y à %H:%M')} · "
            "montants en dinars tunisiens (TND)",
            meta,
        ),
        Paragraph(" · ".join(f"<b>{a}</b> : {b}" for a, b in data["filtres"]), meta),
        Spacer(1, 10),
    ]

    k = data["kpis"]
    kp = Table(
        [
            ["Chiffre d'affaires", "Ventes", "Panier moyen", "Clients actifs", "Remises"],
            [
                _nombre(k["ca_total"]) + " TND",
                _nombre(k["nb_ventes"]),
                _nombre(k["panier_moyen"]) + " TND",
                _nombre(k["clients_actifs"]),
                _nombre(k["remises_accordees"]) + " TND",
            ],
        ],
        colWidths=[L / 5] * 5,
    )
    kp.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f2f6fa")),
                ("TEXTCOLOR", (0, 0), (-1, 0), _GRIS),
                ("FONTSIZE", (0, 0), (-1, 0), 8),
                ("FONTSIZE", (0, 1), (-1, 1), 11),
                ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
                ("TEXTCOLOR", (0, 1), (-1, 1), _NUIT),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LINEAFTER", (0, 0), (-2, -1), 2, colors.white),
            ]
        )
    )
    el.append(kp)

    p = data["perf"]
    if p:
        el.append(Paragraph(f"Performance de {p['nom_mois']} {p['annee']}", h2))
        taux = (
            "n/d"
            if p["taux_realisation_pct"] is None
            else f"{_nombre(p['taux_realisation_pct'], 1)} %"
        )
        verdict = "Objectif atteint" if p["ecart_objectif"] >= 0 else "Objectif non atteint"
        mp, ap = p["mois_precedent"], p["annee_precedente"]
        el.append(
            Paragraph(
                f"Chiffre d'affaires : <b>{_nombre(p['ca'])} TND</b> pour un objectif de "
                f"{_nombre(p['objectif'])} TND, soit un taux de réalisation de <b>{taux}</b> "
                f"({verdict.lower()}, écart de {_signe(p['ecart_objectif'])} TND).",
                corps,
            )
        )
        if p["partiel"]:
            el.append(
                Paragraph(
                    f"<i>Mois partiel : les données s'arrêtent le {_jour(p['donnees_jusqu_au'])}. "
                    "Les comparaisons avec des mois entiers sont à interpréter avec prudence.</i>",
                    meta,
                )
            )
        el.append(Spacer(1, 6))
        el.append(
            _tableau_pdf(
                ["Comparaison", "Période", "CA de référence", "Écart (TND)", "Évolution"],
                [
                    [
                        "Mois précédent",
                        mp["periode"],
                        _nombre(mp["ca"]),
                        _signe(mp["ecart"]),
                        _pct(mp["variation_pct"]),
                    ],
                    [
                        "Année précédente",
                        ap["periode"],
                        _nombre(ap["ca"]),
                        _signe(ap["ecart"]),
                        _pct(ap["variation_pct"]),
                    ],
                ],
                [3.4 * cm, 3.6 * cm, 3.6 * cm, 3.2 * cm, 3.2 * cm],
                gauche=2,
            )
        )

    def section(titre, entetes, lignes, largeurs, avant=None, gauche=1):
        if not lignes:
            return
        el.append(Paragraph(titre, h2))
        if avant is not None:
            el.append(avant)
        el.append(_tableau_pdf(entetes, lignes, [x * cm for x in largeurs], gauche))

    n = _nombre
    section(
        "Chiffre d'affaires par année",
        ["Année", "CA (TND)", "Ventes"],
        [[r["annee"], n(r["ca"]), n(r["nb_ventes"])] for r in data["par_annee"]],
        [5, 6, 6],
        avant=_graphique_annees(data["par_annee"]) if data["par_annee"] else None,
    )
    section(
        "Chiffre d'affaires par magasin",
        ["Magasin", "CA (TND)", "Ventes"],
        [[r["nom_magasin"], n(r["ca"]), n(r["nb_ventes"])] for r in data["par_magasin"]],
        [7, 5.5, 4.5],
    )

    cats: dict[str, float] = {}
    for r in data["par_categorie"]:
        cats[r["categorie"]] = cats.get(r["categorie"], 0) + r["ca"]
    total = sum(cats.values()) or 1
    section(
        "Chiffre d'affaires par catégorie",
        ["Catégorie", "CA (TND)", "Part"],
        [
            [c, n(v), f"{n(v / total * 100, 1)} %"]
            for c, v in sorted(cats.items(), key=lambda x: -x[1])
        ],
        [7, 5.5, 4.5],
    )
    section(
        "Catégories les moins performantes",
        ["Catégorie", "CA (TND)", "Ventes", "Part du CA"],
        [
            [r["categorie"], n(r["ca"]), n(r["nb_ventes"]), f"{n(r['part_ca_pct'], 1)} %"]
            for r in data["faibles"]
        ],
        [6, 4.5, 3, 3.5],
    )
    section(
        "Sous-catégories les moins performantes",
        ["Sous-catégorie", "Catégorie", "CA (TND)", "Part du CA"],
        [
            [r["sous_categorie"], r["categorie"], n(r["ca"]), f"{n(r['part_ca_pct'], 1)} %"]
            for r in data["faibles_sous"]
        ],
        [5, 4.5, 4.5, 3],
        gauche=2,
    )
    if data["comparaisons"]:
        lib = {"jour": "Jour", "semaine": "Semaine", "mois": "Mois", "annee": "Année"}
        lignes = []
        for g, d in data["comparaisons"].items():
            c = d["courante"]
            for nom, p in (("précédente", d["precedente"]), ("an passé", d["annee_precedente"])):
                if p:
                    lignes.append(
                        [lib[g], n(c["ca"]), f"{nom} : {n(p['ca'])}", _pct(p["variation_pct"])]
                    )
        section(
            f"Comparaison des périodes (cumul au {_jour(data['date_reference'])})",
            ["Période", "CA en cours", "Comparée à", "Évolution"],
            lignes,
            [3.5, 4, 6, 3.5],
        )
    lig = lambda x, q: [x["nom_produit"], n(x["quantite"]), n(x["ca"])]  # noqa: E731
    section(
        "Top 10 produits (par chiffre d'affaires)",
        ["Produit", "Quantité", "CA (TND)"],
        [lig(x, 0) for x in data["produits"]["top"]],
        [8, 4, 5],
    )
    section(
        f"Produits les moins vendus ({data['produits']['produits_sans_vente']} sans aucune vente)",
        ["Produit", "Quantité", "CA (TND)"],
        [lig(x, 0) for x in data["produits_qte"]["flop"][:5]],
        [8, 4, 5],
    )
    section(
        "Classement des magasins",
        ["Rang", "Magasin", "CA (TND)", "Part du CA"],
        [
            [x["rang"], x["nom_magasin"], n(x["ca"]), f"{n(x['part_ca_pct'], 1)} %"]
            for x in data["classement"]
        ],
        [2, 7, 4.5, 3.5],
        gauche=1,
    )
    if data["segments"]:
        section(
            "Segments de clients",
            ["Segment", "Clients", "Part", "Part du CA"],
            [
                [
                    x["libelle"],
                    n(x["nb_clients"]),
                    f"{n(x['part_pct'], 1)} %",
                    f"{n(x['part_ca_pct'], 1)} %",
                ]
                for x in data["segments"]["segments"]
            ],
            [6, 3.5, 3.5, 4],
        )
    section(
        "Top 10 clients",
        ["Client", "CA (TND)", "Ventes"],
        [[r["nom_client"], n(r["ca"]), n(r["nb_ventes"])] for r in data["top_clients"]],
        [7, 5.5, 4.5],
    )

    def pied(canvas, d):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(_GRIS)
        canvas.drawString(2 * cm, 1.1 * cm, "Ventes BI · entrepôt dw_ventes")
        canvas.drawRightString(A4[0] - 2 * cm, 1.1 * cm, f"Page {d.page}")
        canvas.restoreState()

    doc.build(el, onFirstPage=pied, onLaterPages=pied)
    return buf.getvalue()
