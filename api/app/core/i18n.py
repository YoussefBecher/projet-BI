# ruff: noqa: E501  (catalogue de textes : lignes longues voulues)
"""Internationalisation français / anglais des textes produits par l'API.

Les endpoints qui renvoient du texte (alertes, prévisions, qualité des données, libellés de
périodes, exports) acceptent `lang=fr|en` (français par défaut). Les valeurs techniques
(codes, niveaux, identifiants) ne changent jamais : seul le texte affiché est traduit.
"""

from contextvars import ContextVar
from datetime import date

LANGS = ("fr", "en")
DEFAUT = "fr"

MOIS = {
    "fr": [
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
    ],
    "en": [
        "January",
        "February",
        "March",
        "April",
        "May",
        "June",
        "July",
        "August",
        "September",
        "October",
        "November",
        "December",
    ],
}
MOIS_COURTS = {
    "fr": [
        "janv.",
        "févr.",
        "mars",
        "avr.",
        "mai",
        "juin",
        "juil.",
        "août",
        "sept.",
        "oct.",
        "nov.",
        "déc.",
    ],
    "en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
}


def langue(lang: str | None) -> str:
    return lang if lang in LANGS else DEFAUT


def mois(lang: str, m: int) -> str:
    return MOIS[langue(lang)][m - 1]


def nombre(lang: str, v: float, decimales: int = 0, signe: bool = False) -> str:
    """Nombre formaté : « 1 234,5 » en français, « 1,234.5 » en anglais."""
    texte = f"{v:{'+' if signe else ''},.{decimales}f}"
    if langue(lang) == "fr":
        texte = texte.replace(",", "\u00a0").replace(".", ",")
    return texte.replace("-", "\u2212") if signe else texte


def jour(lang: str, d: date) -> str:
    """Date : 09/11/2025 en français, 09 Nov 2025 en anglais (sans ambiguïté jour/mois)."""
    if langue(lang) == "fr":
        return f"{d:%d/%m/%Y}"
    return f"{d.day:02d} {MOIS_COURTS['en'][d.month - 1]} {d.year}"


def t(lang: str, cle: str, **kw) -> str:
    """Texte traduit ; une clé inconnue lève une erreur (détectée par les tests)."""
    return CATALOGUE[cle][langue(lang)].format(**kw)


# Chaque entrée : clé -> {fr, en}. Les {champs} sont remplacés par format().
CATALOGUE: dict[str, dict[str, str]] = {
    # --- Erreurs --------------------------------------------------------------------------
    "err.aucune_vente": {
        "fr": "Aucune vente pour cette sélection",
        "en": "No sales for this selection",
    },
    "err.aucune_vente_entrepot": {
        "fr": "Aucune vente dans l'entrepôt",
        "en": "No sales in the warehouse",
    },
    # --- Périodes -----------------------------------------------------------------------
    "periode.du_au": {"fr": "du {a} au {b}", "en": "{a} to {b}"},
    # --- Segments de clients ------------------------------------------------------------
    "seg.nouveau": {"fr": "Nouveaux", "en": "New"},
    "seg.fidele": {"fr": "Fidèles", "en": "Loyal"},
    "seg.occasionnel": {"fr": "Occasionnels", "en": "Occasional"},
    "seg.inactif": {"fr": "Inactifs", "en": "Inactive"},
    "seg.def.nouveau": {
        "fr": "Premier achat il y a {jn} jours ou moins",
        "en": "First purchase {jn} days ago or less",
    },
    "seg.def.inactif": {
        "fr": "Dernier achat il y a plus de {ji} jours",
        "en": "Last purchase more than {ji} days ago",
    },
    "seg.def.fidele": {
        "fr": "Au moins {k} achats, client encore actif",
        "en": "At least {k} purchases, still active",
    },
    "seg.def.occasionnel": {
        "fr": "Client actif avec moins de {k} achats",
        "en": "Active customer with fewer than {k} purchases",
    },
    # --- Prévisions ---------------------------------------------------------------------
    "prev.modele.tendance": {"fr": "tendance", "en": "trend"},
    "prev.modele.saison": {"fr": "tendance + saisonnalité", "en": "trend + seasonality"},
    "prev.avertissement": {
        "fr": "Estimation statistique fondée sur l'historique : elle ne tient compte ni des "
        "promotions ni d'événements futurs.",
        "en": "Statistical estimate based on past data: it does not account for promotions "
        "or future events.",
    },
    "prev.fiab.bonne": {"fr": "bonne", "en": "good"},
    "prev.fiab.moyenne": {"fr": "moyenne", "en": "fair"},
    "prev.fiab.faible": {"fr": "faible", "en": "low"},
    "prev.fiab.indeterminee": {"fr": "indéterminée", "en": "undetermined"},
    "prev.sens.hausse": {"fr": "hausse", "en": "upward"},
    "prev.sens.baisse": {"fr": "baisse", "en": "downward"},
    "prev.sens.stable": {"fr": "stable", "en": "stable"},
    "prev.insuffisant": {
        "fr": "Historique insuffisant : au moins {n} mois complets sont nécessaires pour cette "
        "sélection",
        "en": "Not enough history: at least {n} complete months are needed for this selection",
    },
    # --- Alertes ------------------------------------------------------------------------
    "al.objectif.titre": {"fr": "Objectif mensuel non atteint", "en": "Monthly target not met"},
    "al.objectif.detail": {
        "fr": "{p} : {taux} % de l'objectif ({ca} sur {obj}).",
        "en": "{p}: {taux}% of the target ({ca} out of {obj}).",
    },
    "al.baisse.titre": {"fr": "Ventes en baisse", "en": "Sales are down"},
    "al.baisse.detail": {
        "fr": "{p} : {v} % par rapport à {ref}.",
        "en": "{p}: {v}% compared with {ref}.",
    },
    "al.consec.titre": {
        "fr": "Trois baisses mensuelles consécutives",
        "en": "Three consecutive monthly declines",
    },
    "al.consec.detail": {
        "fr": "Le chiffre d'affaires recule depuis trois mois de suite.",
        "en": "Revenue has fallen for three months in a row.",
    },
    "al.magasin.titre": {
        "fr": "Magasin en forte baisse : {nom}",
        "en": "Store with a sharp drop: {nom}",
    },
    "al.categorie.titre": {
        "fr": "Catégorie en forte baisse : {nom}",
        "en": "Category with a sharp drop: {nom}",
    },
    "al.inactifs.titre": {
        "fr": "Beaucoup de clients inactifs",
        "en": "Many inactive customers",
    },
    "al.inactifs.detail": {
        "fr": "{v} % des clients n'ont pas acheté depuis {j} jours.",
        "en": "{v}% of customers have not purchased in {j} days.",
    },
    "al.qualite.titre": {"fr": "Anomalies dans les données", "en": "Data anomalies"},
    "al.qualite.detail": {
        "fr": "{e} erreur(s) et {w} avertissement(s) sur {n} contrôles (score {s} %). "
        "Voir « Qualité des données ».",
        "en": '{e} error(s) and {w} warning(s) out of {n} checks (score {s}%). See "Data quality".',
    },
    "al.partiel.titre": {"fr": "Mois en cours incomplet", "en": "Current month incomplete"},
    "al.partiel.detail": {
        "fr": "Les données s'arrêtent le {fin} : les alertes portent sur {p}, dernier mois "
        "complet.",
        "en": "Data ends on {fin}: alerts cover {p}, the last complete month.",
    },
    # --- Qualité des données ------------------------------------------------------------
    "q.fam.doublons": {"fr": "Doublons", "en": "Duplicates"},
    "q.fam.manquants": {"fr": "Valeurs manquantes", "en": "Missing values"},
    "q.fam.erreurs": {"fr": "Erreurs de valeurs", "en": "Value errors"},
    "q.fam.coherence": {"fr": "Cohérence entre tables", "en": "Cross-table consistency"},
    "q.doublon_email": {
        "fr": "Clients avec une adresse e-mail en double",
        "en": "Customers with a duplicate e-mail address",
    },
    "q.doublon_produit": {
        "fr": "Produits en double (même nom et même marque)",
        "en": "Duplicate products (same name and brand)",
    },
    "q.doublon_vente": {
        "fr": "Lignes de vente identiques en double",
        "en": "Identical duplicate sales lines",
    },
    "q.manquants_clients": {
        "fr": "Valeurs manquantes (clients)",
        "en": "Missing values (customers)",
    },
    "q.manquants_produits": {
        "fr": "Valeurs manquantes (produits)",
        "en": "Missing values (products)",
    },
    "q.manquants_magasins": {
        "fr": "Valeurs manquantes (magasins)",
        "en": "Missing values (stores)",
    },
    "q.email_invalide": {"fr": "Adresses e-mail invalides", "en": "Invalid e-mail addresses"},
    "q.age_incoherent": {
        "fr": "Âges impossibles (négatifs ou supérieurs à 110 ans)",
        "en": "Impossible ages (negative or above 110)",
    },
    "q.quantite_invalide": {
        "fr": "Quantités nulles ou négatives",
        "en": "Zero or negative quantities",
    },
    "q.prix_invalide": {
        "fr": "Prix unitaires nuls ou négatifs",
        "en": "Zero or negative unit prices",
    },
    "q.remise_invalide": {
        "fr": "Remises hors de l'intervalle 0 à 100 %",
        "en": "Discounts outside the 0 to 100% range",
    },
    "q.montant_incoherent": {
        "fr": "Montants différents de prix × quantité × (1 − remise)",
        "en": "Amounts different from price × quantity × (1 − discount)",
    },
    "q.vente_avant_inscription": {
        "fr": "Ventes datées avant l'inscription du client",
        "en": "Sales dated before the customer's registration",
    },
    "q.vente_avant_lancement": {
        "fr": "Ventes datées avant le lancement du produit",
        "en": "Sales dated before the product launch",
    },
    "q.vente_avant_ouverture": {
        "fr": "Ventes datées avant l'ouverture du magasin",
        "en": "Sales dated before the store opened",
    },
    "q.vente_sans_client": {
        "fr": "Ventes dont le client n'existe pas",
        "en": "Sales whose customer does not exist",
    },
    "q.vente_sans_produit": {
        "fr": "Ventes dont le produit n'existe pas",
        "en": "Sales whose product does not exist",
    },
    "q.vente_sans_magasin": {
        "fr": "Ventes dont le magasin n'existe pas",
        "en": "Sales whose store does not exist",
    },
    "q.vente_hors_calendrier": {
        "fr": "Ventes dont la date est absente de la table Temps",
        "en": "Sales whose date is missing from the Time table",
    },
    # Colonnes de la famille « valeurs manquantes »
    "q.col.Email": {"fr": "Email", "en": "E-mail"},
    "q.col.Genre": {"fr": "Genre", "en": "Gender"},
    "q.col.Ville": {"fr": "Ville", "en": "City"},
    "q.col.Pays": {"fr": "Pays", "en": "Country"},
    "q.col.Date de naissance": {"fr": "Date de naissance", "en": "Date of birth"},
    "q.col.Date d'inscription": {"fr": "Date d'inscription", "en": "Registration date"},
    "q.col.Catégorie": {"fr": "Catégorie", "en": "Category"},
    "q.col.Sous-catégorie": {"fr": "Sous-catégorie", "en": "Sub-category"},
    "q.col.Marque": {"fr": "Marque", "en": "Brand"},
    "q.col.Prix": {"fr": "Prix", "en": "Price"},
    "q.col.Date de lancement": {"fr": "Date de lancement", "en": "Launch date"},
    "q.col.Responsable": {"fr": "Responsable", "en": "Manager"},
    "q.col.Date d'ouverture": {"fr": "Date d'ouverture", "en": "Opening date"},
}


# --- Textes des exports (Excel / PDF) ---------------------------------------------------------
# La langue courante est portée par une variable de contexte : les helpers de mise en forme
# (nombres, dates, libellés) la lisent sans qu'il faille la faire circuler partout.
_COURANTE: ContextVar[str] = ContextVar("langue_courante", default=DEFAUT)


def utiliser(lang: str | None) -> None:
    """Fixe la langue des exports pour la requête en cours."""
    _COURANTE.set(langue(lang))


def courante() -> str:
    return _COURANTE.get()


def tr(texte: str, **kw) -> str:
    """Traduit un texte français (clé) vers la langue courante, puis applique format()."""
    if courante() == "en":
        texte = EN.get(texte, texte)
    return texte.format(**kw) if kw else texte


def pct_suffixe() -> str:
    return " %" if courante() == "fr" else "%"


EN: dict[str, str] = {
    # Feuilles Excel
    "Résumé": "Summary",
    "Performance mensuelle": "Monthly performance",
    "Par année": "By year",
    "Par mois": "By month",
    "Par magasin": "By store",
    "Par catégorie": "By category",
    "Comparaison périodes": "Period comparison",
    "Top produits": "Top products",
    "Top produits qté": "Top products qty",
    "Produits les moins vendus": "Worst-selling products",
    "Classement magasins": "Store ranking",
    "Segments clients": "Customer segments",
    "Prévisions": "Forecasts",
    "Alertes": "Alerts",
    "Qualité des données": "Data quality",
    "Moins performantes": "Weakest categories",
    "Sous-cat. faibles": "Weak subcategories",
    "Top clients": "Top customers",
    "Remises": "Discounts",
    "Ventes": "Sales",
    # Titres et sous-titres
    "Ventes BI : export du tableau de bord": "Sales BI: dashboard export",
    "Généré le {gen} · montants en TND": "Generated on {gen} · amounts in TND",
    "Filtres appliqués": "Applied filters",
    "Filtres : ": "Filters: ",
    "Indicateur": "Indicator",
    "Valeur": "Value",
    "Chiffre d'affaires (TND)": "Revenue (TND)",
    "Nombre de ventes": "Number of sales",
    "Panier moyen (TND)": "Average basket (TND)",
    "Clients actifs": "Active customers",
    "Remises accordées (TND)": "Discounts granted (TND)",
    "L'objectif (cellule jaune) peut être modifié : les formules se recalculent.": "The target (yellow cell) can be edited: formulas recalculate.",
    "Mois partiel : données jusqu'au {jour}. ": "Partial month: data up to {jour}. ",
    "Performance de {mois} {annee}": "Performance for {mois} {annee}",
    "Objectif mensuel (TND)": "Monthly target (TND)",
    "Taux de réalisation": "Achievement rate",
    "Écart objectif / résultat (TND)": "Gap result vs target (TND)",
    "Comparaison": "Comparison",
    "Période": "Period",
    "CA de référence (TND)": "Reference revenue (TND)",
    "Écart (TND)": "Gap (TND)",
    "Évolution": "Change",
    "Mois précédent": "Previous month",
    "Année précédente": "Previous year",
    "Chiffre d'affaires par année": "Revenue by year",
    "Année": "Year",
    "CA (TND)": "Revenue (TND)",
    "Chiffre d'affaires par mois (toutes années)": "Revenue by month (all years)",
    "Mois": "Month",
    "Chiffre d'affaires par magasin": "Revenue by store",
    "Code": "Code",
    "Magasin": "Store",
    "Chiffre d'affaires par catégorie": "Revenue by category",
    "Catégorie": "Category",
    "Sous-catégorie": "Subcategory",
    "Comparaison des périodes au {jour}": "Period comparison as of {jour}",
    "Granularité": "Granularity",
    "Dates": "Dates",
    "Variation (%)": "Change (%)",
    "Jour": "Day",
    "Semaine": "Week",
    "Mois_": "Month",
    "Année_": "Year",
    "En cours": "Current",
    "Précédente": "Previous",
    "Top 10 produits (par chiffre d'affaires)": "Top 10 products (by revenue)",
    "Top 10 produits (par quantité)": "Top 10 products (by quantity)",
    "Produit": "Product",
    "Marque": "Brand",
    "Quantité": "Quantity",
    "Produits les moins vendus ({sans} sans aucune vente sur {total})": "Worst-selling products ({sans} never sold out of {total})",
    "Classement des magasins par chiffre d'affaires": "Store ranking by revenue",
    "Rang": "Rank",
    "Ville": "City",
    "Part du CA (%)": "Revenue share (%)",
    "Panier moyen": "Average basket",
    "Écart / moyenne (%)": "Gap vs average (%)",
    "Segments de clients au {jour}": "Customer segments as of {jour}",
    "Segment": "Segment",
    "Segments de clients": "Customer segments",
    "Définition": "Definition",
    "Clients": "Customers",
    "Part (%)": "Share (%)",
    "Prévisions du CA mensuel (modèle : {modele}, fiabilité {fiab})": "Monthly revenue forecast (model: {modele}, reliability: {fiab})",
    "Prévision (TND)": "Forecast (TND)",
    "Bas 80 % (TND)": "Low 80% (TND)",
    "Haut 80 % (TND)": "High 80% (TND)",
    "Alertes sur {periode}": "Alerts for {periode}",
    "Niveau": "Level",
    "Alerte": "Alert",
    "Détail": "Detail",
    "Critique": "Critical",
    "Attention": "Warning",
    "Information": "Information",
    "Qualité : score {score} % ({ok}/{n})": "Quality: score {score}% ({ok}/{n})",
    "Famille": "Family",
    "Contrôle": "Check",
    "Anomalies": "Anomalies",
    "Éléments contrôlés": "Records checked",
    "Exemples": "Examples",
    "Erreur": "Error",
    "Avertissement": "Warning",
    "Ok": "OK",
    "Catégories les moins performantes": "Weakest categories",
    "Sous-catégories les moins performantes": "Weakest subcategories",
    "Top 10 clients": "Top 10 customers",
    "Client": "Customer",
    "Impact des remises": "Discount impact",
    "Remise": "Discount",
    "Montant moyen (TND)": "Average amount (TND)",
    "{total} ventes": "{total} sales",
    "{max} ventes sur {total} (plafond d'export)": "{max} sales out of {total} (export cap)",
    "Détail des ventes": "Sales detail",
    "Vente": "Sale",
    "Date": "Date",
    "Prix unitaire (TND)": "Unit price (TND)",
    "Montant (TND)": "Amount (TND)",
    "dd/mm/yyyy": "dd mmm yyyy",
    # Filtres
    "du {a} au {b}": "from {a} to {b}",
    "à partir du {a}": "from {a}",
    "jusqu'au {a}": "until {a}",
    "toutes les dates": "all dates",
    "toutes": "all",
    "tous": "all",
    "n/d": "n/a",
    # PDF : graphiques et gabarit
    "Historique": "History",
    "Prévision (intervalle à 80 %)": "Forecast (80% interval)",
    "Ventes BI": "Sales BI",
    "Ventes BI · rapport confidentiel · montants en TND": "Sales BI · confidential report · amounts in TND",
    "Page {n} / {total}": "Page {n} / {total}",
    "Période : {periode}": "Period: {periode}",
    "Ventes BI : rapport de performance": "Sales BI: performance report",
    "Rapport de performance des ventes": "Sales performance report",
    "Ventes BI · entrepôt dw_ventes": "Sales BI · dw_ventes warehouse",
    "<b>Période analysée</b>": "<b>Analysed period</b>",
    " · généré le {date}": " · generated on {date}",
    "%d/%m/%Y à %H:%M": "%d %b %Y at %H:%M",
    "du {deb} au {fin} (toutes les données)": "from {deb} to {fin} (all data)",
    "début des données": "start of data",
    "fin des données": "end of data",
    "Chiffre d'affaires": "Revenue",
    "Remises_": "Discounts",
    "Synthèse et points clés": "Summary and key points",
    "<b>Commentaire</b><br/>": "<b>Comment</b><br/>",
    "objectif atteint": "target reached",
    "objectif non atteint": "target not reached",
    "CA de référence": "Reference revenue",
    "Évolution et prévisions du chiffre d'affaires": "Revenue trend and forecast",
    "Prévisions mensuelles": "Monthly forecast",
    "Bas (TND)": "Low (TND)",
    "Haut (TND)": "High (TND)",
    "Classement des magasins": "Store ranking",
    "Répartition par catégorie": "Revenue split by category",
    "Comparaison des périodes (cumul au {jour})": "Period comparison (to date as of {jour})",
    "CA en cours": "Current revenue",
    "Comparée à": "Compared with",
    "période précédente": "previous period",
    "an passé": "last year",
    "{nom} : {valeur}": "{nom}: {valeur}",
    "Produits les moins vendus ({n} sans aucune vente)": "Worst-selling products ({n} never sold)",
    "Part": "Share",
    "Part du CA": "Revenue share",
    "Ventes_": "Sales",
    "Alertes ({periode})": "Alerts ({periode})",
    "Source : entrepôt dw_ventes (schéma en étoile). Les prévisions et les alertes sont des aides à la décision calculées automatiquement ; elles ne remplacent pas l'analyse humaine.": "Source: dw_ventes warehouse (star schema). Forecasts and alerts are automatically computed decision aids; they do not replace human analysis.",
    # PDF : phrases dynamiques
    "Le chiffre d'affaires s'élève à <b>{ca} TND</b> pour {nb} ventes (panier moyen {pm} TND) auprès de {cl} clients actifs.": "Revenue amounts to <b>{ca} TND</b> from {nb} sales (average basket {pm} TND) across {cl} active customers.",
    "Le magasin <b>{a}</b> arrive en tête ({pa} % du CA) ; <b>{z}</b> ferme le classement ({pz} %).": "Store <b>{a}</b> ranks first ({pa}% of revenue); <b>{z}</b> ranks last ({pz}%).",
    "La catégorie <b>{a}</b> pèse {pa} % du CA ; <b>{z}</b> est la moins performante ({pz} %).": "Category <b>{a}</b> accounts for {pa}% of revenue; <b>{z}</b> is the weakest ({pz}%).",
    "atteint": "reached",
    "non atteint": "not reached",
    "En {mois} {annee}, l'objectif de {obj} TND est <b>{etat}</b> ({taux} %), {var} par rapport au mois précédent.": "In {mois} {annee}, the target of {obj} TND is <b>{etat}</b> ({taux}%), {var} versus the previous month.",
    "La tendance du chiffre d'affaires est <b>{sens}</b> ({var} par an) ; fiabilité de la prévision : <b>{fiab}</b>.": "The revenue trend is <b>{sens}</b> ({var} per year); forecast reliability: <b>{fiab}</b>.",
    "{pct} % des clients n'ont pas acheté depuis {jours} jours : un potentiel de réactivation à exploiter.": "{pct}% of customers have not purchased in {jours} days: a reactivation opportunity.",
    "{crit} alerte(s) critique(s) et {att} point(s) d'attention sur {periode}.": "{crit} critical alert(s) and {att} warning(s) for {periode}.",
    "Qualité des données : {ok} contrôle(s) sur {n} conformes (score {score} %).": "Data quality: {ok} of {n} checks passed (score {score}%).",
    "Chiffre d'affaires : <b>{ca} TND</b> pour un objectif de {obj} TND, soit <b>{taux}</b> ({verdict}, écart de {ecart} TND). <i>L'objectif est une hypothèse de travail : les données sources n'en contiennent pas.</i>": "Revenue: <b>{ca} TND</b> against a target of {obj} TND, i.e. <b>{taux}</b> ({verdict}, gap of {ecart} TND). <i>The target is a working assumption: the source data contains none.</i>",
    "<i>Mois partiel : les données s'arrêtent le {jour}.</i>": "<i>Partial month: data ends on {jour}.</i>",
    "Modèle : {modele} sur {mois} mois. Tendance <b>{sens}</b> ({var} par an). Fiabilité <b>{fiab}</b>": "Model: {modele} over {mois} months. Trend <b>{sens}</b> ({var} per year). Reliability <b>{fiab}</b>",
    " (erreur moyenne de {err} % en rétro-test)": " (average error of {err}% in backtest)",
    "{ok} contrôle(s) conforme(s) sur {n} (<b>score {score} %</b>) ; {e} erreur(s), {a} avertissement(s).": "{ok} of {n} checks passed (<b>score {score}%</b>); {e} error(s), {a} warning(s).",
}
