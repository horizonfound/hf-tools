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

    rec_file.write_bytes(good[: len(good) // 2])                # cut short: damaged, or a save caught half way
    faulty("its record is cut short", "damaged")
    check("... and the cut-short record itself was not touched", rec_file.read_bytes() == good[: len(good) // 2])
    rec_file.write_bytes(good)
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
    check("the price: one megabyte of that one photo is read at the press", ok and got["reads_use"] == ["a.png"], got and got["reads_use"])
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

        # the guard itself: it only ever takes away a half-copy that is provably this run's own
        code, text, got = py("import this_computer, stat\n" + T2_START + r"""
photos = kit / "Photos"
src = SHOOT / "k1.png"                                          # locked by the test
free = SHOOT / "k2.png"                                         # not locked, the same size
def part(name, lock=True):
    p = photos / (name + ".studio-partial")
    p.write_bytes(src.read_bytes())
    if lock:
        os.chflags(p, stat.UF_IMMUTABLE)
    return p
def run_for(name, source):
    return {"moves": [{"src": str(source), "into": "Photos", "dst": name}]}
res = {}
p1 = part("there-before.png")
r1 = run_for("there-before.png", src)
res["there_before"] = [L._locked_half_copy(kit, r1, L._partials(kit, r1)) is None, p1.is_file(), this_computer.locked_mark(p1)]
p2 = part("other-source.png")
res["source_not_locked"] = [L._locked_half_copy(kit, run_for("other-source.png", free), set()) is None, p2.is_file(), this_computer.locked_mark(p2)]
p3 = part("not-locked.png", lock=False)
res["copy_not_locked"] = [L._locked_half_copy(kit, run_for("not-locked.png", src), set()) is None, p3.is_file()]
p4 = part("two-names.png", lock=False)
os.link(p4, photos / "their own name.png")
os.chflags(p4, stat.UF_IMMUTABLE)
res["second_name"] = [L._locked_half_copy(kit, run_for("two-names.png", src), set()) is None, p4.is_file(), (photos / "their own name.png").is_file()]
p5 = photos / "short.png.studio-partial"
p5.write_bytes(src.read_bytes()[:100])
os.chflags(p5, stat.UF_IMMUTABLE)
res["other_size"] = [L._locked_half_copy(kit, run_for("short.png", src), set()) is None, p5.is_file()]
done = {"moves": [{"src": str(src), "into": "Photos", "dst": "there-before.png", "done": True}]}
res["line_done"] = [L._locked_half_copy(kit, done, set()) is None, p1.is_file()]
p6 = part("mine.png")
r6 = run_for("mine.png", src)
src_was = src.read_bytes()
hit = L._locked_half_copy(kit, r6, set())
res["mine"] = [hit is r6["moves"][0], p6.exists(), this_computer.locked_mark(src), src.read_bytes() == src_was]
for p in (p1, p2, p4, p5, photos / "their own name.png"):
    try:
        os.chflags(p, 0)
    except OSError:
        pass
out(res)
""", env)
        ok = code == 0 and got is not None
        check("T2: a half-copy that was in the folder before this run is not touched (still there, still locked)", ok and got["there_before"] == [True, True, True], got or text)
        check("T2: nor one whose original is not locked", ok and got["source_not_locked"] == [True, True, True], got)
        check("T2: nor one that is not locked itself, one that has a second name, one of another size, or one for a line that is done",
              ok and got["copy_not_locked"] == [True, True] and got["second_name"] == [True, True, True] and got["other_size"] == [True, True]
              and got["line_done"] == [True, True], got)
        check("T2: only this run's own locked half-copy of a locked original is unlocked and taken away; the original stays locked, untouched",
              ok and got["mine"] == [True, False, True, True], got and got["mine"])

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


def main():
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    groups = [T50, N26, D13, N23, T2]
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
