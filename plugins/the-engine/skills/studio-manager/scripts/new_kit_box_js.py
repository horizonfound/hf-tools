#!/usr/bin/env python3
"""The + New post kit box as a page draws it (new_kit_box.py serves this at GET /box.js): its look, its markup and
ONE function, open_new_kit_box(opts). A page includes <script src='/box.js'></script> and calls it; nothing else
of the box lives in the page. Every class and id starts with "nkb" so it sits on any page without touching that
page's own styles, and the look is ONE block (LOOK), the home look's own colours and Helvetica (Nicole's
screenshots 02 and 03; Dustin, Dec 1).

The page never sees a path: a chosen file is an id, a name and /box-thumb; a dragged file is sent to this
computer's own page server in pieces, each with its SHA-256 (see new_kit_box.py).
"""
import json

# The box's look, in one block. The colours are the home page's (home.HOME_LOOK), written here by value so the box
# looks the same on a page that wears another look.
LOOK = r"""
.nkb-pop{--nkb-acc:#D9603A;--nkb-bg:#EDEAE4;--nkb-card:#F5F3EF;--nkb-ink:#111;--nkb-ink2:#6E6A64;--nkb-line:#d8d3cb;--nkb-ph:#cfc9bf;
 --nkb-pale:#EBB7A4;--nkb-sans:"Helvetica Neue",Helvetica,Arial,sans-serif;
 position:fixed;inset:0;z-index:60;background:rgba(17,17,17,.45);display:none;place-items:center;padding:16px;
 font:400 15px/1.45 var(--nkb-sans);letter-spacing:-.01em;color:var(--nkb-ink);text-align:left}
.nkb-pop.on{display:grid}
.nkb-pop *{box-sizing:border-box}
.nkb-pop button{font:inherit;letter-spacing:inherit;color:inherit;border-radius:0}
.nkb-box{width:min(720px,100%);max-height:92vh;overflow:auto;background:#fff;padding:clamp(18px,3vw,28px)}
.nkb-box h2{margin:0;font:700 26px/1.1 var(--nkb-sans);letter-spacing:-.01em;color:var(--nkb-ink)}
.nkb-box h2 em{font-style:normal;color:var(--nkb-acc)}
.nkb-x{float:right;border:0;background:none;font-size:22px;line-height:1;cursor:pointer;padding:0 0 0 10px}
.nkb-back{display:block;border:0;background:none;padding:0 0 10px;font:700 13px/1 var(--nkb-sans);color:var(--nkb-ink);cursor:pointer;text-decoration:underline;text-underline-offset:3px}
.nkb-back[hidden]{display:none}
.nkb-lede{margin:8px 0 18px;color:var(--nkb-ink2);font-size:14.5px}
.nkb-row{border-top:1px solid var(--nkb-line);padding:16px 0}
.nkb-row.last{border-bottom:1px solid var(--nkb-line)}
.nkb-row[hidden]{display:none}
.nkb-lab{font:700 12px/1 var(--nkb-sans);letter-spacing:.02em;text-transform:uppercase;color:var(--nkb-ink2);margin-bottom:10px}
.nkb-drop{border:1.5px dashed #bdb7ae;background:var(--nkb-card);padding:18px;text-align:center}
.nkb-drop.over{border-color:var(--nkb-acc);background:#FBEEE9}
.nkb-drop b{display:block;font-size:15px;margin-bottom:10px}
.nkb-btns{display:flex;gap:8px;justify-content:center;flex-wrap:wrap}
.nkb-btns button{border:1px solid var(--nkb-ink);background:#fff;padding:9px 12px;font:700 13px/1 var(--nkb-sans);cursor:pointer}
.nkb-btns button:hover:not(:disabled){background:var(--nkb-ink);color:#fff}
.nkb-btns button:disabled{opacity:.5;cursor:default}
.nkb-btns button[hidden]{display:none}
.nkb-drop small{display:block;margin-top:10px;color:var(--nkb-ink2);font-size:12.5px}
.nkb-note{margin:8px 0 0;font-size:13px;color:var(--nkb-ink2);min-height:0}
.nkb-note:empty{display:none}
.nkb-picked{display:none;margin-top:10px}
.nkb-picked.on{display:block}
.nkb-top{display:flex;justify-content:space-between;align-items:baseline;font-size:13px;color:var(--nkb-ink2);margin-bottom:6px}
.nkb-top button,.nkb-switch button,.nkb-note button{background:none;border:0;padding:0;text-decoration:underline;text-underline-offset:3px;cursor:pointer;font-size:13px;color:var(--nkb-ink)}
.nkb-thumbs{display:grid;grid-template-columns:repeat(6,1fr);gap:4px;max-height:220px;overflow:auto;padding-right:4px}
/* v41: a scroll bar that is always there when there are more photos than fit (a Mac hides its own until you scroll) */
.nkb-thumbs::-webkit-scrollbar{width:9px}
.nkb-thumbs::-webkit-scrollbar-track{background:rgba(0,0,0,.06);border-radius:9px}
.nkb-thumbs::-webkit-scrollbar-thumb{background:rgba(0,0,0,.35);border-radius:9px}
.nkb-th.nkb-new{outline:3px solid var(--nkb-accent,#F07F5A);outline-offset:-3px}
.nkb-more{margin:6px 0 0;font-size:12.5px;color:var(--nkb-ink2);text-align:center}
.nkb-more[hidden]{display:none}
@media(max-width:560px){.nkb-thumbs{grid-template-columns:repeat(4,1fr)}}
.nkb-th{position:relative;aspect-ratio:1;background:var(--nkb-ph) center/cover no-repeat;cursor:pointer;border:0;padding:0;overflow:hidden}
.nkb-th.v{background-color:#3a3836;color:#fff}
.nkb-th video{width:100%;height:100%;object-fit:cover;display:block;pointer-events:none}
.nkb-th .nkb-play{position:absolute;inset:0;display:grid;place-items:center;font-size:20px;color:#fff;pointer-events:none}
.nkb-th .nkb-fn{position:absolute;left:4px;right:24px;top:4px;font-size:10px;line-height:1.2;color:#fff;text-align:left;overflow:hidden;white-space:nowrap;text-overflow:ellipsis;pointer-events:none}
.nkb-th::after{content:'';position:absolute;top:4px;right:4px;width:16px;height:16px;border-radius:50%;border:1.5px solid #fff;background:rgba(0,0,0,.25)}
.nkb-th.on::after{background:var(--nkb-acc) url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16'%3E%3Cpath d='M4 8.2l2.6 2.6L12 5.4' fill='none' stroke='white' stroke-width='2'/%3E%3C/svg%3E") center/12px no-repeat;border-color:var(--nkb-acc)}
.nkb-th:not(.on){opacity:.45}
.nkb-th .nkb-vid{position:absolute;left:4px;bottom:4px;background:rgba(0,0,0,.6);color:#fff;font-size:10px;padding:2px 4px}
.nkb-th .nkb-up{position:absolute;left:0;right:0;bottom:0;height:4px;background:rgba(255,255,255,.5)}
.nkb-th .nkb-up i{display:block;height:100%;width:0;background:var(--nkb-acc)}
.nkb-nm{width:100%;font:700 18px/1.2 var(--nkb-sans);letter-spacing:-.01em;padding:11px 12px;border:1px solid #bdb7ae;border-radius:0;color:var(--nkb-ink);background:#fff}
.nkb-nm:focus{outline:0;border-color:var(--nkb-acc)}
.nkb-tiny{margin:8px 0 0;font-size:13px;color:var(--nkb-ink2)}
.nkb-mklab{font-size:12px;color:var(--nkb-ink2);margin:10px 0 6px}
.nkb-mklab:first-child{margin-top:0}
.nkb-makes{display:grid;gap:6px}
.nkb-makes.four{grid-template-columns:repeat(4,minmax(0,1fr))}
.nkb-makes.two{grid-template-columns:repeat(2,minmax(0,1fr))}
@media(max-width:560px){.nkb-makes.four{grid-template-columns:repeat(2,minmax(0,1fr))}}
.nkb-makes button{border:1px solid var(--nkb-line);background:#fff;padding:12px;text-align:left;cursor:pointer;font-size:14px}
.nkb-makes button b{display:block;font-size:15px}
.nkb-makes button small{color:var(--nkb-ink2);font-size:12px}
.nkb-makes button.on{border-color:var(--nkb-ink);outline:1.5px solid var(--nkb-ink);outline-offset:-2px}
.nkb-makes button:disabled{opacity:.5;cursor:default}
.nkb-makes[hidden],.nkb-mklab[hidden],.nkb-makes button[hidden]{display:none}
.nkb-makes.two.one{grid-template-columns:minmax(0,1fr)}
.nkb-go{margin-top:20px;width:100%;background:var(--nkb-acc);color:#fff!important;border:0;padding:15px;font:700 16px/1 var(--nkb-sans)!important;cursor:pointer}
.nkb-go:disabled{background:var(--nkb-pale);cursor:default}
.nkb-say{margin:10px 0 0;font-size:13.5px;color:var(--nkb-ink);min-height:0;text-align:center}
.nkb-say:empty{display:none}
.nkb-switch{margin:14px 0 0;font-size:13px;color:var(--nkb-ink2);text-align:center}
.nkb-switch[hidden]{display:none}
.nkb-making[hidden],.nkb-form[hidden]{display:none}
.nkb-box.nkb-no .nkb-lab,.nkb-box.nkb-no .nkb-drop,.nkb-box.nkb-no .nkb-picked,.nkb-box.nkb-no #nkbNameRow,.nkb-box.nkb-no #nkbMakeRow,.nkb-box.nkb-no .nkb-go,.nkb-box.nkb-no .nkb-switch,.nkb-box.nkb-no .nkb-lede{display:none!important}
.nkb-box.nkb-no .nkb-note{font-size:15px;color:var(--nkb-ink);margin:6px 0 0}
.nkb-there{margin-top:16px;border:1px solid var(--nkb-ink);background:#fff;padding:11px 16px;font:700 14px/1 var(--nkb-sans);cursor:pointer}
.nkb-there[hidden]{display:none}
.nkb-kit{display:grid;grid-template-columns:120px 1fr;gap:14px;align-items:center;background:var(--nkb-card);padding:12px;margin-top:6px}
.nkb-kit .im{aspect-ratio:4/3;background:var(--nkb-ph) center/cover no-repeat}
.nkb-kit b{display:block;font:700 16px/1.2 var(--nkb-sans);overflow-wrap:anywhere}
.nkb-kit small{display:block;margin-top:4px;color:var(--nkb-ink2);font-size:13px}
.nkb-bar{height:3px;background:var(--nkb-line);margin-top:10px;overflow:hidden}
.nkb-bar i{display:block;height:100%;width:0;background:var(--nkb-acc);transition:width .3s}
/* v36 section 13: a new single post's step 2, two ways side by side, and where each file came from */
.nkb-two{display:grid;grid-template-columns:1fr;gap:10px}
.nkb-two.lib{grid-template-columns:1fr 1fr}
@media(max-width:560px){.nkb-two.lib{grid-template-columns:1fr}}
.nkb-libway{border:1.5px dashed #bdb7ae;background:#fff;padding:18px;text-align:center;cursor:pointer;font:inherit;color:inherit}
.nkb-libway:hover{border-color:var(--nkb-ink)}
.nkb-libway[hidden]{display:none}
.nkb-libway b{display:block;font-size:15px;margin-bottom:6px}
.nkb-libway small{display:block;color:var(--nkb-ink2);font-size:12.5px;line-height:1.4}
.nkb-th .nkb-from{position:absolute;left:3px;bottom:3px;font:700 9px/1 var(--nkb-sans);background:rgba(255,255,255,.92);color:var(--nkb-ink);padding:2px 4px;pointer-events:none}
.nkb-th.lib .nkb-vid{left:auto;right:3px}
@media(prefers-reduced-motion:reduce){.nkb-bar i{transition:none}}
/* round 5 (Nicole, Dec 3, her mock-up single-ask.html): "Not sure what to post?" at the top of New single post */
.spcard{display:flex;justify-content:space-between;align-items:center;gap:14px;background:#F5F3EF;border:1.5px solid #E4DFD6;padding:16px 18px;margin:14px 0 4px;text-decoration:none;color:#16161A;font-family:"Helvetica Neue",Helvetica,Arial,sans-serif}
.spcard[hidden],.spor[hidden]{display:none}
.spcard:hover{border-color:#16161A}
.spcard b{display:block;font-size:16px}.spcard small{display:block;font-size:13.5px;color:#55545A;margin-top:2px}
.spgo{background:#D9603A;color:#fff;font-weight:700;font-size:14px;padding:10px 14px;white-space:nowrap}
.spor{margin:16px 0 4px;font:700 12px/1 "Helvetica Neue",Helvetica,Arial,sans-serif;letter-spacing:.06em;text-transform:uppercase;color:#55545A}
/* round 13 (Nicole's flow mock-up, Dec 4, flow-1 to flow-3): the ideas card under "Making <name>" */
.nkb-ia{margin-top:16px;background:#F5F3EF;padding:18px 20px;font-family:"Helvetica Neue",Helvetica,Arial,sans-serif;color:#16161A}
.nkb-ia[hidden]{display:none}
.nkb-bts{background:#fff;border:2px solid #D9603A;padding:14px 18px}.nkb-bts+.nkb-ia{margin-top:12px}
.nkb-bts h3{font-size:18px!important;line-height:1.2!important}.nkb-bts p{margin-bottom:10px!important}
.nkb-bts .btns{display:flex;gap:10px;flex-wrap:wrap}
.nkb-bts .yes{background:#16161A;color:#fff;border:0;border-radius:999px;padding:10px 18px;font:700 14.5px "Helvetica Neue",Helvetica,Arial,sans-serif;cursor:pointer}
.nkb-bts .not{background:#fff;color:#16161A;border:1.5px solid #16161A;border-radius:999px;padding:9px 18px;font:700 14.5px "Helvetica Neue",Helvetica,Arial,sans-serif;cursor:pointer}
.nkb-bts .note{margin:10px 0 0!important;font-size:12.5px!important}
.nkb-ia .ak{margin:0 0 6px;font:700 12px/1 "Helvetica Neue",Helvetica,Arial,sans-serif;letter-spacing:.06em;text-transform:uppercase;color:#D9603A}
.nkb-ia h3{margin:0 0 6px;font:700 22px/1.12 "Helvetica Neue",Helvetica,Arial,sans-serif;letter-spacing:-.01em}.nkb-ia h3 span{color:#D9603A}
.nkb-ia p{margin:0 0 12px;color:#55545A;font-size:14.5px;line-height:1.45}
.nkb-ia .copyline{display:flex;gap:8px}.nkb-ia code{flex:1;background:#fff;border:1.5px solid #16161A;padding:11px 12px;font:15px "Helvetica Neue",Helvetica,Arial,sans-serif;user-select:all}
.nkb-ia .btn{background:#D9603A;color:#fff;border:0;padding:12px 20px;font:700 15px "Helvetica Neue",Helvetica,Arial,sans-serif;cursor:pointer}
.nkb-ia .no{display:block;margin-top:10px;background:none;border:0;padding:0;font:13.5px "Helvetica Neue",Helvetica,Arial,sans-serif;color:#55545A;text-decoration:underline;cursor:pointer}
.nkb-ia .said{margin:8px 0 0!important;font-size:13.5px}
.nkb-ia .look{display:flex;gap:6px;margin:12px 0 4px}.nkb-ia .look img{width:46px;height:58px;object-fit:cover;opacity:.35;transition:opacity .3s}
.nkb-ia .look img.on{opacity:1;outline:2px solid #D9603A;outline-offset:1px}
.nkb-ia .dots::after{content:"";animation:nkbd 1.4s steps(4) infinite}@keyframes nkbd{0%{content:""}25%{content:"."}50%{content:".."}75%{content:"..."}}
.nkb-ia .ready{display:flex;gap:6px;margin:10px 0 14px}.nkb-ia .ready img{width:64px;height:80px;object-fit:cover}
.nkb-ia .go{display:inline-block;background:#16161A;color:#fff;padding:12px 18px;font:700 15px "Helvetica Neue",Helvetica,Arial,sans-serif;text-decoration:none}
.nkb-ia .sub{display:block;margin-top:10px;font-size:13.5px;color:#55545A}.nkb-ia .sub a,.nkb-ia .sub button{color:#16161A;background:none;border:0;padding:0;font:inherit;text-decoration:underline;cursor:pointer}
.nkb-making .nkb-done{color:#2F7D4F;font-weight:700}
@media(prefers-reduced-motion:reduce){.nkb-ia .dots::after{animation:none;content:"…"}.nkb-ia .look img{transition:none}}
"""

MARKUP = r"""
<div class="nkb-box" role="dialog" aria-modal="true" aria-labelledby="nkbT">
  <button class="nkb-x" type="button" id="nkbX"></button>
  <button class="nkb-back" type="button" id="nkbBack" hidden></button>
  <h2 id="nkbT"></h2>
  <a class="spcard" id="nkbIdeas" href="/single-ideas#ask" hidden><span><b id="nkbIdeasB"></b><small id="nkbIdeasS"></small></span><span class="spgo" id="nkbIdeasGo"></span></a>
  <div class="spor" id="nkbOr" hidden></div>
  <p class="nkb-lede" id="nkbLede"></p>
  <div class="nkb-form" id="nkbForm">
    <div class="nkb-row">
      <div class="nkb-lab" id="nkbLab"></div>
      <div class="nkb-two" id="nkbTwo">
      <div class="nkb-drop" id="nkbDrop">
        <b id="nkbDropB"></b>
        <div class="nkb-btns"><button type="button" id="nkbPickFiles"></button><button type="button" id="nkbPickFolder"></button></div>
        <small id="nkbTip"></small>
      </div>
      <button class="nkb-libway" type="button" id="nkbLibWay" hidden><b id="nkbLibB"></b><small id="nkbLibS"></small></button>
      </div>
      <p class="nkb-note" id="nkbNote" role="status"></p>
      <button class="nkb-there" type="button" id="nkbThere" hidden></button>
      <div class="nkb-picked" id="nkbPicked">
        <div class="nkb-top"><span id="nkbN"></span><span><button type="button" id="nkbAll"></button> &middot; <button type="button" id="nkbMore"></button></span></div>
        <div class="nkb-thumbs" id="nkbThumbs"></div><p class="nkb-more" id="nkbScrollMore" hidden></p>
      </div>
    </div>
    <div class="nkb-row last" id="nkbNameRow">
      <div class="nkb-lab" id="nkbNameLab"></div>
      <input class="nkb-nm" id="nkbNm" type="text" maxlength="60" autocomplete="off" disabled>
      <p class="nkb-tiny" id="nkbTiny"></p>
      <p class="nkb-note" id="nkbNmSay" role="status"></p>
    </div>
    <div class="nkb-row last" id="nkbMakeRow" hidden>
      <div class="nkb-lab" id="nkbMakeLab"></div>
      <div id="nkbMakes">
        <div class="nkb-mklab" id="nkbReelLab"></div>
        <div class="nkb-makes four">
          <button type="button" data-m="photos"></button><button type="button" data-m="bts"></button>
          <button type="button" data-m="broll"></button><button type="button" data-m="talking"></button>
        </div>
        <div class="nkb-mklab" id="nkbOrLab"></div>
        <div class="nkb-makes two"><button type="button" data-m="carousel"></button><button type="button" data-m="stories"></button></div>
      </div>
      <p class="nkb-note" id="nkbMakeSay" role="status"></p>
    </div>
    <button class="nkb-go" type="button" id="nkbGo" disabled></button>
    <p class="nkb-say" id="nkbSay" role="status"></p>
    <p class="nkb-switch" id="nkbSwitch"></p>
  </div>
  <div class="nkb-making" id="nkbMaking" hidden>
    <div class="nkb-kit"><div class="im" id="nkbMkIm"></div><div><b id="nkbMkName"></b><small id="nkbMkSay" role="status"></small>
      <div class="nkb-bar"><i id="nkbMkBar"></i></div></div></div>
    <p class="nkb-say" id="nkbMkNote"></p>
    <div class="nkb-ia nkb-bts" id="nkbBts" hidden></div>
    <div class="nkb-ia" id="nkbIa" hidden></div>
  </div>
</div>
"""

JS = r"""
(function(){
'use strict';
if (window.open_new_kit_box) return;
const W = __WORDS__;
const LOOK = __LOOK__;
const MARKUP = __MARKUP__;
const PHOTO = /\.(jpe?g|heic|png|webp)$/i, VIDEO = /\.(mov|mp4|m4v)$/i;
const NEEDS = __NEEDS__;
const DROP_MOST = __DROP_MOST__;
let pop = null, S = null, ignorePop = 0;
const $ = id => document.getElementById(id);
const fill = (s, o) => String(s).replace(/\{(\w+)\}/g, (m, k) => (k in o ? o[k] : m));
const esc = s => String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function size(n){ return n >= 1073741824 ? (n / 1073741824).toFixed(1) + ' GB' : Math.max(1, Math.round(n / 1048576)) + ' MB'; }
async function post(path, body){
  try { const r = await fetch(path, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)}); return await r.json(); }
  catch (e) { return {ok: false, words: W.didnt}; }
}
function build(){
  if (pop) return;
  const st = document.createElement('style'); st.id = 'nkbLook'; st.textContent = LOOK; document.head.appendChild(st);
  pop = document.createElement('div'); pop.className = 'nkb-pop'; pop.id = 'nkbPop'; pop.innerHTML = MARKUP; document.body.appendChild(pop);
  // ours (v22 ci): a new window size puts the box back in the middle
  // ours (v22 ci3): no watcher moves the box after the fact any more; pin() lets the layout keep it in sight (below)
  window.addEventListener('resize', () => { if (pop.classList.contains('on')) pin(); });
  $('nkbX').textContent = '×'; $('nkbX').setAttribute('aria-label', W.close);
  $('nkbLab').textContent = W.lab; $('nkbDropB').textContent = W.drop;
  $('nkbPickFiles').textContent = W.choose_photos; $('nkbPickFolder').textContent = W.choose_folder;
  $('nkbMore').textContent = W.add_more; $('nkbNameLab').textContent = W.name_lab; $('nkbTiny').textContent = W.name_tiny;
  $('nkbMakeLab').textContent = W.make_lab; $('nkbReelLab').textContent = W.make_reel; $('nkbOrLab').textContent = W.make_or;
  pop.querySelectorAll('#nkbMakes button').forEach(b => { b.innerHTML = '<b>' + esc(W['m_' + b.dataset.m]) + '</b><small>' + esc(W['m_' + b.dataset.m + '_small']) + '</small>'; });
  $('nkbX').onclick = close;
  $('nkbBack').textContent = '\u2190 ' + W.back; $('nkbBack').onclick = goBack;
  // the browser's (or the mouse's) Back closes the box, and goes back to the window it came from when there is one
  window.addEventListener('popstate', () => {
    if (ignorePop) { ignorePop--; return; }
    if (!S || !S.hist || !pop.classList.contains('on')) return;
    S.hist = false; const cb = S.opts && S.opts.onBack;
    close();
    if (typeof cb === 'function') { try { cb(); } catch (e) {} }
  });
  pop.addEventListener('mousedown', e => { if (e.target === pop) close(); });
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && pop.classList.contains('on')) { e.stopPropagation(); close(); } }, true);
  $('nkbPickFiles').onclick = () => choose('photos'); $('nkbMore').onclick = () => choose('photos');
  $('nkbPickFolder').onclick = () => choose('folder');
  $('nkbAll').onclick = () => { const all = S.items.every(i => i.on); S.items.forEach(i => { i.on = !all; }); draw(); };
  $('nkbNm').oninput = () => { S.named = true; $('nkbNmSay').textContent = ''; ready(); };
  $('nkbNm').onkeydown = e => { if (e.key === 'Enter' && !$('nkbGo').disabled) $('nkbGo').click(); };
  $('nkbMakes').onclick = e => { const b = e.target.closest('button[data-m]'); if (!b || b.disabled) return; S.kind = b.dataset.m;
    pop.querySelectorAll('#nkbMakes button').forEach(x => { x.classList.toggle('on', x === b); x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); }); ready(); };
  $('nkbGo').onclick = make;
  $('nkbLibB').textContent = W.lib_way; $('nkbLibS').textContent = W.lib_way_small;
  $('nkbLibWay').onclick = chooseLibrary;
  // a post kit whose photos live in the folder they were exported to: the box can't add to it, and says so with
  // the one useful press, opening that folder (the posting server's own route; the kit by its name, never a path)
  $('nkbThere').textContent = W.open_there;
  $('nkbThere').onclick = async () => {
    const kit = String((S && S.opts && S.opts.kit) || ''); $('nkbSay').textContent = W.opening_there;
    let j = null;
    try { j = await (await fetch('/open?kit=' + encodeURIComponent(kit) + '&sub=Photos', {cache: 'no-store'})).json(); } catch (e) {}
    const words = String((j && j.words) || '');
    $('nkbSay').textContent = (j && j.ok && words && !/[\/\\]/.test(words)) ? words : (j && j.ok) ? W.opened_there : W.cant_there;
  };
  const drop = $('nkbDrop');
  ['dragenter', 'dragover'].forEach(t => drop.addEventListener(t, e => { e.preventDefault(); drop.classList.add('over'); }));
  ['dragleave', 'drop'].forEach(t => drop.addEventListener(t, e => { e.preventDefault(); drop.classList.remove('over'); }));
  // v37 (Nicole, Dec 2): no dragging in. A file let go on the box opens Choose photos instead, and says why: a dragged file
  // reaches the page only as its bytes, so it would have to be copied in; the computer's own window says where it lives.
  function insteadChoose(e){ e.preventDefault(); drop.classList.remove('over'); $('nkbNote').textContent = W.drop_choose; choose('photos'); }
  drop.addEventListener('drop', insteadChoose);
  ['dragover'].forEach(t => pop.addEventListener(t, e => e.preventDefault()));
  pop.addEventListener('drop', e => { if (!drop.contains(e.target)) insteadChoose(e); });
}
function goBack(){
  const cb = S && S.opts && S.opts.onBack;
  close();
  if (typeof cb === 'function') { try { cb(); } catch (e) {} }
}
function dropEntry(){
  // the box's own entry in the history, when it is still the current one: taken off once, and its popstate ignored
  if (S && S.hist) { S.hist = false; if (history.state && history.state.box) { ignorePop++; history.back(); } }
}
function pushEntry(){
  if (!S || S.hist) return;
  try { history.pushState({box: 1}, ''); S.hist = true; } catch (e) {}
}
function leaveTo(url){
  // done: the page it opens takes the box's place in the history, so Back from there comes to this page
  if (S && S.hist && history.state && history.state.box) { S.hist = false; location.replace(url); } else location.href = url;
}
function close(){
  if (!pop) return;
  dropEntry();
  pop.classList.remove('on');
  if (window.__ideasHold) { window.__ideasHold = null; if (window.__ideasNoteLook) window.__ideasNoteLook(); }   // round 13: the corner note may show now
  if (S) { S.open = false; S.items.forEach(i => { if (i.url) { try { URL.revokeObjectURL(i.url); } catch (e) {} i.url = null; } });
    if (S.opts && typeof S.opts.onClose === 'function') { try { S.opts.onClose(); } catch (e) {} } }
}
// ours (v22 ci): the box keeps its top where it first appeared. It used to sit in the middle of the window, so when
// its own answer came in (the title, the line under it) or photos were chosen it grew both ways and its x jumped
// up under a press already on its way: a close the photographer aimed went to the box instead.
function pin(){
  const box = pop.querySelector('.nkb-box');
  pop.style.gridTemplateRows = ''; box.style.gridRow = ''; box.style.marginTop = ''; pop.style.alignItems = '';
  const top = box.getBoundingClientRect().top, pad = parseFloat(getComputedStyle(pop).paddingTop) || 0;
  // ours (v22 ci3): the room above the box is a grid row that gives way by itself. A ResizeObserver used to move the
  // box up after it had grown, but that runs only when the screen is next drawn: on a slow computer the box sat past
  // the bottom of the window in between (Make my post kit out of reach), and a press already on its way met a box
  // that then jumped. Now the layout itself keeps it in sight: the top stays put while the box fits, and only as
  // much of the room above goes as the box needs.
  pop.style.gridTemplateRows = 'minmax(0,' + Math.max(0, top - pad) + 'px) max-content';
  box.style.gridRow = '2'; pop.style.alignItems = 'start';
}
function setMode(m){
  S.mode = m; const single = m === 'single', kit = m === 'kit';
  const f = S.facts || {};
  const lib = single || (m === 'add' && !!f.library);       // v36 section 13: only single posts draw from Your library
  $('nkbT').innerHTML = single ? W.single_title_new : kit ? W.kit_title : (f.title || W.kit_title);   // markup of ours (an <em>); a kit's name comes escaped
  $('nkbLede').textContent = single ? '' : (kit ? W.kit_lede : (f.lede || '')) + (f.points ? ' ' + W.kp_keep : ''); $('nkbLede').hidden = single;
  $('nkbNameRow').hidden = !kit; $('nkbMakeRow').hidden = !single;
  // round 5: "Not sure what to post?" opens Ideas for a single post; "Or make your own" above the steps
  $('nkbIdeas').hidden = !single; $('nkbOr').hidden = !single;
  $('nkbIdeasB').textContent = W.ideas_b; $('nkbIdeasS').textContent = W.ideas_s; $('nkbIdeasGo').textContent = W.ideas_go; $('nkbOr').textContent = W.ideas_or;
  $('nkbIdeas').onclick = e => { e.preventDefault(); leaveTo('/single-ideas#ask'); };   // v42 (Nicole, Dec 15): lands with Get new ideas open
  // a new single post (her mock-up): 1 · What do you want to make?  2 · Add your photos and videos (two ways)
  const form = $('nkbForm'), filesRow = $('nkbLab').parentNode, makeRow = $('nkbMakeRow');
  if (single && makeRow.nextElementSibling !== filesRow) form.insertBefore(makeRow, filesRow);
  if (!single && filesRow.nextElementSibling !== $('nkbNameRow')) form.insertBefore(filesRow, $('nkbNameRow'));
  makeRow.classList.toggle('last', !single); filesRow.classList.toggle('last', single);
  $('nkbMakeLab').textContent = single ? W.step1 : W.make_lab; $('nkbLab').textContent = single ? W.step2 : W.lab;
  $('nkbDropB').textContent = single ? W.drag_own : W.drop;
  $('nkbTwo').classList.toggle('lib', lib); $('nkbLibWay').hidden = !lib;
  $('nkbPickFolder').hidden = single; $('nkbTip').textContent = single ? W.drag_own_small : (lib ? W.single_tip : W.kit_tip);
  // v36, third round: from Create a reel only the four reel kinds (o.only = 'reel'); from Create a carousel or
  // Create your stories only that one kind, already picked (o.kind)
  const only = S.opts.only === 'reel' ? 'reel' : (S.opts.kind === 'carousel' || S.opts.kind === 'stories') ? S.opts.kind : '';
  const four = pop.querySelector('#nkbMakes .nkb-makes.four'), two = pop.querySelector('#nkbMakes .nkb-makes.two');
  four.hidden = $('nkbReelLab').hidden = !!only && only !== 'reel';
  $('nkbOrLab').hidden = !!only;
  two.hidden = only === 'reel';
  two.querySelectorAll('button').forEach(b => { b.hidden = !!only && only !== 'reel' && b.dataset.m !== only; });
  two.classList.toggle('one', !!only && only !== 'reel');
  if (only === 'reel' && (S.kind === 'carousel' || S.kind === 'stories')) S.kind = null;
  if (only && only !== 'reel') S.kind = only;
  pop.querySelectorAll('#nkbMakes button').forEach(b => { const on = b.dataset.m === S.kind; b.classList.toggle('on', on); b.setAttribute('aria-pressed', on ? 'true' : 'false'); });
  const sw = $('nkbSwitch'); sw.hidden = !kit || !!S.opts.noSwitch; sw.textContent = '';
  if (!sw.hidden) { sw.append(document.createTextNode((single ? W.to_kit_ask : W.to_single_ask) + ' '));
    const b = document.createElement('button'); b.type = 'button'; b.id = single ? 'nkbToKit' : 'nkbToSingle'; b.textContent = single ? W.to_kit : W.to_single;
    b.onclick = () => switchMode(single ? 'kit' : 'single'); sw.append(b); }
  const t = pop.querySelector('#nkbMakes button[data-m="talking"]'); if (t) { t.disabled = f.talking_ok === false; t.title = f.talking_ok === false ? W.talking_pc : ''; }
  ready();
}
async function switchMode(m){
  if (S.following) return;
  if (S.tray) { const d = await post('/box-open', {mode: m, tray: S.tray}); if (d && d.ok) S.facts = d; }
  $('nkbSay').textContent = ''; $('nkbMakeSay').textContent = '';
  setMode(m);
}
function ticked(){ return S.items.filter(i => i.on); }
function needLine(){
  if (S.mode !== 'single' || !S.kind) return '';
  const on = ticked(), want = NEEDS[S.kind], what = W['m_' + S.kind];
  if (want === 'photo' && !on.some(i => i.kind === 'photo')) return fill(W.need_photos, {what});
  if (want === 'video' && !on.some(i => i.kind === 'video')) return fill(W.need_video, {what});
  return '';
}
function fitLine(){
  // her lines (v36 section 13): what can't go in the kind picked waits in the library, nothing lost
  if (S.mode !== 'single' || !S.kind) return '';
  const on = ticked(), v = on.filter(i => i.kind === 'video').length, p = on.length - v;
  if ((S.kind === 'carousel' || S.kind === 'stories') && v) return W.fit_photo_kinds;
  if (S.kind === 'photos' && v) return W.fit_photos;
  if (S.kind === 'broll' && p) return W.fit_broll;
  if (S.kind === 'talking' && v > 1) return W.fit_talking;
  return '';
}
function ready(){
  if (!S) return;
  const on = ticked(), go = $('nkbGo'), up = S.items.some(i => i.on && !i.ready);
  if (S.mode === 'single') go.textContent = W.make_it;
  else if (S.mode === 'kit') go.textContent = W.kit_go;
  else go.textContent = (S.facts && S.facts.go) || W.add_go;
  const need = needLine();
  $('nkbMakeSay').textContent = need || fitLine();
  let off = !S.tray || !on.length || up || S.following || S.picking;
  if (S.mode === 'kit' && !$('nkbNm').value.trim()) off = true;
  if (S.mode === 'single' && (!S.kind || need)) off = true;
  go.disabled = off;
  if (up && on.length) $('nkbSay').textContent = W.wait_uploads; else if ($('nkbSay').textContent === W.wait_uploads) $('nkbSay').textContent = '';
}
function tile(it){
  const b = document.createElement('button'); b.type = 'button'; b.className = 'nkb-th' + (it.on ? ' on' : '') + (it.kind === 'video' ? ' v' : '');
  b.dataset.id = it.id || ''; b.setAttribute('aria-pressed', it.on ? 'true' : 'false');
  b.setAttribute('aria-label', fill(it.on ? W.untick : W.tick, {name: it.name})); b.title = it.name;
  const libOn = S.mode === 'single' || (S.facts && S.facts.library && S.mode === 'add');
  if (it.lib) b.classList.add('lib');
  if (it.kind === 'video' && it.lib && it.still) {
    b.style.backgroundImage = 'url("' + it.still + '")';
    const t = document.createElement('span'); t.className = 'nkb-vid'; t.textContent = W.video_tag; b.append(t);
  } else if (it.kind === 'video') {
    if (it.url) { const v = document.createElement('video'); v.muted = true; v.preload = 'metadata'; v.src = it.url; b.append(v); }
    else { const p = document.createElement('span'); p.className = 'nkb-play'; p.textContent = '▶'; const n = document.createElement('span'); n.className = 'nkb-fn'; n.textContent = it.name; b.append(p, n); }
    const t = document.createElement('span'); t.className = 'nkb-vid'; t.textContent = W.video_tag; b.append(t);
  } else if (it.ready && it.id) b.style.backgroundImage = 'url("/box-thumb?tray=' + S.tray + '&id=' + it.id + '")';
  else if (it.url) b.style.backgroundImage = 'url("' + it.url + '")';
  if (libOn) { const f = document.createElement('span'); f.className = 'nkb-from'; f.textContent = it.lib ? W.from_lib : W.from_yours; b.append(f); }
  if (!it.ready) { const u = document.createElement('span'); u.className = 'nkb-up'; const i = document.createElement('i'); i.style.width = Math.round((it.up || 0) * 100) + '%'; u.append(i); b.append(u); }
  b.onclick = () => { it.on = !it.on; draw(); };
  return b;
}
function draw(){
  const on = ticked().length;
  $('nkbPicked').classList.toggle('on', S.items.length > 0);
  $('nkbN').textContent = fill(W.selected, {on, of: S.items.length});
  const th = $('nkbThumbs'), top = th.scrollTop; th.textContent = ''; S.items.forEach(it => { const t = tile(it); if (it.fresh) t.classList.add('nkb-new'); th.append(t); }); th.scrollTop = top;
  const sm = $('nkbScrollMore'); if (sm) { sm.hidden = th.scrollHeight <= th.clientHeight + 2; sm.textContent = fill(W.scroll_more, {of: S.items.length}); }
  $('nkbAll').textContent = S.items.length && on === S.items.length ? W.select_none : W.select_all;
  const nm = $('nkbNm');
  if (S.items.length) { nm.disabled = false; nm.placeholder = '';
    if (!S.named) nm.value = S.suggest || W.name_new; }
  else if (!S.named) { nm.value = ''; nm.disabled = true; nm.placeholder = W.name_empty; }
  ready();
}
function merge(d){
  // the tray as the server has it now: what is new comes in ticked, what was here keeps its tick and its picture
  const by = {}; S.items.forEach(i => { if (i.id) by[i.id] = i; });
  const next = [];
  (d.items || []).forEach(x => { const old = by[x.id];
    next.push(old ? Object.assign(old, {name: x.name, kind: x.kind, ready: old.ready || x.ready, lib: !!x.lib, still: x.still || ''})
                  : {id: x.id, name: x.name, kind: x.kind, ready: x.ready, on: true, url: null, lib: !!x.lib, still: x.still || ''}); });
  S.items.filter(i => !i.id).forEach(i => next.push(i));       // a dragged file whose start is still on its way
  S.items = next;
  if (d.suggest && !S.suggest) S.suggest = d.suggest;
}
async function choose(what){
  if (!S.tray || S.picking || S.following) return;
  S.picking = true; ['nkbPickFiles', 'nkbPickFolder', 'nkbMore'].forEach(id => { $(id).disabled = true; });
  $('nkbNote').textContent = what === 'folder' ? W.picking_folder : (S.facts && S.facts.pc ? W.picking_photos_pc : W.picking_photos); ready();
  const d = await post('/box-choose', {tray: S.tray, what});
  S.picking = false; ['nkbPickFiles', 'nkbPickFolder', 'nkbMore'].forEach(id => { $(id).disabled = false; });
  if (d && d.ok) { if (what === 'folder' && d.suggest) S.suggest = d.suggest;
    // v41: what came in is said, outlined for a moment, and scrolled to (new ones are at the end of the strip)
    const had = new Set(S.items.map(i => i.id).filter(Boolean)); merge(d);
    const fresh = S.items.filter(i => i.id && !had.has(i.id)); S.items.forEach(i => { i.fresh = fresh.includes(i); });
    // ours (v41 fix): "Those were already in." only when the server says some were (d.already); a choice that brought nothing
    // because it was left out says only why (d.note), never that it was in
    const n = fresh.length, said = n === 0 ? (d.already === 0 ? '' : W.added_none) : n === 1 ? W.added_one : W.added_n;
    $('nkbNote').textContent = [had.size && said ? fill(said, {n, of: S.items.length}) : '', d.note || ''].filter(Boolean).join(' ');
    draw();
    // ours (v22 ci3): straight to the end, not a smooth glide. A glide needs the screen drawn again and again; on a slow
    // computer it stalled part way down, with the new photos still out of sight.
    if (n && had.size) { const th = $('nkbThumbs'); th.scrollTop = th.scrollHeight; }
    // ours (v22 ci): one outline timer at a time. A second choice answered within 2.5 s of the first had its own new
    // photos un-outlined at once by the first choice's timer; a new choice starts the moment again.
    clearTimeout(S.freshTimer);
    S.freshTimer = setTimeout(() => { S.items.forEach(i => { i.fresh = false; }); document.querySelectorAll('#nkbThumbs .nkb-new').forEach(t => t.classList.remove('nkb-new')); }, 2500);
    return; }
  $('nkbNote').textContent = (d && d.cancelled) ? '' : ((d && d.words) || W.didnt); ready();     // a closed window changes nothing
}
// ---- Choose from your library (v36 section 13, second round). Nicole: "it should open the library in the carousel
// single post page. It shouldn't be a drop down." So it makes the post now, with whatever is in already, and opens
// its own page, where "From your library" sits under the post's photos (library_page.section_html). Talking to
// camera needs its video before it has a page, so it opens Your library set to choose that video. On a single
// post's own page (+ Add) the library is already on the page: the box closes and the page goes to it.
async function chooseLibrary(){
  if (!S.tray || S.following) return;
  if (S.mode !== 'single') {
    close();
    const t = document.getElementById('libTray') || document.getElementById('libTrayClips');
    if (t) t.scrollIntoView({block: 'start', behavior: 'smooth'});
    return;
  }
  if (!S.kind) { $('nkbMakeSay').textContent = W.pick_kind; return; }
  const on = ticked().filter(i => i.ready && i.id);
  if (S.kind === 'talking' && !on.some(i => i.kind === 'video')) { leaveTo('/library?for=talking'); return; }
  S.toLibrary = true;
  if (on.length) { make(); return; }
  $('nkbSay').textContent = W.starting;
  const d = await post('/single-empty', {kind: S.kind});
  if (d && d.ok && d.url) { leaveTo(d.url + (d.url.indexOf('?') > -1 ? '&' : '?') + 'library=1'); return; }
  S.toLibrary = false; $('nkbSay').textContent = (d && d.words) || W.didnt;
}
// ---- dragging in: the bytes go to this computer's own page server in pieces, each with its SHA-256
function hex(buf){ const b = new Uint8Array(buf); let s = ''; for (let i = 0; i < b.length; i++) s += (b[i] < 16 ? '0' : '') + b[i].toString(16); return s; }
function entryFiles(entry, out){
  return new Promise(res => {
    if (entry.isFile) entry.file(f => { out.push(f); res(); }, () => res());
    else if (entry.isDirectory) { const r = entry.createReader(); const all = [];
      const more = () => r.readEntries(async es => { if (!es.length) { for (const e of all) await entryFiles(e, out); res(); return; } all.push(...es); more(); }, () => res());
      more(); }
    else res();
  });
}
async function dropped(dt){
  if (!S || !S.tray || S.following || !dt) return;
  // read at once, before anything is waited for: a browser empties what was dragged as soon as the drop is over.
  // A folder is walked (everything in it comes in, as Choose a folder); a file is taken as it is.
  let files = []; const entries = [];
  if (dt.items && dt.items.length) { for (const i of [...dt.items]) { if (i.kind !== 'file') continue;
      const en = i.webkitGetAsEntry ? i.webkitGetAsEntry() : null;
      if (en && en.isDirectory) entries.push(en); else { const f = i.getAsFile(); if (f) files.push(f); } } }
  else files = [...(dt.files || [])];
  for (const en of entries) await entryFiles(en, files);
  files = files.filter(f => !f.name.startsWith('.'));
  if (!files.length) return;
  if (!(window.crypto && crypto.subtle)) { $('nkbNote').textContent = W.drop_cant; return; }
  const notes = [];
  if (!S.suggest && files.length === 1) S.suggest = files[0].name.replace(/\.[^.]+$/, '');
  const mine = S;
  for (const f of files) {
    if (mine !== S || !S.open) return;
    if (!PHOTO.test(f.name) && !VIDEO.test(f.name)) { notes.push(fill(W.drop_not, {name: f.name})); continue; }
    if (f.size > DROP_MOST) { notes.push(fill(W.drop_big, {name: f.name, size: size(f.size)})); continue; }
    const it = {id: '', name: f.name, kind: VIDEO.test(f.name) ? 'video' : 'photo', ready: false, on: true, up: 0, url: URL.createObjectURL(f)};
    S.items.push(it); draw();
    const why = await upload(f, it, mine);
    if (mine !== S) return;
    if (why !== true) { S.items = S.items.filter(x => x !== it); try { URL.revokeObjectURL(it.url); } catch (e) {} notes.push(why || fill(W.drop_failed, {name: f.name})); }
    $('nkbNote').textContent = notes.join(' '); draw();
  }
  $('nkbNote').textContent = notes.join(' ');
}
async function upload(f, it, mine){
  const d = await post('/box-drop-start', {tray: S.tray, name: f.name, size: f.size});
  if (!d || !d.ok) return (d && d.words) || false;
  it.id = d.id; const chunk = d.chunk || 4194304;
  let at = 0, tries = 0;
  while (at < f.size) {
    if (mine !== S) return false;
    const buf = await f.slice(at, Math.min(f.size, at + chunk)).arrayBuffer();
    const sha = hex(await crypto.subtle.digest('SHA-256', buf));
    let r = null, j = null;
    try { r = await fetch('/box-drop?tray=' + S.tray + '&id=' + it.id + '&at=' + at + '&sha=' + sha, {method: 'POST', headers: {'Content-Type': 'application/octet-stream'}, body: buf}); j = await r.json(); }
    catch (e) { j = null; }
    if (j && j.ok) { at = j.at; tries = 0; it.up = at / f.size; if (j.ready) break; const bar = pop.querySelector('.nkb-th[data-id="' + it.id + '"] .nkb-up i'); if (bar) bar.style.width = Math.round(it.up * 100) + '%'; continue; }
    if (j && j.ready) break;                                  // it was all there already (an answer that was lost)
    if (j && typeof j.at === 'number' && j.at !== at && tries < 3) { at = j.at; tries++; continue; }   // carry on from where the file stands
    if (++tries < 3 && !(j && j.words)) continue;
    return (j && j.words) || false;
  }
  it.ready = true; it.up = 1;
  return true;
}
// ---- Make my post kit / Add / Start my ...
function form(on){ $('nkbForm').hidden = !on; $('nkbMaking').hidden = on; }
async function make(){
  if (!S.tray || S.following) return;
  const body = {tray: S.tray, ticked: ticked().filter(i => i.ready && i.id).map(i => i.id)};
  if (S.mode === 'kit') { body.name = $('nkbNm').value.trim(); if (S.opts.make) body.make = S.opts.make; }
  if (S.mode === 'vault' && S.opts.make) body.make = S.opts.make;
  if (S.mode === 'single') body.kind = S.kind;
  if (S.mode === 'single' && S.toLibrary) body.library = true;
  $('nkbGo').disabled = true; $('nkbSay').textContent = ''; $('nkbNmSay').textContent = '';
  const d = await post('/box-make', body);
  if (d && d.state === 'working') { follow(d.words); return; }
  told(d);
}
function told(d){
  // what stopped it, said next to the thing it is about: the name box for a name, the kinds for a kind, else the button
  form(true); S.following = false;
  const words = (d && d.words) || W.didnt;
  if (d && d.state === 'taken') { $('nkbNmSay').textContent = words; $('nkbNm').disabled = false; $('nkbNm').focus(); $('nkbNm').select(); }
  else if (d && d.why === 'single') { const s = $('nkbSay'); s.textContent = words + ' ';
    const b = document.createElement('button'); b.type = 'button'; b.textContent = W.to_single; b.style.cssText = 'background:none;border:0;padding:0;text-decoration:underline;cursor:pointer';
    b.onclick = () => switchMode('single'); s.append(b); }
  else $('nkbSay').textContent = words;
  ready();
}
// ---- round 13 (Nicole's flow mock-up, Dec 4): "Want ideas for what to post from this shoot?" while the photos come in.
// Only for + New post kit (not the Create a reel box, which opens its own page). The box does NOT jump to the post kit
// when the photos are in: the question stays until they choose. Copy -> "Looking through your <n> photos…" (her
// break words), then "✓ <N> ideas for <name> are ready" and See your ideas (the big ideas page). "No thanks" opens
// the post kit (once the photos are in). It follows /ideas-state for the kit; a look that never came back (the sign's
// 10 minutes ran out with no ideas) goes back to the question, with a plain line to ask again.
function iaOn(){ return S && S.mode === 'kit' && !S.opts.make; }
function iaPhotos(){ return ticked().filter(i => i.kind === 'photo' && i.id); }
function iaName(){ return (S.ia && S.ia.short) || $('nkbNm').value.trim(); }
function iaDraw(){
  const ia = S.ia, box = $('nkbIa'); if (!ia) { box.hidden = true; return; }
  box.hidden = false; clearInterval(ia.spin); ia.spin = null;
  const n = ia.count || iaPhotos().length, name = iaName();
  if (ia.stage === 'ready' && ia.ready) {
    const r = ia.ready, k = encodeURIComponent(ia.kit).replace(/['()]/g, c => '%' + c.charCodeAt(0).toString(16).toUpperCase());
    box.innerHTML = '<p class="ak">' + esc(W.ia_eyebrow) + '</p><h3>✓ <span>' + esc(fill(r.count === 1 ? W.ia_ready_n1 : W.ia_ready_n, {n: r.count})) + '</span> ' + esc(fill(r.count === 1 ? W.ia_ready_for1 : W.ia_ready_for, {name})) + '</h3>'
      + '<div class="ready">' + r.covers.slice(0, 6).map(c => '<img src="/kit-photo?kit=' + k + '&n=' + c + '&size=s" alt="">').join('') + '</div>'
      + '<a class="go" href="' + esc(ia.big) + '" id="nkbIaGo">' + esc(W.ia_see) + '</a><span class="sub">' + esc(fill(W.ia_saved, {name})) + '</span>';
    window.__ideasHold = ia.kit;
    return; }
  if (ia.stage === 'look') {
    const all = iaPhotos(), ph = all.length <= 10 ? all : Array.from({length: 10}, (_, i) => all[Math.round(i * (all.length - 1) / 9)]);   // spread through the shoot
    box.innerHTML = '<p class="ak">' + esc(W.ia_eyebrow) + '</p><h3>' + esc(W.ia_look_a) + ' <span>' + esc(fill(W.ia_look_b, {n})) + '</span><span class="dots"></span></h3>'
      + '<div class="look">' + ph.map(i => '<img src="/box-thumb?tray=' + S.tray + '&id=' + encodeURIComponent(i.id) + '" alt="">').join('') + '</div>'
      + '<p>' + esc(W.ia_break) + '</p><span class="sub"><button type="button" id="nkbIaKit">' + esc(W.ia_to_kit) + '</button></span>';
    const im = [].slice.call(box.querySelectorAll('.look img')); let i = 0;
    if (im.length) { im[0].classList.add('on'); ia.spin = setInterval(() => { im.forEach(x => x.classList.remove('on')); im[++i % im.length].classList.add('on'); }, 450); }
    $('nkbIaKit').onclick = iaMine;
    return; }
  box.innerHTML = '<p class="ak">' + esc(ia.done ? W.ia_in : W.ia_coming) + '</p><h3>' + esc(W.ia_h_a) + ' <span>' + esc(W.ia_h_b) + '</span></h3>'
    + '<p>' + esc(fill(W.ia_say, {n})) + '</p>'
    + '<div class="copyline"><code id="nkbIaLine">' + esc(fill(W.ia_line, {name})) + '</code><button class="btn" type="button" id="nkbIaCp">' + esc(W.ia_copy) + '</button></div>'
    + (ia.stage === 'copied' ? '<p class="said">' + esc(W.ia_copied) + '</p>' : '')      // round 18: copied, the chat hasn't started yet
    + (ia.again ? '<p class="said">' + esc(W.ia_again) + '</p>' : '') + (ia.mine ? '<p class="said">' + esc(W.ia_mine_wait) + '</p>' : '')
    + '<button class="no" type="button" id="nkbIaNo">' + esc(W.ia_no) + '</button>';
  $('nkbIaCp').onclick = iaCopy; $('nkbIaNo').onclick = iaMine;
}
async function iaCopy(){
  const ia = S.ia, line = $('nkbIaLine').textContent;
  let ok = false;
  try { const a = document.createElement('textarea'); a.value = line; a.setAttribute('readonly', ''); a.style.cssText = 'position:fixed;top:0;left:0;opacity:0'; document.body.appendChild(a); a.focus(); a.select(); ok = document.execCommand('copy'); a.remove(); } catch (e) { ok = false; }
  if (!ok && navigator.clipboard) { try { await navigator.clipboard.writeText(line); ok = true; } catch (e) { ok = false; } }
  if (!ok) { const r = document.createRange(); r.selectNodeContents($('nkbIaLine')); const sel = getSelection(); sel.removeAllRanges(); sel.addRange(r);
    $('nkbIaCp').textContent = /Mac/i.test(navigator.platform || navigator.userAgent) ? W.ia_by_hand : W.ia_by_hand.replace('Command', 'Ctrl');
    return; }                      // ours (v39 fix): copied by hand: the line stays selected, and nothing says Copied
  ia.stage = 'copied'; ia.again = false; ia.asked = Date.now(); ia.sentAsk = false;      // round 18: "look" waits for the chat
  if (S && S.ia === ia) iaDraw();
  iaAsk();
}
function iaAsk(){ const ia = S.ia; if (!ia || ia.sentAsk || !ia.kit || ia.stage !== 'copied') return; ia.sentAsk = true; post('/ideas', {action: 'asked', what: 'ideas', kit: ia.kit}); }
function iaMine(){
  const ia = S.ia; ia.mine = true;
  if (ia.done && ia.go) { leaveTo(ia.go); return; }
  if (ia.stage === 'ask' || ia.stage === 'copied') iaDraw();
}
async function iaFollow(){
  const ia = S && S.ia; if (!ia || !ia.kit) return;
  let j = null; try { const r = await fetch('/ideas-state?kit=' + encodeURIComponent(ia.kit), {cache: 'no-store'}); if (r.ok) j = await r.json(); } catch (e) {}
  if (!j || !S || S.ia !== ia) return;
  ia.short = j.short || ia.short; ia.big = j.big; ia.count = j.photo_count || ia.count;
  const was = ia.stage;
  if (j.ready && (ia.stage === 'look' || ia.stage === 'copied' || ia.stage === 'ready')) { ia.stage = 'ready'; ia.ready = j.ready; }
  else if (j.making_ideas && (ia.stage === 'copied' || ia.stage === 'ask')) { ia.stage = 'look'; ia.asked = Date.now(); }      // round 18: the chat started
  else if (ia.stage === 'copied' && ia.sentAsk && !j.copied_ideas && Date.now() - ia.asked > 8000) { ia.stage = 'ask'; }      // round 18: never started: the plain box, quietly
  else if (ia.stage === 'look' && !j.making_ideas && Date.now() - ia.asked > 8000) { ia.stage = 'ask'; ia.again = true; }
  if (ia.stage !== was || ((ia.stage === 'ask' || ia.stage === 'copied') && !$('nkbIaLine'))) iaDraw();
}
// ---- round 27 (Nicole's mock-up bts-question.html): while the photos copy in, a new post kit with no videos is asked
// "Do you have any behind the scenes videos from this shoot?", above the ideas offer. It only asks: nothing on the
// computer is looked through. Yes, add my videos opens the post kit's own + Add photos and videos (videos go into its
// Footage folder) as soon as the photos are in, then goes on to the post kit (or the ideas, when they are ready).
function btsDraw(){
  const b = S.bts, box = $('nkbBts'); if (!b || b.stage === 'off') { box.hidden = true; return; }
  box.hidden = false;
  box.innerHTML = '<h3>' + esc(W.bts_h) + '</h3><p>' + esc(b.stage === 'wait' ? W.bts_wait : W.bts_say) + '</p>'
    + (b.stage === 'ask' ? '<div class="btns"><button class="yes" type="button" id="nkbBtsYes">' + esc(W.bts_yes) + '</button><button class="not" type="button" id="nkbBtsNo">' + esc(W.bts_no) + '</button></div>' : '')
    + '<p class="note">' + esc(W.bts_later) + '</p>';
  if (b.stage === 'ask') { $('nkbBtsYes').onclick = btsYes; $('nkbBtsNo').onclick = () => { b.stage = 'off'; btsDraw(); }; }
}
function btsYes(){ const ia = S.ia; if (ia && ia.done && ia.kit) { btsOpen(); return; } S.bts.stage = 'wait'; btsDraw(); }
function btsOpen(){
  // v41 (Nicole, Dec 14): with the ideas not asked for yet, the post kit opens with its ideas question (#ideas)
  const ia = S.ia, asked = ia.stage === 'copied' || ia.stage === 'look';
  const go = (ia.stage === 'ready' && ia.big) || (ia.go && !asked ? ia.go.split('#')[0] + '#ideas' : ia.go);
  window.open_new_kit_box({mode: 'add', kit: ia.kit, onDone: () => { if (go) leaveTo(go); return false; }});
}
function follow(words){
  S.following = true; form(false);
  if (iaOn()) { S.ia = {stage: 'ask', kit: null, short: '', done: false, go: null, mine: false, again: false, count: iaPhotos().length};
    $('nkbLede').hidden = true; $('nkbMkNote').textContent = ''; iaDraw();
    S.bts = ticked().some(i => i.kind === 'video') ? null : {stage: 'ask'}; btsDraw();      // round 27
    $('nkbMkName').textContent = fill(W.ia_making, {name: $('nkbNm').value.trim()});
    const me = S, every = setInterval(() => { if (S !== me || !me.ia) { clearInterval(every); return; } iaFollow(); }, 3000); }
  else { $('nkbIa').hidden = true; S.bts = null; btsDraw(); }
  const first = ticked().find(i => i.kind === 'photo');
  $('nkbMkIm').style.backgroundImage = first && first.id ? 'url("/box-thumb?tray=' + S.tray + '&id=' + first.id + '")' : '';
  $('nkbMkName').textContent = S.mode === 'kit' ? $('nkbNm').value.trim() : S.mode === 'single' ? W['what_' + S.kind].replace(/^./, c => c.toUpperCase()) : ((S.facts && S.facts.go) || '');
  $('nkbMkSay').textContent = words || W.starting; $('nkbMkBar').style.width = '0%'; if (!S.ia) { const ks = ticked(), v = ks.some(i => i.kind === 'video'), p = ks.some(i => i.kind !== 'video');      // v41: says what is coming in
    $('nkbMkNote').textContent = (S.facts && S.facts.points) ? W.kp_note : v && !p ? W.bringing_v : v ? W.bringing_pv : W.bringing; }      // ours (kit points): nothing is "brought in" when the box points
  const mine = S;
  const tick = async () => {
    if (mine !== S) return;
    let j = null; try { j = await (await fetch('/box-status?tray=' + mine.tray, {cache: 'no-store'})).json(); } catch (e) {}
    if (mine !== S) return;
    if (j && j.kit && mine.ia && !mine.ia.kit) { mine.ia.kit = j.kit; iaAsk(); }
    if (j && j.state === 'done' && mine.ia) {         // round 13: the photos are in; the question stays until they choose
      const ia = mine.ia; ia.done = true; ia.go = j.go || null; ia.kit = j.kit || ia.kit; mine.following = false;
      if (j.name) $('nkbMkName').textContent = fill(W.ia_making, {name: j.name});
      $('nkbMkBar').style.width = '100%';
      const all = j.of && j.done >= j.of, vids = ticked().some(i => i.kind !== 'photo');
      $('nkbMkSay').innerHTML = j.points ? '<span class="nkb-done">' + esc(j.words || '') + '</span>'      // ours (kit points): nothing was copied, so never "each one checked"
        : all ? '<span class="nkb-done">' + esc(fill(vids ? W.ia_all_in_v : W.ia_all_in, {n: j.of})) + '</span>' : esc(j.words || '');
      iaAsk();
      if (mine.bts && mine.bts.stage === 'wait' && mine.open) { btsOpen(); return; }      // round 27: Yes, add my videos
      if (ia.mine && ia.go && mine.open) { leaveTo(ia.go); return; }
      if (ia.stage === 'ask' || ia.stage === 'copied') iaDraw();
      iaFollow();
      return; }
    if (j && j.state === 'done') { $('nkbMkSay').textContent = j.words; $('nkbMkBar').style.width = '100%';
      if (j.stay && !mine.stayed) { mine.stayed = true; setTimeout(tick, 9000); return; }      // v26 drive safety (N22): a file was left out: the line that says so stays in sight before the page goes on
      mine.following = false;
      if (typeof mine.opts.onDone === 'function') { let stay = true; try { stay = mine.opts.onDone(j); } catch (e) {} if (stay === false) { close(); return; } }
      if (!mine.open) return;                                 // they closed the box and kept working: the page stays where it is
      if (mine.mode === 'add' || (mine.mode === 'vault' && !mine.opts.make)) { if (mine.hist && history.state && history.state.box) { mine.hist = false; try { history.replaceState(null, ''); } catch (e) {} } location.reload(); return; }
      if (j.go) leaveTo(j.go + (mine.toLibrary ? (j.go.indexOf('?') > -1 ? '&' : '?') + 'library=1' : '')); return; }
    if (j && (j.state === 'taken' || j.state === 'stopped' || j.state === 'none')) { told(j.state === 'none' ? null : j); return; }
    if (j) { $('nkbMkSay').textContent = j.words || ''; if (j.of) $('nkbMkBar').style.width = Math.round(100 * j.done / j.of) + '%'; if (j.name && mine.mode === 'kit') $('nkbMkName').textContent = mine.ia ? fill(W.ia_making, {name: j.name}) : j.name; }
    setTimeout(tick, 600);
  };
  setTimeout(tick, 250);
}
window.open_new_kit_box = async function(opts){
  opts = opts || {};
  build();
  if (S && S.following && S.open === false) { pop.classList.add('on'); pin(); S.open = true; S.opts.onBack = opts.onBack; $('nkbBack').hidden = typeof opts.onBack !== 'function'; pushEntry(); return; }    // a copy still running: back to its bar
  S = {opts, mode: 'kit', tray: null, items: [], suggest: '', named: false, kind: opts.kind || null, following: false, picking: false, facts: null, open: true};
  const mode = ['kit', 'single', 'add', 'vault'].includes(opts.mode) ? opts.mode : 'kit';
  $('nkbNote').textContent = ''; $('nkbSay').textContent = ''; $('nkbNmSay').textContent = ''; $('nkbMakeSay').textContent = '';
  $('nkbNm').value = ''; $('nkbNm').disabled = true; $('nkbNm').placeholder = W.name_empty;
  pop.querySelectorAll('#nkbMakes button').forEach(b => { const on = b.dataset.m === S.kind; b.classList.toggle('on', on); b.setAttribute('aria-pressed', on ? 'true' : 'false'); });
  const pickers = off => ['nkbPickFiles', 'nkbPickFolder', 'nkbMore'].forEach(id => { $(id).disabled = off; });
  pickers(true);                                              // until the box has its tray, a press would do nothing
  pop.querySelector('.nkb-box').classList.remove('nkb-no'); $('nkbThere').hidden = true;
  form(true); setMode(mode); draw(); pop.classList.add('on'); pin();
  $('nkbBack').hidden = typeof opts.onBack !== 'function'; pushEntry();
  setTimeout(() => { try { $('nkbPickFiles').focus(); } catch (e) {} }, 30);
  const mine = S;
  const body = {mode}; if (mode === 'add') { body.kit = String(opts.kit || ''); if (opts.piece) body.piece = String(opts.piece); }
  const d = await post('/box-open', body);
  if (mine !== S) return;
  if (!d || !d.ok) {
    // it can't be opened for this (a kit whose photos live elsewhere, a kit that can't be found): the reason alone,
    // under a title that fits, never a form whose buttons do nothing (review of v12)
    pop.querySelector('.nkb-box').classList.add('nkb-no');
    if (mode === 'add' || mode === 'vault') $('nkbT').textContent = W.add_plain_title;
    $('nkbNote').textContent = (d && d.words) || W.didnt;
    $('nkbThere').hidden = !(d && d.elsewhere);
    if (!$('nkbThere').hidden) setTimeout(() => { try { $('nkbThere').focus(); } catch (e) {} }, 30);
    return; }
  S.tray = d.tray; S.facts = d; pickers(false); setMode(d.mode || mode); draw();
};
})();
"""


def script():
    """The whole of /box.js: the words (new_kit_box.WORDS and OUR_WORDS), the look and the markup written in."""
    import new_kit_box
    words = dict(new_kit_box.WORDS)
    words.update(new_kit_box.OUR_WORDS)
    words.update({"tick": "Tick {name}", "untick": "Untick {name}"})      # hers (the mock-up's tile labels)
    # hers, from the approved Your library and single posts mock-up (v36 section 13), whole
    words.update({"single_title_new": "New single <em>post</em>", "step1": "1 · What do you want to make?",
                  "step2": "2 · Add your photos and videos", "drag_own": "Your own photos and videos",
                  "drag_own_small": "Photos or videos from your computer or phone. They're saved to your library too, so you can find them again.",
                  "lib_way": "Choose from your library", "lib_way_small": "Your post opens with your whole library beside it. Look through every shoot and tap what you want.",
                  "from_lib": "Library", "from_yours": "Yours", "make_it": "Make it",
                  "fit_photos": "Just photos uses only the photos, so the clips wait in your library.",
                  "fit_photo_kinds": "Carousels and stories hold photos, so the clips wait in your library.",
                  "fit_broll": "B-roll is only clips, so the photos wait in your library."})
    # ours (drafts for Nicole): her fit lines have no Talking to camera one; the Back button; a Make it with no kind
    # round 5 (Nicole, Dec 3, her mock-up single-ask.html), word for word
    words.update({"ideas_b": "Not sure what to post?",
                  "ideas_s": "I can look through your whole library and come up with ideas made from your own photos.",
                  "ideas_go": "Get ideas →", "ideas_or": "Or make your own"})
    # round 13 (Nicole's flow mock-up, Dec 4: + New post kit to the ideas), word for word; ours: the copy-by-hand,
    # "ask again" and "No thanks before the photos are in" lines
    words.update({"ia_coming": "While your photos come in", "ia_making": "Making {name}", "ia_in": "Your photos are in",
                  "ia_h_a": "Want ideas for what to", "ia_h_b": "post from this shoot?",
                  "ia_say": "I'll look through all {n} photos and come up with ideas made from what you shot. Copy this into the chat:",
                  "ia_line": "Give me ideas for {name}", "ia_copy": "Copy", "ia_no": "No thanks, I'll make the posts myself",
                  "ia_eyebrow": "Ideas for this shoot", "ia_look_a": "Looking through your", "ia_look_b": "{n} photos",
                  "ia_break": "This takes a few minutes, so it's the perfect time for a little break. Grab a coffee, stretch, take a breath. I'm using your chat box while I work, and I'll let you know the moment your ideas are ready.",
                  "ia_to_kit": "Go to the post kit",
                  "ia_ready_n": "{n} ideas", "ia_ready_n1": "1 idea", "ia_ready_for": "for {name} are ready", "ia_ready_for1": "for {name} is ready",
                  "ia_see": "See your ideas →", "ia_saved": "They're saved in {name}'s post kit too.",
                  "ia_all_in": "✓ All {n} photos are in, each one checked.", "ia_all_in_v": "✓ All {n} photos and videos are in, each one checked.",
                  "ia_by_hand": "Press Command-C", "ia_again": "Nothing came back yet. Copy the line again to ask.",
                  "ia_copied": "Copied. Paste it into the chat to start.",
                  "ia_mine_wait": "Your post kit opens as soon as your photos are in."})
    # round 27 (Nicole's mock-up bts-question.html), word for word; ours: the line while the photos are still copying
    words.update({"bts_h": "Do you have any behind the scenes videos from this shoot?",
                  "bts_say": "Clips of you shooting, the setup, the drive, the place before everyone arrived. They become behind the scenes reels, B-roll and voiceovers, and give you more ideas to post.",
                  "bts_yes": "Yes, add my videos", "bts_no": "Not right now",
                  "bts_later": "You can always add them later with + Add photos and videos on your post kit.",
                  "bts_wait": "Your videos box opens as soon as your photos are in."})
    words.update({"fit_talking": "Talking to camera uses one video, so the other clips wait in your library.",
                  "back": "Back", "pick_kind": "Pick what you want to make first."})
    return (JS.replace("__WORDS__", json.dumps(words, ensure_ascii=False))
            .replace("__LOOK__", json.dumps(LOOK))
            .replace("__MARKUP__", json.dumps(MARKUP))
            .replace("__NEEDS__", json.dumps(new_kit_box.NEEDS))
            .replace("__DROP_MOST__", str(new_kit_box.DROP_MOST)))
