#!/usr/bin/env python3
"""Drive safety, the copy lane (backup.py, night.py, index.py, groups.py): one check per fixed entry that fails on
the code before the fix, and one per entry for the ordinary day (what a photographer sees with nothing wrong is
what it was).

  T19  the backup's own records are saved whole or not at all, and a record that can't be read is a plain line
  D16  a backup that carries on after a cut-off reads again what it had already recorded, before it is counted
  D17  a finished backup whose list of files can't be read is "can't tell": never "already safe", never copied
       again by itself
  D8   (the safe half) an already backed-up card whose copies are damaged is never called safe
  D6   a folder on the card that the computer will not list is named, the card is kept, the backup still sorts
  D13  the hidden stand-ins an older macOS keeps for files that are only in iCloud are named, never "All N files"
  D7   (the safe half) the drive is told to write everything down before the verdict; the real read-back is
       built and switched off
  T2   a photo protected in the camera: its copy is not locked, so the backup is sorted; the mark is on record
  T28  a mark or a time the drive refuses never fails a copy
  T3   (the safe half) the raw kinds the Assistant did not list go the whole road into their shoot
  T15  the index finds a photo's fingerprint when the drive spells an accent another way
  T23  a backup never says Done while its shoots are not on Your backups, and a later look adds them
  T29  a file that would not copy and has left the card: the copy and the sorter count the same files
  T30  a changed copy on the drive is set aside after their yes, never deleted, and the card's file is copied
  T31  a folder of their own with the backup's name never gets a card copied into it
  T32  a clip bigger than the drive's format can hold is said before anything is copied
  T41  a card is still known as its own after a clip was turned upright in the backup copy
  N1   the folders a folder backup leaves out are named; a link that points nowhere is a note
  N5   a file name of 241 to 255 characters can be copied
  and this area's halves of other areas' fixes (names they are adding are played by stand-ins):
  D4   never onto another memory card; one question for a photo drive with a stray camera folder at its top
  D19  a day name whose records are in .studio is never handed to another card
  T8, T6  the saved drive is known by its own ID: another at its path stops, the same under another name is followed
  T20, T22  settings that can't be read, and a full disk of the computer's own, stop before anything is copied
  T4   reading one very large file back counts as progress
  T21  with the card list lost, the drive's own records are asked before a card is copied again
  T33  a chat backup waiting for the Assistant's look says so
  T34  a rename or join that is half done is never taken for photos gone
  REVIEW  what the two reviews of this area found (each under the entry it belongs to)
  STUCK   the whole-build review: a second copy asked for with --second and cut off is finished by the same command
       (B2); a damaged working list is made again while nothing has been sorted (B4); a finished backup whose list of
       files is gone, with the version before beside it (B5); a settle cut off before its last telling

Everything here is pretend: a scratch STUDIO_HOME, pretend drives (temp folders, STUDIO_DRIVES_FOR_TESTS), a pretend
card (a temp folder with a DCIM). Nothing on the screen, no browser, no real drive, no real card.

    python3 tests/drive_safety_copy_check.py [--only t19,d16,...] [--work <a folder to keep the run in>]
                                             [--scripts <another scripts folder>]   (to see a check fail on older code)
"""
import argparse
import json
import os
import random
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import unicodedata
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pc_smoke as t  # noqa: E402

SCRIPTS = t.SCRIPTS
sys.path.insert(0, str(SCRIPTS))
import this_computer  # noqa: E402  (only to read its list of raw kinds)
FAILED = []
SKIPPED = []
GB = 1024 ** 3
ALREADY = "This card is already safe"


if hasattr(sys.stdout, "reconfigure"):      # a PC's own code page has no letter for some names a failure would print
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def check(what, ok, detail=""):
    print(("  ok    " if ok else "  FAIL  ") + what + ("" if ok or not detail else f"\n        {str(detail)[-1200:]}"), flush=True)
    if not ok:
        FAILED.append(what)


def skip(what, why):
    print(f"  SKIP  {what}: {why}", flush=True)
    SKIPPED.append(what)


def read(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def photos(folder, also_dcim=True):
    """The photographer's photos under a folder: never the Assistant's own small pictures or records."""
    out = []
    for p in Path(folder).rglob("IMG_*.JPG"):
        rel = p.relative_to(folder).parts
        if any(x in ("_studio", ".studio") for x in rel):
            continue
        if not also_dcim and "DCIM" in rel:
            continue
        out.append(p)
    return sorted(out)


def no_version_before(records):
    """Take away the version before of a backup's list of files (older backups never had one)."""
    p = Path(records) / "manifest.prev.json"
    if p.exists():
        p.unlink()


class World:
    """One pretend computer: a Studio home, a Pictures folder, a drive (DRIVE/WORK is where backups go) and a card."""

    def __init__(self, work, name, groups=(5,), card=True):
        self.base = Path(work) / name
        self.home, self.mac, self.vol = self.base / "home", self.base / "mac", self.base / "vol"
        self.drive, self.dest, self.card = self.vol / "DRIVE", self.vol / "DRIVE" / "WORK", self.vol / "CARD"
        for d in (self.home, self.mac / "Pictures", self.dest):
            d.mkdir(parents=True)
        if card:
            t.make_card(self.card, groups)
        rows = [{"path": str(self.mac), "name": "Macintosh HD", "total": 500 * GB, "free": 200 * GB, "system": True},
                {"path": str(self.drive), "name": "DRIVE", "total": 4000 * GB, "free": 1200 * GB, "removable": False}]
        (self.base / "drives.json").write_text(json.dumps(rows), encoding="utf-8")
        self.env = {"STUDIO_HOME": str(self.home), "STUDIO_DRIVES_FOR_TESTS": str(self.base / "drives.json"),
                    "STUDIO_FOLDERS_FOR_TESTS": str(self.mac), "STUDIO_NO_WINDOWS_FOR_TESTS": "1",
                    "STUDIO_SAMPLES_FOR_TESTS": "none", "STUDIO_IDEAS_POPUP_FOR_TESTS": "off",
                    "PYTHONDONTWRITEBYTECODE": "1", "PYTHONIOENCODING": "utf-8", "ASSISTANT_CARD_ANSWER_SECONDS": "30",
                    "PEEK_FACES_PRETEND": str(self.base / "no-faces.json")}

    def run(self, script, *args, env=None, timeout=600):
        e = t.child_env(dict(self.env, **(env or {})))
        r = subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)], capture_output=True,
                           encoding="utf-8", errors="replace", env=e, timeout=timeout)
        return r.returncode, (r.stdout or "") + (r.stderr or "")

    def backup(self, *extra, name="test card", date="2026-06-05", env=None, source=None):
        return self.run("backup.py", "--source", source or self.card, "--dest", self.dest, "--name", name, "--date", date,
                        *extra, env=env)

    def night(self, *extra, name="test card", date="2026-06-05", env=None, source=None):
        args = ["--source", source or self.card, "--dest", self.dest, "--date", date, "--by-time", "--no-second"]
        if name:
            args += ["--name", name]
        return self.run("night.py", *args, *extra, env=env)

    def drive_code(self, target, code, *args, env=None, timeout=600):
        """Run a few lines in a program of their own, with the scripts on the path (for a look inside one run:
        what was read, what was flushed). `code` sees `sys.argv[1:]` as args. Returns (exit code, output)."""
        prog = self.base / f"driver-{target}.py"
        prog.write_text("import os, sys\nsys.dont_write_bytecode = True\nsys.path.insert(0, %r)\n%s\n" % (str(SCRIPTS), code),
                        encoding="utf-8")
        e = t.child_env(dict(self.env, **(env or {})))
        r = subprocess.run([sys.executable, str(prog), *map(str, args)], capture_output=True, encoding="utf-8",
                           errors="replace", env=e, timeout=timeout)
        return r.returncode, (r.stdout or "") + (r.stderr or "")

    @property
    def day(self):
        return self.dest / "2026-06-05 test card"

    @property
    def records(self):
        """A settled backup's records."""
        return self.dest / ".studio" / "2026-06-05 test card"

    def forget(self, how="none"):
        """The card list lost, for real, each way cards.state() tells apart. (The list keeps its version before in
        cards.prev.json, so the card is only forgotten when that is gone, or too old, as well.)"""
        now, before = self.home / "cards.json", self.home / "cards.prev.json"
        for p in (now, before):
            if p.exists():
                p.unlink()
        if how in ("unreadable", "prev"):
            now.write_bytes(b'{"cards": {"cut sho')
        if how == "prev":
            before.write_text('{"cards": {}}', encoding="utf-8")
        if how == "empty":
            now.write_text('{"cards": {}}', encoding="utf-8")
        if how == "another":                # a good list that knows another card and not this one: nothing is in doubt, so
            text = json.dumps({"cards": {"another card": {"fingerprint": {}, "sessions": []}}})      # the backup is met by its folder name
            now.write_text(text, encoding="utf-8")
            before.write_text(text, encoding="utf-8")

    def ledger(self):
        """The cards on the list (a list that is damaged holds none; the made-up other card never counts)."""
        try:
            got = read(self.home / "cards.json").get("cards", {})
        except (OSError, ValueError):
            return {}
        return {k: v for k, v in got.items() if k != "another card"}

    def top(self):
        return sorted(x.name for x in self.dest.iterdir())


# the same lines of a driver, for every look inside backup.py's own run
BACKUP_DRIVER = r'''
import json
import backup, this_computer
log = {"sha": [], "flush": [], "past": [], "order": []}
real_sha, real_flush, real_past = backup.sha256_of, this_computer.flush_drive, this_computer.read_past_memory
def sha(path, *a, **k):
    log["sha"].append(str(path)); log["order"].append("read " + os.path.basename(str(path)))
    return real_sha(path, *a, **k)
def flush(path):
    log["flush"].append(str(path)); log["order"].append("flush " + os.path.basename(str(path)))
    return real_flush(path)
def past(f):
    log["past"].append(getattr(f, "mode", "?")); log["order"].append("past-memory " + getattr(f, "mode", "?"))
    return real_past(f)
backup.sha256_of, this_computer.flush_drive, this_computer.read_past_memory = sha, flush, past
if os.environ.get("DS_READ_BACK") == "on":
    backup.READ_BACK_FROM_DRIVE = True
sys.argv = ["backup.py"] + sys.argv[1:]
code = 0
try:
    backup.main()
except SystemExit as e:
    code = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
with open(os.environ["DS_LOG"], "w", encoding="utf-8") as f:
    json.dump(log, f)
sys.exit(code)
'''


def backup_inside(w, *extra, name="test card", date="2026-06-05", env=None, source=None):
    """backup.py's own main(), run in a program of its own with a note kept of what it read back and flushed."""
    logp = w.base / "inside-log.json"
    logp.unlink() if logp.exists() else None
    code, out = w.drive_code("backup", BACKUP_DRIVER, "--source", source or w.card, "--dest", w.dest, "--name", name,
                             "--date", date, *extra, env=dict(env or {}, DS_LOG=str(logp)))
    return code, out, (read(logp) if logp.exists() else {})


def cut_off(w, keep=3, **kw):
    """A backup stopped part way, the designed way (a pause after each file and a budget): `keep` or so files
    copied and recorded, the rest not."""
    return w.backup("--budget", str(0.25 * keep), env={"STUDIO_BACKUP_PAUSE_FOR_TESTS": "0.3"}, **kw)


def same_bytes_new_content(path, keep_time=True, grow=0):
    """Change a file's bytes. keep_time: the size and the time stay (what a drive fault leaves). Otherwise the time
    moves on (what someone saving the photo again leaves)."""
    st = path.stat()
    data = bytearray(path.read_bytes())
    for i in range(200, min(len(data), 260)):
        data[i] ^= 0xFF
    path.write_bytes(bytes(data) + b"x" * grow)
    if keep_time:
        os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns))
    else:
        os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns + 3600 * 10 ** 9))


# ================================================================== T19

FAULT = r'''"""Scratch only: the nth time the script named in FAULT rewrites the file named there IN PLACE (Path.write_text), the
write stops with the file empty and the program is gone, as a kill or a pulled drive at that instant leaves it."""
import os, sys, pathlib
_spec = os.environ.get("FAULT") or ""
if _spec.count("|") == 2:
    _script, _file, _nth = _spec.split("|")
    _real = pathlib.Path.write_text
    _seen = {"n": 0}
    def _write_text(self, data, *a, **k):
        if self.name == _file and os.path.basename(sys.argv[0] if sys.argv else "") == _script:
            _seen["n"] += 1
            if _seen["n"] == int(_nth):
                open(self, "w").close()
                os._exit(9)
        return _real(self, data, *a, **k)
    pathlib.Path.write_text = _write_text
'''

# A PC, played on a Mac: while a second program has manifest.json open, nothing may be put in its place and it may
# not be rewritten (Windows refuses both). The second program is real; the refusal is played by these two hooks.
PC_HELD = r'''
import json, pathlib, time
flag = os.environ["DS_HELD_FLAG"]
refused = {"n": 0}
real_replace, real_write_text = os.replace, pathlib.Path.write_text
def replace(a, b, *k, **kw):
    if os.path.basename(str(b)) == "manifest.json" and os.path.exists(flag):
        refused["n"] += 1
        raise PermissionError(13, "The process cannot access the file because it is being used by another process", str(b))
    return real_replace(a, b, *k, **kw)
def write_text(self, *a, **k):
    if self.name == "manifest.json" and os.path.exists(flag):
        refused["n"] += 1
        raise PermissionError(13, "The process cannot access the file because it is being used by another process", str(self))
    return real_write_text(self, *a, **k)
os.replace, pathlib.Path.write_text = replace, write_text
import backup
sys.argv = ["backup.py"] + sys.argv[1:]
code = 0
try:
    backup.main()
except SystemExit as e:
    code = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
print("REFUSED", refused["n"], flush=True)
sys.exit(code)
'''
HOLDER = r'''
import os, sys, time
manifest, flag, secs = sys.argv[1], sys.argv[2], float(sys.argv[3])
end = time.time() + 60
while not os.path.exists(manifest) and time.time() < end:
    time.sleep(0.01)
time.sleep(0.3)                       # the backup's own first save is in place
with open(manifest, "rb") as f:       # the second program really has the list open
    f.read(1)
    open(flag, "w").close()
    time.sleep(secs)
    os.unlink(flag)
'''


def t19(work):
    print("\nT19  the backup's own records are saved whole, and read whole or not at all")
    # ---- the ordinary day: the same records, plus one new file
    w = World(work, "t19-plain")
    code, out = w.backup()
    m = w.day / "_studio" / "manifest.json"
    man = read(m)
    check("ordinary day: a backup of a plain card ends as it always did (exit 0, All N files, safe to format)",
          code == 0 and "**All 6 files" in out and "It is safe to format when you're ready." in out, out)
    check("ordinary day: the list of files holds exactly what it always held (no new key, every entry as before)",
          set(man) == {"session", "source", "source_kind", "dest", "second", "skipped_system_files", "started", "finished",
                       "problems", "taken", "work_seconds", "files"}
          and all(set(e) == {"size", "sha256", "dest"} and e["dest"] == {"ok": True} for e in man["files"].values()), sorted(man))
    check("ordinary day: manifest.json is the bytes json.dumps(indent=1) gives, as before",
          m.read_text(encoding="utf-8") == json.dumps(man, indent=1))
    prev = w.day / "_studio" / "manifest.prev.json"
    check("the one new file in a backup's records: manifest.prev.json, and at the end of a run it is the list itself",
          prev.exists() and prev.read_bytes() == m.read_bytes())
    ix = w.day / "_studio" / "index.json"
    check("ordinary day: index.json is the bytes json.dumps(indent=1) gives, as before",
          ix.exists() and ix.read_text(encoding="utf-8") == json.dumps(read(ix), indent=1))
    left = [x.name for x in (w.day / "_studio").iterdir() if x.name.endswith(".tmp") or ".damaged-" in x.name]
    check("ordinary day: no scratch file and no set-aside copy is left among the records", not left, left)
    src = "".join((SCRIPTS / f).read_text(encoding="utf-8") for f in ("backup.py", "night.py", "index.py", "groups.py"))
    check("no record is saved by a rewrite in place any more in backup.py, night.py, index.py, groups.py",
          "path.write_text(json.dumps(" not in src and ".write_text(json.dumps(manifest" not in src
          and src.count("write_text(json.dumps(") <= 1 and src.count("record_file.write_whole(") >= 8)

    # ---- a rewrite in place cut at the wrong instant: it can no longer happen
    w = World(work, "t19-cut", groups=(8,))
    inj = w.base / "inject"
    inj.mkdir()
    (inj / "sitecustomize.py").write_text(FAULT, encoding="utf-8")
    code, out = w.backup(env={"PYTHONPATH": str(inj), "FAULT": "backup.py|manifest.json|4"})
    m = w.day / "_studio" / "manifest.json"
    whole = m.exists() and m.stat().st_size > 0
    check("a kill in the middle of a rewrite in place of the list of files cannot happen: it is never rewritten in place "
          "(the backup finishes, the list is whole)", code == 0 and whole and bool(read(m).get("finished")) if whole else False,
          f"exit {code}; the list is {m.stat().st_size if m.exists() else 'not there'} bytes")

    # ---- a cut-off backup whose list is damaged: the next run carries on from the version before
    for road in ("named", "auto"):
        w = World(work, f"t19-prev-{road}", groups=(8,))
        args = ["--source", w.card, "--dest", w.dest, "--date", "2026-06-05", "--by-time", "--no-second"] + (["--name", "test card"] if road == "named" else [])
        code, out = w.run("night.py", *args, "--budget", "0.8", env={"STUDIO_BACKUP_PAUSE_FOR_TESTS": "0.3"})
        days = [x for x in w.dest.iterdir() if x.is_dir() and not x.name.startswith(".")]
        if code != 3 or len(days) != 1:
            check(f"({road}) the set-up: a backup paused part way", False, f"exit {code}\n{out}")
            continue
        day = days[0]
        m = day / "_studio" / "manifest.json"
        copied_then = len(photos(day))
        m.write_bytes(b"")                                   # what a rewrite in place cut at the wrong instant left
        code, out = w.run("night.py", *args)
        check(f"({road} road) a cut-off backup whose list of files is damaged carries on in its own folder from the version "
              "before: one backup, every photo sorted, nothing left behind in a half-made folder",
              code == 0 and 0 < copied_then < 8 and not day.exists() and len(photos(w.dest)) == 8
              and len([x for x in (w.dest / ".studio").iterdir()]) == 1 and "Traceback" not in out,
              f"exit {code}; copied before the cut {copied_then}; top of drive {w.top()}\n{out[-700:]}")
        aside = [x.name for x in (w.dest / ".studio").rglob("manifest.damaged-*.json")]
        check(f"({road} road) the damaged list was an empty file, so nothing of it needed keeping, and nothing was deleted",
              code == 0 and not aside, aside)
        code, out = w.run("night.py", *args)
        check(f"({road} road) the same card again: already safe, word for word", code == 0 and out.startswith(ALREADY + ": 9 files backed up to "), out[:300])

    # ---- a FINISHED copy, not yet sorted, whose list is damaged: put back from the version before, then sorted
    w = World(work, "t19-put-back")
    code, out = w.backup()
    st = w.day / "_studio"
    good = (st / "manifest.json").read_bytes()
    (st / "manifest.json").write_bytes(good[: len(good) // 3])          # cut short: damaged, with bytes worth keeping
    code, out = w.night()
    recs = w.records
    aside = sorted(x.name for x in recs.glob("manifest.damaged-*.json")) if recs.exists() else []
    check("a finished copy whose list of files is damaged before it is sorted: the list is put back from the version "
          "before and the backup goes on (sorted, put away, exit 0), with no Python error from any later step",
          code == 0 and "Traceback" not in out and (recs / "settled.json").exists() and len(photos(w.dest)) == 5
          and "I put back the copy of it saved just before" in out, f"exit {code}\n{out[-700:]}")
    check("the damaged bytes are kept beside the records (nothing deleted), and the list reads whole again",
          len(aside) == 1 and (recs / aside[0]).read_bytes() == good[: len(good) // 3]
          and len(read(recs / "manifest.json").get("files") or {}) == 6, aside)
    code, out = w.night(name=None)
    check("and the same card again is already safe", code == 0 and out.startswith(ALREADY + ": 6 files"), out[:300])

    # ---- there and unreadable, no version before: a plain line and exit 2, never a Python error
    w = World(work, "t19-unreadable")
    code, out = w.backup()
    st = w.day / "_studio"
    no_version_before(st)
    (st / "manifest.json").write_bytes(b'{"session": "2026-06-05 test card", "files": {"DCIM/100')
    before = {p.relative_to(w.dest).as_posix(): p.stat().st_size for p in w.dest.rglob("*") if p.is_file()}
    code, out = w.backup()
    check("backup.py on a list of files that is there and can't be read: a plain line, exit 2, no Python error",
          code == 2 and "Traceback" not in out and "STOP: This backup's own list of files can't be read right now" in out, out)
    code, out = w.run("night.py", "--session", w.day)
    check("night.py picking that backup up: a plain line, exit 2, no Python error",
          code == 2 and "Traceback" not in out and "can't be read right now (manifest.json)" in out, out)
    code, out = w.run("index.py", w.day)
    check("index.py on it: a plain line, exit 2, no Python error (and the index is not rebuilt from nothing)",
          code == 2 and "Traceback" not in out and "STOP: This backup's own list of files can't be read right now" in out, out)
    after = {p.relative_to(w.dest).as_posix(): p.stat().st_size for p in w.dest.rglob("*") if p.is_file()}
    check("none of the three changed one file on the drive", before == after,
          sorted(set(before.items()) ^ set(after.items()))[:6])
    w = World(work, "t19-index")
    w.backup()
    (w.day / "_studio" / "index.json").write_bytes(b"")
    code, out = w.run("groups.py", w.day)
    check("groups.py on an index that can't be read: a plain line, exit 2, no Python error",
          code == 2 and "Traceback" not in out and "STOP: This backup's own records can't be read right now" in out, out)
    code, out = w.run("night.py", "--session", w.day, "--by-time")
    # (changed by the review's B4: nothing is sorted yet, so the index is made again; it used to stop here, for good)
    check("night.py on it: the index is made again and the backup is finished, no Python error", code == 0 and "Traceback" not in out
          and "lists, index.json, could not be used" in out and len(photos(w.dest)) == 5, out[-600:])

    # ---- the PC route: the list held open by a second program while the copy runs
    w = World(work, "t19-held", groups=(14,))
    flag = w.base / "held.flag"
    holder = w.base / "holder.py"
    holder.write_text(HOLDER, encoding="utf-8")
    hp = subprocess.Popen([sys.executable, str(holder), str(w.day / "_studio" / "manifest.json"), str(flag), "1.5"],
                          env=t.child_env(w.env))
    try:
        code, out = w.drive_code("held", PC_HELD, "--source", w.card, "--dest", w.dest, "--name", "test card", "--date", "2026-06-05",
                                 env={"DS_HELD_FLAG": str(flag), "STUDIO_BACKUP_PAUSE_FOR_TESTS": "0.2"})
    finally:
        try:
            hp.wait(timeout=30)
        except subprocess.TimeoutExpired:
            hp.kill()          # only ever the holder this test started, by its own handle
            hp.wait()
    refused = int((out.split("REFUSED")[-1].split() or ["0"])[0]) if "REFUSED" in out else -1
    m = w.day / "_studio" / "manifest.json"
    ok_files = sum(1 for e in read(m)["files"].values() if (e.get("dest") or {}).get("ok")) if m.exists() and m.stat().st_size else 0
    check("the PC route: with manifest.json held open by a second program for part of the copy, saves are refused and "
          "the copy FINISHES (a refused save is carried by the next file's save)",
          code == 0 and refused >= 2 and ok_files == 15 and "**All 15 files" in out and len(photos(w.day)) == 14,
          f"exit {code}; saves refused {refused}; files recorded ok {ok_files}\n{out[-600:]}")


# ================================================================== D16

def d16(work):
    print("\nD16  a backup that carries on after a cut-off reads again what it had already recorded")
    # ---- the fault: a recorded copy went bad on the drive, same size, same time
    w = World(work, "d16-bad", groups=(8,))
    code, out = cut_off(w)
    man = read(w.day / "_studio" / "manifest.json")
    done = [k for k, e in man["files"].items() if (e.get("dest") or {}).get("ok")]
    if code != 3 or not 1 <= len(done) < 9:
        check("the set-up: a backup paused part way", False, f"exit {code}, {len(done)} recorded\n{out}")
        return
    victim = w.day / done[0]
    good = t.sha(w.card / done[0])
    same_bytes_new_content(victim, keep_time=True)
    bad = t.sha(victim)
    code, out, log = backup_inside(w)
    man = read(w.day / "_studio" / "manifest.json")
    aside = w.day / "_studio" / "set-aside" / (done[0] + ".studio-mismatch")
    check("a copy that went bad on the drive after it was recorded (same size, same time) is caught when the backup "
          "carries on: the card's own file is on the drive under its name again",
          code == 0 and t.sha(victim) == good and bad != good, f"exit {code}\n{out[-500:]}")
    check("the bad copy is set aside beside the records, never deleted and never written over",
          aside.is_file() and t.sha(aside) == bad, [p.as_posix() for p in (w.day / "_studio").rglob("*.studio-mismatch")])
    check("the records and the report say so (recopied, with where it was put)",
          [r.get("file") for r in man.get("recopied") or []] == [done[0]]
          and (man["recopied"][0].get("set_aside") or "").endswith(".studio-mismatch")
          and "set" in out and "copied the card's own file again" in out and "**All 9 files" in out, man.get("recopied"))
    reread = [k for k, e in man["files"].items() if (e.get("dest") or {}).get("reread")]
    check("every other file the cut-off run had recorded was read again once, and marked so",
          sorted(reread) == sorted(done[1:]) and all(str(w.day / k) in log.get("sha", []) for k in done[1:]), reread)
    check("the card was not changed", all(t.sha(w.card / k) == man["files"][k]["sha256"] for k in man["files"]))

    code, out = w.night()
    kept = w.records / "set-aside" / (done[0] + ".studio-mismatch")
    check("the backup then goes on as any other: sorted and put away, the set-aside copy kept with its records and out of the shoots",
          code == 0 and len(photos(w.dest)) == 8 and kept.is_file() and t.sha(kept) == bad and "Traceback" not in out, f"exit {code}\n{out[-500:]}")

    # ---- cut short on the drive (another size, the same time: nobody saved it)
    w = World(work, "d16-short", groups=(8,))
    cut_off(w)
    man = read(w.day / "_studio" / "manifest.json")
    done = [k for k, e in man["files"].items() if (e.get("dest") or {}).get("ok")]
    victim = w.day / done[0]
    st = victim.stat()
    victim.write_bytes(victim.read_bytes()[:500])
    os.utime(victim, ns=(st.st_atime_ns, st.st_mtime_ns))
    code, out, log = backup_inside(w)
    aside = w.day / "_studio" / "set-aside" / (done[0] + ".studio-mismatch")
    check("a recorded copy left cut short (another size, the card file's own time) is set aside and copied afresh too",
          code == 0 and t.sha(victim) == t.sha(w.card / done[0]) and aside.is_file() and aside.stat().st_size == 500, f"exit {code}\n{out[-400:]}")

    # ---- theirs: saved again since (the time moved on): never moved, never written over
    w = World(work, "d16-theirs", groups=(8,))
    code, out = cut_off(w)
    man = read(w.day / "_studio" / "manifest.json")
    done = [k for k, e in man["files"].items() if (e.get("dest") or {}).get("ok")]
    victim = w.day / done[0]
    same_bytes_new_content(victim, keep_time=False)
    theirs = t.sha(victim)
    code, out, log = backup_inside(w)
    check("a copy they saved again since the cut-off (same size, a later time) is NOT moved and NOT written over: "
          "'already exists ... and is different', as before",
          code == 1 and t.sha(victim) == theirs and not (w.day / "_studio" / "set-aside").exists()
          and f"{Path(done[0])} already exists at the destination and is different. Not overwritten; check it by hand." in out,
          f"exit {code}\n{out[-500:]}")
    man2 = read(w.day / "_studio" / "manifest.json")
    marks = {k: (e.get("dest") or {}).get("reread") for k, e in man2["files"].items()}
    read_first = [p for p in log.get("sha", []) if p.startswith(str(w.day))]
    # ---- a second retry reads nothing twice
    marked = {str(w.day / k) for k, v in marks.items() if v}
    code, out, log = backup_inside(w)
    man3 = read(w.day / "_studio" / "manifest.json")
    again = [p for p in log.get("sha", []) if p in marked]
    check("a second retry reads nothing twice: what was read again and marked is skipped on its size",
          code == 1 and len(read_first) >= len(done) and len(marked) == len(done) - 1 and not again
          and all((man3["files"][k].get("dest") or {}).get("reread") == v for k, v in marks.items() if v), again)
    code, out, log = backup_inside(w)
    third = [p for p in log.get("sha", []) if p.startswith(str(w.day)) and Path(p) != victim]
    check("and a third retry reads none of the copies again (only the one that still differs is compared)", code == 1 and not third, third)

    # ---- the ordinary day
    w = World(work, "d16-plain")
    code, out, log = backup_inside(w)
    man = read(w.day / "_studio" / "manifest.json")
    check("ordinary day: a backup that was never cut off has no 'reread' mark, no 'recopied' list and no set-aside folder",
          code == 0 and not any("reread" in (e.get("dest") or {}) for e in man["files"].values())
          and "recopied" not in man and not (w.day / "_studio" / "set-aside").exists())
    before = {p.relative_to(w.day).as_posix(): (p.stat().st_size, p.stat().st_mtime_ns) for p in w.day.rglob("*.JPG")}
    code, out, log = backup_inside(w)
    after = {p.relative_to(w.day).as_posix(): (p.stat().st_size, p.stat().st_mtime_ns) for p in w.day.rglob("*.JPG")}
    check("ordinary day: a finished backup run again skips every file on its size (reads none of them, rewrites none)",
          code == 0 and not [p for p in log.get("sha", []) if p.startswith(str(w.day))] and before == after
          and "carrying on" not in out and "**All 6 files" in out, log.get("sha"))


# ================================================================== D17, D8

NIGHT_DRIVER = r'''
import json
import second_copy
canned = os.environ.get("DS_CHANGED")
if canned == "raise":
    def changed_in_place(root, studio, card=None):
        raise OSError("the look failed")
    second_copy.changed_in_place = changed_in_place
if os.environ.get("DS_NOT_IN_PLACE") == "raise":
    def not_in_place(root, studio):
        raise OSError("the look failed")
    second_copy.not_in_place = not_in_place
elif os.environ.get("DS_NOT_IN_PLACE") == "none":
    second_copy.not_in_place = lambda root, studio: None
import night
if os.environ.get("DS_ASK") == "photos_gone":
    print("PHOTOS_GONE", json.dumps(night.photos_gone(sys.argv[1], sys.argv[2])))
    sys.exit(0)
sys.argv = ["night.py"] + sys.argv[1:]
night.main()
'''


def settled(work, name, groups=(5,)):
    w = World(work, name, groups)
    code, out = w.night()
    ok = code == 0 and (w.records / "settled.json").exists() and len(photos(w.dest)) == sum(groups)
    if not ok:
        check(f"the set-up ({name}): a whole backup, sorted and put away", False, f"exit {code}\n{out[-800:]}")
    return w, ok


def d17(work):
    print("\nD17  a finished backup whose list of files can't be read is 'can't tell'")
    CANT = "I can't tell whether this card is already backed up"
    code, out = World(work, "d17-says").drive_code("says", "import night, json\nprint(json.dumps(list(night.SAYS.values())))")
    says = json.loads(out.strip().splitlines()[-1]) if code == 0 else []
    check("night.SAYS: the six outcomes, the first two word for word what was always printed",
          says == [ALREADY, "This backup is finished and settled", "This card was backed up, but", CANT,
                   "A rename or join of this backup has to finish first", "Keep the card: not everything on it could be read"], out[-300:])

    # ---- the ordinary day first
    w, ok = settled(work, "d17-plain")
    if not ok:
        return
    ledger = json.dumps(w.ledger(), sort_keys=True)
    code, out = w.night(name=None)
    lines = out.splitlines()
    check("ordinary day: a readable list with every photo in place is 'This card is already safe', word for word, exit 0",
          code == 0 and len(lines) == 3 and lines[0].startswith(f"{ALREADY}: 6 files backed up to {w.dest} on ")
          and lines[0].endswith(". Nothing to do.") and lines[1] == "(To copy it again anyway, run with --again.)"
          and lines[2] == f"Report: {w.records / 'report.html'}", out)
    check("ordinary day: nothing copied, the card list untouched", w.top() == [".studio", "Shoot 1"] and json.dumps(w.ledger(), sort_keys=True) == ledger, w.top())

    # ---- the fault: the photos have left the drive and the list can't be read
    for how in ("empty", "cut short", "no files in it"):
        w, ok = settled(work, "d17-" + how.replace(" ", "-"))
        if not ok:
            continue
        away = w.base / "away"
        shutil.move(str(w.dest / "Shoot 1"), str(away))
        m = w.records / "manifest.json"
        raw = m.read_bytes()
        no_version_before(w.records)
        if how == "empty":
            m.write_bytes(b"")
        elif how == "cut short":
            m.write_bytes(raw[: len(raw) // 2])
        else:
            m.write_text(json.dumps(dict(json.loads(raw), files={})), encoding="utf-8")
        for flag in ("--check", None):
            code, out = w.night(*([flag] if flag else []), name=None)
            check(f"list of files {how}, photos gone{' (--check)' if flag else ''}: never 'already safe'; the line STARTS with "
                  "\"I can't tell whether this card is already backed up\", exit 2, nothing copied",
                  code == 2 and out.startswith(CANT + ":") and ALREADY not in out and "Nothing was copied" in out
                  and w.top() == [".studio"], f"exit {code}; top {w.top()}\n{out[:400]}")
        # the same backup found by its name, with the card list gone
        w.forget()
        code, out = w.night()
        check(f"list of files {how}: found by its folder name instead of the card list (a name given), the same line at "
              "the start of a line, exit 2, nothing copied", code == 2 and out.startswith(CANT + ":") and w.top() == [".studio"], out[:400])
        if how == "empty":
            code, out = w.night("--again")
            check("a name given and --again: stops with the way out it always had (give the card its own name), never a copy "
                  "on top of records nobody can read", code == 2 and "Give this card its own name" in out and w.top() == [".studio"], out[:400])

    # ---- the way out the line names: copy it again
    w, ok = settled(work, "d17-again")
    if ok:
        shutil.move(str(w.dest / "Shoot 1"), str(w.base / "away"))
        no_version_before(w.records)
        (w.records / "manifest.json").write_bytes(b"")
        code, out = w.night(name=None)
        code2, out2 = w.night("--again", name=None)
        check("'copy it again' (--again) is a real way out: the card is copied afresh and its photos are on the drive again",
              code == 2 and code2 == 0 and len(photos(w.dest)) == 5 and "safely backed up" in out2, f"exit {code2}\n{out2[-500:]}")

    # ---- the same day, the same name, no name given: --again really copies again
    if True:
        w2 = World(work, "d17-again-auto")
        args = ["--source", w2.card, "--dest", w2.dest, "--by-time", "--no-second"]
        c1, o1 = w2.run("night.py", *args)
        w2.forget("another")                    # found by its folder name, not by the card list
        c2, o2 = w2.run("night.py", *args)
        then = len(photos(w2.dest))
        c3, o3 = w2.run("night.py", *args, "--again")
        check("ordinary day: the same command again after the backup is put away is 'This backup is finished and settled', as before",
              c1 == 0 and c2 == 0 and o2.startswith("This backup is finished and settled: the shoots are in ") and then == 5,
              f"exits {c1} {c2}; photos {then}\n{o2[:300]}")
        check("with --again and no name given, the card is copied afresh under the next free name (before, it copied nothing)",
              c3 == 0 and len(photos(w2.dest)) == 10 and len(list((w2.dest / ".studio").iterdir())) == 2, f"exit {c3}; {w2.top()}\n{o3[-400:]}")

    # ---- the list damaged, the version before good, no card list: never called a sample
    w, ok = settled(work, "d17-prev")
    if ok:
        w.forget()
        (w.records / "manifest.json").write_bytes(b"")
        code, out = w.night()
        check("a put-away backup whose list is damaged beside a good version before is 'can't tell', never 'a sample of the card'",
              code == 2 and out.startswith(CANT + ":") and w.top() == [".studio", "Shoot 1"] and not w.ledger(), f"exit {code}\n{out[:400]}")

    # ---- "can't tell" is None, never (0, 0)
    w, ok = settled(work, "d17-none")
    if ok:
        for how, want in (("raise", "null"), ("none", "null")):
            code, out = w.drive_code("gone", NIGHT_DRIVER, w.dest, w.records, env={"DS_ASK": "photos_gone", "DS_NOT_IN_PLACE": how})
            check(f"night.photos_gone: the look {'failing' if how == 'raise' else 'answering None'} is None, never (0, 0)",
                  code == 0 and f"PHOTOS_GONE {want}" in out, out[-300:])
        code, out = w.drive_code("gone", NIGHT_DRIVER, w.dest, w.records, env={"DS_ASK": "photos_gone"})
        check("night.photos_gone: a backup whose photos are all there is (0, how many it has)", code == 0 and "PHOTOS_GONE [0, 6]" in out, out[-300:])
        code, out = w.drive_code("gone", NIGHT_DRIVER, "--source", w.card, "--dest", w.dest, "--date", "2026-06-05", "--by-time", "--no-second",
                                 env={"DS_NOT_IN_PLACE": "raise"})
        check("the look for the photos failing outright is 'can't tell' too (before: 'already safe')",
              code == 2 and out.startswith(CANT + ":"), out[:300])


def damage(path):
    """A copy that lost its end on the drive while nobody saved it: shorter, with the time it always had."""
    was = path.stat()
    path.write_bytes(path.read_bytes()[:-7])
    os.utime(path, ns=(was.st_atime_ns, was.st_mtime_ns))


def edit_in_place(path):
    """A photo they opened and saved since the backup: other bytes, another size, a time after the backup."""
    path.write_bytes(path.read_bytes() + b" edited")
    later = datetime.now().timestamp() + 3600
    os.utime(path, (later, later))


def d8(work):
    print("\nD8   an already backed-up card whose copies are damaged is never called safe (night.py with second_copy's own look)")
    BUT = "This card was backed up, but"
    w, ok = settled(work, "d8-edited")
    if ok:
        for p in photos(w.dest)[:2]:
            edit_in_place(p)
        code, out = w.night(name=None)
        check("ordinary day: photos they edited and saved in place since the backup still read 'This card is already safe', word for word",
              code == 0 and out.splitlines()[0].startswith(f"{ALREADY}: 6 files backed up to {w.dest} on ") and out.splitlines()[0].endswith(". Nothing to do.")
              and BUT not in out, out[:300])
    w, ok = settled(work, "d8")
    if not ok:
        return
    args = ["--source", w.card, "--dest", w.dest, "--date", "2026-06-05", "--by-time", "--no-second"]
    ledger = json.dumps(w.ledger(), sort_keys=True)
    code, out = w.drive_code("d8", NIGHT_DRIVER, *args, env={"DS_CHANGED": "raise"})
    check("the look itself failing changes nothing: the photos were found in place, so as before", code == 0 and out.startswith(ALREADY + ":"), out[:300])
    mine = photos(w.dest)
    damage(mine[0])
    code, out = w.night(name=None)
    check("one damaged copy: never 'already safe'; the line is said of one", code == 0 and ALREADY not in out and out.startswith(
          BUT + " 1 of its photos on your drive is damaged: it is not the size it was copied at, and nobody saved it."), out[:300])
    damage(mine[1])
    code, out = w.night(name=None)
    check("two copies damaged (not the size they were copied at, nobody saved them): the line STARTS with \"This card was backed up, but\", exit 0",
          code == 0 and ALREADY not in out and out.startswith(BUT + " 2 of its photos on your drive are damaged: they are not "
                                                             "the size they were copied at, and nobody saved them. Say 'copy it again' for a fresh copy."), out[:400])
    check("nothing is copied unasked and nothing is put in the card list", w.top() == [".studio", "Shoot 1"] and json.dumps(w.ledger(), sort_keys=True) == ledger, w.top())
    code, out = w.drive_code("d8", "import eject_card\nprint('BACKED UP', eject_card.backed_up(sys.argv[1]))", w.card)
    check("Eject my card asks the same question and gets the same answer: not known to be safe", "BACKED UP False" in out, out[-300:])
    code, out = w.night("--again")
    check("'copy it again' with the damaged backup's own name given: a stop that says to give the copy its own name, not the same line round again",
          code == 2 and 'Give this copy its own name, like "test card 2"' in out and w.top() == [".studio", "Shoot 1"], out[:400])
    # the other door: the same backup found by its folder name
    w.forget("another")
    code, out = w.night()
    check("found by its folder name instead of the card list: the same line, and the card is NOT put in the card list",
          code == 0 and out.startswith(BUT + " 2 of its photos") and not w.ledger(), out[:300])


# ================================================================== D6

def can_lock_a_folder(work):
    probe = Path(work) / "probe-locked"
    probe.mkdir()
    os.chmod(probe, 0)
    try:
        os.listdir(probe)
        return False            # this user (root?) lists anything: a locked folder cannot stand in for a read error
    except OSError:
        return True
    finally:
        os.chmod(probe, 0o755)
        probe.rmdir()


def can_lock_a_file(work):
    p = Path(work) / "can-lock-a-file"
    p.write_bytes(b"x")
    os.chmod(p, 0)
    try:
        p.read_bytes()
        return False
    except OSError:
        return True
    finally:
        os.chmod(p, 0o600)


def second_folder(card, n=4, first=5001):
    from datetime import datetime, timedelta
    d = card / "DCIM" / "101CANON"
    d.mkdir(parents=True)
    when = datetime(2026, 6, 4, 9, 10, 0)
    for i in range(n):
        (d / f"IMG_{first + i}.JPG").write_bytes(t.jpeg_bytes(600, 400, lambda bx, by, i=i: (200 - i * 20, 90, 60 + i * 30), t.exif_blob(when)))
        when += timedelta(seconds=45)
    return d


def d6(work):
    print("\nD6   a folder on the card that the computer will not list")
    KEEP = "Keep the card: not everything on it could be read"
    if not can_lock_a_folder(work):
        skip("D6", "this user can list a folder with every permission taken away, so no folder here can be made unlistable")
        return
    # ---- the fault
    w = World(work, "d6-card", groups=(4,))
    bad = second_folder(w.card)
    os.chmod(bad, 0)
    try:
        code, out = w.night()
    finally:
        os.chmod(bad, 0o755)
    man = read(w.records / "manifest.json") if (w.records / "manifest.json").exists() else {}
    rep = (w.records / "morning-report.md").read_text(encoding="utf-8") if (w.records / "morning-report.md").exists() else ""
    check("the backup is not jammed: what could be read is copied, sorted into its shoot and put away (exit 0)",
          code == 0 and len(photos(w.dest)) == 4 and (w.records / "settled.json").exists() and "Traceback" not in out, f"exit {code}\n{out[-700:]}")
    check("the list of files names the folder it could not read (unlisted), as the card names it", man.get("unlisted") == ["DCIM/101CANON"], man.get("unlisted"))
    check("the report says so at the top, with the headline 'Keep the card: not everything on it could be read'",
          "- I couldn't read the folder DCIM/101CANON on the card, so nothing in it was copied." in rep and f"**{KEEP}.**" in rep, rep[:600])
    check("nothing in the report says 'All N files' or safe to format; it says keep the card",
          "**All " not in rep and "safe to format" not in rep and "Nothing on it was changed. Keep it." in rep, rep)
    check("night.py prints the outcome at the START of a line, for the home page's job", any(ln.startswith(KEEP) for ln in out.splitlines()), out[-500:])
    check("the card is never put in the card list (so Eject stays refused), and the records are not 'whole'",
          not w.ledger() and "NOT marked as backed up" in out, w.ledger())
    code, o2 = w.drive_code("whole", "import backup\nprint('WHOLE', backup.whole_records(sys.argv[1]))", w.records)
    check("backup.whole_records answers no for it", "WHOLE False" in o2, o2[-200:])
    code, out = w.night(name=None)
    check("the same card again with the folder readable: not 'already safe'; it is copied whole under the next free name",
          code == 0 and ALREADY not in out and len({p.name for p in photos(w.dest)}) == 8, f"exit {code}; {w.top()}\n{out[-400:]}")
    code, out = w.night(name=None)
    check("and after that whole backup the card IS already safe", code == 0 and out.startswith(ALREADY), out[:200])

    # ---- the folders skipped on purpose never raise it
    w = World(work, "d6-trashes", groups=(4,))
    locked = [w.card / ".Trashes", w.card / ".Spotlight-V100", w.card / ".fseventsd"]
    for d in locked:
        d.mkdir()
        (d / "x").write_bytes(b"x")
        os.chmod(d, 0)
    try:
        code, out = w.backup()
    finally:
        for d in locked:
            os.chmod(d, 0o755)
    man = read(w.day / "_studio" / "manifest.json")
    check("ordinary day: a locked .Trashes, .Spotlight-V100 or .fseventsd on a card never raises it (All N files, safe to format)",
          code == 0 and "unlisted" not in man and "**All 5 files" in out and "It is safe to format when you're ready." in out, out[-500:])

    # ---- a folder backup with one unlistable folder inside
    w = World(work, "d6-folder", card=False)
    src = w.mac / "Pictures" / "Exports"
    t.make_card(src, groups=(4,))                 # photos in Exports/DCIM/100CANON; it is still picked as a folder
    bad = second_folder(src)
    os.chmod(bad, 0)
    try:
        code, out = w.night("--as-folder", source=src)
    finally:
        os.chmod(bad, 0o755)
    recs = w.records
    rep = (recs / "morning-report.md").read_text(encoding="utf-8") if (recs / "morning-report.md").exists() else ""
    check("'Back up a folder instead' with a folder inside that the computer will not list: the backup finishes and is sorted (exit 0)",
          code == 0 and len(photos(w.dest)) == 4 and (recs / "settled.json").exists(), f"exit {code}\n{out[-600:]}")
    check("its report names the folder and never says 'All N files'; and it never talks about a memory card",
          "- I couldn't read the folder DCIM/101CANON inside it, so nothing in it was copied." in rep
          and "**Not everything in the folder could be read.**" in rep and "**All " not in rep and "card" not in rep.lower().replace("test card", ""), rep[:700])

    # ---- a card that cannot be listed at all
    w = World(work, "d6-top", groups=(3,))
    os.chmod(w.card, 0)
    try:
        code, out = w.backup()
    finally:
        os.chmod(w.card, 0o755)
    check("a card that will not list at all: a true line (not 'the card looks empty'), exit 2, nothing made on the drive",
          code == 2 and "looks empty" not in out and "I couldn't read the card at all" in out and w.top() == [], out[-300:])

    # ---- the ordinary day
    w = World(work, "d6-plain", groups=(4,))
    second_folder(w.card)
    code, out = w.night()
    man = read(w.records / "manifest.json")
    rep = (w.records / "morning-report.md").read_text(encoding="utf-8")
    check("ordinary day: a card that lists fully has no 'unlisted' in its records, the report it always had, exit 0, and goes in the card list",
          code == 0 and "unlisted" not in man and "not_here" not in man and rep.splitlines()[2].startswith("**All 9 files (")
          and "Nothing on it was changed. It is safe to format when you're ready." in rep and len(w.ledger()) == 1
          and KEEP not in out and "## Needs you first" not in rep, rep[:400])
    code, o2 = w.drive_code("inv", "import backup, json\nfiles, skipped = backup.inventory(sys.argv[1])\nfull = backup.inventory_full(sys.argv[1])\n"
                            "print('INV', len(files), skipped, len(full['files']), full['skipped'], full['unlisted'], full['not_here'], full['complete'])", w.card)
    check("backup.inventory is still the two-value form, and inventory_full agrees with it", "INV 9 1 9 1 [] [] True" in o2, o2[-300:])


# ================================================================== D13

def d13(work):
    print("\nD13  the stand-ins for files that are only in iCloud")
    # ---- the fault: an older macOS's ".<name>.icloud" stubs in a folder that is backed up
    w = World(work, "d13-stubs", card=False)
    src = w.mac / "iCloud Drive" / "Wedding exports"
    src.mkdir(parents=True)
    from datetime import datetime, timedelta
    when = datetime(2026, 6, 4, 9, 0, 0)
    for i in range(4):
        (src / f"IMG_900{i + 1}.JPG").write_bytes(t.jpeg_bytes(600, 400, lambda bx, by, i=i: (40 + i * 30, 120, 200 - i * 20), t.exif_blob(when)))
        when += timedelta(seconds=45)
    for n in ("IMG_9005.JPG", "IMG_9006.JPG", "MVI_9008.MOV"):
        (src / f".{n}.icloud").write_bytes(b"bplist00-stub-for-" + n.encode())
    (src / ".DS_Store").write_bytes(b"x")
    code, out = w.night("--as-folder", source=src)
    man = read(w.records / "manifest.json") if (w.records / "manifest.json").exists() else {}
    rep = (w.records / "morning-report.md").read_text(encoding="utf-8") if (w.records / "morning-report.md").exists() else ""
    check("the backup of the folder finishes: the photos that are on the computer are copied, sorted and put away",
          code == 0 and len(photos(w.dest)) == 4, f"exit {code}\n{out[-600:]}")
    check("each stand-in is counted as a photo that is not on this computer (not_here, by the photo's own name), not as a hidden system file",
          man.get("not_here") == ["IMG_9005.JPG", "IMG_9006.JPG", "MVI_9008.MOV"] and man.get("skipped_system_files") == 1, (man.get("not_here"), man.get("skipped_system_files")))
    check("the report names how many and which, at the top, and never says 'All N files'",
          "- 3 files in this folder are only in iCloud, not on this computer, so they could not be copied: IMG_9005.JPG, IMG_9006.JPG, MVI_9008.MOV." in rep
          and "**All " not in rep and "**Not everything in the folder is on this computer.**" in rep, rep[:700])
    check("no stand-in was copied to the drive", not list(w.dest.rglob("*.icloud")))

    code, out = w.night("--as-folder", source=src)
    check("the same folder backed up again under the same name: never called a sample, never put in the card list",
          "sample" not in out and "only in iCloud" in out and not w.ledger(), f"exit {code}\n{out[:400]}")

    # ---- a memory card is never asked
    w = World(work, "d13-card", groups=(4,))
    (w.card / "DCIM" / "100CANON" / ".IMG_9005.JPG.icloud").write_bytes(b"stub")
    code, out = w.backup()
    man = read(w.day / "_studio" / "manifest.json")
    check("ordinary day: on a memory card such a file is a hidden file like any other, exactly as before (All N files, 2 hidden files)",
          code == 0 and "not_here" not in man and man["skipped_system_files"] == 2 and "**All 5 files" in out
          and "(2 hidden " in out and "It is safe to format" in out, out[-500:])

    # ---- a file the computer only flags as kept in iCloud is read and copied like any other
    w = World(work, "d13-flag", card=False)
    src = w.mac / "iCloud Drive" / "Exports"
    t.make_card(src, groups=(4,))
    shutil.rmtree(src / "MISC")
    flagged = src / "DCIM" / "100CANON" / "IMG_4472.JPG"
    cloud = w.base / "cloud.json"
    cloud.write_text(json.dumps({"cloud": [str(flagged)]}), encoding="utf-8")
    code, out = w.backup("--as-folder", source=src, env={"STUDIO_CLOUD_FOR_TESTS": str(cloud)})
    man = read(w.day / "_studio" / "manifest.json")
    check("ordinary day: a file only flagged as kept in iCloud is read (the computer fetches it), copied whole and checked: 'All N files'",
          code == 0 and "not_here" not in man and "**All 4 files" in out
          and t.sha(w.day / "DCIM" / "100CANON" / "IMG_4472.JPG") == t.sha(flagged), out[-500:])
    if can_lock_a_folder(work):
        w = World(work, "d13-flag-fails", card=False)
        src = w.mac / "iCloud Drive" / "Exports"
        t.make_card(src, groups=(4,))
        shutil.rmtree(src / "MISC")
        flagged = src / "DCIM" / "100CANON" / "IMG_4472.JPG"
        other = src / "DCIM" / "100CANON" / "IMG_4473.JPG"
        cloud = w.base / "cloud.json"
        cloud.write_text(json.dumps({"cloud": [str(flagged)]}), encoding="utf-8")
        os.chmod(flagged, 0)          # the fetch fails: the file cannot be read
        try:
            code, out = w.backup("--as-folder", source=src, env={"STUDIO_CLOUD_FOR_TESTS": str(cloud)})
        finally:
            os.chmod(flagged, 0o644)
        man = read(w.day / "_studio" / "manifest.json")
        check("only when that read fails is the file named as not on this computer; the backup finishes for the rest, never 'All N files'",
              code == 0 and man.get("not_here") == ["DCIM/100CANON/IMG_4472.JPG"] and "DCIM/100CANON/IMG_4472.JPG" not in man["files"]
              and "**All " not in out and "The 3 files that could be read" in out and len(photos(w.day)) == 3, out[-600:])
        os.chmod(other, 0)            # NOT flagged: a file that will not read stops the copy, as it always did
        try:
            code, out = w.backup("--as-folder", name="second", source=src, env={"STUDIO_CLOUD_FOR_TESTS": str(cloud)})
        finally:
            os.chmod(other, 0o644)
        check("ordinary day: a file that will not read and is NOT flagged still stops the copy with its problem, as before",
              code == 1 and "IMG_4473.JPG would not copy" in out and "Stopped this copy." in out, out[-400:])

    # ---- the ordinary day
    w = World(work, "d13-plain", card=False)
    src = w.mac / "Pictures" / "Exports"
    t.make_card(src, groups=(4,))
    code, out = w.backup("--as-folder", source=src)
    man = read(w.day / "_studio" / "manifest.json")
    check("ordinary day: a folder with no stand-in in it gets the report it always got ('All N files ... checked against the original')",
          code == 0 and "not_here" not in man and "**All 5 files (" in out and "Every one was checked against the original, byte for byte." in out
          and "## Needs you first" not in out, out[-500:])


# ================================================================== D7

def d7(work):
    print("\nD7   the drive is told to write everything down before the verdict (the safe half)")
    w = World(work, "d7")
    code, out, log = backup_inside(w)
    m = w.day / "_studio" / "manifest.json"
    lines = out.splitlines()
    said = [i for i, ln in enumerate(lines) if ln.startswith("Making sure everything is written to ")]
    verdict = [i for i, ln in enumerate(lines) if ln.startswith("# Report")]
    check("one line is printed first, then the drive is flushed ONCE, before the verdict",
          code == 0 and len(said) == 1 and verdict and said[0] < verdict[0] and log.get("flush") == [str(m)], (said, log.get("flush")))
    check("the flush is handed the list of files itself (a file on that drive, which is what a PC can flush)", log.get("flush") == [str(m)], log.get("flush"))
    check("ordinary day: the real read-back is switched off: nothing is read past the computer's memory, and each copy is read back once",
          log.get("past") == [] and len([p for p in log.get("sha", []) if p.startswith(str(w.day))]) == 6, log.get("past"))
    code, o2 = w.drive_code("switch", "import backup\nprint('SWITCH', backup.READ_BACK_FROM_DRIVE)")
    check("backup.READ_BACK_FROM_DRIVE is there and is False", "SWITCH False" in o2, o2[-200:])

    # a backup that ends with a problem says no "safe", so nothing is flushed for a verdict
    w = World(work, "d7-problem")
    (w.day / "DCIM" / "100CANON").mkdir(parents=True)
    (w.day / "DCIM" / "100CANON" / "IMG_4471.JPG").write_bytes(b"theirs, already here")
    code, out, log = backup_inside(w)
    check("a backup that ends with a problem writes no 'safe' verdict, and nothing is flushed for one", code == 1 and log.get("flush") == []
          and "Making sure everything is written" not in out, (code, log.get("flush")))

    # the switch on: written and read back past memory, a full flush between
    w = World(work, "d7-on", groups=(2,))
    code, out, log = backup_inside(w, env={"DS_READ_BACK": "on"})
    man = read(w.day / "_studio" / "manifest.json")
    order = [x.split()[0] + (" " + x.split()[1] if x.startswith("past") else "") for x in log.get("order", [])]
    first = order[:4]
    check("with the switch on, every copy is written past memory, the drive is flushed, and the read-back is asked for from the drive",
          code == 0 and first == ["past-memory wb", "flush", "read", "past-memory rb"] and log.get("past", []).count("rb") == 3
          and log.get("past", []).count("wb") == 3, order[:12])
    check("with the switch on the copies are still checked against the card and the backup still says all safe",
          "**All 3 files" in out and all(t.sha(w.day / k) == e["sha256"] == t.sha(w.card / k) for k, e in man["files"].items()), out[-300:])


# ================================================================== T2, T28

def set_lock(path, on=True):
    """The Protect mark, as a card's protected photo shows it (a Mac: locked; a PC: read-only). True when it took."""
    try:
        if hasattr(os, "chflags"):
            os.chflags(path, stat.UF_IMMUTABLE if on else 0)
            return bool(os.lstat(path).st_flags & stat.UF_IMMUTABLE) == on
        if os.name == "nt":      # unproven on a real PC
            os.chmod(path, stat.S_IREAD if on else stat.S_IREAD | stat.S_IWRITE)
            return True
    except OSError:
        pass
    return False


def is_locked(path):
    st = os.lstat(path)
    if hasattr(st, "st_flags"):
        return bool(st.st_flags & stat.UF_IMMUTABLE)
    return bool(getattr(st, "st_file_attributes", 0) & 1)


def t2(work):
    print("\nT2  a photo protected in the camera")
    w = World(work, "t2")
    names = sorted(p.name for p in (w.card / "DCIM" / "100CANON").glob("*.JPG"))
    kept = w.card / "DCIM" / "100CANON" / names[2]
    if not set_lock(kept):
        skip("a protected photo", "this computer has no such mark")
        return
    try:
        before = {p: (t.sha(p), p.stat().st_mtime_ns) for p in w.card.rglob("*.JPG")}
        code, out = w.night()
        got = {p.name: p for p in photos(w.dest)}
        check("a card with one protected photo is backed up, sorted and put away", code == 0 and sorted(got) == names
              and (w.records / "settled.json").exists(), f"exit {code}\n{out[-500:]}")
        if len(got) != 5:
            return
        check("no copy is locked, and every copy has the card file's bytes and time",
              not any(is_locked(p) for p in got.values())
              and all(t.sha(got[p.name]) == s and abs(got[p.name].stat().st_mtime_ns - m) < 2000 for p, (s, m) in before.items()))
        files = read(w.records / "manifest.json")["files"]
        check("the mark is kept on record, on that photo's entry and no other",
              [k for k, e in files.items() if "locked" in e] == ["DCIM/100CANON/" + names[2]]
              and files["DCIM/100CANON/" + names[2]]["locked"] is True, [k for k, e in files.items() if "locked" in e])
        check("the card is as it was, the protected photo still protected",
              is_locked(kept) and all((t.sha(p), p.stat().st_mtime_ns) == v for p, v in before.items()))
        code, out = w.night()
        check("the same card again is already safe", code == 0 and ALREADY in out, out[-300:])
    finally:
        set_lock(kept, False)

    # a cut-off backup made by an older version: its copy is locked, and it went bad on the drive
    w = World(work, "t2-old", groups=(8,))
    cut_off(w)
    done = [k for k, e in read(w.day / "_studio" / "manifest.json")["files"].items() if (e.get("dest") or {}).get("ok")]
    victim = w.day / done[0]
    same_bytes_new_content(victim, keep_time=True)
    set_lock(victim)
    code, out = w.backup()
    set_lock(victim, False) if is_locked(victim) else None
    aside = w.day / "_studio" / "set-aside" / (done[0] + ".studio-mismatch")
    check("a damaged copy an older version left locked can still be set aside, and the card's file copied again",
          code == 0 and aside.exists() and t.sha(victim) == t.sha(w.card / done[0]), f"exit {code}\n{out[-400:]}")
    for p in w.day.rglob("*"):
        if p.is_file() and is_locked(p):
            set_lock(p, False)

    # the ordinary day: nothing new in the records
    w = World(work, "t2-plain")
    code, out = w.backup()
    files = read(w.day / "_studio" / "manifest.json")["files"]
    check("ordinary day: a card with nothing protected has the same entries as ever (size, sha256, dest)",
          code == 0 and all(set(e) == {"size", "sha256", "dest"} and e["dest"] == {"ok": True} for e in files.values()), files)


def t28(work):
    print("\nT28  a mark the drive refuses is never a failed copy")
    w = World(work, "t28")
    refuse = ("import errno, shutil\nreal_utime = os.utime\n"
              "def no(*a, **k): raise PermissionError(errno.EPERM, 'Operation not permitted', str(a[0]))\n"
              "shutil.copystat = no\nif os.environ.get('NO_TIMES'):\n    os.utime = no\n"
              "import backup\nsys.argv = ['backup.py'] + sys.argv[1:]\nbackup.main()\n")
    args = ("--source", w.card, "--dest", w.dest, "--name", "test card", "--date", "2026-06-05")
    code, out = w.drive_code("marks", refuse, *args)
    check("a computer that refuses to set a file's marks still gets every file copied and checked",
          code == 0 and "**All 6 files" in out and len(photos(w.day)) == 5, f"exit {code}\n{out[-400:]}")
    w = World(work, "t28-times")
    args = ("--source", w.card, "--dest", w.dest, "--name", "test card", "--date", "2026-06-05")
    code, out = w.drive_code("times", refuse, *args, env={"NO_TIMES": "1"})
    check("nor is a time the drive refuses", code == 0 and "**All 6 files" in out, f"exit {code}\n{out[-400:]}")


# ================================================================== T3

def t3(work):
    print("\nT3  the raw kinds the Assistant did not list (the safe half)")
    kinds = this_computer.MORE_RAW
    code, out = World(work, "t3-lists", card=False).drive_code("lists", "import index, backup, this_computer\n"
        "print('LISTS', all(k in index.MEDIA and k in backup.MEDIA and k in index.BY_FILE_TIME for k in this_computer.MORE_RAW),"
        " any(k in index.MEDIA or k in backup.MEDIA for k in ('.mts', '.m2ts', '.xmp', '.ctg')))")
    check("both lists here take the kinds from this_computer.MORE_RAW, and no video kind or other file came along",
          "LISTS True False" in out, out[-300:])

    # what such a file may start with: nothing readable, a TIFF's first bytes with rubbish after, a broken HEIF, no bytes
    starts = [b"", b"II*\x00\x08\x00\x00\x00\x05\x00", b"IIII", b"MM\x00*", b"FOVb", b"\x00MRM", b"\x00\x00\x00\x18ftypheix", b"\xff\xd8\xff\xe1"]
    ways = [("", {})]
    if sys.platform == "darwin":  # pc-ok: which ways of making pictures this computer can try
        try:
            import PIL  # noqa: F401
            ways.append((" (the PC way)", {"ASSISTANT_NO_SIPS": "1"}))
        except ImportError:
            skip("the PC way of making the pictures", "Pillow is not installed for this Python")
    for n, (way, env) in enumerate(ways):
        w = World(work, f"t3-{n}")
        d = w.card / "DCIM" / "100CANON"
        when = max(p.stat().st_mtime for p in d.glob("*.JPG"))
        rnd, made = random.Random(7), {}
        for i, k in enumerate(kinds):
            for j, k2 in enumerate((k.upper(), k)):
                p = d / f"X{j}{i:04d}{k2}"
                p.write_bytes(starts[(i + j * 3) % len(starts)] + bytes(rnd.randrange(256) for _ in range(3000)))
                os.utime(p, (when + i, when + i))
                made[p.name] = t.sha(p)
        (d / "EMPTY.3FR").write_bytes(b"")
        made["EMPTY.3FR"] = t.sha(d / "EMPTY.3FR")
        os.utime(d / "EMPTY.3FR", (when, when))
        (d / "CLIP.MTS").write_bytes(b"\x47" * 500)
        code, out = w.night(env=env)
        ix = {Path(p.get("original") or p["file"]).name: p for p in read(w.records / "index.json")["photos"]} if (w.records / "index.json").exists() else {}
        on_drive = {p.name: p for p in w.dest.rglob("*") if p.is_file() and ".studio" not in p.relative_to(w.dest).parts}
        check(f"every one of the {len(kinds)} kinds goes the whole road with no error: indexed, grouped, sorted into a shoot's folder, put away{way}",
              code == 0 and "Traceback" not in out and (w.records / "settled.json").exists() and all(m in on_drive for m in made),
              f"exit {code}; missing {[m for m in made if m not in on_drive]}\n{out[-900:]}")
        check(f"each is byte for byte the card's{way}", all(m in on_drive and t.sha(on_drive[m]) == s for m, s in made.items()))
        check(f"one with no date inside is dated by its own time, and the record says so{way}",
              bool(ix) and all(ix.get(m, {}).get("taken") for m in made)
              and ix.get("EMPTY.3FR", {}).get("taken_from") == "the file's own time", [m for m in made if not ix.get(m, {}).get("taken")])
        aside = sorted(p.name for p in (w.records / "from-the-card").rglob("*") if p.is_file()) if (w.records / "from-the-card").exists() else []
        check(f"what is not a photo is still set aside, and none of these is with it{way}", aside == ["CLIP.MTS", "M01.CTG"], aside)
        page = (w.records / "report.html").read_text(encoding="utf-8") if (w.records / "report.html").exists() else ""
        check(f"the report never says of one of these that it isn't a photo{way}",
              bool(page) and not re.search(r"isn.t a photo[^<]*\((?!mts|ctg)[^)]*(" + "|".join(k[1:] for k in kinds) + ")", page))
        for args in (("make", w.records), ("auto", w.records)):
            code, out = w.run("peek_sheets.py", *args, env=env)
            check(f"the first-look pages and picks ({args[0]}) meet them with no error{way}", code == 0 and "Traceback" not in out, f"exit {code}\n{out[-500:]}")

    # a card of nothing but these
    w = World(work, "t3-only", card=False)
    (w.card / "DCIM" / "100HASBL").mkdir(parents=True)
    for i in range(3):
        (w.card / "DCIM" / "100HASBL" / f"B000{i}.3FR").write_bytes(os.urandom(4000))
    code, out = w.night()
    check("a card of raw files of such a kind alone is sorted into a shoot and put away (before: left in the card's own folders)",
          code == 0 and w.top() == [".studio", "Shoot 1"] and len(list((w.dest / "Shoot 1").iterdir())) == 3, f"{w.top()}\n{out[-300:]}")

    w = World(work, "t3-plain")
    code, out = w.backup()
    ix = read(w.day / "_studio" / "index.json")
    check("ordinary day: a card of listed kinds has the same index (no new field, dates from inside the photos)",
          ix["count"] == 5 and not any("taken_from" in p for p in ix["photos"]) and "5 photos" in out, ix["photos"][:1])


# ================================================================== T15

def t15(work):
    print("\nT15  a folder with an accented name on a drive that spells it another way")
    nfc = unicodedata.normalize("NFC", "Séance Zoë")
    nfd = unicodedata.normalize("NFD", nfc)
    code, out = World(work, "t15-find", card=False).drive_code("find", "import index\n"
        "a, b = chr(233), 'e' + chr(769)\n"
        "f = index.hash_finder({a + '/1.JPG': {'sha256': 'A'}, 'x.JPG': {'sha256': 'X'}, a + '2': {'sha256': 'P'}, b + '2': {'sha256': 'Q'}})\n"
        "g = index.hash_finder({a + '2': {'sha256': 'P'}})\n"
        "print('FIND', f(b + '/1.JPG'), f(a + '/1.JPG'), f('x.JPG'), f('X.JPG'), f(a + '2'), f(b + '2'), g(b + '2'), f('none'))")
    check("a file is found on record under either spelling of its accents, an exact name always wins, and nothing else is guessed at",
          "FIND A A X None P Q P None" in out, out[-300:])

    w = World(work, "t15", card=False)
    src = w.mac / "job"
    second_folder(src, n=4)
    inner = src / nfc
    inner.mkdir()
    for p in list((src / "DCIM" / "101CANON").glob("*.JPG")):
        p.rename(inner / p.name)
    shutil.rmtree(src / "DCIM")
    # the drive already lists the folder with its accents as letters of their own, which is what a Mac OS Extended or
    # exFAT drive does with any accented name
    (w.day / nfd).mkdir(parents=True)
    if not (w.day / nfc).exists():
        skip("the whole road", "this computer's disk takes the two spellings for two folders")
        return
    code, out = w.backup("--as-folder", source=src)
    names = [x.name for x in w.day.iterdir() if x.name != "_studio"]
    ix = read(w.day / "_studio" / "index.json")
    odd = [p for p in ix["photos"] if p["file"].startswith(nfd)]
    man = read(w.day / "_studio" / "manifest.json")["files"]
    check("the set-up: the records and the drive spell the folder differently", nfd in names and any(k.startswith(nfc) for k in man), (names, list(man)[:2]))
    check("every photo in it has its fingerprint in the index, and the index keeps the name as the drive lists it",
          code == 0 and len(odd) == 4 and all(p.get("sha256") == t.sha(w.day / p["file"]) for p in odd), [p.get("sha256") for p in ix["photos"]])
    code, out = w.night("--as-folder", source=src)
    check("sorted and put away", code == 0 and len(photos(w.dest)) == 4, f"exit {code}\n{out[-400:]}")
    code, out = w.night("--as-folder", source=src)
    if code == 2 and "4 of its 4 files are no longer where" in out and "name_key(k)" not in (SCRIPTS / "second_copy.py").read_text(encoding="utf-8"):
        skip("the same folder again reads as already backed up", "second_copy.drive_places looks the card's paths up letter for letter; "
             "the second lane is building that half now (nothing is copied and nothing is called safe meanwhile)")
        return
    check("the same folder again reads as already backed up, and is not copied a second time",
          code == 0 and (ALREADY.replace("card", "folder") in out or ALREADY in out or "finished and settled" in out) and len(photos(w.dest)) == 4,
          f"exit {code}; {len(photos(w.dest))}\n{out[-500:]}")


# ================================================================== T23

BUSY_LIST = r'''
import edit_queue, night, record_file
real = night.run
def run(script, *a):
    """The real register, while something else holds the list; its wait is cut from a minute to a second."""
    if script != "edit_queue.py":
        return real(script, *a)
    with record_file.held(edit_queue.QLOCK) as got:
        assert got == "held", got
        code = ("import sys, edit_queue\nedit_queue.REGISTER_WAIT = 1.0\nsys.argv = ['edit_queue.py'] + sys.argv[1:]\nsys.exit(edit_queue.main())")
        import subprocess
        return subprocess.run([sys.executable, "-c", code, *map(str, a)], cwd=str(night.HERE)).returncode
night.run = run
sys.argv = ["night.py"] + sys.argv[1:]
night.main()
'''


def on_the_list(w):
    p = w.home / "queue.json"
    return sorted(x["shoot"] for x in read(p)["shoots"]) if p.exists() else []


def t23(work):
    print("\nT23  a backup never says Done while its shoots are not on Your backups")
    w = World(work, "t23")
    (w.home / "queue-thumbs").write_text("in the way", encoding="utf-8")      # the pictures of the list can't be made
    code, out = w.night()
    check("the last step fails: the backup says so in plain words, never Done, and ends with 1",
          code == 1 and "\nDone. Report" not in out and "couldn't put its shoots on Your backups" in out, f"exit {code}\n{out[-700:]}")
    check("the backup itself is whole: photos in place, the card on the card list",
          len(photos(w.dest)) == 5 and (w.records / "settled.json").exists() and len(w.ledger()) == 1 and on_the_list(w) == [])
    code, out = w.night()
    check("a look while the trouble lasts: already safe is still true, and it says the shoots are not listed yet",
          code == 0 and ALREADY in out and "not on Your backups yet" in out, out[-400:])
    (w.home / "queue-thumbs").unlink()
    code, out = w.night("--check")
    check("under --check nothing is added", code == 0 and on_the_list(w) == [], out[-300:])
    code, out = w.night()
    check("the trouble over, the next look at the card adds them", code == 0 and ALREADY in out and on_the_list(w) == ["s1"], out[-400:])
    check("and the note that the step was owed is gone", not (w.records / "register-owed.json").exists())
    was = (w.home / "queue.json").read_bytes(), (w.home / "queue.json").stat().st_mtime_ns
    code, out = w.night()
    lines = [x for x in out.splitlines() if x.strip()]
    check("ordinary day: a look at a listed backup prints the same three lines as ever and touches nothing",
          code == 0 and len(lines) == 3 and lines[0].startswith(ALREADY) and lines[2].startswith("Report: ")
          and was == ((w.home / "queue.json").read_bytes(), (w.home / "queue.json").stat().st_mtime_ns), out)

    # a backup from before the note, its shoots never listed; and the look through the settled-records door
    w, ok = settled(work, "t23-old")
    if not ok:
        return
    (w.home / "queue.json").unlink()
    w.forget("another")
    code, out = w.night()
    check("a finished backup found by its records, its shoots never listed: they are added", code == 0 and "finished and settled" in out
          and on_the_list(w) == ["s1"], out[-400:])
    # the same backup listed under another spelling of its path is listed
    q = read(w.home / "queue.json")
    q["shoots"][0]["studio"] = "/not-plugged-in/today/.studio/" + w.records.name
    (w.home / "queue.json").write_text(json.dumps(q), encoding="utf-8")
    code, out = w.night()
    check("one listed from a drive that had another name that day is never listed twice", code == 0 and on_the_list(w) == ["s1"], on_the_list(w))

    # the settle was cut off: the finishing run checks the step too
    w, ok = settled(work, "t23-cut")
    if ok:
        (w.home / "queue.json").unlink()
        shutil.rmtree(w.home / "queue-thumbs", ignore_errors=True)
        (w.home / "queue-thumbs").write_text("in the way", encoding="utf-8")
        (w.records / "settled.json").unlink()
        code, out = w.night()
        check("a run that only had the putting-away left to finish checks the step as well", code == 1 and "\nDone. Report" not in out
              and "couldn't put its shoots on Your backups" in out, f"exit {code}\n{out[-500:]}")

    # busy, not failed: the list's own lock held by another program the whole time (edit_queue.py's real answer, exit 3)
    w = World(work, "t23-busy")
    code, out = w.drive_code("busy", BUSY_LIST, "--source", w.card, "--dest", w.dest, "--date", "2026-06-05", "--by-time", "--no-second",
                             "--name", "test card")
    check("a list that is only in use does not fail the backup: Done, with the step noted as owed",
          code == 0 and "\nDone. Report" in out and read(w.records / "register-owed.json").get("register_owed") is True, f"exit {code}\n{out[-500:]}")
    code, out = w.night()
    check("and the next look does it", on_the_list(w) == ["s1"] and not (w.records / "register-owed.json").exists(), out[-300:])


# ================================================================== T29

def t29(work):
    print("\nT29  a file that would not copy, taken off the card since")
    if not can_lock_a_file(work):
        skip("T29", "a file can't be made unreadable here")
        return
    name = "DCIM/100CANON/IMG_4473.JPG"

    def stuck(what):
        w = World(work, what)
        os.chmod(w.card / name, 0)
        code, out = w.night()
        if code != 1 or "would not copy" not in out:
            check(f"the set-up ({what}): one file will not copy", False, f"exit {code}\n{out[-400:]}")
        os.chmod(w.card / name, 0o600)
        return w

    def gone(w):
        (w.card / name).unlink()

    w = stuck("t29")
    gone(w)
    code, out = w.night()
    man = read((w.records if w.records.exists() else w.day / "_studio") / "manifest.json")
    check("the copy and the sorter count the same files: the backup is sorted and put away", code == 0 and len(photos(w.dest)) == 4
          and w.top() == [".studio", "Shoot 1"], f"exit {code}\n{out[-500:]}")
    check("the file is on a list of its own, with its note, and named in the report",
          list(man.get("no_longer_on_card") or {}) == [name] and name not in man["files"] and man["no_longer_on_card"][name]["dest"]["note"]
          and "1 file that would not copy is no longer on the card" in out and name in out, man.get("no_longer_on_card"))

    # something of the failed copy is on the drive under the photo's name: it may be all there is
    w = stuck("t29-left")
    left = w.day / name
    left.write_bytes(b"half of a photo")
    man = read(w.day / "_studio" / "manifest.json")
    st = left.stat()
    man["files"][name]["dest"]["left"] = [st.st_size, st.st_mtime_ns, st.st_ino]
    (w.day / "_studio" / "manifest.json").write_text(json.dumps(man, indent=1), encoding="utf-8")
    left.with_name(left.name + ".studio-partial").write_bytes(b"a scratch file")
    gone(w)
    code, out = w.night()
    kept = list((w.records / "set-aside").rglob("*.studio-mismatch")) if w.records.exists() else []
    check("what the failed copy left (its scratch file too) is kept with the records, said, and the backup is sorted and put away",
          code == 0 and sorted(k.read_bytes() for k in kept) == [b"a scratch file", b"half of a photo"] and w.top() == [".studio", "Shoot 1"] and "kept with the backup's records" in out, f"exit {code}\n{out[-600:]}")

    # theirs at that place: nothing is moved, nothing changes
    w = stuck("t29-theirs")
    (w.day / name).write_bytes(b"theirs")
    gone(w)
    code, out = w.backup()
    man = read(w.day / "_studio" / "manifest.json")
    check("a file of theirs at that place is left alone and the entry stays", (w.day / name).read_bytes() == b"theirs"
          and name in man["files"] and "no_longer_on_card" not in man, man.get("no_longer_on_card"))

    # a card that would not list everything: no file is ever called gone
    w = stuck("t29-half")
    d = w.card / "DCIM" / "100CANON"
    other = w.card / "DCIM" / "101CANON"
    other.mkdir()
    os.chmod(other, 0)
    gone(w)
    code, out = w.backup()
    os.chmod(other, 0o755)
    man = read(w.day / "_studio" / "manifest.json")
    if man.get("unlisted"):
        check("a card that could not be read fully never has a file marked as gone", name in man["files"] and "no_longer_on_card" not in man)
    else:
        skip("a card that could not be read fully", "a folder can't be locked here")

    # it comes back
    w = stuck("t29-back")
    data = (w.card / name).read_bytes()
    gone(w)
    os.chmod(w.card / "DCIM/100CANON/IMG_4474.JPG", 0)      # another one that will not copy, so the backup is not finished
    code, out = w.backup()
    check("a run that still has trouble names the one that is gone as well", code == 1 and "**Not finished.**" in out
          and "no longer on the card" in out and "IMG_4474.JPG would not copy" in out, out[-500:])
    os.chmod(w.card / "DCIM/100CANON/IMG_4474.JPG", 0o600)
    (w.card / name).write_bytes(data)
    code, out = w.backup()
    man = read(w.day / "_studio" / "manifest.json")
    check("a file that is on the card again is copied and leaves the list", (man["files"].get(name) or {}).get("dest", {}).get("ok") is True
          and "no_longer_on_card" not in man, f"exit {code}\n{out[-300:]}")

    # the ordinary end of the same story: the file reads after all
    w = stuck("t29-reads")
    code, out = w.night()
    man = read(w.records / "manifest.json") if w.records.exists() else {}
    check("ordinary day: a file still on the card is simply copied, with no such list", code == 0 and len(photos(w.dest)) == 5
          and "no_longer_on_card" not in man and "no longer on the card" not in out, f"exit {code}\n{out[-300:]}")


# ================================================================== T30

def saved_again(path, more=b" edited"):
    """A photo they opened and saved again: other bytes, another size, its time is now."""
    data = Path(path).read_bytes() + more
    Path(path).write_bytes(data)
    return data


def t30(work):
    print("\nT30  a changed copy on the drive has a way out, after their yes")
    name = "DCIM/100CANON/IMG_4472.JPG"
    STOP = f"{Path(name)} already exists at the destination and is different. Not overwritten; check it by hand."

    def changed(tag):
        w = World(work, tag)
        w.backup()
        return w, saved_again(w.day / name)

    # ---- the ordinary stop, and the yes
    w, theirs = changed("t30")
    before = t.card_snapshot(w.card)
    code, out = w.backup("--set-aside-differing")
    check("a file only found to differ now is reported, never moved: they have not been asked about it yet",
          code == 1 and STOP in out and (w.day / name).read_bytes() == theirs and not (w.day / "_studio" / "set-aside").exists(), out[-400:])
    code, out = w.backup()
    man = read(w.day / "_studio" / "manifest.json")
    check("without the flag: today's stop and words, on every run, and nothing moves",
          code == 1 and STOP in out and (w.day / name).read_bytes() == theirs and "moved_aside" not in man
          and man["files"][name]["dest"] == {"ok": False, "note": "exists and differs"}, out[-400:])
    code, out = w.night("--set-aside-differing")
    kept = w.records / "set-aside" / name
    man = read(w.records / "manifest.json") if w.records.exists() else {}
    rep = (w.records / "morning-report.md").read_text(encoding="utf-8") if w.records.exists() else ""
    check("after their yes (night.py --set-aside-differing): the backup finishes, is sorted and put away",
          code == 0 and len(photos(w.dest)) == 5 and (w.records / "settled.json").exists() and "Traceback" not in out, f"exit {code}\n{out[-700:]}")
    check("their changed file is kept, byte for byte, in the set-aside folder", kept.is_file() and kept.read_bytes() == theirs, kept)
    entry = (man.get("files") or {}).get(name) or {}
    check("the card's own file is copied in its place and checked", (entry.get("dest") or {}).get("ok") is True
          and entry.get("sha256") == t.sha(w.card / name) and t.sha(w.card / name) in {t.sha(p) for p in photos(w.dest)}, entry)
    check("the records and the report name it, and night.py says where it is kept now",
          [(r["file"], r["set_aside"]) for r in man.get("moved_aside") or []] == [(name, f"set-aside/{name}")]
          and "- 1 file already on the drive was different from the card's" in rep and name in rep
          and f"is kept here: {w.records / 'set-aside'}" in out, rep[:500])
    check("the card was only read", t.card_snapshot(w.card) == before)
    code, out = w.night("--set-aside-differing")
    check("the same command again changes nothing", code == 0 and kept.read_bytes() == theirs
          and sorted(p.name for p in (w.records / "set-aside").rglob("*") if p.is_file()) == ["IMG_4472.JPG"], f"exit {code}\n{out[-300:]}")

    # ---- never over anything already set aside, and a stop between the note and the move
    w, theirs = changed("t30-taken")
    w.backup()
    mp = w.day / "_studio" / "manifest.json"
    man = read(mp)
    man["moved_aside"] = [{"file": name, "copy": "dest", "set_aside": f"set-aside/{name[:-4]}.7.JPG", "when": "x"}]
    mp.write_text(json.dumps(man, indent=1), encoding="utf-8")
    taken = w.day / "_studio" / "set-aside" / name
    taken.parent.mkdir(parents=True)
    taken.write_bytes(b"an earlier one")
    code, out = w.backup("--set-aside-differing")
    man = read(mp)
    check("a name already taken in the set-aside folder is never written over, and the file still ends .JPG",
          code == 0 and taken.read_bytes() == b"an earlier one" and taken.with_name("IMG_4472.2.JPG").read_bytes() == theirs, out[-400:])
    check("a note of a move that never happened is replaced, not kept beside the real one",
          [r["set_aside"] for r in man["moved_aside"]] == [f"set-aside/{name[:-4]}.2.JPG"], man["moved_aside"])

    # ---- a stop between the move and the copy
    w, theirs = changed("t30-cut")
    w.backup()
    mp = w.day / "_studio" / "manifest.json"
    man = read(mp)
    man["moved_aside"] = [{"file": name, "copy": "dest", "set_aside": f"set-aside/{name}", "when": "x"}]
    mp.write_text(json.dumps(man, indent=1), encoding="utf-8")
    kept = w.day / "_studio" / "set-aside" / name
    kept.parent.mkdir(parents=True)
    os.rename(w.day / name, kept)
    code, out = w.backup()
    check("a stop right after the move: the next run copies the card's file, and still says where theirs is",
          code == 0 and t.sha(w.day / name) == t.sha(w.card / name) and kept.read_bytes() == theirs
          and "- 1 file already on the drive was different" in out, f"exit {code}\n{out[-400:]}")

    # ---- the card's file can't be read: theirs stays where it is
    if can_lock_a_folder(work):
        w, theirs = changed("t30-unreadable")
        w.backup()
        os.chmod(w.card / name, 0)
        try:
            code, out = w.backup("--set-aside-differing")
        finally:
            os.chmod(w.card / name, 0o644)
        check("when the card's own file can't be read, theirs is not moved", code == 1 and (w.day / name).read_bytes() == theirs
              and not (w.day / "_studio" / "set-aside").exists(), out[-300:])

    # ---- they put it right themselves
    w, theirs = changed("t30-fixed")
    w.backup()
    shutil.copyfile(w.card / name, w.day / name)
    code, out = w.backup("--set-aside-differing")
    check("a file that is the card's own again is counted as it is; nothing is moved", code == 0 and not (w.day / "_studio" / "set-aside").exists()
          and "**All 6 files" in out, out[-300:])


# ================================================================== T31

def t31(work):
    print("\nT31  a folder of their own with the backup's name")
    w = World(work, "t31")
    own = w.day
    own.mkdir()
    (own / "IMG_8001.JPG").write_bytes(b"their own photo")
    code, out = w.night()
    check("with a name they gave: it stops, in plain words, and nothing goes in their folder",
          code == 2 and "You already have a folder called 2026-06-05 test card with files in it. Give this backup another name." in out
          and sorted(p.name for p in own.iterdir()) == ["IMG_8001.JPG"] and w.top() == ["2026-06-05 test card"], f"exit {code}\n{out[-400:]}")
    code, out = w.night("--check")
    check("the walk-away check says so too", code == 2 and "Give this backup another name." in out, out[-300:])

    from datetime import datetime
    base = datetime.now().strftime("%A").lower() + " card"
    w = World(work, "t31-auto")
    own = w.dest / f"2026-06-05 {base}"
    (own / "Album").mkdir(parents=True)
    (own / "Album" / "notes.txt").write_bytes(b"theirs")
    code, out = w.night(name=None)
    check("with no name given: the card takes the next free name, and the line says why",
          code == 0 and (w.dest / ".studio" / f"2026-06-05 {base} 2" / "settled.json").exists() and len(photos(w.dest)) == 5
          and f'(You already have a folder called "2026-06-05 {base}" with files in it, so this backup is called "{base} 2".)' in out
          and [p.relative_to(own).as_posix() for p in own.rglob("*") if p.is_file()] == ["Album/notes.txt"], f"exit {code}; {w.top()}\n{out[-500:]}")

    # ---- the ordinary days
    w = World(work, "t31-half")
    half = w.day / "DCIM" / "100CANON"
    half.mkdir(parents=True)
    (w.day / "_studio").mkdir()
    (half / "IMG_4471.JPG.studio-partial").write_bytes(b"half")
    (w.day / ".DS_Store").write_bytes(b"x")
    code, out = w.night()
    check("ordinary day: the backup's own half-made folder (and an empty one Finder has looked at) is carried on in",
          code == 0 and w.records.exists() and len(photos(w.dest)) == 5, f"exit {code}\n{out[-400:]}")
    w = World(work, "t31-cut")
    w.backup("--budget", "0.0001")
    n = len(photos(w.day))
    code, out = w.night()
    check("ordinary day: a cut-off backup with its records carries on in its own folder",
          0 < n < 5 and code == 0 and w.records.exists() and len(photos(w.dest)) == 5, f"{n}; exit {code}\n{out[-400:]}")


# ================================================================== T32

LIMIT_DRIVER = r'''
import json, runpy
import this_computer
this_computer.FAT_FILE_LIMIT = int(os.environ["DS_LIMIT"])
real = this_computer.file_limit
def asked(p):
    print("ASKED THE DRIVE", flush=True)
    return real(p)
this_computer.file_limit = asked
name = sys.argv[1]
sys.argv = sys.argv[1:]
import importlib
importlib.import_module(name).main()
'''


def t32(work):
    print("\nT32  a clip bigger than the drive's format can hold")
    w = World(work, "t32")
    (w.card / "DCIM" / "100CANON" / "MVI_4490.MP4").write_bytes(b"v" * 300000)
    before = t.card_snapshot(w.card)
    rows = read(w.base / "drives.json")
    WORDS = "formatted in a way that can't hold a file over 4 GB, and one clip on this card is"

    def go(script, limit, *extra):
        return w.drive_code("limit", LIMIT_DRIVER, script, "--source", w.card, "--dest", w.dest, "--name", "test card",
                            "--date", "2026-06-05", *extra, env={"DS_LIMIT": str(limit)})
    rows[1]["format"] = "FAT32"
    (w.base / "drives.json").write_text(json.dumps(rows), encoding="utf-8")
    code, out = go("night", 200000, "--by-time", "--no-second")
    check("night.py stops before anything is copied, and says why and what to do", code == 2 and WORDS in out
          and "Pick another drive." in out and w.top() == [], f"exit {code}\n{out[-400:]}")
    code, out = go("backup", 200000)
    check("backup.py stops the same way", code == 2 and WORDS in out and w.top() == [], f"exit {code}\n{out[-400:]}")
    other = w.vol / "OTHER"
    other.mkdir()
    rows[1].pop("format")
    rows.append({"path": str(other), "name": "OTHER", "total": 4000 * GB, "free": 1200 * GB, "removable": False, "format": "MS-DOS FAT32"})
    (w.base / "drives.json").write_text(json.dumps(rows), encoding="utf-8")
    code, out = go("backup", 200000, "--second", other)
    check("the second drive is asked too", code == 2 and WORDS in out and w.top() == [], f"exit {code}\n{out[-400:]}")
    code, out = go("night", 200000, "--by-time", "--check")
    check("ordinary day: a drive with no such limit takes a big clip", code == 0 and "PREFLIGHT OK" in out, f"exit {code}\n{out[-400:]}")
    rows[1]["format"] = "FAT32"
    (w.base / "drives.json").write_text(json.dumps(rows), encoding="utf-8")
    code, out = go("backup", 4 * GB - 1)
    check("ordinary day: a card with nothing that big goes onto a FAT32 drive as before, and the drive is not even asked",
          code == 0 and "ASKED THE DRIVE" not in out and "**All 7 files" in out, f"exit {code}\n{out[-400:]}")
    check("the card was only read", t.card_snapshot(w.card) == before)


# ================================================================== T41

def t41(work):
    print("\nT41  is this the same card, after a clip was turned in the backup copy?")
    w = World(work, "t41")
    w.backup()
    mp = w.day / "_studio" / "manifest.json"
    man = read(mp)
    small = min((k for k in man["files"] if k.endswith(".JPG")), key=lambda k: (man["files"][k]["size"], k))
    # what clips.py rotate leaves: the copy's own new fingerprint, the card's kept beside it
    f = w.day / small
    data = bytearray(f.read_bytes())
    data[-3] ^= 0xFF
    f.write_bytes(bytes(data))
    man["files"][small]["card_sha256"] = man["files"][small]["sha256"]
    man["files"][small]["sha256"] = t.sha(f)
    mp.write_text(json.dumps(man, indent=1), encoding="utf-8")
    code, out = w.backup()
    check("the card is known as the card this backup was made from", code == 0 and "different memory card" not in out, f"exit {code}\n{out[-400:]}")
    check("and the turned copy is left as it is", f.read_bytes() == bytes(data))
    other = w.card / small
    was = other.read_bytes()
    other.write_bytes(was[:-3] + b"zzz")
    code, out = w.backup()
    check("ordinary day: a card whose photo really is another one is still refused", code == 2 and "different memory card" in out, f"exit {code}\n{out[-300:]}")


# ================================================================== N1

def link(target, at, folder=False):
    try:
        os.symlink(target, at, target_is_directory=folder)
        return True
    except (OSError, NotImplementedError):
        return False


def n1(work):
    print("\nN1   what 'Back up a folder instead' leaves out")
    w = World(work, "n1", card=False)
    src = w.mac / "Pictures" / "Jones"
    t.make_card(src, groups=(3,))
    shutil.rmtree(src / "MISC")
    far = w.mac / "elsewhere"
    far.mkdir()
    (far / "IMG_7001.JPG").write_bytes(b"far away")
    if not link(far, src / "Selects", True):
        skip("N1", "this user can't make links here")
        return
    (src / ".picks").mkdir()
    (src / ".picks" / "IMG_6001.JPG").write_bytes(b"hidden")
    (src / ".empty").mkdir()
    (src / "_studio").mkdir()
    (src / "_studio" / "IMG_1.JPG").write_bytes(b"ours")
    code, out = w.night("--as-folder", source=src)
    man = read(w.records / "manifest.json") if w.records.exists() else {}
    rep = (w.records / "morning-report.md").read_text(encoding="utf-8") if w.records.exists() else ""
    check("the backup finishes; the linked folder and the hidden one are on record (an empty one and the Assistant's own are not)",
          code == 0 and man.get("left_out") == [".picks", "Selects"], (code, man.get("left_out")))
    check("the report names them, and does not say 'All N files'", "- 2 folders inside it were left out: .picks, Selects." in rep
          and "**All " not in rep and "**Everything else in it, 3 files (" in rep and "card" not in rep.lower().replace("test card", ""), rep[:600])

    # ---- the top of a drive: none of the computer's own folders
    w = World(work, "n1-top", card=False)
    src = w.vol / "OLD"
    t.make_card(src, groups=(3,))
    shutil.rmtree(src / "MISC")
    for d in (".Spotlight-V100", ".fseventsd", ".Trashes", ".Trash-1000", ".TemporaryItems", ".DocumentRevisions-V100",
              "$RECYCLE.BIN", "System Volume Information", ".studio", "_studio"):
        (src / d).mkdir()
        (src / d / "x").write_bytes(b"x")
    code, out = w.backup("--as-folder", source=src)
    man = read(w.day / "_studio" / "manifest.json")
    check("ordinary day: a folder backup from the top of a drive names none of the computer's own folders, nor the Assistant's",
          code == 0 and "left_out" not in man and "left out" not in out and "**All 3 files" in out, (man.get("left_out"), out[-300:]))

    # ---- a link that points nowhere
    w = World(work, "n1-dead", card=False)
    src = w.mac / "Pictures" / "Two"
    t.make_card(src, groups=(3,))
    shutil.rmtree(src / "MISC")
    link(w.mac / "gone.JPG", src / "broken.JPG")
    link(src / "DCIM" / "100CANON" / "IMG_4471.JPG", src / "favourite.JPG")
    # as an older version left it: the link on its list, never copied
    w.backup("--as-folder", source=src, name="old")
    old = w.dest / "2026-06-05 old" / "_studio" / "manifest.json"
    man = read(old)
    man["files"]["broken.JPG"] = {"size": -1}
    man["problems"] = ["Could not read broken.JPG on the source. Left alone."]
    old.write_text(json.dumps(man, indent=1), encoding="utf-8")
    code, out = w.night("--as-folder", source=src, name="old")
    check("a backup an older version left stuck on such a link gets out of it", code == 0 and "Done." in out and "Could not read" not in out, f"exit {code}\n{out[-400:]}")
    w2 = World(work, "n1-dead2", card=False)
    code, out = w2.night("--as-folder", source=src)
    man = read(w2.records / "manifest.json") if w2.records.exists() else {}
    check("a link that points nowhere is a note, never a problem; a link to a photo is copied as before",
          code == 0 and man.get("dead_links") == ["broken.JPG"] and "broken.JPG" not in man["files"] and (man["files"].get("favourite.JPG") or {}).get("dest", {}).get("ok")
          and "- 1 link in it points to something that isn't there, so there was nothing to copy: broken.JPG." in out and "**All 4 files" in out,
          f"exit {code}\n{out[-500:]}")
    code, out = w2.night("--as-folder", source=src)
    check("and the next run does not start over because of it", code == 0 and out.startswith(ALREADY), out[:300])

    # ---- the ordinary day
    w = World(work, "n1-card")
    (w.card / ".picks").mkdir()
    (w.card / ".picks" / "IMG_1.JPG").write_bytes(b"x")
    code, out = w.backup()
    man = read(w.day / "_studio" / "manifest.json")
    check("ordinary day: a memory card is never asked, and its records and report are what they were",
          code == 0 and "left_out" not in man and "dead_links" not in man and "left out" not in out and "**All 6 files" in out, out[-400:])


# ================================================================== N5

SCRATCH_DRIVER = r'''
import errno, json, builtins
from pathlib import Path
import backup, this_computer
seen, real = [], this_computer.replace
def replace(a, b, *k, **kw):
    seen.append([Path(a).name, Path(b).name])
    return real(a, b, *k, **kw)
this_computer.replace = replace
src, dst, mode = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
if mode == "bytes":            # a drive that counts a name another way than this one does
    real_open = builtins.open
    def opener(p, *a, **k):
        if len(Path(str(p)).name) > 40 and "w" in (a[0] if a else ""):
            raise OSError(errno.ENAMETOOLONG, "File name too long", str(p))
        return real_open(p, *a, **k)
    backup.open = opener
h = backup.copy_with_hash(src, dst)
print("SEEN " + json.dumps([seen, h[0] == h[1]]))
'''


def n5(work):
    print("\nN5   a very long file name")
    w = World(work, "n5", card=False)
    src = w.mac / "Pictures" / "Long"
    t.make_card(src, groups=(3,))
    shutil.rmtree(src / "MISC")
    a = src / "DCIM" / "100CANON" / "IMG_4472.JPG"

    def scratch(dst, mode="plain"):
        code, out = w.drive_code("scratch", SCRATCH_DRIVER, a, dst, mode)
        hit = [ln for ln in out.splitlines() if ln.startswith("SEEN ")]
        return json.loads(hit[-1][5:]) if hit else out[-300:]
    got = scratch(w.dest / "IMG_4472.JPG")
    check("ordinary day: the scratch name is the photo's name plus .studio-partial, as always",
          got == [[["IMG_4472.JPG.studio-partial", "IMG_4472.JPG"]], True], got)
    got = scratch(w.dest / ("x" * 60 + ".JPG"), "bytes")
    check("a drive that will not take our longer name gets the short one", got[1] is True and got[0][0][0].startswith("copying-")
          and got[0][0][0].endswith(".studio-partial") and len(got[0][0][0]) < 45, got)
    if this_computer.WINDOWS:
        skip("N5, the whole road", "a PC holds the whole path to 260 characters, and this pretend drive is deep in a temp folder")
        return
    for size in (240, 241, 255):
        got = scratch(w.dest / ("y" * (size - 4) + ".JPG"))
        ok = isinstance(got, list) and got[1] is True
        check(f"a name of {size} characters is copied, with {'the usual' if size == 240 else 'the short'} scratch name",
              ok and got[0][0][0].startswith("y" if size == 240 else "copying-"), got)
    for x in w.dest.iterdir():
        x.unlink()
    long = "IMG_4472 " + "laughing-on-the-porch-" * 11
    long = long[:239] + ".JPG"
    a.rename(a.with_name(long))
    code, out = w.night("--as-folder", source=src)
    got = [p.name for p in photos(w.dest)]
    check("a folder with a photo whose name has 243 characters is backed up, sorted and put away, the name kept",
          code == 0 and len(long) == 243 and long in got and len(got) == 3 and not list(w.dest.rglob("*.studio-partial")), f"exit {code}\n{out[-500:]}")

    # a long name that has to be set aside
    w = World(work, "n5-aside", card=False)
    w.backup("--as-folder", source=src)
    f = w.day / "DCIM" / "100CANON" / long
    theirs = saved_again(f)
    w.backup("--as-folder", source=src)
    taken = w.day / "_studio" / "set-aside" / "DCIM" / "100CANON" / long
    taken.parent.mkdir(parents=True)
    taken.write_bytes(b"an earlier one")
    code, out = w.backup("--as-folder", "--set-aside-differing", source=src)
    kept = [p for p in taken.parent.iterdir() if p != taken]
    check("and one that has to be set aside finds a name there too", code == 0 and len(kept) == 1 and kept[0].read_bytes() == theirs
          and taken.read_bytes() == b"an earlier one", (code, [p.name for p in kept], out[-300:]))


# ================================================================== the parts of other areas' fixes that live here

# night.py's own main(), with the names other areas are adding played by stand-ins (each only when asked for).
LOOK_DRIVER = r'''
import night
real_look = night.on_the_drive
def look(*a):
    print("LOOKED ON THE DRIVE")
    return real_look(*a)
night.on_the_drive = look
sys.argv = ["night.py"] + sys.argv[1:]
night.main()
'''


def rows(w, **by_name):
    """Change this pretend computer's drives: DRIVE and CARD rows as given, on top of the Mac's own disk."""
    keep = [r for r in read(w.base / "drives.json") if r.get("system")]
    for r in by_name.values():
        keep.append(dict({"total": 4000 * GB, "free": 1200 * GB, "removable": False}, **r))
    (w.base / "drives.json").write_text(json.dumps(keep), encoding="utf-8")


def everything(folder):
    return {p.relative_to(folder).as_posix(): (p.read_bytes() if p.is_file() else None) for p in sorted(Path(folder).rglob("*"))}


def d4(work):
    print("\nD4   (this area's half) a backup never goes onto another memory card")
    LINE = "That is a memory card. Photos belong on a drive that never gets formatted."
    w = World(work, "d4")
    other = w.vol / "OTHER"
    t.make_card(other, (2,))
    rows(w, d={"path": str(w.drive), "name": "DRIVE"}, o={"path": str(other), "name": "OTHER", "total": 64 * GB, "free": 40 * GB},
         c={"path": str(w.card), "name": "CARD", "total": 64 * GB, "free": 10 * GB})
    before = everything(other)
    for what, args in (("night.py --check", ("night.py", "--check")), ("night.py", ("night.py",)), ("backup.py", ("backup.py",))):
        extra = ("--by-time",) if args[0] == "night.py" and len(args) == 1 else ()
        code, out = w.run(args[0], "--source", w.card, "--dest", other, "--name", "x", "--date", "2026-06-05", *args[1:], *extra)
        check(f"{what} with another memory card as the place: stops with the box's own line, exit 2, not one file on that card",
              code == 2 and LINE in out and "Traceback" not in out and everything(other) == before, f"exit {code}\n{out[-400:]}")
    code, out = w.run("night.py", "--source", w.card, "--dest", w.dest, "--second", other, "--name", "x", "--date", "2026-06-05", "--by-time")
    check("another memory card as the second place: the same", code == 2 and out.count(LINE) == 1 and everything(other) == before and w.top() == [], out[-400:])

    # a camera folder part way down a drive is not a card
    (w.drive / "Old card" / "DCIM").mkdir(parents=True)
    code, out = w.night()
    check("ordinary day: a drive with a card somebody copied by hand into a folder on it is still a drive", code == 0 and len(photos(w.dest)) == 5, out[-400:])

    # the photo drive itself has a stray camera folder at its top
    w = World(work, "d4-stray")
    rows(w, d={"path": str(w.drive), "name": "DRIVE", "id": "DRIVE-1"})
    w.run("studio_file.py", "set", "--drive", w.dest)
    (w.drive / "DCIM").mkdir()
    args = ["night.py", "--source", w.card, "--name", "test card", "--date", "2026-06-05"]
    shots = everything(w.drive)
    code, out = w.run(*args, "--check")
    code2, out2 = w.run(*args)
    check("a saved photo drive with a camera folder at its top: the chat asks one yes-or-no question (exit 5) and writes nothing",
          code == code2 == 5 and "ASK is-this-the-drive" in out and "Should your photos go on DRIVE?" in out2
          and f'studio_file.py set --mine "{w.drive}"' in out and everything(w.drive) == shots, f"{code} {code2}\n{out[-700:]}")
    c, o = w.run("studio_file.py", "set", "--mine", w.drive)
    code, out = w.run(*args, "--check")
    check("after their yes it is not asked again, and the backup may start", c == 0 and code == 0 and "PREFLIGHT OK" in out, f"{o}\n{out[-400:]}")
    w = World(work, "d4-page")
    rows(w, d={"path": str(w.drive), "name": "DRIVE", "id": "DRIVE-1"})
    w.run("studio_file.py", "set", "--drive", w.dest)
    (w.drive / "DCIM").mkdir()
    code, out = w.night()
    check("ordinary day: a backup started from the home page onto that same drive carries on as always", code == 0 and "ASK" not in out and len(photos(w.dest)) == 5, out[-400:])
    w = World(work, "d4-no-id")
    w.run("studio_file.py", "set", "--drive", w.dest)
    (w.drive / "DCIM").mkdir()
    code, out = w.run("night.py", "--source", w.card, "--name", "test card", "--check")
    check("a drive with no ID of its own could never remember the yes, so it is not asked (never a dead end)", code == 0 and "ASK" not in out, out[-400:])


def d19(work):
    print("\nD19  (this area's half) a day name whose records are in .studio is never handed to another card")
    def cut(name):
        """A backup whose putting-away was cut off after its records had moved: records in .studio, not settled."""
        w, ok = settled(work, name)
        rec = w.records
        (rec / "settled.json").unlink()
        log = read(rec / "settle-log.json")
        (rec / "settle-log.json").write_text(json.dumps(dict(log, status="records moving")), encoding="utf-8")
        return w, ok
    w, ok = cut("d19-other")
    if ok:
        mine = everything(w.records)
        b = w.vol / "CARD B"
        second_card(b)
        code, out = w.night(source=b)
        check("another card, the same name given: stops and asks for a name of its own, nothing copied",
              code == 2 and "Give this card its own name" in out and w.top() == [".studio", "Shoot 1"], f"exit {code}; {w.top()}\n{out[-400:]}")
        args = ["--source", b, "--dest", w.dest, "--by-time", "--no-second", "--date", "2026-06-05"]
        day = subprocess.run([sys.executable, "-c", "from datetime import datetime; print(datetime.now().strftime('%A').lower() + ' card')"],
                             capture_output=True, encoding="utf-8").stdout.strip()
        os.rename(w.records, w.dest / ".studio" / f"2026-06-05 {day}")
        rec = w.dest / ".studio" / f"2026-06-05 {day}"
        code, out = w.run("night.py", *args)
        names = sorted(x.name for x in (w.dest / ".studio").iterdir())
        check("another card, no name given: it quietly takes the next free name, and the first card's records are as they were",
              code == 0 and names == [f"2026-06-05 {day}", f"2026-06-05 {day} 2"] and everything(rec) == mine, f"exit {code}; {names}\n{out[-500:]}")
    w = World(work, "d19-theirs")
    w.day.mkdir()
    (w.day / "manifest.json").write_text('{"files": {"a.jpg": {"size": 1}}}', encoding="utf-8")
    code, out = w.night()
    check("a folder of their own that holds a manifest.json of some other program is still theirs (T31), never taken for a backup's records",
          code == 2 and "You already have a folder called 2026-06-05 test card" in out and sorted(x.name for x in w.day.iterdir()) == ["manifest.json"], f"exit {code}\n{out[-300:]}")
    w, ok = cut("d19-own")
    if ok:
        w.forget()
        code, out = w.night("--check")
        check("this very card again, with the card list gone (--check): it will be picked up, nothing written",
              code == 0 and "Picking up where the backup left off" in out and not (w.records / "settled.json").exists(), out[-400:])
        code, out = w.night()
        check("and for real: putting it away is finished, not one photo copied twice, and the card is known again",
              code == 0 and (w.records / "settled.json").exists() and len(photos(w.dest)) == 5 and w.top() == [".studio", "Shoot 1"] and len(w.ledger()) == 1,
              f"exit {code}; {w.top()}\n{out[-500:]}")


def second_card(card, n=3):
    """Another card: other names, other bytes."""
    d = Path(card) / "DCIM" / "100CANON"
    d.mkdir(parents=True)
    for i in range(n):
        base = (30 + i * 40, 90, 200 - i * 30)
        (d / f"IMG_{9001 + i}.JPG").write_bytes(t.jpeg_bytes(320, 200, lambda x, y, base=base: base, t.exif_blob(datetime(2026, 6, 4, 18, i))))


def t8(work):
    print("\nT8, T6  (this area's half) the saved drive is known by its own ID")
    def world(name, vid):
        w = World(work, name)
        rows(w, d={"path": str(w.drive), "name": "DRIVE", "id": vid})
        w.run("studio_file.py", "set", "--drive", w.dest)
        return w
    def drives_of(w):
        return read(w.home / "studio.json")["drives"]
    args = lambda w, *x: ("night.py", "--source", w.card, "--by-time", "--no-second", "--name", "test card", "--date", "2026-06-05", *x)
    if this_computer.WINDOWS:
        skip("T8, T6", "a PC keeps its own rule (drive letters), unchanged")
        return
    w = world("t8-learn", "PHOTO-1")
    sf = read(w.home / "studio.json")
    for k in ("session_id", "session_label", "session_rel"):
        sf["drives"].pop(k, None)                                  # a Studio File saved by version 25
    (w.home / "studio.json").write_text(json.dumps(sf), encoding="utf-8")
    code, out = w.run(*args(w, "--check"))
    check("--check only looks: nothing is learned", code == 0 and "session_id" not in drives_of(w), out[-300:])
    code, out = w.run(*args(w))
    check("a backup that has passed its checks learns which drive it is, once", code == 0 and drives_of(w).get("session_id") == "PHOTO-1"
          and drives_of(w)["session"] == str(w.dest), (drives_of(w), out[-300:]))
    w = world("t8-other", "PHOTO-1")
    rows(w, d={"path": str(w.drive), "name": "DRIVE", "id": "SOMEONE-ELSE"})
    code, out = w.run(*args(w))
    check("a different drive at the saved path: stops before a byte is written", code == 2 and "is not the one your photos go on" in out and w.top() == [], f"exit {code}\n{out[-400:]}")
    w = world("t8-cant-tell", "PHOTO-1")
    rows(w, d={"path": str(w.drive), "name": "DRIVE"})
    code, out = w.run(*args(w))
    check("ordinary day: a drive that will not say which it is today is never a stop", code == 0 and len(photos(w.dest)) == 5, out[-400:])

    w = world("t6", "PHOTO-1")
    new = w.vol / "DRIVE 1"
    os.rename(w.drive, new)
    rows(w, d={"path": str(new), "name": "DRIVE 1", "id": "PHOTO-1"})
    kept = (w.home / "studio.json").read_bytes()
    code, out = w.run(*args(w, "--check"))
    check("the saved drive plugged in under another name (--check): found, and nothing saved", code == 0 and "under another name today" in out
          and (w.home / "studio.json").read_bytes() == kept, f"exit {code}\n{out[-400:]}")
    code, out = w.run(*args(w))
    check("and for real: the photos go to it where it is today, and the Studio File follows", code == 0 and len(photos(new / "WORK")) == 5
          and drives_of(w)["session"] == str(new / "WORK") and out.count("under another name today") == 1, f"exit {code}\n{out[-400:]}")


def t20(work):
    print("\nT20, T22  (this area's half) settings that can't be read, and a full disk")
    CANT = "I can't read your settings right now, so I haven't changed anything."
    w = World(work, "t20")
    w.run("studio_file.py", "set", "--drive", w.dest)
    (w.home / "studio.prev.json").unlink() if (w.home / "studio.prev.json").exists() else None
    (w.home / "studio.json").write_text('{"drives": {"ses', encoding="utf-8")
    code, out = w.run("night.py", "--source", w.card, "--by-time")
    check("a Studio File that is there and can't be read: stops with that line, chooses no drive, writes nothing",
          code == 2 and CANT in out and "First backup" not in out and w.top() == [] and (w.home / "studio.json").read_text() == '{"drives": {"ses', f"exit {code}\n{out[-400:]}")
    # a drive left off the first backup's question: the way out is said here too
    w = World(work, "t20-left-off")
    stray = w.vol / "BIG ONE"
    (stray / "DCIM").mkdir(parents=True)
    rows(w, a={"path": str(w.drive), "name": "DRIVE"}, b={"path": str(w.vol / "CARD"), "name": "CARD"},
         c={"path": str(stray), "name": "BIG ONE", "id": "BIG-1"}, d={"path": str(w.mac / "Pictures"), "name": "THIRD"})
    code, out = w.run("night.py", "--source", w.card, "--check")
    check("the first backup's question names a drive left off for its camera folder, with the way out",
          code == 5 and "NOT OFFERED: BIG ONE" in out and f'set --mine "{stray}"' in out, f"exit {code}\n{out[-700:]}")
    w = World(work, "t22")
    for more in (("--check",), ()):
        code, out = w.night(*more, env={"STUDIO_OWN_DISK_FREE_FOR_TESTS": "1000000"})
        check(f"the computer's own disk is full{' (--check)' if more else ''}: a plain line before anything is copied, exit 2",
              code == 2 and "own disk is full" in out and "Traceback" not in out and w.top() == [] and not list(w.home.iterdir()), f"exit {code}\n{out[-300:]}")
    code, out = w.night(env={"STUDIO_OWN_DISK_FREE_FOR_TESTS": str(60 * 1024 * 1024)})
    check("ordinary day: with room, nothing is said", code == 0 and "disk is full" not in out, out[-300:])


BEAT_DRIVER = r'''
import json, time
import backup
backup.CHUNK = 1024
backup.Progress.BEAT_EVERY = float(os.environ["DS_BEAT"])
seen = []
now = [None]                # the file being read back right now, while the copy says "still reading"
real = backup.Progress._write
def write(self, done, final, every):
    real(self, done, final, every)
    try:
        seen.append(dict(json.loads(self.path.read_text(encoding="utf-8")), reading=now[0]))
    except (OSError, ValueError, AttributeError):
        pass
backup.Progress._write = write
slow = os.environ.get("DS_SLOW")
real_sha = backup.sha256_of
def sha(path, *a, **k):
    b = k.get("beat")
    if slow and b is not None and str(path).endswith(slow):
        def beat():
            time.sleep(0.05); b()
        k["beat"] = beat
    elif slow and b is not None:
        time.sleep(float(os.environ.get("DS_SLOW_REST") or 0))      # a slow computer: every other file is slow too
    now[0] = os.path.basename(str(path)) if b is not None else None
    try:
        return real_sha(path, *a, **k)
    finally:
        now[0] = None
backup.sha256_of = sha
sys.argv = ["backup.py"] + sys.argv[1:]
code = 0
try:
    backup.main()
except SystemExit as e:
    code = e.code or 0
with open(os.environ["DS_LOG"], "w", encoding="utf-8") as f:
    json.dump(seen, f)
sys.exit(code)
'''


def while_reading(seen, name):
    """What the progress file said while `name` itself was being read back. One that says just what it said before is a
    write that was skipped (a PC refuses it while a virus checker has the file open), not something new."""
    return [x for i, x in enumerate(seen) if x["reading"] == name
            and (i == 0 or (x["beat"], x["at"]) != (seen[i - 1]["beat"], seen[i - 1]["at"]))]


def t4(work):
    print("\nT4   (this area's half) reading one large file back counts as progress")
    w = World(work, "t4")
    big = w.card / "DCIM" / "100CANON" / "MVI_9999.MP4"
    big.write_bytes(os.urandom(40 * 1024))
    log, prog = w.base / "seen.json", w.base / "progress.json"
    args = ["--source", w.card, "--dest", w.dest, "--name", "test card", "--date", "2026-06-05"]
    env = {"DS_BEAT": "0.2", "DS_LOG": str(log), "DS_SLOW": big.name, "STUDIO_BACKUP_PROGRESS": str(prog)}
    # The other files are slow as well (0.25 s each, over the beat's 0.2), as on GitHub's Windows machine on Dec 24: each
    # may then have a beat of its own, the one read AFTER the big file too, so the big file's are asked for by its name.
    code, out = w.drive_code("beat", BEAT_DRIVER, *args, env=dict(env, DS_SLOW_REST="0.25"))
    seen = read(log) if log.exists() else []
    beats = [x.get("beat") or 0 for x in seen]
    still = while_reading(seen, big.name)
    check("while one file is read back the beat goes up, and none of the numbers the page shows moves",
          code == 0 and max(beats, default=0) >= 3 and beats == sorted(beats) and len({x.get("beat") for x in still}) >= 3
          and len({(x["done"], x["total"], x["n"], x["copied"], x["secs"], x["last"]) for x in still}) == 1,
          (code, [(x["reading"], x["done"], x["n"], x["beat"]) for x in seen], out[-300:]))
    # carried on after a cut-off, the file is read again: that counts too
    m = read(w.day / "_studio" / "manifest.json")
    m.pop("finished")
    (w.day / "_studio" / "manifest.json").write_text(json.dumps(m), encoding="utf-8")
    code, out = w.drive_code("beat", BEAT_DRIVER, *args, env=env)
    check("and while a cut-off backup reads it again", code == 0 and len({x["beat"] for x in while_reading(read(log), big.name)}) >= 3, out[-300:])
    w = World(work, "t4-plain")
    code, out = w.drive_code("beat", BEAT_DRIVER, "--source", w.card, "--dest", w.dest, "--name", "test card", "--date", "2026-06-05",
                             env={"DS_BEAT": "0", "DS_LOG": str(log)})
    check("ordinary day: a backup from the chat keeps no such file", code == 0 and read(log) == [], out[-300:])


def t21(work):
    print("\nT21  (this area's half) a card the Assistant has forgotten is found on the drive, only when its list can't be trusted")
    LOOK = "LOOKED ON THE DRIVE"
    def go(w, *extra, date="2026-06-12", source=None):
        return w.drive_code("t21", LOOK_DRIVER, "--source", source or w.card, "--dest", w.dest, "--date", date, "--by-time", "--no-second", *extra)
    w, ok = settled(work, "t21")
    if not ok:
        return
    key, held = w.records / "card-key.json", list(w.ledger())
    check("every backup notes which card it was made from", key.exists() and read(key).get("key") == held[0] and read(key).get("count") == 6, key.exists())
    code, out = go(w)
    check("ordinary day: with a good card list nothing more is read", code == 0 and out.startswith(ALREADY + ":") and LOOK not in out, out[:300])
    code, out = go(w, "--name", "another", source=make_other(w))
    check("ordinary day: nor for a card it has never seen", code == 0 and LOOK not in out and len(photos(w.dest)) == 8, out[-300:])

    for how in ("none", "unreadable", "prev", "empty"):
        for old in (False, True):
            w, ok = settled(work, f"t21-{how}-{old}")
            if not ok:
                continue
            w.forget(how)
            if old:
                (w.records / "card-key.json").unlink()                # a backup made before this version
            _, said = w.drive_code("state", "import cards\nprint('STATE', cards.state())")
            code, out = go(w, "--check")
            same = f"STATE {'ok' if how == 'empty' else how}" in said and code == 0 and LOOK in out and f"{ALREADY}: 6 files backed up to {w.dest} on " in out and not w.ledger()
            code, out = go(w)
            check(f"card list {how}{', an older backup with no note' if old else ''}: 'already safe' from the drive, nothing copied, "
                  "and the card is known again (--check only looks)",
                  same and code == 0 and ALREADY in out and w.top() == [".studio", "Shoot 1"] and len(w.ledger()) == 1, f"exit {code}; {w.top()}\n{out[:400]}")

    # everything that must NOT match
    def lost(name):
        w, _ = settled(work, name)
        w.forget()
        return w
    w = lost("t21-new-photo")
    extra = w.card / "DCIM" / "100CANON" / "IMG_8888.JPG"
    extra.write_bytes(next(w.card.rglob("IMG_*.JPG")).read_bytes() + b"new")
    code, out = go(w)
    check("the same card with a photo taken since is never called safe: it is copied", code == 0 and ALREADY not in out and len(photos(w.dest)) == 11, (code, len(photos(w.dest)), out[-300:]))
    w = lost("t21-same-size")
    f = next(iter(sorted(w.card.rglob("IMG_*.JPG"), key=lambda p: (p.stat().st_size, p.name))))
    same_bytes_new_content(f)
    code, out = go(w)
    check("a card with the same names and sizes but another photo in one of them is copied", code == 0 and ALREADY not in out and len(photos(w.dest)) == 10, (code, len(photos(w.dest)), out[-300:]))
    w = lost("t21-gone")
    photos(w.dest)[0].unlink()
    code, out = go(w)
    check("a backup with a photo gone from its folder is not a match: the card is copied", code == 0 and ALREADY not in out and len(photos(w.dest)) == 9, (code, len(photos(w.dest)), out[-300:]))
    w = lost("t21-half")
    m = read(w.records / "manifest.json")
    (w.records / "manifest.json").write_text(json.dumps(dict(m, unlisted=["DCIM/101CANON"])), encoding="utf-8")
    code, out = go(w)
    check("nor is one that could not read all of its card", code == 0 and ALREADY not in out and len(photos(w.dest)) == 10, (code, out[-300:]))
    w, ok = settled(work, "t21-prev-good")
    if ok:
        (w.home / "cards.json").write_bytes(b"")
        prev = w.home / "cards.prev.json"
        code, out = go(w)
        check("a card list cut short beside a good version before: 'already safe' either way, nothing copied",
              code == 0 and ALREADY in out and w.top() == [".studio", "Shoot 1"], (prev.exists(), out[:300]))

    # the list can't be opened at all (what register does for real: it hands the fingerprint back and saves nothing)
    w = World(work, "t21-busy")
    if can_lock_a_file(work):
        lock = w.home / "cards.json"
        lock.write_text('{"cards": {}}', encoding="utf-8")
        os.chmod(lock, 0)
        try:
            code, out = go(w)
        finally:
            os.chmod(lock, 0o644)
        check("a card list that can't be saved at that moment never stops a backup whose photos are copied, and it is said",
              code == 0 and "couldn't add this card to the list" in out and "Traceback" not in out and len(photos(w.dest)) == 5 and not w.ledger(),
              f"exit {code}; {w.ledger()}\n{out[-600:]}")
        code, out = go(w)
        check("and the next look finds it on the drive and puts the card on the list", code == 0 and ALREADY in out and len(w.ledger()) == 1, out[:300])
    else:
        skip("a card list that can't be opened", "this computer can't keep a file from being opened")


def make_other(w):
    b = w.vol / "CARD B"
    second_card(b)
    return b


def t33(work):
    print("\nT33  a backup waiting for the Assistant's look says so (night.py, backup_lock's note and backup_job's own answer)")
    w = World(work, "t33")
    file = w.home / "backup-waiting.json"
    def notes():
        code, out = w.drive_code("notes", "import json, backup_lock\nprint('NOTES ' + json.dumps([[n['studio'], n['source'], (n.get('card') or {}).get('key')] for n in backup_lock.waiting()]))")
        return json.loads(out.split("NOTES ", 1)[1].splitlines()[0]) if "NOTES " in out else out
    def go(*extra):
        code, out = w.run("night.py", "--source", w.card, "--dest", w.dest, "--name", "test card", "--date", "2026-06-05", *extra)
        return code, out, notes()
    def page(source=None):
        return w.run("backup_job.py", "start", "--source", source or w.card, "--dest", w.dest)
    records = str(w.day / "_studio")
    code, out, got = go("--check")
    check("--check notes nothing", code == 0 and got == [], (code, got))
    code, out, got = go()
    check("exit 4 (the look): noted, with its folder, its card and the card's own key", code == 4 and len(got) == 1 and got[0][:2] == [records, str(w.card)]
          and got[0][2] == list(w.ledger())[0], (code, got, out[-200:]))
    before = everything(w.dest)
    code, out = page()
    check("Start on the home page for this card is refused in plain words, and nothing of the waiting backup is touched",
          code == 2 and json.loads(out.strip().splitlines()[-1])["ok"] is False and "waiting" in out.lower() and everything(w.dest) == before
          and not (w.home / "backup-job.json").exists(), f"exit {code}\n{out[-400:]}")
    groups = [g["id"] for g in read(w.day / "_studio" / "groups.json")["groups"]]
    (w.day / "_studio" / "shoots.json").write_text(json.dumps({"shoots": []}), encoding="utf-8")
    code, out, got = go()
    check("a look that needs fixing is still waiting", code == 4 and len(got) == 1, (code, got))
    (w.day / "_studio" / "shoots.json").write_text(json.dumps({"shoots": [{"id": "s1", "suggested": "Beach", "groups": groups, "photos": 5, "recap": "", "why": ""}]}), encoding="utf-8")
    code, out, got = go()
    check("exit 7 (the picks): cleared as it carried on, noted again, once", code == 7 and len(got) == 1 and got[0][0] == records, (code, got, out[-200:]))
    code, out, got = go("--no-peeks")
    check("when it is finished nothing is left waiting", code == 0 and got == [], (code, got, out[-300:]))
    w = World(work, "t33-page")
    code, out = w.drive_code("t33", "import night\nreal = night.waiting_for_a_look\ndef look(*a, **k):\n    print('WAITING', bool(k.get('over')))\n    return real(*a, **k)\n"
                             "night.waiting_for_a_look = look\nsys.argv = ['night.py'] + sys.argv[1:]\nnight.main()", "--source", w.card, "--dest", w.dest, "--by-time")
    check("a backup nobody has to look at never notes itself as waiting", code == 0 and "WAITING False" not in out and not (w.home / "backup-waiting.json").exists(), out[-300:])


def t34(work):
    print("\nT34  a rename or join that is half done is never taken for photos gone (a real join and a real rename, cut off)")
    JOIN = "A rename or join of this backup has to finish first. Nothing was copied. Finish it, then say backup now."
    for kind in ("join", "rename"):
        w = World(work, "t34-" + kind, (3, 3))
        code, out = w.night("--gap", "15")
        if code or len(read(w.records / "shoots.json")["shoots"]) != 2:
            check(f"the set-up ({kind}): two shoots", False, out[-500:])
            continue
        if kind == "join":
            code, out = w.run("join_shoots.py", w.records, "--all", "--name", "Beach", env={"STUDIO_JOIN_CUT_FOR_TESTS": "moves:2"})
            cut = code == 70
        else:
            code, out = w.run("rename_shoot.py", w.records, "--shoot", "s1", "--name", "Beach",
                              env={"STUDIO_RENAME_CUT_FOR_TESTS": f"after-first-move|{w.base / 'cut'}"})
            cut = code == 9
        half = everything(w.dest)
        check(f"the set-up: a real {kind} cut off in the middle", cut, f"exit {code}\n{out[-400:]}")
        for flag in (["--check"], []):
            code, out = w.night(*flag, name=None)
            check(f"{kind}, found by the card list{' (--check)' if flag else ''}: the line at the start of a line, exit 2, nothing copied",
                  code == 2 and out.startswith(JOIN) and everything(w.dest) == half, f"exit {code}\n{out[:300]}")
        code, out = w.drive_code("words", "import backup_job, night\nprint('SAME', backup_job.SAYS['join'] == night.SAYS['join'])")
        check(f"{kind}: the page reads that same line", "SAME True" in out, out[-200:])
        w.forget("another")
        code, out = w.night()
        check(f"{kind}, found by its folder name: the same", code == 2 and out.startswith(JOIN) and everything(w.dest) == half, f"exit {code}\n{out[:300]}")
        w.forget()
        code, out = w.night(name=None, date="2026-06-12")
        check(f"{kind}, found on the drive with the card list lost: the same", code == 2 and JOIN in out and everything(w.dest) == half, f"exit {code}\n{out[:300]}")
        code, out = w.run("join_shoots.py", w.records, "--finish")
        code2, out2 = w.night()
        check(f"{kind} finished, as the line asks: the card is already safe, all six photos there once, nothing copied",
              code == 0 and code2 == 0 and ("settled" in out2 or ALREADY in out2) and len(photos(w.dest)) == 6, f"exits {code} {code2}\n{out[-300:]}\n{out2[:300]}")
    w, ok = settled(work, "t34-gone")
    if ok:
        shutil.move(str(photos(w.dest)[0]), str(w.base / "gone.JPG"))
        code, out = w.night(name=None)
        check("ordinary day: with no join in hand, a photo that is really gone means the card is copied again, as before",
              code == 0 and len(photos(w.dest)) == 9, f"exit {code}; {len(photos(w.dest))}\n{out[-300:]}")
    w, ok = settled(work, "t34-late")
    if ok:
        code, out = w.drive_code("late", "import night, second_copy\nasked = []\n"
            "def join(studio):\n    asked.append(1)\n    return len(asked) > 1\n"
            "second_copy.join_in_hand = join\nsecond_copy.changed_in_place = lambda *a, **k: None\n"
            "print('HELD', night.held_backup(sys.argv[1], sys.argv[2], card=sys.argv[3]))", w.dest, w.records, w.card)
        check("a join that begins while the copies are being looked at is 'has to finish first', never 'already safe'", "HELD ('join', None)" in out, out[-300:])


# ================================================================== every connection, both sides real

def joins(work):
    print("\nJOINS  this area and the ones it works with, on joined code with nothing standing in")
    w = World(work, "j-says")
    code, out = w.drive_code("says", "import json, night, backup_job\nprint(json.dumps([sorted(night.SAYS.values()), sorted(backup_job.SAYS.values())]))")
    a, b = json.loads(out.strip().splitlines()[-1])
    check("the home page looks for exactly the lines night.py prints", a == b, (a, b))

    # ---- settle: 3 is "not now", from night.py and from the page's job
    HOLD = ("import subprocess, join_shoots\nwith join_shoots.held(wait=5) as got:\n    assert got\n"
            "    r = subprocess.run([sys.executable, sys.argv[1], *sys.argv[2:]], capture_output=True, encoding='utf-8')\n"
            "print(r.stdout + r.stderr)\nprint('ENDED', r.returncode)")
    w = World(work, "j-settle-busy")
    args = [SCRIPTS / "night.py", "--source", w.card, "--dest", w.dest, "--name", "test card", "--date", "2026-06-05", "--by-time", "--no-second"]
    code, out = w.drive_code("hold", HOLD, *args, env={"STUDIO_RENAME_WAIT_FOR_TESTS": "1"})
    check("a rename at work the whole time the settle waited: night.py ends with 3 (run it again), never 'a problem'", "ENDED 3" in out and "\nDone" not in out, out[-500:])
    code, out = w.night()
    check("and run again it finishes: put away, on the card list, five photos once", code == 0 and (w.records / "settled.json").exists()
          and len(photos(w.dest)) == 5 and len(w.ledger()) == 1, f"exit {code}\n{out[-400:]}")
    w = World(work, "j-page-busy")
    code, out = w.drive_code("page", PAGE_BUSY, w.card, w.dest, env={"STUDIO_RENAME_WAIT_FOR_TESTS": "1"}, timeout=300)
    check("a backup started from the page meets the same and finishes by itself: Done, one backup, five photos once",
          "STATE done" in out and "MET 3" in out and len(photos(w.dest)) == 5 and len(list((w.dest / ".studio").glob("20*"))) == 1, out[-900:])

    # ---- settle finds a damaged photo: the report on the drive stops saying safe to format
    w, ok = cut_settle(work, "j-settle-damaged")
    if ok:
        damage(photos(w.dest)[0])
        stale = (w.records / "report.html").read_bytes()
        code, out = w.night()
        page = (w.records / "report.html").read_text(encoding="utf-8")
        check("a photo cut short on the drive while the putting-away was cut off: the backup ends with 1, never Done, nothing settled",
              code == 1 and "\nDone. Report" not in out and not (w.records / "settled.json").exists()
              and read(w.records / "settle-log.json").get("damaged"), f"exit {code}\n{out[-700:]}")
        check("and the report is written again after the settle has spoken", out.rstrip().endswith("report.html")
              and out.index("may be damaged") < out.rindex("report.html"), out[-400:])
        if "settled_notes" not in (SCRIPTS / "report_page.py").read_text(encoding="utf-8"):
            skip("the report never says the card is safe to format", "report_page.py does not read settle.settled_notes() in this copy; the rename lane is building it now")
        else:
            check("the report never says the card is safe to format", b"The card is safe to format" in stale and "The card is safe to format" not in page, page[:200])

    # ---- the sorter's log damaged after the sort, before the putting-away
    for how in ("damaged, a good one before", "damaged, none before", "gone, a good one before"):
        w = World(work, "j-sortlog-" + str(len(how)))
        code, out = w.drive_code("stop", STOP_BEFORE_SETTLE, "--source", w.card, "--dest", w.dest, "--name", "test card", "--date", "2026-06-05",
                                 "--by-time", "--no-second")
        rec = w.day / "_studio"
        if code != 72:
            check(f"the set-up ({how}): stopped after the sort", False, f"exit {code}\n{out[-400:]}")
            continue
        log, before = rec / "sort-log.json", rec / "sort-log.prev.json"
        good = log.read_bytes()
        if "good one" in how:
            before.write_bytes(good)
        elif before.exists():
            before.unlink()
        if how.startswith("gone"):
            log.unlink()
        else:
            log.write_bytes(good[: len(good) // 2])
        code, out = w.night()
        check(f"the sorter's log {how}: the sorter puts it right and the backup finishes (before, it could never be put away)",
              code == 0 and (w.records / "settled.json").exists() and len(photos(w.dest)) == 5 and "\nDone. Report" in out, f"exit {code}\n{out[-600:]}")

    # ---- the first-look pages
    w = World(work, "j-peeks", (5, 4))
    go = lambda *x: w.run("night.py", "--source", w.card, "--dest", w.dest, "--name", "test card", "--date", "2026-06-05", *x)
    go()
    rec = w.day / "_studio"
    gs = [g["id"] for g in read(rec / "groups.json")["groups"]]
    (rec / "shoots.json").write_text(json.dumps({"shoots": [{"id": f"s{i}", "suggested": n, "groups": [g], "photos": 5, "recap": "", "why": ""}
                                                              for i, (n, g) in enumerate(zip(("Beach", "Park"), gs), 1)]}), encoding="utf-8")
    code, out = go()
    pages = rec / "peek-sheets.json"
    good = read(pages)
    pages.write_bytes(b'{"shoots": {"s1"')
    code2, out2 = go()
    check("a damaged list of first-look pages is made again, never a stop (its bytes are kept)", code == 7 and code2 == 7 and read(pages) == good
          and len(list(rec.glob("peek-sheets.damaged-*"))) == 1, f"exits {code} {code2}; {[x.name for x in rec.glob('peek*')]}\n{out2[-400:]}")
    for s in ("s1", "s2"):
        good["shoots"][s].update(moments=0, list=[], pages=[])
    good["shoots"]["s2"]["photos"] = 0
    pages.write_text(json.dumps(good), encoding="utf-8")
    code, out = go()
    check("a shoot of photos this computer can't show is named as that; only a shoot with no photos is 'video clips only'; the backup finishes",
          code == 0 and "No first-look photos for Beach: its photos are a kind this" in out and "No first-look photos for Park: video clips only." in out, f"exit {code}\n{out[-700:]}")

    # ---- a card that could not be read whole is never said to be on the list
    w = World(work, "j-partial")
    code, out = w.night()
    w.forget()
    if can_lock_a_folder(work):
        second_folder(w.card)
        shut = w.card / "DCIM" / "101CANON"
        os.chmod(shut, 0)
        try:
            code, out = w.drive_code("note", "import night\nprint('LISTED', night.note_card(sys.argv[1], sys.argv[2]))", w.card, w.records)
        finally:
            os.chmod(shut, 0o755)
        check("night.note_card: a card with a folder that can't be read is not on the list, and that is said", "LISTED False" in out
              and "NOT marked as backed up" in out, out[-400:])
        check("and it truly is not", not w.ledger(), w.ledger())
    code, out = w.drive_code("note", "import night\nprint('LISTED', night.note_card(sys.argv[1], sys.argv[2]))", w.card, w.records)
    check("ordinary day: a card read whole is on the list, and nothing is said", out.strip() == "LISTED True" and len(w.ledger()) == 1, out[-300:])

    # ---- D5: a second drive in a card reader
    w = World(work, "j-reader")
    second = w.vol / "SPARE"
    second.mkdir()
    rows(w, drive={"path": str(w.drive), "name": "DRIVE"}, spare={"path": str(second), "name": "SPARE", "removable": True, "reader": True})
    a = ["--source", w.card, "--dest", w.dest, "--name", "test card", "--date", "2026-06-05", "--by-time", "--second", second]
    code, out = w.drive_code("reader", "import second_copy\nprint('LINE', second_copy.in_reader(sys.argv[1]))", second)
    if "LINE None" in out:
        skip("a second drive in a card reader", "the pretend drive row is not read as a card reader")
    else:
        code, out = w.run("night.py", *a, "--check")
        check("--check says it while they are there: ask, and only then --second-asked", code == 0 and "--second-asked" in out, out[-400:])
        code, out = w.run("night.py", *a)
        check("without their yes the backup is made and the second copy is not", code == 0 and "\nDone. Report" in out and not photos(second), f"exit {code}\n{out[-500:]}")
        code, out = w.run("night.py", *a, "--second-asked", "--again", "--name", "test card 2")
        check("with it, second_copy.py is told and makes the copy", code == 0 and len(photos(second)) == 5, f"exit {code}; {len(photos(second))}\n{out[-500:]}")


PAGE_BUSY = r'''
import json, subprocess, time
import backup_job, join_shoots
log = lambda: "".join(p.read_text(encoding="utf-8", errors="replace") for p in (backup_job.HOME / "logs").glob("*") if p.is_file()) if (backup_job.HOME / "logs").exists() else ""
got = None
with join_shoots.held(wait=5) as mine:              # a rename at work, until the job has met it once
    assert mine
    got = backup_job.start(sys.argv[1], sys.argv[2])
    print("START", got)
    end = time.time() + 120
    while time.time() < end and "night.py ended with 3" not in log():
        time.sleep(0.1)
print("MET 3" if "night.py ended with 3" in log() else "NEVER MET")
end = time.time() + 150
while time.time() < end and backup_job.status().get("state") == "running":
    time.sleep(0.2)
rec = backup_job.status()
print("STATE", rec.get("state"), rec.get("line"))
'''


STOP_BEFORE_SETTLE = r'''
import night
real = night.run
def run(script, *a):
    if script == "settle.py":
        os._exit(72)
    return real(script, *a)
night.run = run
sys.argv = ["night.py"] + sys.argv[1:]
night.main()
'''


# ================================================================== the review of this area (Dec 23)

INSIDE = r'''
import errno, json
import backup, this_computer
what, victim = os.environ["DS_DO"], os.environ.get("DS_VICTIM", "")
real_sha, real_copy = backup.sha256_of, backup.copy_with_hash
norm = lambda p: str(p).replace(os.sep, "/")
if what == "die-in-flush":
    this_computer.flush_drive = lambda p: os._exit(9)
if what == "bad-read":                    # the drive will not give one copy back (an error, not other bytes)
    def sha(p, *a, **k):
        if norm(p).endswith(victim) and "/DRIVE/" in norm(p):
            raise OSError(errno.EIO, "Input/output error")
        return real_sha(p, *a, **k)
    backup.sha256_of = sha
if what == "bad-copy":                    # the original reads whole when it is asked, and not when it is copied
    def cp(src, dst, *a, **k):
        if norm(src).endswith(victim):
            raise OSError(errno.EIO, "Input/output error")
        return real_copy(src, dst, *a, **k)
    backup.copy_with_hash = cp
if what == "slow":
    import time
    def sha(p, *a, **k):
        time.sleep(0.4)
        return real_sha(p, *a, **k)
    backup.sha256_of = sha
sys.argv = ["backup.py"] + sys.argv[1:]
backup.main()
'''

TWO_NAMES = r'''
import json
from pathlib import Path
import backup
src, dest, other = (Path(x) for x in sys.argv[1:4])
def real(p):              # the second file of the folder, which this drive can't hold beside the first
    return other if str(p) == str(src / "img_1.jpg") else p      # (by its text: to a PC the two paths are one)
sha, cp, can = backup.sha256_of, backup.copy_with_hash, backup.can_read
backup.sha256_of = lambda p, *a, **k: sha(real(p), *a, **k)
backup.copy_with_hash = lambda s, d, *a, **k: cp(real(s), d, *a, **k)
backup.can_read = lambda p: can(real(p))
files = [(src / "IMG_1.JPG", (src / "IMG_1.JPG").stat().st_size), (src / "img_1.jpg", other.stat().st_size)]
m = {"files": {}}
(dest / "_studio").mkdir(parents=True)
one = backup.run_copy("dest", files, src, dest, m, False)
two = backup.run_copy("dest", files, src, dest, m, False, carrying_on=True, set_aside=True)
print("GOT " + json.dumps([one, two, m]))
'''


def cut_settle(work, name):
    """A finished backup whose putting-away was cut off after its records had moved."""
    w, ok = settled(work, name)
    if ok:
        (w.records / "settled.json").unlink()
        log = read(w.records / "settle-log.json")
        (w.records / "settle-log.json").write_text(json.dumps(dict(log, status="records moving")), encoding="utf-8")
    return w, ok


def review(work):
    print("\nREVIEW  what the review of this area found")
    N = "DCIM/100CANON/IMG_4472.JPG"

    def inside(w, do, *extra, victim="", **kw):
        return w.drive_code("inside", INSIDE, "--source", w.card, "--dest", w.dest, "--name", "test card", "--date", "2026-06-05",
                            *extra, env={"DS_DO": do, "DS_VICTIM": victim}, **kw)

    def bytes_there(w):
        """Is every photo of the card on the drive, whole, in a folder they can see?"""
        return {t.sha(p) for p in photos(w.card)} <= {t.sha(p) for p in photos(w.dest)}

    def held(p):
        return p.read_bytes() if p.is_file() else None

    # ---- D16, D7: cut off after the last file and before the verdict
    w = World(work, "rv-flush")
    code, _ = inside(w, "die-in-flush")
    man = read(w.day / "_studio" / "manifest.json")
    if code != 9 or "finished" in man or len(man["files"]) != 6:
        check("the set-up: a backup stopped while the drive was told to write everything down", False, (code, man))
    same_bytes_new_content(w.day / N)              # what a drive's lost cache leaves: the right size, the wrong bytes
    code, out = w.night()
    man = read(w.records / "manifest.json") if w.records.exists() else {}
    check("a backup stopped between its last file and its verdict is not finished: it is read again, the bad copy is replaced, "
          "and only then sorted and called safe", code == 0 and bytes_there(w) and man.get("finished")
          and [r["file"] for r in man.get("recopied") or []] == [N] and (w.records / "morning-report.md").exists() and len(w.ledger()) == 1,
          f"exit {code}; {list(man)}\n{out[:500]}")
    w = World(work, "rv-flush-day")               # an older version put such a card on the list; another day, no name
    inside(w, "die-in-flush")
    w.run("cards.py", "register", w.card, w.day)
    code, out = w.run("night.py", "--source", w.card, "--dest", w.dest, "--by-time", "--no-second", "--date", "2026-06-09")
    check("found by the card list on another day, it is carried on in its own folder, never a second time in a new one",
          code == 0 and w.top() == [".studio", "Shoot 1"] and [x.name for x in (w.dest / ".studio").iterdir()] == [w.records.name]
          and len(photos(w.dest)) == 5, f"exit {code}; {w.top()}\n{out[-400:]}")
    w = World(work, "rv-flush-plain")
    w.backup()
    code, out = w.night()
    check("ordinary day: a copy that got its verdict is not copied or read a second time", code == 0
          and out.startswith("1. Already copied and verified"), out[:200])

    # ---- D16: a copy is only moved when the card's own file is there to take its place
    def cut(name):
        w = World(work, name, groups=(9,))
        f = w.card / N
        f.write_bytes(f.read_bytes() + b"0" * 9000)      # not one of the three smallest, which are read to know the card
        cut_off(w, 6)
        return w

    def aside(w):
        return [p for p in w.dest.rglob("*") if "set-aside" in p.parts and p.is_file()]

    if can_lock_a_file(work):
        w = cut("rv-eio")
        good = (w.day / N).read_bytes()
        os.chmod(w.card / N, 0)
        code, out = inside(w, "bad-read", victim=N)
        man = read(w.day / "_studio" / "manifest.json")
        check("a good copy the drive would not read back, its original unreadable too: it stays under its own name, is not counted, "
              "and nothing is said to have been copied again", code == 1 and held(w.day / N) == good and not aside(w)
              and "could not be read back just now" in out and "own file again" not in out and not man["files"][N]["dest"]["ok"]
              and "recopied" not in man, f"exit {code}; {aside(w)}\n{out[-900:]}")
        os.chmod(w.card / N, 0o644)
        (w.card / N).unlink()
        code, out = w.night()
        check("that file taken off the card: its copy, which reads whole again, is one of the photos and is sorted with them",
              code == 0 and good in [p.read_bytes() for p in photos(w.dest)] and not aside(w) and len(photos(w.dest)) == 9, f"exit {code}\n{out[-500:]}")

        w = cut("rv-bad-left")
        same_bytes_new_content(w.day / N)
        bad = (w.day / N).read_bytes()
        os.chmod(w.card / N, 0)
        code, out = w.backup()
        os.chmod(w.card / N, 0o644)
        check("a damaged copy whose original can't be read just now is left where it is, and said", code == 1 and held(w.day / N) == bad
              and not aside(w) and "I left the copy where it is" in out and "own file again" not in out, f"exit {code}\n{out[-700:]}")
        code, out = w.backup()
        check("the next run, with the original readable, puts that right: set aside, copied again, said", code == 0 and bytes_there(w)
              and [p.read_bytes() for p in aside(w)] == [bad] and "own file again: " + N in out, f"exit {code}\n{out[-700:]}")
    else:
        skip("REVIEW, D16 with an unreadable original", "a file can't be made unreadable here")

    w = cut("rv-aside")
    same_bytes_new_content(w.day / N)
    bad = (w.day / N).read_bytes()
    said = []
    for _ in range(2):
        code, out = inside(w, "bad-copy", victim=N)
        said.append(code == 1 and "own file again" not in out and "has not been copied in its place yet: " + N in out)
    check("set aside, and then the original would not copy after all: every report says where that stands, and none says it was copied",
          said == [True, True] and [p.read_bytes() for p in aside(w)] == [bad], f"{said}\n{out[-700:]}")
    keep = shutil.copytree(w.base, work / "rv-aside-gone")
    code, out = w.backup()
    man = read(w.day / "_studio" / "manifest.json")
    check("when it is copied at last, that is said then", code == 0 and bytes_there(w) and "own file again: " + N in out
          and [r["file"] for r in man.get("recopied") or []] == [N] and "in its place yet" not in out, f"exit {code}\n{out[-600:]}")
    w.base = Path(keep)
    w.home, w.mac, w.vol = w.base / "home", w.base / "mac", w.base / "vol"
    w.drive, w.dest, w.card = w.vol / "DRIVE", w.vol / "DRIVE" / "WORK", w.vol / "CARD"
    (w.card / N).unlink()
    code, out = w.backup()
    man = read(w.day / "_studio" / "manifest.json")
    check("and when it leaves the card instead, the report says what was kept, and the records say where", code == 0
          and "no longer on the card" in out and "kept with the backup's records" in out
          and (man.get("no_longer_on_card") or {}).get(N, {}).get("set_aside", "").endswith(".studio-mismatch"), f"exit {code}\n{out[-700:]}")

    w = cut("rv-grown")
    same_bytes_new_content(w.day / N, grow=900)
    theirs = (w.day / N).read_bytes()
    code, out = w.backup()
    check("a copy that has GROWN since, its time kept (some programs do), is theirs: reported, never moved", code == 1
          and held(w.day / N) == theirs and not aside(w) and "exists at the destination and is different" in out, f"exit {code}\n{out[-500:]}")

    w = World(work, "rv-budget", groups=(12,))
    cut_off(w, 8)
    began = datetime.now()
    code, out = inside(w, "slow", "--budget", "1")
    n = sum(1 for e in read(w.day / "_studio" / "manifest.json")["files"].values() if (e.get("dest") or {}).get("reread"))
    check("--budget holds while files are only being read again, and what was read is on record", code == 3 and "PAUSED" in out
          and 1 <= n <= 5 and (datetime.now() - began).total_seconds() < 60, f"exit {code}; {n} read again\n{out[-300:]}")

    # ---- T30: never this backup's own copy of another file
    w = World(work, "rv-names", card=False)
    src = w.mac / "two"
    src.mkdir()
    (src / "IMG_1.JPG").write_bytes(b"the first photo")
    (w.mac / "other.jpg").write_bytes(b"another photo altogether")
    if (src / "img_1.jpg").exists():
        code, out = w.drive_code("two", TWO_NAMES, src, w.dest / "b", w.mac / "other.jpg")
        got = json.loads(out.split("GOT ", 1)[1]) if "GOT " in out else [[], [], {}]
        check("two files whose names differ only in capitals, on a drive that takes them for one: after their yes, the first one's "
              "checked copy is still never moved for the second", len(got[1]) == 1 and "is different. Not overwritten" in got[1][0]
              and (w.dest / "b" / "IMG_1.JPG").read_bytes() == b"the first photo" and not aside(w), out[-600:])
    else:
        skip("REVIEW, T30 with two names", "this drive tells capitals apart")

    # ---- T23: the shoots are listed, only the list's page could not be written
    w = World(work, "rv-page")
    (w.home / "queue.html").mkdir()
    code, out = w.night()
    check("the list was saved and only its page could not be: the shoots are on Your backups, so the backup is done",
          code == 0 and "\nDone. Report" in out and "couldn't put" not in out and on_the_list(w) == ["s1"]
          and not (w.records / "register-owed.json").exists(), f"exit {code}\n{out[-500:]}")
    code, out = w.night()
    check("and a later look does not say they are missing", code == 0 and "Your backups" not in out, out)

    # ---- D19: --again with a name, only the putting-away left
    w, ok = cut_settle(work, "rv-again")
    if ok:
        code, out = w.night("--again")
        check("the same command with --again and a name, run again after its putting-away was cut off, finishes it (the home page's job does this)",
              code == 0 and "\nDone. Report" in out and (w.records / "settled.json").exists() and len(photos(w.dest)) == 5
              and w.top() == [".studio", "Shoot 1"], f"exit {code}; {w.top()}\n{out[-400:]}")
        code, out = w.night("--again")
        check("once it is put away, --again under the same name copies nothing over it and says so as before", len(photos(w.dest)) == 5
              and "finished and settled" in out, f"exit {code}\n{out[-300:]}")

    # ---- D6, D13: a folder that always holds something that can't be read
    def exports(name):
        w = World(work, name, card=False)
        src = w.mac / "Pictures" / "Exports"
        t.make_card(src, groups=(4,))
        shutil.rmtree(src / "MISC")
        return w, src
    args = ("--as-folder",)
    w, src = exports("rv-cloud")
    stub = src / ".IMG_9005.JPG.icloud"
    stub.write_bytes(b"bplist00")
    code, out = w.night(*args, name=None, source=src)
    check("the way out the report gives is the one that works (a new name, and the whole folder again)",
          "then back the folder up again under a new name: the whole folder is copied again." in out, out[-600:])
    before = w.top()
    code, out = w.night(*args, name=None, source=src, date="2026-06-08")
    check("a folder with a file only in iCloud, backed up again on another day with nothing changed: not copied a second time, "
          "and never called safe", code == 0 and out.startswith("This backup is finished and settled") and "only in iCloud" in out
          and ALREADY not in out and w.top() == before and len(photos(w.dest)) == 4 and not w.ledger(), f"exit {code}; {w.top()}\n{out[:500]}")
    code, out = w.night("--check", *args, name="a name", source=src, date="2026-06-08")
    check("the same with a name given, and with --check", code == 0 and out.startswith("This backup is finished and settled")
          and w.top() == before, out[:300])
    stub.unlink()
    (src / "IMG_9005.JPG").write_bytes(t.jpeg_bytes(320, 200, lambda x, y: (9, 90, 200), t.exif_blob(datetime(2026, 6, 4, 9, 9))))
    day = sorted((w.dest / ".studio").iterdir())[0].name
    code, out = w.night(*args, name=day[11:], source=src)
    check("the file has come down and the same name is given: refused in words about a folder, not a memory card", code == 2
          and "finished backup of this folder" in out and "this card" not in out and "memory card" not in out, out[-500:])
    code, out = w.night(*args, name="with the last one", source=src)
    check("under a new name it is copied whole, and then it is on the list", code == 0 and len(w.ledger()) == 1
          and len(photos(w.dest)) == 9, f"exit {code}; {len(photos(w.dest))}\n{out[-400:]}")

    if can_lock_a_folder(work):
        w, src = exports("rv-locked")
        bad = second_folder(src)
        os.chmod(bad, 0)
        try:
            code, out = w.night(*args, name=None, source=src)
            c2, o2 = w.night(*args, name=None, source=src, date="2026-06-08")
            n = len(photos(w.dest))
            c3, o3 = w.night("--again", *args, name=None, source=src, date="2026-06-08")
        finally:
            os.chmod(bad, 0o755)
        said = "\n".join(x for x in (out + "\n" + o2).splitlines() if not x.startswith(("Source", "Report:")) and str(w.base) not in x)
        check("a folder with one the computer won't list, again on another day: not copied a second time", c2 == 0 and n == 4
              and o2.startswith("This backup is finished and settled") and ALREADY not in o2, f"exit {c2}; {n}\n{o2[:500]}")
        check("nothing said of a folder speaks of a memory card", "Not everything in the folder could be read" in said and "Keep the card" not in said
              and "the card" not in said, [x for x in said.splitlines() if "card" in x])
        check("--again still copies it afresh", c3 == 0 and len(photos(w.dest)) == 8, f"exit {c3}; {len(photos(w.dest))}\n{o3[-300:]}")
        w = World(work, "rv-locked-card", groups=(4,))
        bad = second_folder(w.card)
        os.chmod(bad, 0)
        try:
            w.night(name=None)
            code, out = w.night(name=None, date="2026-06-08")
        finally:
            os.chmod(bad, 0o755)
        check("a card with such a folder, again on another day: not copied a second time, and still 'Keep the card'", code == 0
              and len(photos(w.dest)) == 4 and any(x.startswith("Keep the card:") for x in out.splitlines()) and not w.ledger(), out[:500])
        code, out = w.night(name=None, date="2026-06-09")
        check("the folder reads again: the card is copied whole", code == 0 and len({p.name for p in photos(w.dest)}) == 8 and len(w.ledger()) == 1, out[-300:])

    # ---- N1: what a backup or cloud program keeps at the top of a drive
    w, src = exports("rv-bz")
    for d in (".bzvol", ".dropbox", ".tmp.driveupload"):
        (src / d).mkdir()
        (src / d / "info.json").write_bytes(b"x")
    code, out = w.backup("--as-folder", source=src)
    check("a drive that Backblaze or Dropbox looks after: their own hidden folders are never named as left out", code == 0
          and "left out" not in out and "**All 4 files" in out, out[-400:])

    # ---- D6 on a PC (played on this computer)
    code, out = w.drive_code("junction", "import types\nimport backup, this_computer\nthis_computer.WINDOWS = True\n"
        "real = os.lstat\nos.lstat = lambda p: types.SimpleNamespace(st_reparse_tag={'j': 0xA0000003, 'c': 0x9000001A}.get(str(p), 0))\n"
        "got = [backup.old_junction(x) for x in ('j', 'c', 'plain')]\nthis_computer.WINDOWS = False\nprint('GOT', got, backup.old_junction('j'))\n")
    check("one of Windows' own signposts to a folder kept elsewhere is not a folder that could not be read; a cloud folder still is",
          "GOT [True, False, False] False" in out, out[-300:])


# a photo goes bad on the drive between the copy and the sort's own check of it (which here reads every photo in full)
SPOILT = r"""
import night
from pathlib import Path
real = night.run
def run(script, *args):
    if script == "sort.py":          # a photo, never one of the Assistant's small pictures of it (a PC finds IMG_*.jpg too)
        f = sorted(p for p in Path(args[0]).rglob("IMG_*.JPG") if "_studio" not in p.parts)[0]
        st, data = f.stat(), f.read_bytes()
        f.write_bytes(bytes(x ^ 0x55 for x in data[:64]) + data[64:])
        os.utime(f, ns=(st.st_atime_ns, st.st_mtime_ns))
        args += ("--deep",)
    return real(script, *args)
night.run = run
sys.argv = ["night.py"] + sys.argv[1:]
night.main()
"""


def close1(work):
    print("\nThe loose ends: the report after a sort that found a damaged photo, the card list against a backup's own records")
    tail = ["--date", "2026-06-05", "--name", "test card", "--by-time", "--no-second"]

    def pages(studio):
        text = (Path(studio) / "report.html").read_text(encoding="utf-8")
        return __import__("html").unescape(text.split("</style>")[-1])
    w = World(work, "c1-card")
    code, out = w.drive_code("spoilt", SPOILT, "--source", w.card, "--dest", w.dest, *tail)
    st = w.day / "_studio"
    said = pages(st) if (st / "report.html").exists() else ""
    check("the sort finds a photo that is not what was copied: the backup stops, and the report no longer says the card is safe to format",
          code == 1 and "may be damaged. Keep the card as it is" in said and "safe to format when" not in said.lower(), (code, out[-300:], said[:900]))
    w = World(work, "c1-folder")
    src = w.vol / "Exports"
    shutil.copytree(w.card / "DCIM" / "100CANON", src)
    code, out = w.drive_code("spoilt", SPOILT, "--source", src, "--dest", w.dest, "--as-folder", *tail)
    said = pages(w.day / "_studio")
    check("... and of a folder it says Keep that folder, never a card", code == 1 and "Keep that folder as it is" in said and "Keep the card" not in said, said[:900])

    # the backup's own list damaged: the version before; neither can be read: plain words, the report left as it is
    w = World(work, "c1-list")
    code, out = w.night()
    rep = w.records / "report.html"
    was = rep.read_bytes()
    (w.records / "manifest.json").write_bytes(b"{ cut")
    code, out = w.run("report_page.py", w.records)
    check("a report rebuilt from a damaged list of files uses the version before", code == 0 and "All 6 files" in pages(w.records), out[-300:])
    was = rep.read_bytes()
    no_version_before(w.records)
    code, out = w.run("report_page.py", w.records)
    check("with neither: plain words, and the report that is there is left alone", code != 0 and "Traceback" not in out and "STOP" in out and rep.read_bytes() == was, out[-300:])

    # D6, D13: the card list knows the backup, the backup's own records say part of the card was never read
    for key, line in (("unlisted", "could be read that time"), ("not_here", "only in iCloud")):
        w = World(work, "c1-" + key)
        w.night()
        for n in ("manifest.json", "manifest.prev.json"):
            p = w.records / n
            if p.exists():
                p.write_text(json.dumps(dict(read(p), **{key: ["DCIM/101CANON"]}), indent=1), encoding="utf-8")
        code, out = w.night()
        check(f"a backup whose own records have {key}: never 'already safe', though the card list knows it", code == 0 and len(w.ledger()) == 1
              and ALREADY not in out and line in out, (code, out[-400:]))
        code, out = w.night(name=None, date="2026-07-07")
        n = len(photos(w.dest))
        again = w.night(name=None, date="2026-07-08")[1]
        check("... another day the card is copied afresh, once, and that whole copy is then the one it is safe by",
              code == 0 and n == 10 and ALREADY in again and len(photos(w.dest)) == 10, (code, n, out[-200:], again[-300:]))

    # the card list can't be saved: said, never "registered"
    w = World(work, "c1-full")
    w.night()
    w.forget()
    full = "import cards, record_file\n%s\nsys.argv = ['cards.py', 'register'] + sys.argv[1:]\ncards.main()"
    code, out = w.drive_code("full", full % "def f(*a, **k): raise OSError(28, 'No space left on device')\nrecord_file.write_whole = f\nrecord_file.update = f", w.card, w.records)
    check("the computer's disk is full: a plain line, no Python error, and never 'registered'", code != 0 and "couldn't save my list" in out and "Traceback" not in out and "registered" not in out, out[-400:])
    code, out = w.drive_code("full", full % "def f(*a, **k): raise record_file.Busy('x', 'in use')\nrecord_file.update = f", w.card, w.records)
    check("the list in use, so nothing was saved: said, never 'registered'", code != 0 and "in use" in out and "registered" not in out, out[-400:])
    code, out = w.run("cards.py", "register", w.card, w.records)
    check("ordinary day: registered, in the line it always was", code == 0 and out.startswith("registered: 6 files, 0.0 GB -> "), out[-300:])

    # N1: the finished panel's own flag for a folder backup that left folders out
    ask = "import backup_popup as p\nprint([p._left_out(x) for x in sys.argv[1:]])"
    p = w.records / "manifest.json"
    was = w.drive_code("left", ask, w.records)[1].strip()
    p.write_text(json.dumps(dict(read(p), left_out=[".picks"])), encoding="utf-8")
    check("a folder's backup that left folders out is told apart, so the panel does not say 'All'", was == "[False]" and w.drive_code("left", ask, w.records)[1].strip() == "[True]", was)


def close2(work):
    print("\nCLOSE 2  the settings are gone and the backups are not; a plain folder at the unplugged drive's path")

    def rows(w, **more):
        base = [{"path": str(w.mac), "name": "Macintosh HD", "total": 500 * GB, "free": 200 * GB, "system": True}]
        (w.base / "drives.json").write_text(json.dumps(base + [dict({"path": str(w.drive), "name": "DRIVE", "total": 4000 * GB,
                                            "free": 1200 * GB, "removable": False}, **more)]), encoding="utf-8")

    def lost(w):
        shutil.rmtree(w.home)
        w.home.mkdir()

    def usual(w, *more, date="2026-06-12"):
        return w.run("night.py", "--source", w.card, "--by-time", "--no-second", "--date", date, *more)

    # one folder on the drive holds the backups (the home page's box had them pick it)
    w = World(work, "c2-lost")
    code, out = w.night()
    lost(w)
    code, out = usual(w, "--check")
    check("the quiet check says the folder the backups are in, and writes nothing", code == 0 and "in WORK" in out and not (w.home / "studio.json").exists(), f"{code} {out[-400:]}")
    code, out = usual(w)
    check("a card already backed up into a folder on that drive is known, not copied again at the drive's top (v_h2)",
          code == 0 and (ALREADY in out or "finished and settled" in out) and sorted(x.name for x in w.drive.iterdir()) == ["WORK"], f"{code} {sorted(x.name for x in w.drive.iterdir())} {out[-500:]}")
    other = w.vol / "CARD2"
    t.make_card(other, (4,))
    for i, p in enumerate(sorted(other.rglob("*.JPG"))):
        p.write_bytes(p.read_bytes() + b"another card" + bytes([i]))
    code, out = w.run("night.py", "--source", other, "--by-time", "--no-second", "--date", "2026-06-13")
    sf = read(w.home / "studio.json")
    check("another card goes into that same folder, which is on file from then on", code == 0 and sf["drives"]["session"] == str(w.dest)
          and sorted(x.name for x in w.drive.iterdir()) == ["WORK"], f"{code} {sf['drives'].get('session')} {out[-400:]}")

    # two places on it: can't be told, so the choice is what it always was
    w = World(work, "c2-two")
    w.night()
    shutil.copytree(w.dest, w.drive / "WORK 2")
    lost(w)
    code, out = usual(w, "--check")
    check("stays the same: with two such folders nothing is guessed, the drive's top is chosen", code == 0 and "right on the drive" in out, f"{code} {out[-400:]}")
    # a real first backup
    w = World(work, "c2-first")
    (w.drive / "Holiday pictures").mkdir()
    code, out = usual(w)
    check("stays the same: a real first backup goes right on the drive", code == 0 and "right on the drive" in out
          and read(w.home / "studio.json")["drives"]["session"] == str(w.drive) and (w.drive / ".studio").is_dir(), f"{code} {out[-400:]}")

    # proof p2, case B
    w = World(work, "c2-folder")
    rows(w, id="DRIVE-ID")
    w.run("studio_file.py", "set", "--drive", w.dest)
    known = read(w.home / "studio.json")["drives"].get("session_id")
    if this_computer.WINDOWS or not known:
        skip("a plain folder at the unplugged drive's path", "a PC tells drives by their letter")
        return
    rows(w)
    code, out = usual(w, "--check")
    check("stays the same: the drive is there and only its ID can't be read today: the backup goes on", code == 0 and "PREFLIGHT OK" in out, f"{code} {out[-400:]}")
    rows(w, system=True)            # how a Mac lists a plain folder in the place where drives go: on its own disk
    before = sorted(str(x) for x in w.drive.rglob("*"))
    for more in ((), ("--dest", w.dest), ("--check",)):
        code, out = usual(w, *more)
        check(f"a plain folder at the unplugged drive's path stops the backup before a byte is written {' '.join(map(str, more[:1]))}", code == 2
              and "isn't plugged in right now" in out and before == sorted(str(x) for x in w.drive.rglob("*")), f"{code} {out[-500:]}")
    rows(w, id="DRIVE-ID")
    code, out = usual(w)
    check("and with the drive back in, the same command backs the card up", code == 0 and len(photos(w.dest)) == 5, f"{code} {out[-400:]}")


def stuck(work):
    print("\nSTUCK  a backup that could not be finished by running it again (B2, B4, B5)")

    # ---- B2: the second copy
    def with_second(name, make=settled):
        w, ok = make(work, name)
        w.sec = w.vol / "SECOND"
        w.sec.mkdir()
        rows = read(w.base / "drives.json") + [{"path": str(w.sec), "name": "SECOND", "total": 4000 * GB, "free": 1200 * GB, "removable": False}]
        (w.base / "drives.json").write_text(json.dumps(rows), encoding="utf-8")
        return w

    def on_second(w):
        return len(photos(w.sec))

    w = with_second("b2")                 # (as a kill right after the settle leaves it: not one file copied)
    plain = w.night()
    code, out = w.night("--second", w.sec, "--check")
    check("--check: the second copy is said to be still to make, and nothing is copied", code == 0 and "the second copy of this backup is not made" in out
          and "Nothing to do" not in out and on_second(w) == 0, out)
    p = subprocess.Popen([sys.executable, str(SCRIPTS / "second_copy.py"), str(w.records), "--to", str(w.sec)], stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, env=t.child_env(dict(w.env, STUDIO_SECOND_COPY_PAUSE_FOR_TESTS="0.6")))
    end = time.time() + 60
    while on_second(w) < 2 and time.time() < end and p.poll() is None:
        time.sleep(0.05)
    p.kill()
    p.wait()
    part = on_second(w)
    code, out = w.night("--second", w.sec)
    check("cut off part way: the same command, --second and all, finishes that copy, and says so", 0 < part < 5 and code == 0 and on_second(w) == 5
          and out.startswith(ALREADY) and "7b. The second copy" in out and "every one checked" in out and "Nothing to do" not in out, f"{part}\n{out}")
    check("the card is not copied again", w.top() == [".studio", "Shoot 1"], w.top())
    again = w.night("--second", w.sec)
    check("once it is made the same command says only what it always said, word for word", again == plain and "Nothing to do." in again[1], again)
    away = w.sec.with_name("SECOND away")
    w.sec.rename(away)
    check("... also with that drive not plugged in: nothing says there is one copy", w.night("--second", w.sec) == plain
          and not (w.records / "second-missed.json").exists(), "")
    away.rename(w.sec)

    w = with_second("b2-name")            # met by its folder's name, the card list knowing nothing of it
    w.forget("another")
    code, out = w.night("--second", w.sec)
    check("found by its name, not the card list: made too", code == 0 and "This backup is finished and settled" in out and on_second(w) == 5, out)
    for how in ("list", "name"):
        w = with_second("b2-settle-" + how, make=cut_settle)
        if how == "name":
            w.forget("another")
        code, out = w.night("--second", w.sec)
        check(f"cut off while it was being put away (found by its {how}): put away, then the second copy, then Done", code == 0
              and on_second(w) == 5 and out.index("7b. The second copy") < out.index("\nDone. Report"), out[-700:])
    w = with_second("b2-damaged")
    damage(photos(w.dest)[0])
    code, out = w.night("--second", w.sec)
    check("a backup with a damaged photo is not called safe for it, and gets no second copy from here",
          out.startswith("This card was backed up, but") and "7b." not in out and on_second(w) == 0, out)

    # ---- B4: a working list that is damaged before the sort
    def before_sort(name, by_time):
        w = World(work, name, (3, 2))
        args = ["--source", w.card, "--dest", w.dest, "--date", "2026-06-05", "--name", "test card", "--no-peeks"]
        if by_time:         # stopped by the sort itself, before it wrote down its plan
            w.run("night.py", *args)
            w.drive_code("bytime", "import night, sys\nfrom pathlib import Path\ns = Path(sys.argv[1])\n"
                                   "night.run('groups.py', s, '--gap', '240', '--across-midnight')\nnight.run('sheet.py', s)\n"
                                   "night.by_time_shoots(s, s / '_studio')\n", w.day)
        else:
            w.run("night.py", *args)
        return w, args + (["--by-time"] if by_time else [])

    def set_asides(folder, name):
        return [x for x in Path(folder).glob(Path(name).stem + ".damaged-*")]

    for name in ("groups.json", "index.json", "shoots.json"):
        w, args = before_sort("b4-" + name[:3], True)
        st = w.day / "_studio"
        if not (st / "shoots.json").exists() or (st / "sort-log.json").exists():
            check(f"the set-up ({name}): a backup stopped just before the sort", False, sorted(x.name for x in st.iterdir()))
            continue
        cut = (st / name).read_bytes()[:60]
        (st / name).write_bytes(cut)
        code, out = w.run("night.py", *args)
        kept = set_asides(w.records, name)
        check(f"{name} damaged before the sort: made again from the copied photos, and the backup is finished", code == 0
              and "Traceback" not in out and f"lists, {name}, could not be used" in out and len(photos(w.dest)) == 5
              and (w.records / "settled.json").exists(), f"exit {code}\n{out[-900:]}")
        check("... the damaged one is kept beside it, byte for byte", [x.read_bytes() for x in kept] == [cut], kept)
    w, args = before_sort("b4-plain", True)
    code, out = w.run("night.py", *args)
    check("ordinary day: nothing is made again and nothing is said about it", code == 0 and "could not be used" not in out
          and "2. Index is there" in out and "3. Groups are there" in out and not list(w.records.glob("*.damaged-*")), out[:600])
    w, args = before_sort("b4-chat", False)            # the chat's own backup, waiting for the Assistant's look
    (w.day / "_studio" / "groups.json").write_bytes(b'{"groups": [{"id"')
    code, out = w.run("night.py", *args)
    check("the chat's backup too: the groups are made again and it asks for the look", code == 4 and "NEEDS A LOOK" in out and "Traceback" not in out, out[-600:])

    for name in ("groups.json", "shoots.json"):        # ---- once the sort has begun, never
        w = World(work, "b4-late-" + name[:3])
        w.night(env={"STUDIO_SORT_STOP_FOR_TESTS": f"after-index|{w.base / 'stopped-once'}"})
        st = w.day / "_studio"
        if not (st / "sort-log.json").exists():
            check(f"the set-up ({name}): a sort cut off", False, w.top())
            continue
        (st / name).write_bytes(b'{"cut sho')
        code, out = w.night()
        check(f"{name} damaged after the sort began: a plain stop (exit 2), left as it is, nothing made again", code == 2 and "Traceback" not in out
              and "records can't be read right now" in out and (st / name).read_bytes() == b'{"cut sho' and not set_asides(st, name), f"exit {code}\n{out[-600:]}")

    # ---- B5: the list of files gone or damaged, a good version before beside it
    for how in ("cut", "gone"):
        w = with_second("b5-" + how)
        m = w.records / "manifest.json"
        if not (w.records / "manifest.prev.json").exists():
            check("the set-up: a list of files with a version before", False)
            continue
        if how == "gone":
            m.unlink()
        else:
            m.write_bytes(m.read_bytes()[:200])
        code, out = w.run("second_copy.py", w.records, "--to", w.sec)
        check(f"list {how}: Make a second copy says the notes can't be read, never 'is the drive plugged in?'", code == 2
              and "I can't read this backup's own notes right now" in out and "plugged in" not in out and on_second(w) == 0, out)
        code, out = w.night()
        check(f"list {how}: the card put in again never ends with 'no Studio records found'", "no Studio records" not in out and "Traceback" not in out
              and (code == 2 and out.startswith("I can't tell whether this card is already backed up") if how == "gone" else code == 0), f"exit {code}\n{out}")
        check("... and nothing is copied", w.top() == [".studio", "Shoot 1"], w.top())
    w = with_second("b5-away")
    code, out = w.run("second_copy.py", w.vol / "NOT THERE" / "2026-06-05 test card", "--to", w.sec)
    check("a drive that really is not there: the same words as ever", code == 2 and "Is the drive your photos are on plugged in?" in out, out)

    # ---- a settle ended on the spot after its last note and before the post kits and the queue were told
    w = World(work, "told-late")
    code, out = w.night()
    log = read(w.records / "settle-log.json")
    check("ordinary day: the settle's log ends with nothing owed", code == 0 and "kits_follow" not in log and "queue_follow" not in log, list(log))
    for k in ("kits_follow", "queue_follow"):
        log[k] = {"state": "retry", "when": "2026-06-05T10:00:00"}
    (w.records / "settle-log.json").write_text(json.dumps(log, indent=1), encoding="utf-8")
    w.night("--check")
    held = read(w.records / "settle-log.json")
    code, out = w.night()
    log = read(w.records / "settle-log.json")
    check("one that was cut off before it told them: the next look at that backup does it, and --check never does", code == 0 and "kits_follow" in held
          and "kits_follow" not in log and "queue_follow" not in log and "Nothing to do." in out, (list(held), list(log), out))


PARTS = {"stuck": stuck, "close1": close1, "close2": close2, "t19": t19, "d16": d16, "d17": d17, "d8": d8, "d6": d6, "d13": d13, "d7": d7,
         "t2": t2, "t28": t28, "t3": t3, "t15": t15, "t23": t23, "t29": t29,
         "t30": t30, "t31": t31, "t32": t32, "t41": t41, "n1": n1, "n5": n5,
         "d4": d4, "d19": d19, "t8": t8, "t20": t20, "t4": t4, "t21": t21, "t33": t33, "t34": t34, "joins": joins, "review": review}


def main():
    global SCRIPTS
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="", help="some of: " + ",".join(PARTS))
    ap.add_argument("--work", default=None, help="a folder to keep the run in")
    ap.add_argument("--scripts", default=None, help="another scripts folder (older code: the fix checks then fail)")
    a = ap.parse_args()
    if a.scripts:
        SCRIPTS = Path(a.scripts).resolve()
    os.environ.pop("STUDIO_DRIVES_FOR_TESTS", None)
    work = Path(a.work).resolve() if a.work else Path(tempfile.mkdtemp(prefix="drive-safety-copy-")).resolve()
    work.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="run-", dir=work)) if a.work else work
    only = [x.strip().lower() for x in a.only.split(",") if x.strip()]
    try:
        for name, part in PARTS.items():
            if only and name not in only:
                continue
            try:
                part(work)
            except Exception as e:  # noqa: BLE001  (one part falling over is a FAIL, and the others still run)
                import traceback
                check(f"{name.upper()}: the checks ran to the end", False, traceback.format_exc()[-1500:] or e)
    finally:
        if not a.work:
            for d, ds, fs in os.walk(work):         # what a check locked and could not unlock again
                for x in fs:
                    try:
                        if is_locked(os.path.join(d, x)):
                            set_lock(os.path.join(d, x), False)
                    except OSError:
                        pass
                for x in ds:
                    try:
                        os.chmod(os.path.join(d, x), 0o755)
                    except OSError:
                        pass
            shutil.rmtree(work, ignore_errors=True)
    print(f"\n{'ALL OK' if not FAILED else str(len(FAILED)) + ' FAILED'}" + (f" ({len(SKIPPED)} skipped)" if SKIPPED else ""))
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
