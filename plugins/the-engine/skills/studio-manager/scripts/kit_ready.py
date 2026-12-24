#!/usr/bin/env python3
"""A page never sends them to the chat: when a post kit has photos but no numbered list yet, the page makes the
list itself and opens (Nicole's v32, section 1, Nov 23: "why did it say this and why would we need to say make my
posts").

Before this, a post kit with no .kit/sheet.json (one made on the older pages, or one whose photos were never
numbered) opened as "This shoot isn't ready for this yet. Say "make posts from this shoot" to the Assistant
first." on the reel page, the designers, the talking page and the pickers. Now every page that needs the list asks
here:

    look(kit)              how the kit stands, and the making started when it is needed (never waits)
    settle(kit, wait)      the same, after waiting a moment for a list that is being made (a small shoot is ready
                           inside the request, and the page simply opens)
    page_instead(...)      for a page's own GET: None when the page can open as ever, else the page to send in its
                           place (her "Getting your photos ready…" with a look every 0.7 s that reloads the page the
                           moment the list is there, or the plain line saying why this kit can't be used)
    words(kit)             for a route that answers in JSON: the line to say in place of the old one
    for_page(kit)          what GET /arrange-state?kit=<folder>&page=ready answers (the waiting page asks it)

How a kit stands ("state"):
    ready     it has a numbered list with photos on it
    making    the list is being made right now (or its photos are still being copied in: it waits for them)
    none      no finished photos in its Photos folder (her line), or the vault with no photo in it yet (ours)
    away      its photos are kept somewhere that isn't there right now: a drive unplugged (ours)
    failed    the list could not be made (ours); tried again after RETRY_AFTER seconds, never in a loop

Rules this file keeps:
  * The list is made by the ONE way photos get numbered, kit.py sheet (reel.py sheet behind it; the vault's own
    writer for the vault), as a quick list: no contact sheet is drawn. A list that is there is handed to it, so
    every number already given stays (her v27 rule). A list that is there and can't be read is never made again
    from nothing: that is "failed", and nothing is written.
  * Never inside a request: a thread of the page server makes it, one per kit, so two pages opening at once make
    one list, and a page that opens again while it is being made waits on the same one. Safe twice: a kit with a
    list is "ready" and nothing is started.
  * Nothing of the photographer's is written: only the kit's own hidden records (sheet.json, the count in
    kit.json through kit.update_rec, the small copies), exactly what `kit.py sheet` and the pickers write.
  * No path and no file name in anything a page is sent. A shoot is its folder name.
  * Nothing here exits the process: a server thread must never bring the server down.

Python 3.9, standard library only. Nothing here is Mac-only.
"""
import json
import os
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import arrange          # noqa: E402
import kit as kit_mod   # noqa: E402

# Hers, word for word (UPDATE-v32.md, section 1):
WORDS = {
    "getting": "Getting your photos ready…",
    "no_photos": "There are no photos in this shoot's Photos folder yet. Add your finished photos, then try again.",
}
# Ours, drafts for Nicole (hers names the cases and gives no line):
OUR_WORDS = {
    "away": ("I can't find this shoot's photos right now. If they're on a drive that isn't plugged in, plug it in, then try again.",
             "the drive unplugged: the post kit is there but the folder its photos are kept in is not"),
    "failed": ("I couldn't get this shoot's photos ready. Try again in a moment.",
               "the numbered list could not be made, or the one that is there can't be read"),
    "damaged": ("I can't read this shoot's photo list, so I haven't changed anything. Tell the Assistant and it'll sort it out.",
                "v26 drive safety, T46: the numbered list is there and damaged (not only in use this moment): waiting never mends it"),
    "points_none": ("This post kit has no photos yet. Open the post kit and press + Add photos and videos.",
                    "ours (kit points): a post kit that points at its photos, with none added yet (it has no Photos folder to name)"),
    "vault_none": ("Your vault has no photos yet. Add a shoot to your vault first.",
                   "the vault with no photo in it: her line names a shoot's Photos folder, which the vault hasn't got"),
}
GETTING = WORDS["getting"]
NO_PHOTOS = WORDS["no_photos"]
AWAY = OUR_WORDS["away"][0]
FAILED = OUR_WORDS["failed"][0]
DAMAGED = OUR_WORDS["damaged"][0]
VAULT_NONE = OUR_WORDS["vault_none"][0]
POINTS_NONE = OUR_WORDS["points_none"][0]

WAIT_IN_REQUEST = 1.5     # seconds a page's own request waits for the list before her waiting line is sent instead
ASK_EVERY_MS = 700        # how often the waiting page looks
RETRY_AFTER = 20.0        # seconds before a list that could not be made is tried again
SETTLE = 2.0              # a photo changed this recently is still being copied in: the list waits for it (the reel
                          # page's own rule, reel_page.RELIST_SETTLE)
RELOADS_MOST = 3          # the waiting page reloads at most this often in a minute, then says the "failed" line

TEST_PAUSE = "STUDIO_KIT_READY_PAUSE_FOR_TESTS"   # tests only: seconds the making waits first, so the waiting page can be seen

_LOCK = threading.Lock()
_JOBS = {}                # kit path -> {"thread": Thread, "failed": when the last try failed (0: it didn't)}


def _is_vault(kit):
    try:
        return kit_mod.is_vault(kit_mod.load_rec(kit))
    except (Exception, SystemExit):  # noqa: BLE001
        return False


def _is_standing(kit):
    try:
        import library_page
        return library_page.is_standing(Path(kit))
    except (Exception, SystemExit):  # noqa: BLE001
        return False


def _points(kit):
    """ours (kit points): does this post kit point at its photos where they are (kit_points.py)?"""
    try:
        import kit_points
        return kit_points.is_pointing(Path(kit))
    except (Exception, SystemExit):  # noqa: BLE001
        return False


def _look_points(kit):
    """ours (kit points): how a kit that POINTS stands when its numbered list has no row. Its list is written from
    its own record and from nothing else, so no drive is asked: a readable record with photos in it is made into
    the list here and now (quick: no file is opened) and the kit is "ready", plugged in or not. It is never "away",
    and "none" only when its record truly holds no photo. A record that can't be read right now is "failed" in its
    own words, and nothing is written."""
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
    except (Exception, SystemExit):  # noqa: BLE001
        return {"state": "failed", "words": FAILED}
    if isinstance(rec, dict) and rec.get("making"):
        return {"state": "making", "words": GETTING}          # the box is still bringing its photos in
    return {"state": "none", "words": POINTS_NONE}


def _list_file(kit):
    return Path(kit) / ".kit" / "sheet.json"


def _list_reads(kit):
    """The numbered list as it is on the drive: "none" (no such file), "bad" (there, and not a list that can be
    read), "ok"."""
    p = _list_file(kit)
    try:
        if not p.is_file():
            return "none"
        d = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "bad"
    return "ok" if isinstance(d, dict) and isinstance(d.get("photos"), list) else "bad"


def _bad_list_words(kit):
    """T46 (v26 drive safety). The line for a numbered list that can't be read. Damaged (empty, cut short): no waiting
    mends it, and going back to the list from before is done with the Assistant (kit.py sheet --from-before). Only in
    use this moment, or a list that is made again from a record of its own (the library): "Try again", as before."""
    try:
        return DAMAGED if kit_mod.list_unread(kit) and kit_mod.list_state(kit)[0] == "damaged" else FAILED
    except (Exception, SystemExit):  # noqa: BLE001
        return FAILED


def photos_there(kit, now=None):
    """The kit's finished photos, by the rule the numbered list itself goes by (reel.py's edited_photos: a plain
    file, a photo's ending, not hidden): "have", "settling" (some, and one changed in the last SETTLE seconds: still
    being copied in), "none" (the Photos folder holds none, or isn't there), "away" (the kit keeps its photos in
    another folder, and that folder isn't there right now, or can't be listed)."""
    now = time.time() if now is None else now
    try:
        rec = kit_mod.load_rec(kit)
    except (Exception, SystemExit):  # noqa: BLE001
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
            if 0 <= now - f.stat().st_mtime < SETTLE:      # (a file dated in the future is not "still being copied")
                fresh = True
        return "settling" if some and fresh else "have" if some else "none"
    except OSError:
        return "away"


def _make(kit):
    """The thread: the list, made the one way (a quick one), then the small copies started. Whatever goes wrong
    is noted, never raised."""
    key, ok = str(kit), False
    try:
        pause = float(os.environ.get(TEST_PAUSE) or 0)
        if pause > 0:
            time.sleep(min(pause, 30))
        ok = kit_mod.sheet(Path(kit), quick=True) == 0 and (bool(arrange.sheet_rows(kit)) or _list_reads(kit) == "ok")
    except (Exception, SystemExit) as e:  # noqa: BLE001
        arrange.log(f"getting photos ready: the list for {Path(kit).name!r} couldn't be made: {e.__class__.__name__}: {str(e)[:160]}")
    if ok and arrange.sheet_rows(kit):
        try:
            arrange.start_previews(Path(kit))
        except (Exception, SystemExit):  # noqa: BLE001
            pass
    with _LOCK:
        j = _JOBS.get(key)
        if j is not None:
            j["failed"] = 0 if ok else time.time()


def _start(kit):
    """Start making the kit's list unless it is being made already. "making", or "failed" when the last try failed
    less than RETRY_AFTER seconds ago (nothing is started then)."""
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
    """May this kit's numbered list be EMPTY and the kit still be worked on? The vault (v29) and the standing Single
    posts kit (v36 section 13): their photos come in as they are used. For design.py's "not rows" refusals to call
    (an ask to that lane; see Lane L's report): `if (not rows and not kit_ready.empty_ok(kit)) or not stamp`."""
    kit = Path(kit)
    return (_is_vault(kit) or _is_standing(kit)) and _list_reads(kit) == "ok"


def look(kit, start=True):
    """How the kit stands: {"state": ready | making | none | away | failed, "words": the line for the page}.
    Starts the list's making when it is needed and `start` is true; never waits."""
    kit = Path(kit)
    if arrange.sheet_rows(kit):
        return {"state": "ready", "words": ""}
    if _points(kit):
        return _look_points(kit)            # ours (kit points): from the kit's own record, whatever its drive does
    if _being_made(kit) is not None:
        return {"state": "making", "words": GETTING}
    reads = _list_reads(kit)
    if reads == "bad":
        # a list is there and can't be read: never made again from nothing (a number must never move)
        return {"state": "failed", "words": _bad_list_words(kit)}
    if _is_vault(kit):
        if reads == "ok":
            return {"state": "none", "words": VAULT_NONE}     # the vault's own list, with no photo on it yet
        st = _start(kit) if start else "making"
        return {"state": st, "words": GETTING if st == "making" else FAILED}
    if _is_standing(kit):
        # v36 section 13: the standing Single posts kit is the one kit allowed an empty numbered list (its posts take
        # photos from Your library as they are made). A readable list, empty or not, is ready; none yet is written
        # empty now (new_kit_box._number, the list's own writer for a single kit) and is ready the moment it is.
        if reads == "ok":
            return {"state": "ready", "words": ""}
        try:
            import new_kit_box
            new_kit_box._number(kit, "add")
        except (Exception, SystemExit) as e:  # noqa: BLE001
            arrange.log(f"getting photos ready: the empty list for {kit.name!r} couldn't be written: {e.__class__.__name__}: {str(e)[:160]}")
        return {"state": "ready", "words": ""} if _list_reads(kit) == "ok" else {"state": "failed", "words": FAILED}
    there = photos_there(kit)
    if there == "none":
        # a single post (v33, one_video.py) is one video and no photos: her line names a shoot's Photos folder,
        # which is not what is missing there, so it gets its own plain line (ours, a draft)
        if arrange.single_without_photos(kit):
            return {"state": "none", "words": arrange.SINGLE_NO_PHOTOS}
        return {"state": "none", "words": NO_PHOTOS}
    if there == "away":
        return {"state": "away", "words": AWAY}
    if there == "settling":
        return {"state": "making", "words": GETTING}          # still being copied in: looked at again in a moment
    st = _start(kit) if start else "making"
    return {"state": st, "words": GETTING if st == "making" else FAILED}


def settle(kit, wait=WAIT_IN_REQUEST, start=True):
    """look(), after waiting up to `wait` seconds for a list that is being made."""
    got = look(kit, start)
    if got["state"] != "making" or wait <= 0:
        return got
    t = _being_made(kit)
    if t is None:
        # ours (v22 ci): the try already over (a list that fails at once can be): how it ended, never "making"
        return look(kit, start)
    t.join(wait)
    return look(kit, False) if t.is_alive() else look(kit, start)


def words(kit, start=True):
    """For a route that answers in JSON where the kit has no list to work from: the line to say. Never the old
    "say make posts"; the making is started, so asking again in a moment works."""
    try:
        got = look(kit, start)
    except (Exception, SystemExit):  # noqa: BLE001
        return FAILED
    return got["words"] or FAILED       # "ready" here means the list was re-made between two looks: ask again


def for_page(kit):
    """GET /arrange-state?kit=<folder>&page=ready: {"ok": True, "ready": the state, "words": the line}."""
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
    """A value written into the page's script as JSON that can never end the script or the page around it."""
    return json.dumps(v).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def waiting_page(kit_name, plain_page):
    """Her "Getting your photos ready…" as a small page of the caller's own look (`plain_page`: a function that
    makes a plain page from one line), which looks every ASK_EVERY_MS and reloads itself the moment the list is
    there; when the kit turns out to be one that can't be used, the line becomes the one that says why. The kit
    is named by its folder name only."""
    page = plain_page(GETTING)
    script = _SCRIPT % {"kit": _js(kit_name), "line": _js(GETTING), "failed": _js(FAILED),
                        "every": ASK_EVERY_MS, "most": RELOADS_MOST}
    cut = page.rfind("</body>")
    return page[:cut] + script + page[cut:] if cut >= 0 else page + script


def page_instead(kit, plain_page, cross_site=False, opens_without=False, wait=WAIT_IN_REQUEST):
    """For a page's own GET. None when the page can open as ever (the kit has its list, made just now if need
    be). Otherwise the page to send in its place: her waiting line while the list is being made, or the plain line
    saying why this kit can't be used and what to do.
    `opens_without`: a page that works without the list (the post kit page, the words page) opens anyway when the
    kit can't have one; it only ever waits for a list that IS being made.
    `cross_site`: a link from another website starts nothing; it gets the plain "can't find" page."""
    kit = Path(kit)
    if arrange.sheet_rows(kit):
        return None
    if cross_site:
        return None if opens_without else plain_page(arrange.CANT_FIND)
    try:
        got = settle(kit, wait)
    except (Exception, SystemExit) as e:  # noqa: BLE001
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
    """Tests only: forget what was tried, so a "failed" does not wait out RETRY_AFTER."""
    with _LOCK:
        _JOBS.clear()
