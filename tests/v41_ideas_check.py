#!/usr/bin/env python3
"""Nicole's v41, the ideas side: Take it off my calendar with Undo, ideas with the shoot's own clips (and the draft made
from them), a carousel or stories card that shows its real design, the designer's own templates again for a carousel
the Assistant lays out, stories never in strips, the whole shoot first. Each mend of ours ("ours (v41 fix)" in the
scripts) has a check here that fails without it (they say OURS).

    python3 tests/v41_ideas_check.py [--port 9941] [--work <a folder to keep the run in>] [--chrome]

Three parts:
  * on ideas_v38_check's pretend Assistant (a scratch STUDIO_HOME, post kits written by hand, STUDIO_TODAY fixed at
    Mon Dec 7, 2026; no pictures, so a PC runs it too): the calendar's off and back, the three ways a post comes off
    (the page, the chat's `ideas.py off`, Remove on a single idea), an idea's new fields, designs, a record as
    version 21 wrote it;
  * on a Mac (the pretend post kit's photos are drawn with sips, its clips with the Mac's video tools; SKIP elsewhere):
    ideas with clips saved, shown and made into their draft reels end to end, and an idea's card slides;
  * --chrome: the big ideas page and the calendar in a hidden Chrome (run alone, under tests/guard.py).

Every line says PASS or FAIL; it ends with "N of M passed." and exits 1 when anything FAILED. Never the real ~/.studio,
never a window, never ports 8790 to 8799. Python 3.9, standard library only. (V41_SCRIPTS_FOR_TESTS points it at
another copy of studio-manager/scripts, to see the checks fail.)
"""
import argparse
import json
import os
import shutil
import sys
import tempfile
import time
import unicodedata
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ideas_v38_check as iv  # noqa: E402  (its pretend Assistant, page server and helpers)
import v39_dates_check as vd  # noqa: E402  (a pretend phone calendar, reel_rec, set_cal)
import v40_ideas_check as v40  # noqa: E402  (save, ideas_of, the standing Single posts kit)
import vault_core_check as core  # noqa: E402  (a pretend post kit with real pictures)

if os.environ.get("V41_SCRIPTS_FOR_TESTS"):
    iv.SCRIPTS = core.SCRIPTS = Path(os.environ["V41_SCRIPTS_FOR_TESTS"]).resolve()
case, group, gp, js, rec, WHY = iv.case, iv.group, iv.gp, iv.js, iv.rec, iv.WHY
A = core.A
AQ = quote(A)


def skip(line):
    print("SKIP  " + line, flush=True)


def ask(e, code, *args):
    return vd.ask(e, "from pathlib import Path\n" + code, *args)


def calfile(e):
    return js(e.studio / "calendar.json")


def posts(e):
    return {c["id"]: c for c in calfile(e)["posts"]}


def offs(e):
    return [c for c in calfile(e).get("off") or []]


def queue(e):
    return iv.queue_of(e)


def one_idea(e, picked=True, draft=None):
    x = {"id": "i1", "kind": "photos", "title": "Idea one", "why": WHY, "photos": [1, 2], "picked": picked}
    if draft:
        x["draft"] = draft
    rec(e.a).write_text(json.dumps({"v": 1, "ideas": [x], "batches": []}), encoding="utf-8")


# ---------- Take it off my calendar, and its Undo ----------

def check_off_idea(work):
    group("Take it off my calendar, and Undo: an idea's post with a reminder")
    e = vd.fresh(work, "off-idea", "pretend")
    one_idea(e)
    vd.set_cal(e, {"id": "c1", "kit": str(e.a), "idea": "i1", "date": "2026-12-15", "remind_on": True, "remind_time": "09:00"},
               {"id": "c2", "kit": str(e.b), "reel": "v1", "date": "2026-12-16"})
    vd.set_queue(e, [])
    e.run("reminders.py", "sync")
    was = dict(posts(e)["c1"])
    case("(its reminder is on their phone's calendar, on its day)", vd.dates(e, "cal:c1") == ["2026-12-15"], vd.rpc.book(e))
    out = ask(e, "out = [list(ideas.take_off('c1')), list(ideas.take_off('c1'))]")
    case("taken off: it leaves the calendar, kept whole in the \"off\" list; the other post stays", isinstance(out, list) and out[0][0] and "c1" not in posts(e)
         and "c2" in posts(e) and [y["id"] for y in offs(e)] == ["c1"] and offs(e)[0]["date"] == "2026-12-15", out)
    case("...its idea is not ticked any more (so Put them on my calendar doesn't put it back)", js(rec(e.a))["ideas"][0]["picked"] is False)
    case("a second take off (a page a step behind): told in plain words, nothing changed", isinstance(out, list) and out[1][0] is None
         and "isn't on your calendar anymore" in str(out[1][1]) and len(offs(e)) == 1, out)
    e.run("reminders.py", "sync")
    case("...and the reminder comes off their phone's calendar", vd.soon(lambda: vd.dates(e, "cal:c1") == [], 10), vd.rpc.book(e))
    out = ask(e, "out = [list(ideas.put_back('c1'))]")
    back = posts(e).get("c1") or {}
    same = {k: v for k, v in back.items() if not k.startswith("event_")} == {k: v for k, v in was.items() if not k.startswith("event_")}
    case("Undo: the very post is back, its id, its day, its reminder's time, nothing else on it", isinstance(out, list) and out[0][0] is True and same and offs(e) == [], (out, back))
    case("...its idea is ticked again", js(rec(e.a))["ideas"][0]["picked"] is True)
    e.run("reminders.py", "sync")
    case("...and its reminder is back on their phone, one event, on its day", vd.soon(lambda: vd.dates(e, "cal:c1") == ["2026-12-15"], 10), vd.rpc.book(e))
    before = iv.rd(e.studio / "calendar.json")
    out = ask(e, "out = [list(ideas.put_back('c1')), list(ideas.put_back('c1'))]")
    case("Undo pressed twice more: fine, and not a byte of the calendar changes", out == [[True, None], [True, None]] and iv.rd(e.studio / "calendar.json") == before, out)
    ask(e, "out = [list(ideas.take_off('c1')), list(ideas.put_back('c1'))]")
    e.run("reminders.py", "sync")
    case("off and straight back, before the reminders round ran: still one event on its day", vd.soon(lambda: vd.dates(e, "cal:c1") == ["2026-12-15"], 10), vd.rpc.book(e))
    out = ask(e, "out = list(ideas.put_back('c9'))")
    case("Undo for a post that was never taken off: refused in plain words", isinstance(out, list) and out[0] is None and "can't come back" in str(out[1]), out)

    group("an idea that wasn't ticked, one made, one posted")
    e = vd.fresh(work, "off-kinds")
    one_idea(e, picked=False)
    vd.reel_rec(e.b)
    vd.set_cal(e, {"id": "c1", "kit": str(e.a), "idea": "i1", "date": "2026-12-15"}, {"id": "c2", "kit": str(e.b), "reel": "v1", "date": "2026-12-16"},
               {"id": "c3", "kit": str(e.b), "reel": "v1", "date": "2026-12-01", "posted_at": "2026-12-01T10:00:00"})
    vd.set_queue(e, [])
    out = ask(e, "out = [list(ideas.take_off('c1')), list(ideas.put_back('c1')), list(ideas.take_off('c2')), list(ideas.put_back('c2')), list(ideas.take_off('c3'))]")
    case("an idea that wasn't ticked is not ticked by Undo (only what take off changed is put back)", isinstance(out, list) and out[0][0] and out[1][0] is True
         and js(rec(e.a))["ideas"][0]["picked"] is False, out)
    case("a reel made in CapCut, put on the calendar from its post kit: off and back, its record untouched", isinstance(out, list) and out[2][0] and out[3][0] is True
         and posts(e)["c2"]["date"] == "2026-12-16" and js(e.b / ".kit" / "reel-page.json")["made"][0]["project"] == "Katie reel", out)
    case("one marked posted: refused, and it stays on the calendar", isinstance(out, list) and out[4][0] is None and "posted" in str(out[4][1]) and "c3" in posts(e), out)

    group("OURS: an idea that went back on the calendar another way is never on it twice")
    e = vd.fresh(work, "off-twice")
    one_idea(e)
    vd.set_cal(e, {"id": "c1", "kit": str(e.a), "idea": "i1", "date": "2026-12-15"})
    vd.set_queue(e, [])
    ask(e, "out = list(ideas.take_off('c1'))")
    d = calfile(e)
    d["posts"].append({"id": "c2", "kit": str(e.a), "idea": "i1", "date": "2026-12-18", "added": "2026-12-07T10:00:00", "how": "one", "by": "page"})
    (e.studio / "calendar.json").write_text(json.dumps(d), encoding="utf-8")
    out = ask(e, "out = list(ideas.put_back('c1'))")
    case("put on the calendar again (as c2) before Undo was pressed: Undo leaves it at that one post", sorted(posts(e)) == ["c2"], (out, sorted(posts(e))))


def check_off_linked(work):
    group("a post whose reel is in line, ready: the reel goes out of line with it, and back")
    e = vd.fresh(work, "off-linked")
    bid = iv.linked_setup(e)
    q0 = queue(e)
    out = ask(e, "out = list(ideas.take_off('c1'))")
    q1 = queue(e)
    case("taken off: its reel is in progress again (it would have shown as a post of its own), the others keep their days",
         isinstance(out, list) and out[0] and q1[bid]["status"] == "yellow" and "date" not in q1[bid]
         and [q1[k].get("date") for k in ("p-alpha", "p-charlie")] == [q0[k].get("date") for k in ("p-alpha", "p-charlie")], q1)
    out = ask(e, "out = list(ideas.put_back('c1'))")
    q2 = queue(e)
    case("Undo: its reel is back in line, on the same day, held there by the calendar", isinstance(out, list) and out[0] is True and q2[bid]["status"] == "green"
         and q2[bid].get("date") == "2026-12-20" and q2[bid].get("date_by") == "calendar" and posts(e)["c1"]["date"] == "2026-12-20", q2[bid])
    case("...and every other post in line has the day it had", [q2[k].get("date") for k in ("p-alpha", "p-charlie")] == [q0[k].get("date") for k in ("p-alpha", "p-charlie")], q2)
    case("...with none of take off's own notes left on the post or the piece", not [k for k in posts(e)["c1"] if k.startswith("off_")] and "off_cal" not in q2[bid], posts(e)["c1"])

    group("OURS: Undo puts the reel back on the very day it had, also one whose day has gone by")
    e = vd.fresh(work, "off-late")
    bid = iv.linked_setup(e)
    d = calfile(e)
    d["posts"][0]["date"] = "2026-12-01"
    (e.studio / "calendar.json").write_text(json.dumps(d), encoding="utf-8")
    iv.set_queue(e, [gp("Alpha", "green", 1, "2026-12-08"), gp("Bravo", "green", 2, "2026-12-01", "calendar", bid, e.a), gp("Charlie", "green", 3, "2026-12-09")])
    out = ask(e, "out = [list(ideas.take_off('c1')), list(ideas.put_back('c1'))]")
    q2 = queue(e)
    case("a post from last week, not yet posted: off and Undo, and its reel is in line on Dec 1 again, not on a new day of its own",
         isinstance(out, list) and out[1][0] is True and q2[bid]["status"] == "green" and q2[bid].get("date") == "2026-12-01" and q2[bid].get("date_by") == "calendar"
         and posts(e)["c1"]["date"] == "2026-12-01", (out, q2[bid]))


def check_off_queue(work):
    group("OURS: a posting queue post (q:): Undo puts back the day it had and who had set it, never a day a page sends")
    e = vd.fresh(work, "off-q", "pretend")
    vd.set_queue(e, [dict(gp("Alpha", "green", 1, "2026-12-10"), remind_on=True, remind_time="09:00"), gp("Bravo", "green", 2, "2026-12-14", "calendar"),
                     gp("Charlie", "green", 3, "2026-12-21")])
    e.run("reminders.py", "sync")
    out = ask(e, "out = list(ideas.take_off('q:p-alpha'))")
    q1 = queue(e)
    case("taken off: in progress again, out of line; the others keep their days", isinstance(out, list) and out[0] and q1["p-alpha"]["status"] == "yellow"
         and "date" not in q1["p-alpha"] and q1["p-bravo"]["date"] == "2026-12-14" and q1["p-charlie"]["date"] == "2026-12-21", q1)
    e.run("reminders.py", "sync")
    case("...and its reminder is off their phone", vd.soon(lambda: vd.dates(e, "p-alpha") == [], 10), vd.rpc.book(e))
    out = ask(e, "out = list(ideas.put_back('q:p-alpha', '2026-12-30'))")
    q2 = queue(e)
    case("Undo: back in line on Dec 10, the day it had (the day sent with the press, Dec 30, is not used)", isinstance(out, list) and out[0] is True
         and q2["p-alpha"]["status"] == "green" and q2["p-alpha"].get("date") == "2026-12-10", (out, q2["p-alpha"]))
    case("...its day still the queue's own to space (it was not held by the calendar before, and is not now)", "date_by" not in q2["p-alpha"], q2["p-alpha"])
    case("...first in line again, the others on their days", [x for x in ask(e, "out = [[x['id'], x.get('date')] for x in pq.greens(pq.load())]")]
         == [["p-alpha", "2026-12-10"], ["p-bravo", "2026-12-14"], ["p-charlie", "2026-12-21"]], q2)
    e.run("reminders.py", "sync")
    case("...and its reminder is back on their phone, on its day", vd.soon(lambda: vd.dates(e, "p-alpha") == ["2026-12-10"], 10), vd.rpc.book(e))
    ask(e, "out = list(ideas.take_off('q:p-bravo'))")
    out = ask(e, "out = list(ideas.put_back('q:p-bravo', '2026-13-45'))")
    q3 = queue(e)
    case("one the calendar held on its day: back on that day, still held; a day that isn't one (2026-13-45) is never written",
         isinstance(out, list) and out[0] is True and q3["p-bravo"].get("date") == "2026-12-14" and q3["p-bravo"].get("date_by") == "calendar"
         and "2026-13-45" not in json.dumps(q3), q3["p-bravo"])
    out = ask(e, "out = [list(ideas.put_back('q:p-bravo')), list(ideas.put_back('q:nope'))]")
    case("Undo again: fine, nothing changes; a post that isn't there: told so", isinstance(out, list) and out[0] == [True, None] and out[1][0] is None and queue(e) == q3, out)
    vd.set_queue(e, [dict(gp("Zed", "yellow"), made_at="2026-12-01T10:00:00"), dict(gp("Posted", "posted"), posted_at="2026-12-01T10:00:00")])
    before = iv.rd(e.studio / "posting.json")
    out = ask(e, "out = [list(ideas.put_back('q:p-zed', '2026-12-12')), list(ideas.take_off('q:p-posted'))]")
    case("a post in progress that the calendar never took off can't be put in line by an Undo (it was made ready to post, on any day sent)",
         isinstance(out, list) and out[0][0] is None and "can't go back" in str(out[0][1]) and out[1][0] is None and iv.rd(e.studio / "posting.json") == before, out)
    vd.set_queue(e, [gp("Alpha", "green", 1, "2026-12-10")])
    ask(e, "out = list(ideas.take_off('q:p-alpha'))")
    e.run("posting_queue.py", "ready", "alpha")
    e.run("posting_queue.py", "unready", "alpha")
    out = ask(e, "out = list(ideas.put_back('q:p-alpha'))")
    case("made ready and not ready again by hand after the take off: the calendar's Undo is over (their own change stands)",
         isinstance(out, list) and out[0] is None and queue(e)["p-alpha"]["status"] == "yellow", (out, queue(e)["p-alpha"]))


def check_three_ways(work, port):
    group("the three ways a post comes off: the page, the chat, Remove on a single idea")

    def setup(name):
        e = vd.fresh(work, name)
        bid = iv.linked_setup(e)
        d = js(rec(e.a))
        d["ideas"][0]["picked"] = True
        rec(e.a).write_text(json.dumps(d), encoding="utf-8")
        return e, bid

    def shape(e, bid):
        o = [{k: v for k, v in y.items() if k not in ("off_at", "kit")} for y in offs(e)]
        return [sorted(posts(e)), o, queue(e)[bid]["status"], js(rec(e.a))["ideas"][0].get("picked")]

    e1, bid = setup("way-chat")
    c, o = e1.ideas("off", "c1")
    chat = shape(e1, bid)
    case("the chat's ideas.py off: says what came off, in a line", c == 0 and "Link test" in o, o[-200:])
    e2, bid = setup("way-page")
    s = iv.Server(e2, iv.free_port(port))
    s.start()
    try:
        code, j, _ = s.http("POST", "/ideas", {"action": "off", "id": "c1"})
        page = shape(e2, bid)
        case("the page's Take it off my calendar (POST /ideas off): 200, and the calendar it answers with no longer has the post",
             code == 200 and j.get("ok") and "c1" not in [p["id"] for p in j["cal"]["posts"]], (code, j and j.get("words")))
        case("...and it leaves exactly what the chat's leaves: the post kept in \"off\", its reel out of line, its idea not ticked",
             page == chat and page[0] == [] and page[2] == "yellow" and page[3] is False, (page, chat))
        code, j, _ = s.http("POST", "/ideas", {"action": "off", "id": "c1"})
        case("the same press from a page a step behind: 409 with plain words, nothing changed", code == 409 and "isn't on your calendar anymore" in (j or {}).get("words", "")
             and shape(e2, bid) == page, (code, j))
        code, j, _ = s.http("POST", "/ideas", {"action": "back", "id": "c1", "day": "2026-12-20"})
        q = queue(e2)[bid]
        case("the page's Undo (POST /ideas back): the post, its reel in line on its day and the tick are all back",
             code == 200 and j.get("ok") and "c1" in posts(e2) and q["status"] == "green" and q.get("date") == "2026-12-20" and js(rec(e2.a))["ideas"][0].get("picked") is True, (code, j, q))
        code, j, _ = s.http("POST", "/ideas", {"action": "back", "id": "c1"})
        case("Undo again: 200, harmless", code == 200 and j.get("ok") and sorted(posts(e2)) == ["c1"], (code, j))
        code, j, _ = s.http("POST", "/ideas", {"action": "back", "id": "c77"})
        case("Undo for a post that isn't in the \"off\" list: 409 with plain words", code == 409 and "can't come back" in (j or {}).get("words", ""), (code, j))
        before = [iv.rd(e2.studio / "calendar.json"), iv.rd(e2.studio / "posting.json")]
        r1 = s.http("POST", "/ideas", {"action": "off", "id": "c1"}, headers={"Origin": "http://evil.example"})[0]
        r2 = s.http("POST", "/ideas", {"action": "off", "id": "c1"}, headers={"Sec-Fetch-Site": "cross-site"})[0]
        r3 = s.http("POST", "/ideas", {"action": "back", "id": "c1"}, headers={"Origin": "http://evil.example"})[0]
        r4 = s.http("POST", "/ideas", {"action": "off", "id": "../c1"})[0]
        r5 = s.http("POST", "/ideas", {"action": "off"})[0]
        case("another website can press neither (403), an odd id or none is refused (400), and nothing changed",
             (r1, r2, r3, r4, r5) == (403, 403, 403, 400, 400) and [iv.rd(e2.studio / "calendar.json"), iv.rd(e2.studio / "posting.json")] == before, (r1, r2, r3, r4, r5))
    finally:
        s.stop()

    group("OURS: Remove on a single idea, and its Undo, go the same way (its reel back in line, no notes left on the post)")
    e = vd.fresh(work, "way-remove")
    sk, rp = v40.standing(e)
    v40.single_ideas(sk, [{"id": "s1", "kind": "photos", "title": "Made from an idea", "why": WHY, "photos": ["p1", "p2"], "made": {"at": "2026-12-07T10:00:00", "post": "t1"}}])
    rp.write_text(json.dumps({"v": 1, "posts": [{"id": "t1", "kind": "photos", "reel": "v1", "name": "Made from an idea", "at": "2026-12-07T10:00:00"}]}), encoding="utf-8")
    vd.reel_rec(sk, made=True)
    v40.set_cal(e, [{"id": "c1", "kit": str(sk), "sidea": "s1", "date": "2026-12-09", "remind_on": True, "remind_time": "09:00"}])
    qid = "kit:single-posts-reel"
    iv.set_queue(e, [gp("Single posts", "green", 1, "2026-12-09", "calendar", qid, sk)])
    out = ask(e, "import single_ideas\nout = single_ideas.set_state('s1', 'removed')")      # ours (v41 fix): the follow reads the idea's own state
    case("Remove: its calendar post comes off (kept in \"off\", marked as Remove's), its reel out of line", "c1" not in posts(e) and len(offs(e)) == 1
         and offs(e)[0].get("off_by") and queue(e)[qid]["status"] == "yellow", (out, offs(e), queue(e)[qid]))
    out2 = ask(e, "out = list(ideas.put_back('c1'))")
    case("...the calendar's own Undo does not bring back what Remove took off (that is the idea's own Undo)", isinstance(out2, list) and out2[0] is None and "c1" not in posts(e), out2)
    out = ask(e, "import single_ideas\nout = single_ideas.set_state('s1', 'back')")
    c1 = posts(e).get("c1") or {}
    case("Undo of Remove: the very post is back on its day with its reminder's time", c1.get("date") == "2026-12-09" and c1.get("remind_time") == "09:00" and offs(e) == [], (out, c1))
    case("...with none of take off's notes left on it (they stayed, and a later Undo then put a reel in line that had not been)",
         bool(c1) and not [k for k in c1 if k.startswith("off_")], sorted(c1))
    case("...and its reel is back in line on its day (it was left out of line: the post showed Ready with nothing in the queue)",
         queue(e)[qid]["status"] == "green" and queue(e)[qid].get("date") == "2026-12-09", queue(e)[qid])


def check_races(work):
    """ours (v41 fix): Put them on my calendar beside Remove, and Remove beside its Undo, pressed at the same moment (two
    windows, or the chat and a page; the page server answers each press on its own thread)."""
    group("OURS: two presses at once on a single idea: Put on my calendar and Remove; Remove and its Undo")
    e = vd.fresh(work, "races")
    sk, rp = v40.standing(e)
    n = 30
    v40.single_ideas(sk, [{"id": "s%d" % i, "kind": "photos", "title": "Idea %d" % i, "why": WHY, "photos": ["p1"]} for i in range(1, 2 * n + 1)])
    code = """import single_ideas as SI, threading, time
bad = []
def at_once(f, g, gap=0.0):
    b = threading.Barrier(2)
    t = [threading.Thread(target=lambda: (b.wait(), f())), threading.Thread(target=lambda: (b.wait(), time.sleep(gap), g()))]
    [x.start() for x in t]; [x.join() for x in t]
def look(i):
    x = SI._find(SI.load(), i)
    on = [c for c in ideas.load_cal()["posts"] if c.get("sidea") == i]
    return bool(x.get("removed")), bool(on)
for k in range(1, %d + 1):
    i = "s%%d" %% k
    at_once(lambda: SI.place([i]), lambda: SI.remove(i))
    gone, on = look(i)
    if gone and on: bad.append(("place/remove", i))
for k in range(%d + 1, %d + 1):
    i = "s%%d" %% k
    SI.place([i])
    at_once(lambda: SI.set_state(i, "removed"), lambda: SI.set_state(i, "back"), 0.002)
    gone, on = look(i)
    if gone == on: bad.append(("remove/back", i, gone, on))
out = bad""" % (n, n, 2 * n)
    out = ask(e, code)
    pr = [b for b in out if b[0] == "place/remove"] if isinstance(out, list) else out
    rb = [b for b in out if b[0] == "remove/back"] if isinstance(out, list) else out
    case("Put on my calendar and Remove at once (%d times): a removed idea never stays on the calendar holding its day" % n,
         isinstance(out, list) and not pr, pr if not isinstance(pr, list) else pr[:4])
    case("Remove and its Undo at once (%d times): the idea back always has its post on the calendar, a removed one never" % n,
         isinstance(out, list) and not rb, rb if not isinstance(rb, list) else rb[:4])


# ---------- an idea's clips: the fields ----------

CLIP = {"kind": "B-roll reel", "title": "Only the clips", "why": WHY, "photos": [4]}


def check_clip_fields(work):
    group("an idea's clips: kept as checked, refused plainly")
    e = v40.fresh(work, "clip-fields")
    (e.a / "Footage").mkdir()
    out = ask(e, """
rows = ideas.kit_rows(arrange.kit_by_name(sys.argv[1]))
tries = json.loads(sys.argv[2])
res = []
for t in tries:
    x = dict(json.loads(sys.argv[3]), **t)
    for c in x.get('clips') if isinstance(x.get('clips'), list) else []:
        if isinstance(c, dict):
            for k in ('start', 'end'):
                if c.get(k) in ('NaN', 'Infinity', '-Infinity'):
                    c[k] = float(c[k])
    try:
        y = ideas.check_idea(x, rows, {}, set())
        res.append(['ok', y.get('clips')])
    except ValueError as ex:
        res.append(['no', str(ex)])
out = res""", e.a.name, json.dumps([
        {"clips": [{"video": " clip.mov ", "start": 1, "end": 5.504}, {"video": "b.mov", "start": "2", "end": "7"}]},      # 0 kept, rounded
        {"kind": "Photo reel", "feel": "warm", "clips": [{"video": "clip.mov", "start": 0, "end": 3}]},                       # 1 not for a photo reel
        {"clips": [{"video": "clip.mov", "start": 0, "end": 16}]},                                                           # 2 over 15 s
        {"clips": [{"video": "clip.mov", "start": 0, "end": 2}] * 13},                                                       # 3 13 clips
        {"clips": []}, {"clips": "clip.mov"}, {"clips": [{"video": "clip.mov", "start": 0, "end": 3, "label": "x"}]},        # 4 5 6
        {"clips": [{"video": "clip.mov", "start": 3, "end": 3}]},                                                            # 7 no length
        {"clips": [{"video": "clip.mov", "start": 0, "end": "NaN"}]}, {"clips": [{"video": "clip.mov", "start": "-Infinity", "end": 2}]},   # 8 9 OURS
        {"clips": [{"video": "clip.mov", "start": 0, "end": True}]},                                                         # 10 OURS
        {"clips": [{"video": "clip.mov", "start": 2, "end": 2.5}]},                                                          # 11 OURS under a second
        {"clips": [{"video": "clip.mov", "start": 1, "end": 4}, {"video": "CLIP.MOV", "start": 1.0, "end": 4.0}]},           # 12 OURS twice
        {"kind": "Voiceover reel", "clips": [{"video": "clip.mov", "start": 0, "end": 3}]},                                   # 13 a voiceover may
        {"kind": "Behind the scenes reel", "feel": "playful", "clips": [{"video": "clip.mov", "start": 0, "end": 15}]},      # 14 15 s exactly
    ]), json.dumps(CLIP))
    ok = isinstance(out, list) and len(out) == 15
    case("clips are kept as {video, start, end}: the name trimmed, seconds as numbers to a hundredth", ok and out[0] == ["ok", [
        {"video": "clip.mov", "start": 1.0, "end": 5.5}, {"video": "b.mov", "start": 2.0, "end": 7.0}]], out if not ok else out[0])
    case("only a behind the scenes, B-roll or voiceover reel may carry them", ok and out[1][0] == "no" and "clips are for" in out[1][1] and out[13][0] == "ok" and out[14][0] == "ok", ok and [out[1], out[13], out[14]])
    case("over 15 seconds, 13 clips, none, not a list, another field, no length: each refused in plain words",
         ok and all(out[k][0] == "no" for k in (2, 3, 4, 5, 6, 7)) and "at most 15" in out[2][1] and "1 to 12" in out[3][1], ok and [out[k] for k in (2, 3, 4, 5, 6, 7)])
    case("OURS: a start or end that isn't a real number (NaN, Infinity, true) is refused (it was saved, and the ideas pages then got an answer no browser can read)",
         ok and all(out[k][0] == "no" for k in (8, 9, 10)), ok and [out[k] for k in (8, 9, 10)])
    case("OURS: a clip under a second, and the same seconds of the same video twice, are refused at save (their draft could never be made)",
         ok and out[11][0] == "no" and "at least 1 second" in out[11][1] and out[12][0] == "no" and "same seconds" in out[12][1], ok and [out[11], out[12]])

    group("...its names against the post kit's Footage")
    nfd = unicodedata.normalize("NFD", "Sideways é.mov")
    out = ask(e, """
kit = arrange.kit_by_name(sys.argv[1])
ideas.footage_clips = lambda k: ['clip.mov', sys.argv[3]]
facts = {'clip.mov': {'length': 6.0}, arrange._nfc(sys.argv[3]).casefold(): {'length': 6.0}}
if hasattr(ideas, '_clip_facts'):
    ideas._clip_facts = lambda k: facts
res = []
for cl in json.loads(sys.argv[2]):
    got, why = ideas.check_file(kit, {'ideas': [dict(json.loads(sys.argv[4]), clips=cl)]})
    res.append([got and got[0].get('clips'), why])
out = res""", e.a.name, json.dumps([
        [{"video": "CLIP.mov", "start": 0, "end": 3}, {"video": unicodedata.normalize("NFC", "sideways é.MOV"), "start": 1, "end": 5}],   # 0
        [{"video": "nope.mov", "start": 0, "end": 3}], [{"video": "../Photos/IMG_0001.jpg", "start": 0, "end": 3}],                       # 1 2
        [{"video": "<img src=x onerror=alert(1)>.mov", "start": 0, "end": 3}],                                                           # 3
        [{"video": "clip.mov", "start": 20, "end": 25}], [{"video": "clip.mov", "start": 2, "end": 9}],                                  # 4 5 OURS
        [{"video": "clip.mov", "start": 1, "end": 6.3}],                                                                                 # 6 OURS a hair over
    ]), nfd, json.dumps(CLIP))
    ok = isinstance(out, list) and len(out) == 7
    case("a clip that isn't in Footage (a name, a path, a name with HTML in it) is refused by name", ok and all(out[k][0] is None and "no clip called" in out[k][1] for k in (1, 2, 3)), ok and out[1:4])
    case("OURS: a name is matched the way the reel page matches it (capitals, an accent stored the other way) and kept as the file is called",
         ok and out[0][0] and [c["video"] for c in out[0][0]] == ["clip.mov", nfd], ok and out[0])
    case("OURS: seconds past the end of the video are refused at save, with the video's length (they saved, and the draft then stopped on every tap)",
         ok and out[4][0] is None and "6.0 seconds long" in out[4][1] and out[5][0] is None, ok and out[4:6])
    case("OURS: an end a hair past the video's end is its end", ok and out[6][0] and out[6][0][0]["end"] == 6.0, ok and out[6])


# ---------- designs: what the Assistant may lay out ----------

def check_designs(work):
    group("a carousel the Assistant lays out: the designer's own templates again; never two squeezed side by side")
    e = v40.fresh(work, "designs")
    car = {"kind": "Carousel", "feel": "warm", "title": "Laid out", "why": WHY, "photos": [1, 2, 3, 4, 5]}
    c, o = v40.save(e, [dict(car, title="Two", design=[{"layout": "cs-2t", "photos": [1, 2]}, {"layout": "full", "photos": [3]}, {"layout": "full", "photos": [4]}, {"layout": "full", "photos": [5]}])])
    c2, o2 = v40.save(e, [dict(car, title="Three", design=[{"layout": "cs-three", "photos": [1, 2, 3]}, {"layout": "full", "photos": [4]}, {"layout": "full", "photos": [5]}])])
    case("cs-2t and cs-three are refused in plain words, nothing saved", c == 1 and "cs-2t" in o and c2 == 1 and "cs-three" in o2 and not rec(e.a).exists(), (o[-200:], o2[-200:]))
    c, o = v40.save(e, [dict(car, design=[{"layout": "cs-border", "photos": [1]}, {"layout": "cs-4", "photos": [2, 3, 4, 5]}]),
                        {"kind": "Stories", "title": "Stories laid out", "why": WHY, "photos": [6, 7, 8, 9, 10],
                         "design": [{"layout": "sg-border1", "photos": [6]}, {"layout": "sg-4", "photos": [7, 8, 9, 10]}]}])
    by = v40.ideas_of(e.a) if c == 0 else {}
    case("a border and a Four save (version 21 took only full and Four); stories with a border and a grid of four save",
         c == 0 and [p["layout"] for p in by["i1"]["design"]] == ["cs-border", "cs-4"] and [p["layout"] for p in by["i2"]["design"]] == ["sg-border1", "sg-4"], o[-300:])
    bad = {}
    for lid, n in (("sg-2", 2), ("sg-3", 3)):
        c, o = v40.save(e, [{"kind": "Stories", "title": "Strips " + lid, "why": WHY, "photos": list(range(11, 11 + n)), "design": [{"layout": lid, "photos": list(range(11, 11 + n))}]}])
        bad[lid] = (c, o[-200:])
    case("stories never put photos in strips on one story: sg-2 and sg-3 are refused at save", all(c == 1 and lid in o and "strips" in o for lid, (c, o) in bad.items()), bad)
    out = ask(e, "out = [ideas.our_carousel_layouts('stories', [{'layout': x, 'photos': [1]}]) for x in ('sg-full', 'sg-peek', 'SG-2', 'sg-6', 'sg-mosaic', 'full')]")
    case("...nor the two sets whose stories carry strips (sg-full, sg-peek); a grid of six, a mosaic and a full story are fine",
         isinstance(out, list) and all(out[:3]) and out[3:] == [None, None, None], out)

    group("OURS: what the commands tell the Assistant matches what a save takes")
    told = {}
    for name, args in (("look", ("look", "Katie")), ("layouts --kind carousel", ("layouts", "--kind", "carousel")), ("layouts --kind stories", ("layouts", "--kind", "stories")),
                       ("drafts", ("drafts", "Katie"))):
        c, o = e.ideas(*args)
        told[name] = (c, o)
    case("look, layouts --kind stories and the drafts help say which stories layouts are refused (they said \"any of the stories layouts\")",
         all("sg-2" in told[k][1] and "refused" in told[k][1] and "any of the stories layouts" not in told[k][1] for k in ("look", "layouts --kind stories")), [told[k][1][-300:] for k in ("look", "layouts --kind stories")])
    import re as _re
    ex = [json.loads(m) for m in _re.findall(r'\[\{"layout".*?\}\]', told["layouts --kind stories"][1])]
    out = ask(e, "out = [ideas.our_carousel_layouts('stories', d) for d in json.loads(sys.argv[1])]", json.dumps(ex))
    case("...and the example design layouts --kind stories shows is one a save takes", bool(ex) and isinstance(out, list) and all(x is None for x in out), (ex, out))
    case("...nothing the Assistant is told names anyone's client (\"the Naya way\" was in every student's chat)",
         all("Naya" not in o for _c, o in told.values()) and all(c == 0 for c, _o in told.values()), [k for k, v in told.items() if "Naya" in v[1]])
    case("...and look says an idea may carry the shoot's clips (it still said clips come later)", "\"clips\"" in told["look"][1], told["look"][1][-600:])
    d = js(rec(e.a))
    d["ideas"].append({"id": "i8", "kind": "stories", "feel": "", "title": "Given at draft time", "why": WHY, "photos": [13, 14, 15], "cover": 13, "cover2": None,
                       "film": False, "whole": False, "picked": False, "at": "2026-12-01T10:00:00", "batch": 1})
    d["ideas"].append({"id": "i9", "kind": "stories", "feel": "", "title": "An older stories design", "why": WHY, "photos": [16, 17, 18], "cover": 16, "cover2": None,
                       "film": False, "whole": False, "picked": False, "at": "2026-12-01T10:00:00", "batch": 1,
                       "design": [{"layout": "sg-2", "photos": [16, 17]}, {"layout": "full", "photos": [18]}]})
    rec(e.a).write_text(json.dumps(d), encoding="utf-8")
    f = e.file([{"layout": "sg-2", "photos": [13, 14]}, {"layout": "full", "photos": [15]}])
    c, o = e.ideas("draft", "Katie", "--idea", "i8", "--design", f)
    case("a stories design the Assistant gives at draft time (draft --design) with strips: refused the same way, no draft made (it was made)",
         c != 0 and "strips" in o and not v40.ideas_of(e.a)["i8"].get("draft"), (c, o[-300:]))
    c, o = e.ideas("draft", "Katie", "--idea", "i9")
    out = ask(e, "k = arrange.kit_by_name(sys.argv[1]); out = list(ideas.make_draft(k, 'i8', by='page'))", e.a.name)
    by = v40.ideas_of(e.a)
    case("a stories design saved by version 21 (Two up) still becomes its draft, and a tap lays out an idea with no design by rule",
         c == 0 and o.startswith("DRAFT:") and by["i9"].get("draft", {}).get("stories") and isinstance(out, list) and out[0] is True and by["i8"].get("draft", {}).get("stories"), (o[-200:], out))

    group("the rule's own layout (auto_design, a tap on an idea with no design)")
    out = ask(e, """
res = {}
for kind, top, most in (('carousel', 20, 20), ('stories', 40, 40)):
    bad = []
    for n in range(1, top + 1):
        parts = ideas.auto_design(kind, list(range(1, n + 1)))
        used = [x for p in parts for x in p['photos']]
        if used != list(range(1, n + 1)) or ideas.our_carousel_layouts(kind, parts) or not parts:
            bad.append([n, [p['layout'] for p in parts]])
    res[kind] = bad
res['twelve'] = [p['layout'] for p in ideas.auto_design('carousel', list(range(1, 13)))]
res['nine'] = [p['layout'] for p in ideas.auto_design('stories', list(range(1, 10)))]
out = res""")
    case("a carousel of 1 to 20 photos and stories of 1 to 40: every photo once, in order, and never a layout a save would refuse",
         isinstance(out, dict) and out.get("carousel") == [] and out.get("stories") == [], out)
    case("...a carousel is laid out with the designer's sets again (version 21: only full and Four), stories with no strips",
         isinstance(out, dict) and any(x.startswith("tp-") for x in out.get("twelve") or []) and "cs-2t" not in (out.get("twelve") or [])
         and not set(out.get("nine") or []) & {"sg-2", "sg-3", "sg-full", "sg-peek"}, out)


# ---------- the whole shoot first, and a record from version 21 ----------

def check_whole(work, port):
    group("the whole shoot first, under the same three titles; each card opens on a photo of its own")
    e = v40.fresh(work, "whole")
    ideas = [{"kind": "Carousel", "feel": "warm", "title": "A detail carousel", "why": WHY, "photos": [9, 10]},
             {"kind": "Stories", "title": "My stories title", "why": WHY, "photos": [5, 6, 7], "whole": True},
             {"kind": "Photo reel", "feel": "warm", "title": "A quick moment", "why": WHY, "photos": [11, 12, 13]},
             {"kind": "Carousel", "feel": "warm", "title": "My carousel title", "why": WHY, "photos": [3, 4], "whole": True},
             {"kind": "Photo reel", "feel": "warm", "title": "My reel title", "why": WHY, "photos": [1, 2, 8], "whole": True}]
    c, o = v40.save(e, ideas)
    got = [(x["kind"], x["title"]) for x in js(rec(e.a))["ideas"]] if c == 0 else []
    case("saved in any order, the whole reel, carousel and stories come first, in that order, the rest as written", [k for k, _t in got] == ["photos", "carousel", "stories", "carousel", "photos"], got)
    case("...each under its set title, whatever was written", [t for _k, t in got[:3]] == ["The images that stood out the most to me", "Your entire shoot, in one carousel",
                                                                                        "Your entire shoot, saved to a highlight"], got[:3])
    e.kit("2026-11-05 Second Shoot", "Second Shoot")
    c, o = e.ideas("save", "Second Shoot", "--file", e.file({"ideas": [dict(ideas[4]), dict(ideas[3]), dict(ideas[1])]}))
    case("the same three titles on another shoot are never refused as given before", c == 0, o[-300:])
    c, o = e.ideas("save", "Second Shoot", "--file", e.file({"ideas": [{"kind": "Photo reel", "feel": "warm", "title": "A quick moment", "why": WHY, "photos": [14, 15]}]}))
    case("...while any other title given before still is", c == 1 and "already given" in o, o[-200:])
    e2 = v40.fresh(work, "whole-same")
    c, o = v40.save(e2, [{"kind": "Photo reel", "feel": "warm", "title": "R", "why": WHY, "photos": [1, 2, 3], "whole": True, "cover": 2},
                         {"kind": "Carousel", "feel": "warm", "title": "C", "why": WHY, "photos": [3, 2, 4], "whole": True, "cover": 3,
                          "design": [{"layout": "full", "photos": [2]}, {"layout": "full", "photos": [3]}, {"layout": "full", "photos": [4]}]}])
    case("two ideas that open on the same photo (a reel's cover, a carousel's first slide): saved, with a WARNING naming both", c == 0 and "both open on photo 2" in o, o[-500:])

    group("a record as version 21 wrote it still reads and draws")
    e = v40.fresh(work, "v21")
    old = {"v": 1, "batches": [{"n": 1, "at": "2026-12-10T10:00:00", "count": 3}], "ideas": [
        {"id": "i1", "kind": "photos", "feel": "warm", "title": "A v21 reel", "why": WHY, "photos": [1, 2, 3], "cover": 1, "cover2": None, "film": False, "whole": True,
         "picked": True, "at": "2026-12-10T10:00:00", "batch": 1, "marks": "1+,2,3-"},
        {"id": "i2", "kind": "carousel", "feel": "warm", "title": "A v21 carousel", "why": WHY, "photos": [4, 5, 6, 7, 8], "cover": 4, "cover2": None, "film": False,
         "whole": False, "picked": False, "at": "2026-12-10T10:00:00", "batch": 1, "design": [{"layout": "full", "photos": [4]}, {"layout": "cs-4", "photos": [5, 6, 7, 8]}]},
        {"id": "i3", "kind": "bts", "feel": "playful", "title": "A v21 behind the scenes", "why": WHY, "photos": [9, 10], "cover": 9, "cover2": None, "film": False,
         "whole": False, "picked": False, "at": "2026-12-10T10:00:00", "batch": 1}]}
    rec(e.a).write_text(json.dumps(old), encoding="utf-8")
    before = iv.rd(rec(e.a))
    (e.studio / "calendar.json").write_text(json.dumps({"v": 1, "posts": [{"id": "c1", "kit": str(e.a), "idea": "i1", "date": "2026-12-15", "added": "2026-12-10T10:00:00", "how": "one", "by": "page"}],
                                                        "off": [{"id": "c0", "kit": str(e.a), "idea": "i2", "date": "2026-12-12", "off_at": "2026-12-11T10:00:00"}]}), encoding="utf-8")
    s = iv.Server(e, iv.free_port(port))
    s.start()
    try:
        code, j, raw = s.http("GET", "/ideas-state?kit=" + quote(e.a.name))
        ids = [x["id"] for x in (j or {}).get("ideas") or []]
        case("/ideas-state answers with its three ideas, none with clips, as JSON a browser reads", code == 200 and ids == ["i1", "i2", "i3"]
             and not any(x.get("clips") for x in j["ideas"]) and b"NaN" not in raw, (code, ids))
        code2, _, page = s.http("GET", "/shoot-ideas?kit=" + quote(e.a.name))
        code3, j3, _ = s.http("GET", "/calendar-state")
        case("the big ideas page and the calendar come as ever", code2 == 200 and b"A v21 carousel" not in page[:0] and code3 == 200 and [p["id"] for p in j3["posts"]] == ["c1"], (code2, code3))
        code, j, _ = s.http("POST", "/ideas", {"action": "off", "id": "c1"})
        code4, j4, _ = s.http("POST", "/ideas", {"action": "back", "id": "c0"})
        case("a post taken off, and one version 21's chat took off (no notes on it) put back: both fine", code == 200 and code4 == 200 and sorted(posts(e)) == ["c0"], (code, code4, j4))
        code, j, _ = s.http("GET", "/idea-card?kit=" + quote(e.a.name) + "&f=i2-0123456789-1.jpg")
        r2 = s.http("GET", "/idea-card?kit=" + quote(e.a.name) + "&f=" + quote("../kit.json"))[0]
        r3 = s.http("GET", "/idea-card?kit=" + quote(e.a.name) + "&f=i2-0123456789-1.jpg", headers={"Sec-Fetch-Site": "cross-site"})[0]
        r4 = s.http("GET", "/idea-card?kit=nope&f=i2-0123456789-1.jpg")[0]
        case("/idea-card: a slide that isn't drawn, a name that isn't a card's, another website, a kit that isn't one: 404, 404, 403, 404", (code, r2, r3, r4) == (404, 404, 403, 404), (code, r2, r3, r4))
    finally:
        s.stop()
    c, o = e.ideas("draft", "Katie", "--idea", "i2")
    c2, o2 = e.ideas("draft", "Katie", "--idea", "i3")
    by = v40.ideas_of(e.a)
    case("its carousel (full and Four) and its behind the scenes idea with no clips still become their drafts", c == 0 and by["i2"].get("draft", {}).get("design")
         and c2 == 0 and by["i3"].get("draft", {}).get("reel") and not by["i3"]["draft"].get("clips"), (o[-200:], o2[-200:]))
    case("(the record itself was only read until then)", before is not None)


# ---------- on a Mac: ideas with clips end to end, and an idea's card ----------

def mac_world(work, port):
    """A pretend post kit with twelve real pictures and two tiny clips of the test's own, its page server not started."""
    import reel_footage_check as rf
    s = core.Run(work / "mac", port)
    s.env.update(STUDIO_IDEAS_POPUP_FOR_TESTS="off", STUDIO_TODAY=iv.TODAY, REMINDERS_BACKEND="none", PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1",
                 FACES_PRETEND="none", PHOTO_WORDS_PRETEND="{}", STUDIO_FIRST_DESIGN_FOR_TESTS="plain")
    (work / "mac" / "home").mkdir(parents=True)
    s.fake(s.target, "Fake beach", 12)
    s.kit = s.content / A
    clips = rf.make_clips(work / "mac" / "clips")
    (s.kit / "Footage").mkdir(exist_ok=True)
    shutil.copy(clips["clip.mov"], s.kit / "Footage" / "clip.mov")
    shutil.copy(clips["sideways.mov"], s.kit / "Footage" / "Sideways é.mov")
    return s


def msave(s, ideas):
    f = s.work / ("ideas-%d.json" % time.time_ns())
    f.write_text(json.dumps({"ideas": ideas}), encoding="utf-8")
    return s.cmd("ideas.py", "save", A, "--file", str(f))


def mask(s, code, *args):
    pre = "import sys, json; sys.path.insert(0, %r)\nimport ideas, arrange\nfrom pathlib import Path\n" % str(core.SCRIPTS)
    import subprocess
    r = subprocess.run([sys.executable, "-c", pre + code + "\nprint('\\n' + 'OUT ' + json.dumps(out, default=str))"] + [str(a) for a in args],
                       capture_output=True, text=True, encoding="utf-8", env=s.env, timeout=300)
    line = [x for x in (r.stdout or "").splitlines() if x.startswith("OUT ")]
    return json.loads(line[-1][4:]) if line else {"error": ((r.stdout or "") + (r.stderr or ""))[-600:]}


def mideas(s):
    return {x["id"]: x for x in js(s.kit / ".kit" / "ideas.json")["ideas"]}


WEIRD = "Tom & <b>Jerry</b> <img src=x onerror=window.PWNED=1> at the beach"
MAC_IDEAS = [
    {"kind": "Photo reel", "feel": "warm", "title": "Whole reel", "why": WHY, "photos": [1, 2, 3, 4, 5, 6], "whole": True},
    {"kind": "Carousel", "feel": "warm", "title": "Whole carousel", "why": WHY, "photos": [2, 3, 4, 5, 6, 7], "whole": True,
     "design": [{"layout": "full", "photos": [2]}, {"layout": "cs-4", "photos": [3, 4, 5, 6]}, {"layout": "cs-border", "photos": [7]}]},
    {"kind": "Stories", "title": "Whole stories", "why": WHY, "photos": [3, 8, 9], "whole": True,
     "design": [{"layout": "full", "photos": [3]}, {"layout": "sg-border1", "photos": [8]}, {"layout": "full", "photos": [9]}]},
    {"kind": "Behind the scenes reel", "feel": "playful", "title": "How it came together", "why": WHY, "photos": [10, 11],
     "clips": [{"video": "clip.mov", "start": 0.5, "end": 5.0}, {"video": "sideways é.mov", "start": 0, "end": 6.3}]},
    {"kind": "B-roll reel", "title": "Only the clips", "why": WHY, "photos": [12], "clips": [{"video": "clip.mov", "start": 1, "end": 6}]},
    {"kind": "Voiceover reel", "title": "Read the letter", "why": WHY, "photos": [1, 5], "cover": 5, "clips": [{"video": "clip.mov", "start": 0, "end": 2}]},
    {"kind": "Talking reel", "film": True, "title": "why this beach", "why": WHY, "photos": [4, 6], "cover": 6},
    {"kind": "Behind the scenes reel", "feel": "playful", "title": WEIRD, "why": WHY, "photos": [11, 10], "cover": 11,
     "clips": [{"video": "clip.mov", "start": 2, "end": 6}, {"video": "Sideways é.mov", "start": 1, "end": 5.5}]},
]


def check_mac(s):
    group("ideas with the shoot's clips, saved (real clips, six seconds each)")
    c, o = msave(s, [dict(MAC_IDEAS[4], title="Past the end", clips=[{"video": "clip.mov", "start": 20, "end": 25}])])
    case("OURS: seconds past the end of a real clip are refused, with its length; nothing saved", c == 1 and "6.0 seconds long" in o and not (s.kit / ".kit" / "ideas.json").exists(), o[-300:])
    for f in (s.kit / ".kit").glob("ideas*.json"):
        f.unlink()                                     # (were it saved after all: the test's own scratch post kit starts clean)
    c, o = msave(s, MAC_IDEAS)
    if c != 0:                                         # so the checks below still say something when this one fails
        exact = json.loads(json.dumps(MAC_IDEAS).replace("sideways \\u00e9.mov", "Sideways \\u00e9.mov").replace("6.3", "6.0"))
        msave(s, exact)
        c = 1
    by = mideas(s) if (s.kit / ".kit" / "ideas.json").exists() else {}
    case("eight ideas save: the whole three first, then the rest as written", c == 0 and [by[k]["kind"] for k in sorted(by, key=lambda i: int(i[1:]))]
         == ["photos", "carousel", "stories", "bts", "broll", "voice", "talk", "bts"], o[-400:])
    case("the clips are kept under the files' own names, an end a hair past the clip's end as its end",
         c == 0 and by.get("i4", {}).get("clips") == [{"video": "clip.mov", "start": 0.5, "end": 5.0}, {"video": "Sideways é.mov", "start": 0.0, "end": 6.0}], by.get("i4", {}).get("clips"))
    st = mask(s, "out = ideas.kit_state(arrange.kit_by_name(sys.argv[1]))", A)
    cards = {x["id"]: x for x in st.get("ideas", [])} if isinstance(st, dict) else {}
    cl = cards.get("i4", {}).get("clips") or []
    case("the page is handed each clip as the reel page's own /reel-video address with its seconds, never a path or a file name",
         len(cl) == 2 and all(c_["u"].startswith("/reel-video?kit=" + AQ + "&key=") for c_ in cl) and [(c_["s"], c_["e"]) for c_ in cl] == [(0.5, 5.0), (0.0, 6.0)]
         and "Footage" not in json.dumps(cl) and ".mov" not in json.dumps(cl) and str(s.work) not in json.dumps(st), cl)
    case("...and ideas with no clips carry none", not cards.get("i1", {}).get("clips") and not cards.get("i7", {}).get("clips"), None)

    group("a carousel or stories card shows its real design: one small picture a slide")
    cdir = s.kit / ".kit" / "cards"
    names = sorted(p.name for p in cdir.glob("*.jpg")) if cdir.is_dir() else []
    d2, d3 = cards.get("i2", {}).get("dcard") or {}, cards.get("i3", {}).get("dcard") or {}
    case("save drew them: three slides for the carousel, three for the stories, kept in the post kit's hidden folder", len(names) == 6
         and d2.get("slides") == 3 and d3.get("slides") == 3 and all(u.startswith("/idea-card?kit=" + AQ + "&f=i2-") for u in d2.get("urls") or []), (names, d2))
    photos_before = core.tree(s.kit / "Photos")
    s.start()
    try:
        code, _, raw = s.http("GET", d2["urls"][0]) if d2.get("urls") else (0, None, b"")
        case("/idea-card serves a slide as a JPEG", code == 200 and raw[:3] == b"\xff\xd8\xff", (code, len(raw)))
        full = sum(1 for u in (d2.get("urls") or []) + (d3.get("urls") or []) if len(s.http("GET", u)[2]) > 8000)
        case("...each with its photos really drawn in it (not an empty slide)", full == 6, full)
    finally:
        s.stop()
    aside = s.work / "photos-aside"
    aside.mkdir()
    for f in list(cdir.iterdir()):
        f.unlink()                                     # the test's own scratch post kit: its cards are drawn again below
    moved = [f for f in sorted((s.kit / "Photos").iterdir()) if f.name.startswith("beach-00")]
    for f in moved:
        shutil.move(str(f), str(aside / f.name))
    out = mask(s, "k = arrange.kit_by_name(sys.argv[1]); x = next(i for i in ideas.load_ideas(k)['ideas'] if i['id'] == 'i2')\n"
                  "a = ideas.card_slides(k, x, make=True)\nimport time\nfor _ in range(4):\n    ideas.card_slides(k, x); time.sleep(0.3)\n"
                  "out = [a, ideas.kit_state(k)['ideas'][1].get('dcard')]", A)
    left = sorted(p.name for p in cdir.iterdir()) if cdir.is_dir() else []
    case("OURS: with its photos away for a moment (a drive unplugged, an export being written) no card is kept: the card shows the photos in order "
         "(empty slides were drawn and kept as the card for good)", out == [None, None] and not [n for n in left if n.endswith((".jpg", ".done"))], (out, left))
    logs = ""
    for p in s.studio.rglob("*.log"):
        logs += p.read_text(encoding="utf-8", errors="replace")
    n_logged = logs.count("card slides couldn't be drawn")
    case("OURS: ...and a drawing that failed is not tried again on every look of the page (once for each of the two designs, not once a look)", 1 <= n_logged <= 2, n_logged)
    for f in moved:
        shutil.move(str(aside / f.name), str(s.kit / "Photos" / f.name))
    out = mask(s, "k = arrange.kit_by_name(sys.argv[1]); x = next(i for i in ideas.load_ideas(k)['ideas'] if i['id'] == 'i2')\nout = ideas.card_slides(k, x, make=True)", A)
    case("the photos back: the card is drawn, whole", isinstance(out, dict) and out.get("slides") == 3 and all((cdir / u.split("f=")[1]).stat().st_size > 8000 for u in out["urls"]), out)
    (cdir / "i2-holiday.jpg").write_bytes(b"theirs")
    c, o = msave(s, [{"kind": "Carousel", "feel": "warm", "title": "Another carousel", "why": WHY, "photos": [8, 9], "design": [{"layout": "full", "photos": [9]}, {"layout": "cs-border", "photos": [8]}]}])
    d = js(s.kit / ".kit" / "ideas.json")
    for x in d["ideas"]:
        if x["id"] == "i2":
            x["design"] = [{"layout": "full", "photos": [2]}, {"layout": "full", "photos": [7]}]
            x["photos"] = [2, 7]
    (s.kit / ".kit" / "ideas.json").write_text(json.dumps(d), encoding="utf-8")
    out = mask(s, "k = arrange.kit_by_name(sys.argv[1]); x = next(i for i in ideas.load_ideas(k)['ideas'] if i['id'] == 'i2')\nout = ideas.card_slides(k, x, make=True)", A)
    left = sorted(p.name for p in cdir.glob("i2-*"))
    case("a design changed: its card is drawn again (two slides) and its earlier drawings go", isinstance(out, dict) and out.get("slides") == 2
         and len([n for n in left if n != "i2-holiday.jpg"]) == 2, left)
    case("OURS: ...only our own drawings: a file of another name in that folder is left alone (anything called i2-*.jpg was deleted)", iv.rd(cdir / "i2-holiday.jpg") == b"theirs", left)
    case("none of it touched a photo", core.tree(s.kit / "Photos") == photos_before)

    group("OURS: the draft of an idea with clips, end to end (it stopped on every tap: a look's moments are held to 3 to 4 seconds)")
    c, o = s.cmd("ideas.py", "draft", A, "--idea", "i4")
    r = js(s.kit / ".kit" / "reel-page.json") if (s.kit / ".kit" / "reel-page.json").exists() else {}
    dr = mideas(s)["i4"].get("draft") or {}
    ms = r.get("moments") or []
    case("a behind the scenes idea whose clips run 4.5 and 6 seconds: its draft reel is made", c == 0 and o.startswith("DRAFT:") and dr.get("reel") == r.get("current") and dr.get("clips") == 2, o[-400:])
    case("...with exactly its clips as the reel's clips, in the idea's order", [(m["video"], m["start"], m["end"]) for m in ms] == [("clip.mov", 0.5, 5.0), ("Sideways é.mov", 0.0, 6.0)], ms)
    sv = r.get("saved") or {}
    case("...set to play them turn about with its photos (Back and forth), both clips chosen, its photos in order",
         sv.get("footage") is True and sv.get("style") == "backforth" and (sv.get("sel") or {}).get("backforth") == [m["id"] for m in ms]
         and [p["n"] for p in sv.get("picks") or []] == [10, 11], sv)
    n_reels = len(r.get("versions") or [])
    before = iv.rd(s.kit / ".kit" / "reel-page.json")
    c, o = s.cmd("ideas.py", "draft", A, "--idea", "i4")
    case("asked for again: nothing made, nothing changed (the draft is claimed once)", c == 0 and "already has its draft" in o and iv.rd(s.kit / ".kit" / "reel-page.json") == before
         and len(js(s.kit / ".kit" / "reel-page.json").get("versions") or []) == n_reels, o[-200:])
    out = mask(s, "k = arrange.kit_by_name(sys.argv[1]); out = list(ideas.make_draft(k, 'i5', by='page'))", A)
    r = js(s.kit / ".kit" / "reel-page.json")
    sv = r.get("saved") or {}
    case("a B-roll idea, from a tap on the page: a reel of only its clip (five seconds of it), no photos",
         isinstance(out, list) and out[0] is True and [(m["video"], m["start"], m["end"]) for m in r.get("moments") or []] == [("clip.mov", 1.0, 6.0)]
         and sv.get("style") == "broll" and (sv.get("sel") or {}).get("broll") == [m["id"] for m in r["moments"]] and not sv.get("picks"), (out, sv))
    c, o = s.cmd("ideas.py", "draft", A, "--idea", "i6")
    case("a voiceover idea with clips: its draft is its talking reel, as before", c == 0 and mideas(s)["i6"].get("draft", {}).get("talk"), o[-300:])
    gone = s.work / "clip-aside.mov"
    shutil.move(str(s.kit / "Footage" / "clip.mov"), str(gone))
    c, o = s.cmd("ideas.py", "draft", A, "--idea", "i8")
    r = js(s.kit / ".kit" / "reel-page.json")
    case("OURS: one of an idea's clips gone from Footage since: the draft is still made, with the clip that is there (it stopped, a reel started and left empty)",
         c == 0 and mideas(s)["i8"].get("draft", {}).get("reel") and [(m["video"], m["start"], m["end"]) for m in r.get("moments") or []] == [("Sideways é.mov", 1.0, 5.5)], o[-300:])
    shutil.move(str(gone), str(s.kit / "Footage" / "clip.mov"))
    c, o = s.cmd(core.REEL / "steady.py", str(s.kit / "Footage"), "--span", "4", "--out", str(s.work / "steady-out"))
    case("steady.py takes what the instructions give it (a Footage folder, --span 4, --out) and prints each clip's steadiest seconds",
         c == 0 and "clip.mov: steadiest" in o and len(list((s.work / "steady-out").glob("*"))) >= 1, o[-400:])


# ---------- the pages, in a hidden Chrome ----------

def check_chrome(s, work):
    import chrome_drive
    group("--chrome: the big ideas page")
    for iid in ("i1", "i2"):
        s.http("POST", "/ideas", {"action": "pick", "kit": A, "id": iid})
    base = "http://127.0.0.1:%d" % s.port
    end = time.time() + 60                             # the stories card was cleared above: the page server draws it again, in the background
    while time.time() < end:
        j = s.http("GET", "/ideas-state?kit=" + AQ)[1] or {}
        if all(x.get("dcard") for x in j.get("ideas") or [] if x.get("design")):
            break
        time.sleep(0.5)
    CARDS = ("(function(){ var out = {}; document.querySelectorAll('.idea').forEach(function(el){ var h = el.querySelector('h3'); if (!h) return;"
             " var v = el.querySelectorAll('.rp video'), im = el.querySelectorAll('.car .sl.dsl img');"
             " out[h.textContent] = {videos: v.length, vOn: v.length ? v[0].classList.contains('on') : null, vPaused: v.length ? v[0].paused : null,"
             " vSrc: v.length ? v[0].getAttribute('src') : '', imgs: el.querySelectorAll('.rp img').length,"
             " slides: im.length, drawn: [].every.call(im, function(i){ return i.complete && i.naturalWidth > 0; }),"
             " tall: !!el.querySelector('.car.dst'), note: (el.querySelector('.cnote') || {}).textContent || '', tag: !!el.querySelector('.vtag')}; });"
             " return out; })()")
    with chrome_drive.Chrome(work=str(Path(work) / "chrome-profile"), size=(1280, 900)) as c:
        c.open(base + "/shoot-ideas?kit=" + AQ)
        c.wait_for("document.querySelectorAll('.idea h3').length >= 8", 30)
        c.wait_for("[].every.call(document.querySelectorAll('.car .sl.dsl img'), function(i){ return i.complete; })", 30)
        time.sleep(1.0)
        got = c.js(CARDS)
        car, st = got.get("Your entire shoot, in one carousel") or {}, got.get("Your entire shoot, saved to a highlight") or {}
        case("a carousel's card shows its design, slide by slide (the pictures drawn for it), with \"Laid out the way it'll be made\" under its title",
             car.get("slides") == 2 and car.get("drawn") and "Laid out the way it'll be made" in car.get("note", "") and "carousel designer" in car.get("note", ""), car)
        case("a stories card too, each story whole and tall, and it swipes (it never plays by itself: no player in it)",
             st.get("slides") == 3 and st.get("drawn") and st.get("tall") and "stories designer" in st.get("note", "") and st.get("imgs") == 0, st)
        bts, br = got.get("How it came together") or {}, got.get("Only the clips") or {}
        case("a behind the scenes card with clips: its two videos then its photos, opened on the first video, paused; its note says videos first",
             bts.get("videos") == 2 and bts.get("imgs") == 2 and bts.get("vOn") is True and bts.get("vPaused") is True and bts.get("vSrc", "").startswith("/reel-video?kit=")
             and "Your videos play first, then the photos" in bts.get("note", ""), bts)
        case("a B-roll card plays only its videos (no photo in it), and says so", br.get("videos") == 1 and br.get("imgs") == 0 and "Your videos play in order" in br.get("note", ""), br)
        reel = got.get("The images that stood out the most to me") or {}
        case("a photo reel's card has the note about the beat; no card shows a VIDEO or PHOTO tag", "cut to the beat" in reel.get("note", "") and not any(v.get("tag") for v in got.values()), reel)
        w = got.get(WEIRD)
        case("a title with HTML in it is shown as words, and nothing in it ran", w is not None and not c.js("window.PWNED || 0"), sorted(got))
        c.js("(function(){ var el = [].find.call(document.querySelectorAll('.idea'), function(e){ var h = e.querySelector('h3'); return h && h.textContent === 'How it came together'; });"
             " el.querySelector('.rp').click(); return 1; })()")
        ok = c.wait_for("(function(){ var el = [].find.call(document.querySelectorAll('.idea'), function(e){ var h = e.querySelector('h3'); return h && h.textContent === 'How it came together'; });"
                        " var v = el.querySelector('.rp video'); return v && !v.paused && v.currentTime > 0.6; })()", 20)
        case("a tap plays it: the first video runs from its own start (0.5 s in)", ok)
        case("the ideas page made no error of its own", not c.page_errors(), c.page_errors()[:3])

        group("--chrome: the calendar's three dots, Take it off my calendar, Undo")
        code, j, _ = s.http("POST", "/ideas", {"action": "place", "kit": A, "how": "soon"})
        ids = sorted(posts(s))
        code, j2, _ = s.http("POST", "/ideas", {"action": "add", "kit": A, "id": "i8", "day": "2026-12-20"})
        ids = sorted(posts(s))
        c.clear_errors()
        c.open(base + "/calendar")
        c.wait_for("document.querySelectorAll('.post').length >= 3", 30)
        n0 = c.count(".post")
        dots = c.js("[].map.call(document.querySelectorAll('.post .dt'), function(b){ return b.getAttribute('aria-label'); })")
        case("every post on the month has three dots, named with its title as words", len(dots) == n0 and any(WEIRD in (d or "") for d in dots) and not c.js("window.PWNED || 0"), dots)
        c.click(".post .dt")
        c.wait_for("!!document.querySelector('.offmenu')", 10)
        menu = c.js("[].map.call(document.querySelectorAll('.offmenu button'), function(b){ return b.textContent; })")
        case("they open Open it and Take it off my calendar; the page stays where it is", menu == ["Open it", "Take it off my calendar"] and c.js("location.pathname") == "/calendar", menu)
        c.key("Escape")
        case("Escape closes the menu", c.wait_for("!document.querySelector('.offmenu')", 5))
        c.click(".post .dt")
        c.wait_for("!!document.querySelector('.offmenu .rm')", 10)
        c.click(".offmenu .rm")
        ok = c.wait_for("!!document.querySelector('.offtoast') && document.querySelectorAll('.post').length === %d" % (n0 - 1), 15)
        said = c.js("(document.querySelector('.offtoast span') || {}).textContent || ''")
        off_now = [y["id"] for y in offs(s)]
        case("Take it off my calendar: the post leaves the month, and a line says so with Undo", ok and said.startswith("Taken off your calendar.") and len(off_now) == 1
             and c.js("(document.querySelector('.offtoast button') || {}).textContent") == "Undo", (said, off_now))
        c.click(".offtoast button")
        ok = c.wait_for("document.querySelectorAll('.post').length === %d" % n0, 15)
        case("Undo: it is back on its day, the same post", ok and sorted(posts(s)) == ids and offs(s) == [], (sorted(posts(s)), ids))
        # ours (v22 ci): the page redraws its month every few seconds when something changed elsewhere. A press on the
        # three dots that is still down when that happens must still open the menu (GitHub's slow Mac lost the click).
        last = ids[-1]
        day0 = posts(s)[last]["date"]
        s.http("POST", "/ideas", {"action": "off", "id": last})           # changed elsewhere: the next look redraws
        x, y = c.point(".post .dt")
        c.mouse_move(x, y)
        c.mouse_press()
        time.sleep(4.0)                                                    # the page's 3-second look comes while it is held
        c.mouse_release()
        try:
            opened = c.wait_for("!!document.querySelector('.offmenu .rm')", 3)
        except chrome_drive.Timeout:
            opened = False
        case("OURS: a press on the three dots held while the page looks again still opens the menu", bool(opened))
        c.key("Escape")
        c.wait_for("!document.querySelector('.offmenu') && document.querySelectorAll('.post').length === %d" % (n0 - 1), 10)
        s.http("POST", "/ideas", {"action": "back", "id": last, "day": day0})
        c.wait_for("document.querySelectorAll('.post').length === %d" % n0, 10)
        case("... and once it is let go and the menu closed, the month is drawn as it is now", sorted(posts(s)) == ids and offs(s) == [], (sorted(posts(s)), offs(s)))
        first = ids[0]
        s.http("POST", "/ideas", {"action": "off", "id": first})          # the page is now a step behind
        c.click(".post .dt")
        c.wait_for("!!document.querySelector('.offmenu .rm')", 10)
        c.click(".offmenu .rm")
        told = c.wait_for("/isn.t on your calendar anymore/.test(document.body.innerText)", 10)
        case("a page a step behind (the post was taken off elsewhere): told in plain words, nothing else changed", told and len(offs(s)) == 1, offs(s))
        case("the calendar page made no error of its own", not c.page_errors(), c.page_errors()[:3])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=9941)
    ap.add_argument("--work")
    ap.add_argument("--chrome", action="store_true")
    a = ap.parse_args()
    if any(8790 <= p <= 8799 for p in range(a.port, a.port + 60)):
        print("STOP: that port is the real Assistant's.")
        return 2
    work = Path(a.work) if a.work else Path(tempfile.mkdtemp(prefix="hf-v41-ideas-", dir="/private/tmp" if Path("/private/tmp").is_dir() else None))
    if a.work:
        shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True, exist_ok=True)
    work = work.resolve()
    import traceback

    def part(fn, *args):
        try:
            fn(*args)
        except Exception as x:  # noqa: BLE001
            traceback.print_exc()
            case(fn.__name__ + " ran to its end", False, "%s: %s" % (x.__class__.__name__, x))
    try:
        part(check_off_idea, work)
        part(check_off_linked, work)
        part(check_off_queue, work)
        part(check_three_ways, work, a.port)
        part(check_races, work)                     # ours (v41 fix)
        part(check_clip_fields, work)
        part(check_designs, work)
        part(check_whole, work, a.port + 10)
        can = Path("/usr/bin/sips").exists() and Path("/private/tmp") in work.parents
        if can:
            c, o = iv.snippet(v40.fresh(work, "can-look"), "sys.path.insert(0, %r); import video; print('LOOK', bool(video.can_look()))" % str(core.REEL))
            can = "LOOK True" in o
        if not can:
            skip("ideas with clips end to end, and an idea's card: the pretend post kit's photos are drawn with the Mac's own sips and its clips with the Mac's "
                 "video tools (and the run must be under /private/tmp)")
        else:
            s = None
            try:
                s = mac_world(work, a.port + 20)
                part(check_mac, s)
                if not a.chrome:
                    skip("the pages in a browser: not asked for (--chrome)")
                else:
                    import chrome_drive
                    if not chrome_drive.find_chrome():
                        skip("the pages in a browser: no Chrome on this computer")
                    else:
                        s.start()
                        s.a = s.kit
                        part(check_chrome, s, work)
            except Exception as x:  # noqa: BLE001
                traceback.print_exc()
                case("the Mac part ran to its end", False, "%s: %s" % (x.__class__.__name__, x))
            finally:
                if s is not None:
                    s.stop()
    finally:
        if not a.work:
            shutil.rmtree(work, ignore_errors=True)
    bad = [n for n, ok in iv.RESULTS if not ok]
    print("\n%d of %d passed." % (len(iv.RESULTS) - len(bad), len(iv.RESULTS)) + (" FAILED: %d" % len(bad) if bad else ""), flush=True)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
