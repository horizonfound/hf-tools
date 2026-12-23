#!/usr/bin/env python3
"""The sort lane of the drive-safety fixes (Dec 23, 2026; docs/drive-safety-fix-plan-2026-12-23.md, "Lane: sort"):
sort.py and settle.py. One group per entry, each with the fault it closes and the ordinary day it must leave alone.

  T24  a settle that was cut off finishes even when something in the shoot folders changed meanwhile
  T25  one "both or neither exist" stop no longer sticks; the settle takes its turn with renames and joins
  T26  a sort that was cut off is finished from its own plan, whatever the naming says today
  T27  with shoot names, a RAW and its JPEG that share one sidecar no longer crash the sort
  T49  the editing queue is told where a backup went when it is put away
  N6   a place that can't be written to is said plainly, never a Python error
  same the ordinary day gives what the scripts gave before the change (needs the earlier scripts: git, or
       DRIVE_SAFETY_OLD_SCRIPTS=<a folder holding them>; skipped without)

Everything is pretend: a scratch STUDIO_HOME per world, a pretend drive that is a temp folder (handed over through
STUDIO_DRIVES_FOR_TESTS, so the drives really plugged in are never looked at), and a backup whose records are
written by hand (no card, no copy, no pictures). No browser, no page server, no port, nothing on the screen. Every
piece of plugin code runs in a small program of its own.

    python3 tests/drive_safety_sort_check.py [--only <group>]

DRIVE_SAFETY_SCRIPTS=<folder> points the test at another copy of the scripts (how each check was seen to fail on
the scripts as they were before the change).
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REL_SCRIPTS = "plugins/the-engine/skills/studio-manager/scripts"
SCRIPTS = Path(os.environ.get("DRIVE_SAFETY_SCRIPTS") or ROOT / REL_SCRIPTS)
BEFORE = "b9248ba"      # the commit the sort lane was cut from: sort.py and settle.py as they were
WINDOWS = os.name == "nt"
GB = 1024 ** 3
FAILED, SKIPPED = [], []
DAY = "2026-06-05 test card"
A_NAMING = {"label": "Smith Family_10-18-26", "folder_pattern": "{shoot}_{date}", "date_format": "%m-%d-%y",
            "file_names": "original", "since": 9, "files_since": 12}
B_NAMING = dict(A_NAMING, label="2026-10-18 Smith Family", folder_pattern="{date} {shoot}", date_format="%Y-%m-%d")


def check(what, ok, detail=""):
    print(("  ok    " if ok else "  FAIL  ") + what + ("" if ok or not detail else f"\n        {str(detail)[-1500:]}"), flush=True)
    if not ok:
        FAILED.append(what)


def skip(what, why):
    SKIPPED.append(what)
    print(f"  SKIP  {what}   [{why}]", flush=True)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def read(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def write(p, obj):
    Path(p).write_text(json.dumps(obj, indent=1), encoding="utf-8")


# ---------------------------------------------------------------- a pretend computer, drive and backup

class World:
    """A scratch home, one pretend drive, and (make_backup) a backup that has been copied and checked but not
    sorted: the card's own folders in a day folder, with the records the sorter reads, written by hand."""

    def __init__(self, work, name, scripts=None):
        self.base = Path(work) / name
        self.scripts = Path(scripts or SCRIPTS)
        self.home, self.folders = self.base / "home", self.base / "folders"
        self.drive = self.base / "drives" / "G PAPA"
        for d in (self.home, self.folders / "Pictures", self.drive):
            d.mkdir(parents=True)
        self.listing = self.base / "drives.json"
        self.list_drive(self.drive)
        self.session = self.drive / DAY
        self.studio = self.session / "_studio"
        self.records = self.drive / ".studio" / DAY

    def list_drive(self, path):
        write(self.listing, [{"path": str(path), "name": Path(path).name, "shown": Path(path).name, "total": 4000 * GB,
                              "free": 2000 * GB, "system": False, "removable": False, "id": None}])

    def env(self, **more):
        e = dict(os.environ)
        for k in list(e):
            if k.startswith("STUDIO_") or k in ("DRIVE_SAFETY_SCRIPTS",):
                e.pop(k)
        e.update({"STUDIO_HOME": str(self.home), "STUDIO_DRIVES_FOR_TESTS": str(self.listing),
                  "STUDIO_FOLDERS_FOR_TESTS": str(self.folders), "STUDIO_NO_WINDOWS_FOR_TESTS": "1",
                  "STUDIO_IDEAS_POPUP_FOR_TESTS": "off", "STUDIO_SAMPLES_FOR_TESTS": "none",
                  "STUDIO_RENAME_WAIT_FOR_TESTS": "20", "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1",
                  "PYTHONIOENCODING": "utf-8"})
        e.update({k: str(v) for k, v in more.items()})
        return e

    def naming(self, naming):
        write(self.home / "studio.json", {"session": str(self.drive), "naming": naming})
        prev = self.home / "studio.prev.json"       # a Studio File swapped by hand has no version before to fall back on
        if prev.exists():
            prev.unlink()

    def make_backup(self, shoots=(("Beach", 4),), kinds=(".JPG",), sidecar=False):
        d = self.session / "DCIM" / "100CANON"
        d.mkdir(parents=True)
        self.studio.mkdir()
        files, photos, groups, rows = {}, [], [], []
        n = 0

        def put(rel, data):
            (self.session / rel).write_bytes(data)
            files[rel] = {"size": len(data), "sha256": hashlib.sha256(data).hexdigest(), "dest": {"ok": True}}

        for gi, (shoot, count) in enumerate(shoots, 1):
            start = datetime(2026, 6, 4, 9, 0, 0) + timedelta(hours=5 * (gi - 1))
            mine = []
            for i in range(count):
                n += 1
                when = (start + timedelta(seconds=45 * i)).isoformat()
                for k in kinds:
                    rel = f"DCIM/100CANON/IMG_{n:04d}{k}"
                    put(rel, (f"pretend photo {n}{k} ".encode() * 30) + bytes([n]))
                    photos.append({"file": rel, "size": files[rel]["size"], "sha256": files[rel]["sha256"], "taken": when})
                    mine.append(rel)
                if sidecar:
                    put(f"DCIM/100CANON/IMG_{n:04d}.xmp", f"<x:xmpmeta><rating>{n}</rating></x:xmpmeta>\n".encode())
            groups.append({"id": f"g{gi:02d}", "start": start.isoformat(), "count": len(mine), "files": mine})
            rows.append({"id": f"s{gi}", "suggested": shoot, "groups": [f"g{gi:02d}"], "photos": len(mine), "recap": "", "why": "test"})
        (self.session / "MISC").mkdir()
        put("MISC/M01.CTG", b"camera housekeeping")
        write(self.studio / "manifest.json", {"session": DAY, "source": str(self.base / "CARD"), "files": files,
                                              "dest": str(self.drive), "second": None, "problems": [],
                                              "started": "2026-06-05T20:00:00", "finished": "2026-06-05T20:01:00"})
        write(self.studio / "index.json", {"session": DAY, "count": len(photos), "no_date": [], "photos": photos})
        write(self.studio / "groups.json", {"session": DAY, "groups": groups, "undated": []})
        write(self.studio / "shoots.json", {"decided_by": "test", "shoots": rows})
        self.bytes = {Path(rel).name: v["sha256"] for rel, v in files.items()}
        return self

    # ---- running the plugin's scripts

    def run(self, script, *args, env=None, timeout=180):
        r = subprocess.run([sys.executable, str(self.scripts / script), *map(str, args)], env=self.env(**(env or {})),
                           capture_output=True, timeout=timeout)
        return r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace")

    def py(self, code, *args, env=None, timeout=180):
        """A few lines against the scripts, in a program of their own. argv[1] is the scripts folder."""
        pre = "import json, os, sys\nfrom pathlib import Path\nsys.dont_write_bytecode = True\nsys.path.insert(0, sys.argv[1])\n"
        r = subprocess.run([sys.executable, "-c", pre + code, str(self.scripts), *map(str, args)],
                           env=self.env(**(env or {})), capture_output=True, timeout=timeout)
        return r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace")

    def cut(self, script, at, *args, env=None):
        """Run a script and end it on the spot just BEFORE its `at`-th move (this_computer.rename), as a kill or
        the power going would: everything written before that move is on the drive, the move is not."""
        code = ("import runpy, this_computer\nreal, n, AT = this_computer.rename, [0], int(sys.argv[3])\n"
                "def r(a, b, *x, **k):\n    n[0] += 1\n    if n[0] == AT:\n        os._exit(9)\n    return real(a, b, *x, **k)\n"
                "this_computer.rename = r\nscript = str(Path(sys.argv[1]) / sys.argv[2])\nsys.argv = [script] + sys.argv[4:]\n"
                "runpy.run_path(script, run_name='__main__')\n")
        return self.py(code, script, at, *args, env=env)

    def sort(self, **kw):
        return self.run("sort.py", self.session, **kw)

    def settle(self, where=None, **kw):
        return self.run("settle.py", where or self.session, **kw)

    def sorted_backup(self, **kw):
        self.make_backup(**kw)
        code, out = self.sort()
        if code != 0:
            raise SystemExit(f"the test's own backup could not be sorted (exit {code}):\n{out}")
        return self

    # ---- looking

    def tree(self, hidden=False):
        out = []
        for dp, _, names in os.walk(self.drive):
            for n in names:
                rel = (Path(dp) / n).relative_to(self.drive).as_posix()
                if hidden or not any(part in ("_studio", ".studio") for part in Path(rel).parts):
                    out.append(rel)
        return sorted(out)

    def all_bytes_there(self):
        """Every file that came off the card is on the drive, byte for byte, under some name."""
        have = {sha(Path(dp) / n) for dp, _, names in os.walk(self.drive) for n in names}
        return all(h in have for h in self.bytes.values())

    def where_log(self):
        return (self.records if self.records.exists() else self.studio) / "settle-log.json"


def no_traceback(out):
    return "Traceback (most recent call last)" not in out


# ---------------------------------------------------------------- T24

def t24(work):
    print("T24: a settle that was cut off finishes after something in the shoot folders changed", flush=True)
    w = World(work, "t24").sorted_backup(shoots=(("Beach", 5),), kinds=(".CR2",), sidecar=True)
    (w.session / "Beach" / ".DS_Store").write_bytes(b"Bud1 finder view settings v1")     # Finder's own note, there at the plan
    code, out = w.cut("settle.py", 1, w.session)
    log = read(w.studio / "settle-log.json") if (w.studio / "settle-log.json").exists() else {}
    check("the cut-off left the plan on record with nothing moved", code == 9 and log.get("status") == "planned"
          and (w.session / "Beach").is_dir() and not (w.drive / "Beach").exists(), out)
    check("the computer's own notes (.DS_Store) are never on the settle's list of files",
          log.get("ident") and not any(Path(k).name == ".DS_Store" for k in log["ident"]), sorted(log.get("ident", {})))
    # a log written before this change may carry the note: put it on the list, as the earlier code did
    st = os.stat(w.session / "Beach" / ".DS_Store")
    log.setdefault("ident", {})["Beach/.DS_Store"] = [st.st_ino, st.st_size, st.st_mtime_ns]
    write(w.studio / "settle-log.json", log)
    shoot = w.session / "Beach"
    (shoot / "IMG_0002.CR2").unlink()                                                   # a reject, deleted
    (shoot / "IMG_0003.xmp").write_text("<x:xmpmeta><rating>5</rating><by>Lightroom</by></x:xmpmeta>\n", encoding="utf-8")
    same_len = (shoot / "IMG_0004.xmp").read_bytes().replace(b"rating", b"RATING")       # an edit of the same length
    (shoot / "IMG_0004.xmp").write_bytes(same_len)
    was = os.stat(shoot / "IMG_0004.xmp")
    os.utime(shoot / "IMG_0004.xmp", ns=(was.st_atime_ns, was.st_mtime_ns + 5_000_000_000))
    (shoot / ".DS_Store").write_bytes(b"Bud1 finder view settings v2, the icons are bigger now")   # Finder rewrites its note
    twin = shoot / "IMG_0005.CR2"                                                       # the same bytes under a new file number
    keep = os.stat(twin)
    (shoot / "twin.tmp").write_bytes(twin.read_bytes())
    twin.unlink()
    (shoot / "twin.tmp").rename(twin)
    os.utime(twin, ns=(keep.st_atime_ns, keep.st_mtime_ns))
    code, out = w.settle()
    settled = read(w.records / "settled.json") if (w.records / "settled.json").exists() else {}
    check("the settle finishes (exit 0) and the backup is put away", code == 0 and bool(settled) and (w.drive / "Beach").is_dir()
          and not w.session.exists(), out)
    check("the deleted photo is a note, not a problem", settled.get("gone") == ["Beach/IMG_0002.CR2"], settled)
    check("the two sidecars saved again are a note, not a problem",
          sorted(settled.get("saved_again") or []) == ["Beach/IMG_0003.xmp", "Beach/IMG_0004.xmp"], settled)
    check("it says both in plain words", "deleted or moved since the backup" in out and "saved again since the backup" in out
          and no_traceback(out), out)
    done = read(w.records / "settle-log.json") if (w.records / "settle-log.json").exists() else {}
    check("the log keeps the notes, counts only the files it proved, and reads one of them in full",
          done.get("notes") == {"gone": ["Beach/IMG_0002.CR2"], "saved_again": ["Beach/IMG_0003.xmp", "Beach/IMG_0004.xmp"]}
          and done.get("problems") == [] and done.get("checked") == 7 and done.get("checked_by_reading") == 1
          and settled.get("checked") == 7, {k: done.get(k) for k in ("notes", "problems", "checked", "checked_by_reading")})
    code, got = w.py("import settle\nprint('JSON:' + json.dumps(settle.settled_notes(sys.argv[2])))", w.records)
    notes = json.loads(got.split("JSON:", 1)[1]) if "JSON:" in got else {}
    check("settle.settled_notes() hands the report the same notes and their words",
          notes.get("gone") == ["Beach/IMG_0002.CR2"] and len(notes.get("words") or []) == 2, got)
    check("nothing of theirs was touched: the edits are as saved, the rest is byte for byte",
          (w.drive / "Beach" / "IMG_0004.xmp").read_bytes() == same_len and b"Lightroom" in (w.drive / "Beach" / "IMG_0003.xmp").read_bytes()
          and sha(w.drive / "Beach" / "IMG_0001.CR2") == w.bytes["IMG_0001.CR2"] and sha(w.drive / "Beach" / "IMG_0005.CR2") == w.bytes["IMG_0005.CR2"])

    # still a problem: the same size and the same saved-at time, and not the bytes the backup took
    w = World(work, "t24-unexplained").sorted_backup(shoots=(("Beach", 3),))
    w.cut("settle.py", 1, w.session)
    bad = w.session / "Beach" / "IMG_0002.JPG"
    keep = os.stat(bad)
    (w.session / "Beach" / "x.tmp").write_bytes(bad.read_bytes()[:-1] + b"\x7f")
    bad.unlink()
    (w.session / "Beach" / "x.tmp").rename(bad)
    os.utime(bad, ns=(keep.st_atime_ns, keep.st_mtime_ns))
    code, out = w.settle()
    check("stays the same: a file with the same size and time but other bytes is still a problem (exit 1, not settled)",
          code == 1 and "not the same file after the move: Beach/IMG_0002.JPG" in out
          and not (w.records / "settled.json").exists(), out)

    # the ordinary day
    w = World(work, "t24-ordinary").sorted_backup(shoots=(("Beach", 3), ("Palms", 2)), sidecar=True)
    code, out = w.settle()
    settled = read(w.records / "settled.json") if (w.records / "settled.json").exists() else {}
    done = read(w.records / "settle-log.json") if (w.records / "settle-log.json").exists() else {}
    check("stays the same: an ordinary settle says what it said and writes what it wrote",
          code == 0 and sorted(settled) == ["checked", "folders", "session_was", "when"] and settled.get("checked") == 10
          and not any(k in done for k in ("notes", "earlier", "queue_follow", "not_started")) and done.get("status") == "done"
          and "Settled. 2 shoot folders in" in out and "10 files checked, nothing overwritten." in out
          and "since the backup" not in out, out + json.dumps(settled))
    w = World(work, "t24-cut-unchanged").sorted_backup(shoots=(("Beach", 3), ("Palms", 2)))
    w.cut("settle.py", 2, w.session)
    code, out = w.settle()
    done = read(w.records / "settle-log.json") if (w.records / "settle-log.json").exists() else {}
    check("stays the same: a cut-off settle with nothing changed finishes with no note",
          code == 0 and "Finishing a settle that was cut off." in out and "notes" not in done and "earlier" not in done
          and done.get("checked") == 5, out)


# ---------------------------------------------------------------- T25

HOLD = ("import time, this_computer, join_shoots\njoin_shoots.HOME.mkdir(parents=True, exist_ok=True)\n"
        "f = open(join_shoots.LOCK, 'ab')\ngot = this_computer.try_lock(f)\n"
        "Path(sys.argv[2]).write_text('held' if got else 'none' if got is None else 'not', encoding='utf-8')\n"
        "time.sleep(float(sys.argv[3]))\n")


def hold_lock(w, seconds):
    """Another program holds the one rename-and-join lock (as a rename of some other backup would) for `seconds`.
    (the process, what it got: 'held', 'none' when this drive has no locks, 'not')."""
    marker = w.base / f"lock-{time.time_ns()}.txt"
    pre = "import json, os, sys\nfrom pathlib import Path\nsys.dont_write_bytecode = True\nsys.path.insert(0, sys.argv[1])\n"
    p = subprocess.Popen([sys.executable, "-c", pre + HOLD, str(w.scripts), str(marker), str(seconds)], env=w.env(),
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    end = time.time() + 20
    while not marker.exists() and time.time() < end:
        time.sleep(0.02)
    time.sleep(0.05)
    return p, (marker.read_text(encoding="utf-8") if marker.exists() else "not")


def let_go(p):
    if p.poll() is None:
        p.terminate()       # the test's own helper, by its own handle
    p.wait(timeout=20)


def t25(work):
    print("T25: one stop no longer sticks, and the settle takes its turn with renames", flush=True)
    w = World(work, "t25").sorted_backup(shoots=(("Beach", 3), ("Palms", 3)))
    w.cut("settle.py", 1, w.session)
    (w.drive / "Palms").mkdir()
    (w.drive / "Palms" / "their own file.txt").write_text("a folder the photographer made meanwhile", encoding="utf-8")
    code, out = w.settle()
    log = read(w.studio / "settle-log.json")
    check("a folder of theirs in the way stops the settle (exit 1), as before", code == 1 and "both or neither" in out
          and len(log.get("problems") or []) == 1 and (w.drive / "Beach").is_dir() and (w.session / "Palms").is_dir(), out)
    code, out = w.settle()
    log = read(w.studio / "settle-log.json")
    check("stays the same: a problem that still stands is found again on every run and still stops it",
          code == 1 and "both or neither" in out and len(log.get("problems") or []) == 1, out)
    check("what the earlier run said is kept under 'earlier', the same list once", len(log.get("earlier") or []) == 1
          and "both or neither" in json.dumps(log.get("earlier")), log.get("earlier"))
    (w.drive / "Palms").rename(w.drive / "My other Palms")      # the cause is gone
    code, out = w.settle()
    done = read(w.records / "settle-log.json") if (w.records / "settle-log.json").exists() else {}
    check("with the cause gone the next run finishes clean (exit 0, settled)", code == 0 and (w.records / "settled.json").exists()
          and done.get("problems") == [] and done.get("status") == "done" and (w.drive / "Palms" / "IMG_0004.JPG").is_file()
          and (w.drive / "My other Palms" / "their own file.txt").is_file() and "STOP" not in out, out)
    check("and the log still says what the earlier runs met", "both or neither" in json.dumps(done.get("earlier") or []), done.get("earlier"))

    # one try while the drive is in under another name, then the drive is back
    w = World(work, "t25-path").sorted_backup(shoots=(("Beach", 3), ("Palms", 3)))
    w.cut("settle.py", 2, w.session)        # one shoot folder is up, the other is not
    before = (w.studio / "settle-log.json").read_bytes()
    other = w.drive.with_name("G PAPA 1")
    w.drive.rename(other)
    w.list_drive(other)
    code, out = w.settle(other / DAY)
    check("a try with the drive under another name stops in plain words and writes nothing",
          code == 1 and "shows up under a different name today" in out and no_traceback(out) and "both or neither" not in out
          and (other / DAY / "_studio" / "settle-log.json").read_bytes() == before and not w.drive.exists(), out)
    other.rename(w.drive)
    w.list_drive(w.drive)
    code, out = w.settle()
    check("with the drive back the same settle finishes (exit 0)", code == 0 and (w.records / "settled.json").exists()
          and w.all_bytes_there(), out)

    # the lock a rename and a join take
    w = World(work, "t25-lock").sorted_backup(shoots=(("Beach", 3),))
    p, got = hold_lock(w, 60)
    try:
        if got != "held":
            skip("the settle and the rename lock", f"this computer gave the test no lock ({got})")
        else:
            t0 = time.time()
            code, out = w.settle(env={"STUDIO_RENAME_WAIT_FOR_TESTS": "1"})
            check("while a rename or a join holds its lock for the whole wait, the settle says so and ends with exit 3",
                  code == 3 and "A rename or a join is still at work" in out and no_traceback(out), f"exit {code}\n{out}")
            check("nothing was planned and nothing moved", not (w.studio / "settle-log.json").exists() and (w.session / "Beach").is_dir()
                  and not (w.drive / "Beach").exists() and time.time() - t0 < 30, w.tree())
            code, out = w.settle(env={"STUDIO_RENAME_WAIT_FOR_TESTS": "1", "STUDIO_SHOOT_LOCK_HELD": "1"})
            check("a job that holds the lock itself (STUDIO_SHOOT_LOCK_HELD) is not kept waiting by it",
                  code == 0 and (w.records / "settled.json").exists(), out)
    finally:
        let_go(p)
    w = World(work, "t25-wait").sorted_backup(shoots=(("Beach", 3),))
    p, got = hold_lock(w, 2.5)      # a rename of another backup that is done in a couple of seconds
    try:
        if got == "held":
            t0 = time.time()
            code, out = w.settle()
            took = time.time() - t0
            check("a settle that meets a rename of another backup waits its turn and then finishes",
                  code == 0 and (w.records / "settled.json").exists() and took >= 1.0, f"exit {code} after {took:.1f} s\n{out}")
    finally:
        let_go(p)
    w = World(work, "t25-free").sorted_backup(shoots=(("Beach", 3),))
    t0 = time.time()
    code, out = w.settle()
    check("stays the same: with no rename running the settle goes ahead at once", code == 0 and time.time() - t0 < 15
          and "still at work" not in out, out)
    code, out = w.settle()
    check("stays the same: settled twice is 'Already settled' and nothing else", code == 0 and out.startswith("Already settled: the shoots are in ")
          and len(out.strip().splitlines()) == 1, out)
    w = World(work, "t25-dry").sorted_backup(shoots=(("Beach", 3),))
    p, got = hold_lock(w, 30)
    try:
        code, out = w.run("settle.py", w.session, "--dry-run", env={"STUDIO_RENAME_WAIT_FOR_TESTS": "1"})
        check("stays the same: a dry run only looks, and waits for nobody", code == 0 and "Dry run. Nothing moved." in out
              and not (w.studio / "settle-log.json").exists(), out)
    finally:
        let_go(p)


# ---------------------------------------------------------------- T26

def t26(work):
    print("T26: a sort that was cut off is finished from its own plan, whatever the naming says today", flush=True)
    w = World(work, "t26").make_backup(shoots=(("Garcia Family", 5), ("Johnson Wedding", 4)))
    w.naming(A_NAMING)
    marker = w.base / "stopped-once"
    code, out = w.sort(env={"STUDIO_SORT_STOP_FOR_TESTS": f"after-three-moves|{marker}"})
    first = "Garcia Family_06-04-26"
    check("the sort was cut off after three moves", code == 9 and len(list((w.session / first).iterdir())) == 3, out)
    w.naming(B_NAMING)      # the naming is changed before the next run
    code, out = w.sort()
    log = read(w.studio / "sort-log.json")
    check("the next run finishes the sort (exit 0)", code == 0 and bool(log.get("finished")) and not log.get("problems")
          and "missing:" not in out, out)
    check("every photo went where the first plan was putting it, none under today's naming",
          w.tree() == sorted([f"{DAY}/{first}/IMG_{n:04d}.JPG" for n in range(1, 6)]
                             + [f"{DAY}/Johnson Wedding_06-04-26/IMG_{n:04d}.JPG" for n in range(6, 10)]), w.tree())
    check("it says so in one line", "its photos go into the folders that sort was already using" in out, out)
    shoots = {s["id"]: s.get("folder") for s in read(w.studio / "shoots.json")["shoots"]}
    index = read(w.studio / "index.json")["photos"]
    check("the records say where the photos are", shoots == {"s1": first, "s2": "Johnson Wedding_06-04-26"}
          and all(p.get("original") and (w.session / p["file"]).is_file() for p in index) and w.all_bytes_there(), shoots)
    code, out = w.settle()
    check("and the backup can be put away", code == 0 and (w.drive / first / "IMG_0005.JPG").is_file(), out)

    # a log with no plan to read: today's behaviour, and plain words about the naming
    w = World(work, "t26-no-plan").make_backup(shoots=(("Garcia Family", 5),))
    w.naming(A_NAMING)
    w.sort(env={"STUDIO_SORT_STOP_FOR_TESTS": f"after-three-moves|{w.base / 'stopped-once'}"})
    log = read(w.studio / "sort-log.json")
    log["moves"] = []
    write(w.studio / "sort-log.json", log)
    w.naming(B_NAMING)
    before = w.tree()
    code, out = w.sort()
    check("a cut-off sort whose log holds no plan stops as before (exit 2, nothing moved) and says to put the naming back",
          code == 2 and "missing: DCIM/100CANON/IMG_0001.JPG" in out and "put it back the way it was" in out and w.tree() == before, out)
    w.naming(A_NAMING)
    code, out = w.sort()
    check("with the naming put back it finishes", code == 0 and len(list((w.session / "Garcia Family_06-04-26").iterdir())) == 5, out)

    # the ordinary days
    w = World(work, "t26-unchanged").make_backup(shoots=(("Garcia Family", 5), ("Johnson Wedding", 4)))
    w.naming(A_NAMING)
    w.sort(env={"STUDIO_SORT_STOP_FOR_TESTS": f"after-three-moves|{w.base / 'stopped-once'}"})
    code, out = w.sort()
    check("stays the same: a cut-off sort with the naming unchanged finishes, with no new line",
          code == 0 and "already using" not in out and "put it back" not in out
          and len(list((w.session / "Johnson Wedding_06-04-26").iterdir())) == 4, out)
    w = World(work, "t26-nothing-moved").make_backup(shoots=(("Garcia Family", 3),))
    w.naming(A_NAMING)
    code, out = w.cut("sort.py", 1, w.session)      # the plan is written, not one file has moved
    w.naming(B_NAMING)
    code2, out2 = w.sort()
    check("stays the same: a sort cut off before its first move is planned with today's naming",
          code == 9 and code2 == 0 and (w.session / "2026-06-04 Garcia Family" / "IMG_0003.JPG").is_file()
          and "already using" not in out2, out2)
    w = World(work, "t26-fresh").make_backup(shoots=(("Garcia Family", 3),))
    w.naming(B_NAMING)
    code, out = w.sort()
    check("stays the same: a fresh sort uses today's naming and says 'Sorted.'", code == 0 and out.strip().endswith("Sorted. Every move is in _studio/sort-log.json.")
          and (w.session / "2026-06-04 Garcia Family" / "IMG_0001.JPG").is_file(), out)


# ---------------------------------------------------------------- T27

def t27(work):
    print("T27: shoot names, a RAW and its JPEG sharing one sidecar", flush=True)
    shoot_names = dict(A_NAMING, file_names="shoot", file_names_chosen=True)
    w = World(work, "t27").make_backup(shoots=(("Beach", 3),), kinds=(".CR2", ".JPG"), sidecar=True)
    w.naming(shoot_names)
    code, out = w.run("sort.py", w.session, "--dry-run")
    plan = read(w.studio / "sort-plan.json") if (w.studio / "sort-plan.json").exists() else {"moves": []}
    froms = [m["from"] for m in plan["moves"]]
    check("the plan names every file once (the shared sidecar too)", code == 0 and len(froms) == 9 and len(set(froms)) == 9, froms)
    code, out = w.sort()
    folder = w.session / "Beach_06-04-26"
    names = sorted(p.name for p in folder.iterdir()) if folder.is_dir() else []
    check("the sort finishes (exit 0, no Python error)", code == 0 and no_traceback(out) and "Sorted." in out, out)
    check("each sidecar went once, with the first photo of its pair",
          names == ["Beach_0001_IMG_0001.CR2", "Beach_0001_IMG_0001.xmp", "Beach_0002_IMG_0001.JPG",
                    "Beach_0003_IMG_0002.CR2", "Beach_0003_IMG_0002.xmp", "Beach_0004_IMG_0002.JPG",
                    "Beach_0005_IMG_0003.CR2", "Beach_0005_IMG_0003.xmp", "Beach_0006_IMG_0003.JPG"] and w.all_bytes_there(), names)

    # a backup the earlier code left stuck: its plan named the sidecar twice, three files had moved, then the error
    w = World(work, "t27-stuck").make_backup(shoots=(("Beach", 2),), kinds=(".CR2", ".JPG"), sidecar=True)
    w.naming(shoot_names)
    files = read(w.studio / "manifest.json")["files"]
    moves, n = [], 0
    for stem in ("IMG_0001", "IMG_0002"):
        for k in (".CR2", ".JPG"):
            n += 1
            for name in (stem + k, stem + ".xmp"):
                rel = f"DCIM/100CANON/{name}"
                moves.append({"from": rel, "to": f"Beach_06-04-26/Beach_{n:04d}_{name}", "shoot": "s1", "name": "Beach",
                              "sha256": files[rel]["sha256"], "size": files[rel]["size"]})
    write(w.studio / "sort-log.json", {"session": DAY, "started": "2026-06-05T20:02:00", "moves": moves, "done": 0,
                                       "verified": 0, "problems": [], "file_names": "shoot"})
    (w.session / "Beach_06-04-26").mkdir()
    for m in moves[:3]:
        (w.session / m["from"]).rename(w.session / m["to"])
    code, out = w.sort()
    names = sorted(p.name for p in (w.session / "Beach_06-04-26").iterdir())
    check("a sort the earlier code left stuck on a shared sidecar is finished now", code == 0 and len(names) == 6
          and "Beach_0001_IMG_0001.xmp" in names and "Beach_0003_IMG_0002.xmp" in names and w.all_bytes_there(), out)

    # check_plan refuses a source named twice, before the first move
    w = World(work, "t27-twice").make_backup(shoots=(("Beach", 2),))
    code, got = w.py("import sort\nsession = Path(sys.argv[2])\n"
                     "plan = sort.make_plan(session, session / '_studio')\n"
                     "plan['moves'].append(dict(plan['moves'][0], to='Beach/again.JPG'))\n"
                     "print('JSON:' + json.dumps(sort.check_plan(session, plan)))", w.session)
    problems = json.loads(got.split("JSON:", 1)[1]) if "JSON:" in got else []
    check("a plan that names one source twice is refused whole", problems == ["planned twice, so nothing moves: DCIM/100CANON/IMG_0001.JPG"], got)

    # the ordinary days
    w = World(work, "t27-camera").make_backup(shoots=(("Beach", 2),), kinds=(".CR2", ".JPG"), sidecar=True)
    w.naming(A_NAMING)
    code, out = w.sort()
    names = sorted(p.name for p in (w.session / "Beach_06-04-26").iterdir())
    check("stays the same: with camera names the pair and its sidecar keep their names",
          code == 0 and names == ["IMG_0001.CR2", "IMG_0001.JPG", "IMG_0001.xmp", "IMG_0002.CR2", "IMG_0002.JPG", "IMG_0002.xmp"], names)
    w = World(work, "t27-no-pair").make_backup(shoots=(("Beach", 2),), kinds=(".CR2",), sidecar=True)
    w.naming(shoot_names)
    code, out = w.sort()
    names = sorted(p.name for p in (w.session / "Beach_06-04-26").iterdir())
    check("stays the same: shoot names with no shared sidecar",
          code == 0 and names == ["Beach_0001_IMG_0001.CR2", "Beach_0001_IMG_0001.xmp", "Beach_0002_IMG_0002.CR2", "Beach_0002_IMG_0002.xmp"], names)


# ---------------------------------------------------------------- T49

STAND_IN = ("# a stand-in for edit_queue.py and its follow-settle command (the kits lane's): notes how it was asked\n"
            "import json, os, sys\nfrom pathlib import Path\n"
            "here = Path(__file__).resolve().parent\n"
            "with open(here / 'asked.jsonl', 'a', encoding='utf-8') as f:\n    f.write(json.dumps(sys.argv[1:]) + '\\n')\n"
            "print('the queue follows' if not (here / 'fail').exists() else 'STOP: the queue is in use')\n"
            "sys.exit(1 if (here / 'fail').exists() else 0)\n")


def asked_of(tool):
    f = Path(tool) / "asked.jsonl"
    return [json.loads(line) for line in f.read_text(encoding="utf-8").splitlines()] if f.exists() else []


SETTLE_WITH = ("import settle\nsettle.QUEUE_SCRIPT = Path(sys.argv[2])\nsys.argv = ['settle.py', sys.argv[3]]\nsettle.main()\n")


def t49(work):
    print("T49: the editing queue is told where the backup went", flush=True)
    w = World(work, "t49").sorted_backup(shoots=(("Beach", 3),))
    tool = w.base / "tool"
    tool.mkdir()
    (tool / "edit_queue.py").write_text(STAND_IN, encoding="utf-8")
    code, out = w.py(SETTLE_WITH, tool / "edit_queue.py", w.session)
    asked = asked_of(tool)
    check("after the records move, the queue's follow-settle is asked, from the day folder to the records",
          code == 0 and asked == [["follow-settle", "--from", str(w.session), "--to", str(w.records)]], f"{asked}\n{out}")
    done = read(w.records / "settle-log.json")
    check("stays the same: when it answers 0 nothing more is said or written", "queue_follow" not in done
          and "editing queue" not in out and out.strip().splitlines()[-1].startswith("Settled."), out)

    w = World(work, "t49-fails").sorted_backup(shoots=(("Beach", 3),))
    tool = w.base / "tool"
    tool.mkdir()
    (tool / "edit_queue.py").write_text(STAND_IN, encoding="utf-8")
    (tool / "fail").write_text("x", encoding="utf-8")
    code, out = w.py(SETTLE_WITH, tool / "edit_queue.py", w.session)
    done = read(w.records / "settle-log.json") if (w.records / "settle-log.json").exists() else {}
    check("a follow that fails is one plain line and a note to try again; the settle itself is done (exit 0)",
          code == 0 and (w.records / "settled.json").exists() and "I couldn't bring your editing queue up to date" in out
          and (done.get("queue_follow") or {}).get("state") == "retry" and no_traceback(out), out)
    (tool / "fail").unlink()
    code, out = w.py(SETTLE_WITH, tool / "edit_queue.py", w.records)
    asked = asked_of(tool)
    done = read(w.records / "settle-log.json")
    check("the next run of the settle tries again, and clears the note when it works",
          code == 0 and len(asked) == 2 and asked[1] == ["follow-settle", "--from", str(w.session), "--to", str(w.records)]
          and "queue_follow" not in done and "Already settled" in out, f"{asked}\n{out}")
    code, out = w.py(SETTLE_WITH, tool / "edit_queue.py", w.records)
    check("and is not asked a third time once it has worked", len(asked_of(tool)) == 2, out)

    w = World(work, "t49-absent").sorted_backup(shoots=(("Beach", 3),))
    tool = w.base / "tool"
    tool.mkdir()
    (tool / "edit_queue.py").write_text("import sys\nopen(__file__ + '.ran', 'w').close()\nsys.exit(2)\n", encoding="utf-8")
    code, out = w.py(SETTLE_WITH, tool / "edit_queue.py", w.session)
    check("stays the same: a copy of the Assistant whose queue has no such command is not asked at all",
          code == 0 and not (tool / "edit_queue.py.ran").exists() and "editing queue" not in out
          and "queue_follow" not in read(w.records / "settle-log.json"), out)
    w = World(work, "t49-real").sorted_backup(shoots=(("Beach", 3),))
    code, out = w.settle()
    check("stays the same: the settle with the Assistant's own edit_queue.py ends settled (exit 0)", code == 0
          and (w.records / "settled.json").exists() and no_traceback(out), out)


# ---------------------------------------------------------------- N6

def n6(work):
    print("N6: a place that can't be written to", flush=True)
    if WINDOWS:
        return skip("N6", "a folder can't be made read-only this way on a PC")
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        return skip("N6", "root writes anywhere")
    w = World(work, "n6").sorted_backup(shoots=(("Beach", 3), ("Palms", 2)))
    os.chmod(w.drive, 0o555)
    try:
        code, out = w.settle()
    finally:
        os.chmod(w.drive, 0o755)
    log = read(w.studio / "settle-log.json") if (w.studio / "settle-log.json").exists() else {}
    check("the refusal is said in plain words and the shoots are left together (exit 6), never a Python error",
          code == 6 and no_traceback(out) and "Left together, on purpose: I can't write to " in out
          and "right now, so the shoots stay together in their backup folder. Nothing was moved." in out, f"exit {code}\n{out}")
    check("nothing moved, and the log says nothing was started", log.get("status") == "not started" and (w.session / "Beach").is_dir()
          and (w.session / "Palms").is_dir() and sorted(p.name for p in w.drive.iterdir()) == [DAY], log.get("status"))
    code, out = w.settle()
    done = read(w.records / "settle-log.json") if (w.records / "settle-log.json").exists() else {}
    check("once the place can be written to, the same command plans afresh and settles",
          code == 0 and "Moving 2 shoot folders into" in out and "Finishing a settle" not in out and (w.records / "settled.json").exists()
          and (done.get("earlier") or [{}])[-1].get("status") == "not started" and w.all_bytes_there(), out)
    w = World(work, "n6-ordinary").sorted_backup(shoots=(("Beach", 3),))
    code, out = w.settle()
    check("stays the same: a settle into a place that can be written to", code == 0 and "can't write" not in out
          and "earlier" not in read(w.records / "settle-log.json"), out)


# ---------------------------------------------------------------- the ordinary day, against the scripts as they were

TIMES = ("started", "finished", "planned", "when", "built", "noted")


def plain(obj, base):
    """A record with everything that differs from run to run taken out: times, file numbers, the scratch folder."""
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if k in TIMES:
                out[k] = "<time>"
            elif k == "ident":
                out[k] = "<ident>" if isinstance(v, list) else {kk: "<ident>" for kk in v}
            else:
                out[k] = plain(v, base)
        return out
    if isinstance(obj, list):
        return [plain(v, base) for v in obj]
    if isinstance(obj, str):
        return obj.replace(str(base), "<BASE>")
    return obj


def plain_text(out, base):
    return re.sub(r"in \d+ s", "in N s", out.replace(str(base), "<BASE>"))


def earlier_scripts(work):
    """A copy of the scripts with sort.py and settle.py as they were before this lane, or None."""
    given = os.environ.get("DRIVE_SAFETY_OLD_SCRIPTS")
    if given:
        return Path(given) if (Path(given) / "settle.py").is_file() else None
    old = Path(work) / "scripts-before"
    try:
        shutil.copytree(ROOT / REL_SCRIPTS, old, ignore=shutil.ignore_patterns("__pycache__"))
        for name in ("sort.py", "settle.py"):
            r = subprocess.run(["git", "-C", str(ROOT), "show", f"{BEFORE}:{REL_SCRIPTS}/{name}"], capture_output=True, timeout=60)
            if r.returncode != 0 or not r.stdout:
                return None
            (old / name).write_bytes(r.stdout)
    except (OSError, subprocess.SubprocessError):
        return None
    return old


def one_day(work, name, scripts, flow):
    w = World(work, name, scripts=scripts)
    said = flow(w)
    records = w.records if w.records.exists() else w.studio
    recs = {f: plain(read(records / f), w.base) for f in ("sort-log.json", "settle-log.json", "settled.json", "index.json",
                                                           "groups.json", "shoots.json", "manifest.json") if (records / f).exists()}
    return {"said": [(c, plain_text(o, w.base)) for c, o in said], "tree": w.tree(hidden=True), "records": recs}


def same(work):
    print("same: the ordinary day, against sort.py and settle.py as they were", flush=True)
    if os.environ.get("DRIVE_SAFETY_SCRIPTS"):
        return skip("same", "the test is pointed at another copy of the scripts")
    old = earlier_scripts(work)
    if old is None:
        return skip("same", f"the earlier scripts are not to be had here (no git history back to {BEFORE})")
    shoot_names = dict(A_NAMING, file_names="shoot", file_names_chosen=True)

    def camera(w):
        w.make_backup(shoots=(("Garcia Family", 4), ("Johnson Wedding", 3)), kinds=(".CR2", ".JPG"), sidecar=True)
        w.naming(A_NAMING)
        return [w.sort(), w.settle(), w.settle()]

    def shoot(w):
        w.make_backup(shoots=(("The Garcia Family", 4),), kinds=(".CR2",), sidecar=True)
        w.naming(shoot_names)
        return [w.run("sort.py", w.session, "--dry-run"), w.sort(), w.run("settle.py", w.session, "--dry-run"), w.settle()]

    def no_naming(w):
        w.make_backup(shoots=(("Beach", 3), ("Palms", 2)))
        return [w.sort(), w.sort(), w.settle()]

    def cut_sort(w):
        w.make_backup(shoots=(("Garcia Family", 5), ("Johnson Wedding", 4)))
        w.naming(A_NAMING)
        return [w.sort(env={"STUDIO_SORT_STOP_FOR_TESTS": f"after-three-moves|{w.base / 'stopped-once'}"}), w.sort(), w.settle()]

    def cut_settle(w):
        w.make_backup(shoots=(("Beach", 3), ("Palms", 2)))
        return [w.sort(), w.cut("settle.py", 2, w.session), w.settle()]

    def clash(w):
        w.make_backup(shoots=(("Beach", 3),))
        (w.drive / "Beach").mkdir()
        return [w.sort(), w.settle()]

    for label, flow in (("camera names, pairs and sidecars, sorted and put away", camera), ("shoot names, no shared sidecar", shoot),
                        ("no naming on file, sorted twice", no_naming), ("a sort cut off, naming unchanged", cut_sort),
                        ("a settle cut off, nothing changed", cut_settle), ("left together on a name clash (exit 6)", clash)):
        a = one_day(work, f"same-{flow.__name__}-before", old, flow)
        b = one_day(work, f"same-{flow.__name__}-now", SCRIPTS, flow)
        diff = [k for k in ("said", "tree") if a[k] != b[k]] + [f for f in sorted(set(a["records"]) | set(b["records"]))
                                                                if a["records"].get(f) != b["records"].get(f)]
        detail = ""
        if diff:
            k = diff[0]
            detail = f"{k}\n   before: {json.dumps(a.get(k, a['records'].get(k)))[:700]}\n   now:    {json.dumps(b.get(k, b['records'].get(k)))[:700]}"
        check(f"the same words, folders, file names and records as before: {label}", not diff, detail)


GROUPS = {"T24": t24, "T25": t25, "T26": t26, "T27": t27, "T49": t49, "N6": n6, "same": same}


def main():
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    work = Path(tempfile.mkdtemp(prefix="drive-safety-sort-")).resolve()   # as the scripts spell it (a Mac's /var is /private/var)
    try:
        for name, group in GROUPS.items():
            if only and name.lower() != only.lower():
                continue
            group(work)
    finally:
        for dp, dn, _ in os.walk(work):     # a folder a check made read-only must not keep the scratch folder alive
            for d in dn:
                try:
                    os.chmod(Path(dp) / d, 0o755)
                except OSError:
                    pass
        shutil.rmtree(work, ignore_errors=True)
    print()
    if SKIPPED:
        print(f"skipped: {len(SKIPPED)}")
    if FAILED:
        print(f"FAILED: {len(FAILED)}")
        for f in FAILED:
            print("  - " + f)
        sys.exit(1)
    print("drive_safety_sort_check: all passed")


if __name__ == "__main__":
    main()
