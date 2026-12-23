#!/usr/bin/env python3
"""Drive safety, the second copy (Dec 23, 2026): one check per fixed entry of the plan's "second" lane that fails
on the code before the fix, and one per entry for the ordinary day (what its "Stays the same" promises).

  T38  the copy's own record (second-copy.json) can't be read: the version before stands in, then the second
       drive's own copy of it; with none of those the copy stops in plain words and writes nothing. Before, the
       copy read "no record" as "no copy" and disowned the folders it had made.
  T39  the second drive drops out while the copy is taking new names: the follow stops and waits, and the copy's
       list of its own folders is as it was. Before, the list was emptied and every later follow was stuck.
  T7   a second copy is known by its drive's own ID, not only by a path: the same drive under another path is
       the same copy, another drive at the same path is not, and no folder is renamed unless one of the copy's
       own files is proved to be in it.
  D15  a copy that stopped part way is carried on by reading again what it had recorded as checked.
  D20  a file on the second drive that the copy did not make is compared, never written over.
  D22  a file of the copy that could not be proved after a rename is not "checked" any more: said by name every
       time, and copied afresh by Make a second copy. Before, the next follow said all was well.
  D2   a second copy that was made and is not on its (plugged-in) drive any more is not called made, and can be
       made again: only what is missing, or all of it. With the drive out, as before, unless they say it is lost.
  T1   a photo they culled is said as deleted or moved, never as one that "could not be found".
  T34  "are this backup's photos in place?" while a join or a rename is moving them: never "gone"; and "can't
       tell" is None, never (0, 0).
  N18  another partition of the photo drive is not offered for a second copy, and is refused.

Everything is pretend, as in second_copy_check.py (whose helpers are used): a scratch STUDIO_HOME, pretend drives
handed to the scripts through STUDIO_DRIVES_FOR_TESTS (the drives really plugged in are never looked at), a
pretend card, one whole pretend backup made by night.py itself. No browser, no page server.

    python3 tests/drive_safety_second_check.py [t38 t39 t7 d15 d20 d22 d2 t1 t34 n18]
"""
import json
import os
import shutil
import sys
import tempfile
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
_OWN_HOME = Path(tempfile.mkdtemp(prefix="ds-second-home-"))
(_OWN_HOME / "no-drives.json").write_text("[]", encoding="utf-8")
os.environ["STUDIO_HOME"] = str(_OWN_HOME)                      # this test's own process never sees the real one
os.environ["STUDIO_DRIVES_FOR_TESTS"] = str(_OWN_HOME / "no-drives.json")   # nor the drives really plugged in
os.environ["STUDIO_NO_WINDOWS_FOR_TESTS"] = "1"
os.environ["STUDIO_IDEAS_POPUP_FOR_TESTS"] = "off"
sys.path.insert(0, str(HERE))
import second_copy_check as sc  # noqa: E402
import second_copy_fixes_check as fx  # noqa: E402

t = sc.t
check = sc.check
MIRROR, SESSION, GB = sc.MIRROR, sc.SESSION, sc.GB
PREV = "second-copy.prev.json"
CANT = "I can't read this second copy's own record right now"

# Runs second_copy.py with one thing done to it from outside, the way a crash or a pulled plug would:
#   kill-after-copy N        the program dies just after the Nth file has landed (its record not yet written)
#   pull N <drive>           that drive's folder goes away just before the Nth file rename on it
#   cant-read 0 <file>       that one file will not read the first time it is asked (a bad spot on the disk)
#   renumbers 0 ""           a drive that gives a file a new number when it is renamed: identity proves nothing there
#   count-reads 0 <drive>    nothing is changed; how many files on that drive were read in full is printed (READS n)
DRIVER = r'''
import os, sys
sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[1])
how, n, extra = sys.argv[2], int(sys.argv[3]), sys.argv[4]
real_extra = os.path.realpath(extra) if extra else ""


def on_it(p):
    p = str(p)
    return p.startswith(extra) or os.path.realpath(p).startswith(real_extra)


import backup, this_computer, second_copy
count = [0]
if how == "kill-after-copy":
    real_copy = backup.copy_with_hash
    def copy_with_hash(*a, **k):
        got = real_copy(*a, **k)
        count[0] += 1
        if count[0] == n:
            sys.stderr.write("KILLED\n"); sys.stderr.flush(); os._exit(9)
        return got
    backup.copy_with_hash = copy_with_hash
elif how == "pull":
    real_new = this_computer.rename_new
    def rename_new(src, dst, *a, **k):
        if on_it(src):
            count[0] += 1
            if count[0] == n:
                os.rename(extra, extra + " (pulled out)")
        return real_new(src, dst, *a, **k)
    this_computer.rename_new = rename_new
elif how == "cant-read":
    # the disk itself refuses to read that one file (a bad spot), once; the drive still answers
    import errno
    real_sha = backup.sha256_of
    def sha256_of(p, *a, **k):
        if on_it(p):
            count[0] += 1
            if count[0] == 1:
                raise OSError(errno.EIO, "Input/output error")
        return real_sha(p, *a, **k)
    backup.sha256_of = sha256_of
elif how == "renumbers":
    real_proved = second_copy.proved
    second_copy.proved = lambda path, ident, entry: real_proved(path, None, entry)
elif how == "count-reads":
    import atexit
    real_sha = backup.sha256_of
    def sha256_of(p, *a, **k):
        if on_it(p):
            count[0] += 1
        return real_sha(p, *a, **k)
    backup.sha256_of = sha256_of
    atexit.register(lambda: sys.stderr.write("READS %d\n" % count[0]))
sys.argv = ["second_copy.py"] + sys.argv[5:]
second_copy.main()
'''


def driven(b, how, n, extra, *args):
    return t.run_python([b["driver"], t.SCRIPTS, how, n, extra, *args], env=b["env"])


def last_json(out):
    for line in reversed(out.strip().splitlines()):
        try:
            got = json.loads(line)
        except ValueError:
            continue
        if isinstance(got, dict):
            return got
    return {}


def reads(out):
    for line in out.splitlines():
        if line.startswith("READS "):
            return int(line.split()[1])
    return -1


def record(b):
    got = sc.record(b)
    return got if isinstance(got, dict) else {}


def rec_path(b):
    return b["records"] / "second-copy.json"


def raw(p):
    try:
        return Path(p).read_bytes()
    except OSError:
        return None


def damage(p, how):
    """A record as a power cut or a pulled drive leaves it: emptied, cut short, or not a record at all."""
    p = Path(p)
    if not p.is_file():
        return
    body = p.read_bytes()
    p.write_bytes({"empty": b"", "cut short": body[:max(1, len(body) // 2)], "not a record": b"[1, 2, 3]"}[how])


def rows(b):
    return json.loads(b["listing"].read_text(encoding="utf-8"))


def set_rows(b, got):
    b["listing"].write_text(json.dumps(got), encoding="utf-8")


def give_ids(b):
    """Every pretend drive says its own ID from now on, as a real drive does."""
    got = rows(b)
    for r in got:
        r["id"] = "ID-" + r["name"].upper().replace(" ", "-")
    set_rows(b, got)


def move_drive(b, was, now, new_id=None):
    """The same pretend drive plugged in under another path (and name), keeping its own ID; or, with new_id, the
    row at that path now speaks for another drive."""
    got = rows(b)
    for r in got:
        if r["path"] == str(was):
            r.update({"path": str(now), "name": Path(now).name, "shown": Path(now).name})
            if new_id:
                r["id"] = new_id
    set_rows(b, got)


def shoot_folder(b, sid):
    for s in json.loads((b["records"] / "shoots.json").read_text(encoding="utf-8"))["shoots"]:
        if s.get("id") == sid:
            return s["folder"]
    return None


def restore(b, tag):
    check(f"(no job of an earlier case is still at work before the pretend world goes back to '{tag}')", sc.follow_job_done(b))
    fx.restore(b, tag)


def killed_part_way(b, to, n=5):
    """A copy killed just after its nth file landed: n - 1 on record, the manifest untouched."""
    code, out = driven(b, "kill-after-copy", n, "", b["records"], "--to", to)
    rec = record(b)
    ok = [k for k, r in rec.get("files", {}).items() if r.get("ok")]
    return "KILLED" in out and len(ok) == n - 1 and not sc.manifest(b).get("second"), out


# ---------------------------------------------------------------- pieces that need no backup

def pieces():
    print("The pieces, on their own")
    import second_copy
    w = second_copy.OUR_WORDS
    new = ("record_unreadable", "record_unreadable_made", "follow_dropped", "follow_dropped_why", "follow_not_here",
           "follow_not_here_why", "rechecking", "lost_some", "lost_all", "resized", "lost_elsewhere", "unproved_made", "and_more",
           "culled", "culled_rest", "same_device")
    check("the new lines are in second_copy.py's own table of our words, none holds a path, and none says 'your assistant'",
          all(k in w for k in new) and not any("/" in w[k] or "\\" in w[k] or "your assistant" in w[k].lower() for k in new if k in w),
          str([k for k in new if k not in w]))
    if not hasattr(second_copy, "read_record"):
        check("second_copy.read_record is there (T38)", False)
        return
    work = Path(tempfile.mkdtemp(prefix="ds-second-pieces-"))
    try:
        # T38: the three answers that are not "no second copy"
        st = work / "records"
        st.mkdir()
        (st / "manifest.json").write_text(json.dumps({"session": "x", "files": {}}), encoding="utf-8")
        check("T38 read_record: no record and no version before is 'missing' (the ordinary first time)",
              second_copy.read_record(st, wait=0.1) == (None, "missing"))
        rec = {"to": "somewhere", "layout": "main", "files": {}, "folders": ["A"]}
        second_copy.save_record(st, rec)
        body = (st / "second-copy.json").read_bytes()
        check("T38 ordinary: the record's bytes are what they always were (json, indent 1), and the first save keeps no version before",
              body == json.dumps(rec, indent=1).encode("utf-8") and not (st / PREV).exists(), str(sorted(x.name for x in st.iterdir())))
        rec["folders"].append("B")
        second_copy.save_record(st, rec)
        check("T38 every later save keeps the version before beside it",
              json.loads((st / PREV).read_text(encoding="utf-8"))["folders"] == ["A"] and second_copy.read_record(st)[0]["folders"] == ["A", "B"])
        second_copy.save_record(st, rec, rest=True)
        check("T38 at rest the version before is the record itself",
              (st / PREV).read_bytes() == (st / "second-copy.json").read_bytes())
        check("no scratch file is left beside the record", not [x.name for x in st.iterdir() if x.name.endswith(".tmp")],
              str(sorted(x.name for x in st.iterdir())))
        (st / "second-copy.json").write_bytes(b"")
        got, how = second_copy.read_record(st, wait=0.1)
        check("T38 an emptied record is stood in for by the version before, and is said to be ('prev')",
              how == "prev" and got == rec, f"{how} {got}")
        (st / PREV).write_bytes(b"{ cut sho")
        check("T38 with the version before unreadable too (and no copy on a second drive) the answer is 'unreadable', never 'missing'",
              second_copy.read_record(st, wait=0.1) == (None, "unreadable"))
        (st / "second-copy.json").unlink()
        (st / PREV).write_text(json.dumps(rec), encoding="utf-8")
        check("T38 a record that is gone beside a good version before is that version (a save that was cut off), not a first time",
              second_copy.read_record(st, wait=0.1)[1] == "prev")
        # T39: a folder that would not list is never "nothing is in it"
        if this_computer_can_refuse_a_listing():
            top = work / "drive"
            (top / "locked").mkdir(parents=True)
            (top / "locked" / "a.jpg").write_bytes(b"x")
            names = second_copy.Names()
            check("T39 Names: a folder that is not there is simply not there (and the drive is answering)",
                  names.of(top / "nope") is None and not names.failed and names.answering(top) is True)
            os.chmod(top / "locked", 0)
            try:
                names = second_copy.Names()
                check("T39 Names: a folder that is there and would not list is remembered as failed, and the drive is 'not answering'",
                      names.of(top / "locked") is None and str(top / "locked") in names.failed and names.answering(top) is False)
            finally:
                os.chmod(top / "locked", 0o755)
        else:
            sc.SKIPPED.append("Names and a folder that would not list")
            print("  SKIP  T39 Names and a folder that would not list   [this computer lists a folder whatever its permissions say]", flush=True)
        gone = work / "gone-drive"
        check("T39 Names: a drive that is not there at all is 'not answering'", second_copy.Names().answering(gone) is False)
        # D20: only a record of a copy of ours that was really started is believed
        f = work / "their.jpg"
        f.write_bytes(b"theirs")
        import backup
        ident = backup.identity(f)
        check("D20 a 'not found' record with no 'left' (as written before Dec 23) is never taken for a failed copy of ours",
              second_copy.our_failed_copy({"ok": False, "note": "not found on the drive"}, f) is False
              and backup.ours_to_redo({"ok": False, "note": "not found on the drive"}, f) is True)
        check("D20 nor is one that says ours: false; and a failed copy of ours, exactly as it left the file, still is (the ordinary redo)",
              second_copy.our_failed_copy({"ok": False, "note": "x", "left": ident, "ours": False}, f) is False
              and second_copy.our_failed_copy({"ok": False, "note": "OSError", "left": ident}, f) is True
              and second_copy.our_failed_copy({"ok": False, "note": "OSError", "left": [1, 2, 3]}, f) is False)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def this_computer_can_refuse_a_listing():
    if sc.this_computer.WINDOWS or (hasattr(os, "geteuid") and os.geteuid() == 0):
        return False
    return True


# ---------------------------------------------------------------- T38

def t38(b, to):
    print("T38  The copy's own record can't be read")
    restore(b, "sorted")
    ok, out = killed_part_way(b, to)
    check("(a copy killed part way: four files on record, one more landed, the folder it made on record)", ok and record(b).get("folders"), out[-400:])
    made = list(record(b).get("folders") or [])
    check("the record has a version before beside it while the copy runs", (b["records"] / PREV).is_file())
    fx.snap(b, "killed")
    for how in ("empty", "cut short", "not a record"):
        restore(b, "killed")
        damage(rec_path(b), how)
        left, drive_then = raw(rec_path(b)), sc.tree(to)
        code, out = sc.second(b, to, "--check", "--json")
        got = last_json(out)
        check(f"record {how}: Make a second copy is not refused over the copy's own folder (the check says ready)",
              code == 0 and got.get("state") == "ready", out[-400:])
        check("and the check wrote nothing: the record is still as it was left, and so is the second drive",
              raw(rec_path(b)) == left and sc.tree(to) == drive_then)

        code, out = sc.second(b, to)
        good, diff = fx.in_line(b, to)
        rec = record(b)
        check(f"record {how}: the copy is carried on and finished (exit 0), every file right, in the folder it had made",
              code == 0 and good and sc.manifest(b).get("second") and set(made) <= set(rec.get("folders") or []), f"{out[-400:]} {diff}")
        check("and the record is whole again under its own name", rec.get("state") == "done" and len(rec.get("files") or {}) == b["n"])
        if how == "cut short":
            kept = [x for x in b["records"].iterdir() if x.name.startswith("second-copy.damaged-")]
            check("a record that held something and could not be read is kept under a name of its own, never thrown away",
                  len(kept) == 1 and kept[0].read_bytes() == left, str([x.name for x in kept]))

    # a finished copy, the record emptied, then a shoot renamed
    for what, also in (("the record", ()), ("the record and its version before", (PREV,))):
        restore(b, "copied")
        damage(rec_path(b), "empty")
        for name in also:
            damage(b["records"] / name, "cut short")
        st = sc.status_of(b)
        check(f"a finished copy with {what} unreadable still reads as made, and asks for one look to set it right",
              st.get("state") == "done" and st.get("catch") is True and CANT not in st.get("behind", ""), str(st))
        code, out = sc.rename(b, "s2", "Garcia family")
        good, diff = fx.in_line(b, to)
        st = sc.status_of(b)
        check(f"with {what} unreadable, a renamed shoot is still followed on the second drive",
              code == 0 and good and st.get("state") == "done" and st.get("behind") == "", f"{out[-300:]} {diff} {st}")
        check("and the record is saved back whole", record(b).get("layout") == "main" and (record(b).get("follow") or {}).get("state") == "done", str(record(b))[:300])

    # nothing stands in: stop, in plain words, and write nothing
    restore(b, "copied")
    mirror_rec = to / MIRROR / SESSION / "second-copy.json"
    for p in (rec_path(b), b["records"] / PREV, mirror_rec):
        damage(p, "cut short")
    before_rec, before_drive = raw(rec_path(b)), sc.tree(to)
    st = sc.status_of(b)
    check("a made copy whose record nothing can stand in for: the report says it can't read the record (never just 'done, all in line')",
          st.get("state") == "done" and CANT in st.get("behind", "") and "Tell the Assistant." in st.get("behind", "")
          and str(b["base"]) not in json.dumps(st), str(st))
    code, got, out = sc.follow(b)
    check("follow says so too, as a problem, and not 'this backup has no second copy'",
          got.get("state") == "problem" and CANT in got.get("words", ""), out[-300:])
    check("and nothing was written: the record's bytes and the second drive are as they were",
          raw(rec_path(b)) == before_rec and sc.tree(to) == before_drive)

    restore(b, "killed")
    damage(rec_path(b), "empty")
    damage(b["records"] / PREV, "not a record")
    before_drive = sc.tree(to)
    st = sc.status_of(b)
    check("a copy part way whose record nothing can stand in for is never 'no second copy': the page gets the plain line",
          st.get("state") == "stopped" and CANT in st.get("line", ""), str(st))
    for more in (("--check",), ()):
        code, out = sc.second(b, to, "--json", *more)
        got = last_json(out)
        check(f"Make a second copy{' (the check)' if more else ''} stops before anything is written (exit 2), in plain words, with no path",
              code == 2 and got.get("state") == "record_unreadable" and CANT in got.get("words", "") and "folder called" not in out
              and str(b["base"]) not in got.get("words", ""), out[-400:])
    check("and wrote nothing: the record is still the emptied file, and the second drive is as it was",
          raw(rec_path(b)) == b"" and sc.tree(to) == before_drive)

    # a copy to another place: the earlier copy's record and its version before are both kept aside
    restore(b, "killed")
    other = sc.new_drive(b, "Other Drive")
    code, out = sc.second(b, other)
    older = sorted(x.name for x in b["records"].glob("second-copy.older-*"))
    prev = json.loads((b["records"] / PREV).read_text(encoding="utf-8")) if (b["records"] / PREV).is_file() else {}
    check("a copy to another drive: the earlier copy's record is kept aside with its version before, and the new record's version before is the new copy's",
          code == 0 and len(older) == 2 and any(x.endswith(".prev.json") for x in older) and prev.get("to_name") == "Other Drive", f"{older} {out[-300:]}")

    # the ordinary day
    restore(b, "copied")
    text = rec_path(b).read_text(encoding="utf-8")
    check("ordinary: a finished copy's record is the same bytes as ever (json, indent 1), with its version before the same file at rest",
          text == json.dumps(json.loads(text), indent=1) and raw(b["records"] / PREV) == raw(rec_path(b)))
    check("ordinary: no scratch file of the record is left in the backup's records",
          not [x.name for x in b["records"].iterdir() if x.name.endswith(".tmp")])
    st = sc.status_of(b)
    check("ordinary: the status of a finished copy is done, its honest line, nothing behind, nothing to catch up",
          st.get("state") == "done" and "every one checked" in st.get("line", "") and st.get("behind") == "" and st.get("catch") is False, str(st))


# ---------------------------------------------------------------- T39

def t39(b, to):
    print("T39  The second drive drops out while the copy is taking new names")
    restore(b, "copied")
    folders = list(record(b)["folders"])
    away = to.with_name("LaCie (unplugged)")
    sc.unplug(b, to, away)
    # the report's File names Rename: the shoot's photos take new names one by one, its folder keeps its name
    plain = {k: v for k, v in b["env"].items() if k != "STUDIO_FOLDER_RENAMES_FILES_FOR_TESTS"}
    code, out = t.run("rename_shoot.py", b["records"], "--shoot", "s2", "--files", "Garcia", env=plain)
    os.rename(away, to)
    check("(a shoot's photos are renamed with the second drive out, and the drive comes back)", code == 0 and sc.status_of(b).get("catch") is True, out[-300:])
    code, out = driven(b, "pull", 2, str(to), "follow", b["records"], "--json")
    got = last_json(out)
    pulled = Path(str(to) + " (pulled out)")
    check("(the drive went away at the second file's rename)", pulled.is_dir() and not to.exists(), out[-300:])
    rec = record(b)
    check("the follow stops and waits for the drive, saying it stopped answering (not 'something unexpected')",
          got.get("state") == "waiting" and "stopped answering" in got.get("words", "") and "unexpected" not in got.get("words", ""), out[-400:])
    check("the copy's list of its own folders is as it was: nothing was dropped from it because the drive could not be listed",
          sorted(rec.get("folders") or []) and set(folders) <= set(rec.get("folders") or []), f"{folders} -> {rec.get('folders')}")
    st = sc.status_of(b)
    check("the report says the copy is behind and why, and does not try while the drive is out",
          "stopped answering" in st.get("behind", "") and st.get("catch") is False and "same folders and photo names" not in st.get("line", ""), str(st))
    os.rename(pulled, to)
    check("with the drive back, the status offers to catch up", sc.status_of(b).get("catch") is True)
    code, got, out = sc.follow(b)
    good, diff = fx.in_line(b, to)
    code2, got2, _ = sc.follow(b)
    st = sc.status_of(b)
    check("the next follow finishes it: every photo under the name the photo drive has, and one more changes nothing",
          got.get("state") == "followed" and good and got2.get("state") == "same" and st.get("behind") == "" and not fx.moving(to),
          f"{out[-300:]} {diff} {st}")
    check("and the copy's own folders are the shoots' folders on the second drive now",
          sorted(record(b)["folders"]) == sc.shoot_folders(b["records"]), str(record(b)["folders"]))
    code, out = sc.second(b, to, "--json")
    check("Make a second copy says there is one (nothing was disowned)", code == 0 and last_json(out).get("state") == "has_one", out[-300:])

    # the ordinary day: a follow with the drive in
    restore(b, "copied")
    code, out = sc.rename(b, "s2", "Plain rename")
    good, diff = fx.in_line(b, to)
    check("ordinary: with the drive in, a rename is followed at once, and the copy's own folders are the shoots' folders",
          code == 0 and good and "has the same folders and names" in out and sorted(record(b)["folders"]) == sc.shoot_folders(b["records"]),
          f"{out[-300:]} {diff}")


# ---------------------------------------------------------------- T7

def t7(b, to):
    print("T7   A second copy is known by its drive, not only by a path")
    # 1. another drive under the same name at the same path, and nothing that says which drive is which
    restore(b, "copied")
    rec0 = record(b)
    folder = shoot_folder(b, "s2")
    a_file = next(r["at"] for r in rec0["files"].values() if r.get("at", "").startswith(folder + "/"))
    real = to.with_name("the real LaCie")
    sc.unplug(b, to, real)
    (to / folder / "My edits").mkdir(parents=True)
    (to / folder / "My edits" / "final-01.jpg").write_bytes(b"their own final edit\n")
    (to / a_file).write_bytes(b"their own file that happens to share a name\n")
    theirs = sc.listing(to), sc.tree(to)
    code, out = sc.rename(b, "s2", "Garcia family")
    rec = record(b)
    check("another drive of the same name: none of its folders or files is renamed (not even one that shares a photo's name)",
          code == 0 and (sc.listing(to), sc.tree(to)) == theirs, f"{out[-300:]} {sc.listing(to)}")
    check("and the copy's record still says where its files really are, with its folders as they were",
          rec.get("folders") == rec0.get("folders") and all(rec["files"][k].get("at") == r.get("at") for k, r in rec0["files"].items()),
          str(rec.get("folders")))
    st = sc.status_of(b)
    check("the report says the copy is not on the drive that is plugged in, and that it still has the names from before",
          "can't find your second copy" in st.get("behind", "") and "same folders and photo names" not in st.get("line", "")
          and str(b["base"]) not in json.dumps(st), str(st))
    os.rename(to, to.with_name("the other LaCie"))
    os.rename(real, to)
    code, got, out = sc.follow(b)
    good, diff = fx.in_line(b, to)
    check("with the real drive back, the copy takes the new names", got.get("state") == "followed" and good and sc.status_of(b).get("behind") == "", f"{out[-300:]} {diff}")

    # 2. the drives say their own IDs (as real drives do): a finished copy, then the drive under another path
    restore(b, "sorted")
    give_ids(b)
    code, out = sc.second(b, to)
    rec = record(b)
    check("the record keeps which drive the copy is on: its own ID, its name, and the copy's place on it",
          code == 0 and (rec.get("drive") or {}).get("id") == "ID-LACIE" and rec["drive"].get("name") == "LaCie" and rec["drive"].get("rel") == "",
          str(rec.get("drive")))
    check("ordinary: nothing else in the record changed for it (the same fields as ever, and the one new one)",
          set(rec) - {"drive"} == set(sc_keys(b)) - {"drive"}, str(sorted(set(rec) ^ set(sc_keys(b)))))
    to1 = to.with_name("LaCie 1")
    sc.unplug(b, to, to1)
    move_drive(b, to, to1)
    code, out = sc.rename(b, "s2", "Garcia family")
    got, want = sc.mirror_tree(to1), sc.expected(b["records"])
    check("the same drive plugged in under another path: a renamed shoot is followed there",
          code == 0 and got == want and "has the same folders and names" in out, f"{out[-300:]} {sorted(set(got) ^ set(want))}")
    st = sc.status_of(b)
    check("the status finds it too: done, nothing behind, and named as it is plugged in today",
          st.get("state") == "done" and st.get("behind") == "" and st.get("name") == "LaCie 1", str(st))
    code, out = sc.second(b, to1, "--json")
    got = last_json(out)
    check("and Make a second copy onto it says this backup already has its copy there (not 'on another drive', not 'on this Mac')",
          code == 0 and got.get("state") == "has_one" and "LaCie 1" in got.get("words", ""), out[-300:])

    # 3. a copy part way, then the same drive under another path
    restore(b, "sorted")
    give_ids(b)
    ok, out = killed_part_way(b, to)
    check("(a copy killed part way, the drive saying its own ID)", ok and (record(b).get("drive") or {}).get("id") == "ID-LACIE", out[-300:])
    fx.snap(b, "killed-ids")
    sc.unplug(b, to, to1)
    move_drive(b, to, to1)
    code, out = sc.second(b, to1, "--json")
    got, want = sc.mirror_tree(to1), sc.expected(b["records"])
    rec = record(b)
    check("it is carried on where the drive is today (exit 0), not refused over the folder it made itself",
          code == 0 and got == want and "folder called" not in out, f"{out[-400:]} {sorted(set(got) ^ set(want))}")
    check("and the record and the backup's own list name the place as it is now",
          Path(rec.get("place") or "").name == "LaCie 1" and Path(sc.manifest(b).get("second") or "").name == "LaCie 1", str(rec.get("place")))

    # 4. a copy part way, then ANOTHER drive at the very same path, with a folder of the same name
    restore(b, "killed-ids")
    folder = record(b)["folders"][0]
    sc.unplug(b, to, real)
    (to / folder).mkdir(parents=True)
    (to / folder / "their own.jpg").write_bytes(b"theirs")
    move_drive(b, to, to, new_id="ID-ANOTHER-DRIVE")
    theirs = sc.tree(to)
    code, out = sc.second(b, to, "--json")
    got = last_json(out)
    check("another drive at the same path (its own ID differs): the copy is not carried on into that drive's folder of the same name",
          code == 2 and got.get("state") == "folder_there" and sc.tree(to) == theirs, f"{out[-400:]} {sorted(sc.tree(to))}")
    code, got, out = sc.follow(b)
    check("and a follow leaves that drive alone", sc.tree(to) == theirs, out[-300:])

    # 5. a record made before the ID was kept learns it, once the place is known to hold the copy
    restore(b, "copied")
    check("(a copy made while the drive could not say its own ID)", not (record(b).get("drive") or {}).get("id"))
    give_ids(b)
    code, out = sc.rename(b, "s2", "Garcia family")
    good, diff = fx.in_line(b, to)
    check("the first follow that finds the copy's files at the recorded place notes the drive's own ID",
          code == 0 and good and (record(b).get("drive") or {}).get("id") == "ID-LACIE", f"{record(b).get('drive')} {diff}")

    # ... and so does one that is not behind on anything, at the look every backup starts with (follow --all)
    restore(b, "copied")
    give_ids(b)
    was, drive_then = record(b), sc.tree(to)
    code, out = t.run("second_copy.py", "follow", "--all", env=b["env"])
    rec = record(b)
    check("a copy with nothing to catch up on learns its drive's ID too: that one note is all that changes, and it isn't counted as brought in line",
          (rec.get("drive") or {}).get("id") == "ID-LACIE" and {k: v for k, v in rec.items() if k != "drive"} == {k: v for k, v in was.items() if k != "drive"}
          and sc.tree(to) == drive_then and "0 second copies" in out, f"{rec.get('drive')} {out[-300:]}")

    # the ordinary day
    restore(b, "copied")
    rec = record(b)
    check("ordinary: a second drive at its usual path: the record names the drive, and its place and name are as before",
          (rec.get("drive") or {}).get("name") == "LaCie" and Path(rec["to"]).name == "LaCie" and rec.get("to_name") == "LaCie", str(rec.get("drive")))
    code, out = driven(b, "count-reads", 0, str(to), "follow", b["records"], "--json")
    check("ordinary: a follow with nothing to do reads no file on the second drive and writes nothing",
          last_json(out).get("state") == "same" and reads(out) == 0 and record(b) == rec, out[-300:])
    code, out = sc.second(b, to, "--json")
    check("ordinary: asking again says there is one, on the drive by its name", code == 0 and last_json(out).get("words") == "This backup already has a second copy, on LaCie. Nothing to do.", out[-300:])


def sc_keys(b):
    """The fields a finished copy's record has always had (the copy made at the start of this test, no IDs)."""
    return json.loads((b["base"].with_name("world.copied") / rec_path(b).relative_to(b["base"])).read_text(encoding="utf-8")).keys()


# ---------------------------------------------------------------- D15

def d15(b, to):
    print("D15  A copy that stopped part way is carried on by reading again what it had recorded")
    restore(b, "killed")
    rec = record(b)
    want = sc.manifest(b)["files"]
    key = sorted(k for k, r in rec["files"].items() if r.get("ok") and k.endswith(".JPG"))[1]
    at = rec["files"][key]["at"]
    body = bytearray((to / at).read_bytes())
    body[1000:1012] = b"NOT THE SAME"
    (to / at).write_bytes(bytes(body))
    bad = sc.sha(to / at)
    check("(a file recorded as checked now holds other bytes, at the same size)", bad != want[key]["sha256"] and (to / at).stat().st_size == want[key]["size"])
    n_ok = sum(1 for r in rec["files"].values() if r.get("ok"))
    code, out = driven(b, "count-reads", 0, str(to), b["records"], "--to", to, "--json")
    good, diff = fx.in_line(b, to)
    check("carried on, the copy is finished (exit 0) and that file is the backup's again: 'every one checked' is true",
          code == 0 and good and sc.sha(to / at) == want[key]["sha256"] and sc.manifest(b).get("second"), f"{out[-300:]} {diff}")
    check("every file recorded before the stop was read again before it was counted",
          reads(out) >= n_ok + (b["n"] - n_ok), f"reads {reads(out)}, on record before {n_ok}")
    check("and while it reads them again it says so as it goes (the backup job stops a second copy that says nothing for ten minutes)",
          "reading again what was already copied, 1/" in out, out[:400])
    aside = to / MIRROR / SESSION / "set-aside" / "unchecked" / at
    check("the copy that no longer read right was never deleted: it is set aside in the copy's own hidden records, not under the photo's name",
          aside.is_file() and sc.sha(aside) == bad and not list(to.rglob("*.studio-partial")), str(sorted(sc.listing(to)))[-400:])

    # one file that will not read at all, on a drive that still answers: set aside and copied again, not a dead stop
    restore(b, "killed")
    code, out = driven(b, "cant-read", 0, str(to / at), b["records"], "--to", to, "--json")
    good, diff = fx.in_line(b, to)
    put = [p for p in (to / MIRROR / SESSION / "set-aside" / "unchecked").rglob("*") if p.is_file()]
    check("a copied file that will not read while its drive still answers is set aside and copied again (exit 0), every file right",
          code == 0 and good and len(put) == 1 and sc.manifest(b).get("second"), f"{out[-300:]} {diff} {put}")

    # one the copy did not make (it was there already, identical, when the copy met it) is never moved or written over
    restore(b, "killed")
    rec = json.loads(rec_path(b).read_text(encoding="utf-8"))
    rec["files"][key]["from"] = "there"
    rec_path(b).write_text(json.dumps(rec, indent=1), encoding="utf-8")
    (to / at).write_bytes(bytes(body))
    code, out = sc.second(b, to)
    check("a file the copy did not make itself, changed since, is left exactly where it is and said as different (exit 1)",
          code == 1 and sc.sha(to / at) == bad and "different from your backup" in out and not aside.exists(), out[-400:])

    # the ordinary day
    restore(b, "sorted")
    code, out = driven(b, "count-reads", 0, str(to), b["records"], "--to", to, "--json")
    rec = record(b)
    check("ordinary: a second copy made in one go reads each new file back once and nothing twice, and never says it is checking again",
          code == 0 and reads(out) == b["n"] and "Checking what was already copied" not in out + json.dumps(rec)
          and "reading again" not in out, f"reads {reads(out)} of {b['n']}")
    code, out = driven(b, "count-reads", 0, str(to), b["records"], "--to", to, "--json")
    check("ordinary: a finished copy asked for again reads nothing and says there is one", code == 0 and reads(out) == 0 and last_json(out).get("state") == "has_one", out[-300:])


# ---------------------------------------------------------------- D20

def d20(b, to):
    print("D20  A file on the second drive that the copy did not make is never written over")
    where = sc.rel_of(b)
    want = sc.manifest(b)["files"]
    key = sorted(k for k in want if k.endswith(".JPG") and where[k].startswith(shoot_folder(b, "s2") + "/"))[1]
    rel = where[key]
    away = b["base"] / "away.jpg"
    THEIRS = b"MY OWN EDITED VERSION OF THIS PHOTO - not the backup's bytes\n"

    restore(b, "sorted")
    os.rename(b["drive"] / rel, away)
    code, out = sc.second(b, to)
    r = record(b)["files"].get(key) or {}
    check("(a photo is off the photo drive for a moment: the copy says so and stops short of made)", code == 1 and "nothing to copy" in out, out[-300:])
    check("the note for a photo that was not found says no copy of ours was started there (left: nothing, ours: no)",
          r.get("ok") is False and "left" in r and r["left"] is None and r.get("ours") is False, str(r))
    (to / rel).write_bytes(THEIRS)
    os.rename(away, b["drive"] / rel)
    code, out = sc.second(b, to)
    check("a file they then put under that name on the second drive is compared, said as different, and never written over",
          code == 1 and (to / rel).read_bytes() == THEIRS and "different from your backup" in out and not sc.manifest(b).get("second"), out[-400:])
    os.rename(b["drive"] / rel, away)
    code, out = sc.second(b, to)
    os.rename(away, b["drive"] / rel)
    code, out = sc.second(b, to)
    check("nor after the photo was 'not found' once more in between (the note that protected it is not lost)",
          code == 1 and (to / rel).read_bytes() == THEIRS, out[-400:])

    # a record written before Dec 23: "not found", with no word of what was left
    restore(b, "sorted")
    os.rename(b["drive"] / rel, away)
    sc.second(b, to)
    rec = json.loads(rec_path(b).read_text(encoding="utf-8"))
    rec["files"][key] = {"ok": False, "note": "not found on the drive"}
    rec_path(b).write_text(json.dumps(rec, indent=1), encoding="utf-8")
    (b["records"] / PREV).write_text(json.dumps(rec, indent=1), encoding="utf-8")
    (to / rel).write_bytes(THEIRS)
    os.rename(away, b["drive"] / rel)
    code, out = sc.second(b, to)
    check("an older record of 'not found' is read the same way: their file is never written over",
          code == 1 and (to / rel).read_bytes() == THEIRS, out[-400:])

    # the ordinary day: the copy's own failed file is written again
    restore(b, "sorted")
    os.rename(b["drive"] / rel, away)
    sc.second(b, to)
    (to / rel).write_bytes(b"half of a copy of ours that broke off")
    st = (to / rel).stat()
    rec = json.loads(rec_path(b).read_text(encoding="utf-8"))
    rec["files"][key] = {"ok": False, "note": "OSError: the drive went away", "left": [st.st_size, st.st_mtime_ns, st.st_ino]}
    rec_path(b).write_text(json.dumps(rec, indent=1), encoding="utf-8")
    (b["records"] / PREV).write_text(json.dumps(rec, indent=1), encoding="utf-8")
    code, out = sc.second(b, to)
    r = record(b)["files"].get(key) or {}
    check("a failed copy of ours stays ours while its photo is not found (what it left is still on record)",
          code == 1 and r.get("ours") is True and r.get("left") == [st.st_size, st.st_mtime_ns, st.st_ino], str(r))
    os.rename(away, b["drive"] / rel)
    code, out = sc.second(b, to)
    good, diff = fx.in_line(b, to)
    check("ordinary: the copy's own failed file is written again and the copy is made (exit 0), every file right",
          code == 0 and good and sc.sha(to / rel) == want[key]["sha256"], f"{out[-300:]} {diff}")


# ---------------------------------------------------------------- D22

def spoil(p):
    """Other bytes in a file, its size unchanged (a bad spot, a faulty cable)."""
    body = bytearray(Path(p).read_bytes())
    body[1000:1012] = b"NOT THE SAME"
    Path(p).write_bytes(bytes(body))
    return sc.sha(p)


def d22(b, to):
    print("D22  A file that could not be proved after a rename is not forgotten")
    restore(b, "copied")
    away = to.with_name("LaCie (unplugged)")
    sc.unplug(b, to, away)
    sc.rename(b, "s2", "Garcia family")
    os.rename(away, to)
    want = sc.manifest(b)["files"]
    key = sorted(k for k, r in record(b)["files"].items() if r["at"].startswith(next(
        f for f in record(b)["folders"] if f not in sc.shoot_folders(b["records"])) + "/") and k.endswith(".JPG"))[1]
    bad = spoil(to / record(b)["files"][key]["at"])
    fx.snap(b, "spoiled")
    code, out = driven(b, "renumbers", 0, "", "follow", b["records"], "--json")
    got = last_json(out)
    r = record(b)["files"][key]
    name = Path(r["at"]).name
    check("the file that could not be proved is on record as not checked, and the follow says so by its name",
          got.get("state") == "problem" and r.get("ok") is False and name in got.get("words", ""), f"{out[-300:]} {r}")
    for again in (1, 2):
        held = raw(rec_path(b)), raw(b["records"] / "second-follow-log.json"), sc.stamps(to)
        code, out = driven(b, "count-reads", 0, str(to), "follow", b["records"], "--json")
        got = last_json(out)
        check(f"follow again ({again}): still said, never 'the same folders and names again', and the file is not read over and over",
              got.get("state") == "problem" and name in got.get("words", "") and reads(out) == 0
              and (again == 1 or held == (raw(rec_path(b)), raw(b["records"] / "second-follow-log.json"), sc.stamps(to))), out[-300:])
    st = sc.status_of(b)
    check("the status is not done: it names the photo and what to press, once, with no path",
          st.get("state") == "stopped" and st.get("lost") == "unproved" and name in st.get("line", "") and "every one checked" not in st.get("line", "")
          and st.get("behind") == "" and st.get("catch") is False and str(b["base"]) not in json.dumps(st), str(st))
    was = {p.relative_to(to).as_posix(): p.stat().st_ino for p in to.rglob("*.JPG")}
    code, out = sc.second(b, to, "--json")
    good, diff = fx.in_line(b, to)
    now = {p.relative_to(to).as_posix(): p.stat().st_ino for p in to.rglob("*.JPG") if MIRROR not in p.parts}
    check("Make a second copy copies that one photo afresh and no other, and the copy is made (exit 0)",
          code == 0 and good and sc.sha(to / r["at"]) == want[key]["sha256"] and [k for k in now if now[k] != was.get(k)] == [r["at"]], f"{out[-300:]} {diff}")
    put = [p for p in (to / MIRROR / SESSION / "set-aside" / "unchecked").rglob("*") if p.is_file()]
    check("the one that could not be proved was set aside in the copy's hidden records, never deleted", [sc.sha(p) for p in put] == [bad], str(put))
    st = sc.status_of(b)
    check("and then it is done, every one checked", st.get("state") == "done" and st.get("lost") == "" and "every one checked" in st.get("line", "")
          and sc.manifest(b).get("second"), str(st))

    # a record written before Dec 23: "ok" beside "unproved", the follow's note saying done
    for right in (True, False):
        restore(b, "copied")
        rec = record(b)
        k2 = sorted(k for k in rec["files"] if k.endswith(".JPG"))[1]
        rec["files"][k2]["unproved"] = True
        rec["follow"] = {"state": "done", "line": "x", "when": "2026-12-01T00:00:00"}
        for f in (rec_path(b), b["records"] / PREV):
            f.write_text(json.dumps(rec, indent=1), encoding="utf-8")
        if not right:
            spoil(to / rec["files"][k2]["at"])
        st = sc.status_of(b)
        check(f"an older record with a file flagged and forgotten ({'it is right' if right else 'it is bad'}): not called made, and one look is asked for",
              st.get("state") == "stopped" and st.get("catch") is True, str(st))
        code, out = t.run("second_copy.py", "follow", "--all", env=b["env"])
        st = sc.status_of(b)
        check("... which reads it, and " + ("clears it: made again" if right else "keeps saying so"),
              (st.get("state") == "done" and "unproved" not in record(b)["files"][k2]) if right else
              (st.get("state") == "stopped" and record(b)["files"][k2]["ok"] is False and st.get("catch") is False), f"{st} {out[-200:]}")

    # the ordinary day on a drive that renumbers files: each is proved by its hash
    restore(b, "copied")
    os.rename(to, away)
    sc.rename(b, "s2", "Garcia family")
    os.rename(away, to)
    code, out = driven(b, "renumbers", 0, "", "follow", b["records"], "--json")
    good, diff = fx.in_line(b, to)
    check("ordinary: a rename followed on a drive that renumbers files, every file good: followed, nothing flagged",
          last_json(out).get("state") == "followed" and good and not any("unproved" in x for x in record(b)["files"].values()), f"{out[-300:]} {diff}")


# ---------------------------------------------------------------- D2

def quick_of(b, more=""):
    """What Your backups would be told: status(quick=True), with every file's look and every hash counted."""
    code, out = sc.py("import json, pathlib, second_copy as s\n"
                      "import os\n"
                      "n = {'lists': 0}\n"
                      "def no(*a, **k): raise SystemExit('A FULL LOOK')\n"
                      "s.os.scandir, real = no, s.this_computer.listing\n"
                      "def listing(f):\n"
                      "    n['lists'] += 1\n"
                      "    return real(f)\n"
                      "s.this_computer.listing = listing\n"
                      "s.main_view = s.on_main = s.backup.sha256_of = no\n"
                      "m = json.loads(pathlib.Path(sys.argv[1], 'manifest.json').read_text(encoding='utf-8'))\n"
                      "read = s.read_json\n"
                      "s.read_json = lambda p, d=None: no() if pathlib.Path(p).name == 'manifest.json' else read(p, d)\n"
                      "for i in range(40):\n"
                      "    st = s.status(sys.argv[1], quick=True, manifest=m)\n"
                      "print(json.dumps(dict(st, lists=n['lists'])))", b["records"], env=b["env"])
    return last_json(out) or {"state": out[-300:]}


def d2(b, to):
    print("D2   A second copy that is not there any more is not called made, and can be made again")
    W = __import__("second_copy").OUR_WORDS
    # 1. none of it is left (the drive wiped, still plugged in)
    restore(b, "copied")
    shutil.rmtree(to)
    to.mkdir()
    st, q = sc.status_of(b), quick_of(b)
    check("the drive is in and empty: not made, 'no longer on LaCie', in our words with no path",
          st.get("state") == "stopped" and st.get("lost") == "all" and st.get("line") == W["lost_all"].format(drive="LaCie") and st.get("behind") == "", str(st))
    check("the quick look (Your backups) says the same, asking the drive once for forty rows and never for a file",
          q.get("state") == "stopped" and q.get("lost") == "all" and q.get("line") == st.get("line") and q.get("lists") == 1, str(q))
    fx.snap(b, "wiped")
    m0 = raw(b["records"] / "manifest.json")
    code, out = sc.second(b, to, "--check", "--json")
    check("the check says ready, and writes nothing", code == 0 and last_json(out).get("state") == "ready" and raw(b["records"] / "manifest.json") == m0
          and not any(to.iterdir()), out[-300:])
    code, out = sc.second(b, to, "--json")
    good, diff = fx.in_line(b, to)
    rec = record(b)
    check("made again on that drive (exit 0), every file right, and called made", code == 0 and good and sc.status_of(b).get("state") == "done", f"{out[-300:]} {diff}")
    check("the copy that was lost is not forgotten: on record under 'earlier', its whole record kept aside",
          [x.get("to_name") for x in rec.get("earlier", [])] == ["LaCie"] and len(list(b["records"].glob("second-copy.older-*[0-9].json"))) == 1, str(rec.get("earlier")))

    # 2. ... or on another drive
    restore(b, "wiped")
    ssd = sc.new_drive(b, "New SSD")
    code, out = sc.second(b, ssd, "--json")
    st = sc.status_of(b)
    check("none left on the old drive: it may be made on another drive too, and that is the one it is said to be on",
          code == 0 and sc.mirror_tree(ssd) == sc.expected(b["records"]) and st.get("state") == "done" and st.get("name") == "New SSD"
          and Path(sc.manifest(b)["second"]).name == "New SSD", f"{out[-300:]} {st}")

    # 3. a folder of theirs on the wiped drive, with a shoot's name
    restore(b, "wiped")
    folder = sc.shoot_folders(b["records"])[0]
    (to / folder).mkdir()
    (to / folder / "theirs.txt").write_bytes(b"theirs")
    code, out = sc.second(b, to, "--json")
    check("a folder of theirs on that drive with a shoot's name is not taken for the lost copy's: refused by name, nothing changed",
          code == 2 and last_json(out).get("state") == "folder_there" and sc.listing(to) == [f"{folder}/theirs.txt"] and sc.manifest(b).get("second"), out[-300:])

    # 4. some of it is gone
    restore(b, "copied")
    recs = record(b)["files"]
    lost = sorted(k for k in recs if k.endswith(".JPG"))[:3]
    for k in lost:
        (to / recs[k]["at"]).unlink()
    st, q = sc.status_of(b), quick_of(b)
    check("three files gone: not made, and the line says how many of how many",
          st.get("state") == "stopped" and st.get("lost") == "some" and st.get("done") == b["n"] - 3
          and st.get("line", "").startswith(f"3 of the {b['n']} files in your second copy on LaCie are no longer there."), str(st))
    check("the quick look does not count files: as today for a copy whose folders are there", q.get("state") == "done" and q.get("lists") == 1, str(q))
    ssd = sc.new_drive(b, "New SSD")
    code, out = sc.second(b, ssd, "--json")
    check("asked for on another drive while most of it is on LaCie: refused, saying where it is and what is missing",
          code == 2 and last_json(out).get("state") == "lost_elsewhere" and "LaCie" in last_json(out).get("words", "") and not any(ssd.iterdir()), out[-300:])
    before = {p.relative_to(to).as_posix(): p.stat().st_ino for p in to.rglob("*") if p.is_file()}
    code, out = driven(b, "count-reads", 0, str(to), b["records"], "--to", to, "--json")
    good, diff = fx.in_line(b, to)
    now = {p.relative_to(to).as_posix(): p.stat().st_ino for p in to.rglob("*") if p.is_file()}
    check("Make a second copy copies just those three (the others are not even read), and it is made again",
          code == 0 and good and reads(out) == 3 and all(now[x] == i for x, i in before.items() if MIRROR not in x)
          and sc.status_of(b).get("state") == "done" and "earlier" not in record(b), f"reads {reads(out)} {out[-300:]} {diff}")

    # 5. ... and the copy stops half way through putting them back
    restore(b, "copied")
    whole = sc.manifest(b)
    for k in lost:
        (to / recs[k]["at"]).unlink()
    code, out = driven(b, "kill-after-copy", 2, "", b["records"], "--to", to)
    st = sc.status_of(b)
    check("killed while putting them back: the backup's own list does not say there is a second copy, nor does any page that goes by it",
          "KILLED" in out and st.get("state") == "stopped" and not sc.manifest(b).get("second") and sc.safe_of(b).get("second") is False
          and sc.safe_of(b).get("safe") is True, f"{st} {sc.safe_of(b)}")
    made = {k: ({f: {x: y for x, y in e.items() if x != "second"} for f, e in v.items()} if k == "files" else v)
            for k, v in whole.items() if k not in ("second", "second_layout", "second_made")}
    check("and nothing else in that list is changed", sc.manifest(b) == made, str({k for k in set(made) | set(sc.manifest(b)) if made.get(k) != sc.manifest(b).get(k)}))
    code, out = sc.second(b, to)
    good, diff = fx.in_line(b, to)
    check("the next press finishes it", code == 0 and good and sc.status_of(b).get("state") == "done", f"{out[-300:]} {diff}")

    # 6. behind on a rename, and some files gone: looked for by the copy's own names
    restore(b, "copied")
    away = to.with_name("LaCie (unplugged)")
    sc.unplug(b, to, away)
    sc.rename(b, "s2", "Garcia family")
    st = sc.status_of(b)
    check("ordinary: the drive simply not plugged in: called made, as before, the shoot renamed or not",
          st.get("state") == "done" and st.get("lost") == "" and quick_of(b).get("state") == "done" and "Plug LaCie in" in st.get("behind", ""), str(st))
    os.rename(away, to)
    st = sc.status_of(b)
    check("ordinary: a copy behind on a rename is looked for under the names IT has: still made, and offered its catch-up",
          st.get("state") == "done" and st.get("lost") == "" and st.get("catch") is True and quick_of(b).get("state") == "done", str(st))
    gone = next(k for k in sorted(recs) if recs[k]["at"].startswith(next(f for f in record(b)["folders"] if f not in sc.shoot_folders(b["records"])) + "/"))
    (to / record(b)["files"][gone]["at"]).unlink()
    code, out = sc.second(b, to, "--json")
    good, diff = fx.in_line(b, to)
    check("a copy behind on a rename with a file gone: the press gives it the new names and the missing file", code == 0 and good, f"{out[-300:]} {diff}")

    # 7. the copy's own folder on the drive (not the top of it) deleted
    restore(b, "sorted")
    sub = to / "Backups"
    sub.mkdir()
    code, out = sc.second(b, sub)
    check("(a copy made in a folder on the drive)", code == 0 and sc.status_of(b).get("state") == "done", out[-200:])
    shutil.rmtree(sub)
    st, q = sc.status_of(b), quick_of(b)
    check("that folder deleted, the drive plugged in: not made, by both looks",
          st.get("lost") == "all" and q.get("lost") == "all", f"{st} {q}")

    # 8. the drive is lost for good: only with their word
    restore(b, "copied")
    os.rename(to, to.with_name("in a drawer"))
    ssd = sc.new_drive(b, "New SSD")
    code, out = sc.second(b, ssd, "--json")
    check("ordinary: with the drive out, another drive is refused in the words of before",
          code == 2 and last_json(out).get("words") == W["has_one_elsewhere"].format(drive="LaCie") or "I keep one second copy" in out, out[-300:])
    code, out = sc.second(b, ssd, "--replace-lost", "--json")
    rec = record(b)
    check("--replace-lost makes the new one, and the lost drive stays on record",
          code == 0 and sc.mirror_tree(ssd) == sc.expected(b["records"]) and [x.get("to_name") for x in rec.get("earlier", [])] == ["LaCie"]
          and sc.status_of(b).get("name") == "New SSD", out[-300:])
    os.rename(to.with_name("in a drawer"), to)
    held = sc.tree(to)
    code, out = sc.second(b, to, "--json")
    check("the old drive turning up again is left exactly as it is", code == 2 and sc.tree(to) == held and sc.status_of(b).get("state") == "done", out[-300:])
    restore(b, "copied")
    ssd = sc.new_drive(b, "New SSD")
    code, out = sc.second(b, ssd, "--replace-lost", "--json")
    check("--replace-lost over a copy that is whole and plugged in is refused as before: nothing is lost",
          code == 2 and last_json(out).get("state") == "has_one_elsewhere" and not any(ssd.iterdir()), out[-300:])

    # 9. a file of the copy they have changed on the second drive is theirs: said, never written over
    p = to / recs[lost[0]]["at"]
    p.write_bytes(b"their own edit, made on the second drive")
    st = sc.status_of(b)
    code, out = sc.second(b, to, "--json")
    check("a file changed on the second drive: said as changed, and never written over or moved",
          st.get("lost") == "some" and "changed since" in st.get("line", "") and code == 1 and p.read_bytes() == b"their own edit, made on the second drive", f"{st} {out[-300:]}")

    # 10. a copy of the earlier kind (the card's own folders), with no record of its own and with one
    for with_rec in (False, True):
        restore(b, "sorted")
        old, m = to / SESSION, sc.manifest(b)
        for k in m["files"]:
            (old / k).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(b["card"] / k, old / k)
            m["files"][k]["second"] = {"ok": True}
        m["second"] = str(old)
        (b["records"] / "manifest.json").write_text(json.dumps(m, indent=1), encoding="utf-8")
        if with_rec:
            rec_path(b).write_text(json.dumps({"to": str(old), "to_name": "LaCie", "state": "done", "finished": "x", "total": b["n"], "done": b["n"],
                                               "line": "x", "files": {k: {"ok": True, "from": "card"} for k in m["files"]}}), encoding="utf-8")
        what = "with a record" if with_rec else "with no record of its own"
        st = sc.status_of(b)
        check(f"ordinary: a copy in the card's own layout, {what}, reads made by both looks", st.get("state") == "done" and st.get("lost") == ""
              and st.get("old") is True and quick_of(b).get("state") == "done", str(st))
        k = sorted(x for x in m["files"] if x.endswith(".JPG"))[0]
        (old / k).unlink()
        st = sc.status_of(b)
        code, out = sc.second(b, to, "--json")
        check("one file of it gone: said, and that one is copied back in the card's own layout, nothing converted",
              st.get("lost") == "some" and code == 0 and sc.tree(old) == {x: sc.sha(b["card"] / x) for x in m["files"]}
              and [x.name for x in to.iterdir()] == [SESSION] and "second_layout" not in sc.manifest(b), f"{st} {out[-300:]} {sorted(x.name for x in to.iterdir())}")
        shutil.rmtree(old)
        code, out = sc.second(b, to, "--json")
        check("all of it gone: the new one looks like the shoots", code == 0 and fx.in_line(b, to)[0] and sc.status_of(b).get("old") is False, out[-300:])

    # 11. has_second with the records folder, for the report
    restore(b, "wiped")
    code, out = sc.py("import json, pathlib, second_copy as s\nm = json.loads(pathlib.Path(sys.argv[1], 'manifest.json').read_text(encoding='utf-8'))\n"
                      "print(json.dumps({'a': bool(s.has_second(m)), 'b': bool(s.has_second(m, sys.argv[1]))}))", b["records"], env=b["env"])
    check("has_second: by the backup's list alone as before; with the records folder, not for a copy that is gone", last_json(out) == {"a": True, "b": False}, out[-200:])


# ---------------------------------------------------------------- T1

def t1(b, to):
    print("T1   A photo they culled is not said as one that could not be found")
    restore(b, "sorted")
    key = sorted(k for k in sc.manifest(b)["files"] if k.endswith(".JPG"))[1]
    os.rename(b["drive"] / sc.rel_of(b)[key], b["base"] / "culled.jpg")
    code, out = sc.second(b, to, "--json")
    words = last_json(out).get("words", "")
    check("the line says what is true and doesn't read like a loss",
          words == f"1 photo has been deleted or moved from your drive since the backup, so there was nothing to copy. The other {b['n'] - 1} are copied and checked.", words)
    check("what counts as made is as before: not made (exit 1), the page offered it again", code == 1 and not sc.manifest(b).get("second")
          and sc.status_of(b).get("state") == "stopped", out[-200:])
    if os.name != "nt" and os.geteuid() != 0:       # pc-ok: a folder that will not be read is made with a Mac's own permissions
        restore(b, "sorted")
        folder = (b["drive"] / sc.rel_of(b)[key]).parent
        n = len([k for k, r in sc.rel_of(b).items() if (b["drive"] / r).parent == folder])
        folder.chmod(0)
        try:
            code, out = sc.second(b, to, "--json")
        finally:
            folder.chmod(0o755)
        check("a shoot's folder that can't be read is never said as photos deleted or moved", code != 0 and "deleted or moved" not in out and n > 0, out[-400:])


# ---------------------------------------------------------------- T34

def places(b):
    code, out = sc.py("import json, second_copy as s\nfrom where import locate\nroot, st = locate(sys.argv[1])\n"
                      "print(json.dumps({'in': s.not_in_place(root, st), 'hand': getattr(s, 'join_in_hand', lambda x: 'no such name')(st)}))", b["records"], env=b["env"])
    return last_json(out) or {"in": out[-300:]}


def t34(b, to):
    print("T34  Are this backup's photos in place, while a join or a rename is moving them?")
    n = b["n"]
    restore(b, "sorted")
    check("ordinary: nothing in hand: none gone, of all", places(b) == {"in": [0, n], "hand": False}, str(places(b)))
    ids = [s["id"] for s in json.loads((b["records"] / "shoots.json").read_text(encoding="utf-8"))["shoots"]][:2]
    for point in ("after-log", "moves:1", "moves:3", "before-take-down", "before-name", "after-name", "before-records", "after-records"):
        restore(b, "sorted")
        code, out = t.run("join_shoots.py", b["records"], "--shoots", *ids, "--name", "Whole day", env=dict(b["env"], STUDIO_JOIN_CUT_FOR_TESTS=point))
        got = places(b)
        check(f"a join cut off at '{point}': no photo is counted gone, and the join is said to be in hand", got == {"in": [0, n], "hand": True}, f"{got} {out[-200:]}")
    lost = next(p for p in sorted(b["drive"].rglob("*.JPG")) if ".studio" not in p.parts)
    os.rename(lost, b["base"] / "really gone.jpg")
    check("a photo that really is gone is still counted, join in hand or not", places(b) == {"in": [1, n], "hand": True}, str(places(b)))
    os.rename(b["base"] / "really gone.jpg", lost)
    (b["records"] / "join-log.json").write_bytes(b"{ cut sho")
    os.rename(lost, b["base"] / "really gone.jpg")
    check("the join's log can't be read and files are not where they were: can't tell (None), never 'gone'", places(b)["in"] is None, str(places(b)))

    for args, what in ((("--files", "Aurora"), "a File names Rename"), (("--name", "Garcia family"), "a shoot's rename")):
        restore(b, "sorted")
        driver = b["base"] / "cut_rename.py"
        driver.write_text("import sys\nsys.dont_write_bytecode = True\nsys.path.insert(0, sys.argv[1])\nimport os, rename_shoot, this_computer\n"
                          "n = [0]\nreal = this_computer.rename\n"
                          "def rename(a, b):\n    n[0] += 1\n    if n[0] == 3: os._exit(9)\n    return real(a, b)\n"
                          "this_computer.rename = rename\nsys.argv = ['rename_shoot.py'] + sys.argv[2:]\nrename_shoot.main()\n", encoding="utf-8")
        code, out = t.run_python([driver, t.SCRIPTS, b["records"], "--shoot", "s2", *args], env=b["env"])
        check(f"{what} killed after two moves: none counted gone, and it is in hand", places(b) == {"in": [0, n], "hand": True}, f"exit {code} {places(b)} {out[-200:]}")
        code, out = t.run("rename_shoot.py", b["records"], "--shoot", "s2", *args, env=b["env"])
        check("and once it is finished nothing is in hand", places(b) == {"in": [0, n], "hand": False}, f"{places(b)} {out[-200:]}")

    for body in (b"", b"{ cut sho", json.dumps({"files": {}}).encode()):
        restore(b, "sorted")
        (b["records"] / "manifest.json").write_bytes(body)
        check(f"the backup's list of files {'is empty' if not body or b'files' in body else 'is cut short'}: can't tell (None), never (0, 0)", places(b)["in"] is None, str(places(b)))
    (b["records"] / "manifest.json").unlink()
    code, out = sc.py("import json, second_copy as s; print(json.dumps({'in': s.not_in_place(sys.argv[1], sys.argv[2])}))", b["drive"], b["records"], env=b["env"])
    check("and so when it is not there at all", last_json(out) == {"in": None}, out[-300:])


# ---------------------------------------------------------------- N18

def offered(b):
    code, out = sc.py("import json, second_copy as s; print(json.dumps({'names': [d['name'] for d in s.offered_drives(sys.argv[1])]}))", b["records"], env=b["env"])
    return last_json(out).get("names", out[-300:])


def n18(b, to):
    print("N18  Another partition of the photo drive is not a second place")
    restore(b, "sorted")
    twin = sc.new_drive(b, "Big Kahuna 2")
    was = offered(b)
    check("ordinary: the computer can't say which device a drive is on: offered as before", "Big Kahuna 2" in was and "LaCie" in was, str(was))
    got = rows(b)
    for r in got:
        r["device"] = "disk7" if r["name"] == "LaCie" else "disk4" if r["name"].startswith("Big Kahuna") else "disk0"
    set_rows(b, got)
    now = offered(b)
    check("two partitions of one drive: the other one is not offered, and a separate drive still is", now == [x for x in was if x != "Big Kahuna 2"], f"{was} -> {now}")
    code, out = sc.second(b, twin, "--json")
    check("and named in the chat it is refused before a byte, in plain words", code == 2 and last_json(out).get("state") == "same_drive"
          and "under a second name" in last_json(out).get("words", "") and not any(twin.iterdir()), out[-300:])
    code, out = sc.second(b, to, "--json")
    check("ordinary: a separate drive takes the copy", code == 0 and fx.in_line(b, to)[0], out[-300:])


# ---------------------------------------------------------------- all of it

PARTS = {"t38": t38, "t39": t39, "t7": t7, "d15": d15, "d20": d20, "d22": d22, "d2": d2, "t1": t1, "t34": t34, "n18": n18}


def main():
    only = [a for a in sys.argv[1:] if a in PARTS]
    # (resolved: the pretend drives are listed by the very spelling the scripts see them under, as /Volumes is)
    work = Path(tempfile.mkdtemp(prefix="ds-second-")).resolve()
    try:
        pieces()
        ok, how = t.pictures.ready()
        if not ok:
            sc.SKIPPED.append("everything that needs a whole backup")
            print(f"  SKIP  everything that needs a whole backup   [this computer cannot make the small pictures yet: {how}]", flush=True)
        else:
            print("One whole pretend backup, and its second copy, for every case below")
            b = sc.a_finished_backup(work)
            if b:
                b["driver"] = work / "driver.py"
                b["driver"].write_text(DRIVER, encoding="utf-8")
                to = sc.new_drive(b, "LaCie")
                check("(nothing of the test's own is at work before the first snapshot)", sc.follow_job_done(b))
                fx.snap(b, "sorted")
                code, out = sc.second(b, to)
                check("(the second copy is made: exit 0)", code == 0 and sc.manifest(b).get("second"), out[-300:])
                fx.snap(b, "copied")
                ok, out = killed_part_way(b_restored(b, "sorted"), to)
                check("(and one killed part way, for the cases that carry on)", ok, out[-300:])
                fx.snap(b, "killed")
                for name, part in PARTS.items():
                    if not only or name in only:
                        try:
                            part(b, to)
                        except Exception:  # noqa: BLE001  (one part falling over is a FAIL; the others still run)
                            check(f"{name}: the part ran to its end", False, traceback.format_exc()[-900:])
                restore(b, "sorted")
                check("after everything, the card is exactly as it was", t.card_snapshot(b["card"]) == b["card_before"])
    finally:
        shutil.rmtree(work, ignore_errors=True)
        shutil.rmtree(_OWN_HOME, ignore_errors=True)
    print(f"\n{'ALL OK' if not sc.FAILED else str(len(sc.FAILED)) + ' FAILED'}" + (f" ({len(sc.SKIPPED)} skipped)" if sc.SKIPPED else ""))
    return 1 if sc.FAILED else 0


def b_restored(b, tag):
    restore(b, tag)
    return b


if __name__ == "__main__":
    sys.exit(main())
