#!/usr/bin/env python3
"""The carousel designer's page: Preview swipe, the profile grid's crop lines, and Save slides.

DESIGN_SAVE_JS (put on the page last, by design_page.py) works the bar at the bottom of the window:

    Preview swipe       a phone-shaped box showing one slide at a time, drawn from the same layout by the same
                        function that draws a saved slide. Arrows, dots, "3 of 7", a drag past 40 px, the arrow
                        keys, Escape. No Instagram name or logo on it.
    Profile grid crop   shades what the profile grid leaves out of each side of slide 1 (worked out in
                        DesignPlan.gridTrim: 33.75 px a side). Only a way of looking; nothing is saved of it.
    Save slides         every slide drawn at 1080 by 1350 and handed to the Assistant, which puts the whole set
                        into the Carousel folder under a name of its own. Nothing is ever replaced.
    Save just slide N   (hers, v27; Nicole, Nov 15: "I just want to save number 3") the slide the selected thing is
                        on, or the one clicked last, drawn the same way and handed to the Assistant on its own, which
                        puts it BESIDE the design's newest set as "<set> - slide 03 updated.jpg" ("updated 2"...),
                        never over anything, and changes nothing else: not which set the post kit shows, and no line
                        to the chat (hers tells nobody; the page says it). The same button is "Save just this slide"
                        in the selected thing's bar. With no slide to mean, her "Click the slide you want to save
                        first, then press this." Fonts that fell back ask the same Save anyway / Go back question.

SAVE SLIDES, IN ORDER (every line it says is beside the button):
    1. every font is waited for, the design itself is saved, and the Assistant says what is already saved
    2. a save that was cut off part way is finished first, under the name it had
    3. nothing changed since the last set: "Already saved as ...", and nothing is drawn. "Nothing changed"
       is the Assistant's word (the same layout, name and edit of every photo, every file still there) plus
       the page's own: the same fonts are missing now as then. A photo exported again since this page opened
       stops the save before anything is drawn, with Reload just above the button, in the same bar.
    4. an empty frame or a bare slide is asked about IN THE PAGE (Save anyway / Go back); so is a text box
       that still says the words the Assistant put there to start it off ("Your words here", a starter's
       "Your title": words they never wrote must not land on a finished slide unasked); so is a font that
       could not be loaded (those words would be saved in Georgia)
    5. each slide: one canvas, the background, everything on that slide in list order (Designer.paint), JPEG
       at 0.93, sent to staging, one at a time, "Making slide 3 of 7..."; pictures the next slide does not
       need are let go, so twenty slides never pile up in memory
    6. one commit, asked again with the SAME name for the press if the connection drops, so one set finishes
       under one name
The button is off while this runs. A change to the design while it runs stops it before anything is added.

The timers here are waits between tries (a slide or a commit the Assistant did not answer), never something
the page's state depends on.

A SMALL PICTURE FOR THE POST KIT (hers, v24): 1.5 seconds after each good autosave, and when a design opens, the
first slides (up to 6; stories: up to 4) are drawn small, side by side, by the same painter that draws a saved slide
(each at 216 by 270, a story at 162 by 288, 6 px of white between; from the small copies of the photos, so it takes
a fraction of the memory a full slide does) and sent to the Assistant as one JPEG at 0.85 (POST /design-preview).
The post kit's card shows it while no slides are saved. Several quick changes make one picture; a blank design
makes none; it never starts a slide or sends while Save slides runs (a small slide already being drawn is finished first); a photo whose small copy is still being
made (a first visit) is waited for, a few seconds at a time; and it says nothing on the page, ever, whatever the
Assistant answers. The timers here are those waits and nothing else depends on them.

STORIES (Designer.STORY; hers, v19): "Save stories" makes each story 1080 by 1920 the same way and the Assistant puts
the set in the Stories folder; the tick is "Show Instagram's buttons" (the bands are the strip's own, never in a saved
story); "Preview" plays like Instagram stories: a black phone, a bar for each story across the top, their name
(their Instagram handle, or "yourname") with "2h" and a close mark, the reply bar at the bottom, and a tap on the
left third goes back, anywhere else goes on.
"""

DESIGN_SAVE_JS = r"""
(function(){
  'use strict';
  var D = window.Designer, M = D.M, P = window.DesignPlan, $ = D.$, el = D.el, W = M.W, H = M.H, STORY = D.STORY;

  // Every line of words this part of the page says. (What the Assistant answers with is shown as it comes.)
  var SW = D.WORDS.save = {
    starting: 'Getting ready...',
    making: function(i, n){ return 'Making slide ' + i + ' of ' + n + '...'; },
    placing: 'Putting the slides in your Carousel folder...',
    saveAnyway: 'Save anyway', goBack: 'Go back',
    holes: function(k, slides){
      return k === 1 ? 'The frame on slide ' + slides[0] + ' is still empty. It will be left as plain background.'
                     : k + ' frames are still empty (' + (slides.length === 1 ? 'slide ' : 'slides ') + P.list(slides) + '). They will be left as plain background.';
    },
    bare: function(slides){
      return slides.length === 1 ? 'Slide ' + slides[0] + ' has nothing on it. It will be saved as a plain slide.'
                                 : 'Slides ' + P.list(slides) + ' have nothing on them. They will be saved as plain slides.';
    },
    // a text box that still says what the Assistant put there to start it off
    standIn: function(found){
      if (found.length === 1) return 'The text on slide ' + found[0].slide + ' still says “' + found[0].text + '”, the words it started with. It will be saved like that.';
      var slides = []; found.forEach(function(f){ if (slides.indexOf(f.slide) < 0) slides.push(f.slide); });
      return found.length + ' text boxes still say the words they started with (' + (slides.length === 1 ? 'slide ' : 'slides ') + P.list(slides) + '). They will be saved like that.';
    },
    fellBack: function(names){
      var q = names.map(function(n){ return '“' + n + '”'; });
      var list = q.length <= 1 ? q.join('') : q.slice(0, -1).join(', ') + ' and ' + q[q.length - 1];
      return list + ' couldn’t be loaded, so that text will be saved in Georgia.';
    },
    stopped: function(i){ return 'Stopped at slide ' + i + '. Nothing was added to your Carousel folder. Press Save slides to try again.'; },
    photo: function(n){ return 'Photo ' + n + ' can’t be read. Is the drive plugged in? Nothing was added to your Carousel folder.'; },
    // ours (v36): a logo on a slide whose file the Assistant can't find; nothing is saved without it
    logo: 'Your logo can’t be read right now, so nothing was saved. Take it off the slide, or add it again under Your logo.',
    notSaved: 'Your design couldn’t be saved just now, so no slides were made. Nothing was added to your Carousel folder.',
    cantReach: 'Can’t reach the Assistant right now, so no slides were made. Nothing was added to your Carousel folder. Press Save slides to try again.',
    late: 'Couldn’t reach the Assistant to finish saving. Nothing was lost. Press Save slides again and it will finish.',
    // the Assistant's own words for these two, for when the page knows before it has to ask
    changed: 'The design changed while its slides were being made. Nothing was added to your Carousel folder. Press Save slides again.',
    photoNewer: 'A photo on these slides was exported again since this page opened, so no slides were made. Nothing was added to your Carousel folder. Press Reload, then Save slides again.',
    already: function(base){ return 'Already saved as "' + base + '". Change something to save a new set.'; },
    cantOpen: 'Couldn’t open the folder from here. Ask the Assistant to open your Carousel folder.',
    // Save just this slide (hers, v27): the top button's two labels, the line with no slide to mean, the making line and
    // her "Stopped" line; the saved line is the Assistant's (her words, with the file's name filled in)
    saveOneAny: 'Save just one slide', saveOneN: function(k){ return 'Save just slide ' + k; },
    clickFirst: 'Click the slide you want to save first, then press this.',
    makingOne: function(k){ return 'Making slide ' + k + '\u2026'; },
    stoppedOne: function(why){ return 'Stopped: ' + String(why || '').replace(/[.\s]+$/, '') + '. Nothing was overwritten.'; },
    // Open folder pressed before the first Save slides (hers, v27): the Assistant says the folder is not there, the page says what to press
    noneYet: "There's no Carousel folder yet. Press Save slides first and it's made for you.",
    // the preview
    previewLabel: 'Preview', count: function(i, n){ return i + ' of ' + n; },
    prev: 'Previous slide', next: 'Next slide', close: 'Close',
    previewHint: 'Swipe, use the arrows, or the arrow keys.',
    gridTitle: 'Your profile grid shows the first slide a little narrower. The striped edges on slide 1 are what it leaves out.',
    // the stories preview (hers): the name bar and the reply bar a story is shown with
    ago: '2h', reply: 'Send message'
  };
  D.storyWords(SW, {previewLabel: 'Preview'});
  var TRIES = 3, WAIT = 2000, FLUSH_WAIT = 20000, COMMIT_WAIT = 75000, QUALITY = 0.93;

  var saveBtn = $('save-slides'), oneBtn = $('save-one'), prevBtn = $('preview-btn'), line = $('save-line'), yes = $('save-yes'), no = $('save-no');
  var openBtn = $('open-carousel'), openWrap = $('open-wrap'), openLine = $('open-line'), grid = $('gridcrop');
  var busy = false, asking = null, changed = false;
  var marks = null;       // each photo in use -> its mark on the drive now, from the Assistant's answer to the last save of the design
  D.on('saved', function(j){ marks = (j && j.marks) || null; });
  D.on('design', function(){ marks = null; });
  // What a set of slides is drawn from: the mark this page has for each photo in use (the picture it shows
  // and draws), and the fonts that could not be loaded. The Assistant writes it down with the set.
  function drawnFrom(st, fell){
    var photos = {};
    st.blocks.forEach(function(b){ if (M.typeOf(b) === 'photo' && b.n != null) photos[String(b.n)] = (D.by[b.n] && D.by[b.n].v) || ''; });
    return {photos: photos, fell: (fell || []).slice().sort()};
  }
  function sameList(a, b){ a = (a || []).slice().sort(); b = (b || []).slice().sort(); return a.length === b.length && a.every(function(x, i){ return x === b[i]; }); }
  function stale(drawn){
    if (!marks) return false;
    for (var k in drawn.photos) { if (Object.prototype.hasOwnProperty.call(marks, k) && marks[k] !== drawn.photos[k]) return true; }
    return false;
  }
  var stats = {held: 0, peak: 0, slides: 0, ms: 0, runs: 0};      // what the last save held and took (for the checks)

  function say(text){
    if (stuckAt && text !== stuckAt.words) { stuckAt = null; gateOff(); }       // another line: its buttons go with it
    if (line.textContent !== (text || '')) line.textContent = text || '';
  }
  // ---------- ours (kit points): the photos' own files, asked about before a slide is drawn ----------
  // A post kit that points at its photos needs the files themselves only here. The Assistant is told which made copies
  // these slides are drawn from, and answers with the line to say (it names the drive) and the buttons that go beside it.
  var stuckAt = null, gateBox = null;
  function gateOff(){ gateBox.hidden = true; line.parentNode.classList.remove('sv-gated'); }
  function allOf(st){ var o = []; for (var k = 0; k < st.slides; k++) o.push(k); return o; }
  async function gate(st, which){
    if (!D.points) return null;
    var need = {}, sizes = (D.S && D.S.sizes) || {}, any = false;
    which.forEach(function(k){
      Object.keys(D.paint.keys(st, k, 1)).forEach(function(key){
        var m = /^([0-9]+):([a-z]+)$/.exec(key), v = m ? sizes[m[2]] : 0;
        if (!v) return;
        any = true; need[m[1]] = need[m[1]] || [];
        if (need[m[1]].indexOf(v) < 0) need[m[1]].push(v);
      });
    });
    if (!any) return null;
    return await D.askPhotos(need);         // null: no answer, so the drawing or the last step says it
  }
  function stuck(g){
    if (!gateBox) { gateBox = el('span', 'sv-gate'); gateBox.id = 'save-gate'; line.parentNode.insertBefore(gateBox, line.nextSibling); }
    stuckAt = g;
    say(g.words);
    gateBox.textContent = '';
    if (g.accept) gateButton(g, g.accept, 'gate-accept', function(){
      return D.takeVersions().then(function(j){ return D.refreshPhotos().then(function(){ return j; }); });
    });
    if (g.find && window.kit_points_find) gateButton(g, g.find, 'gate-find', function(){ return window.kit_points_find(line); });
    gateBox.hidden = !gateBox.children.length;
    line.parentNode.classList.toggle('sv-gated', !gateBox.hidden);       // a long line with buttons: on a row of its own above them
  }
  function gateButton(g, words, id, press){
    var b = el('button', 'tb', words); b.type = 'button'; b.id = id;
    b.addEventListener('click', function(){
      if (busy || D.blocked) return;
      busy = true; saveBtn.disabled = true; oneBtn.disabled = true;
      Array.prototype.forEach.call(gateBox.children, function(x){ x.disabled = true; });
      var end = function(j){
        busy = false; saveBtn.disabled = !!D.blocked; oneBtn.disabled = !!D.blocked;
        if (changed) { changed = false; say(''); return; }
        if (!j || !j.words) { stuck(g); return; }                  // closed without picking, or no answer: as it was
        if (j.ok) { stuckAt = null; gateOff(); say(j.words); }
        else stuck({words: j.words, find: g.find, accept: g.accept});
      };
      changed = false;
      press().then(end, function(){ end(null); });
    });
    gateBox.appendChild(b);
  }
  // the drive is back: the line that asked for it goes by itself
  document.addEventListener('kit-points', function(e){ if (!busy && stuckAt && e.detail && e.detail.state === 'ok') say(''); });
  // The text boxes that still say, letter for letter, words the Assistant put there: what "+ Add text"
  // starts a box with, and the words in the starter templates. -> [{slide, text}], in reading order
  function standIns(st){
    var theirs = {};
    var add = function(s){ s = typeof s === 'string' ? s.trim() : ''; if (s) theirs[s] = true; };
    add(D.S && D.S.text && D.S.text.text);
    ((D.S && D.S.starters) || []).forEach(function(t){ ((t && t.template && t.template.blocks) || []).forEach(function(b){ if (M.isText(b)) add(b.text); }); });
    return st.blocks.filter(function(b){ return M.isText(b) && Object.prototype.hasOwnProperty.call(theirs, String(b.text || '').trim()); })
      .map(function(b){ return {slide: M.clamp(Math.floor((b.x + b.w / 2) / W), 0, st.slides - 1) + 1, text: String(b.text).trim(), x: b.x, y: b.y}; })
      .sort(function(a, b){ return a.slide - b.slide || a.y - b.y || a.x - b.x; });
  }
  // The folder button is there all the time (hers, v27): a save, a change or another design only takes its answer away.
  function showOpen(on){ openLine.textContent = ''; }
  function wait(ms){ return new Promise(function(ok){ setTimeout(ok, ms); }); }
  // A question, in the page, beside the button -> a promise of true (Save anyway) or false (Go back).
  function ask(text){
    say(text);
    yes.hidden = false; no.hidden = false;
    return new Promise(function(ok){
      asking = function(v){ asking = null; yes.hidden = true; no.hidden = true; ok(v); };
    });
  }
  yes.addEventListener('click', function(){ if (asking) asking(true); });
  no.addEventListener('click', function(){ if (asking) asking(false); });
  // The design changing answers a question with "go back", stops a save that is running, and takes away a
  // line about a save that is no longer what is on the slides.
  function moved(){
    if (asking) asking(false);
    else if (busy) changed = true;
    else { say(''); showOpen(false); }
  }
  D.on('change', moved);
  D.on('design', moved);

  // ---------- Save slides ----------
  function toBlob(cv){
    return new Promise(function(ok, bad){
      try { cv.toBlob(function(b){ if (b && b.size > 0) ok(b); else bad(new Error('no picture')); }, 'image/jpeg', QUALITY); } catch (e) { bad(e); }
    });
  }
  // One finished slide to the Assistant's waiting place. Sent again when no answer comes (the same picture
  // twice is fine there). -> {ok} or {ok: false, words}
  async function sendSlide(id, token, i, of, blob){
    var url = '/design-slide?' + D.Q + D.KQ + '&design=' + encodeURIComponent(id) + '&set=' + encodeURIComponent(token) + '&i=' + i + '&of=' + of;
    for (var t = 0; t < TRIES; t++) {
      try {
        var r = await fetch(url, {method: 'POST', headers: {'Content-Type': 'image/jpeg'}, body: blob});
        var j = await r.json();
        if (j && j.ok) return {ok: true};
        if (r.status >= 500 && !(j && j.why)) throw new Error('no answer');
        return {ok: false, words: (j && j.words) || ''};
      } catch (e) {
        if (t + 1 < TRIES) await wait(WAIT);
      }
    }
    return {ok: false, words: ''};
  }
  // The whole set into the Carousel folder. Asked again under the SAME name while the Assistant is still at
  // it, or does not answer, so one press ends as one set under one name.
  async function commit(id, token, rev, count, drawn, one){
    var o = {kit: D.KIT, design: id, set: token, rev: rev, count: count};
    if (STORY) o.kind = 'stories';
    if (drawn) o.drawn = drawn;
    if (one) o.one = one;                 // Save just this slide: that slide alone, beside the newest set
    var body = JSON.stringify(o);
    var until = Date.now() + COMMIT_WAIT, again = 0;
    for (;;) {
      var j = null;
      try {
        var r = await fetch('/design-commit', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: body});
        j = await r.json();
      } catch (e) { j = null; }
      if (j && j.ok) return {ok: true, already: !!j.already, base: j.base, count: j.count, words: j.words || '', file: typeof j.file === 'string' ? j.file : ''};
      var why = (j && j.why) || '';
      var named = why === 'clash' || why === 'redo';              // a name was in the way: the next try takes the next free one
      if (named) again += 1;
      var more = !j || why === 'still' || why === 'busy' || (named && again <= 3);
      if (!more || Date.now() > until) return {ok: false, why: why, words: (j && j.words) || SW.late};
      await wait(named ? 300 : WAIT);
    }
  }
  // ours (v39 fix): while "Put it on your calendar?" is over the page, the strip's keys are left alone (Backspace, the
  // arrows and Escape acted on the selected photo behind it)
  D.quiet.push(function(){ var p = document.querySelector('.pdwrap'); return !!p && !p.hidden; });
  function finished(res, fell){
    say(res.words || SW.already(res.base));
    showOpen(true);
    // round 4 (Nicole, Dec 3): nothing goes on the calendar by itself. Saved: "Put it on your calendar?" (put-day.js),
    // never asked when this design is on the calendar already (an idea's draft, or put there before)
    if (D.design && typeof window.putOnCalendar === 'function') {
      try { window.putOnCalendar({kit: D.KIT, design: D.design.id, what: STORY ? 'stories' : 'design', done: STORY ? 'stories' : 'carousel'}); } catch (e) {}
    }
    if (D.design) {
      D.design.unfinished = false;
      D.design.set = {base: res.base, count: res.count, same: true, fell: (fell || []).slice(), words: SW.already(res.base)};
      (D.S.designs || []).forEach(function(d){ if (d.id === D.design.id) d.set = res.base; });
    }
  }
  function late(p, ms){
    return Promise.race([p, wait(ms).then(function(){ return 'late'; })]);
  }
  async function run(){
    if (!D.st || !D.design || D.blocked) return;
    var id = D.design.id, t0 = Date.now();
    say(SW.starting);
    // 1. every font in (or given up on), the design itself saved, and the Assistant's word on what is saved
    var fonts = D.type ? await D.type.fonts.ready(D.st, {retry: true}) : {fellBack: []};
    D.save.queue();
    var ok = await late(D.save.flush(), FLUSH_WAIT);
    if (ok !== true || !D.design || D.design.id !== id || D.blocked) { say(ok === 'late' ? SW.cantReach : SW.notSaved); return; }
    var st = M.copy(D.st), rev = D.save.rev(), n = st.slides, token = D.newToken('s');
    var drawn = drawnFrom(st, fonts.fellBack);
    changed = false;
    // ours (kit points): a photo saved again and not looked at yet, or a record that can't be read, stops everything
    var g = await gate(st, allOf(st));
    if (changed) { say(''); return; }
    if (g && !g.ok && (g.accept || g.state === 'unreadable')) { stuck(g); return; }
    // a photo exported again since this page opened: what this page shows, and would draw, is the old edit
    if (stale(drawn)) { say(SW.photoNewer); D.photosChanged(); return; }
    // 2. a save that was cut off part way is finished first, under the name it had
    if (D.design.unfinished) {
      say(SW.placing);
      var first = await commit(id, token, rev, n);
      if (first.ok) { finished(first, D.design.set && D.design.set.fell); return; }
      if (first.why !== 'missing') { say(first.words); return; }
    } else if (D.design.set && D.design.set.same && sameList(D.design.set.fell, drawn.fell)) {
      // 3. nothing has changed since the last set: nothing is drawn or sent, and the line is said at once.
      // The Assistant is still told (and not waited for), so that this set is the one the kit page shows
      // again if other slides had taken its place since (a new order of the plain slides, a Canva carousel).
      say(D.design.set.words || SW.already(D.design.set.base));
      showOpen(true);
      commit(id, token, rev, n).catch(function(){});
      return;
    }
    // ours (kit points): finishing a cut-off save and "Already saved" need no file; drawing does. Nothing is drawn or sent
    if (g && !g.ok) { stuck(g); return; }
    // 4. the questions, in the page
    var hs = P.holeSlides(st), bare = P.bareSlides(st), q = [];
    if (hs.count) q.push(SW.holes(hs.count, hs.slides));
    if (bare.length) q.push(SW.bare(bare));
    var kept = standIns(st);
    if (kept.length) q.push(SW.standIn(kept));
    if (q.length && !(await ask(q.join(' ')))) { say(''); return; }
    if (fonts.fellBack && fonts.fellBack.length && !(await ask(SW.fellBack(fonts.fellBack)))) { say(''); return; }
    if (changed) { say(''); return; }
    // 5. the slides, one at a time
    var cv = document.createElement('canvas');
    cv.width = W; cv.height = H;
    var ctx = cv.getContext('2d'), sh = D.paint.shelf(), i = 0;
    try {
      for (i = 1; i <= n; i++) {
        if (changed) { say(SW.changed); return; }
        say(SW.making(i, n));
        await D.paint.slide(ctx, st, i - 1, {out: 1, shelf: sh, fonts: false});
        var blob = await toBlob(cv);
        if (sh.count > stats.held) stats.held = sh.count;
        D.paint.letGo(sh, i < n ? D.paint.keys(st, i, 1) : null);       // only what the next slide is drawn from is kept
        var sent = await sendSlide(id, token, i, n, blob);
        blob = null;
        if (!sent.ok) { say(sent.words || SW.stopped(i)); return; }
      }
    } catch (e) {
      var g2 = e && e.photo ? await gate(st, allOf(st)) : null;         // ours (kit points): the drive went while the slides were being made
      if (g2 && !g2.ok) { stuck(g2); return; }
      say(e && e.photo ? SW.photo(e.photo) : e && e.logo ? SW.logo : SW.stopped(i));
      return;
    } finally {
      stats.peak = sh.peak;
      D.paint.letGo(sh, null);
      cv.width = 1; cv.height = 1;
    }
    if (changed) { say(SW.changed); return; }
    // 6. the whole set into the Carousel folder
    say(SW.placing);
    var res = await commit(id, token, rev, n, drawn);
    if (res.ok) { finished(res, drawn.fell); stats.slides = n; stats.ms = Date.now() - t0; }
    else if (res.why === 'points') await stopped(st, allOf(st), res.words);
    else { say(res.words); if (res.why === 'photos') D.photosChanged(); }
  }
  // ours (kit points): the last step was refused because of a photo's own file: the line, with its buttons beside it
  async function stopped(st, which, words){
    var g = await gate(st, which);
    if (g && !g.ok) stuck(g); else say(words);
  }
  saveBtn.addEventListener('click', function(){
    if (busy || !D.st || !D.design || D.blocked) return;
    busy = true; changed = false;
    saveBtn.disabled = true; oneBtn.disabled = true;
    showOpen(false);
    stats.held = 0; stats.peak = 0; stats.slides = 0; stats.ms = 0;
    var end = function(){ busy = false; saveBtn.disabled = !!D.blocked; oneBtn.disabled = !!D.blocked; stats.runs += 1; };
    run().then(end, function(){ say(SW.stopped(1)); end(); });
  });

  // ---------- Save just this slide (hers, v27) ----------
  // The same road as Save slides for ONE slide (from 0): the fonts, the design saved, the photo's edit checked, the
  // slide drawn by the same painter, sent to staging under the same token rule, and one commit that names the slide.
  // Nothing is asked about an empty frame or a bare slide (hers asks nothing); fonts fallen back are asked about.
  async function runOne(si){
    if (!D.st || !D.design || D.blocked) return;
    var id = D.design.id, k = si + 1;
    if (!(si >= 0 && si < D.st.slides)) return;
    say(SW.makingOne(k));
    var fonts = D.type ? await D.type.fonts.ready(D.st, {retry: true}) : {fellBack: []};
    D.save.queue();
    var ok = await late(D.save.flush(), FLUSH_WAIT);
    if (ok !== true || !D.design || D.design.id !== id || D.blocked) { say(SW.stoppedOne(ok === 'late' ? SW.cantReach : SW.notSaved)); return; }
    var st = M.copy(D.st), rev = D.save.rev(), n = st.slides, token = D.newToken('s');
    var drawn = drawnFrom(st, fonts.fellBack);
    changed = false;
    if (si >= n) { say(''); return; }
    var g = await gate(st, [si]);               // ours (kit points): only the photos on this slide are needed
    if (changed) { say(''); return; }
    if (g && !g.ok) { stuck(g); return; }
    if (stale(drawn)) { say(SW.stoppedOne(SW.photoNewer)); D.photosChanged(); return; }
    if (fonts.fellBack && fonts.fellBack.length && !(await ask(SW.fellBack(fonts.fellBack)))) { say(''); return; }
    if (changed) { say(''); return; }
    var cv = document.createElement('canvas');
    cv.width = W; cv.height = H;
    var ctx = cv.getContext('2d'), sh = D.paint.shelf(), sent;
    try {
      say(SW.makingOne(k));
      await D.paint.slide(ctx, st, si, {out: 1, shelf: sh, fonts: false});
      var blob = await toBlob(cv);
      sent = await sendSlide(id, token, k, n, blob);
      blob = null;
    } catch (e) {
      var g2 = e && e.photo ? await gate(st, [si]) : null;              // ours (kit points)
      if (g2 && !g2.ok) { stuck(g2); return; }
      say(SW.stoppedOne(e && e.photo ? SW.photo(e.photo) : e && e.logo ? SW.logo : SW.stopped(k)));
      return;
    } finally {
      D.paint.letGo(sh, null);
      cv.width = 1; cv.height = 1;
    }
    if (!sent.ok) { say(SW.stoppedOne(sent.words || SW.stopped(k))); return; }
    if (changed) { say(SW.stoppedOne(SW.changed)); return; }
    var res = await commit(id, token, rev, n, drawn, k);
    if (res.ok) { say(res.words); showOpen(true); }         // her saved line, from the Assistant; Open folder sits right after it
    else if (res.why === 'points') await stopped(st, allOf(st), res.words);
    else { say(SW.stoppedOne(res.words)); if (res.why === 'photos') D.photosChanged(); }
  }
  // The slide the top button means: the one the selected thing is on, else the one clicked last in this design (hers).
  function showSaveOne(){
    var si = D.st && D.oneSlideAt ? D.oneSlideAt() : null;
    D.label(oneBtn, si == null ? SW.saveOneAny : SW.saveOneN(si + 1));
  }
  D.saveOne = function(si){
    if (busy || !D.st || !D.design || D.blocked) return false;
    busy = true; changed = false;
    saveBtn.disabled = true; oneBtn.disabled = true;
    showOpen(false);
    var end = function(){ busy = false; saveBtn.disabled = !!D.blocked; oneBtn.disabled = !!D.blocked; };
    runOne(si).then(end, function(){ say(SW.stoppedOne(SW.stopped(si + 1))); end(); });
    return true;
  };
  oneBtn.addEventListener('click', function(){
    if (busy || !D.st || !D.design || D.blocked) return;
    var si = D.oneSlideAt ? D.oneSlideAt() : null;
    if (si == null) { say(SW.clickFirst); return; }
    D.saveOne(si);
  });
  document.addEventListener('pointerup', showSaveOne);        // the slide clicked last is noted at pointerdown; a selection change draws anyway
  D.on('render', showSaveOne);
  D.on('design', showSaveOne);
  // "Open folder": the kit's own Carousel (Stories) folder, through the Assistant; its answer shows right here
  openBtn.addEventListener('click', function(){
    openLine.textContent = '';
    fetch('/open?' + D.Q + '&sub=' + (STORY ? 'Stories' : 'Carousel'), {cache: 'no-store'})
      .then(function(r){ return r.json(); })
      .then(function(j){
        var words = (j && j.words) || D.WORDS.cantReach;
        // no folder yet (nothing saved): her line, which also says what to press
        if (j && !j.ok && j.why === 'none') words = SW.noneYet;
        // this page never shows where a folder is on the computer: an answer that spells a path out is
        // said in the page's own words instead
        if (!(j && j.ok) && /[\/\\]/.test(words)) words = SW.cantOpen;
        openLine.textContent = words;
      }, function(){ openLine.textContent = D.WORDS.cantReach; });
  });
  // the answer has been read by the next press or key anywhere else: it goes, so it never sits over anything
  document.addEventListener('pointerdown', function(e){ if (openLine.textContent && !(e.target && openWrap.contains(e.target))) openLine.textContent = ''; }, true);
  document.addEventListener('keydown', function(){ if (openLine.textContent) openLine.textContent = ''; }, true);
  D.on('render', function(){ if (!busy) { saveBtn.disabled = D.blocked; oneBtn.disabled = D.blocked; } prevBtn.disabled = !D.st; });

  // ---------- a small picture of the design, for the post kit (hers, v24) ----------
  // Never a word on the page, whatever happens here: the picture is the Assistant's own, and the next good save
  // or the next time the design opens draws it again.
  // (retry, tries: a photo whose small copy is not made yet, on a first visit, is waited for: asked again every
  // 3 seconds, up to 10 times, then left for the next save or the next time the design opens)
  var PV = {wait: 1500, most: STORY ? 4 : 6, k: STORY ? 0.15 : 0.2, gap: 6, quality: 0.85, retry: 3000, tries: 10};
  var pvT = null, pvBusy = false, pvTries = 0, pvStats = {sent: 0, kept: 0, refused: 0, failed: 0, drawn: 0};
  function schedulePreview(ms){ clearTimeout(pvT); pvT = setTimeout(pushPreview, ms > 0 ? ms : PV.wait); }
  function previewSoon(){ pvTries = 0; schedulePreview(); }
  async function pushPreview(){
    pvT = null;
    if (!D.st || !D.design || D.blocked || !D.st.blocks.length) return;       // hers: nothing of a blank design
    if (pvBusy || busy) { schedulePreview(); return; }                         // one at a time, and never beside Save slides
    if (!D.save.idle()) return;                                                // a save is on its way: its answer asks again
    pvBusy = true;
    var id = D.design.id, st = M.copy(D.st), rev = D.save.rev();
    var n = Math.min(st.slides, PV.most), w = Math.round(W * PV.k), h = Math.round(H * PV.k);
    var cv = document.createElement('canvas'), one = document.createElement('canvas'), sh = D.paint.shelf(), again = false, later = false;
    try {
      cv.width = n * w + (n - 1) * PV.gap; cv.height = h;
      one.width = w; one.height = h;
      var cx = cv.getContext('2d'), ox = one.getContext('2d');
      cx.fillStyle = '#ffffff'; cx.fillRect(0, 0, cv.width, cv.height);
      for (var i = 0; i < n; i++) {
        if (busy) { again = true; return; }
        await D.paint.slide(ox, st, i, {out: PV.k, shelf: sh, cap: 's'});
        cx.drawImage(one, i * (w + PV.gap), 0);
        D.paint.letGo(sh, i + 1 < n ? D.paint.keys(st, i + 1, PV.k, 's') : null);
      }
      pvStats.drawn += 1;
      var blob = await new Promise(function(ok, bad){
        try { cv.toBlob(function(b){ if (b && b.size > 0) ok(b); else bad(new Error('no picture')); }, 'image/jpeg', PV.quality); } catch (e) { bad(e); }
      });
      if (busy) { again = true; return; }
      // drawn from a layout that is no longer the newest: the save that changed it asks for a new picture
      if (!D.design || D.design.id !== id || D.save.rev() !== rev || !D.save.idle()) return;
      pvStats.sent += 1;
      var r = await fetch('/design-preview?' + D.Q + D.KQ + '&design=' + encodeURIComponent(id) + '&rev=' + rev,
                          {method: 'POST', headers: {'Content-Type': 'image/jpeg'}, body: blob});
      if (r.ok) pvStats.kept += 1; else pvStats.refused += 1;
    } catch (e) {
      pvStats.failed += 1;
      if (e && e.photo && pvTries < PV.tries) { pvTries += 1; later = true; }
    } finally {
      D.paint.letGo(sh, null);
      cv.width = 1; cv.height = 1; one.width = 1; one.height = 1;
      pvBusy = false;
      if (again) schedulePreview(); else if (later) schedulePreview(PV.retry);
    }
  }
  D.on('saved', previewSoon);
  D.on('design', previewSoon);
  D.previewer = {stats: pvStats, rules: PV, busy: function(){ return pvBusy; }, waiting: function(){ return pvT != null; }};

  // ---------- the profile grid's crop, on slide 1 ----------
  var over = $('over'), cropL = el('div', 'sv-crop sv-l'), cropR = el('div', 'sv-crop sv-r');
  over.appendChild(cropL); over.appendChild(cropR);
  // what the tick shows is said in words in the bar for as long as it is on (a title alone is never seen by
  // a finger or a keyboard)
  var gridLine = $('grid-line');
  if (!STORY) grid.parentNode.title = SW.gridTitle;
  grid.addEventListener('change', function(){ D.render(); });
  D.on('render', function(){
    var on = !STORY && grid.checked && !!D.st, s = D.scale, trim = P.gridTrim();     // a story's tick shows the bands instead
    cropL.classList.toggle('on', on); cropR.classList.toggle('on', on);
    if (gridLine.hidden !== !on) { gridLine.textContent = on ? SW.gridTitle : ''; gridLine.hidden = !on; }
    if (!on) return;
    cropL.style.left = '0px'; cropL.style.width = trim * s + 'px';
    cropR.style.left = (W - trim) * s + 'px'; cropR.style.width = trim * s + 'px';
  });

  // ---------- Preview swipe ----------
  var modal = D.modals.make('preview');
  var phone = el('div', 'pv-phone'); phone.setAttribute('role', 'dialog'); phone.setAttribute('aria-label', SW.previewLabel);
  var view = el('div', 'pv-view'); view.id = 'pv-view';
  var count = el('span', 'pv-count'); count.id = 'pv-count';
  var bPrev = el('button', 'pv-nav pv-l', '‹'); bPrev.type = 'button'; bPrev.id = 'pv-prev'; bPrev.setAttribute('aria-label', SW.prev);
  var bNext = el('button', 'pv-nav pv-r', '›'); bNext.type = 'button'; bNext.id = 'pv-next'; bNext.setAttribute('aria-label', SW.next);
  var track = el('div', 'pv-track'); track.id = 'pv-track';
  view.appendChild(count); view.appendChild(bPrev); view.appendChild(bNext); view.appendChild(track);
  var dots = el('div', 'pv-dots'); dots.id = 'pv-dots';
  var foot = el('div', 'pv-foot'), bClose = el('button', 'tb', SW.close); bClose.type = 'button'; bClose.id = 'pv-close';
  foot.appendChild(el('span', '', SW.previewHint)); foot.appendChild(bClose);
  // stories: the bars a story is shown with, over it, so they can see what those cover (hers); never in a saved story
  var bars = null, handleEl = null;
  if (STORY) {
    phone.classList.add('pv-story');
    bars = el('div', 'pv-bars'); bars.id = 'pv-bars';
    var igtop = el('div', 'pv-igtop'); igtop.id = 'pv-igtop';
    igtop.appendChild(el('i'));
    var who = el('span'); handleEl = el('span', 'pv-who'); who.appendChild(handleEl); who.appendChild(document.createTextNode(' ')); who.appendChild(el('small', '', SW.ago));
    igtop.appendChild(who); igtop.appendChild(el('span', 'pv-x', '×'));
    var igbot = el('div', 'pv-igbot'); igbot.id = 'pv-igbot';
    igbot.appendChild(el('span', '', SW.reply)); igbot.appendChild(el('b', '', '♡')); igbot.appendChild(el('b', '', '➤'));
    [bars, igtop, igbot].forEach(function(x){ x.setAttribute('aria-hidden', 'true'); view.appendChild(x); });
    count.hidden = true; dots.hidden = true;
  }
  phone.appendChild(view); phone.appendChild(dots); phone.appendChild(foot);
  modal.appendChild(phone);
  var pv = {open: false, i: 0, w: 360, st: null, shelf: null, cvs: [], drawn: {}, drag: null};

  function drawOne(k){
    if (!pv.open || k < 0 || k >= pv.st.slides || pv.drawn[k]) return;
    pv.drawn[k] = true;
    var cv = pv.cvs[k];
    // the same drawing as a saved slide, only smaller, from copies that are already made
    D.paint.slide(cv.getContext('2d'), pv.st, k, {out: cv.width / W, cap: 'l', soft: true, shelf: pv.shelf}).then(null, function(){});
  }
  function place(dx){ track.style.transform = 'translateX(' + (-pv.i * pv.w + (dx || 0)) + 'px)'; }
  function go(i){
    pv.i = M.clamp(i, 0, pv.st.slides - 1);
    place(0);
    Array.prototype.forEach.call(dots.children, function(d, k){ d.classList.toggle('on', k === pv.i); });
    if (bars) Array.prototype.forEach.call(bars.children, function(d, k){ d.classList.toggle('on', k === pv.i); d.classList.toggle('pv-done', k < pv.i); });
    count.textContent = SW.count(pv.i + 1, pv.st.slides);
    bPrev.style.visibility = pv.i > 0 ? 'visible' : 'hidden';
    bNext.style.visibility = pv.i < pv.st.slides - 1 ? 'visible' : 'hidden';
    drawOne(pv.i); drawOne(pv.i + 1); drawOne(pv.i - 1);
  }
  function closePreview(){ D.modals.close(modal); }
  prevBtn.addEventListener('click', function(){
    if (!D.st || pv.open) return;
    var st = M.copy(D.st), dpr = Math.min(2, window.devicePixelRatio || 1);
    pv.st = st; pv.shelf = D.paint.shelf(); pv.cvs = []; pv.drawn = {}; pv.drag = null;
    pv.w = P.phoneWidth(document.documentElement.clientWidth, window.innerHeight);
    var h = Math.round(pv.w * H / W);
    view.style.width = pv.w + 'px'; view.style.height = h + 'px';
    track.textContent = ''; dots.textContent = '';
    if (bars) { bars.textContent = ''; handleEl.textContent = (D.S && D.S.handle) || 'yourname'; }
    track.classList.add('pv-held');           // it is put in place, not slid there
    for (var k = 0; k < st.slides; k++) {
      var cv = document.createElement('canvas');
      cv.width = Math.round(pv.w * dpr); cv.height = Math.round(h * dpr);
      cv.style.left = k * pv.w + 'px'; cv.style.width = pv.w + 'px'; cv.style.height = h + 'px';
      var ctx = cv.getContext('2d');
      ctx.fillStyle = /^#[0-9a-fA-F]{6}$/.test(st.bg || '') ? st.bg : '#ffffff';
      ctx.fillRect(0, 0, cv.width, cv.height);
      track.appendChild(cv); pv.cvs.push(cv);
      dots.appendChild(el('b'));
      if (bars) bars.appendChild(el('b'));
    }
    pv.open = true;
    D.modals.open(modal, function(){
      pv.open = false; pv.drag = null;
      if (pv.shelf) D.paint.letGo(pv.shelf, null);
      pv.shelf = null; pv.cvs = []; track.textContent = '';
      D.focus(prevBtn);
    });
    go(0);
    track.getBoundingClientRect();            // the first place is taken at once; the slide comes with later moves
    track.classList.remove('pv-held');
    D.focus(bClose);
  });
  bClose.addEventListener('click', closePreview);
  bPrev.addEventListener('click', function(){ if (pv.open) go(pv.i - 1); });
  bNext.addEventListener('click', function(){ if (pv.open) go(pv.i + 1); });
  // a drag turns the slide once it has gone far enough (drawn by the page itself; pointer events only)
  view.addEventListener('pointerdown', function(e){
    if (!pv.open || pv.drag || e.button !== 0 || (e.target.closest && e.target.closest('.pv-nav'))) return;
    pv.drag = {id: e.pointerId, x: e.clientX, dx: 0};
    track.classList.add('pv-held');
    try { view.setPointerCapture(e.pointerId); } catch (x) {}
    e.preventDefault();
  });
  view.addEventListener('pointermove', function(e){
    if (!pv.drag || e.pointerId !== pv.drag.id) return;
    pv.drag.dx = e.clientX - pv.drag.x;
    place(pv.drag.dx);
  });
  function endDrag(e, cancel){
    if (!pv.drag || (e && e.pointerId !== pv.drag.id)) return;
    var dx = pv.drag.dx;
    pv.drag = null;
    track.classList.remove('pv-held');
    if (!pv.open) return;
    if (STORY && !cancel && e && Math.abs(dx) < 6) {       // a tap, like stories: the left third goes back, the rest goes on
      var r = view.getBoundingClientRect();
      go(e.clientX < r.left + r.width / 3 ? pv.i - 1 : pv.i + 1);
      return;
    }
    go(cancel ? pv.i : P.swipe(pv.i, dx, pv.st.slides));
  }
  view.addEventListener('pointerup', function(e){ endDrag(e, false); });
  view.addEventListener('pointercancel', function(e){ endDrag(e, true); });
  window.addEventListener('blur', function(){ endDrag(null, true); });
  document.addEventListener('keydown', function(e){
    if (!pv.open) return;
    if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') {
      e.preventDefault(); e.stopPropagation();
      go(pv.i + (e.key === 'ArrowRight' ? 1 : -1));
    }
  }, true);

  D.saver = {stats: stats, busy: function(){ return busy; }, asking: function(){ return !!asking; }, preview: pv};
})();
"""

# The styles of the bar at the bottom of the window, the profile grid's crop and the preview.
DESIGN_SAVE_CSS = """
.sv-bar{flex:none;position:sticky;bottom:0;z-index:25;margin:0 -16px;padding:10px 16px;background:var(--panel);border-top:1px solid var(--line);box-shadow:0 -6px 16px -12px rgba(31,36,48,.4)}
.sv-notes{max-width:var(--wide);margin:0 auto}
.sv-in{max-width:var(--wide);margin:0 auto;display:flex;flex-wrap:nowrap;gap:8px;align-items:flex-end;min-height:34px}
.sv-in>*{flex:none}
.sv-in>label{padding-bottom:8px}
.sv-in>.gline{flex:0 1 auto;min-width:0;padding-bottom:7px;overflow-wrap:break-word}
.sv-gate{display:inline-flex;gap:8px}
.sv-gate[hidden]{display:none}
@media(min-width:901px){.sv-in.sv-gated{flex-wrap:wrap}.sv-in.sv-gated>.gline{order:-1;flex:1 1 100%;padding-bottom:2px}}
.sv-open{position:relative;display:inline-flex}
.sv-open[hidden]{display:none}
.sv-bub{position:absolute;bottom:calc(100% + 8px);left:0;right:0;background:var(--ink);color:#fff;font:600 12.5px/1.35 var(--sans);padding:7px 10px;border-radius:8px;box-shadow:0 8px 20px -8px rgba(0,0,0,.5);white-space:normal;overflow-wrap:anywhere}
.sv-bub:empty{display:none}
@media(max-width:900px){.sv-in{flex-wrap:wrap-reverse;align-items:flex-start;align-content:flex-start}.sv-in>.sv-ans{order:2}.sv-in>.gline{order:3;flex:1 1 100%;padding-bottom:0}.sv-in>.sv-open{order:4;flex:1 1 100%}.sv-bub{right:auto;width:max-content;max-width:min(420px,calc(100vw - 32px))}}
.sv-crop{position:absolute;top:0;bottom:0;display:none;background:repeating-linear-gradient(135deg,rgba(200,40,40,.62) 0 4px,rgba(255,255,255,.55) 4px 8px);pointer-events:none}
.sv-crop.on{display:block}
.sv-crop.sv-l{border-right:1px solid rgba(220,60,60,.85)}
.sv-crop.sv-r{border-left:1px solid rgba(220,60,60,.85)}
.pv-phone{background:#fff;color:#111;border-radius:18px;overflow:hidden;max-width:100%;box-shadow:0 10px 40px rgba(0,0,0,.4)}
.pv-view{position:relative;overflow:hidden;touch-action:pan-y;user-select:none;-webkit-user-select:none;cursor:grab;background:var(--line)}
.pv-track{position:absolute;left:0;top:0;height:100%;transition:transform .32s ease}
.pv-track.pv-held{transition:none}
.pv-track canvas{position:absolute;top:0;display:block}
.pv-dots{display:flex;justify-content:center;flex-wrap:wrap;gap:5px;padding:10px}
.pv-dots b{width:6px;height:6px;border-radius:50%;background:#cfcfcf}
.pv-dots b.on{background:var(--sel)}
.pv-nav{position:absolute;top:50%;transform:translateY(-50%);width:32px;height:32px;border-radius:50%;border:0;background:rgba(255,255,255,.88);color:#111;font-size:18px;line-height:1;padding:0;z-index:5;cursor:pointer}
.pv-nav.pv-l{left:8px}
.pv-nav.pv-r{right:8px}
.pv-count{position:absolute;top:10px;right:10px;z-index:5;background:rgba(0,0,0,.6);color:#fff;font-size:12px;border-radius:999px;padding:2px 8px;pointer-events:none}
.pv-foot{display:flex;justify-content:space-between;align-items:center;gap:10px;padding:0 12px 12px;font-size:12.5px;color:#555}
/* the stories preview, with Instagram's own bars on top (hers) */
.pv-phone.pv-story{background:#000;color:#fff}
.pv-phone.pv-story .pv-foot{color:#bbb;padding-top:10px}
.pv-phone.pv-story .pv-foot .tb{background:#fff;color:#111;border-color:#fff}
.pv-count[hidden],.pv-dots[hidden]{display:none!important}
.pv-bars{position:absolute;left:8px;right:8px;top:8px;display:flex;gap:4px;z-index:6;pointer-events:none}
.pv-bars b{flex:1;height:3px;border-radius:2px;background:rgba(255,255,255,.45)}
.pv-bars b.on,.pv-bars b.pv-done{background:#fff}
.pv-igtop{position:absolute;left:12px;right:12px;top:20px;display:flex;align-items:center;gap:8px;z-index:6;color:#fff;font:600 13px var(--sans);text-shadow:0 1px 3px rgba(0,0,0,.45);pointer-events:none}
.pv-igtop i{width:28px;height:28px;border-radius:50%;background:linear-gradient(135deg,#e0855a,#c4683f);box-shadow:0 0 0 2px #fff;display:block;flex:none}
.pv-igtop small{font-weight:400;opacity:.8}
.pv-igtop .pv-x{margin-left:auto;font-size:20px;font-weight:300}
.pv-igbot{position:absolute;left:10px;right:10px;bottom:12px;display:flex;align-items:center;gap:12px;z-index:6;pointer-events:none}
.pv-igbot span{flex:1;border:1.5px solid rgba(255,255,255,.85);border-radius:999px;color:#fff;font:14px var(--sans);padding:9px 14px;text-shadow:0 1px 3px rgba(0,0,0,.4)}
.pv-igbot b{color:#fff;font-size:22px;line-height:1;text-shadow:0 1px 3px rgba(0,0,0,.4)}
.pv-story .pv-nav{z-index:7}
"""
