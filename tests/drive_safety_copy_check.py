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

Everything here is pretend: a scratch STUDIO_HOME, pretend drives (temp folders, STUDIO_DRIVES_FOR_TESTS), a pretend
card (a temp folder with a DCIM). Nothing on the screen, no browser, no real drive, no real card.

    python3 tests/drive_safety_copy_check.py [--only t19,d16,...] [--work <a folder to keep the run in>]
                                             [--scripts <another scripts folder>]   (to see a check fail on older code)
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pc_smoke as t  # noqa: E402

SCRIPTS = t.SCRIPTS
FAILED = []
SKIPPED = []
GB = 1024 ** 3
ALREADY = "This card is already safe"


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

    def ledger(self):
        p = self.home / "cards.json"
        return read(p).get("cards", {}) if p.exists() else {}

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
    check("night.py on it: stops in plain words (exit 2), no Python error", code == 2 and "Traceback" not in out, out[-600:])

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
          and f"{done[0]} already exists at the destination and is different. Not overwritten; check it by hand." in out,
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
elif canned:
    def changed_in_place(root, studio, card=None):
        assert card, "night.py hands the card over, since it is in at that moment"
        return json.loads(canned)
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
        (w.home / "cards.json").unlink()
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
        (w2.home / "cards.json").unlink()                    # found by its folder name, not by the card list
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
        (w.home / "cards.json").unlink()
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


def d8(work):
    print("\nD8   an already backed-up card whose copies are damaged is never called safe (the safe half)")
    BUT = "This card was backed up, but"
    w, ok = settled(work, "d8")
    if not ok:
        return
    args = ["--source", w.card, "--dest", w.dest, "--date", "2026-06-05", "--by-time", "--no-second"]
    ledger = json.dumps(w.ledger(), sort_keys=True)
    code, out = w.drive_code("d8", NIGHT_DRIVER, *args, env={"DS_CHANGED": json.dumps({"saved_again": 0, "damaged": 2})})
    check("two copies damaged (not the size they were copied at, nobody saved them): never 'already safe'; the line "
          "STARTS with \"This card was backed up, but\", exit 0",
          code == 0 and ALREADY not in out and out.startswith(BUT + " 2 of its photos on your drive are damaged: they are not "
                                                             "the size they were copied at, and nobody saved them. Say 'copy it again' for a fresh copy."), out[:400])
    check("nothing is copied unasked and nothing is put in the card list", w.top() == [".studio", "Shoot 1"] and json.dumps(w.ledger(), sort_keys=True) == ledger, w.top())
    code, out = w.drive_code("d8", NIGHT_DRIVER, *args, env={"DS_CHANGED": json.dumps({"saved_again": 0, "damaged": 1})})
    check("one damaged copy: the same line, said of one", code == 0 and out.startswith(BUT + " 1 of its photos on your drive is damaged: it is not the size it was copied at, and nobody saved it."), out[:300])
    code, out = w.drive_code("d8", NIGHT_DRIVER, *args, env={"DS_CHANGED": json.dumps({"saved_again": 2, "damaged": 0})})
    check("ordinary day: photos they edited and saved in place since the backup still read 'This card is already safe', word for word",
          code == 0 and out.splitlines()[0].startswith(f"{ALREADY}: 6 files backed up to {w.dest} on ") and out.splitlines()[0].endswith(". Nothing to do.")
          and BUT not in out, out[:300])
    code, out = w.night(name=None)
    check("ordinary day: on a version whose second-copy rules have no such look yet, exactly as before (already safe)",
          code == 0 and out.startswith(ALREADY + ":"), out[:300])
    code, out = w.drive_code("d8", NIGHT_DRIVER, *args, env={"DS_CHANGED": "raise"})
    check("the look itself failing changes nothing: the photos were found in place, so as before", code == 0 and out.startswith(ALREADY + ":"), out[:300])
    code, out = w.drive_code("d8", NIGHT_DRIVER, *args, "--name", "test card", "--again",
                             env={"DS_CHANGED": json.dumps({"saved_again": 0, "damaged": 2})})
    check("'copy it again' with the damaged backup's own name given: a stop that says to give the copy its own name, not the same line round again",
          code == 2 and 'Give this copy its own name, like "test card 2"' in out and w.top() == [".studio", "Shoot 1"], out[:400])
    # the other door: the same backup found by its folder name
    (w.home / "cards.json").unlink()
    code, out = w.drive_code("d8", NIGHT_DRIVER, *args, "--name", "test card", env={"DS_CHANGED": json.dumps({"saved_again": 0, "damaged": 2})})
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


PARTS = {"t19": t19, "d16": d16, "d17": d17, "d8": d8, "d6": d6, "d13": d13, "d7": d7}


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
            for d, ds, _ in os.walk(work):          # a folder a check locked and could not unlock again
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
