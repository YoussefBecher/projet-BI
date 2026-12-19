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

  async function get(path, params = {}) {
    const url = new URL(API + path, location.origin);
    Object.entries(params).forEach(([k, v]) => v !== "" && v != null && url.searchParams.set(k, v));
    const headers = {};
    if (getKey()) headers["X-API-Key"] = getKey();
    const r = await fetch(url, { headers });
    if (r.status === 401) {
      const k = window.prompt("Cette API exige une clé (X-API-Key) :");
      if (k) { try { sessionStorage.setItem("api_key", k); } catch { /* ignoré */ } return get(path, params); }
      throw new Error("Clé d'API requise");
    }
    if (!r.ok) throw new Error(`${path} : erreur ${r.status}`);
    return r.json();
  }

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

  let ticket = 0;
  async function refresh() {
    const mine = ++ticket, f = filters();
    try {
      const [k, mois, annee, mag, cat, cli, rem] = await Promise.all([
        get("/kpis", f), get("/ventes/par-mois", f), get("/ventes/par-annee", f),
        get("/ventes/par-magasin", f), get("/ventes/par-categorie", f),
        get("/clients/top", { ...f, limit: 10 }), get("/remises/impact", f),
      ]);
      if (mine !== ticket) return; // une requête plus récente a pris le relais
      renderKpis(k); renderMois(mois); renderAnnee(annee); renderMagasin(mag);
      renderCategorie(cat); renderSous(cat); renderClients(cli); renderRemises(rem);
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
  form.addEventListener("reset", () => setTimeout(refresh, 0));

  status();
  initFilters().then(refresh).catch((e) => toast(e.message));
})();
