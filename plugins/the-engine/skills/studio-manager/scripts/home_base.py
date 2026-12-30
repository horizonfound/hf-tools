#!/usr/bin/env python3
"""What the home page and its screens read."""
import glob
import html
import json
import os
import shutil
import sys
import threading
from datetime import date
from pathlib import Path
from urllib.parse import parse_qs

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import brand
import look
import this_computer
import where
from where import locate, place_key
this_computer.utf8_output()

HOME = Path(os.environ.get("STUDIO_HOME", Path.home() / ".studio"))
ARCHIVE = HOME / "kit-archive.json"
ARCHIVE_PREV = HOME / "kit-archive.prev.json"
RECENT_BACKUPS = 10
POST_CAP = 2000

WORDS = {
    "see_report": "See the report",
    "opening_queue": "Opening your editing queue…",
    "opening": "Opening…",
    "opening_report": "Opening the report…",
    "not_running": "The Assistant isn't running right now. Ask the Assistant to show the home page.",
    "copy": "Copy",
    "copied": "Copied",
    "back_home": "Back to home",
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
    "m_h1": "Turn your shoots <em>into posts.</em>",
    "m_lede": "When your editing is done, start here. For each shoot you'd like to make posts from, we'll build you a <b>post kit</b>, and together we'll create your reels, carousels, single photos, stories and captions. Whatever you need to support your social media.",
    "m_what_h": "What's a post kit?",
    "m_what_p": "It's one place for everything you'll post from a shoot. Inside your post kit is where you make it all: build your reels, design your carousels and stories, and write your captions. When a piece is ready, it goes on your posting calendar. Nothing is ever posted for you.",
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


OUR_WORDS = {
    "m_name_label": "A name for this shoot",
    "m_name_go": "Use this name",
    "m_didnt": "That didn't work. Try again in a moment.",
    "m_singles_h": "Single posts",
    "m_singles_say": "The posts you made from just one video. Click one to open it.",
    "m_single_talk": "Talking to camera",
    "m_single_clip": "A clip",
    "m_single_open": "Open it",
    "sample_keep": "Keep the card: this was a sample",
    "folder_safe": "Copied and checked",
    "clips": "video clip",
    "offline": "This is a saved copy. Ask the Assistant to “show the Assistant” for the live one.",
    "v_small_one": "All your shoots in one post kit · 1 photo",
    "v_opening": "Opening your vault…",
    "v_cant": "Your vault couldn't be opened just now. Try again in a moment.",
    "home_short": "Home",
}


def W(key):
    return WORDS[key] if key in WORDS else OUR_WORDS[key]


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

JS_SHARED = r"""
const $ = id => document.getElementById(id);
const live = location.protocol.startsWith('http');
const esc = t => String(t == null ? '' : t).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const fill = (t, o) => String(t).replace(/\{(\w+)\}/g, (m, k) => (o && k in o) ? o[k] : m);
const many = n => Number(n).toLocaleString('en-US');
function copyText(t){
  try { const a = document.createElement('textarea'); a.value = t; a.setAttribute('readonly', ''); a.style.cssText = 'position:fixed;top:0;left:0;opacity:0'; document.body.appendChild(a); a.focus(); a.select(); const ok = document.execCommand('copy'); a.remove(); if (ok) return true; } catch (e) {}
  if (navigator.clipboard) { navigator.clipboard.writeText(t).catch(() => {}); return true; }
  return false;
}
function wireCopies(root){
  (root || document).querySelectorAll('.copy').forEach(b => b.onclick = () => { if (copyText(b.dataset.copy)) { b.textContent = W.copied; setTimeout(() => b.textContent = W.copy, 1500); } });
}
function note(el, t){ let m = el.nextElementSibling; if (!m || !m.classList.contains('note')) { m = document.createElement('span'); m.className = 'note'; el.after(m); } m.textContent = t; }
async function assistant(path, el, wait){
  if (el && wait) note(el, wait);
  if (!live) { if (el) note(el, W.not_running); return; }
  try { const r = await fetch(path, {cache: 'no-store'}); const d = await r.json(); if (d.url) { location.href = d.url; return d; } if (el) note(el, d.words || ''); return d; }
  catch (e) { if (el) note(el, W.not_running); }
}
function clicked(item){ if (!live) return; try { fetch('/clicked', {method: 'POST', keepalive: true, headers: {'Content-Type': 'application/json'}, body: JSON.stringify({item})}).catch(() => {}); } catch (e) {} }
function niceDay(iso){ try { const d = new Date(String(iso).slice(0, 10) + 'T12:00:00'); if (isNaN(d)) return ''; return d.toLocaleDateString('en-US', {month: 'short', day: 'numeric', year: 'numeric'}); } catch (e) { return ''; } }
function monthOf(iso){ try { const d = new Date(String(iso).slice(0, 10) + 'T12:00:00'); if (isNaN(d)) return ''; return d.toLocaleDateString('en-US', {month: 'long', year: 'numeric'}); } catch (e) { return ''; } }
function countWords(p, c){ p = p || 0; c = c || 0; const a = many(p) + ' photo' + (p === 1 ? '' : 's'), b = many(c) + ' ' + W.clips + (c === 1 ? '' : 's'); return (p && c) ? a + ' and ' + b : (c ? b : a); }
async function homeData(){ const r = await fetch('/home-data', {cache: 'no-store'}); if (!r.ok) throw new Error('no'); return r.json(); }
function watch(stamp, again){ if (!live) return; let last = stamp; setInterval(async () => { try { const r = await fetch('/home-state', {cache: 'no-store'}); const t = (await r.text()).trim(); if (t && last && t !== last) { last = t; again(); } else if (t && !last) last = t; } catch (e) {} }, 4000); }
"""


def words_js():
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
    except Exception:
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
    import backups_page
    return backups_page.page_html()


def make_posts_html():
    import post_kits
    return post_kits.page_html()


def records_of(spelled):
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
    if not isinstance(row, dict):
        return None
    return next((v for v in row.values() if isinstance(v, dict) and "rel" in v and ("id" in v or "name" in v)), None)


def records_today(spelled, note=None):
    if not note or not spelled:
        return records_of(spelled)
    want = note.get("id")
    try:
        at = where.today(spelled, note)
        if at is None:
            root = this_computer.drive_there(note, strict=True)
            at = Path(root).joinpath(*[x for x in str(note.get("rel") or "").split("/") if x]) if root else None
        if at is None or at.name != Path(spelled).name:
            at = Path(spelled)
        rec = records_of(str(at))
        if rec is not None and want:
            here = this_computer.drive_id(rec)
            if here and str(here) != str(want):
                return None
        return rec
    except Exception:
        return records_of(spelled)


def records_of_row(row):
    note = note_of(row)
    rec = records_today(row["studio"], note)
    if rec is None and note:
        try:
            import edit_queue
            now = edit_queue.studio_now(row)
            rec = records_of(str(now)) if now else None
        except (Exception, SystemExit):
            rec = None
    return rec


def settings_unreadable():
    import studio_file
    try:
        return studio_file.CANT_READ if not studio_file.load() and studio_file.cant_read() else None
    except Exception:
        return None


class SettingsUnreadable(Exception):
    pass


def drive_here(path):
    try:
        name = this_computer.drive_words(path)
    except Exception:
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


_STATUS = {}
_STATUS_LOCK = threading.Lock()


def backup_status(studio):
    st = _manifest_status(studio)
    if st["safe"] is not False:
        try:
            import backup_job
            line = backup_job.damaged_in(studio)
        except (Exception, SystemExit):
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
    if not isinstance(t, str) or not t.startswith("queue-thumbs/") or "\\" in t:
        return False
    parts = t.split("/")
    if any(p in ("", ".", "..") for p in parts):
        return False
    try:
        return (HOME / t).is_file()
    except (OSError, ValueError):
        return False


def counts_of(row, rec):
    import edit_queue
    x = edit_queue.shoot_facts(rec).get(row.get("shoot")) if rec else None
    n, c = (x["count"], x["clips"]) if x else (row.get("count"), row.get("clips"))
    return n if type(n) is int else 0, c if type(c) is int else 0


def clip_pictures(row, rec):
    import edit_queue
    sid = str(row["id"])
    if not sid or sid in (".", "..") or "/" in sid or "\\" in sid:
        return []
    home = HOME / "queue-thumbs" / sid
    names = [f"queue-thumbs/{sid}/{i}.jpg" for i in range(3)]
    got = [t for t in names if _thumb_ok(t)]
    if got or not rec:
        return got
    try:
        groups = {g["id"]: g for g in json.loads((Path(rec) / "groups.json").read_text(encoding="utf-8"))["groups"]}
        s = next(x for x in json.loads((Path(rec) / "shoots.json").read_text(encoding="utf-8"))["shoots"] if x["id"] == row.get("shoot"))
        stills = [p for g in s.get("groups", []) if g in groups
                  for p in sorted((Path(rec) / "groups").glob(glob.escape(g) + "_*.jpg")) if not p.name.startswith(".")]
        for t, src in zip(names, edit_queue.three_of(stills)):
            home.mkdir(parents=True, exist_ok=True)
            tmp = home / f".{Path(t).name}.{os.getpid()}-{threading.get_ident()}.tmp"
            shutil.copyfile(src, tmp)
            this_computer.replace(tmp, HOME / t)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, StopIteration):
        pass
    return [t for t in names if _thumb_ok(t)]


def _due(edit_queue, iso):
    try:
        return edit_queue.due_words(iso) if iso else None
    except (ValueError, TypeError):
        return None


_RANK = {"waiting": 0, "finished": 1, "archived": 2}


def backups(q=None):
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
            if look_at not in found_at:
                rec = records_today(s["studio"], note)
                found_at[look_at] = (rec, rec is None and bool(note) and records_of(s["studio"]) is not None)
            rec, other_drive = found_at[look_at]
            carried = records_of_row(s) if other_drive else None
            if carried:
                rec, other_drive = carried, False
            try:
                folder = None if other_drive else edit_queue.folder_of(dict(s, studio=str(rec)) if note and rec else s)
            except Exception:
                folder = None
            found = bool(folder) and folder.is_dir()
            drive, plugged = (None, True) if found else drive_here(folder or s.get("folder") or s["studio"])
            if other_drive:
                drive, plugged = str(note.get("shown") or note.get("name") or "") or None, False
            st = s.get("status", "waiting")
            st = st if st in ("waiting", "finished") else "archived"
            due = s.get("due") if (st == "waiting" and isinstance(s.get("due"), str)) else None
            photos, n_clips = counts_of(s, None if other_drive else rec)
            thumbs = [t for t in (s.get("thumbs") or [])[:3] if _thumb_ok(t)]
            if not thumbs and n_clips and not photos:
                thumbs = clip_pictures(s, None if other_drive else rec)
            shoot = {
                "id": str(s["id"]), "name": str(s.get("name") or ""), "shot": s.get("shot") if isinstance(s.get("shot"), str) else None,
                "count": photos, "clips": n_clips,
                "status": st, "due": _due(edit_queue, due), "late": bool(due) and due < today,
                "thumbs": thumbs,
                "drive": drive, "plugged": plugged, "found": found}
            if photos and "clips" not in s and not thumbs and not (rec and not other_drive and edit_queue.shoot_facts(rec).get(s.get("shoot"))):
                shoot["files"] = True
            if edit_queue.shown_name(s) != s.get("name"):
                shoot["shown"] = str(edit_queue.shown_name(s))
            added = s.get("added") if isinstance(s.get("added"), str) else ""
        except Exception:
            continue
        key = place_key(rec or s["studio"])
        if other_drive:
            key = (key, str(note.get("id")))
        b = by.setdefault(key, {"studio": s["studio"], "rec": rec, "added": "", "shoots": [], "_ids": {}, "_away": (key, drive) if other_drive else None, "_carried": bool(carried)})
        b["added"] = max(b["added"], added)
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
                b["safe"] = None
            b["drive"], b["plugged"] = None, True
            try:
                link = shoot_report.read(rec, heal=False)
            except Exception:
                link = None
            if link:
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
    import arrange
    for size in (arrange.SIZES["l"], arrange.SIZES["s"]):
        p = arrange.copy_to_serve(kit, rec, row, size)
        if p is not None:
            return p
    return arrange.photo_path(kit, rec, row)


def pointed_pictures(kit, rec, most):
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
    import posts
    h = posts.home()
    if not h:
        if settings_unreadable():
            raise SettingsUnreadable()
        return []
    arch = archived()
    out = []
    for k in posts.kits(h):
        d = Path(k["path"])
        if d.is_symlink() or not (d / ".kit" / "kit.json").is_file():
            continue
        try:
            import kit as kit_mod
            if kit_mod.is_pointing(d):
                photos = k["photos"]
            else:
                photos = len(kit_mod.photo_files(kit_mod.photos_dir(d)))
        except (Exception, SystemExit):
            photos = 0
        day = k.get("date") if isinstance(k.get("date"), str) else ""
        out.append({"folder": k["folder"], "name": str(k.get("name") or k["folder"]), "date": day or "", "photos": photos,
                    "archived": k["folder"] in arch, "_made": str(k.get("made") or "")})
    out.sort(key=lambda k: (k["date"], k["_made"], k["folder"]), reverse=True)
    for k in out:
        del k["_made"]
    return out


def data():
    import home
    out = {"ok": True, "today": today_words(), "card": None, "groups": [], "kits": [], "vault": None, "stamp": ""}
    try:
        out["card"] = home.card_in()
    except Exception:
        pass
    try:
        out["groups"] = backups()
    except (Exception, SystemExit) as e:
        out["problem_backups"] = e.__class__.__name__
    try:
        out["kits"] = kits()
    except (Exception, SystemExit) as e:
        out["problem_kits"] = e.__class__.__name__
    try:
        import one_video
        out["singles"] = [{"folder": x["folder"], "name": x["name"], "date": x["date"], "as": x["as"]} for x in one_video.singles()]
    except (Exception, SystemExit):
        out["singles"] = []
    try:
        import posts
        import vault_page
        h = posts.home()
        if h and (h / posts.CONTENT_NAME).is_dir():
            out["vault"] = vault_page.card_facts()
    except (Exception, SystemExit):
        pass
    try:
        out["stamp"] = home.fingerprint()
    except Exception:
        pass
    return out


_ARCHIVE_LOCK = threading.Lock()


def _archive_read():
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
    with _ARCHIVE_LOCK:
        now = archived()
        if (folder in now) == bool(on):
            return sorted(now)
        new = set(now)
        (new.add if on else new.discard)(folder)
        HOME.mkdir(parents=True, exist_ok=True)
        if ARCHIVE.is_file() and _archive_read() is None:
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


_THUMB_LOCK = threading.Lock()


def kit_thumb(name, i):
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
                photos = pointed_pictures(kit, rec, 3)
            else:
                photos = kit_mod.photo_list(kit, rec)[:3]
            if i > len(photos):
                return None
            dst.parent.mkdir(parents=True, exist_ok=True)
            if not kit_mod.fit(Path(photos[i - 1]), dst, (240, 240)):
                return None
        except (Exception, SystemExit):
            return None
    return dst if dst.is_file() else None


GET_ROUTES = ("/backups", "/make-posts", "/home-data", "/kit-thumb")
POST_ROUTES = ("/kit-archive",)


def _cross_site(handler):
    return (handler.headers.get("Sec-Fetch-Site") or "").strip().lower() == "cross-site"


def _send(handler, body, ctype, code=200, cache="no-store"):
    try:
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
    try:
        if path == "/backups":
            return _send(handler, backups_html().encode("utf-8"), "text/html; charset=utf-8")
        if path == "/make-posts":
            return _send(handler, make_posts_html().encode("utf-8"), "text/html; charset=utf-8")
        if _cross_site(handler):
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
    except (Exception, SystemExit) as e:
        _log(f"GET {path} failed: {e.__class__.__name__}: {str(e)[:200]}")
        try:
            _json(handler, {"ok": False}, 500)
        except (Exception, SystemExit):
            pass


def handle_post(handler, path, query):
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
    except (Exception, SystemExit) as e:
        _log(f"POST {path} failed: {e.__class__.__name__}: {str(e)[:200]}")
        try:
            _json(handler, {"ok": False, "problem": W("didnt_work")}, 500)
        except (Exception, SystemExit):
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
