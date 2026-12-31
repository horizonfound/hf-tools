#!/usr/bin/env python3
"""The post kits page."""
import html
import json
import os
import sys
import threading
from pathlib import Path
from urllib.parse import parse_qs, quote

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import brand
import this_computer
this_computer.utf8_output()

HOME = Path(os.environ.get("STUDIO_HOME", Path.home() / ".studio"))
COVER_EDGE = 520
COVERS = 3
SHOWN_AT_FIRST = 40
ROW_PREVIEWS = 3
COVER_FROM_PICKS = True
TALKING_APART = True
SINGLES_HREF = "/single-posts"
POST_CAP = 2000
RAW_NAME_MOST = 400

WORDS = {
    "h1": "Your <em>post kits</em>",
    "sub": "Everything you make from a shoot lives in its post kit.",
    "what": "What's a post kit?",
    "what_p": "One place for everything you'll post from a shoot. Inside it you make your reels, design your carousels and stories, and when a piece is ready it goes on your posting calendar. Nothing is ever posted for you.",
    "new": "+ New post kit",
    "first_p": "When your editing is done, start here. Each shoot gets its own post kit: one place to make its reels, carousels and stories.",
    "first_1": "Add your finished photos and videos.",
    "first_1s": "As many as you like, or a whole folder. The Assistant uses them where they are, so keep them there. Nothing is copied, moved or changed.",
    "first_2": "Name it and press Make my post kit.",
    "first_2s": "It opens right away, ready for your first reel.",
    "first_go": "+ Make my first post kit",
    "find": "Find a post kit",
    "count": "{n} post kits, newest first",
    "v_name": "Your library",
    "v_small": "Every photo and clip from every shoot, plus anything you add · {n} photos",
    "v_open": "Open my library",
    "sp_name": "Single posts",
    "sp_small": "One reel, carousel or stories without a whole post kit",
    "sp_n": "{n} posts",
    "sp_add": "+ New single post",
    "rename": "Rename",
    "archive": "Archive",
    "put_back": "Put it back",
    "none_made": "Nothing made yet",
    "no_match": "No post kit called “{q}”.",
    "see_arch": "See archived ({n})",
    "hide_arch": "Hide archived ({n})",
    "renamed": "Renamed to {name}",
    "archived": "{name} archived. Nothing was deleted.",
    "is_back": "{name} is back",
    "more_for": "More for {name}",
    "rename_aria": "Rename {name}",
    "new_name": "New name",
    "home": "← Home",
    "photo": "photo", "photos": "photos",
    "reel": "reel", "reels": "reels", "talking_reel": "talking reel", "talking_reels": "talking reels",
    "carousel": "carousel", "carousels": "carousels", "story": "story", "stories": "stories",
}

OUR_WORDS = {
    "sp_ideas": "Not sure what to post? Get ideas →",
    "count_one": "1 post kit, newest first",
    "v_small_one": "Every photo and clip from every shoot, plus anything you add · 1 photo",
    "v_opening": "Opening your library…",
    "v_cant": "Your library couldn't be opened just now. Try again in a moment.",
    "sp_one": "1 post",
    "loading": "Loading…",
    "cant": "I can't reach your post kits right now.",
    "not_running": "The Assistant isn't running right now. Ask the Assistant to show the home page.",
    "didnt": "That didn't work. Try again in a moment.",
    "not_a_kit": "That post kit isn't in your content folder anymore.",
    "older": "Show {n} older post kit{s}",
    "only": "Show only the {n} most recent",
    "sp_row_aria": "Single posts: see the ones you've made",
    "plus_aria": "Nothing here yet",
}


def W(key):
    return WORDS[key] if key in WORDS else OUR_WORDS[key]


CSS = r"""
*{box-sizing:border-box}
html,body{background:var(--cream)}
body{margin:0;min-height:100vh;color:var(--ink);font:400 15px/1.45 var(--sans);letter-spacing:-.01em;-webkit-font-smoothing:antialiased}
button,input{font:inherit;letter-spacing:inherit;color:inherit}
[hidden]{display:none!important}
.wrap{max-width:1100px;margin:0 auto;padding:0 clamp(16px,4vw,40px) 64px}
.bar{display:flex;align-items:center;gap:14px;min-height:52px;border-bottom:1px solid var(--ink)}
.brand{white-space:nowrap}
.brand b{font:700 12px/1 var(--sans);color:var(--accent);letter-spacing:.02em;text-transform:uppercase}
.brand small{font:400 12px/1 var(--sans);color:var(--ink-2);margin-left:8px;letter-spacing:0}
.bar .home{margin-left:auto;font:400 12px/1 var(--sans);color:var(--ink);text-decoration:underline;text-underline-offset:3px;white-space:nowrap}
.bar .when{font:400 12px/1 var(--sans);color:var(--ink-2);white-space:nowrap}
.head{display:flex;align-items:flex-end;justify-content:space-between;gap:16px;flex-wrap:wrap;margin:34px 0 6px}
.head>div{min-width:0}
h1{margin:0;font:700 clamp(28px,3vw,40px)/1.05 var(--sans);letter-spacing:-.01em}
h1 em{font-style:normal;color:var(--accent)}
.sub{margin:6px 0 0;color:var(--ink-2);font-size:15px}
.lnk{background:none;border:0;padding:0;color:var(--ink);text-decoration:underline;text-underline-offset:3px;cursor:pointer}
.new{display:inline-flex;align-items:center;gap:6px;background:var(--accent);color:#fff;border:0;padding:13px 18px;font:700 15px/1 var(--sans);cursor:pointer}
.new:hover{background:var(--accent-dark)}.new[disabled]{background:var(--accent-pale);cursor:default}
.said{margin:6px 0 0;min-height:1.2em;font-size:13px;color:var(--ink-2);text-align:right;overflow-wrap:anywhere}
.said:empty{min-height:0;margin:0}
.plain{border:1px solid var(--ink);background:#fff;padding:9px 12px;font:700 13px/1 var(--sans);cursor:pointer}
.plain:hover{background:var(--ink);color:#fff}.plain[disabled]{opacity:.5;cursor:default}
.what{margin:14px 0 0;max-width:620px;background:var(--paper);padding:14px 16px;font-size:14px}
.what b{display:block;margin-bottom:2px}
.tools{display:flex;gap:10px;align-items:center;margin:22px 0 14px}
#vault{margin-top:22px}
#single{margin-top:24px}
.find{flex:1;max-width:340px;font:400 15px/1 var(--sans);padding:11px 13px;border:1px solid var(--edge);background:#fff;border-radius:0}
.find:focus{outline:0;border-color:var(--ink)}
.count{margin-left:auto;font-size:13px;color:var(--ink-2)}
.rowc{display:grid;grid-template-columns:auto minmax(0,1fr) auto;gap:16px;align-items:center;background:var(--paper);padding:10px 14px 10px 10px;cursor:pointer;margin-bottom:10px;outline:2px solid transparent;outline-offset:-2px}
.rowc:hover,.rowc:focus-visible{outline-color:var(--accent)}
.rowc .ims{display:flex;gap:3px}
.rowc .ims span{display:block;width:54px;height:54px;background:var(--placeholder);overflow:hidden}
.rowc .ims span img{display:block;width:100%;height:100%;object-fit:cover}
.rowc .ims span.vid{display:grid;place-items:center;background:var(--ink-2);color:#fff;font-size:18px;line-height:1}
.rowc .ims span.plus{display:grid;place-items:center;background:none;border:1.5px dashed var(--dash);color:var(--ink-2);font-size:20px;line-height:1}
.rowc b{font:700 17px/1.1 var(--sans);display:block}
.rowc small{color:var(--ink-2);font-size:13px;overflow-wrap:anywhere}
.rowc .go{border:1px solid var(--ink);background:#fff;padding:9px 12px;font:700 13px/1 var(--sans);width:150px;text-align:center;cursor:pointer}
.rowc .go:hover{background:var(--ink);color:#fff}.rowc .go[disabled]{opacity:.5;cursor:default}
.rowsaid{margin:-4px 0 10px;font-size:13px;color:var(--ink-2);overflow-wrap:anywhere}
.rowsaid:empty{display:none}
.grid{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:10px;margin-top:4px}
@media(max-width:1000px){.grid{grid-template-columns:repeat(4,minmax(0,1fr))}}
@media(max-width:780px){.grid{grid-template-columns:repeat(3,minmax(0,1fr))}}
@media(max-width:520px){.grid{grid-template-columns:repeat(2,minmax(0,1fr))}}
.grid>p{grid-column:1/-1;margin:0;color:var(--ink-2)}
.kit{position:relative;background:var(--paper);cursor:pointer;outline:2px solid transparent;outline-offset:-2px;transition:outline-color .15s;min-width:0}
.kit:hover,.kit:focus-visible{outline-color:var(--accent)}
.kit .ims{display:grid;grid-template-columns:2fr 1fr;grid-template-rows:1fr 1fr;gap:3px;aspect-ratio:4/3;background:var(--paper)}
.kit .ims span{display:block;background:var(--placeholder);overflow:hidden;min-height:0}
.kit .ims span img{display:block;width:100%;height:100%;object-fit:cover}
.kit .ims span:first-child{grid-row:1/3}
.kit .ims.one{grid-template-columns:1fr;grid-template-rows:1fr}
.kit .ims.one span:first-child{grid-row:auto}
.kit .tx{padding:9px 10px 11px}
.kit .nm{display:flex;align-items:center;gap:6px;min-height:24px}
.kit .nm b{font:700 14px/1.2 var(--sans);overflow-wrap:anywhere;min-width:0}
.kit .pen{opacity:0;border:0;background:none;padding:2px 4px;cursor:pointer;color:var(--ink-2);font-size:14px;line-height:1}
.kit:hover .pen,.kit .pen:focus{opacity:1}
.kit .pen:hover{color:var(--ink)}
@media(hover:none),(max-width:600px){.kit .pen{opacity:1}}
.kit input.rn{flex:1;min-width:0;width:100%;font:700 14px/1.2 var(--sans);padding:3px 6px;border:1.5px solid var(--accent);background:#fff;border-radius:0;outline:0}
.kit .meta{margin-top:2px;font-size:12px;color:var(--ink-2)}
.kit .made{margin-top:8px;display:flex;flex-wrap:wrap;gap:5px}
.kit .made span{font-size:11px;padding:3px 6px;background:#fff;border:1px solid var(--edge)}
.kit .made .none{background:none;border:0;padding:3px 0;color:var(--ink-2)}
.kit .more{position:absolute;top:8px;right:8px;width:26px;height:26px;border:0;background:rgba(255,255,255,.92);cursor:pointer;font:700 14px/1 var(--sans);padding:0}
.kit .menu{position:absolute;top:38px;right:8px;z-index:3;background:#fff;border:1px solid var(--ink);min-width:150px}
.kit .menu button{display:block;width:100%;text-align:left;border:0;background:none;padding:10px 12px;cursor:pointer;font-size:14px}
.kit .menu button:hover,.kit .menu button:focus-visible{background:var(--cream)}
.kit .err{margin:6px 0 0;font-size:12px;color:var(--late)}
.more-box{margin-top:12px}
.archived{margin-top:26px;font-size:14px}
.archlist{margin-top:12px}
.archlist .kit{opacity:.75}
.first{max-width:680px;margin:26px 0 0}
.first p{margin:0 0 14px;font-size:16px}
.steps{display:grid;gap:10px;margin:18px 0 22px}
.step{display:grid;grid-template-columns:32px minmax(0,1fr);gap:12px;align-items:start;padding:4px 0 10px}
.step i{font:700 15px/28px var(--sans);font-style:normal;text-align:center;border:2px solid var(--accent);color:var(--accent);box-sizing:border-box;width:32px;height:32px;border-radius:50%}
.step small{display:block}.step .new{margin-top:12px}
.step b{display:block;font-size:16px}
.step small{color:var(--ink-2);font-size:13.5px}
body.empty .tools,body.empty #grid,body.empty .archived,body.empty .sub,body.empty .what,body.empty #olderBox{display:none!important}
.toast{position:fixed;left:50%;bottom:22px;transform:translateX(-50%) translateY(20px);background:var(--ink);color:#fff;padding:11px 16px;font-size:14px;opacity:0;transition:.25s;z-index:30;pointer-events:none;max-width:calc(100% - 32px)}
.toast.on{opacity:1;transform:translateX(-50%) translateY(0)}
.note{display:block;font-size:13px;color:var(--ink-2);margin-top:6px;min-height:1em}
@media(max-width:600px){.head{margin-top:22px}.new{width:100%;justify-content:center}.said{text-align:left}.count{display:none}
 .rowc{grid-template-columns:auto minmax(0,1fr)}.rowc .go{grid-column:1/-1;width:100%}.bar .when{display:none}}
@media(prefers-reduced-motion:reduce){.toast,.kit{transition:none}}

.spideas{display:block;width:fit-content;margin-top:4px;font:700 12.5px/1.2 "Helvetica Neue",Helvetica,Arial,sans-serif;color:#D9603A;text-decoration:underline;text-underline-offset:2px}
"""
CSS_TOKENS = ":root{--accent-dark:#c4532f;--accent-pale:#e4c3b5;--edge:#d8d3cb;--dash:#bdb7ae}"

JS = r"""
const SHOWN = %(shown)d, SINGLES_HREF = %(singles_href)s;
let KITS = [], VAULT = null, SINGLES = {count: 0, pics: []}, showAll = false, archOn = false, got = false;
let editing = 0, again = false;
const kitUrl = f => '/content/' + encodeURIComponent(f) + '/Post%%20kit.html';
const say = t => { const e = $('toast'); e.textContent = t; e.classList.add('on'); clearTimeout(say.t); say.t = setTimeout(() => e.classList.remove('on'), 2600); };
const post = (path, body) => fetch(path, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)}).then(r => r.json());
const img = u => `<span><img src="${esc(u)}" alt="" loading="lazy" onerror="lost(this)"></span>`;
function lost(im){ const s = im.parentNode, box = s.parentNode; if (box && box.dataset.row) { s.remove(); if (!box.children.length) box.innerHTML = PLUS; } else im.remove(); }
const VID = '<span class="vid" aria-hidden="true">\u25B6</span>';
const PLUS = `<span class="plus" role="img" aria-label="${esc(W.plus_aria)}">+</span>`;
const n1 = (n, one, more) => many(n) + ' ' + (n === 1 ? one : more);
function chips(m){
  const out = [];
  if (m.reels) out.push([n1(m.reels, W.reel, W.reels), 'reel']);
  if (m.talking) out.push([n1(m.talking, W.talking_reel, W.talking_reels), 'reel']);
  if (m.carousels) out.push([n1(m.carousels, W.carousel, W.carousels), 'carousel']);
  if (m.stories) out.push([n1(m.stories, W.story, W.stories), 'stories']);
  return out.length ? out.map(t => `<span class="k-${t[1]}">${esc(t[0])}</span>`).join('') : `<span class="none">${esc(W.none_made)}</span>`;
}
function card(k){
  const el = document.createElement('div'); el.className = 'kit'; el.tabIndex = 0; el.setAttribute('role', 'link'); el.dataset.kit = k.folder;
  const p = k.pics || [];
  const ims = p.length >= 3 ? `<div class="ims">${p.slice(0, 3).map(img).join('')}</div>` : `<div class="ims one">${p.length ? img(p[0]) : '<span></span>'}</div>`;
  const meta = [k.date ? niceDay(k.date) : '', n1(k.photos || 0, W.photo, W.photos)].filter(Boolean).join(' · ');
  el.innerHTML = `${ims}
    <button class="more" type="button" aria-haspopup="menu" aria-expanded="false" aria-label="${esc(fill(W.more_for, {name: k.name}))}">⋯</button>
    <div class="menu" role="menu" hidden><button type="button" role="menuitem" data-a="rename">${esc(W.rename)}</button><button type="button" role="menuitem" data-a="${k.archived ? 'unarch' : 'arch'}">${esc(k.archived ? W.put_back : W.archive)}</button></div>
    <div class="tx"><div class="nm"><b>${esc(k.name)}</b><button class="pen" type="button" aria-label="${esc(fill(W.rename_aria, {name: k.name}))}" title="${esc(W.rename)}">✎</button></div>
    <div class="meta">${esc(meta)}</div><div class="made">${chips(k.made || {})}</div>${k.err ? `<p class="err" role="alert">${esc(k.err)}</p>` : ''}</div>`;
  const menu = el.querySelector('.menu'), more = el.querySelector('.more');
  el.onclick = e => {
    if (e.target.closest('.more')) { e.stopPropagation(); const open = menu.hidden; closeMenus(); menu.hidden = !open; more.setAttribute('aria-expanded', open ? 'true' : 'false'); return; }
    const a = e.target.closest('.menu button');
    if (a) { e.stopPropagation(); closeMenus();
      if (a.dataset.a === 'rename') rename(el, k); else archive(k, a.dataset.a === 'arch');
      return; }
    if (e.target.closest('.pen')) { e.stopPropagation(); rename(el, k); return; }
    if (e.target.closest('input') || e.target.closest('.menu')) return;
    location.href = kitUrl(k.folder);
  };
  el.onkeydown = e => { if (e.key === 'Enter' && e.target === el) el.click(); if (e.key === 'Escape') closeMenus(); };
  return el;
}
function closeMenus(){ document.querySelectorAll('.kit .menu').forEach(m => { m.hidden = true; }); document.querySelectorAll('.kit .more').forEach(b => b.setAttribute('aria-expanded', 'false')); }
function rename(el, k){
  const nm = el.querySelector('.nm'); const old = k.name;
  nm.innerHTML = `<input class="rn" type="text" maxlength="${NAME_MAX}" aria-label="${esc(W.new_name)}">`;
  const inp = nm.querySelector('input'); inp.value = old; inp.focus(); inp.select();
  editing++; let done = false;
  const finish = async keep => {
    if (done) return; done = true;
    const v = inp.value.trim(); k.err = '';
    if (keep && v && v !== old) {
      inp.disabled = true;
      let r = null;
      try { r = await post('/kit-rename', {shoot: k.folder, name: v}); } catch (e) { r = {ok: false, words: W.not_running}; }
      if (r && r.ok) { k.name = r.name; if (r.changed) say(fill(W.renamed, {name: r.name})); }
      else k.err = (r && r.words) || W.didnt;
    }
    editing--; draw(); if (again && !editing) { again = false; load(); }
  };
  inp.onkeydown = e => { e.stopPropagation(); if (e.key === 'Enter') finish(true); if (e.key === 'Escape') finish(false); };
  inp.onblur = () => finish(true);
  inp.onclick = e => e.stopPropagation();
}
async function archive(k, on){
  k.err = '';
  let r = null;
  try { r = await post('/kit-archive', {shoot: k.folder, archived: on}); } catch (e) { r = {ok: false, problem: W.not_running}; }
  if (r && r.ok) { KITS.forEach(x => x.archived = r.archived.includes(x.folder)); say(fill(on ? W.archived : W.is_back, {name: k.name})); }
  else k.err = (r && r.problem) || W.didnt;
  draw();
}
function rowPics(id, pics){
  const box = $(id); box.dataset.row = '1';
  const sig = JSON.stringify(pics || []);
  if (box.dataset.sig === sig) return;
  box.dataset.sig = sig;
  box.innerHTML = (pics && pics.length) ? pics.slice(0, 3).map(u => u ? img(u) : VID).join('') : PLUS;
}
function drawRows(){
  const v = VAULT;
  if ($('vault')) $('vault').hidden = !v;
  if (v && $('vault')) { $('vSmall').textContent = v.photos === 1 ? W.v_small_one : fill(W.v_small, {n: many(v.photos)}); rowPics('vIms', v.pics); }
  const s = SINGLES;
  $('spSmall').textContent = W.sp_small + (s.count ? ' · ' + (s.count === 1 ? W.sp_one : fill(W.sp_n, {n: many(s.count)})) : '');
  rowPics('spIms', s.pics);
}
function draw(){
  if (editing) { again = true; return; }
  const q = $('find').value.trim().toLowerCase();
  const match = k => !q || String(k.name).toLowerCase().includes(q) || String(k.folder).toLowerCase().includes(q);
  const live_ = KITS.filter(k => !k.archived), arch = KITS.filter(k => k.archived);
  document.body.classList.toggle('empty', got && !KITS.length);
  $('first').hidden = !(got && !KITS.length);
  const g = $('grid'); g.innerHTML = '';
  const list = live_.filter(match), shown = (showAll || q) ? list : list.slice(0, SHOWN);
  shown.forEach(k => g.append(card(k)));
  if (!list.length && q) { const p = document.createElement('p'); p.textContent = fill(W.no_match, {q}); g.append(p); }
  $('count').textContent = live_.length === 1 ? W.count_one : fill(W.count, {n: many(live_.length)});
  const older = list.length - SHOWN;
  $('olderBox').innerHTML = (!q && older > 0) ? `<button class="plain" id="older" type="button">${esc(showAll ? fill(W.only, {n: SHOWN}) : fill(W.older, {n: older, s: older === 1 ? '' : 's'}))}</button>` : '';
  if ($('older')) $('older').onclick = () => { showAll = !showAll; draw(); };
  $('archBtn').textContent = fill(archOn ? W.hide_arch : W.see_arch, {n: arch.length});
  $('archBtn').setAttribute('aria-expanded', archOn ? 'true' : 'false');
  const a = $('arch'); a.innerHTML = ''; a.hidden = !archOn;
  arch.filter(match).forEach(k => a.append(card(k)));
  drawRows();
}
async function load(){
  if (editing) { again = true; return; }
  let d;
  try { const r = await fetch('/post-kits-data', {cache: 'no-store'}); if (!r.ok) throw new Error('no'); d = await r.json(); }
  catch (e) { if (!got) $('grid').innerHTML = `<p>${esc(W.cant)}</p>`; return; }
  VAULT = d.vault || null; SINGLES = d.singles || {count: 0, pics: [], list: []};
  if (d.problem_kits) { if (!got) $('grid').innerHTML = `<p>${esc(W.cant)}</p>`; drawRows(); return d; }
  if (editing) { again = true; return d; }
  got = true; KITS = d.kits || []; draw();
  return d;
}

const newSay = t => { $('newSay').textContent = t || ''; };
const spSay = t => { $('spSay').textContent = t || ''; };
function theBox(mode, tell){
  if (!live) { tell(W.not_running); return; }
  if (typeof window.open_new_kit_box !== 'function') { tell(W.didnt); return; }
  tell(''); window.open_new_kit_box({mode: mode});
}
function newKit(){ clicked('posts'); theBox('kit', newSay); }
function newSingle(){ theBox('single', spSay); }
function openSingles(){ location.href = SINGLES_HREF; }
async function openVault(){
  const b = $('vGo');
  if (!live) { $('vSay').textContent = W.not_running; return; }
  b.disabled = true; $('vSay').textContent = W.v_opening;
  try {
    const r = await post('/vault-open', {});
    if (r.ok && typeof r.url === 'string' && r.url.charAt(0) === '/' && r.url.charAt(1) !== '/') { location.href = r.url; return; }
    $('vSay').textContent = r.words || W.v_cant;
  } catch (e) { $('vSay').textContent = W.v_cant; }
  b.disabled = false;
}

$('find').oninput = draw;
$('archBtn').onclick = () => { archOn = !archOn; draw(); };
$('whatBtn').onclick = () => { const w = $('what'); w.hidden = !w.hidden; $('whatBtn').setAttribute('aria-expanded', w.hidden ? 'false' : 'true'); };
$('newBtn').onclick = newKit; $('firstBtn').onclick = newKit;
if ($('vault')) { $('vault').onclick = openVault;
  $('vault').onkeydown = e => { if (e.key === 'Enter' && e.target === $('vault')) openVault(); }; }
$('single').onclick = e => { if (e.target.closest('#spIdeas')) { e.stopPropagation(); return; }
  if (e.target.closest('#spBtn')) { e.stopPropagation(); newSingle(); return; } openSingles(); };
$('single').onkeydown = e => { if (e.key === 'Enter' && e.target === $('single')) openSingles(); };
document.addEventListener('click', e => { if (!e.target.closest('.kit')) closeMenus(); });
load().then(d => watch(d && d.stamp, load));
if (live && location.hash === '#new') { try { history.replaceState(null, '', location.pathname + location.search); } catch (e) {} newKit(); }
"""


def _json_script(obj):
    return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")


def page_html():
    import home
    import home_base
    import new_kit_box
    import posts
    e = html.escape
    words = dict(WORDS)
    words.update(OUR_WORDS)
    words["clips"] = home_base.W("clips")
    body = (
        f"<div class='head'><div><h1>{W('h1')}</h1>"
        f"<p class='sub'>{e(W('sub'))} <button class='lnk' type='button' id='whatBtn' aria-expanded='false' aria-controls='what'>{e(W('what'))}</button></p></div>"
        f"<button class='new' type='button' id='newBtn'>{e(W('new'))}</button></div>"
        f"<p class='said' id='newSay' role='status'></p>"
        f"<div class='what' id='what' hidden><b>{e(W('what'))}</b>{e(W('what_p'))}</div>"
        f"<div class='first' id='first' hidden><p>{e(W('first_p'))}</p><div class='steps'>"
        f"<div class='step'><i>1</i><div><b>{e(W('first_1'))}</b><small>{e(W('first_1s'))}</small><button class='new' type='button' id='firstBtn'>{e(W('first_go'))}</button></div></div>"
        f"<div class='step'><i>2</i><div><b>{e(W('first_2'))}</b><small>{e(W('first_2s'))}</small></div></div></div></div>"
        f"<div class='rowc' id='single' tabindex='0' role='button' aria-expanded='false' aria-label='{e(W('sp_row_aria'), quote=True)}'><div class='ims' id='spIms'></div>"
        f"<div><b>{e(W('sp_name'))}</b><small id='spSmall'>{e(W('sp_small'))}</small>"
        f"</div>"
        f"<button class='go' type='button' id='spBtn'>{e(W('sp_add'))}</button></div>"
        f"<p class='rowsaid' id='spSay' role='status'></p>"
        f"<div class='tools'><input class='find' id='find' type='search' placeholder='{e(W('find'), quote=True)}' aria-label='{e(W('find'), quote=True)}'>"
        f"<span class='count' id='count'></span></div>"
        f"<div class='grid' id='grid'><p>{e(W('loading'))}</p></div><div class='more-box' id='olderBox'></div>"
        f"<div class='archived'><button class='lnk' type='button' id='archBtn' aria-expanded='false' aria-controls='arch'>{e(W('see_arch').format(n=0))}</button>"
        f"<div class='grid archlist' id='arch' hidden></div></div>"
        +
        "<div class='toast' id='toast' role='status' aria-live='polite'></div>")
    script = ("const W = " + _json_script(words) + ";const NAME_MAX = " + str(posts.SHOWN_NAME_MAX) + ";"
              + home_base.JS_SHARED
              + JS % {"shown": SHOWN_AT_FIRST, "singles_href": _json_script(SINGLES_HREF)})
    return ("<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>{e(brand.title('Your post kits'))}</title><style>{home.HOME_LOOK}{CSS_TOKENS}{CSS}</style></head><body>"
            f"<div class='wrap'><div class='bar'>{brand.bar()}<a class='home' href='/home'>{e(W('home'))}</a>"
            f"<span class='when'>{e(home_base.today_words())}</span></div>"
            f"{body}</div>{new_kit_box.script_tag()}<script>{script}</script></body></html>")


def cover_url(folder, i):
    return f"/kit-cover?kit={quote(folder, safe='')}&i={i}"


def _cover_photos(kit, rec):
    import arrange
    import kit as kit_mod
    rows = arrange.sheet_rows(kit)
    out = []
    points = kit_mod.is_pointing(kit, rec or None)
    if rows:
        by = {r["n"]: r for r in rows if isinstance(r, dict) and type(r.get("n")) is int}
        order = []
        if COVER_FROM_PICKS:
            try:
                import wrapped
                order = [n for n in wrapped._favs(kit, rec) if n in by]
            except (Exception, SystemExit):
                order = []
        order += [n for n in by if n not in order]
        for n in order:
            src = arrange.photo_path(kit, rec, by[n])
            if src is None and points:
                import home_base
                src = home_base.pointed_picture(kit, rec, by[n])
            if src is not None:
                out.append((by[n], src))
            if len(out) == COVERS:
                break
        if out:
            return out
    return [(None, Path(p)) for p in kit_mod.photo_list(kit, rec)[:COVERS]]


_COVER_LOCK = threading.Lock()
_MAKING = {}


def _making(dst):
    with _COVER_LOCK:
        if len(_MAKING) > 500:
            for k in [k for k, x in _MAKING.items() if not x.locked()]:
                _MAKING.pop(k)
        return _MAKING.setdefault(str(dst), threading.Lock())


def kit_cover(name, i):
    import arrange
    import kit as kit_mod
    kit = arrange.kit_by_name(name)
    if kit is None or type(i) is not int or not 1 <= i <= COVERS:
        return None
    try:
        rec = kit_mod.load_rec(kit)
        photos = _cover_photos(kit, rec if isinstance(rec, dict) else {})
        if i > len(photos):
            return None
        row, src = photos[i - 1]
        if row is not None:
            have = arrange.copy_to_serve(kit, rec, row, COVER_EDGE)
            if have is not None:
                return have
        dst = HOME / "home-thumbs" / f"{kit.name}-{COVER_EDGE}-{arrange._key(src)}.jpg"
        if dst.is_file():
            return dst
        with _making(dst):
            if dst.is_file():
                return dst
            if row is not None:
                have = arrange.copy_to_serve(kit, rec, row, COVER_EDGE)
                if have is not None:
                    return have
                src = arrange.copy_to_serve(kit, rec, row, arrange.SIZES["l"]) or src
            dst.parent.mkdir(parents=True, exist_ok=True)
            tmp = dst.with_name(f".{dst.stem}.{os.getpid()}-{threading.get_ident()}.part.jpg")
            try:
                if not kit_mod.fit(src, tmp, (COVER_EDGE, COVER_EDGE)) or not tmp.is_file():
                    return None
                this_computer.replace(tmp, dst)
            finally:
                try:
                    tmp.unlink()
                except OSError:
                    pass
        return dst if dst.is_file() else None
    except (Exception, SystemExit):
        return None


def _pics(folder, photos):
    n = COVERS if photos >= COVERS else (1 if photos >= 1 else 0)
    return [cover_url(folder, i) for i in range(1, n + 1)]


def kits():
    import home_base
    import posts
    import wrapped
    h = posts.home()
    content = (h / posts.CONTENT_NAME) if h else None
    out = []
    for k in home_base.kits():
        made = {"reels": 0, "talking": 0, "carousels": 0, "stories": 0}
        try:
            made = wrapped.made_counts(content / k["folder"])
        except (Exception, SystemExit):
            pass
        if not TALKING_APART:
            made["reels"], made["talking"] = made["reels"] + made["talking"], 0
        out.append({"folder": k["folder"], "name": k["name"], "date": k["date"], "photos": k["photos"], "archived": k["archived"],
                    "made": made, "pics": _pics(k["folder"], k["photos"])})
    return out


def vault_row():
    import posts
    import vault_page
    h = posts.home()
    if not h or not (h / posts.CONTENT_NAME).is_dir():
        return {"photos": 0, "made": False, "pics": []}
    f = vault_page.card_facts()
    return {"photos": f["photos"], "made": f["made"], "pics": [cover_url(x, 1) for x in f["thumbs"][:ROW_PREVIEWS]]}


def singles_row():
    import single_posts
    f = single_posts.row_facts()
    return {"count": int(f["count"]), "pics": [(c.get("url") or None) for c in f["covers"][:ROW_PREVIEWS]]}


def data():
    out = {"ok": True, "kits": [], "vault": None, "singles": {"count": 0, "pics": []}, "stamp": ""}
    try:
        import single_posts
        single_posts.bring_vault_if_needed()
    except (Exception, SystemExit):
        pass
    try:
        out["kits"] = kits()
    except (Exception, SystemExit) as e:
        out["problem_kits"] = e.__class__.__name__
    try:
        out["singles"] = singles_row()
    except (Exception, SystemExit):
        pass
    try:
        import home
        out["stamp"] = home.fingerprint()
    except Exception:
        pass
    return out


GET_ROUTES = ("/post-kits-data", "/kit-cover")
POST_ROUTES = ("/kit-rename",)


def _cross_site(handler):
    return (handler.headers.get("Sec-Fetch-Site") or "").strip().lower() == "cross-site"


def _send(handler, body, ctype, code=200, cache="no-store"):
    try:
        handler.send_response(code)
        handler.send_header("Content-Type", ctype)
        handler.send_header("Content-Length", str(len(body)))
        handler.send_header("Cache-Control", cache)
        if ctype.startswith("image/"):
            handler.send_header("Cross-Origin-Resource-Policy", "same-origin")
        handler.end_headers()
        handler.wfile.write(body)
    except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
        pass


def _json(handler, obj, code=200):
    _send(handler, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8", code)


def _log(msg):
    try:
        print("post kits: " + msg, flush=True)
    except (BrokenPipeError, OSError, ValueError):
        pass


def handle_get(handler, path, query):
    import arrange
    try:
        if not arrange.our_host(handler) or _cross_site(handler):
            return _json(handler, {"ok": False}, 403)
        if path == "/post-kits-data":
            return _json(handler, data())
        if path == "/kit-cover":
            try:
                q = parse_qs(query or "", keep_blank_values=True)
            except ValueError:
                return handler.send_error(404)
            names, nums = q.get("kit") or [], q.get("i") or []
            if len(names) != 1 or len(nums) != 1 or nums[0] not in tuple(str(n) for n in range(1, COVERS + 1)):
                return handler.send_error(404)
            f = kit_cover(names[0], int(nums[0]))
            if not f:
                return handler.send_error(404)
            b = f.read_bytes()
            if b[:2] != b"\xff\xd8":
                return handler.send_error(404)
            return _send(handler, b, "image/jpeg", cache="private, max-age=300")
        return handler.send_error(404)
    except (Exception, SystemExit) as e:
        _log(f"GET {path} failed: {e.__class__.__name__}: {str(e)[:200]}")
        try:
            _json(handler, {"ok": False}, 500)
        except (Exception, SystemExit):
            pass


def handle_post(handler, path, query):
    import arrange
    import kit as kit_mod
    try:
        refused = arrange.guard(handler, "application/json", POST_CAP, path)
        if refused is None and _cross_site(handler):
            refused = (403, arrange.NOT_UNDERSTOOD)
        if refused:
            arrange._drain(handler)
            return _json(handler, {"ok": False, "words": refused[1]}, refused[0])
        n = int(handler.headers.get("Content-Length"))
        try:
            body = json.loads(handler.rfile.read(n).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return _json(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)
        if path != "/kit-rename":
            return _json(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 404)
        if (not isinstance(body, dict) or set(body) != {"shoot", "name"} or not isinstance(body["shoot"], str)
                or not 1 <= len(body["shoot"]) <= 200 or not isinstance(body["name"], str) or len(body["name"]) > RAW_NAME_MOST):
            return _json(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)
        kit = arrange.kit_by_name(body["shoot"])
        if kit is None:
            return _json(handler, {"ok": False, "words": W("not_a_kit")}, 400)
        try:
            r = kit_mod.set_shown_name(kit, body["name"])
        except kit_mod.RenameTrouble as e:
            return _json(handler, {"ok": False, "why": e.why, "words": str(e)}, 409 if e.why == "busy" else 400)
        except OSError as e:
            _log(f"kit-rename: couldn't save the record ({e.__class__.__name__})")
            return _json(handler, {"ok": False, "words": W("didnt")}, 500)
        return _json(handler, {"ok": True, "name": r["name"], "changed": r["changed"]})
    except (Exception, SystemExit) as e:
        _log(f"POST {path} failed: {e.__class__.__name__}: {str(e)[:200]}")
        try:
            _json(handler, {"ok": False, "words": W("didnt")}, 500)
        except (Exception, SystemExit):
            pass


def main():
    if sys.argv[1:] == ["data"]:
        print(json.dumps(data(), indent=1, ensure_ascii=False))
        return 0
    print(__doc__.split("\n\n")[0])
    return 2


if __name__ == "__main__":
    sys.exit(main())
