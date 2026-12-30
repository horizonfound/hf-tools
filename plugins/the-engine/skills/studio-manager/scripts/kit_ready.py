#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""
import json
import os
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import arrange
import kit as kit_mod

WORDS = {
    "getting": "Getting your photos ready…",
    "no_photos": "There are no photos in this shoot's Photos folder yet. Add your finished photos, then try again.",
}
OUR_WORDS = {
    "away": ("I can't find this shoot's photos right now. If they're on a drive that isn't plugged in, plug it in, then try again.",
             ""),
    "failed": ("I couldn't get this shoot's photos ready. Try again in a moment.",
               ""),
    "damaged": ("I can't read this shoot's photo list, so I haven't changed anything. Tell the Assistant and it'll sort it out.",
                ""),
    "points_none": ("This post kit has no photos yet. Open the post kit and press + Add photos and videos.",
                    ""),
    "vault_none": ("Your vault has no photos yet. Add a shoot to your vault first.",
                   ""),
}
GETTING = WORDS["getting"]
NO_PHOTOS = WORDS["no_photos"]
AWAY = OUR_WORDS["away"][0]
FAILED = OUR_WORDS["failed"][0]
DAMAGED = OUR_WORDS["damaged"][0]
VAULT_NONE = OUR_WORDS["vault_none"][0]
POINTS_NONE = OUR_WORDS["points_none"][0]

WAIT_IN_REQUEST = 1.5
ASK_EVERY_MS = 700
RETRY_AFTER = 20.0
SETTLE = 2.0
RELOADS_MOST = 3

TEST_PAUSE = "STUDIO_KIT_READY_PAUSE_FOR_TESTS"

_LOCK = threading.Lock()
_JOBS = {}


def _is_vault(kit):
    try:
        return kit_mod.is_vault(kit_mod.load_rec(kit))
    except (Exception, SystemExit):
        return False


def _is_standing(kit):
    try:
        import library_page
        return library_page.is_standing(Path(kit))
    except (Exception, SystemExit):
        return False


def _points(kit):
    try:
        import kit_points
        return kit_points.is_pointing(Path(kit))
    except (Exception, SystemExit):
        return False


def _look_points(kit):
    import kit_points
    why = kit_points.why_unreadable(kit)
    if why:
        return {"state": "failed", "words": why}
    try:
        photos = kit_points.count(kit)[0]
        if photos:
            kit_points.relist(kit)
            if arrange.sheet_rows(kit):
                return {"state": "ready", "words": ""}
            return {"state": "failed", "words": FAILED}
        rec = kit_mod.load_rec(kit)
    except kit_points.Trouble as t:
        return {"state": "failed", "words": str(t)}
    except (Exception, SystemExit):
        return {"state": "failed", "words": FAILED}
    if isinstance(rec, dict) and rec.get("making"):
        return {"state": "making", "words": GETTING}
    return {"state": "none", "words": POINTS_NONE}


def _list_file(kit):
    return Path(kit) / ".kit" / "sheet.json"


def _list_reads(kit):
    p = _list_file(kit)
    try:
        if not p.is_file():
            return "none"
        d = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "bad"
    return "ok" if isinstance(d, dict) and isinstance(d.get("photos"), list) else "bad"


def _bad_list_words(kit):
    try:
        return DAMAGED if kit_mod.list_unread(kit) and kit_mod.list_state(kit)[0] == "damaged" else FAILED
    except (Exception, SystemExit):
        return FAILED


def photos_there(kit, now=None):
    now = time.time() if now is None else now
    try:
        rec = kit_mod.load_rec(kit)
    except (Exception, SystemExit):
        return "away"
    elsewhere = bool(rec.get("photos_dir")) if isinstance(rec, dict) else False
    folder = kit_mod.photos_dir(kit, rec)
    try:
        if not folder.is_dir():
            return "away" if elsewhere else "none"
        import reel_page
        kinds = reel_page._reel_module("reel").PHOTOS
        some, fresh = False, False
        for f in folder.iterdir():
            if f.name.startswith(".") or f.suffix.lower() not in kinds or not f.is_file():
                continue
            some = True
            if 0 <= now - f.stat().st_mtime < SETTLE:
                fresh = True
        return "settling" if some and fresh else "have" if some else "none"
    except OSError:
        return "away"


def _make(kit):
    key, ok = str(kit), False
    try:
        pause = float(os.environ.get(TEST_PAUSE) or 0)
        if pause > 0:
            time.sleep(min(pause, 30))
        ok = kit_mod.sheet(Path(kit), quick=True) == 0 and (bool(arrange.sheet_rows(kit)) or _list_reads(kit) == "ok")
    except (Exception, SystemExit) as e:
        arrange.log(f"getting photos ready: the list for {Path(kit).name!r} couldn't be made: {e.__class__.__name__}: {str(e)[:160]}")
    if ok and arrange.sheet_rows(kit):
        try:
            arrange.start_previews(Path(kit))
        except (Exception, SystemExit):
            pass
    with _LOCK:
        j = _JOBS.get(key)
        if j is not None:
            j["failed"] = 0 if ok else time.time()


def _start(kit):
    key = str(kit)
    with _LOCK:
        j = _JOBS.get(key)
        if j is not None and j["thread"].is_alive():
            return "making"
        if j is not None and j["failed"] and time.time() - j["failed"] < RETRY_AFTER:
            return "failed"
        t = threading.Thread(target=_make, args=(key,), name="kit-ready", daemon=True)
        _JOBS[key] = {"thread": t, "failed": 0}
        t.start()
    return "making"


def _being_made(kit):
    with _LOCK:
        j = _JOBS.get(str(kit))
        return j["thread"] if j is not None and j["thread"].is_alive() else None


def empty_ok(kit):
    kit = Path(kit)
    return (_is_vault(kit) or _is_standing(kit)) and _list_reads(kit) == "ok"


def look(kit, start=True):
    kit = Path(kit)
    if arrange.sheet_rows(kit):
        return {"state": "ready", "words": ""}
    if _points(kit):
        return _look_points(kit)
    if _being_made(kit) is not None:
        return {"state": "making", "words": GETTING}
    reads = _list_reads(kit)
    if reads == "bad":
        return {"state": "failed", "words": _bad_list_words(kit)}
    if _is_vault(kit):
        if reads == "ok":
            return {"state": "none", "words": VAULT_NONE}
        st = _start(kit) if start else "making"
        return {"state": st, "words": GETTING if st == "making" else FAILED}
    if _is_standing(kit):
        if reads == "ok":
            return {"state": "ready", "words": ""}
        try:
            import new_kit_box
            new_kit_box._number(kit, "add")
        except (Exception, SystemExit) as e:
            arrange.log(f"getting photos ready: the empty list for {kit.name!r} couldn't be written: {e.__class__.__name__}: {str(e)[:160]}")
        return {"state": "ready", "words": ""} if _list_reads(kit) == "ok" else {"state": "failed", "words": FAILED}
    there = photos_there(kit)
    if there == "none":
        if arrange.single_without_photos(kit):
            return {"state": "none", "words": arrange.SINGLE_NO_PHOTOS}
        return {"state": "none", "words": NO_PHOTOS}
    if there == "away":
        return {"state": "away", "words": AWAY}
    if there == "settling":
        return {"state": "making", "words": GETTING}
    st = _start(kit) if start else "making"
    return {"state": st, "words": GETTING if st == "making" else FAILED}


def settle(kit, wait=WAIT_IN_REQUEST, start=True):
    got = look(kit, start)
    if got["state"] != "making" or wait <= 0:
        return got
    t = _being_made(kit)
    if t is None:
        return look(kit, start)
    t.join(wait)
    return look(kit, False) if t.is_alive() else look(kit, start)


def words(kit, start=True):
    try:
        got = look(kit, start)
    except (Exception, SystemExit):
        return FAILED
    return got["words"] or FAILED


def for_page(kit):
    got = look(kit)
    return {"ok": True, "ready": got["state"], "words": got["words"]}


_SCRIPT = """<script>(function(){
var KIT=%(kit)s,LINE=%(line)s,FAILED=%(failed)s,EVERY=%(every)d,MOST=%(most)d;
var el=null,all=document.querySelectorAll('p,div');
for(var i=0;i<all.length;i++){if(!all[i].children.length&&all[i].textContent.trim()===LINE){el=all[i];break;}}
if(el){el.setAttribute('role','status');el.setAttribute('aria-live','polite');el.id='kitReadyLine';}
function say(w){if(el&&w){el.textContent=w;}}
function again(){
  var k='kitReady:'+KIT,now=Date.now(),was=[];
  try{was=JSON.parse(sessionStorage.getItem(k)||'[]').filter(function(t){return now-t<60000;});}catch(e){was=[];}
  if(was.length>=MOST){say(FAILED);return;}
  was.push(now);
  try{sessionStorage.setItem(k,JSON.stringify(was));}catch(e){}
  location.reload();
}
function ask(){
  fetch('/arrange-state?page=ready&kit='+encodeURIComponent(KIT),{cache:'no-store'})
    .then(function(r){return r.json();})
    .then(function(j){
      if(j&&j.ready==='ready'){again();return;}
      if(j&&j.ready==='making'){setTimeout(ask,EVERY);return;}
      say((j&&j.words)||FAILED);
    })
    .catch(function(){setTimeout(ask,EVERY*3);});
}
setTimeout(ask,EVERY);
})();</script>"""


def _js(v):
    return json.dumps(v).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def waiting_page(kit_name, plain_page):
    page = plain_page(GETTING)
    script = _SCRIPT % {"kit": _js(kit_name), "line": _js(GETTING), "failed": _js(FAILED),
                        "every": ASK_EVERY_MS, "most": RELOADS_MOST}
    cut = page.rfind("</body>")
    return page[:cut] + script + page[cut:] if cut >= 0 else page + script


def page_instead(kit, plain_page, cross_site=False, opens_without=False, wait=WAIT_IN_REQUEST):
    kit = Path(kit)
    if arrange.sheet_rows(kit):
        return None
    if cross_site:
        return None if opens_without else plain_page(arrange.CANT_FIND)
    try:
        got = settle(kit, wait)
    except (Exception, SystemExit) as e:
        arrange.log(f"getting photos ready: {kit.name!r} couldn't be looked at: {e.__class__.__name__}: {str(e)[:160]}")
        got = {"state": "failed", "words": FAILED}
    if got["state"] == "ready":
        return None
    if got["state"] == "making":
        return waiting_page(kit.name, plain_page)
    if opens_without:
        return None
    return plain_page(got["words"])


def _forget_for_tests():
    with _LOCK:
        _JOBS.clear()
