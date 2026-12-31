#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""

JS = r"""
(function(){
'use strict';
var T = window.Talk, W = T.W, $ = T.$, Q = T.Q;
var vid = $('vid'), bv = $('bvid'), sc = $('screen'), wrap = $('phFront'), img = wrap.querySelector('img'), capEl = $('cap');
var ME = {x: (50 + 1080 * 0.36 / 2) / 1080, y: (1920 - 60 - 1920 * 0.36 / 2) / 1920, w: 0.36};
var CAP = {x: 0.5, y: 0.71};
var MEC = {x: T.DATA.circle.x, y: T.DATA.circle.y, w: T.DATA.circle.w};
function isCirc(x){ return false; }
function isBox(x){ return !!x && (x.spot === 'pip' || x.spot === 'circle'); }
function crop(){ var c = T.ST.circle; return c && c.s > 0 ? c : T.DATA.circle.none; }
var BX = T.DATA.box;
function lookNow(){ return (held && held.look) || T.REC.me_look || BX.look; }
function boxCrop(){ var c = T.ST.box; return c && c.s > 0 ? c : T.DATA.circle.none; }
function boxAsp(lk){ return BX.aspect[(lk || lookNow()).shape] || 1; }
function boxRegion(lk, w, h){
  var c = boxCrop(), asp = boxAsp(lk), z = cl(+lk.zoom || 1, BX.zoom[0], BX.zoom[1]);
  var side = Math.min(c.s * w / z, w, h / asp), tall = side * asp;
  var cx = (c.x + (+lk.dx || 0)) * w, top = (c.y + (+lk.dy || 0)) * h - side / 2;
  var left = cl(cx - side / 2, 0, w - side); top = cl(top, 0, h - tall);
  return {x: left / w, y: top / h, w: side / w, h: tall / h};
}
T.lookNow = lookNow;
T.holdLook = function(lk){ held = lk ? {look: lk} : null; if (vid.paused) frame(); };
var SNAP_PX = 6;
var SIDE_PX = 3;
var CLICK_PX = 3, RESEEK = 0.35, CAP_SHARE = 0.035;
var pdrag = null;
var held = null;
var swallow = false;
var ticking = false;
var RETRY_MS = 4000, RETRY_MOST = 30000;
var bad = {};
var PRESSED_BY_SPACE = 'button,summary,input[type=checkbox],input[type=range]';

function ratio(p){ return p && p.w > 0 && p.h > 0 ? p.h / p.w : 1; }
function defPos(spot, w, h){
  if (spot === 'center') return {x: 0.5, y: 0.44, w: 0.704};
  var hf = 0.352 * 9 / 16 * ratio({w: w, h: h});
  return {x: 1 - 0.046 - 0.176, y: 0.073 + hf / 2, w: 0.352};
}
function cl(v, a, b){ return Math.min(b, Math.max(a, v)); }
function r4(v){ return Math.round(v * 10000) / 10000; }

function mediaOf(x, k){
  if (x.v) {
    if (x.v.gone || !x.v.key) return null;
    var w = +x.v.w || 0, h = +x.v.h || 0, vs = T.vids ? T.vids() : [];
    if (!(w > 0 && h > 0)) for (var i = 0; i < vs.length; i++) if (vs[i].key === x.v.key) { w = vs[i].w; h = vs[i].h; }
    if (!(w > 0 && h > 0) && bv.dataset.key === x.v.key && bv.videoWidth) { w = bv.videoWidth; h = bv.videoHeight; }
    return {video: true, key: x.v.key, w: w > 0 ? w : 1080, h: h > 0 ? h : 1920};
  }
  var n = (x.ns || [])[k || 0], p = T.byN[n];
  return p && !p.missing ? {n: n, w: p.w, h: p.h, have: !!p.have} : null;
}
function boxOf(x, p){ return (held && held.a === x.a && held.pos) || x.pos || defPos(x.spot, p.w, p.h); }
function meOf(x){
  if (isBox(x)) return (held && held.boxme) || lookNow().me || BX.def[lookNow().shape] || ME;
  return (held && held.a === x.a && held.me) || x.me || (isCirc(x) ? MEC : ME);
}
function capPos(){ return (held && held.cap_pos) || T.REC.cap_pos || CAP; }
function capSize(){ return (held && held.cap_size) || T.REC.cap_size || 1; }

function sentenceAt(t){
  var ws = T.REC.words || [], ss = T.REC.sentences || [];
  for (var k = 0; k < ss.length; k++) {
    var a = ws[ss[k][0]], b = ws[ss[k][1]];
    if (a && b && t >= a.start - 0.15 && t <= b.end + 0.3) return k;
  }
  return -1;
}
function shotSpan(x){
  var on = T.P().filter(function(p){ return p.words[0] >= x.a && p.words[0] <= x.b; });
  return on.length ? [on[0].at, on[on.length - 1].at + on[on.length - 1].dur] : null;
}
function shotAt(i){ for (var k = 0; k < T.SH.length; k++) if (i >= T.SH[k].a && i <= T.SH[k].b) return T.SH[k]; return null; }
function shotNow(){
  var t = vid.currentTime || 0, i = T.pieceAt(t), x;
  if (i >= 0) {
    x = shotAt(T.P()[i].words[0]);
    if (!x) return null;
    var n = (x.ns || []).length || 1, sp = shotSpan(x), R = T.reelAt(t);
    if (!sp) return {x: x, k: 0};
    return {x: x, k: Math.max(0, Math.min(n - 1, Math.floor((R - sp[0]) / ((sp[1] - sp[0]) / n))))};
  }
  var ws = T.REC.words || [];
  for (var j = 0; j < ws.length; j++) if (t >= ws[j].start - 0.1 && t <= ws[j].end + 0.3) { x = shotAt(j); return x ? {x: x, k: 0} : null; }
  return null;
}
function zoomSpan(k){
  var a = Infinity, b = -Infinity;
  T.P().forEach(function(p){ if (p.zoom === k) { a = Math.min(a, p.at); b = Math.max(b, p.at + p.dur); } });
  return [a, b];
}

function mark(sel, want, cls){
  Array.prototype.forEach.call(document.querySelectorAll(sel), function(e){ if (e !== want) e.classList.remove(cls); });
  if (want && !want.classList.contains(cls)) want.classList.add(cls);
}
function place(el, l, t, w, h){ el.style.left = l * 100 + '%'; el.style.top = t * 100 + '%'; el.style.width = w * 100 + '%'; el.style.height = h * 100 + '%'; }
function knob(id, cx, cy){ var e = $(id); e.style.display = 'block'; e.style.left = cx * 100 + '%'; e.style.top = cy * 100 + '%'; }
function isBad(u){ var b = bad[u]; return !!b && Date.now() < b.until; }
function failed(u){
  if (!u) return;
  var b = bad[u] || {n: 0};
  b.n++; b.until = Date.now() + Math.min(RETRY_MOST, RETRY_MS * Math.pow(2, b.n - 1)); bad[u] = b;
  setTimeout(function(){ if (T.ready() && vid.paused && !pdrag) frame(); }, b.until - Date.now() + 30);
}
function forgive(){ bad = {}; }
function picture(src){
  if (!src || isBad(src)) { img.style.display = 'none'; return false; }
  if (img.getAttribute('src') !== src || img.dataset.failed) { delete img.dataset.failed; img.src = src; }
  img.style.display = 'block';
  return true;
}
img.addEventListener('error', function(){
  failed(img.getAttribute('src') || '');
  img.dataset.failed = '1'; img.style.display = 'none';
  if (T.ready() && vid.paused) frame();
});
bv.addEventListener('error', function(){
  var u = bv.dataset.src;
  if (!u) return;
  failed(u);
  delete bv.dataset.src; delete bv.dataset.key;
  bv.removeAttribute('src');
  try { bv.load(); } catch (e) {}
  if (T.ready() && vid.paused) frame();
});
function quietVideo(){ if (!bv.paused) { try { bv.pause(); } catch (e) {} } }
var ARM_AHEAD = 4.0;
function preArm(R){
  var best = null, bs = 1e9;
  for (var k = 0; k < T.SH.length; k++) {
    var x = T.SH[k]; if (!x.v || x.v.gone || !x.v.key) continue;
    var sp = shotSpan(x); if (!sp || sp[0] <= R || sp[0] - R > ARM_AHEAD) continue;
    if (sp[0] < bs) { best = x; bs = sp[0]; }
  }
  if (!best) return;
  var url = '/reel-video?' + Q + '&key=' + encodeURIComponent(best.v.key);
  if (isBad(url)) return;
  if (bv.dataset.src !== url) { bv.dataset.src = url; bv.dataset.key = best.v.key; bv.preload = 'auto'; bv.src = url; }
  var want = best.from || 0;
  if (bv.readyState > 0 && Math.abs(bv.currentTime - want) > 0.08 && !bv.seeking) { quietVideo(); try { bv.currentTime = want; } catch (e) {} }
}

function frame(playing){
  if (!T.ready()) return;
  var t = vid.currentTime || 0, ps = T.P(), i = T.pieceAt(t), pc = i >= 0 ? ps[i] : null, R = T.reelAt(t);
  var ws = T.REC.words || [], wi = -1, j;
  for (j = 0; j < ws.length; j++) { if (t < ws[j].start) break; if (t <= ws[j].end + 0.05) wi = j; }
  var k = pc ? pc.sentence : sentenceAt(t);
  mark('#script .words span.speaking', wi >= 0 ? T.wordEl(wi) : null, 'speaking');
  var onWord = wi >= 0 ? T.wordEl(wi) : pc ? T.wordEl(pc.words[0]) : null;
  mark('#script .sent.now', onWord ? onWord.closest('.sent') : null, 'now');

  var cur = shotNow(), x = cur && cur.x, p = x ? mediaOf(x, cur.k) : null;
  sc.classList.remove('pip'); sc.classList.remove('circ');
  vid.style.clipPath = vid.style.webkitClipPath = '';
  wrap.style.display = 'none'; $('phKnob').style.display = 'none'; $('meKnob').style.display = 'none';
  wrap.classList.remove('movable'); vid.classList.remove('movable');
  vid.style.left = vid.style.top = vid.style.width = vid.style.height = '';
  if (!p) { bv.style.display = 'none'; preArm(R); }
  if (p) {
    var shown;
    if (p.video) {
      var url = '/reel-video?' + Q + '&key=' + encodeURIComponent(p.key);
      if (bv.dataset.src !== url && !isBad(url)) { bv.dataset.src = url; bv.dataset.key = p.key; bv.src = url; }
      var mine = bv.dataset.src === url, there = mine && bv.readyState >= 2;
      bv.style.display = there ? 'block' : 'none';
      shown = picture(there ? null : T.stillUrl(p.key)) || there;
      if (mine) {
        var sp = shotSpan(x), target = (x.from || 0) + Math.max(0, R - (sp ? sp[0] : R)), over = false;
        if (bv.duration > 0.1) { over = target >= bv.duration - 0.05; target = Math.min(target, bv.duration - 0.05); }
        var out = Math.abs(bv.currentTime - target) > RESEEK;
        if (bv.readyState > 0 && out) { try { bv.currentTime = target; } catch (e) {} }
        if (over || (bv.ended && !out)) quietVideo();
        else if (!vid.paused && bv.paused && bv.readyState > 0) { var pl = bv.play(); if (pl && pl.then) pl.then(null, function(){}); }
        if (vid.paused) quietVideo();
      } else quietVideo();
    } else {
      bv.style.display = 'none'; quietVideo();
      shown = picture(p.have ? T.photoUrl(p.n, 'l') : null);
      preArm(R);
    }
    if (shown) {
      wrap.style.display = 'block';
      if (x.spot === 'center' || x.spot === 'corner') {
        var bx = boxOf(x, p), hf = bx.w * 9 / 16 * ratio(p);
        place(wrap, bx.x - bx.w / 2, bx.y - hf / 2, bx.w, hf);
        wrap.classList.add('movable'); knob('phKnob', bx.x + bx.w / 2, bx.y + hf / 2);
      } else place(wrap, 0, 0, 1, 1);
    }
    if (isBox(x)) {
      var m = meOf(x), lk = lookNow(), asp = boxAsp(lk), sw0 = sc.clientWidth || 1, sh0 = sc.clientHeight || 1;
      var nw = vid.videoWidth > 0 ? vid.videoWidth : 1080, nh = vid.videoHeight > 0 ? vid.videoHeight : 1920;
      var rg = boxRegion(lk, nw, nh), bw = m.w * sw0, bh = bw * asp;
      var DW = bw / rg.w, DH = DW * nh / nw, bl = m.x * sw0 - bw / 2, bt = m.y * sh0 - bh / 2;
      sc.classList.add('pip'); sc.classList.add('circ'); vid.classList.add('movable');
      vid.style.left = (bl - rg.x * DW) + 'px'; vid.style.top = (bt - rg.y * DH) + 'px';
      vid.style.width = DW + 'px'; vid.style.height = DH + 'px';
      var il = rg.x * DW, it = rg.y * DH;
      vid.style.clipPath = vid.style.webkitClipPath = lk.shape === 'circ'
        ? 'circle(' + (bw / 2) + 'px at ' + (il + bw / 2) + 'px ' + (it + bh / 2) + 'px)'
        : 'inset(' + it + 'px ' + (DW - il - bw) + 'px ' + (DH - it - bh) + 'px ' + il + 'px round ' + Math.round(bw * 0.06) + 'px)';
      if (lk.shape === 'circ') knob('meKnob', m.x + m.w * 0.3536, (bt + bh / 2 + bh * 0.3536) / sh0);
      else knob('meKnob', m.x + m.w / 2, (bt + bh) / sh0);
    }
    if (isCirc(x)) {
      var mc = meOf(x), c = crop(), sw = sc.clientWidth || 1, sh = sc.clientHeight || 1;
      var va = vid.videoWidth > 0 && vid.videoHeight > 0 ? vid.videoHeight / vid.videoWidth : 16 / 9;
      var d = mc.w * sw, vw = d / c.s, vh = vw * va;
      sc.classList.add('pip'); sc.classList.add('circ'); vid.classList.add('movable');
      vid.style.left = (mc.x * sw - c.x * vw) + 'px'; vid.style.top = (mc.y * sh - c.y * vh) + 'px';
      vid.style.width = vw + 'px'; vid.style.height = vh + 'px';
      vid.style.clipPath = vid.style.webkitClipPath = 'circle(' + (d / 2) + 'px at ' + (c.x * vw) + 'px ' + (c.y * vh) + 'px)';
      knob('meKnob', mc.x + mc.w * 0.3536, mc.y + mc.w * 0.3536 * sw / sh);
    }
  } else quietVideo();

  var z = 1, zk = pc ? pc.zoom : null, zr = zk != null && T.ZL[zk] ? T.ZL[zk] : (pc ? null : T.zoomAt(wi));
  if (zr) {
    var zs = zk != null ? zoomSpan(zk) : [NaN, NaN];
    if (isFinite(zs[0])) z = T.zoomValue(zr, R - zs[0], Math.max(0.1, zs[1] - zs[0]));
    else z = zr.kind === 'punch' ? T.zoomAmount(zr) : r4(1 + (T.zoomAmount(zr) - 1) / 2);
  }
  vid.style.transform = sc.classList.contains('pip') ? '' : 'scale(' + z + ')';

  var c = null, caps = T.REC.captions !== false ? (T.ST.captions || []) : [];
  for (j = 0; j < caps.length; j++) if (R >= caps[j].start && R < caps[j].end) { c = caps[j]; break; }
  var text = c ? String(c.text) : '';
  if (capEl.textContent !== text) capEl.textContent = text;
  var cp = capPos();
  capEl.style.left = cp.x * 100 + '%'; capEl.style.top = cp.y * 100 + '%';
  capEl.style.fontSize = (sc.clientHeight * CAP_SHARE * capSize()) + 'px';
  if (text) {
    var r = capEl.getBoundingClientRect(), s0 = sc.getBoundingClientRect();
    if (s0.width && s0.height) knob('capKnob', (r.right - s0.left) / s0.width, (r.bottom - s0.top) / s0.height);
  } else $('capKnob').style.display = 'none';
  T.emit('frame', {t: t, R: R, playing: !!playing});
}

function nextPiece(t){ var ps = T.P(); for (var i = 0; i < ps.length; i++) if (ps[i].from > t) return ps[i]; return null; }
function togglePlay(){
  if (!vid.getAttribute('src') || !T.ready()) return;
  if (!vid.paused) { vid.pause(); return; }
  var ps = T.P();
  if ($('cutMode').checked && ps.length && T.pieceAt(vid.currentTime) < 0) {
    try { vid.currentTime = (nextPiece(vid.currentTime) || ps[0]).from; } catch (e) {}
  }
  var p = vid.play();
  if (p && p.then) p.then(null, function(){});
}
function step(){
  if (vid.paused) return;
  var t = vid.currentTime, ps = T.P();
  if ($('cutMode').checked && ps.length) {
    var i = T.pieceAt(t);
    if (i < 0) {
      var nx = nextPiece(t);
      try { if (nx) vid.currentTime = nx.from; else { vid.pause(); vid.currentTime = ps[0].from; } } catch (e) {}
    } else if (vid.playbackRate !== ps[i].speed) vid.playbackRate = ps[i].speed;
  } else if (vid.playbackRate !== 1) vid.playbackRate = 1;
}
function tick(){
  if (vid.paused) { ticking = false; return; }
  step(); frame(true);
  requestAnimationFrame(tick);
}
vid.addEventListener('play', function(){
  var b = $('tlPlay'); b.textContent = '❚❚'; b.setAttribute('aria-label', W.pause);
  if (!ticking) { ticking = true; requestAnimationFrame(tick); }
});
vid.addEventListener('pause', function(){
  var b = $('tlPlay'); b.textContent = '▶'; b.setAttribute('aria-label', W.play);
  vid.playbackRate = 1;
  frame();
});
vid.addEventListener('ended', function(){
  var ps = T.P();
  if ($('cutMode').checked && ps.length) { try { vid.currentTime = ps[0].from; } catch (e) {} }
});
vid.addEventListener('timeupdate', function(){ if (!vid.paused && document.hidden) step(); });
vid.addEventListener('seeked', function(){ if (vid.paused) frame(); });
vid.addEventListener('loadedmetadata', function(){ if (vid.paused) frame(); });
['loadedmetadata', 'loadeddata', 'seeked'].forEach(function(ev){ bv.addEventListener(ev, function(){ if (vid.paused) frame(); }); });
$('tlPlay').addEventListener('click', togglePlay);
sc.addEventListener('click', function(){
  if (swallow) { swallow = false; return; }
  togglePlay();
});
var VOL = 'talkVolume', loud = 1;
try { var vk = parseFloat(localStorage.getItem(VOL)); if (vk > 0 && vk <= 1) loud = vk; } catch (e) {}
vid.muted = false; vid.volume = loud;
function silent(){ return vid.muted || vid.volume === 0; }
function volPaint(){
  var off = silent(), b = $('volBtn'), name = off ? W.vol_on : W.vol_mute;
  $('vol').classList.toggle('off', off);
  b.title = name; b.setAttribute('aria-label', name);
  $('volRange').value = off ? 0 : Math.round(vid.volume * 100);
  $('volSay').hidden = !off || vid.paused;
}
function soundOn(){ vid.muted = false; vid.volume = loud; }
$('volBtn').addEventListener('click', function(){ if (silent()) soundOn(); else vid.muted = true; });
$('volSay').addEventListener('click', soundOn);
$('volRange').addEventListener('input', function(){ vid.muted = false; vid.volume = +$('volRange').value / 100; });
$('volRange').addEventListener('change', function(){
  if (silent()) return;
  loud = vid.volume;
  try { localStorage.setItem(VOL, String(loud)); } catch (e) {}
});
['volumechange', 'play', 'pause'].forEach(function(ev){ vid.addEventListener(ev, volPaint); });
$('vol').addEventListener('pointerdown', function(e){ e.stopPropagation(); swallow = true; });
$('vol').addEventListener('click', function(e){ e.stopPropagation(); });
volPaint();

var tabbed = false;
document.addEventListener('pointerdown', function(){ tabbed = false; }, true);
document.addEventListener('keydown', function(e){ if (e.key === 'Tab') tabbed = true; }, true);
function byKeys(el){
  try { return tabbed && !!el && el.matches(PRESSED_BY_SPACE); } catch (e) { return false; }
}
document.addEventListener('keydown', function(e){
  if (e.code !== 'Space' || e.metaKey || e.ctrlKey || e.altKey) return;
  var tg = e.target;
  if (tg && tg.closest && tg.closest('textarea,[contenteditable],select,input:not([type=checkbox]):not([type=range])')) return;
  if ($('editStep').hidden || (T.pickerOpen && T.pickerOpen())) return;
  if (byKeys(document.activeElement)) return;
  e.preventDefault();
  if (e.repeat || $('pmenu').classList.contains('open')) return;
  if (document.activeElement && document.activeElement !== document.body) document.activeElement.blur();
  togglePlay();
}, true);

sc.addEventListener('pointerdown', function(e){
  swallow = false;
  if (pdrag || e.button !== 0 || e.ctrlKey || !T.ready()) return;
  var t = e.target, kind = null;
  if (t.id === 'phKnob') kind = 'size';
  else if (t.id === 'meKnob') kind = 'mesize';
  else if (t.closest && t.closest('#phFront') && wrap.classList.contains('movable')) kind = 'move';
  else if (t === vid && sc.classList.contains('pip')) kind = 'memove';
  else if (t.id === 'cap') kind = 'cap';
  else if (t.id === 'capKnob') kind = 'capsize';
  if (!kind) return;
  var onShot = kind !== 'cap' && kind !== 'capsize', cur = onShot ? shotNow() : null, x = cur && cur.x, p = x ? mediaOf(x, cur.k) : null;
  if (onShot && !p) return;
  e.preventDefault();
  if (kind === 'memove' && T.mePan && isBox(x)) kind = 'mepan';
  var st = kind === 'mepan' ? lookNow() : kind === 'capsize' ? capSize() : kind === 'cap' ? capPos() : (kind === 'memove' || kind === 'mesize') ? meOf(x) : boxOf(x, p);
  if (kind === 'mepan') {
    var mb = meOf(x), nw2 = vid.videoWidth || 1080, nh2 = vid.videoHeight || 1920, rg2 = boxRegion(st, nw2, nh2), bw2 = mb.w * (sc.clientWidth || 1);
    st = {shape: st.shape, zoom: st.zoom, dx: +st.dx || 0, dy: +st.dy || 0, me: st.me, px: rg2.w / bw2, py: rg2.h / (bw2 * boxAsp(st))};
  }
  var boxme = (kind === 'memove' || kind === 'mesize') && isBox(x);
  pdrag = {boxme: boxme, kind: kind, a: onShot ? x.a : null, ratio: ratio(p), start: typeof st === 'number' ? st : kind === 'mepan' ? st : {x: st.x, y: st.y, w: st.w},
           sx: e.clientX, sy: e.clientY, r: sc.getBoundingClientRect(), moved: false, id: e.pointerId, live: null,
           cx: null, cy: null, alt: false, snap: false, side: false, circ: isCirc(x)};
  if (onShot) T.SELSHOT = x.a;
  try { sc.setPointerCapture(e.pointerId); } catch (err) {}
});
function centerLine(on){ $('cline').classList.toggle('on', !!on); }
sc.addEventListener('pointermove', function(e){
  var d = pdrag; if (!d) return;
  if (e.pointerType === 'mouse' && !(e.buttons & 1)) { endDrag(true); return; }
  d.cx = e.clientX; d.cy = e.clientY; d.alt = !!e.altKey;
  dragTo();
});
function altKey(e){
  var d = pdrag;
  if (!d || e.key !== 'Alt' || d.cx == null) return;
  d.alt = e.type === 'keydown';
  dragTo();
}
document.addEventListener('keydown', altKey, true);
document.addEventListener('keyup', altKey, true);
function dragTo(){
  var d = pdrag; if (!d) return;
  if (!d.moved && Math.abs(d.cx - d.sx) + Math.abs(d.cy - d.sy) > CLICK_PX) d.moved = true;
  if (!d.moved || !d.r.width || !d.r.height) return;
  var dx = (d.cx - d.sx) / d.r.width, dy = (d.cy - d.sy) / d.r.height, st = d.start, w, nx = st.x + dx, snap = false;
  if (Math.abs(d.cx - d.sx) > SIDE_PX) d.side = true;
  if ((d.kind === 'move' || d.kind === 'memove' || d.kind === 'cap') && !d.alt && (d.side || st.x === 0.5)
      && Math.abs(nx - 0.5) * d.r.width <= SNAP_PX + 0.01) { nx = 0.5; snap = true; }
  if (d.kind === 'mepan') {
    d.live = {shape: st.shape, zoom: st.zoom, dx: r4(cl(st.dx - (d.cx - d.sx) * st.px, -0.5, 0.5)), dy: r4(cl(st.dy - (d.cy - d.sy) * st.py, -0.5, 0.5))};
    if (st.me) d.live.me = st.me;
    snap = false;
  } else if (d.kind === 'move' || d.kind === 'memove') d.live = {x: r4(nx), y: r4(st.y + dy), w: st.w};
  else if (d.kind === 'size') {
    w = cl(st.w + dx, 0.1, 1.6);
    var r = 9 / 16 * d.ratio;
    d.live = {x: r4(st.x - st.w / 2 + w / 2), y: r4(st.y - st.w * r / 2 + w * r / 2), w: r4(w)};
  } else if (d.kind === 'mesize' && d.circ) {
    w = cl(st.w + dx, 0.12, 1);
    var sq = d.r.width / d.r.height;
    d.live = {x: r4(st.x - st.w / 2 + w / 2), y: r4(st.y - st.w * sq / 2 + w * sq / 2), w: r4(w)};
  } else if (d.kind === 'mesize') {
    w = cl(st.w + dx, 0.12, 1);
    var hr = boxAsp() * d.r.width / d.r.height;
    d.live = {x: r4(st.x - st.w / 2 + w / 2), y: r4(st.y - st.w * hr / 2 + w * hr / 2), w: r4(w)};
  } else if (d.kind === 'cap') d.live = {x: r4(cl(nx, 0.02, 0.98)), y: r4(cl(st.y + dy, 0.02, 0.98))};
  else if (d.kind === 'capsize') d.live = Math.round(cl(st * (1 + (dx + dy) * 3), 0.4, 3) * 100) / 100;
  held = d.boxme ? {boxme: d.live} : d.kind === 'mepan' ? {look: d.live} : d.kind === 'cap' ? {cap_pos: d.live} : d.kind === 'capsize' ? {cap_size: d.live}
       : (d.kind === 'move' || d.kind === 'size') ? {a: d.a, pos: d.live} : {a: d.a, me: d.live};
  d.snap = snap;
  centerLine(snap);
  frame();
}
function endDrag(cancel){
  var d = pdrag; pdrag = null;
  centerLine(false);
  if (!d) return;
  try { sc.releasePointerCapture(d.id); } catch (e) {}
  swallow = true;
  if (cancel === true) { held = null; frame(); return; }
  if (!d.moved || d.live == null) { held = null; if (d.a != null) T.markShot(); return; }
  var mine = held, key = (d.kind === 'move' || d.kind === 'size') ? 'pos' : 'me';
  T.save(function(){
    if (d.kind === 'mepan') return {me_look: d.live};
    if (d.boxme) { var l = lookNow(); return {me_look: {shape: l.shape, zoom: l.zoom, dx: l.dx, dy: l.dy, me: d.live}}; }
    if (d.kind === 'cap') return {cap_pos: d.live};
    if (d.kind === 'capsize') return {cap_size: d.live};
    var c = T.findShot(d.a); if (!c) return null;
    return {shots: T.shotsOut(T.SH.map(function(y){
      if (y !== c) return y;
      var n = {a: y.a, b: y.b, ns: y.ns, v: y.v, from: y.from, spot: y.spot, pos: y.pos, me: y.me};
      n[key] = d.live;
      return n;
    }))};
  }).then(function(){ if (held === mine) { held = null; if (vid.paused) frame(); } });
}
sc.addEventListener('pointerup', function(){ endDrag(false); });
sc.addEventListener('pointercancel', function(){ endDrag(true); });
document.addEventListener('contextmenu', function(){ endDrag(true); });
addEventListener('blur', function(){ endDrag(true); });
T.busy(function(){ return !!pdrag; });

try { $('guidesOn').checked = localStorage.getItem('talkGuides') === '1'; } catch (e) { $('guidesOn').checked = false; }
$('guides').hidden = !$('guidesOn').checked;
$('guidesOn').addEventListener('change', function(){
  $('guides').hidden = !$('guidesOn').checked;
  try { localStorage.setItem('talkGuides', $('guidesOn').checked ? '1' : '0'); } catch (e) {}
});
$('cutMode').checked = true;
$('cutMode').addEventListener('change', function(){ if (vid.paused) frame(); });

function capChips(){
  var on = T.REC.captions !== false;
  $('capOn').classList.toggle('on', on); $('capOn').setAttribute('aria-pressed', on ? 'true' : 'false');
  $('capOff').classList.toggle('on', !on); $('capOff').setAttribute('aria-pressed', on ? 'false' : 'true');
  $('capReset').hidden = !T.REC.cap_pos && !(T.REC.cap_size && T.REC.cap_size !== 1);
}
$('capOn').addEventListener('click', function(){ T.save({captions: true}); });
$('capOff').addEventListener('click', function(){ T.save({captions: false}); });
$('capReset').addEventListener('click', function(){ T.save({cap_pos: null, cap_size: 1}); });

T.on('apply', function(a){
  capChips();
  if (a.changed) forgive();
  if (!a.ready) { if (pdrag) endDrag(true); held = null; return; }
  if (vid.paused) frame();
});
T.on('resize', function(){ if (T.ready()) frame(); });
T.on('photos', function(){ forgive(); if (T.ready() && vid.paused) frame(); });
if (window.MutationObserver)
  new MutationObserver(function(){ if (T.ready() && vid.paused) frame(); }).observe($('script'), {childList: true});

if (window.MutationObserver)
  new MutationObserver(function(){
    if ($('vpick').classList.contains('open')) return;
    forgive();
    if (T.ready() && vid.paused) frame();
  }).observe($('vpick'), {attributes: true, attributeFilter: ['class']});

T.frame = frame; T.togglePlay = togglePlay; T.shotNow = shotNow; T.shotSpan = shotSpan; T.sentenceAt = sentenceAt;
T.zoomSpan = zoomSpan; T.mediaOf = mediaOf; T.defPos = defPos; T.ME = ME; T.CAP = CAP; T.MEC = MEC;
T.previewDrag = function(){ return pdrag; };
T.previewHeld = function(){ return held; };
T.previewBad = function(){ return Object.keys(bad).filter(isBad); };
})();
"""
