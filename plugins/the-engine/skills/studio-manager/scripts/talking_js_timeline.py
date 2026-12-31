#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""

JS = r"""
(function(){
'use strict';
var T = window.Talk, W = T.W, $ = T.$, Q = T.Q;
var vid = $('vid'), track = $('tlTrack');
var PAD = 12, WORDS_AT = 55, MOST = 240, ROOM = 200, TICK = 56, STEPS = [0.25, 0.5, 1, 2, 5, 10, 15, 30, 60];
var SPEEDS = [1, 1.25, 1.5, 2], MOVES = [['', W.move_none], ['punch', W.punch], ['zoom', W.slow_zoom]];
var CLICK_PX = 3, NUDGE = 15, WHEEL = 0.4, CLIP_MIN = 3, PHOTO_MIN = 18, FOLLOW_L = 30, FOLLOW_R = 60, THUMBS = 10;
var MAKE_EVERY = 1000;
var MAKE_LOST = 5;
var PPS = 20;
var EDGE_REACH = 5, EDGE_LEAST = 0.05, EDGE_SAME = 0.01;
var FLIP = null;
var SELW = null;
var TLSEL = null;
var MORE = [];
var ANCHOR = null;
var PC = !!T.DATA.pc;
var drag = null;
var making = null;

function el(tag, cls, text){ var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
function each(sel, fn){ Array.prototype.forEach.call(document.querySelectorAll(sel), fn); }
function cl(v, a, b){ return Math.min(b, Math.max(a, v)); }
function two(n){ return (n < 10 ? '0' : '') + n; }
function fmt(s){ s = Math.round(s * 10) / 10; var r = (s % 60).toFixed(1); return Math.floor(s / 60) + ':' + (r.length < 4 ? '0' + r : r); }
function fmtTick(s){ return Math.floor(s / 60) + ':' + two(Math.floor(s % 60)) + (s % 1 ? '.' + Math.round((s % 1) * 10) : ''); }
function X(R){ return PAD + R * PPS; }
function selPiece(){
  if (SELW == null) return null;
  var ps = T.P();
  for (var i = 0; i < ps.length; i++) if (ps[i].words.indexOf(SELW) >= 0) return ps[i];
  return null;
}
function pieceIx(w){ var ps = T.P(); for (var i = 0; i < ps.length; i++) if (ps[i].words.indexOf(w) >= 0) return i; return -1; }
function selPieces(){
  var ps = T.P(), on = {}, out = [];
  (SELW == null ? [] : [SELW]).concat(MORE).forEach(function(w){ var i = pieceIx(w); if (i >= 0) on[i] = true; });
  ps.forEach(function(p, i){ if (on[i]) out.push(p); });
  return out;
}
function many(){
  if (!MORE.length || TLSEL !== 'clip') return null;
  var l = selPieces();
  return l.length > 1 ? l : null;
}
function tidy(){
  if (!MORE.length) return;
  var k0 = SELW == null ? -1 : pieceIx(SELW), seen = {}, keep = [];
  MORE.forEach(function(w){ var i = pieceIx(w); if (i >= 0 && i !== k0 && !seen[i]) { seen[i] = true; keep.push(w); } });
  if (k0 < 0 && keep.length && TLSEL === 'clip') SELW = keep.pop();
  MORE = keep;
}
function letGo(){ MORE = []; ANCHOR = null; }
function pickMore(w0, add, range){
  var ps = T.P(), k = pieceIx(w0), on = {}, first = k, i;
  if (k < 0) return;
  if (TLSEL === 'clip') (SELW == null ? [] : [SELW]).concat(MORE).forEach(function(w){ var j = pieceIx(w); if (j >= 0) on[j] = true; });
  if (range) {
    var a = ANCHOR != null ? pieceIx(ANCHOR) : -1;
    if (a < 0 && TLSEL === 'clip' && SELW != null) a = pieceIx(SELW);
    if (a < 0) a = k;
    if (!add) on = {};
    for (i = Math.min(a, k); i <= Math.max(a, k); i++) on[i] = true;
    ANCHOR = ps[a].words[0];
  } else if (on[k]) { delete on[k]; first = -1; ANCHOR = null; }
  else { on[k] = true; ANCHOR = ps[k].words[0]; }
  var list = Object.keys(on).map(Number).sort(function(x, y){ return x - y; });
  if (!list.length) { SELW = null; MORE = []; TLSEL = null; }
  else {
    if (first < 0) first = list[list.length - 1];
    SELW = ps[first].words[0]; TLSEL = 'clip';
    MORE = list.filter(function(j){ return j !== first; }).map(function(j){ return ps[j].words[0]; });
  }
  renderTimeline(); picked();
}
function runsOf(list){
  var ps = T.P(), runs = [], prev = null;
  list.forEach(function(p){
    var i = ps.indexOf(p), a = p.words[0], b = p.words[p.words.length - 1], q = prev == null ? null : ps[prev];
    if (q && i === prev + 1 && Math.abs(q.at + q.dur - p.at) < 0.002) { var r = runs[runs.length - 1]; r.b = b; r.clips.push([a, b]); }
    else runs.push({a: a, b: b, clips: [[a, b]]});
    prev = i;
  });
  return runs;
}
function pieceOf(w0){ var ps = T.P(); for (var i = 0; i < ps.length; i++) if (ps[i].words[0] === w0) return ps[i]; return null; }
function zoomKind(p){ return p && p.zoom != null && T.ZL[p.zoom] ? T.ZL[p.zoom].kind : ''; }
function spotName(s){ return s === 'full' ? W.spot_full : s === 'pip' ? W.spot_pip : s === 'circle' ? W.spot_circle : s === 'center' ? W.spot_center : s === 'corner' ? W.spot_corner : ''; }
function round_x(title){ var b = el('b', 'tl-x', '×'); b.title = title; b.setAttribute('role', 'button'); b.setAttribute('aria-label', title); return b; }

function scale(){
  var tot = T.total();
  var fit = Math.max(ROOM, track.clientWidth - PAD * 2) / Math.max(tot, 1), max = Math.max(fit, MOST);
  PPS = fit * Math.pow(max / fit, +$('tlScale').value / 100);
  return tot;
}
function renderTimeline(){
  if ($('tl').hidden) return;
  var ps = T.P(), words = T.REC.words || [], tot = scale(), i;
  $('tlInner').style.width = (tot * PPS + PAD * 2) + 'px';
  var step = 60;
  for (i = 0; i < STEPS.length; i++) if (STEPS[i] * PPS >= TICK) { step = STEPS[i]; break; }
  var ruler = document.createDocumentFragment();
  for (var s = 0; s <= tot + 0.001; s += step) { var tk = el('span', '', fmtTick(Math.round(s * 100) / 100)); tk.style.left = X(s) + 'px'; ruler.appendChild(tk); }
  $('tlRuler').textContent = ''; $('tlRuler').appendChild(ruler);
  var row = document.createDocumentFragment();
  T.SH.forEach(function(x){
    var sp = T.shotSpan(x); if (!sp) return;
    var d = el('div', 'tl-ph' + (x.a === T.SELSHOT ? ' on' : ''));
    d.setAttribute('data-a', x.a);
    d.style.left = X(sp[0]) + 'px'; d.style.width = Math.max(PHOTO_MIN, (sp[1] - sp[0]) * PPS - 2) + 'px';
    d.title = W.tl_photo_title;
    var ha = el('i', 'tl-ph-h'); ha.setAttribute('data-edge', 'a'); d.appendChild(ha);
    if (TLSEL === 'photo' && x.a === T.SELSHOT) d.appendChild(round_x(W.tl_photo_x));
    var label;
    if (x.v) {
      var still = T.stillUrl(x.v.key);
      if (still) d.appendChild(T.picture(still));
      d.appendChild(document.createTextNode('▶'));
      label = T.fill(W.tl_video, {name: x.v.name, spot: spotName(x.spot)});
    } else {
      (x.ns || []).slice(0, THUMBS).forEach(function(n){ if (T.byN[n] && T.byN[n].have) d.appendChild(T.picture(T.photoUrl(n, 's'))); });
      label = x.ns.length > 1 ? T.fill(W.tl_photos, {n: x.ns.length, spot: spotName(x.spot)}) : spotName(x.spot);
    }
    d.appendChild(el('span', '', label));
    var hb = el('i', 'tl-ph-h r'); hb.setAttribute('data-edge', 'b'); d.appendChild(hb);
    row.appendChild(d);
  });
  $('tlPhotos').textContent = ''; $('tlPhotos').appendChild(row);
  tidy();
  var sel = selPiece(), clips = document.createDocumentFragment(), mny = many();
  ps.forEach(function(p){
    var txt = p.words.map(function(j){ return words[j] ? words[j].w : ''; }).join(' '), zk = zoomKind(p);
    var d = el('div', 'tl-clip' + (p === sel || (mny && mny.indexOf(p) >= 0) ? ' on' : '') + (p.speed !== 1 ? ' fast' : ''));
    d.setAttribute('data-w', p.words[0]);
    d.style.left = X(p.at) + 'px'; d.style.width = Math.max(CLIP_MIN, p.dur * PPS - 2) + 'px';
    d.title = T.fill(W.tl_clip_title, {words: txt});
    var ha = el('i', 'tl-clip-h'); ha.setAttribute('data-cedge', 'a'); d.appendChild(ha);
    if (TLSEL === 'clip' && p === sel && !mny) d.appendChild(round_x(W.tl_clip_x));
    if (p.speed !== 1) d.appendChild(el('b', 'bd', T.fill(W.speed_x, {v: p.speed})));
    if (zk) d.appendChild(el('b', 'bd', zk === 'punch' ? W.punch : W.slow_zoom));
    d.appendChild(el('span', '', txt));
    var hb = el('i', 'tl-clip-h r'); hb.setAttribute('data-cedge', 'b'); d.appendChild(hb);
    clips.appendChild(d);
  });
  $('tlClips').textContent = ''; $('tlClips').appendChild(clips);
  var show = PPS >= WORDS_AT, under = document.createDocumentFragment();
  if (show) ps.forEach(function(p){
    p.words.forEach(function(j){
      var w = words[j]; if (!w) return;
      var a = Math.max(w.start, p.from), b = Math.min(w.end, p.to), sp = el('span', 'tl-w', w.w);
      sp.setAttribute('data-i', j);
      sp.style.left = X(p.at + (a - p.from) / p.speed) + 'px'; sp.style.width = Math.max(6, (b - a) / p.speed * PPS) + 'px';
      under.appendChild(sp);
    });
  });
  $('tlWords').classList.toggle('off', !show);
  $('tlWords').textContent = ''; $('tlWords').appendChild(under);
  glide();
  $('tlHint').textContent = show ? W.tl_hint_words : W.tl_hint;
  toolState();
  var R = T.reelAt(vid.currentTime || 0);
  $('tlTime').textContent = fmt(R) + ' / ' + fmt(tot);
  moveHead(R);
}
var OPEN = null;
var MENU_GAP = 6, MENU_EDGE = 6;
function makeMenu(id, name, attr, items, choose){
  var host = $(id), btn = el('button', 'btn small tl-mb'), val = el('span', 'val'), car = el('span', 'car', '▾'), list = el('div', 'tl-ml');
  var m = {id: id, btn: btn, val: val, list: list, items: [], cur: -1};
  btn.type = 'button'; btn.disabled = true; btn.id = id + 'Btn'; list.id = id + 'List';
  btn.setAttribute('aria-haspopup', 'menu'); btn.setAttribute('aria-expanded', 'false'); btn.setAttribute('aria-controls', list.id);
  car.setAttribute('aria-hidden', 'true');
  var room = el('span', 'vw'); room.appendChild(val);
  items.map(function(it){ return it[1]; }).concat([W.mixed]).forEach(function(s){
    var z = el('span', 'sz'); z.setAttribute('aria-hidden', 'true'); z.setAttribute('data-w', s); room.appendChild(z);
  });
  btn.appendChild(el('span', 'nm', T.fill(W.menu_label, {name: name}))); btn.appendChild(room); btn.appendChild(car);
  list.setAttribute('role', 'menu'); list.setAttribute('aria-label', name); list.hidden = true;
  items.forEach(function(it, k){
    var d = el('div', 'tl-mi'), tick = el('span', 'tick', '✓');
    tick.setAttribute('aria-hidden', 'true');
    d.setAttribute('role', 'menuitemradio'); d.setAttribute('aria-checked', 'false'); d.setAttribute('data-' + attr, it[0]); d.tabIndex = -1;
    d.appendChild(tick); d.appendChild(el('span', 't', it[1]));
    d.addEventListener('click', function(){ if (OPEN !== m || btn.disabled) return; closeMenu(true); choose(it[0]); });
    list.appendChild(d); m.items.push(d);
  });
  btn.addEventListener('click', function(){ if (OPEN === m) closeMenu(true); else openMenu(m, 'cur'); });
  host.appendChild(btn); host.appendChild(list);
  return m;
}
function menuRow(m, name, attr, opts, choose){
  var g = el('div', 'tl-mg'), lb = el('span', 'lb', name), seg = el('div', 'tl-seg'), row = {g: g, items: [], attr: attr};
  lb.setAttribute('aria-hidden', 'true');
  g.setAttribute('role', 'radiogroup'); g.setAttribute('aria-label', name);
  opts.forEach(function(o){
    var d = el('div', 'tl-so', o[1]);
    d.setAttribute('role', 'radio'); d.setAttribute('aria-checked', 'false'); d.setAttribute('data-' + attr, o[0]); d.tabIndex = -1;
    d.addEventListener('click', function(){ if (OPEN !== m || m.btn.disabled || g.hidden || m.more.hidden) return; choose(o[0]); });
    seg.appendChild(d); row.items.push(d);
  });
  g.appendChild(lb); g.appendChild(seg); m.more.appendChild(g);
  return row;
}
function menuStops(m){
  var out = m.items.slice();
  if (m.rows && !m.more.hidden) m.rows.forEach(function(r){ if (!r.g.hidden) out = out.concat(r.items); });
  return out;
}
function placeMenu(m){
  var l = m.list, r = m.btn.getBoundingClientRect(), de = document.documentElement;
  l.style.minWidth = Math.round(r.width) + 'px';
  var h = l.offsetHeight, w = l.offsetWidth, top = r.top - MENU_GAP - h;
  m.up = top >= MENU_EDGE;
  if (!m.up) top = r.bottom + MENU_GAP;
  l.style.top = cl(top, MENU_EDGE, Math.max(MENU_EDGE, de.clientHeight - h - MENU_EDGE)) + 'px';
  l.style.left = cl(r.left, MENU_EDGE, Math.max(MENU_EDGE, de.clientWidth - w - MENU_EDGE)) + 'px';
}
function openMenu(m, at){
  if (m.btn.disabled) return;
  if (OPEN) closeMenu(false);
  OPEN = m;
  m.list.hidden = false; m.btn.setAttribute('aria-expanded', 'true');
  placeMenu(m);
  var k = at === 'last' ? m.items.length - 1 : m.cur >= 0 ? m.cur : 0;
  m.items[k].focus({preventScroll: true});
  if (m.rows) placeMenu(m);
}
function closeMenu(back){
  var m = OPEN; if (!m) return;
  OPEN = null;
  m.list.hidden = true; m.btn.setAttribute('aria-expanded', 'false');
  if (back && !m.btn.disabled) m.btn.focus({preventScroll: true});
}
function menuState(m, off, text, cur, lit){
  var was = m.val.textContent;
  m.btn.disabled = off; m.cur = cur;
  m.btn.classList.toggle('on', lit);
  if (was !== text) m.val.textContent = text;
  m.items.forEach(function(d, k){ d.setAttribute('aria-checked', k === cur ? 'true' : 'false'); });
  if (off && OPEN === m) closeMenu(false);
  return was !== text;
}
var cutVal = el('span', 'val', $('tlCut').textContent);
(function(){
  var b = $('tlCut'), room = el('span', 'vw');
  b.textContent = ''; room.appendChild(cutVal);
  [W.delete_clip, W.delete_photo, T.fill(W.delete_clips, {n: 8})].forEach(function(s){
    var z = el('span', 'sz'); z.setAttribute('aria-hidden', 'true'); z.setAttribute('data-w', s); room.appendChild(z);
  });
  b.appendChild(room);
})();
var speedMenu = makeMenu('tlSpeed', W.speed, 'v', SPEEDS.map(function(v){ return [v, T.fill(W.speed_x, {v: v})]; }), function(v){ speedClip(v); });
var zoomMenu = makeMenu('tlZoom', W.zoom, 'z', MOVES, function(kind){ zoomClip(kind); });
var ZS = T.ZS;
var AMT_W = {subtle: W.amt_subtle, medium: W.amt_medium, strong: W.amt_strong};
var PACE_W = {quick: W.pace_quick, whole: W.pace_whole, instant: W.pace_instant, push: W.pace_push};
zoomMenu.more = el('div', 'tl-mx'); zoomMenu.more.hidden = true; zoomMenu.list.appendChild(zoomMenu.more);
zoomMenu.rowAmount = menuRow(zoomMenu, W.how_much, 'amount', ZS.amounts.map(function(a){ return [a, AMT_W[a]]; }), function(v){ zoomSet('amount', v); });
function paceRow(kind){
  var r = menuRow(zoomMenu, W.how_fast, 'pace', ZS.pace[kind].map(function(p){ return [p, PACE_W[p]]; }), function(v){ zoomSet('pace', v); });
  r.g.setAttribute('data-kind', kind);
  return r;
}
zoomMenu.rowPace = {zoom: paceRow('zoom'), punch: paceRow('punch')};
zoomMenu.rows = [zoomMenu.rowAmount, zoomMenu.rowPace.zoom, zoomMenu.rowPace.punch];
function pickedZooms(){
  var all = many() || (selPiece() ? [selPiece()] : []), ks = [];
  all.forEach(function(q){ if (q.zoom != null && T.ZL[q.zoom] && ks.indexOf(q.zoom) < 0) ks.push(q.zoom); });
  return ks.map(function(k){ return T.ZL[k]; });
}
function zoomRows(){
  var m = zoomMenu, zs = pickedZooms(), was = [m.more.hidden, m.rowPace.zoom.g.hidden, m.rowPace.punch.g.hidden].join();
  var kind = zs.length && zs.every(function(z){ return z.kind === zs[0].kind; }) ? zs[0].kind : '';
  var agreed = function(f){ return zs.length && zs.every(function(z){ return f(z) === f(zs[0]); }) ? f(zs[0]) : ''; };
  var amount = agreed(T.zoomAmountName), pace = kind ? agreed(T.zoomPace) : '';
  m.more.hidden = !zs.length;
  m.rowAmount.items.forEach(function(d){ d.setAttribute('aria-checked', d.getAttribute('data-amount') === amount ? 'true' : 'false'); });
  ['zoom', 'punch'].forEach(function(k){
    m.rowPace[k].g.hidden = kind !== k;
    m.rowPace[k].items.forEach(function(d){ d.setAttribute('aria-checked', kind === k && d.getAttribute('data-pace') === pace ? 'true' : 'false'); });
  });
  if (OPEN === m && was !== [m.more.hidden, m.rowPace.zoom.g.hidden, m.rowPace.punch.g.hidden].join()) {
    if (menuStops(m).indexOf(document.activeElement) < 0) m.items[m.cur >= 0 ? m.cur : 0].focus({preventScroll: true});
    placeMenu(m);
  }
}
function outsideMenu(e){ if (OPEN && !OPEN.list.contains(e.target) && !OPEN.btn.contains(e.target)) closeMenu(false); }
document.addEventListener('pointerdown', outsideMenu, true);
document.addEventListener('mousedown', outsideMenu, true);
addEventListener('blur', function(){ closeMenu(false); });
addEventListener('keydown', function(e){
  var k = e.key, m = OPEN, stop = function(){ e.preventDefault(); e.stopImmediatePropagation(); };
  if (!m) {
    var b = e.target === speedMenu.btn ? speedMenu : e.target === zoomMenu.btn ? zoomMenu : null;
    if (b && !e.metaKey && !e.ctrlKey && !e.altKey && (k === 'Enter' || k === ' ' || k === 'ArrowDown' || k === 'ArrowUp')) { stop(); openMenu(b, k === 'ArrowUp' ? 'last' : 'cur'); }
    return;
  }
  var st = menuStops(m), i = st.indexOf(document.activeElement), n = st.length, inRow = i >= m.items.length;
  if (k === 'Escape') { stop(); closeMenu(true); }
  else if (k === 'Tab') closeMenu(false);
  else if (k === 'ArrowDown' || (inRow && k === 'ArrowRight')) { stop(); st[(i + 1) % n].focus({preventScroll: true}); }
  else if (k === 'ArrowUp' || (inRow && k === 'ArrowLeft')) { stop(); st[(i <= 0 ? n : i) - 1].focus({preventScroll: true}); }
  else if (k === 'Home') { stop(); st[0].focus({preventScroll: true}); }
  else if (k === 'End') { stop(); st[n - 1].focus({preventScroll: true}); }
  else if (k === 'Enter' || k === ' ') { stop(); if (i >= 0) st[i].click(); else closeMenu(true); }
  else if ((k === 'Delete' || k === 'Backspace') && !e.metaKey && !e.ctrlKey) stop();
}, true);
var multiW = -1;
function multiRoom(){
  var el = $('tlMulti'), wd = el.clientWidth;
  if (!wd || wd === multiW) return;
  multiW = wd;
  var c = el.cloneNode(false), tall = 0;
  c.removeAttribute('id'); c.removeAttribute('aria-live'); c.setAttribute('aria-hidden', 'true');
  c.style.cssText = 'position:absolute;visibility:hidden;pointer-events:none;min-height:0;width:' + wd + 'px';
  el.parentNode.appendChild(c);
  [W.multi_hint, T.fill(W.multi_selected, {n: 88})].forEach(function(words){ c.textContent = words; tall = Math.max(tall, c.getBoundingClientRect().height); });
  el.parentNode.removeChild(c);
  if (el.style.minHeight !== tall + 'px') {
    el.style.minHeight = tall + 'px';
    var dh = $('dock').offsetHeight;
    if (dh !== dockWas) { dockWas = dh; T.sizeDock(); }
  }
}
try { document.fonts.ready.then(function(){ multiW = -1; multiRoom(); }); } catch (e) {}
function toolState(){
  multiRoom();
  var p = selPiece(), zk = zoomKind(p), mny = many();
  var ph = TLSEL === 'photo' && !!T.findShot(T.SELSHOT);
  $('tlCut').disabled = !(ph || (TLSEL === 'clip' && p));
  cutVal.textContent = ph ? W.delete_photo : mny ? T.fill(W.delete_clips, {n: mny.length}) : W.delete_clip;
  $('tlCut').title = mny && !ph ? W.delete_title_many : W.delete_title;
  var ml = mny ? T.fill(W.multi_selected, {n: mny.length}) : W.multi_hint;
  if ($('tlMulti').textContent !== ml) {
    $('tlMulti').textContent = ml;
    var dh = $('dock').offsetHeight;
    if (dh !== dockWas) { dockWas = dh; T.sizeDock(); }
  }
  var sAt = -1, zAt = -1;
  SPEEDS.forEach(function(v, k){
    var on = mny ? mny.every(function(q){ return q.speed === SPEEDS[k]; }) : !!p && p.speed === SPEEDS[k];
    if (on) sAt = k;
  });
  MOVES.forEach(function(mv, k){
    var on = mny ? mny.every(function(q){ return zoomKind(q) === MOVES[k][0]; }) : !!p && zk === MOVES[k][0];
    if (on) zAt = k;
  });
  var all = mny || (p ? [p] : []);
  var sSame = all.every(function(q){ return q.speed === all[0].speed; });
  var grew = menuState(speedMenu, !p, !p ? T.fill(W.speed_x, {v: 1}) : !sSame ? W.mixed : T.fill(W.speed_x, {v: all[0].speed}), sAt,
                       all.some(function(q){ return q.speed !== 1; }));
  grew = menuState(zoomMenu, !p, !p ? MOVES[0][1] : zAt < 0 ? W.mixed : MOVES[zAt][1], zAt, all.some(function(q){ return !!zoomKind(q); })) || grew;
  if (grew) {
    var dh2 = $('dock').offsetHeight;
    if (dh2 !== dockWas) { dockWas = dh2; T.sizeDock(); }
    if (OPEN) placeMenu(OPEN);
  }
  zoomRows();
  T.undoButtons();
}
function moveHead(R, playing){
  if ($('tl').hidden) return;
  var x = X(R);
  $('tlHead').style.left = x + 'px';
  if (playing && (x < track.scrollLeft + FOLLOW_L || x > track.scrollLeft + track.clientWidth - FOLLOW_R)) track.scrollLeft = x - track.clientWidth * 0.25;
}
function seekReel(R){
  try { vid.currentTime = T.srcAt(cl(R, 0, Math.max(0, T.total() - 0.02))); } catch (e) {}
  if (vid.paused) T.frame();
}
function reelFromX(cx){ var r = track.getBoundingClientRect(); return (cx - r.left + track.scrollLeft - PAD) / PPS; }
function keptReel(){
  var words = T.REC.words || [], out = [];
  T.P().forEach(function(p){
    p.words.forEach(function(j){
      var w = words[j]; if (!w) return;
      out.push({i: j, s: p.at + (Math.max(w.start, p.from) - p.from) / p.speed, e: p.at + (Math.min(w.end, p.to) - p.from) / p.speed});
    });
  });
  return out;
}
function picked(){ T.markPicked(); T.markShot(); }

function pickPart(k){
  var se = (T.REC.sentences || [])[k]; if (!se || drag || $('tl').hidden) return;
  var mine = T.P().filter(function(p){ return p.words[0] >= se[0] && p.words[0] <= se[1]; }); if (!mine.length) return;
  if (!vid.paused) { try { vid.pause(); } catch (e) {} }
  letGo();
  SELW = ANCHOR = mine[0].words[0]; TLSEL = 'clip';
  MORE = mine.slice(1).map(function(p){ return p.words[0]; });
  seekReel(mine[0].at);
  renderTimeline(); picked();
  var last = mine[mine.length - 1], a = X(mine[0].at), b = X(last.at + last.dur), from = track.scrollLeft, wide = track.clientWidth;
  if (a < from + PAD || b > from + wide - PAD) track.scrollLeft = b - a > wide - PAD * 2 ? a - PAD : a - (wide - (b - a)) / 2;
}
T.pickPart = pickPart;

track.addEventListener('pointerdown', function(e){
  if (e.button !== 0 || drag || !T.ready()) return;
  var t = e.target;
  if (!t || !t.closest) return;
  var mclip = (PC || !e.ctrlKey) && !t.closest('.tl-x') ? t.closest('.tl-clip') : null;
  if (mclip && ((PC ? e.ctrlKey : e.metaKey) || e.shiftKey)) {
    e.preventDefault();
    pickMore(+mclip.getAttribute('data-w'), PC ? e.ctrlKey : e.metaKey, e.shiftKey);
    return;
  }
  if (e.ctrlKey) return;
  if (t.closest('.tl-x')) { e.preventDefault(); deleteSelected(); return; }
  var clip = t.closest('.tl-clip'), ph = t.closest('.tl-ph'), edge = t.closest('.tl-ph-h'), cedge = t.closest('.tl-clip-h');
  try { track.setPointerCapture(e.pointerId); } catch (err) {}
  if (cedge && clip) {
    drag = {cedge: cedge.getAttribute('data-cedge'), w0: +clip.getAttribute('data-w'), x: e.clientX, moved: false, id: e.pointerId};
    SELW = drag.w0; letGo();
    return;
  }
  if (edge && ph) {
    drag = {edge: edge.getAttribute('data-edge'), a: +ph.getAttribute('data-a'), x: e.clientX, moved: false, id: e.pointerId};
    T.SELSHOT = drag.a; T.markShot();
    return;
  }
  if (clip) { SELW = +clip.getAttribute('data-w'); TLSEL = 'clip'; }
  else if (ph) { SELW = null; TLSEL = 'photo'; }
  else { SELW = null; TLSEL = null; }
  letGo(); if (clip) ANCHOR = SELW;
  if (ph) {
    T.SELSHOT = +ph.getAttribute('data-a');
    var bar = document.querySelector('#script .seg[data-a="' + T.SELSHOT + '"]');
    if (bar) bar.scrollIntoView({block: 'nearest', behavior: 'smooth'});
  }
  drag = {x: e.clientX, moved: false, id: e.pointerId};
  seekReel(reelFromX(e.clientX));
  renderTimeline(); picked();
});
track.addEventListener('pointermove', function(e){
  var d = drag; if (!d) return;
  if (e.pointerType === 'mouse' && !(e.buttons & 1)) { endDrag(null, true); return; }
  if (Math.abs(e.clientX - d.x) > CLICK_PX) d.moved = true;
  var R = cl(reelFromX(e.clientX), 0, T.total()), box;
  if (d.cedge) { holdEdge(d, e.clientX); return; }
  if (d.edge) {
    var x = T.findShot(d.a), sp = x ? T.shotSpan(x) : null; box = document.querySelector('#tlPhotos .tl-ph[data-a="' + d.a + '"]');
    if (sp && box) {
      if (d.edge === 'a') { box.style.left = X(R) + 'px'; box.style.width = Math.max(10, (sp[1] - R) * PPS) + 'px'; }
      else box.style.width = Math.max(10, (R - sp[0]) * PPS) + 'px';
    }
  }
  seekReel(R);
});
function endDrag(e, cancel){
  var d = drag; drag = null; if (!d) return;
  try { track.releasePointerCapture(d.id); } catch (err) {}
  if (cancel === true) { edgeTip(null); renderTimeline(); return; }
  var R = reelFromX(e.clientX);
  if (d.cedge) { trimClip(d); return; }
  if (!d.edge) return;
  if (!d.moved) { renderTimeline(); return; }
  var x = T.findShot(d.a), kw = keptReel();
  if (!x || !kw.length) { renderTimeline(); return; }
  var at = function(w){ return d.edge === 'a' ? w.s : w.e; };
  var near = kw.reduce(function(best, w){ return Math.abs(at(w) - R) < Math.abs(at(best) - R) ? w : best; }, kw[0]);
  var a = d.edge === 'a' ? near.i : x.a, b = d.edge === 'b' ? near.i : x.b;
  if (a > b) { T.toast(W.no_words_left); renderTimeline(); return; }
  if (a === x.a && b === x.b) { renderTimeline(); return; }
  T.SELSHOT = a;
  T.save(function(){
    var c = T.findShot(d.a); if (!c) return null;
    var keep = {ns: c.ns, v: c.v, from: c.from, spot: c.spot, pos: c.pos, me: c.me};
    return {shots: T.shotsOut(T.setRange(T.SH.filter(function(y){ return y.a !== d.a; }), a, b, keep))};
  }).then(function(ok){ if (ok !== true) renderTimeline(); });
  T.toast(T.fill(W.photo_now_on, {words: T.wordsOf(a, b, 40)}));
}
track.addEventListener('pointerup', function(e){ endDrag(e, false); });
track.addEventListener('pointercancel', function(){ endDrag(null, true); });
document.addEventListener('contextmenu', function(){ endDrag(null, true); });
addEventListener('blur', function(){ endDrag(null, true); });
T.busy(function(){ return !!drag; });

function zoomTimeline(v, anchorX){
  var r = track.getBoundingClientRect();
  var ax = anchorX == null ? X(T.reelAt(vid.currentTime || 0)) - track.scrollLeft : anchorX - r.left;
  var R = (ax + track.scrollLeft - PAD) / PPS;
  $('tlScale').value = cl(v, 0, 100);
  renderTimeline();
  track.scrollLeft = X(R) - ax;
}
$('tlScale').addEventListener('input', function(){ zoomTimeline(+$('tlScale').value); });
$('tlIn').addEventListener('click', function(){ zoomTimeline(+$('tlScale').value + NUDGE); });
$('tlOut').addEventListener('click', function(){ zoomTimeline(+$('tlScale').value - NUDGE); });
track.addEventListener('wheel', function(e){
  if (e.ctrlKey || e.metaKey) { e.preventDefault(); zoomTimeline(+$('tlScale').value - e.deltaY * WHEEL, e.clientX); }
  else if (Math.abs(e.deltaY) > Math.abs(e.deltaX)) { e.preventDefault(); track.scrollLeft += e.deltaY; }
}, {passive: false});

$('tlSplit').addEventListener('click', function(){
  var t = vid.currentTime || 0, i = T.pieceAt(t), words = T.REC.words || [];
  if (i < 0) { T.toast(W.split_no_clip); return; }
  var p = T.P()[i];
  if (p.words.length < 2) { T.toast(W.split_one_word); return; }
  var best = null, bd = Infinity;
  for (var j = 1; j < p.words.length; j++) {
    var m = (words[p.words[j - 1]].end + words[p.words[j]].start) / 2, d = Math.abs(m - t);
    if (d < bd) { bd = d; best = p.words[j]; }
  }
  SELW = best; letGo();
  T.save(function(){
    var s = (T.REC.splits || []).slice();
    if (s.indexOf(best) < 0) s.push(best);
    return {splits: s};
  });
  T.toast(T.fill(W.split_before, {word: words[best].w}));
});
function saveCut(list, add){
  return T.save(function(){
    var s = T.cutSet();
    list.forEach(function(i){ if (add) s.add(i); else s['delete'](i); });
    return {cut: T.toRanges(s)};
  });
}
function edgeRoom(p, side){
  var ps = T.P(), k = ps.indexOf(p), words = T.REC.words || [], dur = +((T.REC.info || {}).dur) || Infinity;
  var f = words[p.words[0]], l = words[p.words[p.words.length - 1]], now = side === 'b' ? p.to : p.from, lo, hi;
  if (side === 'b') { lo = Math.max(p.from, f.start) + EDGE_LEAST; hi = Math.min(k + 1 < ps.length ? ps[k + 1].from : dur, l.end + EDGE_REACH); }
  else { lo = Math.max(k > 0 ? ps[k - 1].to : 0, f.start - EDGE_REACH); hi = Math.min(p.to, l.end) - EDGE_LEAST; }
  return {now: now, lo: Math.min(lo, now), hi: Math.max(hi, now)};
}
function edgeAt(d, p, cx){
  if (!d.room) d.room = edgeRoom(p, d.cedge);
  return cl(d.room.now + (cx - d.x) / PPS * p.speed, d.room.lo, d.room.hi);
}
function edgeTip(r, sec){
  var tip = $('tlTip'); if (!tip) return;
  if (!r) { tip.hidden = true; return; }
  tip.textContent = '';
  tip.appendChild(document.createTextNode((sec >= 0 ? '+' : '−') + Math.abs(sec).toFixed(2) + ' s'));
  tip.appendChild(el('small', '', sec > 0.02 ? W.tl_more : sec < -0.02 ? W.tl_trimmed : W.tl_as_was));
  tip.style.left = r.x + 'px'; tip.style.top = r.y + 'px'; tip.hidden = false;
}
function holdEdge(d, cx){
  var p = pieceOf(d.w0), box = document.querySelector('#tlClips .tl-clip[data-w="' + d.w0 + '"]');
  if (!p || !box) return;
  var t = edgeAt(d, p, cx), back = d.cedge === 'b' ? t - p.to : p.from - t;
  d.t = t; box.classList.add('held');
  var L = X(p.at), Wd = p.dur * PPS, px = back / p.speed * PPS;
  if (d.cedge === 'b') { box.style.left = L + 'px'; box.style.width = Math.max(4, Wd + px - 2) + 'px'; }
  else { box.style.left = (L - px) + 'px'; box.style.width = Math.max(4, Wd + px - 2) + 'px'; }
  var nw = box.querySelector('.tl-new'), gp = $('tlClips').querySelector('.tl-gap');
  if (back > 0) {
    if (!nw) { nw = el('i', 'tl-new'); box.appendChild(nw); }
    nw.style.width = px + 'px'; nw.style.left = d.cedge === 'a' ? '0' : ''; nw.style.right = d.cedge === 'b' ? '0' : '';
  } else if (nw) nw.remove();
  if (back < 0) {
    if (!gp) { gp = el('i', 'tl-gap'); $('tlClips').appendChild(gp); }
    gp.style.left = (d.cedge === 'b' ? L + Wd + px : L) + 'px'; gp.style.width = (-px) + 'px';
  } else if (gp) gp.remove();
  var words = T.REC.words || [];
  p.words.forEach(function(j){
    var sp = document.querySelector('#tlWords .tl-w[data-i="' + j + '"]'); if (!sp) return;
    var gone = d.cedge === 'b' ? words[j].start + EDGE_LEAST > t : words[j].end - EDGE_LEAST < t;
    sp.style.opacity = gone ? '0' : '';
  });
  var r = box.getBoundingClientRect();
  edgeTip({x: d.cedge === 'b' ? r.right : r.left, y: r.top - 8}, back);
  try { vid.currentTime = cl(d.cedge === 'b' ? t - 0.04 : t, 0, Math.max(0, (vid.duration || Infinity) - 0.05)); } catch (e) {}
  if (vid.paused) T.frame();
}
function trimClip(d){
  edgeTip(null);
  var p = pieceOf(d.w0);
  if (!d.moved || !p || d.t == null || !d.room || Math.abs(d.t - d.room.now) < EDGE_SAME) { renderTimeline(); return; }
  var words = T.REC.words || [], side = d.cedge, t = d.t;
  var gone = p.words.filter(function(j){ return side === 'b' ? words[j].start + EDGE_LEAST > t : words[j].end - EDGE_LEAST < t; });
  var kept = p.words.filter(function(j){ return gone.indexOf(j) < 0; });
  if (!kept.length) { renderTimeline(); return; }
  var old = side === 'b' ? p.words[p.words.length - 1] : p.words[0], on = side === 'b' ? kept[kept.length - 1] : kept[0];
  t = side === 'b' ? Math.min(t, words[on].end + EDGE_REACH) : Math.max(t, words[on].start - EDGE_REACH);
  t = Math.round(t * 1000) / 1000;
  var sec = side === 'b' ? t - p.to : p.from - t;
  if (side === 'a') SELW = on;
  flipSnap();
  T.save(function(){
    var es = (T.REC.edges || []).filter(function(x){ return !(x.side === side && (x.w === old || x.w === on)); });
    es.push({w: on, side: side, t: t});
    var out = {edges: es};
    if (gone.length) { var s = T.cutSet(); gone.forEach(function(i){ s.add(i); }); out.cut = T.toRanges(s); }
    return out;
  }).then(function(ok){ if (ok !== true) { FLIP = null; renderTimeline(); } });
  T.toast(T.fill(sec >= 0 ? W.edge_more : W.edge_trimmed, {s: Math.abs(sec).toFixed(2)}));
}
function flipSnap(){
  FLIP = {rev: T.rev, at: {}};
  document.querySelectorAll('#tlClips .tl-clip, #tlPhotos .tl-ph, #tlWords .tl-w').forEach(function(e){
    FLIP.at[flipKey(e)] = e.style.left;
  });
}
function flipKey(e){ return e.className.split(' ')[0] + ':' + (e.getAttribute('data-w') || e.getAttribute('data-a') || e.getAttribute('data-i')); }
function glide(){
  var f = FLIP; if (!f || f.rev === T.rev) return;
  FLIP = null;
  var moving = [];
  document.querySelectorAll('#tlClips .tl-clip, #tlPhotos .tl-ph, #tlWords .tl-w').forEach(function(e){
    var was = f.at[flipKey(e)];
    if (was == null || was === e.style.left) return;
    moving.push([e, e.style.left]); e.style.transition = 'none'; e.style.left = was;
  });
  if (!moving.length) return;
  void $('tlInner').offsetWidth;
  moving.forEach(function(m){ m[0].style.transition = 'left .28s ease'; m[0].style.left = m[1]; });
  setTimeout(function(){ moving.forEach(function(m){ m[0].style.transition = ''; }); }, 320);
}
function cutClip(){
  var p = selPiece(); if (!p) return;
  var list = p.words.slice();
  SELW = null;
  saveCut(list, true);
  T.toast(W.cut_clip);
}
function cutClips(mny){
  var list = [];
  mny.forEach(function(p){ list = list.concat(p.words); });
  SELW = null; letGo();
  saveCut(list, true);
  T.toast(T.fill(W.cut_clips, {n: mny.length}));
}
function deleteSelected(){
  if (TLSEL === 'photo') {
    var a = T.SELSHOT;
    if (!T.findShot(a)) return;
    T.SELSHOT = null; TLSEL = null;
    T.save(function(){ return T.findShot(a) ? {shots: T.shotsOut(T.SH.filter(function(y){ return y.a !== a; }))} : null; });
    T.toast(W.photo_deleted);
    renderTimeline(); picked();
  } else if (TLSEL === 'clip' || selPiece()) {
    var mny = many();
    if (mny) cutClips(mny); else cutClip();
    TLSEL = null;
    renderTimeline(); picked();
  }
}
$('tlCut').addEventListener('click', deleteSelected);
function speedClips(mny, v){
  var rs = mny.map(function(p){ return [p.words[0], p.words[p.words.length - 1]]; });
  T.save(function(){
    var s = T.REC.speeds || [];
    rs.forEach(function(r){ s = T.setRange(s, r[0], r[1], v === 1 ? null : {v: v}); });
    return {speeds: s.map(function(r){ return {a: r.a, b: r.b, v: r.v}; })};
  });
}
function inSlowZoom(r){ return T.ZL.some(function(q){ return q.kind === 'zoom' && q.a <= r.a && q.b >= r.b; }); }
function zoomClips(mny, kind){
  var runs = runsOf(mny);
  if (kind === 'zoom') runs = runs.filter(function(r){ return !inSlowZoom(r); });
  if (!runs.length) return;
  var joined = runs.filter(function(r){ return r.clips.length > 1; });
  T.save(function(){
    var z = T.ZL, now = kind === 'zoom' ? runs.filter(function(r){ return !inSlowZoom(r); }) : runs;
    if (!now.length) return null;
    now.forEach(function(r){
      z = T.setRange(z, r.a, r.b, kind === 'zoom' ? {kind: 'zoom'} : null);
      if (kind === 'punch') r.clips.forEach(function(c){ z = T.setRange(z, c[0], c[1], {kind: 'punch'}); });
    });
    return {zooms: z.map(T.zoomOut)};
  });
  if (kind === 'zoom' && joined.length)
    T.toast(runs.length === 1 ? T.fill(W.zoom_joined, {n: runs[0].clips.length}) : joined.length < runs.length ? W.zoom_some_joined : W.zoom_all_joined);
}
function speedClip(v){
  var mny = many(); if (mny) { speedClips(mny, v); return; }
  var p = selPiece(); if (!p) return;
  var a = p.words[0], b = p.words[p.words.length - 1];
  T.save(function(){
    return {speeds: T.setRange(T.REC.speeds || [], a, b, v === 1 ? null : {v: v}).map(function(r){ return {a: r.a, b: r.b, v: r.v}; })};
  });
}
function zoomClip(kind){
  var mny = many(); if (mny) { zoomClips(mny, kind); return; }
  var p = selPiece(); if (!p) return;
  var a = p.words[0], b = p.words[p.words.length - 1];
  T.save(function(){
    var was = T.zoomAt(a), put = kind ? {kind: kind} : null;
    if (put && was && was.kind === kind) { if (was.amount) put.amount = was.amount; if (was.pace) put.pace = was.pace; }
    return {zooms: T.setRange(T.ZL, a, b, put).map(T.zoomOut)};
  });
}
function zoomSet(field, v){
  var want = pickedZooms().map(function(z){ return z.a + ':' + z.b + ':' + z.kind; });
  if (!want.length) return;
  T.save(function(){
    var hit = false, out = T.ZL.map(function(z){
      var o = T.zoomOut(z);
      if (want.indexOf(z.a + ':' + z.b + ':' + z.kind) < 0) return o;
      if (field === 'amount' ? !Object.prototype.hasOwnProperty.call(ZS.amount[z.kind], v) : ZS.pace[z.kind].indexOf(v) < 0) return o;
      var was = JSON.stringify(o);
      delete o[field];
      if (v !== (field === 'amount' ? ZS.amountDefault : ZS.paceDefault[z.kind])) o[field] = v;
      o = T.zoomOut(o);
      if (JSON.stringify(o) !== was) hit = true;
      return o;
    });
    return hit ? {zooms: out} : null;
  });
}

document.addEventListener('keydown', function(e){
  var tg = e.target;
  if (tg && tg.closest && tg.closest('textarea,[contenteditable],select,input:not([type=checkbox]):not([type=range])')) return;
  if ($('editStep').hidden || (T.pickerOpen && T.pickerOpen())) return;
  var mod = e.metaKey || e.ctrlKey, k = String(e.key || '').toLowerCase();
  if (mod && !e.altKey && k === 'z') { e.preventDefault(); if (e.shiftKey) T.redo(); else T.undo(); }
  else if (mod && !e.altKey && k === 'y') { e.preventDefault(); T.redo(); }
  else if ((e.key === 'Delete' || e.key === 'Backspace') && !mod && TLSEL && !T.selectedWords()) { e.preventDefault(); deleteSelected(); }
  else if (e.key === 'Escape' && !mod && many() && !$('pmenu').classList.contains('open')) { SELW = null; TLSEL = null; letGo(); renderTimeline(); picked(); }
}, true);

var madeHere = false;
function box(lines, bad, project){
  var r = $('result'), s = el('div', 'step');
  if (bad) { var p = el('p', 'status bad', lines[0]); p.setAttribute('role', 'alert'); s.appendChild(p); }
  else {
    s.appendChild(el('h2', '', W.made_h2));
    lines.forEach(function(t){ s.appendChild(el('p', '', t)); });
    var say = el('p', 'say', ''); say.style.marginTop = '.6rem';
    T.rich(say, W.made_say, {project: project || W.made_project_fallback}); s.appendChild(say);
    var row = el('p', '', ''), b = el('button', 'btn main', W.open_capcut), sp = el('span', 'say sm', '');
    b.type = 'button'; b.id = 'openCC2'; sp.id = 'openCCsay';
    b.addEventListener('click', function(){ openCapCut(sp); });
    row.appendChild(b); row.appendChild(document.createTextNode(' ')); row.appendChild(sp); s.appendChild(row);
    madeHere = true; ccButton();
  }
  r.textContent = ''; r.appendChild(s);
  try { r.scrollIntoView({behavior: 'smooth'}); } catch (e) {}
}
function ccButton(){ $('openCC').hidden = !(T.REC.made || madeHere); }
function openCapCut(say){
  if (!T.loaded) return;
  var tell = function(line){ if (say) say.textContent = line; else T.toast(line); };
  T.post('/talking-capcut', {kit: T.KIT}).then(function(res){
    var j = res.j || {}, line = j.words || (j.ok ? W.capcut_opening_say : W.capcut_cant);
    if (!say && j.ok && line.indexOf(W.capcut_opening_say) === 0) line = W.capcut_opening_toast + line.slice(W.capcut_opening_say.length);
    tell(line);
  }, function(){ tell(W.cant_reach); });
}
$('openCC').addEventListener('click', function(){ openCapCut(null); });
function setMaking(on){
  T.makeReady = !on;
  $('makeBtn').textContent = on ? W.making : W.make;
  T.summary();
}
var watching = null, lost = 0;
function unseen(line){
  if (++lost < MAKE_LOST) return;
  lost = 0; making = null; setMaking(false);
  box([line], true);
}
function watch(){
  if (watching) return;
  watching = setInterval(function(){
    if (making == null || making === true) { if (making == null) { clearInterval(watching); watching = null; } return; }
    var id = making;
    T.ask('/talking-state?' + Q + '&only=make').then(function(res){
      if (making !== id) return;
      var m = res.j && res.j.ok !== false ? res.j.make : null;
      if (m && m.id) { lost = 0; showMake(m); }
      else unseen(res.j ? W.make_went_wrong : W.cant_reach);
    }, function(){ if (making === id) unseen(W.cant_reach); });
  }, MAKE_EVERY);
}
function showMake(m){
  if (!m || !m.id || making === true) return;
  var atWork = m.state === 'queued' || m.state === 'running';
  if (making == null) {
    if (atWork) {
      making = m.id; lost = 0;
      if ($('result').querySelector('.status.bad')) $('result').textContent = '';
      setMaking(true); watch();
    }
    return;
  }
  if (m.id !== making) {
    if (atWork) { making = m.id; lost = 0; return; }
    making = null; setMaking(false); return;
  }
  if (atWork) return;
  making = null; setMaking(false);
  if (m.state === 'done') {
    box((m.words || []).map(String), false, m.project);
    if (typeof window.putOnCalendar === 'function' && T.ST && T.ST.current) {
      try { window.putOnCalendar({kit: T.KIT, talk: T.ST.current, done: 'talking reel'}); } catch (e) {}
    }
  }
  else box([m.problem || W.make_went_wrong], true);
}
$('makeBtn').addEventListener('click', function(){
  if (making != null || !T.loaded) return;
  making = true; setMaking(true);
  var stop = function(line){ making = null; setMaking(false); box([line], true); };
  T.save(function(){ return null; }).then(function(){ return T.post('/talking-make', {kit: T.KIT}); }).then(function(res){
    var j = res.j || {};
    if (res.code === 200 && j.ok && j.job && j.job.id) { making = j.job.id; lost = 0; watch(); showMake(j.job); }
    else stop(j.words || W.make_went_wrong);
  }, function(){ stop(W.cant_reach); });
});
T.on('make', showMake);

T.on('frame', function(f){
  $('tlTime').textContent = fmt(f.R) + ' / ' + fmt(T.total());
  moveHead(f.R, f.playing);
});
T.on('shot', function(){
  each('#tlPhotos .tl-ph', function(e){ e.classList.toggle('on', +e.getAttribute('data-a') === T.SELSHOT); });
  var x = document.querySelector('#tlPhotos .tl-x');
  if (TLSEL === 'photo' && !drag && !(x && +x.parentNode.getAttribute('data-a') === T.SELSHOT)) renderTimeline(); else toolState();
});
var dockWas = 0;
T.on('apply', function(a){
  showMake(T.ST.make);
  ccButton();
  if (!a.ready) { if (drag) endDrag(null, true); SELW = null; TLSEL = null; letGo(); return; }
  if (a.changed || !$('tlClips').firstChild) {
    if (TLSEL === 'photo' && !T.findShot(T.SELSHOT)) TLSEL = null;
    if (drag && (drag.cedge || drag.edge)) toolState(); else renderTimeline();
    T.markPicked();
  } else toolState();
  var h = $('dock').offsetHeight;
  if (h !== dockWas) { dockWas = h; T.sizeDock(); if (vid.paused && T.frame) T.frame(); }
});
T.on('resize', function(){ closeMenu(false); if (T.ready() && !drag) renderTimeline(); });
T.on('photos', function(){ if (T.ready() && !drag) renderTimeline(); });

T.makeReady = true;
T.pickedWords = function(){
  var mny = many();
  if (mny) { var all = []; mny.forEach(function(q){ all = all.concat(q.words); }); return all; }
  var p = selPiece(); return p ? p.words : [];
};
T.renderTimeline = renderTimeline;
T.tl = function(){
  return {pps: PPS, selw: SELW, sel: TLSEL, drag: !!drag, making: making, more: MORE.slice(), menu: OPEN ? OPEN.id : null, menuUp: OPEN ? !!OPEN.up : null,
          picked: (TLSEL === 'clip' ? selPieces() : []).map(function(p){ return p.words[0]; })};
};
T.tlRuns = function(){ return runsOf(selPieces()); };
T.tlFmt = fmt; T.tlTick = fmtTick;
})();
"""
