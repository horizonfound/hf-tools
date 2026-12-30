#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""

DESIGN_PLAN_JS = r"""
(function(root){
  'use strict';
  var L0 = root && root.DESIGN_LIMITS ? root.DESIGN_LIMITS : null;
  var W = L0 && L0.w > 0 ? L0.w : 1080, H = L0 && L0.h > 0 ? L0.h : 1350;
  var RULES = {
    wide: 1.15,
    tall: 0.9,
    seedMost: 8,
    storyMost: 5,
    blocks: L0 && L0.blocks > 0 ? L0.blocks : 80,
    slides: L0 && L0.slides && L0.slides.length === 2 ? [L0.slides[0], L0.slides[1]] : [1, 20],
    grid: 3 / 4,
    swipe: 40,
    order: ['s', 'l', 'x', 'xx']
  };
  function clamp(v, a, b){ return Math.max(a, Math.min(b, v)); }
  function copy(v){ return JSON.parse(JSON.stringify(v)); }
  function isText(b){ return !!b && b.type === 'text'; }
  function isFrame(b){ return !!b && b.type !== 'text' && b.type !== 'logo'; }
  function isHole(b){ return isFrame(b) && b.n == null; }

  function holes(st){
    var hs = st.blocks.filter(isHole);
    hs.sort(function(a, b){ return (a.slot || 0) - (b.slot || 0) || a.x - b.x || a.y - b.y || a.id - b.id; });
    return hs;
  }
  function frames(st){ return st.blocks.filter(isFrame).length; }
  function wants(b){ var ar = b.w / b.h; return ar > RULES.wide ? 'wide' : ar < RULES.tall ? 'tall' : null; }
  function fillOrder(photos, carousel){
    var by = {}, out = [], seen = {};
    (photos || []).forEach(function(p){ if (p && !p.missing) by[p.n] = p; });
    (carousel || []).forEach(function(n){ if (by[n] && !seen[n]) { seen[n] = true; out.push(by[n]); } });
    (photos || []).forEach(function(p){ if (p && by[p.n] && !seen[p.n]) { seen[p.n] = true; out.push(p); } });
    return out;
  }
  function fill(st, photos, carousel, only){
    var used = {}, hs = holes(st).filter(function(b){ return !only || only[b.id]; });
    if (!hs.length) return st;
    st.blocks.forEach(function(b){ if (isFrame(b) && b.n != null) used[b.n] = true; });
    var free = fillOrder(photos, carousel).filter(function(p){ return !used[p.n]; });
    if (!free.length) return st;
    var give = {};
    hs.forEach(function(b){
      var want = wants(b), i = -1, k;
      if (want) { for (k = 0; k < free.length; k++) { if (free[k].way === want) { i = k; break; } } }
      if (i < 0 && want === 'wide') { for (k = 0; k < free.length; k++) { if (free[k].way !== 'tall') { i = k; break; } } }
      if (i < 0 && free.length) i = 0;
      if (i >= 0) { give[b.id] = free[i].n; free.splice(i, 1); }
    });
    var blocks = st.blocks.map(function(b){
      if (!(b.id in give)) return b;
      var nb = copy(b);
      nb.n = give[b.id]; nb.ox = 0.5; nb.oy = 0.5; nb.zoom = 1;
      return nb;
    });
    var out = {}, key;
    for (key in st) out[key] = st[key];
    out.blocks = blocks;
    return out;
  }
  function fromTemplate(tpl, doFill, photos, carousel){
    var st = {slides: clamp(Math.round(tpl.slides) || RULES.slides[0], RULES.slides[0], RULES.slides[1]),
              bg: typeof tpl.bg === 'string' ? tpl.bg : '#ffffff', blocks: copy(tpl.blocks || [])};
    st.blocks.forEach(function(b){ if (isFrame(b)) { b.n = null; b.ox = 0.5; b.oy = 0.5; b.zoom = 1; } });
    return doFill ? fill(st, photos, carousel) : st;
  }
  function onePerSlide(photos, carousel, bg){
    var by = {}, nums = [];
    (photos || []).forEach(function(p){ by[p.n] = p; });
    (carousel || []).forEach(function(n){ if (by[n] && nums.length < RULES.slides[1]) nums.push(n); });
    if (!nums.length) nums = (photos || []).slice(0, RULES.seedMost).map(function(p){ return p.n; });
    return {slides: clamp(nums.length, RULES.slides[0], RULES.slides[1]), bg: typeof bg === 'string' ? bg : '#ffffff',
            blocks: nums.map(function(n, i){ return {id: i + 1, n: n, x: i * W, y: 0, w: W, h: H, ox: 0.5, oy: 0.5, zoom: 1, slot: i + 1}; })};
  }

  function addStories(st, add, o){
    o = o || {};
    var empty = !st.blocks.length && st.slides <= 1, adds = Math.max(1, Math.round(add.slides) || 1);
    var slides = (empty ? 0 : st.slides) + adds;
    if (slides > RULES.slides[1]) return {st: st, why: 'tooMany', adds: adds, max: RULES.slides[1], have: st.slides};
    var more = (add.blocks || []).length;
    if (st.blocks.length + more > RULES.blocks) return {st: st, why: 'many'};
    var at = !empty && typeof o.at === 'number' && o.at >= 0 && o.at < st.slides ? Math.floor(o.at) : null, fell = false;
    if (at !== null && root.DesignModel.crosses(st, at)) { at = null; fell = true; }
    var off = empty ? 0 : (at !== null ? at : st.slides) * W, top = 0;
    st.blocks.forEach(function(b){ if (b.id > top) top = b.id; });
    var mine = {}, nb = copy(add.blocks || []).map(function(b, i){
      b.x = Math.round((b.x + off) * 100) / 100; b.id = top + i + 1; mine[b.id] = true;
      if (isFrame(b) && b.n === undefined) b.n = null;
      return b;
    });
    var was = st.blocks;
    if (at !== null) {
      var e = off - root.DesignModel.RULES.seam, by = adds * W;
      was = was.map(function(b){ return b.x >= e ? (function(c){ c.x = Math.round((c.x + by) * 100) / 100; return c; })(copy(b)) : b; });
    }
    var out = {slides: slides, bg: st.bg, blocks: was.concat(nb)};
    if (o.fill) out = fill(out, o.photos, o.carousel, mine);
    return {st: out, first: empty ? 0 : (at !== null ? at : st.slides), fell: fell};
  }
  function onePerStory(st, photos){
    var used = {};
    ((st && st.blocks) || []).forEach(function(b){ if (isFrame(b) && b.n != null) used[b.n] = true; });
    var picks = (photos || []).filter(function(p){ return p && !p.missing && !used[p.n]; }).slice(0, RULES.storyMost).map(function(p){ return p.n; });
    var nums = picks.length ? picks : [null];
    return {slides: nums.length, bg: '#ffffff',
            blocks: nums.map(function(n, i){ return {id: i + 1, n: n, x: i * W, y: 0, w: W, h: H, ox: 0.5, oy: 0.5, zoom: 1, slot: i + 1}; })};
  }

  var QUEUE = {most: 12, empty: 'Nothing in your editing queue right now'};
  function fillQueue(tpl, names, listId, count){
    var all = (names || []).filter(function(n){ return typeof n === 'string' && n; });
    var total = count > all.length ? Math.floor(count) : all.length;
    var rows = all.slice(0, QUEUE.most).map(function(n, i){ return (i + 1) + '   ' + n; });
    if (total > QUEUE.most) rows.push('+ ' + (total - QUEUE.most) + ' more');
    var out = copy(tpl);
    (out.blocks || []).forEach(function(b){
      if (!isText(b) || b.id !== listId) return;
      b.text = rows.join('\n') || QUEUE.empty;
      b.h = Math.round(Math.max(1, rows.length) * b.size * b.lh);
    });
    return out;
  }

  function slideBlocks(st, k){
    var x0 = k * W, x1 = x0 + W;
    return st.blocks.filter(function(b){ return b.x + b.w > x0 && b.x < x1 && b.y + b.h > 0 && b.y < H; });
  }
  function slideOf(b, slides){ return clamp(Math.floor((b.x + b.w / 2) / W), 0, slides - 1); }
  function bareSlides(st){
    var out = [];
    for (var k = 0; k < st.slides; k++) { if (!slideBlocks(st, k).length) out.push(k + 1); }
    return out;
  }
  function holeSlides(st){
    var seen = {}, out = [], hs = st.blocks.filter(isHole);
    hs.forEach(function(b){ var k = slideOf(b, st.slides) + 1; if (!seen[k]) { seen[k] = true; out.push(k); } });
    out.sort(function(a, b){ return a - b; });
    return {count: hs.length, slides: out};
  }

  function copyFor(b, p, out, sizes, cap){
    var pw = p && p.w > 0 ? p.w : 3, ph = p && p.h > 0 ? p.h : 2, zoom = b.zoom >= 1 ? b.zoom : 1;
    var c = Math.max(b.w / pw, b.h / ph) * zoom, need = Math.max(pw * c, ph * c) * (out > 0 ? out : 1), long = Math.max(pw, ph);
    var pick = RULES.order[RULES.order.length - 1], i;
    for (i = 0; i < RULES.order.length; i++) {
      var v = sizes ? sizes[RULES.order[i]] : 0;
      if (!(v > 0)) continue;
      if (v >= need || v >= long) { pick = RULES.order[i]; break; }
    }
    if (cap && RULES.order.indexOf(pick) > RULES.order.indexOf(cap)) pick = cap;
    return pick;
  }

  function gridTrim(){ return Math.max(0, (W - H * RULES.grid) / 2); }

  function ago(t, now){
    var s = now - t;
    if (!(t > 0) || !isFinite(s)) return null;
    if (s < 60) return 'just now';
    if (s < 3600) return Math.round(s / 60) + ' min ago';
    if (s < 86400) return Math.round(s / 3600) + ' hr ago';
    return null;
  }
  function token(prefix, now, rnd){
    var p = String(prefix || 's').toLowerCase().replace(/[^a-z]/g, '').slice(0, 2) || 's';
    var r = Math.floor((rnd >= 0 && rnd < 1 ? rnd : 0) * 1679616).toString(36), t = Math.max(0, Math.floor(now) || 0).toString(36);
    while (r.length < 4) r = '0' + r;
    while (t.length < 8) t = '0' + t;
    return (p + t.slice(-18) + r).slice(0, 24);
  }
  function swipe(i, dx, slides){ return clamp(dx < -RULES.swipe ? i + 1 : dx > RULES.swipe ? i - 1 : i, 0, slides - 1); }
  function phoneWidth(winW, winH){ return Math.round(clamp(Math.min(380, winW - 48, (winH - 190) * W / H), 160, 380)); }
  function cardScale(slides, maxW, maxH){ return Math.min(maxH / H, maxW / (slides * W)); }
  function list(nums){
    var a = (nums || []).map(String);
    return a.length <= 1 ? a.join('') : a.slice(0, -1).join(', ') + ' and ' + a[a.length - 1];
  }

  root.DesignPlan = {
    W: W, H: H, RULES: RULES, addStories: addStories, onePerStory: onePerStory, fillQueue: fillQueue, QUEUE: QUEUE,
    holes: holes, frames: frames, wants: wants, fillOrder: fillOrder, fill: fill, fromTemplate: fromTemplate, onePerSlide: onePerSlide,
    slideBlocks: slideBlocks, bareSlides: bareSlides, holeSlides: holeSlides, copyFor: copyFor, gridTrim: gridTrim,
    ago: ago, token: token, swipe: swipe, phoneWidth: phoneWidth, cardScale: cardScale, list: list
  };
})(typeof window !== 'undefined' ? window : this);
"""
