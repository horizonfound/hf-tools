#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""

JS = r"""
(function(){
'use strict';
var DATA = JSON.parse(document.getElementById('talkData').textContent);
var W = DATA.words, KIT = DATA.kit, Q = 'kit=' + encodeURIComponent(KIT);
var $ = function(id){ return document.getElementById(id); };
var PAGE = (Math.random().toString(36).slice(2, 12) + Date.now().toString(36)).replace(/[^a-z0-9]/g, '');
var T = window.Talk = {DATA: DATA, W: W, KIT: KIT, Q: Q, $: $, PAGE: PAGE, ST: {}, REC: {}, ZL: [], SH: [],
                       UNDO: [], REDO: [], faults: [], rev: null, mark: null, loaded: false, makeReady: false};
var heard = {}, busy = [];
T.on = function(what, fn){ (heard[what] = heard[what] || []).push(fn); };
T.emit = function(what, a){
  (heard[what] || []).forEach(function(fn){ try { fn(a); } catch (e) { console.error(e); T.faults.push(String(e && e.message || e)); } });
};
T.busy = function(fn){ busy.push(fn); };

function fill(t, o){ return String(t).replace(/\{(\w+)\}/g, function(m, k){ return o && o[k] != null ? o[k] : m; }); }
function rich(el, t, o){
  el.textContent = '';
  var cur = el;
  String(t).split(/(\{\w+\})/).forEach(function(p){
    if (p === '{b}') { cur = document.createElement('b'); el.appendChild(cur); }
    else if (p === '{eb}') cur = el;
    else if (p === '{br}') el.appendChild(document.createElement('br'));
    else if (p) { var m = /^\{(\w+)\}$/.exec(p); cur.appendChild(document.createTextNode(m && o && o[m[1]] != null ? String(o[m[1]]) : p)); }
  });
}
function toast(t){
  var e = $('toast'); e.textContent = t; e.classList.add('on');
  clearTimeout(toast.t); toast.t = setTimeout(function(){ e.classList.remove('on'); }, DATA.toastMs);
}
function copyText(t){
  var ok = false, was = document.activeElement;
  try {
    var ta = document.createElement('textarea');
    ta.value = t; ta.setAttribute('readonly', ''); ta.setAttribute('aria-hidden', 'true');
    ta.style.cssText = 'position:fixed;left:-9999px;top:0;width:1px;height:1px;min-height:0;opacity:0';
    document.body.appendChild(ta); ta.select(); ta.setSelectionRange(0, t.length);
    ok = !!t && document.execCommand('copy');
    document.body.removeChild(ta);
    if (was && was.focus && was !== document.body) was.focus();
  } catch (e) { ok = false; }
  if (ok) return Promise.resolve(true);
  if (t && navigator.clipboard && navigator.clipboard.writeText)
    return navigator.clipboard.writeText(t).then(function(){ return true; }, function(){ return false; });
  return Promise.resolve(false);
}
function copy(t){ T.lastCopied = t; return copyText(t).then(function(ok){ toast(ok ? W.copied : W.copy_failed); return ok; }); }
function answer(r){ return r.json().then(function(j){ return {code: r.status, j: j}; }, function(){ return {code: r.status, j: null}; }); }
function ask(path){ return fetch(path, {cache: 'no-store'}).then(answer); }
function post(path, body){
  return fetch(path, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)}).then(answer);
}

function P(){ return T.ST.pieces || []; }
function total(){ return P().reduce(function(a, p){ return Math.max(a, p.at + p.dur); }, 0); }
function secs(t){ return fill(W.secs, {t: Math.round(t * 10) / 10}); }
function pieceAt(t){ var ps = P(); for (var i = 0; i < ps.length; i++) if (t >= ps[i].from - 0.02 && t < ps[i].to) return i; return -1; }
function reelAt(t){
  var ps = P();
  for (var i = 0; i < ps.length; i++) { var p = ps[i]; if (t < p.from) return p.at; if (t < p.to) return p.at + (t - p.from) / p.speed; }
  return total();
}
function srcAt(R){
  var ps = P();
  for (var i = 0; i < ps.length; i++) if (R < ps[i].at + ps[i].dur) return ps[i].from + Math.max(0, R - ps[i].at) * ps[i].speed;
  var l = ps[ps.length - 1];
  return l ? l.to - 0.02 : 0;
}

function cutSet(){ var s = new Set(); (T.REC.cut || []).forEach(function(r){ for (var i = r[0]; i <= r[1]; i++) s.add(i); }); return s; }
function toRanges(set){
  var a = Array.from(set).sort(function(x, y){ return x - y; }), out = [];
  a.forEach(function(i){ if (out.length && out[out.length - 1][1] === i - 1) out[out.length - 1][1] = i; else out.push([i, i]); });
  return out;
}
function same(o, more){ var n = {}, k; for (k in o) n[k] = o[k]; for (k in (more || {})) n[k] = more[k]; return n; }
function setRange(list, a, b, extra){
  var out = [];
  list.forEach(function(r){
    if (r.b < a || r.a > b) { out.push(same(r)); return; }
    if (r.a < a) out.push(same(r, {b: a - 1}));
    if (r.b > b) out.push(same(r, {a: b + 1}));
  });
  if (extra) out.push(same(extra, {a: a, b: b}));
  return out.sort(function(x, y){ return x.a - y.a; });
}
function zoomAt(i){ for (var k = 0; k < T.ZL.length; k++) if (i >= T.ZL[k].a && i <= T.ZL[k].b) return T.ZL[k]; return null; }
function zoomOf(i){ var z = zoomAt(i); return z ? z.kind : ''; }
var ZS = DATA.zoom;
function has(o, k){ return !!o && typeof k === 'string' && Object.prototype.hasOwnProperty.call(o, k); }
function zoomOut(z){
  var o = {a: z.a, b: z.b, kind: z.kind};
  if (has(ZS.amount[z.kind], z.amount) && z.amount !== ZS.amountDefault) o.amount = z.amount;
  if ((ZS.pace[z.kind] || []).indexOf(z.pace) >= 0 && z.pace !== ZS.paceDefault[z.kind]) o.pace = z.pace;
  return o;
}
function zoomAmountName(z){ return has(ZS.amount[z.kind], z.amount) ? z.amount : ZS.amountDefault; }
function zoomPace(z){ return (ZS.pace[z.kind] || []).indexOf(z.pace) >= 0 ? z.pace : ZS.paceDefault[z.kind]; }
function zoomAmount(z){ return (ZS.amount[z.kind] || ZS.amount.zoom)[zoomAmountName(z)]; }
function ease(x){ x = Math.min(1, Math.max(0, x)); return x * x * (3 - 2 * x); }
function zoomMove(z, span){ var p = zoomPace(z); return p === 'instant' ? 0 : p === 'whole' ? span : Math.min(span, ZS.secs[p]); }
function zoomValue(z, t, span){
  var end = zoomAmount(z), mv = zoomMove(z, span);
  return mv <= 0 ? end : 1 + (end - 1) * ease(t / mv);
}
function speedOf(i){ var s = T.REC.speeds || []; for (var k = 0; k < s.length; k++) if (i >= s[k].a && i <= s[k].b) return s[k].v; return 1; }
function wordsOf(a, b, max){
  var cs = cutSet(), all = (T.REC.words || []).slice(a, b + 1), on = all.filter(function(w, i){ return !cs.has(a + i); });
  var t = (on.length ? on : all).map(function(w){ return w.w; }).join(' ').replace(/ '/g, "'");
  max = max || 60;
  return t.length > max ? t.slice(0, max) + '…' : t;
}
T.edState = function(){ var f = T.REC.full_edit; return (f && typeof f === 'object' && ['asked', 'cut', 'place', 'done'].indexOf(f.state) >= 0) ? f.state : null; };
T.edPending = function(){ var x = T.edState(); return x === 'asked' || x === 'cut' || x === 'place'; };
T.ready = function(){ return !!(T.REC.words && T.REC.words.length) && T.REC.status === 'ready' && !T.edPending(); };

function clone(x){ return JSON.parse(JSON.stringify(x)); }
function fixesNow(){ var o = {}; (T.REC.words || []).forEach(function(w, i){ if (w.w0 != null) o[i] = w.w; }); return o; }
function snap(){
  var r = T.REC;
  return clone({fixes: fixesNow(), cut: r.cut || [], edges: r.edges || [], splits: r.splits || [], speeds: r.speeds || [], zooms: T.ZL,
                shots: T.SH.map(function(x){ return {a: x.a, b: x.b, ns: x.ns || [], v: x.v || null, from: x.from || 0, spot: x.spot, pos: x.pos || null, me: x.me || null}; }),
                cap_pos: r.cap_pos || null, cap_size: r.cap_size || 1, captions: r.captions !== false});
}
var chain = Promise.resolve(), saving = 0, seq = 0;
function undoButtons(){ $('tlUndo').disabled = !T.UNDO.length; $('tlRedo').disabled = !T.REDO.length; }
function forget(){ T.UNDO = []; T.REDO = []; undoButtons(); }
function save(body, opt){
  opt = opt || {};
  if (!T.loaded) return Promise.resolve(false);
  saving++; seq++;
  var done = false, over = function(){ if (!done) { done = true; saving--; } };
  var run = function(){
    var before, sent, base = T.rev;
    try { before = opt.before || snap(); sent = typeof body === 'function' ? body() : body; }
    catch (e) { console.error(e); T.faults.push(String(e && e.message || e)); over(); return false; }
    if (!sent) { over(); return false; }
    return post('/talking-save', {kit: KIT, base: base, page: PAGE, saved: sent}).then(function(res){
      over();
      var j = res.j || {};
      if (res.code === 200 && j.ok && j.rec) {
        if (!opt.undo && !opt.quiet && j.rev !== base) { T.UNDO.push(before); if (T.UNDO.length > DATA.undoSteps) T.UNDO.shift(); T.REDO = []; }
        apply(j, 'save');
        return true;
      }
      var newer = j.why === 'newer' && j.state && j.state.ok && j.state.rec;
      if (newer) { forget(); apply(j.state, 'newer'); }
      toast(j.words || W.didnt_work);
      return newer ? 'newer' : false;
    }, function(){ over(); toast(W.cant_reach); return false; });
  };
  var fail = function(e){ over(); console.error(e); return false; };
  chain = chain.then(run, run).then(null, fail);
  return chain;
}
function own(fn){
  saving++; seq++;
  var done = false, over = function(){ if (!done) { done = true; saving--; } };
  var run = function(){
    var r;
    try { r = fn(); } catch (e) { over(); throw e; }
    return Promise.resolve(r).then(function(v){ over(); return v; }, function(e){ over(); throw e; });
  };
  var fail = function(e){ over(); console.error(e); return false; };
  chain = chain.then(run, run).then(null, fail);
  return chain;
}
function undo(){
  if (!T.UNDO.length) { toast(W.nothing_undo); return Promise.resolve(false); }
  var back, now;
  return save(function(){
    if (!T.UNDO.length) return null;
    back = T.UNDO[T.UNDO.length - 1]; now = snap();
    return back;
  }, {undo: true}).then(function(ok){
    if (ok === true && T.UNDO[T.UNDO.length - 1] === back) { T.UNDO.pop(); T.REDO.push(now); toast(W.undone); }
    undoButtons(); return ok === true;
  });
}
function redo(){
  if (!T.REDO.length) { toast(W.nothing_redo); return Promise.resolve(false); }
  var fwd, now;
  return save(function(){
    if (!T.REDO.length) return null;
    fwd = T.REDO[T.REDO.length - 1]; now = snap();
    return fwd;
  }, {undo: true}).then(function(ok){
    if (ok === true && T.REDO[T.REDO.length - 1] === fwd) { T.REDO.pop(); T.UNDO.push(now); toast(W.redone); }
    undoButtons(); return ok === true;
  });
}

function summary(){
  var ph = T.SH.reduce(function(a, x){ return a + (x.ns || []).length; }, 0), nv = T.SH.filter(function(x){ return x.v; }).length;
  var mv = T.ZL.length, fast = P().filter(function(p){ return p.speed !== 1; }).length;
  if (T.REC.words && T.REC.words.length)
    rich($('sum'), W.sum, {t: secs(total()),
      photos: fill(ph === 1 ? W.sum_photo : W.sum_photos, {n: ph}) + (nv ? fill(nv === 1 ? W.sum_video : W.sum_videos, {n: nv}) : ''),
      zooms: fill(mv === 1 ? W.sum_zoom : W.sum_zooms, {n: mv}) + (fast ? fill(W.sum_fast, {n: fast}) : '') + (T.REC.captions === false ? W.sum_caps_off : W.sum_caps_on)});
  else $('sum').textContent = W.sum_empty;
  $('makeBtn').disabled = !(P().length && T.makeReady);
}
function sizeDock(){
  var h = $('dock').offsetHeight;
  document.documentElement.style.setProperty('--dock', h + 'px');
  document.body.style.paddingBottom = (h + 24) + 'px';
}
addEventListener('resize', function(){ sizeDock(); T.emit('resize'); });

function apply(st, how){
  var moved = T.rev !== st.rev || T.mark !== st.mark;
  var outside = T.loaded && how !== 'save' && T.rev !== st.rev;
  T.ST = st; T.REC = st.rec || {}; T.rev = st.rev; T.mark = st.mark; T.ZL = st.zooms || []; T.SH = st.shots || [];
  if (T.reelsBar && st.versions) T.reelsBar.set(st.versions, st.current);
  if (outside) forget();
  T.loaded = true;
  var ready = T.ready();
  $('editStep').hidden = $('capStep').hidden = $('tl').hidden = !ready;
  $('dock').style.display = T.edPending() ? 'none' : '';
  sizeDock();
  if (!ready) {
    ['vid', 'bvid'].forEach(function(id){ var v = $(id); if (v && !v.paused) { try { v.pause(); } catch (e) {} } });
  }
  if (ready) {
    var src = '/talking-video?' + Q + '&v=' + encodeURIComponent((T.REC.video || '') + (T.REC.transcribed || ''));
    var vid = $('vid');
    if (vid.dataset.src !== src) { vid.dataset.src = src; vid.src = src; }
  }
  T.emit('apply', {changed: how !== 'poll' || moved, ready: ready, how: how, outside: outside});
  summary(); undoButtons();
  sizeDock();
}
function small(st){
  var was = T.ST.working, wasMake = JSON.stringify(T.ST.make || null);
  var stepMoved = typeof st.step === 'string' && T.REC && (T.REC.step || '') !== st.step;
  T.ST.working = st.working; T.ST.make = st.make;
  if (stepMoved) T.REC.step = st.step;
  if (was !== st.working || stepMoved) T.emit('apply', {changed: false, ready: T.ready(), how: 'poll', outside: false});
  if (wasMake !== JSON.stringify(st.make || null)) T.emit('make', st.make);
}
var asking = false, looks = 0;
function poll(force){
  if (asking && !force) return Promise.resolve();
  var mine = seq, look = ++looks;
  asking = true;
  var more = T.photoPickOpen && T.photoPickOpen() ? '&photos=1' : '';
  return ask('/talking-state?' + Q + (!force && T.loaded ? '&rev=' + T.rev + '&mark=' + encodeURIComponent(T.mark) : '') + more).then(function(res){
    if (look !== looks) return;
    asking = false;
    var st = res.j;
    if (mine !== seq || saving) return;
    if (!st || st.ok === false) { T.emit('trouble', (st && st.words) || W.cant_reach); return; }
    if (st.rec) apply(st, force ? 'load' : 'poll'); else small(st);
  }, function(){ if (look !== looks) return; asking = false; T.emit('trouble', W.cant_reach); });
}
function quiet(){
  if (document.hidden || !$('vid').paused) return false;
  if ($('vpick').classList.contains('open') || $('pmenu').classList.contains('open')) return false;
  if (T.fixOpen && T.fixOpen()) return false;
  for (var i = 0; i < busy.length; i++) if (busy[i]()) return false;
  return true;
}
$('tlUndo').addEventListener('click', undo);
$('tlRedo').addEventListener('click', redo);

T.fill = fill; T.rich = rich; T.toast = toast; T.copy = copy; T.ask = ask; T.post = post;
T.P = P; T.total = total; T.secs = secs; T.pieceAt = pieceAt; T.reelAt = reelAt; T.srcAt = srcAt;
T.cutSet = cutSet; T.toRanges = toRanges; T.setRange = setRange; T.zoomOf = zoomOf; T.speedOf = speedOf; T.wordsOf = wordsOf;
T.ZS = ZS; T.zoomAt = zoomAt; T.zoomOut = zoomOut; T.zoomAmountName = zoomAmountName; T.zoomPace = zoomPace; T.zoomAmount = zoomAmount;
T.ease = ease; T.zoomMove = zoomMove; T.zoomValue = zoomValue;
T.snap = snap; T.fixesNow = fixesNow; T.save = save; T.own = own; T.undo = undo; T.redo = redo; T.forget = forget; T.undoButtons = undoButtons;
T.summary = summary; T.sizeDock = sizeDock; T.apply = apply; T.poll = poll; T.quiet = quiet;
T.reelsBar = !window.ReelsBar || !$('reels') ? null : window.ReelsBar({
  words: W,
  flush: function(){ return chain.then(function(){ return true; }, function(){ return true; }); },
  post: function(b){ b.kit = KIT; return post('/talking-version', b); },
  reload: function(){ location.reload(); },
  renamed: function(j){ if (typeof j.rev === 'number') { T.rev = j.rev; T.ST.rev = j.rev; } T.ST.versions = j.versions; T.ST.current = j.current; }
});
T.start = function(){
  sizeDock();
  poll(true);
  T.timer = setInterval(function(){ if (quiet()) poll(false); }, DATA.lookEvery);
};
})();
"""
