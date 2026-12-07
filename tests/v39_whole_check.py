#!/usr/bin/env python3
"""The whole v39 build read through once more (Dec 7, 2026): what was found and mended, each with a check that fails
without its mend.

    python3 tests/v39_whole_check.py [--work <a folder to keep the run in>]

On ideas_v38_check's pretend Assistant (a scratch STUDIO_HOME, post kits written by hand, STUDIO_TODAY fixed at Mon
Dec 7, 2026). No page server, no browser, no port, no pictures to draw: a PC runs it too.
  * a drive that isn't plugged in is said on the calendar, on home and in the chat, never "nothing on your calendar";
  * a reel on the calendar opens its own page, never the "which kind of reel" question;
  * a shoot's second carousel can go on the calendar after its first, and an idea's carousel goes on once;
  * a post can be taken off the calendar (the chat), its phone reminder with it;
  * a post started for a day this week starts on that day, stories too; two kinds of single post never share a name;
    "Did you post...?" names each single post;
  * a reel made again in CapCut stays ready on its day; "I posted the beach reel" never marks a reel nobody made;
  * ideas for a single post with no library yet; "make drafts" with nothing on the calendar; a change to the layouts;
  * the reel's timing: a part of the song that is too short for the photos goes back to the top of it; Calm and Build
    keep their own lengths in a soft opening; a talking clip's end dragged exactly to its limit stays there.

Every line says PASS or FAIL; it ends with "N of M passed." and exits 1 when anything FAILED. Never the real ~/.studio,
never a real calendar, never a window. Python 3.9, standard library only. (V39_SCRIPTS_FOR_TESTS points it at another
copy of the scripts, to see the checks fail.)
"""
import argparse
import array
import json
import math
import os
import random
import shutil
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ideas_v38_check as iv  # noqa: E402  (its pretend Assistant and helpers)
import posting_reminders_page_check as rpc  # noqa: E402  (the pretend phone calendar's helpers)

if os.environ.get("V39_SCRIPTS_FOR_TESTS"):
    iv.SCRIPTS = Path(os.environ["V39_SCRIPTS_FOR_TESTS"]).resolve()
sys.path.insert(0, str(iv.SCRIPTS))
import this_computer  # noqa: E402
case, group, gp, snippet = iv.case, iv.group, iv.gp, iv.snippet
SKILL = iv.SCRIPTS.parent
REEL_SCRIPTS = SKILL.parent / "assistant-make-a-reel" / "scripts"
REEL = "kit:katie-maternity-reel"
CAR = "kit:katie-maternity-carousel"
K = "from pathlib import Path\nk = Path(sys.argv[1])\n"


def fresh(work, name, backend="none"):
    e = iv.Env(Path(work) / name)
    e.env["REMINDERS_BACKEND"] = backend
    e.env["STUDIO_IDEAS_POPUP_FOR_TESTS"] = "off"
    e.setup()
    if backend == "pretend":
        rpc.cfg(e)
    return e


def ask(e, code, *args):
    """One answer from the scripts: code sets `out`, which comes back as JSON."""
    c, o = snippet(e, "import io, contextlib\nimport ideas, posting_queue as pq, arrange\n" + code + "\nprint('\\n' + 'OUT ' + json.dumps(out))", *args)
    line = [x for x in o.splitlines() if x.startswith("OUT ")]
    return json.loads(line[-1][4:]) if line else {"error": o[-400:]}


def reel_rec(kit, made=True, **more):
    (kit / ".kit" / "reel-page.json").write_text(json.dumps(dict({
        "v": 1, "saved": {"picks": [{"n": n, "h": ""} for n in (1, 2, 3)], "mine": True, "mine_picks": None, "song": None, "vibe": "beat",
                          "footage": False, "style": "first", "ask": "", "feel": "", "sel": {}},
        "made": [{"project": "Katie reel", "picks": "1,2,3", "vibe": "beat", "version": "v1", "when": 1764000000.0}] if made else []}, **more)), encoding="utf-8")


def set_cal(e, *posts):
    (e.studio / "calendar.json").write_text(json.dumps({"v": 1, "posts": [dict({"added": "2026-12-01T10:00:00", "how": "one", "by": "kit"}, **p) for p in posts]}), encoding="utf-8")


def set_queue(e, pieces, **more):
    (e.studio / "posting.json").write_text(json.dumps(dict({"pieces": pieces, "interval": 7.0, "reminded": {}, "remind": {"calendar": "Home", "time": "09:00"}}, **more)), encoding="utf-8")


def cal(e):
    return {c["id"]: c for c in iv.js(e.studio / "calendar.json")["posts"]}


def slides(kit, *designs):
    """This post kit's carousel designs, each with its slides saved: (id, when), the last one the carousel it shows."""
    d, car = kit / ".kit" / "designs", kit / "Carousel"
    (d / "sets").mkdir(parents=True, exist_ok=True)
    car.mkdir(exist_ok=True)
    sets = []
    for did, when in designs:
        (d / (did + ".json")).write_text(json.dumps({"id": did, "name": "Carousel " + did, "state": {"slides": 2, "blocks": [{"n": 1, "x": 0}]}}), encoding="utf-8")
        (d / "sets" / (did + "-x.json")).write_text(json.dumps({"state": "done"}), encoding="utf-8")
        files = ["%s - slide %02d.jpg" % (did, n) for n in (1, 2)]
        for f in files:
            (car / f).write_bytes(b"\xff\xd8\xff\xd9")
        sets.append({"kind": "laid-out", "files": files, "saved": when, "design": did, "token": did, "base": did})
    p = kit / ".kit" / "kit.json"
    rec = json.loads(p.read_text(encoding="utf-8"))
    rec["laid_out"], rec["carousel_set"] = sets, sets[-1]
    p.write_text(json.dumps(rec), encoding="utf-8")


def ideas_rec(kit, *ideas):
    (kit / ".kit" / "ideas.json").write_text(json.dumps({"v": 1, "ideas": [dict({"why": iv.WHY, "photos": [1, 2], "feel": "warm"}, **x) for x in ideas], "batches": []}), encoding="utf-8")


def singles(e, *posts, **reel):
    """The standing Single posts kit with these single posts."""
    k = e.kit("Single posts", "Single posts")
    p = k / ".kit" / "kit.json"
    rec = json.loads(p.read_text(encoding="utf-8"))
    rec.update({"single": True, "singles": True, "source": "single-posts"})
    p.write_text(json.dumps(rec), encoding="utf-8")
    (k / ".kit" / "single-posts.json").write_text(json.dumps({"v": 1, "posts": [dict({"at": "2026-12-01T10:00:00"}, **x) for x in posts]}), encoding="utf-8")
    reel_rec(k, made=False, **reel)
    return k


# ---------- the calendar ----------

def check_away(work):
    group("their drive isn't plugged in")
    e = fresh(work, "away")
    reel_rec(e.a)
    set_queue(e, [])
    set_cal(e, {"id": "c1", "kit": str(e.a), "reel": "v1", "date": "2026-12-15"}, {"id": "c2", "kit": str(e.b), "reel": "v1", "date": "2026-12-16"})
    case("plugged in: nothing is said", ask(e, "out = ideas.calendar_state().get('away')") is None)
    os.rename(e.home, e.work / "unplugged")
    try:
        code, out = e.ideas("calendar")
        case("the chat says the posts are on a drive that isn't plugged in, never \"nothing on the calendar\"", "isn't plugged in" in out and "2 posts" in out and "othing on the calendar" not in out, out)
        code, out = e.run("posting_queue.py", "tank")
        case("...and \"how much content do I have?\" too", "isn't plugged in" in out and "Nothing ready" not in out, out)
        st = ask(e, "import home, ideas_page\nout = [ideas.calendar_state().get('away'), home._calendar_bar(), 'C.away' in ideas_page.CAL_JS]")
        case("...and the calendar page and the home page", isinstance(st, list) and "plugged in" in (st[0] or "") and "plugged in" in st[1] and "Nothing planned yet" not in st[1] and st[2], st)
    finally:
        os.rename(e.work / "unplugged", e.home)
    # one shoot's folder gone, the drive there: not a drive that is out
    shutil.rmtree(e.b)
    case("a shoot that is really gone is never called unplugged", ask(e, "out = [ideas.calendar_state().get('away'), len(ideas.calendar_state()['posts'])]") == [None, 1])


def check_opens(work):
    group("a post on the calendar opens its own page")
    e = fresh(work, "opens")
    reel_rec(e.a)
    set_queue(e, [gp("Beach Mini", "green", 1, "2026-12-11", pid="kit:beach-mini-reel", kit=e.b)])
    reel_rec(e.b)
    set_cal(e, {"id": "c1", "kit": str(e.a), "reel": "v1", "date": "2026-12-15"})
    got = ask(e, K + "out = [ideas.open_post(k, 'c1'), ideas.open_post(Path(sys.argv[2]), 'q:kit:beach-mini-reel')]", e.a, e.b)
    case("a reel: its own kind's page, never the question which kind to make", isinstance(got, list) and all("kind=photos" in (x or "") for x in got), got)


def check_second_carousel(work):
    group("a shoot's second carousel")
    e = fresh(work, "second")
    set_queue(e, [])
    slides(e.a, ("d1", "2026-12-01T10:00:00"), ("d2", "2026-12-06T10:00:00"))
    set_cal(e, {"id": "c1", "kit": str(e.a), "piece": "carousel", "date": "2026-12-02", "posted_at": "2026-12-02T18:00:00"})
    got = ask(e, K + "import kit\nout = [bool(ideas.piece_on_calendar(k, what='carousel')), bool(kit.kit_calendar(k)['carousel'])]", e.a)
    case("the first one was posted: the new slides aren't on the calendar yet, so the pop-up asks and the post kit has its button", got == [False, False], got)
    ask(e, K + "ideas.put_piece(k, piece='carousel', day='2026-12-18')\nout = 1", e.a)
    c = cal(e)
    case("...and Put it on my calendar puts it on, the first one left as it is", sorted(c) == ["c1", "c2"] and c["c2"]["date"] == "2026-12-18" and c["c1"].get("posted_at"), c)
    ask(e, K + "ideas.put_piece(k, piece='carousel', day='2026-12-20')\nout = 1", e.a)
    case("...once", sorted(cal(e)) == ["c1", "c2"], cal(e))
    got = ask(e, K + "import kit\nx = kit.kit_calendar(k)['carousel']\nout = x and x['id']", e.a)
    case("...and the post kit's carousel is that one", got == "c2", got)
    # a third design saved: the second, still to come, stays itself
    slides(e.a, ("d1", "2026-12-01T10:00:00"), ("d2", "2026-12-06T10:00:00"), ("d3", "2026-12-07T10:00:00"))
    got = ask(e, K + "p = {x['id']: x for x in ideas.calendar_state()['posts']}\nout = [p['c2']['title'], p['c2']['stage'], ideas.open_post(k, 'c2')]", e.a)
    case("another carousel saved after it: the post on the calendar is still the one it was put on for", isinstance(got, list) and "d2" in got[0] and got[1] == "ready" and "design=d2" in got[2], got)

    # the first one posted from the old queue weeks ago (anyone upgrading): the new one goes on as itself, never as posted
    e = fresh(work, "oldqueue")
    slides(e.a, ("d1", "2026-11-20T10:00:00"), ("d2", "2026-12-06T10:00:00"))
    set_cal(e)
    set_queue(e, [dict(gp("Katie Maternity", "posted", pid=CAR, kit=e.a), kind="carousel", posted_at="2026-11-25T10:00:00")])
    got = ask(e, K + "import kit\na = kit.kit_calendar(k)['carousel']\nideas.put_piece(k, piece='carousel', day='2026-12-18')\n"
                     "out = [a, [[x['id'], x['date'], x['stage']] for x in ideas.calendar_state()['posts']], kit.kit_calendar(k)['carousel']['id']]", e.a)
    case("the first was posted from the old queue: the post kit's button puts the new one on as Ready, and the old one stays Posted on its own day",
         got == [None, [["q:" + CAR, "2026-11-25", "posted"], ["c1", "2026-12-18", "ready"]], "c1"], got)
    # a queue piece marked posted along with its calendar post, then another carousel saved: still the one post
    ask(e, K + "ideas.set_posted('c1')\nout = 1", e.a)
    slides(e.a, ("d1", "2026-11-20T10:00:00"), ("d2", "2026-12-06T10:00:00"), ("d3", "2026-12-20T10:00:00"))
    got = ask(e, K + "out = [[x['id'], x['stage']] for x in ideas.calendar_state()['posts']]", e.a)
    case("...and marked posted, it stays the one posted post when a third is saved", got == [["q:" + CAR, "posted"], ["c1", "posted"]], got)

    e = fresh(work, "ideacar")
    set_queue(e, [])
    slides(e.a, ("d5", "2026-12-06T10:00:00"))
    ideas_rec(e.a, {"id": "i1", "kind": "carousel", "title": "Ten frames", "picked": True, "draft": {"design": "d5", "at": "2026-12-05T10:00:00", "by": "page"}})
    set_cal(e, {"id": "c1", "kit": str(e.a), "idea": "i1", "date": "2026-12-15"})
    got = ask(e, K + "import kit\na, b = ideas.piece_on_calendar(k, what='carousel'), kit.kit_calendar(k)['carousel']\nideas.put_piece(k, piece='carousel', day='2026-12-18')\n"
                     "out = [a and a['id'], b and b['id'], sorted(c['id'] for c in ideas.load_cal()['posts'])]", e.a)
    case("an idea's carousel, slides saved: it is on the calendar already, and isn't put on a second time", got == ["c1", "c1", ["c1"]], got)


def check_off(work):
    group("take it off my calendar")
    e = fresh(work, "off", "pretend")
    reel_rec(e.a)
    set_queue(e, [dict(gp("Beach Mini", "green", 1, "2026-12-11", pid="kit:beach-mini-reel", kit=e.b))])
    ideas_rec(e.b, {"id": "i1", "kind": "photos", "title": "Light", "picked": True})
    set_cal(e, {"id": "c1", "kit": str(e.a), "reel": "v1", "date": "2026-12-15", "remind_on": True, "remind_time": "09:00"},
            {"id": "c2", "kit": str(e.b), "idea": "i1", "date": "2026-12-16"},
            {"id": "c3", "kit": str(e.c), "reel": "v1", "date": "2026-12-03", "posted_at": "2026-12-03T10:00:00"})
    e.run("reminders.py", "sync")
    case("(its reminder is on their phone)", len(rpc.events(e, "cal:c1")) == 1, rpc.book(e))
    code, out = e.ideas("off", "c1")
    case("it leaves the calendar, and its reel stays in its post kit", code == 0 and "c1" not in cal(e) and (e.a / ".kit" / "reel-page.json").exists(), (code, out[-300:]))
    case("...and its reminder leaves their phone", rpc.until(lambda: not rpc.events(e, "cal:c1"), 15) or (e.run("reminders.py", "sync") and not rpc.events(e, "cal:c1")), rpc.book(e))
    code, out = e.ideas("off", "c2")
    case("an idea's post: off, and no longer ticked (Put them on my calendar doesn't put it back)", code == 0 and "c2" not in cal(e) and iv.js(iv.rec(e.b))["ideas"][0]["picked"] is False, (code, out[-300:]))
    code, out = e.ideas("off", "q:kit:beach-mini-reel")
    case("a post from the queue: off, its reel back in progress", code == 0 and iv.queue_of(e)["kit:beach-mini-reel"]["status"] == "yellow", (code, out[-300:]))
    code, out = e.ideas("off", "c3")
    case("one that was posted is left alone", code == 1 and "c3" in cal(e), (code, out[-300:]))
    ask(e, K + "ideas.put_piece(k, reel='v1', day='2026-12-22')\nout = 1", e.a)
    case("put on again later, it never takes the id of one that came off", "c1" not in cal(e) and len(cal(e)) == 2, cal(e))


def check_days(work):
    group("the day it was started for")
    e = fresh(work, "days")
    reel_rec(e.a)
    set_queue(e, [])
    got = ask(e, K + "ideas._write(ideas.HOME / ideas.DAY_FILE, {'pieces': {k.name + '|reel:v1': '2026-12-09'}})\ns = ideas.day_picker_state(k, reel='v1')\n"
                     "out = [s['pick'], '2026-12-09' in [d['k'] for d in s['days']]]", e.a)
    case("Wednesday of this week: the pop-up shows this week and starts on Wednesday", got == ["2026-12-09", True], got)
    got = ask(e, K + "s = ideas.day_picker_state(k, reel='v2')\nout = s['first']", e.a)
    case("(any other piece starts on the coming Monday)", got == "2026-12-14", got)
    k = singles(e, {"id": "s1", "kind": "stories", "name": "Stories", "design": "d9"})
    got = ask(e, K + "ideas.day_hint('2026-12-16', 'single')\nideas.claim_single(k, {'kind': 'stories', 'design': 'd9'})\nout = ideas.day_picker_state(k, design='d9', stories=True, what='stories')['pick']", k)
    case("a single post's stories start on the day they were started for", got == "2026-12-16", got)


def check_singles(work):
    group("single posts, told apart")
    e = fresh(work, "singles")
    set_queue(e, [])
    k = singles(e, {"id": "s1", "kind": "photos", "name": "Window light", "reel": "v1"}, {"id": "s2", "kind": "photos", "name": "Barefoot", "reel": "v2"},
                versions=[{"id": "v1", "name": "Reel 1"}, {"id": "v2", "name": "Reel 2"}], current="v1")
    set_cal(e, {"id": "c1", "kit": str(k), "reel": "v1", "date": "2026-12-03"}, {"id": "c2", "kit": str(k), "reel": "v2", "date": "2026-12-04"}, {"id": "c3", "kit": str(e.a), "reel": "v1", "date": "2026-12-05"})
    reel_rec(e.a)
    q = ask(e, "out = {a['id']: a['q'] for a in ideas.calendar_state()['ask']}")
    case("\"Did you post...?\" names each single post", "Window light" in q.get("c1", "") and "Barefoot" in q.get("c2", "") and not any("Single’s" in x for x in q.values()), q)
    case("...and a shoot's reel is asked about as ever", q.get("c3") == "Did you post Katie’s reel?", q)

    e = fresh(work, "kinds")
    set_queue(e, [])
    k = singles(e, {"id": "s1", "kind": "talking", "name": "My talk", "talk": "v1"})
    got = ask(e, "out = [[x['title'], x['kindname']] for x in ideas.made_posts() if x['kit'] == 'Single posts' and x.get('reel')]")
    case("a talking single post never lends its name to a reel nobody started (both are numbered v1)", got == [], got)


# ---------- the queue behind it ----------

def check_queue(work):
    group("the queue behind the calendar")
    e = fresh(work, "again")
    reel_rec(e.a)
    set_cal(e)
    set_queue(e, [gp("Katie Maternity", "green", 1, "2026-12-15", pid=REEL, kit=e.a)])
    code, out = e.run("posting_queue.py", "made", REEL, "--where", "Katie reel 2")
    q = iv.queue_of(e)[REEL]
    case("a reel that is ready, made in CapCut again: still ready, on its day", code == 0 and (q["status"], q.get("date"), q.get("where")) == ("green", "2026-12-15", "Katie reel 2"), (out[-200:], q))

    e = fresh(work, "meant")
    reel_rec(e.a, made=True, versions=[{"id": "v1", "name": "Reel 1"}, {"id": "v2", "name": "Light"}], current="v1")
    ideas_rec(e.a, {"id": "i1", "kind": "photos", "title": "Light", "picked": True, "draft": {"reel": "v2", "at": "2026-12-05T10:00:00", "by": "page"}})
    set_cal(e, {"id": "c1", "kit": str(e.a), "idea": "i1", "date": "2026-12-06"})
    set_queue(e, [gp("Katie Maternity", "red", pid=REEL, kit=e.a), dict(gp("Katie Maternity", "red", pid=CAR, kit=e.a), kind="carousel")])
    before = iv.rd(e.studio / "posting.json")
    for cmd in ("posted", "ready"):
        code, out = e.run("posting_queue.py", cmd, "katie maternity reel")
        case("\"%s\" for a reel of the shoot that is on the calendar: never the queue's reel nobody made, and the chat is told which" % cmd,
             code == 1 and "c1" in out and iv.rd(e.studio / "posting.json") == before, (code, out[-300:]))
    code, out = e.run("posting_queue.py", "posted", "katie maternity carousel")
    case("(a kind that isn't on the calendar is marked as ever)", code == 0 and iv.queue_of(e)[CAR]["status"] == "posted", (code, out[-300:]))
    code, out = e.ideas("posted", "c1")
    case("...and the way the chat is told works", code == 0 and cal(e)["c1"].get("posted_at"), (code, out[-300:]))


# ---------- the chat ----------

def check_chat(work):
    group("what they ask in the chat")
    e = fresh(work, "library")
    for n in range(1, 4):
        (e.a / "Photos" / ("IMG_%04d.jpg" % n)).write_bytes(b"\xff\xd8\xff\xd9")
    e.env["PHOTO_WORDS_PRETEND"] = "{}"
    e.env["FACES_PRETEND"] = "{}"
    f = e.file({"asked": "Anything", "ideas": [{"kind": "Photo reel", "title": "Three frames", "why": iv.WHY, "photos": ["%s#%d" % (iv.KIT_A, n) for n in (1, 2, 3)]}]})
    code, out = e.run("single_ideas.py", "save", "--file", f)
    case("ideas for a single post, from someone who never opened Your library: saved", code == 0 and "SAVED" in out, (code, out[-300:]))
    e = fresh(work, "library2")
    code, out = e.run("library_page.py", "shoots")
    case("...and the library's shoots are listed, never \"isn't set up yet\"", code == 0 and "set up" not in out, (code, out[-300:]))

    e = fresh(work, "drafts")
    code, out = e.ideas("drafts", "Katie")
    case("\"make drafts\" with no ideas yet says so", code == 0 and "has no ideas yet" in out, out)
    ideas_rec(e.a, {"id": "i1", "kind": "photos", "title": "Light"}, {"id": "i2", "kind": "carousel", "title": "Ten frames"})
    code, out = e.ideas("drafts", "Katie")
    case("...and with none on the calendar: never \"every one has its draft\"", code == 0 and "on the calendar yet" in out and "has its draft" not in out, out)

    e = fresh(work, "style")
    for fmt, cmd in (("carousel", "fill"), ("stories", "story-fill")):
        code, out = e.run("style_notes.py", "add", "Katie", "--format", fmt, "--words", "Fewer stacked photos, more full ones")
        case("\"here's what I'd change\" about the layouts of their %s: the chat is told how" % fmt, code == 0 and "design.py %s " % cmd in out and "--layouts" in out, out)
    parts = {n: (SKILL / "parts" / (n + ".md")).read_text(encoding="utf-8") for n in ("designer", "stories-designer", "posting-queue", "ideas", "post-kit")}
    case("...and the instructions say so", all("Here's what I'd change" in parts[n] for n in ("designer", "stories-designer")))
    case("the instructions: \"I posted it\" goes by the calendar, a post can come off it, and a new kit puts nothing in the queue",
         "`ideas.py posted <id>`" in parts["posting-queue"] and "`ideas.py off <id>`" in parts["posting-queue"] and "posting_queue.py add --kit" not in parts["post-kit"])
    case("the instructions: drafts asked for with none on the calendar stop there", "none of the ideas are on the calendar yet" in parts["ideas"])


# ---------- the reel ----------

SR = 22050


def song(path, dur, bpm, soft_beats=0, soft=1.0, seed=3, lead=0.15):
    """A song of drum hits and a chord, its first beats softer."""
    n = int(dur * SR)
    a = [0.0] * n
    rnd = random.Random(seed)

    def hit(t, amp, f):
        i0 = int(t * SR)
        for j in range(int(.12 * SR)):
            if 0 <= i0 + j < n:
                a[i0 + j] += amp * math.exp(-j / (.02 * SR)) * (math.sin(2 * math.pi * f * j / SR) + .4 * rnd.uniform(-1, 1))
    t, k = lead, 0
    while t < dur:
        hit(t, (.9 if k % 4 == 0 else .5) * (soft if k < soft_beats else 1.0), 70 if k % 2 == 0 else 180)
        t += 60 / bpm
        k += 1
    s = array.array("h", [int(max(-1, min(1, x)) * 30000) for x in a])
    if sys.byteorder == "big":
        s.byteswap()
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(SR)
        w.writeframes(s.tobytes())
    return path


PLAN = """
import sys, json
sys.path.insert(0, sys.argv[1]); sys.path.append(sys.argv[2])
import reel
out = []
for path, start, n, vibe in json.loads(sys.argv[3]):
    ph = [{"path": "/x/p%03d.jpg" % k, "w": 1000, "h": 1500} for k in range(n)]
    p, f = reel.plan_reel(ph, path, vibe, start, False, None, 0)
    out.append([x["dur"] for x in p] if p else None)
print("OUT " + json.dumps(out))
"""


def plans(work, asks):
    env = dict(os.environ, STUDIO_HOME=str(Path(work) / "reel-studio"), STUDIO_NO_WINDOWS_FOR_TESTS="1", PYTHONDONTWRITEBYTECODE="1")
    r = subprocess.run([sys.executable, "-c", PLAN, str(REEL_SCRIPTS), str(iv.SCRIPTS), json.dumps(asks)], capture_output=True, encoding="utf-8", errors="replace", env=env, timeout=300)
    line = [x for x in r.stdout.splitlines() if x.startswith("OUT ")]
    return json.loads(line[-1][4:]) if line else [None] * len(asks)


def check_reel(work):
    group("the reel's timing")
    d = Path(work) / "songs"
    d.mkdir(parents=True)
    a, b = str(song(d / "a.wav", 28, 118)), str(song(d / "b.wav", 40, 118))
    got = plans(work, [[a, 24, 12, "beat"], [b, 24, 40, "beat"], [b, 10, 12, "beat"]])
    case("Another part of the song, too near its end for the photos: every photo is kept, from the top of the song", [len(x or []) for x in got] == [12, 40, 12], [len(x or []) for x in got])
    soft = [[str(song(d / ("soft%d.wav" % bpm), 45, bpm, soft_beats=8, soft=.3, seed=bpm)), 0.0, 12, v] for bpm in (84, 96, 104) for v in ("calm", "build")]
    got = plans(work, soft)
    plain = plans(work, [[str(song(d / ("plain%d.wav" % bpm), 45, bpm, seed=bpm)), 0.0, 12, v] for bpm in (84, 96, 104) for v in ("calm", "build")])
    bad = [(s[0][-10:], s[3], x and x[0], y and y[0]) for s, x, y in zip(soft, got, plain) if not x or not y or x[0] > y[0] + 0.6 or x[0] > 3.6]
    case("a song whose first two bars are softer: Calm and Build open as long as on any other song, never five seconds on the first photo", not bad, bad)
    src = (iv.SCRIPTS / "reel_page.py").read_text(encoding="utf-8")
    case("another song, or another trim of it, forgets which part of the last one was picked", "PV.startOf !== songKey()" in src and src.count("startNow() != null") == 2)
    code = ("import sys, json\nsys.path.insert(0, sys.argv[1])\nimport talking\n"
            "ws = [{'w': 'One', 'start': 0.3, 'end': 0.7}, {'w': 'two.', 'start': 0.7, 'end': 1.1}]\n"
            "rec = {'words': ws, 'sentences': [[0, 1]], 'info': {'dur': 3.0}}\n"
            "print(json.dumps([talking.pieces(dict(rec, edges=[{'w': 1, 'side': 'b', 't': round(0.7 + 0.05 - k, 9)}]))[0]['to'] for k in (0, 5e-8)]))")
    r = subprocess.run([sys.executable, "-c", code, str(REEL_SCRIPTS)], capture_output=True, encoding="utf-8", timeout=60)
    try:
        got = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        got = r.stderr[-200:]
    case("a talking clip's end dragged exactly to its limit stays there", got == [0.75, 0.75], got)


def main():
    this_computer.utf8_output()
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--work", help="a folder to keep the run in")
    ap.add_argument("--only", help="one part, by the name of its check_ function")
    a = ap.parse_args()
    work = Path(os.path.realpath(a.work)) if a.work else Path(os.path.realpath(tempfile.mkdtemp(prefix="v39-whole-")))
    work.mkdir(parents=True, exist_ok=True)
    os.environ.update(STUDIO_HOME=str(work / "nobody"), STUDIO_NO_WINDOWS_FOR_TESTS="1", STUDIO_TODAY=iv.TODAY)
    try:
        for fn in (check_away, check_opens, check_second_carousel, check_off, check_days, check_singles, check_queue, check_chat, check_reel):
            if a.only and fn.__name__ != "check_" + a.only:
                continue
            try:
                fn(work)
            except Exception as x:  # noqa: BLE001
                import traceback
                traceback.print_exc()
                case(fn.__name__ + " ran to its end", False, "%s: %s" % (x.__class__.__name__, x))
    finally:
        if not a.work:
            shutil.rmtree(work, ignore_errors=True)
    bad = [n for n, ok in iv.RESULTS if not ok]
    print("\n%d of %d passed." % (len(iv.RESULTS) - len(bad), len(iv.RESULTS)) + (" FAILED: %d" % len(bad) if bad else ""), flush=True)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
