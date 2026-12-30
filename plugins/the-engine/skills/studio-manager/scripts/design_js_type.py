#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""

DESIGN_TYPE_JS = r"""
(function(root){
  'use strict';
  var L0 = root && root.DESIGN_LIMITS ? root.DESIGN_LIMITS : null;
  var W = L0 && L0.w > 0 ? L0.w : 1080, H = L0 && L0.h > 0 ? L0.h : 1350;
  var FONT = /^[A-Za-z0-9]+(?: [A-Za-z0-9]+)*$/;
  var COLOR = /^#[0-9a-f]{6}$/;
  var RULES = {
    fontMax: 50,
    fallback: 'Georgia',
    size: [8, 600],
    ls: [-20, 200],
    lh: [0.5, 3],
    textMax: 2000,
    texts: 40,
    wMin: 80,
    hMax: 13500,
    fresh: {size: 96, w: 820, y: 0.42, lh: 1.15, light: '#ffffff', dark: '#2a2622'},
    sizeSlider: [16, 400], lsSlider: [-10, 80], lhSlider: [80, 220]
  };
  function useLimits(l){
    if (!l) return;
    if (l.size && l.size.length === 2) RULES.size = [l.size[0], l.size[1]];
    if (l.ls && l.ls.length === 2) RULES.ls = [l.ls[0], l.ls[1]];
    if (l.lh && l.lh.length === 2) RULES.lh = [l.lh[0], l.lh[1]];
    if (l.text > 0) RULES.textMax = l.text;
    if (l.texts > 0) RULES.texts = l.texts;
    if (l.text_w_min > 0) RULES.wMin = l.text_w_min;
    if (l.text_h_max > 0) RULES.hMax = l.text_h_max;
  }
  function clamp(v, a, b){ return Math.max(a, Math.min(b, v)); }
  function r2(v){ return Math.round(v * 100) / 100; }
  function r3(v){ return Math.round(v * 1000) / 1000; }

  function fontOk(name){ return typeof name === 'string' && name.length > 0 && name.length <= RULES.fontMax && FONT.test(name); }
  function fontString(b, size){
    var px = Number(size) > 0 ? Number(size) : RULES.fresh.size;
    return (b.italic === true ? 'italic ' : '') + (b.weight >= 700 ? 700 : 400) + ' ' + px + 'px ' +
           (fontOk(b.font) ? '"' + b.font + '", ' : '') + RULES.fallback + ', serif';
  }
  function familyString(name){ return (fontOk(name) ? '"' + name + '", ' : '') + RULES.fallback + ', serif'; }
  function googleHref(base, name, weights){
    if (typeof base !== 'string' || !base || !fontOk(name)) return '';
    if (weights && !/^[1-9]00(?:;[1-9]00)*$/.test(weights)) return '';
    return base + '?family=' + name.replace(/ /g, '+') + (weights ? ':wght@' + weights : '') + '&display=swap';
  }
  function tidyName(typed){
    return String(typed == null ? '' : typed).replace(/\s+/g, ' ').trim().replace(/(^| )([a-z])/g, function(m, sp, ch){ return sp + ch.toUpperCase(); });
  }

  function cleanText(v){
    var s = String(v == null ? '' : v).replace(/\r\n?/g, '\n').replace(/\t/g, ' ').replace(/[\u0000-\u0009\u000b-\u001f\u007f]/g, '');
    if (s.length > RULES.textMax) {
      s = s.slice(0, RULES.textMax);
      var last = s.charCodeAt(s.length - 1);
      if (last >= 0xd800 && last <= 0xdbff) s = s.slice(0, -1);
    }
    return s;
  }
  function shown(b){ var t = typeof b.text === 'string' ? b.text : ''; return b.upper === true ? t.toUpperCase() : t; }
  function letters(word){
    try {
      if (typeof Intl !== 'undefined' && Intl.Segmenter) {
        var out = [], it = new Intl.Segmenter(undefined, {granularity: 'grapheme'}).segment(word)[Symbol.iterator](), n;
        while (!(n = it.next()).done) out.push(n.value.segment);
        if (out.length) return out;
      }
    } catch (e) {}
    return Array.from(word);
  }
  function wrapLines(text, width, measure){
    var out = [];
    String(text == null ? '' : text).split('\n').forEach(function(para){
      var words = para.split(/ +/).filter(function(w){ return w !== ''; });
      if (!words.length) { out.push({t: '', w: 0}); return; }
      var cur = '';
      words.forEach(function(word){
        var both = cur ? cur + ' ' + word : word;
        if (measure(both) <= width) { cur = both; return; }
        if (cur) { out.push({t: cur, w: measure(cur)}); cur = ''; }
        if (measure(word) <= width) { cur = word; return; }
        letters(word).forEach(function(ch){
          var more = cur + ch;
          if (!cur || measure(more) <= width) cur = more;
          else { out.push({t: cur, w: measure(cur)}); cur = ch; }
        });
      });
      out.push({t: cur, w: measure(cur)});
    });
    return out;
  }
  function heightOf(lines, b){
    var lh = Number(b.lh) > 0 ? Number(b.lh) : RULES.fresh.lh;
    return r2(clamp(Math.max(1, lines) * b.size * lh, 1, RULES.hMax));
  }
  function layout(b, measure){
    var lines = wrapLines(shown(b), b.w, measure), lh = b.size * (Number(b.lh) > 0 ? Number(b.lh) : RULES.fresh.lh);
    lines.forEach(function(ln){ ln.x = b.al === 'left' ? 0 : b.al === 'right' ? b.w - ln.w : (b.w - ln.w) / 2; });
    return {lines: lines, lh: lh, h: heightOf(lines.length, b)};
  }
  function baseline(lh, ascent, descent){ return (lh - (ascent + descent)) / 2 + ascent; }
  function sig(b){
    return [b.font, b.size, b.weight >= 700 ? 700 : 400, b.italic === true ? 1 : 0, b.upper === true ? 1 : 0, b.al, b.ls || 0, b.lh, b.w, b.text].join('\u0001');
  }

  function isDark(color){
    var m = /^#([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})$/i.exec(String(color || ''));
    if (!m) return false;
    return 0.299 * parseInt(m[1], 16) + 0.587 * parseInt(m[2], 16) + 0.114 * parseInt(m[3], 16) < 128;
  }
  function newText(id, slide, bg, defaults){
    var f = RULES.fresh, d = defaults || {};
    var size = Number(d.size) > 0 ? clamp(Number(d.size), RULES.size[0], RULES.size[1]) : f.size;
    var lh = Number(d.lh) > 0 ? clamp(Number(d.lh), RULES.lh[0], RULES.lh[1]) : f.lh;
    var b = {id: id, type: 'text', text: typeof d.text === 'string' ? cleanText(d.text) : '', font: fontOk(d.font) ? d.font : RULES.fallback,
             size: size, weight: d.weight >= 700 ? 700 : 400, italic: false, upper: false, al: 'center', ls: 0, lh: lh,
             color: COLOR.test(String(d.color || '').toLowerCase()) ? String(d.color).toLowerCase() : isDark(bg) ? f.light : f.dark,
             x: slide * W + (W - f.w) / 2, y: r2(H * f.y), w: f.w, h: r2(size * lh)};
    if (d.look === 'plain' || d.look === 'box' || d.look === 'neon') b.look = d.look;
    if (COLOR.test(String(d.boxColor || '').toLowerCase())) b.boxColor = String(d.boxColor).toLowerCase();
    return b;
  }
  function freeSpot(b, others, height){
    var near = 12, y, o, n;
    function hit(at){
      for (var i = 0; i < others.length; i++) { if (Math.abs(others[i].x - b.x) < near && Math.abs(others[i].y - at) < near) return others[i]; }
      return null;
    }
    for (y = b.y, n = 0; (o = hit(y)) && n <= others.length; n++) y = r2(o.y + o.h);
    if (!hit(y) && y + b.h <= height) return y;
    for (y = b.y, n = 0; (o = hit(y)) && n <= others.length; n++) y = r2(o.y - b.h);
    if (!hit(y) && y >= 0) return y;
    return b.y;
  }
  function style(b, key, value){
    var p = {}, v;
    if (key === 'text') p.text = cleanText(value);
    else if (key === 'font') { if (!fontOk(value)) return null; p.font = value; }
    else if (key === 'size') { v = Number(value); if (!isFinite(v)) return null; p.size = r2(clamp(v, RULES.size[0], RULES.size[1])); }
    else if (key === 'ls') { v = Number(value); if (!isFinite(v)) return null; p.ls = r2(clamp(v, RULES.ls[0], RULES.ls[1])); }
    else if (key === 'lh') { v = Number(value); if (!isFinite(v)) return null; p.lh = r3(clamp(v, RULES.lh[0], RULES.lh[1])); }
    else if (key === 'weight') p.weight = value >= 700 ? 700 : 400;
    else if (key === 'italic') p.italic = value === true;
    else if (key === 'upper') p.upper = value === true;
    else if (key === 'al') { if (value !== 'left' && value !== 'center' && value !== 'right') return null; p.al = value; }
    else if (key === 'color') { v = String(value || '').toLowerCase(); if (!COLOR.test(v)) return null; p.color = v; }
    else if (key === 'boxColor') { v = String(value || '').toLowerCase(); if (!COLOR.test(v)) return null; p.boxColor = v; p.color = contrast(v); }
    else if (key === 'look') return lookChange(b, value);
    else return null;
    return p;
  }

  function contrast(c){
    var m = /^#?([0-9a-f]{6})$/i.exec(c || '');
    if (!m) return '#111111';
    var v = parseInt(m[1], 16), y = 0.299 * (v >> 16) + 0.587 * ((v >> 8) & 255) + 0.114 * (v & 255);
    return y > 150 ? '#111111' : '#ffffff';
  }
  function lighten(c, k){
    var m = /^#?([0-9a-f]{6})$/i.exec(c || '');
    if (!m) return '#ffffff';
    var v = parseInt(m[1], 16), ch = [v >> 16, (v >> 8) & 255, v & 255].map(function(x){ return Math.round(x + (255 - x) * k); });
    return '#' + ch.map(function(x){ var h = x.toString(16); return h.length < 2 ? '0' + h : h; }).join('');
  }
  function boxPad(b){ return 0.3 * b.size; }
  function boxRad(b){ return 0.22 * b.size; }
  var NEON = {blurs: [0.06, 0.18, 0.36], core: 0.65};
  function lookChange(b, look){
    if (look !== 'plain' && look !== 'box' && look !== 'neon') return null;
    var p = {look: look}, was = b.look || 'plain';
    if (look === 'box' && was !== 'box') { p.boxColor = b.color && was !== 'neon' ? String(b.color).toLowerCase() : '#ffffff'; p.color = contrast(p.boxColor); }
    else if (look !== 'box' && was === 'box') p.color = String(b.boxColor || b.color || '#111111').toLowerCase();
    return p;
  }

  root.DesignType = {
    W: W, H: H, RULES: RULES, useLimits: useLimits,
    fontOk: fontOk, fontString: fontString, familyString: familyString, googleHref: googleHref, tidyName: tidyName,
    cleanText: cleanText, shown: shown, letters: letters, wrapLines: wrapLines, heightOf: heightOf, layout: layout,
    baseline: baseline, sig: sig, isDark: isDark, newText: newText, freeSpot: freeSpot, style: style,
    contrast: contrast, lighten: lighten, boxPad: boxPad, boxRad: boxRad, NEON: NEON, lookChange: lookChange
  };
})(typeof window !== 'undefined' ? window : this);
"""
