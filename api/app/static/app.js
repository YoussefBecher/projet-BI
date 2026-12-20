/* Tableau de bord Ventes BI : consomme l'API /api/v1 (aucune donnée en dur). */
(() => {
  "use strict";

  const API = "/api/v1";
  const css = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
  const C = {
    text: css("--text"), muted: css("--muted"), grid: css("--grid"), card: css("--card"),
    s: ["--s1", "--s2", "--s3", "--s4", "--s5"].map(css),
  };

  const nf0 = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 0 });
  const nf2 = new Intl.NumberFormat("fr-FR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const nfC = new Intl.NumberFormat("fr-FR", { notation: "compact", maximumFractionDigits: 1 });
  const tnd = (v) => `${nf0.format(v)} TND`;
  const pct = (v) => `${new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 0 }).format(v * 100)} %`;
  const ABR = { Janvier: "Janv", Février: "Févr", Mars: "Mars", Avril: "Avr", Mai: "Mai", Juin: "Juin",
    Juillet: "Juil", Août: "Août", Septembre: "Sept", Octobre: "Oct", Novembre: "Nov", Décembre: "Déc" };
  const nfP = new Intl.NumberFormat("fr-FR", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
  const MOIS = Object.keys(ABR);
  // Nombre signé avec un vrai signe moins (−), jamais la couleur seule pour porter le sens.
  const signed = (v, fmt) => `${v > 0 ? "+" : v < 0 ? "−" : ""}${fmt(Math.abs(v))}`;
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  /* ---------- Chart.js : réglages communs ---------- */
  Chart.defaults.color = C.muted;
  Chart.defaults.font.family = '"Segoe UI", system-ui, sans-serif';
  Chart.defaults.font.size = 12;
  Chart.defaults.maintainAspectRatio = false;
  Chart.defaults.animation.duration = 450;
  Chart.defaults.plugins.legend.display = false;
  Object.assign(Chart.defaults.plugins.tooltip, {
    backgroundColor: "#06121b", borderColor: "#27465c", borderWidth: 1, padding: 10,
    titleColor: C.text, bodyColor: C.text, displayColors: false, cornerRadius: 8,
  });

  const charts = {};
  const tables = {};

  function draw(key, canvas, config) {
    charts[key]?.destroy();
    charts[key] = new Chart(canvas, config);
  }

  const axisX = (extra = {}) => ({ grid: { display: false }, border: { color: C.grid }, ...extra });
  const axisY = (extra = {}) => ({
    grid: { color: C.grid }, border: { display: false },
    ticks: { callback: (v) => nfC.format(v) }, beginAtZero: true, ...extra,
  });

  function showEmpty(card, empty) {
    const box = card.querySelector(".chart");
    let msg = card.querySelector(".empty");
    if (empty && !msg) {
      msg = document.createElement("div");
      msg.className = "empty";
      msg.textContent = "Aucune donnée pour ces filtres";
      box.append(msg);
    } else if (!empty && msg) msg.remove();
    box.querySelector("canvas") && (box.querySelector("canvas").style.visibility = empty ? "hidden" : "visible");
  }

  /* ---------- Vue tableau (accessibilité) ---------- */
  function setTable(id, headers, rows) {
    tables[id] = { headers, rows };
    const holder = document.querySelector(`#${id} .tbl`);
    holder.innerHTML = `<table><thead><tr>${headers
      .map((h, i) => `<th class="${i ? "n" : ""}">${esc(h)}</th>`).join("")}</tr></thead><tbody>${rows
      .map((r) => `<tr>${r.map((c, i) => `<td class="${i ? "n" : ""}">${esc(c)}</td>`).join("")}</tr>`).join("")}</tbody></table>`;
  }
  document.querySelectorAll(".card .tb").forEach((btn) =>
    btn.addEventListener("click", () => {
      const card = btn.closest(".card");
      const on = card.classList.toggle("show-table");
      btn.setAttribute("aria-pressed", on);
      btn.textContent = on ? "Graphique" : "Tableau";
    })
  );

  /* ---------- Accès API ---------- */
  const toast = (m) => {
    const t = document.getElementById("toast");
    t.textContent = m; t.classList.add("show");
    clearTimeout(toast.h); toast.h = setTimeout(() => t.classList.remove("show"), 6000);
  };
  const getKey = () => { try { return sessionStorage.getItem("api_key"); } catch { return null; } };

  async function request(path, params = {}) {
    const url = new URL(API + path, location.origin);
    Object.entries(params).forEach(([k, v]) => v !== "" && v != null && url.searchParams.set(k, v));
    const headers = {};
    if (getKey()) headers["X-API-Key"] = getKey();
    const r = await fetch(url, { headers });
    if (r.status === 401) {
      const k = window.prompt("Cette API exige une clé (X-API-Key) :");
      if (k) { try { sessionStorage.setItem("api_key", k); } catch { /* ignoré */ } return request(path, params); }
      throw new Error("Clé d'API requise");
    }
    if (!r.ok) throw Object.assign(new Error(`${path} : erreur ${r.status}`), { status: r.status });
    return r;
  }
  const get = async (path, params) => (await request(path, params)).json();

  /* ---------- Filtres ---------- */
  const form = document.getElementById("filters");
  const filters = () => Object.fromEntries(new FormData(form));

  async function initFilters() {
    const [cats, mags] = await Promise.all([get("/ventes/par-categorie"), get("/magasins")]);
    const catSel = form.elements.categorie, magSel = form.elements.id_magasin;
    [...new Set(cats.map((c) => c.categorie))].sort().forEach((c) => catSel.add(new Option(c, c)));
    mags.forEach((m) => magSel.add(new Option(m.nom_magasin, m.id_magasin)));
  }

  /* ---------- Rendu ---------- */
  function renderKpis(k) {
    const brut = k.ca_total + k.remises_accordees;
    const items = [
      ["Chiffre d'affaires", nf0.format(k.ca_total), "TND", "Montant net des remises"],
      ["Nombre de ventes", nf0.format(k.nb_ventes), "", "Lignes de vente"],
      ["Panier moyen", nf0.format(k.panier_moyen), "TND", "CA / nombre de ventes"],
      ["Clients actifs", nf0.format(k.clients_actifs), "", "Clients distincts"],
      ["Remises accordées", nf0.format(k.remises_accordees), "TND",
        brut ? `${pct(k.remises_accordees / brut)} du CA brut` : "—"],
    ];
    document.getElementById("kpis").innerHTML = items.map(([l, v, u, n]) =>
      `<div class="kpi"><div class="lbl">${esc(l)}</div><div class="val">${v}<span class="unit">${u}</span></div><div class="note">${esc(n)}</div></div>`
    ).join("");
  }

  const card = (id) => document.getElementById(id);
  const cv = (id) => card(id).querySelector("canvas");

  function renderMois(rows) {
    const c = card("c-mois"); showEmpty(c, !rows.length);
    setTable("c-mois", ["Mois", "CA (TND)", "Ventes"], rows.map((r) => [r.nom_mois, nf0.format(r.ca), r.nb_ventes]));
    const ctx = cv("c-mois").getContext("2d");
    const g = ctx.createLinearGradient(0, 0, 0, 300);
    g.addColorStop(0, "rgba(51,140,237,.45)"); g.addColorStop(1, "rgba(51,140,237,0)");
    draw("mois", cv("c-mois"), {
      type: "line",
      data: { labels: rows.map((r) => ABR[r.nom_mois] ?? r.nom_mois.slice(0, 4)), datasets: [{
        data: rows.map((r) => r.ca), borderColor: C.s[0], backgroundColor: g, fill: true,
        tension: .35, borderWidth: 2, pointRadius: 3, pointHoverRadius: 6,
        pointBackgroundColor: C.s[0], pointBorderColor: C.card, pointBorderWidth: 2 }] },
      options: {
        interaction: { mode: "index", intersect: false },
        scales: { x: axisX(), y: axisY() },
        plugins: { tooltip: { callbacks: {
          title: (i) => rows[i[0].dataIndex].nom_mois,
          label: (i) => `${tnd(i.parsed.y)} · ${rows[i.dataIndex].nb_ventes} ventes` } } },
      },
    });
  }

  function renderAnnee(rows) {
    const c = card("c-annee"); showEmpty(c, !rows.length);
    setTable("c-annee", ["Année", "CA (TND)", "Ventes"], rows.map((r) => [r.annee, nf0.format(r.ca), r.nb_ventes]));
    draw("annee", cv("c-annee"), {
      type: "bar",
      data: { labels: rows.map((r) => r.annee), datasets: [{
        data: rows.map((r) => r.ca), backgroundColor: C.s[0], borderRadius: { topLeft: 4, topRight: 4 },
        maxBarThickness: 40, hoverBackgroundColor: "#6aabf1" }] },
      options: { scales: { x: axisX(), y: axisY() },
        plugins: { tooltip: { callbacks: { label: (i) => `${tnd(i.parsed.y)} · ${rows[i.dataIndex].nb_ventes} ventes` } } } },
    });
  }

  function hbar(key, id, labels, values, extras = []) {
    draw(key, cv(id), {
      type: "bar",
      data: { labels, datasets: [{ data: values, backgroundColor: C.s[0], hoverBackgroundColor: "#6aabf1",
        borderRadius: { topRight: 4, bottomRight: 4 }, maxBarThickness: 22 }] },
      options: { indexAxis: "y",
        scales: { x: axisY({ position: "top" }), y: axisX({ ticks: { color: C.text } }) },
        plugins: { tooltip: { callbacks: { label: (i) => [tnd(i.parsed.x), ...(extras[i.dataIndex] ? [extras[i.dataIndex]] : [])] } } } },
    });
  }

  function renderMagasin(rows) {
    const c = card("c-magasin"); showEmpty(c, !rows.length);
    setTable("c-magasin", ["Magasin", "CA (TND)", "Ventes"], rows.map((r) => [r.nom_magasin, nf0.format(r.ca), r.nb_ventes]));
    hbar("magasin", "c-magasin", rows.map((r) => r.nom_magasin), rows.map((r) => r.ca), rows.map((r) => `${r.nb_ventes} ventes`));
  }

  function renderCategorie(rows) {
    const c = card("c-categorie"); showEmpty(c, !rows.length);
    const byCat = new Map();
    rows.forEach((r) => byCat.set(r.categorie, (byCat.get(r.categorie) || 0) + r.ca));
    const cats = [...byCat].sort((a, b) => b[1] - a[1]);
    const total = cats.reduce((s, [, v]) => s + v, 0);
    setTable("c-categorie", ["Catégorie", "CA (TND)", "Part"], cats.map(([n, v]) => [n, nf0.format(v), pct(v / total)]));
    document.getElementById("catLegend").innerHTML = cats.map(([n, v], i) =>
      `<li><span class="chip" style="background:${C.s[i % C.s.length]}"></span>${esc(n)}<span class="v">${tnd(v)} · ${pct(v / total)}</span></li>`).join("");
    draw("categorie", cv("c-categorie"), {
      type: "doughnut",
      data: { labels: cats.map(([n]) => n), datasets: [{ data: cats.map(([, v]) => v),
        backgroundColor: cats.map((_, i) => C.s[i % C.s.length]), borderColor: C.card, borderWidth: 3, hoverOffset: 6 }] },
      options: { cutout: "66%", plugins: { tooltip: { callbacks: {
        label: (i) => `${tnd(i.parsed)} · ${pct(i.parsed / total)}` } } } },
    });
  }

  function renderSous(rows) {
    const c = card("c-sous"); showEmpty(c, !rows.length);
    const top = [...rows].sort((a, b) => b.ca - a.ca).slice(0, 10);
    setTable("c-sous", ["Sous-catégorie", "Catégorie", "CA (TND)"], top.map((r) => [r.sous_categorie ?? "—", r.categorie, nf0.format(r.ca)]));
    hbar("sous", "c-sous", top.map((r) => r.sous_categorie ?? "—"), top.map((r) => r.ca), top.map((r) => r.categorie));
  }

  function renderClients(rows) {
    const c = card("c-clients"); showEmpty(c, !rows.length);
    setTable("c-clients", ["Client", "CA (TND)", "Ventes"], rows.map((r) => [r.nom_client, nf0.format(r.ca), r.nb_ventes]));
    hbar("clients", "c-clients", rows.map((r) => r.nom_client), rows.map((r) => r.ca), rows.map((r) => `${r.nb_ventes} ventes`));
  }

  function renderRemises(rows) {
    const c = card("c-remises");
    setTable("c-remises", ["Remise", "Ventes", "CA (TND)", "Panier moyen"],
      rows.map((r) => [pct(r.remise), r.nb_ventes, nf0.format(r.ca), nf0.format(r.panier_moyen)]));
    const labels = rows.map((r) => pct(r.remise));
    const bar = (key, id, vals, fmt) => draw(key, document.getElementById(id), {
      type: "bar",
      data: { labels, datasets: [{ data: vals, backgroundColor: C.s[0], hoverBackgroundColor: "#6aabf1",
        borderRadius: { topLeft: 4, topRight: 4 }, maxBarThickness: 46 }] },
      options: { scales: { x: axisX(), y: axisY({ ticks: { maxTicksLimit: 4, callback: (v) => nfC.format(v) } }) },
        plugins: { tooltip: { callbacks: {
          title: (i) => `Remise de ${labels[i[0].dataIndex]}`,
          label: (i) => [fmt(i.parsed.y), `${rows[i.dataIndex].nb_ventes} ventes`] } } } },
    });
    bar("remCa", "remCa", rows.map((r) => r.ca), tnd);
    bar("remPanier", "remPanier", rows.map((r) => r.panier_moyen), tnd);
    c.querySelectorAll(".chart").forEach((b) => (b.style.visibility = rows.length ? "visible" : "hidden"));
  }

  /* ---------- Performance mensuelle ---------- */
  const perfForm = document.getElementById("perfForm");
  const perf = { auto: true, resp: null }; // auto : le serveur choisit le dernier mois complet

  const scopeKey = () => {
    const f = filters();
    return `objectif:${f.categorie || ""}|${f.id_magasin || ""}`;
  };
  const storedObjectif = () => {
    try { const v = localStorage.getItem(scopeKey()); return v === null ? null : Number(v); } catch { return null; }
  };
  const storeObjectif = (v) => {
    try { v === null ? localStorage.removeItem(scopeKey()) : localStorage.setItem(scopeKey(), v); } catch { /* ignoré */ }
  };

  function perfParams() {
    const f = filters();
    const p = { categorie: f.categorie, id_magasin: f.id_magasin };
    if (!perf.auto) { p.annee = perfForm.elements.annee.value; p.mois = perfForm.elements.mois.value; }
    const o = storedObjectif();
    if (o !== null) p.objectif = o;
    return p;
  }

  function initPerfControls(annees) {
    const { annee, mois } = perfForm.elements;
    [...annees].sort((a, b) => b - a).forEach((a) => annee.add(new Option(a, a)));
    MOIS.forEach((m, i) => mois.add(new Option(m, i + 1)));
  }

  function tile(label, value, unit, note, cls = "", extra = "") {
    return `<div class="kpi ${cls}"><div class="lbl">${esc(label)}</div><div class="val">${value}<span class="unit">${unit}</span></div>${extra}<div class="note">${note}</div></div>`;
  }

  function deltaTile(label, v) {
    const p = v.variation_pct;
    const dir = p === null || p === 0 ? "flat" : p > 0 ? "up" : "down";
    const glyph = { up: "▲", down: "▼", flat: "–" }[dir];
    const word = { up: "hausse", down: "baisse", flat: "stable" }[dir];
    const val = p === null ? "n/d" : `${signed(p, nfP.format)}<span class="unit">%</span>`;
    const nom = v.periode ?? v.libelle;
    const note = p === null
      ? `Aucune vente : ${esc(nom)}`
      : `${esc(nom)} : ${tnd(v.ca)} · écart ${signed(v.ecart, nf0.format)} TND`;
    return tile(label, `<span class="glyph" aria-hidden="true">${glyph}</span><span class="sr">${word} </span>${val}`, "", note, dir);
  }

  function renderPerf(p) {
    const grid = document.getElementById("perfGrid"), notes = document.getElementById("perfNotes");
    const f = filters(), input = perfForm.elements.objectif;
    if (!p) {
      notes.innerHTML = "";
      grid.innerHTML = '<div class="empty-line" style="grid-column:1/-1">Aucune vente pour cette sélection</div>';
      return;
    }
    const { annee, mois } = perfForm.elements;
    if (![...annee.options].some((o) => o.value == p.annee)) annee.add(new Option(p.annee, p.annee));
    annee.value = p.annee; mois.value = p.mois;
    // On ne réécrit pas le champ pendant la frappe, sauf si la sélection (catégorie, magasin) a changé.
    const scope = scopeKey();
    if (document.activeElement !== input || perf.scope !== scope) input.value = storedObjectif() ?? p.objectif;
    perf.scope = scope;

    const msgs = [];
    if (p.partiel) {
      const d = new Date(p.donnees_jusqu_au + "T00:00:00").toLocaleDateString("fr-FR");
      msgs.push(`Mois partiel : les données s'arrêtent le ${d}. Les comparaisons avec des mois entiers sont à interpréter avec prudence.`);
    }
    if ((f.categorie || f.id_magasin) && storedObjectif() === null) {
      msgs.push("L'objectif affiché est l'objectif global : adaptez-le à la sélection (catégorie ou magasin) pour un taux pertinent.");
    }
    notes.innerHTML = msgs.map((m) => `<p>${esc(m)}</p>`).join("");

    const atteint = p.ecart_objectif >= 0;
    const taux = p.taux_realisation_pct;
    const bar = taux === null ? "" :
      `<div class="bar" role="progressbar" aria-label="Taux de réalisation" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${Math.min(taux, 100)}"><span style="width:${Math.min(taux, 100)}%"></span></div>`;
    grid.innerHTML = [
      tile("Chiffre d'affaires du mois", nf0.format(p.ca), "TND", `${esc(p.nom_mois)} ${p.annee} · ${nf0.format(p.nb_ventes)} vente${p.nb_ventes > 1 ? "s" : ""}`),
      tile("Objectif mensuel", nf0.format(p.objectif), "TND", "Modifiable ci-dessus"),
      tile("Pourcentage de réalisation", taux === null ? "n/d" : nfP.format(taux), taux === null ? "" : "%",
        taux === null ? "Objectif à 0" : atteint ? "✔ Objectif atteint" : "✖ Objectif non atteint",
        taux === null ? "flat" : atteint ? "up" : "down", bar),
      tile("Écart objectif / résultat", signed(p.ecart_objectif, nf0.format), "TND",
        atteint ? "Au-dessus de l'objectif" : "Sous l'objectif", atteint ? "up" : "down"),
      deltaTile("Vs mois précédent", p.mois_precedent),
      deltaTile("Vs année précédente", p.annee_precedente),
    ].join("");
  }

  let pTicket = 0;
  async function refreshPerf() {
    const mine = ++pTicket;
    try {
      const p = await get("/performance/mensuelle", perfParams())
        .catch((e) => (e.status === 404 ? null : Promise.reject(e)));
      if (mine !== pTicket) return;
      perf.resp = p;
      renderPerf(p);
    } catch (e) {
      toast(e.message || "Erreur de chargement");
    }
  }

  /* ---------- Catégories les moins performantes ---------- */
  /* Liste classée avec barres : rows = [{nom, sous, valeur, extra, ratio}] */
  function renderRank(listId, rows, vide = "Aucune donnée pour ces filtres") {
    const list = document.getElementById(listId);
    if (!rows.length) { list.innerHTML = `<li class="empty-line" style="display:block">${esc(vide)}</li>`; return; }
    list.innerHTML = rows.map((r, i) =>
      `<li><span class="n">${i + 1}</span><span class="nom">${esc(r.nom)}${r.sous ? `<small>${esc(r.sous)}</small>` : ""}</span>` +
      `<span class="track" aria-hidden="true"><span class="fill" style="width:${Math.max(r.ratio * 100, 1)}%"></span></span>` +
      `<span class="v">${esc(r.valeur)}</span><span class="p">${esc(r.extra)}</span></li>`).join("");
  }

  let niveau = "categorie";
  function renderFaibles(rows) {
    const max = Math.max(...rows.map((r) => r.ca), 1);
    renderRank("rank", rows.map((r) => ({
      nom: niveau === "categorie" ? r.categorie : r.sous_categorie,
      sous: niveau === "categorie" ? "" : r.categorie,
      valeur: tnd(r.ca), extra: `${nfP.format(r.part_ca_pct)} % du CA`, ratio: r.ca / max,
    })));
  }
  function segmenteur(selector, attr, onChange) {
    document.querySelectorAll(`${selector} button`).forEach((b) =>
      b.addEventListener("click", () => {
        document.querySelectorAll(`${selector} button`).forEach((x) => x.setAttribute("aria-pressed", x === b));
        onChange(b.dataset[attr]);
      })
    );
  }
  segmenteur("#c-faibles .seg", "niveau", (v) => { niveau = v; refresh(); });

  /* ---------- Lot 1 : comparaison, produits, magasins, segments de clients ---------- */
  const safe = (fn) => async () => { try { await fn(); } catch (e) { toast(e.message || "Erreur de chargement"); } };
  const scope = () => { const f = filters(); return { categorie: f.categorie, id_magasin: f.id_magasin }; };

  let gran = "mois";
  const refreshCompar = safe(async () => {
    const d = await get("/performance/comparaison", { granularite: gran, ...scope() });
    const ref = new Date(d.date_reference + "T00:00:00").toLocaleDateString("fr-FR");
    document.getElementById("comparHint").textContent = `Cumul jusqu'au ${ref} (dernière vente), durées identiques`;
    const c = d.courante;
    const nom = { jour: "Jour", semaine: "Semaine", mois: "Mois", annee: "Année" }[gran];
    const labels = { jour: ["la veille", "le même jour l'an passé"], semaine: ["la semaine précédente", "la même semaine l'an passé"],
      mois: ["le mois précédent", "le même mois l'an passé"], annee: ["l'année précédente", ""] }[gran];
    document.getElementById("comparGrid").innerHTML = [
      tile(`${nom} en cours`, nf0.format(c.ca), "TND", `${esc(c.libelle)} · ${nf0.format(c.nb_ventes)} vente${c.nb_ventes > 1 ? "s" : ""}`),
      deltaTile(`Vs ${labels[0]}`, d.precedente),
      ...(d.annee_precedente ? [deltaTile(`Vs ${labels[1]}`, d.annee_precedente)] : []),
    ].join("");
  });
  segmenteur("#c-compar .seg", "gran", (v) => { gran = v; refreshCompar(); });

  let critere = "quantite";
  const refreshProduits = safe(async () => {
    const d = await get("/produits/performance", { ...filters(), critere, limit: 10 });
    const fmt = (p) => critere === "quantite"
      ? { valeur: `${nf0.format(p.quantite)} unités`, extra: tnd(p.ca) }
      : { valeur: tnd(p.ca), extra: `${nf0.format(p.quantite)} unités` };
    const ratio = (rows, p) => (critere === "quantite" ? p.quantite : p.ca) / Math.max(...rows.map((x) => (critere === "quantite" ? x.quantite : x.ca)), 1);
    const rows = (list) => list.map((p) => ({ nom: p.nom_produit, sous: `${p.categorie ?? "—"} · ${p.marque ?? "—"}`, ratio: ratio(list, p), ...fmt(p) }));
    renderRank("rankTop", rows(d.top));
    renderRank("rankFlop", rows(d.flop));
    document.getElementById("prodHint").textContent = d.produits_sans_vente
      ? `${nf0.format(d.produits_sans_vente)} produit(s) sans aucune vente sur ${nf0.format(d.total_produits)}` : "Tous les produits ont été vendus";
  });
  segmenteur("#c-prod-top .seg", "critere", (v) => { critere = v; refreshProduits(); });

  const refreshClassement = safe(async () => {
    const rows = await get("/magasins/classement", filters());
    const max = Math.max(...rows.map((m) => m.ca), 1);
    renderRank("rankMag", rows.map((m) => ({
      nom: m.nom_magasin, sous: `${m.ville ?? "—"} · panier moyen ${nf0.format(m.panier_moyen)} TND`,
      valeur: tnd(m.ca), extra: `${nfP.format(m.part_ca_pct)} % du CA`, ratio: m.ca / max,
    })));
  });

  const SEG_COULEUR = { nouveau: C.s[2], fidele: C.s[0], occasionnel: C.s[3], inactif: C.s[1] };
  let segChoisi = "inactif";
  const chargerClientsSegment = safe(async () => {
    const rows = await get(`/clients/segments/${segChoisi}`, { ...scope(), limit: 10 });
    const box = document.getElementById("segClients");
    box.innerHTML = rows.length
      ? `<table><thead><tr><th>Client</th><th>Ville</th><th class="n">Achats</th><th class="n">Dernier achat</th><th class="n">CA (TND)</th></tr></thead><tbody>${rows.map((r) =>
        `<tr><td>${esc(r.nom_client)}</td><td>${esc(r.ville ?? "—")}</td><td class="n">${r.nb_achats}</td><td class="n">${new Date(r.dernier_achat + "T00:00:00").toLocaleDateString("fr-FR")}</td><td class="n">${nf0.format(r.ca)}</td></tr>`).join("")}</tbody></table>`
      : '<div class="empty-line">Aucun client dans ce segment</div>';
  });
  const refreshSegments = safe(async () => {
    const d = await get("/clients/segments", scope());
    document.getElementById("segHint").textContent =
      `${nf0.format(d.total_clients_actifs)} clients actifs` + (d.clients_sans_achat != null ? ` · ${nf0.format(d.clients_sans_achat)} sans achat` : "");
    const total = d.total_clients_actifs || 1;
    document.getElementById("segDist").innerHTML = d.segments.filter((s) => s.nb_clients)
      .map((s) => `<span style="width:${(s.nb_clients / total) * 100}%;background:${SEG_COULEUR[s.segment]}" title="${esc(s.libelle)} : ${s.nb_clients}"></span>`).join("");
    document.getElementById("segList").innerHTML = d.segments.map((s) =>
      `<button type="button" data-seg="${s.segment}" aria-pressed="${s.segment === segChoisi}">` +
      `<span class="chip" style="background:${SEG_COULEUR[s.segment]}"></span>` +
      `<span>${esc(s.libelle)}<small>${esc(s.definition)}</small></span>` +
      `<span class="n">${nf0.format(s.nb_clients)} · ${nfP.format(s.part_pct)} %</span>` +
      `<span class="p">${nfP.format(s.part_ca_pct)} % du CA</span></button>`).join("");
    document.querySelectorAll("#segList button").forEach((b) => b.addEventListener("click", () => {
      segChoisi = b.dataset.seg;
      document.querySelectorAll("#segList button").forEach((x) => x.setAttribute("aria-pressed", x === b));
      chargerClientsSegment();
    }));
    await chargerClientsSegment();
  });

  /* ---------- Exports PDF / Excel ---------- */
  async function exportFile(kind, btn) {
    const p = { ...filters() };
    if (perf.resp) { p.annee = perf.resp.annee; p.mois = perf.resp.mois; p.objectif = perf.resp.objectif; }
    else if (storedObjectif() !== null) p.objectif = storedObjectif();
    const label = btn.textContent;
    btn.disabled = true; btn.textContent = "Export en cours…";
    try {
      const res = await request(`/export/${kind}`, p);
      const blob = await res.blob();
      const m = /filename="?([^";]+)"?/.exec(res.headers.get("Content-Disposition") || "");
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = m ? m[1] : `ventes_bi.${kind === "pdf" ? "pdf" : "xlsx"}`;
      document.body.append(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(a.href), 2000);
    } catch (e) {
      toast(e.message || "Échec de l'export");
    } finally {
      btn.disabled = false; btn.textContent = label;
    }
  }
  document.querySelectorAll("[data-export]").forEach((b) =>
    b.addEventListener("click", () => exportFile(b.dataset.export, b))
  );

  let ticket = 0;
  async function refresh() {
    const mine = ++ticket, f = filters();
    refreshPerf(); refreshCompar(); refreshProduits(); refreshClassement(); refreshSegments();
    try {
      const [k, mois, annee, mag, cat, cli, rem, faibles] = await Promise.all([
        get("/kpis", f), get("/ventes/par-mois", f), get("/ventes/par-annee", f),
        get("/ventes/par-magasin", f), get("/ventes/par-categorie", f),
        get("/clients/top", { ...f, limit: 10 }), get("/remises/impact", f),
        // Au niveau « catégories », le filtre catégorie n'a pas de sens : on classe toutes les catégories.
        get("/categories/moins-performantes", {
          ...f, categorie: niveau === "categorie" ? "" : f.categorie, limit: 5, niveau,
        }),
      ]);
      if (mine !== ticket) return; // une requête plus récente a pris le relais
      renderKpis(k); renderMois(mois); renderAnnee(annee); renderMagasin(mag);
      renderCategorie(cat); renderSous(cat); renderClients(cli); renderRemises(rem); renderFaibles(faibles);
    } catch (e) {
      toast(e.message || "Erreur de chargement");
    }
  }

  async function status() {
    const el = document.getElementById("apiStatus");
    if (!el) return; // indicateur retiré de la page
    try {
      const r = await fetch("/health/ready"); const j = await r.json();
      el.className = "status " + (r.ok ? "ok" : "ko");
      el.lastElementChild.textContent = r.ok ? "API et base connectées" : "Base indisponible";
      document.getElementById("apiVersion").textContent = `Version ${j.version ?? ""}`;
    } catch { el.className = "status ko"; el.lastElementChild.textContent = "API injoignable"; }
  }

  let t;
  form.addEventListener("change", () => { clearTimeout(t); t = setTimeout(refresh, 150); });
  form.addEventListener("reset", () => { perf.auto = true; setTimeout(refresh, 0); });

  perfForm.addEventListener("change", (e) => {
    if (e.target.name === "objectif") return; // géré par l'événement « input » ci-dessous
    perf.auto = false;
    refreshPerf();
  });
  let to;
  perfForm.elements.objectif.addEventListener("input", (e) => {
    clearTimeout(to);
    to = setTimeout(() => {
      const v = e.target.value.trim();
      storeObjectif(v === "" || Number(v) < 0 ? null : Number(v));
      refreshPerf();
    }, 400);
  });

  status();
  Promise.all([initFilters(), get("/ventes/par-annee")])
    .then(([, annees]) => { initPerfControls(annees.map((a) => a.annee)); return refresh(); })
    .catch((e) => toast(e.message));
})();
