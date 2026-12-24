#!/usr/bin/env python3
"""The home base's two screens, and what they read (Nicole's v26, Nov 13; built Nov 14).

The home page (home.py, /home on the posting server; rebuilt after her v28) has four cards, making posts first
(her v29). Two of them lead to a screen of their own, and this file is both of them:

    /backups       Back up a card: what a backup does, the two steps, and "Your backups": every card backed up,
                   newest first (the 10 newest, Show older by month, a search by shoot name)
    /make-posts    SINCE HER v35 (Dec 1) THIS SCREEN IS post_kits.py's: the post kits page, post kits first. What follows
                   describes it as it was through version 11 (make_posts_html_v34, drawn nowhere now):
                   Turn your shoots into posts (Make posts from a shoot before v29; My vault first on its list): what a post kit is ("What's a post kit?", her v27), the three steps
                   (the third happens inside the post kit), and "Your post kits" (the 20 newest, Show older, a
                   search, Archive by hand and Bring it back)

What they show is read fresh, and only read, from what the Assistant already keeps: the editing queue's record
of every backed-up shoot, each backup's own records wherever they are now (before or after it settled:
where.locate), its manifest (is the card safe to format, is there a second copy), the cards of one shoot linked
by shoot_report.py (shoot.json), and the kits in Your Content. Nothing new is stored but one small list:

    ~/.studio/kit-archive.json     {"archived": [kit folder names]}   (kit-archive.prev.json: the list before)

A kit that is archived is only on that list. No kit is ever moved, renamed or deleted.

Routes (all on the posting server, which checks who is asking first):
    GET  /backups, /make-posts     the two screens
    GET  /home-data                what they draw from (JSON; names and numbers, never a path)
    GET  /kit-thumb?kit=&i=        one of a kit's three small pictures, made the first time it is asked for
    POST /kit-archive              {"shoot": "<kit folder>", "archived": true|false}

    python3 home_base.py data      print what /home-data answers (for a look; changes nothing)

Her words are in WORDS, whole (tests/home_base_check.py compares them with her pages both ways). Ours, where
hers has none, are in OUR_WORDS, each a draft for Dustin and Nicole.
"""
import html
import json
import os
import sys
import threading
from datetime import date
from pathlib import Path
from urllib.parse import parse_qs

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import brand  # noqa: E402
import look  # noqa: E402  (the font, the colours and the rules every page shares)
import this_computer  # noqa: E402  (the Mac way and the PC way of everything, in one place)
import where  # noqa: E402  (a drive that comes back under another name)
from where import locate, place_key  # noqa: E402
this_computer.utf8_output()

HOME = Path(os.environ.get("STUDIO_HOME", Path.home() / ".studio"))
ARCHIVE = HOME / "kit-archive.json"
ARCHIVE_PREV = HOME / "kit-archive.prev.json"
RECENT_BACKUPS = 10
POST_CAP = 2000                 # a press on Archive is a few dozen bytes

# ---------- the words ----------
# Nicole's, from her three pages (pages/home-test.html and backups.html, v26; make-posts.html, v27, Nov 17), whole.
# <em> and <b> are hers too (the accent word, the bold start of a step, "post kit" in the lede). {…} is filled in
# by the page.
WORDS = {
    # the home page itself is home.py's (her v28 words are in home.WORDS); these are the lines its buttons share
    "see_report": "See the report",
    "opening_queue": "Opening your editing queue…",
    "opening": "Opening…",
    "opening_report": "Opening the report…",
    "not_running": "The Assistant isn't running right now. Ask the Assistant to show the home page.",
    "copy": "Copy",
    "copied": "Copied",
    "back_home": "Back to home",
    # Your backups (her v31 pages/your-backups.html, Nov 22): only the heading and the list. Backing up happens in
    # the box on the home page (backup_popup.py), so her v26 explanation, the two steps and "Paste this in the
    # chat" are gone from this screen; "backup now" in the chat still works (b_say is what the chat is told).
    "b_h1": "Your <em>backups.</em>",
    "b_say": "backup now",
    "b_say_list": "Every card you've backed up, newest first. Open a shoot's folder to start editing, or see its report.",
    "b_find": "Find a shoot by name",
    "loading": "Loading…",
    "b_cant": "I can't reach the Assistant's records right now.",
    "st_waiting": "Waiting to be edited",
    "st_edited": "Edited",
    "st_just": "Just for you",
    "st_due": "To edit, {due}",
    "b_unplugged": "This one's on {drive}. Plug it in to open it.",
    "another_drive": "another drive",
    "b_moved": "I can't find this folder anymore. If you moved or renamed it in Finder, tell the Assistant where it went.",
    "open_folder": "Open this folder",
    "card_n": "card {n}",
    "cards_n": "{n} cards",
    "safe": "{card} safe to format",
    "safe_card": "Card",
    "safe_cards": "Cards",
    "needs_look": "Something needs a look: see the report",
    "second_yes": "Second copy made",
    "second_no": "No second copy",
    "not_plugged": "On {drive}, not plugged in",
    "backed_up": "Backed up {day}",
    "b_none": "Nothing backed up yet. Your backups show up here.",
    "b_no_match": "No shoot called \"{q}\" yet.",
    "b_only": "Show only the 10 most recent",
    "b_older": "Show {n} older backup{s}",
    # Turn your shoots into posts (her v29 title, pages/make-posts-preview.html; "Make posts from a shoot" and its
    # "Step 3 of your workflow" eyebrow are gone: the home page no longer numbers steps)
    "m_h1": "Turn your shoots <em>into posts.</em>",
    "m_lede": "When your editing is done, start here. For each shoot you'd like to make posts from, we'll build you a <b>post kit</b>, and together we'll create your reels, carousels, single photos, stories and captions. Whatever you need to support your social media.",
    "m_what_h": "What's a post kit?",
    "m_what_p": "It's one place for everything you'll post from a shoot. Inside your post kit is where you make it all: build your reels, design your carousels and stories, and write your captions. When a piece is ready, it goes on your posting calendar. Nothing is ever posted for you.",   # Dec 3: one set of dates
    "m_steps": "How to make a post kit from a shoot",
    "m_s1": "<b>Choose the folder with your finished photos.</b>",
    "m_pick": "Select the folder with your finished photos",
    "m_s1_small": "The Assistant makes its own copies of the JPEGs in that folder. Your originals aren't moved or changed.",
    "m_picking": "Pick the folder in the window that just opened…",
    "m_s2": "<b>Then paste this in the chat:</b>",
    "m_say": "make my posts",
    "m_s2_small": "I'll bring your photos in and open your new post kit. You'll find it below any time, too.",
    "m_s3": "<b>Make your posts inside your post kit.</b>",
    "m_s3_small": "Pick what you want to make: a reel, a carousel, stories or a caption. Each one walks you through it.",
    "m_h2": "Your post kits",
    "m_say_list": "Your most recent shoots, newest first. Click one to open its post kit. When a shoot's posts are done, archive it to tidy this list; nothing is deleted.",
    "m_find": "Find a post kit by shoot name",
    "m_cant": "I can't reach your shoots right now.",
    "open_kit": "Open the post kit",
    # v29: My vault, always the first card, on a row of its own (her make-posts-preview.html)
    "v_name": "My vault",
    "v_small": "All your shoots in one post kit · {n} photos",
    "archive": "Archive",
    "bring_back": "Bring it back",
    "no_date": "No date",
    "m_no_match": "No post kit called \"{q}\" yet.",
    "m_none": "No post kits yet. Choose a folder of finished photos above to make your first.",
    "m_only": "Show only the 20 most recent",
    "m_older": "Show {n} older post kit{s}",
    "archived_n": "Archived ({n})",
    "didnt_work": "That didn't work.",
    "not_a_kit": "That shoot isn't in your content folder.",
}

# v36 section 6: the version 11 screen (make_posts_html_v34, JS_MAKE, PASTE_STEP) is gone; its words stay in WORDS
# because they are hers and the fidelity test reads them.

# Ours, where hers has none. Each is a draft for Dustin and Nicole.
OUR_WORDS = {
    # (the version 11 screen's lines, kept with the rest of its words) the name box when the folder's name is
    # taken (the line that says so is new_shoot.WORDS["taken"]), and the single posts under the post kits
    "m_name_label": "A name for this shoot",
    "m_name_go": "Use this name",
    "m_didnt": "That didn't work. Try again in a moment.",
    "m_singles_h": "Single posts",
    "m_singles_say": "The posts you made from just one video. Click one to open it.",
    "m_single_talk": "Talking to camera",
    "m_single_clip": "A clip",
    "m_single_open": "Open it",
    # a sample backup (night.py --sample, for tests) is never called safe to format; the report's own words
    "sample_keep": "Keep the card: this was a sample",
    # a FOLDER was backed up (Back up a folder instead), so there is no card to call safe to format (Nov 23 review)
    "folder_safe": "Copied and checked",
    # a backed-up shoot that holds video clips: a clip is never called a photo (Dustin, Nov 11)
    "clips": "video clip",
    # the home page saved as a file (home.py page), which can't ask the Assistant anything
    "offline": "This is a saved copy. Ask the Assistant to “show the Assistant” for the live one.",
    # the My vault card (v29): one photo is "1 photo" (hers is a template that always says "photos"), and the
    # lines its one press can end with
    "v_small_one": "All your shoots in one post kit · 1 photo",
    "v_opening": "Opening your vault…",
    "v_cant": "Your vault couldn't be opened just now. Try again in a moment.",
    # the phone-width Back to home button, as on every other page
    "home_short": "Home",
}


def W(key):
    return WORDS[key] if key in WORDS else OUR_WORDS[key]


# ---------- the look: Nicole's home-test.css, in the Assistant's own colours and font (look.py) ----------
CSS = r"""
.wrap{max-width:1040px;margin:0 auto;padding:0 clamp(16px,4vw,40px) 4rem}
.bar{display:flex;align-items:center;gap:1rem;min-height:64px;border-bottom:1px solid var(--line)}
.brand{white-space:nowrap}.brand b{font:600 16px/1 var(--sans)}.brand small{display:block;margin-top:4px;font:600 10px/1 var(--sans);letter-spacing:.14em;text-transform:uppercase;color:var(--coral-2)}
.bar .when{margin-left:auto;font:500 13px/1 var(--sans);color:var(--ink-2);text-align:right}
.bar .homelink .short{display:none}@media(max-width:560px){.bar .homelink .long{display:none}.bar .homelink .short{display:inline}}
.head{padding:clamp(2rem,5vw,3.2rem) 0 .8rem;display:grid;gap:.6rem}
h1{margin:0;font:600 clamp(32px,4.6vw,54px)/1.03 var(--sans);letter-spacing:-.035em}
.lede{margin:0;color:var(--ink-2);font-size:clamp(16px,1.4vw,18px);max-width:42em}
.lede.wide{max-width:none}.head .lede+.lede{margin-top:.2rem}
.offline{margin:0;color:var(--coral-2);font-size:14px}
.sec{margin-top:2rem}.sec h2{margin:0 0 .3rem;font:600 13px/1.3 var(--sans);letter-spacing:.12em;text-transform:uppercase;color:var(--ink-2)}
.sec .say{margin:0;color:var(--ink-2);font-size:14.5px}
.todayl{display:grid;gap:.5rem;margin:.6rem 0 0;padding:0;list-style:none}
.todayl li{display:flex;gap:.6rem;align-items:baseline;font-size:15px;min-width:0}
.todayl li>span{min-width:0;overflow-wrap:anywhere}
.todayl li::before{content:'';width:8px;height:8px;border-radius:50%;background:var(--ocean);flex:none;transform:translateY(-1px)}
.todayl li.late::before{background:#C2412D}.todayl li.soon::before{background:#D9A400}.todayl li.card::before{background:var(--coral)}
.flow{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(280px,100%),1fr));gap:14px;padding:.9rem 0 .4rem}
.item{position:relative;display:grid;gap:.45rem;align-content:start;text-align:left;padding:20px 22px;border:0;border-radius:20px;background:var(--paper);box-shadow:0 1px 0 var(--line);cursor:pointer;font:inherit;color:inherit;text-decoration:none;transition:transform .3s var(--ease),box-shadow .3s var(--ease)}
.item:hover{transform:translateY(-3px);box-shadow:0 0 0 2px var(--coral),0 12px 32px rgba(31,36,48,.10)}
.item .k{display:inline-grid;place-items:center;width:26px;height:26px;border-radius:50%;background:var(--coral-l);color:var(--coral-2);font:700 12.5px/1 var(--sans)}
.item .n{font:600 20px/1.15 var(--sans);letter-spacing:-.02em}.item .n em{font:inherit;font-style:normal;color:var(--coral-2)}
.item p{margin:0;color:var(--ink-2);font-size:14.5px}
.item .go{font:600 13px/1 var(--sans);color:var(--coral-2);margin-top:.2rem}
.item.minor{background:transparent;box-shadow:inset 0 0 0 1.5px var(--line)}
.btn{display:inline-flex;align-items:center;gap:.4rem;font:600 13px/1 var(--sans);padding:9px 13px;border-radius:999px;border:1.5px solid var(--line);background:var(--paper);color:var(--ink);cursor:pointer;text-decoration:none}
.btn:hover{border-color:var(--ink)}.btn.solid{background:var(--ink);color:#fff;border-color:var(--ink)}.btn.solid:hover{background:var(--coral-2);border-color:var(--coral-2)}
.btn.coral{background:var(--coral);color:var(--ink);border-color:var(--coral)}.btn[disabled]{opacity:.55;cursor:default}
.whatkit{margin:.4rem 0 1.4rem;padding:1rem 1.2rem;border-radius:18px;background:var(--paper);box-shadow:0 1px 0 var(--line);max-width:52em;min-width:0}
.whatkit .wk-h{margin:0 0 .25rem;font:600 15px/1.3 var(--sans)}
.whatkit p{margin:0;color:var(--ink-2);font-size:15px;line-height:1.55;overflow-wrap:anywhere}
.steps-title{margin:1.6rem 0 0;font:600 13px/1.3 var(--sans);letter-spacing:.12em;text-transform:uppercase;color:var(--ink-2)}
.steps{border-radius:22px;padding:22px 26px;margin-top:1.2rem;display:grid;gap:1rem;background:var(--paper);color:var(--ink);box-shadow:0 1px 0 var(--line),0 0 0 2px var(--coral-l)}
.steps .st{display:grid;grid-template-columns:32px minmax(0,1fr);gap:.8rem;align-items:start}
.steps .num{display:grid;place-items:center;width:30px;height:30px;border-radius:50%;background:var(--coral);color:#fff;font:700 14px/1 var(--sans)}
.steps b{color:var(--ink)}.steps p{margin:.1rem 0 .5rem;font-size:15.5px}.steps small{color:var(--ink-2);font-size:13px}
.steps small.block{display:block;margin-top:.5rem}
.steps .status{color:var(--coral-2);font:600 13.5px/1.4 var(--sans);overflow-wrap:anywhere}
.steps .st>div{min-width:0}
.mname{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-top:.6rem}.mname[hidden]{display:none}
.mname label{font-size:13px;color:var(--ink-2)}.mname input{font:500 15px/1 var(--sans);padding:9px 12px;border-radius:10px;border:1.5px solid var(--line);background:var(--cream);color:var(--ink);min-width:0;flex:1 1 180px;max-width:320px}
.paste{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:.4rem}
.paste .words{font:500 17px/1 var(--sans);background:var(--cream);color:var(--ink);padding:11px 14px;border-radius:12px;border:1.5px solid var(--line)}
.paste .copy{font:600 13px/1 var(--sans);padding:11px 16px;border-radius:999px;border:0;background:var(--ink);color:#fff;cursor:pointer}.paste .copy:hover{background:var(--coral-2)}
.note{display:block;font-size:13px;color:var(--ink-2);margin-top:6px;min-height:1em}.steps .note{color:var(--coral-2)}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(240px,100%),1fr));gap:12px;padding:.8rem 0 .4rem}
.shoot{display:grid;gap:.5rem;align-content:start;padding:12px;border-radius:18px;background:var(--paper);box-shadow:0 1px 0 var(--line);min-width:0}
.shoot .ph{display:grid;grid-template-columns:repeat(3,1fr);gap:4px}
.shoot .ph img,.shoot .ph i{display:block;width:100%;aspect-ratio:1;object-fit:cover;border-radius:8px;background:var(--sand-l)}
.shoot b{font:600 15px/1.25 var(--sans);overflow-wrap:anywhere}.shoot small{color:var(--ink-2);font-size:12.5px}
.shoot .acts{display:flex;gap:6px;flex-wrap:wrap}
.shoot.vk{background:var(--ink);color:#fff}.shoot.vk small{color:#c9ccd4}.shoot.vk .btn.solid{background:var(--coral);border-color:var(--coral);color:var(--ink)}
.shoot.vk .btn.solid:hover{background:#fff;border-color:#fff}.shoot.vk .ph i{background:rgba(255,255,255,.12)}
.shoot.vk .note{color:#fff;flex-basis:100%}
#vaultRow:empty{display:none}
.backup{background:var(--paper);border-radius:22px;padding:1.1rem 1.2rem 1rem;margin-top:1rem;box-shadow:0 1px 0 var(--line)}
.backup .top{display:flex;align-items:center;justify-content:space-between;gap:.8rem;flex-wrap:wrap}
.backup h3{margin:0;font:600 19px/1.2 var(--sans);letter-spacing:-.01em;overflow-wrap:anywhere}.backup .meta{color:var(--ink-2);font-size:13.5px;overflow-wrap:anywhere}
.backup .top>div{min-width:0}
.backup .cards{grid-template-columns:repeat(auto-fill,minmax(min(220px,100%),1fr))}
.backup .shoot{background:var(--cream);box-shadow:none}
.empty{color:var(--ink-2);font-size:15px;padding:.6rem 0;overflow-wrap:anywhere}
details.arch{margin-top:1.4rem}details.arch summary{cursor:pointer;font:600 14px/1.3 var(--sans);color:var(--ink-2)}
.more{margin-top:.6rem}
.find{margin:.8rem 0 .2rem}.find input{width:100%;max-width:420px;font:500 15px/1.2 var(--sans);padding:.7rem 1rem;border-radius:999px;border:1.5px solid var(--line);background:var(--paper);color:var(--ink)}
.find input:focus{outline:none;border-color:var(--coral)}
.pill{display:inline-block;max-width:100%;font:600 11.5px/1.2 var(--sans);padding:6px 9px;border-radius:999px;background:var(--sand-l);color:var(--ink-2)}
.shoot .pill{width:max-content}
.pill.ok{background:var(--long-l);color:var(--long)}.pill.soon{background:var(--sun-l);color:#8A6A00}.pill.late{background:#F8E1DC;color:#C2412D}
.flags{display:flex;gap:6px;flex-wrap:wrap;justify-content:flex-end}
.acts.stack{flex-direction:column;align-items:stretch}.acts.stack .btn{justify-content:center}
.shoot .warn{margin:0;font-size:13px;color:var(--coral-2);line-height:1.4}
h3.month{margin:1.6rem 0 0;font:600 14px/1.3 var(--sans);color:var(--ink-2)}
"""

# What the home page and both screens share (Nicole's home-test.js, without her test-only lines).
JS_SHARED = r"""
const $ = id => document.getElementById(id);
const live = location.protocol.startsWith('http');
const esc = t => String(t == null ? '' : t).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const fill = (t, o) => String(t).replace(/\{(\w+)\}/g, (m, k) => (o && k in o) ? o[k] : m);
const many = n => Number(n).toLocaleString('en-US');
// The app's browser pane refuses navigator.clipboard but honors execCommand('copy') from a click (Dustin, Oct 30).
function copyText(t){
  try { const a = document.createElement('textarea'); a.value = t; a.setAttribute('readonly', ''); a.style.cssText = 'position:fixed;top:0;left:0;opacity:0'; document.body.appendChild(a); a.focus(); a.select(); const ok = document.execCommand('copy'); a.remove(); if (ok) return true; } catch (e) {}
  if (navigator.clipboard) { navigator.clipboard.writeText(t).catch(() => {}); return true; }
  return false;
}
function wireCopies(root){
  (root || document).querySelectorAll('.copy').forEach(b => b.onclick = () => { if (copyText(b.dataset.copy)) { b.textContent = W.copied; setTimeout(() => b.textContent = W.copy, 1500); } });
}
function note(el, t){ let m = el.nextElementSibling; if (!m || !m.classList.contains('note')) { m = document.createElement('span'); m.className = 'note'; el.after(m); } m.textContent = t; }
async function assistant(path, el, wait){         // one of the Assistant's own actions (open a folder, a report, pick a folder)
  if (el && wait) note(el, wait);
  if (!live) { if (el) note(el, W.not_running); return; }
  try { const r = await fetch(path, {cache: 'no-store'}); const d = await r.json(); if (d.url) { location.href = d.url; return d; } if (el) note(el, d.words || ''); return d; }
  catch (e) { if (el) note(el, W.not_running); }
}
function clicked(item){ if (!live) return; try { fetch('/clicked', {method: 'POST', keepalive: true, headers: {'Content-Type': 'application/json'}, body: JSON.stringify({item})}).catch(() => {}); } catch (e) {} }
function niceDay(iso){ try { const d = new Date(String(iso).slice(0, 10) + 'T12:00:00'); if (isNaN(d)) return ''; return d.toLocaleDateString('en-US', {month: 'short', day: 'numeric', year: 'numeric'}); } catch (e) { return ''; } }
function monthOf(iso){ try { const d = new Date(String(iso).slice(0, 10) + 'T12:00:00'); if (isNaN(d)) return ''; return d.toLocaleDateString('en-US', {month: 'long', year: 'numeric'}); } catch (e) { return ''; } }
// "212 photos and 6 video clips": a clip is never called a photo (clips.words, in the page's own hand)
function countWords(p, c){ p = p || 0; c = c || 0; const a = many(p) + ' photo' + (p === 1 ? '' : 's'), b = many(c) + ' ' + W.clips + (c === 1 ? '' : 's'); return (p && c) ? a + ' and ' + b : (c ? b : a); }
async function homeData(){ const r = await fetch('/home-data', {cache: 'no-store'}); if (!r.ok) throw new Error('no'); return r.json(); }
// When anything the page shows may have changed (a backup lands, a kit is made, a card goes in), ask again.
function watch(stamp, again){ if (!live) return; let last = stamp; setInterval(async () => { try { const r = await fetch('/home-state', {cache: 'no-store'}); const t = (await r.text()).trim(); if (t && last && t !== last) { last = t; again(); } else if (t && !last) last = t; } catch (e) {} }, 4000); }
"""

# (The Your backups screen's own script, styles and words are backups_page.py's since her v35: one row per shoot.)



def words_js():
    """Every line a page's script may show, as one object. "</" never ends the script early."""
    d = dict(WORDS)
    d.update(OUR_WORDS)
    return "const W = " + json.dumps(d, ensure_ascii=False).replace("</", "<\\/") + ";"


def back_home():
    return ("<a class='homelink' href='/home'><span aria-hidden='true'>&larr;</span>"
            f"<span class='long'>{html.escape(W('back_home'))}</span><span class='short'>{html.escape(W('home_short'))}</span></a>")


def today_words():
    try:
        import edit_queue
        d = edit_queue.today()
    except Exception:  # noqa: BLE001
        d = date.today()
    return d.strftime("%A, %B ") + str(d.day)


def _page(title, body, script):
    e = html.escape
    return ("<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>{e(brand.title(title))}</title><style>{look.head_css()}{CSS}</style></head><body>"
            f"<div class='wrap'><div class='bar'>{back_home()}{brand.bar()}<span class='when'>{e(today_words())}</span></div>"
            f"{body}</div><script>{words_js()}{JS_SHARED}{script}</script></body></html>")


def _paste(words):
    e = html.escape
    return (f"<div class='paste'><span class='words'>{e(words)}</span>"
            f"<button class='copy' data-copy='{e(words, quote=True)}'>{e(W('copy'))}</button></div>")


def backups_html():
    """Your backups: a list of shoots by month since her v35 (section 5). The page is backups_page.py's; what it
    reads is still backups() below."""
    import backups_page
    return backups_page.page_html()


def make_posts_html():
    """The post kits page. Since Nicole's v35 (Dec 1) it is post_kits.py's: the post kits first, in the home look.
    This address (/make-posts) is unchanged, so the home page's Post kits tile and every link still land on it."""
    import post_kits
    return post_kits.page_html()


# ---------- what the screens read ----------

def records_of(spelled):
    """The records folder of a backup, wherever it is now (before or after it settled), or None when it can't be
    found (the drive unplugged, the records gone)."""
    if not spelled:
        return None
    p = Path(spelled)
    for cand in ([p, p.parent] if p.name == "_studio" else [p]):
        try:
            return locate(cand)[1]
        except (SystemExit, OSError):
            continue
    return None


def note_of(row):
    """The note of which drive a list's row is on (where.drive_note: {"name", "shown", "id", "rel"}), under whatever
    name the row keeps it; None for a row saved before such notes (then nothing about its drive is guessed)."""
    if not isinstance(row, dict):
        return None
    return next((v for v in row.values() if isinstance(v, dict) and "rel" in v and ("id" in v or "name" in v)), None)


def records_today(spelled, note=None):
    """records_of, for a row that carries a drive note (drive safety, T6): the same drive plugged in under another
    name is followed by its own ID, and another drive that happens to sit at the old path is never taken for it.
    With no note it is records_of, unchanged. Only looks."""
    if not note or not spelled:
        return records_of(spelled)
    want = note.get("id")
    try:
        at = where.today(spelled, note)
        if at is None:                                  # not there under its own name: a day folder that has settled
            root = this_computer.drive_there(note, strict=True)     # (records_of finds where it went), or a drive that is away
            at = Path(root).joinpath(*[x for x in str(note.get("rel") or "").split("/") if x]) if root else None
        if at is None or at.name != Path(spelled).name:             # a note of some other folder: never followed
            at = Path(spelled)
        rec = records_of(str(at))
        if rec is not None and want:
            here = this_computer.drive_id(rec)
            if here and str(here) != str(want):
                return None
        return rec
    except Exception:  # noqa: BLE001  (can't tell: as before)
        return records_of(spelled)


def records_of_row(row):
    """The records of the backup one row of the editing queue is about, where they are today, or None: records_today
    by the row's own drive note. And (T6) when the drive at the recorded place has another ID but holds this very
    backup at this very place (a new drive under the old name with everything copied across), that is it: the
    queue's own rule (edit_queue.studio_now), so Your backups and the queue always answer alike. It finds the shoot;
    it is never why a backup is called checked: what was copied across to that drive was never read back by us."""
    note = note_of(row)
    rec = records_today(row["studio"], note)
    if rec is None and note:
        try:
            import edit_queue
            now = edit_queue.studio_now(row)
            rec = records_of(str(now)) if now else None
        except (Exception, SystemExit):  # noqa: BLE001  (can't tell: as records_today says)
            rec = None
    return rec


def settings_unreadable():
    """The plain line to say when the Assistant's settings are there and can't be read (drive safety, T16), else None.
    None for a first-timer: no settings file at all is not this."""
    import studio_file
    try:
        return studio_file.CANT_READ if not studio_file.load() and studio_file.cant_read() else None
    except Exception:  # noqa: BLE001
        return None


class SettingsUnreadable(Exception):
    """The Assistant's settings can't be read, so where Your Content is isn't known: never "no post kits"."""


def drive_here(path):
    """(the drive's name, is it plugged in) for a folder that isn't there. A folder on no named drive (the
    computer's own disk) is (None, True): it was moved or renamed, not unplugged."""
    try:
        name = this_computer.drive_words(path)
    except Exception:  # noqa: BLE001
        name = None
    if not name:
        return None, True
    p = Path(path)
    try:
        if this_computer.WINDOWS and p.drive:
            return name, os.path.exists(p.drive + "\\")
        parts = p.parts
        return name, Path(parts[0], parts[1], parts[2]).is_dir()
    except (OSError, IndexError):
        return name, False


_STATUS = {}                    # a manifest read once per change (it can be a megabyte for a full card)
_STATUS_LOCK = threading.Lock()


def backup_status(studio):
    """How a backup stands, from its own manifest: {"known", "safe", "second", "sample", "folder"} (folder: a
    folder was backed up, not a memory card, so nothing is called safe to format).
    safe: True only when it finished with no problems, every file's copy checked (the second copy too, when there
    is one), and it was not a sample; False when it has not finished or something went wrong, and when the backup
    itself says part of the card would not list or a photo of the folder was only in iCloud ("unlisted", "not_here";
    drive safety, D6 and D13): those were never copied, so it is never "every photo checked"; False too while the settle
    says photos of it on the drive no longer match the card (T24, settle.settled_notes); None for a sample
    that is otherwise fine (a sample is never called safe to format), and when the manifest can't be read.
    "words": only there for those two, the plain line that says it."""
    st = _manifest_status(studio)
    if st["safe"] is not False:                 # asked every time: the settle's log changes without the manifest changing
        try:
            import backup_job
            line = backup_job.damaged_in(studio)
        except (Exception, SystemExit):  # noqa: BLE001  (can't be told: as the manifest has it; the one answer is settle.keep_card)
            line = ""
        if line:
            st.update(safe=False, words=line)
    return st


def _manifest_status(studio):
    f = Path(studio) / "manifest.json"
    try:
        st = f.stat()
        key = (str(f), st.st_mtime_ns, st.st_size)
    except OSError:
        return {"known": False, "safe": None, "second": False, "sample": False, "folder": False}
    with _STATUS_LOCK:
        if key in _STATUS:
            return dict(_STATUS[key])
    out = {"known": False, "safe": None, "second": False, "sample": False, "folder": False}
    try:
        m = json.loads(f.read_text(encoding="utf-8"))
        files = m.get("files") or {}
        second = bool(m.get("second"))
        good = (bool(m.get("finished")) and not m.get("problems") and bool(files)
                and not m.get("unlisted") and not m.get("not_here")
                and all((v.get("dest") or {}).get("ok") for v in files.values())
                and (not second or all((v.get("second") or {}).get("ok") for v in files.values())))
        sample = bool(m.get("sample"))
        out = {"known": True, "safe": (None if sample else True) if good else False,
               "second": second and all((v.get("second") or {}).get("ok") for v in files.values()) and bool(files),
               "sample": sample, "folder": m.get("source_kind") == "folder"}
        if m.get("unlisted") or m.get("not_here"):
            import backup_job
            out["words"] = backup_job.OUR_WORDS["unlisted_folder" if out["folder"] else "unlisted"]
    except (OSError, ValueError, AttributeError, TypeError):
        pass
    with _STATUS_LOCK:
        if len(_STATUS) > 2000:
            _STATUS.clear()
        _STATUS[key] = dict(out)
    return out


def _thumb_ok(t):
    """A shoot's small picture as the queue itself writes it ("queue-thumbs/<id>/0.jpg"), and nothing else: never
    an absolute path, never ".." (a queue file changed by hand must not put a path on the page)."""
    if not isinstance(t, str) or not t.startswith("queue-thumbs/") or "\\" in t:
        return False
    parts = t.split("/")
    if any(p in ("", ".", "..") for p in parts):
        return False
    try:
        return (HOME / t).is_file()
    except (OSError, ValueError):
        return False


def _due(edit_queue, iso):
    """A due date in the queue's own words; None for none, and for one that is not a day (a shoot is still shown)."""
    try:
        return edit_queue.due_words(iso) if iso else None
    except (ValueError, TypeError):
        return None


_RANK = {"waiting": 0, "finished": 1, "archived": 2}


def backups(q=None):
    """Every backup the editing queue knows, as the Back up a card screen shows them: the cards of one shoot
    together (linked by shoot_report.py, never by name), newest first. Names and numbers only, never a path.
    A backup is its records folder as it is found NOW: two queue records that spell one backup's records two ways
    (the day folder it settled out of, and where it settled to) are one backup, never "2 cards". One odd record
    in the queue is left out; it never takes the other backups with it."""
    import edit_queue
    import shoot_report
    q = q or edit_queue.load()
    today = edit_queue.today().isoformat()
    by, found_at = {}, {}
    for s in q.get("shoots") or []:
        try:
            if not isinstance(s, dict) or not s.get("studio") or not isinstance(s["studio"], str):
                continue
            note = note_of(s)
            look_at = (s["studio"], str(note.get("id") or note.get("name")) if note else None)
            if look_at not in found_at:                         # each spelling looked up once
                rec = records_today(s["studio"], note)
                # True: another drive sits at this very path today, with a backup of its own there: not this one
                found_at[look_at] = (rec, rec is None and bool(note) and records_of(s["studio"]) is not None)
            rec, other_drive = found_at[look_at]
            carried = records_of_row(s) if other_drive else None        # ... unless that backup there is this very one
            if carried:
                rec, other_drive = carried, False
            try:
                # (a backup whose drive has another name today: its folder is read from the records found there)
                folder = None if other_drive else edit_queue.folder_of(dict(s, studio=str(rec)) if note and rec else s)
            except Exception:  # noqa: BLE001
                folder = None
            found = bool(folder) and folder.is_dir()
            drive, plugged = (None, True) if found else drive_here(folder or s.get("folder") or s["studio"])
            if other_drive:
                drive, plugged = str(note.get("shown") or note.get("name") or "") or None, False
            st = s.get("status", "waiting")
            st = st if st in ("waiting", "finished") else "archived"
            due = s.get("due") if (st == "waiting" and isinstance(s.get("due"), str)) else None
            shoot = {
                "id": str(s["id"]), "name": str(s.get("name") or ""), "shot": s.get("shot") if isinstance(s.get("shot"), str) else None,
                "count": s.get("count") if isinstance(s.get("count"), int) else 0, "clips": s.get("clips") if isinstance(s.get("clips"), int) else 0,
                "status": st, "due": _due(edit_queue, due), "late": bool(due) and due < today,
                "thumbs": [t for t in (s.get("thumbs") or [])[:3] if _thumb_ok(t)],
                "drive": drive, "plugged": plugged, "found": found}
            added = s.get("added") if isinstance(s.get("added"), str) else ""
        except Exception:  # noqa: BLE001
            continue
        key = place_key(rec or s["studio"])
        if other_drive:
            key = (key, str(note.get("id")))    # never joined to the backup of the drive that is there today
        b = by.setdefault(key, {"studio": s["studio"], "rec": rec, "added": "", "shoots": [], "_ids": {}, "_away": (key, drive) if other_drive else None, "_carried": bool(carried)})
        b["added"] = max(b["added"], added)
        # the same shoot of the same backup listed twice in the queue (once per spelling) shows once: the one
        # still to edit, else the delivered one, else the first
        sid = s.get("shoot")
        if rec and isinstance(sid, str) and sid in b["_ids"]:
            at = b["_ids"][sid]
            if _RANK[shoot["status"]] < _RANK[b["shoots"][at]["status"]]:
                b["shoots"][at] = shoot
            continue
        if rec and isinstance(sid, str):
            b["_ids"][sid] = len(b["shoots"])
        b["shoots"].append(shoot)
    groups = {}
    for b in by.values():
        rec = b.pop("rec")
        b.pop("_ids", None)
        away = b.pop("_away", None)
        carried = b.pop("_carried", False)
        key, card_no = away[0] if away else place_key(rec or b["studio"]), 1
        if rec:
            b.update(backup_status(rec))
            if carried and b["safe"]:
                b["safe"] = None                    # copied across to another drive by hand: we never checked that copy
            b["drive"], b["plugged"] = None, True
            try:
                link = shoot_report.read(rec, heal=False)
            except Exception:  # noqa: BLE001
                link = None
            if link:
                # one shoot on several cards: every card of it carries the same list, so the first card's own
                # records (wherever they are now) name the group
                me = next((c for c in link["cards"] if c.get("found") and place_key(c["found"]) == place_key(rec)), None)
                first = min(link["cards"], key=lambda c: c.get("card") or 0)
                if me:
                    card_no = int(me.get("card") or 1)
                    key = "shoot:" + place_key(first.get("found") or first.get("records") or rec)
        else:
            b.update({"known": False, "safe": None, "second": False, "sample": False})
            b["drive"], b["plugged"] = (away[1], False) if away else drive_here(b["studio"])
        b["card_no"] = card_no
        g = groups.setdefault(key, {"added": "", "backups": []})
        g["added"] = max(g["added"], b["added"])
        g["backups"].append(b)
    out = []
    for g in groups.values():
        g["backups"].sort(key=lambda b: (b["card_no"], b["added"]))
        for b in g["backups"]:
            b.pop("studio", None)
        out.append(g)
    out.sort(key=lambda g: g["added"], reverse=True)
    return out


def pointed_picture(kit, rec, row):
    """ours (kit points): a picture of a photo a post kit POINTS at, for a small tile (a grid tile, a card's picture):
    the kit's own small copy of it, so the tile is the same with the photo's drive unplugged; the photo itself only
    when no copy is made yet and it can be read right now. None when there is neither. Only for a row of the kit's
    list that carries "kp"; the full-size photo is never needed for a tile."""
    import arrange
    for size in (arrange.SIZES["l"], arrange.SIZES["s"]):
        p = arrange.copy_to_serve(kit, rec, row, size)
        if p is not None:
            return p
    return arrange.photo_path(kit, rec, row)


def pointed_pictures(kit, rec, most):
    """ours (kit points): the first `most` of a pointing kit's photos that have a picture (pointed_picture), in the
    order of its numbered list: what kit.photo_list gives these tiles for every other kind of kit."""
    import arrange
    out = []
    for row in arrange.sheet_rows(kit):
        p = pointed_picture(kit, rec, row)
        if p is not None:
            out.append(p)
        if len(out) == most:
            break
    return out


def kits():
    """Every shoot folder in Your Content that holds a kit record, newest first, with whether it is archived.
    A kit whose page was never written is listed too (the page is built when it is opened)."""
    import posts
    h = posts.home()
    if not h:
        if settings_unreadable():           # can't tell is never "none" (T16): every caller already allows for an error here
            raise SettingsUnreadable()
        return []
    arch = archived()
    out = []
    for k in posts.kits(h):
        d = Path(k["path"])
        if d.is_symlink() or not (d / ".kit" / "kit.json").is_file():
            continue                                    # not a kit the page could open
        try:                                            # pictures only (a stray text file in Photos is no photo), and
            import kit as kit_mod                       # a kit that points at the folder Lightroom exported to
            if kit_mod.is_pointing(d):
                photos = k["photos"]                    # ours (kit points): no Photos folder to look in: the kit's own record's count, the same with its drive unplugged (posts.kits)
            else:
                photos = len(kit_mod.photo_files(kit_mod.photos_dir(d)))
        except (Exception, SystemExit):  # noqa: BLE001
            photos = 0
        day = k.get("date") if isinstance(k.get("date"), str) else ""
        out.append({"folder": k["folder"], "name": str(k.get("name") or k["folder"]), "date": day or "", "photos": photos,
                    "archived": k["folder"] in arch, "_made": str(k.get("made") or "")})
    out.sort(key=lambda k: (k["date"], k["_made"], k["folder"]), reverse=True)     # (as posts.kits: of one day, the kit made last first)
    for k in out:
        del k["_made"]
    return out


def data():
    """What /home-data answers. Each part fails soft, like the home page."""
    import home
    out = {"ok": True, "today": today_words(), "card": None, "groups": [], "kits": [], "vault": None, "stamp": ""}
    try:
        out["card"] = home.card_in()
    except Exception:  # noqa: BLE001
        pass
    try:
        out["groups"] = backups()
    except (Exception, SystemExit) as e:  # noqa: BLE001  (an unreadable queue.json ends edit_queue.load with SystemExit)
        out["problem_backups"] = e.__class__.__name__       # the Back up a card screen then says it can't reach them,
    try:                                                    # never "Nothing backed up yet"; the kits still show
        out["kits"] = kits()
    except (Exception, SystemExit) as e:  # noqa: BLE001
        out["problem_kits"] = e.__class__.__name__
    try:                                                    # the single posts (v33): names and page addresses only
        import one_video
        out["singles"] = [{"folder": x["folder"], "name": x["name"], "date": x["date"], "as": x["as"]} for x in one_video.singles()]
    except (Exception, SystemExit):  # noqa: BLE001
        out["singles"] = []
    try:                                                    # My vault's card (v29): reads only; nothing is made here
        import posts
        import vault_page
        h = posts.home()
        if h and (h / posts.CONTENT_NAME).is_dir():         # no content folder yet: no vault card, as no kits
            out["vault"] = vault_page.card_facts()
    except (Exception, SystemExit):  # noqa: BLE001
        pass
    try:
        out["stamp"] = home.fingerprint()
    except Exception:  # noqa: BLE001
        pass
    return out


# ---------- the kit archive: one small list, kits never moved ----------

_ARCHIVE_LOCK = threading.Lock()


def _archive_read():
    """The archived list as saved: a list of names, or None when the file is there and is not
    {"archived": [names]} (damaged, or changed by hand into something else). No file: an empty list."""
    try:
        raw = ARCHIVE.read_text(encoding="utf-8")
    except FileNotFoundError:
        return []
    except (OSError, ValueError):
        return None
    try:
        d = json.loads(raw)
    except ValueError:
        return None
    if not isinstance(d, dict) or not isinstance(d.get("archived"), list) or not all(isinstance(x, str) for x in d["archived"]):
        return None
    return d["archived"]


def archived():
    return set(_archive_read() or [])


def set_archived(folder, on):
    """Put a kit on the archived list, or take it off. The sorted list afterwards. A press that changes nothing
    writes nothing (safe to press twice). The list is saved whole, and the list before is kept beside it."""
    with _ARCHIVE_LOCK:
        now = archived()
        if (folder in now) == bool(on):
            return sorted(now)
        new = set(now)
        (new.add if on else new.discard)(folder)
        HOME.mkdir(parents=True, exist_ok=True)
        if ARCHIVE.is_file() and _archive_read() is None:
            # a list that can't be read is set aside under a name of its own, never copied over the last good
            # list before (kit-archive.prev.json) and never written over
            n = 1
            while True:
                aside = ARCHIVE.with_name(f"kit-archive.unreadable-{date.today().isoformat()}-{n}.json")
                if not aside.exists():
                    break
                n += 1
            aside.write_bytes(ARCHIVE.read_bytes())
        elif ARCHIVE.is_file():
            tmp = ARCHIVE_PREV.with_name(f"{ARCHIVE_PREV.name}.{os.getpid()}-{threading.get_ident()}.tmp")
            tmp.write_bytes(ARCHIVE.read_bytes())
            this_computer.replace(tmp, ARCHIVE_PREV)
        tmp = ARCHIVE.with_name(f"{ARCHIVE.name}.{os.getpid()}-{threading.get_ident()}.tmp")
        try:
            tmp.write_text(json.dumps({"archived": sorted(new)}, indent=1, ensure_ascii=False), encoding="utf-8")
            this_computer.replace(tmp, ARCHIVE)
        except OSError:
            try:
                tmp.unlink()
            except OSError:
                pass
            raise
        return sorted(new)


# ---------- a kit's three small pictures ----------

_THUMB_LOCK = threading.Lock()


def kit_thumb(name, i):
    """The i-th (1 to 3) small picture of a kit, in ~/.studio/home-thumbs/, made the first time it is asked
    for (one at a time). None when there is no such kit or photo. The kit is found only by its exact folder
    name in Your Content (arrange.kit_by_name), never by a path."""
    import arrange
    import kit as kit_mod
    kit = arrange.kit_by_name(name)
    if kit is None or i not in (1, 2, 3):
        return None
    dst = HOME / "home-thumbs" / f"{kit.name}-{i}.jpg"
    if dst.is_file():
        return dst
    with _THUMB_LOCK:
        if dst.is_file():
            return dst
        try:
            rec = kit_mod.load_rec(kit)
            if kit_mod.is_pointing(kit, rec):
                photos = pointed_pictures(kit, rec, 3)                      # ours (kit points): from the kit's own small copies, so an unplugged drive never leaves the card bare
            else:
                photos = kit_mod.photo_list(kit, rec)[:3]                   # the vault: its list's first three
            if i > len(photos):
                return None
            dst.parent.mkdir(parents=True, exist_ok=True)
            if not kit_mod.fit(Path(photos[i - 1]), dst, (240, 240)):
                return None
        except (Exception, SystemExit):  # noqa: BLE001
            return None
    return dst if dst.is_file() else None


# ---------- the routes ----------

GET_ROUTES = ("/backups", "/make-posts", "/home-data", "/kit-thumb")
POST_ROUTES = ("/kit-archive",)


def _cross_site(handler):
    return (handler.headers.get("Sec-Fetch-Site") or "").strip().lower() == "cross-site"


def _send(handler, body, ctype, code=200, cache="no-store"):
    try:                # a page left while its pictures load closes the line: nothing to say, nothing to log
        handler.send_response(code)
        handler.send_header("Content-Type", ctype)
        handler.send_header("Content-Length", str(len(body)))
        handler.send_header("Cache-Control", cache)
        handler.end_headers()
        handler.wfile.write(body)
    except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
        pass


def _json(handler, obj, code=200):
    _send(handler, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8", code)


def handle_get(handler, path, query):
    """Every GET for the two screens. The posting server has already checked the Host. Whatever goes wrong, the
    server answers and stays up."""
    try:
        if path == "/backups":
            return _send(handler, backups_html().encode("utf-8"), "text/html; charset=utf-8")
        if path == "/make-posts":
            return _send(handler, make_posts_html().encode("utf-8"), "text/html; charset=utf-8")
        if _cross_site(handler):                        # what the screens draw from is for the screens only
            return _json(handler, {"ok": False}, 403)
        if path == "/home-data":
            return _json(handler, data())
        if path == "/kit-thumb":
            try:
                q = parse_qs(query or "", keep_blank_values=True)
            except ValueError:
                return handler.send_error(404)
            names, nums = q.get("kit") or [], q.get("i") or []
            if len(names) != 1 or len(nums) != 1 or nums[0] not in ("1", "2", "3"):
                return handler.send_error(404)
            f = kit_thumb(names[0], int(nums[0]))
            if not f:
                return handler.send_error(404)
            return _send(handler, f.read_bytes(), "image/jpeg", cache="private, max-age=300")
        return handler.send_error(404)
    except (Exception, SystemExit) as e:  # noqa: BLE001
        _log(f"GET {path} failed: {e.__class__.__name__}: {str(e)[:200]}")
        try:
            _json(handler, {"ok": False}, 500)
        except (Exception, SystemExit):  # noqa: BLE001
            pass


def handle_post(handler, path, query):
    """POST /kit-archive {"shoot": "<kit folder>", "archived": true|false}: only from this server's own page
    (the pickers' guard: Host, Origin, type, length), every field checked, only a kit that is in Your Content
    right now. Answers {"ok": true, "archived": [...]} or {"ok": false, "problem": plain words}."""
    import arrange
    try:
        refused = arrange.guard(handler, "application/json", POST_CAP, path)
        if refused is None and _cross_site(handler):
            refused = (403, arrange.NOT_UNDERSTOOD)
        if refused:
            arrange._drain(handler)
            return _json(handler, {"ok": False, "problem": refused[1]}, refused[0])
        n = int(handler.headers.get("Content-Length"))
        try:
            body = json.loads(handler.rfile.read(n).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return _json(handler, {"ok": False, "problem": arrange.NOT_UNDERSTOOD}, 400)
        if (not isinstance(body, dict) or set(body) != {"shoot", "archived"} or not isinstance(body["shoot"], str)
                or not 1 <= len(body["shoot"]) <= 200 or not isinstance(body["archived"], bool)):
            return _json(handler, {"ok": False, "problem": arrange.NOT_UNDERSTOOD}, 400)
        kit = arrange.kit_by_name(body["shoot"])
        if kit is None:
            return _json(handler, {"ok": False, "problem": W("not_a_kit")}, 400)
        try:
            now = set_archived(kit.name, body["archived"])
        except OSError as e:
            _log(f"kit-archive: couldn't save the list ({e.__class__.__name__})")
            return _json(handler, {"ok": False, "problem": W("didnt_work")}, 500)
        return _json(handler, {"ok": True, "archived": now})
    except (Exception, SystemExit) as e:  # noqa: BLE001
        _log(f"POST {path} failed: {e.__class__.__name__}: {str(e)[:200]}")
        try:
            _json(handler, {"ok": False, "problem": W("didnt_work")}, 500)
        except (Exception, SystemExit):  # noqa: BLE001
            pass


def _log(msg):
    try:
        print("home base: " + msg, flush=True)
    except (BrokenPipeError, OSError):
        pass


def main():
    if sys.argv[1:] == ["data"]:
        print(json.dumps(data(), indent=1, ensure_ascii=False))
        return 0
    print(__doc__.split("\n\n")[0])
    return 2


if __name__ == "__main__":
    sys.exit(main())
