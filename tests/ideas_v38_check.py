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
import contextlib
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
from datetime import date, datetime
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
    # v41: the whole shoot's reel, carousel and stories take the same set titles on every shoot, whatever was written
    case("a Photo reel's title has no 'You could' in front (v41: the whole shoot's reel takes its set title)", by["i1"]["title"] == "The images that stood out the most to me", by["i1"]["title"])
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
        ("a title given before (Katie's voiceover idea; v41: the whole shoot's three set titles are never \"given before\")", dict(ONE_GOOD, title="Read them the letter you wrote"), "already given"),
        ("a title given before, written without the 'You could film this' a film idea got", dict(ONE_GOOD, title="What sparked doing something this different?"), "already given"),
        ("an unknown field (\"mood\")", dict(ONE_GOOD, title="With a mood", mood="happy"), "unknown field"),
        ("a photo twice", dict(ONE_GOOD, title="Photo twice", photos=[3, 3]), "twice"),
        ("a why too short", dict(ONE_GOOD, title="Short why", why="Nice."), "too short"),
        # (v39) "12" and "12+" are numbers now; a word is not, and a Longer or Quicker mark is a Photo reel's only
        ("photos that are not numbers", dict(ONE_GOOD, title="Words for photos", photos=["one", "two"]), "photos is a list"),
        ("a Longer mark on a carousel's photo", dict(ONE_GOOD, title="Marked slides", photos=["13+", 14]), "a Photo reel's photos"),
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
         code == 0 and "GIVEN BEFORE, OTHER SHOOTS (8" in out and "Katie Maternity: " in out and "the letter you wrote" in out, out[-500:])   # v41: i1 has its set title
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

@contextlib.contextmanager
def blocked(path):
    """(v38 fix round 2) A record that is THERE but can't be read at this moment: a folder in its place (reading it fails
    on a Mac and on a PC alike, never "not found"), the file itself kept aside and put back after."""
    path = Path(path)
    aside = path.with_name(path.name + ".aside-for-test")
    had = path.exists()
    if had:
        path.rename(aside)
    path.mkdir()
    try:
        yield
    finally:
        path.rmdir()
        if had:
            aside.rename(path)


def damaged_beside(path):
    path = Path(path)
    return sorted(x.name for x in path.parent.iterdir() if x.name.startswith(path.stem + ".damaged-") and x.name.endswith(".json"))


def check_unreadable(e):
    group("an ideas.json that can't be read right now is never taken for an empty one")
    rec(e.c).mkdir()          # (v38 fix round 2) there, never readable: Hannah stays this way through the server's checks too
    gbefore = rd(e.studio / "ideas-given.json")
    code, out = e.ideas("save", "Hannah", "--file", e.file({"ideas": [dict(ONE_GOOD, title="Hannah in the garden")]}))
    case("save on a kit whose ideas.json can't be read: STOP, nothing saved", code == 1 and "couldn't be read" in out
         and rec(e.c).is_dir() and rd(e.studio / "ideas-given.json") == gbefore, out)
    code, out = e.ideas("pick", "Hannah", "i1")
    case("pick: STOP, nothing written", code == 1 and rec(e.c).is_dir(), out)
    cal = rd(e.studio / "calendar.json")
    code, out = e.ideas("place", "Hannah", "--how", "soon")
    case("place: STOP, nothing written", code == 1 and rec(e.c).is_dir() and rd(e.studio / "calendar.json") == cal, out)
    code, out = e.ideas("show", "Hannah")
    case("show: STOP", code == 1 and "couldn't be read" in out, out)
    code, out = e.ideas("look", "Hannah")
    case("look says it couldn't read the ideas (it never lists none)", code == 0 and "couldn't read" in out and "ALREADY IN THIS POST KIT" not in out, out[-300:])
    case("...and no damaged copy is made of a record that only couldn't be read", not damaged_beside(rec(e.c)))

    group("(v38 fix round 2) a DAMAGED ideas.json is set aside and the version before is used")
    code, _ = e.ideas("save", "Lex", "--file", e.file({"ideas": [dict(ONE_GOOD, title="Lex on film")]}))
    code2, _ = e.ideas("save", "Lex", "--file", e.file({"ideas": [dict(ONE_GOOD, title="Lex in the dark room", photos=[3, 4])]}))
    prev = rd(rec(e.d).with_name("ideas.prev.json"))
    bad = json.dumps([{"id": "i1", "kind": "photos", "title": "An idea in a list", "photos": [1]}]).encode("utf-8")
    rec(e.d).write_bytes(bad)
    code, out = e.ideas("show", "Lex")
    case("show on a damaged ideas.json (JSON, but a list): it says so, and shows the version before (one idea)",
         code == 0 and "was damaged, so the version before it was used" in out and "Lex on film" in out and "dark room" not in out, out)
    kept = damaged_beside(rec(e.d))
    case("...the damaged file is kept beside it whole, never deleted", len(kept) == 1 and rd(rec(e.d).parent / kept[0]) == bad, kept)
    case("...and the version before is back in its place, byte for byte", prev is not None and rd(rec(e.d)) == prev)
    code, out = e.ideas("show", "Lex")
    case("...said once: the next show reads the record as it is, and says nothing of damage", code == 0 and "damaged" not in out, out)
    code, out = e.ideas("save", "Lex", "--file", e.file({"ideas": [dict(ONE_GOOD, title="Lex after the mend", photos=[5, 6])]}))
    case("...and a save works again, the version before is the mended record", code == 0 and rd(rec(e.d).with_name("ideas.prev.json")) == prev, out)
    rec(e.d).write_text("{\"v\": 1, \"ideas\": [{\"id\": \"i1\", ", encoding="utf-8")      # cut off half way
    keep_prev = rd(rec(e.d).with_name("ideas.prev.json"))
    code, out = e.ideas("save", "Lex", "--file", e.file({"ideas": [dict(ONE_GOOD, title="Lex once more", photos=[7, 8])]}))
    case("a record cut off half way: the save goes on from the version before, the cut-off one kept, the version before not written over by it",
         code == 0 and len(damaged_beside(rec(e.d))) == 2 and rd(rec(e.d).with_name("ideas.prev.json")) == keep_prev
         and [x["title"] for x in js(rec(e.d))["ideas"]][-1] == "Lex once more", out)

    group("(v38 fix round 2) a damaged ideas.json with nothing before it")
    f = e.kit("2026-11-05 Rosa Studio", "Rosa Studio")
    rec(f).write_text("not json at all", encoding="utf-8")
    code, out = e.ideas("show", "Rosa")
    case("show: it starts empty, says so, and keeps the damaged file", code == 0 and "no good version before it" in out
         and len(damaged_beside(rec(f))) == 1 and rd(rec(f).parent / damaged_beside(rec(f))[0]) == b"not json at all", out)

    group("an ideas-given.json or calendar.json that can't be read right now")
    gf = e.studio / "ideas-given.json"
    keep = rd(gf)
    abefore = rd(rec(e.a))
    with blocked(gf):
        code, out = e.ideas("save", "Katie", "--file", e.file({"ideas": [dict(ONE_GOOD, title="While the list is broken")]}))
    case("save while ideas-given.json can't be read: STOP, nothing saved in the kit, the list left as it is",
         code == 1 and "couldn't be read" in out and rd(rec(e.a)) == abefore and rd(gf) == keep, out)
    cf = e.studio / "calendar.json"
    keepc = rd(cf)
    e.ideas("pick", "Katie", "i4")
    abefore = rd(rec(e.a))
    with blocked(cf):
        code, out = e.ideas("place", "Katie", "--how", "soon")
        case("place while calendar.json can't be read: STOP, the kit's ideas unchanged", code == 1 and rd(rec(e.a)) == abefore, out)
        code, out = e.ideas("move", "c1", "--to", "2026-12-12")
        case("move while calendar.json can't be read: STOP", code == 1, out)
    case("...the calendar as it was", rd(cf) == keepc)
    e.ideas("pick", "Katie", "i4", "--off")

    group("(v38 fix round 2) a damaged ideas-given.json, calendar.json, trends.json or ideas-asked.json")
    for name, args in (("ideas-given.json", ("given",)), ("calendar.json", ("calendar",)), ("trends.json", ("trends",))):
        pf = e.studio / name
        keep = rd(pf)
        prevf = pf.with_name(pf.stem + ".prev.json")
        prev = rd(prevf)
        pf.write_text("{\"" + ("posts" if name == "calendar.json" else "given" if name == "ideas-given.json" else "trends") + "\": 7}", encoding="utf-8")
        bad = rd(pf)
        code, out = e.ideas(*args)
        ks = damaged_beside(pf)
        case("%s damaged (its list isn't a list): set aside, %s" % (name, "the version before used" if prev else "started empty"),
             code == 0 and "was damaged" in out and ks and rd(pf.parent / ks[-1]) == bad and (rd(pf) == prev if prev else True), (out[-300:], ks))
        pf.write_bytes(keep)
    af = e.studio / "ideas-asked.json"
    keepa = rd(af)
    af.write_text("[1, 2]", encoding="utf-8")
    code, out = e.ideas("calendar")
    case("ideas-asked.json damaged: set aside (kept), the page and the chat go on", code == 0 and damaged_beside(af), out[-200:])
    if keepa is not None:
        af.write_bytes(keepa)
    else:
        af.unlink()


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
        # (v39) the calendar opens on the whole month, from the Monday on or before its 1st
        case("/calendar-state: the 8 calendar posts, the whole month of December from Monday Nov 30",
             code == 200 and j["first"] == "2026-11-30" and j["month"] == "2026-12" and ids == sorted("c%d" % i for i in range(1, 9)), (code, ids))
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


# ---------- (v38 fix round 2) the posting queue and the calendar together, on an Assistant of their own ----------

def snippet(e, code, *args):
    """Run a few lines of Python against the scripts, in e's scratch Assistant. Returns (exit code, output)."""
    pre = "import sys, json; sys.path.insert(0, %r)\n" % str(SCRIPTS)
    r = subprocess.run([sys.executable, "-c", pre + code] + [str(a) for a in args], capture_output=True, text=True,
                       encoding="utf-8", env=e.env, timeout=180)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def gp(name, status, slot=None, date=None, by=None, pid=None, kit=None):
    x = {"id": pid or "p-" + name.lower(), "kind": "reel", "shoot_name": name, "status": status}
    if slot is not None:
        x["slot"] = slot
    if date:
        x["date"] = date
    if by:
        x["date_by"] = by
    if kit:
        x["kit"] = str(kit)
    return x


def queue_of(e):
    return {x["id"]: x for x in js(e.studio / "posting.json")["pieces"]}


def set_queue(e, pieces, interval=7.0):
    (e.studio / "posting.json").write_text(json.dumps({"pieces": pieces, "interval": interval, "reminded": {}}), encoding="utf-8")


def linked_setup(e):
    """Katie's idea i1, drafted as reel v2, on the calendar (c1, Dec 20); its reel's piece in the queue, ready, held
    on Dec 20 by the calendar; two more ready pieces around it."""
    rec(e.a).write_text(json.dumps({"v": 1, "ideas": [{"id": "i1", "kind": "photos", "title": "Link test", "why": WHY, "photos": [1],
                                                        "draft": {"reel": "v2", "at": "2026-12-01T10:00:00", "by": "claude"}}],
                                    "batches": []}), encoding="utf-8")
    (e.studio / "calendar.json").write_text(json.dumps({"v": 1, "posts": [{"id": "c1", "kit": str(e.a), "idea": "i1", "date": "2026-12-20",
                                                                           "added": "2026-12-01T10:00:00", "how": "one", "by": "page"}]}), encoding="utf-8")
    bid = "kit:katie-maternity-reel-v2"
    set_queue(e, [gp("Alpha", "green", 1, "2026-12-08"), gp("Bravo", "green", 2, "2026-12-20", "calendar", bid, e.a),
                  gp("Charlie", "green", 3, "2026-12-09")])
    return bid


def check_round2(work, port):
    e = Env(Path(work) / "round2")
    e.setup()

    group("(v38 fix round 2) 1. an explicit reorder is not frozen by a day kept from the calendar")
    bid = linked_setup(e)
    code, out = e.run("posting_queue.py", "move", "Bravo", "--to", "1")
    q = queue_of(e)
    # (v16 fix, Nicole Dec 3: only the moved post moves) Bravo shares tomorrow with Alpha; Alpha and Charlie keep their days
    case("move \"Bravo\" --to 1: Bravo is first and down for tomorrow (Alpha's day, shared), the others keep their days, no day kept from the calendar",
         code == 0 and [q[k].get("date") for k in (bid, "p-alpha", "p-charlie")] == ["2026-12-08", "2026-12-08", "2026-12-09"]
         and [q[k]["slot"] for k in (bid, "p-alpha", "p-charlie")] == [1, 2, 3] and "date_by" not in q[bid], (out, q))
    case("...and the calendar's post of that reel follows it (c1 now Dec 8)", js(e.studio / "calendar.json")["posts"][0]["date"] == "2026-12-08",
         js(e.studio / "calendar.json")["posts"])

    bid = linked_setup(e)
    s = Server(e, free_port(port))
    s.start()
    try:
        code, j, _ = s.http("POST", "/posting", {"action": "order", "ids": ["p-charlie", "p-alpha", bid]})
        q = queue_of(e)
        # (v16 fix, Nicole Dec 3) the drag moved Charlie only: it shares tomorrow with Alpha; Bravo keeps its calendar day
        case("the grid's drag (POST /posting order: Charlie, Alpha, Bravo): only Charlie gets a new day (Dec 8), Bravo still held on Dec 20",
             code == 200 and [q[k].get("date") for k in ("p-charlie", "p-alpha", bid)] == ["2026-12-08", "2026-12-08", "2026-12-20"]
             and q[bid].get("date_by") == "calendar", (code, q))
        case("...the calendar's post of Bravo's reel stays on Dec 20",
             js(e.studio / "calendar.json")["posts"][0]["date"] == "2026-12-20", js(e.studio / "calendar.json")["posts"])

        group("(v38 fix round 2) 6 and 8. the post kit's pop-up when only the calendar can't be read; a Copy after an earlier answer")
        kf = e.kit("2026-12-06 Fresh Kit", "Fresh Kit")
        kr = js(kf / ".kit" / "kit.json")
        kr["made"] = datetime.now().isoformat(timespec="seconds")
        (kf / ".kit" / "kit.json").write_text(json.dumps(kr), encoding="utf-8")
        with blocked(e.studio / "calendar.json"):
            code, j, _ = s.http("GET", "/ideas-state?kit=" + quote(kf.name))
        # (v39) the New post kit box asks about ideas now; the post kit page never shows the pop-up by itself
        case("/ideas-state with calendar.json unreadable: 'calendar' said (the ideas are still answered), and no pop-up",
             code == 200 and j and j.get("unreadable") == "calendar" and j.get("ideas") == [] and j.get("popup") is False, (code, j and {k: j.get(k) for k in ("unreadable", "popup")}))
        code, j, _ = s.http("POST", "/ideas", {"action": "popup", "kit": kf.name, "how": "mine"})
        code2, j2, _ = s.http("POST", "/ideas", {"action": "popup", "kit": kf.name, "how": "copy"})
        asked = js(e.studio / "ideas-asked.json") if (e.studio / "ideas-asked.json").exists() else {}
        case("a Copy on a pop-up answered before still starts the \"being made\" sign (ideas-asked.json notes it)",
             code == 200 and code2 == 200 and kf.name in (asked.get("ideas") or {}), asked)
        case("...and the pop-up's first answer is kept", js(rec(kf))["popup"]["how"] == "mine")
    finally:
        s.stop()

    group("(v38 fix round 2) 2. an undated piece never gets a day a calendar-dated one holds; the line follows the dates")
    set_queue(e, [gp("Xray", "green", 1, "2026-12-10", "calendar"), gp("Zulu", "green", 2, "2026-12-09"), gp("Yankee", "yellow")])
    code, out = e.run("posting_queue.py", "ready", "Yankee")
    q = queue_of(e)
    case("ready \"Yankee\": down for Dec 11, not Xray's Dec 10", code == 0 and q["p-yankee"].get("date") == "2026-12-11", (out, q))
    case("...and the line follows the dates: Zulu (Dec 9), Xray (Dec 10), Yankee (Dec 11)",
         [q[k]["slot"] for k in ("p-zulu", "p-xray", "p-yankee")] == [1, 2, 3], {k: (v.get("slot"), v.get("date")) for k, v in q.items()})
    set_queue(e, [gp("Xray", "green", 1, "2026-12-08", "calendar"), gp("Mike", "green", 2, "2026-12-09", "calendar"), gp("Yankee", "yellow")], interval=7.0)
    code, out = e.run("posting_queue.py", "ready", "Yankee")
    q = queue_of(e)
    case("daily, with Dec 8 and Dec 9 held by the calendar: the new piece goes on Dec 10", code == 0 and q["p-yankee"].get("date") == "2026-12-10", q)

    group("(v38 fix round 2) 3. one writer of posting.json at a time, across programs")
    sys.path.insert(0, str(SCRIPTS))
    import this_computer
    set_queue(e, [gp("Hotel", "yellow")])
    released = {}

    def hold(seconds):
        f = open(e.studio / "posting.lock", "a", encoding="utf-8")
        got = this_computer.try_lock(f)
        released["got"] = got
        time.sleep(seconds)
        released["at"] = time.time()
        this_computer.unlock(f)
        f.close()

    t = threading.Thread(target=hold, args=(2.5,))
    t.start()
    time.sleep(0.3)
    code, out = e.run("posting_queue.py", "ready", "Hotel")
    t.join()
    mt = (e.studio / "posting.json").stat().st_mtime
    if released.get("got") is None:
        case("(this computer has no cross-program lock: the wait is not checked)", True)
    else:
        case("posting_queue.py ready, while another program holds the queue's lock: it waits, and saves only after the lock is let go",
             code == 0 and queue_of(e)["p-hotel"]["status"] == "green" and mt >= released["at"] - 0.05, (code, out, mt, released))
    set_queue(e, [gp("Hotel", "yellow")], interval=None)
    t = threading.Thread(target=hold, args=(2.5,))
    t.start()
    time.sleep(0.3)
    code, out = snippet(e, "import words_page as w; print(w.set_rhythm({'text': w.RHYTHMS[0]}))")
    t.join()
    mt = (e.studio / "posting.json").stat().st_mtime
    if released.get("got") is not None:
        case("the rhythm chips (words_page.set_rhythm) wait for the lock too", code == 0 and js(e.studio / "posting.json").get("interval")
             and mt >= released["at"] - 0.05, (code, out))
    srcs = {n: (SCRIPTS / n).read_text(encoding="utf-8") for n in ("words_page.py", "single_posts.py", "bring_older.py", "reminders.py", "posting_queue.py",
                                                                   "canva_kit.py")}
    crp = srcs["canva_kit.py"].split("def refresh_posting(", 1)[1].split("\ndef ", 1)[0]
    case("(round 3) canva_kit's refresh of the posting queue's pictures loads, adds and saves posting.json under queue_lock()",
         "with pq.queue_lock():" in crp and crp.index("with pq.queue_lock():") < crp.index("pq.load()") < crp.index("pq.save(p)"))
    case("words_page, single_posts, bring_older, reminders and canva_kit save posting.json under queue_lock(), never _POSTING_LOCK alone",
         all("with pq._POSTING_LOCK" not in v and "with PQ._POSTING_LOCK" not in v and "with queue._POSTING_LOCK" not in v for v in srcs.values())
         and srcs["words_page.py"].count("pq.queue_lock()") == 2 and "pq.queue_lock()" in srcs["single_posts.py"]
         and "PQ.queue_lock()" in srcs["bring_older.py"] and "queue.queue_lock()" in srcs["reminders.py"]
         # (v39) a reminders round holds the calendar's lock and then the queue's, since calendar posts have reminders too
         and "queue.CAL_AND_QUEUE_LOCK" in srcs["reminders.py"] and "run(_remind_load, _remind_save, CAL_AND_QUEUE_LOCK)" in srcs["posting_queue.py"])
    rk = srcs["posting_queue.py"].split("def refresh_kit_carousel(", 1)[1].split("\ndef ", 1)[0]
    case("...and the posting queue's own refresh of a kit's carousel picture saves under queue_lock() too", "with queue_lock():" in rk)
    code, out = snippet(e, "import posting_queue as pq, reminders as r\n"
                           "for _ in range(3):\n    with pq.QUEUE_LOCK:\n        pass\n"
                           "res = r.run(pq.load, pq.save, pq.QUEUE_LOCK, backend=None)\n"
                           "res = r.run(pq._remind_load, pq._remind_save, pq.CAL_AND_QUEUE_LOCK, backend=None)\n"
                           "with pq.queue_lock():\n    pass\nprint('OK', sorted(res))")
    case("QUEUE_LOCK can be taken again and again (reminders.run's several `with lock:`), and is let go each time", code == 0 and "OK" in out, out[-300:])

    group("(v38 fix round 2) 4. an earlier try's reel is used again only while untouched")
    code, out = e.ideas("save", "Beach", "--file", e.file({"ideas": [
        {"kind": "Photo reel", "feel": "warm", "title": "Untouched reel try", "why": WHY, "photos": [1, 2, 3]},
        {"kind": "Photo reel", "feel": "warm", "title": "Touched reel try", "why": WHY, "photos": [4, 5, 6]},
        {"kind": "Photo reel", "feel": "warm", "title": "Song reel try", "why": WHY, "photos": [7, 8, 9]}]}))
    mk = ("import reel_page, ideas, arrange\nfrom pathlib import Path\nkit = arrange.kit_by_name(sys.argv[1])\n"
          "code, out = reel_page.version_from_page({'op': 'new', 'name': sys.argv[3], 'kind': 'photos', 'kit': kit.name})\n"
          "vid = out['current']\nrev = int(reel_page.load(kit).get('rev') or 0)\n"
          "with arrange.locked(ideas.lock_of(kit)):\n    r = ideas.load_ideas(kit)\n"
          "    x = next(y for y in r['ideas'] if y['id'] == sys.argv[2])\n"
          "    x['drafting'] = {'reel': vid, 'reel_rev': rev, 'reel_print': getattr(ideas, '_reel_print', lambda k, v: None)(kit, vid)}\n"
          "    ideas.save_ideas(kit, r)\n"
          "print(vid)\n")
    code, out = snippet(e, mk, KIT_B, "i1", "Earlier try one")
    v1 = out.strip().splitlines()[-1]
    code, out = e.ideas("draft", "Beach", "--idea", "i1", "--photos", "1,2,3")
    d1 = js(rec(e.b))["ideas"][0].get("draft") or {}
    case("untouched since: the earlier try's reel is the draft (no second reel)", code == 0 and d1.get("reel") == v1, (out, d1, v1))
    code, out = snippet(e, mk, KIT_B, "i2", "Earlier try two")
    v2 = out.strip().splitlines()[-1]
    rp = e.b / ".kit" / "reel-page.json"
    rr = js(rp)
    rr["rev"] = int(rr.get("rev") or 0) + 1                # saved since by something else, its own choices with it
    ent = next(v for v in rr["versions"] if v["id"] == v2)
    (rr if rr.get("current") == v2 else ent.setdefault("data", {})).setdefault("saved", {})["vibe"] = "calm"
    rp.write_text(json.dumps(rr), encoding="utf-8")
    code, out = e.ideas("draft", "Beach", "--idea", "i2", "--photos", "1,2,3")
    d2 = js(rec(e.b))["ideas"][1].get("draft") or {}
    names = [v["name"] for v in js(rp).get("versions") or []]
    case("touched since (its own choices saved again): a new reel, the earlier one kept and said so", code == 0 and d2.get("reel") not in (None, v2)
         and "Earlier try two" in names and "is kept as it was" in out, (out, d2, names))
    code, out = snippet(e, mk, KIT_B, "i3", "Earlier try three")
    v3 = out.strip().splitlines()[-1]
    rr = js(rp)
    ent = next(v for v in rr["versions"] if v["id"] == v3)
    tgt = rr if rr.get("current") == v3 else ent.setdefault("data", {})
    tgt.setdefault("saved", {})["song"] = "s1"             # a song of theirs, the counter not moved
    rp.write_text(json.dumps(rr), encoding="utf-8")
    code, out = e.ideas("draft", "Beach", "--idea", "i3", "--photos", "1,2,3")
    d3 = js(rec(e.b))["ideas"][2].get("draft") or {}
    case("a song picked on it: a new reel, the earlier one kept", code == 0 and d3.get("reel") not in (None, v3) and "is kept as it was" in out, (out, d3))

    group("(v38 fix round 2) 5. a post can be moved any distance ahead (only a past day is refused)")
    linked_setup(e)
    code, out = e.ideas("move", "c1", "--to", "2027-05-03")
    case("move c1 to May 3, 2027 (21 weeks ahead): moved", code == 0 and js(e.studio / "calendar.json")["posts"][0]["date"] == "2027-05-03", out)
    code, out = e.ideas("move", "c1", "--to", "2026-12-01")
    case("...a day gone by is still refused", code == 1, out)

    group("(v38 fix round 2) 10. a clip reel has clips when any chosen list has one, or the reel holds clips, open or not")
    mom = {"id": "m1-abcdef", "video": "a.mov", "start": 0, "end": 2}
    (e.c / ".kit" / "reel-page.json").write_text(json.dumps({"v": 1, "rev": 3, "current": "v1", "saved": {"sel": {}}, "moments": [],
        "versions": [{"id": "v1", "name": "Reel 1"},
                     {"id": "v2", "name": "Clips held", "data": {"saved": {"sel": {}}, "moments": [mom]}},
                     {"id": "v3", "name": "Empty lists", "data": {"saved": {"sel": {"broll": [], "first": []}}, "moments": []}},
                     {"id": "v4", "name": "Chosen", "data": {"saved": {"sel": {"broll": ["m1-abcdef"]}}, "moments": []}}]}), encoding="utf-8")
    code, out = snippet(e, "import ideas, arrange\nk = arrange.kit_by_name(sys.argv[1])\n"
                           "print(json.dumps({v: r['clips'] for v, r in ideas._reels_of(k, {}).items()}))", KIT_C)
    try:
        cl = json.loads(out.strip().splitlines()[-1])
    except (ValueError, IndexError):
        cl = {}
    case("a reel that isn't open but holds a clip: clips", cl.get("v2") is True, out[-300:])
    case("chosen lists that are all empty: no clips", cl.get("v3") is False, cl)
    case("a chosen list with a clip in it: clips; the open reel with none: no clips", cl.get("v4") is True and cl.get("v1") is False, cl)

    group("(v38 fix round 2) 12. a library clip's cover mark follows the video")
    code, out = snippet(e, "import single_posts as sp\nfrom pathlib import Path\nhome = Path(sys.argv[1])\n"
                           "f = home / 'Footage' / 'Shoot A' / 'clip.mov'\nf.parent.mkdir(parents=True, exist_ok=True)\nf.write_bytes(b'x' * 100)\n"
                           "sp._cover_source = lambda kit, post: ('clip', home, 'Footage/Shoot A/clip.mov', 0, 1)\n"
                           "a = sp._cover(home, {'id': 's1'})\nf.write_bytes(b'y' * 300)\nb = sp._cover(home, {'id': 's1'})\nprint(json.dumps([a, b]))",
                        e.work / "libhome")
    try:
        a, b = json.loads(out.strip().splitlines()[-1])
    except (ValueError, IndexError):
        a = b = None
    case("a clip found only the library's way: its cover's address changes when the video changes", a and b and a != b, out[-300:])


def check_round3(work, port):
    """(v38 fix round 3) the review's findings: a rhythm change after a drag, an earlier reel told by its own data, a damaged
    record whose copy can't be kept."""
    e = Env(Path(work) / "round3")
    e.setup()

    group("(v38 fix round 3) 1. after a move or a drag, a new rhythm leaves the queue and the calendar on the same day")
    bid = linked_setup(e)
    code, out = e.run("posting_queue.py", "move", "Bravo", "--to", "3")   # (v16 fix) 3: Bravo was 2 already, and a move to where it is changes nothing
    before = queue_of(e)[bid].get("date")
    code, out = e.run("posting_queue.py", "interval", "2 a week")
    q, cal = queue_of(e), js(e.studio / "calendar.json")["posts"][0]
    case("move \"Bravo\" --to 3, then interval \"2 a week\": Bravo's day changed with the rhythm, and its calendar post is on that day",
         code == 0 and q[bid].get("date") and q[bid].get("date") != before and cal["date"] == q[bid]["date"], (before, q[bid], cal))
    bid = linked_setup(e)
    pj = js(e.studio / "posting.json")
    pj["interval"] = None
    (e.studio / "posting.json").write_text(json.dumps(pj), encoding="utf-8")
    s = Server(e, free_port(port))
    s.start()
    try:
        code, j, _ = s.http("POST", "/posting", {"action": "order", "ids": ["p-charlie", "p-alpha", bid]})
    finally:
        s.stop()
    code2, out2 = snippet(e, "import words_page as w; print(w.set_rhythm({'text': '3 a week'}))")
    q, cal = queue_of(e), js(e.studio / "calendar.json")["posts"][0]
    case("the grid's drag with no rhythm, then the rhythm chips (words_page.set_rhythm): Bravo's queue day and its calendar post agree",
         code == 200 and code2 == 0 and js(e.studio / "posting.json").get("interval") and q[bid].get("date") and cal["date"] == q[bid]["date"],
         (code, out2[-200:], q[bid], cal))

    group("(v38 fix round 3) 2. an earlier try's reel is told untouched by its own data, not the record's counter")
    code, out = e.ideas("save", "Beach", "--file", e.file({"ideas": [
        {"kind": "Photo reel", "feel": "warm", "title": "Their clip try", "why": WHY, "photos": [1, 2, 3]},
        {"kind": "Photo reel", "feel": "warm", "title": "Other reel saved try", "why": WHY, "photos": [4, 5, 6]},
        {"kind": "Photo reel", "feel": "warm", "title": "Own data changed try", "why": WHY, "photos": [7, 8, 9]}]}))
    mk = ("import reel_page, ideas, arrange\nkit = arrange.kit_by_name(sys.argv[1])\n"
          "code, out = reel_page.version_from_page({'op': 'new', 'name': sys.argv[3], 'kind': 'photos', 'kit': kit.name})\n"
          "vid = out['current']\nrev = int(reel_page.load(kit).get('rev') or 0)\n"
          "fp = getattr(ideas, '_reel_print', lambda k, v: None)(kit, vid)\n"
          "with arrange.locked(ideas.lock_of(kit)):\n    r = ideas.load_ideas(kit)\n"
          "    x = next(y for y in r['ideas'] if y['id'] == sys.argv[2])\n    x['drafting'] = {'reel': vid, 'reel_rev': rev, 'reel_print': fp}\n"
          "    ideas.save_ideas(kit, r)\n"
          "if sys.argv[4] == 'you':\n"       # what POST /reel-moment add saves: a clip of theirs, the counter NOT moved
          "    rec = reel_page.load(kit)\n"
          "    rec['moments'] = [{'id': 'u1-abcdef', 'video': 'a.mov', 'start': 1.0, 'end': 3.5, 'by': 'you', 'set': True, 'keep': True, 'label': 'Their trim'}]\n"
          "    rec['moments_at'] = 1.0\n    with arrange.locked(reel_page.lock_path(kit)):\n        reel_page.save(kit, rec)\n"
          "elif sys.argv[4] == 'other':\n"   # another reel started and saved: the record's counter moves, this reel's data does not
          "    reel_page.version_from_page({'op': 'new', 'name': 'Another reel ' + sys.argv[2], 'kind': 'photos', 'kit': kit.name})\n"
          "elif sys.argv[4] == 'own':\n"     # this reel's own choice changed, the counter NOT moved
          "    rec = reel_page.load(kit)\n    rec.setdefault('saved', {})['vibe'] = 'calm'\n"
          "    with arrange.locked(reel_page.lock_path(kit)):\n        reel_page.save(kit, rec)\n"
          "print(vid, rev, int(reel_page.load(kit).get('rev') or 0))\n")
    rp = e.b / ".kit" / "reel-page.json"
    code, out = snippet(e, mk, KIT_B, "i1", "Their clip earlier", "you")
    v1 = out.strip().split()[0] if out.strip() else None
    code, out = e.ideas("draft", "Beach", "--idea", "i1", "--photos", "1,2,3")
    d = js(rec(e.b))["ideas"][0].get("draft") or {}
    case("a clip of theirs (by you, set) added with the record's counter unmoved: a new reel, the earlier one kept and said so",
         code == 0 and d.get("reel") not in (None, v1) and "is kept as it was" in out, (out[-300:], d, v1))
    code, out = snippet(e, mk, KIT_B, "i2", "Other saved earlier", "other")
    v2 = out.strip().split()[0] if out.strip() else None
    moved = out.strip().split()[1:3] if out.strip() else []
    code, out = e.ideas("draft", "Beach", "--idea", "i2", "--photos", "1,2,3")
    d = js(rec(e.b))["ideas"][1].get("draft") or {}
    case("another reel saved since (the record's counter moved, this reel untouched): the earlier reel is the draft",
         code == 0 and len(moved) == 2 and moved[0] != moved[1] and d.get("reel") == v2, (out[-300:], d, v2, moved))
    case("...and the words don't call it a new reel", "a new reel" not in out and "the reel an earlier try started for it" in out, out[-300:])
    code, out = snippet(e, mk, KIT_B, "i3", "Own changed earlier", "own")
    v3 = out.strip().split()[0] if out.strip() else None
    code, out = e.ideas("draft", "Beach", "--idea", "i3", "--photos", "1,2,3")
    d = js(rec(e.b))["ideas"][2].get("draft") or {}
    case("that reel's own choice changed (the counter unmoved): a new reel, the earlier one kept",
         code == 0 and d.get("reel") not in (None, v3) and "is kept as it was" in out, (out[-300:], d, v3))

    group("(v38 fix round 3) 4. a damaged record whose copy can't be kept aside is left exactly as it is")
    bad = b'{"v": 1, "ideas": [ damaged'
    rec(e.c).write_bytes(bad)
    (e.c / ".kit" / "ideas.prev.json").write_text(json.dumps({"v": 1, "ideas": [], "batches": []}), encoding="utf-8")
    code, out = snippet(e, "import ideas, arrange, this_computer\nthis_computer.rename_new = lambda a, b: False\n"
                           "k = arrange.kit_by_name(sys.argv[1])\n"
                           "try:\n    ideas.load_ideas(k)\n    print('LOADED')\nexcept ideas.Unreadable:\n    print('UNREADABLE')\n", KIT_C)
    left = sorted(n.name for n in (e.c / ".kit").iterdir() if "damaged" in n.name or n.name.endswith(".tmp"))
    case("no name for the kept copy could be made: Unreadable, ideas.json not replaced, no scratch copy left",
         "UNREADABLE" in out and rd(rec(e.c)) == bad and not left, (out[-300:], rd(rec(e.c))[:60], left))


# ---------- (v38 fix round 4) ours (v38 fix) ----------

def talk_data(e, vid):  # ours (v38 fix)
    """That talking reel's own fields in Beach, as JSON."""  # ours (v38 fix)
    code, out = snippet(e, "import talking_rec as TR, reels, arrange\nkit = arrange.kit_by_name(sys.argv[1])\n"  # ours (v38 fix)
                           "print(json.dumps(reels.data_of(TR._slim(kit), sys.argv[2], TR.TALK_LIVE, TR.TALK_FIRST)))", KIT_B, vid)  # ours (v38 fix)
    try:  # ours (v38 fix)
        return json.loads(out.strip().splitlines()[-1])  # ours (v38 fix)
    except (ValueError, IndexError):  # ours (v38 fix)
        return {"unread": out[-200:]}  # ours (v38 fix)


def check_round4(work, port):  # ours (v38 fix)
    """(v38 fix round 4) an earlier try's talking reel is used again only while untouched; a reel back in line after its
    calendar day went by takes the calendar with it; the calendar follows the queue as it is now; the marks."""  # ours (v38 fix)
    e = Env(Path(work) / "round4")  # ours (v38 fix)
    e.setup()  # ours (v38 fix)

    group("(v38 fix round 4) 1. an earlier try's talking reel is used again only while nothing has touched it")  # ours (v38 fix)
    code, out = e.ideas("save", "Beach", "--file", e.file({"ideas": [  # ours (v38 fix)
        {"kind": "Talking reel", "feel": "warm", "title": "Touched talk try", "why": WHY, "photos": [1, 2, 3]},  # ours (v38 fix)
        {"kind": "Talking reel", "feel": "warm", "title": "Old claim talk try", "why": WHY, "photos": [4, 5, 6]},  # ours (v38 fix)
        {"kind": "Talking reel", "feel": "warm", "title": "Untouched talk try", "why": WHY, "photos": [7, 8, 9]},  # ours (v38 fix)
        {"kind": "Talking reel", "feel": "warm", "title": "Video talk try", "why": WHY, "photos": [10, 11, 12]}]}))  # ours (v38 fix)
    mk = ("import talking_rec as TR, ideas, arrange\nkit = arrange.kit_by_name(sys.argv[1])\n"  # ours (v38 fix)
          "code, out = TR.version_op(kit, {'op': 'new', 'name': sys.argv[3]})\nvid = out['current']\n"  # ours (v38 fix)
          "fp = getattr(ideas, '_talk_print', lambda k, v: None)(kit, vid)\n"  # ours (v38 fix)
          "with arrange.locked(ideas.lock_of(kit)):\n    r = ideas.load_ideas(kit)\n"  # ours (v38 fix)
          "    x = next(y for y in r['ideas'] if y['id'] == sys.argv[2])\n"  # ours (v38 fix)
          "    x['drafting'] = {'talk': vid} if sys.argv[4] == 'old' else {'talk': vid, 'talk_print': fp}\n"  # ours (v38 fix)
          "    ideas.save_ideas(kit, r)\n"  # ours (v38 fix)
          "if sys.argv[4] == 'touched':\n"  # ours (v38 fix): their own video and their own way of placing photos
          "    TR.change(kit, lambda rec: rec.update(photo_mode='me', video='mine.mov'))\n"  # ours (v38 fix)
          "elif sys.argv[4] == 'other':\n"  # ours (v38 fix): another talking reel started and saved: the counter moves, this reel's data doesn't
          "    TR.version_op(kit, {'op': 'new', 'name': 'Another talk ' + sys.argv[2]})\n"  # ours (v38 fix)
          "print(vid)\n")  # ours (v38 fix)
    code, out = snippet(e, mk, KIT_B, "i1", "Touched earlier", "touched")  # ours (v38 fix)
    v1 = out.strip().split()[-1] if out.strip() else None  # ours (v38 fix)
    code, out = e.ideas("draft", "Beach", "--idea", "i1", "--photos", "1,2,3")  # ours (v38 fix)
    d = js(rec(e.b))["ideas"][0].get("draft") or {}  # ours (v38 fix)
    case("an earlier talking reel given their video and \"me\" since: a new talking reel, the earlier one kept and said so",  # ours (v38 fix)
         code == 0 and d.get("talk") not in (None, v1) and "is kept as it was" in out and "a new talking reel" in out, (out[-300:], d, v1))  # ours (v38 fix)
    t1 = talk_data(e, v1)  # ours (v38 fix)
    case("...and that earlier talking reel is exactly as they left it (their video, \"me\", no idea's photos written in)",  # ours (v38 fix)
         t1.get("video") == "mine.mov" and t1.get("photo_mode") == "me" and not t1.get("idea_photos") and not t1.get("idea"), t1)  # ours (v38 fix)
    code, out = snippet(e, mk, KIT_B, "i2", "Old claim earlier", "old")  # ours (v38 fix)
    v2 = out.strip().split()[-1] if out.strip() else None  # ours (v38 fix)
    code, out = e.ideas("draft", "Beach", "--idea", "i2", "--photos", "1,2,3")  # ours (v38 fix)
    d = js(rec(e.b))["ideas"][1].get("draft") or {}  # ours (v38 fix)
    case("a claim from before the fingerprint (no talk_print): a new talking reel, the earlier one kept",  # ours (v38 fix)
         code == 0 and d.get("talk") not in (None, v2) and "is kept as it was" in out, (out[-300:], d, v2))  # ours (v38 fix)
    code, out = snippet(e, mk, KIT_B, "i3", "Untouched earlier", "other")  # ours (v38 fix)
    v3 = out.strip().split()[-1] if out.strip() else None  # ours (v38 fix)
    code, out = e.ideas("draft", "Beach", "--idea", "i3", "--photos", "1,2,3")  # ours (v38 fix)
    d = js(rec(e.b))["ideas"][2].get("draft") or {}  # ours (v38 fix)
    case("an earlier talking reel untouched (only another talking reel saved since): it is the draft, not called new",  # ours (v38 fix)
         code == 0 and d.get("talk") == v3 and "the talking reel an earlier try started for it" in out and "a new talking reel" not in out, (out[-300:], d, v3))  # ours (v38 fix)
    case("...and it says they film it first (it has no video yet)", "(they film it first)" in out, out[-300:])  # ours (v38 fix)
    code, out = snippet(e, "import ideas, talking_rec as TR, arrange\nkit = arrange.kit_by_name(sys.argv[1])\n"  # ours (v38 fix)
                           "orig = TR.change\nTR.change = lambda k, fn, **kw: dict(orig(k, fn, **kw), video='mine.mov')\n"  # ours (v38 fix): a talking reel that has its video
                           "ok, words = ideas.make_draft(kit, 'i4', '1,2,3')\nprint(ok, words)\n", KIT_B)  # ours (v38 fix)
    case("a talking reel that already has its video: \"(they film it first)\" is not said",  # ours (v38 fix)
         "True DRAFT" in out and "film it first" not in out, out[-300:])  # ours (v38 fix)

    group("(v38 fix round 4) 2. a reel back in line after its calendar day went by: the calendar's post follows it")  # ours (v38 fix)
    later = "2026-12-22"  # ours (v38 fix): two days after c1's Dec 20
    bid = linked_setup(e)  # ours (v38 fix)
    e.run("posting_queue.py", "unready", "Bravo")  # ours (v38 fix)
    code, out = e.run("posting_queue.py", "ready", "Bravo", today=later)  # ours (v38 fix)
    q, cal = queue_of(e), js(e.studio / "calendar.json")["posts"][0]  # ours (v38 fix)
    case("ready \"Bravo\" from the chat after Dec 20: its queue day and its calendar post agree",  # ours (v38 fix)
         code == 0 and q[bid].get("status") == "green" and q[bid].get("date") and cal["date"] == q[bid]["date"], (out[-200:], q[bid], cal))  # ours (v38 fix)
    bid = linked_setup(e)  # ours (v38 fix)
    e.run("posting_queue.py", "posted", "Bravo")  # ours (v38 fix)
    code, out = e.run("posting_queue.py", "unposted", "Bravo", today=later)  # ours (v38 fix)
    q, cal = queue_of(e), js(e.studio / "calendar.json")["posts"][0]  # ours (v38 fix)
    case("unposted \"Bravo\" from the chat after Dec 20: its queue day and its calendar post agree",  # ours (v38 fix)
         code == 0 and q[bid].get("status") == "green" and q[bid].get("date") and cal["date"] == q[bid]["date"], (out[-200:], q[bid], cal))  # ours (v38 fix)

    class Later:  # ours (v38 fix): the page server, its day after Dec 20
        env = dict(e.env, STUDIO_TODAY=later)  # ours (v38 fix)
    s = Server(Later, free_port(port))  # ours (v38 fix)
    s.start()  # ours (v38 fix)
    try:  # ours (v38 fix)
        bid = linked_setup(e)  # ours (v38 fix)
        e.run("posting_queue.py", "unready", "Bravo")  # ours (v38 fix)
        code, j, _ = s.http("POST", "/posting", {"action": "ready", "id": bid})  # ours (v38 fix)
        q, cal = queue_of(e), js(e.studio / "calendar.json")["posts"][0]  # ours (v38 fix)
        case("the page's Ready to post after Dec 20: its queue day and its calendar post agree",  # ours (v38 fix)
             code == 200 and q[bid].get("status") == "green" and q[bid].get("date") and cal["date"] == q[bid]["date"], (code, q[bid], cal))  # ours (v38 fix)
        bid = linked_setup(e)  # ours (v38 fix)
        e.run("posting_queue.py", "posted", "Bravo")  # ours (v38 fix)
        code, j, _ = s.http("POST", "/posting", {"action": "unposted", "id": bid})  # ours (v38 fix)
        q, cal = queue_of(e), js(e.studio / "calendar.json")["posts"][0]  # ours (v38 fix)
        case("the page's back to Not posted after Dec 20: its queue day and its calendar post agree",  # ours (v38 fix)
             code == 200 and q[bid].get("status") == "green" and q[bid].get("date") and cal["date"] == q[bid]["date"], (code, q[bid], cal))  # ours (v38 fix)
    finally:  # ours (v38 fix)
        s.stop()  # ours (v38 fix)

    group("(v38 fix round 4) 3. the calendar follows the queue as it is now, read under the queue's lock")  # ours (v38 fix)
    bid = linked_setup(e)  # ours (v38 fix)
    code, out = snippet(e, "import ideas, posting_queue as pq\np = pq.load()\n"  # ours (v38 fix): a copy one step behind
                           "next(x for x in p['pieces'] if x['id'] == sys.argv[1])['date'] = '2026-12-15'\n"  # ours (v38 fix)
                           "ideas.follow_queue(p)\nprint('done')", bid)  # ours (v38 fix)
    cal = js(e.studio / "calendar.json")["posts"][0]  # ours (v38 fix)
    case("follow_queue handed a stale copy (Bravo Dec 15, the queue says Dec 20): the calendar stays on the queue's Dec 20",  # ours (v38 fix)
         "done" in out and cal["date"] == "2026-12-20", (out[-200:], cal))  # ours (v38 fix)
    sys.path.insert(0, str(SCRIPTS))  # ours (v38 fix)
    import this_computer  # ours (v38 fix)
    bid = linked_setup(e)  # ours (v38 fix)
    held = {}  # ours (v38 fix)

    def hold():  # ours (v38 fix): another writer holds the queue, and changes Bravo's day before letting go
        f = open(e.studio / "posting.lock", "a", encoding="utf-8")  # ours (v38 fix)
        held["got"] = this_computer.try_lock(f)  # ours (v38 fix)
        time.sleep(1.5)  # ours (v38 fix)
        pj = js(e.studio / "posting.json")  # ours (v38 fix)
        for x in pj["pieces"]:  # ours (v38 fix)
            if x["id"] == bid:  # ours (v38 fix)
                x["date"] = "2026-12-18"  # ours (v38 fix)
        (e.studio / "posting.json").write_text(json.dumps(pj), encoding="utf-8")  # ours (v38 fix)
        this_computer.unlock(f)  # ours (v38 fix)
        f.close()  # ours (v38 fix)

    t = threading.Thread(target=hold)  # ours (v38 fix)
    t.start()  # ours (v38 fix)
    time.sleep(0.3)  # ours (v38 fix)
    code, out = snippet(e, "import ideas, posting_queue as pq\np = pq.load()\nideas.follow_queue(p)\nprint('done')")  # ours (v38 fix)
    t.join()  # ours (v38 fix)
    cal = js(e.studio / "calendar.json")["posts"][0]  # ours (v38 fix)
    if held.get("got") is None:  # ours (v38 fix)
        case("(no cross-program lock on this computer: the wait isn't checked)", True)  # ours (v38 fix)
    else:  # ours (v38 fix)
        case("follow_queue while another program holds the queue: it waits, then follows the queue as that one left it (Dec 18)",  # ours (v38 fix)
             "done" in out and cal["date"] == "2026-12-18", (out[-200:], cal, held))  # ours (v38 fix)

    group("(v38 fix round 4) 4. the round-3 lines carry their mark")  # ours (v38 fix)
    src = (SCRIPTS / "ideas.py").read_text(encoding="utf-8").splitlines()  # ours (v38 fix)
    want = ("its whole voice to be covered by the clips", "set to Cuts and visuals with these photos",  # ours (v38 fix)
            "the reel an earlier try started for it, \\\"\" if reused", "_reel_untouched(kit, old[\"id\"]")  # ours (v38 fix)
    for w in want:  # ours (v38 fix)
        hits = [l for l in src if w in l and not l.lstrip().startswith(("#", "\"\"\""))]  # ours (v38 fix)
        case("ideas.py: the line with %s is marked \"# ours (v38 fix)\"" % w[:40], bool(hits) and all("# ours (v38 fix)" in l for l in hits), hits[:2])  # ours (v38 fix)



def check_round5(work):  # ours (v38 fix)
    """(v38 fix round 5) Add to my queue (the post kit, the reel page, the words page: words_page.add_to_queue) on a drafted
    reel whose calendar day went by leaves the queue and the calendar on the same day."""  # ours (v38 fix)
    import time  # ours (v38 fix)
    e = Env(Path(work) / "round5")  # ours (v38 fix)
    e.setup()  # ours (v38 fix)
    group("(v38 fix round 5) Add to my queue keeps the calendar post on the queue's day")  # ours (v38 fix)
    bid = linked_setup(e)  # ours (v38 fix)
    e.run("reel_page.py", "reels", e.a.name, "--new", "--name", "Reel 2")  # ours (v38 fix)
    rp = e.a / ".kit" / "reel-page.json"  # ours (v38 fix)
    rr = json.loads(rp.read_text(encoding="utf-8"))  # ours (v38 fix)
    rr.setdefault("made", []).append({"project": "Katie reel 2", "picks": "1,2", "vibe": "beat", "footage": None,  # ours (v38 fix)
                                      "version": "v2", "when": time.time()})  # ours (v38 fix)
    rp.write_text(json.dumps(rr), encoding="utf-8")  # ours (v38 fix)
    e.run("posting_queue.py", "unready", "Bravo")  # ours (v38 fix)
    code = ("import sys; sys.path.insert(0, %r)\n" % str(SCRIPTS)) + (  # ours (v38 fix)
        "import words_page as w\nfrom pathlib import Path\n"  # ours (v38 fix)
        "print(w.add_to_queue({'kit': Path(sys.argv[1]).name, 'piece': 'reel', 'reel': 'v2'})[0])\n")  # ours (v38 fix)
    r = subprocess.run([sys.executable, "-c", code, str(e.a)], capture_output=True, text=True, encoding="utf-8",  # ours (v38 fix)
                       errors="replace", env=dict(e.env, STUDIO_TODAY="2026-12-22"))  # ours (v38 fix)
    case("Add to my queue answered 200", r.stdout.strip().endswith("200"), r.stdout[-300:] + r.stderr[-300:])  # ours (v38 fix)
    q = queue_of(e)  # ours (v38 fix)
    cal = js(e.studio / "calendar.json")["posts"][0]["date"]  # ours (v38 fix)
    case("the queue and the calendar are on the same day afterwards", q[bid].get("date") == cal,  # ours (v38 fix)
         "queue %s, calendar %s" % (q[bid].get("date"), cal))  # ours (v38 fix)

def r6_setup(e):  # ours (v16 fix)
    """ours (v16 fix) Five ready posts, daily, today Mon Dec 7. Katie's ideas i1, i2, i3 drafted as reels v2, v3, v4, each on
    the calendar (c1, c2, c3). Quebec (reel v2) and Sierra (reel v3) are held by the calendar; Tango (reel v4) is not.
    c2 is on Dec 14 while Sierra's queue day is Dec 15 (an odd record): a drag of another post must leave it alone."""
    rec(e.a).write_text(json.dumps({"v": 1, "ideas": [  # ours (v16 fix)
        {"id": "i%d" % n, "kind": "photos", "title": "Round six %d" % n, "why": WHY, "photos": [n],  # ours (v16 fix)
         "draft": {"reel": "v%d" % (n + 1), "at": "2026-12-01T10:00:00", "by": "claude"}} for n in (1, 2, 3)],  # ours (v16 fix)
        "batches": []}), encoding="utf-8")  # ours (v16 fix)
    (e.studio / "calendar.json").write_text(json.dumps({"v": 1, "posts": [  # ours (v16 fix)
        {"id": "c%d" % n, "kit": str(e.a), "idea": "i%d" % n, "date": d, "added": "2026-12-01T10:00:00", "how": "one", "by": "page"}  # ours (v16 fix)
        for n, d in ((1, "2026-12-10"), (2, "2026-12-14"), (3, "2026-12-18"))]}), encoding="utf-8")  # ours (v16 fix)
    ids = {"q": "kit:katie-maternity-reel-v2", "s": "kit:katie-maternity-reel-v3", "t": "kit:katie-maternity-reel-v4"}  # ours (v16 fix)
    set_queue(e, [gp("Papa", "green", 1, "2026-12-08"),  # ours (v16 fix)
                  gp("Quebec", "green", 2, "2026-12-10", "calendar", ids["q"], e.a),  # ours (v16 fix)
                  gp("Romeo", "green", 3, "2026-12-12"),  # ours (v16 fix)
                  gp("Sierra", "green", 4, "2026-12-15", "calendar", ids["s"], e.a),  # ours (v16 fix)
                  gp("Tango", "green", 5, "2026-12-18", None, ids["t"], e.a)])  # ours (v16 fix)
    return dict(ids, p="p-papa", r="p-romeo")  # ours (v16 fix)


def r6_line(e):  # ours (v16 fix)
    """ours (v16 fix) The ready posts in line order: [(id, date, date_by)]."""
    g = sorted((x for x in queue_of(e).values() if x["status"] == "green"), key=lambda x: x["slot"])  # ours (v16 fix)
    return [(x["id"], x.get("date"), x.get("date_by")) for x in g]  # ours (v16 fix)


def r6_cal(e):  # ours (v16 fix)
    return {c["id"]: c["date"] for c in js(e.studio / "calendar.json")["posts"]}  # ours (v16 fix)


def r6_ascending(line):  # ours (v16 fix)
    days = [d for _, d, _ in line]  # ours (v16 fix)
    return all(d for d in days) and days == sorted(days)  # ours (v16 fix)


def check_round6(work, port):  # ours (v16 fix)
    """ours (v16 fix) Nicole, Dec 3: "we only want the post you dragged to move. dont move anything else." A drag on the
    grid (POST /posting order) and "move ... --to N" from the chat give the moved post a new day and leave every other
    post's day (and a day held by the calendar) exactly as it was; only the moved post's calendar post follows."""
    e = Env(Path(work) / "round6")  # ours (v16 fix)
    e.setup()  # ours (v16 fix)
    I = r6_setup(e)  # ours (v16 fix)
    base = {i: (d, b) for i, d, b in r6_line(e)}  # ours (v16 fix)
    s = Server(e, free_port(port))  # ours (v16 fix)
    s.start()  # ours (v16 fix)
    try:  # ours (v16 fix)
        group("(v16 fix) a drag moves only the dragged post")  # ours (v16 fix)
        cal0 = r6_cal(e)  # ours (v16 fix)
        code, j, _ = s.http("POST", "/posting", {"action": "order", "moved": I["t"],  # ours (v16 fix)
                                                 "ids": [I["p"], I["t"], I["q"], I["r"], I["s"]]})  # ours (v16 fix)
        line, cal = r6_line(e), r6_cal(e)  # ours (v16 fix)
        got = {i: (d, b) for i, d, b in line}  # ours (v16 fix)
        case("Tango dragged between Papa (Dec 8) and Quebec (Dec 10, held by the calendar): Tango on Dec 9, every other post keeps "  # ours (v16 fix)
             "its exact day, and Quebec and Sierra stay held by the calendar",  # ours (v16 fix)
             code == 200 and got[I["t"]] == ("2026-12-09", None) and all(got[k] == base[k] for k in base if k != I["t"]), (code, line))  # ours (v16 fix)
        case("...the line follows the dates (Papa, Tango, Quebec, Romeo, Sierra); Tango's calendar post follows it (c3 on Dec 9) "  # ours (v16 fix)
             "and no other calendar post changes (c2 stays on Dec 14)",  # ours (v16 fix)
             [i for i, _, _ in line] == [I["p"], I["t"], I["q"], I["r"], I["s"]] and r6_ascending(line)  # ours (v16 fix)
             and cal == dict(cal0, c3="2026-12-09"), (line, cal))  # ours (v16 fix)

        group("(v16 fix) dragged to the front when the first post is tomorrow: it shares tomorrow, nobody moves")  # ours (v16 fix)
        r6_setup(e)  # ours (v16 fix)
        code, j, _ = s.http("POST", "/posting", {"action": "order", "moved": I["r"],  # ours (v16 fix)
                                                 "ids": [I["r"], I["p"], I["q"], I["s"], I["t"]]})  # ours (v16 fix)
        line = r6_line(e)  # ours (v16 fix)
        got = {i: (d, b) for i, d, b in line}  # ours (v16 fix)
        case("Romeo to the front: down for Dec 8 (Papa's day, shared), first in line; every other post keeps its day, the line "  # ours (v16 fix)
             "ascending by date",  # ours (v16 fix)
             code == 200 and got[I["r"]] == ("2026-12-08", None) and line[0][0] == I["r"] and line[1][0] == I["p"]  # ours (v16 fix)
             and all(got[k] == base[k] for k in base if k != I["r"]) and r6_ascending(line), (code, line))  # ours (v16 fix)
        case("...the calendar is untouched (Romeo has no calendar post)", r6_cal(e) == cal0, r6_cal(e))  # ours (v16 fix)

        group("(v16 fix) dragged to the end")  # ours (v16 fix)
        r6_setup(e)  # ours (v16 fix)
        code, j, _ = s.http("POST", "/posting", {"action": "order", "moved": I["p"],  # ours (v16 fix)
                                                 "ids": [I["q"], I["r"], I["s"], I["t"], I["p"]]})  # ours (v16 fix)
        line = r6_line(e)  # ours (v16 fix)
        got = {i: (d, b) for i, d, b in line}  # ours (v16 fix)
        case("Papa to the end: down for Dec 19, the day after Tango, last in line",  # ours (v16 fix)
             code == 200 and got[I["p"]] == ("2026-12-19", None) and line[-1][0] == I["p"], (code, line))  # ours (v16 fix)
        case("...every other post keeps its day, the line ascending by date, the calendar untouched",  # ours (v16 fix)
             all(got[k] == base[k] for k in base if k != I["p"]) and r6_ascending(line) and r6_cal(e) == cal0, (line, r6_cal(e)))  # ours (v16 fix)

        group("(v16 fix) a drag with no tile named: the one post out of order is the one moved")  # ours (v16 fix)
        r6_setup(e)  # ours (v16 fix)
        code, j, _ = s.http("POST", "/posting", {"action": "order", "ids": [I["p"], I["q"], I["t"], I["r"], I["s"]]})  # ours (v16 fix)
        line = r6_line(e)  # ours (v16 fix)
        got = {i: (d, b) for i, d, b in line}  # ours (v16 fix)
        case("Tango between Quebec (Dec 10) and Romeo (Dec 12): Dec 11; the others as they were",  # ours (v16 fix)
             code == 200 and got[I["t"]] == ("2026-12-11", None) and all(got[k] == base[k] for k in base if k != I["t"])  # ours (v16 fix)
             and r6_ascending(line), (code, line))  # ours (v16 fix)

        group("(v16 fix) a post whose own day already fits its new place keeps that day")  # ours (v16 fix)
        set_queue(e, [gp("Alpha", "green", 1, "2026-12-08"), gp("Bravo", "green", 2, "2026-12-20", "calendar"),  # ours (v16 fix)
                      gp("Charlie", "green", 3, "2026-12-09")])  # ours (v16 fix)
        code, j, _ = s.http("POST", "/posting", {"action": "order", "moved": "p-charlie", "ids": ["p-alpha", "p-charlie", "p-bravo"]})  # ours (v16 fix)
        line = r6_line(e)  # ours (v16 fix)
        case("Charlie (Dec 9) dragged between Alpha (Dec 8) and Bravo (Dec 20): still Dec 9; Bravo still held on Dec 20",  # ours (v16 fix)
             code == 200 and line == [("p-alpha", "2026-12-08", None), ("p-charlie", "2026-12-09", None),  # ours (v16 fix)
                                      ("p-bravo", "2026-12-20", "calendar")], line)  # ours (v16 fix)

        group("(v16 fix) a drag that changes nothing writes nothing")  # ours (v16 fix)
        r6_setup(e)  # ours (v16 fix)
        pf, cf = e.studio / "posting.json", e.studio / "calendar.json"  # ours (v16 fix)
        before, cbefore, mt = rd(pf), rd(cf), pf.stat().st_mtime_ns  # ours (v16 fix)
        time.sleep(0.05)  # ours (v16 fix)
        code, j, _ = s.http("POST", "/posting", {"action": "order", "moved": I["r"],  # ours (v16 fix)
                                                 "ids": [I["p"], I["q"], I["r"], I["s"], I["t"]]})  # ours (v16 fix)
        case("the same order sent again: 200, posting.json and calendar.json not written",  # ours (v16 fix)
             code == 200 and rd(pf) == before and pf.stat().st_mtime_ns == mt and rd(cf) == cbefore, code)  # ours (v16 fix)

        group("(v16 fix) a drag from a page that is out of date moves only the dragged post")  # ours (v16 fix)
        r6_setup(e)  # ours (v16 fix)
        code, j, _ = s.http("POST", "/ideas", {"action": "move", "id": "q:" + I["s"], "day": "2026-12-09"})  # ours (v16 fix): the calendar moves Sierra meanwhile
        mid = {i: (d, b) for i, d, b in r6_line(e)}  # ours (v16 fix)
        case("...the calendar moved Sierra to Dec 9 (held) while the page was open",  # ours (v16 fix)
             code == 200 and mid[I["s"]] == ("2026-12-09", "calendar"), (code, mid))  # ours (v16 fix)
        stale = [I["q"], I["r"], I["s"], I["t"], I["p"]]  # ours (v16 fix): the page's old line, Papa dragged to the end
        code, j, _ = s.http("POST", "/posting", {"action": "order", "moved": I["p"], "ids": stale})  # ours (v16 fix)
        line = r6_line(e)  # ours (v16 fix)
        got = {i: (d, b) for i, d, b in line}  # ours (v16 fix)
        case("Papa dragged to the end on the old page: Papa after Tango; Sierra still Dec 9 and held; nobody else changed",  # ours (v16 fix)
             code == 200 and [i for i, _, _ in line][-1] == I["p"] and got[I["s"]] == ("2026-12-09", "calendar")  # ours (v16 fix)
             and all(got[k] == mid[k] for k in mid if k != I["p"]) and r6_ascending(line), (code, line))  # ours (v16 fix)
        r6_setup(e)  # ours (v16 fix)
        q = json.loads((e.studio / "posting.json").read_text())  # ours (v16 fix)
        q["pieces"].append(gp("Uniform", "green", 6, "2026-12-20"))  # ours (v16 fix): a post the page has never seen
        (e.studio / "posting.json").write_text(json.dumps(q))  # ours (v16 fix)
        mid = {i: (d, b) for i, d, b in r6_line(e)}  # ours (v16 fix)
        code, j, _ = s.http("POST", "/posting", {"action": "order", "moved": I["r"],  # ours (v16 fix)
                                                 "ids": [I["r"], I["p"], I["q"], I["s"], I["t"]]})  # ours (v16 fix)
        line = r6_line(e)  # ours (v16 fix)
        got = {i: (d, b) for i, d, b in line}  # ours (v16 fix)
        case("Romeo dragged to the front on a page that doesn't show Uniform: only Romeo changed",  # ours (v16 fix)
             code == 200 and got[I["r"]] != mid[I["r"]] and all(got[k] == mid[k] for k in mid if k != I["r"]), (code, line))  # ours (v16 fix)
    finally:  # ours (v16 fix)
        s.stop()  # ours (v16 fix)

    group("(v16 fix) move ... --to N from the chat moves only that post")  # ours (v16 fix)
    r6_setup(e)  # ours (v16 fix)
    code, out = e.run("posting_queue.py", "move", "Quebec", "--to", "4")  # ours (v16 fix)
    line = r6_line(e)  # ours (v16 fix)
    got = {i: (d, b) for i, d, b in line}  # ours (v16 fix)
    case("move \"Quebec\" --to 4: down for Dec 16 (a day after Sierra, before Tango), no longer held by the calendar",  # ours (v16 fix)
         code == 0 and got[I["q"]] == ("2026-12-16", None) and [i for i, _, _ in line].index(I["q"]) == 3, (out, line))  # ours (v16 fix)
    case("...every other post keeps its day (Sierra still held), the line ascending by date",  # ours (v16 fix)
         all(got[k] == base[k] for k in base if k != I["q"]) and r6_ascending(line), line)  # ours (v16 fix)
    time.sleep(1.0)  # ours (v16 fix): the calendar follows after the command's lock is let go
    case("...Quebec's calendar post follows it (c1 on Dec 16); c2 and c3 stay where they were",  # ours (v16 fix)
         r6_cal(e) == dict(cal0, c1="2026-12-16"), r6_cal(e))  # ours (v16 fix)
    pf = e.studio / "posting.json"  # ours (v16 fix)
    before, mt = rd(pf), pf.stat().st_mtime_ns  # ours (v16 fix)
    time.sleep(0.05)  # ours (v16 fix)
    code, out = e.run("posting_queue.py", "move", "Quebec", "--to", "4")  # ours (v16 fix)
    case("the same move again: it says it is already there, and nothing is written",  # ours (v16 fix)
         code == 0 and "already 4 in line" in out and rd(pf) == before and pf.stat().st_mtime_ns == mt, out)  # ours (v16 fix)
    code, out = e.run("posting_queue.py", "interval", "daily")  # ours (v16 fix): the rhythm they already have
    case("interval \"daily\" when the rhythm is already daily: nothing is written, so Quebec stays on the day the move gave it",  # ours (v16 fix)
         code == 0 and "Posting" in out and rd(pf) == before and pf.stat().st_mtime_ns == mt, out)  # ours (v16 fix)


def check_page_source():
    group("(v38 fix round 2) the pages' scripts")
    src = (SCRIPTS / "ideas_page.py").read_text(encoding="utf-8")
    case("6. the post kit's quiet line shows only when the ideas can't be read (never for the calendar)",
         "$('icUnread').hidden = S.unreadable !== 'ideas';" in src and "$('icUnread').hidden = !S.unreadable;" not in src)
    case("7. a Copy that didn't work no longer returns before the asked / popup post",
         "{ byHand(b, code.textContent, code); return; }" not in src and "{ byHand($('kpCp'), code.textContent, code); return; }\n    $('kpCp').textContent" not in src
         and "if (!(await copyText(W.trend_line))) { byHand(b, W.trend_line); return; }" not in src
         and src.index("post({action: 'popup', how: 'copy'})") < src.index("byHand($('kpCp'), code.textContent, code)"))
    case("(round 3) 5. the trends' copy-by-hand line under the row hides itself once the trends arrive, as the ideas' line does",
         "const bt = $('icTr').nextElementSibling; if (bt && bt.classList.contains('byhand')) bt.hidden = (!S.making_trends && !S.copied_trends) || !!S.trends.length;" in src)
    case("9. a calendar post on a touch screen: not pan-y alone (a held press or a sideways move drags across weeks; a quick vertical swipe scrolls)",
         ".post[data-move='1']{touch-action:pan-y" not in src and "HOLD_MS" in src and "window.scrollBy(0, D.ly - e.clientY)" in src)


def check_popup_switch(work, port, chrome=False):  # ours (v16 fix), brought to v39
    """(v39) the New post kit box asks about ideas, so a post kit's page never shows the ideas pop-up by itself, with the
    tests' switch STUDIO_IDEAS_POPUP_FOR_TESTS=off or without it; a fresh kit's page has the card with the line to copy
    instead. In a hidden Chrome too with --chrome."""
    group("(v39) a fresh post kit's page: no ideas pop-up by itself, the card with the line to copy instead")
    out = {}
    for mode in ("off", "unset"):
        e = Env(Path(work) / ("switch-" + mode))
        if mode == "off":
            e.env["STUDIO_IDEAS_POPUP_FOR_TESTS"] = "off"
        else:
            e.env.pop("STUDIO_IDEAS_POPUP_FOR_TESTS", None)
        e.setup()
        kf = e.kit("2026-12-06 Fresh Kit", "Fresh Kit")
        kr = js(kf / ".kit" / "kit.json")
        kr["made"] = datetime.now().isoformat(timespec="seconds")
        (kf / ".kit" / "kit.json").write_text(json.dumps(kr), encoding="utf-8")
        s = Server(e, free_port(port + (0 if mode == "off" else 3)))
        s.start()
        try:
            code, j, _ = s.http("GET", "/ideas-state?kit=" + quote(kf.name))
            out[mode] = {"code": code, "popup": j and j.get("popup")}
            if chrome and mode == "unset":
                sys.path.insert(0, str(HERE))
                import chrome_drive
                if not chrome_drive.find_chrome():
                    print("SKIP  no Chrome on this computer")
                else:
                    url = "http://127.0.0.1:%d/content/%s/Post%%20kit.html" % (s.port, quote(kf.name, safe=""))
                    with chrome_drive.Chrome(work=str(Path(work) / ("switch-profile-" + mode)), size=(1280, 900)) as c:
                        c.open(url)
                        c.wait_for("!!document.getElementById('kp')", 15)
                        time.sleep(2.0)            # five times the 400 ms it used to come after
                        out[mode]["shown"] = bool(c.js("!document.getElementById('kp').hidden"))
                        out[mode]["card"] = bool(c.js("!document.getElementById('askIdeas').hidden"))
                        out[mode]["errors"] = c.page_errors()
        finally:
            s.stop()
    case("with the tests' switch off and without it: /ideas-state says no pop-up for a kit made just now",
         all(out[m]["code"] == 200 and out[m]["popup"] is False for m in out), out)
    if chrome and "shown" in out["unset"]:
        case("in a hidden Chrome: no pop-up after two seconds, the card with the line to copy is there, no page error",
             out["unset"]["shown"] is False and out["unset"]["card"] is True and not out["unset"]["errors"], out["unset"])


def check_chrome(work, port):
    """(v38 fix round 2) 6, 7 and 9 on the real pages, in a hidden Chrome: the post kit's quiet line, a Copy that didn't
    work still answering the pop-up, and a calendar post dragged across weeks on a touch screen."""
    sys.path.insert(0, str(HERE))
    import chrome_drive
    e = Env(Path(work) / "chrome")
    e.setup()
    kf = e.kit("2026-12-06 Fresh Kit", "Fresh Kit")
    kr = js(kf / ".kit" / "kit.json")
    kr["made"] = datetime.now().isoformat(timespec="seconds")
    (kf / ".kit" / "kit.json").write_text(json.dumps(kr), encoding="utf-8")
    (e.studio / "calendar.json").write_text(json.dumps({"v": 1, "posts": [
        {"id": "c1", "kit": str(e.a), "idea": "i1", "date": "2026-12-08", "added": "2026-12-01T10:00:00", "how": "one", "by": "page"}]}), encoding="utf-8")
    rec(e.a).write_text(json.dumps({"v": 1, "ideas": [{"id": "i1", "kind": "carousel", "feel": "warm", "title": "Touch test", "why": WHY, "photos": [1]}],
                                    "batches": []}), encoding="utf-8")
    s = Server(e, free_port(port))
    s.start()
    base = "http://127.0.0.1:%d" % s.port
    kit_url = base + "/content/%s/Post%%20kit.html" % quote(kf.name, safe="")
    try:
        group("(v38 fix round 2) 6 and 7 on the post kit page, in a hidden Chrome")
        with chrome_drive.Chrome(work=str(Path(work) / "chrome-profile"), size=(1280, 900)) as c:
            with blocked(e.studio / "calendar.json"):
                c.open(kit_url)
                c.wait_for("!!document.getElementById('icUnread')", 15)
                time.sleep(0.6)
                r = c.js("({line: document.getElementById('icUnread').hidden, card: !document.getElementById('askIdeas').hidden})")
            # (v39) the pop-up is gone (the New post kit box asks): the card under Stories has the line to copy
            case("6. calendar.json can't be read: no 'can't be read' line on the post kit, and the ideas card still there", r == {"line": True, "card": True}, r)
            c.init_script("document.execCommand = function(){ return false; };"
                          "try { Object.defineProperty(navigator, 'clipboard', {value: {writeText: function(){ return Promise.reject(new Error('no')); }}}); } catch (e) {}")
            c.open(kit_url)
            c.wait_for("!!document.getElementById('askIdeas') && !document.getElementById('askIdeas').hidden", 15)
            c.js("document.querySelector('[data-copy=\"askLine\"]').click()")
            try:
                c.wait_for("(function(){ var b = document.querySelector('#mkIdeas + .byhand'); return !!b && !b.hidden; })()", 10)
                shown = True
            except chrome_drive.Timeout:
                shown = False
            time.sleep(1.0)
            asked = js(e.studio / "ideas-asked.json") if (e.studio / "ideas-asked.json").exists() else {}
            case("7. Copy on the ideas card that didn't work: the line to copy by hand shows, the button doesn't say Copied, and it is noted as asked",
                 shown and c.js("document.querySelector('[data-copy=\"askLine\"]').textContent") != "Copied" and kf.name in (asked.get("ideas") or {}), (shown, asked))
            # (round 3) 5. the trends' Copy didn't work: its copy-by-hand line goes once the trends arrive
            c.open(base + "/content/%s/Post%%20kit.html" % quote(e.a.name, safe=""))
            c.wait_for("!!document.getElementById('trCopy')", 15)
            c.js("document.getElementById('trCopy').click()")
            sel = "document.querySelector('#icTr + .byhand')"
            try:
                c.wait_for("!!%s && !%s.hidden" % (sel, sel), 10)
                shown = True
            except chrome_drive.Timeout:
                shown = False
            code, out = e.ideas("trends", "--file", e.file({"trends": [TREND]}))
            gone = False
            t0 = time.time()
            while time.time() - t0 < 15 and not gone:
                gone = bool(c.js("(function(){ var b = %s; return !!document.querySelector('#icTr .ic-tp') && (!b || b.hidden); })()" % sel))
                time.sleep(0.3)
            case("(round 3) 5. the trends' Copy that didn't work: the line to copy by hand shows, and goes once the trends arrive",
                 shown and code == 0 and gone, (shown, out[-200:], c.js("(function(){ var b = %s; return b ? [b.hidden, b.textContent] : null; })()" % sel)))

        group("(v38 fix round 2) 9. a calendar post on a touch screen, in a hidden Chrome")
        with chrome_drive.Chrome(work=str(Path(work) / "chrome-profile2"), size=(420, 520)) as c:
            c.cdp("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 5})
            c.open(base + "/calendar")
            c.wait_for("!!document.querySelector('.post[data-id=\"c1\"]') && !!document.querySelector('.day[data-k=\"2026-12-15\"]')", 15)

            def centre(sel):
                c.js("document.querySelector(%s).scrollIntoView({block: 'center'})" % json.dumps(sel))
                time.sleep(0.2)
                return c.js("(function(){ var r = document.querySelector(%s).getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()" % json.dumps(sel))

            def touch(kind, x, y):
                pts = [] if kind == "touchEnd" else [{"x": x, "y": y, "id": 1}]
                c.cdp("Input.dispatchTouchEvent", {"type": kind, "touchPoints": pts})

            url0 = c.js("location.href")
            x0, y0 = centre('.post[data-id="c1"]')
            sy0 = c.js("window.scrollY")
            touch("touchStart", x0, y0)
            for k in range(1, 9):
                touch("touchMove", x0, y0 - 18 * k)
                time.sleep(0.01)
            touch("touchEnd", x0, y0 - 144)
            time.sleep(0.8)
            tall = c.js("document.documentElement.scrollHeight > innerHeight + 20")
            case("a quick vertical swipe that starts on a post: the post stays on its day and nothing opens"
                 + (", and the page scrolls" if tall else ""),
                 js(e.studio / "calendar.json")["posts"][0]["date"] == "2026-12-08" and c.js("location.href") == url0
                 and (not tall or c.js("window.scrollY") > sy0), (c.js("window.scrollY"), sy0, js(e.studio / "calendar.json")["posts"][0]))
            x0, y0 = centre('.post[data-id="c1"]')
            tx, ty = c.js("(function(){ var r = document.querySelector('.day[data-k=\"2026-12-15\"]').getBoundingClientRect(); return [r.left + r.width / 2, r.top + Math.min(r.height / 2, 30)]; })()")
            touch("touchStart", x0, y0)
            time.sleep(0.45)                                  # held, about 300 ms or more
            for k in range(1, 13):
                touch("touchMove", x0 + (tx - x0) * k / 12, y0 + (ty - y0) * k / 12)
                time.sleep(0.02)
            touch("touchEnd", tx, ty)
            try:
                c.wait_for("true", 1)
            except chrome_drive.Timeout:
                pass
            t0 = time.time()
            while time.time() - t0 < 6 and js(e.studio / "calendar.json")["posts"][0]["date"] != "2026-12-15":
                time.sleep(0.2)
            case("a held press, then a drag down into the next week: the post moves to Dec 15 (across a row)",
                 js(e.studio / "calendar.json")["posts"][0]["date"] == "2026-12-15", js(e.studio / "calendar.json")["posts"][0])
    except chrome_drive.NoChrome:
        case("(no Chrome on this computer: the page checks were not run)", True)
    finally:
        s.stop()


def main():
    # ours (v16 fix): this test checks the ideas pop-up itself, so the tests' switch that keeps it off (GitHub's check sets
    # STUDIO_IDEAS_POPUP_FOR_TESTS=off for every job) is cleared here, before any page server is started
    os.environ.pop("STUDIO_IDEAS_POPUP_FOR_TESTS", None)
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=9480)
    ap.add_argument("--work")
    ap.add_argument("--no-server", action="store_true")
    ap.add_argument("--chrome", action="store_true", help="also the pages in a hidden Chrome (v38 fix round 2)")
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
        check_page_source()
        if not a.no_server:
            check_round2(work, a.port + 40)
            check_round3(work, a.port + 60)
            check_round4(work, a.port + 70)  # ours (v38 fix)
            check_round5(work)  # ours (v38 fix)
            check_round6(work, a.port + 90)  # ours (v16 fix)
            check_popup_switch(work, a.port + 100, chrome=a.chrome)  # ours (v16 fix)
        if a.chrome:
            check_chrome(work, a.port + 80)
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
