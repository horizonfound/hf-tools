#!/usr/bin/env python3
"""Ideas for this shoot, trending right now and the posting calendar (Nicole's v38, ideas.py), checked from the chat's
side and through the page server's routes, on a pretend Assistant.

    python3 tests/ideas_v38_check.py [--port 9480] [--work <a folder to keep the run in>] [--no-server]

On a scratch STUDIO_HOME (posts.py setup, then post kits written by hand: kit.json and a numbered sheet.json of 24
photos; no pictures are drawn, so it needs no sips and no Pillow), with STUDIO_TODAY fixed at Mon Dec 7, 2026:
  * look: the photos, the clips, the ideas already in the kit, every idea given before from other shoots;
  * save --file: a good file saves (ids, batches, ideas-given.json); a film idea's title gets "You could film this: ",
    a talking one too, a voiceover "You could record this: "; one bad line and NOTHING is saved (an unknown kind or
    field, a photo not on the sheet, a caption / hook / hashtag field, a hashtag in the words, a title given before,
    a title twice in the file); the same file twice changes nothing; ideas.prev.json is the version before;
  * pick and unpick (and a trend picked becoming an idea of kind "trend");
  * trends --file: a good file saves; every check refuses with nothing written; trends.prev.json; freshness;
  * the calendar: place --dry-run writes nothing; soon and spread (the trend first, tomorrow; spaced; never two on a
    day; never Christmas Eve, Christmas or New Year's Day; a slow idea on Dec 21, a booking one on Jan 2); calendar.json
    and calendar.prev.json; placing twice changes nothing; move and posted from the chat;
  * an unreadable ideas.json, ideas-given.json or calendar.json is never taken for an empty one;
  * the page server (posting_queue.py serve on a free port above 8850): /ideas-state, /calendar, /calendar-state, and
    POST /ideas through arrange.guard (another Origin, another Host, a cross-site press, a wrong type, an unknown action
    or field refused, nothing written).

Every line says PASS or FAIL; it ends with "N of M passed." and exits 1 when anything FAILED. Never the real ~/.studio,
never a real drive, never a window (STUDIO_NO_WINDOWS_FOR_TESTS). Python 3.9, standard library only.
"""
import argparse
import http.client
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from datetime import date
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPTS = ROOT / "plugins" / "the-engine" / "skills" / "studio-manager" / "scripts"
TODAY = "2026-12-07"            # a Monday
KIT_A = "2026-11-01 Katie Maternity"
KIT_B = "2026-11-02 Beach Mini"
KIT_C = "2026-11-03 Hannah Garden"      # its ideas.json can't be read
KIT_D = "2026-11-04 Lex Film"           # its ideas.json is JSON, but not an ideas record
PHOTOS = 24

RESULTS = []


def case(name, ok, detail=None):
    RESULTS.append((name, bool(ok)))
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok or detail is None else "   (" + str(detail)[:400] + ")"), flush=True)
    return bool(ok)


def group(name):
    print("\n== " + name, flush=True)


WHY = "The light through the nursery window does the work here, and it is the one people stop scrolling for."

GOOD = {"ideas": [
    {"kind": "Photo reel", "feel": "light and bouncy", "title": "The whole Katie story, start to finish", "why": WHY,
     "photos": list(range(1, 13)), "whole": True},
    {"kind": "Carousel", "feel": "warm", "title": "Ten frames from the nursery", "why": WHY, "photos": [2, 3, 4, 5], "whole": True},
    {"kind": "Stories", "title": "From the first look to the last hug", "why": WHY, "photos": [5, 6, 7], "whole": True},
    {"kind": "Talking reel", "title": "What sparked doing something this different?", "why": WHY, "photos": [8, 9]},
    {"kind": "Voiceover reel", "title": "Read them the letter you wrote", "why": WHY, "photos": [10]},
    {"kind": "Behind the scenes reel", "feel": "playful", "title": "The quiet minute before the shoot", "why": WHY,
     "photos": [11, 12], "film": True},
]}
SECOND = {"ideas": [
    {"kind": "B-roll reel", "title": "Hands, fabric and window light", "why": WHY, "photos": [13, 14, 15]},
    {"kind": "Carousel", "feel": "soft", "title": "Every detail of the dress", "why": WHY, "photos": [16, 17]},
]}
ONE_GOOD = {"kind": "Carousel", "feel": "warm", "title": "A brand new carousel nobody has seen", "why": WHY, "photos": [1, 2]}

TREND = {"title": "The slow zoom photo dump", "what": "Format trend", "sound": "Your own audio, a soft piano track",
         "how": "Eight photos, each held a beat, the last one held longest.",
         "make": "I'll lay eight of your photos on the beat, the strongest last.",
         "words": "Things I'll never forget from this shoot", "lasts": "About two more weeks",
         "source": "Later blog", "url": "https://www.example.com/trends/slow-zoom", "seen": "2026-12-05"}
TREND2 = dict(TREND, title="Hold the last frame", url="https://www.example.com/trends/hold", seen="2026-12-06")


class Env:
    def __init__(self, work):
        self.work = Path(work)
        self.studio = self.work / "studio"
        self.home = self.work / "The Assistant"
        self.content = self.home / "Your Content"
        self.n = 0
        self.env = dict(os.environ, STUDIO_HOME=str(self.studio), STUDIO_NO_WINDOWS_FOR_TESTS="1", STUDIO_TODAY=TODAY,
                        PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1")
        self.env.pop("STUDIO_SAMPLES_FOR_TESTS", None)

    def run(self, script, *args, today=None):
        env = dict(self.env, STUDIO_TODAY=today) if today else self.env
        p = subprocess.run([sys.executable, str(SCRIPTS / script)] + [str(a) for a in args], capture_output=True,
                           text=True, encoding="utf-8", env=env, timeout=120)
        return p.returncode, (p.stdout or "") + (p.stderr or "")

    def ideas(self, *args, today=None):
        return self.run("ideas.py", *args, today=today)

    def file(self, obj):
        self.n += 1
        f = self.work / ("in%02d.json" % self.n)
        f.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
        return f

    def kit(self, folder, name):
        k = self.content / folder
        (k / ".kit").mkdir(parents=True)
        (k / "Photos").mkdir()
        rows = [{"n": i, "file": "IMG_%04d.jpg" % i, "w": 1080, "h": 1350, "way": "tall"} for i in range(1, PHOTOS + 1)]
        (k / ".kit" / "kit.json").write_text(json.dumps({"name": name, "folder": folder, "date": folder[:10], "source": "drop",
                                                          "made": "2026-11-01T10:00:00", "photos": [r["file"] for r in rows]}),
                                             encoding="utf-8")
        (k / ".kit" / "sheet.json").write_text(json.dumps({"photos": rows}), encoding="utf-8")
        return k

    def setup(self):
        self.studio.mkdir(parents=True)
        code, out = self.run("posts.py", "setup", "--home", self.home)
        if code != 0:
            raise RuntimeError("posts.py setup: " + out[-400:])
        self.content.mkdir(parents=True, exist_ok=True)
        self.a = self.kit(KIT_A, "Katie Maternity")
        self.b = self.kit(KIT_B, "Beach Mini")
        self.c = self.kit(KIT_C, "Hannah Garden")
        self.d = self.kit(KIT_D, "Lex Film")


def rd(p):
    try:
        return Path(p).read_bytes()
    except OSError:
        return None


def js(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def rec(k):
    return k / ".kit" / "ideas.json"


# ---------- look, save, the refusals ----------

def check_save(e):
    group("save --file and look")
    code, out = e.ideas("look", "Katie")
    case("look answers for a kit with no ideas yet: 24 photos numbered, no clips", code == 0 and "PHOTOS: 24 numbered" in out and "CLIPS: 0" in out, out[-300:])
    case("...and nothing is written by a look", not rec(e.a).exists() and not (e.studio / "ideas-given.json").exists())

    code, out = e.ideas("save", "Katie", "--file", e.file(GOOD))
    case("a good file of 6 ideas saves (exit 0, SAVED: 6 ideas)", code == 0 and out.startswith("SAVED: 6 ideas"), out[-300:])
    case("...no WARNING: the whole shoot is there as a Photo reel, a Carousel and Stories", "WARNING" not in out, out[-300:])
    r = js(rec(e.a))
    ids = [x["id"] for x in r["ideas"]]
    case("ideas.json: ids i1 to i6, one batch {n: 1, count: 6}, none picked", ids == ["i1", "i2", "i3", "i4", "i5", "i6"]
         and r["batches"] and r["batches"][0]["n"] == 1 and r["batches"][0]["count"] == 6
         and not any(x["picked"] for x in r["ideas"]), (ids, r.get("batches")))
    by = {x["id"]: x for x in r["ideas"]}
    case("kinds kept as the short codes: photos, carousel, stories, talk, voice, bts",
         [by[i]["kind"] for i in ids] == ["photos", "carousel", "stories", "talk", "voice", "bts"], [by[i]["kind"] for i in ids])
    case("a Photo reel's title is as written, with no 'You could' in front", by["i1"]["title"] == "The whole Katie story, start to finish", by["i1"]["title"])
    case("a talking idea's title gets \"You could film this: \" in front", by["i4"]["title"] == "You could film this: what sparked doing something this different?", by["i4"]["title"])
    case("a voiceover idea's title gets \"You could record this: \" in front", by["i5"]["title"] == "You could record this: read them the letter you wrote", by["i5"]["title"])
    case("a film idea (\"film\": true on a behind the scenes reel) gets \"You could film this: \"", by["i6"]["title"] == "You could film this: the quiet minute before the shoot", by["i6"]["title"])
    case("talk, voice and film ideas are kept film: true with no cover; a photo reel's cover is its first photo",
         all(by[i]["film"] and by[i]["cover"] is None for i in ("i4", "i5", "i6")) and by["i1"]["cover"] == 1 and not by["i1"]["film"])
    case("\"whole\" is kept on the three whole-shoot ideas only", [by[i]["whole"] for i in ids] == [True, True, True, False, False, False])
    case("no caption, hook or hashtag field is ever kept on an idea",
         not any(set(x) & {"caption", "captions", "hook", "hooks", "hashtag", "hashtags"} for x in r["ideas"]))
    g = js(e.studio / "ideas-given.json")["given"]
    case("ideas-given.json: 6 entries, each with title, kind, kit (the folder), shoot (the name shown) and when",
         len(g) == 6 and all(x.get("kit") == KIT_A and x.get("shoot") == "Katie Maternity" and x.get("title") and x.get("kind") and x.get("at") for x in g)
         and [x["title"] for x in g] == [by[i]["title"] for i in ids], g[:2])
    case("no ideas.prev.json after the first save (there was no version before)", not (e.a / ".kit" / "ideas.prev.json").exists())

    first = rd(rec(e.a))
    given1 = rd(e.studio / "ideas-given.json")
    code, out = e.ideas("save", "Katie", "--file", e.file(GOOD))
    case("the same file run twice is refused (\"already given to this photographer\")", code == 1 and "already given" in out and "Nothing was saved" in out, out[-300:])
    case("...and changes nothing: ideas.json, ideas.prev.json and ideas-given.json as they were",
         rd(rec(e.a)) == first and not (e.a / ".kit" / "ideas.prev.json").exists() and rd(e.studio / "ideas-given.json") == given1)

    group("one bad line and nothing is saved")
    bad = [
        ("an unknown kind (\"poster\")", dict(ONE_GOOD, kind="poster", title="Poster idea"), "kind must be"),
        ("a photo number not on the sheet (999)", dict(ONE_GOOD, title="Photo nine nine nine", photos=[1, 999]), "no photo numbered 999"),
        ("a \"caption\" field", dict(ONE_GOOD, title="With a caption", caption="Look at this!"), "no captions"),
        ("a \"hook\" field", dict(ONE_GOOD, title="With a hook", hook="Wait for it"), "no captions"),
        ("a \"hashtags\" field", dict(ONE_GOOD, title="With hashtags", hashtags=["#maternity"]), "no captions"),
        ("a \"Caption\" field in capitals", dict(ONE_GOOD, title="With a Caption", Caption="Look"), "no captions"),
        ("a hashtag in the why", dict(ONE_GOOD, title="Hashtag why", why=WHY + " #maternityshoot"), "hashtag"),
        ("a hashtag in the title", dict(ONE_GOOD, title="Golden hour #mood"), "hashtag"),
        ("a title given before (Katie's first idea)", dict(ONE_GOOD, title="The whole Katie story, start to finish"), "already given"),
        ("a title given before, written without the 'You could film this' a film idea got", dict(ONE_GOOD, title="What sparked doing something this different?"), "already given"),
        ("an unknown field (\"mood\")", dict(ONE_GOOD, title="With a mood", mood="happy"), "unknown field"),
        ("a photo twice", dict(ONE_GOOD, title="Photo twice", photos=[3, 3]), "twice"),
        ("a why too short", dict(ONE_GOOD, title="Short why", why="Nice."), "too short"),
        ("photos that are not numbers", dict(ONE_GOOD, title="Words for photos", photos=["1", "2"]), "photos is a list"),
        ("\"whole\" on a talking reel", {"kind": "Talking reel", "title": "Whole talking", "why": WHY, "photos": [1], "whole": True}, "whole"),
        ("21 photos in a carousel", dict(ONE_GOOD, title="Too many slides", photos=list(range(1, 22))), "20 at the most"),
    ]
    for name, line, want in bad:
        before, gbefore = rd(rec(e.a)), rd(e.studio / "ideas-given.json")
        code, out = e.ideas("save", "Katie", "--file", e.file({"ideas": [dict(ONE_GOOD, title="Fine first line %d" % e.n), line]}))
        case("refused, " + name + ": exit 1, 'idea 2', nothing saved, the good first line not saved either",
             code == 1 and "idea 2" in out and want in out and "Nothing was saved" in out
             and rd(rec(e.a)) == before and rd(e.studio / "ideas-given.json") == gbefore, out[-300:])
    before = rd(rec(e.a))
    code, out = e.ideas("save", "Katie", "--file", e.file({"ideas": [dict(ONE_GOOD, title="Twice in one file"), dict(ONE_GOOD, title="Twice in one file")]}))
    case("refused, a title twice in the same file", code == 1 and "in this file twice" in out and rd(rec(e.a)) == before, out[-300:])
    code, out = e.ideas("save", "Katie", "--file", e.file({"ideas": [dict(ONE_GOOD, title="Talking twice"),
                                                                     {"kind": "Talking reel", "title": "You could film this: talking twice", "why": WHY, "photos": [1]}]}))
    case("refused, the same title twice when one is a film idea (\"You could film this: \" doesn't make it new)",
         code == 1 and "twice" in out and rd(rec(e.a)) == before, out[-300:])
    for name, obj in (("an empty list", {"ideas": []}), ("an unknown top field", {"ideas": [ONE_GOOD], "notes": "x"}), ("not a list", {"ideas": "x"})):
        before = rd(rec(e.a))
        code, out = e.ideas("save", "Katie", "--file", e.file(obj))
        case("refused, a file with " + name, code == 1 and "Nothing was saved" in out and rd(rec(e.a)) == before, out[-200:])
    bad_json = e.work / "bad.json"
    bad_json.write_text("{\"ideas\": [", encoding="utf-8")
    before = rd(rec(e.a))
    code, out = e.ideas("save", "Katie", "--file", bad_json)
    case("refused, a file that isn't JSON", code == 1 and "couldn't read" in out and rd(rec(e.a)) == before, out[-200:])

    group("a second batch, and the version before")
    first = rd(rec(e.a))
    # (v38 fix) a B-roll or behind the scenes reel idea needs the shoot's clips: refused in a kit with none
    code, out = e.ideas("save", "Katie", "--file", e.file(SECOND))
    case("refused, a B-roll reel idea in a kit with no clips (nothing saved)", code == 1 and "no clips" in out and rd(rec(e.a)) == first, out[-200:])
    clip = e.a / "Footage" / "clip.mov"         # one pretend clip, for the second batch's B-roll idea only
    clip.parent.mkdir(exist_ok=True)
    clip.write_bytes(b"\0" * 16)
    code, out = e.ideas("save", "Katie", "--file", e.file(SECOND))
    clip.unlink()
    clip.parent.rmdir()
    r = js(rec(e.a))
    case("a second file saves: ids i7 and i8, batch 2", code == 0 and [x["id"] for x in r["ideas"]][-2:] == ["i7", "i8"]
         and r["ideas"][-1]["batch"] == 2 and len(r["batches"]) == 2, out[-300:])
    case("ideas.prev.json is the version before, byte for byte", rd(e.a / ".kit" / "ideas.prev.json") == first)
    case("ideas-given.json has 8 entries now", len(js(e.studio / "ideas-given.json")["given"]) == 8)
    code, out = e.ideas("look", "Katie")
    case("look lists the 8 ideas already in this kit", code == 0 and "ALREADY IN THIS POST KIT (8)" in out and "i8" in out, out[-400:])
    code, out = e.ideas("look", "Beach")
    case("look on another kit lists Katie's ideas under GIVEN BEFORE, OTHER SHOOTS",
         code == 0 and "GIVEN BEFORE, OTHER SHOOTS (8" in out and "Katie Maternity: The whole Katie story" in out, out[-500:])
    code, out = e.ideas("given")
    case("given lists every idea given so far (8)", code == 0 and out.startswith("8 ideas given so far"), out[:200])
    code, out = e.ideas("show", "Katie")
    case("show lists the kit's ideas, none picked", code == 0 and out.count("[ ]") == 8, out[-300:])


# ---------- pick ----------

def check_pick(e):
    group("pick")
    code, out = e.ideas("pick", "Katie", "i1")
    r = {x["id"]: x for x in js(rec(e.a))["ideas"]}
    case("pick i1: exit 0, picked", code == 0 and r["i1"]["picked"] is True, out)
    code, out = e.ideas("pick", "Katie", "i1", "--off")
    r = {x["id"]: x for x in js(rec(e.a))["ideas"]}
    case("pick i1 --off: not picked", code == 0 and r["i1"]["picked"] is False, out)
    before = rd(rec(e.a))
    code, out = e.ideas("pick", "Katie", "i99")
    case("pick an idea that isn't there: STOP, nothing written", code == 1 and "isn't there" in out and rd(rec(e.a)) == before, out)
    e.ideas("pick", "Katie", "i2")
    after_first = rd(rec(e.a))
    time.sleep(1.1)
    code, out = e.ideas("pick", "Katie", "i2")
    case("picking an idea already picked writes nothing (the version before stays the version before)",
         code == 0 and rd(rec(e.a)) == after_first, "ideas.json rewritten (its 'updated' moved) and ideas.prev.json replaced by a copy of the same ideas")
    for i in ("i3", "i1"):
        e.ideas("pick", "Katie", i)


# ---------- trends ----------

def check_trends(e):
    group("trends --file")
    tf = e.studio / "trends.json"
    code, out = e.ideas("trends")
    case("trends with nothing saved: 'No fresh trends'", code == 0 and "No fresh trends" in out, out)
    code, out = e.ideas("trends", "--file", e.file({"trends": [TREND]}))
    case("a good trends file saves", code == 0 and out.startswith("SAVED: 1 trend"), out)
    t = js(tf)
    tid = t["trends"][0]["id"]
    case("trends.json: found today, the trend kept with an id t-...", t.get("found") == TODAY and tid.startswith("t-") and t["trends"][0]["seen"] == "2026-12-05", t)
    bad = [
        ("seen more than two weeks ago", dict(TREND, seen="2026-11-20"), "more than two weeks"),
        ("seen in the future", dict(TREND, seen="2026-12-08"), "future"),
        ("seen not a day", dict(TREND, seen="last week"), "YYYY-MM-DD"),
        ("an http:// address", dict(TREND, url="http://www.example.com/t"), "https"),
        ("a photos field", dict(TREND, photos=[1, 2]), "unknown field"),
        ("a caption field", dict(TREND, caption="Look"), "unknown field"),
        ("no sound", {k: v for k, v in TREND.items() if k != "sound"}, "sound is missing"),
        ("no source", {k: v for k, v in TREND.items() if k != "source"}, "source is missing"),
        ("a hashtag in the words", dict(TREND, words="Never forget #maternity"), "hashtag"),
        ("seven steps", dict(TREND, steps=["a"] * 7), "steps"),
    ]
    for name, x, want in bad:
        before = rd(tf)
        code, out = e.ideas("trends", "--file", e.file({"trends": [TREND2, x]}))
        case("refused, a trend with " + name + ": 'trend 2', nothing written", code == 1 and "trend 2" in out and want in out
             and "Nothing was saved" in out and rd(tf) == before, out[-200:])
    before = rd(tf)
    code, out = e.ideas("trends", "--file", e.file({"trends": [TREND, dict(TREND, url="https://www.example.com/other")]}))
    case("refused, the same trend twice in the file", code == 1 and "twice" in out and rd(tf) == before, out[-200:])
    code, out = e.ideas("trends", "--file", e.file({"trends": [TREND, TREND2]}))
    case("a second good file saves, and trends.prev.json is the version before", code == 0 and rd(e.studio / "trends.prev.json") == before, out)
    code, out = e.ideas("trends")
    case("trends lists the 2 fresh trends", code == 0 and out.startswith("2 fresh trends"), out)
    code, out = e.ideas("trends", today="2026-12-25")
    case("on Dec 25 the trends seen Dec 5 and 6 are no longer fresh", code == 0 and "No fresh trends" in out, out)

    group("a trend picked in a kit")
    code, out = e.ideas("pick", "Katie", tid)
    r = js(rec(e.a))["ideas"]
    tr = [x for x in r if x.get("kind") == "trend"]
    case("pick a trend: it becomes an idea of kind 'trend' in the kit, picked, with what the trend said and the first 14 photos",
         code == 0 and len(tr) == 1 and tr[0]["picked"] and tr[0]["trend"]["id"] == tid and tr[0]["photos"] == list(range(1, 15))
         and tr[0]["title"] == TREND["title"], (out, tr))
    before = rd(rec(e.a))
    code, out = e.ideas("pick", "Katie", "t-not-a-trend")
    case("pick a trend that isn't fresh (or isn't there): STOP, nothing written", code == 1 and "fresh" in out and rd(rec(e.a)) == before, out)
    code, out = e.ideas("pick", "Beach", "t-not-a-trend", "--off")
    case("unpick a trend that was never picked: nothing to do, nothing written", code == 0 and not rec(e.b).exists(), out)
    return tid


# ---------- the calendar ----------

QUIET = {"2026-12-24", "2026-12-25", "2027-01-01"}


def cal_posts(e):
    return js(e.studio / "calendar.json")["posts"]


def check_calendar(e, tid):
    group("place: soon")
    cf = e.studio / "calendar.json"
    code, out = e.ideas("place", "Katie", "--how", "soon", "--dry-run")
    case("place --dry-run says what it would do and writes nothing", code == 0 and out.strip().splitlines()[-1].startswith("DRY RUN, nothing saved")
         and not cf.exists() and all(not x["picked"] for x in js(rec(e.a))["ideas"] if x["id"] in ("i4", "i5")), out)
    ideas_before = rd(rec(e.a))
    code, out = e.ideas("place", "Katie", "--how", "soon")
    case("place soon: exit 0, PLACED", code == 0 and "PLACED: 3 Katie Maternity posts over the next two weeks, and the trend this week" in out, out)
    posts = cal_posts(e)
    case("calendar.json: 4 posts, ids c1 to c4, each with its kit, idea, date, added, how 'soon'",
         [p["id"] for p in posts] == ["c1", "c2", "c3", "c4"] and all(p["how"] == "soon" and p.get("added") and p.get("idea") for p in posts)
         and all(Path(p["kit"]).name == KIT_A for p in posts), posts)
    ideas = {x["id"]: x for x in js(rec(e.a))["ideas"]}
    trend_idea = next(x["id"] for x in ideas.values() if x["kind"] == "trend")
    by_idea = {p["idea"]: p["date"] for p in posts}
    case("the trend goes out first, tomorrow (Dec 8)", by_idea.get(trend_idea) == "2026-12-08" and posts[0]["idea"] == trend_idea, by_idea)
    rest = sorted(d for i, d in by_idea.items() if i != trend_idea)
    case("the shoot's ideas after it, inside the two weeks from Dec 11", rest and rest[0] >= "2026-12-11" and rest[-1] <= "2026-12-25", rest)
    case("never two posts on one day", len(set(by_idea.values())) == len(by_idea), by_idea)
    case("none on Christmas Eve, Christmas or New Year's Day", not set(by_idea.values()) & QUIET)
    # (v38 fix) every placed idea was picked already, so ideas.json is unchanged apart from "updated": it isn't rewritten
    case("ideas.json is not rewritten by placing ideas already picked (the version before stays the version before)",
         rd(rec(e.a)) == ideas_before)
    case("no calendar.prev.json after the first place", not (e.studio / "calendar.prev.json").exists())
    cal1, ideas1 = rd(cf), rd(rec(e.a))
    code, out = e.ideas("place", "Katie", "--how", "soon")
    case("place again: nothing picked that isn't on the calendar already, nothing written",
         code == 0 and "Nothing picked" in out and rd(cf) == cal1 and rd(rec(e.a)) == ideas1, out)
    code, out = e.ideas("show", "Katie")
    case("show says which ideas are on the calendar", code == 0 and out.count("on the calendar") == 4, out[-400:])

    group("place: spread")
    spread = {"ideas": [
        {"kind": "Photo reel", "feel": "slow and emotional", "title": "The slow walk on the sand", "why": WHY, "photos": [1, 2, 3]},
        {"kind": "Carousel", "feel": "bright", "title": "Book a mini session before spring", "why": WHY + " Perfect for booking season.", "photos": [4, 5]},
        {"kind": "Stories", "title": "Beach day, top to bottom", "why": WHY, "photos": [6, 7, 8]},
        {"kind": "Carousel", "feel": "fun", "title": "Sandy toes and big laughs", "why": WHY, "photos": [9, 10, 11]},
    ]}
    code, out = e.ideas("save", "Beach", "--file", e.file(spread))
    case("Beach's 4 ideas save (a WARNING that the whole shoot is missing, nothing marked whole)", code == 0 and "WARNING" in out, out[-200:])
    for i in ("i1", "i2", "i3", "i4"):
        e.ideas("pick", "Beach", i)
    code, out = e.ideas("place", "Beach", "--how", "spread")
    case("place spread: 4 posts over the next 3 weeks (weeks_for(4) = 3)", code == 0 and "spread over the next 3 weeks" in out, out)
    case("calendar.prev.json is the calendar before, byte for byte", rd(e.studio / "calendar.prev.json") == cal1)
    posts = cal_posts(e)
    b = {p["idea"]: p["date"] for p in posts if Path(p["kit"]).name == KIT_B}
    case("ids carry on: c5 to c8", [p["id"] for p in posts] == ["c%d" % i for i in range(1, 9)], [p["id"] for p in posts])
    case("the slow idea goes out the quiet week before Christmas, Dec 21", b.get("i1") == "2026-12-21", b)
    case("the booking idea goes out after the new year, Jan 2", b.get("i2") == "2027-01-02", b)
    alld = [p["date"] for p in posts]
    case("never two posts on one day, across both shoots", len(set(alld)) == len(alld), sorted(alld))
    case("none on Christmas Eve, Christmas or New Year's Day", not set(alld) & QUIET, sorted(alld))

    group("move and posted, from the chat")
    code, out = e.ideas("move", "c2", "--to", "2026-12-30")
    case("move c2 to Dec 30", code == 0 and next(p for p in cal_posts(e) if p["id"] == "c2")["date"] == "2026-12-30", out)
    before = rd(cf)
    code, out = e.ideas("move", "c2", "--to", "someday")
    case("move to something that isn't a day: STOP, nothing written", code == 1 and rd(cf) == before, out)
    code, out = e.ideas("move", "c99", "--to", "2026-12-30")
    case("move a post that isn't there: STOP, nothing written", code == 1 and rd(cf) == before, out)
    code, out = e.ideas("posted", "c1")
    case("posted c1: posted_at kept", code == 0 and next(p for p in cal_posts(e) if p["id"] == "c1").get("posted_at"), out)
    code, out = e.ideas("posted", "c1", "--off")
    case("posted c1 --off: posted_at gone", code == 0 and "posted_at" not in next(p for p in cal_posts(e) if p["id"] == "c1"), out)
    code, out = e.ideas("calendar")
    case("calendar lists every post with its stage", code == 0 and out.count("  20") >= 8, out[-400:])


def check_plan_days(e):
    group("the placing rules, in the process")
    sys.path.insert(0, str(SCRIPTS))
    import ideas
    case("weeks_for: 1 idea 2 weeks, 4 ideas 3, 6 ideas 4, 9 ideas 5, 20 ideas 5",
         [ideas.weeks_for(n) for n in (1, 4, 6, 9, 20)] == [2, 3, 4, 5, 5], [ideas.weeks_for(n) for n in (1, 4, 6, 9, 20)])
    one = [{"id": "x", "kind": "carousel", "title": "t", "why": "", "photos": [1]}]
    got = ideas.plan_days(one, [], "soon", {"2026-12-22", "2026-12-23"}, t0=date(2026, 12, 20))
    case("a day already taken, then Christmas Eve and Christmas, are passed over: Dec 26", got["x"] == date(2026, 12, 26), got)
    got = ideas.plan_days([], [{"id": "t-a"}, {"id": "t-b"}], "soon", {"2026-12-08"}, t0=date(2026, 12, 7))
    case("trends from tomorrow, every other day, a taken day passed over", got == {"t-a": date(2026, 12, 9), "t-b": date(2026, 12, 10)}, got)
    case("the holidays name Christmas Eve, Christmas and New Year's Day",
         ideas.holidays(2026)[date(2026, 12, 24)] == "Christmas Eve" and ideas.holidays(2027)[date(2027, 1, 1)] == "New Year's Day")


# ---------- records that can't be read ----------

def check_unreadable(e):
    group("an unreadable ideas.json is never taken for an empty one")
    rec(e.c).write_text("{\"v\": 1, \"ideas\": [{\"id\": \"i1\", ", encoding="utf-8")
    before, gbefore = rd(rec(e.c)), rd(e.studio / "ideas-given.json")
    code, out = e.ideas("save", "Hannah", "--file", e.file({"ideas": [dict(ONE_GOOD, title="Hannah in the garden")]}))
    case("save on a kit whose ideas.json can't be read: STOP, nothing saved", code == 1 and "couldn't be read" in out
         and rd(rec(e.c)) == before and rd(e.studio / "ideas-given.json") == gbefore, out)
    code, out = e.ideas("pick", "Hannah", "i1")
    case("pick: STOP, nothing written", code == 1 and rd(rec(e.c)) == before, out)
    cal = rd(e.studio / "calendar.json")
    code, out = e.ideas("place", "Hannah", "--how", "soon")
    case("place: STOP, nothing written", code == 1 and rd(rec(e.c)) == before and rd(e.studio / "calendar.json") == cal, out)
    code, out = e.ideas("show", "Hannah")
    case("show: STOP", code == 1 and "couldn't be read" in out, out)
    code, out = e.ideas("look", "Hannah")
    case("look says it couldn't read the ideas (it never lists none)", code == 0 and "couldn't read" in out and "ALREADY IN THIS POST KIT" not in out, out[-300:])

    rec(e.d).write_text(json.dumps([{"id": "i1", "kind": "photos", "title": "An idea in a list", "photos": [1]}]), encoding="utf-8")
    before = rd(rec(e.d))
    code, out = e.ideas("save", "Lex", "--file", e.file({"ideas": [dict(ONE_GOOD, title="Lex on film")]}))
    case("an ideas.json that is JSON but not an ideas record (a list) is not taken for empty: save stops, nothing written over it",
         code == 1 and rd(rec(e.d)) == before, "saved over it: ideas._read takes any JSON that isn't a {...} for an empty record (%s)" % out.strip()[:120])

    group("an unreadable ideas-given.json or calendar.json")
    gf = e.studio / "ideas-given.json"
    keep = rd(gf)
    gf.write_text("{\"given\": [", encoding="utf-8")
    abefore = rd(rec(e.a))
    code, out = e.ideas("save", "Katie", "--file", e.file({"ideas": [dict(ONE_GOOD, title="While the list is broken")]}))
    case("save while ideas-given.json can't be read: STOP, nothing saved in the kit, the broken file left as it is",
         code == 1 and "couldn't be read" in out and rd(rec(e.a)) == abefore and gf.read_text(encoding="utf-8") == "{\"given\": [", out)
    gf.write_bytes(keep)
    cf = e.studio / "calendar.json"
    keepc = rd(cf)
    cf.write_text("{\"posts\": [", encoding="utf-8")
    e.ideas("pick", "Katie", "i4")
    abefore = rd(rec(e.a))
    code, out = e.ideas("place", "Katie", "--how", "soon")
    case("place while calendar.json can't be read: STOP, the calendar left as it is, the kit's ideas unchanged",
         code == 1 and cf.read_text(encoding="utf-8") == "{\"posts\": [" and rd(rec(e.a)) == abefore, out)
    code, out = e.ideas("move", "c1", "--to", "2026-12-12")
    case("move while calendar.json can't be read: STOP", code == 1 and cf.read_text(encoding="utf-8") == "{\"posts\": [", out)
    cf.write_bytes(keepc)
    e.ideas("pick", "Katie", "i4", "--off")


# ---------- run last: if these wrongly save, nothing counted above is thrown off ----------

def check_voice_twice(e):
    group("a voiceover's title is the same idea as the same title in any other kind (run last, on Beach)")
    before = rd(rec(e.b))
    code, out = e.ideas("save", "Beach", "--file", e.file({"ideas": [dict(ONE_GOOD, title="Voice twice"),
                                                                     {"kind": "Voiceover reel", "title": "Voice twice", "why": WHY, "photos": [1]}]}))
    case("refused, the same title twice in one file when one is a voiceover (\"You could record this: \" doesn't make it new)",
         code == 1 and "twice" in out and rd(rec(e.b)) == before, out[-200:])
    before = rd(rec(e.b))
    code, out = e.ideas("save", "Beach", "--file", e.file({"ideas": [dict(ONE_GOOD, title="Read them the letter you wrote")]}))
    case("refused, a title given before as a voiceover (Katie's i5) written again as a carousel: never the same idea twice",
         code == 1 and "already given" in out and rd(rec(e.b)) == before, out[-200:])


# ---------- the page server ----------

class Server:
    def __init__(self, e, port):
        self.e, self.want, self.proc, self.port = e, port, None, None

    def start(self):
        self.proc = subprocess.Popen([sys.executable, str(SCRIPTS / "posting_queue.py"), "serve", "--port", str(self.want)],
                                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", env=self.e.env)
        line = self.proc.stdout.readline()
        m = re.search(r"127\.0\.0\.1:(\d+)/", line)
        if not m:
            raise RuntimeError("the page server did not start (%r)" % line)
        self.port = int(m.group(1))
        t0 = time.time()
        while time.time() - t0 < 10:
            try:
                socket.create_connection(("127.0.0.1", self.port), 0.5).close()
                break
            except OSError:
                time.sleep(0.1)
        threading.Thread(target=lambda: [None for _ in self.proc.stdout], daemon=True).start()

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(10)
            except subprocess.TimeoutExpired:
                self.proc.kill()

    def http(self, method, path, body=None, headers=None, raw=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        h = {"Host": "127.0.0.1:%d" % self.port}
        data = None
        if body is not None or raw is not None:
            data = raw if raw is not None else json.dumps(body).encode("utf-8")
            h["Content-Type"] = "application/json"
            h["Origin"] = "http://127.0.0.1:%d" % self.port
        h.update(headers or {})
        c.request(method, path, body=data, headers=h)
        r = c.getresponse()
        b = r.read()
        c.close()
        try:
            j = json.loads(b.decode("utf-8"))
        except ValueError:
            j = None
        return r.status, j, b


def free_port(start):
    for p in range(start, start + 200):
        s = socket.socket()
        try:
            s.bind(("127.0.0.1", p))
            return p
        except OSError:
            continue
        finally:
            s.close()
    raise RuntimeError("no free port")


def check_server(e, port):
    group("the page server: /ideas-state, /calendar, /calendar-state, POST /ideas")
    s = Server(e, free_port(port))
    s.start()
    try:
        code, j, _ = s.http("GET", "/ideas-state?kit=" + quote(KIT_A))
        case("/ideas-state answers Katie's ideas, the trends and the kit's name shown", code == 200 and j and len([x for x in j["ideas"] if x["kind"] != "trend"]) == 8
             and j["short"] == "Katie Maternity" and len(j["trends"]) == 2, (code, j and list(j)))
        case("...an idea on the calendar says its day", j and next(x for x in j["ideas"] if x["id"] == "i1")["on"], j and next(x for x in j["ideas"] if x["id"] == "i1"))
        code, j, _ = s.http("GET", "/ideas-state?kit=" + quote(KIT_A), headers={"Sec-Fetch-Site": "cross-site"})
        case("/ideas-state from another site: 403", code == 403)
        code, j, _ = s.http("GET", "/ideas-state?kit=" + quote("../" + KIT_A))
        case("/ideas-state for a name that isn't a kit: 404", code == 404)
        code, j, _ = s.http("GET", "/ideas-state?kit=" + quote(KIT_C))
        case("/ideas-state for a kit whose ideas.json can't be read does not answer as if it had no ideas",
             not (code == 200 and j and j.get("ideas") == []), "200 with \"ideas\": [] (kit_state takes Unreadable for an empty record)")
        code, _, b = s.http("GET", "/calendar")
        case("/calendar: the posting calendar page", code == 200 and b"Your posting calendar" in b and b"<html" in b.lower(), (code, b[:120]))
        code, j, _ = s.http("GET", "/calendar-state")
        ids = sorted(p["id"] for p in (j or {}).get("posts", []))
        case("/calendar-state: the 8 calendar posts, from this Monday", code == 200 and j["first"] == TODAY and ids == sorted("c%d" % i for i in range(1, 9)), (code, ids))
        code, j, _ = s.http("GET", "/calendar-state?first=" + "2026-12-14")
        case("/calendar-state?first= starts there", code == 200 and j["first"] == "2026-12-14")

        def picked(i):
            return {x["id"]: x for x in js(rec(e.a))["ideas"]}[i]["picked"]

        body = {"action": "pick", "kit": KIT_A, "id": "i7"}
        before = rd(rec(e.a))
        refusals = [
            ("another Origin", dict(headers={"Origin": "http://evil.example"}), 403),
            ("an Origin on another port", dict(headers={"Origin": "http://127.0.0.1:%d" % (s.port + 1)}), 403),
            ("another Host", dict(headers={"Host": "evil.example:%d" % s.port}), 403),
            ("a cross-site press with our Origin", dict(headers={"Sec-Fetch-Site": "cross-site"}), 403),
            ("a same-site press", dict(headers={"Sec-Fetch-Site": "same-site"}), 403),
            ("the wrong type", dict(headers={"Content-Type": "text/plain"}), 415),
        ]
        for name, kw, want in refusals:
            code, j, _ = s.http("POST", "/ideas", body, **kw)
            case("POST /ideas with %s: %d, nothing written" % (name, want), code == want and rd(rec(e.a)) == before and not picked("i7"), code)
        for name, b2, want in (("an unknown action", {"action": "delete", "kit": KIT_A, "id": "i7"}, 400),
                               ("an unknown field", dict(body, path="/etc"), 400),
                               ("an id that isn't one", dict(body, id="../i7"), 400),
                               ("a kit that isn't one", dict(body, kit="../" + KIT_A), 404),
                               ("place with a way that isn't soon or spread", {"action": "place", "kit": KIT_A, "how": "now"}, 400)):
            code, j, _ = s.http("POST", "/ideas", b2)
            case("POST /ideas with %s: %d, nothing written" % (name, want), code == want and rd(rec(e.a)) == before, code)
        code, j, _ = s.http("POST", "/ideas", raw=b"{not json")
        case("POST /ideas that isn't JSON: 400, nothing written", code == 400 and rd(rec(e.a)) == before, code)
        code, j, _ = s.http("POST", "/ideas", body)
        case("POST /ideas pick from this server's own page: 200, i7 picked, the state comes back", code == 200 and j["ok"] and picked("i7")
             and next(x for x in j["state"]["ideas"] if x["id"] == "i7")["picked"], (code, j and j.get("words")))
        code, j, _ = s.http("POST", "/ideas", {"action": "unpick", "kit": KIT_A, "id": "i7"})
        case("POST /ideas unpick: i7 not picked", code == 200 and not picked("i7"))
        cf = e.studio / "calendar.json"
        cbefore = rd(cf)
        code, j, _ = s.http("POST", "/ideas", {"action": "move", "id": "c3", "day": "2026-12-29"}, headers={"Origin": "http://evil.example"})
        case("POST /ideas move from another Origin: 403, the calendar unchanged", code == 403 and rd(cf) == cbefore, code)
        code, j, _ = s.http("POST", "/ideas", {"action": "move", "id": "c3", "day": "2026-12-29"})
        case("POST /ideas move from this server's page: the post's day moves", code == 200 and next(p for p in cal_posts(e) if p["id"] == "c3")["date"] == "2026-12-29", (code, j and j.get("words")))
        code, j, _ = s.http("POST", "/ideas", {"action": "add", "kit": KIT_A, "id": "i8"})
        added = [p for p in cal_posts(e) if p["idea"] == "i8" and Path(p["kit"]).name == KIT_A]
        case("POST /ideas add (+ Add to my calendar): on the calendar, on the first free day from three days on",
             code == 200 and len(added) == 1 and added[0]["date"] >= "2026-12-10" and added[0]["date"] not in
             [p["date"] for p in cal_posts(e) if p is not added[0] and p["id"] != added[0]["id"]], (code, added))
        code, j, _ = s.http("POST", "/ideas", {"action": "add", "kit": KIT_A, "id": "i8"})
        case("...added twice: still one post", code == 200 and len([p for p in cal_posts(e) if p["idea"] == "i8" and Path(p["kit"]).name == KIT_A]) == 1)
        code, j, _ = s.http("POST", "/ideas", {"action": "asked", "what": "trends"})
        case("POST /ideas asked trends: noted in ideas-asked.json", code == 200 and "trends" in js(e.studio / "ideas-asked.json"))
    finally:
        s.stop()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=9480)
    ap.add_argument("--work")
    ap.add_argument("--no-server", action="store_true")
    a = ap.parse_args()
    if a.port <= 8850:
        print("Use a port above 8850 (8790 to 8792 and 8799 are the real ones).")
        return 2
    made = not a.work
    work = Path(a.work) if a.work else Path(tempfile.mkdtemp(prefix="ideas-v38-"))
    work.mkdir(parents=True, exist_ok=True)
    real = Path.home() / ".studio"
    e = Env(work)
    if Path(e.env["STUDIO_HOME"]).resolve() == real.resolve():
        print("STOP: STUDIO_HOME would be the real ~/.studio.")
        return 2
    os.environ.update(STUDIO_HOME=e.env["STUDIO_HOME"], STUDIO_NO_WINDOWS_FOR_TESTS="1", STUDIO_TODAY=TODAY)
    try:
        e.setup()
        check_save(e)
        check_pick(e)
        tid = check_trends(e)
        check_calendar(e, tid)
        check_plan_days(e)
        check_unreadable(e)
        if not a.no_server:
            check_server(e, a.port)
        check_voice_twice(e)
    except Exception as x:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        case("the test ran to its end", False, "%s: %s" % (x.__class__.__name__, x))
    finally:
        if made:
            shutil.rmtree(work, ignore_errors=True)
    bad = [n for n, ok in RESULTS if not ok]
    print("\n%d of %d passed." % (len(RESULTS) - len(bad), len(RESULTS)) + (" FAILED: %d" % len(bad) if bad else ""), flush=True)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
