'use strict';
/* Saakshi browser client. Vanilla JS, no build step. Every piece of text from the server or the model is inserted with
   textContent, never as HTML: seller names and agent speech are untrusted input.
   Audio capture and playback follow the structure of Google's Apache-2.0 plain-js-python-sdk-demo-app (see NOTICE). */

const $ = (id) => document.getElementById(id);
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
const S = { demoRunning: false, config: null, sales: new Map(), order: [], summary: null, session: null, scale: null, trace: [], auditOn: false, audit: { entries: 0, chain_ok: true } };
const STATE_UI = {
  draft: ['Needs a value re-checked', 'warn'], awaiting_confirmation: ['Awaiting confirmation', ''], pending_approval: ['Waiting for supervisor', 'pur'],
  committed: ['Committed', 'ok'], denied: ['Denied by supervisor', 'bad'], cancelled: ['Cancelled', 'muted'], undone: ['Undone', 'muted'],
};
const ROLE_LABEL = { operator: 'Operator', seller: 'Seller', agent: 'Saakshi', heard: 'Heard by mic', system: '' };

const fmtT = (ts) => new Date(ts * 1000).toLocaleTimeString([], { hour12: false });
const sec = (x) => (x == null ? 'n/a' : `${Number(x).toFixed(1)} s`);
const store = { get: () => { try { return sessionStorage.getItem('saakshi_code') || ''; } catch (_) { return ''; } },
  set: (v) => { try { sessionStorage.setItem('saakshi_code', v); } catch (_) { /* private mode: the code lasts until reload */ } } };
const needsCode = () => !!(S.config && S.config.access_code_required);
const authMessage = () => JSON.stringify({ type: 'auth', code: store.get() });  // sent as the FIRST websocket message, never in the URL
const api = async (path, opts = {}) => {
  const code = store.get();
  const res = await fetch(path, { ...opts, headers: { 'Content-Type': 'application/json', ...(code ? { 'X-Saakshi-Code': code } : {}), ...(opts.headers || {}) } });  // headers LAST: spreading opts after it would drop Content-Type
  if (res.status === 401 && S.config && S.config.access_code_required && !(opts.headers && opts.headers['X-Saakshi-Key'])) showAccess('That access code was not accepted.');
  let body = null; try { body = await res.json(); } catch (_) { /* not json */ }
  return { ok: res.ok, status: res.status, body };
};

/* ------------------------------------------------------------------ transcript */
function bubble(role, text, extra) {
  const box = $('transcript');
  const stick = box.scrollTop + box.clientHeight >= box.scrollHeight - 30;
  const m = el('div', `msg ${role}`);
  if (ROLE_LABEL[role]) m.appendChild(el('span', 'who', ROLE_LABEL[role] + (extra && extra.source === 'script' ? ' (scripted)' : '')));
  const body = el('span', 'body', text);
  m.appendChild(body);
  box.appendChild(m);
  if (stick) box.scrollTop = box.scrollHeight;
  setCaption(role, text, extra);
  return m;
}
let streaming = { heard: null, agent: null };
function stream(role, text) {
  if (!streaming[role]) streaming[role] = bubble(role, '');
  const b = streaming[role].querySelector('.body');
  b.textContent += text;
  setCaption(role, b.textContent);
  const box = $('transcript'); box.scrollTop = box.scrollHeight;
}
function endStreams() { streaming = { heard: null, agent: null }; }

/* ------------------------------------------------------------------ trace */
function trace(kind, icon, text, ts, cls) {
  const ol = $('trace');
  const stick = ol.scrollTop + ol.clientHeight >= ol.scrollHeight - 30;
  const li = el('li', `${kind} ${cls || ''}`);
  li.appendChild(el('time', null, fmtT(ts || Date.now() / 1000)));
  li.appendChild(el('span', 'ic', icon));
  li.appendChild(el('span', 'txt', text));
  ol.appendChild(li);
  while (ol.children.length > 400) ol.removeChild(ol.firstChild);
  if (stick) ol.scrollTop = ol.scrollHeight;
}
const short = (o) => { const s = Object.entries(o || {}).map(([k, v]) => `${k}=${typeof v === 'object' ? JSON.stringify(v) : v}`).join(', '); return s.length > 90 ? s.slice(0, 87) + '…' : s; };

/* ------------------------------------------------------------------ state from the server */
function currentSale() { return S.order.length ? S.sales.get(S.order[S.order.length - 1]) : null; }
function upsert(sale) {
  const prev = S.sales.get(sale.sale_id);
  sale._at = performance.now();
  S.sales.set(sale.sale_id, sale);
  if (!S.order.includes(sale.sale_id)) S.order.push(sale.sale_id);
  if (!prev || prev.state !== sale.state || prev.version !== sale.version) {
    trace('state', '●', `${sale.sale_id} v${sale.version}: ${STATE_UI[sale.state] ? STATE_UI[sale.state][0] : sale.state}`, Date.now() / 1000);
  }
  schedule();
}
function loadSnapshot(s) {
  S.sales.clear(); S.order = [];
  (s.sales || []).forEach(upsert);
  S.demoRunning = !!s.demo_running;
  S.summary = s.summary; S.config = s.config || S.config; S.scale = s.scale_kg; S.audit = s.audit || S.audit;
  if (S.scale != null) $('scale-kg').value = S.scale;
  if (s.replaced) showReplaced(REPLACED_TEXT);
  schedule();
}
const REPLACED_TEXT = 'This server instance was replaced by a newer one and no longer records anything. Reload the page.';
function showReplaced(text) { setBadge('badge-conn', 'replaced: reload', 'bad'); if (!S.replacedShown) { S.replacedShown = true; bubble('system', text || REPLACED_TEXT); } }
function handleHub(m) {
  switch (m.type) {
    case 'snapshot': loadSnapshot(m); break;
    case 'sale_updated': upsert(m.sale); refreshSummary(); break;
    case 'trace': trace('tool', '⚙', `${m.name}(${short(m.args)}) → ${m.status}${m.state ? ' · ' + m.state : ''} · ${m.ms} ms`, m.ts, m.status === 'ok' || m.status === 'unchanged' ? '' : 'warn'); break;
    case 'audit': S.audit.entries = m.entry.seq; if (S.auditOn) trace('audit', '#', `${m.entry.event}${m.entry.sale_id ? ' ' + m.entry.sale_id : ''} by ${m.entry.actor} · ${m.entry.hash.slice(0, 8)}`, m.entry.ts); break;
    case 'narration': bubble(m.role, m.text, m); break;
    case 'session': S.session = m.summary; schedule(); break;
    case 'demo': S.demoRunning = m.running; schedule(); break;
    case 'replaced': showReplaced(m.message); break;
    default: break;
  }
}
async function refreshSummary() { const r = await api('/api/state'); if (r.ok) { S.summary = r.body.summary; S.audit = r.body.audit; schedule(); } }

/* Cloud Run bills an instance with ANY open WebSocket as always-on (docs: "Billing incurred when using WebSockets"), so a forgotten tab
   would cost money all night. A tab hidden for IDLE_MS lets go of its connection and reconnects when it is looked at again. */
const IDLE_MS = window.SAAKSHI_IDLE_MS || 5 * 60 * 1000;
let idleTimer = null, pausedForIdle = false;
function pauseEvents() {
  if (voice.ws) return;  // never in the middle of a voice session
  pausedForIdle = true; if (events) events.close(); setBadge('badge-conn', 'paused (tab idle)', 'warn');
}
function resumeEvents() { pausedForIdle = false; evDelay = 800; connectEvents(); }
document.addEventListener('visibilitychange', () => {
  clearTimeout(idleTimer);
  if (document.hidden) idleTimer = setTimeout(pauseEvents, IDLE_MS); else if (pausedForIdle) resumeEvents();
});

let events, evDelay = 800;
function connectEvents() {
  if (needsCode() && !store.get()) { setBadge('badge-conn', 'locked', 'bad'); return; }  // nothing to try yet: the banner asks for the code
  let denied = false;
  events = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws/events`);
  events.onopen = () => {
    if (needsCode()) events.send(authMessage()); else { evDelay = 800; setBadge('badge-conn', 'live', 'ok'); }
  };
  events.onmessage = (e) => {
    let m; try { m = JSON.parse(e.data); } catch (err) { console.error('bad event', err); return; }
    if (m.type === 'error' && m.code === 'access_denied') {  // a wrong code: retrying cannot help
      denied = true; setBadge('badge-conn', 'locked', 'bad'); store.set(''); showAccess('That access code was not accepted. Check it and try again.'); return;
    }
    if (m.type === 'auth' && m.ok) { evDelay = 800; setBadge('badge-conn', 'live', 'ok'); return; }
    handleHub(m);
  };
  events.onclose = () => {
    if (denied || pausedForIdle) return;
    setBadge('badge-conn', 'reconnecting', 'warn'); setTimeout(connectEvents, evDelay); evDelay = Math.min(evDelay * 1.6, 10000);
  };
}
function setBadge(id, text, cls) { const b = $(id); b.textContent = text; b.className = 'badge' + (cls ? ' ' + cls : ''); }

/* ------------------------------------------------------------------ rendering */
let pending = false;
function schedule() { if (!pending) { pending = true; requestAnimationFrame(() => { pending = false; render(); }); } }
function render() {
  renderReceipt(); renderPending(); renderMetrics(); renderBadges(); renderStepper(); renderFront();
  document.querySelectorAll('[data-demo]').forEach((b) => { b.disabled = S.demoRunning; });
  $('btn-reset').disabled = S.demoRunning || !!voice.ws;  // the server refuses a reset while a demo or voice session is active
}

function renderBadges() {
  const c = S.config; if (!c) return;
  const mode = c.fake_live ? 'stand-in model (no API key)' : (c.has_api_key ? `live · ${c.model}` : 'no API key · scripted demos only');
  setBadge('badge-mode', mode, c.fake_live ? 'warn' : (c.has_api_key ? 'ok' : 'warn'));
  const proto = c.protocol === 'closed_loop' ? 'closed loop: read-back + two-party confirmation' : `${c.protocol.replace(/_/g, ' ')} (baseline)`;
  $('badge-proto').textContent = proto;
  $('notice').textContent = c.note;
}

/* The step tracker above the panels only restates the sale on screen (no new state, no new behaviour). */
function stepStatus(sale) {
  const s = { spoken: 'todo', readback: 'todo', seller: 'todo', operator: 'todo', recorded: 'todo' };
  let last = 'Recorded';
  if (!sale) { s.spoken = 'active'; return { s, last }; }
  const st = sale.state, conf = (p) => !!(sale.confirmations && sale.confirmations[p]);
  s.spoken = 'done';
  s.readback = st === 'draft' ? 'active' : 'done';  // a draft is still waiting for a value to be re-checked
  ['seller', 'operator'].forEach((p) => { s[p] = conf(p) ? 'done' : (st === 'awaiting_confirmation' ? 'active' : 'todo'); });
  if (st === 'committed') s.recorded = 'done';
  else if (st === 'pending_approval') { s.recorded = 'wait'; last = 'Supervisor decides'; }
  else if (st === 'denied') { s.recorded = 'bad'; last = 'Denied'; }
  else if (st === 'cancelled' || st === 'undone') { s.recorded = 'muted'; last = st === 'undone' ? 'Undone' : 'Cancelled'; }
  return { s, last };
}
function renderStepper() {
  const nav = document.querySelector('.flow'); if (!nav) return;
  nav.hidden = !!(S.config && S.config.protocol && S.config.protocol !== 'closed_loop');  // the baseline protocols have no read-back or two-party step
  const { s, last } = stepStatus(currentSale());
  const GLYPH = { done: '\u2713', bad: '\u2715', muted: '\u2013' };
  const WORD = { done: 'done', active: 'now', wait: 'waiting', bad: 'stopped', muted: 'closed', todo: 'later' };
  let marked = false;
  document.querySelectorAll('#stepper .step').forEach((li, i) => {
    const key = li.dataset.step, status = s[key], lbl = li.querySelector('.lbl');
    li.className = 'step ' + status;
    li.querySelector('.dot').textContent = GLYPH[status] || String(i + 1);
    if (key === 'recorded') lbl.textContent = last;
    li.setAttribute('aria-label', `${lbl.textContent}: ${WORD[status]}`);
    if (status === 'active' && !marked) { li.setAttribute('aria-current', 'step'); marked = true; } else li.removeAttribute('aria-current');
  });
}

function renderReceipt() {
  const sale = currentSale();
  $('receipt-empty').hidden = !!sale; $('receipt').hidden = !sale;
  if (!sale) return;
  $('receipt').dataset.state = sale.state;  // the stylesheet colours the top edge by state
  const v = sale.values, d = sale.display;
  $('r-id').textContent = sale.sale_id;
  $('r-ver').textContent = `version ${sale.version}`;
  const [label, cls] = STATE_UI[sale.state] || [sale.state, ''];
  const st = $('r-state'); st.textContent = label; st.className = 'chip state ' + cls;
  $('r-seller').textContent = v.seller_name; $('r-crop').textContent = v.crop; $('r-weight').textContent = d.weight;
  $('r-moisture').textContent = d.moisture; $('r-rate').textContent = d.rate; $('r-amount').textContent = d.amount;
  const sc = $('r-scale');
  if (sale.scale_display) {
    const mism = sale.flags.some((f) => f.code === 'SCALE_MISMATCH');
    sc.textContent = `Scale reading: ${sale.scale_display} · ${mism ? 'DOES NOT MATCH the weight said' : 'matches the weight said'}`;
  } else sc.textContent = 'Scale: not connected (no cross-check)';
  const ref = sale.reference, refEl = $('r-ref');
  if (ref) {
    const rule = ref.moisture_reject ? `moisture limit ${ref.moisture_limit}% (taken with a cut up to ${ref.moisture_reject}%, rejected above)` : `moisture limit ${ref.moisture_limit}%`;
    const cut = ref.moisture_cut_on_sale_display ? ` · usual moisture cut ${ref.moisture_cut_per_quintal_display} per quintal (${ref.moisture_cut_on_sale_display} on this sale)` : '';
    refEl.textContent = `Reference: ${ref.rate_display} (${v.crop}, ${ref.season}${ref.verified ? '' : ', illustrative, unverified'}${ref.notified_on ? ', decided ' + ref.notified_on : ''}) · amount at reference ${ref.amount_at_reference_display}`
      + (ref.gap_display ? ` · this sale is ${ref.gap_display} below it` : '') + ` · ${rule}${cut}`;
    refEl.title = [ref.source, ref.moisture_source].filter(Boolean).join('\n\n');  // hover: where the rate and the moisture rule came from
  } else { refEl.textContent = ''; refEl.title = ''; }
  const fl = $('r-flags'); fl.replaceChildren();
  sale.flags.forEach((f) => fl.appendChild(el('li', f.severity, `${f.severity === 'approval' ? 'Needs supervisor: ' : 'Re-check: '}${f.message}`)));
  const rb = $('r-readback');
  if (sale.readback && sale.state === 'awaiting_confirmation') {
    rb.hidden = false; rb.replaceChildren(el('b', null, 'The agent reads this back the way people say numbers (digit by digit if asked)'), document.createTextNode(sale.readback.lines.join(' · ')));
    if (sale.readback.say) ['hindi', 'punjabi'].forEach((k) => rb.appendChild(el('div', 'say', `${k[0].toUpperCase() + k.slice(1)}: ${sale.readback.say[k]}`)));
  } else rb.hidden = true;
  const cf = $('r-confirms'); cf.replaceChildren();
  if (['awaiting_confirmation', 'pending_approval', 'committed', 'undone'].includes(sale.state) && sale.protocol === 'closed_loop') {
    ['seller', 'operator'].forEach((p) => {
      const c = sale.confirmations[p];
      cf.appendChild(c ? el('span', 'chip ok', `${p} ✓ ${c.method} ${fmtT(c.at)}`) : el('span', 'chip muted', `${p}: waiting`));
    });
  }
  const m = sale.metrics, tl = [];
  if (m.confirmation_time_s != null) tl.push(`Two-party confirmation time: ${sec(m.confirmation_time_s)} (read-back to second confirmation)`);
  if (m.total_confirmation_time_s != null && m.corrections) tl.push(`including ${m.corrections} correction(s): ${sec(m.total_confirmation_time_s)} in total`);
  if (m.approval_wait_s != null) tl.push(`Supervisor decided after ${sec(m.approval_wait_s)}`);
  $('r-time').textContent = tl.join(' · ');
  const open = ['awaiting_confirmation'].includes(sale.state);
  $('btn-tap-seller').disabled = !(open && sale.waiting_for.includes('seller'));
  $('btn-tap-operator').disabled = !(open && sale.waiting_for.includes('operator'));
  $('btn-cancel').disabled = !['draft', 'awaiting_confirmation', 'pending_approval'].includes(sale.state);
  const undo = $('btn-undo');
  const left = sale.state === 'committed' && sale.undo_remaining_s != null ? Math.max(0, sale.undo_remaining_s - (performance.now() - sale._at) / 1000) : 0;
  undo.disabled = !(sale.state === 'committed' && left > 0);
  undo.textContent = sale.state === 'committed' ? `Undo (${Math.ceil(left)} s)` : 'Undo';
  const sms = $('r-sms');
  if (sale.receipt && ['committed', 'undone'].includes(sale.state)) {
    sms.hidden = false; $('r-sms-text').textContent = (sale.state === 'undone' ? 'VOIDED\n' : '') + sale.receipt.text;
    const qr = $('r-public-qr');
    const qrImage = $('r-public-qr-image');
    qr.hidden = !(S.config && S.config.public_url);
    if (!qr.hidden) {
      const src = `/r/${encodeURIComponent(sale.receipt.receipt_id)}/qr.svg?c=${encodeURIComponent(sale.receipt.verify_code)}`;
      if (qrImage.dataset.source !== src) {
        qrImage.dataset.source = src;
        qrImage.src = src;
      }
    } else qrImage.removeAttribute('src');
  } else sms.hidden = true;
  const hl = $('r-history-list'); hl.replaceChildren();
  (sale.history || []).forEach((h) => hl.appendChild(el('li', null,
    `v${h.version}: ${h.values.total_kg} kg · ${h.values.moisture_pct}% · ₹${h.values.rate_per_quintal}/q · ${h.reason}${h.flags.length ? ' · flags: ' + h.flags.map((f) => f.code).join(', ') : ''}`)));
}

function renderPending() {
  const box = $('pending'); box.replaceChildren();
  S.order.map((id) => S.sales.get(id)).filter((s) => s.state === 'pending_approval' && s.approval && s.approval.status === 'pending').forEach((s) => {
    const c = el('div', 'pcard');
    c.appendChild(el('h3', null, `${s.sale_id} · ${s.values.seller_name} · ${s.display.amount}`));
    c.appendChild(el('div', null, `${s.display.weight} · ${s.display.moisture} · ${s.display.rate}`));
    const ul = el('ul'); s.flags.forEach((f) => ul.appendChild(el('li', null, f.message))); c.appendChild(ul);
    if (s.reference && s.reference.gap_display) c.appendChild(el('div', 'impact', `${s.reference.gap_display} on this sale`));
    const note = el('input'); note.placeholder = 'Note (optional)'; note.setAttribute('aria-label', 'Note for the decision'); c.appendChild(note);
    const row = el('div', 'btn-row');
    const ok = el('button', 'primary', 'Approve'); ok.type = 'button'; ok.onclick = () => decide(s.approval.approval_id, 'approve', note.value);
    const no = el('button', 'danger', 'Deny'); no.type = 'button'; no.onclick = () => decide(s.approval.approval_id, 'deny', note.value);
    row.append(ok, no); c.appendChild(row); box.appendChild(c);
  });
  if (!box.children.length) box.appendChild(el('p', 'hint', 'No sales are waiting for approval.'));
}

function renderMetrics() {
  const f = $('metrics-items'); f.replaceChildren();
  const add = (k, v) => { const s = el('span', null, k + ' '); s.appendChild(el('b', null, v)); f.appendChild(s); };
  const sum = S.summary, ct = sum && sum.confirmation_time_s;
  add('Confirmation time', ct && ct.n ? `median ${sec(ct.median)} · p90 ${sec(ct.p90)} · n=${ct.n}` : 'n/a');
  const byMethod = sum && sum.confirmation_time_by_method || {};
  const speedRows = [
    ['speed-all', ct],
    ['speed-voice-voice', byMethod['voice+voice']],
    ['speed-tap-tap', byMethod['tap+tap']],
    ['speed-mixed', byMethod.mixed],
    ['speed-first-confirm', sum && sum.first_confirm_after_readback_s],
    ['speed-second-gap', sum && sum.second_confirm_gap_s],
  ];
  speedRows.forEach(([id, stats]) => {
    const hasValues = stats && stats.n > 0;
    $(`${id}-n`).textContent = hasValues ? String(stats.n) : 'n/a';
    $(`${id}-median`).textContent = hasValues ? sec(stats.median) : 'n/a';
    $(`${id}-p90`).textContent = hasValues ? sec(stats.p90) : 'n/a';
    $(`${id}-max`).textContent = hasValues ? sec(stats.max) : 'n/a';
  });
  const ses = S.session;
  add('Turn latency', ses && ses.median_turn_latency_s != null ? `median ${sec(ses.median_turn_latency_s)} (${ses.turn_latencies_s.length} turns)` : 'n/a');
  add('Turns', ses && ses.turns != null ? String(ses.turns) : 'n/a');
  add('Model cost this session', ses && ses.cost ? (S.config && S.config.fake_live ? 'n/a (stand-in audio, no real cost)' : `₹${ses.cost.inr_low} to ₹${ses.cost.inr_high} (estimate)`) : 'n/a');
  if (sum) add('Sales', Object.entries(sum.by_state).map(([k, n]) => `${n} ${k.replace('_', ' ')}`).join(', ') || 'none');
  add('Audit chain', `${S.audit.entries} entries · ${S.audit.chain_ok ? 'intact' : 'BROKEN'}`);
  const kept = { firestore: 'saved in Firestore, kept across restarts', memory: 'in memory (test store)', none: 'in memory only, cleared on restart' };
  add('Records', kept[(S.config && S.config.persistence) || 'none'] || 'unknown');
}

/* ------------------------------------------------------------------ actions */
const SUP_KEY_HELP = 'Paste the supervisor key in the Key box. It is the secret named saakshi-supervisor-key (Google Cloud console, Security, Secret Manager, that secret, Versions, "View secret value"). It is not the access code, on purpose: whoever takes a sale must not be able to approve it.';
const supKeyStore = { get: () => { try { return sessionStorage.getItem('saakshi_supkey') || ''; } catch (_) { return ''; } },
  set: (v) => { try { sessionStorage.setItem('saakshi_supkey', v); } catch (_) { /* private mode: the key lasts until reload */ } } };
async function decide(approvalId, action, note) {
  const key = $('sup-key').value.trim();
  if (!key && !(S.config && S.config.demo_open)) { $('sup-msg').textContent = SUP_KEY_HELP; $('sup-key').focus(); return; }  // do not send a request that cannot work
  supKeyStore.set(key);
  const headers = key ? { 'X-Saakshi-Key': key } : {};
  const r = await api(`/api/approvals/${encodeURIComponent(approvalId)}/${action}`, { method: 'POST', headers, body: JSON.stringify({ approver: $('sup-name').value.trim(), note, source: 'web' }) });
  $('sup-msg').textContent = r.status === 401 ? 'That supervisor key was not accepted. ' + SUP_KEY_HELP : ((r.body && (r.body.message || r.body.detail)) || `HTTP ${r.status}`);
}
async function post(path, body) { const r = await api(path, { method: 'POST', body: body ? JSON.stringify(body) : undefined }); if (!r.ok) bubble('system', (r.body && (r.body.message || r.body.detail)) || `HTTP ${r.status}`); return r; }

function showAccess(msg) { $('access').hidden = false; $('access-msg').textContent = msg || ''; }
document.addEventListener('DOMContentLoaded', async () => {
  const cfg = await api('/api/config'); if (cfg.ok) { S.config = cfg.body; }
  $('access').onsubmit = (e) => { e.preventDefault(); store.set($('access-code').value.trim()); location.reload(); };
  $('sup-key').value = supKeyStore.get();  // pasted once per browser tab
  if (S.config && S.config.access_code_required && !store.get()) showAccess('');
  connectEvents(); render();
  const sel = $('fake-preset');
  if (S.config) {
    (S.config.fake_presets || []).forEach((p) => sel.appendChild(el('option', null, p)));
    if ((S.config.fake_presets || []).includes('happy')) sel.value = 'happy';
    $('fake-controls').hidden = !S.config.fake_live;
  }
  document.querySelectorAll('[data-demo]').forEach((b) => (b.onclick = () => post(`/api/demo/${b.dataset.demo}?speed=1`)));
  $('btn-reset').onclick = async () => { const r = await post('/api/reset'); if (r.ok) { $('transcript').replaceChildren(); $('trace').replaceChildren(); $('sup-msg').textContent = ''; endStreams(); } };
  $('btn-scale').onclick = async () => { const v = $('scale-kg').value; await post('/api/scale', { kg: v === '' ? null : Number(v) }); };
  $('btn-scale-clear').onclick = async () => { $('scale-kg').value = ''; await post('/api/scale', { kg: null }); };
  const tap = (party) => () => { const s = currentSale(); if (s) post(`/api/sales/${s.sale_id}/confirm`, { party, version: s.version }); };
  $('btn-tap-seller').onclick = tap('seller'); $('btn-tap-operator').onclick = tap('operator');
  $('btn-cancel').onclick = () => { const s = currentSale(); if (s) post(`/api/sales/${s.sale_id}/cancel`, { reason: 'cancelled in the UI' }); };
  $('btn-undo').onclick = () => { const s = currentSale(); if (s) post(`/api/sales/${s.sale_id}/undo`, { reason: 'undone in the UI' }); };
  $('chk-audit').onchange = (e) => { S.auditOn = e.target.checked; };
  $('btn-verify').onclick = async () => {
    const chip = $('audit-state');
    let r = null; try { r = await api('/api/audit/verify'); } catch (_) { /* no connection: handled below */ }
    if (!r || !r.ok || !r.body) {  // a request that failed (access code, server error, no connection) says nothing about the chain: never call that "broken"
      chip.textContent = r && r.status === 401 ? 'could not check: access code not accepted' : `could not check (${r && r.status ? 'HTTP ' + r.status : 'no reply'})`;
      chip.className = 'chip muted';
      return;
    }
    const intact = !!r.body.chain_ok;
    chip.textContent = intact ? `intact · ${r.body.entries} entries · head ${String(r.body.head || '').slice(0, 10)}` : `BROKEN at entry ${r.body.first_bad_index}`;
    chip.className = 'chip ' + (intact ? 'ok' : 'bad');
  };
  $('btn-mic').onclick = toggleVoice;
  initFront();
  setInterval(() => { const s = currentSale(); if (s && s.state === 'committed') renderReceipt(); }, 500);
});

/* ------------------------------------------------------------------ front screen (the simple view above the console)
   It only mirrors what the console already knows (the sale on screen, the microphone button) and calls the same functions and
   endpoints; every piece of text from the server or the model is inserted with textContent. */
const FD = { peak: 0, levels: [], bars: [] };
const WAVE_N = 30;
function setCaption(role, text, extra) {
  const box = $('fd-caption'); if (!box) return;
  const label = ROLE_LABEL[role] ? ROLE_LABEL[role] + (extra && extra.source === 'script' ? ' (scripted)' : '') : 'Notice';
  box.dataset.role = role; $('fd-who').textContent = label; $('fd-line').textContent = text;
}
function nextPrompt(sale) {
  if (!sale) return voice.ws && voice.ready ? 'Listening. Speak the sale: the crop, the weight, the moisture and the rate.' : 'Nothing is recorded yet. Start a voice session, or play a scripted sale.';
  const wait = sale.waiting_for || [], both = ['seller', 'operator'].every((p) => sale.confirmations && sale.confirmations[p]);
  switch (sale.state) {
    case 'draft': return 'One value needs a second look. Saakshi asks again before anyone confirms.';
    case 'awaiting_confirmation': return wait.length ? `Read back to the seller. Waiting for: ${wait.join(' and ')}.` : 'Read back. Waiting for confirmation.';
    case 'pending_approval': return `${both ? 'Both sides confirmed. ' : ''}A rule flag means a supervisor must decide: see the Supervisor panel in the console below.`;
    case 'committed': return `Recorded${sale.receipt ? ' as receipt ' + sale.receipt.receipt_id : ''}. The receipt text and the audit trail are in the console below.`;
    case 'denied': return 'The supervisor denied this sale. Nothing was recorded.';
    case 'cancelled': return 'This sale was cancelled. Nothing was recorded.';
    case 'undone': return 'This sale was undone. Its receipt is marked void.';
    default: return '';
  }
}
function syncMic() {
  const src = $('btn-mic'), dst = $('fd-mic'); if (!src || !dst) return;
  dst.textContent = src.textContent; dst.disabled = src.disabled;
  const live = src.classList.contains('live'); dst.classList.toggle('live', live); $('front').dataset.live = live ? '1' : '0';
}
function renderFront() {
  const sale = currentSale();
  $('fd-empty').hidden = !!sale; $('fd-sale').hidden = !sale;
  document.querySelectorAll('[data-play]').forEach((b) => { b.disabled = S.demoRunning; });
  $('fd-next').textContent = nextPrompt(sale);
  if (!sale) return;
  const v = sale.values, d = sale.display, [label, cls] = STATE_UI[sale.state] || [sale.state, ''];
  $('fd-sale').dataset.state = sale.state;
  $('fd-id').textContent = sale.sale_id;
  const st = $('fd-state'); st.textContent = label; st.className = 'chip state ' + cls;
  $('fd-seller').textContent = v.seller_name; $('fd-crop').textContent = v.crop; $('fd-weight').textContent = d.weight;
  $('fd-moisture').textContent = d.moisture; $('fd-rate').textContent = d.rate; $('fd-amount').textContent = d.amount;
  const fl = $('fd-flags'); fl.replaceChildren();
  sale.flags.forEach((f) => fl.appendChild(el('li', f.severity, `${f.severity === 'approval' ? 'Needs supervisor: ' : 'Re-check: '}${f.message}`)));
  const open = sale.state === 'awaiting_confirmation';
  $('fd-actions').hidden = !open;
  $('fd-tap-seller').disabled = !(open && sale.waiting_for.includes('seller')); $('fd-tap-operator').disabled = !(open && sale.waiting_for.includes('operator'));
}
function waveTick() {
  const live = !!(voice.ws && voice.ready);
  const lvl = live ? Math.min(1, FD.peak * 9) : 0; FD.peak = 0;
  FD.levels.push(Math.max(0.07, lvl)); FD.levels.shift();
  FD.bars.forEach((b, i) => b.style.setProperty('--h', FD.levels[i].toFixed(3)));
}
function initFront() {
  const wave = $('fd-wave');
  for (let i = 0; i < WAVE_N; i++) { const b = document.createElement('i'); wave.appendChild(b); FD.bars.push(b); FD.levels.push(0.07); }
  setInterval(waveTick, 80);
  $('fd-mic').onclick = toggleVoice;
  new MutationObserver(() => { syncMic(); schedule(); }).observe($('btn-mic'), { childList: true, characterData: true, subtree: true, attributes: true, attributeFilter: ['class', 'disabled'] });
  syncMic();
  document.querySelectorAll('[data-play]').forEach((b) => (b.onclick = () => post(`/api/demo/${b.dataset.play}?speed=1`)));
  const tapParty = (party) => () => { const s = currentSale(); if (s) post(`/api/sales/${s.sale_id}/confirm`, { party, version: s.version }); };
  $('fd-tap-seller').onclick = tapParty('seller'); $('fd-tap-operator').onclick = tapParty('operator');
}

/* ------------------------------------------------------------------ voice */
const voice = { ws: null, inCtx: null, outCtx: null, node: null, stream: null, ready: false, fake: false, next: 0, sources: new Set(),
  floor: null, speaking: false, lastVoice: 0 };

async function toggleVoice() { if (voice.ws) stopVoice(); else await startVoice(); }

/* The consent and AI-disclosure notice: shown before the microphone opens, once per browser tab (the one-line disclosure under the button is always there). */
const consent = {
  given() { try { return sessionStorage.getItem('saakshi-consent') === '1'; } catch (_) { return false; } },
  remember() { try { sessionStorage.setItem('saakshi-consent', '1'); } catch (_) { /* private window: ask again next time */ } },
  ask() {
    if (consent.given()) return Promise.resolve(true);
    const dlg = $('consent');
    if (!dlg || typeof dlg.showModal !== 'function') return Promise.resolve(true);  // a browser without <dialog>: the always-visible line still carries the notice
    return new Promise((resolve) => {
      dlg.addEventListener('close', () => { const yes = dlg.returnValue === 'ok'; if (yes) consent.remember(); resolve(yes); }, { once: true });
      dlg.returnValue = ''; dlg.showModal();
    });
  },
};

/* The three browser audio processors are separate switches, so a noise test can change one at a time. */
function micFlags() { return { aec: $('chk-aec').checked, ns: $('chk-ns').checked, agc: $('chk-agc').checked }; }

async function startVoice() {
  if (needsCode() && !store.get()) { showAccess('Enter the access code first.'); return; }
  const btn = $('btn-mic'); btn.disabled = true;
  if (!(await consent.ask())) { btn.disabled = false; return; }
  voice.fake = !!(S.config && S.config.fake_live);
  const mic = micFlags();
  try {
    if (!voice.fake) {
      voice.stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: mic.aec, noiseSuppression: mic.ns, autoGainControl: mic.agc } });
      voice.inCtx = new AudioContext();
      await voice.inCtx.audioWorklet.addModule('/static/pcm-processor.js');
      const src = voice.inCtx.createMediaStreamSource(voice.stream);
      voice.node = new AudioWorkletNode(voice.inCtx, 'pcm-processor');
      voice.node.port.onmessage = (e) => onChunk(e.data);
      src.connect(voice.node);
    }
    try { voice.outCtx = new AudioContext({ sampleRate: 24000 }); } catch (_) { voice.outCtx = new AudioContext(); }
    if (voice.outCtx.state === 'suspended') await voice.outCtx.resume();
  } catch (err) {
    bubble('system', `Could not use the microphone: ${err && err.message ? err.message : err}. You can still run the scripted demos.`);
    cleanupVoice(); btn.disabled = false; return;
  }
  voice.ws = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws`);
  voice.ws.binaryType = 'arraybuffer';
  voice.ws.onopen = () => {
    if (needsCode()) voice.ws.send(authMessage());  // messages are handled in order, so auth is checked before start
    voice.ws.send(JSON.stringify({ type: 'start', preset: $('fake-preset').value || 'happy', mic }));
  };
  voice.ws.onmessage = (e) => (typeof e.data === 'string' ? onVoiceJson(JSON.parse(e.data)) : playPcm(e.data));
  voice.ws.onclose = () => { cleanupVoice(); };
  btn.textContent = 'Connecting…';
  schedule();
}

function stopVoice() { if (voice.ws && voice.ws.readyState === 1) voice.ws.send(JSON.stringify({ type: 'stop' })); setTimeout(cleanupVoice, 250); }

function cleanupVoice() {
  try { if (voice.ws) voice.ws.close(); } catch (_) { /* already closed */ }
  if (voice.stream) voice.stream.getTracks().forEach((t) => t.stop());
  if (voice.node) voice.node.disconnect();
  [voice.inCtx, voice.outCtx].forEach((c) => { if (c && c.state !== 'closed') c.close().catch(() => {}); });
  Object.assign(voice, { ws: null, inCtx: null, outCtx: null, node: null, stream: null, ready: false, next: 0, speaking: false, floor: null });
  voice.sources.clear();
  const btn = $('btn-mic'); btn.textContent = 'Start voice session'; btn.classList.remove('live'); btn.disabled = false;
  $('mic-level').style.width = '0'; setVad('idle'); endStreams();
  schedule();  // the Reset button depends on whether a voice session is open
}

function onVoiceJson(m) {
  switch (m.type) {
    case 'started':
      voice.ready = true; { const b = $('btn-mic'); b.textContent = 'Stop voice session'; b.classList.add('live'); b.disabled = false; }
      bubble('system', m.fake ? 'Stand-in model connected. Use the buttons to play each speaker.' : `Connected to ${m.model}. Speak the sale.`);
      if (m.config_level > 0) trace('state', '!', `Connected with reduced settings (level ${m.config_level}); see docs/DAY1_CHECKLIST.md`, Date.now() / 1000, 'warn');
      buildFakeButtons(m.controls || []);
      break;
    case 'setup': if (m.errors && m.errors.length) m.errors.forEach((e) => trace('state', '!', `config rejected: ${e}`, m.ts, 'warn')); break;
    case 'input_transcript': stream('heard', m.text); break;
    case 'output_transcript': stream('agent', m.text); break;
    case 'turn_complete': endStreams(); break;
    case 'interrupted': flushPlayback(); if (streaming.agent) streaming.agent.classList.add('interrupted'); endStreams(); trace('state', '↯', 'barge-in: the agent was interrupted', m.ts, 'warn'); break;
    case 'usage': { const u = m.usage || {}; trace('state', '$', `usage tokens: prompt ${u.prompt_token_count ?? '?'} · response ${u.response_token_count ?? '?'} · thoughts ${u.thoughts_token_count ?? '?'} · total ${u.total_token_count ?? '?'} (compare with billing: cumulative or per turn? do thinking tokens show up?)`, m.ts); break; }
    case 'latency': trace('state', '⏱', `turn latency ${m.seconds} s (end of speech to first audio)`, m.ts); break;
    case 'tool_cancelled': trace('state', '!', `tool call cancelled by an interruption (${(m.ids || []).join(', ')}); state re-sent to the model`, m.ts, 'warn'); break;
    case 'state_note': trace('state', 'i', `state note to the model: ${m.note}`, m.ts); break;
    case 'nudge': trace('state', '↻', `no answer for ${m.waited_s} s: the agent was asked to ask again (${m.stage === 'confirm' ? 'waiting for the ' + ((m.waiting_for || [])[0] || 'person') : m.stage === 'draft' ? 'a value to re-check' : 'no sale yet'}, ask ${m.n})`, m.ts, 'warn'); break;
    case 'auth': break;
    case 'session_limit': bubble('system', m.message); trace('state', '!', `voice session ended (${m.reason}): ${m.message}`, Date.now() / 1000, 'warn'); cleanupVoice(); break;
    case 'error':
      if (m.code === 'access_denied') { store.set(''); showAccess('That access code was not accepted. Check it and try again.'); }
      bubble('system', m.message); trace('state', '!', m.message, m.ts, 'warn'); if (!voice.ready) cleanupVoice(); break;
    case 'stopped': case 'closed': break;
    default: break;
  }
}

function buildFakeButtons(labels) {
  const box = $('fake-buttons'); box.replaceChildren();
  const who = { statement: 'operator', operator_yes: 'operator' };
  const text = { statement: 'Operator speaks the sale', seller_yes: 'Seller says yes', operator_yes: 'Operator says yes', seller_no: 'Seller says no',
    correct_rate: 'Seller corrects the rate', correct_weight: 'Seller corrects the weight', correct_moisture: 'Seller corrects the moisture' };
  labels.forEach((l) => {
    const b = el('button', null, text[l] || l); b.type = 'button';
    b.onclick = () => { bubble(who[l] || 'seller', `(${text[l]})`); voice.ws.send(JSON.stringify({ type: 'fake_clip', label: l })); };
    box.appendChild(b);
  });
}

function setVad(label) { const v = $('vad-state'); v.textContent = label; v.dataset.state = label; }
/* --- microphone: 30 ms chunks, downsampled to 16 kHz PCM16, with a simple level-based end-of-speech marker for latency */
function onChunk({ samples, rms, rate }) {
  $('mic-level').style.width = Math.min(100, Math.round(rms * 600)) + '%';
  const now = performance.now();
  voice.floor = voice.floor == null ? rms : (rms < voice.floor ? rms : voice.floor + (rms - voice.floor) * 0.002);
  const isVoice = rms > Math.max(0.012, voice.floor * 3);
  FD.peak = Math.max(FD.peak, rms);
  if (isVoice) { voice.lastVoice = now; if (!voice.speaking) { voice.speaking = true; setVad('speaking'); } }
  else if (voice.speaking && now - voice.lastVoice > 500) {
    voice.speaking = false; setVad('quiet');
    if (voice.ws && voice.ready) voice.ws.send(JSON.stringify({ type: 'speech_end' }));
  }
  if (!voice.ws || voice.ws.readyState !== 1 || !voice.ready) return;
  voice.ws.send(toInt16(downsample(samples, rate, 16000)).buffer);
}
function downsample(buf, inRate, outRate) {
  if (inRate === outRate) return buf;
  const ratio = inRate / outRate, n = Math.floor(buf.length / ratio), out = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    const a = i * ratio, b = (i + 1) * ratio; let sum = 0, w = 0;
    for (let k = Math.floor(a); k < Math.min(Math.ceil(b), buf.length); k++) { const wt = Math.min(k + 1, b) - Math.max(k, a); sum += buf[k] * wt; w += wt; }
    out[i] = w ? sum / w : 0;
  }
  return out;
}
function toInt16(f32) { const o = new Int16Array(f32.length); for (let i = 0; i < f32.length; i++) { const s = Math.max(-1, Math.min(1, f32[i])); o[i] = s < 0 ? s * 0x8000 : s * 0x7fff; } return o; }

/* --- playback of the agent's 24 kHz audio, scheduled back to back; cleared on barge-in */
function playPcm(ab) {
  const ctx = voice.outCtx; if (!ctx) return;
  const i16 = new Int16Array(ab), f = new Float32Array(i16.length);
  for (let i = 0; i < i16.length; i++) f[i] = i16[i] / 0x8000;
  const buf = ctx.createBuffer(1, f.length, 24000); buf.copyToChannel(f, 0);
  const src = ctx.createBufferSource(); src.buffer = buf; src.connect(ctx.destination);
  voice.next = Math.max(ctx.currentTime + 0.02, voice.next);
  src.start(voice.next); voice.next += buf.duration;
  voice.sources.add(src); src.onended = () => voice.sources.delete(src);
}
function flushPlayback() { voice.sources.forEach((s) => { try { s.stop(); } catch (_) { /* already stopped */ } }); voice.sources.clear(); voice.next = 0; }
