#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""

DESIGN_CORE_JS = r"""
(function(){
  'use strict';
  var M = window.DesignModel;
  var KIT = document.body.dataset.kit, Q = 'kit=' + encodeURIComponent(KIT);
  var STORY = M.KIND === 'stories', KQ = STORY ? '&kind=stories' : '';
  var $ = function(id){ return document.getElementById(id); };
  var el = function(tag, cls, text){ var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };

  var WORDS = {
    saved: 'Saved', saving: 'Saving...', retry: 'Not saved yet. Trying again...',
    notSaved: 'Not saved', needsReload: 'Needs reload',
    cantReach: 'Could not reach the Assistant. Tell the Assistant in the chat instead.',
    newer: 'This design was changed somewhere else. Here\'s the newest.',
    photosChanged: 'The photos in this shoot changed since this page opened.',
    reload: 'Reload',
    addTitle: 'Opens a box where you choose more photos for this shoot',
    cantRead: 'Can’t read this photo right now',
    missing: 'Some photos can’t be read right now. Is the drive plugged in?',
    prep: function(made, total){ return 'Getting your photos ready: ' + made + ' of ' + total; },
    dropped: function(k){ return k === 1 ? '1 photo is no longer in this shoot, so its frame is empty now.' : k + ' photos are no longer in this shoot, so their frames are empty now.'; },
    slide: function(k){ return 'Slide ' + k; },
    namePhoto: function(n, k){ return 'Photo ' + n + ' on slide ' + k; },
    nameHole: function(k){ return 'Empty frame on slide ' + k; },
    nameText: function(words, k){ return 'Text on slide ' + k + (words ? ': ' + words : ''); },
    dropHere: 'Drop a photo',
    allPhotos: function(k){ return 'All ' + k + (k === 1 ? ' photo' : ' photos'); },
    intoFrame: 'Put it in this frame',
    ontoSlide: function(k){ return 'Add it to slide ' + k; },
    swapFrame: 'Swap it for this photo',
    newSlideHere: 'New slide here',
    newSlideEnd: 'Drop it here for a new slide',
    blankSlide: '+ Blank slide', blankSpot: 'Blank slide', blankTitle: 'Add a blank slide at the end',
    copied: function(k, text){ return k > 1 ? 'Copied ' + k + ' things' : text ? 'Copied the text' : 'Copied'; },
    pasted: function(k){ return k > 1 ? 'Pasted ' + k + ' things' : 'Pasted'; },
    hintNone: 'Click a photo on the slides to change it. Drag photos from below onto the slides.',
    hintPhoto: function(n){ return 'Photo ' + n + '. Drag to move it, or pull a corner to resize (hold Shift to keep its shape). Double-click to move the photo inside its frame.'; },
    hintInside: function(n){ return 'Drag to move photo ' + n + ' inside its frame, and turn the wheel to zoom. Click outside it when you’re done.'; },
    hintHole: 'An empty frame. Click a photo below, or drag one onto it, to fill it.',
    hintOther: 'A text box. Drag to move it.',
    inside: 'Reposition', insideDone: 'Done moving',
    whole: 'Fit photo in frame', takeOut: 'Remove photo',
    wholeTitle: 'Shrink the frame to the photo\'s own shape, so the whole photo shows with space around it',
    wholeDone: 'The whole photo shows now, with space around it. Undo puts the crop back.',
    last: function(k){ return 'Slide ' + k + ' still has something on it. Move it or remove it first.'; },
    wide: 'Something is wider than the slides that would be left. Make it smaller first.',
    max: 'Instagram allows up to 20 slides.',
    small: 'This photo is too small for a border.',
    many: 'A design holds up to 80 photos and text boxes. Remove one first.',
    full: 'Every slide has a photo, and 20 slides is as many as Instagram allows. Drag this photo onto a frame to put it there instead.',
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
    saveOne: 'Save just this slide', saveOneTitle: 'Save only the slide this is on, as its own picture',
    moved: function(n, k){ return 'Moved ' + (n > 1 ? n + ' slides (they share a photo)' : 'slide ' + k) + '. Undo moves it back.'; },
    acrossEnd: 'A photo stretches across that spot, so I added it at the end instead.',
    tooMany: function(adds, max, have){ return 'That adds ' + adds + (adds === 1 ? ' slide' : ' slides') + ', and Instagram allows ' + max + '. You have ' + have + '. Remove some first, or pick something smaller.'; },
    selN: function(n){ return n + ' selected'; },
    even: 'Even them out', evenTitle: 'Lay them out tidily on their slide, every photo whole',
    sameSize: 'Same size', sameTitle: 'Make them the same width as the last one you clicked',
    tops: 'Line up tops', removeThem: 'Remove them', done: 'Done',
    manyHint: 'Shift-click a photo to add it or take it out. Drag any of them to move them all.',
    evened: 'Evened out, every photo whole. Undo puts them back.',
    samed: 'Same size. Undo puts them back.',
    lined: 'Lined up. Undo puts them back.',
    removedThem: 'Removed. Undo brings them back.',
    bigger: 'See it bigger', biggerN: function(n){ return 'See photo ' + n + ' bigger'; },
    viewPrev: 'Previous photo', viewNext: 'Next photo', viewLabel: 'Photo, bigger',
    viewNum: function(n){ return '#' + n; }, viewUsed: 'already in this design',
    viewUse: 'Use this photo', viewPut: 'Put it in the selected frame', viewClose: 'Close'
  };
  function storyText(s){
    return String(s).replace(/\+ New carousel/g, '+ Add stories').replace(/Carousel folder/g, 'Stories folder')
      .replace(/\bslides\b/g, 'stories').replace(/\bSlides\b/g, 'Stories').replace(/\bslide\b/g, 'story').replace(/\bSlide\b/g, 'Story');
  }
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
    if (own) Object.keys(own).forEach(function(k){ if (!Object.prototype.hasOwnProperty.call(table, k)) table[k] = own[k]; });
    return table;
  }
  if (STORY) storyWords(WORDS, {
    max: 'A set holds up to 40 stories.',
    full: 'Every story has a photo, and 40 stories is as many as a set holds. Drag this photo onto a frame to put it there instead.',
    most: 'That\'s the most Instagram allows (40 stories). Remove one first.'
  });
  var PAGE = (Math.random().toString(36).slice(2, 12) + Date.now().toString(36)).replace(/[^a-z0-9]/g, '');

  var D = window.Designer = {
    M: M, KIT: KIT, Q: Q, KQ: KQ, STORY: STORY, WORDS: WORDS, $: $, el: el, storyWords: function(t, own){ return STORY ? storyWords(t, own) : t; },
    S: null,
    by: {},
    design: null,
    st: null,
    sel: null,
    multi: [],
    adjust: false,
    scale: 230 / M.W,
    blocked: false,
    blockTypes: {}, hints: {}, quiet: []
  };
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

  var hist = M.history();
  var fut = [];
  function setSel(id){
    var b = id == null || !D.st ? null : M.find(D.st, id), nid = b ? b.id : null;
    if (nid !== D.sel) D.adjust = false;
    D.sel = nid;
  }
  function pruneMulti(){
    if (!D.multi.length) return;
    D.multi = D.st ? D.multi.filter(function(id){ return !!M.find(D.st, id); }) : [];
    if (D.multi.length < 2) D.multi = [];
  }
  D.select = function(id, o){
    if (!D.st) return;
    setSel(id);
    D.multi = o && Array.isArray(o.multi) ? o.multi.slice() : [];
    pruneMulti();
    if (o && 'adjust' in o) D.adjust = !!o.adjust && D.sel != null;
    D.render();
  };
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
    if (gone) D.sel = null;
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
  D.startedFrom = function(st){
    if (!D.st || D.blocked || hist.size()) return;
    hist.push({st: JSON.stringify(M.tidy(st)), sel: null}, null); fut = [];
    D.render();
  };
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

  function status(text, bad){
    var s = $('d-status'), t = $('d-trouble');
    s.textContent = bad ? WORDS.notSaved : (text || '');
    s.classList.toggle('bad', !!bad);
    t.textContent = bad ? (text || '') : '';
    t.hidden = !(bad && text);
  }
  function flag(word){
    var s = $('d-status'), t = $('d-trouble');
    s.textContent = word; s.classList.add('bad');
    t.textContent = ''; t.hidden = true;
  }
  function note(text, reload){
    var n = $('d-note'); n.textContent = '';
    if (!text) { n.hidden = true; return; }
    n.appendChild(el('span', '', text));
    if (reload) { var b = el('button', D.blocked ? 'tb main' : 'tb', WORDS.reload); b.type = 'button'; b.id = 'd-reload'; b.addEventListener('click', function(){ location.reload(); }); n.appendChild(b); }
    n.hidden = false;
  }
  function reach(text){ var a = $('l-reach'); a.textContent = text || ''; a.hidden = !text; }
  function topLines(){
    var S = D.S, a = $('l-missing'), b = $('l-dropped'), c = $('prep');
    var miss = S.photos.some(function(p){ return p.missing; });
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

  var rev = 0;
  var saving = false, dirty = false, timer = null, retryT = null, waiters = [];
  var SOFT = {many: 1, long: 1, font: 1, name: 1, ask: 1};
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
    note('');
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
        if (r.status >= 500) return r.json().then(null, function(){ return null; }).then(function(j){
          if (j && j.why === 'drive' && j.words) return {code: r.status, j: j};
          throw new Error('no answer');
        });
        return r.json().then(function(j){ return {code: r.status, j: j}; });
      })
      .then(function(res){
        saving = false;
        var j = res.j || {};
        if (!D.design || D.design.id !== id) { if (dirty) send(); else settle(); return; }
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
          dirty = true;
          status(j.words, true);
          retryT = setTimeout(send, 2000);
          settle(false);
          return;
        }
        if (res.code === 404 && j.why !== 'design') {
          dirty = true;
          status(j.words || WORDS.cantReach, true);
          retryT = setTimeout(send, 2000);
          return;
        }
        dirty = true;
        flag(WORDS.notSaved);
        note(j.words || WORDS.cantReach, !SOFT[j.why]);
        settle(false);
      })
      .catch(function(){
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
  document.addEventListener('visibilitychange', function(){ if (document.hidden && dirty && !saving) send(); });
  window.addEventListener('pagehide', function(){
    if (!D.st || D.blocked || (!dirty && !saving)) return;
    try { navigator.sendBeacon('/design', new Blob([JSON.stringify(body())], {type: 'application/json'})); } catch (e) {}
  });

  function takeDesign(d){
    D.design = {id: d.id, name: d.name, set: d.set || null, unfinished: !!d.unfinished, dropped: d.dropped || 0};
    D.design.ask = typeof d.ask === 'string' ? d.ask : '';
    D.design.likes = typeof d.likes === 'string' ? d.likes : '';
    rev = d.rev;
    D.st = M.tidy(d.state);
    hist.clear(); fut = [];
    D.sel = null; D.multi = []; D.adjust = false; dirty = false;
    clearTimeout(timer); clearTimeout(retryT);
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
    var kl = $('kitlink');
    if (j.kit_page) kl.href = '/content/' + encodeURIComponent(KIT) + '/Post%20kit.html';
    kl.hidden = true;
    D.emit('adopt', {rebuild: rebuild});
    takeDesign(j.design);
    if (topLines()) poll();
  }
  D.takePhotos = function(j){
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
      status(STORY && j.design && j.design.untouched ? '' : WORDS.saved);
    }).catch(function(){
      reach(WORDS.cantReach);
      setTimeout(start, 2000);
    });
  }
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

  D.points = !!document.getElementById('kpStrip');
  function kpPost(to, body){
    return fetch(to, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)}).then(function(r){ return r.json(); });
  }
  D.askPhotos = function(need){
    return kpPost('/design-photos', {kit: KIT, kind: STORY ? 'stories' : 'carousel', need: need}).then(function(j){ return (j && j.ok && j.gate) || null; }, function(){ return null; });
  };
  D.takeVersions = function(){ return kpPost('/box-open', {what: 'accept', kit: KIT}); };
  D.refreshPhotos = function(){
    if (!D.design || !D.S || D.blocked) return Promise.resolve(false);
    var id = D.design.id;
    return getState(id).then(function(j){
      if (!j || !j.ok || !D.S || D.blocked || !D.design || D.design.id !== id) return false;
      if (j.stamp !== D.S.stamp) {
        if (!D.save.idle()) return false;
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

  D.label = function(b, words){ if (b.textContent !== words) b.textContent = words; if (b.getAttribute('aria-label') !== words) b.setAttribute('aria-label', words); };
  D.tools = {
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
    group: function(id, label, when){
      var rows = $('selrows'), g = el('div', 'group needsel'); g.id = id;
      if (label) g.appendChild(el('span', 'lbl', label));
      var all = $('sel-all');
      if (all && id !== 'sel-all') rows.insertBefore(g, all); else rows.appendChild(g);
      selGroups.push({el: g, when: when});
      return g;
    },
    button: function(group, text, act, title){ var b = el('button', 'tb', text); b.type = 'button'; b.dataset.a = act; if (title) { b.title = title; b.setAttribute('aria-label', text); } group.appendChild(b); return b; },
    cap: function(node, where){ var c = $('selcap'); if (where === 'line') c.insertBefore(node, $('selline')); else c.appendChild(node); return node; },
    line: function(text){ D.say($('selline'), text); }
  };
  D.say = function(e, text){ text = text || ''; if (e.textContent !== text) e.textContent = text; if (text) e.title = text; else e.removeAttribute('title'); };
  D.on('render', function(){
    var b = D.selected(), kind = b ? D.typeOf(b) : 'photo';
    $('selbar').classList.toggle('off', !b);
    selGroups.forEach(function(g){ g.el.hidden = !b || !g.when(kind, b); g.el.inert = !b; if (b) g.el.removeAttribute('aria-disabled'); else g.el.setAttribute('aria-disabled', 'true'); });
    var hint = D.hints[b ? kind : 'none'], h = $('selhint'), words = hint ? hint(b) : '';
    h.textContent = words;
    h.title = words;
  });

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
  D.focus = function(e){ if (!e || !e.focus) return; try { e.focus({preventScroll: true}); } catch (x) { try { e.focus(); } catch (y) {} } };

  D.start = start;
})();
"""
