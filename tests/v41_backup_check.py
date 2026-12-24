#!/usr/bin/env python3
"""Nicole's v41, the backup you can watch and the one clear path after it (her handoff of Dec 15), and what was
mended underneath it. Everything is pretend: a scratch STUDIO_HOME, pretend drives (STUDIO_DRIVES_FOR_TESTS),
pretend cards (temp folders with a DCIM), no window (STUDIO_NO_WINDOWS_FOR_TESTS), never the real ~/.studio, never
/Volumes, never a person's own page server's port.

    python3 tests/v41_backup_check.py [--only copy,job,live,report,home] [--work <a folder to keep>]
    lockf -k <the shared chrome lock> python3 tests/guard.py 3000 python3 tests/v41_backup_check.py --chrome --only chrome

What it holds:
  copy    backup.py with STUDIO_BACKUP_PROGRESS unset prints, records and copies exactly what it does with it set
          (and what version 21 did, when git still has that commit); the small progress file is the only
          difference, it is true, and it can NEVER stop or slow a copy: a folder it can't write in, a folder in its
          place, a full disk, a reader holding it open, a PC refusing the replace (one try, never a wait)
  job     a backup started from a page: the count goes up file by file, the time left, the file last copied AND
          checked named only in the private notes (and it is on the drive, never the card); the day folder takes
          the typed name, and the typed name still reaches the shoot's folder when folders are named year first and
          the photos were taken today; the camera's own small file is not said on the home card; the card is
          exactly as it was and nothing new is on it
  live    /backup-live reads only the copy on the drive (never a link, never the card, never outside the backup's
          folder), only while a backup is copying; /backup-pic only a finished backup's own previews by number;
          /backup-open and /backup-box behind the same guards as their neighbours; "safe to format" and "every
          photo checked" only when the records say so; the second copy's folder at Start is folder NAMES, checked
  report  the report's steps 1, 2 and 3 and "Have a different shoot to back up?"; step 3's three states; the
          camera's small file in plain words, and a FOLDER's report never says "on the card"; the report server's
          second-folders routes (guards, names only), and a REAL second copy into a chosen folder, every byte
          checked; a second copy can never go on a card, the photo drive or inside the backup
  home    the Backing up panel is on the home page, above Your posting calendar
  chrome  (only with --chrome) the panel on the home page while a backup runs and when it is done, the note, and
          the report's steps by real presses

Every line says ok, FAIL or SKIP; exit 1 only when something FAILED. Python 3.9, standard library only.
"""
import os
import sys
import tempfile
from pathlib import Path

# the scratch home FIRST, before any script of the Assistant's is imported (several read STUDIO_HOME as they load)
_TMP = "/private/tmp" if os.path.isdir("/private/tmp") else None
_OWN_HOME = Path(tempfile.mkdtemp(prefix="v41-backup-home-", dir=_TMP)).resolve()
os.environ["STUDIO_HOME"] = str(_OWN_HOME)
os.environ["STUDIO_NO_WINDOWS_FOR_TESTS"] = "1"
os.environ["STUDIO_IDEAS_POPUP_FOR_TESTS"] = "off"
for _k in ("STUDIO_BACKUP_PROGRESS", "STUDIO_CARD_FOR_TESTS", "STUDIO_PICK_FOLDER_FOR_TESTS", "STUDIO_BACKUP_JOB_FOR_TESTS"):
    os.environ.pop(_k, None)

import argparse  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import re  # noqa: E402
import shutil  # noqa: E402
import socket  # noqa: E402
import subprocess  # noqa: E402
import time  # noqa: E402
import urllib.error  # noqa: E402
import urllib.request  # noqa: E402
from datetime import datetime, timedelta  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import backup_job_check as bj  # noqa: E402  (its pretend computer, cards and job helpers)
import backup_popup_check as bp  # noqa: E402  (its pretend computer with a page server and a stand-in job)
import chrome_drive  # noqa: E402

t = bj.t
SCRIPTS = t.SCRIPTS
VERSION_21 = "2aa725e"            # the commit version 21 was merged as: what v41 was built on
FAILED, SKIPPED, PASSED = [], [], [0]


def check(what, ok, detail=""):
    print(("  ok    " if ok else "  FAIL  ") + what + ("" if ok or detail == "" else f"\n        {str(detail)[-1500:]}"), flush=True)
    if ok:
        PASSED[0] += 1
    else:
        FAILED.append(what)


def skip(what, why):
    SKIPPED.append(what)
    print(f"  SKIP  {what}   [{why}]", flush=True)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def everything_on(folder):
    """Every file AND folder under a folder, by place: a card must come out of a backup with nothing new on it."""
    return sorted(p.relative_to(folder).as_posix() + ("/" if p.is_dir() else "") for p in Path(folder).rglob("*"))


def seen_text(html_text):
    """A page as someone reads it: no styles, no scripts, nothing marked hidden, tags out."""
    s = re.sub(r"<(style|script)[^>]*>.*?</\1>", "", html_text, flags=re.S)
    s = re.sub(r"<[^>]+>", " ", s)
    import html as _h
    return " ".join(_h.unescape(s).split())


def free_port():
    while True:
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            p = s.getsockname()[1]
        if not (8700 <= p <= 8899):
            return p


# ---------------------------------------------------------------- copy: backup.py and its progress file

def scrubbed(o):
    """A backup's list of files without what differs between any two runs (when, how long, where)."""
    if isinstance(o, dict):
        return {k: scrubbed(v) for k, v in o.items() if k not in ("started", "finished", "seconds", "work_seconds", "dest", "second", "when")}
    if isinstance(o, list):
        return [scrubbed(x) for x in o]
    return o


def one_backup(scripts, card, work, tag, env=None, more=()):
    """backup.py run once on the card, from this set of scripts: what it printed (places and seconds taken out),
    every copied file's hash, its list of files, the names of its records."""
    dest, home = work / tag, work / (tag + "-home")
    dest.mkdir()
    home.mkdir()
    e = t.child_env(dict({"STUDIO_HOME": str(home), "STUDIO_NO_WINDOWS_FOR_TESTS": "1"}, **(env or {})))
    if not env or "STUDIO_BACKUP_PROGRESS" not in env:
        e.pop("STUDIO_BACKUP_PROGRESS", None)
    r = subprocess.run([sys.executable, str(Path(scripts) / "backup.py"), "--source", str(card), "--dest", str(dest), "--name", "t", *map(str, more)],
                       capture_output=True, encoding="utf-8", errors="replace", env=e, timeout=300)
    out = (r.stdout or "").replace(str(dest), "<DEST>").replace(str(work), "<WORK>")
    out = re.sub(r"\d+(\.\d+)? s\b", "N s", out)
    out = re.sub(r"\d+ seconds?\b", "N seconds", out)
    files = {p.relative_to(dest).as_posix(): sha(p) for p in sorted(dest.rglob("*")) if p.is_file() and "_studio" not in p.parts}
    studio = next(iter(sorted(dest.rglob("_studio"))), None)
    man = json.loads((studio / "manifest.json").read_text(encoding="utf-8")) if studio else {}
    recs = sorted(p.name for p in studio.iterdir()) if studio else []
    return {"code": r.returncode, "out": out, "err": r.stderr or "", "files": files, "manifest": scrubbed(man), "records": recs, "raw": man, "dest": dest}


def version_21_scripts(work):
    """Version 21's scripts, read out of git into a scratch folder (git's own files are only read). None when this
    checkout has no such commit (a shallow copy, as GitHub makes), or no git."""
    out = work / "version-21"
    out.mkdir()
    try:
        ar = subprocess.run(["git", "-C", str(ROOT), "archive", VERSION_21, "plugins/the-engine/skills/studio-manager/scripts",
                             "plugins/the-engine/skills/assistant-make-a-reel/scripts"], capture_output=True, timeout=120)
        if ar.returncode != 0 or not ar.stdout:
            return None
        import io
        import tarfile
        with tarfile.open(fileobj=io.BytesIO(ar.stdout)) as tf:
            for m in tf.getmembers():
                if m.name.startswith("/") or ".." in Path(m.name).parts or not (m.isfile() or m.isdir()):
                    return None
            try:
                tf.extractall(str(out), filter="data")
            except TypeError:                           # an older Python has no filter; the members were checked above
                tf.extractall(str(out))
    except (OSError, subprocess.SubprocessError, Exception):  # noqa: BLE001
        return None
    s = out / "plugins" / "the-engine" / "skills" / "studio-manager" / "scripts"
    return s if (s / "backup.py").is_file() else None


def copy_checks(work):
    print("backup.py: the same copy, the same records, the same printed lines, with the progress file or without")
    work = work / "copy"
    work.mkdir()
    card = work / "EOS_DIGITAL"
    bj.card_at(card, bj.THREE)
    before, before_all = t.card_snapshot(card), everything_on(card)
    plain = one_backup(SCRIPTS, card, work, "plain")
    prog = work / "progress.json"
    told = one_backup(SCRIPTS, card, work, "told", {"STUDIO_BACKUP_PROGRESS": str(prog)})
    check("a backup with no progress file asked for: every file copied and checked, exit 0",
          plain["code"] == 0 and len(plain["files"]) == len(before) and all((v.get("dest") or {}).get("ok") for v in plain["raw"]["files"].values()), plain["out"][-600:] + plain["err"][-300:])
    check("... and what it copied is byte for byte the card", sorted(plain["files"].values()) == sorted(before.values())
          and sorted(k.split("/", 1)[1] for k in plain["files"]) == sorted(before))
    for what, key in (("the printed lines", "out"), ("what it says on its error output", "err"), ("every copied byte", "files"),
                      ("its list of files, every hash and every check", "manifest"), ("the names of its records", "records"), ("its exit code", "code")):
        check(f"with the progress file asked for, {what} are exactly the same", plain[key] == told[key],
              "" if key in ("files", "manifest") else f"{plain[key]!r}\n   vs\n{told[key]!r}")
    check("the printed lines never mention the progress file", "progress" not in told["out"].lower() and str(prog) not in told["out"] + told["err"])
    try:
        info = json.loads(prog.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        info = {"_": str(e)}
    sizes = sum(p.stat().st_size for p in card.rglob("*") if p.is_file())
    check("the progress file at the end: every file done, how many it copied, how many bytes, and marked final",
          info.get("done") == info.get("total") == len(before) and info.get("n") == len(before) and info.get("copied") == sizes and info.get("final") is True, info)
    last = info.get("last")
    check("... the file it names last was copied AND checked (its place in the backup as the records spell it, never a full path)",
          isinstance(last, str) and not os.path.isabs(last) and (told["raw"]["files"].get(last, {}).get("dest") or {}).get("ok") is True
          and (next(told["dest"].iterdir()) / last).is_file(), last)
    check("the card is exactly as it was after both, and nothing new is on it", t.card_snapshot(card) == before and everything_on(card) == before_all)
    check("nothing but the progress file was written outside the two backups", sorted(p.name for p in work.iterdir()) ==
          sorted(["EOS_DIGITAL", "plain", "plain-home", "told", "told-home", "progress.json"]), sorted(p.name for p in work.iterdir()))

    old = version_21_scripts(work)
    if old is None:
        skip("the same against version 21's own backup.py", "git does not have version 21's commit here")
    else:
        v21 = one_backup(old, card, work, "v21")
        for what, key in (("printed lines", "out"), ("copied bytes", "files"), ("list of files", "manifest"), ("records", "records"), ("exit code", "code")):
            now = plain[key]
            if key == "out":        # v26 drive safety: D7, one line more, said while the drive really writes the copy down
                now = "".join(x for x in now.splitlines(True) if not x.startswith("Making sure everything is written to "))
            elif key == "records":  # v26 drive safety: T19, the list of files keeps the version before beside it
                now = [x for x in now if x != "manifest.prev.json"]
            check(f"version 21's backup.py on the same card: the same {what} as v41's with nothing asked for", v21[key] == now,
                  "" if key in ("files", "manifest") else f"{v21[key]!r}\n   vs\n{now!r}")

    print("the progress file can never stop a copy")
    # a folder in its place; a place that isn't there; a folder nothing can be written in
    in_place = work / "a folder in its place.json"
    in_place.mkdir()
    r = one_backup(SCRIPTS, card, work, "dir", {"STUDIO_BACKUP_PROGRESS": str(in_place)})
    check("a FOLDER where the progress file should be: the backup is whole all the same, and the folder is left alone",
          r["code"] == 0 and r["files"] == plain["files"] and r["manifest"] == plain["manifest"] and r["out"] == plain["out"] and in_place.is_dir() and not any(in_place.iterdir()),
          r["out"][-400:] + r["err"][-400:])
    r = one_backup(SCRIPTS, card, work, "nowhere", {"STUDIO_BACKUP_PROGRESS": str(work / "no such folder" / "deeper" / "p.json")})
    check("a place that isn't there: the backup is whole, and no folder is made for it",
          r["code"] == 0 and r["files"] == plain["files"] and r["out"] == plain["out"] and not (work / "no such folder").exists(), r["err"][-400:])
    locked = work / "read only"
    locked.mkdir()
    if os.name != "nt" and hasattr(os, "geteuid") and os.geteuid() != 0:
        os.chmod(str(locked), 0o555)
        try:
            r = one_backup(SCRIPTS, card, work, "locked", {"STUDIO_BACKUP_PROGRESS": str(locked / "p.json")})
        finally:
            os.chmod(str(locked), 0o755)
        check("a folder nothing can be written in: the backup is whole", r["code"] == 0 and r["files"] == plain["files"] and r["out"] == plain["out"]
              and not any(locked.iterdir()), r["err"][-400:])
    else:
        skip("a folder nothing can be written in", "this computer lets this test write anywhere")
    r = one_backup(SCRIPTS, card, work, "empty-name", {"STUDIO_BACKUP_PROGRESS": ""})
    check("an empty name for it is the same as none", r["code"] == 0 and r["out"] == plain["out"] and r["files"] == plain["files"])
    # the second place of a backup (backup.py's own --second) is never told in the progress file: only the first copy
    prog2 = work / "progress-2.json"
    (work / "two-second").mkdir()
    r = one_backup(SCRIPTS, card, work, "two", {"STUDIO_BACKUP_PROGRESS": str(prog2)}, more=("--second", work / "two-second"))
    try:
        info2 = json.loads(prog2.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        info2 = {}
    check("with a second place asked of backup.py itself: only the first copy is told (done once, not twice over)",
          r["code"] == 0 and info2.get("done") == info2.get("total") == len(before) and info2.get("n") == len(before), (info2, r["out"][-300:]))
    check("the card is still exactly as it was", t.card_snapshot(card) == before and everything_on(card) == before_all)

    # in this process: the writer itself
    sys.path.insert(0, str(SCRIPTS))
    import backup
    import this_computer
    unit = work / "unit"
    unit.mkdir()
    p = backup.Progress(None, 5)
    p.tell(0)
    p.copied(10, "a", 1)
    p.tell(1, final=True)
    check("no file named: nothing is written anywhere", not any(unit.iterdir()) and p.path is None)
    f = unit / "p.json"
    p = backup.Progress(str(f), 400)
    t0 = time.time()
    stamps = set()
    for i in range(400):
        p.copied(1000, f"DCIM/IMG_{i}.JPG", i + 1)
        try:
            stamps.add(f.stat().st_mtime_ns)
        except OSError:
            pass
    took = time.time() - t0
    check("400 files in a blink: the file is written a few times, not 400 (at most about three a second)", len(stamps) <= max(3, int(took * 4) + 2), (len(stamps), took))
    p.tell(400, final=True)
    got = json.loads(f.read_text(encoding="utf-8"))
    check("... and the last write is always made: all 400, final", got["done"] == 400 and got["n"] == 400 and got["copied"] == 400000 and got["final"] is True and got["last"] == "DCIM/IMG_399.JPG", got)
    # a reader holding it open while it is written
    with open(str(f), "rb") as held:
        held.read(10)
        p.wrote = 0
        p.copied(1, "held.JPG", 400)
        check("a reader holding the file open (a Mac): the write still lands, nothing is raised", json.loads(f.read_text(encoding="utf-8"))["last"] == "held.JPG")
    # a full disk: the write itself fails
    real_write = Path.write_text

    def full(self, *a, **k):
        if self.name.startswith("p.json"):
            raise OSError(28, "No space left on device")
        return real_write(self, *a, **k)
    Path.write_text = full
    try:
        p.wrote = 0
        raised = None
        try:
            p.copied(1, "full.JPG", 400)
            p.tell(400, final=True)
        except BaseException as e:  # noqa: BLE001
            raised = e
    finally:
        Path.write_text = real_write
    check("a full disk under the progress file: nothing is raised into the copy, and the file keeps what it had",
          raised is None and json.loads(f.read_text(encoding="utf-8"))["last"] == "held.JPG", repr(raised))
    # a PC that refuses the replace because a program has the file open: ONE try, never a wait
    real_replace, was_windows, tries = os.replace, this_computer.WINDOWS, []

    def refuse(a, b):
        tries.append(1)
        raise PermissionError(13, "another program has it open")
    this_computer.WINDOWS = True
    os.replace = refuse
    try:
        t0 = time.time()
        raised = None
        try:
            for i in range(5):
                p.wrote = 0
                p.copied(1, f"pc-{i}.JPG", 400)
        except BaseException as e:  # noqa: BLE001
            raised = e
        took = time.time() - t0
    finally:
        os.replace, this_computer.WINDOWS = real_replace, was_windows
    check("a PC refusing the replace (a reader has the file open): the copy never waits on it: one try each, no three-second patience [fix]",
          raised is None and len(tries) == 5 and took < 1.0, f"{len(tries)} tries in {took:.2f} s, raised {raised!r}")
    check("... and the file is simply a step behind, to be told by the next write", json.loads(f.read_text(encoding="utf-8"))["last"] == "held.JPG")


# ---------------------------------------------------------------- job: a backup started from a page

def page_record(env):
    return bj.job(env, "status", "--page")[1]


def job_checks(work):
    print("A backup started from a page: file by file, and the name they typed")
    ok, how = t.pictures.ready()
    if not ok:
        skip("everything that needs a whole backup", how)
        return None
    base, home, env = bj.world(work, "job")
    dest = base / "drives" / "G PAPA" / "CLIENT WORK"
    dest.mkdir()
    card = base / "EOS_DIGITAL"
    bj.card_at(card, [(bj.D4.replace(hour=9), 7)])
    before, before_all = t.card_snapshot(card), everything_on(card)
    slow = dict(env, STUDIO_BACKUP_PAUSE_FOR_TESTS="1.2")    # the job looks about once a second: slower than that, every file is seen
    # a progress file left by an earlier backup must never be believed
    home.mkdir(exist_ok=True)
    (home / "backup-progress.json").write_text(json.dumps({"done": 999, "total": 999, "n": 999, "secs": 60, "last": "old/STALE.JPG", "final": True}), encoding="utf-8")
    code, got = bj.start(slow, card, dest, "--shoot-name", "Aurora")
    check("Start: {ok: true}", code == 0 and got == {"ok": True}, got)
    seen, lasts, on_drive, pages = [], [], [], []
    end = time.time() + 120
    while time.time() < end:
        r = bj.status(env)
        if r.get("state") != "running":
            break
        if r.get("step") == "copying":
            seen.append(r.get("done"))
            p = r.get("private") or {}
            if p.get("last") and p.get("session"):
                lasts.append(p["last"])
                on_drive.append((Path(p["session"]) / p["last"]).is_file())
            if len(pages) < 3 and r.get("seq"):
                pages.append(page_record(env))
        time.sleep(0.05)
    r = bj.wait(env)
    steps = sorted(set(x for x in seen if isinstance(x, int)))
    check("while it copies, the count goes up file by file (not in jumps of 25): nearly every count from 0 to 8 was seen",
          len(steps) >= 6 and max(b - a for a, b in zip(steps, steps[1:])) <= 2 and 999 not in steps, steps)
    check("... a count left by an earlier backup is never shown", 999 not in seen and "old/STALE.JPG" not in lasts, (seen[:5], lasts[:3]))
    check("... the file last copied and checked is named in the private notes only, as its place in the backup (never a full path)",
          len(set(lasts)) >= 5 and all(not os.path.isabs(x) and ".." not in Path(x).parts for x in lasts), lasts[:6])
    check("... and that file is on the DRIVE, in the backup's own folder, every time it was named", bool(on_drive) and all(on_drive), on_drive)
    blob = json.dumps(pages)
    check("... what a page may have while it runs: the counts, and no path, nothing private, no file's place",
          bool(pages) and all("private" not in x and "records" not in x for x in pages) and str(base) not in blob and "DCIM" not in blob
          and all(isinstance(x.get("seq"), int) for x in pages), blob[:600])
    check("the backup finished: done, every file", r.get("state") == "done" and r.get("done") == r.get("total") == len(before), json.dumps(r)[:600] + bj.log_of(home)[-1200:])
    if r.get("state") != "done":
        return None
    today = datetime.now().strftime("%Y-%m-%d")
    check("the folder the photos landed in while they copied carries the name they typed, not the weekday", r.get("backup") == f"{today} Aurora", r.get("backup"))
    folders = sorted(p.name for p in dest.iterdir() if p.is_dir() and not p.name.startswith("."))
    check("... and it became the shoot's own folder at the end, dated by the photos; the day folder is gone", folders == ["Aurora_06-04-26"], folders)
    check("the camera's own small file (a .ctg) is not said on the home card: the job's line is empty, and the record still knows it was set aside",
          not (r.get("line") or "") and (r.get("set_aside") or {}).get("kinds") == ["ctg"], (r.get("line"), r.get("set_aside")))
    records = Path(r["records"])
    index = json.loads((records / "index.json").read_text(encoding="utf-8"))
    manifest = json.loads((records / "manifest.json").read_text(encoding="utf-8"))
    check("every photo on the drive is byte for byte the card's, every copy checked, no problems", t.photos_match(dest, index, card)
          and all((v.get("dest") or {}).get("ok") for v in manifest["files"].values()) and not manifest.get("problems"))
    check("the card is exactly as it was, and nothing new is on it (no progress file, no picture, no folder)", t.card_snapshot(card) == before and everything_on(card) == before_all)
    check("the progress file is the job's own, in the Assistant's own folder on the computer", (home / "backup-progress.json").is_file()
          and json.loads((home / "backup-progress.json").read_text(encoding="utf-8")).get("total") == len(before))

    print("The typed name, with folders named year first")
    code, out = t.run("studio_file.py", "set", "--offered", "2", env=env)
    now = (datetime.now() - timedelta(minutes=10)).replace(microsecond=0)      # photos taken TODAY, a few minutes ago
    if now.date() != datetime.now().date():
        now = datetime.now().replace(hour=0, minute=0, second=1, microsecond=0)
    card2 = base / "CARD TODAY"
    bj.card_at(card2, [(now, 4)], first_number=8001)
    code, got = bj.start(env, card2, dest, "--shoot-name", "Bianca")
    r2 = bj.wait(env)
    folders = sorted(p.name for p in dest.iterdir() if p.is_dir() and not p.name.startswith("."))
    want = f"{now.strftime('%Y-%m-%d')} Bianca"
    check("photos taken today, folders named year first, a name typed: the shoot's folder gets the name they typed [fix]",
          r2.get("state") == "done" and want in folders and not [f for f in folders if "Shoot 1" in f], (folders, json.dumps(r2)[:300]))
    check("... its photos are in it, and nothing is left in a day folder", len(list((dest / want).glob("*.JPG"))) == 4
          and not [f for f in folders if f.endswith(" card")], sorted(x.name for x in (dest / want).iterdir()) if (dest / want).is_dir() else folders)
    card3 = base / "CARD JUNE"
    bj.card_at(card3, [(bj.D4.replace(hour=11), 3)], first_number=8101)
    code, got = bj.start(env, card3, dest, "--shoot-name", "Carmen")
    r3 = bj.wait(env)
    folders = sorted(p.name for p in dest.iterdir() if p.is_dir() and not p.name.startswith("."))
    check("photos from another day, year first: the shoot's folder gets the typed name and its photos' date (the day folder keeps the weekday's "
          "name with this naming: the photos' day is not known before they are copied)",
          r3.get("state") == "done" and "2026-06-04 Carmen" in folders and "card" in (r3.get("backup") or ""), (r3.get("backup"), folders))
    code, out = t.run("studio_file.py", "set", "--offered", "1", env=env)
    return base, home, env, dest, card, records, (Path(r2["records"]) if r2.get("records") else None, "Bianca")


# ---------------------------------------------------------------- live: the panel's routes on the home page's server

def live_checks(work):
    print("The Backing up panel's routes: the photo on the drive, never the card")
    w = bp.World(work / "live", free_port())
    (work / "live").mkdir()
    w.build()
    w.start()
    try:
        sess = w.gpapa / "CLIENT WORK" / "2026-12-14 Aurora"
        d = sess / "DCIM" / "100CANON"
        d.mkdir(parents=True)
        (d / "IMG_0001.JPG").write_bytes(t.jpeg_bytes(1200, 800, lambda x, y: (200, 30, 30)))
        (d / "IMG_0002.JPG").write_bytes(t.jpeg_bytes(1200, 800, lambda x, y: (30, 200, 30)))
        (d / "MVI_0003.MP4").write_bytes(b"\x00\x00\x00\x18ftypmp42" + b"not a real clip" * 50)
        # the card holds DIFFERENT pictures under the same names: anything read from it would show
        for n in ("IMG_0001.JPG", "IMG_0002.JPG", "IMG_0009.JPG"):
            (w.card / "DCIM" / "100CANON" / n).write_bytes(t.jpeg_bytes(1200, 800, lambda x, y: (30, 30, 220)))
        card_before = t.card_snapshot(w.card)
        priv = {"session": str(sess), "last": "DCIM/100CANON/IMG_0001.JPG", "shoot_name": "Aurora", "is_card": True, "source": str(w.card)}

        def live(**h):
            return w.http("GET", "/backup-live", **h)
        w.job(done=3, total=5, seq=3, left=125, backup="2026-12-14 Aurora", private=priv)
        code, first = live()
        check("while a backup copies: /backup-live gives a small JPEG of the photo just copied", code == 200 and first[:3] == b"\xff\xd8\xff" and 500 < len(first) < 400000, (code, len(first)))
        code, v = w.get("/backup-job")
        check("the job as the page draws it: the count, the time left in words, the file by its NAME, where it is going by name",
              v.get("done") == 3 and v.get("total") == 5 and v.get("seq") == 3 and v.get("file") == "IMG_0001.JPG" and v.get("left") == "About 2 minutes"
              and v.get("name") == "Aurora" and v.get("going") == "G PAPA › CLIENT WORK › 2026-12-14 Aurora", v)
        check("... and never a path, nothing private", bp.no_path(w, v) and "private" not in v and "DCIM" not in json.dumps(v) and str(sess) not in json.dumps(v), v)
        time.sleep(1.6)
        w.job(done=4, total=5, seq=4, private=dict(priv, last="DCIM/100CANON/IMG_0002.JPG"))
        code, second = live()
        check("the next photo copied: a different picture", code == 200 and second[:3] == b"\xff\xd8\xff" and second != first, (code, len(second)))
        check("the picture file it makes is in the Assistant's own folder on the computer, one file, never on the card or the drive",
              (w.home / "backup-live.jpg").is_file() and not list(sess.rglob("backup-live*")) and not list(w.card.rglob("backup-live*")))
        links = hasattr(os, "symlink") and os.name != "nt"
        bad = [("a place that climbs out with ..", "../../../outside the drive/x.jpg"),
               ("a full path (the card's own file)", str(w.card / "DCIM" / "100CANON" / "IMG_0009.JPG")),
               ("a file that is not there", "DCIM/100CANON/IMG_0404.JPG"),
               ("a video clip", "DCIM/100CANON/MVI_0003.MP4")]
        if links:
            os.symlink(str(w.card / "DCIM" / "100CANON" / "IMG_0009.JPG"), str(d / "LINK.JPG"))
            os.symlink(str(w.card / "DCIM"), str(sess / "TO THE CARD"))
            bad += [("a link to a photo on the card", "DCIM/100CANON/LINK.JPG"),
                    ("a photo reached through a linked FOLDER that leads to the card [fix]", "TO THE CARD/100CANON/IMG_0009.JPG")]
        for i, (what, last) in enumerate(bad):
            time.sleep(1.6)
            w.job(done=4, total=5, seq=10 + i, private=dict(priv, last=last))
            code, got = live()
            check(f"{what}: nothing new is read (the page keeps the picture it has)", (code == 204 and not got) or (code == 200 and got == second), (code, len(got)))
        w.job(done=4, total=5, seq=30, private=dict(priv, session=str(w.card), last="DCIM/100CANON/NOPE.JPG"))
        check("no place for the job's folder, or no file named: nothing", live()[0] in (200, 204))
        for what, rec in (("sorting (the copy is over)", {"step": "sorting"}), ("a backup that is done", {"state": "done", "step": "done"}),
                          ("a backup that stopped", {"state": "problem"})):
            w.job(private=priv, **rec)
            code, got = live()
            check(f"{what}: no live picture at all", code == 204 and not got, (code, len(got)))
        w.job()
        check("no backup: no live picture", live()[0] == 204)
        w.job(done=3, total=5, seq=3, private=priv)
        check("another website asking for the live picture is refused, and so is any other Host",
              live(headers={"Sec-Fetch-Site": "cross-site"})[0] == 403 and live(host="evil.example")[0] == 403 and live(host="127.0.0.1.evil.example:%d" % w.port)[0] == 403)
        check("the card is exactly as it was through all of it", t.card_snapshot(w.card) == card_before)

        print("Open the folder, the box on a page of its own, and the finished backup's photos")
        code, dd = w.post("/backup-open", {})
        check("Open the folder while it runs: asked of the server with nothing sent, answered ok, no path", code == 200 and dd == {"ok": True, "words": ""}, (code, dd))
        for what, kw, codes in (("another website's press", {"headers": {"Origin": "http://evil.example"}}, (403,)),
                                ("a cross-site press", {"headers": {"Sec-Fetch-Site": "cross-site"}}, (403,)),
                                ("another Host", {"host": "evil.example"}, (403,))):
            code, dd = w.post("/backup-open", {}, **kw)
            check(f"Open the folder refused: {what}", code in codes and (dd or {}).get("ok") is False, (code, dd))
        code, raw = w.http("POST", "/backup-open", raw=b"{}", headers={"Content-Type": "text/plain"})
        check("Open the folder refused: a form's kind of body", code in (400, 403, 415), code)
        code, dd = w.post("/backup-open", {"folder": str(w.outside)})
        check("Open the folder never takes a place from the page", code == 400 and dd.get("ok") is False, (code, dd))
        w.job()
        code, dd = w.post("/backup-open", {})
        check("... and with no backup there is nothing to open", code == 200 and dd.get("ok") is False and bp.no_path(w, dd), dd)

        c = __import__("http.client").client.HTTPConnection("127.0.0.1", w.port, timeout=30)
        c.request("GET", "/backup-box")
        resp = c.getresponse()
        body = resp.read().decode("utf-8")
        csp = resp.getheader("Content-Security-Policy") or ""
        c.close()
        check("/backup-box: Back up a card on a page of its own, which only the Assistant's own pages on this computer may frame",
              resp.status == 200 and "id='bk'" in body and "frame-ancestors" in csp and "127.0.0.1" in csp and "*;" not in csp and " * " not in f" {csp} "
              and "https:" not in csp, csp)
        check("... it never holds a path, and tells the page that framed it only 'close' or 'started'", str(w.work) not in body and "bk: 'close'" in body and "bk: 'started'" in body)
        check("... refused to another website and any other Host", w.http("GET", "/backup-box", headers={"Sec-Fetch-Site": "cross-site"})[0] == 403
              and w.http("GET", "/backup-box", host="evil.example")[0] == 403)

        rec = w.records("2026-12-14 Aurora")
        (rec / "previews").mkdir()
        for i in range(20):
            (rec / "previews" / ("p%02d.jpg" % i)).write_bytes(t.jpeg_bytes(64, 64, lambda x, y, i=i: (10 * i, 80, 80)))
        (rec / "previews" / "notes.txt").write_text("not a picture", encoding="utf-8")
        if links:
            os.symlink(str(w.card / "DCIM" / "100CANON" / "IMG_0009.JPG"), str(rec / "previews" / "a-link.jpg"))
        fin = datetime.now().isoformat(timespec="seconds")
        w.job(state="done", step="done", done=5, total=5, shoots=2, records=str(rec), finished=fin, backup="2026-12-14 Aurora", private=priv)
        code, v = w.get("/backup-job")
        check("a finished backup whose records say every copy was checked: Done, every photo checked, safe to format, See the report",
              v.get("state") == "done" and v.get("checked") is True and v.get("safe_format") is True and v.get("head") == "Done. Every photo checked."
              and (v.get("link") or {}).get("kind") == "report" and v.get("total") == 5 and v.get("fin") == fin, v)
        check("... 14 of its own previews at most, by number, and never a path", v.get("pics") == 14 and bp.no_path(w, v) and "previews" not in json.dumps(v), v.get("pics"))
        code, pic = w.http("GET", "/backup-pic?i=0")
        check("/backup-pic?i=0: one of the backup's own small previews", code == 200 and pic[:3] == b"\xff\xd8\xff")
        got = [w.http("GET", "/backup-pic?i=%s" % i)[0] for i in ("13", "14", "99", "-1", "abc", "0/../../manifest.json", "")]
        check("... only the numbers it listed: 13 yes; 14, 99, -1, words, a path: nothing", got == [200, 204, 204, 204, 204, 204, 204], got)
        if links:
            all_pics = [w.http("GET", "/backup-pic?i=%d" % i)[1] for i in range(14)]
            check("... a link among the previews is never read", all(b[:3] == b"\xff\xd8\xff" and len(b) < 5000 for b in all_pics), [len(b) for b in all_pics])
        check("... refused to another website", w.http("GET", "/backup-pic?i=0", headers={"Sec-Fetch-Site": "cross-site"})[0] == 403)
        sys.path.insert(0, str(SCRIPTS))
        import backup_popup
        box = backup_popup.card_box(v) or ""
        check("the home card on a reload: Done, the name with 'safe to format', and See the report as a button",
              "Done. Every photo checked." in box and "safe to format" in box and "class='bkrep' data-bk='report'" in box, box)
        # records that do NOT say every copy was checked; a sample; a backup that stopped; one still running
        for what, kw in (("a backup with a file whose check failed", {"ok": False}), ("a sample backup", {"sample": True})):
            rec2 = w.records("not whole " + what[:8], **kw)
            w.job(state="done", step="done", done=5, total=5, shoots=2, records=str(rec2), finished=fin, backup="x", private=priv)
            code, v2 = w.get("/backup-job")
            box = backup_popup.card_box(v2) or ""
            said = json.dumps(v2) + box
            check(f"{what}: never 'every photo checked', never 'safe to format', and nothing the done panel or the note would show",
                  v2.get("checked") is False and v2.get("safe_format") is False and "Every photo checked" not in said and "safe to format" not in said.lower()
                  and "fin" not in v2 and "pics" not in v2 and "bkrep" not in box, said[:500])
        w.job(state="problem", step="copying", done=2, total=5, line="The backup stopped before it finished.", finished=fin, private=priv)
        code, v3 = w.get("/backup-job")
        said = json.dumps(v3) + (backup_popup.card_box(v3) or "")
        check("a backup that stopped part way: never Done, never checked, never safe to format", v3.get("state") == "problem" and "Every photo checked" not in said
              and "safe to format" not in said.lower() and v3.get("safe_format") is False and "fin" not in v3, said[:400])
        w.job(done=5, total=5, seq=5, private=priv)
        code, v4 = w.get("/backup-job")
        said = json.dumps(v4) + (backup_popup.card_box(v4) or "")
        check("a backup still copying its last file: 5 of 5 is not Done", v4.get("state") == "running" and "Every photo checked" not in said and "safe to format" not in said.lower(), said[:300])
        js = backup_popup.JS
        check("the page shows the done panel and the note only for a backup whose records say checked (the page's own rule)",
              "v.state === 'done' && v.show && v.checked && v.fin" in js and "v.state !== 'done' || !v.checked || !v.fin" in js and "if (v.safe_format) mid.append(el('p', 'bkleft', BW.p_safe))" in js)
        check("the page keeps 14 small pictures at most, and asks for a live one only when a new photo has landed",
              "while (st.children.length > 14) st.lastChild.remove()" in js and "v.seq !== panSeq" in js)
        w.job()

        print("The second copy's folder, at Start")
        dest = {"d": 0, "name": "G PAPA", "path": ["CLIENT WORK", "2026"]}
        (w.lacie / "Client backups" / "2026").mkdir()
        base_body = {"source": "card", "card": "EOS_DIGITAL", "dest": dest, "shoot_name": "Aurora"}
        refusals = [("a path in place of folder names", {"d": 1, "name": "LaCie", "path": [str(w.outside)]}, (400,)),
                    ("climbing out with ..", {"d": 1, "name": "LaCie", "path": ["Client backups", ".."]}, (400,)),
                    ("a folder that is not there", {"d": 1, "name": "LaCie", "path": ["Nope"]}, (409,)),
                    ("a hidden folder", {"d": 1, "name": "LaCie", "path": [".studio-second"]}, (400,)),
                    ("the folders as words, not a list", {"d": 1, "name": "LaCie", "path": "Client backups"}, (400,)),
                    ("an extra field", {"d": 1, "name": "LaCie", "path": [], "to": str(w.outside)}, (400,)),
                    ("a folder on the drive the photos go on", {"d": 0, "name": "G PAPA", "path": ["Personal"]}, (400,))]
        if links:
            os.symlink(str(w.outside), str(w.lacie / "A way out"))
            refusals.append(("a link that leads off the drive", {"d": 1, "name": "LaCie", "path": ["A way out"]}, (400,)))
        for what, second, codes in refusals:
            code, dd = w.post("/backup-start", dict(base_body, second=second))
            check(f"Start refused, second copy: {what}", code in codes and dd.get("ok") is False and bp.no_path(w, dd) and not w.calls(), (code, dd))
        check("... and none of them started anything or saved a place", not w.calls() and w.session() is None)
        code, dd = w.post("/backup-start", dict(base_body, second={"d": 1, "name": "LaCie", "path": ["Client backups", "2026"]}))
        calls = w.calls()
        check("Start with a folder picked on the second drive: the job is asked for exactly that folder",
              code == 200 and dd.get("ok") and len(calls) == 1 and calls[0].get("second") == str((w.lacie / "Client backups" / "2026").resolve())
              or (len(calls) == 1 and calls[0].get("second") == str(w.lacie / "Client backups" / "2026")), (code, dd, calls))
        check("... the answer names the second drive, never a path, and the second drive is still never saved",
              dd.get("second") == "LaCie" and bp.no_path(w, dd) and "second" not in (w.studio().get("drives") or {}), dd)
        w.job()
    finally:
        w.stop()


# ---------------------------------------------------------------- report: the steps, and the second copy's folder

def serve_report(env, records):
    port = free_port()
    srv = subprocess.Popen([sys.executable, str(SCRIPTS / "serve_report.py"), str(records), "--port", str(port)],
                           env=t.child_env(env), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, encoding="utf-8", errors="replace")
    line = srv.stdout.readline()
    base = line.split("Report:", 1)[1].strip().rsplit("/", 1)[0] if "Report:" in line else f"http://127.0.0.1:{port}"
    return srv, base


def call(base, path, body=None, **headers):
    """(status, the JSON it answered or None)."""
    data = None if body is None else json.dumps(body).encode("utf-8")
    h = dict({"Content-Type": "application/json"} if body is not None else {}, **headers)
    req = urllib.request.Request(base + path, data=data, headers=h, method="POST" if body is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            code, raw = r.status, r.read()
    except urllib.error.HTTPError as e:
        code, raw = e.code, e.read()
    try:
        return code, json.loads(raw.decode("utf-8"))
    except ValueError:
        return code, None


def step3_units():
    print("Step 3, Ready to edit?, in its three states")
    sys.path.insert(0, str(SCRIPTS))
    import first_look
    one = first_look.step3_html([("s1", "Aurora", True, None)])
    seen = seen_text(one.replace("<span class='e3bridge' hidden>", "<span hidden><!--").replace("</span></div></div><div class='e3rows'>", "--></span></div></div><div class='e3rows'>"))
    check("not in the queue: the question, her line, Add to my editing queue and Open the folder, the number 3",
          "Ready to edit?" in one and "Add it to your editing queue so you don't miss its due date, then open the folder and start." in seen_text(one)
          and ">Add to my editing queue</button>" in one and "Open the folder" in one and "<span class='e3n'>3</span>" in one, seen)
    check("... the line about what comes next is there but hidden until the shoot is in the queue", "class='e3bridge' hidden>" in one)
    check("... its buttons carry the shoot's id, never a place", one.count("data-shoot='s1'") >= 3 and "/" not in re.sub(r"</|/>", "", re.sub(r"<script.*?</script>", "", one, flags=re.S)))
    due = first_look.step3_html([("s1", "Aurora", True, "2027-01-05")])
    check("in the queue with a date: the tick, the name and the day; what comes next; Change the date and See my editing queue",
          "✓ Aurora is in your editing queue, due " in seen_text(due) and "class='e3bridge'>" in due and "tick it off in your editing queue" in due
          and ">Change the date</button>" in due and "See my editing queue" in due and ">Add to my editing queue<" not in due, seen_text(due))
    nodate = first_look.step3_html([("s1", "Aurora", True, "")])
    check("in the queue with no date: said as in the queue (never 'Add to my editing queue' again), with Add a due date",
          "✓ Aurora is in your editing queue." in seen_text(nodate) and ">Add a due date</button>" in nodate and ">Add to my editing queue<" not in nodate, seen_text(nodate))
    many = first_look.step3_html([("s1", "Aurora", True, "2027-01-05"), ("s2", "Patio <b>x</b>", False, None)])
    check("several shoots: one row each by name, each with its own buttons; a name is text, never markup; no folder button for a shoot with no folder",
          "data-many='1'" in many and "Aurora</b>" in many and "Patio &lt;b&gt;x&lt;/b&gt;" in many and "<b>x</b>" not in many
          and many.count("class='open-shoot'") == 1 and "Add each shoot to your editing queue" in many, seen_text(many))
    check("no step-3 line ever calls what is in the folder 'photos' (a shoot may be video clips)", "photo" not in " ".join(str(v) for v in first_look.E3.values()).lower())


def report_checks(work, made):
    step3_units()
    if made is None:
        skip("the report of a real pretend backup", "no whole backup could be made here")
        return
    base, home, env, dest, card, records = made[:6]
    print("The report of a card backed up from a page: one clear path")
    html_text = (records / "report.html").read_text(encoding="utf-8")
    seen = seen_text(html_text)
    order = [seen.find(x) for x in ("Do you have another card from this shoot?", "No more cards? Make a second backup for extra security.",
                                    "What's on the card", "Ready to edit?", "Have a different shoot to back up?", "What's on it")]
    check("the path, in order: step 1 another card, step 2 a second backup, the shoots, step 3 Ready to edit?, then a different shoot",
          all(i >= 0 for i in order) and order == sorted(order), order)
    check("step 1 and 2 are numbered, each with its own button beside it",
          re.search(r"<span class='nx2-n'>1</span>.*?Back up the next card</button>", html_text, re.S) is not None
          and re.search(r"<span class='nx2-n'>2</span>.*?id='sc-open'[^>]*>Make a second backup</button>", html_text, re.S) is not None)
    check("step 2 says what a second backup is, truly: the same folders and photos on another drive, checked one by one",
          "Best once every card from this shoot is in. The same folders and photos go on another drive, checked one by one." in seen)
    check("step 3 replaces each shoot's own queue line and folder button (one place for both), and the old strip is gone",
          html_text.count("id='edit3'") == 1 and "Does everything look right?" not in seen and "Open your folder to start editing" not in seen
          and html_text.count("class='open-shoot'") == 1 and len(re.findall(r"<div class='queue' data-shoot=", html_text)) == 1)
    check("the camera's small file is said in plain words, once, and never as something 'set aside, not deleted'",
          "Your camera also keeps one small file on the card (a .ctg file) to track its photo numbers. It isn't a photo, so it's kept with the backup's records "
          "instead of in your shoot's folder. You don't need to do anything with it." in seen and "set aside, not deleted" not in seen, seen[-900:])
    check("the report still says safe to format (every copy was checked), and no place on a drive is among the words a reader sees",
          "The card is safe to format when you're ready" in seen and str(base) not in seen and "/Volumes" not in seen and "/private" not in seen)
    check("the report still reloads itself when it is rebuilt, and the second-copy box is still there for step 2's button",
          "Last-Modified" in html_text or "last-modified" in html_text.lower(), "")
    check("... the box for step 2: its heading, the drives, the folder step, Make the second copy", "id='sc-panel'" in html_text and "id='sc-fold'" in html_text
          and "second backup</em>" in html_text and "Make the second copy" in seen)

    # the editing queue, through the queue's own command, then the report rebuilt
    code, out = t.run("edit_queue.py", "add", "--night", records, "--shoot", "s1", "--due", "2027-01-05", env=env)
    code2, out2 = t.run("report_page.py", records, env=env)
    again = seen_text((records / "report.html").read_text(encoding="utf-8"))
    check("once the shoot is in the editing queue, step 3 says so with its day, and what comes next",
          code == 0 and code2 == 0 and "✓ Aurora is in your editing queue, due " in again and "Open the folder and start editing whenever you're ready." in again
          and "When you've delivered it, tick it off in your editing queue, and it'll offer to make your posts." in again, (out[-300:], out2[-300:], again[again.find("Ready"):][:300]))

    print("A second copy can never go on a card, on the photo drive, or inside the backup (second_copy.py --check, as the report asks it)")
    (card / "DCIM" / "a folder on the card").mkdir()
    snap = t.card_snapshot(card)
    for what, to, state in (("the memory card itself", card, "onto_card"), ("a folder ON the memory card", card / "DCIM" / "a folder on the card", "onto_card"),
                            ("another folder on the photo drive", base / "drives" / "G PAPA", "same_drive"), ("the folder backups go in", dest, "same_drive"),
                            ("inside the backup's own shoot folder", dest / "Aurora_06-04-26", ("inside", "same_drive"))):
        code, out = t.run("second_copy.py", records, "--to", to, "--check", "--json", env=env)
        try:
            said = json.loads(out.strip().splitlines()[-1])
        except (ValueError, IndexError):
            said = {"_": out[-300:]}
        check(f"refused before a byte: {what}", code == 2 and said.get("ok") is False and said.get("state") in ((state,) if isinstance(state, str) else state), (code, said))
    (card / "DCIM" / "a folder on the card").rmdir()
    check("... and the card holds nothing new", t.card_snapshot(card) == snap and not list(card.rglob(".studio*")))

    print("The report's second copy: pick the folder (names only), then a REAL copy into it")
    lacie = base / "drives" / "LaCie"
    (lacie / "Backups" / "2026").mkdir(parents=True)
    (lacie / ".hidden one").mkdir()
    (lacie / "Photos Library.photoslibrary").mkdir()
    outside = base / "outside"
    (outside / "private").mkdir(parents=True)
    links = hasattr(os, "symlink") and os.name != "nt"
    if links:
        os.symlink(str(outside), str(lacie / "A way out"))
    lacie_before = everything_on(lacie)
    srv, url = serve_report(env, records)
    try:
        code, d = call(url, "/second-drives")
        check("the drives offered: the other drive by name, never the photo drive, never a path", code == 200 and [x["name"] for x in d["drives"]] == ["LaCie"] and str(base) not in json.dumps(d), d)
        D = {"drive": 0, "name": "LaCie"}
        code, d = call(url, "/second-folders", dict(D, path=[]))
        check("its folders, by name: no hidden folder, no package, no link", code == 200 and d == {"ok": True, "folders": ["Backups"], "more": False, "path": []}, d)
        code, d = call(url, "/second-folders", dict(D, path=["Backups"]))
        check("a folder opened: what is inside it", code == 200 and d.get("folders") == ["2026"], d)
        for what, body, codes in (("the drive named wrongly", {"drive": 0, "name": "G PAPA", "path": []}, (409,)),
                                  ("a drive number that is not listed", {"drive": 3, "name": "LaCie", "path": []}, (409,)),
                                  ("the drive as a path", {"drive": str(lacie), "name": "LaCie", "path": []}, (400,)),
                                  ("climbing out with ..", dict(D, path=[".."]), (400,)),
                                  ("a full path as a name", dict(D, path=[str(outside)]), (400,)),
                                  ("a name with a slash", dict(D, path=["Backups/2026"]), (400,)),
                                  ("a hidden folder", dict(D, path=[".hidden one"]), (400,)),
                                  ("a package", dict(D, path=["Photos Library.photoslibrary"]), (400,)),
                                  ("a folder that is not there", dict(D, path=["Nope"]), (409,)),
                                  ("a new-folder name sent to the listing", dict(D, path=[], new="x"), (400,)),
                                  ("an extra field", dict(D, path=[], to=str(outside)), (400,))) + (
                                 (("a link that leads off the drive", dict(D, path=["A way out"]), (400,)),) if links else ()):
            code, d = call(url, "/second-folders", body)
            check(f"the folder list refused: {what}", code in codes and (d or {}).get("ok") is False and str(base) not in json.dumps(d), (code, d))
        for what, h in (("another website", {"Origin": "http://evil.example"}), ("a cross-site press", {"Sec-Fetch-Site": "cross-site"}),
                        ("another Host", {"Host": "evil.example"})):
            c1, d1 = call(url, "/second-folders", dict(D, path=[]), **h)
            c2, d2 = call(url, "/second-folder-new", dict(D, path=[], new="Planted"), **h)
            check(f"both new routes refuse {what}, and nothing is made", c1 == 403 and c2 == 403 and not (lacie / "Planted").exists(), (c1, c2))
        for what, new in (("a name that climbs out", "../planted"), ("a dot name", ".planted"), ("an empty name", "   "), ("a list for a name", ["x"])):
            code, d = call(url, "/second-folder-new", dict(D, path=["Backups"], new=new))
            check(f"+ New folder refused: {what}", code == 400 and d.get("ok") is False, (code, d))
        check("... none of that made or changed anything on the drive", everything_on(lacie) == lacie_before and not (base / "drives" / "planted").exists(),
              sorted(set(everything_on(lacie)) ^ set(lacie_before)))
        code, d = call(url, "/second-folder-new", dict(D, path=["Backups"], new="Card copies"))
        check("+ New folder: made by a plain mkdir inside the folder they were in, answered as names", code == 200 and d.get("ok") and d.get("path") == ["Backups", "Card copies"]
              and (lacie / "Backups" / "Card copies").is_dir() and str(base) not in json.dumps(d), d)
        code, d = call(url, "/second-folder-new", dict(D, path=["Backups"], new="card COPIES"))
        check("... the same name again, in other capitals, opens the one that is there (never a second, nothing written over)",
              code == 200 and d.get("existed") is True and d.get("path") == ["Backups", "Card copies"] and len(list((lacie / "Backups").iterdir())) == 2, d)
        # the copy itself refuses a bad folder before a byte
        for what, body, codes in (("a folder that is not there", dict(D, path=["Backups", "Nope"], always=False), (409,)),
                                  ("climbing out", dict(D, path=[".."], always=False), (409, 400)),
                                  ("the folders as words", dict(D, path="Backups", always=False), (400,))) + (
                                 (("a link off the drive", dict(D, path=["A way out"], always=False), (409, 400)),) if links else ()):
            code, d = call(url, "/second-copy", body)
            check(f"Make the second copy refused: {what}", code in codes and (d or {}).get("ok") is False, (code, d))
        check("... and nothing was copied anywhere", not list(outside.rglob("*.JPG")) and not list(lacie.rglob("*.JPG")))
        card_before = t.card_snapshot(card)
        code, d = call(url, "/second-copy", dict(D, path=["Backups", "Card copies"], always=False))
        check("Make the second copy, into the folder picked: started, said by the drive's name", code == 200 and d.get("ok") and "LaCie" in d.get("words", "") and str(base) not in json.dumps(d), d)
        st = {}
        end = time.time() + 120
        while time.time() < end:
            c, st = call(url, "/second-status")
            if (st or {}).get("state") in ("done", "stopped"):
                break
            time.sleep(0.4)
        check("the second copy finished: every file, said as two copies by both drives' names", (st or {}).get("state") == "done" and st.get("done") == st.get("total")
              and st.get("both") == "✓ Two copies: G PAPA and LaCie", st)
        into = lacie / "Backups" / "Card copies"
        main = {p.relative_to(dest).as_posix(): sha(p) for p in (dest / "Aurora_06-04-26").rglob("*") if p.is_file()}
        copy = {p.relative_to(into).as_posix(): sha(p) for p in (into / "Aurora_06-04-26").rglob("*") if p.is_file()} if (into / "Aurora_06-04-26").is_dir() else {}
        check("it is IN the folder picked: the same shoot folder, the same names, every photo byte for byte the main drive's", bool(main) and copy == main, (sorted(copy)[:4], sorted(main)[:4]))
        check("... nothing landed anywhere else on that drive, and the folders already there are untouched",
              sorted(x for x in everything_on(lacie) if not x.startswith("Backups/Card copies")) == sorted(x for x in lacie_before) + []
              or sorted(x for x in everything_on(lacie) if not x.startswith("Backups/Card copies")) == lacie_before, "")
        man = json.loads((records / "manifest.json").read_text(encoding="utf-8"))
        check("the backup's records now name that folder as the second copy, every file's second copy checked",
              Path(man.get("second") or "x") == into and all((v.get("second") or {}).get("ok") for v in man["files"].values()), man.get("second"))
        check("the card is exactly as it was", t.card_snapshot(card) == card_before)
        rebuilt = seen_text((records / "report.html").read_text(encoding="utf-8"))
        check("the report says where the second copy is, by name: LaCie › Backups › Card copies; and step 2 says Two copies",
              "LaCie › Backups › Card copies" in rebuilt and "✓ Two copies: G PAPA and LaCie" in rebuilt and str(base) not in rebuilt, rebuilt[-700:])
    finally:
        srv.terminate()
        try:
            srv.wait(10)
        except subprocess.TimeoutExpired:
            srv.kill()

    print("A FOLDER's report never says 'on the card'")
    src = base / "folders" / "Downloads" / "Lake trip"
    bj.card_at(src, [(bj.D4.replace(hour=9), 3)], folder="from my phone", housekeeping=False)
    (src / "contract.pdf").write_bytes(b"%PDF-1.4 a contract of theirs")
    (src / "MISC").mkdir()
    (src / "MISC" / "M01.CTG").write_bytes(b"a camera's file, dragged along")
    code, got = bj.start(env, src, base / "drives" / "G PAPA")
    rf = bj.wait(env)
    if rf.get("state") != "done":
        check("the folder was backed up", False, json.dumps(rf)[:400] + bj.log_of(home)[-800:])
        return
    fseen = seen_text((Path(rf["records"]) / "report.html").read_text(encoding="utf-8"))
    check("the files that are not photos are named plainly, as files in the FOLDER, copied, checked and kept with the records [fix]",
          re.search(r"2 files in the folder that aren't a photo or a video clip \(ctg, pdf\)\. They were copied and checked", fseen) is not None, fseen[-900:])
    check("... no line of a folder's report says 'on the card', calls it a card, or says anything is safe to format",
          "on the card" not in fseen and "Your camera also keeps" not in fseen and "safe to format" not in fseen.lower() and "another card" not in fseen, fseen[:1500])
    check("... a folder gets no card steps 1 and 2, and still gets step 3 and its own second-backup line", "Do you have another card" not in fseen and "Ready to edit?" in fseen
          and "Want a second backup, for extra security?" in fseen)
    check("the home card's line for a folder still says what was set aside (only a CARD's own camera files are left to the report)", "pdf" in (rf.get("line") or ""), rf.get("line"))


# ---------------------------------------------------------------- home

def home_checks(work):
    print("The home page")
    w = bp.World(work / "home", free_port())
    (work / "home").mkdir()
    w.build()
    w.start()
    try:
        code, raw = w.http("GET", "/home")
        page = raw.decode("utf-8")
        pan, cal = page.find("id='bkPan'"), page.find("id='pcal'") if "id='pcal'" in page else page.find("posting calendar")
        check("the Backing up panel is on the home page, drawn hidden, with nothing in it until a backup runs",
              code == 200 and "<section class='bkpan' id='bkPan' hidden" in page and "id='bkBig'" in page and "id='bkStrip'" in page, page[pan - 100:pan + 300] if pan > 0 else "not there")
        m = re.search(r"id='bkPan'.*?(Your posting calendar|id='pcal')", page, re.S)
        check("... above Your posting calendar", pan > 0 and m is not None and page.find("Your posting calendar", pan) > pan)
        check("the page holds no path of this pretend computer", str(w.work) not in page)
        sys.path.insert(0, str(SCRIPTS))
        import backup_popup
        css = backup_popup.CSS
        calm = re.sub(r"@media \(prefers-reduced-motion: no-preference\)\{(?:[^{}]|\{[^{}]*\})*\}", "", css)
        calm = re.sub(r"@keyframes [\w-]+\{(?:[^{}]|\{[^{}]*\})*\}", "", calm)
        check("every movement the box and the panel make (the tick's pop, the bar's glide, a photo sliding in) is only where motion is welcome [fix]",
              "transition" not in calm and "animation" not in calm and css.count("prefers-reduced-motion: no-preference") >= 3,
              re.findall(r"[^}]*\{[^}]*(?:transition|animation)[^}]*\}", calm)[:3])
        mine = ("backup.py", "backup_job.py", "backup_popup.py", "home.py", "serve_report.py", "first_look.py", "report_page.py")
        r = subprocess.run([sys.executable, str(ROOT / "tools" / "check_pc.py")], capture_output=True, encoding="utf-8", errors="replace", timeout=300)
        stops = [ln for ln in (r.stdout or "").splitlines() if ln.startswith("STOP") and any((" " + m + ":") in ln or ("/" + m + ":") in ln for m in mine)]
        check("the PC check finds no Mac-only line in the backup's, the report's or the home page's scripts [fix: first_look.py]", not stops, stops)
        md = (SCRIPTS.parent / "parts" / "pages" / "home.md").read_text(encoding="utf-8")
        check("the Assistant's notes name the + New post kit box's button as the box does: Add photos and videos", "**Add photos and videos** or **Choose a folder**" in md and "Choose photos" not in md)
    finally:
        w.stop()


# ---------------------------------------------------------------- chrome

PANEL = """(() => { const p = document.getElementById('bkPan'); if (!p) return null; const big = document.querySelector('#bkBig img');
  return {hidden: p.hidden, text: p.innerText.replace(/\\s+/g, ' ').trim(), big: big ? big.naturalWidth : 0, strip: document.querySelectorAll('#bkStrip img').length,
          fn: document.getElementById('bkFn').textContent, above: (() => { const c = [...document.querySelectorAll('h2,h3,b,p')].find(x => /Your posting calendar/.test(x.textContent));
          return c ? p.getBoundingClientRect().top < c.getBoundingClientRect().top : null; })()}; })()"""


def chrome_checks(work, made):
    if not chrome_drive.find_chrome():
        skip("the pages in a browser", "no Chrome on this computer")
        return
    print("In a hidden browser: the Backing up panel")
    w = bp.World(work / "chrome", free_port())
    (work / "chrome").mkdir()
    w.build()
    w.start()
    try:
        sess = w.gpapa / "CLIENT WORK" / "2026-12-14 Aurora"
        d = sess / "DCIM" / "100CANON"
        d.mkdir(parents=True)
        for i in range(1, 5):
            (d / f"IMG_000{i}.JPG").write_bytes(t.jpeg_bytes(1200, 800, lambda x, y, i=i: (60 * i, 200 - 40 * i, 90)))
        priv = {"session": str(sess), "last": "DCIM/100CANON/IMG_0001.JPG", "shoot_name": "Aurora", "is_card": True, "source": str(w.card)}
        w.job(done=1, total=5, seq=1, backup="2026-12-14 Aurora", private=priv)
        with chrome_drive.Chrome(work=str(work / "chrome"), size=(1440, 900)) as c:
            c.open(w.url("/home"))
            c.wait_for("!!document.getElementById('bkPan') && !document.getElementById('bkPan').hidden", 20)
            c.wait_for("!!document.querySelector('#bkBig img') && document.querySelector('#bkBig img').naturalWidth > 0", 20)
            p = c.js(PANEL)
            check("with a backup running the panel shows: Backing up your card, the name coming in, 1 of 5 files, where it is going",
                  not p["hidden"] and "backing up your card" in p["text"].lower() and "Aurora is coming in" in p["text"] and re.search(r"\b1 ?of 5 files", p["text"])
                  and "Going into G PAPA › CLIENT WORK › 2026-12-14 Aurora" in p["text"] and "Open the folder" in p["text"], p)
            check("... a real picture of the photo just copied, its file name beside it, above Your posting calendar", p["big"] > 0 and p["fn"] == "IMG_0001.JPG" and p["above"] is not False, p)
            check("... 'Working out the time left…' until there is enough to tell (never a made-up time)", "Working out the time left" in p["text"], p["text"])
            for i in (2, 3, 4):
                time.sleep(1.6)
                w.job(done=i, total=5, seq=i, left=95, backup="2026-12-14 Aurora", private=dict(priv, last=f"DCIM/100CANON/IMG_000{i}.JPG"))
                c.wait_for(f"document.getElementById('bkFn').textContent === 'IMG_000{i}.JPG'", 20)
            p = c.js(PANEL)
            check("the count goes up as files land, the strip keeps the ones before, and the time left is said in words",
                  re.search(r"\b4 ?of 5 files", p["text"]) and p["strip"] == 4 and "About 2 minutes left" in p["text"] and "each photo is checked as it lands" in p["text"], p)
            check("no path anywhere on the page", c.js("!document.body.innerHTML.includes(%s)" % json.dumps(str(w.work))))
            w.job(step="sorting", done=5, total=5, seq=5, backup="2026-12-14 Aurora", private=priv)
            c.wait_for("/Sorting them into shoots/.test(document.getElementById('bkPan').innerText)", 20)
            check("sorting: said as it is, the whole count, never Done yet", "Done" not in c.js(PANEL)["text"])
            rec = w.records("2026-12-14 Aurora")
            (rec / "previews").mkdir()
            for i in range(6):
                (rec / "previews" / ("p%02d.jpg" % i)).write_bytes(t.jpeg_bytes(64, 64, lambda x, y, i=i: (40 * i, 80, 80)))
            fin = datetime.now().isoformat(timespec="seconds")
            w.job(state="done", step="done", done=5, total=5, shoots=2, records=str(rec), finished=fin, backup="2026-12-14 Aurora", private=priv)
            c.wait_for("/every photo checked/i.test(document.getElementById('bkPan').innerText)", 30)
            time.sleep(0.5)
            p = c.js(PANEL)
            check("done: 'Done · every photo checked', all 5 files, safe to format, See the report, and the backup's own photos",
                  "done · every photo checked" in p["text"].lower() and "All 5 files" in p["text"] and "Your card is safe to format when you're ready." in p["text"]
                  and "See the report" in p["text"] and p["strip"] == 6, p)
            note = c.js("(() => { const n = document.getElementById('bkNote'); return n ? n.innerText.replace(/\\s+/g, ' ').trim() : null; })()")
            check("the note when it's done: Your card is backed up. Every photo checked., with See the report", bool(note) and "Your card is backed up." in note and "Every photo checked." in note and "See the report" in note, note)
            card = c.js("document.getElementById('n1') ? document.getElementById('n1').innerText.replace(/\\s+/g, ' ').trim() : ''")
            check("the home card: Done. Every photo checked. with See the report as a button", "Done. Every photo checked." in card and "See the report" in card, card)
            c.click("#bkNote .x")
            c.click("#bkMid .bkpx")
            time.sleep(0.3)
            c.reload()
            c.wait_for("!!document.getElementById('bkPan')", 20)
            time.sleep(1.5)
            check("closed, they stay closed through a reload (until the next backup)", c.js("document.getElementById('bkPan').hidden && !document.getElementById('bkNote')"))
            # a finished backup that was NOT checked never shows the panel or the note
            rec2 = w.records("not whole", ok=False)
            w.job(state="done", step="done", done=5, total=5, shoots=2, records=str(rec2), finished=(datetime.now() + timedelta(seconds=5)).isoformat(timespec="seconds"), backup="x", private=priv)
            c.reload()
            c.wait_for("!!document.getElementById('bkPan')", 20)
            time.sleep(2.5)
            body = c.js("document.body.innerText")
            check("a finished backup whose records do not say every copy was checked: no done panel, no note, nothing says safe to format",
                  c.js("document.getElementById('bkPan').hidden && !document.getElementById('bkNote')") and "safe to format" not in body.lower() and "Every photo checked" not in body, body[:300])
            w.job()

            errs = [x for x in c.page_errors() if "favicon" not in x]
            check("the home page raised no error through all of it", not errs, errs[:4])
            if made is None or made[6][0] is None:
                skip("the report's steps in a browser", "no whole backup could be made here")
                return
            print("In a hidden browser: the report's steps, and Back up a card opened on the report")
            base, home, env, dest, card_dir, records = made[:6]
            fresh, fresh_name = made[6]                 # a backup with no second copy and not in the queue
            lacie = base / "drives" / "LaCie"
            (lacie / "Browser backups").mkdir(exist_ok=True)
            url_file = home / "posting-url.txt"
            if url_file.exists():
                url_file.unlink()
            pages = subprocess.Popen([sys.executable, str(SCRIPTS / "posting_queue.py"), "serve", "--port", str(free_port())], env=t.child_env(env),
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            srv, url = serve_report(env, fresh)
            try:
                chrome_drive.wait_until(lambda: url_file.exists() and url_file.read_text(encoding="utf-8").strip(), 40, every=0.1, what="the home page's server")
                home_url = re.match(r"http://[^/]+", url_file.read_text(encoding="utf-8").strip()).group(0)
                c.clear_errors()
                c.open(home_url + "/backup-box")
                c.wait_for("!!document.getElementById('bk') && !document.getElementById('bk').hidden", 20)
                time.sleep(0.4)
                x = c.rect("#bkX")
                check("Back up a card on a page of its own: the box is open at once, her heading, nothing else on the page",
                      c.text("#bkT") == "Back up a card" and x is not None and not c.count("#s1") and not [e for e in c.page_errors() if "favicon" not in e], c.page_errors()[:3])
                c.clear_errors()
                c.open(url + "/report.html")
                c.wait_for("!!document.getElementById('edit3') && !!document.getElementById('nx')", 20)
                tops = c.js("""(() => { const y = s => { const e = document.querySelector(s); return e ? e.getBoundingClientRect().top + scrollY : -1; };
                    return [y('#nx'), y('#opt-second'), y('article.shoot'), y('#edit3'), y('.nx2-new')]; })()""")
                check("on screen, top to bottom: steps 1 and 2, the shoot, step 3, a different shoot", all(v >= 0 for v in tops) and tops == sorted(tops), tops)
                near = c.js("""(() => { const r = s => document.querySelector(s).getBoundingClientRect(); const h = r('#e3t');
                    return [r('#edit3 .queue .add'), r('#edit3 .open-shoot')].every(b => b.height > 0 && Math.abs(b.top - h.top) < 260 && b.top >= r('#edit3').top - 1 && b.bottom <= r('#edit3').bottom + 1); })()""")
                check("step 3's buttons sit inside step 3, beside the words that name them", near)
                # step 3: add to the queue with a day, right there
                c.click("#edit3 .queue .add")
                c.wait_for("!document.querySelector('#edit3 .pick').hidden", 10)
                c.set_value("#edit3 .pick input[type=date]", "2027-02-03")
                c.click("#edit3 .pick .save")
                c.wait_for("/is in your editing queue/.test(document.getElementById('e3t').innerText)", 20)
                head = c.js("document.getElementById('e3t').innerText.replace(/\\s+/g, ' ').trim()")
                check("Add to my editing queue, a day, Save: step 3's heading turns, by name and day, and says what comes next",
                      f"✓ {fresh_name} is in your editing queue, due " in head and "Open the folder and start editing whenever you're ready." in head
                      and "tick it off in your editing queue" in head, head)
                q = json.loads((home / "queue.json").read_text(encoding="utf-8"))
                check("... and it really is in the editing queue, due that day", any(sx.get("name") == fresh_name and sx.get("due") == "2027-02-03" and sx.get("status", "waiting") == "waiting" for sx in q["shoots"]),
                      [(sx.get("name"), sx.get("due"), sx.get("status")) for sx in q["shoots"]])
                c.click("#edit3 .open-shoot")
                c.wait_for("document.querySelector('#edit3 .open-state').textContent.length > 0", 15)
                said = c.js("document.querySelector('#edit3 .open-state').textContent")
                gap = c.js("(() => { const r = s => document.querySelector(s).getBoundingClientRect(); return Math.abs(r('#edit3 .open-state').top - r('#edit3 .open-shoot').top); })()")
                check("Open the folder says what happened right beside its button, never a path", bool(said) and str(base) not in said and gap < 80, (said, gap))
                # step 2: the second backup's box, the drive, and the folder on it
                c.click("#sc-open")
                c.wait_for("!document.getElementById('sc-panel').hidden && document.querySelectorAll('#sc-drives button').length > 0", 20)
                c.wait_for("!document.getElementById('sc-fold').hidden && document.querySelectorAll('#sc-fold .frow').length > 0", 20)
                fold = c.js("document.getElementById('sc-fold').innerText.replace(/\\s+/g, ' ').trim()")
                check("Make a second backup opens its box: the drive by name, then 'Which folder on LaCie?' with that drive's folders and + New folder",
                      "Which folder on LaCie?" in fold and "Browser backups" in fold and "+ New folder" in fold and "It goes in LaCie." in fold.replace("LaCie. Each", "LaCie. Each"), fold)
                c.js("[...document.querySelectorAll('#sc-fold .frow')].find(b => /Browser backups/.test(b.textContent)).click()")
                c.wait_for("/It goes in LaCie › Browser backups\\./.test(document.getElementById('sc-fold').innerText)", 15)
                fold = c.js("document.getElementById('sc-fold').innerText.replace(/\\s+/g, ' ').trim()")
                check("a folder opened: the line says exactly where it will go, by name, and that each shoot gets a folder there",
                      "It goes in LaCie › Browser backups. Each shoot gets a folder there, named the same as on G PAPA." in fold and str(base) not in fold, fold)
                c.click("#sc-cancel")
                check("Cancel closes the box, and nothing was copied", c.js("document.getElementById('sc-panel').hidden") and not list((lacie / "Browser backups").iterdir()))
                # step 1: Back up a card opens over the report, and closing it comes back to the report
                # (inside a test the report's server starts no page server and answers with no address: the answer a
                # real press gets, the home page's own address, is put in its place here)
                c.js("(() => { const f = window.fetch; window.fetch = (u, o) => u === 'next-card' ? Promise.resolve({json: () => Promise.resolve({ok: true, url: %s})}) : f(u, o); })()"
                     % json.dumps(home_url + "/backups#backup"))
                c.click("#nx button[data-k=next]")
                c.wait_for("!!document.querySelector('.bkfr iframe')", 20)
                src = c.js("document.querySelector('.bkfr iframe').src")
                check("Back up the next card opens Back up a card right here, over the report (the home page's own box, on a page of its own)", src == home_url + "/backup-box", src)
                time.sleep(2.0)
                c.mouse_press(x["cx"], x["cy"])
                c.mouse_release(x["cx"], x["cy"])
                try:
                    c.wait_for("!document.querySelector('.bkfr')", 10)
                    closed = True
                except Exception:  # noqa: BLE001
                    closed = False
                check("its × closes it and the report is still there underneath", closed and c.js("location.href").startswith(url) and c.count("#edit3") == 1)
                # a message from anywhere else never moves the report: only the box it opened, from the home page's own address
                c.js("window.postMessage({bk: 'started', home: 'http://evil.example/home'}, '*')")
                time.sleep(0.4)
                check("a 'started' message that is not from the box the report opened is ignored", c.js("location.href").startswith(url))
                errs = [e for e in c.page_errors() if "favicon" not in e]
                check("the report raised no error through all of it", not errs, errs[:4])
            finally:
                for proc in (srv, pages):
                    proc.terminate()
                    try:
                        proc.wait(10)
                    except subprocess.TimeoutExpired:
                        proc.kill()
    finally:
        w.stop()
        chrome_drive.stop_all()


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--only", default="copy,job,live,report,home", help="parts, with commas: copy, job, live, report, home, chrome")
    ap.add_argument("--chrome", action="store_true", help="also the pages in a hidden Chrome (run alone, under the guard)")
    ap.add_argument("--work", help="a folder to keep this run's pretend computer in")
    a = ap.parse_args()
    parts = [x.strip() for x in a.only.split(",") if x.strip()]
    if a.chrome and "chrome" not in parts:
        parts.append("chrome")
    real = Path.home() / ".studio"
    check("this test's own scratch home, never the real one", Path(os.environ["STUDIO_HOME"]) == _OWN_HOME and _OWN_HOME != real and real not in _OWN_HOME.parents)
    base = Path(a.work).resolve() if a.work else Path(tempfile.mkdtemp(prefix="v41-backup-check-", dir=_TMP)).resolve()
    work = base / time.strftime("run-%H%M%S")
    work.mkdir(parents=True)
    try:
        if "copy" in parts:
            copy_checks(work)
        made = None
        if any(x in parts for x in ("job", "report", "chrome")):
            made = job_checks(work)
        if "live" in parts:
            live_checks(work)
        if "report" in parts:
            report_checks(work, made)
        if "home" in parts:
            home_checks(work)
        if "chrome" in parts:
            if a.chrome:
                chrome_checks(work, made)
            else:
                skip("the pages in a browser", "ask with --chrome")
    finally:
        chrome_drive.stop_all()
        if not a.work:
            shutil.rmtree(str(base), ignore_errors=True)
        else:
            print(f"kept: {work}", flush=True)
        shutil.rmtree(str(_OWN_HOME), ignore_errors=True)
    print()
    print(f"{PASSED[0]} of {PASSED[0] + len(FAILED)} passed" + (f", {len(SKIPPED)} skipped" if SKIPPED else "") + ("." if not FAILED else f". FAILED: {len(FAILED)}"))
    for f in FAILED:
        print("   " + f)
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
