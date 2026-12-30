#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""

JS = r"""
(function(){
'use strict';
var T = window.Talk, W = T.W, $ = T.$;
var chosen = null, swapAsk = null, said = null, pressed = false, troubled = null, copiedFor = null;
function hasWords(){ return !!(T.REC.words && T.REC.words.length); }
function names(){ return (T.ST.videos || []).map(function(v){ return v.name; }); }
function keyOf(name){ var v = (T.ST.videos || []).filter(function(x){ return x.name === name; })[0]; return v ? v.key : null; }
function toEdit(){ var el = T.edPending() ? $('ask2') : $('editStep'); if (el.hidden) el = $('ask2'); el.scrollIntoView({behavior: 'smooth', block: 'center'}); }
function editLine(){ var n = ($('visNote').value || '').trim(), sh = T.DATA.short;
  if (mode() !== 'assistant') return T.fill(W.line_cuts, {short: sh});
  return n ? T.fill(W.line_vis_note, {short: sh, note: n}) : T.fill(W.line_vis, {short: sh}); }
function nothingToPlace(){ if (document.body.dataset.single === '1') return false;
  var noPhotos = !!(T.ST && T.ST.photos && !T.ST.photos.length), vids = (T.ST && T.ST.footage) || 0; return noPhotos && !vids; }
function mode(){ var m = T.REC.photo_mode || ''; if (!m) m = nothingToPlace() ? 'me' : 'assistant'; if (m === 'assistant' && nothingToPlace()) m = 'me'; return m; }
function hasShots(){ return !!(T.SH && T.SH.length); }

function showVideos(){
  var st = T.ST, rec = T.REC, all = names(), box = $('vids');
  if (chosen == null || all.indexOf(chosen) < 0) chosen = all.indexOf(rec.video) >= 0 ? rec.video : (all[0] || null);
  if (swapAsk && (swapAsk !== chosen || swapAsk === rec.video || all.indexOf(swapAsk) < 0)) swapAsk = null;
  var vc = $('vc'); vc.classList.toggle('on', !!chosen);
  $('vcB').textContent = chosen || W.vc_none;
  $('vcS').textContent = chosen ? T.fill(W.vc_say, {dur: ''}) : W.vc_none_say;
  $('addVideo').textContent = chosen ? W.vc_change : W.vc_choose;
  box.textContent = '';
  var others = all.filter(function(n){ return n !== chosen; });
  $('vidsWrap').hidden = !others.length;
  others.forEach(function(name){
    var b = document.createElement('button');
    b.type = 'button'; b.className = 'vid'; b.textContent = name;
    b.addEventListener('click', function(){ chosen = name; said = null; showVideos(); showMode(); });
    box.appendChild(b);
  });
  var coming = $('coming'), late = st.coming || [];
  coming.textContent = '';
  late.forEach(function(c, i){ if (i) coming.appendChild(document.createElement('br')); coming.appendChild(document.createTextNode(T.fill(W.coming, {name: c.name}))); });
  coming.hidden = !late.length;
  var fe0 = T.edState();
  $('startBtn').disabled = !chosen || !!st.working || fe0 === 'cut' || fe0 === 'place';
  var s = $('status');
  s.classList.remove('bad');
  if (swapAsk) T.rich(s, W.swap_ask, {'new': swapAsk, old: rec.video});
  else if (pressed) s.textContent = W.working;
  else if ((st.working || rec.status === 'working') && rec.step === W.job_asking) T.rich(s, '{b}{step}{eb}{br}{note}', {step: rec.step, note: W.asking_note});
  else if (st.working || rec.status === 'working') T.rich(s, W.status_working, {step: rec.step || W.working});
  else if (said) { s.textContent = said; s.classList.add('bad'); }
  else if (rec.status === 'problem' || rec.problem) { s.textContent = rec.problem || W.didnt_work; s.classList.add('bad'); }
  else if (hasWords() && st.video_state === 'changed') { s.textContent = W.job_changed; s.classList.add('bad'); }
  else if (hasWords() && T.edPending()) s.textContent = '';
  else if (hasWords())
    T.rich(s, W.status_ready + (T.P().length ? W.status_after : '.'),
           {video: rec.video, n: rec.words.length, dur: T.secs((rec.info || {}).dur || 0), after: T.secs(T.total())});
  else if (troubled) { s.textContent = troubled; s.classList.add('bad'); }
  else s.textContent = '';
  var ps = $('pcSetup'); if (ps) ps.hidden = s.textContent !== W.job_pc_addons;
}

function showMode(){
  var m = mode(), none = nothingToPlace();
  $('whoMe').classList.toggle('on', m === 'me'); $('whoMe').setAttribute('aria-pressed', m === 'me' ? 'true' : 'false');
  $('whoAsst').classList.toggle('on', m === 'assistant'); $('whoAsst').setAttribute('aria-pressed', m === 'assistant' ? 'true' : 'false');
  $('whoAsst').disabled = none; $('whoAsstSay').textContent = none ? W.mode_vis_none : W.mode_vis_say;
  $('vis').hidden = m !== 'assistant';
  var note = $('visNote'); if (document.activeElement !== note && note.value !== (T.REC.visual_note || '')) note.value = T.REC.visual_note || '';
  $('goSay').textContent = !chosen ? W.go_first : (m === 'assistant' ? W.go_vis : W.go_cuts);
  var fe = T.edState(), vis = m === 'assistant', line = editLine();
  var bad = T.REC.status === 'problem' || T.ST.video_state === 'changed';
  $('ready').hidden = true;
  $('ask2').hidden = !(fe === 'asked') || bad;
  $('editLine').textContent = line;
  var n = ($('visNote').value || '').trim();
  $('askSay').textContent = !vis ? W.ask_cuts : (n ? W.ask_vis_note : W.ask_vis);
  var copied = copiedFor === line;
  $('askAfter').hidden = !copied;
  $('copyEdit').textContent = copied ? W.copied_btn : W.copy; $('copyEdit').classList.toggle('done', copied);
  var working = (fe === 'cut' || fe === 'place') && !bad;
  $('edWork').hidden = !working;
  if (working) {
    var w = hasWords() && T.REC.status === 'ready';
    var steps = [['edWords', w ? 'ok' : 'now'], ['edCut', !w ? '' : (fe === 'place' ? 'ok' : 'now')], ['edPlace', fe === 'place' && w ? 'now' : '']];
    steps.forEach(function(x){ var li = $(x[0]); li.className = x[1]; });
    $('edPlace').hidden = !vis && fe !== 'place';
  }
  $('edDone').hidden = !(fe === 'done' && T.ready());
  $('edDoneSay').textContent = vis ? W.ready2_vis : W.ready2_cuts;
  $('wait2').hidden = !(T.edPending() && !bad);
}

T.on('apply', function(){ troubled = null; if (T.ST.working) said = null; showVideos(); showMode(); });
T.on('trouble', function(words){ if (!T.loaded) { troubled = words; showVideos(); } });

$('addVideo').addEventListener('click', function(){
  T.toast(W.choosing);
  T.post('/talking-choose', {kit: T.KIT}).then(function(res){
    var j = res.j || {};
    if (j.ok && j.name) { chosen = j.name; said = null; return T.poll(true).then(function(){ chosen = j.name; showVideos(); showMode(); }); }
    if (!j.cancelled) T.toast(j.words || W.didnt_work);
  }, function(){ T.toast(W.cant_reach); });
});

function saveMode(m){ return T.save(function(){ return {photo_mode: m}; }, {quiet: true}); }
$('whoMe').addEventListener('click', function(){ if (T.loaded) saveMode('me').then(showMode); });
$('whoAsst').addEventListener('click', function(){ if (T.loaded && !nothingToPlace()) saveMode('assistant').then(showMode); });
var noteT = null;
$('visNote').addEventListener('input', function(){
  clearTimeout(noteT); var v = this.value; showMode();
  noteT = setTimeout(function(){ T.save(function(){ return {visual_note: v}; }, {quiet: true}); }, 700);
});

$('startBtn').addEventListener('click', function(){
  if (!chosen || T.ST.working || !T.loaded) return;
  var rec = T.REC, done = hasWords(), same = done && rec.video === chosen;
  if (!T.REC.photo_mode) saveMode(mode());
  if (done && !same && swapAsk !== chosen) { swapAsk = chosen; said = null; showVideos(); return; }
  var key = keyOf(chosen);
  if (!key) return;
  swapAsk = null; said = null;
  $('startBtn').disabled = true;
  pressed = true; $('status').classList.remove('bad'); $('status').textContent = W.working;
  T.post('/talking-start', {kit: T.KIT, video: key}).then(function(res){
    var j = res.j || {};
    pressed = false;
    if (j.ok) {
      if (!j.already && !j.back) $('status').textContent = W.job_ready_video;
      copiedFor = null;
      return T.poll(true).then(function(){ toEdit(); });
    }
    if (j.why === 'gone' || j.why === 'working') T.toast(j.words || W.didnt_work);
    else said = j.words || W.didnt_work;
    showVideos();
    return T.poll(true);
  }, function(){ pressed = false; T.toast(W.cant_reach); showVideos(); });
});
$('copyEdit').addEventListener('click', function(){
  var line = editLine();
  T.copy(line).then(function(ok){ if (ok) { copiedFor = line; showMode(); } });
});
if ($('copySetup')) $('copySetup').addEventListener('click', function(){ T.copy($('pcSetup').querySelector('b').textContent); });
T.step1 = {show: showVideos, chosen: function(){ return chosen; }};
(function(){
  var sc = $('script'); if (!sc) return;
  function sentOf(t){ return t && t.closest ? t.closest('.sent') : null; }
  sc.addEventListener('dragover', function(e){
    if (!document.body.classList.contains('libdrag')) return;
    var s = sentOf(e.target); if (!s) return;
    e.preventDefault(); e.dataTransfer.dropEffect = 'copy';
    sc.querySelectorAll('.sent.dropon').forEach(function(x){ if (x !== s) x.classList.remove('dropon'); });
    s.classList.add('dropon');
  });
  sc.addEventListener('dragleave', function(e){ var s = sentOf(e.target); if (s && !s.contains(e.relatedTarget)) s.classList.remove('dropon'); });
  sc.addEventListener('drop', function(e){
    var id = e.dataTransfer.getData('text/x-lib'), s = sentOf(e.target);
    sc.querySelectorAll('.sent.dropon').forEach(function(x){ x.classList.remove('dropon'); });
    document.body.classList.remove('libdrag');
    if (!id || !s) return;
    e.preventDefault();
    var se = (T.REC.sentences || [])[+s.getAttribute('data-k')]; if (!se) return;
    var cs = T.cutSet(), a = -1, b = -1;
    for (var i = se[0]; i <= se[1]; i++) if (!cs.has(i)) { if (a < 0) a = i; b = i; }
    if (a < 0) { T.toast(W.drop_cut); return; }
    T.toast(W.dropping);
    T.post('/talking-drop', {kit: T.KIT, id: id, a: a, b: b}).then(function(res){
      var j = res.j || {}; if (!j.ok) { T.toast(j.words || W.didnt_work); return; }
      return T.poll(true);
    }, function(){ T.toast(W.cant_reach); });
  });
})();
})();
"""
