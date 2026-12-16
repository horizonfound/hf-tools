#!/usr/bin/env python3
"""The pages' side of ideas.py (Nicole's v38 section 5): the post kit page's "Ideas for this shoot" and "Trending
right now", and the posting queue page's Calendar tab. Her round 7 mock-up is the look and the words
(G PAPA › The Assistant › .studio › mockups › "ideas and calendar (Dec 2)"), drawn in the pages' own look (look.py:
the colours, the rounded cards, the font); the four kind colours are hers.

Everything a page shows comes from GET /ideas-state?kit= (the post kit) and GET /calendar-state (the calendar),
asked again every few seconds, so ideas Claude saves and drafts Claude makes show up by themselves while the page
is open. Every press is POST /ideas (ideas.handle_post). A photo is only ever /kit-photo?kit=&n= (arrange.py's
small copies); nothing on a page names a path. Every word of the photographer's or of Claude's is set as text.
"""
import html
import json
import re

import ideas


def _json_script(obj):
    return json.dumps(obj, ensure_ascii=True).replace("<", "\\u003c")


# ---------- the post kit page ----------

MAKE_CSS = r"""
/* "being made" (Nicole, Dec 2): a small turning ring and a soft light passing over the card; calm, no numbers that jump */
.mkspin{display:inline-block;width:12px;height:12px;border-radius:50%;border:2px solid #D8D3CA;border-top-color:#D9603A;animation:mkspin .9s linear infinite;vertical-align:-1px;margin-right:6px;flex:0 0 auto}
@keyframes mkspin{to{transform:rotate(360deg)}}
.post.making .ph{position:relative;overflow:hidden}
.post.making .ph::after{content:"";position:absolute;inset:0;background:linear-gradient(100deg,transparent 30%,rgba(255,255,255,.55) 50%,transparent 70%);transform:translateX(-100%);animation:mkshine 1.8s ease-in-out infinite}
@keyframes mkshine{to{transform:translateX(100%)}}
.post.making{opacity:.85}
.post.making .st{color:#D9603A;font-weight:700;display:flex;align-items:center}
.making-line{display:flex;align-items:center;gap:8px;background:#fff;border-left:4px solid #D9603A;padding:12px 14px;margin:0 0 12px;font-size:14.5px}
.making-line.quiet{border-left-color:#D8D3CA;color:#55545A;flex-wrap:wrap}
.making-line .copyline{flex-basis:100%;margin:6px 0 0}
.making-line .said{color:#2F7D4F;font-weight:700}
.mkbox{display:flex;align-items:center;gap:10px;background:#F5F3EF;padding:16px 18px;font-size:16px;margin:4px 0 20px;max-width:640px}
.mkbox .mkspin{width:16px;height:16px}
@media (prefers-reduced-motion:reduce){.mkspin,.post.making .ph::after{animation:none}}
"""


ASK_CSS = r"""
/* the pop-up when a post kit is made, and the card at the top of the post kit page (her mock-up, Dec 3, word for word,
   with the pages' font): the ideas look, square, #F5F3EF, the orange Copy */
.kp-wrap{position:fixed;inset:0;background:rgba(22,22,26,.45);display:grid;place-items:center;padding:16px;z-index:55}
.kp-wrap[hidden]{display:none}
.kp{background:#F5F3EF;max-width:500px;width:100%;padding:26px;font:15px/1.5 var(--sans);color:#16161A}
.kp .ok{font-size:13px;color:#2F7D4F;font-weight:700;margin:0 0 8px}
.kp h3{font:700 24px/1.12 var(--sans);letter-spacing:-.01em;margin:0 0 8px}
.kp h3 span{color:#D9603A}
.kp p{color:#55545A;margin:0 0 14px}
.kp .copyline{display:flex;gap:8px;margin:6px 0 8px}
.kp .copyline code{flex:1;background:#fff;border:1.5px solid #16161A;padding:11px 12px;font:15px var(--sans);user-select:all}
.kp .btn{background:#D9603A;color:#fff;border:0;padding:12px 20px;font:700 15px var(--sans);cursor:pointer}
.kp .said{min-height:1.2em;font-size:13px;color:#2F7D4F;margin:0 0 12px}
.kp .opt{display:block;width:100%;text-align:left;background:#fff;border:1.5px solid #D8D3CA;padding:14px 16px;cursor:pointer;font:15px var(--sans);color:#16161A}
.kp .opt b{display:block;font-size:16px}.kp .opt span{color:#55545A;font-size:13.5px}
.kp .opt:hover{border-color:#16161A}
#ideas .askcard{background:#F5F3EF;padding:22px 24px;margin-top:0;font-family:var(--sans);color:#16161A}
#ideas .askcard .ak{margin:0 0 6px;font:700 12px/1 var(--sans);letter-spacing:.06em;text-transform:uppercase;color:#D9603A}
#ideas .askcard h2{margin:0 0 6px;font:700 clamp(24px,2.6vw,32px)/1.08 var(--sans);letter-spacing:-.01em}
#ideas .askcard h2 span{color:#D9603A}
#ideas .askcard .al{margin:0 0 12px;color:#55545A;font-size:15px;max-width:40em}
#ideas .askcard .copyline{display:flex;gap:8px;max-width:560px;margin:0}
#ideas .askcard .copyline code{flex:1;background:#fff;border:1.5px solid #16161A;padding:11px 12px;font:15px var(--sans);user-select:all}
#ideas .askcard .btn{background:#D9603A;color:#fff;border:0;padding:12px 20px;font:700 15px var(--sans);cursor:pointer}
#ideas .askcard .an{margin:10px 0 0;font-size:13px;color:#55545A}
#ideas .ic-said{margin:10px 0 0;font:700 14px/1.4 var(--sans);color:#2F7D4F}
/* before there are ideas the section is only the card (no grey band); with ideas it is the band at the top */
#ideas.noideas{background:none;box-shadow:none;clip-path:none;padding:0;margin-left:0;margin-right:0;width:auto;margin-top:1.4rem}
#ideas.noideas .mkbox{margin:0}
#ideas [hidden],#ideasFixed [hidden]{display:none!important}
/* ours (v38 fix): a Copy that didn't work shows the line selected, with how to copy it by hand; the quiet line when the
   ideas can't be read */
.byhand{font-size:13px;color:#55545A;margin:4px 0 8px}.byhand code{background:#fff;padding:2px 6px;user-select:all}
#ideas .ic-unread{font-size:14px;color:#55545A;margin:1.6rem 0 1rem}
"""

IDC_CSS = r"""
#ideas .idc{margin:2rem 0 1rem;font-family:"Helvetica Neue",Helvetica,Arial,sans-serif;color:#16161A}
#ideas .idc .ic-hd{display:flex;justify-content:space-between;align-items:flex-end;gap:12px;flex-wrap:wrap;margin-bottom:12px}
#ideas .idc .ic-ak{margin:0 0 4px;font:700 12px/1 "Helvetica Neue",Helvetica,Arial,sans-serif;letter-spacing:.06em;text-transform:uppercase;color:#D9603A}
#ideas .idc h2{margin:0;font:700 26px/1.08 "Helvetica Neue",Helvetica,Arial,sans-serif;letter-spacing:-.01em}
#ideas .idc h2 span{color:#D9603A}
#ideas .idc .ic-sub{margin:4px 0 0;font-size:14px;color:#55545A}
#ideas .idc .ic-cal{font:700 13px/1 "Helvetica Neue",Helvetica,Arial,sans-serif;color:#16161A;text-decoration:none;border-bottom:1px solid #16161A;padding-bottom:3px}
#ideas .idc .ic-list{background:#F5F3EF}
#ideas .idc .ic-ir{display:grid;grid-template-columns:52px minmax(0,1fr) auto;gap:12px;align-items:center;padding:10px 14px;border-bottom:1px solid #E4DFD6;cursor:pointer}
#ideas .idc .ic-th{width:52px;height:64px;background:#E6E2DA center/cover no-repeat;display:grid;place-items:center;font-style:normal;font-size:20px}
#ideas .idc .ic-th.ic-fi{background:repeating-linear-gradient(135deg,#E4E0D8 0 8px,#EAE6DF 8px 16px)}
#ideas .idc .ic-tg{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:2px}
#ideas .idc .ic-kd{font:700 10.5px/1.3 "Helvetica Neue",Helvetica,Arial,sans-serif;letter-spacing:.05em;text-transform:uppercase}
#ideas .idc .ic-fl{font-size:11.5px;color:#55545A}
#ideas .idc .ic-wh{font:700 10.5px/1.3 "Helvetica Neue",Helvetica,Arial,sans-serif;letter-spacing:.05em;text-transform:uppercase;color:#16161A;background:#fff;padding:0 6px}
#ideas .idc .ic-tx{min-width:0}
#ideas .idc .ic-tx b{display:block;font:700 15px/1.2 "Helvetica Neue",Helvetica,Arial,sans-serif;letter-spacing:-.01em}
#ideas .idc .ic-tx small{display:block;font-size:13px;color:#55545A;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;margin-top:2px}
#ideas .idc .ic-on{font:700 11.5px/1.2 "Helvetica Neue",Helvetica,Arial,sans-serif;color:#2F7D4F;white-space:nowrap;text-decoration:none}
#ideas .idc .ic-onw{display:flex;flex-direction:column;align-items:flex-end;gap:6px}
#ideas .idc .ic-open{font:700 12px/1 "Helvetica Neue",Helvetica,Arial,sans-serif;color:#fff;background:#16161A;padding:7px 12px;text-decoration:none;white-space:nowrap}
#ideas .idc .ic-tk{width:24px;height:24px;border-radius:50%;border:1.5px solid #16161A;display:grid;place-items:center;cursor:pointer;font:700 13px/1 "Helvetica Neue",Helvetica,Arial,sans-serif;color:#fff}
#ideas .idc .ic-tk.ic-picked{background:#D9603A;border-color:#D9603A}
#ideas .idc .ic-strip{display:flex;gap:4px;overflow-x:auto;padding:8px 14px 10px 78px;background:#F5F3EF;border-bottom:1px solid #E4DFD6}
#ideas .idc .ic-strip img{height:74px;flex:0 0 auto}
#ideas .idc .ic-strip::-webkit-scrollbar{height:6px}#ideas .idc .ic-strip::-webkit-scrollbar-thumb{background:#B9B3A8;border-radius:3px}
#ideas .idc .ic-all{margin-top:8px;background:none;border:0;padding:0;font:700 13px "Helvetica Neue",Helvetica,Arial,sans-serif;text-decoration:underline;cursor:pointer;color:#16161A}
#ideas .idc .ic-tr{margin-top:18px;display:flex;flex-wrap:wrap;align-items:center;gap:8px}
#ideas .idc .ic-tl{font:700 12px/1 "Helvetica Neue",Helvetica,Arial,sans-serif;letter-spacing:.06em;text-transform:uppercase;color:#B8892B;margin-right:4px}
#ideas .idc .ic-tp{background:#fff;border-left:3px solid #B8892B;padding:6px 10px}
#ideas .idc .ic-tp.ic-picked{outline:1.5px solid #16161A}
#ideas .idc .ic-tp b{display:block;font:700 13px/1.2 "Helvetica Neue",Helvetica,Arial,sans-serif}
#ideas .idc .ic-tp small{font-size:11.5px;color:#55545A}
#ideas .idc .ic-tsee{font:700 12.5px "Helvetica Neue",Helvetica,Arial,sans-serif;color:#16161A;background:none;border:0;padding:0;text-decoration:underline;cursor:pointer}
#ideas .idc .trend{margin-top:28px}
/* the section now sits under the cards, plain (no grey band); before ideas the card is slim */
#ideas{background:none!important;box-shadow:none!important;clip-path:none!important;padding:0!important;margin:0!important;width:auto!important}
#ideas .askcard.slim{margin:1.6rem 0 1rem;padding:16px 20px}
#ideas .askcard.slim h2{font-size:22px}
#ideas .mkbox{margin:1.6rem 0 1rem}
/* round 13 (Nicole's flow mock-up, Dec 4, flow-5 / 5b / 6): the bar under the header while it looks and when they're
   ready, and "See all <n> ideas, big" under the list's line. Her rules, word for word, under our own names. */
.ic-bar{margin:14px 0 4px;background:#F5F3EF;border-left:4px solid #D9603A;padding:12px 16px;display:flex;gap:14px;align-items:center;font-family:"Helvetica Neue",Helvetica,Arial,sans-serif;color:#16161A}
.ic-bar[hidden]{display:none}.ic-bar.ok{border-left-color:#2F7D4F}
.ic-bar b{font-size:15px}.ic-bar small{display:block;color:#55545A;font-size:13px;margin-top:2px}.ic-bar small a{color:#16161A}.ic-bar small a.big{font-weight:700}
.ic-bar .ic-look{display:flex;gap:6px;margin:0}.ic-bar .ic-look img{width:30px;height:38px;object-fit:cover;opacity:.35}
.ic-bar .ic-look img.on{opacity:1;outline:2px solid #D9603A;outline-offset:1px}
.ic-bar .ic-rd{display:flex;gap:4px}.ic-bar .ic-rd img{width:30px;height:38px;object-fit:cover}.ic-bar .ck{color:#2F7D4F}
.ic-dots::after{content:"";animation:icd 1.4s steps(4) infinite}@keyframes icd{0%{content:""}25%{content:"."}50%{content:".."}75%{content:"..."}}
#ideas .idc .ic-big{display:inline-block;margin-top:10px;background:#16161A;color:#fff!important;padding:10px 16px;font:700 14px "Helvetica Neue",Helvetica,Arial,sans-serif;text-decoration:none!important}
@media (prefers-reduced-motion:reduce){.ic-dots::after{animation:none;content:"…"}}
"""


RENAME = {"bar": "ibar", "box": "ibox", "lede": "ilede", "more": "imore", "strip": "istrip", "small": "ismall"}


def kit_css():
    """The mock-up's rules for the post kit page's ideas section (#ideas) and its bar and questions (#ideasFixed: fixed
    things can't sit inside the section's full-width band, which clips). Page-level rules of the mock-up are left out."""
    import ideas_look
    band = ("#ideas{background:#EDEAE4;color:#16161A;font:15px/1.5 var(--sans);box-shadow:0 0 0 100vmax #EDEAE4;clip-path:inset(0 -100vmax);"
            "margin-top:1.4rem;padding:22px 0 40px;scroll-margin-top:0;"
            "margin-left:calc(16px - clamp(16px,4vw,40px));margin-right:calc(16px - clamp(16px,4vw,40px))}"
            "@media(min-width:1180px){#ideas{width:1148px;margin-left:calc(50% - 574px);margin-right:0}}"
            "#ideasFixed{font:15px/1.5 var(--sans);color:#16161A}"
            "#ideas .copyline,#ideasFixed .copyline{display:flex;gap:8px;margin:6px 0 10px}"
            "#ideas .copyline code,#ideasFixed .copyline code{flex:1;background:#fff;border:1.5px solid #16161A;padding:11px 12px;font:15px var(--sans)}"
            "#ideas .askline{max-width:640px;margin:0 0 8px}#ideas .askline p{color:#55545A;margin:0 0 6px}"
            "#ideas .trline{margin-top:14px;max-width:640px}#ideas .trline p{font-size:13px;color:#55545A;margin:0 0 4px}"
            "#ideas .idea.placed{cursor:pointer}"
            "body:not(.live) #ideasFixed{display:none}#ideasFixed .ask{z-index:50}#ideasFixed .ibar{z-index:40}#ideasFixed .toast{z-index:60}"
            + MAKE_CSS.replace(".mkbox", "#ideas .mkbox").replace(".mkspin", "#ideas .mkspin") + ASK_CSS)
    return band + ideas_look.scoped("#ideas", RENAME) + ideas_look.scoped("#ideasFixed", RENAME)


KIT_JS = r"""
(function(){
  // The ideas on the post kit page (Nicole, Dec 3: "it should be on the bottom of the actual post kit... and it should probably be
  // condensed"): under Reels / Carousel / Stories, a heading and one slim row per idea, the whole-shoot three first, then the ones
  // on the calendar, then the rest, six at first; trending as one slim row; the full trend cards only on "See how to make them".
  const root = document.getElementById('ideasRoot'); if (!root) return;
  const W = JSON.parse(document.getElementById('ideas-words').textContent);
  const KIT = document.body.dataset.kit;
  const live = location.protocol.startsWith('http');
  let S = JSON.parse(document.getElementById('ideas-data').textContent);
  const OPEN = new Set(), TOPEN = new Set();
  let ALL = false;
  const SHOW = 6;
  const $ = id => document.getElementById(id);
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  // (v38 fix) ' ( ) encoded too, so a shoot with an apostrophe still shows its pictures inside url('...')
  const enc = s => encodeURIComponent(s).replace(/['()]/g, c => '%' + c.charCodeAt(0).toString(16).toUpperCase());
  const ph = (n, z) => '/kit-photo?kit=' + enc(KIT) + '&n=' + n + '&size=' + (z || 's');
  const fmt = (s, o) => String(s).replace(/\{(\w+)\}/g, (m, k) => (k in o ? o[k] : m));
  const dayw = iso => { const [y, m, d] = iso.split('-').map(Number); return new Date(y, m - 1, d).toLocaleDateString('en-US', {weekday:'short', month:'short', day:'numeric'}).replace(',', ''); };
  function toast(s){ const t = $('ideaToast'); t.textContent = s; t.style.display = 'block'; clearTimeout(toast.t); toast.t = setTimeout(() => t.style.display = 'none', 2600); }
  // (v38 fix) the Assistant's copy order: a selected hidden box and execCommand('copy') first (the app's pane honors it),
  // then the clipboard, waited for. True only when the line really went in.
  async function copyText(s){
    let ok = false;
    try { const a = document.createElement('textarea'); a.value = s; a.setAttribute('readonly', ''); a.style.cssText = 'position:fixed;top:0;left:0;opacity:0'; document.body.appendChild(a); a.focus(); a.select(); ok = document.execCommand('copy'); a.remove(); } catch (e) { ok = false; }
    if (!ok && navigator.clipboard) { try { await navigator.clipboard.writeText(s); ok = true; } catch (e) { ok = false; } }
    return ok;
  }
  // round 18: under a line just copied, "Copied. Paste it into the chat to start." (by hand: only "Paste it...")
  const HAND = {};
  function said(id, what){ const el = $(id); if (el) el.textContent = HAND[what] ? W.paste_start : W.copied_paste; }
  // ours (v38 fix): the copy didn't work: the line shown selected, and how to copy it by hand
  function byHand(btn, line, code){
    const box = btn.closest('.copyline') || btn;
    let m = box.nextElementSibling; if (!m || !m.classList.contains('byhand')) { m = document.createElement('p'); m.className = 'byhand'; box.after(m); }
    m.innerHTML = (code ? '' : `<code>${esc(line)}</code> `) + esc(W.copy_by_hand);
    const t = code || m.querySelector('code');
    try { const r = document.createRange(); r.selectNodeContents(t); const sel = getSelection(); sel.removeAllRanges(); sel.addRange(r); } catch (e) {}
  }
  async function post(body){
    if (!live) return null;
    try { const r = await fetch('/ideas', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(Object.assign({kit: KIT}, body))});
          const j = await r.json(); if (!j.ok) { toast(j.words || W.didnt); return null; } return j; }
    catch (e) { toast(W.didnt); return null; }
  }
  const ideasOnly = () => S.ideas.filter(x => x.kind !== 'trend');
  const colorOf = g => (W.colors || {})[g] || '#D9603A';
  function ordered(){
    const xs = ideasOnly();
    return xs.filter(x => x.whole).concat(xs.filter(x => !x.whole && x.on), xs.filter(x => !x.whole && !x.on));
  }
  function row(d){
    const thumb = d.film ? `<i class="ic-th ic-fi">${d.kind === 'voice' ? '🎙️' : '🎥'}</i>` : `<i class="ic-th" style="background-image:url('${ph(d.cover || (d.photos || [])[0])}')"></i>`;
    const tags = `<div class="ic-tg"><span class="ic-kd" style="color:${colorOf(d.group)}">${esc(d.short)}</span>${d.feel ? `<span class="ic-fl">${esc(d.feel)}</span>` : ''}${d.whole ? `<span class="ic-wh">${esc(W.whole_tag)}</span>` : ''}</div>`;
    const go = `/idea-open?kit=${encodeURIComponent(KIT)}&idea=${encodeURIComponent(d.id)}`;   // round 22: what a calendar tap opens
    const right = d.on ? `<span class="ic-onw"><a class="ic-on" href="${go}">${esc(fmt(W.on_cal_short, {day: dayw(d.on)}))}</a><a class="ic-open" href="${go}">${esc(W.open_idea)}</a></span>`
                       : `<span class="ic-tk${d.picked ? ' ic-picked' : ''}" title="${esc(W.pick_it)}" role="button" tabindex="0">${d.picked ? '✓' : ''}</span>`;
    const strip = OPEN.has(d.id) ? `<div class="ic-strip">${(d.photos || []).map(n => `<img src="${ph(n)}" alt="" loading="lazy">`).join('')}</div>` : '';
    return `<div class="ic-ir" data-id="${esc(d.id)}">${thumb}<div class="ic-tx">${tags}<b>${esc(d.title)}</b><small>${esc(d.why)}</small></div>${right}</div>${strip}`;
  }
  function drawList(){
    const xs = ordered(), n = xs.length, on = xs.filter(x => x.on).length;
    $('icH').innerHTML = `${esc(fmt(n === 1 ? W.ic_h1 : W.ic_h, {n}))} <span>${esc(fmt(W.ic_from, {short: S.short}))}</span>`;
    $('icSub').textContent = on ? fmt(on === 1 ? W.ic_sub1 : W.ic_sub, {n: on}) : W.ic_sub0;
    const first = xs.slice(0, SHOW).map(row).join(''), rest = xs.slice(SHOW).map(row).join('');
    $('icList').innerHTML = first + (rest ? `<div class="ic-more"${ALL ? '' : ' hidden'}>${rest}</div>` : '');
    $('icAll').hidden = n <= SHOW; $('icAll').textContent = ALL ? W.ic_fewer : fmt(W.ic_all, {n});
    $('icList').querySelectorAll('.ic-ir').forEach(el => el.ondblclick = e => {     // round 22: a double-click opens a placed idea
      const d = S.ideas.find(y => y.id === el.dataset.id); if (!d || !d.on || e.target.closest('a')) return;
      location.href = `/idea-open?kit=${encodeURIComponent(KIT)}&idea=${encodeURIComponent(d.id)}`; });
    $('icList').querySelectorAll('.ic-ir').forEach(el => el.onclick = async e => {
      const id = el.dataset.id, d = S.ideas.find(y => y.id === id); if (!d) return;
      if (e.target.closest('a')) return;
      if (e.target.closest('.ic-tk')) {
        d.picked = !d.picked; drawList(); bar();
        const j = await post({action: d.picked ? 'pick' : 'unpick', id}); if (j && j.state) { S = j.state; drawAll(); }
        return; }
      OPEN.has(id) ? OPEN.delete(id) : OPEN.add(id); drawList();      // a tap on the row: its example photos under it
    });
  }
  function trendSmall(t){
    const snd = String(t.sound || '');
    if (/^no one song/i.test(snd)) return fmt(W.tr_own, {what: t.what});
    const m = snd.match(/^[“"](.+?)[”"]\s*·\s*(.+)$/);
    if (m && String(t.title).includes(m[1])) return m[2];
    return snd;
  }
  function drawTrendRow(){
    const tr = $('icTr');
    if (S.making_trends) { tr.innerHTML = `<span class="ic-tl">${esc(W.tr_h)}</span><span class="mkspin" aria-hidden="true"></span><span class="ic-fl">${esc(W.making_trends)}</span>`; return; }
    if (!S.trends.length) { tr.innerHTML = `<span class="ic-tl">${esc(W.tr_h)}</span>${S.copied_trends ? `<span class="ic-fl ic-said">${esc(HAND.trends ? W.paste_start : W.copied_paste)}</span>` : `<span class="ic-fl">${esc(W.tr_none_short)}</span>`}<button class="ic-tsee" type="button" id="trCopy">${esc(W.tr_copy)}</button>`;
      $('trCopy').onclick = async () => { const b = $('trCopy'); const ok = await copyText(W.trend_line);
        if (ok) b.textContent = W.copied;
        HAND.trends = !ok; S.copied_trends = true; drawAll(); post({action: 'asked', what: 'trends'});      // round 18: copied, not started
        if (!ok) byHand($('icTr'), W.trend_line); };     // ours (v38 fix): copied by hand (under the row, so a redraw keeps it)
      return; }
    tr.innerHTML = `<span class="ic-tl">${esc(W.tr_h)}</span>` + S.trends.map(t => `<span class="ic-tp${t.picked ? ' ic-picked' : ''}"><b>${esc(t.title)}</b><small>${esc(trendSmall(t))}</small></span>`).join('')
      + `<a class="ic-tsee" href="#trFull" id="trSee">${esc($('trFull').hidden ? W.tr_see : W.tr_hide)}</a>`;
    $('trSee').onclick = e => { e.preventDefault(); $('trFull').hidden = !$('trFull').hidden; drawTrendRow(); if (!$('trFull').hidden) $('trFull').scrollIntoView({behavior: 'smooth', block: 'start'}); };
  }
  function drawTrends(){
    const g = $('trends'); g.innerHTML = '';
    S.trends.forEach(t => {
      const on = !!t.picked;
      const el = document.createElement('div'); el.className = 'tcard' + (on ? ' on' : '') + (TOPEN.has(t.id) ? ' open' : '');
      el.innerHTML = `<div class="tick">${on ? '✓' : ''}</div><div class="what">${esc(t.what)}</div><h3>${esc(t.title)}</h3>
        <div class="snd"><b>${esc(W.t_sound)}</b>${esc(t.sound)}</div><p>${esc(t.how)}</p>
        <div class="mk"><b>${esc(W.t_make)}</b>${esc(t.make)}</div>
        ${t.words ? `<div class="mk"><b>${esc(W.t_words)}</b>${esc(t.words)}</div>` : ''}
        ${t.getsound ? `<div class="mk"><b>${esc(W.t_get)}</b>${esc(t.getsound)}</div>` : ''}
        ${t.steps && t.steps.length ? `<button class="see" type="button">${esc(TOPEN.has(t.id) ? W.t_steps_hide : W.t_steps_open)}</button>
        <ol class="steps">${t.steps.map(x => `<li>${esc(x)}</li>`).join('')}</ol>` : ''}
        <div class="fade" style="margin-top:10px">${esc(t.lasts)}</div>
        <div class="src">${esc(fmt(W.t_seen, {date: t.seen_words}))} · <a href="${esc(t.url)}" target="_blank" rel="noopener">${esc(t.source)}</a></div>`;
      el.onclick = async e => {
        if (e.target.closest('a')) return;
        if (e.target.closest('.see')) { TOPEN.has(t.id) ? TOPEN.delete(t.id) : TOPEN.add(t.id); drawTrends(); return; }
        if (e.target.closest('.steps') || t.on) return;
        t.picked = !t.picked; drawTrends(); drawTrendRow(); bar();
        const j = await post({action: t.picked ? 'pick' : 'unpick', id: t.id}); if (j && j.state) { S = j.state; drawAll(); }
      };
      g.append(el);
    });
  }
  function drawAll(){
    const n = ideasOnly().length;
    // (v38 fix) the ideas couldn't be read just now: one quiet line, never "no ideas yet"
    $('icUnread').hidden = S.unreadable !== 'ideas';      // (v38 fix) the calendar can't be read: no line on the post kit
    const bh = $('mkIdeas').nextElementSibling; if (bh && bh.classList.contains('byhand')) bh.hidden = !S.making_ideas && !S.copied_ideas;   // ours (v38 fix; round 18: copied too)
    const bt = $('icTr').nextElementSibling; if (bt && bt.classList.contains('byhand')) bt.hidden = (!S.making_trends && !S.copied_trends) || !!S.trends.length;   // ours (v38 fix): the trends' copy-by-hand line goes once they arrive
    if (S.unreadable === 'ideas') { $('idc').hidden = true; $('askIdeas').hidden = true; $('mkIdeas').hidden = true; $('icBar').hidden = true; bar(); return; }
    // before there are ideas: the slim card; with ideas: the list. Round 13: while it looks, the bar under the header
    // says so (the old "being made" sign at the bottom is gone)
    $('idc').hidden = !n;
    $('askIdeas').hidden = !!n || !!S.making_ideas;
    $('askSaid').hidden = !S.copied_ideas; $('trSaid').hidden = !S.copied_trends;     // round 18: the line stays, with "Copied"
    said('askSaid', 'ideas'); said('trSaid', 'trends');
    $('mkIdeas').hidden = true;
    if (n) { drawList(); drawTrendRow(); drawTrends(); }
    $('icBig').textContent = n === 1 ? W.see_one_big : fmt(W.see_all_big, {n});
    // round 13, more (Nicole, Dec 4): once there are ideas, a way to them near the top too, beside My posting calendar
    let top = $('icTop'); const ql = $('queueLink');
    if (n && ql) { if (!top) { top = document.createElement('a'); top.className = 'go'; top.id = 'icTop'; ql.after(' ', top); }
      top.href = S.big; top.textContent = n === 1 ? W.see_idea_top : fmt(W.see_ideas_top, {n}); }
    else if (top) top.remove();
    drawBar();
    bar();
  }
  // round 13 (Nicole's flow mock-up, Dec 4): the bar under the header, flow-5 (looking) and flow-5b (ready)
  let spin = null;
  function drawBar(){
    const b = $('icBar'); clearInterval(spin); spin = null;
    if (S.ready) {
      b.className = 'ic-bar ok'; b.hidden = false;
      b.innerHTML = `<div class="ic-rd">${S.ready.covers.slice(0, 4).map(n => `<img src="${ph(n)}" alt="">`).join('')}</div><div><b><span class="ck">✓</span> ${esc(fmt(S.ready.count === 1 ? W.ready_1 : W.ready_n, {n: S.ready.count, short: S.short}))}</b>`
        + `<small><a class="big" href="${esc(S.big)}">${esc(W.see_big)}</a> &nbsp;${esc(W.or)} <a href="#ideas" id="icToList">${esc(W.to_list)}</a></small></div>`;
      $('icToList').onclick = e => { e.preventDefault(); $('ideas').scrollIntoView({behavior: 'smooth', block: 'start'}); };
      return; }
    if (S.making_ideas) {
      b.className = 'ic-bar'; b.hidden = false;
      b.innerHTML = `<div class="ic-look">${(S.look || []).slice(0, 6).map(n => `<img src="${ph(n)}" alt="">`).join('')}</div><div><b>${esc(fmt(W.bar_look, {n: S.photo_count}))}<span class="ic-dots"></span></b><small>${esc(W.bar_look_s)}</small></div>`;
      const im = [].slice.call(b.querySelectorAll('.ic-look img')); let i = 0;
      if (im.length) { im[0].classList.add('on'); spin = setInterval(() => { im.forEach(x => x.classList.remove('on')); im[++i % im.length].classList.add('on'); }, 450); }
      return; }
    b.hidden = true; b.innerHTML = '';
  }
  { const hd = document.querySelector('header.head'); if (hd) hd.after($('icBar')); }
  function waiting(){ return S.ideas.filter(x => x.picked && !x.on).length + S.trends.filter(t => t.picked && !t.on && !S.ideas.some(x => x.kind === 'trend' && x.trend && x.trend.id === t.id)).length; }
  function bar(){
    const n = waiting(); $('bar').classList.toggle('show', n > 0 && live);
    $('count').textContent = n === 1 ? W.picked_1 : fmt(W.picked_n, {n});
  }
  $('icAll').onclick = () => { ALL = !ALL; drawList(); };
  $('go').onclick = () => {
    const n = S.ideas.filter(x => x.picked && !x.on && x.kind !== 'trend').length || waiting();
    $('askH').textContent = fmt(W.when_h, {n});
    $('soonSay').textContent = fmt(W.soon_s, {n});
    $('spreadB').textContent = fmt(W.spread_b, {w: Math.round(Math.max(14, Math.min(35, Math.ceil(n / 1.5) * 7)) / 7)});
    $('ask').classList.add('show');
  };
  $('ask').onclick = e => { if (e.target.id === 'ask') $('ask').classList.remove('show'); };
  // (v38 fix) Escape closes the question, and the pop-up (as "I'll create the posts myself")
  document.addEventListener('keydown', e => { if (e.key !== 'Escape') return;
    if (!$('kp').hidden) kpMine();
    if ($('ask').classList.contains('show')) $('ask').classList.remove('show'); });
  document.querySelectorAll('#ask .opt').forEach(b => b.onclick = async () => {
    document.querySelectorAll('#ask .opt').forEach(x => x.disabled = true);
    const j = await post({action: 'place', how: b.dataset.w});
    document.querySelectorAll('#ask .opt').forEach(x => x.disabled = false);
    if (j && j.go) { location.href = j.go; return; }
    $('ask').classList.remove('show');
  });
  document.querySelectorAll('[data-copy]').forEach(b => b.onclick = async e => { e.stopPropagation(); const code = $(b.dataset.copy);
    const ok = await copyText(code.textContent);
    if (ok) { b.textContent = W.copied; setTimeout(() => b.textContent = W.copy, 1800); }
    const what = b.dataset.copy.startsWith('tr') ? 'trends' : 'ideas';
    HAND[what] = !ok; if (what === 'ideas') S.copied_ideas = true; else S.copied_trends = true; drawAll();     // round 18: copied; the sign waits for the chat
    post({action: 'asked', what});
    // ours (v38 fix): the line to copy by hand stays where it can be seen
    if (!ok) { if (what === 'ideas') byHand($('mkIdeas'), code.textContent); else byHand(b, code.textContent, code); } });
  // the pop-up right after the post kit is made (once per kit; Nicole, Dec 3); ?ask=ideas shows it on any kit (to look at it)
  const kp = $('kp');
  if (live && S.popup) setTimeout(() => { kp.hidden = false; }, 400);      // round 13: never now (the New post kit box asks)
  // v41 (Nicole, Dec 14): the New post kit box sends #ideas after "Yes, add my videos", so the question it was asking
  // comes back here; only while the kit has no ideas and none are being made or were asked for
  if (live && location.hash === '#ideas') {
    try { history.replaceState(null, '', location.pathname + location.search); } catch (e) {}
    if (!ideasOnly().length && !S.making_ideas && !S.copied_ideas && S.unreadable !== 'ideas') setTimeout(() => { kp.hidden = false; }, 400); }
  $('kpCp').onclick = async () => { const code = $('kpLine');
    const ok = await copyText(code.textContent);
    HAND.ideas = !ok; S.copied_ideas = true; drawAll(); post({action: 'popup', how: 'copy'});    // ours (v38 fix): answered, copied by hand or not (round 18: copied, not started)
    if (!ok) { byHand($('kpCp'), code.textContent, code); return; }           // the pop-up stays open to copy it by hand
    $('kpCp').textContent = W.copied; $('kpSaid').textContent = W.kp_said;
    setTimeout(() => { kp.hidden = true; }, 1800); };
  // (v38 fix) "I'll create the posts myself", and the same for a press outside the pop-up or Escape
  function kpMine(){ if (kp.hidden) return; kp.hidden = true; post({action: 'popup', how: 'mine'}); }
  $('kpMine').onclick = kpMine;
  kp.addEventListener('click', e => { if (e.target === kp) kpMine(); });
  drawAll();
  // ideas Claude saves, trends it finds and drafts it makes show up by themselves while the page is open
  if (live) setInterval(async () => {
    if (document.hidden) return;
    try { const r = await fetch('/ideas-state?kit=' + encodeURIComponent(KIT), {cache: 'no-store'});
          const j = await r.json().catch(() => null); if (!r.ok && !(j && j.unreadable)) return;      // (v38 fix) 503: can't be read just now
          if (j && j.stamp && j.stamp !== S.stamp) { S = j; drawAll(); } } catch (e) {}
  }, 4000);
})();
"""


def kit_words(kit, rec_kit=None):
    w = dict(ideas.WORDS)
    import arrange
    n = len(arrange.sheet_rows(kit))
    clips = len(ideas.footage_clips(kit))
    what = f"{n} photo{'s' if n != 1 else ''}" + (f" and {clips} clip{'s' if clips != 1 else ''}" if clips else "")
    w["what"] = what
    w["colors"] = ideas.COLORS
    # v40 (her approved mock-ups, Dec 8)
    w["cnote"] = "(Photos are shown in order. Your carousel designer lays them out when it's made.)"
    w["v_video"] = "VIDEO"; w["v_photo"] = "PHOTO"
    w["bnote"] = "(Your videos play in order. They're cut to the beat when you add your song.)"
    w["vnote"] = "(Your videos play first, then the photos. They're cut to the beat when you add your song.)"   # v41 (Nicole, Dec 14): "it should say video, photo"
    w["dcnote"] = "(Laid out the way it'll be made. You can change anything in your carousel designer.)"
    w["dsnote"] = "(Laid out the way it'll be made. You can change anything in your stories designer.)"
    w["snote"] = "(Photos are shown in order. Your stories designer lays them out when it's made.)"   # v41 (Nicole, Dec 14): stories swipe, like a carousel
    w["rnote"] = "(Photos are shown in order. They're cut to the beat when you add your song.)"   # v41 (Nicole, Dec 14): the same kind of note on a photo reel
    w["on_screen"] = "On screen, something like"
    w["trend_tag"] = "Trend: {t}"
    return w



# Dec 7 (Nicole: "people are gonna want to see everything"): a strip of example photos slides with a normal scroll too,
# not only a sideways trackpad swipe. Past either end, the page scrolls as usual.
STRIP_JS = r"""
document.addEventListener('wheel', e => {
  const s = e.target.closest && e.target.closest('.strip, .ic-strip');
  if (!s || s.scrollWidth <= s.clientWidth + 1 || Math.abs(e.deltaX) > Math.abs(e.deltaY)) return;
  const was = s.scrollLeft; s.scrollLeft += e.deltaY;
  if (s.scrollLeft !== was) e.preventDefault();
}, {passive: false});
"""

def kit_section(kit):
    """(the section's HTML, its CSS, its scripts) for the post kit page (kit.py build_page): her mock-up's "Ideas for
    <first name>'s shoot." and "Trending right now.", its bar, its question and its "Ideas you didn't pick", in the
    mock-up's own look. The cards are drawn by the script from the state it carries, and asked again every few seconds."""
    st = ideas.kit_state(kit)
    w = kit_words(kit)
    e = html.escape
    short = st["short"]
    html_ = ("<div class='ic-bar' id='icBar' hidden></div>"        # round 13: moved under the header by the script
             "<section id='ideas'><div id='ideasRoot'>"
             f"<p class='ic-unread' id='icUnread' hidden>{e(w['unread'])}</p>"     # ours (v38 fix)
             # with ideas: her condensed list (Dec 3)
             "<div class='idc' id='idc' hidden><div class='ic-hd'><div>"
             f"<p class='ic-ak'>{e(w['ak_eyebrow'])}</p><h2 id='icH'></h2><p class='ic-sub' id='icSub'></p>"
             f"<a class='ic-big' id='icBig' href='{e(st['big'])}'></a></div>"
             f"<a class='ic-cal' href='/calendar'>{e(w['ic_cal'])}</a></div>"
             "<div class='ic-list' id='icList'></div><button class='ic-all' id='icAll' type='button' hidden></button>"
             "<div class='ic-tr' id='icTr'></div>"
             f"<section class='trend' id='trFull' hidden><h2>{e(w['trend_a'])} <span>{e(w['trend_b'])}</span></h2>"
             f"<p class='tnote'>{e(w['trend_note'].format(week=st['week']))}</p><div class='tgrid' id='trends'></div>"
             f"<div class='trline'><p>{e(w['trend_again'])}</p><div class='copyline'><code id='trLine2'>{e(w['trend_line'])}</code><button class='btn' type='button' data-copy='trLine2'>{e(w['copy'])}</button></div><p class='ic-said' id='trSaid' hidden>{e(w['copied_paste'])}</p></div>"
             "</section></div>"
             # before there are ideas: the card, slim, under Stories
             f"<div class='askcard slim' id='askIdeas' hidden><p class='ak'>{e(w['ak_eyebrow'])}</p><h2>{e(w['kp_h_a'])} <span>{e(w['kp_h_b'])}</span></h2>"
             f"<p class='al'>{e(w['kp_say'])}</p>"
             f"<div class='copyline'><code id='askLine'>{e(w['ask_line'].format(short=short))}</code><button class='btn' type='button' data-copy='askLine'>{e(w['copy'])}</button></div>"
             f"<p class='ic-said' id='askSaid' hidden>{e(w['copied_paste'])}</p>"
             f"<p class='an'>{e(w['ak_note'])}</p></div>"
             f"<div class='mkbox' id='mkIdeas' hidden><span class='mkspin' aria-hidden='true'></span><span>{e(w['making_ideas'].format(what=w['what']))}</span></div>"
             "</div></section>"
             "<div id='ideasFixed'><div class='ibar' id='bar'><span id='count'></span><button class='btn' id='go' type='button'>" + e(w["go"]) + "</button></div>"
             "<div class='ask' id='ask'><div class='ibox'><h3 id='askH'></h3><p>" + e(w["when_say"]) + "</p>"
             "<button class='opt' data-w='soon' type='button'><b>" + e(w["soon_b"]) + "</b><span id='soonSay'></span></button>"
             "<button class='opt' data-w='spread' type='button'><b id='spreadB'></b><span>" + e(w["spread_s"]) + "</span></button>"
             "</div></div><div class='toast' id='ideaToast'></div>"
             f"<div class='kp-wrap' id='kp' hidden><div class='kp' role='dialog' aria-labelledby='kpH'><p class='ok'>{e(w['kp_ok'].format(short=short))}</p>"
             f"<h3 id='kpH'>{e(w['kp_h_a'])} <span>{e(w['kp_h_b'])}</span></h3><p>{e(w['kp_say'])}</p>"
             f"<div class='copyline'><code id='kpLine'>{e(w['ask_line'].format(short=short))}</code><button class='btn' id='kpCp' type='button'>{e(w['copy'])}</button></div>"
             f"<p class='said' id='kpSaid'></p>"
             f"<button class='opt' id='kpMine' type='button'><b>{e(w['kp_mine_b'])}</b><span>{e(w['kp_mine_s'])}</span></button></div></div></div>")
    tail = (f"<script type='application/json' id='ideas-data'>{_json_script(st)}</script>"
            f"<script type='application/json' id='ideas-words'>{_json_script(w)}</script><script>{KIT_JS}</script><script>{STRIP_JS}</script>")
    return html_, kit_css(), tail


def footage_line(kit):
    """v38 section 4, with this: while the post kit has no clips, one plain line under its buttons."""
    if ideas.footage_clips(kit):
        return ""
    import kit_points
    if kit_points.is_pointing(kit) and kit_points.why_unreadable(kit):
        return ""                               # ours (kit points): a record that can't be read is never "no clips yet"
    return f"<p class='ifoot'>{html.escape(ideas.WORDS['footage_line'])}</p>"


# ---------- the posting queue page: Calendar | Grid ----------

CAL_WORDS = {
    # her round 8 mock-up's calendar screen, word for word
    "title_a": "Your posting", "title_b": "calendar.",
    "lede": "Everything going out, from all your shoots. Tap a post to make it or look at it.",
    "home_back": "← Home", "queue_link": "My posting queue →", "cal_link": "Your posting calendar →",
    "tab_cal": "Calendar", "tab_grid": "Grid",
    "k_reel": "Reels", "k_carousel": "Carousels", "k_stories": "Stories", "k_trend": "Trends",
    # Nicole, Dec 3 (one set of dates): one set of stage words everywhere: Idea, Draft, Ready, Posted
    "s_idea": "Idea", "s_draft": "Draft", "s_ready": "Ready", "s_posted": "Posted",
    "today": "Today", "earlier": "‹ Earlier", "later": "Later ›", "this_week": "This month",
    "say": "Drag any post to another day. Tap a post to open it and make it.",
    "handle": "Your grid",      # ours (v38 fix): when neither their grid nor their Brand Homebase gives a name
    "unread": "Your calendar couldn't be read just now. Try again in a moment.",   # ours (v38 fix)
    "copy_by_hand": "Press Command-C (Ctrl-C on a PC) to copy it.",   # ours (v38 fix)
    "gnote": "The newest post sits top left, like your Instagram. Stories don't show on your grid.",
    "make_now": "Make it now",
    "move_day": "Move to another day",
    "see_all_shoot": "See all {short} ideas",       # round 13, more
    "copy_line": "Make drafts of my {short} ideas",
    "copy": "Copy", "copied": "Copied",
    "posted_toast": "Posted. Nice!",
    "pk_on": "Tap when you've posted it", "pk_off": "Posted. Tap to take it off",
    "moved": "Moved to {day}.",
    "drafted": "Draft made: {title}.",
    "making_draft": "Making your draft…",
    "making_one": "Making your draft…",
    "making_line": "Making your drafts… {done} of {total} done",
    "stalled_line": "Paste the line in the chat to make your drafts.",
    "copied_drafts": "Copied. Paste it into the chat to make your drafts.",      # round 18
    "empty": "Nothing on your calendar yet. Tap any day to add a post.",     # v42 (Nicole, Dec 15: putting ideas on isn't the only way)
    # v42 (Nicole, Dec 15, her approved mock-up): the first-time how-tos (first_time.py's look)
    "ft_cal_lead": "Your posting calendar shows what you’re posting each day, so you can plan ahead and post regularly.",
    "ft_cal_steps": [["Tap a day to add a post.", "Make something new for that day, or choose a post you’ve already made."],
                     ["Put posts on as you make them.", "Every time you finish a reel, carousel or stories, I’ll ask what day you want to post it."],
                     ["Move things around anytime.", "Drag a post to a different day. Once you’ve posted it, tap the check mark."]],
    "ft_cal_note": "These steps go away once you have a post on your calendar.",
    "ft_grid_lead": "Your grid shows how your Instagram feed will look once your planned posts go up, so you can make sure everything looks good together before you post.",
    "ft_grid_steps": [["Plan posts on your calendar.", "They show up here in the order they’ll go out, outlined in orange."],
                      ["Link your Instagram.", "Press Copy below and paste it into the chat. I’ll link your Instagram, so the posts already on it show here and you see your real feed."],
                      ["Rearrange if something doesn’t look right.", "Drag a post to a new spot, and the others move over a day to make room."]],
    "ft_grid_note": "These steps go away once you have a post on your calendar.",
    "ft_grid_go": "Copy “Read my grid”", "ft_grid_line": "Read my grid",
    "didnt": "That didn't save. Try again in a moment.",
    # ---- Dec 3, one set of dates: her approved mock-up (flow fixes, Dec 3), word for word ----
    "yes_posted": "Yes, posted", "move_it": "Move it",
    "dy_h": "Did you post these?", "dy_s": "Their day has passed. Mark them posted so your grid stays right, or move one to a new day.",   # round 35
    "set_for": "It was set for {day}.",
    "move_pick": "Pick a new day:", "move_go": "Move", "move_drag": "or drag it to a day on the calendar.",   # ours: "Move it" lets them pick or drag
    "often": "You post about {words}.", "often_none": "How often do you post?", "change": "Change", "choose": "Choose",
    "often_saved": "Saved. You post about {words}.",
    "g_title_a": "Your", "g_title_b": "grid.",
    "g_lede": "How your feed will look, newest first. The outlined ones are coming up.",
    "g_read": "Your Instagram was last read {day}. To update it, copy",
    "g_unread": "Your Instagram hasn't been read yet. To read it, copy",          # ours: before it was ever read
    "g_read_line": "Read my grid again",
    "next_up": "Next up · {day}",
    "sel_h": "Selected post",
    "k_reel1": "Reel", "k_carousel1": "Carousel", "k_single1": "Single post",
    "not_posted": "Not posted", "posted1": "Posted",
    "open_it": "Open it", "change_photo": "Change the photo it shows", "set_remind": "Set a reminder to post",
    "tip": "Tap any post in your grid to see it here. Drag a post to a new spot. The post there moves over a day to make room.",   # Dec 4 (Nicole's final drag rule)
    "chk_h": "How your grid looks",
    "chk_sub": "Want suggestions for organizing your grid? Copy this into the chat, and I'll look over your feed and share what I'd change.",   # round 4
    "chk_line": "Check how my grid looks",
    "loose_h": "Not on your calendar yet",          # ours: the old queue's pieces that are on no day, so nothing is lost
    "put": "Put it on my calendar",
    "on_cal": "On your calendar {day}.",
    "dragged": "Moved. The post that was there moved over a day.",   # Dec 4 (ours)
    "past_drag": "That day has already gone by. Answer Did you post it? first.",
    # the cover picker and the reminder, from the posting queue page, word for word (posting_queue.SCRIPT's PW and RW)
    "reel_line": "Pick the photo your reel shows in your grid. When you post it, tap Edit cover and choose the same photo so your feed matches.",
    "carousel_line": "Instagram shows a carousel’s first slide in your grid, so pick the slide you want people to see first.",
    "from_reel": "From your reel, in the order it plays", "use_other": "+ Use a different photo", "hide_other": "Hide the other photos",
    "any_other": "Any other photo from the shoot", "finding": "Finding the photos…",
    "cant": "I can’t find this post’s photos right now. Open its post kit once, then try again.",
    "changed_reel": "Changed. Pick this one as the cover when you post.", "changed_carousel": "Changed. That’s its photo in your grid now.",
    "r_ask": "Want a reminder on its posting day? Your phone will tell you when to post.",
    "r_yes": "Remind me", "r_no": "I'll post it myself", "r_what": "What time?", "r_or": "or ", "r_own": "Set",
    "r_finding": "Finding your calendars…", "r_cant": "I can’t reach your Calendar right now.",
    "r_which": "Which calendar does your phone show?", "r_which2": " Your reminders go there.",
    "r_on1": "🔔 I'll remind you on ", "r_on2": " on your ", "r_on3": " calendar.", "r_change": "Change time", "r_off": "Turn off",
    "r_set_toast": "Reminder set: {when}.", "r_off_toast": "No reminder for this one.", "r_again": "Try again",
    "r_slow": " If your Mac asks whether this can use your Calendar, say yes.",
    "r_pc_ask": "Want a reminder on its posting day? I’ll make a calendar file to add to your calendar.",
    "r_pc_new1": "🔔 Your reminder for ", "r_pc_new2": " is ready. It isn’t on your calendar until you add it.",
    "r_pc_add": "Add to my calendar",
    # ours (v39 fix): what the posting page said when a reminder isn't where it should be, word for word
    "r_trouble": "I couldn’t update your calendar just now.", "r_pc_trouble": "I couldn’t make your calendar file just now.",
    "r_pc_again2": " has changed. Add it to your calendar again.", "r_pc_add_again": "Add it again",
    "r_pc_handed1": "🔔 Reminder for ", "r_pc_handed2": ": opened in your calendar app. I can’t see your calendar, so check that it’s there and that it has an alert.",
    "r_pc_notyet2": " isn’t ready to add yet. Give it a moment.",
    "r_pc_off": "This reminder is off. If it’s already on your calendar, take it off there too. If your calendar app keeps it, delete that one event by hand.",
    "r_pc_take": "Take it off my calendar", "r_pc_new_one": "Set a new reminder",
    "r_pc_set_toast": "Reminder ready: {when}. Add it to your calendar.", "r_pc_off_toast": "Reminder off. Take it off your calendar too.",
    "r_pc_opened": "Opened in your calendar app. Say yes to it there.", "r_pc_opened_n": "Opened {n} reminders in your calendar app. Say yes to each one there.",
    "r_pc_open_cant": "I couldn’t open that calendar file. Tell the Assistant instead.",
    "r_none": "Reminders can't be set on this computer.",      # ours: no calendar here at all
    "posted_toast2": "Posted. Nice. It’s in your feed now.", "back_toast": "Back on your calendar, not posted.",
    # ---- Dec 3, round 2: add a post on an empty day (her approved mock-up add-day.html), word for word ----
    "add_a_post": "+ Add a post",
    "add_h": "Add a post on ",
    "add_single": "+ New single post", "add_kit": "+ New post kit",
    "add_pick": "Ideas you haven't made yet", "add_waiting": "({n})",          # round 4 (was "Or pick one of your ideas (N waiting)")
    "add_made": "Posts you've made",                                           # round 4
    "add_made_none": "Nothing made that isn't on your calendar.",             # ours: an empty list
    "add_stage": "{shoot} · {stage}",
    "add_search": "Search your ideas or a shoot",
    "add_put": "Put it on {day}",
    "add_none": "No ideas waiting right now.",                 # ours: an empty list
    "add_nofind": "Nothing matches that.",                     # ours: a search that finds nothing
    "add_close": "Close",
    "add_put_toast": "On your calendar {day}.",                # ours
}

CAL_CSS = r"""
:root{--c-reel:#D9603A;--c-carousel:#3F6E8C;--c-stories:#C26A8D;--c-trend:#B8892B}
.ptabs{display:inline-flex;justify-self:start;width:fit-content;border:1.5px solid var(--ink);border-radius:999px;overflow:hidden;margin:1rem 0 .2rem}
.ptabs button{background:none;border:0;padding:.55rem 1.3rem;font:600 14px/1 var(--sans);cursor:pointer;color:var(--ink)}
.ptabs button.on{background:var(--ink);color:#fff}
.calsec{padding:1.2rem 0 .4rem}
.calsec[hidden],.gridview[hidden]{display:none}
.calhead{display:flex;justify-content:space-between;align-items:end;flex-wrap:wrap;gap:12px;margin-bottom:12px}
.calhead h2{margin:0;font:600 26px/1.1 var(--sans);letter-spacing:-.02em}.calhead h2 em{font-style:normal;color:var(--coral-2)}
.calhead .small{color:var(--ink-2);font-size:14px;margin-top:.3rem}
.ckey{display:flex;flex-wrap:wrap;gap:14px;font-size:13px;color:var(--ink-2);margin-top:8px}
.ckey span{display:inline-flex;align-items:center;gap:6px}
.ckey i{width:12px;height:12px;border-radius:3px;display:inline-block}
.ckey em{font-style:normal;display:inline-block;width:22px;height:14px;border-radius:3px;background:#fff;border:1px solid var(--line)}
.ckey em.i{border:1.5px dashed var(--ink-2);opacity:.6}.ckey em.r{border-color:#2F7D4F}.ckey em.p{background:#2F7D4F;border-color:#2F7D4F}
.cnav{display:flex;gap:6px;align-items:center}
.cnav button{border:1px solid var(--line);background:var(--paper);border-radius:999px;padding:.45rem .85rem;font:600 13px/1 var(--sans);cursor:pointer;color:var(--ink)}
.cnudge{display:none;background:var(--paper);border-left:4px solid var(--coral-2);border-radius:12px;padding:12px 14px;margin:0 0 12px;font-size:14.5px;align-items:center;gap:12px;flex-wrap:wrap;box-shadow:0 1px 0 var(--line)}
.cnudge.show{display:flex}
.cnudge a{font:600 14px/1 var(--sans);color:var(--ink)}
.cwrap{background:var(--paper);border-radius:18px;padding:14px;box-shadow:0 1px 0 var(--line);overflow-x:auto}
.cmtitle{font:600 20px/1.1 var(--sans);letter-spacing:-.01em;margin:0 0 10px}
.cmonth{display:grid;grid-template-columns:repeat(7,minmax(104px,1fr));border-top:1px solid var(--line);border-left:1px solid var(--line);min-width:740px}
.cdow{padding:8px 8px 6px;font:700 11px/1 var(--sans);letter-spacing:.06em;text-transform:uppercase;color:var(--ink-2);border-right:1px solid var(--line);border-bottom:1px solid var(--line);background:var(--cream)}
.cday{background:#fff;min-height:128px;padding:7px;display:flex;flex-direction:column;gap:6px;border-right:1px solid var(--line);border-bottom:1px solid var(--line)}
.cday.wknd{background:#FCFBF9}
.cday.past{background:#F7F6F3}.cday.past .n{color:#B5B0A7}
.cday.over{background:#FFF8F4;outline:2px dashed var(--coral);outline-offset:-2px}
.cday .n{font:700 13px/1 var(--sans);display:flex;align-items:center;gap:6px;flex-wrap:wrap}
.cday .n .d{width:24px;height:24px;display:inline-grid;place-items:center;border-radius:50%}
.cday.today .n .d{background:var(--c-reel);color:#fff}
.cday .n .mo{font-size:11px;color:var(--ink-2);font-weight:500;text-transform:uppercase;letter-spacing:.04em}
.cday .n i{font:500 10.5px/1.3 var(--sans);color:var(--ink-2);font-style:normal;background:var(--cream);border:1px solid var(--line);padding:1px 6px;border-radius:10px}
.cday .tdy{font:700 10.5px/1 var(--sans);color:var(--c-reel);letter-spacing:.04em;text-transform:uppercase}
.cpost{display:block;background:#fff;border-radius:8px;overflow:hidden;box-shadow:0 1px 0 rgba(0,0,0,.04),0 0 0 1px var(--line);position:relative;cursor:pointer;text-decoration:none;color:var(--ink)}
.cpost[data-move='1']{cursor:grab;touch-action:none;user-select:none}
.cpost:hover{box-shadow:0 4px 14px rgba(0,0,0,.10),0 0 0 1px var(--line)}
.cpost .ph{height:58px;background:#EDE9E2 center 30%/cover no-repeat}
.cpost .ph.fi{background:repeating-linear-gradient(135deg,#E9E5DE 0 8px,#F0EDE7 8px 16px)}
.cpost .pt{padding:6px 8px 7px;border-top:3px solid var(--c)}
.cpost .ty{display:block;font:700 9.5px/1.2 var(--sans);letter-spacing:.05em;text-transform:uppercase;color:var(--c);margin-bottom:2px}
.cpost b{font:600 12px/1.25 var(--sans);display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.cpost .st{display:block;font:500 10px/1.25 var(--sans);margin-top:3px;color:var(--ink-2)}
.cpost.g-reel{--c:var(--c-reel)}.cpost.g-carousel{--c:var(--c-carousel)}.cpost.g-stories{--c:var(--c-stories)}.cpost.g-trend{--c:var(--c-trend)}
.cpost.g-trend .pt{background:#FBF6EA}
/* round 13 (Nicole, Dec 4: "it is technically a draft"): a post whose draft isn't made yet looks like a draft */
.cpost.s-draft .st{color:var(--c);font-weight:700}
.cpost.s-ready .st,.cpost.s-posted .st{color:#2F7D4F;font-weight:700}
.cpost.s-posted .ph{filter:saturate(.55)}
.cpost .pk{position:absolute;top:6px;right:6px;width:24px;height:24px;border-radius:50%;background:rgba(255,255,255,.95);border:1.5px solid #2F7D4F;color:#2F7D4F;font:700 12px/1 var(--sans);display:none;place-items:center;cursor:pointer;z-index:2;padding:0}
.cpost.s-ready .pk,.cpost.s-posted .pk{display:grid}
.cpost.s-posted .pk{background:#2F7D4F;color:#fff}
.cpost.pop .pk{animation:cpop .5s}
@keyframes cpop{0%{transform:scale(.6)}60%{transform:scale(1.35)}100%{transform:scale(1)}}
.cpost.flash{animation:cfl .7s}
@keyframes cfl{0%{transform:scale(1)}40%{transform:scale(1.06)}100%{transform:scale(1)}}
.cwhy{font-size:12.5px;color:var(--ink-2);margin-top:10px}
.cask{position:fixed;inset:0;background:rgba(31,36,48,.45);display:none;place-items:center;padding:16px;z-index:50}
.cask.show{display:grid}
.cbox{background:var(--cream);border-radius:22px;max-width:480px;width:100%;padding:24px;box-shadow:var(--shadow)}
.cbox h3{margin:0 0 6px;font:600 23px/1.15 var(--sans);letter-spacing:-.02em}
.cbox p{color:var(--ink-2);margin:0 0 16px;font-size:14.5px}
.cbox .copt{display:block;width:100%;text-align:left;background:var(--paper);border:1.5px solid var(--line);border-radius:14px;padding:13px 15px;margin-bottom:10px;cursor:pointer;font:15px/1.3 var(--sans);color:var(--ink)}
.cbox .copt b{display:block;font:600 16px/1.3 var(--sans)}.cbox .copt span{color:var(--ink-2);font-size:13.5px}
.cbox .copt:hover{border-color:var(--ink)}
.cbox .cline{display:flex;gap:8px;margin:6px 0 10px}
.cbox .cline code{flex:1;background:#fff;border:1.5px solid var(--ink);border-radius:12px;padding:11px 12px;font:500 15px/1.3 var(--sans)}
.cbox .cbtn{border:0;border-radius:999px;padding:.65rem 1.1rem;font:600 14px/1 var(--sans);cursor:pointer;background:var(--ink);color:#fff}
.cbox .cbtn.o{background:transparent;color:var(--ink);border:1.5px solid var(--ink);width:100%;margin-top:6px}
.cbox .small2{font-size:13px;color:var(--ink-2)}
/* the grid (part 6): the calendar's posts as tiles in the same grid, by day */
.tile.cal{cursor:pointer}.tile.cal img{pointer-events:none}
.tile.cal .k{background:rgba(0,0,0,.6);text-transform:none;letter-spacing:.02em;font-size:11px;z-index:1}
.tile.cal::after{content:'';position:absolute;left:0;right:0;bottom:0;height:55%;background:linear-gradient(to top,rgba(0,0,0,.5),rgba(0,0,0,0));pointer-events:none}
.tile.cal .d{z-index:1}

.tile.cal.s-draft{opacity:.82}
.tile.cal .fi{position:absolute;inset:0;background:repeating-linear-gradient(135deg,#E4E0D8 0 10px,#EAE6DF 10px 20px)}
.tile.cal .cst{position:absolute;left:8px;right:8px;bottom:34px;font:600 11.5px/1.25 var(--sans);color:#fff;text-shadow:0 1px 3px rgba(0,0,0,.6);z-index:1;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.tile.cal.s-posted::before{content:"\2713";position:absolute;top:8px;right:8px;width:22px;height:22px;border-radius:50%;background:#2F7D4F;color:#fff;font:700 12px/1 var(--sans);display:grid;place-items:center;z-index:2}
"""

CAL_JS = r"""
(function(){
  // Your posting calendar, its own page: her round 8 mock-up's calendar screen (ideas8.html#calendar), drawn from
  // /calendar-state with the mock-up's own markup (drawCal, drawGrid, nudge, askDrafts).
  const W = JSON.parse(document.getElementById('cal-words').textContent);
  let C = JSON.parse(document.getElementById('cal-data').textContent);
  const live = location.protocol.startsWith('http');
  const Q = new URLSearchParams(location.search);
  // v40: the posts just put on the calendar (Put it / Put them on my calendar), lit up until Got it
  let JUST = new Set((Q.get('just') || '').split(',').filter(Boolean)), JPULSE = true;
  const JA_TAG = 'Just added', JA_TAP = 'Draft · Tap to open', JA_GOT = 'Got it',
        JA_ONE = 'Just added to your calendar: {post}. Tap it to open your draft.',
        JA_FEW = 'Just added to your calendar: {posts}. Tap one to open your draft.',
        JA_MANY = 'Just added to your calendar: <b>{n} posts</b>, lit up below. Tap one to open your draft.';
  const DAYSHORT = k => { const [y, m, d] = k.split('-').map(Number); return new Date(y, m - 1, d).toLocaleDateString('en-US', {weekday: 'short', month: 'short', day: 'numeric'}); };
  const $ = id => document.getElementById(id);
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const fmt = (s, o) => String(s).replace(/\{(\w+)\}/g, (m, k) => (k in o ? o[k] : m));
  const pday = k => { const [y, m, d] = k.split('-').map(Number); return new Date(y, m - 1, d); };
  const key = d => d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
  const addDays = (d, n) => { const x = new Date(d); x.setDate(x.getDate() + n); return x; };
  const DAYNAME = k => pday(k).toLocaleDateString('en-US', {weekday:'long', month:'short', day:'numeric'});
  // round 32 (Nicole, Dec 7): one whole month at a time; MONTH null is "this month" (next month in its last week)
  let MONTH = null;
  // ours (v39 fix): a first post already among the days shown changes nothing (the last week of a month shows next month too)
  const shownDay = k => k >= C.first && k < key(addDays(pday(C.first), C.days));
  if (/^\d{4}-\d\d-\d\d$/.test(Q.get('first') || '') && !shownDay(Q.get('first')) && Q.get('first').slice(0, 7) !== C.month) { MONTH = Q.get('first').slice(0, 7); setTimeout(() => refresh(true), 0); }
  const stepMonth = (mo, n) => { const [y, m] = mo.split('-').map(Number); const d = new Date(y, m - 1 + n, 1); return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0'); };
  const prev = {};
  C.posts.forEach(p => prev[p.id] = p.stage + '|' + p.words);
  function toast(s){ const t = $('toast'); t.textContent = s; t.style.display = 'block'; clearTimeout(toast.t); toast.t = setTimeout(() => t.style.display = 'none', 2600); }
  // (v38 fix) the Assistant's copy order (execCommand first, then the clipboard, waited for); true only when it worked
  async function copyText(s){
    let ok = false;
    try { const a = document.createElement('textarea'); a.value = s; a.setAttribute('readonly', ''); a.style.cssText = 'position:fixed;top:0;left:0;opacity:0'; document.body.appendChild(a); a.focus(); a.select(); ok = document.execCommand('copy'); a.remove(); } catch (e) { ok = false; }
    if (!ok && navigator.clipboard) { try { await navigator.clipboard.writeText(s); ok = true; } catch (e) { ok = false; } }
    return ok;
  }
  // ours (v38 fix): the copy didn't work: the line shown selected, and how to copy it by hand
  function byHand(btn, code, line){
    const box = btn.closest('.copyline') || btn;
    let m = box.nextElementSibling; if (!m || !m.classList.contains('byhand')) { m = document.createElement('p'); m.className = 'byhand'; box.after(m); }
    if (line != null) { m.innerHTML = `<code>${esc(line)}</code> ` + esc(W.copy_by_hand); code = m.querySelector('code'); }   // ours (v38 fix): the line itself, kept through a redraw
    else m.textContent = W.copy_by_hand;
    try { const r = document.createRange(); r.selectNodeContents(code); const sel = getSelection(); sel.removeAllRanges(); sel.addRange(r); } catch (e) {}
  }
  async function send(body){
    if (!live) return null;
    try { const r = await fetch('/ideas', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(body)});
          const j = await r.json(); if (!j.ok) { toast(j.words || W.didnt); return null; } return j; }
    catch (e) { toast(W.didnt); return null; }
  }
  async function refresh(force){
    const asked = MONTH;    // round 32: an answer for a month they've already moved past is dropped
    try { const r = await fetch(asked ? '/calendar-state?month=' + asked : '/calendar-state', {cache:'no-store'}); if (!r.ok || asked !== MONTH) return;
          const j = await r.json(); if (asked !== MONTH) return;
          // ours (v22 ci): never redraw the month under a press or an open three-dots menu: a click whose press and
          // release fell either side of a redraw was lost (the menu never opened). It is drawn the moment they let go.
          if (HELD.down || OFFM) { HELD.later = HELD.later || force || j.stamp !== C.stamp; return; }
          if (force || j.stamp !== C.stamp) { mark(j); C = j; drawAll(); } } catch (e) {}
  }
  const HELD = {down: false, later: false};      // ours (v22 ci)
  function heldLater(){ if (HELD.later && !HELD.down && !OFFM) { HELD.later = false; setTimeout(() => refresh(true), 0); } }
  document.addEventListener('pointerdown', () => { HELD.down = true; }, true);
  ['pointerup', 'pointercancel'].forEach(t => document.addEventListener(t, () => { HELD.down = false; setTimeout(heldLater, 0); }, true));
  window.addEventListener('blur', () => { HELD.down = false; setTimeout(heldLater, 0); });
  function mark(j){
    j.posts.forEach(p => { const was = prev[p.id], now = p.stage + '|' + p.words;
      if (was && was !== now) { p.flash = true; if (was.startsWith('idea') && p.stage === 'draft') toast(fmt(W.drafted, {title: p.title})); }
      prev[p.id] = now; });
  }
  const typeOf = p => p.group;
  function drawCal(){
    const m = $('month'); m.innerHTML = '';
    ['Mon','Tue','Wed','Thu','Fri','Sat','Sun'].forEach(w => m.insertAdjacentHTML('beforeend', `<div class="dow">${w}</div>`));
    const by = {}; C.posts.forEach(p => (by[p.date] = by[p.date] || []).push(p));
    const first = pday(C.first), today = C.today;
    const counts = {};
    for (let i = 0; i < C.days; i++){
      const d = addDays(first, i), k = key(d);
      counts[d.getFullYear() * 12 + d.getMonth()] = (counts[d.getFullYear() * 12 + d.getMonth()] || 0) + 1;
      const el = document.createElement('div'); el.className = 'day' + (k < today ? ' past' : '') + (k === today ? ' today' : '') + (d.getDay() === 0 || d.getDay() === 6 ? ' wknd' : '');
      el.dataset.k = k;
      const mo = d.getDate() === 1 || i === 0 ? d.toLocaleString('en-US', {month:'short'}) : '';
      el.innerHTML = `<div class="n">${mo ? `<span class="mo">${mo}</span>` : ''}<span class="d">${d.getDate()}</span>${k === today ? `<span class="tdy">${esc(W.today)}</span>` : ''}${C.holidays[k] ? `<i>${esc(C.holidays[k])}</i>` : ''}</div>`;
      if (!(by[k] || []).length && k >= today) {      // Dec 3, round 2: every empty day still to come has a small +
        el.classList.add('hov'); el.dataset.empty = '1';
        el.insertAdjacentHTML('beforeend', `<button type="button" class="plus" aria-label="${esc(W.add_a_post.replace('+ ', '') + ', ' + DAYNAME(k))}">+</button>`);
        el.addEventListener('click', e => { if (Date.now() - (D.dropAt || 0) < 400) return; openAdd(k); });
      }
      (by[k] || []).forEach(p => {
        const past = k < today && (p.stage === 'idea' || p.stage === 'draft');
        const c = document.createElement('div'); c.className = 'post t-' + typeOf(p) + (p.group === 'trend' ? ' new tr' : ' new') + ' s-' + p.stage + (p.flash ? ' flash' : '') + (p.pop ? ' pop' : '');
        c.dataset.id = p.id; c.dataset.move = p.stage === 'posted' ? '' : '1'; p.flash = false; p.pop = false;
        // (v38 fix) reachable by keyboard: a link, Enter opens it
        c.setAttribute('role', 'link'); c.tabIndex = 0; c.setAttribute('aria-label', p.title + ', ' + DAYNAME(p.date) + ', ' + p.words);
        c.addEventListener('keydown', e => { if (e.key === 'Enter' && e.target === c) location.href = p.open; });
        const ph = (p.film || !p.thumb) ? '<div class="ph fi"></div>' : `<div class="ph" style="background-image:url('${esc(p.thumb)}')"></div>`;
        if (p.making) c.classList.add('making');
        const ja = JUST.has(p.id) && p.stage !== 'posted';
        const st = p.making ? `<span class="mkspin" aria-hidden="true"></span>${esc(W.making_draft)}` : ja ? esc(JA_TAP) : esc(past ? W.move_day : p.words);
        if (ja) { c.classList.add('ja'); if (JPULSE) c.classList.add('jp'); el.classList.add('ja'); }
        c.innerHTML = ph + `<div class="pt">${ja ? `<span class="jat">${esc(JA_TAG)}</span>` : ''}<span class="ty">${esc(p.short)}</span><b>${esc(p.title)}</b><span class="st">${st}</span></div>`
          + `<button class="pk" type="button" title="${esc(p.stage === 'posted' ? W.pk_off : W.pk_on)}">✓</button>`;
        // (v38 fix) the posted ✓ also works from a click the pointer didn't make (the keyboard, a screen reader)
        c.querySelector('.pk').addEventListener('click', e => { e.stopPropagation(); if (Date.now() - (D.pkAt || 0) > 800) togglePosted(p); });
        // v41 (Nicole, Dec 14, her approved mock-up): three dots, Open it / Take it off my calendar; a tap on the post still opens it
        c.insertAdjacentHTML('beforeend', `<button class="dt" type="button" aria-label="${esc(OFF.more + ', ' + p.title)}" aria-expanded="false">•••</button>`);
        const dt = c.querySelector('.dt');
        dt.addEventListener('pointerdown', e => e.stopPropagation());
        dt.addEventListener('keydown', e => e.stopPropagation());
        dt.addEventListener('click', e => { e.stopPropagation(); if (dt.getAttribute('aria-expanded') === 'true') offClose(); else offMenu(dt, p); });
        c.addEventListener('dragstart', e => e.preventDefault());
        c.addEventListener('contextmenu', e => { if (D.p) e.preventDefault(); });      // ours (v38 fix): a held press is a drag, not a menu
        c.addEventListener('pointerdown', e => { if (e.button !== 0) return; D.p = p; D.el = c; D.sx = e.clientX; D.sy = e.clientY;
          D.t0 = Date.now(); D.touch = e.pointerType === 'touch'; D.scroll = false; D.ly = e.clientY;   // ours (v38 fix)
          const r = c.getBoundingClientRect(); D.ox = e.clientX - r.left; D.oy = e.clientY - r.top; D.on = false; D.pk = !!e.target.closest('.pk');
          try { c.setPointerCapture(e.pointerId); } catch (_) {} e.preventDefault(); });
        el.append(c);
      });
      m.append(el);
    }
    // the month most of the days shown are in: "December 2026", as hers
    const best = Object.keys(counts).sort((a, b) => counts[b] - counts[a])[0] | 0;
    $('mtitle').textContent = new Date(Math.floor(best / 12), best % 12, 1).toLocaleString('en-US', {month:'long', year:'numeric'});
  }
  // the page's own drag (pointer events, as the queue's grid: never the browser's drag, which froze on the grid)
  const D = {p: null};
  function dayUnder(x, y){ if (D.lift) D.lift.style.display = 'none'; const t = document.elementFromPoint(x, y); if (D.lift) D.lift.style.display = ''; return t && t.closest ? t.closest('.day') : null; }
  function overDay(d){ document.querySelectorAll('.day.over').forEach(x => { if (x !== d) x.classList.remove('over'); }); if (d) d.classList.add('over'); }
  const HOLD_MS = 300;      // ours (v38 fix): on a touch screen, a press held this long before moving drags; a quicker vertical swipe scrolls
  document.addEventListener('pointermove', e => { if (!D.p || D.p.stage === 'posted') return;
    if (D.scroll) { window.scrollBy(0, D.ly - e.clientY); D.ly = e.clientY; return; }      // ours (v38 fix)
    if (!D.on) { if (Math.hypot(e.clientX - D.sx, e.clientY - D.sy) < 6) return;
      if (D.touch && Date.now() - D.t0 < HOLD_MS && Math.abs(e.clientY - D.sy) > Math.abs(e.clientX - D.sx)) {   // ours (v38 fix)
        D.scroll = true; window.scrollBy(0, D.ly - e.clientY); D.ly = e.clientY; return; }                      // ours (v38 fix)
      D.on = true; const r = D.el.getBoundingClientRect();
      D.lift = D.el.cloneNode(true); D.lift.style.cssText = `position:fixed;left:0;top:0;width:${r.width}px;z-index:9999;pointer-events:none;box-shadow:0 18px 40px rgba(0,0,0,.25)`;
      document.body.appendChild(D.lift); D.el.style.opacity = '.3'; }
    D.lift.style.left = (e.clientX - D.ox) + 'px'; D.lift.style.top = (e.clientY - D.oy) + 'px'; overDay(dayUnder(e.clientX, e.clientY)); });
  document.addEventListener('pointerup', async e => { const p = D.p; if (!p) return; const was = D.on, pk = D.pk, el = D.el; D.p = null;
    D.on = false; D.dropAt = was ? Date.now() : 0;      // round 2: the click a drop makes on an empty day opens nothing
    if (D.scroll) { D.scroll = false; return; }      // ours (v38 fix): a swipe that scrolled the page opens nothing
    if (D.lift) { D.lift.remove(); D.lift = null; } if (el) el.style.opacity = ''; overDay(null);
    if (!was) {
      if (pk && (p.stage === 'ready' || p.stage === 'posted')) { D.pkAt = Date.now(); await togglePosted(p); return; }
      if (p.stage === 'idea' && el) { el.classList.add('making'); const st = el.querySelector('.st'); if (st) st.innerHTML = `<span class="mkspin" aria-hidden="true"></span>${esc(W.making_one)}`; }
      location.href = p.open; return; }
    const d = dayUnder(e.clientX, e.clientY);
    if (!d || d.dataset.k === p.date) return;
    p.date = d.dataset.k; drawAll();
    const j = await send({action: 'move', id: p.id, day: d.dataset.k}); if (j) toast(fmt(W.moved, {day: DAYNAME(d.dataset.k)})); refresh(true); });
  document.addEventListener('pointercancel', () => { if (D.lift) D.lift.remove(); D.lift = null; if (D.el) D.el.style.opacity = ''; D.p = null; D.scroll = false; overDay(null); });
  // v41: Take it off my calendar (the three dots), with Undo for a few seconds. Nothing made is touched.
  const OFF = {more: 'More', open: 'Open it', off: 'Take it off my calendar', posted: 'This one is marked posted. Take the ✓ off first.',
               gone: 'Taken off your calendar. It’s still in your post kit.', gone_idea: 'Taken off your calendar. The idea is back with your ideas.',
               undo: 'Undo', back: 'Back on your calendar.'};
  let OFFM = null, OFFT = null;
  function offClose(){ if (OFFM) { OFFM.remove(); OFFM = null; } document.querySelectorAll('.post .dt[aria-expanded=true]').forEach(b => b.setAttribute('aria-expanded', 'false')); heldLater(); }
  function offToast(said, undo){
    const old = document.querySelector('.offtoast'); if (old) old.remove(); clearTimeout(OFFT);
    const t = document.createElement('div'); t.className = 'offtoast'; t.setAttribute('role', 'status');
    t.innerHTML = `<span>${esc(said)}</span>` + (undo ? `<button type="button">${esc(OFF.undo)}</button>` : '');
    document.body.appendChild(t);
    if (undo) t.querySelector('button').onclick = () => { t.remove(); clearTimeout(OFFT); undo(); };
    OFFT = setTimeout(() => t.remove(), 7000);
  }
  function offMenu(btn, p){
    offClose();
    const posted = p.stage === 'posted';
    const m = document.createElement('div'); m.className = 'offmenu'; m.setAttribute('role', 'menu');
    m.innerHTML = `<button type="button" role="menuitem" data-a="open">${esc(OFF.open)}</button>`
      + (posted ? `<button type="button" role="menuitem" disabled>${esc(OFF.off)}</button><div class="why">${esc(OFF.posted)}</div>`
                : `<button type="button" role="menuitem" class="rm" data-a="off">${esc(OFF.off)}</button>`);
    document.body.appendChild(m); OFFM = m;
    const r = btn.getBoundingClientRect(), vw = document.documentElement.clientWidth;
    m.style.left = (Math.max(8, Math.min(r.left, vw - m.offsetWidth - 8)) + window.scrollX) + 'px';
    m.style.top = (r.bottom + 4 + window.scrollY) + 'px';
    btn.setAttribute('aria-expanded', 'true');
    m.querySelector('[data-a=open]').onclick = () => { offClose(); location.href = p.open; };
    const o = m.querySelector('[data-a=off]'); if (o) o.onclick = () => { offClose(); takeOff(p); };
    m.querySelector('button').focus();
  }
  async function takeOff(p){
    const day = p.date, wasIdea = p.stage === 'idea';
    const j = await send({action: 'off', id: p.id}); if (!j) return;
    C.posts = C.posts.filter(x => x.id !== p.id); drawAll(); refresh(true);
    offToast(wasIdea ? OFF.gone_idea : OFF.gone, async () => {
      const k = await send({action: 'back', id: p.id, day}); if (!k) return;
      await refresh(true); toast(OFF.back); });
  }
  document.addEventListener('click', e => { if (OFFM && !OFFM.contains(e.target) && !e.target.closest('.dt')) offClose(); });
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && OFFM) offClose(); });
  window.addEventListener('resize', offClose);
  async function togglePosted(p){
    if (p.stage !== 'ready' && p.stage !== 'posted') return;
    const on = p.stage !== 'posted'; const j = await send({action: on ? 'posted' : 'unposted', id: p.id});
    if (j) { mark(j.cal); C = Object.assign(j.cal, {first: C.first, days: C.days, month: C.month, waiting: C.waiting}); const q = C.posts.find(x => x.id === p.id); if (q && on) q.pop = true; drawAll(); refresh(true); if (on) toast(W.posted_toast); }
  }
  // her grid: the plan as the feed, newest top left; hazy ideas faded, drafts a little faded, posted with a check; no stories
  function drawGrid(){
    const g = $('igg'); if (!g) return;
    const list = C.posts.filter(p => p.group !== 'stories').sort((a, b) => a.date < b.date ? 1 : -1);
    g.innerHTML = list.map(p => `<div class="tile s-${esc(p.stage)}" data-id="${esc(p.id)}" style="${p.thumb && !p.film ? `background-image:url('${esc(p.thumb)}')` : ''}">${p.film || !p.thumb ? '<div class="fi"></div>' : ''}<div class="lb"><b>${esc(p.title)}</b>${esc(DAYNAME(p.date).split(',').slice(1).join(',').trim())} · ${esc(p.words)}</div></div>`).join('')
      + (C.feed || []).slice(0, 3).map(t => `<div class="tile old" style="background-image:url('${esc(t)}')"></div>`).join('')
      + '<div class="tile old"></div>'.repeat(Math.max(0, 3 - (C.feed || []).length));
    g.querySelectorAll('.tile[data-id]').forEach(el => el.onclick = () => { const p = C.posts.find(x => x.id === el.dataset.id); if (p) location.href = p.open; });
  }
  const HAND_D = {};      // round 18: a drafts line copied by hand keeps the plain words, not "Copied"
  function making(){
    const el = $('making'); if (!el) return;
    const ls = C.making || [];
    el.innerHTML = ls.map(x => x.state === 'making'
      ? `<div class="making-line"><span class="mkspin" aria-hidden="true"></span><span>${esc(fmt(W.making_line, {done: x.done, total: x.total}))}</span></div>`
      : `<div class="making-line quiet"><span${x.state === 'copied' && !HAND_D[x.kit] ? ' class="said"' : ''}>${esc(x.state === 'copied' && !HAND_D[x.kit] ? W.copied_drafts : W.stalled_line)}</span><div class="copyline"><code>${esc(fmt(W.copy_line, {short: String(x.shoot)}))}</code><button class="btn" type="button" data-again="${esc(x.kit)}">${esc(W.copy)}</button></div></div>`).join('');
    el.querySelectorAll('[data-again]').forEach(b => b.onclick = async () => {
      const line = b.previousElementSibling.textContent, ok = await copyText(line);
      HAND_D[b.dataset.again] = !ok;
      if (ok) b.textContent = W.copied; else byHand($('making'), null, line);   // ours (v38 fix): by hand, under the lines, and still asked
      await send({action: 'asked', what: 'drafts', kit: b.dataset.again}); refresh(true); });
  }
  function nudge(){
    const n = $('nudge'), x = C.nudge;
    if (!x) { n.classList.remove('show'); return; }
    n.innerHTML = `<span><b>${esc(x.title)}</b> ${esc(x.rest)}</span><button type="button" id="nGo">${esc(W.make_now)}</button>`;
    n.classList.add('show'); $('nGo').onclick = () => { location.href = x.open; };
  }
  // ---- Dec 3, one set of dates (her approved mock-up, flow fixes Dec 3) ----
  // "Did you post it?": a post whose day went by and that isn't marked posted. Yes, posted marks it posted; Move it
  // opens a day picker (or they drag it to a day on the calendar). Never "It was down for...".
  const MOVE0 = JSON.parse(document.getElementById('cal-move').textContent || 'null');
  let MOVING = MOVE0;
  const SHORTDAY = k => pday(k).toLocaleDateString('en-US', {weekday:'short', month:'short', day:'numeric'});
  function didyou(){
    // round 35 (Nicole, Dec 7): not on the calendar any more; every one waiting, on Your grid under How your grid looks
    const el = $('dyw'); if (!el) return;
    const ls = C.ask || [];
    el.hidden = !ls.length;
    el.innerHTML = (ls.length ? `<h3>${esc(W.dy_h)}</h3><p class="dys">${esc(W.dy_s)}</p>` : '') + ls.map(a => `<div class="didyou" data-id="${esc(a.id)}">${a.thumb ? `<img src="${esc(a.thumb)}" alt="">` : ''}<span class="q"><b>${esc(a.q)}</b><small>${esc(fmt(W.set_for, {day: SHORTDAY(a.when)}))}</small></span>`
      + `<button class="yes" type="button" data-yes>${esc(W.yes_posted)}</button><button type="button" data-mv>${esc(W.move_it)}</button>`
      + `<div class="mv"${MOVING === a.id ? '' : ' hidden'}><label>${esc(W.move_pick)} <input type="date" min="${esc(C.today)}" value="${esc(C.today)}"></label><button type="button" data-go>${esc(W.move_go)}</button><span>${esc(W.move_drag)}</span></div></div>`).join('');
    el.querySelectorAll('.didyou').forEach(b => {
      const id = b.dataset.id;
      b.querySelector('[data-yes]').onclick = async () => { const j = await send({action: 'posted', id}); if (j) { C = Object.assign(j.cal, {first: C.first, days: C.days, month: C.month}); drawAll(); refresh(true); toast(W.posted_toast); } };
      b.querySelector('[data-mv]').onclick = () => { MOVING = MOVING === id ? null : id; didyou(); };
      b.querySelector('[data-go]').onclick = async () => { const d = b.querySelector('input').value; if (!d) return;
        const j = await send({action: 'move', id, day: d}); if (j) { MOVING = null; toast(fmt(W.moved, {day: DAYNAME(d)})); refresh(true); } };
    });
    if (MOVE0 && MOVING === MOVE0 && !didyou.scrolled) { didyou.scrolled = true; const x = el.querySelector('.mv:not([hidden])'); if (x) x.scrollIntoView({block: 'center'}); }
  }
  // how often they post: a button on the calendar (Nicole, Dec 3: not "tell the Assistant"); it spaces new posts
  function often(){
    const el = $('often'), box = $('oftenbox'); if (!el) return;
    const o = C.often || {};
    el.innerHTML = (o.words ? esc(fmt(W.often, {words: o.words})) : esc(W.often_none)) + ` <u role="button" tabindex="0" id="oftenGo">${esc(o.words ? W.change : W.choose)}</u>`;
    const go = $('oftenGo'); go.onclick = () => { box.hidden = !box.hidden; };
    go.onkeydown = e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); go.click(); } };
    box.innerHTML = (o.choices || []).map(c => `<button type="button" data-v="${esc(c.v)}" class="${Number(c.v) === o.per_week ? 'on' : ''}">${esc(c.label)}</button>`).join('');
    box.querySelectorAll('button').forEach(b => b.onclick = async () => {
      const j = await send({action: 'often', how: b.dataset.v}); if (j) { box.hidden = true; C = Object.assign(j.cal, {first: C.first, days: C.days, month: C.month}); drawAll(); toast(fmt(W.often_saved, {words: C.often.words || ''})); } });
  }
  function drawAll(){ drawCal(); drawGrid(); making(); nudge(); didyou(); often();
    const ce = $('cempty'), ga = $('gaway'); ce.hidden = C.posts.length > 0 && !C.away; ce.textContent = C.away || W.empty; if (ga) { ga.hidden = !C.away; ga.textContent = C.away || ''; }   // ours (v39 fix): a drive that isn't plugged in is said, never "nothing"
    // v42 (Nicole, Dec 15): nothing on the calendar yet (and no drive away): the calendar's and the grid's how-to in
    // place of the one line; they go once a post is on the calendar
    // v42 round 2: also the first time each is opened with posts in it, until Got it or a later visit (first_time.py)
    const fresh = !C.posts.length && !C.away;
    const sync = window.FTSYNC || (() => false);
    const calOn = sync($('ftCal'), fresh), gridOn = sync($('ftGrid'), fresh);
    if (calOn && fresh) ce.hidden = true;
    document.querySelectorAll('.gph .glede, #lastread').forEach(x => x.hidden = gridOn);
    if (typeof window.GRIDV_DRAW === 'function') window.GRIDV_DRAW(); }
  // Calendar | Grid: one page, two views (the Grid view is the old posting queue page's place: /calendar?view=grid)
  function showView(v){
    document.querySelectorAll('.tabs button').forEach(x => x.classList.toggle('on', x.dataset.v === v));
    $('cal').hidden = v !== 'cal'; $('gp').hidden = v !== 'grid'; document.body.classList.toggle('gridv', v === 'grid');
    const u = new URL(location.href); if (v === 'grid') u.searchParams.set('view', 'grid'); else u.searchParams.delete('view'); history.replaceState(null, '', u);
    if (typeof window.GRIDV_DRAW === 'function') window.GRIDV_DRAW();
  }
  document.querySelectorAll('.tabs button').forEach(b => b.onclick = () => showView(b.dataset.v));
  // ---- Dec 3, round 2: Add a post on an empty day (her approved mock-up add-day.html) ----
  // The day tapped gets a coral outline and "+ Add a post"; a centred pop-up: + New single post and + New post kit
  // (the day is noted first, POST /ideas {action: "day"}, so what they make lands on it), then "Or pick one of your
  // ideas (N waiting)": a search and a scrolling list grouped by shoot (the calendar's own "Ideas waiting"), each
  // with "Put it on <day>" (POST /ideas {action: "add", day}). Drawn as text, the list a few hundred rows at most.
  let ADD = null;
  const MDY = k => pday(k).toLocaleDateString('en-US', {month:'short', day:'numeric'});
  function openAdd(k){
    ADD = {k, open: false, mopen: false, q: '', made: null};
    // round 4: "Posts you've made": every made post with no calendar day, asked of the server once per pop-up
    fetch('/made-posts', {cache: 'no-store'}).then(r => r.ok ? r.json() : null).catch(() => null).then(j => {
      if (!ADD || ADD.k !== k) return; ADD.made = (j && j.posts) || []; drawAdd(); });
    document.querySelectorAll('.day.pick').forEach(d => { d.classList.remove('pick'); const p = d.querySelector('.plus'); if (p) p.textContent = '+'; });
    const cell = document.querySelector(`.day[data-k="${k}"]`);
    if (cell) { cell.classList.add('pick'); const p = cell.querySelector('.plus'); if (p) p.textContent = W.add_a_post; }
    drawAdd(); $('addwrap').hidden = false; const x = $('addbox').querySelector('.ax'); if (x) x.focus();
  }
  function closeAdd(){
    ADD = null; $('addwrap').hidden = true;
    document.querySelectorAll('.day.pick').forEach(d => { d.classList.remove('pick'); const p = d.querySelector('.plus'); if (p) p.textContent = '+'; });
  }
  function addRows(){
    const q = (ADD.q || '').trim().toLowerCase(), left = C.waiting || [];
    const hit = d => !q || (d.title + ' ' + d.shoot + ' ' + (d.kindname || '')).toLowerCase().includes(q);
    const groups = new Map();
    left.filter(hit).forEach(d => { if (!groups.has(d.shoot)) groups.set(d.shoot, []); groups.get(d.shoot).push(d); });
    if (!left.length) return `<li class="none">${esc(W.add_none)}</li>`;
    if (!groups.size) return `<li class="none">${esc(W.add_nofind)}</li>`;
    let out = '';
    groups.forEach((ls, shoot) => { out += `<li class="grp">${esc(shoot)}</li>` + ls.map(d => {
      const ph = (d.film || !d.thumb) ? '<i class="ap fi">🎥</i>' : `<i class="ap"><img src="${esc(d.thumb)}" alt="" loading="lazy"></i>`;
      return `<li>${ph}<span class="at"><em>${esc(d.kindname || d.short)}</em><b>${esc(d.title)}</b></span><button type="button" data-add="${esc(d.id)}" data-kit="${esc(d.kit)}">${esc(fmt(W.add_put, {day: MDY(ADD.k)}))}</button></li>`; }).join(''); });
    return out;
  }
  function drawAdd(){
    if (!ADD) return;
    const n = (C.waiting || []).length, box = $('addbox');
    box.innerHTML = `<div class="addh"><h3 id="addH">${esc(W.add_h)}<span>${esc(SHORTDAY(ADD.k))}</span></h3><button type="button" class="ax" aria-label="${esc(W.add_close)}">×</button></div>`
      + `<div class="arow"><button type="button" class="dark" data-new="single">${esc(W.add_single)}</button><button type="button" class="ghost" data-new="kit">${esc(W.add_kit)}</button></div>`
      + `<p class="addsay" id="addSay" role="status"></p>`
      + `<button type="button" class="dd" id="dd2" aria-expanded="${ADD.mopen}"><span>${esc(W.add_made)} <small>${ADD.made ? esc(fmt(W.add_waiting, {n: ADD.made.length})) : ''}</small></span><b>${ADD.mopen ? '▴' : '▾'}</b></button>`
      + `<div class="ddp" id="ddp2"${ADD.mopen ? '' : ' hidden'}><ul class="alist" id="mlist">${ADD.mopen ? madeRows() : ''}</ul></div>`
      + `<button type="button" class="dd" id="dd" aria-expanded="${ADD.open}"><span>${esc(W.add_pick)} <small>${esc(fmt(W.add_waiting, {n}))}</small></span><b>${ADD.open ? '▴' : '▾'}</b></button>`
      + `<div class="ddp" id="ddp"${ADD.open ? '' : ' hidden'}><input type="search" id="addQ" placeholder="${esc(W.add_search)}" value="${esc(ADD.q)}"><ul class="alist" id="alist">${ADD.open ? addRows() : ''}</ul></div>`;
    box.querySelector('.ax').onclick = closeAdd;
    $('dd').onclick = () => { ADD.open = !ADD.open; drawAdd(); if (ADD.open) $('addQ').focus(); };
    $('dd2').onclick = () => { ADD.mopen = !ADD.mopen; drawAdd(); };
    const qi = $('addQ'); if (qi) qi.oninput = () => { ADD.q = qi.value; $('alist').innerHTML = addRows(); wireRows(); };
    box.querySelectorAll('[data-new]').forEach(b => b.onclick = async () => {
      if (!live) return;
      if (typeof window.open_new_kit_box !== 'function') { $('addSay').textContent = W.didnt; return; }
      const j = await send({action: 'day', day: ADD.k, what: b.dataset.new}); if (!j) return;
      // closed without making anything: the day is forgotten, so nothing made later lands on it by surprise
      // (a box closed while it is still making the kit or post keeps the day: that one claims it when it's done)
      const mode = b.dataset.new; closeAdd(); window.open_new_kit_box({mode, onClose: () => {
        const mk = document.getElementById('nkbMaking'); if (!(mk && !mk.hidden)) send({action: 'day', what: 'clear'}); refresh(true); }});
    });
    wireRows();
  }
  // round 4: "Posts you've made" rows: photo, kind, title, "<shoot> · <stage>", Put it on <day> (POST /ideas put, that day)
  function madeRows(){
    const ls = ADD.made || [];
    if (!ls.length) return `<li class="none">${esc(ADD.made ? W.add_made_none : '…')}</li>`;
    return ls.map((d, i) => {
      const ph = d.thumb ? `<i class="ap"><img src="${esc(d.thumb)}" alt="" loading="lazy"></i>` : '<i class="ap fi"></i>';
      const stg = d.stage === 'ready' ? W.s_ready : W.s_draft;
      return `<li>${ph}<span class="at"><em>${esc(d.kindname)}</em><b>${esc(d.title)}</b><small>${esc(fmt(W.add_stage, {shoot: d.shoot, stage: stg}))}</small></span><button type="button" data-made="${i}">${esc(fmt(W.add_put, {day: MDY(ADD.k)}))}</button></li>`; }).join('');
  }
  function wireRows(){
    $('addbox').querySelectorAll('[data-made]').forEach(b => b.onclick = async () => {
      const d = (ADD.made || [])[+b.dataset.made]; if (!d) return;
      b.disabled = true; const day = ADD.k;
      const body = {action: 'put', kit: d.kit, day};
      if (d.reel) body.reel = d.reel; else if (d.design) { body.design = d.design; body.what = d.what; } else if (d.talk) body.talk = d.talk;
      const j = await send(body);
      if (j) { closeAdd(); toast(fmt(W.add_put_toast, {day: SHORTDAY(day)})); refresh(true); } else b.disabled = false; });
    $('addbox').querySelectorAll('[data-add]').forEach(b => b.onclick = async () => {
      b.disabled = true; const day = ADD.k;
      const j = await send({action: 'add', kit: b.dataset.kit, id: b.dataset.add, day});
      if (j) { closeAdd(); toast(fmt(W.add_put_toast, {day: SHORTDAY(day)})); refresh(true); } else b.disabled = false; });
  }
  $('addwrap').onclick = e => { if (e.target.id === 'addwrap') closeAdd(); };
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && ADD) closeAdd(); });
  // what the Grid view's script shares with this one
  window.CAL = {get C(){ return C; }, set C(j){ C = j; }, W, send, refresh, toast, copyText, byHand, esc, fmt, pday, drawAll, live};
  $('cEarlier').onclick = () => { MONTH = stepMonth(MONTH || C.month, -1); refresh(true); };   // round 32: a month at a time
  $('cLater').onclick = () => { MONTH = stepMonth(MONTH || C.month, 1); refresh(true); };
  $('cThis').onclick = () => { MONTH = null; refresh(true); };
  // right after Put them on my calendar: her line over the calendar. Round 10 (Nicole, Dec 3): no "Make drafts now"
  // offer any more: the picked ideas wait on the calendar as Idea, and a tap on one makes its finished draft.
  const placed = parseInt(Q.get('placed') || '0', 10), pk = Q.get('kit');
  if (placed > 0 && pk) {
    if (Q.get('said')) $('calsay').textContent = Q.get('said');
    const u = new URL(location.href); ['placed', 'kit', 'said', 'just'].forEach(k => u.searchParams.delete(k)); history.replaceState(null, '', u);
  }
  // ours (v40 fix): "just" never stays in the address, whatever else the link carried: after Got it (or a reload) nothing lights up again
  if (Q.has('just')) { const u2 = new URL(location.href); u2.searchParams.delete('just'); history.replaceState(null, '', u2); }

  drawAll();
  // v40: Just added, a line over the month naming what was put on it (Nicole: "if they added multiples, it would have that there as well")
  (function(){
    const just = C.posts.filter(p => JUST.has(p.id)).sort((a, b) => a.date.localeCompare(b.date));
    if (!just.length) return;
    const one = p => '<b>' + esc(p.title) + '</b> (' + esc(DAYSHORT(p.date)) + ')';
    let words;
    // ours (v40 fix): put in by a function, so a title with "$&" or "$'" in it is shown as written (replace() reads those as patterns)
    if (just.length === 1) words = JA_ONE.replace('{post}', () => one(just[0]));
    else if (just.length <= 3) words = JA_FEW.replace('{posts}', () => just.slice(0, -1).map(one).join(', ') + ' and ' + one(just[just.length - 1]));
    else words = JA_MANY.replace('{n}', () => just.length);
    const line = document.createElement('div'); line.className = 'ja-line';
    line.innerHTML = '<span>' + words + '</span><button class="x" type="button">' + esc(JA_GOT) + '</button>';
    $('calview').prepend(line);
    line.querySelector('.x').onclick = () => { JUST = new Set(); line.remove(); drawAll(); };
    const first = document.querySelector('.post.ja'); if (first) first.scrollIntoView({block: 'center', behavior: 'smooth'});
    setTimeout(() => { JPULSE = false; }, 2600);
  })();
  if (live) setInterval(() => { if (!document.hidden) refresh(false); }, 3000);
})();
"""


PUTDAY_JS = r"""
(function(){
  // Round 4 (Nicole, Dec 3, her approved mock-up finish.html): "Put it on your calendar?". Nothing goes on the calendar
  // by itself: when a post is done (slides or stories saved, a reel or talking reel made, a single post finished) or a
  // post kit's Put it on my calendar is pressed, this centred pop-up asks which day, on a two-week mini calendar from
  // the coming week. Days with a post show its photo, faded; free days a grey +; the first free day (or the day the
  // post was started for from the calendar) starts selected. Any page of the Assistant's carries it with
  // <script src="/put-day.js"></script> and calls
  //   window.putOnCalendar({kit, reel | what: 'carousel' | design + what: 'design'|'stories' | talk, done: 'carousel'|'reel'|..., onDone})
  // A post already on the calendar is never asked about (onDone({already: true})).
  if (window.putOnCalendar) return;
  const W = {ok_saved: '✓ Your {what} is saved', ok_made: '✓ Your {what} is made',
    h: 'Put it on your <span>calendar?</span>', sub: 'Pick the day you want it to go out. Days with a photo already have a post.',
    dows: ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'], later: 'Show later weeks', go: 'Put it on {day}', go_none: 'Put it on my calendar',
    not_now: 'Not now', note: 'Not now keeps it in your post kit. You can put it on your calendar anytime.',
    note_single: 'Not now keeps it in your single posts. You can put it on your calendar anytime.',   // v42: from the Single posts page
    on: 'On your calendar {day}.', didnt: "That didn't save. Try again in a moment.", busy: 'Putting it on…', none_free: 'Every day here has a post. Show later weeks to see more.'};
  const CSS = `
.pdwrap{position:fixed;inset:0;background:rgba(22,22,26,.45);display:grid;place-items:center;padding:16px;z-index:2147483000}
.pdwrap[hidden]{display:none}
.pdbox{background:#F5F3EF;width:min(520px,100%);max-height:calc(100vh - 40px);overflow:auto;padding:26px;font:15px/1.45 "Helvetica Neue",Helvetica,Arial,sans-serif;color:#16161A;box-sizing:border-box;text-align:left}
.pdbox *{box-sizing:border-box}
.pdok{margin:0 0 8px;font-size:13px;font-weight:700;color:#2F7D4F}
.pdbox h3{margin:0 0 6px;font:700 26px/1.1 "Helvetica Neue",Helvetica,Arial,sans-serif;letter-spacing:-.01em;color:#16161A}.pdbox h3 span{color:#D9603A}
.pdsub{margin:0 0 14px;color:#55545A;font-size:14px}
.pdhead,.pdgrid{display:grid;grid-template-columns:repeat(7,1fr);gap:4px}
.pdhead span{font:700 10.5px/1 "Helvetica Neue",Helvetica,Arial,sans-serif;letter-spacing:.05em;text-transform:uppercase;color:#55545A;padding:0 0 6px 2px}
.pdgrid+.pdgrid{margin-top:4px}
.mc{position:relative;aspect-ratio:3/4;background:#fff;border:1px solid #E4DFD6;padding:0;overflow:hidden;font:inherit;border-radius:0;margin:0;display:block;width:100%}
.mc span{position:absolute;left:4px;top:3px;font-size:11px;font-weight:700;color:#16161A;z-index:2;text-shadow:0 0 3px #fff}
.mc.taken img{width:100%;height:100%;object-fit:cover;opacity:.55;display:block}
.mc.taken.np{background:repeating-linear-gradient(135deg,#EFEBE5 0 8px,#F5F2ED 8px 16px)}
.mc.past{background:#F7F6F3;opacity:.6}
.mc.free{cursor:pointer}.mc.free b{position:absolute;inset:0;display:grid;place-items:center;color:#9C968D;font-size:18px;font-weight:400}
.mc.free:hover{border-color:#16161A}
.mc.free.on{border:2px solid #D9603A;background:#FBF3EF}.mc.free.on b{color:#D9603A;font-weight:700}
.pdlater{display:inline-block;margin:10px 0 0;font:700 13px "Helvetica Neue",Helvetica,Arial,sans-serif;color:#16161A;background:none;border:0;padding:0;text-decoration:underline;cursor:pointer}
.pdfoot{display:flex;align-items:center;gap:14px;margin-top:18px;flex-wrap:wrap}
.pdfoot .go{background:#D9603A;color:#fff;border:0;padding:12px 20px;font:700 15px "Helvetica Neue",Helvetica,Arial,sans-serif;cursor:pointer;border-radius:0}
.pdfoot .go[disabled]{opacity:.6;cursor:default}
.pdfoot .nn{background:none;border:0;padding:0;font:700 14px "Helvetica Neue",Helvetica,Arial,sans-serif;text-decoration:underline;cursor:pointer;color:#16161A}
.pdnote{margin:10px 0 0;font-size:12.5px;color:#55545A}
.pdsay{margin:8px 0 0;font-size:13px;color:#B23A1E}
.pdtoast{position:fixed;left:50%;bottom:28px;transform:translateX(-50%);background:#16161A;color:#fff;font:600 14px "Helvetica Neue",Helvetica,Arial,sans-serif;padding:10px 16px;z-index:2147483001}`;
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const fmt = (s, o) => String(s).replace(/\{(\w+)\}/g, (m, k) => (k in o ? o[k] : m));
  let wrap = null, S = null;
  function ensure(){
    if (wrap) return;
    const st = document.createElement('style'); st.textContent = CSS; document.head.appendChild(st);
    wrap = document.createElement('div'); wrap.className = 'pdwrap'; wrap.hidden = true;
    wrap.innerHTML = '<div class="pdbox" role="dialog" aria-modal="true" aria-labelledby="pdH"></div>';
    document.body.appendChild(wrap);
    wrap.addEventListener('click', e => { if (e.target === wrap) finish(null); });
    document.addEventListener('keydown', e => { if (e.key === 'Escape' && S) finish(null); });
  }
  function toast(t){ const d = document.createElement('div'); d.className = 'pdtoast'; d.textContent = t; document.body.appendChild(d); setTimeout(() => d.remove(), 2600); }
  function query(o){
    const q = new URLSearchParams({kit: o.kit});
    ['reel', 'what', 'design', 'talk'].forEach(k => { if (o[k]) q.set(k, o[k]); });
    return q;
  }
  async function load(o, weeks){
    const q = query(o); q.set('weeks', String(weeks || 2));
    const r = await fetch('/put-day-state?' + q.toString(), {cache: 'no-store'});
    if (!r.ok) throw new Error('state');
    return r.json();
  }
  function draw(){
    const box = wrap.querySelector('.pdbox'), d = S.st, days = d.days || [];
    const pick = days.find(x => x.k === S.pick);
    const ok = S.o.done ? `<p class="pdok">${esc(fmt(/reel/.test(S.o.done) ? W.ok_made : W.ok_saved, {what: S.o.done}))}</p>` : '';
    let rows = '';
    for (let i = 0; i < days.length; i += 7) rows += '<div class="pdgrid">' + days.slice(i, i + 7).map(x => {
      if (x.taken) return `<div class="mc taken${x.thumb ? '' : ' np'}"><span>${esc(x.label)}</span>${x.thumb ? `<img src="${esc(x.thumb)}" alt="" title="${esc(x.taken)}">` : ''}</div>`;
      if (x.past) return `<div class="mc past"><span>${esc(x.label)}</span></div>`;
      return `<button type="button" class="mc free${x.k === S.pick ? ' on' : ''}" data-k="${esc(x.k)}" aria-pressed="${x.k === S.pick}" aria-label="${esc(x.long)}"><span>${esc(x.label)}</span><b>+</b></button>`;
    }).join('') + '</div>';
    box.innerHTML = ok + `<h3 id="pdH">${W.h}</h3><p class="pdsub">${esc(W.sub)}</p>`
      + `<div class="pdhead">${W.dows.map(w => `<span>${w}</span>`).join('')}</div>${rows}`
      + `<button type="button" class="pdlater" id="pdLater">${esc(W.later)}</button>`
      + (pick ? '' : `<p class="pdnote">${esc(W.none_free)}</p>`)
      + `<div class="pdfoot"><button type="button" class="go" id="pdGo"${pick ? '' : ' disabled'}>${esc(pick ? fmt(W.go, {day: pick.long}) : W.go_none)}</button><button type="button" class="nn" id="pdNo">${esc(W.not_now)}</button></div>`
      + `<p class="pdnote">${esc(S.o.single ? W.note_single : W.note)}</p><p class="pdsay" id="pdSay" role="status"></p>`;
    box.querySelectorAll('.mc.free').forEach(b => b.onclick = () => { S.pick = b.dataset.k; draw(); const g = document.getElementById('pdGo'); if (g) g.focus(); });
    document.getElementById('pdNo').onclick = () => finish(null);
    document.getElementById('pdLater').onclick = async () => { try { const st = await load(S.o, (S.st.weeks || 2) + 2); if (st && !st.already) { S.st = st; if (!S.pick) S.pick = st.pick; draw(); } } catch (e) {} };
    document.getElementById('pdGo').onclick = put;
  }
  async function put(){
    const g = document.getElementById('pdGo'); if (!S || !S.pick || g.disabled) return;
    const day = S.pick, long = ((S.st.days || []).find(x => x.k === day) || {}).long || day;
    g.disabled = true; g.textContent = W.busy;
    const body = {action: 'put', kit: S.o.kit, day};
    ['reel', 'what', 'design', 'talk'].forEach(k => { if (S.o[k]) body[k] = S.o[k]; });
    try {
      const r = await fetch('/ideas', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
      const j = await r.json();
      if (!j || !j.ok) throw new Error((j && j.words) || '');
      toast(fmt(W.on, {day: long})); finish({day, long, post: j});
    } catch (e) { g.disabled = false; g.textContent = fmt(W.go, {day: long}); document.getElementById('pdSay').textContent = (e && e.message) || W.didnt; }
  }
  function finish(res){
    const o = S && S.o; S = null; if (wrap) wrap.hidden = true;
    if (o && typeof o.onDone === 'function') { try { o.onDone(res); } catch (e) {} }
  }
  window.putOnCalendar = async function(o){
    if (!o || !o.kit || !location.protocol.startsWith('http')) return false;
    ensure();
    let st;
    try { st = await load(o, 2); } catch (e) { if (typeof o.onDone === 'function') o.onDone(null); return false; }
    if (!st || st.already) { if (typeof o.onDone === 'function') o.onDone({already: true}); return false; }
    S = {o, st, pick: st.pick};
    draw(); wrap.hidden = false;
    const g = document.getElementById('pdGo'); if (g && !g.disabled) g.focus();
    return true;
  };
})();
"""


def putday_tag():
    """round 4: the "Put it on your calendar?" pop-up's script, inline (the designer's page allows inline scripts only,
    so every page carries it the same way). Also served alone at /put-day.js."""
    return "<script>" + PUTDAY_JS.replace("</script", "<\\/script") + "</script>"


GRIDV_JS = r"""
(function(){
  // "Your grid" (Nicole, Dec 3, her approved mock-up grid.html): the calendar's Grid button. The feed as Instagram will
  // show it, newest first: every post still to come (outlined in coral, ideas faded, "Next up" on the next one), the
  // ones whose day went by, the ones marked posted since their Instagram was last read, then their real grid. Tap a
  // tile: the Selected post panel (Open it, Change the photo it shows, Set a reminder to post, Posted / Not posted).
  // Drag a tile: the posts take each other's days (the queue page's drag, for every post now). Under the panel, "How
  // your grid looks": the notes Claude saved after "Check how my grid looks".
  const K = window.CAL; if (!K) return;
  const W = K.W, esc = K.esc, fmt = K.fmt, pday = K.pday;
  const $ = id => document.getElementById(id);
  let SEL = null, OPEN = null, MORE = null, RMODE = null, CALS = null, PICKS = null, PSEQ = 0;
  const ICON = {reel: '▶', carousel: '⧉'};
  const SVG = {
    open: 'M7 17L17 7M9 7h8v8',
    photo: 'M4 7h3l2-2h6l2 2h3v12H4zM12 16a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7',
    remind: 'M6 16V11a6 6 0 0 1 12 0v5l2 2H4zM10 20a2 2 0 0 0 4 0'};
  const svg = d => `<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${d}"/></svg>`;
  const C = () => K.C;
  const STAGE = s => ({idea: W.s_draft, draft: W.s_draft, ready: W.s_ready, posted: W.s_posted}[s] || s);   // round 13: idea reads Draft
  const WK = k => pday(k).toLocaleDateString('en-US', {weekday:'short', month:'short', day:'numeric'});
  const MD = k => pday(k).toLocaleDateString('en-US', {month:'short', day:'numeric'});
  const dayOf = p => p.stage === 'posted' ? MD(p.date) : WK(p.date);
  const kindOf = p => p.group === 'carousel' ? 'carousel' : 'reel';
  const kindWord = p => p.kind === 'single' ? W.k_single1 : kindOf(p) === 'carousel' ? W.k_carousel1 : W.k_reel1;
  function list(){
    const c = C(), shown = new Set(c.grid_posted || []);
    return c.posts.filter(p => p.group !== 'stories' && (p.stage !== 'posted' || shown.has(p.id)))
      .sort((a, b) => a.date < b.date ? 1 : a.date > b.date ? -1 : (a.id < b.id ? 1 : -1));
  }
  const canMove = p => p.stage !== 'posted' && p.date >= C().today;
  function draw(){
    if ($('gp').hidden) return;
    const c = C(), ls = list();
    if (!SEL || !ls.some(p => p.id === SEL)) { SEL = c.next || (ls[0] || {}).id || null; OPEN = null; }
    // the last read, and how to read it again
    $('lastread').innerHTML = esc(c.read_at ? fmt(W.g_read, {day: c.read_at}) : W.g_unread) + ` <code>${esc(W.g_read_line)}</code> <button type="button" id="rrCopy">${esc(W.copy)}</button>`;
    $('rrCopy').onclick = () => copy($('rrCopy'), W.g_read_line);
    const fr = $('ftRead'); if (fr) fr.onclick = () => copy(fr, W.ft_grid_line);    // v42: the grid's first-time how-to
    const pr = $('prof'); pr.style.backgroundImage = c.profile ? `url('${c.profile}')` : '';
    // the tiles
    const feed = c.feed_all || [];
    let n = ls.length + Math.min(3, feed.length); while (n % 3 && n < ls.length + feed.length) n++;
    const fd = feed.slice(0, Math.max(0, n - ls.length));
    $('g3').innerHTML = ls.map(p => {
      const up = p.stage !== 'posted';
      const ph = (p.film || !p.thumb) ? '<div class="fi"></div>' : `<img src="${esc(p.thumb)}" alt="">`;
      const nx = p.id === c.next ? `<span class="nx">${esc(fmt(W.next_up, {day: WK(p.date)}))}</span>` : '';
      return `<div class="gt${up ? ' up' : ''}${p.stage === 'idea' ? ' idea' : ''}${p.id === SEL ? ' sel' : ''}" data-id="${esc(p.id)}" data-move="${canMove(p) ? '1' : ''}" role="button" tabindex="0" aria-label="${esc(p.title + ', ' + dayOf(p) + ', ' + STAGE(p.stage))}">`
        + ph + `<i>${ICON[kindOf(p)]}&#xFE0E;</i>${nx}<span class="lb">${esc(dayOf(p))} · ${esc(STAGE(p.stage))}</span></div>`;
    }).join('') + fd.map(u => `<div class="gt feed"><img src="${esc(u)}" alt=""></div>`).join('');
    $('g3').querySelectorAll('.gt[data-id]').forEach(t => wireTile(t));
    panel(); notes();      // (round 4: no "Not on your calendar yet" box: Nicole, "with lots of shoots it would overwhelm")
  }
  function select(id){ if (SEL !== id) { SEL = id; OPEN = null; MORE = null; RMODE = null; PICKS = null; } draw(); }
  // ---- the drag (pointer events, as the queue page's grid: never the browser's own drag) ----
  const D = {t: null};
  function wireTile(t){
    t.addEventListener('dragstart', e => e.preventDefault());
    t.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); select(t.dataset.id); } });
    t.addEventListener('contextmenu', e => { if (D.t) e.preventDefault(); });      // ours (v39 fix): a held press is a drag, not a menu
    t.addEventListener('pointerdown', e => { if (e.button !== 0) return; D.t = t; D.sx = e.clientX; D.sy = e.clientY; D.on = false;
      D.t0 = Date.now(); D.touch = e.pointerType === 'touch'; D.scroll = false; D.ly = e.clientY;   // ours (v39 fix)
      const r = t.getBoundingClientRect(); D.ox = e.clientX - r.left; D.oy = e.clientY - r.top; D.w = r.width; D.h = r.height;
      try { t.setPointerCapture(e.pointerId); } catch (_) {} e.preventDefault(); });
  }
  function overTile(x, y){ if (D.lift) D.lift.style.display = 'none'; const el = document.elementFromPoint(x, y); if (D.lift) D.lift.style.display = '';
    const g = el && el.closest ? el.closest('.gt[data-id]') : null; return g && g !== D.t && g.dataset.move === '1' ? g : null; }
  const HOLD_MS = 300;      // ours (v39 fix): as the calendar's posts: held this long before moving drags, a quicker vertical swipe scrolls
  document.addEventListener('pointermove', e => { if (!D.t || D.t.dataset.move !== '1') return;
    if (D.scroll) { window.scrollBy(0, D.ly - e.clientY); D.ly = e.clientY; return; }      // ours (v39 fix)
    if (!D.on) { if (Math.hypot(e.clientX - D.sx, e.clientY - D.sy) < 6) return;
      if (D.touch && Date.now() - D.t0 < HOLD_MS && Math.abs(e.clientY - D.sy) > Math.abs(e.clientX - D.sx)) {   // ours (v39 fix)
        D.scroll = true; window.scrollBy(0, D.ly - e.clientY); D.ly = e.clientY; return; }                      // ours (v39 fix)
      D.on = true;
      D.lift = D.t.cloneNode(true); D.lift.classList.add('lift'); D.lift.classList.remove('sel'); D.lift.style.width = D.w + 'px'; D.lift.style.height = D.h + 'px';
      document.body.appendChild(D.lift); D.t.classList.add('dragging'); }
    D.lift.style.left = (e.clientX - D.ox) + 'px'; D.lift.style.top = (e.clientY - D.oy) + 'px';
    const o = overTile(e.clientX, e.clientY); document.querySelectorAll('.gt.over').forEach(x => { if (x !== o) x.classList.remove('over'); }); if (o) o.classList.add('over'); });
  document.addEventListener('pointerup', async e => { const t = D.t; if (!t) return; D.t = null; const was = D.on;
    if (D.scroll) { D.scroll = false; return; }      // ours (v39 fix): a swipe that scrolled the page picks nothing
    const o = was ? overTile(e.clientX, e.clientY) : null;
    if (D.lift) { D.lift.remove(); D.lift = null; } t.classList.remove('dragging'); document.querySelectorAll('.gt.over').forEach(x => x.classList.remove('over'));
    if (!was) { select(t.dataset.id); return; }
    if (!o) return;
    const tiles = [...$('g3').querySelectorAll('.gt[data-move="1"]')], a = tiles.indexOf(t), b = tiles.indexOf(o);
    tiles.splice(a, 1); tiles.splice(b, 0, t);
    const j = await K.send({action: 'reorder', ids: tiles.map(x => x.dataset.id), moved: t.dataset.id, onto: o.dataset.id});   // Dec 4: it takes the day of the post it was dropped on
    if (j) { K.C = Object.assign(j.cal, {first: C().first, days: C().days, month: C().month}); K.drawAll(); K.toast(W.dragged); } else K.refresh(true); });
  document.addEventListener('pointercancel', () => { if (D.lift) D.lift.remove(); D.lift = null; if (D.t) D.t.classList.remove('dragging'); D.t = null; D.scroll = false; });
  // ---- the Selected post panel ----
  function panel(){
    const el = $('selp'), p = C().posts.find(x => x.id === SEL);
    if (!p) { el.innerHTML = `<h3>${esc(W.sel_h)}</h3><p class="tip">${esc(W.tip)}</p>`; return; }
    const posted = p.stage === 'posted';
    const ph = (p.film || !p.thumb) ? '<div class="fi2"></div>' : `<img src="${esc(p.thumb)}" alt="">`;
    el.innerHTML = `<h3>${esc(W.sel_h)}</h3><div class="selb">${ph}<div><span class="kd">${esc(kindWord(p))}</span><b>${esc(p.title)}</b>`
      + `<small>${esc(dayOf(p))} · ${esc(STAGE(p.stage))}</small>`
      + `<button type="button" class="tg${posted ? ' on' : ''}" role="switch" aria-checked="${posted}" id="sTg"><span class="sw2"></span><span>${esc(posted ? W.posted1 : W.not_posted)}</span></button></div></div>`
      + `<ul class="acts"><li><button type="button" id="aOpen">${svg(SVG.open)}${esc(W.open_it)}</button></li>`
      + (p.idea && p.kit ? `<li><button type="button" id="aIdeas">${svg(SVG.open)}${esc(fmt(W.see_all_shoot, {short: p.shoot}))}</button></li>` : '')
      + (posted ? '' : (noCover(p) ? '' : `<li><button type="button" id="aCover" aria-expanded="${OPEN === 'cover'}">${svg(SVG.photo)}${esc(W.change_photo)}</button><div class="exb" id="xCover"${OPEN === 'cover' ? '' : ' hidden'}></div></li>`)
      + `<li><button type="button" id="aRemind" aria-expanded="${OPEN === 'remind'}">${svg(SVG.remind)}${esc(W.set_remind)}</button><div class="exb" id="xRemind"${OPEN === 'remind' ? '' : ' hidden'}></div></li>`)
      + `</ul><p class="tip">${esc(W.tip)}</p>`;
    $('aOpen').onclick = () => { location.href = p.open; };
    if ($('aIdeas')) $('aIdeas').onclick = () => { location.href = '/shoot-ideas?kit=' + encodeURIComponent(p.kit); };     // round 13, more
    $('sTg').onclick = async () => { const on = !posted; const j = await K.send({action: on ? 'posted' : 'unposted', id: p.id});
      if (j) { K.C = Object.assign(j.cal, {first: C().first, days: C().days, month: C().month}); K.drawAll(); K.toast(on ? W.posted_toast2 : W.back_toast); } };
    if (posted) return;
    if ($('aCover')) $('aCover').onclick = () => { OPEN = OPEN === 'cover' ? null : 'cover'; panel(); };
    $('aRemind').onclick = () => { OPEN = OPEN === 'remind' ? null : 'remind'; REM = null; RMODE = OPEN === 'remind' ? (p.remind_on ? 'on' : 'ask') : null; panel(); };
    if (OPEN === 'cover' && $('xCover')) cover(p);
    if (OPEN === 'remind') remind(p);
  }
  // Change the photo it shows: the queue page's own picker (its words and its strip), for every post. A post with a
  // queue piece ready to post picks through the queue (/posting/panel, POST /posting cover), as before; any other
  // calendar post picks its idea's cover (/calendar-cover, POST /ideas cover).
  // ours (v39 fix): the photo goes by cpiece (its piece is ready to post), the reminder by rpiece (whose reminder it is)
  const viaQueue = p => p.rpiece && !String(p.rpiece).startsWith('cal:');
  const coverQ = p => p.cpiece && !String(p.cpiece).startsWith('cal:');
  const noCover = p => !coverQ(p) && p.nocover;      // ours (v39 fix): no numbered photo at all to pick from
  function cover(p){
    const el = $('xCover'), reel = kindOf(p) === 'reel';
    if (!PICKS || PICKS.id !== p.id) {
      el.innerHTML = `<p>${esc(reel ? W.reel_line : W.carousel_line)}</p><p>${esc(W.finding)}</p>`;
      const seq = ++PSEQ;
      const url = coverQ(p) ? '/posting/panel?id=' + encodeURIComponent(p.cpiece) : '/calendar-cover?id=' + encodeURIComponent(p.id);
      fetch(url, {cache: 'no-store'}).then(r => r.ok ? r.json() : null).catch(() => null).then(P => {
        if (seq !== PSEQ || SEL !== p.id) return;
        PICKS = {id: p.id, P: P && P.ok ? P : {choices: [], cover: null}}; if (OPEN === 'cover') cover(p); });
      return;
    }
    const P = PICKS.P, ch = P.choices || [];
    const key = c => coverQ(p) ? c.rel : c.n;
    const cur = P.cover != null ? P.cover : (ch[0] ? key(ch[0]) : null);
    if (!ch.length) { el.innerHTML = `<p>${esc(reel ? W.reel_line : W.carousel_line)}</p><p>${esc(W.cant)}</p>`; return; }
    const inR = reel ? ch.filter(c => c.in_reel) : ch, others = reel ? ch.filter(c => !c.in_reel) : [];
    const tile = c => `<button type="button" class="cv${key(c) === cur ? ' on' : ''}" data-k="${esc(String(key(c)))}" aria-pressed="${key(c) === cur}"><img src="${esc(c.src)}" alt="" loading="lazy"></button>`;
    const open = MORE !== null ? MORE : others.some(c => key(c) === cur);
    el.innerHTML = `<p>${esc(reel ? W.reel_line : W.carousel_line)}</p>` + (reel ? `<p class="sm">${esc(W.from_reel)}</p>` : '')
      + `<div class="strip2">${(inR.length ? inR : ch).map(tile).join('')}</div>`
      + (others.length && inR.length ? `<button type="button" class="ghost" id="cMore" aria-expanded="${open}">${esc(open ? W.hide_other : W.use_other)}</button>`
         + `<div id="cOthers"${open ? '' : ' hidden'}><p class="sm" style="margin-top:8px">${esc(W.any_other)}</p><div class="strip2">${others.map(tile).join('')}</div></div>` : '');
    const m = $('cMore'); if (m) m.onclick = () => { MORE = !open; cover(p); };
    el.querySelectorAll('.cv').forEach(b => b.onclick = async () => {
      const k = b.dataset.k; if (String(cur) === k) return;
      let ok = false;
      if (coverQ(p)) { ok = await postQueue({action: 'cover', id: p.cpiece, rel: k}); }
      else { const j = await K.send({action: 'cover', id: p.id, n: parseInt(k, 10)}); ok = !!j; }
      if (ok) { P.cover = coverQ(p) ? k : parseInt(k, 10); K.toast(reel ? W.changed_reel : W.changed_carousel); await K.refresh(true); cover(p); } });
    const on = el.querySelector('.cv.on'); if (on) { const st = on.parentNode; st.scrollLeft = Math.max(0, on.offsetLeft - st.offsetLeft - (st.clientWidth - on.offsetWidth) / 2); }
  }
  async function postQueue(body){
    if (!K.live) return null;
    try { const r = await fetch('/posting', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
          if (!r.ok) throw 0; return await r.json(); } catch (e) { K.toast(W.didnt); return null; }
  }
  // Set a reminder to post: the queue page's reminder (her words), for every post. A post with a queue piece ready
  // to post keeps it on that piece (POST /posting remind), any other calendar post on the calendar post itself
  // (POST /ideas remind): the same round puts both on their phone's calendar.
  const TIMES = [['09:00', '9 am'], ['12:00', 'Noon'], ['18:00', '6 pm'], ['20:00', '8 pm']];
  function hm(t){ if (!t) return ''; let [h, m] = t.split(':').map(Number); const ap = h >= 12 ? 'pm' : 'am'; h = h % 12 || 12; return h === 12 && m === 0 && ap === 'pm' ? 'noon' : `${h}${m ? ':' + String(m).padStart(2, '0') : ''} ${ap}`; }
  let REM = null, RWATCH = null;      // what the server says about reminders on this computer (/posting/reminding)
  async function remState(){ try { REM = await fetch('/posting/reminding', {cache: 'no-store'}).then(r => r.ok ? r.json() : null); } catch (e) { REM = null; }
    if (!REM) REM = {gone: true}; return REM; }      // ours (v39 fix): no answer is said, never asked for again without end
  // ours (v39 fix): the calendar work runs in the background on the server: while it's at work, ask how it went
  function watchRem(p){ if (RWATCH || !K.live || !REM || !REM.busy) return;
    RWATCH = setTimeout(async () => { RWATCH = null; const was = JSON.stringify(REM); await remState();
      if (OPEN !== 'remind' || SEL !== p.id) return;
      if (RMODE !== 'time' && RMODE !== 'cal' && JSON.stringify(REM) !== was) panel(); else watchRem(p); }, 600); }
  function remind(p){
    const el = $('xRemind'); if (!el) return;
    if (!REM) { el.innerHTML = `<p>${esc(W.r_finding)}</p>`; remState().then(() => { if (OPEN === 'remind' && SEL === p.id) remind(p); }); return; }
    if (REM.gone) { el.innerHTML = `<p>${esc(W.r_cant)}</p><div class="two"><button type="button" class="ghost" id="rAgain">${esc(W.r_again)}</button></div>`;
      $('rAgain').onclick = () => { REM = null; remind(p); }; return; }
    if (!REM.way) { el.innerHTML = `<p>${esc(W.r_none)}</p>`; return; }
    const cfg = C().remind_cfg || {}, pc = REM.way === 'file';
    const when = t => `${WK(p.date)} at ${hm(t)}`;
    const waits = REM.waiting || {}, handed = (REM.handed || []).includes(p.rpiece);      // a PC's calendar files
    const offFile = pc && !p.remind_on && [p.rpiece, 'cal:' + p.id].some(i => waits[i] === 'off');
    const setT = async t => {
      const had = pc && (handed || waits[p.rpiece] === 'again');
      const ok = viaQueue(p) ? !!(await postQueue({action: 'remind', id: p.rpiece, time: t})) : !!(await K.send({action: 'remind', id: p.id, time: t}));
      if (ok) { RMODE = t ? 'on' : 'ask'; REM = null; await K.refresh(true);
        K.toast(t ? fmt(pc ? W.r_pc_set_toast : W.r_set_toast, {when: when(t)}) : had ? W.r_pc_off_toast : W.r_off_toast); } };
    const openFiles = async () => { const S = await postQueue({action: 'remind-open'}); if (!S) return;
      K.toast(S.open_problem ? W.r_pc_open_cant : S.opened > 1 ? fmt(W.r_pc_opened_n, {n: S.opened}) : W.r_pc_opened); REM = null; remind(p); };
    // ours (v39 fix): the calendar couldn't be brought into step: said plainly, with Try again, as the posting page did
    const trouble = () => { if (!REM.problem || REM.busy) return;
      el.insertAdjacentHTML('beforeend', `<p class="rtrouble" style="margin-top:8px">${esc((pc ? W.r_pc_trouble : W.r_trouble) + ' ' + REM.problem)}</p><div class="two"><button type="button" class="ghost" id="rRetry">${esc(W.r_again)}</button></div>`);
      $('rRetry').onclick = async () => { if (await postQueue({action: 'remind-sync'})) { REM = null; remind(p); } }; };
    watchRem(p);
    if (RMODE === 'cal' || (RMODE === 'time' && !pc && !cfg.calendar)) {
      if (!CALS) { CALS = {st: 'wait'}; const mine = CALS;
        fetch('/posting/calendars', {cache: 'no-store'}).then(z => z.json()).then(j => { if (CALS !== mine) return;
          if (j.ok && (j.calendars || []).length) { mine.st = 'ok'; mine.names = j.calendars; } else { mine.st = 'fail'; mine.problem = j.problem || ''; } remind(p); })
          .catch(() => { if (CALS !== mine) return; mine.st = 'fail'; remind(p); }); }
      if (CALS.st === 'wait') { el.innerHTML = `<p>${esc(W.r_finding + W.r_slow)}</p>`; return; }
      if (CALS.st === 'fail') { el.innerHTML = `<p>${esc(W.r_cant + (CALS.problem ? ' ' + CALS.problem : ''))}</p><div class="two"><button type="button" class="ghost" id="rAgain">${esc(W.r_again)}</button></div>`;
        $('rAgain').onclick = () => { CALS = null; remind(p); }; return; }
      el.innerHTML = `<p><b>${esc(W.r_which)}</b>${esc(W.r_which2)}</p><div class="two">${CALS.names.map(n => `<button type="button" class="ghost" data-cal="${esc(n)}">${esc(n)}</button>`).join('')}</div>`;
      el.querySelectorAll('[data-cal]').forEach(b => b.onclick = async () => { const S = await postQueue({action: 'remind-calendar', calendar: b.dataset.cal});
        if (S) { C().remind_cfg = Object.assign({}, C().remind_cfg, {calendar: b.dataset.cal}); RMODE = 'time'; remind(p); } });
      return;
    }
    if (RMODE === 'time') {
      el.innerHTML = `<p><b>${esc(W.r_what)}</b></p><div class="two">${TIMES.map(([v, t]) => `<button type="button" class="ghost" data-t="${v}">${esc(t)}</button>`).join('')}`
        + `<label>${esc(W.r_or)}<input type="time" id="rT" value="${esc(p.remind_time || cfg.time || '18:00')}"></label><button type="button" class="ghost" id="rOwn">${esc(W.r_own)}</button></div>`;
      el.querySelectorAll('[data-t]').forEach(b => b.onclick = () => setT(b.dataset.t));
      $('rOwn').onclick = () => { const v = $('rT').value; if (v) setT(v.slice(0, 5)); };
      return;
    }
    if (p.remind_on) {
      const t = p.remind_time || cfg.time, w = waits[p.rpiece], add = pc && (w === 'new' || w === 'again');
      const line = !pc ? [W.r_on1, W.r_on2 + (cfg.calendar || '') + W.r_on3]
          : w === 'again' ? [W.r_pc_new1, W.r_pc_again2] : add ? [W.r_pc_new1, W.r_pc_new2]
          : handed ? [W.r_pc_handed1, W.r_pc_handed2] : [W.r_pc_new1, W.r_pc_notyet2];
      el.innerHTML = `<p>${esc(line[0])}<b>${esc(when(t))}</b>${esc(line[1])}</p><div class="two">`
          + (add ? `<button type="button" class="dark" id="rAdd">${esc(w === 'again' ? W.r_pc_add_again : W.r_pc_add)}</button>` : '')
          + `<button type="button" class="ghost" id="rChange">${esc(W.r_change)}</button><button type="button" class="ghost" id="rOff">${esc(W.r_off)}</button></div>`;
      if (add) $('rAdd').onclick = openFiles;
      $('rChange').onclick = () => { RMODE = 'time'; remind(p); };
      $('rOff').onclick = () => setT(null);
      trouble();
      return;
    }
    if (offFile) {      // ours (v39 fix): a PC: the file that takes it off their calendar is waiting to be opened
      el.innerHTML = `<p>${esc(W.r_pc_off)}</p><div class="two"><button type="button" class="dark" id="rTake">${esc(W.r_pc_take)}</button><button type="button" class="ghost" id="rYes">${esc(W.r_pc_new_one)}</button></div>`;
      $('rTake').onclick = openFiles;
      $('rYes').onclick = () => { RMODE = 'time'; remind(p); };
      trouble();
      return;
    }
    el.innerHTML = `<p>${esc(pc ? W.r_pc_ask : W.r_ask)}</p><div class="two"><button type="button" class="dark" id="rYes">${esc(W.r_yes)}</button><button type="button" class="ghost" id="rNo">${esc(W.r_no)}</button></div>`;
    $('rYes').onclick = () => { RMODE = 'time'; remind(p); };
    $('rNo').onclick = () => { OPEN = null; RMODE = null; panel(); };
    trouble();
  }
  // ---- How your grid looks: Claude's notes, each with the posts it names ----
  function notes(){
    const c = C(), ns = c.notes || [], by = {}; c.posts.forEach(p => by[p.id] = p);
    // round 4 (her mock-up): the line and the Copy box right under the heading, the notes (once a check has run) after
    $('chk').innerHTML = `<h3>${esc(W.chk_h)}</h3><p class="chksub">${esc(W.chk_sub)}</p>`
      + `<div class="reread chkline"><code>${esc(W.chk_line)}</code><button type="button" id="chkCopy">${esc(W.copy)}</button></div>`
      + ns.map(x => `<div class="note"><div class="th2">${x.posts.map(i => by[i] && by[i].thumb && !by[i].film ? `<img src="${esc(by[i].thumb)}" alt="">` : '').join('')}</div>`
      + `<p>${x.title ? `<b>${esc(x.title)}</b> ` : ''}${esc(x.text)}</p></div>`).join('');
    $('chkCopy').onclick = () => copy($('chkCopy'), W.chk_line);
  }
  // ---- ours: the old queue's posts that are on no day (nothing the queue page showed is lost) ----
  function loose(){
    const ls = C().loose || [], el = $('loose');
    el.hidden = !ls.length; if (!ls.length) { el.innerHTML = ''; return; }
    el.innerHTML = `<h3>${esc(W.loose_h)}</h3><ul>` + ls.map(x => `<li>${x.thumb ? `<img src="${esc(x.thumb)}" alt="">` : ''}<span>${esc(x.title)} <span class="sw${x.stage === 'ready' ? ' sw-ready' : ''}">${esc(STAGE(x.stage))}</span></span>`
      + (x.kit && (x.reel || x.what) ? `<button type="button" class="putit" data-kit="${esc(x.kit)}" data-reel="${esc(x.reel || '')}" data-what="${esc(x.what || '')}">${esc(W.put)}</button>` : '') + '</li>').join('') + '</ul>';
    el.querySelectorAll('.putit').forEach(b => b.onclick = async () => { b.disabled = true;
      const body = {action: 'put', kit: b.dataset.kit}; if (b.dataset.reel) body.reel = b.dataset.reel; else body.what = b.dataset.what;
      const j = await K.send(body); if (j) { K.toast(j.words); K.refresh(true); } else b.disabled = false; });
  }
  async function copy(btn, line){ const ok = await K.copyText(line); if (ok) btn.textContent = W.copied;
    else { let m = btn.parentNode.querySelector('.byhand2'); if (!m) { m = document.createElement('p'); m.className = 'byhand2'; btn.parentNode.appendChild(m); } m.textContent = W.copy_by_hand; } }
  window.GRIDV_DRAW = draw;
  draw();
})();
"""


GRID_JS = r"""
(function(){
  // the posting queue page's grid (v38 section 5, part 6): one plan. The calendar's posts go into the queue's own grid by
  // day, newest top left: hazy ideas as faded tiles, drafts a little faded, posted with a check; stories are not on the
  // grid. The queue's own posts are drawn by the page as always (their tiles carry their day); these go in among them
  // after every redraw, and the calendar is asked again every few seconds.
  let C = JSON.parse(document.getElementById('cal-data').textContent);
  const live = location.protocol.startsWith('http');
  const $ = id => document.getElementById(id);
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const pday = k => { const [y, m, d] = k.split('-').map(Number); return new Date(y, m - 1, d); };
  // ---- the grid (part 6): one plan. The calendar's posts go into the posting queue's own grid by day, newest top left:
  // hazy ideas as faded tiles, drafts a little faded, posted with a check; stories are not on the grid. The queue's own
  // posts are drawn by the page as always (their tiles carry their day); these are put among them after every redraw.
  const GRID_MOST = 12;
  function calGrid(){
    const g = $('grid'); if (!g) return;
    g.querySelectorAll('.tile.cal').forEach(t => t.remove());
    // (v38 fix) a calendar post whose reel is in the queue (p.queue) is drawn by the page already: never twice
    const posts = C.posts.filter(p => p.idea && !p.queue && p.group !== 'stories').sort((a, b) => a.date < b.date ? 1 : a.date > b.date ? -1 : 0);
    const kw = p => p.group === 'carousel' ? '&#10697;&#xFE0E; Carousel' : '&#9654;&#xFE0E; ' + (p.group === 'trend' ? 'Trend' : 'Reel');
    const mk = p => { const t = document.createElement('div'); t.className = 'tile cal s-' + p.stage; t.dataset.cal = p.id; t.title = p.title;
      t.innerHTML = ((p.film || !p.thumb) ? '<div class="fi"></div>' : `<img src="${esc(p.thumb)}" alt="">`) + `<span class="k">${kw(p)}</span><span class="cst">${esc(p.title)}</span><span class="d">${esc(pday(p.date).toLocaleDateString('en-US', {weekday:'short', month:'short', day:'numeric'}))} · ${esc(p.words)}</span>`;
      t.onclick = () => { location.href = p.open; }; return t; };
    const upcoming = posts.filter(p => p.stage !== 'posted'), done = posts.filter(p => p.stage === 'posted');
    upcoming.forEach(p => {
      const mine = [...g.querySelectorAll('.tile.mine,.tile.cal:not(.s-posted)')];
      const before = mine.find(t => (t.dataset.date || (C.posts.find(x => x.id === t.dataset.cal) || {}).date || '') < p.date);
      const t = mk(p);
      if (before) g.insertBefore(t, before);
      else if (mine.length) mine[mine.length - 1].after(t);
      else { const pin = [...g.querySelectorAll('.tile.real')].filter(x => x.querySelector('.k')); pin.length ? pin[pin.length - 1].after(t) : g.prepend(t); }
    });
    done.forEach(p => { const after = [...g.querySelectorAll('.tile.mine,.tile.cal')].pop(); const t = mk(p); after ? after.after(t) : g.prepend(t); });
    // four rows at most, as the page's own rule, never dropping a post of theirs; then whole rows
    const keep = t => t.classList.contains('mine') || t.classList.contains('cal') || t.classList.contains('justposted');
    let kids = [...g.children].filter(t => t.classList.contains('tile'));
    for (let i = kids.length - 1; i >= 0 && kids.length > GRID_MOST; i--) { if (!keep(kids[i])) { kids[i].remove(); kids = [...g.children].filter(t => t.classList.contains('tile')); } }
    while ([...g.children].filter(t => t.classList.contains('tile')).length % 3) { const t = document.createElement('div'); t.className = 'tile ghost'; t.innerHTML = '<small>older posts</small>'; g.appendChild(t); }
  }
  if (typeof window.render === 'function') {
    const pageRender = window.render;
    window.render = function(S){ pageRender(S); try { calGrid(); } catch (e) {} };
  }
  calGrid();
  if (live) setInterval(async () => { if (document.hidden) return;
    try { const r = await fetch('/calendar-state', {cache: 'no-store'}); if (!r.ok) return; const j = await r.json();
          if (j.stamp !== C.stamp) { C = j; calGrid(); } } catch (e) {} }, 4000);
})();
"""


CAL_PAGE_CSS = r"""
.cnav{display:flex;gap:6px;align-items:center}
.cnav button{border:1.5px solid var(--ink);background:transparent;padding:7px 12px;font:700 13px var(--sans);cursor:pointer;color:var(--ink)}
.day.over{background:#fff}
.post[data-move='1']{touch-action:none;user-select:none;-webkit-user-select:none;-webkit-touch-callout:none}   /* (v38 fix) the page's own
   touch: a quick vertical swipe scrolls the page (CAL_JS), a held press or a sideways move drags, across weeks too */
.post:focus-visible{outline:2px solid var(--ink);outline-offset:2px}
.byhand{font-size:13px;color:var(--ink-2);margin:4px 0 8px}
.crumb a{color:var(--ink);font-weight:700}
.ask{z-index:50}.toast{z-index:60}

/* "being made" (Nicole, Dec 2): a small turning ring and a soft light passing over the card; calm, no numbers that jump */
.mkspin{display:inline-block;width:12px;height:12px;border-radius:50%;border:2px solid #D8D3CA;border-top-color:#D9603A;animation:mkspin .9s linear infinite;vertical-align:-1px;margin-right:6px;flex:0 0 auto}
@keyframes mkspin{to{transform:rotate(360deg)}}
.post.making .ph{position:relative;overflow:hidden}
.post.making .ph::after{content:"";position:absolute;inset:0;background:linear-gradient(100deg,transparent 30%,rgba(255,255,255,.55) 50%,transparent 70%);transform:translateX(-100%);animation:mkshine 1.8s ease-in-out infinite}
@keyframes mkshine{to{transform:translateX(100%)}}
.post.making{opacity:.85}
.post.making .st{color:#D9603A;font-weight:700;display:flex;align-items:center}
.making-line{display:flex;align-items:center;gap:8px;background:#fff;border-left:4px solid #D9603A;padding:12px 14px;margin:0 0 12px;font-size:14.5px}
.making-line.quiet{border-left-color:#D8D3CA;color:#55545A;flex-wrap:wrap}
.making-line .copyline{flex-basis:100%;margin:6px 0 0}
.making-line .said{color:#2F7D4F;font-weight:700}
.mkbox{display:flex;align-items:center;gap:10px;background:#F5F3EF;padding:16px 18px;font-size:16px;margin:4px 0 20px;max-width:640px}
.mkbox .mkspin{width:16px;height:16px}
@media (prefers-reduced-motion:reduce){.mkspin,.post.making .ph::after{animation:none}}

/* ---- Dec 3, one set of dates: her approved mock-up's own CSS (make_flow_mockup, flow fixes Dec 3), as written;
   the few lines marked "ours" are what the mock-up only pictured (a picker, a drag, a switch turned on) ---- */
/* "Did you post it?" */
/* round 35: Did you post these? on Your grid, under How your grid looks; days gone by fade on the calendar */
.dyw{margin-top:14px;background:#fff;padding:16px 18px}.dyw[hidden]{display:none}
.dyw h3{margin:0 0 4px;font:700 13px/1.3 "Helvetica Neue",Helvetica,Arial,sans-serif;letter-spacing:.08em;text-transform:uppercase;color:#D9603A}
.dyw .dys{margin:0 0 10px;color:#55545A;font-size:13.5px}
.dyw .didyou{border-left:0;border-top:1px solid #ECE8E1;padding:10px 0;margin:0}
.day.past{opacity:.42;transition:opacity .2s}.day.past:hover{opacity:.8}
.didyou{display:flex;align-items:center;gap:10px;flex-wrap:wrap;background:#fff;border-left:3px solid #F07F5A;padding:12px 16px;margin:0 0 12px;
 font:15px/1.4 "Helvetica Neue",Helvetica,Arial,sans-serif;color:#16161A;max-width:640px}
.didyou img{width:40px;height:40px;object-fit:cover}
.didyou .q{flex:1;min-width:200px}
.didyou small{display:block;color:#55545A;font-size:13px}
.didyou button{font:700 13px "Helvetica Neue",Helvetica,Arial,sans-serif;padding:8px 12px;border:1.5px solid #16161A;background:#fff;color:#16161A;cursor:pointer}
.didyou button.yes{background:#16161A;color:#fff}
.didyou .mv{flex-basis:100%;display:flex;align-items:center;gap:8px;flex-wrap:wrap;font-size:13px;color:#55545A}
.didyou .mv[hidden]{display:none}
.didyou .mv input{font:14px "Helvetica Neue",Helvetica,Arial,sans-serif;padding:6px 8px;border:1.5px solid #16161A}
/* how often you post: a button on the calendar */
.often{font:14px "Helvetica Neue",Helvetica,Arial,sans-serif;color:#55545A;margin:8px 0 0}
.often u{color:#16161A;font-weight:700;cursor:pointer}
.oftenbox{display:flex;gap:6px;flex-wrap:wrap;margin:8px 0 0}
.oftenbox[hidden]{display:none}
.oftenbox button{font:700 13px "Helvetica Neue",Helvetica,Arial,sans-serif;padding:7px 11px;border:1.5px solid #16161A;background:#fff;color:#16161A;cursor:pointer}
.oftenbox button.on{background:#16161A;color:#fff}
.reread{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin:14px 0 0;font:14px "Helvetica Neue",Helvetica,Arial,sans-serif;color:#55545A;max-width:640px}
.reread code{background:#fff;border:1.5px solid #16161A;padding:9px 12px;font:15px "Helvetica Neue",Helvetica,Arial,sans-serif;color:#16161A}
.reread button{background:#D9603A;color:#fff;border:0;padding:10px 16px;font:700 14px "Helvetica Neue",Helvetica,Arial,sans-serif;cursor:pointer}
/* the Grid view, "Your grid": straight edges */
body.gridv{background:#F3EEE7}
.gp[hidden],.cal[hidden]{display:none}
.gp{font-family:"Helvetica Neue",Helvetica,Arial,sans-serif;color:#16161A}
.gp .gph{margin:6px 0 14px;padding-top:34px}.gp .gph h2 span{color:#D9603A}
.gpb{display:grid;grid-template-columns:minmax(0,440px) minmax(0,1fr);gap:40px;align-items:start;margin-top:16px}
.gpb>*{min-width:0}.acts li{min-width:0}
@media (max-width:820px){.gpb{grid-template-columns:1fr}}
.phone{background:#fff;padding:14px 0 0}
.iph{display:flex;align-items:center;gap:10px;padding:0 14px 12px;font-size:14px}
.iph i{width:40px;height:40px;border-radius:50%;background:#E6E2DA center/cover no-repeat;flex:0 0 auto}
.g3{display:grid;grid-template-columns:repeat(3,1fr);gap:2px}
.gt{position:relative;aspect-ratio:3/4;overflow:hidden;background:#E6E2DA;cursor:pointer}
.gt img{width:100%;height:100%;object-fit:cover;display:block;pointer-events:none}
.gt .fi{position:absolute;inset:0;background:repeating-linear-gradient(135deg,#E4E0D8 0 10px,#EAE6DF 10px 20px)}
.gt i{position:absolute;top:6px;right:6px;color:#fff;font-style:normal;font-size:12px;text-shadow:0 1px 3px rgba(0,0,0,.5)}
.gt.up::after{content:"";position:absolute;inset:0;box-shadow:inset 0 0 0 2px #F07F5A;pointer-events:none}

.gt .lb{position:absolute;left:0;right:0;bottom:0;padding:22px 6px 6px;background:linear-gradient(transparent,rgba(0,0,0,.6));color:#fff;font-size:10.5px;line-height:1.25}
.gt .nx{position:absolute;left:6px;bottom:28px;background:#F07F5A;color:#fff;font:700 10.5px/1.3 "Helvetica Neue",Helvetica,Arial,sans-serif;padding:2px 7px;border-radius:10px}
.gt.sel::after{content:"";position:absolute;inset:0;box-shadow:inset 0 0 0 3px #16161A!important;pointer-events:none}
.gt.feed{cursor:default}
.gt[data-move='1']{touch-action:none;user-select:none;-webkit-user-select:none;-webkit-touch-callout:none}
.gt:focus-visible{outline:2px solid #16161A;outline-offset:2px}
.gt.dragging{opacity:.3}
.gt.over{outline:3px dashed #16161A;outline-offset:-3px}
.gt.lift{position:fixed;z-index:9999;pointer-events:none;box-shadow:0 18px 40px rgba(0,0,0,.25)}
.selp,.chk,.loose{background:#fff;padding:16px 18px;margin-bottom:16px}
.selb{display:flex;gap:14px;align-items:flex-start}
.selb img,.selb .fi2{width:120px;aspect-ratio:3/4;object-fit:cover;flex:0 0 auto;background:#E6E2DA}
.selb .kd{display:block;font:700 10.5px/1.3 "Helvetica Neue",Helvetica,Arial,sans-serif;letter-spacing:.05em;text-transform:uppercase;color:#D9603A}
.selb b{display:block;font-size:17px;line-height:1.2;margin:2px 0 4px}.selb small{font-size:13px;color:#55545A}
.acts{list-style:none;margin:14px 0 0;padding:0;display:grid;gap:6px}
.acts button{width:100%;text-align:left;background:#fff;border:1.5px solid #D8D3CA;padding:10px 12px;font:700 14px "Helvetica Neue",Helvetica,Arial,sans-serif;color:#16161A;cursor:pointer;display:flex;align-items:center;gap:10px}
.acts button:hover{border-color:#16161A}
.acts button svg{color:#D9603A;flex:0 0 auto}
.tip{margin:10px 0 0;font-size:12.5px;color:#55545A}
.tg{display:flex;align-items:center;gap:8px;margin-top:10px;font-size:13px;color:#55545A;background:none;border:0;padding:0;cursor:pointer;font-family:inherit}
.sw2{width:30px;height:17px;border-radius:9px;background:#D8D3CA;position:relative;flex:0 0 auto}
.sw2::after{content:"";position:absolute;left:2px;top:2px;width:13px;height:13px;border-radius:50%;background:#fff}
.tg.on .sw2{background:#2F7D4F}.tg.on .sw2::after{left:15px}
.exb{background:#fff;border:1.5px solid #D8D3CA;border-top:0;padding:10px 12px;font-size:13.5px;color:#55545A}
.exb[hidden]{display:none}
.exb p{margin:0 0 8px}.exb .sm{font:700 10.5px/1 "Helvetica Neue",Helvetica,Arial,sans-serif;letter-spacing:.06em;text-transform:uppercase;color:#55545A}
.strip2{display:flex;gap:6px;overflow-x:auto;padding-bottom:6px}
.cv{flex:0 0 auto;width:56px;aspect-ratio:3/4;position:relative;cursor:pointer;padding:0;border:0;background:#E6E2DA}
.cv img{width:100%;height:100%;object-fit:cover;display:block}
.cv.on{outline:3px solid #F07F5A;outline-offset:-3px}
.acts .exb button.cv{width:56px;flex:0 0 auto;padding:0;border:0;display:block;background:#E6E2DA}
.two{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
.acts .exb button{width:auto;text-align:center;display:inline-flex}
.exb button.dark{background:#16161A;color:#fff;border:0;padding:8px 14px;font:700 13px "Helvetica Neue",Helvetica,Arial,sans-serif;border-radius:16px}
.exb button.ghost{background:#fff;color:#16161A;border:1.5px solid #D8D3CA;padding:7px 12px;font:700 13px "Helvetica Neue",Helvetica,Arial,sans-serif;border-radius:16px;margin-top:6px}
.exb input[type=time]{font:13px "Helvetica Neue",Helvetica,Arial,sans-serif;padding:5px 6px;border:1.5px solid #D8D3CA}
.chkline{margin:0 0 6px!important}
.chksub{margin:-4px 0 10px;font-size:13.5px;color:#55545A}
.lastread{margin:8px 0 0;font-size:13px;color:#55545A;display:flex;align-items:center;gap:6px;flex-wrap:wrap}
.lastread code{background:#fff;border:1px solid #D8D3CA;padding:3px 8px;font:13px "Helvetica Neue",Helvetica,Arial,sans-serif;color:#16161A}
.lastread button{background:none;border:0;padding:0;font:700 13px "Helvetica Neue",Helvetica,Arial,sans-serif;color:#D9603A;text-decoration:underline;cursor:pointer}
.gp aside h3{margin:0 0 10px;font:700 12px/1 "Helvetica Neue",Helvetica,Arial,sans-serif;letter-spacing:.06em;text-transform:uppercase;color:#D9603A}
.note{display:flex;gap:12px;align-items:flex-start;padding:10px 0;border-top:1px solid #EFEAE3}
.note:first-of-type{border-top:0}
.note p{margin:0;font-size:14px;line-height:1.45}
.th2{display:flex;gap:3px;flex:0 0 auto}
.th2 img{width:34px;height:45px;object-fit:cover;display:block}
.gp .reread{margin-top:6px;display:block}
.gp .reread code{display:inline-block;margin:8px 8px 0 0}
.gp .chk .chkline{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.gp .chk .chkline code{margin:0}
.loose ul{list-style:none;margin:0;padding:0}
.loose li{display:flex;gap:10px;align-items:center;padding:8px 0;border-top:1px solid #EFEAE3;font-size:14px}
.loose li:first-child{border-top:0}
.loose li img{width:34px;height:45px;object-fit:cover}
.loose li span{flex:1}
.sw{display:inline-block;font:700 11px/1.3 "Helvetica Neue",Helvetica,Arial,sans-serif;padding:1px 6px;border:1.5px solid #16161A;background:#fff;color:#16161A}
.sw-ready{border-color:#2F7D4F;color:#2F7D4F}
.putit{margin-left:6px;font:700 12px "Helvetica Neue",Helvetica,Arial,sans-serif;background:#16161A;color:#fff;border:0;padding:5px 9px;border-radius:12px;cursor:pointer}
.byhand2{font-size:12.5px;color:#55545A;margin:4px 0 0}

/* ---- Dec 3, round 2: add a post on an empty day, her approved mock-up's CSS as written (add-day.html) ---- */
.day{position:relative}
.day .plus{position:absolute;left:8px;bottom:6px;font:700 13px "Helvetica Neue",Helvetica,Arial,sans-serif;color:#D9603A;background:none;border:0;padding:0;cursor:pointer}
.day.hov .plus{color:#9C968D;font-size:18px;line-height:1}
.day.pick{outline:2px solid #D9603A;outline-offset:-2px;background:#FBF3EF}
.day.hov{cursor:pointer}
.addwrap{position:fixed;inset:0;background:rgba(22,22,26,.35);display:grid;place-items:center;padding:16px;z-index:900}
.addwrap[hidden]{display:none}
.addbox{background:#F5F3EF;width:min(500px,100%);max-height:calc(100vh - 100px);overflow:auto;padding:26px;font:15px/1.45 "Helvetica Neue",Helvetica,Arial,sans-serif;color:#16161A;box-sizing:border-box}
.addh{display:flex;justify-content:space-between;align-items:flex-start;gap:12px}
.addh h3{margin:0;font:700 24px/1.1 "Helvetica Neue",Helvetica,Arial,sans-serif;letter-spacing:-.01em}.addh h3 span{color:#D9603A}
.ax{background:none;border:0;font-size:26px;line-height:1;cursor:pointer;color:#16161A}
.dd{margin-top:18px;width:100%;display:flex;justify-content:space-between;align-items:center;background:#fff;border:1.5px solid #16161A;padding:12px 14px;font:700 15px "Helvetica Neue",Helvetica,Arial,sans-serif;color:#16161A;cursor:pointer;text-align:left}
.dd small{font-weight:400;color:#55545A}
.ddp{background:#fff;border:1.5px solid #16161A;border-top:0}
.ddp[hidden]{display:none}
.ddp input{width:100%;box-sizing:border-box;border:0;border-bottom:1px solid #EFEAE3;padding:11px 14px;font:14px "Helvetica Neue",Helvetica,Arial,sans-serif}
.ddp .alist{max-height:360px;overflow:auto}
.alist li.grp{display:block;padding:8px 10px 4px;font:700 11px/1.2 "Helvetica Neue",Helvetica,Arial,sans-serif;letter-spacing:.06em;text-transform:uppercase;color:#55545A;background:#FBF8F4;border-bottom:0}
.alist{list-style:none;margin:0;padding:0;background:#fff}
.alist li{display:grid;grid-template-columns:44px minmax(0,1fr) auto;gap:10px;align-items:center;padding:9px 10px;border-bottom:1px solid #EFEAE3}
.alist li.none{display:block;color:#55545A;font-size:14px}
.ap{width:44px;height:56px;background:#E6E2DA center/cover no-repeat;display:grid;place-items:center;font-style:normal;overflow:hidden}
.ap img{width:100%;height:100%;object-fit:cover;display:block}
.ap.fi{background:repeating-linear-gradient(135deg,#E4E0D8 0 8px,#EAE6DF 8px 16px)}
.at em{display:block;font:700 10.5px/1.3 "Helvetica Neue",Helvetica,Arial,sans-serif;letter-spacing:.05em;text-transform:uppercase;color:#D9603A;font-style:normal}
.at b{display:block;font-size:14px;line-height:1.2}.at small{font-size:12.5px;color:#55545A}
.alist button{font:700 12.5px "Helvetica Neue",Helvetica,Arial,sans-serif;background:#16161A;color:#fff;border:0;padding:7px 10px;cursor:pointer;white-space:nowrap}
.alist button[disabled]{opacity:.6;cursor:default}
.arow{margin-top:18px;display:flex;gap:8px;flex-wrap:wrap}
.arow button{font:700 14px "Helvetica Neue",Helvetica,Arial,sans-serif;padding:11px 14px;cursor:pointer}
.arow .dark{background:#D9603A;color:#fff;border:0}.arow .ghost{background:#fff;color:#16161A;border:1.5px solid #16161A}
.addsay{margin:10px 0 0;font-size:13px;color:#55545A}
.dd + .ddp + .dd{margin-top:10px}
.at small{display:block;font-size:12px;color:#55545A}
/* v40: Just added (Nicole's approved mock-up, Dec 8) */
.ja-line{display:flex;align-items:center;gap:14px;background:#FCEDE6;border-left:4px solid #D9603A;padding:12px 16px;margin:0 0 14px;font:15px/1.4 "Helvetica Neue",Helvetica,Arial,sans-serif;color:#16161A}
.ja-line b{font-weight:700}.ja-line .x{margin-left:auto;background:none;border:1.5px solid #16161A;padding:6px 12px;font:700 13px "Helvetica Neue",Helvetica,Arial,sans-serif;cursor:pointer;flex:none}
.day.ja{background:#FCEDE6 !important;box-shadow:inset 0 0 0 2px #D9603A}
.post.ja{border-color:#D9603A !important;box-shadow:0 0 0 2px #D9603A}
.post.ja .jat{display:inline-block;background:#D9603A;color:#fff;font:700 10.5px/1 "Helvetica Neue",Helvetica,Arial,sans-serif;padding:3px 6px;margin:0 0 3px;letter-spacing:.02em}
.post.ja .st{color:#D9603A !important;font-weight:700}
@keyframes jaPulse{0%{box-shadow:0 0 0 2px #D9603A}50%{box-shadow:0 0 0 6px rgba(217,96,58,.35)}100%{box-shadow:0 0 0 2px #D9603A}}
.post.ja.jp{animation:jaPulse 1.2s ease 2}
"""


def calendar_page_html(view="cal", move=None):
    """Your posting calendar, its own page (Nicole, Dec 2: "the posting queue is its own thing"; "Yes, its own page"),
    at /calendar, drawn as her round 8 mock-up's calendar screen (ideas8.html#calendar), in its own look (ideas_look),
    with the pages' font. The same records as the queue (calendar.json and posting.json): nothing is entered twice.
    Dec 3 (one set of dates, her approved mock-up "flow fixes (Dec 3)"): the stage words Idea, Draft, Ready, Posted;
    "Did you post it?" for a post whose day went by; how often they post as a button ("Change"); and the Grid button
    is "Your grid" (the old posting queue page's place, /calendar?view=grid): the feed as Instagram will show it, a
    Selected post panel, "How your grid looks". `move`: a post whose "Move it" was pressed on home (its day picker
    opens)."""
    import first_time
    import brand
    import ideas_look
    import look
    import this_computer
    st = ideas.calendar_state()
    w = CAL_WORDS
    e = html.escape
    when = this_computer.strftime(ideas.today(), "%A, %B %-d")
    legend = "".join(f"<span><i style='background:var(--{g})'></i>{e(w['k_' + g])}</span>" for g in ("reel", "carousel", "stories", "trend"))
    stages = (f"<span><em></em>{e(w['s_draft'])}</span>"      # round 13 (Nicole, Dec 4): on the calendar it is a Draft, never "Idea"
              f"<span><em style='border-color:#2F7D4F'></em>{e(w['s_ready'])}</span><span><em class='p'></em>{e(w['s_posted'])}</span>")
    name = brand.own_name() or brand.PRODUCT
    grid = view == "grid"
    handle = st.get("handle") or _their_name() or w["handle"]
    tabs = lambda on: (f"<div class='tabs'><button type='button' class='{'on' if on == 'cal' else ''}' data-v='cal'>{e(w['tab_cal'])}</button>"
                       f"<button type='button' class='{'on' if on == 'grid' else ''}' data-v='grid'>{e(w['tab_grid'])}</button></div>")
    return ("<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>{e(brand.title('Posting calendar'))}</title><style>{look.font_css()}{ideas_look.css()}{CAL_PAGE_CSS}{first_time.CSS}"
            ".glede[hidden],.lastread[hidden]{display:none}</style></head>"
            f"<body class='{'gridv' if grid else ''}'><div class='wrap'>"
            f"<div class='top'><span><b>{e(name.upper())}</b> {e(brand.MAKER)}</span><span>{e(when)}</span></div>"
            f"<div class='crumb'><a href='/home'>{e(w['home_back'])}</a></div>"
            f"<section class='cal show' id='cal'{' hidden' if grid else ''}>"
            f"<div class='calhead'><div><h2>{e(w['title_a'])} <span>{e(w['title_b'])}</span></h2><div class='small' id='calsay'>{e(w['lede'])}</div>"
            f"<div class='legend'>{legend}</div><p class='often' id='often'></p><div class='oftenbox' id='oftenbox' hidden></div></div>"
            f"<div class='cnav'><button type='button' id='cEarlier'>{e(w['earlier'])}</button><button type='button' id='cThis'>{e(w['this_week'])}</button>"
            f"<button type='button' id='cLater'>{e(w['later'])}</button></div></div>"
            + tabs("cal") +
            f"<div class='stages'>{stages}</div><div style='height:10px'></div>"
            "<div id='making'></div><div class='nudge' id='nudge'></div>"
            + first_time.block(w["ft_cal_lead"], w["ft_cal_steps"], w["ft_cal_note"], ident="ftCal", page="calendar") +
            "<div id='calview'><div class='calwrap'><div class='mtitle' id='mtitle'></div><div class='month' id='month'></div></div>"
            f"<p class='why'>{e(w['say'])}</p><p class='why' id='cempty' hidden>{e(w['empty'])}</p></div>"  # pc-ok: a word named say, not the Mac speaking
            "</section>"
            # Dec 3: Your grid (the calendar's Grid button), her mock-up's grid.html
            f"<section class='gp' id='gp'{'' if grid else ' hidden'}><div class='gph'><div><h2>{e(w['g_title_a'])} <span>{e(w['g_title_b'])}</span></h2>"
            f"<p class='small glede'>{e(w['g_lede'])}</p><p class='lastread' id='lastread'></p><p class='small' id='gaway' hidden></p></div></div>"
            + tabs("grid")
            + first_time.block(w["ft_grid_lead"], w["ft_grid_steps"], w["ft_grid_note"], ident="ftGrid", button=("ftRead", w["ft_grid_go"]), page="grid") +
            f"<div class='gpb'><div class='phone'><div class='iph'><i id='prof'></i><b>{e(handle)}</b></div><div class='g3' id='g3'></div></div>"
            "<aside><div class='selp' id='selp'></div><div class='chk' id='chk'></div><div class='dyw' id='dyw' hidden></div></aside></div>"
            "</section></div>"
            "<div class='toast' id='toast'></div>"
            # Dec 3, round 2: "Add a post on <day>" (centred, her add-day.html), and the + New post kit box it opens
            "<div class='addwrap' id='addwrap' hidden><div class='addbox' role='dialog' aria-modal='true' aria-labelledby='addH' id='addbox'></div></div>"
            + _box_tag() +
            f"<script type='application/json' id='cal-data'>{_json_script(st)}</script>"
            f"<script type='application/json' id='cal-move'>{_json_script(move if isinstance(move, str) else None)}</script>"
            f"<script type='application/json' id='cal-words'>{_json_script(w)}</script>" + first_time.script_tag()
            + "<script>window.FT_AFTER = () => { if (window.CAL && typeof window.CAL.drawAll === 'function') window.CAL.drawAll(); };</script>"
            + f"<script>{CAL_JS}</script><script>{GRIDV_JS}</script></body></html>")


def _box_tag():
    """round 2: the + New post kit box's script (new_kit_box.py, /box.js on this same server), so + New single post and
    + New post kit open it right here. Nothing when it can't be loaded (the two buttons then say so)."""
    try:
        import new_kit_box
        return new_kit_box.script_tag()
    except (Exception, SystemExit):  # noqa: BLE001
        return ""


def _their_name():
    """(v38 fix) the name over the Grid tab when their grid hasn't been read: their handle, else their name, from their
    Brand Homebase (wrapped.py reads it the same way). None when neither is known."""
    try:
        import wrapped
        me, handle = wrapped._who()
        return (handle or me or "").strip() or None
    except (Exception, SystemExit):  # noqa: BLE001
        return None


def calendar_unreadable_html():
    """ours (v38 fix): GET /calendar when calendar.json can't be read: a plain page saying so, never raw JSON."""
    import brand
    import look
    w = CAL_WORDS
    e = html.escape
    return ("<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>{e(brand.title('Posting calendar'))}</title><style>{look.font_css()}"
            "body{margin:0;background:#EDEAE4;color:#16161A;font:16px/1.5 var(--sans,sans-serif)}"
            ".wrap{max-width:640px;margin:0 auto;padding:40px 16px}a{color:#16161A;font-weight:700}</style></head><body><div class='wrap'>"
            f"<p><a href='/home'>{e(w['home_back'])}</a></p><h1 style='font-size:26px;margin:16px 0 8px'>{e(w['title_a'])} {e(w['title_b'])}</h1>"
            f"<p>{e(w['unread'])}</p></div></body></html>")


def queue_parts():
    """(the link for the posting queue page's header, CSS, the grid's script): the queue page is the queue and its grid
    again (Nicole, Dec 2), with the calendar's ideas in its grid and a small link to Your posting calendar."""
    st = ideas.calendar_state()
    link = f"<a class='qcal' href='{ideas.CALENDAR_PAGE}'>{html.escape(CAL_WORDS['cal_link'])}</a>"
    css = CAL_CSS + ".qcal{font:600 14px/1 var(--sans);color:var(--ink);text-decoration:underline;text-underline-offset:3px;justify-self:start;margin-top:.4rem}"
    tail = f"<script type='application/json' id='cal-data'>{_json_script(st)}</script><script>{GRID_JS}</script>"
    return link, css, tail


# ---------- a calendar post opened on its real page: the reel page's idea banner (part 5) ----------

REEL_WORDS = {
    "from_idea": "{short} · from your idea",
    "matches": "Matches the idea",
    "hint_h": "What to look for",
    "where_reels": "Reels", "where_talk": "Talking reels", "where_carousel": "Carousels", "where_stories": "Stories",
    "film_h": "You film this first",
    "film_say": "Film it on your phone, then press Add my footage and drag your video in.",
}

REEL_CSS = r"""
/* her round 7 mock-up's rules for the stand-in page's top line and idea banner, the song line and "Matches the idea" */
.ideatop{display:flex;align-items:center;gap:14px;flex-wrap:wrap;margin:16px 0 0;font-size:13px;color:#55545A}
.ideabanner{background:#fff;border-left:4px solid var(--c);padding:12px 14px;margin:16px 0 18px;display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap;align-items:center;color:#16161A}
.ideabanner .ty{font-size:11px;font-weight:700;letter-spacing:.05em;text-transform:uppercase;color:var(--c)}
.ideabanner h2{font-size:28px;margin:2px 0;font-weight:700;letter-spacing:-.01em;line-height:1.05}
.ideabanner small{color:#55545A;font-size:13px}
.ideabanner .ib-why{margin:6px 0 0;font-size:14px;line-height:1.5;color:#16161A;max-width:720px}
.ideabanner > div:first-child{flex:1 1 420px;min-width:0}
.ideabanner .pill{display:inline-block;font-size:12px;font-weight:700;padding:3px 9px;border-radius:12px;margin:10px 0 4px;background:#fff;border:1px solid #D8D3CA}
.ideabanner .pill.s-idea,.ideabanner .pill.s-draft{color:var(--c);border-color:var(--c)}
.ideabanner .pill.s-ready,.ideabanner .pill.s-posted{color:#fff;background:#2F7D4F;border-color:#2F7D4F}
.ideabanner .ib-film{margin-top:8px;font-size:14px}.ideabanner .ib-film b{display:block;font-size:12px;letter-spacing:.05em;text-transform:uppercase;color:#55545A;margin-bottom:4px}
.ideabanner .ib-film ol{margin:0;padding-left:18px}.ideabanner .ib-film li{margin-bottom:2px}
.ideabanner .ib-all{display:inline-block;margin-top:8px;font:700 13px "Helvetica Neue",Helvetica,Arial,sans-serif;color:#16161A;text-underline-offset:3px}
.ideahint{background:#FBF6EA;border-left:3px solid #B8892B;padding:10px 12px;font-size:14px;margin-bottom:10px}
#vibes .opt .ideam,.ideam{display:inline-block!important;width:auto!important;font-size:10.5px!important;line-height:1.5!important;font-weight:700!important;color:#fff!important;background:#D9603A!important;padding:1px 6px!important;margin:0 0 0 6px!important;vertical-align:middle;letter-spacing:0!important;text-transform:none!important;border-radius:0!important}
"""


def reel_parts(kit_name, idea_id):
    """For the reel page opened from a calendar post (&idea=): (banner HTML, CSS, the vibe the feeling sets, the hint
    for the song step), or None when there is no such idea. Reads only."""
    import arrange
    from urllib.parse import quote
    kit = arrange.kit_by_name(kit_name)
    if kit is None or not isinstance(idea_id, str) or not re.fullmatch(r"i\d{1,6}", idea_id or ""):
        return None
    try:
        idea = next((x for x in ideas.load_ideas(kit)["ideas"] if x["id"] == idea_id), None)
    except ideas.Unreadable:
        return None
    if idea is None:
        return None
    e = html.escape
    cal = ideas.load_cal()
    c = next((y for y in cal["posts"] if y.get("idea") == idea_id and ideas.kit_dir_of(y) is not None and ideas.kit_dir_of(y).name == kit.name), None)
    stage, words = ideas.stage_of(kit, idea, bool(c and c.get("posted_at")))
    g = ideas.group_of(idea)
    color = ideas.COLORS.get(g, ideas.COLORS["reel"])
    short = ideas.KINDS.get(idea["kind"], ideas.KINDS["photos"])["short"]
    when = ""
    if c:
        import this_computer
        from datetime import date as _d
        when = "goes out " + this_computer.strftime(_d.fromisoformat(c["date"]), "%A, %b %-d")
    film = ""
    if ideas.needs_video(idea):
        tr = idea.get("trend") if isinstance(idea.get("trend"), dict) else {}
        steps = tr.get("steps") or [REEL_WORDS["film_say"]]
        film = (f"<div class='ib-film'><b>{e(REEL_WORDS['film_h'])}</b><ol>" + "".join(f"<li>{e(x)}</li>" for x in steps) + "</ol></div>")
    place = {"talk": "where_talk", "voice": "where_talk", "carousel": "where_carousel", "stories": "where_stories"}.get(idea.get("kind"), "where_reels")
    where = " · ".join(x for x in (ideas.shown(kit), REEL_WORDS[place], when) if x)
    # round 15 (her "One top bar" mock-up, Dec 4): the top bar is the way back; "← Back to my calendar" is gone
    top = f"<div class='ideatop'><span>{e(where)}</span></div>"
    banner = (top + f"<div class='ideabanner' style='--c:{color}'><div><div class='ty'>{e(REEL_WORDS['from_idea'].format(short=short))}</div>"
              f"<h2>{e(idea['title'])}</h2>" + (f"<small>{e(idea['feel'])}</small>" if idea.get("feel") else "")
              + (f"<p class='ib-why'>{e(idea['why'])}</p>" if idea.get("why") else "") + f"{film}"
              # round 13, more (Nicole, Dec 4): back to all of this shoot's ideas, big
              + f"<a class='ib-all' href='{e(ideas.IDEAS_PAGE)}?kit={e(quote(kit.name), quote=True)}'>{e(ideas.WORDS['see_all_shoot'].format(short=ideas.shown(kit)))}</a></div>"
              f"<span class='pill s-{e(stage)}'>{e(words)}</span></div>")
    tr = idea.get("trend") if isinstance(idea.get("trend"), dict) else {}
    hint = (f"<div class='ideahint'>{e(ideas.song_hint(idea))}</div>" if tr.get("getsound")
            else f"<p class='say'>{e(ideas.song_hint(idea))}</p>")
    return banner, REEL_CSS, ideas.vibe_for(idea), hint


# ---------- a talking idea opened on the TALKING reel page (her round 7b) ----------

TALK_WORDS = {
    "film_say": "Film yourself talking about it on your phone, then add it here.",
    "photos_n": "2 · Photos to lay over what you say",
    "voice_say": "Record your voice talking about it, as a video on your phone: only your voice is used, your face never shows.",
    "voice_photos_n": "2 · What covers your voice",
    "voice_photos_say": "From the idea. Choose Cuts and visuals, and I'll cover your whole voice, start to end: the shoot's clips first, these photos between.",
    "photos_h": "Photos to lay over what you say",
    "photos_say": "From the idea. Choose Cuts and visuals, and I'll put each one where it fits what you're saying.",
}

TALK_CSS = r"""
/* her round 7b mock-up's "2 · Photos to lay over what you say" section */
.ideaphotos{background:#F5F3EF;padding:16px;margin:14px 0;color:#16161A}
.ideasay{font-size:13.5px;color:#55545A;margin:0 0 10px}
.ideaphotos h3{font-size:19px;margin:0 0 4px;font-weight:700;letter-spacing:-.01em}
.ideaphotos .say{font-size:13.5px;color:#55545A;margin:0 0 10px}
.ideaphotos .order{display:flex;flex-wrap:wrap;gap:6px}
.ideaphotos .order div{position:relative;width:74px}
.ideaphotos .order img{width:74px;height:92px;object-fit:cover;display:block;background:#E6E2DA}
.ideaphotos .order span{position:absolute;left:4px;top:4px;background:rgba(0,0,0,.65);color:#fff;font-size:10.5px;padding:1px 6px;border-radius:8px}
"""


def talk_parts(kit_name, idea_id):
    """For the talking reel page opened from a calendar post (&idea=), her round 7b: (the banner over the steps, the lines
    for step 1 "Your video" (her line and the idea's why), the "Photos to lay over what you say" section that sits between
    step 1's choices and Edit my video, the CSS), or None. Reads only."""
    import arrange
    from urllib.parse import quote
    got = reel_parts(kit_name, idea_id)
    if not got:
        return None
    banner, css, _vibe, _hint = got
    banner = re.sub(r"<div class='ib-film'>.*?</ol></div>", "", banner, count=1, flags=re.S)   # hers: the filming is step 1, not the banner
    kit = arrange.kit_by_name(kit_name)
    idea = next((x for x in ideas.load_ideas(kit)["ideas"] if x["id"] == idea_id), {})
    dr = idea.get("draft") if isinstance(idea.get("draft"), dict) else {}
    nums = [n for n in (dr.get("photos") or idea.get("photos") or []) if type(n) is int]
    e = html.escape
    say = (f"<p class='say ideasay'>{e(TALK_WORDS['voice_say' if idea.get('kind') == 'voice' else 'film_say'])}</p>"
           f"<p class='say ideasay' style='color:#16161A'>{e(idea.get('why') or '')}</p>")
    strip = "".join(f"<div><img src='/kit-photo?kit={quote(kit.name)}&amp;n={n}&amp;size=s' alt='' loading='lazy'><span>{i}</span></div>"
                    for i, n in enumerate(nums, 1))
    voice = idea.get("kind") == "voice"
    photos = (f"<div class='ideaphotos'><h3>{e(TALK_WORDS['voice_photos_n' if voice else 'photos_n'])}</h3><p class='say'>{e(TALK_WORDS['voice_photos_say' if voice else 'photos_say'])}</p>"
              f"<div class='order'>{strip}</div></div>") if nums else ""
    return banner, say, photos, css + TALK_CSS

# Nicole, Dec 3: the mock-up's own type everywhere the ideas look is drawn (the post kit's ideas and its card, the pop-up, the
# drafts question, the calendar page, the "being made" signs, the banners on the real pages): "Helvetica Neue", Helvetica,
# Arial at the mock-up's sizes and weights, not the pages' font.
MOCK_FONT = '"Helvetica Neue",Helvetica,Arial,sans-serif'
ASK_CSS = (ASK_CSS.replace("var(--sans)", MOCK_FONT).replace("\n.kp", "\n#ideasFixed .kp")
           + "#ideasFixed .kp .copyline{margin:6px 0 8px}#ideasFixed .kp .opt{margin:0}")   # the pop-up's own rules win over the section's
MAKE_CSS = MAKE_CSS.replace("var(--sans)", MOCK_FONT)
CAL_PAGE_CSS = CAL_PAGE_CSS.replace("var(--sans)", MOCK_FONT)
REEL_CSS = REEL_CSS.replace("var(--sans)", MOCK_FONT)
TALK_CSS = TALK_CSS.replace("var(--sans)", MOCK_FONT)
_kit_css_pages_font = kit_css


def kit_css():
    # the post kit page gives every h1 its own font (600, its family): the section's headings take the mock-up's
    return (_kit_css_pages_font().replace("var(--sans)", MOCK_FONT)
            + f"#ideas h1,#ideas h2,#ideas h3,#ideasFixed h3{{font-family:{MOCK_FONT};font-weight:700}}" + IDC_CSS)


# ---------- round 13 (Nicole's flow mock-up, Dec 4): the note in the corner of every page ----------
# flow-7: "Ideas for this shoot" / "✓ <N> ideas for <name> are ready", four photos, See your ideas, an x, and "Press x to
# close this. Your ideas stay saved in <name>'s post kit." On every page of the Assistant (the page server adds this
# script to each page it sends: posting_queue.py), until See your ideas or x; then that batch's note is gone for good.
# Not on that shoot's own post kit page (its bar says it), its big ideas page, or while the New post kit box is showing
# the same news (window.__ideasHold). It asks GET /ideas-ready every 5 seconds, only while the page is in front.
NOTE_JS = r"""
(function(){
'use strict';
if (window.__ideasNote || !location.protocol.startsWith('http')) return;
window.__ideasNote = true;
var W = __WORDS__, gone = {}, shown = null;
var CSS = '.idn{position:fixed;right:20px;bottom:70px;z-index:2000;width:330px;background:#fff;box-shadow:0 14px 40px -12px rgba(22,22,26,.45),0 0 0 1px #E4DFD6;padding:14px 16px 16px;font-family:"Helvetica Neue",Helvetica,Arial,sans-serif;color:#16161A;text-align:left;animation:idnin .3s ease-out}'
  + '@keyframes idnin{from{transform:translateY(16px);opacity:0}to{transform:none;opacity:1}}'
  + '.idn .x{position:absolute;top:8px;right:10px;background:none;border:0;font-size:20px;line-height:1;color:#55545A;cursor:pointer;padding:0}'
  + '.idn .ak{margin:0 0 4px;font:700 11px/1 "Helvetica Neue",Helvetica,Arial,sans-serif;letter-spacing:.06em;text-transform:uppercase;color:#D9603A}'
  + '.idn b{display:block;font-size:17px;margin-bottom:8px;line-height:1.25}.idn b span{color:#2F7D4F}.idn .im{display:flex;gap:4px;margin-bottom:12px}.idn .im img{width:52px;height:64px;object-fit:cover}'
  + '.idn a{display:inline-block;background:#16161A;color:#fff;padding:10px 16px;font:700 14px "Helvetica Neue",Helvetica,Arial,sans-serif;text-decoration:none}'
  + '.idn small{display:block;margin-top:8px;font-size:12px;color:#8A857D;line-height:1.35}'
  + '@media (max-width:420px){.idn{left:12px;right:12px;width:auto;bottom:16px}}@media (prefers-reduced-motion:reduce){.idn{animation:none}}';
function esc(s){ return String(s == null ? '' : s).replace(/[&<>"']/g, function(c){ return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]; }); }
function fmt(s, o){ return String(s).replace(/\{(\w+)\}/g, function(m, k){ return k in o ? o[k] : m; }); }
function here(r){
  var b = document.body || {}, d = b.dataset || {};
  if (d.kit === r.kit && document.getElementById('icBar')) return true;     // its own post kit page: the bar says it
  if (d.bigKit === r.kit) return true;                                      // its big ideas page
  return window.__ideasHold === r.kit;                                      // the New post kit box says it
}
function seen(kit){
  gone[kit] = true;
  try { fetch('/ideas', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({action: 'seen', kit: kit})}); } catch (e) {}
}
function draw(list){
  var r = null;
  for (var i = 0; i < list.length; i++) if (!gone[list[i].kit] && !here(list[i])) { r = list[i]; break; }
  var el = document.getElementById('idnNote');
  if (!r) { if (el) el.remove(); shown = null; return; }
  if (el && shown === r.kit + '|' + r.count) return;
  if (!document.getElementById('idnCss')) { var st = document.createElement('style'); st.id = 'idnCss'; st.textContent = CSS; document.head.appendChild(st); }
  if (el) el.remove();
  el = document.createElement('div'); el.className = 'idn'; el.id = 'idnNote'; el.setAttribute('role', 'status');
  el.innerHTML = '<button class="x" type="button" aria-label="' + esc(W.note_x) + '">×</button><p class="ak">' + esc(W.ak_eyebrow) + '</p>'
    + '<b><span>✓</span> ' + esc(fmt(r.count === 1 ? W.ready_1 : W.ready_n, {n: r.count, short: r.short})) + '</b>'
    + '<div class="im">' + r.photos.map(function(u){ return '<img src="' + esc(u) + '" alt="">'; }).join('') + '</div>'
    + '<a href="' + esc(r.go) + '">' + esc(W.note_go) + '</a><small>' + esc(fmt(W.note_small, {short: r.short})) + '</small>';
  el.querySelector('.x').onclick = function(){ seen(r.kit); el.remove(); shown = null; };
  el.querySelector('a').onclick = function(){ gone[r.kit] = true; };      // the big ideas page marks it seen when it opens
  document.body.appendChild(el); shown = r.kit + '|' + r.count;
}
function look(){
  if (document.hidden) return;
  fetch('/ideas-ready', {cache: 'no-store'}).then(function(r){ return r.ok ? r.json() : null; })
    .then(function(j){ if (j && j.ok) draw(j.ready || []); }, function(){});
}
window.__ideasNoteLook = look;
if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', look); else look();
setInterval(look, 5000);
document.addEventListener('visibilitychange', function(){ if (!document.hidden) look(); });
})();
"""
NOTE_JS = NOTE_JS.replace("__WORDS__", json.dumps({k: ideas.WORDS[k] for k in ("note_x", "ak_eyebrow", "ready_1", "ready_n", "note_go", "note_small")}, ensure_ascii=True))


def note_tag(inline=False):
    """What the page server adds before </body> on every page it sends (posting_queue.py). inline: the script itself,
    for a page whose Content-Security-Policy allows only inline scripts (the designer's), so that CSP stays as it is."""
    if inline:
        return "<script>" + NOTE_JS.replace("</", "<\\/") + "</script>"
    return "<script src='/ideas-note.js' defer></script>"


# ---------- round 13: the big ideas page of one shoot (flow-4) ----------
# Her Katie round 8 design (the "Ideas for Naya" page), with the shoot's real ideas: big photo cards (the idea's own
# "cover" when it has one), the kind and the feeling, the why, the circle to tick, Example photos; Trending under them;
# Put them on my calendar, "When should they go out?", and then the calendar, with "They're on your calendar as
# drafts. Tap any one to open it." (no drafts question). At /shoot-ideas?kit=<the kit's folder name>.

BIG_CSS = r"""
.crumb a{color:var(--ink)}
.idea .oncal{font:700 12px/1.3 "Helvetica Neue",Helvetica,Arial,sans-serif;color:#2F7D4F;text-decoration:none}
.idea .onrow{display:flex;align-items:center;justify-content:space-between;gap:10px;margin:0 0 6px}
.idea .openit{font:700 13px/1 "Helvetica Neue",Helvetica,Arial,sans-serif;color:#fff;background:#16161A;padding:8px 14px;text-decoration:none;white-space:nowrap}
.idea.placed{cursor:pointer}
.idea.placed .tick{background:#2F7D4F;border-color:#2F7D4F;color:#fff}
.none{color:var(--ink-2);font-size:16px;margin:10px 0 30px}
.bar{z-index:40}.ask{z-index:50}.toast{z-index:60}
#calgo{text-decoration:none;white-space:nowrap}#calgo[hidden],#go[hidden]{display:none}#count{max-width:760px}
/* v40 (Nicole, Dec 8): reels and stories play in their picture, carousels swipe */
.idea .pic{overflow:hidden}
.idea .rp{position:absolute;inset:0;z-index:1;cursor:pointer}
.idea .rp img,.idea .rp video{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;opacity:0}
.idea .rp img.on,.idea .rp video.on{opacity:1}
.idea .rp .vtag{position:absolute;left:8px;top:8px;z-index:3;background:rgba(0,0,0,.55);color:#fff;font:700 10px/1 var(--sans);padding:4px 6px;letter-spacing:.04em}
.idea .rp .vtag:empty{display:none}
.idea .rp .cap{position:absolute;left:9%;right:9%;top:50%;transform:translateY(-50%);text-align:center;color:#fff;font:700 18px/1.15 "Helvetica Neue",Helvetica,Arial,sans-serif;text-shadow:0 1px 10px rgba(0,0,0,.6);z-index:3}
.idea .rp .bars{position:absolute;top:6px;left:6px;right:6px;display:flex;gap:3px;z-index:3}.idea .rp .bars i{flex:1;height:2.5px;background:rgba(255,255,255,.4)}.idea .rp .bars i.d{background:#fff}
.idea .pp{position:absolute;left:10px;bottom:10px;z-index:5;width:34px;height:34px;border-radius:50%;background:rgba(22,22,26,.6);color:#fff;font:13px "Helvetica Neue",Helvetica,Arial,sans-serif;display:flex;align-items:center;justify-content:center;pointer-events:none}
.idea .tick{z-index:6}
.idea .car{position:absolute;inset:0;display:flex;overflow-x:auto;scroll-snap-type:x mandatory;scrollbar-width:none;background:#fff;z-index:1}
/* v41: the design as it will be made, slide by slide (the designer's own positions) */
.idea .car.dz{background:#1b1b1b}
.idea .car.dz.st{left:50%;right:auto;width:auto;height:100%;aspect-ratio:9/16;transform:translateX(-50%)}
.idea .dstrip{position:relative;flex:0 0 auto;height:100%}
.idea .car .sl.dsl{padding:0;display:block;overflow:hidden}.idea .car .sl.dsl img{width:calc(100% + 2px);height:calc(100% + 2px);margin:-1px;object-fit:cover;display:block}
.idea .car:has(.dsl){background:transparent}   /* v41: no thin line where a slide meets the card's edge */
/* v41 (Nicole, Dec 14): a story is shown whole, tall, with gray around it, so it reads as a story and nothing is trimmed */
.idea .car.dst,.idea .car.dst .sl.dsl{background:#d9d5ce}.idea .car.dst .sl.dsl img{object-fit:contain}
.idea .dstrip .snp{position:absolute;top:0;bottom:0;scroll-snap-align:start}
.idea .dstrip .blk{position:absolute;background-size:cover;background-repeat:no-repeat}
.idea .car::-webkit-scrollbar{display:none}
.idea .car .sl{flex:0 0 100%;scroll-snap-align:start;position:relative;overflow:hidden;background:#fff;display:grid;gap:4px}
.idea .car .sl.n2{grid-template-columns:1fr 1fr;padding:4px}.idea .car .sl.n3{grid-template-columns:1fr 1fr 1fr;padding:4px}.idea .car .sl.n4{grid-template-columns:1fr 1fr;grid-template-rows:1fr 1fr;padding:4px}
.idea .car .sl img{width:100%;height:100%;object-fit:cover;display:block;min-height:0}
.idea .dots{position:absolute;bottom:9px;left:0;right:0;display:flex;justify-content:center;gap:5px;pointer-events:none;z-index:3}
.idea .dots b{width:6px;height:6px;border-radius:50%;background:rgba(255,255,255,.55);box-shadow:0 0 2px rgba(0,0,0,.4)}.idea .dots b.on{background:#fff}
.idea .arw{position:absolute;top:50%;transform:translateY(-50%);width:28px;height:28px;border-radius:50%;border:0;background:rgba(255,255,255,.88);font:16px "Helvetica Neue",Helvetica,Arial,sans-serif;cursor:pointer;display:flex;align-items:center;justify-content:center;z-index:4}
.idea .arw.l{left:8px}.idea .arw.r{right:8px}
.idea .cnote{font-size:13px;line-height:1.35;color:var(--ink-2);font-style:italic}
.idea .oslbl{font-size:11px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:var(--ink-2)}
.idea .os{background:#fff;border-left:3px solid var(--orange);padding:7px 9px;font-size:13.5px;line-height:1.4;color:var(--ink)}
.idea .os i{font-style:normal;display:block}
.idea .snd2{font-size:12.5px;color:var(--ink-2)}
.tag.tr{border-color:var(--orange);color:var(--orange)}
.trline{margin-top:14px;max-width:640px}.trline p{font-size:13px;color:var(--ink-2);margin:0 0 4px}
.copyline{display:flex;gap:8px;margin:6px 0 10px}.copyline code{flex:1;background:#fff;border:1.5px solid var(--ink);padding:11px 12px;font:15px "Helvetica Neue",Helvetica,Arial,sans-serif}
"""

BIG_JS = r"""
(function(){
  'use strict';
  const W = JSON.parse(document.getElementById('big-words').textContent);
  const KIT = document.body.dataset.bigKit;
  let S = JSON.parse(document.getElementById('big-data').textContent);
  const OPEN = new Set(), TOPEN = new Set();
  const $ = id => document.getElementById(id);
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const enc = s => encodeURIComponent(s).replace(/['()]/g, c => '%' + c.charCodeAt(0).toString(16).toUpperCase());
  const ph = (n, z) => '/kit-photo?kit=' + enc(KIT) + '&n=' + n + '&size=' + (z || 's');
  const fmt = (s, o) => String(s).replace(/\{(\w+)\}/g, (m, k) => (k in o ? o[k] : m));
  const dayw = iso => { const [y, m, d] = iso.split('-').map(Number); return new Date(y, m - 1, d).toLocaleDateString('en-US', {weekday:'short', month:'short', day:'numeric'}).replace(',', ''); };
  function toast(s){ const t = $('toast'); t.textContent = s; t.style.display = 'block'; clearTimeout(toast.t); toast.t = setTimeout(() => t.style.display = 'none', 2600); }
  async function post(body){
    try { const r = await fetch('/ideas', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(Object.assign({kit: KIT}, body))});
          const j = await r.json(); if (!j.ok) { toast(j.words || W.didnt); return null; } return j; }
    catch (e) { toast(W.didnt); return null; }
  }
  const ideasOnly = () => S.ideas.filter(x => x.kind !== 'trend');
  function drawIdeas(){
    const g = $('ideas'); g.innerHTML = '';
    const xs = ideasOnly();
    $('none').hidden = !!xs.length;
    xs.forEach(d => {
      const on = !!d.picked && !d.on;
      const go = `/idea-open?kit=${encodeURIComponent(KIT)}&idea=${encodeURIComponent(d.id)}`;   // round 22: what a calendar tap opens
      const el = document.createElement('div'); el.className = 'idea' + (on ? ' on' : '') + (d.on ? ' placed' : '') + (OPEN.has(d.id) ? ' open' : '');
      const tick = `<div class="tick">${on || d.on ? '✓' : ''}</div>`;
      let pic;
      // v40 (Nicole, Dec 8): a reel or stories plays in its picture (a tap plays, a tap pauses), a carousel swipes;
      // ideas to film keep their card and their Example photos
      // v41 (Nicole, Dec 14): stories swipe like a carousel, one story at a time, never play by themselves
      const flips = d.kind === 'carousel' || d.kind === 'stories';
      const plays = !d.film && !flips && ((d.photos || []).length > 1 || (d.clips || []).length > 0), swipes = !d.film && flips && (d.photos || []).length > 1;
      if (d.film) pic = `<div class="pic film"><div><span class="cam">${d.kind === 'voice' ? '🎙️' : '🎥'}</span>${esc(d.kind === 'voice' ? W.record_pic : W.film_pic)}</div>${tick}</div>`;
      else if (swipes && d.dcard && d.dcard.urls && d.dcard.urls.length) {
        // v41: each slide of the design, drawn as it will be made, filling the card edge to edge
        pic = `<div class="pic"><div class="car${d.kind === 'stories' ? ' dst' : ''}">${d.dcard.urls.map(u => `<div class="sl dsl"><img src="${esc(u)}" alt="" loading="lazy"></div>`).join('')}</div>`
          + `<button class="arw l" type="button" aria-label="Back">‹</button><button class="arw r" type="button" aria-label="Next">›</button><div class="dots">${d.dcard.urls.map((_, i) => `<b class="${i ? '' : 'on'}"></b>`).join('')}</div>${tick}</div>`; }
      else if (false) {            // (v41 first try: the design drawn by the page; replaced by the slides drawn as pictures)
        // v41: the design it will be made with: one long strip of slides, each photo in its frame as the designer puts it
        const D = d.dstate, n = D.slides, W_ = D.w * n;
        const blk = D.blocks.map(b => `<div class="blk" data-bd="${+b.bd || 0}" data-bc="${esc(b.bc || '')}" style="left:${b.x / W_ * 100}%;top:${b.y / D.h * 100}%;width:${b.w / W_ * 100}%;height:${b.h / D.h * 100}%;background-image:url('${ph(b.n)}');background-position:${(b.ox ?? 0.5) * 100}% ${(b.oy ?? 0.5) * 100}%"></div>`).join('');
        const snp = Array.from({length: n}, (_, i) => `<i class="snp" style="left:${i / n * 100}%;width:${100 / n}%"></i>`).join('');
        pic = `<div class="pic"><div class="car dz${d.kind === 'stories' ? ' st' : ''}"><div class="dstrip" style="width:${n * 100}%;background:${esc(D.bg || '#fff')}">${snp}${blk}</div></div>`
          + `<button class="arw l" type="button" aria-label="Back">‹</button><button class="arw r" type="button" aria-label="Next">›</button><div class="dots">${Array.from({length: n}, (_, i) => `<b class="${i ? '' : 'on'}"></b>`).join('')}</div>${tick}</div>`; }
      else if (swipes) { const sl = slidesOf(d);
        pic = `<div class="pic"><div class="car">${sl.map(g2 => `<div class="sl n${Math.min(4, g2.length)}">${g2.slice(0, 4).map(n => `<img src="${ph(n)}" alt="" loading="lazy">`).join('')}</div>`).join('')}</div>`
          + `<button class="arw l" type="button" aria-label="Back">‹</button><button class="arw r" type="button" aria-label="Next">›</button><div class="dots">${sl.map((_, i) => `<b class="${i ? '' : 'on'}"></b>`).join('')}</div>${tick}</div>`; }
      else if (plays) pic = `<div class="pic" style="background-image:url('${ph(d.cover || d.photos[0])}')"><div class="rp">`
          // v41 (Nicole, Dec 14): the shoot's own clips play first, then the photos, each marked Video or Photo
          + (d.clips || []).map(c => `<video muted playsinline preload="metadata" data-s="${+c.s || 0}" data-e="${+c.e || 0}" data-i="${Number.isInteger(c.i) ? c.i : ''}" src="${esc(c.u)}#t=${+c.s || 0},${+c.e || 0}"></video>`).join('')
          + `${(d.kind === 'broll' && d.clips && d.clips.length ? [] : d.photos).map(n => `<img src="${ph(n)}" alt="" loading="lazy">`).join('')}`   // v41: B-roll is only its videos
          + (d.kind === 'stories' ? `<div class="bars">${d.photos.map(() => '<i></i>').join('')}</div>` : '') + `<div class="cap"></div></div><span class="pp" aria-hidden="true">▶</span>${tick}</div>`;
      else if (d.cover2) pic = `<div class="pic"><div class="half" style="background-image:url('${ph(d.cover)}')"></div><div class="half" style="background-image:url('${ph(d.cover2)}')"></div>${tick}</div>`;
      else pic = `<div class="pic" style="background-image:url('${ph(d.cover || (d.photos || [])[0])}')">${tick}</div>`;
      const lines = [...new Set((d.text || []).map(w => w.text))];
      el.innerHTML = pic + `<div class="tx"><div class="tags"><span class="tag ${d.film ? 'film' : ''}">${esc(d.tag)}</span>${d.feel ? `<span class="tag feel">${esc(d.feel)}</span>` : ''}${d.trend ? `<span class="tag tr">${esc(fmt(W.trend_tag, {t: d.trend}))}</span>` : ''}</div>`
        + (d.on ? `<div class="onrow"><a class="oncal" href="${go}">${esc(fmt(W.on_cal, {day: dayw(d.on)}))}</a><a class="openit" href="${go}">${esc(W.open_idea)}</a></div>` : '')   // round 22
        + `<h3>${esc(d.title)}</h3>` + (swipes ? `<div class="cnote">${esc(d.dcard ? (d.kind === 'stories' ? W.dsnote : W.dcnote) : (d.kind === 'stories' ? W.snote : W.cnote))}</div>` : (plays && (d.kind === 'photos' || d.kind === 'trend')) ? `<div class="cnote">${esc(W.rnote)}</div>` : (plays && d.clips && d.clips.length) ? `<div class="cnote">${esc(d.kind === 'broll' ? W.bnote : W.vnote)}</div>` : '') + `<p>${esc(d.why)}</p>`
        + (lines.length ? `<div class="oslbl">${esc(W.on_screen)}</div><div class="os">${lines.map(t => `<i>“${esc(t)}”</i>`).join('')}</div>` : '')
        + (d.sound ? `<div class="snd2">♪ ${esc(d.sound)}</div>` : '')
        + ((d.photos || []).length && !plays && !swipes ? `<button class="see" type="button">${esc(W.see)}</button><div class="strip">${OPEN.has(d.id) ? d.photos.map(n => `<img src="${ph(n)}" alt="" loading="lazy">`).join('') : ''}</div>` : '')
        + `</div>`;
      if (d.on) el.ondblclick = e => { if (!e.target.closest('a')) location.href = go; };     // round 22: a double-click opens it
      el.onclick = async e => {
        if (e.target.closest('a')) return;
        if (e.target.closest('.rp, .car, .arw')) return;          // v40: the picture is for watching and swiping, never picking
        if (e.target.closest('.see')) { OPEN.has(d.id) ? OPEN.delete(d.id) : OPEN.add(d.id); drawIdeas(); return; }
        if (e.target.closest('.strip') || d.on) return;
        d.picked = !d.picked; drawIdeas(); bar();
        const j = await post({action: d.picked ? 'pick' : 'unpick', id: d.id}); if (j && j.state) { S = j.state; drawAll(); }
      };
      g.append(el);
      if (plays) player(el, d); else if (swipes) swiper(el);
    });
  }
  // v40: a carousel's slides (its design's grouping when it has one), a reel's play
  function slidesOf(d){
    // v41 (Nicole, Dec 14: "it's just showing the photos in order"): a card shows the photos one to a slide, in order,
    // never the layout; the carousel designer lays them out when it's made
    if (d.kind === 'stories' || d.kind === 'carousel') return d.photos.map(n => [n]);
    if (Array.isArray(d.design) && d.design.length) { const out = d.design.map(p => (p.photos || []).filter(n => typeof n === 'number')).filter(x => x.length); if (out.length) return out; }
    return d.photos.map(n => [n]);
  }
  function swiper(el){
    // v41: a design's white borders, drawn at the card's own size
    el.querySelectorAll('.dstrip .blk').forEach(b => { const bw = +b.dataset.bd || 0; if (!bw || !b.dataset.bc) return;
      const s = el.querySelector('.car').clientWidth / ((el.querySelector('.car').classList.contains('st')) ? 1080 : 1080);
      b.style.boxShadow = `inset 0 0 0 ${Math.max(1, Math.round(bw * s))}px ${b.dataset.bc}`; });
    const car = el.querySelector('.car'), dots = [...el.querySelectorAll('.dots b')], at = () => Math.round(car.scrollLeft / car.clientWidth);
    car.addEventListener('scroll', () => { const i = at(); dots.forEach((x, k) => x.classList.toggle('on', k === i)); }, {passive: true});
    el.querySelector('.arw.l').onclick = e => { e.stopPropagation(); car.scrollTo({left: (at() - 1) * car.clientWidth, behavior: 'smooth'}); };
    el.querySelector('.arw.r').onclick = e => { e.stopPropagation(); const n = at() + 1 >= dots.length ? 0 : at() + 1; car.scrollTo({left: n * car.clientWidth, behavior: 'smooth'}); };
  }
  function player(el, d){
    const rp = el.querySelector('.rp'), els = [...rp.querySelectorAll('video, img')], cap = rp.querySelector('.cap'), bars = [...rp.querySelectorAll('.bars i')], pp = el.querySelector('.pp');
    const vt = rp.querySelector('.vtag'), nv = rp.querySelectorAll('video').length;       // v41: clips first, then photos
    const mk = {}; String(d.marks || '').split(',').forEach(t => { const m = t.trim().match(/^(\d+)([+-]?)$/); if (m) mk[+m[1]] = m[2]; });
    const story = d.kind === 'stories', BEAT = 0.5;
    // v42: a line can sit on the clips too (ca..cb), as well as on the photos after them (a..b)
    // ours (v42): a clip's own place in the idea (data-i), not its place on the card: a clip left off the card (its
    // video gone, its drive away) never moves a line onto the clip after it
    const wordAt = k => { if (k < nv) { const ci = els[k].dataset.i === '' || els[k].dataset.i === undefined ? k : +els[k].dataset.i;
        const c = (d.text || []).find(w => w.ca !== undefined && ci >= w.ca && ci <= w.cb); return c ? c.text : ''; }
      k -= nv; const w = (d.text || []).find(w => w.a !== undefined && k >= w.a && k <= w.b); return w ? w.text : ''; };
    const dur = k => { if (k < nv) { const v = els[k]; return Math.max(0.5, (+v.dataset.e || 0) - (+v.dataset.s || 0)); }
      k -= nv; return story ? 1.6 : (mk[d.photos[k]] === '+' ? BEAT * 2.2 : mk[d.photos[k]] === '-' ? BEAT * 0.7 : BEAT * 1.3); };
    let i = -1, t = null, playing = false;
    function show(k){
      els.forEach((m, j) => { m.classList.toggle('on', j === k);
        if (m.tagName === 'VIDEO') { if (j === k) { try { m.currentTime = +m.dataset.s || 0; } catch (e) {} m.play().catch(() => {}); } else m.pause(); } });
      if (vt) vt.textContent = k < 0 ? '' : (k < nv ? W.v_video : W.v_photo);
      if (k < 0) { bars.forEach(b => b.classList.remove('d')); const w0 = wordAt(0); if (w0) els[0].classList.add('on'); cap.textContent = w0;
        if (nv) { const v0 = els[0]; v0.classList.add('on'); v0.pause(); const at0 = () => { try { v0.currentTime = +v0.dataset.s || 0; } catch (e) {} };   // v41: a card with videos opens on its first one
          if (v0.readyState >= 1) at0(); else v0.addEventListener('loadedmetadata', at0, {once: true}); if (vt) vt.textContent = W.v_video; }
        return; }
      cap.textContent = wordAt(k); bars.forEach((b, j) => b.classList.toggle('d', j <= k));
    }
    function stop(){ playing = false; clearTimeout(t); i = -1; show(-1); pp.textContent = '▶'; }
    function step(){ if (!playing) return; i += 1; if (i >= els.length) { stop(); return; }
      if (i < nv && els[i].error) { step(); return; }        // v41: a clip whose small copy isn't made yet: on to the next
      show(i); t = setTimeout(step, dur(i) * 1000); }
    rp.addEventListener('click', e => { e.stopPropagation(); if (playing) { playing = false; clearTimeout(t); pp.textContent = '▶'; } else { playing = true; pp.textContent = '❚❚'; if (i >= 0) t = setTimeout(step, 700); else step(); } });
    show(-1);
  }
  function drawTrends(){
    const g = $('trends'); g.innerHTML = '';
    $('trNone').hidden = !!S.trends.length;
    S.trends.forEach(t => {
      const on = !!t.picked;
      const el = document.createElement('div'); el.className = 'tcard' + (on ? ' on' : '') + (TOPEN.has(t.id) ? ' open' : '');
      el.innerHTML = `<div class="tick">${on ? '✓' : ''}</div><div class="what">${esc(t.what)}</div><h3>${esc(t.title)}</h3>
        <div class="snd"><b>${esc(W.t_sound)}</b>${esc(t.sound)}</div><p>${esc(t.how)}</p>
        <div class="mk"><b>${esc(W.t_make)}</b>${esc(t.make)}</div>
        ${t.words ? `<div class="mk"><b>${esc(W.t_words)}</b>${esc(t.words)}</div>` : ''}
        ${t.getsound ? `<div class="mk"><b>${esc(W.t_get)}</b>${esc(t.getsound)}</div>` : ''}
        ${t.steps && t.steps.length ? `<button class="see" type="button">${esc(TOPEN.has(t.id) ? W.t_steps_hide : W.t_steps_open)}</button>
        <ol class="steps">${t.steps.map(x => `<li>${esc(x)}</li>`).join('')}</ol>` : ''}
        <div class="fade" style="margin-top:10px">${esc(t.lasts)}</div>
        <div class="src">${esc(fmt(W.t_seen, {date: t.seen_words}))} · <a href="${esc(t.url)}" target="_blank" rel="noopener">${esc(t.source)}</a></div>`;
      el.onclick = async e => {
        if (e.target.closest('a')) return;
        if (e.target.closest('.see')) { TOPEN.has(t.id) ? TOPEN.delete(t.id) : TOPEN.add(t.id); drawTrends(); return; }
        if (e.target.closest('.steps') || t.on) return;
        t.picked = !t.picked; drawTrends(); bar();
        const j = await post({action: t.picked ? 'pick' : 'unpick', id: t.id}); if (j && j.state) { S = j.state; drawAll(); }
      };
      g.append(el);
    });
  }
  function waiting(){ return S.ideas.filter(x => x.picked && !x.on).length + S.trends.filter(t => t.picked && !t.on && !S.ideas.some(x => x.kind === 'trend' && x.trend && x.trend.id === t.id)).length; }
  let PLACED = null;
  function bar(){ const n = waiting();
    if (n > 0) PLACED = null;
    $('bar').classList.toggle('show', n > 0 || !!PLACED); $('go').hidden = !n; $('calgo').hidden = !PLACED || n > 0;
    $('count').textContent = PLACED && !n ? PLACED.said : n === 1 ? W.picked_1 : fmt(W.picked_n, {n});
    if (PLACED) $('calgo').href = PLACED.go; }
  function drawAll(){ drawIdeas(); drawTrends(); bar(); }
  $('go').onclick = () => {
    const n = S.ideas.filter(x => x.picked && !x.on && x.kind !== 'trend').length || waiting();
    $('askH').textContent = fmt(W.when_h, {n});
    $('soonSay').textContent = fmt(W.soon_s, {n});
    $('spreadB').textContent = fmt(W.spread_b, {w: Math.round(Math.max(14, Math.min(35, Math.ceil(n / 1.5) * 7)) / 7)});
    $('ask').classList.add('show');
  };
  $('ask').onclick = e => { if (e.target.id === 'ask') $('ask').classList.remove('show'); };
  document.addEventListener('keydown', e => { if (e.key === 'Escape') $('ask').classList.remove('show'); });
  document.querySelectorAll('#ask .opt').forEach(b => b.onclick = async () => {
    document.querySelectorAll('#ask .opt').forEach(x => x.disabled = true);
    const j = await post({action: 'place', how: b.dataset.w});
    document.querySelectorAll('#ask .opt').forEach(x => x.disabled = false);
    $('ask').classList.remove('show');
    // round 20 (Nicole, Dec 4): placed, the calendar opens straight away, in this tab, on the week the first one landed
    // (the server's go: /calendar?...&first=<that Monday>, with the note over it). Nothing placed: the note stays here.
    if (j && j.ok && j.placed > 0 && j.go) { location.href = j.go; return; }
    if (j && j.ok) { PLACED = {said: j.words + ' ' + W.on_cal_drafts, go: j.go || '/calendar'};
      try { const r = await fetch('/ideas-state?kit=' + encodeURIComponent(KIT), {cache: 'no-store'}); if (r.ok) S = await r.json(); } catch (e) {}
      drawAll(); }
  });
  drawAll();
  setInterval(async () => {
    if (document.hidden) return;
    try { const r = await fetch('/ideas-state?kit=' + encodeURIComponent(KIT), {cache: 'no-store'}); if (!r.ok) return;
          const j = await r.json(); if (j && j.stamp && j.stamp !== S.stamp) { S = j; drawAll(); } } catch (e) {}
  }, 4000);
})();
"""


def big_page_html(kit):
    """The big ideas page of one shoot (round 13, flow-4)."""
    import brand
    import ideas_look
    import look
    import this_computer
    st = ideas.kit_state(kit)
    w = kit_words(kit)
    e = html.escape
    short = st["short"]
    name = brand.own_name() or brand.PRODUCT
    when = this_computer.strftime(ideas.today(), "%A, %B %-d")
    from urllib.parse import quote
    kit_url = f"/content/{quote(kit.name)}/{quote('Post kit.html')}"
    return ("<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>{e(brand.title(w['big_title'].format(short=short)))}</title><style>{look.font_css()}{ideas_look.css()}{BIG_CSS}</style></head>"
            f"<body data-big-kit='{e(kit.name)}'><div class='wrap'>"
            f"<div class='top'><span><b>{e(name.upper())}</b> {e(brand.MAKER)}</span><span>{e(when)}</span></div>"
            f"<div class='crumb'><a href='/home'>{e(w['home'])}</a> · <a href='/make-posts'>{e(w['post_kits'])}</a> · <a href='{e(kit_url)}'>{e(short)}</a></div>"
            f"<h1>{e(w['h_a'])} <span>{e(w['big_h_b'].format(short=short))}</span></h1>"
            f"<p class='lede'>{e(w['lede'].format(what=w['what']))}</p>"
            f"<p class='none' id='none' hidden>{e(w['big_none'])}</p>"
            "<div class='grid' id='ideas'></div>"
            f"<section class='trend'><h2>{e(w['trend_a'])} <span>{e(w['trend_b'])}</span></h2>"
            f"<p class='tnote'>{e(w['trend_note'].format(week=st['week']))}</p><div class='tgrid' id='trends'></div>"
            f"<div class='trline' id='trNone' hidden><p>{e(w['trend_none'])}</p><div class='copyline'><code>{e(w['trend_line'])}</code></div></div></section>"
            "</div>"
            f"<div class='bar' id='bar'><span id='count'></span><button class='btn' id='go' type='button'>{e(w['go'])}</button>"
            f"<a class='btn' id='calgo' href='/calendar' hidden>{e(w['open_cal'])}</a></div>"
            f"<div class='ask' id='ask'><div class='box'><h3 id='askH'></h3><p>{e(w['when_say'])}</p>"
            f"<button class='opt' data-w='soon' type='button'><b>{e(w['soon_b'])}</b><span id='soonSay'></span></button>"
            f"<button class='opt' data-w='spread' type='button'><b id='spreadB'></b><span>{e(w['spread_s'])}</span></button></div></div>"
            "<div class='toast' id='toast'></div>"
            f"<script type='application/json' id='big-data'>{_json_script(st)}</script>"
            f"<script type='application/json' id='big-words'>{_json_script(w)}</script><script>{BIG_JS}</script><script>{STRIP_JS}</script></body></html>")
