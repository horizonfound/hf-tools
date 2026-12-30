#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""

JS = r"""
(function(){
'use strict';
var T = window.Talk, W = T.W, $ = T.$, Q = T.Q;
var SPOTS = [['full', W.spot_full], ['pip', W.spot_pip], ['circle', W.spot_circle], ['center', W.spot_center], ['corner', W.spot_corner]];
var SPOT_SHORT = {full: W.spot_full, pip: W.spot_short_pip, circle: W.spot_short_circle, center: W.spot_center, corner: W.spot_short_corner};
var MOVES = [['', W.move_none], ['punch', W.punch], ['zoom', W.slow_zoom]];
var CLICK_PX = 5;
var stale = false;
var gdrag = null;
var FIX = null;
T.SELSHOT = null; T.PHOTOS = []; T.byN = {}; T.STILLS = {};

function el(tag, cls, text){ var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
function each(sel, fn){ Array.prototype.forEach.call(document.querySelectorAll(sel), fn); }
function findShot(a){ for (var k = 0; k < T.SH.length; k++) if (T.SH[k].a === a) return T.SH[k]; return null; }
function shotOut(x){
  return {a: x.a, b: x.b, ns: x.v ? [] : (x.ns || []).slice(), v: x.v ? {key: x.v.key, name: x.v.name} : null,
          from: x.v ? (x.from || 0) : 0, spot: x.spot, pos: x.pos || null, me: x.me || null};
}
function shotsOut(list){ return list.map(shotOut); }
function photoUrl(n, size){ var p = T.byN[n]; return '/kit-photo?' + Q + '&n=' + n + '&size=' + (size || 's') + '&v=' + encodeURIComponent((p && p.v) || ''); }
function stillUrl(key){ var n = T.STILLS[key]; return n == null ? null : '/reel-strip?' + Q + '&key=' + encodeURIComponent(key) + '&n=' + encodeURIComponent(n); }
function picture(src){
  var i = el('img'); i.alt = ''; i.draggable = false;
  i.addEventListener('error', function(){ if (i.parentNode) i.parentNode.removeChild(i); });
  i.src = src;
  return i;
}
function thumbs(x, box, max){
  if (x.v) {
    var s = stillUrl(x.v.key);
    if (s) box.appendChild(picture(s));
    box.appendChild(el('em', '', '▶ ' + String(x.v.name || '').replace(/\.[^.]+$/, '')));
    return;
  }
  (x.ns || []).slice(0, max || 8).forEach(function(n){ if (T.byN[n] && T.byN[n].have) box.appendChild(picture(photoUrl(n, 's'))); });
  box.appendChild(el('em', '', SPOT_SHORT[x.spot] || ''));
}

function segFor(x, i, a, b){
  var st = i === x.a || i === a, en = i === x.b || i === b;
  var g = el('i', 'seg' + (st ? ' st' : '') + (en ? ' en' : '') + (x.v ? ' vid' : '') + (x.a === T.SELSHOT ? ' on' : ''));
  g.setAttribute('data-a', x.a);
  if (st) {
    var th = el('span', 'sthumbs'); thumbs(x, th, 8); g.appendChild(th);
    if (i === x.a) g.appendChild(el('b', 'sh l'));
  }
  if (i === x.b) g.appendChild(el('b', 'sh r'));
  return g;
}
function renderScript(){
  stale = false;
  var words = T.REC.words || [], cs = T.cutSet(), shotAt = {}, frag = document.createDocumentFragment();
  T.SH.forEach(function(x){ for (var i = x.a; i <= x.b; i++) shotAt[i] = x; });
  (T.REC.sentences || []).forEach(function(se, k){
    var a = se[0], b = se[1], all = true, has = false, i;
    for (i = a; i <= b; i++) if (!cs.has(i)) { all = false; break; }
    var over = T.ZL.filter(function(r){ return r.a <= b && r.b >= a; });
    var whole = over.length === 1 && over[0].a <= a && over[0].b >= b;
    var mv = !over.length ? '' : whole ? over[0].kind : 'part';
    var ws = el('div', 'words');
    for (i = a; i <= b; i++) {
      if (!words[i]) continue;
      var z = T.zoomOf(i), x = shotAt[i], sp = el('span'), fixd = words[i].w0 != null;
      sp.className = [cs.has(i) ? 'cut' : '', z === 'punch' || z === 'zoom' ? 'z-' + z : '', T.speedOf(i) !== 1 ? 'fast' : '',
                      fixd ? (words[i].w ? 'fixed' : 'gone') : ''].join(' ').trim();
      sp.setAttribute('data-i', i);
      if (fixd) sp.setAttribute('title', T.fill(W.fixed_title, {w0: words[i].w0}));
      if (x) { has = true; sp.appendChild(segFor(x, i, a, b)); }
      sp.appendChild(document.createTextNode(words[i].w || words[i].w0 || ''));
      if (ws.firstChild) ws.appendChild(document.createTextNode(' '));
      ws.appendChild(sp);
    }
    var sent = el('div', 'sent' + (all ? ' allcut' : '') + (has ? ' hasph' : ''));
    sent.setAttribute('data-k', k);
    sent.appendChild(ws);
    if (!all) {
      var tools = el('div', 'tools');
      tools.appendChild(el('span', 'lbl', W.move));
      MOVES.forEach(function(m){
        var c = el('button', 'chip' + (mv === m[0] ? ' on' : ''), m[1]);
        c.type = 'button'; c.setAttribute('data-move', m[0]); c.setAttribute('data-k', k);
        c.setAttribute('aria-pressed', mv === m[0] ? 'true' : 'false');
        tools.appendChild(c);
      });
      if (mv === 'part') tools.appendChild(el('span', '', W.move_part));
      sent.appendChild(tools);
    }
    frag.appendChild(sent);
  });
  var box = $('script');
  box.textContent = '';
  box.appendChild(frag);
  rects = null;
  markPicked();
}
function markPicked(){
  var on = T.pickedWords ? (T.pickedWords() || []) : [];
  each('#script .words span.picked', function(e){ e.classList.remove('picked'); });
  on.forEach(function(i){ var s = wordEl(i); if (s) s.classList.add('picked'); });
}
function markShot(){
  each('#script .seg', function(e){ e.classList.toggle('on', +e.getAttribute('data-a') === T.SELSHOT); });
  T.emit('shot', T.SELSHOT);
}
function wordEl(i){ return document.querySelector('#script .words span[data-i="' + (+i) + '"]'); }

function jumpToWord(i){
  var w = (T.REC.words || [])[i], vid = $('vid');
  if (!w) return;
  try { vid.currentTime = Math.max(0, w.start - 0.05); } catch (e) {}
  if (vid.paused && T.frame) T.frame();
}
if (!T.togglePlay) T.togglePlay = function(){
  var vid = $('vid'), ps = T.P();
  if (!vid.getAttribute('src')) return;
  if (!vid.paused) { vid.pause(); return; }
  if ($('cutMode').checked && ps.length && T.pieceAt(vid.currentTime) < 0) {
    var nx = ps.filter(function(p){ return p.from > vid.currentTime; })[0] || ps[0];
    try { vid.currentTime = nx.from; } catch (e) {}
  }
  var p = vid.play();
  if (p && p.then) p.then(null, function(){});
};

function selectedWords(){
  var sel = window.getSelection();
  if (!sel || !sel.rangeCount || sel.isCollapsed) return null;
  var box = $('script');
  if (!sel.containsNode(box, true)) return null;
  var spans = box.querySelectorAll('.words span[data-i]'), first = null, last = null;
  for (var k = 0; k < spans.length; k++) if (sel.containsNode(spans[k], true)) { if (first == null) first = +spans[k].getAttribute('data-i'); last = +spans[k].getAttribute('data-i'); }
  return first == null ? null : [first, last];
}
function placeBar(){
  var r = selectedWords(), bar = $('selBar');
  if (!r) {
    bar.style.display = 'none';
    if (stale && !FIX && T.ready()) renderScript();
    return;
  }
  var rect = window.getSelection().getRangeAt(0).getBoundingClientRect();
  bar.style.display = 'flex';
  var w = bar.offsetWidth, h = bar.offsetHeight, above = rect.top - 48;
  bar.style.left = Math.min(innerWidth - w - 8, Math.max(8, rect.left + rect.width / 2 - w / 2)) + 'px';
  bar.style.top = (above >= 8 ? above : Math.max(8, Math.min(innerHeight - h - 8, rect.bottom + 8))) + 'px';
}
document.addEventListener('selectionchange', placeBar);
addEventListener('scroll', function(){ if ($('selBar').style.display === 'flex') placeBar(); if (FIX) placeFix(null); }, true);
function doneSel(){ window.getSelection().removeAllRanges(); $('selBar').style.display = 'none'; }
function changeCut(add){
  var r = selectedWords(); if (!r) return;
  doneSel();
  T.save(function(){
    var s = T.cutSet();
    for (var i = r[0]; i <= r[1]; i++) { if (add) s.add(i); else s['delete'](i); }
    return {cut: T.toRanges(s)};
  });
}
function zoomsOut(list){ return list.map(T.zoomOut); }
function zoomWords(kind){
  var r = selectedWords(); if (!r) return;
  doneSel();
  T.save(function(){ return {zooms: zoomsOut(T.setRange(T.ZL, r[0], r[1], kind ? {kind: kind} : null))}; });
  T.toast(kind === 'punch' ? W.zoom_punch_toast : kind === 'zoom' ? W.zoom_slow_toast : W.zoom_none_toast);
}
function onBar(id, fn){ $(id).addEventListener('mousedown', function(e){ e.preventDefault(); fn(); }); }
onBar('selPhoto', function(){ var r = selectedWords(); if (!r) return; doneSel(); if (T.openPick) T.openPick(r[0], r[1]); });
onBar('selVideo', function(){ var r = selectedWords(); if (!r) return; doneSel(); if (T.openVPick) T.openVPick(r[0], r[1]); });
onBar('selCut', function(){ changeCut(true); });
onBar('selBack', function(){ changeCut(false); });
onBar('selPunch', function(){ zoomWords('punch'); });
onBar('selZoom', function(){ zoomWords('zoom'); });
onBar('selNoZoom', function(){ zoomWords(''); });
onBar('selFix', function(){ var r = selectedWords(); if (r) openFix(r[0], r[1], null); });

var letting = false;
$('script').addEventListener('pointerdown', function(e){ letting = !!FIX || !!selectedWords() || !!(e.target.closest && e.target.closest('.seg')); }, true);
$('script').addEventListener('click', function(e){
  var t = e.target;
  if (!t || !t.closest) return;
  var c = t.closest('[data-move]');
  if (c) {
    var k = +c.getAttribute('data-k'), kind = c.getAttribute('data-move');
    T.save(function(){
      var se = (T.REC.sentences || [])[k];
      return se ? {zooms: zoomsOut(T.setRange(T.ZL, se[0], se[1], kind ? {kind: kind} : null))} : null;
    });
    return;
  }
  var s = t.closest('span[data-i]'), part = t.closest('.sent');
  if (t.closest('.seg') || String(window.getSelection()).trim()) return;
  if (!s && part && !letting && T.pickPart) T.pickPart(+part.getAttribute('data-k'));
  if (!s) return;
  var v = $('vid');
  if (!v.paused) { try { v.pause(); } catch (err) {} }
  jumpToWord(+s.getAttribute('data-i'));
});
$('script').addEventListener('dblclick', function(e){
  var t = e.target, s = t && t.closest && t.closest('span[data-i]');
  if (!s || t.closest('.seg')) return;
  e.preventDefault();
  openFix(+s.getAttribute('data-i'), +s.getAttribute('data-i'), s);
});

function heardOf(w){ return w.w0 != null ? w.w0 : w.w; }
function openFix(a, b, anchor){
  var words = T.REC.words || [], i;
  if (!words[a] || !words[b]) return;
  try { if (!$('vid').paused) T.togglePlay(); } catch (e) {}
  FIX = {a: a, b: b};
  var typed = [], any = false;
  for (i = a; i <= b; i++) { typed.push(words[i].w || ''); if (words[i].w0 != null) any = true; }
  $('fixIn').value = typed.filter(Boolean).join(' ').replace(/ '/g, "'");
  $('fixBack').hidden = !any;
  $('fixBox').hidden = false;
  placeFix(anchor);
  if (!FIX) return;
  doneSel();
  $('fixIn').focus(); $('fixIn').select();
}
function placeFix(anchor){
  if (!FIX) return;
  var s = anchor || wordEl(FIX.a), box = $('fixBox');
  if (!s) { closeFix(); return; }
  var r = s.getBoundingClientRect();
  var f = $('script').getBoundingClientRect(), seeTop = Math.max(0, f.top), seeBottom = Math.min(innerHeight, f.bottom);
  if (!anchor && (r.bottom < seeTop || r.top > seeBottom)) { closeFix(); return; }
  var w = box.offsetWidth, h = box.offsetHeight, above = r.top - h - 8;
  box.style.left = Math.min(innerWidth - w - 8, Math.max(8, r.left + r.width / 2 - w / 2)) + 'px';
  box.style.top = (above >= 8 ? above : Math.max(8, Math.min(innerHeight - h - 8, r.bottom + 8))) + 'px';
}
function closeFix(){
  if (!FIX) return;
  FIX = null; $('fixBox').hidden = true;
  if (document.activeElement === $('fixIn')) $('fixIn').blur();
  if (stale && !selectedWords() && T.ready()) renderScript();
}
function doFix(back){
  if (!FIX) return;
  var a = FIX.a, b = FIX.b, n = b - a + 1, typed = null;
  if (!back) {
    typed = $('fixIn').value.trim().split(/\s+/).filter(Boolean);
    if (!typed.length) { T.toast(W.fix_empty); return; }
  }
  closeFix(); doneSel();
  T.save(function(){
    var words = T.REC.words || [], fx = T.fixesNow(), i;
    if (!words[a] || !words[b]) return null;
    for (i = a; i <= b; i++) {
      if (back) { delete fx[i]; continue; }
      var t = typed.length === n ? typed[i - a] : (i === a ? typed.join(' ') : '');
      if (t === heardOf(words[i])) delete fx[i]; else fx[i] = t;
    }
    return {fixes: fx};
  }).then(function(ok){ if (ok === true) T.toast(back ? W.fix_back_toast : W.fixed_toast); });
}
$('fixOk').addEventListener('click', function(){ doFix(false); });
$('fixBack').addEventListener('click', function(){ doFix(true); });
$('fixNo').addEventListener('click', function(){ closeFix(); });
$('fixIn').addEventListener('keydown', function(e){
  if (e.key === 'Enter') { e.preventDefault(); doFix(false); }
  else if (e.key === 'Escape') { e.stopPropagation(); closeFix(); }
});
document.addEventListener('mousedown', function(e){
  if (!FIX || !e.target.closest) return;
  if (!e.target.closest('#fixBox') && !e.target.closest('#selBar')) closeFix();
});
$('script').addEventListener('mouseover', function(e){
  var g = e.target.closest && e.target.closest('.seg'); if (!g) return;
  var a = g.getAttribute('data-a');
  each('#script .seg', function(x){ x.classList.toggle('hov', x.getAttribute('data-a') === a); });
});
$('script').addEventListener('mouseout', function(e){
  var g = e.target.closest && e.target.closest('.seg'); if (!g) return;
  var to = e.relatedTarget && e.relatedTarget.closest && e.relatedTarget.closest('.seg');
  if (to && to.getAttribute('data-a') === g.getAttribute('data-a')) return;
  each('#script .seg.hov', function(x){ x.classList.remove('hov'); });
});

var rects = null;
function readRects(){
  rects = {sx: window.scrollX, sy: window.scrollY, list: []};
  each('#script .words span[data-i]', function(e){ var r = e.getBoundingClientRect(); rects.list.push([+e.getAttribute('data-i'), r.left, r.right, r.top, r.bottom]); });
}
function nearestWord(cx, cy, side){
  if (!rects) readRects();
  var dx = window.scrollX - rects.sx, dy = window.scrollY - rects.sy, best = null, bd = Infinity;
  cx += dx; cy += dy;
  rects.list.forEach(function(r){
    var x = side === 'a' ? r[1] : side === 'b' ? r[2] : (r[1] + r[2]) / 2;
    var d = Math.abs(cx - x) + Math.max(0, r[3] - cy, cy - r[4]) * 3;
    if (d < bd) { bd = d; best = r[0]; }
  });
  return best;
}
function ghost(cur){
  each('#script .words span.ghost', function(s){ s.classList.remove('ghost'); });
  if (cur) for (var i = cur.a; i <= cur.b; i++) { var s = wordEl(i); if (s) s.classList.add('ghost'); }
}
$('script').addEventListener('pointerdown', function(e){
  var g = e.target.closest && e.target.closest('.seg');
  if (!g || e.button !== 0 || e.ctrlKey) return;
  e.preventDefault();
  var x = findShot(+g.getAttribute('data-a')); if (!x) return;
  if (selectedWords()) doneSel();
  var h = e.target.closest('.sh');
  rects = null;
  gdrag = {a: x.a, b: x.b, el: g, mode: h ? (h.classList.contains('l') ? 'a' : 'b') : 'move', anchor: nearestWord(e.clientX, e.clientY, 'mid'),
           sx: e.clientX, sy: e.clientY, moved: false, cur: {a: x.a, b: x.b}};
});
document.addEventListener('pointermove', function(e){
  var d = gdrag; if (!d) return;
  if (e.pointerType === 'mouse' && !(e.buttons & 1)) { dropDrag(null, true); return; }
  if (!d.moved && Math.abs(e.clientX - d.sx) + Math.abs(e.clientY - d.sy) > CLICK_PX) { d.moved = true; closeMenu(); }
  if (!d.moved) return;
  var n = (T.REC.words || []).length, w = nearestWord(e.clientX, e.clientY, d.mode);
  if (w == null) return;
  if (d.mode === 'a') d.cur = {a: Math.min(w, d.b), b: d.b};
  else if (d.mode === 'b') d.cur = {a: d.a, b: Math.max(w, d.a)};
  else { var len = d.b - d.a, a = Math.max(0, Math.min(n - 1 - len, d.a + w - d.anchor)); d.cur = {a: a, b: a + len}; }
  ghost(d.cur);
});
function dropDrag(e, cancel){
  var d = gdrag; gdrag = null; if (!d) return;
  ghost(null); rects = null;
  if (cancel === true || (e && e.type === 'pointercancel')) return;
  if (!d.moved) {
    var g = d.el.isConnected ? d.el : document.querySelector('#script .seg[data-a="' + d.a + '"]');
    if (g) openMenu(d.a, 0, g);
    return;
  }
  var a = d.cur.a, b = d.cur.b;
  if (a === d.a && b === d.b) return;
  T.SELSHOT = a;
  T.save(function(){
    var x = findShot(d.a); if (!x) return null;
    var keep = {ns: x.ns, v: x.v, from: x.from, spot: x.spot, pos: x.pos, me: x.me};
    return {shots: shotsOut(T.setRange(T.SH.filter(function(y){ return y.a !== d.a; }), a, b, keep))};
  });
  T.toast(T.fill(W.now_on, {words: T.wordsOf(a, b, 40)}));
}
document.addEventListener('pointerup', dropDrag);
document.addEventListener('pointercancel', dropDrag);
document.addEventListener('contextmenu', function(){ dropDrag(null, true); });
addEventListener('blur', function(){ dropDrag(null, true); });
T.busy(function(){ return !!gdrag; });

function button(cls, text, fn){ var b = el('button', cls, text); b.type = 'button'; b.addEventListener('click', fn); return b; }
function openMenu(a, j, anchor){
  var x = findShot(a); if (!x) return;
  T.SELSHOT = a; markShot();
  var m = $('pmenu'), r = anchor.getBoundingClientRect(), many = !x.v && (x.ns || []).length > 1;
  var swap = function(change){
    return function(){
      var c = findShot(a); if (!c) return null;
      return {shots: shotsOut(T.SH.map(function(y){ if (y !== c) return y; var n = change(y); n.a = y.a; n.b = y.b; return n; }))};
    };
  };
  var without = function(){ return {shots: shotsOut(T.SH.filter(function(y){ return y.a !== a; }))}; };
  m.textContent = '';
  m.appendChild(el('p', 'pm-w', T.fill(W.pm_words, {words: T.wordsOf(x.a, x.b, 70)})));
  var spots = el('div', 'pm-s');
  SPOTS.forEach(function(s){
    if (s[0] === 'circle') return;
    var on = x.spot === s[0] || (s[0] === 'pip' && x.spot === 'circle');
    var b = button('chip' + (on ? ' on' : ''), s[1], function(){
      closeMenu();
      T.save(swap(function(y){ return {ns: y.ns, v: y.v, from: y.from, spot: s[0], pos: null, me: (s[0] === 'circle') !== (y.spot === 'circle') ? null : y.me}; }));
    });
    b.setAttribute('data-mspot', s[0]);
    spots.appendChild(b);
  });
  m.appendChild(spots);
  if (x.spot === 'pip' || x.spot === 'circle') m.appendChild(boxSettings(a));
  var acts = el('div', 'pm-a');
  var ch = button('btn small', x.v ? W.change_video : many ? W.change_photos : W.change_photo, function(){
    closeMenu();
    var c = findShot(a); if (!c) return;
    if (c.v) { if (T.openVPick) T.openVPick(c.a, c.b, c); } else if (T.openPick) T.openPick(c.a, c.b, c);
  });
  ch.setAttribute('data-m', 'change'); acts.appendChild(ch);
  var rm = button('btn small', many ? W.remove_one : W.remove, function(){
    closeMenu();
    var c = findShot(a); if (!c) return;
    if (!c.v && (c.ns || []).length > 1)
      T.save(swap(function(y){ return {ns: y.ns.filter(function(_, k){ return k !== j; }), v: y.v, from: y.from, spot: y.spot, pos: y.pos, me: y.me}; }));
    else { T.SELSHOT = null; T.save(without); }
    T.toast(W.removed);
  });
  rm.setAttribute('data-m', 'remove'); acts.appendChild(rm);
  if (many) {
    var ra = button('btn small', T.fill(W.remove_all, {n: x.ns.length}), function(){
      closeMenu();
      if (!findShot(a)) return;
      T.SELSHOT = null; T.save(without); T.toast(W.removed_many);
    });
    ra.setAttribute('data-m', 'removeall'); acts.appendChild(ra);
  }
  if (x.pos || x.me) {
    var rs = button('btn small', W.put_back, function(){
      closeMenu();
      T.save(swap(function(y){ return {ns: y.ns, v: y.v, from: y.from, spot: y.spot, pos: null, me: null}; }));
    });
    rs.setAttribute('data-m', 'reset'); acts.appendChild(rs);
  }
  m.appendChild(acts);
  m.classList.add('open');
  var top = r.bottom + 8 + m.offsetHeight > innerHeight - $('dock').offsetHeight ? r.top - m.offsetHeight - 8 : r.bottom + 8;
  m.style.left = Math.max(8, Math.min(innerWidth - m.offsetWidth - 8, r.left)) + 'px';
  m.style.top = Math.max(8, top) + 'px';
}
function boxSettings(a){
  var box = el('div', 'pm-box'), lk = T.lookNow();
  box.appendChild(el('div', 'pm-bh', W.box_head));
  var shapes = el('div', 'pm-s');
  var saveLook = function(change){ return T.save(function(){ var l = T.REC.me_look || T.DATA.box.look; var n = {shape: l.shape, zoom: l.zoom, dx: l.dx, dy: l.dy}; if (l.me) n.me = l.me; change(n); return {me_look: n}; }); };
  [['sq', W.box_sq], ['tall', W.box_tall], ['circ', W.box_circ]].forEach(function(o){
    var b = button('chip' + (lk.shape === o[0] ? ' on' : ''), o[1], function(){
      [].forEach.call(shapes.children, function(c){ c.classList.toggle('on', c === b); });
      saveLook(function(n){
        if (n.me) { var sw = $('screen').clientWidth || 1, sh = $('screen').clientHeight || 1, A = T.DATA.box.aspect;
          var bot = n.me.y + n.me.w * (A[n.shape] || 1) * sw / sh / 2; n.me = {x: n.me.x, y: bot - n.me.w * (A[o[0]] || 1) * sw / sh / 2, w: n.me.w}; }
        n.shape = o[0];
      });
    });
    b.setAttribute('data-box', o[0]); shapes.appendChild(b);
  });
  box.appendChild(shapes);
  var row = el('label', 'pm-zoom'); row.appendChild(el('span', '', W.box_zoom));
  var z = el('input'); z.type = 'range'; z.min = Math.round(T.DATA.box.zoom[0] * 100); z.max = Math.round(T.DATA.box.zoom[1] * 100); z.value = Math.round((+lk.zoom || 1) * 100);
  z.addEventListener('input', function(){ var l = T.lookNow(); T.holdLook({shape: l.shape, zoom: z.value / 100, dx: l.dx, dy: l.dy, me: l.me}); });
  z.addEventListener('change', function(){ var v = z.value / 100; saveLook(function(n){ n.zoom = v; }).then(function(){ T.holdLook(null); }); });
  row.appendChild(z); box.appendChild(row);
  var pan = el('label', 'pm-ck'), ck = el('input'); ck.type = 'checkbox'; ck.checked = !!T.mePan;
  ck.addEventListener('change', function(){ T.mePan = ck.checked; $('screen').classList.toggle('mepan', ck.checked); });
  pan.appendChild(ck); pan.appendChild(document.createTextNode(' ' + W.box_pan)); box.appendChild(pan);
  box.appendChild(el('p', 'pm-tip', W.box_tip));
  var back = button('pm-link', W.box_reset, function(){
    T.save(function(){ return {me_look: null}; });
    closeMenu();
  });
  box.appendChild(back);
  return box;
}
function closeMenu(){ $('pmenu').classList.remove('open'); T.mePan = false; $('screen').classList.remove('mepan'); }
document.addEventListener('pointerdown', function(e){
  if (!$('pmenu').classList.contains('open') || !e.target.closest) return;
  if (!e.target.closest('#pmenu') && !e.target.closest('.seg') && !e.target.closest('#screen')) closeMenu();
});
document.addEventListener('keydown', function(e){ if (e.key === 'Escape') closeMenu(); });

function takePhotos(list){ T.PHOTOS = list; T.byN = {}; list.forEach(function(p){ T.byN[p.n] = p; }); }
function haveMark(){ return T.PHOTOS.map(function(p){ return p.n + ':' + p.v + ':' + (p.have ? 1 : 0); }).join(','); }
function wanting(){
  var open = $('pick').classList.contains('open');
  return T.PHOTOS.some(function(p){
    if (p.have || p.missing) return false;
    return open || T.SH.some(function(x){ return !x.v && (x.ns || []).indexOf(p.n) >= 0; });
  });
}
var copyLooks = 0, copyAsking = false;
function lookForCopies(){
  var held = !!selectedWords() || !!gdrag || !!FIX || $('pmenu').classList.contains('open');
  if (stale && !held && T.loaded && T.ready()) renderScript();
  if (held) return;
  if (copyAsking || !T.loaded || !T.ready() || document.hidden || !wanting() || copyLooks >= (T.DATA.copiesTries || 90)) return;
  copyAsking = true; copyLooks++;
  T.ask('/talking-state?' + Q).then(function(res){
    copyAsking = false;
    var st = res.j, was = haveMark();
    if (!st || !Array.isArray(st.photos)) return;
    takePhotos(st.photos);
    if (was === haveMark()) return;
    copyLooks = 0;
    if (selectedWords() || gdrag || FIX || $('pmenu').classList.contains('open')) stale = true;
    else if (T.ready()) renderScript();
    T.emit('photos');
  }, function(){ copyAsking = false; });
}
T.copiesTimer = setInterval(lookForCopies, T.DATA.copiesEvery || 4000);

T.on('apply', function(a){
  var st = T.ST, had = haveMark();
  if (Array.isArray(st.photos)) takePhotos(st.photos);
  if (had !== haveMark() && T.loaded) T.emit('photos');
  if (st.stills && typeof st.stills === 'object') { for (var k in st.stills) T.STILLS[k] = st.stills[k]; }
  if (!a.ready) { closeMenu(); closeFix(); $('selBar').style.display = 'none'; return; }
  if (T.SELSHOT != null && !findShot(T.SELSHOT)) T.SELSHOT = null;
  if (!a.changed && !stale) return;
  if (selectedWords() || FIX) { stale = true; return; }
  renderScript();
});

T.findShot = findShot; T.shotsOut = shotsOut; T.photoUrl = photoUrl; T.stillUrl = stillUrl; T.thumbs = thumbs; T.picture = picture;
T.renderScript = renderScript; T.markPicked = markPicked; T.markShot = markShot; T.jumpToWord = jumpToWord;
T.selectedWords = selectedWords; T.doneSel = doneSel; T.openMenu = openMenu; T.closeMenu = closeMenu;
T.spotShort = SPOT_SHORT; T.wordEl = wordEl; T.scriptStale = function(){ return stale; };
T.openFix = openFix; T.closeFix = closeFix; T.fixOpen = function(){ return !!FIX; };
})();
"""
