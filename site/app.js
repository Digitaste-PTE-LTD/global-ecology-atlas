// Global Ecology Console v0.1. Plain script: loads the data package, draws the ecoregion map on canvas,
// runs the rule engine in the browser, renders the layer bar, the timeline and the detail panel.
(async function () {
  'use strict';
  const I = window.I18N;
  const S = { lang: 'zh', yi: 0, si: 0, layer: 'tz', ui: -1, tab: '', com: '', ev: -1, cas: -1, caseCat: '', fq: '', fcat: '', all: false,
    ov: { events: true, places: false, tele: true }, tele: -1, mr: 'T', ms: 'big', playing: false, tr: d3.zoomIdentity, open: {} };
  const L = () => (S.lang === 'zh' ? 0 : 1);
  const t = (k, o) => { let s = (I.ui[k] || [k, k])[L()]; if (o) for (const a in o) s = s.replace('{' + a + '}', o[a]); return s; };
  const lab = (g, k) => ((I[g] || {})[k] || [k, k])[L()];
  const pick = (zh, en) => (L() === 0 ? (zh || en || '') : (en || zh || ''));
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const $ = s => document.querySelector(s);
  const MOB = window.matchMedia('(max-width:760px),(max-height:520px)');
  const SEAS = ['ANN', 'DJF', 'MAM', 'JJA', 'SON'];
  const MISS = '#ECEEF0';

  // ---------- load ----------
  let D, topo, landT, buf;
  try {
    [D, topo, landT, buf] = await Promise.all([
      fetch('data/console.json').then(r => r.json()),
      fetch('data/units.json').then(r => r.json()),
      fetch('data/land.json').then(r => r.json()),
      fetch('data/state.json').then(r => r.json()).then(j => Uint8Array.from(atob(j.b64), c => c.charCodeAt(0)).buffer)
    ]);
  } catch (e) {
    $('#loading').textContent = 'Data failed to load: ' + e.message; return;
  }
  const U = D.units, N = U.length, YEARS = D.meta.years, Y = YEARS.length, NS = 5, n = N * Y * NS;
  const z1 = new Int8Array(buf, 0, n), z2 = new Int8Array(buf, n, n), z3 = new Int8Array(buf, 2 * n, n);
  const a1 = new Int16Array(buf.slice(3 * n, 5 * n)), a2 = new Int16Array(buf.slice(5 * n, 7 * n)), a3 = new Int16Array(buf.slice(7 * n, 9 * n));
  const HAS_MIC = (() => { for (let i = 0; i < n; i++) if (z3[i] !== -128) return true; return false; })();
  const sx = (ui, yi, si) => (ui * Y + yi) * NS + si;
  const uidx = new Map(U.map((u, i) => [u.id, i]));
  const feats = new Array(N).fill(null);
  for (const key of Object.keys(topo.objects)) {
    for (const f of topojson.feature(topo, topo.objects[key]).features) {
      const i = uidx.get(f.properties.unit_id); if (i != null) feats[i] = f;
    }
  }
  const landF = topojson.feature(landT, landT.objects[Object.keys(landT.objects)[0]]);
  const bounds = feats.map(f => (f ? d3.geoBounds(f) : null));
  const order = d3.range(N).filter(i => feats[i]).sort((a, b) => (U[a].t === U[b].t ? 0 : U[a].t === 'M' ? -1 : 1)); // sea first, land on top
  { // opens on the newest quarter with temperature for most ecoregions
    let done = false; for (let y = Y - 1; y >= 0 && !done; y--) for (let q = 4; q >= 1; q--) { let ok = 0; for (let i = 0; i < N; i += 7) if (z1[sx(i, y, q)] !== -128) ok++; if (ok > N / 14) { S.yi = y; S.si = q; done = true; break; } } }
  const EV_BY = new Map();   // "ui|year" -> event indices
  D.events.forEach((e, k) => { for (const id of e.units || []) { const ui = uidx.get(id); if (ui == null) continue; for (let y = e.y0; y <= e.y1; y++) { const key = ui + '|' + y; (EV_BY.get(key) || EV_BY.set(key, []).get(key)).push(k); } } });
  const PL_BY = new Map();   // ui -> place indices
  D.places.forEach((p, k) => { const ui = uidx.get(p.unit); if (ui == null) return; (PL_BY.get(ui) || PL_BY.set(ui, []).get(ui)).push(k); });
  const COM = new Map(D.commodities.map(c => [c.id, c]));
  const FERM = D.ferment || [], FM_BY = new Map();
  FERM.forEach((f, k) => { const ui = uidx.get(f.unit); if (ui == null) return; (FM_BY.get(ui) || FM_BY.set(ui, []).get(ui)).push(k); });
  function fermGroups(ks) {
    const by = new Map();
    for (const k of ks) { const f = FERM[k], key = f.food_en + '|' + f.en; (by.get(key) || by.set(key, []).get(key)).push(f); }
    return [...by.values()].map(rows => {
      const f0 = rows[0];
      return `<div class="food"><div class="fh"><span><span class="fn">${esc(pick(f0.food_zh, f0.food_en))}</span> <span class="fl">${f0.noloc ? esc(t('noloc')) : esc(pick(f0.zh, f0.en))}</span></span><span class="cp">${esc(lab('micev', f0.ev))}</span></div>`
        + rows.map(f => `<div class="rule"><span class="ar other">·</span><div><div class="hd"><b>${/^[A-Z][A-Za-z.'-]*( [a-z][A-Za-z.'-]*){0,2}$/.test(f.organism || '') ? `<i>${esc(f.organism)}</i>` : esc(f.organism)}</b> <span class="cp">${esc(lab('mgroup', f.mgroup))}${f.stage ? ' · ' + esc(f.stage) : ''}${f.native ? ' · ' + esc(lab('native', f.native)) : ''}</span></div><div class="sens">${esc(pick(f.role_zh, f.role_en))}</div>${f.cmpd ? `<div class="mech">${esc(f.cmpd)}</div>` : ''}<div class="src">${f.src_env ? esc(lab('envsrc', f.src_env)) + ' · ' : ''}${f.url ? `<a href="${esc(f.url)}" target="_blank" rel="noopener">${esc(f.cite || t('source'))}</a>` : esc(f.cite || '')}</div></div></div>`).join('') + '</div>';
    });
  }
  const FIRE = D.fire || null;
  const fireStat = new Map();
  if (FIRE) for (const id in FIRE.by) { const v = FIRE.by[id].filter(x => x != null); if (v.length > 4) fireStat.set(id, [d3.mean(v), d3.deviation(v) || 0]); }

  // ---------- colour ----------
  const ramp = stops => d3.interpolateRgbBasis(stops);
  const R = {
    tmean: ramp(['#2F5D8C', '#8FB3CF', '#EAE6D8', '#E9B872', '#C0392B']), pann: ramp(['#F4EBD9', '#CFE3D4', '#7FB7B0', '#2F7F7B', '#1F4E5F']),
    elev: ramp(['#DDE8DA', '#E8DDB5', '#C49A6C', '#8C5A3C', '#5A3A2A']), depth: ramp(['#E4EEF5', '#A9C6DD', '#5E8FB8', '#2F5D8C', '#1E3A5F']),
    ph: ramp(['#B5523B', '#E0A458', '#F1E7C6', '#8FBFA8', '#3D7EA6']), tz: ramp(['#1E3A5F', '#2F5D8C', '#8FB3CF', '#F4F4F2', '#E8A08C', '#C0392B', '#7B1E1E']),
    pz: ramp(['#5A3A1A', '#A6763A', '#DDBF8E', '#F4F4F2', '#9CCBC6', '#2F7F7B', '#17494A']), fire: ramp(['#F7F4EF', '#F2BE8E', '#E8786A', '#C0392B', '#5A1A1A']),
    sea: ramp(['#C9DCEA', '#DCE9F1', '#EBE9DC']),
    micb: ramp(['#F3F1E7', '#D9DCC0', '#A9BE8E', '#6E9B6B', '#2F6E54']),
    fb: ramp(['#2F5D8C', '#8FB3CF', '#F1EFE6', '#D9B88F', '#8C5A2B']),
    myc: ramp(['#F4EFF4', '#D9C9DC', '#A68A92', '#7B5B78', '#4A3356']),
    micz: ramp(['#5B3A6E', '#9B86B0', '#E7E4EA', '#F4F4F2', '#C6DCB0', '#6E9B4E', '#2F6132'])
  };
  const cl = (v, a, b) => Math.max(0, Math.min(1, (v - a) / (b - a)));
  const MYC = (() => { const v = U.map(u => (u.base || {}).fungal_richness_ecm ?? (u.base || {}).fungal_richness_am).filter(x => x != null).sort(d3.ascending); return v.length ? [d3.quantile(v, 0.05), d3.quantile(v, 0.95)] : [0, 1]; })();
  const zc = (z, r) => (z === -128 ? MISS : r(cl(z / 10, -3, 3)));
  function colorFor(i) {
    const u = U[i], b = u.base || {};
    switch (S.layer) {
      case 'biome': return u.t === 'T' ? ((D.biomes[u.biome] || {}).color || '#E5E7EB') : (b.sst_mean_ann == null ? '#EDF2F6' : R.sea(cl(b.sst_mean_ann, -2, 30)));
      case 'tmean': { const v = u.t === 'T' ? b.t_mean_ann : b.sst_mean_ann; return v == null ? MISS : R.tmean(cl(v, -20, 30)); }
      case 'pann': return u.t === 'M' ? '#F5F7F9' : b.p_ann == null ? MISS : R.pann(cl(Math.sqrt(b.p_ann), 0, Math.sqrt(3600)));
      case 'elev': return u.t === 'T' ? (b.elev_mean == null ? MISS : R.elev(cl(Math.sqrt(Math.max(0, b.elev_mean)), 0, Math.sqrt(5000)))) : (b.depth_mean == null ? MISS : R.depth(cl(Math.sqrt(Math.max(0, b.depth_mean)), 0, Math.sqrt(6000))));
      case 'ph': return u.t === 'M' ? '#F5F7F9' : b.soil_ph == null ? MISS : R.ph(cl(b.soil_ph, 4, 8.5));
      case 'tz': return zc(z1[sx(i, S.yi, S.si)], R.tz);
      case 'pz': return u.t === 'M' ? '#F5F7F9' : zc(z2[sx(i, S.yi, S.si)], R.pz);
      case 'micb': return u.t === 'M' ? '#F5F7F9' : (b.mic_biomass_c == null ? MISS : R.micb(cl(Math.sqrt(Math.max(0, b.mic_biomass_c)), 0, Math.sqrt(400))));
      case 'fb': return u.t === 'M' ? '#F5F7F9' : (b.fungi_bacteria_ratio == null ? MISS : R.fb(cl(Math.log10(Math.max(1e-3, b.fungi_bacteria_ratio)), -1.5, 0.8)));
      case 'myc': { if (u.t === 'M') return '#F5F7F9'; const v = b.fungal_richness_ecm ?? b.fungal_richness_am; return v == null ? MISS : R.myc(cl(v, MYC[0], MYC[1])); }
      case 'micz': return zc(z3[sx(i, S.yi, S.si)], R.micz);
      case 'fire': { if (u.t === 'M') return '#F5F7F9'; const a = FIRE && FIRE.by[u.id]; const k = FIRE ? FIRE.years.indexOf(YEARS[S.yi]) : -1; const v = a && k >= 0 ? a[k] : null; return v == null ? MISS : R.fire(cl(Math.sqrt(v), 0, Math.sqrt(0.25))); }
    }
    return MISS;
  }

  // ---------- map ----------
  const cv = $('#map'), ctx = cv.getContext('2d'); let W = 0, H = 0, dpr = 1, proj, path, P2 = [], landP, sphereP, gratP;
  function build() {
    const r = cv.getBoundingClientRect(); W = Math.max(200, r.width); H = Math.max(160, r.height); dpr = Math.min(2, window.devicePixelRatio || 1);
    cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr);
    proj = d3.geoEqualEarth().fitExtent(MOB.matches ? [[4, 100], [W - 4, H - 150]] : [[12, 58], [W - 100, H - 76]], { type: 'Sphere' }); path = d3.geoPath(proj);
    P2 = feats.map(f => (f ? new Path2D(path(f) || '') : null));
    landP = new Path2D(path(landF) || ''); sphereP = new Path2D(path({ type: 'Sphere' })); gratP = new Path2D(path(d3.geoGraticule().step([30, 30])()));
  }
  function bboxGeo(b) { // lon/lat box as a densified polygon
    const [x0, y0, x1, y1] = b, ring = [], st = 2;
    for (let x = x0; x <= x1; x += st) ring.push([x, y0]); for (let y = y0; y <= y1; y += st) ring.push([x1, y]);
    for (let x = x1; x >= x0; x -= st) ring.push([x, y1]); for (let y = y1; y >= y0; y -= st) ring.push([x0, y]); ring.push(ring[0]);
    return { type: 'LineString', coordinates: ring };
  }
  let raf = 0; const redraw = () => { if (!raf) raf = requestAnimationFrame(() => { raf = 0; draw(); }); };
  function draw() {
    const k = S.tr.k; ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, W, H);
    ctx.translate(S.tr.x, S.tr.y); ctx.scale(k, k);
    ctx.fillStyle = '#FBFCFD'; ctx.fill(sphereP); ctx.strokeStyle = '#EEF0F2'; ctx.lineWidth = 0.5 / k; ctx.stroke(gratP);
    ctx.lineJoin = 'round';
    for (const i of order) { ctx.fillStyle = colorFor(i); ctx.fill(P2[i]); }
    ctx.strokeStyle = 'rgba(255,255,255,.75)'; ctx.lineWidth = 0.35 / k; for (const i of order) ctx.stroke(P2[i]);
    ctx.strokeStyle = '#8A94A3'; ctx.lineWidth = 0.5 / k; ctx.stroke(landP);
    ctx.strokeStyle = '#C9CED6'; ctx.lineWidth = 0.8 / k; ctx.stroke(sphereP);
    if (S.ov.tele && S.tele >= 0) { const b = D.tele[S.tele].bbox; if (b) { ctx.save(); ctx.setLineDash([4 / k, 3 / k]); ctx.strokeStyle = '#1F2937'; ctx.lineWidth = 1.1 / k; ctx.stroke(new Path2D(path(bboxGeo(b)))); ctx.restore(); } }
    if (S.tab === 'mic') { ctx.strokeStyle = '#1F2937'; ctx.lineWidth = 0.9 / k; for (const i of MIDX[S.mr]) if (P2[i] && isAlert(i)) ctx.stroke(P2[i]); }
    if (S.ui >= 0 && P2[S.ui]) { ctx.strokeStyle = '#C8404E'; ctx.lineWidth = 1.7 / k; ctx.stroke(P2[S.ui]); }
    const dot = (lon, lat, r, fill, stroke) => { const p = proj([lon, lat]); if (!p) return; ctx.beginPath(); ctx.arc(p[0], p[1], r / k, 0, 6.2832); ctx.fillStyle = fill; ctx.fill(); ctx.strokeStyle = stroke; ctx.lineWidth = 0.9 / k; ctx.stroke(); };
    if (S.com) for (const f of FERM) { if (f.c === S.com && !f.noloc && f.lon != null) dot(f.lon, f.lat, 3.2, '#7B5B78', '#fff'); }
    if (S.ov.places || S.com) for (const p of D.places) { if (S.com && p.c !== S.com) continue; if (S.com) dot(p.lon, p.lat, 3.6, '#C8404E', '#fff'); else dot(p.lon, p.lat, 1.7, 'rgba(31,41,55,.55)', 'rgba(255,255,255,.8)'); }
    if (S.ov.events) { const y = YEARS[S.yi]; for (const e of D.events) if (e.y0 <= y && y <= e.y1 && e.lon != null && (S.tab !== 'mic' || e.mic)) dot(e.lon, e.lat, 2.6, '#fff', '#1F2937'); }
    if (S.ev >= 0) { const e = D.events[S.ev]; if (e.lon != null) dot(e.lon, e.lat, 4.6, '#C8404E', '#fff'); }
    if (S.cas >= 0) { const c = D.cases[S.cas]; if (c.lon != null) { const p = proj([c.lon, c.lat]); if (p) { ctx.strokeStyle = '#C8404E'; ctx.lineWidth = 1.4 / k; ctx.beginPath(); ctx.arc(p[0], p[1], 7 / k, 0, 6.2832); ctx.stroke(); } } }
    pin();
  }
  function pin() { // name and value of the picked place, on the map
    const el = $('#pin'); if (S.ui < 0 || S.tab === 'event') { el.hidden = true; return; }
    const u = U[S.ui], p = proj(S.pt || [u.lon, u.lat]), x = p[0] * S.tr.k + S.tr.x, y = p[1] * S.tr.k + S.tr.y;
    el.hidden = x < 0 || x > W || y < 40 || y > H; if (el.hidden) return; el.style.transform = `translate(${x.toFixed(1)}px,${y.toFixed(1)}px)`; const sp = el.firstElementChild; sp.textContent = tipVal(S.ui).replace(/ \(.*/, ''); const hw = sp.offsetWidth / 2 + 6; sp.style.left = Math.max(hw - x, Math.min(0, W - hw - x)) + 'px';
  }
  function inB(b, lon, lat) { if (!b) return false; const [[w, s], [e, nn]] = b; if (lat < s || lat > nn) return false; return w <= e ? lon >= w && lon <= e : lon >= w || lon <= e; }
  function unitAt(px, py) {
    const ll = proj.invert([(px - S.tr.x) / S.tr.k, (py - S.tr.y) / S.tr.k]); if (!ll || isNaN(ll[0])) return -1;
    let sea = -1;
    for (let j = order.length - 1; j >= 0; j--) { const i = order[j]; if (!inB(bounds[i], ll[0], ll[1])) continue; if (d3.geoContains(feats[i], ll)) { if (U[i].t === 'T') return i; if (sea < 0) sea = i; } }
    return sea;
  }
  function pointAt(px, py, rad = 6) { // nearest drawn event or place
    const k = S.tr.k, x = (px - S.tr.x) / k, y = (py - S.tr.y) / k, lim = (rad / k) ** 2; let best = null, bd = lim; const yr = YEARS[S.yi];
    const test = (lon, lat, o) => { const p = proj([lon, lat]); if (!p) return; const d = (p[0] - x) ** 2 + (p[1] - y) ** 2; if (d < bd) { bd = d; best = o; } };
    if (S.ov.events) D.events.forEach((e, i) => { if (e.y0 <= yr && yr <= e.y1 && e.lon != null && (S.tab !== 'mic' || e.mic)) test(e.lon, e.lat, { k: 'e', i }); });
    if (S.com) D.places.forEach((p, i) => { if (p.c === S.com) test(p.lon, p.lat, { k: 'p', i }); });
    return best;
  }
  const zoom = d3.zoom().scaleExtent([1, 16]).on('zoom', e => { S.tr = e.transform; redraw(); });
  d3.select(cv).call(zoom).on('dblclick.zoom', null);
  $('#zin').onclick = () => d3.select(cv).transition().duration(250).call(zoom.scaleBy, 1.7);
  $('#zout').onclick = () => d3.select(cv).transition().duration(250).call(zoom.scaleBy, 1 / 1.7);
  $('#zreset').onclick = () => d3.select(cv).transition().duration(300).call(zoom.transform, d3.zoomIdentity);
  const at = (lon, lat, k, x, y) => { const p = proj([lon, lat]); return d3.zoomIdentity.translate(x - p[0] * k, y - p[1] * k).scale(k); };
  const home = () => d3.select(cv).call(zoom.transform, MOB.matches && H > W ? at(100, 14, Math.min(3, (H - 330) / (W * 0.49)), W / 2 - 20, H * 0.42) : d3.zoomIdentity); // a phone starts close in, the button shows the whole world
  function fly(i) { // bring an ecoregion into the part of the map no panel covers
    const u = U[i], b = path.bounds(feats[i]), sz = Math.max(b[1][0] - b[0][0], b[1][1] - b[0][1], 1), k = Math.max(1, Math.min(6, Math.max(S.tr.k, Math.min(W, H) * 0.25 / sz)));
    d3.select(cv).transition().duration(450).call(zoom.transform, at(u.lon, u.lat, k, MOB.matches ? (H > W ? W / 2 : W * 0.68) : (W + 330) / 2, MOB.matches && H > W ? H * 0.27 : H * 0.45)); }
  let mv = 0, down = null;
  // ---------- panels: layers in a sheet, details in one card that opens only when something is picked ----------
  const sheet = on => { document.body.classList.toggle('sheet', on); $('#sheetbtn').setAttribute('aria-expanded', on); if (on) $('#sheetclose').focus({ preventScroll: true }); };
  $('#sheetbtn').onclick = () => sheet(!document.body.classList.contains('sheet')); $('#sheetclose').onclick = $('#veil').onclick = () => sheet(false);
  document.addEventListener('keydown', e => { if (e.key !== 'Escape') return; if (document.body.classList.contains('sheet')) sheet(false); else if (S.tab) closePane(); });
  MOB.addEventListener('change', () => { build(); home(); document.body.classList.remove('peek'); renderAll(); });
  const cardTop = () => { $('#cardbody').scrollTop = 0; };
  const PEEK = { unit: 1, event: 1 };
  let layerBefore = null; // the monitor shows its own layer and gives the old one back
  function openPane(id, full) {
    if (id === 'mic' && S.tab !== 'mic') { if (S.layer !== 'micz') layerBefore = S.layer; S.layer = 'micz'; if (S.ui >= 0) S.mr = U[S.ui].t; }
    if (id !== 'mic' && layerBefore) { if (S.layer === 'micz') S.layer = layerBefore; layerBefore = null; }
    if (id !== 'event') S.ev = -1; if (id !== 'case') S.cas = -1; if (id !== 'food' && id !== 'unit' && id !== 'chat') S.com = '';
    S.tab = id; document.body.dataset.pane = id; document.body.classList.toggle('panel', !!id); document.body.classList.toggle('peek', !!id && MOB.matches && !!PEEK[id] && !full);
    for (const p of ['unit', 'event', 'food', 'mic', 'case', 'about', 'chat']) $('#pane-' + p).hidden = p !== id;
    sheet(false); renderAll(); cardTop();
  }
  function closePane() { S.ui = -1; S.com = ''; S.ev = -1; S.cas = -1; S.pt = null; openPane(''); }
  $('#cardx').onclick = closePane; const grow = () => { document.body.classList.remove('peek'); renderAll(); }; $('#cardmore').onclick = grow;
  { let y0 = null; const dn = e => { if (!MOB.matches || e.target.closest('button')) return; y0 = e.clientY; e.currentTarget.setPointerCapture(e.pointerId); }, up = e => { if (y0 == null) return; const d = e.clientY - y0, pk = document.body.classList.contains('peek'); y0 = null;
      if (d < -24 || (Math.abs(d) < 6 && pk)) grow(); else if (d > 24) { if (pk || !PEEK[S.tab]) closePane(); else { document.body.classList.add('peek'); cardTop(); renderAll(); } } };
    for (const el of [$('#grip'), $('#cardhead')]) { el.addEventListener('pointerdown', dn); el.addEventListener('pointerup', up); el.addEventListener('pointercancel', () => { y0 = null; }); } }
  $('#cardbody').addEventListener('toggle', e => { const k = e.target.dataset && e.target.dataset.d; if (k) S.open['d-' + k] = e.target.open; }, true);
  const fold = (key, title, small, body, def) => `<details class="sec deep" data-d="${esc(key)}" ${(S.open['d-' + key] ?? def) ? 'open' : ''}><summary><span>${esc(title)}${small ? ` <small>${esc(small)}</small>` : ''}</span></summary>${body}</details>`;
  function pickUnit(i, pt, go) { S.ui = i; S.pt = pt || null; openPane('unit'); if (go) fly(i); }

  // ---------- search ----------
  const norm = x => String(x || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');
  const IDX = D.commodities.map(c => ({ k: 'food', id: c.id, zh: c.zh, en: c.en, s: norm(c.zh + '|' + c.en + '|' + c.latin) }));
  { const seen = new Set(); D.places.forEach(p => { const ui = uidx.get(p.unit), key = p.en + '|' + p.unit; if (ui == null || seen.has(key)) return; seen.add(key); IDX.push({ k: 'place', id: ui, pt: [p.lon, p.lat], zh: p.zh, en: p.en, s: norm(p.zh + '|' + p.en) }); }); }
  U.forEach((u, i) => { if (feats[i]) IDX.push({ k: 'unit', id: i, zh: u.zh, en: u.en, s: norm(u.zh + '|' + u.en) }); });
  let hits = [], hi = -1; const qbox = $('#q'), qres = $('#qres');
  const qclose = () => { qres.hidden = true; qbox.setAttribute('aria-expanded', false); };
  function qgo(o) { qclose(); qbox.value = ''; $('#qx').hidden = true; qbox.blur(); if (o.k === 'ask') window.__chat.ask(o.q); else if (o.k === 'food') { S.com = o.id; S.ui = -1; S.open = {}; openPane('food'); } else pickUnit(o.id, o.pt, true); }
  function qrun() {
    const q = norm(qbox.value.trim()); $('#qx').hidden = !qbox.value; if (!q) { hits = []; qclose(); return; }
    const rank = o => { const j = o.s.indexOf(q); return j < 0 ? 99 : o.s.split('|').includes(q) ? 0 : j === 0 || o.s[j - 1] === '|' ? 1 : /[\s(,-]/.test(o.s[j - 1]) ? 2 : 3; };
    hits = []; let h = ''; for (const [k, n] of [['food', 5], ['place', 6], ['unit', 6]]) { const r = IDX.filter(o => o.k === k).map(o => [rank(o), o]).filter(x => x[0] < 99).sort((a, b) => a[0] - b[0] || a[1].s.length - b[1].s.length).slice(0, n); if (!r.length) continue;
      h += `<div class="g">${esc(t('q_' + k))}</div>`; for (const [, o] of r) { h += `<button role="option" data-i="${hits.length}">${esc(pick(o.zh, o.en))}<small>${esc(o.k === 'place' ? pick(U[o.id].zh, U[o.id].en) : L() === 0 ? o.en : '')}</small></button>`; hits.push(o); } }
    if (S.ai) { h += `<div class="g">AI</div><button role="option" data-i="${hits.length}">${esc(t('ask_this', { q: qbox.value.trim() }))}</button>`; hits.push({ k: 'ask', q: qbox.value.trim() }); }
    hi = hits.length ? 0 : -1; qres.innerHTML = h || `<div class="g">${esc(t('q_none'))}</div>`; qres.hidden = false; qbox.setAttribute('aria-expanded', true); mark();
  }
  const mark = () => qres.querySelectorAll('button').forEach((b, k) => { b.classList.toggle('on', k === hi); if (k === hi) b.scrollIntoView({ block: 'nearest' }); });
  qbox.oninput = qrun; qbox.onfocus = () => { if (qbox.value) qrun(); };
  qbox.onkeydown = e => { if (e.isComposing) return; if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); if (hits.length) hi = (hi + (e.key === 'ArrowDown' ? 1 : hits.length - 1)) % hits.length; mark(); } else if (e.key === 'Enter' && hits[hi]) qgo(hits[hi]); else if (e.key === 'Escape') { e.stopPropagation(); qclose(); qbox.blur(); } };
  $('#qx').onclick = () => { qbox.value = ''; qrun(); qbox.focus(); };
  qres.addEventListener('click', e => { const b = e.target.closest('button'); if (b) qgo(hits[+b.dataset.i]); });
  document.addEventListener('pointerdown', e => { if (!e.target.closest('#search')) { qclose(); if (document.activeElement === qbox) qbox.blur(); } });
  cv.addEventListener('pointerdown', e => { down = [e.clientX, e.clientY]; });
  cv.addEventListener('pointermove', e => {
    if (mv || e.pointerType === 'touch') return; mv = requestAnimationFrame(() => {
      mv = 0; const r = cv.getBoundingClientRect(), px = e.clientX - r.left, py = e.clientY - r.top, tip = $('#tip');
      const pt = pointAt(px, py), i = pt ? -1 : unitAt(px, py); let html = '';
      if (pt && pt.k === 'e') { const ev = D.events[pt.i]; html = `<b>${esc(pick(ev.zh, ev.en))}</b><div class="t2">${esc(lab('etype', ev.type))} · ${esc(ev.start || ev.y0)}</div>`; }
      else if (pt) { const p = D.places[pt.i]; html = `<b>${esc(pick(p.zh, p.en))}</b><div class="t2">${esc(pick((COM.get(p.c) || {}).zh, (COM.get(p.c) || {}).en))}</div>`; }
      else if (i >= 0) { const u = U[i]; html = `<b>${esc(pick(u.zh, u.en))}</b><div class="t2">${esc(tipVal(i))}</div>`; }
      cv.classList.toggle('pick', !!html);
      if (!html) { tip.style.display = 'none'; return; }
      tip.innerHTML = html; tip.style.display = 'block'; const tw = tip.offsetWidth;
      tip.style.left = Math.min(W - tw - 6, px + 14) + 'px'; tip.style.top = Math.max(4, py - 10) + 'px';
    });
  });
  cv.addEventListener('pointerleave', () => { $('#tip').style.display = 'none'; });
  cv.addEventListener('click', e => {
    if (down && Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 4) return; $('#tip').style.display = 'none';
    const r = cv.getBoundingClientRect(), px = e.clientX - r.left, py = e.clientY - r.top, pt = pointAt(px, py, e.pointerType === 'touch' ? 11 : 6);
    if (pt && pt.k === 'e') { S.ev = pt.i; S.ui = -1; openPane('event'); return; }
    if (pt) { const p = D.places[pt.i], ui = uidx.get(p.unit); if (ui != null) { pickUnit(ui, [p.lon, p.lat]); return; } }
    const i = unitAt(px, py); if (i >= 0) pickUnit(i, proj.invert([(px - S.tr.x) / S.tr.k, (py - S.tr.y) / S.tr.k])); else if (S.tab) closePane();
  });
  function tipVal(i) {
    const u = U[i], b = u.base || {}, f = (v, d, un) => (v == null ? t('no_data') : (+v).toFixed(d) + (un ? ' ' + un : ''));
    switch (S.layer) {
      case 'biome': return u.t === 'T' ? pick((D.biomes[u.biome] || {}).zh, (D.biomes[u.biome] || {}).en) : pick(u.realm_zh, u.realm_en) + ' · ' + t('marine');
      case 'tmean': return u.t === 'T' ? lab('base', 't_mean_ann') + ' ' + f(b.t_mean_ann, 1, '°C') : lab('base', 'sst_mean_ann') + ' ' + f(b.sst_mean_ann, 1, '°C');
      case 'pann': return u.t === 'T' ? lab('base', 'p_ann') + ' ' + f(b.p_ann, 0, 'mm') : t('marine');
      case 'elev': return u.t === 'T' ? lab('base', 'elev_mean') + ' ' + f(b.elev_mean, 0, 'm') : lab('base', 'depth_mean') + ' ' + f(b.depth_mean, 0, 'm');
      case 'ph': return u.t === 'T' ? lab('base', 'soil_ph') + ' ' + f(b.soil_ph, 1) : t('marine');
      case 'tz': return (u.t === 'T' ? t('temp') : t('sst')) + ' ' + anomTxt(i, S.yi, S.si, 1);
      case 'pz': return u.t === 'T' ? t('precip') + ' ' + anomTxt(i, S.yi, S.si, 2) : t('marine');
      case 'micb': return u.t === 'T' ? lab('base', 'mic_biomass_c') + ' ' + f(b.mic_biomass_c, 0, 'g C/m²') : t('marine');
      case 'fb': return u.t === 'T' ? lab('base', 'fungi_bacteria_ratio') + ' ' + f(b.fungi_bacteria_ratio, 2) : t('marine');
      case 'myc': return u.t === 'T' ? lab('base', 'fungal_richness_ecm') + ' ' + f(b.fungal_richness_ecm ?? b.fungal_richness_am, 0) : t('marine');
      case 'micz': return (u.t === 'T' ? t('mica') : t('chl')) + ' ' + anomTxt(i, S.yi, S.si, 3);
      case 'fire': { const a = FIRE && FIRE.by[u.id], k = FIRE ? FIRE.years.indexOf(YEARS[S.yi]) : -1; return a && k >= 0 && a[k] != null ? (a[k] * 100).toFixed(2) + '%' : t('no_data'); }
    }
    return '';
  }
  function anomTxt(i, yi, si, which) {
    const z = (which === 1 ? z1 : which === 2 ? z2 : z3)[sx(i, yi, si)], a = (which === 1 ? a1 : which === 2 ? a2 : a3)[sx(i, yi, si)];
    if (a === -32768 && z === -128) return t('no_data');
    const sg = (v, d) => (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v).toFixed(d);
    const av = a === -32768 ? '' : which === 1 ? sg(a / 100, 1) + ' °C' : which === 2 ? sg(a, 0) + '%' : U[i].t === 'M' ? sg((Math.pow(10, a / 100) - 1) * 100, 0) + '%' : sg(a / 100, 2); // chlorophyll deviations are stored as log10 ratios
    const zv = z === -128 ? '' : sg(z / 10, 1) + 'σ';
    return av && zv ? av + ' (' + zv + ')' : av || zv;
  }

  // ---------- engine ----------
  const ALLS = [1, 2, 3, 4];
  function triggers(ui, yi, win) {
    const u = U[ui], out = Object.defineProperty({}, 'frosty', { value: !((u.base || {}).t_coldest_month >= 0) }), ss = (win && win.length ? win : ALLS).concat(0), yr = YEARS[yi];
    const scan = (arr, hi, lo) => { let mx = -99, mxs = -1, mn = 99, mns = -1; for (const s of ss) { const z = arr[sx(ui, yi, s)]; if (z === -128) continue; if (z > mx) { mx = z; mxs = s; } if (z < mn) { mn = z; mns = s; } }
      if (mx >= 10) out[hi] = { z: mx / 10, s: mxs }; if (mn <= -10 && mn > -99) out[lo] = { z: mn / 10, s: mns }; return mx; };
    if (u.t === 'T') { scan(z1, 'heat', 'cold'); scan(z2, 'wet', 'drought'); scan(z3, 'mic_high', 'mic_low'); }
    else { const mx = scan(z1, 'sst_warm', 'sst_cold'); if (mx >= 20) out.mhw = { z: mx / 10, s: out.sst_warm.s }; scan(z3, 'chl_high', 'chl_low'); }
    const evs = EV_BY.get(ui + '|' + yr) || [];
    for (const k of evs) { const e = D.events[k]; if (e.type === 'wildfire') out.fire_smoke = { ev: k }; if (e.type === 'marine_heatwave' && !out.mhw) out.mhw = { ev: k };
      if (e.mic && (e.type === 'harmful_algal_bloom' || e.type === 'microbial_outbreak' || e.mgroup === 'harmful_algae')) out.hab = { ev: k }; }
    if (FIRE && !out.fire_smoke && u.t === 'T') { const a = FIRE.by[u.id], st = fireStat.get(u.id), k = FIRE.years.indexOf(yr); if (a && st && k >= 0 && a[k] != null && a[k] > 0.005 && a[k] > st[0] + 1.5 * st[1]) out.fire_smoke = { frac: a[k] }; }
    for (const f of ['el_nino', 'la_nina', 'iod_pos', 'iod_neg']) if (D.modes.flags[f] && D.modes.flags[f][yi]) out[f] = { mode: true, half: D.modes.flags[f][yi] };
    return out;
  }
  const hasState = (ui, yi) => { for (let s = 0; s < NS; s++) if (z1[sx(ui, yi, s)] !== -128) return true; return false; };
  const GR = { A: 0, B: 1, C: 2, D: 3 }, CF = { high: 0, medium: 1, low: 2 };
  function firedRules(comId, tr) {
    const m = D.rmap[comId] || { s: [], c: [] }, out = [];
    const on = r => tr[r.tv] && !(r.frost && !tr.frosty); // some cold rules hold only below freezing
    for (const k of m.s) { const r = D.rules[k]; if (on(r)) out.push({ k, r, spec: true }); }
    for (const k of m.c) { const r = D.rules[k]; if (on(r)) out.push({ k, r, spec: false }); }
    out.sort((a, b) => (b.spec - a.spec) || ((GR[a.r.grade] ?? 9) - (GR[b.r.grade] ?? 9)) || ((CF[a.r.conf] ?? 9) - (CF[b.r.conf] ?? 9)));
    return out;
  }
  const strength = z => { const a = Math.abs(z); return a >= 2 ? t('strong') : a >= 1.5 ? t('moderate') : t('slight'); };
  let wetLimb = false;
  function trigChip(k, v) {
    let extra = ''; if (v && v.z != null) extra = ' ' + (v.z > 0 ? '+' : '−') + Math.abs(v.z).toFixed(1) + 'σ · ' + lab('seasonShort', SEAS[v.s]);
    else if (v && v.half && (k === 'el_nino' || k === 'la_nina') && v.half !== 3) extra = ' · ' + t(v.half === 1 ? 'early' : 'late');
    if ((k === 'mic_high' || k === 'mic_low') && wetLimb) return `<span class="chip ${k}" title="${esc(t('wetlimb_note'))}">${esc(t(k === 'mic_high' ? 'mic_high_wet' : 'mic_low_wet'))}${esc(extra)}</span>`;
    return `<span class="chip ${k}">${esc(lab('trigger', k))}${esc(extra)}</span>`;
  }
  function caseVerdict(c) {
    const ui = uidx.get(c.unit), yi = YEARS.indexOf(c.year); if (ui == null || yi < 0 || !hasState(ui, yi)) return { v: 'v_nodata', tr: {}, rules: [] };
    const tr = triggers(ui, yi, null), keys = Object.keys(tr); if (!keys.length) return { v: 'v_none', tr, rules: [] };
    const spec = !!(c.rs && c.rs.length), rules = (spec ? c.rs : c.rc || []).map(k => ({ k, r: D.rules[k], spec })).filter(x => tr[x.r.tv]);
    const same = rules.filter(x => x.r.trait === c.trait), opp = { increase: 'decrease', decrease: 'increase' }[c.dir];
    const na = same.filter(x => x.r.dir === c.dir).length, nd = same.filter(x => x.r.dir === opp).length;
    if (!na && !nd) return { v: 'v_state', tr, rules: same.length ? same : rules };
    return { v: na > nd ? 'v_hit' : nd > na ? 'v_miss' : 'v_split', tr, rules: same, na, nd };
  }

  // ---------- rail ----------
  function ensoText(yr) {
    const part = (lbl, e) => { if (!e || e.phase === 'neutral') return ''; const s = e.strength && e.strength !== 'na' ? t(e.strength) : ''; return t(lbl) + ' ' + (L() === 0 ? s + t(e.phase) : (s ? s + ' ' : '') + t(e.phase)) + (e.prov ? t('prov') : ''); };
    const a = D.modes.enso.find(e => e.start === yr - 1), b = D.modes.enso.find(e => e.start === yr);
    const txt = [part('early', a), part('late', b)].filter(Boolean).join(' · ');
    const cls = (b && b.phase !== 'neutral' ? b : a || {}).phase === 'el_nino' ? 'el' : (b && b.phase !== 'neutral' ? b : a || {}).phase === 'la_nina' ? 'la' : '';
    return `<span class="ensotag ${cls}">${esc(txt || 'ENSO ' + t('neutral'))}</span>`;
  }
  function renderRail() {
    const yr = YEARS[S.yi]; $('#nowline').innerHTML = `<b>${yr}</b> ${esc(lab('season', SEAS[S.si]))} · ${ensoText(yr)}`; renderBar();
    const at = D.atmo || {}, rows = [];
    if (at.co2_ppm && at.co2_ppm[yr] != null) rows.push([t('co2'), (+at.co2_ppm[yr]).toFixed(1) + ' ppm']);
    if (at.gmst_anom_c && at.gmst_anom_c[yr] != null) rows.push([t('gmst'), (at.gmst_anom_c[yr] > 0 ? '+' : '') + (+at.gmst_anom_c[yr]).toFixed(2) + ' °C']);
    $('#atmo').innerHTML = rows.map(r => `<dt>${esc(r[0])}</dt><dd>${esc(r[1])}</dd>`).join('');
    $('#modes').innerHTML = D.modes.meta.map(m => {
      const arr = (D.modes.year[m.id] || {})[SEAS[S.si]] || [], v = arr[S.yi]; if (v == null) return `<div class="mode" title="${esc(pick(m.desc_zh, m.desc_en))}"><span class="nm">${esc(m.label || m.id)}</span><span class="bar"></span><span class="val">·</span></div>`;
      const w = Math.min(50, Math.abs(v) / (m.sd * 3 || 1) * 50), col = v >= 0 ? 'var(--warm)' : 'var(--cool)';
      return `<div class="mode" title="${esc(pick(m.zh, m.en) + '. ' + pick(m.desc_zh, m.desc_en))}"><span class="nm">${esc(m.label || m.id)}</span><span class="bar"><i style="left:${v >= 0 ? 50 : 50 - w}%;width:${w}%;background:${col}"></i></span><span class="val">${(v > 0 ? '+' : '') + v.toFixed(2)}</span></div>`;
    }).join('');
    const MB = { micb: 'mic_biomass_c', fb: 'fungi_bacteria_ratio', myc: 'fungal_richness_ecm' };
    const micB = ['micb', 'fb', 'myc'].filter(k => U.some(u => (u.base || {})[MB[k]] != null || (k === 'myc' && (u.base || {}).fungal_richness_am != null)));
    const grp = { default: ['biome', 'tmean', 'pann', 'elev', 'ph'], year: ['tz', 'pz'].concat(FIRE ? ['fire'] : []), mic: micB.concat(HAS_MIC ? ['micz'] : []) };
    let h = ''; for (const g of ['default', 'year', 'mic']) { if (!grp[g].length) continue; h += `<div class="grp">${esc(t('grp_' + g))}</div>`; for (const id of grp[g]) h += `<label><input type="radio" name="layer" id="ly-${id}" value="${id}" ${S.layer === id ? 'checked' : ''}>${esc(t('L_' + id))}</label>`; }
    h += `<div class="grp">${esc(t('grp_over'))}</div>`; for (const o of ['events', 'places', 'tele']) h += `<label><input type="checkbox" id="ov-${o}" data-ov="${o}" ${S.ov[o] ? 'checked' : ''}>${esc(t('O_' + o))}</label>`;
    $('#layers').innerHTML = h;
    $('#layers').querySelectorAll('input[name=layer]').forEach(el => (el.onchange = () => { setLayer(el.value); setTimeout(() => sheet(false), 160); }));
    $('#layers').querySelectorAll('input[data-ov]').forEach(el => (el.onchange = () => { S.ov[el.dataset.ov] = el.checked; redraw(); }));
    $('#telenote').textContent = t('telenote');
    const act = D.tele.map((x, i) => i).filter(i => D.tele[i].act && D.tele[i].act[S.yi]);
    $('#tele').innerHTML = act.length ? act.map(i => { const x = D.tele[i]; return `<div class="tele" data-i="${i}" tabindex="0"><span class="chip ${esc(x.effect)}">${esc(lab('effect', x.effect))}</span><b>${esc(pick(x.zh, x.en))}</b> <span class="cp">${esc(x.index)} ${esc(x.season || '')}</span><div class="note">${esc(pick(x.sum_zh, x.sum_en))} ${x.url ? `<a href="${esc(x.url)}" target="_blank" rel="noopener">${esc(t('source'))}</a>` : ''}</div></div>`; }).join('') : `<div class="empty">${esc(t('neutral'))}</div>`;
    $('#tele').querySelectorAll('.tele').forEach(el => { const go = () => { S.tele = S.tele === +el.dataset.i ? -1 : +el.dataset.i; redraw(); }; el.onclick = e => { if (e.target.tagName !== 'A') go(); }; el.onmouseenter = () => { S.tele = +el.dataset.i; redraw(); }; });
  }
  function setLayer(id) { S.layer = id; layerBefore = null; renderAll(); }
  const ICO = { tz: 'M10 3a2 2 0 0 1 2 2v6.2a3.6 3.6 0 1 1-4 0V5a2 2 0 0 1 2-2zM10 8v5.5', pz: 'M10 3c3 3.8 4.8 6.200 4.800 8.700a4.800 4.800 0 0 1-9.600 0C5.200 9.200 7 6.800 10 3z', micz: 'M7 6.500a2.500 2.500 0 1 0 0 .1M14.500 8a1.800 1.800 0 1 0 0 .1M12.500 14a3 3 0 1 0 0 .1M4.500 14.500a1 1 0 1 0 0 .1', fire: 'M10 2.500c.6 3 4.500 4.800 4.500 9a4.500 4.500 0 0 1-9 0c0-1.800.9-3 1.900-3.900.2 1.300.8 2 1.600 2.400C8.700 7.300 9 4.800 10 2.500z', biome: 'M10 17v-6M10 11 5 7.500M10 9.500l4.500-3M10 11a5.500 5.500 0 1 1 .1 0',
    layers: 'M10 3 3 7l7 4 7-4zM3 10.500l7 4 7-4M3 13.800l7 4 7-4', food: 'M5 3v5a2 2 0 0 0 4 0V3M7 3v14M14 17v-6c-1.600 0-2-2-2-4s.8-4 2-4z', mic: 'M3 10h3l2-5 3.500 10L14 10h3', case: 'M3.500 10a6.500 6.500 0 1 0 2-4.700M3.500 3v3.500H7M10 6.500V10l2.500 1.500', chat: 'M3.500 4.500h13v9h-7l-3.500 3v-3H3.500zM7 8h6M7 10.500h4', about: 'M10 17a7 7 0 1 0-.1 0M10 9v5M10 6v.5' };
  const ico = k => `<svg viewBox="0 0 20 20" aria-hidden="true"><path d="${ICO[k]}"/></svg>`;
  function renderBar() {
    const ql = ['tz', 'pz'].concat(HAS_MIC ? ['micz'] : [], FIRE ? ['fire'] : [], ['biome']);
    $('#quick').innerHTML = ql.map(k => `<button data-layer="${k}" aria-pressed="${S.layer === k}">${ico(k)}${esc(t('b_' + k))}</button>`).join('');
    $('#quick').querySelectorAll('button').forEach(b => (b.onclick = () => setLayer(b.dataset.layer)));
    $('#sheetbtn').innerHTML = ico('layers') + esc(t(MOB.matches ? 'b_layers' : 'b_more'));
    $('#nav').innerHTML = (S.ai ? ['chat'] : []).concat(['food', 'mic', 'case', 'about']).map(k => `<button data-tab="${k}" aria-pressed="${S.tab === k}">${ico(k)}${esc(t('b_' + k))}</button>`).join('');
    $('#nav').querySelectorAll('button').forEach(b => (b.onclick = () => { if (S.tab === b.dataset.tab && !(S.tab === 'food' && S.com)) closePane(); else { if (b.dataset.tab === 'food') { S.com = ''; S.ui = -1; } openPane(b.dataset.tab); } }));
  }
  function hasData(layer, yi, si) { // does this layer have anything to show in this quarter
    if (layer === 'fire') return FIRE.years.includes(YEARS[yi]); const a = { tz: z1, pz: z2, micz: z3 }[layer]; if (!a) return true;
    let c = 0; for (let i = 0; i < N; i += 7) if (a[sx(i, yi, si)] !== -128) c++; return c > N / 28;
  }
  function lastWith(layer) { for (let y = Y - 1; y >= 0; y--) for (let q = 4; q >= 0; q--) if (hasData(layer, y, layer === 'fire' ? S.si : q)) return [y, layer === 'fire' ? S.si : q]; return null; }
  function renderLegend() {
    const g = (r, ticks, ttl, sq) => `<div class="lg"><div class="ttl">${esc(ttl)}</div><div class="ramp" style="background:linear-gradient(to right,${d3.range(0, 1.01, 0.1).map(v => r(sq ? v : v)).join(',')})"></div><div class="ticks">${ticks.map(x => `<span>${esc(x)}</span>`).join('')}</div></div>`;
    let h = '';
    switch (S.layer) {
      case 'biome': h = `<div class="ttl">${esc(t('L_biome'))}</div><div class="cats">` + Object.keys(D.biomes).map(k => `<span title="${esc(pick(D.biomes[k].zh, D.biomes[k].en))}"><i style="background:${D.biomes[k].color}"></i>${esc(pick(D.biomes[k].zh, D.biomes[k].en))}</span>`).join('') + '</div>'; break;
      case 'tmean': h = g(R.tmean, ['−20', '−7.5', '5', '17.5', '30 °C'], t('L_tmean')); break;
      case 'pann': h = g(R.pann, ['0', '225', '900', '2025', '3600 mm'], t('L_pann')); break;
      case 'elev': h = g(R.elev, ['0', '313', '1250', '2813', '5000 m'], lab('base', 'elev_mean')) + '<div style="height:5px"></div>' + g(R.depth, ['0', '375', '1500', '3375', '6000 m'], lab('base', 'depth_mean')); break;
      case 'ph': h = g(R.ph, ['4', '5.1', '6.3', '7.4', '8.5'], t('L_ph')); break;
      case 'tz': h = g(R.tz, ['−3σ', '', '0', '', '+3σ'], t('L_tz') + ' · ' + lab('season', SEAS[S.si])) + `<div class="note">${esc(t('legend_missing'))}</div>`; break;
      case 'pz': h = g(R.pz, ['−3σ', '', '0', '', '+3σ'], t('L_pz') + ' · ' + lab('season', SEAS[S.si])) + `<div class="note">${esc(t('legend_missing'))}</div>`; break;
      case 'fire': h = g(R.fire, ['0', '1.6%', '6%', '14%', '25%'], t('L_fire')); break;
      case 'micb': h = g(R.micb, ['0', '25', '100', '225', '400 g C/m²'], t('L_micb')) + `<div class="note">${esc(t('modelled_note'))}</div>`; break;
      case 'fb': h = g(R.fb, [t('bact_more'), '', '1', '', t('fung_more')], t('L_fb')) + `<div class="note">${esc(t('modelled_note'))}</div>`; break;
      case 'myc': h = g(R.myc, [t('low'), '', '', '', t('high')], t('L_myc')) + `<div class="note">${esc(t('modelled_note'))}</div>`; break;
      case 'micz': h = g(R.micz, ['−3σ', '', '0', '', '+3σ'], t('L_micz') + ' · ' + lab('season', SEAS[S.si])) + `<div class="note">${esc(t('mica_note'))}</div>`; break;
    }
    if (!hasData(S.layer, S.yi, S.si)) { const q = lastWith(S.layer); h = `<div class="ttl">${esc(t('no_layer'))}</div>` + (q ? `<button class="more" id="lgo">${esc(t('go_last', { q: YEARS[q[0]] + (S.layer === 'fire' ? '' : ' ' + lab('seasonShort', SEAS[q[1]])) }))}</button>` : ''); $('#legend').innerHTML = h; if (q) $('#lgo').onclick = () => { [S.yi, S.si] = q; renderAll(); }; return; }
    $('#legend').innerHTML = h;
  }

  // ---------- timeline ----------
  function renderTime() {
    const svg = d3.select('#tl'), w = $('#tl').getBoundingClientRect().width || 800, mob = MOB.matches, h = mob ? 46 : 56, m = { l: 6, r: 6, t: 5, b: 15 };
    svg.attr('viewBox', `0 0 ${w} ${h}`).selectAll('*').remove();
    const oni = D.modes.monthly.ONI || D.modes.monthly[Object.keys(D.modes.monthly)[0]];
    const x = d3.scaleLinear().domain([YEARS[0], YEARS[Y - 1] + 1]).range([m.l, w - m.r]), y = d3.scaleLinear().domain([-2.8, 2.8]).range([h - m.b, m.t]);
    const g = svg.append('g');
    for (const v of [-2, -1, 1, 2]) g.append('line').attr('x1', m.l).attr('x2', w - m.r).attr('y1', y(v)).attr('y2', y(v)).attr('stroke', '#F0F1F3');
    g.append('line').attr('x1', m.l).attr('x2', w - m.r).attr('y1', y(0)).attr('y2', y(0)).attr('stroke', '#D1D5DB');
    if (oni) { const bw = Math.max(0.6, (x(1) - x(0)) / 12 - 0.2); oni.v.forEach((v, k) => { if (v == null) return; const yr = oni.y0 + (oni.m0 - 1 + k) / 12; if (yr < YEARS[0] || yr >= YEARS[Y - 1] + 1) return; g.append('rect').attr('x', x(yr)).attr('width', bw).attr('y', v >= 0 ? y(v) : y(0)).attr('height', Math.abs(y(v) - y(0))).attr('fill', v >= 0.5 ? '#C0392B' : v <= -0.5 ? '#2F5D8C' : '#C9CED6'); }); }
    const step = w < 520 ? 10 : 5; for (let yr = Math.ceil(YEARS[0] / step) * step; yr <= YEARS[Y - 1]; yr += step) if (Math.abs(x(yr) - x(YEARS[S.yi])) > 32) g.append('text').attr('x', x(yr + 0.5)).attr('y', h - 3).attr('text-anchor', 'middle').text(yr);
    const yr = YEARS[S.yi]; g.append('rect').attr('x', x(yr)).attr('width', x(yr + 1) - x(yr)).attr('y', m.t - 4).attr('height', h - m.b - m.t + 8).attr('fill', 'rgba(200,64,78,.10)').attr('stroke', '#C8404E').attr('stroke-width', 1); g.append('text').attr('class', 'cur').attr('x', Math.max(18, Math.min(w - 18, x(yr + 0.5)))).attr('y', h - 3).attr('text-anchor', 'middle').text(yr);
    $('#tl').setAttribute('aria-valuemin', YEARS[0]); $('#tl').setAttribute('aria-valuemax', YEARS[Y - 1]); $('#tl').setAttribute('aria-valuenow', yr);
    const set = ev => { const r = $('#tl').getBoundingClientRect(), px = (ev.clientX - r.left) / r.width * w, v = Math.floor(x.invert(px)), yi = Math.max(0, Math.min(Y - 1, v - YEARS[0])); if (yi !== S.yi) { S.yi = yi; renderAll(); } };
    const el = $('#tl'); el.onpointerdown = ev => { el.setPointerCapture(ev.pointerId); set(ev); el.onpointermove = set; }; el.onpointerup = el.onpointercancel = () => { el.onpointermove = null; };
    $('#seasons').innerHTML = SEAS.map((s, i) => `<button data-s="${i}" aria-pressed="${S.si === i}">${esc(lab('seasonShort', s))}</button>`).join('');
    $('#seasons').querySelectorAll('button').forEach(b => (b.onclick = () => { S.si = +b.dataset.s; renderAll(); }));
    $('#play').innerHTML = `<svg viewBox="0 0 14 14" aria-hidden="true"><path d="${S.playing ? 'M3 2h3v10H3zM8 2h3v10H8z' : 'M3.500 1.500v11l9-5.500z'}"/></svg>`; $('#play').setAttribute('aria-label', S.playing ? t('pause') : t('play'));
    $('#ynow').textContent = YEARS[S.yi]; $('#yprev').disabled = S.yi === 0; $('#ynext').disabled = S.yi === Y - 1;
  }
  function strips(i) { // every year of this unit, one row per variable
    const u = U[i], row = (arr, r, lbl) => `<span class="sl">${esc(lbl)}</span><div class="cells">${YEARS.map((yy, k) => `<i data-y="${k}" class="${k === S.yi ? 'cur' : ''}" title="${yy}" style="background:${zc(arr[sx(i, k, S.si)], r)}"></i>`).join('')}</div>`;
    return `<div id="strips">${row(z1, R.tz, u.t === 'T' ? t('temp') : t('sst'))}${u.t === 'T' ? row(z2, R.pz, t('precip')) : ''}${HAS_MIC ? row(z3, R.micz, u.t === 'T' ? t('mica_s') : t('chl')) : ''}<span class="yrs"><span>${YEARS[0]}</span><span>${YEARS[Y - 1]}</span></span></div><div class="note">${esc(t('strip_note'))}</div>`;
  }
  let timer = 0;
  $('#play').onclick = () => { S.playing = !S.playing; clearInterval(timer); if (S.playing) timer = setInterval(() => { S.yi = (S.yi + 1) % Y; renderAll(); }, 900); renderTime(); };
  $('#yprev').onclick = () => { if (S.yi > 0) { S.yi--; renderAll(); } }; $('#ynext').onclick = () => { if (S.yi < Y - 1) { S.yi++; renderAll(); } };
  window.addEventListener('keydown', e => { if (/INPUT|SELECT|TEXTAREA/.test(e.target.tagName)) return; if (e.key === 'ArrowLeft' && S.yi > 0) { S.yi--; renderAll(); } if (e.key === 'ArrowRight' && S.yi < Y - 1) { S.yi++; renderAll(); } });

  // ---------- panes ----------
  function climo(u) {
    const c = u.clim || {}, w = 372, h = 112, m = { l: 30, r: 34, t: 8, b: 16 }, line = u.t === 'T' ? c.t : c.sst, bars = u.t === 'T' ? c.p : null;
    if (!line && !bars) return '';
    const x = d3.scaleBand().domain(d3.range(12)).range([m.l, w - m.r]).padding(0.18); let s = `<svg viewBox="0 0 ${w} ${h}" width="100%" role="img" aria-label="climatograph">`;
    if (bars) { const mx = Math.max(60, d3.max(bars) || 0), yb = d3.scaleLinear().domain([0, mx]).range([h - m.b, m.t]); bars.forEach((v, k) => { if (v != null) s += `<rect x="${x(k).toFixed(1)}" y="${yb(v).toFixed(1)}" width="${x.bandwidth().toFixed(1)}" height="${(h - m.b - yb(v)).toFixed(1)}" fill="#BFD9D5"/>`; }); s += `<text x="${w - m.r + 4}" y="${m.t + 4}">${Math.round(mx)}</text><text x="${w - m.r + 4}" y="${h - m.b}">0 mm</text>`; }
    if (line) { const vals = line.filter(v => v != null), lo = Math.floor(d3.min(vals) - 1), hi = Math.ceil(d3.max(vals) + 1), yl = d3.scaleLinear().domain([lo, hi]).range([h - m.b, m.t]); const pts = line.map((v, k) => (v == null ? null : [x(k) + x.bandwidth() / 2, yl(v)])).filter(Boolean);
      s += `<path d="M${pts.map(p => p[0].toFixed(1) + ',' + p[1].toFixed(1)).join('L')}" fill="none" stroke="#C0392B" stroke-width="1.4"/>` + pts.map(p => `<circle cx="${p[0].toFixed(1)}" cy="${p[1].toFixed(1)}" r="1.8" fill="#C0392B"/>`).join('') + `<text x="${m.l - 4}" y="${m.t + 4}" text-anchor="end">${hi}°</text><text x="${m.l - 4}" y="${h - m.b}" text-anchor="end">${lo}°</text>`; }
    for (let k = 0; k < 12; k++) s += `<text x="${(x(k) + x.bandwidth() / 2).toFixed(1)}" y="${h - 4}" text-anchor="middle">${k + 1}</text>`;
    return s + `<line x1="${m.l}" x2="${w - m.r}" y1="${h - m.b}" y2="${h - m.b}" stroke="#D1D5DB"/></svg>`;
  }
  function zbar(i, yi, si, which) {
    const arr = which === 1 ? z1 : which === 2 ? z2 : z3, z = arr[sx(i, yi, si)], r = which === 1 ? R.tz : which === 2 ? R.pz : R.micz;
    if (z === -128) return `<div class="zb"><span class="bar"></span><span class="v">·</span></div>`;
    const w = Math.min(50, Math.abs(z) / 30 * 50); return `<div class="zb" title="${esc(anomTxt(i, yi, si, which))}"><span class="bar"><i style="left:${z >= 0 ? 50 : 50 - w}%;width:${w}%;background:${r(cl(z / 10, -3, 3))}"></i></span><span class="v">${esc(anomTxt(i, yi, si, which).replace(/ \(.*/, ''))}</span></div>`;
  }
  function ruleHTML(x) {
    const r = x.r, d = I.dir[r.dir] || ['', '', '·'], cls = r.dir === 'increase' ? 'increase' : r.dir === 'decrease' ? 'decrease' : 'other';
    const src = r.url ? `<a href="${esc(r.url)}" target="_blank" rel="noopener">${esc(r.cite || t('source'))}</a>` : esc(r.cite || '');
    return `<div class="rule"><span class="ar ${cls}">${d[2]}</span><div><div class="hd"><b>${esc(lab('trait', r.trait))}</b> ${esc(d[L()])}<span class="grade ${esc(r.grade)}" title="${esc(lab('grade', r.grade))}">${esc(r.grade)}</span><span class="cp"> ${x.spec === false ? esc(t('cat_level')) + ' · ' : ''}${esc(pick(r.c_zh, r.c_en))}${r.mgroup ? ' · ' + esc(lab('mgroup', r.mgroup)) + (r.mev ? ' ' + esc(lab('micev', r.mev)) : '') : ''}</span></div>`
      + (L() === 0 && r.sens_zh ? `<div class="sens">${esc(r.sens_zh)}</div>` : '') + `<div class="mech">${esc(pick(r.mech_zh, r.mech_en))}${r.eff ? ' (' + esc(r.eff) + ')' : ''}</div><div class="src">${esc(lab('trigger', r.tv))}${r.cond ? ' · ' + esc(r.cond) : ''} · ${src}</div></div></div>`;
  }
  function listWithMore(items, key, nshow) {
    const open = S.open[key]; let h = items.slice(0, open ? items.length : nshow).join('');
    if (items.length > nshow) h += `<button class="more" data-more="${esc(key)}">${esc(open ? t('show_less') : t('show_more', { n: items.length - nshow }))}</button>`;
    return h;
  }
  const cpl = n => `<span class="cp" title="${esc(t('coupling'))}">${esc(t('coupling'))} <b>${'●'.repeat(+n || 0)}${'○'.repeat(3 - (+n || 0))}</b></span>`;
  // one line per trait: which way the fired rules point; own rules win over category rules, opposite rules cancel out
  function dirsRaw(rules) {
    const by = new Map(); for (const x of rules) { if (x.r.dir === 'no_effect' || x.r.trait === 'other') continue; const o = by.get(x.r.trait) || by.set(x.r.trait, []).get(x.r.trait); o.push(x); }
    const out = [...by].map(([tr, xs]) => { const own = xs.filter(x => x.spec), u = own.length ? own : xs, up = u.some(x => x.r.dir === 'increase'), dn = u.some(x => x.r.dir === 'decrease'); return [tr, up && !dn ? 'increase' : dn && !up ? 'decrease' : up ? 'mixed' : u[0].r.dir]; });
    return out;
  }
  function dirsOf(rules, max) {
    const out = dirsRaw(rules);
    const h = out.slice(0, max).map(([tr, d]) => `<span class="${d === 'increase' || d === 'decrease' ? d : 'other'}" title="${esc((I.dir[d] || ['', ''])[L()])}">${esc(lab('trait', tr))} ${(I.dir[d] || ['', '', ''])[2]}</span>`).join('');
    return out.length ? `<div class="dirs">${h}${out.length > max ? `<span class="other">${esc(t('n_traits', { n: out.length - max }))}</span>` : ''}</div>` : '';
  }
  function foodsIn(i, yi) { // registered foods of this unit with the rules this year fires
    const byC = new Map(); for (const k of PL_BY.get(i) || []) { const p = D.places[k]; (byC.get(p.c) || byC.set(p.c, []).get(p.c)).push(p); }
    return [...byC].map(([cid, ps]) => { const c = COM.get(cid); return c && { c, ps, fr: firedRules(cid, triggers(i, yi, ps.map(p => p.win).find(w => w && w.length) || null)) }; }).filter(Boolean).sort((a, b) => (b.fr.length > 0) - (a.fr.length > 0) || b.c.coupling - a.c.coupling || b.fr.length - a.fr.length);
  }
  const wire = (el, again) => {
    el.querySelectorAll('[data-more]').forEach(bn => (bn.onclick = e => { e.stopPropagation(); S.open[bn.dataset.more] = !S.open[bn.dataset.more]; again(); }));
    el.querySelectorAll('[data-com]').forEach(x => (x.onclick = () => { S.com = x.dataset.com; S.ui = -1; openPane('food'); }));
    el.querySelectorAll('[data-goto]').forEach(x => (x.onclick = () => { const ui = +x.dataset.goto; if (ui >= 0) pickUnit(ui, null, true); }));
    el.querySelectorAll('[data-ask]').forEach(b => (b.onclick = () => window.__chat.ask(b.dataset.ask)));
    el.querySelectorAll('#strips i').forEach(c => (c.onclick = () => { S.yi = +c.dataset.y; renderAll(); }));
  };
  const evRow = e => `<div class="ev"><b>${esc(pick(e.zh, e.en))}</b> <span class="ty">${esc(lab('etype', e.type))} · ${esc(lab('cause', e.cause))}${e.mag ? ' · ' + esc(e.mag) : ''}</span><div class="note">${esc(pick(e.food_zh || e.sum_zh, e.sum_en))} ${e.url ? `<a href="${esc(e.url)}" target="_blank" rel="noopener">${esc(t('source'))}</a>` : ''}</div></div>`;
  function renderUnit() {
    const el = $('#pane-unit'), i = S.ui; if (i < 0) { el.innerHTML = ''; return; }
    const u = U[i], b = u.base || {}, yr = YEARS[S.yi], land = u.t === 'T'; wetLimb = !!u.wetlimb;
    let h = `<p class="uname">${esc(pick(u.zh, u.en))}</p><p class="uname2">${esc(land ? pick((D.biomes[u.biome] || {}).zh, (D.biomes[u.biome] || {}).en) : t('marine') + ' · ' + pick(u.realm_zh, u.realm_en))}${L() === 0 ? ' · ' + esc(u.en) : ''}</p>`;
    // conclusion first: what this year does to the foods grown here
    const tr = triggers(i, S.yi, null), tk = Object.keys(tr), fs = foodsIn(i, S.yi), hot = fs.filter(f => f.fr.length), calm = fs.filter(f => !f.fr.length);
    h += `<div class="lead"><b>${esc(!hasState(i, S.yi) ? t('m_nodata') : !fs.length ? t('no_foods') : hot.length ? t('u_lead', { y: yr, n: fs.length, m: hot.length }) : t('u_calm', { y: yr, n: fs.length }))}</b></div>`;
    h += `<div class="chips">${tk.length ? tk.map(k => trigChip(k, tr[k])).join('') : `<span class="chip">${esc(t('near_normal'))}</span>`}</div>`;
    const frow = ({ c, ps, fr }) => `<details class="food" data-d="f-${esc(c.id)}" ${S.open['d-f-' + c.id] ? 'open' : ''}><summary><div><span class="fn">${esc(pick(c.zh, c.en))}</span>${dirsOf(fr, 4)}</div></summary><div class="note" style="margin-top:6px">${esc(ps.map(p => pick(p.zh, p.en)).join(L() === 0 ? '、' : ', '))}${pick(c.win_zh, c.win_en) ? ' · ' + esc(t('window')) + ' ' + esc(pick(c.win_zh, c.win_en)) : ''}</div><div>${cpl(c.coupling)}</div>${listWithMore(fr.map(ruleHTML), 'f-' + c.id, 3)}<button class="more" data-com="${esc(c.id)}">${esc(t('all_places'))}</button></details>`;
    const cut1 = S.open.foods ? hot.length : 6;
    h += `<div style="margin-top:8px">${hot.slice(0, cut1).map((f, k) => (k < 3 ? frow(f) : `<div class="xtra">${frow(f)}</div>`)).join('')}${hot.length > 6 ? `<button class="more xtra" data-more="foods">${esc(S.open.foods ? t('show_less') : t('show_more', { n: hot.length - 6 }))}</button>` : ''}</div>`;
    if (calm.length) h += `<div class="quiet xtra">${esc(t('calm_foods'))} ${esc(calm.map(f => pick(f.c.zh, f.c.en)).join(L() === 0 ? '、' : ', '))}</div>`;
    if (fs.length) h += `<div class="note xtra">${esc(t('caveat'))}</div>`;
    if (S.ai) h += `<button class="askbtn xtra" data-ask="${esc(t('ask_unit', { n: pick(u.zh, u.en), y: yr }))}">${esc(t('ask_ai'))}</button>`;
    // state this year
    h += fold('state', t('s_state') + ' · ' + yr, t('s_state_sub'), `<div class="st"><span class="h"></span><span class="h">${esc(land ? t('temp') : t('sst'))}</span><span class="h">${esc(land ? t('precip') : '')}</span>` + SEAS.map((q, si) => `<span>${esc(lab('seasonShort', q))}</span>${zbar(i, S.yi, si, 1)}${land ? zbar(i, S.yi, si, 2) : '<span></span>'}`).join('') + '</div>', !fs.length);
    h += fold('hist', t('s_hist'), lab('season', SEAS[S.si]), strips(i), !fs.length);
    const evs = EV_BY.get(i + '|' + yr) || [];
    if (evs.length) h += fold('ev', t('s_events') + ' · ' + yr, evs.length, listWithMore(evs.map(k => evRow(D.events[k])), 'ev', 4));
    const MICK = land ? ['mic_biomass_c', 'fungi_bacteria_ratio', 'mycorrhiza_dominant', 'fungal_richness_am', 'fungal_richness_ecm', 'n_fixation_rate', 'soil_respiration_ann', 'mic_activity_mean', 'mic_season_amp'] : ['chl_mean', 'chl_seasonal_amp', 'bloom_month'];
    const mick = MICK.filter(k => b[k] != null);
    const keys = (land ? ['t_mean_ann', 't_warmest_month', 't_coldest_month', 'dtr_mean', 'p_ann', 'p_driest_month', 'aridity_index', 'elev_mean', 'elev_max', 'koppen_dominant', 'soil_ph', 'soil_soc', 'soil_clay', 'soil_sand', 'soil_n', 'cropland_share', 'pasture_share', 'tree_cover_share'] : ['sst_mean_ann', 'sst_warmest_month', 'sst_coldest_month', 'depth_mean', 'shelf_share', 'salinity', 'o2_surface', 'nitrate_surface']).filter(k => b[k] != null);
    h += fold('base', t('s_default'), t('s_default_sub'), `<div class="meta" style="margin-bottom:6px"><code>${esc(u.id)}</code><span>${esc(pick(u.realm_zh, u.realm_en))}</span>${u.area ? `<span>${d3.format(',.0f')(u.area)} ${esc(t('km2'))}</span>` : ''}</div>${climo(u)}<dl class="kv grid2" style="margin-top:6px">` + keys.map(k => { const d = I.base[k] || [k, k, '', 1], v = d[3] < 0 ? b[k] : (+b[k]).toFixed(d[3]); return `<div style="display:contents"><dt>${esc(d[L()])}</dt><dd>${esc(v)}${d[2] ? ' ' + esc(d[2]) : ''}</dd></div>`; }).join('') + '</dl>');
    const hasMicZ = (() => { for (let si = 0; si < NS; si++) if (z3[sx(i, S.yi, si)] !== -128) return true; return false; })(), fmk = FM_BY.get(i) || [];
    if (mick.length || hasMicZ || fmk.length) {
      let q = '';
      if (hasMicZ) q += `<div class="st" style="grid-template-columns:52px 1fr"><span class="h"></span><span class="h">${esc(land ? t('mica') : t('chl'))}</span>` + SEAS.map((x, si) => `<span>${esc(lab('seasonShort', x))}</span>${zbar(i, S.yi, si, 3)}`).join('') + `</div><div class="note" style="margin:4px 0 8px">${esc(land ? t('mica_note') : t('chl_note'))}</div>`;
      if (u.wetlimb) q += `<div class="note" style="margin-bottom:6px">${esc(t('wetlimb_note'))}</div>`;
      if (mick.length) q += `<dl class="kv grid2">` + mick.map(k => { const d = I.base[k] || [k, k, '', 2], raw = b[k], v = (k === 'mycorrhiza_dominant' || k === 'bloom_month') ? raw : (+raw).toFixed(d[3] < 0 ? 0 : d[3]); return `<div style="display:contents"><dt>${esc(d[L()])}${(u.micev || {})[k] ? ` <span class="grade" title="${esc(lab('micevfull', (u.micev || {})[k]))}">${esc(lab('micev2', (u.micev || {})[k]))}</span>` : ''}</dt><dd>${esc(v)}${d[2] ? ' ' + esc(d[2]) : ''}</dd></div>`; }).join('') + '</dl>';
      if (fmk.length) q += `<div style="margin-top:8px">` + listWithMore(fermGroups(fmk), 'fm', 2) + '</div>';
      h += fold('mic', t('s_microbe'), t('s_microbe_sub'), q);
    }
    const tel = D.tele.filter(x => x.act && x.act[S.yi] && x.bbox && u.lon >= x.bbox[0] && u.lon <= x.bbox[2] && u.lat >= x.bbox[1] && u.lat <= x.bbox[3]);
    if (tel.length) h += fold('tele', t('s_modes'), tel.length, tel.map(x => `<div class="ev"><span class="chip ${esc(x.effect)}">${esc(lab('effect', x.effect))}</span>${esc(x.index)} · ${esc(pick(x.sum_zh, x.sum_en))}</div>`).join(''));
    el.innerHTML = h; wire(el, renderUnit);
  }
  function renderEvent() {
    const el = $('#pane-event'), e = D.events[S.ev]; if (!e) { el.innerHTML = ''; return; }
    const when = [e.start || e.y0, e.end && e.end !== e.start ? e.end : ''].filter(Boolean).join(' – '), us = (e.units || []).map(x => uidx.get(x)).filter(x => x != null);
    el.innerHTML = `<p class="uname">${esc(pick(e.zh, e.en))}</p><p class="uname2">${esc(lab('etype', e.type))} · ${esc(lab('cause', e.cause))} · ${esc(when)}</p>`
      + (L() === 0 && e.food_zh ? `<div class="lead"><b>${esc(t('ev_food'))}</b></div><div class="ev" style="border:0">${esc(e.food_zh)}</div>` : '') + `<div class="ev">${esc(pick(e.sum_zh, e.sum_en))}${e.mag ? `<div class="ty">${esc(e.mag)}</div>` : ''}${e.url ? `<div><a href="${esc(e.url)}" target="_blank" rel="noopener">${esc(t('source'))}</a></div>` : ''}</div>`
      + (us.length ? fold('eu', t('ev_units'), us.length, us.map(x => `<button class="frow" data-goto="${x}"><b>${esc(pick(U[x].zh, U[x].en))}</b></button>`).join(''), true) : '');
    wire(el, renderEvent);
  }
  // ---------- foods: ranked by how much this year pushes their places ----------
  const impMemo = new Map();
  function impact(yi, keep) { // keep: only places that pass this test
    if (!keep && impMemo.has(yi)) return impMemo.get(yi);
    const by = d3.group(keep ? D.places.filter(keep) : D.places, p => p.c), out = D.commodities.map(c => { const ps = by.get(c.id) || []; let a = 0, z = 0, n = 0; const seen = new Map();
      for (const p of ps) { const ui = uidx.get(p.unit); if (ui == null || !hasState(ui, yi)) continue; n++; const fr = firedRules(c.id, triggers(ui, yi, p.win)).filter(x => !/^(el_nino|la_nina|iod_)/.test(x.r.tv)); if (!fr.length) continue; a++; const tr = triggers(ui, yi, p.win); z += d3.max(fr, x => Math.abs((tr[x.r.tv] || {}).z || 1.5)); fr.forEach(x => seen.set(x.k, x)); }
      return { c, n, a, z: a ? z / a : 0, score: a / (n + 2) * (a ? z / a : 0), fr: [...seen.values()].sort((p, q) => q.spec - p.spec) }; }).sort((p, q) => q.score - p.score);
    if (!keep) impMemo.set(yi, out); return out;
  }
  function foodList() {
    const q = norm(S.fq.trim()), all = impact(S.yi).filter(x => (!S.fcat || x.c.cat === S.fcat) && (!q || norm(x.c.zh + '|' + x.c.en + '|' + x.c.latin).includes(q))), free = !q && !S.fcat, show = free && !S.all ? all.filter(x => x.a).slice(0, 12) : all;
    $('#flist').innerHTML = (free ? `<div class="lead"><b>${esc(t('f_top', { y: YEARS[S.yi] }))}</b>${esc(t('f_how'))}</div>` : '') + (show.length ? show.map(x => `<button class="frow" data-com="${esc(x.c.id)}"><div class="r1"><span><b>${esc(pick(x.c.zh, x.c.en))}</b> <small>${esc(lab('cat', x.c.cat))}</small></span><span class="n">${esc(x.n ? t('f_n', { a: x.a, n: x.n }) : '·')}</span></div>${dirsOf(x.fr, 3)}</button>`).join('') : `<div class="empty">${esc(t('q_none'))}</div>`) + (free ? `<button class="more" id="fall">${esc(S.all ? t('show_less') : t('f_all', { n: D.commodities.length }))}</button>` : '');
    wire($('#flist'), foodList); const fa = $('#fall'); if (fa) fa.onclick = () => { S.all = !S.all; foodList(); };
  }
  function renderFood() {
    const el = $('#pane-food'), c = COM.get(S.com);
    if (!c) {
      const cats = [...new Set(D.commodities.map(x => x.cat))];
      if (!$('#fq') || el.dataset.l !== S.lang) { el.dataset.l = S.lang;
        el.innerHTML = `<div class="fbar"><input class="sel" id="fq" type="text" inputmode="search" autocomplete="off" placeholder="${esc(t('f_find'))}" aria-label="${esc(t('f_find'))}"><select class="sel" id="fcat" aria-label="${esc(t('all_cats'))}"><option value="">${esc(t('all_cats'))}</option>${cats.map(k => `<option value="${esc(k)}">${esc(lab('cat', k))}</option>`).join('')}</select></div><div id="flist"></div>`;
        $('#fq').value = S.fq; $('#fcat').value = S.fcat; $('#fq').oninput = e => { S.fq = e.target.value; foodList(); }; $('#fcat').onchange = e => { S.fcat = e.target.value; foodList(); }; }
      foodList(); return;
    }
    const m = D.rmap[c.id] || { s: [], c: [] }, im = impact(S.yi).find(x => x.c === c), yr = YEARS[S.yi];
    const pls = D.places.filter(p => p.c === c.id).map(p => { const ui = uidx.get(p.unit), tr = ui != null ? triggers(ui, S.yi, p.win) : {}; return { p, ui, tr, fr: ui != null ? firedRules(c.id, tr) : [] }; }).sort((a, b) => b.fr.length - a.fr.length);
    let h = `<button class="back" id="fback">‹ ${esc(t('f_back'))}</button><p class="uname">${esc(pick(c.zh, c.en))}</p><p class="uname2"><i>${esc(c.latin || '')}</i> · ${esc(lab('cat', c.cat))}</p>`;
    h += `<div class="lead"><b>${esc(!im.n ? t('f_nostate') : im.a ? t('f_lead', { y: yr, a: im.a, n: im.n }) : t('f_calm', { y: yr, n: im.n }))}</b></div>${dirsOf(im.fr, 6)}${S.ai ? `<button class="askbtn" data-ask="${esc(t('ask_food', { n: pick(c.zh, c.en), y: yr }))}">${esc(t('ask_ai'))}</button>` : ''}`;
    h += `<div class="sec"><h3>${esc(t('places'))} · ${yr}<small>${esc(t('nplaces', { n: pls.length }))}</small></h3>` + listWithMore(pls.map(({ p, ui, tr, fr }) => { const tk = Object.keys(tr); wetLimb = ui != null && !!U[ui].wetlimb; return `<button class="frow" data-goto="${ui ?? -1}"><div class="r1"><b>${esc(pick(p.zh, p.en))}</b><small>${esc(p.iso || '')}</small></div>${dirsOf(fr, 3) || `<small>${esc(t('near_normal'))}</small>`}<div class="chips">${tk.filter(k => !tr[k].mode).slice(0, 3).map(k => trigChip(k, tr[k])).join('')}</div></button>`; }), 'pl', 6) + '</div>';
    const all = m.s.map(k => ({ k, r: D.rules[k], spec: true })).concat(m.c.map(k => ({ k, r: D.rules[k], spec: false }))), fk = FERM.map((f, k) => k).filter(k => FERM[k].c === c.id);
    h += fold('fwhy', t('f_about'), '', `${cpl(c.coupling)}<dl class="kv" style="grid-template-columns:auto 1fr;margin-top:8px"><dt>${esc(t('window'))}</dt><dd style="font-family:var(--sans);text-align:left">${esc(pick(c.win_zh, c.win_en))}</dd>${L() === 0 && c.why_zh ? `<dt>${esc(t('why'))}</dt><dd style="font-family:var(--sans);text-align:left">${esc(c.why_zh)}</dd>` : ''}</dl>`);
    h += fold('frules', t('rules_all'), t('nrules', { n: all.length }), all.length ? listWithMore(all.map(ruleHTML), 'ra', 6) : `<div class="empty">·</div>`);
    if (fk.length) h += fold('fferm', t('s_ferment'), t('nferm', { n: fk.length }), listWithMore(fermGroups(fk), 'fmc', 3));
    el.dataset.l = ''; el.innerHTML = h + `<div class="caveat">${esc(t('caveat'))}</div>`; wire(el, renderFood);
    $('#fback').onclick = () => { S.com = ''; openPane('food'); };
  }

  // ---------- microbial monitor (rules fixed in spec/预注册 菌群监测.md) ----------
  const MW = 10, MA = 20, REF = 2.3; // watch and alert at 1.0 and 2.0 s.d. (packed z is x10, truncated); REF = percent beyond 2 s.d. on each side if nothing changed
  const MY0 = { T: 0, M: Math.max(0, YEARS.indexOf(1998)) }; // chlorophyll starts in 1998
  const MIDX = { T: d3.range(N).filter(i => U[i].t === 'T'), M: d3.range(N).filter(i => U[i].t === 'M') };
  const mz = (i, yi, si) => z3[sx(i, yi, si)];
  const monMemo = new Map();
  function monStat(r, yi, si) {
    const key = r + yi + '|' + si; if (monMemo.has(key)) return monMemo.get(key);
    const o = { n: 0, al: 0, wl: 0, wh: 0, ah: 0 };
    for (const i of MIDX[r]) { const z = mz(i, yi, si); if (z === -128) continue; o.n++; if (z <= -MA) o.al++; else if (z <= -MW) o.wl++; else if (z >= MA) o.ah++; else if (z >= MW) o.wh++; }
    o.ok = o.n >= MIDX[r].length * 0.5; monMemo.set(key, o); return o;
  }
  const BORDER = ['1', '2', '3', '7', '9', '14', '13', '12', '8', '4', '5', '10', '6', '11']; // warm and wet to cold
  const monGroups = r => { const m = new Map(); for (const i of MIDX[r]) { const u = U[i], k = r === 'T' ? u.biome : u.realm_en; if (r === 'T' && k === '0') continue; (m.get(k) || m.set(k, []).get(k)).push(i); } return m; };
  const GROUPS = { T: monGroups('T'), M: monGroups('M') };
  function grpMean(ids, yi, si) { let s = 0, a = 0, c = 0; for (const i of ids) { const z = mz(i, yi, si); if (z === -128) continue; const w = U[i].area || 0; s += z / 10 * w; a += w; c++; } return c >= ids.length * 0.5 && a > 0 ? s / a : null; }
  function streak(i, yi, si) { // consecutive quarters, this one included, beyond 1 s.d. in the same direction
    if (si === 0) return null; const z0 = mz(i, yi, si); if (z0 === -128 || Math.abs(z0) < MW) return 0;
    let c = 0, y = yi, s = si; while (y >= 0) { const z = mz(i, y, s); if (z === -128 || Math.abs(z) < MW || (z > 0) !== (z0 > 0)) break; c++; if (--s === 0) { s = 4; y--; } } return c;
  }
  function doubtful(i, yi, si, k) { // long run that neither independent rainfall nor temperature supports: the modelled soil moisture is suspect
    if (U[i].t !== 'T' || !k || k < 4) return false; const hi = mz(i, yi, si) > 0; let y = yi, s = si, p = 0, np = 0, a = 0, na = 0;
    for (let q = 0; q < k; q++) { const b = z2[sx(i, y, s)], c = z1[sx(i, y, s)]; if (b !== -128) { p += b / 10; np++; } if (c !== -128) { a += c / 10; na++; } if (--s === 0) { s = 4; y--; } }
    if (!np) return false; p /= np; a = na ? a / na : 0; return Math.abs(p) < 0.5 && (hi ? a < 0.5 : a > -0.5);
  }
  function latestQuarter(r) { for (let y = Y - 1; y >= 0; y--) for (let s = 4; s >= 1; s--) if (monStat(r, y, s).ok) return [y, s]; return [Y - 1, 4]; }
  const qName = (yi, si) => YEARS[yi] + ' · ' + lab('season', SEAS[si]);
  const pct = (a, b) => (b ? (100 * a / b).toFixed(1) + '%' : '·');
  function drivers(i, yi, si) { // which climate deviation came with it, same season
    const out = [], a = z1[sx(i, yi, si)], b = z2[sx(i, yi, si)], land = U[i].t === 'T';
    if (a !== -128 && a >= MW) out.push(land ? 'heat' : 'sst_warm'); if (a !== -128 && a <= -MW) out.push(land ? 'cold' : 'sst_cold');
    if (land && b !== -128 && b >= MW) out.push('wet'); if (land && b !== -128 && b <= -MW) out.push('drought'); return out;
  }
  const isAlert = i => { const z = mz(i, S.yi, S.si); return z !== -128 && Math.abs(z) >= MA; };
  function monChart(r) {
    const w = 376, h = 104, m = { l: 30, r: 4, t: 8, b: 16 }, st = YEARS.map((y, k) => monStat(r, k, S.si)), mx = Math.max(6, d3.max(st, o => (o.ok ? Math.max(o.al, o.ah) / o.n * 100 : 0)));
    const ks = d3.range(MY0[r], Y), x = d3.scaleBand().domain(ks).range([m.l, w - m.r]).padding(0.18), y = d3.scaleLinear().domain([-mx, mx]).range([h - m.b, m.t]);
    let s = `<svg id="monsvg" viewBox="0 0 ${w} ${h}" width="100%" role="img" aria-label="${esc(t('m_trend'))}">`;
    if (S.yi >= MY0[r]) s += `<rect x="${x(S.yi) - 1}" y="${m.t - 4}" width="${x.bandwidth() + 2}" height="${h - m.b - m.t + 6}" fill="rgba(200,64,78,.10)" stroke="#C8404E" stroke-width=".8"/>`;
    for (const v of [REF, -REF]) s += `<line x1="${m.l}" x2="${w - m.r}" y1="${y(v)}" y2="${y(v)}" stroke="#9CA3AF" stroke-width=".7" stroke-dasharray="2 2"/>`;
    st.forEach((o, k) => { if (!o.ok) return; const hi = o.ah / o.n * 100, lo = o.al / o.n * 100;
      s += `<rect x="${x(k).toFixed(1)}" width="${x.bandwidth().toFixed(1)}" y="${y(hi).toFixed(1)}" height="${(y(0) - y(hi)).toFixed(1)}" fill="#4E8A4A"/><rect x="${x(k).toFixed(1)}" width="${x.bandwidth().toFixed(1)}" y="${y(0)}" height="${(y(-lo) - y(0)).toFixed(1)}" fill="#7A5A93"/>`; });
    s += `<line x1="${m.l}" x2="${w - m.r}" y1="${y(0)}" y2="${y(0)}" stroke="#6B7280" stroke-width=".7"/>`;
    const tk = Math.floor(mx / 2) || 1; for (const v of [tk, 0, -tk]) s += `<text x="${m.l - 4}" y="${y(v) + 3}" text-anchor="end">${Math.abs(v)}%</text>`;
    for (const k of ks) if (YEARS[k] % 5 === 0) s += `<text x="${x(k) + x.bandwidth() / 2}" y="${h - 4}" text-anchor="middle">${YEARS[k]}</text>`;
    for (const k of ks) s += `<rect data-y="${k}" x="${x(k) - 0.7}" width="${x.step()}" y="0" height="${h - m.b}" fill="transparent" style="cursor:pointer"><title>${YEARS[k]}${st[k].ok ? ` · ${t('hi')} ${pct(st[k].ah, st[k].n)} · ${t('lo')} ${pct(st[k].al, st[k].n)}` : ' · ' + t('no_data')}</title></rect>`;
    return s + '</svg>';
  }
  function monPeriods(r, si) { // out-of-baseline years exceed 2 s.d. more easily, so recent years are read against the 1980s as well as the baseline
    const y1 = YEARS[Y - 1], P = r === 'T' ? [[1982, 1990, 'm_p_early'], [1991, 2020, 'm_p_base'], [2021, y1, 'm_p_now']] : [[1998, 2020, 'm_p_base'], [2021, y1, 'm_p_now']];
    const rows = P.map(([a, b, k]) => { let n = 0, lo = 0, hi = 0, last = a; for (let y = a; y <= b; y++) { const o = monStat(r, YEARS.indexOf(y), si); if (!o.ok) continue; n += o.n; lo += o.al; hi += o.ah; last = y; } return { a, b: last, k, lo: 100 * lo / n, hi: 100 * hi / n }; });
    return `<div class="mper"><span></span><span class="h">${esc(t('m_al'))}</span><span class="h">${esc(t('m_ah'))}</span>${rows.map(x => `<span>${x.a}–${x.b} <small>${esc(t(x.k))}</small></span><span class="v">${x.lo.toFixed(1)}%</span><span class="v">${x.hi.toFixed(1)}%</span>`).join('')}</div>`;
  }
  function renderMic() {
    const el = $('#pane-mic'), r = S.mr, yi = S.yi, si = S.si, o = monStat(r, yi, si), lq = latestQuarter(r);
    const sig = r === 'T' ? t('mica') : t('chl'), seg = (v, k) => `<button data-mr="${v}" aria-pressed="${r === v}">${esc(t(k))}</button>`;
    let h = `<div class="mhead"><div><p class="uname">${esc(t('m_title'))}</p><p class="uname2">${esc(qName(yi, si))}</p></div><div class="seg">${seg('T', 'm_land')}${seg('M', 'm_sea')}</div></div>`;
    h += `<div class="mfresh"><span>${esc(sig)} <span class="grade">${esc(t(r === 'T' ? 'm_inferred' : 'm_observed'))}</span></span><button class="more" id="mlatest">${esc(t('m_latest'))} ${esc(YEARS[lq[0]] + ' ' + lab('seasonShort', SEAS[lq[1]]))}</button></div>`;
    if (YEARS[yi] > 2025 && r === 'T') h += `<div class="note" style="margin:-4px 0 8px">${esc(t('m_prov').replace('{y}', YEARS[yi]))}</div>`;
    if (!o.ok) h += `<div class="empty">${esc(t('m_nodata'))}</div>`;
    else {
      const parts = [['al', o.al], ['wl', o.wl], ['nn', o.n - o.al - o.wl - o.wh - o.ah], ['wh', o.wh], ['ah', o.ah]];
      h += `<div class="mbar">${parts.map(([k, v]) => `<i class="b-${k}" style="flex:${v}" title="${esc(t('m_' + k))} ${v}"></i>`).join('')}</div><div class="mleg">${parts.map(([k, v]) => `<span><i class="b-${k}"></i>${esc(t('m_' + k))}<b>${v}</b></span>`).join('')}</div>`;
      h += `<div class="note" style="margin-top:6px">${esc(t('m_share', { n: o.n, lo: pct(o.al, o.n), hi: pct(o.ah, o.n) }))}</div>`;
    }
    h += `<div class="sec"><h3>${esc(t('m_trend'))}<small>${esc(lab('season', SEAS[si]))}</small></h3>${monChart(r)}${monPeriods(r, si)}<div class="note">${esc(t(r === 'T' ? 'm_trend_note_T' : 'm_trend_note_M'))}</div></div>`;
    // biome or realm by year
    const gs = r === 'T' ? BORDER.filter(k => GROUPS.T.has(k)).map(k => [k, GROUPS.T.get(k)]) : [...GROUPS.M].sort((a, b) => d3.mean(b[1], i => U[i].lat) - d3.mean(a[1], i => U[i].lat));
    h += `<div class="sec"><h3>${esc(t(r === 'T' ? 'm_bybiome' : 'm_byrealm'))}<small>${YEARS[MY0[r]]} – ${YEARS[Y - 1]}</small></h3><div class="mheat ${r === 'M' ? 'sea' : ''}">` + gs.map(([k, ids]) => {
      const full = r === 'T' ? pick((D.biomes[k] || {}).zh, (D.biomes[k] || {}).en) : '', nm = r === 'T' ? lab('biomeShort', k) : pick(U[ids[0]].realm_zh, U[ids[0]].realm_en), cur = grpMean(ids, yi, si);
      return `<span class="nm" title="${esc(full || nm)} · ${ids.length}">${r === 'T' ? `<i style="background:${(D.biomes[k] || {}).color}"></i>` : ''}${esc(nm)}</span><div class="cells">${YEARS.map((y, q) => { if (q < MY0[r]) return ''; const v = grpMean(ids, q, si); return `<i data-y="${q}" class="${q === yi ? 'cur' : ''}" title="${y}${v == null ? '' : ' ' + (v > 0 ? '+' : '') + v.toFixed(1) + 'σ'}" style="background:${v == null ? MISS : R.micz(cl(v, -1.5, 1.5))}"></i>`; }).join('')}</div><span class="v">${cur == null ? '·' : (cur > 0 ? '+' : cur < 0 ? '−' : '') + Math.abs(cur).toFixed(1)}</span>`; }).join('') + `</div><div class="note">${esc(t('m_heat_note'))}</div></div>`;
    // watchlist
    if (o.ok) {
      let L1 = MIDX[r].filter(isAlert).map(i => ({ i, z: mz(i, yi, si), k: streak(i, yi, si), f: new Set((PL_BY.get(i) || []).map(p => D.places[p].c)).size }));
      if (S.ms === 'food') L1 = L1.filter(x => x.f); L1.sort(S.ms === 'long' ? (a, b) => doubtful(a.i, yi, si, a.k) - doubtful(b.i, yi, si, b.k) || (b.k || 0) - (a.k || 0) || Math.abs(b.z) - Math.abs(a.z) : (a, b) => Math.abs(b.z) - Math.abs(a.z) || (b.k || 0) - (a.k || 0));
      h += `<div class="sec"><h3>${esc(t('m_watch'))}<small>${L1.length}</small></h3><div class="seg" style="margin-bottom:4px">${['big', 'long', 'food'].map(k => `<button data-ms="${k}" aria-pressed="${S.ms === k}">${esc(t('m_s_' + k))}</button>`).join('')}</div>`
        + (L1.length ? listWithMore(L1.map(x => { const u = U[x.i], hi = x.z > 0, foods = [...new Set((PL_BY.get(x.i) || []).map(p => D.places[p].c))].map(c => COM.get(c)).filter(Boolean);
          return `<div class="mw ${S.ui === x.i ? 'on' : ''}" data-u="${x.i}" tabindex="0" role="button"><div class="l1"><b>${esc(pick(u.zh, u.en))}</b><span class="z ${hi ? 'hi' : 'lo'}">${hi ? '+' : '−'}${(Math.abs(x.z) / 10).toFixed(1)}σ</span></div><div class="l2">${x.k > 1 ? `<span class="chip ${hi ? 'mic_high' : 'mic_low'}">${esc(t('m_streak', { n: x.k }))}</span>` : ''}${drivers(x.i, yi, si).map(k => `<span class="chip ${k}">${esc(lab('trigger', k))}</span>`).join('')}${doubtful(x.i, yi, si, x.k) ? `<span class="chip hab" title="${esc(t('m_doubt_note'))}">${esc(t('m_doubt'))}</span>` : ''}${(u.lowb || []).includes(si) ? `<span class="chip" title="${esc(t('m_lowb_note'))}">${esc(t('m_lowb'))}</span>` : ''}${u.wetlimb ? `<span class="chip" title="${esc(t('wetlimb_note'))}">${esc(t('m_wetlimb'))}</span>` : ''}${foods.length ? `<span class="fd">${esc(foods.slice(0, 4).map(c => pick(c.zh, c.en)).join(L() === 0 ? '、' : ', '))}${foods.length > 4 ? ' +' + (foods.length - 4) : ''}</span>` : ''}</div>${S.ui === x.i ? strips(x.i) + `<button class="more" data-go="${x.i}">${esc(t('m_open'))}</button>` : ''}</div>`; }), 'mw', 8) : `<div class="empty">${esc(t('m_none'))}</div>`) + `<div class="note">${esc(t('m_watch_note'))}</div></div>`;
      // foods registered inside alert units
      const fx = new Map(); for (const i of MIDX[r].filter(isAlert)) for (const p of PL_BY.get(i) || []) { const c = D.places[p].c, e = fx.get(c) || fx.set(c, { lo: new Set(), hi: new Set() }).get(c); (mz(i, yi, si) > 0 ? e.hi : e.lo).add(i); }
      const fl = [...fx].map(([c, e]) => ({ c: COM.get(c), n: e.lo.size + e.hi.size, e })).filter(x => x.c).sort((a, b) => b.n - a.n || b.c.coupling - a.c.coupling);
      h += `<div class="sec"><h3>${esc(t('m_foods'))}<small>${fl.length}</small></h3>` + (fl.length ? listWithMore(fl.map(x => `<div class="ev" data-com="${esc(x.c.id)}" style="cursor:pointer;display:flex;justify-content:space-between;gap:8px"><span><b>${esc(pick(x.c.zh, x.c.en))}</b> <span class="ty">${esc(lab('cat', x.c.cat))}</span></span><span class="cp">${x.e.lo.size ? esc(t('lo')) + ' ' + x.e.lo.size : ''}${x.e.lo.size && x.e.hi.size ? ' · ' : ''}${x.e.hi.size ? esc(t('hi')) + ' ' + x.e.hi.size : ''}</span></div>`), 'mf', 6) : `<div class="empty">${esc(t('m_nofoods'))}</div>`) + `<div class="note">${esc(t('m_foods_note'))}</div></div>`;
    }
    const evs = D.events.filter(e => e.mic && e.y0 <= YEARS[yi] && YEARS[yi] <= e.y1);
    h += `<div class="sec"><h3>${esc(t('m_events'))} · ${YEARS[yi]}<small>${evs.length}</small></h3>` + (evs.length ? listWithMore(evs.map(e => `<div class="ev"><b>${esc(pick(e.zh, e.en))}</b><div class="ty"><i>${esc((e.organism || '').split(';').slice(0, 2).join(','))}</i>${e.start ? ' · ' + esc(e.start) : ''}</div><div class="note">${esc(pick(e.food_zh || e.sum_zh, e.sum_en))} ${e.url ? `<a href="${esc(e.url)}" target="_blank" rel="noopener">${esc(t('source'))}</a>` : ''}</div></div>`), 'me', 4) : `<div class="empty">${esc(t('m_noevents'))}</div>`) + `<div class="note">${esc(t('m_events_note'))}</div></div>`;
    h += `<div class="caveat">${esc(t('m_caveat'))}</div>`;
    el.innerHTML = h;
    const jump = k => { S.yi = k; renderAll(); };
    el.querySelectorAll('[data-mr]').forEach(b => (b.onclick = () => { S.mr = b.dataset.mr; S.open = {}; const q = latestQuarter(S.mr); if (!monStat(S.mr, S.yi, S.si).ok) { S.yi = q[0]; S.si = q[1]; } renderAll(); }));
    el.querySelectorAll('[data-ms]').forEach(b => (b.onclick = () => { S.ms = b.dataset.ms; renderMic(); }));
    el.querySelectorAll('#monsvg [data-y], .mheat [data-y]').forEach(b => (b.onclick = () => jump(+b.dataset.y)));
    $('#mlatest').onclick = () => { S.yi = lq[0]; S.si = lq[1]; renderAll(); };
    el.querySelectorAll('.mw').forEach(x => { const go = e => { if (e.target.dataset.go) { pickUnit(+x.dataset.u, null, true); return; } S.ui = +x.dataset.u; S.pt = null; renderAll(); fly(S.ui); }; x.onclick = go; x.onkeydown = e => { if ((e.key === 'Enter' || e.key === ' ') && e.target === x) { e.preventDefault(); go(e); } }; });
    el.querySelectorAll('[data-more]').forEach(b => (b.onclick = () => { S.open[b.dataset.more] = !S.open[b.dataset.more]; renderMic(); }));
    el.querySelectorAll('[data-com]').forEach(x => (x.onclick = () => { S.com = x.dataset.com; S.ui = -1; openPane('food'); }));
  }
  let VERD = null;
  function renderCase() {
    const el = $('#pane-case'); if (!VERD) VERD = D.cases.map(caseVerdict);
    const cnt = d3.rollup(VERD, v => v.length, d => d.v), cats = [...new Set(D.cases.map(c => c.cat))].filter(Boolean);
    let h = `<div class="note">${esc(t('case_hint'))}</div><div style="margin:8px 0">` + ['v_hit', 'v_miss', 'v_split', 'v_state', 'v_none', 'v_nodata'].map(k => `<span class="verdict ${k === 'v_hit' ? 'hit' : k === 'v_miss' ? 'miss' : ''}">${esc(t(k))} ${cnt.get(k) || 0}</span> `).join('') + `</div><select class="sel" id="casecat"><option value="">${esc(t('all_cats'))}</option>` + cats.map(k => `<option value="${esc(k)}" ${S.caseCat === k ? 'selected' : ''}>${esc(lab('cat', k))}</option>`).join('') + '</select>';
    const idx = d3.range(D.cases.length).filter(k => !S.caseCat || D.cases[k].cat === S.caseCat).sort((a, b) => D.cases[b].year - D.cases[a].year);
    for (const k of idx) { const c = D.cases[k], v = VERD[k], on = S.cas === k;
      h += `<div class="case ${on ? 'on' : ''}" data-k="${k}"><span class="y">${c.year}</span><b>${esc(pick(c.c_zh, c.c_en))}</b> · ${esc(pick(c.zh, c.en))} <span class="verdict ${v.v === 'v_hit' ? 'hit' : v.v === 'v_miss' ? 'miss' : ''}">${esc(t(v.v))}</span>`;
      if (on) { const d = I.dir[c.dir] || ['', '', ''];
        h += `<div class="sec"><h3>${esc(t('recorded'))}</h3><div><b>${esc(lab('trait', c.trait))}</b> ${esc(d[L()])} ${d[2]} </div>${c.value !== '' && c.value != null ? `<div class="src">${esc(c.metric || '')}: ${esc(c.value)} ${esc(c.unitv || '')}${c.ref ? ' (' + esc(t('ref')) + ' ' + esc(c.ref) + ')' : ''}</div>` : ''}<div class="note">${esc(pick(c.sum_zh, c.sum_en))} ${c.url ? `<a href="${esc(c.url)}" target="_blank" rel="noopener">${esc(t('source'))}</a>` : ''}</div></div>`
          + `<div class="sec"><h3>${esc(t('engine'))}</h3><div>${Object.keys(v.tr).length ? Object.keys(v.tr).map(q => trigChip(q, v.tr[q])).join('') : `<span class="chip">${esc(t(v.v === 'v_nodata' ? 'no_data' : 'near_normal'))}</span>`}</div>${v.rules.slice(0, 4).map(ruleHTML).join('')}</div>`; }
      h += '</div>'; }
    el.innerHTML = h;
    $('#casecat').onchange = e => { S.caseCat = e.target.value; renderCase(); };
    el.querySelectorAll('.case').forEach(x => (x.onclick = e => { if (e.target.tagName === 'A') return; const k = +x.dataset.k, c = D.cases[k]; S.cas = S.cas === k ? -1 : k; if (S.cas >= 0) { const yi = YEARS.indexOf(c.year); if (yi >= 0) S.yi = yi; const ui = uidx.get(c.unit); S.ui = ui ?? -1; S.pt = c.lon != null ? [c.lon, c.lat] : null; if (S.layer !== 'tz' && S.layer !== 'pz') S.layer = 'tz'; if (ui != null) fly(ui); } renderAll(); }));
  }
  function renderAbout() { // what this is, how a judgement is made, what is missing, where it comes from
    const m = D.meta, P = D.project || {}, li = k => `<ul>${t(k).split('|').map(x => `<li>${esc(x)}</li>`).join('')}</ul>`, by = d3.group(D.sources, x => x.used);
    let h = `<div class="about"><p class="uname">${esc(t('title'))}</p><p>${esc(t('subtitle'))}${L() === 0 ? '。' : '.'}</p><p class="note">${esc(t('counts', { u: N, r: D.rules.length, e: D.events.length, c: D.cases.length }))} · v${esc(m.version)} · ${esc(m.built)}</p>`;
    h += fold('a-use', t('a_use'), '', li('a_use_li'), true) + fold('a-how', t('a_how'), '', li('a_how_li') + `<p>${esc(t('a_grades'))}</p><dl>${['A', 'B', 'C', 'D'].map(k => `<dt>${k}</dt><dd>${esc(lab('grade', k))}</dd>`).join('')}</dl>`, true);
    h += fold('a-gap', t('a_gap'), (P.gaps || []).length, `<ul>${(P.gaps || []).map(x => `<li>${esc(L() ? x.en : x.zh)}</li>`).join('')}</ul>`);
    h += fold('a-open', t('src_open'), '', `<p><a href="https://github.com/Digitaste-PTE-LTD/global-ecology-atlas" target="_blank" rel="noopener">global-ecology-atlas</a></p><p>${esc(t('src_open_note'))}</p>`) + '</div>';
    h += `<div class="lead" style="margin-top:20px"><b>${esc(t('tab_src'))}</b>${esc(t('src_hint'))}</div>`;
    let q = 0; for (const [k, ss] of by) { const f = /^(\S+)\s+(.*)$/.exec(k) || [k, k, k]; h += fold('s' + q++, f[L() + 1], ss.length, ss.map(x => `<div class="srcrow">${x.url ? `<a href="${esc(x.url)}" target="_blank" rel="noopener">${esc(x.title)}</a>` : esc(x.title)}<div class="lic">${esc(x.org || '')} · ${esc(x.licence || '')}</div></div>`).join('')); }
    $('#pane-about').innerHTML = h;
  }
  function renderPane() {
    const f = { unit: renderUnit, event: renderEvent, food: renderFood, mic: renderMic, case: renderCase, about: renderAbout, chat: () => window.__chat && window.__chat.render() }[S.tab]; if (!f) return;
    const b = $('#cardbody'), y = b.scrollTop; f(); b.scrollTop = y;
    $('#cardttl').textContent = S.tab === 'unit' || S.tab === 'event' ? YEARS[S.yi] + ' · ' + lab('season', SEAS[S.si]) : t('b_' + S.tab); $('#cardmore').textContent = t('more_detail');
  }
  function applyLang() {
    document.documentElement.lang = S.lang === 'zh' ? 'zh-Hans' : 'en';
    document.querySelectorAll('[data-t]').forEach(el => (el.textContent = t(el.dataset.t)));
    $('#lang-zh').setAttribute('aria-pressed', S.lang === 'zh'); $('#lang-en').setAttribute('aria-pressed', S.lang === 'en');
    document.title = t('title'); $('#q').placeholder = t(MOB.matches ? 'q_short' : 'q_hint'); $('#q').setAttribute('aria-label', t('q_hint'));
  }
  function renderAll() { applyLang(); renderRail(); renderLegend(); renderTime(); renderPane(); redraw(); }
  $('#lang-zh').onclick = () => { S.lang = 'zh'; renderAll(); }; $('#lang-en').onclick = () => { S.lang = 'en'; renderAll(); };
  let rz = 0; new ResizeObserver(() => { clearTimeout(rz); rz = setTimeout(() => { const a = [W, H]; build(); if (Math.abs(a[0] - W) > 40 || Math.abs(a[1] - H) > 120) home(); renderTime(); redraw(); }, 80); }).observe(cv);
  build(); home(); $('#loading').remove(); renderAll();
  window.__eco = { doubtful, monStat, streak, latestQuarter, grpMean, GROUPS, S, D, U, triggers, firedRules, caseVerdict, renderAll, openPane, closePane, pickUnit, impact, uidx, t, lab, pick, esc, norm, IDX, SEAS, YEARS, COM, MOB, sx, z1, z2, z3, anomTxt, dirsRaw, foodsIn, hasState, hasData, lastWith, EV_BY, PL_BY, ensoText, setLayer, sheet, fly };
  window.dispatchEvent(new Event('eco-ready'));
})();
