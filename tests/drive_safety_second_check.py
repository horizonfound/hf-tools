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

  And the halves of other lanes' entries that live in second_copy.py:
  D5   a drive the computer names a card reader for is listed with one line, and takes a copy only after a yes.
  D7   the drive is asked once to write everything down before the copy is recorded as made.
  D8   changed_in_place: photos saved again by the photographer are told from damaged ones.
  D12  a rename that finished with a note no longer blocks a second copy; one that is half done still does.
  D21  on a drive that tells capital letters apart, a rename never writes over another file.
  T15  an accented name the drive spells its own way is still "in place".
  T22  the computer's own disk is full: said before anything is written.
  T32  a file over 4 GB and a FAT32 drive: the drive is said to be the reason.

Everything is pretend, as in second_copy_check.py (whose helpers are used): a scratch STUDIO_HOME, pretend drives
handed to the scripts through STUDIO_DRIVES_FOR_TESTS (the drives really plugged in are never looked at), a
pretend card, one whole pretend backup made by night.py itself. No browser, no page server.

    python3 tests/drive_safety_second_check.py [t38 t39 t7 d15 d20 d22 d2 t1 t34 n18 d5 d7 d8 d12 d21 t15 t22 t32
                                                    erased evening unproved mend folder reader small
                                                    night pages server turned notes moved old road
                                                    accents]

  And, on the joined code, with nothing standing in: the second copy beside the real code of the areas that call it or
  that it calls (night.py, cards.py, backup_job.py, backups_page.py, serve_report.py, rename_shoot.py, join_shoots.py,
  settle.py, clips.py).
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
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

if hasattr(sys.stdout, "reconfigure"):      # a PC's own code page has no letter for some names a failure would print
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

t = sc.t
check = sc.check
MIRROR, SESSION, GB = sc.MIRROR, sc.SESSION, sc.GB
PREV = "second-copy.prev.json"
CANT = "I can't read this second copy's own record right now"

# Runs second_copy.py with one thing done to it from outside, the way a crash or a pulled plug would:
#   kill-after-copy N        the program dies just after the Nth file has landed (its record not yet written)
#   pull N <drive>           that drive's folder goes away just before the Nth file rename on it
#   cant-read 0 <file>       that one file will not read the first time it is asked (a bad spot on the disk)
#   kill-at-start 0 ""       the program dies just after its record's first save, with nothing copied yet
#   pull-read N <drive>      that drive goes away as the Nth file on it is being read (its path can't be made again)
#   pull-copy N <drive>      that drive goes away just before the Nth file is copied (its path can be made again)
#   renumbers 0 ""           a drive that gives a file a new number when it is renamed: identity proves nothing there
#   flush 0 ""               each flush of a drive is printed, with whether the backup's list names a second copy by then
#   flush-pull 0 <drive>     that drive's folder goes away while it is being flushed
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
elif how == "kill-at-start":
    backup.hide = lambda *a, **k: os._exit(9)
elif how == "pull-read":
    # the drive is pulled just as the Nth file on it is being read, and its path can't be made again (as in /Volumes)
    import errno
    real_sha = backup.sha256_of
    def sha256_of(p, *a, **k):
        if on_it(p):
            count[0] += 1
            if count[0] == n:
                os.rename(extra, extra + " (pulled out)")
                os.chmod(os.path.dirname(extra), 0o555)
                sys.stderr.write("PULLED\n")
                raise OSError(errno.EIO, "Input/output error")
        return real_sha(p, *a, **k)
    backup.sha256_of = sha256_of
elif how == "pull-copy":
    # the drive is pulled just before the Nth file is copied, and its path CAN be made again: a plain folder takes the rest
    real_copy = backup.copy_with_hash
    def copy_with_hash(*a, **k):
        count[0] += 1
        if count[0] == n:
            os.rename(extra, extra + " (pulled out)")
        return real_copy(*a, **k)
    backup.copy_with_hash = copy_with_hash
elif how in ("flush", "flush-pull"):
    import json
    real_flush = this_computer.flush_drive
    def flush_drive(path):
        m = json.load(open(os.path.join(sys.argv[1], "manifest.json"), encoding="utf-8"))
        sys.stderr.write("FLUSH made=%s there=%s\n" % (bool(m.get("second")), os.path.exists(str(path))))
        if how == "flush-pull":
            os.rename(extra, extra + " (pulled out)")
            return False
        return real_flush(path)
    this_computer.flush_drive = flush_drive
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
           "follow_not_here_why", "rechecking", "lost_some", "lost_all", "lost_other", "gone_both", "put_aside", "resized", "lost_elsewhere", "unproved_made", "and_more",
           "culled", "culled_rest", "same_device", "in_reader", "in_reader_say", "settling", "too_big", "rename_stands", "notes_unreadable", "follow_notes")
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
              body == json.dumps(rec, indent=1).replace("\n", os.linesep).encode("utf-8") and not (st / PREV).exists(), str(sorted(x.name for x in st.iterdir())))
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
    os.utime(b["records"] / "second-copy.json", (time.time() - 3600,) * 2)       # (the copy's own record was not written this very moment)
    st, q = sc.status_of(b), quick_of(b)
    check("the drive is in and empty: not made, 'I can't find it', in our words with no path (the drive has no ID: which one it is can't be told)",
          st.get("state") == "stopped" and st.get("lost") == "all" and st.get("line") == W["lost_other"].format(drive="LaCie") and st.get("behind") == "", str(st))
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
          st.get("lost") == "some" and "changed since" in st.get("line", "") and code == 2 and p.read_bytes() == b"their own edit, made on the second drive", f"{st} {out[-300:]}")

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
    check("and nobody is told that a join has to finish first: that can't be told either", places(b)["hand"] is False, str(places(b)))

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

    prev = b["records"] / "manifest.prev.json"
    for body in (b"", b"{ cut sho"):
        restore(b, "sorted")
        (b["records"] / "manifest.json").write_bytes(body)
        check("the backup's list of files is damaged and the version before is there (T19): that one is gone by, and every photo is in place",
              prev.is_file() and places(b)["in"] == [0, n], str(places(b)))
    for body in (b"", b"{ cut sho", json.dumps({"files": {}}).encode()):
        restore(b, "sorted")
        (b["records"] / "manifest.json").write_bytes(body)
        prev.unlink()
        check(f"with no version before, the backup's list of files {'is empty' if not body or b'files' in body else 'is cut short'}: can't tell (None), never (0, 0)", places(b)["in"] is None, str(places(b)))
    (b["records"] / "manifest.json").unlink()
    prev.unlink(missing_ok=True)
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


# ---------------------------------------------------------------- the halves of other lanes' entries

def ask(b, code, *args):
    """What a few lines of Python with second_copy as s answer, as JSON (a fresh process, the pretend world)."""
    c, out = sc.py("import json, sys, second_copy as s; print(json.dumps({'got': " + code + "}))", *args, env=b["env"])
    return last_json(out).get("got", out[-300:])


def d5(b, to):
    print("D5  A drive in a card reader takes a second copy only after one plain yes")
    restore(b, "sorted")
    plain = ask(b, "s.offered_drives(sys.argv[1])", b["records"])
    check("ordinary: a row is path, name and free, as it always was", plain and all(set(r) == {"path", "name", "free"} for r in plain), str(plain))
    lexar = sc.new_drive(b, "LEXAR")
    blank = sc.new_drive(b, "Untitled")
    got = rows(b)
    for r in got:
        if r["name"] == "LEXAR":
            r.update({"removable": True, "id": "ID-LEXAR"})
    set_rows(b, got)
    listed = {r["name"]: r for r in ask(b, "s.offered_drives(sys.argv[1])", b["records"])}
    check("the drive in the reader is still listed, and asks for a press, with the line to show beside it",
          listed.get("LEXAR", {}).get("confirm") is True and listed["LEXAR"].get("line", "").startswith("LEXAR is in a card reader."), str(listed))
    check("ordinary: LaCie, and a drive only called Untitled, are listed with nothing asked", all("confirm" not in listed[x] for x in ("LaCie", "Untitled")), str(listed))
    code, out = sc.second(b, lexar, "--json")
    check("without a yes: refused before a byte, in plain words that say the way on",
          code == 2 and last_json(out).get("state") == "in_reader" and "tell the Assistant" in last_json(out).get("words", "") and not any(lexar.iterdir()), out[-300:])
    code, out = sc.second(b, lexar, "--check", "--asked", "--json")
    check("a check with the yes says ready, and remembers nothing", code == 0 and "confirm" in {r["name"]: r for r in ask(b, "s.offered_drives(sys.argv[1])", b["records"])}["LEXAR"], out[-300:])
    code, out = sc.second(b, lexar, "--asked", "--json")
    check("with the yes: the copy is made", code == 0 and fx.in_line(b, lexar)[0], out[-300:])
    check("and it is asked once: the drive is remembered, by its own ID",
          "confirm" not in {r["name"]: r for r in ask(b, "s.offered_drives(sys.argv[1])", b["records"])}["LEXAR"])
    # a drive with no ID of its own can't be remembered: the yes still holds for the copy it was given for
    restore(b, "sorted")
    lexar = sc.new_drive(b, "LEXAR")
    got = rows(b)
    got[-1]["removable"] = True
    set_rows(b, got)
    code, out = driven(b, "kill-after-copy", 5, "", b["records"], "--to", lexar, "--asked")
    check("(a drive with no ID of its own: the copy starts on their yes, and is killed part way)", "KILLED" in out and record(b).get("files"), out[-300:])
    code, out = sc.second(b, lexar, "--json")
    check("carrying that very copy on asks nothing again", code == 0 and fx.in_line(b, lexar)[0], out[-300:])
    # a memory card is a memory card, yes or no
    restore(b, "sorted")
    card2 = sc.new_drive(b, "EOS_DIGITAL")
    (card2 / "DCIM" / "100CANON").mkdir(parents=True)
    code, out = sc.second(b, card2, "--asked", "--json")
    check("a drive that looks like a card is refused whatever was said", code == 2 and last_json(out).get("state") == "onto_card"
          and [x.name for x in card2.iterdir()] == ["DCIM"], out[-300:])
    got = rows(b)
    got[-1]["id"] = "ID-MINE"
    set_rows(b, got)
    code, out = t.run("studio_file.py", "set", "--mine", card2, env=b["env"])
    code, out2 = sc.second(b, card2, "--json")
    check("unless they said that very drive is theirs (set --mine)", code == 0 and fx.in_line(b, card2)[0], (out + out2)[-400:])
    code, out = sc.second(b_restored(b, "sorted"), to, "--json")
    check("ordinary: an ordinary drive takes the copy with nothing asked", code == 0 and fx.in_line(b, to)[0], out[-300:])


def d7(b, to):
    print("D7  The drive is asked to write everything down before the copy is called made")
    restore(b, "sorted")
    code, out = driven(b, "flush", 0, "", b["records"], "--to", to)
    said = [x for x in out.splitlines() if x.startswith("FLUSH")]
    check("once, on a place that is there, before the backup's list says there is a second copy", code == 0 and said == ["FLUSH made=False there=True"], f"{said} {out[-300:]}")
    check("with one plain line before it", "Making sure everything is written to LaCie..." in out)
    check("and the page's own line at the end is as it was", record(b).get("line", "").startswith("Second copy made on LaCie"), record(b).get("line"))
    restore(b, "sorted")
    code, out = driven(b, "flush-pull", 0, to, b["records"], "--to", to)
    check("a drive that goes away at that moment: the copy is stopped, never made", code == 3 and not sc.manifest(b).get("second")
          and record(b).get("state") == "stopped" and "stopped answering" in record(b).get("line", ""), out[-300:])
    os.rename(str(to) + " (pulled out)", to)
    code, out = sc.second(b, to)
    check("and once it is back the copy is finished", code == 0 and fx.in_line(b, to)[0], out[-300:])


def changed(b, card=None):
    return ask(b, "s.changed_in_place(sys.argv[1], sys.argv[2], sys.argv[3] or None) if hasattr(s, 'changed_in_place') else 'not built'",
               b["drive"], b["records"], card or "")


def d8(b, to):
    print("D8  Photos saved again, and photos that are damaged")
    restore(b, "sorted")
    none = {"saved_again": 0, "damaged": 0}
    check("ordinary: every photo as it was copied: neither", changed(b) == none and changed(b, b["card"]) == none, f"{changed(b)} {changed(b, b['card'])}")
    pics = sorted(p for p in b["drive"].rglob("*.JPG") if ".studio" not in p.parts)
    before = os.stat(pics[0])
    pics[0].write_bytes(pics[0].read_bytes() + b" edited")            # saved in place, now
    check("one saved in place by an editing program: saved again, card in or out",
          changed(b) == changed(b, b["card"]) == {"saved_again": 1, "damaged": 0}, f"{changed(b)} {changed(b, b['card'])}")
    before = os.stat(pics[1])
    pics[1].write_bytes(pics[1].read_bytes()[:40])
    os.utime(pics[1], ns=(before.st_atime_ns, before.st_mtime_ns))
    check("one cut short with its time unchanged: damaged, card in or out",
          changed(b) == changed(b, b["card"]) == {"saved_again": 1, "damaged": 1}, f"{changed(b)} {changed(b, b['card'])}")
    for p in b["drive"].rglob("*"):         # (the drive's clock is off for every file on it, never for one)
        if p.is_file() and ".studio" not in p.parts and p != pics[0]:
            os.utime(p, ns=(p.stat().st_atime_ns, p.stat().st_mtime_ns + 7200 * 10 ** 9))
    check("the same, read two hours off (a drive that keeps wall-clock times, after a trip): still damaged",
          changed(b) == changed(b, b["card"]) == {"saved_again": 1, "damaged": 1}, f"{changed(b)} {changed(b, b['card'])}")
    pics[2].write_bytes(b"")
    check("an empty one is damaged whatever its time says", changed(b) == {"saved_again": 1, "damaged": 2}, str(changed(b)))
    os.rename(pics[3], b["base"] / "gone.jpg")
    check("one that is not there is not counted here (not_in_place's)", changed(b) == {"saved_again": 1, "damaged": 2} and places(b)["in"][0] == 1)
    check("a look only: nothing was put right or changed", pics[2].stat().st_size == 0 and pics[1].stat().st_size == 40)
    for body in (b"", b"{ cut sho", json.dumps({"files": {}}).encode()):
        restore(b, "sorted")
        (b["records"] / "manifest.json").write_bytes(body)
        (b["records"] / "manifest.prev.json").unlink() if (b["records"] / "manifest.prev.json").exists() else None
        check("the list of files can't be read, or is empty: can't tell (None)", changed(b) is None, str(changed(b)))
    restore(b, "sorted")
    ids = [s["id"] for s in json.loads((b["records"] / "shoots.json").read_text(encoding="utf-8"))["shoots"]][:2]
    t.run("join_shoots.py", b["records"], "--shoots", *ids, "--name", "Whole day", env=dict(b["env"], STUDIO_JOIN_CUT_FOR_TESTS="moves:3"))
    check("a join is part way: can't tell (None)", changed(b) is None, str(changed(b)))
    restore(b, "sorted")
    m = json.loads((b["records"] / "manifest.json").read_text(encoding="utf-8"))
    m.pop("finished")
    (b["records"] / "manifest.json").write_text(json.dumps(m, indent=1), encoding="utf-8")
    pics[0].write_bytes(b"x")
    check("no finish on record and a time that proves nothing: can't tell (None), never 'saved again'", changed(b) is None, str(changed(b)))


def d12(b, to):
    print("D12  A rename that was finished later, with a file of it that still can't be matched (the real rename_shoot and settle)")
    restore(b, "sorted")
    log = b["records"] / "rename-log.json"
    good = json.loads(log.read_text(encoding="utf-8"))
    check("ordinary: a backup with a finished rename: ready", asked(b, to) == (0, "ready"), str(asked(b, to)))
    # as a version before Dec 23 left it: a photo whose bytes are not what was copied, said once in the log of a rename
    # that a later run finished, with no identity kept beside the move
    moved = next(m for m in good["renames"][-1]["moves"] if m["to"].lower().endswith(".jpg"))
    photo = b["drive"] / moved["to"]
    was, times = photo.read_bytes(), os.stat(photo)
    photo.write_bytes(bytes(x ^ 0x55 for x in was[:64]) + was[64:])
    os.utime(photo, ns=(times.st_atime_ns, times.st_mtime_ns))
    noted = json.loads(json.dumps(good))
    e = noted["renames"][-1]
    e.update({"problems": [f"could not verify {moved['to']}"], "finished": e["finished"] + " (finished on a later run)"})
    for m in e["moves"]:
        m.pop("ident", None)
    log.write_text(json.dumps(noted), encoding="utf-8")
    code, out = sc.second(b, to, "--check", "--json")
    said = last_json(out).get("words", "")
    check("it still stands: refused, and the line says a file could not be matched, not that a rename is part way", code == 2
          and last_json(out).get("state") == "mid_rename" and "could not be matched" in said and "part way" not in said and "/" not in said, out[-300:])
    photo.write_bytes(was)
    os.utime(photo, ns=(times.st_atime_ns, times.st_mtime_ns))
    code, out = t.run("rename_shoot.py", b["records"], "--shoot", "s2", "--name", "Another name", env=b["env"])
    check("once the next rename has looked at it again and it checks out, a second copy can be made", code == 0 and asked(b, to) == (0, "ready"), f"{asked(b, to)} {out[-300:]}")
    code, out = sc.second(b, to)
    check("and is", code == 0 and fx.in_line(b, to)[0], out[-300:])
    restore(b, "sorted")
    half = json.loads(json.dumps(good))
    half["renames"][-1].pop("finished")
    log.write_text(json.dumps(half), encoding="utf-8")
    code, out = sc.second(b, to, "--check", "--json")
    check("a rename that is half done is refused, and said as part way", code == 2 and last_json(out).get("state") == "mid_rename"
          and "part way through being renamed" in last_json(out).get("words", ""), out[-300:])
    log.write_text(json.dumps(good), encoding="utf-8")
    ids = [x["id"] for x in json.loads((b["records"] / "shoots.json").read_text(encoding="utf-8"))["shoots"]][:2]
    t.run("join_shoots.py", b["records"], "--shoots", *ids, "--name", "Whole day", env=dict(b["env"], STUDIO_JOIN_CUT_FOR_TESTS="moves:3"))
    check("a join that is half done is refused", asked(b, to) == (2, "mid_join"), str(asked(b, to)))
    for name in ("rename-log.json", "join-log.json", "index.json"):
        restore(b, "sorted")
        (b["records"] / name).write_bytes(b"{ cut sho")
        code, out = sc.second(b, to, "--check", "--json")
        check(f"{name} can't be read: refused as that, never as 'not sorted yet' or 'part way'", code == 2
              and last_json(out).get("state") == "notes_unreadable" and "own notes" in last_json(out).get("words", ""), out[-300:])


def asked(b, to):
    code, out = sc.second(b, to, "--check", "--json")
    return code, last_json(out).get("state")


def a_disk(work, name, fs, size="60m"):
    """A small disk of its own kind, in a file, attached inside the test's own folder (a Mac only, never under
    /Volumes). (its folder, a function that takes it away), or (None, None)."""
    if sys.platform != "darwin":
        return None, None
    img, at = work / f"{name}.sparseimage", work / f"mnt {name}"
    at.mkdir()
    try:
        subprocess.run(["hdiutil", "create", "-size", size, "-type", "SPARSE", "-fs", fs, "-volname", name, str(img)],
                       check=True, capture_output=True, timeout=90)
        subprocess.run(["hdiutil", "attach", str(img), "-nobrowse", "-noautoopen", "-mountpoint", str(at)], check=True, capture_output=True, timeout=90)
    except (OSError, subprocess.SubprocessError):
        return None, None

    def away():
        for more in ([], [], ["-force"]):
            if subprocess.run(["hdiutil", "detach", str(at), *more], capture_output=True, timeout=90).returncode == 0:
                return
            time.sleep(1)
    return at, away


def follow_now(b):
    return t.run("second_copy.py", "follow", b["records"], "--json", env=b["env"])


def d21(b, to):
    print("D21  A drive that tells capital letters apart")
    import second_copy
    names, d = second_copy.Names(), b["base"]
    names.dirs = {str(d): {"x.jpg": ["x.JPG", "X.JPG"], "y.jpg": ["y.JPG"]}}
    check("Names: two listed spellings are two files, one listed spelling is one",
          hasattr(names, "apart") and names.apart(d / "x.JPG", d / "X.JPG") and not names.apart(d / "y.JPG", d / "Y.JPG")
          and names.has(d / "X.JPG") == "X.JPG" and names.has(d / "Y.JPG") == "y.JPG" and not names.exact(d / "Y.JPG"))
    at, away = a_disk(b["base"].parent, "Caps", "Case-sensitive APFS")
    if not at:
        sc.SKIPPED.append("D21 on a real case-sensitive disk")
        print("  SKIP  D21 on a real case-sensitive disk   [none can be made here]", flush=True)
        return
    try:
        restore(b, "sorted")
        row = dict(rows(b)[-1], path=str(at), name="Caps", shown="Caps", id=None)
        set_rows(b, rows(b) + [row])
        env = b["env"]
        code, out = t.run("rename_shoot.py", b["records"], "--shoot", "s2", "--files", "garcia", env=env)
        code, out = sc.second(b, at)
        folder = at / shoot_folder(b, "s2")
        check("(a copy on it, one shoot's files called garcia_0001 and on)", code == 0 and sorted(x.name for x in folder.iterdir())[0].startswith("garcia_0001"), out[-300:])
        # both ways round: which of the two spellings the folder lists last decided what the old code did
        for was, new in (("garcia", "Garcia"), ("Garcia", "garcia")):
            ours_then = {x.name: x.read_bytes() for x in folder.iterdir()}
            for x in list(ours_then):
                (folder / x.replace(was, new)).write_bytes(b"their own file, nothing to do with the backup")
            code, out = t.run("rename_shoot.py", b["records"], "--shoot", "s2", "--files", new, env=env)
            code, out = follow_now(b)
            now = {x.name: x.read_bytes() for x in folder.iterdir()}
            check(f"{was} to {new}: their files under the new spelling are not written over, and every file of the copy is as it was",
                  all(now.get(k) == v for k, v in ours_then.items()) and sum(v.startswith(b"their own") for v in now.values()) == len(ours_then), str(sorted(now)))
            check("and it is said that something is in the way", code == 1 and last_json(out).get("state") == "problem"
                  and "something else already has a name" in last_json(out).get("words", ""), out[-300:])
            for x in folder.iterdir():
                if x.name.startswith(new):
                    x.unlink()
            code, out = follow_now(b)
            check("once they are gone the copy takes the new capitals, on this drive too", code == 0 and fx.in_line(b, at)[0]
                  and all(x.name.startswith(new) for x in folder.iterdir()), out[-300:])
        # a whole folder that only changes its capitals, with a folder of theirs under that spelling
        for kind in ("a folder of theirs with a file in it", "an empty folder of theirs"):
            name = json.loads((b["records"] / "shoots.json").read_text(encoding="utf-8"))
            s2 = next(s for s in name["shoots"] if s["id"] == "s2")
            was = s2["folder"]
            new = was.swapcase()
            (at / new).mkdir()
            if "file" in kind:
                (at / new / "theirs.txt").write_bytes(b"theirs")
            os.rename(b["drive"] / was, b["drive"] / new)
            for rec in ("shoots.json", "index.json", "sort-log.json", "rename-log.json"):
                p = b["records"] / rec
                p.write_text(p.read_text(encoding="utf-8").replace(was + "/", new + "/").replace(f'"{was}"', f'"{new}"'), encoding="utf-8")
            shown = lambda: {k: v for k, v in sc.tree(at).items() if not k.startswith(".")}  # noqa: E731
            then = shown()
            code, out = follow_now(b)
            check(f"{kind}, under the shoot's new spelling: nothing on the drive is moved", code == 1 and shown() == then and (at / new).is_dir(), out[-300:])
            shutil.rmtree(at / new)
            code, out = follow_now(b)
            check("and once it is gone the copy's folder takes the new capitals", code == 0 and new in os.listdir(at) and was not in os.listdir(at), out[-300:])
    finally:
        sc.follow_job_done(b)
        away()
    restore(b, "copied")
    code, out = t.run("rename_shoot.py", b["records"], "--shoot", "s1", "--name", "RENAMED beach", env=b["env"])
    code, out = follow_now(b)
    check("ordinary: a rename that only changes capitals, on an ordinary drive, is followed as before", code == 0 and fx.in_line(b, to)[0], out[-300:])


def t15(b, to):
    print("T15  An accented name the drive spells its own way")
    at, away = a_disk(b["base"].parent, "Old", "HFS+")
    if not at:
        sc.SKIPPED.append("T15 on a real Mac OS Extended disk")
        print("  SKIP  T15 on a real Mac OS Extended disk   [none can be made here]", flush=True)
        return
    try:
        st = at / ".studio" / "x"
        (at / "Caf\u00e9").mkdir()
        st.mkdir(parents=True)
        (at / "Caf\u00e9" / "Zo\u00eb.JPG").write_bytes(b"12345")
        listed = os.listdir(at / "Caf\u00e9")
        rel = "Caf\u00e9/Zo\u00eb.JPG"
        files = {"Zo\u00eb.JPG": {"size": 5, "sha256": "x"}}
        (st / "manifest.json").write_text(json.dumps({"finished": "2026-12-01T10:00:00", "files": files}), encoding="utf-8")
        (st / "index.json").write_text(json.dumps({"photos": [{"original": "Zo\u00eb.JPG", "file": rel}]}), encoding="utf-8")
        check("(the drive lists the name in another spelling than the record's)", listed and listed != ["Zo\u00eb.JPG"], str(listed))
        check("the photo is in place, not gone", ask(b, "s.not_in_place(sys.argv[1], sys.argv[2])", at, st) == [0, 1], str(ask(b, "s.not_in_place(sys.argv[1], sys.argv[2])", at, st)))
        os.rename(at / rel, at / "Caf\u00e9" / "zo\u00eb.JPG")
        check("ordinary: another name (other capitals) is still not that file", ask(b, "s.not_in_place(sys.argv[1], sys.argv[2])", at, st) == [1, 1])
    finally:
        away()


def t22(b, to):
    print("T22  The computer's own disk is full")
    restore(b, "sorted")
    code, out = sc.second(b, to, "--json", env=dict(b["env"], STUDIO_OWN_DISK_FREE_FOR_TESTS="1000000"))
    check("said in plain words before anything is written", code == 2 and last_json(out).get("state") == "disk_full" and "own disk is full" in last_json(out).get("words", "")
          and not any(to.iterdir()) and not rec_path(b).exists(), out[-300:])
    code, out = sc.second(b, to, "--check", "--json", env=dict(b["env"], STUDIO_OWN_DISK_FREE_FOR_TESTS=str(60 * 1024 ** 2)))
    check("ordinary: with room there nothing is said", code == 0 and last_json(out).get("state") == "ready", out[-300:])


def t32(b, to):
    print("T32  A file over 4 GB and a drive that can't hold one")
    restore(b, "sorted")
    got = rows(b)
    next(r for r in got if r["name"] == "LaCie")["format"] = "FAT32"
    set_rows(b, got)
    code, out = sc.second(b, to, "--check", "--json")
    check("ordinary: a FAT32 drive and no such file: ready", code == 0 and last_json(out).get("state") == "ready", out[-300:])
    m = json.loads((b["records"] / "manifest.json").read_text(encoding="utf-8"))
    key = next(k for k in m["files"] if k.endswith(".JPG"))
    m["files"][key]["size"] = 6 * GB
    (b["records"] / "manifest.json").write_text(json.dumps(m, indent=1), encoding="utf-8")
    code, out = sc.second(b, to, "--json")
    check("a 6 GB file: refused before a byte, and the drive is said to be the reason", code == 2 and last_json(out).get("state") == "too_big"
          and last_json(out).get("words", "").startswith("LaCie is formatted in a way") and not any(to.iterdir()), out[-300:])
    next(r for r in got if r["name"] == "LaCie")["format"] = "exFAT"
    set_rows(b, got)
    code, out = sc.second(b, to, "--check", "--json")
    check("ordinary: a drive with no such limit is never refused for it", last_json(out).get("state") != "too_big", out[-300:])


# ---------------------------------------------------------------- all of it

# ---------------------------------------------------------------- what the two reviewers found (Dec 23)

def set_id(b, name, new_id):
    got = rows(b)
    for r in got:
        if r["name"] == name:
            r["id"] = new_id
    set_rows(b, got)


def pressed(b, to, *more):
    code, out = sc.second(b, to, "--json", *more)
    return code, last_json(out), out


def erased(b, to):
    print("Review: the second drive was erased (a new ID), or another drive of the same name is plugged in")
    W = __import__("second_copy").OUR_WORDS
    for sub in ("", "Backups"):
        restore(b, "sorted")
        give_ids(b)
        place = to / sub
        place.mkdir(exist_ok=True)
        sc.second(b, place)
        shutil.rmtree(to)
        to.mkdir()
        set_id(b, "LaCie", "ID-AFTER-ERASE")
        st, q = sc.status_of(b), quick_of(b)
        where = "in a folder on it" if sub else "at its top"
        check(f"erased, the copy had been {where}: not 'every one checked' any more, by both looks, and the line says what to do",
              st.get("state") == "stopped" and st.get("lost") == "all" and st.get("line") == q.get("line") == W["lost_other"].format(drive="LaCie")
              and q.get("lost") == "all" and q.get("lists", 9) <= 1, f"{st} {q}")
        code, got, out = pressed(b, to)
        check("the press on that very drive makes a new one, and the lost one stays on record", code == 0 and fx.in_line(b, to)[0] and sc.status_of(b).get("state") == "done"
              and record(b)["drive"]["id"] == "ID-AFTER-ERASE" and [x["drive"]["id"] for x in record(b)["earlier"]] == ["ID-LACIE"], out[-300:])
    # another LaCie in place of the right one: nothing is concluded beyond what is said, and another drive is not taken
    restore(b, "sorted")
    give_ids(b)
    sc.second(b, to)
    real = to.with_name("in a drawer")
    os.rename(to, real)
    to.mkdir()
    (to / "my stuff").mkdir()
    set_id(b, "LaCie", "ID-ANOTHER")
    ssd = sc.new_drive(b, "New SSD")
    m0 = raw(b["records"] / "manifest.json")
    code, got, out = pressed(b, ssd)
    check("another drive is refused, in words that name both ways on, with the list as it was",
          code == 2 and got.get("state") == "lost_elsewhere" and "If it's another drive" in got.get("words", "") and raw(b["records"] / "manifest.json") == m0, out[-300:])
    shutil.rmtree(to)
    os.rename(real, to)
    set_id(b, "LaCie", "ID-LACIE")
    check("the right one back: made, as before", sc.status_of(b).get("state") == "done" and sc.status_of(b).get("lost") == "")
    os.rename(to, real)
    got = [r for r in rows(b) if r["name"] != "LaCie"]
    set_rows(b, got)
    check("ordinary: simply unplugged: made, as before, by both looks", sc.status_of(b).get("state") == "done" and quick_of(b).get("state") == "done")
    card2 = sc.new_drive(b, "LaCie")
    (card2 / "DCIM" / "100CANON").mkdir(parents=True)
    set_id(b, "LaCie", "ID-A-CARD")
    check("ordinary: a memory card of that name is not taken for the drive", sc.status_of(b).get("state") == "done", str(sc.status_of(b)))
    shutil.rmtree(card2)
    os.rename(real, to)
    # the right drive, by its own ID, with none of it there
    set_id(b, "LaCie", "ID-LACIE")
    for f in sc.shoot_folders(b["records"]):
        os.rename(to / f, to / (f + " OLD"))
    st = sc.status_of(b)
    check("their folders renamed by hand on the right drive: 'I can't find it', never that it is gone", st.get("line") == W["lost_all"].format(drive="LaCie")
          and "renamed" in st["line"] and "no longer" not in st["line"], str(st))


def same_evening(b, to):
    print("Review, D8: a photo saved again a whole number of hours after it was taken")
    from datetime import datetime
    restore(b, "sorted")
    idx = json.loads((b["records"] / "index.json").read_text(encoding="utf-8"))["photos"]
    f = b["drive"] / next(p for p in idx if p["original"].endswith(".JPG"))["file"]
    taken = f.stat().st_mtime
    m = sc.manifest(b)
    m["finished"] = datetime.fromtimestamp(taken + 3600).isoformat(timespec="seconds")
    (b["records"] / "manifest.json").write_text(json.dumps(m), encoding="utf-8")
    f.write_bytes(f.read_bytes() + b"rating")
    for off in (3 * 3600 + 1, 3 * 3600 + 600):
        os.utime(f, (taken + off, taken + off))
        check(f"saved again {off} s after it was taken, the backup long finished: saved again, card in or out",
              changed(b) == changed(b, b["card"]) == {"saved_again": 1, "damaged": 0}, f"{changed(b)} {changed(b, b['card'])}")
    os.utime(f, (taken, taken))
    check("its time still the one it was taken at: damaged", changed(b) == changed(b, b["card"]) == {"saved_again": 0, "damaged": 1}, str(changed(b)))


def unproved_again(b, to):
    print("Review, D22: the drive pulled while an unproved file is read, and an unproved file on a name another needs")
    if os.name != "nt" and os.geteuid() != 0:       # pc-ok: a path that can't be made again is a Mac's own permissions
        restore(b, "copied")
        away = to.with_name("LaCie (pulled out)")
        os.rename(to, away)
        sc.rename(b, "s2", "Garcia family")
        os.rename(away, to)
        rec = record(b)
        key = sorted(k for k, r in rec["files"].items() if k.endswith(".JPG") and r["at"].split("/")[0] not in sc.shoot_folders(b["records"]))[0]
        spoil(to / rec["files"][key]["at"])
        driven(b, "renumbers", 0, "", "follow", b["records"], "--json")
        fx.snap(b, "unproved")
        for n in (1, 2):
            restore(b, "unproved")
            was = record(b)["files"][key]
            try:
                code, out = driven(b, "pull-read", n, to, b["records"], "--to", to, "--json")
            finally:
                os.chmod(to.parent, 0o755)
            now = record(b)["files"][key]
            if "PULLED" in out:
                os.rename(away, to)
                bare = [{x: v for x, v in r.items() if x != "left"} for r in (was, now)]      # ("left": which bad file was last looked at)
                check(f"pulled at read {n}: the copy stops, and that file is still on record as this copy's own, not proved",
                      code in (1, 3) and bare[0] == bare[1] and "stopped answering" in out, f"{code} {now} {out[-200:]}")
            code, got, out = pressed(b, to)
            check("... and with the drive back one press finishes it", code == 0 and fx.in_line(b, to)[0] and sc.status_of(b).get("state") == "done", out[-300:])
    for press in (False, True):
        restore(b, "copied")
        rec, by = record(b), {}
        for k in sorted(rec["files"]):
            if k.endswith(".JPG"):
                by.setdefault(rec["files"][k]["at"].split("/")[0], []).append(k)
        x, y = max(by.values(), key=len)[:2]
        spoil(to / rec["files"][x]["at"])
        rec["files"][x].update(unproved=True, ok=False)
        for f in (rec_path(b), b["records"] / PREV):
            f.write_text(json.dumps(rec, indent=1), encoding="utf-8")
        ip = b["records"] / "index.json"
        ix = json.loads(ip.read_text(encoding="utf-8"))
        row = {p["original"]: p for p in ix["photos"]}
        a1, a2 = row[x]["file"], row[y]["file"]
        os.rename(b["drive"] / a1, b["base"] / "swap")
        os.rename(b["drive"] / a2, b["drive"] / a1)
        os.rename(b["base"] / "swap", b["drive"] / a2)
        row[x]["file"], row[y]["file"] = a2, a1
        ip.write_text(json.dumps(ix), encoding="utf-8")
        if not press:
            code, out = t.run("second_copy.py", "follow", b["records"], "--json", env=b["env"])
            now = record(b)["files"]
            check("two photos' names swapped, one of them unproved: the follow gives both their names, and still says which is not proved",
                  last_json(out).get("moved") == 2 and now[x]["at"] == a2 and now[y]["at"] == a1 and now[x].get("unproved") is True and now[x]["ok"] is False
                  and Path(a2).name in last_json(out).get("words", ""), f"{out[-300:]} {now[x]}")
        code, got, out = pressed(b, to)
        check(f"Make a second copy {'straight away' if press else 'after it'} mends it", code == 0 and fx.in_line(b, to)[0] and sc.status_of(b).get("state") == "done", out[-300:])


def nothing_to_mend(b, to):
    print("Review, D2: a press that can mend nothing leaves the backup's list as it was")
    restore(b, "copied")
    files = record(b)["files"]
    key, other = sorted(k for k in files if k.endswith(".JPG"))[:2]
    p = to / files[key]["at"]
    body = p.read_bytes()
    p.write_bytes(body + b"x")
    m0 = raw(b["records"] / "manifest.json")
    code, got, out = pressed(b, to)
    check("a file they changed on the second drive: refused in plain words that say the way on; the list still says there is a second copy",
          code == 2 and got.get("state") == "changed_there" and "move it out" in got.get("words", "") and raw(b["records"] / "manifest.json") == m0
          and sc.safe_of(b).get("second") is True, out[-300:])
    p.write_bytes(body)
    check("the file put back as it was: made again, with no press", sc.status_of(b).get("state") == "done", str(sc.status_of(b)))
    p.write_bytes(body + b"x")
    os.rename(p, b["base"] / "theirs.jpg")
    code, got, out = pressed(b, to)
    check("moved out of the folder, as the line says: the press copies the backup's own there again", code == 0 and p.read_bytes() == body and sc.status_of(b).get("state") == "done", out[-300:])
    # one photo taken off both drives
    restore(b, "copied")
    sc.pull_card(b)
    (to / files[key]["at"]).unlink()
    (b["drive"] / sc.rel_of(b)[key]).unlink()
    m0 = raw(b["records"] / "manifest.json")
    st = sc.status_of(b)
    code, got, out = pressed(b, to)
    check("a photo taken off both drives: as made as it was, the line says so and promises nothing, the list as it was",
          st.get("state") == "done" and st.get("lost") == "" and "from both" in st.get("line", "") and "copy just what's missing" not in st["line"]
          and code == 0 and got.get("state") == "has_one" and raw(b["records"] / "manifest.json") == m0, f"{st} {out[-300:]}")
    (to / files[other]["at"]).unlink()
    st = sc.status_of(b)
    check("and another gone from the second drive alone: one is missing, not two", st.get("lost") == "some" and st.get("line", "").startswith("1 of the "), str(st))
    code, got, out = pressed(b, to)
    check("the press copies that one, and the copy is made again", code == 0 and (to / files[other]["at"]).is_file() and sc.manifest(b).get("second")
          and sc.status_of(b).get("state") == "done", out[-300:])
    restore(b, "copied")
    (to / files[key]["at"]).unlink()
    (b["drive"] / sc.rel_of(b)[key]).unlink()
    (b["records"] / "index.json").write_bytes(b"{ cut sho")
    check("the record of where the photos are can't be read: never said as taken off both drives", "from both" not in sc.status_of(b).get("line", "") and sc.status_of(b).get("lost") == "some")


def in_a_folder(b, to):
    print("Review, D2: a copy kept in a folder on the drive is completed there, whatever folder of the drive is picked")
    restore(b, "sorted")
    sub = to / "Backups"
    sub.mkdir()
    sc.second(b, sub)
    at = record(b)["files"]
    two = [sub / at[k]["at"] for k in sorted(at) if k.endswith(".JPG")][:2]
    for p in two:
        p.unlink()
    code, out = driven(b, "kill-after-copy", 1, "", b["records"], "--to", to)
    check("(the top of the drive picked, and killed after one file)", "KILLED" in out and two[0].is_file() != two[1].is_file(), out[-300:])
    code, got, out = pressed(b, to)
    check("picked at the top of the drive: the missing files go back into its own folder, and nothing is put at the top",
          code == 0 and fx.in_line(b, sub)[0] and [x.name for x in to.iterdir()] == ["Backups"] and sc.status_of(b).get("state") == "done", out[-300:])


def reader_before(b, to):
    print("Review, D5: a copy begun before the question existed is asked about too")
    restore(b, "killed")
    got = rows(b)
    for r in got:
        if r["name"] == "LaCie":
            r["removable"] = True
    set_rows(b, got)
    code, got, out = pressed(b, to)
    check("a stopped copy on a drive in a card reader, with no yes on record: asked", code == 2 and got.get("state") == "in_reader", out[-300:])
    code, got, out = pressed(b, to, "--asked")
    check("with the yes it is carried on, and the yes is on its record", code == 0 and record(b).get("asked") is True and fx.in_line(b, to)[0], out[-300:])
    restore(b, "copied")
    check("ordinary: a drive that is in no reader: nothing about a question on record", "asked" not in record(b))


def small_ones(b, to):
    print("Review, the notes")
    # a copy that went right through but for a culled photo is not read again at each press
    restore(b, "sorted")
    sc.pull_card(b)
    key = sorted(k for k in sc.manifest(b)["files"] if k.endswith(".JPG"))[1]
    os.rename(b["drive"] / sc.rel_of(b)[key], b["base"] / "culled.jpg")
    seen = []
    for _ in range(3):
        code, out = driven(b, "count-reads", 0, str(to), b["records"], "--to", to)
        seen.append((code, reads(out)))
    check("D15: a copy that ended by itself with one photo culled: the next presses read nothing again", [c for c, _ in seen] == [1, 1, 1] and [n for _, n in seen[1:]] == [0, 0], str(seen))
    os.rename(b["base"] / "culled.jpg", b["drive"] / sc.rel_of(b)[key])
    code, got, out = pressed(b, to)
    check("and with the photo back it is finished", code == 0 and fx.in_line(b, to)[0], out[-300:])
    # what was set aside on carrying on is said
    restore(b, "killed")
    k = next(k for k, r in sorted(record(b)["files"].items()) if r.get("ok") and k.endswith(".JPG"))
    spoil(to / record(b)["files"][k]["at"])
    code, got, out = pressed(b, to)
    check("D15: a file that no longer matched, set aside and copied again: the closing line says so", code == 0 and "kept in a hidden folder on LaCie" in got.get("words", ""), out[-300:])
    # the very first save already has a version before
    restore(b, "sorted")
    code, out = driven(b, "kill-at-start", 0, "", b["records"], "--to", to)
    damage(rec_path(b), "empty")
    held = record_state(b)
    code, got, out = pressed(b, to)
    check("T38: the record damaged right after the start: stood in for, and the copy is carried on", held == "prev" and code == 0 and fx.in_line(b, to)[0], f"{held} {out[-300:]}")
    # pulled mid-copy where the path can be made again
    restore(b, "sorted")
    away = to.with_name("LaCie (pulled out)")
    code, out = driven(b, "pull-copy", 4, to, b["records"], "--to", to)
    check("D7: the drive pulled mid-copy, the rest gone into a plain folder of its name: never called made", code == 3 and not sc.manifest(b).get("second")
          and sc.status_of(b).get("state") == "stopped", out[-300:])
    if away.exists():
        shutil.move(str(to), str(b["base"] / "plain folder"))
        os.rename(away, to)
    code, got, out = pressed(b, to)
    check("and with the drive back it is finished", code == 0 and fx.in_line(b, to)[0], out[-300:])


def record_state(b):
    return ask(b, "s.read_record(sys.argv[1], wait=0.1)[1]", b["records"])


# ---------------------------------------------------------------- the joined code: the areas around it, for real

def again(b, *more):
    return t.run("night.py", "--source", b["card"], "--no-peeks", *more, env=b["env"])


def night_and_job(b, to):
    print("JOINED  'backup now' with the same card in, and the page's job: night.py, cards.py and backup_job.py on this file's answers")
    says = json.loads(sc.py("import json, night; print(json.dumps(night.SAYS))", env=b["env"])[1].strip().splitlines()[-1])
    begins = lambda out, key: any(x.startswith(says[key]) for x in out.splitlines())  # noqa: E731
    job = lambda: ask_of(b, "backup_job", "s.in_place(sys.argv[1], sys.argv[2])", b["drive"], b["records"])  # noqa: E731
    look = lambda: {k: v for k, v in sc.tree(b["drive"]).items() if not k.startswith(".studio/")}  # noqa: E731
    restore(b, "sorted")
    then = look()
    code, out = again(b)
    check("ordinary: already safe, nothing copied; the job says in place", code == 0 and begins(out, "already") and look() == then and job() is True, out[-400:])
    ids = [x["id"] for x in json.loads((b["records"] / "shoots.json").read_text(encoding="utf-8"))["shoots"]][:2]
    t.run("join_shoots.py", b["records"], "--shoots", *ids, "--name", "Whole day", env=dict(b["env"], STUDIO_JOIN_CUT_FOR_TESTS="moves:3"))
    then = look()
    code, out = again(b)
    check("a join is half done: that has to finish first (exit 2), not one file copied; the job can't tell", code == 2 and begins(out, "join")
          and look() == then and job() is None, f"{code} {job()} {out[-400:]}")
    restore(b, "sorted")
    for x in ("manifest.json", "manifest.prev.json"):
        (b["records"] / x).write_bytes(b"")
    then = look()
    code, out = again(b)
    check("the backup's list of files can't be read: can't tell (exit 2), not one file copied; nor can the job", code == 2 and begins(out, "cant_tell")
          and look() == then and job() is None, f"{code} {job()} {out[-400:]}")
    restore(b, "sorted")
    (b["records"] / "rename-log.json").write_bytes(b"{ cut sho")
    (b["records"] / "rename-log.prev.json").unlink()          # (with it, the version before says what still has to finish)
    then = look()
    code, out = again(b)        # (BR1: it is where a photo found damaged would be named, so it is never "already safe" while it can't be read)
    check("the list of renames can't be read and every photo is in place: can't tell, never 'already safe', never 'a rename has to finish', not one file copied",
          code == 2 and begins(out, "cant_tell") and look() == then, f"{code} {out[-400:]}")
    lost = next(p for p in sorted(b["drive"].rglob("*.JPG")) if ".studio" not in p.parts)
    os.rename(lost, b["base"] / "moved away.jpg")
    then = look()
    code, out = again(b)
    check("and with a photo not where it was as well: can't tell, not one file copied", code == 2 and begins(out, "cant_tell") and look() == then, f"{code} {out[-400:]}")
    restore(b, "sorted")
    pics = sorted(p for p in b["drive"].rglob("*.JPG") if ".studio" not in p.parts)
    pics[0].write_bytes(pics[0].read_bytes() + b" edited")
    code, out = again(b)
    check("a photo they saved again: still already safe", code == 0 and begins(out, "already"), out[-400:])
    st = os.stat(pics[1])
    pics[1].write_bytes(pics[1].read_bytes()[:40])
    os.utime(pics[1], ns=(st.st_atime_ns, st.st_mtime_ns))
    then = look()
    code, out = again(b)
    check("a damaged one: said as damaged, never already safe, nothing copied unasked", code == 0 and begins(out, "damaged") and not begins(out, "already") and look() == then, out[-400:])


def ask_of(b, module, code, *args):
    c, out = sc.py(f"import json, sys, {module} as s; print(json.dumps({{'got': {code}}}))", *args, env=b["env"])
    return last_json(out).get("got", out[-300:])


def the_pages(b, to):
    print("JOINED  Your backups and the report, on this file's answers (backups_page.py, report_page.py)")
    restore(b, "copied")
    give_ids(b)
    sc.py("import second_copy; second_copy.follow_all()", env=b["env"])
    quick = lambda: ask_of(b, "backups_page", "s._quick_look(sys.argv[1])", b["records"])  # noqa: E731
    now = lambda: ask_of(b, "report_page", "(lambda m: [bool(s.second_now(m, sys.argv[1])[0]), s.second_trouble(s.second_now(m, sys.argv[1])[1])])"
                                           "(json.load(open(sys.argv[1] + '/manifest.json')))", b["records"])  # noqa: E731
    check("ordinary: the copy is there: nothing to say, and the report calls it made", quick() == "" and now() == [True, ""], f"{quick()} {now()}")
    away = to.with_name("LaCie (out)")
    os.rename(to, away)
    kept = rows(b)
    set_rows(b, [r for r in kept if r["name"] != "LaCie"])
    check("its drive is not plugged in: nothing to say, as before", quick() == "" and now()[0] is True, f"{quick()} {now()}")
    set_rows(b, kept)
    to.mkdir()
    line = quick()
    check("its drive is there and the copy is not: both say so, in whole sentences and with no path", isinstance(line, str) and line.endswith((".", "one."))
          and "/" not in line and now() == [False, line], f"{line} {now()}")


# Your backups open the whole time: its list of what is on the second drive is remembered, then the drive changes.
WATCHING = """
import json, os, subprocess, sys, time
import backups_page as p, second_copy as s
records, to, step = sys.argv[1], sys.argv[2], json.loads(sys.argv[3])
s.top_names(to)
first = p._quick_look(records)
r = subprocess.run([sys.executable] + step, capture_output=True, encoding="utf-8", errors="replace")
said = []
for _ in range(150):
    said.append(p._quick_look(records))
    if s.status(records)["state"] == "done" and not s.follow_open(records) if hasattr(s, "follow_open") else len(said) > 40:
        break
    time.sleep(0.1)
said.append(p._quick_look(records))
print(json.dumps({"code": r.returncode, "first": first, "said": sorted(set(said))}))
"""


def watched(b, to, *step):
    return last_json(sc.py(WATCHING, b["records"], to, json.dumps([str(x) for x in step]), env=b["env"])[1])


def looked_fresh(b, to):
    print("O1, R4  Your backups never calls a healthy second copy gone from what it remembers of the drive")
    restore(b, "sorted")
    d = watched(b, to, t.SCRIPTS / "second_copy.py", b["records"], "--to", to)
    check("a copy made onto a drive the page looked at a moment ago (a second card of the evening): never said to be gone",
          d.get("code") == 0 and d.get("said") == [""], str(d))
    restore(b, "copied")
    both = "import subprocess, sys\nfor s, n in (('s1', 'Smith Family'), ('s2', 'Kim')):\n    r = subprocess.run([sys.executable, sys.argv[1], sys.argv[2], '--shoot', s, '--name', n])\nsys.exit(r.returncode)"
    d = watched(b, to, "-c", both, t.SCRIPTS / "rename_shoot.py", b["records"])
    check("a rename with the page open: the second copy, its folder under the new name, is never said to be gone",
          d.get("code") == 0 and d.get("first") == "" and d.get("said") == [""], str(d))
    check("(the ordinary end: the second drive has the new name)", sc.follow_job_done(b) and quick_of(b).get("state") == "done", str(quick_of(b)))

    restore(b, "copied")
    shoot = to / shoot_folder(b, "s1")
    away = to / "somewhere else"
    code, out = sc.py("import json, os, sys\nimport backups_page as p\na = p._quick_look(sys.argv[1])\nos.rename(sys.argv[2], sys.argv[3])\np._QUICK.clear()\np.second_copy = __import__('second_copy')\n"
                      "p.second_copy._TOPS.clear()\nb = p._quick_look(sys.argv[1])\nos.rename(sys.argv[3], sys.argv[2])\np.second_copy._TOPS.clear()\nc = p._quick_look(sys.argv[1])\nprint(json.dumps({'a': a, 'b': b, 'c': c}))",
                      b["records"], shoot, away, env=b["env"])
    d = last_json(out)
    check("one shoot's folder gone from the second drive: the row says so (R4), as the report does", d.get("a") == "" and "no longer there" in str(d.get("b")), out[-400:])
    check("... and once it is back the row is right at the next look: 'gone' is never remembered", d.get("c") == "", str(d))


def the_server(b, to):
    print("JOINED  The report's server: a drive in a card reader (serve_report.py)")
    import http.client
    import socket
    restore(b, "sorted")
    lexar = sc.new_drive(b, "LEXAR")
    got = rows(b)
    got[-1].update({"removable": True, "id": "ID-LEXAR"})
    set_rows(b, got)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    srv = subprocess.Popen([sys.executable, str(t.SCRIPTS / "serve_report.py"), str(b["records"]), "--port", str(port)],
                           env=t.child_env(b["env"]), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, encoding="utf-8", errors="replace")

    def talk(method, path, body=None):
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=120)
        c.request(method, path, None if body is None else json.dumps(body),
                  {"Content-Type": "application/json", "Origin": f"http://127.0.0.1:{port}", "Sec-Fetch-Site": "same-origin"})
        r = c.getresponse()
        raw_ = r.read().decode("utf-8")
        c.close()
        return r.status, (json.loads(raw_) if raw_.strip().startswith("{") else raw_)
    try:
        srv.stdout.readline()
        code, d = talk("GET", "/second-drives")
        by = {x["name"]: x for x in d["drives"]}
        check("the page is given the line and the question for that drive, nothing for the other, and no path", code == 200 and by["LEXAR"].get("confirm") is True
              and by["LEXAR"]["line"].startswith("LEXAR is in a card reader.") and "confirm" not in by["LaCie"] and "path" not in by["LEXAR"], str(d))
        code, d = talk("POST", "/second-copy", {"drive": by["LEXAR"]["i"], "name": "LEXAR"})
        check("pressed without their yes: refused, nothing written", code == 409 and "card reader" in d.get("words", "") and not any(lexar.iterdir()), f"{code} {d}")
        code, d = talk("POST", "/second-copy", {"drive": by["LEXAR"]["i"], "name": "LEXAR", "asked": True})
        check("with it: the copy starts", code == 200 and d.get("ok") is True, f"{code} {d}")
        st, end = {}, time.time() + 90
        while time.time() < end and st.get("state") != "done":
            time.sleep(0.4)
            st = talk("GET", "/second-status")[1]
        check("and is made, and the page is told so", st.get("state") == "done" and st.get("made") and fx.in_line(b, lexar)[0], str(st))
    finally:
        srv.kill()
        srv.communicate()
    check("(the server's job is done before the next part)", sc.follow_job_done(b))


def turned_later(b, to):
    print("JOINED  Video clips turned upright on the photo drive after the second copy was made (the real clips.py)")
    import drive_safety_bytes_check as by
    work = b["base"].parent / "turned"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir()
    k = by.Backup(work, "late", turns=(0, 0, 0))
    k.decide()
    code, out = k.night()
    records = k.drive / ".studio" / k.session.name
    if code != 0 or not records.is_dir():
        check("(a pretend card of three clips is backed up and put away)", False, f"{code} {out[-600:]}")
        return
    k.st, k.turns = records, (90, 90, 270)
    lacie = work / "LaCie"
    lacie.mkdir()
    row = {"total": 2000 * GB, "free": 1000 * GB, "system": False, "removable": False}
    Path(k.env["STUDIO_DRIVES_FOR_TESTS"]).write_text(json.dumps([dict(row, path=str(p), name=n, shown=n, id="ID-" + n)
                                                                  for p, n in ((k.drive, "Main"), (lacie, "LaCie"))]), encoding="utf-8")
    code, out = by.run("second_copy.py", records, "--to", lacie, env=k.env)
    copies = lambda: sorted(by.sha(p) for p in lacie.rglob("*.MP4"))  # noqa: E731
    cards_own = sorted(k.before.values())
    check("(its second copy is made: the card's own clips)", code == 0 and copies() == cards_own, out[-400:])
    k.say_turns()
    code, out = k.rotate()
    check("(the clips on the photo drive are turned upright afterwards)", code == 0 and all(k.is_turned(i) for i in range(3)), out[-600:])
    status = lambda: by.py("import second_copy\nout(second_copy.status(" + repr(str(records)) + "))", env=k.env)[0] or {}  # noqa: E731
    check("the copy is still made: a clip that is only sideways is not damaged", status().get("state") == "done" and not status().get("lost"), str(status()))
    code, out = by.run("rename_shoot.py", records, "--shoot", "s1", "--name", "Blue chair", env=k.env)
    code, out = by.run("second_copy.py", "follow", records, "--json", env=k.env)
    names = {p.relative_to(lacie).parts[0] for p in lacie.rglob("*.MP4")}
    check("a shoot renamed since: the copy is known for this copy by its sideways clips, and takes the new name", code == 0 and len(names) == 1
          and next(iter(names)).startswith("Blue") and copies() == cards_own and not status().get("behind"), f"{names} {status()} {out[-300:]}")
    # carried on after a stop, the clips are copied again the way up they have now
    rec = json.loads((records / "second-copy.json").read_text(encoding="utf-8"))
    m = json.loads((records / "manifest.json").read_text(encoding="utf-8"))
    for x in ("second", "second_layout", "second_made"):
        m.pop(x, None)
    for e in m["files"].values():
        e.pop("second", None)
    rec.update({"state": "copying"})
    rec.pop("finished", None)
    (records / "manifest.json").write_text(json.dumps(m, indent=1), encoding="utf-8")
    (records / "second-copy.json").write_text(json.dumps(rec, indent=1), encoding="utf-8")
    code, out = by.run("second_copy.py", records, "--to", lacie, env=k.env)
    shown = sorted(by.sha(p) for p in lacie.rglob("*.MP4") if ".studio-second" not in p.parts)
    check("a copy carried on after a stop takes the upright clips, and the sideways ones are kept, not deleted", code == 0
          and shown == sorted(k.manifest(i)["sha256"] for i in range(3)) and set(cards_own) <= set(copies()), out[-400:])
    check("and the card is as it was", k.card_untouched())


def their_notes(b, to):
    print("T19  The backup's own notes can't be read, or are read from the version before")
    restore(b, "copied")
    os.rename(b["records"] / "index.json", b["base"] / "index.kept")
    (b["records"] / "index.json").write_bytes(b"{ cut sho")
    held = sc.tree(to)
    code, got, out = sc.follow(b)
    check("a follow with no list of where the photos are: a problem said, never 'the same folders and names again', nothing moved",
          code == 1 and got.get("state") == "problem" and "own notes" in got.get("words", "")
          and {k: v for k, v in sc.tree(to).items() if ".studio-second" not in k} == {k: v for k, v in held.items() if ".studio-second" not in k}, out[-300:])
    os.replace(b["base"] / "index.kept", b["records"] / "index.json")
    code, got, out = sc.follow(b)
    check("and once it can be read the copy is in line", code == 0 and sc.status_of(b).get("behind") == "", out[-300:])
    # the version before of the backup's list is never left saying there is a copy that is gone, nor none where one is made
    prev = b["records"] / "manifest.prev.json"
    restore(b, "sorted")
    then = raw(b["records"] / "manifest.json")
    code, out = sc.second(b, to)
    check("a copy that is made is in the backup's list and in the version before alike", code == 0 and prev.is_file() and raw(prev) == raw(b["records"] / "manifest.json") != then)
    damage(b["records"] / "manifest.json", "cut short")
    check("so with the list damaged the copy is still said as made", sc.status_of(b).get("state") == "done", str(sc.status_of(b)))
    restore(b, "copied")
    for x in list(to.iterdir()):
        shutil.rmtree(x)
    code, out = driven(b, "kill-after-copy", 3, "", b["records"], "--to", to)
    check("a lost copy being made again: neither says there is one", "KILLED" in out and not sc.manifest(b).get("second")
          and not json.loads(prev.read_text(encoding="utf-8")).get("second"), out[-300:])
    restore(b, "sorted")
    prev.unlink()
    code, out = sc.second(b, to)
    check("ordinary: a backup from before Dec 23, with no version before, gets none", code == 0 and not prev.exists(), out[-200:])


def drive_moved(b, to):
    print("JOINED  T6: the photo drive is plugged in under another name: a waiting copy still catches up (the real card list)")
    restore(b, "copied")
    give_ids(b)
    sc.py("import sys, cards; cards.register(sys.argv[1], sys.argv[2])", b["card"], b["records"], env=b["env"])
    away = to.with_name("LaCie (out)")
    os.rename(to, away)
    code, out = sc.rename(b, "s2", "Named while out")
    check("(a shoot renamed with the second drive out: the copy waits)", sc.record(b).get("follow", {}).get("state") == "waiting", str(sc.record(b).get("follow")))
    os.rename(away, to)
    new = b["drive"].with_name("Big Kahuna 1")
    move_drive(b, b["drive"], new)
    os.rename(b["drive"], new)
    try:
        code, out = t.run("second_copy.py", "follow", "--all", "--json", env=b["env"])
        moved = dict(b, drive=new, records=new / b["records"].relative_to(b["drive"]))
        check("the look every backup starts with finds the backup on its drive, and the copy is brought in line", last_json(out).get("followed") == 1
              and fx.in_line(moved, to)[0], f"{out[-300:]} {fx.in_line(moved, to)[1][:4]}")
    finally:
        os.rename(new, b["drive"])


def made_before(b, to):
    print("T2, N5, T4  Locked copies from an older version, very long names, and one very large file")
    restore(b, "copied")
    pics = [p for p in to.rglob("*.JPG")]
    if sys.platform == "darwin":
        for p in pics:
            os.chflags(p, 0x2)
        code, out = sc.rename(b, "s2", "Unlocked")
        code, out = t.run("rename_shoot.py", b["records"], "--shoot", "s2", "--files", "Garcia", env=b["env"])
        code, got, out = sc.follow(b)
        ok, diff = fx.in_line(b, to)
        left = [p for p in to.rglob("*.JPG")]
        still = sum(1 for p in left if os.stat(p).st_flags & 0x2)
        for p in left:
            os.chflags(p, 0)
        check("a second copy whose photos an older version left locked still takes new names", code == 0 and ok, f"{diff[:4]} {out[-300:]}")
        check("and only the ones that had to move were unlocked", 0 < still < len(left), f"{still} of {len(left)}")
    import second_copy
    d = b["base"].parent / "long"
    d.mkdir(exist_ok=True)
    p = d / ("x" * 245 + ".JPG")
    p.write_bytes(b"not what the backup recorded")
    second_copy.set_aside_unchecked(p)
    check("N5: a copy that failed its check never stays under a photo's name, however long that name is", not p.exists()
          and [x.name for x in d.iterdir()] == [second_copy.backup.short_scratch(p).name], str([x.name[:40] for x in d.iterdir()]))
    was, said, real = second_copy.MOVING_SECONDS, [], second_copy.say
    second_copy.MOVING_SECONDS, second_copy.say = 0.05, said.append
    try:
        big = d / "BIG.MOV"
        with second_copy.moving(big):
            time.sleep(0.3)
        check("T4: a large file whose copy does not move says nothing (the watchdog still stops it)", said == [], str(said))
        with second_copy.moving(big) as beat, open(str(big) + ".studio-partial", "wb") as f:
            for i in range(4):
                f.write(b"x" * 1000)
                f.flush()
                time.sleep(0.08)
            one = len(said)
            for i in range(4):
                beat()
                time.sleep(0.08)
        check("and one that does says so while it is written and while it is read back", one and len(said) > one
              and "copying it" in said[0] and "checking it" in said[-1], str(said))
    finally:
        second_copy.MOVING_SECONDS, second_copy.say = was, real
    code, out = sc.second(b_restored(b, "sorted"), to)
    check("ordinary: a copy of ordinary files prints none of it", code == 0 and "large file" not in out, out[-300:])
    restore(b, "killed")
    slow = ("import time, backup, second_copy\nsecond_copy.MOVING_SECONDS = 0.1\nreal = backup.sha256_of\n"
            "def slowly(p, *a, beat=None, **k):\n    print('READ', flush=True)\n    for i in range(4):\n        time.sleep(0.08)\n        beat and beat()\n    return real(p, *a, beat=beat, **k)\n"
            "backup.sha256_of = slowly\nsys.argv = ['second_copy.py', *sys.argv[1:]]\nsys.exit(second_copy.main())\n")
    code, out = sc.py(slow, b["records"], "--to", to, env=b["env"])
    first = (out.split("reading again what was already copied", 1)[-1].split("READ") + ["", ""])[1]     # the first file read again, up to the next
    check("T4: a very long file being read AGAIN, when a stopped copy is carried on, says it is moving too", code == 0
          and "still on a large file (checking it)" in first, f"{code} {out[-600:]}")


def whole_road(b, to):
    print("JOINED  T15, the whole road: a card with accented names onto a Mac OS Extended drive")
    import unicodedata
    base = b["base"].parent
    at, away = a_disk(base, "Road", "HFS+", "8g")
    if not at:
        sc.SKIPPED.append("T15, the whole road on a real Mac OS Extended disk")
        print("  SKIP  T15, the whole road   [no such disk can be made here]", flush=True)
        return
    try:
        home = base / "road-home"
        home.mkdir()
        listing = base / "road-drives.json"
        row = {"total": 4000 * GB, "free": 2000 * GB, "system": False, "removable": False}
        second = base / "Road two"
        second.mkdir()
        listing.write_text(json.dumps([dict(row, path=str(p), name=n, shown=n, id="ID-" + n) for p, n in ((at, "Road"), (second, "Two"))]), encoding="utf-8")
        env = dict(b["env"], STUDIO_HOME=str(home), STUDIO_DRIVES_FOR_TESTS=str(listing))
        card = base / "ROADCARD"
        for i, p in enumerate(t.make_card(card, groups=(3, 3))):
            os.rename(p, p.with_name(unicodedata.normalize("NFC", f"Zo\u00eb_{i:04d}.JPG")))
        x = next(iter(sorted(card.rglob("*.JPG"))))
        x.with_suffix(".xmp").write_bytes(b"<x:xmpmeta>a rating</x:xmpmeta>")
        before = {p.name: p.read_bytes() for p in card.rglob("*") if p.is_file()}
        t.run("studio_file.py", "set", "--drive", at, "--offered", "1", env=env)
        night = ["night.py", "--source", card, "--name", "road card", "--date", "2026-11-19", "--no-peeks"]
        code, out = t.run(*night, env=env)
        st = at / "2026-11-19 road card" / "_studio"
        groups = json.loads((st / "groups.json").read_text(encoding="utf-8"))["groups"] if code == 4 else []
        (st / "shoots.json").write_text(json.dumps({"decided_by": "test", "shoots": [
            {"id": f"s{i}", "suggested": f"Caf\u00e9 {i}", "groups": [g["id"]], "photos": g.get("count", 0), "recap": "x", "why": "x"}
            for i, g in enumerate(groups, 1)]}), encoding="utf-8") if groups else None
        code, out = t.run(*night, env=env)
        w = dict(b, env=env, drive=at, records=at / ".studio" / "2026-11-19 road card")
        if code or not w["records"].is_dir():
            check("(the pretend backup is sorted and put away on that drive)", False, f"{code} {out[-600:]}")
            return
        m, ix = sc.manifest(w), json.loads((w["records"] / "index.json").read_text(encoding="utf-8"))
        check("(the drive really spells the names another way than the card)", not {x.name for x in at.rglob("Zo*.JPG")} & {Path(k).name for k in m["files"]})   # v26 drive safety: asked of the drive itself; the index keeps the card's own spelling since the sort area's T15
        n = len(m["files"])
        check("every photo is in place", places(w) == {"in": [0, n], "hand": False}, str(places(w)))
        code, out = t.run(*night[:3], "--no-peeks", env=env)
        check("the same card put in again is already safe", code == 0 and "This card is already safe" in out, out[-300:])
        code, out = sc.second(w, second)
        tidy = lambda f: {unicodedata.normalize("NFC", k): v for k, v in f.items()}  # noqa: E731

        def same():
            got = tidy(sc.mirror_tree(second, w["records"].name))
            want = tidy(sc.expected(w["records"], w["records"].name))
            return got == want, sorted(set(got) ^ set(want)) + [k for k in got if k in want and got[k] != want[k]]
        ok, diff = same()
        check("a second copy is made: every file, in the shoots' folders, under the photo drive's names", code == 0 and sc.manifest(w).get("second") and ok, f"{diff[:4]} {out[-400:]}")
        code, out = sc.rename(w, "s1", "Mus\u00e9e")
        if code and "no verified record for" in out:
            # rename_shoot looks each photo up in the list of files by its exact spelling, so it refuses here (nothing
            # moved; the rename lane's own file). The shoot takes its new name by hand, so this file's follow is still tried.
            sc.SKIPPED.append("a real rename_shoot run on that drive: it refuses a name the drive spells another way (rename_shoot.py, plan)")
            print("  SKIP  a real rename_shoot run on that drive   [it refuses: no verified record]", flush=True)
            old = Path(ix["photos"][0]["file"]).parts[0]
            os.rename(at / old, at / "Mus\u00e9e_06-04-26")
            for x in ix["photos"]:
                if x["file"].startswith(old + "/"):
                    x["file"] = "Mus\u00e9e_06-04-26" + x["file"][len(old):]
            fx.save_index(w, ix)
            sh = json.loads((w["records"] / "shoots.json").read_text(encoding="utf-8"))
            for x in sh["shoots"]:
                if x.get("folder") and unicodedata.normalize("NFC", x["folder"]) == unicodedata.normalize("NFC", old):
                    x["folder"] = "Mus\u00e9e_06-04-26"
            (w["records"] / "shoots.json").write_text(json.dumps(sh), encoding="utf-8")
            code, got, out = sc.follow(w)
        ok, diff = same()
        check("a shoot renamed since: the copy follows", code == 0 and ok and places(w)["in"] == [0, n], f"{diff[:4]} {places(w)} {out[-300:]}")
        check("and the card is as it was", {p.name: p.read_bytes() for p in card.rglob("*") if p.is_file()} == before)
    finally:
        away()


def accents_road(b, to):
    """T15, everything at once, on real small disks of the two kinds that spell an accent their own way: a card whose FOLDER
    and photo names carry accents, with sidecars and sideways clips, is backed up, turned, sorted, settled, met again,
    copied to a second drive of the same kind, renamed (the folder, then the files), joined, and its clips put back."""
    for fs, said in (("HFS+", "Mac OS Extended"), ("ExFAT", "exFAT")):
        for look in ("shoots", "time"):
            one_accents_road(b, fs, said, look)


def one_accents_road(b, fs, said, look):
    import unicodedata
    from datetime import datetime
    import drive_safety_bytes_check as by
    print(f"JOINED  T15, folders, photos, sidecars and clips with accents, on {said} drives ({'named by the look' if look == 'shoots' else 'sorted by time'})")
    nfc = lambda x: unicodedata.normalize("NFC", str(x))  # noqa: E731
    base = b["base"].parent / f"accents-{fs.strip('+')}-{look}"
    base.mkdir()
    at, away = a_disk(base, "Main", fs, "8g")
    second, away2 = a_disk(base, "Two", fs, "8g") if at else (None, None)
    if not at or not second:
        sc.SKIPPED.append(f"T15, the road with accented folders and clips on {said}")
        print("  SKIP  the whole of it   [no such disk can be made here]", flush=True)
        if at:
            away()
        return
    try:
        home, drives, card = base / "home", base / "drives.json", base / "CARD"
        home.mkdir()
        row = {"total": 4000 * GB, "free": 2000 * GB, "system": False, "removable": False}
        drives.write_text(json.dumps([dict(row, path=str(p), name=n, shown=n, id="ID-" + n) for p, n in ((at, "Main"), (second, "Two"))]), encoding="utf-8")
        env = dict(b["env"], STUDIO_HOME=str(home), STUDIO_DRIVES_FOR_TESTS=str(drives))
        d = card / "DCIM" / nfc("S\u00e9ance Zo\u00eb")
        for i, p in enumerate(t.make_card(card, groups=(3, 3))):
            d.mkdir(exist_ok=True)
            os.rename(p, d / nfc(f"Zo\u00eb_{i:04d}.JPG"))
        (d / nfc("Zo\u00eb_0000.xmp")).write_bytes(b"<x:xmpmeta>a rating</x:xmpmeta>")
        for i, minute in enumerate((1, 2, 45)):         # two clips with the first photos, one with the second
            by.clip_at(d / nfc(f"Cl\u00e9_{i}.MP4"), datetime(2026, 6, 4, 9, minute, 10).astimezone(), pad=i + 1)
        before = {nfc(p.relative_to(card).as_posix()): p.read_bytes() for p in card.rglob("*") if p.is_file()}
        t.run("studio_file.py", "set", "--drive", at, "--offered", "1", env=env)
        night = ["night.py", "--source", card, "--name", nfc("s\u00e9ance card"), "--date", "2026-11-19", "--no-peeks"] + (["--by-time", "--no-second"] if look == "time" else [])
        day = nfc("2026-11-19 s\u00e9ance card")
        st, records = at / day / "_studio", at / ".studio" / day
        turns = {"Cl\u00e9_0.MP4": 90, "Cl\u00e9_1.MP4": 270, "Cl\u00e9_2.MP4": 90}
        if look == "shoots":
            code, out = t.run(*night, env=env)
            if code != 4:
                check("(the pretend backup stops for its one look)", False, f"{code} {out[-700:]}")
                return
            files = [x["file"] for x in json.loads((st / "index.json").read_text(encoding="utf-8"))["photos"] if x["file"].endswith(".MP4")]
            check("(the drive lists the folder in another spelling than the card's)", all(f != nfc(f) for f in files) and len(files) == 3, str(files))
            groups = json.loads((st / "groups.json").read_text(encoding="utf-8"))["groups"]
            in_group = {f: g["id"] for g in groups for f in g["files"]}
            (st / "clip-sheets.json").write_text(json.dumps({"made": 3, "of": 3, "pages": [], "clips": [
                {"n": i, "file": f, "group": in_group.get(f), "turn": turns[nfc(Path(f).name)], "sure": True} for i, f in enumerate(files, 1)]}), encoding="utf-8")
            code, out = t.run("clips.py", "rotate", st, env=env)
            log = json.loads((st / "clip-rotations.json").read_text(encoding="utf-8"))
            check("before the sort, each sideways clip is found on record and turned (not 'no verified record in the backup')",
                  code == 0 and [x.get("status") for x in log["turns"]] == ["checked"] * 3 and "no verified record" not in out, out[-600:])
            (st / "shoots.json").write_text(json.dumps({"decided_by": "test", "shoots": [
                {"id": f"s{i}", "suggested": nfc(f"Caf\u00e9 {i}"), "groups": [g["id"]], "photos": g.get("count", 0), "recap": "x", "why": "x"}
                for i, g in enumerate(groups, 1)]}), encoding="utf-8")
        code, out = t.run(*night, env=env)
        w = dict(b, env=env, drive=at, records=records)
        tops = sorted(nfc(x.name) for x in at.iterdir() if not x.name.startswith("."))
        check("sorted and put away: only the shoots' folders are left, no emptied card folder and no day folder",
              code == 0 and (records / "settled.json").is_file() and day not in tops and len(tops) == (2 if look == "shoots" else 1), f"{code} {tops} {out[-700:]}")
        if not (records / "settled.json").is_file():
            return
        n = len(sc.manifest(w)["files"])
        check("every file is in place", places(w) == {"in": [0, n], "hand": False}, str(places(w)))
        code, out = t.run(*night, env=env)
        check("the same card put in again is already safe, and nothing is copied", code == 0 and "This card is already safe" in out
              and tops == sorted(nfc(x.name) for x in at.iterdir() if not x.name.startswith(".")), out[-400:])
        (home / "cards.json").unlink()
        if (home / "cards.prev.json").exists():
            (home / "cards.prev.json").unlink()
        code, out = t.run(*night, env=env)
        check("and with the card list lost, it is still found on the drive", code == 0 and ("already safe" in out or "finished and settled" in out)
              and tops == sorted(nfc(x.name) for x in at.iterdir() if not x.name.startswith(".")), out[-500:])

        def same():
            tidy = lambda f: {nfc(k): v for k, v in f.items()}  # noqa: E731
            own = (f"{MIRROR}/{day}/second-copy.prev.json", f"{MIRROR}/{day}/second-copy.json", f"{MIRROR}/{day}/manifest.json")
            got = {k: v for k, v in tidy(sc.mirror_tree(second, records.name)).items() if k not in own and not k.startswith((".fseventsd", ".Spotlight", ".Trashes", f"{MIRROR}/{day}/set-aside/"))}
            want = tidy(sc.expected(records, records.name))
            return got == want, sorted(set(got) ^ set(want)) + [k for k in got if k in want and got[k] != want[k]]
        if look == "shoots":
            log = json.loads((records / "clip-rotations.json").read_text(encoding="utf-8"))["turns"]
            code, out = t.run("clips.py", "rotate", records, env=env)
            again = json.loads((records / "clip-rotations.json").read_text(encoding="utf-8"))["turns"]
            check("after the sort the turned clips are still known as turned, once each", code == 0 and len(log) == len(again) == 3
                  and [x["status"] for x in again] == ["checked"] * 3 and not [x for x in again if x.get("why")], f"{again} {out[-300:]}")
            told = by.py("import clips\nout(len(clips.turned(" + repr(str(records)) + ")))", env=env)[0]
            check("and the report counts three", told == 3, str(told))
        code, out = sc.second(w, second)
        ok, diff = same()
        check("a second copy on another such drive is made: every file, under the same folders and names", code == 0 and sc.manifest(w).get("second") and ok, f"{diff[:4]} {out[-400:]}")
        code, out = t.run(*["second_copy.py", records, "--to", second], env=env)
        check("and it counts: asked for again, there is nothing to do", code == 0 and "Nothing to do" in out, out[-300:])
        for args, what in ((("--shoot", "s1", "--name", nfc("Mus\u00e9e")), "the shoot's folder is renamed"),
                           (("--shoot", "s1", "--files", nfc("Lo\u00efc")), "its files are renamed")):
            code, out = t.run("rename_shoot.py", records, *args, env=env)
            code2, got, out2 = sc.follow(w)
            ok, diff = same()
            check(f"{what}, and the second copy follows", code == code2 == 0 and ok and places(w)["in"] == [0, n] and "no verified record" not in out,
                  f"{code} {code2} {diff[:4]} {places(w)} {out[-400:]} {out2[-300:]}")
        if look == "shoots":
            code, out = t.run("join_shoots.py", records, "--all", "--name", nfc("No\u00ebl"), env=env)
            code2, got, out2 = sc.follow(w)
            ok, diff = same()
            left = sorted(nfc(x.name) for x in at.iterdir() if not x.name.startswith("."))
            two = sorted(nfc(x.name) for x in second.iterdir() if not x.name.startswith("."))
            check("the two shoots are joined into one folder, the emptied folders are gone from both drives, and the second copy follows",
                  code == code2 == 0 and ok and len(left) == len(two) == 1 and left == two and left[0].startswith(nfc("No\u00ebl")) and places(w)["in"] == [0, n],
                  f"{code} {code2} {left} {two} {diff[:4]} {places(w)} {out[-400:]} {out2[-300:]}")
            code, out = t.run("clips.py", "rotate", records, "--undo", env=env)
            on_card = sorted(by.sha(p) for p in card.rglob("*.MP4"))
            check("and the clips can still be put back exactly as the card has them", code == 0
                  and sorted(by.sha(p) for p in at.rglob("*.MP4") if ".studio" not in p.parts) == on_card, out[-400:])
        check("the card is as it was", {nfc(p.relative_to(card).as_posix()): p.read_bytes() for p in card.rglob("*") if p.is_file()} == before)
    finally:
        away()
        away2()


PARTS = {"t38": t38, "t39": t39, "t7": t7, "d15": d15, "d20": d20, "d22": d22, "d2": d2, "t1": t1, "t34": t34, "n18": n18,
         "d5": d5, "d7": d7, "d8": d8, "d12": d12, "d21": d21, "t15": t15, "t22": t22, "t32": t32,
         "erased": erased, "evening": same_evening, "unproved": unproved_again, "mend": nothing_to_mend, "folder": in_a_folder,
         "reader": reader_before, "small": small_ones, "night": night_and_job, "pages": the_pages, "fresh": looked_fresh, "server": the_server,
         "turned": turned_later, "notes": their_notes, "moved": drive_moved, "old": made_before, "road": whole_road, "accents": accents_road}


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
