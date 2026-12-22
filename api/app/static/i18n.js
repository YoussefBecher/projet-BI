/* Français / anglais : dictionnaire et traduction de la page.
   Le français sert de clé ; l'anglais est la valeur. Les textes dynamiques utilisent
   tr("… {nom} …", { nom }) ; les textes fixes du HTML sont traduits en place (data-aucun). */
(() => {
  "use strict";

  const EN = {
    // --- HTML fixe ---
    "Ventes BI · Tableau de bord": "Sales BI · Dashboard",
    "Vue d'ensemble": "Overview",
    "Documentation API": "API documentation",
    "État du service": "Service status",
    "Performance des ventes": "Sales performance",
    "Entrepôt": "Warehouse",
    "· montants en dinars tunisiens (TND)": "· amounts in Tunisian dinars (TND)",
    "Filtres": "Filters",
    "Du": "From", "Au": "To",
    "Catégorie": "Category", "Toutes": "All categories", "Tous": "All stores", "Magasin": "Store",
    "Réinitialiser": "Reset",
    "Actualisation automatique": "Automatic refresh",
    "Actualisation": "Refresh", "Manuelle": "Manual", "30 secondes": "30 seconds",
    "1 minute": "1 minute", "5 minutes": "5 minutes",
    "Recharger maintenant": "Reload now", "Actualiser": "Refresh now",
    "Exporter en PDF": "Export to PDF", "Exporter en Excel": "Export to Excel",
    "Indicateurs clés": "Key indicators",
    "Alertes": "Alerts", "Masquer": "Hide", "Afficher": "Show",
    "Performance mensuelle": "Monthly performance",
    "Suit la catégorie et le magasin choisis, pas les dates": "Follows the selected category and store, not the dates",
    "Mois analysé et objectif": "Analysed month and target",
    "Année": "Year", "Mois": "Month",
    "Objectif mensuel (TND)": "Monthly target (TND)",
    "Comparaison des périodes": "Period comparison",
    "Périodes de durée identique, cumulées jusqu'à la date de référence": "Periods of equal length, accumulated up to the reference date",
    "Type de période": "Period type",
    "Jour": "Day", "Semaine": "Week",
    "Chiffre d'affaires par mois": "Revenue by month",
    "Cumul de toutes les années": "All years combined",
    "Tableau": "Table", "Graphique": "Chart",
    "Par année": "By year", "Par magasin": "By store", "Par catégorie": "By category",
    "Top sous-catégories": "Top subcategories",
    "Top 10 clients": "Top 10 customers",
    "Impact des remises": "Discount impact",
    "Selon le taux accordé": "By discount rate granted",
    "Chiffre d'affaires (TND)": "Revenue (TND)",
    "Montant moyen par vente (TND)": "Average amount per sale (TND)",
    "Top 10 produits vendus": "Top 10 products sold",
    "Critère de classement des produits": "Product ranking criterion",
    "Quantité": "Quantity", "Chiffre d'affaires": "Revenue",
    "Produits les moins vendus": "Worst-selling products",
    "Classement des magasins": "Store ranking",
    "Par chiffre d'affaires": "By revenue",
    "Clients : nouveaux, fidèles, inactifs": "Customers: new, loyal, inactive",
    "Répartition des clients par segment": "Customer split by segment",
    "Qualité des données": "Data quality",
    "Prévisions du chiffre d'affaires": "Revenue forecast",
    "Suit la catégorie et le magasin choisis": "Follows the selected category and store",
    "Nombre de mois à prévoir": "Number of months to forecast",
    "3 mois": "3 months", "6 mois": "6 months", "12 mois": "12 months",
    "Les moins performantes": "Weakest performers",
    "Du chiffre d'affaires le plus faible au plus élevé": "From lowest to highest revenue",
    "Niveau d'analyse": "Analysis level",
    "Catégories": "Categories", "Sous-catégories": "Subcategories",
    "Exporter le rapport PDF": "Export PDF report",
    "Le rapport reprend les filtres choisis. Vous pouvez y ajouter un commentaire (facultatif), affiché dans un encadré en page 1.": "The report uses the selected filters. You can add an optional comment, shown in a box on page 1.",
    "Commentaire": "Comment",
    "Ex. : octobre est le meilleur mois de l'année, malgré la baisse d'ElectroCity.": "E.g. October is the best month of the year, despite ElectroCity's decline.",
    "Annuler": "Cancel", "Générer le PDF": "Generate PDF",
    // --- JS : états et erreurs ---
    "Aucune donnée pour ces filtres": "No data for these filters",
    "Aucune vente pour cette sélection": "No sales for this selection",
    "Erreur de chargement": "Loading error",
    "Échec de l'export": "Export failed",
    "Export en cours…": "Exporting…",
    "Cette API exige une clé (X-API-Key) :": "This API requires a key (X-API-Key):",
    "Clé d'API requise": "API key required",
    "{path} : erreur {status}": "{path}: error {status}",
    // --- KPI ---
    "Nombre de ventes": "Number of sales", "Panier moyen": "Average basket",
    "Clients actifs": "Active customers", "Remises accordées": "Discounts granted",
    "Montant net des remises": "Net of discounts", "Lignes de vente": "Sales lines",
    "CA / nombre de ventes": "Revenue / number of sales", "Clients distincts": "Distinct customers",
    "{p} du CA brut": "{p} of gross revenue",
    // --- Graphiques ---
    "Ventes": "Sales", "Client": "Customer", "Remise": "Discount", "Part": "Share",
    "CA (TND)": "Revenue (TND)", "Sous-catégorie": "Subcategory", "Ville": "City",
    "Achats": "Purchases", "Dernier achat": "Last purchase",
    "{n} vente": "{n} sale", "{n} ventes": "{n} sales",
    "Remise de {r}": "Discount of {r}",
    "{n} unités": "{n} units",
    // --- Performance ---
    "Mois partiel : les données s'arrêtent le {d}. Les comparaisons avec des mois entiers sont à interpréter avec prudence.": "Partial month: data ends on {d}. Comparisons with full months should be read with caution.",
    "L'objectif affiché est l'objectif global : adaptez-le à la sélection (catégorie ou magasin) pour un taux pertinent.": "The target shown is the global target: adapt it to the selection (category or store) for a meaningful rate.",
    "Taux de réalisation": "Achievement rate",
    "Chiffre d'affaires du mois": "Revenue for the month",
    "Objectif mensuel": "Monthly target", "Modifiable ci-dessus": "Editable above",
    "Pourcentage de réalisation": "Achievement percentage",
    "Objectif à 0": "Target is 0",
    "✔ Objectif atteint": "✔ Target reached", "✖ Objectif non atteint": "✖ Target not reached",
    "Écart objectif / résultat": "Gap result vs target",
    "Au-dessus de l'objectif": "Above target", "Sous l'objectif": "Below target",
    "Vs mois précédent": "Vs previous month", "Vs année précédente": "Vs previous year",
    "hausse": "increase", "baisse": "decrease", "stable": "stable",
    "n/d": "n/a",
    "Aucune vente : {nom}": "No sales: {nom}",
    "{nom} : {ca} · écart {ecart} TND": "{nom}: {ca} · gap {ecart} TND",
    "{nom} en cours": "Current {nom}",
    "Vs {x}": "Vs {x}",
    "la veille": "the previous day", "le même jour l'an passé": "the same day last year",
    "la semaine précédente": "the previous week", "la même semaine l'an passé": "the same week last year",
    "le mois précédent": "the previous month", "le même mois l'an passé": "the same month last year",
    "l'année précédente": "the previous year",
    "Cumul jusqu'au {d} (dernière vente), durées identiques": "Accumulated up to {d} (last sale), equal durations",
    "{a} produit(s) sans aucune vente sur {b}": "{a} product(s) never sold out of {b}",
    "Tous les produits ont été vendus": "All products have been sold",
    "{ville} · panier moyen {pm} TND": "{ville} · average basket {pm} TND",
    "{p} % du CA": "{p}% of revenue",
    "Aucun client dans ce segment": "No customer in this segment",
    "{n} clients actifs": "{n} active customers",
    " · {n} sans achat": " · {n} without purchase",
    // --- Alertes, qualité, prévisions ---
    "Critique": "Critical", "Attention": "Warning", "Information": "Information",
    "Tout va bien": "All good", "Erreur": "Error", "Avertissement": "Warning", "Conforme": "Compliant",
    "{p} · {c} critique(s), {a} à surveiller": "{p} · {c} critical, {a} to watch",
    "{n} alerte(s) à traiter": "{n} alert(s) to handle",
    "Aucune alerte": "No alerts", "Rien à signaler pour {p}.": "Nothing to report for {p}.",
    "{n} contrôles · {ok} conformes · score {s} % · {e} erreur(s), {a} avertissement(s)": "{n} checks · {ok} passed · score {s}% · {e} error(s), {a} warning(s)",
    "Exemples : {x}": "Examples: {x}",
    "{a} anomalie(s) sur {n} ({p} %)": "{a} anomaly(ies) out of {n} ({p}%)",
    "Aucune anomalie détectée": "No anomaly detected",
    "{n} contrôle(s) conforme(s)": "{n} check(s) passed",
    "Historique insuffisant pour cette sélection": "Not enough history for this selection",
    "▲ hausse": "▲ increase", "▼ baisse": "▼ decrease", "= stable": "= stable",
    "Modèle : {m} · {n} mois d'historique": "Model: {m} · {n} months of history",
    "non évaluable": "not assessable",
    "{f} (erreur moyenne {e} %)": "{f} (average error {e}%)",
    "Tendance : {sens}, {v} % par an · fiabilité {fiab} · intervalle {i}.": "Trend: {sens}, {v}% per year · reliability {fiab} · interval {i}.",
    "Fiabilité faible : les ventes de cette sélection sont trop irrégulières, lisez la prévision comme un ordre de grandeur.": "Low reliability: sales for this selection are too irregular, read the forecast as an order of magnitude.",
    "Historique": "History", "Prévision": "Forecast", "Borne basse": "Low bound", "Intervalle 80 %": "80% interval",
    // --- Actualisation ---
    "Mis à jour à {h}": "Updated at {h}", "Vérifié à {h} · aucune nouveauté": "Checked at {h} · nothing new",
    "Échec à {h}": "Failed at {h}", "Chargé à {h}": "Loaded at {h}",
    // --- Mois ---
    "Janvier": "January", "Février": "February", "Mars": "March", "Avril": "April", "Mai": "May",
    "Juin": "June", "Juillet": "July", "Août": "August", "Septembre": "September",
    "Octobre": "October", "Novembre": "November", "Décembre": "December",
  };
  const REV = Object.fromEntries(Object.entries(EN).map(([k, v]) => [v, k]));

  // Langue : choix mémorisé, sinon celle du navigateur (français par défaut).
  let lang = (navigator.language || "fr").toLowerCase().startsWith("en") ? "en" : "fr";
  try { const s = localStorage.getItem("langue"); if (s === "fr" || s === "en") lang = s; } catch { /* ignoré */ }

  const fill = (txt, vars) => (vars ? txt.replace(/\{(\w+)\}/g, (m, k) => (k in vars ? vars[k] : m)) : txt);
  const tr = (fr, vars) => fill(lang === "en" ? (EN[fr] ?? fr) : fr, vars);

  /* Traduction en place des textes fixes de la page (sans état : va dans les deux sens). */
  const SAUTER = "#kpis,#alList,#alHint,#perfGrid,#perfNotes,#comparGrid,#comparHint,#prodHint,#segHint,#qualHint,#prevHint,#prevNotes,.tbl,.rank,#segList,#segDist,#segClients,#qualList,#qualOk,#catLegend,#toast,#autoInfo,.lang,code,svg";
  const convert = (texte) => {
    const m = /^(\s*)([\s\S]*?)(\s*)$/.exec(texte);
    if (!m[2]) return texte;
    const t = lang === "en" ? EN[m[2]] : REV[m[2]];
    return t === undefined ? texte : m[1] + t + m[3];
  };
  function appliquer(racine = document.body) {
    const w = document.createTreeWalker(racine, NodeFilter.SHOW_TEXT);
    const noeuds = [];
    while (w.nextNode()) noeuds.push(w.currentNode);
    noeuds.forEach((n) => {
      if (n.parentElement && n.parentElement.closest(SAUTER)) return;
      const v = convert(n.nodeValue);
      if (v !== n.nodeValue) n.nodeValue = v;
    });
    racine.querySelectorAll("[aria-label],[title],[placeholder]").forEach((el) => {
      if (el.closest(SAUTER)) return;
      ["aria-label", "title", "placeholder"].forEach((a) => {
        if (el.hasAttribute(a)) { const v = convert(el.getAttribute(a)); if (v !== el.getAttribute(a)) el.setAttribute(a, v); }
      });
    });
    document.title = convert(document.title);
    document.documentElement.lang = lang;
  }

  window.I18N = {
    get lang() { return lang; },
    get locale() { return lang === "en" ? "en-GB" : "fr-FR"; },
    tr, appliquer,
    definir(l) {
      lang = l === "en" ? "en" : "fr";
      try { localStorage.setItem("langue", lang); } catch { /* ignoré */ }
    },
  };
})();
