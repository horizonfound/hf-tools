#!/usr/bin/env python3
"""Drive safety, the "bytes" lane (Dec 23, 2026; docs/drive-safety-fix-plan-2026-12-23.md): the one step that
changes bytes inside a photographer's file (a sideways video clip's 36-byte turn, in the backup's own copy), and
the first-look pictures. One group per entry, each with the fault it closes and the ordinary day it must leave
alone:

  d11  a turn, a finished cut-off turn or an undo proves the file is the backup's own clip BEFORE it writes
  t40  a clip an older run changed and never proved is finished or put back properly, and the step is never
       called finished while one is half way (by a turn or by an undo)
  t42  a turning log that can't be read is never taken for "no log": it is put back together from the backup's
       list of files and the clips themselves, and what was there is kept
  n10  the step takes the rename lock (and steps aside, never stopping the backup, when a rename has it), and a
       clip that is a link is never written through
  n9   one clip can be put back (--undo --only "<clip>"), and it stays put back
  n8   two shoots that share a photo name each keep their own first-look picture
  t2   a clip protected in the camera left a locked copy: the backup's own copy is unlocked and turned, and a
       drive that still refuses is said in plain words and never holds the backup up
  t19  the first-look records are saved whole with the same bytes, and picks that can't be read are never "no picks"
  review  what two reviewers found in the above: an undo cut off anywhere and then a plain run, half-written notes,
       a lost log over clips never turned, a linked folder, a full drive, the lock not held for the slow look
  conn    the other areas' own code joined to this one, nothing standing in: a real rename, join, sort and settle cut off
       part way; the report, its page server, Name your shoots and the client note finding the pictures; the same
       card, the photo drive and a second copy asked about clips that were turned
  t3   the newly listed raw kinds count as photos; one that can't be shown is a gap, never an error

Everything is pretend: a scratch STUDIO_HOME per backup, no drives looked at (STUDIO_DRIVES_FOR_TESTS names an
empty list), pretend cards and drives that are folders in a scratch folder, the tiny test clip. No browser, no
page server, no port, nothing on the screen. The memory card's files are hashed before and after.

    python3 tests/drive_safety_bytes_check.py [--only <group>]

DRIVE_SAFETY_SCRIPTS=<folder> points the test at another copy of the scripts (how each check was seen to fail on
the scripts as they were before the change; that folder needs the reel skill's scripts beside it, as in the plugin).
"""
import hashlib
import json
import os
import random
import shutil
import struct
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPTS = Path(os.environ.get("DRIVE_SAFETY_SCRIPTS") or ROOT / "plugins" / "the-engine" / "skills" / "studio-manager" / "scripts")
CLIP = HERE / "fixtures" / "loud-tone-3s.mp4"
WINDOWS = os.name == "nt"
FAILED, SKIPPED = [], []
ENTRY_KEYS = ["file", "original", "turn", "how", "status", "at", "was", "now", "size", "card_sha256", "sha256", "checked"]

PRELUDE = f"""
import json, os, sys
from pathlib import Path
sys.path.insert(0, {str(SCRIPTS)!r})
sys.dont_write_bytecode = True
def out(x):
    print("JSON:" + json.dumps(x, default=str))
"""


if hasattr(sys.stdout, "reconfigure"):      # a PC's own code page has no letter for some names a failure would print
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def check(what, ok, detail=""):
    print(("  ok    " if ok else "  FAIL  ") + what + ("" if ok or not detail else f"\n        {str(detail)[-1400:]}"), flush=True)
    if not ok:
        FAILED.append(what)


def skip(what, why):
    SKIPPED.append(what)
    print(f"  SKIP  {what}   [{why}]", flush=True)


def base_env(env=None):
    e = dict(os.environ)
    for k in ("STUDIO_FOLDERS_FOR_TESTS", "STUDIO_SHOOT_LOCK_HELD"):
        e.pop(k, None)
    e.update({"STUDIO_NO_WINDOWS_FOR_TESTS": "1", "STUDIO_IDEAS_POPUP_FOR_TESTS": "off", "PYTHONDONTWRITEBYTECODE": "1",
              "PYTHONUTF8": "1", "STUDIO_RENAME_WAIT_FOR_TESTS": "0.6"})
    e.update({k: str(v) for k, v in (env or {}).items()})
    return e


def run(script, *args, env=None, timeout=600):
    """(exit code, everything printed) of one of the plugin's scripts, run as a photographer's computer runs it."""
    try:
        r = subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)], capture_output=True, encoding="utf-8",
                           errors="replace", env=base_env(env), timeout=timeout)
    except subprocess.TimeoutExpired:
        return 124, f"TIMED OUT after {timeout} s"
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def py(code, env=None, timeout=600):
    """Run a few lines against the plugin's scripts in a program of their own; what they hand to out(), and all
    they printed."""
    r = subprocess.run([sys.executable, "-c", PRELUDE + code], capture_output=True, encoding="utf-8", errors="replace",
                       env=base_env(env), timeout=timeout)
    text = (r.stdout or "") + (r.stderr or "")
    got = None
    for line in (r.stdout or "").splitlines():
        if line.startswith("JSON:"):
            got = json.loads(line[5:])
    return got, text


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def read(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def clip_at(dst, when, pad):
    """A copy of the tiny test clip whose own header says it was recorded at `when`, and whose bytes differ from
    every other copy (so no two clips share a hash)."""
    data = bytearray(CLIP.read_bytes())
    at = data.find(b"mvhd")
    assert at > 0 and data[at + 4] == 0, "the test clip's header is not the kind this test rewrites"
    secs = int((when.astimezone(timezone.utc) - datetime(1904, 1, 1, tzinfo=timezone.utc)).total_seconds())
    struct.pack_into(">II", data, at + 8, secs, secs)
    dst.write_bytes(bytes(data) + b"\0" * pad)


class Backup:
    """A pretend card of three sideways clips, copied and checked by the real backup, up to its one look."""

    def __init__(self, work, tag, turns=(90, 90, 270)):
        self.home, self.drive, self.card = work / f"home-{tag}", work / f"drive-{tag}", work / f"CARD-{tag}"
        self.home.mkdir()
        self.drive.mkdir()
        d = self.card / "DCIM" / "100CANON"
        d.mkdir(parents=True)
        nodrives = work / f"no-drives-{tag}.json"
        nodrives.write_text("[]", encoding="utf-8")                 # the drives really plugged in are never looked at
        self.env = {"STUDIO_HOME": self.home, "STUDIO_DRIVES_FOR_TESTS": nodrives}
        start = datetime(2026, 6, 6, 10, 0, 0).astimezone()
        self.files = [f"DCIM/100CANON/MVI_{8001 + i}.MP4" for i in range(3)]
        for i, f in enumerate(self.files):
            clip_at(self.card / f, start + timedelta(minutes=3 * i), pad=i + 1)
        self.before = {f: sha(self.card / f) for f in self.files}
        self.turns = turns
        run("studio_file.py", "set", "--drive", self.drive, "--offered", "1", "--file-names", "shoot", env=self.env)
        self.code, self.out = self.night()
        self.session = self.drive / "2026-11-11 turn card"
        self.st = self.session / "_studio"          # the records, until the backup is put away
        self.ok = self.code == 4
        if self.ok:
            self.say_turns()

    def night(self):
        return run("night.py", "--source", self.card, "--name", "turn card", "--date", "2026-11-11", env=self.env)

    def say_turns(self):
        """What the Mac's look at the clip pages would have written: which way up each clip is."""
        (self.st / "clip-sheets.json").write_text(json.dumps({"made": 3, "of": 3, "pages": [], "clips": [
            {"n": i + 1, "file": f, "group": "g01", "turn": tn, "sure": bool(tn)} for i, (f, tn) in enumerate(zip(self.files, self.turns))]}),
            encoding="utf-8")

    def decide(self, name="Chair"):
        groups = read(self.st / "groups.json")["groups"]
        shoots = [{"id": f"s{i}", "suggested": name, "groups": [g["id"]], "photos": g["count"], "recap": "Test frames.", "why": "test"}
                  for i, g in enumerate(groups, 1)]
        (self.st / "shoots.json").write_text(json.dumps({"decided_by": "test", "shoots": shoots}), encoding="utf-8")

    def rotate(self, *flags, env=None):
        return run("clips.py", "rotate", self.st, *flags, env=dict(self.env, **(env or {})))

    def log(self):
        return read(self.st / "clip-rotations.json")

    def entry(self, i):
        return next(t for t in self.log()["turns"] if t["original"] == self.files[i])

    def path(self, i):
        """Where clip i is now (the sort moves it)."""
        ix = {p.get("original") or p["file"]: p["file"] for p in read(self.st / "index.json")["photos"]}
        root = self.session if self.st.name == "_studio" else self.st.parent.parent
        return root / ix[self.files[i]]

    def manifest(self, i):
        return read(self.st / "manifest.json")["files"][self.files[i]]

    def card_untouched(self):
        return {f: sha(self.card / f) for f in self.files} == self.before

    def is_cards(self, i):
        return sha(self.path(i)) == self.before[self.files[i]]

    def is_turned(self, i):
        """The clip is the card's file apart from the 36 bytes of its turn, and the records say so."""
        t, m = self.entry(i), self.manifest(i)
        if not all(k in t for k in ("at", "was", "now")) or not self.path(i).is_file():
            return False
        data = bytearray(self.path(i).read_bytes())
        now = bytes(data[t["at"]:t["at"] + 36]).hex()
        data[t["at"]:t["at"] + 36] = bytes.fromhex(t["was"])
        return (now == t["now"] and now != t["was"] and hashlib.sha256(bytes(data)).hexdigest() == self.before[self.files[i]]
                and m["sha256"] == sha(self.path(i)) and m.get("card_sha256") == self.before[self.files[i]] and m.get("turned") == t["turn"])

    def planned(self):
        """The log as a run leaves it the moment before the first byte changes: every sideways clip planned."""
        got, text = py(f"""
import clips
root, records, plan = clips.plan_rotations({str(self.st)!r})
clips._save_json(clips.rotations_file(records), dict(clips.rotations(records), turns=plan, planned="2026-11-11T10:00:00", status="turning"))
out([t["status"] for t in plan])
""", env=self.env)
        return got, text

    def facts(self):
        """What the plugin itself says about this backup's turned clips, as the report and the backup ask it."""
        got, _text = py(f"""
import clips
out({{"done": clips.rotations_done({str(self.st)!r}), "turned": len(clips.turned({str(self.st)!r})), "words": clips.turned_words({str(self.st)!r})}})
""", env=self.env)
        return got or {}


def other_bytes(n, seed):
    rnd = random.Random(seed)
    return bytes(rnd.getrandbits(8) for _ in range(n))


# ---------------------------------------------------------------- the ordinary day, and N9

def ordinary(work):
    print("\nThe ordinary day: sideways clips turned after the sort, run again, put back (and N9: one clip put back)")
    b = Backup(work, "o")
    check("the backup copies the card and asks for its one look", b.ok, b.out[-600:])
    if not b.ok:
        return
    b.decide()
    code, out = b.night()
    records = b.drive / ".studio" / b.session.name
    check("the backup sorts the clips and is put away (exit 0)", code == 0 and (records / "settled.json").is_file(), out[-700:])
    if not (records / "manifest.json").is_file():
        return
    b.st = records
    code, out = b.rotate()
    log = b.log()
    check("a turn asked for after the sort is proved the same way: each clip is the card's file apart from its 36-byte turn, and the records keep both fingerprints",
          code == 0 and all(b.is_turned(i) for i in range(3)) and log["status"] == "done", out[-700:])
    check("the turned clips' log entries hold exactly what they always held, in the same order, and the log is saved in the same form",
          all(list(b.entry(i)) == ENTRY_KEYS and b.entry(i)["status"] == "checked" for i in range(3))
          and (b.st / "clip-rotations.json").read_text(encoding="utf-8") == json.dumps(log, indent=1), str(list(b.entry(0))))
    check("nothing in the run speaks of a rename, a link or a list put back together (nothing else was running)",
          "rename" not in out.lower() and "link" not in out and "put back together" not in out and "PROBLEM" not in out, out[-500:])
    was = [sha(b.path(i)) for i in range(3)], (b.st / "manifest.json").read_bytes()
    code, out = b.rotate()
    check("run again it changes nothing: not a clip, not the backup's list of files",
          code == 0 and ([sha(b.path(i)) for i in range(3)], (b.st / "manifest.json").read_bytes()) == was and b.log()["turns"] == log["turns"], out[-400:])
    f = b.facts()
    check("the report's line says three clips were turned, as it always has",
          f.get("turned") == 3 and f.get("done") is True and f.get("words", "").startswith("3 video clips were filmed with the camera on its side")
          and f.get("words", "").endswith("the clip on your memory card is exactly as it was."), str(f))

    print("  N9: one clip put back")
    code, out = b.rotate("--only", "MVI_8002.MP4")
    check("--only without --undo is not a command (nothing turns just one clip)", code not in (0, 1, 2) or "usage" in out, out[-300:])
    code, out = b.rotate("--undo", "--only", "MVI_9999.MP4")
    check("--undo --only with a name no clip has changes nothing, says so and lists the turned clips (exit 2)",
          code == 2 and "can't find" in out and all(b.is_turned(i) for i in range(3)) and "MVI_8001" in out, out[-500:])
    got, text = py("""
import clips
plan = [{"file": "Beach/Videos/X_0001.MP4", "original": "DCIM/100CANON/MVI_0001.MP4", "status": "checked", "turn": 90},
        {"file": "Park/Videos/X_0001.MP4", "original": "DCIM/101CANON/MVI_0001.MP4", "status": "checked", "turn": 90},
        {"file": "Park/Videos/X_0002.MP4", "original": "DCIM/101CANON/MVI_0002.MP4", "status": "left", "turn": 0}]
out([[len(a), len(b)] for a, b in (clips._only(plan, w) for w in ("mvi_0001.mp4", "Park/Videos/X_0001.MP4", "DCIM/100CANON/MVI_0001.MP4", "x_0002.mp4", "nope.mp4"))])
""", env=b.env)
    check("a name two turned clips share is not guessed at (both are found, so the command asks which); a name with its folder finds the one; capitals don't matter",
          got == [[2, 2], [1, 1], [1, 1], [1, 0], [0, 0]], text[-400:])
    code, out = b.rotate("--undo", "--only", "MVI_8002.MP4")
    e = b.entry(1)
    check("--undo --only \"MVI_8002.MP4\" puts that one clip back byte for byte as the card has it, and only that one",
          code == 0 and b.is_cards(1) and b.is_turned(0) and b.is_turned(2) and b.manifest(1)["sha256"] == b.before[b.files[1]]
          and not b.manifest(1).get("turned") and "put back as the card has it" in out, out[-600:])
    check("the log says it was put back because they asked, and the step is still finished",
          e["status"] == "left" and not e["turn"] and e.get("asked") is True and b.log()["status"] == "done", str(e)[:400])
    code, out = b.rotate()
    check("a later run of the step does not turn that clip again: it stays as the camera wrote it",
          code == 0 and b.is_cards(1) and b.is_turned(0) and b.is_turned(2) and b.entry(1).get("asked") is True, out[-500:])
    code, out = b.rotate("--undo", "--only", b.path(0).name)
    check("a clip can be named as it is called today, after the sort", code == 0 and b.is_cards(0) and b.is_turned(2), out[-500:])
    code, out = b.rotate("--undo")
    check("the full --undo still puts every turned clip back as the card has it", code == 0 and all(b.is_cards(i) for i in range(3))
          and b.log()["status"] == "done" and b.facts().get("turned") == 0, out[-500:])
    code, out = b.rotate()
    check("and, as before, a plain run after a full undo turns again the clips that undo put back (never the one put back by name)",
          code == 0 and b.is_turned(2) and b.is_cards(0) and b.is_cards(1), out[-500:])
    check("the card is exactly as it was", b.card_untouched())


# ---------------------------------------------------------------- D11

GARBLE = """
import builtins, clips
real_open = builtins.open
class Forgetful:
    '''A file on a drive that does not keep the first 36 bytes written to it (it stores noughts instead).'''
    def __init__(self, f): self.f, self.done = f, False
    def __enter__(self): return self
    def __exit__(self, *a): self.f.close(); return False
    def write(self, b):
        if len(b) == 36 and not self.done:
            self.done = True
            return self.f.write(bytes(36))
        return self.f.write(b)
    def __getattr__(self, name): return getattr(self.f, name)
def forgetful(path, mode="r", *a, **k):
    f = real_open(path, mode, *a, **k)
    return Forgetful(f) if mode == "r+b" and str(path).endswith(%r) else f
clips.open = forgetful
out({"code": clips.apply_rotations(%r, undo=%r)})
"""


def d11(work):
    print("\nD11: prove first, write second")
    b = Backup(work, "d")
    check("the backup copies the card and asks for its one look", b.ok, b.out[-600:])
    if not b.ok:
        return
    code, out = b.rotate()
    check("(three clips turned)", code == 0 and all(b.is_turned(i) for i in range(3)), out[-500:])
    # the undo road: their own files now sit at those names
    turned = [b.path(i).read_bytes() for i in range(3)]
    longer = turned[0][:9000] + other_bytes(4000, 1) + turned[0][9000:]          # their longer clip
    same_size = other_bytes(len(turned[1]), 2)                                    # another file of the very same size
    one_off = bytearray(turned[2]); one_off[-1] ^= 1                               # the turned clip, one byte different
    theirs = [longer, same_size, bytes(one_off)]
    for i in range(3):
        b.path(i).write_bytes(theirs[i])
    code, out = b.rotate("--undo")
    check("--undo writes nothing into a file that is not the clip the backup turned: a longer file, another file of the same size, the clip with one byte changed",
          [b.path(i).read_bytes() for i in range(3)] == theirs, out[-700:])
    check("each is left as it is and said so in plain words, with no PROBLEM and nothing claimed (exit 0)",
          code == 0 and out.count("left as it is") >= 3 and "PROBLEM" not in out and "nothing in it was changed" in out
          and all(b.entry(i)["status"] == "left" for i in range(3)), out[-700:])
    code, out = b.rotate()
    check("a later plain run does not write into them either", [b.path(i).read_bytes() for i in range(3)] == theirs, out[-500:])

    # the cut-off road: clips still planned, and a different file at one of those names when the step runs again
    r = Backup(work, "r")
    if not r.ok:
        check("the backup copies the card and asks for its one look", False, r.out[-600:])
        return
    got, text = r.planned()
    check("(a run cut off before its first write leaves three clips planned)", got == ["planned"] * 3, text[-500:])
    mine = other_bytes(r.path(1).stat().st_size, 3)
    r.path(1).write_bytes(mine)
    code, out = r.rotate()
    check("finishing a cut-off turn writes nothing into a file of the same size that is not the backup's clip",
          r.path(1).read_bytes() == mine, out[-700:])
    check("it is a PROBLEM said in plain words (exit 1), the other two clips are turned and checked, and the step is not called finished",
          code == 1 and "PROBLEM: MVI_8002.MP4" in out and "does not match the backup's record" in out and "nothing in it was changed" in out
          and r.is_turned(0) and r.is_turned(2) and r.entry(1)["status"] == "planned" and r.log()["status"] == "done with problems"
          and r.facts().get("done") is False, out[-700:])
    code, out = r.rotate()
    check("run again it still writes nothing there, and says so again", code == 1 and r.path(1).read_bytes() == mine, out[-400:])
    shutil.copyfile(r.card / r.files[1], r.path(1))
    code, out = r.rotate()
    check("once the backup's own clip is back at that name the same run finishes: turned, checked, step done",
          code == 0 and all(r.is_turned(i) for i in range(3)) and r.log()["status"] == "done", out[-500:])

    # the write that does not hold: the 36 bytes read just before are put back
    code, out = r.rotate("--undo")
    check("(all three put back, to turn again)", code == 0 and all(r.is_cards(i) for i in range(3)), out[-400:])
    got, text = py(GARBLE % ("MVI_8001.MP4", str(r.st), False), env=r.env)
    check("when the 36 bytes do not read back as written, the bytes that were there are put back: the clip is the card's file again",
          r.is_cards(0), text[-700:])
    check("that clip is a PROBLEM for the run (exit 1) and marked left; the other two are turned and checked",
          (got or {}).get("code") == 1 and "PROBLEM: MVI_8001.MP4" in text and r.entry(0)["status"] == "left" and r.is_turned(1) and r.is_turned(2), text[-700:])
    code, out = r.rotate()
    check("the next run, on a drive that keeps what is written, turns that clip like any other", code == 0 and all(r.is_turned(i) for i in range(3)) and r.log()["status"] == "done", out[-500:])
    got, text = py(GARBLE % ("MVI_8001.MP4", str(r.st), True), env=r.env)
    check("the same in an --undo: the turn that was there is put back, the clip is still the turned clip the records describe, and its record is not touched",
          (got or {}).get("code") == 1 and "PROBLEM: MVI_8001.MP4" in text and r.is_turned(0) and r.entry(0)["status"] == "checked"
          and r.is_cards(1) and r.is_cards(2) and r.log()["status"] == "done with problems", text[-700:])
    code, out = r.rotate("--undo")
    check("and the next --undo puts it back as the card has it", code == 0 and all(r.is_cards(i) for i in range(3)), out[-500:])
    check("the cards are exactly as they were", b.card_untouched() and r.card_untouched())


# ---------------------------------------------------------------- T40

def t40(work):
    print("\nT40: a clip changed by an older run and never proved")
    b = Backup(work, "t")
    check("the backup copies the card and asks for its one look", b.ok, b.out[-600:])
    if not b.ok:
        return
    code, out = b.rotate()
    check("(three clips turned)", code == 0 and all(b.is_turned(i) for i in range(3)), out[-500:])

    def left_written(i):
        """As the older order left a clip when it was cut off: bytes changed, marked "written", nothing proved."""
        log = b.log()
        for t in log["turns"]:
            if t["original"] == b.files[i]:
                t["status"] = "written"
                t.pop("sha256", None)
                t.pop("checked", None)
        log["status"] = "turning"
        (b.st / "clip-rotations.json").write_text(json.dumps(log), encoding="utf-8")

    left_written(0)
    code, out = b.rotate()
    check("a clip left \"written\" that is the card's file apart from its turn is finished by the next run, as before",
          code == 0 and b.is_turned(0) and b.entry(0)["status"] == "checked" and b.log()["status"] == "done", out[-500:])
    # the same, but the clip no longer matches the backup's record
    left_written(0)
    bad = bytearray(b.path(0).read_bytes()); bad[100] ^= 1
    b.path(0).write_bytes(bytes(bad))
    code, out = b.rotate()
    check("a clip left \"written\" that cannot be proved is a PROBLEM, nothing more is written into it, and the step is not finished",
          code == 1 and "PROBLEM: MVI_8001.MP4" in out and b.path(0).read_bytes() == bytes(bad) and b.entry(0)["status"] == "written"
          and b.facts().get("done") is False, out[-600:])
    code, out = b.rotate("--undo")
    check("an --undo then puts the two good clips back, writes nothing into the unproved one, and does NOT mark the step finished",
          b.is_cards(1) and b.is_cards(2) and b.path(0).read_bytes() == bytes(bad) and b.log()["status"] != "done"
          and b.facts().get("done") is False and b.entry(0)["status"] == "written", out[-600:] + str(b.log().get("status")))
    # the clip is the backup's own again (still holding the turn the older run wrote and never recorded)
    bad[100] ^= 1
    b.path(0).write_bytes(bytes(bad))
    code, out = b.rotate("--undo")
    check("once it can be proved, --undo puts a \"written\" clip back byte for byte as the card has it, and the records agree",
          code == 0 and b.is_cards(0) and b.manifest(0)["sha256"] == b.before[b.files[0]] and not b.manifest(0).get("turned")
          and b.log()["status"] == "done", out[-600:])
    # a turn cut off between its write and its note: still "planned" in the log, already turned on the drive
    c = Backup(work, "c")
    if not c.ok:
        check("the backup copies the card and asks for its one look", False, c.out[-600:])
        return
    c.planned()
    e = c.entry(0)
    data = bytearray(c.path(0).read_bytes()); data[e["at"]:e["at"] + 36] = bytes.fromhex(e["now"])
    c.path(0).write_bytes(bytes(data))
    code, out = c.rotate("--undo")
    check("an --undo after a turn was cut off just past its write puts that clip back too (it is still \"planned\" in the log)",
          code == 0 and all(c.is_cards(i) for i in range(3)) and "MVI_8001.MP4: put back as the card has it" in out, out[-600:])
    # the version before the log says "done" while the log itself can't be read: never taken for finished
    logp = c.st / "clip-rotations.json"
    (c.st / "clip-rotations.prev.json").write_text(json.dumps(dict(c.log(), status="done")), encoding="utf-8")
    logp.write_text("", encoding="utf-8")
    check("a version before that says \"done\" does not make the step finished while the log itself can't be read", c.facts().get("done") is False)
    check("the cards are exactly as they were", b.card_untouched() and c.card_untouched())


# ---------------------------------------------------------------- T42

def t42(work):
    print("\nT42: a turning log that can't be read is never \"no log\"")
    b = Backup(work, "l")
    check("the backup copies the card and asks for its one look", b.ok, b.out[-600:])
    if not b.ok:
        return
    code, out = b.rotate()
    check("(three clips turned)", code == 0 and all(b.is_turned(i) for i in range(3)), out[-500:])
    logp, prev = b.st / "clip-rotations.json", b.st / "clip-rotations.prev.json"
    good = logp.read_text(encoding="utf-8")
    check("the log is saved whole with its version before kept beside it, in the form it always had",
          prev.is_file() and isinstance(read(prev), dict) and good == json.dumps(json.loads(good), indent=1)
          and not list(b.st.glob("clip-rotations.json.tmp")), str(sorted(p.name for p in b.st.glob("clip-rot*"))))
    # (a) cut short, and no version before (as a log an older version wrote)
    cut = good[: len(good) // 3]
    logp.write_text(cut, encoding="utf-8")
    prev.unlink(missing_ok=True)
    f = b.facts()
    check("with the log unreadable the report still says three clips were turned (the backup's list of files knows), and the step is not called done",
          f.get("turned") == 3 and "3 video clips" in f.get("words", "") and f.get("done") is False, str(f))
    code, out = b.rotate("--dry-run")
    check("a dry run over an unreadable log writes nothing (the log file is as it was)", code == 0 and logp.read_text(encoding="utf-8") == cut, out[-400:])
    as_turned = [sha(b.path(i)) for i in range(3)]
    got, text = py(f"""
import clips
clips.REBUILD_LOST_LOG = False
out({{"code": clips.apply_rotations({str(b.st)!r}, undo=True)}})
""", env=b.env)
    check("(with the switch the other way, an unreadable log stops the step in plain words and nothing is changed, the log included)",
          (got or {}).get("code") == 1 and "STOP: I can't read" in text and logp.read_text(encoding="utf-8") == cut
          and [sha(b.path(i)) for i in range(3)] == as_turned, text[-500:])
    code, out = b.rotate("--undo")
    check("--undo over an unreadable log puts the log back together and puts all three clips back as the card has them",
          code == 0 and all(b.is_cards(i) for i in range(3)) and "put back together" in out and out.count("put back as the card has it") == 3, out[-700:])
    aside = list(b.st.glob("clip-rotations.damaged-*"))
    check("what was in the unreadable log is kept beside it, not written over", len(aside) == 1 and aside[0].read_text(encoding="utf-8") == cut,
          str(sorted(p.name for p in b.st.glob("clip-rot*"))))
    code, out = b.rotate()
    check("(turned again)", code == 0 and all(b.is_turned(i) for i in range(3)), out[-400:])
    # (b) emptied (a save cut off by a power cut), with a good version before beside it
    logp.write_text("", encoding="utf-8")
    hashes = [sha(b.path(i)) for i in range(3)]
    f = b.facts()
    code, out = b.rotate()
    check("an emptied log is put back together without touching a clip: three still turned and checked, step done",
          code == 0 and [sha(b.path(i)) for i in range(3)] == hashes and all(b.is_turned(i) for i in range(3)) and b.log()["status"] == "done"
          and f.get("turned") == 3 and b.facts().get("turned") == 3, out[-600:])
    # (c) a turn that was written and never recorded, the log unreadable, nothing beside it
    code, out = b.rotate("--undo")
    check("(all three put back)", code == 0 and all(b.is_cards(i) for i in range(3)), out[-400:])
    got, text = py(f"""
import clips
p = {str(b.path(0))!r}
tm = clips.track_matrix(p)
now = clips.matrix_for(90, tm["w"], tm["h"])
with open(p, "r+b") as f:
    f.seek(tm["at"]); f.write(now)
out(tm["at"])
""", env=b.env)
    logp.write_text("{\"turns\": [", encoding="utf-8")
    for p in b.st.glob("clip-rotations.prev.json"):
        p.unlink()
    code, out = b.rotate()
    check("a turn that was written and never written down is found by one read, proved against the card's fingerprint and finished",
          code == 0 and b.is_turned(0) and b.entry(0)["status"] == "checked" and b.manifest(0).get("turned") == 90, out[-700:])
    check("with the log lost, no other clip is turned on a guess: the two that were put back stay as the camera wrote them, now and on the next run",
          b.is_cards(1) and b.is_cards(2) and b.rotate()[0] == 0 and b.is_cards(1) and b.is_cards(2) and b.log()["status"] == "done", out[-500:])
    # (c2) the same, but the clip is not the backup's clip any more: a PROBLEM, never "left" and finished
    kept_clip, kept_log = b.path(1).read_bytes(), logp.read_bytes()
    e = b.entry(0)                      # (its turn, 90 degrees, is what clip 2 is given too)
    odd = bytearray(kept_clip); odd[-1] ^= 1
    if "now" in e:
        odd[e["at"]:e["at"] + 36] = bytes.fromhex(e["now"])
    b.path(1).write_bytes(bytes(odd))
    logp.write_text("{", encoding="utf-8")
    code, out = b.rotate()
    check("with the log lost, a clip that carries a turn and is not what the backup checked is a PROBLEM, untouched, and the step is not finished",
          code == 1 and "PROBLEM: MVI_8002.MP4" in out and b.path(1).read_bytes() == bytes(odd) and b.facts().get("done") is False, out[-600:])
    b.path(1).write_bytes(kept_clip)
    logp.write_bytes(kept_log)
    # (d) the backup's own list of files can't be read: stop in plain words, change nothing
    mp = b.st / "manifest.json"
    kept = mp.read_bytes()
    before = [sha(b.path(i)) for i in range(3)], logp.read_bytes()
    mp.write_text("{\"files\": {", encoding="utf-8")
    code, out = b.rotate("--undo")
    check("when the backup's list of files can't be read the step stops in plain words (exit 1) and changes nothing: no clip, no log",
          code == 1 and "STOP: I can't read this backup's own lists" in out and "Traceback" not in out
          and ([sha(b.path(i)) for i in range(3)], logp.read_bytes()) == before and mp.read_text(encoding="utf-8") == "{\"files\": {", out[-600:])
    mp.write_bytes(kept)
    check("the card is exactly as it was", b.card_untouched())


# ---------------------------------------------------------------- N10

HOLD = """
import this_computer
f = open(%r, "ab")
got = this_computer.try_lock(f)
print("HELD" if got else "NOT HELD", flush=True)
sys.stdin.read()
"""


class holding:
    """Another program on this computer holding the rename lock, as a rename or a join does for its run."""

    def __init__(self, home):
        self.home = Path(home)

    def __enter__(self):
        self.p = subprocess.Popen([sys.executable, "-c", PRELUDE + HOLD % str(self.home / "shoot-files.lock")], stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, encoding="utf-8", env=base_env({"STUDIO_HOME": self.home}))
        return self.p.stdout.readline().strip() == "HELD"

    def __exit__(self, *exc):
        self.p.stdin.close()            # it reads to the end of its input, then ends by itself
        self.p.wait(30)
        self.p.stdout.close()
        return False


def n10(work):
    print("\nN10: the rename lock, and a clip that is a link")
    b = Backup(work, "n")
    check("the backup copies the card and asks for its one look", b.ok, b.out[-600:])
    if not b.ok:
        return
    for p in b.st.glob("clip-rotations*.json"):
        p.unlink()                      # as when the backup first reaches the step (a Mac has already looked once, with nobody in the test clips)
    with holding(b.home) as held:
        check("(another program holds the rename lock)", held)
        code, out = b.rotate()
        f = b.facts()
        log = b.log() if (b.st / "clip-rotations.json").is_file() else {}
        check("while a rename has the files the turn steps aside: one plain line, exit 0 (never a stopped backup), not a byte changed",
              code == 0 and "A rename is still at work" in out and all(b.is_cards(i) for i in range(3)) and "PROBLEM" not in out, out[-600:])
        check("the log notes the clips as owed, the step is not called done, and the report's line says how many are still on their side",
              (log.get("owed") or {}).get("clips") == 3 and log.get("status") != "done" and f.get("done") is False
              and "3 video clips filmed with the camera on its side were not turned upright" in f.get("words", ""), str(log)[:300] + str(f))
        halfway = json.dumps(dict(log, status="turning"))
        (b.st / "clip-rotations.json").write_text(halfway, encoding="utf-8")
        b.rotate()
        check("a log in the middle of a run is not written to by a run that has to step aside (that run may be the one at work)",
              (b.st / "clip-rotations.json").read_text(encoding="utf-8") == halfway)
        code, out = b.rotate("--undo")
        check("an --undo asked for meanwhile changes nothing and says to try again (exit 1)",
              code == 1 and "Nothing was changed" in out and all(b.is_cards(i) for i in range(3)), out[-400:])
        code, out = b.rotate("--dry-run")
        check("a dry run only reads, so it does not wait for the lock", code == 0 and "would be turned" in out, out[-300:])
    code, out = b.rotate()
    f = b.facts()
    check("the next run, with the rename over, turns the owed clips, each proved as every turn is, and the note is gone",
          code == 0 and all(b.is_turned(i) for i in range(3)) and "owed" not in b.log() and b.log()["status"] == "done"
          and "not turned upright" not in f.get("words", "") and f.get("turned") == 3, out[-600:])
    with holding(b.home) as held:
        code, out = b.rotate("--undo", env={"STUDIO_SHOOT_LOCK_HELD": "1"})
        check("a run started by the job that itself holds the lock goes ahead", held and code == 0 and all(b.is_cards(i) for i in range(3)), out[-400:])

    if WINDOWS:
        skip("a clip that is a link is never written through", "making a link needs a special right on a PC")
        return
    # a link met when the step plans
    k = Backup(work, "k", turns=(90, 0, 0))
    if not k.ok:
        check("the backup copies the card and asks for its one look", False, k.out[-600:])
        return
    elsewhere = work / "their-archive"
    elsewhere.mkdir()
    real = elsewhere / "keep-this.mp4"
    shutil.copy2(k.path(0), real)
    was = real.read_bytes()
    k.path(0).unlink()
    os.symlink(real, k.path(0))
    code, out = k.rotate()
    check("a clip that is a link to a file kept elsewhere is not written through: that file is byte for byte as it was, and the clip is marked left",
          code == 0 and real.read_bytes() == was and k.entry(0)["status"] == "left" and "link" in k.entry(0).get("why", "")
          and k.is_turned(1) and k.is_turned(2) and k.path(0).is_symlink(), out[-600:])
    # a link swapped in after the step planned (a run cut off, then the file became a link)
    code, out = k.rotate("--undo")
    k.path(0).unlink()
    shutil.copyfile(k.card / k.files[0], k.path(0))
    got, text = k.planned()
    check("(planned again, with the real file in place)", bool(got) and got[0] == "planned", text[-400:])
    k.path(0).unlink()
    os.symlink(real, k.path(0))
    code, out = k.rotate()
    check("nor when the file became a link after the turn was planned", real.read_bytes() == was and k.entry(0)["status"] == "left"
          and "PROBLEM" not in out and code == 0, out[-600:])
    check("the cards are exactly as they were", b.card_untouched() and k.card_untouched())


# ---------------------------------------------------------------- N8

def jpeg(width, height, color):
    sys.path.insert(0, str(HERE))
    import pc_smoke as t  # noqa: E402  (its plain-Python JPEG)
    return t.jpeg_bytes(width, height, lambda bx, by, c=color: c)


def jpeg_size(path):
    """(width, height) read from a JPEG's own header."""
    data = Path(path).read_bytes()
    i = 2
    while i + 9 < len(data):
        if data[i] != 0xFF:
            i += 1
            continue
        kind = data[i + 1]
        if kind in (0xC0, 0xC1, 0xC2):
            h, w = struct.unpack(">HH", data[i + 5:i + 9])
            return w, h
        if kind in (0xD8, 0x01) or 0xD0 <= kind <= 0xD7:
            i += 2
            continue
        i += 2 + struct.unpack(">H", data[i + 2:i + 4])[0]
    return None


def n8(work):
    print("\nN8: two shoots that share a photo name")
    base = work / "n8"
    home = base / "home"
    home.mkdir(parents=True)
    nodrives = base / "no-drives.json"
    nodrives.write_text("[]", encoding="utf-8")
    env = {"STUDIO_HOME": home, "STUDIO_DRIVES_FOR_TESTS": nodrives}

    def session(name, picks):
        """A backup's folder with its records and its picks, made by hand (the photos are real small JPEGs)."""
        root = base / name
        st = root / "_studio"
        st.mkdir(parents=True)
        (st / "manifest.json").write_text("{}", encoding="utf-8")
        for sid, rel, (w, h), color in picks:
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            (root / rel).write_bytes(jpeg(w, h, color))
        (st / "sneak-peeks.json").write_text(json.dumps({"picks": [{"file": rel, "shoot": sid, "n": i + 1} for i, (sid, rel, _s, _c) in enumerate(picks)],
                                                         "picked_by": "test"}), encoding="utf-8")
        return root, st

    def listing(st):
        return sorted(p.relative_to(st / "sneak-peeks").as_posix() for p in (st / "sneak-peeks").rglob("*") if p.is_file())

    wide, tall, red, blue = (600, 400), (400, 600), (220, 30, 30), (30, 60, 220)
    # the camera started its numbers again: IMG_0010 is in both shoots (s1's is wide and red, s2's is tall and blue)
    root, st = session("shared", [("s1", "Red family/IMG_0010.JPG", wide, red), ("s1", "Red family/IMG_0020.JPG", wide, red),
                                  ("s2", "Blue family/IMG_0010.JPG", tall, blue), ("s2", "Blue family/IMG_0030.JPG", tall, blue)])
    code, out = run("sneak_peeks.py", "--night", root, env=env)
    got = listing(st) if (st / "sneak-peeks").is_dir() else []
    check("a photo name picked in two shoots gets one picture per shoot, each in its shoot's own folder and nowhere else; every other picture is where it always was",
          code == 0 and got == ["IMG_0020.jpg", "IMG_0030.jpg", "s1/IMG_0010.jpg", "s2/IMG_0010.jpg"], out[-400:] + str(got))
    if len(got) == 4:
        a, b = jpeg_size(st / "sneak-peeks" / "s1" / "IMG_0010.jpg"), jpeg_size(st / "sneak-peeks" / "s2" / "IMG_0010.jpg")
        check("each shoot's picture is of its own photo (s1's is the wide one, s2's the tall one)",
              bool(a and b) and a[0] > a[1] and b[0] < b[1], f"{a} {b}")
    paths, text = py(f"""
import sneak_peeks
st = Path({str(st)!r})
ask = [("s1", "Red family/IMG_0010.JPG"), ("s2", "Blue family/IMG_0010.JPG"), ("s1", "Red family/IMG_0020.JPG"), (None, "Red family/IMG_0020.JPG"),
       ("s3", "Third/IMG_0010.JPG"), ("s3", "Third/IMG_0020.JPG"), ("../x", "Red family/IMG_0020.JPG")]
out([sneak_peeks.preview_path(st, sid, f).relative_to(st).as_posix() for sid, f in ask])
""", env=env)
    check("preview_path finds each picture: the shoot's own where the name is shared, the old place everywhere else (and for a pick with no shoot)",
          (paths or [])[:4] == ["sneak-peeks/s1/IMG_0010.jpg", "sneak-peeks/s2/IMG_0010.jpg", "sneak-peeks/IMG_0020.jpg", "sneak-peeks/IMG_0020.jpg"], text[-500:])
    check("for a shoot with no picture of a shared name it never answers with another shoot's picture; a shoot id that is no folder name gets the old place",
          (paths or [])[4:] == ["sneak-peeks/s3/IMG_0010.jpg", "sneak-peeks/IMG_0020.jpg", "sneak-peeks/IMG_0020.jpg"], str(paths))
    times = {p: (st / "sneak-peeks" / p).stat().st_mtime_ns for p in got}
    code, out = run("sneak_peeks.py", "--night", root, env=env)
    check("run again it makes nothing new and moves nothing", code == 0 and "(0 new)" in out and listing(st) == got
          and {p: (st / "sneak-peeks" / p).stat().st_mtime_ns for p in got} == times, out[-300:])

    # the first picks hold one shoot's IMG_0010, a later pick the other's: never the first shoot's picture for it
    root3, st3 = session("again", [("s1", "Red family/IMG_0010.JPG", wide, red), ("s2", "Blue family/IMG_0010.JPG", tall, blue)])
    (st3 / "index.json").write_text(json.dumps({"photos": [{"file": "Red family/IMG_0010.JPG"}, {"file": "Blue family/IMG_0010.JPG"}]}), encoding="utf-8")
    for sid, rel in (("s1", "Red family/IMG_0010.JPG"), ("s2", "Blue family/IMG_0010.JPG")):
        (st3 / "sneak-peeks.json").write_text(json.dumps({"picks": [{"file": rel, "shoot": sid, "n": 1}]}), encoding="utf-8")
        run("sneak_peeks.py", "--night", root3, env=env)
    paths, text = py(f"""
import sneak_peeks
out(str(sneak_peeks.preview_path(Path({str(st3)!r}), "s2", "Blue family/IMG_0010.JPG")))
""", env=env)
    size = jpeg_size(paths) if paths and Path(paths).is_file() else None
    check("picked again from the other shoot, a shared name gets that shoot's own picture, not the one made for the first pick",
          bool(size) and size[0] < size[1], f"{paths} {size} {text[-300:]}")

    # the ordinary backup: no name shared
    root2, st2 = session("plain", [("s1", "Red family/IMG_0010.JPG", wide, red), ("s1", "Red family/IMG_0011.JPG", wide, red),
                                   ("s2", "Blue family/IMG_0012.JPG", tall, blue)])
    code, out = run("sneak_peeks.py", "--night", root2, env=env)
    check("a backup whose shoots share no photo name has its pictures exactly where they always were, and no folder is made",
          code == 0 and listing(st2) == ["IMG_0010.jpg", "IMG_0011.jpg", "IMG_0012.jpg"] and not [p for p in (st2 / "sneak-peeks").iterdir() if p.is_dir()]
          and "Pictures for the report's first look: 3 (3 new)." in out, out[-400:])
    paths, text = py(f"""
import sneak_peeks
st = Path({str(st2)!r})
out([sneak_peeks.preview_path(st, sid, f).relative_to(st).as_posix() for sid, f in [("s1", "Red family/IMG_0010.JPG"), ("s2", "Blue family/IMG_0012.JPG")]])
""", env=env)
    check("and preview_path answers with the old place for it", paths == ["sneak-peeks/IMG_0010.jpg", "sneak-peeks/IMG_0012.jpg"], text[-400:])


# ---------------------------------------------------------------- joined: the other areas' real code

def http(port, address):
    import http.client
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
    try:
        c.request("GET", address)
        r = c.getresponse()
        return r.status, r.read()
    finally:
        c.close()


def conn_pictures(work):
    """Two shoots whose camera started its numbers again: the whole road, with every area's own code."""
    base = work / "cp"
    home, drive, card = base / "home", base / "drive", base / "CARD"
    for d in (home, drive):
        d.mkdir(parents=True)
    (base / "none.json").write_text("[]", encoding="utf-8")
    env = {"STUDIO_HOME": home, "STUDIO_DRIVES_FOR_TESTS": base / "none.json"}
    ok, _text = py("import pictures\nout(pictures.ready()[0])", env=env)
    if not ok:
        return skip("the first-look pictures through every page", "no small pictures can be made here (Pillow)")
    sys.path.insert(0, str(HERE))
    import pc_smoke as smoke  # noqa: E402
    shapes = {"100CANON": (600, 400), "101CANON": (400, 600)}       # s1's photos are wide, s2's are tall
    for n, (folder, (w, h)) in enumerate(shapes.items()):
        d = card / "DCIM" / folder
        d.mkdir(parents=True)
        for i in range(6):
            when = datetime(2026, 6, 4 + n, 9, 0, 0) + timedelta(seconds=45 * i)
            (d / f"IMG_{10 + i:04d}.JPG").write_bytes(smoke.jpeg_bytes(w, h, lambda bx, by: (90, 120, 40 + 90 * n), smoke.exif_blob(when)))
    before = {p.name + p.parent.name: sha(p) for p in card.rglob("*.JPG")}
    run("studio_file.py", "set", "--drive", drive, "--offered", "1", "--file-names", "original", env=env)
    args = ("night.py", "--source", card, "--name", "two shoots", "--date", "2026-11-11")
    code, out = run(*args, env=env)
    st = drive / "2026-11-11 two shoots" / "_studio"
    if code != 4:
        return check("the backup of two shoots reaches its one look", False, out[-600:])
    groups = read(st / "groups.json")["groups"]
    (st / "shoots.json").write_text(json.dumps({"decided_by": "test", "shoots": [
        {"id": f"s{i}", "suggested": name, "groups": [g["id"]], "photos": g["count"], "recap": "Test frames.", "why": "test"}
        for i, (g, name) in enumerate(zip(groups, ("Red family", "Blue family")), 1)]}), encoding="utf-8")
    code, out = run(*args, env=env)
    check("(the backup asks for the first-look picks)", code == 7 and len(groups) == 2, out[-400:])
    code, out = run("peek_sheets.py", "pick", st, "s1=1,2,3", "s2=1,2,3", "--by", "photographer", env=env)
    code, out = run(*args, env=env)
    st = drive / ".studio" / "2026-11-11 two shoots"
    check("(and is put away)", code == 0 and (st / "settled.json").is_file(), out[-500:])
    if not (st / "settled.json").is_file():
        return

    def seen():
        """Which way round each shoot's pictures are, in every place that shows one."""
        got, text = py(f"""
import first_look, report_page, name_shoots, client_note
st = Path({str(st)!r})
shoots = json.loads((st / "shoots.json").read_text(encoding="utf-8"))["shoots"]
groups = {{g["id"]: g for g in json.loads((st / "groups.json").read_text(encoding="utf-8"))["groups"]}}
out({{"report": {{k: [str(st / "sneak-peeks" / v) for v in vs] for k, vs in first_look.peeks_by_shoot(st).items()}},
     "namer": {{s["id"]: [str(p) for p in name_shoots.shoot_pics(st, s, groups)] for s in shoots}},
     "note": {{s["id"]: [p["preview"] for p in client_note.facts(str(st), s["id"])["sneak_peeks"]] for s in shoots}},
     "falls": report_page.fall_pictures(st)}})
""", env=env)
        if not got:
            return {}, [], text
        def way(p):
            size = jpeg_size(p) if Path(p).is_file() else None
            return "none" if not size else "wide" if size[0] > size[1] else "tall"
        return {where: {sid: [way(p) for p in ps] for sid, ps in got[where].items()} for where in ("report", "namer", "note")}, got["falls"], text

    own = {"s1": ["wide"] * 3, "s2": ["tall"] * 3}
    got, falls, text = seen()
    check("the report, Name your shoots and the client note each show both shoots their OWN pictures, though the photo names are the same",
          got == {"report": own, "namer": own, "note": own}, (str(got) + text)[-900:])
    page = (st / "report.html").read_text(encoding="utf-8")
    addresses = sorted({a.split("'")[0] for a in page.split("src='")[1:] if a.startswith("sneak-peeks/")})
    check("the report's own page points at each shoot's pictures by their place in the records",
          len([a for a in addresses if a.startswith("sneak-peeks/s1/")]) == 3 and len([a for a in addresses if a.startswith("sneak-peeks/s2/")]) == 3, str(addresses))
    going = subprocess.Popen([sys.executable, str(SCRIPTS / "serve_report.py"), str(st), "--port", "18765"], env=base_env(env),
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, encoding="utf-8")
    try:
        line = going.stdout.readline()
        port = int(line.split("127.0.0.1:")[1].split("/")[0]) if "127.0.0.1:" in line else 0
        answers = [http(port, "/" + a) for a in addresses + [f for f in falls if f.startswith("sneak-peeks/")]] if port else []
        check("and the report's page server hands every one of them over, one folder deeper too",
              len(answers) >= 6 and all(c == 200 and body[:2] == b"\xff\xd8" for c, body in answers), str([c for c, _ in answers]) + line)
    finally:
        going.terminate()           # the one this test started
        going.wait(20)

    # Red family's photos take new file names; then Blue family's picks are chosen again
    code, out = run("rename_shoot.py", st, "--shoot", "s1", "--files", "Garcia", env=env)
    got, _f, text = seen()
    check("after File names Rename each shoot still shows its own", code == 0 and got.get("report") == own and got.get("note") == own, out[-300:] + str(got) + text[-300:])
    code, out = run("peek_sheets.py", "pick", st, "s2=4,1,2", "--by", "photographer", env=env)
    code2, out2 = run("sneak_peeks.py", "--night", st, env=env)
    got, _f, text = seen()
    check("Blue family picked again: its pictures are its own, never one left behind under the camera's name by the other shoot",
          code == code2 == 0 and got.get("report") == own, out + out2 + str(got))
    code, out = run("rename_shoot.py", st, "--shoot", "s2", "--name", "Lopez", env=env)
    code2, out2 = run("peek_sheets.py", "pick", st, "s2=5,6,1", "s1=5,6,1", "--by", "photographer", env=env)
    run("sneak_peeks.py", "--night", st, env=env)
    folder = {s["id"]: s["folder"] for s in read(st / "shoots.json")["shoots"]}
    picks = read(st / "sneak-peeks.json")["picks"]
    got, _f, text = seen()
    check("picked from pages drawn before both shoots were renamed: every pick is a photo of the shoot it is for",
          code == code2 == 0 and len(picks) == 6 and all(p["file"].startswith(folder[p["shoot"]] + "/") and (drive / p["file"]).is_file() for p in picks)
          and got.get("report") == own, out2[-300:] + str(picks) + str(folder))
    code, out = run("join_shoots.py", st, "--shoots", "s1", "s2", "--name", "Both", env=env)
    got, _f, text = seen()
    check("then put in one folder: all six pictures are still found, three of each shoot's",
          code == 0 and sorted((got.get("report") or {}).get("s1", [])) == ["tall"] * 3 + ["wide"] * 3, out[-500:] + str(got))
    check("the card is exactly as it was", {p.name + p.parent.name: sha(p) for p in card.rglob("*.JPG")} == before)

    # T19: the list of the numbered pages can't be read
    was = (st / "peek-sheets.json").read_bytes()
    (st / "peek-sheets.json").write_bytes(was[: len(was) // 2])
    picks = (st / "sneak-peeks.json").read_bytes()
    said = [run("peek_sheets.py", *a, env=env) for a in (("pick", st, "s1=1", "--by", "photographer"), ("closer", st, "s1=1"), ("auto", st), ("faces", st, "s1=1"))]
    check("a damaged list of the numbered pages is said in one plain line, never a program error, and the picks are left alone",
          all(c == 1 and "Traceback" not in o and "Make the pages again" in o for c, o in said) and (st / "sneak-peeks.json").read_bytes() == picks, str(said)[-600:])


def conn_part_way(work):
    """Clips are never turned (or put back) while a real rename, join, sort or settle of their backup is half done."""
    def ready(tag, settled=True):
        b = Backup(work, tag)
        b.decide()
        turns = (b.st / "clip-sheets.json").read_bytes()
        for p in b.st.glob("clip-rotations*.json"):
            p.unlink()
        (b.st / "clip-sheets.json").write_text("{}", encoding="utf-8")      # nobody could tell while the backup ran
        if settled:
            code, out = b.night()
            b.st = b.drive / ".studio" / b.session.name
            if code:
                check("(the backup is put away)", False, out[-500:])
        (b.st / "clip-sheets.json").write_bytes(turns)
        for p in b.st.glob("clip-rotations*.json"):
            p.unlink()
        return b

    def held_off(b, what, clips_now):
        was = {p: sha(p) for p in clips_now()}
        code, out = b.rotate()
        log = b.log() if (b.st / "clip-rotations.json").is_file() else {}
        check(f"while {what} is half done the turn steps aside: one plain line, exit 0, not a byte changed, and the step is not called done",
              code == 0 and "part way through" in out and {p: sha(p) for p in clips_now()} == was and log.get("status") != "done", out[-400:] + str(log)[:200])
        code, out = b.rotate("--undo")
        check("... and an --undo says so too and changes nothing (exit 1)", code == 1 and "part way through" in out and {p: sha(p) for p in clips_now()} == was, out[-300:])

    def then_turns(b, what):
        code, out = b.rotate()
        check(f"once {what} is finished the same command turns every clip, each proved", code == 0 and all(b.is_turned(i) for i in range(3)) and b.card_untouched(), out[-500:])

    b = ready("pr")
    code, out = run("rename_shoot.py", b.st, "--shoot", "s1", "--files", "Green", env=dict(b.env, STUDIO_RENAME_CUT_FOR_TESTS=f"after-first-move|{work / 'cut-pr'}"))
    check("(a real rename is cut off after its first file)", code == 9 and len(list(b.drive.rglob("Green_*.MP4"))) == 1, f"{code} {out[-300:]}")
    held_off(b, "a rename", lambda: sorted(b.drive.rglob("*.MP4")))
    code, out = run("rename_shoot.py", b.st, "--shoot", "s1", "--files", "Green", env=b.env)
    check("the rename then finishes, and never says the photographer saved a clip again", code == 0 and "saved again" not in out
          and len(list(b.drive.rglob("Green_*.MP4"))) == 3, out[-500:])
    then_turns(b, "the rename")

    b = ready("ps", settled=False)
    run("sort.py", b.session, env=b.env)
    run("first_look.py", b.session, env=b.env)
    run("report_page.py", b.session, env=b.env)
    _got, text = py(f"""
import settle, this_computer
real, n = this_computer.rename, [0]
def once(*a, **k):
    n[0] += 1
    if n[0] > 1: os._exit(9)
    return real(*a, **k)
this_computer.rename = once
sys.argv = ["settle.py", {str(b.session)!r}]
settle.main()
""", env=b.env)
    check("(a real settle is cut off after the shoot's folder went up)", (b.st / "settle-log.json").is_file() and not (b.st / "settled.json").exists()
          and not list(b.session.rglob("*.MP4")), text[-300:])
    held_off(b, "putting the shoots in their place", lambda: sorted(b.drive.rglob("*.MP4")))
    code, out = b.night()
    b.st = b.drive / ".studio" / b.session.name
    check("the backup, run again, finishes and is put away", code == 0 and (b.st / "settled.json").is_file(), out[-500:])
    if this_computer_is_a_mac():
        check("... and its report still says the clips are on their side, so they are not forgotten",
              "3 video clips filmed with the camera on its side were not turned upright in this backup" in (b.st / "report.html").read_text(encoding="utf-8"))
    then_turns(b, "that")

    b = ready("pt", settled=False)
    code, out = run("sort.py", b.session, env=b.env)
    log = read(b.st / "sort-log.json")
    log.pop("finished", None)
    (b.st / "sort-log.json").write_text(json.dumps(log, indent=1), encoding="utf-8")     # as a stop before its last save leaves it
    held_off(b, "the sort", lambda: sorted(b.session.rglob("*.MP4")))
    code, out = run("sort.py", b.session, env=b.env)
    check("the sort then finishes", code == 0 and bool(read(b.st / "sort-log.json").get("finished")), out[-400:])
    then_turns(b, "the sort")


def conn_join(work):
    """A join of two shoots of clips, cut off by its own test switch, with clips still to turn."""
    b = Backup(work, "pj")
    groups = read(b.st / "groups.json")
    files = [f for g in groups["groups"] for f in g["files"]]
    one = dict(groups["groups"][0])
    groups["groups"] = [dict(one, id="g01", files=files[:2], count=2), dict(one, id="g02", files=files[2:], count=1)]
    (b.st / "groups.json").write_text(json.dumps(groups), encoding="utf-8")
    (b.st / "shoots.json").write_text(json.dumps({"decided_by": "test", "shoots": [
        {"id": "s1", "suggested": "Chair", "groups": ["g01"], "photos": 2, "recap": "x", "why": "x"},
        {"id": "s2", "suggested": "Table", "groups": ["g02"], "photos": 1, "recap": "x", "why": "x"}]}), encoding="utf-8")
    code, out = b.night()
    b.st = b.drive / ".studio" / b.session.name
    check("(two shoots of clips are put away, and turned)", code == 0 and b.rotate()[0] == 0 and all(b.is_turned(i) for i in range(3)), out[-400:])
    code, out = run("join_shoots.py", b.st, "--shoots", "s1", "s2", "--name", "Set", env=dict(b.env, STUDIO_JOIN_CUT_FOR_TESTS="moves:1"))
    was = {p: sha(p) for p in b.drive.rglob("*.MP4")}
    code2, out2 = b.rotate("--undo")
    check("while a join is half done an --undo changes nothing and says why, and no clip is called gone",
          code != 0 and code2 == 1 and "part way through" in out2 and "no longer in" not in out2 and {p: sha(p) for p in b.drive.rglob("*.MP4")} == was, out[-200:] + out2[-300:])
    code, out = run("join_shoots.py", b.st, "--finish", env=b.env)
    check("the join finishes over turned clips: every clip is proved, none is said to be another file", code == 0 and "STILL NEEDS" not in out and "PROBLEM" not in out
          and all(b.is_turned(i) for i in range(3)), out[-500:])
    code, out = b.rotate("--undo")
    check("and the clips can then be put back as the card has them, in their new folder", code == 0 and all(b.is_cards(i) for i in range(3)), out[-400:])


def conn_turned(work):
    """What the backup's other parts say about a backup whose clips were turned."""
    b = Backup(work, "ct")
    b.decide()
    code, out = b.night()
    b.st = b.drive / ".studio" / b.session.name
    b.rotate()
    check("(put away, its clips turned)", code == 0 and all(b.is_turned(i) for i in range(3)), out[-300:])
    for ledger in (True, False):
        if not ledger:
            for p in b.home.glob("cards*.json"):
                p.unlink()              # T21: the list of cards is lost; the card is known by the backup on the drive
        code, out = b.night()
        check("the same card put in again is already safe, nothing copied" + ("" if ledger else ", with the list of cards lost too"),
              code == 0 and "This card is already safe" in out and len(list(b.drive.rglob("*.MP4"))) == 3, out[-500:])
    got, text = py(f"""
import backup, second_copy
out([second_copy.changed_in_place(Path({str(b.drive)!r}), Path({str(b.st)!r}), Path({str(b.card)!r})), second_copy.not_in_place(Path({str(b.drive)!r}), Path({str(b.st)!r})),
     second_copy.join_in_hand(Path({str(b.st)!r}))])
""", env=b.env)
    check("asked about the photo drive: none missing, none damaged, none saved again", got == [{"saved_again": 0, "damaged": 0}, [0, 3], False], text[-400:])
    second = work / "SECOND-ct"
    second.mkdir()
    Path(b.env["STUDIO_DRIVES_FOR_TESTS"]).write_text(json.dumps([
        {"path": str(p), "name": p.name, "free": 10 ** 12, "size": 2 * 10 ** 12, "id": "ID-" + p.name} for p in (b.drive, second)]), encoding="utf-8")
    code, out = run("second_copy.py", b.st, "--to", second, env=b.env)
    check("a second copy holds the upright clips, byte for byte what is on the photo drive",
          code == 0 and sorted(sha(p) for p in second.rglob("*.MP4")) == sorted(sha(p) for p in b.drive.rglob("*.MP4")), out[-400:])
    code, out = run("rename_shoot.py", b.st, "--shoot", "s1", "--name", "Garden", env=b.env)
    check("a rename after a turn proves every clip, here and on the second copy", code == 0 and "3 of 3 checked" in out and "PROBLEM" not in out
          and all(b.is_turned(i) for i in range(3)) and {p.parent.name for p in second.rglob("*.MP4")} == {b.path(0).parent.name}, out[-500:])
    page = run("report_page.py", b.st, env=b.env)
    check("the report counts the turned clips", page[0] == 0 and "have been turned upright" in (b.st / "report.html").read_text(encoding="utf-8"), page[1][-300:])

    # the real lock, both ways round: a rename that starts while a turn is reading waits its turn, and both finish
    b.rotate("--undo")
    slow = subprocess.Popen([sys.executable, "-c", PRELUDE + f"""
import clips, time
real = clips._hash_two
def slowly(*a, **k):
    Path({str(work / 'reading')!r}).write_text("x")
    time.sleep(0.7)
    return real(*a, **k)
clips._hash_two = slowly
sys.exit(clips.apply_rotations({str(b.st)!r}))
"""], env=base_env(b.env), stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    until = time.time() + 60
    while not (work / "reading").exists() and slow.poll() is None and time.time() < until:
        time.sleep(0.02)
    during = slow.poll() is None
    code, out = run("rename_shoot.py", b.st, "--shoot", "s1", "--name", "Chair again", env=dict(b.env, STUDIO_RENAME_WAIT_FOR_TESTS="60"))
    text = slow.communicate(timeout=60)[0].decode("utf-8", "replace")
    check("a real rename started while clips are being turned waits for the turn, and every clip is turned, renamed and on record",
          during and slow.returncode == 0 and code == 0 and all(b.is_turned(i) for i in range(3)) and "Chair again" in str(b.path(0)) and "PROBLEM" not in out + text, out[-300:] + text[-300:])
    check("the card is exactly as it was", b.card_untouched())


def conn(work):
    print("\nJoined: the other areas' real code")
    conn_pictures(work)
    conn_part_way(work)
    conn_join(work)
    conn_turned(work)


# ---------------------------------------------------------------- the halves of other lanes' entries

def lock(path, on=True):
    if WINDOWS:
        os.chmod(path, 0o444 if on else 0o666)
    else:
        os.chflags(path, 0x2 if on else 0)          # pc-ok: the Mac's own "Locked" mark


def is_locked(path):
    st = os.lstat(path)
    return not os.access(path, os.W_OK) if WINDOWS else bool(getattr(st, "st_flags", 0) & 0x2)


def t2(work):
    print("\nT2: a clip protected in the camera left a locked copy")
    if not WINDOWS and not hasattr(os, "chflags"):
        return skip("t2", "this computer has no lock mark")
    b = Backup(work, "t2")
    if not b.ok:
        return check("the pretend backup reached its look", False, b.out[-800:])
    p = b.path(0)
    try:
        lock(p)
        lock(b.card / b.files[0])                   # as the camera left it: the card's own file stays locked
        code, out = b.rotate("--dry-run")
        check("a dry run takes no lock mark off", code == 0 and is_locked(p), out[-300:])
        code, out = b.rotate()
        check("a locked clip is unlocked, turned like the others and checked, and no program error is printed",
              code == 0 and all(b.is_turned(i) for i in range(3)) and not is_locked(p) and "Errno" not in out, out[-500:])
        check("the card is untouched, its own file still locked", b.card_untouched() and is_locked(b.card / b.files[0]))
        lock(p)
        code, out = b.rotate("--undo")
        check("--undo puts a locked clip back too", code == 0 and all(b.is_cards(i) for i in range(3)), out[-500:])

        # not the backup's clip any more: proved first, so its lock mark is not even looked at
        c = Backup(work, "t2-other")
        q = c.path(1)
        data = other_bytes(q.stat().st_size, 5)
        good = q.read_bytes()
        q.write_bytes(good[:-600] + data[-600:])
        lock(q)
        was = sha(q)
        code, out = c.rotate()
        check("a locked file that is not the backup's own clip keeps its lock mark and every byte", code == 1 and is_locked(q) and sha(q) == was, out[-500:])
        lock(q, False)

        # the drive still refuses (the lock mark can't be taken off)
        d = Backup(work, "t2-no")
        z = d.path(2)
        lock(z)
        refuse = "import clips, this_computer\nthis_computer.clear_lock_mark = lambda p: False\n"
        got, text = py(refuse + f"out(clips.apply_rotations({str(d.st)!r}))", env=d.env)
        check("when the drive still refuses, it is said in plain words, the clip is as the camera wrote it, and the backup is not held up",
              got == 0 and "would not let it be changed" in text and "Errno" not in text and "Traceback" not in text and d.is_cards(2)
              and d.is_turned(0) and d.entry(2)["status"] == "left" and d.facts().get("done") is True, text[-600:])
        code, out = d.rotate()
        check("asked again once it can be changed, that clip is turned", code == 0 and d.is_turned(2), out[-500:])
        lock(z)
        got, text = py(refuse + f"out(clips.apply_rotations({str(d.st)!r}, undo=True))", env=d.env)
        check("an undo the drive refuses says so, and the records still say that clip is turned",
              got == 1 and "still turned upright" in text and "Errno" not in text and d.is_turned(2) and d.is_cards(0), text[-600:])
    finally:
        for x in work.rglob("*.MP4"):               # so the scratch folder can be cleared
            lock(x, False)


def peek_session(work, name, shoots):
    """A backup's records made by hand: {"s1": [(file, seconds, bytes)]}."""
    root = work / name
    st = root / "_studio"
    st.mkdir(parents=True)
    env = {"STUDIO_HOME": work / f"home-{name}", "STUDIO_DRIVES_FOR_TESTS": work / f"no-drives-{name}.json", "PEEK_FACES_PRETEND": work / f"faces-{name}.json"}
    env["STUDIO_HOME"].mkdir()
    env["STUDIO_DRIVES_FOR_TESTS"].write_text("[]", encoding="utf-8")
    env["PEEK_FACES_PRETEND"].write_text("{}", encoding="utf-8")
    (st / "manifest.json").write_text("{}", encoding="utf-8")
    photos, groups, decided = [], [], []
    for sid, rows in shoots.items():
        for rel, secs, data in rows:
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            (root / rel).write_bytes(data)
            photos.append({"file": rel, "taken": (datetime(2026, 6, 6, 10) + timedelta(seconds=secs)).isoformat()})
        groups.append({"id": "g-" + sid, "files": [r[0] for r in rows]})
        decided.append({"id": sid, "name": sid, "groups": ["g-" + sid]})
    for fn, obj in (("index", {"photos": photos}), ("groups", {"groups": groups}), ("shoots", {"shoots": decided})):
        (st / f"{fn}.json").write_text(json.dumps(obj), encoding="utf-8")
    return root, st, env


def t19(work):
    print("\nT19: the first-look records are saved whole")
    red = jpeg(60, 40, (220, 30, 30))
    root, st, env = peek_session(work, "t19", {s: [(f"{s}/IMG_00{s[1]}{i}.JPG", 60 * i, red) for i in range(3)] for s in ("s1", "s2")})
    code, out = run("peek_sheets.py", "make", st, env=env)
    pj, sheets = st / "sneak-peeks.json", st / "peek-sheets.json"
    if code != 0 or not sheets.is_file():
        return skip("t19", "no small pictures can be made here: " + out[-200:])
    code, out = run("peek_sheets.py", "pick", st, "s1=2,1", "s2=1", "--by", "photographer", env=env)
    same = lambda p: p.read_text(encoding="utf-8") == json.dumps(read(p), indent=1, ensure_ascii=False)  # noqa: E731
    check("the pages' list and the picks have the bytes they always had, and nothing extra is left beside them",
          code == 0 and same(sheets) and same(pj) and read(pj)["picked_by"] == "photographer"
          and not [p.name for p in st.iterdir() if ".tmp" in p.name or "damaged" in p.name or ".prev" in p.name], out[-300:])

    good = pj.read_bytes()
    pj.write_bytes(good[:len(good) // 2])
    cut = pj.read_bytes()
    code, out = run("peek_sheets.py", "auto", st, env=env)
    check("picks that can't be read are never taken for no picks: the script's own choice stops and saves nothing over them",
          code == 1 and pj.read_bytes() == cut and "STOP" in out and "Traceback" not in out, out[-300:])
    code, out = run("peek_sheets.py", "pick", st, "s1=3", "--by", "photographer", env=env)
    check("a pick for one shoot stops too, in plain words, naming the other shoot", code == 1 and pj.read_bytes() == cut and "s2" in out and "Traceback" not in out, out[-300:])
    code, out = run("sneak_peeks.py", "--night", st, env=env)
    check("making their pictures says so in plain words", code == 1 and "STOP" in out and "Traceback" not in out, out[-300:])
    code, out = run("peek_sheets.py", "pick", st, "s1=3", "s2=2", "--by", "photographer", env=env)
    kept = list(st.glob("sneak-peeks.damaged-*.json"))
    check("a pick for every shoot starts the list again, and what was in the damaged file is kept",
          code == 0 and [p["n"] for p in read(pj)["picks"]] == [3, 2] and len(kept) == 1 and kept[0].read_bytes() == cut, out[-300:])

    got, text = py(f"""
import errno, this_computer, record_file, peek_sheets, sneak_peeks
st = Path({str(st)!r})
sneak_peeks.write_log(st, {{"at": "1", "marked": ["\u00e9.xmp"]}})
sneak_peeks.write_log(st, {{"at": "2", "marked": []}})
log = st / "picks-log.json"
same = log.read_text(encoding="utf-8") == json.dumps([{{"at": "1", "marked": ["\u00e9.xmp"]}}, {{"at": "2", "marked": []}}], indent=1, ensure_ascii=False)
before = [(st / n).read_bytes() for n in ("picks-log.json", "sneak-peeks.json")]
def full(*a, **k): raise OSError(errno.ENOSPC, "No space left")
this_computer.replace = full
said = []
for f in (lambda: sneak_peeks.write_log(st, {{"at": "3"}}), lambda: peek_sheets.save_json(st / "sneak-peeks.json", {{"picks": []}})):
    try: f(); said.append("saved")
    except OSError: said.append("refused")
out([same, said, before == [(st / n).read_bytes() for n in ("picks-log.json", "sneak-peeks.json")], [p.name for p in st.iterdir() if ".tmp" in p.name]])
""", env=env)
    check("the marks' log has its bytes too, and a save the drive refuses leaves the old records whole and no scratch file",
          got == [True, ["refused", "refused"], True, []], text[-500:])
    log = st / "picks-log.json"
    log.write_bytes(b'[{"at": "1"')
    got, text = py(f"import sneak_peeks\nsneak_peeks.write_log(Path({str(st)!r}), {{'at': '4'}})\nout(1)", env=env)
    kept = list(st.glob("picks-log.damaged-*.json"))
    check("a marks' log that can't be read is kept beside the new one", got == 1 and len(kept) == 1 and kept[0].read_bytes() == b'[{"at": "1"', text[-300:])


def t3(work):
    print("\nT3: the newly listed raw kinds")
    red, junk = jpeg(60, 40, (220, 30, 30)), b"not a picture this computer can open" * 20
    got, text = py("import peek_sheets, clips, this_computer\nout([sorted(peek_sheets.PHOTO), sorted(this_computer.MORE_RAW), sorted(clips.VIDEO)])", env={"STUDIO_HOME": work})
    old = {".cr2", ".cr3", ".arw", ".nef", ".dng", ".raf", ".orf", ".rw2", ".jpg", ".jpeg", ".heic", ".tif", ".tiff"}
    check("the first look's photo kinds are the old ones and the one shared tuple, nothing else; no video kind is added",
          got and set(got[0]) == old | set(got[1]) and not set(got[1]) & set(got[2]), text[-300:])
    kinds = (got or [[], [".3fr", ".iiq"]])[1]
    root, st, env = peek_session(work, "t3", {
        "s1": [("s1/A_0001.JPG", 0, red), ("s1/A_0002.JPG", 60, red)] + [(f"s1/B_{i:04d}{k.upper()}", 120 + 60 * i, junk) for i, k in enumerate(kinds)],
        "s2": [("s2/C_0001.3FR", 0, junk), ("s2/C_0001.JPG", 0, red), ("s2/C_0002.3FR", 60, junk), ("s2/C_0002.JPG", 60, red)],
        "s3": [("s3/D_0001.3FR", 0, junk)]})
    code, out = run("peek_sheets.py", "make", st, env=env)
    if not (st / "peek-sheets.json").is_file():
        return skip("t3's pages", "no small pictures can be made here: " + out[-200:])
    sh = read(st / "peek-sheets.json")["shoots"]
    check("a raw file of each new kind counts as a photo of its shoot; one that can't be shown is left off the pages, with no error",
          code == 0 and "Traceback" not in out and sh["s1"]["photos"] == 2 + len(kinds) and [m["file"] for m in sh["s1"]["list"]] == ["s1/A_0001.JPG", "s1/A_0002.JPG"], out[-500:])
    check("a raw-and-JPEG pair of a new kind is still shown by its JPEG", [m["file"] for m in sh["s2"]["list"]] == ["s2/C_0001.JPG", "s2/C_0002.JPG"], str(sh["s2"])[-400:])
    check("a shoot of nothing but those has no moments and no page", sh["s3"]["photos"] == 1 and sh["s3"]["moments"] == 0 and sh["s3"]["pages"] == [], str(sh["s3"]))
    code, out = run("peek_sheets.py", "auto", st, env=env)
    check("and the choice by script goes on without them", code == 0 and {p["shoot"] for p in read(st / "sneak-peeks.json")["picks"]} == {"s1", "s2"}, out[-400:])


# ---------------------------------------------------------------- what the reviewers found (Dec 23)

KILL = """
import clips, os
c = [0]
def tick(what):
    c[0] += 1
    if c[0] == %d:
        print("CUT", what, flush=True)
        os._exit(77)
def wrap(name):
    f = getattr(clips, name)
    def g(*a, **k):
        tick("before " + name)
        got = f(*a, **k)
        tick("after " + name)
        return got
    setattr(clips, name, g)
wrap("_save_json"); wrap("_write_window")
out({"code": clips.apply_rotations(%r, undo=True, only=%r)})
"""


def review(work):
    print("\nThe review: what two reviewers found")
    b = Backup(work, "v")
    if not b.ok:
        return check("the pretend backup reached its look", False, b.out[-800:])
    first = work / "v-first"
    shutil.copytree(b.session, first)
    turned = work / "v-turned"

    def back_to(kept):
        shutil.rmtree(b.session)
        shutil.copytree(kept, b.session)

    def agree(i):
        """The clip, the list of files and the index all say the same fingerprint."""
        ix = next(q for q in read(b.st / "index.json")["photos"] if (q.get("original") or q["file"]) == b.files[i])
        return b.manifest(i)["sha256"] == ix.get("sha256", b.manifest(i)["sha256"]) == sha(b.path(i))

    def set_note(i, data):
        e, raw = b.entry(i), bytearray(b.path(i).read_bytes())
        raw[e["at"]:e["at"] + 36] = data
        b.path(i).write_bytes(bytes(raw))

    b.rotate()
    shutil.copytree(b.session, turned)
    back_to(first)

    # ---- a lost log over clips nothing was ever done to: nothing to protect, so they are judged as on a first run
    (b.st / "clip-rotations.json").write_text("", encoding="utf-8")
    (b.st / "clip-rotations.prev.json").unlink(missing_ok=True)
    code, out = b.rotate()
    check("an emptied log on a backup where no clip was ever turned: the sideways clips are turned, never left on their side for good",
          code == 0 and all(b.is_turned(i) for i in range(3)) and b.log()["status"] == "done", out[-600:])

    # ---- an undo cut off at every save and every write, then a plain run
    for only in (None, "MVI_8002.MP4"):
        bad, n = [], 0
        while n < 80:
            n += 1
            back_to(turned)
            got, text = py(KILL % (n, str(b.st), only), env=b.env)
            if got is not None:
                break
            code, out = b.rotate()
            if code or not all(agree(i) for i in range(3)) or b.log()["status"] != "done" or not all(b.is_cards(i) or b.is_turned(i) for i in range(3)):
                bad.append((n, text.strip()[-60:], code, [agree(i) for i in range(3)], b.log()["status"]))
        check(f"an undo{' of one clip' if only else ''} cut off at any of its {n - 1} saves and writes, then a plain run: every clip and both lists agree",
              n > 8 and not bad, str(bad[:4]))
    # as version 25 left it: the clip put back, the log still "checked", the lists still the turned fingerprint
    back_to(turned)
    log = b.log()
    set_note(0, bytes.fromhex(b.entry(0)["was"]))
    (b.st / "clip-rotations.json").write_text(json.dumps(dict(log, status="undoing")), encoding="utf-8")
    code, out = b.rotate()
    check("the same left behind by the version before this one is found and finished too", code == 0 and all(agree(i) for i in range(3))
          and b.is_turned(0) and b.log()["status"] == "done", out[-500:])

    # ---- the 36 bytes half written
    for kind in ("half", "noughts"):
        for flags in ((), ("--undo",)):
            back_to(first)
            b.planned()
            e = b.entry(0)
            set_note(0, bytes.fromhex(e["now"])[:20] + bytes.fromhex(e["was"])[20:] if kind == "half" else bytes(36))
            log = b.log()
            log["turns"][0]["status"] = "written"
            (b.st / "clip-rotations.json").write_text(json.dumps(log), encoding="utf-8")
            code, out = b.rotate(*flags)
            check(f"a clip whose 36 bytes were cut off half way ({kind}) is {'put back' if flags else 'finished'}, since the rest is proved",
                  code == 0 and (b.is_cards(0) if flags else b.is_turned(0)) and "PROBLEM" not in out, out[-500:])
    back_to(turned)
    set_note(0, bytes(36))
    was = sha(b.path(0))
    code, out = b.rotate("--undo")
    check("a finished clip whose note something else changed since is not written into, and the words say that is what differs",
          code == 0 and sha(b.path(0)) == was and "orientation note was changed by something else" in out and b.is_cards(1), out[-500:])

    # ---- a rename at work over a log that already has clips turned
    back_to(first)
    b.planned()
    raw = bytearray(b.path(0).read_bytes()); raw[-1] ^= 1
    b.path(0).write_bytes(bytes(raw))
    b.rotate()
    with holding(b.home):
        code, out = b.rotate()
    f = b.facts()
    check("with two clips turned and one not, a run that steps aside never says all three are as the camera wrote them",
          code == 0 and f.get("turned") == 2 and "as the camera wrote" not in f.get("words", "") + out and f.get("done") is False, out + str(f))

    # ---- one clip put back while others still wait to be turned
    back_to(turned)
    log = b.log()
    planned_first = work / "v-plan"
    shutil.copytree(first, planned_first)
    back_to(planned_first)
    b.planned()
    waiting = {t["original"]: t for t in b.log()["turns"]}
    back_to(turned)
    set_note(2, bytes.fromhex(b.entry(2)["was"]))
    m, ix = read(b.st / "manifest.json"), read(b.st / "index.json")
    for rec in [m["files"][b.files[2]]] + [q for q in ix["photos"] if (q.get("original") or q["file"]) == b.files[2]]:
        rec["sha256"] = b.before[b.files[2]]
        rec.pop("card_sha256", None), rec.pop("turned", None)
    (b.st / "manifest.json").write_text(json.dumps(m), encoding="utf-8")
    (b.st / "index.json").write_text(json.dumps(ix), encoding="utf-8")
    log.update(status="turning", turns=[waiting[t["original"]] if t["original"] == b.files[2] else t for t in log["turns"]])
    (b.st / "clip-rotations.json").write_text(json.dumps(log), encoding="utf-8")
    code, out = b.rotate("--undo", "--only", "MVI_8001.MP4")
    check("putting one clip back in a turning that was cut off does not call the step finished while another still waits",
          code == 0 and b.is_cards(0) and b.facts().get("done") is False, out[-400:] + str(b.log()["status"]))
    code, out = b.rotate()
    check("and the next run turns the one that waited, never the one they asked back", code == 0 and b.is_turned(2) and b.is_cards(0) and b.facts().get("done") is True, out[-400:])

    # ---- a "problem" the version before left on a clip it later turned
    back_to(turned)
    log = b.log()
    log["turns"][0]["problem"] = "[Errno 1] Operation not permitted"
    (b.st / "clip-rotations.json").write_text(json.dumps(log), encoding="utf-8")
    code, out = b.rotate("--undo", "--only", "MVI_8002.MP4")
    check("an old note of trouble on a clip since turned and checked does not keep the step unfinished", code == 0 and b.log()["status"] == "done", str(b.log()["status"]))

    # ---- a clip they have deleted since
    back_to(turned)
    b.path(0).unlink()
    code, out = b.rotate("--undo")
    check("--undo with one clip gone from the folder says so in plain words and puts the others back (exit 0)",
          code == 0 and "no longer in the backup's folder" in out and "Errno" not in out and b.is_cards(1) and b.is_cards(2), out[-500:])

    # ---- the drive refuses, on a clip an undo had already put back
    back_to(turned)
    set_note(0, bytes.fromhex(b.entry(0)["was"]))
    (b.st / "clip-rotations.json").write_text("{", encoding="utf-8")
    (b.st / "clip-rotations.prev.json").unlink(missing_ok=True)
    got, text = py(f"""
import clips, errno
real = clips._write_window
def no(path, *a, **k):
    raise PermissionError(errno.EACCES, "no")
clips._write_window = no
out(clips.apply_rotations({str(b.st)!r}))
""", env=b.env)
    check("a clip that holds the card's bytes and can't be written is left, and both lists are made to say what it really is",
          got == 0 and b.is_cards(0) and agree(0) and not b.manifest(0).get("turned") and b.log()["status"] == "done", text[-500:])

    # ---- a full drive, from any save on
    bad = []
    for n in range(1, 13):
        back_to(first)
        got, text = py(f"""
import clips, errno, record_file
c, real = [0], record_file.write_whole
def full(p, *a, **k):
    c[0] += 1
    if c[0] >= {n}: raise OSError(errno.ENOSPC, "No space left on device")
    return real(p, *a, **k)
record_file.write_whole = full
out(clips.apply_rotations({str(b.st)!r}))
""", env=b.env)
        plain = got == 1 and "STOP: The drive would not take" in text and "Traceback" not in text
        code, out = b.rotate()
        if not plain or code or not all(b.is_turned(i) for i in range(3)):
            bad.append((n, got, text[-200:], code))
    check("a drive that fills up at any point: a plain line, never a program error, and the next run finishes", not bad, str(bad[:3]))

    # ---- the slow look is taken before the lock, and only once
    back_to(first)
    got, text = py(f"""
import clips, join_shoots, this_computer
Path(join_shoots.LOCK).parent.mkdir(parents=True, exist_ok=True)
seen, real = [], clips._turn_of
def look(*a):
    with open(join_shoots.LOCK, "ab") as f:
        free = this_computer.try_lock(f)
        if free: this_computer.unlock(f)
    seen.append(bool(free))
    return real(*a)
clips._turn_of = look
code = clips.apply_rotations({str(b.st)!r})
out([code, seen])
""", env=b.env)
    check("which way up each clip is gets looked at once, while the rename lock is free for others", got == [0, [True] * 3], text[-400:])

    # ---- the report of a finished backup stops saying the clips are owed once they are turned
    s = Backup(work, "w")
    s.decide()
    for p in s.st.glob("clip-rotations*.json"):
        p.unlink()
    # the lock is held only until the turning step has stepped aside: putting the shoots in their place waits for it
    # too now (T25), and the rename is over by then
    with holding(s.home) as held:
        going = subprocess.Popen([sys.executable, str(SCRIPTS / "night.py"), "--source", str(s.card), "--name", "turn card", "--date", "2026-11-11"],
                                 env=base_env(dict(s.env, STUDIO_RENAME_WAIT_FOR_TESTS="3")), stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        until = time.time() + 120
        while held and this_computer_is_a_mac() and going.poll() is None and time.time() < until and not (s.st / "clip-rotations.json").exists():
            time.sleep(0.05)
    out = going.communicate(timeout=600)[0].decode("utf-8", "replace")
    code = going.returncode
    s.st = s.drive / ".studio" / s.session.name
    page = s.st / "report.html"
    said = page.is_file() and "were not turned upright in this backup" in page.read_text(encoding="utf-8")
    if this_computer_is_a_mac():
        check("a backup made while a rename was at work finishes, and its report says the clips are still on their side", code == 0 and said, out[-500:])
        code, out = s.rotate()
        text = page.read_text(encoding="utf-8")
        check("turned later, the report is written again and says they are upright",
              code == 0 and all(s.is_turned(i) for i in range(3)) and "were not turned upright" not in text and "have been turned upright" in text, out[-400:])

    # ---- a folder of the backup that is a link
    if WINDOWS:
        return skip("a clip in a linked folder is never written through", "making a link needs a special right on a PC")
    for name, to_card in (("a folder kept elsewhere", False), ("the memory card itself", True)):
        back_to(first)
        b.planned()
        real = b.session / "DCIM"
        away = b.card / "DCIM" if to_card else work / "v-elsewhere"
        if to_card:
            shutil.rmtree(real)
        else:
            real.rename(away)
        os.symlink(away, real)
        was = {q.name: sha(q) for q in away.rglob("*.MP4")}
        code, out = b.rotate()
        check(f"clips reached through a folder that is a link to {name} are never written into",
              code == 0 and {q.name: sha(q) for q in away.rglob("*.MP4")} == was and all(b.entry(i)["status"] == "left" for i in range(3)), out[-400:])
        real.unlink()
        real.mkdir()
    check("the cards are exactly as they were", b.card_untouched() and s.card_untouched())


def this_computer_is_a_mac():
    return sys.platform == "darwin"


def recopied(work):
    print("\nA turned clip copied afresh from the card is not on record as turned any more")
    b = Backup(work, "re")
    code, out = b.rotate()
    check("(the three clips are turned in the backup's own folder)", all(b.is_turned(i) for i in range(3)), out[-300:])
    b.path(1).unlink()
    code, out = run("backup.py", "--source", b.card, "--dest", b.drive, "--name", "turn card", "--date", "2026-11-11", env=b.env)
    m = b.manifest(1)
    check("the clip that was gone is copied again, as the card has it, and its record says exactly that", code == 0 and b.is_cards(1)
          and "turned" not in m and "card_sha256" not in m and m["sha256"] == b.before[b.files[1]], f"{m} {out[-300:]}")
    check("the other two are still turned, and the count the report gives is two", b.is_turned(0) and b.is_turned(2) and b.facts().get("turned") == 2, str(b.facts()))
    second = work / "second-re"
    second.mkdir()
    code, out = run("backup.py", "--source", b.card, "--dest", b.drive, "--name", "turn card", "--date", "2026-11-11", "--second", second, env=b.env)
    check("a second copy made of turned clips never changes the photo drive's own fingerprints", b.is_turned(0) and b.is_turned(2)
          and "damaged" not in out and "do not match" not in out, out[-400:])
    code, out = b.rotate()
    check("and the step runs on: no clip is damaged or lost by it", code == 0 and "PROBLEM" not in out and (b.is_turned(1) or b.is_cards(1)) and b.is_turned(0), out[-400:])


def found(work):
    print("\nR2. A clip found damaged when it is about to be turned: nothing says the card is safe")
    b = Backup(work, "found")
    if not b.ok:
        return skip("a damaged clip found by the turning", "no backup here")
    b.decide()
    for f in ("clip-rotations.json", "clip-rotations.prev.json"):       # as if cut off before the turning
        (b.st / f).unlink(missing_ok=True)
    c = b.path(0)
    st, data = os.stat(c), bytearray(c.read_bytes())
    good = bytes(data)
    data[-40:] = bytes(x ^ 0x55 for x in data[-40:])
    c.write_bytes(data)
    os.utime(c, ns=(st.st_atime_ns, st.st_mtime_ns))
    code, said = b.night()
    page = (b.st / "report.html").read_text(encoding="utf-8").split("<body", 1)[-1] if (b.st / "report.html").exists() else ""
    ask = f"import settle, backup_job, eject_card, home_base, name_shoots\nout([backup_job.damaged_in({str(b.st)!r}), eject_card.backed_up({str(b.card)!r}), name_shoots.facts({str(b.st)!r})['safe']])"
    got, text = py(ask, env=b.env)
    if not this_computer_is_a_mac():
        return skip("a damaged clip found by the turning", "clips are turned on a Mac only")
    check("the backup stops, and the report on the drive already says to keep the card", code == 1 and "Keep the card for now" in page and "safe to format" not in page, f"{code} {said[-300:]}")
    check("the pages and Eject are told the same", bool(got) and "may be damaged" in got[0] and got[1:] == [False, False], f"{got} {text[-300:]}")
    c.write_bytes(good)
    os.utime(c, ns=(st.st_atime_ns, st.st_mtime_ns))
    code, said = b.night()
    where = b.drive / ".studio" / b.session.name        # (put away: its records are there now)
    got, text = py(ask.replace(repr(str(b.st)), repr(str(where if where.is_dir() else b.st))), env=b.env)
    check("the clip put right: the backup goes on, and nothing is held against the card", got and got[0] == "" and got[2] is True and "Keep the card" not in said, f"{code} {got} {said[-300:]}")


def one_behind(work):
    """B6: after the turning, the version kept before the list of files says the same as the list itself."""
    print("\nB6: the earlier list of files is not one clip behind")
    if not this_computer_is_a_mac():
        return skip("the list of files after the turning", "clips are turned on a Mac only")
    b = Backup(work, "b6")
    code, said = b.rotate()
    now, prev = read(b.st / "manifest.json"), read(b.st / "manifest.prev.json")
    check("three clips turned: both versions hold every turned clip's own fingerprint", code == 0 and now == prev
          and all(f.get("turned") for f in now["files"].values()), f"{code} {said[-300:]}")
    b.decide()
    (b.st / "manifest.json").write_bytes(b'{"files": {"cut')
    code, said = b.night()
    where = b.drive / ".studio" / b.session.name
    m = read(where / "manifest.json") if (where / "manifest.json").exists() else {"files": {}}
    check("the list damaged after that: the backup goes on from the one before, every fingerprint the turned file's", code == 0 and len(m["files"]) == 3
          and {f["sha256"] for f in m["files"].values()} == {sha(p) for p in b.drive.rglob("*.MP4") if ".studio" not in p.parts}, f"{code} {said[-400:]}")


GROUPS = {"one_behind": one_behind, "found": found, "ordinary": ordinary, "recopied": recopied, "d11": d11, "t40": t40, "t42": t42, "n10": n10, "n8": n8, "t2": t2, "t19": t19, "t3": t3, "review": review, "conn": conn}


def main():
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    if only and only not in GROUPS:
        sys.exit("usage: drive_safety_bytes_check.py [--only " + " | ".join(GROUPS) + "]   (n9 is in the ordinary group)")
    real_home = Path.home() / ".studio"
    before = sorted(p.name for p in real_home.iterdir()) if real_home.is_dir() else None
    work = Path(tempfile.mkdtemp(prefix="drive-safety-bytes-"))
    try:
        for name, group in GROUPS.items():
            if only in (None, name):
                group(work)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    after = sorted(p.name for p in real_home.iterdir()) if real_home.is_dir() else None
    check("the real ~/.studio was not touched (the same names in it before and after)", before == after)
    print()
    if SKIPPED:
        print(f"{len(SKIPPED)} skipped")
    if FAILED:
        print(f"{len(FAILED)} FAILED:")
        for f in FAILED:
            print("  - " + f)
        sys.exit(1)
    print("ALL OK")


if __name__ == "__main__":
    main()
