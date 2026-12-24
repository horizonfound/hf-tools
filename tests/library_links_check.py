#!/usr/bin/env python3
"""A library file goes into a single post as a hard link, never a second copy, and nothing of ours writes a photo or
video in place (Nicole's v36, section 13; new_kit_box._link, copy_run).

    python3 tests/guard.py 3000 python3 tests/library_links_check.py [--port 9947] [--work <folder under /private/tmp>]

Pretend shoots under /private/tmp, a scratch STUDIO_HOME, STUDIO_NO_WINDOWS_FOR_TESTS; never the real ~/.studio, no
drive, no Finder.

  * _link: a name that is there (a file or a dangling link) is never written over, None; a drive that refuses links
    (the test's own switch, and os.link failing across drives): None and nothing left behind; a link that is not the
    very same file afterwards: our own new name taken off again, None; the good case: the same inode, LINKED;
  * a library add on a drive with no hard links: every file is a checked copy (one name each, same bytes, the log's
    sha256 a real hash, "linked" not set), and the post is as good as a linked one;
  * removing the post's name leaves the shoot's file byte for byte (a hard link), and the shoot's own file removed
    leaves the post's (the other name keeps the bytes);
  * the audit: the only files of ours that open a file for writing in place ("r+b", truncate, utime) are the known
    three, each on a file that is never a kit's photo or video (clips.py: a backup's copy of a clip; sound.py: its
    own scratch WAV; transcribe.py: its own alive mark); every "ab" is a log or a lock.

Every line says PASS, FAIL or SKIP; exit 1 only when something FAILED. Python 3.9, standard library only. A Mac
(the pretend photos are drawn with sips); elsewhere SKIP, exit 0.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPTS = ROOT / "plugins" / "the-engine" / "skills" / "studio-manager" / "scripts"
REEL_SCRIPTS = ROOT / "plugins" / "the-engine" / "skills" / "assistant-make-a-reel" / "scripts"
sys.path.insert(0, str(HERE))
import vault_reel_check as vr  # noqa: E402
from vault_core_check import A, B, case, group  # noqa: E402
from library_check import skip, wait, standing, posts_of, box_log, source_of  # noqa: E402

IN_PLACE = re.compile(r'"r\+b?"|\.truncate\(|os\.utime\(')
ALLOWED = {
    "clips.py": "a backup's own verified copy of a video clip gets its 36-byte turn (never a post kit's file)",
    "sound.py": "its own scratch WAV part, under a hidden name, before it is given a name",
    "transcribe.py": "its own alive mark, touched while a job runs",
    "arrange.py": "version 14: the library's own 1600 copy made when a photo is opened big (.kit/opened), noted as opened (its time only), never a photo and never a file with a second name",
    "this_computer.py": "copy_times: one of the Assistant's own copies is given the access and modified times of its original, and nothing else (in place of shutil.copystat)",  # v26 drive safety
}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def check_link_unit(s):
    sys.path.insert(0, str(SCRIPTS))
    import new_kit_box as box
    w = s.work / "link-unit"
    (w / "a").mkdir(parents=True)
    (w / "b").mkdir()
    src = w / "a" / "photo.jpg"
    src.write_bytes(os.urandom(2000))
    dst = w / "b" / "photo.jpg"
    case("the good case: LINKED, the same inode on the same drive, two names", box._link(src, dst) == box.LINKED
         and os.stat(src).st_ino == os.stat(dst).st_ino and os.stat(src).st_nlink == 2)
    os.unlink(dst)
    taken = w / "b" / "taken.jpg"
    taken.write_bytes(b"other")
    case("a name that is there is never written over: None, the file as it was", box._link(src, taken) is None and taken.read_bytes() == b"other" and os.stat(src).st_nlink == 1)
    dangling = w / "b" / "dangling.jpg"
    os.symlink(w / "nowhere", dangling)
    case("a dangling link under that name counts as there: None", box._link(src, dangling) is None and os.path.islink(dangling))
    os.environ[box.NO_LINK_FOR_TESTS] = "1"
    try:
        got = box._link(src, dst)
    finally:
        os.environ.pop(box.NO_LINK_FOR_TESTS, None)
    case("a drive with no hard links (os.link refuses): None and nothing left behind", got is None and not os.path.lexists(dst) and os.stat(src).st_nlink == 1)
    real_link = os.link

    def copies(a, b):
        shutil.copyfile(a, b)                               # a "link" that made a second file
    box.os.link = copies
    try:
        got = box._link(src, dst)
    finally:
        box.os.link = real_link
    case("a link that is not the very same file afterwards: our own new name taken off, None", got is None and not os.path.lexists(dst))
    case("across drives (a different st_dev) nothing is tried: None",
         box._link(src, Path("/dev/null").parent / "x-never-made.jpg") is None and not os.path.lexists("/dev/x-never-made.jpg"))
    case("the names are the ones the plan said: LINKED is \"linked\", the switch is STUDIO_NO_LINK_FOR_TESTS", box.LINKED == "linked" and box.NO_LINK_FOR_TESTS == "STUDIO_NO_LINK_FOR_TESTS")


def make_post(s, d, ids, kind="photos"):
    code, j = s.post("/library-make", {"kind": kind, "ids": ids})
    if not (code == 200 and j and j.get("ok") and j.get("tray")):
        return None, (code, j)
    tid = j["tray"]
    st = wait(lambda: (lambda x: x if x and x.get("state") in ("done", "stopped", "taken", "none") else None)(s.get("/box-status?tray=" + quote(tid))[1]), 120)
    return tid, st


def check_no_link_drive(s, d, kit):
    pa, pb = [p["id"] for p in d["photos"] if p["key"] == A][:2]
    before = sorted(x.name for x in (kit / "Photos").iterdir())
    tid, st = make_post(s, d, [pa, pb])
    case("on a drive with no hard links the box's job still finishes and hands back the post's page", tid is not None and st and st["state"] == "done" and st.get("go", "").startswith("/reel.html?kit="), st)
    added = [n for n in sorted(x.name for x in (kit / "Photos").iterdir()) if n not in before]
    case("two files are in the standing kit's Photos folder", len(added) == 2, added)
    facts = []
    for pid, name in zip((pa, pb), added):
        src, dst = source_of(s, d, pid), kit / "Photos" / name
        facts.append((os.stat(src).st_ino != os.stat(dst).st_ino, os.stat(src).st_nlink, os.stat(dst).st_nlink, sha(src) == sha(dst)))
    case("each is a checked COPY: a file of its own (one name each), the same bytes", all(f == (True, 1, 1, True) for f in facts), facts)
    run = next((r for r in box_log(s)["runs"] if r.get("id") == tid), None)
    case("the log says each move came from the library, was NOT linked, and its sha256 is the real hash",
         run is not None and all(m.get("from") == "library" and not m.get("linked") and m.get("sha256") == sha(source_of(s, d, pid)) for m, pid in zip(run["moves"], (pa, pb))),
         run and [(m.get("linked"), m.get("sha256", "")[:12]) for m in run["moves"]])
    posts = [x for x in posts_of(kit) if x.get("kind") != "stories"]     # (since the join the empty stories post that made the kit is a real post too)
    case("the post is as good as a linked one: Just photos, its two files, the library ids, a reel", len(posts) == 1 and sorted(posts[0]["photos"]) == sorted(added) and posts[0].get("from_library") == sorted([pa, pb]) and posts[0].get("reel"), posts)
    code, dd, _ = s.get("/library-data")
    sp = [p for p in dd["photos"] if p["key"].startswith("sp:")]
    case("the copies are NOT shown again under 'Added in single posts' (they came from the library; her rule: never shown twice), read from the box's own log",
         len(sp) == 0 and all(p in [x["id"] for x in dd["photos"]] for p in (pa, pb)), [p["id"] for p in sp])
    return added


def check_two_names(s, d, kit):
    """With links on again: the shoot's file and the post's name share the bytes; either name going leaves the other whole."""
    # the pretend shoots draw the same picture for the same number, so pick a B photo whose bytes are not in the kit yet
    have = {sha(x) for x in (kit / "Photos").iterdir() if x.is_file()}
    pa = next(p["id"] for p in d["photos"] if p["key"] == B and sha(source_of(s, d, p["id"])) not in have)
    before = sorted(x.name for x in (kit / "Photos").iterdir())
    tid, st = make_post(s, d, [pa])
    added = [n for n in sorted(x.name for x in (kit / "Photos").iterdir()) if n not in before]
    src = source_of(s, d, pa)
    case("with links on, B's photo comes in as a hard link", tid is not None and st and st["state"] == "done" and len(added) == 1 and os.stat(src).st_ino == os.stat(kit / "Photos" / added[0]).st_ino, (st, added))
    dst = kit / "Photos" / added[0]
    bytes_before = src.read_bytes()
    os.unlink(dst)
    case("the post's name removed: the shoot's file is byte for byte what it was, with one name again", src.read_bytes() == bytes_before and os.stat(src).st_nlink == 1)
    os.link(src, dst)
    shoot_copy = s.work / "shoot-copy.jpg"
    shutil.copyfile(src, shoot_copy)
    os.rename(src, s.work / "shoot-away.jpg")              # the shoot's own name moved away (the test's own doing, undone below)
    case("the shoot's own name moved away: the post's name still holds every byte", not src.exists() and dst.read_bytes() == bytes_before)
    os.rename(s.work / "shoot-away.jpg", src)
    case("(put back) the shoot's file is as it was", src.read_bytes() == bytes_before and os.stat(src).st_nlink == 2)
    # the small copies the pages draw are files of their own, never the linked photo
    kit_small = sorted((kit / ".kit" / "previews").rglob("*")) if (kit / ".kit" / "previews").exists() else []
    case("no small copy of ours is a hard link to a photo (every one is a file of its own)", all(not p.is_file() or os.stat(p).st_nlink == 1 for p in kit_small), len(kit_small))


def check_audit():
    found = {}
    for folder in (SCRIPTS, REEL_SCRIPTS):
        for f in sorted(folder.glob("*.py")):
            for i, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
                code = line.split("#", 1)[0]
                if IN_PLACE.search(code):
                    found.setdefault(f.name, []).append(i)
    case("the only scripts that write a file in place are the three known ones (clips.py: a backup's clip; sound.py: its scratch WAV; transcribe.py: its alive mark)",
         set(found) == set(ALLOWED), {k: v for k, v in found.items() if k not in ALLOWED} or found)
    clips = (SCRIPTS / "clips.py").read_text(encoding="utf-8")
    i = clips.find('open(path, "r+b")')
    around = clips[max(0, i - 2500):i]
    case("clips.py's in-place write is the clip turn on a backup's verified copy (its log and the card's hash are kept), never a post kit's file",
         i > 0 and "clip-rotations" in clips and ("backup" in around.lower() or "records" in around.lower()), around[-300:])
    # v26 drive safety: this_computer.copy_times is the one time change there, and nothing there writes a file in place
    tc = (SCRIPTS / "this_computer.py").read_text(encoding="utf-8")
    code = "\n".join(line.split("#", 1)[0] for line in tc.splitlines())
    at = code.find("os.utime(")
    start, end = code.rfind("\ndef ", 0, max(at, 0)), code.find("\ndef ", max(at, 0))
    case("this_computer.py's one time change is inside copy_times (the times of a copy, from its original), and it opens no file for writing in place",
         at > 0 and code.count("os.utime(") == 1 and code[start:end].lstrip().startswith("def copy_times(src, dst)")
         and '"r+b"' not in code and '"r+"' not in code and ".truncate(" not in code, found.get("this_computer.py"))
    arr = (SCRIPTS / "arrange.py").read_text(encoding="utf-8")
    m = arr.find("os.utime(f, (now, now))")
    body = arr[arr.rfind("def taking_up_opened", 0, max(m, 0)):m] if m > 0 else ""
    case("arrange.py's one time change is the library's own big copy in its opened folder, a file of its own, never a photo's",
         arr.count("os.utime(") == 1 and "f.parent != opened_dir(kit)" in body and "st.st_nlink == 1" in body and "S_ISREG" in body, body[-300:])
    sound = (REEL_SCRIPTS / "sound.py").read_text(encoding="utf-8")
    j = sound.find('open(part, "r+b")')
    case("sound.py's in-place writes are on its own part file (a scratch name), not a song or a video of theirs", j > 0 and "part" in sound[j - 1200:j], sound[j - 200:j])
    k = clips.find('status="planned"')
    case("clips.py never turns a clip that has a second name (a hard link in a single post): st_nlink > 1 is left before anything is planned",
         k > 0 and "st_nlink" in clips[max(0, k - 1500):k] and "second name" in clips[max(0, k - 1500):k])
    # sips writes in place unless it is given --out: every sips call of ours has --out, asks a question (-g), or is
    # clips.py's turn of one of the Assistant's own stills (a picture it made itself, in a backup's records)
    sips_bad = {}
    for folder in (SCRIPTS, REEL_SCRIPTS):
        for f in sorted(folder.glob("*.py")):
            for i, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
                code = line.split("#", 1)[0]
                if re.search(r'\[\s*"sips"', code) and "--out" not in code and '"-g"' not in code:
                    sips_bad.setdefault(f.name, []).append(i)
    known = {"clips.py", "kit.py"}       # kit.py adds "--out" a few lines on (cmd += [src, "--out", tmp])
    kit_py = (SCRIPTS / "kit.py").read_text(encoding="utf-8")
    case("every sips call writes to a new file (--out), asks a question (-g), or turns the Assistant's own still (clips.rotate)",
         set(sips_bad) <= known and 'cmd += [str(src), "--out", str(tmp)]' in kit_py and "Turn one of the Assistant's own stills" in clips, sips_bad)
    appends = {}
    for folder in (SCRIPTS, REEL_SCRIPTS):
        for f in sorted(folder.glob("*.py")):
            for i, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
                code = line.split("#", 1)[0]
                if re.search(r'open\([^)]*"ab?"\)', code) or re.search(r'open\([^)]*"a\+b?"\)', code):
                    appends.setdefault(f.name, []).append(code.strip())
    bad = {k: [l for l in v if not re.search(r"\.log\b|lock|LOCK|TURN|logs /", l)] for k, v in appends.items()}
    bad = {k: v for k, v in bad.items() if v}
    # the one other append is the box's own staging file, a dragged-in file arriving in pieces under the tray's own
    # name, before it is checked and given its place (never a file that is already a photo of theirs)
    staging = bad.pop("new_kit_box.py", None)
    # and a PC's speech model arriving in pieces in the Assistant's own folder (addons.py's .part file, checked before use)
    part = bad.pop("addons.py", None) or []
    bad.update({"addons.py": part} if any("open(part, \"ab\")" not in l for l in part) else {})
    case("every file opened for appending is a log or a lock (never a photo or a video), but for the box's own staging file", not bad and (staging is None or staging == ['with open(p, "ab") as f:']), (bad, staging))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--port", type=int, default=9947)
    ap.add_argument("--work")
    a = ap.parse_args()
    if not Path("/usr/bin/sips").exists():
        skip("the pretend photos are drawn with the Mac's own sips: nothing to run on this computer")
        return 0
    if a.port in (8790, 8791, 8792, 8799):
        print("STOP: that port is the real Assistant's.")
        return 2
    work = Path(a.work).resolve() if a.work else Path(tempfile.mkdtemp(prefix="hf-links-", dir="/private/tmp"))
    if Path("/private/tmp") not in work.parents:
        print("STOP: --work must be under /private/tmp.")
        return 2
    run = work / time.strftime("run-%H%M%S")
    (run / "home").mkdir(parents=True)
    s = vr.World(run, a.port)
    s.env.update(STUDIO_FIRST_DESIGN_FOR_TESTS="plain", FACES_PRETEND="none", PHOTO_WORDS_PRETEND="none")
    try:
        group("the audit of in-place writers")
        check_audit()
        group("_link on its own")
        check_link_unit(s)
        group("(two shoots with footage and clips, the library, a page server on a drive with no hard links)")
        vr.make_world(s, run)
        os.environ.update(STUDIO_HOME=str(s.studio), STUDIO_NO_WINDOWS_FOR_TESTS="1", PHOTO_WORDS_PRETEND="none")
        s.env["STUDIO_NO_LINK_FOR_TESTS"] = "1"
        s.start()
        case("the page server is on a port of this test's own (%d)" % s.port, a.port <= s.port < a.port + 20 and s.port not in (8790, 8791, 8792, 8799))
        code, d, _ = s.get("/library-data")
        case("the library's data reads", code == 200 and d and d.get("ok") and len(d["photos"]) >= 4, code)
        code, j = s.post("/single-empty", {"kind": "stories"})
        kit = standing(s)
        case("the standing Single posts kit is there", kit is not None, j)
        check_no_link_drive(s, d, kit)
        s.stop()
        s.env.pop("STUDIO_NO_LINK_FOR_TESTS", None)
        group("links on: two names for one file")
        s.start()
        check_two_names(s, d, kit)
    finally:
        s.stop()
    print()
    n_fail = len(vr.core.FAILED)
    print("%d of %d passed%s" % (vr.core.COUNT[0] - n_fail, vr.core.COUNT[0], "" if not n_fail else "; FAILED: %d" % n_fail))
    for f in vr.core.FAILED:
        print("  FAILED:", f)
    return 1 if n_fail else 0


if __name__ == "__main__":
    sys.exit(main())
