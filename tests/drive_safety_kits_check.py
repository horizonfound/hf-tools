#!/usr/bin/env python3
"""The kits lane of the drive-safety fixes (Dec 23, 2026; docs/drive-safety-fix-plan-2026-12-23.md, "Lane: kits"):
posts.py, new_shoot.py, kit.py, arrange.py, canva_kit.py, find_exports.py, edit_queue.py, bring_older.py and
bring_older_designs.py. One group per entry, each with the fault it closes (a check that fails on the scripts as
they were before) and the ordinary day it must leave alone.

Everything is pretend: a scratch STUDIO_HOME per group, pretend drives (an empty list handed over through
STUDIO_DRIVES_FOR_TESTS, so the drives really plugged in are never looked at), pretend photos drawn here. No
browser, no page server, no port, nothing on the screen. Plugin code runs in small programs of its own.

    python3 tests/drive_safety_kits_check.py [--only <group>]

DRIVE_SAFETY_SCRIPTS=<folder> points the test at another copy of the scripts (how each check was seen to fail on
the scripts as they were before the change).
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = Path(os.environ.get("DRIVE_SAFETY_SCRIPTS") or ROOT / "plugins" / "the-engine" / "skills" / "studio-manager" / "scripts")
sys.path.insert(0, str(ROOT / "tests"))
import pc_smoke as t  # noqa: E402  (jpeg_bytes and exif_blob: a real small JPEG with a date, drawn in plain Python)

WINDOWS = os.name == "nt"
FAILED, SKIPPED = [], []

PRELUDE = f"""
import json, os, sys, time, threading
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


def base_env(env):
    if "STUDIO_HOME" not in (env or {}):
        raise SystemExit("a test ran plugin code without a scratch STUDIO_HOME")
    if "STUDIO_DRIVES_FOR_TESTS" not in env:
        raise SystemExit("a test ran plugin code without pretend drives")
    e = dict(os.environ)
    for k in ("STUDIO_FOLDERS_FOR_TESTS", "STUDIO_OWN_DISK_FREE_FOR_TESTS"):
        e.pop(k, None)
    e.update({"STUDIO_NO_WINDOWS_FOR_TESTS": "1", "STUDIO_IDEAS_POPUP_FOR_TESTS": "off", "PYTHONDONTWRITEBYTECODE": "1",
              "PYTHONUTF8": "1", "FACES_PRETEND": "1", "PHOTO_WORDS_PRETEND": "1"})
    e.update({k: str(v) for k, v in env.items()})
    return e


def py(code, env, *args, timeout=180):
    """Run a few lines against the scripts in a program of their own. (exit code, what it printed, the JSON it
    answered with through out(), or None)."""
    r = subprocess.run([sys.executable, "-c", PRELUDE + code, *map(str, args)], env=base_env(env), capture_output=True, timeout=timeout)
    text = (r.stdout + r.stderr).decode("utf-8", "replace")
    got = None
    for line in text.splitlines():
        if line.startswith("JSON:"):
            try:
                got = json.loads(line[5:])
            except ValueError:
                got = None
    return r.returncode, text, got


def run(script, *args, env=None, timeout=180):
    r = subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)], env=base_env(env), capture_output=True, timeout=timeout)
    return r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace")


def start(script, *args, env=None):
    return subprocess.Popen([sys.executable, str(SCRIPTS / script), *map(str, args)], env=base_env(env),
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)


def world(work, name):
    """One pretend computer: its own Assistant home, its own Pictures, and no drives plugged in (so every folder
    here is "on the computer"). (base, home, env)."""
    base = (work / name).resolve()
    home, folders = base / "home", base / "folders"
    home.mkdir(parents=True)
    (folders / "Pictures").mkdir(parents=True)
    (base / "drives.json").write_text("[]", encoding="utf-8")
    env = {"STUDIO_HOME": str(home), "STUDIO_DRIVES_FOR_TESTS": str(base / "drives.json"),
           "STUDIO_FOLDERS_FOR_TESTS": str(folders), "HOME": str(base / "folders"), "STUDIO_TODAY": "2026-12-23"}
    return base, home, env


def photo(path, n=0, when="2026:11:03 08:00:00", shade=0):
    """A real small JPEG with its date taken inside, each one different."""
    from datetime import datetime
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    base = (40 + (n * 9) % 200, (120 + shade) % 255, (200 - n * 7) % 255)
    path.write_bytes(t.jpeg_bytes(96, 64, lambda bx, by: base, t.exif_blob(datetime.strptime(when, "%Y:%m:%d %H:%M:%S"))))
    return path


def content_home(base, env):
    """An Assistant folder with its drop box and Your Content, made the Assistant's own way."""
    h = base / "The Assistant"
    code, text = run("posts.py", "setup", "--home", h, env=env)
    if code != 0:
        raise RuntimeError("posts.py setup: " + text)
    return h


def pretend_backup(base, name="night1", shoots=(("s1", "Smith", 3), ("s2", "Jones", 2))):
    """A settled backup's records, by hand: <place>/.studio/<name> with its shoots, its groups and three small
    previews per group. The records folder."""
    place = base / "drive"
    rec = place / ".studio" / name
    (rec / "groups").mkdir(parents=True)
    rows, groups = [], []
    for i, (sid, nm, n) in enumerate(shoots, 1):
        folder = f"{nm}_12-01-26"
        files = []
        for k in range(1, n + 1):
            f = place / folder / f"IMG_{i}{k:03d}.CR3"
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(b"raw" + bytes(64) + bytes([i, k]))
            files.append(f"{folder}/IMG_{i}{k:03d}.CR3")
        previews = []
        for k in range(3):
            photo(rec / "groups" / f"g{i}-{k}.jpg", n=i * 10 + k)
            previews.append(f"g{i}-{k}.jpg")
        groups.append({"id": f"g{i}", "start": f"2026-12-0{i}T10:00:01", "files": files, "previews": previews})
        rows.append({"id": sid, "name": nm, "folder": folder, "groups": [f"g{i}"]})
    for fname, obj in (("manifest.json", {"files": []}), ("settled.json", {}), ("shoots.json", {"shoots": rows}),
                       ("groups.json", {"groups": groups})):
        (rec / fname).write_text(json.dumps(obj, indent=1), encoding="utf-8")
    return rec


def hand_kit(h, folder="2026-11-01 Fake beach", n=8, name="Fake beach"):
    """A post kit made by hand, the copied kind: its photos in its own Photos folder, its record, its numbered list."""
    kit = h / "Your Content" / folder
    names = []
    for i in range(1, n + 1):
        photo(kit / "Photos" / f"P{i:02d}.jpg", n=i, when=f"2026:11:01 10:{i:02d}:00")
        names.append(f"P{i:02d}.jpg")
    (kit / ".kit").mkdir(parents=True)
    rec = {"name": name, "date": "2026-11-01", "folder": folder, "source": "drop", "dropped_as": [name],
           "made": "2026-11-01T12:00:00", "photos": names}
    (kit / ".kit" / "kit.json").write_text(json.dumps(rec, indent=1, ensure_ascii=False), encoding="utf-8")
    rows = [{"n": i, "file": str(kit / "Photos" / nm), "w": 96, "h": 64, "way": "wide"} for i, nm in enumerate(names, 1)]
    (kit / ".kit" / "sheet.json").write_text(json.dumps({"folder": str(kit / "Photos"), "photos": rows, "retired": []}, indent=1), encoding="utf-8")
    return kit


def rb(p):
    """A file's bytes; nothing when it is not there (so a group runs to its end on scripts that never made it)."""
    try:
        return Path(p).read_bytes()
    except OSError:
        return b""


def saved(obj):
    """The bytes a record of the Assistant's is saved as: its JSON, with this computer's own line ends (a PC's are CRLF)."""
    return json.dumps(obj, indent=1, ensure_ascii=False).replace("\n", os.linesep).encode("utf-8")


def move(a, b):
    """A pretend drive's folder renamed (the drive pulled, or back under another name). On a PC a small job just started
    on it (a post kit's copies, its search words) can still have a file there open for a moment: that is waited for."""
    end = time.monotonic() + 60
    while True:
        try:
            return os.rename(a, b)
        except PermissionError:
            if not WINDOWS or time.monotonic() > end:
                raise
            time.sleep(0.25)


def names_in(home):
    return [s["name"] for s in json.loads((home / "queue.json").read_text(encoding="utf-8"))["shoots"]]


# ---------------------------------------------------------------- N42: the editing queue's list, one change at a time

def n42_queue_one_at_a_time(work):
    print("\nN42. The editing queue's list is read, changed and saved as one step, under one lock")
    base, home, env = world(work, "n42")

    # the fault: programs that change the list at the same moment each said Added, and some were lost
    ps = [start("edit_queue.py", "add-manual", "--name", f"Client {i}", env=env) for i in range(1, 9)]
    outs = [p.communicate()[0].decode("utf-8", "replace") for p in ps]
    kept = names_in(home)
    check("eight shoots added at the same moment by eight programs: each said Added, exit 0",
          all(p.returncode == 0 for p in ps) and all("Added: Client" in o for o in outs), outs)
    check("...and all eight are in the list afterwards (before: about half)", sorted(kept) == sorted(f"Client {i}" for i in range(1, 9)), kept)
    check("the version before is kept beside the list (queue.prev.json)", (home / "queue.prev.json").is_file(), sorted(os.listdir(home)))

    # the name other parts of the Assistant are promised: update(change) saves as one step and then rewrites the page
    code, text, got = py("""
import edit_queue
page = edit_queue.HOME / "queue.html"
before = page.read_text(encoding="utf-8") if page.is_file() else ""
def change(q):
    for s in q["shoots"]:
        if s["name"] == "Client 3":
            s["name"] = "Okafor wedding"
q = edit_queue.update(change)
after = page.read_text(encoding="utf-8")
stamp = page.stat().st_mtime_ns
q2 = edit_queue.update(lambda q: None)             # nothing changed: nothing saved, the page left as it is
out({"in_list": any(s["name"] == "Okafor wedding" for s in q["shoots"]), "was": "Okafor wedding" in before,
     "now": "Okafor wedding" in after, "left": page.stat().st_mtime_ns == stamp, "same": q2 == q})
""", env)
    check("update(change), as the rename and report scripts are promised it: the change is saved and the page rewritten after; no change, nothing written",
          got == {"in_list": True, "was": False, "now": True, "left": True, "same": True}, text)

    # the ordinary day: the list's bytes are what they always were for the same change
    base, home, env = world(work, "n42-day")
    code, text = run("edit_queue.py", "add-manual", "--name", "Garcia  family", "--due", "2027-01-05", "--shot", "2026-12-01", env=env)
    raw = (home / "queue.json").read_text(encoding="utf-8")
    q = json.loads(raw)
    check("add-manual says what it always said", code == 0 and text.strip().endswith("Added: Garcia family, due Tue Jan 5."), text)
    check("the list is saved in the form it always was (indent 1, their letters kept as typed)",
          raw == json.dumps(q, indent=1, ensure_ascii=False) and list(q) == ["shoots", "picks", "manual_order"], raw[:300])
    row = q["shoots"][0]
    check("a row's fields, in the order they always were",
          list(row) == ["id", "name", "shot", "due", "count", "folder", "studio", "shoot", "thumbs", "status", "added"]
          and row["id"] == "garcia-family-2026-12-01" and row["name"] == "Garcia family" and row["due"] == "2027-01-05"
          and row["status"] == "waiting", row)
    check("the page is rewritten after the change, as before", (home / "queue.html").is_file() and "Garcia family" in (home / "queue.html").read_text(encoding="utf-8"))
    code, text = run("edit_queue.py", "add-list", "--names", "Zoë, Toni: 2027-01-09, Zoë", env=env)
    q = json.loads((home / "queue.json").read_text(encoding="utf-8"))
    check("add-list: the same lines as before, the twin named, nothing extra kept in the rows",
          code == 0 and "Added 3 shoots to the editing queue, in this order:" in text
          and "(there was already a Zoë; this is a second one)" in text and all("dup_of" not in s for s in q["shoots"])
          and "Zoë" in (home / "queue.json").read_text(encoding="utf-8"), text)
    code, text = run("edit_queue.py", "done", "garcia", env=env)
    check("done: delivered, as before", code == 0 and "Delivered: Garcia family." in text, text)
    before = (home / "queue.json").read_bytes()
    prev_before = rb(home / "queue.prev.json")
    code, text = run("edit_queue.py", "done", "garcia", env=env)
    check("done asked twice: the same words, and nothing is saved again (the version before stays the one before the last real change)",
          code == 0 and "was already delivered" in text and (home / "queue.json").read_bytes() == before
          and rb(home / "queue.prev.json") == prev_before, text)
    code, text = run("edit_queue.py", "list", env=env)
    check("list still reads it", code == 0 and "Toni" in text and "Zoë" in text, text)

    # the backup's last step: shoots registered with their small pictures, twice is harmless
    rec = pretend_backup(base)
    code, text = run("edit_queue.py", "register", "--night", rec, env=env)
    q = json.loads((home / "queue.json").read_text(encoding="utf-8"))
    smith = next((s for s in q["shoots"] if s["name"] == "Smith"), {})
    check("register: both shoots added, in Uploaded shoots, as before", code == 0 and "2 shoots added, in Uploaded shoots." in text
          and smith.get("status") == "archived", text)
    check("...each with its three small pictures under its own id, named as before",
          smith.get("thumbs") == [f"queue-thumbs/{smith.get('id')}/{i}.jpg" for i in range(3)]
          and all((home / p).is_file() for p in smith.get("thumbs") or ["-"]), smith)
    check("...and the pictures are the backup's own small previews, byte for byte",
          [(home / p).read_bytes() for p in smith.get("thumbs") or []] ==
          [(rec / "groups" / f"g1-{k}.jpg").read_bytes() for k in (0, 1, 2)], smith.get("thumbs"))
    check("...no scratch folder is left in queue-thumbs", not [p.name for p in (home / "queue-thumbs").iterdir() if p.name.startswith(".")],
          sorted(p.name for p in (home / "queue-thumbs").iterdir()))
    code, text = run("edit_queue.py", "register", "--night", rec, env=env)
    check("register again: 'Those shoots were already there.'", code == 0 and "Those shoots were already there." in text, text)
    code, text = run("edit_queue.py", "add", "--night", rec, "--shoot", "s2", "--due", "2027-01-12", env=env)
    check("add (a backed-up shoot, with a due date): Updated, as before", code == 0 and "Updated: Jones, due Tue Jan 12." in text, text)

    # a press while register is still copying small pictures is answered at once (the lock is only for read, change, save)
    base, home, env = world(work, "n42-press")
    rec = pretend_backup(base)
    code, text, got = py("""
import shutil
import edit_queue
real = shutil.copyfile
started, go = threading.Event(), threading.Event()
def slow(src, dst, *a, **k):
    started.set()
    go.wait(20)                      # the drive is slow: the copy of a small picture hangs here
    return real(src, dst, *a, **k)
edit_queue.shutil.copyfile = slow
res = {}
th = threading.Thread(target=lambda: res.update(reg=edit_queue.register(sys.argv[1])[0]))
th.start()
started.wait(20)
t0 = time.time()
edit_queue.update(lambda q: edit_queue.add_manual(q, "Pressed meanwhile") and None)
took = time.time() - t0
mid = [s["name"] for s in edit_queue.load()["shoots"]]
go.set()
th.join(30)
out({"took": took, "mid": mid, "reg": res.get("reg"), "after": [s["name"] for s in edit_queue.load()["shoots"]]})
""", env, rec)
    got = got or {}
    check("a press while register is copying small pictures is answered at once (under a second)",
          got.get("took") is not None and got["took"] < 1.0 and got.get("mid") == ["Pressed meanwhile"], text)
    check("...and when the copying ends both are in the list: the press and the backup's shoots",
          got.get("reg") == 2 and sorted(got.get("after") or []) == ["Jones", "Pressed meanwhile", "Smith"], text)

    # busy: the lock kept by something else for longer than the wait. Nothing is saved unlocked.
    base, home, env = world(work, "n42-busy")
    run("edit_queue.py", "add-manual", "--name", "Already here", env=env)
    before = (home / "queue.json").read_bytes()
    holder = subprocess.Popen([sys.executable, "-c", PRELUDE + """
import this_computer
f = open(sys.argv[1], "ab")
print("held" if this_computer.try_lock(f) else "not held", flush=True)
sys.stdin.read()
""", str(home / "queue.lock")], env=base_env(env), stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    try:
        said = holder.stdout.readline().decode().strip()
        code, text, got = py("""
import edit_queue
try:
    edit_queue.update(lambda q: q.__setitem__("enabled", True), wait=0.4)
    out({"raised": None})
except Exception as e:
    out({"raised": type(e).__name__, "os": isinstance(e, OSError), "words": getattr(e, "words", "")})
""", env)
        got = got or {}
        check("the list's lock kept by another program: update() waits its turn, then raises Busy (an OSError) in plain words",
              said == "held" and got.get("raised") == "Busy" and got.get("os") is True and "busy right now" in got.get("words", "")
              and "/" not in got.get("words", ""), text)
        check("...and nothing was saved without the lock", (home / "queue.json").read_bytes() == before)
        code, text, _ = py("""
import edit_queue
edit_queue.PRESS_WAIT = 0.4
sys.argv = ["edit_queue.py", "setup", "--on"]
edit_queue.main()
""", env)
        check("a command that can't get its turn says so and ends with its own exit code (3), so the backup can do its last step later",
              code == 3 and "STOP: The editing queue is busy right now, so nothing was changed." in text
              and (home / "queue.json").read_bytes() == before, (code, text))
    finally:
        holder.stdin.close()
        holder.wait(20)
    code, text = run("edit_queue.py", "setup", "--on", env=env)
    check("once the lock is let go the same command goes through", code == 0 and "The editing queue is on." in text
          and json.loads((home / "queue.json").read_text(encoding="utf-8")).get("enabled") is True, text)

    # an unreadable list stops, as ever, and is never quietly replaced by its version before
    whole = (home / "queue.json").read_bytes()
    (home / "queue.json").write_bytes(whole[: len(whole) // 2])
    cut = (home / "queue.json").read_bytes()
    prev = rb(home / "queue.prev.json")
    for cmd in (["add-manual", "--name", "After the damage"], ["setup", "--off"], ["list"]):
        code, text = run("edit_queue.py", *cmd, env=env)
        check(f"an unreadable list: `{cmd[0]}` stops with 'could not be read. Nothing changed.'",
              code != 0 and "could not be read. Nothing changed." in text and (home / "queue.json").read_bytes() == cut
              and rb(home / "queue.prev.json") == prev, (code, text))
    (home / "queue.json").write_bytes(whole)

    # save() called without the lock still works, for a caller that was missed
    code, text, got = py("""
import edit_queue
q = edit_queue.load()
q["shoots"][0]["name"] = "Saved the old way"
edit_queue.save(q)
out([s["name"] for s in edit_queue.load()["shoots"]])
""", env)
    check("edit_queue.save(q) called the old way still saves", got == ["Saved the old way"], text)


# ---------------------------------------------------------------- N33: the older writers of a kit's record

def n33_kit_record_writers(work):
    print("\nN33. A pick, the reel's note, kit.py start and the Canva notes change a kit's record as one step, their own fields only")
    base, home, env = world(work, "n33")
    h = content_home(base, env)
    kit = hand_kit(h)
    exports = base / "Exports"
    for i in range(1, 4):
        photo(exports / f"E{i}.jpg", n=30 + i, when=f"2026:11:02 09:0{i}:00")

    # the ordinary day first: the same words, and the record in the form it always had
    code, text = run("kit.py", "picks", "Fake beach", "--singles", "1,2", "--carousel", "3,4,5", "--reel", "6+,7,8-", "--cover", "2", env=env)
    raw = (kit / ".kit" / "kit.json").read_text(encoding="utf-8")
    rec = json.loads(raw)
    check("kit.py picks says what it always said", code == 0 and "Picks: " in text and "reel 3" in text, text)
    check("...and the record is as it always was: the fields it had, in their order, then the pick's own",
          raw == json.dumps(rec, indent=1, ensure_ascii=False)
          and list(rec) == ["name", "date", "folder", "source", "dropped_as", "made", "photos", "reel_marks", "picks"]
          and rec["picks"] == {"singles": [1, 2], "carousel": [3, 4, 5], "reel": [6, 7, 8], "cover": [2]}
          and rec["reel_marks"] == {"6": "+", "8": "-"}, raw)
    before = (kit / ".kit" / "kit.json").read_bytes()
    code, text = run("kit.py", "picks", "Fake beach", "--singles", "99", env=env)
    check("a pick of a number that is not on the list still stops, and the record is not touched",
          code == 1 and "STOP: no photo numbered 99 on the sheet." in text and (kit / ".kit" / "kit.json").read_bytes() == before, text)

    # the fault: each of these read the record, and saved that copy a moment later. Another writer's save that
    # landed in between was put back to its older value. Here another writer lands just before each one's turn.
    code, text, got = py("""
import contextlib
import kit, canva_kit
k, exports = Path(sys.argv[1]), Path(sys.argv[2])
real, state = kit._held, {"field": None}
@contextlib.contextmanager
def held(lock_file, wait):
    with real(lock_file, wait) as got:
        if state["field"]:
            f, state["field"] = state["field"], None
            r = kit.load_rec(target[0])           # another writer of the Assistant's saves a field of its own
            r[f] = "saved by another writer"
            kit.save_rec(target[0], r)
        yield got
kit._held = held
target = [k]
res = {}
def after(label, call, which=None):
    target[0] = which or k
    state["field"] = "other_" + label
    call()
    res[label] = kit.load_rec(target[0]).get("other_" + label)
after("pick", lambda: kit.set_picks(k, "1,3", None, None, "4,5+", None))
after("reel", lambda: kit.note_reel(k, "Fake beach reel"))
after("canva", lambda: canva_kit.note(k, "carousel", "DAF1", "https://www.canva.com/design/DAF1/edit", "T1"))
second = kit.start_from_folder(exports, "Second one")
after("start", lambda: kit.start_from_folder(exports, "Second one"), second)
rec = kit.load_rec(k)
res["rec"] = {"picks": rec.get("picks"), "reel": (rec.get("reel") or {}).get("project"), "canva": ((rec.get("canva") or {}).get("carousel") or {}).get("design_id"),
              "names": rec.get("photos")}
res["second"] = kit.load_rec(second)
out(res)
""", env, kit, exports)
    got = got or {}
    for label, what in (("pick", "a pick"), ("reel", "the reel's note"), ("canva", "a Canva note"), ("start", "kit.py start on a kit that is already there")):
        check(f"{what}: what another writer saved just before its turn is still in the record (before: put back to the older copy)",
              got.get(label) == "saved by another writer", text)
    check("...and each one's own change landed too",
          (got.get("rec") or {}).get("picks", {}).get("singles") == [1, 3] and got["rec"]["picks"].get("reel") == [4, 5]
          and got["rec"]["reel"] == "Fake beach reel" and got["rec"]["canva"] == "DAF1" and len(got["rec"]["names"]) == 8
          and (got.get("second") or {}).get("photos") == ["E1.jpg", "E2.jpg", "E3.jpg"], text)
    sec = got.get("second") or {}
    check("kit.py start's new kit has the record it always had (its fields, in order)",
          list(sec)[:7] == ["name", "date", "folder", "source", "made", "photos_dir", "photos"] and sec.get("source") == "folder"
          and sec.get("photos_dir") == str(exports), sec)

    # a writer that can't have the lock carries on after its wait, as it always has: with the record read after
    # the wait, never a copy from before it
    code, text, got = py("""
import kit, this_computer
k = Path(sys.argv[1])
f = open(k / ".kit" / "kit.lock", "ab")
held = this_computer.try_lock(f)                  # another program keeps the kit's lock
kit.REC_LOCK_WAIT = 0.4
t0 = time.time()
kit.set_picks(k, "7", None, None, None, None)
took = time.time() - t0
rec = kit.load_rec(k)
out({"held": bool(held), "took": took, "singles": rec["picks"].get("singles"), "reel": (rec.get("reel") or {}).get("project"),
     "other": rec.get("other_pick")})
""", env, kit, timeout=60)
    got = got or {}
    if got.get("held"):
        check("the kit's lock kept by another program: the writer waits, then carries on with a fresh read (its own field in, every other field kept)",
              got.get("singles") == [7] and got.get("reel") == "Fake beach reel" and got.get("other") == "saved by another writer"
              and got.get("took", 0) >= 0.3, text)
    else:
        skip("the kit's lock kept by another program", "no file locks here")


# ---------------------------------------------------------------- N29: three records that were read as empty

def half(p):
    b = p.read_bytes()
    p.write_bytes(b[: len(b) // 2])


def kits_in(h):
    return sorted(p.name for p in (h / "Your Content").iterdir() if p.is_dir() and not p.name.startswith("."))


def n29_records_never_read_as_empty(work):
    print("\nN29. The drop log, the new-shoots log and a picker's saved order: unreadable is never 'nothing there'")

    # ---- the drop log
    base, home, env = world(work, "n29-drop")
    h = content_home(base, env)
    for i in (1, 2, 3):
        photo(h / "Drop a shoot here" / "Lake" / f"IMG_000{i}.jpg", n=i, when=f"2026:11:03 08:0{i}:00")
    run("posts.py", "look", env=env)
    code, text = run("posts.py", "sort", "--one", "Lake", env=env)
    logp = h / ".studio" / "drop-log.json"
    raw = logp.read_text(encoding="utf-8")
    log = json.loads(raw)
    check("an ordinary sort: the same closing words as ever", code == 0 and text.strip().splitlines()[-1].startswith("Done. Copied 3 photos into Your Content:")
          and "clear it out whenever you like." in text, text)
    check("...the drop log is saved in the form it always was, and its version before is kept beside it",
          raw == json.dumps(log, indent=1, ensure_ascii=False) and list(log) == ["runs"] and log["runs"][0]["status"] == "done"
          and list(log["runs"][0]) == ["started", "mode", "status", "shoots", "moves", "problems"]
          and (h / ".studio" / "drop-log.prev.json").is_file(), raw[:400])
    code, text = run("posts.py", "look", env=env)
    check("...and a look afterwards says everything was already copied, as ever", code == 2 and "has already been copied into Your Content" in text
          and "could not be read" not in text, text)
    whole, prev = logp.read_bytes(), rb(h / ".studio" / "drop-log.prev.json")
    half(logp)
    code, text = run("posts.py", "look", env=env)
    check("the drop log cut short: the look uses the version before and says so (before: it offered the same photos as new)",
          "the copy of it kept from just before was used" in text and "has already been copied into Your Content" in text
          and "I looked through" not in text, text)
    code, text = run("posts.py", "sort", "--one", "Lake two", env=env)
    check("...and a sort under another name copies nothing a second time (before: the same 3 photos landed twice)",
          kits_in(h) == ["Lake_11-03-26"], (code, text, kits_in(h)))
    check("...the damaged log's bytes are kept under a name of their own, never deleted",
          any(p.name.startswith("drop-log.damaged-") for p in (h / ".studio").iterdir()), sorted(p.name for p in (h / ".studio").iterdir()))
    # with no version before to use: stop, and save nothing over it
    logp.write_bytes(whole[: len(whole) // 2])
    (h / ".studio" / "drop-log.prev.json").write_bytes(prev[: len(prev) // 2])
    cut = logp.read_bytes()
    for cmd in (["look"], ["sort", "--one", "Lake two"]):
        code, text = run("posts.py", *cmd, env=env)
        check(f"the drop log and its version before both unreadable: `{cmd[0]}` stops in plain words, nothing copied, nothing saved over it",
              code == 1 and "can't be read right now, so nothing was copied and nothing was changed" in text
              and "Traceback" not in text and logp.read_bytes() == cut and kits_in(h) == ["Lake_11-03-26"], (code, text))
    logp.write_bytes(whole)
    (h / ".studio" / "drop-log.prev.json").write_bytes(prev)
    if not WINDOWS:
        os.chmod(logp, 0)
        code, text = run("posts.py", "look", env=env)
        os.chmod(logp, 0o644)
        check("the drop log there but not to be opened at that moment: stop ('try again in a moment'), never the version before, nothing changed",
              code == 1 and "can't be read right now" in text and "kept from just before" not in text and logp.read_bytes() == whole, (code, text))

    # ---- the new-shoots log
    base, home, env = world(work, "n29-new")
    h = content_home(base, env)
    exp = base / "Garcia Finals"
    for i in (1, 2, 3):
        photo(exp / f"G-{i}.jpg", n=10 + i, when=f"2026:11:04 08:0{i}:00")
    code, text = run("new_shoot.py", "make", exp, env=env)
    logp = h / ".studio" / "new-shoots.json"
    made = kits_in(h)
    if code != 0 or len(made) != 1:
        skip("the new-shoots log", "new_shoot.py make did not make a shoot here: " + text[-300:])
    else:
        raw = logp.read_text(encoding="utf-8")
        log = json.loads(raw)
        check("an ordinary new shoot: its log is saved in the form it always was, and its version before is kept beside it",
              raw == json.dumps(log, indent=1, ensure_ascii=False) and log["runs"][0]["status"] == "done"
              and (h / ".studio" / "new-shoots.prev.json").is_file(), raw[:300])
        whole, prev = logp.read_bytes(), rb(h / ".studio" / "new-shoots.prev.json")
        half(logp)
        code, text = run("new_shoot.py", "make", exp, env=env)
        check("the new-shoots log cut short: the same folder goes back to its shoot (before: 'already a shoot called', then a second shoot)",
              code == 0 and "going back to it" in text and kits_in(h) == made, (code, text))
        logp.write_bytes(whole[: len(whole) // 2])
        (h / ".studio" / "new-shoots.prev.json").write_bytes(prev[: len(prev) // 2])
        cut = logp.read_bytes()
        code, text = run("new_shoot.py", "make", exp, "--name", "Garcia second", env=env)
        check("the log and its version before both unreadable: stop in plain words, no second shoot, nothing saved over the log",
              code == 1 and "list of the shoots it has made can't be read right now, so nothing was copied" in text
              and kits_in(h) == made and logp.read_bytes() == cut, (code, text, kits_in(h)))
        logp.write_bytes(whole)
        (h / ".studio" / "new-shoots.prev.json").write_bytes(prev)
        code, text = run("new_shoot.py", "make", exp, env=env)
        check("with the log whole again the same folder goes back to its shoot, as ever", code == 0 and "going back to it" in text and kits_in(h) == made, text)

    # ---- a picker's saved order
    base, home, env = world(work, "n29-order")
    h = content_home(base, env)
    kit = hand_kit(h)
    run("kit.py", "picks", "Fake beach", "--carousel", "1,2,3,4", env=env)
    code_ = """
import arrange
kit = arrange.kit_by_name(sys.argv[1])
res = {"steps": []}
try:
    for order in json.loads(sys.argv[2]):
        data, p = arrange.sync(kit, "carousel")
        st, ans = arrange.save_from_page({"kit": sys.argv[1], "piece": "carousel", "stamp": p["stamp"], "nums": order,
                                          "base": p["now"].get("rev", 0), "page": "test0001", "done": False})
        res["steps"].append([st, ans.get("words")])
    data, p = arrange.sync(kit, "carousel")
    res.update(now=p["now"]["nums"], by=p["now"].get("by"), earlier=[e["nums"] for e in p.get("earlier") or []])
except arrange.Busy as e:
    res["raised"] = [type(e).__name__, isinstance(e, arrange.Busy)]
out(res)
"""
    code, text, got = py(code_, env, kit.name, json.dumps([[3, 1, 2], [5, 4, 3, 1]]))
    ap = kit / ".kit" / "arrange.json"
    got = got or {}
    raw = ap.read_text(encoding="utf-8") if ap.is_file() else ""
    check("an ordinary day in the picker: two orders saved, the newest is the order, the record in the form it always was",
          got.get("steps") == [[200, "Saved"], [200, "Saved"]] and got.get("now") == [5, 4, 3, 1] and got.get("by") == "you"
          and raw == json.dumps(json.loads(raw or "{}"), indent=1, ensure_ascii=False) and (kit / ".kit" / "arrange.prev.json").is_file(), text)
    whole, prev = ap.read_bytes(), rb(kit / ".kit" / "arrange.prev.json")
    half(ap)
    code, text, got = py(code_, env, kit.name, "[]")
    got = got or {}
    check("the saved order cut short: the order they made before is used (before: thrown back to the Assistant's pick, and saved over)",
          got.get("now") == [3, 1, 2] and got.get("by") == "you", text)
    if not WINDOWS:
        os.chmod(ap, 0)
        code, text, got = py(code_, env, kit.name, "[[2, 1]]")
        code2, text2 = run("arrange.py", "earlier", "Fake beach", "--piece", "carousel", env=env)
        os.chmod(ap, 0o644)
        check("the order there but not to be opened at that moment: the picker says 'not now' (a Busy), and nothing is saved over it",
              (got or {}).get("raised") == ["Unreadable", True], text)
        check("...and the chat's command says so in plain words", code2 == 2 and "saved order can't be read right now, so nothing was changed" in text2
              and "Traceback" not in text2, (code2, text2))
    # Damaged with no good version before (every kit last saved before Dec 23): nobody can read it any more. Refusing
    # shut both designers and the picker of that shoot for good, so it starts from the pick, and the bytes are kept.
    ap.write_bytes(whole[: len(whole) // 2])
    (kit / ".kit" / "arrange.prev.json").unlink()
    cut = ap.read_bytes()
    code, text = run("arrange.py", "earlier", "Fake beach", "--piece", "carousel", env=env)
    check("the order damaged and none from before it: the chat's command says so and changes nothing", "saved order is damaged" in text
          and "Traceback" not in text and ap.read_bytes() == cut, (code, text))
    code, text, got = py("""
import arrange, design
kit = arrange.kit_by_name(sys.argv[1])
p = arrange.state_for_page(kit, "carousel")
d = design.state_for_page(kit, "carousel") if hasattr(design, "state_for_page") else None
out({"nums": p["pick"]["nums"] if isinstance(p.get("pick"), dict) else True})
""", env, kit.name)
    check("...the pages of that shoot open again, from the photos picked (before: 'Try again in a moment', for good)", bool(got), text)
    kept = [q.read_bytes() for q in (kit / ".kit").glob("arrange.damaged-*.json")] + [ap.read_bytes()]
    check("...and the damaged file is kept, byte for byte", cut in kept, sorted(os.listdir(kit / ".kit")))
    code, text, got = py(code_, env, kit.name, "[[2, 1]]")
    check("...a new order is saved and holds", (got or {}).get("now") == [2, 1] and cut in [q.read_bytes() for q in (kit / ".kit").glob("arrange.damaged-*.json")], text)
    ap.write_bytes(whole)
    code, text, got = py(code_, env, kit.name, "[]")
    check("with the record whole again the picker shows their order, as ever", (got or {}).get("now") == [5, 4, 3, 1], text)


# ---------------------------------------------------------------- D24: a leftover partial name is never written through

COPY = """
import posts
got = posts.copy_checked(Path(sys.argv[1]), Path(sys.argv[2]))
out({"hash": got})
"""


def facts(p):
    st = os.stat(p)
    return {"bytes": Path(p).read_bytes(), "names": st.st_nlink, "number": st.st_ino, "mtime": int(st.st_mtime)}


def d24_leftover_partial(work):
    print("\nD24. A copy into a post kit never writes through a leftover '.studio-partial' name")
    import hashlib
    base, home, env = world(work, "d24")
    exports, photos, theirs = base / "Exports", base / "Your Content" / "Beach" / "Photos", base / "theirs"
    for d in (exports, photos, theirs):
        d.mkdir(parents=True)
    src, dst, part = exports / "A.jpg", photos / "A.jpg", photos / "A.jpg.studio-partial"
    one, two = b"edit-1" + b"\x01" * 2994, b"edit-2" + b"\x02" * 2394

    # the ordinary day: no leftover
    plain_src, plain_dst = exports / "B.jpg", photos / "B.jpg"
    plain_src.write_bytes(one)
    os.utime(plain_src, (1790000000, 1790000000))
    code, text, got = py(COPY, env, plain_src, plain_dst)
    check("an ordinary copy: the hash back, the same bytes and file time under the real name, no partial left, the original untouched",
          (got or {}).get("hash") == hashlib.sha256(one).hexdigest() and plain_dst.read_bytes() == one
          and int(plain_dst.stat().st_mtime) == 1790000000 and sorted(p.name for p in photos.iterdir()) == ["B.jpg"]
          and plain_src.read_bytes() == one, text)
    code, text, got = py(COPY, env, plain_src, plain_dst)
    check("...and the same copy asked again is compared, never replaced", (got or {}).get("hash") == hashlib.sha256(one).hexdigest()
          and facts(plain_dst)["names"] == 1, text)
    plain_src.write_bytes(two)
    before = facts(plain_dst)
    code, text, got = py(COPY, env, plain_src, plain_dst)
    check("...and a different photo under a name that is taken is refused, the one there left as it is",
          (got or {}).get("hash") is None and facts(plain_dst) == before, text)

    # cut off between the new name and dropping the old one (the tests' own stop): one file, two names
    src.write_bytes(one)
    code, text, got = py(COPY, dict(env, STUDIO_LINK_STOP_FOR_TESTS=f"A.jpg|{base / 'stopped-once'}"), src, dst)
    linked = dst.is_file() and part.is_file() and os.stat(dst).st_ino == os.stat(part).st_ino
    if not linked:
        skip("the leftover partial name", "this folder's drive gave no second name at the cut-off (no hard links here)")
        return
    # (a) they move the photo out to a folder of their own and rename it, before any other run
    os.rename(dst, theirs / "my keeper.jpg")
    src.write_bytes(two)
    code, text, got = py(COPY, env, src, dst)
    keeper = theirs / "my keeper.jpg"
    check("their moved photo, which nobody asked to change, still holds every byte (before: rewritten with the new export through the leftover name)",
          keeper.read_bytes() == one, f"{keeper.read_bytes()[:6]!r} {keeper.stat().st_size} bytes\n{text}")
    check("...the new copy is a new file of its own under the real name, read back right",
          (got or {}).get("hash") == hashlib.sha256(two).hexdigest() and dst.read_bytes() == two
          and os.stat(dst).st_ino != os.stat(keeper).st_ino and os.stat(dst).st_nlink == 1 and os.stat(keeper).st_nlink == 1, text)
    check("...and no partial name is left behind", not os.path.lexists(part), sorted(p.name for p in photos.iterdir()))

    # (b) the real name is there and the leftover is its twin: the next run drops the leftover name only
    src2, dst2, part2 = exports / "C.jpg", photos / "C.jpg", photos / "C.jpg.studio-partial"
    src2.write_bytes(one)
    py(COPY, dict(env, STUDIO_LINK_STOP_FOR_TESTS=f"C.jpg|{base / 'stopped-twice'}"), src2, dst2)
    twin = dst2.is_file() and part2.is_file() and os.stat(dst2).st_ino == os.stat(part2).st_ino
    number = os.stat(dst2).st_ino if twin else None
    code, text, got = py(COPY, env, src2, dst2)
    check("a cut-off copy under both names: the next run drops the leftover name; the copy keeps its real name, the same file, every byte",
          twin and (got or {}).get("hash") == hashlib.sha256(one).hexdigest() and not os.path.lexists(part2)
          and dst2.read_bytes() == one and os.stat(dst2).st_ino == number and os.stat(dst2).st_nlink == 1, text)

    # (c) a leftover that is NOT the copy's twin beside a copy that is there: left alone
    src3, dst3, part3 = exports / "D.jpg", photos / "D.jpg", photos / "D.jpg.studio-partial"
    src3.write_bytes(one)
    dst3.write_bytes(one)
    part3.write_bytes(b"half of something")
    code, text, got = py(COPY, env, src3, dst3)
    check("a partial name that is not the copy's twin, beside a copy that is there: nothing is removed",
          (got or {}).get("hash") == hashlib.sha256(one).hexdigest() and part3.read_bytes() == b"half of something" and dst3.read_bytes() == one, text)

    # (d) our own half-made copy from a run that died mid-write: the next copy is whole
    src4, dst4, part4 = exports / "E.jpg", photos / "E.jpg", photos / "E.jpg.studio-partial"
    src4.write_bytes(two)
    part4.write_bytes(b"x" * 9000)
    code, text, got = py(COPY, env, src4, dst4)
    check("a half-made copy left by a run that died: the next copy is whole and right, and no partial is left",
          (got or {}).get("hash") == hashlib.sha256(two).hexdigest() and dst4.read_bytes() == two and not os.path.lexists(part4), text)


# ---------------------------------------------------------------- D23: a cut-off sort is finished only on proof

CUT_SORT = """
# the real sort, ended dead (as a power cut would) after N copies: the log stays "copying", nothing more is written
n = int(sys.argv[1]); sys.argv = ["posts.py"] + sys.argv[2:]
import posts
real, count = posts.copy_move, [0]
def cut(m, src, dst, problems):
    real(m, src, dst, problems)
    count[0] += 1
    if count[0] >= n:
        sys.stdout.flush(); os._exit(137)
posts.copy_move = cut
sys.exit(posts.main())
"""
DONE_TAIL = (" Every copy was checked against the original. What you dropped is still in the drop box, exactly as you dropped it:"
             " put it back where it came from if you moved it in by accident, or clear it out whenever you like.")


def cut_off_sort(work, name, copies=3, cut_after=3):
    """A drop of `copies` photos whose sort is cut off after `cut_after` copies. (base, home folder, env, the drop
    folder, {name: bytes}, the kit folder, the log's path)."""
    base, home, env = world(work, name)
    h = content_home(base, env)
    drop = h / "Drop a shoot here" / "Park"
    for i in range(1, copies + 1):
        photo(drop / f"IMG_000{i}.jpg", n=i, when=f"2026:11:02 09:0{i}:00")
    orig = {p.name: p.read_bytes() for p in sorted(drop.iterdir())}
    run("posts.py", "look", env=env)
    code, text, _ = py(CUT_SORT, env, cut_after, "sort", "--one", "Park")
    kit = h / "Your Content" / "Park_11-02-26"
    return base, h, env, drop, orig, kit, h / ".studio" / "drop-log.json"


def last_run(logp):
    return json.loads(logp.read_text(encoding="utf-8"))["runs"][-1]


def d23_cut_off_sort(work):
    print("\nD23. A cut-off drop-box sort is finished only with a fingerprint behind every copy")

    # the ordinary day, 1: a sort that runs through
    base, home, env = world(work, "d23-plain")
    h = content_home(base, env)
    for i in (1, 2, 3):
        photo(h / "Drop a shoot here" / "Park" / f"IMG_000{i}.jpg", n=i, when=f"2026:11:02 09:0{i}:00")
    run("posts.py", "look", env=env)
    code, text = run("posts.py", "sort", "--one", "Park", env=env)
    want = "Done. Copied 3 photos into Your Content: \"Park_11-02-26\" (3)." + DONE_TAIL
    check("a sort that runs through: the closing line, word for word what it was", code == 0 and text.strip().splitlines()[-1] == want, text)
    r = last_run(h / ".studio" / "drop-log.json")
    check("...and its run in the log has the fields it always had (no new ones)", list(r) == ["started", "mode", "status", "shoots", "moves", "problems"]
          and r["status"] == "done" and all(list(m) == ["src", "dst", "shoot", "size", "mtime", "done", "sha256"] for m in r["moves"]), r)

    # the ordinary day, 2: cut off, the drop box as it was, every copy whole
    base, h, env, drop, orig, kit, logp = cut_off_sort(work, "d23-stay")
    before = last_run(logp)
    check("(the cut-off sort left its run 'copying', with no copy noted as done)", before["status"] == "copying"
          and not any(m.get("done") for m in before["moves"]) and sorted(p.name for p in (kit / "Photos").iterdir()) == sorted(orig), before)
    code, text = run("posts.py", "sort", "--one", "Park", env=env)
    r = last_run(logp)
    check("a cut-off sort finished with the drop box as it was: every copy compared with its original, and the same closing words as ever",
          code == 0 and text.strip().splitlines() == ["Finished a sort that was cut off earlier.", want]
          and r["status"] == "done" and all(m.get("done") and m.get("sha256") for m in r["moves"]) and "unchecked" not in r, text)

    # the fault: cut off, then the folder dragged back out of the drop box; two copies have their names and half their bytes
    base, h, env, drop, orig, kit, logp = cut_off_sort(work, "d23-gone")
    for name in ("IMG_0002.jpg", "IMG_0003.jpg"):
        (kit / "Photos" / name).write_bytes(orig[name][: len(orig[name]) // 2])
    (base / "elsewhere").mkdir()
    drop.rename(base / "elsewhere" / "Park")
    code, text = run("posts.py", "sort", "--one", "Park", env=env)
    r = last_run(logp)
    check("the originals gone from the drop box: no copy is marked done on its name alone (before: all three, two of them half a photo)",
          not any(m.get("done") for m in r["moves"]) and r["status"] == "problems"
          and r.get("unchecked") == [f"Your Content/Park_11-02-26/Photos/IMG_000{i}.jpg" for i in (1, 2, 3)], r)
    check("...the closing words say which copies could not be checked and that the originals are not in the drop box (exit 1)",
          code == 1 and "STOP: 3 of the 3 copies from the sort that was cut off could not be checked." in text
          and "are not in the drop box any more" in text and "IMG_0001.jpg, IMG_0002.jpg, IMG_0003.jpg" in text and "Traceback" not in text, text)
    check("...and never 'Every copy was checked', 'still in the drop box' or 'clear it out'",
          "Every copy was checked" not in text and "still in the drop box" not in text and "clear" not in text, text)
    code2, text2 = run("posts.py", "sort", "--one", "Park", env=env)
    check("...asked again, nothing is called done either (the run is closed; the answer is a plain stop)",
          code2 != 0 and "Done." not in text2 and not any(m.get("done") for m in last_run(logp)["moves"]), text2)

    # the same, when the next thing they ask for is a look: it is said there too, never passed over
    base, h, env, drop, orig, kit, logp = cut_off_sort(work, "d23-look")
    (base / "elsewhere").mkdir()
    drop.rename(base / "elsewhere" / "Park")
    code, text = run("posts.py", "look", env=env)
    check("the next command a look: it says the copies that could not be checked, too (before: only 'Finished a sort...')",
          "3 of the 3 copies from the sort that was cut off could not be checked." in text and "Every copy was checked" not in text
          and not any(m.get("done") for m in last_run(logp)["moves"]), text)

    # with the original gone, a copy whose fingerprint the log wrote when it was made, and still has it, is done
    base, h, env, drop, orig, kit, logp = cut_off_sort(work, "d23-hash")
    import hashlib
    log = json.loads(logp.read_text(encoding="utf-8"))
    for m in log["runs"][-1]["moves"]:
        m["sha256"] = hashlib.sha256(orig[Path(m["src"]).name]).hexdigest()       # as a log saved part way would hold it
    logp.write_text(json.dumps(log, indent=1, ensure_ascii=False), encoding="utf-8")
    (kit / "Photos" / "IMG_0003.jpg").write_bytes(orig["IMG_0003.jpg"][:200])
    (base / "elsewhere").mkdir()
    drop.rename(base / "elsewhere" / "Park")
    code, text = run("posts.py", "sort", "--one", "Park", env=env)
    r = last_run(logp)
    check("a copy that still has the fingerprint the log wrote for it is done; one that does not is not, and is named",
          [bool(m.get("done")) for m in r["moves"]] == [True, True, False] and r.get("unchecked") == ["Your Content/Park_11-02-26/Photos/IMG_0003.jpg"]
          and code == 1 and "STOP: 1 of the 3 copies" in text and "IMG_0003.jpg" in text and "IMG_0001.jpg" not in text, text)
    base, h, env, drop, orig, kit, logp = cut_off_sort(work, "d23-hash-all")
    log = json.loads(logp.read_text(encoding="utf-8"))
    for m in log["runs"][-1]["moves"]:
        m["sha256"] = hashlib.sha256(orig[Path(m["src"]).name]).hexdigest()
    logp.write_text(json.dumps(log, indent=1, ensure_ascii=False), encoding="utf-8")
    (base / "elsewhere").mkdir()
    drop.rename(base / "elsewhere" / "Park")
    code, text = run("posts.py", "sort", "--one", "Park", env=env)
    last = text.strip().splitlines()[-1] if text.strip() else ""
    check("every copy proved by its fingerprint, the originals gone: done, 'Every copy was checked', and never 'still in the drop box'",
          code == 0 and last.startswith("Done. Copied 3 photos into Your Content:") and "Every copy was checked against the original." in last
          and "still in the drop box" not in last and "clear" not in last and "not all in the drop box any more" in last
          and all(m.get("done") for m in last_run(logp)["moves"]), text)


# ---------------------------------------------------------------- D1: "clear it out" only when everything has a checked copy

def tiny_png(path):
    import struct
    import zlib

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    raw = b"".join(b"\x00" + b"\x09\x09\x09" * 8 for _ in range(8))
    Path(path).write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 8, 8, 8, 2, 0, 0, 0))
                           + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def d1_clear_only_when_true(work):
    print("\nD1. The drop box's closing line says 'clear it out' only when everything in it has a checked copy")

    # the ordinary day: everything dropped was copied and checked (with Finder's own hidden file beside it)
    base, home, env = world(work, "d1-plain")
    h = content_home(base, env)
    drop = h / "Drop a shoot here" / "Beach"
    for i in (1, 2, 3):
        photo(drop / f"beach_{i}.jpg", n=i, when=f"2026:06:24 17:0{i}:00")
    (drop / ".DS_Store").write_bytes(b"finder")
    run("posts.py", "look", env=env)
    code, text = run("posts.py", "sort", "--one", "Beach", env=env)
    check("everything dropped was copied and checked: the closing line, word for word what it was",
          code == 0 and text.strip().splitlines()[-1] == "Done. Copied 3 photos into Your Content: \"Beach_06-24-26\" (3)." + DONE_TAIL, text)
    code, text = run("posts.py", "look", env=env)
    check("...and the look afterwards, word for word what it was",
          code == 2 and text.strip() == "Everything in the drop box has already been copied into Your Content (Beach_06-24-26). "
          "Nothing new to sort. You can clear the drop box whenever you like.", text)

    # a library package the look never opens is still in the drop box
    lib = drop / "Family.photoslibrary" / "originals"
    lib.mkdir(parents=True)
    (lib / "IMG_7001.HEIC").write_bytes(os.urandom(900))
    code, text = run("posts.py", "look", env=env)
    check("a Photos library still in the drop box: the look never says clear it, and names the library (before: 'You can clear the drop box whenever you like')",
          "clear" not in text and "Everything in the drop box" not in text
          and text.strip().endswith("Nothing new to sort. Still only in the drop box: a Photos library. Keep it."), text)
    # ...and a copy that is no longer what was copied
    copy = h / "Your Content" / "Beach_06-24-26" / "Photos" / "beach_1.jpg"
    copy.write_bytes(copy.read_bytes()[:10])
    code, text = run("posts.py", "look", env=env)
    check("a copy cut short since it was made: its photo is named as still only in the drop box, and nothing says clear it",
          "clear" not in text and "1 photo whose copy is gone or has changed since it was made, a Photos library. Keep those." in text, text)

    # a sort of one shoot out of a mixed drop
    base, home, env = world(work, "d1-mixed")
    h = content_home(base, env)
    drop = h / "Drop a shoot here" / "Summer"
    for i in (1, 2, 3):
        photo(drop / f"park_{i}.jpg", n=i, when=f"2026:03:14 10:0{i}:00")
        photo(drop / f"beach_{i}.jpg", n=10 + i, when=f"2026:06:24 17:0{i}:00")
    tiny_png(drop / "screenshot.png")
    for name in ("retouch.psd", "print.tif", "IMG_1.CR3", "clip.mov", "notes.txt"):
        (drop / name).write_bytes(os.urandom(2000))
    (drop / "Archive.photoslibrary").mkdir()
    (drop / "Archive.photoslibrary" / "Photos.sqlite").write_bytes(os.urandom(500))
    run("posts.py", "look", env=env)
    look = json.loads((h / ".studio" / "drop" / "look.json").read_text(encoding="utf-8"))
    beach = next((g["id"] for g in look["groups"] if any("beach" in f for f in g["files"])), None)
    code, text = run("posts.py", "sort", "--only", f"{beach}=Beach", env=env)
    last = text.strip().splitlines()[-1] if text.strip() else ""
    check("one shoot sorted out of a mixed drop: the closing line never says clear it (before: 'or clear it out whenever you like')",
          code == 0 and last.startswith("Done. Copied 3 photos into Your Content: \"Beach_06-24-26\" (3). Every copy was checked against the original.")
          and "clear" not in last, text)
    check("...it ends by naming what is still only in the drop box",
          last.endswith("put it back where it came from if you moved it in by accident. Still only in the drop box: "
                        "4 photos that haven't been copied, 1 TIFF, 1 Photoshop file, 1 RAW file, 1 video, 1 other file, "
                        "a Photos library. Keep those."), last)
    check("...and nothing in the drop box was touched", sorted(p.name for p in drop.iterdir()) == sorted(
        ["Archive.photoslibrary", "IMG_1.CR3", "clip.mov", "notes.txt", "print.tif", "retouch.psd", "screenshot.png"]
        + [f"park_{i}.jpg" for i in (1, 2, 3)] + [f"beach_{i}.jpg" for i in (1, 2, 3)]), sorted(p.name for p in drop.iterdir()))


# ---------------------------------------------------------------- T45: names the drive takes for one

def shas(folder):
    import hashlib
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(Path(folder).iterdir()) if p.is_file()} if Path(folder).is_dir() else {}


def t45_names_in_other_capitals(work):
    print("\nT45. Two photos whose names differ only in capitals both come in, and a retry never copies the shoot again")
    import unicodedata
    base, home, env = world(work, "t45")
    h = content_home(base, env)
    drop = h / "Drop a shoot here" / "Beach"
    a = photo(drop / "A" / "IMG_0001.jpg", n=1, when="2026:11:01 10:00:00")
    b = photo(drop / "B" / "img_0001.JPG", n=2, when="2026:11:01 10:01:00")
    photo(drop / "A" / "IMG_0002.jpg", n=3, when="2026:11:01 10:02:00")
    photo(drop / "B" / "img_0001-2.jpg", n=4, when="2026:11:01 10:03:00")     # the free name is taken by a photo of its own
    e1 = photo(drop / "A" / unicodedata.normalize("NFC", "Café.jpg"), n=5, when="2026:11:01 10:04:00")
    e2 = photo(drop / "B" / unicodedata.normalize("NFD", "café.jpg"), n=6, when="2026:11:01 10:05:00")
    run("posts.py", "look", env=env)
    code, text = run("posts.py", "sort", "--one", "Beach", env=env)
    got = shas(h / "Your Content" / "Beach_11-01-26" / "Photos")
    check("every photo is in, exit 0 (before: 'did not match the original after copying')", code == 0 and len(got) == 6, (code, text[-400:], sorted(got)))
    check("...each with its own picture", sorted(got.values()) == sorted(v for d in ("A", "B") for v in shas(drop / d).values()), got)
    check("...the first keeps its name and the second takes the next free one, before its ending",
          {"IMG_0001.jpg", "img_0001-2.jpg", "img_0001-3.JPG"} <= set(got) and got.get("img_0001-3.JPG") == shas(drop / "B")["img_0001.JPG"], sorted(got))
    check("...and what they dropped is as it was", a.is_file() and b.is_file() and e1.is_file() and e2.is_file())

    # the ordinary day: exact twins still take their subfolder's name in front, and nothing else changes its name
    base, home, env = world(work, "t45-plain")
    h = content_home(base, env)
    drop = h / "Drop a shoot here" / "Park"
    for i, name in enumerate(("One/P1.jpg", "Two/P1.jpg", "One/P2.jpg", "Two/P3.JPG"), 1):
        photo(drop / name, n=i, when=f"2026:11:01 10:0{i}:00")
    run("posts.py", "look", env=env)
    code, text = run("posts.py", "sort", "--one", "Park", env=env)
    check("a drop with no such twins: the names are what they always were",
          code == 0 and sorted(shas(h / "Your Content" / "Park_11-01-26" / "Photos")) == ["P2.jpg", "P3.JPG", "Park_One_P1.jpg", "Park_Two_P1.jpg"],
          sorted(shas(h / "Your Content" / "Park_11-01-26" / "Photos")))

    # one copy that did not match, looked at again: only that photo is offered, and the checked copies are used as they are
    base, home, env = world(work, "t45-retry")
    h = content_home(base, env)
    drop = h / "Drop a shoot here" / "Lake"
    for i in (1, 2, 3):
        photo(drop / f"L{i}.jpg", n=i, when=f"2026:11:01 10:0{i}:00")
    run("posts.py", "look", env=env)
    py("""
import posts
real = posts.copy_checked
posts.copy_checked = lambda src, dst, aside=None: None if Path(src).name == "L2.jpg" else real(src, dst, aside)
sys.argv = ["posts.py", "sort", "--one", "Lake"]
sys.exit(posts.main())
""", env)
    first = shas(h / "Your Content" / "Lake_11-01-26" / "Photos")
    code, text = run("posts.py", "look", env=env)
    check("after a sort in which one photo did not match, the look offers only that one (before: the whole shoot)",
          code == 0 and "I looked through the 1 photo in" in text and "(2 others in the drop box were copied into Your Content earlier" in text, text)
    code, text = run("posts.py", "sort", "--one", "Lake again", env=env)
    check("...sorted under another name it comes in, and the two checked copies are not copied a second time",
          code == 0 and sorted(shas(h / "Your Content" / "Lake again_11-01-26" / "Photos")) == ["L2.jpg"]
          and shas(h / "Your Content" / "Lake_11-01-26" / "Photos") == first and sorted(first) == ["L1.jpg", "L3.jpg"], (text, first))


# ---------------------------------------------------------------- N31: finishing a cut-off sort keeps the kit's record

def n31_cut_off_sort_keeps_the_record(work):
    print("\nN31. Finishing a cut-off drop-box sort brings the post kit's record up to date and never wipes it")
    base, h, env, drop, orig, kit, logp = cut_off_sort(work, "n31", copies=3, cut_after=1)
    run("kit.py", "show", kit.name, env=env)
    code, text = run("kit.py", "sheet", kit.name, env=env)
    run("kit.py", "picks", kit.name, "--reel", "1", env=env)
    run("kit.py", "rename", kit.name, "--to", "Garcia family", env=env)
    rec = kit / ".kit" / "kit.json"
    before = json.loads(rec.read_text(encoding="utf-8")) if rec.is_file() else {}
    check("(the half-made post kit was picked from and renamed)", before.get("shown_name") == "Garcia family" and before.get("picks"), (code, text, before))
    code, text = run("posts.py", "look", env=env)
    after = json.loads(rec.read_text(encoding="utf-8"))
    check("the picks and the name are still there after the sort is finished (before: gone)",
          "Finished a sort that was cut off earlier." in text and all(after.get(k) == before[k] for k in before if k not in ("photos", "source", "dropped_as")), (before, after))
    check("...the photo list is whole and the record says where it came from",
          after.get("photos") == sorted(orig) and after.get("source") == "drop" and after.get("folder") == kit.name and after.get("name") == "Park" and after.get("made"), after)

    # a record that can't be read is left exactly as it is
    base, h, env, drop, orig, kit, logp = cut_off_sort(work, "n31-damaged", copies=3, cut_after=1)
    rec = kit / ".kit" / "kit.json"
    rec.parent.mkdir(exist_ok=True)
    rec.write_text('{"name": "Park", "picks": {"reel": [1', encoding="utf-8")
    code, text = run("posts.py", "look", env=env)
    check("a record that can't be read is not written over (before: a fresh one), it is said, and the photos are in",
          rec.read_text(encoding="utf-8") == '{"name": "Park", "picks": {"reel": [1' and "record of the post kit" in text and len(shas(kit / "Photos")) == 3, text)

    # the ordinary day: a kit's first record, field for field
    base, h, env, drop, orig, kit, logp = cut_off_sort(work, "n31-plain", copies=3, cut_after=1)
    run("posts.py", "look", env=env)
    rec = json.loads((kit / ".kit" / "kit.json").read_text(encoding="utf-8"))
    check("a kit nobody had touched gets its first record as ever, and nothing else beside it",
          list(rec) == ["name", "date", "folder", "source", "dropped_as", "photos", "made"] and sorted(os.listdir(kit / ".kit")) == ["kit.json"], (rec, sorted(os.listdir(kit / ".kit"))))


# ---------------------------------------------------------------- T10: the one export folder, used for the next client

def t10_same_folder_other_photos(work):
    print("\nT10. The same export folder with other photos in it is never poured into the first shoot's post kit")
    base, home, env = world(work, "t10")
    h = content_home(base, env)
    exp = base / "Final Exports"
    for i in (1, 2, 3):
        photo(exp / f"Export-{i}.jpg", n=i, when=f"2026:11:01 10:0{i}:00")
    code, text = run("new_shoot.py", "make", exp, env=env)
    kits = kits_in(h)
    kit = h / "Your Content" / kits[0]
    one, logp = shas(kit / "Photos"), h / ".studio" / "new-shoots.json"

    log0 = json.loads(logp.read_text(encoding="utf-8"))["runs"][0]["moves"]
    code, text = run("new_shoot.py", "make", exp, env=env)
    check("the same, unchanged folder again: back to its shoot, nothing copied, nothing asked",
          code == 0 and kits_in(h) == kits and shas(kit / "Photos") == one and "going back to it" in text
          and json.loads(logp.read_text(encoding="utf-8"))["runs"][0]["moves"] == log0, text)
    (exp / "Export-3.jpg").rename(base / "aside.jpg")
    code, text = run("new_shoot.py", "make", exp, env=env)
    check("...and with a photo fewer in it, the same", code == 0 and kits_in(h) == kits and shas(kit / "Photos") == one, text)

    # the folder is emptied and the next client's photos land in it, under the same names
    for p in list(exp.iterdir()):
        p.unlink()
    for i in (1, 2, 3, 4):
        photo(exp / f"Export-{i}.jpg", n=20 + i, when=f"2026:12:05 15:0{i}:00")
    two, rec, logb = shas(exp), rb(kit / ".kit" / "kit.json"), rb(logp)
    code, text = run("new_shoot.py", "make", exp, env=env)
    check("the next client's photos under the same names: stopped, exit 1 (before: 'Post kit: ...', exit 0)", code == 1 and "STOP: That folder made" in text, text)
    check("...it says what changed and gives the two ways on", "3 photos are different now and 1 photo is new" in text and "--add" in text and "--name" in text, text)
    check("...and nothing at all was written (before: the fourth photo went into the first client's kit)",
          shas(kit / "Photos") == one and kits_in(h) == kits and rb(kit / ".kit" / "kit.json") == rec and rb(logp) == logb)
    code, text = run("new_shoot.py", "make", exp, "--job", env=env)
    job = json.loads((home / "new-shoot-job.json").read_text(encoding="utf-8"))
    check("the page's job stops the same way, in words with no command and no path in them",
          code == 1 and job.get("state") == "stopped" and "tell the Assistant" in job["words"] and "--" not in job["words"] and str(base) not in job["words"], job)

    code, text = run("new_shoot.py", "make", exp, "--name", "Jones", env=env)
    jones = [k for k in kits_in(h) if k not in kits]
    check("a different shoot, by its own name: a post kit of its own with that client's four photos",
          code == 0 and len(jones) == 1 and jones[0].startswith("Jones") and shas(h / "Your Content" / jones[0] / "Photos") == two and shas(kit / "Photos") == one, (text, jones))
    code, text = run("new_shoot.py", "make", exp, env=env)
    check("...and the folder picked again goes back to THAT shoot", code == 0 and f"Post kit: {jones[0]}." in text and len(kits_in(h)) == 2, text)

    # new edits of the same shoot: beside the earlier ones, which stay
    again = photo(exp / "Export-2.jpg", n=60, when="2026:12:05 15:02:00")
    photo(exp / "Export-5.jpg", n=61, when="2026:12:05 15:05:00")
    code, text = run("new_shoot.py", "make", exp, "--add", env=env)
    k2 = h / "Your Content" / jones[0]
    got = shas(k2 / "Photos")
    check("new edits of the same shoot (--add): the new photo comes in, the edited one comes in under a free name, the earlier one stays",
          code == 0 and got.get("Export-2.jpg") == two["Export-2.jpg"] and got.get("Export-2 (2).jpg") == shas(exp)["Export-2.jpg"]
          and "Export-5.jpg" in got and len(got) == 6 and len(kits_in(h)) == 2, (text, sorted(got)))
    code, text = run("new_shoot.py", "make", exp, env=env)
    check("...and picked again after that, unchanged: nothing asked, nothing copied", code == 0 and shas(k2 / "Photos") == got, text)


# ---------------------------------------------------------------- T46: a numbered list that can't be read

def t46_photo_numbers_never_start_again(work):
    print("\nT46. A post kit's photos are never numbered again from 1 because its list can't be read")
    base, home, env = world(work, "t46")
    h = content_home(base, env)
    kit = hand_kit(h, n=5)
    sj, prev = kit / ".kit" / "sheet.json", kit / ".kit" / "sheet.prev.json"

    def numbers():
        return {x["n"]: Path(x["file"]).name for x in json.loads(sj.read_text(encoding="utf-8"))["photos"]}
    was = numbers()
    list0 = rb(sj)
    photo(kit / "Photos" / "A-later.jpg", n=30, when="2026:11:01 11:00:00")      # first by name, so numbering from 1 would move every other
    code, text = run("kit.py", "sheet", kit.name, env=env)
    good = numbers()
    check("a list that reads: a new photo takes the next number, every other keeps its own (as ever)", code == 0 and good == {**was, 6: "A-later.jpg"}, good)
    check("...and the list from before is kept beside it, whole", rb(prev) == list0)
    whole = rb(sj)
    for what, spoil in (("cut to nothing", b""), ("cut short", whole[:len(whole) // 2]), ("a record with no photos in it", b'{"photos": 3}')):
        sj.write_bytes(spoil)
        code, text = run("kit.py", "sheet", kit.name, env=env)
        check(f"a list that is {what}: stops, exit 2, nothing renumbered, the file as it was (before: numbered again from 1)",
              code == 2 and "can't be read right now. Nothing was renumbered." in text and rb(sj) == spoil and rb(prev) == list0, (code, text))
    check("...and the list from before is offered", "--from-before" in text and "(5 photos)" in text, text)
    if not WINDOWS and os.geteuid() != 0:
        sj.write_bytes(whole)
        os.chmod(sj, 0)
        code, text = run("kit.py", "sheet", kit.name, env=env)
        way = run("kit.py", "sheet", kit.name, "--from-before", env=env)
        os.chmod(sj, 0o644)
        check("a list that will not open: stops too, and the list from before (one save old) is not used even when asked",
              code == 2 and "Try again in a moment" in text and way[0] == 2 and rb(sj) == whole, (text, way))
    sj.write_bytes(b"")
    code, text = run("kit.py", "sheet", kit.name, "--number-again", env=env)
    check("numbering again from 1 is refused while there is a list from before", code == 2 and rb(sj) == b"", text)
    code, text = run("kit.py", "sheet", kit.name, "--from-before", env=env)
    check("--from-before: the photos have the numbers they had", code == 0 and numbers() == good, (text, sj.read_bytes()[:200]))
    check("...and the damaged list is kept under a name of its own", any(n.startswith("sheet.damaged-") for n in os.listdir(kit / ".kit")), sorted(os.listdir(kit / ".kit")))
    code, text = run("kit.py", "sheet", kit.name, "--number-again", env=env)
    check("with a list that reads, neither way on does anything", code == 2 and numbers() == good, text)
    sj.unlink()
    code, text = run("kit.py", "sheet", kit.name, env=env)
    check("a list that is gone with the one from before still there: the numbers are kept (before: from 1)", code == 0 and numbers() == good, numbers())

    # no list from before: the only way on is said, and taken only when asked for
    kit = hand_kit(h, folder="2026-11-02 Fake park", n=3, name="Fake park")
    sj, prev = kit / ".kit" / "sheet.json", kit / ".kit" / "sheet.prev.json"
    sj.write_bytes(b"{")
    code, text = run("kit.py", "sheet", kit.name, env=env)
    check("damaged with none from before: stops and says what numbering again would mean", code == 2 and "--number-again" in text and "could then show other photos" in text and rb(sj) == b"{", text)
    code, text = run("kit.py", "sheet", kit.name, "--number-again", env=env)
    check("...and only then does it number from 1", code == 0 and sorted(numbers()) == [1, 2, 3], text)
    kit = hand_kit(h, folder="2026-11-03 Fake first", n=3, name="Fake first")
    sj = kit / ".kit" / "sheet.json"
    sj.unlink()
    code, text = run("kit.py", "sheet", kit.name, env=env)
    check("a first list numbers from 1, with nothing beside it (as ever)", code == 0 and sorted(numbers()) == [1, 2, 3] and not (kit / ".kit" / "sheet.prev.json").exists(), text)

    # the older reels' numbers
    kit = hand_kit(h, folder="2026-11-04 Fake lake", n=4, name="Fake lake")
    sj = kit / ".kit" / "sheet.json"
    ask = """
import bring_older as B
kit = Path(sys.argv[1])
n = B.Numbers(kit / "no-older", kit.name, kit, None)
n.old_name = {1: "P01.jpg"}
try:
    got = n.turn(1)
except B.Unproven as e:
    got = "unproven: " + str(e)
out({"predicted": n.predicted, "got": got})
"""
    code, text, got = py(ask, env, kit)
    check("bring_older reads a good list as ever", got == {"predicted": False, "got": ["P01.jpg", 1]}, text)
    sj.write_bytes(rb(sj)[:60])
    code, text, got = py(ask, env, kit)
    check("bring_older with a list cut short: no number is guessed and no new list is due (before: predicted from 1)",
          bool(got) and got["predicted"] is False and str(got["got"]).startswith("unproven: this shoot's own numbered list"), text)
    sj.unlink()
    code, text, got = py(ask, env, kit)
    check("...and with no list yet, the numbers a first list will give (as ever)", got == {"predicted": True, "got": ["P01.jpg", 1]}, text)


# ---------------------------------------------------------------- T47: a post kit cut off before its record

def t47_cut_off_make_posts(work):
    print("\nT47. A Make posts press cut off between the kit's folder and its record is finished by the next press")
    for name, leave, theirs in (("empty", (), False), ("empty-kit", (".kit",), False), ("scratch", (".kit", ".kit/kit.json.4242.tmp"), False),
                                ("theirs", ("notes.txt",), True), ("theirs-inside", (".kit", ".kit/sheet.json"), True), ("theirs-folder", ("Photos",), True)):
        base, home, env = world(work, "t47-" + name)
        h = content_home(base, env)
        rec = pretend_backup(base, shoots=(("s1", "Smith", 3),))
        photos = [{"file": f"Smith_12-01-26/IMG_1{k:03d}.CR3", "taken": f"2026-12-01T10:00:0{k}", "serial": "X1"} for k in (1, 2, 3)]
        (rec / "index.json").write_text(json.dumps({"photos": photos}), encoding="utf-8")
        exp = base / "folders" / "Pictures" / "Exports"
        for k in (1, 2, 3):
            photo(exp / f"IMG_1{k:03d}.jpg", n=k, when=f"2026:12:01 10:00:0{k}")
        run("edit_queue.py", "add", "--night", rec, "--shoot", "s1", "--due", "2026-12-20", env=env)
        half = h / "Your Content" / "Smith_12-01-26"
        half.mkdir()
        for x in leave:
            (half / x).write_text("{}", encoding="utf-8") if "." in Path(x).name[1:] else (half / x).mkdir()
        sid = json.loads((home / "queue.json").read_text(encoding="utf-8"))["shoots"][0]["id"]
        code, text = run("edit_queue.py", "posts", "--id", sid, "--json", env=env)
        line = [x for x in text.splitlines() if x.startswith("{")]
        got = json.loads(line[-1]) if line else {}
        kj = half / ".kit" / "kit.json"
        if theirs:
            check(f"a folder with something in it ({leave[-1]}): left alone, as ever", got.get("state") == "taken" and not kj.is_file()
                  and sorted(p.relative_to(half).as_posix() for p in half.rglob("*")) == sorted(leave), (text, got))
        else:
            check(f"a folder of ours cut off ({name}): the post kit is made in it (before: refused for good)",
                  got.get("state") == "made" and kj.is_file() and json.loads(kj.read_text(encoding="utf-8")).get("shoot_id") == "s1", (text, got))
            code, text = run("edit_queue.py", "posts", "--id", sid, "--json", env=env)
            check("...and pressed again it is there", '"state": "there"' in text, text)


# ---------------------------------------------------------------- T48: Your Content renamed by hand

def t48_your_content_renamed(work):
    print("\nT48. Your Content renamed by hand: the Assistant says so and never starts an empty one")
    line = "Your post kits folder, Your Content, isn't where it was inside The Assistant. If you renamed or moved it, put it back, or tell the Assistant where it is."

    def renamed(name, make):
        base, home, env = world(work, "t48-" + name)
        h = content_home(base, env)
        make(base, home, h, env)
        os.rename(h / "Your Content", h / "My Content")
        return base, home, h, env

    def shoot(base, home, h, env):
        photo(base / "Exports" / "Hannah" / "H1.jpg", n=1)
        run("new_shoot.py", "make", base / "Exports" / "Hannah", env=env)
    base, home, h, env = renamed("shoot", shoot)
    code, text = run("posts.py", "list", env=env)
    check("a post kit on record in this folder: posts.py stops in plain words (before: 'Nothing in Content yet.')", code == 2 and "STOP: " + line in text, text)
    code, text = run("new_shoot.py", "make", base / "Exports" / "Hannah", env=env)
    check("...a new shoot stops too (before: a second post kit of the same name)", code == 1 and line in text, text)
    check("...and no Your Content was made", not (h / "Your Content").exists() and len(list((h / "My Content").iterdir())) == 1, sorted(os.listdir(h)))
    os.rename(h / "My Content", h / "Your Content")
    code, text = run("posts.py", "list", env=env)
    check("put back: everything is as it was", code == 0 and "Hannah" in text, text)

    def drop(base, home, h, env):
        photo(h / "Drop a shoot here" / "Lake" / "L1.jpg", n=1)
        run("posts.py", "look", env=env)
        run("posts.py", "sort", "--one", "Lake", env=env)
    base, home, h, env = renamed("drop", drop)
    code, text = run("posts.py", "list", env=env)
    check("a kit on the drop box's log stops it too", code == 2 and line in text and not (h / "Your Content").exists(), text)

    def queued(folder):
        def make(base, home, h, env):
            (home / "posting.json").write_text(json.dumps({"pieces": [{"id": "x", "kit": str((folder or h) / "Your Content" / "Hannah")}]}), encoding="utf-8")
        return make
    base, home, h, env = renamed("queue", queued(None))
    code, text = run("posts.py", "list", env=env)
    check("a piece in the posting queue from this folder stops it too", code == 2 and line in text, text)
    base, home, h, env = renamed("elsewhere", queued(work / "another drive" / "The Assistant"))
    code, text = run("posts.py", "list", env=env)
    check("a piece from another Assistant folder says nothing about this one: made as ever", line not in text and (h / "Your Content").is_dir(), text)

    base, home, env = world(work, "t48-capitals")
    h = content_home(base, env)
    shoot(base, home, h, env)
    os.rename(h / "Your Content", h / "YOUR CONTENT")
    if (h / "Your Content").is_dir():            # a drive that takes the two for one, as nearly every one does
        code, text = run("posts.py", "list", env=env)
        check("renamed in capitals only, on a drive that takes that for the same name: carries on as ever", code == 0 and line not in text and "Hannah" in text, text)

    # the ordinary days
    base, home, h, env = renamed("first", lambda *a: None)
    code, text = run("posts.py", "list", env=env)
    check("a first-timer with no post kits on record: the folder is made as ever", line not in text and (h / "Your Content").is_dir(), text)
    base, home, env = world(work, "t48-old-name")
    h = content_home(base, env)
    shoot(base, home, h, env)
    os.rename(h / "Your Content", h / "Content")
    code, text = run("posts.py", "list", env=env)
    check("the old name \"Content\" is still renamed in place", code == 0 and "Hannah" in text and "Your Content" in os.listdir(h) and "Content" not in os.listdir(h), text)


# ---------------------------------------------------------------- N28: the drive writes down what it was handed

FLUSHES = """
import this_computer
flushed = []
this_computer.flush_drive = lambda p: flushed.append([str(p), WHEN()]) or True
"""


def n28_flushed_before_done(work):
    print("\nN28. Copies into a post kit: the drive is asked to write everything down before they are called done")
    base, home, env = world(work, "n28")
    h = content_home(base, env)
    exp = base / "Exports" / "Lake"
    for i in range(1, 4):
        photo(exp / f"L{i}.jpg", n=i)
    code, text, got = py("""
import posts, contextlib, io
h, exp = Path(sys.argv[1]), Path(sys.argv[2])
WHEN = lambda: sorted(p.name for p in (h / posts.DROP_NAME).rglob("*.jpg"))
""" + FLUSHES + """
with contextlib.redirect_stdout(io.StringIO()):
    r = posts.bring(h, exp)
out({"n": r[0], "flushed": flushed, "h": str(h)})
""", env, h, exp)
    check("posts.bring: one flush, after the last copy (before: none)", bool(got) and got["n"] == 3 and got["flushed"] == [[got["h"], ["L1.jpg", "L2.jpg", "L3.jpg"]]], text)
    run("posts.py", "look", env=env)
    code, text, got = py("""
import posts, contextlib, io
h = Path(sys.argv[1])
def WHEN():
    run = json.loads(posts.log_path(h).read_text(encoding="utf-8"))["runs"][-1]
    return [run["status"], len(list((h / posts.CONTENT_NAME).rglob("L*.jpg")))]
""" + FLUSHES + """
said = io.StringIO()
with contextlib.redirect_stdout(said):
    r = posts.do_sort(h, "one", [], "Lake", "leave", False)
out({"code": r, "flushed": flushed, "said": said.getvalue()})
""", env, h)
    check("posts.do_sort: one flush, with every copy made and before the log says done", bool(got) and got["code"] == 0 and [f[1] for f in got["flushed"]] == [["copying", 3]]
          and "Every copy was checked against the original." in got["said"], text)
    exp2 = base / "Exports" / "Hill"
    photo(exp2 / "H1.jpg", n=8)
    code, text, got = py("""
import new_shoot, contextlib, io
h, exp = Path(sys.argv[1]), Path(sys.argv[2])
WHEN = lambda: json.loads(new_shoot.log_path(h).read_text(encoding="utf-8"))["runs"][-1]["status"]
""" + FLUSHES + """
with contextlib.redirect_stdout(io.StringIO()):
    kit = new_shoot.make(exp)
out({"kit": kit.name, "flushed": flushed, "after": WHEN()})
""", env, h, exp2)
    check("new_shoot.make: one flush before the log says done", bool(got) and [f[1] for f in got["flushed"]] == ["copying"] and got["after"] == "done", text)


# ---------------------------------------------------------------- N30: a file of theirs, set aside with ours

CANVA = """
import this_computer, canva_kit, arrange
class R:
    returncode, stdout, stderr = 0, "200", ""
def fake_curl(cmd, cwd=None, **k):
    i = cmd.index("-o")
    (Path(cwd) / cmd[i + 1]).write_bytes(b"\\xff\\xd8 canva " + sys.argv[2].encode() + cmd[i + 2].encode())
    return R()
this_computer.run_curl = fake_curl
canva_kit.curl = lambda: "curl"
kit = arrange.kit_by_name(sys.argv[1])
into, start, n = sys.argv[3], int(sys.argv[4]), int(sys.argv[5])
sys.exit(canva_kit.fetch(kit, into, [f"https://export.invalid/{i}.jpg" for i in range(n)], "Slide {n}" if into == "Carousel" else "Story {n}", start))
"""


def tree_of(top):
    top = Path(top)
    return {p.relative_to(top).as_posix(): p.read_bytes() for p in sorted(top.rglob("*")) if p.is_file()}


def n30_theirs_set_aside(work):
    print("\nN30. A slide they changed, or a file of their own, set aside with the Assistant's earlier slides: said, listed, brought back")
    base, home, env = world(work, "n30")
    h = content_home(base, env)
    kit = hand_kit(h)
    car = kit / "Carousel"
    rec = lambda: json.loads((kit / ".kit" / "kit.json").read_text(encoding="utf-8"))  # noqa: E731

    def order(nums):
        run("kit.py", "picks", "Fake beach", "--carousel", nums, env=env)
        return run("kit.py", "build", "Fake beach", env=env)
    order("1,2,3")
    code, text = order("2,1,3")
    ordinary = [ln for ln in text.splitlines() if ln.strip()]
    check("the ordinary day: a new order says what it always said, and the record has no new line",
          code == 0 and ordinary == ["Carousel: 3 made. (2 earlier slides set aside in the kit's hidden folder, not deleted.)"] and "set_aside_theirs" not in rec(), text)
    slide = car / "Slide 01 (P02).jpg"
    theirs = slide.read_bytes() + b" THEIR RETOUCH"
    slide.write_bytes(theirs)
    code, text = order("3,1,2")
    row = (rec().get("set_aside_theirs") or [{}])[0]
    check("a retouched slide set aside is said by name, with the way back (before: nothing said so)",
          code == 0 and "1 of the files set aside was not the Assistant's own work" in text and '--bring-back "Slide 01 (P02).jpg"' in text, text)
    kept = kit / ".kit" / str(row.get("kept"))
    check("...it is on the kit's record, and the file is where it always went, byte for byte",
          row.get("name") == "Slide 01 (P02).jpg" and str(row.get("kept")).startswith("slides-older/") and rb(kept) == theirs, row)
    before = tree_of(kit)
    code, text = run("kit.py", "set-aside", "Fake beach", env=env)
    check("set-aside lists that one, counts ours apart, and changes nothing",
          code == 0 and '"Slide 01 (P02).jpg", from Carousel' in text and "of the Assistant's own earlier files" in text and tree_of(kit) == before, text)
    code, text = run("kit.py", "set-aside", "Fake beach", "--bring-back", "Slide 01 (P02).jpg", env=env)
    back = car / "Slide 01 (P02) yours.jpg"
    check("--bring-back puts it in the Carousel folder under a free name; nothing else there changed",
          code == 0 and rb(back) == theirs and {k: v for k, v in tree_of(car).items() if k != back.name} == {k[9:]: v for k, v in before.items() if k.startswith("Carousel/")}, text)
    after = tree_of(kit)
    code, text = run("kit.py", "set-aside", "Fake beach", "--bring-back", "Slide 01 (P02).jpg", env=env)
    check("run again: it is back already, nothing changes", code == 0 and "is back already" in text and tree_of(kit) == after, text)
    code, text = order("1,2,3")
    check("a new order leaves the one brought back where it is, and says nothing of it", code == 0 and rb(back) == theirs and "not the Assistant's own work" not in text, text)
    code, text = run("kit.py", "set-aside", "Fake beach", "--bring-back", "No such.jpg", env=env)
    check("a name that isn't there: said, exit 2", code == 2 and "Nothing was changed" in text, text)

    # cut off between the move and the record: the next run knows it by its bytes
    slide = car / "Slide 02 (P02).jpg"
    slide.write_bytes(slide.read_bytes() + b" AGAIN")
    want = slide.read_bytes()
    order("2,3,1")
    code, text = run("kit.py", "set-aside", "Fake beach", "--bring-back", "Slide 02 (P02).jpg", env=dict(env, ARRANGE_TEST_STOP="after-bring-back"))
    code2, text2 = run("kit.py", "set-aside", "Fake beach", "--bring-back", "Slide 02 (P02).jpg", env=env)
    mine = [k for k, v in tree_of(car).items() if v == want]
    check("cut off before it was written down: the next run says it is back, and there is one of it",
          code == 9 and code2 == 0 and "is back already" in text2 and mine == ["Slide 02 (P02) yours.jpg"], text + text2)

    # the page's own button (arrange.py): a line on the page, and the chat's own command says it too
    slide = car / "Slide 01 (P02).jpg"
    slide.write_bytes(slide.read_bytes() + b" ONCE MORE")
    code, text, got = py("""
import arrange, kit as kit_mod
k = arrange.kit_by_name("2026-11-01 Fake beach")
res = kit_mod.rebuild_carousel(k, [4, 5])
out({"line": arrange._job_line(res, 2), "again": arrange._job_line(kit_mod.rebuild_carousel(k, [5, 4]), 2)})
""", env)
    check("the page's line says a file of theirs was set aside; an ordinary one is word for word as ever", bool(got)
          and got["line"] == ["done", "Done. 2 slides are in your Carousel folder. One file you had changed or added yourself was set aside, not deleted. Tell the Assistant if you want it back."]
          and got["again"] == ["done", "Done. 2 slides are in your Carousel folder."], text)

    # a slide from before fingerprints were kept is never called theirs
    base, home, env = world(work, "n30-old")
    h = content_home(base, env)
    kit = hand_kit(h)
    car = kit / "Carousel"
    order("1,2")
    shutil.rmtree(kit / ".kit" / "slides-older")
    code, text = order("2,1")
    code2, text2 = run("kit.py", "set-aside", "Fake beach", env=env)
    check("slides with no fingerprint on file: not called theirs; the list says it can't tell",
          code == 0 and "not the Assistant's own work" not in text and "I can't tell whether they changed them" in text2, text + text2)

    # Canva
    base, home, env = world(work, "n30-canva")
    h = content_home(base, env)
    kit = hand_kit(h)
    car = kit / "Carousel"
    name = kit.name
    py(CANVA, env, name, "one", "Carousel", 1, 3)
    code, text, _ = py(CANVA, env, name, "two", "Carousel", 1, 3)
    check("the ordinary day: a fresh Canva export says what it always said", code == 0 and [x for x in text.splitlines() if x.strip()] == [
        "3 files from Canva in Carousel: Slide 01 (Canva).jpg, Slide 02 (Canva).jpg, Slide 03 (Canva).jpg",
        "The earlier Canva files from Carousel were set aside (not deleted) in the kit's hidden folder."] and "set_aside_theirs" not in rec(), text)
    (car / "Slide 02 (Canva) copy.jpg").write_bytes(b"their copy")
    (car / "Slide 03 (Canva).jpg").write_bytes(b"their retouch")
    code, text, _ = py(CANVA, env, name, "three", "Carousel", 1, 3)
    names = [x["name"] for x in rec().get("set_aside_theirs") or []]
    check("their own copy and a slide they saved over are both said and on the record; ours are not",
          code == 0 and names == ["Slide 02 (Canva) copy.jpg", "Slide 03 (Canva).jpg"] and "2 of the files set aside were" in text, text + str(names))
    for n in names:
        run("kit.py", "set-aside", "Fake beach", "--bring-back", n, env=env)
    code, text, _ = py(CANVA, env, name, "four", "Carousel", 1, 3)
    check("both come back under names the next export leaves alone", rb(car / "Slide 02 copy yours.jpg") == b"their copy" and rb(car / "Slide 03 yours.jpg") == b"their retouch"
          and "not the Assistant's own work" not in text, text + str(sorted(os.listdir(car))))
    r = rec()
    r["canva"].pop("sums", None)                 # a kit whose Canva slides came before fingerprints were kept
    (kit / ".kit" / "kit.json").write_text(json.dumps(r, indent=1), encoding="utf-8")
    code, text, _ = py(CANVA, env, name, "five", "Carousel", 1, 3)
    check("an older kit's Canva slides are not called theirs", code == 0 and "not the Assistant's own work" not in text, text)
    py(CANVA, env, name, "s1", "Stories", 1, 1)
    py(CANVA, env, name, "s2", "Stories", 2, 1)
    (kit / "Stories" / "Story 02 (Canva).jpg").write_bytes(b"their story")
    code, text, _ = py(CANVA, env, name, "s3", "Stories", 2, 1)
    check("one story fetched again: only that one, and it is theirs", "1 of the files set aside was" in text and rec()["set_aside_theirs"][-1]["from"] == "Stories", text)
    run("kit.py", "set-aside", "Fake beach", "--bring-back", "Story 02 (Canva).jpg", env=env)
    check("...and it comes back into Stories", rb(kit / "Stories" / "Story 02 yours.jpg") == b"their story", sorted(os.listdir(kit / "Stories")))


# ---------------------------------------------------------------- N32: a bring that was killed

KILL_BRING = """
import posts
real, n = posts.copy_checked, [0]
def cut(src, dst, aside=None):
    n[0] += 1
    if n[0] == int(sys.argv[3]):
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.with_name(dst.name + ".studio-partial").write_bytes(b"half a photo")
        os._exit(9)
    return real(src, dst, aside)
posts.copy_checked = cut
posts.bring(Path(sys.argv[1]), sys.argv[2])
"""


def n32_killed_bring_carries_on(work):
    print("\nN32. A folder being copied into the drop box, killed part way: the next try carries on in the same folder")
    base, home, env = world(work, "n32")
    h = content_home(base, env)
    drop, listing = h / "Drop a shoot here", h / ".studio" / "drop" / "bring-stopped.json"
    exp = base / "Exports" / "Beach finals"
    for i in range(1, 7):
        photo(exp / f"B{i}.jpg", n=i, when=f"2026:11:03 08:0{i}:00")
    was = shas(exp)
    code, text, _ = py(KILL_BRING, env, h, exp, 4)
    check("(the bring was killed in the middle of its fourth copy)", code == 9 and len(list((drop / "Beach finals").iterdir())) == 4, text)
    code, text = run("posts.py", "bring", exp, env=env)
    check("the next bring finishes the same folder, nothing twice, no half file left (before: a second folder, 'Beach finals 2')",
          code == 0 and sorted(os.listdir(drop)) == ["Beach finals"] and shas(drop / "Beach finals") == was, text + str(sorted(os.listdir(drop))))
    check("...and says what a bring always says", text.startswith('Copied 6 finished photos from "Beach finals" into the drop box, every one checked. Your originals weren\'t moved.'), text)
    check("...with nothing left on the list of unfinished ones", json.loads(rb(listing) or b'{"brings": 1}')["brings"] == [], rb(listing))
    code, text = run("posts.py", "bring", exp, env=env)
    check("a bring that ran through, done again: a second folder, as ever", code == 0 and shas(drop / "Beach finals 2") == was, text)
    check("the originals were only read", shas(exp) == was)

    # killed, then another program is bringing at this moment: it never copies into that one's folder
    lake = base / "Exports" / "Lake"
    for i in range(1, 4):
        photo(lake / f"L{i}.jpg", n=20 + i)
    code, text, got = py("""
import posts, record_file, contextlib, io, threading
h, exp = Path(sys.argv[1]), sys.argv[2]
real, inside, go = posts.copy_checked, threading.Event(), threading.Event()
def slow(src, dst, aside=None):
    if threading.current_thread().name == "first" and src.name == "L2.jpg":
        inside.set(); go.wait(30)
    return real(src, dst, aside)
posts.copy_checked = slow
got = {}
def one(k):
    got[k] = posts.bring(h, exp)
with contextlib.redirect_stdout(io.StringIO()):
    a = threading.Thread(target=one, args=("a",), name="first"); a.start()
    inside.wait(30)
    one("b")
    go.set(); a.join(60)
out({k: [v[0], v[2].name] for k, v in got.items()})
""", env, h, lake)
    check("two brings of one folder at the same moment: each in a folder of its own, both whole", got == {"a": [3, "Lake"], "b": [3, "Lake 2"]}
          and shas(drop / "Lake") == shas(lake) == shas(drop / "Lake 2"), text)

    # a list that can't be read is never the end of a bring, and is never lost
    listing.write_bytes(b'{"brings": [{"fro')
    for p in (listing.with_name("bring-stopped.prev.json"),):
        if p.exists():
            p.unlink()
    hill = base / "Exports" / "Hill"
    photo(hill / "H1.jpg", n=31)
    code, text = run("posts.py", "bring", hill, env=env)
    aside = [p for p in listing.parent.glob("bring-stopped.damaged-*")]
    check("a damaged list: said, the folder is copied in, the damaged bytes are kept", code == 0 and "can't be read, so this folder starts afresh" in text
          and shas(drop / "Hill") == shas(hill) and any(rb(p) == b'{"brings": [{"fro' for p in aside), text)


# ---------------------------------------------------------------- N43: one backup, its path typed in other capitals

def n43_one_backup_two_spellings(work):
    print("\nN43. A backup's place typed with other capitals is the same backup")
    base, home, env = world(work, "n43")
    rec = pretend_backup(base)
    typed = Path(str(rec).replace("/drive/", "/DRIVE/")) if not WINDOWS else rec
    rows = lambda: json.loads((home / "queue.json").read_text(encoding="utf-8"))["shoots"]  # noqa: E731
    if not typed.exists():
        skip("the rest of N43", "this disk tells capitals apart")
        return
    run("edit_queue.py", "register", "--night", rec, env=env)
    first = rb(home / "queue.json")
    code, text = run("edit_queue.py", "register", "--night", typed, env=env)
    check("registered again under the other spelling: no second set of rows (before: 4 rows)", code == 0 and [x["shoot"] for x in rows()] == ["s1", "s2"]
          and rb(home / "queue.json") == first, text)
    code, text = run("edit_queue.py", "add", "--night", typed, "--shoot", "s1", "--due", "2026-12-30", env=env)
    check("a due date given under the other spelling goes to the row there is", code == 0 and len(rows()) == 2 and any(x["due"] == "2026-12-30" and x["shoot"] == "s1" for x in rows()), text)

    base, home, env = world(work, "n43-typed-first")
    rec = pretend_backup(base)
    typed = Path(str(rec).replace("/drive/", "/DRIVE/"))
    run("edit_queue.py", "register", "--night", typed, env=env)
    check("typed that way the first time: the list keeps the drive's own spelling, so a rename finds it",
          [x["studio"] for x in rows()] == [str(rec)] * 2 and all("/drive/" in Path(x["folder"]).as_posix() for x in rows()), rows())
    q = json.loads(rb(home / "queue.json"))                 # an older list that already holds both spellings
    q["shoots"].append(dict(q["shoots"][0], id="twin", studio=str(typed)))
    (home / "queue.json").write_text(json.dumps(q, indent=1), encoding="utf-8")
    shoots = json.loads(rb(rec / "shoots.json"))
    shoots["shoots"][0]["name"] = "Hannah"
    (rec / "shoots.json").write_text(json.dumps(shoots), encoding="utf-8")
    run("edit_queue.py", "register", "--night", rec, env=env)
    check("a list that already holds both: nothing is merged or taken away, and a new name goes to both rows",
          [(x["id"] == "twin", x["name"]) for x in rows() if x["shoot"] == "s1"] == [(False, "Hannah"), (True, "Hannah")] and len(rows()) == 3, rows())
    code, text, got = py("""
import edit_queue as e
a, b = Path(sys.argv[1]) / "One", Path(sys.argv[1]) / "Two"
a.mkdir(); b.mkdir()
out([e.same_backup(a, b), e.same_backup(a, str(a) + "x"), e.same_backup("", a), e.same_backup(None, None), str(e.as_spelled(a)) == str(a), str(e.as_spelled(a / "not there")) == str(a / "not there")])
""", env, base)
    check("two folders stay two, and a path spelled right comes back as it was", got == [False, False, False, False, True, True], text)


# ---------------------------------------------------------------- N44: a look changes nothing

def n44_look_only_looks(work):
    print("\nN44. bring_older.py look and bring_older_designs.py look change nothing at all")
    naming = {"folder_pattern": "{date} {shoot}", "date_format": "%Y-%m-%d", "file_names": "shoot"}
    for called in ("Your content", "Content"):
        base, home, env = world(work, "n44-" + called.replace(" ", "-"))
        h = base / "The Assistant"
        (home / "studio.json").write_text(json.dumps({"posts": {"home": str(h)}, "drives": {"session": str(base)}, "naming": naming}, indent=1), encoding="utf-8")
        kit = h / called / "2026-09-23 Hannah"
        (kit / ".kit").mkdir(parents=True)
        photo(kit / "Photos" / "A1.jpg", n=1)
        (kit / ".kit" / "kit.json").write_text('{"name": "Hannah"}', encoding="utf-8")
        (h / ".studio" / "reel-pages").mkdir(parents=True)
        (h / ".studio" / "reel-pages" / "2026-09-23 Hannah.json").write_text(json.dumps({"saved": {"picks": []}}), encoding="utf-8")
        before = (tree_of(base), sorted(os.listdir(h)))
        for script in ("bring_older.py", "bring_older_designs.py"):
            code, text = run(script, "look", env=env)
            now = (tree_of(base), sorted(os.listdir(h)))
            check(f"{script} look, the folder still called \"{called}\": not one file or name changed" + (" (before: the folder was renamed and the settings rewritten)" if script == "bring_older.py" else ""),
                  code == 0 and now == before, text + str(now[1]) + str(sorted(set(now[0]) ^ set(before[0])))[:600])
            if script == "bring_older.py":
                check("...and it still finds the shoot's post kit there", "Hannah" in text and "no post kit" not in text.lower(), text)
        code, text, got = py("""
import posts
h = posts.home(look=True)
a = sorted(os.listdir(h))
posts.home()
out([a, sorted(os.listdir(h))])
""", env)
        check("posts.home(look=True) renames nothing; posts.home() still does, once", bool(got) and got == [[".studio", called], [".studio", "Your Content"]], text)
        code, text = run("bring_older.py", "bring", env=env)
        check("bring still works on it as ever", code == 0 and "Your Content" in os.listdir(h), text)


# ---------------------------------------------------------------- the halves of other lanes' fixes that live here

def plug(base, *drives):
    """These folders are the pretend drives that are plugged in now: (folder, its own ID)."""
    rows = [{"path": str(p), "name": Path(p).name, "id": i, "total": 1 << 40, "free": 1 << 39} for p, i in drives]
    (base / "drives.json").write_text(json.dumps(rows), encoding="utf-8")


def queue_rows(home):
    try:
        return json.loads(rb(home / "queue.json"))["shoots"]
    except (ValueError, KeyError):
        return []


def exports(base, name="Hannah", n=2):
    for i in range(1, n + 1):
        photo(base / "Exports" / name / f"{name[0]}{i}.jpg", n=i)
    return base / "Exports" / name


def assistant_folders(base):
    return sorted(p.relative_to(base).as_posix() for p in base.rglob("The Assistant") if p.is_dir())


def d4_never_on_a_card(work):
    print("\nD4. The Assistant folder is never made on a memory card")
    base, home, env = world(work, "d4")
    card, disk = base / "EOS_DIGITAL", base / "Big Kahuna"
    (card / "DCIM" / "100CANON").mkdir(parents=True)
    (disk / "old card" / "DCIM").mkdir(parents=True)
    plug(base, (card, "CARD-1"), (disk, "DISK-1"))
    code, text = run("posts.py", "setup", "--where", card, env=env)
    check("posts.py setup on a card: refused in plain words, nothing made (before: three folders on the card)",
          code == 1 and "EOS_DIGITAL has a camera folder (DCIM) at its top" in text and "say so" in text and os.listdir(card) == ["DCIM"], text + str(os.listdir(card)))
    code, text = run("posts.py", "setup", "--home", card / "The Assistant", env=env)
    check("...by its exact place too", code == 1 and os.listdir(card) == ["DCIM"], text)
    (home / "studio.json").write_text(json.dumps({"drives": {"session": str(card), "session_id": "ANOTHER"}}), encoding="utf-8")
    code, text = run("new_shoot.py", "make", exports(base), env=env)
    check("a card sitting where the photo drive was: no Assistant folder on it", code == 1 and "treating it as a memory card" in text and os.listdir(card) == ["DCIM"], text)
    # their own photo drive with a card's folder dragged onto it (T5): the line says the way on, and it works
    code, text = run("posts.py", "setup", "--where", card, env=env)
    check("...and the line names the one command for when they say it is their own drive", f'studio_file.py set --mine "{card}"' in text, text)
    run("studio_file.py", "set", "--mine", card, env=env)
    code, text = run("posts.py", "setup", "--where", card, env=env)
    check("...after which the same setup makes the folder there (before: refused for good, with no way out said)",
          code == 0 and (card / "The Assistant" / "Your Content").is_dir(), text)
    (home / "studio.json").unlink()
    (home / "studio.prev.json").unlink(missing_ok=True)
    code, text = run("posts.py", "setup", "--where", disk / "old card", env=env)
    check("a folder on their own drive with a camera folder in it is no card: made as ever", code == 0 and (disk / "old card" / "The Assistant" / "Your Content").is_dir(), text)


def d13_only_in_icloud(work):
    print("\nD13. A photo that is only in iCloud is said, never passed over")
    base, home, env = world(work, "d13")
    h = content_home(base, env)
    drop = h / "Drop a shoot here"
    (drop / "Lake").mkdir()
    (drop / "Lake" / ".L9.jpg.icloud").write_bytes(b"bplist00")
    code, text = run("posts.py", "look", env=env)
    check("a drop box holding only such a photo is not \"empty\"", code == 2 and "1 photo is only in iCloud, not on this computer" in text and "is empty" not in text, text)
    photo(drop / "Lake" / "L1.jpg", n=1)
    code, text = run("posts.py", "look", env=env)
    check("the look counts it beside the photos that are there", code == 0 and "1 photo is only in iCloud" in text, text)
    code, text = run("posts.py", "sort", "--one", "Lake", env=env)
    check("after the sort it is named as still only there, and nothing says clear it (before: \"clear it out whenever you like\")",
          code == 0 and "1 photo that is only in iCloud" in text and "clear it out" not in text, text)
    src = exports(base, "Hill")
    (src / ".H3.jpg.icloud").write_bytes(b"x")
    (src / ".H4.jpg.icloud").write_bytes(b"x")
    (src / ".H1.jpg.icloud").write_bytes(b"x")          # its photo is there: nothing is missing
    code, text = run("posts.py", "bring", src, env=env)
    check("bringing a folder in says two were left behind", code == 0 and "Copied 2 finished photos" in text and "2 iCloud-only photos" in text, text)
    code, text = run("new_shoot.py", "make", src, env=env)
    check("+ A new shoot says so in the chat", code == 0 and "2 photos in that folder are only in iCloud" in text, text)
    only = base / "Exports" / "Cloudy"
    only.mkdir()
    (only / ".C1.jpg.icloud").write_bytes(b"x")
    code, text = run("new_shoot.py", "make", only, env=env)
    check("...and a folder of nothing else says why nothing was copied", code == 1 and "only in iCloud, not on this computer" in text, text)
    # a file the Mac only marks as kept in iCloud is copied like any other; named only when reading it fails
    flagged = exports(base, "Flag")
    cloud = base / "cloud.json"
    cloud.write_text(json.dumps({"cloud": [str(flagged / "F1.jpg")]}), encoding="utf-8")
    code, text = run("posts.py", "bring", flagged, env=dict(env, STUDIO_CLOUD_FOR_TESTS=str(cloud)))
    check("a photo only marked as kept in iCloud is read and copied as ever", code == 0 and "Copied 2 finished photos" in text and "iCloud" not in text, text)
    if not WINDOWS and os.geteuid() != 0:
        os.chmod(flagged / "F1.jpg", 0)
        shutil.rmtree(drop / "Flag")
        code, text = run("posts.py", "bring", flagged, env=dict(env, STUDIO_CLOUD_FOR_TESTS=str(cloud)))
        check("...and named as only in iCloud when it can't be read", code == 1 and "it is only in iCloud, and it couldn't be fetched" in text, text)
        code, text = run("posts.py", "bring", flagged, env=env)
        check("...while any other photo that can't be read keeps its own words", code == 1 and "iCloud" not in text and "wouldn't let me read" in text, text)
        os.chmod(flagged / "F1.jpg", 0o644)


def t2_t28_marks_stay_behind(work):
    print("\nT2, T28. A photo locked in the camera makes an ordinary copy, and a mark a drive refuses never stops one")
    base, home, env = world(work, "t2")
    src = photo(base / "from" / "IMG_1.jpg", n=1)
    os.utime(src, (1_700_000_000, 1_700_000_000))
    if not hasattr(os, "chflags"):
        skip("the locked photo", "this computer has no such lock (its own way is unproven)")
    else:
        os.chflags(src, 0x2)
        try:
            code, text, got = py("""
import posts, this_computer as t
src, dst = Path(sys.argv[1]), Path(sys.argv[2])
h = posts.copy_checked(src, dst)
out([bool(h), t.locked_mark(dst), t.locked_mark(src), int(dst.stat().st_mtime), dst.read_bytes() == src.read_bytes(), sorted(p.name for p in dst.parent.iterdir())])
""", env, src, base / "to" / "IMG_1.jpg")
            check("the copy is whole, dated the same and not locked; the original keeps its lock (before: a locked copy, or none)",
                  got == [True, False, True, 1_700_000_000, True, ["IMG_1.jpg"]], text)
        finally:
            os.chflags(src, 0)
            if (base / "to" / "IMG_1.jpg").exists():
                os.chflags(base / "to" / "IMG_1.jpg", 0)
        part = photo(base / "to2" / "IMG_1.jpg.studio-partial", n=5)
        os.chflags(part, 0x2)
        code, text, got = py("""
import posts
out([bool(posts.copy_checked(Path(sys.argv[1]), Path(sys.argv[2]))), sorted(p.name for p in Path(sys.argv[2]).parent.iterdir())])
""", env, src, base / "to2" / "IMG_1.jpg")
        if part.exists():
            os.chflags(part, 0)
        check("a locked half-made copy an earlier version left is taken away and the copy made (before: it failed for ever)", got == [True, ["IMG_1.jpg"]], text)
        theirs = photo(base / "to3" / "kept.jpg", n=6)
        os.link(theirs, base / "to3" / "IMG_1.jpg.studio-partial")
        os.chflags(theirs, 0x2)
        code, text, got = py("""
import posts, this_computer as t
kept = Path(sys.argv[2]).with_name("kept.jpg")
try:
    posts.copy_checked(Path(sys.argv[1]), Path(sys.argv[2])); said = None
except OSError as e:
    said = posts.could_not(e)
out([said, t.locked_mark(kept)])
""", env, src, base / "to3" / "IMG_1.jpg")
        os.chflags(theirs, 0)
        check("a locked leftover that is also a photo of theirs keeps its lock, and the stop says a file is locked", got == ["a file with that name there is locked, so it can't be changed", True], text)
    code, text, got = py("""
import posts, shutil, errno
def no(*a, **k):
    raise OSError(errno.EINVAL, "Invalid argument")
shutil.copystat = no
if hasattr(os, "chflags"):
    os.chflags = no
out(bool(posts.copy_checked(Path(sys.argv[1]), Path(sys.argv[2]))))
""", env, src, base / "to4" / "IMG_1.jpg")
    check("a drive that refuses the marks: the copy is made all the same (before: it stopped there)", got is True, text)


def t6_drive_under_another_name(work):
    print("\nT6. The photo drive comes back under another name: the editing queue finds its backups")
    base, home, env = world(work, "t6")
    rec = pretend_backup(base)
    disk = base / "drive"
    plug(base, (disk, "DISK-1"))
    run("studio_file.py", "set", "--drive", disk, env=env)
    run("edit_queue.py", "register", "--night", rec, env=env)
    run("edit_queue.py", "add", "--night", rec, "--shoot", "s1", "--due", "2026-12-30", env=env)
    rows = queue_rows(home)
    check("each row keeps which drive its backup is on", len(rows) == 2 and all((x.get("drive") or {}).get("id") == "DISK-1" and x["drive"]["rel"] == ".studio/night1" for x in rows), rows)
    again = base / "drive 1"
    os.rename(disk, again)
    plug(base, (again, "DISK-1"))
    ask = """
import edit_queue as e
s = next(x for x in e.load()["shoots"] if x["shoot"] == "s1")
f = e.folder_of(s)
out([str(f), e.open_folder(s)[1]])
"""
    code, text, got = py(ask, env)
    check("Open this folder goes to the shoot where it is today (before: \"Plug in ...\")", bool(got) and got[0] == str(again / "Smith_12-01-26"), text)
    # (a PC finds the saved drive by its letter, and this pretend one is a folder on C:, so there the scan is told the place)
    code, text = run("edit_queue.py", "scan", *(["--place", again] if WINDOWS else []), env=env)
    rows = queue_rows(home)
    check("a scan adds nothing twice, and the date stays (before: every shoot a second time)", code == 0 and [x["shoot"] for x in rows if x["due"]] == ["s1"] and len(rows) == 2, text + str(rows))
    check("...and the rows are written as the drive is called today", all(x["studio"] == str(again / ".studio" / "night1") and Path(x["folder"]).is_dir() for x in rows), rows)
    # another drive with the old name, holding another backup at the very same place: never taken for this one
    os.rename(again, base / "put by")
    pretend_backup(base, shoots=(("s1", "Garcia", 4), ("s2", "Lopez", 1)))
    os.rename(base / "put by", again)
    q = json.loads(rb(home / "queue.json"))
    for x in q["shoots"]:
        x["studio"], x["folder"] = x["studio"].replace(str(again), str(disk)), x["folder"].replace(str(again), str(disk))
    (home / "queue.json").write_text(json.dumps(q), encoding="utf-8")
    plug(base, (disk, "DISK-2"))
    code, text, got = py("""
import edit_queue as e
s = next(x for x in e.load()["shoots"] if x["shoot"] == "s1")
out([e.open_folder(s), e.make_posts(s)["state"], e.folder_of(s)])
""", env)
    check("a different drive under the old name: \"Plug in drive 1\" (what it was last called), and its photos are not opened for these", got == [[False, "Plug in drive 1 to open this one."], "unplugged", None], text)
    run("edit_queue.py", "register", "--night", disk / ".studio" / "night1", env=env)
    rows = queue_rows(home)
    check("...and that other backup's shoots come in as their own rows", sorted(x["name"] for x in rows) == ["Garcia", "Jones", "Lopez", "Smith"], rows)
    # a new drive under the old name with everything copied across (or the same one erased and filled again): another
    # ID, this very backup at this very place. That is where the shoots are now.
    shutil.rmtree(disk)
    shutil.copytree(again, disk)
    (home / "queue.json").write_text(json.dumps(q), encoding="utf-8")
    code, text, got = py(ask, env)
    check("the drive replaced and everything copied over: Open this folder opens (before: \"Plug in ...\" for a drive that is plugged in)",
          bool(got) and got == [str(disk / "Smith_12-01-26"), "Opened Smith_12-01-26 in Finder."] or (bool(got) and WINDOWS), text)
    code, text = run("edit_queue.py", "scan", env=env)
    rows = queue_rows(home)
    check("...a scan adds nothing twice, the due date stays, and the rows learn the new drive (before: every shoot a second time)",
          len(rows) == 2 and [x["due"] for x in rows if x["shoot"] == "s1"] == ["2026-12-30"] and all(x["drive"]["id"] == "DISK-2" for x in rows), text + str(rows))
    # an older row with no note learns it; a place with no drive keeps the row as ever
    for x in q["shoots"]:
        x.pop("drive", None)
    (home / "queue.json").write_text(json.dumps(q), encoding="utf-8")
    run("edit_queue.py", "register", "--night", disk / ".studio" / "night1", env=env)
    check("an older row learns its drive the next time its backup is registered", all(x["drive"]["id"] == "DISK-2" for x in queue_rows(home)) and len(queue_rows(home)) == 2, queue_rows(home))
    base, home, env = world(work, "t6-own-disk")
    run("edit_queue.py", "register", "--night", pretend_backup(base), env=env)
    check("on the computer's own disk a row is what it always was", len(queue_rows(home)) == 2 and all("drive" not in x for x in queue_rows(home)), queue_rows(home))


def t16_no_second_assistant_folder(work):
    print("\nT16. The Assistant's settings are gone and its folder is on a drive: no second one is made")
    base, home, env = world(work, "t16")
    env = dict(env, PHOTO_WORDS_PRETEND="")      # no search words in the background: a PC can't clear the settings while that job has its log open
    disk = base / "G PAPA"
    disk.mkdir()
    plug(base, (disk, "DISK-1"))
    h = content_home(disk, env)
    hand_kit(h)
    for f in home.iterdir():
        f.unlink() if f.is_file() else shutil.rmtree(f)
    had = assistant_folders(base)
    src = exports(base)
    code, text = run("new_shoot.py", "make", src, env=env)
    check("new_shoot.py make from the chat: stops, says what is there, and gives both ways on (before: a second folder in Pictures)",
          code == 1 and "an Assistant folder with 1 post kit on G PAPA" in text and f'adopt --home "{h}"' in text and assistant_folders(base) == had, text + str(assistant_folders(base)))
    code, text = run("new_shoot.py", "make", src, "--job", env=env)
    job = json.loads(rb(home / "new-shoot-job.json") or b"{}")
    check("+ A new shoot on the page: its line sends them to the chat, with no path", code == 1 and job.get("state") == "stopped" and "Say hi to the Assistant" in job.get("words", "")
          and str(base) not in job.get("words", "") and assistant_folders(base) == had, job)
    code, text = run("posts.py", "setup", "--where", "Pictures", env=env)
    check("posts.py setup stops the same way", code == 1 and "adopt --home" in text and assistant_folders(base) == had, text)
    code, text = run("studio_file.py", "adopt", "--home", h, env=env)
    code, text = run("new_shoot.py", "make", src, env=env)
    check("on their yes the one there is used", code == 0 and len(list((h / "Your Content").iterdir())) == 2 and assistant_folders(base) == had, text)
    for f in home.iterdir():
        f.unlink() if f.is_file() else shutil.rmtree(f)
    code, text = run("posts.py", "setup", "--home", h, env=env)
    check("naming that very folder is no second one: used as it is", code == 0 and assistant_folders(base) == had, text)
    for f in home.iterdir():
        f.unlink() if f.is_file() else shutil.rmtree(f)
    code, text = run("posts.py", "setup", "--where", "Pictures", "--another", env=env)
    check("and a new one is made when they say so", code == 0 and len(assistant_folders(base)) == 2, text)
    base, home, env = world(work, "t16-first")
    (base / "Empty").mkdir()
    plug(base, (base / "Empty", "DISK-9"))
    code, text = run("new_shoot.py", "make", exports(base), env=env)
    check("a first-timer with an empty drive plugged in: made as ever, nothing asked", code == 0 and assistant_folders(base) == ["folders/Pictures/The Assistant"], text)
    # a scan can be pointed at the place that was taken up again
    base, home, env = world(work, "t16-scan")
    pretend_backup(base)
    run("edit_queue.py", "scan", env=env)
    before = len(queue_rows(home))
    code, text = run("edit_queue.py", "scan", "--place", base / "drive", env=env)
    check("edit_queue.py scan --place finds the backups put away there", before == 0 and code == 0 and len(queue_rows(home)) == 2, text)


def t20_settings_that_cant_be_read(work):
    print("\nT20. Settings that can't be read are never taken for a first-timer's")
    line = "I can't read your settings right now, so I haven't changed anything."
    base, home, env = world(work, "t20")
    h = content_home(base, env)
    hand_kit(h)
    rec = pretend_backup(base)
    run("edit_queue.py", "register", "--night", rec, env=env)
    src = exports(base)
    (home / "studio.prev.json").unlink(missing_ok=True)
    (home / "studio.json").write_text('{"posts": {"ho', encoding="utf-8")
    was = rb(home / "studio.json")
    said = {}
    for name, args in (("new_shoot.py", ("make", src)), ("posts.py", ("list",)), ("posts.py ", ("setup", "--where", "Pictures")), ("posts.py  ", ("show",)),
                       ("find_exports.py", ("--night", rec, "--shoot", "s1", "--remember", src)), ("edit_queue.py", ("scan",)), ("edit_queue.py ", ("posts", "Smith")),
                       ("kit.py", ("voice", "--audience", "clients")), ("canva_kit.py", ("templates", "--carousel", "X"))):
        code, text = run(name.strip(), *args, env=env)
        said[name + args[0]] = code != 0 and line in text and "Traceback" not in text
    check("every way in stops with the one plain line (before: a second Assistant folder in Pictures)", all(said.values()), said)
    check("...nothing was made, and the file is exactly as it was", assistant_folders(base) == ["The Assistant"] and rb(home / "studio.json") == was, assistant_folders(base))
    code, text = run("edit_queue.py", "register", "--night", rec, env=env)
    check("a backup's last step does not need the settings and still works", code == 0, text)


def t22_own_disk_full(work):
    print("\nT22. The computer's own disk is full: said before the first copy")
    base, home, env = world(work, "t22")
    h = content_home(base, env)
    src = exports(base)
    photo(h / "Drop a shoot here" / "Lake" / "L1.jpg", n=1)
    run("posts.py", "look", env=env)
    full = dict(env, STUDIO_OWN_DISK_FREE_FOR_TESTS="1000")
    before = sorted(p for p in h.rglob("*") if p.suffix == ".jpg")
    said = {}
    for script, args in (("new_shoot.py", ("make", src)), ("posts.py", ("bring", src)), ("posts.py", ("sort", "--one", "Lake")), ("kit.py", ("start", "--folder", src))):
        code, text = run(script, *args, env=full)
        said[script + " " + args[0]] = code == 1 and "own disk is full" in text and "Traceback" not in text
    check("each command that copies stops with the plain line, and nothing is copied (before: it copied on)", all(said.values()) and sorted(p for p in h.rglob("*") if p.suffix == ".jpg") == before, said)
    code, text = run("posts.py", "sort", "--one", "Lake", env=env)
    check("with room again the same command works", code == 0, text)


def t49_follow_settle(work):
    print("\nT49. A backup put away after its shoots were queued: the queue and an older-style post kit follow it")
    base, home, env = world(work, "t49")
    h = content_home(base, env)
    rec = pretend_backup(base)
    place = base / "drive"
    day = place / "2026-12-01 card two"                  # as it was before it was put away: everything in its day folder
    day.mkdir()
    os.rename(rec, day / "_studio")
    for f in ("Smith_12-01-26", "Jones_12-01-26"):
        os.rename(place / f, day / f)
    for i in range(1, 4):
        photo(day / "Smith_12-01-26" / "Exports" / f"IMG_110{i}.jpg", n=i)
    run("edit_queue.py", "register", "--night", day / "_studio", env=env)
    run("edit_queue.py", "add", "--night", day / "_studio", "--shoot", "s1", "--due", "2026-12-30", env=env)
    kit = hand_kit(h)
    r = json.loads(rb(kit / ".kit" / "kit.json"))
    r.update({"night": str(day), "shoot_id": "s1", "photos_dir": str(day / "Smith_12-01-26" / "Exports"), "source": "backup"})
    (kit / ".kit" / "kit.json").write_text(json.dumps(r), encoding="utf-8")
    other = hand_kit(h, folder="Another", name="Another")
    other_was = rb(other / ".kit" / "kit.json")
    rec.parent.mkdir(exist_ok=True)
    os.rename(day / "_studio", rec)
    for f in ("Smith_12-01-26", "Jones_12-01-26"):
        os.rename(day / f, place / f)
    day.rmdir()
    code, text = run("edit_queue.py", "follow-settle", "--from", day, "--to", rec, env=env)
    rows = queue_rows(home)
    check("both rows point at the settled records and folders, the due date kept (before: no such command, and a second set of rows)",
          code == 0 and len(rows) == 2 and all(x["studio"] == str(rec) and Path(x["folder"]).is_dir() for x in rows) and [x["due"] for x in rows if x["shoot"] == "s1"] == ["2026-12-30"], text + str(rows))
    r = json.loads(rb(kit / ".kit" / "kit.json"))
    check("the post kit follows: its backup, and its photos where they went", r["night"] == str(rec) and r["photos_dir"] == str(place / "Smith_12-01-26" / "Exports")
          and r["photos_dir_before"] == [str(day / "Smith_12-01-26" / "Exports")], r)
    check("another post kit is not touched", rb(other / ".kit" / "kit.json") == other_was)
    was = rb(home / "queue.json"), rb(kit / ".kit" / "kit.json")
    code, text = run("edit_queue.py", "follow-settle", "--from", day / "_studio", "--to", rec, env=env)
    check("run again: nothing changes", code == 0 and "Nothing pointed" in text and (rb(home / "queue.json"), rb(kit / ".kit" / "kit.json")) == was, text)
    code, text = run("edit_queue.py", "register", "--night", rec, env=env)
    check("the backup's last step then adds nothing twice", code == 0 and len(queue_rows(home)) == 2, text)
    code, text = run("edit_queue.py", "follow-settle", "--from", day, "--to", base / "nowhere", env=env)
    check("no records there: stops, nothing changed", code == 1 and "Nothing changed." in text, text)


def t51_a_dead_job_reads_as_dead(work):
    print("\nT51. A copy cut off by a restart is not \"still copying\" because another program has its number")
    base, home, env = world(work, "t51")
    content_home(base, env)
    src = exports(base)
    ask = """
import new_shoot, os
def rec(**k):
    new_shoot.JOB.write_text(json.dumps(dict({"state": "working", "words": "Copying", "done": 1, "of": 9, "pid": int(sys.argv[1])}, **k)))
    return new_shoot.job()["state"]
a = [rec(lock=True), rec()]
import kit
with kit._held(new_shoot.LOCK, 2.0):
    a.append(rec(lock=True))
out(a)
"""
    code, text, got = py(ask, env, os.getpid())         # a number that belongs to a program that is running: this test
    check("the lock is free: stopped, whoever has the number now (before: working for ever); an older record goes by its number; the lock held: working",
          got == ["stopped", "working", "working"], text)
    code, text, got = py("""
import new_shoot, posts
seen = []
real = posts.copy_checked
def look(src, dst, aside=None):
    seen.append([json.loads(new_shoot.JOB.read_text()).get("lock"), new_shoot.job()["state"]])
    return real(src, dst, aside)
posts.copy_checked = look
code = new_shoot.run_job(sys.argv[1])
out([code, seen, new_shoot.job()["state"]])
""", env, src)
    check("a job that is running says it holds the lock and reads as working; when it is done, as done", got == [0, [[True, "working"]] * 2, "done"], text)


def n16_rename_the_queue_never_heard(work):
    print("\nN16. A rename or a join the editing queue was never told of is told at the backup's next register")
    base, home, env = world(work, "n16")
    rec = pretend_backup(base)
    run("edit_queue.py", "register", "--night", rec, env=env)
    place = base / "drive"
    os.rename(place / "Smith_12-01-26", place / "Hannah_12-01-26")
    d = json.loads(rb(rec / "shoots.json"))
    d["shoots"][0].update(name="Hannah", folder="Hannah_12-01-26", joined=[{"id": "s2", "name": "Jones"}])
    d["shoots"] = d["shoots"][:1]
    (rec / "shoots.json").write_text(json.dumps(d), encoding="utf-8")
    (rec / "rename-log.json").write_text(json.dumps({"renames": [{"shoot": "s1", "queue_told": True}]}), encoding="utf-8")
    run("edit_queue.py", "register", "--night", rec, env=env)
    check("a log that says it was told: only the name follows, as ever", [x["folder"] for x in queue_rows(home)] == [str(place / "Smith_12-01-26"), str(place / "Jones_12-01-26")], queue_rows(home))
    (rec / "rename-log.json").write_text(json.dumps({"renames": [{"shoot": "s1", "queue_told": False}]}), encoding="utf-8")
    code, text = run("edit_queue.py", "register", "--night", rec, env=env)
    q = json.loads(rb(home / "queue.json"))
    check("one that says it was not: the folder follows, and the shoot joined away leaves the lists and is kept (before: the old folder, and a shoot that is no more)",
          code == 0 and [(x["name"], x["folder"]) for x in q["shoots"]] == [("Hannah", str(place / "Hannah_12-01-26"))]
          and [(x["shoot"], x["joined_into"]) for x in q.get("joined") or []] == [("s2", "s1")], q)
    was = rb(home / "queue.json")
    run("edit_queue.py", "register", "--night", rec, env=env)
    check("run again: nothing changes", rb(home / "queue.json") == was)


# ---------------------------------------------------------------- what the two reviewers found (Dec 23)

def r_settle_same_day_name(work):
    print("\nT49. A day folder's name used twice: the rows an earlier backup left behind are not given to the later one")
    base, home, env = world(work, "r-settle")
    h = content_home(base, env)
    place = base / "drive"
    day = place / "2026-12-01 tuesday card"
    first = pretend_backup(base, name=day.name)
    day.mkdir()
    os.rename(first, day / "_studio")
    run("edit_queue.py", "register", "--night", day / "_studio", env=env)
    run("edit_queue.py", "add", "--night", day / "_studio", "--shoot", "s1", "--due", "2026-12-30", env=env)
    run("edit_queue.py", "done", "Smith", env=env)
    kit = hand_kit(h)
    r = json.loads(rb(kit / ".kit" / "kit.json"))
    r.update({"night": str(day), "shoot_id": "s1", "source": "backup"})
    (kit / ".kit" / "kit.json").write_text(json.dumps(r), encoding="utf-8")
    os.rename(day / "_studio", first)                # put away by a version that told the queue nothing
    day.rmdir()
    other = pretend_backup(base / "tmp", name="x", shoots=(("s1", "Garcia", 3), ("s2", "Lopez", 2)))
    later = place / ".studio" / (day.name + " 2")
    os.rename(other, later)
    for f in ("Garcia_12-01-26", "Lopez_12-01-26"):
        os.rename(base / "tmp" / "drive" / f, place / f)
    (later / "manifest.json").write_text(json.dumps({"files": [], "started": "2099-01-01T10:00:00"}), encoding="utf-8")
    was = queue_rows(home), rb(kit / ".kit" / "kit.json")
    code, text = run("edit_queue.py", "follow-settle", "--from", day, "--to", later, env=env)
    check("the earlier backup's rows and post kit stay as they were, and it says so (before: Smith and Jones became Garcia and Lopez)",
          code == 0 and (queue_rows(home), rb(kit / ".kit" / "kit.json")) == was and "2 shoots from another backup with the same day name were left as they were." in text, text)
    run("edit_queue.py", "register", "--night", later, env=env)
    rows = {x["name"]: (x["status"], x["due"]) for x in queue_rows(home)}
    check("...and the later one's shoots come in as new, with nobody else's due date",
          sorted(rows) == ["Garcia", "Jones", "Lopez", "Smith"] and rows["Garcia"] == ("archived", None) and rows["Smith"] == ("finished", "2026-12-30"), rows)


def r_sort_and_look_at_once(work):
    print("\nD24, T2. A look while a sort is copying; a partial copy that is gone already")
    base, home, env = world(work, "r-race")
    h = content_home(base, env)
    for i in range(1, 5):
        photo(h / "Drop a shoot here" / "Lake" / f"L{i}.jpg", n=i, when=f"2026:11:03 08:0{i}:00")
    code, text, got = py("""
import posts
posts.drop_part(Path(sys.argv[1]) / "not there.jpg.studio-partial")
out("fine")
""", env, h)
    check("taking away a partial copy that is gone already is no error (before: the sort stopped)", got == "fine", text)
    run("posts.py", "look", env=env)
    code, text, got = py("""
import posts, subprocess
real, seen = posts.copy_checked, []
def during(*a, **k):
    if not seen:
        r = subprocess.run([sys.executable, posts.__file__, "look"], capture_output=True, text=True)
        seen.append([r.returncode, r.stdout])
    return real(*a, **k)
posts.copy_checked = during
sys.argv = ["posts.py", "sort", "--one", "Lake"]
code = posts.main()
out([code, seen])
""", env)
    log = json.loads(rb(h / ".studio" / "drop-log.json"))["runs"]
    check("a look in the middle of a sort touches nothing and says so; the sort finishes by itself",
          bool(got) and got[0] == 0 and got[1][0][0] == 1 and "being copied out of the drop box right now" in got[1][0][1]
          and [x["status"] for x in log] == ["done"] and len(kits_in(h)) == 1, text)


def r_cut_off_new_shoot(work):
    print("\nN28. A new shoot cut off by a pulled drive: a photo the log called done and that is not whole is made again")
    base, home, env = world(work, "r-power")
    h = content_home(base, env)
    x = base / "Exports" / "Big"
    for i in range(1, 16):
        photo(x / f"B{i:02d}.jpg", n=i)
    cut = """
import new_shoot, posts
real, n = posts.copy_checked, [0]
def stop(*a, **k):
    n[0] += 1
    if n[0] == 13:
        os._exit(9)
    return real(*a, **k)
posts.copy_checked = stop
new_shoot.make(sys.argv[1])
"""
    py(cut, env, x)
    kit = next((h / "Your Content").iterdir())
    logp = h / ".studio" / "new-shoots.json"
    done = [m["dst"] for m in json.loads(rb(logp))["runs"][0]["moves"] if m.get("done")]
    a, b, mine = (kit / "Photos" / n for n in (done[-1], done[-2], done[0]))
    when = [os.stat(p).st_mtime for p in (a, b)]
    a.write_bytes(a.read_bytes()[:200])                       # as a pulled drive leaves them: cut short, and all zeros
    b.write_bytes(b"\0" * b.stat().st_size)
    for p, w in zip((a, b), when):
        os.utime(p, (w, w))
    mine.write_bytes(b"THEIR RETOUCH")                        # and one they saved over since
    later = os.stat(logp).st_mtime + 60
    os.utime(mine, (later, later))
    code, text = run("new_shoot.py", "make", x, env=env)
    got, want = shas(kit / "Photos"), shas(x)
    check("every photo is whole again (before: two broken ones were called done)", code == 0 and len(got) == 15 and all(got[n] == want[n] for n in want if n != mine.name), text)
    check("...it says which were made again, and the broken ones are kept", "2 photos from the copy that was cut off were not whole" in text and a.name in text
          and any(p.is_file() and p.read_bytes()[:1] == b"\0" for p in (kit / ".kit").rglob("*")), text)
    check("...one they saved over since is theirs and stays", rb(mine) == b"THEIR RETOUCH", rb(mine)[:40])
    code, text = run("new_shoot.py", "make", x, env=env)
    check("run again: nothing more to do", code == 0 and "going back to it" in text and "not whole" not in text and shas(kit / "Photos") == got, text)

    # T10: the copy stopped, and the export folder now holds the next client's photos under the same names
    base, home, env = world(work, "r-t10")
    h = content_home(base, env)
    x = base / "Exports" / "Finals"
    for i in range(1, 16):
        photo(x / f"IMG_{i:02d}.jpg", n=i)
    py(cut, env, x)
    first = kits_in(h)
    had = shas(h / "Your Content" / first[0] / "Photos")
    for p in list(x.iterdir()):
        p.unlink()
    for i in (13, 14, 15):
        photo(x / f"IMG_{i:02d}.jpg", n=60 + i, when="2026:11:20 10:00:00")
        os.utime(x / f"IMG_{i:02d}.jpg", (1795000000 + i, 1795000000 + i))       # exported on another day
    code, text = run("new_shoot.py", "make", x, env=env)
    check("the unfinished shoot is not finished with the next client's photos: it stops and asks (before: two clients in one post kit)",
          code == 1 and "it has changed since then: 3 photos are different now. Nothing was copied." in text
          and kits_in(h) == first and shas(h / "Your Content" / first[0] / "Photos") == had, text)
    moves = json.loads(rb(h / ".studio" / "new-shoots.json"))["runs"][0]["moves"]
    check("...a photo that is in keeps no size or time in the log, as ever", all("size" not in m and "mtime" not in m for m in moves if m.get("done")), moves[:2])


def r_shut_folder(work):
    print("\nD1. A folder that will not open is said, and nobody says to clear the drop box over it")
    if WINDOWS or os.geteuid() == 0:
        skip("a folder that will not open", "no way to shut one here")
        return
    base, home, env = world(work, "r-shut")
    h = content_home(base, env)
    drop = h / "Drop a shoot here"
    photo(drop / "Lake" / "L1.jpg", n=1)
    photo(drop / "Client Two" / "C1.jpg", n=2)
    x = base / "Exports" / "Set"
    photo(x / "a.jpg", n=3)
    photo(x / "more" / "b.jpg", n=4)
    os.chmod(drop / "Client Two", 0)
    os.chmod(x / "more", 0)
    try:
        code, look = run("posts.py", "look", env=env)
        code, sort = run("posts.py", "sort", "--one", "Lake", env=env)
        code, again = run("posts.py", "look", env=env)
        check("the look names it (before: passed over in silence)", "couldn't be opened" in look and '"Client Two"' in look, look)
        check("the sort and the next look keep the drop box (before: \"clear it out whenever you like\" over photos nobody had copied)",
              all("Still only in the drop box: 1 folder that couldn't be opened. Keep it." in s and "whenever you like" not in s for s in (sort, again)), sort + again)
        code, text = run("posts.py", "bring", x, env=env)
        check("bringing a folder in names it", code == 0 and "1 folder that couldn't be opened" in text, text)
        code, text = run("new_shoot.py", "make", x, env=env)
        check("a new shoot names it", code == 0 and "1 folder inside that one couldn't be opened, so nothing in it is in the shoot." in text, text)
    finally:
        os.chmod(drop / "Client Two", 0o755)
        os.chmod(x / "more", 0o755)


def r_canva_cut_off(work):
    print("\nN30. A Canva export killed after it had moved files: whose they were is still told right")
    at = """
import canva_kit, this_computer
real, moves, stop = this_computer.rename_new, [0], int(sys.argv[6])
def cut(src, dst, *a, **k):
    moves[0] += 1
    if moves[0] == stop:
        os._exit(9)
    return real(src, dst, *a, **k)
this_computer.rename_new = cut
"""
    for stop in (2, 5, 6):                       # among the files going aside; among the fresh ones coming in
        base, home, env = world(work, f"r-canva{stop}")
        h = content_home(base, env)
        kit = hand_kit(h)
        car = kit / "Carousel"
        py(CANVA, env, kit.name, "one", "Carousel", 1, 3)
        (car / "Slide 01 (Canva).jpg").write_bytes(b"THEIR RETOUCH")
        code, text, _ = py(at + CANVA, env, kit.name, "two", "Carousel", 1, 3, stop)
        code2, text2, _ = py(CANVA, env, kit.name, "three", "Carousel", 1, 3)
        rec = json.loads(rb(kit / ".kit" / "kit.json"))
        rows = rec.get("set_aside_theirs") or []
        where = [k for k, v in tree_of(kit).items() if v == b"THEIR RETOUCH"]
        check(f"killed at move {stop}: the next export lists the one they changed as theirs, once, and none of ours (before: the wrong ones, or none)",
              code == 9 and code2 == 0 and [r["name"] for r in rows] == ["Slide 01 (Canva).jpg"] and where == [".kit/" + rows[0]["kept"]]
              and "1 of the files set aside was not the Assistant's own work" in text2 and "coming" not in rec["canva"], (code, code2, rows, where, text2))


def r_record_before_done(work):
    print("\nN31, D23. A sort killed at its very end: the post kit always gets its record")
    base, home, env = world(work, "r-record")
    h = content_home(base, env)
    for i in (1, 2):
        photo(h / "Drop a shoot here" / "Lake" / f"L{i}.jpg", n=i)
    run("posts.py", "look", env=env)
    code, text, _ = py("""
import posts
def stop(*a, **k):
    os._exit(9)
posts.write_kits = stop
sys.argv = ["posts.py", "sort", "--one", "Lake"]
posts.main()
""", env)
    kit = next((h / "Your Content").iterdir())
    code2, text2 = run("posts.py", "look", env=env)
    code3, text3 = run("kit.py", "sheet", kit.name, env=env)
    check("the next look finishes it and the record is there (before: never made, and the numbered list crashed)",
          code == 9 and "Finished a sort that was cut off earlier." in text2 and (kit / ".kit" / "kit.json").is_file() and code3 == 0 and "Traceback" not in text3, text2 + text3)


def r_bring_other_photos(work):
    print("\nN32. A stopped bring is carried on only with the same photos")
    base, home, env = world(work, "r-bring")
    h = content_home(base, env)
    x = base / "Exports"
    for i in range(3):
        photo(x / f"ANN_{i}.jpg", n=i)
    code, text, _ = py(KILL_BRING, env, h, x, 3)
    for p in list(x.iterdir()):
        p.unlink()
    for i in range(3):
        photo(x / f"BOB_{i}.jpg", n=20 + i)
    code2, text2 = run("posts.py", "bring", x, env=env)
    drop = h / "Drop a shoot here"
    got = sorted(p.relative_to(drop).as_posix() for p in drop.rglob("*.jpg"))
    check("the export folder now holds another client's photos: they get a folder of their own (before: two clients in one)",
          code == 9 and code2 == 0 and got == ["Exports 2/BOB_0.jpg", "Exports 2/BOB_1.jpg", "Exports 2/BOB_2.jpg", "Exports/ANN_0.jpg", "Exports/ANN_1.jpg"], str(got) + text2)


def r_small_ones(work):
    print("\nT47, N30. A .DS_Store in an empty post kit folder; a file brought back twice")
    base, home, env = world(work, "r-small")
    h = content_home(base, env)
    code, text, got = py("""
import kit
top, r = Path(sys.argv[1]), []
for n in ([".DS_Store"], [".kit/kit.lock", ".DS_Store", ".kit/.DS_Store"], ["a.jpg"], [".DS_Store", "note.txt"]):
    d = top / f"k{len(r)}"
    for f in n:
        (d / f).parent.mkdir(parents=True, exist_ok=True)
        (d / f).write_text("")
    r.append(kit.unfinished(d))
out(r)
""", env, base / "k")
    check("what Finder leaves in an opened folder does not make it somebody's; a file of theirs still does", got == [True, True, False, False], text)
    if WINDOWS:
        return
    kit = hand_kit(h)
    run("kit.py", "picks", "Fake beach", "--carousel", "1,2", env=env)
    run("kit.py", "build", "Fake beach", env=env)
    slide = kit / "Carousel" / "Slide 01 (P01).jpg"
    slide.write_bytes(slide.read_bytes() + b" RETOUCH")
    want = slide.read_bytes()
    run("kit.py", "picks", "Fake beach", "--carousel", "2,1", env=env)
    run("kit.py", "build", "Fake beach", env=env)
    back = ("kit.py", "set-aside", "Fake beach", "--bring-back", slide.name)
    code, text = run(*back, env=dict(env, STUDIO_LINK_STOP_FOR_TESTS=f"yours|{base / 'stopped'}"))
    code2, text2 = run(*back, env=env)
    mine = [k for k, v in tree_of(kit).items() if v == want]
    check("bringing one back killed between its two names: the next run finishes it, and there is one of it (before: a second copy, \"yours 2\")",
          (base / "stopped").exists() and code2 == 0 and mine == ["Carousel/Slide 01 (P01) yours.jpg"], str(mine) + text2)


# ---------------------------------------------------------------- joined: the other areas' real code on the other side
# (Dec 23, once every area was in one copy.) No stand-in for another area here: each check runs both areas' own code.

def _sort_world(work, name, **kw):
    """The sort area's own pretend computer (drive_safety_sort_check.World): a copied backup, sorted by the real sort.py and
    still in its day folder, on a drive that has an ID. (the world, our env for it.)"""
    import drive_safety_sort_check as sorts
    w = sorts.World(Path(work).resolve(), name, SCRIPTS)
    rows = json.loads(w.listing.read_text(encoding="utf-8"))
    rows[0]["id"] = "DISK-1"
    w.listing.write_text(json.dumps(rows), encoding="utf-8")
    w.sorted_backup(**kw)
    return w, w.env()


def shut_queue(home):
    """queue.json will not open, for the length of a with-block (what another program holding it does on a PC)."""
    import contextlib

    @contextlib.contextmanager
    def go():
        os.chmod(home / "queue.json", 0)
        try:
            yield
        finally:
            os.chmod(home / "queue.json", 0o644)
    return go()


CANT_SHUT = WINDOWS or (hasattr(os, "geteuid") and os.geteuid() == 0)


def j_settle(work):
    print("\nJoined: sort.py, settle.py, cards.py and the editing queue (T49, T6)")
    w, env = _sort_world(work, "j-settle", shoots=(("Beach", 3), ("Garcia", 2)))
    h = content_home(w.base, env)
    code, text = run("edit_queue.py", "register", "--night", w.session, env=env)
    run("edit_queue.py", "add", "--night", w.session, "--shoot", "s1", "--due", "2026-12-30", env=env)
    beach = next(x for x in queue_rows(w.home) if x["shoot"] == "s1")
    code, text = run("kit.py", "start", "--night", w.session, "--shoot", "s1", env=env)
    kits = [d for d in (h / "Your Content").iterdir() if (d / ".kit" / "kit.json").is_file()]
    check("a backup sorted for real and left in its day folder: its shoots are listed and a post kit is made from it", code == 0 and len(kits) == 1
          and str(w.session) in beach["studio"], text)
    old_row = py("import cards\nout({'folder': sys.argv[1], 'when': 'x', 'drive': cards._note(sys.argv[1])})", env, w.session)[2]
    if CANT_SHUT:
        skip("settle.py while the queue will not open", "a file can't be shut to its own reader here")
        code, text = run("settle.py", w.session, env=env)
    else:
        with shut_queue(w.home):
            code, text = run("settle.py", w.session, env=env)
        log = json.loads(rb(w.records / "settle-log.json") or b"{}")
        check("settle.py while the list will not open: the settle is done (exit 0) and the telling is owed, with no Python error",
              code == 0 and (log.get("queue_follow") or {}).get("state") == "retry" and "busy right now" in log["queue_follow"]["detail"] and "Traceback" not in text, text + str(log.get("queue_follow")))
        check("...the row still says the day folder until then", all(str(w.session) in x["studio"] for x in queue_rows(w.home)), queue_rows(w.home))
        code, text = run("settle.py", w.records, env=env)
        check("...and the next look at that backup tells it", code == 0 and "queue_follow" not in json.loads(rb(w.records / "settle-log.json")), text)
    rows = queue_rows(w.home)
    check("the rows follow the real settle: its records, folders that are there, the due date kept, none twice",
          len(rows) == 2 and all(x["studio"] == str(w.records) and Path(x["folder"]).is_dir() for x in rows)
          and [x["due"] for x in rows if x["shoot"] == "s1"] == ["2026-12-30"], rows)
    r = json.loads(rb(kits[0] / ".kit" / "kit.json"))
    check("the post kit follows too: its backup, and its photos where they went", r["night"] == str(w.records) and Path(r["photos_dir"]).is_dir() and Path(r["photos_dir"]) == w.drive / Path(beach["folder"]).name, r)
    w2, env2 = _sort_world(work, "j-settle-plain", shoots=(("Beach", 3),))
    run("edit_queue.py", "register", "--night", w2.session, env=env2)
    code, text = run("settle.py", w2.session, env=env2)
    check("an ordinary settle: the row follows and nothing is said or noted", code == 0 and queue_rows(w2.home)[0]["studio"] == str(w2.records)
          and "queue_follow" not in json.loads(rb(w2.records / "settle-log.json")) and "editing queue" not in text, text)
    # the drive under another name today, and the card list still naming the day folder (T6): found by the drive, never listed twice
    again = w.drive.with_name("G PAPA 1")
    os.rename(w.drive, again)
    d = json.loads(w.listing.read_text(encoding="utf-8"))
    d[0].update(path=str(again), name="G PAPA 1", shown="G PAPA 1")
    w.listing.write_text(json.dumps(d), encoding="utf-8")
    (w.home / "cards.json").write_text(json.dumps({"cards": {"K": {"fingerprint": {}, "sessions": [old_row]}}}), encoding="utf-8")
    code, text, got = py("import edit_queue\nout(edit_queue.nights_known())", env)
    check("the card list's own look finds that backup's place on the renamed drive (cards.folder_today)", got is not None and str(again / w.session.name) in got, text)
    code, text = run("edit_queue.py", "scan", env=env)
    rows = queue_rows(w.home)
    check("...and a scan from it adds nothing twice", code == 0 and len(rows) == 2 and all(x["studio"] == str(again / ".studio" / w.session.name) for x in rows), text + str(rows))
    code, text, got = py("""
import home_base, edit_queue
s = next(x for x in edit_queue.load()["shoots"] if x["shoot"] == "s1")
b = home_base.backups()
out([[x["found"] for g in b for k in g["backups"] for x in k["shoots"]], str(home_base.records_today(s["studio"], home_base.note_of(s)))])
""", env)
    check("Your backups reads the same rows and finds the same folders (home_base with the row's drive note)", got is not None and got[0] == [True, True]
          and got[1] == str(again / ".studio" / w.session.name), text)


def j_rename(work):
    print("\nJoined: rename_shoot.py and join_shoots.py with the editing queue (N42, N16)")
    if CANT_SHUT:
        skip("a rename the queue could not be told of", "a file can't be shut to its own reader here")
        return
    w, env = _sort_world(work, "j-rename", shoots=(("Beach", 3), ("Garcia", 2), ("Lopez", 2)))
    code, text = run("settle.py", w.session, env=env)
    run("edit_queue.py", "register", "--night", w.records, env=env)
    code, text = run("rename_shoot.py", w.records, "--shoot", "s1", "--name", "Hannah", env=env)
    row = next(x for x in queue_rows(w.home) if x["shoot"] == "s1")
    check("a rename goes through edit_queue.update: the name and the folder follow", code == 0 and row["name"] == "Hannah" and Path(row["folder"]).is_dir(), text + str(row))
    with shut_queue(w.home):
        code, text = run("rename_shoot.py", w.records, "--shoot", "s1", "--name", "Hannah Lee", env=env, timeout=240)
        code2, text2 = run("join_shoots.py", w.records, "--shoots", "s2", "s3", "--name", "Minis", env=env, timeout=240)

    def told():
        return [e.get("queue_told") for f, k in (("rename-log.json", "renames"), ("join-log.json", "joins")) for e in json.loads(rb(w.records / f))[k]]
    check("while the list will not open: both are done, and both logs say it was not told", code == 0 and code2 == 0 and told().count(False) == 2, text + text2 + str(told()))
    # a rename at work now holds the lock: register brings the list up to date and leaves that log alone
    code, text, got = py("""
import join_shoots, edit_queue
log = Path(sys.argv[1]) / "rename-log.json"
was = log.read_bytes()
os.environ.pop("STUDIO_SHOOT_LOCK_HELD", None)
with join_shoots.held(0) as mine:
    import subprocess
    r = subprocess.run([sys.executable, sys.argv[2], "register", "--night", sys.argv[1]], capture_output=True)
    out([mine, r.returncode, log.read_bytes() == was])
""", env, w.records, SCRIPTS / "edit_queue.py")
    q = json.loads(rb(w.home / "queue.json"))
    check("the backup's next register tells the list: both names, both folders, the shoot joined away out of the list and kept",
          got is not None and got[1] == 0 and sorted(x["name"] for x in q["shoots"]) == ["Hannah Lee", "Minis"] and all(Path(x["folder"]).is_dir() for x in q["shoots"])
          and [x["shoot"] for x in q.get("joined") or []] == ["s3"], text + str(q))
    check("...and with a rename at work at that moment, that log is not written", got is not None and got[0] is True and got[2] is True and told().count(False) == 2, got)
    was = rb(w.home / "queue.json")
    code, text = run("edit_queue.py", "register", "--night", w.records, env=env)
    check("the one after it says so in the logs (rename_shoot.queue_told_later), and the list stays as it is", code == 0 and told().count(False) == 0 and rb(w.home / "queue.json") == was, text + str(told()))
    logs = rb(w.records / "rename-log.json"), rb(w.records / "join-log.json")
    run("edit_queue.py", "register", "--night", w.records, env=env)
    check("run again: neither the list nor a log is written", (rb(w.records / "rename-log.json"), rb(w.records / "join-log.json")) == logs and rb(w.home / "queue.json") == was)


def j_night(work):
    print("\nJoined: the backup's last step (night.put_on_your_backups) and the editing queue's register (T23, N42)")
    base, home, env = world(work, "j-night")
    rec = pretend_backup(base)
    run("edit_queue.py", "add-manual", "--name", "Already here", env=env)
    code, text, got = py("import night, edit_queue\nout([night.QUEUE_BUSY, edit_queue.BUSY_EXIT])", env)
    check("both sides mean the same by \"busy\"", got == [3, 3], text)
    ask = "import night\nrec = Path(sys.argv[1])\nout([night.put_on_your_backups(rec), (rec / night.OWED).exists(), night.shoots_missing(rec)])"
    if CANT_SHUT:
        skip("a list that will not open at that moment", "a file can't be shut to its own reader here")
    else:
        with shut_queue(home):
            code, text, got = py(ask, env, rec)
        check("the list will not open at that moment: owed, not failed (before the join: a Python error, and the backup called failed)",
              got == [True, True, True] and "Traceback" not in text, text)
        check("...nothing was added and nothing lost", names_in(home) == ["Already here"])
        code, text, got = py("import night\nrec = Path(sys.argv[1])\nnight.catch_up(rec, False)\nout([(rec / night.OWED).exists(), night.shoots_missing(rec)])", env, rec)
        check("the next look at that backup does it (night.catch_up)", got == [False, False] and sorted(names_in(home)) == ["Already here", "Jones", "Smith"], text)
    code, text, got = py(ask, env, rec)
    check("on an ordinary day: done, nothing owed", got == [True, False, False] and sorted(names_in(home)) == ["Already here", "Jones", "Smith"], text)


def j_media(work):
    print("\nJoined: reel.py's sheet and the reel page's record with kit.py (T46, D14)")
    base, home, env = world(work, "j-media")
    h = content_home(base, env)
    kit = hand_kit(h, n=6)
    sj = kit / ".kit" / "sheet.json"
    list0 = rb(sj)
    # the list stops reading after kit.py's own look: reel.py refuses it, and kit.py answers as it does itself
    code, text, got = py("""
import kit, subprocess
k = Path(sys.argv[1])
real = subprocess.run
def late(args, *a, **kw):
    if "sheet" in args:
        (k / ".kit" / "sheet.json").write_bytes(b"{")
    return real(args, *a, **kw)
subprocess.run = late
out(kit.sheet(k, quick=True))
""", env, kit)
    check("reel.py refuses a list that can't be read, and kit.sheet answers 2 with nothing renumbered", got == 2 and "Nothing was renumbered." in text and rb(sj) == b"{", text)
    rec0 = rb(kit / ".kit" / "kit.json")
    code, text = run("kit.py", "picks", kit.name, "--singles", "1,2", env=env)
    check("a pick from that list is refused in the same words, exit 2, and the kit's record is as it was", code == 2 and "can't be read right now" in text
          and "Traceback" not in text and rb(kit / ".kit" / "kit.json") == rec0, text)
    sj.write_bytes(list0)
    run("reel_page.py", "reels", kit.name, "--new", env=env)
    code, text = run("kit.py", "picks", kit.name, "--reel", "3,1,2", "--for-reel", "Reel 2", env=env)
    rp, prev = kit / ".kit" / "reel-page.json", kit / ".kit" / "reel-page.prev.json"
    good = rb(rp)
    check("a pick for a later reel is saved in the reel page's record", code == 0 and b'"claude"' in good, text)
    rp.write_bytes(good[:40])
    prev.unlink(missing_ok=True)
    code, text = run("kit.py", "picks", kit.name, "--reel", "4,5", "--for-reel", "Reel 2", env=env)
    check("a record that is damaged with no earlier save: the pick stops in plain words and the file is as it was (before: a blank record over every reel)",
          code == 1 and text.startswith("STOP: ") and "set-aside" in text and rb(rp) == good[:40] and "Traceback" not in text, text)
    rp.write_bytes(good)
    code, text, got = py("""
import kit, reel_page
k = Path(sys.argv[1])
rp = k / ".kit" / "reel-page.json"
real = reel_page.set_assistant_pick
def late(*a):
    rp.write_bytes(b"")
    (k / ".kit" / "reel-page.prev.json").unlink(missing_ok=True)
    return real(*a)
reel_page.set_assistant_pick = late
sys.argv = ["kit.py", "picks", k.name, "--reel", "4,5", "--for-reel", "Reel 2"]
try:
    code = kit.main()
except SystemExit as e:
    code = e.code
out([code, rp.read_bytes().decode()])
""", env, kit)
    check("one that goes bad between the look and the save: exit 2, a plain STOP, nothing written over it", got == [2, ""] and "The reel's pick was not changed." in text and "Traceback" not in text, text)


def j_copies(work):
    print("\nJoined: posts.copy_checked under the library, the box and one video; the backup's scratch names; the job's two looks (T2, N5, T51)")
    base, home, env = world(work, "j-copies")
    h = content_home(base, env)
    src = base / "Exports"
    long = "L" * 239 + ".jpg"                   # 243 letters: the drive takes it, and ".studio-partial" after it does not fit
    photo(src / long, n=1)
    photo(src / "b.jpg", n=2)
    code, text = run("posts.py", "bring", src, env=env)
    got = sorted(p.name for p in (h / "Drop a shoot here").rglob("*.jpg"))
    check("bring: a photo with a very long name comes in (before: it stopped the whole folder)", code == 0 and got == sorted([long, "b.jpg"]), text)
    check("...with nothing half-made left", not [p for p in h.rglob("*") if p.name.endswith(".studio-partial")])
    code, text = run("new_shoot.py", "make", src, env=env)
    check("+ A new shoot: the same", code == 0 and long in [p.name for p in (h / "Your Content").rglob("*.jpg")], text)
    code, text, got = py("""
import posts, backup
real = posts.this_computer.rename_new
a, b = Path(sys.argv[1]), Path(sys.argv[2])
assert posts.part_name(b.with_name("b.jpg")).name == "b.jpg.studio-partial"
assert posts.part_name(b) == backup.short_scratch(b)
b.parent.mkdir()
b.write_bytes(b"bad")
out([posts.set_bad_copy_aside(b), [len(n) for n in os.listdir(b.parent)], [n.endswith(posts.MISMATCH) for n in os.listdir(b.parent)]])
""", env, src / long, base / "bad" / long)
    check("a bad copy with a very long name is still set aside, never left among the photos", got == [True, [255], [True]], text)
    code, text, got = py("""
import new_shoot
rec = {"state": "working", "words": "x", "done": 1, "of": 2, "pid": 1, "lock": True}
new_shoot.HOME.mkdir(parents=True, exist_ok=True)
new_shoot.JOB.write_text(json.dumps(rec))
def ended(d):
    new_shoot.JOB.write_text(json.dumps(dict(rec, state="done", kit="Beach")))      # its last line lands between the two looks
    return False
new_shoot._running = ended
got = new_shoot.job()
out([got["state"], got.get("kit")])
""", env)
    check("a new shoot that ends between the two looks reads as done, never \"the copy stopped\"", got == ["done", "Beach"], text)
    code, text, got = py("""
import new_shoot
rec = {"state": "working", "words": "x", "done": 1, "of": 2, "pid": 1, "lock": True}
new_shoot.JOB.write_text(json.dumps(rec))
def another(d):
    new_shoot.JOB.write_text(json.dumps(dict(rec, pid=2, words="y")))      # the next shoot starts between the two looks
    return d["pid"] == 2
new_shoot._running = another
got = new_shoot.job()
new_shoot._running = lambda d: False
out([got["state"], got["words"], new_shoot.job()["state"]])
""", env)
    check("...and one that starts between them is working, not stopped; one that is really gone is stopped", got == ["working", "y", "stopped"], text)
    code, text, got = py("import posts\nout([posts.kits(None), len(posts.kits(posts.home())) > 0])", env)
    check("with no Assistant folder there are no post kits (it was a Python error); with one they are listed", got == [[], True], text)
    if not hasattr(os, "chflags"):
        skip("a locked photo through the library, the box and one video", "this computer has no such lock")
        return
    shoot = base / "Locked"
    for i in range(1, 4):
        photo(shoot / f"IMG_{i}.jpg", n=20 + i)
    os.chflags(shoot / "IMG_2.jpg", 0x2)
    try:
        run("vault.py", "ensure", env=env)
        code, text = run("vault.py", "add", shoot, "--copy", env=env)
        code2, text2, got = py("""
import vault, this_computer as t
v = vault.find()
out({p.name: t.locked_mark(p) for p in (v / "Photos").iterdir()})
""", env)
        check("vault.py add --copy with a photo locked in the camera: all three in, none locked, nothing half-made", code == 0 and got == {f"IMG_{i}.jpg": False for i in (1, 2, 3)}, text + str(got))
    finally:
        for p in list(shoot.iterdir()) + list(h.rglob("*")):
            if p.is_file():
                os.chflags(p, 0)


# ---------------------------------------------------------------- the review of Dec 24: P1, P3, P4, P6

def pages(env, port, *addresses):
    """The page server started for a moment on a port of its own: {address: (status, text)}; {} when it never came up."""
    import urllib.error
    import urllib.request
    p = start("posting_queue.py", "serve", "--port", port, env=dict(env, REMINDERS_BACKEND="none"))
    got = {}
    try:
        at = None
        url = Path(env["STUDIO_HOME"]) / "posting-url.txt"
        url.unlink() if url.exists() else None
        for _ in range(150):
            if p.poll() is not None:
                return {}
            if url.exists() and url.read_text(encoding="utf-8"):
                at = url.read_text(encoding="utf-8").rsplit("/", 1)[0]
                break
            time.sleep(0.1)
        for a in addresses:
            try:
                r = urllib.request.urlopen(at + a, timeout=60)
                got[a] = (r.status, r.read().decode("utf-8", "replace"))
            except urllib.error.HTTPError as e:
                got[a] = (e.code, e.read().decode("utf-8", "replace"))
            except OSError as e:
                got[a] = (0, repr(e))
    finally:
        p.terminate()
        p.wait()
    return got


def p1_assistant_folder_follows_its_drive(work):
    print("\nP1. The photo drive comes back under another name: the Assistant folder is found on it")
    base, home, env = world(work, "p1")
    disk = base / "drive"
    disk.mkdir()
    plug(base, (disk, "DISK-1"))
    run("studio_file.py", "set", "--drive", disk, env=env)
    h = content_home(disk, env)
    hand_kit(h)
    on_file = lambda: json.loads(rb(home / "studio.json"))["posts"]["home"]  # noqa: E731
    before = rb(home / "studio.json")
    ask = "import posts\nout([str(posts.home()), [k['folder'] for k in posts.kits(posts.home())]])"
    code, text, got = py(ask, env)
    check("an ordinary day: the path on file, and nothing is written", got == [str(h), ["2026-11-01 Fake beach"]] and rb(home / "studio.json") == before, text)
    # one made before this version: no note beside the place, only the photo drive's own ID in the settings
    sf = json.loads(before)
    if WINDOWS:     # there the place on the drive is read off the drive's LETTER, and a pretend drive is a folder without one
        skip("settings from before, found by the photo drive's letter: the note stays in for the rest", "no drive letters here")
    else:
        sf["posts"].pop("drive", None)
    (home / "studio.json").write_text(json.dumps(sf), encoding="utf-8")
    again = base / "drive 1"
    move(disk, again)
    plug(base, (again, "DISK-1"))
    now = again / "The Assistant"
    raw = rb(home / "studio.json")
    code, text, got = py(ask, env)
    check("renamed, settings from before: the post kits are there (before: none, \"check that its drive is plugged in\")",
          got == [str(now), ["2026-11-01 Fake beach"]], text)
    check("...a look writes nothing", rb(home / "studio.json") == raw)
    code, text = run("posts.py", "list", env=env)
    check("...from the chat too", code == 0 and "Fake beach" in text, text)
    photo(base / "Exports" / "Lake" / "L1.jpg", n=3)
    code, text = run("new_shoot.py", "make", base / "Exports" / "Lake", env=env)
    check("...and a new post kit is made in that same folder, with no second Assistant folder", code == 0 and len(list((now / "Your Content").iterdir())) == 2
          and assistant_folders(base) == ["drive 1/The Assistant"], text + str(assistant_folders(base)))
    run("studio_file.py", "set", "--drive", again, env=env)
    check("a change to the settings writes the place as it is called today", on_file() == str(now), on_file())
    # truly away, and another drive altogether under the name on file
    plug(base)
    move(again, base / "put by")
    code, text, got = py("import posts\nout(str(posts.home()))", env)
    check("truly away: still the path on file", got == str(now), text)
    (again / "The Assistant").mkdir(parents=True)
    shutil.rmtree(again)
    other = base / "drive 2"
    (other / "The Assistant" / "Your Content").mkdir(parents=True)
    plug(base, (other, "DISK-9"))
    code, text, got = py("import posts\nout(str(posts.home()))", env)
    check("another drive with an Assistant folder of its own is never taken for it", got == str(now), text)
    code, text = run("posts.py", "list", env=env)
    check("...the chat names the folder it does see and the way on", code != 0 and str(other / "The Assistant") in text and "posts.py setup --home" in text and "Traceback" not in text, text)


def p1a_a_replaced_drive(work):
    print("\nP1a. A new drive took the old one's place: the old one is never followed again. P1b. Two drives with one name")
    ask = "import posts\nout([str(posts.home()), [k['folder'] for k in posts.kits(posts.home())] if posts.home().is_dir() else None])"
    picks = {"set --drive": lambda at, env: run("studio_file.py", "set", "--drive", at, env=env),
             "the box": lambda at, env: py(f"import studio_file\nout(studio_file.set_backup_place({str(at)!r}, picked=True))", env),
             "the report": lambda at, env: py(f"import studio_file\nout(studio_file.use_next({str(at)!r}))", env)}
    for i, (label, pick) in enumerate(picks.items()):
        for both in (False, True):          # picked with only the new drive in, and with the old one in beside it
            base, home, env = world(work, f"p1a{i}{int(both)}")
            at = base / "Photos"
            at.mkdir()
            plug(base, (at, "A"))
            run("studio_file.py", "set", "--drive", at, env=env)
            hand_kit(content_home(at, env))
            old = base / "Old Photos"
            move(at, old)
            shutil.copytree(old, at)
            plug(base, (at, "B"), *([(old, "A")] if both else []))
            got = pick(at, env)
            sf = json.loads(rb(home / "studio.json"))
            check(f"{label}, {'both drives in' if both else 'the new one in'}: the new drive is the photo drive and the Assistant folder's",
                  got[0] == 0 and sf["drives"]["session_id"] == "B" and sf["posts"]["home"] == str(at / "The Assistant") and sf["posts"]["drive"]["id"] == "B", (got, sf))
            hand_kit(at / "The Assistant", folder="2026-12-01 New only")
            move(at, base / "put by")
            plug(base, (old, "A"))
            photo(base / "Exports" / "Dog" / "D1.jpg", n=4)
            was = rb(home / "studio.json")
            code, text = run("new_shoot.py", "make", base / "Exports" / "Dog", env=env)
            check("...only the old one in: a plain stop, nothing written on it or in the settings", code != 0 and "Check that its drive is plugged in" in text
                  and sorted(os.listdir(old / "The Assistant" / "Your Content")) == ["2026-11-01 Fake beach"] and rb(home / "studio.json") == was, text)
            move(base / "put by", at)
            plug(base, (at, "B"), (old, "A"))
            code, text, got = py(ask, env)
            check("...both back: the new one's post kits", got and got[0] == str(at / "The Assistant") and "2026-12-01 New only" in got[1], text)
    # the new drive is picked while it is still empty; the folder is copied over later, and only looked at since
    base, home, env = world(work, "p1ae")
    at, old = base / "Photos", base / "Old Photos"
    at.mkdir()
    plug(base, (at, "A"))
    run("studio_file.py", "set", "--drive", at, env=env)
    hand_kit(content_home(at, env))
    move(at, old)
    at.mkdir()
    plug(base, (at, "B"))
    run("studio_file.py", "set", "--drive", at, env=env)
    plug(base, (at, "B"), (old, "A"))
    code, text, got = py(ask, env)
    check("a new, empty drive picked: the Assistant folder is still found on the old one", got and got[0] == str(old / "The Assistant"), text)
    shutil.copytree(old / "The Assistant", at / "The Assistant")
    code, text, got = py(ask, env)
    check("...copied over: the new one's", got and got[0] == str(at / "The Assistant"), text)
    move(at, base / "put by")
    plug(base, (old, "A"))
    code, text, got = py(ask, env)
    check("...and with only the old one in, it is not followed back", got == [str(at / "The Assistant"), None], text)
    # P1b: the photo drive came back as "Photos 1", since another drive is called Photos and has an Assistant folder too
    base, home, env = world(work, "p1b")
    at, now = base / "Photos", base / "Photos 1"
    at.mkdir()
    plug(base, (at, "A"))
    run("studio_file.py", "set", "--drive", at, env=env)
    hand_kit(content_home(at, env))
    move(at, now)
    hand_kit(at / "The Assistant", folder="2020-01-01 Other drive")
    plug(base, (at, "B"), (now, "A"))
    was = rb(home / "studio.json")
    code, text, got = py(ask, env)
    check("two drives with one name: the post kits on the photo drive on file, as the backups", got == [str(now / "The Assistant"), ["2026-11-01 Fake beach"]] and rb(home / "studio.json") == was, text)
    photo(base / "Exports" / "Lake" / "L1.jpg", n=3)
    code, text = run("new_shoot.py", "make", base / "Exports" / "Lake", env=env)
    check("...a new post kit goes there, and nothing onto the other drive", code == 0 and len(os.listdir(now / "The Assistant" / "Your Content")) == 2
          and os.listdir(at / "The Assistant" / "Your Content") == ["2020-01-01 Other drive"], text)
    py("import studio_file\nout(studio_file.follow_drive())", env)
    code, text, got = py(ask, env)
    check("...also once a backup has followed the drive", got and got[0] == str(now / "The Assistant"), text)
    plug(base, (at, "B"))
    move(now, base / "away")
    code, text, got = py(ask, env)
    check("...with the photo drive out: the folder at the path on file, as ever", got and got[0] == str(at / "The Assistant"), text)


def p1c_a_look_never_moves_the_note(work):
    print("\nP1c. The other drive with the same name is in by itself and only looked at: the photo drive stays the post kits' drive")
    ask = "import posts\nh = posts.home()\nout([str(h), [k['folder'] for k in posts.kits(h)] if h.is_dir() else None])"
    looks = {"kit.py show": ("kit.py", "show", "2020-01-01 B shoot"), "posts.py list": ("posts.py", "list")}
    for i, (label, look) in enumerate(looks.items()):
        for older in (False,) if WINDOWS else (False, True):    # and with settings from before there was a note (a PC reads those by the drive's letter: none here)
            base, home, env = world(work, f"p1c{i}{int(older)}")
            at, one = base / "My Passport", base / "My Passport 1"
            at.mkdir()
            plug(base, (at, "A"))
            run("studio_file.py", "set", "--drive", at, env=env)
            hand_kit(content_home(at, env), folder="2026-11-01 A shoot")
            f = home / "studio.json"
            if older:
                sf = json.loads(rb(f))
                sf["posts"].pop("drive", None)
                f.write_text(json.dumps(sf), encoding="utf-8")
            move(at, base / "shelf")
            hand_kit(at / "The Assistant", folder="2020-01-01 B shoot")
            plug(base, (at, "B"))
            code, text = run(*look, env=env)
            sf = json.loads(rb(f))
            tag = label + (", settings from before" if older else "")
            check(f"{tag}: the other drive's post kits are shown, as ever, and the note stays the photo drive's",
                  code == 0 and "B shoot" in text and sf["posts"]["drive"]["id"] == "A" == sf["drives"]["session_id"], (sf["posts"], text))
            move(base / "shelf", one)
            plug(base, (at, "B"), (one, "A"))
            code, text, got = py(ask, env)
            check("...both in: the photo drive's post kits", got == [str(one / "The Assistant"), ["2026-11-01 A shoot"]], text)
            photo(base / "Exports" / "Lake" / "L1.jpg", n=3)
            code, text = run("new_shoot.py", "make", base / "Exports" / "Lake", env=env)
            check("...a new shoot lands on the photo drive, not the other", code == 0 and len(os.listdir(one / "The Assistant" / "Your Content")) == 2
                  and os.listdir(at / "The Assistant" / "Your Content") == ["2020-01-01 B shoot"], text)
            move(at, base / "shelf")
            plug(base, (one, "A"))
            code, text, got = py(ask, env)
            check("...the other one out: the photo drive is found under its new name", got and got[0] == str(one / "The Assistant") and "2026-11-01 A shoot" in (got[1] or []), text)
    # saying "that folder is mine" (posts.py setup --home) while only the other drive is in is a choice, not a look
    base, home, env = world(work, "p1c-chosen")
    at = base / "My Passport"
    at.mkdir()
    plug(base, (at, "A"))
    run("studio_file.py", "set", "--drive", at, env=env)
    content_home(at, env)
    move(at, base / "shelf")
    hand_kit(at / "The Assistant", folder="2020-01-01 B shoot")
    plug(base, (at, "B"))
    code, text = run("posts.py", "setup", "--home", at / "The Assistant", env=env)
    check("posts.py setup --home on the other drive: the note is that drive's, as before", code == 0 and json.loads(rb(home / "studio.json"))["posts"]["drive"]["id"] == "B", text)


def p1c2_the_folder_they_picked(work):
    print("\nP1c, picked. Both drives with one name are in, and the Assistant folder is picked on the one that isn't the photo drive")
    base, home, env = world(work, "p1c-both")
    at, one = base / "My Passport", base / "My Passport 1"
    at.mkdir()
    plug(base, (at, "A"))
    run("studio_file.py", "set", "--drive", at, env=env)
    hand_kit(content_home(at, env), folder="2026-11-01 A shoot")
    move(at, one)
    at.mkdir()
    plug(base, (at, "B"), (one, "A"))
    f = home / "studio.json"
    code, text = run("posts.py", "setup", "--home", at / "The Assistant", "--another", env=env)
    check("posts.py setup --home with both in: the note is the picked folder's drive (before: the photo drive's)",
          code == 0 and json.loads(rb(f))["posts"]["drive"]["id"] == "B" and json.loads(rb(f))["drives"]["session_id"] == "A", (rb(f), text))
    on = lambda d: sorted(os.listdir(d / "The Assistant" / "Your Content"))  # noqa: E731
    photo(base / "Exports" / "Lake" / "L1.jpg", n=3)
    code, text = run("new_shoot.py", "make", base / "Exports" / "Lake", env=env)
    check("...a new shoot lands in the folder they picked, and nothing on the other", code == 0 and len(on(at)) == 1 and on(one) == ["2026-11-01 A shoot"], text)
    # plugged in the other way round: the photo drive, with a folder of its own, has the name on file now
    move(at, base / "t")
    move(one, at)
    move(base / "t", one)
    plug(base, (at, "A"), (one, "B"))
    photo(base / "Exports" / "Dog" / "D1.jpg", n=4)
    code, text = run("new_shoot.py", "make", base / "Exports" / "Dog", env=env)
    check("...plugged in the other way round: still the folder they picked", code == 0 and len(on(one)) == 2 and on(at) == ["2026-11-01 A shoot"], text)
    py("import studio_file\nout(studio_file.learn_drive_facts())", env)
    check("...a backup leaves that as it is", json.loads(rb(f))["posts"]["drive"]["id"] == "B", rb(f))
    move(at, base / "away")
    plug(base, (one, "B"))
    code, text = run("posts.py", "list", env=env)
    check("...and with only that drive in, under its other name: found", code == 0 and "Lake" in text and "Dog" in text, text)

    # studio_file.py adopt ("this Assistant folder is mine") goes the same way
    base, home, env = world(work, "p1c-adopt")
    at, one = base / "My Passport", base / "My Passport 1"
    at.mkdir()
    plug(base, (at, "A"))
    run("studio_file.py", "set", "--drive", at, env=env)
    (at / "The Assistant" / "Your Content").mkdir(parents=True)
    move(at, one)
    hand_kit(at / "The Assistant", folder="2020-01-01 B shoot")
    (at / "The Assistant" / "Drop a shoot here").mkdir(exist_ok=True)
    plug(base, (at, "B"), (one, "A"))
    code, text = run("studio_file.py", "adopt", "--home", at / "The Assistant", env=env)
    sf = json.loads(rb(home / "studio.json"))
    check("studio_file.py adopt --home, the same: the note is the adopted folder's drive", code == 0 and ((sf.get("posts") or {}).get("drive") or {}).get("id") == "B", (sf, text))

    # picking a new photo drive afterwards ends it: the Assistant folder goes with the photo drive again
    base, home, env = world(work, "p1c-later")
    at = base / "My Passport"
    at.mkdir()
    plug(base, (at, "A"))
    run("studio_file.py", "set", "--drive", at, env=env)
    move(at, base / "shelf")
    at.mkdir()
    plug(base, (at, "B"))
    run("posts.py", "setup", "--home", at / "The Assistant", "--another", env=env)
    move(at, base / "put by")
    (at / "The Assistant" / "Your Content").mkdir(parents=True)
    plug(base, (at, "N"))
    run("studio_file.py", "set", "--drive", at, env=env)
    sf = json.loads(rb(home / "studio.json"))
    check("a new photo drive picked later, with the folder on it: the note is that drive's", sf["drives"]["session_id"] == "N" == sf["posts"]["drive"]["id"], sf)


def p1d_who_may_move_the_note(work):
    print("\nP1d. The Assistant folder's drive isn't the photo drive; a backup; and a drive picked while the drives are being asked")
    # the post kits on A, the photos on C; another "My Passport" with an Assistant folder of its own is in by itself
    base, home, env = world(work, "p1d")
    at, one, c = base / "My Passport", base / "My Passport 1", base / "Photo drive"
    at.mkdir()
    c.mkdir()
    plug(base, (at, "A"), (c, "C"))
    run("studio_file.py", "set", "--drive", c, env=env)
    hand_kit(content_home(at, env), folder="2026-11-01 A shoot")
    f = home / "studio.json"
    move(at, base / "shelf")
    hand_kit(at / "The Assistant", folder="2020-01-01 B shoot")
    plug(base, (at, "B"), (c, "C"))
    was = rb(f)
    code, text = run("posts.py", "list", env=env)
    check("a look with only the other one in: shown, and nothing written", code == 0 and "B shoot" in text and rb(f) == was, text)
    code, text, got = py("import studio_file\nstudio_file.learn_drive_facts()\nout(studio_file.load()['posts']['drive']['id'])", env)
    check("...nor by a backup: nobody picked that drive", got == "A", text)
    move(at, base / "put by")
    move(base / "shelf", one)
    plug(base, (one, "A"), (c, "C"))
    code, text = run("posts.py", "list", env=env)
    check("...theirs back under another name: found", code == 0 and "A shoot" in text and json.loads(rb(f))["posts"]["home"] == str(one / "The Assistant"), text)

    # a new drive picked while it was empty, the Assistant folder copied over since: the note is that drive's from the
    # next step on, with the old one still plugged in too; so it holds when the two are plugged in the other way round
    steps = {"a chat command": lambda env: run("posts.py", "list", env=env),
             "a backup": lambda env: py("import studio_file\nout(studio_file.learn_drive_facts())", env)}
    for i, (label, step) in enumerate(steps.items()):
        for both in (False, True):
            base, home, env = world(work, f"p1d-new{i}{int(both)}")
            at, one = base / "Photos", base / "Photos 1"
            at.mkdir()
            plug(base, (at, "A"))
            run("studio_file.py", "set", "--drive", at, env=env)
            hand_kit(content_home(at, env), folder="2026-11-01 Beach")
            move(at, one)
            at.mkdir()
            plug(base, (at, "B"))
            run("studio_file.py", "set", "--drive", at, env=env)
            shutil.copytree(one / "The Assistant", at / "The Assistant")
            hand_kit(at / "The Assistant", folder="2026-12-01 Lake")
            f = home / "studio.json"
            plug(base, (at, "B"), *([(one, "A")] if both else []))
            step(env)
            got = json.loads(rb(f))["posts"]["drive"]["id"]
            check(f"the new photo drive has the folder too, {label} with {'the old one still in' if both else 'only it in'}: the note is that drive's now", got == "B", got)
            was = rb(f)
            step(env)
            check("...and the same step again writes nothing", rb(f) == was)
            move(at, base / "t")
            move(one, at)
            move(base / "t", one)
            plug(base, (at, "A"), (one, "B"))
            photo(base / "Exports" / "Dog" / "D1.jpg", n=4)
            code, text = run("new_shoot.py", "make", base / "Exports" / "Dog", env=env)
            on = lambda d: sorted(os.listdir(d / "The Assistant" / "Your Content"))  # noqa: E731
            check("...plugged in the other way round: a new shoot lands on the photo drive, and nothing on the old one",
                  code == 0 and len(on(one)) == 3 and "2026-12-01 Lake" in on(one) and on(at) == ["2026-11-01 Beach"], (text, on(one), on(at)))
            move(at, base / "away")
            plug(base, (one, "B"))
            code, text = run("posts.py", "list", env=env)
            check("...only the photo drive in, under its other name: its post kits, no stop", code == 0 and "2026-12-01 Lake" in text, text)

    # the drives take a while to answer, and in those moments they pick another drive on a page
    base, home, env = world(work, "p1d-pick")
    at, new = base / "Photos", base / "New"
    at.mkdir()
    new.mkdir()
    plug(base, (at, "A"), (new, "N"))
    run("studio_file.py", "set", "--drive", at, env=env)
    hand_kit(content_home(at, env))
    f = home / "studio.json"
    sf = json.loads(rb(f))
    sf["posts"].pop("drive", None)              # the first look after the update: there is a note to save
    f.write_text(json.dumps(sf), encoding="utf-8")
    code, text, got = py(f"""
import subprocess, studio_file, where
real = where.drive_note
def slow(p):
    if not slow.done:
        slow.done = True
        r = subprocess.run([sys.executable, {str(SCRIPTS / "studio_file.py")!r}, "set", "--drive", {str(new)!r}], capture_output=True)
        assert r.returncode == 0, r.stderr
        slow.picked = json.loads(studio_file.JSON.read_bytes())["drives"]
    return real(p)
slow.done, slow.picked = False, None
where.drive_note = slow
studio_file.learn_home_facts()
d = studio_file.load()["drives"]
out([slow.done, d["session"], d == slow.picked, d.get("session_id")])
""", env)
    # the drives on file are, fact for fact, what the pick itself saved. Which ID that is: a PC knows a drive by its LETTER,
    # and both pretend drives are folders on C:, so there the pick saves the first one's, "A" (two real drives never share one)
    check("a drive picked while a look is asking about the drives stays picked", got == [True, str(new), True, "A" if WINDOWS else "N"], text)
    if WINDOWS:
        return skip("...and the next look saves the note, and only that", "settings without a note go by the drive's letter there; no drive letters here")
    run("posts.py", "list", env=env)
    check("...and the next look saves the note, and only that", json.loads(rb(f))["posts"].get("drive", {}).get("id") == "A" and json.loads(rb(f))["drives"]["session"] == str(new), rb(f))


def p1e_picked_on_b_worked_on_a(work):
    print("\nP1e. The Assistant folder was picked on a second drive with the photo drive's name; then a day with only the photo drive in")
    on = lambda d: sorted(os.listdir(d / "The Assistant" / "Your Content"))  # noqa: E731

    def picked(name, called=("My Passport", "My Passport 1")):
        """The photo drive is A. The Assistant folder is picked on B, which has A's place that day; A is `one`."""
        base, home, env = world(work, name)
        at, one = base / called[0], base / called[1]
        at.mkdir()
        plug(base, (at, "A"))
        run("studio_file.py", "set", "--drive", at, env=env)
        move(at, one)
        at.mkdir()
        plug(base, (at, "B"), (one, "A"))
        run("posts.py", "setup", "--home", at / "The Assistant", "--another", env=env)
        hand_kit(at / "The Assistant", folder="2026-11-01 Lake")
        for n, k in (("Dog", 4), ("Cat", 7)):
            photo(base / "Exports" / n / "L1.jpg", n=k)
        return base, home, env, at, one

    def only_a(base, at, one):
        """They copied the folder to A, and only A is plugged in, under the name on file."""
        shutil.copytree(at / "The Assistant", one / "The Assistant")
        move(at, base / "B put by")
        move(one, at)
        plug(base, (at, "A"))

    # the photo drive becomes B and later A again: the pick on B, long over, never comes back to life
    base, home, env, at, one = picked("p1e-back")
    f = home / "studio.json"
    run("studio_file.py", "set", "--drive", at, env=env)
    sf = json.loads(rb(f))
    check("the drive they picked becomes the photo drive: nothing is kept apart any more",
          sf["drives"]["session_id"] == "B" == sf["posts"]["drive"]["id"] and "apart" not in sf["posts"], sf["posts"])
    only_a(base, at, one)
    run("studio_file.py", "set", "--drive", at, env=env)
    code, text = run("new_shoot.py", "make", base / "Exports" / "Dog", env=env)
    check("...A is the photo drive again: a new shoot lands on it", code == 0 and len(on(at)) == 2, text)
    move(base / "B put by", one)
    plug(base, (at, "A"), (one, "B"))
    code, text = run("new_shoot.py", "make", base / "Exports" / "Cat", env=env)
    sf = json.loads(rb(f))
    check("...and with B in too, still on A: everything is there, and nothing new on B",
          code == 0 and len(on(at)) == 3 and on(one) == ["2026-11-01 Lake"] and sf["posts"]["drive"]["id"] == "A" and "apart" not in sf["posts"], (text, on(at), on(one)))

    # picked on B, and only A in: a step that would write stops, a look looks
    base, home, env, at, one = picked("p1e-stop")
    f = home / "studio.json"
    only_a(base, at, one)
    was, tree = rb(f), tree_of(at)
    line = "Your Assistant folder isn't there right now. It is on a drive called My Passport that isn't plugged in."
    writers = {"new_shoot.py make": ("new_shoot.py", "make", base / "Exports" / "Dog"),
               "posts.py bring": ("posts.py", "bring", base / "Exports" / "Dog"),
               "kit.py start": ("kit.py", "start", "--folder", base / "Exports" / "Dog")}
    for label, args in writers.items():
        code, text = run(*args, env=env)
        check(f"only the photo drive in, {label}: stops in plain words (before: made on it without a word)", code != 0 and line in text and "Traceback" not in text, text)
    code, text = run("posts.py", "bring", base / "Exports" / "Dog", env=env)
    check("...the chat gets the way on", f'posts.py setup --home "{at / "The Assistant"}"' in text, text)
    code, text, got = py("""
import new_kit_box, new_shoot, single_posts, vault
said = []
for ask in (new_shoot.where_home, new_shoot.ensure_home, single_posts._home_there, vault.ensure):
    try:
        ask()
        said.append("no stop")
    except (new_shoot.Trouble, single_posts.Trouble, vault.Trouble) as t:
        said.append(str(t))
out(said)
""", env)
    check("...the pages' own ways in (a new post kit, a single post, Your library) stop on the same line", bool(got) and all(x.startswith(line) for x in got), (got, text))
    check("...nothing was made on that drive, and the settings are as they were", tree_of(at) == tree and rb(f) == was)
    code, text = run("posts.py", "list", env=env)
    code2, text2, got = py("import home_base, post_kits, posts\nout([str(posts.home()), [k['folder'] for k in home_base.kits()], [k['folder'] for k in post_kits.data()['kits']]])", env)
    check("...a look still answers (the list, the home page's and the post kits page's), and writes nothing",
          code == 0 and "2026-11-01 Lake" in text and got == [str(at / "The Assistant"), ["2026-11-01 Lake"], ["2026-11-01 Lake"]]
          and tree_of(at) == tree and rb(f) == was, (text, text2))
    # an ID that can't be read is "can't tell", which never stops
    plug(base, (at, None))
    code, text = run("posts.py", "bring", base / "Exports" / "Cat", env=env)
    check("...a drive whose ID can't be read never stops anything", code == 0, text)

    # ...and the same with a library and a Single posts kit already in the folder they copied over
    base, home, env, at, one = picked("p1e-there")
    code, text, got = py("import single_posts, vault\nout([vault.ensure()[0].name, single_posts.standing_kit().name])", env)
    check("a library and a Single posts kit made on the drive they picked", got == ["My vault", "Single posts"], (got, text))
    only_a(base, at, one)
    was, tree = rb(f := home / "studio.json"), tree_of(at)
    for label, args in {"vault.py add": ("vault.py", "add", base / "Exports" / "Dog"),
                        "vault.py add --copy": ("vault.py", "add", base / "Exports" / "Dog", "--copy"),
                        "vault.py point": ("vault.py", "point", base / "Exports" / "Dog" / "L1.jpg"),
                        "single post box": ("new_kit_box.py", "single", "photos", base / "Exports" / "Dog" / "L1.jpg")}.items():
        code, text = run(*args, env=env)
        check(f"only the photo drive in, {label} with those already there: stops in plain words", code != 0 and line in text and "Traceback" not in text, text)
    code, text, got = py("""
import single_ideas, single_posts, vault
said = []
for ask in (vault.ensure, single_posts.standing_kit, lambda: single_posts.standing_kit("carousel"), lambda: single_posts.make_empty("photos")):
    try:
        ask()
        said.append("no stop")
    except (single_posts.Trouble, vault.Trouble) as t:
        said.append(str(t))
b, why = single_ideas.save_batch({"asked": "", "ideas": [{"kind": "photos", "title": "Dog", "photos": []}]})
said.append(why if b is None else "saved")
out(said)
""", env)
    check("...the library, a new single post and saved single post ideas stop on the same line", bool(got) and all(x.startswith(line) for x in got), (got, text))
    code, text, got = py("""
import io
from types import SimpleNamespace
import arrange, single_ideas, this_computer, vault_page
sent, asked = [], []
arrange.guard = lambda *a, **k: None
vault_page._cross_site = lambda h: False
vault_page._send = lambda h, d, status=200: sent.append(d)
this_computer.pick_folder = lambda *a, **k: (asked.append(1), (None, "cancelled"))[1]
vault_page.handle_post(SimpleNamespace(headers={"Content-Length": "2"}, rfile=io.BytesIO(b"{}")), "/vault-add", {})
single_ideas._kit_unmade = lambda **k: [{"key": "k:2026-11-01 Lake/i1"}]
out([sent, asked, single_ideas.set_state("k:2026-11-01 Lake/i1", "archived")])
""", env)
    check("...+ Add to my library says so before it asks for a folder, and a post kit idea's Archive says why",
          bool(got) and got[0][0]["words"].startswith(line) and got[1] == [] and got[2][1]["words"].startswith(line), (got, text))
    check("...nothing on that drive changed, nor the settings", tree_of(at) == tree and rb(f) == was)
    code, text, got = py("import library_page, single_posts, vault\nout([vault.find().name, single_posts.standing_kit(make=False).name, bool(library_page.data().get('none')), library_page.ensured() is None])", env)
    check("...a look still shows the library and the single posts", got == ["My vault", "Single posts", False, True], (got, text))
    move(base / "B put by", one)
    plug(base, (at, "A"), (one, "B"))
    code, text = run("vault.py", "add", base / "Exports" / "Dog", env=env)
    code2, text2, got = py("import single_posts, vault\nout([str(vault.ensure()[0]), str(single_posts.standing_kit())])", env)
    check("...the picked drive in again: the add goes to its own library, and not to the other drive's",
          code == 0 and got == [str(one / "The Assistant" / "Your Content" / n) for n in ("My vault", "Single posts")]
          and [(d / "The Assistant" / "Your Content" / "My vault" / ".kit" / "vault-points.json").is_file() for d in (one, at)] == [True, False], (text, got, text2))

    # their yes to the folder on this drive: either command puts the note on it
    heals = {"posts.py setup --home": ("posts.py", "setup", "--home"), "studio_file.py adopt --home": ("studio_file.py", "adopt", "--home")}
    for i, (label, cmd) in enumerate(heals.items()):
        base, home, env, at, one = picked(f"p1e-heal{i}")
        only_a(base, at, one)
        code, text = run(*cmd, at / "The Assistant", env=env)
        p = json.loads(rb(home / "studio.json"))["posts"]
        check(f"{label} on this drive's folder: the note is this drive's", code == 0 and p["drive"]["id"] == "A" and "apart" not in p, (p, text))
        code, text = run("new_shoot.py", "make", base / "Exports" / "Dog", env=env)
        move(base / "B put by", one)
        plug(base, (at, "A"), (one, "B"))
        code2, text2 = run("new_shoot.py", "make", base / "Exports" / "Cat", env=env)
        check("...new shoots land there, with the other one back in too", code == 0 == code2 and len(on(at)) == 3 and on(one) == ["2026-11-01 Lake"], (text, text2))
        was = rb(home / "studio.json")
        code, text = run("studio_file.py", "adopt", "--home", at / "The Assistant", env=env)
        check("...said again: the same, and nothing written", code == 0 and text.startswith("SAME") and rb(home / "studio.json") == was, text)

    # an ordinary day: the Assistant folder on a second drive with a name of its own
    base, home, env = world(work, "p1e-ordinary")
    a, b = base / "Big Kahuna", base / "Travel"
    a.mkdir()
    b.mkdir()
    plug(base, (a, "A"), (b, "B"))
    run("studio_file.py", "set", "--drive", a, env=env)
    run("posts.py", "setup", "--home", b / "The Assistant", "--another", env=env)
    for n, k in (("Dog", 4), ("Cat", 7)):
        photo(base / "Exports" / n / "L1.jpg", n=k)
    code, text = run("new_shoot.py", "make", base / "Exports" / "Dog", env=env)
    plug(base, (b, "B"))
    code2, text2 = run("new_shoot.py", "make", base / "Exports" / "Cat", env=env)
    check("an ordinary day, two drives with names of their own: no stop, with both in or only the picked one", code == 0 == code2 and len(on(b)) == 2, (text, text2))
    move(b, base / "put by")
    plug(base, (a, "A"))
    code, text = run("posts.py", "bring", base / "Exports" / "Dog", env=env)
    check("...the picked one out: the line it always was", code == 2 and "should be at" in text and "It is on a drive called" not in text, text)


def p3_kit_record_unreadable(work):
    print("\nP3. A post kit whose own record can't be read: a plain line and a way on, never a Python error")
    base, home, env = world(work, "p3")
    h = content_home(base, env)
    kit = hand_kit(h)
    f = kit / ".kit" / "kit.json"
    good = rb(f)
    asks = (("kit.py", "show", kit.name), ("reel_page.py", "show", kit.name), ("posting_queue.py", "add", "--kit", kit.name),
            ("design.py", "open", kit.name), ("design.py", "show", kit.name), ("arrange.py", "open", kit.name, "--piece", "carousel"),
            ("arrange.py", "apply", kit.name, "--piece", "carousel"), ("kit.py", "rename", kit.name, "--to", "Zed"))
    line = 'The record of "2026-11-01 Fake beach" is damaged, so I stopped there.'
    f.write_bytes(good[: len(good) // 2])
    cut = rb(f)
    for a in asks:
        code, text = run(*a, env=env)
        check(f"damaged, `{a[0]} {a[1]}`: the plain line and the way on, no traceback", code == 1 and line in text and "kit.py mend" in text and "a reel made from the chat" in text and "refused" not in text and "Traceback" not in text and rb(f) == cut, text)
    at = "?kit=" + kit.name.replace(" ", "%20")
    got = pages(env, 9861, "/reel.html" + at + "&kind=photos", "/design-state" + at, "/design.html" + at, "/design.html" + at + "&kind=stories",
                "/arrange.html" + at + "&piece=carousel", "/content/" + kit.name.replace(" ", "%20") + "/Post%20kit.html")
    check("...the reel page, the designer, the picker and the post kit's page say it too (before: nothing about the record)", len(got) == 6 and all("is damaged, so I stopped there" in x[1] and "Is the drive plugged in" not in x[1] for x in got.values()), {k: (v[0], v[1][-300:]) for k, v in got.items()})
    if not WINDOWS and os.geteuid() != 0:
        os.chmod(f, 0)
        code, text = run("kit.py", "show", kit.name, env=env)
        code2, text2 = run("kit.py", "mend", kit.name, env=env)
        os.chmod(f, 0o644)
        check("it won't open just now: try again, and mend leaves it alone", code == 1 and code2 == 1 and "couldn't be opened just now" in text and "Traceback" not in text + text2 and rb(f) == cut, text + text2)
    before = {p.relative_to(kit).as_posix(): rb(p) for p in kit.rglob("*") if p.is_file()}
    code, text = run("kit.py", "mend", kit.name, env=env)
    after_ = {p.relative_to(kit).as_posix(): rb(p) for p in kit.rglob("*") if p.is_file()}
    rec = json.loads(rb(f) or b"{}")
    check("mend: a record that reads, with its photos", code == 0 and rec.get("name") == "Fake beach" and rec.get("date") == "2026-11-01" and len(rec.get("photos") or []) == 8, text + str(rec))
    check("...and says a reel made from the chat may show as not made", "A reel made from the chat may show as not made" in text and "its reels" not in text, text)
    check("...the damaged bytes kept, and nothing else changed", cut in [v for k, v in after_.items() if ".damaged-" in k]
          and all(after_.get(k) == v for k, v in before.items() if k != ".kit/kit.json"), sorted(after_))
    code, text = run("kit.py", "show", kit.name, env=env)
    was = rb(f)
    code2, text2 = run("kit.py", "mend", kit.name, env=env)
    check("the post kit answers again; mend a second time changes nothing", code == 0 and code2 == 0 and rb(f) == was, text + text2)
    # from the second save on there is a version before
    f.write_bytes(good)
    py(f"""
import kit
kit.update_rec(Path({str(kit)!r}), lambda r: r.__setitem__("numbered", 8))
""", env)
    check("an ordinary save: the same bytes as ever, and the version before beside it", rb(f) == saved(dict(json.loads(good), numbered=8))
          and rb(kit / ".kit" / "kit.prev.json") == good)
    f.write_bytes(b'{"name": "Fa')
    code, text = run("kit.py", "show", kit.name, env=env)
    check("damaged with a version before: it opens from that one", code == 0 and "Fake" in text, text)
    # gone altogether: mend says what is true, and writes one
    f.unlink()
    code, text = run("kit.py", "mend", kit.name, env=env)
    check("gone beside a version before: put back, and no word of a damaged one", code == 0 and "was missing. Put it back" in text and "damaged" not in text and json.loads(rb(f) or b"{}").get("name") == "Fake beach", text)
    f.unlink()
    (kit / ".kit" / "kit.prev.json").unlink()
    code, text = run("kit.py", "mend", kit.name, env=env)
    check("gone with none before: a fresh one is written, and that is what is said (before: it \"reads fine\")", code == 0 and "was missing, so a fresh one was written" in text
          and "reads fine" not in text and "doesn't know the day" not in text and json.loads(rb(f) or b"{}").get("date") == "2026-11-01", text)
    (h / "Your Content" / "Just a folder" / ".kit").mkdir(parents=True)
    code, text = run("kit.py", "mend", "Just a folder", env=env)
    check("a folder with nothing of a post kit in it: said, and nothing is written", "Nothing was changed." in text and "reads fine" not in text and not list((h / "Your Content" / "Just a folder" / ".kit").glob("*.json")), text)
    # a folder named their own way: the day comes from the photos, else it is said that it isn't known
    own = hand_kit(h, folder="Smith Family - 11.01.26", name="Smith Family")
    g = own / ".kit" / "kit.json"
    g.write_bytes(rb(g)[:50])
    code, text = run("kit.py", "mend", own.name, env=env)
    check("a folder named their own way: the shoot's day is read from its photos (before: listed as today's)", code == 0 and json.loads(rb(g)).get("date") == "2026-11-01" and "doesn't know the day" not in text, text + str(rb(g)))
    for p in (own / "Photos").iterdir():
        p.unlink()
    for p in (own / ".kit").glob("kit.prev*"):
        p.unlink()
    g.write_bytes(rb(g)[:50])
    code, text = run("kit.py", "mend", own.name, env=env)
    check("...and with no photo to read it from, mend says so", code == 0 and json.loads(rb(g)).get("date") is None and "doesn't know the day of the shoot either" in text, text)


def p4_posting_queue_damaged(work):
    print("\nP4. The posting queue can't be read: the hello still comes, and there is a version before")
    base, home, env = world(work, "p4")
    h = content_home(base, env)
    kit = hand_kit(h)
    f = home / "posting.json"
    run("posting_queue.py", "add", "--kit", kit.name, env=env)
    q1 = rb(f)
    code, text = run("home.py", "hello", env=env)
    check("an ordinary hello says nothing of it", code == 0 and "posting_queue" not in text, text)
    run("posting_queue.py", "interval", "3 a week", env=env)
    q2 = rb(f)
    check("a save keeps the version before, and writes what it always wrote", q1 != q2 and rb(home / "posting.prev.json") == q1
          and q2 == saved(json.loads(q2)))
    f.write_bytes(q2[:40])
    code, text = run("posting_queue.py", "list", env=env)
    check("damaged: the version before is used, and that is said", code == 0 and "Not started" in text and "just before it is being used" in text and rb(f) == q2[:40], text)
    code, text = run("posting_queue.py", "interval", "2 a week", env=env)
    kept = [rb(p) for p in home.glob("posting.json.damaged-*")] + [rb(p) for p in home.glob("*damaged-*")]
    check("...the next change puts it right and keeps the damaged one", code == 0 and len(json.loads(rb(f))["pieces"]) == 2 and q2[:40] in kept, text + str(sorted(os.listdir(home))))
    (home / "posting.prev.json").unlink()
    f.write_bytes(q2[:40])
    code, text = run("home.py", "hello", "--mark", env=env)
    check("damaged with none before: the hello comes, with the plain line (before: STOP and no hello)", code == 0 and '"stage"' in text and "The posting queue can't be read right now" in text, text)
    code, text = run("posting_queue.py", "list", env=env)
    check("...a command stops, changes nothing and gives the way on", code == 1 and "could not be read. Nothing changed." in text and "set-aside" in text and rb(f) == q2[:40], text)
    got = pages(env, 9871, "/home", "/calendar", "/calendar-state")
    check("...every page still opens (before: the page server would not start)", len(got) == 3 and got["/home"][0] == 200 and got["/calendar"][0] == 200, {k: (v[0], v[1][:200]) for k, v in got.items()})
    check("...and the calendar and the home page say why it is empty", "The posting queue can" in got.get("/home", (0, ""))[1] and "The posting queue can" in got.get("/calendar", (0, ""))[1])
    if not WINDOWS and os.geteuid() != 0:
        os.chmod(f, 0)
        code, text = run("posting_queue.py", "list", env=env)
        code2, text2 = run("posting_queue.py", "set-aside", env=env)
        os.chmod(f, 0o644)
        check("it won't open just now: try again, and set-aside leaves it alone", code == 1 and "Traceback" not in text + text2 and rb(f) == q2[:40], text + text2)
    code, text = run("posting_queue.py", "set-aside", env=env)
    check("set-aside, on their yes: kept beside it, never deleted, and the queue starts again", code == 0 and not f.exists() and q2[:40] in [rb(p) for p in home.glob("*damaged-*")], text)
    code, text = run("posting_queue.py", "add", "--kit", kit.name, env=env)
    check("...a post goes in", code == 0 and len(json.loads(rb(f))["pieces"]) == 2, text)


def p6_away_is_not_nothing(work):
    print("\nP6. The drive with the Assistant folder is out: the chat never says there is nothing")
    base, home, env = world(work, "p6")
    disk = base / "drive"
    disk.mkdir()
    plug(base, (disk, "DISK-1"))
    content_home(disk, env)
    asks = ((("single_posts.py", "list"), "No single posts yet."), (("new_kit_box.py", "finish"), "Nothing was cut off."), (("vault.py", "show"), "NO VAULT: there is no vault yet."))
    for a, none in asks:
        code, text = run(*a, env=env)
        check(f"plugged in, `{' '.join(a)}`: as ever", none in text, text)
    plug(base)
    os.rename(disk, base / "put by")
    for a, none in asks:
        code, text = run(*a, env=env)
        check(f"away, `{' '.join(a)}`: says the drive is what is missing", code != 0 and none not in text and "Check that its drive is plugged in" in text, text)


def main():
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    groups = [n42_queue_one_at_a_time, n33_kit_record_writers, n29_records_never_read_as_empty, d24_leftover_partial,
              d23_cut_off_sort, d1_clear_only_when_true,
              t45_names_in_other_capitals, n31_cut_off_sort_keeps_the_record, t10_same_folder_other_photos,
              t46_photo_numbers_never_start_again, t47_cut_off_make_posts, t48_your_content_renamed,
              n28_flushed_before_done, n30_theirs_set_aside, n32_killed_bring_carries_on, n43_one_backup_two_spellings,
              n44_look_only_looks,
              d4_never_on_a_card, d13_only_in_icloud, t2_t28_marks_stay_behind, t6_drive_under_another_name,
              t16_no_second_assistant_folder, t20_settings_that_cant_be_read, t22_own_disk_full, t49_follow_settle,
              t51_a_dead_job_reads_as_dead, n16_rename_the_queue_never_heard,
              r_settle_same_day_name, r_sort_and_look_at_once, r_cut_off_new_shoot, r_shut_folder, r_canva_cut_off,
              r_record_before_done, r_bring_other_photos, r_small_ones,
              p1_assistant_folder_follows_its_drive, p1a_a_replaced_drive, p1c_a_look_never_moves_the_note, p1c2_the_folder_they_picked, p1d_who_may_move_the_note, p1e_picked_on_b_worked_on_a, p3_kit_record_unreadable, p4_posting_queue_damaged, p6_away_is_not_nothing,
              j_settle, j_rename, j_night, j_media, j_copies]
    work = Path(tempfile.mkdtemp(prefix="drive-safety-kits-")).resolve()
    try:
        for g in groups:
            if only and g.__name__ not in only.split(","):
                continue
            try:
                g(work)
            except Exception as e:  # noqa: BLE001  (one group that dies is a failure, and the others still run)
                import traceback
                check(f"{g.__name__} ran to its end", False, traceback.format_exc() or repr(e))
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
