#!/usr/bin/env python3
"""The carousel designer's page: the strip of slides, the frames on it, and the photos below.

DESIGN_EDIT_JS (put on the page by design_page.py, after the model and the core) draws the strip and handles
everything a hand does on it:

    photos as frames (the picture always covers its frame, laid out from the picture's own size); empty frames
    press to select; drag to move (after 3 px); pull a corner to resize (Shift keeps the shape); both snap to
    sixths of a slide and to other things' edges with pink guide lines (Alt, or the Snap tick, turns it off);
    its middle snaps first to the middle of a slide, to a seam it sits across and to half way up, shown with blue
    lines and a blue label ("Centered", ...; hers, v22), which also show for a moment after an arrow key lands it there
    double-click, or "Move photo inside": drag the picture inside its frame, wheel or slider to zoom
    the one-click buttons (Show the whole photo among them, hers, v27), arrow keys, Delete, Cmd/Ctrl+Z, Escape
    the tray: every photo numbered as in the pickers; drag one onto a frame or a slide, or click it
    Slides - / +, the background, the Size slider (how large the slides are drawn), Undo

Dragging is drawn by the page itself with pointer events (the browser's own drag-and-drop does not work in
the Claude app's pane), modelled on arrange_page.DRAG_JS. WHILE A DRAG IS GOING ON ONLY THE DRAGGED THING'S OWN
STYLE CHANGES (and the selection box and guide lines that follow it): the layout, one Undo step and one save
happen when the button is let go. Escape, a cancelled pointer, the window losing focus or a mouse move with no
button held put everything back. Nothing waits on a timer: every change is made in the event's own handler.

Where later parts attach:
    Designer.blockTypes.text = {make, draw, widthOnly: true, minW: 80, ...}       (stage C; until then a text
                               box is drawn by the plain stand-in 'other' below, and kept exactly as it is)
    Designer.selbar.group(...) for the text controls; Designer.tools.group(...) for + Add text, brand colors,
                               + New design, Save as template, Fill empty frames, Preview swipe, Save slides
    Designer.viewSlide()       the slide in the middle of what is showing (where + Add text puts a text box)
    Designer.reveal(id)        scroll the strip so a block shows

Several photos at once (hers, v27): Shift-, Cmd- or Ctrl-click photos on the strip to select several (Designer.multi);
a bar inside the stage above the labels says "3 selected" and offers Even them out, Same size, Line up tops, Remove them
and Done, each one Undo step and one save through DesignModel's evenOut, sameSize, lineTops and removeMany; a press on
any of them drags them all (moveMany, every one kept on the strip, no snapping); Backspace removes them all, Escape lets
them go. The last clicked keeps the handles and the selected-thing bar's buttons, which act on it alone (hers).

See a photo big (hers, v27): every tray tile has a small button (⤢) that opens the photo in the view part's window
(design_js_view.py, Designer.big.open); a double-click on the tile does the same, and a single click puts the photo in
only after 230 ms, so a double-click does not also put it in. Designer.tile(p) builds one tile; Designer.clickPhoto(n)
is what a click does. Tap again to take it out (hers, v39): a tap (or Return) on a tray photo already in the design
empties the frame it was put in last, as Take the photo out does, one Undo step; a drag never counts as a tap.

Slides as things (hers, v27; stories since v26): every slide's label has + (a blank slide after it) and x (remove
it); "Add a slide before", "Add a slide after" and "Remove this slide" work on the slide the selected thing is on
(off at one slide, with a line saying why); the label is a grip that drags the slide along the strip, slides that
share a stretched photo moving as one piece, with a coral line where it lands. Designer.oneSlideAt() is the slide the
selected thing is on, else the one clicked last in this design.

In the stories designer (Designer.STORY) the same strip is a row of 9:16 stories: a solid line between two stories,
no "Across 2 slides", the slide buttons say story, and
the bands where Instagram's own buttons sit, drawn over every story while "Show Instagram's buttons" is ticked.
Those bands are part of the page only: a saved story is drawn by Designer.paint, which never draws them.
"""

DESIGN_EDIT_JS = r"""
(function(){
  'use strict';
  var D = window.Designer, M = D.M, W = M.W, H = M.H, $ = D.$, el = D.el, WORDS = D.WORDS, STORY = D.STORY;
  // where Instagram's own buttons cover a story: its name and buttons at the top, the reply bar at the bottom (hers)
  var SAFE = STORY && window.DESIGN_LIMITS && window.DESIGN_LIMITS.safe ? window.DESIGN_LIMITS.safe : [250, 340];
  var BANDS = {top: 'Instagram\'s name and buttons', bottom: 'Instagram\'s reply bar'};
  var stage = $('stage'), wrap = $('stripwrap'), strip = $('strip'), over = $('over'), labels = $('labels'), thumbs = $('thumbs');
  // A photo added by a CLICK in the tray becomes the selected one (as in Nicole's page), so the next click
  // swaps it rather than filling the next empty spot. One place to change that.
  var CLICK_ADD_SELECTS = true;
  var MOVE_START = 3, TRAY_START = 7;       // pixels of travel before a press becomes a drag
  var EDGE = 40, STEP = 14, DWELL = 250;    // the strip scrolls sideways while a drag rests this near its ends

  var nodes = {};       // block id -> its element on the strip (kept between draws, so no picture is fetched twice)
  var seams = [], guides = [], tiles = {}, bands = [];
  // The selection box: a ring (the outline) and four handles. The ring is cut off at the strip's edges, so a
  // frame pulled past the top or bottom is not drawn over the slide labels or the page; a handle whose corner
  // is off the strip is not drawn either, while one on the strip's very edge shows whole.
  var selbox = el('div', 'selbox'), ring = el('i', 'ring'), handles = [];
  selbox.appendChild(ring);
  // ml, mr (v42): a text box's two sides, which change its width; its corners size its words (the CSS shows them)
  ['tl', 'tr', 'bl', 'br', 'ml', 'mr'].forEach(function(c){ var h = el('div', 'h ' + c); h.dataset.h = c; selbox.appendChild(h); handles.push(h); });
  var slidemark = el('div', 'slidemark');
  over.appendChild(slidemark); over.appendChild(selbox);
  // v42 (Nicole, Dec 16): while a photo is dragged, an orange line with a + between two slides ("New slide here"), and
  // after the last slide a slide-sized spot that takes a dropped photo as a new slide, or adds a blank slide when clicked
  var newline = el('div', 'newline');
  over.appendChild(newline);
  var SPOT_GAP = 22;      // ours (v42): the gap the spot leaves after the last slide, counted at the Size slider's small end
  var endspot = el('button', 'endspot');
  endspot.type = 'button'; endspot.title = WORDS.blankTitle;
  endspot.appendChild(el('i', '', '+')); endspot.appendChild(el('span', '', WORDS.blankSpot));
  wrap.appendChild(endspot);
  function addBlankAtEnd(){ if (!D.st || D.blocked) return false; return insertSlide(D.st.slides, 'slides'); }
  D.addBlankAtEnd = addBlankAtEnd;
  endspot.addEventListener('click', addBlankAtEnd);
  D.on('render', function(){
    if (!D.st || !D.scale) return;
    var w = W * D.scale;
    endspot.style.left = (D.st.slides * w + 14) + 'px'; endspot.style.width = w + 'px'; endspot.style.height = H * D.scale + 'px';
    endspot.disabled = !!D.blocked;
    wrap.style.marginRight = (w + SPOT_GAP) + 'px';
  });
  var G = null;         // the press or drag in hand
  var view = 0;         // how wide one slide is drawn, in screen pixels (0 until the first state arrives)

  // ---------- the photo kind of block ----------
  var ready = {}, asked = {};       // 'n:l' -> the sharper copy has loaded in this page / has been asked for
  function dpr(){ return Math.min(2, window.devicePixelRatio || 1); }
  // The picture's OWN size once it has loaded (whichever copy is showing); the list's numbers until then.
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
    if (G && G.on && G.node === node) return;           // it is being dragged: the drag draws it
    var b = D.st ? M.find(D.st, Number(node.dataset.id)) : null;
    if (b && D.typeOf(b) === 'photo') D.blockTypes.photo.draw(node, b, D.scale, false);
  }
  D.blockTypes.photo = {
    pan: true,
    natural: natural,
    make: function(){ return el('div', 'blk'); },
    // live = true while this block is being dragged (nothing is fetched then)
    draw: function(node, b, s, live){
      var p = b.n == null ? null : D.by[b.n];
      var img = node.querySelector('img'), drop = node.querySelector('.drop'), cant = node.querySelector('.cant'), bd = node.querySelector('.bd');
      node.classList.toggle('hole', !p);
      if (!p) {
        // an empty frame
        if (img) img.remove();
        if (cant) cant.remove();
        if (!drop) { drop = el('span', 'drop', WORDS.dropHere); node.appendChild(drop); }
        drop.style.fontSize = Math.max(10, 34 * s) + 'px';
        drop.hidden = !(s > 0.1) || b.w * s < 70;
      } else {
        if (drop) drop.remove();
        if (img && Number(img.dataset.n) !== b.n) { img.remove(); img = null; }      // another photo now: never show the old one stretched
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
          // the small copy until the photo is drawn larger than it; then the sharper one, once it has arrived
          if (!live && img.dataset.size !== 'l' && M.screenCopy(Math.max(L.iw, L.ih) * s * dpr(), Math.max(p.w, p.h), D.S.sizes) === 'l') {
            if (ready[b.n + ':l']) setSrc(img, b.n, 'l'); else sharper(b.n);
          }
        }
        var bad = !p.have && !!p.missing;
        if (bad && !cant) node.appendChild(el('span', 'cant', WORDS.cantRead));
        if (!bad && cant) cant.remove();
      }
      // a line drawn inside the frame's edge, over the photo (kept by the Assistant; no button sets one yet)
      if (b.border && b.border.w > 0 && /^#[0-9a-fA-F]{6}$/.test(b.border.color || '')) {
        if (!bd) { bd = el('i', 'bd'); node.appendChild(bd); }
        bd.style.boxShadow = 'inset 0 0 0 ' + Math.max(1, b.border.w * s) + 'px ' + b.border.color;
      } else if (bd) bd.remove();
    }
  };
  // A stand-in for any kind of block this page has no drawing for yet (a text box, until the text part is
  // on the page): its words in a dashed box. It can be selected, moved, stacked, duplicated and removed, and
  // is saved back exactly as it came.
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

  // ---------- drawing the strip ----------
  function place(node, b, s){
    node.style.left = b.x * s + 'px'; node.style.top = b.y * s + 'px';
    node.style.width = b.w * s + 'px'; node.style.height = b.h * s + 'px';
  }
  // The selection box around b: its ring stops at the strip's edges (3 px outside the box where the box's own
  // edge is on the strip, so the 2 px outline shows), and a handle is drawn only where its corner is on the strip.
  // A text box's two handles sit at mid-height on its sides.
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
  // mid (hers, v22): the blue lines and the label when the thing sits centered on a slide, on a seam, or half way up.
  // The level line runs over only the slides the thing is on.
  function showGuides(gx, gy, mid){
    clearGuides();
    var s = D.scale, e;
    (gx || []).forEach(function(x){ var e = el('div', 'guide'); e.style.left = x * s + 'px'; e.style.top = '0'; e.style.width = '1px'; e.style.height = '100%'; over.appendChild(e); guides.push(e); });
    (gy || []).forEach(function(y){ var e = el('div', 'guide'); e.style.top = y * s + 'px'; e.style.left = '0'; e.style.height = '1px'; e.style.width = '100%'; over.appendChild(e); guides.push(e); });
    if (!mid || (mid.x == null && mid.y == null)) return;
    // on a layer of their own above every photo, so the lines and the label show over the photo being moved (hers)
    if (!midover) { midover = el('div', 'over midover'); over.parentNode.appendChild(midover); }
    if (mid.x != null) { e = el('div', 'guide mid mid-v'); e.style.left = mid.x * s + 'px'; e.style.top = '0'; e.style.height = '100%'; midover.appendChild(e); guides.push(e); }
    if (mid.y != null) { e = el('div', 'guide mid mid-h'); e.style.top = mid.y * s + 'px'; e.style.left = mid.slide * W * s + 'px'; e.style.width = mid.span * W * s + 'px'; midover.appendChild(e); guides.push(e); }
    e = el('div', 'midtag', M.midWords(mid)); e.style.left = mid.cx * s + 'px'; e.style.top = mid.cy * s + 'px';
    midover.appendChild(e); guides.push(e);
  }
  // After an arrow key: the same lines and label for a moment when the thing now sits centered (within a pixel).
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
  // What a thing on the strip is called for someone who cannot see it: "Photo 5 on slide 2".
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
    var seen = {};
    st.blocks.forEach(function(b, i){
      var kind = D.typeOf(b), T = D.blockTypes[kind], node = nodes[b.id];
      if (node && node.dataset.kind !== kind) { node.remove(); node = null; }
      if (!node) {
        node = T.make(b); node.dataset.id = b.id; node.dataset.kind = kind; nodes[b.id] = node; strip.appendChild(node);
        // each thing on the strip can be reached with the Tab key, and says what it is
        node.tabIndex = 0; node.setAttribute('role', 'button');
      }
      var name = blockName(b);
      if (node.getAttribute('aria-label') !== name) node.setAttribute('aria-label', name);
      node.style.zIndex = i + 1;          // stacking is the order of the list: the last is on top
      place(node, b, s);
      T.draw(node, b, s, false);
      node.classList.toggle('sel', b.id === D.sel);
      node.classList.toggle('many', D.multi.indexOf(b.id) >= 0);       // one of several (hers, v27): the blue outline on each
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
      // the x that removes a slide is there only while there is more than one (hers)
      var lx = lab.querySelector('.labx'), lp = lab.querySelector('.labp');
      lx.hidden = st.slides <= 1; lx.disabled = D.blocked; lp.disabled = D.blocked;
    }
    drawBands(st, s);
    var b = D.selected();
    if (b) {
      placeSel(b, s);
      selbox.className = 'selbox on' + (D.adjust ? ' adj' : '') + (D.blockTypes[D.typeOf(b)].fixed ? ' fixed' : '');
    } else selbox.className = 'selbox';
    if (!G || !G.on) { showFlash(); clearDropMarks(); }
    else if (G.redo) G.redo();          // a drag is going on: what it shows is drawn again over the fresh strip
  }
  D.on('render', draw);
  // A slide's label (hers, v27; a story's since v26): its name on a grip that drags the slide (below), a small +
  // that puts a new blank slide right after it, and a small x that removes it, even an empty one; the slides after
  // it move up, and Undo brings either back. The x is there only while there is more than one.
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
  // A new blank slide at `at` (from 0), or slide k (from 1) taken out: one Undo step and one save each, and the
  // line says what happened (after the change, which wipes the line before). which: where the line goes.
  function insertSlide(at, which){
    var r = M.insertSlide(D.st, at);
    if (r.why) { lines(which, why(r)); return false; }
    if (D.setState(r.st, {sel: null, adjust: false})) { lines(which, WORDS.added(r.at + 1)); D.revealSlide(r.at); }
    return true;
  }
  function removeSlide(k, which){
    var r = M.removeSlide(D.st, k - 1);
    if (r.why) { lines(which, why(r)); return false; }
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
  // The slide clicked last in THIS design (hers, v27): where "Where should it go?" offers to put what is added, and
  // the slide "Save just this slide" means when nothing is selected. A press on the strip or on a slide's label.
  var last = null;
  document.addEventListener('pointerdown', function(e){
    if (!D.st || !D.design || !e.target.closest) return;
    var lab = e.target.closest('#labels .lab'), k;
    if (lab) k = Number(lab.dataset.k) - 1;
    else if (e.target.closest('#strip')) { var r = strip.getBoundingClientRect(); k = Math.floor((e.clientX - r.left) / (W * D.scale)); }
    else return;
    last = {k: M.clamp(k, 0, D.st.slides - 1), design: D.design.id};
  }, true);
  D.on('design', function(){ last = null; });
  // The slide (from 0) the selected thing is on, else the one clicked last in this design, else null.
  D.oneSlideAt = function(){
    var b = D.selected();
    if (b) return slideOf(b) - 1;
    return last && D.design && last.design === D.design.id && last.k < D.st.slides ? last.k : null;
  };
  // Stories: Instagram's buttons cover these parts of every story, shaded while the tick at the bottom is on. On the
  // strip only; nothing here is ever in a saved story.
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

  // ---------- the bars of buttons ----------
  var g1 = D.selbar.group('sel-photo', 'Selected photo', function(kind){ return kind === 'photo'; });
  // stories stand on their own: no "Across 2 slides" there (hers), and "Fill slide" is "Fill story"
  [[STORY ? 'Fill story' : 'Fill slide', 'full'], ['Across 2 slides', 'span2'], ['Top half', 'top'], ['Bottom half', 'bottom'], ['Left half', 'left'],
   ['Right half', 'right'], ['Add border', 'margin']].forEach(function(x){ if (!(STORY && x[1] === 'span2')) D.selbar.button(g1, x[0], x[1]); });
  var g2 = D.selbar.group('sel-crop', 'Crop', function(kind){ return kind === 'photo'; });
  // her order (v27): Show the whole photo, Crop (the crop part puts its button here, before Move photo inside), Move
  // photo inside, Zoom, the empty-frame button
  var wholeBtn = D.selbar.button(g2, WORDS.whole, 'whole', WORDS.wholeTitle);
  wholeBtn.id = 'whole-photo';
  var adjBtn = D.selbar.button(g2, WORDS.inside, 'adjust');
  adjBtn.id = 'adjust';
  g2.appendChild(el('span', 'lbl', 'Zoom'));
  var zoomImg = el('input'); zoomImg.type = 'range'; zoomImg.id = 'zoom-img'; zoomImg.min = '100'; zoomImg.max = '300'; zoomImg.value = '100';
  zoomImg.setAttribute('aria-label', 'Zoom the photo inside its frame');
  g2.appendChild(zoomImg);
  D.selbar.button(g2, 'Take the photo out', 'empty', 'Takes the photo out and leaves an empty frame');
  // HOOK (stage C): the text controls are groups added here, before this last one, with Designer.selbar.group(...)
  var g3 = D.selbar.group('sel-all', '', function(){ return true; });
  [[STORY ? 'Center on story' : 'Center on slide', 'center'], ['Bring forward', 'front'], ['Send back', 'back'], ['Duplicate', 'dup'], ['Remove', 'del']].forEach(function(x){ D.selbar.button(g3, x[0], x[1]); });
  // The slide the selected thing is on, as a thing (hers, v27; stories since v26): "Add a slide before" and "Add a
  // slide after" put a new blank slide beside it, "Remove this slide" takes it out with everything on it; the slides
  // after move along, and Undo brings each back. Stories say story. At one slide Remove is off, and a line beside it
  // says why (hers does nothing and says nothing). The group shows for anything selected, a text box too (hers).
  var g4 = D.selbar.group('sel-slides', '', function(){ return true; });
  D.selbar.button(g4, WORDS.before, 'slidebefore', WORDS.beforeTitle);
  D.selbar.button(g4, WORDS.after, 'slideafter', WORDS.afterTitle);
  var delStory = D.selbar.button(g4, WORDS.removeThis, 'delstory', WORDS.removeTitle);
  var oneLine = el('span', 'st-only-line', WORDS.one); oneLine.id = 'only-slide'; oneLine.hidden = true;
  g4.appendChild(oneLine);
  // Save just this slide (hers, v27): the slide the selected thing is on, saved on its own by the saving part (D.saveOne)
  D.selbar.button(g4, WORDS.saveOne, 'saveone', WORDS.saveOneTitle).id = 'save-one-sel';

  // ---------- several photos at once (hers, v27, Nov 14: "I can't even it out because I can't select them all") ----------
  // Shift-, Cmd- or Ctrl-click photos on the strip to select several (D.multi); a bar inside the stage, above the
  // labels, says how many and offers Even them out, Same size, Line up tops, Remove them and Done, each one Undo step
  // and one save through the model's own operations. The last clicked keeps the handles and the selected-thing bar's
  // buttons, which act on it alone (hers). The line a press leaves sits in the bar, beside the button pressed.
  var mbar = el('div', 'multibar'); mbar.id = 'multibar'; mbar.hidden = true;
  var mN = el('b', '', ''); mN.id = 'multi-n'; mbar.appendChild(mN);
  function mbtn(text, act, title){ var b = el('button', 'tb', text); b.type = 'button'; b.dataset.m = act; if (title) { b.title = title; b.setAttribute('aria-label', text); } mbar.appendChild(b); return b; }
  mbtn(WORDS.even, 'even', WORDS.evenTitle); mbtn(WORDS.sameSize, 'size', WORDS.sameTitle); mbtn(WORDS.tops, 'tops'); mbtn(WORDS.removeThem, 'del'); mbtn(WORDS.done, 'done');
  mbar.appendChild(el('span', 'hint', WORDS.manyHint));
  var mLine = el('span', 'gline', ''); mLine.id = 'multi-line'; mLine.setAttribute('role', 'status'); mbar.appendChild(mLine);
  stage.insertBefore(mbar, stage.firstChild);
  // the loaded pictures' own shapes, for Even them out (the list's numbers until a picture has loaded)
  function aspects(ids){
    var out = {};
    ids.forEach(function(id){ var b = M.find(D.st, id); if (b && D.typeOf(b) === 'photo' && !M.isHole(b)) { var n = D.blockTypes.photo.natural(nodes[id], b); out[id] = n.w / n.h; } });
    return out;
  }
  function doMany(a){
    var ids = D.multi.slice();
    if (ids.length < 2 || !D.st || D.blocked) return;
    if (a === 'done') { D.select(D.sel); return; }                 // the several let go; the last clicked stays selected (hers)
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
    if (a === 'crop') { if (D.crop) D.crop.open(); return; }          // the crop part (design_js_crop.py) owns the window
    // Show the whole photo needs the photo's own shape: the loaded picture's, as the strip draws it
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
  // the Zoom slider: the picture follows it as it moves; the layout changes once, when it is let go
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
    D.setState(r.st);
    stage.scrollLeft = stage.scrollWidth;       // the new slide is at the end: bring it into sight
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

  // ---------- how large the slides are drawn: the Size slider ----------
  // From every slide fitting across the window (its small end, which follows the window and the number of
  // slides) up to large. Dragging it draws the strip at that size at once, keeping the middle of what is showing
  // in the middle; its arrow keys step by a quarter (what Smaller and Bigger did), Home and End go to its ends.
  var sizeR = $('view-size');
  function room(){ return stage.clientWidth - 2 * wrap.offsetLeft; }        // the room across the stage, inside its padding
  // ours (v42): the small end counts her Blank slide spot after the last slide (one slide wide, 22 px of gap), so at
  // the small end every slide AND the spot fit across with no sideways scroll, as the small end promised before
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
    $('slides-minus').title = '';     // at one slide the button is simply off (hers): one slide is a single post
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
    // the slider runs to 300%; a crop from the Crop window can go past it (hers), and then the slider sits at its end
    // and leaves the zoom alone until it is moved
    zoomImg.value = String(Math.round(Math.min(3, photo ? (b.zoom || 1) : 1) * 100));
    var u = M.used(st);
    Object.keys(tiles).forEach(function(n){ tiles[n].classList.toggle('used', !!u[n]); });
  });

  // ---------- where the strip is on screen ----------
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
  // Scroll the strip so slide (story) k, from 0, starts at its left (stories: the ones just added).
  D.revealSlide = function(k){
    if (!D.st || !(k >= 0)) return;
    stage.scrollLeft = Math.max(0, wrap.offsetLeft + k * W * D.scale - 24);
  };
  // The first slide that is wholly in sight (the one in the middle of what shows when none is): where a new
  // text box goes when nothing is selected.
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

  // ---------- one press or drag at a time ----------
  // g: {start: pixels before it is a drag, lift(), move(), drop(), click(), clean(), redo(), clickOnly}
  var raf = null;
  function begin(e, g){
    G = g;
    G.pid = e.pointerId; G.cx0 = G.cx = e.clientX; G.cy0 = G.cy = e.clientY;
    G.alt = e.altKey; G.shift = e.shiftKey; G.on = false; G.band = 0; G.bandAt = 0;
  }
  // The strip scrolls sideways while a drag rests near either end of what is showing.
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
  // A resting pointer sends no moves, so the scrolling is also kept going frame by frame where frames run.
  // Where they do not (a page that is not in front), it still moves with every move of the pointer.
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
    if (cancel) D.render(); else g.drop();
  }
  document.addEventListener('pointermove', function(e){
    if (!G || e.pointerId !== G.pid) return;
    if (e.pointerType === 'mouse' && e.buttons === 0) { finish(true); return; }     // the button was let go somewhere we never heard about
    G.cx = e.clientX; G.cy = e.clientY; G.alt = e.altKey; G.shift = e.shiftKey;
    if (!G.on) {
      var dx = G.cx - G.cx0, dy = G.cy - G.cy0;
      if (Math.sqrt(dx * dx + dy * dy) < G.start) return;                           // not a drag yet
      if (G.clickOnly) { var g = G; G = null; if (g.clean) g.clean(); return; }     // a finger scrolling the photos: not a click, not a drag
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

  // ---------- the strip: select, move, resize, move the photo inside ----------
  stage.addEventListener('pointerdown', function(e){
    if (G || e.isPrimary === false || e.button !== 0 || !D.st || D.blocked) return;
    if (e.target.closest && (e.target.closest('#labels') || e.target.closest('#multibar'))) return;      // the labels' and the bar's own presses
    var hd = e.target.closest ? e.target.closest('.h') : null, bd = e.target.closest ? e.target.closest('.blk') : null;
    if (!hd && !bd) {
      // the bare strip, or the space around it: nothing is selected any more (the scroll bar is left alone)
      var sr = stage.getBoundingClientRect();
      if (e.clientY - sr.top > stage.clientTop + stage.clientHeight) return;
      if (D.sel != null) D.select(null);
      return;
    }
    e.preventDefault();                 // no text selection, no browser drag of the picture
    if (document.activeElement && document.activeElement !== document.body && document.activeElement.blur) document.activeElement.blur();
    var id = hd ? D.sel : Number(bd.dataset.id), b = M.find(D.st, id);
    if (!b) return;
    // Shift-, Cmd- or Ctrl-click (hers, v27): the thing joins the several selected, or leaves them; no drag starts
    if (bd && !hd && (e.shiftKey || e.metaKey || e.ctrlKey)) { D.selectMore(id); return; }
    // a press on one of several: they all move together (hers), by the model's moveMany, every one kept on the strip;
    // no snapping and no guide lines; one Undo step and one save when the button is let go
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
    if (D.sel !== id || D.multi.length) D.select(id);         // a plain click, or a handle: one thing, the several let go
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
        // a text box's corner sizes its words (v42); its sides, and every other thing's corners, resize as ever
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
  // ---------- move a slide: drag its label along the strip (hers, v27) ----------
  // Slides that share a stretched photo move as one piece (DesignModel.slideGroups). While the drag goes on, the piece
  // is dimmed in her coral and a coral line stands at the edge it would land on (the nearest edge between pieces);
  // nothing in the layout changes until the button is let go: then one Undo step, one save, and the line says so.
  // Escape, a cancelled pointer or the window losing focus put it back (hers has no way out). The + and x on the
  // label never start it. The strip scrolls sideways while the pointer rests near either end (edge(), as any drag).
  var moveover = null;
  labels.addEventListener('pointerdown', function(e){
    if (G || e.isPrimary === false || e.button !== 0 || !D.st || D.blocked) return;
    var sp = e.target.closest ? e.target.closest('span.slab') : null;
    if (!sp || (e.target.closest && e.target.closest('button'))) return;
    e.preventDefault();
    if (document.activeElement && document.activeElement !== document.body && document.activeElement.blur) document.activeElement.blur();
    var si = Number(sp.dataset.k) - 1, g = M.slideGroups(D.st), from = -1, i;
    for (i = 0; i < g.length; i++) { if (si >= g[i][0] && si <= g[i][1]) from = i; }
    if (from < 0) return;
    var edges = [0], to = from, dim = null, line = null;
    g.forEach(function(x){ edges.push((x[1] + 1) * W); });
    function show(){
      var s = D.scale, x = stripPoint(G.cx, G.cy).x, best = 0;
      edges.forEach(function(ex, k){ if (Math.abs(ex - x) < Math.abs(edges[best] - x)) best = k; });
      to = best;
      dim.style.left = g[from][0] * W * s + 'px'; dim.style.width = (g[from][1] - g[from][0] + 1) * W * s + 'px';
      dim.style.top = strip.offsetTop + 'px'; dim.style.height = H * s + 'px';
      line.hidden = to === from || to === from + 1;
      line.style.left = edges[to] * s + 'px'; line.style.top = (strip.offsetTop - 6) + 'px'; line.style.height = (H * s + 12) + 'px';
    }
    begin(e, {
      start: 6,
      lift: function(){
        if (!moveover) { moveover = el('div', 'over moveover'); over.parentNode.appendChild(moveover); }
        dim = el('div', 'slidedim'); line = el('div', 'dropline'); line.hidden = true;
        moveover.appendChild(dim); moveover.appendChild(line);
        sp.classList.add('dragging');
      },
      move: show, redo: show,
      clean: function(){ if (dim) dim.remove(); if (line) line.remove(); sp.classList.remove('dragging'); },
      drop: function(){
        var ns = M.moveGroup(D.st, from, to);
        if (!ns) { D.render(); return; }
        if (D.setState(ns, {sel: null, adjust: false})) lines('slides', WORDS.moved(g[from][1] - g[from][0] + 1, g[from][0] + 1));
      }
    });
  });
  // Reached with the Tab key, a thing on the strip is selected, so its buttons and the arrow keys work on it
  // with no mouse. Return does what a double-click does: on a text box it puts the cursor in its words, on a
  // photo it turns "Move photo inside" on or off.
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
    if (T.dblclick) { D.select(b.id); T.dblclick(b); return; }      // HOOK (stage C): a text box puts the cursor in its words
    if (!T.pan || M.isHole(b)) return;
    D.select(b.id, {adjust: D.sel === b.id ? !D.adjust : true});
  });
  // the wheel zooms the photo while it is being moved inside its frame (a run of turns is one Undo step)
  strip.addEventListener('wheel', function(e){
    var b = D.selected();
    if (!D.adjust || !b || D.typeOf(b) !== 'photo' || M.isHole(b) || D.blocked) return;
    e.preventDefault();
    if (!e.deltaY) return;
    D.setState(function(st){ return M.patch(st, b.id, {zoom: M.zoomBy(b.zoom, e.deltaY)}); }, {undo: 'zoom:' + b.id});
  }, {passive: false});
  // v40 (Nicole, Dec 8: "there should definitely be the option to swipe through a carousel"): a normal scroll over the
  // slides moves them sideways, carousels and stories both. Only a sideways trackpad swipe did before. While a photo is
  // being moved in its frame the wheel still zooms it (above, which has already taken the scroll); at either end the
  // page scrolls as usual.
  stage.addEventListener('wheel', function(e){
    if (e.defaultPrevented || e.ctrlKey || Math.abs(e.deltaX) > Math.abs(e.deltaY)) return;
    if (stage.scrollWidth <= stage.clientWidth + 1) return;
    var was = stage.scrollLeft;
    stage.scrollLeft = was + e.deltaY;
    if (stage.scrollLeft !== was) e.preventDefault();
  }, {passive: false});

  // ---------- copy and paste (v42) ----------
  // Cmd+C copies what is selected (one thing, or the several selected); Cmd+V puts a copy on the slide they are on (the
  // selected thing's, else the one clicked last, else the first in view), where it sat on its own slide; pasted onto
  // the slide it came from, it sits a little down and to the right so it is never hidden exactly on top. Kept in this
  // page only. A short word says what happened.
  var clip = null, toastEl = null, toastT = null;
  function toast(words){
    if (!toastEl) { toastEl = el('div', 'd-toast'); toastEl.setAttribute('role', 'status'); document.body.appendChild(toastEl); }
    toastEl.textContent = words; toastEl.classList.add('on');
    clearTimeout(toastT); toastT = setTimeout(function(){ toastEl.classList.remove('on'); }, 1400);
  }
  function copySel(){
    if (!D.st || D.blocked) return false;
    // ours (v42): words highlighted somewhere on the page are theirs to copy; the browser copies them as ever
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
    // ours (v42): too many TEXT boxes says so (hers said the 80-things line)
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

  // ---------- keys ----------
  document.addEventListener('keydown', function(e){
    if (G || !D.st || D.keysOff()) return;
    var t = e.target, tag = (t && t.tagName) || '', type = (t && t.type) || '';
    var range = tag === 'INPUT' && type === 'range';
    if (tag === 'TEXTAREA' || tag === 'SELECT' || (t && t.isContentEditable) || (tag === 'INPUT' && !/^(range|checkbox|radio|color|button)$/.test(type))) return;
    if ((e.metaKey || e.ctrlKey) && !e.shiftKey && !e.altKey && (e.key === 'z' || e.key === 'Z')) { e.preventDefault(); D.undo(); return; }
    // Redo (hers, v26): Cmd+Shift+Z or Cmd+Y; Ctrl on a PC
    if ((e.metaKey || e.ctrlKey) && e.shiftKey && !e.altKey && (e.key === 'z' || e.key === 'Z')) { e.preventDefault(); D.redo(); return; }
    if ((e.metaKey || e.ctrlKey) && !e.shiftKey && !e.altKey && (e.key === 'y' || e.key === 'Y')) { e.preventDefault(); D.redo(); return; }
    // Copy and paste (v42, Nicole: "if I press C V... shouldn't it copy and paste it?"): Cmd+C / Cmd+V, Ctrl on a PC
    if ((e.metaKey || e.ctrlKey) && !e.shiftKey && !e.altKey && (e.key === 'c' || e.key === 'C')) { if (copySel()) e.preventDefault(); return; }
    if ((e.metaKey || e.ctrlKey) && !e.shiftKey && !e.altKey && (e.key === 'v' || e.key === 'V')) { if (pasteClip()) e.preventDefault(); return; }
    if (e.metaKey || e.ctrlKey || e.altKey) return;
    // a tray photo reached with the Tab key is put in with Return, so nothing here needs a mouse
    if ((e.key === 'Enter' || e.key === ' ') && t && t.classList && t.classList.contains('th')) { e.preventDefault(); tapPhoto(Number(t.dataset.n)); return; }
    var b = D.selected();
    if (!b || D.blocked) return;
    // several selected (hers, v27): Escape lets the several go (the last clicked stays selected; a second Escape lets
    // that go too), Backspace or Delete removes them all in one step
    if (e.key === 'Escape') { if (D.multi.length > 1) D.select(D.sel); else D.select(null); return; }
    if (range) return;                                  // the slider's own keys
    if (e.key === 'Backspace' || e.key === 'Delete') { e.preventDefault(); if (D.multi.length > 1) doMany('del'); else doAct('del'); return; }
    var step = e.shiftKey ? M.RULES.nudgeBig : M.RULES.nudge;
    var mv = {ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step]}[e.key];
    if (!mv) return;
    e.preventDefault();
    // a key held down is one Undo step; each new press is its own
    D.setState(function(st){ return M.nudge(st, b.id, mv[0], mv[1]); }, {undo: 'nudge:' + b.id + ':' + e.key, fresh: !e.repeat});
    flashCentered(b.id);
  });
  // ---------- the tray ----------
  function tilePic(t, p){
    var img = t.querySelector('img');
    if (p.have) {
      if (!img) { img = document.createElement('img'); img.alt = ''; img.decoding = 'async'; img.loading = 'lazy'; t.insertBefore(img, t.firstChild); }
      var u = D.photoUrl(p.n, 's');
      if (img.getAttribute('src') !== u) img.setAttribute('src', u);
    }
    t.classList.toggle('cantread', !p.have && !!p.missing);
  }
  // One photo's tile in the tray: its number as in the pickers, its small copy, the tick when it is in the design, and
  // (hers, v27) a small button that shows it big. The one function for every tile, so a photo that joins later is built
  // the same way.
  function tile(p){
    var t = el('div', 'th' + (p.way === 'wide' ? ' wide' : ''));
    t.dataset.n = p.n; t.tabIndex = 0;
    t.setAttribute('role', 'button'); t.setAttribute('aria-label', 'Photo ' + p.n);
    t.appendChild(el('span', 'num', '#' + p.n));          // the photo's own number, as in the pickers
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
      // the first look: a slide about a third of the window tall, however many slides there are
      view = M.viewStart(room(), window.innerHeight);
      D.scale = view / W;
    }
  });
  D.on('photos', function(){ D.S.photos.forEach(function(p){ if (tiles[p.n]) tilePic(tiles[p.n], p); }); });
  // photos that joined the shoot (her + Add photos, v27): each gets its tile at the END of the tray, built as every tile is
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
  // ours (v42): the big view's "Put it in the selected frame" does what it says: the photo goes into the selected frame,
  // filled or empty (an explicit choice, as a drop onto a frame is). A tray click never replaces a photo (hers, v42);
  // with her change the big view's button added a new slide instead and left the selected frame as it was.
  function putInSelected(n){
    if (!D.st || D.blocked || !D.by[n]) return;
    var b = D.selected();
    if (!b || !M.isFrame(b)) { clickPhoto(n); return; }
    if (!D.setState(M.swapPhoto(D.st, b.id, n), {sel: b.id})) lines('', '');
    else putAt(n, b.id);
    reveal(b.id);
  }
  D.putInSelected = putInSelected;
  // Tap again to take it out (hers, v39). put = where each tray photo went, newest last, so a photo that is in the
  // design twice comes out of the frame it went into last (else the newest frame holding it).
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
  // A tap on a tray photo: in the design already, it comes out (the frame left empty, as Take the photo out leaves
  // it, and selected, so a tap on another photo fills it); else it goes in, as ever (clickPhoto).
  function tapPhoto(n){
    if (!D.st || D.blocked || !D.by[n]) return;
    var id = placedFrame(n);
    if (id == null) { clickPhoto(n); return; }
    var r = M.act(D.st, id, 'empty');
    if (!D.setState(r.st, {sel: id, adjust: false})) { lines('', ''); return; }
    reveal(id);
  }
  // A click on a tray photo puts it in a moment later (hers, v27: 230 ms), so that a double-click, which shows the photo
  // big, does not also put it in. The second click of a double-click cancels the first's wait. Return on a tile reached
  // with the Tab key puts the photo in at once, as it did.
  var CLICK_WAIT = 230, clickT = null;
  // Two photos clicked quickly one after the other both go in (v42; before, the second click cancelled the first).
  var clickN = null;
  // ours (v26): a double-click whose second press comes after that wait (a slow hand, a busy computer; the computer
  // itself still calls it a double-click up to about half a second) found the photo already put in on a slide nobody asked
  // for, or taken out, and Put it in the selected frame then went to that new slide. did = what the last click's wait
  // did, once it is over; before = the same for the click just before the last one. A double-click takes back only what
  // its own first click did, and only while nothing else has changed since.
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
    if (e.target.closest && e.target.closest('.see')) return;         // the small button: its own click shows the photo big
    var t = e.target.closest ? e.target.closest('.th') : null;
    if (!t) return;
    var n = Number(t.dataset.n), touch = e.pointerType === 'touch', lift = null, say = null, target = null, ox = 0, oy = 0;
    if (!D.by[n]) return;
    if (!touch) e.preventDefault();     // no text selection, no browser drag of the picture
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
        // close to the line between two slides: a new slide there
        var kk = Math.round(p.x / W);
        // ours (v42): not where a photo stretches across that line (a drop there would only be turned down)
        if (kk >= 1 && kk <= D.st.slides - 1 && Math.abs(p.x - kk * W) < W * 0.09 && p.y >= 0 && p.y <= H && !M.crosses(D.st, kk)) target = {kind: 'newslide', at: kk};
        if (target && target.kind === 'frame' && nodes[target.id]) {
          // the frame it would go in: in front, a thick orange edge, the rest dimmed, this photo shown inside it, and the
          // lifted photo see-through so the frame shows (v42, Nicole: "it just says put it in this frame, but what frame")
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
      // a finger on the tray scrolls the page, so a finger can only tap a photo, never lift it
      start: TRAY_START, clickOnly: touch || D.blocked,
      lift: function(){
        var r = t.getBoundingClientRect();
        ox = G.cx0 - r.left; oy = G.cy0 - r.top;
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
      clean: function(){ if (lift) lift.remove(); t.classList.remove('dragging'); clearDropMarks(); },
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
          // onto a frame: that frame's photo is swapped for this one, its crop back to the middle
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
