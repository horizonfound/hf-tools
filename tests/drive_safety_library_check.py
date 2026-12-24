#!/usr/bin/env python3
"""The library lane of the drive-safety fixes (Dec 23, 2026; docs/drive-safety-fix-plan-2026-12-23.md, "Lane:
library"): vault_points.py, single_posts.py, library_page.py and vault.py. One group per entry, each with the fault
it closes and the ordinary day it must leave alone.

  T50   A drive that keeps times its own way (FAT32, when the clocks change) moves every file's time and changes
        no byte. A library photo whose size is the recorded one and whose time is not is asked for its first
        megabyte before it is called "changed since you added it".
  N26   The Single posts kit's own record can't be read for a moment: it is still the Single posts kit. No second
        "Single posts 2" is made beside it; a new single post is stopped in plain words.

  D13   (the library's half) A hidden ".<name>.icloud" file, the stand-in an older Mac keeps for a photo that is
        only in iCloud, is a photo that is not on this computer: + Add a shoot names it, and never passes it over.
  N23   (the library's half) A library photo saved again at the same size within the same second is asked for its
        first megabyte at the moment it is about to go into a single post, and held like any saved-again photo.
  T2    (the library's half) A library photo that is Locked on the computer can't be linked, so it is copied; its
        half-copy took the lock with it and stopped every press. That one half-copy is unlocked and taken away, the
        locked photo is left out and said, and the others go in.

Everything is pretend: a scratch STUDIO_HOME per group, pretend drives (temp folders handed over through
STUDIO_DRIVES_FOR_TESTS, so the drives really plugged in are never looked at), a pretend Pictures folder, pretend
photos (a few bytes under a photo's name, or for the groups that fill a single post a tiny PNG written in plain
Python; nothing here needs Pillow, so Apple's own Python runs it too). No
browser, no page server, no port, nothing on the screen. Every piece of plugin code runs in a small program of its
own with that environment, and answers in JSON.

    python3 tests/drive_safety_library_check.py [--only <group>]

DRIVE_SAFETY_SCRIPTS=<folder> points the test at another copy of the scripts (how each check was seen to fail on
the scripts as they were before the change).
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = Path(os.environ.get("DRIVE_SAFETY_SCRIPTS") or ROOT / "plugins" / "the-engine" / "skills" / "studio-manager" / "scripts")
WINDOWS = os.name == "nt"
GB = 1024 ** 3
FAILED, SKIPPED = [], []

PRELUDE = f"""
import json, os, sys, time
from pathlib import Path
sys.path.insert(0, {str(SCRIPTS)!r})
sys.dont_write_bytecode = True
def out(x):
    print("JSON:" + json.dumps(x, default=str))
"""


if hasattr(sys.stdout, "reconfigure"):      # a PC's own code page has no letter for some names a failure would print
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def check(what, ok, detail=""):
    print(("  ok    " if ok else "  FAIL  ") + what + ("" if ok or not detail else f"\n        {str(detail)[-1500:]}"), flush=True)
    if not ok:
        FAILED.append(what)


def skip(what, why):
    SKIPPED.append(what)
    print(f"  SKIP  {what}   [{why}]", flush=True)


def group(title):
    print(f"\n{title}", flush=True)


def base_env(env=None):
    e = dict(os.environ)
    for k in ("STUDIO_DRIVES_FOR_TESTS", "STUDIO_FOLDERS_FOR_TESTS", "STUDIO_CLOUD_FOR_TESTS", "STUDIO_NO_LINK_FOR_TESTS"):
        e.pop(k, None)
    e.update({"STUDIO_NO_WINDOWS_FOR_TESTS": "1", "STUDIO_IDEAS_POPUP_FOR_TESTS": "off", "STUDIO_SAMPLES_FOR_TESTS": "none",
              "FACES_PRETEND": "1", "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"})
    e.update({k: str(v) for k, v in (env or {}).items()})
    if "STUDIO_HOME" not in (env or {}) or "STUDIO_DRIVES_FOR_TESTS" not in (env or {}):
        raise SystemExit("a test ran plugin code without a scratch STUDIO_HOME and pretend drives")
    return e


def py(code, env, timeout=300):
    """Run a few lines against the scripts in a program of their own. (exit code, what it printed, the JSON it
    answered with through out(), or None)."""
    r = subprocess.run([sys.executable, "-c", PRELUDE + code], env=base_env(env), capture_output=True, timeout=timeout)
    text = (r.stdout + r.stderr).decode("utf-8", "replace")
    got = None
    for line in text.splitlines():
        if line.startswith("JSON:"):
            try:
                got = json.loads(line[5:])
            except ValueError:
                got = None
    return r.returncode, text, got


def run(script, *args, env=None, timeout=300):
    r = subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)], env=base_env(env), capture_output=True, timeout=timeout)
    return r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace")


def world(work, name, drives=("PHOTODRV",)):
    """One pretend computer: its own Studio home, Pictures, its pretend drives, and an Assistant folder on the first
    drive (posts.py setup, the plugin's own command). (the folder of it all, {drive name: its folder}, the env)."""
    base = (work / name).resolve()
    home, folders = base / "home", base / "folders"
    home.mkdir(parents=True)
    (folders / "Pictures").mkdir(parents=True)
    rows, places = [], {}
    for i, d in enumerate(drives):
        p = base / "drives" / d
        p.mkdir(parents=True)
        rows.append({"path": str(p), "name": d, "shown": d, "total": 2000 * GB, "free": 1000 * GB, "system": False,
                     "removable": False, "id": f"ID-{i}-{d}"})
        places[d] = p
    (base / "drives.json").write_text(json.dumps(rows), encoding="utf-8")
    env = {"STUDIO_HOME": str(home), "STUDIO_DRIVES_FOR_TESTS": str(base / "drives.json"), "STUDIO_FOLDERS_FOR_TESTS": str(folders)}
    code, text = run("posts.py", "setup", "--where", str(places[drives[0]]), env=env)
    if code != 0 or not (places[drives[0]] / "The Assistant" / "Your Content").is_dir():
        raise RuntimeError("the pretend Assistant folder was not made: " + text[-400:])
    return base, places, env


def pretend_photo(tag, size=3000):
    """Bytes that stand in for a photo: every tag its own, all one size (so "saved again, the same size" can be played)."""
    seed = (str(tag) + "|").encode("utf-8")
    return (seed * (size // len(seed) + 1))[:size]


# ---------------------------------------------------------------- T50

T50_START = r"""
import arrange, vault, vault_points as P
arrange.start_previews = lambda kit: False      # the test draws no picture: no small copies are made in the background
READS = []
_head = P.head_hash
def counted(path):
    READS.append(Path(path).name)
    return _head(path)
P.head_hash = counted
SHOOT = Path(os.environ["T50_SHOOT"])
v, _made = vault.ensure()
def pts():
    return {p["name"]: p for p in P.load(v).values()}
def state(name):
    return P.where(v, pts()[name])["state"]
def on_disk():
    return {p["name"]: p for p in json.loads((v / ".kit" / "vault-points.json").read_text(encoding="utf-8"))["points"].values()}
def move_time(name, by=3600):
    st = (SHOOT / name).stat()
    os.utime(SHOOT / name, (st.st_atime, st.st_mtime + by))     # the test's own pretend file: its time moves, no byte does
    return int((SHOOT / name).stat().st_mtime)
"""


def T50(work):
    group("T50: the clocks change, a FAT32 drive's file times move, no byte does")
    base, drives, env = world(work, "t50", ("MAINDRV", "VFATDRV"))
    shoot = drives["VFATDRV"] / "Beach finals"
    shoot.mkdir()
    for n in ("a.jpg", "b.jpg", "c.jpg", "d.jpg"):
        (shoot / n).write_bytes(pretend_photo(n))
    (shoot / "clip.mov").write_bytes(pretend_photo("clip.mov", 5000))
    before = {p.name: p.read_bytes() for p in shoot.iterdir()}
    env = dict(env, T50_SHOOT=str(shoot))

    code, text, got = py(T50_START + r"""
res = P.point(sorted(SHOOT.iterdir()), v)
first = {n: state(n) for n in sorted(pts())}
READS.clear()
again = {n: state(n) for n in sorted(pts())}
out({"added": res["added"], "first": first, "again": again, "reads": list(READS), "key": P.video_key(pts()["clip.mov"]),
     "times": {n: p["mtime"] for n, p in on_disk().items()}})
""", env)
    ok = code == 0 and got is not None
    check("the ordinary day: four photos and a video are pointed at, every one reads 'here'",
          ok and got["added"] == 5 and set(got["first"].values()) == {"here"} and set(got["again"].values()) == {"here"}, text)
    check("the ordinary day: with no time moved, not a byte of any file is read to say so", ok and got["reads"] == [], got and got["reads"])
    if not ok:
        return
    key0, times0 = got["key"], got["times"]

    # the clocks change: every file's time moves an hour. b.jpg is ALSO really saved again (other bytes, the same size)
    code, text, got = py(T50_START + r"""
record = (v / ".kit" / "vault-points.json").read_bytes()
new = {n: move_time(n) for n in ("a.jpg", "c.jpg", "d.jpg", "clip.mov")}
(SHOOT / "b.jpg").write_bytes(os.environ["T50_B_NEW"].encode("utf-8"))
new["b.jpg"] = move_time("b.jpg")
P.forget_drives()
first = {n: state(n) for n in sorted(pts())}
reads1 = sorted(READS)
READS.clear()
again = {n: state(n) for n in sorted(pts())}
no_head = P._where_now(dict(pts()["a.jpg"], head=None))["state"]
vids = P.videos(v)
out({"first": first, "again": again, "reads1": reads1, "reads2": list(READS), "new": new, "no_head": no_head,
     "record_same": (v / ".kit" / "vault-points.json").read_bytes() == record,
     "video": [vids[0]["state"], vids[0]["key"], vids[0]["words"]],
     "at": {n: P.at(v, pts()[n]) for n in ("a.jpg", "b.jpg")}, "changed_words": P.OUR_WORDS["changed"]})
""", dict(env, T50_B_NEW=pretend_photo("b.jpg, edited and saved again").decode("utf-8")))
    ok = code == 0 and got is not None
    check("T50: a photo whose time moved and whose bytes did not still reads 'here' (it read 'changed since you added it')",
          ok and all(got["first"][n] == "here" for n in ("a.jpg", "c.jpg", "d.jpg")), got and got["first"] or text)
    check("T50: the same for a pointed video, and its line on the reel page is empty",
          ok and got["first"]["clip.mov"] == "here" and got["video"][0] == "here" and got["video"][2] == "", got and (got["first"], got["video"]))
    check("T50: a page is told nothing is wrong with it (no 'changed' label on its tile)", ok and got["at"]["a.jpg"] is None, got and got["at"])
    check("stays the same: a photo that really was saved again (the same size, other bytes) still reads 'changed'",
          ok and got["first"]["b.jpg"] == "changed" and got["again"]["b.jpg"] == "changed"
          and (got["at"]["b.jpg"] or {}).get("s") == "changed" and (got["at"]["b.jpg"] or {}).get("w") == got["changed_words"], got and (got["first"], got["at"]))
    check("stays the same: a file with no first megabyte written down (it was only in iCloud when added) can't be asked: 'changed', as before",
          ok and got["no_head"] == "changed", got and got["no_head"])
    check("the price: one megabyte read per file whose time moved, once",
          ok and got["reads1"] == ["a.jpg", "b.jpg", "c.jpg", "clip.mov", "d.jpg"] and got["reads2"] == [], got and (got["reads1"], got["reads2"]))
    check("looking writes nothing: the library's record is byte for byte what it was", ok and got["record_same"] is True)
    check("the video's key on the reel page is the one it had (a reel's clips name their video by it)", ok and got["video"][1] == key0, got and (got["video"][1], key0))
    check("no file on the pretend drive was changed by any of it",
          {p.name: p.read_bytes() for p in shoot.iterdir() if p.name != "b.jpg"} == {n: b for n, b in before.items() if n != "b.jpg"})
    if not ok:
        return
    new = got["new"]

    # the command, in a program of its own (the proof's own last step)
    code, text = run("vault.py", "points", env=env)
    lines = {ln.split("|")[1].strip(): ln.split("|")[-1].strip() for ln in text.splitlines() if ln.count("|") == 3}
    check("T50: `vault.py points` says 'where it was' for the photos whose time moved, 'changed since it was added' for the one saved again",
          code == 0 and lines.get("a.jpg") == "where it was" and lines.get("c.jpg") == "where it was"
          and lines.get("clip.mov") == "where it was" and lines.get("b.jpg") == "changed since it was added", text)

    # used: the photo is copied; the save brings the recorded time of the photos up to date, never the video's
    code, text, got = py(T50_START + r"""
P.forget_drives()
seen = {n: state(n) for n in sorted(pts())}                 # this run saw whose time moved (a page's listing does this)
ida, idb = pts()["a.jpg"]["id"], pts()["b.jpg"]["id"]
used = P.use(v, ids=[ida])
refused = P.use(v, ids=[idb])
disk = on_disk()
out({"used": [used["ok"], used["copied"] == [ida], used["words"]], "copy": sorted(os.listdir(v / "Photos")),
     "copy_same": (v / "Photos" / "a.jpg").read_bytes() == (SHOOT / "a.jpg").read_bytes() if (v / "Photos" / "a.jpg").is_file() else None,
     "refused": [refused["ok"], refused["words"] == P.OUR_WORDS["changed"], [s["state"] for s in refused["stuck"]]],
     "times": {n: p["mtime"] for n, p in disk.items()}, "heads_kept": all(disk[n].get("head") for n in disk),
     "key": P.video_key(pts()["clip.mov"]), "video_state": state("clip.mov")})
""", env)
    ok = code == 0 and got is not None
    check("T50: a photo whose time moved can be used again: its checked copy is made in the library (it was refused as 'changed')",
          ok and got["used"][:2] == [True, True] and got["copy"] == ["a.jpg"] and got["copy_same"] is True, got or text)
    check("stays the same: the photo that really was saved again is refused with the 'changed' line, and nothing is copied",
          ok and got["refused"] == [False, True, ["changed"]] and "b.jpg" not in got["copy"], got and (got["refused"], got["copy"]))
    check("T50: at that save the photos' recorded time is brought up to date (c.jpg and d.jpg too: seen in this run)",
          ok and all(got["times"][n] == new[n] and new[n] != times0[n] for n in ("a.jpg", "c.jpg", "d.jpg")), got and (got["times"], new, times0))
    check("... the saved-again photo's line is left exactly as it was", ok and got["times"]["b.jpg"] == times0["b.jpg"], got and got["times"])
    check("... and the video's recorded time is left alone, so its key does not move; it still reads 'here'",
          ok and got["times"]["clip.mov"] == times0["clip.mov"] and got["key"] == key0 and got["video_state"] == "here", got and (got["times"], got["key"]))

    # the next run: the megabyte is not read again for the photos brought up to date
    code, text, got = py(T50_START + r"""
P.forget_drives()
seen = {n: state(n) for n in ("c.jpg", "d.jpg", "clip.mov")}
out({"seen": seen, "reads": sorted(READS)})
""", env)
    ok = code == 0 and got is not None
    check("T50: the next run reads no megabyte for the photos brought up to date (only the video's, whose time is left alone)",
          ok and set(got["seen"].values()) == {"here"} and got["reads"] == ["clip.mov"], got or text)

    # adding the same folder again after the clocks change once more
    code, text, got = py(T50_START + r"""
new_c = move_time("c.jpg", 7200)
new_clip = move_time("clip.mov", 7200)
key0 = P.video_key(pts()["clip.mov"])
n_before = len(pts())
res = P.point([SHOOT / "c.jpg", SHOOT / "clip.mov", SHOOT / "b.jpg"], v)
disk = on_disk()
out({"added": res["added"], "there": res["there"], "ids": len(res["ids"]), "n": [n_before, len(pts())],
     "c": [disk["c.jpg"]["mtime"], new_c, "again" in disk["c.jpg"]], "key": [key0, P.video_key(pts()["clip.mov"])],
     "b": [state("b.jpg"), "again" in disk["b.jpg"]], "words": res["words"]})
""", env)
    ok = code == 0 and got is not None
    check("T50: the same folder added again: files whose time moved are 'already in your library', not 'added'; the one saved again is pointed at as it is now, as before",
          ok and got["added"] == 1 and got["there"] == 2 and got["ids"] == 3 and got["n"][0] == got["n"][1], got or text)
    check("... the photo's recorded time follows, the video's key stays, and the saved-again photo reads 'here' again (added again, as before)",
          ok and got["c"][0] == got["c"][1] and got["c"][2] is False and got["key"][0] == got["key"][1] and got["b"] == ["here", True], got)

    # the Assistant folder itself is on such a drive: the library's own kept copy moves an hour too
    code, text, got = py(T50_START + r"""
drives_file = os.environ["STUDIO_DRIVES_FOR_TESTS"]
drives = json.load(open(drives_file))
def plugged(on):
    json.dump([d for d in drives if on or d["name"] != "VFATDRV"], open(drives_file, "w"))
    P.forget_drives()
def move_copy(name, by=3600):
    c = v / "Photos" / name
    st = c.stat()
    os.utime(c, (st.st_atime, st.st_mtime + by))
    return int(c.stat().st_mtime)
def listed():
    vault.relist(v, quick=True)
    return sorted((r["n"], Path(r["file"]).name) for r in vault._rows(v / ".kit" / "sheet.json"))
i, k = pts()["a.jpg"]["id"], pts()["d.jpg"]["id"]
P.keep(v, pid=i)
P.keep(v, pid=k)
rows0 = listed()
READS.clear()
quiet = [state("a.jpg"), list(READS)]
moved = move_copy("a.jpg")
plugged(False)
away = [state("a.jpg"), P.use(v, ids=[i])["ok"]]
plugged(True)
used = P.use(v, ids=[i, pts()["c.jpg"]["id"]])                  # (c.jpg is copied now, so the record is saved)
rows1 = listed()
d = v / "Photos" / "d.jpg"                                      # a copy really saved over: the same size, other bytes
d.write_bytes(os.environ["T50_D_NEW"].encode("utf-8"))
move_copy("d.jpg", 7200)        # two hours, not one: the copy carries its photo's time (an hour on), so one hour could land on that very second
out({"quiet": quiet, "away": away, "used": [used["ok"], used["shared"]], "rows0": rows0, "rows1": rows1, "time": [on_disk()["a.jpg"]["copied_mtime"], moved],
     "over": P.copy_of(v, pts()["d.jpg"]) is None})
""", dict(env, T50_D_NEW=pretend_photo("d.jpg, saved over in the library").decode("utf-8")))
    ok = code == 0 and got is not None
    check("T50: a kept copy whose time moved is still the kept copy, also with the photo's own drive unplugged (it said to plug that drive in)",
          ok and got["away"] == ["copied", True], got or text)
    check("T50: ... with the drive back it is not forgotten and listed twice, and its recorded time follows at the next save",
          ok and got["used"] == [True, []] and len(got["rows1"]) == len(got["rows0"]) and got["time"][0] == got["time"][1], got)
    check("stays the same: with no time moved nothing is read; a copy really saved over is not the copy any more", ok and got["quiet"] == ["copied", []] and got["over"] is True, got)


# ---------------------------------------------------------------- N26

N26_START = r"""
import single_posts as SP, posts
content = posts.home() / posts.CONTENT_NAME
def listing():
    return sorted(n for n in os.listdir(content) if not n.startswith("."))
def kits():
    return [k.name for k in SP.standing_kits()]
def stopped(fn):
    try:
        return ["made", str(fn())]
    except SP.Trouble as t:
        return ["stopped", str(t)]
"""


def N26(work):
    group("N26: the Single posts kit's record can't be read for a moment")
    first_kit = r"""
none_yet = [kits(), SP.standing_kit(make=False)]
kit = SP.standing_kit()
rec = json.loads((kit / ".kit" / "kit.json").read_text(encoding="utf-8"))
again = SP.standing_kit("photos")
out({"none_yet": none_yet, "kit": kit.name, "again": again.name, "listing": listing(), "kits": kits(),
     "rec": {k: rec.get(k) for k in ("name", "folder", "single", "singles", "source", "photos")},
     "mark": (kit / ".kit" / "single-post").read_text(encoding="utf-8"),
     "folders": sorted(n for n in os.listdir(kit) if not n.startswith("."))})
"""

    # the ordinary day, in a world of its own where nothing ever goes wrong
    base, drives, env = world(work, "n26-ordinary")
    code, text, got = py(N26_START + first_kit, env)
    ok = code == 0 and got is not None
    check("the ordinary day: with none yet, the first Single posts kit is made exactly as before (its name, its record, its mark, its folders)",
          ok and got["none_yet"] == [[], None] and got["kit"] == "Single posts" and got["listing"] == ["Single posts"]
          and got["rec"] == {"name": "Single posts", "folder": "Single posts", "single": True, "singles": True, "source": "single-posts", "photos": []}
          and got["mark"] == "singles" and got["folders"] == ["Footage", "Music", "Photos", "Talking"], got or text)
    check("the ordinary day: asked again, it is the same kit, and no second one is made", ok and got["again"] == "Single posts" and got["kits"] == ["Single posts"], got)
    code, text, got = py(N26_START + r"""
t0 = time.monotonic()
for _ in range(20):
    kits()
took = time.monotonic() - t0
url = stopped(lambda: SP.make_empty("photos"))
posts_now = [p["kind"] for p in SP.load_posts(content / "Single posts")["posts"]]
SP._full = lambda kit, kind: True
made = stopped(lambda: SP.standing_kit("photos").name)
out({"url": url, "posts": posts_now, "made": made, "listing": listing(), "kits": kits(), "took": took})
""", env)
    ok = code == 0 and got is not None
    check("the ordinary day: + New single post makes its post in the one Single posts kit",
          ok and got["url"][0] == "made" and "kit=Single%20posts&" in got["url"][1] and got["posts"] == ["photos"], got or text)
    check("the ordinary day: when the Single posts kit has no room left for that kind, the next one is made ('Single posts 2')",
          ok and got["made"] == ["made", "Single posts 2"] and got["kits"] == ["Single posts", "Single posts 2"]
          and got["listing"] == ["Single posts", "Single posts 2"], got)
    check("the ordinary day: finding the Single posts kit waits for nothing", ok and got["took"] < 1.0, got and got["took"])

    # the faults, in another world
    base, drives, env = world(work, "n26")
    content = drives["PHOTODRV"] / "The Assistant" / "Your Content"
    code, text, got = py(N26_START + first_kit, env)
    if code != 0 or got is None or got["kits"] != ["Single posts"]:
        check("the pretend Single posts kit was made", False, text)
        return
    rec_file = content / "Single posts" / ".kit" / "kit.json"
    good = rec_file.read_bytes()

    # other folders that are NOT the standing kit, each with a record that can't be read, or none
    for name, mark, rec in (("2026-11-01 Beach", None, b'{"name": "Bea'),           # a shoot's kit, its record cut short
                            ("Clip one", "run-1234", b'{"name": "Cl'),               # a version 11 single post (its own mark), record cut short
                            ("Single posts 7", None, None)):                          # named for it, no record at all
        (content / name / ".kit").mkdir(parents=True)
        if mark:
            (content / name / ".kit" / "single-post").write_text(mark, encoding="utf-8")
        if rec is not None:
            (content / name / ".kit" / "kit.json").write_bytes(rec)
    others = ["2026-11-01 Beach", "Clip one", "Single posts", "Single posts 7"]

    def faulty(label, how):
        code, text, got = py(N26_START + r"""
t0 = time.monotonic()
first = kits()
took = time.monotonic() - t0
t0 = time.monotonic()
second = kits()
took2 = time.monotonic() - t0
reader = SP.standing_kit(make=False)
out({"kits": first, "second": second, "took": took, "took2": took2, "reader": reader.name if reader else None,
     "new_kit": stopped(lambda: SP.standing_kit().name), "new_kit_kind": stopped(lambda: SP.standing_kit("photos").name),
     "new_post": stopped(lambda: SP.make_empty("photos")), "line": SP.OUR_WORDS.get("kit_unread") or "(no such line)", "listing": listing()})
""", env)
        ok = code == 0 and got is not None
        check(f"N26 ({label}): it is still the Single posts kit (it was 'no Single posts kit at all')",
              ok and got["kits"] == ["Single posts"] and got["second"] == ["Single posts"] and got["reader"] == "Single posts", got or text)
        check(f"N26 ({label}): a new single post is stopped in plain words, by the kit and by + New single post",
              ok and got["new_kit"] == ["stopped", got["line"]] and got["new_kit_kind"] == ["stopped", got["line"]] and got["new_post"] == ["stopped", got["line"]]
              and "I can't read my notes about your single posts" in got["line"] and "/" not in got["line"], got)
        check(f"N26 ({label}): no second 'Single posts 2' is made, and nothing else is either", ok and got["listing"] == others, got and got["listing"])
        check(f"N26 ({label}): the record is read again for about a second, once; the next look does not wait again",
              ok and (how == "missing" or (0.8 <= got["took"] < 5 and got["took2"] < 0.5)), got and (got["took"], got["took2"]))

    mark_file = rec_file.with_name("single-post")
    rec_file.write_bytes(good[: len(good) // 2])                # cut short: damaged, or a save caught half way
    mark_file.unlink()                                          # ... and only its name says what it is: stopped, never guessed
    faulty("its record is cut short, and its mark is gone", "damaged")
    check("... and the cut-short record itself was not touched", rec_file.read_bytes() == good[: len(good) // 2])
    mark_file.write_text("singles", encoding="utf-8")
    rec_file.write_bytes(good)

    # damaged for good, in a folder that carries the kit's own mark: there is a way out, and no second kit
    code, text, got = py(N26_START + r"""
rec_file = content / "Single posts" / ".kit" / "kit.json"
SP.make_empty("photos")
had = SP.load_posts(rec_file.parent.parent)["posts"]
cut = rec_file.read_bytes()[:40]
rec_file.write_bytes(cut)
looked = [kits(), rec_file.read_bytes() == cut]                 # a page that only looks repairs nothing
made = [stopped(lambda: SP.make_empty("photos"))[0] for _ in range(2)]
rec = json.loads(rec_file.read_text(encoding="utf-8"))
aside = [p for p in rec_file.parent.iterdir() if ".damaged-" in p.name]
out({"looked": looked, "made": made, "listing": listing(), "rec": {k: rec.get(k) for k in ("name", "folder", "single", "singles", "source", "photos")},
     "aside": [p.read_bytes() == cut for p in aside], "kept": [p["id"] for p in SP.load_posts(rec_file.parent.parent)["posts"]][:len(had)] == [p["id"] for p in had],
     "n": len(SP.load_posts(rec_file.parent.parent)["posts"]) - len(had)})
""", env)
    ok = code == 0 and got is not None
    check("N26: a record damaged for good no longer refuses every new single post for ever: it is written again and the posts are made in the same kit",
          ok and got["made"] == ["made", "made"] and got["listing"] == others and got["n"] == 2
          and got["rec"] == {"name": "Single posts", "folder": "Single posts", "single": True, "singles": True, "source": "single-posts", "photos": []}, got or text)
    check("N26: ... the damaged bytes are kept beside it, once; the single posts already there are all there; only looking repaired nothing",
          ok and got["aside"] == [True] and got["kept"] is True and got["looked"] == [["Single posts"], True], got)
    for p in rec_file.parent.iterdir():
        if ".damaged-" in p.name:
            p.unlink()
    (rec_file.parent / "single-posts.json").unlink()            # as it was before this part
    rec_file.write_bytes(good)

    # a shoot of their own whose name only looks like it; and the order when one record can't be read
    code, text, got = py(N26_START + r"""
c = content / "Single posts 2024"
(c / ".kit").mkdir(parents=True)
(c / ".kit" / "kit.json").write_text('{"name": "Sing', encoding="utf-8")
a = kits()
full = SP._full
SP._full = lambda kit, kind: True
two = SP.standing_kit("photos")
SP._full = full
f = two / ".kit" / "kit.json"
healthy = kits()
f.write_bytes(f.read_bytes()[:30])
b = kits()
out({"a": a, "two": two.name, "healthy": healthy, "b": b, "newest": SP.standing_kit(make=False).name})
import shutil
shutil.rmtree(c)
shutil.rmtree(two)
""", env)
    ok = code == 0 and got is not None
    check("N26: a shoot called 'Single posts 2024' with a damaged record is not taken for the Single posts kit", ok and got["a"] == ["Single posts"], got or text)
    check("N26: with two kits and the newer one's record unreadable, the newer one is still the newest",
          ok and got["two"] == "Single posts 2" and got["healthy"] == got["b"] == ["Single posts", "Single posts 2"] and got["newest"] == "Single posts 2", got)
    if WINDOWS or (hasattr(os, "geteuid") and os.geteuid() == 0):
        skip("N26 (its record can't be opened)", "this computer can't play a file that refuses to open")
    else:
        os.chmod(rec_file, 0)                                   # there, and it will not open (a drive hiccup; a PC's file in use)
        try:
            faulty("its record can't be opened", "busy")
        finally:
            os.chmod(rec_file, 0o644)
        check("... and the record that would not open was not touched", rec_file.read_bytes() == good)

    # only a moment: whole again while it is being read again
    rec_file.write_bytes(b"")
    code, text, got = py(N26_START + r"""
import threading
rec_file = content / "Single posts" / ".kit" / "kit.json"
good = os.environ["N26_GOOD"].encode("utf-8")
def mend():
    time.sleep(0.3)
    tmp = rec_file.with_name("kit.json.mend.tmp")
    tmp.write_bytes(good)
    os.replace(tmp, rec_file)
threading.Thread(target=mend).start()
got = stopped(lambda: SP.standing_kit("photos").name)
out({"got": got, "listing": listing(), "kits": kits()})
""", dict(env, N26_GOOD=good.decode("utf-8")))
    ok = code == 0 and got is not None
    check("N26: a record that is empty for an instant and whole a moment later: read again, and the kit is used with no stop",
          ok and got["got"] == ["made", "Single posts"] and got["listing"] == others and got["kits"] == ["Single posts"], got or text)

    # readable again: a new single post goes into the one kit
    rec_file.write_bytes(good)
    code, text, got = py(N26_START + r"""
url = stopped(lambda: SP.make_empty("photos"))
out({"url": url, "listing": listing(), "kits": kits(), "posts": [p["kind"] for p in SP.load_posts(content / "Single posts")["posts"]]})
""", env)
    ok = code == 0 and got is not None
    check("N26: once the record reads again, + New single post makes its post in the one Single posts kit",
          ok and got["url"][0] == "made" and "kit=Single%20posts&" in got["url"][1] and got["listing"] == others
          and got["kits"] == ["Single posts"] and got["posts"] == ["photos"], got or text)

    # a kit with no room left is full whether or not its record reads: the next one is made, as it always was
    rec_file.write_bytes(good[: len(good) // 2])
    code, text, got = py(N26_START + r"""
SP._full = lambda kit, kind: True
made = stopped(lambda: SP.standing_kit("photos").name)
out({"made": made, "listing": listing(), "kits": kits()})
""", env)
    ok = code == 0 and got is not None
    check("N26: a Single posts kit with no room left still gets its next kit while its record can't be read, and both are listed",
          ok and got["made"] == ["made", "Single posts 2"] and got["kits"] == ["Single posts", "Single posts 2"], got or text)
    rec_file.write_bytes(good)


# ---------------------------------------------------------------- pictures, for the groups that put a photo in a post

def png(w, h, rgb):
    """A real, tiny PNG in plain Python (no Pillow), stored with no squeezing: every colour is the same number of
    bytes, so "saved again, the same size" can be played with a photo a post kit's list can measure."""
    import struct
    import zlib
    raw = b"".join(b"\x00" + bytes(rgb) * w for _ in range(h))

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 0)) + chunk(b"IEND", b""))


def names_of(got):
    """What a group's `stopped(...)` answered, as the names that are in (or the stop itself)."""
    return sorted(x["name"] for x in got[1]) if isinstance(got, list) and len(got) == 2 and got[0] == "in" else got


def can_measure():
    """Can this computer measure a picture (a post kit's numbered list needs it)? A Mac's own sips, or Pillow."""
    if sys.platform == "darwin":
        return True
    import importlib.util
    return importlib.util.find_spec("PIL") is not None


LIB_START = r"""
import arrange, vault, vault_points as P, kit_points as KP, library_page as L, single_posts as SP, new_kit_box as B
arrange.start_previews = lambda kit: False      # no small copies are made in the background
READS = []
def _counting(mod):
    real = mod.head_hash
    def counted(path):
        READS.append(Path(path).name)
        return real(path)
    mod.head_hash = counted
_counting(P)
_counting(KP)
STARTED = []
B._start_job = lambda tid: STARTED.append(tid)  # the box's own detached job is never started by this test
RUNS = []
_copy_run = B.copy_run
def counted_run(*a, **k):
    RUNS.append(1)
    return _copy_run(*a, **k)
B.copy_run = counted_run
v, _made = vault.ensure()
def rows():
    vault.relist(v, quick=True)
    return {Path(r["file"]).name: r for r in vault._json(v / ".kit" / "sheet.json")["photos"]}
def pid(name):
    return "p%d" % rows()[name]["n"]
def stopped(fn):
    try:
        return ["in", fn()]
    except B.Trouble as t:
        return ["stopped", str(t)]
def names(got):
    return sorted(x["name"] for x in got[1]) if got[0] == "in" else got
def listing(d):
    return sorted(os.listdir(d)) if Path(d).is_dir() else []
def box_runs():
    import new_shoot
    h, _there = new_shoot.where_home()
    return B.read_log(h).get("runs") or []
"""


# ---------------------------------------------------------------- D13 (the library's half)

D13_START = r"""
import arrange, vault, vault_points as P
arrange.start_previews = lambda kit: False
v, _made = vault.ensure()
def pointed():
    return sorted(p["name"] for p in P.load(v).values())
def tree(d):
    return sorted(str(p.relative_to(d)) for p in Path(d).rglob("*") if p.is_file())
"""


def D13(work):
    group("D13, the library's half: a hidden .icloud stand-in is a photo that is not on this computer, never nothing")
    base, drives, env = world(work, "d13")
    plain = drives["PHOTODRV"] / "Plain exports"
    cloudy = drives["PHOTODRV"] / "Cloud exports"
    only = drives["PHOTODRV"] / "Only in the cloud"
    for d in (plain, cloudy / "more", cloudy / ".hidden", only):
        d.mkdir(parents=True)
    for n in ("x.jpg", "y.jpg", "z.mov", ".DS_Store"):
        (plain / n).write_bytes(pretend_photo("plain " + n))
    for n in ("a.jpg", "b.jpg", "clip.mov"):
        (cloudy / n).write_bytes(pretend_photo("cloudy " + n))
    stubs = (".c.jpg.icloud", ".d.JPG.icloud", ".movie.mov.icloud",     # three the library takes, only in iCloud
             ".raw.CR3.icloud", ".notes.txt.icloud",                   # not kinds the library takes: nothing, as before
             ".b.jpg.icloud",                                          # a leftover beside the photo itself: nothing
             "more/.e.png.icloud", ".hidden/.f.jpg.icloud")            # one in a folder below; one in a hidden folder (never looked in)
    for n in stubs:
        (cloudy / n).write_bytes(b"bplist00-stand-in-for-" + n.encode("utf-8"))
    for n in (".p.jpg.icloud", ".q.mov.icloud"):
        (only / n).write_bytes(b"bplist00-stand-in-for-" + n.encode("utf-8"))
    before = {p: p.read_bytes() for d in (cloudy, only) for p in d.rglob("*") if p.is_file()}
    env = dict(env, D13_PLAIN=str(plain), D13_CLOUDY=str(cloudy), D13_ONLY=str(only))

    code, text, got = py(D13_START + r"""
res = P.point_folder(v, os.environ["D13_PLAIN"])
out({"words": res["words"], "ok": res["ok"], "added": res["added"], "left": res["left"], "unread": res["unread"],
     "not_here": res.get("not_here", []), "pointed": pointed()})
""", env)
    ok = code == 0 and got is not None
    check("the ordinary day: a folder with no .icloud stand-in is added exactly as before, word for word",
          ok and got["words"] == "Added 2 photos and 1 video to your library. They stay where they are: nothing was copied or moved."
          and got["ok"] is True and got["added"] == 3 and got["left"] == {} and got["unread"] == [] and got["not_here"] == []
          and got["pointed"] == ["x.jpg", "y.jpg", "z.mov"], got or text)

    code, text, got = py(D13_START + r"""
import this_computer
res = P.point_folder(v, os.environ["D13_CLOUDY"])
again = P.point_folder(v, os.environ["D13_CLOUDY"])
out({"words": res["words"], "ok": res["ok"], "added": res["added"], "left": res["left"], "unread": res["unread"],
     "not_here": sorted(res.get("not_here", ["(no such answer)"])), "pointed": pointed(),
     "again": [again["added"], again["there"], sorted(again.get("not_here", [])), again["words"]],
     "where": [this_computer.COMPUTER, this_computer.FILES_APP]})
""", env)
    ok = code == 0 and got is not None
    check("D13: + Add a shoot names the photos and the video that are only in iCloud (they were passed over without a word)",
          ok and got["not_here"] == ["c.jpg", "d.JPG", "e.png", "movie.mov"], got and got["not_here"] or text)
    check("D13: its words say so, after what was added, in plain words with no path",
          ok and got["words"] == ("Added 2 photos and 1 video to your library. They stay where they are: nothing was copied or moved."
                                  f" 4 more are only in iCloud, not on this {got['where'][0]} yet, so they weren't added."
                                  f" Open that folder in {got['where'][1]}, download them, then add them again."), got and got["words"])
    check("D13: nothing is pointed at for a stand-in; what is on this computer is added as before",
          ok and got["added"] == 3 and got["ok"] is True and got["unread"] == [] and got["pointed"] == ["a.jpg", "b.jpg", "clip.mov", "x.jpg", "y.jpg", "z.mov"], got)
    check("stays the same: a stand-in for a kind the library does not take, a leftover beside the photo itself, and a hidden folder count as nothing, as before",
          ok and got["left"] == {} and "raw.CR3" not in got["not_here"] and "b.jpg" not in got["not_here"] and "f.jpg" not in got["not_here"], got)
    check("D13: the same folder again adds nothing twice and says the same four again",
          ok and got["again"][:3] == [0, 3, ["c.jpg", "d.JPG", "e.png", "movie.mov"]] and "4 more are only in iCloud" in got["again"][3], got and got["again"])

    code, text, got = py(D13_START + r"""
res = P.point_folder(v, os.environ["D13_ONLY"])
C = Path(os.environ["D13_CLOUDY"])
one = P.point([C / ".c.jpg.icloud", C / ".notes.txt.icloud", C / ".raw.CR3.icloud", C / ".b.jpg.icloud"], v)
out({"words": res["words"], "added": res["added"], "not_here": sorted(res.get("not_here", [])), "none": P.OUR_WORDS["none"],
     "one": [one.get("not_here"), one["left"], one["added"], one["words"]], "pointed": pointed()})
""", env)
    ok = code == 0 and got is not None
    check("D13: a folder whose photos are ALL only in iCloud is never 'No finished photos or videos there'",
          ok and got["added"] == 0 and got["not_here"] == ["p.jpg", "q.mov"] and not got["words"].startswith(got["none"])
          and got["words"].startswith("Nothing was added: the 1 photo and 1 video there are only in iCloud"), got or text)
    check("D13: handed a stand-in by name (a list of files), it is 'not on this computer', not 'another file'; the others count as before",
          ok and got["one"][0] == ["c.jpg"] and got["one"][1] == {"other file": 3} and got["one"][2] == 0
          and got["one"][3].startswith("Nothing was added: the 1 photo there is only in iCloud") and "download it, then add it again" in got["one"][3],
          got and got["one"])

    # a photo the library already points at, since gone up to iCloud (an older Mac leaves only the stand-in)
    (cloudy / "a.jpg").rename(base / "a.jpg, taken away by the test")
    (cloudy / ".a.jpg.icloud").write_bytes(b"bplist00-stand-in-for-a.jpg")
    code, text, got = py(D13_START + r"""
res = P.point_folder(v, os.environ["D13_CLOUDY"])
a = next(p for p in P.load(v).values() if p["name"] == "a.jpg")
out({"added": res["added"], "there": res["there"], "not_here": sorted(res.get("not_here", ["(no such answer)"])),
     "has_a": a["id"] in res["ids"], "state": P.where(v, a)["state"], "pointed": pointed()})
""", env)
    ok = code == 0 and got is not None
    check("D13: a photo the library already points at, now only in iCloud, is 'already in your library' (its tile says In iCloud), not a fifth missing one",
          ok and got["added"] == 0 and got["there"] == 3 and got["has_a"] is True and got["state"] == "cloud"
          and got["not_here"] == ["c.jpg", "d.JPG", "e.png", "movie.mov"], got or text)
    (cloudy / ".a.jpg.icloud").unlink()                         # the test's own stand-in
    (base / "a.jpg, taken away by the test").rename(cloudy / "a.jpg")

    code, text = run("vault.py", "add", only, env=env)
    check("D13: the chat's `vault.py add` names each one, and its first line is the plain one",
          code == 0 and "Nothing was added: the 1 photo and 1 video there are only in iCloud" in text
          and "Only in iCloud, not on this computer, not added: p.jpg" in text and "Only in iCloud, not on this computer, not added: q.mov" in text, text)
    check("no stand-in, and no file beside one, was changed or removed by any of it",
          {p: p.read_bytes() for d in (cloudy, only) for p in d.rglob("*") if p.is_file()} == before)


# ---------------------------------------------------------------- N23 (the library's half)

N23_START = LIB_START + r"""
SHOOT, EXP = Path(os.environ["N23_SHOOT"]), Path(os.environ["N23_EXP"])
kit = SP.standing_kit()
def saved_again(path, data):
    # other bytes, the same size, the same time: what a save within the same second leaves behind
    st = path.stat()
    assert len(data) == st.st_size
    path.write_bytes(data)
    os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns))
def state(name):
    return P.where(v, next(p for p in P.load(v).values() if p["name"] == name))["state"]
"""


def N23(work):
    group("N23, the library's half: a library photo saved again in the same second never goes into a single post unnoticed")
    if not can_measure():
        skip("N23 (the library's half)", "this computer can't measure a picture (no sips, no Pillow), so no single post can be filled")
        return
    base, drives, env = world(work, "n23")
    shoot = drives["PHOTODRV"] / "Finals"
    exp = drives["PHOTODRV"] / "Wedding exports"
    shoot.mkdir()
    exp.mkdir()
    for i, n in enumerate(("a.png", "b.png", "c.png", "d.png")):
        (shoot / n).write_bytes(png(90, 60, (200, 40 * i, 10)))
    for i, n in enumerate(("w1.png", "w2.png")):
        (exp / n).write_bytes(png(80, 100, (20, 60 * i, 210)))
    env = dict(env, N23_SHOOT=str(shoot), N23_EXP=str(exp), N23_NEW=png(90, 60, (10, 10, 200)).hex())
    code, text = run("new_kit_box.py", "new", "Wedding", exp / "w1.png", exp / "w2.png", env=env)
    member = code == 0
    if not member:
        check("a pretend post kit that points at its photos was made", False, text)

    code, text, got = py(N23_START + r"""
res = P.point(sorted(SHOOT.iterdir()), v)
ids = [pid(n) for n in ("a.png", "b.png", "c.png")]
READS.clear()
looked = L.resolve(ids)
reads_look = list(READS)
got = stopped(lambda: L.link_into(kit.name, [pid("a.png")], "Photos"))
out({"added": res["added"], "looked": [len(looked[0]), looked[1]], "reads_look": reads_look, "got": got, "reads_use": list(READS),
     "same": (kit / "Photos" / "a.png").read_bytes() == (SHOOT / "a.png").read_bytes() if (kit / "Photos" / "a.png").is_file() else None,
     "runs": len(RUNS), "box": [r["status"] for r in box_runs()]})
""", env)
    ok = code == 0 and got is not None
    check("the ordinary day: a look at library photos (no press) reads not a byte of them", ok and got["looked"] == [3, 0] and got["reads_look"] == [], got or text)
    check("the ordinary day: an unchanged library photo goes into a single post exactly as before (the same file, in one go)",
          ok and names_of(got["got"]) == ["a.png"] and got["got"][1][0]["linked"] is (not os.environ.get("STUDIO_NO_LINK_FOR_TESTS"))
          and got["same"] is True and got["runs"] == 1 and got["box"][-1] == "done", got)
    # (joined with the points area's N22: the box's own mark of what was chosen is a second look at that megabyte)
    check("the price: one megabyte of that one photo is read at the press, twice at most", ok and set(got["reads_use"]) == {"a.png"} and len(got["reads_use"]) <= 2, got and got["reads_use"])
    if not ok:
        return

    code, text, got = py(N23_START + r"""
saved_again(SHOOT / "b.png", bytes.fromhex(os.environ["N23_NEW"]))
P.forget_drives()
b, c = pid("b.png"), pid("c.png")
runs0 = len(box_runs())
look = [state("b.png"), len(L.resolve([b])[0])]
linked = stopped(lambda: L.link_into(kit.name, [b], "Photos"))
both = stopped(lambda: L.link_into(kit.name, [b, c], "Photos"))
made = L.make("photos", [b])
url = SP.make_empty("photos")
piece = SP.piece_now(kit, "reel")
added = L.add_to_post(kit.name, piece, [b])
post = next(p for p in SP.load_posts(kit)["posts"] if "reel" in p and "reel:" + str(p["reel"]) == piece)
with B._TRAY:
    tray = B.tray_new("single")
    B.tray_save(tray)
boxed = L.box_library(tray["id"], [b])
used = vault.use(v, [rows()["b.png"]["n"]])
READS.clear()
after = [state("b.png"), len(L.resolve([b])[0]), list(READS), sorted((P.load(v)[rows()["b.png"]["pt"]].get("other") or {}).keys())]
out({"look": look, "after": after, "linked": linked, "both": both, "made": [made[0], made[1].get("ok"), made[1].get("words")], "started": len(STARTED),
     "added": [added[0], added[1].get("ok"), added[1].get("words")], "post": [post.get("photos"), post.get("videos")],
     "boxed": [boxed[1].get("ok"), len(B.tray_load(tray["id"])["items"]), boxed[1].get("note")],
     "used": [used["ok"], used["words"]], "in": listing(kit / "Photos"), "runs": len(box_runs()) - runs0,
     "line": P.OUR_WORDS["changed"]})
""", env)
    ok = code == 0 and got is not None
    line = got["line"] if ok else ""
    check("stays the same: a page that only looks still sees it 'here' (its size and its time are the recorded ones; nothing is read)",
          ok and got["look"] == ["here", 1], got or text)
    check("N23: linked into a single post, the saved-again photo is held with the 'changed' line (it went in unnoticed)",
          ok and got["linked"] == ["stopped", line] and "b.png" not in got["in"], got and (got["linked"], got["in"]))
    check("N23: ... and with another photo beside it nothing is put in, as for any held photo", ok and got["both"] == ["stopped", line] and got["in"] == ["a.png"], got and (got["both"], got["in"]))
    check("N23: a new single post is not started from it", ok and got["made"] == [200, False, line] and got["started"] == 0, got and (got["made"], got["started"]))
    check("N23: the one-tap From your library does not add it to the open post", ok and got["added"] == [200, False, line] and got["post"] == [[], []], got and (got["added"], got["post"]))
    check("N23: the + New single post box does not take it into its tray, and says why", ok and got["boxed"][:2] == [True, 0] and line in (got["boxed"][2] or ""), got and got["boxed"])
    check("N23: not one line of a plan was written for it", ok and got["runs"] == 0, got and got["runs"])
    check("N23: from then on every page says 'changed' for it too, with nothing read (the record notes the other file it saw)",
          ok and got["after"] == ["changed", 0, [], ["head", "mtime_ns", "size"]], got and got["after"])
    check("stays the same: the checked door (Keep a copy, a reel made) refuses it too, as it always did", ok and got["used"] == [False, line], got and got["used"])

    code, text, got = py(N23_START + r"""
st = (SHOOT / "c.png").stat()
os.utime(SHOOT / "c.png", (st.st_atime, st.st_mtime + 3600))    # the clocks changed: its time moved, no byte did (T50)
P.forget_drives()
moved = stopped(lambda: L.link_into(kit.name, [pid("c.png")], "Photos"))
again = P.point([SHOOT / "b.png"], v)                           # the way out the line gives: add it to the library again
b_now = stopped(lambda: L.link_into(kit.name, [pid("b.png")], "Photos"))
b_pt = next(p for p in P.load(v).values() if p["name"] == "b.png")
once_more = P.point([SHOOT / "b.png"], v)
out({"moved": names(moved), "again": again["added"], "b_now": names(b_now), "note_gone": "other" not in b_pt, "b_state": state("b.png"),
     "once_more": [once_more["added"], once_more["there"]],
     "b_same": (kit / "Photos" / "b.png").read_bytes() == (SHOOT / "b.png").read_bytes() if (kit / "Photos" / "b.png").is_file() else None})
""", env)
    ok = code == 0 and got is not None
    check("stays the same: a photo whose time only moved (T50) still goes in", ok and got["moved"] == ["c.png"], got or text)
    check("N23: the way out the line gives works: added to the library again it is pointed at as it is now, and goes in (adding again said 'already in your library')",
          ok and got["again"] == 1 and got["b_now"] == ["b.png"] and got["b_same"] is True and got["note_gone"] is True and got["b_state"] == "here", got)
    check("stays the same: added once more after that, it is simply 'already in your library'", ok and got["once_more"] == [0, 1], got and got["once_more"])

    if member:
        code, text, got = py(N23_START + r"""
r = rows()
member_rows = {n: (r[n].get("kit"), vault.points_at(v.parent / r[n]["kit"])) for n in ("w1.png", "w2.png")}
READS.clear()
fine = stopped(lambda: L.link_into(kit.name, [pid("w2.png")], "Photos"))
out({"rows": member_rows, "fine": names(fine), "in": listing(kit / "Photos")})
""", env)
        ok = code == 0 and got is not None
        check("stays the same: a photo of a post kit that points goes from the library into a single post as before",
              ok and all(k and pts for k, pts in got["rows"].values()) and got["fine"] == ["w2.png"] and "w2.png" in got["in"], got or text)


    # the note about it can't be written: the refusal is the same plain one, and at once
    code, text, got = py(N23_START + r"""
import errno, subprocess
i = next(p["id"] for p in P.load(v).values() if p["name"] == "d.png")
saved_again(SHOOT / "d.png", bytes.fromhex(os.environ["N23_NEW"]))
holder = subprocess.Popen([sys.executable, "-c", "import sys, time; sys.path.insert(0, sys.argv[1]); import vault_points as P\nwith P._Held(sys.argv[2]):\n print('held', flush=True); time.sleep(20)",
                           sys.path[0], str(v)], stdout=subprocess.PIPE)
holder.stdout.readline()
t0 = time.monotonic()
w = P.for_use(v, P.load(v)[i])["state"]
took = time.monotonic() - t0
holder.kill()
holder.wait()
real = vault._write_whole
def full(path, *a, **k):
    if Path(path).name == P.POINTS:
        raise OSError(errno.ENOSPC, "No space left on device")
    return real(path, *a, **k)
vault._write_whole = full
u = P.use(v, ids=[i])
out({"busy": [w, took], "full": [u["ok"], u["words"] == P.OUR_WORDS["changed"]]})
""", env)
    ok = code == 0 and got is not None
    check("N23: with the library in use by another program, a saved-again photo is refused in a moment, not after five seconds", ok and got["busy"][0] == "changed" and got["busy"][1] < 2.5, got or text)
    check("N23: with the drive full, Keep a copy of it still answers with the 'changed' line (it ended in a Python error)", ok and got["full"] == [False, True], got or text)


# ---------------------------------------------------------------- T2 (the library's half)

T2_START = LIB_START + r"""
SHOOT = Path(os.environ["T2_SHOOT"])
kit = SP.standing_kit()
def partials():
    return [n for n in listing(kit / "Photos") if n.endswith(".studio-partial")]
"""


def _lock(path, on=True):
    import stat
    os.chflags(path, stat.UF_IMMUTABLE if on else 0)        # the test's own pretend photo: Locked, as Finder's Get Info sets it


def T2(work):
    group("T2, the library's half: a locked library photo never leaves a locked half-copy in a single post, and the rest carry on")
    if not can_measure():
        skip("T2 (the library's half)", "this computer can't measure a picture (no sips, no Pillow), so no single post can be filled")
        return
    base, drives, env = world(work, "t2")
    shoot = drives["PHOTODRV"] / "Locked finals"
    shoot.mkdir()
    for i, n in enumerate(("u1.png", "u2.png", "k1.png", "k2.png", "k3.png", "k4.png")):
        (shoot / n).write_bytes(png(90, 60, (30 * i, 200, 10)))
    before = {p.name: p.read_bytes() for p in shoot.iterdir()}
    env = dict(env, T2_SHOOT=str(shoot))

    code, text, got = py(T2_START + r"""
P.point(sorted(SHOOT.iterdir()), v)
got = stopped(lambda: L.link_into(kit.name, [pid("u1.png"), pid("u2.png")], "Photos"))
out({"got": got, "runs": len(RUNS), "partials": partials(), "status": [r["status"] for r in box_runs()],
     "skips": [m.get("skip") for r in box_runs() for m in r["moves"]]})
""", env)
    ok = code == 0 and got is not None
    check("the ordinary day: unlocked library photos go into a single post exactly as before, in one pass of the copy",
          ok and names_of(got["got"]) == ["u1.png", "u2.png"] and all(x["linked"] for x in got["got"][1]) and got["runs"] == 1
          and got["partials"] == [] and got["status"] == ["done"] and got["skips"] == [None, None], got or text)
    if not ok:
        return

    if not hasattr(os, "chflags") or sys.platform != "darwin":
        skip("T2 (a locked photo)", "only a Mac can play a photo that is Locked")
        return
    try:
        _lock(shoot / "k1.png")
        fault = r"""
ids = [pid("k1.png"), pid("k2.png"), pid("k3.png")]
got = stopped(lambda: L.link_into(kit.name, ids, "Photos"))
runs_first = len(RUNS)
again = stopped(lambda: L.link_into(kit.name, ids, "Photos"))
k1 = kit / "Photos" / "k1.png"
out({"got": names(got), "again": names(again), "runs": runs_first, "partials": partials(), "in": listing(kit / "Photos"),
     "k1_in": [k1.is_file(), this_computer.locked_mark(k1), k1.read_bytes() == (SHOOT / "k1.png").read_bytes() if k1.is_file() else None],
     "status": [r["status"] for r in box_runs()][1:], "skips": [m.get("skip") for r in box_runs() for m in r["moves"] if m.get("skip")],
     "src_locked": this_computer.locked_mark(SHOOT / "k1.png")})
"""
        code, text, got = py("import this_computer\n" + T2_START + fault, env)
        ok = code == 0 and got is not None
        check("T2: with one locked photo among three, the other two are in the single post (nothing got in, on every press)",
              ok and isinstance(got["got"], list) and {"k2.png", "k3.png"} <= set(got["got"]) and got["got"][0] != "stopped", got or text)
        check("T2: no locked half-copy is left in the post's Photos folder (it stayed there, locked, for good)", ok and got["partials"] == [], got and got["in"])
        k1_in = ok and got["k1_in"][0]
        check("T2: the locked photo itself is either in as an ordinary, unlocked copy of the same bytes, or left out and said in plain words",
              ok and isinstance(got["got"], list) and got["got"][:1] != ["stopped"]
              and ((k1_in and got["k1_in"][1] is False and got["k1_in"][2] is True)
                      or (not k1_in and (got["runs"] == 1 or ("is locked on your" in text and "couldn't be brought in" in text)))), got and (got["k1_in"], got["runs"]) or text)
        check("T2: the run is finished in the box's log (it stayed 'copying', and a new one was added on every press), and no line is left marked as unticked",
              ok and got["status"] and all(s in ("done", "problems") for s in got["status"]) and got["skips"] == [], got and (got["status"], got["skips"]))
        check("T2: the same press again adds nothing twice and leaves no half-copy",
              ok and got["again"] == got["got"] and got["again"][:1] != ["stopped"] and got["partials"] == []
              and not any("(2)" in n for n in got["in"]), got and (got["again"], got["in"]))
        check("the original is only looked at: still locked, the same bytes", ok and got["src_locked"] is True and (shoot / "k1.png").read_bytes() == before["k1.png"])

        _lock(shoot / "k4.png")
        code, text, got = py(T2_START + r"""
got = stopped(lambda: L.link_into(kit.name, [pid("k4.png")], "Photos"))
out({"got": got, "partials": partials(), "in": listing(kit / "Photos"), "last": box_runs()[-1]["status"]})
""", env)
        ok = code == 0 and got is not None
        said = ok and got["got"][0] == "stopped"
        check("T2: a locked photo ticked alone is either in, or the answer is the plain line with its way out (never 'press the button again to finish')",
              ok and got["partials"] == [] and got["last"] in ("done", "problems")
              and ((not said and names_of(got["got"]) == ["k4.png"])
                   or (said and "1 of these is locked on your" in got["got"][1] and "untick Locked" in got["got"][1]
                       and "/" not in got["got"][1] and "press the button again" not in got["got"][1])), got or text)

        # Keep a copy (and a photo used in a reel): the library's own copy road
        code, text, got = py("import this_computer\n" + T2_START + r"""
def idof(name):
    return next(p["id"] for p in P.load(v).values() if p["name"] == name)
plain = P.keep(v, pid=idof("k3.png"))                           # not locked
k = P.keep(v, pid=idof("k1.png"))                               # locked by the test
k_again = P.keep(v, pid=idof("k1.png"))
c = v / "Photos" / "k1.png"
out({"plain": [plain["ok"], plain["kept"], plain["words"] == P.OUR_WORDS["kept"],
               (v / "Photos" / "k3.png").read_bytes() == (SHOOT / "k3.png").read_bytes() if (v / "Photos" / "k3.png").is_file() else None],
     "k": [k["ok"], k["words"]], "again": [k_again["ok"], k_again["words"]], "lib": listing(v / "Photos"),
     "copy": [c.is_file(), this_computer.locked_mark(c), c.read_bytes() == (SHOOT / "k1.png").read_bytes() if c.is_file() else None],
     "src_locked": this_computer.locked_mark(SHOOT / "k1.png")})
""", env)
        ok = code == 0 and got is not None
        check("the ordinary day: Keep a copy of an unlocked library photo makes its checked copy, as before", ok and got["plain"] == [True, True, True, True], got or text)
        check("T2: Keep a copy of a locked library photo leaves no locked half-copy in the library's Photos folder (it did, and said 'Nothing was changed')",
              ok and not any(n.endswith(".studio-partial") for n in got["lib"]), got and got["lib"])
        check("T2: ... the copy is either kept (an ordinary, unlocked copy of the same bytes) or the line says it is locked and how to unlock it; the same on a second press",
              ok and ((got["k"][0] is True and got["copy"] == [True, False, True])
                      or (got["k"][0] is False and "is locked on your" in got["k"][1] and "untick Locked" in got["k"][1]
                          and got["k"][1].endswith("Nothing was changed.") and got["again"] == got["k"] and got["copy"][0] is False)), got)
        check("... and the original is still locked", ok and got["src_locked"] is True and (shoot / "k1.png").read_bytes() == before["k1.png"])

        # the guard itself: it only ever takes away what is provably a half-copy of that very file
        code, text, got = py("import this_computer, stat\n" + T2_START + r"""
photos = kit / "Photos"
src = SHOOT / "k1.png"                                          # locked by the test
free = SHOOT / "k2.png"                                         # not locked, the same size, other bytes
def put(name, data, lock=True):
    p = photos / name
    p.write_bytes(data)
    if lock:
        os.chflags(p, stat.UF_IMMUTABLE)
    return p
def ask(p, source):
    was = p.read_bytes()
    return [P.drop_locked_half_copy(p, source), p.exists() and p.read_bytes() == was]
data = src.read_bytes()
res = {}
p1 = put("a.png.studio-partial", data)
res["other_bytes"] = ask(p1, free)
p2 = put("b.png.studio-partial", data, lock=False)
res["not_locked"] = ask(p2, src)
p3 = put("c.png.studio-partial", data, lock=False)
os.link(p3, photos / "their own name.png")
os.chflags(p3, stat.UF_IMMUTABLE)
res["second_name"] = ask(p3, src) + [(photos / "their own name.png").is_file()]
p4 = put("d.png.studio-partial", data[:100])
res["other_size"] = ask(p4, src)
p5 = put("theirs.png", data)
res["other_name"] = ask(p5, src)
p6 = put("e.png.studio-partial", data)
res["ours"] = ask(p6, src) + [this_computer.locked_mark(src), src.read_bytes() == data]
for p in (p1, p3, p4, p5):
    os.chflags(p, 0)
for p in (p1, p2, p3, p4, p5, photos / "their own name.png"):
    p.unlink()
out(res)
""", env)
        ok = code == 0 and got is not None
        check("T2: a file that is not that photo byte for byte is never touched, half-copy's name or not", ok and got["other_bytes"] == [False, True] and got["other_size"] == [False, True], got or text)
        check("T2: nor one that is not locked, one that has a second name, or one without the half-copy's name",
              ok and got["not_locked"] == [False, True] and got["second_name"] == [False, True, True] and got["other_name"] == [False, True], got)
        check("T2: our own locked half-copy is unlocked and taken away; the original stays locked, untouched", ok and got["ours"] == [True, False, True, True], got and got["ours"])

        # the page's own door: From your library on a single post's page (add_to_post)
        door = r"""
if not SP.load_posts(kit)["posts"]:
    SP.make_empty("photos")
post = SP.load_posts(kit)["posts"][-1]
def press(*ns):
    a = L.add_to_post(kit.name, "reel:" + post["reel"], [pid(n) for n in ns])[1]
    return {"ok": a["ok"], "added": sorted(a.get("added") or []), "words": a["words"]}
"""
        for p in ("d1.png", "d2.png", "d3.png", "d4.png"):
            (shoot / p).write_bytes(png(90, 60, (sum(map(ord, p)) % 250, 7, int(p[1]))))
            before[p] = (shoot / p).read_bytes()
        _lock(shoot / "d1.png")
        _lock(shoot / "d4.png")
        code, text, got = py(T2_START + "P.point(sorted(SHOOT.iterdir()), v)\n" + door + r"""
out({"mix": press("d1.png", "d2.png"), "alone": press("d4.png"), "plain": press("d3.png"), "partials": partials(), "in": listing(kit / "Photos"),
     "status": [r["status"] for r in box_runs()][-3:], "skips": [m for r in box_runs()[-3:] for m in r["moves"] if m.get("skip")]})
""", env)
        ok = code == 0 and got is not None
        in_now = ok and "d1.png" in got["in"]                   # (once posts.copy_checked copies no lock, it simply goes in)
        check("T2: From your library on a single post's page: with a locked photo among the ticked, the others go in (nothing did, on every press)",
              ok and got["mix"]["ok"] and "d2.png" in got["mix"]["added"] and got["partials"] == [], got or text)
        check("T2: ... the page says one is locked and how to unlock it; ticked alone, that line is the answer; the runs are closed",
              ok and got["skips"] == [] and all(s in ("done", "problems") for s in got["status"])
              and (in_now or (got["mix"]["words"].startswith("1 of these is locked on your") and got["alone"]["ok"] is False
                              and got["alone"]["words"].startswith("1 of these is locked on your") and got["status"] == ["problems", "problems", "done"])), got)
        check("the ordinary day: an unlocked photo from the page goes in with nothing said, as before", ok and got["plain"] == {"ok": True, "added": ["d3.png"], "words": ""}, got and got["plain"])

        # a locked half-copy an EARLIER version left (byte for byte what b9248ba leaves), and the photo unlocked as the line says
        for n in ("d1.png", "d4.png"):
            _lock(shoot / n, False)
        left = r"""
import stat
for n, d in (("d1.png", v / "Photos"), ("d4.png", kit / "Photos"), ("d1.png", kit / "Photos")):
    d.mkdir(exist_ok=True)
    p = d / (n + ".studio-partial")
    p.write_bytes((SHOOT / n).read_bytes())
    os.chflags(p, stat.UF_IMMUTABLE)
"""
        code, text, got = py(T2_START + left + door + r"""
a = press("d1.png")                                             # on the same drive: linked
os.environ["STUDIO_NO_LINK_FOR_TESTS"] = "1"                    # as from another drive: copied
b = stopped(lambda: L.link_into(kit.name, [pid("d4.png")], "Photos"))
k = P.keep(v, pid=next(p["id"] for p in P.load(v).values() if p["name"] == "d1.png"))
out({"a": a, "b": names(b), "k": [k["ok"], k["words"]], "partials": partials(), "lib": listing(v / "Photos"), "in": listing(kit / "Photos")})
""", env)
        ok = code == 0 and got is not None
        check("T2: a locked half-copy left by an earlier version is cleared, and the unlocked photo goes in, linked or copied (it was refused for good)",
              ok and got["a"]["ok"] and got["b"] == ["d4.png"] and got["partials"] == [] and {"d1.png", "d4.png"} <= set(got["in"]), got or text)
        check("T2: ... and Keep a copy of it works again too, with no half-copy left", ok and got["k"][0] is True and "d1.png" in got["lib"]
              and not any(n.endswith(".studio-partial") for n in got["lib"]), got)

        # killed while the kit's list is made: the log never says a locked photo was unticked, or done
        _lock(shoot / "k4.png")
        (shoot / "d5.png").write_bytes(png(90, 60, (5, 5, 77)))
        before["d5.png"] = (shoot / "d5.png").read_bytes()
        code, text, _got = py(T2_START + r"""
P.point(sorted(SHOOT.iterdir()), v)
B._number = lambda *a: os._exit(9)
L.link_into(kit.name, [pid("k4.png"), pid("d5.png")], "Photos")
""", env)
        code2, text2, got = py(T2_START + r"""
run = box_runs()[-1]
was = run["status"]
B.finish_unfinished()                                           # the next box run
listed = [Path(r["file"]).name for r in arrange.sheet_rows(kit)]
out({"was": was, "now": box_runs()[-1]["status"], "listed": "d5.png" in listed, "skips": [m["dst"] for m in run["moves"] if m.get("skip")], "locked": [m["dst"] for m in run.get("locked") or []],
     "done": [m["dst"] for m in run["moves"] if m.get("done")], "k4": (kit / "Photos" / "k4.png").is_file()})
""", env)
        ok = code == 9 and code2 == 0 and got is not None
        check("T2: ... and what is in is still finished by the next box run (put on the kit's list), as any run cut off is",
              ok and got["was"] == "copying" and got["now"] == "done" and got["listed"] is True, got)
        check("T2: a run killed right after a locked photo was left out: the log says locked, never unticked",
              ok and got["skips"] == [] and "d5.png" in got["done"] and (got["k4"] or got["locked"] == ["k4.png"]), got or (code, text, text2))

        # + New single post from the library goes through the box's own detached job (new_kit_box.py): whole once posts.copy_checked copies no lock
        if "copystat(" in (SCRIPTS / "posts.py").read_text(encoding="utf-8"):
            skip("T2: + New single post with a locked library photo (the box's own job)", "waits on posts.copy_checked copying no lock (the kits lane's half)")
        else:
            _lock(shoot / "d2.png")
            code, text, got = py(T2_START + r"""
os.environ["STUDIO_NO_LINK_FOR_TESTS"] = "1"
a = L.make("photos", [pid("d2.png"), pid("d3.png")])[1]
r = B.run_job(a["tray"]) if a["ok"] else None
out({"a": a, "r": r, "partials": partials(), "status": box_runs()[-1]["status"]})
""", env)
            ok = code == 0 and got is not None
            check("T2: + New single post with a locked library photo among them is made, and no half-copy is left",
                  ok and got["r"] == 0 and got["partials"] == [] and got["status"] == "done", got or text)

        # any other stop is passed on exactly as it came
        code, text, got = py(T2_START + r"""
def full(*a, **k):
    RUNS.append(1)
    raise B.Trouble("the drive is full (the test's own stop)")
B.copy_run = full
got = stopped(lambda: L.link_into(kit.name, [pid("u1.png"), pid("k2.png")], "Photos"))
last = box_runs()[-1]
out({"got": got, "runs": len(RUNS), "status": last["status"], "skips": [m.get("skip") for m in last["moves"]], "partials": partials()})
""", env)
        ok = code == 0 and got is not None
        check("stays the same: a stop that is not a locked half-copy is passed on as it came, after one pass, with the plan as it was",
              ok and got["got"] == ["stopped", "the drive is full (the test's own stop)"] and got["runs"] == 1 and got["status"] == "copying"
              and got["skips"] == [None, None], got or text)
    finally:
        for p in list(shoot.iterdir()):
            try:
                _lock(p, False)
            except OSError:
                pass
    check("no original was changed by any of it", {p.name: p.read_bytes() for p in shoot.iterdir()} == before)


# ---------------------------------------------------------------- the joined build: this area's side of each connection, with the real code of both

JOIN_START = LIB_START + r"""
import studio_file, new_shoot, this_computer, kit as K
SHOOT = Path(os.environ["J_SHOOT"])
content = posts_home = None
import posts
content = posts.home() / posts.CONTENT_NAME if posts.home() else None
def saved_again(path, data):
    st = path.stat()
    assert len(data) == st.st_size
    path.write_bytes(data)
    os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns))
def new(n):
    return bytes.fromhex(os.environ["J_NEW"]).replace(b"\x0a\x0a\xc8", bytes((10, 10, 200 + n)))
def tree(d):
    return {str(p.relative_to(d)): p.read_bytes() for p in Path(d).rglob("*") if p.is_file() and not p.name.endswith(".lock")}
def job(a):
    code = B.run_job(a["tray"])
    return code, B._json(B.tray_dir(a["tray"]) / "job.json") if hasattr(B, "_json") else None
"""


def join_world(work, name, drives=("PHOTODRV", "OTHERDRV")):
    base, places, env = world(work, name, drives)
    shoot = places[drives[-1]] / "Finals"
    shoot.mkdir()
    for i, n in enumerate(("a.png", "b.png", "c.png", "d.png")):
        (shoot / n).write_bytes(png(90, 60, (200, 40 * i, 10)))
    return base, places, dict(env, J_SHOOT=str(shoot), J_NEW=png(90, 60, (10, 10, 200)).hex()), shoot


def JOIN_POINTS(work):
    group("joined with the points area: a pointing post kit's photo and video asked strictly, the box's mark on a library file, the box's own job")
    if not can_measure():
        skip("JOIN_POINTS", "this computer can't measure a picture (no sips, no Pillow), so no single post can be filled")
        return
    base, drives, env, shoot = join_world(work, "join-points")
    exp = drives["PHOTODRV"] / "Wedding exports"
    exp.mkdir()
    for i, n in enumerate(("w1.png", "w2.png")):
        (exp / n).write_bytes(png(90, 60, (20, 60 * i, 210)))
    (exp / "v1.mov").write_bytes(pretend_photo("v1", 5000))
    (exp / "v2.mov").write_bytes(pretend_photo("v2", 5000))
    code, text = run("new_kit_box.py", "new", "Wedding", exp / "w1.png", exp / "w2.png", exp / "v1.mov", exp / "v2.mov", env=env)
    check("a pretend post kit that points at two photos and two videos was made (new_kit_box.py, the real command)", code == 0, text)
    env["J_EXP"] = str(exp)
    clips = r"""
import reel_page
EXP = Path(os.environ["J_EXP"])
kit = SP.standing_kit()
W = next(k for k in posts.kits(posts.home()) if "Wedding" in Path(k if not isinstance(k, dict) else k.get("path", k.get("kit"))).name)
W = Path(W if not isinstance(W, dict) else W.get("path", W.get("kit")))
with arrange.locked(reel_page.lock_path(W)):
    rec, _rows, _stamp = reel_page.sync(W)
    if not rec.get("moments"):
        rec["moments"] = [{"id": "m%d-abcdef" % i, "video": "Footage/v%d.mov" % i, "start": 0.0, "end": 1.5, "photo": None, "label": "", "keep": True,
                           "named": False, "by": "you", "set": True} for i in (1, 2)]
        reel_page.save(W, rec)
"""
    ask = r"""
ids = [pid("w1.png"), pid("w2.png")]
cids = ["c:%s:m%d-abcdef" % (W.name, i) for i in (1, 2)]
"""
    code, text, got = py(JOIN_START + clips + ask + r"""
out({"before": [len(L.resolve(ids, use=True)[0]), len(L.resolve(cids, use=True)[0]), vault.members_held(v, [rows()["w1.png"]["n"], rows()["w2.png"]["n"]])]})
""", env)
    check("the ordinary day: a pointing post kit's photos and clips are all usable, through kit_points' own record",
          code == 0 and got is not None and got["before"] == [2, 2, []], got or text)
    # (a program of its own: kit_points remembers a first megabyte it has just read for a few seconds)
    code, text, got = py(JOIN_START + clips + ask + r"""
saved_again(EXP / "w1.png", new(1))
saved_again(EXP / "v1.mov", (b"saved again " * 500)[:5000])
P.forget_drives()
READS.clear()
look = [len(L.resolve(ids)[0]), len(L.resolve(cids)[0]), list(READS)]
n1, n2 = rows()["w1.png"]["n"], rows()["w2.png"]["n"]
held = vault.members_held(v, [n1, n2])
used = vault.use(v, [n1, n2])
photo = stopped(lambda: L.link_into(kit.name, ids, "Photos"))
other = stopped(lambda: L.link_into(kit.name, ids[1:], "Photos"))
hc = []
kept, _left = L.resolve(cids, hc, use=True)
made = L.make("broll", cids[:1])
out({"look": look, "held": [[h["n"], h["state"], h["words"]] for h in held], "n1": n1, "used": [used["ok"], used["words"]],
     "photo": photo, "other": names(other), "clips": [[k["name"] for k in kept], [h["at"]["s"] for h in hc]], "made": [made[1]["ok"], made[1]["words"]],
     "line": vault.POINT_WORDS["changed"], "started": len(STARTED), "in": listing(kit / "Photos")})
""", env)
    ok = code == 0 and got is not None
    line = ok and got["line"]
    check("stays the same: a page that only looks still finds them, and reads nothing", ok and got["look"] == [2, 2, []], got and got["look"] or text)
    check("N23, joined: the gate a reel, a carousel or a talking reel made from the library goes through (vault.use) holds the shoot's photo that was saved again in the same second",
          ok and got["held"] == [[got["n1"], "changed", line]] and got["used"] == [False, line], got and (got["held"], got["used"]))
    check("N23, joined: ... and so does linking it into a single post; the photo beside it, not saved again, goes in",
          ok and got["photo"] == ["stopped", line] and got["other"] == ["w2.png"] and got["in"] == ["w2.png"], got and (got["photo"], got["other"]))
    check("N23, joined: ... and a clip whose video was saved again: held, and no single post is started from it",
          ok and got["clips"] == [["v2.mov"], ["changed"]] and got["made"] == [False, line] and got["started"] == 0, got and (got["clips"], got["made"]))

    # N22: the mark on a library file in a tray, and a run that has to wait for it
    code, text, got = py(JOIN_START + r"""
P.point(sorted(SHOOT.iterdir()), v)
kit = SP.standing_kit()
with B._TRAY:
    tray = B.tray_new("single")
    items = L.resolve([pid("a.png"), pid("b.png")], use=True)[0]
    n = L.into_tray(tray, items)
    again = L.into_tray(tray, items)
    heads = [it.get("head") == P.head_hash(Path(it["src"])) for it in tray["items"]]
    marks = [it["head"] for it in tray["items"]]
    saved_again(SHOOT / "b.png", new(2))
    L.into_tray(tray, [dict(items[1])])                         # ticked again after it was saved again: that file from now on
    after = [it["head"] == P.head_hash(Path(it["src"])) for it in tray["items"]]
out({"n": n, "again": again, "heads": heads, "after": after, "moved": marks[1] != tray["items"][1]["head"], "same": marks[0] == tray["items"][0]["head"]})
""", env)
    ok = code == 0 and got is not None
    check("N22, joined: a library file in a tray carries its first megabyte's mark, as a file picked in the box does",
          ok and got["n"] == 2 and got["again"] == 0 and got["heads"] == [True, True], got or text)
    check("N22, joined: ticked again after it was saved again, it is that file from now on; the one beside it is as it was",
          ok and got["after"] == [True, True] and got["moved"] is True and got["same"] is True, got)
    # the button again in a box where a library file that was waited for was ticked again: the log's line is that file now
    code, text, got = py(JOIN_START + r"""
line = {"item": "i1", "src": "/x", "size": 5, "mtime_ns": 1, "head": "old", "gone": True, "changed": True, "skip": True, "told": True}
run = {"moves": [dict(line), dict(line, item="i2"), dict(line, done=True)], "points": []}
B._as_chosen_now(run, {"items": [{"id": "i1", "from": "library", "size": 5, "mtime_ns": 1, "head": "new"}, {"id": "i2", "from": "library", "size": 5, "mtime_ns": 1, "head": "old"}]})
out([[m["head"], m.get("changed")] for m in run["moves"]])
""", env)
    check("N22, joined: a waiting library file ticked again after it was saved again is no longer left out as 'changed'; one that was not, and one already in, stay as they are",
          got == [["new", None], ["old", True], ["old", True]], got or text)
    away = base / "taken away by the test.png"
    code, text, got = py(JOIN_START + r"""
P.forget_drives()
with B._TRAY:
    tray = B.tray_new("single")
    L.into_tray(tray, L.resolve([pid("c.png"), pid("d.png")], use=True)[0])
    tray["ask"] = {"ticked": [it["id"] for it in tray["items"]], "name": None, "make": None, "kind": "photos"}
    B.tray_save(tray)
os.rename(SHOOT / "c.png", os.environ["J_AWAY"])                # its drive went between the choice and its turn
r1 = B.run_job(tray["id"])
first = box_runs()[-1]
other = new(3)
(SHOOT / "c.png").write_bytes(other)                            # and another picture is at that very place by the time it is finished
B.finish_unfinished()
kit = SP.standing_kit()
in_kit = [n for n in listing(kit / "Photos") if (kit / "Photos" / n).read_bytes() == other]
last = [r for r in box_runs() if r["id"] == first["id"]][0]
out({"r1": r1, "status": first["status"], "heads": ["head" in m for m in first["moves"]], "wrong": in_kit, "now": last["status"], "in": listing(kit / "Photos")})
""", dict(env, J_AWAY=str(away)))
    ok = code == 0 and got is not None
    check("N22, joined: a library photo that had to be waited for is never replaced by another picture found at its place later (it went into the single post)",
          ok and got["heads"] == [True, True] and got["wrong"] == [] and "d.png" in got["in"], got or text)

    # N26 through the box's own job: the plain line, not "stopped"
    code, text, got = py(JOIN_START + r"""
kit = SP.standing_kit()
rec_file, mark = kit / ".kit" / "kit.json", kit / ".kit" / "single-post"
good, m = rec_file.read_bytes(), mark.read_bytes()
P.forget_drives()
a = L.make("photos", [pid("d.png")])[1]
rec_file.write_bytes(good[:30])
mark.unlink()
r = B.run_job(a["tray"])
said = json.loads((B.tray_dir(a["tray"]) / B.JOB_NAME if hasattr(B, "JOB_NAME") else next(B.tray_dir(a["tray"]).glob("job*.json"))).read_text(encoding="utf-8"))
listing_now = sorted(n for n in os.listdir(content) if n.startswith("Single posts"))
rec_file.write_bytes(good)
mark.write_bytes(m)
b = L.make("photos", [pid("d.png")])[1]
r2 = B.run_job(b["tray"])
out({"a": a["ok"], "r": r, "state": said.get("state"), "words": said.get("words"), "line": SP.OUR_WORDS["kit_unread"], "kits": listing_now, "r2": r2})
""", env)
    ok = code == 0 and got is not None
    check("N26, joined: + New single post through the box's own job says it can't read its notes, in the plain line (it said only that the copy stopped), and makes no second kit",
          ok and got["a"] and got["r"] == 1 and got["state"] == "stopped" and got["words"] == got["line"] and got["kits"] == ["Single posts"], got or text)
    check("N26, joined: once it reads again, the same press makes the single post", ok and got["r2"] == 0, got)

    # the reel page's record can't be read (media's D14): its own line, nothing written over it
    code, text, got = py(JOIN_START + r"""
import reel_page
kit = SP.standing_kit()
SP.make_empty("photos")
f = next((kit / ".kit").glob("reel-page.json"))
was = f.read_bytes()
os.chmod(f, 0)
try:
    got = SP._start_reel.__name__ and None
    try:
        SP._start_reel(kit, "Beach", "photos", [1])
        got = "made"
    except SP.Trouble as t:
        got = str(t)
    a = L.make("photos", [pid("d.png")])[1]
    r = B.run_job(a["tray"])
    said = json.loads(next(B.tray_dir(a["tray"]).glob("job*.json")).read_text(encoding="utf-8")).get("words")
finally:
    os.chmod(f, 0o644)
out({"got": got, "line": reel_page.OUR_WORDS["record_unreadable"], "r": r, "said": said, "same": f.read_bytes() == was})
""", env)
    if WINDOWS or (hasattr(os, "geteuid") and os.geteuid() == 0):
        skip("D14 joined (the reel page's record)", "this computer can't play a file that refuses to open")
    else:
        ok = code == 0 and got is not None
        check("D14, joined: a new single post while the kit's reel record can't be read stops with the reel page's own plain line, and that record is untouched",
              ok and got["got"] == got["line"] and got["r"] == 1 and got["said"] == got["line"] and got["same"] is True, got or text)


def JOIN_FOUNDATION(work):
    group("joined with the foundation and the kits area: a full disk, settings that can't be read, Your Content gone, a folder that won't open, iCloud, a job that died")
    base, drives, env, shoot = join_world(work, "join-found")
    if can_measure():
        code, text, got = py(JOIN_START + r"""
P.point(sorted(SHOOT.iterdir()), v)
kit = SP.standing_kit()
if not SP.load_posts(kit)["posts"]:
    SP.make_empty("photos")
piece = SP.piece_now(kit, "reel")
a, b = pid("a.png"), pid("b.png")
boxes = lambda: sorted(p.name for p in (Path(os.environ["STUDIO_HOME"]) / "box").iterdir()) if (Path(os.environ["STUDIO_HOME"]) / "box").is_dir() else []
os.environ["STUDIO_OWN_DISK_FREE_FOR_TESTS"] = "1000000"
b0, runs0 = boxes(), len(box_runs())
del os.environ["STUDIO_OWN_DISK_FREE_FOR_TESTS"]
open_box = B.tray_new("single")["id"]                       # a box that was open before the disk filled up
os.environ["STUDIO_OWN_DISK_FREE_FOR_TESTS"] = "1000000"
b0 = boxes()
full = [stopped(lambda: L.link_into(kit.name, [a], "Photos")), L.make("photos", [a]), L.add_to_post(kit.name, piece, [a]), L.box_library(open_box, [a])]
mid = [boxes() == b0, len(box_runs()) == runs0, len(STARTED), listing(kit / "Photos")]
del os.environ["STUDIO_OWN_DISK_FREE_FOR_TESTS"]
fine = [stopped(lambda: L.link_into(kit.name, [a], "Photos"))[0], L.add_to_post(kit.name, piece, [b])[1].get("added")]
out({"full": full, "mid": mid, "fine": fine, "line": this_computer.OWN_DISK_FULL})
""", env)
        ok = code == 0 and got is not None
        no = ok and {"ok": False, "words": got["line"]}
        check("T22, joined: with the computer's own disk full, linking, + New single post and From your library each say so in the one plain line",
              ok and got["full"] == [["stopped", got["line"]], [200, no], [200, no], [200, no]], got or text)
        check("T22, joined: ... before a tray, a plan or a job is made; with room again the same presses work", ok and got["mid"] == [True, True, 0, []] and got["fine"] == ["in", ["b.png"]], got)
    else:
        skip("T22, joined", "this computer can't measure a picture (no sips, no Pillow)")

    # T20: the settings can't be read. T48: Your Content is gone from a folder that had post kits
    base2, drives2, env2, _s = join_world(work, "join-settings")
    sf = Path(env2["STUDIO_HOME"]) / "studio.json"
    good = sf.read_bytes()
    ask = r"""
import studio_file, posts, vault, single_posts as SP, new_shoot, library_page as L
def stop(fn):
    try:
        return ["made", str(fn())]
    except (SP.Trouble, vault.Trouble) as t:
        return ["stopped", str(t)]
    except SystemExit as e:
        return ["exit", str(e)]
out({"kit": stop(SP.standing_kit), "vault": stop(vault.ensure), "page": L.make_empty("photos"), "cant": studio_file.CANT_READ,
     "unplugged": new_shoot.WORDS["unplugged"], "content": posts.CONTENT_NAME})
"""
    old_prev = {p: p.read_bytes() for p in Path(env2["STUDIO_HOME"]).glob("studio.prev*")}
    for p in [sf, *old_prev]:
        p.write_bytes(b'{"posts": {"ho')
    code, text, got = py(ask, env2)
    ok = code == 0 and got is not None
    check("T20, joined: with settings that can't be read, a new single post and the library each say exactly that (they said 'didn't work' and 'isn't set up yet')",
          ok and got["kit"] == ["stopped", got["cant"]] and got["vault"] == ["stopped", got["cant"]] and got["page"] == [200, {"ok": False, "words": got["cant"]}], got or text)
    sf.write_bytes(good)
    for p, b in old_prev.items():
        p.write_bytes(b)
    home = drives2["PHOTODRV"] / "The Assistant"
    (home / ".studio").mkdir(exist_ok=True)
    (home / ".studio" / "new-shoots.json").write_text(json.dumps({"runs": [{"id": "x", "status": "done", "kit": "2026-11-01 Beach"}]}), encoding="utf-8")
    (home / "Your Content").rename(home / "Posts of mine")
    code, text, got = py(ask, env2)
    ok = code == 0 and got is not None
    check("T48, joined: with Your Content renamed by hand, neither makes an empty one in its place; both say what is missing, by name",
          ok and got["kit"][0] == "stopped" and got["kit"] == got["vault"] and "Your Content" in got["kit"][1] and got["page"][1]["words"] == got["kit"][1]
          and sorted(n for n in os.listdir(home) if not n.startswith(".")) == ["Drop a shoot here", "Posts of mine"], got or text)
    (home / "Posts of mine").rename(home / "Your Content")
    moved = base2 / "unplugged by the test"
    home.rename(moved)
    code, text, got = py(ask, env2)
    ok = code == 0 and got is not None
    check("joined: with the Assistant folder's drive away, a new single post says to plug it in; the library's line is the one it always had",
          ok and got["kit"] == ["stopped", got["unplugged"]] and got["vault"][0] == "stopped" and "isn't plugged in" in got["vault"][1], got or text)
    moved.rename(home)

    # D1 and D13 in both ways of adding a folder, with posts.walk's and posts.only_in_icloud's real answers
    top = drives["PHOTODRV"] / "Export"
    for d in ("open", "shut"):
        (top / d).mkdir(parents=True)
        (top / d / f"{d}.png").write_bytes(png(20, 30, (1, 2, len(d))))
    (top / ".gone.jpg.icloud").write_bytes(b"stand-in")
    (top / ".gone.mov.icloud").write_bytes(b"stand-in")
    (top / "open" / ".open.png.icloud").write_bytes(b"leftover")
    lone = drives["PHOTODRV"] / "Lone"
    (lone / "shut").mkdir(parents=True)
    (lone / "shut" / "x.png").write_bytes(b"x")
    cannot = WINDOWS or (hasattr(os, "geteuid") and os.geteuid() == 0)
    if cannot:
        skip("D1, joined", "this computer can't play a folder that refuses to open")
    else:
        os.chmod(top / "shut", 0)
        os.chmod(lone / "shut", 0)
        try:
            code, text, got = py(JOIN_START + r"""
TOP, LONE = Path(os.environ["J_TOP"]), Path(os.environ["J_LONE"])
a = P.point_folder(v, TOP)
b = P.point_folder(v, LONE)
stubs = sorted(P._nfc(P.stub_for(p.name)) for p in P._stubs(TOP)) if hasattr(P, "_nfc") else sorted(P.stub_for(p.name) for p in P._stubs(TOP))
out({"a": [a["added"], a["shut"], sorted(a["not_here"]), a["words"]], "b": [b["added"], b["shut"], b["words"], P.OUR_WORDS["shut_only"], P.OUR_WORDS["none"]],
     "stubs": stubs, "posts": sorted(Path(r).name for r in posts.only_in_icloud(TOP) if posts.kind(r) in ("photo", "video"))})
""", dict(env, J_TOP=str(top), J_LONE=str(lone)))
            code2, text2 = run("vault.py", "add", top, env=env)
            v2 = world(work, "join-copy")
            code3, text3 = run("vault.py", "add", "--copy", top, env=v2[2])
            code4, text4 = run("vault.py", "add", "--copy", lone, env=v2[2])
        finally:
            os.chmod(top / "shut", 0o755)
            os.chmod(lone / "shut", 0o755)
        ok = code == 0 and got is not None
        check("D1, joined: + Add to the library says a folder inside couldn't be opened, after what was added (it was passed over without a word)",
              ok and got["a"][0] == 1 and got["a"][1] == ["shut"] and "1 folder in there couldn't be opened, so nothing in it was added." in got["a"][3] and str(top) not in got["a"][3], got or text)
        check("D1, joined: with nothing else in there it never says 'No finished photos or videos there'", ok and got["b"][:2] == [0, ["shut"]] and got["b"][2] == got["b"][3] and not got["b"][2].startswith(got["b"][4]), got and got["b"])
        check("D13, joined: the library's own rule for an iCloud stand-in and posts.only_in_icloud name the same photos and videos",
              ok and got["stubs"] == got["posts"] == ["gone.jpg", "gone.mov"] and got["a"][2] == got["stubs"], got and (got["stubs"], got["posts"]))
        check("D1, joined: the chat's `vault.py add` names the folder", code2 == 0 and "Couldn't be opened, so nothing in it was added: shut" in text2, text2)
        check("D1 and D13, joined: the older `vault.py add --copy` says both too",
              code3 == 0 and "Copied 1 finished photo into your vault." in text3 and "1 folder in there couldn't be opened, so nothing in it was copied." in text3
              and "1 more is only in iCloud" in text3 and "not copied: gone.jpg" in text3, text3)
        check("D1, joined: ... and never 'No finished photos' over a folder that wouldn't open", "couldn't be opened, so nothing was copied" in text4 and "No finished photos" not in text4, text4)
    code, text = run("vault.py", "add", "--copy", lone.parent / "Nothing here", env=env)
    plain = drives["PHOTODRV"] / "Plain"
    plain.mkdir()
    (plain / "p.png").write_bytes(png(20, 30, (9, 9, 9)))
    env3 = world(work, "join-plain")[2]
    code, text = run("vault.py", "add", "--copy", plain, env=env3)
    check("the ordinary day: `vault.py add --copy` of a folder with nothing odd in it says what it always said, and no more",
          code == 0 and text.strip().splitlines()[-1] == "Copied 1 finished photo into your vault. Your originals weren't moved.", text)

    # T51: one_video's job after a restart: its number belongs to some other program
    code, text, got = py(r"""
import one_video as O, kit as K, subprocess, new_shoot
other = os.getppid()                                            # a program that is running and is not that job
def rec(**k):
    O._write_whole(O.JOB, dict({"state": "working", "words": "w", "pid": other}, **k))
rec(lock=True)
dead = O.job()["state"]
rec()
older = O.job()["state"]                                        # a record with no such word goes by its number, as before
rec(lock=True)
with K._held(O.LOCK, 1.0):
    alive = O.job()["state"]
seen = {}
real = O.make
def fake(file, kind, progress=None):
    seen["during"] = json.loads(O.JOB.read_text(encoding="utf-8"))
    raise O.Trouble("the test's own stop")
O.make = fake
code = O.run_job("x.mov", "clip")
end = O.job()
# it ends between the two looks: its own last line is read
O._write_whole(O.JOB, {"state": "working", "words": "w", "pid": other})
def gone(pid):
    O._write_whole(O.JOB, {"state": "done", "words": "Done.", "pid": other, "kit": "Clip", "as": "clip"})
    return False
new_shoot._alive = gone
race = O.job()
out({"dead": dead, "older": older, "alive": alive, "during": seen["during"].get("lock"), "code": code, "end": [end["state"], end["words"]], "race": race["state"]})
""", env)
    ok = code == 0 and got is not None
    check("T51, joined: 'Just one video' after a restart is stopped, not copying for ever, when its number now belongs to another program", ok and got["dead"] == "stopped", got or text)
    check("stays the same: while its lock is held it is working; an older version's record goes by its number", ok and got["alive"] == "working" and got["older"] == "working", got)
    check("T51, joined: the job itself marks its lines and holds the lock to its last one; its own stop is what the page is told",
          ok and got["during"] is True and got["code"] == 1 and got["end"] == ["stopped", "the test's own stop"], got)
    check("joined: a job that ends between the two looks is told by its own last line, never as stopped", ok and got["race"] == "done", got)

    # the same for the page's own + Add to the library (vault.py add --job)
    env6 = world(work, "join-addjob")[2]
    code, text, got = py(r"""
import vault as V, this_computer as T, subprocess
v, _ = V.ensure()
f = v / ".kit" / V.ADD_JOB
other = os.getppid()
def rec(**k):
    V._write_whole(f, dict({"state": "working", "words": "w", "pid": other, "done": 1, "of": 5}, **k))
rec(lock=True)
(v / ".kit" / V.ADD_JOB_LOCK).write_bytes(b"")
dead = V.add_job(v)["state"]
rec()
older = V.add_job(v)["state"]
r = subprocess.run([sys.executable, str(Path(V.__file__)), "add", os.environ["J_PLAIN"], "--job"], capture_output=True)
last = json.loads(f.read_text(encoding="utf-8"))
rec(lock=True)
holder = subprocess.Popen([sys.executable, "-c", "import sys, time; sys.path.insert(0, sys.argv[1]); import vault as V; V._hold_job(sys.argv[2]); print('held', flush=True); time.sleep(20)",
                           sys.path[0], str(v)], stdout=subprocess.PIPE)
holder.stdout.readline()
alive = V.add_job(v)["state"]
holder.kill()
holder.wait()
out({"dead": dead, "older": older, "code": r.returncode, "last": [last["state"], last.get("lock"), last["words"]], "alive": alive, "after": V.add_job(v)["state"]})
""", dict(env6, J_PLAIN=str(plain)))
    ok = code == 0 and got is not None
    check("T51: + Add to the library after a restart is stopped, not adding for ever, when its number now belongs to another program",
          ok and got["dead"] == "stopped" and got["alive"] == "working" and got["after"] == "stopped", got or text)
    check("stays the same: an older version's record goes by its number; the real page's add ends 'done' with the line it always had",
          ok and got["older"] == "working" and got["code"] == 0 and got["last"][:2] == ["done", True] and got["last"][2].startswith("Added 1 photo to your library."), got)

    # T16: an Assistant folder from before: the page's line, and the chat's with the ways on
    base5, drives5, env5 = world(work, "join-before")
    (drives5["PHOTODRV"] / "The Assistant" / "Your Content" / "Beach" / ".kit").mkdir(parents=True)
    (drives5["PHOTODRV"] / "The Assistant" / "Your Content" / "Beach" / ".kit" / "kit.json").write_text('{"name": "Beach"}', encoding="utf-8")
    vid = base5 / "talk.mov"
    vid.write_bytes(pretend_photo("talk", 4000))
    fresh_home = base5 / "home-again"
    fresh_home.mkdir()
    code, text = run("one_video.py", "make", vid, "--as", "clip", env=dict(env5, STUDIO_HOME=str(fresh_home)))
    check("T16, joined: from the chat, 'Just one video' with an Assistant folder from before gives the chat's line with the ways on, and makes nothing",
          code == 1 and "posts.py" in text and not any("talk" in n for n in os.listdir(drives5["PHOTODRV"] / "The Assistant" / "Your Content")), text)


# ---------------------------------------------------------------- the review of Dec 24: P2, P5, P6

def _library(work, name):
    """A library that points at five photos, added in two goes (so its records have a version before)."""
    base, drives, env = world(work, name)
    for i in range(5):
        f = base / "exports" / ("One" if i < 3 else "Two") / f"L{i}.jpg"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(pretend_photo(f"lib{i}"))
    for d in ("One", "Two"):
        code, text = run("vault.py", "add", base / "exports" / d, env=env)
        if code != 0:
            raise RuntimeError(text)
    return base, drives["PHOTODRV"] / "The Assistant" / "Your Content" / "My vault", env


ASK_LIBRARY = """
import arrange, vault, library_page, posts
arrange.start_previews = lambda kit: False
library_page.start_reading = lambda v: False
d = library_page.data()
out({"none": d.get("none", False), "photos": [p["id"] for p in d["photos"]], "pointed": len([p for p in d["photos"] if p.get("pt")]),
     "at": {p["id"]: p["at"]["w"] for p in d["photos"] if p.get("at")}, "listed": [k["folder"] for k in posts.kits(posts.home())]})
"""


def P2(work):
    group("P2. The library's list of the files it points to is missing: lost, never empty")
    base, v, env = _library(work, "p2")
    hid = v / ".kit"
    f, prev = hid / "vault-points.json", hid / "vault-points.prev.json"
    code, text, day = py(ASK_LIBRARY, env)
    check("an ordinary day: five photos", bool(day) and len(day["photos"]) == 5 and day["pointed"] == 5, text)
    keep, before = f.read_bytes(), prev.read_bytes()
    sheet = (hid / "sheet.json").read_bytes()
    f.unlink()
    code, text, got = py(ASK_LIBRARY, env)
    left = json.loads(prev.read_text(encoding="utf-8")) if prev.exists() else {}
    check("missing with an earlier copy: all five are still drawn, and the two it lacks say so", bool(got) and got["photos"] == day["photos"] and got["pointed"] == 5
          and sorted(got["at"]) == ["p4", "p5"] and all("lost track" in w for w in got["at"].values()), (text, day))
    code, text = run("vault.py", "show", env=env)
    code2, text2 = run("vault.py", "relist", env=env)
    check("...the chat names them and the folder to add again", all("LOST TRACK: 2 photos on the list (4, 5)" in t and str(base / "exports" / "Two") in t for t in (text, text2)), text + text2)
    code, text, used = py("""
import library_page, vault, vault_points
held = []
items, left = library_page.resolve(["p1", "p4"], held)
u = vault_points.use(vault.find(), [4])
out([[i["id"] for i in items], left, [h["at"]["w"] for h in held], u["ok"], u["words"]])
""", env)
    check("...one that is asked for is refused in that line, never used or skipped", bool(used) and used[0] == ["p1"] and used[1] == 1 and "lost track" in used[2][0] and used[3] is False and "lost track" in used[4], text)
    check("...and the earlier copy still has its rows", len(left.get("points") or left) >= 1 and prev.read_bytes() == before, str(left)[:300])
    code, text = run("vault.py", "add", base / "exports" / "Two", env=env)
    code2, text2, got = py(ASK_LIBRARY, env)
    check("...adding the same photos again brings all five back, each with its number", code == 0 and bool(got) and sorted(got["photos"]) == sorted(day["photos"]) and got["at"] == {}, text + text2)
    code, text = run("vault.py", "show", env=env)
    check("...and nothing is said any more", "LOST" not in text and "5 photos" in text, text)
    # damaged instead of missing: the same
    raw, had = f.read_bytes(), prev.read_bytes()
    full = json.loads(raw)
    prev.write_text(json.dumps({"points": dict(list(full["points"].items())[:3])}), encoding="utf-8")
    f.write_bytes(raw[:30])
    code, text, got = py(ASK_LIBRARY, env)
    check("damaged with an earlier copy that has three: all five stay, two say so", bool(got) and len(got["photos"]) == 5 and len(got["at"]) == 2, text)
    f.write_bytes(raw)
    prev.write_bytes(had)
    py(ASK_LIBRARY, env)
    # no earlier copy at all: nothing is taken for empty, and nothing is written
    f.unlink()
    prev.unlink() if prev.exists() else None
    (hid / "sheet.json").write_bytes(sheet)
    code, text, got = py(ASK_LIBRARY, env)
    check("missing with none: the library still lists its photos", bool(got) and len(got["photos"]) == 5 and (hid / "sheet.json").read_bytes() == sheet, text)
    code, text = run("vault.py", "relist", env=env)
    code2, text2 = run("vault.py", "add", base / "exports" / "Two", env=env)
    check("...relist and an add stop and say it is missing", code != 0 and code2 != 0 and "is missing" in text and "Traceback" not in text + text2
          and (hid / "sheet.json").read_bytes() == sheet and not f.exists(), text + text2)
    f.write_bytes(keep)
    code, text, got = py(ASK_LIBRARY, env)
    check("...put back, it is all as it was", bool(got) and got["photos"] == day["photos"], text)


def P2_OUT(work):
    group("P2. A photo the library lost track of, taken out with Remove and put back")
    base, v, env = _library(work, "p2-out")
    f = v / ".kit" / "vault-points.json"
    code, text, day = py(ASK_LIBRARY, env)
    # the ordinary day first: out and back, in the words it always had
    run("vault.py", "out", "--photo", "4", env=env)
    code, text = run("vault.py", "back", "--photo", "4", env=env)
    code2, text2, got = py(ASK_LIBRARY, env)
    check("an ordinary day: Back in your vault, and it is", "Back in your vault." in text and bool(got) and sorted(got["photos"]) == sorted(day["photos"]) and got["at"] == {}, text + text2)
    keep = f.read_bytes()
    f.unlink()                                  # the last save lost: 4 and 5 are lost track of
    py(ASK_LIBRARY, env)
    run("vault.py", "out", "--photo", "4", env=env)
    code, text, got = py(ASK_LIBRARY, env)
    check("a lost one taken out: off the list", bool(got) and "p4" not in got["photos"] and "p5" in got["photos"], text)
    run("vault.py", "relist", env=env)
    code, text = run("vault.py", "back", "--photo", "4", env=env)
    code2, text2, got = py(ASK_LIBRARY, env)
    check("...Put it back says it has lost track of it, not that it is back", code == 0 and "lost track of where this one is" in text and "Back in your vault" not in text, text)
    check("...and it is on the list again under its number, with that line", bool(got) and sorted(got["photos"]) == sorted(day["photos"]) and "lost track" in got["at"].get("p4", ""), text2)
    code, text = run("vault.py", "show", env=env)
    check("...the chat names both, and the folder", "2 photos on the list (4, 5)" in text and str(base / "exports" / "Two") in text, text)
    run("vault.py", "add", base / "exports" / "Two", env=env)
    code, text, got = py(ASK_LIBRARY, env)
    check("...added again: all five, as they were", bool(got) and sorted(got["photos"]) == sorted(day["photos"]) and got["at"] == {}, text)
    kept = json.loads((v / ".kit" / "sheet.json").read_text(encoding="utf-8"))
    check("...and nothing of it is left behind in the list", not [x for x in kept["retired"] if x.get("lost")] and not [x for x in kept["photos"] if "lost" in x], kept)
    f.write_bytes(keep)


def N26_GONE(work):
    group("N26: the Single posts kit's record is gone, or was put right by kit.py mend")
    base, drives, env = world(work, "n26-gone")
    content = drives["PHOTODRV"] / "The Assistant" / "Your Content"
    code, text, got = py(N26_START + r"""
import kit as kit_mod
k = SP.standing_kit()
SP.make_empty("photos")
SP.make_empty("photos")
kit_mod.update_rec(k, lambda r: r.__setitem__("numbered", 0))    # a second save, so there is a version before
out({"n": len(SP.all_posts()), "kits": kits()})
""", env)
    hid = content / "Single posts" / ".kit"
    if code != 0 or not got or got["n"] != 2 or not (hid / "kit.prev.json").is_file():
        check("the pretend Single posts kit was made", False, text)
        return
    good, mark = (hid / "kit.json").read_bytes(), hid / "single-post"
    look = r"""
import kit as kit_mod
k = content / "Single posts"
looked = [kits(), SP.is_standing_kit(k), (k / ".kit" / "kit.json").exists()]
made = stopped(lambda: SP.make_empty("photos"))[0]
rec = kit_mod.load_rec(k)
out({"looked": looked, "made": made, "listing": listing(), "n": len(SP.all_posts()), "singles": rec.get("singles"), "there": (k / ".kit" / "kit.json").is_file()})
"""
    n = 2
    for label, prev, marked in (("a good version before it", True, True), ("a good version before it, its mark gone too", True, False),
                                ("no version before, its mark there", False, True)):
        keep = (hid / "kit.prev.json").read_bytes()
        (hid / "kit.json").unlink()
        if not prev:
            (hid / "kit.prev.json").unlink()
        if not marked:
            mark.unlink()
        code, text = run("single_posts.py", "list", env=env)
        check(f"record gone, {label}: the list still has the posts (it said 'No single posts yet.')", code == 0 and "No single posts" not in text and text.count("Photo reel") >= n, text)
        code, text, got = py(N26_START + look, env)
        ok = code == 0 and got is not None
        check("...it is still the Single posts kit, and looking wrote nothing", ok and got["looked"] == [["Single posts"], prev, False], got or text)
        n += 1
        check("...the next single post joins them, no second folder, and the record is there again",
              ok and got["made"] == "made" and got["listing"] == ["Single posts"] and got["n"] == n and got["singles"] is True and got["there"], got or text)
        check("...the line says it was missing, not damaged", ok and "was missing, so it was written again." in text and "damaged" not in text, text)
        (hid / "kit.json").write_bytes(good)
        (hid / "kit.prev.json").write_bytes(keep)
        mark.write_text("singles", encoding="utf-8")

    # one with no post in it yet, damaged, no version before: kit.py mend must leave it the Single posts kit
    base, drives, env = world(work, "n26-mend")
    content = drives["PHOTODRV"] / "The Assistant" / "Your Content"
    py(N26_START + "SP.standing_kit()\n", env)
    f = content / "Single posts" / ".kit" / "kit.json"
    f.write_bytes(f.read_bytes()[:40])
    for p in f.parent.glob("kit.prev*"):
        p.unlink()
    code, text = run("kit.py", "mend", "Single posts", env=env)
    c2, t2, got = py(N26_START + 'out({"made": stopped(lambda: SP.make_empty("photos"))[0], "listing": listing()})', env)
    check("kit.py mend on one with no post yet: it is still the Single posts kit (the next post made a 'Single posts 2')",
          code == 0 and got == {"made": "made", "listing": ["Single posts"]}, (text, got or t2))


def P5(work):
    group("P5. The library's own record can't be read: never new and empty, never an ordinary post kit")
    base, v, env = _library(work, "p5")
    f = v / ".kit" / "kit.json"
    good = f.read_bytes()
    code, text, day = py(ASK_LIBRARY, env)

    def as_ever(label, reads=True):
        code, text, got = py(ASK_LIBRARY, env)
        check(f"{label}: the library draws what is in it (before: \"start a library\")", bool(got) and not got["none"] and got["photos"] == day["photos"], text)
        check("...and it is no post kit on the list", bool(got) and got["listed"] == [], got)
        c, tx = run("vault.py", "show", env=env)
        check("...the chat still finds it", c == 0 and "My vault" in tx and "NO VAULT" not in tx, tx)
        c, tx = run("vault.py", "add", base / "exports" / "One", env=env)
        names = sorted(os.listdir(v.parent))
        check("...an add never starts a second one", names == ["My vault"] and "Traceback" not in tx and (c == 0) == reads, (names, tx))

    f.write_bytes(good[:10])
    as_ever("damaged")
    check("...it reads again, and the damaged bytes are kept", json.loads(f.read_text(encoding="utf-8")).get("vault") is True
          and good[:10] in [p.read_bytes() for p in (v / ".kit").glob("*damaged-*")], sorted(os.listdir(v / ".kit")))
    for p in (v / ".kit").glob("kit.prev.json"):
        p.unlink()
    f.unlink()
    as_ever("gone")
    if not WINDOWS and os.geteuid() != 0:
        os.chmod(f, 0)
        try:
            as_ever("it won't open just now", reads=False)
        finally:
            os.chmod(f, 0o644)
    # P6: its list of numbers
    vj = v / ".kit" / "vault.json"
    keep = vj.read_bytes()
    n = json.loads((v / ".kit" / "sheet.json").read_text(encoding="utf-8"))["photos"][0]["n"]
    if not WINDOWS and os.geteuid() != 0:
        os.chmod(vj, 0)
        code, text = run("vault.py", "out", "--photo", n, env=env)
        os.chmod(vj, 0o644)
        check("P6: its list won't open: \"out\" says so (before: \"That photo isn't in your vault.\")", code == 2 and "can't read" in text and "isn't in your vault" not in text and vj.read_bytes() == keep, text)
    vj.write_bytes(keep[:20])
    code, text = run("vault.py", "out", "--photo", n, env=env)
    check("P6: its list damaged: put back first, then done", code == 0 and "isn't in your vault" not in text, text)
    code, text = run("vault.py", "out", "--photo", 99999, env=env)
    check("P6: a number it never had is still said as ever", code == 2 and "That photo isn't in your vault." in text, text)


def main():
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    groups = [T50, N26, N26_GONE, D13, N23, T2, JOIN_POINTS, JOIN_FOUNDATION, P2, P2_OUT, P5]
    work = Path(tempfile.mkdtemp(prefix="drive-safety-library-")).resolve()
    try:
        for g in groups:
            if only and only != g.__name__:
                continue
            try:
                g(work)
            except Exception as e:  # noqa: BLE001  (one group that dies is a failure, and the others still run)
                check(f"{g.__name__} ran to its end", False, repr(e))
    finally:
        for p in work.rglob("*"):
            try:
                if not p.is_symlink():
                    if hasattr(os, "chflags") and getattr(os.lstat(p), "st_flags", 0):
                        os.chflags(p, 0)        # a pretend photo the T2 group locked: unlocked, so the scratch folder can go
                    os.chmod(p, 0o755 if p.is_dir() else 0o644)
            except OSError:
                pass
        shutil.rmtree(work, ignore_errors=True)
    print(f"\n{'ALL OK' if not FAILED else str(len(FAILED)) + ' FAILED'}" + (f" ({len(SKIPPED)} skipped)" if SKIPPED else ""))
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
