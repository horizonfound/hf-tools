#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""

DESIGN_LIKES_CSS = """
.sv-in>.lk-wrap{margin-left:auto;position:relative}
.lk-btn{border:0!important;background:none!important;box-shadow:none!important;padding:6px 2px!important;color:var(--soft);font-weight:500;display:inline-flex;align-items:center;gap:7px;cursor:pointer}
.lk-btn:hover,.lk-btn[aria-expanded=true]{color:var(--ink)}
.lk-btn::after{content:'';width:6px;height:6px;border-right:1.5px solid currentColor;border-bottom:1.5px solid currentColor;transform:translateY(-2px) rotate(45deg);transition:transform .15s}
.lk-btn[aria-expanded=true]::after{transform:translateY(1px) rotate(-135deg)}
.lk-box{position:absolute;right:0;bottom:calc(100% + 10px);width:min(460px,calc(100vw - 32px));padding:12px 14px;border:1px solid var(--line);border-radius:12px;background:var(--panel);box-shadow:0 10px 30px -10px rgba(31,36,48,.45);z-index:30}
.lk-box[hidden]{display:none}
.lk-box label{display:block;font-size:13.5px}
.lk-box label b{font-weight:600}
.lk-box .ask-ex{display:block;color:var(--soft);font-size:12.5px;margin-top:3px}
.lk-box textarea{display:block;width:100%;box-sizing:border-box;margin:6px 0 8px;font:400 14px/1.4 var(--sans);padding:8px 10px;border:1px solid var(--line);border-radius:8px;background:#fff;color:var(--ink);resize:vertical}
.lk-box textarea:focus{outline:2px solid var(--sel);outline-offset:-1px}
"""

DESIGN_LIKES_JS = r"""
(function(){
  'use strict';
  var D = window.Designer, $ = D.$;
  var btn = $('lk-btn'), box = $('lk-box');
  if (!btn || !box) return;
  var note = $('lk-note'), words = $('lk-words'), copyBtn = $('lk-copy');
  var LINE = words.getAttribute('data-line'), COPY = copyBtn.textContent, MAX = Number(note.getAttribute('maxlength')) || 600;
  function likes(){ return (D.design && typeof D.design.likes === 'string') ? D.design.likes : ''; }
  function show(){ words.textContent = LINE.replace('{shoot}', (D.S && D.S.name) || 'this shoot'); }
  D.save.fields.push(function(body){ if (D.design && typeof D.design.likes === 'string') body.likes = D.design.likes; });
  btn.addEventListener('click', function(){
    box.hidden = !box.hidden;
    btn.setAttribute('aria-expanded', box.hidden ? 'false' : 'true');
    if (box.hidden) return;
    note.value = likes(); show(); D.focus(note);
  });
  document.addEventListener('keydown', function(e){ if (e.key === 'Escape' && !box.hidden) { box.hidden = true; btn.setAttribute('aria-expanded', 'false'); } });
  note.addEventListener('input', function(){
    if (!D.design || D.blocked) return;
    var v = note.value.trim().slice(0, MAX);
    if (v === likes()) return;
    D.design.likes = v;
    D.save.queue();
  });
  var first = true;
  D.on('design', function(){
    if (document.activeElement !== note) note.value = likes(); show();
    if (first && likes()) { box.hidden = false; btn.setAttribute('aria-expanded', 'true'); }
    first = false;
  });
  D.on('render', function(){ note.disabled = !!D.blocked; });
  var backT = null;
  copyBtn.addEventListener('click', function(){
    try {
      var a = document.createElement('textarea');
      a.value = words.textContent; a.setAttribute('readonly', ''); a.style.cssText = 'position:fixed;left:0;top:0;opacity:0';
      document.body.appendChild(a); a.select(); document.execCommand('copy'); a.remove();
    } catch (e) {}
    copyBtn.textContent = 'Copied';
    clearTimeout(backT); backT = setTimeout(function(){ copyBtn.textContent = COPY; }, 1500);
  });
  show();
})();
"""

DESIGN_ASK_JS = r"""
(function(){
  'use strict';
  var D = window.Designer, $ = D.$;
  var btn = $('ask-pick'), box = $('ask-box');
  if (!btn || !box) return;
  var note = $('ask-note'), words = $('ask-words'), copyBtn = $('ask-copy'), said = $('ask-said');
  var AW = D.WORDS.ask = {
    line: words.textContent,
    forShoot: function(shoot){ return ' for ' + shoot; }, withNote: ', and follow my note',
    copy: copyBtn.textContent, copied: 'Copied',
    arrived: D.STORY ? 'The Assistant’s pick is in your stories.' : 'The Assistant’s pick is in your slides.'
  };
  var MAX = Number(note.getAttribute('maxlength')) || 600;
  var WATCH = 10 * 60 * 1000, EVERY = 4000;

  function shoot(){ return (D.S && D.S.name) || 'this shoot'; }
  function ask(){ return (D.design && typeof D.design.ask === 'string') ? D.design.ask : ''; }
  var LIBN = words.getAttribute('data-lib-note'), LIBP = words.getAttribute('data-lib-plain');
  function postName(){ return (D.S && D.S.post_name) || ''; }
  function line(){
    if (LIBN && LIBP) {
      var n = ask().trim();
      if (n) return LIBN.replace('{note}', n.replace(/\s+/g, ' '));
      return LIBP.replace('{name}', postName() || shoot());
    }
    return AW.line + AW.forShoot(shoot()) + (ask().trim() ? AW.withNote : '');
  }
  function show(){ words.textContent = line(); }

  D.save.fields.push(function(body){ if (D.design && typeof D.design.ask === 'string') body.ask = D.design.ask; });

  var okRow = $('ask-okrow'), okBtn = $('ask-ok'), saved = $('ask-saved'), text = $('ask-text'), check = $('ask-check'), editBtn = $('ask-edit');
  function seal(on){
    on = !!on && !!ask().trim();
    note.hidden = okRow.hidden = on; saved.hidden = !on;
    text.textContent = on ? ask() : '';
    return on;
  }
  function keep(){
    if (!D.design || D.blocked) return;
    var v = note.value.trim().slice(0, MAX);
    if (v !== ask()) { D.design.ask = v; D.save.queue(); }
    show();
  }
  function ok(){
    if (!D.design || D.blocked) return;
    keep();
    note.value = ask();
    if (!seal(true)) { D.focus(note); return; }
    D.focus(editBtn);
    check.style.visibility = 'hidden';
    var id = D.design.id;
    D.save.flush().then(function(did){
      check.style.visibility = '';
      if (!did && D.design && D.design.id === id && !saved.hidden) seal(false);
    });
  }
  function edit(){
    if (D.blocked) return;
    seal(false);
    note.value = ask();
    D.focus(note);
    note.setSelectionRange(note.value.length, note.value.length);
  }
  okBtn.addEventListener('click', ok);
  note.addEventListener('keydown', function(e){
    if (e.key !== 'Enter' || e.shiftKey || e.metaKey || e.ctrlKey || e.altKey || e.isComposing || e.keyCode === 229) return;
    e.preventDefault();
    ok();
  });
  saved.addEventListener('click', function(e){ if (e.target === editBtn || !String(window.getSelection ? window.getSelection() : '')) edit(); });
  editBtn.addEventListener('keydown', function(e){ if (e.repeat) e.preventDefault(); });

  btn.addEventListener('click', function(){
    box.hidden = !box.hidden;
    btn.setAttribute('aria-expanded', box.hidden ? 'false' : 'true');
    if (box.hidden) return;
    note.value = ask();
    show();
    D.focus(seal(true) ? editBtn : note);
  });
  note.addEventListener('input', keep);
  D.on('design', function(){
    if (document.activeElement !== note) { note.value = ask(); check.style.visibility = ''; seal(true); }
    else if (D.design && !D.blocked && note.value.trim().slice(0, MAX) !== ask()) {
      D.design.ask = note.value.trim().slice(0, MAX);
      D.save.queue();
    }
    note.disabled = false;
    said.textContent = '';
    show();
  });
  D.on('render', function(){ note.disabled = okBtn.disabled = editBtn.disabled = !!D.blocked; copyBtn.disabled = !D.design; });

  var backT = null;
  copyBtn.addEventListener('click', function(){
    var t = line();
    try {
      var a = document.createElement('textarea');
      a.value = t; a.setAttribute('readonly', ''); a.style.cssText = 'position:fixed;left:0;top:0;opacity:0';
      document.body.appendChild(a); a.select();
      document.execCommand('copy');
      a.remove();
    } catch (e) {}
    D.focus(copyBtn);
    copyBtn.textContent = AW.copied;
    clearTimeout(backT);
    backT = setTimeout(function(){ copyBtn.textContent = AW.copy; }, 1500);
    said.textContent = '';
    if (D.design) {
      try {
        fetch('/design-asked', {method: 'POST', headers: {'Content-Type': 'application/json'},
                                body: JSON.stringify({kit: D.KIT, kind: D.STORY ? 'stories' : 'carousel', design: D.design.id})}).then(null, function(){});
      } catch (e) {}
    }
    watch();
  });

  var until = 0, timer = null, asking = false;
  function stop(){ if (timer) { clearInterval(timer); timer = null; } }
  function watch(){
    until = Date.now() + WATCH;
    if (!timer) timer = setInterval(look, EVERY);
  }
  function typing(){
    var a = document.activeElement, tag = (a && a.tagName) || '', type = String((a && a.type) || '').toLowerCase();
    if (!a || a === note) return false;
    return tag === 'TEXTAREA' || a.isContentEditable || (tag === 'INPUT' && /^(text|number|search|)$/.test(type));
  }
  function busy(){
    return typing() || D.blocked || !D.save.idle() || (D.modals && D.modals.any()) || document.body.classList.contains('d-dragging') || document.hidden;
  }
  function look(){
    if (Date.now() > until || !D.design) { stop(); return; }
    if (asking || busy()) return;
    var id = D.design.id;
    asking = true;
    fetch('/design-state?' + D.Q + D.KQ + '&design=' + encodeURIComponent(id), {cache: 'no-store'})
      .then(function(r){ return r.json(); })
      .then(function(j){
        asking = false;
        if (!j || !j.ok || !j.design || j.design.id !== id || !D.design || D.design.id !== id || busy()) return;
        if (!(j.design.rev > D.save.rev())) return;
        return D.load(id).then(function(ok){ if (ok) said.textContent = AW.arrived; });
      })
      .then(null, function(){ asking = false; });
  }
  D.ask = {line: line, watching: function(){ return !!timer; }, look: look, typing: typing, EVERY: EVERY};

  var addBtn = $('add-photos'), addLine = $('add-photos-line');
  if (!addBtn || !addLine) return;
  var APW = D.WORDS.addPhotos = {
    opening: addLine.dataset.opening, open: addLine.dataset.open, cant: addLine.dataset.cant,
    joined: function(k, first, last){ return k + ' new photo' + (k === 1 ? '' : 's') + ' in, at the end of your photos (#' + first + (k > 1 ? '\u2013' + last : '') + ').'; }
  };
  var ADD_EVERY = 4000, addT = null, addBusy = false;
  function addSay(text){ addLine.hidden = false; addLine.textContent = text; }
  addBtn.addEventListener('click', function(){
    if (document.body.dataset.single && window.open_new_kit_box && D.design) {
      window.open_new_kit_box({mode: 'add', kit: D.KIT, piece: 'design:' + D.design.id,
        onDone: function(j){ addSay((j && j.words) || ''); watchPhotos(); lookPhotos(); return false; }});
      return;
    }
    addSay(APW.opening);
    fetch('/open?' + D.Q + '&sub=Photos', {cache: 'no-store'})
      .then(function(r){ return r.json(); })
      .then(function(j){
        if (!(j && j.ok)) { addSay(APW.cant); return; }
        var m = /It's behind this window[^.]*\./.exec(String((j && j.words) || ''));
        addSay(APW.open + (m && !/[\/\\]/.test(m[0]) ? ' ' + m[0] : ''));
      }, function(){ addSay(APW.cant); });
    watchPhotos();
  });
  function watchPhotos(){ if (!addT) addT = setInterval(lookPhotos, ADD_EVERY); }
  function lookPhotos(){
    if (addLine.hidden || document.hidden || addBusy || !D.S || !D.design || D.blocked) return;
    addBusy = true;
    fetch('/design-photos', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({kit: D.KIT, kind: D.STORY ? 'stories' : 'carousel'})})
      .then(function(r){ return r.json(); })
      .then(function(j){
        if (!j || !j.ok || !D.S || j.stamp === D.S.stamp) { addBusy = false; return; }
        if (j.kept === false) { addBusy = false; D.photosChanged(); return; }
        return fetch('/design-state?' + D.Q + D.KQ + '&design=' + encodeURIComponent(D.design.id), {cache: 'no-store'})
          .then(function(r){ return r.json(); })
          .then(function(s){
            addBusy = false;
            var fresh = D.takePhotos(s);
            if (fresh && fresh.length) addSay(APW.joined(fresh.length, fresh[0].n, fresh[fresh.length - 1].n));
            else if (fresh === null && s && s.ok && s.stamp !== D.S.stamp && D.save.idle()) D.photosChanged();
          });
      })
      .then(null, function(){ addBusy = false; });
  }
  document.addEventListener('visibilitychange', function(){ if (!document.hidden && addT) lookPhotos(); });
  D.addPhotos = {watching: function(){ return !!addT; }, look: lookPhotos, EVERY: ADD_EVERY};
})();
"""

DESIGN_ASK_CSS = """
.trayhead .tray-btns{margin-left:auto;display:inline-flex;gap:8px;flex-wrap:wrap;align-items:center}
.trayhead .add-photos{border-radius:999px;padding:6px 14px;background:var(--panel)}
.trayhead .ask-btn{background:var(--ink);border-color:var(--ink);color:#fff;border-radius:999px;padding:6px 14px}
#add-photos-line{margin:2px 0 8px}
.trayhead .ask-btn:hover{background:var(--accent);border-color:var(--accent)}
.ask-box{margin:8px 0 12px;padding:12px 14px;border:1px solid var(--line);border-radius:12px;background:var(--panel)}
.ask-box[hidden]{display:none}
.ask-box label{display:block;font-size:13.5px}
.ask-box label b{font-weight:600}
.ask-box .ask-ex{display:block;color:var(--ink);font-size:13px;margin-top:8px}
.ask-box .ask-exs{display:block;margin:5px 0 4px}.ask-box .ask-exs span{display:block;color:var(--soft);font-size:13px;line-height:1.45;padding:0 0 0 14px;font-style:italic;margin-top:5px;max-width:92ch}
.ask-box textarea{display:block;width:100%;box-sizing:border-box;margin:22px 0 20px;font:400 14px/1.4 var(--sans);padding:12px 14px;border:1.5px solid var(--ink);border-radius:8px;background:#fff;color:var(--ink);resize:vertical}
.ask-box textarea:focus{outline:2px solid var(--sel);outline-offset:-1px}
.ask-box textarea{margin-bottom:8px}
.ask-okrow{display:flex;justify-content:flex-end;margin:0 0 16px}
.ask-okrow[hidden]{display:none}
.ask-okrow .tb{border-radius:999px;padding:6px 18px}
.ask-saved{display:flex;align-items:flex-start;gap:9px;margin:22px 0 20px;padding:11px 14px;border:1px solid #D8D3CA;border-radius:8px;background:#fff;color:var(--ink);font-size:14px;line-height:1.4;cursor:text}
.ask-saved[hidden]{display:none}
.ask-saved svg{flex:none;margin-top:2px}
.ask-saved span{flex:1 1 auto;min-width:0;white-space:pre-wrap;overflow-wrap:anywhere}
.ask-saved button{flex:none;border:0;background:none;padding:0;font:600 13px/1.5 var(--sans);color:var(--accent-d);text-decoration:underline;cursor:pointer}
.ask-saved button:focus-visible{outline:2px solid var(--sel);outline-offset:2px}
.ask-box p{margin:8px 0 6px;font-size:13px}
.ask-line{display:flex;align-items:center;justify-content:space-between;gap:10px;border:1.5px dashed var(--accent);border-radius:12px;padding:8px 8px 8px 12px;max-width:560px}
.ask-line span{font-style:italic;font-size:15px;overflow-wrap:anywhere;min-width:0}
.ask-line .tb{flex:none;background:var(--ink);border-color:var(--ink);color:#fff;border-radius:999px;padding:6px 13px}
.ask-box .gline{margin:8px 0 0}
"""
