// Chat with the database. Claude decides what to look up; the lookups run here in the page, on the data the map already holds.
// Two ways to reach Claude: inside claude.ai through the page's own permission, on the website through ask.php, which keeps the key and may use DeepSeek instead.
(function () {
  'use strict';
  const start = async () => {
    const E = window.__eco, { S, D, U, YEARS, SEAS, t, lab, pick, norm, uidx, COM } = E, Y = YEARS.length, $ = s => document.querySelector(s);
    const L = () => (S.lang === 'zh' ? 0 : 1), en = o => (L() ? o.en || o.zh : o.zh || o.en);
    let CFG, call = null, by = 'Claude';
    try { CFG = await fetch('chat.json').then(r => (r.ok ? r.json() : null)); } catch (e) { CFG = null; } if (!CFG) return;

    // ---------- lookups ----------
    const newest = (() => { for (let y = Y - 1; y >= 0; y--) for (let q = 4; q; q--) if (E.hasData('tz', y, q)) return [y, q]; return [Y - 1, 4]; })();
    const yix = y => { if (y == null || y === '') return S.yi; const k = YEARS.indexOf(+y); if (k < 0) throw new Error(`No data for ${y}; years run from ${YEARS[0]} to ${YEARS[Y - 1]}`); return k; };
    const six = s => { const k = SEAS.indexOf(String(s || '').toUpperCase()); return k < 0 ? null : k; };
    const find = (kind, x) => { const q = norm(x); return E.IDX.filter(o => o.k === kind && o.s.includes(q)).sort((a, b) => a.s.length - b.s.length)[0]; };
    const eco = x => { const i = uidx.get(String(x).toUpperCase()); if (i != null) return i; const o = find('unit', x); if (o) return o.id; throw new Error('Unknown ecoregion ' + x + '; use search to get an id'); };
    const food = x => { const c = COM.get(String(x)); if (c) return c; const o = find('food', x); if (o) return COM.get(o.id); throw new Error('Unknown food ' + x + '; use search to get an id'); };
    const lim = (n, d, m) => Math.max(1, Math.min(m, Math.round(+n) || d)), cut = (s, n) => (s && s.length > n ? s.slice(0, n) + '…' : s || undefined);
    const inBox = b => { if (!Array.isArray(b) || b.length !== 4) return () => true; const [w, s, e, n] = b.map(Number); return (x, y) => y >= s && y <= n && (w <= e ? x >= w && x <= e : x >= w || x <= e); };
    const VAR = { temperature: [E.z1, 1, 'tz'], precipitation: [E.z2, 2, 'pz'], microbes: [E.z3, 3, 'micz'] };
    const seen = new Set(), link = u => { if (/^https?:\/\//.test(u || '')) { u = u.trim().replace(/\(/g, '%28').replace(/\)/g, '%29'); seen.add(u); return u; } return undefined; }; // brackets would end the link early
    const who = i => ({ id: U[i].id, name: en(U[i]) });
    const OF = { heat: 1, cold: 1, sst_warm: 1, sst_cold: 1, mhw: 1, wet: 2, drought: 2, mic_high: 3, mic_low: 3, chl_high: 3, chl_low: 3 };
    const trig = (tr, i, y) => Object.keys(tr).map(k => ({ trigger: k, label: lab('trigger', k), deviation: OF[k] && tr[k].s != null ? E.anomTxt(i, y, tr[k].s, OF[k]) : undefined, sigma: OF[k] && tr[k].s != null ? undefined : tr[k].z != null ? +tr[k].z.toFixed(1) : undefined, season: tr[k].s != null ? SEAS[tr[k].s] : undefined, enso_or_iod_phase: tr[k].mode || undefined }));
    const eff = fr => E.dirsRaw(fr).slice(0, 8).map(([k, d]) => `${lab('trait', k)} ${d}`);
    const rule = x => { const r = x.r; return { food: en({ zh: r.c_zh, en: r.c_en }), evidence_for: x.spec === false ? 'same food category, not this food itself' : undefined, trigger: r.tv, condition: cut(r.cond, 200), quality: lab('trait', r.trait), direction: r.dir, effect_size: r.eff || undefined, mechanism: cut(pick(r.mech_zh, r.mech_en), 220), grade: r.grade, region: r.region || undefined, source: cut(r.cite, 90), url: link(r.url) }; };
    const event = e => ({ id: e.id, name: en(e), type: lab('etype', e.type), start: e.start || e.y0, end: e.end || undefined, magnitude: e.mag || undefined, summary: cut(pick(e.sum_zh, e.sum_en), 240), food_effect: L() ? undefined : cut(e.food_zh, 160), ecoregions: (e.units || []).slice(0, 6), url: link(e.url) });
    const season = (i, y, q) => { const land = U[i].t === 'T', o = {}, a = E.anomTxt(i, y, q, 1), b = land ? E.anomTxt(i, y, q, 2) : '', c = E.anomTxt(i, y, q, 3); o[land ? 'temperature' : 'sea_temperature'] = a; if (land) o.precipitation = b; o[land ? 'microbial_activity' : 'chlorophyll'] = c; return o; };
    const words = q => norm(q).split(/[\s,，、。;；]+/).filter(Boolean);
    const hit = (ws, hay) => ws.length ? ws.filter(w => hay.includes(w)).length : 1;

    const FN = {
      search({ query }) {
        const q = norm(String(query || '').trim()); if (!q) throw new Error('Empty query'); const out = {};
        const rank = o => { const p = o.s.split('|'); return p.includes(q) ? 0 : p.some(x => x.startsWith(q)) ? 1 : o.s.includes(q) ? 2 : words(q).length > 1 && words(q).every(w => o.s.includes(w)) ? 3 : 9; };
        for (const [k, n, name] of [['food', 8, 'foods'], ['place', 10, 'growing_places'], ['unit', 8, 'ecoregions']]) {
          const r = E.IDX.filter(o => o.k === k).map(o => [rank(o), o]).filter(x => x[0] < 9).sort((a, b) => a[0] - b[0] || a[1].s.length - b[1].s.length).slice(0, n).map(x => x[1]);
          out[name] = r.map(o => (k === 'food' ? { id: o.id, name: en(o), category: COM.get(o.id).cat, places: D.places.filter(p => p.c === o.id).length } : k === 'place' ? { place: en(o), ecoregion: who(o.id), foods: [...new Set((E.PL_BY.get(o.id) || []).map(j => D.places[j]).filter(p => p.en === o.en).map(p => p.c))] } : { ...who(o.id), realm: U[o.id].t === 'T' ? 'land' : 'sea', foods_registered: new Set((E.PL_BY.get(o.id) || []).map(j => D.places[j].c)).size }));
        } return out;
      },
      get_ecoregion({ id, year }) {
        const i = eco(id), y = yix(year), u = U[i], land = u.t === 'T', b = u.base || {}, fs = E.foodsIn(i, y), tr = E.triggers(i, y, null);
        const ks = land ? ['t_mean_ann', 't_warmest_month', 't_coldest_month', 'p_ann', 'elev_mean', 'koppen_dominant', 'soil_ph', 'soil_soc', 'cropland_share'] : ['sst_mean_ann', 'depth_mean', 'salinity', 'o2_surface', 'nitrate_surface', 'chl_mean'], base = {};
        for (const k of ks) if (b[k] != null) { const d = I18N.base[k]; base[d[L()]] = (d[3] < 0 ? b[k] : +(+b[k]).toFixed(d[3])) + (d[2] ? ' ' + d[2] : ''); }
        const evs = E.EV_BY.get(i + '|' + YEARS[y]) || [], hot = fs.filter(f => f.fr.length);
        return { ...who(i), realm: land ? 'land' : 'sea', biome: land ? en(D.biomes[u.biome] || {}) : en({ zh: u.realm_zh, en: u.realm_en }), centre: [u.lon, u.lat], area_km2: Math.round(u.area) || undefined, normals_1991_2020: base, year: YEARS[y],
          seasons: Object.fromEntries(SEAS.map((q, k) => [q, season(i, y, k)])), triggered: trig(tr, i, y), foods_registered: fs.length,
          foods_affected: hot.slice(0, 14).map((f, k) => ({ id: f.c.id, name: en(f.c), places: f.ps.slice(0, 3).map(en), coupling_to_ecology_0_to_3: f.c.coupling, pushed: eff(f.fr), evidence: k < 6 ? f.fr.slice(0, 2).map(rule) : undefined })), more_affected_foods: hot.length > 14 ? hot.slice(14).map(f => en(f.c)) : undefined, foods_near_normal: fs.filter(f => !f.fr.length).map(f => en(f.c)),
          events: evs.slice(0, 6).map(k => event(D.events[k])), teleconnections: D.tele.filter(x => x.act && x.act[y] && x.bbox && inBox(x.bbox)(u.lon, u.lat)).slice(0, 4).map(x => `${x.index} ${x.season || ''}: ${cut(pick(x.sum_zh, x.sum_en), 140)}`) };
      },
      get_food({ id, year, ecoregion, country }) {
        const c = food(id), y = yix(year), only = ecoregion ? eco(ecoregion) : -1, iso = country ? String(country).toUpperCase() : '';
        const ps = D.places.filter(p => p.c === c.id && (only < 0 || uidx.get(p.unit) === only) && (!iso || p.iso === iso)).map(p => { const ui = uidx.get(p.unit); if (ui == null) return null; const tr = E.triggers(ui, y, p.win); return { p, ui, tr, fr: E.firedRules(c.id, tr) }; }).filter(Boolean);
        const st = x => Math.max(0, ...Object.values(x.tr).map(v => Math.abs(v.z || 0))), aff = ps.filter(x => x.fr.length).sort((a, b) => st(b) - st(a)), fired = new Map(); aff.forEach(x => x.fr.forEach(f => fired.set(f.k, f)));
        const m = D.rmap[c.id] || { s: [], c: [] };
        return { id: c.id, name: en(c), latin: c.latin, category: lab('cat', c.cat), coupling_to_ecology_0_to_3: c.coupling, critical_window: pick(c.win_zh, c.win_en), why_ecology_matters: L() ? undefined : c.why_zh, year: YEARS[y], places_checked: ps.length, places_affected: aff.length, pushed_overall: eff([...fired.values()]),
          most_affected_places: aff.slice(0, 10).map(x => ({ place: en(x.p), country: x.p.iso || undefined, ecoregion: who(x.ui), triggered: trig(x.tr, x.ui, y).filter(v => !v.enso_or_iod_phase).slice(0, 4), pushed: eff(x.fr) })), near_normal_places: ps.filter(x => !x.fr.length).slice(0, 12).map(x => en(x.p)),
          evidence: [...fired.values()].sort((a, b) => b.spec - a.spec).slice(0, 8).map(rule), rules_total: m.s.length + m.c.length, note: ps.length ? undefined : 'No growing place of this food matches the filter' };
      },
      rank_foods({ year, category, country, bbox, trait, direction, limit }) {
        const y = yix(year), iso = country ? String(country).toUpperCase() : '', bx = inBox(bbox), keep = iso || bbox ? p => (!iso || p.iso === iso) && bx(p.lon, p.lat) : null;
        let r = E.impact(y, keep).filter(x => x.n && (!category || x.c.cat === category));
        if (category && !r.length) throw new Error('Unknown or empty category. Keys: ' + [...new Set(D.commodities.map(c => c.cat))].join(', '));
        if (trait || direction) r = r.filter(x => E.dirsRaw(x.fr).some(([k, d]) => (!trait || k === trait) && (!direction || d === direction)));
        return { year: YEARS[y], ranking: 'share of growing places affected times mean deviation; foods with few places rank lower; ENSO and IOD phase alone do not count', foods_in_scope: r.length, foods: r.filter(x => x.a).slice(0, lim(limit, 12, 25)).map(x => ({ id: x.c.id, name: en(x.c), category: x.c.cat, places_affected: `${x.a} of ${x.n}`, mean_deviation_sigma: +x.z.toFixed(1), pushed: eff(x.fr).slice(0, 5) })) };
      },
      rank_ecoregions({ variable, year, season: sn, order, realm, bbox, food: fd, limit }) {
        const v = VAR[variable] || VAR.temperature, y = yix(year); let q = six(sn); if (q == null) { q = year == null || y === S.yi ? S.si : 0; if (!E.hasData(v[2], y, q)) q = [0, 4, 3, 2, 1].find(k => E.hasData(v[2], y, k)) ?? q; }
        const bx = inBox(bbox), c = fd ? food(fd) : null, grow = c && new Set(D.places.filter(p => p.c === c.id).map(p => uidx.get(p.unit))), land = realm ? realm === 'land' : variable === 'precipitation' ? true : null, out = [];
        for (let i = 0; i < U.length; i++) { const z = v[0][E.sx(i, y, q)]; if (z === -128 || (land != null && (U[i].t === 'T') !== land) || (grow && !grow.has(i)) || !bx(U[i].lon, U[i].lat)) continue; out.push([i, z]); }
        const n = out.length, sg = order === 'lowest' ? 1 : -1; out.sort((a, b) => sg * (a[1] - b[1]));
        return { variable, year: YEARS[y], season: SEAS[q], ecoregions_compared: n, beyond_1_sigma: { above: out.filter(x => x[1] >= 10).length, below: out.filter(x => x[1] <= -10).length }, ranked: out.slice(0, lim(limit, 10, 25)).map(([i]) => ({ ...who(i), realm: U[i].t === 'T' ? 'land' : 'sea', deviation: E.anomTxt(i, y, q, v[1]), foods: [...new Set((E.PL_BY.get(i) || []).map(j => en(COM.get(D.places[j].c) || {})))].slice(0, 6) })) };
      },
      time_series({ id, variable, season: sn }) {
        const i = eco(id), v = VAR[variable] || VAR.temperature, q = six(sn) ?? 0;
        return { ...who(i), variable, season: SEAS[q], unit: 'deviation from the 1991 to 2020 normal, sigma in brackets', values: Object.fromEntries(YEARS.map((yy, k) => [yy, E.anomTxt(i, k, q, v[1])]).filter(x => x[1] && x[1] !== t('no_data'))) };
      },
      show_on_map(a) {
        const go = { yi: a.year != null ? yix(a.year) : S.yi, si: six(a.season) ?? S.si, layer: { temperature: 'tz', precipitation: 'pz', microbes: 'micz', fire: 'fire', biome: 'biome' }[a.layer] || S.layer, ui: a.ecoregion ? eco(a.ecoregion) : -1, com: a.food ? food(a.food).id : '' };
        cur.map = go; if (!E.MOB.matches) move(go); return { shown: true, year: YEARS[go.yi], season: SEAS[go.si] };
      },
      search_rules({ query, category, trait, trigger, limit }) {
        const ws = words(query || ''), r = D.rules.filter(x => (!category || x.cat === category) && (!trait || x.trait === trait) && (!trigger || x.tv === trigger)).map(x => [hit(ws, norm([x.c_zh, x.c_en, x.latin, x.cat, lab('cat', x.cat), x.trait, I18N.trait[x.trait], x.tv, I18N.trigger[x.tv], x.driver, x.cond, x.detail, x.mech_zh, x.mech_en, x.region].join(' '))), x]).filter(x => x[0]).sort((a, b) => b[0] - a[0] || (a[1].tv === 'none') - (b[1].tv === 'none') || String(a[1].grade).localeCompare(b[1].grade));
        const best = r.filter(x => x[0] === (r[0] || [0])[0]); return { matching: best.length, rules: best.slice(0, lim(limit, 10, 18)).map(x => rule({ r: x[1] })) };
      },
      search_events({ query, type, year_from, year_to, ecoregion, limit }) {
        const ws = words(query || ''), a = +year_from || YEARS[0], b = +year_to || YEARS[Y - 1], uid = ecoregion ? U[eco(ecoregion)].id : '';
        const r = D.events.filter(e => (!type || e.type === type) && e.y1 >= a && e.y0 <= b && (!uid || (e.units || []).includes(uid))).map(e => [hit(ws, norm([e.zh, e.en, e.type, I18N.etype[e.type], e.sum_zh, e.sum_en, e.organism].join(' '))), e]).filter(x => x[0]).sort((p, q) => q[0] - p[0] || q[1].y0 - p[1].y0);
        const best = r.filter(x => x[0] === (r[0] || [0])[0]); return { matching: best.length, events: best.slice(0, lim(limit, 8, 15)).map(x => event(x[1])), types: type && !best.length ? Object.keys(I18N.etype) : undefined };
      },
      search_cases({ query, category, year, limit }) {
        const ws = words(query || ''), r = D.cases.filter(c => (!category || c.cat === category) && (!year || c.year === +year)).map(c => [hit(ws, norm([c.c_zh, c.c_en, c.zh, c.en, c.cat, lab('cat', c.cat), c.event, c.sum_zh, c.sum_en, c.year].join(' '))), c]).filter(x => x[0]).sort((a, b) => b[0] - a[0] || b[1].year - a[1].year), best = r.filter(x => x[0] === (r[0] || [0])[0]);
        return { matching: best.length, cases: best.slice(0, lim(limit, 8, 15)).map(([, c]) => ({ year: c.year, season: c.season, place: en(c), food: en({ zh: c.c_zh, en: c.c_en }), quality: lab('trait', c.trait), recorded: c.dir, measure: c.value ? `${c.metric}: ${c.value} ${c.unitv || ''}${c.ref ? ' against ' + c.ref : ''}` : undefined, summary: cut(pick(c.sum_zh, c.sum_en), 220), rules_say: t(E.caseVerdict(c).v), ecoregion: uidx.has(c.unit) ? who(uidx.get(c.unit)) : undefined, url: link(c.url) })) };
      },
      climate_year({ year }) {
        const y = yix(year), yr = YEARS[y], d = document.createElement('div'); d.innerHTML = E.ensoText(yr); const at = D.atmo || {}, cnt = {}; D.events.forEach(e => { if (e.y0 <= yr && yr <= e.y1) cnt[lab('etype', e.type)] = (cnt[lab('etype', e.type)] || 0) + 1; });
        return { year: yr, enso: d.textContent, newest_quarter_in_database: YEARS[newest[0]] + ' ' + SEAS[newest[1]], co2_ppm: (at.co2_ppm || {})[yr], global_temperature_anomaly_c: (at.gmst_anom_c || {})[yr], indices: D.modes.meta.slice(0, 16).map(m => { const v = D.modes.year[m.id] || {}; return { index: m.label || m.id, name: en(m), by_season: Object.fromEntries(SEAS.map(q => [q, (v[q] || [])[y]]).filter(x => x[1] != null).map(x => [x[0], +x[1].toFixed(2)])) }; }).filter(m => Object.keys(m.by_season).length),
          typical_teleconnections: D.tele.filter(x => x.act && x.act[y]).slice(0, 14).map(x => `${x.index} ${x.season || ''}, ${en(x)}: ${lab('effect', x.effect)}`), events_by_type: cnt };
      }
    };
    const said = (n, a) => { try { const nm = a.ecoregion || (/ecoregion|series/.test(n) && a.id) ? en(U[eco(a.ecoregion || a.id)]) : a.food || (n === 'get_food' && a.id) ? en(food(a.food || a.id)) : a.query || ''; return [nm, t('ct_' + n), a.year || ''].filter(Boolean).join(' · '); } catch (e) { return t('ct_' + n); } };
    const run = async (n, a) => { if (!FN[n]) throw new Error('No such tool'); return JSON.stringify(FN[n](a || {})).slice(0, 30000); };

    // ---------- reaching Claude ----------
    const sample = window.claude && window.claude.use ? await window.claude.use('sample').catch(() => null) : null;
    if (sample) call = async (turns, { onText, signal, onTool }) => {
      const L0 = await sample.limits().catch(() => null), max = L0 && L0.tools ? L0.tools.maxCount || 11 : 11;
      return sample([{ role: 'user', content: CFG.rules }, ...turns], { cache: false, signal, onText: ({ text }) => onText(text), tools: CFG.tools.slice(0, max).map(x => ({ name: x.name, description: x.description, inputSchema: x.input_schema, execute: a => { onTool(x.name, a); return run(x.name, a); } })) });
    };
    else { let ok = false, st = {}; try { const r = await fetch('ask.php', { headers: { Accept: 'application/json' } }); ok = r.ok && /json/.test(r.headers.get('content-type') || '') && (st = await r.json()).ready === true; } catch (e) { ok = false; }
      if (ok) { call = web; by = st.by || by; } }
    async function web(turns, { onText, signal, onTool }) { // the tool loop for the website: ask.php only passes one round through
      const msgs = turns.map(m => ({ role: m.role, content: m.content })); let all = '';
      for (let round = 0; round < 8; round++) {
        const r = await fetch('ask.php', { method: 'POST', signal, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ messages: msgs, final: round === 7 }) });
        if (!r.ok || !r.body) { const e = await r.json().catch(() => ({})); throw { code: e.error || 'upstream_error', text: all }; }
        const blocks = []; let stop = '', buf = '', done = false; const rd = r.body.getReader(), dec = new TextDecoder(), prev = all, base = all ? all + '\n\n' : '';
        const eat = line => {
          if (!line.startsWith('data:')) return; let d; try { d = JSON.parse(line.slice(5)); } catch (e) { return; }
          if (d.type === 'content_block_start') { blocks[d.index] = { ...d.content_block }; if (d.content_block.type === 'tool_use') blocks[d.index].json = ''; }
          else if (d.type === 'content_block_delta') { const b = blocks[d.index], x = d.delta; if (!b) return; if (x.type === 'text_delta') { b.text += x.text; all = base + blocks.filter(q => q && q.type === 'text').map(q => q.text).join(''); onText(all); } else if (x.type === 'input_json_delta') b.json += x.partial_json; else if (x.type === 'thinking_delta') b.thinking += x.thinking; else if (x.type === 'signature_delta') b.signature = (b.signature || '') + x.signature; }
          else if (d.type === 'message_delta') stop = d.delta.stop_reason || stop; else if (d.type === 'message_stop') done = true; else if (d.type === 'error') throw { code: 'upstream_error', text: all };
        };
        for (;;) { const { value, done: end } = await rd.read(); if (end) break; buf += dec.decode(value, { stream: true }); let k; while ((k = buf.indexOf('\n')) >= 0) { eat(buf.slice(0, k).trim()); buf = buf.slice(k + 1); } }
        if (!done) throw { code: 'upstream_error', text: all };
        if (stop === 'refusal') throw { code: 'refused' };
        const content = blocks.filter(Boolean).map(({ json, ...b }) => { if (b.type !== 'tool_use') return b; let a = {}; try { a = json ? JSON.parse(json) : {}; } catch (e) { a = {}; } return { type: 'tool_use', id: b.id, name: b.name, input: a }; }).filter(b => b.type !== 'text' || b.text);
        const use = content.filter(b => b.type === 'tool_use'); if (stop !== 'tool_use' || !use.length) { if (!all.trim()) throw { code: 'empty_completion' }; return { text: all, truncated: stop === 'max_tokens' }; }
        if (all !== prev && all.length - base.length < 160) { all = prev; onText(all); } // a passing "let me look that up" is not part of the answer
        msgs.push({ role: 'assistant', content });
        msgs.push({ role: 'user', content: await Promise.all(use.map(async b => { onTool(b.name, b.input); try { return { type: 'tool_result', tool_use_id: b.id, content: await run(b.name, b.input) }; } catch (e) { return { type: 'tool_result', tool_use_id: b.id, is_error: true, content: 'Error: ' + String(e.message || e).slice(0, 600) }; } })) });
      }
      throw { code: 'upstream_error', text: all };
    }
    if (!call) return;

    // ---------- answers as safe text: a few marks, links only to places in the database or to sources a lookup returned ----------
    function inline(el, s) {
      const re = /\*\*(.+?)\*\*|\[([^\]\n]+)\]\(([^)\s]+)\)/g; let p = 0, m;
      while ((m = re.exec(s))) { if (m.index > p) el.append(s.slice(p, m.index)); p = re.lastIndex;
        if (m[1] != null) { const b = document.createElement('b'); inline(b, m[1]); el.append(b); continue; }
        const [, k, id] = /^(eco|food|event):(.+)$/.exec(m[3]) || [];
        const good = k === 'eco' ? uidx.has(id) : k === 'food' ? COM.has(id) : k === 'event' ? D.events.some(e => e.id === id) : false;
        if (good) { const a = document.createElement('button'); a.type = 'button'; a.className = 'ref'; a.textContent = m[2]; a.dataset.k = k; a.dataset.id = id; el.append(a); }
        else if (seen.has(m[3])) { const a = document.createElement('a'); a.href = m[3]; a.target = '_blank'; a.rel = 'noopener'; a.textContent = m[2]; el.append(a); }
        else el.append(m[2]); }
      if (p < s.length) el.append(s.slice(p));
    }
    function md(text, live) {
      const box = document.createElement('div'); if (live) text = text.replace(/\[[^\]\n]*$|\[([^\]\n]+)\](\([^)\n]*)?$/, '$1').replace(/\*\*([^*\n]*)$/, '$1'); let list = null, para = null;
      for (const raw of text.replace(/——/g, '，').split('\n')) { const l = raw.trim(), li = /^(?:[-*•]|\d+[.)、])\s+(.*)$/.exec(l);
        if (!l) { para = null; if (list) list.gap = true; continue; }
        if (li) { const ord = /^\d/.test(l), tag = ord ? 'OL' : 'UL'; if (!list || list.el.tagName !== tag) { list = { el: document.createElement(tag) }; box.append(list.el); } const x = document.createElement('li'); inline(x, li[1]); list.el.append(x); para = null; continue; }
        list = null; if (para) { para.append(document.createElement('br')); inline(para, l); } else { para = document.createElement('p'); inline(para, l.replace(/^#+\s*/, '')); box.append(para); } }
      return box;
    }

    // ---------- the panel ----------
    let log = [], cur = null, ctl = null; const pane = $('#pane-chat'), body = $('#cardbody'), q = $('#chatq'), go = $('#chatgo');
    const move = g => { S.yi = g.yi; S.si = g.si; S.layer = g.layer; if (g.com) { S.com = g.com; S.ui = -1; } if (g.ui >= 0) { S.ui = g.ui; S.com = g.com; S.pt = null; } E.renderAll(); if (g.ui >= 0) E.fly(g.ui); };
    const near = () => body.scrollHeight - body.scrollTop - body.clientHeight < 80, down = () => { body.scrollTop = body.scrollHeight; };
    const copy = c => t({ rate_limited: 'ce_limit', budget: 'ce_budget', not_granted: 'ce_no', sampling_disabled: 'ce_no', not_declared: 'ce_no', refused: 'ce_ref', prompt_too_large: 'ce_long', too_large: 'ce_long' }[c] || 'ce_up');
    function paint(m) { // one answer
      const el = m.el; el.textContent = ''; if (m.busy && !m.text) { const d = document.createElement('div'); d.className = 'wait'; d.textContent = m.step ? t('c_look') + '：' + m.step : t('c_think'); if (L()) d.textContent = m.step ? t('c_look') + ': ' + m.step : t('c_think'); el.append(d); return; }
      el.append(md(m.text, m.busy)); if (m.busy && m.step) { const d = document.createElement('div'); d.className = 'wait'; d.textContent = t('c_look') + ' · ' + m.step; el.append(d); }
      if (m.map && !m.busy) { const b = document.createElement('button'); b.type = 'button'; b.className = 'askbtn'; b.textContent = t('c_map'); b.onclick = () => { move(m.map); if (E.MOB.matches) { if (m.map.ui >= 0) E.openPane('unit'); else if (m.map.com) E.openPane('food'); else E.openPane(''); if (m.map.ui >= 0) E.fly(m.map.ui); } }; el.append(b); }
      if (m.note) { const d = document.createElement('div'); d.className = 'note'; d.textContent = m.note; el.append(d); }
    }
    function render() {
      q.placeholder = t('c_hint'); q.setAttribute('aria-label', t('c_hint')); go.textContent = ctl ? t('c_stop') : t('c_send'); if (pane.childElementCount && pane.dataset.l === S.lang && pane.dataset.n === String(log.length)) return;
      const keep = body.scrollTop; pane.dataset.l = S.lang; pane.dataset.n = log.length; pane.textContent = '';
      if (!log.length) { const h = document.createElement('p'); h.className = 'uname'; h.textContent = t('c_hello'); const s = document.createElement('p'); s.className = 'uname2'; s.textContent = t('c_sub'); pane.append(h, s); for (const x of t('c_ex').split('|')) { const b = document.createElement('button'); b.type = 'button'; b.className = 'frow'; b.textContent = x; b.onclick = () => ask(x); pane.append(b); } }
      else { const n = document.createElement('button'); n.type = 'button'; n.className = 'more'; n.textContent = t('c_new'); n.onclick = () => { if (ctl) ctl.abort(); log = []; delete pane.dataset.n; render(); body.scrollTop = 0; }; pane.append(n); }
      for (const m of log) { const d = document.createElement('div'); d.className = m.role === 'user' ? 'me' : 'ai'; if (m.role === 'user') d.textContent = m.text; else { m.el = d; paint(m); } pane.append(d); }
      const f = document.createElement('div'); f.className = 'note foot'; f.textContent = t('c_note', { m: by }) + (sample ? '' : ' ' + t('c_sent', { m: by })); pane.append(f); body.scrollTop = keep;
    }
    const screen = () => { const c = COM.get(S.com), bits = [`year ${YEARS[S.yi]}`, `season ${SEAS[S.si]}`]; if (S.ui >= 0) bits.push(`ecoregion ${en(U[S.ui])} (${U[S.ui].id})`); if (c) bits.push(`food ${en(c)} (${c.id})`); return `[On the screen: ${bits.join(', ')}. Newest quarter with data: ${YEARS[newest[0]]} ${SEAS[newest[1]]}.]`; };
    async function ask(text) {
      text = String(text || '').trim().slice(0, 1500); if (!text) return; if (ctl) ctl.abort(); const ctx = screen(); if (S.tab !== 'chat') E.openPane('chat');
      const m = cur = { role: 'assistant', text: '', busy: true }, mine = ctl = new AbortController(); log.push({ role: 'user', text, sent: ctx + '\n' + text }, m); render(); down();
      const turns = []; for (const x of log.slice(0, -1).slice(-13)) { if (x.role === 'user') turns.push({ role: 'user', content: x.sent }); else if (x.text) turns.push({ role: 'assistant', content: x.text }); } while (turns.length && turns[0].role !== 'user') turns.shift();
      const show = () => { const st = near(); if (m.el && m.el.isConnected) paint(m); if (st) down(); };
      try { const r = await call(turns, { signal: mine.signal, onText: x => { m.text = x; m.step = ''; show(); }, onTool: (n, a) => { m.step = said(n, a || {}); show(); } }); m.text = r.text; if (r.truncated) m.note = t('c_cut'); }
      catch (e) { if (e && (e.code === 'cancelled' || e.name === 'AbortError')) m.note = t('c_stopped'); else { m.note = copy(e && e.code); if (e && e.code === 'refused') m.text = ''; else if (e && e.text) m.text = e.text; if (!e || !e.code) console.error(e); } }
      m.busy = false; m.step = ''; if (ctl === mine) ctl = null; const st = near(); if (m.el && m.el.isConnected) paint(m); render(); if (st) down();
    }
    $('#chatbar').onsubmit = e => { e.preventDefault(); if (ctl) { ctl.abort(); return; } const v = q.value; q.value = ''; fit(); ask(v); };
    const fit = () => { q.style.height = 'auto'; q.style.height = Math.min(120, q.scrollHeight) + 'px'; }; q.oninput = fit;
    q.onkeydown = e => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing && !E.MOB.matches) { e.preventDefault(); $('#chatbar').requestSubmit(); } if (e.key === 'Escape') q.blur(); };
    pane.addEventListener('click', e => { const b = e.target.closest('.ref'); if (!b) return; const { k, id } = b.dataset; if (k === 'eco') E.pickUnit(uidx.get(id), null, true); else if (k === 'food') { S.com = id; S.ui = -1; E.openPane('food'); } else { S.ev = D.events.findIndex(x => x.id === id); S.ui = -1; E.openPane('event'); } });
    if (window.visualViewport) { const vv = () => { document.documentElement.style.setProperty('--vvh', visualViewport.height + 'px'); document.documentElement.style.setProperty('--vvt', visualViewport.offsetTop + 'px'); }; visualViewport.addEventListener('resize', vv); visualViewport.addEventListener('scroll', vv); vv(); }
    window.__chat = { render, ask, FN, run, md, seen }; S.ai = true; E.renderAll();
  };
  if (window.__eco) start(); else window.addEventListener('eco-ready', start, { once: true });
})();
