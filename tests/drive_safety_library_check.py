#!/usr/bin/env python3
"""The library lane of the drive-safety fixes (Dec 23, 2026; docs/drive-safety-fix-plan-2026-12-23.md, "Lane:
library"): vault_points.py and single_posts.py. One group per entry, each with the fault it closes and the
ordinary day it must leave alone.

  T50   A drive that keeps times its own way (FAT32, when the clocks change) moves every file's time and changes
        no byte. A library photo whose size is the recorded one and whose time is not is asked for its first
        megabyte before it is called "changed since you added it".
  N26   The Single posts kit's own record can't be read for a moment: it is still the Single posts kit. No second
        "Single posts 2" is made beside it; a new single post is stopped in plain words.

Everything is pretend: a scratch STUDIO_HOME per group, pretend drives (temp folders handed over through
STUDIO_DRIVES_FOR_TESTS, so the drives really plugged in are never looked at), a pretend Pictures folder, pretend
photos (a few bytes under a photo's name; nothing here draws a picture, so Apple's own Python runs it too). No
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


def main():
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    groups = [T50, N26]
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
                    os.chmod(p, 0o755 if p.is_dir() else 0o644)
            except OSError:
                pass
        shutil.rmtree(work, ignore_errors=True)
    print(f"\n{'ALL OK' if not FAILED else str(len(FAILED)) + ' FAILED'}" + (f" ({len(SKIPPED)} skipped)" if SKIPPED else ""))
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
