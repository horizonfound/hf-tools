#!/usr/bin/env python3
"""A post kit that POINTS at photos inside a backup's shoot folders, when those folders are renamed or joined.   # ours (kit points)

  follows      a shoot's FOLDER is renamed: every photo and video the kit points at (the backup's own, and what they
               keep in a folder of their own in there) is found where it went; numbers, picks and names unmoved; there
               and back; with the drive pulled the kit says the drive and the rename does nothing; back in, all is well
  files        a shoot's FILES keep their names while a kit points at one of those very files (nothing renamed, plain
               words, the report's page too); another shoot, or a kit that points only at their own exports, is free
  cut_off      cut off right after the files moved, part way through the moves, or while the kit's record was being
               saved: the next rename finishes it
  unread       a kit whose record can't be read is named, never guessed, and told by the next rename; meanwhile the
               files keep their names
  away         the post kits' own drive is out: never read as "no post kits"
  joined       two shoots joined into one folder: followed, also when the join was cut off at four places
  saved_again  a photo saved again since it was added is never taken for the one that was added; the rest follow
  settled      a kit made while a backup was still in its day folder follows when the shoots settle
  older        a backup nothing points into, a copied kit and a folder kit: records and logs as they always were

Everything is pretend: a scratch STUDIO_HOME, pretend drives and cards (temp folders), whole pretend backups made by
night.py itself. No page server, no browser, no window. KIT_POINTS_SCRIPTS_FOR_TESTS may name another copy of the
plugin's scripts folder (how each guard is seen to fail).

    python3 tests/kit_points_rename_check.py [--only follows,files,...]
"""
import hashlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
# Nothing here may ever look at the real ~/.studio: even the modules this test imports itself get a scratch home.
os.environ["STUDIO_HOME"] = tempfile.mkdtemp(prefix="scratch-studio-home-")
os.environ.update(STUDIO_NO_WINDOWS_FOR_TESTS="1", STUDIO_KIT_POINTS_NO_JOB_FOR_TESTS="1", STUDIO_IDEAS_POPUP_FOR_TESTS="off",
                  FACES_PRETEND="1", PHOTO_WORDS_PRETEND="1")
import report_options_check as r  # noqa: E402  (its pretend world and whole pretend backups)
import file_names_check as f  # noqa: E402  (its check(), its readers)
t, check, jread = r.t, f.check, f.jread
if os.environ.get("KIT_POINTS_SCRIPTS_FOR_TESTS"):
    t.SCRIPTS = Path(os.environ["KIT_POINTS_SCRIPTS_FOR_TESTS"])

HAS_KIT = "You already made a post kit from these photos"


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def tree(folder):
    return {p.relative_to(folder).as_posix(): sha(p) for p in sorted(Path(folder).rglob("*")) if p.is_file()}


def world(work, name, groups=(4, 3), shoots=("Beach", "Palms")):
    """One whole pretend backup on Big Kahuna; the Assistant's folder on another pretend drive, G PAPA; a folder of
    their own, Exports, inside the first shoot with two photos and a video in it."""
    w = r.new_world(work, name)
    # ours (v22 ci): a home of its own with a pretend CapCut, so a reel this test makes is never written into the
    # real CapCut on this Mac (it was, eleven times on Dec 15), and GitHub's Mac, which has no CapCut, can make one
    w["env"]["HOME"] = str(w["base"] / "user-home")
    w["env"]["ASSISTANT_TEST_CAPCUT"] = "1"
    (w["base"] / "user-home" / "Movies" / "CapCut" / "User Data" / "Projects" / "com.lveditor.draft").mkdir(parents=True)
    w["drive"], w["papa"] = r.new_drive(w, "Big Kahuna", 2000), r.new_drive(w, "G PAPA", 2000)
    t.run("studio_file.py", "set", "--drive", w["drive"], "--offered", "1", env=w["env"])
    b = r.a_backup(w, "CARD", "first card", r.DAY1, groups, list(shoots), w["drive"])
    sf = jread(w["home"] / "studio.json")
    sf["posts"] = {"home": str(w["papa"] / "The Assistant")}
    (w["home"] / "studio.json").write_text(json.dumps(sf), encoding="utf-8")
    w["content"] = w["papa"] / "The Assistant" / "Your Content"
    w["content"].mkdir(parents=True)
    if b:
        out = folder_of(w, b, "s1") / "Exports"
        out.mkdir()
        (out / "edit-1.jpg").write_bytes(f.photo(30, f.datetime(2026, 6, 4, 9, 0, 0)))
        (out / "edit-2.jpg").write_bytes(f.photo(31, f.datetime(2026, 6, 4, 9, 1, 0)))
        (out / "behind.mov").write_bytes(b"not really a film, only ever read" * 40)
    return w, b


def folder_of(w, b, shoot):
    return w["drive"] / next(s["folder"] for s in jread(b["records"] / "shoots.json")["shoots"] if s["id"] == shoot)


def ask(w, code):
    """Something asked of the Assistant's own code in this pretend world: the JSON it prints."""
    c, out = t.run_python(["-c", f"import sys, json\nsys.path.insert(0, {str(t.SCRIPTS)!r})\n{code}"], env=w["env"])
    try:
        return json.loads(out.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return {"error": out[-600:]}


def kit(w, name, *places):
    """A post kit pointing at these places (the box's own command, then what is added after)."""
    before = set(os.listdir(w["content"]))
    code, out = t.run("new_kit_box.py", "new", name, *places, env=w["env"])
    made = sorted(set(os.listdir(w["content"])) - before)
    if code or len(made) != 1:
        check(f"the pretend post kit {name} is made", False, out)
        raise SystemExit(1)
    k = w["content"] / made[0]
    t.run("kit.py", "picks", k, "--reel", "2,1", env=w["env"])
    return k


def now(w, k):
    """How the kit stands: state, numbers, names, picks, and the bytes it would read for each item."""
    got = ask(w, f"""
import kit_points as kp, hashlib
from pathlib import Path
k = Path({str(k)!r})
pts = kp.load(k)
items = {{}}
for i, p in pts.items():
    x = kp.where(k, p)
    items[p.get("vname") or str(p["n"])] = [x["state"], hashlib.sha256(x["path"].read_bytes()).hexdigest() if x["path"] else None]
s = kp.status(k)
print(json.dumps({{"state": s["state"], "drive": s["drive"], "words": s["words"], "count": kp.count(k), "items": items, "bad": kp.why_unreadable(k)}}))""")
    got["sheet"] = [(x["n"], Path(x["file"]).name) for x in (jread(k / ".kit" / "sheet.json") or {}).get("photos", [])]
    got["picks"] = (jread(k / ".kit" / "kit.json") or {}).get("picks")
    return got


def same(a, b):
    """Nothing about the kit moved: the same states, numbers, names, picks, and the very same bytes behind each."""
    return a == b and a["state"] == "ok" and a["items"] and all(x[0] == "here" for x in a["items"].values())


def rename(w, b, shoot, name, **env):
    return t.run("rename_shoot.py", b["records"], "--shoot", shoot, "--name", name, env=dict(w["env"], **env))


def files(w, b, shoot, name, *more):
    return t.run("rename_shoot.py", b["records"], "--shoot", shoot, "--files", name, *more, env=w["env"])


def join(w, b, *args, **env):
    return t.run("join_shoots.py", b["records"], *args, env=dict(w["env"], **env))


def record(k):
    return (k / ".kit" / "kit-points.json").read_bytes()


def last(b, log="rename-log.json", key="renames"):
    return jread(b["records"] / log)[key][-1]


def pull(w, drive):
    """A pretend drive pulled out: its folder is not there and no list names it. Returns how to put it back."""
    before, aside = w["listing"].read_text(encoding="utf-8"), drive.with_name(drive.name + " (pulled)")
    drive.rename(aside)
    w["listing"].write_text(json.dumps([x for x in json.loads(before) if x["path"] != str(drive)]), encoding="utf-8")

    def back():
        aside.rename(drive)
        w["listing"].write_text(before, encoding="utf-8")
    return back


# ---------------------------------------------------------------- the cases

def follows(work):
    print("A shoot's folder is renamed: the kit follows")
    w, b = world(work, "follows")
    k = kit(w, "Beach posts", folder_of(w, b, "s1"))
    was = now(w, k)
    check("before: the kit points at four photos of the backup, two exports and a video", was["count"] == [6, 1] and was["state"] == "ok" and was["picks"], was)
    theirs = {sha(p) for p in folder_of(w, b, "s1").rglob("*") if p.is_file()}
    code, out = rename(w, b, "s1", "Aurora")
    got = now(w, k)
    check("the folder takes its name", code == 0 and folder_of(w, b, "s1").name.startswith("Aurora") and folder_of(w, b, "s1").is_dir(), out)
    check("every photo and the video is found where it went: the same numbers, names, picks and bytes", same(was, got), [was, got])
    check("it is said in plain words, with no path", 'The post kit "Beach posts' in out and "follows its 7 files" in out
          and not any("/" in x for x in out.splitlines() if "post kit" in x), out)
    check("nothing of theirs was changed", {sha(p) for p in folder_of(w, b, "s1").rglob("*") if p.is_file()} == theirs)
    check("the log says which kit followed, and that none is waiting", last(b).get("kits") == {"waiting": False, "followed": {k.name: 7}}, last(b).get("kits"))
    rec, finds = record(k), (k / ".kit" / "kit-points-finds.json").read_bytes()
    code, out = rename(w, b, "s1", "Aurora")
    check("the same name again: nothing to do, and not a byte of the kit's record or log is written",
          code == 0 and "Nothing to do" in out and record(k) == rec and (k / ".kit" / "kit-points-finds.json").read_bytes() == finds, out)
    code, out = rename(w, b, "s1", "Beach")
    check("renamed back to the name it had: followed back", code == 0 and same(was, now(w, k)), out)
    code, out = rename(w, b, "s1", "beach")
    check("only the capital letters changed: still found", code == 0 and same(was, now(w, k)), out)
    code, out = rename(w, b, "s1", "Zoë & Côte")
    check("a name with accents: followed", code == 0 and same(was, now(w, k)), out)
    code, out = rename(w, b, "s1", "Beach again")
    check("... and away from it again", code == 0 and same(was, now(w, k)), out)
    rec = record(k)
    code, out = t.run("rename_shoot.py", b["records"], "--shoot", "s1", "--name", "Never", "--dry-run", env=w["env"])
    check("a dry run: nothing renamed, the kit's record untouched", code == 0 and record(k) == rec and "Never" not in folder_of(w, b, "s1").name, out)
    back = pull(w, w["drive"])
    code, out = rename(w, b, "s1", "Sunset")
    gone = now(w, k)
    check("the photos' drive pulled: the rename does nothing", code != 0 and record(k) == rec, out)
    check("... the kit says the drive by name; no number, count or pick moved", gone["state"] == "away" and gone["drive"] == "Big Kahuna" and "Big Kahuna" in gone["words"]
          and [gone[x] for x in ("count", "sheet", "picks")] == [was[x] for x in ("count", "sheet", "picks")], gone)
    back()
    check("... and back in, all is as it was", same(was, now(w, k)))
    code, out = rename(w, b, "s1", "Sunset")
    check("... and the rename goes ahead and is followed", code == 0 and same(was, now(w, k)), out)


def files_(work):
    print("A shoot's files keep their names while a post kit points at them")
    w, b = world(work, "files")
    k = kit(w, "Beach posts", folder_of(w, b, "s1"))
    was, rec, before, log = now(w, k), record(k), f.listing(w["drive"]), (b["records"] / "index.json").read_bytes()
    for more in ((), ("--dry-run",)):
        code, out = files(w, b, "s1", "Smith", *more)
        check("refused in plain words, nothing renamed" + (" (a dry run says the same)" if more else ""),
              code == 2 and HAS_KIT in out and f.listing(w["drive"]) == before and (b["records"] / "index.json").read_bytes() == log
              and not (b["records"] / "rename-log.json").exists() and record(k) == rec, out)
    got = ask(w, f"""
import serve_report as s, time
s.rebuild_report = lambda session: None
x = s.Renames({str(b["records"])!r}, {str(b["records"])!r})
x.ask("s1", "Smith", "files")
while x.worker.is_alive(): time.sleep(.05)
print(json.dumps(x.state["files:s1"]))""")
    check("the report's page says it too, with no path and no 'tell the Assistant' after it",
          got.get("state") == "problem" and HAS_KIT in got.get("line", "") and "/" not in got["line"] and "sort it out" not in got["line"], got)
    code, out = files(w, b, "s2", "Palms")
    check("another shoot, which no kit points at, takes its names", code == 0 and any(p.name == "Palms_0001.JPG" for p in folder_of(w, b, "s2").iterdir()), out)
    check("... and the kit stands as it did", same(was, now(w, k)))
    w, b = world(work, "files-exports")
    k = kit(w, "Exports only", folder_of(w, b, "s1") / "Exports")
    was = now(w, k)
    code, out = files(w, b, "s1", "Smith")
    check("a kit that points only at their own exports in there does not stand in the way: those are not renamed",
          code == 0 and (folder_of(w, b, "s1") / "Smith_0001.JPG").is_file() and same(was, now(w, k)), out)


def cut_off(work):
    print("Cut off before the kit was told")
    w, b = world(work, "cut")
    k = kit(w, "Beach posts", folder_of(w, b, "s1"))
    was = now(w, k)
    for n, (what, env) in enumerate((("right after the files moved", {"STUDIO_RENAME_CUT_FOR_TESTS": "before-kits|" + str(w["base"] / "m1")}),
                                     ("part way through the moves", {"STUDIO_RENAME_CUT_FOR_TESTS": "after-first-move|" + str(w["base"] / "m2")}),
                                     ("as the kit's record was being saved", {"STUDIO_KIT_POINTS_STOP_FOR_TESTS": "follow"}))):
        code, out = rename(w, b, "s1", f"Cut {n}", **env)
        check(f"{what}: the run ended there, the log says the kits are waiting", code == 9 and last(b)["kits"] == {"waiting": True}, [code, out])
        check("... the folder moved and the kit does not know yet", now(w, k)["state"] == "gone")
        code, out = rename(w, b, "s2", f"Palms {n}")        # any later rename of this backup
        check("... the next rename of this backup tells it", code == 0 and same(was, now(w, k)), out)
        waiting = [e for e in jread(b["records"] / "rename-log.json")["renames"] if (e.get("kits") or {}).get("waiting")]
        check("... and no entry waits any more", not waiting, waiting)
    rename(w, b, "s1", "One", STUDIO_RENAME_CUT_FOR_TESTS="before-kits|" + str(w["base"] / "m3"))
    code, out = rename(w, b, "s1", "Two")
    check("cut off, then the same shoot renamed again: followed through both", code == 0 and same(was, now(w, k)), out)
    rename(w, b, "s1", "Half", STUDIO_RENAME_CUT_FOR_TESTS="after-first-move|" + str(w["base"] / "m5"))
    held = f.listing(w["drive"])                                                                                                     # N11  # v26 drive safety
    code, out = t.run("rename_shoot.py", b["records"], "--shoot", "s2", "--name", "Never", "--dry-run", env=w["env"])                # N11  # v26 drive safety
    check("a dry run comes by a cut-off rename: it says one is waiting and touches nothing, so the kit does not know yet",            # N11  # v26 drive safety
          code == 0 and "A rename that was cut off is waiting" in out and now(w, k)["state"] == "gone" and f.listing(w["drive"]) == held, out)   # N11  # v26 drive safety
    code, out = rename(w, b, "s2", "Palms still")                                                                                    # N11  # v26 drive safety
    check("... and the next real rename finishes it and tells the kit", code == 0 and same(was, now(w, k)), out)                      # N11  # v26 drive safety
    rename(w, b, "s1", "Three", STUDIO_RENAME_CUT_FOR_TESTS="after-first-move|" + str(w["base"] / "m4"))
    log = jread(b["records"] / "rename-log.json")
    log["renames"][-1].pop("kits")
    (b["records"] / "rename-log.json").write_text(json.dumps(log, indent=1), encoding="utf-8")
    code, out = rename(w, b, "s2", "Palms again")
    check("a cut-off rename whose log says nothing about kits (the kit was made since): looked for as it is finished", code == 0 and same(was, now(w, k)), out)


def unread(work):
    print("A post kit whose record can't be read")
    w, b = world(work, "unread")
    k = kit(w, "Beach posts", folder_of(w, b, "s1"))
    was, hid = now(w, k), k / ".kit"
    keep = {n: (hid / n).read_bytes() for n in ("kit-points.json", "kit-points.prev.json")}
    for n in keep:
        (hid / n).write_bytes(b"{ damaged")
    before = f.listing(w["drive"])
    code, out = files(w, b, "s1", "Smith")
    check("the files keep their names: it may use them, and the kit is named", code == 2 and "can't read the post kit \"Beach posts" in out and f.listing(w["drive"]) == before, out)
    code, out = rename(w, b, "s1", "Aurora")
    check("the folder is renamed, and the kit that could not be told is named, once", code == 0 and out.count("can't read the post kit \"Beach posts") == 1
          and "Find my photos" in out, out)
    check("... nothing of its record was guessed or written", all((hid / n).read_bytes() == b"{ damaged" for n in keep) and last(b)["kits"]["waiting"] is True, last(b).get("kits"))
    code, out = rename(w, b, "s1", "Boreal")        # and renamed once more while it still can't be told
    for n, x in keep.items():
        (hid / n).write_bytes(x)
    check("... readable again, it still has the old place", now(w, k)["state"] == "gone")
    code, out = t.run("join_shoots.py", b["records"], "--finish", env=w["env"])
    check("... and the next look at this backup's renames tells it, through both renames", code == 0 and same(was, now(w, k)) and last(b)["kits"]["waiting"] is False, out)


def away(work):
    print("The post kits' own drive is out")
    w, b = world(work, "away")
    k = kit(w, "Beach posts", folder_of(w, b, "s1"))
    was, before = now(w, k), f.listing(w["drive"])
    back = pull(w, w["papa"])
    code, out = files(w, b, "s1", "Smith")
    check("the files keep their names: that is never read as 'no post kits'", code == 2 and "isn't plugged in" in out and f.listing(w["drive"]) == before, out)
    code, out = rename(w, b, "s1", "Aurora")
    check("the folder is renamed, it says the kits could not be looked at, and the log keeps them waiting",
          code == 0 and "Your post kits are on a drive that isn't plugged in" in out and last(b)["kits"] == {"waiting": True}, out)
    check("... and no folder was made where that drive goes", not w["papa"].exists())
    back()
    check("... back in, the kit has the old place", now(w, k)["state"] == "gone")
    code, out = rename(w, b, "s2", "Garden")
    check("... and the next rename tells it", code == 0 and same(was, now(w, k)), out)
    shutil.rmtree(w["papa"] / "The Assistant")
    code, out = files(w, b, "s1", "Smith")
    check("an Assistant folder that is no more (its drive is in) stands in nobody's way", code == 0, out)


def joined(work):
    print("Two shoots joined into one folder")
    w, b = world(work, "joined")
    k = kit(w, "Both", *[p for s in ("s1", "s2") for p in sorted(folder_of(w, b, s).glob("*.JPG"))])
    was = now(w, k)
    check("before: the kit points into both shoots", was["count"] == [7, 0], was)
    code, out = join(w, b, "--all", "--name", "Mini sessions", "--dry-run")
    check("a dry run: nothing joined, the kit as it was", code == 0 and same(was, now(w, k)), out)
    code, out = join(w, b, "--all", "--name", "Mini sessions")
    check("joined: every photo found in the one folder, the same numbers, picks and bytes", code == 0 and same(was, now(w, k)), out)
    check("the log says so", last(b, "join-log.json", "joins").get("kits") == {"waiting": False, "followed": {k.name: 7}}, last(b, "join-log.json", "joins").get("kits"))
    rec = record(k)
    code, out = join(w, b, "--all")
    check("asked again: already joined, not a byte of the kit's record written", code == 0 and record(k) == rec, out)
    code, out = rename(w, b, "s1", "Minis")
    check("the joined folder renamed: followed", code == 0 and same(was, now(w, k)), out)
    for n, cut in enumerate(("moves:2", "before-name", "after-name", "before-kits")):
        w, b = world(work, f"joined-{n}")
        k = kit(w, "Both", *[p for s in ("s1", "s2") for p in sorted(folder_of(w, b, s).glob("*.JPG"))])
        was = now(w, k)
        code, out = join(w, b, "--all", "--name", "Mini sessions", STUDIO_JOIN_CUT_FOR_TESTS=cut)
        check(f"cut off at '{cut}': the kit is not told yet, and the log knows", code == 70 and now(w, k)["state"] != "ok" and last(b, "join-log.json", "joins")["kits"] == {"waiting": True}, [code, out])
        code, out = join(w, b, "--finish") if n % 2 else rename(w, b, "s1", "After the join")
        check("... the next run finishes the join and tells it", code == 0 and same(was, now(w, k)), [out, now(w, k)])
    w, b = world(work, "joined-gathering")
    join(w, b, "--all", "--name", "Mini sessions", STUDIO_JOIN_CUT_FOR_TESTS="moves:3")
    k = kit(w, "Meanwhile", *[p for p in w["drive"].iterdir() if p.name.endswith("(joining)")])
    was = now(w, k)
    code, out = join(w, b, "--finish")
    check("a kit made from the folder a cut-off join was gathering in: followed when it is finished", code == 0 and was["count"] == [3, 0] and same(was, now(w, k)), [out, was, now(w, k)])


def saved_again(work):
    print("A photo saved again since it was added")
    w, b = world(work, "again")
    k = kit(w, "Beach posts", folder_of(w, b, "s1") / "Exports")
    was = now(w, k)
    edit = folder_of(w, b, "s1") / "Exports" / "edit-1.jpg"
    edit.write_bytes(f.photo(77, f.datetime(2026, 6, 4, 9, 0, 0)))
    check("before: one photo is told as saved again", now(w, k)["items"]["1"][0] == "changed", now(w, k))
    code, out = rename(w, b, "s1", "Aurora")
    got = now(w, k)
    # ours (kit points): it follows too, still told as saved again, so Use the new versions takes it where it is now
    check("every file follows; the one saved again is never taken for the photo that was added: it is still told as saved again",
          code == 0 and got["items"]["1"] == ["changed", None] and got["items"]["2"] == was["items"]["2"]
          and "follows its 3 files" in out and "1 file in your post kits" not in out, [out, got])
    check("no number, name or pick moved", [got[x] for x in ("count", "sheet", "picks")] == [was[x] for x in ("count", "sheet", "picks")])
    new = folder_of(w, b, "s1") / "Exports" / "edit-1.jpg"
    acc = ask(w, f"import kit_points as kp\nfrom pathlib import Path\nprint(json.dumps(kp.accept_changed(Path({str(k)!r}))))")
    got = now(w, k)
    check("OURS: after the rename, Use the new versions takes it: the same number, reading the new version where it is now",
          acc.get("n") == 1 and got["items"]["1"] == ["here", sha(new)] and got["sheet"] == was["sheet"] and got["picks"] == was["picks"], [acc, got])
    real = Path.home() / "Movies" / "CapCut" / "User Data" / "Projects" / "com.lveditor.draft"   # only ever listed
    real_before = sorted(os.listdir(real)) if real.is_dir() else None
    c, o = t.run("reel_page.py", "make", k, "--no-song", env=w["env"])
    check("OURS: ...and the reel that picked it makes again", c == 0 and "Made:" in o, o[-300:])
    pretend = Path(w["env"]["HOME"]) / "Movies" / "CapCut" / "User Data" / "Projects" / "com.lveditor.draft"
    # ours (v22 ci): the project is in this world's pretend CapCut, and the real one on this computer is as it was
    check("... into the test's own pretend CapCut, never this computer's real one",
          any(p.is_dir() for p in pretend.iterdir()) and (sorted(os.listdir(real)) if real.is_dir() else None) == real_before,
          sorted(os.listdir(pretend)))
    # saved again, then the folder moved by hand: Find my photos points at it, still told as saved again
    w, b = world(work, "again-by-hand")
    ex = folder_of(w, b, "s1") / "Exports"
    k = kit(w, "Beach posts", ex)
    was = now(w, k)
    (ex / "edit-1.jpg").write_bytes(f.photo(78, f.datetime(2026, 6, 4, 9, 0, 0)))
    moved = ex.parent / "Final edits"
    os.rename(str(ex), str(moved))
    fnd = ask(w, f"import kit_points as kp\nfrom pathlib import Path\nprint(json.dumps(kp.find(Path({str(k)!r}), Path({str(moved)!r}))))")
    got = now(w, k)
    check("OURS: saved again, then moved by hand: Find my photos finds all three, says that one was saved again and how to use it",
          fnd.get("found") == 3 and fnd.get("not_found") == 0 and fnd.get("resaved") == 1 and "None of them" not in fnd.get("words", "")
          and "Use the new versions" in fnd.get("words", "") and got["items"]["1"] == ["changed", None] and got["items"]["2"][0] == "here", [fnd, got])
    acc = ask(w, f"import kit_points as kp\nfrom pathlib import Path\nprint(json.dumps(kp.accept_changed(Path({str(k)!r}))))")
    got = now(w, k)
    check("OURS: ...then Use the new versions: the same number reads the new version, nothing renumbered",
          acc.get("n") == 1 and got["items"]["1"] == ["here", sha(moved / "edit-1.jpg")] and got["sheet"] == was["sheet"] and got["picks"] == was["picks"], [acc, got])
    # ours (kit points): a follow whose file is still where it was never moves to another file of another size
    w, b = world(work, "again-still-there")
    ex = folder_of(w, b, "s1") / "Exports"
    k = kit(w, "Beach posts", ex)
    was = now(w, k)
    twin = ex.parent / "Exports copy"
    twin.mkdir()
    (twin / "edit-1.jpg").write_bytes(f.photo(81, f.datetime(2026, 6, 4, 9, 0, 0)))
    fol = ask(w, f"import kit_points as kp\nprint(json.dumps(kp.follow([({str(ex)!r}, {str(twin)!r})])))")
    check("OURS: told to follow while the photo is still where it was: it stays there, never pointed at another file",
          fol.get("n") == 0 and same(was, now(w, k)), [fol, now(w, k)])
    # two files of that name in the folder picked: none is guessed
    w, b = world(work, "again-two")
    ex = folder_of(w, b, "s1") / "Exports"
    k = kit(w, "Beach posts", ex)
    (ex / "edit-1.jpg").write_bytes(f.photo(79, f.datetime(2026, 6, 4, 9, 0, 0)))
    moved = ex.parent / "Final edits"
    os.rename(str(ex), str(moved))
    (moved / "older").mkdir()
    (moved / "older" / "edit-1.jpg").write_bytes(f.photo(80, f.datetime(2026, 6, 4, 9, 0, 0)))
    fnd = ask(w, f"import kit_points as kp\nfrom pathlib import Path\nprint(json.dumps(kp.find(Path({str(k)!r}), Path({str(moved)!r}))))")
    got = now(w, k)
    check("two files of its name in the folder picked: neither is guessed, it stays where it was",
          fnd.get("resaved") == 0 and fnd.get("not_found") == 1 and got["items"]["1"] == ["gone", None], [fnd, got])
    # a stranger in the old place: another shoot takes the old name, with files of the same names in it
    w, b = world(work, "stranger")
    old = folder_of(w, b, "s1")
    k = kit(w, "Beach posts", old / "Exports")
    was = now(w, k)
    rename(w, b, "s1", "Aurora", STUDIO_RENAME_CUT_FOR_TESTS="before-kits|" + str(w["base"] / "m"))
    (old / "Exports").mkdir(parents=True)
    (old / "Exports" / "edit-1.jpg").write_bytes(b"another photo altogether")
    code, out = rename(w, b, "s2", "Garden")
    check("another file sits at the old place by then: the kit still goes to its own photo", code == 0 and same(was, now(w, k)), [out, now(w, k)])


def settled(work):
    print("A kit made while a backup was still in its day folder")
    w, b = world(work, "settled")
    if not b:
        return
    in_the_way = folder_of(w, b, "s1").name         # the second backup's shoot wants a name that is taken: it stays in its day folder
    card = w["base"] / "CARD2"
    t.make_card(card, groups=(3,))
    night = ["night.py", "--source", card, "--name", "second card", "--date", r.DAY1, "--no-peeks"]
    t.run(*night, env=w["env"])
    day = w["drive"] / f"{r.DAY1} second card"
    g = jread(day / "_studio" / "groups.json")["groups"]
    (day / "_studio" / "shoots.json").write_text(json.dumps({"decided_by": "test", "shoots": [
        {"id": "s1", "suggested": "Beach", "groups": [x["id"] for x in g], "photos": 3, "recap": "Test frames.", "why": "test"}]}), encoding="utf-8")
    t.run(*night, env=w["env"])
    inside_day = next((p for p in day.iterdir() if p.is_dir() and p.name == in_the_way), None) if day.is_dir() else None
    check("the pretend backup is held in its day folder", inside_day is not None, sorted(x.name for x in w["drive"].iterdir()))
    if inside_day is None:
        return
    k = kit(w, "Early posts", inside_day)
    was = now(w, k)
    (w["drive"] / in_the_way).rename(w["base"] / "out of the way")
    code, out = t.run("settle.py", day, env=w["env"])
    check("the shoots settle, and the kit follows its photos out of the day folder: the same numbers, names and bytes",
          code == 0 and not day.exists() and was["count"] == [3, 0] and same(was, now(w, k)), [out, was, now(w, k)])


def older(work):
    print("Where nothing points: as it always was")
    w, b = world(work, "older")
    copied, inside = w["content"] / "Copied_06-04-26", w["content"] / "Folder_06-04-26"
    for d in (copied, inside):
        (d / ".kit").mkdir(parents=True)
    (copied / "Photos").mkdir()
    (copied / "Photos" / "a.jpg").write_bytes(b"a copy")
    (copied / ".kit" / "kit.json").write_text(json.dumps({"name": "Copied", "folder": copied.name, "source": "box"}), encoding="utf-8")
    (inside / ".kit" / "kit.json").write_text(json.dumps({"name": "Folder", "folder": inside.name, "source": "backup", "night": str(b["records"]),
                                                          "shoot_id": "s1", "photos_dir": str(folder_of(w, b, "s1"))}), encoding="utf-8")
    before = tree(copied)
    code, out = files(w, b, "s1", "Smith")
    check("a kit that reads the shoot's folder still keeps the files' names, as before", code == 2 and HAS_KIT in out, out)
    code, out = rename(w, b, "s1", "Aurora")
    rec = jread(inside / ".kit" / "kit.json")
    check("... and is told the folder's new name, as before", code == 0 and rec["photos_dir"] == str(folder_of(w, b, "s1")), [out, rec])
    check("the copied kit is byte for byte what it was", tree(copied) == before)
    check("the log holds nothing new when no kit points", "kits" not in last(b) and "point" not in out, last(b).keys())
    w, b = world(work, "older-join")
    code, out = join(w, b, "--all", "--name", "Minis")
    check("a join's log neither", code == 0 and "kits" not in last(b, "join-log.json", "joins"), out)


def main():
    work = Path(tempfile.mkdtemp(prefix="kit-points-rename-")).resolve()
    parts = {"follows": follows, "files": files_, "cut_off": cut_off, "unread": unread, "away": away, "joined": joined, "saved_again": saved_again, "settled": settled, "older": older}
    only = sys.argv[sys.argv.index("--only") + 1].split(",") if "--only" in sys.argv else list(parts)
    try:
        for name in only:
            parts[name](work)
    finally:
        if f.FAILED:
            print(f"(scratch folder, kept to look at: {work})")
        else:
            shutil.rmtree(work, ignore_errors=True)
        shutil.rmtree(os.environ["STUDIO_HOME"], ignore_errors=True)
    if f.FAILED:
        print(f"\n{len(f.FAILED)} of {f.N[0]} FAILED:")
        for x in f.FAILED:
            print("  - " + x)
        return 1
    print(f"\nALL OK: {f.N[0]} of {f.N[0]} checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
