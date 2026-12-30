#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""
import html
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import brand
import look

_C = look.COLOR
CSS = (":root{--bg:" + _C["cream"] + ";--panel:" + _C["paper"] + ";--ink:" + _C["ink"] + ";--soft:" + _C["ink-2"]
       + ";--soft-s:" + _C["ink-2"] + ";--line:" + _C["line"] + ";--chip:#F2F1EC;--accent:" + _C["coral-2"]
       + ";--accent-d:#B9542F;--accent-l:" + _C["coral-l"] + ";--long:" + _C["long"] + ";--quick:" + _C["quick"]
       + ";--shadow:0 1px 0 var(--line),0 1px 3px rgba(31,36,48,.06);\n--sans:" + look.SANS + ";\n"
       + "--rw:96px;--rh:156px;--pw:110px;--gap:10px;--gut:10px}") + """
@media(max-width:520px){:root{--pw:84px;--gap:8px;--gut:8px}}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%;scroll-padding-bottom:120px}
body{margin:0;background:var(--bg);color:var(--ink);font:400 15px/1.45 var(--sans)}
button{font-family:inherit}
[hidden]{display:none!important}
.wrap{display:flex;flex-direction:column;min-height:100vh;padding:0 16px}
.bar,.head,.panel,.poolsec,.plain{flex:none;width:100%;max-width:1068px;margin-left:auto;margin-right:auto}
.bar{display:flex;align-items:center;flex-wrap:wrap;gap:8px 14px;min-height:52px;padding:8px 0;border-bottom:1px solid var(--line)}
.brand b{font:600 14px/1.1 var(--sans)}.brand small{display:block;margin-top:4px;font:600 10px/1 var(--sans);letter-spacing:.14em;text-transform:uppercase;color:var(--accent)}
.bar .homelink{display:inline-flex;align-items:center;gap:.45em;font:600 13.5px/1.2 var(--sans);color:var(--panel);background:var(--ink);text-decoration:none;padding:8px 14px 8px 11px;border-radius:999px;white-space:nowrap;transition:background .15s}
.bar .homelink:hover{background:var(--accent)}.bar .homelink .short{display:none}
@media(max-width:560px){.bar .homelink .long{display:none}.bar .homelink .short{display:inline}
.brand small{margin-top:2px;font:400 11.5px/1.1 var(--sans);letter-spacing:0;text-transform:none;color:var(--soft-s)}}
.bar .kitlink{margin-left:auto;font:600 13.5px/1.2 var(--sans);color:var(--ink);text-decoration:none;background:var(--panel);border:1px solid var(--line);border-radius:999px;padding:7px 12px;transition:background .15s}
.bar .kitlink:hover{background:var(--chip)}
.head{padding:18px 0;display:grid;gap:2px}
.eyebrow{font:600 11.5px/1.3 var(--sans);letter-spacing:.08em;text-transform:uppercase;color:var(--accent)}
h1{margin:0;font:600 22px/1.25 var(--sans);overflow-wrap:anywhere}
.lede{margin:0;color:var(--soft)}
.topline{justify-self:start;margin:8px 0 0;font-size:14px;color:var(--accent-d);background:var(--accent-l);border-radius:10px;padding:7px 12px}
.plain{margin-top:22px;padding:16px 18px;background:var(--panel);border:1px solid var(--line);border-radius:14px;box-shadow:var(--shadow)}
.plain p{margin:0;font-size:16px;max-width:36em}

.panel{position:sticky;top:0;z-index:20;background:var(--panel);border:1px solid var(--line);border-radius:14px;box-shadow:0 -14px 0 0 var(--bg),var(--shadow),0 12px 20px -16px rgba(31,36,48,.45);padding:14px}
@media(max-width:520px){.panel{padding:10px;border-radius:12px}}
.phead{display:flex;flex-wrap:wrap;align-items:baseline;gap:2px 12px;margin:0 0 10px}
.phead h2,.poolhead h2{margin:0;font:600 16px/1.3 var(--sans)}
.phead .prep{order:1;font-size:13.5px;color:var(--soft)}
.phead .count{order:2;margin-left:auto;font-size:14px;color:var(--soft)}
.phead .advice{order:3;font-size:14px;color:var(--accent-d)}
.phead .advice:empty{display:none}
.rowwrap{min-height:calc(var(--rh) + 12px);max-height:max(calc(var(--rh) + 12px),calc(40vh - 104px));margin:0 calc(0px - var(--gut));overflow-y:auto;overflow-x:hidden;overscroll-behavior:contain}
.row{position:relative;display:grid;grid-template-columns:repeat(auto-fill,minmax(var(--rw),1fr));align-content:start;gap:var(--gap);padding:4px var(--gut) 8px;min-height:calc(var(--rh) + 12px)}
.rowempty{grid-column:1/-1;display:grid;place-items:center;min-height:136px;margin:0;padding:12px;color:var(--soft);text-align:center}
.ins{position:absolute;width:3px;border-radius:3px;background:var(--accent);pointer-events:none;display:none;box-shadow:0 0 0 2px rgba(212,100,63,.22)}
.ins.on{display:block}
.rowline{margin:8px 0 0;font-size:13.5px;color:var(--accent-d)}
.rowline:empty{display:none}
.legend{margin:10px 0 0;font-size:13px;line-height:1.4;color:var(--soft)}

.btn{display:inline-flex;align-items:center;justify-content:center;border:1px solid var(--line);background:var(--panel);color:var(--ink);border-radius:10px;padding:10px 16px;font:600 15px/1.2 var(--sans);cursor:pointer;transition:background .15s,border-color .15s}
.btn:hover{background:var(--chip)}
a.btn{text-decoration:none}
.btn.main{background:var(--accent);border-color:var(--accent);color:#fff}
.btn.main:hover{background:var(--accent-d);border-color:var(--accent-d)}
.btn:disabled{opacity:.45;cursor:default}
.btn:disabled:hover{background:var(--panel)}
.btn.main:disabled:hover{background:var(--accent);border-color:var(--accent)}
@media(max-width:520px){.dock .acts .btn{padding:9px 12px;font-size:14px}}

.dock{order:2;flex:none;position:sticky;bottom:0;z-index:30;margin:22px -16px 0;padding:12px 16px;background:var(--panel);border-top:1px solid var(--line)}
.dockin{max-width:1068px;margin:0 auto;text-align:center}
.acts{display:flex;flex-wrap:wrap;justify-content:center;align-items:center;gap:8px 10px}
.side{flex:1 0 100%;display:flex;flex-wrap:wrap;justify-content:center;align-items:baseline;gap:2px 10px;font-size:13px;line-height:1.35}
.why{color:var(--accent-d)}
.why:empty{display:none}
.status{color:var(--soft)}
.status.bad{color:var(--accent-d)}
@media(min-width:640px){
.acts{display:grid;grid-template-columns:1fr auto 1fr}
#back{grid-column:1;grid-row:1;justify-self:end}
#happy{grid-column:2;grid-row:1}
.side{grid-column:3;grid-row:1;justify-self:start;justify-content:flex-start;text-align:left}
}
.donerow{display:flex;flex-wrap:wrap;justify-content:center;align-items:center;gap:0 10px}
.donerow .btn,.note .btn{padding:7px 12px;font-size:13.5px;border-radius:8px}
.donerow .btn{margin-top:8px}
.doneline{margin:8px 0 0;font-size:14px;font-weight:600;color:var(--ink)}
.doneline:empty{display:none}
.doneline.since{font-weight:400;color:var(--accent-d)}
.openline{margin:4px 0 0;font-size:13px;color:var(--soft)}
.openline:empty{display:none}
.canvaline{margin:6px 0 0;font-size:13.5px;color:var(--accent-d)}
.note{margin:8px 0 0;font-size:13.5px;color:var(--accent-d);display:flex;flex-wrap:wrap;gap:8px;justify-content:center;align-items:center}
@media(max-width:520px){.dock{padding-top:10px;padding-bottom:10px}.donerow .btn{margin-top:6px}}

.tile{position:relative;user-select:none;-webkit-user-select:none;cursor:grab;outline:0}
.tile img{position:absolute;top:0;left:0;display:block;width:100%;height:100%;object-fit:cover;pointer-events:none;-webkit-user-drag:none;user-select:none}
.tile.dragging{opacity:.35}
.tile:focus-visible .ph,.pt:focus-visible{outline:3px solid var(--accent);outline-offset:-3px}
.rt{touch-action:none}
.rt .ph{position:relative;width:100%;aspect-ratio:2/3;max-height:var(--rh);border-radius:10px;overflow:hidden;background:var(--line)}
.rt .pos{position:absolute;top:5px;left:5px;padding:1px 6px;border-radius:6px;background:rgba(20,22,30,.72);color:#fff;font:600 11.5px/1.45 var(--sans);white-space:nowrap;pointer-events:none}
.rt .x{position:absolute;top:4px;right:4px;width:22px;height:22px;border:0;border-radius:50%;background:rgba(20,22,30,.65);color:#fff;font:400 15px/22px var(--sans);text-align:center;cursor:pointer;padding:0}
.rt .x:hover{background:var(--accent)}
.rt .x::after{content:'';position:absolute;top:-6px;right:-6px;bottom:-6px;left:-6px}
.rt .mk{position:absolute;left:5px;right:5px;bottom:5px;border:0;border-radius:6px;padding:4px 0;background:rgba(255,255,255,.88);color:var(--ink);font:600 11.5px/1.2 var(--sans);white-space:nowrap;cursor:pointer}
.rt .mk:hover{background:#fff}
.rt .mk.long{background:var(--long);color:#fff}
.rt .mk.quick{background:var(--quick);color:#fff}
@media(max-width:520px),(pointer:coarse){.rt .mk::after{content:'';position:absolute;left:0;right:0;top:-8px;bottom:-5px}}

.poolsec{order:1;flex:1 0 auto;margin-top:22px;border-radius:10px;outline:2px dashed transparent;outline-offset:5px;transition:outline-color .15s,background .15s,box-shadow .15s}
.poolsec.out{outline-color:var(--accent);background:var(--accent-l);box-shadow:0 0 0 5px var(--accent-l)}
.poolhead{display:flex;flex-wrap:wrap;align-items:baseline;gap:2px 12px;margin:0 0 10px}
.pool{display:grid;grid-template-columns:repeat(auto-fill,minmax(var(--pw),1fr));gap:var(--gap)}
.pt{aspect-ratio:2/3;border-radius:10px;overflow:hidden;background:var(--line);touch-action:pan-y}
.pt img{transition:opacity .15s}
.pt .num{position:absolute;top:5px;left:5px;padding:1px 6px;border-radius:6px;background:rgba(20,22,30,.72);color:#fff;font:400 12px/1.45 var(--sans);pointer-events:none}
.pt .pos{position:absolute;right:6px;bottom:6px;min-width:24px;height:24px;padding:0 6px;border-radius:999px;background:var(--accent);color:#fff;font:600 12px/24px var(--sans);text-align:center;pointer-events:none;display:none}
.pt.in img{opacity:.45}
.pt.in .pos{display:block}
.pt .cant,.rt .cant{position:absolute;top:0;right:0;bottom:0;left:0;display:none;place-items:center;padding:26px 6px 6px;text-align:center;font-size:11.5px;line-height:1.3;color:var(--ink);pointer-events:none}
.pt.cantread .cant,.rt.cantread .cant{display:grid}

body.arr-dragging,body.arr-dragging *{cursor:grabbing!important;user-select:none!important;-webkit-user-select:none!important}
.arr-lift{position:fixed;left:0;top:0;z-index:9999;pointer-events:none;will-change:transform;transform-origin:0 0}
.arr-lift .pic{width:100%;height:100%;border-radius:10px;overflow:hidden;background:var(--line);box-shadow:0 0 0 3px #fff,0 18px 36px -12px rgba(0,0,0,.5)}
.arr-lift .pic img{display:block;width:100%;height:100%;object-fit:cover}
.arr-lift .say{position:absolute;left:50%;top:100%;transform:translateX(-50%);margin-top:8px;white-space:nowrap;background:var(--ink);color:#fff;font:600 12.5px/1 var(--sans);padding:6px 10px;border-radius:8px;display:none}
.arr-lift .say.on{display:block}

.big{position:fixed;top:0;right:0;bottom:0;left:0;z-index:9000;background:rgba(20,22,30,.92);display:none;place-items:center;padding:16px;overflow:auto}
.big.on{display:grid}
.big .box{position:relative;display:grid;gap:10px;justify-items:center;max-width:100%}
.big .pic{position:relative;display:grid;place-items:center;min-width:120px;min-height:120px}
.big .pic img{display:block;max-width:min(88vw,1000px);max-height:62vh;border-radius:8px;background:var(--ink)}
.big .pic .cant,.big .pic .wait{color:#fff;font-size:15px;padding:2rem;display:none}
.big .pic.cantread img,.big .pic.notyet img{display:none}.big .pic.cantread .cant,.big .pic.notyet .wait{display:block}
.big .where{margin:0;color:#fff;font:500 14px/1.3 var(--sans);text-align:center}
.big .bacts{display:flex;flex-wrap:wrap;gap:6px;justify-content:center;align-items:center}
.big .btn{background:var(--panel);border-color:var(--panel);color:var(--ink);padding:8px 14px;font-size:14px}
.big .btn:hover{background:var(--chip);border-color:var(--chip)}
.big .btn.cur{background:var(--accent);border-color:var(--accent);color:#fff}
.big .btn.cur[data-act='mark+']{background:var(--long);border-color:var(--long)}
.big .btn.cur[data-act='mark-']{background:var(--quick);border-color:var(--quick)}
.big .btn.ghost{background:transparent;border-color:rgba(255,255,255,.55);color:#fff}
.big .btn.ghost:hover{background:rgba(255,255,255,.14)}
.big .btn:disabled{opacity:.4}
.big .btn:disabled:hover{background:var(--panel);border-color:var(--panel)}
.big .gap{width:8px}
.big .bx,.big .nav{position:absolute;border:0;background:rgba(255,255,255,.94);color:var(--ink);width:36px;height:36px;border-radius:50%;font-size:22px;line-height:1;cursor:pointer;z-index:2}
.big .bx{top:-6px;right:-6px}
.big .nav{top:calc(31vh - 18px)}.big .prev{left:-8px}.big .next{right:-8px}
@media(min-width:900px){.big .prev{left:-48px}.big .next{right:-48px}.big .bx{top:-12px;right:-48px}}
"""

MODEL_JS = r"""
(function(root){
  'use strict';
  function indexOf(row, n){ for (var i = 0; i < row.length; i++) { if (row[i].n === n) return i; } return -1; }
  function clampPos(pos, len){ pos = Math.floor(Number(pos)); if (!(pos >= 0)) pos = 0; return pos > len ? len : pos; }
  function moveTo(row, n, pos){
    var from = indexOf(row, n);
    if (from < 0) return row;
    pos = clampPos(pos, row.length);
    if (pos === from || pos === from + 1) return row;
    var out = row.slice(), it = out.splice(from, 1)[0];
    if (pos > from) pos -= 1;
    out.splice(pos, 0, it);
    return out;
  }
  function insertAt(row, n, pos, max){
    if (indexOf(row, n) >= 0) return moveTo(row, n, pos);
    if (row.length >= max) return null;
    var out = row.slice();
    out.splice(clampPos(pos, row.length), 0, {n: n, mark: ''});
    return out;
  }
  function takeOut(row, n){
    var i = indexOf(row, n);
    if (i < 0) return row;
    var out = row.slice();
    out.splice(i, 1);
    return out;
  }
  function setMark(row, n, mark){
    var i = indexOf(row, n);
    if (i < 0 || row[i].mark === mark || (mark !== '' && mark !== '+' && mark !== '-')) return row;
    var out = row.slice();
    out[i] = {n: n, mark: mark};
    return out;
  }
  function stepMark(row, n){
    var i = indexOf(row, n);
    if (i < 0) return row;
    return setMark(row, n, row[i].mark === '' ? '+' : row[i].mark === '+' ? '-' : '');
  }
  function same(a, b){
    if (a.length !== b.length) return false;
    for (var i = 0; i < a.length; i++) { if (a[i].n !== b[i].n || a[i].mark !== b[i].mark) return false; }
    return true;
  }
  function landing(rects, x, y){
    for (var i = 0; i < rects.length; i++) {
      var r = rects[i];
      if ((y < r.bottom && x < (r.left + r.right) / 2) || y < r.top) return i;
    }
    return rects.length;
  }
  function fromLists(nums, marks){
    var out = [], seen = {};
    for (var i = 0; i < nums.length; i++) {
      if (seen[nums[i]]) continue;
      seen[nums[i]] = true;
      var m = marks && marks[i];
      out.push({n: nums[i], mark: (m === '+' || m === '-') ? m : ''});
    }
    return out;
  }
  root.ArrangeModel = {indexOf: indexOf, moveTo: moveTo, insertAt: insertAt, takeOut: takeOut, setMark: setMark,
                       stepMark: stepMark, same: same, landing: landing, fromLists: fromLists};
})(typeof window !== 'undefined' ? window : this);
"""

DRAG_JS = r"""
window.arrangeDrag = function(o){
  'use strict';
  var START = 7, EDGE = 36, STEP = 12, DWELL = 250;
  var d = null, raf = null, api = {justDragged: false};

  function lift(e){
    var pic = o.picture ? o.picture(d.t) : d.t;
    var r = pic.getBoundingClientRect();
    d.ox = d.x - r.left; d.oy = d.y - r.top;
    var el = document.createElement('div');
    el.className = 'arr-lift';
    el.style.width = r.width + 'px'; el.style.height = r.height + 'px';
    var box = document.createElement('div'); box.className = 'pic';
    var img = pic.querySelector('img');
    if (img && img.getAttribute('src')) { var c = document.createElement('img'); c.alt = ''; c.src = img.getAttribute('src'); box.appendChild(c); }
    var note = document.createElement('span'); note.className = 'say';
    el.appendChild(box); el.appendChild(note);
    document.body.appendChild(el);
    d.lift = el; d.note = note; d.on = true;
    d.t.classList.add('dragging');
    document.body.classList.add('arr-dragging');
    if (!raf) raf = requestAnimationFrame(tick);
  }
  function place(){
    d.lift.style.transform = 'translate(' + (d.lx - d.ox * 1.06) + 'px,' + (d.ly - d.oy * 1.06) + 'px) scale(1.06)';
  }
  function tick(){
    raf = null;
    if (!d || !d.on) return;
    var box = o.scrollBox;
    if (box && box.scrollHeight > box.clientHeight + 1) {
      var r = box.getBoundingClientRect(), was = box.scrollTop, band = 0;
      if (d.lx >= r.left && d.lx <= r.right && d.ly >= r.top && d.ly <= r.bottom) {
        if (d.ly < r.top + EDGE) band = -1;
        else if (d.ly > r.bottom - EDGE) band = 1;
      }
      if (band !== d.band) { d.band = band; d.bandAt = Date.now(); }
      if (band && Date.now() - d.bandAt >= DWELL) {
        box.scrollTop = band < 0 ? Math.max(0, was - STEP) : Math.min(box.scrollHeight - box.clientHeight, was + STEP);
        if (box.scrollTop !== was) o.over(d.lx, d.ly, d.t);
      }
    }
    raf = requestAnimationFrame(tick);
  }
  function finish(cancel){
    if (!d) return;
    var x = d; d = null;
    if (raf) { cancelAnimationFrame(raf); raf = null; }
    document.body.classList.remove('arr-dragging');
    if (!x.on) { if (!cancel && o.click) o.click(x.t); return; }
    x.lift.remove();
    x.t.classList.remove('dragging');
    api.justDragged = true;
    setTimeout(function(){ api.justDragged = false; }, 0);
    if (cancel) { if (o.cancel) o.cancel(x.t); } else { o.drop(x.t); }
  }

  document.addEventListener('pointerdown', function(e){
    api.justDragged = false;
    if (d) return;
    if (e.isPrimary === false || e.button !== 0) return;
    var t = o.tileOf(e.target);
    if (!t) return;
    if (e.target.closest && e.target.closest('button,a,input,select,textarea,label')) return;
    var only = o.canDrag ? !o.canDrag(t, e) : false;
    d = {t: t, id: e.pointerId, x: e.clientX, y: e.clientY, lx: e.clientX, ly: e.clientY, on: false, clickOnly: only};
    if (!only) e.preventDefault();
  });
  document.addEventListener('pointermove', function(e){
    if (!d || e.pointerId !== d.id) return;
    if (e.pointerType === 'mouse' && e.buttons === 0) { finish(true); return; }
    d.lx = e.clientX; d.ly = e.clientY;
    if (!d.on) {
      if (Math.sqrt((d.lx - d.x) * (d.lx - d.x) + (d.ly - d.y) * (d.ly - d.y)) < START) return;
      if (d.clickOnly) { d = null; return; }
      lift(e);
    }
    place();
    o.over(d.lx, d.ly, d.t);
  });
  document.addEventListener('pointerup', function(e){ if (d && e.pointerId === d.id) finish(false); });
  document.addEventListener('pointercancel', function(e){ if (d && e.pointerId === d.id) finish(true); });
  window.addEventListener('blur', function(){ finish(true); });
  document.addEventListener('visibilitychange', function(){ if (document.hidden) finish(true); });
  document.addEventListener('keydown', function(e){
    if (d && e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); finish(true); }
  }, true);

  api.say = function(text){ if (d && d.note) { d.note.textContent = text || ''; d.note.classList.toggle('on', !!text); } };
  api.active = function(){ return !!(d && d.on); };
  api.busy = function(){ return !!d; };
  return api;
};
"""

PICKER_JS = r"""
(function(){
  'use strict';
  var M = window.ArrangeModel;
  var KIT = document.body.dataset.kit, PIECE = document.body.dataset.piece;
  var Q = 'kit=' + encodeURIComponent(KIT);
  var $ = function(id){ return document.getElementById(id); };
  var el = function(tag, cls, text){ var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };

  var WORDS = {
    reel: {
      label: 'Reel', thing: 'reel', rowname: 'Your reel',
      help: 'Your reel, in the order it plays. Drag a photo to move it. Drag one up from below to add it. Click any photo to see it big.',
      legend: 'Under each photo: how long it stays on screen. Normal, Longer or Quicker. Longer stays on screen about twice as long. Quicker gets the shortest time, one beat.',
      few: 'A reel needs at least 2 photos.', full: 'A reel holds up to 60 photos. Take one out first.',
      done: 'Saved. Go back to the chat and say “done”, and I’ll put this order on the reel page, where you add your song and make the reel.',
      doneAgain: 'Saved. Go back to the chat and say “done”, and I’ll put this order on the reel page, where you can make a new reel. The one already in CapCut stays as it is.'
    },
    carousel: {
      label: 'Carousel', thing: 'carousel', rowname: 'Your carousel',
      help: 'Your carousel, in the order people swipe. Drag a photo to move it. Drag one up from below to add it. Click any photo to see it big.',
      legend: 'The first photo is the one people see in their feed, so lead with your strongest.',
      few: 'A carousel needs at least 2', full: 'Instagram allows up to 20. Take one out first.',
      done: 'Saved.', doneAgain: 'Saved.',
      making: 'Making your slides...', same: 'Your slides are already in this order.',
      slow: 'This is taking longer than it should. Tell the Assistant.',
      canva: 'Your Canva slides still show the old photos. Say “redo the Canva carousel” to the Assistant.'
    }
  };
  var T = WORDS[PIECE] || WORDS.reel;
  var MARK = {'': 'Normal', '+': 'Longer', '-': 'Quicker'};
  var SAVED = 'Saved', SAVING = 'Saving...', RETRY = 'Not saved yet. Trying again...';
  var CANT_REACH = 'Could not reach the Assistant. Tell the Assistant in the chat instead.';
  var CANT_READ = 'Can’t read this photo right now';
  var SINCE = 'You’ve changed it since. Press the button again when it’s right.';
  var NEWER = 'This order was changed somewhere else. Here’s the newest.';
  var PAGE = (Math.random().toString(36).slice(2, 12) + Date.now().toString(36)).replace(/[^a-z0-9]/g, '');
  var TAKE_OUT = 'Drop here to take it out';

  var rowEl = $('row'), wrapEl = $('rowwrap'), panelEl = $('panel'), poolEl = $('pool'), poolSec = $('poolsec'), dockEl = $('dock');
  var insEl = el('div', 'ins'), emptyEl = el('p', 'rowempty', 'Nothing picked yet. Drag photos up from below.');
  var happyBtn = $('happy'), backBtn = $('back');

  var S = null;
  var by = {};
  var row = [], first = [];
  var rev = 0;
  var happyRev = null;
  var blocked = false;
  var rowNodes = {}, poolNodes = {};
  var saving = false, dirty = false, wantDone = false, timer = null, retryT = null, pollT = null, watchT = null;
  var target = null;
  var jobWait = null;
  var jobSince = 0;
  var jobWords = '';
  var jobT = null;
  var shown = null;
  var JOB_LIMIT = 180000;

  $('eyebrow').textContent = T.label;
  $('help').textContent = T.help;
  $('rowname').textContent = T.rowname;
  $('legend').textContent = T.legend;

  function url(p, size){ return '/kit-photo?' + Q + '&n=' + p.n + '&size=' + size + '&v=' + encodeURIComponent(p.v || ''); }
  function ratio(p){ var w = p.w, h = p.h; if (!(w > 0 && h > 0)) return 1; return Math.max(0.5, Math.min(2.2, w / h)); }
  function inRow(n){ return M.indexOf(row, n); }
  function max(){ return (S && S.limits && S.limits.max) || 60; }
  function min(){ return (S && S.limits && S.limits.min) || 2; }

  function setPicture(holder, p){
    var img = holder.querySelector('img');
    var tile = holder.closest('.tile');
    if (p.have) {
      if (!img) { img = document.createElement('img'); img.alt = ''; img.decoding = 'async'; if (tile.classList.contains('pt')) img.loading = 'lazy'; holder.insertBefore(img, holder.firstChild); }
      var u = url(p, 's');
      if (img.getAttribute('src') !== u) img.setAttribute('src', u);
    }
    tile.classList.toggle('cantread', !p.have && !!p.missing);
  }
  function poolTile(p){
    var t = el('div', 'tile pt');
    t.dataset.n = p.n; t.tabIndex = 0; t.style.setProperty('--r', ratio(p));
    t.appendChild(el('span', 'num', '#' + p.n));
    t.appendChild(el('span', 'pos'));
    t.appendChild(el('span', 'cant', CANT_READ));
    setPicture(t, p);
    return t;
  }
  function rowTile(p){
    var t = el('div', 'tile rt');
    t.dataset.n = p.n; t.tabIndex = 0; t.style.setProperty('--r', ratio(p));
    var ph = el('div', 'ph');
    ph.appendChild(el('span', 'pos'));
    ph.appendChild(el('span', 'cant', CANT_READ));
    var x = el('button', 'x', '×'); x.type = 'button'; x.title = 'Take it out'; x.setAttribute('aria-label', 'Take it out');
    ph.appendChild(x);
    t.appendChild(ph);
    if (PIECE === 'reel') { var mk = el('button', 'mk', MARK['']); mk.type = 'button'; t.appendChild(mk); }
    setPicture(ph, p);
    return t;
  }
  function buildPool(){
    poolEl.textContent = ''; poolNodes = {};
    var frag = document.createDocumentFragment();
    S.photos.forEach(function(p){ var t = poolTile(p); poolNodes[p.n] = t; frag.appendChild(t); });
    poolEl.appendChild(frag);
    $('poolname').textContent = 'All ' + S.total + (S.total === 1 ? ' photo' : ' photos');
  }
  function draw(){
    var seen = {};
    row.forEach(function(it, i){
      var t = rowNodes[it.n];
      if (!t) { t = rowTile(by[it.n]); rowNodes[it.n] = t; }
      rowEl.appendChild(t);
      t.querySelector('.pos').textContent = (i + 1) + ' · #' + it.n;
      var mk = t.querySelector('.mk');
      if (mk) { mk.textContent = MARK[it.mark]; mk.className = 'mk' + (it.mark === '+' ? ' long' : it.mark === '-' ? ' quick' : ''); }
      seen[it.n] = true;
    });
    Object.keys(rowNodes).forEach(function(n){ if (!seen[n]) { rowNodes[n].remove(); delete rowNodes[n]; } });
    if (row.length) { if (emptyEl.parentNode) emptyEl.remove(); } else rowEl.appendChild(emptyEl);
    rowEl.appendChild(insEl);
    Object.keys(poolNodes).forEach(function(n){
      var i = inRow(Number(n)), t = poolNodes[n];
      t.classList.toggle('in', i >= 0);
      t.querySelector('.pos').textContent = i >= 0 ? String(i + 1) : '';
    });
    lines();
  }
  function lines(){
    var n = row.length, lim = (S && S.limits) || {best: [8, 14]};
    $('count').textContent = n + (n === 1 ? ' photo' : ' photos');
    var adv = '';
    if (PIECE === 'reel') { if (n < lim.best[0] || n > lim.best[1]) adv = lim.best[0] + ' to ' + lim.best[1] + ' works best'; }
    else if (n < 2) adv = 'A carousel needs at least 2';
    else if (n > lim.best[1]) adv = lim.best[0] + ' to ' + lim.best[1] + ' usually works best';
    $('advice').textContent = adv;
    backBtn.hidden = M.same(row, first);
    happyBtn.disabled = blocked || n < min() || n > max();
    $('why').textContent = n < min() ? T.few : n > max() ? T.full : '';
    var d = $('doneline'), text = '', since = false, folder = false, canva = false;
    if (PIECE === 'carousel') {
      if (wantDone) text = '';
      else if (jobWait != null) text = jobWords || T.making;
      else if (shown && shown.rev === rev && !dirty && !saving) {
        text = shown.line;
        folder = shown.kind === 'done' || shown.kind === 'same';
        canva = folder && !!(S && S.canva);
      }
      else if (shown || (happyRev != null && happyRev !== rev)) { text = SINCE; since = true; }
    } else if (happyRev != null) {
      if (happyRev === rev && !dirty && !saving) text = S && S.reel_made && PIECE === 'reel' ? T.doneAgain : T.done;
      else if (!wantDone) { text = SINCE; since = true; }
    }
    d.textContent = text; d.classList.toggle('since', since);
    var ob = $('openfolder'), ol = $('openline'), cl = $('canvaline'), lo = $('layout');
    if (ob) { ob.hidden = !folder; if (!folder && ol) ol.textContent = ''; }
    if (lo) { lo.hidden = !folder; if (folder) lo.href = '/design.html?' + Q; }
    if (cl) { cl.hidden = !canva; cl.textContent = canva ? T.canva : ''; }
  }
  function ended(J){ return J.state === 'done' || J.state === 'same' || J.state === 'problem'; }
  function takeJob(J){
    if (PIECE !== 'carousel') return;
    if (jobWait != null) {
      if (J && ended(J) && J.rev === jobWait) { shown = {rev: J.rev, kind: J.state, line: J.line}; jobWait = null; stopJobPoll(); return; }
      if (J && typeof J.rev === 'number' && J.rev > jobWait) { jobWait = null; jobWords = ''; stopJobPoll(); }
      else {
        if (Date.now() - jobSince > JOB_LIMIT) { shown = {rev: jobWait, kind: 'slow', line: T.slow}; jobWait = null; stopJobPoll(); }
        return;
      }
    }
    if (!J || J.rev !== rev) return;
    if (ended(J)) shown = {rev: J.rev, kind: J.state, line: J.line};
    else if (!(shown && shown.kind === 'slow' && shown.rev === J.rev)) { jobWait = J.rev; jobSince = Date.now(); jobWords = ''; shown = null; jobPoll(); }
  }
  function jobPoll(){
    if (jobT) return;
    jobT = setInterval(function(){
      if (jobWait == null) { stopJobPoll(); return; }
      getState().then(function(j){
        if (jobWait == null) return;
        if (j && j.ok && j.stamp !== S.stamp) { jobWait = null; stopJobPoll(); photosChanged(); return; }
        if (j && j.ok && j.rev !== rev && idle()) { adopt(j); status(SAVED); return; }
        if (j && j.ok) { S.canva = j.canva; S.job = j.job; }
        takeJob(j && j.ok ? j.job : null);
        lines();
      }).catch(function(){
        takeJob(null); lines();
      });
    }, 1200);
  }
  function stopJobPoll(){ if (jobT) { clearInterval(jobT); jobT = null; } }
  function status(text, bad){ var s = $('status'); s.textContent = text || ''; s.classList.toggle('bad', !!bad); }
  function rowLine(text){ $('rowline').textContent = text || ''; }
  function note(text, reload){
    var n = $('note'); n.textContent = '';
    if (!text) { n.hidden = true; return; }
    n.appendChild(el('span', '', text));
    if (reload) { var b = el('button', 'btn', 'Reload'); b.type = 'button'; b.addEventListener('click', function(){ location.reload(); }); n.appendChild(b); }
    n.hidden = false;
  }
  function topLines(){
    var a = $('l-missing'), b = $('l-dropped'), c = $('prep');
    var miss = S.photos.some(function(p){ return p.missing; });
    a.hidden = !miss; a.textContent = miss ? 'Some photos can’t be read right now. Is the drive plugged in?' : '';
    var k = (S.dropped || []).length;
    b.hidden = !k; b.textContent = k ? (k === 1 ? '1 photo is no longer in this shoot, so it was taken out.' : k + ' photos are no longer in this shoot, so they were taken out.') : '';
    var made = S.photos.filter(function(p){ return p.have; }).length;
    var waiting = S.photos.some(function(p){ return !p.have && !p.missing; });
    c.hidden = !waiting; c.textContent = waiting ? 'Getting your photos ready: ' + made + ' of ' + S.total : '';
    return waiting;
  }

  function adopt(j){
    var rebuild = !S || S.stamp !== j.stamp || S.total !== j.total;
    S = j; by = {};
    j.photos.forEach(function(p){ by[p.n] = p; });
    var known = function(it){ return !!by[it.n]; };
    row = M.fromLists(j.now.nums, j.now.marks).filter(known);
    first = M.fromLists(j.first.nums, j.first.marks).filter(known);
    rev = j.rev; happyRev = j.happy ? j.happy.rev : null;
    jobWait = null; shown = null; jobWords = ''; stopJobPoll();
    takeJob(j.job);
    $('title').textContent = j.name + ' ' + T.thing;
    document.title = j.name + ' ' + T.thing;
    var kl = $('kitlink');
    if (j.kit_page) { kl.href = '/content/' + encodeURIComponent(KIT) + '/Post%20kit.html'; kl.hidden = false; } else kl.hidden = true;
    if (rebuild) { Object.keys(rowNodes).forEach(function(n){ rowNodes[n].remove(); }); rowNodes = {}; buildPool(); }
    else j.photos.forEach(refreshPhoto);
    draw();
    if (showing != null) { if (by[showing]) openBig(showing); else closeBig(); }
    if (topLines()) poll();
  }
  function refreshPhoto(p){
    var was = by[p.n];
    by[p.n] = p;
    if (poolNodes[p.n]) setPicture(poolNodes[p.n], p);
    if (rowNodes[p.n]) setPicture(rowNodes[p.n].querySelector('.ph'), p);
    if (showing === p.n && (!was || was.have !== p.have || was.missing !== p.missing || was.v !== p.v)) openBig(p.n);
  }
  function getState(){
    return fetch('/arrange-state?' + Q + '&page=' + PIECE, {cache: 'no-store'}).then(function(r){ return r.json(); });
  }
  function start(){
    getState().then(function(j){
      $('l-reach').hidden = true;
      if (!j || !j.ok) { var a = $('l-reach'); a.textContent = (j && j.words) || CANT_REACH; a.hidden = false; return; }
      adopt(j);
      status(SAVED);
      watch();
    }).catch(function(){
      var a = $('l-reach'); a.textContent = CANT_REACH; a.hidden = false;
      setTimeout(start, 2000);
    });
  }
  function idle(){ return !!S && !blocked && !saving && !dirty && !wantDone && !drag.busy(); }
  function follow(j){
    if (j.stamp !== S.stamp) { stopPoll(); photosChanged(); return; }
    if (j.rev !== rev) { adopt(j); status(SAVED); return; }
    var h = j.happy ? j.happy.rev : null;
    if (h !== happyRev || j.reel_made !== S.reel_made) { happyRev = h; S.reel_made = j.reel_made; lines(); }
    if (PIECE === 'carousel') { S.canva = j.canva; S.job = j.job; takeJob(j.job); lines(); }
  }
  function watch(){
    if (watchT) return;
    watchT = setInterval(function(){
      if (pollT || jobT || document.hidden || !idle()) return;
      var asked = rev;
      getState().then(function(j){
        if (j && j.ok && idle() && rev === asked) follow(j);
      }).catch(function(){});
    }, 4000);
  }
  function poll(){
    if (pollT) return;
    var tries = 0;
    pollT = setInterval(function(){
      tries += 1;
      getState().then(function(j){
        if (!j || !j.ok) return;
        if (j.stamp !== S.stamp) { photosChanged(); stopPoll(); return; }
        if (j.rev !== rev && idle()) { adopt(j); status(SAVED); }
        S.photos = j.photos; S.previews = j.previews;
        j.photos.forEach(refreshPhoto);
        if (!topLines() || tries > 500) stopPoll();
      }).catch(function(){});
    }, 1200);
  }
  function stopPoll(){ if (pollT) { clearInterval(pollT); pollT = null; } }
  function photosChanged(){
    blocked = true; dirty = false; wantDone = false;
    jobWait = null; shown = null; stopJobPoll();
    clearTimeout(timer); clearTimeout(retryT);
    status('');
    note('The photos in this shoot changed since this page opened.', true);
    lines();
  }

  function changed(next){
    if (blocked || next === row || next == null) return false;
    row = next;
    rowLine('');
    note('');
    draw();
    dirty = true;
    status(SAVING);
    clearTimeout(timer);
    timer = setTimeout(send, 400);
    lines();
    return true;
  }
  function send(){
    clearTimeout(timer); clearTimeout(retryT);
    if (saving || blocked || !S) return;
    if (wantDone && (row.length < min() || row.length > max())) wantDone = false;
    if (!dirty && !wantDone) return;
    var done = wantDone;
    saving = true; dirty = false;
    var body = {kit: KIT, piece: PIECE, stamp: S.stamp, base: rev, page: PAGE, done: done,
                nums: row.map(function(it){ return it.n; }), marks: row.map(function(it){ return it.mark; })};
    status(SAVING);
    fetch('/arrange', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)})
      .then(function(r){
        if (r.status >= 500) throw new Error('no answer');
        return r.json().then(function(j){ return {code: r.status, j: j}; });
      })
      .then(function(res){
        saving = false;
        var j = res.j || {};
        if (res.code === 200 && j.ok) {
          if (typeof j.rev === 'number') rev = j.rev;
          if (done) {
            wantDone = false; happyRev = rev;
            if (PIECE === 'carousel') {
              stopJobPoll();
              if (j.job) { jobWait = rev; jobSince = Date.now(); jobWords = j.line || ''; shown = null; jobPoll(); }
              else { jobWait = null; shown = {rev: rev, kind: j.same ? 'same' : 'problem', line: j.line || T.same}; }
            }
          }
          if (dirty || wantDone) { send(); return; }
          status(SAVED); lines();
          return;
        }
        if (res.code === 409 && j.why === 'photos') { photosChanged(); return; }
        if (res.code === 409 && j.why === 'newer' && j.state && j.state.ok) {
          dirty = false; wantDone = false;
          adopt(j.state);
          status(SAVED);
          note(NEWER, false);
          return;
        }
        if (res.code === 404) {
          dirty = true;
          status(j.words || CANT_REACH, true); lines();
          retryT = setTimeout(send, 2000);
          return;
        }
        wantDone = false;
        status('');
        note(j.words || CANT_REACH, true); lines();
      })
      .catch(function(){
        saving = false; dirty = true;
        status(RETRY, true); lines();
        retryT = setTimeout(send, 2000);
      });
  }

  rowEl.addEventListener('click', function(e){
    if (drag.justDragged) return;
    var b = e.target.closest('button'); if (!b) return;
    var t = b.closest('.rt'); if (!t) return;
    var n = Number(t.dataset.n);
    if (b.classList.contains('x')) changed(M.takeOut(row, n));
    else if (b.classList.contains('mk')) changed(M.stepMark(row, n));
  });
  backBtn.addEventListener('click', function(){ changed(first.slice()); });
  happyBtn.addEventListener('click', function(){
    if (blocked || row.length < min() || row.length > max()) return;
    wantDone = true;
    status(SAVING); lines();
    send();
  });

  var openBtn = $('openfolder');
  if (openBtn) openBtn.addEventListener('click', function(){
    var line = $('openline');
    line.textContent = 'Opening...';
    fetch('/open?' + Q + '&sub=Carousel', {cache: 'no-store'})
      .then(function(r){ return r.json(); })
      .then(function(j){ line.textContent = (j && j.words) || CANT_REACH; })
      .catch(function(){ line.textContent = CANT_REACH; });
  });

  function clearMarks(){ insEl.classList.remove('on'); poolSec.classList.remove('out'); drag.say(''); }
  function inside(r, x, y){ return x >= r.left && x <= r.right && y >= r.top && y <= r.bottom; }
  function showBar(pos, tiles, x, y){
    var rr = rowEl.getBoundingClientRect(), left, top, h;
    if (!tiles.length) { left = 8; top = 8; h = wrapEl.clientHeight > 60 ? Math.min(132, wrapEl.clientHeight - 20) : 96; }
    else {
      var at = pos < tiles.length ? tiles[pos] : null, before = pos > 0 ? tiles[pos - 1] : null, a, useBefore = false;
      if (!at) useBefore = true;
      else if (before) {
        var ar = at.getBoundingClientRect(), br = before.getBoundingClientRect();
        if (ar.top > br.top + 4 && y < ar.top) useBefore = true;
      }
      if (useBefore) { a = before.querySelector('.ph').getBoundingClientRect(); left = a.right - rr.left + 4; }
      else { a = at.querySelector('.ph').getBoundingClientRect(); left = a.left - rr.left - 7; }
      top = a.top - rr.top; h = a.height;
    }
    insEl.style.left = left + 'px'; insEl.style.top = top + 'px'; insEl.style.height = h + 'px';
    insEl.classList.add('on');
  }
  function over(x, y, t){
    clearMarks();
    target = null;
    var n = Number(t.dataset.n), fromRow = t.classList.contains('rt'), at = inRow(n);
    if (dockEl && inside(dockEl.getBoundingClientRect(), x, y)) return;
    if (inside(wrapEl.getBoundingClientRect(), x, y)) {
      var tiles = Array.prototype.slice.call(rowEl.querySelectorAll('.rt'));
      var pos = M.landing(tiles.map(function(k){ return k.getBoundingClientRect(); }), x, y);
      if (at >= 0 && (pos === at || pos === at + 1)) return;
      if (at < 0 && row.length >= max()) { target = {kind: 'full'}; drag.say('Take one out first'); return; }
      target = {kind: 'in', pos: pos};
      showBar(pos, tiles, x, y);
      return;
    }
    if (inside(panelEl.getBoundingClientRect(), x, y)) return;
    if (fromRow && inside(poolSec.getBoundingClientRect(), x, y)) {
      target = {kind: 'out'};
      poolSec.classList.add('out');
      drag.say(TAKE_OUT);
    }
  }
  function drop(t){
    var n = Number(t.dataset.n), tg = target;
    target = null; clearMarks();
    if (!tg || blocked) return;
    if (tg.kind === 'full') { rowLine(T.full); return; }
    if (tg.kind === 'out') { changed(M.takeOut(row, n)); return; }
    var next = M.insertAt(row, n, tg.pos, max());
    if (next == null) { rowLine(T.full); return; }
    changed(next);
  }
  var drag = window.arrangeDrag({
    tileOf: function(target){ var t = target && target.closest ? target.closest('.tile') : null; return t && (rowEl.contains(t) || poolEl.contains(t)) ? t : null; },
    canDrag: function(t, e){ return !blocked && !!S && !(e.pointerType === 'touch' && t.classList.contains('pt')); },
    picture: function(t){ return t.classList.contains('rt') ? t.querySelector('.ph') : t; },
    over: over, drop: drop,
    cancel: function(){ target = null; clearMarks(); },
    click: function(t){ openBig(Number(t.dataset.n)); },
    scrollBox: wrapEl
  });

  var big = $('big'), bigPic = big.querySelector('.pic'), bigImg = big.querySelector('img');
  var showing = null;
  function order(){
    var out = row.map(function(it){ return it.n; });
    S.photos.forEach(function(p){ if (inRow(p.n) < 0) out.push(p.n); });
    return out;
  }
  function bbtn(text, act, opts){
    var b = el('button', 'btn' + (opts && opts.cls ? ' ' + opts.cls : ''), text);
    b.type = 'button'; b.dataset.act = act;
    if (opts && opts.off) b.disabled = true;
    return b;
  }
  function bigActs(){
    var n = showing, i = inRow(n), acts = big.querySelector('.bacts'), where = big.querySelector('.where');
    acts.textContent = '';
    if (i >= 0) {
      where.textContent = 'Number ' + (i + 1) + ' of ' + row.length + ' in your ' + T.thing + '.';
      acts.appendChild(bbtn('Move it earlier', 'earlier', {off: i === 0}));
      acts.appendChild(bbtn('Move it later', 'later', {off: i === row.length - 1}));
      acts.appendChild(bbtn('Take it out', 'out', {cls: 'ghost'}));
      if (PIECE === 'reel') {
        acts.appendChild(el('span', 'gap'));
        ['', '+', '-'].forEach(function(m){ acts.appendChild(bbtn(MARK[m], 'mark' + m, {cls: row[i].mark === m ? 'cur' : ''})); });
      }
    } else {
      var full = row.length >= max();
      where.textContent = 'Not in your ' + T.thing + '.' + (full ? ' ' + T.full : '');
      acts.appendChild(bbtn('Add it to the end', 'add', {off: full || blocked}));
    }
  }
  function openBig(n){
    var p = by[n]; if (!p) return;
    showing = n;
    bigPic.classList.toggle('cantread', !p.have && !!p.missing);
    bigPic.classList.toggle('notyet', !p.have && !p.missing);
    if (p.have) {
      bigImg.setAttribute('src', url(p, 's'));
      var sharp = new Image();
      sharp.onload = function(){ if (showing === n) bigImg.setAttribute('src', sharp.src); };
      sharp.src = url(p, 'l');
    } else bigImg.removeAttribute('src');
    bigActs();
    big.classList.add('on');
  }
  function closeBig(){ big.classList.remove('on'); showing = null; }
  function step(by1){ var o = order(), i = o.indexOf(showing); if (i < 0 || !o.length) return; openBig(o[(i + by1 + o.length) % o.length]); }
  big.addEventListener('click', function(e){
    var b = e.target.closest('button');
    if (!b) { if (e.target === big || e.target.classList.contains('box')) closeBig(); return; }
    if (b.classList.contains('bx')) { closeBig(); return; }
    if (b.classList.contains('prev')) { step(-1); return; }
    if (b.classList.contains('next')) { step(1); return; }
    var n = showing, i = inRow(n), act = b.dataset.act;
    if (act === 'earlier' && i > 0) changed(M.moveTo(row, n, i - 1));
    else if (act === 'later' && i >= 0 && i < row.length - 1) changed(M.moveTo(row, n, i + 2));
    else if (act === 'out') changed(M.takeOut(row, n));
    else if (act === 'add') { var next = M.insertAt(row, n, row.length, max()); if (next == null) rowLine(T.full); else changed(next); }
    else if (act && act.indexOf('mark') === 0) changed(M.setMark(row, n, act.slice(4)));
    if (showing != null) bigActs();
  });
  document.addEventListener('keydown', function(e){
    if (big.classList.contains('on')) {
      if (e.key === 'Escape') { e.preventDefault(); closeBig(); }
      else if (e.key === 'ArrowRight') { e.preventDefault(); step(1); }
      else if (e.key === 'ArrowLeft') { e.preventDefault(); step(-1); }
      return;
    }
    if ((e.key === 'Enter' || e.key === ' ') && e.target && e.target.classList && e.target.classList.contains('tile')) {
      e.preventDefault(); openBig(Number(e.target.dataset.n));
    }
  });

  start();
})();
"""

LAY_OUT = "Lay out the slides"
LAY_OUT_TITLE = "Put photos side by side, add your own words and colors, and save the finished slides."

BACK_HOME = ("<a class='homelink' href='/home'><span aria-hidden='true'>&larr;</span>"
             "<span class='long'>Back to home</span><span class='short'>Home</span></a>")


def _shell(title, body_attrs, inner, scripts=""):
    return ("<!doctype html><html lang='en'><head><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width,initial-scale=1'>"
            "<title>" + html.escape(title) + "</title><style>" + look.font_css() + CSS + "</style></head><body" + body_attrs + ">"
            "<div class='wrap'><div class='bar'>" + BACK_HOME + brand.bar()
            + inner + scripts + "</body></html>")


def plain_page(words):
    inner = ("</div><div class='plain'><p>" + html.escape(words) + "</p></div></div>")
    return _shell(brand.title(), "", inner)


def page_html(kit_name, piece):
    attrs = " data-kit='" + html.escape(kit_name, quote=True) + "' data-piece='" + html.escape(piece, quote=True) + "'"
    inner = (
        "<a class='kitlink' id='kitlink' hidden>Back to the post kit</a></div>"
        "<header class='head'><span class='eyebrow' id='eyebrow'></span><h1 id='title'></h1>"
        "<p class='lede' id='help'></p>"
        "<p class='topline' id='l-reach' hidden></p><p class='topline' id='l-missing' hidden></p><p class='topline' id='l-dropped' hidden></p>"
        "</header>"
        "<section class='panel' id='panel'>"
        "<div class='phead'><h2 id='rowname'></h2><span class='count' id='count'></span><span class='advice' id='advice'></span><span class='prep' id='prep' hidden></span></div>"
        "<div class='rowwrap' id='rowwrap'><div class='row' id='row'></div></div>"
        "<p class='rowline' id='rowline'></p>"
        "<p class='legend' id='legend'></p>"
        "</section>"
        "<div class='dock' id='dock'><div class='dockin'>"
        "<div class='acts'><button class='btn' id='back' type='button' hidden>Back to my pick</button>"
        "<button class='btn main' id='happy' type='button' disabled>I&rsquo;m happy with this order</button>"
        "<span class='side'><span class='why' id='why'></span><span class='status' id='status'></span></span></div>"
        "<div class='donerow'><p class='doneline' id='doneline'></p>"
        "<button class='btn' id='openfolder' type='button' hidden>Open the Carousel folder</button>"
        "<a class='btn' id='layout' title='" + html.escape(LAY_OUT_TITLE, quote=True) + "' hidden>" + html.escape(LAY_OUT) + "</a></div>"
        "<p class='openline' id='openline'></p>"
        "<p class='canvaline' id='canvaline' hidden></p>"
        "<p class='note' id='note' hidden></p>"
        "</div></div>"
        "<section class='poolsec' id='poolsec'><div class='poolhead'><h2 id='poolname'></h2></div>"
        "<div class='pool' id='pool'></div></section>"
        "</div>"
        "<div class='big' id='big'><div class='box'>"
        "<button class='bx' type='button' aria-label='Close'>&#215;</button>"
        "<button class='nav prev' type='button' aria-label='Previous'>&#8249;</button>"
        "<div class='pic'><img alt=''><span class='cant'>Can&rsquo;t read this photo right now</span>"
        "<span class='wait'>Getting this photo ready...</span></div>"
        "<button class='nav next' type='button' aria-label='Next'>&#8250;</button>"
        "<p class='where'></p><div class='bacts'></div></div></div>"
    )
    scripts = "<script>" + MODEL_JS + "</script><script>" + DRAG_JS + "</script><script>" + PICKER_JS + "</script>"
    return _shell(brand.title("Reel" if piece == "reel" else "Carousel"), attrs, inner, scripts)


if __name__ == "__main__":
    print(len(page_html("A kit", "reel")), "characters")
