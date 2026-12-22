# ruff: noqa: E501  (module de mise en page : textes longs du rapport)
"""Rapport PDF professionnel : logo, période, graphiques, commentaires et analyses."""

from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.graphics.charts.piecharts import Pie
from reportlab.graphics.shapes import Drawing, Line, Polygon, PolyLine, Rect, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfgen import canvas as pdfcanvas
from reportlab.platypus import (
    BaseDocTemplate,
    CondPageBreak,
    Frame,
    KeepTogether,
    NextPageTemplate,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

from app.core import i18n
from app.core.i18n import tr
from app.services.exports import (
    _date_heure,
    _graphique_annees,
    _jour,
    _nombre,
    _pct,
    _signe,
    _tableau_pdf,
)

BLEU = colors.HexColor("#338ced")
ORANGE = colors.HexColor("#e76624")
NUIT = colors.HexColor("#0f2231")
GRIS = colors.HexColor("#5b6b79")
CLAIR = colors.HexColor("#f2f6fa")
TRAIT = colors.HexColor("#d0d7de")
PALETTE = [colors.HexColor(c) for c in ("#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b")]
LARGEUR = 17 * cm


def _t(texte: object) -> str:
    """Texte sûr pour reportlab : échappé, sans le signe moins typographique (absent d'Helvetica)."""
    return escape(str(texte)).replace("\u2212", "-").replace("\u2009", " ")


# --- Logo ------------------------------------------------------------------------------
def dessiner_logo(c, x: float, y: float, taille: float, logo_path: str | None = None) -> None:
    """Logo personnalisé (PNG/JPG) s'il existe, sinon pastille « V » aux couleurs du tableau de bord."""
    if logo_path and Path(logo_path).is_file():
        try:
            c.drawImage(
                logo_path, x, y, taille, taille, preserveAspectRatio=True, mask="auto", anchor="c"
            )
            return
        except Exception:  # image illisible : on retombe sur le logo par défaut
            pass
    c.saveState()
    c.setFillColor(BLEU)
    c.roundRect(x, y, taille, taille, taille * 0.22, stroke=0, fill=1)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", taille * 0.68)
    c.drawCentredString(x + taille / 2, y + taille * 0.2, "V")
    c.restoreState()


# --- Graphiques ------------------------------------------------------------------------
def _k(v: float) -> str:
    return f"{v / 1000:.0f} k" if abs(v) >= 1000 else f"{v:.0f}"


def _graphique_evolution(prev: dict) -> Drawing:
    """Historique (24 derniers mois) et prévision avec intervalle à 80 %."""
    larg, haut = LARGEUR, 6.2 * cm
    d = Drawing(larg, haut)
    h = prev["historique"][-24:]
    p = prev["previsions"]
    n = len(h) + len(p)
    g, b, dr, hh = 46, 24, 8, haut - 34
    plot_w = larg - g - dr
    ymax = max([x["ca"] for x in h] + [x["haut"] for x in p] + [1]) * 1.08

    def X(i):
        return g + plot_w * i / max(n - 1, 1)

    def Y(v):
        return b + hh * v / ymax

    for k in range(5):
        v = ymax * k / 4
        d.add(Line(g, Y(v), g + plot_w, Y(v), strokeColor=TRAIT, strokeWidth=0.4))
        d.add(
            String(
                g - 5,
                Y(v) - 3,
                _k(v),
                fontName="Helvetica",
                fontSize=7,
                textAnchor="end",
                fillColor=GRIS,
            )
        )
    libs = [f"{x['libelle'][:3]}. {str(x['annee'])[2:]}" for x in h + p]
    pas = max(n // 8, 1)
    for i in range(0, n, pas):
        d.add(
            String(
                X(i),
                b - 12,
                libs[i],
                fontName="Helvetica",
                fontSize=7,
                textAnchor="middle",
                fillColor=GRIS,
            )
        )
    i0 = len(h) - 1
    if p:
        haut_pts = [(X(i0), Y(h[-1]["ca"]))] + [
            (X(i0 + 1 + j), Y(q["haut"])) for j, q in enumerate(p)
        ]
        bas_pts = [(X(i0), Y(h[-1]["ca"]))] + [
            (X(i0 + 1 + j), Y(q["bas"])) for j, q in enumerate(p)
        ]
        pts = [c for xy in haut_pts + bas_pts[::-1] for c in xy]
        d.add(Polygon(pts, fillColor=colors.Color(0.906, 0.4, 0.141, alpha=0.15), strokeColor=None))
        centre = [(X(i0), Y(h[-1]["ca"]))] + [(X(i0 + 1 + j), Y(q["ca"])) for j, q in enumerate(p)]
        d.add(
            PolyLine(
                [c for xy in centre for c in xy],
                strokeColor=ORANGE,
                strokeWidth=1.6,
                strokeDashArray=[4, 3],
            )
        )
    d.add(
        PolyLine(
            [c for i, x in enumerate(h) for c in (X(i), Y(x["ca"]))],
            strokeColor=BLEU,
            strokeWidth=1.6,
        )
    )
    ly = haut - 10
    d.add(Line(g, ly, g + 16, ly, strokeColor=BLEU, strokeWidth=1.6))
    d.add(
        String(g + 21, ly - 3, tr("Historique"), fontName="Helvetica", fontSize=8, fillColor=NUIT)
    )
    d.add(Line(g + 80, ly, g + 96, ly, strokeColor=ORANGE, strokeWidth=1.6, strokeDashArray=[4, 3]))
    d.add(
        String(
            g + 101,
            ly - 3,
            tr("Prévision (intervalle à 80 %)"),
            fontName="Helvetica",
            fontSize=8,
            fillColor=NUIT,
        )
    )
    return d


def _barres_horizontales(lignes: list[tuple[str, float]], couleur=BLEU) -> Drawing:
    pas = 0.62 * cm
    haut = pas * len(lignes) + 4
    d = Drawing(LARGEUR, haut)
    vmax = max([v for _, v in lignes] + [1])
    zone = LARGEUR - 5.2 * cm - 2.4 * cm
    for i, (nom, v) in enumerate(lignes):
        y = haut - pas * (i + 1)
        d.add(
            String(
                4.6 * cm,
                y + 5,
                nom[:28],
                fontName="Helvetica",
                fontSize=8,
                textAnchor="end",
                fillColor=NUIT,
            )
        )
        d.add(
            Rect(
                5.2 * cm,
                y + 2,
                max(zone * v / vmax, 1),
                pas * 0.55,
                fillColor=couleur,
                strokeColor=None,
            )
        )
        d.add(
            String(
                5.2 * cm + zone * v / vmax + 4,
                y + 5,
                _nombre(v),
                fontName="Helvetica",
                fontSize=7.5,
                fillColor=GRIS,
            )
        )
    return d


def _camembert(lignes: list[tuple[str, float]]) -> Drawing:
    d = Drawing(LARGEUR, 4.6 * cm)
    pie = Pie()
    pie.x, pie.y, pie.width, pie.height = 1 * cm, 0.3 * cm, 4 * cm, 4 * cm
    pie.data = [max(v, 0) for _, v in lignes]
    pie.labels = None
    pie.slices.strokeColor = colors.white
    pie.slices.strokeWidth = 1
    for i in range(len(lignes)):
        pie.slices[i].fillColor = PALETTE[i % len(PALETTE)]
    d.add(pie)
    total = sum(v for _, v in lignes) or 1
    for i, (nom, v) in enumerate(lignes):
        y = 4.0 * cm - i * 0.7 * cm
        d.add(
            Rect(
                6 * cm,
                y,
                0.35 * cm,
                0.35 * cm,
                fillColor=PALETTE[i % len(PALETTE)],
                strokeColor=None,
            )
        )
        d.add(
            String(
                6.6 * cm,
                y + 1,
                f"{nom} : {_nombre(v)} TND ({_nombre(v / total * 100, 1)}{i18n.pct_suffixe()})",
                fontName="Helvetica",
                fontSize=8.5,
                fillColor=NUIT,
            )
        )
    return d


# --- Commentaires automatiques -----------------------------------------------------------
def commentaires(data: dict) -> list[str]:
    """Points clés rédigés à partir des chiffres : seulement ce que les données établissent."""
    i18n.utiliser(data.get("lang"))
    k = data["kpis"]
    pts = [
        tr(
            "Le chiffre d'affaires s'élève à <b>{ca} TND</b> pour {nb} ventes "
            "(panier moyen {pm} TND) auprès de {cl} clients actifs.",
            ca=_nombre(k["ca_total"]),
            nb=_nombre(k["nb_ventes"]),
            pm=_nombre(k["panier_moyen"]),
            cl=_nombre(k["clients_actifs"]),
        )
    ]
    if data["classement"] and len(data["classement"]) > 1:
        a, z = data["classement"][0], data["classement"][-1]
        pts.append(
            tr(
                "Le magasin <b>{a}</b> arrive en tête ({pa} % du CA) ; "
                "<b>{z}</b> ferme le classement ({pz} %).",
                a=_t(a["nom_magasin"]),
                pa=_nombre(a["part_ca_pct"], 1),
                z=_t(z["nom_magasin"]),
                pz=_nombre(z["part_ca_pct"], 1),
            )
        )
    cats: dict[str, float] = {}
    for r in data["par_categorie"]:
        cats[r["categorie"]] = cats.get(r["categorie"], 0) + r["ca"]
    if len(cats) > 1:
        tri = sorted(cats.items(), key=lambda x: -x[1])
        total = sum(cats.values()) or 1
        pts.append(
            tr(
                "La catégorie <b>{a}</b> pèse {pa} % du CA ; "
                "<b>{z}</b> est la moins performante ({pz} %).",
                a=_t(tri[0][0]),
                pa=_nombre(tri[0][1] / total * 100, 1),
                z=_t(tri[-1][0]),
                pz=_nombre(tri[-1][1] / total * 100, 1),
            )
        )
    p = data["perf"]
    if p:
        etat = tr("atteint") if p["ecart_objectif"] >= 0 else tr("non atteint")
        pts.append(
            tr(
                "En {mois} {annee}, l'objectif de {obj} TND est <b>{etat}</b> ({taux} %), "
                "{var} par rapport au mois précédent.",
                mois=p["nom_mois"].lower() if i18n.courante() == "fr" else p["nom_mois"],
                annee=p["annee"],
                obj=_nombre(p["objectif"]),
                etat=etat,
                taux=_nombre(p["taux_realisation_pct"] or 0, 1),
                var=_pct(p["mois_precedent"]["variation_pct"]),
            )
        )
    pv = data.get("previsions")
    if pv:
        tend = pv["tendance"]
        pts.append(
            tr(
                "La tendance du chiffre d'affaires est <b>{sens}</b> ({var} par an) ; "
                "fiabilité de la prévision : <b>{fiab}</b>.",
                sens=tend["sens_libelle"],
                var=_pct(tend["variation_annuelle_pct"]),
                fiab=pv["fiabilite_libelle"],
            )
        )
    seg = data.get("segments")
    if seg:
        inactif = next((s for s in seg["segments"] if s["segment"] == "inactif"), None)
        if inactif and inactif["part_pct"] > 50:
            pts.append(
                tr(
                    "{pct} % des clients n'ont pas acheté depuis {jours} jours : "
                    "un potentiel de réactivation à exploiter.",
                    pct=_nombre(inactif["part_pct"], 1),
                    jours=seg["jours_inactif"],
                )
            )
    al = data.get("alertes")
    if al:
        c = al["comptes"]
        pts.append(
            tr(
                tr("{crit} alerte(s) critique(s) et {att} point(s) d'attention sur {periode}."),
                crit=c["critique"],
                att=c["attention"],
                periode=_t(al["periode"]),
            )
        )
    q = data.get("qualite")
    if q:
        pts.append(
            tr(
                tr("Qualité des données : {ok} contrôle(s) sur {n} conformes (score {score} %)."),
                ok=q["nb_reussis"],
                n=q["nb_controles"],
                score=_nombre(q["score_pct"], 1),
            )
        )
    return pts


# --- Gabarit de page ---------------------------------------------------------------------
class _NumeroteCanvas(pdfcanvas.Canvas):
    """Canvas qui connaît le nombre total de pages (« Page 2 / 5 »)."""

    entete = ""
    logo_path: str | None = None

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._pages: list[dict] = []

    def showPage(self):
        self._pages.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._pages)
        for etat in self._pages:
            self.__dict__.update(etat)
            self._decor(total)
            super().showPage()
        super().save()

    def _decor(self, total: int):
        largeur, hauteur = A4
        n = self._pageNumber
        if n > 1:
            dessiner_logo(self, 2 * cm, hauteur - 1.35 * cm, 0.7 * cm, self.logo_path)
            self.setFont("Helvetica-Bold", 8.5)
            self.setFillColor(NUIT)
            self.drawString(2.9 * cm, hauteur - 1.05 * cm, tr("Ventes BI"))
            self.setFont("Helvetica", 8)
            self.setFillColor(GRIS)
            self.drawRightString(largeur - 2 * cm, hauteur - 1.05 * cm, self.entete)
            self.setStrokeColor(TRAIT)
            self.setLineWidth(0.5)
            self.line(2 * cm, hauteur - 1.5 * cm, largeur - 2 * cm, hauteur - 1.5 * cm)
        self.setStrokeColor(TRAIT)
        self.line(2 * cm, 1.4 * cm, largeur - 2 * cm, 1.4 * cm)
        self.setFont("Helvetica", 8)
        self.setFillColor(GRIS)
        self.drawString(2 * cm, 0.95 * cm, tr("Ventes BI · rapport confidentiel · montants en TND"))
        self.drawRightString(
            largeur - 2 * cm, 0.95 * cm, tr("Page {n} / {total}", n=n, total=total)
        )


def _periode(data: dict) -> str:
    deb, fin = data.get("date_debut"), data.get("date_fin")
    donnees = data.get("plage_donnees")
    if deb or fin:
        return tr(
            tr("du {a} au {b}"),
            a=_jour(deb) if deb else tr("début des données"),
            b=_jour(fin) if fin else tr("fin des données"),
        )
    if donnees:
        return tr(
            tr("du {deb} au {fin} (toutes les données)"),
            deb=_jour(donnees[0]),
            fin=_jour(donnees[1]),
        )
    return tr("toutes les dates")


def construire_rapport(
    data: dict, commentaire: str | None = None, logo_path: str | None = None
) -> bytes:
    i18n.utiliser(data.get("lang"))
    buf = BytesIO()
    periode = _periode(data)
    entete = tr("Période : {periode}", periode=periode)

    class Canvas(_NumeroteCanvas):
        pass

    Canvas.entete = entete[:90]
    Canvas.logo_path = logo_path

    doc = BaseDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=2 * cm,
        rightMargin=2 * cm,
        topMargin=2.1 * cm,
        bottomMargin=1.9 * cm,
        title=tr("Ventes BI : rapport de performance"),
        author=tr("Ventes BI"),
        subject=entete,
    )
    cadre = Frame(
        doc.leftMargin,
        doc.bottomMargin,
        doc.width,
        doc.height,
        id="n",
        leftPadding=0,
        rightPadding=0,
        topPadding=0,
        bottomPadding=0,
    )

    def couverture(c, d):
        largeur, hauteur = A4
        c.saveState()
        c.setFillColor(NUIT)
        c.rect(0, hauteur - 4.6 * cm, largeur, 4.6 * cm, stroke=0, fill=1)
        dessiner_logo(c, 2 * cm, hauteur - 3.4 * cm, 1.5 * cm, logo_path)
        c.setFillColor(colors.white)
        c.setFont("Helvetica-Bold", 20)
        c.drawString(4.0 * cm, hauteur - 2.55 * cm, tr("Rapport de performance des ventes"))
        c.setFont("Helvetica", 10)
        c.setFillColor(colors.HexColor("#b8c7d4"))
        c.drawString(4.0 * cm, hauteur - 3.2 * cm, tr("Ventes BI · entrepôt dw_ventes"))
        c.restoreState()

    doc.addPageTemplates(
        [
            PageTemplate(id="premiere", frames=[cadre], onPage=couverture),
            PageTemplate(id="suite", frames=[cadre]),
        ]
    )

    base = getSampleStyleSheet()
    h2 = ParagraphStyle(
        "h2", parent=base["Heading2"], fontSize=13, textColor=NUIT, spaceBefore=14, spaceAfter=6
    )
    meta = ParagraphStyle("meta", parent=base["Normal"], fontSize=9, textColor=GRIS, leading=13)
    corps = ParagraphStyle("corps", parent=base["Normal"], fontSize=9.5, leading=14)
    puce = ParagraphStyle("puce", parent=corps, leftIndent=12, bulletIndent=2, spaceAfter=3)
    periode_style = ParagraphStyle(
        "per", parent=base["Normal"], fontSize=12.5, leading=17, textColor=NUIT
    )

    el: list = [
        NextPageTemplate("suite"),
        Spacer(1, 3.0 * cm),
        Paragraph(tr("<b>Période analysée</b>"), meta),
        Paragraph(_t(periode), periode_style),
        Spacer(1, 3),
        Paragraph(
            " · ".join(f"<b>{_t(a)}</b> : {_t(b)}" for a, b in data["filtres"])
            + tr(" · généré le {date}", date=_date_heure(data["genere_le"])),
            meta,
        ),
        Spacer(1, 12),
    ]

    k = data["kpis"]
    kp = Table(
        [
            [
                tr("Chiffre d'affaires"),
                tr("Ventes"),
                tr("Panier moyen"),
                tr("Clients actifs"),
                tr("Remises"),
            ],
            [
                _nombre(k["ca_total"]) + " TND",
                _nombre(k["nb_ventes"]),
                _nombre(k["panier_moyen"]) + " TND",
                _nombre(k["clients_actifs"]),
                _nombre(k["remises_accordees"]) + " TND",
            ],
        ],
        colWidths=[LARGEUR / 5] * 5,
    )
    kp.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), CLAIR),
                ("TEXTCOLOR", (0, 0), (-1, 0), GRIS),
                ("FONTSIZE", (0, 0), (-1, 0), 8),
                ("FONTSIZE", (0, 1), (-1, 1), 11),
                ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
                ("TEXTCOLOR", (0, 1), (-1, 1), NUIT),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LINEAFTER", (0, 0), (-2, -1), 2, colors.white),
            ]
        )
    )
    el.append(kp)

    el.append(Paragraph(tr("Synthèse et points clés"), h2))
    for ligne in commentaires(data):
        el.append(Paragraph(ligne, puce, bulletText="•"))
    if commentaire and commentaire.strip():
        boite = Table(
            [
                [
                    Paragraph(
                        tr("<b>Commentaire</b><br/>")
                        + _t(commentaire.strip()).replace("\n", "<br/>"),
                        corps,
                    )
                ]
            ],
            colWidths=[LARGEUR],
        )
        boite.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#fff8e5")),
                    ("LINEBEFORE", (0, 0), (0, -1), 3, colors.HexColor("#d28e05")),
                    ("LEFTPADDING", (0, 0), (-1, -1), 10),
                    ("TOPPADDING", (0, 0), (-1, -1), 8),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ]
            )
        )
        el += [Spacer(1, 8), boite]

    n = _nombre
    sfx = i18n.pct_suffixe()

    def section(titre, entetes, lignes, largeurs, avant=None, gauche=1):
        if not lignes:
            return
        el.append(CondPageBreak(4 * cm))  # évite un titre orphelin en bas de page
        el.append(Paragraph(titre, h2))
        if avant is not None:
            el.append(avant)
        el.append(_tableau_pdf(entetes, lignes, [x * cm for x in largeurs], gauche))

    # Performance mensuelle
    p = data["perf"]
    if p:
        taux = (
            tr("n/d")
            if p["taux_realisation_pct"] is None
            else f"{n(p['taux_realisation_pct'], 1)}{i18n.pct_suffixe()}"
        )
        verdict = tr("objectif atteint") if p["ecart_objectif"] >= 0 else tr("objectif non atteint")
        mp, ap = p["mois_precedent"], p["annee_precedente"]
        el.append(
            Paragraph(tr("Performance de {mois} {annee}", mois=p["nom_mois"], annee=p["annee"]), h2)
        )
        el.append(
            Paragraph(
                tr(
                    "Chiffre d'affaires : <b>{ca} TND</b> pour un objectif de {obj} TND, soit "
                    "<b>{taux}</b> ({verdict}, écart de {ecart} TND). <i>L'objectif est une "
                    "hypothèse de travail : les données sources n'en contiennent pas.</i>",
                    ca=n(p["ca"]),
                    obj=n(p["objectif"]),
                    taux=taux,
                    verdict=verdict,
                    ecart=_signe(p["ecart_objectif"]),
                ),
                corps,
            )
        )
        if p["partiel"]:
            el.append(
                Paragraph(
                    tr(
                        tr("<i>Mois partiel : les données s'arrêtent le {jour}.</i>"),
                        jour=_jour(p["donnees_jusqu_au"]),
                    ),
                    meta,
                )
            )
        el.append(Spacer(1, 6))
        el.append(
            _tableau_pdf(
                [
                    tr("Comparaison"),
                    tr("Période"),
                    tr("CA de référence"),
                    tr("Écart (TND)"),
                    tr("Évolution"),
                ],
                [
                    [
                        tr("Mois précédent"),
                        mp["periode"],
                        n(mp["ca"]),
                        _signe(mp["ecart"]),
                        _pct(mp["variation_pct"]),
                    ],
                    [
                        tr("Année précédente"),
                        ap["periode"],
                        n(ap["ca"]),
                        _signe(ap["ecart"]),
                        _pct(ap["variation_pct"]),
                    ],
                ],
                [3.4 * cm, 3.6 * cm, 3.6 * cm, 3.2 * cm, 3.2 * cm],
                gauche=2,
            )
        )

    # Évolution et prévisions
    pv = data.get("previsions")
    if pv:
        el.append(
            KeepTogether(
                [
                    Paragraph(tr("Évolution et prévisions du chiffre d'affaires"), h2),
                    _graphique_evolution(pv),
                    Paragraph(
                        tr(
                            "Modèle : {modele} sur {mois} mois. Tendance <b>{sens}</b> "
                            "({var} par an). Fiabilité <b>{fiab}</b>",
                            modele=_t(pv["modele_libelle"]),
                            mois=pv["mois_historique"],
                            sens=pv["tendance"]["sens_libelle"],
                            var=_pct(pv["tendance"]["variation_annuelle_pct"]),
                            fiab=pv["fiabilite_libelle"],
                        )
                        + (
                            tr(
                                tr(" (erreur moyenne de {err} % en rétro-test)"),
                                err=n(pv["erreur_moyenne_pct"], 1),
                            )
                            if pv["erreur_moyenne_pct"] is not None
                            else ""
                        )
                        + f". {_t(pv['avertissement'])}",
                        meta,
                    ),
                ]
            )
        )
        section(
            tr("Prévisions mensuelles"),
            [tr("Mois"), tr("Prévision (TND)"), tr("Bas (TND)"), tr("Haut (TND)")],
            [[x["libelle"], n(x["ca"]), n(x["bas"]), n(x["haut"])] for x in pv["previsions"]],
            [6, 3.7, 3.7, 3.6],
        )

    if data["par_annee"]:
        el.append(
            KeepTogether(
                [
                    Paragraph(tr("Chiffre d'affaires par année"), h2),
                    _graphique_annees(data["par_annee"]),
                ]
            )
        )
    if data["classement"]:
        el.append(
            KeepTogether(
                [
                    Paragraph(tr("Classement des magasins"), h2),
                    _barres_horizontales([(x["nom_magasin"], x["ca"]) for x in data["classement"]]),
                ]
            )
        )
    cats: dict[str, float] = {}
    for r in data["par_categorie"]:
        cats[r["categorie"]] = cats.get(r["categorie"], 0) + r["ca"]
    if cats:
        el.append(
            KeepTogether(
                [
                    Paragraph(tr("Répartition par catégorie"), h2),
                    _camembert(sorted(cats.items(), key=lambda x: -x[1])),
                ]
            )
        )

    # Comparaisons de périodes
    if data["comparaisons"]:
        lib = {
            "jour": tr("Jour"),
            "semaine": tr("Semaine"),
            "mois": tr("Mois"),
            "annee": tr("Année"),
        }
        lignes = []
        for g, d in data["comparaisons"].items():
            c = d["courante"]
            for nom, q in (
                (tr("période précédente"), d["precedente"]),
                (tr("an passé"), d["annee_precedente"]),
            ):
                if q:
                    lignes.append(
                        [
                            lib[g],
                            n(c["ca"]),
                            tr("{nom} : {valeur}", nom=nom, valeur=n(q["ca"])),
                            _pct(q["variation_pct"]),
                        ]
                    )
        section(
            tr("Comparaison des périodes (cumul au {jour})", jour=_jour(data["date_reference"])),
            [tr("Période"), tr("CA en cours"), tr("Comparée à"), tr("Évolution")],
            lignes,
            [3.5, 4, 6, 3.5],
        )

    lig = lambda x: [_t(x["nom_produit"]), n(x["quantite"]), n(x["ca"])]  # noqa: E731
    section(
        tr("Top 10 produits (par chiffre d'affaires)"),
        [tr("Produit"), tr("Quantité"), tr("CA (TND)")],
        [lig(x) for x in data["produits"]["top"]],
        [8, 4, 5],
    )
    section(
        tr(
            tr("Produits les moins vendus ({n} sans aucune vente)"),
            n=data["produits"]["produits_sans_vente"],
        ),
        [tr("Produit"), tr("Quantité"), tr("CA (TND)")],
        [lig(x) for x in data["produits_qte"]["flop"][:5]],
        [8, 4, 5],
    )
    if data["segments"]:
        section(
            "Segments de clients",
            [tr("Segment"), tr("Clients"), tr("Part"), tr("Part du CA")],
            [
                [
                    x["libelle"],
                    n(x["nb_clients"]),
                    f"{n(x['part_pct'], 1)}{sfx}",
                    f"{n(x['part_ca_pct'], 1)}{sfx}",
                ]
                for x in data["segments"]["segments"]
            ],
            [6, 3.5, 3.5, 4],
        )
    section(
        tr("Catégories les moins performantes"),
        [tr("Catégorie"), tr("CA (TND)"), tr("Ventes"), tr("Part du CA")],
        [
            [r["categorie"], n(r["ca"]), n(r["nb_ventes"]), f"{n(r['part_ca_pct'], 1)}{sfx}"]
            for r in data["faibles"]
        ],
        [6, 4.5, 3, 3.5],
    )
    section(
        tr("Top 10 clients"),
        [tr("Client"), tr("CA (TND)"), tr("Ventes")],
        [[_t(r["nom_client"]), n(r["ca"]), n(r["nb_ventes"])] for r in data["top_clients"]],
        [7, 5.5, 4.5],
    )

    # Alertes et qualité
    al = data.get("alertes")
    if al and al["alertes"]:
        niv = {"critique": tr("Critique"), "attention": tr("Attention"), "info": tr("Information")}
        section(
            tr("Alertes ({periode})", periode=_t(al["periode"])),
            [tr("Niveau"), tr("Alerte"), tr("Détail")],
            [
                [
                    niv[a["niveau"]],
                    Paragraph(_t(a["titre"]), meta),
                    Paragraph(_t(a["detail"]), meta),
                ]
                for a in al["alertes"]
            ],
            [2.4, 5.6, 9],
            gauche=3,
        )
    q = data.get("qualite")
    if q:
        pb = [c for c in q["controles"] if c["severite"] != "ok"]
        el.append(Paragraph(tr("Qualité des données"), h2))
        el.append(
            Paragraph(
                tr(
                    "{ok} contrôle(s) conforme(s) sur {n} (<b>score {score} %</b>) ; "
                    "{e} erreur(s), {a} avertissement(s).",
                    ok=q["nb_reussis"],
                    n=q["nb_controles"],
                    score=n(q["score_pct"], 1),
                    e=q["comptes"]["erreur"],
                    a=q["comptes"]["avertissement"],
                ),
                corps,
            )
        )
        if pb:
            el.append(Spacer(1, 4))
            sev = {"erreur": tr("Erreur"), "avertissement": tr("Avertissement")}
            el.append(
                _tableau_pdf(
                    [tr("Niveau"), tr("Contrôle"), tr("Anomalies"), tr("Exemples")],
                    [
                        [
                            sev[c["severite"]],
                            Paragraph(_t(c["libelle"]), meta),
                            f"{n(c['nb_anomalies'])} / {n(c['nb_controles'])}",
                            ", ".join(c["exemples"]),
                        ]
                        for c in pb
                    ],
                    [2.6 * cm, 8 * cm, 2.6 * cm, 3.8 * cm],
                    gauche=2,
                )
            )

    el.append(Spacer(1, 14))
    el.append(
        Paragraph(
            tr(
                "Source : entrepôt dw_ventes (schéma en étoile). Les prévisions et les alertes sont "
                "des aides à la décision calculées automatiquement ; elles ne remplacent pas "
                "l'analyse humaine."
            ),
            meta,
        )
    )

    doc.build(el, canvasmaker=Canvas)
    return buf.getvalue()
