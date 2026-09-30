// Forager frontend: onboarding -> shop with live recommendations.
// All session state lives here in memory and is sent to the stateless API.
"use strict";

const state = {
  meta: null,
  depts: [],        // chosen department ids, in preference order
  aisles: [],       // chosen aisle ids, in preference order
  cart: [],         // [{product_id, product_name, ...}] in the order added
  model: "hybrid",
  k: 10,
  recSeq: 0,
};

const SIGNALS = {
  onboarding: { label: "Onboarding answers", color: "var(--onboarding)" },
  basket: { label: "Basket co-occurrence", color: "var(--basket)" },
  content: { label: "Content similarity", color: "var(--content)" },
  popularity: { label: "Global popularity", color: "var(--popularity)" },
};

const $ = (id) => document.getElementById(id);
const el = (tag, attrs = {}, ...children) => {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") n.className = v;
    else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
    else if (v !== false && v != null) n.setAttribute(k, v === true ? "" : v);
  }
  for (const c of children.flat()) if (c != null) n.append(c);
  return n;
};

async function api(path, body) {
  const res = await fetch(path, body === undefined ? {} : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  if (!res.ok) {
    let msg = res.statusText;
    try { msg = (await res.json()).detail || msg; } catch (_) { /* keep statusText */ }
    throw new Error(typeof msg === "string" ? msg : JSON.stringify(msg));
  }
  return res.json();
}

function toast(msg) {
  const t = $("toast");
  t.textContent = msg; t.hidden = false;
  clearTimeout(toast._t); toast._t = setTimeout(() => (t.hidden = true), 3500);
}

// department -> stable colour for the product avatar
function deptColor(id) {
  const hue = (id * 47) % 360;
  return `hsl(${hue} 45% 45%)`;
}
const deptName = (id) => state.meta.departments.find((d) => d.department_id === id)?.department ?? "?";
const aisleName = (id) => state.meta.aisles.find((a) => a.aisle_id === id)?.aisle ?? "?";

// ------------------------------------------------------------------ onboarding
function toggle(list, id, max, what) {
  const i = list.indexOf(id);
  if (i >= 0) list.splice(i, 1);
  else if (list.length < max) list.push(id);
  else toast(`You can pick at most ${max} ${what}. Remove one first.`);
}

function chip(label, id, chosen, onClick, dim = false) {
  const rank = chosen.indexOf(id);
  return el("button", {
    class: `chip${rank >= 0 ? " selected" : ""}${dim ? " dim" : ""}`,
    "aria-pressed": rank >= 0 ? "true" : "false", onclick: onClick,
  }, rank >= 0 ? el("span", { class: "rank" }, String(rank + 1)) : null, label);
}

function renderOnboarding() {
  const { max_departments: maxD, max_aisles: maxA } = state.meta.limits;
  $("dept-count").textContent = `${state.depts.length} / ${maxD}`;
  $("aisle-count").textContent = `${state.aisles.length} / ${maxA}`;

  $("dept-grid").replaceChildren(...state.meta.departments.map((d) =>
    chip(d.department, d.department_id, state.depts,
      () => { toggle(state.depts, d.department_id, maxD, "departments"); renderOnboarding(); })));

  const f = $("aisle-filter").value.trim().toLowerCase();
  const inChosen = (a) => state.depts.includes(a.department_id);
  const aisles = state.meta.aisles
    .filter((a) => !f || a.aisle.toLowerCase().includes(f) || state.aisles.includes(a.aisle_id))
    .sort((a, b) => (inChosen(b) - inChosen(a)) ||
      (state.depts.indexOf(a.department_id) - state.depts.indexOf(b.department_id)) ||
      a.aisle.localeCompare(b.aisle));
  $("aisle-grid").replaceChildren(...aisles.map((a) =>
    chip(a.aisle, a.aisle_id, state.aisles,
      () => { toggle(state.aisles, a.aisle_id, maxA, "aisles"); renderOnboarding(); },
      state.depts.length > 0 && !inChosen(a) && !state.aisles.includes(a.aisle_id))));
}

function showShop() {
  $("onboarding").hidden = true;
  $("shop").hidden = false;
  $("edit-prefs").hidden = false;
  $("new-session").hidden = false;
  renderPrefs();
  renderCart();
  refreshRecs();
  runSearch();
}

function showOnboarding() {
  $("shop").hidden = true;
  $("onboarding").hidden = false;
  $("edit-prefs").hidden = true;
  renderOnboarding();
}

function renderPrefs() {
  const tags = (ids, name) => ids.map((id, i) => el("span", { class: "tag" }, `${i + 1}. ${name(id)}`));
  const box = $("prefs-summary");
  if (!state.depts.length && !state.aisles.length) {
    box.replaceChildren(el("span", { class: "muted" }, "Skipped. At stage 0 you'll see global best-sellers."));
    return;
  }
  box.replaceChildren(
    el("div", {}, el("span", { class: "muted" }, "Departments: "), ...tags(state.depts, deptName)),
    el("div", {}, el("span", { class: "muted" }, "Aisles: "), ...tags(state.aisles, aisleName)),
  );
}

// ------------------------------------------------------------------ products
function productRow(p, { rank, reason } = {}) {
  const inCart = state.cart.some((c) => c.product_id === p.product_id);
  const info = el("div", {},
    el("div", { class: "pname" }, p.product_name),
    el("div", { class: "pmeta" }, `${p.aisle} · ${p.department}`),
    reason ? el("div", { class: "reason" },
      el("span", { class: "dot", style: `background:${SIGNALS[reason.signal]?.color}` }), reason.text) : null);
  return el("li", { class: "product" },
    rank != null ? el("span", { class: "rnum" }, String(rank)) : null,
    el("span", { class: "avatar", style: `background:${deptColor(p.department_id)}`, "aria-hidden": "true" },
      p.product_name.trim()[0]?.toUpperCase() ?? "?"),
    info,
    el("button", {
      class: "add", disabled: inCart, "aria-label": `Add ${p.product_name} to basket`,
      onclick: () => addToCart(p),
    }, inCart ? "✓" : "Add"));
}

let searchTimer;
async function runSearch() {
  const q = $("search").value;
  const dept = $("filter-dept").value;
  const params = new URLSearchParams({ q, limit: "25" });
  if (dept) params.set("department_id", dept);
  try {
    const { items } = await api(`/api/products/search?${params}`);
    $("search-results").replaceChildren(...(items.length ? items.map((p) => productRow(p))
      : [el("li", { class: "muted small" }, "No products match.")]));
  } catch (e) { toast(`Search failed: ${e.message}`); }
}

// ------------------------------------------------------------------ cart
function addToCart(p) {
  if (state.cart.some((c) => c.product_id === p.product_id)) return;
  state.cart.push(p);
  renderCart(); refreshRecs(); runSearch();
}
function removeFromCart(pid) {
  state.cart = state.cart.filter((c) => c.product_id !== pid);
  renderCart(); refreshRecs(); runSearch();
}
function renderCart() {
  $("cart-count").textContent = String(state.cart.length);
  $("cart-empty").hidden = state.cart.length > 0;
  $("cart-list").replaceChildren(...state.cart.map((p) => el("li", {},
    el("div", { class: "cart-item" },
      el("div", {}, el("div", { class: "pname" }, p.product_name),
        el("div", { class: "pmeta" }, p.aisle)),
      el("button", { class: "remove", "aria-label": `Remove ${p.product_name}`,
        onclick: () => removeFromCart(p.product_id) }, "✕")))));
}

// ------------------------------------------------------------------ recommendations
function stageText(stage, weights) {
  const main = Object.entries(weights).sort((a, b) => b[1] - a[1])[0]?.[0];
  if (stage === 0) {
    return main === "onboarding" ? "Empty basket, so recommendations come from your onboarding answers."
      : "Empty basket. This model shows global best-sellers.";
  }
  const n = `${stage} item${stage > 1 ? "s" : ""} in the basket`;
  if (main === "basket") return `${n}, so recommendations now come from what's often bought with them.`;
  if (main === "onboarding") return `${n}. This model ignores the basket and keeps using onboarding answers.`;
  return `${n}. This model shows global best-sellers.`;
}

function renderWeights(weights) {
  const entries = Object.entries(weights).filter(([, w]) => w > 0);
  $("weight-bar").replaceChildren(...entries.map(([k, w]) =>
    el("span", { style: `width:${w * 100}%;background:${SIGNALS[k].color}`, title: `${SIGNALS[k].label}: ${Math.round(w * 100)}%` })));
  $("weight-legend").replaceChildren(...entries.map(([k, w]) =>
    el("span", {}, el("span", { class: "dot", style: `background:${SIGNALS[k].color}` }),
      `${SIGNALS[k].label} ${Math.round(w * 100)}%`)));
}

async function refreshRecs() {
  const seq = ++state.recSeq;
  $("rec-list").classList.add("loading");
  try {
    const r = await api("/api/recommend", {
      onboarding: { departments: state.depts, aisles: state.aisles },
      cart: state.cart.map((c) => c.product_id), k: state.k, model: state.model,
    });
    if (seq !== state.recSeq) return; // a newer request is on its way
    $("stage-badge").textContent = `Stage ${r.stage}`;
    $("stage-text").textContent = stageText(r.stage, r.weights);
    $("latency").textContent = `${r.elapsed_ms} ms`;
    renderWeights(r.weights);
    $("rec-list").replaceChildren(...r.items.map((p) => productRow(p, { rank: p.rank, reason: p.reason })));
  } catch (e) {
    toast(`Could not get recommendations: ${e.message}`);
  } finally {
    if (seq === state.recSeq) $("rec-list").classList.remove("loading");
  }
}

// ------------------------------------------------------------------ boot
async function init() {
  try {
    state.meta = await api("/api/meta");
  } catch (e) {
    document.body.replaceChildren(el("p", { style: "padding:2rem" },
      `Could not reach the API (${e.message}). Is the server running?`));
    return;
  }
  $("model-select").replaceChildren(...state.meta.models.map((m) =>
    el("option", { value: m.id, title: m.description }, m.label)));
  $("model-select").addEventListener("change", (e) => { state.model = e.target.value; refreshRecs(); });

  $("filter-dept").append(...state.meta.departments.map((d) =>
    el("option", { value: d.department_id }, d.department)));
  $("filter-dept").addEventListener("change", runSearch);
  $("search").addEventListener("input", () => { clearTimeout(searchTimer); searchTimer = setTimeout(runSearch, 150); });
  $("aisle-filter").addEventListener("input", renderOnboarding);

  $("start-shopping").addEventListener("click", () => {
    if (!state.depts.length && !state.aisles.length) {
      toast("Pick at least one department or aisle, or press Skip.");
      return;
    }
    showShop();
  });
  $("skip-onb").addEventListener("click", () => { state.depts = []; state.aisles = []; showShop(); });
  $("edit-prefs").addEventListener("click", showOnboarding);
  $("new-session").addEventListener("click", () => {
    state.depts = []; state.aisles = []; state.cart = [];
    $("new-session").hidden = true;
    showOnboarding();
  });
  renderOnboarding();
}

init();
