/* Tableau de bord Ventes BI : consomme l'API /api/v1 (aucune donnée en dur). */
(() => {
  "use strict";

  const API = "/api/v1";
  const css = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
  const C = {
    text: css("--text"), muted: css("--muted"), grid: css("--grid"), card: css("--card"),
    s: ["--s1", "--s2", "--s3", "--s4", "--s5"].map(css),
  };

  const { tr } = window.I18N;
  const lang = () => window.I18N.lang;
  // Formats de nombres : recréés à chaque changement de langue (voir formats()).
  let nf0, nfC, nfP, nfI;
  const formats = () => {
    const loc = window.I18N.locale;
    nf0 = new Intl.NumberFormat(loc, { maximumFractionDigits: 0 });
    nfC = new Intl.NumberFormat(loc, { notation: "compact", maximumFractionDigits: 1 });
    nfP = new Intl.NumberFormat(loc, { minimumFractionDigits: 1, maximumFractionDigits: 1 });
    nfI = new Intl.NumberFormat(loc, { maximumFractionDigits: 0 });
  };
  formats();
  const tnd = (v) => `${nf0.format(v)} TND`;
  const SP = () => (lang() === "fr" ? " %" : "%"); // espace avant % en français seulement
  const pct = (v) => `${nfI.format(v * 100)}${SP()}`;
  const fdate = (iso) => new Date(iso + "T00:00:00").toLocaleDateString(window.I18N.locale);
  const MOIS = ["Janvier", "Février", "Mars", "Avril", "Mai", "Juin", "Juillet", "Août", "Septembre", "Octobre", "Novembre", "Décembre"];
  const ABR_FR = ["Janv", "Févr", "Mars", "Avr", "Mai", "Juin", "Juil", "Août", "Sept", "Oct", "Nov", "Déc"];
  const ABR_EN = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  // L'API renvoie les noms de mois dans la langue demandée : on retrouve l'indice dans les deux.
  const MOIS_EN = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
  const abrMois = (nom) => {
    let i = MOIS.indexOf(nom); if (i < 0) i = MOIS_EN.indexOf(nom);
    return i < 0 ? String(nom).slice(0, 4) : (lang() === "en" ? ABR_EN : ABR_FR)[i];
  };
  const ventes = (n) => tr(n > 1 ? "{n} ventes" : "{n} vente", { n: nf0.format(n) });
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
      msg.textContent = tr("Aucune donnée pour ces filtres");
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
      btn.textContent = tr(on ? "Graphique" : "Tableau");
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
    url.searchParams.set("lang", lang());
    const headers = {};
    if (getKey()) headers["X-API-Key"] = getKey();
    const r = await fetch(url, { headers });
    if (r.status === 401) {
      const k = window.prompt(tr("Cette API exige une clé (X-API-Key) :"));
      if (k) { try { sessionStorage.setItem("api_key", k); } catch { /* ignoré */ } return request(path, params); }
      throw new Error(tr("Clé d'API requise"));
    }
    if (!r.ok) throw Object.assign(new Error(tr("{path} : erreur {status}", { path, status: r.status })), { status: r.status });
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
      [tr("Chiffre d'affaires"), nf0.format(k.ca_total), "TND", tr("Montant net des remises")],
      [tr("Nombre de ventes"), nf0.format(k.nb_ventes), "", tr("Lignes de vente")],
      [tr("Panier moyen"), nf0.format(k.panier_moyen), "TND", tr("CA / nombre de ventes")],
      [tr("Clients actifs"), nf0.format(k.clients_actifs), "", tr("Clients distincts")],
      [tr("Remises accordées"), nf0.format(k.remises_accordees), "TND",
        brut ? tr("{p} du CA brut", { p: pct(k.remises_accordees / brut) }) : "—"],
    ];
    document.getElementById("kpis").innerHTML = items.map(([l, v, u, n]) =>
      `<div class="kpi"><div class="lbl">${esc(l)}</div><div class="val">${v}<span class="unit">${u}</span></div><div class="note">${esc(n)}</div></div>`
    ).join("");
  }

  const card = (id) => document.getElementById(id);
  const cv = (id) => card(id).querySelector("canvas");

  function renderMois(rows) {
    const c = card("c-mois"); showEmpty(c, !rows.length);
    setTable("c-mois", [tr("Mois"), tr("CA (TND)"), tr("Ventes")], rows.map((r) => [r.nom_mois, nf0.format(r.ca), r.nb_ventes]));
    const ctx = cv("c-mois").getContext("2d");
    const g = ctx.createLinearGradient(0, 0, 0, 300);
    g.addColorStop(0, "rgba(51,140,237,.45)"); g.addColorStop(1, "rgba(51,140,237,0)");
    draw("mois", cv("c-mois"), {
      type: "line",
      data: { labels: rows.map((r) => abrMois(r.nom_mois)), datasets: [{
        data: rows.map((r) => r.ca), borderColor: C.s[0], backgroundColor: g, fill: true,
        tension: .35, borderWidth: 2, pointRadius: 3, pointHoverRadius: 6,
        pointBackgroundColor: C.s[0], pointBorderColor: C.card, pointBorderWidth: 2 }] },
      options: {
        interaction: { mode: "index", intersect: false },
        scales: { x: axisX(), y: axisY() },
        plugins: { tooltip: { callbacks: {
          title: (i) => rows[i[0].dataIndex].nom_mois,
          label: (i) => `${tnd(i.parsed.y)} · ${ventes(rows[i.dataIndex].nb_ventes)}` } } },
      },
    });
  }

  function renderAnnee(rows) {
    const c = card("c-annee"); showEmpty(c, !rows.length);
    setTable("c-annee", [tr("Année"), tr("CA (TND)"), tr("Ventes")], rows.map((r) => [r.annee, nf0.format(r.ca), r.nb_ventes]));
    draw("annee", cv("c-annee"), {
      type: "bar",
      data: { labels: rows.map((r) => r.annee), datasets: [{
        data: rows.map((r) => r.ca), backgroundColor: C.s[0], borderRadius: { topLeft: 4, topRight: 4 },
        maxBarThickness: 40, hoverBackgroundColor: "#6aabf1" }] },
      options: { scales: { x: axisX(), y: axisY() },
        plugins: { tooltip: { callbacks: { label: (i) => `${tnd(i.parsed.y)} · ${ventes(rows[i.dataIndex].nb_ventes)}` } } } },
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
    setTable("c-magasin", [tr("Magasin"), tr("CA (TND)"), tr("Ventes")], rows.map((r) => [r.nom_magasin, nf0.format(r.ca), r.nb_ventes]));
    hbar("magasin", "c-magasin", rows.map((r) => r.nom_magasin), rows.map((r) => r.ca), rows.map((r) => ventes(r.nb_ventes)));
  }

  function renderCategorie(rows) {
    const c = card("c-categorie"); showEmpty(c, !rows.length);
    const byCat = new Map();
    rows.forEach((r) => byCat.set(r.categorie, (byCat.get(r.categorie) || 0) + r.ca));
    const cats = [...byCat].sort((a, b) => b[1] - a[1]);
    const total = cats.reduce((s, [, v]) => s + v, 0);
    setTable("c-categorie", [tr("Catégorie"), tr("CA (TND)"), tr("Part")], cats.map(([n, v]) => [n, nf0.format(v), pct(v / total)]));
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
    setTable("c-sous", [tr("Sous-catégorie"), tr("Catégorie"), tr("CA (TND)")], top.map((r) => [r.sous_categorie ?? "—", r.categorie, nf0.format(r.ca)]));
    hbar("sous", "c-sous", top.map((r) => r.sous_categorie ?? "—"), top.map((r) => r.ca), top.map((r) => r.categorie));
  }

  function renderClients(rows) {
    const c = card("c-clients"); showEmpty(c, !rows.length);
    setTable("c-clients", [tr("Client"), tr("CA (TND)"), tr("Ventes")], rows.map((r) => [r.nom_client, nf0.format(r.ca), r.nb_ventes]));
    hbar("clients", "c-clients", rows.map((r) => r.nom_client), rows.map((r) => r.ca), rows.map((r) => ventes(r.nb_ventes)));
  }

  function renderRemises(rows) {
    const c = card("c-remises");
    setTable("c-remises", [tr("Remise"), tr("Ventes"), tr("CA (TND)"), tr("Panier moyen")],
      rows.map((r) => [pct(r.remise), r.nb_ventes, nf0.format(r.ca), nf0.format(r.panier_moyen)]));
    const labels = rows.map((r) => pct(r.remise));
    const bar = (key, id, vals, fmt) => draw(key, document.getElementById(id), {
      type: "bar",
      data: { labels, datasets: [{ data: vals, backgroundColor: C.s[0], hoverBackgroundColor: "#6aabf1",
        borderRadius: { topLeft: 4, topRight: 4 }, maxBarThickness: 46 }] },
      options: { scales: { x: axisX(), y: axisY({ ticks: { maxTicksLimit: 4, callback: (v) => nfC.format(v) } }) },
        plugins: { tooltip: { callbacks: {
          title: (i) => tr("Remise de {r}", { r: labels[i[0].dataIndex] }),
          label: (i) => [fmt(i.parsed.y), ventes(rows[i.dataIndex].nb_ventes)] } } } },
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
    MOIS.forEach((m, i) => mois.add(new Option(tr(m), i + 1)));
  }

  function tile(label, value, unit, note, cls = "", extra = "") {
    return `<div class="kpi ${cls}"><div class="lbl">${esc(label)}</div><div class="val">${value}<span class="unit">${unit}</span></div>${extra}<div class="note">${note}</div></div>`;
  }

  function deltaTile(label, v) {
    const p = v.variation_pct;
    const dir = p === null || p === 0 ? "flat" : p > 0 ? "up" : "down";
    const glyph = { up: "▲", down: "▼", flat: "–" }[dir];
    const word = tr({ up: "hausse", down: "baisse", flat: "stable" }[dir]);
    const val = p === null ? tr("n/d") : `${signed(p, nfP.format)}<span class="unit">%</span>`;
    const nom = v.periode ?? v.libelle;
    const note = p === null
      ? tr("Aucune vente : {nom}", { nom: esc(nom) })
      : tr("{nom} : {ca} · écart {ecart} TND", { nom: esc(nom), ca: tnd(v.ca), ecart: signed(v.ecart, nf0.format) });
    return tile(label, `<span class="glyph" aria-hidden="true">${glyph}</span><span class="sr">${word} </span>${val}`, "", note, dir);
  }

  function renderPerf(p) {
    const grid = document.getElementById("perfGrid"), notes = document.getElementById("perfNotes");
    const f = filters(), input = perfForm.elements.objectif;
    if (!p) {
      notes.innerHTML = "";
      grid.innerHTML = `<div class="empty-line" style="grid-column:1/-1">${esc(tr("Aucune vente pour cette sélection"))}</div>`;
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
      msgs.push(tr("Mois partiel : les données s'arrêtent le {d}. Les comparaisons avec des mois entiers sont à interpréter avec prudence.", { d: fdate(p.donnees_jusqu_au) }));
    }
    if ((f.categorie || f.id_magasin) && storedObjectif() === null) {
      msgs.push(tr("L'objectif affiché est l'objectif global : adaptez-le à la sélection (catégorie ou magasin) pour un taux pertinent."));
    }
    notes.innerHTML = msgs.map((m) => `<p>${esc(m)}</p>`).join("");

    const atteint = p.ecart_objectif >= 0;
    const taux = p.taux_realisation_pct;
    const bar = taux === null ? "" :
      `<div class="bar" role="progressbar" aria-label="${esc(tr("Taux de réalisation"))}" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${Math.min(taux, 100)}"><span style="width:${Math.min(taux, 100)}%"></span></div>`;
    grid.innerHTML = [
      tile(tr("Chiffre d'affaires du mois"), nf0.format(p.ca), "TND", `${esc(p.nom_mois)} ${p.annee} · ${ventes(p.nb_ventes)}`),
      tile(tr("Objectif mensuel"), nf0.format(p.objectif), "TND", tr("Modifiable ci-dessus")),
      tile(tr("Pourcentage de réalisation"), taux === null ? tr("n/d") : nfP.format(taux), taux === null ? "" : "%",
        taux === null ? tr("Objectif à 0") : atteint ? tr("✔ Objectif atteint") : tr("✖ Objectif non atteint"),
        taux === null ? "flat" : atteint ? "up" : "down", bar),
      tile(tr("Écart objectif / résultat"), signed(p.ecart_objectif, nf0.format), "TND",
        atteint ? tr("Au-dessus de l'objectif") : tr("Sous l'objectif"), atteint ? "up" : "down"),
      deltaTile(tr("Vs mois précédent"), p.mois_precedent),
      deltaTile(tr("Vs année précédente"), p.annee_precedente),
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
      toast(e.message || tr("Erreur de chargement"));
    }
  }

  /* ---------- Catégories les moins performantes ---------- */
  /* Liste classée avec barres : rows = [{nom, sous, valeur, extra, ratio}] */
  function renderRank(listId, rows, vide = tr("Aucune donnée pour ces filtres")) {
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
      valeur: tnd(r.ca), extra: tr("{p} % du CA", { p: nfP.format(r.part_ca_pct) }), ratio: r.ca / max,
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
  const safe = (fn) => async () => { try { await fn(); } catch (e) { toast(e.message || tr("Erreur de chargement")); } };
  const scope = () => { const f = filters(); return { categorie: f.categorie, id_magasin: f.id_magasin }; };

  let gran = "mois";
  const refreshCompar = safe(async () => {
    const d = await get("/performance/comparaison", { granularite: gran, ...scope() });
    document.getElementById("comparHint").textContent = tr("Cumul jusqu'au {d} (dernière vente), durées identiques", { d: fdate(d.date_reference) });
    const c = d.courante;
    const nom = tr({ jour: "Jour", semaine: "Semaine", mois: "Mois", annee: "Année" }[gran]);
    const labels = { jour: ["la veille", "le même jour l'an passé"], semaine: ["la semaine précédente", "la même semaine l'an passé"],
      mois: ["le mois précédent", "le même mois l'an passé"], annee: ["l'année précédente", ""] }[gran].map((x) => (x ? tr(x) : x));
    document.getElementById("comparGrid").innerHTML = [
      tile(tr("{nom} en cours", { nom }), nf0.format(c.ca), "TND", `${esc(c.libelle)} · ${ventes(c.nb_ventes)}`),
      deltaTile(tr("Vs {x}", { x: labels[0] }), d.precedente),
      ...(d.annee_precedente ? [deltaTile(tr("Vs {x}", { x: labels[1] }), d.annee_precedente)] : []),
    ].join("");
  });
  segmenteur("#c-compar .seg", "gran", (v) => { gran = v; refreshCompar(); });

  let critere = "quantite";
  const refreshProduits = safe(async () => {
    const d = await get("/produits/performance", { ...filters(), critere, limit: 10 });
    const fmt = (p) => critere === "quantite"
      ? { valeur: tr("{n} unités", { n: nf0.format(p.quantite) }), extra: tnd(p.ca) }
      : { valeur: tnd(p.ca), extra: tr("{n} unités", { n: nf0.format(p.quantite) }) };
    const ratio = (rows, p) => (critere === "quantite" ? p.quantite : p.ca) / Math.max(...rows.map((x) => (critere === "quantite" ? x.quantite : x.ca)), 1);
    const rows = (list) => list.map((p) => ({ nom: p.nom_produit, sous: `${p.categorie ?? "—"} · ${p.marque ?? "—"}`, ratio: ratio(list, p), ...fmt(p) }));
    renderRank("rankTop", rows(d.top));
    renderRank("rankFlop", rows(d.flop));
    document.getElementById("prodHint").textContent = d.produits_sans_vente
      ? tr("{a} produit(s) sans aucune vente sur {b}", { a: nf0.format(d.produits_sans_vente), b: nf0.format(d.total_produits) }) : tr("Tous les produits ont été vendus");
  });
  segmenteur("#c-prod-top .seg", "critere", (v) => { critere = v; refreshProduits(); });

  const refreshClassement = safe(async () => {
    const rows = await get("/magasins/classement", filters());
    const max = Math.max(...rows.map((m) => m.ca), 1);
    renderRank("rankMag", rows.map((m) => ({
      nom: m.nom_magasin, sous: tr("{ville} · panier moyen {pm} TND", { ville: m.ville ?? "—", pm: nf0.format(m.panier_moyen) }),
      valeur: tnd(m.ca), extra: tr("{p} % du CA", { p: nfP.format(m.part_ca_pct) }), ratio: m.ca / max,
    })));
  });

  const SEG_COULEUR = { nouveau: C.s[2], fidele: C.s[0], occasionnel: C.s[3], inactif: C.s[1] };
  let segChoisi = "inactif";
  const chargerClientsSegment = safe(async () => {
    const rows = await get(`/clients/segments/${segChoisi}`, { ...scope(), limit: 10 });
    const box = document.getElementById("segClients");
    box.innerHTML = rows.length
      ? `<table><thead><tr><th>${tr("Client")}</th><th>${tr("Ville")}</th><th class="n">${tr("Achats")}</th><th class="n">${tr("Dernier achat")}</th><th class="n">${tr("CA (TND)")}</th></tr></thead><tbody>${rows.map((r) =>
        `<tr><td>${esc(r.nom_client)}</td><td>${esc(r.ville ?? "—")}</td><td class="n">${r.nb_achats}</td><td class="n">${fdate(r.dernier_achat)}</td><td class="n">${nf0.format(r.ca)}</td></tr>`).join("")}</tbody></table>`
      : `<div class="empty-line">${esc(tr("Aucun client dans ce segment"))}</div>`;
  });
  const refreshSegments = safe(async () => {
    const d = await get("/clients/segments", scope());
    document.getElementById("segHint").textContent =
      tr("{n} clients actifs", { n: nf0.format(d.total_clients_actifs) }) + (d.clients_sans_achat != null ? tr(" · {n} sans achat", { n: nf0.format(d.clients_sans_achat) }) : "");
    const total = d.total_clients_actifs || 1;
    document.getElementById("segDist").innerHTML = d.segments.filter((s) => s.nb_clients)
      .map((s) => `<span style="width:${(s.nb_clients / total) * 100}%;background:${SEG_COULEUR[s.segment]}" title="${esc(s.libelle)} : ${s.nb_clients}"></span>`).join("");
    document.getElementById("segList").innerHTML = d.segments.map((s) =>
      `<button type="button" data-seg="${s.segment}" aria-pressed="${s.segment === segChoisi}">` +
      `<span class="chip" style="background:${SEG_COULEUR[s.segment]}"></span>` +
      `<span>${esc(s.libelle)}<small>${esc(s.definition)}</small></span>` +
      `<span class="n">${nf0.format(s.nb_clients)} · ${nfP.format(s.part_pct)}${SP()}</span>` +
      `<span class="p">${tr("{p} % du CA", { p: nfP.format(s.part_ca_pct) })}</span></button>`).join("");
    document.querySelectorAll("#segList button").forEach((b) => b.addEventListener("click", () => {
      segChoisi = b.dataset.seg;
      document.querySelectorAll("#segList button").forEach((x) => x.setAttribute("aria-pressed", x === b));
      chargerClientsSegment();
    }));
    await chargerClientsSegment();
  });

  /* ---------- Exports PDF / Excel ---------- */
  async function exportFile(kind, btn, commentaire = "") {
    const p = { ...filters() };
    if (commentaire) p.commentaire = commentaire;
    if (perf.resp) { p.annee = perf.resp.annee; p.mois = perf.resp.mois; p.objectif = perf.resp.objectif; }
    else if (storedObjectif() !== null) p.objectif = storedObjectif();
    const label = btn.textContent;
    btn.disabled = true; btn.textContent = tr("Export en cours…");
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
      toast(e.message || tr("Échec de l'export"));
    } finally {
      btn.disabled = false; btn.textContent = label;
    }
  }
  /* Le PDF propose d'ajouter un commentaire (affiché dans une boîte du rapport) */
  const dlg = document.getElementById("pdfDlg");
  const dlgForm = document.getElementById("pdfForm");
  let dlgBtn = null;
  document.querySelectorAll("[data-export]").forEach((b) =>
    b.addEventListener("click", () => {
      if (b.dataset.export === "pdf" && dlg.showModal) { dlgBtn = b; dlg.showModal(); dlgForm.elements.commentaire.focus(); }
      else exportFile(b.dataset.export, b);
    })
  );
  dlgForm.addEventListener("submit", (e) => {
    e.preventDefault();
    const texte = dlgForm.elements.commentaire.value.trim();
    dlg.close();
    exportFile("pdf", dlgBtn, texte);
  });
  document.getElementById("pdfCancel").addEventListener("click", () => dlg.close());


  /* ---------- Lot 2 : alertes, prévisions, actualisation automatique ---------- */
  /* Icônes vectorielles (stroke = currentColor) ; le niveau reste écrit en toutes lettres */
  const SVG = (d) => `<svg class="ico" viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">${d}</svg>`;
  const ICONES = {
    critique: SVG('<circle cx="12" cy="12" r="9"/><path d="M15 9l-6 6M9 9l6 6"/>'),
    erreur: SVG('<circle cx="12" cy="12" r="9"/><path d="M15 9l-6 6M9 9l6 6"/>'),
    attention: SVG('<path d="M12 3.5l9.5 16.5h-19z"/><path d="M12 10v4.5M12 17.2v.01"/>'),
    avertissement: SVG('<path d="M12 3.5l9.5 16.5h-19z"/><path d="M12 10v4.5M12 17.2v.01"/>'),
    info: SVG('<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 7.8v.01"/>'),
    ok: SVG('<circle cx="12" cy="12" r="9"/><path d="M8 12.5l2.7 2.7L16 9.5"/>'),
  };
  const lib = (niv, texte) => `${ICONES[niv]}<span>${texte}</span>`;
  const niveaux = () => ({ critique: lib("critique", tr("Critique")), attention: lib("attention", tr("Attention")), info: lib("info", tr("Information")), ok: lib("ok", tr("Tout va bien")) });
  const refreshAlertes = safe(async () => {
    const list = document.getElementById("alList"), hint = document.getElementById("alHint");
    let d;
    try { d = await get("/alertes", { ...scope(), objectif: perfForm.elements.objectif.value }); }
    catch (e) {
      if (e.status === 404) { hint.textContent = ""; list.innerHTML = `<li class="info"><span class="niv">${niveaux().info}</span><span class="titre">${esc(tr("Aucune vente pour cette sélection"))}</span></li>`; return; }
      throw e;
    }
    const c = d.comptes;
    hint.textContent = tr("{p} · {c} critique(s), {a} à surveiller", { p: d.periode, c: c.critique, a: c.attention });
    const badge = document.getElementById("alBadge"), nb = c.critique + c.attention;
    badge.textContent = nb; badge.hidden = !nb;
    badge.className = "badge " + (c.critique ? "critique" : "attention");
    badge.setAttribute("aria-label", tr("{n} alerte(s) à traiter", { n: nb }));
    const NV = niveaux();
    const items = d.alertes.length ? d.alertes : [{ niveau: "ok", titre: tr("Aucune alerte"), detail: tr("Rien à signaler pour {p}.", { p: d.periode }) }];
    list.innerHTML = items.map((a) =>
      `<li class="${a.niveau}"><span class="niv">${NV[a.niveau]}</span><span class="titre">${esc(a.titre)}</span>` +
      `<span class="detail">${esc(a.detail)}</span></li>`).join("");
  });



  /* Afficher / masquer la liste des alertes (choix mémorisé) */
  const alToggle = document.getElementById("alToggle"), alListe = document.getElementById("alList");
  function reglerAlertes(visible, memoriser = true) {
    alListe.hidden = !visible;
    alToggle.setAttribute("aria-expanded", String(visible));
    document.getElementById("alToggleTxt").textContent = tr(visible ? "Masquer" : "Afficher");
    if (memoriser) { try { localStorage.setItem("alertes_visibles", visible ? "1" : "0"); } catch { /* ignoré */ } }
  }
  alToggle.addEventListener("click", () => reglerAlertes(alListe.hidden));
  try { if (localStorage.getItem("alertes_visibles") === "0") reglerAlertes(false, false); } catch { /* ignoré */ }

  const nivQ = () => ({ erreur: lib("erreur", tr("Erreur")), avertissement: lib("avertissement", tr("Avertissement")), ok: lib("ok", tr("Conforme")) });
  const refreshQualite = safe(async () => {
    const d = await get("/qualite");
    const NIV_Q = nivQ();
    document.getElementById("qualHint").textContent =
      tr("{n} contrôles · {ok} conformes · score {s} % · {e} erreur(s), {a} avertissement(s)", { n: d.nb_controles, ok: d.nb_reussis, s: nfP.format(d.score_pct), e: d.comptes.erreur, a: d.comptes.avertissement });
    const ligne = (c) => {
      const det = Object.keys(c.detail).length ? " · " + Object.entries(c.detail).map(([k, v]) => `${k} : ${nf0.format(v)}`).join(", ") : "";
      const ex = c.exemples.length ? tr("Exemples : {x}", { x: c.exemples.join(", ") }) : "";
      return `<li class="${c.severite}"><span class="niv">${NIV_Q[c.severite]}</span><span class="titre">${esc(c.libelle)}</span>` +
        `<span class="detail">${esc(tr("{a} anomalie(s) sur {n} ({p} %)", { a: nf0.format(c.nb_anomalies), n: nf0.format(c.nb_controles), p: nfP.format(c.nb_controles ? (c.nb_anomalies / c.nb_controles) * 100 : 0) }))}${esc(det)}</span>` +
        (ex ? `<span class="ex">${esc(ex)}</span>` : "") + "</li>";
    };
    const pb = d.controles.filter((c) => c.severite !== "ok").sort((a, b) => (a.severite === "erreur" ? 0 : 1) - (b.severite === "erreur" ? 0 : 1));
    const ok = d.controles.filter((c) => c.severite === "ok");
    document.getElementById("qualList").innerHTML = pb.length ? pb.map(ligne).join("")
      : `<li class="ok"><span class="niv">${NIV_Q.ok}</span><span class="titre">${esc(tr("Aucune anomalie détectée"))}</span></li>`;
    const det = document.getElementById("qualOk");
    det.hidden = !ok.length;
    det.querySelector("summary").textContent = tr("{n} contrôle(s) conforme(s)", { n: ok.length });
    document.getElementById("qualOkList").innerHTML = ok.map((c) =>
      `<li class="ok"><span class="niv">${NIV_Q.ok}</span><span class="titre">${esc(c.libelle)}</span></li>`).join("");
  });

  let horizon = 6;
  const MOIS_ABR = () => (lang() === "en" ? ABR_EN : ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]);
  const refreshPrev = safe(async () => {
    const c = card("c-prev"), notes = document.getElementById("prevNotes");
    let d;
    try { d = await get("/previsions", { ...scope(), horizon }); }
    catch (e) {
      if (e.status !== 422) throw e;
      showEmpty(c, true); notes.innerHTML = ""; charts.prev?.destroy();
      document.getElementById("prevHint").textContent = tr("Historique insuffisant pour cette sélection");
      return;
    }
    showEmpty(c, false);
    const t = d.tendance, sens = tr({ hausse: "▲ hausse", baisse: "▼ baisse", stable: "= stable" }[t.sens]);
    document.getElementById("prevHint").textContent = tr("Modèle : {m} · {n} mois d'historique", { m: d.modele_libelle, n: d.mois_historique });
    const fiab = d.erreur_moyenne_pct == null ? tr("non évaluable") : tr("{f} (erreur moyenne {e} %)", { f: d.fiabilite_libelle, e: nfP.format(d.erreur_moyenne_pct) });
    notes.innerHTML =
      `<p>${esc(tr("Tendance : {sens}, {v} % par an · fiabilité {fiab} · intervalle {i}.", { sens, v: signed(t.variation_annuelle_pct, nfP.format), fiab, i: d.intervalle }))}</p>` +
      (d.fiabilite === "faible" ? `<p>${esc(tr("Fiabilité faible : les ventes de cette sélection sont trop irrégulières, lisez la prévision comme un ordre de grandeur."))}</p>` : "") +
      `<p>${esc(d.avertissement)}</p>`;
    const h = d.historique.slice(-24), p = d.previsions;
    const abr = (x) => `${MOIS_ABR()[x.mois - 1]} ${String(x.annee).slice(2)}`;
    const labels = [...h, ...p].map(abr);
    const pad = (n) => Array(n).fill(null);
    const dernier = h[h.length - 1].ca;
    draw("prev", cv("c-prev"), {
      type: "line",
      data: { labels, datasets: [
        { label: tr("Historique"), data: [...h.map((x) => x.ca), ...pad(p.length)], borderColor: C.s[0], borderWidth: 2, tension: .3, pointRadius: 2 },
        { label: tr("Prévision"), data: [...pad(h.length - 1), dernier, ...p.map((x) => x.ca)], borderColor: C.s[1], borderDash: [6, 4], borderWidth: 2, tension: .3, pointRadius: 3, pointBackgroundColor: C.s[1] },
        { label: tr("Borne basse"), data: [...pad(h.length - 1), dernier, ...p.map((x) => x.bas)], borderColor: "transparent", pointRadius: 0, tension: .3 },
        { label: tr("Intervalle 80 %"), data: [...pad(h.length - 1), dernier, ...p.map((x) => x.haut)], borderColor: "transparent", backgroundColor: "rgba(231,102,36,.10)", fill: "-1", pointRadius: 0, tension: .3 },
      ] },
      options: {
        interaction: { mode: "index", intersect: false },
        scales: { x: axisX({ ticks: { maxRotation: 0, autoSkip: true, maxTicksLimit: 12 } }), y: axisY() },
        plugins: {
          legend: { display: true, labels: { filter: (i) => i.text !== tr("Borne basse"), usePointStyle: true, boxWidth: 8 } },
          tooltip: { callbacks: { label: (i) => (i.parsed.y == null ? null : `${i.dataset.label} : ${tnd(i.parsed.y)}`) } },
        },
      },
    });
  });
  segmenteur("#c-prev .seg", "horizon", (v) => { horizon = Number(v); refreshPrev(); });

  /* Actualisation automatique : ne recharge que si les données ont changé */
  const autoSel = document.getElementById("autoSel"), autoInfo = document.getElementById("autoInfo");
  let autoTimer = null, empreinte = null;
  const heure = () => new Date().toLocaleTimeString(window.I18N.locale);
  const stockerAuto = (v) => { try { localStorage.setItem("auto_refresh", v); } catch { /* ignoré */ } };
  async function verifier(forcer = false) {
    if (document.hidden && !forcer) return;
    try {
      const m = await get("/meta");
      const change = empreinte !== null && m.empreinte !== empreinte;
      empreinte = m.empreinte;
      if (change || forcer) { await refresh(); autoInfo.textContent = tr("Mis à jour à {h}", { h: heure() }); }
      else autoInfo.textContent = tr("Vérifié à {h} · aucune nouveauté", { h: heure() });
    } catch { autoInfo.textContent = tr("Échec à {h}", { h: heure() }); }
  }
  function planifier() {
    clearInterval(autoTimer);
    const s = Number(autoSel.value);
    if (s > 0) autoTimer = setInterval(() => verifier(false), s * 1000);
  }
  autoSel.addEventListener("change", () => { stockerAuto(autoSel.value); planifier(); });
  document.getElementById("autoNow").addEventListener("click", () => verifier(true));
  document.addEventListener("visibilitychange", () => { if (!document.hidden && Number(autoSel.value) > 0) verifier(false); });
  try { const v = localStorage.getItem("auto_refresh"); if (v && [...autoSel.options].some((o) => o.value === v)) autoSel.value = v; } catch { /* ignoré */ }
  planifier();

  let ticket = 0;
  async function refresh() {
    const mine = ++ticket, f = filters();
    refreshPerf(); refreshCompar(); refreshProduits(); refreshClassement(); refreshSegments(); refreshAlertes(); refreshPrev(); refreshQualite();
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
      toast(e.message || tr("Erreur de chargement"));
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
      refreshPerf(); refreshAlertes();
    }, 400);
  });

  /* Bascule FR / EN : traduit la page, refait les listes à noms de mois, recharge les données. */
  function majLangue(recharger) {
    formats();
    window.I18N.appliquer();
    document.querySelectorAll(".lang button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.lang === lang()));
    [...perfForm.elements.mois.options].forEach((o, i) => { o.textContent = tr(MOIS[i]); });
    document.querySelectorAll(".card .tb").forEach((b) => { b.textContent = tr(b.closest(".card").classList.contains("show-table") ? "Graphique" : "Tableau"); });
    reglerAlertes(!alListe.hidden, false);
    if (recharger) refresh();
  }
  document.querySelectorAll(".lang button").forEach((b) => b.addEventListener("click", () => {
    if (b.dataset.lang === lang()) return;
    window.I18N.definir(b.dataset.lang);
    majLangue(true);
  }));

  status();
  Promise.all([initFilters(), get("/ventes/par-annee")])
    .then(([, annees]) => { initPerfControls(annees.map((a) => a.annee)); majLangue(false); return refresh(); })
    .then(() => get("/meta")).then((m) => { empreinte = m.empreinte; autoInfo.textContent = tr("Chargé à {h}", { h: heure() }); })
    .catch((e) => toast(e.message));
})();
