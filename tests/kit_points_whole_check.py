#!/usr/bin/env python3
"""ONE post kit that points at its files, walked through every page and command: its drive in, pulled, back, and its
folder renamed.   # ours (kit points)

    python3 tests/guard.py 800 python3 tests/kit_points_whole_check.py [--port 10300] [--work <a folder under /private/tmp to keep>]
    lockf -k /private/tmp/hf-chrome.lock python3 tests/guard.py 3000 python3 tests/kit_points_whole_check.py --chrome

The kit is made through the box's own routes from a pretend drive ("G PAPA"): a folder and some files chosen from
another one, with two photos unticked, two videos, and a talking video chosen on the talking page. Nothing stands in
for a page: one page server, a scratch STUDIO_HOME, tiny clips this makes itself, a pretend CapCut folder, no window.
Never the real ~/.studio, /Volumes or ports 8790-8799.

  * PULLED: every page's markup is the page it was (but for the strip); every page's state is the state it was (but for
    the words that say where the files are); no number, pick, count, reel, design, idea or post changed; no record moved;
    no page gives a path; everything that needs a full-size file stops with the drive's name and writes nothing; a
    draft reel of an idea is still made, for that needs no file;
  * BACK: the same states again, and each of those things works with nothing to redo;
  * THE FOLDER RENAMED: Find my photos finds them all; the same numbers, the same pages; pressed twice writes nothing;
  * the originals are byte for byte what they were, with nothing beside them; the older kit too;
  * --chrome: the pages themselves, in a hidden Chrome, the drive pulled and plugged in while they are open.

KIT_POINTS_SCRIPTS_FOR_TESTS may name another copy of the plugin's studio-manager/scripts (how a guard is seen to fail).
Every line says PASS, FAIL or SKIP; exit 1 only when something FAILED. Python 3.9, standard library only. A Mac.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import kit_points_check as kpc  # noqa: E402
from kit_points_check import COUNT, FAILED, SCRIPTS, case, group, other_bytes, raw, settled, skip, tree  # noqa: E402
from kit_points_reel_check import REEL, Server, clean, wait_for  # noqa: E402

DRIVE = "G PAPA"
NAME = "Rachel Family"
# what no command of this kit may say while its drive is out, unless it said it before (a page's markup holds lines that
# are only shown when needed, so a page is held to being the very page it was)
NEVER = re.compile(r"exported again|no footage|no photos|no videos|no clips|isn.t there any ?more|not in your library|couldn.t be read|can.t be read|are they where|0 photos", re.I)
WHERE = {"pts", "mark", "away", "at", "video_state", "sig"}      # the keys that say where the files are right now; everything else of a state must stand


class Walk:
    def __init__(self, w, srv, kit):
        self.w, self.srv, self.kit = w, srv, kit
        self.q = "kit=" + quote(kit.name)
        self.more = {}

    def pages(self):
        q = self.q
        return dict({"the post kit": f"/content/{quote(self.kit.name)}/Post%20kit.html", "the reel chooser": f"/reel.html?{q}", "Behind the scenes": f"/reel.html?{q}&kind=bts",
                     "Just photos": f"/reel.html?{q}&kind=photos", "B-roll": f"/reel.html?{q}&kind=broll", "the talking reel": f"/talking.html?{q}",
                     "the carousel designer": f"/design.html?{q}&kind=carousel", "the stories designer": f"/design.html?{q}&kind=stories",
                     "the carousel picker": f"/arrange.html?{q}&piece=carousel", "the shoot's ideas": f"/shoot-ideas?{q}", "single post ideas": "/single-ideas",
                     "Your library": "/library", "post kits": "/make-posts", "home": "/home", "the calendar": "/calendar", "Your grid": "/calendar?view=grid",
                     "single posts": "/single-posts", "the recap": f"/wrapped.html?m={time.strftime('%Y-%m')}"}, **self.more)

    def states(self):
        q = self.q
        return {"the reel page": f"/reel-state?{q}", "its videos and clips": f"/reel-footage?{q}", "its songs": f"/reel-songs?{q}", "the talking reel": f"/talking-state?{q}",
                "the carousel designer": f"/design-state?{q}&kind=carousel", "the stories designer": f"/design-state?{q}&kind=stories",
                "the carousel picker": f"/arrange-state?{q}&page=carousel", "the shoot's ideas": f"/ideas-state?{q}", "single post ideas": "/single-ideas-state",
                "Your library": "/library-data", "post kits": "/post-kits-data", "the home base": "/home-data", "the calendar": "/calendar-state",
                "the recap": f"/wrapped-data?m={time.strftime('%Y-%m')}", "single posts": "/single-posts-data"}

    def look(self, kinds=True):
        """{page: its markup without the strip}, {state: what it says without where the files are}, and anything wrong on the way."""
        html, said, bad = {}, {}, []
        for name, path in self.pages().items():
            if not kinds and "&kind=" in path and path.startswith("/reel.html"):
                continue                    # (with another reel's kind this address starts a reel of that kind)
            code, _, got = self.srv.http("GET", path)
            text = got.decode("utf-8", "replace")
            if code != 200:
                bad.append((name, code, text[:200]))
            if not clean(self.w, text):
                bad.append((name, "a path", [m.group(0)[-120:] for m in re.finditer(r".{60}(?:/private/|not-usable|\.kit/).{60}", text)][:2]))
            html[name] = plain(text)
        for name, path in self.states().items():
            code, j, got = self.srv.http("GET", path)
            if code != 200 or j is None:
                bad.append((name + " (state)", code, got[:200]))
            if not clean(self.w, j):
                bad.append((name + " (state)", "a path"))
            said[name] = stand(j)
        return html, said, bad


def plain(text):
    """A page's markup without the strip's own words and without what is different at every look (times, ids, stamps)."""
    text = re.sub(r"<div class='kp-strip'.*?</div>", "", text, flags=re.S)
    text = re.sub(r'"(?:pts|stamp|mark|sig|at|away)": ?(?:\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}|"[^"]*"|null|true|false|[0-9.]+)', "", text)
    return text


def stand(j, less=WHERE):
    if isinstance(j, dict):
        return {k: stand(v, less) for k, v in j.items() if k not in less}
    if isinstance(j, list):
        return [stand(x, less) for x in j]
    return j


def differs(a, b, at=""):
    """Where two states differ, as a few short lines."""
    if type(a) is not type(b):
        return [f"{at}: {str(a)[:80]} -> {str(b)[:80]}"]
    if isinstance(a, dict):
        return [x for k in sorted(set(a) | set(b), key=str) for x in differs(a.get(k), b.get(k), f"{at}.{k}")]
    if isinstance(a, list):
        if len(a) != len(b):
            return [f"{at}: {len(a)} -> {len(b)} items"]
        return [x for i, (p, q) in enumerate(zip(a, b)) for x in differs(p, q, f"{at}[{i}]")]
    return [] if a == b else [f"{at}: {str(a)[:80]} -> {str(b)[:80]}"]


def lines(a, b):
    """The first few lines of two pages that are not the same."""
    import difflib
    return [x[:200] for x in difflib.unified_diff(a.splitlines(), b.splitlines(), lineterm="", n=0) if not x.startswith(("---", "+++", "@@"))][:6]


def small(k):
    """What a look at a page may write by itself: small copies, drawn cards, locks, logs, the marks of jobs."""
    return bool(re.search(r"previews/|footage/|\.lock$|photo-words|kit-points-(?:warm|cloud)|idea-cards|reel-preview|posting-thumbs|home-thumbs|post-kit-thumbs|\.prev\.json$|/logs/|[.]log$|posting[.]html$|ideas-asked|journey|"
                          r"home-(?:hello|photos|recap)|faces|code-home|-url\.txt|update-check|\.preview\.jpg|cards/|kit-covers|single-covers|Post kit\.html|box/", "/" + str(k)))


def records(w):
    """Every record of the Assistant, byte for byte."""
    return {str(k): v for root in (w.target / "The Assistant", w.studio) for k, v in ((f"{root.name}/{k}", v) for k, v in tree(root).items()) if not small(k)}


def moved(a, b):
    return sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--work")
    ap.add_argument("--port", type=int, default=10300)
    ap.add_argument("--chrome", action="store_true")
    a = ap.parse_args()
    if sys.platform != "darwin" or not Path("/usr/bin/sips").exists():
        print("SKIP  the pretend photos are drawn with the Mac's own sips; nothing was checked here.")
        return 0
    if 8790 <= a.port <= 8799:
        print("STOP: that port is never used by a test.")
        return 2
    work = Path(a.work or tempfile.mkdtemp(prefix="hf-kpw-", dir="/private/tmp")).resolve()
    if Path("/private/tmp") not in work.parents:
        print("STOP: the work folder must be under /private/tmp.")
        return 2
    work.mkdir(parents=True, exist_ok=True)
    w = kpc.World(work)
    store = work / "talking-capcut"
    store.mkdir(exist_ok=True)
    projects = Path(os.environ["HOME"]) / "Movies" / "CapCut" / "User Data" / "Projects" / "com.lveditor.draft"
    projects.mkdir(parents=True, exist_ok=True)
    os.environ.update(ASSISTANT_TEST_OPEN="front", ASSISTANT_TEST_CAPCUT="1", TALKING_NO_REAL="1", TALKING_TRANSCRIBER="pretend", TALKING_PRETEND=str(work / "pretend.json"),
                      ASSISTANT_TEST_TALKING_STORE=str(store), STUDIO_FIRST_DESIGN_FOR_TESTS="plain", REMINDERS_BACKEND="none", STUDIO_CARD_FOR_TESTS="none",
                      PHOTO_WORDS_PRETEND="none", FACES_PRETEND="none")
    w.env = dict(os.environ)
    sys.path.insert(0, str(SCRIPTS))
    sys.path.insert(0, str(REEL))
    srv = Server(w, a.port)
    try:
        run(w, srv, projects, store, a.chrome)
    finally:
        srv.stop()
    print(f"\n{COUNT[0]} checks, {len(FAILED)} failed." + ("" if not FAILED else " " + "; ".join(FAILED)))
    if not a.work and not FAILED:
        shutil.rmtree(work, ignore_errors=True)         # the test's own scratch folder
    else:
        print("Work folder:", work)
    return 1 if FAILED else 0


def chose(w, srv, folder=None, files=None):
    """The page server comes up again with this as what the computer's own windows will answer."""
    srv.stop()
    for k, v in (("STUDIO_PICK_FOLDER_FOR_TESTS", str(folder) if folder else None), ("STUDIO_PICK_FILES_FOR_TESTS", json.dumps([str(f) for f in files]) if files else None)):
        w.env.pop(k, None)
        if v:
            w.env[k] = v
    srv.start()


def make_the_kit(w, srv, rachel, second, clips):
    """Through the box: Choose a folder, Choose photos (from another folder), two unticked, a name, Make my post kit."""
    chose(w, srv, folder=rachel, files=[*sorted(second.glob("*.jpg")), clips["sideways.mov"]])
    _, t, _ = srv.http("POST", "/box-open", {"mode": "kit"})
    tid = t["tray"]
    _, one, _ = srv.http("POST", "/box-choose", {"tray": tid, "what": "folder"})
    _, two, _ = srv.http("POST", "/box-choose", {"tray": tid, "what": "photos"})
    items = two["items"]
    out = {"unticked one.jpg", "unticked two.jpg"}
    case("the box holds both choices: the folder's and the files picked from another folder, with no path", len(one["items"]) < len(items) and out < {i["name"] for i in items} and clean(w, two), [i["name"] for i in items])
    ticked = [i["id"] for i in items if i["name"] not in out]
    code, j, _ = srv.http("POST", "/box-make", {"tray": tid, "ticked": ticked, "name": NAME})
    end = wait_for(lambda: (lambda s: s if s and s.get("state") in ("done", "stopped", "problem") else None)(srv.http("GET", "/box-status?tray=" + tid)[1]), 120)
    made = [d for d in w.content.iterdir() if NAME in d.name and not d.name.startswith(".")]
    case("Make my post kit: one kit, and the box says nothing was copied", end and end["state"] == "done" and len(made) == 1 and "nothing was copied or moved" in end["words"], (code, j, end))
    return made[0]


def run(w, srv, projects, store, chrome):
    w.fake("--photos", "18", "--name", "Old beach")
    old = next(d for d in w.content.iterdir() if "Old beach" in d.name)
    import fresh
    fresh.announce()
    import arrange
    import design
    import ideas
    import kit as K
    import kit_points as KP
    import posting_queue as pq
    import reel_footage_check as RF
    import reel_page as R
    import single_ideas
    import talking_rec as TR
    import vault as V

    rachel, second = w.drive / "Exports" / "Rachel", w.drive / "Phone edits"
    rachel.mkdir(parents=True)
    second.mkdir()
    jpgs = [p for p in sorted((old / "Photos").iterdir()) if p.suffix == ".jpg" and "sideways" not in p.name][:8]
    for i, p in enumerate(jpgs[:6], 1):
        subprocess.run(["/usr/bin/sips", "-Z", "3000", str(p), "--out", str(rachel / f"rachel {i}.jpg")], check=True, capture_output=True)     # large enough that a full slide needs the photo itself
    other_bytes(jpgs[5], rachel / "unticked one.jpg", b"no")
    other_bytes(jpgs[6], second / "phone 1.jpg", b"phone")
    other_bytes(jpgs[7], second / "rachel 1.jpg", b"same name")       # the same name as one in the other folder
    other_bytes(jpgs[4], second / "unticked two.jpg", b"no")
    clips = RF.make_clips(w.drive / "Video")
    shutil.copy2(clips["clip.mov"], rachel / "clip.mov")
    talking = w.drive / "Talking takes" / "me talking.mp4"
    talking.parent.mkdir()
    talking.write_bytes((HERE / "fixtures" / "loud-tone-3s.mp4").read_bytes() + b"\0\0\0\x08free")
    old0 = settled(old)
    theirs = tree(w.drive)
    cmd = w.cmd

    group("the kit, through the box")
    kit = make_the_kit(w, srv, rachel, second, clips)
    q = "kit=" + quote(kit.name)
    pts = KP.load(kit)
    case("eight photos from two folders (two of one name) and two videos; what was unticked is not in it, and nothing of theirs is in the kit's folder",
         KP.count(kit) == (8, 2) and not any("unticked" in p["name"] for p in pts.values()) and sorted(os.listdir(kit)) == [".kit"], sorted(p["name"] for p in pts.values()))
    chose(w, srv, files=[talking])
    code, j, _ = srv.http("POST", "/talking-choose", {"kit": kit.name})
    case("the talking video is chosen on its own page, and pointed at", code == 200 and j.get("ok") and [v["name"] for v in KP.videos(kit, "talking")] == ["me talking.mp4"], j)
    w.forget()
    KP.warm(kit, background=True)           # what the box's own background job does
    got = wait_for(lambda: (lambda x: x if x and len(x["videos"]) == 2 and all(v["preview"] == "ready" for v in x["videos"]) else None)(srv.http("GET", f"/reel-footage?{q}")[1]))
    case("both videos are ready on the reel page, the talking one is not among them", bool(got), srv.http("GET", f"/reel-footage?{q}")[1])

    group("something of everything, with the drive in")
    vkey = {v["name"]: v["key"] for v in KP.videos(kit)}
    for k, at in ((vkey["clip.mov"], .5), (vkey["sideways.mov"], 1.0), (vkey["clip.mov"], 2.5)):
        code, j, _ = srv.http("POST", "/reel-moment", {"kit": kit.name, "do": "add", "video": k, "start": at, "seconds": 2})
    ms = [m["id"] for m in j["moments"]]
    code, out = cmd("kit.py", "picks", str(kit), "--reel", "1,3+,5-,7", "--carousel", "2,4,6", "--stories", "1,2,3")
    case("three clips, and picks for the reel, the carousel and the stories", len(ms) == 3 and code == 0, out[-300:])
    (kit / "Music").mkdir()
    shutil.copy2(next(w.drive.rglob("made-tone.m4a")), kit / "Music" / "tone.m4a")
    theirs = tree(w.drive)
    (w.work / "pretend.json").write_text(json.dumps({"words": [{"w": x, "start": round(.1 + i * .19, 3), "end": round(.25 + i * .19, 3), "conf": .9} for i, x in enumerate(
        "Testing the camera here. We were at the beach. It was a lovely day.".split())], "ondevice": True}))
    tkey = KP.videos(kit, "talking")[0]["key"]
    srv.http("POST", "/talking-start", {"kit": kit.name, "video": tkey})
    ready = wait_for(lambda: (TR.settle(kit), TR.load(kit).get("status"))[1] == "ready" and not TR.job_running(kit), 90)
    code, out = cmd("talking_rec.py", "place", str(kit), "--file", str(put(w.work / "place.json", {"shots": [{"a": 4, "b": 6, "ns": [1, 2], "spot": "full"}, {"a": 9, "b": 11, "v": vkey["clip.mov"], "from": .5, "spot": "full"}]})), "--replace")
    case("a talking reel with its script, two photos and a video on it", ready and code == 0 and len(TR.load(kit).get("shots") or []) == 2, (TR.load(kit).get("status"), out[-300:]))
    if ready:
        cmd("talking_rec.py", "editing", str(kit), "--step", "done")
    made_set = {}
    for kind, (wide, high), nums in (("carousel", (1080, 1350), (1, 2, 3)), ("stories", (1080, 1920), (4, 5, 6))):
        s = srv.http("GET", f"/design-state?{q}&kind={kind}")[1]
        d = s["design"]
        st = {"slides": 3, "bg": "#ffffff", "blocks": [{"id": i + 1, "n": n, "x": i * 1080, "y": 0, "w": wide, "h": high, "ox": .5, "oy": .5, "zoom": 1, "slot": i + 1} for i, n in enumerate(nums)]}
        code, j, _ = srv.http("POST", "/design", {"kit": kit.name, "kind": kind, "design": d["id"], "stamp": s["stamp"], "base": d["rev"], "page": "testpage12", "state": st})
        made_set[kind] = (d["id"], nums)
        case(f"a {kind} design of three full photos", code == 200 and j["ok"], j)
    why = "It shows how they are together, and people stop for that."
    code, out = cmd("ideas.py", "save", str(kit), "--file", str(put(w.work / "ideas.json", {"ideas": [
        {"kind": "Photo reel", "title": "The walk", "why": why, "feel": "Soft and slow", "photos": [1, 2, 3, 4, 5]},
        {"kind": "Stories", "title": "Only the hands", "why": why, "feel": "Soft and slow", "photos": [6, 7, 8, 1], "design": [{"layout": "full", "photos": [n]} for n in (6, 7, 8, 1)]},
        {"kind": "Behind the scenes reel", "title": "Behind it all", "why": why, "feel": "Quick and bright", "photos": [2, 3, 4], "clips": [{"video": "clip.mov", "start": 1, "end": 4}]}]})))
    case("three ideas, one with a clip", code == 0, out[-500:])
    v = Path(V.ensure()[0])
    V.relist(v, quick=True)
    lib = {x["src"]: x["n"] for x in V._rows(v / ".kit" / "sheet.json") if x.get("kit") == kit.name}
    code, out = cmd("single_ideas.py", "save", "--file", str(put(w.work / "single.json", {"asked": "", "ideas": [
        {"kind": "photos", "title": "Just her laugh", "why": why, "photos": ["p%d" % lib[n] for n in (1, 2, 3)]}]})))
    case("the library lists all eight, and a single post idea is made of three of them", len(lib) == 8 and code == 0, (lib, out[-400:]))
    with pq.queue_lock():
        p = pq.load()
        pq.add_for_kit(p, kit)
        pq.save(p)
    rid = pq.kit_piece(pq.load(), kit, "reel")["id"]
    cmd("posting_queue.py", "ready", rid)
    code, j, _ = srv.http("POST", "/posting", {"action": "cover", "id": rid, "rel": "Photos/#3"})
    case("its reel is in the queue, with a grid photo picked", code == 200 and next(x for x in pq.load()["pieces"] if x["id"] == rid).get("cover") == "Photos/#3", j)
    state = srv.http("GET", f"/reel-state?{q}")[1]
    body = {"kit": kit.name, "stamp": state["stamp"], "picks": [{"n": n, "h": ""} for n in (1, 3, 5, 7)], "song": "", "vibe": "beat", "footage": True, "style": "first", "clips": [ms[0]]}

    def make_reel():
        _, j, _ = srv.http("POST", "/reel-make", body)
        if not (j or {}).get("job"):
            return j
        return (wait_for(lambda: (lambda x: x if x and x["job"]["state"] in ("done", "problem") else None)(srv.http("GET", f"/reel-job?{q}&id={j['job']['id']}")[1]), 180) or {}).get("job")

    job = make_reel()
    n_proj = lambda: sorted(x.name for x in projects.iterdir() if x.is_dir() and not x.name.startswith("."))  # noqa: E731
    case("Make my reel", job and job["state"] == "done" and len(n_proj()) == 1, job)
    plan0 = srv.http("POST", "/reel-preview", body)[1] or {}
    case("the watch step plans it", plan0.get("ok") and plan0.get("pieces") and clean(w, plan0), plan0)
    walk = Walk(w, srv, kit)
    walk.more = {"the post's panel": "/posting/panel?id=" + quote(rid, safe="")}

    said0 = {c: cmd(*c) for c in (("kit.py", "show", str(kit)), ("kit.py", "facts", str(kit)), ("reel_page.py", "show", str(kit)), ("talking_rec.py", "status", str(kit)), ("ideas.py", "look", str(kit)))}
    case("the chat's commands answer", all(c[0] == 0 for c in said0.values()), {k: x[1][-300:] for k, x in said0.items() if x[0]})

    def quiet_look(kinds=True):
        """Looked at until nothing a page's own small jobs draw is still on its way."""
        last = walk.look(kinds)
        for _ in range(12):
            time.sleep(2)
            w.forget()
            now = walk.look(kinds)
            if now[:2] == last[:2]:
                break
            last = now
        return now

    at_first = quiet_look()
    case("every page and every page's state opens, with no path and nothing missing", not at_first[2], at_first[2][:6])
    photos = {p["n"]: p for p in at_first[1]["the reel page"]["photos"]}
    case("... eight photos on the reel page, the designers and the picker; two videos, three clips", sorted(photos) == list(range(1, 9))
         and all(len(at_first[1][x]["photos"]) == 8 for x in ("the carousel designer", "the stories designer", "the carousel picker", "the talking reel"))
         and len(at_first[1]["its videos and clips"]["videos"]) == 2 and len(at_first[1]["its videos and clips"]["moments"]) == 3)

    group("THE DRIVE PULLED: every page as it was")
    rec0 = records(w)
    w.unplug()
    time.sleep(4)                           # (the page server remembers for a moment which drives are plugged in, and how the kit stands)
    out_look = walk.look()
    case("every page opens, none says anything is gone, empty or exported again, none gives a path", not out_look[2], out_look[2][:6])
    diff = {k: lines(at_first[0][k], out_look[0][k]) for k in at_first[0] if at_first[0][k] != out_look[0][k]}
    case("the markup of every page is the page it was, but for the strip", not diff, json.dumps(diff, indent=1)[:3000])
    diff = {k: differs(at_first[1][k], out_look[1][k])[:6] for k in at_first[1] if at_first[1][k] != out_look[1][k]}
    case("every page's state is the state it was, but for the words that say where the files are", not diff, json.dumps(diff, indent=1)[:3000])
    for name, path in walk.pages().items():
        if path.startswith(("/content/", "/reel.html", "/talking.html", "/design.html", "/arrange.html")):
            text = srv.http("GET", path)[2].decode("utf-8", "replace")
            case(f"... {name}: the strip is on it and names the drive", "id='kpStrip'" in text and DRIVE in text)
    ph = srv.http("GET", "/library-data")[1]
    mine = [x for x in ph["photos"] if x["n"] in lib.values()]
    case("the library dims the eight and names the drive, and keeps the three clips", len(mine) == 8 and all(x.get("away") and DRIVE in x["at"]["w"] for x in mine)
         and len([c for c in ph["clips"] if c["id"].startswith(f"c:{kit.name}:") and c.get("away")]) == 3, mine[:1])
    got = {(n, s): srv.http("GET", f"/kit-photo?{q}&n={n}&size={s}")[0] for n in range(1, 9) for s in ("s", "l")}
    case("every photo is shown, small and big; each video plays", set(got.values()) == {200} and all(srv.http("GET", f"/reel-video?{q}&key={k}")[0] == 200 for k in vkey.values()), got)
    plan1 = srv.http("POST", "/reel-preview", body)[1] or {}
    case("the watch step plans the very same reel", plan1.get("ok") and plan1.get("pieces") == plan0.get("pieces") and clean(w, plan1), (plan1.get("problem"), plan1.get("words")))
    case("a grid photo can be picked", srv.http("POST", "/posting", {"action": "cover", "id": rid, "rel": "Photos/#5"})[0] == 200
         and srv.http("POST", "/posting", {"action": "cover", "id": rid, "rel": "Photos/#3"})[0] == 200)
    for c, (_, was) in said0.items():
        code, out = cmd(*c)
        hit = NEVER.search(out)
        case(f"{' '.join(c[:2])}: answers, and nothing in it is empty or gone", code == 0 and not (hit and hit.group(0) not in was) and "Traceback" not in out, (hit and hit.group(0), out[-600:]))
    sheet = raw(kit / ".kit" / "sheet.json")
    code, out = cmd("kit.py", "sheet", str(kit))
    code2, out2 = cmd("kit.py", "picks", str(kit), "--reel", "1,3+,5-,7")
    case("kit.py sheet and picks: the same list, the same numbers", code == 0 and code2 == 0 and raw(kit / ".kit" / "sheet.json") == sheet, (out[-300:], out2[-300:]))
    diff = [k for k in moved(rec0, records(w)) if not k.endswith("posting.json")]
    case("after all of that not one record moved", not diff, diff[:8])

    group("pulled: what needs a full-size file stops first")

    def stops(line, fn):
        before, n = records(w), (n_proj(), sorted(os.listdir(store)))
        got = fn()
        words = got if isinstance(got, str) else json.dumps(got, ensure_ascii=False)
        diff = moved(before, records(w))
        case(f"{line}: the drive is named, no path, nothing is written", DRIVE in words and clean(w, words) and not diff and (n_proj(), sorted(os.listdir(store))) == n, (words[-400:], diff[:6]))

    stamp = arrange.sheet_stamp(kit)
    stops("Make my reel", lambda: srv.http("POST", "/reel-make", body)[1])
    stops("Save my video", lambda: srv.http("POST", "/reel-video", {"kit": kit.name, "stamp": stamp, "song": "", "clips": ms})[1] if R.reel_kind(R.load(kit).get("saved")) == "broll"
          else R._make_video(kit, {"picks": "", "song": "", "vibe": "beat", "stamp": stamp, "footage": "broll", "clips": ms, "dry": True, "video": True}, "t", time.time())["problem"])
    stops("the chat's make", lambda: cmd("reel_page.py", "make", str(kit), "--no-song")[1])
    stops("Make it in CapCut (the talking reel)", lambda: srv.http("POST", "/talking-make", {"kit": kit.name})[1])
    for kind, (_, nums) in made_set.items():
        stops(f"Save {'slides' if kind == 'carousel' else 'stories'}", lambda kind=kind, nums=nums: srv.http("POST", "/design-photos", {"kit": kit.name, "kind": kind, "need": {str(n): [2400] for n in nums if n <= 6}})[1]["gate"])
    stops("kit.py build", lambda: cmd("kit.py", "build", str(kit))[1])
    stops("a single post from the library", lambda: srv.http("POST", "/library-make", {"kind": "photos", "ids": ["p%d" % lib[n] for n in (1, 2)]})[1])
    sid = single_ideas.load()["batches"][0]["ideas"][0]["id"]
    stops("a single post idea made", lambda: srv.http("POST", "/single-ideas", {"action": "make", "id": sid})[1])
    stops("the footage look", lambda: cmd("footage.py", "scan", str(kit))[1])
    stops("a photo for Canva", lambda: cmd("canva_kit.py", "upload", str(kit), "--photo", "2", "--url", "http://127.0.0.1:1/none")[1])
    reel_idea = next(x for x in ideas.kit_state(kit)["ideas"] if x["title"].endswith("The walk"))
    n_reels = len(srv.http("GET", f"/reel-state?{q}")[1].get("versions") or [1])
    code, _, _got = srv.http("GET", f"/idea-open?{q}&idea={quote(reel_idea['id'])}")
    st = srv.http("GET", f"/reel-state?{q}")[1]
    case("a draft of an idea needs no file: a new reel with the idea's own photos", code in (200, 302, 303) and len(st.get("versions") or []) == max(2, n_reels + 1)
         and [p["n"] for p in (st.get("pick") or st.get("picks") or [])][:5] in ([1, 2, 3, 4, 5], []), (code, st.get("versions")))

    group("BACK")
    first = (R.load(kit).get("versions") or [{}])[0].get("id")
    srv.http("POST", "/reel-version", {"kit": kit.name, "op": "switch", "id": first})
    srv.http("GET", "/home")
    w.replug()
    time.sleep(4)
    walk2 = quiet_look(kinds=False)
    case("every page opens, as it was", not walk2[2], walk2[2][:6])
    less = WHERE | {"stamp", "kitideas", "versions", "made", "queue", "current", "rev"}      # (the draft made a moment ago, and the marks that moved with it)
    diff = {k: differs(stand(at_first[1][k], less), stand(walk2[1][k], less))[:6] for k in at_first[1] if k not in ("the shoot's ideas", "the calendar")}
    diff = {k: v for k, v in diff.items() if v}
    case("every page's state is the very state it was before the drive was pulled", not diff, json.dumps(diff, indent=1)[:3000])
    body["stamp"] = arrange.sheet_stamp(kit)
    n = len(n_proj())
    job = make_reel()
    case("Make my reel works, with nothing to do first", job and job["state"] == "done" and len(n_proj()) == n + 1, job)
    srv.http("POST", "/talking-make", {"kit": kit.name})
    wait_for(lambda: (TR.make_for_page(kit) or {}).get("state") not in ("queued", "running", None), 90)
    case("... Make it in CapCut too", (TR.make_for_page(kit) or {}).get("state") == "done" and len([x for x in store.iterdir() if x.is_dir() and not x.name.startswith(".")]) == 1, TR.make_for_page(kit))
    for kind, (_, nums) in made_set.items():
        g = srv.http("POST", "/design-photos", {"kit": kit.name, "kind": kind, "need": {str(n): [2400] for n in nums}})[1]["gate"]
        big = [srv.http("GET", f"/kit-photo?{q}&n={n}&size=x")[0] for n in nums]
        case(f"... {'Save slides' if kind == 'carousel' else 'Save stories'}: nothing in the way, and the large copies a slide is drawn from are made", g["ok"] and set(big) == {200}, (g, big))
    for f in (kit / ".kit" / "previews").glob("*-2400-*.jpg"):
        f.unlink()                          # the test's own scratch copies, so --chrome's slides need the photos again
    code, out = cmd("kit.py", "build", str(kit))
    case("... kit.py build", code == 0 and len(list((kit / "Carousel").glob("*.jpg"))) >= 3, out[-300:])
    case("their drive is byte for byte what it was, with nothing beside their files", tree(w.drive) == theirs, moved(theirs, tree(w.drive))[:6])

    if chrome:
        pages_in_chrome(w, srv, kit, projects, reel_idea["id"])
        theirs = tree(w.drive)
        srv.http("POST", "/reel-version", {"kit": kit.name, "op": "switch", "id": first})     # (Chrome left the idea's draft open)
        body["stamp"] = arrange.sheet_stamp(kit)

    group("THE FOLDER RENAMED BY HAND")
    nums = {p["n"]: p["id"] for p in KP.load(kit).values() if p["what"] == "photo"}
    before = walk.look(kinds=False)[1]
    moved_to = w.drive / "Rachel, the finals"
    rachel.rename(moved_to)
    w.forget()
    chose(w, srv, folder=moved_to)
    st = srv.http("GET", "/box-status?points=" + quote(kit.name))[1]["pts"]
    case("the kit says it can't find seven of them, and offers Find my photos; the two from the other folder are fine", st["state"] == "gone" and st["find"] and "6 of your photos and 1 of your videos" in st["words"] and clean(w, st), st)
    case("a reel that needs them stops, with the same way out", "Find my photos" in json.dumps(srv.http("POST", "/reel-make", body)[1]))
    code, j, _ = srv.http("POST", "/box-open", {"what": "find", "kit": kit.name})
    case("Find my photos: all seven, said with the folder's name, and the kit is fine", j["ok"] and j["found"] == 7 and "Rachel, the finals" in j["words"] and j["pts"]["state"] == "ok" and clean(w, j), j)
    w.forget()
    case("the same numbers, nothing new (what was unticked is still not in)", {p["n"]: p["id"] for p in KP.load(kit).values() if p["what"] == "photo"} == nums and KP.count(kit) == (8, 3), KP.count(kit))
    rec = raw(kit / ".kit" / "kit-points.json")
    code, j, _ = srv.http("POST", "/box-open", {"what": "find", "kit": kit.name})
    case("pressed again: already found, nothing written", "already found" in j["words"] and raw(kit / ".kit" / "kit-points.json") == rec, j)
    after = walk.look(kinds=False)
    diff = {k: differs(stand(before[k], WHERE | {"stamp"}), stand(after[1][k], WHERE | {"stamp"}))[:6] for k in before}
    diff = {k: v for k, v in diff.items() if v}
    case("every page is as it was before the folder was renamed", not after[2] and not diff, (after[2][:4], json.dumps(diff, indent=1)[:2500]))
    job = make_reel()
    case("and Make my reel uses the files in their new place", job and job.get("state") == "done"
         and any(str(moved_to) in (x / "draft_info.json").read_text() for x in projects.iterdir() if (x / "draft_info.json").is_file()), job)
    moved_to.rename(rachel)
    case("their files are byte for byte what they were", tree(w.drive) == theirs, moved(theirs, tree(w.drive))[:6])
    now_old = settled(old)
    diff = [k for k in moved(old0, now_old) if not small(k)]
    case("the older kit is what it was", not diff, diff[:8])
    assert design and K


def put(path, obj):
    Path(path).write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
    return path


STRIP = "(() => { const s = document.getElementById('kpStrip'); return s && !s.hidden ? s.textContent : ''; })()"
# every picture on the page that is meant to be seen has come (one that lies further down is asked for by scrolling to it)
BROKEN = ("(() => { const v = [...document.images].filter(i => i.offsetParent && i.currentSrc); v.forEach(i => { i.loading = 'eager'; });"
          "return v.filter(i => !i.complete || !i.naturalWidth).map(i => i.currentSrc.split('?')[0].split('/').pop()); })()")


def pages_in_chrome(w, srv, kit, projects, idea):
    """Every page in a hidden Chrome with the drive out; then the presses that make things, stopped, the drive plugged in
    with the page still open, and the same press again."""
    import chrome_drive
    group("every page in a hidden Chrome, the drive pulled")
    if not chrome_drive.find_chrome():
        return skip("no Chrome on this computer")
    q = "kit=" + quote(kit.name)
    base = "http://127.0.0.1:%d" % srv.port
    walk = Walk(w, srv, kit)
    with chrome_drive.Chrome(work=str(w.work), size=(1280, 1000)) as c:
        w.unplug()
        time.sleep(4)
        for name, path in walk.pages().items():
            if path.startswith("/reel.html") and "&kind=" in path and "bts" not in path:
                continue                    # (opened as another kind, the address starts a reel of that kind)
            c.open(base + path)
            c.wait_for("document.readyState === 'complete'", 30)
            strip = path.startswith(("/content/", "/reel.html", "/talking.html", "/design.html", "/arrange.html"))
            if strip:
                c.wait_for("/%s/.test(%s)" % (DRIVE, STRIP), 25)
            try:
                c.wait_for(BROKEN + ".length === 0", 25)
                broken = []
            except Exception:  # noqa: BLE001
                broken = c.js(BROKEN)
            text = c.js("document.body.innerText")
            hit = re.search(r"exported again|no footage yet|no photos yet|isn.t there any ?more|couldn.t be read|can.t be read", text, re.I)
            case(f"{name}: every picture is there, nothing says gone or empty, no path" + ("; the strip names the drive" if strip else "") + "; no page error",
                 not broken and not hit and clean(w, text) and not c.page_errors(), (broken[:4], hit and text[max(0, hit.start() - 60):hit.end() + 60], c.page_errors()))
        w.replug()
        time.sleep(4)

        group("the presses, the drive pulled with the page open, and plugged in again")
        made = lambda: len([x for x in projects.iterdir() if x.is_dir() and not x.name.startswith(".")])  # noqa: E731
        c.open(base + f"/reel.html?{q}&kind=bts")
        c.wait_for("!!document.getElementById('makeBtn')", 20)
        w.unplug()
        c.wait_for("/%s/.test(%s)" % (DRIVE, STRIP), 25)
        case("the reel page, left open: its strip says so by itself", True)
        for kind, line, where in (("carousel", "Save slides", "Carousel"), ("stories", "Save stories", "Stories")):
            w.replug()
            c.open(base + f"/design.html?{q}&kind={kind}")
            c.wait_for("!!(window.Designer && Designer.S && Designer.st) && !document.getElementById('save-slides').disabled", 30)
            c.js("window.putOnCalendar = null; setInterval(() => { const y = document.getElementById('save-yes'); if (!y.hidden) y.click(); }, 200); 1")
            n = len(list((kit / where).glob("*.jpg"))) if (kit / where).is_dir() else 0
            w.unplug()
            c.wait_for("/%s/.test(%s)" % (DRIVE, STRIP), 25)
            c.js("document.getElementById('save-slides').click(); 1")
            c.wait_for("/%s/.test(document.getElementById('save-line').textContent)" % DRIVE, 40)
            case(f"{line}: stopped, the drive named beside the button, nothing made", (len(list((kit / where).glob("*.jpg"))) if (kit / where).is_dir() else 0) == n, c.js("document.getElementById('save-line').textContent"))
            w.replug()
            c.wait_for("document.getElementById('kpStrip').hidden && document.getElementById('save-line').textContent === ''", 30)
            c.js("document.getElementById('save-slides').click(); 1")
            c.wait_for("/^Saved /.test(document.getElementById('save-line').textContent)", 90, tell="document.getElementById('save-line').textContent")
            case("... plugged in again, the same press saves them", len(list((kit / where).glob("*.jpg"))) == n + 3 and not c.page_errors(), (n, c.js("document.getElementById('save-line').textContent"), c.page_errors()))
            w.unplug()
        c.open(base + f"/talking.html?{q}")
        c.wait_for("!!(window.Talk && Talk.loaded && Talk.ready())", 30)
        c.js("(() => { const b = [...document.querySelectorAll('button')].find(b => /Make it in CapCut/.test(b.textContent) && b.offsetParent); if (b) b.click(); return !!b; })()")
        c.wait_for("/%s/.test(document.getElementById('result').textContent)" % DRIVE, 25)
        case("the talking reel's Make it in CapCut: stopped, the drive named", clean(w, c.text("#result")), c.text("#result"))
        c.open(base + f"/idea-open?{q}&idea={quote(idea)}")
        c.wait_for("!!document.getElementById('makeBtn') && !document.getElementById('makeBtn').disabled && !!document.getElementById('songSel')", 40)
        c.set_value("#songSel", "")             # No song: the draft asks for one first
        c.wait_for("window.Reel && Reel.song() === ''", 10)
        time.sleep(1.5)                         # (its save)
        n = made()
        c.js("document.getElementById('makeBtn').click(); 1")
        c.wait_for("/%s/.test(document.getElementById('result').textContent)" % DRIVE, 30, tell="document.getElementById('result').textContent")
        case("Make my reel (an idea's draft): stopped, the drive named", made() == n and clean(w, c.text("#result")), c.text("#result"))
        w.replug()
        c.wait_for("document.getElementById('kpStrip').hidden", 30)
        c.js("document.getElementById('makeBtn').click(); 1")
        c.wait_for("!!document.getElementById('capcut')", 120)
        case("... plugged in again, the same press makes it", made() == n + 1 and not c.page_errors(), (c.text("#result"), c.page_errors()))


if __name__ == "__main__":
    sys.exit(main())
