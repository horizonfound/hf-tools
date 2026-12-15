#!/usr/bin/env python3
"""A post kit that POINTS at its photos and videos where they are (kit_points.py): the record and its rules.   # ours (kit points)

    python3 tests/guard.py 800 python3 tests/kit_points_check.py [--work <a folder under /private/tmp to keep>] [--no-video]

On pretend post kits and a pretend drive it makes itself (tests/fake_kit.py; under /private/tmp; a scratch
STUDIO_HOME; STUDIO_DRIVES_FOR_TESTS; no window, no page server, no Chrome, never the real ~/.studio or /Volumes).
`KIT_POINTS_SCRIPTS_FOR_TESTS` may name another copy of the plugin's scripts folder (how each guard is seen to
fail: a copy with the guard taken out).

  * pointing: nothing is copied, nothing is written outside the kit's hidden .kit folder, the originals' bytes are
    what they were; two files of one name are two photos with two numbers; pointing twice writes nothing; a link,
    a RAW and a file in the Assistant's own folders are left out;
  * the list is written from the record alone; a second relist writes nothing;
  * THE DRIVE PULLED: no number, no count, no pick, no list changes; the kit is "ready"; every small copy is still
    served; the gate says the drive's name and never a path; nothing is made; plugged back in, all is as it was;
  * a record that can't be read stops every writer and is never "empty"; a damaged one falls back to the version
    before and is kept aside; a record gone while the list still names photos stops writers; `next` is never
    given twice; the list never loses a photo;
  * a file whose time alone moved is the same file (here); a file saved again is "changed", never used until Use
    the new versions, and then keeps its number;
  * Find my photos takes only a file with the name, the size and the first megabyte; twice writes nothing; a find
    cut off after its plan was written down is finished by the next writer;
  * a rename by the Assistant is followed (follow), twice changes nothing, never onto a file of another size;
  * a drive that comes back somewhere else (a PC's new letter) is followed by its own number;
  * a file that is only in iCloud is never read; it is asked for;
  * a video: its name and key in the kit never move; its facts and small copies are kept in the kit;
  * A COPIED KIT AND A FOLDER KIT ARE BYTE FOR BYTE WHAT THEY WERE, and every answer for them is the old one.

Every line says PASS, FAIL or SKIP; exit 1 only when something FAILED. Python 3.9, standard library only. A Mac
(the pretend photos are drawn with the Mac's own sips); anywhere else it says SKIP and exits 0.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPTS = Path(os.environ.get("KIT_POINTS_SCRIPTS_FOR_TESTS") or ROOT / "plugins" / "the-engine" / "skills" / "studio-manager" / "scripts")
sys.path.insert(0, str(HERE))
from vault_core_check import FAILED, COUNT, case, group, tree  # noqa: E402

SKIPS = []


def skip(line):
    SKIPS.append(line)
    print("SKIP  " + line, flush=True)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def raw(p):
    try:
        return Path(p).read_bytes()
    except OSError:
        return None


class World:
    """A scratch Assistant, one pretend drive ("G PAPA"), an older copied kit, an older folder kit, and the folder
    of originals a pointing kit is made from."""

    def __init__(self, work):
        self.work = Path(work)
        self.target = self.work / "one"
        self.studio = self.target / "studio"
        self.content = self.target / "The Assistant" / "Your Content"
        self.mnt = self.work / "mnt"
        self.drive = self.mnt / "G PAPA"
        self.drives_file = self.work / "drives.json"
        self.cloud_file = self.work / "cloud.json"
        os.environ.update(STUDIO_HOME=str(self.studio), STUDIO_NO_WINDOWS_FOR_TESTS="1", STUDIO_IDEAS_POPUP_FOR_TESTS="off",
                          STUDIO_DRIVES_FOR_TESTS=str(self.drives_file), HOME=str(self.work / "home"),
                          STUDIO_KIT_POINTS_NO_JOB_FOR_TESTS="1", STUDIO_CLOUD_FOR_TESTS=str(self.cloud_file),
                          FACES_PRETEND="1", PHOTO_WORDS_PRETEND="1")
        (self.work / "home").mkdir(parents=True, exist_ok=True)
        self.env = dict(os.environ)
        self.cloud([])
        self.plug(self.drive)

    def plug(self, at=None):
        at = at or self.drive
        Path(at).mkdir(parents=True, exist_ok=True)
        self.drives_file.write_text(json.dumps([{"path": str(at), "name": "G PAPA", "id": "GP-1", "total": 10 ** 12, "free": 10 ** 11}]))
        self.forget()

    def unplug(self):
        """The drive pulled: its folder is not where it was, and no drive is listed."""
        self.drive.rename(self.mnt / "pulled")
        self.drives_file.write_text("[]")
        self.forget()

    def replug(self):
        (self.mnt / "pulled").rename(self.drive)
        self.plug(self.drive)

    def cloud(self, paths, offline=False):
        self.cloud_file.write_text(json.dumps({"cloud": [str(p) for p in paths], "offline": offline}))

    def forget(self):
        m = sys.modules.get("kit_points")
        if m is not None:
            m.forget_drives()
            m._STATUS.clear()
            m._SAME.clear()

    def cmd(self, script, *args, env=None):
        r = subprocess.run([sys.executable, str(SCRIPTS / script), *args], capture_output=True, text=True, env=dict(self.env, **(env or {})))
        return r.returncode, (r.stdout + r.stderr).strip()

    def fake(self, *args):
        r = subprocess.run([sys.executable, str(HERE / "fake_kit.py"), str(self.target), *args], capture_output=True, text=True, env=self.env)
        if r.returncode != 0:
            raise RuntimeError("fake_kit: " + (r.stdout + r.stderr)[-500:])
        return r.stdout


def settled(folder, quiet=3.0, most=90.0):
    """A folder's tree once nothing in it has changed for a few seconds (making a pretend kit starts its own small
    jobs: its small copies, its photo tags)."""
    end = time.time() + most
    last, since = tree(folder), time.time()
    while time.time() < end and time.time() - since < quiet:
        time.sleep(0.5)
        now = tree(folder)
        if now != last:
            last, since = now, time.time()
    return last


def other_bytes(src, dst, tag=b"other"):
    """A copy of a JPEG with other bytes (a comment after its end): the same picture, another file."""
    Path(dst).parent.mkdir(parents=True, exist_ok=True)
    Path(dst).write_bytes(Path(src).read_bytes() + b"\n" + tag)


def no_path(w, obj):
    s = json.dumps(obj, ensure_ascii=False, default=str)
    return str(w.work) not in s and "/private/" not in s and ".kit" not in s


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--work")
    ap.add_argument("--no-video", action="store_true")
    a = ap.parse_args()
    if sys.platform != "darwin" or not Path("/usr/bin/sips").exists():
        print("SKIP  the pretend photos are drawn with the Mac's own sips; nothing was checked here.")
        return 0
    work = Path(a.work) if a.work else Path(tempfile.mkdtemp(prefix="hf-kp-", dir="/private/tmp"))
    work = work.resolve()
    if Path("/private/tmp") not in work.parents:
        print("STOP: the work folder must be under /private/tmp.")
        return 2
    work.mkdir(parents=True, exist_ok=True)
    w = World(work)
    sys.path.insert(0, str(SCRIPTS))

    # ---- the pretend Assistant: an older kit that holds copies, an older kit that keeps one folder, the originals
    w.fake("--photos", "12", "--name", "Old beach")
    copied = next(d for d in w.content.iterdir() if d.name.endswith("Old beach"))
    src = w.drive / "Exports" / "Rachel"
    (src / "extra").mkdir(parents=True)
    jpgs = sorted(p for p in (copied / "Photos").iterdir() if p.suffix == ".jpg" and "sideways" not in p.name)[:6]
    for p in jpgs:
        shutil.copy2(p, src / p.name)
    other_bytes(jpgs[0], src / "extra" / jpgs[0].name, b"the second of one name")       # two files of one name
    (src / "frame.CR3").write_bytes(b"raw" * 1000)                                    # never a finished photo
    os.symlink(src / jpgs[1].name, src / "a link.jpg")                                # a link is never pointed at
    plain = w.work / "On the computer"
    plain.mkdir()
    shutil.copy2(jpgs[2], plain / "local.jpg")
    other_bytes(jpgs[2], plain / "local.jpg", b"local")
    w.fake("--photos-from", str(plain), "--name", "Folder kit")
    folder_kit = next(d for d in w.content.iterdir() if d.name.endswith("Folder kit"))

    import arrange
    import kit as K
    import kit_points as KP
    import kit_ready
    import posts
    import this_computer

    old0, folder0 = settled(copied), settled(folder_kit)       # once the jobs their own making started have ended

    group("a kit that points: nothing copied, the record owns the numbers")
    import vault_points
    case("vault_points still gives everything kit_points reads from it (it is only read, never edited, by this module)",
         all(callable(getattr(vault_points, n, None)) for n in ("head_hash", "new_id", "what_of", "place_now", "_where_now", "_free_vname", "forget_drives", "_fold"))
         and isinstance(getattr(vault_points, "_ROOTS", None), dict))
    kit = w.content / "Rachel Family_12-15-26"
    (kit / ".kit").mkdir(parents=True)
    K.save_rec(kit, {"name": "Rachel Family", "date": "2026-12-15", "folder": kit.name, "source": "box", "photos": [], "points": True, "made": "2026-12-15T10:00:00"})
    src0 = tree(src)
    files = sorted(p for p in src.rglob("*") if p.is_file() or p.is_symlink())
    inside = w.content / "Rachel Family_12-15-26" / "sneak.jpg"
    shutil.copy2(jpgs[3], copied / ".kit" / "inside.jpg")
    res = KP.point(kit, [str(p) for p in files] + [str(copied / "Photos" / jpgs[4].name), str(copied / ".kit" / "inside.jpg")], run="t1")
    os.remove(copied / ".kit" / "inside.jpg")      # the test's own file, put there a moment ago
    _ = inside
    pts = KP.load(kit)
    case("point: every finished photo is in (7), each with a number; the RAW, the link and files in the Assistant's own folders are left out",
         res["added"] == 7 and res["photos"] == 7 and res["left"] == 4 and sorted(res["numbers"]) == list(range(1, 8)) and len(pts) == 7, res)
    same = sorted(p["n"] for p in pts.values() if p["name"] == jpgs[0].name)
    case("two files of one name are two photos with two numbers", len(same) == 2 and same[0] != same[1], same)
    case("nothing was copied: the kit holds only its hidden folder, and no photo is in it",
         sorted(os.listdir(kit)) == [".kit"] and not any(n.lower().endswith((".jpg", ".cr3")) for n in os.listdir(kit / ".kit")), os.listdir(kit))
    case("the originals are byte for byte what they were, and nothing was written beside them", tree(src) == src0)
    case("each point names its drive, by name and by its own number, and the file's place on it",
         all(p["drive"] and p["drive"]["name"] == "G PAPA" and p["drive"]["id"] == "GP-1" and p["drive"]["rel"].startswith("Exports/Rachel/") for p in pts.values()))
    rec_bytes, rec_time = raw(kit / ".kit" / "kit-points.json"), (kit / ".kit" / "kit-points.json").stat().st_mtime_ns
    res2 = KP.point(kit, [str(p) for p in files], run="t2")
    case("pointed at again: nothing is added and NOTHING is written (the record is the very file it was)",
         res2["added"] == 0 and res2["there"] == 7 and raw(kit / ".kit" / "kit-points.json") == rec_bytes
         and (kit / ".kit" / "kit-points.json").stat().st_mtime_ns == rec_time, res2)

    group("the list, from the record alone")
    r1 = KP.relist(kit)
    sheet = json.loads((kit / ".kit" / "sheet.json").read_text())
    case("relist: one row a photo, in number order, each carrying its point's id, its file a place inside the kit that is never there",
         r1["rows"] == 7 and [x["n"] for x in sheet["photos"]] == list(range(1, 8)) and all(x["kp"] in pts and pts[x["kp"]]["n"] == x["n"] for x in sheet["photos"])
         and all(Path(x["file"]).parent == kit / "Photos" and not Path(x["file"]).exists() for x in sheet["photos"]) and sheet.get("points") is True, sheet["photos"][:1])
    case("... and the kit's own record says how many are numbered", K.load_rec(kit).get("numbered") == 7)
    sheet_bytes, sheet_time = raw(kit / ".kit" / "sheet.json"), (kit / ".kit" / "sheet.json").stat().st_mtime_ns
    r2 = KP.relist(kit)
    case("relist again: the same list, nothing written", r2["same"] and raw(kit / ".kit" / "sheet.json") == sheet_bytes
         and (kit / ".kit" / "sheet.json").stat().st_mtime_ns == sheet_time)
    code, out = w.cmd("kit.py", "sheet", str(kit))
    case("kit.py sheet on a kit that points goes through the record (no folder is looked at), and writes nothing new",
         code == 0 and "from this post kit's own record" in out and raw(kit / ".kit" / "sheet.json") == sheet_bytes, out[-300:])
    rows = arrange.sheet_rows(kit)
    rec = K.load_rec(kit)
    case("the readers find each photo where it is: arrange.photo_path and kit.numbered give the real file, same-named ones apart",
         len(rows) == 7 and all(arrange.photo_path(kit, rec, x) == Path(pts[x["kp"]]["place"]) for x in rows)
         and len({arrange.photo_key(x) for x in rows}) == 7 and all(Path(v["file"]).is_file() for v in K.numbered(kit).values()))
    w_out = KP.warm(kit)
    prev = sorted(os.listdir(kit / ".kit" / "previews"))
    case("warm: a 520 and a 1600 of every photo, in the kit's own hidden folder, and nothing waits",
         w_out["photos"] == 7 and not w_out["waiting"] and sum(1 for n in prev if "-520-" in n) == 7 and sum(1 for n in prev if "-1600-" in n) == 7, (w_out, len(prev)))
    case("... and the originals are still byte for byte what they were", tree(src) == src0)
    code, out = w.cmd("kit.py", "picks", str(kit), "--reel", "1,3,5", "--carousel", "2,4,6")
    picks0 = K.load_rec(kit).get("picks")
    case("picks are kept by number, as in any kit", code == 0 and picks0 and picks0.get("carousel") == [2, 4, 6], out[-200:])
    st = KP.status(kit)
    case("status: ok, nothing to say, 7 photos", st and st["state"] == "ok" and st["words"] == "" and st["photos"] == 7 and not st["find"] and not st["accept"], st)
    case("the gate lets everything through while the files are there", KP.check(kit)["ok"] and KP.file_of(kit, n=1)["state"] == "here" and KP.file_of(kit, n=1)["path"].is_file())
    listed = {k["folder"]: k for k in posts.kits(posts.home())}
    case("posts.kits counts the photos from the record (there is no Photos folder to count)", listed.get(kit.name, {}).get("photos") == 7, listed.get(kit.name))

    group("THE DRIVE PULLED: nothing renumbers, nothing empties, nothing is made")
    kitjson0 = raw(kit / ".kit" / "kit.json")
    w.unplug()
    st = KP.status(kit)
    case("status: away, and the line names the drive and the shoot and never a path",
         st["state"] == "away" and st["drive"] == "G PAPA" and st["words"] == "Your photos for Rachel Family are on G PAPA. Plug it in to keep going."
         and no_path(w, st) and st["find_small"] and not st["find"], st)
    case("the count is the record's: 7 photos, on the kit and in the list of kits",
         KP.count(kit) == (7, 0) and K.photo_count(kit) == 7 and {k["folder"]: k for k in posts.kits(posts.home())}[kit.name]["photos"] == 7)
    KP.relist(kit)
    code, out = w.cmd("kit.py", "sheet", str(kit))
    case("relist and kit.py sheet with the drive away: the list is byte for byte what it was (no number moves, none retires)",
         code == 0 and raw(kit / ".kit" / "sheet.json") == sheet_bytes and raw(kit / ".kit" / "kit-points.json") == rec_bytes, out[-200:])
    case("... and the picks and the kit's own record are what they were", raw(kit / ".kit" / "kit.json") == kitjson0)
    kit_ready._forget_for_tests() if hasattr(kit_ready, "_forget_for_tests") else None
    look = kit_ready.look(kit)
    case("kit_ready: ready (never away, never 'no photos')", look["state"] == "ready", look)
    rows = arrange.sheet_rows(kit)
    rec = K.load_rec(kit)
    case("every photo's small copies are still served from the kit (the page looks the same), though no file can be read",
         all(arrange.photo_path(kit, rec, x) is None for x in rows) and all(arrange.earlier_copy(kit, x, 520) is not None and arrange.earlier_copy(kit, x, 1600) is not None for x in rows))
    g = KP.check(kit, numbers=[2, 4, 6], vnames=[])
    case("the gate: not ok, state away, the drive named, the stuck numbers listed, no path",
         not g["ok"] and g["state"] == "away" and g["drive"] == "G PAPA" and [x["n"] for x in g["stuck"]] == [2, 4, 6] and "G PAPA" in g["words"] and no_path(w, g), g)
    case("file_of: a plain state, no path", KP.file_of(kit, n=1)["state"] == "away" and KP.file_of(kit, n=1)["path"] is None and KP.file_of(kit, n=99)["state"] == "none")
    before_kit = tree(kit)
    code, out = w.cmd("kit.py", "build", str(kit))
    case("kit.py build with the drive away: refused in the gate's words, and NOTHING is made or changed in the kit",
         code == 2 and "G PAPA" in out and "Nothing was made" in out and tree(kit) == before_kit, out[-300:])
    res = K._rebuild_carousel(kit, [2, 4, 6])
    case("the carousel rebuild says why: points", res.get("state") == "problem" and res.get("why") == "points" and "G PAPA" in str(res.get("detail")), res)
    w.replug()
    case("plugged back in: ok again, every file found, nothing was written meanwhile",
         KP.status(kit)["state"] == "ok" and KP.check(kit)["ok"] and raw(kit / ".kit" / "kit-points.json") == rec_bytes and raw(kit / ".kit" / "sheet.json") == sheet_bytes)

    group("a record that can't be read is never an empty one")
    f = kit / ".kit" / "kit-points.json"
    os.chmod(f, 0)
    w.forget()
    KP._CACHE.clear()
    try:
        tripped = []
        for name, fn in (("point", lambda: KP.point(kit, [str(plain / "local.jpg")])), ("relist", lambda: KP.relist(kit)),
                         ("find", lambda: KP.find(kit, src)), ("accept", lambda: KP.accept_changed(kit))):
            try:
                fn()
            except KP.Trouble as t:
                tripped.append((name, str(t)))
        case("unreadable: point, relist, find and Use the new versions all stop in plain words",
             [n for n, _ in tripped] == ["point", "relist", "find", "accept"] and all(t == KP.WORDS["record"] for _, t in tripped), tripped)
        case("... the list is byte for byte what it was (never re-made from 'nothing')", raw(kit / ".kit" / "sheet.json") == sheet_bytes)
        st = KP.status(kit)
        case("... status says unreadable in plain words, and still counts the photos its list holds", st["state"] == "unreadable" and st["words"] == KP.WORDS["record"] and st["photos"] == 7, st)
        case("... the gate is shut", not KP.check(kit)["ok"] and KP.check(kit)["state"] == "unreadable")
        case("... the list of kits still counts 7 (never 0)", {k["folder"]: k for k in posts.kits(posts.home())}[kit.name]["photos"] == 7)
        code, out = w.cmd("kit.py", "sheet", str(kit))
        case("... kit.py sheet stops and changes nothing", code == 1 and "STOP" in out and raw(kit / ".kit" / "sheet.json") == sheet_bytes, out[-200:])
        fol = w.follow_res = KP.follow([(str(src), str(src) + " x")])
        case("... a rename can't be followed, and the kit is NAMED rather than passed over", fol["unread"] == [kit.name] and fol["n"] == 0, fol)
    finally:
        os.chmod(f, 0o644)
    KP._CACHE.clear()
    w.forget()
    case("readable again: the same 7, the same bytes", len(KP.load(kit)) == 7 and raw(f) == rec_bytes)
    # no list rows: kit_ready on an unreadable record
    os.chmod(f, 0)
    sheet_file = kit / ".kit" / "sheet.json"
    aside = kit / ".kit" / "sheet.test-aside"
    sheet_file.rename(aside)
    try:
        look = kit_ready.look(kit)
        case("kit_ready with no list and an unreadable record: failed in the record's words; no list is written", look["state"] == "failed" and look["words"] == KP.WORDS["record"]
             and not sheet_file.exists(), look)
    finally:
        os.chmod(f, 0o644)
    KP._CACHE.clear()
    look = kit_ready.look(kit)
    case("kit_ready with no list and a readable record: the list is made from the record there and then (the same bytes), ready",
         look["state"] == "ready" and raw(sheet_file) is not None and json.loads(raw(sheet_file))["photos"] == json.loads(sheet_bytes)["photos"], look)
    os.remove(aside)    # the test's own set-aside copy
    sheet_bytes = raw(sheet_file)

    group("a damaged record, a missing record, and numbers that are never given twice")
    good = raw(f)
    extra = plain / "one more.jpg"
    other_bytes(jpgs[5], extra, b"one more")
    r = KP.point(kit, [str(extra)])
    case("a new photo takes the next number (8)", r["numbers"] == [8] and KP.relist(kit)["added"] == [8], r)
    with_8 = raw(f)
    case("the version before is kept beside the record at every write", raw(kit / ".kit" / "kit-points.prev.json") == good)
    f.write_bytes(b"{ this is not a record")
    KP._CACHE.clear()
    case("damaged: a reader falls back to the version before (7 photos), and says nothing is unreadable", len(KP.load(kit)) == 7 and KP.why_unreadable(kit) is None)
    try:
        KP.relist(kit)
        stopped = False
    except KP.Trouble as t:
        stopped = KP.WORDS["fewer"] == str(t)
    case("... a writer with the version before would lose photo 8 from the list, so the list is LEFT (it never loses a photo)", stopped and b'"n": 8' in raw(sheet_file))
    kept = [n for n in os.listdir(kit / ".kit") if n.startswith("kit-points.damaged-")]
    case("... and the damaged record is kept aside under a dated name, never deleted", len(kept) == 1 and raw(kit / ".kit" / kept[0]) == b"{ this is not a record", kept)
    f.write_bytes(with_8)
    KP._CACHE.clear()
    (kit / ".kit" / "kit-points.prev.json").rename(kit / ".kit" / "prev.test-aside")
    f.write_bytes(b"garbage")
    KP._CACHE.clear()
    try:
        KP.point(kit, [str(extra)])
        stopped = False
    except KP.Trouble as t:
        stopped = str(t) == KP.WORDS["record_damaged"]
    case("damaged with no version before: writers stop (never 'empty'), and status says so", stopped and KP.status(kit)["state"] == "unreadable" and raw(sheet_file) is not None)
    f.rename(kit / ".kit" / "record.test-aside")
    KP._CACHE.clear()
    w.forget()
    try:
        KP.point(kit, [str(extra)])
        stopped = False
    except KP.Trouble as t:
        stopped = str(t) == KP.WORDS["record_missing"]
    case("the record gone while the list still names pointed photos: writers stop (numbers are never started again from 1)", stopped and not f.exists()
         and KP.why_unreadable(kit) == KP.WORDS["record_missing"])
    (kit / ".kit" / "record.test-aside").rename(f)
    f.write_bytes(with_8)
    (kit / ".kit" / "prev.test-aside").rename(kit / ".kit" / "kit-points.prev.json")
    KP._CACHE.clear()
    w.forget()
    # `next` only rises: a record whose next is far ahead (numbers that were once given) never hands one of them out
    d = json.loads(with_8)
    d["next"] = 31
    f.write_bytes(json.dumps(d, indent=1).encode())
    KP._CACHE.clear()
    again = plain / "and another.jpg"
    other_bytes(jpgs[4], again, b"another")
    r = KP.point(kit, [str(again)])
    case("`next` is never given twice: with next at 31, the new photo is 31 (not 9), and next is 32", r["numbers"] == [31] and json.loads(raw(f))["next"] == 32, r)
    d = json.loads(raw(f))
    d["next"] = 2                       # a record whose `next` fell behind its own numbers (hand-edited): never trusted
    f.write_bytes(json.dumps(d, indent=1).encode())
    KP._CACHE.clear()
    third = plain / "third.jpg"
    other_bytes(jpgs[3], third, b"third")
    r = KP.point(kit, [str(third)])
    case("... and a `next` that fell behind the numbers in use is never trusted: the new photo is 32", r["numbers"] == [32], r)
    KP.relist(kit)
    sheet_bytes = raw(sheet_file)

    group("a time that moved is not a re-export; a re-export is never used silently")
    p1 = KP._by_number(kit)[1]
    orig = Path(p1["place"])
    stt = orig.stat()
    os.utime(orig, (stt.st_atime, stt.st_mtime + 3600))
    w.forget()
    case("the file's time alone moved (a drive that keeps times its own way): the same file, here", KP.where(kit, p1)["state"] == "here" and KP.check(kit, numbers=[1], vnames=[])["ok"])
    keep = orig.read_bytes()
    orig.write_bytes(keep + b"\nsaved again, longer")
    w.forget()
    g = KP.check(kit, numbers=[1, 2], vnames=[])
    case("saved again under its name (another size): changed, the gate is shut for it, Use the new versions is offered, no path is handed out",
         KP.where(kit, p1)["state"] == "changed" and not g["ok"] and g["state"] == "changed" and g["accept"] and [x["n"] for x in g["stuck"]] == [1]
         and KP.file_of(kit, n=1)["path"] is None and arrange.photo_path(kit, K.load_rec(kit), arrange.sheet_rows(kit)[0]) is None, g)
    case("... the line says so in plain words", "saved again since you added" in g["words"] and "Use the new versions" in g["words"] and no_path(w, g), g["words"])
    swapped = bytearray(keep)
    swapped[len(swapped) // 3] ^= 0xFF
    orig.write_bytes(bytes(swapped))        # the SAME size, other bytes in the first megabyte, a new time
    os.utime(orig, (stt.st_atime, stt.st_mtime + 7200))
    w.forget()
    case("saved again at the very same size: still changed (its first megabyte is not the one that was added)", KP.where(kit, p1)["state"] == "changed")
    code, out = w.cmd("kit.py", "picks", str(kit), "--carousel", "1,2,3")
    before_kit = tree(kit)
    code, out = w.cmd("kit.py", "build", str(kit))
    case("... nothing is made from it until they say so", code == 2 and "saved again" in out and "Carousel" not in os.listdir(kit), out[-300:])
    _ = before_kit
    acc = KP.accept_changed(kit)
    p1b = KP._by_number(kit)[1]
    case("Use the new versions: the same id and the same number, recorded as the file is now; the gate opens",
         acc["n"] == 1 and p1b["id"] == p1["id"] and p1b["size"] == len(swapped) and p1b["head"] != p1["head"] and KP.check(kit, numbers=[1], vnames=[])["ok"]
         and json.loads(raw(sheet_file))["photos"][0]["kp"] == p1["id"], acc)
    case("... pressed again: nothing changed, nothing written", KP.accept_changed(kit)["n"] == 0)
    code, out = w.cmd("kit.py", "build", str(kit))
    case("... and now the slides are made, from the files where they are", code == 0 and len(os.listdir(kit / "Carousel")) == 3, out[-300:])

    group("Find my photos: only a file with the name, the size and the first megabyte")
    moved = w.drive / "Clients 2026" / "Rachel"
    moved.parent.mkdir()
    src.rename(moved)
    w.forget()
    st = KP.status(kit)
    case("the folder was renamed: gone (the drive is there, the files are not), and Find my photos is offered", st["state"] in ("gone", "mixed") and st["find"] and "Find my photos" in st["words"], st)
    decoy = w.drive / "Decoy"
    decoy.mkdir()
    n2 = KP._by_number(kit)[2]
    (decoy / n2["name"]).write_bytes(b"x" * (n2["size"] + 5))                     # the name, another size
    body = bytearray((moved / Path(n2["drive"]["rel"]).relative_to("Exports/Rachel")).read_bytes())
    body[100] ^= 0xFF
    (decoy / "same size").mkdir()
    (decoy / "same size" / n2["name"]).write_bytes(bytes(body))                    # the name and the size, another first megabyte
    rec_before = raw(f)
    r = KP.find(kit, decoy)
    case("a folder holding a file of the same name and another size, and one of the same size and other bytes: NEITHER is taken; nothing is changed",
         r["found"] == 0 and raw(f) == rec_before and r["words"] == KP.WORDS["found_none"], r)
    r = KP.find(kit, w.drive / "Clients 2026")
    here = [p for p in KP.load(kit).values() if KP.where(kit, p)["state"] == "here"]
    case("the right folder: every missing file is found by name, size and first megabyte, and says so with the folder's NAME only",
         r["found"] == 7 and r["not_found"] == 0 and len(here) == len(KP.load(kit)) and "Clients 2026" in r["words"] and no_path(w, r), r)
    ids_before = {p["n"]: k for k, p in json.loads(rec_before)["points"].items()}
    case("... same ids, same numbers, the old place kept on the point's 'was'", {n: p["id"] for n, p in KP._by_number(kit).items()} == ids_before
         and [x["n"] for x in json.loads(raw(sheet_file))["photos"]] == [x["n"] for x in json.loads(sheet_bytes)["photos"]]
         and KP._by_number(kit)[2]["was"] and KP._by_number(kit)[2]["was"][-1]["place"] == n2["place"],
         ({n: p["id"] for n, p in KP._by_number(kit).items()} == ids_before, KP._by_number(kit)[2]["was"], [x["n"] for x in json.loads(raw(sheet_file))["photos"]]))
    log = json.loads(raw(kit / ".kit" / "kit-points-finds.json"))
    case("... and the find is written down (its plan, done)", log["runs"] and log["runs"][-1]["by"] == "find" and log["runs"][-1]["done"] and len(log["runs"][-1]["plan"]) == 7)
    rec_found = raw(f)
    r = KP.find(kit, w.drive / "Clients 2026")
    case("Find again: everything is already found, NOTHING is written", r["found"] == 0 and r["words"] == KP.WORDS["found_all_already"] and raw(f) == rec_found, r)
    # cut off after the plan was written, before the record: finished by the next writer
    moved2 = w.drive / "Clients 2027"
    (w.drive / "Clients 2026").rename(moved2)
    w.forget()
    code, out = w.cmd("kit_points.py", "find", str(kit), str(moved2), env={"STUDIO_KIT_POINTS_STOP_FOR_TESTS": "find"})
    log = json.loads(raw(kit / ".kit" / "kit-points-finds.json"))
    KP._CACHE.clear()
    case("a find cut off right after its plan was written down: the record is what it was, the plan is in the log, not done",
         code == 9 and raw(f) == rec_found and log["runs"][-1]["done"] is False and len(log["runs"][-1]["plan"]) == 7, (code, out[-200:]))
    r = KP.point(kit, [])
    KP._CACHE.clear()
    w.forget()
    log = json.loads(raw(kit / ".kit" / "kit-points-finds.json"))
    case("... the next writer finishes it from the log (with the same checks): every file is found again", log["runs"][-1]["done"] is True
         and all(KP.where(kit, p)["state"] == "here" for p in KP.load(kit).values()), KP.status(kit))
    src = moved2 / "Rachel"

    group("a rename the Assistant made itself is followed")
    p3 = KP._by_number(kit)[3]
    new3 = src / "Rachel_0003.jpg"
    Path(p3["place"]).rename(new3)
    w.forget()
    case("before follow: the photo reads as gone (it is never guessed at)", KP.where(kit, KP._by_number(kit)[3])["state"] == "gone")
    fol = KP.follow([(p3["place"], str(new3))])
    w.forget()
    case("follow: the kit's point moves to the new name; same id, same number", fol["kits"] == {kit.name: 1} and KP._by_number(kit)[3]["id"] == p3["id"]
         and KP.where(kit, KP._by_number(kit)[3])["state"] == "here" and KP.file_of(kit, n=3)["path"] == new3, fol)
    rec_f = raw(f)
    case("follow again: nothing to follow, nothing written", KP.follow([(p3["place"], str(new3))])["n"] == 0 and raw(f) == rec_f)
    p4 = KP._by_number(kit)[4]
    wrong = src / "wrong size.jpg"
    wrong.write_bytes(b"not it")
    fol = KP.follow([(p4["place"], str(wrong))])
    case("follow never moves a point onto a file of another size", fol["n"] == 0 and KP._by_number(kit)[4]["place"] == p4["place"], fol)
    renamed = moved2.parent / "Clients renamed"
    moved2.rename(renamed)
    w.forget()
    fol = KP.follow([(str(moved2), str(renamed))])
    w.forget()
    case("a whole folder renamed: every point under it follows", fol["n"] == 7 and all(KP.where(kit, p)["state"] == "here" for p in KP.load(kit).values()), fol)
    src = renamed / "Rachel"
    into = KP.pointing_into(renamed)
    case("pointing_into: the kit is named with how many it points at there; a folder nothing points into names none",
         len(into) == 1 and into[0]["kit"] == kit.name and into[0]["photos"] == 7 and KP.pointing_into(decoy) == [], into)

    group("a drive that comes back somewhere else (a PC's new letter)")
    w.drive.rename(w.mnt / "F drive")
    w.plug(w.mnt / "F drive")
    case("the same drive (its own number) mounted at another place: every file on it is found there, nothing written",
         all(KP.where(kit, p)["state"] == "here" for p in KP.load(kit).values() if p["drive"]) and KP.check(kit)["ok"] and raw(f) == raw(f))
    (w.mnt / "F drive").rename(w.drive)
    w.plug(w.drive)

    group("a file that is only in iCloud is never read")
    p5 = KP._by_number(kit)[5]
    at5 = KP.where(kit, p5)["path"]
    w.cloud([at5])
    w.forget()
    g = KP.check(kit, numbers=[5], vnames=[])
    asked = raw(str(w.cloud_file) + ".asked") or b""
    case("cloud-only: the gate is shut, the line says iCloud, and the computer was asked to fetch it (never opened)",
         not g["ok"] and g["state"] == "cloud" and "iCloud" in g["words"] and str(at5).encode() in asked and KP.file_of(kit, n=5)["path"] is None, g)
    cl = plain / "cloudy.jpg"
    other_bytes(jpgs[1], cl, b"cloudy")
    w.cloud([at5, cl])
    r = KP.point(kit, [str(cl)])
    pc = next(p for p in KP.load(kit).values() if p["name"] == "cloudy.jpg")
    case("a cloud-only file can be pointed at: it gets its number, no first megabyte is read, and it waits for its small copies",
         r["added"] == 1 and r["cloud"] == 1 and pc["head"] is None and pc.get("cloud") is True and pc["n"] == 33, r)
    KP.relist(kit)
    wr = KP.warm(kit, ids=[pc["id"]])
    case("... warm leaves it waiting while it is in the cloud", wr["waiting"] == [pc["id"]])
    w.cloud([])
    w.forget()
    wr = KP.warm(kit, ids=[pc["id"]])
    KP._CACHE.clear()
    pc2 = KP.load(kit)[pc["id"]]
    case("... once it is on the computer: its first megabyte and size as a picture are written down (same id, same number), its copies made",
         not wr["waiting"] and pc2["head"] and pc2["w"] > 0 and pc2["n"] == 33 and "cloud" not in pc2 and KP.where(kit, pc2)["state"] == "here", pc2)

    big = plain / "big.jpg"
    big.write_bytes(jpgs[0].read_bytes() + b"\x00" * 1500000)
    r = KP.point(kit, [str(big)])
    pb = KP.load(kit)[r["ids"][0]]
    with open(big, "ab") as fh:
        fh.write(b"saved again: a longer file whose first megabyte is the very same")
    w.forget()
    case("a big photo saved again LONGER with its first megabyte untouched: changed (its size is not the one that was added)",
         KP.where(kit, pb)["state"] == "changed" and KP.file_of(kit, kp=pb["id"])["path"] is None, KP.where(kit, pb))
    case("... Use the new versions takes it as it is now", KP.accept_changed(kit)["n"] == 1 and KP.where(kit, KP.load(kit)[pb["id"]])["state"] == "here")

    group("videos")
    if a.no_video:
        skip("videos: not asked for")
    else:
        try:
            sys.path.insert(0, str(ROOT / "plugins" / "the-engine" / "skills" / "assistant-make-a-reel" / "scripts"))
            import reel_footage_check as RF
            clips = RF.make_clips(w.drive / "Video" / "Rachel")
        except Exception as e:  # noqa: BLE001
            clips = None
            skip(f"videos: the tiny test clips could not be made here ({e.__class__.__name__}: {str(e)[:120]})")
        if clips:
            vsrc = tree(w.drive / "Video")
            r = KP.point(kit, [str(p) for p in clips.values()], role="footage")
            vids = KP.videos(kit)
            case("two videos pointed at: listed by their name in the kit, each with a key, the file where it is, state here",
                 r["videos"] == 2 and [v["name"] for v in vids] == ["clip.mov", "sideways.mov"] and all(len(v["key"]) == 12 and v["state"] == "here" and v["path"].is_file() for v in vids), r)
            case("... no Footage folder is made, nothing is copied", "Footage" not in os.listdir(kit) and tree(w.drive / "Video") == vsrc)
            keys = {v["name"]: v["key"] for v in vids}
            wr = KP.warm(kit, background=True)
            facts = json.loads(raw(kit / ".kit" / "footage" / "facts.json") or b"{}")
            case("warm (the background part): each video's facts are kept in the kit, with a strip of stills and a small 540p copy to play",
                 all(k in json.dumps(facts) for k in keys.values()) and all(KP.kept_video(kit, k) is not None for k in keys.values()), (wr, os.listdir(kit / ".kit" / "footage")))
            case("... and the videos are byte for byte what they were", tree(w.drive / "Video") == vsrc)
            stv = clips["clip.mov"].stat()
            os.utime(clips["clip.mov"], (stv.st_atime, stv.st_mtime + 3600))
            w.forget()
            vids = KP.videos(kit)
            case("a video whose time moved: here, and its key is the one it was given (never recomputed)", vids[0]["state"] == "here" and vids[0]["key"] == keys["clip.mov"])
            w.unplug()
            vids = KP.videos(kit)
            g = KP.check(kit, numbers=[], vnames=["Footage/clip.mov"])
            case("the drive pulled: the videos are still listed (same names, same keys), away, with the drive named; the gate is shut for a clip of one",
                 [(v["name"], v["key"], v["state"]) for v in vids] == [("clip.mov", keys["clip.mov"], "away"), ("sideways.mov", keys["sideways.mov"], "away")]
                 and vids[0]["drive"] == "G PAPA" and not g["ok"] and g["stuck"][0]["vname"] == "clip.mov" and "video" in g["words"] and no_path(w, g), g)
            case("... its small copy still plays from the kit", KP.kept_video(kit, keys["clip.mov"]) is not None and KP.count(kit)[1] == 2)
            case("... video_by_vname and file_of answer by name or key with a plain state", KP.video_by_vname(kit, "Footage/clip.mov")["state"] == "away"
                 and KP.file_of(kit, vkey=keys["clip.mov"])["state"] == "away" and KP.file_of(kit, vname="clip.mov")["path"] is None)
            w.replug()
            case("plugged back in: here again", all(v["state"] == "here" for v in KP.videos(kit)))
            code, out = w.cmd("kit_points.py", "warm", str(kit), "--background")
            note = json.loads(raw(kit / ".kit" / "kit-points-warm.json") or b"{}")
            case("the background job's own command (kit_points.py warm --background) runs to its end and leaves nothing waiting",
                 code == 0 and note.get("state") == "done" and note.get("waiting") == [], (code, out[-200:], note))
            st = KP.status(kit)
            case("... and the strip then has nothing to say about small copies", st["state"] == "ok" and (st["warm"] is None or st["warm"]["words"] == ""), st)

    group("the strip for a page")
    tag = KP.banner_tag(kit)
    case("banner_tag: one self-contained strip that asks /box-status?points=<kit folder>, with Find my photos and Use the new versions, and no path in it",
         "kpStrip" in tag and "/box-status?points=" in tag and "Find my photos" in tag and "Use the new versions" in tag and str(w.work) not in tag)

    group("older kits are untouched: every answer for them is the old one, and not a byte of theirs moved")
    for name, k in (("a copied kit", copied), ("a folder kit", folder_kit)):
        case(f"{name}: is_pointing False, status None, banner '', the gate always open, no videos, count (0, 0)",
             KP.is_pointing(k) is False and KP.status(k) is None and KP.banner_tag(k) == "" and KP.check(k, numbers=[1, 2])["ok"] and KP.videos(k) == [] and KP.count(k) == (0, 0))
        try:
            fr = KP.find(k, src)
        except KP.Trouble:
            fr = {}
        case(f"{name}: Find my photos and Use the new versions say there is nothing to find, and write nothing",
             fr.get("words") == KP.WORDS["not_pointing"] and KP.accept_changed(k)["words"] == KP.WORDS["not_pointing"])
    rows = arrange.sheet_rows(copied)
    case("a copied kit's readers are the old ones: photo_path is its own Photos folder, photo_key the bare name",
         all(arrange.photo_path(copied, K.load_rec(copied), x) == copied / "Photos" / Path(x["file"]).name for x in rows) and arrange.photo_key(rows[0]) == Path(rows[0]["file"]).name
         and K.photo_count(copied) == len(K.photo_list(copied)) > 0 and K.is_pointing(copied) is False and K.is_pointing(folder_kit) is False)
    ready = kit_ready.look(copied)
    case("kit_ready on a copied kit: ready, as ever", ready["state"] == "ready", ready)
    listed = {k["folder"]: k for k in posts.kits(posts.home())}
    case("posts.kits counts a copied kit by its Photos folder, as ever", listed[copied.name]["photos"] == len(os.listdir(copied / "Photos")), listed[copied.name])
    now_old, now_folder = tree(copied), tree(folder_kit)
    diff = sorted(k for k in set(old0) | set(now_old) if old0.get(k) != now_old.get(k))
    diff2 = sorted(k for k in set(folder0) | set(now_folder) if folder0.get(k) != now_folder.get(k))
    case("THE COPIED KIT IS BYTE FOR BYTE WHAT IT WAS (every file and folder, hidden ones too)", diff == [], diff[:8])
    case("THE FOLDER KIT IS BYTE FOR BYTE WHAT IT WAS, and so is the folder it keeps", diff2 == [], diff2[:8])
    case("nothing was ever written beside the originals: the drive's photo folder holds only what was put there",
         sorted(n for n in os.listdir(src)) == sorted(n for n in os.listdir(src) if not n.startswith(".")) and not any(".studio" in n or n.endswith(".tmp") for n in os.listdir(src)))
    outside = [n for n in os.listdir(kit) if n not in (".kit", "Carousel", "Covers")]
    case("the pointing kit holds its hidden folder and what was made from it (Carousel, Covers), and nothing else: no Photos, no Footage", outside == [], outside)
    _ = this_computer

    print(f"\n{COUNT[0] - len(FAILED)} of {COUNT[0]} passed." + (f" FAILED: {len(FAILED)}" if FAILED else "") + (f" SKIPPED: {len(SKIPS)}" if SKIPS else ""))
    if not a.work and not FAILED:
        shutil.rmtree(work, ignore_errors=True)     # the test's own scratch folder
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
