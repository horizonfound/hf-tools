#!/usr/bin/env python3
"""The talking reel page's script, the two pickers (Nicole's handoff v24, pages/talking-reel.html, built our way):
the photo picker ("+ Add photos", "Change photos") and the video picker ("+ Add video", "Change video"). One
string of JavaScript and nothing else. It stands on talking_js_core.py and talking_js_script.py (window.Talk).

Hers, kept:
  - the photo picker: every photo of the shoot, numbered as on the sheet; pick one, or several to flash through
    the words in the order they were clicked (the number on each says its turn); "Use this photo" / "Use these N";
    Close, or a press outside the sheet, closes it and changes nothing;
  - a NEW stretch takes the spot, and where they put themselves, of any stretch it lies over; otherwise it is
    Full screen. Changing a stretch's photos keeps its spot, where it sits and where they sit. A new video always
    starts where videos sit by themselves (nothing kept of where a photo was dragged to);
  - the video picker: the videos in the shoot's Footage folder; click one and it plays, muted; "Starts at m:ss.t"
    follows the player; "Use from here" takes the moment the player is on, to a tenth of a second; clicking
    another video starts at 0; "Change video" opens on the video it has, at its start; Open my Footage folder and
    I added videos; Close, or a press outside the sheet;
  - while the picker is open the list is read again every 4 seconds ONLY while some video is still being got
    ready, and the list is never redrawn while the player is open (it would jump under their hand).
Ours:
  - the Footage list is asked for ONLY when the video picker opens (never as the page sits open: asking makes
    the Mac get every Footage video ready), from the reel page's own route with for=talking, which writes nothing;
  - a video is sent as the key the list gave, never a name or a place; a photo by its number;
  - the stretch being changed is looked up again by its start word when Use is pressed;
  - a video that is not ready yet can't be opened (hers opens a player with nothing in it); it can as soon as
    it is ready, the player open or not: what a new read brings changes each card where it is (its line, its
    still, whether it can be pressed) and the list itself is not drawn again. A video that could not be got
    ready says so in this page's own words (OUR_WORDS vp_cant, vp_lowspace), never the reel page's;
  - a photo whose small copy is not made yet: the page looks once more when the picker opens, and the script's
    part keeps looking every few seconds (T.on('photos')); each copy shows in its place when it is made;
  - "+ Add more photos" in the pop-up's footer (her v27, Nov 14 and 16): opens the shoot's Photos folder
    through the posting server's own /open route (the kit by its name, never a path; a PC says File Explorer),
    and says her line. Photos dragged in are numbered at the end by the Assistant while the pop-up is open (the
    3-second look asks with photos=1; hers polled /photos.json every 4 s for the life of the page), the grid is
    built again with them at the end, what was picked stays picked, and her "{k} new photos in, at the end."
    line says what the last look brought. Her "Could not open the folder" line is said only when the folder
    truly isn't there; any other failure gets this page's own line;
  - T.pickerOpen() says whether either picker is open, so the keys (the spacebar, Delete) leave the page behind
    it alone (hers plays the talking video behind the open video picker); since her v27 the fix box counts as
    one too (talking_js_script.py's T.fixOpen).
"""

JS = r"""
(function(){
'use strict';
var T = window.Talk, W = T.W, $ = T.$, Q = T.Q;
var DONE = T.DATA.previewDone || ['ready'];     // the states in which a Footage video is no longer being got ready
var PICK = null;               // the photo picker: {a, b, old: the start word of the stretch being changed, ns: [photo numbers, in the order clicked]}
var VP = null;                 // the video picker: {a, b, old, v: the NAME of the video chosen, from}
var VIDS = [], looks = 0;

function el(tag, cls, text){ var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
function isOpen(id){ return $(id).classList.contains('open'); }
function over(a, b){ for (var k = 0; k < T.SH.length; k++) if (T.SH[k].a <= b && T.SH[k].b >= a) return T.SH[k]; return null; }
// ...and the fix box (her v27) counts as one: a key pressed while it is open never reaches the video or the timeline
T.pickerOpen = function(){ return isOpen('pick') || isOpen('vpick') || !!(T.fixOpen && T.fixOpen()); };
// the photo pop-up alone: the 3-second look asks for new photos while it is open (her v27 "+ Add more photos")
T.photoPickOpen = function(){ return isOpen('pick'); };

// ---------- the photo picker ----------
function showable(p){ return p.have || !p.missing; }
function pickGrid(){
  var g = $('pickGrid'); g.textContent = '';
  T.PHOTOS.filter(showable).forEach(function(p){
    var d = el('button', 'pk'); d.type = 'button'; d.setAttribute('data-n', p.n);
    var i = el('img'); i.alt = T.fill(W.pick_alt, {n: p.n}); i.loading = 'lazy'; i.draggable = false;
    if (p.have) i.src = T.photoUrl(p.n, 's');          // not made yet: asked for when it is (pickFresh), never a broken picture
    d.appendChild(i); d.appendChild(el('b'));
    d.addEventListener('click', function(){
      if (!PICK) return;
      var k = PICK.ns.indexOf(p.n);
      if (k >= 0) PICK.ns.splice(k, 1); else PICK.ns.push(p.n);
      pickMarks();
    });
    g.appendChild(d);
  });
  PICK.drawn = photoMark();
  pickMarks();
}
function photoMark(){ return T.PHOTOS.map(function(p){ return p.n + ':' + p.v + ':' + (p.have ? 1 : 0); }).join(','); }
function known(){ var k = {}; T.PHOTOS.filter(showable).forEach(function(p){ k[p.n] = true; }); return k; }
// small copies made since the grid was drawn: each shows in its place, nothing is redrawn under their hand.
// The list itself changed (her v27: photos dragged into the Photos folder while this is open): the grid is built
// again, the new ones at the end with their new numbers, what is picked still picked, and her line says how many
function pickFresh(){
  if (!PICK || !isOpen('pick')) return;
  var same = T.PHOTOS.filter(showable).map(function(p){ return p.n; }).join(',') ===
             Array.prototype.map.call($('pickGrid').querySelectorAll('.pk'), function(d){ return d.getAttribute('data-n'); }).join(',');
  if (!same) {
    var k = T.PHOTOS.filter(showable).filter(function(p){ return !PICK.known[p.n]; }).length;
    pickGrid();
    PICK.known = known();
    if (k) $('addPhotosSay').textContent = k === 1 ? W.photo_in : T.fill(W.photos_in, {k: k});
    return;
  }
  Array.prototype.forEach.call($('pickGrid').querySelectorAll('.pk'), function(d){
    var n = +d.getAttribute('data-n'), p = T.byN[n], i = d.querySelector('img'), src = p && p.have ? T.photoUrl(n, 's') : null;
    if (src && i.getAttribute('src') !== src) i.src = src;
  });
  PICK.drawn = photoMark();
}
T.on('photos', pickFresh);
function pickMarks(){
  Array.prototype.forEach.call(document.querySelectorAll('#pickGrid .pk, #pickLibGrid .pk'), function(d){
    var id = d.getAttribute('data-lib'), k = PICK.ns.indexOf(id ? id : +d.getAttribute('data-n'));
    d.classList.toggle('on', k >= 0);
    d.setAttribute('aria-pressed', k >= 0 ? 'true' : 'false');
    d.querySelector('b').textContent = k >= 0 ? k + 1 : '';
  });
  var n = PICK.ns.length;
  $('pickCount').textContent = n > 1 ? T.fill(W.pick_count, {n: n}) : '';
  $('pickUse').disabled = !n;
  $('pickUse').textContent = n > 1 ? T.fill(W.pick_use_many, {n: n}) : W.pick_use;
}
// ---------- v37: the whole library, in the two pop-ups of a talking single post ----------
var LIB = null, LIBASK = null;
function single(){ return document.body.dataset.single === '1'; }
function libData(){ if (LIB) return Promise.resolve(LIB); if (!LIBASK) LIBASK = fetch('/library-data', {cache: 'no-store'}).then(function(r){ return r.json(); }).then(function(j){ LIB = j && j.ok && !j.none ? j : {photos: [], clips: [], shoots: [], everyday: []}; return LIB; }).catch(function(){ LIBASK = null; return {photos: [], clips: [], shoots: [], everyday: []}; }); return LIBASK; }
function fold(t){ return String(t || '').normalize('NFKD').toLowerCase().replace(/[\u0300-\u036f]/g, '').replace(/[^\p{L}\p{N}]+/gu, ' '); }
function words(q){ var ev = (LIB && LIB.everyday) || []; return fold(q).split(' ').filter(function(w){ return w && ev.indexOf(w) < 0; }); }
function hits(it, ws){ var t = it.text || ''; return ws.every(function(w){ return t.indexOf(w) > -1 || (/^(laugh|smil|happy|grin|joy)/.test(w) && t.indexOf('smiling') > -1); }); }
function shootName(k){ var s = ((LIB && LIB.shoots) || []).filter(function(x){ return x.key === k; })[0]; return s ? s.name : ''; }
function libGrid(){
  var g = $('pickLibGrid'); if (!g || !LIB) return;
  var sel = $('pickShoot');
  if (!sel.options.length) { var o = el('option', '', W.lib_every); o.value = ''; sel.appendChild(o);
    LIB.shoots.forEach(function(s){ if (!LIB.photos.some(function(p){ return p.key === s.key; })) return; var op = el('option', '', s.name); op.value = s.key === '' ? '~own' : s.key; sel.appendChild(op); }); }
  var only = sel.value, ws = words($('pickQ').value);
  g.textContent = '';
  var list = LIB.photos.filter(function(p){ return (!only || p.key === (only === '~own' ? '' : only)) && hits(p, ws); }).slice(0, 300);
  if (!list.length) { g.appendChild(el('p', 'say sm', W.lib_none)); return; }
  list.forEach(function(p){
    var d = el('button', 'pk'); d.type = 'button'; d.setAttribute('data-lib', p.id); d.title = p.words || shootName(p.key);
    var i = el('img'); i.alt = p.words || ''; i.loading = 'lazy'; i.draggable = false; i.src = '/kit-photo?kit=' + encodeURIComponent(p.pk) + '&n=' + p.n + '&size=s';
    d.appendChild(i); d.appendChild(el('b'));
    d.addEventListener('click', function(){ if (!PICK) return; var k = PICK.ns.indexOf(p.id); if (k >= 0) PICK.ns.splice(k, 1); else PICK.ns.push(p.id); pickMarks(); });
    g.appendChild(d);
  });
  pickMarks();
}
if ($('pickQ')) { $('pickQ').addEventListener('input', libGrid); $('pickShoot').addEventListener('change', libGrid); }
function openPick(a, b, old){
  PICK = {a: a, b: b, old: old ? old.a : null, ns: old ? (old.ns || []).slice() : [], known: known()};
  $('pickHead').textContent = T.fill(W.pick_for, {words: T.wordsOf(a, b, 70)});
  $('addPhotosSay').textContent = '';
  pickGrid();
  $('pick').classList.add('open');
  if (single()) { $('pickLib').hidden = false; libData().then(function(){ if (PICK) libGrid(); }); }   // v37: the whole library under the post's own
  // a small copy that was not made when the page last looked: one more look, now (the 3-second one waits while this is open)
  if (T.PHOTOS.some(function(p){ return !p.have && !p.missing; }))
    T.poll(true).then(pickFresh);
}
function closePick(){ $('pick').classList.remove('open'); PICK = null; }
$('pickUse').addEventListener('click', function(){
  var p = PICK;
  if (!p || !p.ns.length) return;
  var libIds = p.ns.filter(function(x){ return typeof x === 'string'; });
  if (libIds.length) {                                  // v37: library photos are linked into the post, then placed
    $('pickUse').disabled = true; $('addPhotosSay').textContent = W.lib_bringing;
    T.post('/talking-libadd', {kit: T.KIT, ids: libIds}).then(function(res){
      var j = res.j || {}; $('pickUse').disabled = false;
      if (!j.ok) { $('addPhotosSay').textContent = j.words || W.didnt_work; return; }
      p.ns = p.ns.map(function(x){ return typeof x === 'string' ? (j.photos || {})[x] : x; }).filter(function(x){ return x != null; });
      if (!p.ns.length) { $('addPhotosSay').textContent = W.didnt_work; return; }
      T.poll(true).then(function(){ PICK = p; $('pickUse').click(); });
    }, function(){ $('pickUse').disabled = false; $('addPhotosSay').textContent = W.cant_reach; });
    return;
  }
  closePick();
  T.SELSHOT = p.a;
  T.save(function(){
    var old = p.old != null ? T.findShot(p.old) : null;          // as it is now (the page re-reads every few seconds)
    var near = old || over(p.a, p.b);
    var keep = old ? {spot: old.spot, pos: old.pos, me: old.me} : {spot: near ? near.spot : 'full', pos: null, me: near ? near.me : null};
    var base = old ? T.SH.filter(function(x){ return x !== old; }) : T.SH;
    return {shots: T.shotsOut(T.setRange(base, p.a, p.b, {ns: p.ns.slice(), v: null, from: 0, spot: keep.spot, pos: keep.pos, me: keep.me}))};
  });
});
$('pickClose').addEventListener('click', closePick);
$('pick').addEventListener('click', function(e){ if (e.target === $('pick')) closePick(); });
// + Add more photos (her v27): the shoot's Photos folder, through the posting server's own route (the kit by its
// name, never a path). Her line when it opened (ours after it when it opened behind this window); her "plugged
// in" line only when the folder truly isn't there; this page's own line for anything else
if (document.body.dataset.single && W.add_photos_title_single) $('addPhotos').title = W.add_photos_title_single;   // what the press does there (the box)
$('addPhotos').addEventListener('click', function(){
  var say = $('addPhotosSay');
  // a talking single post (the standing Single posts kit, v35): the one box that adds photos anywhere, for THIS
  // single post; the pop-up's own look brings the new photos in
  if (document.body.dataset.single && window.open_new_kit_box) {
    window.open_new_kit_box({mode: 'add', kit: T.KIT, piece: 'talk', onDone: function(j){ say.textContent = (j && j.words) || ''; return false; }});
    return;
  }
  say.textContent = W.add_photos_opening;
  T.ask('/open?' + Q + '&sub=Photos').then(function(res){
    var j = res.j || {}, words = String(j.words || '');
    if (j.ok) say.textContent = W.add_photos_open + (words.indexOf(W.behind) >= 0 ? W.behind : '');
    else say.textContent = words.indexOf('plugged in') >= 0 ? W.add_photos_cant : W.cant_open;
  }, function(){ say.textContent = W.cant_reach; });
});

// ---------- the video picker: the shoot's Footage folder ----------
function mmss(t){ t = Math.max(0, +t || 0); var s = Math.floor(t % 60); return Math.floor(t / 60) + ':' + (s < 10 ? '0' : '') + s; }
function waiting(v){ return DONE.indexOf(v.preview) < 0; }
function vidBy(name){ for (var k = 0; k < VIDS.length; k++) if (VIDS[k].name === name) return VIDS[k]; return null; }
function strip0(v){ return v.strip && v.strip[0] ? '/reel-strip?' + Q + '&key=' + encodeURIComponent(v.key) + '&n=' + encodeURIComponent(v.strip[0].n) : null; }
// an address inside a style: a shoot's name may hold a quote or a bracket (encodeURIComponent leaves ' ( ) as they are)
function cssUrl(u){ return 'url("' + String(u).replace(/["'()\\\s]/g, function(ch){ return '%' + ('0' + ch.charCodeAt(0).toString(16)).slice(-2).toUpperCase(); }) + '")'; }
function loadVids(){
  var mine = ++looks;
  return T.ask('/reel-footage?' + Q + '&for=talking').then(function(res){
    if (mine !== looks || !res.j || !Array.isArray(res.j.videos)) return false;
    VIDS = res.j.videos;
    var fresh = false;
    VIDS.forEach(function(v){ if (v.key && v.strip && v.strip[0] && T.STILLS[v.key] !== v.strip[0].n) { T.STILLS[v.key] = v.strip[0].n; fresh = true; } });
    if (fresh && VP) VP.stills = true;
    return true;
  }, function(){ return false; });
}
// a card as its video stands now: whether it can be opened, its line, its still, whether it is the one chosen.
// The line is this page's own (never the reel page's, whose words for a video that could not be got ready say
// its moments and the reel still work: not so here).
function paint(c, v){
  var ready = v.preview === 'ready' && !!v.key, still = strip0(v), vs = c.querySelector('.vs'), line = c.querySelector('span');
  var say = ready ? mmss(v.length) : T.fill(waiting(v) ? W.vp_wait : v.preview === 'lowspace' ? W.vp_lowspace : W.vp_cant, {length: mmss(v.length)});
  c.classList.toggle('on', !!(VP && VP.v === v.name));
  if (c.disabled !== !ready) c.disabled = !ready;
  if (line.textContent !== say) line.textContent = say;
  var bg = still ? cssUrl(still) : '';
  if (c.getAttribute('data-still') !== bg) {
    c.setAttribute('data-still', bg);
    vs.style.backgroundImage = bg; vs.textContent = still ? '' : '▶';
  }
}
function vpList(){
  var box = $('vpList'); box.textContent = '';
  if (!VIDS.length) { if (single()) return; var none = el('p', 'say sm'); T.rich(none, W.vp_none); box.appendChild(none); return; }   // v37: a single post has its library below
  VIDS.forEach(function(v){
    var c = el('button', 'vcard'); c.type = 'button'; c.setAttribute('data-name', v.name);
    c.appendChild(el('div', 'vs')); c.appendChild(el('b', '', v.name)); c.appendChild(el('span'));
    c.addEventListener('click', function(){ choose(v.name); });
    paint(c, v);
    box.appendChild(c);
  });
}
// what a new read of the folder brought, without redrawing the list: each card changes where it is (a video that
// is ready now can be pressed, even with the player open). Only when the videos themselves are others is the
// list drawn again, and never by itself under an open player.
function vpFresh(mayRedraw){
  var cards = $('vpList').querySelectorAll('.vcard');
  var same = cards.length === VIDS.length && VIDS.length > 0 && VIDS.every(function(v, k){ return cards[k].getAttribute('data-name') === v.name; });
  if (same) { VIDS.forEach(function(v, k){ paint(cards[k], v); }); return; }
  if (mayRedraw) vpList();
}
function choose(name){
  var v = vidBy(name), pv = $('vpVid');
  if (!VP || !v || v.preview !== 'ready' || !v.key) return;
  if (VP.v !== v.name) VP.from = 0;                    // another video: from its beginning
  VP.v = v.name;
  vpFresh(true);
  var url = '/reel-video?' + Q + '&key=' + encodeURIComponent(v.key), from = VP.from || 0;
  $('vpPlayer').hidden = false;
  pv.muted = true;
  if (pv.dataset.src !== url) {
    pv.dataset.src = url; pv.src = url;
    pv.onloadedmetadata = function(){ try { pv.currentTime = from; } catch (e) {} showAt(); };
  } else { try { pv.currentTime = from; } catch (e) {} }
  showAt();
}
function at(){ var pv = $('vpVid'); return pv.readyState >= 1 ? pv.currentTime : ((VP && VP.from) || 0); }
function showAt(){ var t = at(); $('vpAt').textContent = T.fill(W.vp_at, {t: mmss(t) + '.' + Math.floor((t % 1) * 10)}); }
function vpLib(){
  var g = $('vpLibList'); if (!g || !LIB) return;
  var ws = words($('vpQ').value);
  g.textContent = '';
  var list = (LIB.clips || []).filter(function(c){ return hits(c, ws); }).slice(0, 120);
  if (!list.length) { g.appendChild(el('p', 'say sm', W.lib_none)); return; }
  list.forEach(function(c){
    var d = el('button', 'vcard'); d.type = 'button';
    var still = el('div', 'vs'); still.style.backgroundImage = cssUrl('/reel-vault-still?kit=' + encodeURIComponent(LIB.vault) + '&from=' + encodeURIComponent(c.key) + '&id=' + encodeURIComponent(c.cid));
    d.appendChild(still); d.appendChild(el('b', '', c.label)); d.appendChild(el('span', '', shootName(c.key) + ' · ' + mmss(c.len)));
    d.addEventListener('click', function(){
      if (!VP) return;
      var vp = VP; d.disabled = true; T.toast(W.lib_bringing);
      T.post('/talking-libadd', {kit: T.KIT, ids: [c.id]}).then(function(res){
        var j = res.j || {}, got = (j.clips || {})[c.id]; d.disabled = false;
        if (!j.ok || !got) { T.toast((j && j.words) || W.didnt_work); return; }
        closeVPick();
        // ours (v41 fix, Dec 13): the clip went out as a bare key, which shotOut sent as {key: undefined}: every library clip
        // put on a talking single post was refused ("Reload the page and try again"). It is {key, name} now, like the page's own.
        T.save(function(){
          var old = vp.old != null ? T.findShot(vp.old) : null, near = old || over(vp.a, vp.b);
          var base = old ? T.SH.filter(function(x){ return x !== old; }) : T.SH;
          return {shots: T.shotsOut(T.setRange(base, vp.a, vp.b, {ns: [], v: {key: got.key, name: got.name}, from: got.from || 0, spot: near ? near.spot : 'full', pos: null, me: near ? near.me : null}))};
        });
      }, function(){ d.disabled = false; T.toast(W.cant_reach); });
    });
    g.appendChild(d);
  });
}
if ($('vpQ')) $('vpQ').addEventListener('input', vpLib);
function openVPick(a, b, old){
  VP = {a: a, b: b, old: old ? old.a : null, v: old && old.v ? old.v.name : null, from: old ? old.from || 0 : 0};
  $('vpHead').textContent = T.fill(W.vp_for, {words: T.wordsOf(a, b, 60)});
  $('vpPlayer').hidden = true;
  try { $('vpVid').pause(); } catch (e) {}
  $('vpList').textContent = '';
  $('vpick').classList.add('open');
  var mine = VP;
  if (single()) { $('vpLib').hidden = false; libData().then(function(){ if (VP === mine) vpLib(); }); }   // v37: library clips, over your video
  if ($('vpOpen')) $('vpOpen').parentNode.hidden = single();
  return loadVids().then(function(){
    if (VP !== mine || !isOpen('vpick')) return;
    vpList();
    if (VP.v) choose(VP.v);          // "Change video": the video it has, at its start point
  });
}
function closeVPick(){
  try { $('vpVid').pause(); } catch (e) {}
  $('vpick').classList.remove('open');
  var fresh = VP && VP.stills;
  VP = null;
  // a video's first still that was not known before: its bar in the script can show it now
  if (fresh && T.ready() && !T.selectedWords() && T.SH.some(function(x){ return x.v; })) T.renderScript();
}
$('vpVid').addEventListener('timeupdate', showAt);
$('vpVid').addEventListener('seeked', showAt);
$('vpClose').addEventListener('click', closeVPick);
$('vpick').addEventListener('click', function(e){ if (e.target === $('vpick')) closeVPick(); });
$('vpOpen').addEventListener('click', function(){
  // the reel page's own route; her line for THIS page is the short one (ours beside it when the folder opened behind the window)
  T.post('/reel-open', {kit: T.KIT, what: 'footage'}).then(function(res){
    var j = res.j || {};
    T.toast(j.ok ? W.footage_open + (String(j.words || '').indexOf(W.behind) >= 0 ? W.behind : '') : (j.words ? W.cant_open : W.didnt_work));
  }, function(){ T.toast(W.cant_reach); });
});
$('vpRefresh').addEventListener('click', function(){ var mine = VP; loadVids().then(function(){ if (VP === mine && isOpen('vpick')) vpList(); }); });
$('vpUse').addEventListener('click', function(){
  var p = VP, v = p && p.v && vidBy(p.v);
  if (!v || !v.key) return;
  var from = Math.round(at() * 10) / 10, sent = {key: v.key, name: v.name};
  closeVPick();
  T.SELSHOT = p.a;
  T.save(function(){
    var old = p.old != null ? T.findShot(p.old) : null;
    var near = old || over(p.a, p.b);
    var base = old ? T.SH.filter(function(x){ return x !== old; }) : T.SH;
    return {shots: T.shotsOut(T.setRange(base, p.a, p.b, {ns: [], v: sent, from: from, spot: near ? near.spot : 'full', pos: null, me: near ? near.me : null}))};
  }).then(function(ok){ if (ok === true) T.jumpToWord(p.a); });
});
// while the picker is open, videos show as they get ready; never under an open player
T.vpTimer = setInterval(function(){
  if (!isOpen('vpick') || !VIDS.some(waiting)) return;
  var mine = VP;
  loadVids().then(function(got){ if (got && VP === mine && isOpen('vpick')) vpFresh($('vpPlayer').hidden); });
}, T.DATA.footageEvery || 4000);

T.openPick = openPick; T.openVPick = openVPick; T.closePick = closePick; T.closeVPick = closeVPick;
T.vids = function(){ return VIDS; };
})();
"""
