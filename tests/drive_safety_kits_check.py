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
    ap.write_bytes(whole[: len(whole) // 2])
    (kit / ".kit" / "arrange.prev.json").write_bytes(prev[: len(prev) // 2])
    cut = ap.read_bytes()
    code, text, got = py(code_, env, kit.name, "[[2, 1]]")
    check("the order and its version before both unreadable: the picker says 'not now' (a Busy), and nothing is saved over it",
          (got or {}).get("raised") == ["Unreadable", True] and ap.read_bytes() == cut, text)
    code, text = run("arrange.py", "earlier", "Fake beach", "--piece", "carousel", env=env)
    check("...and the chat's command says so in plain words", code == 2 and "saved order can't be read right now, so nothing was changed" in text
          and "Traceback" not in text and ap.read_bytes() == cut, (code, text))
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


def main():
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    groups = [n42_queue_one_at_a_time, n33_kit_record_writers, n29_records_never_read_as_empty, d24_leftover_partial,
              d23_cut_off_sort, d1_clear_only_when_true]
    work = Path(tempfile.mkdtemp(prefix="drive-safety-kits-")).resolve()
    try:
        for g in groups:
            if only and only != g.__name__:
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
