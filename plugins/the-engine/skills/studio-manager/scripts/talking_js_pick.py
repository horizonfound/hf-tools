#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""

JS = r"""
(function(){
'use strict';
var T = window.Talk, W = T.W, $ = T.$, Q = T.Q;
var DONE = T.DATA.previewDone || ['ready'];
var PICK = null;
var VP = null;
var VIDS = [], looks = 0;

function el(tag, cls, text){ var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
function isOpen(id){ return $(id).classList.contains('open'); }
function over(a, b){ for (var k = 0; k < T.SH.length; k++) if (T.SH[k].a <= b && T.SH[k].b >= a) return T.SH[k]; return null; }
T.pickerOpen = function(){ return isOpen('pick') || isOpen('vpick') || !!(T.fixOpen && T.fixOpen()); };
T.photoPickOpen = function(){ return isOpen('pick'); };

function showable(p){ return p.have || !p.missing; }
function pickGrid(){
  var g = $('pickGrid'); g.textContent = '';
  T.PHOTOS.filter(showable).forEach(function(p){
    var d = el('button', 'pk'); d.type = 'button'; d.setAttribute('data-n', p.n);
    var i = el('img'); i.alt = T.fill(W.pick_alt, {n: p.n}); i.loading = 'lazy'; i.draggable = false;
    if (p.have) i.src = T.photoUrl(p.n, 's');
    d.appendChild(i); d.appendChild(el('b'));
    d.addEventListener('click', function(){
      if (!PICK) return;
      var k = PICK.ns.indexOf(p.n);
      if (k >= 0) PICK.ns.splice(k, 1); else PICK.ns.push(p.n);
      pickMarks();
    });
    g.appendChild(d);
  });
  PICK.drawn = photoMark();
  pickMarks();
}
function photoMark(){ return T.PHOTOS.map(function(p){ return p.n + ':' + p.v + ':' + (p.have ? 1 : 0); }).join(','); }
function known(){ var k = {}; T.PHOTOS.filter(showable).forEach(function(p){ k[p.n] = true; }); return k; }
function pickFresh(){
  if (!PICK || !isOpen('pick')) return;
  var same = T.PHOTOS.filter(showable).map(function(p){ return p.n; }).join(',') ===
             Array.prototype.map.call($('pickGrid').querySelectorAll('.pk'), function(d){ return d.getAttribute('data-n'); }).join(',');
  if (!same) {
    var k = T.PHOTOS.filter(showable).filter(function(p){ return !PICK.known[p.n]; }).length;
    pickGrid();
    PICK.known = known();
    if (k) $('addPhotosSay').textContent = k === 1 ? W.photo_in : T.fill(W.photos_in, {k: k});
    return;
  }
  Array.prototype.forEach.call($('pickGrid').querySelectorAll('.pk'), function(d){
    var n = +d.getAttribute('data-n'), p = T.byN[n], i = d.querySelector('img'), src = p && p.have ? T.photoUrl(n, 's') : null;
    if (src && i.getAttribute('src') !== src) i.src = src;
  });
  PICK.drawn = photoMark();
}
T.on('photos', pickFresh);
function pickMarks(){
  Array.prototype.forEach.call(document.querySelectorAll('#pickGrid .pk, #pickLibGrid .pk'), function(d){
    var id = d.getAttribute('data-lib'), k = PICK.ns.indexOf(id ? id : +d.getAttribute('data-n'));
    d.classList.toggle('on', k >= 0);
    d.setAttribute('aria-pressed', k >= 0 ? 'true' : 'false');
    d.querySelector('b').textContent = k >= 0 ? k + 1 : '';
  });
  var n = PICK.ns.length;
  $('pickCount').textContent = n > 1 ? T.fill(W.pick_count, {n: n}) : '';
  $('pickUse').disabled = !n;
  $('pickUse').textContent = n > 1 ? T.fill(W.pick_use_many, {n: n}) : W.pick_use;
}
var LIB = null, LIBASK = null;
function single(){ return document.body.dataset.single === '1'; }
function libData(){ if (LIB) return Promise.resolve(LIB); if (!LIBASK) LIBASK = fetch('/library-data', {cache: 'no-store'}).then(function(r){ return r.json(); }).then(function(j){ LIB = j && j.ok && !j.none ? j : {photos: [], clips: [], shoots: [], everyday: []}; return LIB; }).catch(function(){ LIBASK = null; return {photos: [], clips: [], shoots: [], everyday: []}; }); return LIBASK; }
function fold(t){ return String(t || '').normalize('NFKD').toLowerCase().replace(/[\u0300-\u036f]/g, '').replace(/[^\p{L}\p{N}]+/gu, ' '); }
function words(q){ var ev = (LIB && LIB.everyday) || []; return fold(q).split(' ').filter(function(w){ return w && ev.indexOf(w) < 0; }); }
function hits(it, ws){ var t = it.text || ''; return ws.every(function(w){ return t.indexOf(w) > -1 || (/^(laugh|smil|happy|grin|joy)/.test(w) && t.indexOf('smiling') > -1); }); }
function shootName(k){ var s = ((LIB && LIB.shoots) || []).filter(function(x){ return x.key === k; })[0]; return s ? s.name : ''; }
function libGrid(){
  var g = $('pickLibGrid'); if (!g || !LIB) return;
  var sel = $('pickShoot');
  if (!sel.options.length) { var o = el('option', '', W.lib_every); o.value = ''; sel.appendChild(o);
    LIB.shoots.forEach(function(s){ if (!LIB.photos.some(function(p){ return p.key === s.key; })) return; var op = el('option', '', s.name); op.value = s.key === '' ? '~own' : s.key; sel.appendChild(op); }); }
  var only = sel.value, ws = words($('pickQ').value);
  g.textContent = '';
  var list = LIB.photos.filter(function(p){ return (!only || p.key === (only === '~own' ? '' : only)) && hits(p, ws); }).slice(0, 300);
  if (!list.length) { g.appendChild(el('p', 'say sm', W.lib_none)); return; }
  list.forEach(function(p){
    var d = el('button', 'pk'); d.type = 'button'; d.setAttribute('data-lib', p.id); d.title = p.words || shootName(p.key);
    var i = el('img'); i.alt = p.words || ''; i.loading = 'lazy'; i.draggable = false; i.src = '/kit-photo?kit=' + encodeURIComponent(p.pk) + '&n=' + p.n + '&size=s';
    d.appendChild(i); d.appendChild(el('b'));
    d.addEventListener('click', function(){ if (!PICK) return; var k = PICK.ns.indexOf(p.id); if (k >= 0) PICK.ns.splice(k, 1); else PICK.ns.push(p.id); pickMarks(); });
    g.appendChild(d);
  });
  pickMarks();
}
if ($('pickQ')) { $('pickQ').addEventListener('input', libGrid); $('pickShoot').addEventListener('change', libGrid); }
function openPick(a, b, old){
  PICK = {a: a, b: b, old: old ? old.a : null, ns: old ? (old.ns || []).slice() : [], known: known()};
  $('pickHead').textContent = T.fill(W.pick_for, {words: T.wordsOf(a, b, 70)});
  $('addPhotosSay').textContent = '';
  pickGrid();
  $('pick').classList.add('open');
  if (single()) { $('pickLib').hidden = false; libData().then(function(){ if (PICK) libGrid(); }); }
  if (T.PHOTOS.some(function(p){ return !p.have && !p.missing; }))
    T.poll(true).then(pickFresh);
}
function closePick(){ $('pick').classList.remove('open'); PICK = null; }
$('pickUse').addEventListener('click', function(){
  var p = PICK;
  if (!p || !p.ns.length) return;
  var libIds = p.ns.filter(function(x){ return typeof x === 'string'; });
  if (libIds.length) {
    $('pickUse').disabled = true; $('addPhotosSay').textContent = W.lib_bringing;
    T.post('/talking-libadd', {kit: T.KIT, ids: libIds}).then(function(res){
      var j = res.j || {}; $('pickUse').disabled = false;
      if (!j.ok) { $('addPhotosSay').textContent = j.words || W.didnt_work; return; }
      p.ns = p.ns.map(function(x){ return typeof x === 'string' ? (j.photos || {})[x] : x; }).filter(function(x){ return x != null; });
      if (!p.ns.length) { $('addPhotosSay').textContent = W.didnt_work; return; }
      T.poll(true).then(function(){ PICK = p; $('pickUse').click(); });
    }, function(){ $('pickUse').disabled = false; $('addPhotosSay').textContent = W.cant_reach; });
    return;
  }
  closePick();
  T.SELSHOT = p.a;
  T.save(function(){
    var old = p.old != null ? T.findShot(p.old) : null;
    var near = old || over(p.a, p.b);
    var keep = old ? {spot: old.spot, pos: old.pos, me: old.me} : {spot: near ? near.spot : 'full', pos: null, me: near ? near.me : null};
    var base = old ? T.SH.filter(function(x){ return x !== old; }) : T.SH;
    return {shots: T.shotsOut(T.setRange(base, p.a, p.b, {ns: p.ns.slice(), v: null, from: 0, spot: keep.spot, pos: keep.pos, me: keep.me}))};
  });
});
$('pickClose').addEventListener('click', closePick);
$('pick').addEventListener('click', function(e){ if (e.target === $('pick')) closePick(); });
if (document.body.dataset.single && W.add_photos_title_single) $('addPhotos').title = W.add_photos_title_single;
$('addPhotos').addEventListener('click', function(){
  var say = $('addPhotosSay');
  if (document.body.dataset.single && window.open_new_kit_box) {
    window.open_new_kit_box({mode: 'add', kit: T.KIT, piece: 'talk', onDone: function(j){ say.textContent = (j && j.words) || ''; return false; }});
    return;
  }
  say.textContent = W.add_photos_opening;
  T.ask('/open?' + Q + '&sub=Photos').then(function(res){
    var j = res.j || {}, words = String(j.words || '');
    if (j.ok) say.textContent = W.add_photos_open + (words.indexOf(W.behind) >= 0 ? W.behind : '');
    else say.textContent = words.indexOf('plugged in') >= 0 ? W.add_photos_cant : W.cant_open;
  }, function(){ say.textContent = W.cant_reach; });
});

function mmss(t){ t = Math.max(0, +t || 0); var s = Math.floor(t % 60); return Math.floor(t / 60) + ':' + (s < 10 ? '0' : '') + s; }
function waiting(v){ return DONE.indexOf(v.preview) < 0; }
function vidBy(name){ for (var k = 0; k < VIDS.length; k++) if (VIDS[k].name === name) return VIDS[k]; return null; }
function strip0(v){ return v.strip && v.strip[0] ? '/reel-strip?' + Q + '&key=' + encodeURIComponent(v.key) + '&n=' + encodeURIComponent(v.strip[0].n) : null; }
function cssUrl(u){ return 'url("' + String(u).replace(/["'()\\\s]/g, function(ch){ return '%' + ('0' + ch.charCodeAt(0).toString(16)).slice(-2).toUpperCase(); }) + '")'; }
function loadVids(){
  var mine = ++looks;
  return T.ask('/reel-footage?' + Q + '&for=talking').then(function(res){
    if (mine !== looks || !res.j || !Array.isArray(res.j.videos)) return false;
    VIDS = res.j.videos; MOMS = Array.isArray(res.j.moments) ? res.j.moments : []; hasClips();
    var fresh = false;
    VIDS.forEach(function(v){ if (v.key && v.strip && v.strip[0] && T.STILLS[v.key] !== v.strip[0].n) { T.STILLS[v.key] = v.strip[0].n; fresh = true; } });
    if (fresh && VP) VP.stills = true;
    return true;
  }, function(){ return false; });
}
function stillAt(v, t){ var b = null; (v.strip || []).forEach(function(x){ if (!b || Math.abs(x.t - t) < Math.abs(b.t - t)) b = x; }); return b ? '/reel-strip?' + Q + '&key=' + encodeURIComponent(v.key) + '&n=' + encodeURIComponent(b.n) : ''; }
function paint(c, v){
  var ready = v.preview === 'ready' && !!v.key, line = c.querySelector('.cap'), im = c.querySelector('img');
  var say = ready ? '' : T.fill(waiting(v) ? W.vp_wait : v.preview === 'lowspace' ? W.vp_lowspace : W.vp_cant, {length: mmss(v.length)});
  c.classList.toggle('on', !!(VP && VP.v === v.name));
  if (c.disabled !== !ready) c.disabled = !ready;
  if (line.textContent !== say) line.textContent = say;
  var u = stillAt(v, (v.length || 0) * 0.4); if (u && c.dataset.still !== u) { c.dataset.still = u; im.src = u; }
}
function vpList(){
  var box = $('vpList'); box.textContent = '';
  $('vpSay').textContent = VP && VP.clips ? W.cl_say : W.vp_say;
  if (VP && VP.clips) { clipList(box); return; }
  if (!VIDS.length) { if (single()) return; var none = el('p', 'say sm'); T.rich(none, W.vp_none); box.appendChild(none); return; }
  VIDS.forEach(function(v){
    var c = el('button', 'vt'), pic = el('span', 'pic'), im = el('img'), ln = el('i', 'vtl'); c.type = 'button'; c.setAttribute('data-name', v.name); c.setAttribute('aria-label', v.name + ', ' + mmss(v.length)); im.alt = ''; im.draggable = false;
    pic.appendChild(im); pic.appendChild(el('span', 'len', mmss(v.length))); pic.appendChild(ln); c.appendChild(pic); c.appendChild(el('span', 'cap'));
    function f(e){ var r = pic.getBoundingClientRect(); return Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)); }
    c.onpointermove = function(e){ if (e.pointerType === 'touch' || c.disabled) return; var x = f(e), nv = vidBy(v.name) || v, u = stillAt(nv, x * nv.length); if (u && im.getAttribute('src') !== u) im.src = u; ln.style.left = x * 100 + '%'; };
    c.onpointerleave = function(){ if (c.dataset.still) im.src = c.dataset.still; };
    c.addEventListener('click', function(e){ var nv = vidBy(v.name) || v; cutter(nv, e.detail ? f(e) * nv.length : null, null); });
    paint(c, v); box.appendChild(c);
  });
}
function vpFresh(mayRedraw){
  if (VP && VP.clips) return;
  var cards = $('vpList').querySelectorAll('.vt');
  var same = cards.length === VIDS.length && VIDS.length > 0 && VIDS.every(function(v, k){ return cards[k].getAttribute('data-name') === v.name; });
  if (same) { VIDS.forEach(function(v, k){ paint(cards[k], v); }); return; }
  if (mayRedraw) vpList();
}
var MOMS = [], PLAY = null;
function vidByKey(k){ for (var i = 0; i < VIDS.length; i++) if (VIDS[i].key === k) return VIDS[i]; return null; }
function myClips(){ var a = MOMS.filter(function(m){ return m.key && vidByKey(m.key); }), y = a.filter(function(m){ return m.by === 'you'; }), n = a.filter(function(m){ return m.by !== 'you'; });
  return y.sort(function(p, q){ return (parseInt(q.id.slice(1), 10) || 0) - (parseInt(p.id.slice(1), 10) || 0); }).concat(n); }
function quiet(){ if (!PLAY) return; var p = PLAY; PLAY = null; p.v.pause(); p.v.removeAttribute('src'); p.v.load(); p.v.remove(); }
function clipList(box){
  myClips().forEach(function(m){
    var d = el('div', 'vt clip'), pic = el('span', 'pic'), im = el('img'), b = el('button', 'fa', W.cl_add), named = m.label && !/^Your pick at /.test(m.label); im.alt = ''; im.src = '/reel-moment-still?' + Q + '&id=' + encodeURIComponent(m.id); b.type = 'button'; d.setAttribute('data-mid', m.id);
    pic.appendChild(im); pic.appendChild(el('span', 'len', (m.end - m.start).toFixed(1) + ' s')); d.appendChild(pic); d.appendChild(b); d.appendChild(el('span', 'cap', named ? m.label : ''));
    b.onclick = function(e){ e.stopPropagation(); var v = vidByKey(m.key); if (v) use(v, m.start, m.end, true); };
    d.onclick = function(){ var mine = PLAY && PLAY.d === d, v; quiet(); if (mine) return; v = el('video'); v.muted = true; v.playsInline = true; v.src = '/reel-video?' + Q + '&key=' + encodeURIComponent(m.key); PLAY = {d: d, v: v};
      v.onloadedmetadata = function(){ v.currentTime = m.start; v.play().catch(function(){}); }; v.ontimeupdate = function(){ if (PLAY && PLAY.v === v && v.currentTime >= m.end) quiet(); }; pic.appendChild(v); };
    box.appendChild(d);
  });
  var p = el('p'), o = el('button', 'btn small', W.cl_video); o.type = 'button'; o.onclick = function(){ if (!VP) return; quiet(); VP.clips = false; heads(); vpList(); }; p.style.gridColumn = '1/-1'; p.appendChild(o); box.appendChild(p);
}
function wordR(j){ return T.reelAt(T.REC.words[j].start); }
function cover(a, b, secs, old){
  var ws = T.REC.words || [], cs = T.cutSet(), i = a, last, j, k, lim = ws.length, whole = 0;
  while (i < ws.length - 1 && cs.has(i)) i++;
  T.SH.forEach(function(x){ if ((!old || x.a !== old) && x.a > b && x.a < lim) lim = x.a; });
  if (i <= b && Math.abs(secs - wordsTake(a, b)) < 0.02) lim = Math.min(lim, b + 1);
  var r0 = wordR(i); last = i;
  for (j = i; j < lim; j++) { if (cs.has(j)) continue; for (k = j + 1; k < ws.length && cs.has(k); k++) ; var r1 = k < ws.length ? wordR(k) : T.reelAt(ws[j].end); if (j > i && r1 - r0 > secs + 0.15) break; last = j; whole = r1 - r0; }
  return {a: i, b: last, secs: whole};
}
function wordsTake(a, b){ var ws = T.REC.words || [], cs = T.cutSet(), i = a, k; while (i < b && cs.has(i)) i++; for (k = b + 1; k < ws.length && cs.has(k); k++) ; return Math.max(0.3, (k < ws.length ? wordR(k) : T.reelAt(ws[b].end)) - wordR(i)); }
function use(v, from, to, isClip){
  var p = VP; if (!p || !v || !v.key) return; var c = cover(p.a, p.b, to - from, p.old), sent = {key: v.key, name: v.name}; from = Math.round(from * 100) / 100;
  var had = MOMS.some(function(m){ return m.key === v.key && Math.abs(m.start - from) < 0.15 && Math.abs(m.end - to) < 0.15; });
  closeVPick(); T.SELSHOT = c.a;
  T.save(function(){
    var old = p.old != null ? T.findShot(p.old) : null, near = old || over(p.a, p.b), base = old ? T.SH.filter(function(x){ return x !== old; }) : T.SH;
    return {shots: T.shotsOut(T.setRange(base, c.a, c.b, {ns: [], v: sent, from: from, spot: near ? near.spot : 'full', pos: null, me: near ? near.me : null}))};
  }).then(function(ok){
    if (ok !== true) return; T.jumpToWord(c.a);
    if (isClip || had || single() || to - from < 1) { T.toast(W.cu_added1); return; }
    T.post('/reel-moment', {kit: T.KIT, do: 'add', video: v.key, start: from, seconds: Math.round((to - from) * 100) / 100, last: true}).then(function(res){ var j = res.j || {}; if (j.ok && j.moments) { MOMS = j.moments; hasClips(); } T.toast(j.ok ? W.cu_added : W.cu_added1); }, function(){ T.toast(W.cu_added1); });
  });
}
function hasClips(){ var on = myClips().length > 0; if ($('selClips')) $('selClips').hidden = !on; }
var CUT = null;
function noCut(){ if (CUT) { CUT.v.pause(); CUT.v.removeAttribute('src'); CUT.v.load(); } CUT = null; $('vpCut').hidden = true; $('vpCut').textContent = ''; }
function cutter(v, from, to){
  if (!VP || !v || v.preview !== 'ready' || !v.key || !v.length) return; noCut(); quiet(); VP.v = v.name; vpFresh(true);
  var len = +v.length, least = Math.min(0.5, len), a = from, b = to, cur = from || 0, want = null, Z = 1, ZM = Math.max(1, Math.min(40, len / 5)), box = $('vpCut'), take = wordsTake(VP.a, VP.b);
  var sh = el('div', 'show'), im = el('img'), ve = el('video'), sl = el('i', 'vtl'), hp = el('span', 'hintp'), side = el('div'), say = el('p'), fw = el('div', 'fw'), film = el('div', 'film'), pcs = el('div', 'pics'), fl = el('i', 'vtl'), key = el('div', 'key'), ln = el('div', 'cbtns'), out = el('p', 'plays');
  im.alt = ''; ve.muted = true; ve.playsInline = true; ve.preload = 'auto'; ve.src = '/reel-video?' + Q + '&key=' + encodeURIComponent(v.key); [im, ve, sl, hp].forEach(function(e){ sh.appendChild(e); }); hp.hidden = true; say.setAttribute('role', 'status');
  film.appendChild(pcs); film.appendChild(fl); fl.style.zIndex = 3; fw.appendChild(film);
  var ms = MOMS.filter(function(m){ return m.key === v.key; }), kq = el('span'); if (ms.length) { kq.appendChild(el('i')); kq.appendChild(document.createTextNode(W.cu_k)); } key.appendChild(kq);
  ms.forEach(function(m){ var w = el('i', 'was'); w.style.left = m.start / len * 100 + '%'; w.style.width = (m.end - m.start) / len * 100 + '%'; film.appendChild(w); });
  var zz = el('span', 'zz'), zo = el('button', '', '−'), zi = el('button', '', '+'); zo.type = zi.type = 'button'; zo.setAttribute('aria-label', W.zoom_out); zi.setAttribute('aria-label', W.zoom_in); zz.appendChild(zo); zz.appendChild(zi); if (len > 20) key.appendChild(zz); zo.onclick = function(){ zoom(Z / 2); }; zi.onclick = function(){ zoom(Z * 2); }; zo.disabled = true;
  function btn(t, c){ var q = el('button', 'btn' + (c || ''), t); q.type = 'button'; ln.appendChild(q); return q; }
  var add = btn(W.vp_use, ' main'), pl = btn(W.cu_play), mt = btn(W.cu_match), ov = btn(W.cu_over), sc = el('b'); add.id = 'vpUse'; mt.title = W.cu_match_t; ln.appendChild(sc);
  [say, fw, key, ln, out].forEach(function(e){ side.appendChild(e); }); box.textContent = ''; box.appendChild(sh); box.appendChild(side); box.hidden = false;
  CUT = {v: ve, now: function(){ return [a, b]; }, pick: pick}; pics(); draw(); seek(cur); box.scrollIntoView({block: 'nearest'});
  function pics(){ var n = Math.min(300, Math.max(6, Math.round((film.clientWidth || 560) / 46))), i; pcs.textContent = ''; for (i = 0; i < n; i++) { var g = el('img'); g.alt = ''; g.draggable = false; g.src = stillAt(v, (i + 0.5) / n * len); pcs.appendChild(g); } }
  function zoom(z){ Z = Math.max(1, Math.min(ZM, z)); film.style.width = Z * 100 + '%'; zo.disabled = Z <= 1; zi.disabled = Z >= ZM; pics(); fw.scrollLeft = (b != null ? (a + b) / 2 : a != null ? a : cur) / len * film.clientWidth - fw.clientWidth / 2; }
  function pick(at){ if (a == null || b != null) { a = at; b = null; } else { var lo = Math.min(a, at), hi = Math.max(a, at); if (hi - lo < least) { hi = Math.min(len, lo + least); lo = Math.max(0, hi - least); } a = lo; b = hi; } ve.pause(); draw(); seek(at); }
  function draw(){ var q = film.querySelector('.box'); if (q) q.remove(); if (a != null) { q = el('div', b == null ? 'box live' : 'box on'); if (b != null) { q.appendChild(el('div', 'gr l')); q.appendChild(el('div', 'gr r')); } film.appendChild(q); } size(); }
  function size(){ var q = film.querySelector('.box'), r = a == null ? null : b != null ? [a, b] : [Math.min(a, cur), Math.max(a, cur)]; if (q && r) { q.style.left = r[0] / len * 100 + '%'; q.style.width = (r[1] - r[0]) / len * 100 + '%'; }
    add.disabled = b == null; ov.disabled = mt.disabled = a == null; say.textContent = a == null ? W.cu_0 : b == null ? W.cu_1 : W.cu_2; hp.textContent = a != null && b == null ? W.cu_c1 : W.cu_c0; sc.textContent = r && r[1] - r[0] >= 0.05 ? T.fill(W.cu_secs, {s: (r[1] - r[0]).toFixed(1)}) : '';
    if (b != null) { var c = cover(VP.a, VP.b, b - a, VP.old); out.textContent = T.fill(W.cu_plays, {words: T.wordsOf(c.a, c.b, 90)}) + (b - a > c.secs + 1 ? ' ' + W.cu_more : ''); } else out.textContent = T.fill(W.cu_words, {s: take.toFixed(1), words: T.wordsOf(VP.a, VP.b, 60)}); playUi(); }
  function playUi(){ var t = ve.paused ? W.cu_play : a != null && b == null ? W.cu_end : W.cu_stop; if (pl.textContent !== t) pl.textContent = t; }
  function go(at){ try { ve.currentTime = Math.max(0, Math.min(len - 0.05, at)); } catch (e) {} }
  function lines(){ sl.style.left = fl.style.left = cur / len * 100 + '%'; if (a != null && b == null) size(); }
  function seek(at){ cur = Math.max(0, Math.min(len, at)); var u = stillAt(v, cur); if (u && im.getAttribute('src') !== u) im.src = u; lines(); if (ve.seeking) want = cur; else go(cur); }
  ve.onloadedmetadata = function(){ go(cur); }; ve.onseeked = function(){ if (want != null) { var w = want; want = null; go(w); } };
  ve.ontimeupdate = function(){ if (ve.paused) return; cur = ve.currentTime; lines(); if (b != null && cur >= b) { ve.pause(); seek(a); } }; ve.onplay = ve.onpause = playUi; ve.onended = function(){ if (a != null && b == null && len - a >= least) { b = len; draw(); } };
  pl.onclick = function(){ if (!ve.paused) { var at = ve.currentTime; ve.pause(); if (a != null && b == null) pick(at); return; } quiet(); go(a != null ? a : cur >= len - 0.2 ? 0 : cur); ve.play().catch(function(){}); };
  mt.onclick = function(){ if (a == null) return; ve.pause(); b = Math.min(len, a + take); draw(); seek(a); }; ov.onclick = function(){ ve.pause(); a = b = null; draw(); };
  add.onclick = function(){ if (b != null) use(v, a, b, false); };
  function at_(e, q){ var r = q.getBoundingClientRect(); return Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)) * len; }
  [sh, film].forEach(function(q){ q.addEventListener('pointermove', function(e){ if (e.buttons || e.pointerType === 'touch' || !ve.paused) return; if (q === sh) hp.hidden = false; seek(at_(e, q)); }); q.addEventListener('pointerleave', function(e){ hp.hidden = true; if (!e.buttons && a != null && ve.paused) seek(a); }); });
  sh.onclick = function(e){ pick(ve.paused ? at_(e, sh) : ve.currentTime); };
  film.onpointerdown = function(ev){
    if (ev.button) return; ev.preventDefault(); ve.pause(); if (!ev.target.closest('.box.on')) { pick(at_(ev, film)); return; }
    var how = ev.target.classList.contains('gr') ? ev.target.classList.contains('l') ? 'l' : 'r' : 'm', a0 = a, b0 = b, x0 = ev.clientX;
    function mv(e){ if (e.buttons === 0) { up(); return; } var d = (e.clientX - x0) / film.getBoundingClientRect().width * len; if (how === 'm') { a = Math.max(0, Math.min(len - (b0 - a0), a0 + d)); b = a + b0 - a0; } else if (how === 'l') a = Math.max(0, Math.min(b0 - least, a0 + d)); else b = Math.max(a0 + least, Math.min(len, b0 + d)); size(); seek(how === 'r' ? b : a); }
    function up(){ removeEventListener('pointermove', mv); removeEventListener('pointerup', up); removeEventListener('pointercancel', up); }
    addEventListener('pointermove', mv); addEventListener('pointerup', up); addEventListener('pointercancel', up);
  };
}
function vpLib(){
  var g = $('vpLibList'); if (!g || !LIB) return;
  var ws = words($('vpQ').value);
  g.textContent = '';
  var list = (LIB.clips || []).filter(function(c){ return hits(c, ws); }).slice(0, 120);
  if (!list.length) { g.appendChild(el('p', 'say sm', W.lib_none)); return; }
  list.forEach(function(c){
    var d = el('button', 'vcard'); d.type = 'button';
    var still = el('div', 'vs'); still.style.backgroundImage = cssUrl('/reel-vault-still?kit=' + encodeURIComponent(LIB.vault) + '&from=' + encodeURIComponent(c.key) + '&id=' + encodeURIComponent(c.cid));
    d.appendChild(still); d.appendChild(el('b', '', c.label)); d.appendChild(el('span', '', shootName(c.key) + ' · ' + mmss(c.len)));
    d.addEventListener('click', function(){
      if (!VP) return;
      var vp = VP; d.disabled = true; T.toast(W.lib_bringing);
      T.post('/talking-libadd', {kit: T.KIT, ids: [c.id]}).then(function(res){
        var j = res.j || {}, got = (j.clips || {})[c.id]; d.disabled = false;
        if (!j.ok || !got) { T.toast((j && j.words) || W.didnt_work); return; }
        closeVPick();
        T.save(function(){
          var old = vp.old != null ? T.findShot(vp.old) : null, near = old || over(vp.a, vp.b);
          var base = old ? T.SH.filter(function(x){ return x !== old; }) : T.SH;
          return {shots: T.shotsOut(T.setRange(base, vp.a, vp.b, {ns: [], v: {key: got.key, name: got.name}, from: got.from || 0, spot: near ? near.spot : 'full', pos: null, me: near ? near.me : null}))};
        });
      }, function(){ d.disabled = false; T.toast(W.cant_reach); });
    });
    g.appendChild(d);
  });
}
if ($('vpQ')) $('vpQ').addEventListener('input', vpLib);
function heads(){ $('vpHead').textContent = T.fill(VP.clips ? W.cl_for : W.vp_for, {words: T.wordsOf(VP.a, VP.b, 60)}); if ($('vpOpen')) $('vpOpen').parentNode.hidden = single() || VP.clips; }
function openVPick(a, b, old, clips){
  VP = {a: a, b: b, old: old ? old.a : null, v: old && old.v ? old.v.name : null, from: old ? old.from || 0 : 0, clips: !!clips};
  noCut(); quiet(); heads(); $('vpList').textContent = '';
  $('vpick').classList.add('open');
  var mine = VP;
  if (single()) { $('vpLib').hidden = false; libData().then(function(){ if (VP === mine) vpLib(); }); }
  return loadVids().then(function(){
    if (VP !== mine || !isOpen('vpick')) return;
    vpList();
    if (VP.v) { var v = vidBy(VP.v); if (v) cutter(v, VP.from, Math.min(v.length || 0, VP.from + wordsTake(a, b))); }
  });
}
function closeVPick(){
  noCut(); quiet();
  $('vpick').classList.remove('open');
  var fresh = VP && VP.stills;
  VP = null;
  if (fresh && T.ready() && !T.selectedWords() && T.SH.some(function(x){ return x.v; })) T.renderScript();
}
$('vpClose').addEventListener('click', closeVPick);
$('vpick').addEventListener('click', function(e){ if (e.target === $('vpick')) closeVPick(); });
$('vpOpen').addEventListener('click', function(){
  T.post('/reel-open', {kit: T.KIT, what: 'footage'}).then(function(res){
    var j = res.j || {};
    T.toast(j.ok ? W.footage_open + (String(j.words || '').indexOf(W.behind) >= 0 ? W.behind : '') : (j.words ? W.cant_open : W.didnt_work));
  }, function(){ T.toast(W.cant_reach); });
});
$('vpRefresh').addEventListener('click', function(){ var mine = VP; loadVids().then(function(){ if (VP === mine && isOpen('vpick')) vpList(); }); });
setTimeout(function first(){ if (VIDS.length) return; if (T.loaded && T.ready() && !isOpen('vpick')) loadVids(); else setTimeout(first, 1500); }, 1200);
T.vpTimer = setInterval(function(){
  if (!isOpen('vpick') || !VIDS.some(waiting)) return;
  var mine = VP;
  loadVids().then(function(got){ if (got && VP === mine && isOpen('vpick')) vpFresh(!CUT); });
}, T.DATA.footageEvery || 4000);

T.openPick = openPick; T.openVPick = openVPick; T.closePick = closePick; T.closeVPick = closeVPick;
T.vids = function(){ return VIDS; }; T.cutNow = function(){ return CUT; }; T.coverWords = cover;
})();
"""
