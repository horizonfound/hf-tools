#!/usr/bin/env python3
"""The talking reel page's script, step 2's script column (Nicole's handoff v24, pages/talking-reel.html, built our
way): the sentences, a click on a word, the highlight bar, the Move row, the bars above the words (a photo
stretch, or a video's), dragging a bar, and a bar's menu. One string of JavaScript and nothing else. It stands on
talking_js_core.py (window.Talk); the two pickers are talking_js_pick.py.

Hers, kept (each has its check in tests/talking_page_check.py --only script):
  - a sentence is a box of words; a cut word is crossed out, a punch in underlined, a slow zoom dashed, a sped-up
    word blue; a sentence that is all cut is faint and has no Move row;
  - a click on a word jumps to 0.05 s before it and stops there (v41, Nicole: only the spacebar or play plays; in
    the cut version, a cut word plays from the next piece kept); it does nothing while words are highlighted, or when it lands on a bar;
  - highlight words and the bar comes up above them: + Add photos, + Add video | Cut, Bring back | Punch in,
    Slow zoom, No zoom. Adding is ONLY from there: no plus, no "add" that shows on hover;
  - under a sentence the only row is Move: None / Punch in / Slow zoom, with "on part of it". No Photo row;
  - a photo stretch (or a video) is a bar lying over its words: 44 px of room above the words ONLY in a sentence
    that has one; the bar's pieces bridge the spaces; up to 8 small photos and the spot's short name on its first
    piece, again at each sentence it runs into; handles only at its true ends. A video's bar is blue-green, with
    its first still and "▶ name";
  - press a bar: under 5 px is a click and opens its menu; an end snaps to the nearest word (sideways distance
    plus three times the up-and-down distance; a start to a word's left edge, an end to its right edge, a move to
    its middle); a start never passes the end nor an end the start; a move keeps the length and stops at the first
    and last word; dropped onto another stretch it trims or splits that one (setRange); the toast says where;
  - the menu: the words in quotes (70 characters), the four spots, Change, Remove (this one / all N), and "Put it
    back" only when it was moved. It opens under the bar, or above it when it would go under the dock; it closes
    on Escape, on a press anywhere outside it and outside a bar, and when a bar drag starts;
  - fixing a word the transcriber got wrong (her v27, Nov 17): double-click a word, or highlight a few and press
    Fix the words (the bar's fourth group), and a small box opens above the word with the words in it; the video
    pauses; Enter or Fix saves, Esc or × closes, Undo fix (shown only when one of them was fixed) goes back to
    what was heard. The same number of words typed as highlighted: one each; otherwise all of it goes on the
    first word and the rest show nothing (grey, slanted, showing the heard word). A fix is a save of the WHOLE
    map ({fixes: {word number: the right words}}), one Undo step, through T.save like every edit; a word typed
    equal to what was heard is no fix. A fixed word is underlined (dotted, coral) and its hover line says what
    was heard; a single click still plays from it (the first click of the two plays, the box pauses). An empty
    box gives her toast and saves nothing. A fix on a cut word is allowed (crossed out and fixed).
Her pitfalls, kept as rules:
  - a stretch is always looked up by its START WORD at the moment of a press (findShot), never kept across a
    refresh: every save here is a function that builds what to save when its turn comes;
  - a refresh never redraws the script while words are highlighted (the highlight bar would vanish under the
    cursor): it is drawn once the highlight is let go;
  - the 3-second look waits during a bar drag (T.busy) and while the menu is open (talking_js_core.py's quiet).
Ours:
  - everything is put on the page as text and elements, never as HTML from a string;
  - the Move chips are real buttons; a small photo or a still that is not there yet shows nothing, not a broken
    picture, and a photo's small copy that was not made when the page opened shows by itself once it is
    (lookForCopies: the whole state is asked for every few seconds only while one on the page is missing);
  - a bar drag ends, saving nothing, when the button turns out to have been let go where the page did not see
    it (a move with no button held, the Mac's own menu, the window losing the keyboard); a Control-click starts
    none; and the menu opens beside the bar as it is at the release, even if the script was drawn again since
    the press;
  - the fix box: a fixed word's hover line is set as an attribute, never written into markup; the box is placed
    with her arithmetic and is placed again when the page scrolls (hers stays where it was), and closes when its
    word has scrolled out of the window; the script is never drawn again under the open box (the 3-second look
    waits, T.fixOpen, and what arrives is drawn when it closes); a press inside the box or on the highlight bar
    does not close it; a key typed in it never reaches the video or the timeline (T.pickerOpen counts the box),
    and Escape in it closes the box and nothing else; the fix's map is built when its save's turn comes, on the
    state the save before it left; her toast comes only once the save got through (a refusal keeps its own).

What the later parts use from here: T.SELSHOT (the start word of the stretch picked, or null) and T.markShot()
(it also says 'shot' to whoever listens: the timeline marks its block); T.pickedWords (a function the timeline
may set: the words of the clip picked there) and T.markPicked(); T.jumpToWord(i); T.togglePlay() (the plain one
here; the preview's part puts its own in its place) and T.frame (the preview's, called when there is one);
T.selectedWords(), T.findShot(a), T.shotsOut(list), T.thumbs(x, box, max), T.photoUrl(n, size), T.stillUrl(key),
T.renderScript(), T.closeMenu(), T.spotShort; and the fix box: T.openFix(a, b, el), T.closeFix(), T.fixOpen()
(the pickers' T.pickerOpen and the core's quiet() read it).
"""

JS = r"""
(function(){
'use strict';
var T = window.Talk, W = T.W, $ = T.$, Q = T.Q;
var SPOTS = [['full', W.spot_full], ['pip', W.spot_pip], ['circle', W.spot_circle], ['center', W.spot_center], ['corner', W.spot_corner]];
var SPOT_SHORT = {full: W.spot_full, pip: W.spot_short_pip, circle: W.spot_short_circle, center: W.spot_center, corner: W.spot_short_corner};
var MOVES = [['', W.move_none], ['punch', W.punch], ['zoom', W.slow_zoom]];
var CLICK_PX = 5;              // hers: a press on a stretch that moves less than this is a click
var stale = false;             // a new state came while words were highlighted: the script is drawn when they let go
var gdrag = null;              // a stretch being dragged
var FIX = null;                // the fix box is open on words a..b (her v27): {a, b}
T.SELSHOT = null; T.PHOTOS = []; T.byN = {}; T.STILLS = {};

function el(tag, cls, text){ var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
function each(sel, fn){ Array.prototype.forEach.call(document.querySelectorAll(sel), fn); }
function findShot(a){ for (var k = 0; k < T.SH.length; k++) if (T.SH[k].a === a) return T.SH[k]; return null; }
// a stretch as a save takes it (hers: a, b, ns, v, from, spot, pos, me); a video goes back as the key it came with
function shotOut(x){
  return {a: x.a, b: x.b, ns: x.v ? [] : (x.ns || []).slice(), v: x.v ? {key: x.v.key, name: x.v.name} : null,
          from: x.v ? (x.from || 0) : 0, spot: x.spot, pos: x.pos || null, me: x.me || null};
}
function shotsOut(list){ return list.map(shotOut); }
function photoUrl(n, size){ var p = T.byN[n]; return '/kit-photo?' + Q + '&n=' + n + '&size=' + (size || 's') + '&v=' + encodeURIComponent((p && p.v) || ''); }
function stillUrl(key){ var n = T.STILLS[key]; return n == null ? null : '/reel-strip?' + Q + '&key=' + encodeURIComponent(key) + '&n=' + encodeURIComponent(n); }
function picture(src){
  var i = el('img'); i.alt = ''; i.draggable = false;
  i.addEventListener('error', function(){ if (i.parentNode) i.parentNode.removeChild(i); });      // not made yet: nothing, never a broken picture
  i.src = src;
  return i;
}
// what a stretch shows of itself: its photos (up to `max`) and the spot's short name; a video's first still and its name
function thumbs(x, box, max){
  if (x.v) {
    var s = stillUrl(x.v.key);
    if (s) box.appendChild(picture(s));
    box.appendChild(el('em', '', '▶ ' + String(x.v.name || '').replace(/\.[^.]+$/, '')));
    return;
  }
  (x.ns || []).slice(0, max || 8).forEach(function(n){ if (T.byN[n] && T.byN[n].have) box.appendChild(picture(photoUrl(n, 's'))); });   // not made yet: it comes by itself (lookForCopies)
  box.appendChild(el('em', '', SPOT_SHORT[x.spot] || ''));
}

// ---- the script ----
function segFor(x, i, a, b){
  var st = i === x.a || i === a, en = i === x.b || i === b;         // a stretch that runs into the next sentence starts again there
  var g = el('i', 'seg' + (st ? ' st' : '') + (en ? ' en' : '') + (x.v ? ' vid' : '') + (x.a === T.SELSHOT ? ' on' : ''));
  g.setAttribute('data-a', x.a);
  if (st) {
    var th = el('span', 'sthumbs'); thumbs(x, th, 8); g.appendChild(th);
    if (i === x.a) g.appendChild(el('b', 'sh l'));                   // handles only at its true ends
  }
  if (i === x.b) g.appendChild(el('b', 'sh r'));
  return g;
}
function renderScript(){
  stale = false;
  var words = T.REC.words || [], cs = T.cutSet(), shotAt = {}, frag = document.createDocumentFragment();
  T.SH.forEach(function(x){ for (var i = x.a; i <= x.b; i++) shotAt[i] = x; });
  (T.REC.sentences || []).forEach(function(se, k){
    var a = se[0], b = se[1], all = true, has = false, i;
    for (i = a; i <= b; i++) if (!cs.has(i)) { all = false; break; }
    var over = T.ZL.filter(function(r){ return r.a <= b && r.b >= a; });
    var whole = over.length === 1 && over[0].a <= a && over[0].b >= b;
    var mv = !over.length ? '' : whole ? over[0].kind : 'part';
    var ws = el('div', 'words');
    for (i = a; i <= b; i++) {
      if (!words[i]) continue;
      var z = T.zoomOf(i), x = shotAt[i], sp = el('span'), fixd = words[i].w0 != null;
      // hers: a fixed word is 'fixed', a word typed away 'gone' (and shows what was heard)
      sp.className = [cs.has(i) ? 'cut' : '', z === 'punch' || z === 'zoom' ? 'z-' + z : '', T.speedOf(i) !== 1 ? 'fast' : '',
                      fixd ? (words[i].w ? 'fixed' : 'gone') : ''].join(' ').trim();
      sp.setAttribute('data-i', i);
      if (fixd) sp.setAttribute('title', T.fill(W.fixed_title, {w0: words[i].w0}));     // her hover line, as text
      if (x) { has = true; sp.appendChild(segFor(x, i, a, b)); }
      sp.appendChild(document.createTextNode(words[i].w || words[i].w0 || ''));
      if (ws.firstChild) ws.appendChild(document.createTextNode(' '));
      ws.appendChild(sp);
    }
    var sent = el('div', 'sent' + (all ? ' allcut' : '') + (has ? ' hasph' : ''));
    sent.setAttribute('data-k', k);
    sent.appendChild(ws);
    if (!all) {                                                      // the only row under a sentence: Move
      var tools = el('div', 'tools');
      tools.appendChild(el('span', 'lbl', W.move));
      MOVES.forEach(function(m){
        var c = el('button', 'chip' + (mv === m[0] ? ' on' : ''), m[1]);
        c.type = 'button'; c.setAttribute('data-move', m[0]); c.setAttribute('data-k', k);
        c.setAttribute('aria-pressed', mv === m[0] ? 'true' : 'false');
        tools.appendChild(c);
      });
      if (mv === 'part') tools.appendChild(el('span', '', W.move_part));
      sent.appendChild(tools);
    }
    frag.appendChild(sent);
  });
  var box = $('script');
  box.textContent = '';
  box.appendChild(frag);
  rects = null;
  markPicked();
}
// the words of the clip picked on the timeline are outlined (the timeline's part says which: T.pickedWords)
function markPicked(){
  var on = T.pickedWords ? (T.pickedWords() || []) : [];
  each('#script .words span.picked', function(e){ e.classList.remove('picked'); });
  on.forEach(function(i){ var s = wordEl(i); if (s) s.classList.add('picked'); });
}
function markShot(){
  each('#script .seg', function(e){ e.classList.toggle('on', +e.getAttribute('data-a') === T.SELSHOT); });
  T.emit('shot', T.SELSHOT);
}
function wordEl(i){ return document.querySelector('#script .words span[data-i="' + (+i) + '"]'); }

// ---- playing from a word (the preview's part brings the real player; this is the plain press) ----
function jumpToWord(i){
  var w = (T.REC.words || [])[i], vid = $('vid');
  if (!w) return;
  try { vid.currentTime = Math.max(0, w.start - 0.05); } catch (e) {}
  if (vid.paused && T.frame) T.frame();
}
if (!T.togglePlay) T.togglePlay = function(){
  var vid = $('vid'), ps = T.P();
  if (!vid.getAttribute('src')) return;
  if (!vid.paused) { vid.pause(); return; }
  if ($('cutMode').checked && ps.length && T.pieceAt(vid.currentTime) < 0) {     // on a cut word: the next piece kept
    var nx = ps.filter(function(p){ return p.from > vid.currentTime; })[0] || ps[0];
    try { vid.currentTime = nx.from; } catch (e) {}
  }
  var p = vid.play();
  if (p && p.then) p.then(null, function(){});
};

// ---- highlighted words, and the bar that comes up above them ----
function selectedWords(){
  var sel = window.getSelection();
  if (!sel || !sel.rangeCount || sel.isCollapsed) return null;
  var box = $('script');
  if (!sel.containsNode(box, true)) return null;
  var spans = box.querySelectorAll('.words span[data-i]'), first = null, last = null;
  for (var k = 0; k < spans.length; k++) if (sel.containsNode(spans[k], true)) { if (first == null) first = +spans[k].getAttribute('data-i'); last = +spans[k].getAttribute('data-i'); }
  return first == null ? null : [first, last];
}
function placeBar(){
  var r = selectedWords(), bar = $('selBar');
  if (!r) {
    bar.style.display = 'none';
    if (stale && !FIX && T.ready()) renderScript();  // what arrived while they were highlighting (never under the open fix box)
    return;
  }
  var rect = window.getSelection().getRangeAt(0).getBoundingClientRect();
  bar.style.display = 'flex';
  var w = bar.offsetWidth, h = bar.offsetHeight, above = rect.top - 48;
  bar.style.left = Math.min(innerWidth - w - 8, Math.max(8, rect.left + rect.width / 2 - w / 2)) + 'px';
  // ours (v18 fix): 48 px above the highlight when there is room (hers); with no room above it (a word on the first
  // line of the script's own frame, near the window's top) under it, never over the highlighted words. Over them, a
  // double-click on such a word let go on the bar: no fix box, only the bar (GitHub's slow Mac, and a real hand)
  bar.style.top = (above >= 8 ? above : Math.max(8, Math.min(innerHeight - h - 8, rect.bottom + 8))) + 'px';
}
document.addEventListener('selectionchange', placeBar);
addEventListener('scroll', function(){ if ($('selBar').style.display === 'flex') placeBar(); if (FIX) placeFix(null); }, true);
function doneSel(){ window.getSelection().removeAllRanges(); $('selBar').style.display = 'none'; }
function changeCut(add){
  var r = selectedWords(); if (!r) return;
  doneSel();
  T.save(function(){
    var s = T.cutSet();
    for (var i = r[0]; i <= r[1]; i++) { if (add) s.add(i); else s['delete'](i); }
    return {cut: T.toRanges(s)};
  });
}
function zoomsOut(list){ return list.map(T.zoomOut); }      // every other zoom keeps how much and how fast it has
function zoomWords(kind){
  var r = selectedWords(); if (!r) return;
  doneSel();
  T.save(function(){ return {zooms: zoomsOut(T.setRange(T.ZL, r[0], r[1], kind ? {kind: kind} : null))}; });
  T.toast(kind === 'punch' ? W.zoom_punch_toast : kind === 'zoom' ? W.zoom_slow_toast : W.zoom_none_toast);
}
// a press, not a click: the press must not take the highlight away before it is read
function onBar(id, fn){ $(id).addEventListener('mousedown', function(e){ e.preventDefault(); fn(); }); }
onBar('selPhoto', function(){ var r = selectedWords(); if (!r) return; doneSel(); if (T.openPick) T.openPick(r[0], r[1]); });
onBar('selVideo', function(){ var r = selectedWords(); if (!r) return; doneSel(); if (T.openVPick) T.openVPick(r[0], r[1]); });
onBar('selCut', function(){ changeCut(true); });
onBar('selBack', function(){ changeCut(false); });
onBar('selPunch', function(){ zoomWords('punch'); });
onBar('selZoom', function(){ zoomWords('zoom'); });
onBar('selNoZoom', function(){ zoomWords(''); });
onBar('selFix', function(){ var r = selectedWords(); if (r) openFix(r[0], r[1], null); });

// ---- a click in the script: a Move chip, or a word ----
$('script').addEventListener('click', function(e){
  var t = e.target;
  if (!t || !t.closest) return;
  var c = t.closest('[data-move]');
  if (c) {
    var k = +c.getAttribute('data-k'), kind = c.getAttribute('data-move');
    T.save(function(){
      var se = (T.REC.sentences || [])[k];           // the sentence as it is now
      return se ? {zooms: zoomsOut(T.setRange(T.ZL, se[0], se[1], kind ? {kind: kind} : null))} : null;
    });
    return;
  }
  var s = t.closest('span[data-i]');
  if (!s || t.closest('.seg') || String(window.getSelection()).trim()) return;
  // ours (v41 fix, Dec 13, Nicole): a click on a word stops the video there and stays stopped, so they can highlight
  // and work from that spot; only the spacebar or the play button plays (before, a click started it playing)
  var v = $('vid');
  if (!v.paused) { try { v.pause(); } catch (err) {} }
  jumpToWord(+s.getAttribute('data-i'));
});
// double-click a word: type the right one (her v27). The first click of the two stops on it; the box stays paused.
$('script').addEventListener('dblclick', function(e){
  var t = e.target, s = t && t.closest && t.closest('span[data-i]');
  if (!s || t.closest('.seg')) return;
  e.preventDefault();
  openFix(+s.getAttribute('data-i'), +s.getAttribute('data-i'), s);
});

// ---- fix a word the transcriber got wrong (her v27, Nov 17: "if the word is wrong, I should be able to click it
// and type the correct word"). Only the words change: the cut, the timing and the layout stay as they are ----
function heardOf(w){ return w.w0 != null ? w.w0 : w.w; }
function openFix(a, b, anchor){
  var words = T.REC.words || [], i;
  if (!words[a] || !words[b]) return;
  try { if (!$('vid').paused) T.togglePlay(); } catch (e) {}
  FIX = {a: a, b: b};
  var typed = [], any = false;
  for (i = a; i <= b; i++) { typed.push(words[i].w || ''); if (words[i].w0 != null) any = true; }
  $('fixIn').value = typed.filter(Boolean).join(' ').replace(/ '/g, "'");
  $('fixBack').hidden = !any;
  $('fixBox').hidden = false;
  placeFix(anchor);
  if (!FIX) return;                                   // its word is not on the screen: never opened
  doneSel();                                          // the fix box takes the highlight bar's place
  $('fixIn').focus(); $('fixIn').select();
}
// above the word, centered on it, kept on the screen (her arithmetic); again on every scroll (ours), and closed
// once its word has scrolled out of the window
function placeFix(anchor){
  if (!FIX) return;
  var s = anchor || wordEl(FIX.a), box = $('fixBox');
  if (!s) { closeFix(); return; }
  var r = s.getBoundingClientRect();
  // ours (v16 fix): since v37 the script scrolls in a frame of its own, so a word scrolled out of that frame is out
  // of sight as surely as one scrolled out of the window: the box closes then too, never left over other words
  var f = $('script').getBoundingClientRect(), seeTop = Math.max(0, f.top), seeBottom = Math.min(innerHeight, f.bottom);
  if (!anchor && (r.bottom < seeTop || r.top > seeBottom)) { closeFix(); return; }
  var w = box.offsetWidth, h = box.offsetHeight, above = r.top - h - 8;
  box.style.left = Math.min(innerWidth - w - 8, Math.max(8, r.left + r.width / 2 - w / 2)) + 'px';
  // ours (v16 fix): above the word when there is room (hers); with no room above it (v37's frame keeps the script's
  // first line near the window's top) under it, never over the word being fixed and the words beside it
  box.style.top = (above >= 8 ? above : Math.max(8, Math.min(innerHeight - h - 8, r.bottom + 8))) + 'px';
}
function closeFix(){
  if (!FIX) return;
  FIX = null; $('fixBox').hidden = true;
  // the keyboard leaves the box now, not at the browser's next drawn frame: until then a hidden box still had it,
  // and a second Escape pressed before that frame went to the box and let go of nothing on the timeline
  if (document.activeElement === $('fixIn')) $('fixIn').blur();
  if (stale && !selectedWords() && T.ready()) renderScript();      // what arrived while the box was open
}
function doFix(back){
  if (!FIX) return;
  var a = FIX.a, b = FIX.b, n = b - a + 1, typed = null;
  if (!back) {
    typed = $('fixIn').value.trim().split(/\s+/).filter(Boolean);
    if (!typed.length) { T.toast(W.fix_empty); return; }
  }
  closeFix(); doneSel();
  // the whole map, built when this save's turn comes (on the state the save before it left): hers, word for word
  T.save(function(){
    var words = T.REC.words || [], fx = T.fixesNow(), i;
    if (!words[a] || !words[b]) return null;
    for (i = a; i <= b; i++) {
      if (back) { delete fx[i]; continue; }
      // the same number of words: one each; otherwise all of it on the first word, and the rest show nothing
      var t = typed.length === n ? typed[i - a] : (i === a ? typed.join(' ') : '');
      if (t === heardOf(words[i])) delete fx[i]; else fx[i] = t;
    }
    return {fixes: fx};
  }).then(function(ok){ if (ok === true) T.toast(back ? W.fix_back_toast : W.fixed_toast); });
}
$('fixOk').addEventListener('click', function(){ doFix(false); });
$('fixBack').addEventListener('click', function(){ doFix(true); });
$('fixNo').addEventListener('click', function(){ closeFix(); });
$('fixIn').addEventListener('keydown', function(e){
  if (e.key === 'Enter') { e.preventDefault(); doFix(false); }
  else if (e.key === 'Escape') { e.stopPropagation(); closeFix(); }      // the box only: never the clips picked on the timeline
});
// a press anywhere outside the box closes it (a press on the highlight bar's button is what opened it)
document.addEventListener('mousedown', function(e){
  if (!FIX || !e.target.closest) return;
  if (!e.target.closest('#fixBox') && !e.target.closest('#selBar')) closeFix();
});
// hover: the whole stretch lights up, in every sentence it runs through
$('script').addEventListener('mouseover', function(e){
  var g = e.target.closest && e.target.closest('.seg'); if (!g) return;
  var a = g.getAttribute('data-a');
  each('#script .seg', function(x){ x.classList.toggle('hov', x.getAttribute('data-a') === a); });
});
$('script').addEventListener('mouseout', function(e){
  var g = e.target.closest && e.target.closest('.seg'); if (!g) return;
  var to = e.relatedTarget && e.relatedTarget.closest && e.relatedTarget.closest('.seg');
  if (to && to.getAttribute('data-a') === g.getAttribute('data-a')) return;
  each('#script .seg.hov', function(x){ x.classList.remove('hov'); });
});

// ---- drag a stretch: its ends stretch or shrink it, its middle moves it; a click opens its menu ----
var rects = null;              // where every word is, read once per drag (a long script has thousands)
function readRects(){
  rects = {sx: window.scrollX, sy: window.scrollY, list: []};
  each('#script .words span[data-i]', function(e){ var r = e.getBoundingClientRect(); rects.list.push([+e.getAttribute('data-i'), r.left, r.right, r.top, r.bottom]); });
}
function nearestWord(cx, cy, side){
  if (!rects) readRects();
  var dx = window.scrollX - rects.sx, dy = window.scrollY - rects.sy, best = null, bd = Infinity;
  cx += dx; cy += dy;
  rects.list.forEach(function(r){
    var x = side === 'a' ? r[1] : side === 'b' ? r[2] : (r[1] + r[2]) / 2;
    var d = Math.abs(cx - x) + Math.max(0, r[3] - cy, cy - r[4]) * 3;
    if (d < bd) { bd = d; best = r[0]; }
  });
  return best;
}
function ghost(cur){
  each('#script .words span.ghost', function(s){ s.classList.remove('ghost'); });
  if (cur) for (var i = cur.a; i <= cur.b; i++) { var s = wordEl(i); if (s) s.classList.add('ghost'); }
}
$('script').addEventListener('pointerdown', function(e){
  var g = e.target.closest && e.target.closest('.seg');
  if (!g || e.button !== 0 || e.ctrlKey) return;      // a Control-click is the Mac's right click: its release may never come
  e.preventDefault();
  var x = findShot(+g.getAttribute('data-a')); if (!x) return;
  // ours (v41 fix, Dec 13): words still highlighted from before kept the script from being drawn again (never under
  // their cursor), so a bar dragged to its new place was saved but drawn back where it was until the highlight went:
  // it looked like it bounced back (Nicole). Pressing a bar means they're done with the highlight.
  if (selectedWords()) doneSel();
  var h = e.target.closest('.sh');
  rects = null;
  gdrag = {a: x.a, b: x.b, el: g, mode: h ? (h.classList.contains('l') ? 'a' : 'b') : 'move', anchor: nearestWord(e.clientX, e.clientY, 'mid'),
           sx: e.clientX, sy: e.clientY, moved: false, cur: {a: x.a, b: x.b}};
});
document.addEventListener('pointermove', function(e){
  var d = gdrag; if (!d) return;
  // the button was let go where the page never heard of it (over a menu of the Mac's, another window): the drag
  // is over and nothing is saved; never a stretch that follows a hand holding nothing
  if (e.pointerType === 'mouse' && !(e.buttons & 1)) { dropDrag(null, true); return; }
  if (!d.moved && Math.abs(e.clientX - d.sx) + Math.abs(e.clientY - d.sy) > CLICK_PX) { d.moved = true; closeMenu(); }
  if (!d.moved) return;
  var n = (T.REC.words || []).length, w = nearestWord(e.clientX, e.clientY, d.mode);
  if (w == null) return;
  if (d.mode === 'a') d.cur = {a: Math.min(w, d.b), b: d.b};                  // the start can't pass the end
  else if (d.mode === 'b') d.cur = {a: d.a, b: Math.max(w, d.a)};             // nor the end the start
  else { var len = d.b - d.a, a = Math.max(0, Math.min(n - 1 - len, d.a + w - d.anchor)); d.cur = {a: a, b: a + len}; }
  ghost(d.cur);
});
function dropDrag(e, cancel){
  var d = gdrag; gdrag = null; if (!d) return;
  ghost(null); rects = null;
  if (cancel === true || (e && e.type === 'pointercancel')) return;
  if (!d.moved) {
    // the script may have been drawn again since the press (a save's answer, a look): the bar as it is NOW
    var g = d.el.isConnected ? d.el : document.querySelector('#script .seg[data-a="' + d.a + '"]');
    if (g) openMenu(d.a, 0, g);
    return;
  }
  var a = d.cur.a, b = d.cur.b;
  if (a === d.a && b === d.b) return;
  T.SELSHOT = a;
  T.save(function(){
    var x = findShot(d.a); if (!x) return null;         // as it is now, by its start word
    var keep = {ns: x.ns, v: x.v, from: x.from, spot: x.spot, pos: x.pos, me: x.me};
    return {shots: shotsOut(T.setRange(T.SH.filter(function(y){ return y.a !== d.a; }), a, b, keep))};
  });
  T.toast(T.fill(W.now_on, {words: T.wordsOf(a, b, 40)}));
}
document.addEventListener('pointerup', dropDrag);
document.addEventListener('pointercancel', dropDrag);
document.addEventListener('contextmenu', function(){ dropDrag(null, true); });
addEventListener('blur', function(){ dropDrag(null, true); });
T.busy(function(){ return !!gdrag; });

// ---- a stretch's menu ----
function button(cls, text, fn){ var b = el('button', cls, text); b.type = 'button'; b.addEventListener('click', fn); return b; }
function openMenu(a, j, anchor){
  var x = findShot(a); if (!x) return;
  T.SELSHOT = a; markShot();
  var m = $('pmenu'), r = anchor.getBoundingClientRect(), many = !x.v && (x.ns || []).length > 1;
  // every press looks the stretch up again by its start word: the page reads the record afresh every few seconds
  var swap = function(change){
    return function(){
      var c = findShot(a); if (!c) return null;
      return {shots: shotsOut(T.SH.map(function(y){ if (y !== c) return y; var n = change(y); n.a = y.a; n.b = y.b; return n; }))};
    };
  };
  var without = function(){ return {shots: shotsOut(T.SH.filter(function(y){ return y.a !== a; }))}; };
  m.textContent = '';
  m.appendChild(el('p', 'pm-w', T.fill(W.pm_words, {words: T.wordsOf(x.a, x.b, 70)})));
  var spots = el('div', 'pm-s');
  SPOTS.forEach(function(s){
    if (s[0] === 'circle') return;                  // v41: the circle is one of the corner box's shapes now
    var on = x.spot === s[0] || (s[0] === 'pip' && x.spot === 'circle');
    var b = button('chip' + (on ? ' on' : ''), s[1], function(){
      closeMenu();
      // a new spot: where it sits starts afresh, they stay where they put themselves; but between the corner's
      // tall box and the circle (ours, v34) their own box starts afresh too: the two are sized differently
      T.save(swap(function(y){ return {ns: y.ns, v: y.v, from: y.from, spot: s[0], pos: null, me: (s[0] === 'circle') !== (y.spot === 'circle') ? null : y.me}; }));
    });
    b.setAttribute('data-mspot', s[0]);
    spots.appendChild(b);
  });
  m.appendChild(spots);
  if (x.spot === 'pip' || x.spot === 'circle') m.appendChild(boxSettings(a));
  var acts = el('div', 'pm-a');
  var ch = button('btn small', x.v ? W.change_video : many ? W.change_photos : W.change_photo, function(){
    closeMenu();
    var c = findShot(a); if (!c) return;
    if (c.v) { if (T.openVPick) T.openVPick(c.a, c.b, c); } else if (T.openPick) T.openPick(c.a, c.b, c);
  });
  ch.setAttribute('data-m', 'change'); acts.appendChild(ch);
  var rm = button('btn small', many ? W.remove_one : W.remove, function(){
    closeMenu();
    var c = findShot(a); if (!c) return;
    if (!c.v && (c.ns || []).length > 1)
      T.save(swap(function(y){ return {ns: y.ns.filter(function(_, k){ return k !== j; }), v: y.v, from: y.from, spot: y.spot, pos: y.pos, me: y.me}; }));
    else { T.SELSHOT = null; T.save(without); }
    T.toast(W.removed);
  });
  rm.setAttribute('data-m', 'remove'); acts.appendChild(rm);
  if (many) {
    var ra = button('btn small', T.fill(W.remove_all, {n: x.ns.length}), function(){
      closeMenu();
      if (!findShot(a)) return;
      T.SELSHOT = null; T.save(without); T.toast(W.removed_many);
    });
    ra.setAttribute('data-m', 'removeall'); acts.appendChild(ra);
  }
  if (x.pos || x.me) {
    var rs = button('btn small', W.put_back, function(){
      closeMenu();
      T.save(swap(function(y){ return {ns: y.ns, v: y.v, from: y.from, spot: y.spot, pos: null, me: null}; }));
    });
    rs.setAttribute('data-m', 'reset'); acts.appendChild(rs);
  }
  m.appendChild(acts);
  m.classList.add('open');
  // below the stretch, or above it when it would go under the dock; always on the screen
  var top = r.bottom + 8 + m.offsetHeight > innerHeight - $('dock').offsetHeight ? r.top - m.offsetHeight - 8 : r.bottom + 8;
  m.style.left = Math.max(8, Math.min(innerWidth - m.offsetWidth - 8, r.left)) + 'px';
  m.style.top = Math.max(8, top) + 'px';
}
// v41 (Nicole, Dec 13): the corner box's own settings, for the whole reel: its shape, them bigger or smaller inside
// it, and "Move yourself inside the box" (then a drag on the phone moves them in it, not the box)
function boxSettings(a){
  var box = el('div', 'pm-box'), lk = T.lookNow();
  box.appendChild(el('div', 'pm-bh', W.box_head));
  var shapes = el('div', 'pm-s');
  var saveLook = function(change){ return T.save(function(){ var l = T.REC.me_look || T.DATA.box.look; var n = {shape: l.shape, zoom: l.zoom, dx: l.dx, dy: l.dy}; if (l.me) n.me = l.me; change(n); return {me_look: n}; }); };
  [['sq', W.box_sq], ['tall', W.box_tall], ['circ', W.box_circ]].forEach(function(o){
    var b = button('chip' + (lk.shape === o[0] ? ' on' : ''), o[1], function(){
      [].forEach.call(shapes.children, function(c){ c.classList.toggle('on', c === b); });
      saveLook(function(n){                        // a new shape keeps the box's bottom where it was (taller goes up)
        if (n.me) { var sw = $('screen').clientWidth || 1, sh = $('screen').clientHeight || 1, A = T.DATA.box.aspect;
          var bot = n.me.y + n.me.w * (A[n.shape] || 1) * sw / sh / 2; n.me = {x: n.me.x, y: bot - n.me.w * (A[o[0]] || 1) * sw / sh / 2, w: n.me.w}; }
        n.shape = o[0];
      });
    });
    b.setAttribute('data-box', o[0]); shapes.appendChild(b);
  });
  box.appendChild(shapes);
  var row = el('label', 'pm-zoom'); row.appendChild(el('span', '', W.box_zoom));
  var z = el('input'); z.type = 'range'; z.min = Math.round(T.DATA.box.zoom[0] * 100); z.max = Math.round(T.DATA.box.zoom[1] * 100); z.value = Math.round((+lk.zoom || 1) * 100);
  z.addEventListener('input', function(){ var l = T.lookNow(); T.holdLook({shape: l.shape, zoom: z.value / 100, dx: l.dx, dy: l.dy, me: l.me}); });
  z.addEventListener('change', function(){ var v = z.value / 100; saveLook(function(n){ n.zoom = v; }).then(function(){ T.holdLook(null); }); });
  row.appendChild(z); box.appendChild(row);
  var pan = el('label', 'pm-ck'), ck = el('input'); ck.type = 'checkbox'; ck.checked = !!T.mePan;
  ck.addEventListener('change', function(){ T.mePan = ck.checked; $('screen').classList.toggle('mepan', ck.checked); });
  pan.appendChild(ck); pan.appendChild(document.createTextNode(' ' + W.box_pan)); box.appendChild(pan);
  box.appendChild(el('p', 'pm-tip', W.box_tip));
  var back = button('pm-link', W.box_reset, function(){
    T.save(function(){ return {me_look: null}; });
    closeMenu();
  });
  box.appendChild(back);
  return box;
}
function closeMenu(){ $('pmenu').classList.remove('open'); T.mePan = false; $('screen').classList.remove('mepan'); }
document.addEventListener('pointerdown', function(e){
  if (!$('pmenu').classList.contains('open') || !e.target.closest) return;
  // v41: a press on the phone keeps the menu open (they size or move the corner box, or themselves in it, there)
  if (!e.target.closest('#pmenu') && !e.target.closest('.seg') && !e.target.closest('#screen')) closeMenu();
});
document.addEventListener('keydown', function(e){ if (e.key === 'Escape') closeMenu(); });

// ---- a photo's small copy that is not made yet (a page opened seconds after the shoot was made) ----
// The 3-second look gets the short answer while nothing in the record moves, so it never hears that a copy got
// made. While a photo on a stretch (or any photo, with the photo picker open) is still without its copy, the
// whole state is asked for every few seconds and ONLY its photos are taken: the bars and the picker then show
// them by themselves. It gives up after a while with nothing new (a copy that never comes).
function takePhotos(list){ T.PHOTOS = list; T.byN = {}; list.forEach(function(p){ T.byN[p.n] = p; }); }
function haveMark(){ return T.PHOTOS.map(function(p){ return p.n + ':' + p.v + ':' + (p.have ? 1 : 0); }).join(','); }
function wanting(){
  var open = $('pick').classList.contains('open');
  return T.PHOTOS.some(function(p){
    if (p.have || p.missing) return false;
    return open || T.SH.some(function(x){ return !x.v && (x.ns || []).indexOf(p.n) >= 0; });
  });
}
var copyLooks = 0, copyAsking = false;
function lookForCopies(){
  var held = !!selectedWords() || !!gdrag || !!FIX || $('pmenu').classList.contains('open');
  if (stale && !held && T.loaded && T.ready()) renderScript();          // what a look brought while their hand was on the script
  if (held) return;
  if (copyAsking || !T.loaded || !T.ready() || document.hidden || !wanting() || copyLooks >= (T.DATA.copiesTries || 90)) return;
  copyAsking = true; copyLooks++;
  T.ask('/talking-state?' + Q).then(function(res){
    copyAsking = false;
    var st = res.j, was = haveMark();
    if (!st || !Array.isArray(st.photos)) return;
    takePhotos(st.photos);
    if (was === haveMark()) return;
    copyLooks = 0;
    if (selectedWords() || gdrag || FIX || $('pmenu').classList.contains('open')) stale = true;      // never under their hand: drawn at the next tick
    else if (T.ready()) renderScript();
    T.emit('photos');
  }, function(){ copyAsking = false; });
}
T.copiesTimer = setInterval(lookForCopies, T.DATA.copiesEvery || 4000);

// ---- a new state ----
T.on('apply', function(a){
  var st = T.ST, had = haveMark();
  if (Array.isArray(st.photos)) takePhotos(st.photos);
  // the list itself changed (a photo dropped in while the photo pop-up was open, her v27; or one gone): the
  // pop-up's grid, the bars and the timeline hear of it as they do of a small copy made
  if (had !== haveMark() && T.loaded) T.emit('photos');
  if (st.stills && typeof st.stills === 'object') { for (var k in st.stills) T.STILLS[k] = st.stills[k]; }
  if (!a.ready) { closeMenu(); closeFix(); $('selBar').style.display = 'none'; return; }
  if (T.SELSHOT != null && !findShot(T.SELSHOT)) T.SELSHOT = null;
  if (!a.changed && !stale) return;
  if (selectedWords() || FIX) { stale = true; return; }      // never under their cursor or the open fix box: drawn when it is let go
  renderScript();
});

T.findShot = findShot; T.shotsOut = shotsOut; T.photoUrl = photoUrl; T.stillUrl = stillUrl; T.thumbs = thumbs; T.picture = picture;
T.renderScript = renderScript; T.markPicked = markPicked; T.markShot = markShot; T.jumpToWord = jumpToWord;
T.selectedWords = selectedWords; T.doneSel = doneSel; T.openMenu = openMenu; T.closeMenu = closeMenu;
T.spotShort = SPOT_SHORT; T.wordEl = wordEl; T.scriptStale = function(){ return stale; };
T.openFix = openFix; T.closeFix = closeFix; T.fixOpen = function(){ return !!FIX; };
})();
"""
