#!/usr/bin/env python3
"""The post kits page: the post kits first (Nicole's v35, section 1, Dec 1; her screenshot 01, mock-ups/post-kits.html).

/make-posts on the posting server (the address the home page's Post kits tile already goes to; home_base.py hands
the page over to this file). Top to bottom, as her screenshot:

    "Your post kits", her one line with "What's a post kit?" (opens her two sentences), ONE orange + New post kit
    the how-to (a paragraph, two steps, + Make my first post kit): ONLY for someone with no post kit at all
    a search box and "4 post kits, newest first"
    My vault, then Single posts: two matching cream rows (up to three small previews; with nothing in it, one
        small + spot, never three empty squares; a line; one button each, the same size, lined up)
    the post kits, five across: the whole card opens the kit; a ⋯ menu with Rename and Archive; a ✎ by the name;
        what was made on each ("3 reels", "2 carousels", "5 stories"); with fewer than 3 photos one photo fills
        the card; the pictures are 520 px copies, not the tiny thumbs
    "See archived (2)" at the bottom

The look is the HOME look (home.HOME_LOOK: Helvetica, #EDEAE4, #F5F3EF, #111, #6E6A64, #D9603A), in ONE block (CSS).

TWO HOOKS for the boxes another file draws (her sections 2 and 3: the + New post kit box and the Single post box):
    + New post kit    calls  window.open_new_kit_box({from: 'post-kits', done})    when a script on the page defines it
    + Single post     calls  window.open_single_post_box({from: 'post-kits', done}) when a script on the page defines it
A box's own markup, styles and script are added to this page through EXTRA_PARTS (callables returning
{"css", "html", "js"}). Until a box is there each button falls back to what version 11 does: + New post kit opens the
computer's own folder window and makes the shoot from that folder (POST /make-new, as + A new shoot does); + Single
post asks what kind of video it is and opens the computer's own file window (POST /make-single). SINGLES_HREF is the
Single posts page's address once there is one; until then the row opens the single posts right under itself.

Routes (the posting server checks the Host first; these check it again):
    GET  /post-kits-data          what the page draws: names, numbers and picture addresses, never a path
    GET  /kit-cover?kit=&i=       one of a kit's up to three pictures at 520 px (the pickers' own small copy when
                                  there is one; else made once into ~/.studio/home-thumbs/)
    POST /kit-rename {"shoot": "<kit folder>", "name": "<new name>"}
                                  rename what the Assistant SHOWS (kit.set_shown_name: only "shown_name" in the kit's
                                  own record; the folder and their photo folder are never renamed). Through
                                  arrange.guard, every field checked. {"ok", "name", "changed"} or {"ok": false, "words"}
Archive and Put it back are home_base.py's POST /kit-archive, as before.

    python3 post_kits.py data     print what /post-kits-data answers (changes nothing)

Her words are in WORDS, whole (tests/post_kits_check.py compares them with her mock-up). Ours are in OUR_WORDS, each
a draft for Dustin and Nicole.
"""
import html
import json
import os
import sys
import threading
from pathlib import Path
from urllib.parse import parse_qs, quote

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import brand  # noqa: E402
import this_computer  # noqa: E402
this_computer.utf8_output()

HOME = Path(os.environ.get("STUDIO_HOME", Path.home() / ".studio"))
COVER_EDGE = 520                # the sharper copies (her last bullet): the pickers' small-copy size
COVERS = 3                      # a card shows three photos, or one when the kit has fewer than three
SHOWN_AT_FIRST = 40             # her page shows them all; past this many a "Show older" button (ours: theirs to confirm)
ROW_PREVIEWS = 3                # each cream row: up to the three newest
COVER_FROM_PICKS = True         # a card's photos: the ones they chose for the reel first, then the first ones (ours)
TALKING_APART = True            # "1 reel" and "1 talking reel" as two chips, as her mock-up's cards (False: one count)
SINGLES_HREF = None             # the Single posts page (her screenshot 04), once it exists; None: the row opens them here
POST_CAP = 2000
RAW_NAME_MOST = 400             # a typed name as it arrives; what is kept is capped by posts.SHOWN_NAME_MAX
EXTRA_PARTS = []                # the boxes this page's two buttons open: callables returning {"css", "html", "js"}

# ---------- the words ----------
# Nicole's, from mock-ups/post-kits.html and UPDATE-v35.md section 1 and 3, whole. <em> is hers. {…} is filled in.
WORDS = {
    "h1": "Your <em>post kits</em>",
    "sub": "Everything you make from a shoot lives in its post kit.",
    "what": "What's a post kit?",
    "what_p": "One place for everything you'll post from a shoot. Inside it you make your reels, design your carousels and stories, and when a piece is ready it goes to your posting queue. Nothing is ever posted for you.",
    "new": "+ New post kit",
    "first_p": "When your editing is done, start here. Each shoot gets its own post kit: one place to make its reels, carousels and stories.",
    "first_1": "Add your finished photos and videos.",
    "first_1s": "As many as you like, or a whole folder. The Assistant makes its own copies; yours aren't moved or changed.",
    "first_2": "Name it and press Make my post kit.",
    "first_2s": "It opens right away, ready for your first reel.",
    "first_go": "+ Make my first post kit",
    "find": "Find a post kit",
    "count": "{n} post kits, newest first",
    "v_name": "My vault",
    "v_small": "Every photo and video from all your shoots, in one place · {n} photos",
    "v_open": "Open my vault",
    "sp_name": "Single posts",
    "sp_small": "When you just want to make one post, not a whole post kit",
    "sp_n": "{n} posts",
    "sp_add": "+ Single post",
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

# Ours, where hers has none. Each is a draft for Dustin and Nicole.
OUR_WORDS = {
    "count_one": "1 post kit, newest first",
    "v_small_one": "Every photo and video from all your shoots, in one place · 1 photo",
    "v_opening": "Opening your vault…",
    "v_cant": "Your vault couldn't be opened just now. Try again in a moment.",
    "sp_one": "1 post",
    "loading": "Loading…",
    "cant": "I can't reach your post kits right now.",
    "not_running": "The Assistant isn't running right now. Ask the Assistant to show the home page.",
    "didnt": "That didn't work. Try again in a moment.",
    "not_a_kit": "That post kit isn't in your content folder anymore.",
    "older": "Show {n} older post kit{s}",
    "only": "Show only the {n} most recent",
    # the two buttons' fall-back, until the boxes of her sections 2 and 3 are on this page (what version 11 does)
    "picking": "Pick the folder in the window that just opened…",
    "name_label": "A name for this shoot",
    "name_go": "Use this name",
    "sp_ask": "What kind of video is it?",
    "sp_talk": "Talking to camera",
    "sp_clip": "A clip, no talking",
    "sp_picking": "Pick your video in the window that opened. It's copied, never moved.",
    "sp_cancel": "Never mind",
    "sp_talk_tag": "Talking to camera",
    "sp_clip_tag": "A clip",
    "sp_row_aria": "Single posts: see the ones you've made",
    "plus_aria": "Nothing here yet",
}


def W(key):
    return WORDS[key] if key in WORDS else OUR_WORDS[key]


# ---------- the look: the home look, ONE block. Her mock-up's own rules on our markup; the tokens are home.HOME_LOOK's ----------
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
.mname{display:flex;gap:8px;align-items:center;justify-content:flex-end;flex-wrap:wrap;margin-top:8px}
.mname label{font-size:13px;color:var(--ink-2)}
.mname input{font:700 15px/1.2 var(--sans);padding:9px 11px;border:1px solid var(--edge);background:#fff;border-radius:0;min-width:0;flex:0 1 260px}
.plain{border:1px solid var(--ink);background:#fff;padding:9px 12px;font:700 13px/1 var(--sans);cursor:pointer}
.plain:hover{background:var(--ink);color:#fff}.plain[disabled]{opacity:.5;cursor:default}
.what{margin:14px 0 0;max-width:620px;background:var(--paper);padding:14px 16px;font-size:14px}
.what b{display:block;margin-bottom:2px}
.tools{display:flex;gap:10px;align-items:center;margin:22px 0 14px}
.find{flex:1;max-width:340px;font:400 15px/1 var(--sans);padding:11px 13px;border:1px solid var(--edge);background:#fff;border-radius:0}
.find:focus{outline:0;border-color:var(--ink)}
.count{margin-left:auto;font-size:13px;color:var(--ink-2)}
/* My vault and Single posts: two matching cream rows */
.rowc{display:grid;grid-template-columns:auto minmax(0,1fr) auto;gap:16px;align-items:center;background:var(--paper);padding:10px 14px 10px 10px;cursor:pointer;margin-bottom:10px;outline:2px solid transparent;outline-offset:-2px}
.rowc:hover,.rowc:focus-visible{outline-color:var(--ink)}
.rowc .ims{display:flex;gap:3px}
.rowc .ims span{display:block;width:54px;height:54px;background:var(--placeholder);overflow:hidden}
.rowc .ims span img{display:block;width:100%;height:100%;object-fit:cover}
.rowc .ims span.plus{display:grid;place-items:center;background:none;border:1.5px dashed var(--dash);color:var(--ink-2);font-size:20px;line-height:1}
.rowc b{font:700 17px/1.1 var(--sans);display:block}
.rowc small{color:var(--ink-2);font-size:13px;overflow-wrap:anywhere}
.rowc .go{border:1px solid var(--ink);background:#fff;padding:9px 12px;font:700 13px/1 var(--sans);width:150px;text-align:center;cursor:pointer}
.rowc .go:hover{background:var(--ink);color:#fff}.rowc .go[disabled]{opacity:.5;cursor:default}
.rowsaid{margin:-4px 0 10px;font-size:13px;color:var(--ink-2);overflow-wrap:anywhere}
.rowsaid:empty{display:none}
.spask{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin:-2px 0 12px;font-size:14px}
.spask b{margin-right:4px}
.grid{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:10px;margin-top:4px}
@media(max-width:1000px){.grid{grid-template-columns:repeat(4,minmax(0,1fr))}}
@media(max-width:780px){.grid{grid-template-columns:repeat(3,minmax(0,1fr))}}
@media(max-width:520px){.grid{grid-template-columns:repeat(2,minmax(0,1fr))}}
.grid>p{grid-column:1/-1;margin:0;color:var(--ink-2)}
.splist{margin:0 0 14px}
.kit{position:relative;background:var(--paper);cursor:pointer;outline:2px solid transparent;outline-offset:-2px;transition:outline-color .15s;min-width:0}
.kit:hover,.kit:focus-visible{outline-color:var(--ink)}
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
/* first time: no post kits yet */
.first{max-width:680px;margin:26px 0 0}
.first p{margin:0 0 14px;font-size:16px}
.steps{display:grid;gap:10px;margin:18px 0 22px}
.step{display:grid;grid-template-columns:34px minmax(0,1fr);gap:12px;align-items:start;background:var(--paper);padding:14px}
.step i{font:700 15px/34px var(--sans);font-style:normal;text-align:center;background:var(--ink);color:#fff;width:34px;height:34px}
.step b{display:block;font-size:16px}
.step small{color:var(--ink-2);font-size:13.5px}
body.empty .tools,body.empty #grid,body.empty .archived,body.empty .sub,body.empty .what,body.empty #olderBox{display:none!important}
.toast{position:fixed;left:50%;bottom:22px;transform:translateX(-50%) translateY(20px);background:var(--ink);color:#fff;padding:11px 16px;font-size:14px;opacity:0;transition:.25s;z-index:30;pointer-events:none;max-width:calc(100% - 32px)}
.toast.on{opacity:1;transform:translateX(-50%) translateY(0)}
.note{display:block;font-size:13px;color:var(--ink-2);margin-top:6px;min-height:1em}
@media(max-width:600px){.head{margin-top:22px}.new{width:100%;justify-content:center}.said{text-align:left}.mname{justify-content:flex-start}.count{display:none}
 .rowc{grid-template-columns:auto minmax(0,1fr)}.rowc .go{grid-column:1/-1;width:100%}.bar .when{display:none}}
@media(prefers-reduced-motion:reduce){.toast,.kit{transition:none}}
"""
# the few tokens her mock-up has that the home page's block does not (same family: her own values)
CSS_TOKENS = ":root{--accent-dark:#c4532f;--accent-pale:#e4c3b5;--edge:#d8d3cb;--dash:#bdb7ae}"

JS = r"""
const SHOWN = %(shown)d, SINGLES_HREF = %(singles_href)s;
let KITS = [], VAULT = null, SINGLES = {count: 0, pics: [], list: []}, showAll = false, archOn = false, spOn = false, got = false;
let editing = 0, again = false;                 // a name being typed: the list is not redrawn under it
const kitUrl = f => '/content/' + encodeURIComponent(f) + '/Post%%20kit.html';
const say = t => { const e = $('toast'); e.textContent = t; e.classList.add('on'); clearTimeout(say.t); say.t = setTimeout(() => e.classList.remove('on'), 2600); };
const post = (path, body) => fetch(path, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)}).then(r => r.json());
const img = u => `<span><img src="${esc(u)}" alt="" loading="lazy" onerror="lost(this)"></span>`;
// a picture that can't be had: in a row its square goes (a row never shows an empty square: one + spot instead)
function lost(im){ const s = im.parentNode, box = s.parentNode; if (box && box.dataset.row) { s.remove(); if (!box.children.length) box.innerHTML = PLUS; } else im.remove(); }
const PLUS = `<span class="plus" role="img" aria-label="${esc(W.plus_aria)}">+</span>`;
const n1 = (n, one, more) => many(n) + ' ' + (n === 1 ? one : more);
function chips(m){
  const out = [];
  if (m.reels) out.push(n1(m.reels, W.reel, W.reels));
  if (m.talking) out.push(n1(m.talking, W.talking_reel, W.talking_reels));
  if (m.carousels) out.push(n1(m.carousels, W.carousel, W.carousels));
  if (m.stories) out.push(n1(m.stories, W.story, W.stories));
  return out.length ? out.map(t => `<span>${esc(t)}</span>`).join('') : `<span class="none">${esc(W.none_made)}</span>`;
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
    location.href = kitUrl(k.folder);                // the whole card opens the kit
  };
  el.onkeydown = e => { if (e.key === 'Enter' && e.target === el) el.click(); if (e.key === 'Escape') closeMenus(); };
  return el;
}
function closeMenus(){ document.querySelectorAll('.kit .menu').forEach(m => { m.hidden = true; }); document.querySelectorAll('.kit .more').forEach(b => b.setAttribute('aria-expanded', 'false')); }
// Rename, right on the card: only the name the Assistant shows. Enter or a click away saves; Escape leaves it.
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
  if (box.dataset.sig === sig) return;              // the same pictures: left alone
  box.dataset.sig = sig;
  box.innerHTML = (pics && pics.length) ? pics.slice(0, 3).map(img).join('') : PLUS;
}
function drawRows(){
  const v = VAULT;
  $('vault').hidden = !v || (!KITS.length && !v.photos);
  if (v) { $('vSmall').textContent = v.photos === 1 ? W.v_small_one : fill(W.v_small, {n: many(v.photos)}); rowPics('vIms', v.pics); }
  const s = SINGLES;
  $('spSmall').textContent = W.sp_small + (s.count ? ' · ' + (s.count === 1 ? W.sp_one : fill(W.sp_n, {n: many(s.count)})) : '');
  rowPics('spIms', s.pics);
  const list = $('spList');
  list.hidden = !(spOn && s.list && s.list.length);
  list.innerHTML = '';
  (s.list || []).forEach(x => {
    const a = document.createElement('a'); a.className = 'kit'; a.href = kitUrl(x.folder); a.style.textDecoration = 'none'; a.style.color = 'inherit';
    const meta = [x.date ? niceDay(x.date) : '', x.as === 'talking' ? W.sp_talk_tag : W.sp_clip_tag].filter(Boolean).join(' · ');
    a.innerHTML = `<div class="tx"><div class="nm"><b>${esc(x.name)}</b></div><div class="meta">${esc(meta)}</div></div>`;
    list.append(a);
  });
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

// ---- + New post kit: the box's hook, or (until the box is on this page) the computer's own folder window ----
let making = false;
const newSay = t => { $('newSay').textContent = t || ''; };
function nameBox(name){ const f = $('mName'); f.hidden = name == null; $('mNmGo').disabled = false; if (name != null) { $('mNm').value = name; $('mNm').focus(); $('mNm').select(); } }
function newBtns(off){ $('newBtn').disabled = off; $('firstBtn').disabled = off; }
async function follow(){
  making = true; newBtns(true);
  for (;;) {
    let j = null; try { j = await (await fetch('/make-new-status', {cache: 'no-store'})).json(); } catch (e) {}
    if (j && j.state === 'done' && typeof j.kit === 'string') { newSay(j.words); location.href = kitUrl(j.kit); return; }
    if (j && j.state === 'taken') { making = false; newBtns(false); newSay(j.words || W.didnt); nameBox(j.name || ''); return; }
    if (j && (j.state === 'stopped' || j.state === 'none' || j.state === 'done')) { making = false; newBtns(false); newSay(j.words || W.didnt); return; }
    if (j && j.words) newSay(j.words);
    await new Promise(r => setTimeout(r, 700));
  }
}
async function pickFolderInstead(){
  if (making) return;
  if (!live) { newSay(W.not_running); return; }
  newBtns(true); nameBox(null); newSay(W.picking);
  let d = null;
  try { d = await post('/make-new', {}); } catch (e) { d = {ok: false, words: W.not_running}; }
  if (d && d.state === 'working') { newSay(d.words); follow(); return; }
  newBtns(false); newSay((d && d.words) || W.didnt);
}
function newKit(){
  clicked('posts');
  if (typeof window.open_new_kit_box === 'function') { window.open_new_kit_box({from: 'post-kits', done: load}); return; }
  pickFolderInstead();
}
async function useName(e){
  e.preventDefault(); if (making) return;
  $('mNmGo').disabled = true;
  let d = null;
  try { d = await post('/make-new-name', {name: $('mNm').value}); } catch (e2) { d = {ok: false, state: 'taken', words: W.not_running}; }
  if (d && d.state === 'working') { nameBox(null); newSay(d.words); follow(); return; }
  newSay((d && d.words) || W.didnt);
  if (d && d.state === 'taken') { $('mNmGo').disabled = false; $('mNm').focus(); } else nameBox(null);
}

// ---- + Single post: the box's hook, or (until then) "What kind of video is it?" and the computer's own file window ----
let singling = false;
const spSay = t => { $('spSay').textContent = t || ''; };
async function followSingle(){
  singling = true; $('spBtn').disabled = true;
  for (;;) {
    let j = null; try { j = await (await fetch('/make-single-status', {cache: 'no-store'})).json(); } catch (e) {}
    if (j && j.state === 'done' && j.go && typeof j.kit === 'string') { const u = j.go[j.as] || kitUrl(j.kit); if (typeof u === 'string' && u.charAt(0) === '/' && u.charAt(1) !== '/') { location.href = u; return; } }
    if (j && j.state !== 'working') { singling = false; $('spBtn').disabled = false; spSay(j.words || W.didnt); load(); return; }
    if (j && j.words) spSay(j.words);
    await new Promise(r => setTimeout(r, 700));
  }
}
async function singleAs(kind){
  if (singling) return;
  $('spAsk').hidden = true;
  if (!live) { spSay(W.not_running); return; }
  $('spBtn').disabled = true; spSay(W.sp_picking);
  let d = null;
  try { d = await post('/make-single', {as: kind}); } catch (e) { d = {ok: false, words: W.not_running}; }
  if (d && d.state === 'working') { spSay(d.words); followSingle(); return; }
  $('spBtn').disabled = false; spSay((d && d.words) || W.didnt);
}
function newSingle(){
  if (typeof window.open_single_post_box === 'function') { window.open_single_post_box({from: 'post-kits', done: load}); return; }
  spSay(''); $('spAsk').hidden = !$('spAsk').hidden;
  if (!$('spAsk').hidden) $('spTalk').focus();
}
function openSingles(){
  if (SINGLES_HREF) { location.href = SINGLES_HREF; return; }
  spOn = !spOn; $('single').setAttribute('aria-expanded', spOn ? 'true' : 'false'); drawRows();
}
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
$('mName').addEventListener('submit', useName);
$('vault').onclick = openVault;
$('vault').onkeydown = e => { if (e.key === 'Enter' && e.target === $('vault')) openVault(); };
$('single').onclick = e => { if (e.target.closest('#spBtn')) { e.stopPropagation(); newSingle(); return; } openSingles(); };
$('single').onkeydown = e => { if (e.key === 'Enter' && e.target === $('single')) openSingles(); };
$('spTalk').onclick = () => singleAs('talking'); $('spClip').onclick = () => singleAs('clip'); $('spNo').onclick = () => { $('spAsk').hidden = true; };
document.addEventListener('click', e => { if (!e.target.closest('.kit')) closeMenus(); });
load().then(d => watch(d && d.stamp, load));
"""


def _json_script(obj):
    return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")


def page_html():
    """The page. Everything it lists comes from /post-kits-data afterwards; nothing of a kit's is in the markup."""
    import home
    import home_base
    import posts
    e = html.escape
    words = dict(WORDS)
    words.update(OUR_WORDS)
    words["clips"] = home_base.W("clips")           # JS_SHARED's countWords wants it
    parts = []
    for make in EXTRA_PARTS:                        # the boxes the two buttons open (see the top of this file)
        try:
            p = make() or {}
            parts.append({k: str(p.get(k) or "") for k in ("css", "html", "js")})
        except (Exception, SystemExit):  # noqa: BLE001  (a box that can't be drawn never takes the page with it)
            continue
    body = (
        f"<div class='head'><div><h1>{W('h1')}</h1>"
        f"<p class='sub'>{e(W('sub'))} <button class='lnk' type='button' id='whatBtn' aria-expanded='false' aria-controls='what'>{e(W('what'))}</button></p></div>"
        f"<button class='new' type='button' id='newBtn'>{e(W('new'))}</button></div>"
        f"<p class='said' id='newSay' role='status'></p>"
        f"<form class='mname' id='mName' hidden><label for='mNm'>{e(W('name_label'))}</label>"
        f"<input id='mNm' type='text' maxlength='120' autocomplete='off'>"
        f"<button class='plain' id='mNmGo' type='submit'>{e(W('name_go'))}</button></form>"
        f"<div class='what' id='what' hidden><b>{e(W('what'))}</b>{e(W('what_p'))}</div>"
        # the how-to: only for someone with no post kits yet
        f"<div class='first' id='first' hidden><p>{e(W('first_p'))}</p><div class='steps'>"
        f"<div class='step'><i>1</i><div><b>{e(W('first_1'))}</b><small>{e(W('first_1s'))}</small></div></div>"
        f"<div class='step'><i>2</i><div><b>{e(W('first_2'))}</b><small>{e(W('first_2s'))}</small></div></div></div>"
        f"<button class='new' type='button' id='firstBtn'>{e(W('first_go'))}</button></div>"
        f"<div class='tools'><input class='find' id='find' type='search' placeholder='{e(W('find'), quote=True)}' aria-label='{e(W('find'), quote=True)}'>"
        f"<span class='count' id='count'></span></div>"
        # My vault, then Single posts: two matching rows, the two buttons the same size and lined up
        f"<div class='rowc' id='vault' tabindex='0' role='link' hidden><div class='ims' id='vIms'></div>"
        f"<div><b>{e(W('v_name'))}</b><small id='vSmall'></small></div>"
        f"<button class='go' type='button' id='vGo'>{e(W('v_open'))}</button></div><p class='rowsaid' id='vSay' role='status'></p>"
        f"<div class='rowc' id='single' tabindex='0' role='button' aria-expanded='false' aria-label='{e(W('sp_row_aria'), quote=True)}'><div class='ims' id='spIms'></div>"
        f"<div><b>{e(W('sp_name'))}</b><small id='spSmall'>{e(W('sp_small'))}</small></div>"
        f"<button class='go' type='button' id='spBtn'>{e(W('sp_add'))}</button></div>"
        f"<div class='spask' id='spAsk' hidden><b>{e(W('sp_ask'))}</b>"
        f"<button class='plain' type='button' id='spTalk'>{e(W('sp_talk'))}</button>"
        f"<button class='plain' type='button' id='spClip'>{e(W('sp_clip'))}</button>"
        f"<button class='lnk' type='button' id='spNo'>{e(W('sp_cancel'))}</button></div>"
        f"<p class='rowsaid' id='spSay' role='status'></p>"
        f"<div class='grid splist' id='spList' hidden></div>"
        f"<div class='grid' id='grid'><p>{e(W('loading'))}</p></div><div class='more-box' id='olderBox'></div>"
        f"<div class='archived'><button class='lnk' type='button' id='archBtn' aria-expanded='false' aria-controls='arch'>{e(W('see_arch').format(n=0))}</button>"
        f"<div class='grid archlist' id='arch' hidden></div></div>"
        + "".join(p["html"] for p in parts) +
        "<div class='toast' id='toast' role='status' aria-live='polite'></div>")
    script = ("const W = " + _json_script(words) + ";const NAME_MAX = " + str(posts.SHOWN_NAME_MAX) + ";"
              + home_base.JS_SHARED
              + JS % {"shown": SHOWN_AT_FIRST, "singles_href": _json_script(SINGLES_HREF)}
              + "".join("\n" + p["js"] for p in parts))
    return ("<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>{e(brand.title('Your post kits'))}</title><style>{home.HOME_LOOK}{CSS_TOKENS}{CSS}{''.join(p['css'] for p in parts)}</style></head><body>"
            f"<div class='wrap'><div class='bar'>{brand.bar()}<a class='home' href='/home'>{e(W('home'))}</a>"
            f"<span class='when'>{e(home_base.today_words())}</span></div>"
            f"{body}</div><script>{script}</script></body></html>")


# ---------- what the page reads ----------

def cover_url(folder, i):
    return f"/kit-cover?kit={quote(folder, safe='')}&i={i}"


def _cover_photos(kit, rec):
    """Up to COVERS of a kit's photos for its card, as [(row or None, the photo's file)]: the ones on its numbered
    list (those they chose for the reel first, COVER_FROM_PICKS), else the first photos in its folder."""
    import arrange
    import kit as kit_mod
    rows = arrange.sheet_rows(kit)
    out = []
    if rows:
        by = {r["n"]: r for r in rows if isinstance(r, dict) and type(r.get("n")) is int}
        order = []
        if COVER_FROM_PICKS:
            try:
                import wrapped
                order = [n for n in wrapped._favs(kit, rec) if n in by]
            except (Exception, SystemExit):  # noqa: BLE001
                order = []
        order += [n for n in by if n not in order]
        for n in order:
            src = arrange.photo_path(kit, rec, by[n])
            if src is not None:
                out.append((by[n], src))
            if len(out) == COVERS:
                break
        if out:
            return out
    return [(None, Path(p)) for p in kit_mod.photo_list(kit, rec)[:COVERS]]


_COVER_LOCK = threading.Lock()


def kit_cover(name, i):
    """The i-th (1 to COVERS) picture of a kit at COVER_EDGE px, or None. The pickers' own small copy of that photo
    when it is already made (nothing is made twice); else a copy made once into ~/.studio/home-thumbs/, named for
    the photo as it is now (its size and time), so a photo exported again gets a new copy and none is written over.
    The kit is found only by its exact folder name in Your Content (arrange.kit_by_name), never by a path."""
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
        with _COVER_LOCK:
            if dst.is_file():
                return dst
            dst.parent.mkdir(parents=True, exist_ok=True)
            tmp = dst.with_name(f".{dst.stem}.{os.getpid()}-{threading.get_ident()}.part.jpg")
            try:
                if not kit_mod.fit(src, tmp, (COVER_EDGE, COVER_EDGE)) or not tmp.is_file():
                    return None
                this_computer.replace(tmp, dst)         # our own scratch copy into our own cache
            finally:
                try:
                    tmp.unlink()
                except OSError:
                    pass
        return dst if dst.is_file() else None
    except (Exception, SystemExit):  # noqa: BLE001
        return None


def _pics(folder, photos):
    """A card's picture addresses: three, or ONE when the kit has fewer than three photos (her rule), or none."""
    n = COVERS if photos >= COVERS else (1 if photos >= 1 else 0)
    return [cover_url(folder, i) for i in range(1, n + 1)]


def kits():
    """Every post kit as its card shows it: home_base.kits() (shown names, newest first, archived or not) with what
    was made from it (wrapped.made_counts: each reel once) and its picture addresses."""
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
        except (Exception, SystemExit):  # noqa: BLE001  (one odd kit never hides the others)
            pass
        if not TALKING_APART:
            made["reels"], made["talking"] = made["reels"] + made["talking"], 0
        out.append({"folder": k["folder"], "name": k["name"], "date": k["date"], "photos": k["photos"], "archived": k["archived"],
                    "made": made, "pics": _pics(k["folder"], k["photos"])})
    return out


def vault_row():
    """The My vault row: how many photos, and up to three previews (the newest shoots that have photos). None when
    there is no content folder yet. Reads only: the vault is made by a press, never because this page was loaded."""
    import posts
    import vault_page
    h = posts.home()
    if not h or not (h / posts.CONTENT_NAME).is_dir():
        return None
    f = vault_page.card_facts()
    return {"photos": f["photos"], "made": f["made"], "pics": [cover_url(x, 1) for x in f["thumbs"][:ROW_PREVIEWS]]}


def singles_row():
    """The Single posts row: how many, up to three previews of the newest, and the list the row opens while there
    is no Single posts page (SINGLES_HREF). Today a single post is version 11's (one_video.py: one video with a
    home of its own); when her "one standing post kit" is built this is the one function to point at it."""
    import one_video
    import posts
    import kit as kit_mod
    h = posts.home()
    content = (h / posts.CONTENT_NAME) if h else None

    def shown(x):       # a single post they renamed (its own page has Rename) is listed under that name here too
        try:
            return kit_mod.shown_name(content / x["folder"]) if content else x["name"]
        except Exception:  # noqa: BLE001
            return x["name"]
    items = [{"folder": x["folder"], "name": shown(x) or x["name"], "date": x["date"], "as": x["as"]} for x in one_video.singles()]
    return {"count": len(items), "pics": [cover_url(x["folder"], 1) for x in items[:ROW_PREVIEWS]], "list": items}


def data():
    """What /post-kits-data answers. Each part fails soft."""
    out = {"ok": True, "kits": [], "vault": None, "singles": {"count": 0, "pics": [], "list": []}, "stamp": ""}
    try:
        out["kits"] = kits()
    except (Exception, SystemExit) as e:  # noqa: BLE001
        out["problem_kits"] = e.__class__.__name__      # the page then says it can't reach them, never "no post kits"
    try:
        out["vault"] = vault_row()
    except (Exception, SystemExit):  # noqa: BLE001
        pass
    try:
        out["singles"] = singles_row()
    except (Exception, SystemExit):  # noqa: BLE001
        pass
    try:
        import home
        out["stamp"] = home.fingerprint()
    except Exception:  # noqa: BLE001
        pass
    return out


# ---------- the routes ----------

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
    """GET /post-kits-data and /kit-cover: only for this server's own page (its own Host; never another website)."""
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
    except (Exception, SystemExit) as e:  # noqa: BLE001
        _log(f"GET {path} failed: {e.__class__.__name__}: {str(e)[:200]}")
        try:
            _json(handler, {"ok": False}, 500)
        except (Exception, SystemExit):  # noqa: BLE001
            pass


def handle_post(handler, path, query):
    """POST /kit-rename {"shoot": "<kit folder>", "name": "<new name>"}: only from this server's own page (the
    pickers' guard: Host, Origin, type, length), every field checked, only a kit that is in Your Content right now
    (its exact folder name, a real folder, never a link). Only the name the Assistant shows changes."""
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
    except (Exception, SystemExit) as e:  # noqa: BLE001
        _log(f"POST {path} failed: {e.__class__.__name__}: {str(e)[:200]}")
        try:
            _json(handler, {"ok": False, "words": W("didnt")}, 500)
        except (Exception, SystemExit):  # noqa: BLE001
            pass


def main():
    if sys.argv[1:] == ["data"]:
        print(json.dumps(data(), indent=1, ensure_ascii=False))
        return 0
    print(__doc__.split("\n\n")[0])
    return 2


if __name__ == "__main__":
    sys.exit(main())
