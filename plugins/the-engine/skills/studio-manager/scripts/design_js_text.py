#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""

DESIGN_TEXT_JS = r"""
(function(){
  'use strict';
  var D = window.Designer, M = D.M, T = window.DesignType, $ = D.$, el = D.el, STORY = D.STORY;

  var TW = D.WORDS.type = {
    addText: '+ Add text',
    group: 'Text', words: 'The words', wordsHint: 'Type your words',
    size: 'Size', sizeLabel: 'Text size', sizeNumber: 'Text size, as a number',
    bold: 'Bold', italic: 'Italic', upper: 'All capitals',
    left: 'Left', center: 'Center', right: 'Right',
    spacing: 'Spacing', spacingLabel: 'Space between letters', lines: 'Lines', linesLabel: 'Space between lines',
    color: 'Color', colorLabel: 'Text color',
    noBold: 'This font has no bold.',
    hint: 'Text. Type in the box next to “Text” here, or double-click the words. Drag to move it, or pull a side to make it wider or narrower.',
    hintFallback: function(font){ return 'This text is showing in Georgia for now, because “' + font + '” couldn’t be loaded. You can still type, move and style it.'; },
    manyTexts: function(k){ return 'A design holds up to ' + k + ' text boxes. Remove one first.'; },
    fontButton: 'Choose a font', search: 'Search, or type any Google font', searchLabel: 'Search fonts',
    yours: 'Yours', ownTag: 'works offline',
    loadFrom: function(name){ return 'Load “' + name + '” from Google Fonts'; },
    loading: 'Loading...',
    notFound: function(name){ return 'Couldn’t find “' + name + '” on Google Fonts. Check the spelling.'; },
    noNet: 'Can’t reach Google Fonts right now. Check the internet and try again.',
    pickerOffline: 'No internet right now. The fonts marked “works offline” still work. The others need the internet.',
    offline: function(names){ return 'No internet right now, so ' + list(names) + (names.length === 1 ? ' is' : ' are') + ' showing as Georgia. ' + (names.length === 1 ? 'It' : 'They') + ' will come back when you’re online.'; },
    cantLoad: function(names){ return 'Couldn’t load ' + list(names) + ' from Google Fonts, so ' + (names.length === 1 ? 'it is' : 'they are') + ' showing as Georgia. Pick another font for that text.'; },
    fallbackNow: function(names){ return 'Couldn’t load ' + list(names) + ' just now, so ' + (names.length === 1 ? 'it is' : 'they are') + ' showing as Georgia.'; },
    look: 'Look', plain: 'Plain', box: 'Box', neon: 'Neon', boxColor: 'Box color'
  };
  D.storyWords(TW);
  function list(names){
    var q = names.map(function(n){ return '“' + n + '”'; });
    return q.length <= 1 ? q.join('') : q.slice(0, -1).join(', ') + ' and ' + q[q.length - 1];
  }

  var fam = {};
  var info = {};
  var ownFaces = {};
  var registered = false;
  var epoch = 0;
  var net = null;
  var netAsking = false;
  var seen = {};
  var tried = {}, nTried = 0;
  var GIVE_UP = 12000;
  var MC = document.createElement('canvas').getContext('2d');

  function fontsOf(){ return (D.S && D.S.fonts) || {groups: [], yours: [], faces: []}; }
  function nickOf(name){ var n = fontsOf().nicks || {}; return Object.prototype.hasOwnProperty.call(n, name) && typeof n[name] === 'string' ? n[name] : ''; }
  function learn(){
    info = {};
    (fontsOf().groups || []).forEach(function(g){ (g.fonts || []).forEach(function(f){ if (T.fontOk(f.name)) info[f.name] = {own: f.own === true, weights: typeof f.weights === 'string' ? f.weights : ''}; }); });
    if (registered || !window.FontFace || !document.fonts) return;
    registered = true;
    (fontsOf().faces || []).forEach(function(f){
      if (!T.fontOk(f.family) || !/^[A-Za-z0-9-]{1,60}$/.test(f.file || '')) return;
      try {
        var face = new FontFace(f.family, 'url("/design-font-file?f=' + f.file + '")', {weight: String(f.weight === 700 ? 700 : 400), style: f.style === 'italic' ? 'italic' : 'normal'});
        document.fonts.add(face);
        (ownFaces[f.family] = ownFaces[f.family] || []).push({weight: f.weight === 700 ? 700 : 400, style: f.style === 'italic' ? 'italic' : 'normal', face: face});
      } catch (e) {}
    });
  }
  function settle(name, f, state, bold){
    if (f.state === state) return;
    if (f.state === 'ok') return;
    f.state = state;
    if (bold != null) f.bold = bold;
    clearTimeout(f.cap);
    if (state === 'ok' && f.google) net = true;
    var w = f.wait || [];
    f.wait = [];
    bump();
    w.forEach(function(fn){ fn(state); });
  }
  function hasFace(name, weight){
    var yes = false;
    try { document.fonts.forEach(function(x){ if (String(x.family).replace(/^["']|["']$/g, '') === name && String(x.weight) === String(weight)) yes = true; }); } catch (e) {}
    return yes;
  }
  function start(name, f){
    f.cap = setTimeout(function(){ if (f.state === 'loading') settle(name, f, 'failed'); }, GIVE_UP);
    var no = function(){ Promise.resolve().then(function(){ settle(name, f, 'failed'); }); };
    var i = info[name];
    if (i && i.own) {
      var faces = ownFaces[name] || [];
      var first = faces.filter(function(x){ return x.weight === 400 && x.style === 'normal'; })[0] || faces[0];
      if (!first) { no(); return; }
      first.face.load().then(function(){ settle(name, f, 'ok', faces.some(function(x){ return x.weight === 700; })); }, function(){ settle(name, f, 'failed'); });
      return;
    }
    f.google = true;
    var asks = i ? [i.weights] : ['400;700', ''];
    (function go(k){
      var href = T.googleHref(fontsOf().google, name, asks[k]);
      if (!href) { no(); return; }
      var l = document.createElement('link');
      l.rel = 'stylesheet'; l.href = href;
      l.onload = function(){
        document.fonts.load('400 40px "' + name + '"', 'Aa').then(function(got){
          if (got && got.length) settle(name, f, 'ok', hasFace(name, 700));
          else { l.remove(); settle(name, f, 'failed'); }
        }, function(){ l.remove(); settle(name, f, 'failed'); });
      };
      l.onerror = function(){ l.remove(); if (k + 1 < asks.length) go(k + 1); else settle(name, f, 'failed'); };
      document.head.appendChild(l);
    })(0);
  }
  function want(name){
    if (!T.fontOk(name)) return 'failed';
    if (name === T.RULES.fallback) return 'ok';
    var f = fam[name];
    if (!f) { f = fam[name] = {state: 'loading', bold: false, google: false, wait: []}; start(name, f); }
    return f.state;
  }
  function stateOf(name){ return name === T.RULES.fallback ? 'ok' : fam[name] ? fam[name].state : 'none'; }
  function settled(name){
    return new Promise(function(ok){
      var s = want(name);
      if (s !== 'loading') { ok(s); return; }
      fam[name].wait.push(ok);
    });
  }
  function hasBold(name){
    var i = info[name];
    if (i && !i.own) return i.weights.indexOf('700') >= 0;
    if (i && i.own) return (ownFaces[name] || []).some(function(x){ return x.weight === 700; });
    return !!(fam[name] && fam[name].state === 'ok' && fam[name].bold);
  }
  function retry(){
    var any = false;
    Object.keys(fam).forEach(function(n){ if (fam[n].state === 'failed') { delete fam[n]; any = true; } });
    Object.keys(tried).forEach(function(k){ if (tried[k] === 'bad') { delete tried[k]; any = true; } });
    if (any) net = null;
    return any;
  }
  function askNet(){
    if (netAsking) return;
    var href = T.googleHref(fontsOf().google, 'Inter', '');
    if (!href) { net = false; return; }
    netAsking = true;
    var l = document.createElement('link');
    l.rel = 'stylesheet'; l.media = 'print'; l.href = href + '&text=' + Date.now().toString(36);
    var done = function(v){ l.remove(); netAsking = false; net = v; bump(); netWait.splice(0).forEach(function(fn){ fn(v); }); };
    l.onload = function(){ done(true); };
    l.onerror = function(){ done(false); };
    document.head.appendChild(l);
  }
  var netWait = [];
  function reach(){ return new Promise(function(ok){ if (net !== null) { ok(net); return; } netWait.push(ok); askNet(); }); }

  function status(b){
    if (!T.fontOk(b.font)) return 'fallback';
    var s = want(b.font);
    if (s === 'loading') return 'wait';
    if (s === 'failed') return 'fallback';
    if (b.font === T.RULES.fallback) return 'ready';
    var fs = T.fontString(b, 40), text = T.shown(b) || 'Aa', key = fs + '\u0001' + text, ok = true;
    try { ok = document.fonts.check(fs, text); } catch (e) { ok = true; }
    if (ok) { seen[fs] = true; return 'ready'; }
    if (tried[key] === 'bad') return 'fallback';
    if (tried[key] === 'done') { seen[fs] = true; return 'ready'; }
    if (!tried[key]) {
      if (nTried > 300) { tried = {}; nTried = 0; }
      tried[key] = 'going'; nTried += 1;
      document.fonts.load(fs, text).then(function(){ tried[key] = 'done'; bump(); }, function(){ tried[key] = 'bad'; bump(); });
    }
    return seen[fs] ? 'ready' : 'wait';
  }
  function fellBack(st){
    var out = [];
    ((st || D.st || {}).blocks || []).forEach(function(b){ if (M.isText(b) && status(b) === 'fallback' && out.indexOf(b.font) < 0) out.push(b.font); });
    return out;
  }
  function ready(st, o){
    st = st || D.st;
    if (o && o.retry && retry()) bump();
    var jobs = ((st || {}).blocks || []).filter(M.isText).map(function(b){
      if (!T.fontOk(b.font)) return Promise.resolve();
      return settled(b.font).then(function(s){
        if (s !== 'ok' || b.font === T.RULES.fallback) return null;
        var fs = T.fontString(b, 40), text = T.shown(b) || 'Aa', key = fs + '\u0001' + text;
        return document.fonts.load(fs, text).then(function(){ if (tried[key] !== 'done') { tried[key] = 'done'; } }, function(){ tried[key] = 'bad'; });
      });
    });
    return Promise.all(jobs).then(function(){
      bump();
      return {ready: true, fellBack: fellBack(st)};
    });
  }

  function likePage(ctx, b){
    ctx.font = T.fontString(b, b.size);
    try { ctx.letterSpacing = (b.ls || 0) + 'px'; } catch (e) {}
    try { ctx.fontKerning = 'normal'; } catch (e) {}
    try { ctx.textRendering = 'optimizeLegibility'; } catch (e) {}
  }
  function measurer(b){
    likePage(MC, b);
    return function(s){ return MC.measureText(s).width; };
  }
  var cache = {}, cacheN = 0, cacheAt = -1;
  function layoutOf(b){
    if (cacheAt !== epoch || cacheN > 400) { cache = {}; cacheN = 0; cacheAt = epoch; }
    var k = T.sig(b), L = cache[k];
    if (L) return L;
    L = T.layout(b, measurer(b));
    var m = MC.measureText('Hg');
    L.base = typeof m.fontBoundingBoxAscent === 'number' && typeof m.fontBoundingBoxDescent === 'number'
      ? T.baseline(L.lh, m.fontBoundingBoxAscent, m.fontBoundingBoxDescent) : null;
    cache[k] = L; cacheN += 1;
    return L;
  }
  function colorOf(b){ return /^#[0-9a-fA-F]{6}$/.test(b.color || '') ? b.color : T.RULES.fresh.dark; }
  function boxOf(b){ return /^#[0-9a-fA-F]{6}$/.test(b.boxColor || '') ? b.boxColor : '#ffffff'; }
  function lookOf(b){ return STORY && (b.look === 'box' || b.look === 'neon') ? b.look : 'plain'; }
  function drawText(ctx, b, offsetX, offsetY){
    var L = layoutOf(b), x0 = b.x - (offsetX || 0), y0 = b.y - (offsetY || 0), look = lookOf(b);
    ctx.save();
    likePage(ctx, b);
    if (look === 'box') {
      var pad = T.boxPad(b), r = Math.min(T.boxRad(b), L.lh / 2);
      ctx.fillStyle = boxOf(b);
      L.lines.forEach(function(ln, i){
        if (!ln.t) return;
        var x = x0 + ln.x - pad, y = y0 + i * L.lh, w = ln.w + 2 * pad, h = L.lh;
        ctx.beginPath(); ctx.moveTo(x + r, y); ctx.arcTo(x + w, y, x + w, y + h, r); ctx.arcTo(x + w, y + h, x, y + h, r);
        ctx.arcTo(x, y + h, x, y, r); ctx.arcTo(x, y, x + w, y, r); ctx.closePath(); ctx.fill();
      });
    }
    ctx.textAlign = 'left';
    ctx.direction = 'ltr';
    ctx.textBaseline = L.base === null ? 'middle' : 'alphabetic';
    var words = function(){
      L.lines.forEach(function(ln, i){
        if (ln.t) ctx.fillText(ln.t, x0 + ln.x, y0 + i * L.lh + (L.base === null ? L.lh / 2 : L.base));
      });
    };
    if (look === 'neon') {
      var sc = 1;
      try { var m = ctx.getTransform(); sc = Math.sqrt(m.a * m.a + m.b * m.b) || 1; } catch (e) {}
      ctx.fillStyle = T.lighten(colorOf(b), T.NEON.core); ctx.shadowColor = colorOf(b); ctx.shadowOffsetX = 0; ctx.shadowOffsetY = 0;
      T.NEON.blurs.slice().reverse().forEach(function(k){ ctx.shadowBlur = k * b.size * sc; words(); });
      ctx.shadowBlur = 0;
    } else {
      ctx.fillStyle = colorOf(b);
      words();
    }
    ctx.restore();
    return L;
  }
  function fit(st){
    var out = st;
    st.blocks.forEach(function(b){
      if (!M.isText(b) || status(b) === 'wait') return;
      var h = layoutOf(b).h;
      if (h === b.h) return;
      var c = M.clampXY(b.x, b.y, b.w, h, st.slides);
      out = M.patch(out, b.id, {h: h, x: M.r2(c.x), y: M.r2(c.y)});
    });
    return out;
  }
  function refit(){
    if (!D.st || D.blocked) return false;
    var next = fit(D.st);
    return next !== D.st && D.setState(next, {undo: false});
  }
  function bump(){
    epoch += 1;
    if (!D.st) return;
    if (!refit()) D.render();
    if (open) showFaces();
  }
  if (document.fonts && document.fonts.addEventListener) {
    document.fonts.addEventListener('loadingdone', bump);
    document.fonts.addEventListener('loadingerror', bump);
  }
  window.addEventListener('online', function(){ if (retry()) bump(); });

  var drawn = new WeakMap();
  D.blockTypes.text = {
    widthOnly: true, minW: T.RULES.wMin,
    cornerScale: {size: T.RULES.size, ls: T.RULES.ls},
    make: function(){ var n = el('div', 'blk words'); n.appendChild(el('div', 'tx-in')); return n; },
    draw: function(node, b, s, live){
      var inner = node.firstChild, state = status(b);
      inner.style.transform = 'scale(' + s + ')';
      node.classList.toggle('blank', !/\S/.test(b.text || ''));
      if (state === 'wait') {
        if (!drawn.has(node)) inner.style.visibility = 'hidden';
        return;
      }
      var look = lookOf(b);
      var L = layoutOf(b), key = T.sig(b) + '\u0001' + colorOf(b) + '\u0001' + epoch + '\u0001' + look + '\u0001' + (look === 'box' ? boxOf(b) : '');
      if (drawn.get(node) !== key) {
        inner.textContent = '';
        var font = T.fontString(b, b.size), color = look === 'neon' ? T.lighten(colorOf(b), T.NEON.core) : colorOf(b);
        if (look === 'box') L.lines.forEach(function(ln, i){
          if (!ln.t) return;
          var bx = el('div', 'bx2'), pad = T.boxPad(b);
          bx.style.left = (ln.x - pad) + 'px'; bx.style.top = i * L.lh + 'px';
          bx.style.width = (ln.w + 2 * pad) + 'px'; bx.style.height = L.lh + 'px';
          bx.style.background = boxOf(b); bx.style.borderRadius = Math.min(T.boxRad(b), L.lh / 2) + 'px';
          inner.appendChild(bx);
        });
        var glow = look === 'neon' ? T.NEON.blurs.map(function(k){ return '0 0 ' + (k * b.size) + 'px ' + colorOf(b); }).join(', ') : '';
        L.lines.forEach(function(ln, i){
          var e = el('div', 'tx-ln', ln.t);
          e.style.font = font;
          e.style.fontKerning = 'normal';
          e.style.lineHeight = L.lh + 'px';
          e.style.letterSpacing = (b.ls || 0) + 'px';
          e.style.color = color;
          if (glow) e.style.textShadow = glow;
          e.style.left = ln.x + 'px'; e.style.top = i * L.lh + 'px'; e.style.height = L.lh + 'px';
          inner.appendChild(e);
        });
        drawn.set(node, key);
      }
      inner.style.visibility = '';
      inner.style.width = b.w + 'px'; inner.style.height = L.h + 'px';
      node.style.height = L.h * s + 'px';
      node.classList.toggle('fellback', state === 'fallback');
      if (live) b.h = L.h;
    },
    dblclick: function(){ focusWords(); }
  };
  D.hints.text = function(b){ return status(b) === 'fallback' ? TW.hintFallback(b.font) : TW.hint; };

  D.on('change', function(){ refit(); });
  D.on('adopt', function(){ learn(); T.useLimits(D.S.limits); D.blockTypes.text.minW = T.RULES.wMin; setLimits(); });
  D.on('design', function(){ Promise.resolve().then(function(){ refit(); }); });

  function selText(){ var b = D.selected(); return b && M.isText(b) ? b : null; }
  function edit(p, o){
    var b = selText();
    if (!b || D.blocked || !p) return false;
    return D.setState(function(st){ return fit(M.patch(st, b.id, p)); }, o);
  }
  var armed = {};
  function arm(name){ armed[name] = true; }
  function run(name){ var b = selText(), fresh = armed[name] !== false; armed[name] = false; return {undo: name + ':' + (b ? b.id : 0), fresh: fresh}; }
  function change(key, value, name){
    var b = selText();
    if (!b) return false;
    var p = T.style(b, key, value);
    return p ? edit(p, name ? run(name) : undefined) : false;
  }

  var STYLE_KEYS = ['font', 'size', 'weight', 'italic', 'upper', 'al', 'ls', 'lh', 'color', 'look', 'boxColor', 'w'];
  var lastTextId = null, lastSaved = '', pending = null;
  function styleOf(b){ var s = {}; STYLE_KEYS.forEach(function(k){ if (b[k] != null) s[k] = b[k]; }); return s; }
  function keepStyle(){
    if (!pending) return;
    var s = pending; pending = null;
    fetch('/design-font', {method: 'POST', headers: {'Content-Type': 'application/json'},
                           body: JSON.stringify({kind: D.STORY ? 'stories' : 'carousel', lastStyle: s})}).catch(function(){});
  }
  D.on('render', function(){
    var b = selText();
    if (!b) return;
    lastTextId = b.id;
    var s = styleOf(b), j = JSON.stringify(s);
    if (j !== lastSaved) { lastSaved = j; pending = s; if (D.S && D.S.fonts) D.S.fonts.last = s; }
  });
  D.on('saved', keepStyle);
  D.on('design', function(){ keepStyle(); lastTextId = null; });
  function lastStyle(b){
    var src = null, cur = lastTextId != null ? M.find(D.st, lastTextId) : null;
    if (cur && M.isText(cur)) src = styleOf(cur);
    if (!src) { var all = D.st.blocks.filter(M.isText); if (all.length) src = styleOf(all[all.length - 1]); }
    if (!src) { var F = fontsOf(); src = F && F.last && typeof F.last === 'object' ? F.last : null; }
    if (!src || typeof src !== 'object') return b;
    var slide = Math.floor((b.x + b.w / 2) / M.W), nb = M.copy(b);
    STYLE_KEYS.forEach(function(k){ if (src[k] == null) return; var p = k === 'w' ? null : T.style(nb, k === 'boxColor' ? 'boxColor' : k, src[k]); if (k === 'w') nb.w = M.clamp(Number(src.w) || nb.w, T.RULES.wMin, M.W); else if (p) Object.keys(p).forEach(function(q){ nb[q] = p[q]; }); });
    if (src.color && T.style(nb, 'color', src.color)) nb.color = String(src.color).toLowerCase();
    if (src.look == null) delete nb.look;
    if (src.boxColor == null) delete nb.boxColor;
    nb.x = M.r2(slide * M.W + (M.W - nb.w) / 2);
    nb.h = M.r2(nb.size * nb.lh);
    return nb;
  }

  var gAdd = D.tools.group('g-text', '', 'tools-main', 'g-view');
  var addBtn = D.tools.button(gAdd, TW.addText, 'add-text');
  var addLine = el('span', 'gline'); addLine.id = 'text-line'; addLine.setAttribute('role', 'status');
  D.selbar.cap(addLine, 'line');
  addBtn.addEventListener('click', function(){
    if (!D.st || D.blocked) return;
    D.say(addLine, '');
    if (D.st.blocks.length >= M.RULES.blocks) { D.say(addLine, D.WORDS.many); return; }
    if (D.st.blocks.filter(M.isText).length >= T.RULES.texts) { D.say(addLine, TW.manyTexts(T.RULES.texts)); return; }
    var b = lastStyle(T.newText(M.nextId(D.st), D.oneSlideAt() != null ? D.oneSlideAt() : D.firstSlide(), D.st.bg, D.S.text));
    D.setState(function(st){
      var next = fit(M.merge(st, {blocks: st.blocks.concat([b])})), mine = M.find(next, b.id);
      var y = T.freeSpot(mine, st.blocks.filter(M.isText), M.H);
      return y === mine.y ? next : M.patch(next, b.id, {y: y});
    }, {sel: b.id, adjust: false});
    D.reveal(b.id);
    focusWords();
  });
  D.on('change', function(){ D.say(addLine, ''); });
  D.on('render', function(){ addBtn.disabled = !!D.blocked; });

  var isText = function(kind){ return kind === 'text'; };
  var g1 = D.selbar.group('sel-text', TW.group, isText);
  var ta = el('textarea', 'tx-words'); ta.id = 't-words'; ta.rows = 1; ta.spellcheck = true;
  ta.setAttribute('aria-label', TW.words); ta.placeholder = TW.wordsHint;
  g1.appendChild(ta);
  var fp = el('span', 'fp');
  var fontBtn = el('button', 'tb fp-btn'); fontBtn.type = 'button'; fontBtn.id = 'font-btn';
  fontBtn.setAttribute('aria-haspopup', 'listbox'); fontBtn.setAttribute('aria-label', TW.fontButton); fontBtn.title = TW.fontButton;
  var pop = el('div', 'fp-pop'); pop.id = 'font-panel'; pop.hidden = true;
  var search = el('input', 'fp-search'); search.type = 'text'; search.id = 'font-search'; search.maxLength = 60;
  search.placeholder = TW.search; search.setAttribute('aria-label', TW.searchLabel);
  search.autocomplete = 'off'; search.spellcheck = false;
  var popLine = el('p', 'fp-line'); popLine.id = 'font-line'; popLine.setAttribute('role', 'status'); popLine.hidden = true;
  var fontList = el('div', 'fp-list'); fontList.id = 'font-list'; fontList.setAttribute('role', 'listbox');
  pop.appendChild(search); pop.appendChild(fontList); pop.appendChild(popLine);
  fp.appendChild(fontBtn); fp.appendChild(pop);
  g1.appendChild(fp);
  g1.appendChild(el('span', 'lbl', TW.size));
  function slider(id, label, lo, hi){
    var r = el('input'); r.type = 'range'; r.id = id; r.min = String(lo); r.max = String(hi); r.setAttribute('aria-label', label); r.title = label;
    return r;
  }
  var sizeR = slider('t-size', TW.sizeLabel, T.RULES.sizeSlider[0], T.RULES.sizeSlider[1]);
  var sizeN = el('input', 'tx-num'); sizeN.type = 'number'; sizeN.id = 't-size-n'; sizeN.setAttribute('aria-label', TW.sizeNumber);
  g1.appendChild(sizeR); g1.appendChild(sizeN);

  var g3 = D.selbar.group('sel-color', TW.color, isText);
  var colorIn = el('input'); colorIn.type = 'color'; colorIn.id = 't-color'; colorIn.setAttribute('aria-label', TW.colorLabel); colorIn.title = TW.colorLabel;
  g3.appendChild(colorIn);
  var tBrand = el('span', 'bc-row small'); tBrand.id = 't-brand';
  g3.appendChild(tBrand);

  var g2 = D.selbar.group('sel-style', '', isText);
  function tbtn(text, t, v, label){
    var b = el('button', 'tb', text); b.type = 'button'; b.dataset.t = t;
    if (v) b.dataset.v = v;
    if (label) { b.setAttribute('aria-label', label); b.title = label; }
    g2.appendChild(b);
    return b;
  }
  var boldBtn = tbtn('B', 'weight', '', TW.bold); boldBtn.classList.add('tx-b');
  var italBtn = tbtn('I', 'italic', '', TW.italic); italBtn.classList.add('tx-i');
  var upBtn = tbtn('AA', 'upper', '', TW.upper);
  var alBtns = [tbtn(TW.left, 'al', 'left'), tbtn(TW.center, 'al', 'center'), tbtn(TW.right, 'al', 'right')];
  function pair(words, r){ var p = el('span', 'pair'); p.appendChild(el('span', 'lbl', words)); p.appendChild(r); g2.appendChild(p); }
  var lsR = slider('t-ls', TW.spacingLabel, T.RULES.lsSlider[0], T.RULES.lsSlider[1]);
  pair(TW.spacing, lsR);
  var lhR = slider('t-lh', TW.linesLabel, T.RULES.lhSlider[0], T.RULES.lhSlider[1]);
  pair(TW.lines, lhR);

  var lookBtns = [], boxIn = null, boxLbl = null;
  if (STORY) {
    var g4 = D.selbar.group('sel-look', TW.look, isText);
    [['plain', TW.plain], ['box', TW.box], ['neon', TW.neon]].forEach(function(x){
      var b = el('button', 'tb', x[1]); b.type = 'button'; b.dataset.look = x[0]; g4.appendChild(b); lookBtns.push(b);
    });
    boxLbl = el('span', 'lbl', TW.boxColor); boxLbl.id = 'box-lbl'; g4.appendChild(boxLbl);
    boxIn = el('input'); boxIn.type = 'color'; boxIn.id = 't-box'; boxIn.setAttribute('aria-label', TW.boxColor); boxIn.title = TW.boxColor;
    g4.appendChild(boxIn);
    g4.addEventListener('click', function(e){
      var bt = e.target.closest ? e.target.closest('button[data-look]') : null;
      if (!bt || !selText()) return;
      change('look', bt.dataset.look);
    });
    boxIn.addEventListener('pointerdown', function(){ arm('box'); });
    boxIn.addEventListener('focus', function(){ arm('box'); });
    boxIn.addEventListener('input', function(){ change('boxColor', boxIn.value, 'box'); });
    boxIn.addEventListener('change', function(){ if (!change('boxColor', boxIn.value, 'box')) D.render(); });
  }
  (function(){
    var rows = $('selrows'), slides = $('sel-slides'), all = $('sel-all');
    if (slides && all && slides.parentNode === rows) rows.insertBefore(slides, all);
  })();

  function setLimits(){
    ta.maxLength = T.RULES.textMax;
    sizeN.min = String(T.RULES.size[0]); sizeN.max = String(T.RULES.size[1]);
  }
  function focusWords(){
    if (!selText()) return;
    arm('type');
    try { ta.focus({preventScroll: false}); ta.select(); } catch (e) {}
  }

  ta.addEventListener('focus', function(){ arm('type'); });
  ta.addEventListener('input', function(){
    var clean = T.cleanText(ta.value);
    if (clean !== ta.value) { var at = ta.selectionStart; ta.value = clean; try { ta.setSelectionRange(Math.min(at, clean.length), Math.min(at, clean.length)); } catch (e) {} }
    if (!change('text', clean, 'type')) D.render();
  });
  ta.addEventListener('keydown', function(e){ if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); ta.blur(); } });
  [[sizeR, 'size', 1, 'size'], [lsR, 'ls', 1, 'ls'], [lhR, 'lh', 0.01, 'lh']].forEach(function(x){
    var r = x[0];
    r.addEventListener('pointerdown', function(){ arm(x[3]); });
    r.addEventListener('keydown', function(e){ if (!e.repeat) arm(x[3]); });
    r.addEventListener('input', function(){ if (!change(x[1], Number(r.value) * x[2], x[3])) D.render(); });
  });
  sizeN.addEventListener('focus', function(){ arm('sizen'); });
  sizeN.addEventListener('input', function(){
    var v = Number(sizeN.value);
    if (sizeN.value !== '' && v >= T.RULES.size[0] && v <= T.RULES.size[1]) change('size', v, 'sizen');
  });
  sizeN.addEventListener('blur', function(){ D.render(); });
  sizeN.addEventListener('keydown', function(e){ if (e.key === 'Enter' || e.key === 'Escape') { e.preventDefault(); sizeN.blur(); } });
  colorIn.addEventListener('pointerdown', function(){ arm('color'); });
  colorIn.addEventListener('focus', function(){ arm('color'); });
  colorIn.addEventListener('input', function(){ change('color', colorIn.value, 'color'); });
  colorIn.addEventListener('change', function(){ if (!change('color', colorIn.value, 'color')) D.render(); });
  $('selbar').addEventListener('click', function(e){
    var bt = e.target.closest ? e.target.closest('button[data-t]') : null, b = selText();
    if (!bt || !b || bt.disabled) return;
    var t = bt.dataset.t;
    if (t === 'weight') change('weight', b.weight >= 700 ? 400 : 700);
    else if (t === 'italic') change('italic', !b.italic);
    else if (t === 'upper') change('upper', !b.upper);
    else if (t === 'al') change('al', bt.dataset.v);
  });

  function setVal(input, v){ v = String(v); if (input.value !== v) input.value = v; }
  var selbox = document.querySelector('#over .selbox');
  D.on('render', function(){
    fontLine();
    var b = selText();
    if (selbox) selbox.classList.toggle('tx-sides', !!b);
    if (selbox) selbox.classList.toggle('tx-short', !!b && b.h * (D.scale || 1) < 56);
    if (!b) { if (open) closeFonts(); return; }
    if (ta.value !== b.text) ta.value = b.text;
    setVal(sizeR, M.clamp(Math.round(b.size), T.RULES.sizeSlider[0], T.RULES.sizeSlider[1]));
    if (document.activeElement !== sizeN) setVal(sizeN, b.size);
    setVal(lsR, M.clamp(Math.round(b.ls || 0), T.RULES.lsSlider[0], T.RULES.lsSlider[1]));
    setVal(lhR, M.clamp(Math.round(b.lh * 100), T.RULES.lhSlider[0], T.RULES.lhSlider[1]));
    setVal(colorIn, colorOf(b));
    var nick = STORY ? nickOf(b.font) : '';
    fontBtn.textContent = (nick ? nick + ' · ' : '') + b.font + ' ▾';
    if (STORY) {
      var lk = lookOf(b);
      lookBtns.forEach(function(x){ x.classList.toggle('on', x.dataset.look === lk); });
      boxIn.hidden = boxLbl.hidden = lk !== 'box';
      setVal(boxIn, boxOf(b));
    }
    fontBtn.setAttribute('aria-label', TW.fontButton + ': ' + b.font);
    fontBtn.style.fontFamily = stateOf(b.font) === 'ok' ? T.familyString(b.font) : '';
    var bold = b.weight >= 700, can = hasBold(b.font) || bold;
    boldBtn.classList.toggle('on', bold);
    boldBtn.disabled = !can;
    boldBtn.title = can ? TW.bold : TW.noBold;
    italBtn.classList.toggle('on', !!b.italic);
    upBtn.classList.toggle('on', !!b.upper);
    alBtns.forEach(function(x){ x.classList.toggle('on', x.dataset.v === (b.al || 'center')); });
  });

  var lf = el('p', 'd-note'); lf.id = 'l-fonts'; lf.hidden = true; lf.setAttribute('role', 'status');
  var after = $('d-note');
  after.parentNode.insertBefore(lf, after.nextSibling);
  function fontLine(){
    var names = fellBack(D.st), text = '';
    if (names.length) {
      var google = names.some(function(n){ return !(info[n] && info[n].own); });
      if (google && net === null) askNet();
      text = !google ? TW.fallbackNow(names) : net === false ? TW.offline(names) : net === true ? TW.cantLoad(names) : TW.fallbackNow(names);
    }
    if (lf.textContent !== text) lf.textContent = text;
    lf.hidden = !text;
  }

  var open = false;
  D.quiet.push(function(){ return open; });
  function closeFonts(){ if (!open) return; open = false; pop.hidden = true; }
  function openFonts(){
    if (!selText() || D.blocked) return;
    open = true;
    retry();
    pop.hidden = false;
    pop.style.left = '0px';
    search.value = '';
    build();
    var r = pop.getBoundingClientRect(), over = r.right - (document.documentElement.clientWidth - 8);
    if (over > 0) pop.style.left = -Math.min(over, Math.max(0, r.left - 8)) + 'px';
    D.focus(search);
  }
  function build(){
    var q = search.value.replace(/\s+/g, ' ').trim().toLowerCase(), b = selText(), F = fontsOf(), exact = false;
    fontList.textContent = '';
    var groups = [{name: TW.yours, fonts: (F.yours || []).map(function(n){ return {name: n, own: false}; })}].concat(F.groups || []);
    groups.forEach(function(g){
      var hits = (g.fonts || []).filter(function(f){ return T.fontOk(f.name) && (!q || (f.name + ' ' + (f.nick || '')).toLowerCase().indexOf(q) >= 0); });
      if (!hits.length) return;
      fontList.appendChild(el('div', 'fp-grp', g.name));
      hits.forEach(function(f){
        if (f.name.toLowerCase() === q) exact = true;
        var bt = el('button', 'fp-it'); bt.type = 'button'; bt.dataset.font = f.name; bt.setAttribute('role', 'option');
        bt.appendChild(el('span', 'fp-name', typeof f.nick === 'string' && f.nick ? f.nick + ' · ' + f.name : f.name));
        if (f.own === true) bt.appendChild(el('span', 'fp-tag', TW.ownTag));
        if (b && b.font === f.name) { bt.classList.add('cur'); bt.setAttribute('aria-selected', 'true'); }
        fontList.appendChild(bt);
      });
    });
    if (q && !exact) {
      var name = T.tidyName(search.value);
      var lb = el('button', 'fp-it fp-load', TW.loadFrom(name)); lb.type = 'button'; lb.dataset.load = name;
      fontList.appendChild(lb);
    }
    showFaces();
  }
  function showFaces(){
    if (!open) return;
    var top = fontList.scrollTop, bottom = top + fontList.clientHeight + 110;
    Array.prototype.forEach.call(fontList.querySelectorAll('.fp-it[data-font]'), function(bt){
      var name = bt.dataset.font, y = bt.offsetTop, s = stateOf(name);
      if (s === 'none' && y + bt.offsetHeight >= top && y <= bottom) s = want(name);
      bt.firstChild.style.fontFamily = s === 'ok' ? T.familyString(name) : '';
      bt.classList.toggle('fp-cant', s === 'failed');
    });
    var down = Object.keys(fam).some(function(n){ return fam[n].state === 'failed' && fam[n].google; });
    if (down && net === null) askNet();
    var text = down && net === false ? TW.pickerOffline : '';
    if (popLine.textContent !== text) popLine.textContent = text;
    popLine.hidden = !text;
  }
  function pick(name, id){
    var b = selText();
    if (!b || (id != null && b.id !== id) || !T.fontOk(name)) return;
    closeFonts();
    var p = {font: name};
    if (b.weight >= 700 && !hasBold(name) && (info[name] || stateOf(name) === 'ok')) p.weight = 400;
    edit(p);
  }
  function loadByName(name, bt){
    var b = selText(), id = b ? b.id : null;
    if (!T.fontOk(name)) { bt.textContent = TW.notFound(name); return; }
    bt.disabled = true; bt.textContent = TW.loading;
    if (fam[name] && fam[name].state === 'failed') delete fam[name];
    settled(name).then(function(s){
      if (s === 'ok') {
        fetch('/design-font', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({add: name})})
          .then(function(r){ return r.json(); })
          .then(function(j){
            if (j && Array.isArray(j.yours) && D.S && D.S.fonts) D.S.fonts.yours = j.yours;
            if (j && !j.ok && j.words) { popLine.textContent = j.words; popLine.hidden = false; }
          }).catch(function(){});
        if (open) pick(name, id); else bump();
        return;
      }
      delete fam[name];
      net = null;
      reach().then(function(can){
        bt.disabled = false;
        bt.textContent = can ? TW.notFound(name) : TW.noNet;
      });
    });
  }
  fontBtn.addEventListener('click', function(e){ e.stopPropagation(); if (open) closeFonts(); else openFonts(); });
  search.addEventListener('input', build);
  search.addEventListener('keydown', function(e){
    if (e.key === 'Enter') { e.preventDefault(); var first = fontList.querySelector('.fp-it:not(:disabled)'); if (first) first.click(); }
  });
  fontList.addEventListener('click', function(e){
    var bt = e.target.closest ? e.target.closest('.fp-it') : null;
    if (!bt || bt.disabled) return;
    if (bt.dataset.load) loadByName(bt.dataset.load, bt);
    else if (bt.dataset.font) pick(bt.dataset.font);
  });
  fontList.addEventListener('scroll', showFaces);
  fontList.addEventListener('wheel', showFaces, {passive: true});
  fontList.addEventListener('pointerover', function(e){
    var bt = e.target.closest ? e.target.closest('.fp-it[data-font]') : null;
    if (bt && stateOf(bt.dataset.font) === 'none') want(bt.dataset.font);
  });
  document.addEventListener('pointerdown', function(e){ if (open && !fp.contains(e.target)) closeFonts(); }, true);
  document.addEventListener('keydown', function(e){
    if (open && e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); closeFonts(); D.focus(fontBtn); }
  }, true);

  D.type = {
    T: T, WORDS: TW,
    fontString: T.fontString, measure: measurer, layout: layoutOf, drawText: drawText, fit: fit, status: status,
    lines: function(b){ return layoutOf(b).lines.map(function(ln){ return ln.t; }); },
    edit: edit, change: change, selected: selText, focusWords: focusWords, look: lookOf,
    fonts: {want: want, state: stateOf, settled: settled, hasBold: hasBold, retry: function(){ if (retry()) bump(); }, ready: ready, fellBack: fellBack,
            reach: reach, net: function(){ return net; }, own: function(name){ return !!(info[name] && info[name].own); }}
  };
})();
"""

DESIGN_TEXT_CSS = """
.blk.words{overflow:visible;background:transparent}
.blk.words.blank{outline:1.5px dashed rgba(100,107,120,.7);outline-offset:-1px}
.tx-in{position:absolute;left:0;top:0;transform-origin:0 0;pointer-events:none}
.selbox .h.ml,.selbox .h.mr{display:none}
.selbox.tx-sides .h.tl,.selbox.tx-sides .h.br{cursor:nwse-resize}
.selbox.tx-sides .h.tr,.selbox.tx-sides .h.bl{cursor:nesw-resize}
.selbox.tx-sides .h.ml,.selbox.tx-sides .h.mr{display:block;width:8px;height:24px;border-radius:4px;top:calc(50% - 12px);cursor:ew-resize}
.selbox.tx-sides .h.ml{left:-5px}.selbox.tx-sides .h.mr{right:-5px}
.selbox.tx-sides .h.ml.out,.selbox.tx-sides .h.mr.out{display:none}
.selbox.tx-sides .h.tl,.selbox.tx-sides .h.tr,.selbox.tx-sides .h.bl,.selbox.tx-sides .h.br{z-index:2}
.selbox.tx-sides.tx-short .h.ml{left:-26px}.selbox.tx-sides.tx-short .h.mr{right:-26px}
.tx-ln{position:absolute;white-space:pre;pointer-events:none;font-kerning:auto}
.tx-words{font:400 14px/1.35 var(--sans);width:220px;max-width:100%;height:26px;min-height:26px;max-height:160px;resize:vertical;white-space:pre;overflow:hidden;border:1px solid var(--line);border-radius:8px;padding:2px 8px;background:#fff;color:var(--ink)}
.tx-num{width:60px;font:400 13.5px/1.2 var(--sans);border:1px solid var(--line);border-radius:8px;padding:3px 6px;background:#fff;color:var(--ink)}
.tx-words:focus,.tx-num:focus,.fp-search:focus{outline:2px solid var(--sel);outline-offset:-1px}
.tb.tx-b{font-weight:800}
.tb.tx-i{font-style:italic}
.group .pair{display:inline-flex;align-items:center;gap:4px;white-space:nowrap}
.fp{position:relative;display:inline-flex}
.fp-btn{min-width:150px;max-width:230px;text-align:left;font-weight:400;font-size:14px;padding-top:3px;padding-bottom:3px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.fp-pop{position:absolute;top:calc(100% + 6px);left:0;z-index:30000;width:300px;max-width:calc(100vw - 24px);background:var(--panel);border:1px solid var(--line);border-radius:12px;box-shadow:0 8px 28px rgba(0,0,0,.18);padding:8px}
.fp-pop[hidden]{display:none}
.fp-search{width:100%;font:400 14px/1.3 var(--sans);border:1px solid var(--line);border-radius:8px;padding:7px 9px;background:#fff;color:var(--ink);margin-bottom:6px}
.fp-line{margin:8px 4px 2px;font-size:12.5px;line-height:1.35;color:var(--accent-d)}
.fp-list{position:relative;max-height:300px;overflow-y:auto;overscroll-behavior:contain}
.fp-grp{font:600 11px/1.3 var(--sans);color:var(--soft);text-transform:uppercase;letter-spacing:.06em;padding:8px 8px 2px}
.fp-it{display:flex;align-items:center;gap:8px;width:100%;height:38px;text-align:left;border:0;background:none;padding:0 8px;font-size:19px;line-height:38px;border-radius:6px;cursor:pointer;color:var(--ink)}
.fp-it:hover,.fp-it.cur{background:var(--chip)}
.fp-it:focus-visible{outline:2px solid var(--sel);outline-offset:-2px}
.fp-it .fp-name{flex:1 1 auto;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.fp-it .fp-tag{flex:none;font:400 11px/1.2 var(--sans);color:var(--soft);white-space:nowrap}
.fp-it.fp-load{height:auto;min-height:38px;padding:8px;font:600 13px/1.35 var(--sans);color:var(--accent-d);white-space:normal}
.fp-it:disabled{cursor:default;opacity:.7}
"""
