"""The Assistant, by Horizon Found."""
import html
import json
import os
from datetime import datetime
from pathlib import Path

HOME = Path(os.environ.get("STUDIO_HOME", Path.home() / ".studio"))
PAGES = ("queue", "calendar", "grid", "library", "ideas", "talking", "clips")
GOT_IT = "Got it"
POST_CAP = 4096


def _path():
    return HOME / "first-time.json"


READ_TRIES = 5
READ_GAP = 0.1


class CantRead(OSError):
    pass


def _parse(raw):
    try:
        d = json.loads(raw)
    except (ValueError, UnicodeDecodeError):
        return None
    return d if isinstance(d, dict) else None


def read_all():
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
    d = read_all()
    return {k: v for k, v in d.items() if k in PAGES and isinstance(v, dict)}


def mark(page, what):
    if page not in PAGES or what not in ("seen", "done"):
        return False
    import arrange
    import ideas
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
    except (PermissionError, arrange.Busy) as e:
        raise CantRead("first-time.json can't be saved just now (%s)" % e.__class__.__name__)
    return True


def handle_post(handler, path, query):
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
        except CantRead:
            return about_you._send(handler, {"ok": False, "busy": True}, 503)
        return about_you._send(handler, {"ok": True})
    except (Exception, SystemExit):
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
.ft .ftp .ftgo{margin-top:10px}
.fthow{margin:14px 0 0}.fthow[hidden]{display:none!important}
.fthow button{background:none;border:0;padding:0;font:14px "Helvetica Neue",Helvetica,Arial,sans-serif;color:#55545A;text-decoration:underline;text-underline-offset:3px;cursor:pointer}
.fthow button:hover{color:#D9603A}
.ft .ftok{position:absolute;top:14px;right:16px;background:#fff;border:1px solid #16161A;color:#16161A;padding:7px 12px;font:700 13px/1 "Helvetica Neue",Helvetica,Arial,sans-serif;cursor:pointer}
.ft .ftok:hover{background:#16161A;color:#fff}
@media(max-width:600px){.ft{padding:16px 14px 14px}.ft .ftl{font-size:15px}.ft .ftok{top:10px;right:10px}}
"""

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
      el.dataset.wired = '1'; el.dataset.seen0 = el.dataset.seen;
      const ok = el.querySelector('.ftok');
      if (ok) ok.onclick = () => { el.dataset.done = '1'; el.hidden = true; watch.delete(el); post(el.dataset.page, 'done');
        if (typeof window.FT_AFTER === 'function') window.FT_AFTER(); };
    }
    const how = el.nextElementSibling && el.nextElementSibling.classList.contains('fthow') ? el.nextElementSibling : null;
    if (how && !how.dataset.wired) { how.dataset.wired = '1';
      how.querySelector('button').onclick = () => { el.dataset.open = '1'; el.hidden = false; how.hidden = true;
        if (typeof window.FT_OPEN === 'function') window.FT_OPEN(); el.scrollIntoView({block: 'nearest'}); };
      const ok2 = el.querySelector('.ftok'), was = ok2 && ok2.onclick;
      if (ok2) ok2.onclick = () => { const again = el.dataset.open === '1'; delete el.dataset.open; how.hidden = false; if (again) { el.hidden = true; if (typeof window.FT_AFTER === 'function') window.FT_AFTER(); } else was(); }; }
    const fine = el.querySelector('.ftn'); if (fine) fine.hidden = !empty;
    if (el.dataset.open === '1') { el.hidden = false; if (how) how.hidden = true; return true; }
    if (el.dataset.done === '1') { el.hidden = true; if (how) how.hidden = false; return false; }
    const show = !!empty || el.dataset.seen0 !== '1';
    el.hidden = !show; if (how) how.hidden = show;
    if (show) { if (el.dataset.noted !== '1') watch.add(el); }
    else { el.dataset.done = '1'; post(el.dataset.page, 'done'); }
    return show;
  };
})();
"""


def script_tag():
    return "<script>" + JS + "</script>"


def block(lead, steps, note, ident="ft", button=None, page=None):
    e = html.escape
    leads = [lead] if isinstance(lead, str) else list(lead)
    go = f"<button type='button' class='ftgo' id='{e(button[0], quote=True)}'>{e(button[1])}</button>" if button else ""
    try:
        st = load().get(page) or {}
    except CantRead:
        st = {"seen": 1, "done": 1}
    marks = f" data-page='{e(page or '', quote=True)}' data-seen='{1 if st.get('seen') else 0}' data-done='{1 if st.get('done') else 0}'"
    return (f"<section class='ft' id='{e(ident, quote=True)}' hidden{marks} aria-label='{e(LABEL, quote=True)}'>"
            f"<button type='button' class='ftok'>{e(GOT_IT)}</button><span class='fte'>{e(LABEL)}</span>"
            + "".join(f"<p class='ftl'>{e(x)}</p>" for x in leads)
            + "<ol class='fts'>" + "".join(f"<li class='ftp'><i>{n}</i><div><b>{e(st_[0])}</b><small>{e(st_[1])}</small>{_step_button(st_)}</div></li>"
                                          for n, st_ in enumerate(steps, 1)) + "</ol>"
            + f"<p class='ftn'>{e(note)}</p>{go}</section><p class='fthow' hidden><button type='button'>{e(LABEL)}</button></p>")


def _step_button(step):
    if len(step) < 3 or not step[2]:
        return ""
    return f"<button type='button' class='ftgo' id='{html.escape(step[2][0], quote=True)}'>{html.escape(step[2][1])}</button>"
