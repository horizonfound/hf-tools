#!/usr/bin/env python3
"""Drive safety, the points lane (v26): post kits that POINT at their photos (kit_points.py, new_kit_box.py).

    python3 tests/drive_safety_points_check.py [--work <a folder under /private/tmp to keep>] [--only T43,T44,N24,N23,T51,N22,N25,T11,T2,T22,T16,T19,T48,N26,D1,LIB,SHOOT]

One group per entry of docs/drive-safety-fix-plan-2026-12-23.md, "Lane: points". Each group holds the fault (a
check that FAILS on the code before the fix) and the ordinary day (what "Stays the same" promises still happens).

  T43  a pointing kit whose record is missing, or unreadable with its earlier copy: the earlier copy carries on when
       the record is not there; `kit_points.py repair` rebuilds from the numbered list, by proof only
  T44  the kit's drive drops out for an instant as an Add starts: nothing is saved over the record, no number is
       given twice
  N24  a record put back from its earlier copy says, once, which video of the last save is not in it
  N23  the look before a full-size file is used reads its first megabyte; a look reads nothing more than before
  T51  a box's job is running when it holds its own lock, never because some program has its old number; a record of an
       older version is judged by its number, as before
  N22  a file a box run waited for comes in only when it is the one that was chosen; any box brings the right one in, and
       another file at its place is said; a run that was only CUT OFF takes its files as they are, as before
  N25  a move the Assistant makes is followed when the accented folder name is spelled the other way
  T11  Find my photos never says "Found" of a file that only shares a name; `back` puts the last press back
  T2   a locked original (Protect in the camera) comes in like any other and stays locked; no locked half-copy is left
  T22  the computer's own disk is full: said before a tray is made, by the chat and by the page's Make
  T16  an Assistant folder from before on a plugged-in drive: no second one is made
  T19  the box's own log is damaged: its version before carries on only when the post kits on the drive agree with it;
       else it stops in plain words, and `mend` is the way on

The connections to the other lanes, on the joined code, with nothing standing in for either side:

  T48    (kits) Your Content renamed by hand: `finish`, the box's job, `mend` and a damaged log all stop with the kits
         lane's own line, and no empty Your Content or second post kit is made in its place
  N26    (library) the Single posts kit's record can't be read: the box and Your library say single_posts' own line
  D1     (kits) a folder inside the chosen one that can't be opened, and D13: a photo only in iCloud, are said by the
         box and by Find my photos; an ordinary folder says nothing new
  LIB    (library) Your library asks a pointed photo for its first megabyte (N23) before a single post uses it, and a
         locked library photo comes in through the box's own job (T2)
  SHOOT  (kits) + A new shoot and the box beside each other: a post kit copied by one takes photos from the other

Everything is pretend and its own: a scratch STUDIO_HOME and Assistant folder under /private/tmp, pretend drives
(STUDIO_DRIVES_FOR_TESTS), tiny pictures written here, no window, no page server, no Chrome; never the real
~/.studio, never /Volumes. `DRIVE_SAFETY_SCRIPTS_FOR_TESTS` may name another copy of the plugin's scripts folder
(how each check is seen to fail: a copy with the scripts as they were before).

Every line says PASS, FAIL or SKIP; exit 1 only when something FAILED. Python 3.9, standard library only.
"""
import argparse
import base64
import html
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPTS = Path(os.environ.get("DRIVE_SAFETY_SCRIPTS_FOR_TESTS") or ROOT / "plugins" / "the-engine" / "skills" / "studio-manager" / "scripts")

FAILED = []
COUNT = [0]

# a real, tiny JPEG (48 x 64); every pretend photo is this picture with its own few bytes after the end
JPEG = base64.b64decode(
    "/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAA0JCgsKCA0LCgsODg0PEyAVExISEyccHhcgLikxMC4pLSwzOko+MzZGNywtQFdBRkxOUlNSMj5aYVpQYEpRUk//2wBD"
    "AQ4ODhMREyYVFSZPNS01T09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT0//wAARCABAADADASIAAhEBAxEB/8QAHwAAAQUB"
    "AQEBAQEAAAAAAAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUFBAQAAAF9AQIDAAQRBRIhMUEGE1FhByJxFDKBkaEII0KxwRVS0fAkM2JyggkKFhcYGRolJico"
    "KSo0NTY3ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhIWGh4iJipKTlJWWl5iZmqKjpKWmp6ipqrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ"
    "2uHi4+Tl5ufo6erx8vP09fb3+Pn6/8QAHwEAAwEBAQEBAQEBAQAAAAAAAAECAwQFBgcICQoL/8QAtREAAgECBAQDBAcFBAQAAQJ3AAECAxEEBSExBhJBUQdhcRMi"
    "MoEIFEKRobHBCSMzUvAVYnLRChYkNOEl8RcYGRomJygpKjU2Nzg5OkNERUZHSElKU1RVVldYWVpjZGVmZ2hpanN0dXZ3eHl6goOEhYaHiImKkpOUlZaXmJmaoqOk"
    "paanqKmqsrO0tba3uLm6wsPExcbHyMnK0tPU1dbX2Nna4uPk5ebn6Onq8vP09fb3+Pn6/9oADAMBAAIRAxEAPwCrRRRXkHuBRRRQAUUUUAFFFFABRRRQAUUUUAFF"
    "FFABRRRQAUUUUAFFFFABRRRQAUUUUAf/2Q==")


if hasattr(sys.stdout, "reconfigure"):      # a PC's own code page has no letter for some names a failure would print
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def case(name, ok, detail=None):
    COUNT[0] += 1
    if ok:
        print("PASS  " + name, flush=True)
    else:
        FAILED.append(name)
        print("FAIL  " + name + ("   " + repr(detail)[:700] if detail is not None else ""), flush=True)


def group(name):
    print("\n== " + name, flush=True)


def raw(p):
    try:
        return Path(p).read_bytes()
    except OSError:
        return None


def tree(folder):
    """{relative path: (size, bytes' hash-free stand-in: the bytes themselves for small files)} of a folder."""
    out = {}
    for d, _ds, fs in os.walk(folder):
        for f in fs:
            p = Path(d) / f
            out[str(p.relative_to(folder))] = p.read_bytes()
    return out


def jpg(path, tag):
    """A pretend finished photo: the tiny JPEG with its own 24 bytes after the end (so two tags give two files of
    the SAME size and another first megabyte)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(JPEG + b"\n" + str(tag).encode("utf-8").ljust(24, b".")[:24])
    return path


def clip(path, tag, old=True):
    """A pretend video (not a real film: only its name, size and first bytes matter here). `old`: its time is two
    hours back, so the kit keeps its facts (a file changed in the last moments counts as still coming in)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\0\0\0\x18ftypmp42" + (str(tag).encode("utf-8") * 400)[:3000])
    if old:
        t = time.time() - 7200
        os.utime(path, (t, t))
    return path


class World:
    """A scratch Assistant folder and Studio File, and a file of pretend drives (none, unless a check plugs one in)."""

    def __init__(self, work):
        self.work = Path(work)
        self.studio = self.work / "studio"
        self.asst = self.work / "asst"
        self.content = self.asst / "Your Content"
        self.drives_file = self.work / "drives.json"
        self.cloud_file = self.work / "cloud.json"
        self.studio.mkdir(parents=True)
        self.content.mkdir(parents=True)
        (self.asst / ".studio").mkdir()
        (self.work / "home").mkdir()
        (self.studio / "studio.json").write_text(json.dumps({"posts": {"home": str(self.asst)}}), encoding="utf-8")
        self.cloud_file.write_text(json.dumps({"cloud": [], "offline": False}), encoding="utf-8")
        self.drives([])
        os.environ.update(STUDIO_HOME=str(self.studio), STUDIO_NO_WINDOWS_FOR_TESTS="1", STUDIO_IDEAS_POPUP_FOR_TESTS="off",
                          STUDIO_DRIVES_FOR_TESTS=str(self.drives_file), HOME=str(self.work / "home"),
                          STUDIO_KIT_POINTS_NO_JOB_FOR_TESTS="1", STUDIO_CLOUD_FOR_TESTS=str(self.cloud_file),
                          STUDIO_CARD_FOR_TESTS="none", FACES_PRETEND="1", PHOTO_WORDS_PRETEND="1")
        self.env = dict(os.environ)

    def drives(self, rows):
        self.drives_file.write_text(json.dumps(rows), encoding="utf-8")
        self.fresh()

    def fresh(self):
        """What this process remembers of a kit is forgotten (a check changed a file behind its back)."""
        m = sys.modules.get("kit_points")
        if m is not None:
            m.forget_drives()
            for name in ("_CACHE", "_STATUS", "_SAME", "_HEAD_AT", "_FELL_SEEN"):
                getattr(m, name, {}).clear()

    def cmd(self, script, *args):
        r = subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)], capture_output=True, text=True, env=self.env, timeout=300)
        return r.returncode, (r.stdout + r.stderr).strip()

    def kit(self, name, photos=3, more=1, src=None):
        """A pointing post kit made the box's own way (so the box's log knows it): `photos` pictures in one go, then
        `more` added after, so the record's earlier copy is one save behind. (the kit, the folder of originals, the
        list of pictures added after)."""
        src = Path(src) if src else self.work / "pics" / name
        for i in range(photos):
            jpg(src / f"IMG_{i + 1:04d}.jpg", f"{name}-{i}")
        code, out = self.cmd("new_kit_box.py", "new", name, src)
        if code != 0:
            raise RuntimeError(f"new_kit_box.py new: {out[-400:]}")
        kit = next(d for d in sorted(self.content.iterdir()) if d.name.startswith(name + "_"))
        added = []
        for i in range(more):
            added.append(jpg(self.work / "pics" / (name + " more") / f"IMG_{100 + i:04d}.jpg", f"{name}-m{i}"))
        if added:
            code, out = self.cmd("new_kit_box.py", "add", kit.name, *added)
            if code != 0:
                raise RuntimeError(f"new_kit_box.py add: {out[-400:]}")
        self.fresh()
        return kit, src, added


def rec(kit, name="kit-points.json"):
    return json.loads((Path(kit) / ".kit" / name).read_text(encoding="utf-8"))


FACTS = ("what", "n", "name", "place", "drive", "size", "mtime", "head", "w", "h", "way", "role", "vname", "vkey")


def facts(d):
    """What a record says of each item, without the fields a rebuild may date anew."""
    return {i: {a: p.get(a) for a in FACTS} for i, p in d["points"].items()}


def numbers(kit):
    return sorted((p["n"], p["name"]) for p in rec(kit)["points"].values() if p["what"] == "photo")


def kept_aside(kit):
    return sorted(n for n in os.listdir(Path(kit) / ".kit") if n.startswith("kit-points.damaged-"))


def trouble(KP, fn):
    """The plain words a stop gave, "" when nothing stopped."""
    try:
        fn()
        return ""
    except KP.Trouble as t:
        return str(t)


# ---------------------------------------------------------------- T43

def check_t43(w, KP, NB):
    group("T43: a record that is missing, or unreadable with its earlier copy")
    W = KP.WORDS
    case("kit_points reads the box's log and the kit's mark under the names new_kit_box writes them",
         getattr(KP, "BOX_LOG", None) == (NB.LOG_NAME, NB.LOG_PREV) and getattr(KP, "BOX_RUN_MARK", None) == NB.RUN_MARK)

    # -- the ordinary day: a kit whose record reads
    kit, src, added = w.kit("Fine")
    hid = kit / ".kit"
    f, prev = hid / "kit-points.json", hid / "kit-points.prev.json"
    before, before_t, listing = raw(f), f.stat().st_mtime_ns, sorted(os.listdir(hid))
    case("ordinary day: a kit made by the box reads (4 photos, numbered 1 to 4; its earlier copy is one save behind)",
         [n for n, _ in numbers(kit)] == [1, 2, 3, 4] and len(rec(kit, "kit-points.prev.json")["points"]) == 3 and KP.why_unreadable(kit) is None)
    code, out = w.cmd("kit_points.py", "repair", kit)
    case("ordinary day: `repair` on a record that reads says so and writes NOTHING (the record is the very file it was)",
         code == 0 and out == W.get("repair_fine") and raw(f) == before and f.stat().st_mtime_ns == before_t and sorted(os.listdir(hid)) == listing, (code, out))

    # -- the record is not there; its earlier copy reads (and lacks the photo added last)
    was = rec(kit)
    f.unlink()                                  # the test's own pretend record
    w.fresh()
    case("the record gone, a good earlier copy beside it: a reader gets the earlier copy's photos (never 'no photos')",
         len(KP.load(kit)) == 3, len(KP.load(kit)))
    case("... and the kit says which photo that copy lacks, with the way to put it back (not 'tell the Assistant')",
         "lost track of 1 photo." in str(KP.why_unreadable(kit)), KP.why_unreadable(kit))
    said = trouble(KP, lambda: KP.point(kit, [str(added[0])]))
    w.fresh()
    case("... the photo picked again goes back under ITS number, and the record is written again from the earlier copy",
         said == "" and f.exists() and facts(rec(kit)) == facts(was), (said, numbers(kit) if f.exists() else None))

    # -- the record gone, the earlier copy whole (a kit made in one go)
    kit2, src2, _ = w.kit("One go", more=0)
    f2 = kit2 / ".kit" / "kit-points.json"
    was2 = raw(f2)
    f2.unlink()
    w.fresh()
    s = KP.status(kit2)
    case("the record gone, its earlier copy whole: the kit stands as it did (ok, 3 photos), nothing is 'not where it should be'",
         s["state"] == "ok" and s["photos"] == 3 and KP.check(kit2)["ok"], s)
    code, out = w.cmd("kit_points.py", "repair", kit2)
    case("... and `repair` puts the record back from the earlier copy, byte for byte", code == 0 and raw(f2) == was2 and out == W.get("repair_prev"), (code, out))

    # -- both cut short: rebuilt from the numbered list
    kit3, src3, added3 = w.kit("Both")
    hid3 = kit3 / ".kit"
    f3, p3 = hid3 / "kit-points.json", hid3 / "kit-points.prev.json"
    was3, theirs = rec(kit3), (tree(src3), tree(added3[0].parent))
    bad_a, bad_b = raw(f3)[:150], raw(p3)[:140]
    f3.write_bytes(bad_a)
    p3.write_bytes(bad_b)
    sheet3 = raw(hid3 / "sheet.json")
    w.fresh()
    case("both cut short: every writer stops and the page says to tell the Assistant (as before)",
         KP.why_unreadable(kit3) == W["record_damaged"] and trouble(KP, lambda: KP.point(kit3, [str(added3[0])])) == W["record_damaged"])
    code, out = w.cmd("kit_points.py", "repair", kit3)
    w.fresh()
    now3 = rec(kit3) if code == 0 else {"points": {}, "next": 0}
    case("`repair`: the record is REBUILT from the numbered list: every photo under its own number, each where it is",
         code == 0 and facts(now3) == facts(was3) and now3["next"] == was3["next"], (code, out))
    case("... the list itself is the very file it was, and the kit works again (status ok, the gate open)",
         raw(hid3 / "sheet.json") == sheet3 and KP.why_unreadable(kit3) is None and KP.check(kit3)["ok"])
    aside = [raw(hid3 / n) for n in kept_aside(kit3)]
    case("... the two files that could not be read are KEPT under dated names, never deleted", sorted(aside) == sorted([bad_a, bad_b]), kept_aside(kit3))
    case("... the earlier copy reads again too", (lambda d: facts(d) == facts(was3))(rec(kit3, "kit-points.prev.json")) if code == 0 else False)
    case("... their photos were only read: not a byte of theirs changed, nothing written beside them", (tree(src3), tree(added3[0].parent)) == theirs)
    code2, out2 = w.cmd("kit_points.py", "repair", kit3)
    rebuilt = raw(f3)
    case("`repair` again: nothing to do, nothing written", code2 == 0 and out2 == W.get("repair_fine") and raw(f3) == rebuilt, (code2, out2))

    # -- the damaged files can't be kept aside: nothing is written over them
    f3.write_bytes(bad_a[:90])
    p3.write_bytes(bad_b[:80])
    w.fresh()
    real_aside = KP._aside
    KP._aside = lambda hid, raw: None
    try:
        said = trouble(KP, lambda: KP.repair(kit3)) if hasattr(KP, "repair") else ""
    finally:
        KP._aside = real_aside
    case("`repair` when the damaged files can't be kept aside: it stops, and both are the very bytes they were",
         said != "" and raw(f3) == bad_a[:90] and raw(p3) == bad_b[:80], said)

    # -- both gone, one photo moved since and ANOTHER file of its name and size where it was: never guessed
    kit4, src4, added4 = w.kit("Moved")
    hid4 = kit4 / ".kit"
    was4 = rec(kit4)
    two = next(p for p in was4["points"].values() if p.get("n") == 2)
    moved = w.work / "pics" / "elsewhere" / two["name"]
    moved.parent.mkdir(parents=True)
    os.rename(two["place"], moved)
    jpg(two["place"], "an impostor")            # the same name, the same size, another photo
    (hid4 / "kit-points.json").unlink()
    (hid4 / "kit-points.prev.json").unlink()
    w.fresh()
    code, out = w.cmd("kit_points.py", "repair", kit4)
    w.fresh()
    got = numbers(kit4) if (hid4 / "kit-points.json").exists() else None
    case("both gone, one photo moved since and another file of its name and size in its place: that file is NOT taken; "
         "the other three are back under their numbers, and photo 2 is named",
         code == 1 and got is not None and [n for n, _ in got] == [1, 3, 4] and "photo 2" in out and two["name"] in out, (code, out, got))
    case("... the kit says which photo is missing, with the page's own way to put it back", "lost track of 1 photo." in str(KP.why_unreadable(kit4)))
    code, out = w.cmd("new_kit_box.py", "add", kit4.name, moved)
    w.fresh()
    back = {p["n"]: p for p in rec(kit4)["points"].values() if p["what"] == "photo"} if (hid4 / "kit-points.json").exists() else {}
    case("... picked again from where it is now, it is back under number 2 and the kit is well",
         code == 0 and sorted(back) == [1, 2, 3, 4] and back.get(2, {}).get("place") == str(moved) and KP.why_unreadable(kit4) is None, (code, out))

    # -- the record gone AND the list gone: writers stop as before, and repair says why it can't
    kit5, src5, added5 = w.kit("No list")
    hid5 = kit5 / ".kit"
    (hid5 / "kit-points.json").rename(hid5 / "r.aside")
    (hid5 / "sheet.json").rename(hid5 / "s.aside")
    w.fresh()
    def theirs5():      # the record's own files (the kit's other jobs, its photo words, write their own notes meanwhile)
        return {k: v for k, v in tree(hid5).items() if (k.startswith(("kit-points", "sheet")) or k.endswith(".aside")) and "lock" not in k and "warm" not in k}
    held = theirs5()
    said = trouble(KP, lambda: KP.point(kit5, [str(jpg(w.work / "pics" / "x" / "new.jpg", "new"))]))
    code, out = w.cmd("kit_points.py", "repair", kit5)
    case("the record gone and the list gone too: writers still stop (numbers never start again), and `repair` says it can't, "
         "changing nothing", said == W["record_missing"] and code == 1 and W.get("repair_no_list", "?") in out and theirs5() == held, (said, code, out))

    # -- a record that can't be read RIGHT NOW is never "damaged"
    if os.name == "posix" and os.geteuid() != 0:
        kit6, _s, _a = w.kit("Busy", more=0)
        f6 = kit6 / ".kit" / "kit-points.json"
        os.chmod(f6, 0)
        w.fresh()
        try:
            code, out = w.cmd("kit_points.py", "repair", kit6)
        finally:
            os.chmod(f6, 0o644)
        case("a record that is there and can't be read at this moment: `repair` stops, sets nothing aside, writes nothing",
             code == 1 and W["record"] in out and not kept_aside(kit6), (code, out))
    else:
        print("SKIP  a record that can't be read at this moment (no way to make one unreadable here)")

    # -- everything gone, the list too, and the box's log knows the kit had photos: never called fine
    kit8, _s8, _a8 = w.kit("All gone", more=0)
    for n in ("kit-points.json", "kit-points.prev.json", "sheet.json"):
        (kit8 / ".kit" / n).unlink()
    w.fresh()
    code, out = w.cmd("kit_points.py", "repair", kit8)
    case("the record, its earlier copy and the list all gone: `repair` says it can't, never 'reads as it should'",
         code == 1 and W.get("repair_no_list", "?") in out and W.get("repair_fine", "?") not in out, (code, out))

    # -- talking videos: which page a video was for comes back too; one the box's log never had is named
    kit9, _s9, _a9 = w.kit("Talk", photos=2, more=0)
    hid9 = kit9 / ".kit"
    talk, both, only = (clip(w.work / "pics" / "talks" / n, n) for n in ("talk.MOV", "both.MOV", "only.MOV"))
    w.cmd("new_kit_box.py", "add", kit9.name, talk, both)
    w.fresh()
    KP.point(kit9, [talk, both, only], role="talking")
    KP.warm(kit9)
    r9 = rec(kit9)
    for p in r9["points"].values():
        if p["name"] == "talk.MOV":                     # a video that is only for the talking reel page
            p.pop("also", None)
            p["role"] = "talking"
    keys = {p["name"]: p.get("vkey") for p in r9["points"].values()}
    ff, tf = hid9 / "footage" / "facts.json", hid9 / "talking" / "facts.json"
    foot, tk = json.loads(raw(ff) or b"{}"), json.loads(raw(tf) or b"{}")
    if keys["both.MOV"] in foot and {keys[n] for n in ("talk.MOV", "both.MOV", "only.MOV")} <= set(tk):
        foot.pop(keys["talk.MOV"], None)
        ff.write_text(json.dumps(foot), encoding="utf-8")
        (hid9 / "talking.json").write_text(json.dumps({"v": 1, "video": "only.MOV"}), encoding="utf-8")
        for n in ("kit-points.json", "kit-points.prev.json"):
            (hid9 / n).unlink()
        code, out = w.cmd("kit_points.py", "repair", kit9)
        w.fresh()
        case("rebuilt: a talking video is a talking video again, and one that was footage too is both", sorted(v["name"] for v in KP.videos(kit9, "talking")) == ["both.MOV", "talk.MOV"]
             and [v["name"] for v in KP.videos(kit9, "footage")] == ["both.MOV"], (out, [(v["name"], v["role"]) for v in KP.videos(kit9, None)]))
        case("... a talking reel's video the box's log never had is named, never called back", code == 1 and "only.MOV" in out and "talking reel page" in out, (code, out))
    else:
        print("SKIP  a talking video put back by repair (the kit kept no facts for the pretend videos here)")

    # -- a video: put back only when the kit's own kept facts hold its key
    kit7, src7, _ = w.kit("Film", photos=2, more=0)
    hid7 = kit7 / ".kit"
    v_old, v_new = clip(w.work / "pics" / "clips" / "bts.mp4", "old", old=True), clip(w.work / "pics" / "clips" / "fresh.mp4", "new", old=False)
    code, out = w.cmd("new_kit_box.py", "add", kit7.name, v_old, v_new)
    was7 = rec(kit7)
    vids7 = {p["name"]: p for p in was7["points"].values() if p["what"] == "video"}
    kept = json.loads(raw(hid7 / "footage" / "facts.json") or b"{}")
    if code == 0 and len(vids7) == 2 and vids7["bts.mp4"]["vkey"] in kept and vids7["fresh.mp4"]["vkey"] not in kept:
        (hid7 / "kit-points.json").write_bytes(b"{")
        (hid7 / "kit-points.prev.json").write_bytes(b"[")
        code, out = w.cmd("kit_points.py", "repair", kit7)
        w.fresh()
        now7 = rec(kit7)
        v7 = {p["name"]: p for p in now7["points"].values() if p["what"] == "video"}
        case("a video the box's log names, still the same file, whose key the kit's own kept facts hold: back under the same "
             "name and key; one with no such proof is named, to add again",
             code == 1 and list(v7) == ["bts.mp4"] and facts(now7)[vids7["bts.mp4"]["id"] if "id" in vids7["bts.mp4"] else next(i for i, p in was7["points"].items() if p["name"] == "bts.mp4")]
             == facts(was7)[next(i for i, p in was7["points"].items() if p["name"] == "bts.mp4")] and "fresh.mp4" in out
             and [n for n, _ in numbers(kit7)] == [1, 2], (code, out))
    else:
        print("SKIP  a video put back by repair (the kit kept no facts for the pretend video here)")


# ---------------------------------------------------------------- T44

def check_t44(w, KP, NB):
    group("T44: the kit's drive drops out for an instant as an Add starts")
    W = KP.WORDS
    kit, src, added = w.kit("Drop")
    hid = kit / ".kit"
    f, prev, sheet = hid / "kit-points.json", hid / "kit-points.prev.json", hid / "sheet.json"
    first = rec(kit, "kit-points.prev.json")
    case("ordinary day: a kit made in one go starts at photo 1 and keeps a second copy of its first record",
         sorted(p["n"] for p in first["points"].values()) == [1, 2, 3])
    new = [str(jpg(w.work / "pics" / "Drop new" / f"b{i}.jpg", f"drop-b{i}")) for i in range(2)]
    held = (raw(f), raw(prev), raw(sheet))

    if os.name == "nt":
        # (a PC won't let a folder be renamed while the kit's lock inside it is held open, so a drive can't be played this way there)
        print("SKIP  the kit's whole folder gone for an instant (not on a PC: a folder with an open file in it can't be moved aside)")
    else:
        # the kit's WHOLE folder is away for the instant the add reads the record (kp3)
        away = w.work / "kit-away"
        orig_places, orig_head = KP._assistant_places, KP.head_hash

        def places():
            out = orig_places()
            os.rename(kit, away)                            # the drive drops as the add starts...
            return out

        def head(p):
            if away.exists():
                os.rename(away, kit)                        # ...and is back while the new files are read
            return orig_head(p)
        KP._assistant_places, KP.head_hash = places, head
        try:
            said = trouble(KP, lambda: KP.point(kit, new))
        finally:
            KP._assistant_places, KP.head_hash = orig_places, orig_head
            if away.exists():
                os.rename(away, kit)
        w.fresh()
        case("the kit's folder gone for the instant the add reads its record: the add STOPS in plain words",
             said == W["record"], said)
        case("... and nothing was saved: the record, its earlier copy and the list are the very bytes they were (no photo 1 again)",
             (raw(f), raw(prev), raw(sheet)) == held, numbers(kit))

    # only the record's files are out of sight while the writer reads them (the folder itself is there)
    orig_fw = KP._for_write
    names = ("kit-points.json", "kit-points.prev.json", "sheet.json")

    def fw(k, heal=False):
        for n in names:
            os.rename(hid / n, hid / ("x-" + n))
        try:
            return orig_fw(k, heal)
        finally:
            for n in names:
                os.rename(hid / ("x-" + n), hid / n)
    KP._for_write = fw
    try:
        said = trouble(KP, lambda: KP.point(kit, new))
    finally:
        KP._for_write = orig_fw
    w.fresh()
    case("the record out of sight only while the writer reads it: read again just before the save, it is there, so NOTHING is saved over it",
         said == W["record"] and (raw(f), raw(prev), raw(sheet)) == held, (said, numbers(kit)))

    # two photos never share a number
    st = orig_fw(kit)
    a, b = sorted(st["points"])[:2]
    st["points"][b]["n"] = st["points"][a]["n"]
    said = trouble(KP, lambda: KP._save(kit, st))
    w.fresh()
    case("a save that would give two photos one number is refused, and the record is the very file it was", said != "" and raw(f) == held[0], said)

    # the ordinary day: the drive steady
    res = KP.point(kit, new)
    w.fresh()
    case("ordinary day: the same add with the drive steady takes the NEXT numbers (5 and 6), saves once, and keeps the record "
         "before as the earlier copy", res["added"] == 2 and sorted(res["numbers"]) == [5, 6] and [n for n, _ in numbers(kit)] == [1, 2, 3, 4, 5, 6]
         and raw(prev) == held[0], (res.get("numbers"), numbers(kit)))
    again = raw(f)
    res = KP.point(kit, new)
    case("ordinary day: pointed at again, nothing is added and nothing is written", res["added"] == 0 and res["there"] == 2 and raw(f) == again)
    kit2 = w.content / "Brand new_12-23-26"
    (kit2 / ".kit").mkdir(parents=True)
    import kit as K
    K.save_rec(kit2, {"name": "Brand new", "date": "2026-12-23", "folder": kit2.name, "source": "box", "photos": [], "points": True, "made": "2026-12-23T10:00:00"})
    res = KP.point(kit2, new)
    case("ordinary day: a kit with no record yet still gets its first one (photos 1 and 2)", res["added"] == 2 and sorted(res["numbers"]) == [1, 2])


# ---------------------------------------------------------------- N24

def check_n24(w, KP, NB):
    group("N24: a record put back from its earlier copy says, once, what the last save had that it lacks")
    W = KP.WORDS
    line = "This post kit's list was repaired from an earlier copy. 1 video you added last isn't in it: add it again."
    kit, src, _ = w.kit("Note", photos=2, more=0)
    hid = kit / ".kit"
    f, note_file = hid / "kit-points.json", hid / "kit-points-fell-back.json"
    vid = clip(w.work / "pics" / "note clips" / "bts.mp4", "note")
    code, out = w.cmd("new_kit_box.py", "add", kit.name, vid)
    w.fresh()
    s = KP.status(kit)
    code1, out1 = w.cmd("kit_points.py", "status", kit)
    case("ordinary day: a kit whose record reads has no note: status is what it was, the chat says its two lines, no note file is made",
         code == 0 and "note" not in s and s["state"] == "ok" and s["videos"] == 1 and len(out1.splitlines()) == 2 and not note_file.exists()
         and getattr(KP, "fell_back_line", lambda k, by="page": "")(kit) == "", (s, out1))
    whole = raw(f)
    f.write_bytes(whole[:200])                          # the record cut short: the earlier copy (2 photos, no video) carries on
    w.fresh()
    s = KP.status(kit)
    case("the record cut short after a video was added: the kit's page SAYS it (the strip's note), and still stands as it did otherwise",
         s.get("note") == line and s["state"] == "ok" and s["words"] == "" and s["videos"] == 0, s)
    case("... the line is the one written for it, and names no place", W.get("fell_back", "").format(n="1 video", isnt="isn't", it="it") == line
         and str(w.work) not in json.dumps(s) and "/private/" not in json.dumps(s))
    tag = html.unescape(KP.banner_tag(kit))
    case("... the strip every page of the kit shows carries it, and its script draws it", "1 video you added last" in tag and "s.note" in tag)
    note = json.loads(raw(note_file) or b"{}")
    case("... what is missing is written down once, by name, in the kit's own hidden folder (never a path)",
         [v.get("name") for v in note.get("videos", [])] == ["bts.mp4"] and str(w.work) not in json.dumps(note), note)
    w.fresh()
    case("... a page keeps saying it for a while (a second look still has it)", KP.status(kit).get("note") == line)
    c1, o1 = w.cmd("kit_points.py", "status", kit)
    c2, o2 = w.cmd("kit_points.py", "status", kit)
    c3, o3 = w.cmd("kit_points.py", "check", kit)
    case("... the chat says it ONCE: the first command that sees it, not the next ones", o1.count(line) == 1 and line not in o2 and line not in o3, (o1, o2, o3))
    # a later writer puts the record back from the earlier copy; the note is still said
    extra = jpg(w.work / "pics" / "note extra" / "late.jpg", "late")
    said = trouble(KP, lambda: KP.point(kit, [str(extra)]))
    w.fresh()
    case("a later writer saves the record again from the earlier copy: the page still says what that copy lacked",
         said == "" and json.loads(raw(f)).get("points") is not None and KP.status(kit).get("note") == line, said)
    # the window passes
    note = json.loads(raw(note_file) or b"{}")
    if isinstance(note.get("page_first"), (int, float)):
        note["page_first"] = time.time() - getattr(KP, "FELL_SHOWN", 600.0) - 5
        note_file.write_text(json.dumps(note), encoding="utf-8")
    w.fresh()
    case("... and only for a while: after that the page says it no more", bool(note) and "note" not in KP.status(kit))
    note["page_first"] = time.time()
    note_file.write_text(json.dumps(note), encoding="utf-8")
    w.fresh()
    code, out = w.cmd("new_kit_box.py", "add", kit.name, vid)
    w.fresh()
    s = KP.status(kit)
    case("the video added again: it is in the kit under the same name, and the line stops by itself",
         code == 0 and s["videos"] == 1 and "note" not in s and json.loads(raw(note_file) or b"{}").get("done") is True, (code, out, s))

    # nothing missing: nothing said
    kit2, _s, _a = w.kit("Quiet", photos=2, more=0)
    f2 = kit2 / ".kit" / "kit-points.json"
    f2.write_bytes(raw(f2)[:120])
    w.fresh()
    s = KP.status(kit2)
    case("ordinary fall-back with nothing missing (the earlier copy holds everything): nothing is said and no note is made",
         "note" not in s and s["state"] == "ok" and s["photos"] == 2 and not (kit2 / ".kit" / "kit-points-fell-back.json").exists(), s)


# ---------------------------------------------------------------- N23

def swap(p, tag):
    """Other bytes of the SAME size under the same name, with the very same time (a tool that saves in place and
    keeps the time)."""
    st = os.stat(p)
    was = Path(p).read_bytes()
    jpg(p, tag) if str(p).lower().endswith(".jpg") else Path(p).write_bytes(was[:16] + bytes(len(was) - 16))
    assert os.stat(p).st_size == st.st_size
    os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns))
    return was, st


def check_n23(w, KP, NB):
    group("N23: the look before a full-size file is used reads its first megabyte")
    kit, src, _ = w.kit("Head", photos=2, more=0)
    vid = clip(w.work / "pics" / "head clips" / "walk.mp4", "walk")
    w.cmd("new_kit_box.py", "add", kit.name, vid)
    w.fresh()
    pts = KP.load(kit)
    one = next(p for p in pts.values() if p.get("n") == 1)
    reads = []
    orig = KP.head_hash

    def counted(p):
        reads.append(str(p))
        return orig(p)
    KP.head_hash = counted
    try:
        s = KP.status(kit)
        case("ordinary day: a page that only LOOKS reads no first megabyte (as before)", s["state"] == "ok" and reads == [], reads)
        c = KP.check(kit)
        n1 = len(reads)
        c2 = KP.check(kit)
        case("ordinary day: the gate is open on files that are what they were, at the price of ONE first megabyte a file a make",
             c["ok"] and c2["ok"] and n1 == 3 and len(reads) == 3, (c, reads))
        got = KP.file_of(kit, n=1)
        case("ordinary day: the file handed over for photo 1 is the file itself", got["state"] == "here" and str(got["path"]) == one["place"])

        # a tool saved photo 1 in place: other bytes, the same size, the same time
        was, st1 = swap(one["place"], "saved in place")
        w.fresh()
        del reads[:]
        s = KP.status(kit)
        case("the photo's bytes swapped under the same size and time: a look can't know (it reads nothing), as before", s["state"] == "ok" and reads == [])
        c = KP.check(kit)
        case("... but THE GATE reads the first megabyte and holds it: 'changed', as any photo saved again is, with Use the new versions",
             c["ok"] is False and c["state"] == "changed" and c["accept"] is True and [x.get("n") for x in c["stuck"]] == [1], c)
        got = KP.file_of(kit, n=1)
        case("... and the file is not handed over to be used", got["state"] == "changed" and got["path"] is None, got)
        case("... a make that does not use that photo is not held up", KP.check(kit, numbers=[2], vnames=[])["ok"])
        del reads[:]
        s = KP.status(kit)
        case("... the page's own strip says it from then on, with its button, still without a read",
             s["state"] == "changed" and s["accept"] is True and reads == [], (s, reads))
        res = KP.accept_changed(kit)
        w.fresh()
        now = next(p for p in KP.load(kit).values() if p.get("n") == 1)
        case("... Use the new versions takes it: same number, its first megabyte as it is now, and the gate is open again",
             res["n"] == 1 and now["id"] == one["id"] and now["head"] != one["head"] and KP.check(kit)["ok"], res)

        # the page server started over between the refusal and the press: it remembers nothing, and the press still takes it
        swap(one["place"], "in place again")
        w.fresh()
        getattr(KP, "_HEAD_OFF", {}).clear()
        res = KP.accept_changed(kit)
        w.fresh()
        case("... Use the new versions never does nothing: a page server that has started over since takes the photo too",
             res["n"] == 1 and KP.check(kit)["ok"], res)

        # the video
        vpt = next(p for p in KP.load(kit).values() if p["what"] == "video")
        swap(vpt["place"], "x")
        w.fresh()
        c = KP.check(kit, numbers=[], vnames=[vpt["vname"]])
        case("a video whose bytes were swapped the same way is held too", c["ok"] is False and c["state"] == "changed", c)
        case("... and the photos alone still pass", KP.check(kit, vnames=[])["ok"])
    finally:
        KP.head_hash = orig

    # the chat: each command a process of its own
    two = next(p for p in KP.load(kit).values() if p.get("n") == 2)
    was2, st2 = swap(two["place"], "the chat's swap")
    c0, o0 = w.cmd("kit_points.py", "check", kit)
    case("the chat's `check` (the gate) holds a photo swapped under its size and time", c0 == 1 and "saved again" in o0, (c0, o0))
    c1, o1 = w.cmd("kit_points.py", "accept", kit)
    c2, o2 = w.cmd("kit_points.py", "check", kit)
    w.fresh()
    case("... and the chat's `accept` takes what the gate held (the photo and the video), so the gate opens",
         c1 == 0 and "Using the new versions of 1 photo and 1 video." in o1 and c2 == 0, (o1, c2, o2))
    # put back: the gate opens by itself
    Path(two["place"]).write_bytes(was2)
    os.utime(two["place"], ns=(st2.st_atime_ns, st2.st_mtime_ns))
    w.fresh()
    c = KP.check(kit, numbers=[2], vnames=[])
    Path(two["place"]).write_bytes(JPEG + b"\n" + b"the chat's swap".ljust(24, b"."))
    os.utime(two["place"], ns=(st2.st_atime_ns, st2.st_mtime_ns))
    w.fresh()
    case("the gate goes by the bytes each time it is asked: the earlier bytes put back under the same time are held, the recorded ones pass",
         c["ok"] is False and KP.check(kit, numbers=[2], vnames=[])["ok"], c)

    # another drive of the same name, with no number of its own, other pictures at the same places (kp6 b)
    A, B = w.work / "mntA" / "T7", w.work / "mntB" / "T7"
    for i in range(2):
        jpg(A / "Smith" / f"IMG_{i + 1:04d}.jpg", f"drive-a-{i}")
    w.drives([{"path": str(A), "name": "T7", "id": None, "total": 10 ** 12, "free": 10 ** 11}])
    code, out = w.cmd("new_kit_box.py", "new", "Twin drive", A / "Smith")
    kit2 = next(d for d in sorted(w.content.iterdir()) if d.name.startswith("Twin drive_"))
    for q in sorted((A / "Smith").iterdir()):
        d = jpg(B / "Smith" / q.name, "drive-b-" + q.name[-6:])
        os.utime(d, ns=(q.stat().st_atime_ns, q.stat().st_mtime_ns))
    w.drives([{"path": str(B), "name": "T7", "id": None, "total": 10 ** 12, "free": 10 ** 11}])
    c = KP.check(kit2)
    case("another drive of the same name with other pictures of the same names, sizes and times: the gate holds both, never 'every one can be used'",
         code == 0 and c["ok"] is False and c["state"] == "changed" and len(c["stuck"]) == 2, (code, c))
    w.drives([{"path": str(A), "name": "T7", "id": None, "total": 10 ** 12, "free": 10 ** 11}])
    case("... the right drive back in: the gate opens", KP.check(kit2)["ok"])
    w.drives([])


def dead_box(w, name, stop, src):
    """A box run (the copying road) killed hard after `stop` copies: its tray's folder."""
    was = set(p.name for p in (w.studio / "box").iterdir()) if (w.studio / "box").is_dir() else set()
    env = dict(w.env, STUDIO_BOX_COPIES_FOR_TESTS="1", STUDIO_BOX_STOP_FOR_TESTS=str(stop))
    r = subprocess.run([sys.executable, str(SCRIPTS / "new_kit_box.py"), "new", name, str(src)], capture_output=True, text=True, env=env, timeout=300)
    new = [p for p in (w.studio / "box").iterdir() if p.is_dir() and p.name not in was]
    return r.returncode, new[0]


def other_program():
    """Some other live program (its number is what a dead job's record may name after a restart)."""
    return subprocess.Popen([sys.executable, "-c", "import sys; sys.stdin.read()"], stdin=subprocess.PIPE)


def end(p):
    p.stdin.close()                                     # it ends by itself
    p.wait(30)


def box_run(w, kit_name):
    log = json.loads((w.asst / ".studio" / "box-adds.json").read_text(encoding="utf-8"))
    return next(x for x in reversed(log["runs"]) if x["kit"] == kit_name)


def check_t51(w, KP, NB):
    group("T51: a copy cut off by a restart, and its old number belongs to another program")
    src = w.work / "pics" / "Cutoff"
    for i in range(5):
        jpg(src / f"C_{i}.jpg", f"cut-{i}")
    code, tray = dead_box(w, "Cutoff", 2, src)
    kit = next(d for d in w.content.iterdir() if d.name.startswith("Cutoff_"))
    j = json.loads((tray / "job.json").read_text(encoding="utf-8"))
    case("the job was cut off part way, its record still says working", code == 9 and j["state"] == "working", (code, j))
    case("its record says it held a lock of its own", j.get("lock") is True, j)
    p = other_program()
    try:
        (tray / "job.json").write_text(json.dumps(dict(j, pid=p.pid)), encoding="utf-8")
        case("the page is told it stopped, though its old number is a live program's", NB.job(tray.name)["state"] == "stopped", NB.job(tray.name))
        case("... and no card says the kit is still being made", all(m["kit"] != kit.name for m in NB.making()), NB.making())
        c, out = w.cmd("new_kit_box.py", "finish")
        case("... `finish` finishes it: all five in, the kit's list made", c == 0 and "Finished 1 run" in out
             and len(list((kit / "Photos").glob("*.jpg"))) == 5 and (kit / ".kit" / "sheet.json").exists(), (c, out[-300:]))
    finally:
        end(p)

    # a job that ends between the look at its record and the look at its lock is told by its own last line
    t = NB.tray_new("kit")
    NB.job_write(t["id"], state="working", words="Copying", done=1, of=1, name="Quick", kit="Quick")
    real = getattr(NB, "_job_alive", None)

    def just_ended(tid, d):
        NB.job_write(tid, state="done", words="Done.", done=1, of=1, name="Quick", kit="Quick", go="/x")
        return False
    if real is not None:
        NB._job_alive = just_ended
        try:
            case("a job that ends between the two looks is told as done, never as stopped", NB.job(t["id"])["state"] == "done", NB.job(t["id"]))
        finally:
            NB._job_alive = real

    # an update landed mid-job: a record the code on main wrote (no lock mark), its process alive
    old = dead_box(w, "Older", 1, src)[1]
    kit2 = next(d for d in w.content.iterdir() if d.name.startswith("Older_"))
    j = json.loads((old / "job.json").read_text(encoding="utf-8"))
    j.pop("lock", None)
    p = other_program()
    try:
        (old / "job.json").write_text(json.dumps(dict(j, pid=p.pid)), encoding="utf-8")
        case("a job an older version started, still alive: it reads as running", NB.job(old.name)["state"] == "working")
        c, out = w.cmd("new_kit_box.py", "finish")
        case("... and is never finished a second time beside itself", c == 0 and "Finished" not in out and len(list((kit2 / "Photos").glob("*.jpg"))) == 1, out[-300:])
    finally:
        end(p)
    case("... once it has ended, it reads as stopped, as before", NB.job(old.name)["state"] == "stopped")
    w.cmd("new_kit_box.py", "finish")

    # a job that really is running, in a process of its own
    t = NB.tray_new("kit")
    code = ("import sys; sys.path.insert(0, %r); import new_kit_box as NB\n"
            "with NB._job_lock(%r):\n    NB.job_write(%r, state='working', words='Copying', done=1, of=9, name='Live', kit='Live')\n"
            "    print('on', flush=True); sys.stdin.read()" % (str(SCRIPTS), t["id"], t["id"]))
    p = subprocess.Popen([sys.executable, "-c", code], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=w.env)
    try:
        ready = p.stdout.readline().strip()
        looks = [NB.job(t["id"])["state"] for _ in range(20)]
        # its number in the record is nobody's any more, and it still runs: the lock is what counts
        f = NB.job_path(t["id"])
        f.write_text(json.dumps(dict(json.loads(f.read_text(encoding="utf-8")), pid=2 ** 22 + 7)), encoding="utf-8")
        case("a job that is running reads as running at every look, by its lock", ready == "on" and looks == ["working"] * 20
             and NB.job(t["id"])["state"] == "working" and any(m["kit"] == "Live" for m in NB.making()), (ready, looks))
    finally:
        end(p)
    case("... and as stopped the moment it is gone", NB.job(t["id"])["state"] == "stopped")


def waiting_box(w, NB, name, road, tag):
    """A post kit of three photos whose third went away between Choose and Make: (the tray, the kit, the third's place)."""
    src = w.work / "mnt" / tag / name
    for i in range(3):
        jpg(src / f"IMG_{i + 1:04d}.jpg", f"{tag}-{i}")
    if road == "copies":
        os.environ[NB.COPIES_FOR_TESTS] = "1"
    try:
        tray = NB._tray_from_paths("kit", None, [src])
        third = src / "IMG_0003.jpg"
        os.rename(third, w.work / f"{tag}-kept.jpg")
        NB._run_tray(tray, name=name, make=None)
    finally:
        os.environ.pop(NB.COPIES_FOR_TESTS, None)
    kit = next(d for d in w.content.iterdir() if d.name.startswith(name + "_"))
    return tray, kit, third


def holds_of(KP, kit, road):
    if road == "copies":
        return {p.name: p.read_bytes() for p in (kit / "Photos").glob("*.jpg")}
    KP._CACHE.clear()
    return {p["name"]: Path(p["place"]).read_bytes() for p in KP.load(kit).values()}


def jobs(w, name):
    """What the pages were told at the end of every box run of this name."""
    out = []
    for f in sorted((w.studio / "box").glob("*/job.json")):
        j = json.loads(f.read_text(encoding="utf-8"))
        if j.get("name") == name:
            out.append(j)
    return out


def check_n22(w, KP, NB):
    group("N22: a file the box waited for, and another file at its place when it is finished")
    for road in ("points", "copies"):
        extra = {NB.COPIES_FOR_TESTS: "1"} if road == "copies" else {}
        tray, kit, third = waiting_box(w, NB, f"Wait {road}", road, f"w-{road}")
        case(f"({road}) two are in and the run waits for the third", box_run(w, kit.name)["status"] == "waiting" and len(holds_of(KP, kit, road)) == 2)
        jpg(third, "a stranger, same size")
        t = time.time() - 9000
        os.utime(third, (t, t))
        other = w.work / "pics" / f"Unrelated {road}"
        jpg(other / "J.jpg", f"unrelated-{road}")
        r = subprocess.run([sys.executable, str(SCRIPTS / "new_kit_box.py"), "new", f"Unrelated {road}", str(other)], capture_output=True, text=True,
                           env=dict(w.env, **extra), timeout=300)
        case(f"({road}) another post kit's box leaves the waiting run alone", r.returncode == 0 and box_run(w, kit.name)["status"] == "waiting"
             and len(holds_of(KP, kit, road)) == 2, (r.stdout[-300:], box_run(w, kit.name)["status"]))
        says = [j["words"] for j in jobs(w, f"Unrelated {road}")]
        case(f"({road}) ... and says so there, naming the post kit it is about", len(says) == 1 and f"In Wait {road}: IMG_0003.jpg isn't the file you chose any more" in says[0]
             and str(w.work) not in says[0], says)
        r = subprocess.run([sys.executable, str(SCRIPTS / "new_kit_box.py"), "add", f"Unrelated {road}", str(jpg(other / "K.jpg", f"k-{road}"))],
                           capture_output=True, text=True, env=dict(w.env, **extra), timeout=300)
        case(f"({road}) ... once: the next box does not say it again", r.returncode == 0 and len(jobs(w, f"Unrelated {road}")) == 2
             and sum("isn't the file" in j["words"] for j in jobs(w, f"Unrelated {road}")) == 1, r.stdout[-300:])
        c, out = w.cmd("new_kit_box.py", "finish")
        case(f"({road}) `finish`: the stranger is left out, the kit keeps its two, and it is said", c == 0 and len(holds_of(KP, kit, road)) == 2
             and "IMG_0003.jpg isn't the file you chose any more" in out and str(w.work) not in out.split("isn't the file")[-1], out[-500:])
        c, out = w.cmd("new_kit_box.py", "finish")
        case(f"({road}) ... once, and nothing waits any more", c == 0 and "isn't the file" not in out and box_run(w, kit.name)["status"] == "done", out[-300:])
        # the button again in the same box, with the right file back: it comes in
        os.replace(w.work / f"w-{road}-kept.jpg", third)
        if road == "copies":
            os.environ[NB.COPIES_FOR_TESTS] = "1"
        try:
            code, j = NB._run_tray(NB.tray_load(tray["id"]), name=f"Wait {road}", make=None)
        finally:
            os.environ.pop(NB.COPIES_FOR_TESTS, None)
        case(f"({road}) the right file back at its place, the button again: it comes in", code == 0 and j["state"] == "done" and len(holds_of(KP, kit, road)) == 3
             and "isn't the file" not in j["words"] and not j.get("stay"), (code, j))

    # the ordinary day: the same file back under another time (a drive that keeps its own), finished by `finish`
    tray, kit, third = waiting_box(w, NB, "Plain wait", "points", "plain")
    os.replace(w.work / "plain-kept.jpg", third)
    t = time.time() - 3600
    os.utime(third, (t, t))
    c, out = w.cmd("new_kit_box.py", "finish")
    case("the file that was chosen, its time shifted: in, with no line about it", c == 0 and len(holds_of(KP, kit, "points")) == 3
         and "isn't the file" not in out and box_run(w, kit.name)["status"] == "done", out[-300:])

    # the drive is back with the very file, and they go on to make another post kit: it is finished, as before
    for road in ("points", "copies"):
        extra = {NB.COPIES_FOR_TESTS: "1"} if road == "copies" else {}
        tray, kit, third = waiting_box(w, NB, f"Back {road}", road, f"b-{road}")
        os.replace(w.work / f"b-{road}-kept.jpg", third)
        r = subprocess.run([sys.executable, str(SCRIPTS / "new_kit_box.py"), "new", f"Next {road}", str(jpg(w.work / "pics" / f"next-{road}" / "N.jpg", road))],
                           capture_output=True, text=True, env=dict(w.env, **extra), timeout=300)
        case(f"({road}) the right file back, and another post kit's box: the waiting run is finished", r.returncode == 0
             and box_run(w, kit.name)["status"] == "done" and len(holds_of(KP, kit, road)) == 3 and "isn't the file" not in r.stdout, r.stdout[-300:])

    # a run that was CUT OFF (never waiting), and a photo saved again meanwhile: it comes in, as it is now
    for road in ("points", "copies"):
        src = w.work / "pics" / f"Cut {road}"
        for i in range(3):
            jpg(src / f"IMG_{i + 1:04d}.jpg", f"cut-{road}-{i}")
        env = dict(w.env, STUDIO_BOX_STOP_FOR_TESTS="0", **({NB.COPIES_FOR_TESTS: "1"} if road == "copies" else {}))
        r = subprocess.run([sys.executable, str(SCRIPTS / "new_kit_box.py"), "new", f"Cut {road}", str(src)], capture_output=True, text=True, env=env, timeout=300)
        (src / "IMG_0002.jpg").write_bytes(JPEG + b"exported again, and longer than it was before")
        c, out = w.cmd("new_kit_box.py", "new", f"After {road}", jpg(w.work / "pics" / f"after-{road}" / "A.jpg", road))
        kit = next(d for d in w.content.iterdir() if d.name.startswith(f"Cut {road}_"))
        has = holds_of(KP, kit, road)
        case(f"({road}) a run cut off, one photo exported again before the next box: all three in, the new version among them",
             r.returncode == 9 and c == 0 and len(has) == 3 and has["IMG_0002.jpg"].endswith(b"than it was before") and "isn't the file" not in out, (sorted(has), out[-300:]))

    # "add it again", in the very box that said so
    kit, _src, _a = w.kit("Again here", 2, 0)
    f = jpg(w.work / "pics" / "again-here" / "NEW.jpg", "first")
    tray = NB._tray_from_paths("add", kit.name, [f])
    os.rename(f, w.work / "again-here.jpg")
    NB._run_tray(tray)
    f.write_bytes(JPEG + b"their own new export of it, longer than before")
    code, j = NB._run_tray(NB.tray_load(tray["id"]))
    case("nothing else in the box: it stops and says to add the file again", code == 1 and "add it again" in j["words"], (code, j))
    t = NB.tray_load(tray["id"])
    NB.add_paths(t, [f])
    NB.tray_save(t)
    code, j = NB._run_tray(t)
    case("... chosen again in that same box, the button brings it in as it is now", code == 0 and len(t["items"]) == 1 and len(holds_of(KP, kit, "points")) == 3
         and "isn't the file" not in j["words"], (code, j))
    before = json.dumps(t["items"])
    NB.add_paths(t, [f])
    case("... the same file chosen twice changes nothing in the box", json.dumps(t["items"]) == before)

    # the button again with a stranger there: done, said, kept in sight
    tray, kit, third = waiting_box(w, NB, "Press again", "points", "again")
    jpg(third, "another stranger")
    code, j = NB._run_tray(NB.tray_load(tray["id"]), name="Press again", make=None)
    case("the button again with another file there: what is in is in, the line says what was left out and stays in sight",
         code == 0 and j["state"] == "done" and j.get("stay") is True and "IMG_0003.jpg isn't the file you chose any more" in j["words"]
         and str(w.work) not in json.dumps(j) and len(holds_of(KP, kit, "points")) == 2, (code, j))

    # + Add photos on the same post kit finishes its waiting run
    tray, kit, third = waiting_box(w, NB, "Same kit", "points", "same")
    os.replace(w.work / "same-kept.jpg", third)
    more = jpg(w.work / "pics" / "same-more" / "M.jpg", "more")
    c, out = w.cmd("new_kit_box.py", "add", kit.name, more)
    case("+ Add photos on the same post kit finishes its waiting run: all four in", c == 0 and len(holds_of(KP, kit, "points")) == 4
         and all(x["status"] == "done" for x in json.loads((w.asst / ".studio" / "box-adds.json").read_text(encoding="utf-8"))["runs"] if x["kit"] == kit.name), out[-300:])

    # a run an older version logged has nothing noted: finished exactly as before, by any box
    tray, kit, third = waiting_box(w, NB, "Older wait", "points", "older")
    f = w.asst / ".studio" / "box-adds.json"
    log = json.loads(f.read_text(encoding="utf-8"))
    for x in log["runs"]:
        for m in (x.get("points") or []) + x["moves"]:
            m.pop("head", None)
    f.write_text(json.dumps(log), encoding="utf-8")
    jpg(third, "what an older run takes")
    w.cmd("new_kit_box.py", "new", "Any box", jpg(w.work / "pics" / "anybox" / "A.jpg", "anybox"))
    case("a waiting run logged by an older version: finished by the next box of any kit, as before", box_run(w, kit.name)["status"] == "done"
         and len(holds_of(KP, kit, "points")) == 3, box_run(w, kit.name))


def check_n25(w, KP, NB):
    group("N25: a move the Assistant makes, the folder spelled the other way")
    import unicodedata
    nfc, nfd = (unicodedata.normalize(x, "Zo\u00eb session") for x in ("NFC", "NFD"))
    root = w.work / "zoe"
    under = KP._under(str(root / nfd / "in" / "a.jpg"), str(root / nfc))
    case("a place under a folder spelled the other way is under it, and the rest is handed back as it is spelled", under == "in/a.jpg", under)
    case("... the folder itself is itself", KP._under(str(root / nfd), str(root / nfc)) == "")
    case("... and a folder that only starts alike is outside", KP._under(str(root / (nfd + "s") / "a.jpg"), str(root / nfc)) is None
         and KP._under(str(root / "Zoe session" / "a.jpg"), str(root / nfc)) is None)
    day = w.work / "drive" / "thursday card"
    for i in range(2):
        jpg(day / nfc / f"z{i}.jpg", f"zoe-{i}")
    if not (day / nfd).is_dir():
        print("SKIP  following on this disk: it keeps the two spellings apart, so the kit could not have been made that way", flush=True)
        return
    c, out = w.cmd("new_kit_box.py", "new", "Zoe", day / nfd / "z0.jpg", day / nfd / "z1.jpg")
    kit = next(d for d in w.content.iterdir() if d.name.startswith("Zoe_"))
    rec = json.loads((kit / ".kit" / "kit-points.json").read_text(encoding="utf-8"))
    for pt in rec["points"].values():                   # (however this computer handed the path on)
        pt["place"] = pt["place"].replace(nfc, nfd)
    (kit / ".kit" / "kit-points.json").write_text(json.dumps(rec), encoding="utf-8")
    os.rename(day / nfc, w.work / "drive" / nfc)
    w.fresh()
    got = KP.follow([(str(day / nfc), str(w.work / "drive" / nfc))])
    w.fresh()
    case("the shoot folder moved up by the Assistant: the kit follows both photos", got["kits"].get(kit.name) == 2 and KP.status(kit)["state"] == "ok", (got, KP.status(kit)))
    case("... and it is listed as pointing into the folder, by either spelling", all(any(x["kit"] == kit.name for x in KP.pointing_into(w.work / "drive" / n)) for n in (nfc, nfd)))
    case("told again, nothing more moves", KP.follow([(str(day / nfc), str(w.work / "drive" / nfc))])["n"] == 0)


def points_of(KP, kit):
    KP._CACHE.clear()
    return {k: {a: b for a, b in p.items() if a != "was"} for k, p in KP.load(kit).items()}


def check_t11(w, KP, NB):
    group("T11: Find my photos in a folder of another shoot's photos, and the way back")
    kit, src, _ = w.kit("Smith", 3, 0)
    was = points_of(KP, kit)
    jones = w.work / "pics" / "Jones"
    for i in range(3):
        jpg(jones / f"IMG_{i + 1:04d}.jpg", f"jones-{i}").write_bytes(JPEG + b"another shoot, another size" * (i + 1))
    before = tree(jones)
    archive = w.work / "archive" / "Smith"
    archive.parent.mkdir(parents=True)
    os.rename(src, archive)
    w.fresh()
    r = KP.find(kit, jones)
    case("three files that only share a name: never 'Found', never 'saved again since you added them'", r["ok"] and r["resaved"] == 3
         and "Found" not in r["words"] and "saved again since you added" not in r["words"], r["words"])
    case("... the line says what they are, what was done with them, how to use them and how to go back",
         "3 files in Jones have the same name as photos in this post kit but aren't the files you added" in r["words"]
         and "Use the new versions" in r["words"] and "tell the Assistant and it will put this back" in r["words"] and str(w.work) not in r["words"], r["words"])
    w.fresh()
    case("... they are taken as before, and held until Use the new versions", all(KP.where(kit, p)["state"] == "changed" for p in KP.load(kit).values()))
    KP.accept_changed(kit)
    w.fresh()
    case("Use the new versions takes them, as before", KP.check(kit)["ok"] and all(str(jones) in p["place"] for p in KP.load(kit).values()))
    c, out = w.cmd("kit_points.py", "back", kit)
    w.fresh()
    pts = KP.load(kit)
    case("`back`: Use the new versions is put back: held as saved again, every fact of the photos their own", c == 0 and "last Use the new versions: 3 photos" in out
         and all(KP.where(kit, p)["state"] == "changed" for p in pts.values()) and {k: (p["size"], p["mtime"], p["head"], p["w"], p["h"]) for k, p in pts.items()}
         == {k: (p["size"], p["mtime"], p["head"], p["w"], p["h"]) for k, p in was.items()}, (c, out))
    c, out = w.cmd("kit_points.py", "back", kit)
    w.fresh()
    case("`back` again: Find my photos is put back: every line is what it was before the two presses", c == 0 and "last Find my photos: 3 photos" in out
         and points_of(KP, kit) == was, (out, points_of(KP, kit)))
    now = raw(kit / ".kit" / "kit-points.json")
    c, out = w.cmd("kit_points.py", "back", kit)
    case("... with no press left, nothing is written", c == 0 and "Nothing was changed" in out and raw(kit / ".kit" / "kit-points.json") == now, out)
    w.fresh()
    r = KP.find(kit, archive)
    w.fresh()
    case("Find in the right folder then finds them, in the words it always had", r["words"] == "Found all 3 photos in Smith." and KP.check(kit)["ok"], r["words"])
    case("the other shoot's files are byte for byte as they were", tree(jones) == before)

    # the small copies: after the way back, with the photos out of reach, no page shows the other shoot's pictures
    import arrange
    import kit as K
    # no background job here: each makes small copies of its own, of whichever photos are at the place while it works, and
    # on a slow computer it would still be at it while these photos are taken away (GitHub's PC: a copy made again just
    # after `back` had set it aside, or a photo still open when it was to go). Neither the search words nor the box's
    # own `arrange.py previews` is started; the copies are made here (KP.warm).
    for env in (os.environ, w.env):
        env.pop("PHOTO_WORDS_PRETEND", None)
        env["STUDIO_NO_PREVIEWS_JOB_FOR_TESTS"] = "1"
    for same_facts in (False, True):
        kit, src, _ = w.kit(f"Copies {same_facts}", 2, 0)
        KP.warm(kit)
        was = {p["n"]: p for p in KP.load(kit).values()}

        def shown():
            w.fresh()
            rows = arrange.sheet_rows(kit)
            return {(x["n"], z): getattr(arrange.copy_to_serve(kit, K.load_rec(kit), x, arrange.SIZES[z]), "name", None) for x in rows for z in ("s", "l")}
        first = shown()
        if not all(first.values()):
            print("SKIP  the small copies after `back` (none can be made here)", flush=True)
            break
        real = w.work / "archive" / src.name
        os.rename(src, real)
        for n, p in was.items():                        # other photos of the same names, newer (or of the very same size and second)
            q = jpg(src / p["name"], f"other-{n}")
            if not same_facts:
                q.write_bytes(q.read_bytes() + b"longer")
            os.utime(q, ns=((p["mtime"] * 10 ** 9 + 900000000,) * 2 if same_facts else (time.time_ns() + 5 * 10 ** 9,) * 2))
        w.fresh()
        res = KP.accept_changed(kit, strict=True)
        KP.warm(kit)
        other = shown()
        there = {n for n in os.listdir(arrange.previews_dir(kit)) if not n.startswith(".")}      # (never a copy still being made, under its scratch name)
        c, out = w.cmd("kit_points.py", "back", kit)
        shutil.rmtree(src)                              # the other shoot's pretend photos: out of reach
        back = shown()
        aside = kit / ".kit" / "previews-set-aside"
        case(f"`back`, the photos out of reach{' (the same size and second)' if same_facts else ''}: the pages show this kit's own small copies again",
             res["n"] == 2 and c == 0 and not set(other.values()) & set(first.values()) and back == first, (res, out, first, other, back))
        case("... the other photos' copies are set aside, not deleted", aside.is_dir() and set(os.listdir(aside)) | set(os.listdir(arrange.previews_dir(kit))) >= there
             and set(other.values()) <= set(os.listdir(aside)),
             (sorted(there), sorted(os.listdir(arrange.previews_dir(kit))), sorted(os.listdir(aside)) if aside.is_dir() else None, other))
        os.rename(real, src)
        w.fresh()
        KP.accept_changed(kit)
        case("... and the photos back in place are used as before", KP.check(kit)["ok"] and shown() == first, (KP.check(kit), shown()))

    for env in (os.environ, w.env):
        env["PHOTO_WORDS_PRETEND"] = "1"
        env.pop("STUDIO_NO_PREVIEWS_JOB_FOR_TESTS", None)

    # found and named together; a rename of the Assistant's after the press
    kit, src, _ = w.kit("Mixed", 3, 0)
    was = points_of(KP, kit)
    new = w.work / "pics" / "Mixed finals"
    os.rename(src, new)
    (new / "IMG_0002.jpg").write_bytes(JPEG + b"edited again, and longer than it was before")
    w.fresh()
    r = KP.find(kit, new)
    case("two found and one that only shares its name: two are called found, the third is told apart",
         r["words"].startswith("Found 2 of your 3 photos in Mixed finals. 1 file in it has the same name as a photo in this post kit but isn't the file you added.")
         and "If it's a different photo," in r["words"], r["words"])
    KP.accept_changed(kit)
    last = w.work / "pics" / "Mixed, delivered"
    os.rename(new, last)
    KP.follow([(str(new), str(last))])
    w.fresh()
    res = KP.back(kit)
    w.fresh()
    two = next(p for p in KP.load(kit).values() if p["n"] == 2)
    case("the folder renamed by the Assistant after the press: `back` puts back what the photo is, not where it is", res["n"] == 1 and "1 photo is held" in res["words"]
         and str(last) in two["place"] and KP.where(kit, two)["state"] == "changed" and two["size"] == was[two["id"]]["size"], (res, two))
    res = KP.accept_changed(kit)
    w.fresh()
    case("... and Use the new versions still takes it", res["n"] == 1 and KP.check(kit)["ok"], res)


def lock(p, on=True):
    """Locked in Finder (a Mac); the read-only mark (a PC). On this test's own pretend files."""
    if hasattr(os, "chflags"):
        import stat
        os.chflags(p, stat.UF_IMMUTABLE if on else 0)
    else:
        os.chmod(p, 0o444 if on else 0o666)


def check_t2(w, KP, NB):
    group("T2: a locked original, on the road that copies")
    import this_computer as TC
    src = w.work / "pics" / "Locked"
    photos = [jpg(src / f"L_{i}.jpg", f"lock-{i}") for i in range(3)]
    os.utime(photos[0], (1700000000, 1700000000))
    before = [p.read_bytes() for p in photos]
    lock(photos[0])
    env = dict(w.env, STUDIO_BOX_COPIES_FOR_TESTS="1")
    try:
        r = subprocess.run([sys.executable, str(SCRIPTS / "new_kit_box.py"), "new", "Locked", str(src)], capture_output=True, text=True, env=env, timeout=300)
        kit = next(d for d in w.content.iterdir() if d.name.startswith("Locked_"))
        into = kit / "Photos"
        case("all three come in, the locked one and the ones after it", r.returncode == 0 and sorted(p.name for p in into.iterdir()) == ["L_0.jpg", "L_1.jpg", "L_2.jpg"],
             (r.returncode, r.stdout[-300:], sorted(os.listdir(into))))
        case("... each the same bytes, the copy with its time and not locked", [(into / f"L_{i}.jpg").read_bytes() if (into / f"L_{i}.jpg").exists() else None for i in range(3)] == before
             and not TC.locked_mark(into / "L_0.jpg") and int((into / "L_0.jpg").stat().st_mtime) == 1700000000)
        case("... the original is still locked, and unchanged", TC.locked_mark(photos[0]) and photos[0].read_bytes() == before[0])
        # a locked half-copy an earlier version left behind
        dst = into / "again.jpg"
        part = into / "again.jpg.studio-partial"
        part.write_bytes(b"half")
        lock(part)
        got = NB._copy_in(photos[1], dst, kit / ".kit" / "copies-set-aside") if hasattr(NB, "_copy_in") else None
        case("a locked half-copy left by an earlier try is no wall", bool(got) and dst.read_bytes() == before[1] and not os.path.lexists(part))
        # the copy can't get its name at all: nothing locked is left behind
        import posts
        real = posts.into_place

        def no(*_a):
            raise PermissionError(1, "Operation not permitted")
        posts.into_place = no
        try:
            NB._copy_in(photos[0], into / "never.jpg", None) if hasattr(NB, "_copy_in") else None
            said = False
        except OSError:
            said = True
        finally:
            posts.into_place = real
        case("a copy that can't get its name leaves no half-copy, and the stop is passed on", said and not [n for n in os.listdir(into) if n.startswith("never")], os.listdir(into))
    finally:
        for p in list(photos) + [x for x in w.content.rglob("*.studio-partial")]:
            if p.exists():
                lock(p, False)


class Page:
    """Just enough of a request for handle_post (no port is opened)."""
    def __init__(self, body):
        import io
        raw_body = json.dumps(body).encode("utf-8")
        self.headers = {"Content-Length": str(len(raw_body)), "Content-Type": "application/json", "Host": "127.0.0.1"}
        self.rfile = io.BytesIO(raw_body)


def press(NB, path, body):
    """The page server's answer to a press."""
    import arrange
    said = []
    keep = arrange.guard, NB._cross_site, NB._send
    arrange.guard, NB._cross_site = (lambda *a, **k: None), (lambda h: False)
    NB._send = lambda h, obj, code=200: said.append((code, obj))
    try:
        NB.handle_post(Page(body), path, "")
    finally:
        arrange.guard, NB._cross_site, NB._send = keep
    return said[0] if said else None


def check_t22(w, KP, NB):
    group("T22: the computer's own disk is full")
    import this_computer as TC
    trays = lambda: sorted(os.listdir(w.studio / "box")) if (w.studio / "box").is_dir() else []
    src = w.work / "pics" / "Full"
    jpg(src / "F_1.jpg", "full")
    code, out = press(NB, "/box-open", {"mode": "kit"})
    case("with room, the box opens as before", code == 200 and out["ok"] is True and out["tray"] in trays(), out)
    tid = out["tray"]
    with NB._TRAY:
        t = NB.tray_load(tid)
        NB.add_paths(t, [src / "F_1.jpg"])
        NB.tray_save(t)
    had, kits = trays(), sorted(os.listdir(w.content))
    os.environ["STUDIO_OWN_DISK_FREE_FOR_TESTS"] = "1000"
    w.env["STUDIO_OWN_DISK_FREE_FOR_TESTS"] = "1000"
    started = []
    real, NB._start_job = NB._start_job, started.append
    try:
        code, out = press(NB, "/box-open", {"mode": "kit"})
        case("full: the box says so and makes no tray", out == {"ok": False, "words": TC.OWN_DISK_FULL} and trays() == had, out)
        code, out = press(NB, "/box-make", {"tray": tid, "ticked": [i["id"] for i in t["items"]], "name": "Full"})
        case("... full by the time Make is pressed: said, nothing started", out == {"ok": False, "words": TC.OWN_DISK_FULL} and not started, out)
        c, o = w.cmd("new_kit_box.py", "new", "Full", src)
        case("... the chat's way: the same line, nothing made", c == 1 and TC.OWN_DISK_FULL in o and "Traceback" not in o and trays() == had
             and sorted(os.listdir(w.content)) == kits, (c, o[-300:]))
        try:
            t2 = NB.tray_new("single")
            ok = t2["id"] in trays()
            NB._clear_tray(NB.tray_dir(t2["id"]))
        except NB.Trouble as e:
            ok = str(e)
        case("... Your library's own way to a tray never meets a stop it has no line for (it works at this room, as before)", ok is True, ok)
    finally:
        os.environ.pop("STUDIO_OWN_DISK_FREE_FOR_TESTS", None)
        w.env.pop("STUDIO_OWN_DISK_FREE_FOR_TESTS", None)
        NB._start_job = real


def check_t16(w, KP, NB):
    group("T16: the settings are gone, and a plugged-in drive holds an Assistant folder from before")
    import studio_file as SF
    big, new_home, own = w.work / "BIG", w.work / "lost-home", w.work / "MyDrive"
    (big / "The Assistant" / "Your Content").mkdir(parents=True)
    (big / "The Assistant" / ".studio").mkdir()
    own.mkdir()
    new_home.mkdir()
    src = w.work / "pics" / "First"
    jpg(src / "A_1.jpg", "first")
    row = lambda p, i: {"path": str(p), "name": p.name, "id": i, "total": 10 ** 12, "free": 10 ** 11}
    drives = w.work / "t16-drives.json"
    env = dict(w.env, STUDIO_HOME=str(new_home), STUDIO_DRIVES_FOR_TESTS=str(drives))

    def go(rows, studio):
        drives.write_text(json.dumps(rows), encoding="utf-8")
        for n in os.listdir(new_home):
            if n.startswith("studio"):
                os.unlink(new_home / n)
        if studio is not None:
            (new_home / "studio.json").write_text(studio, encoding="utf-8")
        r = subprocess.run([sys.executable, str(SCRIPTS / "new_kit_box.py"), "new", "First", str(src)], capture_output=True, text=True, env=env, timeout=300)
        return r.returncode, r.stdout + r.stderr
    settings = json.dumps({"drives": {"session": str(own)}})
    c, out = go([row(big, "B"), row(own, "O")], settings)
    page = lambda: json.loads(max((new_home / "box").glob("*/job.json"), key=lambda f: f.stat().st_mtime_ns).read_text(encoding="utf-8"))
    chat = lambda out: "STOP: There is already an Assistant folder on BIG" in out and "adopt" in out and "--another" in out
    case("a page is told the plain line, with no folder in it; the chat gets its own, with the two ways on (new_shoot's own answer)",
         page()["state"] == "stopped" and page()["words"] == SF.FOUND_WORDS and str(w.work) not in page()["words"] and chat(out), (page(), out[-300:]))
    case("it makes nothing", c == 1 and os.listdir(own) == [] and os.listdir(big / "The Assistant" / "Your Content") == [], (c, out[-300:]))
    if sys.platform == "darwin":
        pics = w.work / "home" / "Pictures"
        pics.mkdir(exist_ok=True)
        c, out = go([row(big, "B")], None)
        case("the settings are gone altogether: nothing is made in Pictures either", c == 1 and chat(out) and page()["words"] == SF.FOUND_WORDS and os.listdir(pics) == [], (c, out[-300:]))
    if getattr(SF, "cant_read", None):
        c, out = go([row(own, "O")], "{ not json")
        case("settings that can't be read are never a first-timer's: it stops, nothing made", c == 1 and SF.CANT_READ in out and os.listdir(own) == [], (c, out[-300:]))
    c, out = go([row(big, "B")], json.dumps({"drives": {"session": str(big)}}))
    case("the folder that is there is the very one it would use: used, as before", c == 0 and len(os.listdir(big / "The Assistant" / "Your Content")) == 1
         and [n for n in os.listdir(big) if "Assistant" in n] == ["The Assistant"], (c, out[-300:]))
    c, out = go([row(own, "O")], settings)
    case("a brand-new photographer, nothing on any drive: made as before", c == 0 and len(os.listdir(own / "The Assistant" / "Your Content")) == 1, (c, out[-300:]))


def check_t19(w, KP, NB):
    group("T19: the box's own log is damaged")
    f = w.asst / ".studio" / NB.LOG_NAME
    prev = f.with_name(NB.LOG_PREV)
    aside = lambda: sorted(n for n in os.listdir(f.parent) if n.startswith("box-adds.damaged-"))
    kit, _src, _a = w.kit("Logged", photos=2, more=1)
    good, was = f.read_bytes(), prev.read_bytes()
    case("the log's own bytes are what they always were", good == json.dumps(json.loads(good.decode("utf-8")), indent=1, ensure_ascii=False).replace("\n", os.linesep).encode("utf-8"))

    # agrees: every post kit on the drive is in the version before
    f.write_bytes(good[:len(good) // 2])
    c, out = w.cmd("new_kit_box.py", "finish")
    now = json.loads(f.read_text(encoding="utf-8"))
    case("damaged, and the version before agrees with the drive: carried on from, and said", c == 0 and "agrees with the post kits" in out
         and {r["id"] for r in now["runs"]} == {r["id"] for r in json.loads(was.decode("utf-8"))["runs"]}, (c, out[-300:]))
    case("... the damaged one is kept", len(aside()) == 1 and (f.parent / aside()[0]).read_bytes() == good[:len(good) // 2], aside())

    # does not agree: the write that was lost held the plan of a kit that is half made
    src = w.work / "pics" / "Halfmade"
    for i in range(4):
        jpg(src / f"H_{i}.jpg", f"half-{i}")
    before = f.read_bytes()
    code, tray = dead_box(w, "Halfmade", 2, src)
    half = next(d for d in w.content.iterdir() if d.name.startswith("Halfmade_"))
    f.write_bytes(b"\0" * 300)
    prev.write_bytes(before)
    seen, held = (f.read_bytes(), prev.read_bytes()), tree(w.content)
    other = w.work / "pics" / "Another"
    jpg(other / "O_1.jpg", "other")
    c, out = w.cmd("new_kit_box.py", "new", "Another", other)
    line = NB.OUR_WORDS.get("log_damaged", "?")
    case("the version before lacks a kit that is on the drive: it stops in plain words", code == 9 and c == 1 and line in out and "Traceback" not in out, (c, out[-300:]))
    case("... nothing is written, the kits as they were", (f.read_bytes(), prev.read_bytes()) == seen and tree(w.content) == held)
    c, out = w.cmd("new_kit_box.py", "finish")
    case("... and `finish` says so too, never 'Nothing was cut off.'", c == 1 and line in out and "Nothing was cut off" not in out, (c, out[-200:]))
    c, out = w.cmd("new_kit_box.py", "mend")
    case("`mend` carries on, and names the kit that was being made", c == 0 and half.name in out and len(aside()) == 2, (c, out[-300:]))
    case("... that kit's photos are as they were, and its card no longer says it is being made", len(list((half / "Photos").glob("*.jpg"))) == 2
         and not json.loads((half / ".kit" / "kit.json").read_text(encoding="utf-8")).get("making"))
    mended = f.read_bytes()
    c, out = w.cmd("new_kit_box.py", "mend")
    case("... twice changes nothing", c == 0 and f.read_bytes() == mended and NB.OUR_WORDS.get("mend_fine", "?") in out, out[-200:])
    c, out = w.cmd("new_kit_box.py", "job", tray.name)
    case("... the button again in that box finishes the kit: all four in, none twice", c == 0 and sorted(p.name for p in (half / "Photos").glob("*.jpg")) == [f"H_{i}.jpg" for i in range(4)], (c, out[-300:]))
    c, out = w.cmd("new_kit_box.py", "new", "Another", other)
    case("... and another post kit is made as before", c == 0, (c, out[-300:]))

    # no version before at all
    f.write_bytes(b"{")
    prev.unlink()
    c, out = w.cmd("new_kit_box.py", "add", kit.name, jpg(other / "O_2.jpg", "other2"))
    case("damaged with no version before is never taken for an empty log", c == 1 and line in out, (c, out[-200:]))
    c, out = w.cmd("new_kit_box.py", "mend")
    c2, out2 = w.cmd("new_kit_box.py", "add", kit.name, other / "O_2.jpg")
    w.fresh()
    case("... `mend`, and adding works again under the kit's own numbers", c == 0 and c2 == 0 and [n for n, _x in numbers(kit)] == [1, 2, 3, 4], (out[-200:], out2[-200:]))


# ---------------------------------------------------------------- the connections to the other lanes (joined code only)

def check_t48(w, KP, NB):
    group("T48 (kits): Your Content renamed by hand, with a box run cut off")
    import posts
    own = World(w.work / "gone")
    try:
        own.kit("First", photos=2, more=0)
        src = own.work / "pics" / "Half"
        for i in range(3):
            jpg(src / f"H_{i}.jpg", f"half-{i}")
        code, _tray = dead_box(own, "Half", 1, src)
        jpg(own.work / "pics" / "Next" / "N_1.jpg", "next")
        log = own.asst / ".studio" / NB.LOG_NAME
        kits = sorted(os.listdir(own.content))
        case("the start: two post kits, one cut off part way", code == 9 and len(kits) == 2, (code, kits))
        mine = own.asst / "My stuff"
        os.rename(own.content, mine)
        line, was = posts.content_gone(own.asst), log.read_bytes()
        case("the kits lane knows the folder is gone", bool(line) and "Your Content" in line, line)
        for args in (("finish",), ("new", "Next", own.work / "pics" / "Next"), ("single", "photos", own.work / "pics" / "Next" / "N_1.jpg")):
            c, out = own.cmd("new_kit_box.py", *args)
            case(f"`{args[0]}` stops with that line; no empty Your Content and no second post kit is made", c == 1 and line in out
                 and not own.content.exists() and sorted(os.listdir(mine)) == kits, (c, out[-300:], sorted(os.listdir(own.asst))))
        case("... and the cut-off run stays in the log, as it was, to be finished", log.read_bytes() == was)
        log.write_bytes(was[: len(was) // 2])
        for args in (("finish",), ("mend",)):
            c, out = own.cmd("new_kit_box.py", *args)
            case(f"a damaged log and no folder to ask: `{args[0]}` stops with the same line, and puts nothing back on a guess",
                 c == 1 and line in out and log.read_bytes() == was[: len(was) // 2] and not own.content.exists(), (c, out[-300:]))
        log.write_bytes(was)
        os.rename(mine, own.content)
        c, out = own.cmd("new_kit_box.py", "finish")
        half = next(d for d in own.content.iterdir() if d.name.startswith("Half_"))
        case("the folder given its name back: the run is finished, all three in the kit it was for", c == 0 and "Finished 1 run" in out
             and sorted(os.listdir(own.content)) == kits and len(list((half / "Photos").glob("*.jpg"))) == 3, (c, out[-300:], sorted(os.listdir(own.content))))
    finally:
        back_to(w)


def back_to(w):
    """A world of its own set the environment: this test's own world again."""
    for k in ("STUDIO_HOME", "STUDIO_DRIVES_FOR_TESTS", "HOME", "STUDIO_CLOUD_FOR_TESTS"):
        os.environ[k] = w.env[k]


def run_in(w, code, **more):
    """Real code of the joined plugin in a program of its own: what it printed last, read as JSON."""
    r = subprocess.run([sys.executable, "-c", "import sys, json, os\nfrom pathlib import Path\nsys.path.insert(0, %r)\n%s" % (str(SCRIPTS), code)],
                       capture_output=True, text=True, env=dict(w.env, **more), timeout=300)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return {"error": (r.stdout + r.stderr)[-900:]}


def check_n26(w, KP, NB):
    group("N26 (library): the Single posts kit's record can't be read right now")
    import single_posts as SP
    if sys.platform == "win32" or not hasattr(os, "geteuid") or os.geteuid() == 0:
        print("SKIP  a file nobody can open can't be made here", flush=True)
        return
    photo = jpg(w.work / "pics" / "single" / "S_1.jpg", "single-1")
    c, out = w.cmd("new_kit_box.py", "single", "photos", photo)
    kit = next((d for d in w.content.iterdir() if d.name.startswith("Single posts")), None)
    case("ordinary day: a single post is made", c == 0 and kit is not None, (c, out[-300:]))
    if kit is None:
        return
    f = kit / ".kit" / "kit.json"
    was, photos = f.read_bytes(), sorted(os.listdir(kit / "Photos"))
    os.chmod(f, 0)
    try:
        other = jpg(w.work / "pics" / "single" / "S_2.jpg", "single-2")
        c, out = w.cmd("new_kit_box.py", "single", "photos", other)
        last = json.loads(max((w.studio / "box").glob("*/job.json"), key=lambda p: p.stat().st_mtime_ns).read_text(encoding="utf-8"))
        line = SP.OUR_WORDS["kit_unread"]
        case("the chat and the page say the library lane's own line, not a general one", c == 1 and line in out and last["words"] == line, (c, out[-300:], last))
        case("... no second Single posts folder, and nothing copied into the first", sorted(d.name for d in w.content.iterdir() if d.name.startswith("Single")) == [kit.name]
             and sorted(os.listdir(kit / "Photos")) == photos)
    finally:
        os.chmod(f, 0o644)
    case("... its record untouched", f.read_bytes() == was)
    c, out = w.cmd("new_kit_box.py", "single", "photos", other)
    case("readable again: the same press makes it", c == 0 and "Single post:" in out, (c, out[-300:]))


def check_d1(w, KP, NB):
    group("D1, D13 (kits): what a chosen folder holds that can't be reached is said")
    src = w.work / "pics" / "Mixed"
    for i in range(2):
        jpg(src / f"M_{i}.jpg", f"mixed-{i}")
    jpg(src / "Shut" / "X_1.jpg", "shut")
    (src / "notes.txt").write_text("x", encoding="utf-8")

    def choose(folder):
        """The page's own press: a tray, then Choose a folder answered by the pretend window."""
        t = NB.tray_new("kit")
        got, real = [], NB._send
        os.environ["STUDIO_PICK_FOLDER_FOR_TESTS"] = str(folder)
        NB._send = lambda _h, out, code=200, *a: got.append(out)
        import arrange
        guard = arrange.guard
        arrange.guard = lambda *a, **k: None            # (the guard has checks of its own; no port is opened here)
        try:
            NB.handle_post(Page({"tray": t["id"], "what": "folder"}), "/box-choose", {})
        finally:
            NB._send, arrange.guard = real, guard
            os.environ.pop("STUDIO_PICK_FOLDER_FOR_TESTS", None)
            NB._clear_tray(NB.tray_dir(t["id"]))
        return got[0]
    d = choose(src)
    left = NB.OUR_WORDS["left_folder"].format(n=1, they="it is", names="notes.txt")
    case("ordinary day: three photos, and the note is what it always was", d["ok"] and len(d["items"]) == 3 and d["note"] == left, (d.get("note"), len(d.get("items") or [])))
    only = w.work / "pics" / "Cloudy"
    only.mkdir()
    (only / ".C_1.jpg.icloud").write_bytes(b"stand-in")
    (only / ".notes.txt.icloud").write_bytes(b"stand-in")
    d = choose(only)
    case("a folder whose only photo is in iCloud: that is said, never 'nothing in there'", d["ok"] is False and "iCloud" in d["words"] and "C_1.jpg" in d["words"]
         and "notes" not in d["words"] and "/" not in d["words"], d)
    (src / ".M_9.jpg.icloud").write_bytes(b"stand-in")
    d = choose(src)
    case("... and beside photos that are here, it is said first and they come in", d["ok"] and len(d["items"]) == 3 and "M_9.jpg" in d["note"] and d["note"].endswith(left), d.get("note"))
    if sys.platform == "win32" or not hasattr(os, "geteuid") or os.geteuid() == 0:
        print("SKIP  a folder nobody can open can't be made here", flush=True)
        return
    os.chmod(src / "Shut", 0)
    try:
        d = choose(src)
        case("a folder in there that can't be opened is said by name, with no path", d["ok"] and len(d["items"]) == 2 and "couldn't be opened" in d["note"] and "Shut" in d["note"]
             and "/" not in d["note"], d.get("note"))
        c, out = w.cmd("new_kit_box.py", "new", "Half shut", src)
        case("... in the chat too, and the kit is made of what is there", c == 0 and "couldn't be opened" in out and "Shut" in out, (c, out[-400:]))
        kit = next(x for x in w.content.iterdir() if x.name.startswith("Half shut_"))
        away = w.work / "pics" / "Moved"
        (away / "Locked room").mkdir(parents=True)
        os.rename(src / "M_0.jpg", away / "M_0.jpg")
        os.rename(src / "M_1.jpg", away / "Locked room" / "M_1.jpg")
        os.chmod(away / "Locked room", 0)
        try:
            w.fresh()
            got = KP.find(kit, away)
            case("Find my photos: one found, and it says it could not look inside that folder", "Locked room" in got["words"] and "couldn't be opened" in got["words"]
                 and "/" not in got["words"] and KP.status(kit)["state"] != "ok", got)
        finally:
            os.chmod(away / "Locked room", 0o755)
        w.fresh()
        got = KP.find(kit, away)
        case("... opened again, the press finds the rest and says nothing of it", "couldn't be opened" not in got["words"] and KP.status(kit)["state"] == "ok", got)
    finally:
        os.chmod(src / "Shut", 0o755)


LIB = r"""
import vault, vault_points as VP, kit_points as KP, library_page as L, single_posts as SP, new_kit_box as B, this_computer as TC
v, _made = vault.ensure(); vault.relist(v, quick=True)
rows = lambda: {Path(r["file"]).name: r["n"] for r in vault._json(v / ".kit" / "sheet.json")["photos"]}
def out(x): print(json.dumps(x))
"""


def check_lib(w, KP, NB):
    group("LIB (library): Your library's photos on their way into a single post")
    kit, src, _ = w.kit("Shelf", photos=3, more=0)
    kit2, src2, _ = w.kit("Shelf two", photos=1, more=0)
    assert kit2 and src2
    got = run_in(w, LIB + "out(rows())")
    names = {f"IMG_{i:04d}.jpg" for i in (1, 2, 3)}
    if not names <= set(got):
        case("the library lists the pointing kit's photos", False, got)
        return
    case("the library lists the pointing kit's photos", True)
    # N23: other bytes, the same size and time, in a photo the library itself points at
    lone = jpg(w.work / "pics" / "lone" / "Lone.jpg", "lone-a")
    r = run_in(w, LIB + f"VP_ = vault.point([Path({str(lone)!r})], v); vault.relist(v, quick=True); out(rows())")
    if "Lone.jpg" in r:
        st, raw = lone.stat(), lone.read_bytes()
        lone.write_bytes(raw[:-1] + bytes([raw[-1] ^ 1]))
        os.utime(lone, ns=(st.st_atime_ns, st.st_mtime_ns))
        got = run_in(w, LIB + f"""
held = []
look = L.resolve(["p{r['Lone.jpg']}"])
use = L.resolve(["p{r['Lone.jpg']}"], held, use=True)
out({{"look": len(look[0]), "use": len(use[0]), "held": [x["at"]["s"] for x in held]}})""")
        case("a pointed photo with other bytes under the same size and time: a look reads nothing, the use of it is held as changed",
             got.get("look") == 1 and got.get("use") == 0 and got.get("held") == ["changed"], got)
    else:
        case("a lone photo can be pointed at by the library", False, r)
    # T2: a locked photo through + New single post, the box's own job (the half posts.py had to land)
    one = src / "IMG_0001.jpg"
    lock(one)
    try:
        got = run_in(w, LIB + """
os.environ["STUDIO_NO_LINK_FOR_TESTS"] = "1"
B._start_job = lambda tid: None                      # (run here, in this program, rather than detached)
n = rows()
code, a = L.make("photos", [f"p{n['IMG_0002.jpg']}", f"p{n['IMG_0003.jpg']}"])
first = B.run_job(a["tray"]) if a.get("ok") else a
kit = SP.standing_kit()
import vault as V
src = next(r for r in V._json(v / ".kit" / "sheet.json")["photos"] if Path(r["file"]).name == "IMG_0001.jpg")
code, b = L.make("photos", [f"p{src['n']}"])
second = B.run_job(b["tray"]) if b.get("ok") else b
j = B.job(b["tray"]) if b.get("ok") else {}
ph = kit / "Photos"
out({"first": first, "second": second, "job": j.get("state"), "names": sorted(x.name for x in ph.iterdir()), "locked": [x.name for x in ph.iterdir() if TC.locked_mark(x)]})""")
        case("a locked photo and two more go into single posts, the copy not locked and no half-copy left", got.get("first") == 0 and got.get("second") == 0 and got.get("job") == "done"
             and got.get("locked") == [] and not [n for n in got.get("names", []) if "partial" in n], got)
    finally:
        lock(one, False)


def check_shoot(w, KP, NB):
    group("SHOOT (kits): + A new shoot and the box beside each other")
    src = w.work / "pics" / "Copied shoot"
    for i in range(3):
        jpg(src / f"K_{i}.jpg", f"copied-{i}")
    lock(src / "K_0.jpg")
    try:
        c, out = w.cmd("new_shoot.py", "make", src)
        kit = next((d for d in w.content.iterdir() if d.name.startswith("Copied shoot_")), None)
        case("a post kit copied by + A new shoot, one photo locked in the camera", c == 0 and kit is not None and len(list((kit / "Photos").glob("*.jpg"))) == 3, (c, out[-300:]))
        if kit is None:
            return
        more = [jpg(w.work / "pics" / "later" / f"K_{i}.jpg", f"later-{i}") for i in range(2)]
        lock(more[0])
        c, out = w.cmd("new_kit_box.py", "add", kit.name, *more)
        inside = sorted((kit / "Photos").glob("*.jpg"))
        import this_computer as TC
        case("the box adds two more to it, through posts' own copy: five, none written over, no copy locked", c == 0 and len(inside) == 5
             and len({p.read_bytes() for p in inside}) == 5 and not any(TC.locked_mark(p) for p in inside), (c, out[-300:], [p.name for p in inside]))
        c, out = w.cmd("new_shoot.py", "make", src)
        case("... and the same folder picked again goes back to that kit; no second one", c == 0 and kit.name in out
             and len([d for d in w.content.iterdir() if d.name.startswith("Copied shoot_")]) == 1, (c, out[-300:]))
    finally:
        for p in [src / "K_0.jpg", w.work / "pics" / "later" / "K_0.jpg"]:
            if p.exists():
                lock(p, False)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--work")
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    work = Path(a.work) if a.work else Path(tempfile.mkdtemp(prefix="hf-dsp-", dir="/private/tmp" if Path("/private/tmp").is_dir() else None))
    work = work.resolve()
    if Path("/private/tmp").is_dir() and Path("/private/tmp") not in work.parents:
        print("STOP: the work folder must be under /private/tmp.")
        return 2
    if work.exists() and any(work.iterdir()):
        print("STOP: the work folder must be empty.")
        return 2
    work.mkdir(parents=True, exist_ok=True)
    w = World(work)
    sys.path.insert(0, str(SCRIPTS))
    import kit_points as KP
    import new_kit_box as NB
    only = {x.strip().upper() for x in a.only.split(",") if x.strip()}
    for name, fn in (("T43", check_t43), ("T44", check_t44), ("N24", check_n24), ("N23", check_n23),
                     ("T51", check_t51), ("N22", check_n22), ("N25", check_n25), ("T11", check_t11),
                     ("T2", check_t2), ("T22", check_t22), ("T16", check_t16), ("T19", check_t19),
                     ("T48", check_t48), ("N26", check_n26), ("D1", check_d1), ("LIB", check_lib), ("SHOOT", check_shoot)):
        if only and name not in only:
            continue
        try:
            fn(w, KP, NB)
        except Exception as e:  # noqa: BLE001  (a group that can't even run is a failure, said as one)
            import traceback
            case(f"{name}: the group ran to its end", False, traceback.format_exc()[-600:] or repr(e))
    if not a.work:
        shutil.rmtree(work, ignore_errors=True)         # the test's own scratch folder
    print(f"\n{COUNT[0] - len(FAILED)} of {COUNT[0]} passed." + (f" FAILED: {len(FAILED)}" if FAILED else ""))
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
