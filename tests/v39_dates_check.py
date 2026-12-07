#!/usr/bin/env python3
"""One set of dates (Nicole's v39: Your calendar, Your grid, and the posting queue behind them), the faults found in it
and mended ("ours (v39 fix)" in the scripts), each with a check that fails without its mend.

    python3 tests/v39_dates_check.py [--port 9620] [--work <a folder to keep the run in>] [--chrome]

On ideas_v38_check's pretend Assistant (a scratch STUDIO_HOME, post kits written by hand, STUDIO_TODAY fixed at Mon
Dec 7, 2026; no pictures, so a PC runs it too) and a pretend phone calendar (REMINDERS_BACKEND=pretend: a file):
  * reminders: a drag on Your grid, opening the calendar, and a move from the chat each bring the phone's event along;
    one reminder per post (one Turn off ends it);
    a reminder set on the calendar stays when its reel becomes ready, and none is made once that reel went out; a
    shoot on an unplugged drive keeps its event as it is; a calendar that can't be read stops the round;
  * the day they picked: kept when the reel or carousel becomes ready, and never given to a second idea of the shoot;
  * Put it on my calendar pressed twice at once is one post; a one-slide carousel counts as on the calendar;
  * a drag on Your grid stops at the dragged post's old day and never asks for a day gone by;
  * the photo a post shows: a post put on from its own page can change it, and a design shows its own picture;
  * posts marked posted on the calendar count in the recap, the hello and "how much content do I have?", each once;
  * the day a single post was started for is kept when another day is tapped; "Check how my grid looks" never hands
    over a sheet of grey squares; a pick made from the chat makes no reel-page record of a reel nobody started;
  * --chrome: the month the calendar opens on is never switched under them; on a touch screen a swipe over Your grid
    scrolls the page and a held tile drags.

Every line says PASS or FAIL; it ends with "N of M passed." and exits 1 when anything FAILED. Never the real ~/.studio,
never a real calendar, never a window. Python 3.9, standard library only. (V39_SCRIPTS_FOR_TESTS points it at another
copy of the scripts, to see the checks fail.)
"""
import argparse
import http.client
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ideas_v38_check as iv  # noqa: E402  (its pretend Assistant, page server and helpers)
import posting_reminders_page_check as rpc  # noqa: E402  (the pretend phone calendar's helpers)

if os.environ.get("V39_SCRIPTS_FOR_TESTS"):
    iv.SCRIPTS = Path(os.environ["V39_SCRIPTS_FOR_TESTS"]).resolve()
sys.path.insert(0, str(iv.SCRIPTS))
import this_computer  # noqa: E402
case, group, gp, snippet = iv.case, iv.group, iv.gp, iv.snippet
REEL = "kit:katie-maternity-reel"
CAR = "kit:katie-maternity-carousel"


def fresh(work, name, backend="none"):
    e = iv.Env(Path(work) / name)
    e.env["REMINDERS_BACKEND"] = backend
    e.env["STUDIO_IDEAS_POPUP_FOR_TESTS"] = "off"
    e.setup()
    if backend == "pretend":
        rpc.cfg(e)
    return e


def reel_rec(kit, made=True, order=(1, 2, 3)):
    """The kit's one reel, as the reel page keeps it: its photos, and made in CapCut or not."""
    (kit / ".kit" / "reel-page.json").write_text(json.dumps({
        "v": 1, "saved": {"picks": [{"n": n, "h": ""} for n in order], "mine": True, "mine_picks": None, "song": None, "vibe": "beat",
                          "footage": False, "style": "first", "ask": "", "feel": "", "sel": {}},
        "made": [{"project": "Katie reel", "picks": "1,2,3", "vibe": "beat", "version": "v1", "when": 1764000000.0}] if made else []}), encoding="utf-8")


def set_cal(e, *posts):
    (e.studio / "calendar.json").write_text(json.dumps({"v": 1, "posts": [dict({"added": "2026-12-01T10:00:00", "how": "one", "by": "kit"}, **p) for p in posts]}), encoding="utf-8")


def set_queue(e, pieces, **more):
    (e.studio / "posting.json").write_text(json.dumps(dict({"pieces": pieces, "interval": 7.0, "reminded": {}, "remind": {"calendar": "Home", "time": "09:00"}}, **more)), encoding="utf-8")


def cal(e):
    return {c["id"]: c for c in iv.js(e.studio / "calendar.json")["posts"]}


def ask(e, code, *args):
    """One answer from the scripts: code sets `out`, which comes back as JSON."""
    c, o = snippet(e, "import io, contextlib\nimport ideas, posting_queue as pq, arrange\n" + code + "\nprint('\\n' + 'OUT ' + json.dumps(out))", *args)
    line = [x for x in o.splitlines() if x.startswith("OUT ")]
    return json.loads(line[-1][4:]) if line else {"error": o[-400:]}


def dates(e, pid):
    """The days the pretend phone calendar has an event for this post on (a list: two events would be two)."""
    return [x.get("date") for x in rpc.events(e, pid)]


def soon(fn, seconds=20):
    return rpc.until(fn, seconds)


def serve(e, port):
    s = iv.Server(e, port)
    s.start()
    s.studio = e.studio
    return s


# ---------- reminders ----------

def check_reminders_follow(work, port):
    group("a reminder follows its post: a drag on Your grid, opening the calendar, a move from the chat")
    e = fresh(work, "follow", "pretend")
    set_queue(e, [gp("Alpha", "green", 1, "2026-12-10"), gp("Bravo", "green", 2, "2026-12-14")])
    s = serve(e, port)
    try:
        time.sleep(1.5)
        rpc.settle(s)                     # (the server's own first round is over: the reminder below is set after it)
        set_queue(e, [dict(gp("Alpha", "green", 1, "2026-12-10"), remind_on=True, remind_time="09:00"), gp("Bravo", "green", 2, "2026-12-14")])
        s.http("GET", "/calendar?view=grid")
        case("opening Your grid brings the reminders into step (no other page does it any more)", soon(lambda: dates(e, "p-alpha") == ["2026-12-10"], 8), rpc.book(e))
        s.http("POST", "/posting", {"action": "remind-sync"})
        soon(lambda: dates(e, "p-alpha") == ["2026-12-10"], 10)
        rpc.settle(s)
        code, j, _ = s.http("POST", "/ideas", {"action": "reorder", "ids": ["q:p-bravo", "q:p-alpha"], "moved": "q:p-alpha", "onto": "q:p-bravo"})
        case("a post dragged on Your grid: its phone reminder moves to its new day",
             code == 200 and soon(lambda: dates(e, "p-alpha") == ["2026-12-14"], 8), (code, j and j.get("words"), rpc.book(e)))
    finally:
        s.stop()

    e = fresh(work, "chat", "pretend")
    reel_rec(e.a)
    set_queue(e, [])
    set_cal(e, {"id": "c1", "kit": str(e.a), "reel": "v1", "date": "2026-12-15", "remind_on": True, "remind_time": "09:00"})
    e.run("reminders.py", "sync")
    case("(a reminder set on a calendar post makes one event on its day)", dates(e, "cal:c1") == ["2026-12-15"], rpc.book(e))
    code, out = e.ideas("move", "c1", "--to", "2026-12-18")
    case("a calendar post moved from the chat: its phone reminder moves too", code == 0 and soon(lambda: dates(e, "cal:c1") == ["2026-12-18"], 15), (out[-200:], rpc.book(e)))


def check_reminder_stays(work):
    group("a reminder set on the calendar, once its reel is ready, and once it went out")
    e = fresh(work, "stays", "pretend")
    reel_rec(e.a)
    set_cal(e, {"id": "c1", "kit": str(e.a), "reel": "v1", "date": "2026-12-15", "remind_on": True, "remind_time": "09:00"})
    set_queue(e, [dict(gp("Katie Maternity", "yellow", pid=REEL, kit=e.a), made_at="2026-12-01T10:00:00")])
    e.run("reminders.py", "sync")
    code, out = e.run("posting_queue.py", "ready", "katie reel")
    e.run("reminders.py", "sync")
    case("its reel becomes ready: the reminder is still there, one event, on its day",
         code == 0 and soon(lambda: dates(e, "cal:c1") + dates(e, REEL) == ["2026-12-15"], 10), (out[-200:], rpc.book(e)))
    p = ask(e, "p = next(y for y in ideas.calendar_state()['posts'] if y['id'] == 'c1')\nout = [p['remind_on'], p['remind_time'], p['rpiece'], p.get('cpiece')]")
    case("...and the page shows it, and changes it where it is (the calendar post), its photo where that is (its piece)", p == [True, "09:00", "cal:c1", REEL], p)
    code, out = e.run("posting_queue.py", "posted", "katie reel")
    e.run("reminders.py", "sync")
    case("posted from the queue: the event that was there is all there is (a posted post keeps its event)", code == 0 and dates(e, "cal:c1") + dates(e, REEL) == ["2026-12-15"], (out[-200:], rpc.book(e)))
    code, out = e.run("posting_queue.py", "unposted", "katie reel")
    case("switched back to not posted: the calendar's post is not posted any more either",
         code == 0 and "posted_at" not in cal(e)["c1"] and ask(e, "out = [p['stage'] for p in ideas.calendar_state()['posts']]") == ["ready"], (out[-200:], cal(e)))
    # marked posted on the calendar itself, then switched back on the queue
    ask(e, "ideas.set_posted('c1', True)\nout = 1")
    e.run("posting_queue.py", "unposted", "katie reel")
    case("...the same when it was the calendar's own tick", "posted_at" not in cal(e)["c1"], cal(e))

    e = fresh(work, "wentout", "pretend")
    reel_rec(e.a)
    set_cal(e, {"id": "c1", "kit": str(e.a), "reel": "v1", "date": "2026-12-15", "remind_on": True, "remind_time": "09:00"})
    set_queue(e, [dict(gp("Katie Maternity", "posted", pid=REEL, kit=e.a), posted_at="2026-12-06T10:00:00")])
    e.run("reminders.py", "sync")
    case("a reel that already went out through the queue: no \"Post your reel today\" is ever made for it", not rpc.book(e), rpc.book(e))


def check_one_reminder(work, port):
    group("one reminder per post: set on the calendar and on its queue piece")
    # the reel ready with a 9 am reminder on its piece; taken out of line (the piece keeps its 9 am, unseen); a new one set on
    # the calendar at 6 pm; ready again
    e = fresh(work, "one", "pretend")
    reel_rec(e.a)
    set_cal(e, {"id": "c1", "kit": str(e.a), "reel": "v1", "date": "2026-12-15"})
    set_queue(e, [dict(gp("Katie Maternity", "green", 1, "2026-12-15", pid=REEL, kit=e.a), remind_on=True, remind_time="09:00")])
    e.run("reminders.py", "sync")
    e.run("posting_queue.py", "unready", "katie reel")
    look = "p = ideas.calendar_state()['posts'][0]\nout = [p['remind_on'], p['remind_time'], p['rpiece']]"
    s = serve(e, port)
    try:
        time.sleep(1.5)
        rpc.settle(s)
        code, _, _ = s.http("POST", "/ideas", {"action": "remind", "id": "c1", "time": "18:00"})
        s.http("POST", "/posting", {"action": "ready", "id": REEL})
        soon(lambda: len(rpc.book(e)) == 1 and not dates(e, REEL), 10)
        rpc.settle(s)
        got = ask(e, look)
        case("ready again: the 6 pm just picked is shown, never the piece's older 9 am", code == 200 and got[:2] == [True, "18:00"], (code, got))
        ev = rpc.events(e, "cal:c1") + rpc.events(e, REEL)
        case("...and it is the one event on their phone's calendar", len(ev) == 1 and ev[0].get("time") == "18:00", rpc.book(e))
        s.http("POST", "/ideas", {"action": "remind", "id": "c1", "time": None})
        case("one Turn off turns it off", ask(e, look)[0] is False and soon(lambda: not rpc.book(e), 10), (ask(e, look), rpc.book(e)))
        rpc.settle(s)

        # both already on in the records (made before this): the piece's is the one shown, and one Turn off ends both
        set_cal(e, {"id": "c1", "kit": str(e.a), "reel": "v1", "date": "2026-12-15", "remind_on": True, "remind_time": "18:00"},
                {"id": "c2", "kit": str(e.b), "idea": "i1", "date": "2026-12-16", "remind_on": True, "remind_time": "18:00"})
        set_queue(e, [dict(gp("Katie Maternity", "green", 1, "2026-12-15", pid=REEL, kit=e.a), remind_on=True, remind_time="09:00")])
        got = ask(e, look)
        code, _, _ = s.http("POST", "/posting", {"action": "remind", "id": REEL, "time": None})
        rpc.settle(s)
        after = ask(e, look)
        case("both on: turning off the one shown turns the post's reminder off, and no other post's", got == [True, "09:00", REEL] and code == 200
             and after[0] is False and [cal(e)[k]["remind_on"] for k in ("c1", "c2")] == [False, True] and not dates(e, "cal:c1") + dates(e, REEL), (got, after, cal(e), rpc.book(e)))
        code, _, _ = s.http("POST", "/posting", {"action": "remind", "id": "nobody", "time": "09:00"})
        case("(a post that isn't there is refused as before)", code == 400, code)
        rpc.settle(s)
        with open(str(e.studio / "calendar.lock"), "a", encoding="utf-8") as f:
            held = soon(lambda: this_computer.try_lock(f), 10)
            try:
                code, _, _ = s.http("POST", "/posting", {"action": "remind", "id": REEL, "time": "09:00"})
            except (OSError, http.client.HTTPException) as x:
                code = "no answer: " + x.__class__.__name__
            this_computer.unlock(f)
        case("the calendar's record held by another program the whole time: an answer all the same, and nothing changed",
             held and code == 503 and not iv.js(e.studio / "posting.json")["pieces"][0].get("remind_on"), (held, code))
    finally:
        s.stop()


def check_reminder_away(work):
    group("a reminder whose shoot can't be reached, or whose calendar can't be read")
    e = fresh(work, "away", "pretend")
    reel_rec(e.a)
    (e.a / ".kit" / "designs").mkdir()
    (e.a / ".kit" / "designs" / "d1.json").write_text(json.dumps({"id": "d1", "name": "Spring", "state": {"blocks": []}}), encoding="utf-8")
    set_cal(e, {"id": "c1", "kit": str(e.a), "piece": "carousel", "date": "2026-12-15", "remind_on": True, "remind_time": "09:00"})
    set_queue(e, [dict(gp("Katie Maternity", "green", 1, "2026-12-15", pid=CAR, kit=e.a), kind="carousel", remind_on=True, remind_time="09:00")])
    e.run("reminders.py", "sync")
    was = json.dumps(rpc.book(e), sort_keys=True)
    case("(one event for a post reminded through its queue piece)", len(rpc.book(e)) == 1, was)
    off = e.a.with_name(e.a.name + " off")
    os.rename(str(e.a), str(off))
    try:
        e.run("reminders.py", "sync")
        case("the drive unplugged: no second event for it, and the one there keeps its name and day", json.dumps(rpc.book(e), sort_keys=True) == was, rpc.book(e))
    finally:
        os.rename(str(off), str(e.a))
    e.run("reminders.py", "sync")
    case("...plugged in again: still one", json.dumps(rpc.book(e), sort_keys=True) == was, rpc.book(e))
    kinds = ask(e, "c = ideas.load_cal(); c['posts'] = [dict(c['posts'][0], id='c1', piece='design', design='d1'), dict(c['posts'][0], id='c2', piece='stories', design='d2')]\n"
                   "ideas.save_cal(c)\nout = [x['kind'] for x in pq._cal_remind_pieces({'pieces': []})]")
    case("a saved design is reminded as a carousel and a set of stories as stories, never as a reel", kinds == ["carousel", "stories"], kinds)
    got = ask(e, "def no(*a, **k):\n    raise ideas.Unreadable('calendar')\nideas.load_cal = no\n"
                 "try:\n    out = ['took it for', pq._cal_remind_pieces({'pieces': []})]\nexcept ideas.Unreadable:\n    out = 'stopped'")
    case("a calendar that can't be read this moment stops the round (it is never taken for one with no reminders)", got == "stopped", got)


# ---------- the day they picked ----------

def check_days_kept(work):
    group("the day they picked is kept")
    e = fresh(work, "days")
    reel_rec(e.a)
    set_cal(e, {"id": "c1", "kit": str(e.a), "reel": "v1", "date": "2026-12-23"}, {"id": "c2", "kit": str(e.a), "piece": "carousel", "date": "2026-12-28"})
    set_queue(e, [gp("Katie Maternity", "yellow", pid=REEL, kit=e.a), dict(gp("Katie Maternity", "yellow", pid=CAR, kit=e.a), kind="carousel")], interval=3.0)
    e.run("posting_queue.py", "ready", "katie reel")
    e.run("posting_queue.py", "ready", "katie carousel")
    q, c = iv.queue_of(e), cal(e)
    case("\"the reel's ready\" for a reel put on the calendar with its own button: the day they picked, on the calendar and in the queue",
         (q[REEL].get("date"), c["c1"]["date"]) == ("2026-12-23", "2026-12-23"), (q[REEL], c["c1"]))
    case("...the carousel too", (q[CAR].get("date"), c["c2"]["date"]) == ("2026-12-28", "2026-12-28"), (q[CAR], c["c2"]))

    # the day a kit was started for goes to one idea only
    e = fresh(work, "kitday")
    e.ideas("save", "Katie", "--file", e.file({"ideas": [dict(x, photos=[n]) for n, x in enumerate(iv.GOOD["ideas"][:4], 1)]}))
    days = []
    for d in range(8, 20):
        day = "2026-12-%02d" % d
        got = ask(e, "from pathlib import Path\nk = Path(sys.argv[1])\n"
                     "ideas._write(ideas.HOME / ideas.DAY_FILE, {'kits': {k.name: sys.argv[2]}})\n"
                     "r = ideas.load_ideas(k)\nout = [x[1].isoformat() for x in ideas.place(k, 'soon', dry=True, only={y['id'] for y in r['ideas']})[0]]", e.a, day)
        days.append((day, got))
    ok = all(isinstance(g, list) and len(g) == 4 and day in g and len(set(g)) == 4 for day, g in days)
    case("a kit started for a day (12 days tried): one idea goes on it, and no other idea of the shoot lands on that day", ok, [x for x in days if not isinstance(x[1], list) or len(set(x[1])) != 4][:3])

    ask(e, "ideas._write(ideas.HOME / ideas.DAY_FILE, {'pieces': {'A kit|reel:v2': '2026-12-20'}, 'kits': {'B': '2026-12-21'}})\nout = 1")
    got = ask(e, "ideas.day_hint('2026-12-22', 'kit')\nout = ideas._day_rec()")
    case("another day tapped: the day an earlier single post was started for is kept", got.get("pieces") == {"A kit|reel:v2": "2026-12-20"} and got.get("kits") == {"B": "2026-12-21"} and got.get("day") == "2026-12-22", got)


def check_put(work):
    group("Put it on my calendar")
    e = fresh(work, "put")
    reel_rec(e.a)
    set_queue(e, [])
    got = ask(e, "from pathlib import Path\nk = Path(sys.argv[1])\nideas.piece_on_calendar = lambda *a, **b: None      # both presses looked before either was saved\n"
                 "for _ in range(2):\n    ideas.put_piece(k, reel='v1', day='2026-12-15')\n    ideas.put_piece(k, piece='carousel', day='2026-12-16')\n"
                 "out = sorted([c.get('reel') or c.get('piece') for c in ideas.load_cal()['posts']])", e.a)
    case("two presses at once put a reel, and a carousel, on it once each", got == ["carousel", "v1"], got)
    # a one-slide carousel is a single post in the queue, and still its kit's carousel
    set_cal(e)
    set_queue(e, [dict(gp("Katie Maternity", "green", 1, "2026-12-11", pid=CAR, kit=e.a), kind="single")])
    got = ask(e, "from pathlib import Path\nimport kit\nk = Path(sys.argv[1])\nq = ideas.piece_on_calendar(k, what='carousel')\ny = kit.kit_calendar(k)['carousel']\n"
                 "out = [q and q['date'], y and y['date']]", e.a)
    case("a one-slide carousel with a day is on the calendar: its post kit says so, and it isn't put on a second time", got == ["2026-12-11", "2026-12-11"], got)


def check_drag(work):
    group("a drag on Your grid")
    e = fresh(work, "drag")
    set_queue(e, [gp("Alpha", "green", 1, "2026-12-07"), gp("Bravo", "green", 2, "2026-12-07"), gp("Charlie", "green", 3, "2026-12-08"), gp("Delta", "green", 4, "2026-12-12")])
    got = ask(e, "out = ideas.reorder(['q:p-delta', 'q:p-charlie', 'q:p-bravo', 'q:p-alpha'], 'q:p-alpha', 'q:p-charlie')")
    q = {k: v["date"] for k, v in iv.queue_of(e).items()}
    case("the dragged post's old day is as far as it goes: a post already there shares it, and no day gone by is ever asked for",
         got and got[0] is True and q == {"p-alpha": "2026-12-08", "p-bravo": "2026-12-07", "p-charlie": "2026-12-07", "p-delta": "2026-12-12"}, (got, q))


# ---------- the photo a post shows ----------

def check_photo(work):
    group("the photo a post shows in the grid")
    e = fresh(work, "photo")
    reel_rec(e.a, order=(4, 2))
    for did in ("d1", "d2"):
        sub = e.a / ".kit" / ("designs" if did == "d1" else "story-designs")
        sub.mkdir()
        (sub / (did + ".json")).write_text(json.dumps({"id": did, "name": "Mine", "state": {"blocks": [{"n": 9, "x": 900}, {"n": 8, "x": 10}]}}), encoding="utf-8")
        (sub / (did + ".preview.jpg")).write_bytes(b"\xff\xd8\xff\xd9")
    set_queue(e, [])
    set_cal(e, {"id": "c1", "kit": str(e.a), "reel": "v1", "date": "2026-12-15"}, {"id": "c2", "kit": str(e.a), "piece": "design", "design": "d1", "date": "2026-12-16"},
            {"id": "c3", "kit": str(e.a), "piece": "stories", "design": "d2", "date": "2026-12-17"})
    th = "{p['id']: p['thumb'] for p in ideas.calendar_state()['posts']}"
    t = ask(e, "out = " + th)
    case("a design and a set of stories put on the calendar show their own picture, never a blank tile",
         (t.get("c2") or "").startswith("/design-preview?") and "design=d1" in t["c2"] and "kind=stories" in (t.get("c3") or ""), t)
    got = ask(e, "a, b = ideas.cover_choices('c1'), ideas.cover_choices('c2')\nout = [a['ok'], [str(x.get('n') or x) for x in a['choices']][:2], b['ok'], [str(x.get('n') or x) for x in b['choices']][:2]]")
    case("Change the photo it shows, on a reel and on a carousel put on from its own page: its own photos first", got == [True, ["4", "2"], True, ["8", "9"]], got)
    before = iv.rd(e.studio / "calendar.json")
    bad = ask(e, "out = [ideas.set_cover('c1', 999)[0], ideas.set_cover('c9', 1)[0]]")
    case("a photo that isn't the shoot's, and a post that isn't there, are refused with nothing written", bad == [False, False] and iv.rd(e.studio / "calendar.json") == before, bad)
    got = ask(e, "out = [ideas.set_cover('c1', 7)[0], ideas.set_cover('c2', 5)[0], %s]" % th)
    case("a photo picked is kept on the post and shown", got[:2] == [True, True] and cal(e)["c1"]["cover"] == 7 and "7" in got[2]["c1"] and got[2]["c1"] != t["c1"] and not got[2]["c2"].startswith("/design-preview"), (got, cal(e)))


# ---------- what counts as posted and as ready ----------

def check_counts(work):
    group("posts on the calendar only count too, each once")
    e = fresh(work, "counts")
    reel_rec(e.a)
    reel_rec(e.b)
    at = "2026-12-07T08:00:00"
    set_cal(e, {"id": "c1", "kit": str(e.a), "reel": "v1", "date": "2026-12-07", "posted_at": at}, {"id": "c2", "kit": str(e.b), "reel": "v1", "date": "2026-12-15"})
    set_queue(e, [], interval=2.0)
    n = ask(e, "import wrapped, hello_lines, datetime\nout = [len(wrapped._posting()[0]), wrapped._posting()[1], [x['kind'] for x in hello_lines.posted_this_week(datetime.datetime(2026, 12, 7, 20, 0))], pq.tank(pq.load())[1]]")
    case("a reel marked posted on the calendar counts in the monthly recap, Your year and the hello", n[:1] == [1] and n[2] == ["reel"], n)
    case("a reel ready on the calendar counts in \"how much content do I have?\" and on the recap", n[1] == 1 and n[3] == 1, n)
    code, out = e.run("posting_queue.py", "tank")
    case("...in words", code == 0 and "1" in out and "nothing" not in out.lower(), out)
    # the same two with a queue piece each: never counted twice
    set_queue(e, [dict(gp("Katie Maternity", "posted", pid=REEL, kit=e.a), posted_at=at), gp("Beach Mini", "green", 1, "2026-12-15", pid="kit:beach-mini-reel", kit=e.b)], interval=2.0)
    n2 = ask(e, "import wrapped, hello_lines, datetime\nout = [len(wrapped._posting()[0]), wrapped._posting()[1], [x['kind'] for x in hello_lines.posted_this_week(datetime.datetime(2026, 12, 7, 20, 0))], pq.tank(pq.load())[1]]")
    case("a post the queue counts already is counted once", n2 == [1, 1, ["reel"], 1], n2)
    set_queue(e, [], interval=2.0)
    n3 = ask(e, "def no(*a, **k):\n    raise AssertionError('a lock was asked for')\narrange.locked = no\nimport threading\nwith pq.queue_lock():\n    out = pq.tank(pq.load())[1]")
    n4 = ask(e, "real, seen = ideas.calendar_state, []\ndef counted(*a, **k):\n    seen.append(1)\n    return real(*a, **k)\nideas.calendar_state = counted\n"
                "s = pq.state(pq.load())\nn = len(seen)\nout = [n, s['tank_line'] == pq.tank_words(pq.load())]")
    case("...and the queue's own answer reads the whole calendar once, not twice", n4 == [1, True], n4)
    case("counting takes no lock of the calendar's (it runs inside the queue's)", n3 == 1, n3)


# ---------- the rest ----------

def check_grid_sheet(work, port):
    group("\"Check how my grid looks\"")
    e = fresh(work, "sheet")
    reel_rec(e.a)
    set_queue(e, [])
    set_cal(e, {"id": "c1", "kit": str(e.a), "reel": "v1", "date": "2026-12-15"})
    dead = iv.free_port(port)
    (e.studio / "posting-url.txt").write_text("http://127.0.0.1:%d/posting.html" % dead, encoding="utf-8")
    for what, url in (("the page server can't be started", "None"), ("the page server doesn't answer", "'http://127.0.0.1:%d/home'" % dead)):
        got = ask(e, "import home\nhome.url = lambda: %s\nb = io.StringIO()\nwith contextlib.redirect_stdout(b):\n    r = ideas.cmd_grid_sheet()\nout = [r, b.getvalue()]" % url)
        case(what + ": it stops and says so, never a sheet of grey squares to judge", isinstance(got, list) and got[0] == 1 and "STOP" in got[1] and "SHEET" not in got[1], got)


def check_pick(work):
    group("the Assistant's pick for a reel nobody has started")
    e = fresh(work, "pick")
    code, out = e.run("kit.py", "picks", KIT_A, "--reel", "3,1+,2")
    r = iv.js(e.a / ".kit" / "kit.json").get("picks", {}).get("reel")
    case("the pick is the shoot's, and no reel-page record is made for it (the page shows it all the same)", code == 0 and r == [3, 1, 2] and not (e.a / ".kit" / "reel-page.json").exists(), (code, out[-200:], r))
    reel_rec(e.a, made=False, order=(5, 6))
    code, out = e.run("kit.py", "picks", KIT_A, "--reel", "2,3,4")
    sv = iv.js(e.a / ".kit" / "reel-page.json")["saved"]
    case("a reel they did start goes on the Assistant's pick, their own order kept beside it", code == 0 and sv["mine"] is False and [x["n"] for x in sv["picks"]] == [2, 3, 4] and [x["n"] for x in sv["mine_picks"]] == [5, 6], sv)


KIT_A = iv.KIT_A


# ---------- in a hidden Chrome ----------

def check_chrome(work, port):
    import chrome_drive
    group("in a hidden Chrome")
    if not chrome_drive.find_chrome():
        print("SKIP  no Chrome on this computer", flush=True)
        return
    e = fresh(work, "month")
    e.env["STUDIO_TODAY"] = "2026-12-28"          # a Monday in December's last week: the calendar opens on January
    set_queue(e, [gp("Alpha", "green", 1, "2026-12-30")])
    e2 = fresh(work, "touch")
    set_queue(e2, [gp("P%02d" % i, "green", i, "2026-12-%02d" % (8 + i)) for i in range(1, 16)])
    s, s2 = serve(e, port), serve(e2, port + 5)
    try:
        with chrome_drive.Chrome(work=str(work), size=(1280, 900)) as c:
            c.open("http://127.0.0.1:%d/calendar?first=2026-12-28" % s.port)
            c.wait_for("document.querySelectorAll('.day').length > 20", 10)
            time.sleep(1.5)
            days = c.js("Array.from(document.querySelectorAll('.day')).map(function(d){ return d.dataset.k || d.dataset.day || ''; }).filter(Boolean)")
            case("\"Put them on my calendar\" in a month's last week: the month it opened on stays (the post's day is already in it)",
                 bool(days) and days[0] == "2026-12-28" and days[-1] >= "2027-01-31", (days[:1], days[-1:]))

            c.phone(390, 700)
            c.open("http://127.0.0.1:%d/calendar?view=grid" % s2.port)
            c.wait_for("document.querySelectorAll('#g3 .gt.up').length === 15", 10)
            c.js("window.scrollTo(0, document.querySelector('#g3').getBoundingClientRect().top + scrollY - 60)")
            time.sleep(0.3)
            before = {k: v["date"] for k, v in iv.queue_of(e2).items()}
            y0 = c.js("window.scrollY")
            r = c.js("(function(){ var t = document.querySelectorAll('#g3 .gt.up')[4].getBoundingClientRect(); return [t.left + t.width / 2, t.top + t.height / 2]; })()")
            c._touch("touchStart", [r])
            for i in range(1, 13):
                c._touch("touchMove", [[r[0], r[1] - 15 * i]])
            lifted = c.count(".gt.lift")
            c._touch("touchEnd", [])
            time.sleep(0.6)
            y1 = c.js("window.scrollY")
            case("a quick swipe up over Your grid's tiles scrolls the page: nothing is lifted, every post keeps its day",
                 y1 > y0 + 60 and lifted == 0 and {k: v["date"] for k, v in iv.queue_of(e2).items()} == before, (y0, y1, lifted))
            r = c.js("(function(){ var t = document.querySelectorAll('#g3 .gt.up'); var v = Array.from(t).filter(function(x){ var b = x.getBoundingClientRect(); return b.top > 5 && b.bottom < innerHeight - 5; });"
                     " return v.slice(0, 2).map(function(x){ var b = x.getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height / 2]; }); })()")
            c._touch("touchStart", [r[0]])
            time.sleep(0.5)
            for i in range(1, 13):
                c._touch("touchMove", [[r[0][0] + (r[1][0] - r[0][0]) * i / 12.0, r[0][1] + (r[1][1] - r[0][1]) * i / 12.0]])
            c._touch("touchEnd", [])
            case("a tile held and then moved is dragged", soon(lambda: {k: v["date"] for k, v in iv.queue_of(e2).items()} != before, 8))
            case("no error on the page", not c.page_errors(), c.page_errors())
    finally:
        s.stop()
        s2.stop()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=9620)
    ap.add_argument("--work")
    ap.add_argument("--chrome", action="store_true", help="also the pages in a hidden Chrome")
    a = ap.parse_args()
    if a.port <= 8850:
        print("Use a port above 8850 (8790 to 8799 are the real ones).")
        return 2
    made = not a.work
    work = Path(a.work) if a.work else Path(tempfile.mkdtemp(prefix="v39-dates-"))
    work.mkdir(parents=True, exist_ok=True)
    os.environ.update(STUDIO_HOME=str(work / "nobody"), STUDIO_NO_WINDOWS_FOR_TESTS="1", STUDIO_TODAY=iv.TODAY)
    jobs = [(check_reminders_follow, (work, a.port)), (check_reminder_stays, (work,)), (check_one_reminder, (work, a.port + 40)), (check_reminder_away, (work,)), (check_days_kept, (work,)), (check_put, (work,)),
            (check_drag, (work,)), (check_photo, (work,)), (check_counts, (work,)), (check_grid_sheet, (work, a.port + 20)), (check_pick, (work,))]
    if a.chrome:
        jobs.append((check_chrome, (work, a.port + 30)))
    try:
        for fn, args in jobs:
            try:
                fn(*args)
            except Exception as x:  # noqa: BLE001
                import traceback
                traceback.print_exc()
                case(fn.__name__ + " ran to its end", False, "%s: %s" % (x.__class__.__name__, x))
    finally:
        if made:
            shutil.rmtree(work, ignore_errors=True)
    bad = [n for n, ok in iv.RESULTS if not ok]
    print("\n%d of %d passed." % (len(iv.RESULTS) - len(bad), len(iv.RESULTS)) + (" FAILED: %d" % len(bad) if bad else ""), flush=True)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
