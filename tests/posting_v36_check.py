#!/usr/bin/env python3
"""The posting queue as Nicole's v36 (Dec 1) has it: the grid at least 564 px wide whatever her line above it says
(section 19), and no caption, hook or words link anywhere (section 4): not on the page, not in a post's panel, not
in a reminder's event or calendar file.

    python3 tests/posting_v36_check.py [--port 9460] [--work <a folder to keep the run in>] [--no-chrome]

On the words page check's pretend Assistant (one kit, tiny pictures, a scratch STUDIO_HOME, REMINDERS_BACKEND=file:
never the real Calendar):
  * the page's rule .gridbox{min-width:min(564px,100%)}; in a hidden Chrome the grid is 564 px wide at a desktop
    width, however short her line, and no wider than the page at a phone's width;
  * her line reads "Click on a post to change the photo it shows in your grid." and a tile's hint has no caption;
  * no caption, hook, Copy caption, Open my words, Write my words, "No caption yet." or words page link on the page,
    with a caption and hooks sitting in the kit's older record all the same;
  * /posting/panel answers "words": null;
  * reminders.notes(): the cover line for a reel with a grid photo, the "isn't slide 1" line for a carousel, "" for
    the rest, never a caption (an older record's caption passed in is ignored);
  * a reminder turned on (the calendar file a PC gets) carries no caption; the ask and the "I'll remind you"
    lines say nothing of a caption.

The page server and the hidden Chrome are this test's own and are stopped at the end. Every line says PASS, FAIL
or SKIP; exit 1 only when something FAILED. Python 3.9, standard library only, a Mac or a PC.
"""
import argparse
import html
import json
import os
import re
import shutil
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPTS = ROOT / "plugins" / "the-engine" / "skills" / "studio-manager" / "scripts"
sys.path.insert(0, str(HERE))
import chrome_drive  # noqa: E402
from chrome_drive import case, group  # noqa: E402
import words_page_check as wpc  # noqa: E402

KIT, HOOKS = wpc.KIT, wpc.HOOKS
CAPTION = "MINI SESSIONS are coming to Laguna Beach on December 4th!!!"
HINT = "Click on a post to change the photo it shows in your grid."
BAD = ("caption", "hook", "words.html", "open my words", "write my words", "your words page")


def skip(line):
    print("SKIP  " + line, flush=True)


def summary():
    res = chrome_drive._results
    bad = [n for n, ok in res if not ok]
    print("\n%d of %d passed." % (len(res) - len(bad), len(res)) + (" FAILED: %d" % len(bad) if bad else ""), flush=True)
    return 1 if bad else 0


def page_state(s):
    code, _, raw = s.http("GET", "/posting.html")
    m = re.search(r"<script type='application/json' id='data'>(.*?)</script>", raw.decode("utf-8"), re.S)
    return json.loads(m.group(1).replace("<\\/", "</")) if code == 200 and m else {}


def ready(s):
    """The kit's reel and carousel ready to post, a rhythm set, a caption and hooks in the older record."""
    s.reel_made()
    s.slides_made(4)
    s.words("draft", "reel", {"caption": CAPTION, "hooks": HOOKS})
    s.save("carousel", own="Their own typed caption.")
    s.http("POST", "/words-rhythm", {"text": "3 a week"})
    for p in ("reel", "carousel"):
        code = s.http("POST", "/words-queue", {"kit": KIT, "piece": p})[0]
        if code != 200:
            raise RuntimeError("the %s could not be added (%s)" % (p, code))
    g = {x["role"]: x for x in page_state(s).get("greens", [])}
    return g["reel"], g["carousel"]


EMPTY = "2026-10-02 Empty Broll"
GONE = "2026-10-03 Gone Away"


def add_no_photo_posts(s, pq, rid):
    """Fix round, Dec 2: two more green reel posts beside the kit's own. One on a kit that IS there with no photos to
    pick from (an empty Photos folder: a B-roll reel, a video-only single post); one on a kit that is not there (its
    drive unplugged). Written straight into the scratch queue, copied from the kit's own reel post."""
    d = pq.load()
    src = next(x for x in d["pieces"] if x.get("id") == rid)
    content = Path(src["kit"]).parent
    k = content / EMPTY
    (k / "Photos").mkdir(parents=True, exist_ok=True)
    (k / ".kit").mkdir(exist_ok=True)
    (k / ".kit" / "kit.json").write_text(json.dumps({"name": "Empty Broll", "folder": EMPTY, "date": "2026-10-02"}), encoding="utf-8")
    for name, short, day in ((EMPTY, "empty-broll", "2026-12-20"), (GONE, "gone-away", "2026-12-21")):
        x = {k2: v for k2, v in src.items() if k2 not in ("thumb", "cover", "event_uid", "event_sig", "event_cal", "remind_on", "remind_time")}
        x.update(id="kit:%s-reel" % short, kit=str(content / name), shoot_name=name.split(" ", 1)[1], date=day, status="green")
        d["pieces"].append(x)
    pq.save(d)
    return "kit:empty-broll-reel", "kit:gone-away-reel"


def check_requests(s, pq, rem):
    reel, car = ready(s)
    rid, cid = reel["id"], car["id"]
    s.rid, s.cid = rid, cid
    code, _, raw = s.http("GET", "/posting.html")
    page = raw.decode("utf-8")
    low = html.unescape(page).lower()
    case("the page answers", code == 200 and "id='grid'" in page, code)
    case("section 19: the grid's rule, min-width: min(564px, 100%)", ".gridbox{min-width:min(564px,100%)}" in page)
    case("her line: \"%s\" (no 'or to copy its caption')" % HINT, (">%s<" % HINT) in page and "copy its caption" not in low)
    case("a tile's hint: 'Click to change its photo · drag to move it'", "Click to change its photo · drag to move it" in page and "or copy its caption" not in page)
    # every line of the page that names a caption, a hook or the words page must be a note in the script (one that
    # names v36), never something the page shows
    def shown(b):
        return [l.strip()[:120] for l in low.splitlines() if b in l and "v36" not in l and not l.strip().startswith("//") and not l.strip().startswith("#")]
    hits = {b: shown(b) for b in BAD if shown(b)}
    case("section 4: no caption, hook or words link in anything the page shows (what is left names v36 in the script's own notes)", not hits, hits)
    case("...the older record's caption and hooks are nowhere in the page", CAPTION not in page and HOOKS[0] not in html.unescape(page))
    code, j, _ = s.http("GET", "/posting/panel?id=" + quote(rid, safe=""))
    case("/posting/panel: \"words\" is null for the reel (its photos still offered)", code == 200 and j["ok"] and j["words"] is None and len(j["choices"]) >= 4, j)
    code, j2, _ = s.http("GET", "/posting/panel?id=" + quote(cid, safe=""))
    case("...and for the carousel", code == 200 and j2["words"] is None and "Their own typed caption" not in json.dumps(j2), j2.get("words"))
    case("posting_queue.panel_for answers words None in the process too", pq.panel_for(rid)["words"] is None)
    eid, gid = add_no_photo_posts(s, pq, rid)
    code, je, _ = s.http("GET", "/posting/panel?id=" + quote(eid, safe=""))
    code2, jg, _ = s.http("GET", "/posting/panel?id=" + quote(gid, safe=""))
    _, jr, _ = s.http("GET", "/posting/panel?id=" + quote(rid, safe=""))
    case("fix round: /posting/panel says \"reach\": a kit that is there with no photos to pick from is reached (its reminder stays); a kit not there is not",
         code == 200 and je.get("reach") is True and je["choices"] == [] and code2 == 200 and jg.get("reach") is False and jr.get("reach") is True, (je, jg))
    # the reminder's words and notes
    ask = re.search(r"ask:'([^']*)'", page)
    pc_ask = re.search(r"pc_ask:'([^']*)'", page)
    on3 = re.search(r"on3:'([^']*)'", page)
    case("the reminder's lines on the page say nothing of a caption: the ask, the PC ask, the 'I'll remind you' tail",
         ask and ask.group(1) == "Want a reminder on its posting day? Your phone will tell you when to post."
         and pc_ask and "caption" not in pc_ask.group(1) and on3 and on3.group(1) == " calendar.", (ask and ask.group(1), pc_ask and pc_ask.group(1), on3 and on3.group(1)))
    piece_reel = {"kind": "reel", "cover": "Photos/beach-003.jpg", "id": rid}
    piece_car = {"kind": "carousel", "cover": "Carousel/Slide 03 (beach-003).jpg", "id": cid}
    old = {"caption": CAPTION, "hooks": HOOKS, "picked": [0]}
    case("reminders.notes(): a reel with a grid photo gets the cover line only, whatever caption an older record passes in",
         rem.notes(piece_reel, old) == "When you post, tap Edit cover and choose the photo you picked for your grid." and rem.notes(piece_reel) == rem.notes(piece_reel, old))
    case("...a carousel whose grid photo isn't slide 1: that line only", rem.notes(piece_car, old) == "Your grid photo isn't slide 1: move it to the front before you post.")
    case("...a reel with no grid photo, a carousel on slide 1: empty notes, never 'No caption yet.'",
         rem.notes({"kind": "reel", "id": rid}, old) == "" and rem.notes({"kind": "carousel", "cover": "Carousel/Slide 01 (beach-001).jpg"}, old) == "")
    case("...and no notes ever carry a caption or a hook", all("caption" not in rem.notes(p, old).lower() and HOOKS[0] not in rem.notes(p, old) for p in (piece_reel, piece_car)))
    # a reminder on, the PC way (a calendar file): no caption in it
    code, j, _ = s.http("POST", "/posting", {"action": "remind", "id": rid, "time": "09:00"})
    files = []
    deadline = time.time() + 20
    while time.time() < deadline and not files:
        files = sorted((s.studio / "reminders").glob("*.ics")) if (s.studio / "reminders").exists() else []
        time.sleep(0.2)
    text = files[0].read_text(encoding="utf-8") if files else ""
    case("a reminder turned on: its calendar file has the event and its alert and no caption, no hook",
         code == 200 and files and "BEGIN:VEVENT" in text and "BEGIN:VALARM" in text and "MINI SESSIONS" not in text.replace("\r\n ", "").replace("\n ", "")
         and "caption" not in text.lower() and HOOKS[0] not in text, (code, text[:400]))
    return rid, cid


def check_browser(c, s):
    c.open(s.url("/posting.html"))
    c.wait_for("document.querySelectorAll('#grid .tile.mine').length === 4", 10)
    m = c.js("(function(){ var g = document.getElementById('grid'), h = document.getElementById('pickhint'); var k = h.cloneNode(true); k.removeAttribute('id'); k.hidden = false;"
             " k.style.cssText += ';position:absolute;left:0;top:0;width:max-content;visibility:hidden'; h.closest('.sec').appendChild(k); var lw = k.getBoundingClientRect().width; k.remove();"
             " return {w: g.getBoundingClientRect().width, line: lw, vw: innerWidth, sw: document.documentElement.scrollWidth, hint: h.textContent}; })()")
    case("at a desktop width the grid is 564 px wide (section 19), wider than her shorter line, and the page has no sideways scroll",
         abs(m["w"] - 564) <= 1 and m["line"] < 560 and m["sw"] <= m["vw"] and m["hint"] == HINT, m)
    c.click("#grid .tile.mine[data-id=%s]" % json.dumps(s.cid))     # the carousel (the reel's reminder is on: its button reads "Reminder: ...")
    c.wait_for("!!document.getElementById('pick') && !document.getElementById('pick').hidden", 10)
    c.wait_for("!!document.querySelector('#pick .rslot') && document.querySelector('#pick .rslot').textContent.trim().length > 0", 15)
    row = c.js("Array.from(document.querySelectorAll('#pick .pw > *')).filter(function(e){ return e.textContent; }).map(function(e){ return e.textContent; })")
    case("a post's panel: the row holds Set a reminder to post alone; no Copy caption, Copy my hook, Open my words", row == ["Set a reminder to post"]
         and c.count("#pick .pw button[data-c]") == 0 and c.count("#pick .pwl") == 0, row)
    # fix round, Dec 2: the reminder row is drawn because the kit can be reached, not because the strip has photos
    for eid, want, why in (("kit:empty-broll-reel", ["Set a reminder to post"], "a kit that is there with no photos to pick from: the row still holds Set a reminder to post"),
                           ("kit:gone-away-reel", [], "a kit that can't be reached right now: no row, as before")):
        c.js("typeof closePick === 'function' && closePick()")
        c.click("#grid .tile.mine[data-id=%s]" % json.dumps(eid))
        c.wait_for("(function(){ var p = document.getElementById('pick'), e = p && p.querySelector('.strip .empty'); return !!p && !p.hidden && p.dataset.id === %s"
                   " && (!!p.querySelector('.strip img') || (!!e && e.textContent.indexOf('Finding') < 0)); })()" % json.dumps(eid), 15)
        time.sleep(0.3)
        r = c.js("Array.from(document.querySelectorAll('#pick .pw > *')).filter(function(e){ return e.textContent; }).map(function(e){ return e.textContent; })")
        case("fix round: " + why, r == want, r)
    c.js("typeof closePick === 'function' && closePick()")
    case("...and no caption, hook or words page link anywhere in the drawn page", c.js("(function(){ var t = document.body.innerText.toLowerCase(); return [t.indexOf('caption'), t.indexOf('hook'), document.documentElement.outerHTML.indexOf('/words.html')]; })()") == [-1, -1, -1])
    # fix round, Dec 2 (section 3): the kit page shows no "copy this into the chat" line, whatever the search says
    c.open(s.url("/content/%s/Post%%20kit.html" % quote(wpc.KIT, safe="")))
    c.wait_for("!!document.getElementById('pw')", 15)
    time.sleep(3)
    # v38 section 8 (Nicole, Dec 2): the ideas for this shoot (#ideas, and its pop-up in #ideasFixed) give a line to copy
    # ("Give me ideas for <shoot>"); that line is hers. Everywhere else on the page, as before, none.
    r = c.js("(function(){ var t = document.body.innerText, i = ['ideas', 'ideasFixed'].map(function(x){ var e = document.getElementById(x); return e ? e.innerText : ''; }).join('\\n'),"
             " pw = document.getElementById('pw').innerText, bad = function(l){ return l.indexOf('into the chat') >= 0 || l.indexOf('laughing') >= 0; };"
             " return {pw: !bad(pw), other: t.split('\\n').filter(function(l){ return bad(l) && i.indexOf(l) < 0; }), ideas: i.indexOf('Give me ideas for ') >= 0}; })()")
    case("section 3: the post kit page shows no line to copy into the chat (the 'laughing or a kiss' line, or the PC's) outside the ideas for this shoot (v38)",
         r["pw"] and not r["other"] and c.js("getComputedStyle(document.getElementById('pwMore')).display") == "none", r)
    case("v38 section 8: the ideas for this shoot give their own line to copy, 'Give me ideas for <shoot>'", r["ideas"] is True, r)
    c.phone(390, 844)
    try:
        c.open(s.url("/posting.html"))
        c.wait_for("document.querySelectorAll('#grid .tile.mine').length === 4", 10)
        p = c.js("(function(){ var g = document.getElementById('grid'); return {w: g.getBoundingClientRect().width, vw: innerWidth, sw: document.documentElement.scrollWidth}; })()")
        case("at a phone's width the grid is no wider than the page (min(564px, 100%)), no sideways scroll", p["w"] <= p["vw"] and p["sw"] <= p["vw"], p)
    finally:
        c.desktop()
    case("no page errors, nothing asked of the internet", not c.page_errors() and not c.outside_requests(), (c.page_errors()[:2], c.outside_requests()[:2]))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--work", help="a folder for this run, kept afterwards")
    ap.add_argument("--port", type=int, default=9460)
    ap.add_argument("--no-chrome", action="store_true")
    a = ap.parse_args()
    if any(p in chrome_drive.NEVER_PORTS or p in (8790, 8791, 8792, 8799) for p in range(a.port, a.port + 20)):
        print("STOP: that port is one a person's own page server uses")
        return 2
    keep = bool(a.work)
    work = Path(a.work).resolve() / time.strftime("run-%H%M%S") if a.work else Path(tempfile.mkdtemp(prefix="posting-v36-check-")).resolve()
    work.mkdir(parents=True, exist_ok=True)
    os.environ.update(STUDIO_NO_WINDOWS_FOR_TESTS="1", REMINDERS_BACKEND="file")
    s = wpc.Setup(work, a.port)
    s.env.update(STUDIO_NO_WINDOWS_FOR_TESTS="1", REMINDERS_BACKEND="file", PHOTO_WORDS_PRETEND="none")
    s.make()
    wpc.page_module(s)
    import posting_queue as pq
    import reminders as rem
    try:
        case("the test's own scratch home, never the real one", Path(pq.HOME) == s.studio and ".studio" not in str(pq.HOME))
        s.start()
        group("by request", check_requests, s, pq, rem)
        if a.no_chrome or not chrome_drive.find_chrome():
            skip("the page in a browser: " + ("not asked for" if a.no_chrome else "no Chrome on this computer"))
        else:
            with chrome_drive.Chrome(work=str(work), size=(1280, 900)) as c:
                group("the page in a browser", check_browser, c, s)
    finally:
        s.stop()
        chrome_drive.stop_all()
        if not keep:
            shutil.rmtree(str(work), ignore_errors=True)
        else:
            print("kept: %s" % work, flush=True)
    return summary()


if __name__ == "__main__":
    sys.exit(main())
