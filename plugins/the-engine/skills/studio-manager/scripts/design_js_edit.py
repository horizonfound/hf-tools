#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""

DESIGN_EDIT_JS = r"""
(function(){
  'use strict';
  var D = window.Designer, M = D.M, W = M.W, H = M.H, $ = D.$, el = D.el, WORDS = D.WORDS, STORY = D.STORY;
  var SAFE = STORY && window.DESIGN_LIMITS && window.DESIGN_LIMITS.safe ? window.DESIGN_LIMITS.safe : [250, 340];
  var BANDS = {top: 'Instagram\'s name and buttons', bottom: 'Instagram\'s reply bar'};
  var stage = $('stage'), wrap = $('stripwrap'), strip = $('strip'), over = $('over'), labels = $('labels'), thumbs = $('thumbs');
  var CLICK_ADD_SELECTS = true;
  var MOVE_START = 3, TRAY_START = 7;
  var EDGE = 40, STEP = 14, DWELL = 250;

  var nodes = {};
  var seams = [], guides = [], tiles = {}, bands = [];
  var selbox = el('div', 'selbox'), ring = el('i', 'ring'), handles = [];
  selbox.appendChild(ring);
  ['tl', 'tr', 'bl', 'br', 'ml', 'mr'].forEach(function(c){ var h = el('div', 'h ' + c); h.dataset.h = c; selbox.appendChild(h); handles.push(h); });
  var slidemark = el('div', 'slidemark');
  over.appendChild(slidemark); over.appendChild(selbox);
  var newline = el('div', 'newline');
  over.appendChild(newline);
  var SPOT_GAP = 22;
  var endspot = el('button', 'endspot');
  endspot.type = 'button'; endspot.title = WORDS.blankTitle;
  endspot.appendChild(el('i', '', '+')); endspot.appendChild(el('span', '', WORDS.blankSpot));
  wrap.appendChild(endspot);
  function addBlankAtEnd(e){
    if (!D.st || D.blocked) return false;
    if (e && e.detail > 1 && Date.now() - (D.galleryShut || 0) < 400) return false;
    return insertSlide(D.st.slides, 'slides');
  }
  D.addBlankAtEnd = addBlankAtEnd;
  endspot.addEventListener('click', addBlankAtEnd);
  D.on('render', function(){
    if (!D.st || !D.scale) return;
    var w = W * D.scale;
    endspot.style.left = (D.st.slides * w + 14) + 'px'; endspot.style.width = w + 'px'; endspot.style.height = H * D.scale + 'px';
    endspot.disabled = !!D.blocked;
    wrap.style.marginRight = (w + SPOT_GAP) + 'px';
  });
  var G = null;
  var view = 0;

  var ready = {}, asked = {};
  function dpr(){ return Math.min(2, window.devicePixelRatio || 1); }
  function natural(node, b){
    var img = node ? node.querySelector('img') : null, p = D.by[b.n];
    if (img && img.naturalWidth > 0 && Number(img.dataset.shown) === b.n) return {w: img.naturalWidth, h: img.naturalHeight};
    return {w: (p && p.w) || 3, h: (p && p.h) || 2};
  }
  function setSrc(img, n, size){
    var u = D.photoUrl(n, size);
    if (img.getAttribute('src') !== u) img.setAttribute('src', u);
    img.dataset.size = size;
  }
  function sharper(n){
    var k = n + ':l';
    if (asked[k]) return;
    asked[k] = true;
    var im = new Image();
    im.onload = function(){ ready[k] = true; D.render(); };
    im.onerror = function(){ asked[k] = false; };
    im.src = D.photoUrl(n, 'l');
  }
  function relayout(node){
    if (G && G.on && G.node === node) return;
    var b = D.st ? M.find(D.st, Number(node.dataset.id)) : null;
    if (b && D.typeOf(b) === 'photo') D.blockTypes.photo.draw(node, b, D.scale, false);
  }
  D.blockTypes.photo = {
    pan: true,
    natural: natural,
    make: function(){ return el('div', 'blk'); },
    draw: function(node, b, s, live){
      var p = b.n == null ? null : D.by[b.n];
      var img = node.querySelector('img'), drop = node.querySelector('.drop'), cant = node.querySelector('.cant'), bd = node.querySelector('.bd');
      node.classList.toggle('hole', !p);
      if (!p) {
        if (img) img.remove();
        if (cant) cant.remove();
        if (!drop) { drop = el('span', 'drop', WORDS.dropHere); node.appendChild(drop); }
        var dw = b.w * s, dh = b.h * s, two = dw < 92;
        drop.style.fontSize = Math.max(7, Math.min(Math.max(10, 34 * s), dw / (two ? 3.9 : 7.2), dh / (two ? 2.8 : 1.7))) + 'px';
        drop.style.lineHeight = '1.15'; drop.style.whiteSpace = two ? 'normal' : 'nowrap';
        drop.style.maxWidth = two ? '4.2em' : ''; drop.style.padding = two ? '1px 2px' : '';
        drop.hidden = dw < 26 || dh < 16;
      } else {
        if (drop) drop.remove();
        if (img && Number(img.dataset.n) !== b.n) { img.remove(); img = null; }
        if (!img && p.have) {
          img = document.createElement('img');
          img.alt = ''; img.dataset.n = b.n; img.decoding = 'async';
          img.addEventListener('load', function(){ this.dataset.shown = this.dataset.n; relayout(node); });
          node.insertBefore(img, node.firstChild);
          setSrc(img, b.n, ready[b.n + ':l'] ? 'l' : 's');
        }
        var nat = natural(node, b), L = M.layoutImg(b, nat.w, nat.h);
        if (img) {
          img.style.width = L.iw * s + 'px'; img.style.height = L.ih * s + 'px';
          img.style.left = L.left * s + 'px'; img.style.top = L.top * s + 'px';
          if (!live && img.dataset.size !== 'l' && M.screenCopy(Math.max(L.iw, L.ih) * s * dpr(), Math.max(p.w, p.h), D.S.sizes) === 'l') {
            if (ready[b.n + ':l']) setSrc(img, b.n, 'l'); else sharper(b.n);
          }
        }
        var bad = !p.have && !!p.missing;
        if (bad && !cant) node.appendChild(el('span', 'cant', WORDS.cantRead));
        if (!bad && cant) cant.remove();
      }
      if (b.border && b.border.w > 0 && /^#[0-9a-fA-F]{6}$/.test(b.border.color || '')) {
        if (!bd) { bd = el('i', 'bd'); node.appendChild(bd); }
        bd.style.boxShadow = 'inset 0 0 0 ' + Math.max(1, b.border.w * s) + 'px ' + b.border.color;
      } else if (bd) bd.remove();
    }
  };
  D.blockTypes.other = {
    fixed: true,
    make: function(){ return el('div', 'blk other'); },
    draw: function(node, b, s){
      node.textContent = typeof b.text === 'string' ? b.text : '';
      node.style.fontSize = Math.max(9, Math.min(60, (b.size || 60) * 0.5) * s) + 'px';
    }
  };
  D.hints.none = function(){ return WORDS.hintNone; };
  D.hints.photo = function(b){ return M.isHole(b) ? WORDS.hintHole : D.adjust ? WORDS.hintInside(b.n) : WORDS.hintPhoto(b.n); };
  D.hints.other = function(){ return WORDS.hintOther; };

  function place(node, b, s){
    node.style.left = b.x * s + 'px'; node.style.top = b.y * s + 'px';
    node.style.width = b.w * s + 'px'; node.style.height = b.h * s + 'px';
  }
  function placeSel(b, s){
    place(selbox, b, s);
    var sw = D.st.slides * W, T = D.blockTypes[D.typeOf(b)];
    var cut = function(v){ return (v > 0 ? v * s : -3) + 'px'; };
    ring.style.clipPath = 'inset(' + cut(-b.y) + ' ' + cut(b.x + b.w - sw) + ' ' + cut(b.y + b.h - H) + ' ' + cut(-b.x) + ')';
    handles.forEach(function(h){
      var c = h.dataset.h, px = c.charAt(1) === 'l' ? b.x : b.x + b.w, py = c.charAt(0) === 'm' ? b.y + b.h / 2 : (c.charAt(0) === 't' ? b.y : b.y + b.h);
      h.classList.toggle('out', px < -0.5 || px > sw + 0.5 || py < -0.5 || py > H + 0.5);
    });
  }
  function clearGuides(){ guides.forEach(function(g){ g.remove(); }); guides = []; }
  function showGuides(gx, gy, mid){
    clearGuides();
    var s = D.scale, e;
    (gx || []).forEach(function(x){ var e = el('div', 'guide'); e.style.left = x * s + 'px'; e.style.top = '0'; e.style.width = '1px'; e.style.height = '100%'; over.appendChild(e); guides.push(e); });
    (gy || []).forEach(function(y){ var e = el('div', 'guide'); e.style.top = y * s + 'px'; e.style.left = '0'; e.style.height = '1px'; e.style.width = '100%'; over.appendChild(e); guides.push(e); });
    if (!mid || (mid.x == null && mid.y == null)) return;
    if (!midover) { midover = el('div', 'over midover'); over.parentNode.appendChild(midover); }
    if (mid.x != null) { e = el('div', 'guide mid mid-v'); e.style.left = mid.x * s + 'px'; e.style.top = '0'; e.style.height = '100%'; midover.appendChild(e); guides.push(e); }
    if (mid.y != null) { e = el('div', 'guide mid mid-h'); e.style.top = mid.y * s + 'px'; e.style.left = mid.slide * W * s + 'px'; e.style.width = mid.span * W * s + 'px'; midover.appendChild(e); guides.push(e); }
    e = el('div', 'midtag', M.midWords(mid)); e.style.left = mid.cx * s + 'px'; e.style.top = mid.cy * s + 'px';
    midover.appendChild(e); guides.push(e);
  }
  var flash = null, flashT = null, midover = null;
  function flashCentered(id){
    clearTimeout(flashT);
    flash = {id: id};
    flashT = setTimeout(function(){ flash = null; if (!G || !G.on) clearGuides(); }, M.RULES.centerFlash);
    showFlash();
  }
  function showFlash(){
    var b = flash && D.st && D.sel === flash.id ? M.find(D.st, flash.id) : null, mid = b ? M.centered(D.st, b) : null;
    if (mid) showGuides([], [], mid); else clearGuides();
  }
  function clearDropMarks(){
    slidemark.style.display = 'none';
    newline.style.display = 'none';
    endspot.classList.remove('hot');
    Array.prototype.forEach.call(document.querySelectorAll('.blk .dropprev'), function(e){ e.remove(); });
    Array.prototype.forEach.call(document.querySelectorAll('.d-lift.seethru'), function(e){ e.classList.remove('seethru'); });
    Object.keys(nodes).forEach(function(id){ nodes[id].classList.remove('droptarget'); });
  }
  function slideOf(b){ return M.clamp(Math.floor((b.x + b.w / 2) / W), 0, D.st.slides - 1) + 1; }
  function blockName(b){
    var k = slideOf(b);
    if (M.isText(b)) return WORDS.nameText(String(b.text || '').replace(/\s+/g, ' ').trim().slice(0, 60), k);
    if (M.isLogo(b)) return (D.WORDS.logo ? D.WORDS.logo.name : function(k){ return 'Your logo on ' + (STORY ? 'story ' : 'slide ') + k; })(k);
    return M.isHole(b) ? WORDS.nameHole(k) : WORDS.namePhoto(b.n, k);
  }
  function draw(){
    var st = D.st, s = D.scale;
    strip.style.width = st.slides * W * s + 'px';
    strip.style.height = H * s + 'px';
    strip.style.background = st.bg;
    strip.classList.toggle('grab', st.slides > 1);
    var seen = {};
    st.blocks.forEach(function(b, i){
      var kind = D.typeOf(b), T = D.blockTypes[kind], node = nodes[b.id];
      if (node && node.dataset.kind !== kind) { node.remove(); node = null; }
      if (!node) {
        node = T.make(b); node.dataset.id = b.id; node.dataset.kind = kind; nodes[b.id] = node; strip.appendChild(node);
        node.tabIndex = 0; node.setAttribute('role', 'button');
      }
      var name = blockName(b);
      if (node.getAttribute('aria-label') !== name) node.setAttribute('aria-label', name);
      node.style.zIndex = i + 1;
      place(node, b, s);
      T.draw(node, b, s, false);
      node.classList.toggle('sel', b.id === D.sel);
      node.classList.toggle('many', D.multi.indexOf(b.id) >= 0);
      node.classList.toggle('adj', b.id === D.sel && D.adjust);
      seen[b.id] = true;
    });
    Object.keys(nodes).forEach(function(id){ if (!seen[id]) { nodes[id].remove(); delete nodes[id]; } });
    while (seams.length > st.slides - 1) seams.pop().remove();
    while (seams.length < st.slides - 1) { var sm = el('div', STORY ? 'seam story' : 'seam'); strip.appendChild(sm); seams.push(sm); }
    seams.forEach(function(sm, i){ sm.style.left = (i + 1) * W * s + 'px'; });
    while (labels.children.length > st.slides) labels.lastChild.remove();
    while (labels.children.length < st.slides) labels.appendChild(label(labels.children.length + 1));
    for (var k = 0; k < st.slides; k++) {
      var lab = labels.children[k];
      lab.style.left = (k + 0.5) * W * s + 'px';
      var lx = lab.querySelector('.labx'), lp = lab.querySelector('.labp');
      lx.hidden = st.slides <= 1; lx.disabled = D.blocked; lp.disabled = D.blocked;
    }
    drawBands(st, s);
    drawPick();
    var b = D.selected();
    if (b) {
      placeSel(b, s);
      selbox.className = 'selbox on' + (D.adjust ? ' adj' : '') + (D.blockTypes[D.typeOf(b)].fixed ? ' fixed' : '');
    } else selbox.className = 'selbox';
    if (!G || !G.on) { showFlash(); clearDropMarks(); }
    else if (G.redo) G.redo();
  }
  D.on('render', draw);
  function label(k){
    var lab = el('div', 'lab'), sp = el('span', 'slab', WORDS.slide(k));
    lab.dataset.k = String(k); sp.dataset.k = String(k);
    sp.title = WORDS.dragSlide;
    lab.appendChild(sp);
    var p = el('button', 'labp', '+'); p.type = 'button'; p.dataset.k = String(k);
    p.title = WORDS.addAfter(k); p.setAttribute('aria-label', WORDS.addAfter(k));
    lab.appendChild(p);
    var x = el('button', 'labx', '\u00d7'); x.type = 'button'; x.dataset.k = String(k);
    x.title = WORDS.removeSlide(k); x.setAttribute('aria-label', WORDS.removeSlide(k));
    lab.appendChild(x);
    return lab;
  }
  function insertSlide(at, which){
    var r = M.insertSlide(D.st, at);
    if (r.why) { lines(which, why(r)); return false; }
    if (D.setState(r.st, {sel: null, adjust: false})) { lines(which, WORDS.added(r.at + 1)); D.slidesCame(r.at, 1); D.revealSlide(r.at); }
    return true;
  }
  function removeSlide(k, which){
    var r = M.removeSlide(D.st, k - 1);
    if (r.why) { lines(which, why(r)); return false; }
    if (last && last.k >= k - 1) { if (last.k === k - 1) last = null; else last.k--; }
    if (D.setState(r.st, {sel: null, adjust: false})) lines(which, WORDS.removed(k));
    return true;
  }
  labels.addEventListener('click', function(e){
    var x = e.target.closest ? e.target.closest('button.labx, button.labp') : null;
    if (!x || !D.st || D.blocked) return;
    e.stopPropagation();
    var k = Number(x.dataset.k);
    if (x.classList.contains('labp')) insertSlide(k, 'slides'); else removeSlide(k, 'slides');
  });
  var last = null;
  document.addEventListener('pointerdown', function(e){
    if (!D.st || !D.design || !e.target.closest) return;
    var lab = e.target.closest('#labels .lab'), k;
    if (e.target.closest('#strip .blk, #strip .h, .selbox')) return;
    if (lab && e.target.closest('button')) return;
    if (lab) k = Number(lab.dataset.k) - 1;
    else if (e.target.closest('#strip')) { var r = strip.getBoundingClientRect(); k = Math.floor((e.clientX - r.left) / (W * D.scale)); }
    else return;
    if (D.selected() && e.button === 0 && !D.blocked) D.select(null);
    last = {k: M.clamp(k, 0, D.st.slides - 1), design: D.design.id};
    drawPick();
  }, true);
  D.on('design', function(){ last = null; });
  D.oneSlideAt = function(){
    var b = D.selected();
    if (b) return slideOf(b) - 1;
    return last && D.design && last.design === D.design.id && last.k < D.st.slides ? last.k : null;
  };
  var pick = null;
  function drawPick(){
    if (!D.st) return;
    if (D.selected()) last = {k: D.oneSlideAt(), design: D.design && D.design.id};
    var k = D.st.slides > 1 ? D.oneSlideAt() : null;
    if (!pick) { pick = el('div', 'pick'); pick.setAttribute('aria-hidden', 'true'); }
    if (pick.parentNode !== strip) strip.appendChild(pick);
    pick.hidden = k == null;
    if (k != null) { pick.style.left = k * W * D.scale + 'px'; pick.style.width = W * D.scale + 'px'; }
    Array.prototype.forEach.call(labels.children, function(lab, i){
      lab.classList.toggle('on', i === k);
      if (i === k) lab.setAttribute('aria-current', 'true'); else lab.removeAttribute('aria-current');
    });
  }
  D.slidesCame = function(at, k){
    if (k === 1) last = {k: at, design: D.design.id};
    else if (last && last.k >= at) last.k += k;
    drawPick();
    D.emit('slide');
  };
  function drawBands(st, s){
    var on = STORY && !!$('gridcrop') && $('gridcrop').checked, want = on ? st.slides * 2 : 0;
    while (bands.length > want) bands.pop().remove();
    while (bands.length < want) { var z = el('div', 'safe'); z.setAttribute('aria-hidden', 'true'); strip.appendChild(z); bands.push(z); }
    for (var i = 0; i < want; i++) {
      var top = i % 2 === 0, k = Math.floor(i / 2), z = bands[i], h = top ? SAFE[0] : SAFE[1];
      z.style.left = k * W * s + 'px'; z.style.width = W * s + 'px';
      z.style.top = (top ? 0 : (H - h) * s) + 'px'; z.style.height = h * s + 'px';
      z.style.fontSize = Math.max(9, 30 * s) + 'px';
      z.style.borderBottomWidth = top ? '1.5px' : '0'; z.style.borderTopWidth = top ? '0' : '1.5px';
      var words = s > 0.12 ? (top ? BANDS.top : BANDS.bottom) : '';
      if (z.textContent !== words) z.textContent = words;
    }
  }

  var g1 = D.selbar.group('sel-photo', 'Selected photo', function(kind){ return kind === 'photo'; });
  [[STORY ? 'Fill story' : 'Fill slide', 'full'], ['Across 2 slides', 'span2'], ['Top half', 'top'], ['Bottom half', 'bottom'], ['Left half', 'left'],
   ['Right half', 'right'], ['Add border', 'margin']].forEach(function(x){ if (!(STORY && x[1] === 'span2')) D.selbar.button(g1, x[0], x[1]); });
  var g2 = D.selbar.group('sel-crop', 'Crop', function(kind){ return kind === 'photo'; });
  var wholeBtn = D.selbar.button(g2, WORDS.whole, 'whole', WORDS.wholeTitle);
  wholeBtn.id = 'whole-photo';
  var adjBtn = D.selbar.button(g2, WORDS.inside, 'adjust');
  adjBtn.id = 'adjust';
  g2.appendChild(el('span', 'lbl', 'Zoom'));
  var zoomImg = el('input'); zoomImg.type = 'range'; zoomImg.id = 'zoom-img'; zoomImg.min = '100'; zoomImg.max = '300'; zoomImg.value = '100';
  zoomImg.setAttribute('aria-label', 'Zoom the photo inside its frame');
  g2.appendChild(zoomImg);
  D.selbar.button(g2, WORDS.takeOut, 'empty', 'Takes the photo out and leaves an empty frame');
  var g3 = D.selbar.group('sel-all', '', function(){ return true; });
  [[STORY ? 'Center on story' : 'Center on slide', 'center'], ['Bring forward', 'front'], ['Send back', 'back'], ['Duplicate', 'dup'], ['Remove', 'del']].forEach(function(x){ D.selbar.button(g3, x[0], x[1]); });
  var g4 = D.selbar.group('sel-slides', '', function(){ return true; });
  D.selbar.button(g4, WORDS.before, 'slidebefore', WORDS.beforeTitle);
  D.selbar.button(g4, WORDS.after, 'slideafter', WORDS.afterTitle);
  var delStory = D.selbar.button(g4, WORDS.removeThis, 'delstory', WORDS.removeTitle);
  var oneLine = el('span', 'st-only-line', WORDS.one); oneLine.id = 'only-slide'; oneLine.hidden = true;
  g4.appendChild(oneLine);
  D.selbar.button(g4, WORDS.saveOne, 'saveone', WORDS.saveOneTitle).id = 'save-one-sel';

  var mbar = el('div', 'multibar'); mbar.id = 'multibar'; mbar.hidden = true;
  var mN = el('b', '', ''); mN.id = 'multi-n'; mbar.appendChild(mN);
  function mbtn(text, act, title){ var b = el('button', 'tb', text); b.type = 'button'; b.dataset.m = act; if (title) { b.title = title; b.setAttribute('aria-label', text); } mbar.appendChild(b); return b; }
  mbtn(WORDS.even, 'even', WORDS.evenTitle); mbtn(WORDS.sameSize, 'size', WORDS.sameTitle); mbtn(WORDS.tops, 'tops'); mbtn(WORDS.removeThem, 'del'); mbtn(WORDS.done, 'done');
  mbar.appendChild(el('span', 'hint', WORDS.manyHint));
  var mLine = el('span', 'gline', ''); mLine.id = 'multi-line'; mLine.setAttribute('role', 'status'); mbar.appendChild(mLine);
  stage.insertBefore(mbar, stage.firstChild);
  function aspects(ids){
    var out = {};
    ids.forEach(function(id){ var b = M.find(D.st, id); if (b && D.typeOf(b) === 'photo' && !M.isHole(b)) { var n = D.blockTypes.photo.natural(nodes[id], b); out[id] = n.w / n.h; } });
    return out;
  }
  function doMany(a){
    var ids = D.multi.slice();
    if (ids.length < 2 || !D.st || D.blocked) return;
    if (a === 'done') { D.select(D.sel); return; }
    var next, said;
    if (a === 'even') { next = M.evenOut(D.st, ids, aspects(ids)); said = WORDS.evened; }
    else if (a === 'size') { next = M.sameSize(D.st, ids, D.sel, {textMin: D.blockTypes.text ? D.blockTypes.text.minW : 0}); said = WORDS.samed; }
    else if (a === 'tops') { next = M.lineTops(D.st, ids); said = WORDS.lined; }
    else if (a === 'del') { next = M.removeMany(D.st, ids); said = WORDS.removedThem; }
    else return;
    if (!D.setState(next, a === 'del' ? {sel: null, multi: []} : {multi: ids, adjust: false})) return;
    if (a === 'del') lines('sel', said); else D.say(mLine, said);
  }
  mbar.addEventListener('click', function(e){
    var b = e.target.closest ? e.target.closest('button[data-m]') : null;
    if (b) doMany(b.dataset.m);
  });
  D.on('render', function(){
    var n = D.multi.length;
    mbar.hidden = n < 2;
    if (n >= 2) mN.textContent = WORDS.selN(n);
    Array.prototype.forEach.call(mbar.querySelectorAll('button'), function(b){ b.disabled = !!D.blocked; });
  });
  D.doMany = doMany;

  function lines(which, text){
    D.say($('slides-line'), which === 'slides' ? text : '');
    D.selbar.line(which === 'sel' ? text : '');
    $('trayline').textContent = which === 'tray' ? text : '';
    D.say(mLine, '');
  }
  D.on('change', function(){ lines('', ''); });
  D.on('design', function(){ lines('', ''); });
  function why(r){ var w = WORDS[r.why]; return typeof w === 'function' ? w(r.slide) : (w || ''); }

  function doAct(a){
    var b = D.selected();
    if (!b) return;
    if (a === 'adjust') {
      if (D.typeOf(b) === 'photo' && !M.isHole(b)) D.select(b.id, {adjust: !D.adjust});
      return;
    }
    if (a === 'delstory') { removeSlide(slideOf(b), 'sel'); return; }
    if (a === 'slidebefore' || a === 'slideafter') { insertSlide(a === 'slidebefore' ? slideOf(b) - 1 : slideOf(b), 'sel'); return; }
    if (a === 'saveone') { if (D.saveOne) D.saveOne(slideOf(b) - 1); return; }
    if (a === 'crop') { if (D.crop) D.crop.open(); return; }
    var nat = a === 'whole' && D.typeOf(b) === 'photo' ? D.blockTypes.photo.natural(nodes[b.id], b) : null;
    var r = M.act(D.st, b.id, a, nat ? {pw: nat.w, ph: nat.h} : null);
    if (r.why) { lines('sel', why(r)); return; }
    var o = {};
    if ('sel' in r) o.sel = r.sel;
    if (a === 'empty' || a === 'whole') o.adjust = false;
    if (!D.setState(r.st, o)) { lines('', ''); return; }
    if (a === 'whole') lines('sel', WORDS.wholeDone);
    if (a === 'dup' && r.sel != null) reveal(r.sel);
  }
  $('selbar').addEventListener('click', function(e){
    var b = e.target.closest ? e.target.closest('button[data-a]') : null;
    if (!b || !D.st || D.blocked) return;
    doAct(b.dataset.a);
  });
  zoomImg.addEventListener('input', function(){
    var b = D.selected();
    if (!b || D.typeOf(b) !== 'photo' || M.isHole(b) || !nodes[b.id]) return;
    D.blockTypes.photo.draw(nodes[b.id], M.merge(b, {zoom: M.zoomTo(zoomImg.value / 100)}), D.scale, true);
  });
  zoomImg.addEventListener('change', function(){
    var b = D.selected();
    if (!b || D.typeOf(b) !== 'photo' || M.isHole(b)) { D.render(); return; }
    var z = M.zoomTo(zoomImg.value / 100);
    if (!D.setState(function(st){ return M.patch(st, b.id, {zoom: z}); })) D.render();
  });

  $('slides-minus').addEventListener('click', function(){
    if (!D.st || D.blocked) return;
    var r = M.fewerSlides(D.st);
    if (r.why) { lines('slides', why(r)); return; }
    D.setState(r.st);
  });
  $('slides-plus').addEventListener('click', function(){
    if (!D.st || D.blocked) return;
    var r = M.moreSlides(D.st);
    if (r.why) { lines('slides', why(r)); return; }
    if (D.setState(r.st)) D.slidesCame(D.st.slides - 1, 1);
    stage.scrollLeft = stage.scrollWidth;
  });
  Array.prototype.forEach.call(document.querySelectorAll('#g-bg .sw'), function(b){
    b.addEventListener('click', function(){ D.setState(function(st){ return M.setBg(st, b.dataset.c); }); });
  });
  var bgc = $('bgc');
  bgc.addEventListener('input', function(){ if (D.st && /^#[0-9a-fA-F]{6}$/.test(bgc.value)) strip.style.background = bgc.value; });
  bgc.addEventListener('change', function(){ if (!D.setState(function(st){ return M.setBg(st, bgc.value); })) D.render(); });
  bgc.addEventListener('blur', function(){ D.render(); });
  $('undo').addEventListener('click', function(){ D.undo(); });
  $('redo').addEventListener('click', function(){ D.redo(); });

  var sizeR = $('view-size');
  function room(){ return stage.clientWidth - 2 * wrap.offsetLeft; }
  function viewLow(){ return M.viewLow(room() - SPOT_GAP, (D.st ? D.st.slides : M.RULES.slides[0]) + 1); }
  function syncSize(){
    var lo = viewLow(), hi = M.RULES.view.max;
    if (Number(sizeR.min) !== lo) sizeR.min = String(lo);
    if (Number(sizeR.max) !== hi) sizeR.max = String(hi);
    var v = String(M.clamp(Math.round(view), lo, hi));
    if (sizeR.value !== v) sizeR.value = v;
  }
  function setView(px){
    if (!D.st || !(px > 0) || px === view) return;
    var old = D.scale, mid = stage.scrollLeft + stage.clientWidth / 2 - wrap.offsetLeft;
    view = px; D.scale = px / W;
    D.render();
    stage.scrollLeft = Math.max(0, mid * (D.scale / old) - stage.clientWidth / 2 + wrap.offsetLeft);
  }
  sizeR.addEventListener('input', function(){ setView(M.clamp(Number(sizeR.value) || view, M.RULES.view.min, M.RULES.view.max)); });
  sizeR.addEventListener('keydown', function(e){
    if (e.metaKey || e.ctrlKey || e.altKey || !D.st) return;
    var lo = viewLow(), to = null;
    if (e.key === 'ArrowRight' || e.key === 'ArrowUp' || e.key === 'PageUp') to = M.viewStep(view, 1, lo);
    else if (e.key === 'ArrowLeft' || e.key === 'ArrowDown' || e.key === 'PageDown') to = M.viewStep(view, -1, lo);
    else if (e.key === 'Home') to = lo;
    else if (e.key === 'End') to = M.RULES.view.max;
    if (to === null) return;
    e.preventDefault();
    setView(to);
    syncSize();
  });
  window.addEventListener('resize', function(){ if (D.st) syncSize(); });
  D.setView = setView;
  D.view = function(){ return view; };
  function snapOn(){ return $('snap').checked; }

  D.on('render', function(){
    var st = D.st, b = D.selected(), off = D.blocked;
    $('slides-count').textContent = st.slides;
    $('slides-minus').disabled = off || st.slides <= M.RULES.slides[0];
    $('slides-plus').disabled = off || st.slides >= M.RULES.slides[1];
    $('slides-minus').title = '';
    $('slides-plus').title = st.slides >= M.RULES.slides[1] ? WORDS.max : '';
    Array.prototype.forEach.call(document.querySelectorAll('#g-bg .sw'), function(x){ x.classList.toggle('on', x.dataset.c === st.bg); });
    if (document.activeElement !== bgc) bgc.value = st.bg;
    $('undo').disabled = off || !D.canUndo();
    $('redo').disabled = off || !D.canRedo();
    delStory.disabled = off || st.slides <= 1; oneLine.hidden = st.slides > 1;
    syncSize();
    D.label(adjBtn, D.adjust ? WORDS.insideDone : WORDS.inside);
    adjBtn.classList.toggle('on', D.adjust);
    var photo = !!b && D.typeOf(b) === 'photo' && !M.isHole(b);
    adjBtn.disabled = !!b && !photo;
    wholeBtn.disabled = !!b && !photo;
    zoomImg.disabled = !!b && !photo;
    zoomImg.value = String(Math.round(Math.min(3, photo ? (b.zoom || 1) : 1) * 100));
    var u = M.used(st);
    Object.keys(tiles).forEach(function(n){ tiles[n].classList.toggle('used', !!u[n]); });
  });

  function stripPoint(cx, cy){ var r = strip.getBoundingClientRect(); return {x: (cx - r.left) / D.scale, y: (cy - r.top) / D.scale}; }
  function inside(r, x, y){ return x >= r.left && x <= r.right && y >= r.top && y <= r.bottom; }
  function reveal(id){
    var b = D.st ? M.find(D.st, id) : null;
    if (!b) return;
    var s = D.scale, left = wrap.offsetLeft + b.x * s, right = wrap.offsetLeft + (b.x + b.w) * s;
    if (right - left > stage.clientWidth - 48 || left < stage.scrollLeft + 24) stage.scrollLeft = Math.max(0, left - 24);
    else if (right > stage.scrollLeft + stage.clientWidth - 24) stage.scrollLeft = right - stage.clientWidth + 24;
  }
  D.reveal = reveal;
  D.revealSlide = function(k){
    if (!D.st || !(k >= 0)) return;
    stage.scrollLeft = Math.max(0, wrap.offsetLeft + k * W * D.scale - 24);
  };
  D.firstSlide = function(){
    if (!D.st) return 0;
    var one = W * D.scale, from = stage.scrollLeft - wrap.offsetLeft, k = Math.max(0, Math.ceil(from / one - 0.02));
    if (k > D.st.slides - 1 || (k + 1) * one > from + stage.clientWidth + 1) return D.viewSlide();
    return k;
  };
  D.slideOf = function(b){ return slideOf(b) - 1; };
  D.viewSlide = function(){
    if (!D.st) return 0;
    return M.clamp(Math.floor((stage.scrollLeft + stage.clientWidth / 2 - wrap.offsetLeft) / (W * D.scale)), 0, D.st.slides - 1);
  };

  var raf = null;
  function begin(e, g){
    G = g;
    G.pid = e.pointerId; G.cx0 = G.cx = e.clientX; G.cy0 = G.cy = e.clientY;
    G.alt = e.altKey; G.shift = e.shiftKey; G.on = false; G.band = 0; G.bandAt = 0;
  }
  function edge(){
    if (!G || !G.on || stage.scrollWidth <= stage.clientWidth + 1) return false;
    var r = stage.getBoundingClientRect(), band = 0, now = Date.now();
    if (G.cy >= r.top && G.cy <= r.bottom && G.cx >= r.left - 24 && G.cx <= r.right + 24) {
      if (G.cx < r.left + EDGE) band = -1; else if (G.cx > r.right - EDGE) band = 1;
    }
    if (band !== G.band) { G.band = band; G.bandAt = now; }
    if (!band || now - G.bandAt < DWELL || now - (G.scrolledAt || 0) < 12) return false;
    var was = stage.scrollLeft;
    stage.scrollLeft = was + band * STEP;
    G.scrolledAt = now;
    return stage.scrollLeft !== was;
  }
  function tick(){
    raf = null;
    if (!G || !G.on) return;
    if (edge()) G.move();
    raf = requestAnimationFrame(tick);
  }
  function finish(cancel){
    if (!G) return;
    var g = G; G = null;
    if (raf) { cancelAnimationFrame(raf); raf = null; }
    document.body.classList.remove('d-dragging');
    if (g.clean) g.clean();
    if (!g.on) { if (!cancel && g.click) g.click(); return; }
    if (cancel) { D.render(); if (g.back) g.back(); } else g.drop();
  }
  document.addEventListener('pointermove', function(e){
    if (!G || e.pointerId !== G.pid) return;
    if (e.pointerType === 'mouse' && e.buttons === 0) { finish(true); return; }
    G.cx = e.clientX; G.cy = e.clientY; G.alt = e.altKey; G.shift = e.shiftKey;
    if (!G.on) {
      var dx = G.cx - G.cx0, dy = G.cy - G.cy0;
      if (Math.sqrt(dx * dx + dy * dy) < G.start) return;
      if (G.clickOnly) { var g = G; G = null; if (g.clean) g.clean(); return; }
      G.on = true;
      document.body.classList.add('d-dragging');
      if (G.lift) G.lift();
      if (!raf) raf = requestAnimationFrame(tick);
    }
    G.move();
    if (edge()) G.move();
  });
  document.addEventListener('pointerup', function(e){ if (G && e.pointerId === G.pid) finish(false); });
  document.addEventListener('pointercancel', function(e){ if (G && e.pointerId === G.pid) finish(true); });
  window.addEventListener('blur', function(){ finish(true); });
  document.addEventListener('visibilitychange', function(){ if (document.hidden) finish(true); });
  document.addEventListener('keydown', function(e){
    if (G && e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); finish(true); }
  }, true);

  stage.addEventListener('pointerdown', function(e){
    if (G || e.isPrimary === false || e.button !== 0 || !D.st || D.blocked) return;
    if (e.target.closest && (e.target.closest('#labels') || e.target.closest('#multibar'))) return;
    var hd = e.target.closest ? e.target.closest('.h') : null, bd = e.target.closest ? e.target.closest('.blk') : null;
    if (!hd && !bd) {
      var sr = stage.getBoundingClientRect();
      if (e.clientY - sr.top > stage.clientTop + stage.clientHeight) return;
      if (D.sel != null) D.select(null);
      if (e.target.closest && e.target.closest('#strip')) dragSlide(e, M.clamp(Math.floor(stripPoint(e.clientX, e.clientY).x / W), 0, D.st.slides - 1), null);
      return;
    }
    e.preventDefault();
    if (document.activeElement && document.activeElement !== document.body && document.activeElement.blur) document.activeElement.blur();
    var id = hd ? D.sel : Number(bd.dataset.id), b = M.find(D.st, id);
    if (!b) return;
    if (bd && !hd && (e.shiftKey || e.metaKey || e.ctrlKey)) { D.selectMore(id); return; }
    if (bd && !hd && D.multi.length > 1 && D.multi.indexOf(id) >= 0) {
      var ids = D.multi.slice(), q0 = stripPoint(e.clientX, e.clientY), next = null;
      if (D.sel !== id) D.select(id, {multi: ids});
      var showMany = function(){
        if (!next) return;
        ids.forEach(function(i){ var nb = M.find(next, i); if (nb && nodes[i]) place(nodes[i], nb, D.scale); });
        var sb = M.find(next, D.sel);
        if (sb) placeSel(sb, D.scale);
      };
      begin(e, {
        start: MOVE_START, node: null,
        move: function(){ var p = stripPoint(G.cx, G.cy); next = M.moveMany(D.st, ids, p.x - q0.x, p.y - q0.y); showMany(); },
        redo: showMany,
        drop: function(){ if (!next || !D.setState(next, {sel: id, multi: ids})) D.render(); }
      });
      return;
    }
    if (D.sel !== id || D.multi.length) D.select(id);
    var kind = D.typeOf(b), T = D.blockTypes[kind], node = nodes[id];
    var mode = hd ? 'resize' : (D.adjust && T.pan && !M.isHole(b) ? 'pan' : 'move');
    var corner = hd ? hd.dataset.h : '', b0 = M.merge(b, {}), p0 = stripPoint(e.clientX, e.clientY), res = null;
    function show(){
      if (!res) return;
      var live = M.merge(b0, res);
      place(node, live, D.scale);
      T.draw(node, live, D.scale, true);
      placeSel(live, D.scale);
      showGuides(res.gx, res.gy, res.mid);
    }
    begin(e, {
      start: MOVE_START, node: node,
      move: function(){
        var p = stripPoint(G.cx, G.cy), dx = p.x - p0.x, dy = p.y - p0.y;
        var o = {snap: snapOn() && !G.alt, thr: M.RULES.snapPx / D.scale, cthr: M.RULES.centerPx / D.scale, shift: G.shift, widthOnly: !!T.widthOnly, minW: T.minW, minH: T.minH, maxH: T.maxH};
        if (mode === 'move') res = M.move(D.st, b0, dx, dy, o);
        else if (mode === 'resize' && T.cornerScale && corner.charAt(0) !== 'm') res = M.scaleBox(b0, corner, dx, dy, {size: T.cornerScale.size, ls: T.cornerScale.ls, minW: T.minW, maxW: D.st.slides * W});
        else if (mode === 'resize') res = M.resize(D.st, b0, corner, dx, dy, o);
        else { var nat = T.natural(node, b0); res = M.pan(b0, dx, dy, nat.w, nat.h); }
        show();
      },
      redo: show,
      clean: clearGuides,
      drop: function(){
        if (!res) { D.render(); return; }
        var p = mode === 'pan' ? {ox: res.ox, oy: res.oy} : mode === 'move' ? {x: res.x, y: res.y} : {x: res.x, y: res.y, w: res.w, h: res.h};
        if (mode === 'resize' && res.size != null) { p.size = res.size; p.ls = res.ls; }
        if (!D.setState(function(st){ return M.patch(st, b0.id, p); })) D.render();
      }
    });
  });
  var moveover = null, OFF = 40;
  var still = window.matchMedia ? window.matchMedia('(prefers-reduced-motion: reduce)') : null;
  function glide(list){
    if ((still && still.matches) || !strip.animate) return;
    list.map(function(x){ return x[1] - x[0].getBoundingClientRect().left; }).forEach(function(dx, i){
      if (Math.abs(dx) < 1) return;
      var own = list[i][2];
      list[i][0].animate([{transform: own + ' translateX(' + dx + 'px)'}, {transform: own || 'none'}], {duration: 180, easing: 'ease-out'});
    });
  }
  function dragSlide(e, si, sp){
    var g = M.slideGroups(D.st), n = D.st.slides, from = -1;
    g.forEach(function(x, i){ if (si >= x[0] && si <= x[1]) from = i; });
    if (from < 0 || g.length < 2) return;
    var home = g.map(function(x, i){ return i; }), order = home.slice(), x0 = stripPoint(e.clientX, e.clientY).x;
    var piece = {}, dividers = [], card = null, was = null;
    function wide(i){ return g[i][1] - g[i][0] + 1; }
    function pieceAt(k){ for (var i = 0; i < g.length; i++) { if (k >= g[i][0] && k <= g[i][1]) return i; } return -1; }
    function starts(){ var at = 0, out = []; order.forEach(function(i){ out[i] = at; at += wide(i); }); return out; }
    function off(){ var r = stage.getBoundingClientRect(); return G.cy < r.top - OFF || G.cy > r.bottom + OFF || G.cx < 0 || G.cx > window.innerWidth; }
    function each(f){
      Object.keys(nodes).forEach(function(id){ if (piece[id] != null) f(nodes[id], piece[id], ''); });
      bands.forEach(function(z, i){ f(z, pieceAt(Math.floor(i / 2)), ''); });
      Array.prototype.forEach.call(labels.children, function(lab, k){ f(lab, pieceAt(k), 'translateX(-50%)', k); });
    }
    function show(){
      var s = D.scale, x = stripPoint(G.cx, G.cy).x, at, p, r, l;
      if (off()) order = home.slice();
      else for (;;) {
        at = starts(); p = order.indexOf(from); r = order[p + 1]; l = order[p - 1];
        if (r != null && x > (at[r] + wide(r) / 2) * W) { order[p] = r; order[p + 1] = from; }
        else if (l != null && x < (at[l] + wide(l) / 2) * W) { order[p] = l; order[p - 1] = from; }
        else break;
      }
      at = starts();
      var dx = M.clamp(x - x0, -g[from][0] * W, (n - 1 - g[from][1]) * W) * s;
      each(function(t, i, own, k){
        var by = i === from ? dx : (at[i] - g[i][0]) * W * s;
        t.style.transform = by ? (own ? 'translateX(calc(-50% + ' + by + 'px))' : 'translateX(' + by + 'px)') : '';
        if (k != null) { var w = WORDS.slide(at[i] + k - g[i][0] + 1), sl = t.querySelector('.slab'); if (sl.textContent !== w) sl.textContent = w; }
      });
      D.st.blocks.forEach(function(b, i){ if (nodes[b.id] && piece[b.id] === from) nodes[b.id].style.zIndex = 8501 + i; });
      bands.forEach(function(z, i){ z.style.zIndex = pieceAt(Math.floor(i / 2)) === from ? '' : '8300'; });
      card.style.left = g[from][0] * W * s + 'px'; card.style.width = wide(from) * W * s + 'px';
      card.style.top = strip.offsetTop + 'px'; card.style.height = H * s + 'px';
      card.style.transform = 'translateX(' + dx + 'px)';
      dividers.forEach(function(d, k){
        var here = k === at[from] || k === at[from] + wide(from);
        d.hidden = !(here || (k > 0 && k < n && at.indexOf(k) >= 0));
        d.classList.toggle('here', here);
        d.style.left = k * W * s + 'px'; d.style.top = (strip.offsetTop - 22) + 'px'; d.style.height = (H * s + 22) + 'px';
      });
    }
    begin(e, {
      start: 6,
      lift: function(){
        if (!moveover) { moveover = el('div', 'over moveover'); over.parentNode.appendChild(moveover); }
        for (var k = 0; k <= n; k++) { dividers.push(el('div', 'divider')); moveover.appendChild(dividers[k]); }
        card = el('div', 'slidecard'); card.style.background = D.st.bg; moveover.appendChild(card);
        D.st.blocks.forEach(function(b){ piece[b.id] = pieceAt(M.slideOf(b, n)); });
        each(function(t, i){ t.classList.toggle('held', i === from); });
        document.body.classList.add('d-sliding');
        if (sp) sp.classList.add('dragging');
      },
      move: show, redo: show,
      clean: function(){
        if (!card) return;
        was = [];
        each(function(t, i, own, k){ was.push([t, t.getBoundingClientRect().left, own, i, k]); });
        document.body.classList.remove('d-sliding');
        each(function(t, i, own, k){ t.style.transform = ''; t.classList.remove('held'); if (k != null) t.querySelector('.slab').textContent = WORDS.slide(k + 1); });
        bands.forEach(function(z){ z.style.zIndex = ''; });
        dividers.forEach(function(d){ d.remove(); });
        card.remove();
        if (sp) sp.classList.remove('dragging');
      },
      back: function(){ if (was) glide(was); },
      drop: function(){
        var p = order.indexOf(from), ns = M.moveGroup(D.st, from, p > from ? p + 1 : p);
        if (ns) last = {k: starts()[from] + si - g[from][0], design: D.design.id};
        if (!ns) D.render();
        else if (D.setState(ns, {sel: null, adjust: false})) {
          lines('slides', WORDS.moved(wide(from), g[from][0] + 1));
          var at = starts();
          was.forEach(function(x){ if (x[4] != null) x[0] = labels.children[at[x[3]] + x[4] - g[x[3]][0]]; });
        }
        glide(was);
      }
    });
  }
  labels.addEventListener('pointerdown', function(e){
    if (G || e.isPrimary === false || e.button !== 0 || !D.st || D.blocked) return;
    var sp = e.target.closest ? e.target.closest('span.slab') : null;
    if (!sp || (e.target.closest && e.target.closest('button'))) return;
    e.preventDefault();
    if (document.activeElement && document.activeElement !== document.body && document.activeElement.blur) document.activeElement.blur();
    dragSlide(e, Number(sp.dataset.k) - 1, sp);
  });
  strip.addEventListener('focusin', function(e){
    var bd = e.target.closest ? e.target.closest('.blk') : null;
    if (!bd || G || !D.st || D.blocked) return;
    var id = Number(bd.dataset.id);
    if (D.sel !== id && M.find(D.st, id)) { D.select(id); reveal(id); }
  });
  strip.addEventListener('keydown', function(e){
    if (e.key !== 'Enter' || e.metaKey || e.ctrlKey || e.altKey || !D.st || D.blocked || D.keysOff()) return;
    var bd = e.target.closest ? e.target.closest('.blk') : null, b = bd ? M.find(D.st, Number(bd.dataset.id)) : null;
    if (!b) return;
    var T = D.blockTypes[D.typeOf(b)];
    if (T.dblclick) { e.preventDefault(); D.select(b.id); T.dblclick(b); }
    else if (T.pan && !M.isHole(b)) { e.preventDefault(); D.select(b.id, {adjust: !D.adjust}); }
  });
  strip.addEventListener('dblclick', function(e){
    if (!D.st || D.blocked) return;
    var bd = e.target.closest ? e.target.closest('.blk') : null;
    var b = bd ? M.find(D.st, Number(bd.dataset.id)) : D.selected();
    if (!b) return;
    var kind = D.typeOf(b), T = D.blockTypes[kind];
    if (T.dblclick) { D.select(b.id); T.dblclick(b); return; }
    if (!T.pan || M.isHole(b)) return;
    D.select(b.id, {adjust: D.sel === b.id ? !D.adjust : true});
  });
  strip.addEventListener('wheel', function(e){
    var b = D.selected();
    if (!D.adjust || !b || D.typeOf(b) !== 'photo' || M.isHole(b) || D.blocked) return;
    e.preventDefault();
    if (!e.deltaY) return;
    D.setState(function(st){ return M.patch(st, b.id, {zoom: M.zoomBy(b.zoom, e.deltaY)}); }, {undo: 'zoom:' + b.id});
  }, {passive: false});
  stage.addEventListener('wheel', function(e){
    if (e.defaultPrevented || e.ctrlKey || Math.abs(e.deltaX) > Math.abs(e.deltaY)) return;
    if (stage.scrollWidth <= stage.clientWidth + 1) return;
    var was = stage.scrollLeft;
    stage.scrollLeft = was + e.deltaY;
    if (stage.scrollLeft !== was) e.preventDefault();
  }, {passive: false});

  var clip = null, toastEl = null, toastT = null;
  function toast(words){
    if (!toastEl) { toastEl = el('div', 'd-toast'); toastEl.setAttribute('role', 'status'); document.body.appendChild(toastEl); }
    toastEl.textContent = words; toastEl.classList.add('on');
    clearTimeout(toastT); toastT = setTimeout(function(){ toastEl.classList.remove('on'); }, 1400);
  }
  function copySel(){
    if (!D.st || D.blocked) return false;
    var hs = window.getSelection ? window.getSelection() : null;
    if (hs && !hs.isCollapsed && String(hs).length) return false;
    var ids = D.multi.length > 1 ? D.multi.slice() : (D.sel != null ? [D.sel] : []);
    var list = ids.map(function(i){ return M.find(D.st, i); }).filter(Boolean);
    if (!list.length) return false;
    clip = {blocks: list.map(function(b){ return M.copy(b); }), from: slideOf(list[0]) - 1};
    toast(WORDS.copied(list.length, list.length === 1 && M.isText(list[0])));
    return true;
  }
  function pasteClip(){
    if (!clip || !D.st || D.blocked) return false;
    var st = D.st, to = D.oneSlideAt(), TT = window.DesignType;
    if (to == null) to = D.firstSlide();
    var texts = clip.blocks.filter(M.isText).length;
    if (st.blocks.length + clip.blocks.length > M.RULES.blocks) { toast(WORDS.many); return true; }
    if (texts && TT && st.blocks.filter(M.isText).length + texts > TT.RULES.texts) { toast(WORDS.type && WORDS.type.manyTexts ? WORDS.type.manyTexts(TT.RULES.texts) : WORDS.many); return true; }
    var shift = (to - clip.from) * W, off = 0, blocks = st.blocks.slice(), made = [], id = M.nextId(st);
    function taken(o){ return clip.blocks.some(function(b){ return blocks.some(function(x){ return Math.abs(x.x - (b.x + shift + o)) < 2 && Math.abs(x.y - (b.y + o)) < 2; }); }); }
    while (taken(off) && off < 10 * M.RULES.dup) off += M.RULES.dup;
    clip.blocks.forEach(function(b){
      var c = M.clampXY(b.x + shift + off, b.y + off, b.w, b.h, st.slides);
      var nb = M.merge(M.copy(b), {id: id++, x: M.r2(c.x), y: M.r2(c.y)});
      blocks.push(nb); made.push(nb.id);
    });
    var opts = made.length > 1 ? {sel: made[made.length - 1], multi: made} : {sel: made[0], adjust: false};
    if (D.setState(M.merge(st, {blocks: blocks}), opts)) { toast(WORDS.pasted(made.length)); reveal(made[made.length - 1]); }
    return true;
  }

  document.addEventListener('keydown', function(e){
    if (G || !D.st || D.keysOff()) return;
    var t = e.target, tag = (t && t.tagName) || '', type = (t && t.type) || '';
    var range = tag === 'INPUT' && type === 'range';
    if (tag === 'TEXTAREA' || tag === 'SELECT' || (t && t.isContentEditable) || (tag === 'INPUT' && !/^(range|checkbox|radio|color|button)$/.test(type))) return;
    if ((e.metaKey || e.ctrlKey) && !e.shiftKey && !e.altKey && (e.key === 'z' || e.key === 'Z')) { e.preventDefault(); D.undo(); return; }
    if ((e.metaKey || e.ctrlKey) && e.shiftKey && !e.altKey && (e.key === 'z' || e.key === 'Z')) { e.preventDefault(); D.redo(); return; }
    if ((e.metaKey || e.ctrlKey) && !e.shiftKey && !e.altKey && (e.key === 'y' || e.key === 'Y')) { e.preventDefault(); D.redo(); return; }
    if ((e.metaKey || e.ctrlKey) && !e.shiftKey && !e.altKey && (e.key === 'c' || e.key === 'C')) { if (copySel()) e.preventDefault(); return; }
    if ((e.metaKey || e.ctrlKey) && !e.shiftKey && !e.altKey && (e.key === 'v' || e.key === 'V')) { if (pasteClip()) e.preventDefault(); return; }
    if (e.metaKey || e.ctrlKey || e.altKey) return;
    if ((e.key === 'Enter' || e.key === ' ') && t && t.classList && t.classList.contains('th')) { e.preventDefault(); tapPhoto(Number(t.dataset.n)); return; }
    var b = D.selected();
    if (!b || D.blocked) return;
    if (e.key === 'Escape') { if (D.multi.length > 1) D.select(D.sel); else D.select(null); return; }
    if (range) return;
    if (e.key === 'Backspace' || e.key === 'Delete') { e.preventDefault(); if (D.multi.length > 1) doMany('del'); else doAct('del'); return; }
    var step = e.shiftKey ? M.RULES.nudgeBig : M.RULES.nudge;
    var mv = {ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step]}[e.key];
    if (!mv) return;
    e.preventDefault();
    D.setState(function(st){ return M.nudge(st, b.id, mv[0], mv[1]); }, {undo: 'nudge:' + b.id + ':' + e.key, fresh: !e.repeat});
    flashCentered(b.id);
  });
  function tilePic(t, p){
    var img = t.querySelector('img');
    if (p.have) {
      if (!img) { img = document.createElement('img'); img.alt = ''; img.decoding = 'async'; img.loading = 'lazy'; t.insertBefore(img, t.firstChild); }
      var u = D.photoUrl(p.n, 's');
      if (img.getAttribute('src') !== u) img.setAttribute('src', u);
    }
    t.classList.toggle('cantread', !p.have && !!p.missing);
  }
  function tile(p){
    var t = el('div', 'th' + (p.way === 'wide' ? ' wide' : ''));
    t.dataset.n = p.n; t.tabIndex = 0;
    t.setAttribute('role', 'button'); t.setAttribute('aria-label', 'Photo ' + p.n);
    t.appendChild(el('span', 'num', '#' + p.n));
    t.appendChild(el('span', 'cant', WORDS.cantRead));
    t.appendChild(el('span', 'tick', '✓'));
    var big = el('button', 'see', '⤢'); big.type = 'button';
    big.title = WORDS.bigger; big.setAttribute('aria-label', WORDS.biggerN(p.n));
    t.appendChild(big);
    tilePic(t, p);
    tiles[p.n] = t;
    return t;
  }
  D.tile = tile;
  function buildTray(){
    thumbs.textContent = ''; tiles = {};
    var frag = document.createDocumentFragment();
    D.S.photos.forEach(function(p){ frag.appendChild(tile(p)); });
    thumbs.appendChild(frag);
    $('trayname').textContent = WORDS.allPhotos(D.S.total);
  }
  D.on('adopt', function(a){
    if (a.rebuild) { Object.keys(nodes).forEach(function(id){ nodes[id].remove(); }); nodes = {}; ready = {}; asked = {}; buildTray(); }
    else D.S.photos.forEach(function(p){ if (tiles[p.n]) tilePic(tiles[p.n], p); });
    if (!view) {
      view = M.viewStart(room(), window.innerHeight);
      D.scale = view / W;
    }
  });
  D.on('photos', function(){ D.S.photos.forEach(function(p){ if (tiles[p.n]) tilePic(tiles[p.n], p); }); });
  D.on('photos-added', function(fresh){
    var frag = document.createDocumentFragment();
    fresh.forEach(function(p){ if (!tiles[p.n]) frag.appendChild(tile(p)); });
    thumbs.appendChild(frag);
    $('trayname').textContent = WORDS.allPhotos(D.S.total);
  });

  function clickPhoto(n){
    if (!D.st || D.blocked || !D.by[n]) return;
    var r = M.clickPhoto(D.st, D.sel, n, D.oneSlideAt());
    if (r.why) { lines('tray', why(r)); return; }
    var added = D.sel == null || r.sel !== D.sel;
    if (!D.setState(r.st, {sel: added && !CLICK_ADD_SELECTS ? null : r.sel})) lines('', '');
    else putAt(n, r.sel);
    reveal(r.sel);
  }
  D.clickPhoto = clickPhoto;
  function putInSelected(n){
    if (!D.st || D.blocked || !D.by[n]) return;
    var b = D.selected();
    if (!b || !M.isFrame(b)) { clickPhoto(n); return; }
    if (!D.setState(M.swapPhoto(D.st, b.id, n), {sel: b.id})) lines('', '');
    else putAt(n, b.id);
    reveal(b.id);
  }
  D.putInSelected = putInSelected;
  var put = [];
  function putAt(n, id){ if (id != null) put.push({n: n, id: id}); if (put.length > 200) put.shift(); }
  D.on('design', function(){ put = []; });
  function placedFrame(n){
    for (var i = put.length - 1; i >= 0; i--) {
      var b = M.find(D.st, put[i].id);
      if (put[i].n === n && M.isFrame(b) && b.n === n) return b.id;
    }
    var last = null;
    D.st.blocks.forEach(function(b){ if (M.isFrame(b) && b.n === n && (last == null || b.id > last)) last = b.id; });
    return last;
  }
  function tapPhoto(n){
    if (!D.st || D.blocked || !D.by[n]) return;
    var id = placedFrame(n);
    if (id == null) { clickPhoto(n); return; }
    var r = M.act(D.st, id, 'empty');
    if (!D.setState(r.st, {sel: id, adjust: false})) { lines('', ''); return; }
    reveal(id);
  }
  var CLICK_WAIT = 230, clickT = null;
  var clickN = null;
  var did = null, before = null;
  function tapNow(n){
    var was = D.st, left = stage.scrollLeft;
    tapPhoto(n);
    did = D.st !== was ? {n: n, st: D.st, left: left} : null;
  }
  function takeBackFirst(n){
    var b = before;
    if (b && b.n === n && D.st === b.st && D.takeBack()) stage.scrollLeft = b.left;
  }
  function clickLater(n){
    before = did; did = null;
    if (clickT && clickN != null && clickN !== n) { clearTimeout(clickT); clickT = null; tapPhoto(clickN); }
    clickN = n;
    clearTimeout(clickT);
    clickT = setTimeout(function(){ clickT = null; tapNow(n); }, CLICK_WAIT);
  }
  function seeBig(n){ clearTimeout(clickT); clickT = null; if (D.big) D.big.open(n); }
  thumbs.addEventListener('dblclick', function(e){
    var t = e.target.closest ? e.target.closest('.th') : null;
    if (!t) return;
    e.preventDefault();
    clearTimeout(clickT); clickT = null;
    if (!e.target.closest('.see')) takeBackFirst(Number(t.dataset.n));
    seeBig(Number(t.dataset.n));
  });
  thumbs.addEventListener('click', function(e){
    var big = e.target.closest ? e.target.closest('.see') : null, t = big ? big.closest('.th') : null;
    if (t) seeBig(Number(t.dataset.n));
  });
  thumbs.addEventListener('pointerdown', function(e){
    if (G || e.isPrimary === false || e.button !== 0 || !D.st) return;
    if (e.target.closest && e.target.closest('.see')) return;
    var t = e.target.closest ? e.target.closest('.th') : null;
    if (!t) return;
    var n = Number(t.dataset.n), touch = e.pointerType === 'touch', lift = null, say = null, target = null, ox = 0, oy = 0;
    if (!D.by[n]) return;
    if (!touch) e.preventDefault();
    function show(){
      lift.style.transform = 'translate(' + (G.cx - ox * 1.06) + 'px,' + (G.cy - oy * 1.06) + 'px) scale(1.06)';
      clearDropMarks();
      target = null;
      var text = '';
      if (!endspot.disabled && inside(endspot.getBoundingClientRect(), G.cx, G.cy)) {
        target = {kind: 'newslide', at: D.st.slides};
        endspot.classList.add('hot'); text = WORDS.newSlideEnd;
      } else if (inside(stage.getBoundingClientRect(), G.cx, G.cy)) {
        var p = stripPoint(G.cx, G.cy);
        target = M.dropAt(D.st, p.x, p.y);
        var kk = Math.round(p.x / W);
        if (kk >= 1 && kk <= D.st.slides - 1 && Math.abs(p.x - kk * W) < W * 0.09 && p.y >= 0 && p.y <= H && !M.crosses(D.st, kk)) target = {kind: 'newslide', at: kk};
        if (target && target.kind === 'frame' && nodes[target.id]) {
          var fn = nodes[target.id], src = t.querySelector('img'), pv = fn.querySelector('.dropprev');
          fn.classList.add('droptarget');
          if (src && src.getAttribute('src')) {
            if (!pv) { pv = document.createElement('img'); pv.className = 'dropprev'; pv.alt = ''; fn.appendChild(pv); }
            if (pv.getAttribute('src') !== src.getAttribute('src')) pv.setAttribute('src', src.getAttribute('src'));
          }
          lift.classList.add('seethru');
          var tb = M.find(D.st, target.id);
          text = tb && tb.n != null ? WORDS.swapFrame : WORDS.intoFrame;
        }
        else if (target && target.kind === 'newslide') {
          newline.style.left = target.at * W * D.scale + 'px'; newline.style.display = 'block';
          text = WORDS.newSlideHere;
        }
        else if (target) {
          slidemark.style.left = target.i * W * D.scale + 'px'; slidemark.style.width = W * D.scale + 'px'; slidemark.style.display = 'block';
          text = WORDS.ontoSlide(target.i + 1);
        }
      }
      say.textContent = text; say.classList.toggle('on', !!text);
    }
    begin(e, {
      start: TRAY_START, clickOnly: touch || D.blocked,
      lift: function(){
        var r = t.getBoundingClientRect();
        ox = G.cx0 - r.left; oy = G.cy0 - r.top;
        document.body.classList.add('d-lifting');
        lift = el('div', 'd-lift');
        lift.style.width = r.width + 'px'; lift.style.height = r.height + 'px';
        var pic = el('div', 'pic'), src = t.querySelector('img');
        if (src && src.getAttribute('src')) { var c = document.createElement('img'); c.alt = ''; c.src = src.getAttribute('src'); pic.appendChild(c); }
        say = el('span', 'say');
        lift.appendChild(pic); lift.appendChild(say);
        document.body.appendChild(lift);
        t.classList.add('dragging');
      },
      move: show, redo: show,
      clean: function(){ document.body.classList.remove('d-lifting'); if (lift) lift.remove(); t.classList.remove('dragging'); clearDropMarks(); },
      click: function(){ clickLater(n); },
      drop: function(){
        if (!target || D.blocked) { D.render(); return; }
        if (target.kind === 'newslide') {
          var rn = M.newSlideWith(D.st, n, target.at);
          if (rn.why) { lines('tray', why(rn)); D.render(); return; }
          if (D.setState(rn.st, {sel: rn.sel})) { putAt(n, rn.sel); D.revealSlide(target.at); }
          return;
        }
        if (target.kind === 'frame') {
          if (!D.setState(function(st){ return M.swapPhoto(st, target.id, n); })) D.render();
          else putAt(n, target.id);
          return;
        }
        var r = M.addPhoto(D.st, n, target.i);
        if (r.why) { lines('tray', why(r)); D.render(); return; }
        if (D.setState(r.st, {sel: r.sel})) putAt(n, r.sel);
      }
    });
  });

})();
"""
