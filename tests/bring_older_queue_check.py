#!/usr/bin/env python3
"""A brought reel's post follows its reel (Nicole's v36, section 5, Dec 1): bring_older.follow_queue and the one-time
repair, `bring_older.py follow-queue "<kit>"`. Since the fix round (Dec 2) also: a real bring (one thing said per
post; a bring cut off before the queue follows is finished by the next run), the repair naming a post it left and
exiting 1 on a queue it can't read, the nudge keys under their real names, the thumbnail on a PC and beside a
different picture, and a PC's calendar file following a moved post as one event.

    python3 tests/bring_older_queue_check.py

A pretend Assistant in a scratch folder (a scratch STUDIO_HOME, never the real ~/.studio): one post kit whose reel
record says two reels were brought from the older pages, one under its older id (v2, nothing to follow) and one
under a NEW id (hers v1, ours v3); a posting queue with the first reel's post made from that reel's CapCut project,
a post of the first reel made from some other project, the v2 post, and another kit's post. What it holds:
  * the post made from the brought reel's project moves to the reel's new id (its version and reel name with it),
    its thumbnail is COPIED under the new name (the old file stays), a reminder key follows it;
  * the post made from another project stays, as do the v2 post and the other kit's post; the queue is saved whole
    with the version before kept (posting.prev.json);
  * run twice: nothing changes; a dry run changes nothing and says what would move; a new id already taken: the
    post stays; a reel that was never made: nothing moves;
  * the repair command finds the kit by its folder or a few words of it, says what it did, and refuses an unknown
    kit in plain words; the reel record is only read;
  * follow_queue never raises (a queue file that isn't JSON: the trouble is said, nothing written).
Every line says PASS or FAIL; exit 1 only when something FAILED. Python 3.9, standard library only.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "plugins" / "the-engine" / "skills" / "studio-manager" / "scripts"
TMP = Path(tempfile.mkdtemp(prefix="bring-older-queue-")).resolve()
STUDIO = TMP / "studio"
HOME = TMP / "The Assistant"
CONTENT = HOME / "Your Content"
os.environ.update(STUDIO_HOME=str(STUDIO), STUDIO_NO_WINDOWS_FOR_TESTS="1", PYTHONIOENCODING="utf-8")
sys.path.insert(0, str(SCRIPTS))

PASSED, FAILED = [], []
QUEUE = "2026-10-18 Queue"
OTHER = "2026-10-18 Other"
OLD_ID = "kit:2026-10-18-queue-reel"
NEW_ID = "kit:2026-10-18-queue-reel-v3"


def tname(pid):
    """A piece's thumbnail file name as posting_queue.thumb_file makes it on this computer (a PC has "_" for the colon)."""
    return (pid.replace(":", "_") if os.name == "nt" else pid) + ".jpg"


def check(name, ok, detail=""):
    (PASSED if ok else FAILED).append(name)
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "   [%s]" % str(detail)[:900]), flush=True)


def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=1, ensure_ascii=False), encoding="utf-8")


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def sha(path):
    return hashlib.sha1(Path(path).read_bytes()).hexdigest()


def run(*args):
    r = subprocess.run([sys.executable, str(SCRIPTS / "bring_older.py"), *args], capture_output=True, encoding="utf-8", errors="replace",
                       env=dict(os.environ), timeout=120)
    return r.returncode, r.stdout + r.stderr


def make_kit(folder, rec):
    k = CONTENT / folder
    for d in (".kit", "Photos"):
        (k / d).mkdir(parents=True, exist_ok=True)
    write(k / ".kit" / "kit.json", {"name": folder.split(" ", 1)[1], "folder": folder})
    write(k / ".kit" / "reel-page.json", rec)
    return k


def queue(pieces, reminded=None):
    write(STUDIO / "posting.json", {"interval": 3.0, "reminded": reminded if reminded is not None else {}, "pieces": pieces})


def pieces():
    return {x["id"]: x for x in read(STUDIO / "posting.json")["pieces"]}


REC = {"v": 1, "rev": 3,
       "versions": [{"id": "v1", "name": "Reel 1"}, {"id": "v2", "name": "White Backdrop"}, {"id": "v3", "name": "Fun Maternity"}],
       "current": "v1",
       "brought_from": {"v2": {"file": "Queue.json", "id": "v2", "when": 1764570000},
                        "v3": {"file": "Queue.json", "id": "v1", "when": 1764570000}},
       "made": [{"project": "Queue reel", "version": "v3", "when": 1764560000, "picks": "1,2"},
                {"project": "Queue reel 2", "version": "v2", "when": 1764560100, "picks": "2,3"}]}


def fresh_queue():
    kit = str(CONTENT / QUEUE)
    (STUDIO / "posting-thumbs").mkdir(parents=True, exist_ok=True)
    thumb = STUDIO / "posting-thumbs" / tname(OLD_ID)
    thumb.write_bytes(b"\xff\xd8 the old reel's tile \xff\xd9")
    queue([
        {"id": OLD_ID, "kit": kit, "shoot_name": "Queue", "kind": "reel", "status": "green", "slot": 1, "date": "2026-12-03",
         "where": "Queue reel", "thumb": "posting-thumbs/" + tname(OLD_ID), "remind_on": True, "remind_time": "09:00"},
        {"id": "kit:2026-10-18-queue-reel-v2", "kit": kit, "shoot_name": "Queue", "kind": "reel", "status": "green", "slot": 2, "where": "Queue reel 2", "reel_name": "White Backdrop"},
        {"id": "kit:2026-10-18-other-reel", "kit": str(CONTENT / OTHER), "shoot_name": "Other", "kind": "reel", "status": "yellow", "where": "Other reel"},
        {"id": "kit:2026-10-18-queue-carousel", "kit": kit, "shoot_name": "Queue", "kind": "carousel", "status": "red"},
    ], reminded={"today:" + OLD_ID + ":2026-12-03": True, "late:kit:2026-10-18-other-reel:2026-12-01": True})
    return thumb


# ---------- fix round, Dec 2 ----------

def e2e_world(name):
    """A real `bring_older.py bring` (the reviewer's setup): a post kit whose first reel is ours and taken, her older
    v1 made as "Queue reel", and its post on the posting queue under the first reel's id. Its own STUDIO_HOME."""
    import struct
    import time
    T = TMP / name
    studio, home = T / "studio", T / "The Assistant"
    content, old, store = home / "Your Content", home / ".studio", T / "capcut"
    studio.mkdir(parents=True)
    store.mkdir()
    write(studio / "studio.json", {"posts": {"home": str(home)}})
    (home / "Drop a shoot here").mkdir(parents=True)
    k = content / QUEUE
    for d in (".kit", "Photos", "Music", "Footage", "Talking"):
        (k / d).mkdir(parents=True)
    names = ["p1.jpg", "p2.jpg", "p3.jpg"]
    for f in names:
        (k / "Photos" / f).write_bytes(b"\xff\xd8\xff\xc0\x00\x11\x08" + struct.pack(">HH", 1800, 1200) + b"\x03" + bytes(9) + b"\xff\xd9" + f.encode())
        t = time.time() - 40 * 86400
        os.utime(str(k / "Photos" / f), (t, t))
    write(k / ".kit" / "kit.json", {"name": "Queue", "folder": QUEUE})
    write(k / ".kit" / "sheet.json", {"folder": str(k / "Photos"), "photos": [{"n": i, "file": str(k / "Photos" / f), "w": 1200, "h": 1800, "way": "tall"}
                                                                            for i, f in enumerate(names, 1)], "retired": []})
    mark = hashlib.sha1(QUEUE.encode()).hexdigest()[:12]
    write(old / "cache" / "photos" / mark / "photos.json", [{"n": i, "src": "/photo/%d" % i, "w": 1200, "h": 1800, "file": f, "way": "tall"}
                                                           for i, f in enumerate(names, 1)])
    order = lambda t: [{"n": int(x.rstrip("+-")), "h": x[-1] if x[-1] in "+-" else ""} for x in t.split(",")]
    import arrange
    write(k / ".kit" / "reel-page.json", {"v": 1, "rev": 2, "stamp": arrange.sheet_stamp(k),
                                         "saved": {"picks": order("3"), "mine": True, "mine_picks": order("3"), "song": None, "vibe": "beat", "footage": None,
                                                   "style": "first", "ask": "", "feel": "", "sel": {}, "updated": 1763100000.0}})
    (store / "Queue reel").mkdir()
    write(old / "reel-pages" / (QUEUE + ".json"), {"saved": {"picks": order("1,2"), "mine": True, "song": None, "vibe": "beat"},
                                                 "made": [{"project": "Queue reel", "picks": "1,2", "vibe": "beat", "when": 1763000001.0}]})
    (studio / "posting-thumbs").mkdir()
    (studio / "posting-thumbs" / tname(OLD_ID)).write_bytes(b"thumb")
    write(studio / "posting.json", {"interval": 3.0, "reminded": {}, "pieces": [
        {"id": OLD_ID, "kit": str(k), "shoot_name": "Queue", "kind": "reel", "status": "green", "date": "2026-12-05", "where": "Queue reel",
         "thumb": "posting-thumbs/" + tname(OLD_ID)}]})
    env = dict(os.environ, STUDIO_HOME=str(studio), ASSISTANT_TEST_TALKING_STORE=str(store), REMINDERS_BACKEND="none")

    def go(*args, stop=None):
        e = dict(env)
        if stop:
            e["ASSISTANT_TEST_BRING_STOP"] = stop
        r = subprocess.run([sys.executable, str(SCRIPTS / "bring_older.py"), *args], capture_output=True, encoding="utf-8", errors="replace", env=e, timeout=300)
        return r.returncode, r.stdout + r.stderr
    return k, studio, go


def check_bring_whole():
    """The queue follows inside a real bring, says one thing per post, and a bring cut off before the queue follows
    is finished by the next run."""
    k, studio, go = e2e_world("e2e-plain")
    code, out = go("look", "--shoot", "Queue")
    check("look: a post that will go with the brought reel is said as going with it, never with a Check line to take it out (one thing per post)",
          code == 0 and "goes with it" in out and "Check:" not in out and "take it out of the queue" not in out, out[-900:])
    q = read(studio / "posting.json")
    q["pieces"][0]["where"] = "Some other project"
    write(studio / "posting.json", q)
    code, out = go("look", "--shoot", "Queue")
    check("look: a post made from some other project gets the Check line, which says it stays",
          "Check:" in out and "stays with it" in out and "goes with it" not in out, out[-900:])
    q["pieces"][0]["where"] = "Queue reel"
    write(studio / "posting.json", q)
    code, out = go("bring", "--shoot", "Queue")
    ids = [x["id"] for x in read(studio / "posting.json")["pieces"]]
    moved = [l for l in out.splitlines() if "now belongs to the reel" in l]
    check("bring: the post follows the brought reel, said once, and nothing in the same output tells the Assistant to take it out",
          code == 0 and OLD_ID not in ids and any(i.startswith(OLD_ID + "-v") for i in ids) and len(moved) == 1 and "take it out of the queue" not in out, (ids, out[-900:]))

    k, studio, go = e2e_world("e2e-cut")
    code, out = go("bring", "--shoot", "Queue", stop="before-queue")
    rec = read(k / ".kit" / "reel-page.json")
    check("a bring cut off after the reel record is saved and before the queue follows: the reel is brought, the post still on the first reel",
          code == 9 and len(rec.get("brought_from") or {}) == 1 and [x["id"] for x in read(studio / "posting.json")["pieces"]] == [OLD_ID], (code, rec.get("brought_from")))
    code, out = go("bring", "--shoot", "Queue")
    ids = [x["id"] for x in read(studio / "posting.json")["pieces"]]
    check("...the next run says 'already brought' and the queue follows all the same (the post on the brought reel's new id)",
          code == 0 and "already brought" in out and OLD_ID not in ids and any(i.startswith(OLD_ID + "-v") for i in ids) and "now belongs to the reel" in out, (ids, out[-600:]))
    code, out = go("bring", "--shoot", "Queue")
    check("...and once more: nothing moves, nothing said about the queue", code == 0 and "now belongs" not in out and [x["id"] for x in read(studio / "posting.json")["pieces"]] == ids, out[-400:])


def check_repair_says(kit):
    """The repair names a post it left, and why; 'already follows' only when every candidate already has the new
    id; exit 1 when the queue can't be read."""
    fresh_queue()
    ps0 = pieces()
    ps0[OLD_ID].pop("where")
    queue(list(ps0.values()))
    code, out = run("follow-queue", QUEUE)
    check("repair: a post on the old id that wasn't made from the brought reel's project (no 'where') is named as staying, never 'already follows'",
          code == 0 and "stays with the reel" in out and "already follows" not in out and OLD_ID in pieces(), (code, out[-400:]))
    one = make_kit("2026-10-20 Lost", {"v": 1, "brought_from": {"v1": {"file": "Lost.json", "id": "v2", "when": 1764570000}}})
    queue([{"id": "kit:2026-10-20-lost-reel-v2", "kit": str(one), "shoot_name": "Lost", "kind": "reel", "status": "green", "where": "Lost reel"}])
    code, out = run("follow-queue", "Lost")
    check("repair: a brought reel with no CapCut project on this computer: its post stays, and the repair says it can't tell (never 'already follows')",
          code == 0 and "can't tell" in out and "already follows" not in out and "kit:2026-10-20-lost-reel-v2" in pieces(), (code, out[-400:]))
    if (STUDIO / "posting.prev.json").exists():        # (Dec 24) with a version before beside it the queue is read from that one
        (STUDIO / "posting.prev.json").unlink()
    (STUDIO / "posting.json").write_text("{not json", encoding="utf-8")
    code, out = run("follow-queue", QUEUE)
    check("repair: a queue that can't be read is exit 1, with the line to run it again", code == 1 and "follow-queue" in out, (code, out[-300:]))


def check_keys_and_thumbs(kit, PQ, bring_older):
    placed = [({"id": "v1", "made": [{"project": "Queue reel"}]}, "v3", "Fun Maternity")]
    fresh_queue()
    q = read(STUDIO / "posting.json")
    q["reminded"] = {"due:%s:2026-12-03" % OLD_ID: True, "late:" + OLD_ID: True, "stale:" + OLD_ID: True, "late:kit:2026-10-18-other-reel": True}
    write(STUDIO / "posting.json", q)
    bring_older.follow_queue(kit, placed)
    rem = read(STUDIO / "posting.json")["reminded"]
    check("the nudges already given follow the post under their real names: due:<id>:<day>, late:<id>, stale:<id>; another post's stay",
          rem == {"due:%s:2026-12-03" % NEW_ID: True, "late:" + NEW_ID: True, "stale:" + NEW_ID: True, "late:kit:2026-10-18-other-reel": True}, rem)
    # a different picture already under the new name: never written over, the copy takes a name beside it
    fresh_queue()
    clash = STUDIO / "posting-thumbs" / tname(NEW_ID)
    clash.write_bytes(b"another picture")
    bring_older.follow_queue(kit, placed)
    th = pieces()[NEW_ID]["thumb"]
    check("a different picture already under the new name stays as it was; the post's copy takes a name beside it",
          clash.read_bytes() == b"another picture" and th not in ("posting-thumbs/" + tname(NEW_ID), "posting-thumbs/" + tname(OLD_ID))
          and (STUDIO / th).read_bytes() == b"\xff\xd8 the old reel's tile \xff\xd9", th)
    clash.unlink()
    for f in (STUDIO / "posting-thumbs").glob("*-moved*"):
        f.unlink()
    # the same picture already there: used as it is
    fresh_queue()
    clash.write_bytes(b"\xff\xd8 the old reel's tile \xff\xd9")
    bring_older.follow_queue(kit, placed)
    check("the very same picture already under the new name: the post uses it", pieces()[NEW_ID]["thumb"] == "posting-thumbs/" + tname(NEW_ID))
    clash.unlink()
    # a PC: the thumbnail's name has "_" for the colon (posting_queue.thumb_file); it is copied all the same
    was = PQ.this_computer.WINDOWS
    try:
        PQ.this_computer.WINDOWS = True
        fresh_queue()
        q = read(STUDIO / "posting.json")
        pc_old = PQ.thumb_file(OLD_ID)
        pc_old.write_bytes(b"pc tile")
        q["pieces"][0]["thumb"] = "posting-thumbs/" + pc_old.name
        write(STUDIO / "posting.json", q)
        bring_older.follow_queue(kit, placed)
        th = pieces()[NEW_ID]["thumb"]
    finally:
        PQ.this_computer.WINDOWS = was
    check("on a PC (the colon is '_' in the file's name) the thumbnail is copied under the new id's name too, the old file kept",
          th == "posting-thumbs/" + NEW_ID.replace(":", "_") + ".jpg" and (STUDIO / th).read_bytes() == b"pc tile" and pc_old.is_file(), th)


def check_pc_calendar_file():
    """A PC's calendar file follows a moved post: one event, never a second beside it (reminders.CalendarFiles.set
    keeps the uid it was made under)."""
    T = TMP / "pcdup"
    studio, home = T / "studio", T / "The Assistant"
    k = home / "Your Content" / QUEUE
    (k / "Photos").mkdir(parents=True)
    write(k / ".kit" / "kit.json", {"name": "Queue", "folder": QUEUE})
    write(k / ".kit" / "reel-page.json", {"v": 1, "rev": 3, "versions": [{"id": "v1", "name": "Reel 1"}, {"id": "v3", "name": "Reel 1 (older)"}], "current": "v1",
                                         "brought_from": {"v3": {"file": "Queue.json", "id": "v1", "when": 1}},
                                         "made": [{"project": "Queue reel", "version": "v3", "when": 1, "picks": "1,2"}]})
    write(studio / "studio.json", {"posts": {"home": str(home)}})
    write(studio / "posting.json", {"interval": 3.0, "remind": {"calendar": "calendar file"}, "reminded": {}, "pieces": [
        {"id": OLD_ID, "kit": str(k), "shoot_name": "Queue", "kind": "reel", "status": "green", "slot": 1, "date": "2026-12-05", "where": "Queue reel",
         "remind_on": True, "remind_time": "09:00"}]})
    env = dict(os.environ, STUDIO_HOME=str(studio), REMINDERS_BACKEND="file", STUDIO_TODAY="2026-12-02")

    def sub(script, *args):
        return subprocess.run([sys.executable, str(SCRIPTS / script), *args], capture_output=True, encoding="utf-8", errors="replace", env=env, timeout=120)
    sub("reminders.py", "sync")
    stf = next((studio / "reminders").rglob("state.json"))
    st = read(stf)
    for u in st:
        st[u]["ever_opened"], st[u]["opened"] = True, st[u]["seq"]       # as if opened in their calendar app
    write(stf, st)
    sub("bring_older.py", "follow-queue", QUEUE)
    q = read(studio / "posting.json")
    q["pieces"][0]["date"] = "2026-12-07"
    write(studio / "posting.json", q)
    sub("reminders.py", "sync")
    st = read(stf)
    live = [(e["id"], e["date"]) for e in st.values() if not e.get("cancelled")]
    check("a PC: the moved post's calendar file is the same event, changed to its new day (one event, not a second beside the first)",
          q["pieces"][0]["id"] != OLD_ID and len(st) == 1 and live == [(q["pieces"][0]["id"], "2026-12-07")] and len(list((studio / "reminders").rglob("*.ics"))) == 1, st)


def main():
    STUDIO.mkdir(parents=True)
    write(STUDIO / "studio.json", {"posts": {"home": str(HOME)}})
    import bring_older
    import posting_queue as PQ
    import reels
    check("the scratch home, never the real one", Path(PQ.HOME) == STUDIO and ".studio" not in str(PQ.HOME) and Path(bring_older.posts.home()) == HOME)
    kit = make_kit(QUEUE, REC)
    make_kit(OTHER, {"v": 1, "made": [{"project": "Other reel", "when": 1764560000}]})
    rec_before = sha(kit / ".kit" / "reel-page.json")

    # ----- follow_queue, as bring() calls it -----
    thumb = fresh_queue()
    before_text = (STUDIO / "posting.json").read_text(encoding="utf-8")
    placed = [({"id": "v1", "made": [{"project": "Queue reel"}]}, "v3", "Fun Maternity"),
              ({"id": "v2", "made": [{"project": "Queue reel 2"}]}, "v2", "White Backdrop")]
    lines = bring_older.follow_queue(kit, placed)
    ps = pieces()
    check("the post made from the brought reel's CapCut project moves to the reel's new id, with its version and the reel's name, everything else on it kept",
          NEW_ID in ps and OLD_ID not in ps and ps[NEW_ID]["version"] == "v3" and ps[NEW_ID]["reel_name"] == "Fun Maternity"
          and ps[NEW_ID]["status"] == "green" and ps[NEW_ID]["slot"] == 1 and ps[NEW_ID]["date"] == "2026-12-03" and ps[NEW_ID]["remind_on"] is True
          and ps[NEW_ID]["where"] == "Queue reel", ps)
    check("...and says so in one line naming the post and the reel", len(lines) == 1 and "\"Queue reel\"" in lines[0] and "\"Fun Maternity\"" in lines[0], lines)
    new_thumb = STUDIO / "posting-thumbs" / tname(NEW_ID)
    check("its thumbnail is copied under the new name; the old file stays, byte for byte",
          ps[NEW_ID]["thumb"] == "posting-thumbs/" + tname(NEW_ID) and new_thumb.is_file() and thumb.is_file() and sha(new_thumb) == sha(thumb), ps[NEW_ID].get("thumb"))
    rem = read(STUDIO / "posting.json")["reminded"]
    check("a reminder key of the post follows it; another post's key is untouched", rem == {"today:" + NEW_ID + ":2026-12-03": True, "late:kit:2026-10-18-other-reel:2026-12-01": True}, rem)
    check("the v2 post (its id kept, nothing to follow), the other kit's post and the carousel are exactly as they were",
          ps["kit:2026-10-18-queue-reel-v2"]["where"] == "Queue reel 2" and ps["kit:2026-10-18-other-reel"]["status"] == "yellow"
          and ps["kit:2026-10-18-queue-carousel"]["status"] == "red" and len(ps) == 4, sorted(ps))
    check("the queue was saved whole, with the version before kept as posting.prev.json",
          (STUDIO / "posting.prev.json").read_text(encoding="utf-8") == before_text and read(STUDIO / "posting.json")["interval"] == 3.0)
    check("the reel record was only read", sha(kit / ".kit" / "reel-page.json") == rec_before)
    # twice
    text1 = (STUDIO / "posting.json").read_text(encoding="utf-8")
    lines2 = bring_older.follow_queue(kit, placed)
    check("run twice: nothing moves, nothing is said, the queue file is byte for byte the same", not lines2 and (STUDIO / "posting.json").read_text(encoding="utf-8") == text1, lines2)

    # ----- a post made from ANOTHER project of the first reel: stays -----
    fresh_queue()
    ps0 = pieces()
    ps0[OLD_ID]["where"] = "Some other project"
    queue(list(ps0.values()))
    lines = bring_older.follow_queue(kit, placed)
    check("a post of that reel made from some other CapCut project stays where it is (only a post made from the brought reel's own project moves)",
          not lines and OLD_ID in pieces() and NEW_ID not in pieces(), (lines, sorted(pieces())))

    # ----- the new id taken: stays -----
    fresh_queue()
    ps0 = pieces()
    ps0[NEW_ID] = {"id": NEW_ID, "kit": str(kit), "shoot_name": "Queue", "kind": "reel", "status": "red"}
    queue(list(ps0.values()))
    lines = bring_older.follow_queue(kit, placed)
    check("the new id already taken by another post: nothing moves, nothing is renamed", not lines and OLD_ID in pieces() and pieces()[NEW_ID]["status"] == "red", lines)

    # ----- never made: nothing -----
    fresh_queue()
    lines = bring_older.follow_queue(kit, [({"id": "v1", "made": []}, "v3", "Fun Maternity")])
    check("a brought reel that was never made (no CapCut project): no post was made from it, so nothing moves", not lines and OLD_ID in pieces(), lines)

    # ----- a dry run -----
    fresh_queue()
    text0 = (STUDIO / "posting.json").read_text(encoding="utf-8")
    lines = bring_older.follow_queue(kit, placed, dry=True)
    check("a dry run says what would move and changes nothing", len(lines) == 1 and lines[0].startswith("Would move the post")
          and (STUDIO / "posting.json").read_text(encoding="utf-8") == text0, lines)

    # ----- a queue that isn't JSON: said, never raised, nothing written -----
    if (STUDIO / "posting.prev.json").exists():        # (Dec 24) with a version before beside it the queue is read from that one
        (STUDIO / "posting.prev.json").unlink()
    (STUDIO / "posting.json").write_text("{not json", encoding="utf-8")
    try:
        lines = bring_older.follow_queue(kit, placed)
        ok = True
    except Exception as e:  # noqa: BLE001
        lines, ok = [repr(e)], False
    check("a queue file that can't be read: follow_queue never raises; the reel is brought all the same and the trouble is said with the repair command named",
          ok and (not lines or ("follow-queue" in lines[0])) and (STUDIO / "posting.json").read_text(encoding="utf-8") == "{not json", lines)

    # ----- the repair command -----
    fresh_queue()
    code, out = run("follow-queue", QUEUE, "--dry-run")
    check("follow-queue --dry-run: says what would move, changes nothing", code == 0 and "Would move the post" in out and OLD_ID in pieces(), (code, out[-300:]))
    code, out = run("follow-queue", "queue")
    ps = pieces()
    check("follow-queue \"queue\" (a few words of the kit's name): the post moves, with the thumbnail and the reminder key, and the command says so",
          code == 0 and NEW_ID in ps and OLD_ID not in ps and "\"Fun Maternity\"" in out and ps[NEW_ID]["thumb"].endswith(tname(NEW_ID)), (code, out[-300:]))
    code, out = run("follow-queue", QUEUE)
    check("...run again: 'already follows', nothing changes", code == 0 and "already follows" in out and pieces() == ps, (code, out[-300:]))
    code, out = run("follow-queue", "Nowhere Land")
    check("an unknown kit: STOP in plain words, nothing changed", code == 2 and out.startswith("STOP:") and "Nowhere Land" in out and pieces() == ps, (code, out[-300:]))
    code, out = run("follow-queue", OTHER)
    check("a kit none of whose reels was brought under a new id: says so, exit 0", code == 0 and "nothing for the queue to follow" in out, (code, out[-300:]))
    check("the reel record is still only read, and no path of this computer was printed", sha(kit / ".kit" / "reel-page.json") == rec_before and str(TMP) not in out)
    # a kit with a plain (one-reel) record whose first reel was brought under a new id
    one = make_kit("2026-10-19 Solo", {"v": 1, "brought_from": {"v1": {"file": "Solo.json", "id": "v2", "when": 1764570000}},
                                      "made": [{"project": "Solo reel", "when": 1764560000}]})
    queue([{"id": "kit:2026-10-19-solo-reel-v2", "kit": str(one), "shoot_name": "Solo", "kind": "reel", "status": "green", "where": "Solo reel"}])
    code, out = run("follow-queue", "Solo")
    ps = pieces()
    check("a one-reel record whose reel was brought from the older pages' v2: its post \"...-reel-v2\" becomes the first reel's \"...-reel\"",
          code == 0 and "kit:2026-10-19-solo-reel" in ps and "kit:2026-10-19-solo-reel-v2" not in ps and ps["kit:2026-10-19-solo-reel"]["version"] == reels.FIRST_ID, (code, sorted(ps), out[-200:]))

    check_repair_says(kit)
    check_keys_and_thumbs(kit, PQ, bring_older)
    check_pc_calendar_file()
    check_bring_whole()

    print("\n%d of %d passed.%s" % (len(PASSED), len(PASSED) + len(FAILED), (" FAILED: %d" % len(FAILED)) if FAILED else ""), flush=True)
    return 1 if FAILED else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    finally:
        shutil.rmtree(str(TMP), ignore_errors=True)
