#!/usr/bin/env python3
"""The carousel designer's page: the designs of a shoot, new designs, templates, and the shoot menu.

DESIGN_DESIGNS_JS (put on the page by design_page.py after the drawing script) adds, in the top row:

    Shoot             every shoot with its photo and design counts; choosing one goes to that shoot's own designer
    the design's name a box: type to rename it (saved with the design, about 0.7 s after typing stops)
    My designs        this shoot's designs, newest first, with slide counts and "edited 5 min ago"; click to open
    Duplicate design  a copy, made by the Assistant ("<name> copy"), opened at once
    + New design      the gallery: Blank, One photo per slide, your own templates, the starter templates, each a
                      little picture drawn with this shoot's photos, and the tick "Put this shoot's photos in the
                      frames for me". IT ALWAYS MAKES A NEW DESIGN; the open one is saved first and stays as it is.
    Save as template  the layout with its photos taken out (the Assistant does the taking out), for any shoot
    Fill N empty frames   every empty frame given the next unused photo whose shape fits; it sits in the first line
                      of the bar for the selected thing, and only while the design has an empty frame

    + Add slides      (hers, v22; a carousel only) the same gallery in adding mode, "Add slides": what is picked goes
                      AFTER THE LAST SLIDE in one Undo step and nothing is replaced (DesignPlan.addStories, as a story's
                      "+ Add stories"), up to 20 slides; every card's button reads Add; Start fresh is Blank slide (the
                      design's own background) and One photo per slide (the photos not used yet, up to five). On a
                      design with nothing on it, it is "+ New design".
    Where should it go?  (hers, v27; both kinds) when a slide was clicked in this design and there is more than one, a
                      row under the window's line: Before slide N / After slide N / At the end (After to start with), and
                      the line reads "Pick what to add, and choose where it goes." What is added goes there and everything
                      from there on moves along; at a spot a photo stretches across it goes at the end and the page says so.
                      A template that would pass 20 slides (40 stories) is refused whole with her line, nothing trimmed.
    Single slides     her eight one-slide layouts, a section of small cards between Start fresh and Your templates
    Rename            beside the name of each of their own templates in the gallery: the name becomes a box; Return or
                      a press anywhere else saves (POST /design-template {kit, rename: id, name}; the Assistant keeps
                      the version before), Escape leaves it as it was
    A long template's little picture is drawn as wide as its card.

There is no way to delete a design or a template here, on purpose.

Nothing is kept in the browser. A design or a template is known by the id the Assistant made, a shoot by its
kit folder's name; a press that makes something carries a name of its own (a token), so a press whose answer
was lost and is sent again never makes two. Names and words only ever go on the page as text.

For the saving part: Designer.post(path, body, tries), Designer.newToken(prefix), Designer.modals.

STORIES (Designer.STORY; hers, v19 and v26): stories come in SETS, like a carousel's designs (v26; before, one
stories design a shoot): the name box, "My story sets" (this shoot's sets, newest first; click to open) and
"+ New set of stories" (a new empty white set, made by the Assistant, opened at once; the open one is saved first
and stays as it is) are shown; Duplicate is not (hers). "+ New design" is "+ Add stories": its window ("Add
stories": Start with, Your templates, Layouts, each card's button Add) ADDS what is picked after the last story
and never replaces anything (DesignPlan.addStories), in one Undo step, with no trip to the Assistant beyond the
usual save. "Start with" is Blank story and One photo per story; the layouts are her four templates (Gallery
delivered, My editing queue, The full story, Seamless swipe) and her seven grids. "My editing queue" is filled in
as it is added: the page asks GET /design-queue for the waiting shoots' names and DesignPlan.fillQueue writes the
list; when the queue can't be read the window stays, with the reason. A shoot whose stories are still empty opens
on that window (a new empty set from "+ New set of stories" does not: hers). The shoot menu goes to each shoot's
stories and counts its sets.
"""

DESIGN_DESIGNS_JS = r"""
(function(){
  'use strict';
  var D = window.Designer, M = D.M, P = window.DesignPlan, $ = D.$, el = D.el;

  // Every line of words this part of the page says.
  var DW = D.WORDS.designs = {
    shoot: 'Shoot', shootsHead: 'Your shoots', shootsLabel: 'Your shoots',
    shootSub: function(photos, designs, open){
      return photos + (photos === 1 ? ' photo' : ' photos') + ' · ' + designs + (designs === 1 ? ' design' : ' designs') + (open ? ' · open now' : '');
    },
    nameLabel: 'The name of this design. Type to change it.',
    myDesigns: 'My designs', designsLabel: 'This shoot’s designs',
    designsHead: function(shoot){ return shoot + ' designs'; },
    designSub: function(slides, when, open){ return slides + ' slides' + (when ? ' · edited ' + when : '') + (open ? ' · open now' : ''); },
    dup: 'Duplicate design', dupTitle: 'Makes a copy of this design and opens it. This one stays as it is.',
    newDesign: '+ New design', newTitle: 'Start another design for this shoot. The one you have open stays as it is.',
    galleryTitle: 'New design',
    gallerySub: function(shoot){ return 'Pick a starting point for ' + shoot + '. This makes a new design. The one you have open stays as it is.'; },
    fillTick: 'Put this shoot’s photos in the frames for me',
    close: 'Close', use: 'Use', making: 'Making your new design...',
    makeLate: 'Can’t reach the Assistant right now, so no new design was made. Your open design is still here. Try again in a moment.',
    makeSlow: 'The Assistant is taking a long time. Look in My designs in a moment: your new design may be there.',
    secFresh: 'Start fresh', secMine: 'Your templates', secStarters: 'Starter templates',
    blank: 'Blank', blankSub: function(k){ return k + ' empty slides'; },
    onePer: 'One photo per slide', slidesSub: function(k){ return k + ' slides'; },
    tplSub: function(slides, frames, from){
      return slides + ' slides' + (frames ? ' · room for ' + frames + (frames === 1 ? ' photo' : ' photos') : '') + (from ? ' · from ' + from : '');
    },
    noneYet: 'None yet. Open a design you like and press “Save as template”.',
    saveTpl: 'Save as template', tplTitle: 'Save as template',
    tplHint: 'This keeps the layout: the frames, the text, the background and the number of slides. You can use it with any shoot. The photos aren’t kept in it, so each frame waits for that shoot’s photos.',
    tplName: 'Template name', tplSave: 'Save template', cancel: 'Cancel',
    // the Assistant's own words for these two, so the page says the same thing before it has to ask
    tplEmpty: 'Add some photos or text first, then save it as a template.',
    nameBad: 'Give it a name, up to 80 letters.',
    fill: function(k){ return k ? 'Fill ' + k + (k === 1 ? ' empty frame' : ' empty frames') : 'Fill empty frames'; },
    fillTitle: 'Puts photos you haven’t used yet into the empty frames',
    fillNone: 'Every photo in this shoot is already on a slide.',
    fillSome: function(k){ return 'There weren’t enough unused photos, so ' + k + (k === 1 ? ' frame is' : ' frames are') + ' still empty.'; },
    fellBack: 'That design isn’t here, so this is your newest one.',
    // "+ Add slides" (hers, v22): the same window, adding after the last slide; nothing is replaced
    addSlides: '+ Add slides', addTitle: 'Add slides after your last one. Nothing you made is replaced.',
    addGalleryTitle: 'Add slides',
    addGallerySub: 'Pick what to add. It goes after your last slide. To put it somewhere else, close this, click the slide you want it next to, then press Add slides again.',
    // "Where should it go?" (hers, v27): when a slide was clicked in this design, what is added can go before it, after
    // it, or at the end; the line under the window's name then says so
    where: 'Where should it go?', whereBefore: function(k){ return 'Before slide ' + k; }, whereAfter: function(k){ return 'After slide ' + k; }, whereEnd: 'At the end',
    whereSub: 'Pick what to add, and choose where it goes. Nothing you made is replaced.',
    add: 'Add', secSingles: 'Single slides',
    blankSlide: 'Blank slide', blankSlideSub: 'One empty slide',
    rename: 'Rename', renameLabel: function(name){ return 'A new name for the template ' + name; }
  };
  var STORY = D.STORY;
  function stories(k){ return k === 1 ? '1 story' : k + ' stories'; }
  D.storyWords(DW, {
    newTitle: 'Add stories after your last one. Nothing you made is replaced.',
    galleryTitle: 'Add stories',
    // hers: what the window says depends on whether anything is on the stories yet
    gallerySub: function(){ return D.st && D.st.blocks.length ? 'Pick what to add. It goes after your last story, and nothing you made is replaced.' : 'Pick how your first story starts. You can add more any time.'; },
    secFresh: 'Start with', secStarters: 'Starter templates', secSingles: 'Single stories', use: 'Add',   // hers (v36): like the carousel's
    blank: 'Blank story', blankSub: function(){ return 'An empty white story'; },
    onePer: 'One photo per story', slidesSub: stories,
    // sets of stories (hers, v26): the name box, My story sets and + New set of stories, like a carousel's designs
    myDesigns: 'My story sets', designsHead: function(shoot){ return shoot + ' story sets'; },
    designSub: function(slides, when, open){ return stories(slides) + (when ? ' · edited ' + when : '') + (open ? ' · open now' : ''); },
    newSet: '+ New set of stories',
    // ours, where hers has no words (a name for a screen reader, a tooltip, and the lines when a set can't be made)
    nameLabel: 'The name of this set of stories. Type to change it.', designsLabel: 'This shoot’s sets of stories',
    newSetTitle: 'Start another set of stories for this shoot. The set you have open stays as it is.',
    makeLate: 'Can’t reach the Assistant right now, so no new set was made. Your open stories are still here. Try again in a moment.',
    makeSlow: 'The Assistant is taking a long time. Look in My story sets in a moment: your new set may be there.',
    fellBack: 'That set of stories isn’t here, so this is your newest one.',
    // hers, when "My editing queue" can't be filled in
    queueCant: 'I can\'t reach your editing queue right now.',
    // hers: "1 story · 3 photos", "1 story · 3 photos · from Beach"
    tplSub: function(slides, frames, from){ return stories(slides) + ' · ' + frames + (frames === 1 ? ' photo' : ' photos') + (from ? ' · from ' + from : ''); }
  });
  var NAME_MAX = 80;

  // ---------- small things other parts use too ----------
  function button(text, id, cls){ var b = el('button', 'tb' + (cls ? ' ' + cls : ''), text); b.type = 'button'; if (id) b.id = id; return b; }
  function newToken(prefix){ return P.token(prefix, Date.now(), Math.random()); }
  // One POST to the Assistant -> a promise of {code, j}. When no answer comes, the very same body is sent
  // again (it carries the press's own name, so a press never counts twice); j is null when none ever came.
  function post(path, body, tries){
    var text = JSON.stringify(body);
    return new Promise(function(done){
      (function go(left){
        fetch(path, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: text})
          .then(function(r){ return r.json().then(function(j){ return {code: r.status, j: j}; }); })
          .then(done, function(){ if (left > 1) setTimeout(function(){ go(left - 1); }, 2000); else done({code: 0, j: null}); });
      })(tries > 0 ? tries : 3);
    });
  }
  D.post = post; D.newToken = newToken;
  function cleanName(v){ return String(v == null ? '' : v).replace(/[\u0000-\u001f\u007f]/g, ' ').replace(/\s+/g, ' ').trim().slice(0, NAME_MAX).trim(); }

  // ---------- pop-ups under a button, and the larger sheets over the page ----------
  var pops = [], modals = [];
  function closePop(p){ if (!p.open) return; p.open = false; p.pop.hidden = true; p.btn.setAttribute('aria-expanded', 'false'); }
  function closePops(){ pops.forEach(closePop); }
  function fitPop(p){
    p.pop.style.left = '0px';
    var r = p.pop.getBoundingClientRect(), over = r.right - (document.documentElement.clientWidth - 8);
    if (over > 0) p.pop.style.left = -Math.min(over, Math.max(0, r.left - 8)) + 'px';
  }
  function openPop(p){
    if (!D.S || !D.design) return;
    closePops();
    p.open = true; p.pop.hidden = false; p.btn.setAttribute('aria-expanded', 'true');
    p.build();
    fitPop(p);
    // what another window has done since this page opened is asked for, and shown if it is any different
    refresh().then(function(changed){ if (changed && p.open) { p.build(); fitPop(p); } });
  }
  function makePop(btn, id, label, build){
    var wrap = el('span', 'dz-popwrap'), pop = el('div', 'dz-pop');
    pop.id = id; pop.hidden = true; pop.setAttribute('role', 'dialog'); pop.setAttribute('aria-label', label);
    btn.parentNode.insertBefore(wrap, btn);
    wrap.appendChild(btn); wrap.appendChild(pop);
    btn.setAttribute('aria-haspopup', 'dialog'); btn.setAttribute('aria-expanded', 'false');
    var p = {btn: btn, pop: pop, wrap: wrap, open: false, build: build};
    btn.addEventListener('click', function(e){ e.stopPropagation(); if (p.open) closePop(p); else openPop(p); });
    pops.push(p);
    return p;
  }
  // (v36 fix round; her v36 section 18) The browser's or the mouse's Back closes the window on top, as the Create
  // window, the box and the library's windows do. Opening the first window takes one entry in the history; a window
  // closed any other way (x, Escape, a press beside it, a choice) takes that entry off again, and the address the
  // page wants (D.setUrl: the design that is open now) is put back on the entry Back lands on.
  var histOn = false, histSkip = 0;
  function histOpen(){
    if (histOn) return;
    try { window.history.pushState({dz: 1}, ''); histOn = true; } catch (e) {}
  }
  function histGone(){
    if (!histOn) return;
    histOn = false;
    if (window.history.state && window.history.state.dz) { histSkip++; try { window.history.back(); } catch (e) { histSkip--; } }
  }
  window.addEventListener('popstate', function(){
    if (histSkip) { histSkip--; if (D.wantUrl) D.setUrl(D.wantUrl); return; }
    if (!histOn) return;
    histOn = false;
    if (D.wantUrl) D.setUrl(D.wantUrl);
    if (modals.length) {
      D.modals.close(modals[modals.length - 1].el, true);
      if (modals.length) histOpen();       // another window is still open under it: Back again closes that one
    }
  });
  D.modals = {
    make: function(id){
      var m = el('div', 'dz-modal'); m.id = id; m.hidden = true;
      document.body.appendChild(m);
      m.addEventListener('pointerdown', function(e){ if (e.target === m) D.modals.close(m); });      // a press beside the sheet
      return m;
    },
    // A sheet over the page: the page behind stays exactly where it is while it is open (D.lockPage), and
    // closing puts the keyboard back on what had it (the button the sheet came from, as a rule).
    open: function(m, onClose){
      closePops();
      var was = document.activeElement;
      if (was && was.blur) was.blur();
      if (!modals.length) histOpen();      // (v36 fix round) one history entry while a window is open: Back closes it
      modals.push({el: m, onClose: onClose || null, was: was});
      D.lockPage();
      m.hidden = false;
    },
    close: function(m, byBack){
      for (var i = modals.length - 1; i >= 0; i--) {
        if (modals[i].el !== m) continue;
        var x = modals.splice(i, 1)[0];
        m.hidden = true;
        if (!modals.length) { D.unlockPage(); if (!byBack) histGone(); }
        if (x.onClose) x.onClose();
        if (document.activeElement === document.body && x.was && x.was !== document.body && x.was.isConnected && !x.was.disabled) D.focus(x.was);
        return;
      }
    },
    isOpen: function(m){ return modals.some(function(x){ return x.el === m; }); },
    any: function(){ return modals.length > 0; }
  };
  D.quiet.push(function(){ return modals.length > 0 || pops.some(function(p){ return p.open; }); });
  // a press anywhere else closes a pop-up; Escape closes whatever is on top
  document.addEventListener('pointerdown', function(e){ pops.forEach(function(p){ if (p.open && !p.wrap.contains(e.target)) closePop(p); }); }, true);
  document.addEventListener('keydown', function(e){
    if (e.key !== 'Escape') return;
    if (e.target && e.target.classList && e.target.classList.contains('dz-rnin')) return;       // the rename box: Escape only cancels the rename
    var open = pops.filter(function(p){ return p.open; });
    if (open.length) {
      e.preventDefault(); e.stopPropagation();
      open.forEach(function(p){ closePop(p); D.focus(p.btn); });
      return;
    }
    if (modals.length) { e.preventDefault(); e.stopPropagation(); D.modals.close(modals[modals.length - 1].el); }
  }, true);

  // ---------- what this page knows about the shoot's designs ----------
  function entry(){
    var id = D.design && D.design.id, list = (D.S && D.S.designs) || [];
    for (var i = 0; i < list.length; i++) { if (list[i].id === id) return list[i]; }
    return null;
  }
  // the open design's own line in the list is kept as this page has it (it is the newest there is)
  function mine(t){
    var e = entry();
    if (!e || !D.st) return;
    e.name = D.design.name; e.slides = D.st.slides;
    if (t > 0) e.t = t;
  }
  function lists(){
    return JSON.stringify([(D.S.designs || []).map(function(d){ return [d.id, d.name, d.slides, Math.round(d.t || 0)]; }),
                           (D.S.shoots || []).map(function(s){ return [s.kit, s.name, s.photos, s.designs]; }),
                           (D.S.templates || []).map(function(t){ return [t.id, t.name]; })]);
  }
  // Ask the Assistant for the lists as they are now (designs, shoots, templates). -> a promise: did anything differ?
  function refresh(){
    if (!D.S || !D.design) return Promise.resolve(false);
    var id = D.design.id, stamp = D.S.stamp, was = lists();
    return fetch('/design-state?' + D.Q + D.KQ + '&design=' + encodeURIComponent(id), {cache: 'no-store'})
      .then(function(r){ return r.json(); })
      .then(function(j){
        if (!j || !j.ok || !D.design || D.design.id !== id || !D.S || D.S.stamp !== stamp || j.stamp !== stamp) return false;
        var t = (entry() || {}).t;
        if (Array.isArray(j.designs)) D.S.designs = j.designs;
        if (Array.isArray(j.shoots)) D.S.shoots = j.shoots;
        if (Array.isArray(j.templates)) D.S.templates = j.templates;
        var e = entry();
        mine(e && t > (e.t || 0) ? t : 0);
        return lists() !== was;
      })
      .then(null, function(){ return false; });
  }
  D.on('change', function(){ mine(Date.now() / 1000); });
  D.on('saved', function(j){
    var e = entry();
    if (!e) return;
    mine(typeof j.t === 'number' ? j.t : 0);
    if (typeof j.rev === 'number') e.rev = j.rev;
    if (j.set && j.set.base) e.set = j.set.base;
  });

  // ---------- the shoot menu ----------
  var gShoot = el('div', 'group'); gShoot.id = 'g-shoot';
  gShoot.appendChild(el('span', 'lbl', DW.shoot));
  var shootBtn = button('', 'shoot-btn', 'dz-strong');
  shootBtn.setAttribute('aria-label', DW.shoot);
  gShoot.appendChild(shootBtn);
  var gDesign = $('g-design');
  gDesign.parentNode.insertBefore(gShoot, gDesign);
  var going = false;
  var pShoots = makePop(shootBtn, 'shoot-pop', DW.shootsLabel, function(){
    var pop = pShoots.pop;
    pop.textContent = '';
    pop.appendChild(el('div', 'dz-pophead', DW.shootsHead));
    var list = el('div', 'dz-list');
    (D.S.shoots || []).forEach(function(s){
      if (typeof s.kit !== 'string' || !s.kit) return;
      var open = s.kit === D.KIT, a = el('a', 'dz-item' + (open ? ' cur' : ''));
      // a shoot is its kit folder's name; each shoot is a page of its own (its stories, in the stories designer)
      a.href = '/design.html?kit=' + encodeURIComponent(s.kit) + D.KQ;
      a.dataset.open = open ? '1' : '';
      a.appendChild(el('b', '', s.name || s.kit));
      a.appendChild(el('small', '', DW.shootSub(s.photos || 0, (STORY ? s.story_designs : s.designs) || 0, open)));
      if (open) a.setAttribute('aria-current', 'page');
      list.appendChild(a);
    });
    pop.appendChild(list);
  });
  pShoots.pop.addEventListener('click', function(e){
    var a = e.target.closest ? e.target.closest('a.dz-item') : null;
    if (!a) return;
    e.preventDefault();
    closePop(pShoots);
    if (a.dataset.open || going) return;
    // the open design is saved before the page is left (the browser is also handed it as the page goes)
    going = true;
    var href = a.getAttribute('href'), went = false;
    var go = function(){ if (went) return; went = true; window.location.assign(href); };
    D.save.flush().then(go, go);
    setTimeout(go, 4000);
  });

  // ---------- the design's name ----------
  var nameShow = $('d-name');
  var nameBox = el('input', 'dz-name'); nameBox.type = 'text'; nameBox.id = 'd-name-box';
  nameBox.maxLength = NAME_MAX; nameBox.spellcheck = false; nameBox.autocomplete = 'off';
  nameBox.setAttribute('aria-label', DW.nameLabel); nameBox.title = DW.nameLabel;
  nameBox.disabled = true;            // until a design is open
  nameShow.hidden = true;
  nameShow.parentNode.insertBefore(nameBox, nameShow.nextSibling);
  var nameAtFocus = null;
  // the name goes with every save of the design
  D.save.fields.push(function(body){ if (D.design && typeof D.design.name === 'string' && D.design.name) body.name = D.design.name; });
  function rename(name){
    if (!D.design || D.blocked || !name || name === D.design.name) return;
    D.design.name = name;
    nameShow.textContent = name;
    mine(Date.now() / 1000);
    D.save.queue();
  }
  nameBox.addEventListener('focus', function(){ nameAtFocus = D.design ? D.design.name : null; });
  nameBox.addEventListener('input', function(){ rename(cleanName(nameBox.value)); });       // an empty box changes nothing
  nameBox.addEventListener('blur', function(){ if (D.design) nameBox.value = D.design.name; nameAtFocus = null; });
  nameBox.addEventListener('keydown', function(e){
    if (e.key === 'Enter') { e.preventDefault(); nameBox.blur(); }
    else if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); if (nameAtFocus) rename(nameAtFocus); nameBox.blur(); }
  });
  D.on('design', function(d){
    if (document.activeElement !== nameBox || nameBox.value === '') nameBox.value = d.name;
    nameBox.disabled = false;
    shootBtn.textContent = ((D.S && D.S.name) || D.KIT) + ' ▾';
    shootBtn.setAttribute('aria-label', DW.shoot + ': ' + ((D.S && D.S.name) || D.KIT));
    say('');
    if (D.S && D.S.fell_back) { D.S.fell_back = false; D.note(DW.fellBack, false); }
  });

  // ---------- My designs, Duplicate ----------
  var designsBtn = button(DW.myDesigns + ' ▾', 'designs-btn'); designsBtn.setAttribute('aria-label', DW.myDesigns);
  var dupBtn = button(DW.dup, 'dup-design'); dupBtn.title = DW.dupTitle; D.label(dupBtn, DW.dup);
  // its second word is in a piece of its own, so a tight row (1024 to 1179 px wide, now that "+ Add slides" is in
  // it too) can show just "Duplicate" (hers) and stay one row; what a screen reader hears is the whole name
  (function(){
    var i = DW.dup.indexOf(' ');
    if (i < 0) return;
    dupBtn.textContent = DW.dup.slice(0, i);
    dupBtn.appendChild(el('span', 'dz-wide', DW.dup.slice(i)));
  })();
  gDesign.appendChild(designsBtn); gDesign.appendChild(dupBtn);
  // stories (hers, v26): sets, like designs. "+ New set of stories" sits after My story sets; Duplicate is not shown.
  var newSetBtn = null;
  if (STORY) {
    dupBtn.hidden = true;
    newSetBtn = button(DW.newSet, 'new-set'); newSetBtn.title = DW.newSetTitle; D.label(newSetBtn, DW.newSet);
    gDesign.insertBefore(newSetBtn, dupBtn);
  }
  function when(t){
    if (!(t > 0)) return '';
    var a = P.ago(t, Date.now() / 1000);
    if (a) return a;
    try { return new Date(t * 1000).toLocaleDateString(undefined, {month: 'short', day: 'numeric'}); } catch (e) { return ''; }
  }
  var pDesigns = makePop(designsBtn, 'designs-pop', DW.designsLabel, function(){
    var pop = pDesigns.pop;
    pop.textContent = '';
    pop.appendChild(el('div', 'dz-pophead', DW.designsHead(D.S.name || '')));
    var list = el('div', 'dz-list');
    (D.S.designs || []).slice().sort(function(a, b){ return (b.t || 0) - (a.t || 0); }).forEach(function(d){
      if (typeof d.id !== 'string' || !/^[a-z0-9]{1,40}$/.test(d.id)) return;
      var open = d.id === D.design.id, bt = el('button', 'dz-item' + (open ? ' cur' : ''));
      bt.type = 'button'; bt.dataset.design = d.id;
      bt.appendChild(el('b', '', d.name));
      bt.appendChild(el('small', '', DW.designSub(d.slides, when(d.t), open)));
      list.appendChild(bt);
    });
    pop.appendChild(list);
  });
  var busy = false;         // a design is being opened or made
  function setBusy(on){ busy = on; dupBtn.disabled = on; newBtn.disabled = on; if (newSetBtn) newSetBtn.disabled = on; }
  pDesigns.pop.addEventListener('click', function(e){
    var bt = e.target.closest ? e.target.closest('button.dz-item') : null;
    if (!bt) return;
    closePop(pDesigns);
    if (busy || !D.design || bt.dataset.design === D.design.id) return;
    setBusy(true);
    var done = function(){ setBusy(false); };
    D.load(bt.dataset.design).then(done, done);
  });
  // A NEW design from the Assistant, then opened. body = what /design-new is sent (the token is added here).
  // -> a promise of '' when it opened, 'unsaved' or 'gone' when it was not made and nothing more is to be
  // said, or the words to show when it did not open.
  // A press is given up on after MAKE_WAIT, or when its gallery is closed (giveUp): from then on nothing it
  // was waiting for can make or open a design, so one never appears by itself long after the press.
  var MAKE_WAIT = 20000, making = 0;
  function giveUp(){ making += 1; }
  function makeDesign(body){
    var mine = ++making, sent = false;
    var gone = function(){ return mine !== making; };
    var work = D.save.flush().then(function(ok){
      if (gone()) return 'gone';
      if (!ok) return 'unsaved';        // the open design could not be saved: the line at the bottom of the window says why
      body.kit = D.KIT; body.token = newToken('n');
      if (STORY) body.kind = 'stories';       // a set of stories is made among the stories, never among the carousel's designs
      sent = true;
      return post('/design-new', body, 3).then(function(res){
        if (gone()) return 'gone';
        var j = res.j;
        if (j && j.ok && j.design && typeof j.design.id === 'string') return D.load(j.design.id).then(function(){ return ''; });
        if (j && j.why === 'photos') { D.note(j.words || D.WORDS.photosChanged, true); return 'unsaved'; }
        return (j && j.words) || D.WORDS.cantReach;
      });
    });
    var late = new Promise(function(ok){ setTimeout(ok, MAKE_WAIT); }).then(function(){
      if (gone()) return 'gone';
      giveUp();
      return sent ? DW.makeSlow : DW.makeLate;
    });
    return Promise.race([work, late]).then(function(words){ if (!gone()) giveUp(); return words; });
  }
  dupBtn.addEventListener('click', function(){
    if (busy || !D.design || D.blocked) return;
    setBusy(true);
    var done = function(){ setBusy(false); };
    makeDesign({copy: D.design.id}).then(function(words){ if (words && words !== 'unsaved' && words !== 'gone') D.note(words, false); }).then(done, done);
  });

  // "+ New set of stories": a new empty white set, made by the Assistant and opened; the open set is saved first
  if (newSetBtn) newSetBtn.addEventListener('click', function(){
    if (busy || !D.design || !D.S || D.blocked) return;
    setBusy(true);
    var done = function(){ setBusy(false); };
    makeDesign({stamp: D.S.stamp, state: M.tidy(D.S.blank || {slides: 1, bg: '#ffffff', blocks: []})})
      .then(function(words){ if (words && words !== 'unsaved' && words !== 'gone') D.note(words, false); }).then(done, done);
  });

  // ---------- + New design, Save as template (the top row); Fill empty frames (the selection bar's first line) ----------
  var gNew = D.tools.group('g-new', '', 'tools-designs');
  // "+ Add slides" (carousel only; a story's "+ Add stories" is the one button there): before "+ New design", as hers
  var addBtn = null;
  if (!STORY) { addBtn = D.tools.button(gNew, DW.addSlides, 'add-slides'); addBtn.title = DW.addTitle; D.label(addBtn, DW.addSlides); }
  var newBtn = D.tools.button(gNew, DW.newDesign, 'new-design'); newBtn.title = DW.newTitle; D.label(newBtn, DW.newDesign);
  // v42 (Nicole, Dec 16: "there should also be like the ability to add a page... a blank page"): + Blank slide / story
  var blankBtn = D.tools.button(gNew, D.WORDS.blankSlide, 'blank-slide'); blankBtn.title = D.WORDS.blankTitle; D.label(blankBtn, D.WORDS.blankSlide);
  blankBtn.addEventListener('click', function(){ if (D.addBlankAtEnd) D.addBlankAtEnd(); });
  D.on('render', function(){ blankBtn.disabled = !!D.blocked; });
  var tplBtn = D.tools.button(gNew, DW.saveTpl, 'save-template');
  // Fill empty frames and its line: in the first line of the bar for the selected thing, shown only while there is
  // an empty frame to fill, so it takes no room (and moves nothing) when there is none
  var line = el('span', 'gline'); line.id = 'designs-line'; line.setAttribute('role', 'status');
  D.selbar.cap(line);
  var fillBtn = button(DW.fill(0), 'fill-holes'); fillBtn.title = DW.fillTitle; fillBtn.disabled = true; fillBtn.hidden = true;
  D.selbar.cap(fillBtn);
  function say(text){ D.say(line, text); }
  D.on('change', function(){ say(''); });
  fillBtn.addEventListener('click', function(){
    if (!D.st || D.blocked) return;
    var next = P.fill(D.st, D.S.photos, D.S.carousel);
    if (next === D.st) { say(DW.fillNone); return; }
    var left = P.holes(next).length;
    D.setState(next);
    say(left ? DW.fillSome(left) : '');         // said after the change, which wipes the line of the press before
  });
  D.on('render', function(){
    var k = P.holes(D.st).length;
    D.label(fillBtn, DW.fill(k));
    fillBtn.disabled = D.blocked || !k;
    fillBtn.hidden = !k;
    tplBtn.disabled = D.blocked;
    if (!busy) { newBtn.disabled = D.blocked; dupBtn.disabled = D.blocked; if (addBtn) addBtn.disabled = D.blocked; if (newSetBtn) newSetBtn.disabled = D.blocked; }
  });

  // the gallery
  var gallery = D.modals.make('gallery');
  var sheet = el('div', 'dz-sheet'); sheet.setAttribute('role', 'dialog'); sheet.setAttribute('aria-label', DW.galleryTitle);
  var top = el('div', 'dz-top'), head = el('div');
  var gHead = el('h2', '', DW.galleryTitle);
  head.appendChild(gHead);
  var gSub = el('p', 'hint'); gSub.id = 'gallery-sub'; head.appendChild(gSub);
  // "Where should it go?" (hers, v27): built once, hidden; filled in from the slide clicked last each time the window
  // opens, so it can never show a slide from another design or an earlier time (her stale "slide 8"). Hidden it is
  // really gone: the page's global [hidden] rule beats its display:flex (her lesson).
  var whereRow = el('div', 'dz-where'); whereRow.id = 'tpl-where'; whereRow.hidden = true;
  whereRow.appendChild(el('b', '', DW.where));
  var whereIn = {};
  [['before', ''], ['after', ''], ['end', DW.whereEnd]].forEach(function(x){
    var lab = el('label'), r = el('input'); r.type = 'radio'; r.name = 'tplw'; r.value = x[0]; r.id = 'tplw-' + x[0];
    var sp = el('span', '', x[1]); sp.id = 'tplw-' + x[0] + '-words';
    lab.appendChild(r); lab.appendChild(document.createTextNode(' ')); lab.appendChild(sp);
    whereRow.appendChild(lab); whereIn[x[0]] = {r: r, sp: sp};
  });
  head.appendChild(whereRow);
  var addAt = null;         // the slide (from 0) the row is about, while it shows
  var acts = el('div', 'dz-acts'), tickLabel = el('label', 'hint'), tick = el('input');
  tick.type = 'checkbox'; tick.id = 'gallery-fill'; tick.checked = true; tick.setAttribute('aria-label', DW.fillTick);
  tickLabel.appendChild(tick); tickLabel.appendChild(document.createTextNode(' ' + DW.fillTick));
  var gClose = button(DW.close, 'gallery-close');
  acts.appendChild(tickLabel); acts.appendChild(gClose);
  top.appendChild(head); top.appendChild(acts);
  var gLine = el('p', 'dz-say'); gLine.id = 'gallery-line'; gLine.setAttribute('role', 'status');
  sheet.appendChild(top); sheet.appendChild(gLine);
  var secs = {};
  // hers: Start fresh, Single slides (a carousel's only), Your templates, Starter templates
  var ADDING = false;       // the window is adding to this carousel (+ Add slides), not starting a new design
  [['fresh', DW.secFresh], ['singles', DW.secSingles], ['mine', DW.secMine], ['starters', DW.secStarters]].forEach(function(x){
    sheet.appendChild(el('div', 'dz-sec', x[1]));
    var g = el('div', 'dz-grid' + (x[0] === 'singles' ? ' dz-ones' : '')); g.id = 'gallery-' + x[0];
    sheet.appendChild(g);
    secs[x[0]] = g;
  });
  gallery.appendChild(sheet);
  var cards = [], cardShelf = null;
  // One card: a little picture of the layout, its name, what it holds, and Use (Add when it adds).
  // o.one: a single slide's small card (hers: the slide, its name, the button underneath).
  // o.rename(name) -> a promise: one of their own templates, whose name has a Rename link beside it.
  function card(box, name, sub, layout, start, o){
    o = o || {};
    var c = el('div', 'dz-card' + (o.one ? ' dz-one' : '')), pic = el('div', 'dz-pic'), cv = document.createElement('canvas');
    pic.appendChild(cv); c.appendChild(pic);
    var cap = el('div', 'dz-cap'), left = el('div'), nm = el('b', '', name);
    left.appendChild(nm); left.appendChild(el('small', '', sub));
    var word = STORY || ADDING ? DW.add : DW.use;
    var use = button(word, '', 'dz-use'); use.dataset.card = String(cards.length);
    use.setAttribute('aria-label', word + ': ' + name);
    cap.appendChild(left); cap.appendChild(use); c.appendChild(cap);
    if (o.rename) renameLink(left, nm, name, o.rename, function(v){ use.setAttribute('aria-label', word + ': ' + v); });
    box.appendChild(c);
    cards.push(start);
    // a story's little picture is taller (hers: 170 px), so a tall 9:16 grid can be seen. A long template's picture
    // fills its card's width (hers, v22: "it has a gap"): the card is on the page by now, so its width is known.
    var dpr = Math.min(2, window.devicePixelRatio || 1), room = o.one ? 0 : pic.clientWidth;
    var s = o.one ? Math.min(120 / M.H, 96 / M.W) : P.cardScale(layout.slides, Math.max(256, room), STORY ? 170 : 96);
    if (STORY && !o.one) pic.style.height = '170px';
    var w = Math.max(1, Math.round(layout.slides * M.W * s)), h = Math.max(1, Math.round(M.H * s));
    cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr);
    cv.style.width = w + 'px'; cv.style.height = h + 'px';
    // drawn by the same function that draws a saved slide, from the small copies of this shoot's photos.
    // A layout with words is shown without them at once, and with them when their fonts are in.
    var ctx = cv.getContext('2d'), out = cv.width / (layout.slides * M.W), sh = cardShelf;
    var draw = function(words){
      return D.paint.strip(ctx, layout, {out: out, cap: 's', soft: true, holes: true, seams: true, shelf: sh, text: words}).then(null, function(){});
    };
    if (layout.blocks.some(M.isText)) draw(false).then(function(){ draw(true); }); else draw(true);
  }
  // "Rename" beside one of their own templates' names (hers, v22): the name becomes a box; Return or a press
  // anywhere else saves it, Escape leaves the name as it was. The name only ever goes on the page as text.
  // A saved name is put back into this one card and no other card is drawn again: the press that ended the typing
  // may be on another card's Add or Rename, and a button made anew between that press and its release would
  // never get the click; the window also stays where it was scrolled to.
  function renameLink(left, nm, name, save, renamed){
    var link = el('button', 'dz-rn', DW.rename); link.type = 'button'; link.title = DW.rename;
    link.setAttribute('aria-label', DW.rename + ': ' + name);
    nm.after(link);
    link.addEventListener('click', function(){
      if (busy) return;
      var inp = el('input', 'dz-rnin'); inp.type = 'text'; inp.value = name; inp.maxLength = NAME_MAX; inp.autocomplete = 'off';
      inp.spellcheck = false; inp.setAttribute('aria-label', DW.renameLabel(name));
      nm.replaceWith(inp); link.remove();
      D.focus(inp); try { inp.select(); } catch (e) {}
      var done = false;
      var finish = function(ok){
        if (done) return;
        done = true;
        var v = cleanName(inp.value);
        var back = function(){ if (inp.isConnected) { inp.replaceWith(nm); nm.after(link); } };
        if (!(ok && v && v !== name)) { back(); return; }       // nothing changed: the name as it was
        inp.disabled = true;
        save(v).then(function(now){ return now; }, function(){ return ''; }).then(function(now){
          if (now) {
            name = now; nm.textContent = now;
            link.setAttribute('aria-label', DW.rename + ': ' + now);
            if (renamed) renamed(now);
          }
          // the keyboard goes back to this card's Rename, unless a press has taken it somewhere else meanwhile
          var a = document.activeElement, mine = inp.isConnected && (!a || a === document.body || a === inp);
          back();
          if (mine) D.focus(link);
        });
      };
      inp.addEventListener('keydown', function(e){
        if (e.key === 'Enter') { e.preventDefault(); finish(true); }
        else if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); finish(false); D.focus(link); }
      });
      inp.addEventListener('blur', function(){ finish(true); });
    });
  }
  // The new name is sent with the template's id and nothing else; the Assistant keeps the version before.
  function renameTemplate(t, v){
    var body = {kit: D.KIT, rename: t.id, name: v};
    if (STORY) body.kind = 'stories';
    return post('/design-template', body, 3).then(function(res){
      var j = res.j;
      if (j && Array.isArray(j.templates) && D.S) D.S.templates = j.templates;
      var ok = !!(j && j.ok);
      gLine.textContent = ok ? '' : ((j && j.words) || D.WORDS.cantReach);
      // the name as the Assistant saved it (tidied), for the card that asked; no card is drawn again
      var now = ok && j.template && typeof j.template.name === 'string' ? j.template.name : '';
      if (ok) t.name = now || v;
      return ok ? (now || v) : '';
    });
  }
  // the shoot's photos that are not in a story yet (what "Put this shoot's photos in the frames for me" fills from)
  function unused(){
    var u = M.used(D.st);
    return (D.S.photos || []).filter(function(p){ return !u[p.n]; });
  }
  function buildGallery(){
    var S = D.S, fill = tick.checked, adds = STORY || ADDING;
    // hers: the window's name and line say whether what is picked is added or starts a new design
    var title = ADDING ? DW.addGalleryTitle : DW.galleryTitle;
    gHead.textContent = title; sheet.setAttribute('aria-label', title);
    gSub.textContent = ADDING ? DW.addGallerySub : DW.gallerySub(S.name || '');
    // hers: the row shows only when adding, a slide was clicked in this design, and there is more than one slide;
    // After is the one ticked to start with
    var si = D.oneSlideAt ? D.oneSlideAt() : null, show = adds && D.st.blocks.length > 0 && si != null && D.st.slides > 1;
    whereRow.hidden = !show; addAt = show ? si : null;
    if (show) {
      whereIn.before.sp.textContent = DW.whereBefore(si + 1); whereIn.after.sp.textContent = DW.whereAfter(si + 1);
      whereIn.after.r.checked = true;
      gSub.textContent = DW.whereSub;
    }
    cards = [];
    if (cardShelf) D.paint.letGo(cardShelf, null);
    cardShelf = D.paint.shelf();
    Object.keys(secs).forEach(function(k){ secs[k].textContent = ''; });
    var blank = M.tidy(S.blank || {slides: 5, bg: '#ffffff', blocks: []});
    if (STORY) {
      // stories: each card says what would be ADDED; pressing Add puts it after the last story ({add, fill})
      card(secs.fresh, DW.blank, DW.blankSub(blank.slides), blank, function(){ return {add: M.copy(blank), fill: false}; });
      var ops = P.onePerStory(D.st, S.photos);
      card(secs.fresh, DW.onePer, DW.slidesSub(ops.slides), ops, function(){ return {add: P.onePerStory(D.st, S.photos), fill: false}; });
    } else if (ADDING) {
      // adding to a carousel (hers): one empty slide in the design's own background, or a slide each for the
      // photos not used yet, up to five
      var one1 = {slides: 1, bg: D.st.bg, blocks: []};
      card(secs.fresh, DW.blankSlide, DW.blankSlideSub, one1, function(){ return {add: {slides: 1, bg: D.st.bg, blocks: []}, fill: false}; });
      var per = P.onePerStory(D.st, S.photos); per.bg = D.st.bg;
      card(secs.fresh, DW.onePer, DW.slidesSub(per.slides), per, function(){ return {add: P.onePerStory(D.st, S.photos), fill: false}; });
    } else {
      card(secs.fresh, DW.blank, DW.blankSub(blank.slides), blank, function(){ return {stamp: S.stamp, state: blank}; });
      var one = P.onePerSlide(S.photos, S.carousel, S.slide_bg);
      card(secs.fresh, DW.onePer, DW.slidesSub(one.slides), one, function(){ return {}; });      // the Assistant makes this one itself
    }
    var tpl = function(box, t, from, o){
      if (!t || !t.template || !Array.isArray(t.template.blocks)) return;
      // a card that adds shows the layout with the photos not used yet, as Add would put them in
      var shown = adds ? (fill ? P.fill(P.fromTemplate(t.template, false), unused(), S.carousel) : P.fromTemplate(t.template, false))
                       : P.fromTemplate(t.template, fill, S.photos, S.carousel);
      // (hers: a card shows the layout on its own background even when adding, though a design has one background
      // and what is added sits on the design's)
      card(box, t.name || '', o && o.one ? '' : DW.tplSub(shown.slides, P.frames(shown), from), shown, adds ? function(){
        // (hers, v26: "My editing queue" names the text box its list goes in; it is filled in when it is added)
        return {add: P.fromTemplate(t.template, false), fill: tick.checked, queue: t.fill === 'queue' && typeof t.list === 'number' ? t.list : 0};
      } : function(){
        return {stamp: S.stamp, state: P.fromTemplate(t.template, tick.checked, S.photos, S.carousel)};
      }, o);
    };
    // hers (v36): the sets the Assistant names under "top" (a story's Editorial borders) sit in Start with, after One
    // photo per story, not with the starters
    var TOP = {};
    (S.top || []).forEach(function(id){ TOP[id] = 1; });
    (S.starters || []).forEach(function(t){ if (t && TOP[t.id]) tpl(secs.fresh, t, ''); });
    if (secs.singles) (S.singles || []).forEach(function(t){ tpl(secs.singles, t, '', {one: true}); });
    if (!(S.templates || []).length) secs.mine.appendChild(el('p', 'hint', DW.noneYet));
    (S.templates || []).forEach(function(t){
      tpl(secs.mine, t, typeof t.from === 'string' ? t.from : '', {rename: function(v){ return renameTemplate(t, v); }});
    });
    (S.starters || []).forEach(function(t){ if (!(t && TOP[t.id])) tpl(secs.starters, t, ''); });
  }
  function closeGallery(){ D.modals.close(gallery); }
  // adding: true from "+ Add slides". With nothing on the design yet it is "+ New design" (hers).
  function openGallery(adding, from){
    if (busy || !D.S || !D.design || D.blocked) return;
    ADDING = !STORY && adding === true && D.st.blocks.length > 0;
    gLine.textContent = '';
    sheet.classList.remove('dz-busy');
    D.modals.open(gallery, function(){
      // closed while a new design was still being asked for: that press is given up on, and the buttons work again
      if (busy) { giveUp(); setBusy(false); sheet.classList.remove('dz-busy'); }
      if (cardShelf) { D.paint.letGo(cardShelf, null); cardShelf = null; }
      Object.keys(secs).forEach(function(k){ secs[k].textContent = ''; });
      D.focus(from);
    });
    buildGallery();
    sheet.scrollTop = 0;
    D.focus(gClose);
    // The cards are drawn again only when the templates themselves came back different (all this window shows of what
    // is asked for). Not for the open design's own line in the list: its save lands a moment after a change, and an
    // answer asked for by an earlier opening can come in after a later one. Either would make the buttons anew under
    // a press, and a button made anew between a press and its release loses that press.
    var had = JSON.stringify(D.S.templates || []);
    refresh().then(function(any){
      // (refresh says false when it gave up: then nothing is drawn again, as before)
      var changed = !!any && !!D.S && JSON.stringify(D.S.templates || []) !== had;
      // (not while a name is being typed into a card: the card would be drawn again under the typing)
      if (changed && D.modals.isOpen(gallery) && !busy && !sheet.querySelector('.dz-rnin')) buildGallery();
    });
  }
  newBtn.addEventListener('click', function(){ openGallery(false, newBtn); });
  if (addBtn) addBtn.addEventListener('click', function(){ openGallery(true, addBtn); });
  gClose.addEventListener('click', closeGallery);
  tick.addEventListener('change', function(){ if (D.modals.isOpen(gallery) && !busy) buildGallery(); });
  sheet.addEventListener('click', function(e){
    var bt = e.target.closest ? e.target.closest('button.dz-use') : null;
    if (!bt || busy || bt.disabled) return;
    var start = cards[Number(bt.dataset.card)];
    if (!start) return;
    if (STORY || ADDING) {
      // stories, and "+ Add slides": what was picked goes after the last one, in one Undo step; nothing there is
      // replaced, and the design saves itself as always
      if (!D.st || D.blocked) return;
      var pick = start();
      // where it goes (hers, v27): before or after the slide clicked last, or at the end; at a spot a photo stretches
      // across it goes at the end, and the line under the slides says so
      var at = null;
      if (!whereRow.hidden && addAt != null) {
        var w = whereIn.before.r.checked ? 'before' : whereIn.after.r.checked ? 'after' : 'end';
        at = w === 'before' ? addAt : w === 'after' ? addAt + 1 : null;
      }
      var put = function(add){
        var r = P.addStories(D.st, M.tidy(add), {fill: pick.fill, photos: D.S.photos, carousel: D.S.carousel, at: at});
        if (r.why) { gLine.textContent = r.why === 'tooMany' ? D.WORDS.tooMany(r.adds, r.max, r.have) : (D.WORDS[r.why] || ''); return; }
        D.setState(r.st, {sel: null, adjust: false});
        closeGallery();
        D.revealSlide(r.first);
        if (r.fell) D.say($('slides-line'), D.WORDS.acrossEnd);
      };
      if (pick.queue) {
        // "My editing queue": the shoots waiting in the editing queue, in its order, as they named them. Asked for
        // now, so the story says what the queue says today; when it can't be read the window stays, with the reason.
        setBusy(true);
        sheet.classList.add('dz-busy');
        gLine.textContent = '';
        var mine = making;
        var over = function(){ setBusy(false); sheet.classList.remove('dz-busy'); };
        fetch('/design-queue', {cache: 'no-store'})
          .then(function(r){ return r.json(); })
          .then(function(j){
            if (mine !== making || !D.modals.isOpen(gallery)) return;        // the window was closed meanwhile
            over();
            if (!j || !j.ok || !Array.isArray(j.names)) { gLine.textContent = (j && j.words) || DW.queueCant; return; }
            if (!D.st || D.blocked) return;
            put(P.fillQueue(pick.add, j.names, pick.queue, j.count));
          }, function(){ if (mine !== making || !D.modals.isOpen(gallery)) return; over(); gLine.textContent = DW.queueCant; });
        return;
      }
      put(pick.add);
      return;
    }
    setBusy(true);
    sheet.classList.add('dz-busy');
    gLine.textContent = DW.making;
    var done = function(){ setBusy(false); sheet.classList.remove('dz-busy'); };
    makeDesign(start()).then(function(words){
      if (words === 'gone') return false;       // given up on (the gallery was closed): another press may be at work by now
      if (!words || words === 'unsaved') { closeGallery(); return true; }
      gLine.textContent = words;          // it could not be made: the gallery stays, with the reason
      return true;
    }).then(function(mine){ if (mine) done(); }, done);
  });

  // Save as template
  var tplModal = D.modals.make('tpl-dialog');
  var tSheet = el('div', 'dz-sheet dz-small'); tSheet.setAttribute('role', 'dialog'); tSheet.setAttribute('aria-label', DW.tplTitle);
  tSheet.appendChild(el('h2', '', DW.tplTitle));
  tSheet.appendChild(el('p', 'hint', DW.tplHint));
  var tRow = el('div', 'dz-fields');
  var tName = el('input', 'dz-in'); tName.type = 'text'; tName.id = 'tpl-name'; tName.maxLength = NAME_MAX; tName.autocomplete = 'off';
  tName.placeholder = DW.tplName; tName.setAttribute('aria-label', DW.tplName);
  var tSave = button(DW.tplSave, 'tpl-save', 'main'), tCancel = button(DW.cancel, 'tpl-cancel');
  tRow.appendChild(tName); tRow.appendChild(tSave); tRow.appendChild(tCancel);
  var tLine = el('p', 'dz-say'); tLine.id = 'tpl-line'; tLine.setAttribute('role', 'status');
  tSheet.appendChild(tRow); tSheet.appendChild(tLine);
  tplModal.appendChild(tSheet);
  var tBusy = false;
  tplBtn.addEventListener('click', function(){
    if (!D.st || !D.design || D.blocked) return;
    var empty = !D.st.blocks.length;
    tName.value = D.design.name || '';
    tName.disabled = empty; tSave.disabled = empty;
    tCancel.textContent = empty ? DW.close : DW.cancel;
    tLine.textContent = empty ? DW.tplEmpty : '';
    D.modals.open(tplModal, function(){ D.focus(tplBtn); });
    if (empty) D.focus(tCancel); else { D.focus(tName); try { tName.select(); } catch (e) {} }
  });
  tCancel.addEventListener('click', function(){ D.modals.close(tplModal); });
  function saveTemplate(){
    if (tBusy || tSave.disabled || !D.st) return;
    var name = cleanName(tName.value);
    if (!name) { tLine.textContent = DW.nameBad; return; }
    tBusy = true; tSave.disabled = true; tLine.textContent = '';
    // the layout as it is on the page now; the Assistant takes the photos out and numbers the frames
    var tb = {kit: D.KIT, token: newToken('t'), name: name, state: D.st};
    if (STORY) tb.kind = 'stories';
    post('/design-template', tb, 3).then(function(res){
      var j = res.j;
      tBusy = false;
      if (j && j.ok) {
        if (Array.isArray(j.templates) && D.S) D.S.templates = j.templates;
        tLine.textContent = j.words || '';
        tName.disabled = true;
        tCancel.textContent = DW.close;         // saved: nothing more to do here but close
        D.focus(tCancel);
        return;
      }
      tSave.disabled = false;
      tLine.textContent = (j && j.words) || D.WORDS.cantReach;
    });
  }
  tSave.addEventListener('click', saveTemplate);
  tName.addEventListener('keydown', function(e){ if (e.key === 'Enter') { e.preventDefault(); saveTemplate(); } });

  // Stories: a shoot whose stories have nothing on them yet opens on the Add stories window (hers), once a page
  var asked = false;
  D.on('design', function(){
    // ("+ New set of stories" and My story sets open a set while the page is busy making or opening it, so the window
    // is not thrown open over a new empty set: hers does not open it there either)
    if (!STORY || asked || !D.st || D.st.blocks.length || D.st.slides > 1) return;
    asked = true;
    Promise.resolve().then(function(){ if (!D.modals.any() && !D.blocked) newBtn.click(); });
  });

  D.designs = {refresh: refresh, cleanName: cleanName, closePops: closePops};
})();
"""

# The styles of the designs part: the name box, the pop-up lists, the sheets over the page, the gallery's cards.
DESIGN_DESIGNS_CSS = """
.dz-name{font:600 14px/1.2 var(--sans);width:200px;max-width:100%;border:1px solid var(--line);border-radius:8px;padding:4px 8px;background:#fff;color:var(--ink)}
.dz-name:focus,.dz-in:focus{outline:2px solid var(--sel);outline-offset:-1px}
.tb.dz-strong{font-weight:600;max-width:260px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.dz-popwrap{position:relative;display:inline-flex;max-width:100%}
.dz-pop{position:absolute;top:calc(100% + 6px);left:0;z-index:30000;width:330px;max-width:calc(100vw - 24px);background:var(--panel);border:1px solid var(--line);border-radius:12px;box-shadow:0 8px 28px rgba(0,0,0,.18);padding:8px}
.dz-pop[hidden]{display:none}
.dz-pophead{font:600 11px/1.3 var(--sans);color:var(--soft);text-transform:uppercase;letter-spacing:.06em;padding:4px 8px 6px}
.dz-list{max-height:340px;overflow-y:auto;overscroll-behavior:contain}
.dz-item{display:block;width:100%;text-align:left;border:0;background:none;padding:8px;border-radius:8px;cursor:pointer;color:var(--ink);font:400 14px/1.35 var(--sans);text-decoration:none}
.dz-item:hover{background:var(--chip)}
.dz-item:focus-visible{outline:2px solid var(--sel);outline-offset:-2px}
.dz-item.cur{background:var(--chip);box-shadow:inset 3px 0 0 var(--sel)}
.dz-item b{display:block;font-weight:600;overflow-wrap:anywhere}
.dz-item small{color:var(--soft);font-size:12.5px}
.dz-where{display:flex;align-items:center;gap:14px;flex-wrap:wrap;margin:8px 0 4px;padding:9px 12px;border-radius:10px;background:var(--bg);border:1px solid var(--line);font-size:13.5px}
.dz-where label{display:inline-flex;align-items:center;gap:5px;cursor:pointer}
.dz-modal{position:fixed;top:0;right:0;bottom:0;left:0;z-index:20000;background:rgba(20,22,30,.72);display:flex;align-items:center;justify-content:center;padding:16px}
.dz-modal[hidden]{display:none}
.dz-sheet{background:var(--panel);color:var(--ink);border:1px solid var(--line);border-radius:14px;width:1040px;max-width:100%;max-height:92vh;overflow:auto;overscroll-behavior:contain;padding:18px 20px;box-shadow:0 10px 40px rgba(0,0,0,.4)}
.dz-sheet.dz-small{width:500px}
.dz-sheet h2{margin:0 0 4px;font:600 19px/1.3 var(--sans)}
.dz-sheet .hint{font-size:13.5px}
.dz-top{display:flex;justify-content:space-between;align-items:flex-start;gap:10px 14px;flex-wrap:wrap}
.dz-top>div:first-child{flex:1 1 300px;min-width:0}
.dz-acts{display:flex;flex:0 1 auto;gap:10px;align-items:center;flex-wrap:wrap}
.dz-say{min-height:20px;margin:6px 0 2px;font-size:13.5px;line-height:20px;color:var(--accent-d)}
/* the Add slides / New design window's line stays in sight however far the window is scrolled: a press on a card far
   down (Add at 20 slides, a template that could not be made, a rename refused) must show its answer */
#gallery-line:not(:empty){position:sticky;top:0;z-index:3;background:var(--panel);box-shadow:0 0 0 6px var(--panel),0 7px 0 0 var(--line)}
.dz-sec{font:600 12px/1.3 var(--sans);color:var(--soft);text-transform:uppercase;letter-spacing:.06em;margin-top:10px}
.dz-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:12px;margin:6px 0 12px}
@media(max-width:520px){.dz-grid{grid-template-columns:1fr}.dz-sheet{padding:14px}}
.dz-card{border:1px solid var(--line);border-radius:12px;padding:10px;background:var(--bg);display:flex;flex-direction:column;gap:8px;min-width:0}
.dz-pic{height:96px;display:flex;align-items:center;overflow:hidden;border-radius:6px;background:var(--line)}
.dz-pic canvas{display:block;flex:none}
.dz-cap{display:flex;justify-content:space-between;align-items:center;gap:8px}
.dz-cap b{display:block;font-weight:600;overflow-wrap:anywhere}
.dz-cap small{color:var(--soft);font-size:12.5px}
.dz-busy .dz-use{opacity:.4;pointer-events:none}
/* a tight row: "Duplicate design" is "Duplicate" (the word before the name box is left out too, in the page's own styles) */
@media(min-width:1024px) and (max-width:1179px){.dz-wide{display:none}}
/* ours (v42): from 1024 to 1279 px the design's row has no room for her + Blank slide (it wrapped to two rows and pushed
   the photos' heading out of sight); the dashed Blank slide spot after the last slide does the same there */
@media(min-width:1024px) and (max-width:1279px){#blank-slide{display:none}}
/* Rename, beside one of their own templates' names (hers, v22) */
.dz-rn{margin-left:6px;border:0;background:none;padding:0;font:600 11.5px/1.2 var(--sans);color:var(--accent-d);cursor:pointer;text-decoration:underline}
.dz-rn:focus-visible{outline:2px solid var(--sel);outline-offset:2px}
.dz-cap b{display:inline}
.dz-cap small{display:block}
.dz-rnin{font:600 14px/1.2 var(--sans);padding:3px 6px;border:1px solid var(--line);border-radius:6px;width:100%;max-width:220px;background:#fff;color:var(--ink)}
.dz-rnin:focus{outline:2px solid var(--sel);outline-offset:-1px}
/* single slides: small cards, the slide, its name and the button underneath (hers, v22) */
.dz-grid.dz-ones{grid-template-columns:repeat(auto-fill,minmax(112px,1fr))}
.dz-card.dz-one{padding:8px;gap:6px}
.dz-card.dz-one .dz-pic{height:auto;justify-content:center;background:transparent}
.dz-card.dz-one .dz-cap{flex-direction:column;align-items:stretch;text-align:center;gap:5px;flex:1;justify-content:space-between}
.dz-card.dz-one .dz-cap small{display:none}
.dz-card.dz-one .dz-cap b{font-size:12.5px;line-height:1.25}
.dz-card.dz-one .dz-use{width:100%}
.dz-in{font:400 14px/1.3 var(--sans);border:1px solid var(--line);border-radius:8px;padding:8px 9px;background:#fff;color:var(--ink);width:240px;max-width:100%}
.dz-fields{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-top:12px}
"""
