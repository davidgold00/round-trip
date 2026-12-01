/* Round-Trip AI dashboard. Vanilla JS plus D3, both vendored locally.
 * Every figure carries a "show sources" affordance that resolves to the ledger
 * rows that produced it. */
(function () {
"use strict";

const S = { ledger: null, metrics: null, stress: null, news: null, history: null };
const tip = document.getElementById("tip");
const css = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
const FAM_VAR = { ownership: "--series-1", credit: "--series-2", demand: "--series-3" };

/* ---------- formatting ---------- */
function usd(x) {
  if (x === null || x === undefined || isNaN(x)) return "n/a";
  const a = Math.abs(x);
  if (a === 0) return "$0";
  for (const [c, s] of [[1e12, "T"], [1e9, "B"], [1e6, "M"], [1e3, "K"]]) {
    if (a >= c) return "$" + (x / c).toFixed(a >= 1e12 ? 2 : 1) + s;
  }
  return "$" + Math.round(x).toLocaleString();
}
const pct = (x, d) => (x === null || x === undefined || isNaN(x))
  ? "n/a" : (100 * x).toFixed(d === undefined ? 1 : d) + "%";
const esc = (s) => String(s === null || s === undefined ? "" : s)
  .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
  .replace(/"/g, "&quot;");

/* ---------- tooltip ---------- */
function showTip(html, ev) {
  tip.innerHTML = html;
  tip.classList.add("on");
  const r = tip.getBoundingClientRect();
  let x = ev.clientX + 14, y = ev.clientY + 14;
  if (x + r.width > innerWidth - 8) x = ev.clientX - r.width - 14;
  if (y + r.height > innerHeight - 8) y = ev.clientY - r.height - 14;
  tip.style.left = Math.max(8, x) + "px";
  tip.style.top = Math.max(8, y) + "px";
}
const hideTip = () => tip.classList.remove("on");
function hoverable(sel, html) {
  sel.on("mousemove", (ev, d) => showTip(html(d), ev))
     .on("mouseleave", hideTip)
     .on("focus", function (ev, d) { showTip(html(d), { clientX: this.getBoundingClientRect().left,
       clientY: this.getBoundingClientRect().top }); })
     .on("blur", hideTip);
}

/* ---------- source affordance ---------- */
function edgeLine(e) {
  const amt = e.amount_undisclosed ? "<em>no disclosed amount</em>"
    : (e.low === e.high ? usd(e.high) : usd(e.low) + " to " + usd(e.high));
  return `<li><strong>${esc(e.source)} &rarr; ${esc(e.target)}</strong>
    <span class="mono">${esc(e.edge_type)}</span> &middot; ${amt} &middot;
    <span class="pill ${e.conditional ? "cond" : "def"}">${esc(e.status)}</span>
    <span class="tier ${e.tier}">${e.tier}</span>
    <br><span class="note">as of ${esc(e.as_of)}${e.accession ? " &middot; " + esc(e.accession) : ""}
    &middot; <a href="${esc(e.url)}" target="_blank" rel="noopener">source</a></span>
    <div class="q" style="color:var(--text-secondary);font-style:italic">&ldquo;${esc(e.quote)}&rdquo;</div></li>`;
}
function sourceList(edges, intro) {
  if (!edges.length) return `<p class="note">${esc(intro || "No ledger rows.")}</p>`;
  return (intro ? `<p class="note">${esc(intro)}</p>` : "") +
    `<ul class="tight">${edges.map(edgeLine).join("")}</ul>`;
}

/* ---------- small chart helpers ---------- */
function svgRoot(sel, height) {
  const el = d3.select(sel);
  el.selectAll("*").remove();
  const w = Math.max(280, el.node().clientWidth || 520);
  const svg = el.append("svg").attr("viewBox", `0 0 ${w} ${height}`)
    .attr("preserveAspectRatio", "xMinYMin meet");
  return { svg, w, h: height };
}
function xGrid(svg, x, m, h, fmt) {
  const g = svg.append("g");
  x.ticks(5).forEach(t => {
    g.append("line").attr("class", "gridline")
      .attr("x1", x(t)).attr("x2", x(t)).attr("y1", m.top).attr("y2", h - m.bottom);
    g.append("text").attr("class", "axislabel").attr("x", x(t)).attr("y", h - m.bottom + 13)
      .attr("text-anchor", "middle").text(fmt ? fmt(t) : t);
  });
  svg.append("line").attr("class", "baseline")
    .attr("x1", x(x.domain()[0])).attr("x2", x(x.domain()[0]))
    .attr("y1", m.top).attr("y2", h - m.bottom);
}

/* ================= HEADLINE ================= */
const byId = id => document.getElementById(id);
const billions = value => Number(value / 1e9).toLocaleString("en-US", {
  style: "currency", currency: "USD", minimumFractionDigits: 2, maximumFractionDigits: 2
}) + "B";
const pairName = p => p.seller + "–" + p.buyer;
const pairKey = p => (p.seller + "-" + p.buyer).toLowerCase().replaceAll(" ", "-");
const pairHref = p => "#deal/" + pairKey(p);
const edgeHref = e => "#ledger/" + encodeURIComponent(e.edge_id);
const readable = s => String(s || "").replaceAll("_", " ");
const amount = e => e.amount_undisclosed ? "Amount undisclosed" :
  e.low === e.high ? billions(e.high) : billions(e.low) + "–" + billions(e.high);

function sourceName(e) {
  if (e.accession) {
    const issuer = S.ledger.nodes.find(n => n.cik && e.url.includes("/" + Number(n.cik) + "/"));
    const filing = e.url.includes("8k") ? "Form 8-K" : e.url.includes("323660") ? "Form 10-K" :
      /\/(?:amzn|msft|nvda|crwv)-/.test(e.url) ? "Form 10-Q" : "SEC filing";
    return [issuer?.node, filing, e.disclosed_date].filter(Boolean).join(" · ");
  }
  const host = new URL(e.url).hostname;
  const issuer = host.includes("openai") ? "OpenAI" : host.includes("anthropic") ? "Anthropic" :
    host.includes("amazon") ? "Amazon" : host.includes("softbank") ? "SoftBank" :
    host.includes("nvidia") ? "Nvidia" : host;
  return issuer + " disclosure · " + e.disclosed_date;
}

function renderHeadline() {
  const m = S.metrics;
  const central = m.ecosystem.CENTRAL;
  const covered = m.coverage.named_share_weighted;
  const sellers = m.suppliers.filter(s => s.attributed_usd > 0)
    .sort((a, b) => b.attributed_usd - a.attributed_usd);
  const featured = m.pairs[0];
  if (sellers.length === 2) {
    const names = sellers.map(s => s.supplier).sort((a, b) => b.localeCompare(a));
    byId("heroTitle").textContent = names.join(" and ") + " drive the measured supplier-financing exposure";
  }
  byId("heroAsOf").textContent = "Research cutoff · " + m.as_of;
  byId("heroCaveat").textContent =
    pct(m.coverage.unattributable_weighted, 1) + " of tracked backlog could not be assigned to a named buyer by this model.";
  byId("sellerRanking").innerHTML = sellers.map(seller => {
    const parts = m.pairs.filter(p => p.seller === seller.supplier);
    return `<div class="ranking-row">
      <strong>${esc(seller.supplier)}</strong>
      <div class="ranking-data">
        <div class="rank-track" aria-hidden="true">${parts.map((part, index) =>
          `<span class="rank-segment rank-${index % 2}" style="width:${100 * part.attributed_usd / sellers[0].attributed_usd}%"></span>`).join("")}</div>
        <div class="rank-parts">${parts.map((part, index) => `<a href="${pairHref(part)}">
          <span class="rank-key rank-${index % 2}" aria-hidden="true"></span>${esc(part.buyer)} ${billions(part.attributed_usd)}</a>`).join("")}</div>
      </div>
      <strong class="ranking-amount">${billions(seller.attributed_usd)}</strong>
    </div>`;
  }).join("");
  byId("headlineCoverage").innerHTML = `<div class="coverage-track" aria-hidden="true"><span style="width:${100 * covered}%"></span></div>
    <div class="coverage-labels"><span><strong>${pct(covered, 1)}</strong> Assigned to named buyers</span>
    <span><strong>${pct(m.coverage.unattributable_weighted, 1)}</strong> Unassigned</span></div>`;
  byId("heroSentence").innerHTML = `<strong>${billions(central.backlog_at_risk)} attributed backlog</strong>
    <span>${pct(central.rte, 2)} of ${billions(central.backlog_total)} tracked across ${m.suppliers.length} suppliers</span>`;
  if (featured) {
    byId("featuredDeal").textContent = "Trace the " + pairName(featured) + " deal";
    byId("featuredDeal").href = pairHref(featured);
  }
  const readings = [
    ["Direct funding", "LOWER", "Low-weight purchases matched to low-weight direct funding, capped at the purchase amount."],
    ["Proportional attribution", "CENTRAL", "Midpoint amounts weighted by status. Purchase dollars are multiplied by the supplier’s share of the buyer’s documented funding."],
    ["Funding-linked demand", "UPPER", "High-weight purchases counted in full when a funding link qualifies, including links with undisclosed amounts."],
  ];
  byId("assumptionReadings").innerHTML = readings.map(([name, key, description]) => {
    const result = m.ecosystem[key];
    return `<div class="reading"><strong>${name}</strong><span class="reading-value">${billions(result.backlog_at_risk)} · ${pct(result.rte, 2)}</span>
      <span class="note denom">${billions(result.backlog_total)} denominator</span><p>${description}</p></div>`;
  }).join("");
  renderCannotSee();
}

function dealSourceRow(e) {
  return `<li><div class="deal-source-title"><strong>${esc(e.amount_reading || readable(e.edge_type))}</strong>
    <a href="${edgeHref(e)}">Ledger details</a></div>
    <div>${amount(e)} disclosed · ${pct(e.status_weight, 0)} weight · <strong>${billions(e.weighted_central)} modeled</strong></div>
    <p class="note">${esc(e.source_section)}${e.effective_date ? " · Effective by " + esc(e.effective_date) : ""} · ${esc(readable(e.status))}</p>
    ${e.notes ? `<p>${esc(e.notes)}</p>` : ""}
    <a href="${esc(e.url)}" target="_blank" rel="noopener">${esc(sourceName(e))}</a></li>`;
}

function renderDeal(key) {
  const pairs = S.metrics.pairs;
  const pair = pairs.find(p => pairKey(p) === key) || pairs[0];
  if (!pair) {
    byId("dealTrace").textContent = "No quantified deal is available for this research cutoff.";
    return;
  }
  byId("dealSelector").innerHTML = pairs.map(p => `<a class="btn"
    href="${pairHref(p)}" ${p === pair ? 'aria-current="page"' : ""}>${esc(pairName(p))}</a>`).join("");
  const selected = ids => ids.map(id => S.ledger.edges.find(e => e.edge_id === id)).filter(Boolean);
  const funding = selected(pair.funding_ids);
  const purchases = selected(pair.purchase_ids);
  const directShare = pair.funding_from_seller / pair.funding_total;
  byId("dealTrace").innerHTML = `<h1>${esc(pairName(pair))}</h1>
    <p class="lede">Disclosures through ${esc(S.metrics.as_of)}. Amounts below are in US dollars.</p>
    <div class="deal-equation" aria-label="Attribution calculation">
      <div><span>Weighted purchase used</span><strong>${billions(pair.backlog_used)}</strong></div>
      <span aria-hidden="true">×</span>
      <div><span>Modeled funding share</span><strong>${pct(pair.provenance, 2)}</strong></div>
      <span aria-hidden="true">=</span>
      <div><span>Attributed backlog</span><strong>${billions(pair.attributed_usd)}</strong></div>
    </div>
    <p class="note">${billions(pair.funding_from_seller)} in weighted funding from ${esc(pair.seller)} ÷ ${billions(pair.funding_total)} in weighted documented funding for ${esc(pair.buyer)} = ${pct(directShare, 2)} direct share.
      ${Math.abs(directShare - pair.provenance) > 1e-10 ? "Indirect paths also enter the modeled funding share." : "The direct share explains this pair’s full funding attribution."}
      Supplier backlog used for the model is ${billions(pair.supplier_backlog)}.</p>
    <div class="grid2 deal-legs">
      <section><h2>${esc(pair.seller)} → ${esc(pair.buyer)}</h2><h3>Investment and financing</h3>
        <ul class="deal-source-list">${funding.filter(e => e.source === pair.seller).map(dealSourceRow).join("")}</ul>
      </section>
      <section><h2>${esc(pair.buyer)} → ${esc(pair.seller)}</h2><h3>Compute purchases</h3>
        <ul class="deal-source-list">${purchases.map(dealSourceRow).join("")}</ul>
      </section>
    </div>
    <h2>Documented funding for ${esc(pair.buyer)}</h2>
    <table class="funding-breakdown">
      <thead><tr><th scope="col">Funder or round balance</th><th scope="col" class="num">Weighted funding</th></tr></thead>
      <tbody>${Object.entries(pair.funding_by_source).sort(([, a], [, b]) => b - a).map(([name, value]) =>
        `<tr><th scope="row">${esc(name)}</th><td class="num">${billions(value)}</td></tr>`).join("")}
        <tr><th scope="row">Total used</th><td class="num"><strong>${billions(pair.funding_total)}</strong></td></tr>
      </tbody>
    </table>
    <details class="sources"><summary>Read every funding disclosure in the denominator</summary>
      <ul class="deal-source-list">${funding.map(dealSourceRow).join("")}</ul></details>
    <p class="deal-caveat">The purchase leg uses weighted contract value. The available disclosures leave buyer-specific remaining performance obligations and the use of funding proceeds unresolved.</p>
    <p><a href="guide/audit.html">Read the source reconciliation and sensitivity analysis</a> · <a href="#graph">See the two directions in Money flow</a></p>`;
}

function renderFeaturedLoop() {
  const pair = S.metrics.pairs[0];
  if (!pair) return;
  byId("featuredLoop").innerHTML = `<div class="loop-grid">
    <div><strong>${esc(pair.seller)}</strong> <span aria-hidden="true">→</span> <strong>${esc(pair.buyer)}</strong>
      <p>Investment and financing · ${billions(pair.funding_from_seller)} weighted</p></div>
    <div><strong>${esc(pair.buyer)}</strong> <span aria-hidden="true">→</span> <strong>${esc(pair.seller)}</strong>
      <p>Compute purchase commitments · ${billions(pair.weighted_purchase)} weighted</p></div>
    </div><p>${billions(pair.attributed_usd)} is attributed after applying the documented funding share.</p>
    <a href="${pairHref(pair)}">Trace the ${esc(pairName(pair))} evidence</a>`;
}

function renderCoverage() {
  const cov = S.metrics.coverage;
  const data = S.metrics.suppliers.map(s => ({
    supplier: s.supplier, named: s.named_customer_share,
    unnamed: s.unattributable_share, backlog: s.backlog_central,
  })).sort((a, b) => b.backlog - a.backlog);
  const m = { top: 8, right: 70, bottom: 26, left: 92 };
  const rowH = 26, h = m.top + m.bottom + data.length * rowH;
  const { svg, w } = svgRoot("#coverageChart", h);
  const x = d3.scaleLinear([0, 1], [m.left, w - m.right]);
  xGrid(svg, x, m, h, v => (100 * v).toFixed(0) + "%");
  const rows = svg.selectAll("g.row").data(data).join("g").attr("class", "row")
    .attr("transform", (d, i) => `translate(0,${m.top + i * rowH})`).attr("tabindex", 0);
  rows.append("text").attr("x", m.left - 8).attr("y", rowH / 2 + 4)
    .attr("text-anchor", "end").text(d => d.supplier);
  // 2px surface gap between the two stacked segments
  rows.append("rect").attr("x", x(0)).attr("y", rowH / 2 - 5)
    .attr("width", d => Math.max(0, x(d.named) - x(0)))
    .attr("height", 10).attr("rx", 4).attr("fill", css("--series-3"));
  rows.append("rect").attr("x", d => x(d.named) + 2).attr("y", rowH / 2 - 5)
    .attr("width", d => Math.max(0, x(1) - x(d.named) - 2))
    .attr("height", 10).attr("rx", 4).attr("fill", css("--grid"));
  rows.append("text").attr("class", "vallabel")
    .attr("x", x(1) + 7).attr("y", rowH / 2 + 4).text(d => pct(d.named, 0) + " named");
  hoverable(rows, d => `<strong>${esc(d.supplier)}</strong><br>
    backlog ${usd(d.backlog)}<br>named customers ${pct(d.named)}<br>
    unattributable ${pct(d.unnamed)}`);
  byId("coverageNote").textContent = pct(cov.unattributable_weighted, 1) +
    " of the proportional-attribution denominator is unassigned by the model.";
}

function renderHistory() {
  const v = (S.history && S.history.vintages) || [];
  if (v.length < 2) { document.getElementById("historyChart").innerHTML =
    '<p class="note">Not enough vintages yet.</p>'; return; }
  const m = { top: 12, right: 18, bottom: 30, left: 46 };
  const h = 240;
  const { svg, w } = svgRoot("#historyChart", h);
  const xs = v.map(d => new Date(d.snapshot));
  const x = d3.scaleTime(d3.extent(xs), [m.left, w - m.right]);
  const y = d3.scaleLinear([0, Math.max(0.05, d3.max(v, d => d.upper) * 1.1)], [h - m.bottom, m.top]);
  y.ticks(4).forEach(t => {
    svg.append("line").attr("class", "gridline").attr("x1", m.left).attr("x2", w - m.right)
      .attr("y1", y(t)).attr("y2", y(t));
    svg.append("text").attr("class", "axislabel").attr("x", m.left - 7).attr("y", y(t) + 3)
      .attr("text-anchor", "end").text((100 * t).toFixed(0) + "%");
  });
  x.ticks(Math.min(6, v.length)).forEach(t => {
    svg.append("text").attr("class", "axislabel").attr("x", x(t)).attr("y", h - m.bottom + 14)
      .attr("text-anchor", "middle").text(d3.timeFormat("%b %Y")(t));
  });
  const line = d3.line().x((d, i) => x(xs[i])).y(d => y(d.central)).curve(d3.curveMonotoneX);
  svg.append("path").datum(v).attr("d", line).attr("fill", "none")
    .attr("stroke", css("--series-1")).attr("stroke-width", 2);
  const pts = svg.selectAll("circle.pt").data(v).join("circle").attr("class", "pt")
    .attr("cx", (d, i) => x(xs[i])).attr("cy", d => y(d.central)).attr("r", 4.5)
    .attr("fill", css("--series-1")).attr("stroke", css("--surface-1"))
    .attr("stroke-width", 2).attr("tabindex", 0);
  const reading = d => d.snapshot + " · " + pct(d.central, 2) + " · " +
    billions(d.backlog_total) + " denominator · " + d.suppliers.length + " suppliers";
  hoverable(pts, d => esc(reading(d)));
  pts.attr("role", "button").attr("aria-label", reading)
    .on("click", (_event, d) => { byId("historyNote").textContent = reading(d); })
    .on("keydown", (event, d) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        byId("historyNote").textContent = reading(d);
      }
    });
  byId("historyNote").textContent = reading(v[v.length - 1]);
}

function renderCannotSee() {
  const items = S.ledger.cannot_see || [];
  document.getElementById("cannotSee").innerHTML = items.map(g =>
    `<div style="border-left:3px solid var(--grid);padding:6px 0 6px 12px;margin-bottom:12px">
      <strong>${esc(g.gap)}</strong>
      ${g.size_usd ? ` <span class="chip">${usd(g.size_usd)}</span>` : ""}
      <div class="note" style="color:var(--text-secondary);margin-top:3px">${esc(g.detail)}</div>
      <div class="chiprow" style="margin-top:6px">${(g.affects || []).map(a =>
        `<span class="chip">${esc(a)}</span>`).join("")}</div>
    </div>`).join("");
}

/* ================= GRAPH ================= */
const G = { tiers: new Set(["T1", "T2"]), fams: new Set(["ownership", "credit", "demand"]),
            view: "force", undisclosed: true, sim: null };

function visibleEdges() {
  return S.ledger.edges.filter(e =>
    e.analysis_eligible && (!G.status || e.status === G.status) && G.tiers.has(e.tier) && G.fams.has(e.family) &&
    (!G.instrument || e.edge_type === G.instrument) &&
    (G.undisclosed || !e.amount_undisclosed));
}

function renderGraphControls() {
  const statuses = [...new Set(S.ledger.edges.filter(e => e.analysis_eligible).map(e => e.status))].sort();
  byId("graphStatus").innerHTML = '<option value="">All statuses</option>' + statuses
    .map(status => '<option value="' + esc(status) + '">' + esc(readable(status)) + '</option>').join("");
  byId("graphStatus").value = G.status || "";
  byId("graphStatus").onchange = event => { G.status = event.target.value; drawGraph(); };
  const instruments = [...new Set(S.ledger.edges.filter(e => e.analysis_eligible).map(e => e.edge_type))].sort();
  byId("graphInstrument").innerHTML = '<option value="">All instruments</option>' + instruments
    .map(type => '<option value="' + esc(type) + '">' + esc(readable(type)) + '</option>').join("");
  byId("graphInstrument").value = G.instrument || "";
  byId("graphInstrument").onchange = event => { G.instrument = event.target.value; drawGraph(); };
  const tiers = ["T1", "T2", "T3"];
  document.getElementById("tierToggles").innerHTML = tiers.map(t =>
    `<button class="btn" data-tier="${t}" aria-pressed="${G.tiers.has(t)}">${t}</button>`).join("");
  document.querySelectorAll("[data-tier]").forEach(b => b.onclick = () => {
    const t = b.dataset.tier;
    if (G.tiers.has(t)) G.tiers.delete(t); else G.tiers.add(t);
    b.setAttribute("aria-pressed", G.tiers.has(t));
    drawGraph();
  });
  const fams = S.ledger.families;
  const shortFam = S.ledger.families_short || fams;
  document.getElementById("familyToggles").innerHTML = Object.keys(fams).map(k =>
    `<button class="btn" data-fam="${k}" aria-pressed="${G.fams.has(k)}">${esc(shortFam[k] || fams[k])}</button>`).join("");
  document.querySelectorAll("[data-fam]").forEach(b => b.onclick = () => {
    const f = b.dataset.fam;
    if (G.fams.has(f)) G.fams.delete(f); else G.fams.add(f);
    b.setAttribute("aria-pressed", G.fams.has(f));
    drawGraph();
  });
  document.getElementById("showUndisclosed").onchange = (e) => {
    G.undisclosed = e.target.checked; drawGraph();
  };
  document.getElementById("viewForce").onclick = () => setView("force");
  document.getElementById("viewSankey").onclick = () => setView("sankey");
  document.getElementById("graphLegend").innerHTML =
    Object.entries(fams).map(([k, v]) =>
      `<span class="item"><span class="swatch" style="background:${css(FAM_VAR[k])}"></span>${esc(v)}</span>`).join("") +
    `<span class="item"><svg width="26" height="8" aria-hidden="true"><line x1="0" y1="4" x2="26" y2="4"
      stroke="${css("--text-muted")}" stroke-width="2" stroke-dasharray="5 4"/></svg>conditional or letter of intent</span>` +
    `<span class="item"><span class="swatch" style="background:${css("--text-muted")};height:1px"></span>no disclosed amount</span>`;
}
function setView(v) {
  G.view = v;
  document.getElementById("viewForce").setAttribute("aria-pressed", v === "force");
  document.getElementById("viewSankey").setAttribute("aria-pressed", v === "sankey");
  drawGraph();
}

function drawGraph() {
  const edges = visibleEdges();
  document.getElementById("edgeDetail").replaceChildren();
  const el = d3.select("#networkGraph");
  el.selectAll("*").remove();
  if (G.sim) { G.sim.stop(); G.sim = null; }
  if (!edges.length) {
    el.append("text").attr("x", 20).attr("y", 30).text("No edges match these filters.");
    return;
  }
  const W = el.node().clientWidth || 900, H = 540;
  el.attr("viewBox", `0 0 ${W} ${H}`);
  const names = Array.from(new Set(edges.flatMap(e => [e.source, e.target]))).sort();
  const meta = new Map(S.ledger.nodes.map(n => [n.node, n]));
  const maxAmt = d3.max(edges, e => e.weighted_central) || 1;
  const width = d3.scaleSqrt([0, maxAmt], [1.2, 13]);
  const nodeR = d3.scaleSqrt([0, d3.max(names, n => {
    const m = meta.get(n) || {};
    return (m.funding_out || 0) + (m.demand_in || 0) + (m.funding_in || 0) + (m.demand_out || 0);
  }) || 1], [6, 22]);

  const g = el.append("g");
  const defs = el.append("defs");
  Object.entries(FAM_VAR).forEach(([k, v]) => {
    defs.append("marker").attr("id", "arw-" + k).attr("viewBox", "0 0 10 10")
      .attr("markerUnits", "userSpaceOnUse").attr("refX", 9).attr("refY", 5).attr("markerWidth", 11).attr("markerHeight", 11)
      .attr("orient", "auto-start-reverse")
      .append("path").attr("d", "M0,1L9,5L0,9z").attr("fill", css(v));
  });

  if (G.view === "sankey") { drawSankey(g, edges, names, W, H, width); return; }

  const nodes = names.map(n => ({ id: n, meta: meta.get(n) || {} }));
  const links = edges.map(e => ({ ...e, record: e, sourceId: e.source, targetId: e.target }));
  const byId = new Map(nodes.map(n => [n.id, n]));
  links.forEach(l => { l.source = byId.get(l.sourceId); l.target = byId.get(l.targetId); });

  const link = g.append("g").selectAll("path").data(links).join("path")
    .attr("class", "link")
    .attr("stroke", d => css(FAM_VAR[d.family]))
    .attr("stroke-width", d => d.amount_undisclosed ? 1 : width(d.weighted_central))
    .attr("stroke-dasharray", d => d.conditional ? "6 5" : null)
    .attr("marker-end", d => `url(#arw-${d.family})`)
    .attr("tabindex", 0);
  bindGraphEdges(link, d => d.record);

  const node = g.append("g").selectAll("g").data(nodes).join("g").attr("class", "node")
    .attr("tabindex", 0);
  node.append("circle")
    .attr("r", d => nodeR((d.meta.funding_out || 0) + (d.meta.demand_in || 0) +
                          (d.meta.funding_in || 0) + (d.meta.demand_out || 0)))
    .attr("fill", d => d.meta.is_private ? css("--text-muted") : css("--series-1"));
  node.append("text").attr("x", d => nodeR(1) + 6).attr("y", 4)
    .text(d => d.id + (d.meta.is_private ? " •" : ""));
  hoverable(node, d => `<strong>${esc(d.id)}</strong>
    ${d.meta.is_private ? '<span class="pill priv">private, does not file</span>' : ""}<br>
    funding out ${usd(d.meta.funding_out)} &middot; funding in ${usd(d.meta.funding_in)}<br>
    commitments out ${usd(d.meta.demand_out)} &middot; backlog in ${usd(d.meta.demand_in)}<br>
    ${d.meta.cik ? "CIK " + esc(d.meta.cik) : "no SEC filings"}`);

  bindGraphNodes(node, d => d.id);
  node.on("mouseenter", (ev, d) => link.classed("dim", l => l.sourceId !== d.id && l.targetId !== d.id))
      .on("mouseleave", () => link.classed("dim", false));

  /* Buyers drift left, sellers right, so the picture reads as money flowing
     left to right rather than as a hairball. Then the simulation is run to
     convergence synchronously before the first paint, so the layout does not
     visibly settle and a headless capture sees the finished graph. */
  const outDeg = new Map(nodes.map(n => [n.id, 0]));
  const inDeg = new Map(nodes.map(n => [n.id, 0]));
  links.forEach(l => {
    outDeg.set(l.sourceId, (outDeg.get(l.sourceId) || 0) + 1);
    inDeg.set(l.targetId, (inDeg.get(l.targetId) || 0) + 1);
  });
  const bias = d => {
    const o = outDeg.get(d.id) || 0, i = inDeg.get(d.id) || 0;
    return (o + i) === 0 ? 0 : (i - o) / (i + o);     // +1 pure seller, -1 pure funder
  };
  nodes.forEach(d => { d.x = W / 2 + bias(d) * W * 0.3; d.y = H / 2 + (Math.random() - 0.5) * H * 0.6; });

  G.sim = d3.forceSimulation(nodes)
    .force("link", d3.forceLink(links).id(d => d.id).distance(150).strength(0.25))
    .force("charge", d3.forceManyBody().strength(-1400).distanceMax(560))
    .force("x", d3.forceX(d => W / 2 + bias(d) * W * 0.32).strength(0.16))
    .force("y", d3.forceY(H / 2).strength(0.05))
    .force("collide", d3.forceCollide(46).strength(0.9))
    .alpha(1).alphaDecay(0.022)
    .on("tick", () => {
      link.attr("d", d => {
        const dx = d.target.x - d.source.x, dy = d.target.y - d.source.y;
        const dr = Math.hypot(dx, dy) * 1.9 || 1;
        const length = Math.hypot(dx, dy) || 1;
        const m = d.target.meta;
        const inset = nodeR((m.funding_out || 0) + (m.demand_in || 0) + (m.funding_in || 0) + (m.demand_out || 0)) + 3;
        return `M${d.source.x},${d.source.y}A${dr},${dr} 0 0,1 ${d.target.x - dx / length * inset},${d.target.y - dy / length * inset}`;
      });
      node.attr("transform", d => `translate(${d.x},${d.y})`);
    });
  G.sim.stop();
  for (let i = 0; i < 320; i++) G.sim.tick();
  const pad = 46;
  nodes.forEach(d => {
    d.x = Math.max(pad + 40, Math.min(W - pad - 60, d.x));
    d.y = Math.max(pad, Math.min(H - pad, d.y));
  });
  G.sim.tick();
  G.sim.restart().alpha(0.05);
  node.call(d3.drag()
    .on("start", (ev, d) => { if (!ev.active) G.sim.alphaTarget(0.25).restart(); d.fx = d.x; d.fy = d.y; })
    .on("drag", (ev, d) => { d.fx = ev.x; d.fy = ev.y; })
    .on("end", (ev, d) => { if (!ev.active) G.sim.alphaTarget(0); d.fx = null; d.fy = null; }));
}

function drawSankey(g, edges, names, W, H, width) {
  /* Three columns: funders on the left, labs and intermediaries in the middle,
     sellers on the right. A node that is both appears in the middle. */
  const isFunder = new Set(edges.filter(e => e.direction === "funding").map(e => e.source));
  const isSeller = new Set(edges.filter(e => e.direction === "demand").map(e => e.target));
  const col = new Map();
  names.forEach(n => {
    if (isFunder.has(n) && isSeller.has(n)) col.set(n, 1);
    else if (isFunder.has(n)) col.set(n, 0);
    else if (isSeller.has(n)) col.set(n, 2);
    else col.set(n, 1);
  });
  const cols = [[], [], []];
  names.forEach(n => cols[col.get(n)].push(n));
  const xs = [W * 0.14, W * 0.5, W * 0.86];
  const pos = new Map();
  cols.forEach((list, ci) => {
    const step = (H - 60) / Math.max(1, list.length);
    list.sort().forEach((n, i) => pos.set(n, { x: xs[ci], y: 36 + step * (i + 0.5) }));
  });
  const link = g.append("g").selectAll("path").data(edges).join("path")
    .attr("class", "link")
    .attr("d", d => {
      const a = pos.get(d.source), b = pos.get(d.target);
      const mx = (a.x + b.x) / 2;
      const dx = b.x - a.x;
      const endX = b.x - Math.sign(dx) * 10;
      const endY = dx ? b.y : b.y - Math.sign(b.y - a.y) * 10;
      return `M${a.x},${a.y}C${mx},${a.y} ${mx},${b.y} ${endX},${endY}`;
    })
    .attr("stroke", d => css(FAM_VAR[d.family]))
    .attr("stroke-width", d => d.amount_undisclosed ? 1 : width(d.weighted_central))
    .attr("stroke-dasharray", d => d.conditional ? "6 5" : null)
    .attr("marker-end", d => `url(#arw-${d.family})`)
    .attr("tabindex", 0);
  bindGraphEdges(link, d => d);
  const meta = new Map(S.ledger.nodes.map(n => [n.node, n]));
  const node = g.append("g").selectAll("g").data(names).join("g").attr("class", "node")
    .attr("transform", n => `translate(${pos.get(n).x},${pos.get(n).y})`);
  bindGraphNodes(node, name => name);
  node.append("circle").attr("r", 7)
    .attr("fill", n => (meta.get(n) || {}).is_private ? css("--text-muted") : css("--series-1"));
  node.append("text")
    .attr("x", n => col.get(n) === 2 ? 11 : (col.get(n) === 0 ? -11 : 0))
    .attr("y", n => col.get(n) === 1 ? -12 : 4)
    .attr("text-anchor", n => col.get(n) === 0 ? "end" : (col.get(n) === 2 ? "start" : "middle"))
    .text(n => n);
  ["Funders", "Labs and intermediaries", "Sellers"].forEach((t, i) => {
    g.append("text").attr("class", "axislabel").attr("x", xs[i]).attr("y", 16)
      .attr("text-anchor", "middle").text(t);
  });
}

function activateGraph(selection, label, action) {
  selection.attr("role", "button").attr("tabindex", 0).attr("aria-label", label)
    .on("click", (_, d) => action(d))
    .on("keydown", (event, d) => {
      if (event.key === "Enter" || event.key === " ") { event.preventDefault(); action(d); }
    });
}

function bindGraphEdges(links, record) {
  hoverable(links, d => edgeTipHtml(record(d)));
  activateGraph(links, d => `${record(d).source} pays ${record(d).target}. Show evidence`,
    d => selectEdge(record(d)));
}

function bindGraphNodes(nodes, name) {
  activateGraph(nodes, d => `Show evidence for ${name(d)}`, d => {
    const company = name(d);
    const detail = document.getElementById("edgeDetail");
    detail.innerHTML = sourceList(visibleEdges().filter(e => e.source === company || e.target === company),
      `Reviewed relationships involving ${company} under these filters`);
    detail.scrollIntoView({block: "nearest"});
  });
}

function edgeTipHtml(d) {
  const amt = d.amount_undisclosed ? "<em>no disclosed amount</em>"
    : (d.low === d.high ? usd(d.high) : usd(d.low) + " to " + usd(d.high));
  return `<strong>${esc(d.source)} &rarr; ${esc(d.target)}</strong><br>
    <span class="mono">${esc(d.edge_type)}</span><br>${amt} &middot; ${esc(d.basis)}<br>
    <span class="pill ${d.conditional ? "cond" : "def"}">${esc(d.status)}</span>
    <span class="tier ${d.tier}">${d.tier}</span><br>
    <span class="q">&ldquo;${esc(d.quote)}&rdquo;</span><br>
    <span class="note">click for the source</span>`;
}

function selectEdge(d) {
  document.getElementById("edgeDetail").innerHTML =
    `<div style="border:1px solid var(--border);border-radius:10px;padding:13px">
      <h3 style="margin-top:0">${esc(d.source)} &rarr; ${esc(d.target)}</h3>
      <dl class="kv">
        <dt>Edge type</dt><dd class="mono">${esc(d.edge_type)}</dd>
        <dt>Amount</dt><dd>${d.amount_undisclosed ? "no disclosed amount"
          : (d.low === d.high ? usd(d.high) : usd(d.low) + " to " + usd(d.high))} (${esc(d.basis)})</dd>
        <dt>Weighted, central</dt><dd>${usd(d.weighted_central)}</dd>
        <dt>Status</dt><dd>${esc(d.status)}</dd>
        <dt>Conditions</dt><dd>${esc(d.conditions) || "none disclosed"}</dd>
        <dt>Evidence</dt><dd><span class="tier ${d.tier}">${d.tier}</span>
          ${d.accession ? " &middot; " + esc(d.accession) : ""}</dd>
        <dt>As of</dt><dd>${esc(d.as_of)}</dd>
        <dt>Term</dt><dd>${d.term_start || d.term_end
          ? esc(d.term_start) + " to " + esc(d.term_end) + (d.term_assumed ? " (assumed)" : "")
          : "not disclosed"}</dd>
      </dl>
      <p style="font-style:italic;color:var(--text-secondary);margin:9px 0 4px">&ldquo;${esc(d.quote)}&rdquo;</p>
      <p><a href="${esc(d.url)}" target="_blank" rel="noopener">Open the source document</a></p>
      ${d.notes ? `<p class="note">${esc(d.notes)}</p>` : ""}
      <p class="mono note">${esc(d.edge_id)}</p>
    </div>`;
  document.getElementById("edgeDetail").scrollIntoView({ behavior: "smooth", block: "nearest" });
}

/* ================= SUPPLIER CARDS ================= */
function renderSuppliers() {
  const missing = ["AMD", "Nvidia"].map(supplier => ({
    supplier, backlog_central: null, backlog_as_of: "", named_customer_share: null
  }));
  const scopes = {
    Microsoft: "Commercial / company-wide RPO midpoint",
    Alphabet: "Cloud / company-wide RPO midpoint",
    Amazon: "Company-wide unrecognized commitments, primarily AWS"
  };
  const readingNames = {low: "Direct funding", central: "Proportional attribution", high: "Funding-linked demand"};
  byId("supplierCards").innerHTML = `<p>The eight suppliers below contribute the disclosed denominator. This model also tracks agreements for AMD and Nvidia, which lack comparable product backlog.</p>
    <div class="tablewrap ledger-scroll" tabindex="0" role="region" aria-label="Supplier denominator table"><table>
      <thead><tr><th scope="col">Supplier and backlog basis</th><th scope="col">Period end</th><th scope="col" class="num">Backlog used</th>
      <th scope="col" class="num">Named coverage</th><th scope="col">Proportional attribution</th></tr></thead>
      <tbody>${[...S.metrics.suppliers, ...missing].map(s => {
        const measured = s.backlog_central !== null;
        const named = s.named_customer_share > 0;
        const label = !measured ? "Excluded from denominator" : !named ? "No quantified buyer allocation" :
          s.attributed_usd ? billions(s.attributed_usd) : "$0 measured · no qualifying same-seller funding";
        const scope = scopes[s.supplier] || (measured ?
          (s.backlog_flag ? "Proxy based on demand rows" : "Company-wide RPO") : "Product backlog unavailable");
        return `<tr><th scope="row">${esc(s.supplier)} <div class="note">${esc(scope)}</div></th>
          <td>${s.backlog_as_of || "—"}</td><td class="num">${measured ? billions(s.backlog_central) : "Unavailable"}</td>
          <td class="num">${measured ? pct(s.named_customer_share, 1) : "—"}
            ${Object.entries(s.coverage_before_caps_by_reading || {}).filter(([, value]) => value > 1)
              .map(([key, value]) => `<div class="note unresolved">${readingNames[key]} ${pct(value, 1)} before caps</div>`).join("")}</td>
          <td>${label}</td></tr>`;
      }).join("")}</tbody></table></div>
    <div class="supplier-details">${S.metrics.suppliers.map(s => `<details>
      <summary>${esc(s.supplier)} evidence and timing</summary>
      <p>${esc(s.backlog_notes)}</p><blockquote>${esc(s.backlog_quote)}</blockquote>
      <p><a href="${esc(s.backlog_source_url)}" target="_blank" rel="noopener">${esc(s.supplier)} filing · ${esc(s.backlog_disclosed)}</a></p>
      ${s.top_counterparties.length ? `<ul>${s.top_counterparties.map(t => `<li>${esc(t.customer)} ·
        ${billions(t.weighted_purchase)} weighted purchases · ${pct(t.provenance, 2)} modeled funding share</li>`).join("")}</ul>` : ""}
    </details>`).join("")}</div>
    <p class="note">RPO means remaining performance obligations. Supplier periods and customer contracts can differ.</p>`;
}


/* ================= CYCLES ================= */
function renderCycles() {
  const st = S.metrics.structure;
  document.getElementById("cycLen").textContent = S.ledger.config.structure
    ? S.ledger.config.structure.max_cycle_len : 6;
  const cyc = st.cycles;
  if (!cyc.length) {
    document.getElementById("cyclesList").innerHTML = '<p class="note">No cycles detected.</p>';
  } else {
    document.getElementById("cyclesList").innerHTML = cyc.map((c, i) => {
      const path = c.nodes.concat([c.nodes[0]]);
      const legEdges = c.legs.flatMap(l => S.ledger.edges.filter(e =>
        e.headline && e.source === l.source && e.target === l.target));
      return `<div style="border:1px solid var(--border);border-radius:10px;padding:12px;margin-bottom:11px">
        <div style="display:flex;flex-wrap:wrap;gap:8px;align-items:baseline;justify-content:space-between">
          <strong>${path.map(esc).join(" &rarr; ")}</strong>
          <span class="chip">Smallest weighted commitment ${usd(c.bottleneck_usd)}</span>
        </div>
        <p class="note" style="margin:6px 0 0">${c.is_round_trip
          ? "Round trip: at least one leg is funding and at least one is committed demand."
          : "Not a round trip: every leg is the same family."} Length ${c.length}.</p>
        <div class="tablewrap" style="margin-top:8px"><table>
          <thead><tr><th>Leg</th><th>Families</th><th class="num">Weighted amount</th></tr></thead>
          <tbody>${c.legs.map(l => `<tr>
            <td>${esc(l.source)} &rarr; ${esc(l.target)}</td>
            <td class="mono" style="font-size:0.78rem">${esc(l.edge_types.join(", "))}</td>
            <td class="num">${usd(l.amount)}${Math.abs(l.amount - c.bottleneck_usd) < 1
              ? ' <span class="pill cond">bottleneck</span>' : ""}</td></tr>`).join("")}
          </tbody></table></div>
        <details class="sources"><summary>Show sources</summary><div>${sourceList(legEdges)}</div></details>
      </div>`;
    }).join("");
  }
  barChart("#prChart", Object.entries(st.pagerank_funding).map(([k, v]) => ({ k, v })),
    v => v.toFixed(3), "--series-1");
  barChart("#btChart", Object.entries(st.betweenness).filter(([, v]) => v > 0)
    .map(([k, v]) => ({ k, v })), v => v.toFixed(3), "--series-2");
  document.getElementById("sccNote").textContent = st.sccs.length
    ? "Strongly connected components with more than one node: " +
      st.sccs.map(c => c.join(", ")).join(" | ") +
      ". Every member of such a component can reach every other, so none of them can be analysed in isolation."
    : "No multi-node strongly connected component, so no mutual-dependency cluster.";
}

function barChart(sel, data, fmt, colourVar) {
  data = data.slice().sort((a, b) => b.v - a.v).slice(0, 10);
  if (!data.length) { d3.select(sel).html('<p class="note">No data.</p>'); return; }
  const m = { top: 6, right: 54, bottom: 22, left: 86 };
  const rowH = 23, h = m.top + m.bottom + data.length * rowH;
  const { svg, w } = svgRoot(sel, h);
  const x = d3.scaleLinear([0, d3.max(data, d => d.v) * 1.12], [m.left, w - m.right]);
  xGrid(svg, x, m, h, v => fmt(v));
  const rows = svg.selectAll("g").data(data).join("g")
    .attr("transform", (d, i) => `translate(0,${m.top + i * rowH})`).attr("tabindex", 0);
  rows.append("text").attr("x", m.left - 8).attr("y", rowH / 2 + 4)
    .attr("text-anchor", "end").text(d => d.k);
  rows.append("rect").attr("x", x(0)).attr("y", rowH / 2 - 5)
    .attr("width", d => Math.max(1, x(d.v) - x(0))).attr("height", 10)
    .attr("rx", 4).attr("fill", css(colourVar));
  rows.append("text").attr("class", "vallabel").attr("x", d => x(d.v) + 7)
    .attr("y", rowH / 2 + 4).text(d => fmt(d.v));
  hoverable(rows, d => `<strong>${esc(d.k)}</strong><br>${fmt(d.v)}`);
}

/* ================= STRESS LAB ================= */
const SL = { scenario: null, initial: null, baseline: null };
const stressInputs = { sShock: "Funding shock", sPass: "Funding shortfall passed to purchases", sCap: "Capacity to invest",
  sLoi: "LOI weight", sCond: "Conditional weight", sBound: "Bound" };

function stressValues() {
  return Object.fromEntries(Object.keys(stressInputs).map(id => [id, document.getElementById(id).value]));
}

function renderStress() {
  const sc = S.stress.scenarios;
  document.getElementById("scenarioBtns").innerHTML =
    Object.entries(sc).map(([k, v]) =>
      `<button class="btn" data-sc="${k}" aria-pressed="false">${esc(v.label)}</button>`).join("") +
    `<button class="btn" data-sc="__custom" aria-pressed="false">Custom</button>`;
  document.querySelectorAll("[data-sc]").forEach(b => b.onclick = () => applyScenario(b.dataset.sc));
  ["sShock", "sPass", "sCap", "sLoi", "sCond"].forEach(id =>
    document.getElementById(id).oninput = runStress);
  document.getElementById("sBound").onchange = () => runStress();
  document.getElementById("mcDraws").textContent =
    (S.stress.monte_carlo.draws || 0).toLocaleString();
  const first = Object.keys(sc)[0];
  byId("resetStress").onclick = () => applyScenario(first);
  byId("stressAdvanced").ontoggle = () => {
    if (byId("stressAdvanced").open) renderAdvancedStress();
  };
  applyScenario(first);
}

function applyScenario(key) {
  document.querySelectorAll("[data-sc]").forEach(b =>
    b.setAttribute("aria-pressed", b.dataset.sc === key));
  SL.scenario = key;
  if (key === "__custom") {
    SL.initial = stressValues();
    SL.baseline = null;
    runStress();
    return;
  }
  const p = S.stress.scenarios[key];
  document.getElementById("sBound").value = "central";
  const vals = Object.values(p.shock);
  const mean = vals.length ? vals.reduce((a, b) => a + b, 0) / vals.length : 0;
  document.getElementById("sShock").value = Math.round(mean * 100);
  document.getElementById("sPass").value = Math.round(p.passthrough * 100);
  document.getElementById("sCap").value = Math.round(p.capacity_to_invest * 100);
  const sw = S.ledger.status_weights;
  document.getElementById("sLoi").value = Math.round(sw.LOI_nonbinding.central * 100);
  document.getElementById("sCond").value = Math.round(sw.conditional.central * 100);
  SL.initial = stressValues();
  SL.baseline = p.cascade;
  runStress();
}

function currentShock() {
  const x = +document.getElementById("sShock").value / 100;
  if (SL.scenario !== "__custom") {
    const base = S.stress.scenarios[SL.scenario].shock;
    if (document.getElementById("sShock").value === SL.initial.sShock) return base;
    const vals = Object.values(base);
    const mean = vals.length ? vals.reduce((a, b) => a + b, 0) / vals.length : 0;
    if (mean > 0) {
      const scale = x / mean;
      const out = {};
      Object.entries(base).forEach(([k, v]) => { out[k] = Math.min(1, v * scale); });
      return out;
    }
    return base;
  }
  const labs = S.ledger.nodes.filter(n => n.is_private && n.role !== "investor").map(n => n.node);
  const out = {}; labs.forEach(l => { out[l] = x; });
  return out;
}

function runStress() {
  const L = S.ledger;
  const values = stressValues();
  const bound = values.sBound;
  const pass = +values.sPass / 100;
  const cap = +values.sCap / 100;
  const loi = +values.sLoi / 100;
  const cond = +values.sCond / 100;
  ["Shock", "Pass", "Cap", "Loi", "Cond"].forEach(k => {
    byId("o" + k).textContent = values["s" + k] + "%";
  });
  const net = Cascade.buildNetwork(L.edges, L.backlog_rows, {
    bound, tiers: L.config.tiers.headline_allowed, weights: L.status_weights,
    assumedTerm: L.config.amounts.assumed_term_years,
    loiWeight: loi, conditionalWeight: cond,
  });
  const shock = currentShock();
  const res = Cascade.cascade(net, shock, pass, cap,
    L.config.stress.fixed_point_tol, L.config.stress.max_iter);
  if (SL.baseline === null) SL.baseline = res;
  const starting = SL.baseline;
  const delta = res.ecosystem_at_risk_share - starting.ecosystem_at_risk_share;
  const dollars = res.ecosystem_at_risk_usd - starting.ecosystem_at_risk_usd;
  const signed = (x, format) => (x > 0 ? "+" : x < 0 ? "−" : "") + format(Math.abs(x));
  const scenario = S.stress.scenarios[SL.scenario];
  const shocks = Object.entries(shock);
  const backlog = Array.from(net.backlog).reduce((sum, amount) => sum + amount, 0);
  byId("stressScenario").textContent = scenario ? scenario.description : "Custom documented funding shock.";
  byId("stressShockNote").textContent = (shocks.map(([name, value]) =>
    `${name} · ${pct(value, 0)} funding cut (${billions(value * net.external[net.ix.get(name)])})`).join("   |   ")) || "No funding cut applied.";
  const cuts = [...new Set(shocks.map(([, value]) => pct(value * pass, 0)))];
  byId("firstRound").textContent = `First-round purchase cut ${cuts.join(" / ") || "0%"}.
    The model then feeds supplier losses back into funding at ${pct(cap, 0)} strength.`;
  byId("stressComparison").innerHTML = `<div><span>Starting shortfall</span><strong>${billions(starting.ecosystem_at_risk_usd)}</strong>
    <small>${pct(starting.ecosystem_at_risk_share, 2)} · ${SL.initial.sPass}% of funding cut reaches purchases</small></div>
    <div><span>Current modeled purchase shortfall</span><strong>${billions(res.ecosystem_at_risk_usd)}</strong>
    <small>${pct(res.ecosystem_at_risk_share, 2)} of ${billions(backlog)} tracked backlog</small></div>
    <div><span>Change from starting shortfall</span><strong>${signed(dollars, billions)}</strong>
    <small>${signed(delta, x => (100 * x).toFixed(2) + " percentage points")}</small></div>`;

  if (!byId("stressAdvanced").open) return;
  const en = Cascade.eisenbergNoe(net, shock, pass);
  const noShock = Cascade.eisenbergNoe(net, {}, pass);
  const dr = Cascade.debtRank(net, shock);
  const enNet = en.ecosystem_at_risk_share - noShock.ecosystem_at_risk_share;
  byId("stressTiles").innerHTML = [
    { k: "Cascade", v: pct(res.ecosystem_at_risk_share, 2),
      n: res.converged ? "Converged in " + res.iterations + (res.iterations === 1 ? " iteration" : " iterations") : "Did not converge" },
    { k: "Eisenberg–Noe · net", v: pct(enNet, 2),
      n: "Gross " + pct(en.ecosystem_at_risk_share, 2) + " · no shock " + pct(noShock.ecosystem_at_risk_share, 2) },
    { k: "DebtRank", v: pct(dr.ecosystem_at_risk_share, 2), n: dr.rounds + " propagation rounds" },
  ].map(t => `<div class="tile"><p class="k">${esc(t.k)}</p><div class="v">${esc(t.v)}</div>
    <div class="n">${esc(t.n)}</div></div>`).join("");

  const rows = net.suppliers.map(s => ({
    supplier: s,
    cascade: res.backlog_at_risk_share[s] || 0,
    en: (en.backlog_at_risk_share[s] || 0) - (noShock.backlog_at_risk_share[s] || 0),
    dr: dr.backlog_at_risk_share[s] || 0,
    usd: res.backlog_at_risk_usd[s] || 0,
  })).sort((a, b) => b.cascade - a.cascade);
  groupedBars("#stressChart", rows);
  byId("stressLegend").innerHTML =
    [["--series-1", "Cascade"], ["--series-2", "Eisenberg–Noe, net"], ["--series-3", "DebtRank"]]
      .map(([v, l]) => `<span class="item"><span class="swatch" style="background:${css(v)}"></span>${esc(l)}</span>`).join("");
}

function renderAdvancedStress() {
  renderMonteCarlo();
  renderTornado();
  renderMethodTable();
  runStress();
}


function groupedBars(sel, rows) {
  if (!rows.length) { d3.select(sel).html('<p class="note">No suppliers with a backlog denominator.</p>'); return; }
  const m = { top: 8, right: 56, bottom: 26, left: 92 };
  const groupH = 34, h = m.top + m.bottom + rows.length * groupH;
  const { svg, w } = svgRoot(sel, h);
  const maxX = Math.max(0.02, d3.max(rows, d => Math.max(d.cascade, d.en, d.dr)) * 1.14);
  const x = d3.scaleLinear([0, maxX], [m.left, w - m.right]);
  xGrid(svg, x, m, h, v => (100 * v).toFixed(0) + "%");
  const series = [["cascade", "--series-1"], ["en", "--series-2"], ["dr", "--series-3"]];
  const barH = 7, gap = 2;
  const g = svg.selectAll("g.grp").data(rows).join("g").attr("class", "grp")
    .attr("transform", (d, i) => `translate(0,${m.top + i * groupH})`);
  g.append("text").attr("x", m.left - 8).attr("y", groupH / 2 + 4)
    .attr("text-anchor", "end").text(d => d.supplier);
  series.forEach(([key, varName], si) => {
    const b = g.append("rect")
      .attr("x", x(0)).attr("y", 5 + si * (barH + gap))
      .attr("width", d => Math.max(1, x(d[key]) - x(0)))
      .attr("height", barH).attr("rx", 3).attr("fill", css(varName))
      .attr("tabindex", 0);
    hoverable(b, d => `<strong>${esc(d.supplier)}</strong><br>
      cascade ${pct(d.cascade)} (${usd(d.usd)})<br>
      Eisenberg-Noe ${pct(d.en)}<br>DebtRank ${pct(d.dr)}`);
  });
  /* The direct label belongs on the cascade bar, not past the longest bar in the
     group. Nebius is the case that makes this matter: its Eisenberg-Noe bar runs
     most of the width while its cascade value is zero, and a "0.0%" parked at the
     far right reads as a label for the long orange bar. */
  g.append("text").attr("class", "vallabel")
    .attr("x", d => x(d.cascade) + 7).attr("y", 5 + barH)
    .text(d => pct(d.cascade));
}

function renderMonteCarlo() {
  const mc = S.stress.monte_carlo;
  const rows = Object.entries(mc.suppliers).map(([k, v]) => ({ k, ...v }))
    .sort((a, b) => b.median - a.median);
  rows.unshift({ k: "ECOSYSTEM", ...mc.ecosystem });
  const m = { top: 8, right: 60, bottom: 26, left: 96 };
  const rowH = 26, h = m.top + m.bottom + rows.length * rowH;
  const { svg, w } = svgRoot("#mcChart", h);
  const x = d3.scaleLinear([0, Math.max(0.02, d3.max(rows, d => d.p90) * 1.15)], [m.left, w - m.right]);
  xGrid(svg, x, m, h, v => (100 * v).toFixed(0) + "%");
  const g = svg.selectAll("g").data(rows).join("g")
    .attr("transform", (d, i) => `translate(0,${m.top + i * rowH})`).attr("tabindex", 0);
  g.append("text").attr("x", m.left - 8).attr("y", rowH / 2 + 4).attr("text-anchor", "end")
    .text(d => d.k).style("font-weight", d => d.k === "ECOSYSTEM" ? 700 : 400);
  g.append("rect").attr("x", d => x(d.p10)).attr("y", rowH / 2 - 5)
    .attr("width", d => Math.max(2, x(d.p90) - x(d.p10))).attr("height", 10)
    .attr("rx", 4).attr("fill", css("--band-strong"));
  g.append("circle").attr("cx", d => x(d.median)).attr("cy", rowH / 2).attr("r", 5)
    .attr("fill", css("--series-1")).attr("stroke", css("--surface-1")).attr("stroke-width", 2);
  g.append("text").attr("class", "vallabel").attr("x", d => x(d.p90) + 7)
    .attr("y", rowH / 2 + 4).text(d => pct(d.median));
  hoverable(g, d => `<strong>${esc(d.k)}</strong><br>median ${pct(d.median)}<br>
    p10 ${pct(d.p10)} &middot; p90 ${pct(d.p90)}<br>min ${pct(d.min)} &middot; max ${pct(d.max)}`);
}

function renderTornado() {
  const t = S.stress.tornado;
  const m = { top: 8, right: 64, bottom: 26, left: 128 };
  const rowH = 26, h = m.top + m.bottom + t.length * rowH;
  const { svg, w } = svgRoot("#tornadoChart", h);
  const x = d3.scaleLinear([0, Math.max(0.01, d3.max(t, d => d.swing) * 1.18)], [m.left, w - m.right]);
  xGrid(svg, x, m, h, v => (100 * v).toFixed(0) + "pp");
  const g = svg.selectAll("g").data(t).join("g")
    .attr("transform", (d, i) => `translate(0,${m.top + i * rowH})`).attr("tabindex", 0);
  g.append("text").attr("x", m.left - 8).attr("y", rowH / 2 + 4).attr("text-anchor", "end")
    .text(d => d.parameter.replace(/_/g, " "));
  g.append("rect").attr("x", x(0)).attr("y", rowH / 2 - 5)
    .attr("width", d => Math.max(1, x(d.swing) - x(0))).attr("height", 10)
    .attr("rx", 4).attr("fill", css("--series-2"));
  g.append("text").attr("class", "vallabel").attr("x", d => x(d.swing) + 7)
    .attr("y", rowH / 2 + 4).text(d => (100 * d.swing).toFixed(1) + "pp");
  hoverable(g, d => `<strong>${esc(d.parameter)}</strong><br>
    at ${esc(d.low_value)}: ${pct(d.low_result)}<br>at ${esc(d.high_value)}: ${pct(d.high_result)}<br>
    base ${pct(d.base_result)} &middot; swing ${(100 * d.swing).toFixed(2)} pp`);
  document.getElementById("tornadoNote").innerHTML = esc(S.stress.assumption_note) +
    ` The widest driver is <strong>${esc(t[0].parameter.replace(/_/g, " "))}</strong>, ` +
    `worth ${(100 * t[0].swing).toFixed(1)} percentage points against a base of ` +
    `${pct(t[0].base_result)}.`;
}

function renderMethodTable() {
  const rows = Object.entries(S.stress.scenarios).map(([k, v]) => `
    <tr><td><strong>${esc(v.label)}</strong><div class="note">${esc(v.description)}</div></td>
      <td class="num">${pct(v.cascade.ecosystem_at_risk_share)}</td>
      <td class="num">${pct(v.method_disagreement.eisenberg_noe_excess_over_baseline)}</td>
      <td class="num">${pct(v.eisenberg_noe.ecosystem_at_risk_share)}</td>
      <td class="num">${pct(v.eisenberg_noe_no_shock)}</td>
      <td class="num">${pct(v.debt_rank.ecosystem_at_risk_share)}</td>
      <td class="num">${(100 * v.method_disagreement.cascade_vs_eisenberg_noe_excess_over_baseline).toFixed(2)} pp</td>
      <td>${v.cascade.converged ? v.cascade.iterations + " iters" : "no convergence"}</td></tr>`).join("");
  document.getElementById("methodTable").innerHTML =
    `<thead><tr><th>Scenario</th><th class="num">Cascade</th>
      <th class="num">Eisenberg–Noe net</th><th class="num">Gross</th><th class="num">No shock</th>
      <th class="num">DebtRank</th><th class="num">Cascade minus EN net</th><th>Convergence</th></tr></thead>
     <tbody>${rows}</tbody>`;
}

/* ================= NEWS ================= */


function renderNews() {
  const n = S.news;
  document.getElementById("newsLede").textContent =
    `${n.counts.total} items held. ${n.counts.flagged} flagged as financing-relevant. ` +
    `Tagger: ${n.tagger_mode}. Only headline, link, date, publisher and a short ` +
    `snippet are stored; full article text is never fetched.`;
  document.getElementById("newsNote").textContent = n.sources_note;



  const srcs = Array.from(new Set(n.items.map(i => i.source_kind))).sort();
  document.getElementById("newsSource").innerHTML =
    '<option value="">All</option>' + srcs.map(s => `<option>${esc(s)}</option>`).join("");
  const draw = () => {
    const term = document.getElementById("newsSearch").value.toLowerCase();
    const src = document.getElementById("newsSource").value;
    const flaggedOnly = document.getElementById("newsFlagged").checked;
    const rows = n.items.filter(i =>
      (!src || i.source_kind === src) &&
      (!flaggedOnly || String(i.financing_relevant).toLowerCase() === "true") &&
      (!term || (i.title + " " + i.publisher + " " + i.entities).toLowerCase().includes(term))
    ).slice(0, 220);
    document.getElementById("newsTable").innerHTML =
      `<thead><tr><th>Date</th><th>Source</th><th>Headline</th><th>Entities</th>
        <th>Tags</th><th class="num">Score</th></tr></thead><tbody>` +
      rows.map(i => `<tr>
        <td class="mono">${esc(i.date)}</td>
        <td class="note">${esc(i.publisher)}</td>
        <td><a href="${esc(i.url)}" target="_blank" rel="noopener">${esc(i.title)}</a>
          ${String(i.financing_relevant).toLowerCase() === "true"
            ? ' <span class="pill cond">flagged</span>' : ""}</td>
        <td class="note">${esc(String(i.entities).split(";").filter(Boolean).join(", "))}</td>
        <td class="note">${esc(String(i.tags).split(";").filter(Boolean).join(", "))}</td>
        <td class="num">${i.score ? (+i.score).toFixed(2) : "n/a"}</td></tr>`).join("") +
      "</tbody>";
  };
  document.getElementById("newsSearch").oninput = draw;
  document.getElementById("newsSource").onchange = draw;
  document.getElementById("newsFlagged").onchange = draw;
  draw();
  renderTimeline();
}

function renderTimeline() {
  const edges = S.ledger.edges.filter(e => e.as_of && /^\d{4}-\d{2}/.test(e.as_of));
  if (!edges.length) return;
  const m = { top: 14, right: 20, bottom: 34, left: 54 };
  const h = 260;
  const { svg, w } = svgRoot("#timelineChart", h);
  const xs = edges.map(e => new Date(e.as_of));
  const x = d3.scaleTime(d3.extent(xs), [m.left, w - m.right]).nice();
  const maxY = d3.max(edges, e => e.weighted_central) || 1;
  const y = d3.scaleLinear([0, maxY * 1.1], [h - m.bottom, m.top]);
  y.ticks(4).forEach(t => {
    svg.append("line").attr("class", "gridline").attr("x1", m.left).attr("x2", w - m.right)
      .attr("y1", y(t)).attr("y2", y(t));
    svg.append("text").attr("class", "axislabel").attr("x", m.left - 7).attr("y", y(t) + 3)
      .attr("text-anchor", "end").text(usd(t));
  });
  x.ticks(5).forEach(t => svg.append("text").attr("class", "axislabel")
    .attr("x", x(t)).attr("y", h - m.bottom + 15).attr("text-anchor", "middle")
    .text(d3.timeFormat("%b %Y")(t)));
  svg.append("line").attr("class", "baseline").attr("x1", m.left).attr("x2", w - m.right)
    .attr("y1", y(0)).attr("y2", y(0));
  const bars = svg.selectAll("rect.ev").data(edges).join("rect").attr("class", "ev")
    .attr("x", (d, i) => x(xs[i]) - 3).attr("width", 6)
    .attr("y", d => d.amount_undisclosed ? y(0) - 8 : y(d.weighted_central))
    .attr("height", d => d.amount_undisclosed ? 8 : Math.max(2, y(0) - y(d.weighted_central)))
    .attr("rx", 3).attr("fill", d => css(FAM_VAR[d.family]))
    .attr("opacity", d => d.amount_undisclosed ? 0.45 : 0.9)
    .attr("tabindex", 0).style("cursor", "pointer");
  hoverable(bars, edgeTipHtml);
  bars.on("click", (ev, d) => { show("graph"); selectEdge(d); });
}

/* ================= LEDGER EXPLORER ================= */
function renderLedgerDetail(id) {
  const region = byId("ledgerDetail");
  if (!id) {
    region.hidden = true;
    return;
  }
  const edge = S.ledger.edges.find(e => e.edge_id === id);
  region.hidden = false;
  region.tabIndex = -1;
  region.className = "ledger-detail";
  if (!edge) {
    region.innerHTML = '<p>This ledger entry is unavailable for the selected research cutoff.</p><a href="#ledger">Close details</a>';
    return;
  }
  region.innerHTML = `<div class="deal-source-title">
      <h3>${esc(edge.source)} → ${esc(edge.target)}</h3><a href="#ledger">Close details</a></div>
    <p>${esc(readable(edge.edge_type))} · ${amount(edge)} · ${esc(readable(edge.status))} · ${esc(edge.tier)}</p>
    <p><strong>${edge.headline ? billions(edge.weighted_central) + " modeled in proportional attribution" :
      esc(edge.analysis_note || "Excluded from headline")}</strong></p>
    <p>${esc(edge.amount_reading || readable(edge.basis))} · Disclosed ${esc(edge.disclosed_date)}
      ${edge.effective_date ? " · Effective by " + esc(edge.effective_date) : ""}
      ${edge.observation_group ? " · Linked observation " + esc(edge.observation_group) : ""}</p>
    <blockquote>“${esc(edge.quote)}”</blockquote>
    <p>${esc(edge.notes)} ${esc(edge.conditions)}</p>
    <p>${edge.source_section ? esc(edge.source_section) + " · " : ""}
      <a href="${esc(edge.url)}" target="_blank" rel="noopener">${esc(sourceName(edge))}</a>
      ${edge.accession ? " · " + esc(edge.accession) : ""}</p>`;
}

function renderLedger() {
  const L = S.ledger;
  const statuses = Array.from(new Set(L.edges.map(e => e.status))).sort();
  document.getElementById("ledStatus").innerHTML =
    '<option value="">All</option>' + statuses.map(s => `<option>${esc(s)}</option>`).join("");
  document.getElementById("ledFamily").innerHTML =
    '<option value="">All</option>' + Object.entries(L.families)
      .map(([k, v]) => `<option value="${k}">${esc(v)}</option>`).join("");
  let sortKey = "high", sortDir = -1;
  const cols = [
    ["disclosed_date", "Disclosed", false], ["source", "From", false], ["target", "To", false],
    ["edge_type", "Type", false], ["high", "Amount", true], ["basis", "Basis", false],
    ["status", "Status", false], ["tier", "Tier", false], ["quote", "Evidence summary", false],
  ];
  function draw() {
    const term = document.getElementById("ledSearch").value.toLowerCase();
    const tier = document.getElementById("ledTier").value;
    const st = document.getElementById("ledStatus").value;
    const fam = document.getElementById("ledFamily").value;
    let rows = L.edges.filter(e =>
      (!tier || e.tier === tier) && (!st || e.status === st) && (!fam || e.family === fam) &&
      (!term || [e.source, e.target, e.edge_id, e.edge_type, e.quote, e.accession, e.notes, e.status]
        .join(" ").toLowerCase().includes(term)));
    rows.sort((a, b) => {
      const av = a[sortKey], bv = b[sortKey];
      if (typeof av === "number") return (av - bv) * sortDir;
      return String(av).localeCompare(String(bv)) * sortDir;
    });
    byId("ledCount").textContent = rows.length + " of " + L.edges.length + " reviewed observations";
    byId("ledgerTable").innerHTML = `<thead><tr>${cols.map(([k, label, num]) =>
        `<th scope="col" class="${num ? "num" : ""}" ${sortKey === k ? 'aria-sort="' +
          (sortDir < 0 ? "descending" : "ascending") + '"' : ""}>
          <button type="button" data-sort="${k}">${esc(label)}${sortKey === k ? (sortDir < 0 ? " ↓" : " ↑") : ""}</button></th>`
        ).join("")}</tr></thead><tbody>` +
      (rows.length ? rows.map(e => `<tr>
        <td>${esc(e.disclosed_date)}</td><td>${esc(e.source)}</td><td>${esc(e.target)}</td>
        <td>${esc(readable(e.edge_type))}</td><td class="num">${amount(e)}</td>
        <td>${esc(readable(e.basis))}</td><td>${esc(readable(e.status))}</td><td>${esc(e.tier)}</td>
        <td><a href="${edgeHref(e)}">${esc(e.amount_reading || e.quote)}</a>
          ${e.headline ? (e.observation_group ? '<div class="note">Active lifecycle observation</div>' : "") :
            '<div class="note unresolved">' + esc(e.analysis_note) + '</div>'}</td></tr>`).join("") :
        '<tr><td colspan="9">No disclosures match these filters. <button type="button" class="btn" id="clearLedger">Clear filters</button></td></tr>') + "</tbody>";
    byId("ledgerTable").querySelectorAll("[data-sort]").forEach(button => button.onclick = () => {
      const k = button.dataset.sort;
      if (k === sortKey) sortDir *= -1;
      else { sortKey = k; sortDir = k === "high" ? -1 : 1; }
      draw();
      byId("ledgerTable").querySelector('[data-sort="' + k + '"]').focus();
    });
    if (byId("clearLedger")) byId("clearLedger").onclick = () => {
      ["ledSearch", "ledTier", "ledStatus", "ledFamily"].forEach(id => { byId(id).value = ""; });
      draw();
      byId("ledSearch").focus();
    };
  }
  ["ledSearch", "ledTier", "ledStatus", "ledFamily"].forEach(id => {
    const el = document.getElementById(id);
    el.oninput = draw; el.onchange = draw;
  });
  draw();

  document.getElementById("backlogTable").innerHTML =
    `<thead><tr><th>Node</th><th>Metric</th><th>As of</th><th class="num">Amount</th>
      <th>Tier</th><th>Quote</th></tr></thead><tbody>` +
    L.backlog_rows.map(b => `<tr>
      <td>${esc(b.node)}</td><td class="mono">${esc(b.metric)}</td>
      <td class="mono">${esc(b.as_of_date)}</td>
      <td class="num">${b.amount_usd_low === b.amount_usd_high ? usd(b.amount_usd_high)
        : usd(b.amount_usd_low) + "&ndash;" + usd(b.amount_usd_high)}</td>
      <td><span class="tier ${esc(b.evidence_tier)}">${esc(b.evidence_tier)}</span></td>
      <td style="max-width:420px"><span style="font-style:italic">&ldquo;${esc(b.quote_snippet)}&rdquo;</span>
        <div class="note">${b.source_url ? `<a href="${esc(b.source_url)}" target="_blank" rel="noopener">source</a>` : ""}
        ${b.accession_no ? " &middot; " + esc(b.accession_no) : ""}
        ${b.notes ? "<br>" + esc(b.notes) : ""}</div></td></tr>`).join("") + "</tbody>";

  const v = L.validation || [];
  document.getElementById("validation").innerHTML = v.length
    ? `<p class="warn">${v.length} validation problems:</p><ul class="tight">${
        v.map(p => `<li class="mono">${esc(p)}</li>`).join("")}</ul>`
    : `<p><span class="tier T1">PASS</span> Every edge has a source URL and a quote
       under 25 words, every T1 edge has an accession number, no T4 rows exist, no
       self-edges, no duplicate ids, and no row has low above high.</p>`;
}

/* ================= METHOD ================= */
function renderMethod() {
  byId("paramTable").innerHTML = '<thead><tr><th scope="col">Evidence status</th><th scope="col" class="num">Direct funding</th>' +
    '<th scope="col" class="num">Proportional attribution</th><th scope="col" class="num">Funding-linked demand</th></tr></thead><tbody>' +
    Object.entries(S.ledger.status_weights).map(([status, weights]) =>
      '<tr><th scope="row">' + esc(readable(status)) + '</th>' +
      ["low", "central", "high"].map(key => '<td class="num">' + pct(weights[key], 0) + '</td>').join("") + '</tr>'
    ).join("") + '</tbody>';
  renderHistory();
  renderCoverage();
}

const evidencePanels = ["evidence", "graph", "suppliers", "cycles", "ledger"];
const panels = ["headline", "how", "stress", "news", "method", ...evidencePanels];
const rendered = new Set();
const aliases = { overview: "headline", "ai-workflow": "how", "money-flow": "graph" };

function route() {
  const [page, detail] = location.hash.slice(1).split("/");
  if (page === "main-content") return;
  const requested = page === "deal" ? "evidence" : aliases[page] || page;
  const active = panels.includes(requested) ? requested : "headline";
  const decoding = value => {
    try { return decodeURIComponent(value || ""); } catch { return ""; }
  };
  panels.forEach(name => byId("panel-" + name).classList.toggle("active", active === name));
  const evidence = evidencePanels.includes(active);
  byId("evidenceNav").hidden = !evidence;
  byId("evidenceNav").querySelectorAll("a").forEach(link => {
    if (link.hash === "#" + active) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  });
  const destination = evidence ? "evidence" : active === "news" ? "how" :
    ["headline", "method"].includes(active) ? "overview" : active;
  document.querySelectorAll("[data-destination]").forEach(link => {
    if (link.dataset.destination === destination) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  });
  if (!S.ledger) return;
  if (active === "evidence") renderDeal(decoding(detail));
  if (active === "ledger") {
    if (!rendered.has(active)) renderLedger();
    renderLedgerDetail(decoding(detail));
  }
  if (!rendered.has(active)) {
    rendered.add(active);
    if (active === "graph") {
      renderFeaturedLoop();
      renderGraphControls();
      const details = byId("fullNetwork");
      details.ontoggle = () => { if (details.open) drawGraph(); };
      if (details.open) drawGraph();
    }
    if (active === "suppliers") renderSuppliers();
    if (active === "cycles") renderCycles();
    if (active === "stress") renderStress();
    if (active === "news") renderNews();
    if (active === "method") renderMethod();
  }
  return active;
}

addEventListener("hashchange", () => {
  const active = route();
  if (!active) return;
  window.scrollTo(0, 0);
  const panel = byId("panel-" + active);
  panel.tabIndex = -1;
  panel.focus({preventScroll: true});
  if (active === "ledger" && !byId("ledgerDetail").hidden) {
    byId("ledgerDetail").scrollIntoView({block: "start"});
    byId("ledgerDetail").focus({preventScroll: true});
  }
});

function redraw() {
  const active = panels.find(p => byId("panel-" + p).classList.contains("active"));
  if (active === "graph" && byId("fullNetwork").open) drawGraph();
  if (active === "stress" && byId("stressAdvanced").open) renderAdvancedStress();
  if (active === "method") renderMethod();
  if (active === "cycles") renderCycles();
  if (active === "news") renderTimeline();
}

(function theme() {
  const key = "rt-theme";
  const saved = (() => { try { return localStorage.getItem(key); } catch { return null; } })();
  if (saved) document.documentElement.setAttribute("data-theme", saved);
  byId("themebtn").onclick = () => {
    const current = document.documentElement.getAttribute("data-theme");
    const dark = current ? current === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
    const next = dark ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", next);
    try { localStorage.setItem(key, next); } catch { /* private mode */ }
    if (S.ledger) redraw();
  };
})();

let resizeTimer;
addEventListener("resize", () => {
  clearTimeout(resizeTimer);
  resizeTimer = setTimeout(() => { if (S.ledger) redraw(); }, 180);
});

Promise.all([
  fetch("data/ledger.json").then(r => r.json()),
  fetch("data/metrics.json").then(r => r.json()),
  fetch("data/stress.json").then(r => r.json()),
  fetch("data/news.json").then(r => r.json()).catch(() => ({ counts: {}, items: [] })),
  fetch("data/history.json").then(r => r.json()).catch(() => ({ vintages: [] })),
  fetch("data/recorded_example.json").then(r => r.json()).catch(() => null),
]).then(([ledger, metrics, stress, news, history, example]) => {
  Object.assign(S, {ledger, metrics, stress, news, history});
  if (example) byId("recordedAgentItem").innerHTML = `<blockquote>“${esc(example.evidence_quote)}”</blockquote>
    <p><a href="${esc(example.source_url)}">OpenAI’s July 22, 2019 disclosure</a></p>`;
  byId("subline").textContent = "Research data loaded.";
  byId("footNote").textContent = `Research cutoff ${metrics.as_of} · Latest modeled source ${metrics.latest_source_date} · Site data built ${metrics.generated.slice(0, 10)} UTC`;
  renderHeadline();
  route();
}).catch(err => {
  byId("subline").classList.remove("sr-only");
  byId("subline").textContent = "Dashboard data unavailable. Serve the committed site with make serve and reload.";
  console.error(err);
});
})();
