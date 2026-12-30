#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""

DESIGN_PAINT_JS = r"""
(function(){
  'use strict';
  var D = window.Designer, M = D.M, P = window.DesignPlan, W = M.W, H = M.H;
  var COLOR = /^#[0-9a-fA-F]{6}$/;

  function shelf(){ return {map: {}, count: 0, peak: 0}; }
  function drop(sh, key){
    var e = sh.map[key];
    if (!e) return;
    e.img.onload = null; e.img.onerror = null;
    try { e.img.removeAttribute('src'); } catch (x) {}
    delete sh.map[key];
    sh.count -= 1;
  }
  function picture(sh, n, size){
    var key = n + ':' + size, e = sh.map[key];
    if (e) return e.p;
    e = sh.map[key] = {img: new Image(), p: null};
    sh.count += 1;
    if (sh.count > sh.peak) sh.peak = sh.count;
    e.p = new Promise(function(ok, bad){
      e.img.onload = function(){ if (e.img.naturalWidth > 0) ok(e.img); else { drop(sh, key); bad({photo: n}); } };
      e.img.onerror = function(){ drop(sh, key); bad({photo: n}); };
      e.img.src = D.photoUrl(n, size);
    });
    e.p.then(null, function(){});
    return e.p;
  }
  function logoPicture(sh, id){
    var key = 'logo:' + id, e = sh.map[key];
    if (e) return e.p;
    e = sh.map[key] = {img: new Image(), p: null};
    sh.count += 1;
    if (sh.count > sh.peak) sh.peak = sh.count;
    e.p = new Promise(function(ok, bad){
      e.img.onload = function(){ if (e.img.naturalWidth > 0) ok(e.img); else { drop(sh, key); bad({logo: id}); } };
      e.img.onerror = function(){ drop(sh, key); bad({logo: id}); };
      e.img.src = '/design-logo?id=' + encodeURIComponent(id);
    });
    e.p.then(null, function(){});
    return e.p;
  }
  function letGo(sh, keep){
    Object.keys(sh.map).forEach(function(k){ if (!(keep && keep[k])) drop(sh, k); });
  }
  function wanted(blocks, out, cap){
    var sizes = (D.S && D.S.sizes) || {};
    return blocks.filter(function(b){ return M.isFrame(b) && b.n != null; }).map(function(b){
      var size = P.copyFor(b, D.by[b.n], out, sizes, cap);
      return {b: b, n: b.n, size: size, key: b.n + ':' + size};
    });
  }
  function keys(st, k, out, cap){
    var o = {};
    wanted(P.slideBlocks(st, k), out, cap).forEach(function(w){ o[w.key] = true; });
    P.slideBlocks(st, k).filter(M.isLogo).forEach(function(b){ o['logo:' + b.logo] = true; });
    return o;
  }
  function inkBox(b){
    if (!M.isText(b)) return b;
    var pad = (b.size > 0 ? b.size : 0) * 0.6, lo = 0, hi = b.w, h = b.h;
    if (D.type) {
      var L = D.type.layout(b);
      L.lines.forEach(function(ln){ if (ln.t) { if (ln.x < lo) lo = ln.x; if (ln.x + ln.w > hi) hi = ln.x + ln.w; } });
      if (L.h > h) h = L.h;
    }
    return {x: b.x + lo - pad, y: b.y - pad, w: hi - lo + 2 * pad, h: h + 2 * pad};
  }
  function reaches(st, x0, width){
    return st.blocks.filter(function(b){ var k = inkBox(b); return k.x + k.w > x0 && k.x < x0 + width && k.y + k.h > 0 && k.y < H; });
  }

  function paint(ctx, st, blocks, pics, x0, width, o){
    ctx.save();
    ctx.setTransform(o.out, 0, 0, o.out, 0, 0);
    ctx.imageSmoothingEnabled = true;
    try { ctx.imageSmoothingQuality = 'high'; } catch (e) {}
    ctx.fillStyle = COLOR.test(st.bg || '') ? st.bg : '#ffffff';
    ctx.fillRect(0, 0, width, H);
    blocks.forEach(function(b){
      if (M.isText(b)) { if (D.type && o.text !== false) D.type.drawText(ctx, b, x0, 0); return; }
      var x = b.x - x0;
      if (M.isLogo(b)) {
        var li = pics['logo:' + b.id];
        if (li && li.naturalWidth > 0) {
          var r = Math.min(b.w / li.naturalWidth, b.h / li.naturalHeight), lw = li.naturalWidth * r, lh = li.naturalHeight * r;
          ctx.drawImage(li, x + (b.w - lw) / 2, b.y + (b.h - lh) / 2, lw, lh);
        }
        return;
      }
      if (b.n == null) {
        if (!o.holes) return;
        ctx.save();
        ctx.fillStyle = 'rgba(100,107,120,.22)'; ctx.fillRect(x, b.y, b.w, b.h);
        ctx.lineWidth = Math.max(6, 1.5 / o.out); ctx.strokeStyle = 'rgba(100,107,120,.6)';
        ctx.strokeRect(x + ctx.lineWidth / 2, b.y + ctx.lineWidth / 2, b.w - ctx.lineWidth, b.h - ctx.lineWidth);
        ctx.restore();
        return;
      }
      var img = pics[b.id];
      ctx.save();
      ctx.beginPath(); ctx.rect(x, b.y, b.w, b.h); ctx.clip();
      if (img) {
        var L = M.layoutImg(b, img.naturalWidth, img.naturalHeight);
        ctx.drawImage(img, x + L.left, b.y + L.top, L.iw, L.ih);
      } else { ctx.fillStyle = '#d9d2c7'; ctx.fillRect(x, b.y, b.w, b.h); }
      if (b.border && b.border.w > 0 && COLOR.test(b.border.color || '')) {
        var bw = Math.min(b.border.w, b.w / 2, b.h / 2);
        ctx.lineWidth = bw; ctx.strokeStyle = b.border.color;
        ctx.strokeRect(x + bw / 2, b.y + bw / 2, b.w - bw, b.h - bw);
      }
      ctx.restore();
    });
    if (o.seams) {
      ctx.fillStyle = 'rgba(47,124,246,.75)';
      var lw = 1.2 / o.out;
      for (var k = Math.floor(x0 / W) + 1; k * W < x0 + width; k++) ctx.fillRect(k * W - x0 - lw / 2, 0, lw, H);
    }
    ctx.restore();
  }
  function region(ctx, st, x0, width, o){
    o = o || {};
    if (!(o.out > 0)) o.out = 1;
    var sh = o.shelf || shelf(), want = wanted(reaches(st, x0, width), o.out, o.cap);
    var lgs = reaches(st, x0, width).filter(M.isLogo);
    var fonts = o.fonts === false || o.text === false || !D.type || !st.blocks.some(M.isText) ? Promise.resolve() : D.type.fonts.ready(st);
    return fonts.then(function(){
      return Promise.all(want.map(function(w){
        if (!D.by[w.n]) return o.soft ? null : Promise.reject({photo: w.n});
        return picture(sh, w.n, w.size).then(null, function(err){ if (o.soft) return null; throw err; });
      }));
    }).then(function(imgs){
      return Promise.all(lgs.map(function(b){ return logoPicture(sh, b.logo).then(null, function(err){ if (o.soft) return null; throw err; }); }))
        .then(function(li){ return {imgs: imgs, logos: li}; });
    }).then(function(got){
      var pics = {};
      want.forEach(function(w, i){ pics[w.b.id] = got.imgs[i]; });
      lgs.forEach(function(b, i){ pics['logo:' + b.id] = got.logos[i]; });
      paint(ctx, st, reaches(st, x0, width), pics, x0, width, o);
      return want.map(function(w){ return w.key; }).concat(lgs.map(function(b){ return 'logo:' + b.logo; }));
    });
  }

  D.paint = {
    shelf: shelf, picture: picture, letGo: letGo, keys: keys,
    slide: function(ctx, st, k, o){ return region(ctx, st, k * W, W, o); },
    strip: function(ctx, st, o){ return region(ctx, st, 0, st.slides * W, o); }
  };
})();
"""
