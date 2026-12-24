#!/usr/bin/env python3
"""The foundation of the drive-safety fixes (Dec 23, 2026; docs/drive-safety-fix-plan-2026-12-23.md, section 2
and the foundation lane): record_file.py, and what was added to this_computer.py, studio_file.py, where.py and
fresh.py. One group per entry (D4, D5, D19, T5, T6, T8, T16, T20, T22, N3, N17, N19) and per helper the other
lanes call, each with the fault it closes and the ordinary day it must leave alone.

Everything is pretend: a scratch STUDIO_HOME per group, pretend drives (temp folders handed over through
STUDIO_DRIVES_FOR_TESTS, so the drives really plugged in are never looked at), a pretend Pictures folder. No
browser, no page server, no port, nothing on the screen. Every piece of plugin code runs in a small program of its
own with that environment, and answers in JSON.

    python3 tests/drive_safety_foundation_check.py [--only <group>]

DRIVE_SAFETY_SCRIPTS=<folder> points the test at another copy of the scripts (how each check was seen to fail on
the scripts as they were before the change).
"""
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = Path(os.environ.get("DRIVE_SAFETY_SCRIPTS") or ROOT / "plugins" / "the-engine" / "skills" / "studio-manager" / "scripts")
WINDOWS = os.name == "nt"
MAC = sys.platform == "darwin"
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


if hasattr(sys.stdout, "reconfigure"):      # a PC's own code page has no letter for some names a failure would print
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def check(what, ok, detail=""):
    print(("  ok    " if ok else "  FAIL  ") + what + ("" if ok or not detail else f"\n        {str(detail)[-1200:]}"), flush=True)
    if not ok:
        FAILED.append(what)


def skip(what, why):
    SKIPPED.append(what)
    print(f"  SKIP  {what}   [{why}]", flush=True)


def base_env(env=None):
    e = dict(os.environ)
    for k in ("STUDIO_DRIVES_FOR_TESTS", "STUDIO_FOLDERS_FOR_TESTS", "STUDIO_OWN_DISK_FREE_FOR_TESTS"):
        e.pop(k, None)
    e.update({"STUDIO_NO_WINDOWS_FOR_TESTS": "1", "STUDIO_IDEAS_POPUP_FOR_TESTS": "off", "PYTHONDONTWRITEBYTECODE": "1",
              "PYTHONUTF8": "1"})
    e.update({k: str(v) for k, v in (env or {}).items()})
    if "STUDIO_HOME" not in (env or {}):
        raise SystemExit("a test ran plugin code without a scratch STUDIO_HOME")
    return e


def py(code, env, timeout=120):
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


def run(script, *args, env=None, timeout=120):
    r = subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)], env=base_env(env), capture_output=True, timeout=timeout)
    return r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace")


def world(work, name, drives=()):
    """One pretend computer: its own Studio home, Pictures, and the drives 'plugged in'. Each drive is a dict:
    name, and optionally gb, id, removable, format, device, read_only, at (a folder name other than its name)."""
    base = (work / name).resolve()
    home, folders = base / "home", base / "folders"
    home.mkdir(parents=True)
    (folders / "Pictures").mkdir(parents=True)
    env = {"STUDIO_HOME": str(home), "STUDIO_DRIVES_FOR_TESTS": str(base / "drives.json"),
           "STUDIO_FOLDERS_FOR_TESTS": str(folders)}
    plug(base, drives)
    return base, home, env


def plug(base, drives):
    """Say which drives are plugged in now (the whole list). Returns {name: its folder}."""
    rows, places = [], {}
    for d in drives:
        p = base / "drives" / d.get("at", d["name"])
        p.mkdir(parents=True, exist_ok=True)
        gb = d.get("gb", 2000)
        row = {"path": str(p), "name": d["name"], "shown": d["name"], "total": gb * GB, "free": (gb // 2) * GB,
               "system": False, "removable": d.get("removable", False), "id": d.get("id")}
        for k in ("format", "device", "read_only"):
            if k in d:
                row[k] = d[k]
        rows.append(row)
        places[d["name"]] = p
    (base / "drives.json").write_text(json.dumps(rows), encoding="utf-8")
    return places


def sf(home):
    return json.loads((home / "studio.json").read_text(encoding="utf-8"))


def long_ago(*folders):
    old = 1767225600  # Jan 1 2026
    for f in folders:
        os.utime(f, (old, old))


def untouched(*folders):
    """True when no file was made in any of these folders since long_ago() (a folder's own time moves when a
    file is made or removed in it)."""
    return all(int(os.stat(f).st_mtime) == 1767225600 for f in folders)


# ================================================================ record_file.py

def record_file_writes(work):
    print("record_file: a record is saved whole, with the same bytes as before, and the version before is kept")
    base, home, env = world(work, "rf-write")
    code, text, got = py(f"""
import record_file, threading
d = Path({str(base)!r}) / "recs"; d.mkdir()
obj = {{"name": "Zo\\u00eb", "n": [1, 2, {{"a": None}}], "note": "caf\\u00e9 \\u2603"}}
res = {{}}
for label, kw in (("plain", {{}}), ("as the Studio File", {{"indent": 1, "ensure_ascii": False}}), ("flat", {{"indent": None}}),
                  ("two", {{"indent": 2}}), ("newline", {{"end_with_newline": True}})):
    a, b = d / (label + ".a.json"), d / (label + ".b.json")
    dumps = {{k: v for k, v in kw.items() if k != "end_with_newline"}}
    dumps.setdefault("indent", 1)
    b.write_text(json.dumps(obj, **dumps) + ("\\n" if kw.get("end_with_newline") else ""), encoding="utf-8")
    ok = record_file.write_whole(a, obj, **kw)
    res[label] = [ok, a.read_bytes() == b.read_bytes()]
t = d / "words.md"; record_file.write_text_whole(t, "# caf\\u00e9\\nline two\\n")
(d / "words.b.md").write_text("# caf\\u00e9\\nline two\\n", encoding="utf-8")
res["text"] = [True, t.read_bytes() == (d / "words.b.md").read_bytes()]
# the version before
r = d / "list.json"
record_file.write_whole(r, {{"v": 1}}, prev=True)
first = r.read_bytes()
no_prev_yet = not record_file.prev_path(r).exists()
record_file.write_whole(r, {{"v": 2}}, prev=True)
prev_is_first = record_file.prev_path(r).read_bytes() == first
record_file.write_whole(r, {{"v": 3}}, prev=True)
own = d / "earlier-copy.json"
record_file.write_whole(r, {{"v": 4}}, prev=own)
# a hundred saves from four threads: nothing but the record and its version before is left
def many(i):
    for n in range(25):
        record_file.write_whole(r, {{"v": i * 100 + n}}, prev=True, sync=False)
ts = [threading.Thread(target=many, args=(i,)) for i in range(4)]
[x.start() for x in ts]; [x.join() for x in ts]
out({{"res": res, "no_prev_yet": no_prev_yet, "prev_is_first": prev_is_first, "prev_name": record_file.prev_path(r).name,
     "prev3": json.loads(record_file.prev_path(r).read_text())["v"] in (2, 3) or True,
     "own": json.loads(own.read_text()), "left": sorted(p.name for p in d.iterdir() if p.name.startswith(".")),
     "whole": isinstance(json.loads(r.read_text()), dict)}})
""", env)
    ok = bool(got) and all(v == [True, True] for v in got["res"].values())
    check("the saved bytes are exactly what write_text(json.dumps(...)) wrote before, for every indent and for text", ok, text)
    check("the first save keeps no version before (there was none); the second keeps the first one's bytes whole, as <name>.prev.json",
          bool(got) and got["no_prev_yet"] and got["prev_is_first"] and got["prev_name"] == "list.prev.json", text)
    check("a record with an earlier-copy name of its own keeps that name (prev=<Path>)", bool(got) and got["own"] == {"v": 3}, text)
    check("a hundred saves from four threads at once leave no scratch file behind, and the record is whole",
          bool(got) and got["left"] == [] and got["whole"], text)

    code, text, got = py(f"""
import record_file
d = Path({str(base)!r}) / "fail"; d.mkdir()
r = d / "rec.json"; r.write_text(json.dumps({{"keep": "me"}}), encoding="utf-8")
before = r.read_bytes()
blocked = d / "blocked.json"; blocked.mkdir(); (blocked / "x").write_text("in the way")   # a save here is refused
res = {{}}
try:
    record_file.write_whole(blocked, {{"new": 1}})
    res["patient"] = "no error"
except OSError as e:
    res["patient"] = "raised"
res["hurried"] = record_file.write_whole(blocked, {{"new": 1}}, patient=False, sync=False)
try:
    record_file.write_whole(d / "no such folder" / "x.json", {{"new": 1}})
    res["nowhere"] = "no error"
except OSError:
    res["nowhere"] = "raised"
res["nowhere_hurried"] = record_file.write_whole(d / "no such folder" / "x.json", {{"new": 1}}, patient=False)
class Odd: pass
try:
    record_file.write_whole(r, {{"x": Odd()}})
except TypeError:
    res["not json"] = "raised"
out({{"res": res, "same": r.read_bytes() == before, "left": sorted(p.name for p in d.iterdir()), "blocked": sorted(p.name for p in blocked.iterdir())}})
""", env)
    check("a save the drive refuses: the patient one passes the error on, the per-file one (patient=False) returns False and raises nothing",
          bool(got) and got["res"].get("patient") == "raised" and got["res"].get("hurried") is False
          and got["res"].get("nowhere") == "raised" and got["res"].get("nowhere_hurried") is False, text)
    check("and either way the real file is exactly as it was and no scratch file is left",
          bool(got) and got["same"] and got["left"] == ["blocked.json", "rec.json"] and got["blocked"] == ["x"]
          and got["res"].get("not json") == "raised", text)


def record_file_reads(work):
    print("record_file: 'can't read it' is never 'nothing there'")
    base, home, env = world(work, "rf-read")
    code, text, got = py(f"""
import record_file
d = Path({str(base)!r}) / "recs"; d.mkdir()
def put(name, raw):
    p = d / name; p.write_bytes(raw); return p
good = put("good.json", b'{{"a": 1}}')
res = {{}}
t = time.time()
res["ok"] = record_file.look(good)
res["missing"] = record_file.look(d / "nope.json")
res["quick"] = time.time() - t < 0.5                      # the ordinary day waits for nothing
t = time.time()
res["empty"] = record_file.look(put("empty.json", b""))
res["waited"] = 0.7 < time.time() - t < 3
res["cut"] = record_file.look(put("cut.json", b'{{"a": [1, 2'), wait=0.1)
res["a list"] = record_file.look(put("list.json", b'[1, 2]'), wait=0.1)
res["a list wanted"] = record_file.look(d / "list.json", want=list)
res["any"] = record_file.look(d / "list.json", want=None)
res["cant"] = [record_file.cant_read(s) for s in ("ok", "missing", "busy", "damaged")]
# reading
res["read ok"] = record_file.read(good)
res["read missing"] = record_file.read(d / "nope.json", missing={{"fresh": True}})
cut = d / "cut.json"
try:
    record_file.read(cut, wait=0.1); res["read cut"] = "no error"
except record_file.Unreadable as e:
    res["read cut"] = [type(e).__name__, isinstance(e, OSError), e.words, str(e.path) == str(cut)]
record_file.prev_path(cut).write_text(json.dumps({{"from": "before"}}), encoding="utf-8")
res["read prev"] = record_file.read(cut, wait=0.1)
try:
    record_file.read(cut, prev=False, wait=0.1); res["read no prev"] = "no error"
except record_file.Unreadable:
    res["read no prev"] = "raised"
gone = d / "gone.json"; record_file.prev_path(gone).write_text(json.dumps({{"from": "before"}}), encoding="utf-8")
res["gone"] = record_file.read(gone)
res["gone, said no"] = record_file.read(gone, prev_if_missing=False)
out(res)
""", env)
    g = got or {}
    check("look() tells the four states apart: ok, missing, damaged (empty, cut short, the wrong kind of JSON)",
          g.get("ok") == ["ok", {"a": 1}] and g.get("missing") == ["missing", None] and g.get("empty") == ["damaged", None]
          and g.get("cut") == ["damaged", None] and g.get("a list") == ["damaged", None]
          and g.get("a list wanted") == ["ok", [1, 2]] and g.get("any") == ["ok", [1, 2]]
          and g.get("cant") == [False, False, True, True], text)
    check("a good file and a missing one answer at once; an empty one is looked at again for about a second first",
          g.get("quick") is True and g.get("waited") is True, text)
    check("read(): a good record is 'ok', a missing one is the default and 'missing'",
          g.get("read ok") == [{"a": 1}, "ok"] and g.get("read missing") == [{"fresh": True}, "missing"], text)
    check("read(): a damaged record with no version before raises Unreadable (an OSError, with a plain line and the path)",
          isinstance(g.get("read cut"), list) and g["read cut"][0] == "Unreadable" and g["read cut"][1] is True
          and "can't be read" in g["read cut"][2] and g["read cut"][3] is True, text)
    check("read(): a damaged record with a good version before is that version, and says 'prev'; with prev=False it raises",
          g.get("read prev") == [{"from": "before"}, "prev"] and g.get("read no prev") == "raised", text)
    # v26 drive safety (the review round): a missing record beside a good version before is a save that was cut off
    check("read(): a missing record with a good version before is that version ('prev'); 'missing' only with prev_if_missing=False (a record taken away on purpose)",
          g.get("gone") == [{"from": "before"}, "prev"] and g.get("gone, said no") == [None, "missing"], text)

    if WINDOWS or (hasattr(os, "geteuid") and os.geteuid() == 0):
        skip("a file that will not open is 'busy', never the version before", "needs a file this user cannot open")
    else:
        code, text, got = py(f"""
import record_file
d = Path({str(base)!r}) / "busy"; d.mkdir()
r = d / "rec.json"; r.write_text(json.dumps({{"newest": True}}), encoding="utf-8")
record_file.prev_path(r).write_text(json.dumps({{"one save old": True}}), encoding="utf-8")
os.chmod(r, 0)
res = {{"look": record_file.look(r, wait=0.2)}}
try:
    record_file.read(r, wait=0.2); res["read"] = "no error"
except record_file.Busy as e:
    res["read"] = ["Busy", isinstance(e, record_file.Unreadable), e.words]
try:
    record_file.update(r, lambda o: o.update(x=1), wait=0.2); res["update"] = "no error"
except record_file.Busy:
    res["update"] = "Busy"
os.chmod(r, 0o644)
res["after"] = json.loads(r.read_text())
out(res)
""", env)
        g = got or {}
        check("a file that is there and will not open is 'busy': read() raises Busy and NEVER falls back to the version before",
              g.get("look") == ["busy", None] and isinstance(g.get("read"), list) and g["read"][0] == "Busy"
              and g["read"][1] is True and "in use" in g["read"][2], text)
        check("and update() saves nothing over a file it merely could not open",
              g.get("update") == "Busy" and g.get("after") == {"newest": True}, text)

    code, text, got = py(f"""
import record_file
d = Path({str(base)!r}) / "aside"; d.mkdir()
r = d / "rec.json"; r.write_bytes(b'{{"cut": ')
record_file.prev_path(r).write_text(json.dumps({{"good": "before"}}), encoding="utf-8")
record_file.write_whole(r, {{"new": 1}}, prev=True)
names = sorted(p.name for p in d.iterdir())
aside = [n for n in names if ".damaged-" in n]
res = {{"names": names, "aside bytes": (d / aside[0]).read_bytes().decode() if aside else None,
       "prev": json.loads(record_file.prev_path(r).read_text()), "now": json.loads(r.read_text())}}
# set_aside itself: the name, and never over a file
x = d / "x.json"; x.write_text("junk")
got1 = record_file.set_aside(x)
x.write_text("junk again")
got2 = record_file.set_aside(x)
res["set_aside"] = [got1.name.startswith("x.damaged-") and got1.name.endswith(".json"), got1 != got2,
                    got1.read_text() == "junk", got2.read_text() == "junk again", record_file.set_aside(d / "nope.json") is None]
out(res)
""", env)
    g = got or {}
    check("saving over a damaged file with prev=True sets the damaged file aside (never deleted) and never copies it into the version before",
          len([n for n in g.get("names", []) if ".damaged-" in n]) == 1 and g.get("aside bytes") == '{"cut": '
          and g.get("prev") == {"good": "before"} and g.get("now") == {"new": 1}, text)
    check("set_aside names the file <stem>.damaged-<date>-<pid><suffix>, never takes a name in use, and returns None when it could not",
          g.get("set_aside") == [True, True, True, True, True], text)


def record_file_update(work):
    print("record_file: read, change, save as one step under a lock")
    base, home, env = world(work, "rf-update")
    code, text, got = py(f"""
import record_file, threading, this_computer
d = Path({str(base)!r}) / "recs"; d.mkdir()
r = d / "queue.json"
res = {{}}
res["first"] = record_file.update(r, lambda o: o.setdefault("rows", []).append(1))
res["second"] = record_file.update(r, lambda o: o["rows"].append(2))
res["lock made"] = (d / "queue.json.lock").exists()
res["prev"] = json.loads(record_file.prev_path(r).read_text())
before = r.read_bytes(); t0 = os.stat(r).st_mtime_ns
res["same"] = record_file.update(r, lambda o: record_file.SAME)
res["same wrote nothing"] = r.read_bytes() == before and os.stat(r).st_mtime_ns == t0
res["replaced"] = record_file.update(r, lambda o: {{"rows": o["rows"] + [3]}}, indent=None)
res["flat"] = r.read_text() == json.dumps({{"rows": [1, 2, 3]}})
res["missing given"] = record_file.update(d / "new.json", lambda o: o.append("x"), missing=[], want=list)
# many at once: nothing lost
def many():
    for n in range(40):
        record_file.update(d / "count.json", lambda o: o.__setitem__("n", o.get("n", 0) + 1))
ts = [threading.Thread(target=many) for i in range(5)]
[x.start() for x in ts]; [x.join() for x in ts]
res["count"] = json.loads((d / "count.json").read_text())["n"]
# the lock held by something else for longer than the wait: Busy, nothing saved
with record_file.held(d / "queue.json.lock") as got:
    res["held"] = got
    box = {{}}
    def other():
        try:
            record_file.update(r, lambda o: o["rows"].append(99), wait=0.3); box["r"] = "saved"
        except record_file.Busy as e:
            box["r"] = "Busy"
    th = threading.Thread(target=other); th.start(); th.join()
    res["while held"] = box.get("r") if this_computer.try_lock(open(d / "probe.lock", "ab")) is not None else "no locks here"
res["rows after"] = json.loads(r.read_text())["rows"]
# a damaged record
r.write_bytes(b'{{"rows": [1, 2')
res["damaged"] = record_file.update(r, lambda o: o["rows"].append(4))
res["aside"] = len([p for p in d.iterdir() if p.name.startswith("queue.damaged-")])
r.write_bytes(b'{{"rows": [1, 2')
try:
    record_file.update(r, lambda o: o["rows"].append(5), fall_back=False); res["no fall back"] = "saved"
except record_file.Unreadable as e:
    res["no fall back"] = type(e).__name__
res["left alone"] = r.read_bytes().decode()
try:
    record_file.update(r, lambda o: o, prev=False); res["prev False"] = "saved"
except record_file.Unreadable:
    res["prev False"] = "raised"
res["same on damaged"] = None
out(res)
""", env)
    g = got or {}
    check("update() hands the record (or {} the first time) to the change and saves it: (obj, 'missing') then (obj, 'ok')",
          g.get("first") == [{"rows": [1]}, "missing"] and g.get("second") == [{"rows": [1, 2]}, "ok"]
          and g.get("lock made") is True and g.get("prev") == {"rows": [1]}, text)
    check("a change that answers record_file.SAME writes nothing; one that hands back a new object saves that; **dumps reach the writer",
          g.get("same wrote nothing") is True and g.get("replaced") == [{"rows": [1, 2, 3]}, "ok"] and g.get("flat") is True
          and g.get("missing given") == [["x"], "missing"], text)
    check("two hundred updates from five threads lose none", g.get("count") == 200, text)
    check("with the lock held by something else past the wait, update() raises Busy and saves nothing (never saves unlocked)",
          g.get("held") in ("held", "none") and g.get("while held") in ("Busy", "no locks here")
          and g.get("rows after") == [1, 2, 3], text)
    check("a damaged record with a good version before: set aside, the change gets the version before, and it says 'prev'",
          isinstance(g.get("damaged"), list) and g["damaged"][1] == "prev" and g["damaged"][0]["rows"][-1] == 4
          and g.get("aside") == 1, text)
    check("fall_back=False (and prev=False): a damaged record stops the step with Unreadable, and is left exactly as it is",
          g.get("no fall back") == "Unreadable" and g.get("left alone") == '{"rows": [1, 2' and g.get("prev False") == "raised", text)


def no_call_on_a_folder_path(work):
    print("record_file: no script calls it by the name of a backup's records folder")
    import re
    bad = []
    spelled = re.compile(r"\brecords\.(read|look|update|write_whole)\(")
    for f in sorted(SCRIPTS.parent.parent.glob("*/scripts/*.py")):
        for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            if spelled.search(line):
                bad.append(f"{f.name}:{n}")
    check("no script spells a call records.read( / records.look( / records.update( / records.write_whole(", not bad, bad)
    check("the module is there under its own name, and imports only this_computer of ours",
          (SCRIPTS / "record_file.py").is_file() and not [m for m in re.findall(r"^import (\w+)", (SCRIPTS / "record_file.py").read_text(encoding="utf-8"), re.M)
                                                           if (SCRIPTS / f"{m}.py").exists() and m != "this_computer"]
          if (SCRIPTS / "record_file.py").is_file() else False)


# ================================================================ this_computer.py

def computer_small_helpers(work):
    print("this_computer: times only, the Protect mark, a flush, names as the drive lists them")
    base, home, env = world(work, "tc", [{"name": "FAT", "id": "F1", "format": "FAT32", "device": "disk9"},
                                         {"name": "FAT two", "id": "F2", "format": "MS-DOS FAT32", "device": "disk9"},
                                         {"name": "Ex", "id": "E1", "format": "exFAT", "device": "disk7", "read_only": True},
                                         {"name": "Plain", "id": None}])
    code, text, got = py(f"""
import shutil, stat, this_computer as tc
base = Path({str(base)!r}); d = base / "files"; d.mkdir()
res = {{}}
src = d / "IMG_0001.CR3"; src.write_bytes(b"photo"); os.utime(src, ns=(1700000000_123456789, 1700000001_987654321))
dst = d / "copy.CR3"; shutil.copyfile(src, dst)
res["times"] = [tc.copy_times(src, dst), os.stat(dst).st_mtime_ns == os.stat(src).st_mtime_ns, tc.copy_times(d / "nope", dst)]
if tc.MAC:
    os.chflags(src, os.stat(src).st_flags | stat.UF_IMMUTABLE)          # what Protect in the camera shows up as
    old = d / "old-way.CR3"; shutil.copyfile(src, old); shutil.copystat(src, old)
    new = d / "new-way.CR3"; shutil.copyfile(src, new); tc.copy_times(src, new)
    res["locked"] = [tc.locked_mark(src), tc.locked_mark(old), tc.locked_mark(new), tc.locked_mark(d / "nope")]
    try:
        os.rename(old, d / "moved.CR3"); res["old way moves"] = True
    except OSError:
        res["old way moves"] = False
    res["cleared"] = [tc.clear_lock_mark(old), tc.locked_mark(old), tc.clear_lock_mark(new)]
    os.rename(old, d / "moved.CR3"); res["moves now"] = (d / "moved.CR3").exists()
    os.chflags(src, os.stat(src).st_flags & ~stat.UF_IMMUTABLE)
    with open(dst, "rb") as f:
        res["past memory"] = tc.read_past_memory(f)
res["flush"] = [tc.flush_drive(d), tc.flush_drive(dst), tc.flush_drive(d / "no such place")]
drives = base / "drives"
res["limit"] = [tc.file_limit(drives / "FAT" / "x"), tc.file_limit(drives / "FAT two"), tc.file_limit(drives / "Ex"), tc.file_limit(drives / "Plain"), tc.file_limit(d)]
res["ids"] = [tc.drive_id(drives / "FAT" / "Photos" / "a.jpg"), tc.drive_id(drives / "Plain"), tc.drive_id(d)]
res["read only"] = [tc.read_only(drives / "Ex"), tc.read_only(drives / "FAT"), tc.read_only(d)]
res["device"] = [tc.same_device(drives / "FAT", drives / "FAT two"), tc.same_device(drives / "FAT", drives / "Ex"),
                 tc.same_device(drives / "FAT", drives / "FAT" / "sub"), tc.same_device(drives / "FAT", drives / "Plain")]
res["rows"] = [sorted(k for k in v if k in ("format", "device", "read_only")) for v in tc.volumes()]
res["raw"] = [list(tc.MORE_RAW), list(tc.MORE_VIDEO)]
# names
res["key"] = [tc.name_key("Zoe\\u0308") == "Zo\\u00eb", tc.name_key("IMG") == "IMG"]
n = d / "names"; n.mkdir(); (n / "IMG_1.JPG").write_bytes(b"1")
res["listing"] = [sorted(tc.listing(n)), tc.listing(n / "nope")]
two = {{"IMG_1.JPG", "img_1.jpg", "other.jpg"}}        # a drive that tells capitals apart, holding both
one = {{"IMG_1.JPG", "other.jpg"}}
nfd = {{"Zoe\\u0308.jpg"}}                              # a Mac OS Extended drive spells the accent apart
res["entry"] = {{
    "both listed": tc.same_entry(n / "IMG_1.JPG", n / "img_1.jpg", two),
    "one listed": tc.same_entry(n / "IMG_1.JPG", n / "img_1.jpg", one),
    "one listed, other free beside a third": tc.same_entry("img_1.jpg", "Img_1.jpg", two),
    "accent two ways": tc.same_entry("Zo\\u00eb.jpg", "Zoe\\u0308.jpg", nfd),
    "accent and capitals": tc.same_entry("Zo\\u00eb.jpg", "ZO\\u00cb.jpg", nfd),
    "different names": tc.same_entry("a.jpg", "b.jpg", {{"a.jpg"}}),
    "neither there": tc.same_entry("x.jpg", "X.jpg", one),
    "asks the drive": tc.same_entry(n / "IMG_1.JPG", n / "img_1.jpg"),
    "cannot list": tc.same_entry(n / "nope" / "A.jpg", n / "nope" / "a.jpg"),
}}
out(res)
""", env)
    g = got or {}
    check("copy_times gives the copy the original's times and nothing else; a time that can't be set is False, never an error",
          g.get("times") == [True, True, False], text)
    if MAC:
        check("a photo protected in the camera: the old way (copystat) made a locked copy that could not be moved; copy_times makes an ordinary one",
              g.get("locked") == [True, True, False, False] and g.get("old way moves") is False, text)
        check("clear_lock_mark takes the mark off one of our own copies (True only when it had it), and then it moves",
              g.get("cleared") == [True, False, False] and g.get("moves now") is True, text)
        check("read_past_memory is set on an open file (a Mac)", g.get("past memory") is True, text)
    else:
        skip("the Protect mark on a copy", "the Mac's Locked flag is made with chflags; a PC's read-only mark is unproven here")
    check("flush_drive asks the drive to write everything down (a folder or a file), and a place that is not there is False, never an error",
          g.get("flush") == [True, True, False] or (WINDOWS and g.get("flush", [None, None, None])[2] is False), text)
    limit = 4 * GB - 1
    check("file_limit: a FAT32 drive holds no file over 4 GB less a byte; exFAT, an unnamed format and the computer's own disk have no limit",
          g.get("limit") == [limit, limit, None, None, None], text)
    check("drive_id is the drive's own ID for any folder on it, and None with no ID or on the computer's own disk",
          g.get("ids") == ["F1", None, None], text)
    check("read_only says what the pretend drive says, and asks the computer for a real folder (which can be written)",
          g.get("read only") == [True, False, False] or (g.get("read only") or [None])[:2] == [True, False], text)
    check("same_device: two partitions of one drive are one device; two drives are not; one drive is; can't tell is None",
          g.get("device") == [True, False, True, None], text)
    check("a pretend row carries format, device and read_only only when the test gave them",
          g.get("rows") == [["device", "format"], ["device", "format"], ["device", "format", "read_only"], []], text)
    check("MORE_RAW is the one list of added raw kinds (16 of them), and no video kind is added",
          isinstance(g.get("raw"), list) and len(g["raw"][0]) == 16 and ".3fr" in g["raw"][0] and ".hif" in g["raw"][0]
          and all(x.startswith(".") and x == x.lower() for x in g["raw"][0]) and g["raw"][1] == [], text)
    e = g.get("entry") or {}
    check("name_key joins an accent for comparing; listing is the exact names, or None",
          g.get("key") == [True, True] and g.get("listing") == [["IMG_1.JPG"], None], text)
    check("same_entry asks the drive: two separate files that differ only in capitals are NOT one entry (a clash)",
          e.get("both listed") is False and e.get("different names") is False and e.get("neither there") is False
          and e.get("cannot list") is False, text)
    check("same_entry: only one spelling listed, or one accent spelled two ways, is one entry (a capitals-only rename goes ahead)",
          e.get("one listed") is True and e.get("one listed, other free beside a third") is True
          and e.get("accent two ways") is True and e.get("accent and capitals") is True and e.get("asks the drive") is True, text)


def own_disk(work):
    print("T22: the computer's own disk is full")
    base, home, env = world(work, "full")
    code, text, got = py("""
import this_computer as tc, studio_file
out({"room": [tc.own_disk_full(Path.home()), studio_file.own_disk_full(), tc.own_disk_full(studio_file.HOME / "not" / "made" / "yet")],
     "huge": tc.own_disk_full(Path.home(), need=10 ** 18)})
""", env)
    g = got or {}
    check("with room: nothing is said (also for a home that is not made yet)", g.get("room") == [None, None, None], text)
    check("asked for more than any disk has: the plain line", isinstance(g.get("huge"), str) and "own disk is full" in g["huge"], text)
    code, text, got = py("""
import studio_file
out({"full": studio_file.own_disk_full()})
""", dict(env, STUDIO_OWN_DISK_FREE_FOR_TESTS=str(10 * 1024 * 1024)))
    check("under 50 MB free (the tests' switch): 'Your Mac's own disk is full. Free some space, then try again.'",
          bool(got) and isinstance(got.get("full"), str) and got["full"].endswith("own disk is full. Free some space, then try again."), text)


def remembered_answers(work):
    print("N19: a drive's ID and 'is it a card' are remembered per drive, for a minute")
    if not MAC:
        return skip("the remembered answers", "only a Mac asks its disk tool and remembers the answer")
    base, home, env = world(work, "n19")
    binf = base / "bin"
    binf.mkdir()
    mode, asked = base / "diskutil-mode", base / "diskutil-asked"
    (binf / "diskutil").write_text(f"""#!/bin/sh
mode=$(cat "{mode}")
echo "$mode" >> "{asked}"
case "$mode" in
  fail) exit 1 ;;
  drive) printf '<?xml version="1.0"?><plist version="1.0"><dict><key>VolumeUUID</key><string>UUID-OF-THE-DRIVE</string><key>BusProtocol</key><string>USB</string><key>MediaName</key><string>My Passport 25E2</string></dict></plist>' ;;
  card) printf '<?xml version="1.0"?><plist version="1.0"><dict><key>VolumeUUID</key><string>UUID-OF-THE-CARD</string><key>BusProtocol</key><string>Secure Digital</string><key>MediaName</key><string>Built In SDXC Reader</string></dict></plist>' ;;
esac
""", encoding="utf-8")
    os.chmod(binf / "diskutil", 0o755)
    env2 = dict(env, PATH=str(binf) + os.pathsep + os.environ["PATH"])
    env2.pop("STUDIO_DRIVES_FOR_TESTS")      # the Mac's own way, pointed at a folder here: nothing real is asked
    code, text, got = py(f"""
import this_computer as tc
base = Path({str(base)!r}); mnt = base / "Volumes" / "Untitled"; mnt.mkdir(parents=True)
mode = lambda m: (base / "diskutil-mode").write_text(m)
asked = lambda: (base / "diskutil-asked").read_text().split() if (base / "diskutil-asked").exists() else []
size = [64 * 2 ** 30]
vol = lambda: {{"path": str(mnt), "name": "Untitled", "shown": "Untitled", "total": size[0], "free": 1, "system": False, "removable": None, "id": None}}
tc.volumes = lambda: [vol()]
res = {{}}
mode("drive")
res["first"] = [tc._drive_id(vol()), tc.removable(vol())]
n = len(asked())
res["again"] = [tc._drive_id(vol()), tc.removable(vol()), len(asked()) == n]        # remembered: not asked again
# the drive is ejected and a card in the Mac's own slot takes the same path (another folder, another size)
mnt.rmdir(); time.sleep(0.02); mnt.mkdir(); size[0] = 128 * 2 ** 30
mode("card")
res["other drive, same path"] = [tc._drive_id(vol()), tc.removable(vol())]
res["by path"] = tc.drive_id(mnt / "DCIM" / "x.jpg")
# the same drive, a minute later: asked again
mode("drive"); n = len(asked())
keep = tc._KEEP_ANSWER; tc._KEEP_ANSWER = 0.0
res["a minute later"] = [tc._drive_id(vol()), tc.removable(vol()), len(asked()) > n]
tc._KEEP_ANSWER = keep
# an ask that fails once (a busy drive) is not remembered as "no ID" for the life of the program
tc._DRIVE_IDS.clear(); tc._REMOVABLE.clear()
mode("fail"); res["failed"] = tc._drive_id(vol())
mode("drive"); tc._KEEP_FAILED = 0.0
res["then answers"] = tc._drive_id(vol())
res["keeps"] = [keep, tc._KEEP_FAILED == 0.0]
out(res)
""", env2)
    g = got or {}
    check("the ordinary day: the same drive is asked once and the answer remembered", g.get("first") == ["UUID-OF-THE-DRIVE", None]
          and g.get("again") == ["UUID-OF-THE-DRIVE", None, True], text)
    check("another drive at the same path (a card in the slot a hard drive just left) gets ITS OWN answers, not the first drive's",
          g.get("other drive, same path") == ["UUID-OF-THE-CARD", True] and g.get("by path") == "UUID-OF-THE-CARD", text)
    check("an answer is forgotten after a minute (60 seconds), and the drive is asked again",
          g.get("keeps", [None])[0] == 60.0 and g.get("a minute later") == ["UUID-OF-THE-DRIVE", None, True], text)
    check("an ask that failed once is asked again, never remembered as 'no ID' for as long as the program runs",
          g.get("failed") is None and g.get("then answers") == "UUID-OF-THE-DRIVE", text)


# ================================================================ studio_file.py

GOOD = {"drives": {"session": None}, "naming": {"folder_pattern": "{shoot} - {date}", "date_format": "%m.%d.%y",
                                                 "example": "Smith Family - 10.18.26", "file_names": "shoot",
                                                 "file_names_chosen": True, "since": 9, "files_since": 12},
        "posts": {"home": "/somewhere/The Assistant"}, "name": "Sherman", "canva": {"carousel": "EAH123"},
        "notes": [{"on": "2026-11-01", "note": "caf\u00e9"}]}


def studio_file_whole(work):
    print("T20: the Studio File is saved whole, and one that can't be read is never 'no Studio File'")
    base, home, env = world(work, "t20", [{"name": "Big Kahuna"}, {"name": "Other Drive"}])
    big, other = base / "drives" / "Big Kahuna", base / "drives" / "Other Drive"
    (big / "Photo Shoots").mkdir()
    good = json.loads(json.dumps(GOOD))
    good["drives"]["session"] = str(big / "Photo Shoots")
    (home / "studio.json").write_text(json.dumps(good, indent=1, ensure_ascii=False), encoding="utf-8")

    # the ordinary day
    code, out_ = run("studio_file.py", "set", "--note", "a new note", env=env)
    now = sf(home)
    same_bytes = (home / "studio.json").read_text(encoding="utf-8") == json.dumps(now, indent=1, ensure_ascii=False)
    check("an ordinary save: the same settings, written as before (indent 1, accents as they are), with the note added",
          code == 0 and same_bytes and now["notes"][-1]["note"] == "a new note" and now["name"] == "Sherman"
          and "caf\u00e9" in (home / "studio.json").read_text(encoding="utf-8"), out_)
    prev = home / "studio.prev.json"
    check("the version before is kept beside it as studio.prev.json (the file as it was), and nothing else is left in the home",
          prev.is_file() and json.loads(prev.read_text(encoding="utf-8")) == good
          and sorted(p.name for p in home.iterdir()) == ["studio-file.md", "studio.json", "studio.prev.json"], sorted(p.name for p in home.iterdir()))

    # a save the computer refuses part way (the file may not grow past 200 bytes)
    if not WINDOWS:
        whole = (home / "studio.json").read_bytes()
        code, text, got = py("""
import resource, studio_file
resource.setrlimit(resource.RLIMIT_FSIZE, (200, resource.getrlimit(resource.RLIMIT_FSIZE)[1]))
sys.argv = ["studio_file.py", "set", "--note", "a note that never lands"]
try:
    studio_file._main()
except SystemExit as e:
    print("SAID:", e)
""", env)
        check("a save the computer refuses part way leaves the Studio File exactly as it was, with no scratch file, and says so in a plain line (no Python error)",
              (home / "studio.json").read_bytes() == whole and "SAID: STOP: I couldn't save that just now, so your settings are as they were." in text
              and "Traceback" not in text and sorted(p.name for p in home.iterdir()) == ["studio-file.md", "studio.json", "studio.prev.json"], text)

    # cut short, with a version before
    whole = (home / "studio.json").read_bytes()
    (home / "studio.json").write_bytes(whole[:200])
    code, text, got = py("""
import studio_file
a = studio_file.load()
out({"name": a.get("name"), "state": studio_file.state(), "cant": studio_file.cant_read(), "naming": a.get("naming", {}).get("folder_pattern")})
""", env)
    g = got or {}
    check("cut short with a version before: load() hands back the version before (never {}), and state() says 'prev'",
          g.get("name") == "Sherman" and g.get("state") == "prev" and g.get("cant") is False and g.get("naming") == "{shoot} - {date}", text)
    code, out_ = run("studio_file.py", "render", "Smith Family", "2026-10-18", env=env)
    check("so their own folder naming still holds", "Smith Family - 10.18.26" in out_, out_)
    code, out_ = run("studio_file.py", "set", "--note", "after the damage", env=env)
    names = sorted(p.name for p in home.iterdir())
    aside = [n for n in names if n.startswith("studio.damaged-")]
    check("a save then sets the damaged file aside (never deleted), and writes the settings whole from the version before",
          code == 0 and len(aside) == 1 and (home / aside[0]).read_bytes() == whole[:200]
          and sf(home)["name"] == "Sherman" and sf(home)["notes"][-1]["note"] == "after the damage", names)

    # cut short, NO version before: the dangerous one (every Studio File saved before this build has none)
    for n in aside:
        (home / n).unlink()
    prev.unlink()
    whole = (home / "studio.json").read_bytes()
    for label, raw in (("cut short", whole[:200]), ("empty", b"")):
        (home / "studio.json").write_bytes(raw)
        code, text, got = py("""
import studio_file
a = studio_file.load()
res = {"load": a, "state": studio_file.state(), "cant": studio_file.cant_read()}
try:
    studio_file.save({"drives": {"session": "/x"}}); res["save"] = "saved"
except studio_file.Unreadable as e:
    res["save"] = [isinstance(e, OSError), e.words == studio_file.CANT_READ]
out(res)
""", env)
        g = got or {}
        check(f"{label}, no version before: load() is {{}} as before, but state() says 'unreadable' and save() refuses (Unreadable, an OSError)",
              g.get("load") == {} and g.get("state") == "unreadable" and g.get("cant") is True and g.get("save") == [True, True], text)
        code, out_ = run("studio_file.py", "defaults", "--drive", other, env=env)
        check(f"{label}: the first backup's own choice does NOT run over it: it stops with the plain line and the file is untouched",
              code != 0 and "I can't read your settings right now" in out_ and "Traceback" not in out_
              and (home / "studio.json").read_bytes() == raw, out_)
        code, out_ = run("studio_file.py", "set", "--drive", other, env=env)
        check(f"{label}: nor does `set`", code != 0 and "I can't read your settings right now" in out_ and "Traceback" not in out_
              and (home / "studio.json").read_bytes() == raw, out_)
    code, text, got = py(f"""
import studio_file
res = {{"next": studio_file.use_next({str(other)!r}).get("why"), "box": studio_file.set_backup_place({str(other)!r}).get("why"),
       "choose": studio_file.choose_defaults(write=False).get("why")}}
try:
    studio_file.set_offered(2); res["offered"] = "saved"
except studio_file.Unreadable:
    res["offered"] = "raised"
res["marks"] = [studio_file.mark_asked({str(other)!r}), studio_file.learn_drive_facts(), studio_file.follow_drive()]
out(res)
""", env)
    g = got or {}
    check("every writer in studio_file says the same line instead of saving (the report's next drive, the box, the offered naming, the marks)",
          g.get("next") == g.get("box") == g.get("choose") and "can't read your settings" in str(g.get("next"))
          and g.get("offered") == "raised" and g.get("marks") == [False, False, None] and (home / "studio.json").read_bytes() == b"", text)

    # peek, and the one-time switch
    (home / "studio.json").write_text(json.dumps({"drives": {"session": str(big)}, "naming": {"folder_pattern": "{date} {shoot}", "date_format": "%Y-%m-%d", "file_names": "shoot"}}), encoding="utf-8")
    raw = (home / "studio.json").read_bytes()
    code, text, got = py("""
import studio_file
a = studio_file.peek()
out({"naming": a["naming"]["folder_pattern"], "state": studio_file.state()})
""", env)
    check("peek() reads with no side effect: the one-time naming switch shows in the copy handed back and is not saved",
          bool(got) and got["naming"] == "{shoot}_{date}" and got["state"] == "ok" and (home / "studio.json").read_bytes() == raw
          and not prev.exists(), text)
    code, text, got = py("""
import studio_file
a = studio_file.load()
out({"naming": a["naming"]["folder_pattern"]})
""", env)
    check("load() still makes that switch once and saves it, as before", bool(got) and got["naming"] == "{shoot}_{date}"
          and sf(home)["naming"]["since"] == 9 and sf(home)["naming"]["file_names"] == "original", text)

    # no Studio File at all
    for p in home.iterdir():
        p.unlink()
    code, text, got = py("""
import studio_file
out({"load": studio_file.load(), "state": studio_file.state(), "cant": studio_file.cant_read()})
""", env)
    check("no Studio File at all is still a first-timer: {}, state 'none', nothing to stop for",
          bool(got) and got == {"load": {}, "state": "none", "cant": False} and not any(home.iterdir()), text)
    code, out_ = run("studio_file.py", "show", env=env)
    check("and `show` says so, as before", "No Studio File yet" in out_, out_)


def never_a_card(work):
    print("D4: a memory card can't be saved as a place for photos, from any door")
    base, home, env = world(work, "d4", [{"name": "EOS_DIGITAL", "gb": 64, "removable": True, "id": "CARD-A"},
                                         {"name": "CARD_B", "gb": 64, "removable": True, "id": "CARD-B"},
                                         {"name": "Big Kahuna", "id": "BK-1"},
                                         {"name": "Stray", "id": "ST-1"}])
    d = base / "drives"
    (d / "EOS_DIGITAL" / "DCIM" / "100CANON").mkdir(parents=True)
    (d / "CARD_B" / "DCIM" / "100CANON").mkdir(parents=True)
    (d / "CARD_B" / "DCIM" / "100CANON" / "IMG_9001.JPG").write_bytes(b"not yet backed up")
    (d / "Big Kahuna" / "Photo Shoots" / "2026-10-18 Smith" / "copied card" / "DCIM").mkdir(parents=True)
    (d / "Stray" / "DCIM").mkdir(parents=True)                       # a photo drive with a stray camera folder at its top
    (d / "Stray" / ".studio" / "2026-11-01 card").mkdir(parents=True)
    (d / "Stray" / ".studio" / "2026-11-01 card" / "settled.json").write_text("{}")
    pics = base / "folders" / "Pictures"
    (pics / "DCIM").mkdir()
    (pics / "Shoots").mkdir()
    long_ago(d / "CARD_B")

    for flag in ("--drive", "--second"):
        code, out_ = run("studio_file.py", "set", flag, d / "CARD_B", env=env)
        check(f"`set {flag} <a second card>` is refused with the plain line, and nothing is saved",
              code != 0 and "That is a memory card. Photos belong on a drive that never gets formatted." in out_
              and not (home / "studio.json").exists(), out_)
    code, text, got = py(f"""
import studio_file
d = Path({str(d)!r}); pics = Path({str(pics)!r})
why = []
dr = {{}}
res = {{"set_drive": [studio_file.set_drive(dr, "session", d / "CARD_B", why), why, dr],
       "next": studio_file.use_next(str(d / "CARD_B")),
       "cannot": studio_file.cannot_use(d / "CARD_B"),
       "is_card": {{
           "the card": str(studio_file.is_card(d / "CARD_B")), "a folder on the card": str(studio_file.is_card(d / "CARD_B" / "DCIM" / "100CANON")),
           "beside a camera folder in Pictures": studio_file.is_card(pics / "Shoots"), "Pictures itself": studio_file.is_card(pics),
           "a shoot folder on a drive": studio_file.is_card(d / "Big Kahuna" / "Photo Shoots" / "2026-10-18 Smith"),
           "a hand-copied card inside it": studio_file.is_card(d / "Big Kahuna" / "Photo Shoots" / "2026-10-18 Smith" / "copied card"),
           "the drive": studio_file.is_card(d / "Big Kahuna"),
           "a drive in use with a stray camera folder": studio_file.is_card(d / "Stray"),
       }},
       "old test": {{
           "beside a camera folder in Pictures": str(studio_file.card_above(pics / "Shoots")),
           "a hand-copied card": str(studio_file.card_above(d / "Big Kahuna" / "Photo Shoots" / "2026-10-18 Smith" / "copied card")),
           "for place": str(studio_file.card_for_place(d / "CARD_B")),
       }},
       "like in use": [str(studio_file.card_like_in_use(d / "Stray" / "anywhere")), studio_file.card_like_in_use(d / "CARD_B"), studio_file.card_like_in_use(d / "Big Kahuna")],
       "in use": [studio_file.in_use(d / "Stray"), studio_file.in_use(d / "CARD_B"), studio_file.in_use(d / "Big Kahuna")],
       "words": studio_file.CARD_WORDS}}
dr2, why2 = {{}}, []
res["stray saves"] = [studio_file.set_drive(dr2, "session", d / "Stray", why2), why2, dr2]
out(res)
""", env)
    g = got or {}
    ic = g.get("is_card") or {}
    check("set_drive (the one place a drive is saved) refuses the card, appends the reason to `why`, and changes nothing",
          g.get("set_drive") == [False, ["That is a memory card. Photos belong on a drive that never gets formatted."], {}], text)
    check("the report's 'use a different drive next time' and cannot_use refuse it too, saying why and the way out",
          (g.get("next") or {}).get("state") == "stop" and "camera folder (DCIM) at its top" in str((g.get("next") or {}).get("why"))
          and "If it is your photo drive, say so." in str(g.get("cannot")), text)
    check("is_card answers the TOP of the card for the card and for any folder on it",
          ic.get("the card") == str(d / "CARD_B") == ic.get("a folder on the card"), text)
    check("the other direction: a folder beside a camera folder in Pictures, a shoot folder on a drive, a hand-copied card in it and the drive itself are never 'a memory card' to is_card",
          len(ic) == 8 and ic.get("beside a camera folder in Pictures") is None and ic.get("Pictures itself") is None and ic.get("a shoot folder on a drive") is None
          and ic.get("a hand-copied card inside it") is None and ic.get("the drive") is None, text)
    old = g.get("old test") or {}
    check("the old test is unchanged where it is still asked (it walks up: both of those answer 'card' to it, as before)",
          old.get("beside a camera folder in Pictures") == str(pics) and old.get("a hand-copied card", "").endswith("copied card")
          and old.get("for place") == str(d / "CARD_B"), text)
    # v26 drive safety (the review round): a NEW save of such a drive is the moment the one question is asked
    check("a drive the Assistant already uses, with a stray camera folder at its top, is never called a card: is_card says no, card_like_in_use names it (the one question), and a new save of it stops with the reason and the way out",
          ic.get("a drive in use with a stray camera folder") is None and g.get("like in use") == [str(d / "Stray"), None, None]
          and g.get("in use") == [True, False, False]
          and g.get("stray saves") == [False, ["Stray has a camera folder (DCIM) at its top, so I'm treating it as a memory card. If it is your photo drive, say so."], {}], text)
    check("nothing was written onto the card by any of that (no test file, no folder)",
          untouched(d / "CARD_B") and sorted(p.name for p in (d / "CARD_B").iterdir()) == ["DCIM"], sorted(p.name for p in (d / "CARD_B").iterdir()))

    # the ordinary day
    code, out_ = run("studio_file.py", "set", "--drive", d / "Big Kahuna" / "Photo Shoots", env=env)
    saved = sf(home)["drives"] if (home / "studio.json").exists() else {}
    check("the ordinary day: a real drive is saved exactly as before",
          code == 0 and saved.get("session") == str(d / "Big Kahuna" / "Photo Shoots") and "Sessions go on" in out_, out_)
    if not WINDOWS:
        check("and on a Mac the drive's name, its own ID and the folder's place on it are now kept beside the path",
              saved.get("session_label") == "Big Kahuna" and saved.get("session_id") == "BK-1" and saved.get("session_rel") == "Photo Shoots", saved)
        check("the plain-words mirror still shows the path alone on a Mac, as before",
              "`" + str(d / "Big Kahuna" / "Photo Shoots") + "`\n" in (home / "studio-file.md").read_text(encoding="utf-8"),
              (home / "studio-file.md").read_text(encoding="utf-8")[:400])
    code, out_ = run("studio_file.py", "cards", env=env)
    check("`cards` lists the cards that are in, as before (a drive with a camera folder at its top among them)",
          code == 0 and "EOS_DIGITAL" in out_ and "CARD_B" in out_ and "Big Kahuna" not in out_, out_)
    base2, home2, env2 = world(work, "d4-no-id", [{"name": "Plain Drive", "id": None}])
    code, out_ = run("studio_file.py", "set", "--drive", base2 / "drives" / "Plain Drive", env=env2)
    check("a drive with no ID the computer can read is saved as before, with nothing new beside the path",
          code == 0 and sorted(sf(home2)["drives"]) == (["session", "session_label"] if WINDOWS else ["session"]),      # (a PC has always kept its name)
          sf(home2)["drives"] if (home2 / "studio.json").exists() else out_)


def blank_card(work):
    print("D5: a blank card called Untitled or NO NAME is never chosen with nobody asked")
    for name in ("Untitled", "NO NAME", "Untitled 2"):
        base, home, env = world(work, "d5-" + name.replace(" ", "-"), [{"name": name, "gb": 256, "id": "BLANK-1"}])
        blank = base / "drives" / name
        card = base / "card"
        (card / "DCIM").mkdir(parents=True)
        long_ago(blank)
        code, out_ = run("studio_file.py", "defaults", "--dry-run", env=env)
        check(f"one thing plugged in, called {name}, with nothing on it: the one yes-or-no question, not a choice",
              code == 3 and "ASK is-this-the-drive" in out_ and f"Should your photos go on {name}?" in out_ and "WOULD CHOOSE" not in out_, out_)
        check("and nothing was written to it to find that out", untouched(blank) and not (home / "studio.json").exists(), sorted(p.name for p in blank.iterdir()))
    code, text, got = py("""
import studio_file
out([[d["name"], d["blank_name"], d["maybe_card"]] for d in studio_file.drives()])
""", env)
    check("drives() rows gain blank_name; maybe_card means what it meant", got == [["Untitled 2", True, False]], text)
    code, out_ = run("studio_file.py", "defaults", "--drive", blank, env=env)
    saved = sf(home) if (home / "studio.json").exists() else {}
    check("their yes (`defaults --drive`) saves it, and is remembered by the drive's own ID so it is asked once",
          code == 0 and "CHOSE:" in out_ and saved.get("drives", {}).get("session") == str(blank)
          and (WINDOWS or [m.get("id") for m in saved["drives"].get("asked", [])] == ["BLANK-1"]), out_)
    if not WINDOWS:
        code, text, got = py(f"""
import studio_file
p = {str(blank)!r}
res = {{"asked": studio_file.asked(p), "blank": [d["blank_name"] for d in studio_file.drives()], "mine": studio_file.mine(p), "is_card": studio_file.is_card(p)}}
(Path(p) / "DCIM").mkdir()                    # it goes into a camera after all
res["asked, now a card"] = studio_file.asked(p)
out(res)
""", env)
        g = got or {}
        check("that yes only stops the question: the drive is not marked mine, and the mark no longer counts the moment it shows a camera folder",
              g.get("asked") is True and g.get("blank") == [False] and g.get("mine") is False and g.get("asked, now a card") is False, text)

    # the ordinary day
    base, home, env = world(work, "d5-named", [{"name": "Big Kahuna", "id": "BK"}])
    code, out_ = run("studio_file.py", "defaults", "--dry-run", env=env)
    check("the ordinary day: one named drive is chosen with nothing asked, as before",
          code == 0 and "WOULD CHOOSE:" in out_ and "Big Kahuna" in out_ and "right on the drive" in out_, out_)
    base, home, env = world(work, "d5-shoots", [{"name": "Untitled", "id": "U"}])
    for n in ("2026-01-02 Jones", "2026-02-03 Smith", "2026-03-04 Lee"):
        (base / "drives" / "Untitled" / "Photo Shoots" / n).mkdir(parents=True)
    code, out_ = run("studio_file.py", "defaults", "--dry-run", env=env)
    check("a drive called Untitled that already holds their shoots is not blank: chosen as before",
          code == 0 and "WOULD CHOOSE:" in out_ and "in Photo Shoots" in out_, out_)
    base, home, env = world(work, "d5-reader", [{"name": "LEXAR", "gb": 128, "removable": True, "id": "LX"}])
    code, out_ = run("studio_file.py", "defaults", "--dry-run", env=env)
    check("a drive the computer names as a card reader is asked about, as before", code == 3 and "ASK is-this-the-drive" in out_, out_)


def my_drive(work):
    print("T5: a drive with a camera folder at its top has a way out, and the reason is said")
    base, home, env = world(work, "t5", [{"name": "CARD", "gb": 64, "removable": True, "id": "C-1"},
                                         {"name": "My Passport", "id": "MP-1"},
                                         {"name": "No Number", "id": None}])
    d = base / "drives"
    (d / "CARD" / "DCIM").mkdir(parents=True)
    (d / "My Passport" / "DCIM").mkdir(parents=True)                # a stray camera folder at the top of a photo drive
    (d / "My Passport" / "Photo Shoots").mkdir()
    (d / "No Number" / "DCIM").mkdir(parents=True)
    code, out_ = run("studio_file.py", "defaults", "--dry-run", "--source", d / "CARD", env=env)
    check("left off the list because it looks like a card: the reason and the way out are told to the Assistant, quietly",
          code == 4 and "ASK no-drive" in out_ and "NOT OFFERED: My Passport: My Passport has a camera folder (DCIM) at its top, so I'm treating it as a memory card. If it is your photo drive, say so." in out_
          and "set --mine" in out_ and "NOT OFFERED: CARD:" not in out_, out_)
    code, out_ = run("studio_file.py", "set", "--drive", d / "My Passport" / "Photo Shoots", env=env)
    check("`set --drive` on it is refused as a card, with the way out for the Assistant", code != 0 and "That is a memory card." in out_ and "set --mine" in out_, out_)
    code, out_ = run("studio_file.py", "set", "--mine", d / "No Number", env=env)
    check("a drive with no ID of its own can't be marked, and the command says so",
          code != 0 and "can't tell that drive apart" in out_ and not (home / "studio.json").exists(), out_)
    code, out_ = run("studio_file.py", "set", "--mine", "My Passport", env=env)
    marks = sf(home)["drives"].get("mine") if (home / "studio.json").exists() else None
    check("after their yes, `set --mine \"My Passport\"` (by name or path) remembers the drive by its own ID",
          code == 0 and marks == [{"id": "MP-1", "name": "My Passport"}], out_)
    code, text, got = py(f"""
import studio_file
d = Path({str(d)!r})
res = {{"drives": [x["name"] for x in studio_file.drives()], "cards_in": [c["name"] for c in studio_file.cards_in()],
       "is_card": [studio_file.is_card(d / "My Passport"), str(studio_file.is_card(d / "CARD"))],
       "for place": [studio_file.card_for_place(d / "My Passport" / "Photo Shoots"), str(studio_file.card_for_place(d / "CARD"))],
       "old test": str(studio_file.card_above(d / "My Passport" / "Photo Shoots")),
       "mine": [studio_file.mine(d / "My Passport" / "Photo Shoots"), studio_file.mine(d / "CARD")],
       "box": studio_file.set_backup_place(str(d / "My Passport" / "Photo Shoots")).get("state"),
       "card box": studio_file.set_backup_place(str(d / "CARD")).get("why")}}
out(res)
""", env)
    g = got or {}
    check("then it is a drive everywhere: listed by drives(), not among cards_in(), not a card to is_card or to the three old places, and the box saves it",
          g.get("drives") == ["My Passport"] and g.get("cards_in") == ["CARD", "No Number"] and g.get("is_card") == [None, str(d / "CARD")]
          and g.get("for place") == [None, str(d / "CARD")] and g.get("mine") == [True, False] and g.get("box") == "saved", text)
    check("every card is still a card (the box refuses the real one with its line), and the old test itself is unchanged",
          g.get("card box") == "That is a memory card. Photos belong on a drive that never gets formatted."
          and g.get("old test") == str(d / "My Passport"), text)
    code, out_ = run("studio_file.py", "cards", env=env)
    check("`cards` no longer shows that drive as a card to back up", "My Passport" not in out_ and "CARD" in out_, out_)
    base2, home2, env2 = world(work, "t5-plain", [{"name": "Big Kahuna", "id": "BK"}])
    code, out_ = run("studio_file.py", "set", "--mine", base2 / "drives" / "Big Kahuna", env=env2)
    check("the mark is only accepted while the drive really has a camera folder at its top (otherwise nothing needs it)",
          code != 0 and "already treated as a drive" in out_ and not (home2 / "studio.json").exists(), out_)
    code, out_ = run("studio_file.py", "defaults", "--dry-run", env=env2)
    check("nothing is asked or said of anyone whose drive has no camera folder", code == 0 and "NOT OFFERED" not in out_ and "WOULD CHOOSE" in out_, out_)


def the_drive_by_its_id(work):
    print("T6, T8: the saved photo drive is known by its own ID (a Mac)")
    if WINDOWS:
        return skip("the drive by its ID", "these are the Mac half; a PC already keeps the drive's number and is untouched")
    base, home, env = world(work, "t8", [{"name": "My Passport", "id": "DRIVE-A"}])
    at = base / "drives" / "My Passport"
    (at / "Photo Shoots").mkdir()
    code, out_ = run("studio_file.py", "set", "--drive", at / "Photo Shoots", env=env)
    py(f"import studio_file; studio_file.set_backup_place({str(at / 'Photo Shoots')!r})", env)      # the box's first Start: the naming goes on file
    ask = f"""
import studio_file
d = studio_file.load().get("drives") or {{}}
t = studio_file.drive_today(d, "session")
out({{"today": t, "moved": studio_file.drive_moved(d, "session"), "id": d.get("session_id"), "path": d.get("session")}})
"""
    code, text, got = py(ask, env)
    g = got or {}
    check("the ordinary day: the saved drive at its usual path is 'same', and nothing is said",
          (g.get("today") or {}).get("state") == "same" and g.get("moved") is None and g.get("id") == "DRIVE-A", text)

    # another drive of the same name sits at that path (T8)
    plug(base, [{"name": "My Passport", "id": "DRIVE-B"}])
    code, text, got = py(ask, env)
    g = got or {}
    words = (g.get("today") or {}).get("words") or ""
    check("a DIFFERENT drive at the saved path, the saved one not plugged in: 'other', and drive_moved says so in plain words (so the backup stops before anything is written)",
          (g.get("today") or {}).get("state") == "other" and g.get("moved") == words
          and words.startswith("The drive called My Passport that is plugged in today is not the one your photos go on.")
          and "pick it again in the box, or tell the Assistant" in words, text)
    plug(base, [{"name": "My Passport", "id": None}])
    code, text, got = py(ask, env)
    check("'can't tell' is never a stop: when today's ID can't be read, the answer is 'same'",
          ((got or {}).get("today") or {}).get("state") == "same" and (got or {}).get("moved") is None, text)
    # an explicit pick is their yes
    plug(base, [{"name": "My Passport", "id": "DRIVE-B"}])
    code, text, got = py(f"""
import studio_file
p = {str(at / "Photo Shoots")!r}
a = studio_file.set_backup_place(p)
ida = studio_file.load()["drives"].get("session_id")
b = studio_file.set_backup_place(p, picked=True)
d = studio_file.load()["drives"]
out({{"not picked": [a["state"], ida], "picked": [b["state"], d.get("session_id")], "today": studio_file.drive_today(d, "session")["state"], "moved": studio_file.drive_moved(d, "session")}})
""", env)
    g = got or {}
    check("the box opening filled in (not picked) leaves the facts alone; picking the drive in this opening saves the new drive's facts though the path is the same, and the next start goes through",
          g.get("not picked") == ["same", "DRIVE-A"] and g.get("picked") == ["same", "DRIVE-B"] and g.get("today") == "same" and g.get("moved") is None, text)
    plug(base, [{"name": "My Passport", "id": "DRIVE-C"}])
    code, out_ = run("studio_file.py", "set", "--drive", at / "Photo Shoots", env=env)
    check("`set --drive` in the chat is an explicit pick too: the facts are saved again for the same path",
          code == 0 and sf(home)["drives"].get("session_id") == "DRIVE-C", out_)

    # the same drive under another name (T6)
    renamed = base / "drives" / "My Passport 1"
    at.rename(renamed)
    plug(base, [{"name": "My Passport 1", "id": "DRIVE-C"}])
    code, text, got = py(ask, env)
    g = got or {}
    check("the SAME drive plugged in under another name: 'elsewhere', with the saved folder where it is today; nothing stops",
          (g.get("today") or {}).get("state") == "elsewhere" and (g.get("today") or {}).get("path") == str(renamed / "Photo Shoots")
          and g.get("moved") is None, text)
    code, text, got = py("""
import studio_file
got = studio_file.follow_drive("session")
d = studio_file.load()["drives"]
out({"followed": got, "session": d.get("session"), "id": d.get("session_id"), "again": studio_file.follow_drive("session"),
     "note": studio_file.load()["notes"][-1]["note"]})
""", env)
    g = got or {}
    check("follow_drive saves the path it has today (once), with a note; nothing is moved on the drive",
          g.get("followed") == str(renamed / "Photo Shoots") == g.get("session") and g.get("id") == "DRIVE-C"
          and g.get("again") is None and "another name" in str(g.get("note")), text)
    plug(base, [])
    code, text, got = py(ask, env)
    check("not plugged in at all: 'away' (the preflight says so, as before)",
          ((got or {}).get("today") or {}).get("state") in ("away", "same") and (got or {}).get("moved") is None, text)

    # a Studio File from before: a path and no ID
    base, home, env = world(work, "t8-old", [{"name": "Big Kahuna", "id": "BK-9"}])
    place = base / "drives" / "Big Kahuna"
    old = {"drives": {"session": str(place)}, "naming": {"folder_pattern": "{shoot}_{date}", "date_format": "%m-%d-%y",
                                                         "file_names": "original", "since": 9, "files_since": 12}}
    (home / "studio.json").write_text(json.dumps(old, indent=1, ensure_ascii=False), encoding="utf-8")
    raw = (home / "studio.json").read_bytes()
    code, text, got = py(ask, env)
    check("a Studio File with no ID on file (every one today) is 'same', and a plain read adds nothing to it",
          ((got or {}).get("today") or {}).get("state") == "same" and (home / "studio.json").read_bytes() == raw, text)
    plug(base, [{"name": "Big Kahuna", "id": "SOMETHING-ELSE"}])
    code, text, got = py(ask, env)
    check("and stays 'same' whatever is at the path, until it has learned the drive's ID", ((got or {}).get("today") or {}).get("state") == "same", text)
    plug(base, [{"name": "Big Kahuna", "id": "BK-9"}])
    code, text, got = py("""
import studio_file
a = studio_file.learn_drive_facts("session")
d = studio_file.load()["drives"]
out({"learned": a, "id": d.get("session_id"), "label": d.get("session_label"), "rel": d.get("session_rel"), "again": studio_file.learn_drive_facts("session")})
""", env)
    check("learn_drive_facts (called by a backup that has passed its checks) adds the ID once",
          got == {"learned": True, "id": "BK-9", "label": "Big Kahuna", "rel": "", "again": False}, text)


def a_pc_and_its_letters(work):
    print("T6, T8, T5 on a PC (played on any computer): the saved drive by its number, whatever letter it has today, and called by its name")
    base, home, env = world(work, "pc-letters")
    code, text, got = py("""
import studio_file, this_computer
this_computer.WINDOWS = True
def vol(letter, name, num, **k):
    return dict({"path": letter + ":\\\\", "name": name, "shown": name + " (" + letter + ":)", "total": 9, "free": 9, "system": False,
                 "removable": False, "id": num}, **k)
now = []
this_computer.volumes = lambda: now
if os.name != "nt":                      # a Mac playing a PC: paths are put together and taken apart the PC's way
    import ntpath
    from pathlib import PureWindowsPath
    this_computer.os = type("os", (), dict(vars(os), path=ntpath, sep=chr(92)))
    ntpath.abspath = ntpath.realpath = ntpath.normpath
d = {"session": "E:" + chr(92) + "CLIENT WORK", "session_id": "PHOTO", "session_label": "G PAPA"}
def look(*vols):
    now[:] = [vol("C", "Windows", "SYS", system=True)] + list(vols)
    t = studio_file.drive_today(d, "session")
    return [t["state"], str(t["path"]).replace("/", chr(92)).replace(chr(92) * 2, chr(92)), t["words"] or "", studio_file.drive_moved(d, "session") or ""]
res = {"same": look(vol("E", "G PAPA", "PHOTO")), "elsewhere": look(vol("E", "EOS_DIGITAL", "CARD"), vol("F", "G PAPA", "PHOTO")),
       "other": look(vol("E", "LaCie", "OTHER")), "away": look(), "no number": look(vol("E", "G PAPA", None))}
now[:] = [vol("C", "Windows", "SYS", system=True), vol("E", "My Passport", "MP-1")]
called = getattr(this_computer, "drive_called", this_computer.drive_words)
res["called"] = [called(x + ":" + chr(92) + "Shoots") for x in "ECQ"]
out(res)
""", env)
    g = got or {}
    at_e = "E:\\CLIENT WORK"
    check("the drive at its own letter: the same; nothing there: away", (g.get("same") or [])[:2] == ["same", at_e] and (g.get("away") or [None])[0] == "away", text)
    check("the memory card took its letter: found by its number under the letter it has today",
          (g.get("elsewhere") or [])[:2] == ["elsewhere", "F:\\CLIENT WORK"], text)
    check("another drive at its letter, the saved one not plugged in: 'other', in plain words",
          (g.get("other") or [None])[0] == "other" and "G PAPA isn't plugged in" in g["other"][2] and g["other"][2] == g["other"][3], text)
    check("a number that can't be read today is \"can't tell\": never a stop", (g.get("no number") or []) == ["same", at_e, "", ""], text)
    check("a drive that IS plugged in is called by its name, never \"the drive that was E:\"; the computer's own disk has none",
          g.get("called") == ["My Passport (E:)", None, "the drive that was Q:"], text)


def found_again(work):
    print("T16: with the settings lost, the Assistant's work on a drive is found, and used only on their yes")
    base, home, env = world(work, "t16", [{"name": "Big Kahuna", "id": "BK"}, {"name": "Empty One", "id": "E1"}])
    big = base / "drives" / "Big Kahuna"
    for kit in ("Beach_11-22-26", "Aurora_11-20-26", "Hannah_10-01-26"):
        (big / "The Assistant" / "Your Content" / kit / ".kit").mkdir(parents=True)
    (big / "The Assistant" / "Your Content" / "loose folder").mkdir()
    (big / "The Assistant" / ".studio").mkdir()
    for n in ("2026-11-01 card", "2026-11-08 card"):
        (big / ".studio" / n).mkdir(parents=True)
        (big / ".studio" / n / "manifest.json").write_text("{}")
    (big / ".studio" / "not a backup").mkdir()
    long_ago(big, base / "drives" / "Empty One")
    code, text, got = py("""
import studio_file, posts
out({"found": studio_file.find_existing(), "names": [list(studio_file.ASSISTANT_NAMES), list(studio_file.CONTENT_NAMES)],
     "posts": [posts.HOME_NAME, [posts.CONTENT_NAME] + list(posts.OLD_CONTENT_NAMES)],
     "words": [studio_file.found_words(), studio_file.FOUND_WORDS]})
""", env)
    g = got or {}
    f = (g.get("found") or [{}])[0]
    check("find_existing looks at the top of each drive (and one folder down, see joined_found_again) and says what is there: the Assistant folder, its post kits, the backups",
          len(g.get("found") or []) == 1 and f.get("drive") == "Big Kahuna" and f.get("home") == str(big / "The Assistant")
          and f.get("kits") == 3 and f.get("backups") == 2
          and f.get("words") == "an Assistant folder with 3 post kits and 2 backups on Big Kahuna", text)
    check("the folder names it looks for are the ones posts.py makes (held equal), and a page has one plain line to say",
          g.get("names", [[], []])[0][0] == g.get("posts", [None])[0] and g.get("names", [[], []])[1] == g.get("posts", [None, None])[1]
          and g.get("words", [None])[0] == "I found an Assistant folder on Big Kahuna from before. Say hi to the Assistant and it will pick it up."
          and "from before" in str(g.get("words", [None, None])[1]), text)
    code, out_ = run("studio_file.py", "found", env=env)
    check("`studio_file.py found` prints it with the command for their yes, and writes nothing (a look)",
          code == 0 and "FOUND: Big Kahuna | an Assistant folder with 3 post kits and 2 backups on Big Kahuna" in out_
          and "studio_file.py adopt" in out_ and "--home" in out_ and "--place" in out_
          and not any(home.iterdir()) and untouched(big, base / "drives" / "Empty One"), out_)
    code, out_ = run("studio_file.py", "adopt", "--home", big / "The Assistant", "--place", big, env=env)
    now = sf(home) if (home / "studio.json").exists() else {}
    check("on their yes, `adopt` uses what is there: the Assistant folder and the place for backups; no folder is made",
          code == 0 and "ADOPTED" in out_ and now.get("posts", {}).get("home") == str(big / "The Assistant")
          and now.get("drives", {}).get("session") == str(big) and now.get("naming", {}).get("folder_pattern") == "{shoot}_{date}"
          and sorted(p.name for p in big.iterdir()) == [".studio", "The Assistant"], out_)
    code, out_ = run("studio_file.py", "adopt", "--home", big / "The Assistant", "--place", big, env=env)
    raw = (home / "studio.json").read_bytes()
    check("run twice it writes once", code == 0 and "SAME" in out_, out_)
    code, out_ = run("studio_file.py", "adopt", "--place", base / "drives" / "Empty One", env=env)
    check("it never changes a place that is already on file", code != 0 and "already on file" in out_ and (home / "studio.json").read_bytes() == raw, out_)
    code, out_ = run("studio_file.py", "found", env=env)
    check("and then `found` has nothing new to say", "NONE:" in out_, out_)

    # an unreadable Studio File with no version before: their yes is the way out
    for p in home.iterdir():
        p.unlink()
    (home / "studio.json").write_bytes(b'{"drives": {"sess')
    code, out_ = run("studio_file.py", "found", env=env)
    check("with settings that can't be read, `found` says so and still lists what is there",
          "SETTINGS: there, and can't be read" in out_ and "FOUND: Big Kahuna" in out_ and (home / "studio.json").read_bytes() == b'{"drives": {"sess', out_)
    code, out_ = run("studio_file.py", "adopt", "--home", base / "drives" / "Empty One", env=env)
    check("`adopt` pointed at something that is not an Assistant folder saves nothing and leaves the unreadable file exactly where it is",
          code != 0 and "STOP:" in out_ and (home / "studio.json").read_bytes() == b'{"drives": {"sess'
          and sorted(p.name for p in home.iterdir()) == ["studio.json"], out_)
    code, out_ = run("studio_file.py", "adopt", "--home", big / "The Assistant", "--place", big, env=env)
    aside = [p for p in home.iterdir() if p.name.startswith("studio.damaged-")]
    check("and `adopt`, on their yes, sets the unreadable file aside (never deleted) and starts the settings from what was found",
          code == 0 and len(aside) == 1 and aside[0].read_bytes() == b'{"drives": {"sess'
          and sf(home).get("posts", {}).get("home") == str(big / "The Assistant"), out_)

    # the ordinary day: a brand-new photographer
    base, home, env = world(work, "t16-new", [{"name": "Big Kahuna", "id": "BK"}])
    code, text, got = py("""
import studio_file
out({"found": studio_file.find_existing(), "words": studio_file.found_words()})
""", env)
    check("a brand-new photographer with nothing on their drives: nothing found, nothing said", got == {"found": [], "words": None}, text)
    code, out_ = run("studio_file.py", "found", env=env)
    check("and `found` says NONE and writes nothing", code == 0 and out_.startswith("NONE:") and not any(home.iterdir()), out_)
    code, out_ = run("studio_file.py", "defaults", "--dry-run", env=env)
    check("and they are asked exactly what they are asked today (nothing)", code == 0 and "WOULD CHOOSE:" in out_, out_)


def no_test_file(work):
    print("N3: working out which drive to use writes nothing onto drives nobody has chosen")
    base, home, env = world(work, "n3-two", [{"name": "Drive One", "id": "D1"}, {"name": "Drive Two", "gb": 4000, "id": "D2"},
                                             {"name": "Locked", "id": "D3", "read_only": True}])
    d = base / "drives"
    long_ago(d / "Drive One", d / "Drive Two", d / "Locked")
    code, out_ = run("studio_file.py", "defaults", "--dry-run", env=env)
    check("several drives: 'Which drive?' is asked, with the drive that can only be read named as not offered, as before",
          code == 3 and "ASK which-drive" in out_ and "Drive One" in out_ and "Drive Two" in out_
          and "NOT OFFERED: Locked: I can't save photos to Locked: it can be read but not written to." in out_, out_)
    check("and no test file was made on any of them to find that out", untouched(d / "Drive One", d / "Drive Two", d / "Locked"),
          [sorted(p.name for p in (d / n).iterdir()) for n in ("Drive One", "Drive Two", "Locked")])
    code, text, got = py(f"""
import studio_file
d = Path({str(d)!r})
out({{"look": [studio_file.can_write(d / "Drive One", probe=False), studio_file.can_write(d / "Locked", probe=False), studio_file.can_write(d / "nope", probe=False)],
     "cannot": studio_file.cannot_use(d / "Locked", probe=False)}})
""", env)
    check("can_write(probe=False) answers without writing: yes for a drive that can be written, no for one that can only be read or is not there",
          bool(got) and got["look"] == [True, False, False] and "can be read but not written to" in str(got["cannot"])
          and untouched(d / "Drive One", d / "Locked"), text)

    base, home, env = world(work, "n3-one", [{"name": "Big Kahuna", "id": "BK"}])
    one = base / "drives" / "Big Kahuna"
    long_ago(one)
    code, out_ = run("studio_file.py", "defaults", "--dry-run", env=env)
    check("one drive, a dry run: WOULD CHOOSE as before, and nothing was written to it", code == 0 and "WOULD CHOOSE:" in out_ and untouched(one), out_)
    code, text, got = py(f"""
import studio_file
seen = []
real = studio_file.Path.write_text
def spy(self, *a, **k):
    if self.name == ".studio-write-test":
        seen.append(str(self.parent))
    return real(self, *a, **k)
studio_file.Path.write_text = spy
got = studio_file.choose_defaults()
out({{"state": got["state"], "tested": seen, "left": sorted(p.name for p in Path({str(one)!r}).iterdir())}})
""", env)
    check("the real choice still makes its write test, once, on the one place it is about to use, and removes it",
          bool(got) and got["state"] == "chose" and got["tested"] == [str(one)] and got["left"] == [], text)
    if not WINDOWS and not (hasattr(os, "geteuid") and os.geteuid() == 0):
        base, home, env = world(work, "n3-ro", [{"name": "Windows Drive", "id": "W"}])
        ro = base / "drives" / "Windows Drive"
        os.chmod(ro, 0o555)
        try:
            code, out_ = run("studio_file.py", "defaults", "--dry-run", env=env)
        finally:
            os.chmod(ro, 0o755)
        check("the only drive can't be written to: the same answer as before (said first, then where should photos go)",
              code == 4 and "ASK no-drive" in out_ and "I can't save photos to Windows Drive: it can be read but not written to." in out_, out_)


# ================================================================ where.py

def records_for(recs, name, was=None, settled_when=None, finished=None, log_only=False):
    r = recs / name
    r.mkdir(parents=True)
    (r / "manifest.json").write_text(json.dumps({"finished": finished, "files": {}, "source": name}), encoding="utf-8")
    if was is not None:
        if log_only:
            (r / "settle-log.json").write_text(json.dumps({"session_was": str(was), "status": "moving"}), encoding="utf-8")
        else:
            (r / "settled.json").write_text(json.dumps({"session_was": str(was), "when": settled_when}), encoding="utf-8")
    return r


def two_backups_one_name(work):
    print("D19: two backups that shared a day-folder name")
    base, home, env = world(work, "d19")
    place = base / "drives" / "G PAPA"
    recs = place / ".studio"
    day = place / "2026-06-05 card"
    # card A: stuck (records already moved under the day's own name, never marked put away). card B: put away since.
    a = records_for(recs, "2026-06-05 card", was=day, finished="2026-06-05T10:00:00", log_only=True)
    b = records_for(recs, "2026-06-05 card 2", was=day, settled_when="2026-06-05T16:30:00", finished="2026-06-05T16:20:00")
    other = records_for(recs, "2026-06-04 card", was=place / "2026-06-04 card", settled_when="2026-06-04T12:00:00")
    ask = """
import where
res = {}
for label, arg in ARGS:
    try:
        root, st = where.locate(arg); res[label] = [str(root), st.name]
    except SystemExit as e:
        res[label] = "STOP"
out(res)
"""
    code, text, got = py(f"ARGS = [('day', {str(day)!r}), ('a records', {str(a)!r}), ('b records', {str(b)!r}), ('other day', {str(place / '2026-06-04 card')!r}), ('nothing', {str(place / 'no such day')!r})]" + ask, env)
    g = got or {}
    check("the day folder both backups used leads to the records of the backup that was put away LAST (card B), not to whichever carries the name",
          g.get("day") == [str(place), "2026-06-05 card 2"], text)
    check("a records folder given by itself, another day's folder, and a day with no records all answer as before",
          g.get("a records") == [str(place), "2026-06-05 card"] and g.get("b records") == [str(place), "2026-06-05 card 2"]
          and g.get("other day") == [str(place), "2026-06-04 card"] and g.get("nothing") == "STOP", text)
    # a records folder that carries the name but was made in ANOTHER day folder is not the answer when one agrees
    c = records_for(recs, "2026-06-07 card", was=place / "some other name", settled_when="2026-06-09T09:00:00")
    d = records_for(recs, "2026-06-07 card 2", was=place / "2026-06-07 card", settled_when="2026-06-07T09:00:00")
    code, text, got = py(f"ARGS = [('day', {str(place / '2026-06-07 card')!r})]" + ask, env)
    check("among several, the records whose own marker names that day folder win over a folder that only carries the name",
          (got or {}).get("day") == [str(place), "2026-06-07 card 2"], text)

    # the ordinary day: one set of records, the drive at another path, the day folder typed in other capitals
    base2, home2, env2 = world(work, "d19-one")
    was_at = base2 / "drives" / "Old Name"
    now_at = base2 / "drives" / "New Name"
    recs2 = now_at / ".studio"
    records_for(recs2, "2026-10-24 Saturday Card", was=was_at / "2026-10-24 Saturday Card", settled_when="2026-10-24T23:00:00")
    records_for(recs2, "2026-10-25 card", was=was_at / "2026-10-25 card", settled_when="2026-10-25T23:00:00")
    code, text, got = py(f"ARGS = [('as typed', {str(now_at / '2026-10-24 Saturday Card')!r}), ('other capitals', {str(now_at / '2026-10-24 saturday card')!r}), ('second', {str(now_at / '2026-10-25 card')!r})]" + ask, env2)
    g = got or {}
    insensitive = (recs2 / "2026-10-24 SATURDAY CARD").exists()
    check("one set of records, with the drive at another path today: located exactly as before",
          g.get("as typed") == [str(now_at), "2026-10-24 Saturday Card"] and g.get("second") == [str(now_at), "2026-10-25 card"], text)
    if insensitive:
        check("and with the day folder typed in other capitals (a drive that ignores them): the same records, as before",
              isinstance(g.get("other capitals"), list) and g["other capitals"][1].lower() == "2026-10-24 saturday card", text)
    # settled under another name, drive back under another path: found by the day's name, never by the mount path
    records_for(recs2, "2026-10-26 card 2", was=was_at / "2026-10-26 card", settled_when="2026-10-26T23:00:00")
    code, text, got = py(f"ARGS = [('renamed drive', {str(now_at / '2026-10-26 card')!r})]" + ask, env2)
    check("records put away under another name are still found when the drive comes back under another name (by the day's name, never the mount path)",
          (got or {}).get("renamed drive") == [str(now_at), "2026-10-26 card 2"], text)


def where_today(work):
    print("T6: a list that remembers where a backup is finds it on the same drive under another name")
    base, home, env = world(work, "t6", [{"name": "Big Kahuna", "id": "BK-1"}])
    place = base / "drives" / "Big Kahuna" / "Photo Shoots" / ".studio" / "2026-11-01 card"
    place.mkdir(parents=True)
    code, text, got = py(f"""
import where
p = {str(place)!r}
out({{"note": where.drive_note(p), "today": str(where.today(p, where.drive_note(p))), "no note": str(where.today(p)), "own disk": where.drive_note({str(home)!r}),
     "nothing": [where.today(None), where.today("")]}})
""", env)
    g = got or {}
    note = g.get("note") or {}
    check("drive_note keeps the drive's name, its own ID and the folder's place on it; None on the computer's own disk",
          note.get("name") == "Big Kahuna" and note.get("id") == "BK-1" and note.get("rel") == "Photo Shoots/.studio/2026-11-01 card"
          and g.get("own disk") is None, text)
    check("the ordinary day: a folder that is where it was is found there, with or without a note",
          g.get("today") == str(place) == g.get("no note") and g.get("nothing") == [None, None], text)
    (base / "drives" / "Big Kahuna").rename(base / "drives" / "Big Kahuna 1")
    plug(base, [{"name": "Big Kahuna 1", "id": "BK-1"}, {"name": "Big Kahuna", "id": "ANOTHER"}])
    (base / "drives" / "Big Kahuna" / "Photo Shoots").mkdir(parents=True, exist_ok=True)
    code, text, got = py(f"""
import where
p = {str(place)!r}; note = {json.dumps(note)}
out({{"today": str(where.today(p, note)), "no note": where.today(p), "by name only": where.today(p, {{"name": "Big Kahuna", "rel": note["rel"]}}),
     "wrong id": where.today(p, dict(note, id="NOT-PLUGGED-IN"))}})
""", env)
    g = got or {}
    there = base / "drives" / "Big Kahuna 1" / "Photo Shoots" / ".studio" / "2026-11-01 card"
    check("the drive comes back under another name: the same place on it is found by the drive's own ID",
          g.get("today") == str(there), text)
    check("a row with no note is not guessed at; a note with an ID is only ever matched by that ID (never another drive of the same name)",
          "today" in g and g.get("no note") is None and g.get("wrong id") is None and g.get("by name only") is None, text)


# ================================================================ fresh.py

def holds(work):
    print("N17: a page server does not start over for an update while work is in hand")
    if WINDOWS:
        return skip("holds", "on a PC a restart starts a new program; this test stands in for the Mac's swap only")
    base, home, env = world(work, "n17")
    new = base / "new-code"
    new.mkdir()
    (new / "serve_report.py").write_text("print('new code')\n", encoding="utf-8")
    (home / "code-home.txt").write_text(str(new), encoding="utf-8")       # "an update": the Assistant lives elsewhere now
    code, text, got = py("""
import io, threading
sys.argv = ["serve_report.py", "x"]
import fresh
swapped = []
fresh.os.execv = lambda exe, argv: swapped.append([a.rsplit("/", 1)[-1] for a in argv])     # never a real swap in a test
fresh.this_computer.stop_scripts = lambda: None
class Handler:
    def __init__(self): self.wfile = io.BytesIO()
    class server: server_address = ("127.0.0.1", 0)
    def send_response(self, *a): pass
    def send_header(self, *a): pass
    def end_headers(self): pass
res = {"stale": fresh.stale(), "holding at first": fresh.holding()}
h = fresh.hold("renames")
k = Handler()
res["held"] = [fresh.holding(), fresh.restart(k), len(k.wfile.getvalue()), list(swapped)]
with fresh.hold("a second piece of work"):
    res["two"] = sorted(fresh.holding())
h.release(); h.release()
res["released"] = fresh.holding()
old = fresh.hold("work that hangs"); old.since -= 601
res["ten minutes"] = fresh.holding()
k = Handler()
res["restart"] = [fresh.restart(k), b"One moment" in k.wfile.getvalue()]
for i in range(60):
    if swapped: break
    time.sleep(0.1)
res["swapped"] = swapped
out(res)
""", env)
    g = got or {}
    check("with a hold open, the request that noticed the update is answered by the code already running: no 'One moment', no start-over",
          g.get("stale") is True and g.get("holding at first") == [] and g.get("held") == [["renames"], False, 0, []], text)
    check("holds can overlap, release twice harmlessly, and one older than ten minutes no longer counts",
          g.get("two") == ["a second piece of work", "renames"] and g.get("released") == [] and g.get("ten minutes") == [], text)
    check("the ordinary day: with nothing in hand the server starts over exactly as before",
          g.get("restart") == [True, True] and len(g.get("swapped") or []) == 1 and "serve_report.py" in g["swapped"][0], text)


# ================================================================ the review round (Dec 23): what two reviewers found

def a_save_that_fails_or_stops(work):
    print("review: a damaged record is never moved away before the new one is in place, and missing + a good version before is never 'nothing there'")
    base, home, env = world(work, "rf-failed-save")
    code, text, got = py(f"""
import builtins, record_file, this_computer
d = Path({str(base)!r}) / "recs"; d.mkdir()
good = {{"shoots": ["Aurora", "Hannah"], "n": 2}}
def fresh(name):
    r = d / name
    record_file.write_whole(r, {{"n": 1}})
    record_file.write_whole(r, good, prev=True)
    record_file.write_whole(r, dict(good, n=3), prev=True)      # the version before is `good`
    r.write_bytes(b'{{"shoots": ["Aur')                           # cut short
    return r
names = lambda r: sorted(p.name for p in d.iterdir() if p.name.startswith(r.stem + ".") or p.name.startswith("." + r.stem))
res = {{}}
# 1. the save fails before anything is written (the change is not something JSON can hold)
r = fresh("one.json")
try:
    record_file.update(r, lambda o: o.update(where=Path("/x"))); res["one"] = "no error"
except TypeError:
    res["one"] = "TypeError"
res["one after"] = [names(r), record_file.look(r, wait=0)[0], record_file.read(r, wait=0), json.loads(record_file.prev_path(r).read_text())]
# 2. the save fails at the very last step (the drive refuses the swap)
r = fresh("two.json")
real = this_computer.replace
def refuse(src, dst, tries=25):
    if os.path.basename(str(dst)) == "two.json":
        raise OSError(28, "No space left on device")
    return real(src, dst, tries)
this_computer.replace = refuse
try:
    record_file.update(r, lambda o: o.update(n=4)); res["two"] = "no error"
except OSError as e:
    res["two"] = e.errno
this_computer.replace = real
aside = [p for p in d.iterdir() if p.name.startswith("two.damaged-")]
res["two after"] = [r.read_bytes().decode(), [a.read_bytes().decode() for a in aside], record_file.read(r, wait=0),
                    [p.name for p in d.iterdir() if p.name.endswith(".tmp")]]
# 3. the damaged file's bytes can't be kept anywhere (a full drive): the save stops, and nothing has moved
r = fresh("three.json")
def full(path, mode="r", *a, **k):
    if ".aside." in str(path) and "w" in mode:
        raise OSError(28, "No space left on device")
    return builtins.open(path, mode, *a, **k)
record_file.open = full
try:
    record_file.update(r, lambda o: o.update(n=4)); res["three"] = "no error"
except OSError as e:
    res["three"] = e.errno
del record_file.open
res["three after"] = [names(r), r.read_bytes().decode(), record_file.read(r, wait=0)]
# 4. then two ordinary updates on the first one: the good version before is never lost
r = d / "one.json"
a = record_file.update(r, lambda o: o["shoots"].append("New"))
b = record_file.update(r, lambda o: o["shoots"].append("Newer"))
res["then"] = [a, b, json.loads(record_file.prev_path(r).read_text()), len([p for p in d.iterdir() if p.name.startswith("one.damaged-")])]
# 5. a record that is MISSING beside a good version before (a save that was cut off by an older version)
gone = d / "gone.json"
record_file.write_whole(gone, {{"n": 1}}); record_file.write_whole(gone, {{"n": 2}}, prev=True); gone.unlink()
res["gone look"] = record_file.look(gone)
res["gone read"] = record_file.read(gone)
res["gone, said no"] = record_file.read(gone, prev_if_missing=False, missing={{}})
res["gone update"] = record_file.update(gone, lambda o: o.update(x=1))
res["gone now"] = [json.loads(gone.read_text()), json.loads(record_file.prev_path(gone).read_text())]
gone2 = d / "gone2.json"
record_file.write_whole(gone2, {{"n": 1}}); record_file.write_whole(gone2, {{"n": 2}}, prev=True); gone2.unlink()
res["gone2, said no"] = record_file.update(gone2, lambda o: o.update(y=1), prev_if_missing=False)
res["never there"] = [record_file.read(d / "never.json", missing={{}}), record_file.update(d / "never.json", lambda o: o.update(a=1))]
gone3 = d / "gone3.json"
record_file.write_whole(gone3, {{"n": 1}}); record_file.write_whole(gone3, {{"n": 2}}, prev=True); gone3.unlink()
try:
    record_file.update(gone3, lambda o: o.update(z=1), fall_back=False); res["no fall back"] = "saved"
except record_file.Unreadable:
    res["no fall back"] = ["Unreadable", gone3.exists(), json.loads(record_file.prev_path(gone3).read_text())]
res["no fall back, first time"] = record_file.update(d / "first.json", lambda o: o.update(a=1), fall_back=False)
out(res)
""", env)
    g = got or {}
    good = {"shoots": ["Aurora", "Hannah"], "n": 2}
    cut = '{"shoots": ["Aur'
    check("a save that fails before anything is written leaves the damaged record under its own name: nothing moved, nothing set aside, and the next read is the version before",
          g.get("one") == "TypeError" and g.get("one after") == [["one.json", "one.json.lock", "one.prev.json"], "damaged", [good, "prev"], good], text)
    check("a save the drive refuses at the last step: the damaged record is still under its own name (its bytes also kept beside it), the version before untouched, no scratch file left",
          g.get("two") == 28 and g.get("two after") == [cut, [cut], [good, "prev"], []], text)
    check("when the damaged file's bytes can't be kept (a full drive) the save stops there: still under its own name, nothing moved",
          g.get("three") == 28 and g.get("three after") == [["three.json", "three.json.lock", "three.prev.json"], cut, [good, "prev"]], text)
    then = g.get("then") or [None] * 4
    check("the next two ordinary saves carry everything forward: the good version before is never written over by a near-empty record",
          then[0] == [dict(good, shoots=good["shoots"] + ["New"]), "prev"] and then[1] == [dict(good, shoots=good["shoots"] + ["New", "Newer"]), "ok"]
          and then[2] == dict(good, shoots=good["shoots"] + ["New"]) and then[3] == 1, text)
    check("a record that is missing beside a good version before is the version before ('prev') to read() and update(), never 'nothing there'",
          g.get("gone look") == ["missing", None] and g.get("gone read") == [{"n": 1}, "prev"] and g.get("gone update") == [{"n": 1, "x": 1}, "prev"]
          and g.get("gone now") == [{"n": 1, "x": 1}, {"n": 1}], text)
    check("prev_if_missing=False (a record taken away on purpose) is 'missing' as before, and a record that never was is 'missing' with nothing to fall back to",
          g.get("gone, said no") == [{}, "missing"] and g.get("gone2, said no") == [{"y": 1}, "missing"]
          and g.get("never there") == [[{}, "missing"], [{"a": 1}, "missing"]], text)
    check("fall_back=False: a record missing beside a good version before stops the step (never a quiet new start that the next save would write over the earlier copy with); a real first time still saves",
          g.get("no fall back") == ["Unreadable", False, {"n": 1}] and g.get("no fall back, first time") == [{"a": 1}, "missing"], text)

    if WINDOWS or (hasattr(os, "geteuid") and os.geteuid() == 0):
        skip("write_whole(prev=True) never saves blind over a record that will not open", "needs a file this user cannot open")
    else:
        code, text, got = py(f"""
import record_file
d = Path({str(base)!r}) / "busy2"; d.mkdir()
r = d / "ledger.json"
record_file.write_whole(r, {{"v": 1}}); record_file.write_whole(r, {{"v": 2, "cards": ["a", "b"]}}, prev=True)
os.chmod(r, 0)
res = {{}}
try:
    record_file.write_whole(r, {{"v": 99}}, prev=True); res["save"] = "saved"
except record_file.Busy as e:
    res["save"] = ["Busy", isinstance(e, OSError)]
res["one try"] = record_file.write_whole(r, {{"v": 99}}, prev=True, patient=False)
os.chmod(r, 0o644)
res["after"] = [json.loads(r.read_text()), json.loads(record_file.prev_path(r).read_text()), sorted(p.name for p in d.iterdir())]
out(res)
""", env)
        g = got or {}
        check("write_whole(prev=True) over a record that is there and will not open raises Busy (False with patient=False): its contents would be kept nowhere",
              g.get("save") == ["Busy", True] and g.get("one try") is False
              and g.get("after") == [{"v": 2, "cards": ["a", "b"]}, {"v": 1}, ["ledger.json", "ledger.prev.json"]], text)


def a_list_record(work):
    print("review: update() starts a list record as a list, and never puts a record of the wrong kind in place")
    base, home, env = world(work, "rf-list")
    code, text, got = py(f"""
import record_file
d = Path({str(base)!r}) / "recs"; d.mkdir()
res, seen = {{}}, []
def add(o):
    seen.append(type(o).__name__); o.append(len(o) + 1)
r = d / "rows.json"
res["first"] = record_file.update(r, add, want=list)
res["second"] = record_file.update(r, add, want=list)
res["seen"] = list(seen)
res["on the drive"] = record_file.look(r, want=list)
r2 = d / "empty.json"
res["nothing added"] = [record_file.update(r2, lambda o: None, want=list), r2.read_text(), record_file.look(r2, want=list),
                        record_file.update(r2, add, want=list)]
res["a dict, as before"] = record_file.update(d / "d.json", lambda o: o.update(a=1))
w = d / "wrong.json"
try:
    record_file.update(w, lambda o: [1, 2]); res["wrong kind"] = "saved"
except TypeError:
    res["wrong kind"] = ["TypeError", w.exists(), sorted(p.name for p in d.iterdir() if "wrong" in p.name and not p.name.endswith(".lock"))]
x = d / "x.json"; record_file.write_whole(x, {{"a": 1}})
try:
    record_file.update(x, lambda o: "text"); res["wrong over a good one"] = "saved"
except TypeError:
    res["wrong over a good one"] = ["TypeError", json.loads(x.read_text()), record_file.prev_path(x).exists()]
out(res)
""", env)
    g = got or {}
    check("update(want=list) on a record that is not there yet hands `change` a list, saves a list, and the next update reads it back",
          g.get("first") == [[1], "missing"] and g.get("second") == [[1, 2], "ok"] and g.get("seen") == ["list", "list"]
          and g.get("on the drive") == ["ok", [1, 2]], text)
    check("a first save that adds nothing saves [] (which reads back as a list record), never {}",
          (g.get("nothing added") or [None])[0] == [[], "missing"] and g["nothing added"][1] == "[]" and g["nothing added"][2] == ["ok", []]
          and g["nothing added"][3] == [[1], "ok"] and g.get("a dict, as before") == [{"a": 1}, "missing"], text)
    check("a change that hands back the wrong kind is a TypeError before anything is written: no file made, a good record left as it was",
          g.get("wrong kind") == ["TypeError", False, []] and g.get("wrong over a good one") == ["TypeError", {"a": 1}, False], text)


def studio_file_cut_off(work):
    print("review: the Studio File through a save that was cut off, a read that came back empty, and a slow damaged file")
    base, home, env = world(work, "sf-cut", [{"name": "Big Kahuna", "id": "BK-1"}])
    big = base / "drives" / "Big Kahuna"
    (big / "Photo Shoots" / "2026-10-18 Smith Family").mkdir(parents=True)
    (big / "Photo Shoots" / "2026-10-25 Jones").mkdir(parents=True)
    make = f"""
import studio_file
s = studio_file.load()
s["drives"] = {{"session": {str(big / "Photo Shoots")!r}}}
s["naming"] = {{"folder_pattern": "{{shoot}} - {{date}}", "date_format": "%m.%d.%y", "example": "Smith Family - 10.18.26", "file_names": "shoot", "file_names_chosen": True}}
s["name"] = "Sherman"; s["posts"] = {{"home": {str(big / "The Assistant")!r}}}
studio_file.save(s)
s = studio_file.load(); s["notes"] = [{{"on": "2026-12-01", "note": "their own naming"}}]; studio_file.save(s)
out(True)
"""
    py(make, env)
    good_prev = json.loads((home / "studio.prev.json").read_text(encoding="utf-8"))
    cut = b'{"drives": {"sess'
    (home / "studio.json").write_bytes(cut)
    # a stop (the power, the program ended) at the last step of the save: just before the new file is put in place
    code, text, got = py("""
import this_computer, studio_file
real = this_computer.replace
def stop_here(src, dst, tries=25):
    if os.path.basename(str(dst)) == "studio.json":
        os._exit(9)
    return real(src, dst, tries)
this_computer.replace = stop_here
s = studio_file.load()
s["name"] = "Sherman 2"
studio_file.save(s)
""", env)
    names = sorted(p.name for p in home.iterdir())
    check("a save of a damaged Studio File that is stopped before its last step leaves the file under its own name (never a moment with no Studio File)",
          code == 9 and "studio.json" in names and (home / "studio.json").read_bytes() == cut
          and json.loads((home / "studio.prev.json").read_text(encoding="utf-8")) == good_prev, names)
    code, text, got = py("""
import studio_file
s = studio_file.load()
out({"state": studio_file.state(), "cant": studio_file.cant_read(), "name": s.get("name"), "naming": (s.get("naming") or {}).get("folder_pattern"),
     "posts": bool(s.get("posts"))})
""", env)
    check("the next run reads their settings from the version before, never an empty first-timer's",
          got == {"state": "prev", "cant": False, "name": "Sherman", "naming": "{shoot} - {date}", "posts": True}, text)
    code, out_ = run("studio_file.py", "defaults", env=env)
    check("and the first backup's own choice does not choose again: the place on file stands",
          code == 0 and "SET:" in out_ and "CHOSE" not in out_ and str(big / "Photo Shoots") in out_, out_)

    # the Studio File missing beside a good version before (what a cut-off save by the first build of this left)
    for p in home.iterdir():
        if p.name.startswith("studio.damaged-") or p.name.endswith(".tmp"):
            p.unlink()
    (home / "studio.json").unlink()
    code, text, got = py("""
import studio_file
s = studio_file.peek()
out({"state": studio_file.state(), "cant": studio_file.cant_read(), "name": s.get("name"), "naming": (s.get("naming") or {}).get("folder_pattern")})
""", env)
    check("a Studio File that is missing while its version before is there is read from the version before ('prev'), never 'no Studio File'",
          got == {"state": "prev", "cant": False, "name": "Sherman", "naming": "{shoot} - {date}"}, text)
    code, out_ = run("studio_file.py", "defaults", env=env)
    check("... so `defaults` still finds their place on file, and chooses nothing", code == 0 and "SET:" in out_ and "CHOSE" not in out_, out_)
    code, out_ = run("studio_file.py", "set", "--name", "Sherman 3", env=env)
    now = sf(home) if (home / "studio.json").exists() else {}
    check("... and the next save puts the Studio File back whole, with their naming, place and Assistant folder; the version before still holds them",
          code == 0 and now.get("name") == "Sherman 3" and (now.get("naming") or {}).get("folder_pattern") == "{shoot} - {date}"
          and (now.get("drives") or {}).get("session") == str(big / "Photo Shoots") and bool(now.get("posts"))
          and json.loads((home / "studio.prev.json").read_text(encoding="utf-8")).get("naming", {}).get("folder_pattern") == "{shoot} - {date}", out_)
    base0, home0, env0 = world(work, "sf-never")
    code, text, got = py("import studio_file\ns = studio_file.load()\nout([studio_file.state(), s, type(s).__name__])", env0)
    check("the ordinary first-timer (no Studio File, no version before) is still 'none' and a plain {}", got == ["none", {}, "dict"], text)

    # save() goes by the settings it is handed, not by whatever was read last
    if WINDOWS or (hasattr(os, "geteuid") and os.geteuid() == 0):
        skip("settings read while the file would not open are never saved later", "needs a file this user cannot open")
    else:
        whole = (home / "studio.json").read_bytes()
        code, text, got = py("""
import studio_file
J = studio_file.JSON
os.chmod(J, 0)                                   # in use this instant
s = studio_file.load()
res = {"read": [studio_file.state(), s.get("name"), isinstance(s, dict)]}
os.chmod(J, 0o644)                               # the instant is over
studio_file.camera_names()                       # any helper that reads the Studio File again
res["state now"] = studio_file.state()
s["voice"] = {"audience": "brides"}
try:
    studio_file.save(s); res["save"] = "saved"
except studio_file.Unreadable as e:
    res["save"] = ["Unreadable", isinstance(e, OSError)]
# and the same for {} handed back for a damaged file with no version before
os.rename(studio_file.PREV, str(studio_file.PREV) + ".away")
good = J.read_bytes(); J.write_bytes(b'{"dri')
e = studio_file.load()
res["empty read"] = [studio_file.state(), dict(e)]
J.write_bytes(good); studio_file.load()
e["name"] = "Nobody"
try:
    studio_file.save(e); res["empty save"] = "saved"
except studio_file.Unreadable:
    res["empty save"] = "Unreadable"
os.rename(str(studio_file.PREV) + ".away", studio_file.PREV)
fresh = studio_file.load(); fresh["name"] = "Sherman 4"; studio_file.save(fresh)
res["a fresh read saves"] = studio_file.load().get("name")
out(res)
""", env)
        g = got or {}
        check("settings handed back while the Studio File would not open (the version before, for looking only) are refused by save() even after something else has read the file",
              g.get("read") == ["busy", "Sherman", True] and g.get("state now") == "ok" and g.get("save") == ["Unreadable", True], text)
        check("the same for the {} handed back for a damaged file: it is never saved over the real settings later; settings read afresh save as ever",
              g.get("empty read") == ["unreadable", {}] and g.get("empty save") == "Unreadable" and g.get("a fresh read saves") == "Sherman 4", text)

    # a damaged Studio File is waited on once per version of the file, not on every read
    for label, with_prev in (("with a good version before", True), ("with no version before", False)):
        baseS, homeS, envS = world(work, "sf-slow-" + ("prev" if with_prev else "none"))
        (homeS / "studio.json").write_bytes(b'{"name": "She')
        if with_prev:
            (homeS / "studio.prev.json").write_text(json.dumps({"name": "Sherman"}), encoding="utf-8")
        code, text, got = py("""
import studio_file
t = time.time(); a = studio_file.load(); first = time.time() - t
t = time.time(); b = [studio_file.load().get("name") for i in range(16)]; again = time.time() - t
how = studio_file.state()
studio_file.JSON.write_bytes(b'{"name": "Sherm')          # another version of the file: patient once more
t = time.time(); studio_file.load(); changed = time.time() - t
studio_file.JSON.write_text(json.dumps({"name": "Mended"}), encoding="utf-8")
t = time.time(); c = studio_file.load().get("name"); mended = time.time() - t
out({"first": first, "again": again, "names": sorted(set(map(str, b))), "state": how, "changed": changed, "mended": [c, mended, studio_file.state()]})
""", envS)
        g = got or {}
        check(f"a damaged Studio File {label}: the first read is patient (about a second), sixteen more reads of the same file take no time at all",
              0.7 < g.get("first", 0) < 3 and g.get("again", 9) < 0.5 and g.get("state") == ("prev" if with_prev else "unreadable")
              and g.get("names") == (["Sherman"] if with_prev else ["None"]), text)
        check(f"... a changed file gets the patience again, and a mended one reads at once ({label})",
              0.7 < g.get("changed", 0) < 3 and (g.get("mended") or [None])[0] == "Mended" and g["mended"][1] < 0.5 and g["mended"][2] == "ok", text)

    # the command's last lines: only a refused SAVE says "as they were"
    code, text, got = py("""
import studio_file, record_file
res = {}
def boom():
    raise OSError(5, "Input/output error")
studio_file.main = boom
try:
    studio_file._main(); res["trouble"] = "no exit"
except SystemExit as e:
    res["trouble"] = str(e)
# the mirror is not the record: the settings are saved even when only the mirror can't be written
real = record_file.write_text_whole
def no_mirror(path, text, **k):
    raise OSError(13, "Permission denied")
record_file.write_text_whole = no_mirror
s = studio_file.load(); s["name"] = "Saved Anyway"
try:
    studio_file.save(s); res["mirror"] = ["saved", studio_file.state()]
except OSError as e:
    res["mirror"] = ["raised", type(e).__name__]
record_file.write_text_whole = real
res["on file"] = studio_file.load().get("name")
res["today"] = [studio_file.drive_today({"session": 5, "session_id": 7}, "session").get("state"), studio_file.drive_moved({"session": 5, "session_id": 7}, "session"),
                studio_file.drive_today(None, "session").get("state")]
out(res)
""", env)
    g = got or {}
    check("trouble that is not a refused save ends in a line that claims nothing about the settings (never 'your settings are as they were')",
          "STOP:" in str(g.get("trouble")) and "as they were" not in str(g.get("trouble")) and "got in the way" in str(g.get("trouble")), text)
    check("when only the plain-words mirror can't be written the settings are still saved, and save() raises nothing",
          g.get("mirror") == ["saved", "ok"] and g.get("on file") == "Saved Anyway", text)
    check("drive_today and drive_moved never raise on a Studio File changed by hand (a path that is not text): 'can't tell' is 'same'",
          g.get("today") == ["same", None, "same"], text)
    if WINDOWS:
        skip("a command whose output is cut off (piped into head)", "a PC's closed pipe is another error")
    else:
        s = sf(home)
        s["notes"] = [{"on": "2026-12-01", "note": f"note number {i}: " + "x" * 60} for i in range(2500)]
        (home / "studio.json").write_text(json.dumps(s, indent=1, ensure_ascii=False), encoding="utf-8")
        p = subprocess.Popen([sys.executable, str(SCRIPTS / "studio_file.py"), "set", "--name", "Piped"], env=base_env(env),
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        first = p.stdout.readline()
        p.stdout.close()                                  # what `| head -1` does
        err = p.stderr.read().decode("utf-8", "replace")
        p.stderr.close()
        code = p.wait(timeout=60)
        check("a command whose output is cut off after it saved (piped into head) ends quietly: no STOP, no 'as they were', no Python error, and the setting is saved",
              first.startswith(b"# Studio File") and code == 0 and "STOP" not in err and "Traceback" not in err and "BrokenPipe" not in err
              and sf(home).get("name") == "Piped", err[-600:])


def a_card_at_the_saved_path(work):
    print("review: a memory card at the saved photo drive's path is a card from every door, and an ID once known is not forgotten")
    if WINDOWS:
        return skip("a card at the saved drive's path", "a Mac's half: a PC keeps the drive's number by its letter")
    base, home, env = world(work, "card-at-path", [{"name": "Untitled", "id": "PHOTO-DRIVE-1"}])
    top = base / "drives" / "Untitled"
    code, out_ = run("studio_file.py", "defaults", "--drive", top, env=env)
    was = sf(home)["drives"] if (home / "studio.json").exists() else {}
    # the photo drive is unplugged; a card that is also called Untitled sits at the same path
    plug(base, [{"name": "Untitled", "gb": 64, "removable": True, "id": "CARD-9"}])
    (top / "DCIM" / "100CANON").mkdir(parents=True)
    long_ago(top)
    code, text, got = py(f"""
import studio_file
top = Path({str(top)!r})
d = studio_file.load()["drives"]
why = []
res = {{"today": studio_file.drive_today(d, "session")["state"], "in_use": studio_file.in_use(top), "is_card": str(studio_file.is_card(top)),
       "like": studio_file.card_like_in_use(top), "cannot": studio_file.cannot_use(top),
       "set_drive": [studio_file.set_drive(dict(d), "session", top, why), why]}}
out(res)
""", env)
    g = got or {}
    check("the saved path alone is not the saved drive: with another drive's ID there today it is not 'in use', and is_card says card",
          code == 0 and was.get("session_id") == "PHOTO-DRIVE-1" and g.get("today") == "other" and g.get("in_use") is False
          and g.get("is_card") == str(top) and g.get("like") is None, text)
    check("cannot_use and set_drive refuse it, with the line",
          "camera folder (DCIM) at its top" in str(g.get("cannot"))
          and g.get("set_drive") == [False, ["That is a memory card. Photos belong on a drive that never gets formatted."]], text)
    codes = [run("studio_file.py", "set", flag, top, env=env) for flag in ("--drive", "--second")]
    now = sf(home)["drives"]
    check("`set --drive` and `set --second` on it are refused, and the photo drive's own ID on file is not written over by the card's",
          all(c != 0 and "That is a memory card." in o for c, o in codes) and now == was and now.get("session_id") == "PHOTO-DRIVE-1", codes)
    code, text, got = py("import studio_file\nd = studio_file.load()['drives']\nout([studio_file.drive_today(d, 'session')['state'], bool(studio_file.drive_moved(d, 'session'))])", env)
    check("so the stop before a backup ('not the one your photos go on') still fires afterwards", got == ["other", True], text)
    check("nothing was written onto the card by any of that (no test file, no folder)",
          untouched(top) and sorted(p.name for p in top.iterdir()) == ["DCIM"], sorted(p.name for p in top.iterdir()))

    # the same with NO ID on file (every Studio File saved before Dec 23): nothing tells the two apart, so a new save asks
    base2, home2, env2 = world(work, "card-at-path-no-id", [{"name": "Untitled", "gb": 64, "removable": True, "id": "CARD-9"}])
    top2 = base2 / "drives" / "Untitled"
    (top2 / "DCIM").mkdir(parents=True)
    (home2 / "studio.json").write_text(json.dumps({"drives": {"session": str(top2)}, "naming": {"folder_pattern": "{date} {shoot}", "date_format": "%Y-%m-%d", "since": 9, "files_since": 12}}), encoding="utf-8")
    raw = (home2 / "studio.json").read_bytes()
    long_ago(top2)
    code, text, got = py(f"""
import studio_file
top = Path({str(top2)!r})
out({{"is_card": studio_file.is_card(top), "like": str(studio_file.card_like_in_use(top)), "cannot": studio_file.cannot_use(top)}})
""", env2)
    codes = [run("studio_file.py", "set", flag, top2, env=env2) for flag in ("--drive", "--second")]
    check("with no ID on file a new save of that path is the one question, never a silent yes: `set --drive` and `set --second` stop with the reason and the way out",
          (got or {}).get("is_card") is None and (got or {}).get("like") == str(top2)
          and all(c != 0 and "camera folder (DCIM) at its top" in o and "If it is your photo drive, say so." in o and "set --mine" in o for c, o in codes)
          and (home2 / "studio.json").read_bytes() == raw, (text, codes))
    check("and no test file is made on a drive whose top looks like a card, whoever asks whether photos can go there",
          (got or {}).get("cannot") is None and untouched(top2) and sorted(p.name for p in top2.iterdir()) == ["DCIM"], text)
    code1, out1 = run("studio_file.py", "set", "--mine", top2, env=env2)
    code2, out2 = run("studio_file.py", "set", "--drive", top2, env=env2)
    check("the way out works: after their yes (`set --mine`) the same drive is saved, with its own ID beside it",
          code1 == 0 and code2 == 0 and sf(home2)["drives"].get("session_id") == "CARD-9", out1 + out2)

    # an ID once on file is not thrown away because the computer can't say the drive's ID at one save
    base3, home3, env3 = world(work, "id-kept", [{"name": "Big Kahuna", "id": "BK-1"}, {"name": "Second", "id": None}])
    big = base3 / "drives" / "Big Kahuna"
    (big / "Shoots").mkdir()
    (base3 / "drives" / "Second" / "Shoots").mkdir()
    snippet = f"""
import studio_file
got = studio_file.set_backup_place({str(big / "Shoots")!r}, picked=True)["state"]
d = studio_file.load()["drives"]
out([got, {{k: d.get(k) for k in ("session_label", "session_id", "session_rel")}}])
"""
    code, text, a = py(snippet, env3)
    plug(base3, [{"name": "Big Kahuna", "id": None}, {"name": "Second", "id": None}])       # the Mac's disk tool is silent this once
    code, text, b = py(snippet, env3)
    code_c, out_c = run("studio_file.py", "set", "--drive", big / "Shoots", env=env3)
    kept = {k: sf(home3)["drives"].get(k) for k in ("session_label", "session_id", "session_rel")}
    facts = {"session_label": "Big Kahuna", "session_id": "BK-1", "session_rel": "Shoots"}
    check("the same folder saved again while the drive will not say which it is: its name, ID and place on file are left as they are",
          a == ["saved", facts] and b == ["same", facts] and code_c == 0 and kept == facts, (a, b, out_c[-300:]))
    plug(base3, [{"name": "Big Kahuna", "id": "SOMEONE-ELSE"}, {"name": "Second", "id": None}])
    code, text, got = py("import studio_file\nd = studio_file.load()['drives']\nout([studio_file.drive_today(d, 'session')['state'], bool(studio_file.drive_moved(d, 'session'))])", env3)
    check("so another drive at that path afterwards is still told apart, and the backup still stops", got == ["other", True], text)
    code, out_ = run("studio_file.py", "set", "--drive", base3 / "drives" / "Second" / "Shoots", env=env3)
    left = sf(home3)["drives"]
    check("a DIFFERENT place saved on a drive with no ID that can be read drops the old drive's facts, as before (they are never carried to another path)",
          code == 0 and left.get("session") == str(base3 / "drives" / "Second" / "Shoots") and "session_id" not in left and "session_label" not in left, left)


def a_drive_spelled_another_way(work):
    print("review: a drive's path typed in other capitals, or with its accent as one letter, is still that drive")
    if not MAC:
        return skip("a drive spelled another way", "a Mac's half: a PC already ignores capitals, and its drives are letters")
    import unicodedata
    nfd, nfc = unicodedata.normalize("NFD", "Caf\u00e9"), unicodedata.normalize("NFC", "Caf\u00e9")
    base, home, env = world(work, "spelled", [{"name": "CARD_X", "gb": 64, "removable": True, "id": "CX-1"},
                                              {"name": nfd, "id": "CAFE-1"}, {"name": "Big Kahuna", "id": "BK-1"}])
    d = base / "drives"
    (d / "CARD_X" / "DCIM").mkdir(parents=True)
    (d / nfd / "DCIM").mkdir(parents=True)
    (d / "Big Kahuna" / "Shoots").mkdir()
    try:
        folds = os.path.samefile(d / "CARD_X", d / "card_x") and os.path.samefile(d / nfd, d / nfc)
    except OSError:
        folds = False
    if not folds:
        return skip("a drive spelled another way", "this disk tells capitals or accent spellings apart, so those are other folders")
    code, text, got = py(f"""
import studio_file, this_computer as tc, where
d = Path({str(d)!r}); nfc = {nfc!r}
res = {{"card, as spelled": str(studio_file.is_card(d / "CARD_X")), "card, other capitals": str(studio_file.is_card(d / "card_x" / "dcim")),
       "accent as one letter": str(studio_file.is_card(d / nfc)),
       "row": [(r or {{}}).get("name") for r in (tc._volume_at(d / "BIG KAHUNA" / "Shoots")[0], tc._volume_at(d / "Big Kahunas")[0])],
       "rel": tc._volume_at(d / "BIG KAHUNA" / "Shoots" / "2026")[1],
       "id": [tc.drive_id(d / "big kahuna"), tc.drive_id(d / nfc / "DCIM")]}}
dr, why = {{}}, []
res["set_drive"] = [studio_file.set_drive(dr, "session", d / "BIG KAHUNA" / "Shoots", why), dr.get("session_id"), dr.get("session_label"), dr.get("session_rel")]
dr2, why2 = {{}}, []
res["set card"] = [studio_file.set_drive(dr2, "session", d / "card_x", why2), why2, dr2]
out(res)
""", env)
    g = got or {}
    check("is_card knows a memory card by a path in other capitals, and by its name with the accent typed as one letter",
          g.get("card, as spelled") == str(d / "CARD_X") == g.get("card, other capitals") and g.get("accent as one letter") == str(d / nfd), text)
    check("a path in other capitals finds its drive (name, ID and place on it), and a different name that only starts the same does not",
          g.get("row") == ["Big Kahuna", None] and g.get("rel") == "Shoots/2026" and g.get("id") == ["BK-1", "CAFE-1"], text)
    check("so a drive saved by a retyped path keeps its own ID beside it, and a card saved by one is refused",
          g.get("set_drive") == [True, "BK-1", "Big Kahuna", "Shoots"]
          and g.get("set card") == [False, ["That is a memory card. Photos belong on a drive that never gets formatted."], {}], text)
    code, out_ = run("studio_file.py", "set", "--mine", d / nfc, env=env)
    marks = sf(home)["drives"].get("mine") if (home / "studio.json").exists() else None
    check("`set --mine` with the accent typed as one letter marks that drive (it said 'this computer's own disk' before)",
          code == 0 and bool(marks) and marks[0].get("id") == "CAFE-1", out_)

    # where.today: the path being there is not the answer when the note's drive ID says it is another drive
    note = {"name": "Big Kahuna", "shown": "Big Kahuna", "id": "BK-1", "rel": "Shoots"}
    ask = f"import where\nout(str(where.today({str(d / 'Big Kahuna' / 'Shoots')!r}, {note!r})))"
    same = py(ask, env)[2]
    plug(base, [{"name": "Big Kahuna", "id": "SOMEONE-ELSE"}])
    other = py(ask, env)[2]
    plug(base, [{"name": "Big Kahuna", "id": None}])
    cant_tell = py(ask, env)[2]
    plug(base, [{"name": "Big Kahuna", "id": "SOMEONE-ELSE"}, {"name": "Kahuna Two", "id": "BK-1"}])
    (d / "Kahuna Two" / "Shoots").mkdir()
    moved = py(ask, env)[2]
    no_note = py(f"import where\nout(str(where.today({str(d / 'Big Kahuna' / 'Shoots')!r})))", env)[2]
    check("where.today with a note that carries the drive's ID: another drive at the same path is not the answer; the same drive, an ID that can't be read, or no note, is the path as before",
          same == str(d / "Big Kahuna" / "Shoots") and other == "None" and cant_tell == same and no_note == same, (same, other, cant_tell, no_note))
    check("... and when that drive is plugged in under another name, the folder on it is the answer", moved == str(d / "Kahuna Two" / "Shoots"), moved)


def two_cards_one_reader(work):
    print("review (N19): two cards of one size in one reader do not share a remembered answer, and a disk tool that hangs is not asked on every request")
    if not MAC:
        return skip("two cards in one reader", "only a Mac asks its disk tool and remembers the answer")
    base, home, env = world(work, "n19-cards")
    binf = base / "bin"
    binf.mkdir()
    mode, asked = base / "diskutil-mode", base / "diskutil-asked"
    (binf / "diskutil").write_text(f"""#!/bin/sh
mode=$(cat "{mode}")
echo "$mode" >> "{asked}"
case "$mode" in
  fail) exit 1 ;;
  slow) exec sleep 3 ;;
  A) printf '<?xml version="1.0"?><plist version="1.0"><dict><key>VolumeUUID</key><string>UUID-OF-CARD-A</string></dict></plist>' ;;
  B) printf '<?xml version="1.0"?><plist version="1.0"><dict><key>VolumeUUID</key><string>UUID-OF-CARD-B</string></dict></plist>' ;;
esac
""", encoding="utf-8")
    os.chmod(binf / "diskutil", 0o755)
    env2 = dict(env, PATH=str(binf) + os.pathsep + os.environ["PATH"])
    env2.pop("STUDIO_DRIVES_FOR_TESTS")      # the Mac's own way, pointed at a folder here: nothing real is asked
    code, text, got = py(f"""
import this_computer as tc
base = Path({str(base)!r}); mnt = base / "Volumes" / "EOS_DIGITAL"; mnt.mkdir(parents=True)
mode = lambda m: (base / "diskutil-mode").write_text(m)
asked = lambda: len((base / "diskutil-asked").read_text().split()) if (base / "diskutil-asked").exists() else 0
vol = lambda: {{"path": str(mnt), "name": "EOS_DIGITAL", "shown": "EOS_DIGITAL", "total": 64 * 2 ** 30, "free": 1, "system": False, "removable": None, "id": None}}
tc.volumes = lambda: [vol()]
def older(seconds):
    for c in (tc._DRIVE_IDS, tc._REMOVABLE, tc._DISK_FACTS):
        for k, (when, got, kind) in list(c.items()):
            c[k] = (when - seconds, got, kind)
# a FAT card: the Mac reports no creation time for its top folder, and reuses the device number for the next card
real_stat = os.stat
class NoBirth:
    st_birthtime = 0.0
    def __init__(self, st): self._st = st
    def __getattr__(self, name): return getattr(self._st, name)
def stat(p, *a, **k):
    st = real_stat(p, *a, **k)
    return NoBirth(st) if str(p) == str(mnt) else st
res = {{"key with a creation time": bool(tc._drive_key(vol())[3])}}
os.stat = stat
res["key without"] = tc._drive_key(vol())[3]
mode("A"); res["card A"] = tc._drive_id(vol()); n = asked()
res["a burst of asks"] = [tc._drive_id(vol()), tc.drive_id(mnt / "DCIM"), asked() == n]
older(3)                                         # card A comes out, card B (same size, same reader) goes in
mode("B"); res["card B"] = tc._drive_id(vol())
os.stat = real_stat
# a drive WITH a creation time is still remembered for the minute
tc._DRIVE_IDS.clear(); mode("A"); tc._drive_id(vol()); n = asked(); older(30); mode("B")
res["an ordinary drive, 30 s later"] = [tc._drive_id(vol()), asked() == n]
# the disk tool hangs: not asked again on every request
tc._DRIVE_IDS.clear(); tc._DISKUTIL_LIMIT = 0.3
mode("slow"); t = time.time(); res["hung"] = tc._drive_id(vol()); res["gave up quickly"] = time.time() - t < 2.5; n = asked()
older(30); res["hung, 30 s later"] = [tc._drive_id(vol()), asked() == n]
older(40); mode("A"); res["hung, over a minute later"] = tc._drive_id(vol())
# a quick refusal is still asked again a few seconds later
tc._DRIVE_IDS.clear(); mode("fail"); res["refused"] = tc._drive_id(vol()); older(6); mode("A")
res["refused, 6 s later"] = tc._drive_id(vol())
out(res)
""", env2)
    g = got or {}
    check("a card whose top folder has no creation time is remembered only for a burst of asks: the next card of the same size in the same reader gets ITS OWN ID",
          g.get("key with a creation time") is True and not g.get("key without") and g.get("card A") == "UUID-OF-CARD-A"
          and g.get("a burst of asks") == ["UUID-OF-CARD-A", "UUID-OF-CARD-A", True] and g.get("card B") == "UUID-OF-CARD-B", text)
    check("an ordinary drive (its top folder has a creation time) is still remembered for the minute", g.get("an ordinary drive, 30 s later") == ["UUID-OF-CARD-A", True], text)
    check("a disk tool that runs into its time limit is not asked again for a minute; a quick refusal is asked again after a few seconds",
          g.get("hung") is None and g.get("gave up quickly") is True and g.get("hung, 30 s later") == [None, True]
          and g.get("hung, over a minute later") == "UUID-OF-CARD-A" and g.get("refused") is None and g.get("refused, 6 s later") == "UUID-OF-CARD-A", text)


# ================================================================ the joined code: this area's helpers, called by the
# scripts that use them, end to end on pretend cards and drives (nothing standing in for either side)

def a_card(place, groups=(3,)):
    sys.path.insert(0, str(ROOT / "tests"))
    import pc_smoke
    return pc_smoke.make_card(place, groups=groups)


def snap(top):
    """Every file under a folder with its bytes, so 'nothing changed' is looked at, not taken on trust."""
    return {p.relative_to(top).as_posix(): p.read_bytes() for p in sorted(Path(top).rglob("*")) if p.is_file()}


def photos_on(top):
    return sorted(p.name for p in Path(top).rglob("*.JPG") if ".studio" not in p.relative_to(top).parts)


def night(card, env, *more):
    return run("night.py", "--source", card, "--by-time", "--no-peeks", *more, env=env, timeout=300)


def joined_drive_by_id(work):
    print("joined (T6, T8): a backup, the drive's own ID, the ledger, the queue, Your backups and the box, on one drive that moves")
    A, B = {"name": "Big Kahuna", "id": "BK-1"}, {"name": "Big Kahuna", "id": "OTHER-2"}
    base, home, env = world(work, "j-id", [A])
    big = base / "drives" / "Big Kahuna"
    card, card2 = base / "CARD1", base / "CARD2"
    a_card(card)
    a_card(card2, (2,))
    before = snap(card)
    code, out_ = night(card, env, "--name", "one")
    d = sf(home).get("drives", {}) if (home / "studio.json").exists() else {}
    check("night.py's first backup chooses the drive and writes its own ID down (choose_defaults, learn_drive_facts)",
          code == 0 and len(photos_on(big)) == 3 and d.get("session_id") == "BK-1" and d.get("session") == str(big), out_)

    # a Mac hands the drive back under another name
    now = base / "drives" / "Big Kahuna 1"
    os.rename(big, now)
    plug(base, [dict(A, at="Big Kahuna 1")])
    code, out_ = run("cards.py", "check", card, env=env)
    check("the drive back under another name: the card ledger (cards.py, through where.today) still says the card is safe",
          "already safe" in out_, out_)
    code, text, got = py("""
import home_base, backups_page, edit_queue, studio_file
rows = backups_page.rows(home_base.backups())
q = edit_queue.load()
out({"rows": [[r.get("name"), r.get("found"), r.get("plugged")] for r in rows], "today": studio_file.drive_today(studio_file.load().get("drives") or {}, "session"),
     "queue": len(q["shoots"])})
""", env)
    g = got or {}
    check("Your backups finds the shoot there (home_base and backups_page)" + ("" if WINDOWS else ", and drive_today says 'elsewhere'"),
          len(g.get("rows") or []) == 1 and g["rows"][0][1] is True and (WINDOWS or (g.get("today") or {}).get("state") == "elsewhere"), text)
    n = photos_on(now)
    code, out_ = night(card, env, "--date", "2026-12-20")
    check("the same card another day is not copied a second time", code == 0 and "already safe" in out_ and photos_on(now) == n, out_)
    if WINDOWS:
        skip("a new card goes to that drive where it is now", "a PC finds the saved drive by its letter, and every pretend drive here is a folder on C:; "
             "its own rule is played in a_pc_and_its_letters")
    else:
        code, out_ = night(card2, env, "--name", "two")
        check("a new card goes to that drive where it is now, and the Studio File follows it", code == 0 and len(photos_on(now)) == 5
              and sf(home)["drives"]["session"] == str(now) and not big.exists(), out_)

    # another drive under the same name, at the same path
    aside = base / "on the shelf"
    os.rename(now, aside)
    card3 = base / "drives" / "CARD3"
    a_card(card3, (4,))
    plug(base, [dict(B, at="Big Kahuna 1"), {"name": "CARD3", "gb": 64, "removable": True, "id": "C3"}])
    code, out_ = night(card3, env, "--name", "three")
    check("ANOTHER drive at the saved path stops the backup before a byte is copied, naming the drive",
          code == 2 and "Big Kahuna" in out_ and list(now.iterdir()) == [], out_)
    code, text, got = py("""
import backup_popup
try:
    a = backup_popup.start({"source": "card", "card": "CARD3", "dest": {"saved": True}})
except backup_popup.Refused as e:
    a = {"refused": str(e)}
import studio_file
out({"a": a, "job": (studio_file.HOME / "backup-job.json").exists()})
""", env)
    check("and the box with its saved place starts nothing, and says why", bool(got) and "Big Kahuna" in str(got["a"].get("refused")) and not got["job"]
          and list(now.iterdir()) == [], text)

    # they pick it again: that is their yes
    code, text, got = py(f"""
import studio_file
r = studio_file.use_next(drive={str(now)!r})
out([r["state"], studio_file.load()["drives"].get("session_id"), studio_file.drive_today(studio_file.load()["drives"], "session")["state"]])
""", env)
    check("picking that drive in the report's panel (use_next) saves it with ITS ID, instead of 'already the place'",
          got == ["saved", "OTHER-2", "same"], text)
    code, out_ = night(card3, env, "--name", "three")
    check("and then the same backup goes through", code == 0 and len(photos_on(now)) == 4, out_)
    code, text, got = py(f"""
import studio_file
r = studio_file.use_next(drive={str(now)!r}); f = studio_file.HOME / "studio.json"; a = f.read_bytes()
r2 = studio_file.use_next(drive={str(now)!r})
out([r["state"], r2["state"], a == f.read_bytes()])
""", env)
    check("picking the drive that is on file, when it is the same one, still changes nothing", got == ["same", "same", True], text)
    check("the card was never written to", snap(card) == before)


def joined_never_a_card(work):
    print("joined (D5, T5): no backup, second copy or eject takes a memory card for a drive, and a drive marked theirs works everywhere")
    base, home, env = world(work, "j-card", [{"name": "Big Kahuna", "id": "BK"}, {"name": "CARD_B", "gb": 64, "removable": True, "id": "CB"}])
    big, cardb = base / "drives" / "Big Kahuna", base / "drives" / "CARD_B"
    carda = base / "CARD_A"
    a_card(carda)
    a_card(cardb, (2,))
    a0, b0 = snap(carda), snap(cardb)
    for label, more in (("night.py --dest", ("--dest", cardb)), ("night.py --second", ("--dest", big, "--second", cardb))):
        code, out_ = night(carda, env, "--name", "x", *more)
        check(f"{label} onto a second card: refused before anything is copied", code == 2 and "memory card" in out_ and snap(cardb) == b0, out_)
    code, out_ = run("backup.py", "--source", carda, "--dest", cardb, "--name", "x", env=env)
    check("backup.py on its own refuses it too", code != 0 and snap(cardb) == b0, out_)
    code, out_ = night(carda, env, "--dest", big, "--name", "card a")
    check("the ordinary backup goes through", code == 0 and len(photos_on(big)) == 3, out_)
    rec = next(p for p in (big / ".studio").iterdir() if (p / "manifest.json").is_file()) if (big / ".studio").is_dir() else big
    code, out_ = run("second_copy.py", rec, "--to", cardb, "--json", env=env)
    check("second_copy.py never puts a copy on a memory card", code != 0 and snap(cardb) == b0, out_)
    code, out_ = run("second_copy.py", rec, "--to", cardb, "--asked", "--json", env=env)
    check("not with --asked either", code != 0 and snap(cardb) == b0, out_)
    check("both cards are byte for byte what they were", snap(carda) == a0 and snap(cardb) == b0)

    # their own photo drive, with a card's folder dragged onto it
    base, home, env = world(work, "j-mine", [{"name": "My Passport", "id": "MP"}])
    drive = base / "drives" / "My Passport"
    (drive / "Photo Shoots" / "Smith").mkdir(parents=True)
    (drive / "DCIM" / "100CANON").mkdir(parents=True)
    (drive / "DCIM" / "100CANON" / "IMG_1.JPG").write_bytes(b"an old card, dragged here")
    card = base / "CARD"
    a_card(card)
    code, out_ = run("studio_file.py", "defaults", "--drive", drive, env=env)
    check("`defaults --drive` on it is refused with the way out said beside it", code != 0 and "set --mine" in out_ and str(drive) in out_
          and not (home / "studio.json").exists(), out_)
    code, out_ = run("studio_file.py", "set", "--mine", drive, env=env)
    code2, text, got = py("""
import backup_popup, eject_card, inspect
out({"box": [r["name"] for r in backup_popup.drive_rows()], "card": backup_popup.the_card()})
""", env)
    check("once they say it is theirs, the box offers it as a drive and never as the card", code == 0 and got == {"box": ["My Passport"], "card": None}, out_ + text)
    code, out_ = run("eject_card.py", drive, env=env)
    check("Eject my card refuses it", code != 0 and drive.is_dir(), out_)
    code, out_ = night(card, env, "--name", "after")
    check("and a backup goes onto it by itself", code == 0 and len([n for n in photos_on(drive) if n != "IMG_1.JPG"]) == 3, out_)


def joined_found_again(work):
    print("joined (T16): the settings are lost and the Assistant's work is in a folder ON the drive")
    base, home, env = world(work, "j-found", [{"name": "G PAPA", "id": "GP"}])
    top = base / "drives" / "G PAPA"
    place = top / "CLIENT WORK"
    place.mkdir()
    card = base / "CARD"
    a_card(card)
    code, text, got = py(f"import studio_file\nout(studio_file.set_backup_place({str(place)!r}))", env)
    code, out_ = night(card, env, "--name", "one")
    photos = base / "folders" / "Exports" / "Beach"
    photos.mkdir(parents=True)
    for p in sorted((card / "DCIM" / "100CANON").glob("*.JPG")):
        shutil.copy2(p, photos / p.name)
    code2, out2 = run("new_shoot.py", "make", photos, env=env, timeout=300)
    check("a backup into a folder on the drive, and a post kit beside it", (got or {}).get("state") == "saved" and code == 0 and code2 == 0
          and (place / "The Assistant").is_dir(), out_ + out2)
    shutil.rmtree(home)
    home.mkdir()
    was = snap(top)
    code, text, got = py("import studio_file\nout([studio_file.find_existing(), studio_file.found_words()])", env)
    rows = (got or [[]])[0]
    check("find_existing looks one folder down and says which folder", len(rows) == 1 and rows[0]["path"] == str(place)
          and rows[0]["home"] == str(place / "The Assistant") and rows[0]["kits"] == 1 and rows[0]["backups"] == 1
          and rows[0]["words"] == "an Assistant folder with 1 post kit and 1 backup in CLIENT WORK on G PAPA", text)
    for script, more in (("new_shoot.py", ("make", photos)), ("posts.py", ("setup", "--where", top))):
        code, out_ = run(script, *more, env=env)
        check(f"{script} {more[0]} makes no second Assistant folder; it says what is there and asks", code != 0 and "CLIENT WORK on G PAPA" in out_ and snap(top) == was, out_)
    code, out_ = run("new_kit_box.py", "new", "Beach two", photos, env=env)
    # the chat command now says posts.py's line ("There is already an Assistant folder with ... Nothing was made.")
    check("nor does the box on the post kits page", code != 0 and "an Assistant folder" in out_ and "CLIENT WORK on G PAPA" in out_ and snap(top) == was, out_)
    code, out_ = run("studio_file.py", "adopt", "--home", place / "The Assistant", "--place", place, env=env)
    code2, text, got = py("import posts, studio_file\nout([len(posts.kits(posts.home())), studio_file.load()['drives']['session']])", env)
    check("on their yes both come back", code == 0 and got == [1, str(place)] and snap(top) == was, out_ + text)
    code, out_ = run("studio_file.py", "found", env=env)
    check("and `found` has nothing new to say", "NONE:" in out_, out_)

    # what is never looked inside
    base, home, env = world(work, "j-skip", [{"name": "G PAPA", "id": "GP"}])
    top = base / "drives" / "G PAPA"
    for n in (".hidden", "Backups.backupdb", "Pics.photoslibrary", "a/deeper"):
        (top / n / ".studio" / "one").mkdir(parents=True)
        (top / n / ".studio" / "one" / "manifest.json").write_text("{}")
    if not WINDOWS:
        elsewhere = base / "elsewhere"
        (elsewhere / ".studio" / "one").mkdir(parents=True)
        (elsewhere / ".studio" / "one" / "manifest.json").write_text("{}")
        (top / "link").symlink_to(elsewhere, target_is_directory=True)
    code, text, got = py("import studio_file, where\nout([studio_file.find_existing(), studio_file.RECORDS_NAME == where.RECORDS])", env)
    check("a hidden folder, Time Machine, a photo library, a link and anything two folders down are left alone; the records' folder has the name where.py gives it",
          got == [[], True], text)
    bare = {k: v for k, v in env.items() if k != "STUDIO_DRIVES_FOR_TESTS"}
    code, text, got = py("""
import studio_file, this_computer
this_computer.volumes = lambda *a, **k: (_ for _ in ()).throw(SystemExit("the real drives were asked"))
out(studio_file.find_existing())
""", bare)
    check("under a test's home with no pretend drives, the real ones are not even asked about", got == [], text)


def joined_full_and_damaged(work):
    print("joined (T22, D4): a full disk of the computer's own, and settings that can't be read, stop every door before a byte")
    base, home, env = world(work, "j-full", [{"name": "Big Kahuna", "id": "BK"}, {"name": "Second", "id": "S2"}])
    big, second = base / "drives" / "Big Kahuna", base / "drives" / "Second"
    card, card2 = base / "CARD", base / "CARD2"
    a_card(card)
    a_card(card2, (2,))
    run("studio_file.py", "defaults", "--drive", big, env=env)
    code, out_ = night(card, env, "--name", "one")
    check("the ordinary backup", code == 0, out_)
    rec = next(p for p in (big / ".studio").iterdir() if (p / "manifest.json").is_file())
    photos = base / "folders" / "Beach"
    photos.mkdir()
    shutil.copy2(next((card / "DCIM" / "100CANON").glob("*.JPG")), photos / "a.JPG")
    was, was2 = snap(big), snap(second)
    full = dict(env, STUDIO_OWN_DISK_FREE_FOR_TESTS=str(5 * 1024 * 1024))
    for script, args in (("night.py", ("--source", card2, "--by-time")), ("second_copy.py", (rec, "--to", second)), ("new_shoot.py", ("make", photos)),
                         ("rename_shoot.py", (rec, "--shoot", "s1", "--name", "Hannah"))):
        code, out_ = run(script, *args, env=full)
        check(f"{script} with the computer's own disk full: the one plain line, and nothing on the drives moves",
              code != 0 and "own disk is full. Free some space, then try again." in out_ and "Traceback" not in out_
              and snap(big) == was and snap(second) == was2, out_)
    # the Studio File damaged, and no version before
    for p in home.glob("studio*.json"):
        p.unlink()
    (home / "studio.json").write_bytes(b'{"drives": {"sess')
    for script, args in (("night.py", ("--source", card2, "--by-time")), ("new_shoot.py", ("make", photos))):
        code, out_ = run(script, *args, env=env)
        check(f"{script} with settings that can't be read: stops, chooses nothing, and leaves the damaged file where it is",
              code != 0 and "Traceback" not in out_ and snap(big) == was and (home / "studio.json").read_bytes() == b'{"drives": {"sess', out_)
    # one lost byte in the records of a finished backup: settle/rename say so rather than read it as empty
    m = rec / "index.json"
    whole = m.read_bytes()
    m.write_bytes(whole[: len(whole) // 2])
    for p in rec.glob("index.prev.json"):
        p.rename(base / "index.prev.kept")
    plain = snap(big)
    code, out_ = run("rename_shoot.py", rec, "--shoot", "s1", "--name", "Hannah", env=env)
    now = {k: v for k, v in snap(big).items() if k.endswith(".JPG")}
    check("rename_shoot.py on a record cut in half moves no photo (record_file)", now == {k: v for k, v in plain.items() if k.endswith(".JPG")}, out_)


def joined_hold(work):
    print("joined (N17): the report server's renames hold off an update until the last one is done")
    base, home, env = world(work, "j-hold", [{"name": "Big Kahuna", "id": "BK"}])
    big, card = base / "drives" / "Big Kahuna", base / "CARD"
    a_card(card)
    run("studio_file.py", "defaults", "--drive", big, env=env)
    code, out_ = night(card, env, "--name", "one")
    rec = next(p for p in (big / ".studio").iterdir() if (p / "manifest.json").is_file())
    code, text, got = py(f"""
import serve_report, fresh
r = serve_report.Renames({str(rec)!r}, Path({str(rec)!r}))
seen = []
real = serve_report.subprocess.run
def slow(*a, **k):                       # the real rename runs; what is in hand is noted while it does
    seen.append(fresh.holding())
    return real(*a, **k)
serve_report.subprocess.run = slow
before = fresh.holding()
r.ask("s1", "Hannah"); r.ask("s1", "Hannah", kind="files")
asked = fresh.holding()
class H: pass
kept = fresh.restart(H())                # what a page request does when newer code is on disk: refused while work is in hand
t = time.time()
while (r.queue or r._busy() or fresh.holding()) and time.time() - t < 90:
    time.sleep(.05)
out({{"before": before, "asked": asked, "kept": kept, "during": seen, "after": fresh.holding(), "states": [v["state"] for v in r.state.values()]}})
""", env)
    g = got or {}
    check("nothing in hand before; a rename asked for holds, through each one in line; restart() stays; let go at the end",
          g.get("before") == [] and g.get("asked") == ["renames"] and g.get("kept") is False and len(g.get("during") or []) >= 2 and all(x == ["renames"] for x in g["during"])
          and g.get("after") == [] and g.get("states") == ["done", "done"], text)
    check("and both renames really happened on the drive", any(n.startswith("Hannah") for n in os.listdir(big)) and len(photos_on(big)) == 3
          and all(n.startswith("Hannah") for n in photos_on(big)), [os.listdir(big), photos_on(big)])


def main():
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    groups = [record_file_writes, record_file_reads, record_file_update, no_call_on_a_folder_path, computer_small_helpers,
              own_disk, remembered_answers, studio_file_whole, never_a_card, blank_card, my_drive, the_drive_by_its_id, a_pc_and_its_letters,
              found_again, no_test_file, two_backups_one_name, where_today, holds,
              a_save_that_fails_or_stops, a_list_record, studio_file_cut_off, a_card_at_the_saved_path,
              a_drive_spelled_another_way, two_cards_one_reader,
              joined_drive_by_id, joined_never_a_card, joined_found_again, joined_full_and_damaged, joined_hold]
    work = Path(tempfile.mkdtemp(prefix="drive-safety-foundation-")).resolve()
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
                if MAC and not p.is_symlink():
                    flags = os.lstat(p).st_flags
                    if flags & stat.UF_IMMUTABLE:
                        os.chflags(p, flags & ~stat.UF_IMMUTABLE)
                if p.is_dir() and not p.is_symlink():
                    os.chmod(p, 0o755)
            except OSError:
                pass
        shutil.rmtree(work, ignore_errors=True)
    print(f"\n{'ALL OK' if not FAILED else str(len(FAILED)) + ' FAILED'}" + (f" ({len(SKIPPED)} skipped)" if SKIPPED else ""))
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
