'use strict';
// Forager front end. The server is stateless: the browser keeps the preferences, the basket and the
// favourites (in localStorage) and sends preferences and basket with every /api/recommend call.
// Rankings always come from the server as they are. Quantities and prices are shop features only:
// the recommender sees each basket item once, in the order it was added.

const $ = id => document.getElementById(id);
const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const NICE = {'Dairy Eggs': 'Dairy & eggs', 'Meat Seafood': 'Meat & seafood', 'Dry Goods Pasta': 'Pasta & grains',
  'Personal Care': 'Personal care', 'Canned Goods': 'Canned goods'};
const nice = s => NICE[s] || s;
const money = x => '$' + (Number(x) || 0).toFixed(2);
const HIDDEN_DEPARTMENTS = ['missing', 'other'];
const DISCOVER_K = 10;          // the model's top 10, as evaluated in the thesis (Recall@10)
const BROWSE_PAGE = 20;
const STORE_KEY = 'forager.shop.v1';
const VIEWS = ['discover', 'browse', 'favourites', 'product', 'review', 'research'];
const SHOP_VIEWS = ['discover', 'browse', 'favourites'];

const state = {
  meta: null, view: 'discover',
  cart: [],                     // [{product, qty}] in the order items were first added
  favourites: [],               // [product]
  recent: [],                   // [product] most recently viewed first
  lists: [],                    // saved shopping lists [{name, items: [{id, qty}]}]
  ticked: new Set(), shopMode: false,   // shopping-list mode on the review page
  departments: [], aisles: [], draft: [], draftAisles: [], allDepts: false,
  items: [], recommendations: [], newIds: new Set(), browseLimit: BROWSE_PAGE, seq: 0, researchSeq: 0, reviewSeq: 0,
  products: new Map(),
  deptFilter: '', aisleFilter: '', filters: new Set(), sort: 'popular',   // browse
  prevView: 'discover', productId: null, productSeq: 0, shelvesSeq: 0, suggestSeq: 0, suggestions: [], suggestIndex: -1,
};
let toastTimer, searchTimer, dialogReturn;

// ------------------------------------------------------------------ helpers
function productArt(p, size = 50) {
  const icon = iconName(p.product_name, p.aisle, p.department);
  const [bg, fg] = tone(p.department, /\blimes?\b/i.test(p.product_name) ? '' : icon);
  return {style: `background:${bg};color:${fg}`, svg: iconSVG(icon, size)};
}
// Department picture: a Wikimedia Commons photo when scripts/fetch_department_photos.py has been run,
// otherwise the department's line icon. Product cards always use icons.
function deptPhoto(d) {
  return typeof DEPARTMENT_PHOTOS === 'undefined' ? null : DEPARTMENT_PHOTOS[d.department.toLowerCase()] || null;
}
function deptThumb(d, size = 24) {
  const photo = deptPhoto(d);
  if (photo) return `<span class="thumb photo"><img src="${esc(photo.src)}" alt="" title="${esc(photo.credit)}" loading="lazy"></span>`;
  const [bg, fg] = tone(d.department);
  return `<span class="thumb" style="background:${bg};color:${fg}">${iconSVG(DEPARTMENT_ICONS[d.department.toLowerCase()] || 'basket', size)}</span>`;
}
function thumb(p) {
  const a = productArt(p, 22);
  return `<span class="thumb" style="${a.style}">${a.svg}</span>`;
}
const priceOf = p => p.price?.price ?? 0;
const unitOf = p => p.price?.unit ?? '';
function toast(message) {
  $('toast').textContent = message;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { $('toast').textContent = ''; }, 3000);
}
async function api(path, body) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 20000);
  try {
    const options = body ? {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)} : {};
    const r = await fetch(path, {signal: controller.signal, ...options});
    if (!r.ok) throw new Error('Request failed');
    return await r.json();
  } finally {
    clearTimeout(timer);
  }
}
function request(model = 'hybrid', k = DISCOVER_K) {
  return {onboarding: {departments: [...state.departments], aisles: [...state.aisles]},
          cart: state.cart.map(line => line.product.product_id), model, k};
}
function remember(items) { items.forEach(p => state.products.set(p.product_id, p)); }
const line = id => state.cart.find(l => l.product.product_id === id);
const isFav = id => state.favourites.some(p => p.product_id === id);
const hasPrefs = () => state.departments.length > 0 || state.aisles.length > 0;
const itemCount = () => state.cart.reduce((n, l) => n + l.qty, 0);
const subtotal = () => state.cart.reduce((sum, l) => sum + l.qty * priceOf(l.product), 0);

// ------------------------------------------------------------------ saved between visits
function save() {
  try {
    localStorage.setItem(STORE_KEY, JSON.stringify({
      cart: state.cart.map(l => ({id: l.product.product_id, qty: l.qty})),
      favourites: state.favourites.map(p => p.product_id),
      recent: state.recent.map(p => p.product_id),
      lists: state.lists, ticked: [...state.ticked], shopMode: state.shopMode,
      departments: state.departments, aisles: state.aisles,
    }));
  } catch (e) { /* private mode: the shop still works, it just forgets on reload */ }
}
async function restore() {
  let saved;
  try { saved = JSON.parse(localStorage.getItem(STORE_KEY) || 'null'); } catch (e) { saved = null; }
  if (!saved) return;
  const known = (ids, valid) => (Array.isArray(ids) ? ids : []).filter(id => valid.has(id));
  state.departments = known(saved.departments, new Set(state.meta.departments.map(d => d.department_id))).slice(0, 3);
  state.aisles = known(saved.aisles, new Set(state.meta.aisles.map(a => a.aisle_id))).slice(0, 5);
  const lists = (Array.isArray(saved.lists) ? saved.lists : []).filter(l => l && Array.isArray(l.items));
  const ids = [...new Set([...(saved.cart || []).map(l => l.id), ...(saved.favourites || []), ...(saved.recent || []),
    ...lists.flatMap(l => l.items.map(i => i.id))])].filter(Number.isInteger);
  // products are re-read from the server, so stale ids (another model bundle) are dropped quietly
  const found = await Promise.all(ids.map(id => api('/api/products/' + id).catch(() => null)));
  remember(found.filter(Boolean));
  state.cart = (saved.cart || []).filter(l => state.products.has(l.id))
    .map(l => ({product: state.products.get(l.id), qty: Math.max(1, Math.min(99, Number(l.qty) || 1))}));
  state.favourites = (saved.favourites || []).filter(id => state.products.has(id)).map(id => state.products.get(id));
  state.recent = (saved.recent || []).filter(id => state.products.has(id)).map(id => state.products.get(id));
  state.lists = lists.map(l => ({name: String(l.name || 'Shopping list'),
    items: l.items.filter(i => state.products.has(i.id)).map(i => ({id: i.id, qty: Math.max(1, Math.min(99, Number(i.qty) || 1))}))}))
    .filter(l => l.items.length);
  state.ticked = new Set((saved.ticked || []).filter(id => state.cart.some(l => l.product.product_id === id)));
  state.shopMode = !!saved.shopMode && state.cart.length > 0;
}

// ------------------------------------------------------------------ loading placeholders
function skeletons(n) {
  return '<div class="skeleton-card" aria-hidden="true"><div class="sk-art"></div><div class="sk-line w50"></div><div class="sk-line w90"></div><div class="sk-line w70"></div><div class="sk-foot"><div class="sk-line w30"></div><div class="sk-btn"></div></div></div>'.repeat(n);
}

// ------------------------------------------------------------------ product cards
function stepper(p, small = false) {
  const l = line(p.product_id);
  return `<div class="stepper ${small ? 'small' : ''}" role="group" aria-label="Quantity of ${esc(p.product_name)}">
    <button data-dec="${p.product_id}" aria-label="${l.qty === 1 ? 'Remove' : 'One less'} ${esc(p.product_name)}">${l.qty === 1 ? iconSVG('trash', 15) : '−'}</button>
    <span class="qty-value" aria-live="polite">${l.qty}</span>
    <button data-inc="${p.product_id}" aria-label="One more ${esc(p.product_name)}" ${l.qty >= 99 ? 'disabled' : ''}>+</button></div>`;
}
function buyControl(p) {
  return line(p.product_id) ? stepper(p)
    : `<button class="add" data-add="${p.product_id}" aria-label="Add ${esc(p.product_name)}">+ Add</button>`;
}
function card(p, {reason = state.view === 'discover', fresh = false} = {}) {
  const art = productArt(p);
  const fav = isFav(p.product_id);
  const badge = fresh ? '<span class="product-badge new-badge">New</span>'
    : /organic/i.test(p.product_name) ? '<span class="product-badge">Organic</span>' : '';
  return `<article class="product ${fresh ? 'new' : ''}" data-pid="${p.product_id}">
    <div class="product-art" style="${art.style}" data-open="${p.product_id}">${art.svg}${badge}
      <button class="fav ${fav ? 'on' : ''}" data-fav="${p.product_id}" aria-pressed="${fav}"
        aria-label="${fav ? 'Remove from' : 'Save to'} favourites: ${esc(p.product_name)}">${heart(fav)}</button></div>
    <div class="product-info">
      <div class="product-category">${esc(p.aisle)}</div>
      <h3><button class="name-link" data-open="${p.product_id}">${esc(p.product_name)}</button></h3>
      ${reason && p.reason ? `<p class="reason">${esc(p.reason.text)}</p>` : ''}
      <div class="buy-row">
        <div class="price"><strong>${money(priceOf(p))}</strong><span>${esc(unitOf(p))}</span></div>
        <div class="buy" data-buy="${p.product_id}">${buyControl(p)}</div>
      </div>
    </div>
  </article>`;
}
function heart(on) {
  return `<svg viewBox="0 0 24 24" width="18" height="18" fill="${on ? 'currentColor' : 'none'}" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round" aria-hidden="true"><path d="M12 20s-7.5-4.6-7.5-10.2A4.3 4.3 0 0 1 12 7.2a4.3 4.3 0 0 1 7.5 2.6C19.5 15.4 12 20 12 20z"/></svg>`;
}
// Refresh only the buy buttons and hearts, so a quantity change does not redraw (or re-rank) anything.
function refreshControls() {
  document.querySelectorAll('[data-buy]').forEach(el => {
    const p = state.products.get(Number(el.dataset.buy));
    if (p) el.innerHTML = buyControl(p);
  });
  const pdFav = document.querySelector('.pd-fav');
  if (pdFav) {
    const on = isFav(Number(pdFav.dataset.fav));
    pdFav.innerHTML = `${heart(on)} ${on ? 'Saved to favourites' : 'Save to favourites'}`;
  }
  document.querySelectorAll('button.fav').forEach(b => {
    const id = Number(b.dataset.fav), on = isFav(id), p = state.products.get(id);
    b.classList.toggle('on', on);
    b.setAttribute('aria-pressed', on);
    b.setAttribute('aria-label', `${on ? 'Remove from' : 'Save to'} favourites: ${p?.product_name ?? ''}`);
    b.innerHTML = heart(on);
  });
}

const SORTS = {
  'price-asc': (a, b) => priceOf(a) - priceOf(b),
  'price-desc': (a, b) => priceOf(b) - priceOf(a),
  name: (a, b) => a.product_name.localeCompare(b.product_name),
};
function renderProducts() {
  const browse = state.view === 'browse';
  let items = browse ? state.items : state.view === 'favourites' ? state.favourites : state.recommendations;
  if (browse && SORTS[state.sort]) items = [...items].sort(SORTS[state.sort]);
  const limit = browse ? state.browseLimit : state.view === 'favourites' ? items.length : DISCOVER_K;
  $('products').setAttribute('aria-busy', 'false');
  const empty = state.view === 'favourites'
    ? `<div class="empty"><strong>No favourites yet</strong>Tap the heart on any product to save it here.<br>
       <button class="secondary" data-view="browse">Browse products</button></div>`
    : `<div class="empty"><strong>No products found</strong>Try another product name, department or filter.<br>
       <button class="secondary" data-action="reset-search">Show all products</button></div>`;
  $('products').innerHTML = items.length
    ? items.slice(0, limit).map(p => card(p, {fresh: state.newIds.has(p.product_id) && state.view === 'discover'})).join('')
    : empty;
  $('more').hidden = !browse || items.length <= limit;
  $('result-note').textContent = browse && items.length
    ? `Showing ${Math.min(limit, items.length)} of ${items.length}${items.length === 100
        ? ' top matches. Narrow your search for more specific results.' : ' matches'}` : '';
}

async function loadProducts(change = '') {
  const seq = ++state.seq;
  if (state.view === 'favourites') { updateHeadings(); renderProducts(); renderSavedLists(); return; }
  const browse = state.view === 'browse';
  if (!browse && state.view !== 'discover') return;
  $('products').setAttribute('aria-busy', 'true');
  if (!change) $('products').innerHTML = skeletons(5);
  $('more').hidden = true;
  try {
    if (browse) {
      // filters are extra search words, so the server matches them like any other word
      const q = [$('search').value.trim(), ...state.filters].filter(Boolean).join(' ');
      const params = new URLSearchParams({q, limit: '100'});
      if (state.deptFilter) params.set('department_id', state.deptFilter);
      if (state.aisleFilter) params.set('aisle_id', state.aisleFilter);
      const r = await api('/api/products/search?' + params);
      if (seq !== state.seq) return;
      state.items = r.items;
      remember(r.items);
      updateHeadings();
    } else {
      const r = await api('/api/recommend', request());
      if (seq !== state.seq) return;
      const old = new Set(state.recommendations.map(x => x.product_id));
      state.newIds = new Set(change ? r.items.filter(x => !old.has(x.product_id)).map(x => x.product_id) : []);
      state.recommendations = r.items;
      remember(r.items);
      const n = state.newIds.size;
      $('update-banner').textContent = change
        ? `${change} ${n ? `${n} new ${n === 1 ? 'suggestion is' : 'suggestions are'} marked below.` : 'Your suggestions have been refreshed.'}` : '';
      updateHeadings();
      if (!change) loadShelves();
    }
    renderProducts();
  } catch (e) {
    if (seq !== state.seq) return;
    $('products').setAttribute('aria-busy', 'false');
    $('products').innerHTML = `<div class="empty"><strong>We couldn’t load the products</strong>
      Check that the local server is running, then try again.<br><button class="secondary" data-action="retry">Try again</button></div>`;
  }
}

function updateHeadings() {
  const v = state.view;
  const dept = state.meta.departments.find(d => d.department_id === Number(state.deptFilter));
  const aisle = state.meta.aisles.find(a => a.aisle_id === Number(state.aisleFilter));
  const query = $('search').value.trim();
  const [kicker, title, description] = v === 'browse'
    ? [aisle ? nice(dept?.department ?? '') : dept ? 'Department' : 'All products',
       query ? `Results for “${query}”` : aisle ? aisle.aisle : dept ? nice(dept.department) : 'Browse the store',
       query && (aisle || dept) ? `In ${aisle ? aisle.aisle : nice(dept.department)}.`
         : 'Search above, or pick a department and aisle on the left. Best-sellers come first.']
    : v === 'favourites'
      ? ['Saved', 'Your favourites', 'Products you saved with the heart. They stay here between visits.']
      : state.cart.length
        ? ['Recommended', 'Goes well with your basket', 'Based on your basket and what other shoppers bought with it.']
        : hasPrefs()
          ? ['Recommended', 'Picked for you', 'Best-sellers from the departments and aisles you chose.']
          : ['Recommended', 'Popular right now', 'Best-sellers to get you started. Suggestions change as you fill your basket.'];
  $('section-kicker').textContent = kicker;
  $('section-title').textContent = title;
  $('section-description').textContent = description;
  $('preferences-label').textContent = hasPrefs() ? 'Edit preferences' : 'Set preferences';
  $('preferences-label').hidden = v === 'favourites';
  $('browse-tools').hidden = v !== 'browse';
  $('dept-nav').hidden = v !== 'browse';
  $('shop-layout').classList.toggle('with-nav', v === 'browse');
  $('shelves').hidden = v !== 'discover';
  if (v !== 'favourites') $('saved-lists').hidden = true;
  $('update-banner').hidden = v !== 'discover';
  if (v === 'browse') renderDeptNav();
}

// ------------------------------------------------------------------ basket
function basketLines(small = true) {
  return state.cart.map(({product: p, qty}) => `<div class="basket-item">${thumb(p)}
    <div class="basket-main">
      <p>${esc(p.product_name)}</p>
      <small>${money(priceOf(p))} · ${esc(unitOf(p))}</small>
      <div class="basket-row">${stepper(p, small)}<strong class="line-total">${money(qty * priceOf(p))}</strong></div>
    </div>
    <button class="icon-button remove" data-remove="${p.product_id}" aria-label="Remove ${esc(p.product_name)}">×</button></div>`).join('');
}
function basketHTML() {
  const n = itemCount();
  return `<div class="basket-title"><h2>Basket</h2><span class="count-pill">${n} ${n === 1 ? 'item' : 'items'}</span></div>
    ${state.cart.length
      ? `<div class="basket-items">${basketLines()}</div>
         <div class="subtotal"><span>Subtotal</span><strong>${money(subtotal())}</strong></div>
         <button class="primary" data-action="finish">Review basket</button>
         <button class="text-button clear" data-action="clear">Clear basket</button>`
      : `<div class="basket-empty">${iconSVG('basket', 40)}<strong>Your basket is empty</strong>
         <p>Add an item to see what usually goes with it.</p></div>`}`;
}
function renderBasket() {
  const html = basketHTML();
  $('desktop-basket').innerHTML = html;
  $('mobile-basket').innerHTML = html;
  const count = $('header-count');
  if (count.textContent !== String(itemCount())) {
    count.textContent = itemCount();
    count.classList.remove('bump');
    void count.offsetWidth;   // restart the animation
    count.classList.add('bump');
  }
  $('fav-count').textContent = state.favourites.length;
  $('fav-count').hidden = !state.favourites.length;
  $('mobile-bar').hidden = !state.cart.length;
  $('mobile-bar-text').innerHTML = `<strong>${money(subtotal())}</strong> · ${itemCount()} ${itemCount() === 1 ? 'item' : 'items'}`;
  if (state.view === 'review') renderReview();
}
// A small picture of the product flies into the basket button when it is added.
function flyToBasket(fromEl, id) {
  const p = state.products.get(id);
  if (!p || !fromEl || matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  const bar = $('mobile-bar');
  const target = (!bar.hidden && bar.offsetParent) ? bar : document.querySelector('.basket-link');
  const a = fromEl.getBoundingClientRect(), b = target.getBoundingClientRect();
  const dot = document.createElement('div');
  dot.className = 'fly';
  dot.innerHTML = thumb(p);
  dot.style.left = `${a.left + a.width / 2 - 20}px`;
  dot.style.top = `${a.top + a.height / 2 - 20}px`;
  document.body.appendChild(dot);
  const dx = b.left + b.width / 2 - (a.left + a.width / 2), dy = b.top + b.height / 2 - (a.top + a.height / 2);
  dot.animate([{transform: 'translate(0,0) scale(1)', opacity: 1},
               {transform: `translate(${dx * .5}px, ${dy * .5 - 60}px) scale(.9)`, opacity: 1, offset: .5},
               {transform: `translate(${dx}px, ${dy}px) scale(.35)`, opacity: .2}],
              {duration: 650, easing: 'cubic-bezier(.5,0,.3,1)'}).onfinish = () => dot.remove();
}

// Adding or removing a product changes the basket the recommender sees, so suggestions refresh.
// Changing a quantity does not.
function changeCart(id, delta) {
  const p = state.products.get(id);
  if (!p) return;
  const l = line(id);
  let membership = false;
  if (!l && delta > 0) { state.cart.push({product: p, qty: 1}); membership = true; }
  else if (l) {
    l.qty = Math.min(99, l.qty + delta);
    if (l.qty <= 0 || delta === -Infinity) {
      state.cart = state.cart.filter(x => x !== l);
      state.ticked.delete(id);
      membership = true;
    }
  } else return;
  save();
  renderBasket();
  refreshControls();
  if (!membership) return;
  updateHero();
  const added = !!line(id);
  toast(`${p.product_name} ${added ? 'added to basket' : 'removed'}.`);
  if (state.view === 'research') loadResearch();
  else if (state.view === 'discover') loadProducts(`${added ? 'Added' : 'Removed'} ${p.product_name}.`);
  else if (state.view === 'review') loadForgotten();
}
function clearCart() {
  if (!state.cart.length) return;
  state.cart = [];
  state.ticked.clear();
  state.shopMode = false;
  save();
  renderBasket();
  refreshControls();
  toast('Basket cleared.');
  updateHero();
  if (state.view === 'discover') loadProducts('Basket cleared.');
  if (state.view === 'research') loadResearch();
}
function toggleFav(id) {
  const p = state.products.get(id);
  if (!p) return;
  state.favourites = isFav(id) ? state.favourites.filter(x => x.product_id !== id) : [...state.favourites, p];
  save();
  renderBasket();
  if (state.view === 'favourites') renderProducts(); else refreshControls();
  toast(isFav(id) ? `${p.product_name} saved to favourites.` : `${p.product_name} removed from favourites.`);
}

// ------------------------------------------------------------------ review page
function renderReview() {
  const n = itemCount();
  $('review-sub').textContent = n ? `${n} ${n === 1 ? 'item' : 'items'} from ${state.cart.length} ${state.cart.length === 1 ? 'product' : 'products'}, grouped by department.`
    : 'Your basket is empty.';
  const groups = new Map();
  state.cart.forEach(l => {
    const d = nice(l.product.department);
    if (!groups.has(d)) groups.set(d, []);
    groups.get(d).push(l);
  });
  let i = 0;
  $('review-list').innerHTML = state.cart.length ? [...groups].map(([dept, lines]) => `<section class="review-group">
      <h2>${esc(dept)}</h2>
      ${lines.map(({product: p, qty}) => `<div class="review-row ${state.shopMode ? 'shopping' : ''} ${state.ticked.has(p.product_id) ? 'done' : ''}">
        ${state.shopMode
          ? `<button class="tick" data-tick="${p.product_id}" role="checkbox" aria-checked="${state.ticked.has(p.product_id)}"
              aria-label="Got ${esc(p.product_name)}">${state.ticked.has(p.product_id) ? '✓' : ''}</button>`
          : `<span class="review-index">${++i}.</span>`}${thumb(p)}
        <div class="review-name"><strong>${esc(p.product_name)}</strong><small>${esc(p.aisle)} · ${money(priceOf(p))} (${esc(unitOf(p))})</small></div>
        ${stepper(p, true)}
        <strong class="line-total">${money(qty * priceOf(p))}</strong>
        <button class="icon-button remove" data-remove="${p.product_id}" aria-label="Remove ${esc(p.product_name)}">×</button>
      </div>`).join('')}</section>`).join('')
    : `<div class="empty"><strong>Your basket is empty</strong>Add a few products and come back here to check them.<br>
       <button class="secondary" data-view="discover">Start shopping</button></div>`;
  const ticked = state.cart.filter(l => state.ticked.has(l.product.product_id)).length;
  $('review-summary').innerHTML = `<h2>Summary</h2>
    <div class="summary-row"><span>Items</span><span>${n}</span></div>
    ${state.shopMode ? `<div class="summary-row"><span>Ticked off</span><span>${ticked} of ${state.cart.length}</span></div>
      <div class="progress" role="progressbar" aria-valuemin="0" aria-valuemax="${state.cart.length}" aria-valuenow="${ticked}">
        <span style="width:${state.cart.length ? ticked / state.cart.length * 100 : 0}%"></span></div>` : ''}
    <div class="summary-row total"><span>Estimated total</span><strong>${money(subtotal())}</strong></div>
    <button class="primary" data-action="shop-mode" ${n ? '' : 'disabled'} aria-pressed="${state.shopMode}">
      ${state.shopMode ? 'Done shopping' : 'Start shopping list'}</button>
    <div class="summary-actions">
      <button class="secondary" data-action="save-list" ${n ? '' : 'disabled'}>Save list</button>
      <button class="secondary" data-action="download" ${n ? '' : 'disabled'}>Download</button>
      <button class="secondary" data-action="print" ${n ? '' : 'disabled'}>Print</button>
    </div>
    <button class="text-button clear" data-action="clear" ${n ? '' : 'disabled'}>Clear basket</button>
    <p class="small">This demo does not take orders or payments.</p>`;
  $('forgotten-section').hidden = !state.cart.length;
}
function toggleTick(id) {
  if (state.ticked.has(id)) state.ticked.delete(id); else state.ticked.add(id);
  save();
  renderReview();
  if (state.cart.length && state.cart.every(l => state.ticked.has(l.product.product_id))) toast('Everything is ticked off. Nice shop!');
}
function saveList() {
  if (!state.cart.length) return;
  const date = new Date().toLocaleDateString(undefined, {day: 'numeric', month: 'short'});
  const name = `${nice(state.cart[0].product.department)} and more · ${date}`;
  state.lists = [{name, items: state.cart.map(l => ({id: l.product.product_id, qty: l.qty}))}, ...state.lists].slice(0, 8);
  save();
  toast('List saved. Find it under Favourites.');
}
// Shopping a saved list again adds its products in their original order, so the recommender
// reacts to them exactly as if they had been added by hand.
function loadList(i) {
  const list = state.lists[i];
  if (!list) return;
  let added = 0;
  list.items.forEach(({id, qty}) => {
    const l = line(id);
    if (l) l.qty = Math.min(99, Math.max(l.qty, qty));
    else { state.cart.push({product: state.products.get(id), qty}); added++; }
  });
  save();
  renderBasket();
  refreshControls();
  updateHero();
  toast(`${added} ${added === 1 ? 'product' : 'products'} from “${list.name}” added to your basket.`);
  if (state.view === 'discover') loadProducts(`Added the list “${list.name}”.`);
}
function deleteList(i) {
  state.lists.splice(i, 1);
  save();
  renderSavedLists();
  toast('List deleted.');
}
function renderSavedLists() {
  const show = state.view === 'favourites' && state.lists.length > 0;
  $('saved-lists').hidden = !show;
  if (!show) return;
  $('saved-lists').innerHTML = `<h2>Saved lists</h2>${state.lists.map((l, i) => {
    const products = l.items.map(it => state.products.get(it.id));
    const total = l.items.reduce((sum, it) => sum + it.qty * priceOf(state.products.get(it.id)), 0);
    return `<div class="saved-list"><div class="list-thumbs">${products.slice(0, 4).map(thumb).join('')}</div>
      <div class="list-info"><strong>${esc(l.name)}</strong><small>${l.items.length} products · ${money(total)}</small></div>
      <button class="primary" data-load-list="${i}">Shop this list again</button>
      <button class="icon-button" data-delete-list="${i}" aria-label="Delete ${esc(l.name)}">×</button></div>`;
  }).join('')}`;
}
async function loadForgotten() {
  const seq = ++state.reviewSeq;
  if (!state.cart.length) { $('forgotten').innerHTML = ''; return; }
  $('forgotten').innerHTML = skeletons(5);
  try {
    const r = await api('/api/recommend', request());
    if (seq !== state.reviewSeq) return;
    remember(r.items);
    $('forgotten').innerHTML = r.items.slice(0, 5).map(p => card(p, {reason: true})).join('');
  } catch (e) {
    if (seq === state.reviewSeq) $('forgotten').innerHTML = '';
  }
}

// ------------------------------------------------------------------ views
function showView(view) {
  if (!VIEWS.includes(view)) return;
  if (view !== 'product') state.prevView = view;
  state.view = view;
  state.seq++;
  state.researchSeq++;
  state.reviewSeq++;
  state.productSeq++;
  hideSuggest();
  updateHero();
  document.querySelectorAll('.nav').forEach(b => {
    b.classList.toggle('active', b.dataset.view === view);
    if (b.dataset.view === view) b.setAttribute('aria-current', 'page'); else b.removeAttribute('aria-current');
  });
  document.querySelector('.fav-link').classList.toggle('active', view === 'favourites');
  $('shop-view').hidden = !SHOP_VIEWS.includes(view);
  $('research-view').hidden = view !== 'research';
  $('review-view').hidden = view !== 'review';
  $('product-view').hidden = view !== 'product';
  if ($('basket-dialog').open) closeDialog('basket-dialog');
  if (view === 'research') loadResearch();
  else if (view === 'review') { renderReview(); loadForgotten(); }
  else if (view === 'product') loadProduct();
  else { updateHeadings(); loadProducts(); }
  window.scrollTo({top: 0, behavior: 'instant'});
}

// The welcome panel is for an empty basket; once shopping starts the suggestions move up.
function updateHero() {
  document.querySelector('.hero').hidden = state.view !== 'discover' || state.cart.length > 0;
}

// ------------------------------------------------------------------ browse: departments, aisles, filters
function renderDeptNav() {
  const active = Number(state.deptFilter);
  const aisles = active ? state.meta.aisles.filter(a => a.department_id === active && a.aisle.toLowerCase() !== 'missing')
    .sort((a, b) => a.aisle.localeCompare(b.aisle)) : [];
  $('dept-nav').innerHTML = `<h2>Departments</h2>
    <button class="dept-link ${!active ? 'active' : ''}" data-filter-dept="">All products</button>
    ${visibleDepartments().sort((a, b) => nice(a.department).localeCompare(nice(b.department))).map(d => {
      const [bg, fg] = tone(d.department);
      const on = d.department_id === active;
      return `<button class="dept-link ${on ? 'active' : ''}" data-filter-dept="${d.department_id}" aria-expanded="${on}">
        <span class="dot" style="background:${bg};color:${fg}">${iconSVG(DEPARTMENT_ICONS[d.department.toLowerCase()] || 'basket', 14)}</span>${esc(nice(d.department))}</button>
        ${on ? `<div class="aisle-links">${aisles.map(a => `<button class="aisle-link ${a.aisle_id === Number(state.aisleFilter) ? 'active' : ''}"
            data-filter-aisle="${a.aisle_id}">${esc(a.aisle)}</button>`).join('')}</div>` : ''}`;
    }).join('')}`;
}
function setDepartment(id, aisle = '') {
  state.deptFilter = id ? String(id) : '';
  state.aisleFilter = aisle ? String(aisle) : '';
  $('department').value = state.deptFilter;
  state.browseLimit = BROWSE_PAGE;
  if (state.view !== 'browse') showView('browse'); else loadProducts();
}
function toggleFilter(word, button) {
  if (state.filters.has(word)) state.filters.delete(word); else state.filters.add(word);
  button.setAttribute('aria-pressed', state.filters.has(word));
  state.browseLimit = BROWSE_PAGE;
  loadProducts();
}

// ------------------------------------------------------------------ home page shelves
const SHELF_DEPARTMENTS = ['Dairy Eggs', 'Bakery'];   // produce already leads the best-sellers
function shelfDepartments() {
  const chosen = state.departments.map(id => state.meta.departments.find(d => d.department_id === id)).filter(Boolean);
  const fallback = SHELF_DEPARTMENTS.map(n => state.meta.departments.find(d => d.department === n)).filter(Boolean);
  return [...chosen, ...fallback].filter((d, i, all) => all.indexOf(d) === i).slice(0, 2);
}
async function loadShelves() {
  const seq = ++state.shelvesSeq;
  const tiles = ['Produce', 'Dairy Eggs', 'Bakery', 'Meat Seafood', 'Beverages', 'Snacks', 'Frozen', 'Pantry']
    .map(n => state.meta.departments.find(d => d.department === n)).filter(Boolean);
  const depts = shelfDepartments();
  try {
    const shelves = await Promise.all(depts.map(d => api(`/api/products/search?department_id=${d.department_id}&limit=5`)));
    if (seq !== state.shelvesSeq) return;
    shelves.forEach(r => remember(r.items));
    $('shelves').innerHTML = `<section class="shelf" aria-labelledby="dept-tiles-title">
        <div class="shelf-head"><h2 id="dept-tiles-title">Shop by department</h2>
          <button class="text-button" data-view="browse">See all departments →</button></div>
        <div class="dept-tiles">${tiles.map(d => {
          return `<button class="dept-tile${deptPhoto(d) ? ' has-photo' : ''}" data-filter-dept="${d.department_id}">${deptThumb(d, 26)}${esc(nice(d.department))}</button>`;
        }).join('')}</div></section>
      ${state.recent.length ? `<section class="shelf" aria-labelledby="recent-title">
        <div class="shelf-head"><h2 id="recent-title">Recently viewed</h2>
          <button class="text-button" data-action="clear-recent">Clear</button></div>
        <div class="product-grid" id="recent">${state.recent.slice(0, 5).map(p => card(p, {reason: false})).join('')}</div></section>` : ''}
      ${depts.map((d, i) => `<section class="shelf" aria-label="Popular in ${esc(nice(d.department))}">
        <div class="shelf-head"><h2>Popular in ${esc(nice(d.department))}</h2>
          <button class="text-button" data-filter-dept="${d.department_id}">See all →</button></div>
        <div class="product-grid">${shelves[i].items.map(p => card(p, {reason: false})).join('')}</div></section>`).join('')}`;
  } catch (e) {
    if (seq === state.shelvesSeq) $('shelves').innerHTML = '';
  }
}

// ------------------------------------------------------------------ search suggestions
function hideSuggest() {
  $('suggest').hidden = true;
  $('search').setAttribute('aria-expanded', 'false');
  state.suggestIndex = -1;
}
async function loadSuggest() {
  const q = $('search').value.trim();
  const seq = ++state.suggestSeq;
  if (q.length < 2) { hideSuggest(); return; }
  try {
    const r = await api('/api/products/search?' + new URLSearchParams({q, limit: '6'}));
    if (seq !== state.suggestSeq || document.activeElement !== $('search')) return;
    remember(r.items);
    state.suggestions = r.items;
    state.suggestIndex = -1;
    $('suggest').innerHTML = (r.items.length ? r.items.map((p, i) => `<button type="button" class="suggestion" role="option" id="sg-${i}"
        data-open="${p.product_id}">${thumb(p)}<span><strong>${esc(p.product_name)}</strong><small>${esc(p.aisle)}</small></span>
        <em>${money(priceOf(p))}</em></button>`).join('') : '<p class="suggest-empty">No matching products</p>')
      + `<button type="button" class="suggestion all" role="option" id="sg-all" data-action="search-all">See all results for “${esc(q)}”</button>`;
    $('suggest').hidden = false;
    $('search').setAttribute('aria-expanded', 'true');
  } catch (e) { hideSuggest(); }
}
function moveSuggest(step) {
  const options = [...$('suggest').querySelectorAll('.suggestion')];
  if ($('suggest').hidden || !options.length) return;
  state.suggestIndex = (state.suggestIndex + step + options.length) % options.length;
  options.forEach((o, i) => o.classList.toggle('active', i === state.suggestIndex));
  $('search').setAttribute('aria-activedescendant', options[state.suggestIndex].id);
}
function runSearch() {
  hideSuggest();
  clearTimeout(searchTimer);
  state.browseLimit = BROWSE_PAGE;
  if (state.view !== 'browse') showView('browse'); else loadProducts();
}

// ------------------------------------------------------------------ product page
function openProduct(id) {
  if (!state.products.has(id)) return;
  state.productId = id;
  state.recent = [state.products.get(id), ...state.recent.filter(p => p.product_id !== id)].slice(0, 12);
  save();
  hideSuggest();
  showView('product');
}
async function loadProduct() {
  const seq = ++state.productSeq;
  const p = state.products.get(state.productId);
  const art = productArt(p, 120);
  const dept = state.meta.departments.find(d => d.department_id === p.department_id);
  $('product-detail').innerHTML = `<div class="pd-art" style="${art.style}">${art.svg}</div>
    <div class="pd-info">
      <p class="crumbs"><button class="text-button" data-filter-dept="${p.department_id}">${esc(nice(p.department))}</button> ›
        <button class="text-button" data-filter-dept="${p.department_id}" data-aisle-id="${p.aisle_id}">${esc(p.aisle)}</button></p>
      <h1>${esc(p.product_name)}</h1>
      ${/organic/i.test(p.product_name) ? '<span class="tag">Organic</span>' : ''}
      <p class="pd-price"><strong>${money(priceOf(p))}</strong> <span>${esc(unitOf(p))}</span></p>
      <div class="pd-buy" data-buy="${p.product_id}">${buyControl(p)}</div>
      <button class="secondary pd-fav" data-fav="${p.product_id}">${heart(isFav(p.product_id))} ${isFav(p.product_id) ? 'Saved to favourites' : 'Save to favourites'}</button>
      <dl class="pd-facts"><div><dt>Department</dt><dd>${esc(nice(dept?.department ?? p.department))}</dd></div>
        <div><dt>Aisle</dt><dd>${esc(p.aisle)}</dd></div></dl>
    </div>`;
  $('pd-similar-title').textContent = `More from ${p.aisle}`;
  $('pd-together').innerHTML = $('pd-similar').innerHTML = skeletons(5);
  try {
    const [together, similar] = await Promise.all([
      api('/api/recommend', {onboarding: {departments: [], aisles: []}, cart: [p.product_id], model: 'cooccurrence', k: 5}),
      api('/api/products/search?' + new URLSearchParams({aisle_id: p.aisle_id, limit: '6'})),
    ]);
    if (seq !== state.productSeq) return;
    remember(together.items);
    remember(similar.items);
    $('pd-together').innerHTML = together.items.map(x => card(x, {reason: true})).join('')
      || '<p class="subtext">Not enough orders with this product to suggest anything.</p>';
    $('pd-similar').innerHTML = similar.items.filter(x => x.product_id !== p.product_id).slice(0, 5).map(x => card(x, {reason: false})).join('');
  } catch (e) {
    if (seq === state.productSeq) $('pd-together').innerHTML = $('pd-similar').innerHTML = '';
  }
}

// ------------------------------------------------------------------ dialogs and preferences
function openDialog(id) { dialogReturn = document.activeElement; $(id).showModal(); }
function closeDialog(id) { $(id).close(); dialogReturn?.focus(); }
function openPrefs() {
  state.draft = [...state.departments];
  state.draftAisles = [...state.aisles];
  state.allDepts = false;
  $('pref-feedback').textContent = '';
  renderChoices();
  openDialog('preferences-dialog');
}
function visibleDepartments() {
  return state.meta.departments.filter(d => !HIDDEN_DEPARTMENTS.includes(d.department.toLowerCase()));
}
function renderChoices() {
  const popular = ['Produce', 'Dairy Eggs', 'Bakery', 'Meat Seafood', 'Snacks', 'Beverages'];
  const all = visibleDepartments();
  const list = state.allDepts ? all
    : all.filter(d => popular.includes(d.department) || state.draft.includes(d.department_id))
         .sort((a, b) => popular.indexOf(a.department) - popular.indexOf(b.department));
  $('department-choices').innerHTML = list.map(d => {
    const i = state.draft.indexOf(d.department_id);
    return `<button class="department-choice${deptPhoto(d) ? ' has-photo' : ''}" data-dept="${d.department_id}" aria-pressed="${i >= 0}">
      ${i >= 0 ? `<span class="choice-order">${i + 1}</span>` : ''}${deptThumb(d, 24)}${esc(nice(d.department))}</button>`;
  }).join('');
  $('all-depts').textContent = state.allDepts ? 'Show fewer departments' : 'Show all departments';
  const hidden = new Set(state.meta.departments.filter(d => HIDDEN_DEPARTMENTS.includes(d.department.toLowerCase())).map(d => d.department_id));
  const aisles = state.meta.aisles.filter(a => !hidden.has(a.department_id) && a.aisle.toLowerCase() !== 'missing'
    && (!state.draft.length || state.draft.includes(a.department_id)));
  $('aisle-choices').innerHTML = aisles.map(a => `<button data-aisle="${a.aisle_id}" aria-pressed="${state.draftAisles.includes(a.aisle_id)}">${state.draftAisles.includes(a.aisle_id) ? '✓ ' : ''}${esc(a.aisle)}</button>`).join('');
}
function toggleChoice(id, aisle = false) {
  const list = aisle ? state.draftAisles : state.draft;
  const limit = aisle ? 5 : 3;
  const i = list.indexOf(id);
  if (i >= 0) list.splice(i, 1);
  else if (list.length < limit) list.push(id);
  else {
    $('pref-feedback').textContent = `Choose up to ${limit} ${aisle ? 'aisles' : 'departments'}. Unselect one to make room.`;
    return;
  }
  if (!aisle && state.draft.length) {
    state.draftAisles = state.draftAisles.filter(a => state.meta.aisles.some(x => x.aisle_id === a && state.draft.includes(x.department_id)));
  }
  $('pref-feedback').textContent = `${state.draft.length} of 3 departments · ${state.draftAisles.length} of 5 aisles selected`;
  renderChoices();
}
function savePrefs(clear = false) {
  state.departments = clear ? [] : [...state.draft];
  state.aisles = clear ? [] : [...state.draftAisles];
  state.recommendations = [];
  save();
  closeDialog('preferences-dialog');
  showView('discover');
  toast(clear ? 'Showing best-sellers.' : 'Your preferences are saved.');
}

// ------------------------------------------------------------------ research lab
async function loadResearch() {
  const seq = ++state.researchSeq;
  const count = state.cart.length;
  const prefNames = state.meta.departments.filter(d => state.departments.includes(d.department_id)).map(d => nice(d.department));
  $('research-context').innerHTML = `<div><strong>${count}</strong>${count === 1 ? 'product' : 'products'} in your basket</div>
    <div><strong>${count ? 'Basket-led' : 'Preference-led'}</strong>current hybrid stage</div>
    <div>${esc(prefNames.join(' · ') || 'No department preferences')}${state.aisles.length ? ` · ${state.aisles.length} aisle preferences` : ''}<br>
    <button class="text-button" data-view="discover">← Back to shopping</button></div>`;
  $('research-results').innerHTML = '<div class="skeleton"></div>'.repeat(4);
  try {
    const results = await Promise.all(state.meta.models.map(m => api('/api/recommend', request(m.id))));
    if (seq !== state.researchSeq) return;
    const hybrid = new Set(results[0].items.map(p => p.product_id));
    const stage = Math.min(count, 3);
    $('research-results').innerHTML = state.meta.models.map((m, i) => {
      const r = results[i];
      const score = count <= 3 ? m.offline_recall10[String(stage)] : null;
      const labels = {basket: 'Bought together', onboarding: 'Preferences', popularity: 'Best-sellers', content: 'Similar products'};
      const weights = Object.entries(r.weights).map(([k, v]) => `${labels[k] || k}: ${Math.round(v * 100)}%`).join(' · ');
      return `<article class="model ${m.id === 'hybrid' ? 'proposed' : ''}">
        <p class="eyebrow">${m.id === 'hybrid' ? 'Proposed model' : 'Comparison'}</p>
        <h2>${esc(m.label)}</h2>
        <p class="metric">${score == null ? '—' : (score * 100).toFixed(1) + '%'}</p>
        <span class="small">${score == null ? 'No offline score for baskets above 3 items' : 'Offline Recall@10 · ' + count + ' basket items'}</span>
        <p class="model-description">${esc(m.description)}</p>
        <p class="small">${esc(weights)}<br>Server ranking time: ${r.elapsed_ms} ms</p>
        <ol>${r.items.map(p => `<li class="${m.id !== 'hybrid' && hybrid.has(p.product_id) ? 'overlap' : ''}">${esc(p.product_name)}</li>`).join('')}</ol>
        ${m.id !== 'hybrid' ? '<p class="small">Green names also appear in the hybrid list.</p>' : ''}
      </article>`;
    }).join('');
  } catch (e) {
    if (seq !== state.researchSeq) return;
    $('research-results').innerHTML = '<div class="empty"><strong>The comparison couldn’t load</strong><button class="secondary" data-action="retry-research">Try again</button></div>';
  }
}

// ------------------------------------------------------------------ shopping list
function download() {
  const lines = ['FORAGER: MY SHOPPING LIST', ''];
  const groups = new Map();
  state.cart.forEach(l => {
    const d = nice(l.product.department);
    if (!groups.has(d)) groups.set(d, []);
    groups.get(d).push(l);
  });
  groups.forEach((ls, d) => {
    lines.push(d.toUpperCase());
    ls.forEach(({product: p, qty}) => lines.push(`[ ] ${qty} x ${p.product_name} (${unitOf(p)})  ${money(qty * priceOf(p))}`));
    lines.push('');
  });
  lines.push(`Estimated total: ${money(subtotal())}`, '', 'Made with the Forager demo. Prices are indicative. This is not an order.');
  const url = URL.createObjectURL(new Blob([lines.join('\r\n')], {type: 'text/plain;charset=utf-8'}));
  const a = document.createElement('a');
  a.href = url;
  a.download = 'forager-shopping-list.txt';
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  toast('Shopping list downloaded.');
}

// ------------------------------------------------------------------ events
document.addEventListener('click', e => {
  if (!e.target.closest('.header-search')) hideSuggest();
  const b = e.target.closest('button');
  if (!state.meta) return;
  if (!b) {
    const open = e.target.closest('[data-open]');
    if (open) openProduct(Number(open.dataset.open));
    return;
  }
  if (b.disabled) return;
  if (b.dataset.open) { openProduct(Number(b.dataset.open)); return; }
  if (b.dataset.filterDept !== undefined) { setDepartment(b.dataset.filterDept, b.dataset.aisleId || ''); return; }
  if (b.dataset.filterAisle) { setDepartment(state.deptFilter, b.dataset.filterAisle); return; }
  if (b.dataset.filter) { toggleFilter(b.dataset.filter, b); return; }
  if (b.dataset.view) { showView(b.dataset.view); return; }
  if (b.dataset.add) { flyToBasket(b, Number(b.dataset.add)); changeCart(Number(b.dataset.add), 1); return; }
  if (b.dataset.tick) { toggleTick(Number(b.dataset.tick)); return; }
  if (b.dataset.loadList) { loadList(Number(b.dataset.loadList)); return; }
  if (b.dataset.deleteList) { deleteList(Number(b.dataset.deleteList)); return; }
  if (b.dataset.inc) { changeCart(Number(b.dataset.inc), 1); return; }
  if (b.dataset.dec) { changeCart(Number(b.dataset.dec), -1); return; }
  if (b.dataset.remove) { changeCart(Number(b.dataset.remove), -Infinity); return; }
  if (b.dataset.fav) { toggleFav(Number(b.dataset.fav)); return; }
  if (b.dataset.close) { closeDialog(b.dataset.close); return; }
  if (b.dataset.dept) {
    toggleChoice(Number(b.dataset.dept));
    document.querySelector(`[data-dept="${b.dataset.dept}"]`)?.focus();
    return;
  }
  if (b.dataset.aisle) {
    toggleChoice(Number(b.dataset.aisle), true);
    document.querySelector(`[data-aisle="${b.dataset.aisle}"]`)?.focus();
    return;
  }
  switch (b.dataset.action) {
    case 'preferences': openPrefs(); break;
    case 'basket': openDialog('basket-dialog'); break;
    case 'all-depts': state.allDepts = !state.allDepts; renderChoices(); break;
    case 'save-prefs': savePrefs(); break;
    case 'clear-prefs': savePrefs(true); break;
    case 'more': state.browseLimit += BROWSE_PAGE; renderProducts(); break;
    case 'retry': loadProducts(); break;
    case 'retry-research': loadResearch(); break;
    case 'reset-search':
      $('search').value = '';
      state.filters.clear();
      document.querySelectorAll('[data-filter]').forEach(c => c.setAttribute('aria-pressed', 'false'));
      setDepartment('');
      break;
    case 'search-all': runSearch(); break;
    case 'back': showView(state.prevView); break;
    case 'finish': showView('review'); break;
    case 'clear': clearCart(); break;
    case 'download': download(); break;
    case 'print': window.print(); break;
    case 'shop-mode': state.shopMode = !state.shopMode; save(); renderReview(); break;
    case 'save-list': saveList(); break;
    case 'clear-recent': state.recent = []; save(); loadShelves(); break;
  }
});
$('search-form').addEventListener('submit', e => {
  e.preventDefault();
  const active = $('suggest').querySelector('.suggestion.active');
  if (active && !$('suggest').hidden) { active.click(); return; }
  runSearch();
});
let suggestTimer;
$('search').addEventListener('input', () => {
  clearTimeout(searchTimer);
  clearTimeout(suggestTimer);
  suggestTimer = setTimeout(loadSuggest, 150);
  if (state.view !== 'browse') return;
  state.seq++;
  searchTimer = setTimeout(() => { state.browseLimit = BROWSE_PAGE; loadProducts(); }, 300);
});
$('search').addEventListener('keydown', e => {
  if (e.key === 'ArrowDown') { e.preventDefault(); moveSuggest(1); }
  else if (e.key === 'ArrowUp') { e.preventDefault(); moveSuggest(-1); }
  else if (e.key === 'Escape') hideSuggest();
});
$('search').addEventListener('focus', () => { if ($('search').value.trim().length >= 2) loadSuggest(); });
$('department').addEventListener('change', () => setDepartment($('department').value));
$('sort').addEventListener('change', () => { state.sort = $('sort').value; renderProducts(); });

async function init() {
  if (typeof DEPARTMENT_PHOTOS !== 'undefined' && Object.keys(DEPARTMENT_PHOTOS).length) $('photo-credits').hidden = false;
  try {
    state.meta = await api('/api/meta');
    $('department').innerHTML = '<option value="">All departments</option>' + visibleDepartments()
      .map(d => `<option value="${d.department_id}">${esc(nice(d.department))}</option>`).join('');
    const orders = state.meta.bundle?.n_train_orders;
    if (orders > 1e6) $('order-count').textContent = `${(orders / 1e6).toFixed(1)} million`;
    await restore();
    $('startup').hidden = true;
    $('app').hidden = false;
    renderBasket();
    updateHero();
    updateHeadings();
    await loadProducts();
  } catch (e) {
    $('startup').innerHTML = `<strong>We can’t reach the store right now</strong>Make sure the local server and model bundle are available.<br>
      <button class="secondary" id="retry-startup">Try again</button>`;
    $('retry-startup').onclick = init;
  }
}
init();
