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
#ideas .idc .ic-tk{width:24px;height:24px;border-radius:50%;border:1.5px solid #16161A;display:grid;place-items:center;cursor:pointer;font:700 13px/1 "Helvetica Neue",Helvetica,Arial,sans-serif;color:#fff}
#ideas .idc .ic-tk.ic-picked{background:#D9603A;border-color:#D9603A}
#ideas .idc .ic-strip{display:flex;gap:4px;overflow-x:auto;padding:8px 14px 10px 78px;background:#F5F3EF;border-bottom:1px solid #E4DFD6}
#ideas .idc .ic-strip img{height:74px;flex:0 0 auto}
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
    const right = d.on ? `<a class="ic-on" href="/idea-open?kit=${encodeURIComponent(KIT)}&idea=${encodeURIComponent(d.id)}">${esc(fmt(W.on_cal_short, {day: dayw(d.on)}))}</a>`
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
    if (!S.trends.length) { tr.innerHTML = `<span class="ic-tl">${esc(W.tr_h)}</span><span class="ic-fl">${esc(W.tr_none_short)}</span><button class="ic-tsee" type="button" id="trCopy">${esc(W.tr_copy)}</button>`;
      $('trCopy').onclick = async () => { const b = $('trCopy'); const ok = await copyText(W.trend_line);
        if (ok) b.textContent = W.copied;
        S.making_trends = true; drawAll(); post({action: 'asked', what: 'trends'});
        if (!ok) byHand($('icTr'), W.trend_line); };     // ours (v38 fix): copied by hand, the sign still starts (under the row, so a redraw keeps it)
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
    const bh = $('mkIdeas').nextElementSibling; if (bh && bh.classList.contains('byhand')) bh.hidden = !S.making_ideas;   // ours (v38 fix)
    const bt = $('icTr').nextElementSibling; if (bt && bt.classList.contains('byhand')) bt.hidden = !S.making_trends || !!S.trends.length;   // ours (v38 fix): the trends' copy-by-hand line goes once they arrive
    if (S.unreadable === 'ideas') { $('idc').hidden = true; $('askIdeas').hidden = true; $('mkIdeas').hidden = true; bar(); return; }
    // before there are ideas: the slim card (or the "being made" sign); with ideas: the list
    $('idc').hidden = !n;
    $('askIdeas').hidden = !!n || !!S.making_ideas;
    $('mkIdeas').hidden = !S.making_ideas;
    if (n) { drawList(); drawTrendRow(); drawTrends(); }
    bar();
  }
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
    if (what === 'ideas') S.making_ideas = true; else S.making_trends = true; drawAll();
    post({action: 'asked', what});
    // ours (v38 fix): a Copy that didn't work still starts the sign; the line to copy by hand stays where it can be seen
    if (!ok) { if (what === 'ideas') byHand($('mkIdeas'), code.textContent); else byHand(b, code.textContent, code); } });
  // the pop-up right after the post kit is made (once per kit; Nicole, Dec 3); ?ask=ideas shows it on any kit (to look at it)
  const kp = $('kp');
  if (live && (S.popup || new URLSearchParams(location.search).get('ask') === 'ideas')) setTimeout(() => { kp.hidden = false; }, 400);
  $('kpCp').onclick = async () => { const code = $('kpLine');
    const ok = await copyText(code.textContent);
    S.making_ideas = true; drawAll(); post({action: 'popup', how: 'copy'});    // ours (v38 fix): answered, copied by hand or not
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
    return w


def kit_section(kit):
    """(the section's HTML, its CSS, its scripts) for the post kit page (kit.py build_page): her mock-up's "Ideas for
    <first name>'s shoot." and "Trending right now.", its bar, its question and its "Ideas you didn't pick", in the
    mock-up's own look. The cards are drawn by the script from the state it carries, and asked again every few seconds."""
    st = ideas.kit_state(kit)
    w = kit_words(kit)
    e = html.escape
    short = st["short"]
    html_ = ("<section id='ideas'><div id='ideasRoot'>"
             f"<p class='ic-unread' id='icUnread' hidden>{e(w['unread'])}</p>"     # ours (v38 fix)
             # with ideas: her condensed list (Dec 3)
             "<div class='idc' id='idc' hidden><div class='ic-hd'><div>"
             f"<p class='ic-ak'>{e(w['ak_eyebrow'])}</p><h2 id='icH'></h2><p class='ic-sub' id='icSub'></p></div>"
             f"<a class='ic-cal' href='/calendar'>{e(w['ic_cal'])}</a></div>"
             "<div class='ic-list' id='icList'></div><button class='ic-all' id='icAll' type='button' hidden></button>"
             "<div class='ic-tr' id='icTr'></div>"
             f"<section class='trend' id='trFull' hidden><h2>{e(w['trend_a'])} <span>{e(w['trend_b'])}</span></h2>"
             f"<p class='tnote'>{e(w['trend_note'].format(week=st['week']))}</p><div class='tgrid' id='trends'></div>"
             f"<div class='trline'><p>{e(w['trend_again'])}</p><div class='copyline'><code id='trLine2'>{e(w['trend_line'])}</code><button class='btn' type='button' data-copy='trLine2'>{e(w['copy'])}</button></div></div>"
             "</section></div>"
             # before there are ideas: the card, slim, under Stories
             f"<div class='askcard slim' id='askIdeas' hidden><p class='ak'>{e(w['ak_eyebrow'])}</p><h2>{e(w['kp_h_a'])} <span>{e(w['kp_h_b'])}</span></h2>"
             f"<p class='al'>{e(w['kp_say'])}</p>"
             f"<div class='copyline'><code id='askLine'>{e(w['ask_line'].format(short=short))}</code><button class='btn' type='button' data-copy='askLine'>{e(w['copy'])}</button></div>"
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
            f"<script type='application/json' id='ideas-words'>{_json_script(w)}</script><script>{KIT_JS}</script>")
    return html_, kit_css(), tail


def footage_line(kit):
    """v38 section 4, with this: while the post kit has no clips, one plain line under its buttons."""
    if ideas.footage_clips(kit):
        return ""
    return f"<p class='ifoot'>{html.escape(ideas.WORDS['footage_line'])}</p>"


# ---------- the posting queue page: Calendar | Grid ----------

CAL_WORDS = {
    # her round 8 mock-up's calendar screen, word for word
    "title_a": "Your posting", "title_b": "calendar.",
    "lede": "Everything going out, from all your shoots. Tap a post to make it or look at it.",
    "home_back": "← Home", "queue_link": "My posting queue →", "cal_link": "Your posting calendar →",
    "tab_cal": "Calendar", "tab_grid": "Grid",
    "k_reel": "Reels", "k_carousel": "Carousels", "k_stories": "Stories", "k_trend": "Trends",
    "s_idea": "Not made yet", "s_draft": "Draft", "s_ready": "Ready", "s_posted": "Posted",
    "today": "Today", "earlier": "‹ Earlier", "later": "Later ›", "this_week": "This week",
    "say": "Drag any post to another day. Tap a post to open it and make it.",
    "handle": "Your grid",      # ours (v38 fix): when neither their grid nor their Brand Homebase gives a name
    "unread": "Your calendar couldn't be read just now. Try again in a moment.",   # ours (v38 fix)
    "copy_by_hand": "Press Command-C (Ctrl-C on a PC) to copy it.",   # ours (v38 fix)
    "gnote": "The newest post sits top left, like your Instagram. Hazy ones aren't made yet. Stories don't show on your grid.",
    "make_now": "Make it now",
    "move_day": "Move to another day",
    "waiting_h": "Ideas waiting, from your shoots",
    "waiting_one": "They stay saved in {short}'s post kit. Whenever you need something to post, add one to your calendar.",
    "waiting_many": "They stay saved in each shoot's post kit. Whenever you need something to post, add one to your calendar.",
    "add": "+ Add to my calendar",
    "drafts_h": "Want me to make drafts of these now?",
    "drafts_say": "I'll pick and order the photos for all {n}, so each one is ready for your song and your look.",
    "drafts_now_b": "Make drafts now", "drafts_now_s": "Recommended. You can change anything after.",
    "drafts_later_b": "I'll make them myself", "drafts_later_s": "They stay on your calendar, not made yet, until you open one.",
    "copy_h": "Copy this into the chat",
    "copy_say": "I'll make all the drafts, and your calendar fills in by itself as each one is done.",
    "copy_line": "Make drafts of my {short} ideas",
    "copy": "Copy", "copied": "Copied",
    "copy_keep": "Keep this page open. You'll see each post turn from hazy to Draft.",
    "done": "Done",
    "posted_toast": "Posted. Nice!",
    "pk_on": "Tap when you've posted it", "pk_off": "Posted. Tap to take it off",
    "moved": "Moved to {day}.",
    "drafted": "Draft made: {title}.",
    "making_draft": "Making your draft…",
    "making_one": "Making your draft…",
    "making_line": "Making your drafts… {done} of {total} done",
    "stalled_line": "Paste the line in the chat to make your drafts.",
    "empty": "Nothing on your calendar yet. Open a post kit and tap the ideas you love, then Put them on my calendar.",
    "didnt": "That didn't save. Try again in a moment.",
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
.cpost.s-idea{opacity:.62;box-shadow:none;outline:1.5px dashed var(--c);outline-offset:-1.5px;background:#FCFBF9}
.cpost.s-idea .ph{filter:grayscale(.55) blur(1.2px);opacity:.75}
.cpost.s-idea .pt{border-top-style:dashed}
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
.tile.cal.s-idea{opacity:.45;outline:2px dashed var(--ink-2);outline-offset:-2px}
.tile.cal.s-idea img{filter:grayscale(.5) blur(1.5px)}
.tile.cal.s-draft{opacity:.82}
.tile.cal .fi{position:absolute;inset:0;background:repeating-linear-gradient(135deg,#E4E0D8 0 10px,#EAE6DF 10px 20px)}
.tile.cal .cst{position:absolute;left:8px;right:8px;bottom:34px;font:600 11.5px/1.25 var(--sans);color:#fff;text-shadow:0 1px 3px rgba(0,0,0,.6);z-index:1;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.tile.cal.s-posted::before{content:"\2713";position:absolute;top:8px;right:8px;width:22px;height:22px;border-radius:50%;background:#2F7D4F;color:#fff;font:700 12px/1 var(--sans);display:grid;place-items:center;z-index:2}
"""

CAL_JS = r"""
(function(){
  // Your posting calendar, its own page: her round 8 mock-up's calendar screen (ideas8.html#calendar), drawn from
  // /calendar-state with the mock-up's own markup (drawCal, drawGrid, nudge, drawMore, askDrafts).
  const W = JSON.parse(document.getElementById('cal-words').textContent);
  let C = JSON.parse(document.getElementById('cal-data').textContent);
  const live = location.protocol.startsWith('http');
  const Q = new URLSearchParams(location.search);
  const $ = id => document.getElementById(id);
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const fmt = (s, o) => String(s).replace(/\{(\w+)\}/g, (m, k) => (k in o ? o[k] : m));
  const pday = k => { const [y, m, d] = k.split('-').map(Number); return new Date(y, m - 1, d); };
  const key = d => d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
  const addDays = (d, n) => { const x = new Date(d); x.setDate(x.getDate() + n); return x; };
  const DAYNAME = k => pday(k).toLocaleDateString('en-US', {weekday:'long', month:'short', day:'numeric'});
  let FIRST = C.first;
  if (/^\d{4}-\d\d-\d\d$/.test(Q.get('first') || '') && Q.get('first') !== C.first) { FIRST = Q.get('first'); setTimeout(() => refresh(true), 0); }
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
    try { const r = await fetch('/calendar-state?first=' + FIRST, {cache:'no-store'}); if (!r.ok) return;
          const j = await r.json(); if (force || j.stamp !== C.stamp) { mark(j); C = j; drawAll(); } } catch (e) {}
  }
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
      (by[k] || []).forEach(p => {
        const past = k < today && (p.stage === 'idea' || p.stage === 'draft');
        const c = document.createElement('div'); c.className = 'post t-' + typeOf(p) + (p.group === 'trend' ? ' new tr' : ' new') + ' s-' + p.stage + (p.flash ? ' flash' : '') + (p.pop ? ' pop' : '');
        c.dataset.id = p.id; c.dataset.move = p.stage === 'posted' ? '' : '1'; p.flash = false; p.pop = false;
        // (v38 fix) reachable by keyboard: a link, Enter opens it
        c.setAttribute('role', 'link'); c.tabIndex = 0; c.setAttribute('aria-label', p.title + ', ' + DAYNAME(p.date) + ', ' + p.words);
        c.addEventListener('keydown', e => { if (e.key === 'Enter' && e.target === c) location.href = p.open; });
        const ph = (p.film || !p.thumb) ? '<div class="ph fi"></div>' : `<div class="ph" style="background-image:url('${esc(p.thumb)}')"></div>`;
        if (p.making) c.classList.add('making');
        const st = p.making ? `<span class="mkspin" aria-hidden="true"></span>${esc(W.making_draft)}` : esc(past ? W.move_day : p.words);
        c.innerHTML = ph + `<div class="pt"><span class="ty">${esc(p.short)}</span><b>${esc(p.title)}</b><span class="st">${st}</span></div>`
          + `<button class="pk" type="button" title="${esc(p.stage === 'posted' ? W.pk_off : W.pk_on)}">✓</button>`;
        // (v38 fix) the posted ✓ also works from a click the pointer didn't make (the keyboard, a screen reader)
        c.querySelector('.pk').addEventListener('click', e => { e.stopPropagation(); if (Date.now() - (D.pkAt || 0) > 800) togglePosted(p); });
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
  async function togglePosted(p){
    if (p.stage !== 'ready' && p.stage !== 'posted') return;
    const on = p.stage !== 'posted'; const j = await send({action: on ? 'posted' : 'unposted', id: p.id});
    if (j) { mark(j.cal); C = Object.assign(j.cal, {first: C.first, waiting: C.waiting}); const q = C.posts.find(x => x.id === p.id); if (q && on) q.pop = true; drawAll(); refresh(true); if (on) toast(W.posted_toast); }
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
  function making(){
    const el = $('making'); if (!el) return;
    const ls = C.making || [];
    el.innerHTML = ls.map(x => x.state === 'making'
      ? `<div class="making-line"><span class="mkspin" aria-hidden="true"></span><span>${esc(fmt(W.making_line, {done: x.done, total: x.total}))}</span></div>`
      : `<div class="making-line quiet"><span>${esc(W.stalled_line)}</span><div class="copyline"><code>${esc(fmt(W.copy_line, {short: String(x.shoot)}))}</code><button class="btn" type="button" data-again="${esc(x.kit)}">${esc(W.copy)}</button></div></div>`).join('');
    el.querySelectorAll('[data-again]').forEach(b => b.onclick = async () => {
      const line = b.previousElementSibling.textContent, ok = await copyText(line);
      if (ok) b.textContent = W.copied; else byHand($('making'), null, line);   // ours (v38 fix): by hand, under the lines, and still asked
      await send({action: 'asked', what: 'drafts', kit: b.dataset.again}); refresh(true); });
  }
  function nudge(){
    const n = $('nudge'), x = C.nudge;
    if (!x) { n.classList.remove('show'); return; }
    n.innerHTML = `<span><b>${esc(x.title)}</b> ${esc(x.rest)}</span><button type="button" id="nGo">${esc(W.make_now)}</button>`;
    n.classList.add('show'); $('nGo').onclick = () => { location.href = x.open; };
  }
  // her "Ideas you didn't pick", on this page "Ideas waiting, from your shoots"
  function drawMore(){
    const left = C.waiting || [], shoots = new Set(left.map(d => d.kit));
    $('more').innerHTML = left.length ? `<h3>${esc(W.waiting_h)}</h3><p class="why" style="margin-top:4px">${esc(shoots.size === 1 ? fmt(W.waiting_one, {short: String(left[0].shoot)}) : W.waiting_many)}</p>
      <div class="lgrid">${left.map(d => `<div class="lcard t-${esc(d.group === 'trend' ? 'reel' : d.group)}"><div class="ph${d.film || !d.thumb ? ' fi' : ''}" ${d.thumb && !d.film ? `style="background-image:url('${esc(d.thumb)}')"` : ''}></div>
      <div><span class="ty">${esc(d.short)}</span><b>${esc(d.title)}</b>${shoots.size > 1 ? `<small class="sh">${esc(d.shoot)}</small>` : ''}<button type="button" data-add="${esc(d.id)}" data-kit="${esc(d.kit)}">${esc(W.add)}</button></div></div>`).join('')}</div>` : '';
    $('more').querySelectorAll('[data-add]').forEach(b => b.onclick = async () => {
      b.disabled = true; const j = await send({action: 'add', kit: b.dataset.kit, id: b.dataset.add});
      if (j) { toast(j.words); refresh(true); } else b.disabled = false; });
  }
  function drawAll(){ drawCal(); drawGrid(); making(); nudge(); drawMore(); $('cempty').hidden = C.posts.length > 0; }
  document.querySelectorAll('.tabs button').forEach(b => b.onclick = () => {
    document.querySelectorAll('.tabs button').forEach(x => x.classList.toggle('on', x === b));
    $('calview').style.display = b.dataset.v === 'cal' ? '' : 'none';
    $('gridview').classList.toggle('show', b.dataset.v === 'grid'); drawGrid();
  });
  $('cEarlier').onclick = () => { FIRST = key(addDays(pday(FIRST), -14)); refresh(true); };
  $('cLater').onclick = () => { FIRST = key(addDays(pday(FIRST), 14)); refresh(true); };
  $('cThis').onclick = () => { const t = pday(C.today); FIRST = key(addDays(t, -((t.getDay() + 6) % 7))); refresh(true); };
  // right after Put them on my calendar: her line over the calendar and "Want me to make drafts of these now?"
  const placed = parseInt(Q.get('placed') || '0', 10), pk = Q.get('kit');
  if (placed > 0 && pk) {
    if (Q.get('said')) $('calsay').textContent = Q.get('said');
    const shootOf = (C.posts.find(p => p.kit === pk && p.idea) || {}).shoot || pk.replace(/^\d{4}-\d\d-\d\d\s+/, '');
    const short = String(shootOf);
    $('dbox').innerHTML = `<h3>${esc(W.drafts_h)}</h3><p>${esc(fmt(W.drafts_say, {n: placed}))}</p>
      <button class="opt" id="dNow" type="button"><b>${esc(W.drafts_now_b)}</b><span>${esc(W.drafts_now_s)}</span></button>
      <button class="opt" id="dLater" type="button"><b>${esc(W.drafts_later_b)}</b><span>${esc(W.drafts_later_s)}</span></button>`;
    setTimeout(() => $('dask').classList.add('show'), 500);
    $('dLater').onclick = () => $('dask').classList.remove('show');
    $('dNow').onclick = () => {
      const line = fmt(W.copy_line, {short});
      $('dbox').innerHTML = `<h3>${esc(W.copy_h)}</h3><p>${esc(W.copy_say)}</p>
        <div class="copyline"><code id="cl">${esc(line)}</code><button class="btn" id="cp" type="button">${esc(W.copy)}</button></div>
        <p class="small2">${esc(W.copy_keep)}</p>
        <button class="btn ghost" id="dDone" type="button" style="width:100%;margin-top:6px">${esc(W.done)}</button>`;
      $('cp').onclick = async () => { if (await copyText(line)) $('cp').textContent = W.copied; else byHand($('cp'), $('cl'));   // ours (v38 fix): still asked
        await send({action: 'asked', what: 'drafts', kit: pk}); refresh(true); };
      $('dDone').onclick = () => $('dask').classList.remove('show');
    };
    const u = new URL(location.href); ['placed', 'kit', 'said'].forEach(k => u.searchParams.delete(k)); history.replaceState(null, '', u);
  }
  $('dask').onclick = e => { if (e.target.id === 'dask') $('dask').classList.remove('show'); };
  drawAll();
  if (live) setInterval(() => { if (!document.hidden) refresh(false); }, 3000);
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
.lcard small.sh{display:block;font-size:11.5px;color:var(--ink-2);margin-top:1px}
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
.mkbox{display:flex;align-items:center;gap:10px;background:#F5F3EF;padding:16px 18px;font-size:16px;margin:4px 0 20px;max-width:640px}
.mkbox .mkspin{width:16px;height:16px}
@media (prefers-reduced-motion:reduce){.mkspin,.post.making .ph::after{animation:none}}
"""


def calendar_page_html():
    """Your posting calendar, its own page (Nicole, Dec 2: "the posting queue is its own thing"; "Yes, its own page"),
    at /calendar, drawn as her round 8 mock-up's calendar screen (ideas8.html#calendar), in its own look (ideas_look),
    with the pages' font. The same records as the queue (calendar.json and posting.json): nothing is entered twice."""
    import brand
    import ideas_look
    import look
    import this_computer
    st = ideas.calendar_state()
    w = CAL_WORDS
    e = html.escape
    when = this_computer.strftime(ideas.today(), "%A, %B %-d")
    legend = "".join(f"<span><i style='background:var(--{g})'></i>{e(w['k_' + g])}</span>" for g in ("reel", "carousel", "stories", "trend"))
    stages = (f"<span><em class='i'></em>{e(w['s_idea'])}</span><span><em></em>{e(w['s_draft'])}</span>"
              f"<span><em style='border-color:#2F7D4F'></em>{e(w['s_ready'])}</span><span><em class='p'></em>{e(w['s_posted'])}</span>")
    name = brand.own_name() or brand.PRODUCT
    return ("<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>{e(brand.title('Posting calendar'))}</title><style>{look.font_css()}{ideas_look.css()}{CAL_PAGE_CSS}</style></head><body><div class='wrap'>"
            f"<div class='top'><span><b>{e(name.upper())}</b> {e(brand.MAKER)}</span><span>{e(when)}</span></div>"
            f"<div class='crumb'><a href='/home'>{e(w['home_back'])}</a></div>"
            "<section class='cal show' id='cal'>"
            f"<div class='calhead'><div><h2>{e(w['title_a'])} <span>{e(w['title_b'])}</span></h2><div class='small' id='calsay'>{e(w['lede'])}</div>"
            f"<div class='legend'>{legend}</div></div>"
            f"<div class='cnav'><button type='button' id='cEarlier'>{e(w['earlier'])}</button><button type='button' id='cThis'>{e(w['this_week'])}</button>"
            f"<button type='button' id='cLater'>{e(w['later'])}</button></div></div>"
            f"<div class='tabs'><button type='button' class='on' data-v='cal'>{e(w['tab_cal'])}</button><button type='button' data-v='grid'>{e(w['tab_grid'])}</button></div>"
            f"<div class='stages'>{stages}</div><div style='height:10px'></div>"
            "<div id='making'></div><div class='nudge' id='nudge'></div>"
            "<div id='calview'><div class='calwrap'><div class='mtitle' id='mtitle'></div><div class='month' id='month'></div></div>"
            f"<p class='why'>{e(w['say'])}</p><p class='why' id='cempty' hidden>{e(w['empty'])}</p></div>"  # pc-ok: a word named say, not the Mac speaking
            f"<div class='gridview' id='gridview'><div class='ig'><div class='ighead'><i></i><b>{e(st.get('handle') or _their_name() or w['handle'])}</b></div><div class='igg' id='igg'></div>"
            f"<p class='gnote'>{e(w['gnote'])}</p></div></div>"
            f"<div class='more' id='more'></div><p class='why'><a href='/posting.html' style='color:var(--ink)'>{e(w['queue_link'])}</a></p>"
            "</section></div>"
            "<div class='ask' id='dask'><div class='box' id='dbox'></div></div><div class='toast' id='toast'></div>"
            f"<script type='application/json' id='cal-data'>{_json_script(st)}</script>"
            f"<script type='application/json' id='cal-words'>{_json_script(w)}</script><script>{CAL_JS}</script></body></html>")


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
    "back": "← Back to my calendar",
    "matches": "Matches the idea",
    "hint_h": "What to look for",
    "where_reels": "Reels", "where_talk": "Talking reels", "where_carousel": "Carousels", "where_stories": "Stories",
    "film_h": "You film this first",
    "film_say": "Film it on your phone, then press Add my footage and drag your video in.",
}

REEL_CSS = r"""
/* her round 7 mock-up's rules for the stand-in page's top line and idea banner, the song line and "Matches the idea" */
.ideatop{display:flex;align-items:center;gap:14px;flex-wrap:wrap;margin:16px 0 0;font-size:13px;color:#55545A}
.ideatop .iback{font:700 14px var(--sans);color:#16161A;text-decoration:none}
.ideabanner{background:#fff;border-left:4px solid var(--c);padding:12px 14px;margin:16px 0 18px;display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap;align-items:center;color:#16161A}
.ideabanner .ty{font-size:11px;font-weight:700;letter-spacing:.05em;text-transform:uppercase;color:var(--c)}
.ideabanner h2{font-size:28px;margin:2px 0;font-weight:700;letter-spacing:-.01em;line-height:1.05}
.ideabanner small{color:#55545A;font-size:13px}
.ideabanner .ib-why{margin:6px 0 0;font-size:14px;line-height:1.5;color:#16161A;max-width:720px}
.ideabanner > div:first-child{flex:1 1 420px;min-width:0}
.ideabanner .pill{display:inline-block;font-size:12px;font-weight:700;padding:3px 9px;border-radius:12px;margin:10px 0 4px;background:#fff;border:1px solid #D8D3CA}
.ideabanner .pill.s-idea{border-style:dashed;color:#55545A}.ideabanner .pill.s-draft{color:var(--c);border-color:var(--c)}
.ideabanner .pill.s-ready,.ideabanner .pill.s-posted{color:#fff;background:#2F7D4F;border-color:#2F7D4F}
.ideabanner .ib-film{margin-top:8px;font-size:14px}.ideabanner .ib-film b{display:block;font-size:12px;letter-spacing:.05em;text-transform:uppercase;color:#55545A;margin-bottom:4px}
.ideabanner .ib-film ol{margin:0;padding-left:18px}.ideabanner .ib-film li{margin-bottom:2px}
.ideahint{background:#FBF6EA;border-left:3px solid #B8892B;padding:10px 12px;font-size:14px;margin-bottom:10px}
#vibes .opt .ideam,.ideam{display:inline-block!important;width:auto!important;font-size:10.5px!important;line-height:1.5!important;font-weight:700!important;color:#fff!important;background:#D9603A!important;padding:1px 6px!important;margin:0 0 0 6px!important;vertical-align:middle;letter-spacing:0!important;text-transform:none!important;border-radius:0!important}
"""


def reel_parts(kit_name, idea_id):
    """For the reel page opened from a calendar post (&idea=): (banner HTML, CSS, the vibe the feeling sets, the hint
    for the song step), or None when there is no such idea. Reads only."""
    import arrange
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
    back = ideas.CALENDAR_PAGE
    if c:
        from datetime import date as _d, timedelta as _td
        d = _d.fromisoformat(c["date"])
        back += "?first=" + (d - _td(days=d.weekday())).isoformat()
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
    top = (f"<div class='ideatop'><a class='iback' href='{e(back, quote=True)}'>{e(REEL_WORDS['back'])}</a>"
           f"<span>{e(where)}</span></div>")
    banner = (top + f"<div class='ideabanner' style='--c:{color}'><div><div class='ty'>{e(REEL_WORDS['from_idea'].format(short=short))}</div>"
              f"<h2>{e(idea['title'])}</h2>" + (f"<small>{e(idea['feel'])}</small>" if idea.get("feel") else "")
              + (f"<p class='ib-why'>{e(idea['why'])}</p>" if idea.get("why") else "") + f"{film}</div>"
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
