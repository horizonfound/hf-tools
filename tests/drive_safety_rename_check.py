#!/usr/bin/env python3
"""Drive safety, the rename lane (v26; docs/drive-safety-fix-plan-2026-12-23.md, "Lane: rename"): one part per
entry of the plan, each with the check that fails without the fix AND the check for the ordinary day (what the
entry promises "stays the same").

    D12  a check that fails at the end of a rename is no longer said once and dropped
    D21  a capitals-only rename on a drive that tells capitals apart never writes over another file
    D10  the one report for a shoot on several cards never says "safe to format" for a card whose copy never finished
    T18  one photo deleted while a join is half done no longer jams that backup
    T37  a join log that can't be read is never taken for "no join"
    T35  finishing a cut-off rename never takes another folder of the new name for the shoot's own
    T36  a folder rename the drive refuses is dropped and said, never retried for ever
    T13  other editing programs' files (IMG_4472.JPG.dop) follow their photo through a File names Rename and a join
    N13  a rename that outlived the naming job still counts as running, and nothing renames beside it
    N16  a rename or join done while the Assistant's home can't be saved reaches the editing queue later
    N4   the report's page server never opens a window on the memory card
    N11  a dry run of a rename or a join touches nothing, even with something cut off waiting
    N12  a shoot name that starts with a dash is saved from the Name your shoots page
    N14  linking another card while one card's drive is out keeps that card on the shoot's report
    N15  a shoot with an accented name can be joined on a Mac OS Extended drive

and the halves of other areas' fixes that live in these files:

    T19  the backup's own records are saved whole; a list of renames that can't be read is never "nothing was renamed"
    T20  settings that can't be read stop a rename and a join, and are never saved over
    T6   the other backups are looked for on their own drive, whatever name it has today
    N17  an update never starts the report's server over while a rename waits its turn
    copylines  D6, D13, N1, T2, T29, D16, T30: the report says what was not copied, left out or set aside
    T3   a raw kind of any make is a photo on the report
    second     D2, D22, T1: the report says of a second copy what second_copy.status says
    N8   a first-look picture is found, and carried along, wherever it is kept
    N42  the editing queue is changed in one step, under its own lock
    D5   a drive in a card reader gets one plain line, and the press on it is their yes

Everything is pretend: a scratch STUDIO_HOME, pretend drives and cards (temp folders handed over through
STUDIO_DRIVES_FOR_TESTS, so the drives really plugged in are never looked at), whole pretend backups made by
night.py itself. No page server, no browser, no window. The disk images (D21 and N15, a Mac only) are small scratch
files of this test's own, attached inside its own temp folder and detached again.

    python3 tests/drive_safety_rename_check.py [--only d12,d21,d10,t18,t37,t35,t36,t13,n13,n16,n4,n11,n12,n14,n15,t19,t20,
                                                    t6,n17,copylines,t3,second,n8,n42,d5]     (and review_d10, review_t18 ...:
                                                    what the reviews of this lane found, see PARTS; j_...: the
                                                    areas joined, with both sides' real code)
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
# Nothing here may ever look at the real ~/.studio: even the modules this test imports itself get a scratch home
# (every script it runs gets its own pretend world's on top of this).
os.environ["STUDIO_HOME"] = tempfile.mkdtemp(prefix="scratch-studio-home-")
os.environ["STUDIO_NO_WINDOWS_FOR_TESTS"] = "1"
os.environ["STUDIO_IDEAS_POPUP_FOR_TESTS"] = "off"
import report_options_check as r  # noqa: E402  (its pretend world and whole pretend backups)
t = r.t

FAILED = []
N = [0]


if hasattr(sys.stdout, "reconfigure"):      # a PC's own code page has no letter for some names a failure would print
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def check(what, ok, detail=""):
    N[0] += 1
    print(("  ok    " if ok else "  FAIL  ") + what + ("" if ok or not detail else f"\n        {str(detail)[-1200:]}"), flush=True)
    if not ok:
        FAILED.append(what)


def jread(p, default=None):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def jwrite(p, obj):
    Path(p).write_text(json.dumps(obj, indent=1), encoding="utf-8")


def world(work, name, groups=(4, 3), shoots=("Beach", "Palms"), file_names=None):
    w = r.new_world(work, name)
    w["env"]["STUDIO_IDEAS_POPUP_FOR_TESTS"] = "off"
    w["drive"] = r.new_drive(w, "Big Kahuna", 2000)
    extra = ["--file-names", file_names] if file_names else []
    t.run("studio_file.py", "set", "--drive", w["drive"], "--offered", "1", *extra, env=w["env"])
    b = r.a_backup(w, "CARD", "first card", r.DAY1, groups, list(shoots), w["drive"])
    return w, b


def rename(w, b, *args, **env):
    return t.run("rename_shoot.py", b["records"], *args, env=dict(w["env"], **env))


def join(w, b, *args, **env):
    return t.run("join_shoots.py", b["records"], *args, env=dict(w["env"], **env))


def snippet(w, code, *args, **env):
    """Run a few lines of Python with the scripts folder on the path and the pretend world's settings."""
    head = "import sys, json, os, time\nsys.dont_write_bytecode = True\nsys.path.insert(0, %r)\n" % str(t.SCRIPTS)
    return t.run_python(["-c", head + code, *map(str, args)], env=dict(w["env"], **env))


def standing(w, b):
    """rename_shoot.standing(records), asked in a fresh process: (the rows, the one page line), or (None, why)."""
    code, out = snippet(w, "import rename_shoot\nrows = rename_shoot.standing(sys.argv[1])\n"
                           "print(json.dumps({'rows': rows, 'line': rename_shoot.standing_words(rows)}))", b["records"])
    try:
        d = json.loads(out.strip().splitlines()[-1])
        return d["rows"], d["line"]
    except (ValueError, IndexError, KeyError):
        return None, out


def last_rename(b):
    return (jread(b["records"] / "rename-log.json", {}) or {}).get("renames", [{}])[-1]


def shoot_folder(w, b, sid):
    return w["drive"] / next(s["folder"] for s in jread(b["records"] / "shoots.json")["shoots"] if s["id"] == sid)


def drop_idents(b):
    """Make the rename log what version 25 left when a rename was cut off: no identity written with the moves."""
    log = jread(b["records"] / "rename-log.json")
    for e in log["renames"]:
        for m in e["moves"]:
            m.pop("ident", None)
    jwrite(b["records"] / "rename-log.json", log)


def damage_quietly(path):
    """Other bytes of the same length under the same modified time: what a drive going bad leaves, and nothing
    anybody saved. Returns (the bytes it had, its times) so the test can put them back."""
    path = Path(path)
    st = os.stat(path)
    was = path.read_bytes()
    path.write_bytes(bytes(b ^ 0x55 for b in was[:64]) + was[64:])
    os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns))
    return was, (st.st_atime_ns, st.st_mtime_ns)


def second_ready(w, b, second):
    code, out = t.run("second_copy.py", b["records"], "--to", second, "--check", "--json", env=w["env"])
    try:
        return code, json.loads(out.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return code, {"not json": out[-300:]}


NAMING_JOB = """
import name_shoots
from pathlib import Path
st = Path(sys.argv[1])
ask = json.loads(sys.argv[2])
if ask is not None:
    print('START ' + json.dumps(name_shoots.start(st, **ask)))
d = None
for i in range(400):
    d = name_shoots.job_for_page(st)
    if not d or d['state'] != 'working':
        break
    time.sleep(0.25)
f = name_shoots.facts(st)
print('PAGE ' + json.dumps({'job': d, 'facts_job': f.get('job'), 'half': f.get('half'), 'stuck': f.get('stuck')}))
"""


def naming(w, b, ask):
    """Press Save the names (or Finish it) the way the Name your shoots page does, wait for its job, and hand back
    what the page is then told: {"job", "facts_job", "half", "stuck"}. ask None: only look."""
    code, out = snippet(w, NAMING_JOB, b["records"], json.dumps(ask))
    line = next((x for x in reversed(out.splitlines()) if x.startswith("PAGE ")), None)
    return json.loads(line[5:]) if line else {"not told": out[-600:]}


# ---------------------------------------------------------------- D12

def d12(work):
    print("\nD12: a check that fails at the end of a rename is not said once and then dropped")
    # --- the ordinary day: a rename that is not cut off, and one that is cut off with nothing odd about its files
    w, b = world(work, "d12-ordinary")
    code, out = rename(w, b, "--shoot", "s1", "--name", "Smith")
    e = last_rename(b)
    check("ordinary day: a rename that is not cut off ends 'All done.', exit 0, and says nothing new",
          code == 0 and out.strip().endswith("All done.") and "NEEDS A LOOK" not in out and "saved again" not in out, out)
    check("ordinary day: its log entry has the keys it always had, and each move's in the order it always had",
          list(e) == ["shoot", "from_name", "to_name", "started", "moves", "verified", "problems", "hashed_in_full", "finished"]
          and all(list(m) == ["from", "to", "original", "sha256", "ident", "moved"] for m in e["moves"])
          and e["problems"] == [] and e["verified"] == len(e["moves"]) == 4, {k: v for k, v in e.items() if k != "moves"})
    rows, line = standing(w, b)
    check("ordinary day: nothing stands (rename_shoot.standing is an empty list, and its page line is empty)", rows == [] and line == "", (rows, line))
    code, out = rename(w, b, "--standing")
    check("ordinary day: rename_shoot.py --standing says nothing needs a look (exit 0) and changes nothing",
          code == 0 and "Nothing from an earlier rename" in out and last_rename(b) == e, out)
    marker = w["base"] / "cut-1"
    code, out = rename(w, b, "--shoot", "s2", "--name", "Lopez", STUDIO_RENAME_CUT_FOR_TESTS=f"after-first-move|{marker}")
    cut = last_rename(b)
    check("a rename cut off after its first move has every file's identity on record already (written with the moves, before the first one)",
          code == 9 and not cut.get("finished") and all(isinstance(m.get("ident"), list) and m["ident"][0] for m in cut["moves"]), cut.get("moves"))
    code, out = rename(w, b, "--shoot", "s2", "--name", "Lopez")
    e = last_rename(b)
    check("ordinary day: the next run finishes it: every file verified, no problem, no note, exit 0",
          code == 0 and "3 of 3 verified" in out and e.get("finished") and e["problems"] == [] and "saved again" not in out
          and not any(m.get("saved_again") for m in e["moves"]), out)
    told = naming(w, b, {"names": {"s1": "Smith"}})
    check("ordinary day: Save the names with nothing to change ends 'done' with no line (All set)",
          (told.get("job") or {}).get("state") == "done" and not (told.get("job") or {}).get("line") and told.get("facts_job") == told.get("job"), told)

    # --- the fault as it was found: a backed-up JPEG saved over since the backup, then a rename that is cut off
    w, b = world(work, "d12-edited")
    second = r.new_drive(w, "Second", 1000)
    photo = shoot_folder(w, b, "s1") / "IMG_4472.JPG"
    with open(photo, "ab") as f:
        f.write(b"<x:xmpmeta>their own edit, saved in place</x:xmpmeta>")
    marker = w["base"] / "cut-2"
    code, out = rename(w, b, "--shoot", "s1", "--name", "Garcia", STUDIO_RENAME_CUT_FOR_TESTS=f"after-first-move|{marker}")
    check("(a rename of a shoot with an edited photo is cut off after its first move)", code == 9, out)
    code, out = rename(w, b, "--shoot", "s1", "--name", "Garcia")
    e = last_rename(b)
    check("finishing it passes the edited photo, as a rename that is not cut off always has: exit 0, 4 of 4, no problem",
          code == 0 and "4 of 4 verified" in out and e["problems"] == [] and e.get("finished"), out)
    code, ans = second_ready(w, b, second)
    check("and a second copy of that backup is not refused as 'part way through being renamed'", code == 0 and ans.get("ok") is True, ans)

    # --- the same, with a log as version 25 wrote it (no identity with the moves): the edit is known for what it is
    w, b = world(work, "d12-edited-old-log")
    second = r.new_drive(w, "Second", 1000)
    photo = shoot_folder(w, b, "s1") / "IMG_4472.JPG"
    marker = w["base"] / "cut-3"
    code, out = rename(w, b, "--shoot", "s1", "--name", "Garcia", STUDIO_RENAME_CUT_FOR_TESTS=f"after-first-move|{marker}")
    drop_idents(b)
    photo = shoot_folder(w, b, "s1") / "IMG_4472.JPG"
    if not photo.exists():
        photo = w["drive"] / "Garcia_06-04-26" / "IMG_4472.JPG"
    with open(photo, "ab") as f:
        f.write(b"<x:xmpmeta>their own edit, saved while the rename was cut off</x:xmpmeta>")
    code, out = rename(w, b, "--shoot", "s1", "--name", "Garcia")
    e = last_rename(b)
    mv = next(m for m in e["moves"] if m["to"].endswith("IMG_4472.JPG"))
    check("a photo saved again while a rename was cut off is a note, not a problem: exit 0, said in plain words, marked in the log",
          code == 0 and e["problems"] == [] and mv.get("saved_again") is True and "saved again since the backup" in out and "4 of 4 verified" in out, out)
    rows, line = standing(w, b)
    code, ans = second_ready(w, b, second)
    check("nothing stands, and a second copy is not refused", rows == [] and code == 0 and ans.get("ok") is True, (rows, ans))

    # --- a backup already stuck by version 25: the dropped line is on record, the entry finished, nothing waiting
    w, b = world(work, "d12-stuck-by-v25")
    second = r.new_drive(w, "Second", 1000)
    code, out = rename(w, b, "--shoot", "s1", "--name", "Garcia")
    photo = w["drive"] / "Garcia_06-04-26" / "IMG_4472.JPG"
    with open(photo, "ab") as f:
        f.write(b"<x:xmpmeta>their edit</x:xmpmeta>")
    log = jread(b["records"] / "rename-log.json")
    stuck = log["renames"][-1]
    stuck["problems"] = ["could not verify Garcia_06-04-26/IMG_4472.JPG"]
    stuck["verified"] = 3
    stuck["finished"] += " (finished on a later run)"
    for m in stuck["moves"]:
        m.pop("ident", None)
    jwrite(b["records"] / "rename-log.json", log)
    code, ans = second_ready(w, b, second)
    check("(as version 25 left it: a second copy is refused, 'part way through being renamed')", code == 2 and ans.get("state") == "mid_rename", ans)
    rows, line = standing(w, b)
    check("the dropped line stands: one row, naming the shoot and the file; its page line has no path and no 'nothing is lost'",
          isinstance(rows, list) and len(rows) == 1 and rows[0].get("shoot") == "s1" and rows[0].get("name") == "Garcia"
          and rows[0].get("file") == "Garcia_06-04-26/IMG_4472.JPG" and "IMG_4472.JPG" in rows[0].get("words", "")
          and "/" not in rows[0]["words"] and line and "/" not in line and "lost" not in line.lower(), (rows, line))
    code, out = rename(w, b, "--standing")
    check("rename_shoot.py --standing lists it (exit 1) and changes nothing", code == 1 and "IMG_4472.JPG" in out and jread(b["records"] / "rename-log.json") == log, out)
    code, out = rename(w, b, "--shoot", "s2", "--name", "Other")
    e = jread(b["records"] / "rename-log.json")["renames"][0]
    check("the next rename of that backup looks at it again and knows their edit: a note, the problem gone, what was settled kept under 'stood'",
          code == 0 and e["problems"] == [] and "saved again since the backup" in out
          and [x.get("how") for x in e.get("stood", [])] == ["saved again since the backup"], out)
    code, ans = second_ready(w, b, second)
    check("and the second copy can be made at last", code == 0 and ans.get("ok") is True, ans)

    # --- a real mismatch (other bytes, same size, same modified time: nobody saved it) STANDS until it is proved
    w, b = world(work, "d12-stands")
    photo = shoot_folder(w, b, "s1") / "IMG_4472.JPG"
    marker = w["base"] / "cut-4"
    code, out = rename(w, b, "--shoot", "s1", "--name", "Garcia", STUDIO_RENAME_CUT_FOR_TESTS=f"after-first-move|{marker}")
    drop_idents(b)                      # (with the identity on record the file would be proved by it, as in a rename not cut off)
    photo = w["drive"] / "Garcia_06-04-26" / "IMG_4472.JPG"
    was, times = damage_quietly(photo)
    told = naming(w, b, {"names": {}, "finish": True})
    job = told.get("job") or {}
    e = last_rename(b)
    rows, line = standing(w, b)
    check("finishing it does not wave the damaged file through: the problem is on record and stands",
          e.get("finished") and e["problems"] == ["could not verify Garcia_06-04-26/IMG_4472.JPG"] and isinstance(rows, list) and len(rows) == 1, (e.get("problems"), rows))
    check("the Name your shoots page is told that line, not 'Nothing is lost. Press Save the names to try again.'",
          job.get("state") in ("stopped", "problem") and job.get("line") == line and line and "lost" not in job.get("line", "").lower(), told)
    told = naming(w, b, {"names": {"s1": "Garcia"}})
    job = told.get("job") or {}
    check("pressing Save the names again never says All set over it: the page is told the same line again",
          (told.get("facts_job") or {}).get("state") == "problem" and (told.get("facts_job") or {}).get("line") == line
          and job.get("state") == "done" and job.get("stands") == line, told)
    for n in (1, 2):
        code, out = rename(w, b, "--shoot", "s2", "--name", f"Other{n}")
        check(f"every later rename says it again, naming the file, and still does what was asked (run {n})",
              code == 0 and "STILL NEEDS A LOOK" in out and "IMG_4472.JPG" in out and out.strip().endswith("All done.")
              and last_rename(b)["to_name"] == f"Other{n}", out)
    e = jread(b["records"] / "rename-log.json")["renames"][0]
    check("and the problem is still on record after them", e["problems"] == ["could not verify Garcia_06-04-26/IMG_4472.JPG"] and not e.get("stood"), e.get("problems"))
    home_job = Path(w["env"]["STUDIO_HOME"]) / "name-shoots"
    for f in home_job.glob("*.json"):
        f.unlink()                      # (the test's own pretend job record: as if the renames had been asked in the chat)
    told = naming(w, b, None)
    check("with no naming job on record the Name your shoots page is still told the line",
          told.get("job") is None and (told.get("facts_job") or {}).get("state") == "problem" and (told.get("facts_job") or {}).get("line") == line, told)
    photo.write_bytes(was[: len(was) // 2])      # cut short, under the very time it had: damage, not an edit (a save changes the time)
    os.utime(photo, ns=times)
    code, out = rename(w, b, "--shoot", "s2", "--name", "Other4")
    e = jread(b["records"] / "rename-log.json")["renames"][0]
    check("a file cut short under the time it always had is never taken for their own edit: it still stands",
          code == 0 and "STILL NEEDS A LOOK" in out and "saved again" not in out and len(e["problems"]) == 1 and not e.get("stood"), out)
    photo.write_bytes(was)              # the drive reads it right again (the test puts its own pretend photo back)
    os.utime(photo, ns=times)
    code, out = rename(w, b, "--shoot", "s2", "--name", "Other3")
    e = jread(b["records"] / "rename-log.json")["renames"][0]
    rows, line2 = standing(w, b)
    check("once the file reads as the backup's again, the next run clears it (read in full), says so, and nothing stands",
          code == 0 and "checks out now" in out and "NEEDS A LOOK" not in out and e["problems"] == [] and rows == []
          and [x.get("how") for x in e.get("stood", [])] == ["read"], out)
    told = naming(w, b, {"names": {"s1": "Garcia"}})
    check("and Save the names says done again", (told.get("job") or {}).get("state") == "done", told)

    # --- the report's own Rename button: a stop on a failed check is never "nothing was lost"
    w, b = world(work, "d12-report")
    marker = w["base"] / "cut-5"
    code, out = rename(w, b, "--shoot", "s1", "--name", "Garcia", STUDIO_RENAME_CUT_FOR_TESTS=f"after-first-move|{marker}")
    drop_idents(b)
    damage_quietly(w["drive"] / "Garcia_06-04-26" / "IMG_4472.JPG")
    code, out = snippet(w, "import serve_report\nfrom where import locate\nsession, studio = locate(sys.argv[1])\n"
                           "q = serve_report.Renames(sys.argv[1], studio)\nq.ask('s2', 'Kim')\nq.worker.join(120)\n"
                           "print('STATE ' + json.dumps({k: v for k, v in q.state['s2'].items() if k in ('state', 'line')}))", b["records"])
    st = next((json.loads(x[6:]) for x in out.splitlines() if x.startswith("STATE ")), {})
    rows, line = standing(w, b)
    check("the report's Rename, stopped by a failed check, says the standing line and not 'nothing was lost'",
          st.get("state") == "problem" and line and st.get("line") == line and "lost" not in st.get("line", "").lower(), (st, out[-500:]))

    # --- a photo that failed its check and was then deleted by them is a note (theirs to remove), not a jam
    code, out = rename(w, b, "--shoot", "s2", "--name", "Kim")
    (w["drive"] / "Garcia_06-04-26" / "IMG_4472.JPG").unlink()        # the test's own pretend photo, culled
    code, out = rename(w, b, "--shoot", "s2", "--name", "Kim2")
    e = jread(b["records"] / "rename-log.json")["renames"][0]
    check("a file that failed its check and is no longer in its folder is noted, and no longer stands",
          code == 0 and e["problems"] == [] and [x.get("how") for x in e.get("stood", [])] == ["no longer there"] and "no longer in the folder" in out, out)

    # --- the other two lines a check can end with ("... is not there", "no hash to check against: ...") are looked at again too
    w, b = world(work, "d12-other-lines")
    code, out = rename(w, b, "--shoot", "s1", "--name", "Garcia")
    log = jread(b["records"] / "rename-log.json")
    tos = [m["to"] for m in log["renames"][0]["moves"]]
    log["renames"][0]["problems"] = [f"after the rename, {tos[0]} is not there", f"after the rename, {tos[1]} is not there", f"no hash to check against: {tos[2]}"]
    jwrite(b["records"] / "rename-log.json", log)
    (w["drive"] / tos[0]).unlink()      # the test's own pretend photo: deleted by them; the other two are there and are the same files
    rows, line = standing(w, b)
    check("each of them stands, with the file named", [x.get("file") for x in rows or []] == tos[:3] and "3 files" in line, (rows, line))
    code, out = rename(w, b, "--shoot", "s2", "--name", "Kim")
    e = jread(b["records"] / "rename-log.json")["renames"][0]
    rows, line = standing(w, b)
    check("the next run settles all three: one deleted since (a note), two proved to be the same files; nothing stands",
          code == 0 and e["problems"] == [] and [x["how"] for x in e.get("stood", [])] == ["no longer there", "identity", "identity"] and rows == [], (out, e.get("stood")))

    # --- a rename log that can't be read is never "nothing stands"
    w, b = world(work, "d12-unreadable")
    code, out = rename(w, b, "--shoot", "s1", "--name", "Garcia")
    text = (b["records"] / "rename-log.json").read_text(encoding="utf-8")
    (b["records"] / "rename-log.json").write_text(text[: len(text) // 2], encoding="utf-8")
    rows, line = standing(w, b)
    check("a rename log that can't be read: standing() says so in one row (never an empty list), and does not raise",
          isinstance(rows, list) and len(rows) == 1 and rows[0].get("unreadable") is True and line, (rows, line))


# ---------------------------------------------------------------- D21

def onto_image(w, drive, fs="Case-sensitive APFS", size="60m"):
    """Put a pretend drive's contents onto a drive that tells capitals apart: a small scratch disk image of this
    test's own, attached at the very same folder inside the test's temp folder (never in /Volumes, never shown in
    Finder). A Mac only. True, or False with the reason printed when this computer can't make one (the part is
    then skipped, with the pretend drive as it was)."""
    if sys.platform != "darwin" or not shutil.which("hdiutil") or os.environ.get("DRIVE_SAFETY_NO_IMAGE"):
        return False
    drive = Path(drive)
    aside = w["base"] / "drive-aside"
    img = w["base"] / "drive.sparseimage"
    try:
        subprocess.run(["hdiutil", "create", "-size", size, "-type", "SPARSE", "-fs", fs, "-volname", "scratchdrive", str(img)],
                       check=True, capture_output=True, timeout=120)
        drive.rename(aside)
        drive.mkdir()
        try:
            subprocess.run(["hdiutil", "attach", str(img), "-mountpoint", str(drive), "-nobrowse", "-owners", "on"],
                           check=True, capture_output=True, timeout=120)
        except (OSError, subprocess.SubprocessError):
            drive.rmdir()
            aside.rename(drive)
            raise
    except (OSError, subprocess.SubprocessError) as e:
        print(f"  (no scratch disk image on this computer: {e.__class__.__name__})")
        return False
    w.setdefault("images", []).append(drive)
    shutil.copytree(aside, drive, symlinks=True, dirs_exist_ok=True)
    shutil.rmtree(aside)
    return True


def detach_images(w):
    for mp in w.get("images", []):
        for extra in ([], ["-force"]):
            try:
                if subprocess.run(["hdiutil", "detach", str(mp), *extra], capture_output=True, timeout=120).returncode == 0:
                    break
            except (OSError, subprocess.SubprocessError):
                pass
            time.sleep(1)


COUNT_LISTINGS = """
import this_computer, rename_shoot
seen = {}
real = this_computer.listing
def counting(folder):
    seen[str(folder)] = seen.get(str(folder), 0) + 1
    return real(folder)
this_computer.listing = counting
sys.argv = ['rename_shoot.py'] + sys.argv[1:]
try:
    rename_shoot.main()
finally:
    print('LISTED ' + json.dumps(seen))
"""


def d21(work):
    print("\nD21: a capitals-only rename never writes over another file on a drive that tells capitals apart")
    # --- the ordinary day: a drive that ignores capitals (as shipped): a capitals-only rename just changes the letters
    w, b = world(work, "d21-ordinary", groups=(6, 3))
    code, out = rename(w, b, "--shoot", "s1", "--files", "garcia")
    folder = shoot_folder(w, b, "s1")
    before = {p.name.lower(): r.sha(p) for p in folder.iterdir()}
    code, out = snippet(w, COUNT_LISTINGS, b["records"], "--shoot", "s1", "--files", "Garcia")
    names = sorted(os.listdir(folder))
    check("ordinary day: a capitals-only File names Rename (garcia to Garcia) renames every file, exit 0",
          code == 0 and "RENAMED 6" in out and names == [f"Garcia_000{n}.JPG" for n in range(1, 7)], out + str(names))
    check("ordinary day: and every file is byte for byte what it was", {p.name.lower(): r.sha(p) for p in folder.iterdir()} == before)
    seen = next((json.loads(x[7:]) for x in out.splitlines() if x.startswith("LISTED ")), None)
    check("the shoot's folder is listed once for the plan and once for the moves, however many files it holds (not once per file)",
          isinstance(seen, dict) and sum(v for k, v in seen.items() if Path(k).name == folder.name) == 2, seen)
    code, out = rename(w, b, "--shoot", "s2", "--name", "Lopez")
    code, out = rename(w, b, "--shoot", "s2", "--name", "lopez")
    check("ordinary day: a capitals-only folder rename (Lopez to lopez) changes just the letters, exit 0",
          code == 0 and "lopez_06-04-26" in os.listdir(w["drive"]) and "Lopez_06-04-26" not in os.listdir(w["drive"]), out)
    marker = w["base"] / "cut"
    code, out = rename(w, b, "--shoot", "s1", "--files", "GARCIA", STUDIO_RENAME_CUT_FOR_TESTS=f"after-first-move|{marker}")
    code, out = rename(w, b, "--shoot", "s1", "--files", "GARCIA")
    check("ordinary day: a capitals-only rename that was cut off is finished by the next run",
          code == 0 and sorted(os.listdir(folder)) == [f"GARCIA_000{n}.JPG" for n in range(1, 7)] and last_rename(b)["problems"] == [], out)

    # --- the question itself, asked of the drive's own listing and never of the spelling
    code, out = snippet(w, """
import rename_shoot
from pathlib import Path
a, b = Path('/x/Shoot/garcia_0001.JPG'), Path('/x/Shoot/Garcia_0001.JPG')
both, one = {'garcia_0001.JPG', 'Garcia_0001.JPG', 'other.JPG'}, {'garcia_0001.JPG', 'other.JPG'}
L = rename_shoot.Listed()
L.names[str(a.parent)] = set(both); L.folds[str(a.parent)] = {L.fold(n): {m for m in both if L.fold(m) == L.fold(n)} for n in both}
M = rename_shoot.Listed()
M.names[str(a.parent)] = set(one); M.folds[str(a.parent)] = {L.fold(n): {n} for n in one}
print('ANSWERS ' + json.dumps([rename_shoot.case_twin(a, b, both), rename_shoot.case_twin(a, b, one), rename_shoot.case_twin(a, a, one),
                               rename_shoot.case_twin(a, Path('/x/Shoot/other.JPG'), both), L.twin(a, b), M.twin(a, b)]))
""")
    got = next((json.loads(x[8:]) for x in out.splitlines() if x.startswith("ANSWERS ")), None)
    check("two spellings that are BOTH in the folder's listing are two files (never twins); one spelling listed is one file",
          got == [False, True, False, False, False, True], out)

    # --- the fault itself, on a drive that tells capitals apart (a scratch disk image; a Mac only)
    w, b = world(work, "d21-image", groups=(5, 4), shoots=("Shoot 1", "Shoot 2"))
    try:
        if not b or not onto_image(w, w["drive"]):
            print("  SKIP  the capitals-apart drive itself (no scratch disk image on this computer); the checks above hold the rule")
            return
        root = w["drive"]
        (root / "probe").write_text("a", encoding="utf-8")
        apart = not (root / "PROBE").exists()
        (root / "probe").unlink()
        if not apart:
            print("  SKIP  the capitals-apart drive itself (the scratch image does not tell capitals apart)")
            return
        code, out = rename(w, b, "--shoot", "s1", "--files", "garcia")
        folder = shoot_folder(w, b, "s1")
        theirs = folder / "Garcia_0001.JPG"
        theirs.write_bytes(b"THEIR OWN FINISHED EDIT " * 40)
        before = {p.name: r.sha(p) for p in folder.iterdir()}
        log_before = jread(b["records"] / "rename-log.json")
        code, out = rename(w, b, "--shoot", "s1", "--files", "Garcia")
        check("a file of theirs that differs from a photo's new name only in capitals stops the rename before the first move, in plain words",
              code != 0 and "already called Garcia_0001.JPG" in out and "nothing was renamed" in out, out)
        check("their file is untouched, every photo keeps its name, and the log has no new entry",
              {p.name: r.sha(p) for p in folder.iterdir()} == before and jread(b["records"] / "rename-log.json") == log_before, sorted(os.listdir(folder)))
        theirs.rename(folder / "their own edit.JPG")       # the test's own file, out of the way: now the same rename goes through
        code, out = rename(w, b, "--shoot", "s1", "--files", "Garcia")
        check("with nothing in the way the same capitals-only rename works on that drive too",
              code == 0 and "RENAMED 5" in out and sorted(n for n in os.listdir(folder) if n.startswith("Garcia_")) == [f"Garcia_000{n}.JPG" for n in range(1, 6)], out)
        code, out = rename(w, b, "--shoot", "s2", "--name", "Lopez")
        (root / "lopez_06-04-26").mkdir()
        (root / "lopez_06-04-26" / "their-notes.txt").write_text("theirs", encoding="utf-8")
        log_before = jread(b["records"] / "rename-log.json")
        code, out = rename(w, b, "--shoot", "s2", "--name", "lopez")
        check("a folder of theirs that differs from the shoot's new name only in capitals stops the rename before anything moves",
              code != 0 and "a folder named lopez_06-04-26 already exists" in out and jread(b["records"] / "rename-log.json") == log_before
              and sorted(os.listdir(root / "lopez_06-04-26")) == ["their-notes.txt"] and len(os.listdir(root / "Lopez_06-04-26")) == 4, out)
        code, out = rename(w, b, "--shoot", "s2", "--name", "Kim")
        check("and the next rename of that shoot is not jammed by it", code == 0 and out.strip().endswith("All done."), out)
    finally:
        detach_images(w)


# ---------------------------------------------------------------- D10

def page_says(page):
    """(the headline, the pill under it, each card's strip) of a shoot's page, as plain words."""
    import re
    h1 = re.search(r"<h1[^>]*>(.*?)</h1>", page, re.S)
    pill = re.search(r"<span class='pill[^']*'>(.*?)</span>\s*</section>", page, re.S)
    plain = lambda m: re.sub(r"<[^>]+>", "", m.group(1)) if m else ""   # noqa: E731
    return plain(h1), plain(pill), re.findall(r"<span class='pill small [^']*'>([^<]*)</span>", page)


def d10(work):
    print("\nD10: the one report for a shoot on several cards never calls a card safe whose copy never finished")
    w, b = world(work, "d10", groups=(3,), shoots=("Ceremony",))
    st1, drive = b["records"], w["drive"]
    card2 = w["base"] / "CARD2"
    t.make_card(card2, groups=(12,))
    day2 = drive / f"{r.DAY2} second card"
    cmd = [sys.executable, "-B", str(t.SCRIPTS / "backup.py"), "--source", str(card2), "--dest", str(drive), "--name", "second card", "--date", r.DAY2]
    proc = subprocess.Popen(cmd, env=t.child_env(dict(w["env"], STUDIO_BACKUP_PAUSE_FOR_TESTS="0.4")), stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    st2 = day2 / "_studio"
    for _ in range(150):
        time.sleep(0.2)
        if len((jread(st2 / "manifest.json", {}) or {}).get("files", {})) >= 4 or proc.poll() is not None:
            break
    proc.kill()             # this test's own child, by its handle: the copy of card 2 is cut off part way
    proc.wait()
    proc.stdout.close()
    m2 = jread(st2 / "manifest.json", {}) or {}
    reached = len(m2.get("files", {}))
    check("(card 2's copy was cut off part way: its list of files holds only what it had reached, and does not say finished)",
          0 < reached < 12 and not m2.get("finished") and all((v.get("dest") or {}).get("ok") for v in m2["files"].values()),
          {k: v for k, v in m2.items() if k != "files"})
    code, out = t.run("shoot_report.py", "link", st1, day2, env=w["env"])
    check("linking the two cards still works (exit 0) and says, loudly, that card 2's backup did not finish and to keep that card",
          code == 0 and "2 cards linked" in out and "NOT FINISHED: card 2's backup" in out and "has not finished" in out and "Keep that card" in out, out)
    code, out2 = t.run("report_page.py", st1, env=w["env"])
    head, pill, strips = page_says((st1 / "shoot-report.html").read_text(encoding="utf-8"))
    page = (st1 / "shoot-report.html").read_text(encoding="utf-8")
    check("the shoot's page says card 2 isn't finished, and never that the cards are safe to format",
          code == 0 and "Card 2 isn't finished" in head and "safely backed up" not in head and "safe to format" not in page and "Keep the cards" in pill, (head, pill))
    check("card 1's strip says safe, card 2's says 'Not finished: keep this card'", strips == ["Safe and verified", "Not finished: keep this card"], strips)

    # --- the ordinary day: card 2's backup is run again and finishes; then the page is what it always was
    code, out = t.run_python(cmd[2:], env=w["env"])
    m2 = jread(st2 / "manifest.json", {}) or {}
    on_card2 = sum(1 for x in card2.rglob("*") if x.is_file() and x.name != ".DS_Store")
    check("(card 2's backup, run again, finishes: every file, finished, no problems)",
          code == 0 and len(m2.get("files", {})) == on_card2 > reached and m2.get("finished") and not m2.get("problems"), out[-600:])
    code, out = t.run("shoot_report.py", "link", st1, day2, env=w["env"])
    lines = [x for x in out.strip().splitlines() if x.strip()]
    check("ordinary day: linking two finished cards says what it always said, and nothing more",
          code == 0 and len(lines) == 3 and lines[0].endswith("2 cards linked") and lines[1].strip().startswith("card 1:") and lines[2].strip().startswith("card 2:"), out)
    t.run("report_page.py", st1, env=w["env"])
    page = (st1 / "shoot-report.html").read_text(encoding="utf-8")
    head, pill, strips = page_says(page)
    check("ordinary day: the shoot's page calls both cards safely backed up and safe to format",
          f"All {len(jread(st1 / 'manifest.json')['files']) + on_card2} files on both cards, safely backed up and verified" in head and "The cards are safe to format when you're ready" in pill
          and strips == ["Safe and verified", "Safe and verified"], (head, pill, strips))

    # --- a card whose list of files can't be read is never linked on a guess, and never a Python error
    w, b = world(work, "d10-unreadable", groups=(3,), shoots=("Ceremony",))
    other = w["drive"] / f"{r.DAY2} other card" / "_studio"
    other.mkdir(parents=True)
    (other / "manifest.json").write_text('{"session": "x", "files": {"DCIM/100CANON/IMG_0001.JPG": {"size": 1, "sha', encoding="utf-8")
    code, out = t.run("shoot_report.py", "link", b["records"], other.parent, env=w["env"])
    check("a card whose list of files can't be read: STOP in plain words (exit 1), nothing linked, no Python error",
          code == 1 and "STOP: I can't read the backup records" in out and "Traceback" not in out and not (b["records"] / "shoot.json").exists(), out)


# ---------------------------------------------------------------- T18

def on_drive(drive):
    """{shoot folder: [its files]} of a pretend drive, hidden folders left out."""
    return {d.name: sorted(x.name for x in d.rglob("*") if x.is_file() and not x.name.startswith("."))
            for d in sorted(drive.iterdir()) if d.is_dir() and not d.name.startswith((".", "_"))}


def last_join(b):
    return (jread(b["records"] / "join-log.json", {}) or {"joins": [{}]})["joins"][-1]


def t18(work):
    print("\nT18: a photo deleted by hand while a cut-off join waits never stops the join for good")
    w, b = world(work, "t18", groups=(4, 3, 3), shoots=("Beach", "Palms", "Garden"))
    st, drive = b["records"], w["drive"]
    garden = shoot_folder(w, b, "s3")
    code, out = join(w, b, "--all", STUDIO_JOIN_CUT_FOR_TESTS="moves:2")
    left = sorted(x for x in garden.iterdir() if x.is_file() and not x.name.startswith("."))
    check("(a join of three shoots is cut off after two moves: the gathering folder holds two, the third shoot is whole)",
          code == 70 and len(left) == 3 and any(k.endswith("(joining)") for k in on_drive(drive)), (code, on_drive(drive)))
    culled = left[1]
    rel = culled.relative_to(drive).as_posix()
    culled.unlink()          # the photographer's own delete, on the pretend drive: a photo the join had not reached
    code, out = join(w, b, "--all")
    e = last_join(b)
    now = on_drive(drive)
    check("the next press finishes the join (exit 0): it does not stop on the photo they deleted",
          code == 0 and "stopped part way" not in out and e.get("finished") and not e.get("problems"), out[-500:])
    check("it says so in plain words: 1 file no longer in its folder, left out, the rest joined",
          "1 of these shoots' files is no longer in its folder (deleted or moved since the join was planned); left out, the rest are joined." in out, out[-500:])
    check("every other photo is in the one joined folder, and the gathering folder and the old folders are gone",
          len(now) == 1 and len(list(now.values())[0]) == 9 and culled.name not in list(now.values())[0], now)
    check("the log notes that file as gone (on its move and on the entry), and the check counted the nine that are there",
          e.get("gone") == [rel] and [m["from"] for m in e["moves"] if m.get("gone")] == [rel] and e.get("verified") == 9
          and "9 of 9 files checked" in out, (e.get("gone"), e.get("verified")))
    code, out = snippet(w, "import sys, json, join_shoots as j\nprint(json.dumps([j.half_done(sys.argv[1]), j.unfinished(sys.argv[1])]))", st)
    check("nothing is left waiting: not half done, not unfinished (so a second copy and the next rename are not held up)",
          code == 0 and json.loads(out.strip().splitlines()[-1]) == [None, False], out)
    idx = {p["original"]: p["file"] for p in jread(st / "index.json")["photos"]}
    check("the deleted photo's record stays as it was; every other record names the joined folder",
          rel in idx.values() and sum(1 for f in idx.values() if f.startswith(list(now)[0] + "/")) == 9, sorted(idx.values()))
    code, out = join(w, b, "--all")
    check("run again: nothing to do, nothing changed", code == 0 and "Already joined" in out and on_drive(drive) == now, out[-300:])
    code, out = rename(w, b, "--shoot", "s1", "--name", "Whole day")
    check("a rename of the joined shoot afterwards goes through (exit 0)", code == 0 and "All done." in out and "Whole day_06-04-26" in on_drive(drive), out[-400:])

    # --- never a guess: a whole shoot that is nowhere is not "culled"; the join stops, as it always has
    w, b = world(work, "t18-whole-shoot", groups=(4, 3, 3), shoots=("Beach", "Palms", "Garden"))
    st, drive = b["records"], w["drive"]
    garden = shoot_folder(w, b, "s3")
    join(w, b, "--all", STUDIO_JOIN_CUT_FOR_TESTS="moves:2")
    away = garden.with_name("Garden somewhere else")
    garden.rename(away)       # a shoot's whole folder renamed by hand while the join waits
    kept = sorted(x.name for x in away.iterdir())
    code, out = join(w, b, "--all")
    e = last_join(b)
    check("a whole shoot folder renamed by hand is NOT called deleted: the join stops (exit 1), nothing is noted as gone, the folder is untouched",
          code == 1 and "stopped part way: missing" in out and not e.get("gone") and not any(m.get("gone") for m in e["moves"])
          and not e.get("finished") and sorted(x.name for x in away.iterdir()) == kept, out[-400:])
    away.rename(garden)
    code, out = join(w, b, "--all")
    now = on_drive(drive)
    check("the folder put back: the join finishes with all ten photos", code == 0 and len(now) == 1 and len(list(now.values())[0]) == 10
          and not last_join(b).get("gone"), (out[-300:], now))

    # ... and so is a shoot whose folder is there with not one of its photos in it (the rule the plan has always had)
    w, b = world(work, "t18-emptied-shoot", groups=(4, 3, 3), shoots=("Beach", "Palms", "Garden"))
    garden = shoot_folder(w, b, "s3")
    join(w, b, "--all", STUDIO_JOIN_CUT_FOR_TESTS="moves:2")
    for x in [x for x in garden.iterdir() if x.is_file()]:
        x.unlink()            # every photo of one shoot gone from its folder: that is not culling
    code, out = join(w, b, "--all")
    e = last_join(b)
    check("a shoot with not one photo left in its folder is not called culled either: the join stops (exit 1), nothing noted as gone",
          code == 1 and "stopped part way: missing" in out and not e.get("gone") and not e.get("finished"), out[-400:])

    # --- a join that ended with a problem at its check: the problem file deleted later no longer keeps it standing
    w, b = world(work, "t18-look-again", groups=(4, 3), shoots=("Beach", "Palms"))
    st, drive = b["records"], w["drive"]
    join(w, b, "--all", STUDIO_JOIN_CUT_FOR_TESTS="moves:2", STUDIO_JOIN_NO_IDENT_FOR_TESTS="1")
    staging = [d for d in drive.iterdir() if d.name.endswith("(joining)")][0]
    bad = sorted(x for x in staging.iterdir() if x.is_file())[0]
    damage_quietly(bad)       # one moved photo is no longer the file the backup checked (and nobody saved it: its time is what it was)
    code, out = join(w, b, "--all")
    e = last_join(b)
    check("(a join whose check finds one file changed ends with a problem on record, exit 1)",
          code == 1 and e.get("finished") and any("not the same file after the join" in q for q in e.get("problems") or []), out[-400:])
    joined = drive / e["final"]
    (joined / bad.name).unlink()        # their own delete of that one file
    code, out = join(w, b, "--finish")
    e = last_join(b)
    check("that file deleted by hand since: the next run looks again, notes it gone and clears the problem (exit 0)",
          code == 0 and "checks out now" in out and not e.get("problems") and len(e.get("gone") or []) == 1
          and e.get("verified") == len(e["moves"]) - 1, out[-400:])
    code, out = snippet(w, "import sys, join_shoots as j\nprint(j.unfinished(sys.argv[1]))", st)
    check("... and the join no longer counts as unfinished", code == 0 and out.strip().splitlines()[-1] == "False", out)

    # --- the ordinary day: every file present; the join says and records what it always did
    w, b = world(work, "t18-ordinary", groups=(4, 3), shoots=("Beach", "Palms"))
    code, out = join(w, b, "--all")
    e = last_join(b)
    check("ordinary day: a join with every file present: 7 of 7 checked, Joined, no word about a file left out",
          code == 0 and "  7 of 7 files checked" in out and "  Joined." in out and "left out" not in out and "no longer in" not in out, out[-400:])
    check("ordinary day: the log entry has no 'gone' note anywhere, and its fields are the ones it always had",
          "gone" not in e and not any("gone" in m for m in e["moves"]) and e.get("verified") == 7
          and set(e) == {"ids", "kept", "name", "from_names", "folders", "shoots_before", "names_before", "final", "staging", "moves",
                         "photos", "clips", "planned", "problems", "started", "named", "left", "verified", "hashed_in_full", "finished"} - (set() if "left" in e else {"left"}),
          sorted(e))


# ---------------------------------------------------------------- T37

UNREADABLE = "I can't read my own notes about this backup's shoots being put in one folder, so nothing was changed."


def cut_off_join(work, name, *args, cut="moves:2"):
    """A world with three shoots and a join of two of them cut off after two moves. (w, b, the log's good bytes)"""
    w, b = world(work, name, groups=(4, 3, 3), shoots=("Beach", "Palms", "Garden"))
    code, out = join(w, b, *(args or ("--shoots", "s2", "s3", "--name", "Afternoon")), STUDIO_JOIN_CUT_FOR_TESTS=cut)
    check("(a join of two shoots is cut off after two moves)", code == 70 and any(k.endswith("(joining)") for k in on_drive(w["drive"])), out[-300:])
    return w, b, (b["records"] / "join-log.json").read_bytes()


def t37(work):
    print("\nT37: a join log that can't be read is never 'no join was made'")
    # --- no version before beside it (a join begun by an earlier version of the Assistant): everything stops, plainly
    w, b, good = cut_off_join(work, "t37-no-before")
    st, drive = b["records"], w["drive"]
    log_path, before = st / "join-log.json", st / "join-log.prev.json"
    if before.exists():
        before.unlink()                       # this test's own file: as a backup joined by an earlier version has it
    log_path.write_bytes(good[: len(good) // 2])      # what a power cut can leave of a file just written
    bad = log_path.read_bytes()
    drive_was, index_was = on_drive(drive), (st / "index.json").read_bytes()
    code, out = join(w, b, "--finish")
    check("finish: STOP in plain words (exit 2), never 'No join is waiting to be finished'",
          code == 2 and "STOP: " + UNREADABLE in out and "No join is waiting" not in out and "Traceback" not in out, out[-400:])
    code, out = join(w, b, "--all")
    check("the report's button (join them all): STOP (exit 2); no new join is planned over the half-done one",
          code == 2 and "STOP: " + UNREADABLE in out and "Joining" not in out and "no longer in" not in out, out[-400:])
    check("nothing moved, no photo was called deleted, and the log that can't be read is kept byte for byte (nothing saved over it)",
          on_drive(drive) == drive_was and (st / "index.json").read_bytes() == index_was and log_path.read_bytes() == bad, on_drive(drive))
    code, out = rename(w, b, "--shoot", "s1", "--name", "Morning")
    check("a rename of another shoot of that backup stops too (exit 2, plain words), nothing renamed",
          code == 2 and "STOP: " + UNREADABLE in out and "Traceback" not in out and on_drive(drive) == drive_was, out[-400:])
    code, out = snippet(w, "import sys, json, join_shoots as j\nprint(json.dumps([j.half_done(sys.argv[1]), j.unfinished(sys.argv[1])]))", st)
    check("the page's question and settle's question both say it is not done: 'stuck', unfinished",
          code == 0 and json.loads(out.strip().splitlines()[-1]) == ["stuck", True], out)
    check("the STOP line has no path and no file name of ours in it (so it can be shown on a page)",
          not any(x in UNREADABLE for x in ("/", "\\", ".json", ".py")))
    log_path.write_bytes(good)                # the log readable again
    code, out = join(w, b, "--finish")
    now = on_drive(drive)
    check("with the log readable again the cut-off join is finished (exit 0), every photo in its folder",
          code == 0 and "Finishing a join that was cut off: Afternoon" in out and len(now.get("Afternoon_06-04-26", [])) == 6
          and not any(k.endswith("(joining)") for k in now), (out[-300:], now))

    # --- a gathering folder that no log knows: no new join is planned beside it
    w, b, good = cut_off_join(work, "t37-folder")
    st, drive = b["records"], w["drive"]
    for x in (st / "join-log.json", st / "join-log.prev.json"):
        if x.exists():
            x.unlink()                        # this test's own files: the notes are gone altogether
    drive_was, index_was = on_drive(drive), (st / "index.json").read_bytes()
    code, out = join(w, b, "--all")
    check("a '(joining)' folder next to the shoots and no log: the new join is refused (exit 2), naming the folder, nothing changed",
          code == 2 and "STOP: A folder called Afternoon_06-04-26 (joining) is next to these shoots" in out and "Nothing was joined." in out
          and on_drive(drive) == drive_was and (st / "index.json").read_bytes() == index_was and not (st / "join-log.json").exists(), out[-400:])
    code, out = join(w, b, "--shoots", "s1", "s2", "--dry-run")
    check("... a dry run says the same", code == 2 and "(joining) is next to these shoots" in out, out[-300:])

    # --- the version before is kept, and used only when the drive agrees with it
    w, b, good = cut_off_join(work, "t37-before")
    st, drive = b["records"], w["drive"]
    log_path, before = st / "join-log.json", st / "join-log.prev.json"
    check("the log keeps its version before beside it, and the log's own bytes are what they always were",
          before.exists() and isinstance(jread(before), dict)
          and good == json.dumps(json.loads(good.decode("utf-8")), indent=1, ensure_ascii=False).replace("\n", os.linesep).encode("utf-8"), sorted(x.name for x in st.iterdir() if "join-log" in x.name))
    log_path.write_bytes(good[: len(good) // 2])
    bad = log_path.read_bytes()
    staging = drive / "Afternoon_06-04-26 (joining)"
    moved = sorted(x for x in staging.iterdir() if x.is_file())[0]
    aside = drive / "somewhere else.jpg"
    moved.rename(aside)                       # one photo is at none of the places the version before knows
    drive_was = on_drive(drive)
    code, out = join(w, b, "--finish")
    check("a version before that does not match where the photos are is not used: STOP (exit 2), nothing changed",
          code == 2 and "STOP: " + UNREADABLE in out and on_drive(drive) == drive_was and log_path.read_bytes() == bad, out[-400:])
    aside.rename(moved)
    code, out = join(w, b, "--finish")
    now = on_drive(drive)
    kept = [x for x in st.iterdir() if x.name.startswith("join-log.damaged-")]
    check("a version before that matches where every photo is: said once, and the cut-off join is finished from it (exit 0)",
          code == 0 and out.count("could not be read. The copy kept just before them matches where the photos are") == 1
          and len(now.get("Afternoon_06-04-26", [])) == 6 and not any(k.endswith("(joining)") for k in now), (out[-500:], now))
    check("the bytes that could not be read are kept under another name, never thrown away",
          len(kept) == 1 and kept[0].read_bytes() == bad, sorted(x.name for x in st.iterdir() if "join-log" in x.name))
    e = last_join(b)
    check("the finished join has every file checked (the ones already moved read in full against the backup's hash)",
          e.get("finished") and not e.get("problems") and e.get("verified") == 6 and e.get("hashed_in_full", 0) >= 2, {k: e.get(k) for k in ("verified", "hashed_in_full", "problems")})

    # --- the ordinary day: a readable log
    w, b = world(work, "t37-ordinary", groups=(4, 3), shoots=("Beach", "Palms"))
    code, out = join(w, b, "--all")
    st = b["records"]
    raw = (st / "join-log.json").read_bytes()
    check("ordinary day: a join with a readable log goes through, with no word about notes that can't be read",
          code == 0 and "  Joined." in out and "STOP" not in out and "could not be read" not in out, out[-300:])
    check("ordinary day: the log's bytes are the same JSON, written the same way; nothing set aside as damaged",
          raw == json.dumps(json.loads(raw.decode("utf-8")), indent=1, ensure_ascii=False).replace("\n", os.linesep).encode("utf-8")
          and not [x for x in st.iterdir() if ".damaged-" in x.name], sorted(x.name for x in st.iterdir() if "join-log" in x.name))
    code, out = join(w, b, "--finish")
    check("ordinary day: nothing waiting says so, as before", code == 0 and out.strip().endswith("No join is waiting to be finished."), out[-200:])

    # --- a finished join whose log is damaged later: the version before is one write behind (checked, not yet marked
    #     finished); the drive agrees with it, so the last steps are done again and every record comes out the same
    recs = {n: (st / n).read_bytes() for n in ("index.json", "shoots.json", "names.json", "groups.json")}
    drive_was = on_drive(w["drive"])
    (st / "join-log.json").write_bytes(raw[: len(raw) // 2])
    code, out = join(w, b, "--finish")
    code2, out2 = snippet(w, "import sys, json, join_shoots as j\nprint(json.dumps([j.half_done(sys.argv[1]), j.unfinished(sys.argv[1])]))", st)
    e = last_join(b)
    check("a finished join whose log is damaged afterwards: carried on from the version before (exit 0), the log readable again, nothing left waiting",
          code == 0 and "could not be read" in out and e.get("finished") and not e.get("problems")
          and code2 == 0 and json.loads(out2.strip().splitlines()[-1]) == [None, False], (out[-400:], out2))
    check("... and no photo moved and every record is byte for byte what it was",
          on_drive(w["drive"]) == drive_was and all((st / n).read_bytes() == v for n, v in recs.items()),
          [n for n, v in recs.items() if (st / n).read_bytes() != v])


# ---------------------------------------------------------------- T35, T36, T13, N13, N16

HOOK = """
# this test's own: a drive that is slow, or that refuses one folder or file its new name. Nothing else changes.
import errno, os, time
_real = os.rename
def _rename(a, b, *more, **k):
    if os.environ.get("TEST_SLOW_RENAME"):
        time.sleep(float(os.environ["TEST_SLOW_RENAME"]))
    no = os.environ.get("TEST_REFUSE_RENAME")
    if no and os.path.basename(os.fspath(a)) == no:
        raise OSError(errno.EROFS, "refused by the test", os.fspath(a))
    return _real(a, b, *more, **k)
os.rename = _rename
"""


def hooked(w, **env):
    d = w["base"] / "hook"
    d.mkdir(exist_ok=True)
    (d / "sitecustomize.py").write_text(HOOK, encoding="utf-8")
    return dict(env, PYTHONPATH=str(d))


def half(w, b):
    code, out = snippet(w, "import join_shoots as j\nprint(json.dumps([j.half_done(sys.argv[1]), j.unfinished(sys.argv[1])]))", b["records"])
    return json.loads(out.strip().splitlines()[-1])


def index_ok(w, b):
    """Every photo of the index is where the index says."""
    return [p["file"] for p in jread(b["records"] / "index.json")["photos"] if not (w["drive"] / p["file"]).is_file()] == []


def unfinished_folder_rename(w, b, sid, name):
    """The log as a rename cut off just before its folder moved leaves it (and as version 25 left a refused one)."""
    code, out = rename(w, b, "--shoot", sid, "--name", name, **hooked(w, TEST_REFUSE_RENAME=shoot_folder(w, b, sid).name))
    log = jread(b["records"] / "rename-log.json")
    e = log["renames"][-1]
    if e.pop("refused", None):
        e["moves"] = e.pop("refused_moves")
    e.pop("finished", None)
    jwrite(b["records"] / "rename-log.json", log)
    return e


def t35(work):
    print("\nT35: finishing a cut-off rename never takes another folder of the new name for the shoot's own")
    # --- the ordinary day: cut off after the folder moved: finished as ever
    w, b = world(work, "t35-ordinary")
    code, out = rename(w, b, "--shoot", "s1", "--name", "Lopez", STUDIO_RENAME_CUT_FOR_TESTS=f"after-first-move|{w['base'] / 'cut'}")
    (w["drive"] / "Beach_06-04-26").mkdir()          # (a program that saves into the old place made that folder again)
    code, out = rename(w, b, "--shoot", "s2", "--name", "Kim")
    e = jread(b["records"] / "rename-log.json")["renames"][0]
    check("ordinary day: a rename cut off after its folder moved is finished first, every file verified, then the new one is done",
          code == 0 and "4 of 4 verified" in out and e.get("finished") and not e.get("refused") and not e.get("gone")
          and shoot_folder(w, b, "s1").name == "Lopez_06-04-26" and index_ok(w, b), out)

    # --- the fault: cut off before the folder moved, and an (empty) folder of the new name made by hand
    w, b = world(work, "t35-by-hand")
    unfinished_folder_rename(w, b, "s1", "Lopez")
    (w["drive"] / "Lopez_06-04-26").mkdir()
    code, out = rename(w, b, "--shoot", "s2", "--name", "Kim")
    e = jread(b["records"] / "rename-log.json")["renames"][0]
    check("a folder of the new name made by hand: no photo is called deleted, the shoot keeps its folder in the records, and it is said",
          code == 0 and "no longer in its folder" not in out and "already another folder called Lopez_06-04-26" in out
          and not e.get("gone") and shoot_folder(w, b, "s1").name == "Beach_06-04-26" and index_ok(w, b), out)
    check("... and the rename that was asked for is done", shoot_folder(w, b, "s2").name == "Kim_06-04-26", out)

    # --- another shoot's folder, with photos of the very same names in it (another card, another backup)
    w, b = world(work, "t35-another-shoot")
    unfinished_folder_rename(w, b, "s1", "Lopez")
    other = w["drive"] / "Lopez_06-04-26"
    other.mkdir()
    for f in shoot_folder(w, b, "s1").iterdir():
        (other / f.name).write_bytes(f.read_bytes() + b"another card's photo")
    before = on_drive(w["drive"])
    code, out = join(w, b, "--finish")
    check("another backup's folder with the same photo names: --finish changes nothing on the drive and says why, last (exit 1)",
          code == 1 and on_drive(w["drive"]) == before and out.strip().splitlines()[-1].startswith("STOP: There is already another folder called")
          and shoot_folder(w, b, "s1").name == "Beach_06-04-26" and index_ok(w, b), out)
    check("... nothing waits on it any more", half(w, b) == [None, False], half(w, b))
    code, out = rename(w, b, "--shoot", "s1", "--name", "Our day")
    check("... and the next rename of that shoot renames the shoot's own folder, never the other one",
          code == 0 and shoot_folder(w, b, "s1").name == "Our day_06-04-26" and index_ok(w, b) and len(on_drive(w["drive"]).get(other.name, [])) == 4, out)

    # --- the shoot's own folder is nowhere and a stranger has the new name: stop, change nothing
    w, b = world(work, "t35-unsure")
    unfinished_folder_rename(w, b, "s1", "Lopez")
    own = shoot_folder(w, b, "s1")
    own.rename(w["base"] / "moved-away")
    (w["drive"] / "Lopez_06-04-26").mkdir()
    (w["drive"] / "Lopez_06-04-26" / "IMG_4471.JPG").write_bytes(b"somebody else's")
    records = {n: (b["records"] / n).read_bytes() for n in ("index.json", "shoots.json", "groups.json")}
    code, out = rename(w, b, "--shoot", "s2", "--name", "Kim")
    e = jread(b["records"] / "rename-log.json")["renames"][0]
    check("a folder of the new name that does not hold the shoot's photos, and the old one nowhere: stops in plain words, no record changed",
          code == 1 and "doesn't hold its photos" in out and not e.get("gone") and not e.get("finished")
          and all((b["records"] / n).read_bytes() == v for n, v in records.items()) and half(w, b)[0] in ("half", "stuck"), out)
    shutil.rmtree(w["drive"] / "Lopez_06-04-26")      # the test's own pretend folder
    (w["base"] / "moved-away").rename(own)
    code, out = rename(w, b, "--shoot", "s2", "--name", "Kim")
    check("... and once the photos are back it finishes by itself", code == 0 and shoot_folder(w, b, "s1").name == "Lopez_06-04-26"
          and shoot_folder(w, b, "s2").name == "Kim_06-04-26" and index_ok(w, b), out)

    # --- a files rename whose photos are all nowhere is never finished as "all deleted"
    w, b = world(work, "t35-all-gone")
    rename(w, b, "--shoot", "s1", "--files", "Lopez", STUDIO_RENAME_CUT_FOR_TESTS=f"after-first-move|{w['base'] / 'cut'}")
    for f in shoot_folder(w, b, "s1").iterdir():
        f.rename(w["base"] / f.name)
    code, out = join(w, b, "--finish")
    e = last_rename(b)
    check("a finish that would call every photo of the shoot deleted is refused", code == 1 and "doesn't hold its photos" in out
          and not e.get("finished") and not e.get("gone"), out)


def t36(work):
    print("\nT36: a folder rename the drive refuses is dropped and said, never retried for ever")
    w, b = world(work, "t36", groups=(4, 3, 2), shoots=("Beach", "Palms", "Garden"))
    locked = hooked(w, TEST_REFUSE_RENAME="Beach_06-04-26")
    code, out = rename(w, b, "--shoot", "s1", "--name", "Garcia", **locked)
    e = last_rename(b)
    last = out.strip().splitlines()[-1]
    check("a refused folder rename stops with a plain reason (no path, nothing about 'part way'), exit 1",
          code == 1 and last.startswith("STOP: ") and "nothing was renamed" in last and "/" not in last and "part way" not in out, out)
    check("... it is on record as refused, with the reason and the drive's own words, what was planned kept, nothing left to finish",
          e.get("refused", {}).get("why") and "refused by the test" in e["refused"].get("detail", "") and e["moves"] == []
          and len(e.get("refused_moves", [])) == 4 and e.get("finished") and half(w, b) == [None, False], {k: v for k, v in e.items() if k != "refused_moves"})
    code, out = rename(w, b, "--shoot", "s2", "--name", "Kim", **locked)
    check("another shoot of that backup can be renamed", code == 0 and "Finishing" not in out and shoot_folder(w, b, "s2").name == "Kim_06-04-26", out)
    code, out = join(w, b, "--shoots", "s2", "s3", "--name", "Both", **locked)
    check("and two others joined", code == 0 and "  Joined." in out and index_ok(w, b), out)
    first = next(p["file"] for p in jread(b["records"] / "index.json")["photos"] if p["file"].endswith("IMG_4475.JPG"))
    code, out = snippet(w, "import rename_shoot as r\nprint(r.now_named(sys.argv[1], 'Beach_06-04-26/IMG_4471.JPG'), r.now_named(sys.argv[1], 'Palms_06-04-26/IMG_4475.JPG'))", b["records"])
    check("following a photo through the logs skips the refused rename", out.strip().splitlines()[-1] == f"Beach_06-04-26/IMG_4471.JPG {first}", out)
    told = naming(w, b, {"names": {"s1": "Garcia"}})
    check("(the Name your shoots page goes through when nothing is locked)", (told.get("job") or {}).get("state") == "done"
          and shoot_folder(w, b, "s1").name == "Garcia_06-04-26", told)

    w, b = world(work, "t36-page")
    w["env"].update(hooked(w, TEST_REFUSE_RENAME="Beach_06-04-26"))
    told = naming(w, b, {"names": {"s1": "Garcia"}})
    job = told.get("job") or {}
    check("the page says the plain reason, once: no Finish it, not stuck", job.get("state") == "problem" and "unlock it and try again" in job.get("line", "")
          and told.get("half") is False and told.get("stuck") is False, told)

    # --- the same on a PC, where "something has it open" is the refusal (played: this_computer.rename raises HeldOpen)
    w, b = world(work, "t36-held")
    held = ("import this_computer as tc, rename_shoot\ndef no(a, b, wait=6.0):\n    raise tc.HeldOpen(a, b, PermissionError(13, 'in use'))\n"
            "tc.rename = no\nsys.argv = ['rename_shoot.py'] + sys.argv[1:]\nrename_shoot.main()")
    code, out = snippet(w, held, b["records"], "--shoot", "s1", "--name", "Garcia")
    check("held open before anything moved: the same plain words as ever, and nothing left waiting", code == 1 and "Close it and say go" in out
          and last_rename(b).get("refused") and half(w, b) == [None, False], out)
    code, out = rename(w, b, "--shoot", "s1", "--name", "Garcia")
    check("... and the very same command afterwards does it", code == 0 and shoot_folder(w, b, "s1").name == "Garcia_06-04-26" and index_ok(w, b), out)

    # --- a backup version 25 left stuck on one
    w, b = world(work, "t36-v25")
    unfinished_folder_rename(w, b, "s1", "Garcia")
    code, out = rename(w, b, "--shoot", "s2", "--name", "Kim", **hooked(w, TEST_REFUSE_RENAME="Beach_06-04-26"))
    e = jread(b["records"] / "rename-log.json")["renames"][0]
    check("one an older version left waiting: tried once more, dropped with the reason, and the rename asked for is done",
          code == 0 and "would not take the new name" in out and e.get("refused") and shoot_folder(w, b, "s2").name == "Kim_06-04-26", out)

    # --- a files rename whose first file is refused; and stays the same: cut off after a move is still finished first
    w, b = world(work, "t36-files")
    code, out = rename(w, b, "--shoot", "s1", "--files", "Garcia", **hooked(w, TEST_REFUSE_RENAME="IMG_4471.JPG"))
    check("a files rename refused at its first file moved nothing: refused, not cut off", code == 1 and last_rename(b).get("refused") and half(w, b)[0] is None, out)
    code, out = rename(w, b, "--shoot", "s1", "--files", "Garcia", **hooked(w, TEST_REFUSE_RENAME="IMG_4473.JPG"))
    check("ordinary: one refused after a file HAS moved is unfinished, as before", code == 1 and not last_rename(b).get("refused") and half(w, b)[0] == "half", out)
    code, out = rename(w, b, "--shoot", "s2", "--name", "Kim")
    check("ordinary: and the next run finishes it first", code == 0 and "4 of 4 verified" in out
          and sorted(os.listdir(shoot_folder(w, b, "s1"))) == [f"Garcia_000{n}.JPG" for n in (1, 2, 3, 4)], out)


def t13(work):
    print("\nT13: other programs' edit files follow their photo through a File names Rename and a join")
    w, b = world(work, "t13", groups=(4, 3))
    f = shoot_folder(w, b, "s1")
    edits = {"IMG_4471.JPG.dop": "DxO", "IMG_4472.JPG.xmp": "darktable", "IMG_4473.jpg.pp3": "RawTherapee", "IMG_4474.xmp": "Lightroom"}
    for n, text in edits.items():
        (f / n).write_text(text, encoding="utf-8")
    (f / "IMG_4471.JPG.old.dop").write_text("two endings: not carried", encoding="utf-8")
    code, out = rename(w, b, "--shoot", "s1", "--files", "Garcia")
    have = {p.name: p.read_text(encoding="utf-8") for p in f.iterdir() if p.suffix != ".JPG"}
    check("each edit file takes its photo's new whole name, byte for byte; a file with two endings more is left",
          code == 0 and have == {"Garcia_0001.JPG.dop": "DxO", "Garcia_0002.JPG.xmp": "darktable", "Garcia_0003.JPG.pp3": "RawTherapee",
                                 "Garcia_0004.xmp": "Lightroom", "IMG_4471.JPG.old.dop": "two endings: not carried"} and "RENAMED 4" in out, (have, out))
    e = last_rename(b)
    check("they are in the log with their own hash, each checked afterwards", e["verified"] == len(e["moves"]) == 8 and e["problems"] == []
          and all(m["sha256"] and m.get("theirs") for m in e["moves"] if not m["original"]), e.get("problems"))
    code, out = rename(w, b, "--shoot", "s1", "--files", "Garcia")
    check("run twice it does nothing", code == 0 and "Nothing to do" in out, out)
    n = len(last_rename(b)["moves"])
    code, out = rename(w, b, "--shoot", "s1", "--name", "Smith")
    f = shoot_folder(w, b, "s1")
    check("a rename of the folder alone plans what it always did (they are simply in the folder that moves)",
          code == 0 and len(last_rename(b)["moves"]) == 5 and (f / "Garcia_0001.JPG.dop").is_file(), out)

    # --- an edit file left by a photo they deleted is never paired with another photo
    w, b = world(work, "t13-stranger")
    f = shoot_folder(w, b, "s1")
    (f / "Garcia_0002.JPG.dop").write_text("the edit of a photo that is gone", encoding="utf-8")
    before = on_drive(w["drive"])
    code, out = rename(w, b, "--shoot", "s1", "--files", "Garcia")
    check("a photo never lands beside a stranger's edit file: found before the first move, nothing renamed",
          code == 1 and "Garcia_0002.JPG.dop" in out and "nothing was renamed" in out and on_drive(w["drive"]) == before, out)

    # --- a rename cut off, and the edit saved again before it is finished
    w, b = world(work, "t13-cut")
    f = shoot_folder(w, b, "s1")
    (f / "IMG_4472.JPG.dop").write_text("first edit", encoding="utf-8")
    rename(w, b, "--shoot", "s1", "--files", "Garcia", STUDIO_RENAME_CUT_FOR_TESTS=f"after-first-move|{w['base'] / 'cut'}")
    (f / "IMG_4472.JPG.dop").write_text("a later edit", encoding="utf-8")
    code, out = join(w, b, "--finish")
    check("cut off and edited meanwhile: finished, the later edit beside its photo, never a problem",
          code == 0 and (f / "Garcia_0002.JPG.dop").read_text(encoding="utf-8") == "a later edit" and last_rename(b)["problems"] == [], out)

    # --- a join, by the report's button (the joined shoot takes the first shoot's own name)
    w, b = world(work, "t13-join")
    (shoot_folder(w, b, "s1") / "IMG_4471.JPG.dop").write_text("one", encoding="utf-8")
    (shoot_folder(w, b, "s2") / "IMG_4476.JPG.xmp").write_text("two", encoding="utf-8")
    code, out = join(w, b, "--all")
    f = shoot_folder(w, b, "s1")
    check("a join is not refused for them, and carries them along; the other folder comes down",
          code == 0 and "  Joined." in out and (f / "IMG_4471.JPG.dop").read_text() == "one" and (f / "IMG_4476.JPG.xmp").read_text() == "two"
          and not (w["drive"] / "Palms_06-04-26").exists() and len(os.listdir(f)) == 9, out)
    w, b = world(work, "t13-ordinary")
    code, out = join(w, b, "--all")
    check("ordinary day: with none of them a join has one move a photo and nothing else", code == 0 and len(last_join(b)["moves"]) == 7
          and not any(m.get("kind") for m in last_join(b)["moves"]), out)


JOB_DIES = """
import name_shoots
from pathlib import Path
st = Path(sys.argv[1])
print(json.dumps(name_shoots.start(st, {'s1': 'Garcia'})))
for i in range(400):
    pid = (name_shoots.job_read(st) or {}).get('pid')
    if pid and (st / 'rename-log.json').exists():
        break
    time.sleep(0.05)
print(pid)
"""
PEEK = """
import name_shoots
from pathlib import Path
st = Path(sys.argv[1])
j = name_shoots.job_for_page(st) or {}
print(json.dumps({'state': j.get('state'), 'running': name_shoots.job_running(name_shoots.tag_of(st)),
                  'again': name_shoots.start(st, {'s2': 'Lopez'}) if len(sys.argv) > 2 else None}))
"""


def peek(w, b, *more):
    return json.loads(snippet(w, PEEK, b["records"], *more)[1].strip().splitlines()[-1])


def n13(work):
    print("\nN13: a rename that outlived the naming job still counts as running, and nothing renames beside it")
    import signal
    w, b = world(work, "n13")
    code, out = snippet(w, JOB_DIES, b["records"], **hooked(w, TEST_SLOW_RENAME="6"))
    pid = int(out.strip().splitlines()[-1])
    os.kill(pid, getattr(signal, "SIGKILL", signal.SIGTERM))      # the job this test just started, by its own number
    time.sleep(0.5)
    got = peek(w, b, "again")
    check("the job has died and its rename is still at work: the page is told 'working', and a second job is refused",
          got["state"] == "working" and got["running"] is True and got["again"].get("ok") is False, got)
    code, out = join(w, b, "--shoots", "s1", "s2", STUDIO_RENAME_WAIT_FOR_TESTS="1")
    check("a join asked for beside it is told to wait, nothing changed", code == 2 and "still working on some shoots' files" in out, out)
    code, out = rename(w, b, "--shoot", "s2", "--name", "Lopez")
    log = jread(b["records"] / "rename-log.json")["renames"]
    check("a rename asked for beside it waits its turn: both are done, both whole in the log",
          code == 0 and "Finishing" not in out and [(e["to_name"], bool(e.get("finished")), e["problems"]) for e in log] == [("Garcia", True, []), ("Lopez", True, [])]
          and index_ok(w, b), (out, log))
    got = peek(w, b)
    check("once it has ended the page stops saying 'working'", got["state"] != "working" and got["running"] is False, got)
    told = naming(w, b, {"names": {"s1": "Garcia", "s2": "Kim"}})
    check("ordinary day: the naming job runs its renames one after another and ends done", (told.get("job") or {}).get("state") == "done"
          and shoot_folder(w, b, "s2").name == "Kim_06-04-26", told)
    code, out = snippet(w, "import join_shoots as j\nwith j.held(wait=0.2) as a:\n    print(a, j.work_outlived())\n"
                           "import os\nos.environ[j.LOCK_HELD] = '1'\nwith j.held(wait=0.2) as a:\n    with j.held(wait=0.2) as c:\n        print(a, c, j.work_outlived())\nprint(j.work_outlived())")
    check("ordinary day: the lock is had and let go as before, by a job's script and by what that runs in turn",
          out.split() == ["True", "False", "True", "True", "True", "False"], out)


def queue_rows(w):
    q = jread(Path(w["env"]["STUDIO_HOME"]) / "queue.json", {}) or {}
    return sorted((x["name"], Path(x["folder"]).is_dir()) for x in q.get("shoots", []))


def n16(work):
    print("\nN16: a rename or join done while the Assistant's home can't be saved reaches the editing queue later")
    w, b = world(work, "n16", groups=(3, 3, 2, 2), shoots=("Beach", "Palms", "Garden", "Pier"))
    home = Path(w["env"]["STUDIO_HOME"])
    t.run("edit_queue.py", "register", "--night", b["records"], env=w["env"])
    code, out = rename(w, b, "--shoot", "s1", "--name", "Sunday")
    check("ordinary day: the queue follows a rename at once, and the log says nothing about it",
          ("Sunday", True) in queue_rows(w) and "queue_told" not in last_rename(b), queue_rows(w))
    if os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0):
        print("  SKIP  a home that can't be saved is played by taking write permission away, which this computer does not honour")
    else:
        before = (home / "queue.json").read_bytes()
        os.chmod(home, 0o555)
        try:
            code, out = rename(w, b, "--shoot", "s1", "--name", "Garcia")
            code2, out2 = join(w, b, "--shoots", "s2", "s3", "--name", "Evening")
        finally:
            os.chmod(home, 0o755)
        check("with the home not to be saved, the rename and the join are done and each notes that the queue was not told",
              code == 0 and code2 == 0 and (home / "queue.json").read_bytes() == before
              and last_rename(b).get("queue_told") is False and last_join(b).get("queue_told") is False, (out, out2))
        code, out = rename(w, b, "--shoot", "s4", "--name", "Kim")
        check("the next rename of that backup tells it both: every row has today's name and a folder that is there",
              code == 0 and queue_rows(w) == [("Evening", True), ("Garcia", True), ("Kim", True)]
              and jread(b["records"] / "rename-log.json")["renames"][1].get("queue_told") is True and last_join(b).get("queue_told") is True, queue_rows(w))
        os.chmod(home, 0o555)
        try:
            rename(w, b, "--shoot", "s1", "--name", "One")
            rename(w, b, "--shoot", "s1", "--name", "Two")
        finally:
            os.chmod(home, 0o755)
        code, out = snippet(w, "import rename_shoot\nfrom where import locate\nr, st = locate(sys.argv[1])\n"
                               "print(rename_shoot.queue_told_later(r, st), rename_shoot.queue_told_later(r, st))", b["records"])
        check("rename_shoot.queue_told_later (for the queue's own register) gives the name of today, once",
              out.split()[-2:] == ["True", "False"] and ("Two", True) in queue_rows(w), (out, queue_rows(w)))
    # --- R5: ended after it was on record as finished and before the queue was told; "nothing to do" still tells it
    marker = w["base"] / "r5"
    code, out = rename(w, b, "--shoot", "s1", "--name", "Garcia", STUDIO_RENAME_CUT_FOR_TESTS=f"before-kits|{marker}")
    check("a rename ended before the queue was told has it on record that it is owed", code == 9 and last_rename(b).get("queue_told") is False, (code, out))
    code, out = rename(w, b, "--shoot", "s1", "--name", "Garcia")
    check("the same rename again says there is nothing to do, and the queue has the name and a folder that is there",
          code == 0 and "Nothing to do" in out and ("Garcia", True) in queue_rows(w) and all(x[1] for x in queue_rows(w)), (out, queue_rows(w)))
    w2, b2 = world(work, "n16-join", groups=(3, 2, 2), shoots=("Beach", "Palms", "Garden"))
    t.run("edit_queue.py", "register", "--night", b2["records"], env=w2["env"])
    code, out = join(w2, b2, "--shoots", "s1", "s2", "--name", "Evening", STUDIO_JOIN_CUT_FOR_TESTS="before-kits")
    code2, out2 = join(w2, b2, "--shoots", "s1", "s2", "--name", "Evening")
    check("a join ended at the same point: joining them again says it is done, and the queue has the one shoot", code == 70 and code2 == 0
          and queue_rows(w2) == [("Evening", True), ("Garden", True)], (code, out2, queue_rows(w2)))
    code, out = join(w2, b2, "--all", "--name", "Whole day")
    check("ordinary day: a join tells it at once, and its log says nothing about it", code == 0 and queue_rows(w2) == [("Whole day", True)]
          and "queue_told" not in last_join(b2), (out, queue_rows(w2)))
    w2, b2 = world(work, "n16-bad", groups=(3, 2), shoots=("Beach", "Palms"))
    t.run("edit_queue.py", "register", "--night", b2["records"], env=w2["env"])
    rename(w2, b2, "--shoot", "s1", "--name", "Garcia", STUDIO_RENAME_CUT_FOR_TESTS=f"after-first-move|{w2['base'] / 'm'}")
    bad = next(p for p in w2["drive"].rglob("IMG_4473.JPG") if ".studio" not in p.parts)
    was = os.stat(bad)
    bad.write_bytes(b"")
    os.utime(bad, ns=(was.st_atime_ns, was.st_mtime_ns))
    code, out = rename(w2, b2, "--shoot", "s1", "--name", "Garcia")
    check("a cut-off rename finished with a photo it could not match: still a problem, and the queue has today's name and folder",
          code == 1 and "could not be matched" in out and ("Garcia", True) in queue_rows(w2) and all(x[1] for x in queue_rows(w2)), (code, out, queue_rows(w2)))
    # --- a rename cut off by the power, finished later: the queue follows
    rename(w, b, "--shoot", "s1", "--name", "Late", STUDIO_RENAME_CUT_FOR_TESTS=f"after-first-move|{w['base'] / 'cut'}")
    code, out = join(w, b, "--finish")
    check("a rename that was cut off and finished later reaches the queue too", code == 0 and ("Late", True) in queue_rows(w), queue_rows(w))
    # --- the computer's own disk is full: nothing moves
    before, log = on_drive(w["drive"]), (b["records"] / "rename-log.json").read_bytes()
    code, out = rename(w, b, "--shoot", "s1", "--name", "Full", STUDIO_OWN_DISK_FREE_FOR_TESTS="1000")
    code2, out2 = join(w, b, "--all", STUDIO_OWN_DISK_FREE_FOR_TESTS="1000")
    check("the computer's own disk full: a rename and a join both stop with that line before the first move",
          code == 2 and code2 == 2 and "own disk is full" in out and "own disk is full" in out2 and on_drive(w["drive"]) == before
          and (b["records"] / "rename-log.json").read_bytes() == log, (out, out2))


# ---------------------------------------------------------------- N4, N11, N12, N14, N15

ASK_OPEN = """
import io
from email.message import Message
from pathlib import Path
from urllib.parse import quote
import serve_report as s
s.show_in_finder = lambda p: (OPENED.append(str(p)), (True, ''))[1]     # this test's own: no window, only a note of the ask
OPENED = []
ctx = s.context_for(sys.argv[1], sys.argv[1])
s.Handler.root, s.Handler.allowed, s.Handler.studio = ctx, ctx['allowed'], sys.argv[1]
class NoServer:                     # never bound: no port, no page server
    server_address = ('127.0.0.1', 18765)
out = []
for path in sys.argv[2:]:
    h = s.Handler.__new__(s.Handler)
    h.server, h.client_address = NoServer(), ('127.0.0.1', 0)
    h.command, h.path, h.request_version, h.requestline = 'GET', '/open?path=' + quote(path), 'HTTP/1.1', 'GET /open HTTP/1.1'
    h.headers, h.rfile, h.wfile, h.directory, h.close_connection = Message(), io.BytesIO(), io.BytesIO(), sys.argv[1], True
    h.headers['Host'] = '127.0.0.1:18765'
    before = len(OPENED)
    h.do_GET()
    d = json.loads(h.wfile.getvalue().split(b'\\r\\n\\r\\n', 1)[1].decode('utf-8'))
    out.append([d['ok'], d['words'], len(OPENED) - before])
print('ANSWERS ' + json.dumps(out))
"""


def ask_open(w, studio, *paths):
    code, out = snippet(w, ASK_OPEN, studio, *paths)
    line = next((x for x in out.splitlines() if x.startswith("ANSWERS ")), None)
    return json.loads(line[8:]) if line else out[-800:]


def n4(work):
    print("\nN4: the report's page server never opens a window on the memory card")
    w = r.new_world(work, "n4")
    drive, card = r.new_drive(w, "Big Kahuna", 2000), r.new_drive(w, "EOS_DIGITAL", 64)
    t.run("studio_file.py", "set", "--drive", drive, "--offered", "1", env=w["env"])
    os.rmdir(card)
    t.make_card(card, groups=(3,))
    code, out = t.run("backup.py", "--source", card, "--dest", drive, "--name", "test card", "--date", r.DAY1, env=w["env"])
    day = drive / f"{r.DAY1} test card"
    check("(a backup from a pretend card in a pretend reader finishes, and is not sorted)", code == 0 and (day / "DCIM").is_dir(), out[-400:])
    NOT_OURS = [False, "That isn't a folder this report names.", 0]
    got = ask_open(w, day / "_studio", card, card / "DCIM")
    check("asked for the card, or a folder on it: said not to be a folder of the report, and nothing is opened", got == [NOT_OURS, NOT_OURS], got)
    got = ask_open(w, day / "_studio", day, day / "DCIM")
    check("ordinary day: Open photo folder still opens the folder of a backup that was not sorted (it holds the card's own DCIM)",
          [x[0] for x in got] == [True, True] and [x[2] for x in got] == [1, 1] and got[0][1].startswith(f"Opened {day.name} in "), got)
    # a photo drive with a stray camera folder at its top that is not the saved drive (a backup sent there from the chat)
    other = r.new_drive(w, "Orange", 2000)
    code, out = t.run("backup.py", "--source", card, "--dest", other, "--name", "there", "--date", r.DAY1, env=w["env"])
    day2 = other / f"{r.DAY1} there"
    (other / "DCIM" / "100CANON").mkdir(parents=True)
    got = ask_open(w, day2 / "_studio", day2, card)
    check("ordinary day: the backup's own folder opens too on a drive that itself has a camera folder at its top; the card still doesn't",
          code == 0 and got[0][0] is True and got[1] == NOT_OURS, (got, out[-300:]))
    # a folder that was backed up (not a card): it opens as before
    src = r.new_drive(w, "Old drive", 500) / "Jones"
    src.mkdir()
    for x in sorted((card / "DCIM").rglob("*.JPG")):
        shutil.copy2(x, src / x.name)
    code, out = t.run("backup.py", "--source", src, "--dest", drive, "--name", "jones", "--date", r.DAY1, env=w["env"])
    got = ask_open(w, drive / f"{r.DAY1} jones" / "_studio", src)
    check("ordinary day: a folder on a drive that was backed up is still one of the report's folders", code == 0 and got[0][0] is True, (got, out[-300:]))


def everything(root):
    """Every file under root: its place, bytes and modified time."""
    return {x.relative_to(root).as_posix(): (x.stat().st_mtime_ns, x.read_bytes()) for x in sorted(Path(root).rglob("*")) if x.is_file()}


def n11(work):
    print("\nN11: a dry run touches nothing")
    WAITS = "is waiting ({}). A real run finishes it first; this is only a look"
    w, b = world(work, "n11-rename", groups=(4, 3, 3), shoots=("Beach", "Palms", "Garden"))
    rename(w, b, "--shoot", "s1", "--files", "Smith", STUDIO_RENAME_CUT_FOR_TESTS=f"after-first-move|{w['base'] / 'cut'}")
    was = everything(w["drive"])
    code, out = rename(w, b, "--shoot", "s2", "--name", "Other", "--dry-run")
    check("a rename's dry run with a cut-off rename waiting: it says so, shows the plan (exit 0), and not a byte or a time on the drive changed",
          code == 0 and WAITS.format("Smith") in out and '"Palms"  ->  "Other"' in out and "Dry run. Nothing renamed." in out
          and "Finishing" not in out and everything(w["drive"]) == was, out)
    code, out = rename(w, b, "--shoot", "s1", "--name", "Other", "--dry-run")
    code2, out2 = rename(w, b, "--shoot", "s1", "--files", "Other", "--dry-run")
    check("... for the shoot that is itself half done: no made-up plan (exit 2, plain words), nothing touched",
          code == 2 and code2 == 2 and "STOP: Beach is part of what was cut off" in out and "STOP: Beach is part of what was cut off" in out2
          and "Dry run" not in out + out2 and everything(w["drive"]) == was, (out, out2))
    code, out = join(w, b, "--shoots", "s2", "s3", "--name", "Eve", "--dry-run")
    check("a join's dry run of two other shoots: the same (exit 0, the plan, nothing touched)",
          code == 0 and WAITS.format("Smith") in out and "Dry run. Nothing joined." in out and everything(w["drive"]) == was, out)
    code, out = rename(w, b, "--shoot", "s2", "--name", "Other")
    check("a real run still finishes the cut-off one first, and then does its own",
          code == 0 and "Finishing a rename that was cut off" in out and out.strip().endswith("All done.")
          and sorted(on_drive(w["drive"])["Beach_06-04-26"])[0] == "Smith_0001.JPG" and len(on_drive(w["drive"])["Other_06-04-26"]) == 3, out)
    was = everything(w["drive"])
    code, out = rename(w, b, "--shoot", "s2", "--name", "Again", "--dry-run")
    check("ordinary day: a dry run with nothing waiting says only its plan, as before, and touches nothing",
          code == 0 and out.strip().splitlines()[0].startswith('s2: "Other"  ->  "Again"') and len(out.strip().splitlines()) == 4 and everything(w["drive"]) == was, out)

    w, b = world(work, "n11-join", groups=(4, 3, 3, 2), shoots=("Beach", "Palms", "Garden", "Pool"))
    join(w, b, "--shoots", "s3", "s4", "--name", "Late", STUDIO_JOIN_CUT_FOR_TESTS="moves:2")
    was = everything(w["drive"])
    code, out = join(w, b, "--shoots", "s1", "s2", "--name", "Morning", "--dry-run")
    check("a join's dry run with a cut-off join of two other shoots waiting: said, the plan shown (exit 0), nothing touched",
          code == 0 and WAITS.format("Late") in out and "Dry run. Nothing joined." in out and "Finishing" not in out and everything(w["drive"]) == was, out)
    code, out = join(w, b, "--shoots", "s1", "s3", "--dry-run")
    code2, out2 = join(w, b, "--all", "--dry-run")
    code3, out3 = rename(w, b, "--shoot", "s3", "--name", "X", "--dry-run")
    check("... with a shoot that is part of it, or all of them: exit 2 in plain words, nothing touched",
          (code, code2, code3) == (2, 2, 2) and all("is part of what was cut off" in x for x in (out, out2, out3)) and everything(w["drive"]) == was, (out, out2, out3))
    code, out = join(w, b, "--finish", "--dry-run")
    check("--finish with --dry-run only says what is waiting (exit 1), and finishes nothing",
          code == 1 and WAITS.format("Late") in out and everything(w["drive"]) == was, out)
    log = b["records"] / "join-log.json"
    good = log.read_bytes()
    log.write_bytes(good[: len(good) // 2])
    was = everything(w["drive"])
    code, out = join(w, b, "--shoots", "s1", "s2", "--name", "Morning", "--dry-run")
    check("with the join log damaged and its earlier copy good: a dry run reads the earlier copy and puts nothing back",
          code == 0 and WAITS.format("Late") in out and everything(w["drive"]) == was, out)
    log.write_bytes(good)
    (b["records"] / "rename-log.json").write_bytes(b'{"renames": [')
    code, out = rename(w, b, "--shoot", "s1", "--name", "X", "--dry-run")
    code2, out2 = join(w, b, "--shoots", "s1", "s2", "--dry-run")
    check("a list of renames that can't be read: a dry run stops in plain words, never a Python error, never 'nothing waiting'",
          code == 2 and code2 == 2 and "can't read this backup's list of renames" in out and "STOP: " in out and "Traceback" not in out + out2, (out, out2))
    (b["records"] / "rename-log.json").unlink()         # this test's own damaged file
    code, out = join(w, b, "--finish")
    check("a real finish then finishes it", code == 0 and len(on_drive(w["drive"]).get("Late_06-04-26", [])) == 5, out)

    # --- a second copy that is being made: a rename's dry run is told so, as the real run always was
    w, b = world(work, "n11-copying")
    was = everything(w["drive"])
    code, out = snippet(w, "import second_copy, rename_shoot\nsecond_copy.status = lambda *a, **k: {'state': 'copying'}\n"
                           "sys.argv = ['rename_shoot.py'] + sys.argv[1:]\nrename_shoot.main()", b["records"], "--shoot", "s1", "--name", "X", "--dry-run")
    check("while a second copy is being made, the rename's dry run says that (exit 2), like the real run",
          code == 2 and "A second copy of this backup is being made right now" in out and everything(w["drive"]) == was, out)


def n12(work):
    print("\nN12: a shoot name that starts with a dash")
    w, b = world(work, "n12", groups=(4, 3), shoots=("Beach", "Palms"))
    for name in ("-Kim", "--dry-run"):
        told = naming(w, b, {"names": {"s2": name}})
        s = jread(b["records"] / "shoots.json")["shoots"][1]
        check(f"Save the names with {name!r}: done, and the shoot and its folder have that name",
              (told.get("job") or {}).get("state") == "done" and s["name"] == name and s["folder"] == f"{name}_06-04-26" and len(on_drive(w["drive"]).get(s["folder"], [])) == 3, (told, s))
    told = naming(w, b, {"names": {"s1": "Smith Family"}})
    check("ordinary day: any other name is saved as it always was",
          (told.get("job") or {}).get("state") == "done" and jread(b["records"] / "shoots.json")["shoots"][0]["name"] == "Smith Family", told)
    told = naming(w, b, {"names": {}, "mini": True, "mini_name": "-Minis"})
    check("one folder for all of them, called '-Minis': done", (told.get("job") or {}).get("state") == "done"
          and len(on_drive(w["drive"]).get("-Minis_06-04-26", [])) == 7, told)


def on_list(st):
    return [(c["card"], c["name"].split(" ", 1)[1], bool(c.get("away"))) for c in (jread(Path(st) / "shoot.json") or {"cards": []})["cards"]]


def n14(work):
    print("\nN14: linking another card while one card's drive is unplugged")

    def link(*backups):
        return t.run("shoot_report.py", "link", *backups, env=w["env"])

    def show(st):
        code, out = t.run("report_page.py", st, env=w["env"])
        return page_says((Path(st) / "shoot-report.html").read_text(encoding="utf-8"))
    w, b1 = world(work, "n14", groups=(3,), shoots=("One",))
    other = r.new_drive(w, "Orange", 1000)
    st1 = b1["records"]
    t.run("studio_file.py", "set", "--drive", other, env=w["env"])          # card 2 goes onto another drive
    st2 = r.a_backup(w, "CARD2", "second card", r.DAY2, (4,), ["Two"], other)["records"]
    t.run("studio_file.py", "set", "--drive", w["drive"], env=w["env"])
    st3 = r.a_backup(w, "CARD3", "third card", r.DAY2, (5,), ["Three"], w["drive"])["records"]
    st4 = r.a_backup(w, "CARD4", "fourth card", r.DAY2, (2,), ["Four"], w["drive"])["records"]
    code, out = link(st1, st2)
    d = jread(st1 / "shoot.json")
    check("ordinary day: linking with every drive in says and writes what it always did",
          code == 0 and len(out.strip().splitlines()) == 3 and list(d) == ["shoot", "cards"] and [list(c) for c in d["cards"]] == [["card", "records", "name"]] * 2
          and (st1 / "shoot.json").read_bytes() == (st2 / "shoot.json").read_bytes(), (out, d))
    away = w["base"] / "drives" / "unplugged"
    os.rename(other, away)              # card 2's drive is out
    code, out = link(st1, st3)
    check("card 3 linked with card 2's drive out: card 2 stays on the list, marked, and it is said",
          code == 0 and "3 cards linked" in out and "I can't see card 2 right now" in out
          and on_list(st1) == on_list(st3) == [(1, "first card", False), (2, "second card", True), (3, "third card", False)], (out, on_list(st1)))
    head, pill, strips = show(st1)
    check("the shoot's page says card 2 can't be seen and to keep the cards, never that they are safe to format",
          "I can't see card 2 right now" in head and "Keep the cards" in pill and strips == ["Safe and verified", "Not found right now", "Safe and verified"], (head, pill, strips))
    code, out = t.run("shoot_report.py", "unlink", st3, env=w["env"])
    check("ordinary day: taking a card off while another can't be seen still stops, nothing changed", code == 1 and "I can't see card 2" in out and len(on_list(st1)) == 3, out)
    os.rename(away, other)              # and back in: card 2's own list is one card behind
    check("(card 2's own list is one card behind)", on_list(st2) == [(1, "first card", False), (2, "second card", False)], on_list(st2))
    head, pill, strips = show(st2)
    whole = [(1, "first card", False), (2, "second card", False), (3, "third card", False)]
    check("with the drive back, card 2's own report shows all three, and all three lists agree with no mark left",
          "all 3 cards, safely backed up" in head and len(strips) == 3 and on_list(st1) == on_list(st2) == on_list(st3) == whole, (head, on_list(st1), on_list(st2)))
    # the same from the other side, and the drive back under another name
    os.rename(other, away)
    link(st1, st4)
    renamed = w["base"] / "drives" / "Orange 2"
    os.rename(away, renamed)
    st2b = renamed / st2.relative_to(other)
    code, out = link(st1, st2b)
    check("card 2's drive back under another name, and linked again: it is still card 2, never a fifth card",
          code == 0 and on_list(st1) == whole + [(4, "fourth card", False)] == on_list(st2b) and Path(jread(st1 / "shoot.json")["cards"][1]["records"]).resolve() == st2b.resolve(),
          (out, on_list(st1), on_list(st2b), jread(st1 / "shoot.json")))
    # a drive that is gone for good: only when asked
    os.rename(renamed, away)
    code, out = t.run("shoot_report.py", "unlink", st1, "--card", "3", env=w["env"])
    check("unlink --card for a card that can be seen: refused, nothing changed", code == 1 and "Card 3 can be seen right now" in out and len(on_list(st1)) == 4, out)
    code, out = t.run("shoot_report.py", "unlink", st1, "--card", "2", env=w["env"])
    check("unlink --card 2, its drive gone for good: the others stay one shoot, and their page is safe again",
          code == 0 and on_list(st1) == on_list(st3) == on_list(st4) == [(1, "first card", False), (2, "third card", False), (3, "fourth card", False)]
          and "all 3 cards, safely backed up" in show(st1)[0] and len(list(st1.glob("shoot.before-unlink-*.json"))) == 1, (out, on_list(st1)))
    # a list that can't be read is never "no other cards"
    (st1 / "shoot.json").write_text("{", encoding="utf-8")
    code, out = link(st1, st3)
    code2, out2 = t.run("shoot_report.py", "unlink", st1, env=w["env"])
    check("a shoot.json that can't be read: linking and unlinking stop in plain words, and it is not saved over",
          code == 1 and code2 == 1 and "I can't read which cards" in out and "I can't read which cards" in out2 and (st1 / "shoot.json").read_text() == "{", (out, out2))


def n15(work):
    print("\nN15: a shoot with an accented name joined on a Mac OS Extended drive")
    for fs in (None, "HFS+J"):
        where = "a Mac OS Extended drive" if fs else "the computer's own kind of drive (the ordinary day)"
        w, b = world(work, "n15-" + ("hfs" if fs else "own"), groups=(4, 3), shoots=("Zo\u00eb", "Palms"))
        try:
            if fs and not onto_image(w, w["drive"], fs):
                print("  (skipped: no such drive can be made here)")
                continue
            if fs:
                check("(that drive spells the folder with its accent as a letter of its own, and the records don't)",
                      "Zoe\u0308_06-04-26" in os.listdir(w["drive"]), os.listdir(w["drive"]))
            theirs = shoot_folder(w, b, "s1") / "notes \u00e9.txt"
            theirs.write_text("theirs")
            was = on_drive(w["drive"])
            code, out = join(w, b, "--all")
            check(f"{where}: something of theirs in that folder still stops the join, by name, nothing moved",
                  code == 2 and "has things in it that I didn't put there" in out and on_drive(w["drive"]) == was, out)
            theirs.unlink()             # this test's own file
            code, out = join(w, b, "--all")
            now = on_drive(w["drive"])
            check(f"{where}: the report's button joins them: one folder, 7 photos, every one checked, nothing left waiting",
                  code == 0 and "  Joined." in out and [len(v) for v in now.values()] == [7] and "7 of 7 files checked" in out and not last_join(b).get("problems"), (out, now))
            code, out = join(w, b, "--all")
            check(f"{where}: pressed again, nothing to do", code == 0 and "Nothing to do" in out and on_drive(w["drive"]) == now, out)
        finally:
            detach_images(w)
    # another folder of that name that is not one of the shoots: still refused
    w, b = world(work, "n15-taken", groups=(4, 3), shoots=("Beach", "Palms"))
    (w["drive"] / "Zo\u00eb_06-04-26").mkdir()
    code, out = join(w, b, "--all", "--name", "Zo\u00eb")
    check("ordinary day: a folder of that name that is not one of these shoots is still in the way", code == 2 and "There is already a folder called" in out, out)



# ---------------------------------------------------------------- halves of other areas' fixes that live in these files

def snip(w, code, *args, **env):
    """A snippet's last line, read as JSON; else its words."""
    code, out = snippet(w, code, *args, **env)
    try:
        return json.loads(out.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return {"not told": out[-900:]}


FULL = """
import errno
from pathlib import Path
import record_file, rename_shoot
name, nth = sys.argv[2], int(sys.argv[3])
seen = [0]
real_scratch = record_file._scratch
def scratch(path):
    if Path(path).name == name:
        seen[0] += 1
        if seen[0] == nth:
            raise OSError(errno.ENOSPC, "No space left on device (pretend)")
    return real_scratch(path)
record_file._scratch = scratch
real_text = Path.write_text
def write_text(self, *a, **k):          # (the way these records were saved before: the file is emptied, then the drive refuses)
    if self.name == name:
        seen[0] += 1
        if seen[0] == nth:
            open(self, "w").close()
            raise OSError(errno.ENOSPC, "No space left on device (pretend)")
    return real_text(self, *a, **k)
Path.write_text = write_text
sys.argv = ["rename_shoot.py", sys.argv[1], *sys.argv[4:]]
rename_shoot.main()
"""


def t19(work):
    print("\nT19: the backup's own records are saved whole, and a list of renames that can't be read is never 'nothing was renamed'")
    w, b = world(work, "t19", groups=(4, 3, 2), shoots=("Beach", "Palms", "Dunes"))
    rec = b["records"]
    log = rec / "rename-log.json"
    code, out = rename(w, b, "--shoot", "s1", "--name", "Garcia")
    names = jread(rec / "names.json")
    check("ordinary day: a rename's records have the bytes they always had",
          code == 0 and all((rec / f).read_text(encoding="utf-8") == json.dumps(jread(rec / f), indent=1) for f in ("rename-log.json", "index.json", "groups.json", "shoots.json"))
          and (rec / "names.json").read_text(encoding="utf-8") == json.dumps(names, indent=1, ensure_ascii=False), out)
    check("... and the list of renames keeps its version before beside it", isinstance(jread(rec / "rename-log.prev.json"), dict))
    # the drive refuses a save: nothing is left empty, nothing crashes, and the next run carries on
    was = everything(w["drive"])
    code, out = snippet(w, FULL, rec, "rename-log.json", 1, "--shoot", "s2", "--name", "Lopez")
    check("a full drive at the first save: said plainly, nothing renamed, every record as it was",
          code == 2 and "so nothing was renamed" in out and "Traceback" not in out and everything(w["drive"]) == was, out)
    for name, nth, sid, new in (("rename-log.json", 2, "s2", "Lopez"), ("index.json", 1, "s3", "Kim"), ("shoots.json", 1, "s2", "Lopez two"),
                                ("groups.json", 1, "s3", "Kim two"), ("names.json", 1, "s2", "Lopez three")):
        code, out = snippet(w, FULL, rec, name, nth, "--shoot", sid, "--name", new)
        readable = [f for f in ("rename-log.json", "index.json", "groups.json", "shoots.json", "names.json") if not isinstance(jread(rec / f), dict)]
        code2, out2 = rename(w, b, "--shoot", sid, "--name", new)
        there = {p["file"] for p in jread(rec / "index.json", {}).get("photos", []) if (w["drive"] / p["file"]).is_file()} if not readable else set()
        check(f"the drive refuses save {nth} of {name} part way through: plain words, no record left empty, and the next run finishes it",
              code == 2 and "I'll finish it" in out and "Traceback" not in out + out2 and not readable and code2 == 0 and len(there) == 9
              and new.replace(" ", "") in shoot_folder(w, b, sid).name.replace(" ", ""), (readable, out, out2))
    # damaged, with a version before that matches the drive
    good = log.read_bytes()
    log.write_bytes(good[: len(good) // 2])
    ans = snip(w, "import join_shoots\nprint(json.dumps(join_shoots.half_done(sys.argv[1])))", rec)
    check("a damaged list whose version before matches the drive: never called stuck", ans in (None, "half"), ans)
    code, out = rename(w, b, "--shoot", "s1", "--name", "Garcia two")
    check("... the next rename carries on from the version before, says so, and keeps the damaged one",
          code == 0 and "carrying on from that" in out and list(rec.glob("rename-log.damaged-*")) and len(jread(log)["renames"]) >= 6, out)
    # damaged, and the version before does not know of the newest rename
    marker = w["base"] / "cut-t19"
    before = log.read_bytes()
    code, out = rename(w, b, "--shoot", "s1", "--files", "Zed", STUDIO_RENAME_CUT_FOR_TESTS=f"after-first-move|{marker}")
    (rec / "rename-log.prev.json").write_bytes(before)
    log.write_bytes(b"")
    was = everything(w["drive"])
    for label, (code, out) in (("a rename", rename(w, b, "--shoot", "s2", "--name", "X")), ("a files rename", rename(w, b, "--shoot", "s2", "--files", "X")),
                               ("a dry run", rename(w, b, "--shoot", "s2", "--name", "X", "--dry-run")), ("a join", join(w, b, "--all"))):
        check(f"a damaged list whose version before does NOT match the drive: {label} stops in plain words, nothing touched",
              code == 2 and "can't read this backup's list of renames" in out and "Traceback" not in out and everything(w["drive"]) == was, out)
    told = naming(w, b, {"names": {"s2": "X"}})
    said = json.dumps(told)
    check("the Name your shoots page says the list can't be read, never 'Nothing is lost. Press Save the names to try again'",
          told.get("stuck") is True and "can't read this backup's list of renames" in said and "Nothing is lost" not in said, told)
    ans = snip(w, "import name_shoots\nprint(json.dumps({'l': name_shoots.stuck_line(sys.argv[1])}))", rec)
    check("... as a line of its own for the page and Save", "can't read this backup's list of renames" in ans.get("l", ""), ans)
    # gone altogether, with a version before beside it
    log.unlink()                # this test's own emptied file
    code, out = rename(w, b, "--shoot", "s2", "--name", "X")
    check("a list that is gone beside its version before is not 'nothing was ever renamed' either", code == 2 and "can't read this backup's list" in out, out)
    # another record damaged: found before anything moves
    w, b = world(work, "t19-index")
    for name in ("index.json", "groups.json", "shoots.json", "names.json"):
        f = b["records"] / name
        had = f.read_bytes() if f.exists() else None
        f.write_bytes(b'{"a": ')
        was = everything(w["drive"])
        code, out = rename(w, b, "--shoot", "s1", "--name", "Garcia")
        check(f"{name} damaged: a rename stops in plain words before anything moves",
              code == 2 and "I can't read this backup's own records" in out and "Traceback" not in out and everything(w["drive"]) == was, out)
        f.write_bytes(had) if had is not None else f.unlink()
    # a photo deleted since is no reason to distrust the version before
    code, out = rename(w, b, "--shoot", "s1", "--name", "Garcia")
    next(shoot_folder(w, b, "s1").glob("*.JPG")).unlink()       # the photographer culling
    (b["records"] / "rename-log.json").write_bytes(b"")
    code, out = rename(w, b, "--shoot", "s2", "--name", "Lopez")
    check("a culled photo doesn't make the version before useless", code == 0 and "carrying on from that" in out, out)


def t20(work):
    print("\nT20: settings that can't be read stop a rename and a join, and are never saved over")
    w, b = world(work, "t20")
    sf = Path(w["env"]["STUDIO_HOME"]) / "studio.json"
    good = sf.read_bytes()
    for f in sf.parent.glob("studio.prev.json"):
        f.unlink()              # this test's own pretend settings
    sf.write_bytes(good[: len(good) // 2])
    was = everything(w["drive"])
    for label, (code, out) in (("a rename", rename(w, b, "--shoot", "s1", "--name", "Garcia")), ("a join", join(w, b, "--all"))):
        check(f"{label}: 'I can't read your settings right now', nothing moved",
              code == 2 and "I can't read your settings right now" in out and "Traceback" not in out and everything(w["drive"]) == was, out)
    ans = snip(w, "import name_shoots\nprint(json.dumps({'w': name_shoots.clashes(sys.argv[1], {'s1': 'Garcia'})}))", b["records"])
    check("Save the names says it before any job is started", "I can't read your settings" in str(ans.get("w")), ans)
    ans = snip(w, "import report_options as o\nprint(json.dumps({'n': o.set_naming(sys.argv[1], {'offered': 2}), "
                  "'d': [o.set_next_drive(sys.argv[1], {'drive': i, 'name': r['name']}) for i, r in enumerate(o.next_drives(sys.argv[1]))]}))", b["records"])
    said = [ans.get("n")] + list(ans.get("d") or [])
    check("the report's options say it and leave the file as it is",
          len(said) >= 2 and all(x and x["ok"] is False and "I can't read your settings" in x["words"] for x in said)
          and sf.read_bytes() == good[: len(good) // 2], ans)
    sf.write_bytes(good)
    code, out = rename(w, b, "--shoot", "s1", "--name", "Garcia")
    check("ordinary day: with the settings readable again the rename goes ahead", code == 0, out)


def t6(work):
    print("\nT6: the other backups are looked for on their own drive, whatever name it has today")
    w, b = world(work, "t6")
    b2 = r.a_backup(w, "CARD2", "second card", r.DAY1, (3,), ["Dunes"], w["drive"])
    ask = "import report_options as o, cards\nsys.argv[1] = os.path.realpath(sys.argv[1])\n%s\nprint(json.dumps([x['records'] for x in o.other_backups(sys.argv[1])]))"
    ans = snip(w, ask % "", b["records"])
    check("ordinary day: the other backup is offered", ans == [os.path.realpath(b2["records"])], ans)
    ans = snip(w, ask % "cards.folder_today = lambda s: None", b["records"])
    check("when its own drive is not the one plugged in there, it is not offered", ans == [], ans)
    moved = w["base"] / "drives" / "Big Kahuna 1"
    real, then = os.path.realpath(w["drive"]), os.path.realpath(b2["records"])       # as the card list spells them (a PC's temp folder has a short name too)
    os.rename(w["drive"], moved)
    recs = str(b["records"]).replace(str(w["drive"]), str(moved))
    ans = snip(w, ask % ("a, z = sys.argv[2:4]\ncards.folder_today = lambda s: s['folder'].replace(a, z)"), recs, real, os.path.realpath(moved))
    check("plugged in under another name today, it is found there", ans == [then.replace(real, os.path.realpath(moved))], repr(ans))
    os.rename(moved, w["drive"])


def n17(work):
    print("\nN17: an update never starts the report's server over while a rename waits its turn")
    w, b = world(work, "n17")
    ans = snip(w, "import serve_report, fresh\nseen = []\nreal = serve_report.subprocess.run\n"
                  "def run(*a, **k):\n    seen.append(fresh.holding()); return real(*a, **k)\nserve_report.subprocess.run = run\n"
                  "from where import locate\ns, st = locate(sys.argv[1])\nq = serve_report.Renames(sys.argv[1], st)\nb4 = fresh.holding()\n"
                  "q.ask('s1', 'Garcia'); q.ask('s2', 'Kim')\nat = fresh.holding()\nwk = q.worker\nwk.join(120)\nleft = fresh.holding()\n"
                  "q.ask('s1', 'Late')\nq.worker and q.worker.join(120)\n"
                  "print(json.dumps({'b4': b4, 'at': at, 'seen': seen, 'left': left, 'end': fresh.holding(), 'st': {k: v['state'] for k, v in q.state.items()}}))", b["records"])
    check("held from the press until the last one is done, and let go of after",
          ans.get("b4") == [] and ans.get("at") == ["renames"] and ans.get("seen") and all(x == ["renames"] for x in ans["seen"])
          and ans.get("left") == [] and ans.get("end") == [] and ans.get("st") == {"s1": "done", "s2": "done"}, ans)
    ans = snip(w, "import serve_report, fresh, time\nseen, let = [], []\nserve_report.HOLD_AGAIN = 0.05\nreal = serve_report.subprocess.run\n"
                  "old = fresh.hold.release\ndef release(self):\n    old(self); let.append(fresh.holding())\nfresh.hold.release = release\n"
                  "def run(*a, **k):\n    a0 = [h.since for h in fresh._holds.values()]; time.sleep(0.6); ('rename_shoot' in str(a[0])) and seen.append([a0, [h.since for h in fresh._holds.values()]]); return real(*a, **k)\n"
                  "serve_report.subprocess.run = run\nfrom where import locate\ns, st = locate(sys.argv[1])\nq = serve_report.Renames(sys.argv[1], st)\n"
                  "q.ask('s1', 'One'); q.ask('s2', 'Two')\nq.worker.join(120)\ntime.sleep(0.2)\n"
                  "print(json.dumps({'seen': seen, 'let': let, 'end': fresh.holding()}))", b["records"])
    check("a rename longer than a hold is believed keeps a fresh one, and there is no instant between two renames with none",
          len(ans.get("seen") or []) == 2 and all(len(x) == 2 and x[0] and x[1] and x[1][0] > x[0][0] for x in ans["seen"])
          and all(x == ["renames"] for x in ans["let"][:-1]) and ans.get("end") == [], ans)


REPORT = """
import report_page
from pathlib import Path
st = Path(sys.argv[1])
m = json.loads((st / 'manifest.json').read_text())
m.update(json.loads(sys.argv[2]))
if len(sys.argv) > 3:
    for k in list(m['files'])[:int(sys.argv[3])]:
        m['files'][k]['locked'] = True
sys.stdout.write(json.dumps({'page': report_page.build(m, st), 'names': list(m['files'])[:2]}))
"""


def report_with(w, b, more, *args):
    import html
    page = snip(w, REPORT, b["records"], json.dumps(more), *args)
    return re.sub(r"All \d+ files", "All 7 files", html.unescape(page.get("page") or json.dumps(page))).replace("Everything else in the folder, 8 files", "Everything else in the folder, 7 files")


def copylines(work):
    print("\nD6, D13, N1, T2, T29, D16, T30: the report says what was not copied, what was left out and what was set aside")
    w, b = world(work, "copylines")
    plain = report_with(w, b, {})
    check("ordinary day: 'All 7 files' and 'safe to format', and none of the new lines",
          "All 7 files, safely backed up" in plain and "safe to format when you're ready" in plain
          and not any(x in plain for x in ("class='lede untold'", "class='kept'")), plain[:300])
    empty = report_with(w, b, {"unlisted": [], "not_here": [], "left_out": [], "no_longer_on_card": {}, "set_aside": [], "recopied": [], "moved_aside": []})
    check("with every list there and empty the page is the same to the letter", empty == plain)
    p = report_with(w, b, {"unlisted": ["DCIM/101CANON"]})
    check("a folder of the card that could not be read: keep the card, the folder named, never 'All 7 files' or safe",
          "Keep the card: not everything on it could be read" in p and "I couldn't read the folder DCIM/101CANON on the card, so nothing in it was copied." in p
          and "All 7 files" not in p and "safe to format" not in p and "The 7 files" not in p, p[-600:])
    check("... with no animation and no offer of another card", "nx2" not in p.split("</style>")[-1] and '"flight"' not in p)
    p = report_with(w, b, {"unlisted": ["Edits"], "source_kind": "folder"})
    check("the same in a folder that was backed up: no card in any line",
          "Not everything in the folder could be read" in p and "I couldn't read the folder Edits inside it" in p and "Keep the card" not in p and "All 7 files" not in p, p[-600:])
    p = report_with(w, b, {"not_here": ["IMG_1.CR3", "IMG_2.CR3"], "source_kind": "folder"})
    check("photos that are only in iCloud: how many and which, never 'All 7 files'",
          "2 photos in this folder are only in iCloud, not on this computer, so they could not be copied: IMG_1.CR3, IMG_2.CR3." in p
          and "Not everything in the folder is on this computer" in p and "All 7 files" not in p, p[-600:])
    p = report_with(w, b, {"left_out": ["Best of", "Old", ".mine"], "source_kind": "folder"})
    check("folders left out of a folder's backup are named, and the headline doesn't claim all of it",
          "3 folders inside it were left out: Best of, Old, .mine." in p and "Everything else in the folder, 7 files" in p and "All 7 files" not in p, p[-600:])
    p = report_with(w, b, {"no_longer_on_card": {"DCIM/100CANON/IMG_9.CR3": {"set_aside": "set-aside/x"}}, "recopied": [{"file": "a", "copy": "dest", "set_aside": "set-aside/a"}]})
    check("a file no longer on the card, and copies kept aside",
          "1 file that would not copy is no longer on the card: DCIM/100CANON/IMG_9.CR3." in p and "2 earlier copies that did not match were kept aside" in p, p[-600:])
    p = report_with(w, b, {"set_aside": ["one"]})
    check("one copy kept aside: one of it", "1 earlier copy that did not match was kept aside" in p, p[-600:])
    p = report_with(w, b, {}, 2)
    check("photos protected in the camera are counted", "2 files were protected in your camera" in p, p[-600:])
    # one card of a shoot of several
    b2 = r.a_backup(w, "CARD2", "second card", r.DAY1, (3,), ["Dunes"], w["drive"])
    t.run("shoot_report.py", "link", b["records"], b2["records"], env=w["env"])
    page = lambda: (b["records"] / "shoot-report.html").read_text(encoding="utf-8")  # noqa: E731
    check("ordinary day: both cards are safe", "The cards are safe to format when you're ready" in page())
    mf = b2["records"] / "manifest.json"
    good = mf.read_bytes()
    m = json.loads(good)
    m["unlisted"] = ["DCIM/101CANON"]
    mf.write_text(json.dumps(m, indent=1), encoding="utf-8")
    t.run("shoot_report.py", "build", b["records"], env=w["env"])
    p = page()
    check("a card that could not all be read is not safe to format on the shoot's page either",
          "safe to format" not in p and "not everything on card 2 was copied" in p and "Not all of it was copied: keep this card" in p, p[-900:])
    mf.write_bytes(good[: len(good) // 2])
    code, out = t.run("shoot_report.py", "build", b["records"], env=w["env"])
    p = page()
    check("a card whose list of files can't be read: the page is still written, and calls no card safe",
          code == 0 and "Traceback" not in out and "safe to format" not in p and "I can&#x27;t read them right now" in p, (code, out))
    mf.write_bytes(good)


def t3(work):
    print("\nT3: a raw kind of any make is a photo on the report")
    w, b = world(work, "t3")
    ans = snip(w, "import this_computer, report_page\nprint(json.dumps(sorted(set(this_computer.MORE_RAW) - report_page.MEDIA)))")
    check("the report knows every kind on the one list", ans == [], ans)


SECOND = """
import second_copy, report_page
from pathlib import Path
st = Path(sys.argv[1])
m = json.loads((st / 'manifest.json').read_text())
m['second'] = str(Path(sys.argv[2]) / 'x')
for v in m['files'].values():
    v['second'] = {'ok': True}
m['second_layout'] = second_copy.LAYOUT_MAIN
second_copy.status = lambda *a, **k: dict({'state': 'done', 'done': 7, 'total': 7, 'name': 'Second', 'card': False, 'line': '', 'behind': '', 'catch': False, 'old': False}, **json.loads(sys.argv[3]))
sys.stdout.write(json.dumps({'page': report_page.build(m, st)}))
"""


def second(work):
    print("\nD2, D22, T1: the report says of a second copy what second_copy.status says")
    import html
    w, b = world(work, "second")
    d2 = r.new_drive(w, "Second", 1000)
    look = lambda more: html.unescape(snip(w, SECOND, b["records"], d2, json.dumps(more)).get("page", "")).split("<body>")[-1]  # noqa: E731
    p = look({})
    check("ordinary day: a copy that is made reads 'Two copies', and its button is hidden",
          "\u2713 Two copies: Big Kahuna and Second" in p and "id='sc-open' hidden" in p and "Second copy: Second" in p, p[:200])
    check("... the same while its own copier is writing the report", look({"state": "copying"}) == p)
    line = "Your second copy is no longer on Second."
    p = look({"state": "stopped", "lost": "all", "line": line})
    check("a copy that is known to be gone: its line, the button back, and no 'Two copies'",
          p.count(line) == 2 and "Two copies" not in p and "id='sc-open'>" in p and "Second copy: Second" not in p, p[-300:])


N8 = """
import first_look, report_page, name_shoots
from pathlib import Path
from where import locate
st = Path(sys.argv[1]); root = locate(st)[0]
picks = json.loads((st / 'sneak-peeks.json').read_text())['picks']
by = first_look.peeks_by_shoot(st)
idx = {p['original'] for p in json.loads((st / 'index.json').read_text())['photos']}
print(json.dumps({'by': {k: [(st / 'sneak-peeks' / n).read_text() for n in v] for k, v in by.items()}, 'names': by,
  'report': [p.read_text() for p, _ in report_page.sneak_peeks(st)[0]], 'fall': [u for u in report_page.fall_pictures(st) if u.startswith('sneak')],
  'files': [(root / p['file']).is_file() for p in picks],
  'namer': [p.read_text() for s in json.loads((st / 'shoots.json').read_text())['shoots'] for p in name_shoots.shoot_pics(st, s, {})]}))
"""


def picks_made(b, own=()):
    """Pretend first-look pictures: each holds the camera's own name of the photo it is of ("s1 IMG_4471")."""
    st = b["records"]
    folders = {s["folder"]: s["id"] for s in jread(st / "shoots.json")["shoots"]}
    picks = []
    for p in jread(st / "index.json")["photos"]:
        sid = folders.get(Path(p["file"]).parts[0])
        if sid:
            picks.append({"shoot": sid, "file": p["file"]})
            d = st / "sneak-peeks" / (sid if sid in own else "")
            d.mkdir(parents=True, exist_ok=True)
            (d / (Path(p["file"]).stem + ".jpg")).write_text(f"{sid} {Path(p['original']).stem}")
    jwrite(st / "sneak-peeks.json", {"picks": picks})
    return {s: [f"{s} {Path(p['file']).stem}" for p in picks if p["shoot"] == s] for s in folders.values()}


def n8(work):
    print("\nN8: a first-look picture is found, and carried along, wherever it is kept")
    w, b = world(work, "n8")
    want = picks_made(b, own=("s2",))
    got = snip(w, N8, b["records"])
    check("a shoot whose pictures are in a folder of its own: the report, its animation and Name your shoots find them",
          got.get("by") == want and sorted(got["report"]) == sorted(sum(want.values(), [])) and len(got["fall"]) == 7
          and all("sneak-peeks/s2/" in u for u in got["fall"][4:]) and got["namer"] == want["s1"][:3] + want["s2"][:3], got)
    code, out = rename(w, b, "--shoot", "s2", "--files", "Lopez")
    code2, out2 = rename(w, b, "--shoot", "s1", "--files", "Lopez")
    got = snip(w, N8, b["records"])
    check("both shoots' files renamed to the same name: each still shows its own pictures",
          code == code2 == 0 and got.get("by") == want and all(got["files"]) and got["names"]["s2"][0].startswith("s2/"), (out, out2, got))
    code, out = join(w, b, "--all")
    got = snip(w, N8, b["records"])
    check("then joined into one shoot: every picture is still found, each once, and the photos are where the picks say",
          code == 0 and sorted(got.get("by", {}).get("s1", [])) == sorted(sum(want.values(), [])) and all(got["files"]), (out, got))
    # the new name is taken in the shared folder
    w, b = world(work, "n8-taken")
    want = picks_made(b)
    for sid in ("s1", "s2"):
        code, out = rename(w, b, "--shoot", sid, "--files", "Same")
    got = snip(w, N8, b["records"])
    check("two shoots whose files take the same name: no shoot shows the other's photo", got.get("by") == want, got)
    w, b = world(work, "n8-plain")
    want = picks_made(b)
    code, out = rename(w, b, "--shoot", "s1", "--files", "Beach")
    st = b["records"] / "sneak-peeks"
    check("ordinary day: the pictures stay in the one folder, under the photos' new names",
          code == 0 and sorted(p.name for p in st.iterdir()) == ["Beach_0001.jpg", "Beach_0002.jpg", "Beach_0003.jpg", "Beach_0004.jpg", "IMG_4475.jpg", "IMG_4476.jpg", "IMG_4477.jpg"],
          sorted(p.name for p in st.iterdir()))


def n42(work):
    print("\nN42: the editing queue is changed in one step, under its own lock")
    w, b = world(work, "n42")
    code = ("import edit_queue, rename_shoot, join_shoots\nfrom pathlib import Path\ncalls = []\n"
            "def update(change, **k):\n    q = edit_queue.load(); got = change(q); calls.append(got is None)\n"
            "    if got is None: edit_queue.save(q)\n"
            "edit_queue.update = update\nsaves = []\nreal = edit_queue.save\nedit_queue.save = lambda q: (saves.append(1), real(q))\n"
            "st = Path(sys.argv[1]).resolve(); root = Path(sys.argv[2]).resolve()\n"
            "a = rename_shoot.update_queue(root, st, 's1', 'New name', Path('New folder'))\n"
            "z = rename_shoot.update_queue(root, st, 'nobody', 'x', Path('x'))\n"
            "j = join_shoots.update_queue(root, st, {'ids': ['s1', 's2'], 'kept': 's1', 'name': 'Both', 'final': 'Both'})\n"
            "q = edit_queue.load()\n"
            "def busy(change, **k): raise OSError('in use')\nedit_queue.update = busy\n"
            "print(json.dumps({'a': [a, z, j], 'calls': calls, 'saves': len(saves), 'rows': [(x['shoot'], x['name']) for x in q['shoots']], 'joined': len(q.get('joined', [])),"
            " 'busy': [rename_shoot.update_queue(root, st, 's1', 'x', Path('x')), join_shoots.update_queue(root, st, {'ids': ['s1', 's2'], 'kept': 's1', 'name': 'B', 'final': 'B'})]}))")
    ans = snip(w, code, b["records"], w["drive"])
    check("a rename and a join change the list through edit_queue.update, once each; no change saves nothing",
          ans.get("a") == [True, True, True] and ans.get("calls") == [True, False, True] and ans.get("saves") == 2
          and ans.get("rows") == [["s1", "Both"]] and ans.get("joined") == 1, ans)
    check("a list that is in use is not told: False, so it is told later (N16)", ans.get("busy") == [False, False], ans)


FAKE = """
import serve_report, second_copy, io, http
from types import SimpleNamespace as NS
from pathlib import Path
sys.stderr = io.StringIO()
row = {'path': sys.argv[2], 'name': 'LEXAR', 'free': '1.0 TB free'}
row.update(json.loads(sys.argv[3]))
second_copy.offered_drives = lambda st: [dict(row)]
ran = []
def run(cmd, **k):
    ran.append([str(x) for x in cmd]); return NS(stdout=json.dumps({'state': 'ready'}), stderr='', returncode=0)
serve_report.subprocess.run = run
serve_report.this_computer.popen_detached = lambda cmd, **k: (ran.append([str(x) for x in cmd]), NS(wait=lambda: 0))[1]
said = []
def ask(body):
    raw = json.dumps(body).encode()
    h = NS(studio=sys.argv[1], headers={'Content-Length': str(len(raw))}, rfile=io.BytesIO(raw), answer=lambda j, code=200: said.append([int(code), j]))
    serve_report.Handler.second_copy(h, '/second-copy')
h = NS(studio=sys.argv[1], answer=lambda j, code=200: said.append([int(code), j]))
serve_report.Handler.second(h, NS(path='/second-drives'))
ask({'drive': 0, 'name': 'LEXAR', 'always': False})
n = len(ran)
ask({'drive': 0, 'name': 'LEXAR', 'always': False, 'asked': True})
print(json.dumps({'said': said, 'before': n, 'ran': ran}))
"""


def d5(work):
    print("\nD5: a drive in a card reader gets one plain line, and the press on it is their yes")
    w, b = world(work, "d5")
    d2 = r.new_drive(w, "LEXAR", 1000)
    a = snip(w, FAKE, b["records"], d2, json.dumps({"confirm": True}))
    said = a.get("said") or [[0, {}]] * 3
    row = (said[0][1].get("drives") or [{}])[0]
    check("the page is told which drive it is about, in plain words, with no path",
          row.get("confirm") is True and row.get("line") == "LEXAR is in a card reader. Use it for your second copy only if it is a drive you never format."
          and str(d2) not in json.dumps(said), a)
    check("without their yes nothing is asked of the copier, and the line is the answer", said[1][1].get("ok") is False and said[1][1].get("words") == row.get("line") and a.get("before") == 0, a)
    check("with it, the copier is told they were asked", said[2][1].get("ok") is True and len(a["ran"]) == 2 and all("--asked" in c for c in a["ran"]), a)
    a = snip(w, FAKE, b["records"], d2, "{}")
    check("ordinary day: a drive that is not in a reader answers and starts exactly as before",
          a["said"][0][1] == {"drives": [{"i": 0, "name": "LEXAR", "free": "1.0 TB free"}]} and a["said"][1][1].get("ok") is True
          and all("--asked" not in c for c in a["ran"]), a)


# ---------------------------------------------------------------- what the two reviews found (Dec 23), one part each

def review_d10(work):
    print("\nReview, D10: the one-card report never calls a card safe whose copy never finished")
    w, b = world(work, "rv-d10", groups=(4,), shoots=("Ceremony",))
    st, good = b["records"], jread(b["records"] / "manifest.json")
    t.run("report_page.py", st, env=w["env"])
    check("ordinary day: a finished backup's report still says safe to format", "safe to format when you're ready" in (st / "report.html").read_text(encoding="utf-8"))
    w2, b2 = world(work, "rv-d10-two", groups=(2,), shoots=("Dinner",))
    for what, m in (("cut off part way", {k: v for k, v in good.items() if k != "finished"}), ("with nothing in its list of files", dict(good, files={}))):
        jwrite(st / "manifest.json", m)
        code, out = snippet(w, "import report_page, shoot_report\nfrom pathlib import Path\nst = Path(sys.argv[1])\nm = json.loads((st / 'manifest.json').read_text())\n"
                               "print('PAGES ' + json.dumps([report_page.build(m, st), report_page.build(m, st, card={'n': 2, 'of': 2, 'shoot': 'X'}), shoot_report.facts(st)['all_good']]))", st)
        pages = json.loads(next((x for x in out.splitlines() if x.startswith("PAGES ")), "PAGES [null, null, null]")[6:])
        pages[:2] = [re.sub(r"(?s)<style>.*?</style>", "", p or "") for p in pages[:2]]
        check(f"a backup {what}: its report and its card in a shoot's page say Not finished and keep the card, never verified or safe to format",
              all(p and "Not finished <span" in p and "Keep the card for now" in p and "safely backed up" not in p and "safe to format" not in p for p in pages[:2])
              and pages[2] is False, out[-600:] if not pages[0] else [re.findall(r"<h1.*?</h1>", p) for p in pages[:2]] + pages[2:])


JOIN_CUTS = ("after-log", "moves:2", "before-take-down", "before-name", "after-name", "before-records")


def review_t18(work):
    print("\nReview, T18 and D12: a photo deleted or edited while a join waits, wherever the join was cut off")
    for cut in JOIN_CUTS:
        for hurt in ("deleted", "edited"):
            w, b = world(work, f"rv-{cut.replace(':', '')}-{hurt}")
            st, second = b["records"], r.new_drive(w, "Second", 1000)
            join(w, b, "--shoots", "s1", "s2", "--name", "Garcia", STUDIO_JOIN_CUT_FOR_TESTS=cut)
            photo = next(d / "IMG_4472.JPG" for d in w["drive"].iterdir() if not d.name.startswith(".") and (d / "IMG_4472.JPG").is_file())
            photo.unlink() if hurt == "deleted" else photo.write_bytes(photo.read_bytes() + b"their own edit")
            code, out = join(w, b, "--finish")
            e, now = last_join(b), on_drive(w["drive"])
            left = 6 if hurt == "deleted" else 7
            code2, ans = second_ready(w, b, second)
            idx = [p["file"] for p in jread(st / "index.json")["photos"]]
            check(f"cut at {cut}, a photo {hurt}: the finish ends clean (exit 0), says so, every other photo is joined and on record, a second copy is not refused",
                  code == 0 and e.get("finished") and not e.get("problems") and list(now) == ["Garcia_06-04-26"] and len(now["Garcia_06-04-26"]) == left
                  and sum(1 for f in idx if (w["drive"] / f).is_file()) == left and code2 == 0 and ans.get("ok") is True
                  and ("no longer in its folder" if hurt == "deleted" else "1 file had been saved again since the backup") in out, (out[-500:], now, ans))
    # the folder waiting as "(joining)" because something of theirs was in the way, and a photo culled from it there
    w, b = world(work, "rv-waiting")
    join(w, b, "--all", STUDIO_JOIN_CUT_FOR_TESTS="before-take-down")
    beach = w["drive"] / "Beach_06-04-26"
    (beach / "notes.txt").write_text("mine")
    code, out = join(w, b, "--finish")
    waiting = next((d for d in w["drive"].iterdir() if d.name.endswith("(joining)")), None)
    (waiting / "IMG_4476.JPG").unlink()
    (beach / "notes.txt").unlink()
    code2, out2 = join(w, b, "--finish")
    check("a joined shoot waiting in its (joining) folder, a photo culled from it there: the next finish completes it", code == 1 and code2 == 0
          and list(on_drive(w["drive"])) == ["Beach_06-04-26"] and len(on_drive(w["drive"])["Beach_06-04-26"]) == 6, (out, out2))
    # never a guess: part of a shoot already moved, then the REST of it taken elsewhere by hand is not "deleted"
    w, b = world(work, "rv-rest-away")
    join(w, b, "--all", "--name", "Garcia", STUDIO_JOIN_CUT_FOR_TESTS="moves:2")
    beach = w["drive"] / "Beach_06-04-26"
    beach.rename(beach.with_name("Beach somewhere else"))
    code, out = join(w, b, "--finish")
    check("half a shoot moved and its old folder then renamed by hand: the join stops, and nothing is called deleted",
          code == 1 and "missing" in out and not last_join(b).get("gone") and len(on_drive(w["drive"])["Beach somewhere else"]) == 2, out)


def review_d12_join(work):
    print("\nReview, D12: a join's failed check is said every time, and settled where the file is now")
    for what in ("damaged", "edited"):
        w, b = world(work, f"rv-look-{what}")
        join(w, b, "--shoots", "s1", "s2", "--name", "Garcia", STUDIO_JOIN_CUT_FOR_TESTS="before-records", STUDIO_JOIN_NO_IDENT_FOR_TESTS="1")
        photo = w["drive"] / "Garcia_06-04-26" / "IMG_4472.JPG"
        was, times = damage_quietly(photo)
        code, out = join(w, b, "--finish")
        code2, out2 = join(w, b, "--finish")
        check(f"({what}) a file that does not match ends the finish with exit 1, and every later --finish says which file, never nothing",
              code == code2 == 1 and last_join(b)["problems"] and "STILL NEEDS A LOOK" in out2 and "1 file" in out2 and "IMG_4472.JPG" in out2, (out, out2))
        code, out = rename(w, b, "--shoot", "s1", "--name", "Zed")
        photo = w["drive"] / "Zed_06-04-26" / "IMG_4472.JPG"
        check(f"({what}) a later rename goes ahead and says it too", code == 0 and photo.is_file() and "STILL NEEDS A LOOK" in out, out)
        if what == "damaged":
            photo.write_bytes(was)
            os.utime(photo, ns=times)
        else:
            photo.write_bytes(was + b"their own edit")
        code, out = join(w, b, "--finish")
        row = next(x for x in jread(Path(w["env"]["STUDIO_HOME"]) / "queue.json")["shoots"] if x.get("shoot") == "s1")
        check(f"({what}) put right after the shoot was renamed on: found where it is now, cleared, and the queue keeps the newer name",
              code == 0 and "checks out now" in out and not last_join(b)["problems"] and row["name"] == "Zed" and row["folder"].endswith("Zed_06-04-26"), (out, row))


def review_t35(work):
    print("\nReview, T35: a photo dragged into a folder of the old name never leaves the rest of the shoot out of the records")
    for what in ("with", "without"):
        w, b = world(work, f"rv-t35-{what}")
        code, out = rename(w, b, "--shoot", "s1", "--name", "Garcia", STUDIO_RENAME_CUT_FOR_TESTS=f"after-first-move|{w['base'] / 'm'}")
        if what == "without":
            drop_idents(b)
        old, new = w["drive"] / "Beach_06-04-26", w["drive"] / "Garcia_06-04-26"
        old.mkdir()
        (new / "IMG_4472.JPG").rename(old / "IMG_4472.JPG")
        code, out = rename(w, b, "--shoot", "s2", "--name", "Kim")
        idx = [p["file"] for p in jread(b["records"] / "index.json")["photos"]]
        check(f"the finish ({what} identities in the log) knows the shoot moved: its three photos are on record where they are, the dragged one untouched",
              code == 0 and "already another folder" not in out and sum(1 for f in idx if f.startswith("Garcia_06-04-26/") and (w["drive"] / f).is_file()) == 3
              and (old / "IMG_4472.JPG").is_file(), (out, idx))
        code, out = rename(w, b, "--shoot", "s1", "--name", "Zed")
        check("... and the next rename takes those three along", code == 0 and len(on_drive(w["drive"]).get("Zed_06-04-26", [])) == 3 and not new.exists(), out)
    # the same card backed up twice: another backup's folder holds the very same photos, and is still never taken for this one's
    w, b = world(work, "rv-t35-twice")
    code, out = rename(w, b, "--shoot", "s1", "--name", "Garcia", STUDIO_RENAME_CUT_FOR_TESTS=f"after-first-move|{w['base'] / 'm'}")
    drop_idents(b)
    old, new = w["drive"] / "Beach_06-04-26", w["drive"] / "Garcia_06-04-26"
    log = jread(b["records"] / "rename-log.json")
    for m in log["renames"][-1]["moves"]:
        m.pop("moved", None)
    jwrite(b["records"] / "rename-log.json", log)
    new.rename(old)
    shutil.copytree(old, new)
    code, out = rename(w, b, "--shoot", "s2", "--name", "Kim")
    idx = [p["file"] for p in jread(b["records"] / "index.json")["photos"]]
    check("a folder of the new name with copies of every photo, the shoot whole under its old name: the shoot keeps its own folder",
          code == 0 and "already another folder" in out and sum(1 for f in idx if f.startswith("Beach_06-04-26/")) == 4, (out, idx))


def review_pages(work):
    print("\nReview, D12 and T19: Your backups and Name your shoots after an old failed check, and after a log that was in use")
    w, b = world(work, "rv-pages")
    rename(w, b, "--shoot", "s1", "--name", "Kaia", STUDIO_RENAME_CUT_FOR_TESTS=f"after-first-move|{w['base'] / 'm'}")
    drop_idents(b)
    damage_quietly(w["drive"] / "Kaia_06-04-26" / "IMG_4473.JPG")
    rename(w, b, "--shoot", "s1", "--name", "Kaia")
    code, out = snippet(w, """
import backups_page, edit_queue, name_shoots
from pathlib import Path
st = Path(sys.argv[1])
row = next(x for x in edit_queue.load()['shoots'] if x.get('shoot') == 's2')
print(backups_page.rename({'id': row['id'], 'name': 'Lee family'}))
for i in range(200):
    s = backups_page.rename_status(row['id'])
    if s['state'] != 'working': break
    time.sleep(.2)
print('GOT ' + json.dumps([s, name_shoots.facts(st)['job'], json.loads((st / 'shoots.json').read_text())['shoots'][1]['folder']]))
""", b["records"])
    got = json.loads(next((x for x in out.splitlines() if x.startswith("GOT ")), "GOT [{}, {}, null]")[4:])
    check("a rename that worked is said to have worked on Your backups, though another shoot's old check still stands",
          got[2] == "Lee family_06-04-26" and got[0].get("state") == "done", (out,))
    check("... and the Name your shoots page still shows the standing line, never All set", got[1].get("state") == "problem" and "could not be matched" in got[1].get("line", ""), got[1])
    if os.name == "nt" or not hasattr(os, "geteuid") or os.geteuid() == 0:
        return
    w, b = world(work, "rv-in-use")
    rename(w, b, "--shoot", "s1", "--name", "Kaia")
    code, out = snippet(w, """
import name_shoots
from pathlib import Path
st = Path(sys.argv[1]); out = []
(st / 'join-log.json').write_text('{"joins": []}')
for name in ('rename-log.json', 'join-log.json'):
    log = st / name
    name_shoots._HALF.clear()
    mode = log.stat().st_mode
    log.chmod(0)
    held = name_shoots.half_done(st)
    log.chmod(mode)
    out.append([held, name_shoots.half_done(st), name_shoots.facts(st)['stuck']])
print('GOT ' + json.dumps(out))
""", b["records"])
    got = json.loads(next((x for x in out.splitlines() if x.startswith("GOT ")), "GOT []")[4:])
    check("a log that could not be opened for a moment is 'stuck' only for that moment, never remembered", got == [["stuck", None, False]] * 2, out)


def review_t37(work):
    print("\nReview, T37: another backup's cut-off join, in the same place on the drive, never stops this one's")
    w, b = world(work, "rv-two-backups")
    b2 = r.a_backup(w, "CARD2", "second card", "2026-06-09", (3, 3), ["Dunes", "Cliffs"], w["drive"])
    join(w, b, "--shoots", "s1", "s2", STUDIO_JOIN_CUT_FOR_TESTS="moves:2")
    held = on_drive(w["drive"])["Beach_06-04-26 (joining)"]
    code, out = join(w, b2, "--all", "--name", "Mini", "--dry-run")
    code2, out2 = join(w, b2, "--all", "--name", "Mini")
    now = on_drive(w["drive"])
    check("the second backup's join is planned and made, and the first one's gathering folder is untouched",
          code == code2 == 0 and "  Joined." in out2 and any(k.startswith("Mini") and len(v) == 6 for k, v in now.items()) and now["Beach_06-04-26 (joining)"] == held, (out, out2))
    code, out = join(w, b, "--finish")
    check("... and the first one still finishes afterwards", code == 0 and "7 of 7 files checked" in out, out)
    # a gathering folder no log claims is still never planned over
    w, b = world(work, "rv-nobodys")
    join(w, b, "--shoots", "s1", "s2", STUDIO_JOIN_CUT_FOR_TESTS="moves:2")
    for n in ("join-log.json", "join-log.prev.json"):
        (b["records"] / n).unlink(missing_ok=True)
    before = on_drive(w["drive"])
    code, out = join(w, b, "--all")
    check("a gathering folder that no readable log claims still stops a new join (exit 2), nothing changed", code == 2 and "an earlier join was cut off part way" in out and on_drive(w["drive"]) == before, out)


HELD = """
import this_computer, rename_shoot
from pathlib import Path
real = this_computer.rename
def held(a, b, *k, **kw):
    if Path(a).name.startswith('Beach_'):
        e = PermissionError(13, 'used by another process'); e.winerror = 32
        raise this_computer.HeldOpen(str(a), str(b), e)
    return real(a, b, *k, **kw)
this_computer.rename = held
sys.argv = ['rename_shoot.py', sys.argv[1], '--shoot', 's1', '--name', 'Kaia']
rename_shoot.main()
"""


def review_t36(work):
    print("\nReview, T36: --finish after a rename that was refused never sounds as if it was done")
    w, b = world(work, "rv-t36")
    code, out = join(w, b, "--finish")
    check("ordinary day: --finish with nothing waiting says so, exit 0", code == 0 and out.strip() == "No join is waiting to be finished.", out)
    code, out = snippet(w, HELD, b["records"])
    code2, out2 = join(w, b, "--finish")
    check("something had the folder open; --finish afterwards says that rename was not done (exit 1), and the folder is as it was",
          code == 1 and code2 == 1 and "STOP: The last rename of Beach (Kaia) was not done" in out2 and "No join is waiting" not in out2 and "/" not in out2
          and "Beach_06-04-26" in on_drive(w["drive"]), (out, out2))
    code, out = rename(w, b, "--shoot", "s1", "--name", "Kaia")
    code2, out2 = join(w, b, "--finish")
    check("the same rename asked for again is done, and --finish is back to nothing waiting", code == code2 == 0 and "Kaia_06-04-26" in on_drive(w["drive"]) and "No join is waiting" in out2, (out, out2))
    w, b = world(work, "rv-t36-joined")
    snippet(w, HELD, b["records"])
    code, out = join(w, b, "--all", "--name", "Party")
    code2, out2 = join(w, b, "--finish")
    check("a join made after the refused rename came after it: --finish has nothing to say about that rename", code == code2 == 0 and "No join is waiting" in out2, (out, out2))


def review_t19(work):
    print("\nReview, T19: a join whose notes can't be saved stops in plain words, and the next run finishes it")
    for n in (1, 2, 3, 5):
        w, b = world(work, f"rv-t19-{n}")
        code, out = snippet(w, """
import join_shoots
real, seen, at = join_shoots.write_json, [0], int(sys.argv[2])
def save(path, obj):
    seen[0] += 1
    if seen[0] >= at:
        raise OSError(28, 'No space left on device')
    return real(path, obj)
join_shoots.write_json = save
sys.argv = ['join_shoots.py', sys.argv[1], '--shoots', 's1', 's2', '--name', 'Garcia']
join_shoots.main()
""", b["records"], n)
        check(f"the drive takes no save from the {n}. on (full, or pulled): a STOP line, exit {2 if n == 1 else 1}, no Python error",
              code == (2 if n == 1 else 1) and "STOP: " in out and "couldn't save my notes" in out and "Traceback" not in out, out)
        code, out = join(w, b, "--shoots", "s1", "s2", "--name", "Garcia")
        check("... and the same command then finishes with every photo", code == 0 and [len(v) for v in on_drive(w["drive"]).values()] == [7], (out, on_drive(w["drive"])))


def review_n8(work):
    print("\nReview, N8: two shoots whose files take one name each keep their pictures, by the clips lane's rule too")
    for own in ((), ("s2",)):
        w, b = world(work, f"rv-n8-{len(own)}")
        want = picks_made(b, own=own)
        for sid in ("s2", "s1") if own else ("s1", "s2"):
            rename(w, b, "--shoot", sid, "--files", "Lopez")
        code, out = snippet(w, """
from pathlib import Path
from sneak_peeks import preview_path        # the clips lane's own rule
st = Path(sys.argv[1]); by = {}
for p in json.loads((st / 'sneak-peeks.json').read_text())['picks']:
    f = preview_path(st, p['shoot'], p['file'])
    by.setdefault(p['shoot'], []).append(f.read_text() if f.is_file() else None)
print('GOT ' + json.dumps(by))
""", b["records"])
        got = json.loads(next((x for x in out.splitlines() if x.startswith("GOT ")), "GOT {}")[4:])
        check(f"every picture is found and is its own shoot's ({'one shoot had a folder of its own' if own else 'all in the shared folder'} before)", got == want, (got, want, out[-300:]))


# ---------------------------------------------------------------- the areas joined (Dec 23): both sides' real code, nothing played

def to_the_look(w, name, groups, shoots, spoil=None, card=None):
    """night.py's own first half: copied and checked, up to the look; the shoots are then written down. spoil(card)
    first does something to the pretend card. Returns (the card, the day folder, the night command)."""
    card = card or w["base"] / name.upper().replace(" ", "")
    t.make_card(card, groups=groups)
    if spoil:
        spoil(card)
    night = ["night.py", "--source", card, "--name", name, "--date", r.DAY1, "--no-peeks"]
    code, out = t.run(*night, env=w["env"])
    session = w["drive"] / f"{r.DAY1} {name}"
    rows = jread(session / "_studio" / "groups.json", {"groups": []})["groups"]
    check(f"(the pretend backup '{name}' is copied and waits for the look)", code == 4 and len(rows) == len(shoots), out)
    jwrite(session / "_studio" / "shoots.json", {"decided_by": "test", "shoots": [
        {"id": f"s{i}", "suggested": n, "groups": [g["id"]], "photos": g.get("count", 0), "recap": "Test.", "why": "test"}
        for i, (g, n) in enumerate(zip(rows, shoots), 1)]})
    return card, session, night


def page_of(records, name="report.html"):
    import html
    return html.unescape((Path(records) / name).read_text(encoding="utf-8")).split("<body", 1)[-1]


PAGE_FACTS = "import name_shoots\nfrom pathlib import Path\nd = name_shoots.facts(Path(sys.argv[1]))\nprint(json.dumps({'safe': d['safe'], 'line': d['safe_line']}))"


def j_unread(work):
    print("\nJoined, D6 (the copy's real list): a folder of the card that would not list is on the report, and nowhere is the card safe")
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        return print("  SKIP: run as an administrator, a folder can't be closed to this test")
    if os.name == "nt":
        return print("  SKIP: a PC lists a folder whatever its permissions say, so no folder here can be closed to this test")
    w, b = world(work, "j-unread")
    ans = snip(w, PAGE_FACTS, b["records"])
    check("ordinary day: Name your shoots says every photo is checked and safe, and to format", ans.get("safe") is True
          and ans.get("line") == "✓ Every photo is checked and safe on Big Kahuna. It's safe to format your card.", ans)
    shut = []

    def spoil(card):
        d = card / "DCIM" / "101CANON"
        d.mkdir()
        (d / "IMG_9001.JPG").write_bytes((card / "DCIM" / "100CANON" / "IMG_4471.JPG").read_bytes())
        (d / "IMG_9002.3FR").write_bytes(b"x" * 900)
        os.chmod(d, 0)
        shut.append(d)
    try:
        card, session, night = to_the_look(w, "unread", (3,), ["Dunes"], spoil)
        code, out = t.run(*night, env=w["env"])
    finally:
        for d in shut:
            os.chmod(d, 0o755)
    rec = w["drive"] / ".studio" / f"{r.DAY1} unread"
    p = page_of(rec)
    check("the report names the folder and says keep the card; never 'All N files' or safe to format", code == 0
          and jread(rec / "manifest.json").get("unlisted") == ["DCIM/101CANON"]
          and "I couldn't read the folder DCIM/101CANON on the card, so nothing in it was copied." in p
          and "Keep the card: not everything on it could be read" in p and not re.search(r"All \d+ files", p) and "safe to format" not in p, (code, out[-400:], p[:900]))
    ans = snip(w, PAGE_FACTS, rec)
    check("Name your shoots says so too, and never 'safe to format'", ans.get("safe") is False
          and ans.get("line") == "Keep the card: not everything on it could be read.", ans)


def j_kinds(work):
    print("\nJoined, T3 (the sorter's real list of kinds): a raw file the Assistant can't show is not called 'not a photo'")
    w = r.new_world(work, "j-kinds")
    w["drive"] = r.new_drive(w, "Big Kahuna", 2000)
    t.run("studio_file.py", "set", "--drive", w["drive"], "--offered", "1", env=w["env"])
    def spoil(card):
        (card / "DCIM" / "100CANON" / "NOTES.PDF").write_bytes(b"%PDF pretend")
        (card / "DCIM" / "100CANON" / "CLIP.MXF").write_bytes(b"x" * 900)
    card, session, night = to_the_look(w, "kinds", (3,), ["Dunes"], spoil)
    log = session / "_studio"
    code, out = t.run(*night, env=w["env"])
    rec = w["drive"] / ".studio" / f"{r.DAY1} kinds"
    p = page_of(rec)
    odd = snip(w, "import sort\nprint(json.dumps(sort.unknown_kinds(['a/NOTES.PDF', 'a/CLIP.MXF', 'a/M01.CTG'])))")
    check("(the sorter's list knows the clip's kind and not the PDF's)", odd == ["a/CLIP.MXF"], odd)
    check("the clip is said to be of a kind the Assistant can't show; the PDF is still not a photo", code == 0
          and "1 file of a kind the Assistant can't show (.mxf) was copied and checked" in p
          and "1 file on the card that isn't a photo or a video clip (pdf)" in p, (out[-300:], re.findall(r"<p>[^<]*file[^<]*</p>", p)))


CUT_SETTLE = """
import settle, this_computer
this_computer.rename = lambda *a, **k: os._exit(9)
sys.argv = ['settle.py', sys.argv[1]]
settle.main()
"""


def j_settle(work):
    print("\nJoined, T24 (the real settle): copies found changed when the shoots were put away")
    w = r.new_world(work, "j-settle")
    w["env"]["STUDIO_IDEAS_POPUP_FOR_TESTS"] = "off"
    w["drive"] = r.new_drive(w, "Big Kahuna", 2000)
    t.run("studio_file.py", "set", "--drive", w["drive"], "--offered", "1", env=w["env"])
    def cut(name):
        card, session, night = to_the_look(w, name, (4,), [name.title()])
        a = t.run("sort.py", session, env=w["env"])
        for s in ("first_look.py", "report_page.py"):
            t.run(s, session, env=w["env"])
        code, out = snippet(w, CUT_SETTLE, session)
        check("(sorted, its report written, and the settle cut off before its first move)", a[0] == 0 and code == 9
              and "safe to format" in page_of(session / "_studio"), (a, code, out))
        shoot = next(d for d in session.iterdir() if d.is_dir() and d.name != "_studio")
        return session, shoot, w["drive"] / ".studio" / session.name
    session, shoot, rec = cut("edited")
    (shoot / "IMG_4472.JPG").unlink()
    code, out = t.run("settle.py", session, env=w["env"])
    t.run("report_page.py", rec, env=w["env"])
    p = page_of(rec)
    # (changed by the review's B1: this used to stay "safe to format"; the settle still finishes)
    check("one not there any more after the cut-off: the settle finishes, and the report says to keep the card and names it", code == 0
          and (rec / "settled.json").exists() and "safe to format" not in p and "safely backed up" not in p
          and "1 file from this backup is no longer on your drive: IMG_4472.JPG. Keep the card as it is." in p, (out, p[-900:]))
    session, shoot, rec = cut("hurt")
    bad = shoot / "IMG_4472.JPG"
    bad.write_bytes(b"")
    code, out = t.run("settle.py", session, env=w["env"])
    check("(one empty file: the settle ends 1, and the report on disk was written before it)", code == 1 and "Keep the card as it is" in out and "safe to format" in page_of(rec), out)
    srv, base = r.serve(w, rec)
    try:
        import html
        got = html.unescape(r.get(base, "/report.html")[1]).split("<body", 1)[-1]
    finally:
        srv.terminate()
        srv.wait(timeout=20)
    line = "1 photo or video clip on your drive no longer matches what came off the card, and may be damaged. Keep the card as it is, and tell the Assistant."
    check("opened through its server, the report says it: never 'safely backed up', never 'safe to format', no animation, no next card",
          line in got and "safely backed up" not in got and "safe to format" not in got and '"flight"' not in got and "Back up the next card" not in got
          and "Keep the card for now" in got, got[:1200])
    ans = snip(w, PAGE_FACTS, rec)
    check("Name your shoots says the same line", ans == {"safe": False, "line": line}, ans)
    ans = snip(w, "import shoot_report\nfrom pathlib import Path\nf = shoot_report.facts(Path(sys.argv[1]))\nprint(json.dumps([f['all_good'], f['problems']]))", rec)
    check("and it is not a good card on the page of a shoot of several cards", ans == [False, [line]], ans)
    bad = w["drive"] / shoot.name / "IMG_4472.JPG"
    bad.write_bytes((w["base"] / "HURT" / "DCIM" / "100CANON" / "IMG_4472.JPG").read_bytes())
    code, out = t.run("settle.py", rec, env=w["env"])
    t.run("report_page.py", rec, env=w["env"])
    check("put right, the settle finishes and the report is an ordinary one again", code == 0 and "safe to format when you're ready" in page_of(rec)
          and "may be damaged" not in page_of(rec), out)


PRESSED = """
import serve_report
from pathlib import Path
R = serve_report.Renames(sys.argv[1], Path(sys.argv[1]))
kind = sys.argv[2]
R.ask('s1', 'Garcia', kind)
key = R.key(kind, 's1')
for i in range(900):
    if R.state[key]['state'] in ('done', 'problem'):
        break
    time.sleep(.1)
R.worker.join(60)
print(json.dumps(R.state[key]))
"""
EVERYWHERE = """
import html, re
import backup_job, backup_popup, backups_page, eject_card, home_base, name_shoots, second_copy, settle, shoot_report
from where import locate
root, st = locate(sys.argv[1])
row = backups_page.data()['rows']
m = json.loads((st / 'manifest.json').read_text(encoding='utf-8'))
print(json.dumps({'one': settle.keep_card(st)['line'] if hasattr(settle, 'keep_card') else backup_job.damaged_in(st), 'job': backup_job.damaged_in(st), 'rows': [x['checked'] for x in row], 'recent': [x['checked'] for x in backup_popup.recent_backups()],
                  'names': name_shoots.facts(st)['safe'], 'shoot': shoot_report.facts(st)['all_good'], 'eject': eject_card.backed_up(sys.argv[2])}))
"""
KEPT_EVERYWHERE = {"rows": [False], "recent": [False], "names": False, "shoot": False, "eject": False}
FINE_EVERYWHERE = {"one": "", "job": "", "rows": [True], "recent": [True], "names": True, "shoot": True, "eject": True}


def everywhere(w, b):
    d = snip(w, EVERYWHERE, b["records"], b["card"])
    if isinstance(d, dict) and len(d.get("rows") or []) > 1:      # (two shoots of one backup are two rows with one answer)
        d["rows"] = [all(d["rows"])] if len(set(d["rows"])) == 1 else d["rows"]
    return d


def found_damaged(work):
    print("\nR1, R3. A photo found damaged by a rename or a join: no page calls the card safe until it is copied afresh")
    for kind in ("folder", "join"):
        w, b = world(work, "found-" + kind)
        check("(the ordinary backup is safe everywhere)", everywhere(w, b) == FINE_EVERYWHERE, str(everywhere(w, b)))
        if kind == "folder":
            code, out = rename(w, b, "--shoot", "s1", "--name", "Garcia", STUDIO_RENAME_CUT_FOR_TESTS=f"after-first-move|{w['base'] / 'm'}")
        else:
            code, out = join(w, b, "--all", STUDIO_JOIN_CUT_FOR_TESTS="moves:2")
        p = next(p for p in w["drive"].rglob("IMG_4473.JPG") if ".studio" not in p.parts)
        good, st = p.read_bytes(), os.stat(p)
        p.write_bytes(b"")
        os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns))
        said = snip(w, PRESSED, b["records"], kind)
        check(f"(the {kind} is cut off, and the press that finishes it finds the photo)", code != 0 and said.get("state") == "problem", f"{code} {said}")
        check("the page never says nothing was lost: a file could not be matched", "1 file could not be matched with the backup" in str(said.get("line"))
              and "othing was lost" not in str(said.get("line")) and "/" not in str(said.get("line")), str(said))
        d = everywhere(w, b)
        check("no page, no list and not Eject calls that card safe", {k: d.get(k) for k in KEPT_EVERYWHERE} == KEPT_EVERYWHERE
              and d.get("one") == d.get("job") and "may be damaged. Keep the card" in d["one"], str(d))
        srv, base = r.serve(w, b["records"])
        try:
            import html
            got = html.unescape(r.get(base, "/report.html")[1]).split("<body", 1)[-1]
        finally:
            srv.terminate()
            srv.wait(timeout=20)
        check("the report says keep the card, never safe to format", "Keep the card for now" in got and "safe to format" not in got and d["one"] in got, got[:900])
        text = b["records"] / "morning-report.md"
        md = text.read_text(encoding="utf-8")
        check("the plain-text report says it too, first of all", md.startswith("**This has changed since this report was written.** " + d["one"] + "\n\n# Report"), md[:400])
        t.run("report_page.py", b["records"], env=w["env"])
        check("... once, however often the report is made again", text.read_text(encoding="utf-8") == md, text.read_text(encoding="utf-8")[:400])
        code, out = t.run("night.py", "--source", b["card"], "--name", "first card", "--date", r.DAY1, "--no-peeks", "--check", env=w["env"])
        check("the card put in again is never 'already safe'", "already safe" not in out and "no longer match" in out or "damaged" in out and "already safe" not in out, out[:300])
        p = next(p for p in w["drive"].rglob("IMG_4473.JPG") if ".studio" not in p.parts)
        p.write_bytes(good)
        os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns))
        d = everywhere(w, b)
        check("that photo put back, byte for byte: safe everywhere again", d == FINE_EVERYWHERE, str(d))
        t.run("report_page.py", b["records"], env=w["env"])
        check("and the plain-text report is what it was", text.read_text(encoding="utf-8") == md.split("\n\n", 1)[1], text.read_text(encoding="utf-8")[:300])
    # an ordinary day: a JPEG of theirs edited after the backup, and one they took out, are no fault of the copy
    w, b = world(work, "found-ordinary")
    ps = sorted(p for p in w["drive"].rglob("*.JPG") if ".studio" not in p.parts)
    ps[0].write_bytes(ps[0].read_bytes() + b"their edit")
    ps[1].unlink()
    code, out = rename(w, b, "--shoot", "s1", "--name", "Garcia")
    d = everywhere(w, b)
    check("their own edit and a photo they took out themselves, then a rename: not called damaged", d.get("one") == "" and d.get("rows") == [True], f"{code} {d} {out[-300:]}")


def found_missing(work):
    print("\nD1. A photo that is not there any more when a cut-off rename or join is finished: the card is kept, as after a settle")
    line = "1 file from this backup is no longer on your drive: IMG_4473.JPG. Keep the card as it is."
    for kind in ("folder", "files", "join"):
        w, b = world(work, "missing-" + kind)
        cut = {"STUDIO_RENAME_CUT_FOR_TESTS": f"after-first-move|{w['base'] / 'm'}"}
        press = lambda **env: (join(w, b, "--all", **env) if kind == "join" else rename(w, b, "--shoot", "s1", "--name" if kind == "folder" else "--files", "Garcia", **env))  # noqa: B023,E731
        code, _ = press(**({"STUDIO_JOIN_CUT_FOR_TESTS": "moves:2"} if kind == "join" else cut))
        # (a photo by its name on the card: a files rename may have given it its new name already)
        at = [m for m in json.loads((b["records"] / ("join-log.json" if kind == "join" else "rename-log.json")).read_text(encoding="utf-8"))["joins" if kind == "join" else "renames"][-1]["moves"]
              if str(m.get("original")).endswith("IMG_4473.JPG")][0]
        p = next(p for n in (Path(at["from"]).name, Path(at["to"]).name) for p in w["drive"].rglob(n) if ".studio" not in p.parts)
        good, st = p.read_bytes(), os.stat(p)
        p.unlink()
        done, out = press()
        check(f"(the {kind} is cut off, a photo goes, and the next run finishes it)", code != 0 and done == 0 and "no longer in its folder" in out, f"{code} {done} {out[-400:]}")
        d = everywhere(w, b)
        check("no page, no list and not Eject calls that card safe, and the photo is named", {k: d.get(k) for k in KEPT_EVERYWHERE} == KEPT_EVERYWHERE
              and str(d.get("one")).startswith(line) and d["one"] == d["job"], str(d))
        t.run("report_page.py", b["records"], env=w["env"])
        check("the report keeps the card too", line in page_of(b["records"]) and "safe to format" not in page_of(b["records"]), page_of(b["records"])[:600])
        press()
        check("... and still, however often it is run again", everywhere(w, b) == d, str(everywhere(w, b)))
        now = [m for m in json.loads((b["records"] / "index.json").read_text(encoding="utf-8"))["photos"] if str(m.get("original")).endswith("IMG_4473.JPG")][0]["file"]
        (w["drive"] / now).write_bytes(good)
        os.utime(w["drive"] / now, ns=(st.st_atime_ns, st.st_mtime_ns))
        check("that photo put back: safe everywhere again", everywhere(w, b) == FINE_EVERYWHERE, str(everywhere(w, b)))

    # the check at the end of a rename or a join: its line for a file that was not there is on record against the card too
    for name, key, q in (("rename-log.json", "renames", "after the rename, {to} is not there"), ("rename-log.json", "renames", "missing: {frm}"),
                         ("join-log.json", "joins", "after the join, {to} is not there"), ("join-log.json", "joins", "missing: {frm}")):
        w, b = world(work, "missing-line-" + key + "-" + q[:7].strip(": "))
        (join(w, b, "--all") if key == "joins" else rename(w, b, "--shoot", "s1", "--name", "Garcia"))
        f = b["records"] / name
        log = json.loads(f.read_text(encoding="utf-8"))
        m = next(m for m in log[key][-1]["moves"] if str(m.get("original")).endswith("IMG_4473.JPG"))
        next(p for p in w["drive"].rglob(Path(m["to"]).name) if ".studio" not in p.parts).unlink()
        log[key][-1]["problems"] = [q.format(to=m["to"], frm=m["from"])]
        f.write_text(json.dumps(log), encoding="utf-8")
        d = everywhere(w, b)
        check(f"\"{q}\" on record: the card is kept", str(d.get("one")).startswith(line) and d.get("rows") == [False] and d.get("eject") is False, str(d))

    # ordinary days: a photo culled before a rename or a join that is not cut off, and one culled long after a join that
    # had ended with a problem, stay a quiet note
    for kind in ("rename", "join"):
        w, b = world(work, "missing-culled-" + kind)
        next(p for p in w["drive"].rglob("IMG_4473.JPG") if ".studio" not in p.parts).unlink()
        code, out = join(w, b, "--all") if kind == "join" else rename(w, b, "--shoot", "s1", "--name", "Garcia")
        d = everywhere(w, b)
        check(f"a photo culled, then an ordinary {kind}: nothing is said against the card", code == 0 and d == FINE_EVERYWHERE, f"{code} {d}")
    w, b = world(work, "missing-later")
    join(w, b, "--all")
    f = b["records"] / "join-log.json"
    log = json.loads(f.read_text(encoding="utf-8"))
    m = next(m for m in log["joins"][-1]["moves"] if str(m.get("original")).endswith("IMG_4472.JPG"))
    log["joins"][-1]["problems"] = [f"not the same file after the join: {m['to']}"]
    f.write_text(json.dumps(log), encoding="utf-8")
    next(p for p in w["drive"].rglob("IMG_4473.JPG") if ".studio" not in p.parts).unlink()
    code, out = join(w, b, "--all")
    d = everywhere(w, b)
    check("a join's problem looked at again and cleared, another photo culled meanwhile: a quiet note", "checks out now" in out and d.get("one") == "" and d.get("rows") == [True], f"{code} {d} {out[-400:]}")


def j_second(work):
    print("\nJoined, D2 (a real second copy): made, wiped, erased, and its drive away")
    w, b = world(work, "j-second")
    d2 = r.new_drive(w, "Second", 1000)
    def drive_id(x):
        rows = json.loads(w["listing"].read_text(encoding="utf-8"))
        for row in rows:
            if row["name"] == "Second":
                row["id"] = x
        w["listing"].write_text(json.dumps(rows), encoding="utf-8")
    drive_id("SECOND-1")
    code, out = t.run("second_copy.py", b["records"], "--to", d2, env=w["env"])
    t.run("report_page.py", b["records"], env=w["env"])
    p = page_of(b["records"])
    check("ordinary day: made, 'Two copies', the button hidden, 'your drive and your second copy'", code == 0 and "✓ Two copies: Big Kahuna and Second" in p
          and "id='sc-open' hidden" in p and "copied to your drive and your second copy" in p, (out, p[:500]))
    ans = snip(w, PAGE_FACTS, b["records"])
    check("ordinary day: Name your shoots names both drives", ans.get("line") == "✓ Every photo is checked and safe on Big Kahuna and Second. It's safe to format your card.", ans)
    kept = w["base"] / "kept"
    kept.mkdir()

    def gone(what):
        t.run("report_page.py", b["records"], env=w["env"])
        p = page_of(b["records"])
        st = snip(w, "import second_copy\nprint(json.dumps(second_copy.status(sys.argv[1])))", b["records"])
        check(f"{what}: the copy's own line, the button back, and nowhere 'Two copies' or 'your second copy' as made",
              st.get("lost") and st.get("line") and p.count(st["line"]) == 2 and "Two copies: Big" not in p and "id='sc-open'>" in p
              and "and your second copy and" not in p, (st, p[:900]))
        ans = snip(w, PAGE_FACTS, b["records"])
        check(f"{what}: Name your shoots no longer names the second drive", ans.get("line") == "✓ Every photo is checked and safe on Big Kahuna. It's safe to format your card.", ans)
    for x in list(d2.iterdir()):
        os.rename(x, kept / x.name)
    gone("wiped")
    for x in list(kept.iterdir()):
        os.rename(x, d2 / x.name)
    t.run("report_page.py", b["records"], env=w["env"])
    check("with its files back it is 'Two copies' again", "✓ Two copies: Big Kahuna and Second" in page_of(b["records"]))
    code, out = rename(w, b, "--shoot", "s1", "--name", "Garcia")
    check("a rename with a second copy there is not held up, and the copy follows", code == 0
          and any("Garcia" in x.name for x in d2.rglob("*") if x.is_dir()), (out, sorted(x.name for x in d2.rglob("*"))[:20]))


def j_card_list(work):
    print("\nJoined, T6 (the card list's and the queue's real notes of each drive): the drive comes back under another name")
    work = Path(work).resolve()         # (a drive is known by its whole path; the temp folder's is a link on a Mac)
    w = r.new_world(work, "j-t6")
    w["drive"] = r.new_drive(w, "Big Kahuna", 2000)
    rows = json.loads(w["listing"].read_text(encoding="utf-8"))
    rows[0]["id"] = "BK-1"
    w["listing"].write_text(json.dumps(rows), encoding="utf-8")
    t.run("studio_file.py", "set", "--drive", w["drive"], "--offered", "1", env=w["env"])
    b = r.a_backup(w, "CARD", "first card", r.DAY1, (4, 3), ["Beach", "Palms"], w["drive"])
    b2 = r.a_backup(w, "CARD2", "second card", r.DAY1, (3,), ["Dunes"], w["drive"])
    moved = w["base"] / "drives" / "Big Kahuna 1"
    os.rename(w["drive"], moved)
    rows[0].update(path=str(moved), name="Big Kahuna 1", shown="Big Kahuna 1")
    w["listing"].write_text(json.dumps(rows), encoding="utf-8")
    at = lambda x: moved / Path(x["records"]).relative_to(w["drive"])  # noqa: E731
    ans = snip(w, "import report_options as o\nprint(json.dumps([os.path.realpath(x['records']) for x in o.other_backups(sys.argv[1])]))", at(b))
    check("the report's list of other cards finds it under today's name", ans == [os.path.realpath(at(b2))], ans)
    ans = snip(w, "import name_shoots, edit_queue\nid = next(s['id'] for s in edit_queue.load()['shoots'] if s['name'] == 'Dunes')\n"
                  "print(json.dumps([str(name_shoots.find_backup(x) or '') for x in (sys.argv[1], id)]))", Path(b2["records"]).name)
    check("Name your shoots finds the backup, by its name and by its shoot's id in the queue",
          [os.path.realpath(x) for x in ans] == [os.path.realpath(at(b2))] * 2 if isinstance(ans, list) else False, ans)
    code, out = t.run("rename_shoot.py", at(b2), "--shoot", "s1", "--name", "Lopez", env=w["env"])
    row = [x for x in jread(w["home"] / "queue.json")["shoots"] if x["shoot"] == "s1" and x["name"] == "Lopez"]
    check("a rename there reaches its one row in the queue, and no other backup's", code == 0 and len(row) == 1 and "Lopez" in row[0]["folder"]
          and len([x for x in jread(w["home"] / "queue.json")["shoots"] if x["name"] == "Beach"]) == 1, (out, jread(w["home"] / "queue.json")))
    # (an older list that holds the backup twice, its place typed with other capitals: N43)
    if not (moved / ".STUDIO").exists():
        print("  SKIP: this disk tells capitals apart, so one backup can't be typed two ways")
        return
    q = jread(w["home"] / "queue.json")
    twin = dict(next(x for x in q["shoots"] if x["name"] == "Lopez"), id="twin", studio=str(at(b2)).replace("/.studio/", "/.STUDIO/"))
    q["shoots"].append(twin)
    jwrite(w["home"] / "queue.json", q)
    t.run("rename_shoot.py", at(b2), "--shoot", "s1", "--name", "Kim", env=w["env"])
    names = sorted(x["name"] for x in jread(w["home"] / "queue.json")["shoots"])
    check("a list that holds one backup twice has both its rows renamed", names == ["Beach", "Kim", "Kim", "Palms"], names)


def j_queue(work):
    print("\nJoined, N42 (the queue's real update): a press on the queue page while a rename saves is not lost")
    w, b = world(work, "j-n42")
    ans = snip(w, """
import threading, edit_queue, rename_shoot, join_shoots
from pathlib import Path
st = Path(sys.argv[1]).resolve(); root = Path(sys.argv[2]).resolve()
real = edit_queue.load; other = []
def press():
    def late(q):
        next(x for x in q['shoots'] if x['shoot'] == 's2')['due'] = '2026-12-31'
    edit_queue.update(late)
def change(q):
    if not other:
        other.append(threading.Thread(target=press)); other[0].start(); time.sleep(0.6)     # asked while this one is part way
    next(x for x in q['shoots'] if x['shoot'] == 's1')['name'] = 'New'
rename_shoot.change_queue(edit_queue, change); other[0].join(30)
q = edit_queue.load()
rows = {x['shoot']: (x['name'], x.get('due')) for x in q['shoots']}
stamp = (edit_queue.HOME / 'queue.json').stat().st_mtime_ns
z = rename_shoot.update_queue(root, st, 'nobody', 'x', Path('x'))
same = (edit_queue.HOME / 'queue.json').stat().st_mtime_ns == stamp
j = join_shoots.update_queue(root, st, {'ids': ['s1', 's2'], 'kept': 's1', 'name': 'Both', 'final': 'Both'})
q = edit_queue.load()
print(json.dumps({'rows': rows, 'none': [z, same], 'j': j, 'after': [x['name'] for x in q['shoots']], 'joined': len(q.get('joined', []))}))
""", b["records"], w["drive"])
    check("both changes are there", ans.get("rows") == {"s1": ["New", None], "s2": ["Palms", "2026-12-31"]}, ans)
    check("a shoot that is not in the list saves nothing", ans.get("none") == [True, True], ans)
    check("a join puts its rows together", ans.get("j") is True and ans.get("after") == ["Both"] and ans.get("joined") == 1, ans)


READER = """
import serve_report, io
from types import SimpleNamespace as NS
said, jobs = [], []
sys.stderr = io.StringIO()
real = serve_report.this_computer.popen_detached
def wait_for_it(cmd, **k):
    p = real(cmd, **k); jobs.append([str(x) for x in cmd]); p.wait(); return p
serve_report.this_computer.popen_detached = wait_for_it      # (the job is the real one; only waited for)
def ask(body):
    raw = json.dumps(body).encode()
    serve_report.Handler.second_copy(NS(studio=sys.argv[1], headers={'Content-Length': str(len(raw))}, rfile=io.BytesIO(raw),
                                        answer=lambda j, code=200: said.append([int(code), j])), '/second-copy')
serve_report.Handler.second(NS(studio=sys.argv[1], answer=lambda j, code=200: said.append([int(code), j])), NS(path='/second-drives'))
ask({'drive': 0, 'name': 'LEXAR', 'always': False})
n = len(jobs)
ask({'drive': 0, 'name': 'LEXAR', 'always': False, 'asked': True})
serve_report.Handler.second(NS(studio=sys.argv[1], answer=lambda j, code=200: said.append([int(code), j])), NS(path='/second-status'))
print(json.dumps({'said': said, 'before': n, 'jobs': jobs}))
"""


def j_reader(work):
    print("\nJoined, D5 (the copier's real list of drives and real copy): a drive in a card reader")
    w, b = world(work, "j-reader")
    d2 = r.new_drive(w, "LEXAR", 1000)
    rows = json.loads(w["listing"].read_text(encoding="utf-8"))
    rows[-1].update(removable=True, id="LX-1")
    w["listing"].write_text(json.dumps(rows), encoding="utf-8")
    a = snip(w, READER, b["records"])
    said = a.get("said") or [[0, {}]] * 4
    row = (said[0][1].get("drives") or [{}])[0]
    check("the copier's list marks it, and the page is given the plain line", row.get("name") == "LEXAR" and row.get("confirm") is True and "is in a card reader" in str(row.get("line")), a)
    check("without their yes: the line, and no copy started", said[1][1].get("ok") is False and said[1][1].get("words") == row.get("line") and a.get("before") == 0, a)
    check("with it the real copy is made on it, every photo", len(said) == 4 and said[2][1].get("ok") is True and said[3][1].get("state") == "done"
          and "--asked" in a["jobs"][0] and len(list(d2.rglob("IMG_*.JPG"))) == 7, a)


def j_turn(work):
    print("\nJoined, N10 and T25 (the one lock, held by others): a rename, a join and the naming page wait their turn")
    w, b = world(work, "j-turn")
    HOLD = ("import subprocess, join_shoots\nfrom pathlib import Path\n"
            "with join_shoots.held() as got:\n    print('held' if got else 'not', flush=True)\n"
            "    Path(sys.argv[1]).write_text('x')\n    time.sleep(float(sys.argv[2]))\n")
    head = "import sys, json, os, time\nsys.dont_write_bytecode = True\nsys.path.insert(0, %r)\n" % str(t.SCRIPTS)

    def held_for(secs):
        mark = w["base"] / f"mark-{time.time_ns()}"
        p = subprocess.Popen([sys.executable, "-c", head + HOLD, str(mark), str(secs)], env=t.child_env(w["env"]), stdout=subprocess.DEVNULL)
        while not mark.exists() and p.poll() is None:
            time.sleep(0.05)
        return p
    p = held_for(5)
    told = naming(w, b, {"names": {"s1": "Smith"}})
    p.wait(timeout=30)
    check("the Name your shoots page waits for clips being turned elsewhere (5 s), then saves the name", (told.get("job") or {}).get("state") == "done", told)
    p = held_for(5)
    code, out = join(w, b, "--all", "--name", "Both")
    p.wait(timeout=30)
    check("so does a join", code == 0 and "Joined." in out, out)
    p = held_for(6)
    code, out = rename(w, b, "--shoot", "s1", "--name", "X", STUDIO_RENAME_WAIT_FOR_TESTS="1")
    code2, out2 = join(w, b, "--all", STUDIO_RENAME_WAIT_FOR_TESTS="1")
    p.wait(timeout=30)
    check("kept longer than the wait: a plain line that doesn't claim to know what is at work, nothing changed",
          code == 1 and code2 == 2 and "still working on some shoots' files" in out and "still working on some shoots' files" in out2, (out, out2))
    # a rename that waited for this very backup's settle
    card, session, night = to_the_look(w, "waits", (3,), ["Dunes"])
    a = t.run("sort.py", session, env=w["env"])
    WAITS = ("import subprocess, join_shoots\nsession, scripts = sys.argv[1:3]\n"
             "with join_shoots.held() as got:\n"
             "    p = subprocess.Popen([sys.executable, scripts + '/' + sys.argv[3], session, *sys.argv[4:]], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)\n"
             "    time.sleep(3)\n"
             "    s = subprocess.run([sys.executable, scripts + '/settle.py', session], env=dict(os.environ, STUDIO_SHOOT_LOCK_HELD='1'), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)\n"
             "out = p.communicate(timeout=100)[0]\nprint(json.dumps([s.returncode, p.returncode, out[-500:]]))")
    ans = snip(w, WAITS, session, t.SCRIPTS, "rename_shoot.py", "--shoot", "s1", "--name", "Lopez")
    check("a rename that waited while its own backup was put away finds it where it is now, and is done", a[0] == 0 and ans[:2] == [0, 0]
          and any("Lopez" in x.name for x in w["drive"].iterdir()), (a, ans))


def j_accents(work):
    print("\nJoined, T15 (a real backup of a folder with accents, its drive handing them back in pieces): the shoot can be renamed and joined")
    import unicodedata
    w = r.new_world(work, "j-accents")
    w["drive"] = r.new_drive(w, "Big Kahuna", 2000)
    t.run("studio_file.py", "set", "--drive", w["drive"], "--offered", "1", env=w["env"])
    whole, pieces = (unicodedata.normalize(k, "Séance Zoë") for k in ("NFC", "NFD"))
    def spoil(card):
        for i, f in enumerate(sorted((card / "DCIM" / "100CANON").glob("*.JPG"))):
            if i == 0:
                f.rename(f.with_name(pieces + ".JPG"))
                f.with_name(pieces + ".xmp").write_text("<x:xmpmeta/>", encoding="utf-8")
    card, session, night = to_the_look(w, "accents", (3, 2), ["Beach", "Palms"], spoil)
    code, out = t.run(*night, env=w["env"])
    rec = w["drive"] / ".studio" / f"{r.DAY1} accents"
    m = jread(rec / "manifest.json")
    m["files"] = {unicodedata.normalize("NFC", k): v for k, v in m["files"].items()}      # as a card's own whole spelling, on an HFS+ drive
    jwrite(rec / "manifest.json", m)
    on = lambda: sorted(unicodedata.normalize("NFC", x.name) for x in w["drive"].glob("*/*") if whole in unicodedata.normalize("NFC", x.name))  # noqa: E731
    had = on()
    code2, out2 = t.run("rename_shoot.py", rec, "--shoot", "s1", "--name", "Garcia", env=w["env"])
    check("renamed, its photo and its sidecar with it", code == code2 == 0 and "5 of" not in out2 and had == on() and len(had) == 2 and "no verified record" not in out2, (code, out2, had, on()))
    code3, out3 = t.run("join_shoots.py", rec, "--all", "--name", "Both", env=w["env"])
    check("and joined", code3 == 0 and "Joined." in out3, out3)
    b = {"records": rec}
    ans = snip(w, "import rename_shoot\nlook = rename_shoot.on_record({'é': 1, 'e\\u0301': 2, 'ö': 3})\nprint(json.dumps([look('é'), look('e\\u0301'), look('o\\u0308'), look('x'), look(None),"
                  " rename_shoot.on_record({'é/a': 1, 'e\\u0301/a': 2})('é/a'), rename_shoot.on_record({'\\u00e9\\u00e9': 1, 'e\\u0301e\\u0301': 2})('\\u00e9e\\u0301')]))")
    check("a name that could be either of two entries is not guessed at", ans == [1, 2, 3, None, None, 1, None], ans)


PEEKS = """
import hashlib, first_look, name_shoots
from pathlib import Path
st = Path(sys.argv[1])
h = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest() if Path(p).is_file() else None
print(json.dumps({'page': {k: [h(st / 'sneak-peeks' / n) for n in v] for k, v in first_look.peeks_by_shoot(st).items()},
  'namer': {s['id']: [h(p) for p in name_shoots.shoot_pics(st, s, {})] for s in json.loads((st / 'shoots.json').read_text())['shoots']}}))
"""


def j_peeks(work):
    print("\nJoined, N8 (the first-look step's real pictures): two shoots with the same file names, then a join")
    w, b = world(work, "j-peeks")
    shoots = {s["folder"]: s["id"] for s in jread(b["records"] / "shoots.json")["shoots"]}
    def pick():
        photos = [{"shoot": shoots.get(Path(p["file"]).parts[0]), "file": p["file"]} for p in jread(b["records"] / "index.json")["photos"]]
        jwrite(b["records"] / "sneak-peeks.json", {"picks": [p for p in photos if p["shoot"]]})
    for sid in ("s1", "s2"):
        rename(w, b, "--shoot", sid, "--files", "Lopez")        # Lopez_0001.JPG in both shoots
    pick()
    code, out = t.run("sneak_peeks.py", "--night", b["records"], env=w["env"])
    was = snip(w, PEEKS, b["records"])
    page = was.get("page", {})
    check("each shoot has its own pictures, none missing, none shown for both", len(page.get("s1", [])) == 4 and len(page.get("s2", [])) == 3
          and None not in page["s1"] + page["s2"] and len(set(page["s1"] + page["s2"])) == 7, (code, out[-300:], was))
    check("Name your shoots shows each shoot its own", was.get("namer", {}).get("s1") == page["s1"][:3] and was["namer"].get("s2") == page["s2"][:3], was)
    for sid in ("s2", "s1"):
        rename(w, b, "--shoot", sid, "--files", "Kim")
    check("after both take another same name: the same pictures, each in its own shoot", snip(w, PEEKS, b["records"]) == was, was)
    code, out = join(w, b, "--all")
    now = snip(w, PEEKS, b["records"]).get("page", {})
    check("after a join: all of them, each once, in the one shoot", code == 0 and list(now) == ["s1"] and sorted(now["s1"]) == sorted(page["s1"] + page["s2"]), (out, now))


def j_page(work):
    """The page itself, in a hidden Chrome (only with --chrome; run under tests/guard.py)."""
    if "--chrome" not in sys.argv:
        return
    print("\nJoined, D2: the open report, in a hidden Chrome, over a second drive that is wiped, then erased")
    import chrome_drive
    if not chrome_drive.find_chrome():
        return print("  SKIP: no Chrome here")
    w, b = world(work, "j-page")
    d2 = r.new_drive(w, "Second", 1000)
    def drive_id(x):
        rows = json.loads(w["listing"].read_text(encoding="utf-8"))
        rows[-1]["id"] = x
        w["listing"].write_text(json.dumps(rows), encoding="utf-8")
    drive_id("SECOND-1")
    t.run("second_copy.py", b["records"], "--to", d2, env=w["env"])
    t.run("report_page.py", b["records"], env=w["env"])
    SEEN = ("(() => { const on = s => { const x = document.querySelector(s); return !!x && !x.hidden && getComputedStyle(x).display != 'none'; };"
            " return {button: on('#sc-open'), made: on('#sc-made'), say: (document.querySelector('#sc-say')||{}).textContent || '', two: /Two copies: Big/.test(document.body.innerText)}; })()")
    kept = w["base"] / "kept-page"
    kept.mkdir()
    srv, base = r.serve(w, b["records"])
    try:
        with chrome_drive.Chrome(work=str(work / "chrome-rename"), size=(1280, 900)) as c:
            c.open(base + "/report.html")
            time.sleep(2)
            seen = c.js(SEEN)
            check("ordinary day: 'Two copies' there, no button", seen["made"] and seen["two"] and not seen["button"], seen)
            for x in list(d2.iterdir()):
                os.rename(x, kept / x.name)
            time.sleep(16)                  # (the report's server remembers its last full look for second_copy.FULL_SECONDS)
            t.run("report_page.py", b["records"], env=w["env"])
            c.open(base + "/report.html")
            time.sleep(2)
            seen = c.js(SEEN)
            check("wiped: the button is there, 'Two copies' is gone, and the line says why", seen["button"] and not seen["made"] and not seen["two"] and seen["say"], seen)
            drive_id("SECOND-2")            # erased: the same name, an ID of its own
            time.sleep(16)
            t.run("report_page.py", b["records"], env=w["env"])
            c.open(base + "/report.html")
            time.sleep(2)
            seen = c.js(SEEN)
            print("    (erased, with a new ID: " + json.dumps(seen, ensure_ascii=False) + ")")
            check("erased: the page still says one thing, not two (the button, or 'Two copies', never both)", seen["button"] != seen["made"], seen)
            check("erased: the button is there and 'Two copies' is gone", seen["button"] and not seen["two"], seen)
    finally:
        srv.terminate()
        srv.wait(timeout=20)
        chrome_drive.stop_all()


PARTS = [d12, d21, d10, t18, t37, t35, t36, t13, n13, n16, n4, n11, n12, n14, n15,
         t19, t20, t6, n17, copylines, t3, second, n8, n42, d5,
         review_d10, review_t18, review_d12_join, review_t35, review_pages, review_t37, review_t36, review_t19, review_n8,
         j_unread, j_kinds, j_settle, found_damaged, found_missing, j_second, j_card_list, j_queue, j_reader, j_turn, j_accents,
         j_peeks, j_page]


def main():
    work = Path(tempfile.mkdtemp(prefix="drive-safety-rename-"))
    only = sys.argv[sys.argv.index("--only") + 1].split(",") if "--only" in sys.argv else None     # e.g. --only d12,t18
    try:
        for part in PARTS:
            if not only or part.__name__ in only:
                try:
                    part(work)
                except Exception as e:  # noqa: BLE001  (one part's trouble is a FAIL, and the others still run)
                    check(f"{part.__name__} ran to its end", False, f"{e.__class__.__name__}: {e}")
    finally:
        shutil.rmtree(work, ignore_errors=True)
        shutil.rmtree(os.environ["STUDIO_HOME"], ignore_errors=True)
    print(f"\n{N[0] - len(FAILED)} of {N[0]} passed" + (f"; FAILED: {len(FAILED)}" if FAILED else ""))
    for f in FAILED:
        print("  FAILED: " + f)
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    main()
