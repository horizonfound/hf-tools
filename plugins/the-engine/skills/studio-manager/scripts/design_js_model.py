#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""

DESIGN_MODEL_JS = r"""
(function(root){
  'use strict';
  var L0 = root && root.DESIGN_LIMITS ? root.DESIGN_LIMITS : null;
  var W = L0 && L0.w > 0 ? L0.w : 1080, H = L0 && L0.h > 0 ? L0.h : 1350;
  var KIND = L0 && L0.kind === 'stories' ? 'stories' : 'carousel';
  var RULES = {
    slides: [1, 20],
    frameMin: 60,
    onStrip: 40,
    zoom: [1, 25],
    zoomHand: 3,
    cropMin: 0.04,
    blocks: 80,
    idMax: 1000000,
    inset: 70,
    dup: 60,
    snapPx: 10,
    centerPx: 14,
    centerFlash: 1400,
    nudge: 5, nudgeBig: 50,
    undo: 60,
    seam: 20,
    wheel: 1.05,
    view: {min: 40, max: 480, step: 1.25, few: 140, start: [230, 460]}
  };
  if (L0 && L0.slides && L0.slides.length === 2) RULES.slides = [L0.slides[0], L0.slides[1]];
  function useLimits(l){
    if (!l) return;
    if (l.slides && l.slides.length === 2) RULES.slides = [l.slides[0], l.slides[1]];
    if (l.frame_min > 0) RULES.frameMin = l.frame_min;
    if (l.on_strip > 0) RULES.onStrip = l.on_strip;
    if (l.zoom && l.zoom.length === 2) RULES.zoom = [l.zoom[0], l.zoom[1]];
    if (l.blocks > 0) RULES.blocks = l.blocks;
  }

  function clamp(v, a, b){ return Math.max(a, Math.min(b, v)); }
  function r2(v){ return Math.round(v * 100) / 100; }
  function r3(v){ return Math.round(v * 1000) / 1000; }
  function r4(v){ return Math.round(v * 10000) / 10000; }
  function isText(b){ return !!b && b.type === 'text'; }
  function isLogo(b){ return !!b && b.type === 'logo'; }
  function isFrame(b){ return !!b && b.type !== 'text' && b.type !== 'logo'; }
  function isHole(b){ return isFrame(b) && b.n == null; }
  function typeOf(b){ return isText(b) ? 'text' : isLogo(b) ? 'logo' : 'photo'; }
  function same(a, b){ return a === b || JSON.stringify(a) === JSON.stringify(b); }
  function copy(v){ return JSON.parse(JSON.stringify(v)); }
  function indexOf(st, id){ for (var i = 0; i < st.blocks.length; i++) { if (st.blocks[i].id === id) return i; } return -1; }
  function find(st, id){ var i = indexOf(st, id); return i < 0 ? null : st.blocks[i]; }
  function merge(a, b){ var o = {}, k; for (k in a) o[k] = a[k]; for (k in b) o[k] = b[k]; return o; }
  function withBlocks(st, blocks, more){ var o = merge(st, more || {}); o.blocks = blocks; return o; }
  function tidy(state){
    var st = copy(state || {});
    if (!(st.slides >= 1)) st.slides = RULES.slides[0];
    if (typeof st.bg !== 'string') st.bg = '#ffffff';
    if (!Array.isArray(st.blocks)) st.blocks = [];
    st.blocks.forEach(function(b){
      if (isFrame(b)) { if (typeof b.ox !== 'number') b.ox = 0.5; if (typeof b.oy !== 'number') b.oy = 0.5; if (!(b.zoom >= 1)) b.zoom = 1; if (b.n === undefined) b.n = null; }
    });
    return st;
  }
  function patch(st, id, p){
    var i = indexOf(st, id);
    if (i < 0 || !p) return st;
    var nb = merge(st.blocks[i], p);
    if (same(nb, st.blocks[i])) return st;
    var blocks = st.blocks.slice();
    blocks[i] = nb;
    return withBlocks(st, blocks);
  }
  function nextId(st){
    var top = 0, used = {}, i;
    for (i = 0; i < st.blocks.length; i++) { used[st.blocks[i].id] = true; if (st.blocks[i].id > top) top = st.blocks[i].id; }
    if (top + 1 <= RULES.idMax) return top + 1;
    for (i = 1; i <= RULES.idMax; i++) { if (!used[i]) return i; }
    return 1;
  }

  function layoutImg(b, pw, ph){
    var zoom = b.zoom >= 1 ? b.zoom : 1, ox = typeof b.ox === 'number' ? b.ox : 0.5, oy = typeof b.oy === 'number' ? b.oy : 0.5;
    if (!(pw > 0 && ph > 0)) { pw = 1; ph = 1; }
    var c = Math.max(b.w / pw, b.h / ph) * zoom, iw = pw * c, ih = ph * c;
    return {iw: iw, ih: ih, left: (b.w - iw) * ox, top: (b.h - ih) * oy};
  }
  function pan(b0, dx, dy, pw, ph){
    var L = layoutImg(b0, pw, ph);
    var ox = typeof b0.ox === 'number' ? b0.ox : 0.5, oy = typeof b0.oy === 'number' ? b0.oy : 0.5;
    if (L.iw > b0.w + 1) ox = clamp(ox - dx / (L.iw - b0.w), 0, 1);
    if (L.ih > b0.h + 1) oy = clamp(oy - dy / (L.ih - b0.h), 0, 1);
    return {ox: r4(ox), oy: r4(oy)};
  }
  function zoomTo(v){ return r3(clamp(Number(v) || 1, RULES.zoom[0], RULES.zoom[1])); }
  function zoomBy(zoom, deltaY){
    zoom = zoom >= 1 ? zoom : 1;
    var top = Math.min(RULES.zoom[1], Math.max(RULES.zoomHand, zoom));
    return r3(clamp(zoom * (deltaY < 0 ? RULES.wheel : 1 / RULES.wheel), RULES.zoom[0], top));
  }

  function cropFromBlock(b, pw, ph){
    var L = layoutImg(b, pw, ph), w = Math.min(1, b.w / L.iw), h = Math.min(1, b.h / L.ih);
    return {x: r4(clamp(-L.left / L.iw, 0, 1 - w)), y: r4(clamp(-L.top / L.ih, 0, 1 - h)), w: r4(w), h: r4(h)};
  }
  function cropK(ar, pw, ph){ return ar * ph / pw; }
  function fitLocked(k, cx, cy, w){
    var h = w / k;
    if (h > 1) { h = 1; w = k; }
    if (w > 1) { w = 1; h = 1 / k; }
    return {w: r4(w), h: r4(h), x: r4(clamp(cx - w / 2, 0, 1 - w)), y: r4(clamp(cy - h / 2, 0, 1 - h))};
  }
  function cropMove(o, dx, dy){
    return {x: r4(clamp(o.x + dx, 0, 1 - o.w)), y: r4(clamp(o.y + dy, 0, 1 - o.h)), w: o.w, h: o.h};
  }
  function cropResize(o, handle, dx, dy, k){
    var MIN = RULES.cropMin, l = o.x, t = o.y, r = o.x + o.w, btm = o.y + o.h, hw = handle.indexOf('w') >= 0, he = handle.indexOf('e') >= 0, hn = handle.indexOf('n') >= 0, hs = handle.indexOf('s') >= 0;
    if (hw) l = Math.min(r - MIN, Math.max(0, o.x + dx));
    if (he) r = Math.max(l + MIN, Math.min(1, r + dx));
    if (hn) t = Math.min(btm - MIN, Math.max(0, o.y + dy));
    if (hs) btm = Math.max(t + MIN, Math.min(1, btm + dy));
    if (k > 0) {
      var w = r - l, h = btm - t;
      if (w / h > k) w = h * k; else h = w / k;
      var ax = hw ? o.x + o.w : o.x, ay = hn ? o.y + o.h : o.y;
      var maxW = hw ? ax : 1 - ax, maxH = hn ? ay : 1 - ay;
      if (w > maxW) { w = maxW; h = w / k; }
      if (h > maxH) { h = maxH; w = h * k; }
      return {x: r4(hw ? ax - w : ax), y: r4(hn ? ay - h : ay), w: r4(w), h: r4(h)};
    }
    return {x: r4(l), y: r4(t), w: r4(r - l), h: r4(btm - t)};
  }
  function cropApply(b, CR, pw, ph, slides, locked){
    var x = b.x, y = b.y, w = b.w, h = b.h;
    if (!locked) {
      var ar = (CR.w * pw) / (CR.h * ph);
      if (ar < w / h) { var nw = h * ar; x += (w - nw) / 2; w = nw; }
      else { var nh = w / ar; y += (h - nh) / 2; h = nh; }
    }
    var fr = fitFrame({x: x, y: y, w: w, h: h}, w, h, slides);
    var c = fr.w / (CR.w * pw), cover = Math.max(fr.w / pw, fr.h / ph);
    var zoom = zoomTo(c / cover), L = layoutImg(merge(fr, {zoom: zoom}), pw, ph);
    var vw = fr.w / L.iw, vh = fr.h / L.ih;
    var ox = vw < 0.999 ? clamp(CR.x / (1 - vw), 0, 1) : 0.5, oy = vh < 0.999 ? clamp(CR.y / (1 - vh), 0, 1) : 0.5;
    return merge(fr, {zoom: zoom, ox: r4(ox), oy: r4(oy)});
  }

  function slideOf(b, slides){ return clamp(Math.floor((b.x + b.w / 2) / W), 0, slides - 1); }
  function clampXY(x, y, w, h, slides){
    var S = RULES.onStrip;
    return {x: clamp(x, S - w, slides * W - S), y: clamp(y, S - h, H - S)};
  }
  function onStrip(b, slides){
    var S = RULES.onStrip;
    return b.x + b.w >= S && b.x <= slides * W - S && b.y + b.h >= S && b.y <= H - S;
  }

  function lines(st, axis, skipId){
    var out = [], k;
    if (axis === 'x') { for (k = 0; k <= st.slides * 6; k++) out.push(k * W / 6); }
    else { for (k = 0; k <= 6; k++) out.push(k * H / 6); }
    st.blocks.forEach(function(b){
      if (b.id === skipId) return;
      if (axis === 'x') out.push(b.x, b.x + b.w); else out.push(b.y, b.y + b.h);
    });
    return out;
  }
  function nearest(v, ls, thr){
    var best = null;
    for (var i = 0; i < ls.length; i++) { var d = ls[i] - v; if (Math.abs(d) <= thr && (best === null || Math.abs(d) < Math.abs(best))) best = d; }
    return best;
  }
  function onSlides(x, w, slides){
    var first = clamp(Math.floor((x + 1) / W), 0, slides - 1), last = Math.max(first, clamp(Math.floor((x + w - 1) / W), 0, slides - 1));
    return {slide: first, span: last - first + 1};
  }
  function midOf(x, y, w, h, slides, onX, onY, seam){
    var on = onSlides(x, w, slides);
    return {x: onX ? x + w / 2 : null, y: onY ? H / 2 : null, cx: x + w / 2, cy: y + h / 2, seam: !!seam, slide: on.slide, span: on.span};
  }
  function midWords(mid){
    if (!mid || (mid.x == null && mid.y == null)) return '';
    if (mid.x != null && mid.y != null) return mid.seam ? 'Centered on the seam, and up and down' : 'Centered';
    if (mid.x != null) return mid.seam ? 'Centered on the seam' : 'Centered side to side';
    return 'Centered up and down';
  }
  function centered(st, b){
    if (!b) return null;
    var cx = b.x + b.w / 2, cy = b.y + b.h / 2, r = ((cx - W / 2) % W + W) % W;
    var onMid = (r < 1 || W - r < 1) && cx > 0 && cx < st.slides * W;
    var q = (cx % W + W) % W;
    var onSeam = (q < 1 || W - q < 1) && cx > 1 && cx < st.slides * W - 1 && Math.floor((b.x + 1) / W) !== Math.floor((b.x + b.w - 1) / W);
    var onY = Math.abs(cy - H / 2) < 1;
    if (!onMid && !onSeam && !onY) return null;
    return midOf(b.x, b.y, b.w, b.h, st.slides, onMid || onSeam, onY, onSeam && !onMid);
  }
  function move(st, b0, dx, dy, o){
    o = o || {};
    var x = b0.x + dx, y = b0.y + dy, gx = [], gy = [], mid = null, dcx = null, dcy = null, seam = false;
    if (o.snap) {
      if (o.cthr > 0) {
        var mids = [], across = [], k;
        for (k = 0; k < st.slides; k++) mids.push(k * W + W / 2);
        for (k = 1; k < st.slides; k++) { if (x < k * W - 1 && x + b0.w > k * W + 1) across.push(k * W); }
        var cx0 = x + b0.w / 2, dm = nearest(cx0, mids, o.cthr), ds = across.length ? nearest(cx0, across, o.cthr) : null;
        dcx = dm === null ? ds : ds === null ? dm : (Math.abs(dm) <= Math.abs(ds) ? dm : ds);
        dcy = nearest(y + b0.h / 2, [H / 2], o.cthr);
        seam = dcx !== null && dcx === ds && ds !== dm;
        if (dcx !== null) x += dcx;
        if (dcy !== null) y += dcy;
      }
      var lx = lines(st, 'x', b0.id), ly = lines(st, 'y', b0.id);
      if (dcx === null) {
        var a1 = nearest(x, lx, o.thr), a2 = nearest(x + b0.w, lx, o.thr);
        var ax = a1 === null ? a2 : a2 === null ? a1 : (Math.abs(a1) <= Math.abs(a2) ? a1 : a2);
        if (ax !== null) { x += ax; gx.push(ax === a1 ? x : x + b0.w); }
      }
      if (dcy === null) {
        var b1 = nearest(y, ly, o.thr), b2 = nearest(y + b0.h, ly, o.thr);
        var ay = b1 === null ? b2 : b2 === null ? b1 : (Math.abs(b1) <= Math.abs(b2) ? b1 : b2);
        if (ay !== null) { y += ay; gy.push(ay === b1 ? y : y + b0.h); }
      }
    }
    var c = clampXY(x, y, b0.w, b0.h, st.slides);
    if (c.x !== x) { gx = []; dcx = null; }
    if (c.y !== y) { gy = []; dcy = null; }
    if (dcx !== null || dcy !== null) mid = midOf(c.x, c.y, b0.w, b0.h, st.slides, dcx !== null, dcy !== null, seam);
    return {x: r2(c.x), y: r2(c.y), gx: gx, gy: gy, mid: mid};
  }
  function resize(st, b0, corner, dx, dy, o){
    o = o || {};
    var minW = o.minW || RULES.frameMin, minH = o.minH || RULES.frameMin, maxW = st.slides * W, maxH = o.maxH || H, S = RULES.onStrip;
    var left = corner.indexOf('l') >= 0, top = corner.indexOf('t') >= 0, tall = !o.widthOnly;
    var L = b0.x, T = b0.y, R = b0.x + b0.w, B = b0.y + b0.h, gx = [], gy = [], d;
    if (o.shift && tall) {
      var f = (left ? R - (L + dx) : (R + dx) - L) / b0.w;
      var lo = Math.max(minW / b0.w, minH / b0.h), hi = Math.min(maxW / b0.w, maxH / b0.h);
      lo = Math.max(lo, left ? (R - (maxW - S)) / b0.w : (S - L) / b0.w);
      lo = Math.max(lo, top ? (B - (H - S)) / b0.h : (S - T) / b0.h);
      f = lo > hi ? 1 : clamp(f, lo, hi);
      if (left) L = R - b0.w * f; else R = L + b0.w * f;
      if (top) T = B - b0.h * f; else B = T + b0.h * f;
    } else {
      if (left) L += dx; else R += dx;
      if (tall) { if (top) T += dy; else B += dy; }
      if (o.snap) {
        var lx = lines(st, 'x', b0.id), ly = lines(st, 'y', b0.id);
        if (left) { d = nearest(L, lx, o.thr); if (d !== null) { L += d; gx.push(L); } }
        else { d = nearest(R, lx, o.thr); if (d !== null) { R += d; gx.push(R); } }
        if (tall) {
          if (top) { d = nearest(T, ly, o.thr); if (d !== null) { T += d; gy.push(T); } }
          else { d = nearest(B, ly, o.thr); if (d !== null) { B += d; gy.push(B); } }
        }
      }
      var was;
      if (left) { was = L; L = clamp(L, R - maxW, Math.min(R - minW, maxW - S)); if (L !== was) gx = []; }
      else { was = R; R = clamp(R, Math.max(L + minW, S), L + maxW); if (R !== was) gx = []; }
      if (tall) {
        if (top) { was = T; T = clamp(T, B - maxH, Math.min(B - minH, H - S)); if (T !== was) gy = []; }
        else { was = B; B = clamp(B, Math.max(T + minH, S), T + maxH); if (B !== was) gy = []; }
      }
    }
    return {x: r2(L), y: r2(T), w: r2(R - L), h: r2(B - T), gx: gx, gy: gy};
  }
  function nudge(st, id, dx, dy){
    var b = find(st, id);
    if (!b) return st;
    var c = clampXY(b.x + dx, b.y + dy, b.w, b.h, st.slides);
    return patch(st, id, {x: r2(c.x), y: r2(c.y)});
  }

  function fitFrame(b, w, h, slides){
    w = Math.max(RULES.frameMin, w); h = Math.max(RULES.frameMin, h);
    var c = clampXY(b.x + (b.w - w) / 2, b.y + (b.h - h) / 2, w, h, slides);
    return {x: r2(c.x), y: r2(c.y), w: r2(w), h: r2(h)};
  }

  var FRAME_ONLY = {full: 1, span2: 1, top: 1, bottom: 1, left: 1, right: 1, margin: 1, empty: 1, whole: 1};
  function act(st, id, a, o){
    var i = indexOf(st, id);
    if (i < 0) return {st: st};
    var b = st.blocks[i];
    if (FRAME_ONLY[a] && !isFrame(b)) return {st: st};
    var si = slideOf(b, st.slides), x0 = si * W, m = RULES.inset, blocks, c;
    if (a === 'whole') {
      var pw = o && o.pw > 0 ? o.pw : 0, ph = o && o.ph > 0 ? o.ph : 0;
      if (isHole(b) || !(pw && ph)) return {st: st};
      var ar = pw / ph, wide = ar > b.w / b.h, nw = wide ? b.w : b.h * ar, nh = wide ? b.w / ar : b.h;
      return {st: patch(st, id, merge(fitFrame(b, nw, nh, st.slides), {ox: 0.5, oy: 0.5, zoom: 1}))};
    }
    if (a === 'full') return {st: patch(st, id, {x: x0, y: 0, w: W, h: H})};
    if (a === 'span2') {
      var two = st.slides < 2 ? merge(st, {slides: 2}) : st, s0 = si + 1 < two.slides ? si : si - 1;
      return {st: patch(two, id, {x: s0 * W, y: 0, w: 2 * W, h: H})};
    }
    if (a === 'top') return {st: patch(st, id, {x: x0, y: 0, w: W, h: H / 2})};
    if (a === 'bottom') return {st: patch(st, id, {x: x0, y: H / 2, w: W, h: H / 2})};
    if (a === 'left') return {st: patch(st, id, {x: x0, y: 0, w: W / 2, h: H})};
    if (a === 'right') return {st: patch(st, id, {x: x0 + W / 2, y: 0, w: W / 2, h: H})};
    if (a === 'margin') {
      if (!(b.w > 2 * m + RULES.frameMin && b.h > 2 * m + RULES.frameMin)) return {st: st, why: 'small'};
      c = clampXY(b.x + m, b.y + m, b.w - 2 * m, b.h - 2 * m, st.slides);
      return {st: patch(st, id, {x: r2(c.x), y: r2(c.y), w: r2(b.w - 2 * m), h: r2(b.h - 2 * m)})};
    }
    if (a === 'empty') return {st: patch(st, id, {n: null, ox: 0.5, oy: 0.5, zoom: 1})};
    if (a === 'center') { c = clampXY(x0 + (W - b.w) / 2, b.y, b.w, b.h, st.slides); return {st: patch(st, id, {x: r2(c.x)})}; }
    if (a === 'front' || a === 'back') {
      if ((a === 'front' && i === st.blocks.length - 1) || (a === 'back' && i === 0)) return {st: st};
      blocks = st.blocks.slice();
      blocks.splice(i, 1);
      if (a === 'front') blocks.push(b); else blocks.unshift(b);
      return {st: withBlocks(st, blocks)};
    }
    if (a === 'dup') {
      if (st.blocks.length >= RULES.blocks) return {st: st, why: 'many'};
      c = clampXY(b.x + RULES.dup, b.y + RULES.dup, b.w, b.h, st.slides);
      var nb = merge(b, {id: nextId(st), x: r2(c.x), y: r2(c.y)});
      delete nb.slot;
      return {st: withBlocks(st, st.blocks.concat([nb])), sel: nb.id};
    }
    if (a === 'del') {
      blocks = st.blocks.slice();
      blocks.splice(i, 1);
      return {st: withBlocks(st, blocks), sel: null};
    }
    return {st: st};
  }

  function onSlide(st, k){
    return st.blocks.filter(function(b){ return b.x + b.w > k * W + 0.5 && (b.x < (k + 1) * W - 0.5 || k === st.slides - 1); });
  }
  function fewerSlides(st){
    if (st.slides <= RULES.slides[0]) return {st: st, why: 'min'};
    if (onSlide(st, st.slides - 1).length) return {st: st, why: 'last', slide: st.slides};
    var left = (st.slides - 1) * W;
    for (var i = 0; i < st.blocks.length; i++) { if (st.blocks[i].w > left) return {st: st, why: 'wide'}; }
    return {st: merge(st, {slides: st.slides - 1})};
  }
  function moreSlides(st){
    if (st.slides >= RULES.slides[1]) return {st: st, why: 'max'};
    return {st: merge(st, {slides: st.slides + 1})};
  }
  function crosses(st, k){
    var e = k * W, s = RULES.seam;
    return st.blocks.some(function(b){ return b.x < e - s && b.x + b.w > e + s; });
  }
  function removeSlide(st, k){
    if (st.slides <= 1) return {st: st, why: 'one'};
    k = clamp(Math.floor(Number(k) || 0), 0, st.slides - 1);
    var lo = k * W, hi = lo + W, s = RULES.seam;
    var goes = function(b){ var m = b.x + b.w / 2; return (m >= lo && m < hi) || (b.x < lo - s && b.x + b.w > lo + s) || (b.x < hi - s && b.x + b.w > hi + s); };
    var blocks = st.blocks.filter(function(b){ return !goes(b); })
      .map(function(b){ return b.x >= hi - s ? merge(b, {x: r2(b.x - W)}) : b; });
    return {st: withBlocks(st, blocks, {slides: st.slides - 1}), sel: null};
  }
  function insertSlide(st, at){
    if (st.slides >= RULES.slides[1]) return {st: st, why: 'most'};
    at = clamp(Math.floor(Number(at) || 0), 0, st.slides);
    if (crosses(st, at)) return {st: st, why: 'across'};
    var e = at * W - RULES.seam;
    var blocks = st.blocks.map(function(b){ return b.x >= e ? merge(b, {x: r2(b.x + W)}) : b; });
    return {st: withBlocks(st, blocks, {slides: st.slides + 1}), sel: null, at: at};
  }
  function slideGroups(st){
    var g = [], a = 0;
    for (var k = 1; k <= st.slides; k++) { if (k === st.slides || !crosses(st, k)) { g.push([a, k - 1]); a = k; } }
    return g;
  }
  function moveGroup(st, from, to){
    var g = slideGroups(st);
    from = Math.floor(Number(from)); to = Math.floor(Number(to));
    if (!(from >= 0 && from < g.length && to >= 0 && to <= g.length)) return null;
    var order = g.map(function(x, i){ return i; }), m = order.splice(from, 1)[0];
    order.splice(to > from ? to - 1 : to, 0, m);
    if (order.every(function(x, i){ return x === i; })) return null;
    var shift = {}, at = 0;
    order.forEach(function(i){ shift[i] = (at - g[i][0]) * W; at += g[i][1] - g[i][0] + 1; });
    var piece = function(b){ var k = slideOf(b, st.slides); for (var i = 0; i < g.length; i++) { if (k >= g[i][0] && k <= g[i][1]) return i; } return -1; };
    var blocks = st.blocks.map(function(b){ var i = piece(b); return i >= 0 && shift[i] ? merge(b, {x: r2(b.x + shift[i])}) : b; });
    return withBlocks(st, blocks);
  }
  function setBg(st, color){
    color = String(color || '').toLowerCase();
    if (!/^#[0-9a-f]{6}$/.test(color) || color === st.bg) return st;
    return merge(st, {bg: color});
  }

  var EVEN = {margin: 40, gap: 24};
  function members(st, ids){
    var out = [], seen = {};
    (ids || []).forEach(function(id){ var b = find(st, id); if (b && !seen[b.id]) { seen[b.id] = true; out.push(b); } });
    return out;
  }
  function manyPatch(st, changes){
    var blocks = st.blocks, did = false;
    Object.keys(changes).forEach(function(id){
      var i = indexOf(st, Number(id));
      if (i < 0) return;
      var nb = merge(blocks[i], changes[id]);
      if (same(nb, blocks[i])) return;
      if (!did) { blocks = blocks.slice(); did = true; }
      blocks[i] = nb;
    });
    return did ? withBlocks(st, blocks) : st;
  }
  function aspectOf(b, aspects){ var a = aspects && aspects[b.id]; return a > 0 ? a : b.w / b.h; }
  function evenOut(st, ids, aspects){
    var ph = members(st, ids).filter(isFrame);
    if (!ph.length) return st;
    ph = ph.slice().sort(function(a, b){ return slideOf(a, st.slides) - slideOf(b, st.slides) || a.y - b.y || a.x - b.x; });
    var slide = slideOf(ph[0], st.slides), n = ph.length, m = EVEN.margin, g = EVEN.gap, best = null, c;
    for (c = 1; c <= n; c++) {
      var r = Math.ceil(n / c), cw = (W - 2 * m - (c - 1) * g) / c, ch = (H - 2 * m - (r - 1) * g) / r;
      if (cw < RULES.frameMin || ch < RULES.frameMin) continue;
      var sizes = ph.map(function(b){ var a = aspectOf(b, aspects), w = Math.min(cw, ch * a); return [w, w / a]; });
      var area = sizes.reduce(function(t, s){ return t + s[0] * s[1]; }, 0);
      if (!best || area > best.area) best = {c: c, cw: cw, sizes: sizes, area: area};
    }
    if (!best) return st;
    var cols = best.c, cw2 = best.cw, rows = [], i;
    for (i = 0; i < n; i += cols) rows.push(ph.slice(i, i + cols).map(function(b, k){ return [b, best.sizes[i + k]]; }));
    var rowH = rows.map(function(row){ return Math.max.apply(null, row.map(function(x){ return x[1][1]; })); });
    var y = (H - (rowH.reduce(function(t, h){ return t + h; }, 0) + (rows.length - 1) * g)) / 2, changes = {};
    rows.forEach(function(row, ri){
      var off = (cols - row.length) * (cw2 + g) / 2;
      row.forEach(function(x, k){
        var b = x[0], w = x[1][0], h = x[1][1];
        changes[b.id] = {x: r2(slide * W + m + off + k * (cw2 + g) + (cw2 - w) / 2), y: r2(y + (rowH[ri] - h) / 2), w: r2(w), h: r2(h), ox: 0.5, oy: 0.5, zoom: 1};
      });
      y += rowH[ri] + g;
    });
    return manyPatch(st, changes);
  }
  function sameSize(st, ids, refId, o){
    var list = members(st, ids), ref = null, i;
    for (i = 0; i < list.length; i++) { if (list[i].id === refId && isFrame(list[i])) ref = list[i]; }
    if (!ref) { for (i = 0; i < list.length && !ref; i++) { if (isFrame(list[i])) ref = list[i]; } }
    if (!ref) return st;
    var tmin = o && o.textMin > 0 ? o.textMin : RULES.frameMin, changes = {};
    list.forEach(function(b){
      if (b === ref) return;
      var w = ref.w, h = isText(b) ? b.h : Math.max(isLogo(b) ? 1 : RULES.frameMin, ref.w / (b.w / b.h)), p;
      if (isText(b)) w = Math.max(tmin, w);
      var c = clampXY(b.x, b.y, w, h, st.slides);
      p = {x: r2(c.x), y: r2(c.y), w: r2(w)};
      if (isLogo(b)) p.h = r2(h);
      else if (!isText(b)) { p.h = r2(h); p.ox = 0.5; p.oy = 0.5; p.zoom = 1; }
      changes[b.id] = p;
    });
    return manyPatch(st, changes);
  }
  function lineTops(st, ids){
    var list = members(st, ids);
    if (list.length < 2) return st;
    var top = Math.min.apply(null, list.map(function(b){ return b.y; })), changes = {};
    list.forEach(function(b){ changes[b.id] = {y: r2(top)}; });
    return manyPatch(st, changes);
  }
  function removeMany(st, ids){
    var gone = {};
    members(st, ids).forEach(function(b){ gone[b.id] = true; });
    var blocks = st.blocks.filter(function(b){ return !gone[b.id]; });
    return blocks.length === st.blocks.length ? st : withBlocks(st, blocks);
  }
  function moveMany(st, ids, dx, dy){
    var list = members(st, ids);
    if (!list.length) return st;
    var S = RULES.onStrip, sw = st.slides * W;
    list.forEach(function(b){
      dx = clamp(dx, (S - b.w) - b.x, (sw - S) - b.x);
      dy = clamp(dy, (S - b.h) - b.y, (H - S) - b.y);
    });
    var changes = {};
    list.forEach(function(b){ changes[b.id] = {x: r2(b.x + dx), y: r2(b.y + dy)}; });
    return manyPatch(st, changes);
  }

  function used(st){
    var out = {};
    st.blocks.forEach(function(b){ if (isFrame(b) && b.n != null) out[b.n] = (out[b.n] || 0) + 1; });
    return out;
  }
  function firstEmptySlide(st){
    for (var k = 0; k < st.slides; k++) {
      var cx = (k + 0.5) * W, cy = H / 2, hit = false;
      for (var i = 0; i < st.blocks.length; i++) {
        var b = st.blocks[i];
        if (isFrame(b) && cx > b.x && cx < b.x + b.w && cy > b.y && cy < b.y + b.h) { hit = true; break; }
      }
      if (!hit) return k;
    }
    return -1;
  }
  function nextHole(st){
    var holes = st.blocks.filter(isHole);
    holes.sort(function(a, b){ return (a.slot || 0) - (b.slot || 0) || a.x - b.x || a.y - b.y || a.id - b.id; });
    return holes.length ? holes[0] : null;
  }
  function swapPhoto(st, id, n){
    var b = find(st, id);
    if (!isFrame(b)) return st;
    return patch(st, id, {n: n, ox: 0.5, oy: 0.5, zoom: 1});
  }
  function addPhoto(st, n, at){
    if (at == null) {
      var hole = nextHole(st);
      if (hole) return {st: swapPhoto(st, hole.id, n), sel: hole.id};
    }
    var slides = st.slides, si = at != null ? clamp(Math.floor(at), 0, slides - 1) : firstEmptySlide(st);
    if (si < 0) {
      if (slides >= RULES.slides[1]) return {st: st, why: 'full'};
      si = slides; slides += 1;
    }
    if (st.blocks.length >= RULES.blocks) return {st: st, why: 'many'};
    var b = {id: nextId(st), n: n, x: si * W, y: 0, w: W, h: H, ox: 0.5, oy: 0.5, zoom: 1};
    return {st: withBlocks(st, st.blocks.concat([b]), {slides: slides}), sel: b.id};
  }
  function clickPhoto(st, sel, n, slide){
    var b = sel != null ? find(st, sel) : null;
    if (isHole(b)) return {st: swapPhoto(st, b.id, n), sel: b.id};
    var k = slide == null ? (st.slides === 1 ? 0 : null) : clamp(Math.floor(Number(slide)), 0, st.slides - 1);
    if (k != null) {
      var holes = st.blocks.filter(function(x){ return isHole(x) && clamp(Math.floor((x.x + x.w / 2) / W), 0, st.slides - 1) === k; });
      holes.sort(function(a, c){ return (a.slot || 0) - (c.slot || 0) || a.x - c.x || a.y - c.y || a.id - c.id; });
      if (holes.length) return {st: swapPhoto(st, holes[0].id, n), sel: holes[0].id};
      if (!onSlide(st, k).length) return addPhoto(st, n, k);
    }
    var after = k == null ? st.slides : k + 1;
    if (k != null) slideGroups(st).forEach(function(g){ if (g[0] <= k && k <= g[1]) after = g[1] + 1; });
    return newSlideWith(st, n, after);
  }
  function newSlideWith(st, n, at){
    var r = insertSlide(st, at);
    if (r.why) return {st: st, why: r.why};
    var r2 = addPhoto(r.st, n, r.at);
    return r2.why ? {st: st, why: r2.why} : r2;
  }
  function scaleBox(b0, corner, dx, dy, o){
    o = o || {};
    var left = corner.indexOf('l') >= 0, top = corner.indexOf('t') >= 0;
    var sx = left ? -dx : dx, sy = top ? -dy : dy;
    var f = 1 + (sx * b0.w + sy * b0.h) / (b0.w * b0.w + b0.h * b0.h);
    var sz = o.size || [8, 600], size0 = b0.size || 1;
    f = Math.max(f, sz[0] / size0, (o.minW || 1) / b0.w);
    f = Math.min(f, sz[1] / size0, (o.maxW || Infinity) / b0.w);
    var w = b0.w * f, h = b0.h * f;
    var lsr = o.ls || [-20, 200], ls = clamp(r2((b0.ls || 0) * f), lsr[0], lsr[1]);
    return {x: r2(left ? b0.x + b0.w - w : b0.x), y: r2(top ? b0.y + b0.h - h : b0.y), w: r2(w), h: r2(h),
            size: r2(size0 * f), ls: ls, gx: [], gy: []};
  }
  function dropAt(st, x, y){
    if (!(x >= 0 && y >= 0 && x < st.slides * W && y <= H)) return null;
    for (var i = st.blocks.length - 1; i >= 0; i--) {
      var b = st.blocks[i];
      if (isFrame(b) && x >= b.x && x <= b.x + b.w && y >= b.y && y <= b.y + b.h) return {kind: 'frame', id: b.id};
    }
    return {kind: 'slide', i: clamp(Math.floor(x / W), 0, st.slides - 1)};
  }

  var ORDER = ['s', 'l', 'x', 'xx'];
  function pickSize(need, photoLong, sizes){
    for (var i = 0; i < ORDER.length; i++) {
      var v = sizes ? sizes[ORDER[i]] : 0;
      if (!(v > 0)) continue;
      if (v >= need || (photoLong > 0 && v >= photoLong)) return ORDER[i];
    }
    return 'xx';
  }
  function screenCopy(need, photoLong, sizes){ return pickSize(need, photoLong, sizes) === 's' ? 's' : 'l'; }

  function history(max){
    var list = [], lastKey = null;
    max = max || RULES.undo;
    return {
      push: function(snap, key){
        if (key && key === lastKey && list.length) return false;
        list.push(snap);
        if (list.length > max) list.shift();
        lastKey = key || null;
        return true;
      },
      pop: function(){ lastKey = null; return list.length ? list.pop() : null; },
      mark: function(){ lastKey = null; },
      size: function(){ return list.length; },
      clear: function(){ list = []; lastKey = null; }
    };
  }

  function viewStart(avail, winH){
    var h = clamp((Number(winH) || 0) / 3, RULES.view.start[0], RULES.view.start[1]);
    return clamp(Math.round(h * W / H) || 0, RULES.view.min, RULES.view.max);
  }
  function viewLow(avail, slides){
    return clamp(Math.floor((Number(avail) || 0) / Math.max(1, slides || 1)), RULES.view.min, RULES.view.few);
  }
  function viewStep(cur, dir, lo){
    return clamp(Math.round(dir > 0 ? cur * RULES.view.step : cur / RULES.view.step), lo > 0 ? lo : RULES.view.min, RULES.view.max);
  }

  root.DesignModel = {
    W: W, H: H, KIND: KIND, RULES: RULES, useLimits: useLimits,
    crosses: crosses, removeSlide: removeSlide, removeStory: removeSlide, insertSlide: insertSlide, slideGroups: slideGroups, moveGroup: moveGroup,
    clamp: clamp, r2: r2, isText: isText, isFrame: isFrame, isLogo: isLogo, isHole: isHole, typeOf: typeOf, same: same, copy: copy,
    indexOf: indexOf, find: find, merge: merge, tidy: tidy, patch: patch, nextId: nextId,
    layoutImg: layoutImg, pan: pan, zoomTo: zoomTo, zoomBy: zoomBy,
    cropFromBlock: cropFromBlock, cropK: cropK, fitLocked: fitLocked, cropMove: cropMove, cropResize: cropResize, cropApply: cropApply,
    slideOf: slideOf, clampXY: clampXY, onStrip: onStrip,
    lines: lines, nearest: nearest, move: move, centered: centered, midWords: midWords, onSlides: onSlides, resize: resize, nudge: nudge,
    act: act, fitFrame: fitFrame, onSlide: onSlide, fewerSlides: fewerSlides, moreSlides: moreSlides, setBg: setBg,
    EVEN: EVEN, members: members, evenOut: evenOut, sameSize: sameSize, lineTops: lineTops, removeMany: removeMany, moveMany: moveMany,
    used: used, firstEmptySlide: firstEmptySlide, nextHole: nextHole, swapPhoto: swapPhoto, addPhoto: addPhoto,
    clickPhoto: clickPhoto, newSlideWith: newSlideWith, scaleBox: scaleBox, dropAt: dropAt, pickSize: pickSize, screenCopy: screenCopy,
    history: history, viewStart: viewStart, viewLow: viewLow, viewStep: viewStep
  };
})(typeof window !== 'undefined' ? window : this);
"""
