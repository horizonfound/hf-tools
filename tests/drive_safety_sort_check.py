#!/usr/bin/env python3
"""The sort lane of the drive-safety fixes (Dec 23, 2026; docs/drive-safety-fix-plan-2026-12-23.md, "Lane: sort"):
sort.py and settle.py. One group per entry, each with the fault it closes and the ordinary day it must leave alone.

  T24  a settle that was cut off finishes even when something in the shoot folders changed meanwhile
  T25  one "both or neither exist" stop no longer sticks; the settle takes its turn with renames and joins
  T26  a sort that was cut off is finished from its own plan, whatever the naming says today
  T27  with shoot names, a RAW and its JPEG that share one sidecar no longer crash the sort
  T49  the editing queue is told where a backup went when it is put away
  N6   a place that can't be written to is said plainly, never a Python error
 and the halves of other lanes' entries that live in these two files (batch 2):
  T19  the sort's and the settle's own records are saved whole; one that can't be read is never taken for an
       empty one, and never ends in a Python error
  T20  settings that can't be read stop the sort and the settle; they are never "no naming on file"
  T21  a list of memory cards that can't be read is never saved over as an empty one
  D12  the settle's gate tells a rename that is half done from one that finished with a note
  T2   a copy that carries the camera's lock is unlocked (the copy only) and sorted
  T3   a photo or a clip of a kind the Assistant can't show is not called "not a photo"
  T15  a name the drive spells another way than the card did still finds its fingerprint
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
import stat
import subprocess
import sys
import tempfile
import time
import unicodedata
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


if hasattr(sys.stdout, "reconfigure"):      # a PC's own code page has no letter for some names a failure would print
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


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

    def make_backup(self, shoots=(("Beach", 4),), kinds=(".JPG",), sidecar=False, folder="DCIM/100CANON"):
        d = self.session / folder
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
                    rel = f"{folder}/IMG_{n:04d}{k}"
                    put(rel, (f"pretend photo {n}{k} ".encode() * 30) + bytes([n]))
                    photos.append({"file": rel, "size": files[rel]["size"], "sha256": files[rel]["sha256"], "taken": when})
                    mine.append(rel)
                if sidecar:
                    put(f"{folder}/IMG_{n:04d}.xmp", f"<x:xmpmeta><rating>{n}</rating></x:xmpmeta>\n".encode())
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

    def run_with(self, before, script, *args, env=None):
        """Run a script after a few lines of the test's own (`before`: something stood in for, for this run only)."""
        code = (before + "\nimport runpy\nscript = str(Path(sys.argv[1]) / sys.argv[2])\nsys.argv = [script] + sys.argv[3:]\n"
                "runpy.run_path(script, run_name='__main__')\n")
        return self.py(code, script, *args, env=env)

    def cut_save(self, script, name, at, *args, env=None):
        """Run a script and end it on the spot in the instant its `at`-th save of the record called `name` would be
        put in place (the swap a whole save ends with): the new bytes are under a scratch name, the real file is
        still what it was. A script that writes the record straight over itself never gets here."""
        return self.run_with("import this_computer\nreal, n = this_computer.replace, [0]\n"
                             f"def r(a, b, *x, **k):\n    if Path(str(b)).name == {name!r}:\n        n[0] += 1\n"
                             f"        if n[0] == {int(at)}:\n            os._exit(9)\n    return real(a, b, *x, **k)\n"
                             "this_computer.replace = r\n", script, *args, env=env)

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

    # damage is never called an edit: the same pulled cable that cuts a settle off leaves files empty or cut short
    jpeg = b"\xff\xd8\xff\xe1" + b"picture " * 40 + b"\xff\xd9"
    for label, kind, bad, edit in (("an empty RAW", ".CR2", b"", False), ("a RAW cut short", ".CR2", b"pretend photo 2.CR2", False),
                                   ("a clip with other bytes", ".MP4", b"x" * 900, False), ("an empty JPEG", ".JPG", b"", False),
                                   ("a JPEG cut short", ".JPG", jpeg[:200], False), ("a JPEG whose end is nothing", ".JPG", jpeg[:200] + bytes(8192), False),
                                   ("an empty sidecar", ".xmp", b"", False), ("a sidecar cut short", ".xmp", b"<x:xmpmeta><rating", False),
                                   ("a JPEG saved again whole", ".JPG", jpeg, True)):
        w = World(work, "t24-" + re.sub(r"[^a-z]+", "-", label.lower())).sorted_backup(
            shoots=(("Beach", 3),), kinds=(".CR2",) if kind == ".xmp" else (kind,), sidecar=kind == ".xmp")
        w.cut("settle.py", 1, w.session)
        f = w.session / "Beach" / f"IMG_0002{kind}"
        f.write_bytes(bad)
        later = os.stat(w.session / "Beach" / f"IMG_0001{kind}").st_mtime_ns + 5_000_000_000
        os.utime(f, ns=(later, later))
        code, out = w.settle()
        code2, got = w.py("import settle\nprint('JSON:' + json.dumps(settle.settled_notes(sys.argv[2])))", w.records)
        notes = json.loads(got.split("JSON:", 1)[1]) if "JSON:" in got else {}
        if edit:
            check(f"{label} is a note, and the backup is put away", code == 0 and notes.get("saved_again") == [f"Beach/IMG_0002{kind}"]
                  and not notes.get("damaged"), out + got)
        else:
            again = w.settle()[0]
            check(f"{label} is a problem on every run (exit 1), the card is to be kept, and the report is told",
                  code == 1 and again == 1 and not (w.records / "settled.json").exists() and "Keep the card as it is" in out
                  and "saved again" not in out and notes.get("damaged") == [f"Beach/IMG_0002{kind}"], out + got)

    # a shoot renamed or joined between the cut-off and the next run is followed, never called deleted
    records_up = "os.rmdir = lambda *a, **k: os._exit(9)\n"
    for label, how, args in (("renamed", "rename_shoot.py", ("--shoot", "s1", "--name", "Garcia")),
                             ("given new file names", "rename_shoot.py", ("--shoot", "s1", "--files", "Garcia")),
                             ("given other capital letters", "rename_shoot.py", ("--shoot", "s1", "--name", "BEACH")),
                             ("joined with another", "join_shoots.py", ("--shoots", "s1", "s2", "--name", "Garcia"))):
        w = World(work, "t24-then-" + label.replace(" ", "-"))
        w.naming(A_NAMING)
        w.sorted_backup(shoots=(("Beach", 3), ("Palms", 2)))
        w.run_with(records_up, "settle.py", w.session)      # the records are in their place, the note is not written
        code, out = w.run(how, w.records, *args)
        code2, out2 = w.settle(w.records)
        note = read(w.records / "settled.json") if (w.records / "settled.json").exists() else {}
        check(f"a shoot {label} after the cut-off: all 5 photos are checked where they are now, none called gone",
              code == 0 and code2 == 0 and note.get("checked") == 5 and "gone" not in note and "no longer in" not in out2
              and all((w.drive / f).is_dir() for f in note.get("folders", ["?"])), out + out2)
    w = World(work, "t25-then-renamed").sorted_backup(shoots=(("Beach", 3), ("Palms", 2)))
    w.cut("settle.py", 2, w.session)                        # Beach is up, Palms still in the day folder
    code, out = w.run("rename_shoot.py", w.session, "--shoot", "s2", "--name", "Smith")
    code2, out2 = w.settle()
    check("a shoot renamed while its folder still waited in the day folder goes up under its new name (before: STOP for good)",
          code == 0 and code2 == 0 and (w.drive / "Smith").is_dir() and not w.session.exists() and w.all_bytes_there()
          and read(w.records / "settled.json").get("checked") == 5, out + out2)
    w = World(work, "t24-rename-cut").sorted_backup(shoots=(("Beach", 3), ("Palms", 2)))
    w.cut("settle.py", 2, w.session)
    w.cut("rename_shoot.py", 2, w.session, "--shoot", "s2", "--files", "Smith")    # one file has its new name, the other has not
    code, out = w.settle()
    check("a rename that was itself cut off is finished first: a plain stop, nothing called gone",
          code == 1 and "was cut off part way" in out and no_traceback(out) and not w.records.exists(), out)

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
    w = World(work, "t25-two").sorted_backup(shoots=(("Beach", 3),))
    p, got = hold_lock(w, 3)        # two settles of one backup, both waiting for the same turn
    try:
        if got == "held":
            both = [subprocess.Popen([sys.executable, str(w.scripts / "settle.py"), str(w.session)], env=w.env(),
                                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT) for _ in range(2)]
            said = [(x.communicate(timeout=120)[0].decode("utf-8", "replace"), x.returncode) for x in both]
            check("two settles of one backup at once: one puts it away, the other says it is put away (both exit 0)",
                  [c for _, c in said] == [0, 0] and sum("Already settled" in t for t, _ in said) == 1, said)
    finally:
        let_go(p)
    w = World(work, "t25-dry-cut").sorted_backup(shoots=(("Beach", 3),))
    w.cut("settle.py", 1, w.session)
    before = w.tree(hidden=True)
    code, out = w.run("settle.py", w.session, "--dry-run")
    check("a dry run on a settle that was cut off moves nothing", code == 0 and "Nothing moved" in out and w.tree(hidden=True) == before, out)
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


    # the real thing, both sides
    w = World(work, "t49-joined").sorted_backup(shoots=(("Beach", 3), ("Palms", 2)))
    code, out = w.run("edit_queue.py", "add", "--night", w.studio, "--shoot", "s1", "--due", "2w")
    row = next(x for x in read(w.home / "queue.json")["shoots"] if x.get("shoot") == "s1")
    check("(the test's own row: put in the queue while the backup was in its day folder)", code == 0
          and row["studio"] == str(w.studio) and row["folder"] == str(w.session / "Beach"), f"{row}\n{out}")
    code, out = w.settle()
    after = next(x for x in read(w.home / "queue.json")["shoots"] if x.get("shoot") == "s1")
    check("joined: after the settle the queue's row points at the records and the shoot's folder where they are now, its date kept",
          code == 0 and after["studio"] == str(w.records) and after["folder"] == str(w.drive / "Beach") and after.get("due") == row.get("due")
          and "editing queue" not in out and "queue_follow" not in read(w.records / "settle-log.json"), f"{after}\n{out}")

    w = World(work, "t49-joined-retry").sorted_backup(shoots=(("Beach", 3),))
    w.run("edit_queue.py", "add", "--night", w.studio, "--shoot", "s1", "--due", "2w")
    good = (w.home / "queue.json").read_bytes()
    prev = w.home / "queue.prev.json"
    aside = prev.read_bytes() if prev.exists() else None
    if aside is not None:
        prev.unlink()
    (w.home / "queue.json").write_bytes(good[:40])       # damaged, with no version before
    code, out = w.settle()
    log = read(w.records / "settle-log.json") if (w.records / "settle-log.json").exists() else {}
    check("joined: a queue that can't be read is one plain line and a note to try again, and it is left as it is",
          code == 0 and "I couldn't bring your editing queue up to date" in out and (log.get("queue_follow") or {}).get("state") == "retry"
          and (w.home / "queue.json").read_bytes() == good[:40] and no_traceback(out), f"exit {code} {log.get('queue_follow')}\n{out}")
    (w.home / "queue.json").write_bytes(good)
    code, out = w.settle(w.records)
    after = read(w.home / "queue.json")["shoots"][0]
    check("joined: once it reads again, the next run of the settle sets the row right and clears the note",
          code == 0 and after["studio"] == str(w.records) and "queue_follow" not in read(w.records / "settle-log.json"), f"{after}\n{out}")
    kits_point(work)


def kits_point(work):
    """A post kit that points at the shoots while they are still in the day folder (kit_points.follow, for real)."""
    w = World(work, "kits").sorted_backup(shoots=(("Beach", 3),))
    home = w.drive / "The Assistant"
    kit = home / "Your Content" / "Beach post"
    (kit / ".kit").mkdir(parents=True)
    write(w.home / "studio.json", {"session": str(w.drive), "naming": A_NAMING, "posts": {"home": str(home)}})
    write(kit / ".kit" / "kit.json", {"name": "Beach post", "points": True})
    code, out = w.py("import kit_points\nprint(kit_points.point(Path(sys.argv[2]), sys.argv[3:]))\n", kit, *sorted((w.session / "Beach").iterdir()))
    rec = kit / ".kit" / "kit-points.json"

    def places():
        return sorted(p["place"] for p in read(rec)["points"].values())
    if code != 0 or not rec.exists() or places() != sorted(str(p) for p in (w.session / "Beach").iterdir()):
        return check("(the test's own kit points at the photos in the day folder)", False, out)
    good = rec.read_bytes()
    prevs = [p for p in (kit / ".kit").glob("kit-points.prev*")]
    for p in prevs:
        p.unlink()
    rec.write_bytes(good[:30])
    code, out = w.settle()
    log = read(w.records / "settle-log.json") if (w.records / "settle-log.json").exists() else {}
    check("joined: a kit whose record can't be read when its shoots go up is said, in one plain line, and noted to be told later",
          code == 0 and "couldn't be told where they are now" in out and (log.get("kits_follow") or {}).get("state") == "retry"
          and rec.read_bytes() == good[:30] and no_traceback(out), f"exit {code}\n{out}")
    rec.write_bytes(good)
    if rec:         # ended on the spot between "it is settled" and telling anybody: the log already says both are owed
        w2 = World(work, "kits-killed").sorted_backup(shoots=(("Beach", 3),))
        code2, out2 = w2.py("import settle\nsettle.kits_follow = lambda *a: os._exit(9)\nsys.argv = ['settle.py', sys.argv[2]]\nsettle.main()\n", w2.session)
        log2 = read(w2.records / "settle-log.json")
        check("a settle ended right after settled.json was written says in its log that the kits and the queue are still to be told",
              code2 == 9 and (w2.records / "settled.json").exists()
              and [(log2.get(k) or {}).get("state") for k in ("kits_follow", "queue_follow")] == ["retry", "retry"], f"{code2} {list(log2)}\n{out2}")
        code2, out2 = w2.settle(w2.records)
        log2 = read(w2.records / "settle-log.json")
        check("the next run tells both and clears the notes", code2 == 0 and "kits_follow" not in log2 and "queue_follow" not in log2, f"{list(log2)}\n{out2}")
    code, out = w.settle(w.records)
    check("joined: the next run on that backup tells the kit, and clears the note", code == 0
          and places() == sorted(str(p) for p in (w.drive / "Beach").iterdir())
          and "kits_follow" not in read(w.records / "settle-log.json"), f"{places()}\n{out}")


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


# ---------------------------------------------------------------- the halves from other lanes (batch 2)

def cut_short(p, keep=0.5):
    """Leave a record as a save that was cut off would: its first part only (or nothing at all, keep=0)."""
    raw = Path(p).read_bytes()
    Path(p).write_bytes(raw[:int(len(raw) * keep)])
    return raw


def names_in(folder):
    return sorted(p.name for p in Path(folder).iterdir()) if Path(folder).is_dir() else []


def whole(p):
    """A record reads, and its bytes are exactly what the scripts have always written (json, indent 1)."""
    try:
        text = Path(p).read_text(encoding="utf-8")
        return text == json.dumps(json.loads(text), indent=1)
    except (OSError, ValueError):
        return False


def t19(work):
    print("T19: the sort's and the settle's own records are saved whole, and one that can't be read is never 'nothing there'", flush=True)
    two = (("Beach", 3), ("Palms", 2))

    # ---- the settle's log
    w = World(work, "t19-log-nothing-moved").sorted_backup(shoots=two)
    (w.studio / "settle-log.json").write_bytes(b"")         # an older version's save, cut off before a byte was written
    code, out = w.settle()
    check("an empty settle log with nothing moved: the settle starts again from the beginning and finishes (exit 0)",
          code == 0 and (w.records / "settled.json").exists() and "starting it again from the beginning" in out
          and no_traceback(out) and w.all_bytes_there(), f"exit {code}\n{out}")

    w = World(work, "t19-log-moved-no-prev").sorted_backup(shoots=two)
    w.cut("settle.py", 3, w.session)                        # both shoot folders up; ended as the records were about to move
    prev = w.studio / "settle-log.prev.json"
    if prev.exists():
        prev.unlink()                                       # as an older version left it: no version before
    cut_short(w.studio / "settle-log.json")
    before = w.tree(hidden=True)
    code, out = w.settle()
    check("a settle log that can't be read after folders moved, with no version before: a plain stop (exit 1), never a Python error",
          code == 1 and no_traceback(out) and "I can't read my own note of where this backup's shoots were being moved" in out
          and "JSONDecodeError" not in out, f"exit {code}\n{out}")
    check("... and nothing more moved, nothing was written over the note that can't be read",
          w.tree(hidden=True) == before and (w.drive / "Beach").is_dir() and w.studio.is_dir() and not w.records.exists())

    w = World(work, "t19-log-prev").sorted_backup(shoots=two)
    code, out = w.cut("settle.py", 3, w.session)
    had_prev = (w.studio / "settle-log.prev.json").exists() and whole(w.studio / "settle-log.prev.json")
    check("each save of the settle's log keeps the version before beside it (settle-log.prev.json), whole",
          code == 9 and had_prev and whole(w.studio / "settle-log.json")
          and read(w.studio / "settle-log.json").get("status") == "records moving", out)
    cut_short(w.studio / "settle-log.json")
    code, out = w.settle()
    done = read(w.records / "settle-log.json") if (w.records / "settle-log.json").exists() else {}
    check("a settle log that can't be read is carried on from the version before when that fits the drive, and says so (exit 0)",
          code == 0 and "the one saved just before it matches where the shoot folders are" in out and done.get("status") == "done"
          and done.get("checked") == 5 and (w.records / "settled.json").exists() and no_traceback(out), f"exit {code}\n{out}")
    check("... and the bytes that could not be read are kept beside the log, not thrown away",
          any(n.startswith("settle-log.damaged-") for n in names_in(w.records)), names_in(w.records))

    w = World(work, "t19-log-prev-other").sorted_backup(shoots=two)
    w.cut("settle.py", 3, w.session)
    old = read(w.studio / "settle-log.prev.json") if (w.studio / "settle-log.prev.json").exists() else {}
    old["folders"] = ["Beach", "Somewhere else"]            # a version before that does not describe this drive
    write(w.studio / "settle-log.prev.json", old)
    cut_short(w.studio / "settle-log.json")
    before = w.tree(hidden=True)
    code, out = w.settle()
    check("a version before that does not fit where the folders are is never carried on from (plain stop, nothing moved)",
          code == 1 and no_traceback(out) and "I can't read my own note" in out and w.tree(hidden=True) == before, f"exit {code}\n{out}")

    w = World(work, "t19-log-kill").sorted_backup(shoots=two)
    code, out = w.cut_save("settle.py", "settle-log.json", 2, w.session)
    log = read(w.studio / "settle-log.json") if whole(w.studio / "settle-log.json") else {}
    check("a stop in the very instant the settle saves its log leaves the log as it was, whole (never empty)",
          code == 9 and log.get("status") == "planned" and (w.drive / "Beach").is_dir() and (w.drive / "Palms").is_dir(), f"exit {code}\n{out}")
    code, out = w.settle()
    check("... and the next run finishes the settle (exit 0)", code == 0 and (w.records / "settled.json").exists() and w.all_bytes_there(), out)

    # ---- the backup's list of files, rewritten by the settle
    w = World(work, "t19-manifest-kill").sorted_backup(shoots=two)
    good = (w.studio / "manifest.json").read_bytes()
    code, out = w.cut_save("settle.py", "manifest.json", 1, w.session)
    check("a stop in the instant the settle saves the backup's list of files leaves that list exactly as it was",
          code == 9 and (w.studio / "manifest.json").read_bytes() == good, f"exit {code}\n{out}")
    code, out = w.settle()
    m = read(w.records / "manifest.json") if (w.records / "manifest.json").exists() else {}
    check("... and the next run finishes: the list says where the photos are now, and its version before is kept",
          code == 0 and m.get("dest") == str(w.drive) and len(m.get("files") or {}) == 6 and whole(w.records / "manifest.json")
          and (w.records / "manifest.prev.json").is_file() and (w.records / "manifest.prev.json").read_bytes() == good, out)

    w = World(work, "t19-manifest-empty").sorted_backup(shoots=two)
    w.cut("settle.py", 2, w.session)                        # one shoot folder up, one to go
    good = (w.studio / "manifest.json").read_bytes()
    (w.studio / "manifest.json").write_bytes(b"")           # as an older version's cut-off save left it
    before = w.tree(hidden=True)
    code, out = w.settle()
    check("a list of files that can't be read stops the settle in plain words (exit 1), never a Python error",
          code == 1 and no_traceback(out) and "One of this backup's own records can't be read right now" in out, f"exit {code}\n{out}")
    check("... before anything more moves", w.tree(hidden=True) == before and (w.session / "Palms").is_dir())
    (w.studio / "manifest.json").write_bytes(good)
    code, out = w.settle()
    check("... and once it reads again the same command finishes (exit 0)", code == 0 and (w.records / "settled.json").exists(), out)

    w = World(work, "t19-manifest-prev").sorted_backup(shoots=two)
    good = (w.studio / "manifest.json").read_bytes()
    (w.studio / "manifest.prev.json").write_bytes(good)     # the version before, as the copy keeps one
    w.cut("settle.py", 2, w.session)                        # the plan is on record, one folder is up: no way back to planning
    cut_short(w.studio / "manifest.json")
    code, out = w.settle()
    m = read(w.records / "manifest.json") if (w.records / "manifest.json").exists() else {}
    check("a damaged list of files with a good version before: that version is used, said, and the damaged bytes are kept",
          code == 0 and "I'm using the copy of it saved just before" in out and len(m.get("files") or {}) == 6
          and m.get("dest") == str(w.drive) and any(n.startswith("manifest.damaged-") for n in names_in(w.records)), f"exit {code}\n{out}")

    # ---- the note that a backup was put away
    w = World(work, "t19-settled-empty").sorted_backup(shoots=two)
    w.settle()
    (w.records / "settled.json").write_bytes(b"")
    code, out = w.settle(w.records)
    note = read(w.records / "settled.json") if whole(w.records / "settled.json") else {}
    check("an empty 'put away' note is written again whole from the settle's own log, and the backup is put away as before",
          code == 0 and note.get("checked") == 5 and note.get("folders") == ["Beach", "Palms"] and "so I wrote it again" in out
          and "Already settled" in out, f"exit {code}\n{out}")
    (w.records / "settled.json").write_bytes(b"")
    log = read(w.records / "settle-log.json")
    write(w.records / "settle-log.json", dict(log, status="records moving"))
    code, out = w.settle(w.records)
    note = read(w.records / "settled.json") if whole(w.records / "settled.json") else {}
    check("... and with a log that does not say done, everything is checked again before the note is written",
          code == 0 and note.get("checked") == 5 and "checking it all again" in out, f"exit {code}\n{out}")
    code, out = w.settle(w.records)
    check("stays the same: a backup that is put away says so and does nothing more", code == 0 and out.startswith("Already settled: the shoots are in "), out)

    # ---- the logs the settle's gate reads
    for name, body in (("rename-log.json", {"renames": []}), ("join-log.json", {"joins": []}), ("sort-log.json", None)):
        w = World(work, f"t19-gate-{name.split('.')[0]}").sorted_backup(shoots=two)
        if body is not None:
            write(w.studio / name, body)
        cut_short(w.studio / name, 0.4 if body is None else 0.5)
        before = w.tree(hidden=True)
        code, out = w.settle()
        check(f"the settle never moves a thing past a {name} that can't be read (plain stop, exit 1, no Python error)",
              code == 1 and no_traceback(out) and "can't be read right now" in out and w.tree(hidden=True) == before, f"exit {code}\n{out}")

    # ---- the sort's log
    w = World(work, "t19-sort-drive").make_backup(shoots=(("Garcia Family", 5), ("Johnson Wedding", 4)))
    w.naming(A_NAMING)
    w.sort(env={"STUDIO_SORT_STOP_FOR_TESTS": f"after-three-moves|{w.base / 'stopped-once'}"})
    (w.studio / "sort-log.json").write_bytes(b"")           # the note of the cut-off sort is gone; three photos have moved
    code, out = w.sort()
    log = read(w.studio / "sort-log.json") if whole(w.studio / "sort-log.json") else {}
    check("a sort log that can't be read, with nothing recorded as sorted yet: the drive decides, each moved photo is read again, and it says so",
          code == 0 and "my note of an earlier sort can't be read" in out and log.get("finished") and log.get("verified") == 9
          and log.get("hashed_in_full", 0) >= 3 and not log.get("problems") and w.all_bytes_there(), f"exit {code}\n{out}")

    def cut_after_index(name):
        w = World(work, name).make_backup(shoots=(("Garcia Family", 5), ("Johnson Wedding", 4)), sidecar=True)
        w.naming(A_NAMING)
        code, out = w.sort(env={"STUDIO_SORT_STOP_FOR_TESTS": f"after-index|{w.base / 'stopped-once'}"})
        return w, code, out

    w, code, out = cut_after_index("t19-sort-prev")
    check("each save of the sort's log keeps the version before beside it (sort-log.prev.json), whole",
          code == 9 and whole(w.studio / "sort-log.json") and whole(w.studio / "sort-log.prev.json"), f"exit {code}\n{out}")
    cut_short(w.studio / "sort-log.json")
    code, out = w.sort()
    log = read(w.studio / "sort-log.json") if whole(w.studio / "sort-log.json") else {}
    check("a sort log that can't be read after the index was written: carried on from the version before, every move checked again",
          code == 0 and "the one saved just before it matches where the photos are" in out and len(log.get("moves") or []) == 18
          and log.get("verified") == 18 and log.get("finished") and not log.get("problems"), f"exit {code} moves {len(log.get('moves') or [])}\n{out}")
    code, out = w.settle()
    check("... and the backup goes on to be put away", code == 0 and (w.records / "settled.json").exists(), out)

    w, code, out = cut_after_index("t19-sort-no-prev")
    if (w.studio / "sort-log.prev.json").exists():
        (w.studio / "sort-log.prev.json").unlink()          # as an older version left it: no version before
    damaged = (w.studio / "sort-log.json").read_bytes()[:300]
    (w.studio / "sort-log.json").write_bytes(damaged)
    photo = w.session / "Garcia Family_06-04-26" / "IMG_0002.JPG"
    good = photo.read_bytes()
    photo.write_bytes(good[:-1] + b"\x7f")                   # one photo that is not what the backup took
    before = w.tree(hidden=True)
    code, out = w.sort()
    check("a sort log that can't be read, no version before, and a photo that does not read right: a plain stop, nothing moved",
          code == 2 and no_traceback(out) and "I can't read my own note of where this backup's photos were being sorted" in out
          and w.tree(hidden=True) == before, f"exit {code}\n{out}")
    check("... and no empty log is written over it (before: 'sorted, 0 moves', with 18 moves never checked)",
          (w.studio / "sort-log.json").read_bytes() == damaged)
    code, out = w.settle()
    check("... and the settle does not put such a backup away", code == 1 and not w.records.exists() and no_traceback(out), f"exit {code}\n{out}")
    photo.write_bytes(good)
    code, out = w.sort()
    log = read(w.studio / "sort-log.json") if whole(w.studio / "sort-log.json") else {}
    check("with every photo reading right, the moves are put together again from the index and all of them proved (exit 0)",
          code == 0 and log.get("verified") == 18 == len(log.get("moves") or []) and log.get("finished") and not log.get("problems"),
          f"exit {code}\n{out}")
    code, out = w.settle()
    check("... and that backup is put away too, every byte there", code == 0 and (w.records / "settled.json").exists() and w.all_bytes_there(), out)

    # a RAW and its JPEG that share a sidecar, with shoot names: the sidecar's one move is found again too
    w = World(work, "t19-sort-pairs").make_backup(shoots=(("Garcia Family", 3),), kinds=(".CR2", ".JPG"), sidecar=True)
    w.naming(dict(A_NAMING, file_names="shoot"))
    w.sort()
    for f in w.studio.glob("sort-log*.json"):
        f.unlink()
    (w.studio / "sort-log.json").write_bytes(b"")
    code, out = w.sort()
    log = read(w.studio / "sort-log.json") if whole(w.studio / "sort-log.json") else {}
    check("... with shoot names and a sidecar shared by a pair as well", code == 0 and log.get("verified") == 9
          and w.settle()[0] == 0 and w.all_bytes_there(), f"exit {code} {log.get('verified')}\n{out}")

    # ---- a version before of the list of files that is not the whole list
    for name, spoil in (("half", lambda m: dict({k: v for k, v in m.items() if k != "finished"}, files=dict(list(m["files"].items())[:2]))),
                        ("older-print", lambda m: dict(m, files={k: dict(v, sha256="0" * 64) if k.endswith("IMG_0001.JPG") else v
                                                                 for k, v in m["files"].items()}))):
        for script in ("settle.py", "sort.py"):
            w = World(work, f"t19-list-{name}-{script[:4]}").make_backup(shoots=two)
            if script == "settle.py":
                w.sort()
            good = (w.studio / "manifest.json").read_bytes()
            write(w.studio / "manifest.prev.json", spoil(json.loads(good)))
            (w.studio / "manifest.json").write_bytes(b"")
            before = w.tree(hidden=True)
            code, out = w.run(script, w.session)
            check(f"{script}: a version before that is not the whole list ({name}) never stands in for a damaged list: a plain stop",
                  code == 1 and no_traceback(out) and "can't be read right now" in out and w.tree(hidden=True) == before
                  and (w.studio / "manifest.json").read_bytes() == b"", f"exit {code}\n{out}")

    # ---- the drive refuses part way, and a note of Finder's that is locked
    for script, at in (("sort.py", 3), ("settle.py", 2), ("settle.py", 3)):
        w = World(work, f"t19-refused-{script[:4]}-{at}").make_backup(shoots=two)
        if script == "settle.py":
            w.sort()
        code, out = w.run_with("import errno, this_computer\nreal, n = this_computer.rename, [0]\ndef r(a, b, *x, **k):\n    n[0] += 1\n"
                               f"    if n[0] == {at}:\n        raise OSError(errno.EIO, 'pretend', str(a))\n    return real(a, b, *x, **k)\n"
                               "this_computer.rename = r\n", script, w.session)
        check(f"a drive that refuses {script}'s move number {at} is said in plain words (exit 1), never a Python error",
              code == 1 and no_traceback(out) and "Nothing is lost" in out, f"exit {code}\n{out}")
        if script == "sort.py":
            w.sort()
        code, out = w.settle()
        check("... and the same command finishes it", code == 0 and w.all_bytes_there() and (w.records / "settled.json").exists(), out)

    w = World(work, "t19-sort-kill").make_backup(shoots=two)
    code, out = w.cut_save("sort.py", "sort-log.json", 2, w.session)
    log = read(w.studio / "sort-log.json") if whole(w.studio / "sort-log.json") else {}
    check("a stop in the very instant the sort saves its log leaves the log as it was, whole (never empty)",
          code == 9 and len(log.get("moves") or []) == 5 and not log.get("finished"), f"exit {code}\n{out}")
    code, out = w.sort()
    check("... and the next run finishes the sort (exit 0)", code == 0 and whole(w.studio / "sort-log.json")
          and read(w.studio / "sort-log.json").get("verified") == 5, out)

    w = World(work, "t19-sort-index").make_backup(shoots=two)
    cut_short(w.studio / "index.json")
    before = w.tree(hidden=True)
    code, out = w.sort()
    check("a record of the backup that can't be read stops the sort in plain words, never a Python error, nothing moved",
          code != 0 and no_traceback(out) and "One of this backup's own records (index.json) can't be read right now" in out
          and w.tree(hidden=True) == before, f"exit {code}\n{out}")

    # ---- the ordinary day
    w = World(work, "t19-ordinary").make_backup(shoots=two, sidecar=True)
    code, out = w.sort()
    first = whole(w.studio / "sort-log.json") and whole(w.studio / "sort-log.prev.json")
    code2, out2 = w.settle()
    names = [n for n in names_in(w.records) if (w.records / n).is_file()]
    check("stays the same: an ordinary sort and settle say nothing new, and every record has the bytes it always had",
          code == 0 and code2 == 0 and first and all(whole(w.records / n) for n in ("sort-log.json", "settle-log.json", "settled.json", "manifest.json"))
          and not any(x in out + out2 for x in ("can't be read", "saved just before", "again from the beginning")), out + out2)
    check("... beside them only the three versions before (sort-log, settle-log, manifest), nothing set aside, no scratch file left",
          names == ["groups.json", "index.json", "manifest.json", "manifest.prev.json", "settle-log.json", "settle-log.prev.json",
                    "settled.json", "shoots.json", "sort-log.json", "sort-log.prev.json"], names)


def t20(work):
    print("T20: settings that can't be read are never 'no naming on file'", flush=True)
    w = World(work, "t20").make_backup(shoots=(("Garcia Family", 3),))
    w.naming(A_NAMING)
    raw = cut_short(w.home / "studio.json", 0.9)
    before = w.tree(hidden=True)
    code, out = w.sort()
    check("the sort stops in plain words (exit 2) and moves nothing (before: sorted into 'Garcia Family', not their naming)",
          code == 2 and "I can't read your settings right now, so I haven't changed anything." in out and no_traceback(out)
          and w.tree(hidden=True) == before, f"exit {code}\n{out}")
    (w.home / "studio.json").write_bytes(raw)
    code, out = w.sort()
    check("once they read again the same command sorts, their way", code == 0 and (w.session / "Garcia Family_06-04-26").is_dir(), out)
    cut_short(w.home / "studio.json", 0.9)
    (w.home / "studio.prev.json").unlink() if (w.home / "studio.prev.json").exists() else None
    before = w.tree(hidden=True)
    code, out = w.settle()
    check("the settle stops the same way (exit 1) and moves nothing",
          code == 1 and "I can't read your settings right now" in out and no_traceback(out) and w.tree(hidden=True) == before, f"exit {code}\n{out}")
    (w.home / "studio.json").write_bytes(raw)
    code, out = w.settle()
    check("... and settles once they read again", code == 0 and (w.records / "settled.json").exists(), out)
    code, out = w.settle(w.records)
    cut_short(w.home / "studio.json", 0.9)
    code, out = w.settle(w.records)
    check("stays the same: a backup already put away still says so, whatever the settings", code == 0 and "Already settled" in out, out)

    w = World(work, "t20-prev").make_backup(shoots=(("Garcia Family", 3),))
    w.naming(A_NAMING)
    (w.home / "studio.prev.json").write_bytes((w.home / "studio.json").read_bytes())    # the version before, as every save keeps one
    cut_short(w.home / "studio.json", 0.9)
    code, out = w.sort()
    check("stays the same: damaged settings with a good version before are read from that version (their naming, exit 0)",
          code == 0 and (w.session / "Garcia Family_06-04-26").is_dir(), f"exit {code}\n{out}")
    w = World(work, "t20-none").make_backup(shoots=(("Garcia Family", 3),))
    code, out = w.sort()
    code2, out2 = w.settle()
    check("stays the same: no settings at all (a first-timer) sorts and settles as before", code == 0 and code2 == 0
          and (w.drive / "Garcia Family").is_dir() and "settings" not in out + out2, out + out2)


def t21(work):
    print("T21: a list of memory cards that can't be read is never saved over as an empty one", flush=True)

    def ledger(w, folder):
        rows = {"4:1336:abc": {"fingerprint": {"name": "CARD A", "count": 4, "bytes": 1336, "sample": "abc"},
                               "sessions": [{"folder": str(folder), "when": "2026-06-05T20:01:00"}]},
                "9:9999:def": {"fingerprint": {"name": "CARD B", "count": 9, "bytes": 9999, "sample": "def"},
                               "sessions": [{"folder": str(w.drive / ".studio" / "an earlier card"), "when": "2026-05-01T10:00:00"}]}}
        write(w.home / "cards.json", {"cards": rows})

    w = World(work, "t21").sorted_backup(shoots=(("Beach", 3),))
    ledger(w, w.session)
    damaged = cut_short(w.home / "cards.json", 0.8) and (w.home / "cards.json").read_bytes()
    code, out = w.settle()
    check("the settle still finishes (exit 0) and says one plain line about the list",
          code == 0 and (w.records / "settled.json").exists() and "I couldn't update my list of memory cards just now." in out
          and "ledger" not in out and no_traceback(out), f"exit {code}\n{out}")
    check("the list that can't be read is left exactly as it is (before: an empty list was saved over it, every card forgotten)",
          (w.home / "cards.json").read_bytes() == damaged, (w.home / "cards.json").read_bytes()[:120])

    w = World(work, "t21-ordinary").sorted_backup(shoots=(("Beach", 3),))
    ledger(w, w.session)
    code, out = w.settle()
    rows = read(w.home / "cards.json")["cards"]
    check("stays the same: a list that reads is pointed at the records where they are now, the other cards untouched, nothing said",
          code == 0 and rows["4:1336:abc"]["sessions"][0]["folder"] == str(w.records)
          and rows["9:9999:def"]["sessions"][0]["folder"].endswith("an earlier card") and "list of memory cards" not in out
          and whole(w.home / "cards.json"), out)

    w = World(work, "t21-repoint").sorted_backup(shoots=(("Beach", 3),))
    ledger(w, w.session)
    code, out = w.run_with("import cards\nreal = cards.repoint\ndef r(was, now):\n    n = real(was, now)\n    print('REPOINTED', n, was, now)\n"
                           "    return n\ncards.repoint = r\n"
                           "def no(*a):\n    raise SystemExit('the settle saved the list by itself')\ncards.save = no\n", "settle.py", w.session)
    check("joined: the settle asks the card list's own repoint(), once, from the day folder to the records, and saves nothing itself",
          code == 0 and out.count("REPOINTED") == 1 and f"REPOINTED 1 {w.session} {w.records}" in out
          and read(w.home / "cards.json")["cards"]["4:1336:abc"]["sessions"][0]["folder"] == str(w.records), out)

    w = World(work, "t21-not-saved").sorted_backup(shoots=(("Beach", 3),))
    ledger(w, w.session)
    kept = (w.home / "cards.json").read_bytes()
    code, out = w.run_with("import record_file\nfor f in ('write_whole', 'update'):\n    def wrap(real):\n        def no(p, *a, **k):\n"
                           "            if Path(str(p)).name == 'cards.json':\n                raise OSError(28, 'No space left on device')\n"
                           "            return real(p, *a, **k)\n        return no\n    setattr(record_file, f, wrap(getattr(record_file, f)))\n",
                           "settle.py", w.session)
    check("joined: a list that reads and can't be saved (a full disk) is said too, though repoint() itself never raises; the settle is done",
          code == 0 and (w.records / "settled.json").exists() and "I couldn't update my list of memory cards just now." in out
          and (w.home / "cards.json").read_bytes() == kept and no_traceback(out), out)


GATE = ("import settle, rename_shoot\nd = Path(sys.argv[2])\nwhat = json.loads(sys.argv[3])\n"
        "if what != 'absent':\n    rename_shoot.standing = lambda studio: what\n"
        "elif hasattr(rename_shoot, 'standing'):\n    del rename_shoot.standing\n"
        "print('GATE:' + json.dumps(settle.gates(d)))\n")


CUT_RENAME = ("import runpy, this_computer\nreal, n = this_computer.rename, [0]\ndef r(a, b, *x, **k):\n    n[0] += 1\n    if n[0] == 3:\n"
              "        os._exit(9)\n    return real(a, b, *x, **k)\nthis_computer.rename = r\nscript = str(Path(sys.argv[1]) / 'rename_shoot.py')\n"
              "sys.argv = [script] + sys.argv[2:]\nrunpy.run_path(script, run_name='__main__')\n")


def d12_joined(work):
    """The gate against renames the rename script itself made: nothing stood in for."""
    def half_renamed(name):
        w = World(work, name).sorted_backup(shoots=(("Beach", 4),))
        got, said = w.py(CUT_RENAME, w.session, "--shoot", "s1", "--files", "Garcia")
        return w, got == 9, said

    w, ready, out = half_renamed("d12-half")
    code, said = w.settle()
    check("joined: a rename that is really half done keeps the backup together (exit 6), nothing moved",
          ready and code == 6 and "a rename is unfinished" in said and w.session.is_dir(), out + said)

    w, ready, out = half_renamed("d12-stands")
    victim = sorted(p for p in w.session.rglob("*.JPG") if "_studio" not in p.parts)[-1]
    good, was = victim.read_bytes(), os.stat(victim)
    spoiled = bytes([good[0] ^ 1]) + good[1:]                   # other bytes, the same size and the same saved-at time
    victim.unlink()                                              # (and another file number, so it is read in full)
    (victim.parent / "x.tmp").write_bytes(spoiled)
    (victim.parent / "x.tmp").rename(victim)
    os.utime(victim, ns=(was.st_atime_ns, was.st_mtime_ns))
    code, said = w.run("rename_shoot.py", w.session, "--shoot", "s1", "--files", "Garcia")
    entry = read(w.studio / "rename-log.json")["renames"][0]
    check("(the test's own rename: finished on a later run, with a photo that could not be verified)", ready and entry.get("finished")
          and "later run" in entry["finished"] and any("could not verify" in q for q in entry["problems"]), f"{entry.get('problems')}\n{said}")
    code, said = w.settle()
    check("joined: while that problem stands the backup stays together (exit 6)", code == 6 and w.session.is_dir(), said)
    now_at = next(p for p in w.session.rglob("*.JPG") if "_studio" not in p.parts and p.read_bytes() == spoiled)
    now_at.write_bytes(good)                                     # a good copy is put back
    w.run("rename_shoot.py", w.session, "--shoot", "s1", "--name", "Garcia Family")
    code, said = w.settle()
    check("joined: once the rename script has proved the photo, the problem is off its log and the backup goes up",
          code == 0 and (w.records / "settled.json").exists() and w.all_bytes_there(), said)

    # a rename that "finished on a later run" with a photo it never moved: standing() has no row for it (it is half done)
    w = World(work, "d12-never-moved").sorted_backup(shoots=(("Beach", 3),))
    write(w.studio / "rename-log.json", {"renames": [{"shoot": "s1", "from_name": "Beach", "to_name": "Garcia", "verified": 2,
          "finished": "2026-06-05T21:00:00 (finished on a later run)", "problems": ["never moved: Beach/IMG_0003.JPG"],
          "moves": [{"from": f"Beach/IMG_000{i}.JPG", "to": f"Garcia/IMG_000{i}.JPG", "sha256": "0" * 64, **({"moved": True} if i < 3 else {})}
                    for i in (1, 2, 3)]}]})
    code, out = w.py("import rename_shoot\nprint('STANDS', rename_shoot.standing(Path(sys.argv[2])))\n", w.studio)
    code2, said = w.settle()
    check("joined: a rename with a photo it never moved keeps the backup together, though standing() names nothing for it",
          "STANDS []" in out and code2 == 6 and w.session.is_dir(), out + said)

    # T19, T37: the lists of renames and joins, damaged, against the scripts that keep them
    w = World(work, "d12-damaged").sorted_backup(shoots=(("Beach", 3), ("Palms", 2)))
    w.run("rename_shoot.py", w.session, "--shoot", "s1", "--name", "Garcia")
    log = w.studio / "rename-log.json"
    whole_log = log.read_bytes()
    check("(the rename script keeps a version before of its list)", (w.studio / "rename-log.prev.json").exists())
    log.write_bytes(whole_log[:len(whole_log) // 2])
    prev_fits = w.py("import rename_shoot\nprint('FITS', bool(rename_shoot.the_log(Path(sys.argv[2]), Path(sys.argv[3]), look_only=True)))\n",
                     w.studio, w.session)[1]
    before = w.tree()
    code, said = w.settle()
    check("joined: a damaged list of renames is read as the rename script reads it (the version before, one save behind: that "
          "rename not yet finished), so the backup is left together, never a dead end", "FITS True" in prev_fits and code == 6
          and "a rename is unfinished" in said and w.tree() == before and log.read_bytes() == whole_log[:len(whole_log) // 2], prev_fits + said)
    got, out = w.run("rename_shoot.py", w.session, "--shoot", "s1", "--name", "Garcia")
    code, said = w.settle()
    check("joined: once the rename script has finished its list again, the backup goes up", code == 0
          and (w.records / "settled.json").exists() and (w.drive / read(w.records / "shoots.json")["shoots"][0]["folder"]).is_dir()
          and w.all_bytes_there(), out + said)
    for name in ("rename-log", "join-log"):
        w = World(work, f"d12-{name}-lost").sorted_backup(shoots=(("Beach", 3),))
        (w.studio / f"{name}.json").write_bytes(b"{")
        before = w.tree()
        code, said = w.settle()
        check(f"joined: a damaged {name}.json with nothing to fall back on stops the settle plainly, nothing moved", code == 1
              and "can't be read right now" in said and no_traceback(said) and w.tree() == before, f"exit {code}\n{said}")
        (w.studio / f"{name}.json").rename(w.studio / f"{name}.prev.json")
        code, said = w.settle()
        check(f"joined: {name}.json gone, with a version before beside it, is never 'nothing was ever moved'", code == 1
              and w.tree() == before, f"exit {code}\n{said}")


def d12(work):
    print("D12: the settle's gate tells a rename that is half done from one that finished with a note", flush=True)
    w = World(work, "d12")
    d = w.base / "gate" / "_studio"
    d.mkdir(parents=True)
    write(d / "sort-log.json", {"moves": [], "verified": 0, "problems": []})
    closed = "a rename is unfinished or had problems"
    later, plain_end = "2026-06-05T21:00:00 (finished on a later run)", "2026-06-05T21:00:00"

    def gate(entry, standing="absent"):
        write(d / "rename-log.json", {"renames": [entry]})
        code, out = w.py(GATE, d, json.dumps(standing))
        return json.loads(out.split("GATE:", 1)[1]) if "GATE:" in out else f"exit {code}: {out}"

    note = {"shoot": "s1", "moves": [], "finished": later, "problems": ["could not verify Beach/IMG_0001.xmp"]}
    check("a problem that is still on the rename's entry closes the gate, whatever standing() says (one that was settled is taken off it)",
          gate(note, []) == closed, gate(note, []))
    check("... and so does something that still stands with no problem on the entry", gate(note, ["could not verify Beach/IMG_0001.xmp"]) == closed
          and gate(dict(note, problems=[]), ["could not verify Beach/IMG_0001.xmp"]) == closed)
    check("a rename that is half done closes the gate whatever stands", gate({"shoot": "s1", "moves": [], "problems": []}, []) == closed)
    check("an ordinary rename that ended with a problem closes it too: standing() only answers for renames finished later",
          gate(dict(note, finished=plain_end), []) == closed)
    check("an answer of a shape nobody promised is never read as 'nothing stands'", gate(note, {"notes": []}) == closed and gate(note, 0) == closed)
    check("stays the same: with no standing() to ask, every rename with a problem on record closes the gate",
          gate(note) == closed and gate({"shoot": "s1", "moves": [], "problems": []}) == closed)
    check("stays the same: a finished, clean rename leaves it open, asked or not",
          gate(dict(note, problems=[]), []) is None and gate(dict(note, problems=[], finished=plain_end)) is None)
    d12_joined(work)


LOCK = getattr(stat, "UF_IMMUTABLE", 0x2)       # Finder's "Locked": what a card's Protect mark was copied as


def t2(work):
    print("T2: a copy that carries the camera's lock is unlocked (the copy only) and sorted", flush=True)
    if WINDOWS or not hasattr(os, "chflags"):
        return skip("T2", "this computer has no 'Locked' mark of the Mac's kind to put on a file")
    w = World(work, "t2").make_backup(shoots=(("Beach", 4),), kinds=(".CR2",), sidecar=True)
    photo = w.session / "DCIM" / "100CANON" / "IMG_0003.CR2"
    try:
        os.chflags(photo, LOCK)
    except OSError:
        return skip("T2", "this drive keeps no 'Locked' mark")
    code, out = w.sort()
    there = w.session / "Beach" / "IMG_0003.CR2"
    log = read(w.studio / "sort-log.json") if whole(w.studio / "sort-log.json") else {}
    check("the sort finishes (exit 0, no Python error) with the locked copy in its shoot folder, byte for byte",
          code == 0 and no_traceback(out) and there.is_file() and sha(there) == w.bytes["IMG_0003.CR2"] and w.all_bytes_there()
          and len(list((w.session / "Beach").iterdir())) == 8, f"exit {code}\n{out}")
    check("the lock came off that one copy, and the sort says so in plain words",
          there.is_file() and not os.stat(there).st_flags & LOCK and "1 photo was protected in the camera" in out
          and "I took the lock off my copy only; the memory card is as it was." in out, out)
    check("the log keeps which photo carried the mark, and the move is proved like any other",
          [m["to"] for m in log.get("moves", []) if m.get("was_locked")] == ["Beach/IMG_0003.CR2"] and log.get("unlocked") == 1
          and log.get("verified") == 8 and not log.get("problems"), {k: log.get(k) for k in ("unlocked", "verified", "problems")})
    code, out = w.settle()
    check("... and the backup goes on to be put away", code == 0 and (w.records / "settled.json").exists(), out)

    w = World(work, "t2-wont-unlock").make_backup(shoots=(("Beach", 4),), kinds=(".CR2",))
    photo = w.session / "DCIM" / "100CANON" / "IMG_0003.CR2"
    os.chflags(photo, LOCK)
    code, out = w.run_with("import this_computer\nthis_computer.clear_lock_mark = lambda p: False\n", "sort.py", w.session)
    check("a copy the drive will not unlock stops the sort in plain words naming the photo (exit 1), never a Python error",
          code == 1 and no_traceback(out) and "I couldn't move IMG_0003.CR2: my copy of it is locked" in out
          and photo.is_file() and os.stat(photo).st_flags & LOCK and w.all_bytes_there(), f"exit {code}\n{out}")
    code, out = w.sort()
    check("... and the same command finishes it once the copy can be unlocked", code == 0 and (w.session / "Beach" / "IMG_0003.CR2").is_file()
          and read(w.studio / "sort-log.json").get("verified") == 4, out)

    w = World(work, "t2-aside").make_backup(shoots=(("Beach", 2),))
    os.chflags(w.session / "MISC" / "M01.CTG", LOCK)        # a locked file that is not a photo is set aside the same way
    code, out = w.sort()
    check("a locked file that is set aside (not a photo) no longer stops the sort either",
          code == 0 and no_traceback(out) and (w.studio / "from-the-card" / "MISC" / "M01.CTG").is_file(), f"exit {code}\n{out}")

    w = World(work, "t2-note").make_backup(shoots=(("Beach", 2),))
    note = w.session / "DCIM" / "100CANON" / ".DS_Store"    # a note of Finder's that is locked
    note.write_bytes(b"Bud1")
    os.chflags(note, LOCK)
    code, out = w.sort()
    code2, out2 = w.settle()
    check("a locked note of Finder's in the card's folder no longer ends the sort in a Python error, on every run",
          code == 0 and code2 == 0 and no_traceback(out) and w.all_bytes_there(), out + out2)

    w = World(work, "t2-ordinary").make_backup(shoots=(("Beach", 3),))
    code, out = w.sort()
    log = read(w.studio / "sort-log.json")
    check("stays the same: with no locked copy nothing is said and nothing is noted",
          code == 0 and "protected" not in out and "unlocked" not in log and not any("was_locked" in m for m in log["moves"]), out)


def t3(work):
    print("T3: a photo or a clip of a kind the Assistant can't show is not called 'not a photo'", flush=True)
    w = World(work, "t3").make_backup(shoots=(("Beach", 2),))
    m = read(w.studio / "manifest.json")
    for name in ("SDIM0001.X3F", "00000.MTS"):
        b = f"pretend {name} ".encode() * 40
        (w.session / "MISC" / name).write_bytes(b)
        m["files"][f"MISC/{name}"] = dict(m["files"]["MISC/M01.CTG"], sha256=hashlib.sha256(b).hexdigest(), size=len(b))
    write(w.studio / "manifest.json", m)
    code, out = w.sort()
    check("the two are named by kind as files the Assistant doesn't know how to show; only the camera's own file is 'not a photo'",
          code == 0 and "2 files the Assistant doesn't know how to show (mts, x3f) set aside" in out
          and "1 file that is not a photo set aside" in out and "or a kind the Assistant doesn't know how to show)" in out, f"exit {code}\n{out}")
    check("... and they are kept as before: with the backup's records, byte for byte, on the log's list",
          all(sha(w.studio / "from-the-card" / "MISC" / n) == m["files"][f"MISC/{n}"]["sha256"] for n in ("SDIM0001.X3F", "00000.MTS"))
          and len(read(w.studio / "sort-log.json").get("set_aside") or []) == 3)
    w = World(work, "t3-ordinary").make_backup(shoots=(("Beach", 2),))
    b = b"an action camera's own small preview"
    (w.session / "MISC" / "GL010001.LRV").write_bytes(b)
    m = read(w.studio / "manifest.json")
    m["files"]["MISC/GL010001.LRV"] = dict(m["files"]["MISC/M01.CTG"], sha256=hashlib.sha256(b).hexdigest(), size=len(b))
    write(w.studio / "manifest.json", m)
    code, out = w.sort()
    check("stays the same: with only the camera's own files left over (an .LRV too), the words are the ones it always had",
          code == 0 and "left where they are: 2 (no capture time, or not a photo or a clip)" in out
          and "2 files that are not photos set aside in _studio/from-the-card" in out and "know how to show" not in out, out)


def t15(work):
    print("T15: a name the drive spells another way than the card did still finds its fingerprint", flush=True)
    card_way, drive_way = unicodedata.normalize("NFC", "Séance d'été"), unicodedata.normalize("NFD", "Séance d'été")
    w = World(work, "t15").make_backup(shoots=(("Beach", 3),), kinds=(".CR2", ".JPG"), sidecar=True, folder=f"DCIM/{drive_way}")
    m = read(w.studio / "manifest.json")
    m["files"] = {k.replace(drive_way, card_way): v for k, v in m["files"].items()}     # the list of files spells it as the card did
    write(w.studio / "manifest.json", m)
    index = read(w.studio / "index.json")
    check("(the test's own backup: the index and the list of files spell the folder two ways)",
          all(drive_way in p["file"] for p in index["photos"]) and all(card_way in k or k.startswith("MISC") for k in m["files"])
          and card_way != drive_way)
    code, out = w.sort()
    log = read(w.studio / "sort-log.json") if (w.studio / "sort-log.json").exists() else {}
    names = sorted(p.name for p in (w.session / "Beach").iterdir()) if (w.session / "Beach").is_dir() else []
    check("the sort finds every photo's fingerprint and sorts it (before: 'no verified record in the backup manifest', never sorted)",
          code == 0 and no_traceback(out) and len(names) == 9 and log.get("verified") == 9 and not log.get("problems")
          and w.all_bytes_there(), f"exit {code}\n{out}")
    check("each pair's sidecar went with it, once, and only the camera's own file is left to set aside",
          names.count("IMG_0002.xmp") == 1 and "left where they are: 1 (" in out and len(log.get("set_aside") or []) == 1, out)
    code, out = w.settle()
    done = read(w.records / "settle-log.json") if (w.records / "settle-log.json").exists() else {}
    check("the settle knows each photo by the backup's own fingerprint (none has to be worked out afresh)",
          code == 0 and sorted(Path(k).suffix for k in done.get("extra_hash") or {"x": 0}) == [".xmp"] * 3 and done.get("checked") == 9,
          f"exit {code} {sorted(done.get('extra_hash') or {})}\n{out}")

    original = {p["file"]: p["original"] for p in read(w.records / "index.json")["photos"]}
    check("the index keeps each photo's place on the card as the list of files spells it, so whoever looks it up there finds it",
          len(original) == 6 and set(original.values()) <= set(m["files"]), original)
    code, out = w.py("import second_copy\nprint('GONE', second_copy.not_in_place(Path(sys.argv[2]), Path(sys.argv[3])))\n", w.drive, w.records)
    check("joined: every photo is found where it is (before: all of them 'no longer where the backup put them')",
          "GONE (0, 10)" in out, out)
    code, out = w.run("rename_shoot.py", w.records, "--shoot", "s1", "--name", "Côte")
    check("joined: the shoot can be renamed", code == 0 and any(p.name.startswith("Côte") or unicodedata.normalize("NFC", p.name).startswith("Côte")
          for p in w.drive.iterdir()) and no_traceback(out), out)
    second = w.base / "drives" / "LaCie"
    second.mkdir()
    write(w.listing, read(w.listing) + [dict(read(w.listing)[0], path=str(second), name="LaCie", shown="LaCie")])
    code, out = w.run("second_copy.py", w.records, "--to", second)
    check("joined: and a second copy of it can be made, every file checked", code == 0 and "10 files, every one checked" in out, out)

    # a cut-off sort of such a backup is finished
    w = World(work, "t15-cut").make_backup(shoots=(("Beach", 4),), sidecar=True, folder=f"DCIM/{drive_way}")
    m = read(w.studio / "manifest.json")
    m["files"] = {k.replace(drive_way, card_way): v for k, v in m["files"].items()}
    write(w.studio / "manifest.json", m)
    code, out = w.sort(env={"STUDIO_SORT_STOP_FOR_TESTS": f"after-index|{w.base / 'stopped-once'}"})
    code2, out2 = w.sort()
    log = read(w.studio / "sort-log.json")
    check("a sort of such a backup that was cut off after its index was written is finished, every file checked",
          code == 9 and code2 == 0 and log.get("verified") == len(log["moves"]) == 8 and not log["problems"] and w.settle()[0] == 0, out2)

    # exFAT on a Mac lists a just-made name with its accents in pieces and won't remove the emptied folder under that name (N21)
    if not WINDOWS:
        w = World(work, "t15-exfat").make_backup(shoots=(("Beach", 3),), folder=f"DCIM/{card_way}")
        odd = ("import os, unicodedata\nreal, lst = os.rmdir, os.listdir\ndef r(p, *a, **k):\n"
               "    if unicodedata.normalize('NFC', str(p)) != str(p):\n        raise FileNotFoundError(2, 'No such file or directory', str(p))\n"
               "    return real(p, *a, **k)\nos.rmdir = r\n")
        inner = w.session / "DCIM" / card_way
        inner.rename(w.session / "DCIM" / "x")
        (w.session / "DCIM" / "x").rename(w.session / "DCIM" / drive_way)       # the drive's listing has it in pieces
        code, out = w.run_with(odd, "sort.py", w.session)
        check("an emptied folder the drive won't remove under the name it lists comes down under its other spelling (exFAT)",
              code == 0 and sorted(p.name for p in w.session.iterdir()) == ["Beach", "_studio"], f"{sorted(p.name for p in w.session.iterdir())}\n{out}")
        code, out = w.settle()
        check("... so the backup is put away (before: 'there is something else in' it, for good)", code == 0 and not w.session.exists(), out)

    if WINDOWS:
        return skip("T15, a photo with no date, and two names one spelling apart", "a PC's drives keep a name's spelling exactly, so the two spellings "
                    "are two files there and only a Mac's drive can make this backup")
    w = World(work, "t15-undated").make_backup(shoots=(("Beach", 3),), folder=f"DCIM/{drive_way}")
    index, groups = read(w.studio / "index.json"), read(w.studio / "groups.json")
    lost = f"DCIM/{drive_way}/IMG_0003.JPG"
    index["photos"] = [p for p in index["photos"] if p["file"] != lost]
    index["no_date"] = [lost]
    groups["groups"][0]["files"].remove(lost)
    write(w.studio / "index.json", index)
    write(w.studio / "groups.json", groups)
    m = read(w.studio / "manifest.json")
    m["files"] = {k.replace(drive_way, card_way): v for k, v in m["files"].items()}
    write(w.studio / "manifest.json", m)
    code, out = w.sort()
    check("a photo with no date in such a folder is still called a photo when it is set aside",
          code == 0 and "1 photo or video clip with no date" in out and "1 file that is not a photo set aside" in out
          and len(read(w.studio / "sort-log.json").get("set_aside_undated") or []) == 1, f"exit {code}\n{out}")

    w = World(work, "t15-two").make_backup(shoots=(("Beach", 2),), folder=f"DCIM/{drive_way}")
    m = read(w.studio / "manifest.json")
    one = f"DCIM/{drive_way}/IMG_0001.JPG"
    m["files"][one.replace(drive_way, card_way)] = dict(m["files"][one], sha256="0" * 64)   # two entries, one spelling apart
    write(w.studio / "manifest.json", m)
    code, out = w.sort()
    log = read(w.studio / "sort-log.json") if (w.studio / "sort-log.json").exists() else {}
    check("stays the same: a name that is in the list as written is taken as written, never swapped for its other spelling",
          code == 0 and [x["sha256"] for x in log.get("moves", []) if x["from"] == one] == [w.bytes["IMG_0001.JPG"]], f"exit {code}\n{out}")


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


KEPT_BEFORE = ("sort-log.prev.json", "settle-log.prev.json", "manifest.prev.json")   # T19: the one thing new in a backup's records


def one_day(work, name, scripts, flow):
    w = World(work, name, scripts=scripts)
    said = flow(w)
    records = w.records if w.records.exists() else w.studio
    recs = {f: plain(read(records / f), w.base) for f in ("sort-log.json", "settle-log.json", "settled.json", "index.json",
                                                           "groups.json", "shoots.json", "manifest.json") if (records / f).exists()}
    tree = w.tree(hidden=True)
    return {"said": [(c, plain_text(o, w.base)) for c, o in said], "tree": [f for f in tree if Path(f).name not in KEPT_BEFORE],
            "new": sorted({Path(f).name for f in tree if Path(f).name in KEPT_BEFORE}), "records": recs}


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
        check("... and the only new files are the versions before of the Assistant's own records", a["new"] == []
              and set(b["new"]) <= set(KEPT_BEFORE) and "sort-log.prev.json" in b["new"], b["new"])


GROUPS = {"T24": t24, "T25": t25, "T26": t26, "T27": t27, "T49": t49, "N6": n6,
          "T19": t19, "T20": t20, "T21": t21, "D12": d12, "T2": t2, "T3": t3, "T15": t15, "same": same}


def main():
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    work = Path(tempfile.mkdtemp(prefix="drive-safety-sort-")).resolve()   # as the scripts spell it (a Mac's /var is /private/var)
    try:
        for name, group in GROUPS.items():
            if only and name.lower() != only.lower():
                continue
            group(work)
    finally:
        for dp, dn, fn in os.walk(work):    # a folder a check made read-only must not keep the scratch folder alive
            for d in dn:
                try:
                    os.chmod(Path(dp) / d, 0o755)
                except OSError:
                    pass
            if hasattr(os, "chflags"):      # nor a file a check locked (T2): the test's own scratch files only
                for f in fn:
                    try:
                        if os.lstat(Path(dp) / f).st_flags & LOCK:
                            os.chflags(Path(dp) / f, 0)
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
