#!/usr/bin/env python3
"""The carousel designer's page: the part every other part hangs on (design_page.py puts it on the page).

DESIGN_CORE_JS makes window.Designer (D below): the state the Assistant sent, the open design's layout, what
is selected, ONE way to change the layout (D.setState), ONE drawing pass (D.render), ONE save queue (D.save),
Undo, and the places later parts add themselves:

    D.WORDS                         every line of words the page itself says, in one place
    D.setState(change, o)           change = a new layout, or function(layout) -> a new layout (the same one,
                                    or nothing, when there is no change). o: {undo: false | true | 'a key' (a run
                                    of changes with the same key is one Undo step), fresh: true (start a new run),
                                    save: false, sel: an id or null, adjust: true | false}
    D.select(id), D.selected()      what is selected on the strip
    D.multi, D.selectMore(id)       several things at once (hers, v27): their ids, and a Shift- or Cmd-click's toggle;
                                    D.select(id, {multi: ids}) and D.setState(..., {multi: ids}) set them, a plain
                                    D.select lets them go, and one that leaves the layout drops out by itself
    D.undo(), D.canUndo()           D.takeBack(): the last change taken back as if it was never made (its selection
                                    back too, nothing left for Redo): the first click of a slow double-click
    D.redo(), D.canRedo()           Redo (Nicole's v26): what Undo took back, put back; a new change empties it
    D.render()                      draws everything again from D.st; D.on('render', fn) adds a drawing step
    D.on(name, fn)                  'adopt' (a state arrived), 'design' (a design was opened), 'photos' (the
                                    small copies moved on), 'change' (the layout changed), 'render', 'saved'
    D.save.queue() / .flush()       save soon / save now (a promise: true once nothing is unsaved)
    D.save.fields.push(fn)          fn(body) may add to what a save sends (stage D: the design's name)
    D.blockTypes[kind]              how one kind of block is drawn and handled (design_js_edit.py adds 'photo'
                                    and a plain stand-in 'other'; stage C adds 'text')
    D.hints[kind]                   function(block) -> the line of help for a selected block of that kind
    D.tools.group(id, label, row, before)   a new group of buttons in a toolbar row ('tools-designs' or 'tools-main'),
                                    at its end or before the group named
    D.selbar.cap(node)              something for the selection bar's first line (Fill empty frames)
    D.label(button, words)          the button's words, and its name for a screen reader
    D.lockPage() / D.unlockPage()   the page behind a sheet stays put; D.focus(e) focuses without moving the page
    D.selbar.group(id, label, when) a new group in the bar for the selected thing; when(kind, block) -> shown?
    D.quiet.push(fn)                fn() true while a pop-up is open: the strip's keys are then left alone
    D.load(id)                      open another of this shoot's designs (saves the open one first)
    D.STORY, D.KQ, D.storyWords     the stories designer (?kind=stories): true, '&kind=stories' for every route of
                                    the designer, and the one way a part's words are said in a story's words
                                    ("story" for "slide", the Stories folder: decision 20)

Nothing that matters is kept in the browser: the layout is saved by POST /design about 0.7 s after a change
(and at once when the page is hidden or left), one save at a time, with the counter the Assistant gave.
"""

DESIGN_CORE_JS = r"""
(function(){
  'use strict';
  var M = window.DesignModel;
  var KIT = document.body.dataset.kit, Q = 'kit=' + encodeURIComponent(KIT);
  // The stories designer is this same page in a second shape (Nicole, v19). Its kind is in the limits the page was
  // written with (DesignModel.KIND); every route of the designer is told it, so stories are kept apart.
  var STORY = M.KIND === 'stories', KQ = STORY ? '&kind=stories' : '';
  var $ = function(id){ return document.getElementById(id); };
  var el = function(tag, cls, text){ var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };

  // Every line of words this page says by itself. (What the Assistant refuses with comes with its answer.)
  var WORDS = {
    saved: 'Saved', saving: 'Saving...', retry: 'Not saved yet. Trying again...',
    // the short word beside the design's name while a change is not saved (the sentence that says why is in
    // the bar at the bottom of the window), and while the page has stopped until it is reloaded
    notSaved: 'Not saved', needsReload: 'Needs reload',
    cantReach: 'Could not reach the Assistant. Tell the Assistant in the chat instead.',
    newer: 'This design was changed somewhere else. Here\'s the newest.',
    photosChanged: 'The photos in this shoot changed since this page opened.',
    reload: 'Reload',
    addTitle: 'Opens a box where you choose more photos for this shoot',     // ours (kit points): a draft
    cantRead: 'Can’t read this photo right now',
    missing: 'Some photos can’t be read right now. Is the drive plugged in?',
    prep: function(made, total){ return 'Getting your photos ready: ' + made + ' of ' + total; },
    dropped: function(k){ return k === 1 ? '1 photo is no longer in this shoot, so its frame is empty now.' : k + ' photos are no longer in this shoot, so their frames are empty now.'; },
    slide: function(k){ return 'Slide ' + k; },
    // what each thing on the slides is called for someone using the Tab key and a screen reader
    namePhoto: function(n, k){ return 'Photo ' + n + ' on slide ' + k; },
    nameHole: function(k){ return 'Empty frame on slide ' + k; },
    nameText: function(words, k){ return 'Text on slide ' + k + (words ? ': ' + words : ''); },
    dropHere: 'Drop a photo',
    allPhotos: function(k){ return 'All ' + k + (k === 1 ? ' photo' : ' photos'); },
    // what the lifted photo says it will do
    intoFrame: 'Put it in this frame',
    ontoSlide: function(k){ return 'Add it to slide ' + k; },
    // v42 (Nicole, Dec 16): over a photo it swaps; between two slides, or on the spot after the last, a new slide
    swapFrame: 'Swap it for this photo',
    newSlideHere: 'New slide here',
    newSlideEnd: 'Drop it here for a new slide',
    blankSlide: '+ Blank slide', blankSpot: 'Blank slide', blankTitle: 'Add a blank slide at the end',
    // Cmd+C, Cmd+V (Ctrl on a PC) on what is selected
    copied: function(k, text){ return k > 1 ? 'Copied ' + k + ' things' : text ? 'Copied the text' : 'Copied'; },
    pasted: function(k){ return k > 1 ? 'Pasted ' + k + ' things' : 'Pasted'; },
    // the help line beside the buttons for the selected thing
    hintNone: 'Click a photo on the slides to change it. Drag photos from below onto the slides.',
    hintPhoto: function(n){ return 'Photo ' + n + '. Drag to move it, or pull a corner to resize (hold Shift to keep its shape). Double-click to move the photo inside its frame.'; },
    hintInside: function(n){ return 'Drag to move photo ' + n + ' inside its frame, and turn the wheel to zoom. Click outside it when you’re done.'; },
    hintHole: 'An empty frame. Click a photo below, or drag one onto it, to fill it.',
    hintOther: 'A text box. Drag to move it.',
    inside: 'Move photo inside', insideDone: 'Done moving',
    // Show the whole photo (hers, v27): the button, its tooltip and its line
    whole: 'Show the whole photo',
    wholeTitle: 'Shrink the frame to the photo\'s own shape, so the whole photo shows with space around it',
    wholeDone: 'The whole photo shows now, with space around it. Undo puts the crop back.',
    // why a press did nothing
    last: function(k){ return 'Slide ' + k + ' still has something on it. Move it or remove it first.'; },
    wide: 'Something is wider than the slides that would be left. Make it smaller first.',
    max: 'Instagram allows up to 20 slides.',
    small: 'This photo is too small for a border.',
    many: 'A design holds up to 80 photos and text boxes. Remove one first.',
    full: 'Every slide has a photo, and 20 slides is as many as Instagram allows. Drag this photo onto a frame to put it there instead.',
    // slides as things (hers, v27; stories since v26): the + and x on every label, the three buttons for the slide the
    // selected thing is on, and the grip that drags a slide. The lines are hers; "one" is ours (hers says nothing at one slide).
    dragSlide: 'Drag to move this slide',
    addAfter: function(k){ return 'Add a slide after slide ' + k; },
    removeSlide: function(k){ return 'Remove slide ' + k; },
    before: 'Add a slide before', after: 'Add a slide after', removeThis: 'Remove this slide',
    beforeTitle: 'Put a new blank slide in front of the one this is on',
    afterTitle: 'Put a new blank slide right after the one this is on',
    removeTitle: 'Take out the slide this is on, and everything on it',
    added: function(k){ return 'Added a blank slide as slide ' + k + '. Drag a photo onto it. Undo takes it out.'; },
    removed: function(k){ return 'Removed slide ' + k + '. Undo brings it back.'; },
    most: 'That\'s the most Instagram allows (20 slides). Remove one first.',
    across: 'A photo stretches across that spot. Move it first, or add the slide somewhere else.',
    one: 'It\u2019s your only slide, so it stays.',
    // Save just this slide (hers, v27): the button in the slide's group and its tooltip (a story's tooltip says story: ours)
    saveOne: 'Save just this slide', saveOneTitle: 'Save only the slide this is on, as its own picture',
    moved: function(n, k){ return 'Moved ' + (n > 1 ? n + ' slides (they share a photo)' : 'slide ' + k) + '. Undo moves it back.'; },
    // "Where should it go?" (hers, v27): when a template lands at a spot something stretches across, and when it would pass the most slides
    acrossEnd: 'A photo stretches across that spot, so I added it at the end instead.',
    tooMany: function(adds, max, have){ return 'That adds ' + adds + (adds === 1 ? ' slide' : ' slides') + ', and Instagram allows ' + max + '. You have ' + have + '. Remove some first, or pick something smaller.'; },
    // several photos at once (hers, v27): the bar inside the stage while two or more are selected, its buttons, their
    // tooltips, its hint, and the line each press leaves
    selN: function(n){ return n + ' selected'; },
    even: 'Even them out', evenTitle: 'Lay them out tidily on their slide, every photo whole',
    sameSize: 'Same size', sameTitle: 'Make them the same width as the last one you clicked',
    tops: 'Line up tops', removeThem: 'Remove them', done: 'Done',
    manyHint: 'Shift-click a photo to add it or take it out. Drag any of them to move them all.',
    evened: 'Evened out, every photo whole. Undo puts them back.',
    samed: 'Same size. Undo puts them back.',
    lined: 'Lined up. Undo puts them back.',
    removedThem: 'Removed. Undo brings them back.',
    // See a photo big (hers, v27): the small button on every tray photo, the window's words, and the one button that puts the photo in
    bigger: 'See it bigger', biggerN: function(n){ return 'See photo ' + n + ' bigger'; },
    viewPrev: 'Previous photo', viewNext: 'Next photo', viewLabel: 'Photo, bigger',
    viewNum: function(n){ return '#' + n; }, viewUsed: 'already in this design',
    viewUse: 'Use this photo', viewPut: 'Put it in the selected frame', viewClose: 'Close'
  };
  // A part's words in a story's words: "slide" becomes "story", "slides" "stories", the Carousel folder the Stories
  // folder, "+ New design" "+ Add stories". Strings are changed in place; a function's answer is changed as it is
  // given. Only ever run in the stories designer, so a carousel's words are exactly as they were.
  function storyText(s){
    return String(s).replace(/\+ New design/g, '+ Add stories').replace(/Carousel folder/g, 'Stories folder')
      .replace(/\bslides\b/g, 'stories').replace(/\bSlides\b/g, 'Stories').replace(/\bslide\b/g, 'story').replace(/\bSlide\b/g, 'Story');
  }
  // A words function in a story's words: only the line's own words change, never what is put into it. Each
  // non-empty text it is given (a shoot's or a set's name, a font, the words on a story) goes in as a stand-in,
  // the line is turned into a story's words, and the real text is put back, so "Slide Rock park" keeps its name.
  function storyFn(fn){
    return function(){
      var real = [], args = Array.prototype.map.call(arguments, function(a){
        function hold(x){ if (typeof x !== 'string' || x === '') return x; real.push(x); return '\uE000' + (real.length - 1) + '\uE001'; }
        return Array.isArray(a) ? a.map(hold) : hold(a);
      });
      var r = fn.apply(null, args);
      if (typeof r !== 'string') return r;
      return storyText(r).replace(/\uE000(\d+)\uE001/g, function(m, i){ return real[+i]; });
    };
  }
  function storyWords(table, own){
    Object.keys(table).forEach(function(k){
      if (own && Object.prototype.hasOwnProperty.call(own, k)) { table[k] = own[k]; return; }
      var v = table[k];
      if (typeof v === 'string') table[k] = storyText(v);
      else if (typeof v === 'function') table[k] = storyFn(v);
    });
    if (own) Object.keys(own).forEach(function(k){ if (!Object.prototype.hasOwnProperty.call(table, k)) table[k] = own[k]; });     // a story's own lines
    return table;
  }
  if (STORY) storyWords(WORDS, {
    max: 'A set holds up to 40 stories.',
    full: 'Every story has a photo, and 40 stories is as many as a set holds. Drag this photo onto a frame to put it there instead.',
    most: 'That\'s the most Instagram allows (40 stories). Remove one first.'
  });
  // a name this page gives itself, new on every load and kept nowhere: it lets the Assistant tell this
  // page's own save (whose answer never arrived) from a change made in another window
  var PAGE = (Math.random().toString(36).slice(2, 12) + Date.now().toString(36)).replace(/[^a-z0-9]/g, '');

  var D = window.Designer = {
    M: M, KIT: KIT, Q: Q, KQ: KQ, STORY: STORY, WORDS: WORDS, $: $, el: el, storyWords: function(t, own){ return STORY ? storyWords(t, own) : t; },
    S: null,              // the last whole answer from /design-state
    by: {},               // photo number -> its record
    design: null,         // the open design: {id, name, set, unfinished, dropped}
    st: null,             // its layout now: {slides, bg, blocks}
    sel: null,            // the id of the selected block, or null
    multi: [],            // several things selected at once (hers, v27): their ids in the order they were clicked, two or
                          // more, else empty; D.sel is the one clicked last. The page's own, never saved.
    adjust: false,        // "Move photo inside" is on for the selected photo
    scale: 230 / M.W,     // screen pixels for one strip pixel
    blocked: false,       // the photos changed under the page: nothing more is saved until a reload
    blockTypes: {}, hints: {}, quiet: []
  };
  // (v36 fix round; Nicole's v36 section 18: "If I press the back on my mouse, it doesn't work.") Which design is
  // open lives in the address. A window that is open has an entry of its own in the history (D.modals, in the
  // designs part), so the address is set through here and put back on whatever entry is current after Back.
  D.wantUrl = '';
  D.setUrl = function(u){
    D.wantUrl = u;
    try { window.history.replaceState(window.history.state, '', u); } catch (e) {}
  };

  var subs = {};
  D.on = function(name, fn){ (subs[name] = subs[name] || []).push(fn); };
  D.emit = function(name, a){ (subs[name] || []).slice().forEach(function(fn){ fn(a); }); };
  D.render = function(){ if (D.st) D.emit('render'); };
  D.typeOf = function(b){ var t = M.typeOf(b); return D.blockTypes[t] ? t : 'other'; };
  D.selected = function(){ return D.st && D.sel != null ? M.find(D.st, D.sel) : null; };
  D.photoUrl = function(n, size){ var p = D.by[n]; return '/kit-photo?' + Q + '&n=' + n + '&size=' + size + '&v=' + encodeURIComponent((p && p.v) || ''); };
  D.keysOff = function(){ for (var i = 0; i < D.quiet.length; i++) { if (D.quiet[i]()) return true; } return false; };

  // ---- one way to change things ----
  var hist = M.history();
  var fut = [];             // Redo (Nicole, Nov 13): the layouts Undo stepped back from, newest last
  function setSel(id){
    var b = id == null || !D.st ? null : M.find(D.st, id), nid = b ? b.id : null;
    if (nid !== D.sel) D.adjust = false;
    D.sel = nid;
  }
  // The several selected, kept honest: one that is no longer in the layout drops out, and fewer than two is none.
  function pruneMulti(){
    if (!D.multi.length) return;
    D.multi = D.st ? D.multi.filter(function(id){ return !!M.find(D.st, id); }) : [];
    if (D.multi.length < 2) D.multi = [];
  }
  // A plain click selects one thing and lets the several go; o.multi (a list of ids) sets the several instead.
  D.select = function(id, o){
    if (!D.st) return;
    setSel(id);
    D.multi = o && Array.isArray(o.multi) ? o.multi.slice() : [];
    pruneMulti();
    if (o && 'adjust' in o) D.adjust = !!o.adjust && D.sel != null;
    D.render();
  };
  // A Shift-, Cmd- or Ctrl-click on a thing on the strip (hers, v27): it joins the several, or leaves them. The one
  // selected before joins too (so two clicks make a pair); the last clicked is D.sel; down to one, it is simply selected.
  D.selectMore = function(id){
    if (!D.st) return;
    var b = M.find(D.st, id);
    if (!b) return;
    var list = D.multi.slice();
    if (!list.length && D.sel != null && D.sel !== b.id && M.find(D.st, D.sel)) list.push(D.sel);
    var at = list.indexOf(b.id);
    if (at >= 0) list.splice(at, 1); else list.push(b.id);
    if (list.length <= 1) { setSel(list.length ? list[0] : null); D.multi = []; }
    else { setSel(at >= 0 ? list[list.length - 1] : b.id); D.multi = list; }
    D.adjust = false;
    D.render();
  };
  D.setState = function(change, o){
    o = o || {};
    if (!D.st || D.blocked) return false;
    var next = typeof change === 'function' ? change(D.st) : change;
    var did = !!next && next !== D.st && !M.same(next, D.st);
    if (did) {
      if (o.fresh) hist.mark();
      if (o.undo === false) hist.mark();
      else { hist.push({st: JSON.stringify(D.st), sel: D.sel}, typeof o.undo === 'string' ? o.undo : null); fut = []; }
      D.st = next;
    }
    if ('sel' in o) setSel(o.sel); else if (D.sel != null && !M.find(D.st, D.sel)) setSel(null);
    if ('multi' in o) D.multi = Array.isArray(o.multi) ? o.multi.slice() : [];
    pruneMulti();
    if ('adjust' in o) D.adjust = !!o.adjust && D.sel != null;
    if (did) D.emit('change');
    D.render();
    if (did && o.save !== false) queue();
    return did;
  };
  D.undo = function(){ return stepBack(false); };
  D.takeBack = function(){ return stepBack(true); };
  function stepBack(gone){
    if (!D.st || D.blocked) return false;
    var h = hist.pop();
    if (!h) return false;
    if (gone) D.sel = null;           // nothing was selected before it: nothing is now
    else fut.push({st: JSON.stringify(D.st), sel: D.sel});
    D.st = JSON.parse(h.st);
    D.adjust = false;
    D.sel = h.sel != null && M.find(D.st, h.sel) ? h.sel : (D.sel != null && M.find(D.st, D.sel) ? D.sel : null);
    pruneMulti();
    D.emit('change');
    D.render();
    queue();
    return true;
  }
  D.canUndo = function(){ return hist.size() > 0; };
  // Redo: the layout the last Undo stepped back from. It is one more Undo step, and it is saved like any change.
  D.redo = function(){
    if (!D.st || D.blocked) return false;
    var f = fut.pop();
    if (!f) return false;
    hist.push({st: JSON.stringify(D.st), sel: D.sel}, null);
    D.st = JSON.parse(f.st);
    D.adjust = false;
    D.sel = f.sel != null && M.find(D.st, f.sel) ? f.sel : (D.sel != null && M.find(D.st, D.sel) ? D.sel : null);
    pruneMulti();
    D.emit('change');
    D.render();
    queue();
    return true;
  };
  D.canRedo = function(){ return fut.length > 0; };

  // ---- the lines at the top, and the line about a save ----
  // The place beside the design's name is one fixed size and only ever holds a short word, so no wording can
  // push the buttons after it onto another row. A sentence that says why a change is not saved (bad = true)
  // goes in the bar at the bottom of the window, which is always in sight and moves nothing when it comes.
  function status(text, bad){
    var s = $('d-status'), t = $('d-trouble');
    s.textContent = bad ? WORDS.notSaved : (text || '');
    s.classList.toggle('bad', !!bad);
    t.textContent = bad ? (text || '') : '';
    t.hidden = !(bad && text);
  }
  // A short word beside the name in the warning color, when the words that say why are in the note.
  function flag(word){
    var s = $('d-status'), t = $('d-trouble');
    s.textContent = word; s.classList.add('bad');
    t.textContent = ''; t.hidden = true;
  }
  // A line the page says by itself, with Reload beside it when that is the way out. It is in the bar at the
  // bottom of the window, so it is in sight wherever the page is scrolled to.
  function note(text, reload){
    var n = $('d-note'); n.textContent = '';
    if (!text) { n.hidden = true; return; }
    n.appendChild(el('span', '', text));
    // (Reload is the main button once the page has stopped: it is the one thing left to do)
    if (reload) { var b = el('button', D.blocked ? 'tb main' : 'tb', WORDS.reload); b.type = 'button'; b.id = 'd-reload'; b.addEventListener('click', function(){ location.reload(); }); n.appendChild(b); }
    n.hidden = false;
  }
  function reach(text){ var a = $('l-reach'); a.textContent = text || ''; a.hidden = !text; }
  function topLines(){
    var S = D.S, a = $('l-missing'), b = $('l-dropped'), c = $('prep');
    var miss = S.photos.some(function(p){ return p.missing; });
    // ours (kit points): the strip at the top already says, by the drive's name, why a photo can't be read
    if (miss && window.kit_points_now && window.kit_points_now.words) miss = false;
    a.hidden = !miss; a.textContent = miss ? WORDS.missing : '';
    var k = (D.design && D.design.dropped) || 0;
    b.hidden = !k; b.textContent = k ? WORDS.dropped(k) : '';
    var made = S.photos.filter(function(p){ return p.have; }).length;
    var waiting = S.photos.some(function(p){ return !p.have && !p.missing; });
    c.hidden = !waiting; c.textContent = waiting ? WORDS.prep(made, S.total) : '';
    return waiting;
  }
  D.status = status; D.note = note;

  // ---- saving: one request at a time; the newest layout wins; retried until it lands ----
  var rev = 0;                  // the counter of the newest layout the Assistant has told this page about
  var saving = false, dirty = false, timer = null, retryT = null, waiters = [];
  var SOFT = {many: 1, long: 1, font: 1, name: 1, ask: 1};      // refusals the photographer can put right on the page
  function settle(ok){ if (ok === false || (!saving && !dirty)) { var w = waiters; waiters = []; w.forEach(function(f){ f(ok !== false); }); } }
  function body(){
    var b = {kit: KIT, design: D.design.id, stamp: D.S.stamp, base: rev, page: PAGE, state: D.st};
    if (STORY) b.kind = 'stories';
    D.save.fields.forEach(function(fn){ fn(b); });
    return b;
  }
  function queue(){
    if (D.blocked || !D.st) return;
    dirty = true;
    note('');                   // a line about an earlier save has been read by now, and this change is a new try
    status(WORDS.saving);
    clearTimeout(timer);
    timer = setTimeout(send, 700);
  }
  function send(){
    clearTimeout(timer); clearTimeout(retryT);
    if (saving || D.blocked || !D.st) return;
    if (!dirty) { settle(); return; }
    saving = true; dirty = false;
    var id = D.design.id;
    status(WORDS.saving);
    fetch('/design', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body())})
      .then(function(r){
        // 500 and up is treated like no answer at all (try again), unless the Assistant says the drive would
        // not take the change: then its words say why, and that is what is shown
        if (r.status >= 500) return r.json().then(null, function(){ return null; }).then(function(j){
          if (j && j.why === 'drive' && j.words) return {code: r.status, j: j};
          throw new Error('no answer');
        });
        return r.json().then(function(j){ return {code: r.status, j: j}; });
      })
      .then(function(res){
        saving = false;
        var j = res.j || {};
        if (!D.design || D.design.id !== id) { if (dirty) send(); else settle(); return; }     // another design was opened meanwhile
        if (res.code === 200 && j.ok) {
          if (typeof j.rev === 'number') rev = j.rev;
          D.design.set = j.set || null; D.design.unfinished = !!j.unfinished;
          D.emit('saved', j);
          if (dirty) { send(); return; }
          status(WORDS.saved); settle();
          return;
        }
        if (res.code === 409 && j.why === 'photos') { photosChanged(j.words); return; }
        if (res.code === 409 && j.why === 'newer' && j.design) {
          takeDesign(j.design);
          status(WORDS.saved);
          note(j.words || WORDS.newer, false);
          settle();
          return;
        }
        if (res.code >= 500 && j.why === 'drive') {
          // the drive is full, locked or unplugged: say which, keep trying (the change lands by itself once
          // that is put right), and tell anything waiting on this save that it has not happened
          dirty = true;
          status(j.words, true);
          retryT = setTimeout(send, 2000);
          settle(false);
          return;
        }
        if (res.code === 404 && j.why !== 'design') {
          // the shoot can't be found right now (its drive is unplugged): keep trying, with the question
          // showing, so the change lands by itself when the drive is back
          dirty = true;
          status(j.words || WORDS.cantReach, true);
          retryT = setTimeout(send, 2000);
          return;
        }
        // refused: say so. What they can put right themselves is sent again with their next change; anything
        // else gets the Reload button beside the words.
        dirty = true;
        flag(WORDS.notSaved);
        note(j.words || WORDS.cantReach, !SOFT[j.why]);
        settle(false);
      })
      .catch(function(){
        // the Assistant did not answer (it may be starting over after an update): keep trying
        saving = false; dirty = true;
        status(WORDS.retry, true);
        retryT = setTimeout(send, 2000);
      });
  }
  function photosChanged(words){
    D.blocked = true; dirty = false;
    clearTimeout(timer); clearTimeout(retryT);
    flag(WORDS.needsReload);
    note(words || WORDS.photosChanged, true);
    settle(false);
    D.render();
  }
  D.photosChanged = photosChanged;
  D.save = {
    fields: [],
    queue: queue,
    flush: function(){
      return new Promise(function(ok){
        if (!dirty && !saving) { ok(true); return; }
        waiters.push(ok);
        if (!saving) send();
      });
    },
    idle: function(){ return !saving && !dirty; },
    rev: function(){ return rev; }
  };
  // The page going out of sight (the pane showing something else) saves at once; the page being left hands
  // the newest layout to the browser to deliver (the same save, so sending it twice is harmless).
  document.addEventListener('visibilitychange', function(){ if (document.hidden && dirty && !saving) send(); });
  window.addEventListener('pagehide', function(){
    if (!D.st || D.blocked || (!dirty && !saving)) return;
    try { navigator.sendBeacon('/design', new Blob([JSON.stringify(body())], {type: 'application/json'})); } catch (e) {}
  });

  // ---- taking a state from the Assistant ----
  function takeDesign(d){
    D.design = {id: d.id, name: d.name, set: d.set || null, unfinished: !!d.unfinished, dropped: d.dropped || 0};
    D.design.ask = typeof d.ask === 'string' ? d.ask : '';      // the note for the assistant, kept with the set or the design
    D.design.likes = typeof d.likes === 'string' ? d.likes : '';    // round 26/28: what they'd change about the pick
    rev = d.rev;
    D.st = M.tidy(d.state);
    hist.clear(); fut = [];
    D.sel = null; D.multi = []; D.adjust = false; dirty = false;
    clearTimeout(timer); clearTimeout(retryT);
    // which design is open lives in the address, so a reload opens the same one
    // (v36 fix round) through D.setUrl, so a window's own history entry (Back closes it) never brings back the
    // address of the design that was open before
    D.setUrl('/design.html?' + Q + KQ + '&design=' + encodeURIComponent(d.id));
    $('d-name').textContent = d.name;
    D.emit('design', d);
    D.render();
  }
  function adopt(j){
    var rebuild = !D.S || D.S.stamp !== j.stamp || D.S.total !== j.total;
    D.S = j; D.by = {};
    j.photos.forEach(function(p){ D.by[p.n] = p; });
    M.useLimits(j.limits);
    D.blocked = false;
    $('title').textContent = j.name;
    // her Back to the post kit pill (v19) keeps its address but stays hidden (her v27: the path at the top is the way back)
    var kl = $('kitlink');
    if (j.kit_page) kl.href = '/content/' + encodeURIComponent(KIT) + '/Post%20kit.html';
    kl.hidden = true;
    D.emit('adopt', {rebuild: rebuild});
    takeDesign(j.design);
    if (topLines()) poll();
  }
  // Photos that joined the shoot (her + Add photos, v27): a fresh answer from /design-state whose list has grown while every
  // photo this page knows kept its number. The list, the stamp and the design's counter are taken (the Assistant has brought
  // the design in line with the new list, which changes none of its frames), the layout stays as it is here, and the new
  // photos are given to the tray ('photos-added'). Nothing is taken while something here is unsaved, when the design on the
  // Assistant's side is not this layout, or when a photo this page knows is gone or has another number: then null, and the
  // caller treats it as the photos having changed (Reload). Returns the new photos, in number order, or null.
  D.takePhotos = function(j){
    // Given anything but a whole /design-state answer (the library's own answer, say: {ok, added, photos}), the state is
    // asked for and taken from here -> a promise of the new photos (or null, as below). Lane L's contract (v36).
    if (!j || !j.design) {
      if (!D.design) return Promise.resolve(null);
      return getState(D.design.id).then(function(s){ return D.takePhotos(s); }).then(null, function(){ return null; });
    }
    if (!D.st || !D.design || D.blocked || !D.save.idle() || !j || !j.ok || !j.design || j.design.id !== D.design.id) return null;
    if (JSON.stringify(M.tidy(j.design.state)) !== JSON.stringify(D.st)) return null;
    var now = {};
    j.photos.forEach(function(p){ now[p.n] = p; });
    for (var k = 0; k < D.S.photos.length; k++) { if (!now[D.S.photos[k].n]) return null; }
    var had = {};
    D.S.photos.forEach(function(p){ had[p.n] = true; });
    var fresh = j.photos.filter(function(p){ return !had[p.n]; }).sort(function(a, b){ return a.n - b.n; });
    D.S = j; D.by = now;
    rev = j.design.rev;
    D.design.dropped = j.design.dropped || 0;
    D.emit('photos-added', fresh);
    if (topLines()) poll();
    D.render();
    return fresh;
  };
  function wanted(){ var m = /[?&]design=([a-z0-9]{1,40})(?:&|$)/.exec(location.search); return m ? m[1] : ''; }
  function getState(id){
    return fetch('/design-state?' + Q + KQ + (id ? '&design=' + encodeURIComponent(id) : ''), {cache: 'no-store'}).then(function(r){ return r.json(); });
  }
  function start(){
    getState(wanted()).then(function(j){
      if (!j || !j.ok) { reach((j && j.words) || WORDS.cantReach); return; }
      reach('');
      adopt(j);
      status(STORY && j.design && j.design.untouched ? '' : WORDS.saved);     // stories, hers: nothing is "Saved" until the first change
    }).catch(function(){
      reach(WORDS.cantReach);
      setTimeout(start, 2000);
    });
  }
  // Open another of this shoot's designs: the open one is saved first, and nothing is opened if that fails.
  D.load = function(id){
    return D.save.flush().then(function(ok){
      if (!ok) return false;
      return getState(id).then(function(j){
        if (!j || !j.ok) { note((j && j.words) || WORDS.cantReach, true); return false; }
        note('');
        adopt(j);
        status(STORY && j.design && j.design.untouched ? '' : WORDS.saved);
        return true;
      });
    });
  };
  // while small copies are still being made, ask again every so often and fill the pictures in as they arrive
  var pollT = null;
  function stopPoll(){ if (pollT) { clearInterval(pollT); pollT = null; } }
  function poll(){
    if (pollT) return;
    var tries = 0;
    pollT = setInterval(function(){
      tries += 1;
      getState(D.design.id).then(function(j){
        if (!j || !j.ok || !pollT) return;
        if (j.stamp !== D.S.stamp) { stopPoll(); photosChanged(); return; }
        D.S.photos = j.photos; D.S.previews = j.previews;
        j.photos.forEach(function(p){ D.by[p.n] = p; });
        D.emit('photos');
        D.render();
        if (!topLines() || tries > 500) stopPoll();
      }).catch(function(){});
    }, 1500);
  }

  // ---- ours (kit points): a post kit that points at its photos where they are (the strip's page only) ----
  D.points = !!document.getElementById('kpStrip');
  function kpPost(to, body){
    return fetch(to, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)}).then(function(r){ return r.json(); });
  }
  // Can the files these slides are drawn from be read now? {photo number: [the copies' sizes]} -> the gate's answer, or null
  D.askPhotos = function(need){
    return kpPost('/design-photos', {kit: KIT, kind: STORY ? 'stories' : 'carousel', need: need}).then(function(j){ return (j && j.ok && j.gate) || null; }, function(){ return null; });
  };
  // Use the new versions, pressed -> the Assistant's answer
  D.takeVersions = function(){ return kpPost('/box-open', {what: 'accept', kit: KIT}); };
  // The photos as they stand now: a drive went or came back, a folder was found, or new versions were taken. The layout,
  // Undo and what is selected stay as they are. -> a promise of true once this page has them
  D.refreshPhotos = function(){
    if (!D.design || !D.S || D.blocked) return Promise.resolve(false);
    var id = D.design.id;
    return getState(id).then(function(j){
      if (!j || !j.ok || !D.S || D.blocked || !D.design || D.design.id !== id) return false;
      if (j.stamp !== D.S.stamp) {
        if (!D.save.idle()) return false;                       // something here is being saved: asked again below
        if (D.takePhotos(j) === null) { photosChanged(); return false; }
      } else { D.S.photos = j.photos; D.S.previews = j.previews; D.S.pts = j.pts; j.photos.forEach(function(p){ D.by[p.n] = p; }); }
      D.emit('photos');
      D.render();
      if (topLines()) poll();
      return true;
    }).then(null, function(){ return false; });
  };
  if (D.points) {
    var kpT = null, kpTries = 0;
    var kpSoon = function(ms){ clearTimeout(kpT); kpT = setTimeout(function(){
      D.refreshPhotos().then(function(ok){ if (!ok && D.S && !D.blocked && kpTries++ < 10) kpSoon(1500); });
    }, ms); };
    ['kit-points', 'kit-points-found'].forEach(function(name){ document.addEventListener(name, function(){ kpTries = 0; kpSoon(60); }); });
    // + Add photos: there is no Photos folder to open, so the press opens the box, as it does for a single post; what
    // comes in joins the end of the tray through the same look as ever
    var addB = $('add-photos');
    if (addB) {
      addB.title = WORDS.addTitle;
      addB.addEventListener('click', function(e){
        if (!window.open_new_kit_box) return;
        e.stopImmediatePropagation();
        window.open_new_kit_box({mode: 'add', kit: KIT, onDone: function(j){
          var l = $('add-photos-line'), n = 0;
          l.hidden = false; l.textContent = (j && j.words) || '';
          (function again(){ if (D.addPhotos) D.addPhotos.look(); if (n++ < 3) setTimeout(again, 2500); })();
          return false;
        }});
      }, true);
    }
  }

  // ---- places for buttons ----
  // A button's name for a screen reader is its visible words, even when a longer explanation sits in its
  // tooltip (a reader may otherwise take the tooltip for the name).
  D.label = function(b, words){ if (b.textContent !== words) b.textContent = words; if (b.getAttribute('aria-label') !== words) b.setAttribute('aria-label', words); };
  D.tools = {
    // a new group of buttons in a toolbar row ('tools-designs' is the top row, 'tools-main' the second), at the
    // end of the row, or before the group whose id is given
    group: function(id, label, row, before){
      var g = el('div', 'group'); g.id = id;
      if (label) g.appendChild(el('span', 'lbl', label));
      var r = $(row || 'tools-main'), at = before ? $(before) : null;
      if (at && at.parentNode === r) r.insertBefore(g, at); else r.appendChild(g);
      return g;
    },
    button: function(group, text, id, cls){ var b = el('button', 'tb' + (cls ? ' ' + cls : ''), text); b.type = 'button'; if (id) b.id = id; group.appendChild(b); return b; },
    line: function(text){ $('toolline').textContent = text || ''; }
  };
  var selGroups = [];
  D.selbar = {
    // a new group in the bar for the selected thing. when(kind, block) says whether it shows; with nothing
    // selected no group shows: the help line sits alone in the room held for them (so the bar never jumps).
    group: function(id, label, when){
      var rows = $('selrows'), g = el('div', 'group needsel'); g.id = id;
      if (label) g.appendChild(el('span', 'lbl', label));
      var all = $('sel-all');
      if (all && id !== 'sel-all') rows.insertBefore(g, all); else rows.appendChild(g);
      selGroups.push({el: g, when: when});
      return g;
    },
    button: function(group, text, act, title){ var b = el('button', 'tb', text); b.type = 'button'; b.dataset.a = act; if (title) { b.title = title; b.setAttribute('aria-label', text); } group.appendChild(b); return b; },
    // something that belongs in the bar's first line: after the help line (Fill empty frames and its line), or,
    // with where = 'line', among the lines a press brings, before the help line (+ Add text's, Brand colors')
    cap: function(node, where){ var c = $('selcap'); if (where === 'line') c.insertBefore(node, $('selline')); else c.appendChild(node); return node; },
    line: function(text){ D.say($('selline'), text); }
  };
  // A line of words in the bar's first line: the words, and the same words as its tooltip, for when the line is
  // cut short at its end (the first line is one line from 768 px up).
  D.say = function(e, text){ text = text || ''; if (e.textContent !== text) e.textContent = text; if (text) e.title = text; else e.removeAttribute('title'); };
  D.on('render', function(){
    var b = D.selected(), kind = b ? D.typeOf(b) : 'photo';
    $('selbar').classList.toggle('off', !b);
    // with nothing selected the groups are hidden, and out of the Tab key's and a screen reader's way
    selGroups.forEach(function(g){ g.el.hidden = !b || !g.when(kind, b); g.el.inert = !b; if (b) g.el.removeAttribute('aria-disabled'); else g.el.setAttribute('aria-disabled', 'true'); });
    var hint = D.hints[b ? kind : 'none'], h = $('selhint'), words = hint ? hint(b) : '';
    h.textContent = words;
    h.title = words;                 // the whole line, for when the line is cut short at its end
  });

  // ---- the page behind a sheet stays where it is ----
  // While a sheet is open over the page (the gallery, the preview, Save as template) the page behind does not
  // scroll: not with the wheel, not with the keys, and not when the sheet's own buttons take the keyboard.
  // Closing puts the page back exactly where it was.
  var lock = null;
  D.lockPage = function(){
    if (lock) return;
    lock = {x: window.scrollX, y: window.scrollY};
    document.documentElement.classList.add('d-locked');
  };
  D.unlockPage = function(){
    if (!lock) return;
    var l = lock; lock = null;
    document.documentElement.classList.remove('d-locked');
    window.scrollTo(l.x, l.y);
  };
  D.pageLocked = function(){ return !!lock; };
  window.addEventListener('scroll', function(){ if (lock && (window.scrollX !== lock.x || window.scrollY !== lock.y)) window.scrollTo(lock.x, lock.y); });
  // Put the keyboard on something without moving the page (a thing in a sheet, or the button a sheet came from).
  D.focus = function(e){ if (!e || !e.focus) return; try { e.focus({preventScroll: true}); } catch (x) { try { e.focus(); } catch (y) {} } };

  D.start = start;
})();
"""
