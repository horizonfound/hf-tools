#!/usr/bin/env python3
"""A brought reel's post follows its reel (Nicole's v36, section 5, Dec 1): bring_older.follow_queue and the one-time
repair, `bring_older.py follow-queue "<kit>"`.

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
    thumb = STUDIO / "posting-thumbs" / (OLD_ID + ".jpg")
    thumb.write_bytes(b"\xff\xd8 the old reel's tile \xff\xd9")
    queue([
        {"id": OLD_ID, "kit": kit, "shoot_name": "Queue", "kind": "reel", "status": "green", "slot": 1, "date": "2026-12-03",
         "where": "Queue reel", "thumb": "posting-thumbs/" + OLD_ID + ".jpg", "remind_on": True, "remind_time": "09:00"},
        {"id": "kit:2026-10-18-queue-reel-v2", "kit": kit, "shoot_name": "Queue", "kind": "reel", "status": "green", "slot": 2, "where": "Queue reel 2", "reel_name": "White Backdrop"},
        {"id": "kit:2026-10-18-other-reel", "kit": str(CONTENT / OTHER), "shoot_name": "Other", "kind": "reel", "status": "yellow", "where": "Other reel"},
        {"id": "kit:2026-10-18-queue-carousel", "kit": kit, "shoot_name": "Queue", "kind": "carousel", "status": "red"},
    ], reminded={"today:" + OLD_ID + ":2026-12-03": True, "late:kit:2026-10-18-other-reel:2026-12-01": True})
    return thumb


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
    new_thumb = STUDIO / "posting-thumbs" / (NEW_ID + ".jpg")
    check("its thumbnail is copied under the new name; the old file stays, byte for byte",
          ps[NEW_ID]["thumb"] == "posting-thumbs/" + NEW_ID + ".jpg" and new_thumb.is_file() and thumb.is_file() and sha(new_thumb) == sha(thumb), ps[NEW_ID].get("thumb"))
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
          code == 0 and NEW_ID in ps and OLD_ID not in ps and "\"Fun Maternity\"" in out and ps[NEW_ID]["thumb"].endswith(NEW_ID + ".jpg"), (code, out[-300:]))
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

    print("\n%d of %d passed.%s" % (len(PASSED), len(PASSED) + len(FAILED), (" FAILED: %d" % len(FAILED)) if FAILED else ""), flush=True)
    return 1 if FAILED else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    finally:
        shutil.rmtree(str(TMP), ignore_errors=True)
