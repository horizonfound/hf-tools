"""v42 (Nicole, Dec 15, her approved mock-up "first time and add a post (Dec 15)"): the first-time how-to a page shows
before anything is in it, the same on every page: a white note with an orange stripe and the small label "How this page
works", a line or two on what the page is for, numbered steps (orange circles), and when the steps go away.

Each page draws it hidden (block()) and its own script shows it while the page is empty (her words: "These steps go
away once you add your first shoot"). Post kits and Single posts keep their own how-to (the steps and one button).
The words are hers, approved in that mock-up; they live with each page (WORDS there), not here.

Seen and done (Nicole, Dec 15: "I want to make sure that everyone has a chance to see it... is there a way to know if
they've looked at the page?"; "if somebody makes a new chat, will this pop up every single time?"). Each how-to is
remembered in <STUDIO_HOME>/first-time.json, {page: {"seen": iso, "done": iso}}, never in a chat:
  - the first time a page is opened its how-to shows, even when the page already has things in it (made somewhere
    else), with a Got it button;
  - it goes when Got it is pressed, or on a later visit once it has been seen and the page has something in it;
  - once it has gone (done) it never comes back, not when the page is emptied later and not in a new chat.
Seen is noted only once the how-to is really on screen (the calendar and the grid share one page: the hidden view's
how-to is not seen). POST /first-time {page, what: "seen"|"done"} (the editing queue's own server: POST /queue
{action: "first_time", page, what})."""
import html
import json
import os
from datetime import datetime
from pathlib import Path

HOME = Path(os.environ.get("STUDIO_HOME", Path.home() / ".studio"))
PAGES = ("queue", "calendar", "grid", "library", "ideas")
GOT_IT = "Got it"
POST_CAP = 4096


def _path():
    return HOME / "first-time.json"


READ_TRIES = 5          # ours (v42): a record held for a moment (a PC's virus checker) is asked again this often
READ_GAP = 0.1


class CantRead(OSError):
    """ours (v42): first-time.json is there and can't be read just now: nothing may be written over it."""


def _parse(raw):
    try:
        d = json.loads(raw)
    except (ValueError, UnicodeDecodeError):
        return None
    return d if isinstance(d, dict) else None


def read_all():
    """ours (v42): the whole record, unknown pages kept (a newer version's), as a dict. {} when there is none yet.
    A damaged record falls back to first-time.prev.json (the version before, kept by ideas._write), so the pages
    already done stay done. A record that is there and can't be read (held open for a moment) is asked again a
    few times, then raises CantRead: the caller must not save over it and must not show a how-to already gone."""
    import time
    p = _path()
    for i in range(READ_TRIES):
        try:
            raw = p.read_bytes()
        except FileNotFoundError:
            return {}
        except OSError:
            if i + 1 < READ_TRIES:
                time.sleep(READ_GAP)
                continue
            raise CantRead("first-time.json can't be read just now")
        d = _parse(raw)
        if d is not None:
            return d
        try:
            prev = _parse(p.with_name(p.stem + ".prev.json").read_bytes())
        except OSError:
            prev = None
        return prev if prev is not None else {}
    raise CantRead("first-time.json can't be read just now")


def load():
    """{page: {"seen": iso, "done": iso}} for the pages we know; {} when there is none yet. Raises CantRead (ours,
    v42) when the record is there and can't be read just now (hers answered {} and the how-tos came back)."""
    d = read_all()
    return {k: v for k, v in d.items() if k in PAGES and isinstance(v, dict)}


def mark(page, what):
    """Note that `page`'s how-to was seen or is done. Never unmarks. False when `page` or `what` isn't one we know.
    ours (v42): a record that can't be read raises CantRead and nothing is written (hers wrote only this page over
    every other page's "done"); a damaged one is taken from the version before; pages this version doesn't know are
    kept as they are."""
    if page not in PAGES or what not in ("seen", "done"):
        return False
    import arrange
    import ideas
    # ours (v42 pc): on a PC the virus checker or another page server can hold first-time.json open while it is
    # saved, and Windows then refuses the save (os.replace: PermissionError, WinError 5 or 32) even after
    # this_computer.replace has waited its few seconds; another writer can keep the lock too long (arrange.Busy).
    # Both are "busy just now", like a record that can't be read: CantRead, nothing lost (os.replace either puts
    # the whole new record in place or leaves the one there as it was; ideas._write clears its own scratch copy),
    # and the page keeps the how-to hidden for that visit.
    try:
        HOME.mkdir(parents=True, exist_ok=True)
        with arrange.locked(HOME / "first-time.lock"):
            d = read_all()
            entry = d.get(page) if isinstance(d.get(page), dict) else {}
            d[page] = entry
            if not entry.get(what):
                entry[what] = datetime.now().isoformat(timespec="seconds")
                if what == "done" and not entry.get("seen"):
                    entry["seen"] = entry["done"]
                ideas._write(_path(), d)
    except CantRead:
        raise
    except (PermissionError, arrange.Busy) as e:                     # ours (v42 pc)
        raise CantRead("first-time.json can't be saved just now (%s)" % e.__class__.__name__)
    return True


def handle_post(handler, path, query):
    """POST /first-time {page, what}: the main page server's (posting_queue.py) route, checked as about_you.py's are."""
    import about_you
    import arrange
    try:
        refused = arrange.guard(handler, "application/json", POST_CAP, path)
        if refused is None and about_you._cross_site(handler):
            refused = (403, arrange.NOT_UNDERSTOOD)
        if refused:
            arrange._drain(handler)
            return about_you._send(handler, {"ok": False, "words": refused[1]}, refused[0])
        n = int(handler.headers.get("Content-Length"))
        try:
            body = json.loads(handler.rfile.read(n).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return about_you._send(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)
        try:
            if not isinstance(body, dict) or set(body) - {"page", "what"} or not mark(body.get("page"), body.get("what")):
                return about_you._send(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)
        except CantRead:   # ours (v42 pc): the record is busy just now: a quiet answer, the how-to stays hidden this visit
            return about_you._send(handler, {"ok": False, "busy": True}, 503)
        return about_you._send(handler, {"ok": True})
    except (Exception, SystemExit):  # noqa: BLE001  (not noted this time: the how-to just shows once more)
        return about_you._send(handler, {"ok": False}, 500)

LABEL = "How this page works"

CSS = r"""
.ft{max-width:760px;margin:22px 0 28px;font-family:"Helvetica Neue",Helvetica,Arial,sans-serif;color:#16161A;letter-spacing:-.01em;background:#fff;border:1px solid #E4DFD6;border-left:4px solid #D9603A;padding:20px 22px 18px;box-shadow:0 6px 22px rgba(22,22,26,.06);box-sizing:border-box;text-align:left}
.ft[hidden]{display:none!important}
.ft *{box-sizing:border-box}
.ft .fte{display:block;font:700 11px/1 "Helvetica Neue",Helvetica,Arial,sans-serif;letter-spacing:.08em;text-transform:uppercase;color:#D9603A;margin:0 0 10px}
.ft .ftl{margin:0 0 16px;font-size:16px;line-height:1.5;color:#16161A}
.ft .ftl + .ftl{margin-top:-6px}
.ft .fts{display:grid;gap:8px;margin:0 0 14px;padding:0;list-style:none}
.ft .ftp{display:grid;grid-template-columns:32px minmax(0,1fr);gap:12px;align-items:start;background:#FBF7F3;padding:12px 14px;margin:0}
.ft .ftp i{font:700 15px/32px "Helvetica Neue",Helvetica,Arial,sans-serif;font-style:normal;text-align:center;background:#D9603A;color:#fff;width:32px;height:32px;border-radius:50%}
.ft .ftp b{display:block;font-size:16px;line-height:1.3;color:#16161A}
.ft .ftp small{display:block;color:#55545A;font-size:14px;line-height:1.45;margin-top:2px}
.ft .ftn{margin:0;font-size:13px;color:#55545A}
.ft .ftgo{display:inline-flex;align-items:center;gap:6px;background:#D9603A;color:#fff;border:0;padding:13px 18px;font:700 15px/1 "Helvetica Neue",Helvetica,Arial,sans-serif;cursor:pointer;margin-top:14px}
.ft .ftgo:hover{background:#c4532f}
.ft{position:relative}
.ft .ftok{position:absolute;top:14px;right:16px;background:#fff;border:1px solid #16161A;color:#16161A;padding:7px 12px;font:700 13px/1 "Helvetica Neue",Helvetica,Arial,sans-serif;cursor:pointer}
.ft .ftok:hover{background:#16161A;color:#fff}
@media(max-width:600px){.ft{padding:16px 14px 14px}.ft .ftl{font-size:15px}.ft .ftok{top:10px;right:10px}}
"""

# The page side: FTSYNC(el, empty) shows or hides one how-to by the rule above and notes seen / done; it answers
# whether the how-to is showing. A page whose server takes presses elsewhere sets window.FT_POST(page, what) first.
JS = r"""
(function(){
  if (window.FTSYNC) return;
  const post = (page, what) => { try {
    if (typeof window.FT_POST === 'function') return window.FT_POST(page, what);
    fetch('/first-time', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({page, what})}).catch(() => {});
  } catch (e) {} };
  const onScreen = el => !el.hidden && el.getClientRects().length > 0;
  const watch = new Set();
  setInterval(() => watch.forEach(el => { if (onScreen(el)) { watch.delete(el); el.dataset.noted = '1'; post(el.dataset.page, 'seen'); } }), 800);
  window.FTSYNC = function(el, empty){
    if (!el) return false;
    if (!el.dataset.wired) {
      el.dataset.wired = '1'; el.dataset.seen0 = el.dataset.seen;        // seen as the page opened, kept for this visit
      const ok = el.querySelector('.ftok');
      if (ok) ok.onclick = () => { el.dataset.done = '1'; el.hidden = true; watch.delete(el); post(el.dataset.page, 'done');
        if (typeof window.FT_AFTER === 'function') window.FT_AFTER(); };
    }
    if (el.dataset.done === '1') { el.hidden = true; return false; }
    const show = !!empty || el.dataset.seen0 !== '1';
    el.hidden = !show;
    if (show) { if (el.dataset.noted !== '1') watch.add(el); }
    else { el.dataset.done = '1'; post(el.dataset.page, 'done'); }   // seen before, and the page has something now
    return show;
  };
})();
"""


def script_tag():
    return "<script>" + JS + "</script>"


def block(lead, steps, note, ident="ft", button=None, page=None):
    """The how-to, hidden: `lead` one paragraph or a list of them, `steps` [(bold, small), ...], `note` when the
    steps go away, `button` an optional (id, words) under them, `page` its name in first-time.json (its seen and
    done go on it as data-). The page's script calls FTSYNC(it, empty), which shows or hides it."""
    e = html.escape
    leads = [lead] if isinstance(lead, str) else list(lead)
    go = f"<button type='button' class='ftgo' id='{e(button[0], quote=True)}'>{e(button[1])}</button>" if button else ""
    try:
        st = load().get(page) or {}
    except CantRead:
        st = {"seen": 1, "done": 1}   # ours (v42): can't tell just now: hidden for this visit, nothing noted
    marks = f" data-page='{e(page or '', quote=True)}' data-seen='{1 if st.get('seen') else 0}' data-done='{1 if st.get('done') else 0}'"
    return (f"<section class='ft' id='{e(ident, quote=True)}' hidden{marks} aria-label='{e(LABEL, quote=True)}'>"
            f"<button type='button' class='ftok'>{e(GOT_IT)}</button><span class='fte'>{e(LABEL)}</span>"
            + "".join(f"<p class='ftl'>{e(x)}</p>" for x in leads)
            + "<ol class='fts'>" + "".join(f"<li class='ftp'><i>{n}</i><div><b>{e(b)}</b><small>{e(sm)}</small></div></li>"
                                          for n, (b, sm) in enumerate(steps, 1)) + "</ol>"
            + f"<p class='ftn'>{e(note)}</p>{go}</section>")
