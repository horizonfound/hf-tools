#!/usr/bin/env python3
"""Your backups: a list of shoots by month (Nicole's v35, section 5; screenshots 05, 06a, 06b; her backups.html).

Before v35 the screen was laid out by card: a box per backup with its shoots inside. She thinks in shoots, so now
it is ONE ROW PER SHOOT, under the month it was backed up in, newest first. In the home page's look (Helvetica,
warm paper, one red-orange: home.HOME_LOOK, the one block the look lives in).

    GET  /backups                   the page (home_base.py hands it over: backups_html() is this file's page_html())
    GET  /backups-data              what the page draws from: the rows, where backups go, the job. Names and
                                    numbers only, never a path
    POST /backups-rename            {"id": "<a shoot's id in the queue's list>", "name": "<the new name>"}
    GET  /backups-rename-status?id= how that rename stands

Top to bottom:
  * her heading and line; the orange + Back up a card, which opens THE SAME BOX as the home page (backup_popup.py's
    own markup, styles and script, word for word); Back up a folder instead; "Saving to G PAPA › CLIENT WORK · each
    shoot gets its own folder, named your way · Change" (the drive and its folders as names, never a path);
  * the job, in a dark bar of its own: how a backup started from a page is going, and when it is done the Done bar
    (her screenshot 06b): See the report, Make a second copy, Card 2 is in (same shoot), Close. Her mock-up says the
    shoots are "in your editing queue"; new shoots go to Your backups (her Nov 23 answer), so it says "backed up";
  * a search and a Waiting to be edited filter;
  * the rows: three small photos (one is fine), the name with a pen to rename, "Shot Sep 14, 2025" (and "from 2
    cards" when cards of one shoot are on one report), how many photos (a video clip is never called a photo),
    "✓ Every photo checked" ONLY when that backup's own records say so, the backup's day and "One copy" or "Two
    copies" (two only when the second copy was checked too), Waiting to be edited (opens the editing queue) or
    Edited, See the report and Open folder. No column headings. A shoot on a drive that is not plugged in says so
    in place of its buttons.

Our way underneath:
  * everything is read fresh, and only read, from what the Assistant already keeps (home_base.backups(): the
    queue's list of backed-up shoots, each backup's own records and manifest, the cards linked by shoot_report.py);
  * the page sends a shoot's id, never a path; a name reaches the page as text only;
  * a rename goes through the one rename job there already is (name_shoots.start: rename_shoot.py for that shoot,
    logged first, proved afterwards, one at a time on the computer), after the same checks its own page makes (not
    while that backup is still being made, not over a rename that was cut off, never onto a name that is taken).
    The pen opens a box with its own Save, and what happened is said right beside it;
  * the POST goes through the pickers' same-page-only guard; the GETs that list anything refuse another website
    (the posting server has already checked the Host).

Her words are WORDS, whole (tests/backups_v35_check.py compares them with her page both ways). Ours are OUR_WORDS,
each a draft for Dustin and Nicole.
"""
import html
import json
import os
import sys
import threading
import time
from pathlib import Path
from urllib.parse import parse_qs

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import brand  # noqa: E402
import look  # noqa: E402
import this_computer  # noqa: E402  (the Mac way and the PC way of everything, in one place)
this_computer.utf8_output()

HOME = Path(os.environ.get("STUDIO_HOME", Path.home() / ".studio"))
GET_ROUTES = ("/backups-data", "/backups-rename-status")
POST_ROUTES = ("/backups-rename",)
POST_CAP = 2000
NAME_MAX = 60                   # hers: the rename box takes 60 letters

# A shoot that is backed up and not in the editing queue (where every new shoot is since her Nov 23 answer): her
# screenshots show each row as "Waiting to be edited" or "Edited" and nothing else, so it says Waiting to be edited
# too, and the press opens the editing queue, where it sits under the shoots that are not in the queue yet.
# False: such a shoot carries no word at all, and only a shoot that IS in the queue says Waiting to be edited.
# Theirs to confirm.
NOT_QUEUED_SAYS_WAITING = True

# The cards of one shoot are on one report, and each card's photos are in a folder of its own (nothing joins two
# backups' folders yet). So each of those rows says her "from 2 cards" and which card this row is ("card 1").
# False: her "from 2 cards" alone. Theirs to confirm.
SAY_WHICH_CARD = True

# WHICH shoots of those cards say "from 2 cards" (review of v12: every shoot of card 1 said it, also the ones that
# are only on card 1, so the page claimed two cards for shoots that have one). A shoot that carries on onto the next
# card is the last one shot on its card, and picks up as the first one shot on the next. So only those say it: the
# last shoot of a card that has a card after it, and the first shoot of a card that has a card before it. Nothing
# records which shoot it really was, so this is a reading, not a fact; "all" brings back the line on every shoot.
# The two halves are still two rows (each card's photos are in a folder of their own). Theirs to confirm.
CARDS_LINE_ON = "edges"         # "edges" | "all"

# Her words (mock-ups/backups.html and UPDATE-v35 section 5), whole. {…} is filled in by the page.
WORDS = {
    "h1": "Your <em>backups</em>",
    "sub": "Every card you've backed up, newest first.",
    "home": "← Home",
    "new": "+ Back up a card",
    "folder": "Back up a folder instead",
    "saving_to": "Saving to",
    "each": "· each shoot gets its own folder, named your way",
    "change": "Change",
    "find": "Find a shoot",
    "all": "All",
    "waiting": "Waiting to be edited",
    "edited": "Edited",
    "shot": "Shot {day}",
    "from_cards": "from {n} cards",
    "photo": "photo",
    "photos": "photos",
    "checked": "✓ Every photo checked",
    "one_copy": "One copy",
    "two_copies": "Two copies",
    "see_report": "See the report",
    "open_folder": "Open folder",
    "rename": "Rename",
    "rename_aria": "Rename {name}",
    "new_name": "New name",
    "none_waiting": "Nothing waiting to be edited.",
    "no_match": "No shoot called “{q}”.",
    # the job, in its bar
    "job_backing": "Backing up {card}",
    "keep_working": "you can keep working",
    "done": "Done.",
    "done_checked": "Every photo checked. Safe to format your card.",
    "make_second": "Make a second copy",
    "card_2": "Card 2 is in (same shoot)",
    "close": "Close",
    # someone brand new
    "first_p": "Put your memory card in and the Assistant copies every photo to your drive, checks each one, and sorts them into shoots.",
    "first_promise": "Nothing on your card is ever changed or deleted.",
    "first_1": "Put your memory card in.",
    "first_1s": "It shows up here by itself.",
    "first_2": "Pick where your backups go.",
    "first_2s": "A drive, and a folder on it. You only pick this once.",
    "first_3": "Press Start the backup.",
    "first_3s": "No need to wait. Keep working, and it tells you when every photo is checked.",
    "first_go": "+ Back up my first card",
    # the rename's own result (her v35 section 7, the report's folder name: the same act, the same words)
    "saved": "✓ Saved. The folder is renamed.",
}

# Ours, where hers has none. Each is a draft for Dustin and Nicole.
OUR_WORDS = {
    "title": "Your backups",
    "home_aria": "Back to home",
    "loading": "Loading…",
    "save": "Save",
    "cancel": "Cancel",
    "renaming": "Renaming…",
    "rename_cant": "That didn't work just now. Tell the Assistant and it'll sort it out.",
    "rename_empty": "Type a name first.",
    "rename_long": "That name is too long. Keep it under {n} letters.",
    "rename_unknown": "I don't know that shoot any more. Reload the page.",
    "rename_no_backup": "This shoot didn't come from a backup, so there is no folder of it to rename.",
    "rename_half": "A change to this backup was cut off earlier, so I'm finishing that first. Try the new name again in a moment.",
    # a video clip is never called a photo (Dustin, Nov 11)
    "clip": "video clip",
    "clips": "video clips",
    "checked_clips": "✓ Every video clip checked",
    "checked_both": "✓ Every photo and video clip checked",
    # a folder was backed up, a sample, a backup with a problem: never "checked" unless the records say so
    "done_checked_folder": "Every photo checked.",
    "sample": "Keep the card: this was a sample",
    # which card of the shoot this row is, after her "from 2 cards" (each card's photos are in their own folder)
    "which_card": "card {n}",
    # the job's bar
    "done_one": "1 shoot is backed up: {names}",
    "done_many": "{n} shoots are backed up: {names}",
    "done_one_plain": "1 shoot is backed up.",
    "done_many_plain": "{n} shoots are backed up.",
    "and": "and",
    "more": "{n} more",
    "card_n": "Card {n} is in (same shoot)",
    "try_again": "Try again",
    "not_plugged": "not plugged in right now",
    "second_soon": "Opening the report, where the second copy is made…",
}

# Hers that the page does not show, and why (the test names each).
HERS_NOT_OURS = {
    "Backing up EOS_DIGITAL": "her example card's name; ours is the card's own (job_backing)",
    "Copying · you can keep working": "her example line; ours is the job's own count and her \"you can keep working\"",
    "Mock-up": "her mock-up's own switch",
    "See it brand new": "her mock-up's own switch",
    "See it with backups": "her mock-up's own switch",
    "Also saving a second copy on": "her mock-up's stand-in for the box's second-copy line; the box is the home page's own, word for word (second_on)",
    "Don't": "the same: the box's own word is Remove",
}


def W(key):
    return WORDS[key] if key in WORDS else OUR_WORDS[key]


# ---------------------------------------------------------------- the look (the home page's, in one block: home.HOME_LOOK)

# Her backups.html, rule for rule where hers has one, on our markup. The colours and the type are HOME_LOOK's names
# (--cream the page, --paper the cards, --ink, --ink-2, --accent). Nothing here starts "bk": those are the box's.
CSS = r"""
html,body{background:var(--cream)}
body{margin:0;min-height:100vh;color:var(--ink);font:400 15px/1.45 var(--sans);letter-spacing:-.01em;-webkit-font-smoothing:antialiased}
button{font:inherit;letter-spacing:inherit;color:inherit}
.wrap{max-width:1100px;margin:0 auto;padding:0 clamp(16px,4vw,40px) 64px}
.bar{display:flex;align-items:center;gap:14px;min-height:52px;border-bottom:1px solid var(--ink)}
.brand{white-space:nowrap;min-width:0}
.brand b{font:700 12px/1 var(--sans);letter-spacing:.02em;text-transform:uppercase;color:var(--accent)}
.brand small{display:inline;margin:0 0 0 8px;font:400 12px/1 var(--sans);letter-spacing:0;text-transform:none;color:var(--ink-2)}
.bar .homelink,.bar .homelink:hover{display:inline;margin-left:auto;font:400 12px/1 var(--sans);color:var(--ink);background:none;padding:0;border-radius:0;text-decoration:underline;text-underline-offset:3px;white-space:nowrap}
.bar .when{font:400 12px/1 var(--sans);color:var(--ink-2);white-space:nowrap}
.lnk{background:none;border:0;padding:0;color:var(--ink);text-decoration:underline;text-underline-offset:3px;cursor:pointer}
.head{display:flex;align-items:flex-end;justify-content:space-between;gap:16px;flex-wrap:wrap;margin:34px 0 6px}
h1{margin:0;font:700 clamp(28px,3vw,40px)/1.05 var(--sans);letter-spacing:-.01em}
h1 em{font-style:normal;color:var(--accent)}
.sub{margin:6px 0 0;color:var(--ink-2);font-size:15px}
.go{display:flex;flex-direction:column;align-items:flex-end;gap:8px}
.new{display:inline-flex;align-items:center;gap:6px;background:var(--accent);color:#fff;border:0;border-radius:0;padding:13px 18px;font:700 15px/1 var(--sans);cursor:pointer}
.new:hover{background:#c4532f}
.go .lnk{font-size:13px}
.where{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin:18px 0 0;background:var(--paper);padding:12px 14px;font-size:14px}
.where[hidden]{display:none}
.where b{font-weight:700;overflow-wrap:anywhere}
.where .dot{width:8px;height:8px;border-radius:50%;background:#2f7d57;flex:none}
.where .dot.off{background:#bdb7ae}
.where .q{color:var(--ink-2)}
.where .lnk{font-size:13px;margin-left:auto}
.job{margin-top:18px;background:var(--ink);color:#fff;padding:14px 16px}
.job[hidden]{display:none}
.job b{font-size:15px;overflow-wrap:anywhere}
.job b.bad{color:#f0a48f}
.job small{display:block;color:#bdb7ae;font-size:13px;margin-top:2px;overflow-wrap:anywhere}
.job .ok2{color:#9fd8b4;font-weight:700}
.job .bar3{height:4px;background:#333;margin-top:10px}
.job .bar3 i{display:block;height:100%;width:0;background:var(--accent)}
.job .acts{display:flex;gap:10px;flex-wrap:wrap;margin-top:12px}
.job .acts button{border:1px solid #fff;border-radius:0;background:none;color:#fff;padding:8px 11px;font:700 12.5px/1 var(--sans);cursor:pointer}
.job .acts button.solid{background:#fff;color:var(--ink)}
.job .acts button[disabled]{opacity:.6;cursor:default}
.job .jnote{display:block;color:#fff;font-size:13px;margin-top:8px;min-height:0}
.job .jnote:empty{display:none}
.tools{display:flex;gap:10px;align-items:center;margin:22px 0 6px;flex-wrap:wrap}
.find{flex:1;max-width:340px;min-width:0;font:400 15px/1 var(--sans);padding:11px 13px;border:1px solid #d8d3cb;background:#fff;border-radius:0;color:var(--ink)}
.chips{display:flex;gap:6px}
.chips button{border:1px solid #d8d3cb;border-radius:0;background:#fff;padding:8px 11px;font-size:13px;cursor:pointer}
.chips button.on{background:var(--ink);color:#fff;border-color:var(--ink)}
.month{margin:26px 0 0;font:700 13px/1 var(--sans);letter-spacing:.04em;text-transform:uppercase;color:var(--ink-2);padding-bottom:8px;border-bottom:1px solid var(--ink)}
.rows{display:flex;flex-direction:column}
.srow{display:grid;grid-template-columns:150px minmax(0,1fr) 84px 158px 120px auto;gap:16px;align-items:center;padding:10px 0;border-bottom:1px solid #d8d3cb}
.srow:hover{background:rgba(255,255,255,.35)}
.srow .ims{display:flex;gap:3px;border:0;background:none;padding:0;cursor:pointer}
.srow .ims span{width:48px;height:48px;background:var(--placeholder) center/cover no-repeat;flex:none}
.srow .nm{display:flex;align-items:center;gap:6px;min-width:0;flex-wrap:wrap}
.srow .nm b{font:700 15px/1.2 var(--sans);overflow-wrap:anywhere;min-width:0}
.srow .pen{opacity:0;border:0;background:none;padding:2px 4px;cursor:pointer;color:var(--ink-2);font-size:13px;line-height:1}
.srow:hover .pen,.srow .pen:focus{opacity:1}
.srow input.rn{flex:1 1 120px;min-width:0;font:700 15px/1.2 var(--sans);letter-spacing:-.01em;padding:3px 6px;border:1.5px solid var(--accent);background:#fff;border-radius:0;outline:0;color:var(--ink)}
.srow .rsave{border:1px solid var(--ink);border-radius:0;background:var(--ink);color:#fff;padding:5px 9px;font:700 12px/1 var(--sans);cursor:pointer}
.srow .rsave[disabled]{opacity:.6;cursor:default}
.srow .rcancel{font-size:12px}
.srow .rsay{display:block;font-size:12.5px;color:var(--ink);margin-top:3px;overflow-wrap:anywhere}
.srow .rsay:empty{display:none}
.srow .rsay.ok{color:#2f7d57;font-weight:700}
.srow .when2{font-size:12.5px;color:var(--ink-2);margin-top:2px}.srow .when2 span{white-space:nowrap}
.srow .num{font-size:14px}
.srow .num small{display:block;font-size:12px;color:var(--ink-2)}
.srow .chk{font-size:13px;color:#2f7d57;font-weight:700}
.srow .chk.no{color:var(--late)}.srow .chk.plain{color:var(--ink-2);font-weight:400}
.srow .chk small{display:block;font-weight:400;color:var(--ink-2);font-size:12px}
.st{display:inline-block;font:400 11px/1.3 var(--sans);padding:3px 6px;border:1px solid #d8d3cb;border-radius:0;background:#fff;color:var(--ink)}
button.st{cursor:pointer}
.st.wait{border-color:#e0c9a6;background:#fbf3e6}
.st.done{border-color:#bcd7c6;background:#eef6f0}
.srow .acts{display:flex;gap:6px;justify-content:flex-end}
.srow .acts button{padding:8px 10px;font:700 12px/1 var(--sans);cursor:pointer;border:1px solid var(--ink);border-radius:0;white-space:nowrap}
.srow .acts .rep{background:var(--ink);color:#fff}
.srow .acts .rep:hover{background:var(--accent);border-color:var(--accent)}
.srow .acts .fol{background:#fff;color:var(--ink)}
.srow .warn{margin:0;font-size:12.5px;color:var(--late);line-height:1.4;max-width:230px}
.srow .said{grid-column:1/-1;font-size:12.5px;color:var(--ink);text-align:right;margin-top:-4px}
.srow .said:empty{display:none}
.none{color:var(--ink-2);margin-top:22px;overflow-wrap:anywhere}
.first{max-width:680px;margin:26px 0 0}
.first[hidden]{display:none}
.first p{margin:0 0 14px;font-size:16px}
.first .promise{margin:0 0 18px;font-size:14px;font-weight:700}
.steps{display:grid;gap:10px;margin:18px 0 22px}
.step{display:grid;grid-template-columns:34px 1fr;gap:12px;align-items:start;background:var(--paper);padding:14px}
.step i{font:700 15px/34px var(--sans);font-style:normal;text-align:center;background:var(--ink);color:#fff;width:34px;height:34px}
.step b{display:block;font-size:16px}
.step small{color:var(--ink-2);font-size:13.5px}
body.empty .head .go,body.empty .where,body.empty .tools,body.empty #list{display:none!important}
/* the box is the home page's own; its list of the last few backups is not drawn here (this page IS that list) */
#bkLab,#bkL{display:none!important}
@media(max-width:860px){.srow{grid-template-columns:110px minmax(0,1fr) auto}.srow .num,.srow .chk,.srow .stc{display:none}.srow .ims span{width:34px;height:34px}.srow .acts{flex-direction:column}.srow .warn{max-width:150px}}
@media(max-width:600px){.go{align-items:stretch;width:100%}.new{justify-content:center}.srow .pen{opacity:1}.bar .when{display:none}}
@media (hover:none){.srow .pen{opacity:1}}
@media (prefers-reduced-motion: no-preference){.job .bar3 i{transition:width .6s linear}}
"""

# The page's script. W is this page's words; $, live, esc, fill, many, niceDay, monthOf, watch are home_base.JS_SHARED's.
# A name only ever reaches the page as text (esc, or textContent).
JS = r"""
const STATE = {rows: [], got: false, filter: '', editing: null, closed: '', job: null, said: {}};   // said: ours (v22 ci2), a rename's line per shoot, kept across redraws
// the Back up a card box (backup_popup.py's script, further down this same page): BK once it has been made
const theBox = () => { try { return BK; } catch (e) { return null; } };
const seg = t => String(t).split('/').map(encodeURIComponent).join('/');
const shortDay = iso => { try { const d = new Date(String(iso).slice(0, 10) + 'T12:00:00'); return isNaN(d) ? '' : d.toLocaleDateString('en-US', {month: 'short', day: 'numeric'}); } catch (e) { return ''; } };
function countCell(s){
  const p = s.count || 0, c = s.clips || 0, one = (n, a, b) => `${many(n)}<small>${esc(n === 1 ? a : b)}</small>`;
  if (p && c) return `${many(p)}<small>${esc(p === 1 ? W.photo : W.photos)}</small><small>${esc(many(c) + ' ' + (c === 1 ? W.clip : W.clips))}</small>`;
  return c ? one(c, W.clip, W.clips) : one(p, W.photo, W.photos);
}
function checkCell(s){
  const day = shortDay(s.added), copies = s.second_gone ? s.second_gone : s.copies === 2 ? W.two_copies : s.copies === 1 ? W.one_copy : '';
  if (s.checked === true) { const t = (s.clips && !s.count) ? W.checked_clips : s.clips ? W.checked_both : W.checked;
    return `<div class="chk">${esc(t)}<small>${esc([day, copies].filter(Boolean).join(' · '))}</small></div>`; }
  if (s.unlisted) return `<div class="chk no">${esc(s.unlisted)}<small>${esc(day)}</small></div>`;       // D6, v26 drive safety
  if (s.sample) return `<div class="chk plain">${esc(W.sample)}<small>${esc(day)}</small></div>`;
  if (s.checked === false) return `<div class="chk no">${esc(W.needs_look)}<small>${esc(day)}</small></div>`;
  return `<div class="chk plain"><small>${esc(day)}</small></div>`;
}
function rowHtml(s){
  const th = (s.thumbs || []).slice(0, 3);
  const ims = (th.length ? th : ['']).map(t => t ? `<span style="background-image:url('/${esc(seg(t))}')"></span>` : '<span></span>').join('');
  const can = s.plugged && s.found;
  const st = s.state === 'wait' ? `<button class="st wait" type="button" data-a="queue">${esc(W.waiting)}</button>` : s.state === 'done' ? `<span class="st done">${esc(W.edited)}</span>` : '';
  const cards = s.cards > 1 ? fill(W.from_cards, {n: s.cards}) + (s.card_no ? ' (' + fill(W.which_card, {n: s.card_no}) + ')' : '') : '';
  const when = [s.shot ? fill(W.shot, {day: niceDay(s.shot)}) : '', cards].filter(Boolean).map(x => `<span>${esc(x)}</span>`).join(' · ');
  let acts;
  if (!s.plugged) acts = `<p class="warn">${esc(fill(W.b_unplugged, {drive: s.drive || W.another_drive}))}</p>`;
  else if (!s.found) acts = `<p class="warn">${esc(W.b_moved)}</p>`;
  else acts = `<button class="rep" type="button" data-a="rep">${esc(W.see_report)}</button><button class="fol" type="button" data-a="fol">${esc(W.open_folder)}</button>`;
  return `<div class="srow" data-id="${esc(s.id)}">
    <button class="ims" type="button" ${can ? 'data-a="rep"' : 'disabled'} title="${esc(W.see_report)}" aria-label="${esc(W.see_report)}">${ims}</button>
    <div><div class="nm"><b>${esc(s.name)}</b>${s.can_rename ? `<button class="pen" type="button" data-a="pen" title="${esc(W.rename)}" aria-label="${esc(fill(W.rename_aria, {name: s.name}))}">✎</button>` : ''}</div>
      <span class="rsay${STATE.said[s.id] && STATE.said[s.id].ok ? ' ok' : ''}" role="status">${STATE.said[s.id] ? esc(STATE.said[s.id].t) : ''}</span>
      <div class="when2">${when}</div></div>
    <div class="num">${countCell(s)}</div>
    ${checkCell(s)}
    <div class="stc">${st}</div>
    <div class="acts">${acts}</div>
    <div class="said" role="status"></div></div>`;
}
function draw(){
  if (STATE.editing) return;                       // never under their typing, never while a rename is being saved
  const q = $('find').value.trim().toLowerCase(), list = $('list');
  document.body.classList.toggle('empty', STATE.got && !STATE.rows.length);
  $('first').hidden = !(STATE.got && !STATE.rows.length);
  if (!STATE.rows.length) { list.innerHTML = ''; return; }
  const shown = STATE.rows.filter(s => (!q || String(s.name).toLowerCase().includes(q)) && (!STATE.filter || s.state === STATE.filter));
  if (!shown.length) { list.innerHTML = `<p class="none">${esc(STATE.filter && !q ? W.none_waiting : q ? fill(W.no_match, {q: $('find').value.trim()}) : W.none_waiting)}</p>`; return; }
  let html = '', month = null;
  shown.forEach(s => { const m = monthOf(s.added) || W.no_date;
    if (m !== month) { if (month !== null) html += '</div>'; html += `<div class="month">${esc(m)}</div><div class="rows">`; month = m; }
    html += rowHtml(s); });
  list.innerHTML = html + '</div>';
}
const rowOf = el => el.closest('.srow');
const shootOf = row => STATE.rows.find(s => s.id === row.dataset.id);
async function ask(path, row, wait){
  const said = row.querySelector('.said'); said.textContent = wait || '';
  if (!live) { said.textContent = W.not_running; return; }
  try { const d = await (await fetch(path, {cache: 'no-store'})).json(); if (d && d.url) { location.href = d.url; return; } said.textContent = (d && d.words) || ''; }
  catch (e) { said.textContent = W.not_running; }
}
// ---- rename: the pen opens a box with its own Save; what happened is said right beside it
function rename(row){
  const s = shootOf(row); if (!s || STATE.editing) return;
  const nm = row.querySelector('.nm'), say = row.querySelector('.rsay'); say.textContent = ''; say.className = 'rsay';
  delete STATE.said[s.id];                         // ours (v22 ci2): a new rename starts with no old line
  nm.textContent = '';
  const inp = document.createElement('input'), save = document.createElement('button'), cancel = document.createElement('button');
  inp.className = 'rn'; inp.type = 'text'; inp.maxLength = NAME_MAX; inp.setAttribute('aria-label', W.new_name); inp.value = s.name; inp.autocomplete = 'off';
  save.className = 'rsave'; save.type = 'button'; save.textContent = W.save;
  cancel.className = 'lnk rcancel'; cancel.type = 'button'; cancel.textContent = W.cancel;
  nm.append(inp, save, cancel); STATE.editing = s.id; inp.focus(); inp.select();
  // ours (v22 ci2): the line is kept with the shoot, so the page's next look (every 4 s, and the rename itself
  // changes what it sees) draws it again instead of wiping it
  const back = words => { STATE.editing = null; if (words) STATE.said[s.id] = words; draw(); if (words) { const r = document.querySelector('.srow[data-id="' + CSS.escape(s.id) + '"]'); if (r) { const y = r.querySelector('.rsay'); y.textContent = words.t; y.className = 'rsay' + (words.ok ? ' ok' : ''); } } };
  const fail = t => { say.textContent = t; say.className = 'rsay'; save.disabled = false; inp.disabled = false; inp.focus(); };
  async function follow(){
    for (let i = 0; i < 600; i++) {
      await new Promise(r => setTimeout(r, 600));
      let j = null; try { j = await (await fetch('/backups-rename-status?id=' + encodeURIComponent(s.id), {cache: 'no-store'})).json(); } catch (e) {}
      if (!j || j.state === 'working') continue;
      if (j.state === 'done') { await load(); back({t: W.saved, ok: true}); return; }
      await load(); fail(j.words || W.rename_cant); return;
    }
    fail(W.rename_cant);
  }
  async function go(){
    const v = inp.value.trim().replace(/\s+/g, ' ');
    if (!v) { fail(W.rename_empty); return; }
    if (v === s.name) { back(null); return; }
    if (!live) { fail(W.not_running); return; }
    save.disabled = true; inp.disabled = true; say.textContent = W.renaming; say.className = 'rsay';
    let d = null;
    try { d = await (await fetch('/backups-rename', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({id: s.id, name: v})})).json(); }
    catch (e) { d = {ok: false, words: W.not_running}; }
    if (d && d.ok && d.state === 'same') { back(null); return; }
    if (d && d.ok && d.state === 'done') { await load(); back({t: W.saved, ok: true}); return; }
    if (d && d.ok) { follow(); return; }
    fail((d && d.words) || W.rename_cant);
  }
  save.onclick = go; cancel.onclick = () => back(null);
  inp.onkeydown = e => { if (e.key === 'Enter') { e.preventDefault(); go(); } if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); back(null); } };
}
$('list').addEventListener('click', e => {
  const a = e.target.closest('[data-a]'); if (!a) return; const row = rowOf(a); if (!row) return; const id = encodeURIComponent(row.dataset.id);
  if (a.dataset.a === 'pen') rename(row);
  else if (a.dataset.a === 'queue') ask('/queue-url', row, W.opening_queue);
  else if (a.dataset.a === 'fol') ask('/open-shoot?id=' + id, row, W.opening);
  else if (a.dataset.a === 'rep') ask('/report-url?id=' + id, row, W.opening_report);
});
// ---- where backups go: the drive and its folders, as names
function drawWhere(w){
  const box = $('where'); box.hidden = !w; if (!w) return;
  $('whereB').textContent = [w.drive].concat(w.folders || []).filter(Boolean).join(' \u203a ');
  $('whereDot').className = 'dot' + (w.here ? '' : ' off');
  $('whereOff').textContent = w.here ? '' : '(' + W.not_plugged + ')';
}
// ---- the job, in its bar: how a backup is going, and the Done bar (See the report, Make a second copy, Card 2 is in, Close)
function names(list, n){
  list = (list || []).slice(); const extra = Math.max(0, n - list.length);
  if (extra) list.push(fill(W.more, {n: extra}));
  if (list.length < 2) return list.join('');
  return list.slice(0, -1).join(', ') + ' ' + W.and + ' ' + list[list.length - 1];
}
function jobKey(v){ return [v.state, v.backup || '', v.head || '', v.checked ? 1 : 0].join('|'); }
window.BK_PAINT = function(v){
  const bar = $('bkJob'); if (!bar) return;
  if (!v || !v.show || v.state === 'idle') { bar.hidden = true; bar.textContent = ''; STATE.job = null; return; }
  const was = STATE.job; STATE.job = v;
  if (v.state !== 'running' && STATE.closed === jobKey(v)) { bar.hidden = true; return; }
  const el = (tag, cls, text) => { const x = document.createElement(tag); if (cls) x.className = cls; if (text != null) x.textContent = text; return x; };
  const btn = (text, j, solid) => { const b = el('button', solid ? 'solid' : '', text); b.type = 'button'; b.dataset.j = j; return b; };
  if (v.state === 'running' && was && was.state === 'running' && bar.querySelector('.bar3')) {      // only the numbers move: no redraw under a pointer
    bar.querySelector('small').textContent = [v.head, W.keep_working].filter(Boolean).join(' · ');
    bar.querySelector('.bar3 i').style.width = Math.round(100 * (v.frac || 0)) + '%'; bar.hidden = false; return; }
  // (N2, v26 drive safety: a memory card put in or taken out since changes what may be said about "your card")
  const cardSays = x => (x.safe_format ? 1 : 0) + '|' + (x.which_card || '');
  if (was && jobKey(was) === jobKey(v) && cardSays(was) === cardSays(v) && !bar.hidden && bar.childNodes.length) return;        // the same bar: left alone, so a press in progress is never lost
  bar.textContent = ''; bar.hidden = false;
  if (v.state === 'running') {
    const b3 = el('div', 'bar3'), i = el('i'); i.style.width = Math.round(100 * (v.frac || 0)) + '%'; b3.append(i);
    bar.append(el('b', '', fill(W.job_backing, {card: v.card || ''})), el('small', '', [v.head, W.keep_working].filter(Boolean).join(' · ')), b3);
    return; }
  const acts = el('div', 'acts'), note = el('span', 'jnote'); note.setAttribute('role', 'status');
  if (v.state === 'done') {
    const b = el('b', '', v.checked ? W.done + ' ' : (v.head || W.done));
    if (v.checked) b.append(el('span', 'ok2', v.safe_format ? W.done_checked : W.done_checked_folder));
    bar.append(b);
    let sub = v.sub || '';
    if (v.checked && v.shoots) { const nm = names(v.names, v.shoots);
      sub = nm ? fill(v.shoots === 1 ? W.done_one : W.done_many, {n: v.shoots, names: nm}) : (v.shoots === 1 ? W.done_one_plain : fill(W.done_many_plain, {n: v.shoots})); }
    bar.append(el('small', '', sub));
    if (v.which_card) bar.append(el('small', 'bkwhich', v.which_card));     // N2: more than one card in, or it can't be told which
    if (v.note) bar.append(el('small', '', v.note));
    if (v.link) acts.append(btn(W.see_report, 'rep', true));
    if (v.checked && (!v.second || v.second_bad)) acts.append(btn(W.make_second, 'two'));
    if (v.checked && !v.from_folder) acts.append(btn((v.next_card || 2) === 2 ? W.card_2 : fill(W.card_n, {n: v.next_card}), 'card'));
  } else {
    bar.append(el('b', 'bad', v.head || ''), el('small', '', v.sub_open || v.sub || ''));
    if (v.again) acts.append(btn(W.try_again, 'again', true));
    if (v.link) acts.append(btn(W.see_report, 'rep', !v.again));
  }
  acts.append(btn(W.close, 'close'));
  bar.append(acts, note);
  acts.onclick = async e => { const k = e.target.closest('[data-j]'); if (!k) return; const j = k.dataset.j;
    if (j === 'close') { STATE.closed = jobKey(v); bar.hidden = true; return; }
    if (j === 'card') { if (theBox()) theBox().open('join'); return; }
    if (j === 'again') { if (theBox()) theBox().again(k); return; }
    if (!live) { note.textContent = W.not_running; return; }
    note.textContent = j === 'two' ? W.second_soon : W.opening_report;
    try { const d = await (await fetch('/backup-report', {cache: 'no-store'})).json();
      if (d && d.ok && d.url) { location.href = d.url + (j === 'two' ? SECOND_AT : ''); return; }
      note.textContent = (d && d.words) || W.not_running; }
    catch (e2) { note.textContent = W.not_running; } };
};
async function load(){
  let d = null;
  try { const r = await fetch('/backups-data', {cache: 'no-store'}); if (!r.ok) throw new Error('no'); d = await r.json(); }
  catch (e) { if (!STATE.got) $('list').innerHTML = `<p class="none">${esc(W.b_cant)}</p>`; return null; }
  drawWhere(d.where);
  // the backups could not be read just now: the list as it last was stays, or the "can't reach" line; an empty
  // list here would look like someone brand new, which is not true
  if (d.problem) { if (!STATE.got) $('list').innerHTML = `<p class="none">${esc(W.b_cant)}</p>`; return d; }
  STATE.got = true; STATE.rows = d.rows || [];
  draw();                                           // (does nothing while a name is being typed or saved: the row stays as it is)
  return d;
}
$('find').oninput = draw;
$('chips').onclick = e => { const b = e.target.closest('button'); if (!b) return; STATE.filter = b.dataset.f || '';
  document.querySelectorAll('#chips button').forEach(x => { x.classList.toggle('on', x === b); x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); }); draw(); };
$('bkFolderTop').onclick = () => { clicked('backup'); if (theBox()) theBox().open('folder'); };
$('whereChange').onclick = () => { if (theBox()) theBox().open('change'); };
$('firstGo').onclick = () => { clicked('backup'); if (theBox()) theBox().open(); };
load().then(d => watch(d && d.stamp, () => load()));
"""


# ---------------------------------------------------------------- what the page reads

def rows(groups):
    """home_base.backups()'s groups as the page's rows: one per shoot, newest backup first (then by the day it was
    shot). Names and numbers only."""
    out = []
    for g in groups:
        n_cards = len(g.get("backups") or [])
        for at, b in enumerate(g.get("backups") or []):
            listed = b.get("shoots") or []
            # (a stable sort by the day shot: shoots of one day stay in the order the backup found them, which is by time)
            by_time = sorted(range(len(listed)), key=lambda i: str(listed[i].get("shot") or ""))
            spans = set()
            if n_cards > 1 and by_time:
                if CARDS_LINE_ON == "all":
                    spans = set(by_time)
                else:
                    if at < n_cards - 1:
                        spans.add(by_time[-1])
                    if at > 0:
                        spans.add(by_time[0])
            safe = b.get("safe")
            # D6 (v26 drive safety): part of the card would not list: never "Every photo checked" (look_again)
            unlisted = b.get("unlisted") if isinstance(b.get("unlisted"), str) else ""
            if unlisted:
                safe = None
            checked = True if safe is True else False if (safe is False and b.get("known")) else None
            copies = None
            if b.get("known") and safe is True:
                copies = 2 if b.get("second") else 1         # two only when the second copy was checked too
            for i, s in enumerate(listed):
                st = s.get("status")
                state = "done" if st == "finished" else "wait" if (st == "waiting" or NOT_QUEUED_SAYS_WAITING) else ""
                out.append({
                    "id": s["id"], "name": s.get("name") or "", "shot": s.get("shot"), "count": s.get("count") or 0,
                    "clips": s.get("clips") or 0, "state": state, "thumbs": s.get("thumbs") or [],
                    "drive": s.get("drive"), "plugged": bool(s.get("plugged")), "found": bool(s.get("found")),
                    "added": str(b.get("added") or "")[:10], "checked": checked, "sample": bool(b.get("sample")),
                    "copies": copies, "cards": n_cards if i in spans else 0,
                    "card_no": int(b.get("card_no") or 1) if (i in spans and SAY_WHICH_CARD) else 0,
                    # (only when there is something to say: the ordinary row is what it was)
                    **({"unlisted": unlisted} if unlisted else {}),
                    **({"second_gone": b["second_gone"]} if copies == 2 and b.get("second_gone") else {}),
                    # a rename needs the folder there and the backup's own records readable
                    "can_rename": bool(s.get("plugged")) and bool(s.get("found")) and bool(b.get("known"))})
    # (a stable sort: shoots backed up and shot on the same day stay as the backups list has them, card 1 before card 2)
    out.sort(key=lambda r: (r["added"], r["shot"] or ""), reverse=True)
    return out


def _note_of(s):
    """The note a queue row keeps of which drive its backup is on (where.drive_note), or None: T6. (The queue is
    the kits lane's: "drive" is the name the card list uses; "drive_note" is read too.)"""
    return next((s[k] for k in ("drive", "drive_note") if isinstance(s.get(k), dict) and s[k].get("id")), None)


def _quick_look(studio):
    """D2 (v26 drive safety). The second copy's line when it was made and is not whole any more (second_copy.status says
    "lost": its drive is plugged in and one of its folders is not there, or a file of it was never proved after a rename); ""
    otherwise (it is there, its drive is not plugged in, or it can't be told: "Two copies", as before). Only the QUICK
    look is ever asked (the copy's own top folders), and its answer is kept for a minute, as long as the backup's own
    list and the copy's own record have not changed: this page asks about every backup there is, on every load. A line
    that says the copy is gone is never kept: the next load looks again."""
    def version(name):
        try:
            st = os.stat(Path(studio) / name)
            return st.st_mtime_ns, st.st_size
        except OSError:
            return None
    k = (str(studio), version("manifest.json"), version("second-copy.json"))
    was = _QUICK.get(k)
    if was and time.monotonic() - was[0] < QUICK_SECONDS:
        return was[1]
    if len(_QUICK) > 2000:
        _QUICK.clear()
    line = _ask_quick(studio)
    if line:
        _QUICK.pop(k, None)
    else:
        _QUICK[k] = (time.monotonic(), line)
    return line


_QUICK, QUICK_SECONDS = {}, 60      # (the records folder, its list's and the copy's record's time and size) -> (when, the line)


def _ask_quick(studio):
    try:
        import inspect
        import second_copy
        if "quick" not in inspect.signature(second_copy.status).parameters:
            return ""
        got = second_copy.status(studio, quick=True)
        if not got.get("lost"):
            return ""
        return " ".join(str(got.get("line") or "").split())[:500]
    except (Exception, SystemExit):  # noqa: BLE001
        return ""


def look_again(groups, second=True):
    """What home_base.backups() does not say about a backup whose records it could read, put on it for rows(): "unlisted", our
    line, when part of the card would not list (D6: its photos were never copied), and "second_gone", the second
    copy's own line, when the copy is no longer on its drive (D2; second=False leaves that look out). A backup
    whose photos on the drive may be damaged or gone since (T24: backup_job.damaged_in) needs a look, never "checked".
    Anything that can't be told is left as it is."""
    import backup_job
    import edit_queue
    import home_base
    at = {str(s["id"]): s for s in edit_queue.load().get("shoots") or [] if isinstance(s, dict) and s.get("id")}
    for g in groups:
        for b in g.get("backups") or []:
            if not b.get("known"):
                continue
            row = next((at[x["id"]] for x in b.get("shoots") or [] if x.get("id") in at), None)
            studio = _found(row) if row else None
            if studio is None:
                continue
            if backup_job.unlisted_in(studio):
                b["unlisted"] = backup_job.OUR_WORDS["unlisted_folder" if b.get("folder") else "unlisted"]
            if b.get("safe") is True and backup_job.damaged_in(studio):
                b["safe"] = False
            if second and b.get("second") and b.get("safe") is True:
                gone = _quick_look(studio)
                if gone:
                    b["second_gone"] = gone
    return groups


def where_now():
    """Where backups go now: {"drive", "folders": [names], "here"} or None when nothing is on file yet."""
    try:
        import backup_popup
        w = backup_popup.saved_place()
    except (Exception, SystemExit):  # noqa: BLE001
        return None
    if not w:
        return None
    return {"drive": str(w.get("drive") or ""), "folders": [str(x) for x in w.get("folders") or []][:12], "here": bool(w.get("here"))}


def data():
    """What /backups-data answers. Each part fails soft: a queue that can't be read is said as that ("problem"),
    never as "no backups yet"."""
    import home_base
    out = {"ok": True, "rows": [], "where": where_now(), "stamp": ""}
    try:
        groups = home_base.backups()
        try:
            look_again(groups)
        except (Exception, SystemExit) as e:  # noqa: BLE001  (an extra look: the list itself is still drawn)
            _log(f"the extra look at the backups failed ({e.__class__.__name__})")
        out["rows"] = rows(groups)
    except (Exception, SystemExit) as e:  # noqa: BLE001  (an unreadable queue.json ends edit_queue.load with SystemExit)
        out["problem"] = e.__class__.__name__
    try:
        import home
        out["stamp"] = home.fingerprint()
    except (Exception, SystemExit):  # noqa: BLE001
        pass
    return out


# ---------------------------------------------------------------- rename, through the one rename job

def _shoot(sid):
    """The queue's own record of a shoot, by its id, or None."""
    import edit_queue
    if not isinstance(sid, str) or not 0 < len(sid) <= 200:
        return None
    return next((s for s in edit_queue.load().get("shoots") or [] if isinstance(s, dict) and s.get("id") == sid), None)


def _found(s):
    """The records to LOOK at for one row: home_base's own answer (the editing queue's too), which also finds this very
    backup on a new drive everything was copied across to. Rename asks _records_of below, which never does: nothing is
    changed on a drive that is not the one on record."""
    import home_base
    if isinstance(s.get("studio"), str) and hasattr(home_base, "records_of_row"):
        return home_base.records_of_row(s)
    return _records_of(s)


def _records_of(s):
    """The records of the backup a queue row is about, where they are today: T6 (v26 drive safety), a row that notes
    its drive is found on that drive under whatever name it has now, and never on another drive at the old path."""
    import home_base
    import where
    if not isinstance(s.get("studio"), str):
        return None
    note = _note_of(s)
    if hasattr(home_base, "records_today") and hasattr(home_base, "note_of"):       # the one reading of a row's drive, shared
        return home_base.records_today(s["studio"], home_base.note_of(s) or note)
    if note:
        there = where.today(s["studio"], note)
        if there is not None:
            return home_base.records_of(str(there))
        here = this_computer.drive_id(s["studio"])
        if here and str(here) != str(note["id"]):
            return None
    return home_base.records_of(s["studio"])


_RENAMING = threading.Lock()


def rename(body):
    """POST /backups-rename. (answer, code). Every field checked; only a shoot the queue lists, only its own
    backup's own shoot; then the same checks the Name your shoots page makes, and the one rename job."""
    import name_shoots
    if not isinstance(body, dict) or set(body) != {"id", "name"} or not isinstance(body["id"], str) or not isinstance(body["name"], str):
        return {"ok": False, "words": W("rename_cant")}, 400
    if len(body["name"]) > 400:
        return {"ok": False, "words": W("rename_long").format(n=NAME_MAX)}, 400
    name = " ".join(body["name"].split())
    if not name:
        return {"ok": False, "words": W("rename_empty")}, 400
    if len(name) > NAME_MAX:
        return {"ok": False, "words": W("rename_long").format(n=NAME_MAX)}, 400
    s = _shoot(body["id"])
    if s is None:
        return {"ok": False, "words": W("rename_unknown")}, 404
    sid = s.get("shoot")
    if not s.get("studio") or not isinstance(sid, str) or not sid:
        return {"ok": False, "words": W("rename_no_backup")}, 400
    studio = _records_of(s)
    if studio is None:
        import home_base
        drive, plugged = home_base.drive_here(s.get("folder") or s["studio"])
        note = _note_of(s)
        here = this_computer.drive_id(s["studio"]) if note else None
        if note and here and str(here) != str(note["id"]):      # T6: another drive sits at that path today: theirs is away
            drive, plugged = str(note.get("shown") or note.get("name") or drive or ""), False
        return {"ok": False, "words": home_base.W("b_unplugged").format(drive=drive or home_base.W("another_drive")) if not plugged
                else home_base.W("b_moved")}, 409
    listed = {str(x.get("id")): x for x in (name_shoots._json(studio / "shoots.json", {}) or {}).get("shoots") or []
              if isinstance(x, dict) and x.get("id") and x.get("folder")}
    if sid not in listed:
        return {"ok": False, "words": W("rename_unknown")}, 404
    if " ".join(str(listed[sid].get("name") or "").split()) == name and " ".join(str(s.get("name") or "").split()) == name:
        return {"ok": True, "state": "same"}, 200
    if name_shoots.being_made(studio):
        return {"ok": False, "words": name_shoots.OUR_WORDS["problem"].format(line=name_shoots.BEING_MADE)}, 200
    with _RENAMING:
        state = name_shoots.half_done(studio)
        if state == "stuck":
            say = getattr(name_shoots, "stuck_line", None)      # which log can't be read, in its own plain words
            return {"ok": False, "words": say(studio) if say else name_shoots.OUR_WORDS["needs_look"]}, 200
        if state == "half":
            # a join or a rename of this backup was cut off: that is finished first, whatever was asked here
            name_shoots.start(studio, {}, finish=True)
            return {"ok": False, "words": W("rename_half")}, 200
        why = name_shoots.clashes(studio, {sid: name})
        if why:
            return {"ok": False, "words": why}, 200
        ans = name_shoots.start(studio, {sid: name})
    if not ans.get("ok"):
        return {"ok": False, "words": ans.get("words") or W("rename_cant")}, 200
    return {"ok": True, "state": "working"}, 200


def rename_status(sid):
    """GET /backups-rename-status?id=: {"state": "working" | "done" | "problem" | "none", "words"}."""
    import name_shoots
    s = _shoot(sid)
    studio = _records_of(s) if s else None
    if studio is None:
        return {"ok": False, "state": "none", "words": W("rename_unknown")}
    j = name_shoots.job_for_page(studio)
    if not j:
        return {"ok": True, "state": "none", "words": ""}
    st = j.get("state")
    if st == "working":
        return {"ok": True, "state": "working", "words": W("renaming")}
    if st == "done":
        return {"ok": True, "state": "done", "words": W("saved")}
    return {"ok": True, "state": "problem", "words": " ".join(str(j.get("line") or "").split())[:400] or W("rename_cant")}


# ---------------------------------------------------------------- the page

SECOND_AT = "#opt-second"       # where on the report the second copy is made (report_page.py's own id)


def _script_json(obj):
    return json.dumps(obj, ensure_ascii=False).replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


def page_words():
    import home_base
    d = dict(home_base.WORDS)
    d.update(home_base.OUR_WORDS)
    d.update(WORDS)
    d.update(OUR_WORDS)
    return d


def page_html():
    import backup_popup
    import home
    import home_base
    e = html.escape
    em = lambda t: e(t.replace("<em>", "\x00").replace("</em>", "\x01")).replace("\x00", "<em>").replace("\x01", "</em>")  # noqa: E731
    steps = "".join(f"<div class='step'><i>{n}</i><div><b>{e(W('first_%d' % n))}</b><small>{e(W('first_%ds' % n))}</small></div></div>" for n in (1, 2, 3))
    body = (
        f"<div class='head'><div><h1>{em(W('h1'))}</h1><p class='sub'>{e(W('sub'))}</p></div>"
        f"<div class='go'><button class='new' type='button' id='bkOpen' aria-haspopup='dialog'>{e(W('new'))}</button>"
        f"<button class='lnk' type='button' id='bkFolderTop'>{e(W('folder'))}</button></div></div>"
        f"<div class='where' id='where' hidden><span class='dot' id='whereDot'></span><span>{e(W('saving_to'))} <b id='whereB'></b> "
        f"<span class='q' id='whereOff'></span></span><span class='q'>{e(W('each'))}</span>"
        f"<button class='lnk' type='button' id='whereChange'>{e(W('change'))}</button></div>"
        f"<div class='job' id='bkJob' hidden></div>"
        f"<div class='first' id='first' hidden><p>{e(W('first_p'))}</p><p class='promise'>{e(W('first_promise'))}</p>"
        f"<div class='steps'>{steps}</div><button class='new' type='button' id='firstGo'>{e(W('first_go'))}</button></div>"
        f"<div class='tools'><input class='find' id='find' type='search' placeholder='{e(W('find'), quote=True)}' aria-label='{e(W('find'), quote=True)}'>"
        f"<div class='chips' id='chips'><button type='button' class='on' data-f='' aria-pressed='true'>{e(W('all'))}</button>"
        f"<button type='button' data-f='wait' aria-pressed='false'>{e(W('waiting'))}</button></div></div>"
        f"<div id='list'><p class='none'>{e(W('loading'))}</p></div>")
    head = "const W = " + _script_json(page_words()) + ";const NAME_MAX = %d;const SECOND_AT = %s;" % (NAME_MAX, _script_json(SECOND_AT))
    return ("<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>{e(brand.title(W('title')))}</title><style>{look.head_css()}{home.HOME_LOOK}{CSS}{backup_popup.CSS}</style></head><body>"
            f"<div class='wrap'><div class='bar'>{brand.bar()}"
            f"<a class='homelink' href='/home' aria-label='{e(W('home_aria'), quote=True)}'>{e(W('home'))}</a>"
            f"<span class='when'>{e(home_base.today_words())}</span></div>"
            f"{body}{backup_popup.box_html()}</div>"
            # (the job as the server saw it is drawn at once, in this page's own bar; the box's script keeps it up to date)
            f"<script>{head}{home_base.JS_SHARED}{JS}{backup_popup.script()};window.BK_PAINT(BJOB);</script></body></html>")


# ---------------------------------------------------------------- the routes

def _cross_site(handler):
    return (handler.headers.get("Sec-Fetch-Site") or "").strip().lower() == "cross-site"


def _json(handler, obj, code=200):
    body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
    try:
        handler.send_response(code)
        handler.send_header("Content-Type", "application/json; charset=utf-8")
        handler.send_header("Content-Length", str(len(body)))
        handler.send_header("Cache-Control", "no-store")
        handler.end_headers()
        handler.wfile.write(body)
    except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
        pass


def _log(msg):
    try:
        print("your backups: " + msg, flush=True)
    except (BrokenPipeError, OSError):
        pass


def handle_get(handler, path, query):
    """The posting server has already checked the Host. What the page draws from is for the page only."""
    import arrange
    try:
        if not arrange.our_host(handler) or _cross_site(handler):
            return _json(handler, {"ok": False}, 403)
        if path == "/backups-data":
            return _json(handler, data())
        if path == "/backups-rename-status":
            try:
                ids = parse_qs(query or "", keep_blank_values=True).get("id") or []
            except ValueError:
                ids = []
            if len(ids) != 1:
                return _json(handler, {"ok": False, "state": "none"}, 400)
            return _json(handler, rename_status(ids[0]))
        return _json(handler, {"ok": False}, 404)
    except (Exception, SystemExit) as e:  # noqa: BLE001
        _log(f"GET {path} failed: {e.__class__.__name__}: {str(e)[:200]}")
        return _json(handler, {"ok": False, "words": W("rename_cant")}, 500)


def handle_post(handler, path, query):
    """POST /backups-rename: only from this server's own page (the pickers' guard: Host, Origin, type, length)."""
    import arrange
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
        if path != "/backups-rename":
            return _json(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 404)
        ans, code = rename(body)
        return _json(handler, ans, code)
    except (Exception, SystemExit) as e:  # noqa: BLE001
        _log(f"POST {path} failed: {e.__class__.__name__}: {str(e)[:200]}")
        try:
            _json(handler, {"ok": False, "words": W("rename_cant")}, 500)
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
