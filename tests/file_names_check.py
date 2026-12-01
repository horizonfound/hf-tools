#!/usr/bin/env python3
"""Photos keep the camera's own names when they are backed up, and the report's File names Rename (Nicole, v35
section 7, items 7 and 8: "we shouldn't be renaming the photo names... it should back up just the regular file
names"; "Renaming files happens only when they choose it in the report").

It is about files on a drive, so every promise has a check here:

  defaults     the Studio File: new backups keep camera names; one still on the old default switches once and is
               marked; one the photographer set to shoot names in the chat keeps it
  camera       a whole pretend backup: photos in shoot folders under the camera's names, byte for byte the card's
  same_name    two photos of one shoot with the same camera name (two cameras): never one on top of the other;
               the later one gets -2, its sidecar goes with it, the log says so, and a second run changes nothing
  folder       renaming a shoot's FOLDER renames the folder and not one file (also for a Studio File on shoot names)
  files        the report's File names Rename, one shoot: Name_0001 in shooting order, sidecars travelling, the
               camera's name kept in the records, the folder and the shoot's name untouched, safe twice, a name
               that is taken refused before anything moves, no verified record refused, a culled photo left out
  cut_off      a files rename cut off after its first move is finished by the next run, and never names the shoot
  running      refused while that backup is still being made
  second       the second copy on another drive takes the same file names
  join         joining two shoots keeps the names the photos have, and two with one name never land on each other
  sort_cut     a SORT cut off under one photo naming is finished the same way after the Studio File has changed
  stranger     a files rename never lands a photo beside a stranger's file with the new name (a leftover sidecar)
  chosen_join  on shoot names, a join keeps a name they gave their files on the report
  plan         the numbering rule by itself (a RAW and its JPEG share a number; numbers already given are kept)

Everything is pretend: a scratch STUDIO_HOME, pretend drives and cards (temp folders), whole pretend backups made
by night.py itself. No page server, no browser, no window.

    python3 tests/file_names_check.py [--only defaults,camera,same_name,folder,files,cut_off,running,second,join,sort_cut,stranger,chosen_join,plan]
"""
import json
import os
import shutil
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
# Nothing here may ever look at the real ~/.studio: even the modules this test imports itself get a scratch home.
os.environ["STUDIO_HOME"] = tempfile.mkdtemp(prefix="scratch-studio-home-")
os.environ["STUDIO_NO_WINDOWS_FOR_TESTS"] = "1"
import report_options_check as r  # noqa: E402  (its pretend world and whole pretend backups)
t = r.t

FAILED = []
N = [0]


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


def listing(folder):
    """Every file and folder under a drive by its exact name, the Assistant's hidden records left out."""
    folder = Path(folder)
    return sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*") if ".studio" not in p.relative_to(folder).parts
                  and "_studio" not in p.relative_to(folder).parts and not p.name.startswith(".studio"))


def world(work, name, groups=(4, 3), shoots=("Beach", "Palms"), chosen=None, card=None):
    """A pretend world with one drive and (unless card= makes its own) one whole pretend backup. chosen: the
    photo naming the photographer asked for in the chat ("shoot"); None leaves today's default."""
    w = r.new_world(work, name)
    w["drive"] = r.new_drive(w, "Big Kahuna", 2000)
    args = ["studio_file.py", "set", "--drive", w["drive"], "--offered", "1"] + (["--file-names", chosen] if chosen else [])
    t.run(*args, env=w["env"])
    if card:
        return w, card(w)
    return w, r.a_backup(w, "CARD", "first card", r.DAY1, groups, list(shoots), w["drive"])


def photo(n, when, shade=0):
    base = (40 + n * 9 + shade, 120 + shade, 200 - n * 7)

    def color(bx, by):
        return (20, 20, 20) if by < 16 and bx % 8 < 1 + n % 3 else base
    return t.jpeg_bytes(600, 400, color, t.exif_blob(when))


def two_camera_card(card, per=3):
    """A card two cameras wrote: 100CANON and 101CANON each hold IMG_0001.JPG ... (different pictures, the same
    names), shot in turn within one shoot; the second camera's first photo has a sidecar the card carries."""
    a, b = card / "DCIM" / "100CANON", card / "DCIM" / "101CANON"
    a.mkdir(parents=True)
    b.mkdir(parents=True)
    when = datetime(2026, 6, 4, 9, 0, 0)
    for i in range(per):
        (a / f"IMG_{i + 1:04d}.JPG").write_bytes(photo(i, when))
        when += timedelta(seconds=30)
        (b / f"IMG_{i + 1:04d}.JPG").write_bytes(photo(i, when, shade=40))
        when += timedelta(seconds=30)
    (b / "IMG_0001.xmp").write_bytes(b"<x:xmpmeta>the second camera's own sidecar</x:xmpmeta>")
    return card


def backup_of(w, card, name, shoots, sort_twice=False):
    """night.py on a card that is already made: to the look, the shoots named, on to the settle. sort_twice: the
    sorter is run by hand first, twice, so what it says and what a second run does can be looked at."""
    before = t.card_snapshot(card)
    night = ["night.py", "--source", card, "--name", name, "--date", r.DAY1, "--no-peeks"]
    code, out = t.run(*night, env=w["env"])
    session = f"{r.DAY1} {name}"
    st = Path(w["drive"]) / session / "_studio"
    if code != 4:
        check(f"the pretend backup '{name}' reaches the look (exit 4)", False, out)
        return None
    groups_ = jread(st / "groups.json")["groups"]
    rows = [{"id": f"s{i}", "suggested": shoots[i - 1], "groups": [g["id"]], "photos": g.get("count", 0),
             "recap": "Test frames.", "why": "test"} for i, g in enumerate(groups_, 1)]
    (st / "shoots.json").write_text(json.dumps({"decided_by": "test", "shoots": rows}), encoding="utf-8")
    extra = {}
    if sort_twice:
        extra["sort"] = t.run("sort.py", st.parent, env=w["env"])
        extra["listing"] = listing(st.parent)
        extra["log"] = jread(st / "sort-log.json", {})
        extra["sort_again"] = t.run("sort.py", st.parent, env=w["env"])
        extra["listing_again"] = listing(st.parent)
    code, out = t.run(*night, env=w["env"])
    records = Path(w["drive"]) / ".studio" / session
    ok = code == 0 and (records / "settled.json").is_file()
    check(f"the pretend backup '{name}' finishes and settles (exit 0)", ok, out)
    return dict({"records": records, "card": card, "before": before, "session": session, "out": out}, **extra) if ok else None


def records_right(w, b, what):
    """The records and the drive agree: every photo the index names is under exactly that name and is byte for
    byte the card's; the groups name the same files; the card is as it was."""
    st = b["records"]
    index = jread(st / "index.json", {})
    bad, n = t.photos_match(w["drive"], index, b["card"])
    check(f"{what}: every photo is byte for byte the card's, under exactly the name the records give ({n})", not bad and n > 0, bad[:5])
    in_index = {p["file"] for p in index.get("photos", [])}
    in_groups = {f for g in jread(st / "groups.json", {}).get("groups", []) for f in g["files"]}
    check(f"{what}: the groups name the same files as the index", in_groups <= in_index, sorted(in_groups - in_index)[:5])
    check(f"{what}: the card is exactly as it was", t.card_snapshot(b["card"]) == b["before"])
    return index


def files_rename(w, b, shoot, name, **env):
    return t.run("rename_shoot.py", b["records"], "--shoot", shoot, "--files", name, env=dict(w["env"], **env))


# ---------------------------------------------------------------- the cases

def defaults(work):
    print("The Studio File: camera names for new backups, switched once, a choice of theirs kept")
    sys.path.insert(0, str(t.SCRIPTS))
    w = r.new_world(work, "defaults")
    drive = r.new_drive(w, "Big Kahuna", 2000)
    sf = w["home"] / "studio.json"

    def naming():
        return (jread(sf, {}) or {}).get("naming") or {}

    code, out = t.run("studio_file.py", "set", "--drive", drive, "--offered", "1", env=w["env"])
    check("a Studio File written today with nothing said about photos: nothing is written that says shoot names",
          code == 0 and naming().get("file_names") in (None, "original"), naming())
    code, out = t.run("studio_file.py", "defaults", "--drive", drive, env=dict(w["env"], STUDIO_HOME=str(r.new_world(work, "defaults-fresh")["home"])))
    fresh = jread(work / "defaults-fresh" / "home" / "studio.json", {}) or {}
    check("a first backup's own setup writes: photos keep the camera's names", (fresh.get("naming") or {}).get("file_names") == "original", fresh.get("naming"))
    code, out = t.run("studio_file.py", "glance", env=w["env"])
    check("the settings glance says so in plain words", code == 0 and "Photos keep the camera's own names" in out, out)

    # an older Studio File: "shoot" written by the setup itself, nobody asked
    old = {"drives": {"session": str(drive)}, "naming": {"folder_pattern": "{shoot}_{date}", "date_format": "%m-%d-%y", "since": 9, "file_names": "shoot"}}
    sf.write_text(json.dumps(old), encoding="utf-8")
    code, out = t.run("studio_file.py", "glance", env=w["env"])
    n1 = naming()
    check("one still on the old default switches to camera names when it is next read, and is marked",
          n1.get("file_names") == "original" and n1.get("files_since") and "Photos keep the camera's own names" in out, n1)
    notes = [x.get("note", "") for x in (jread(sf, {}) or {}).get("notes", [])]
    check("a note in the Studio File says what changed, and that photos already on the drive keep their names",
          any("keep the camera's own names" in x and "already on your drive keep the names they have" in x for x in notes), notes)
    before = sf.read_bytes()
    t.run("studio_file.py", "glance", env=w["env"])
    check("read again: nothing changes (switched once, never twice)", sf.read_bytes() == before)

    # the photographer says shoot names in the chat: kept, through every later read
    code, out = t.run("studio_file.py", "set", "--file-names", "shoot", env=w["env"])
    n2 = naming()
    check("`set --file-names shoot` (said in the chat) is kept, and marked as their own choice",
          code == 0 and n2.get("file_names") == "shoot" and n2.get("file_names_chosen") is True, n2)
    t.run("studio_file.py", "glance", env=w["env"])
    code, out = t.run("studio_file.py", "glance", env=w["env"])
    check("and stays through later reads", naming().get("file_names") == "shoot" and "named after the shoot" in out, out)
    # a file that says "shoot", already marked by this version, with no choice mark (a restore of an odd file): left alone
    odd = {"drives": {"session": str(drive)}, "naming": {"folder_pattern": "{shoot}_{date}", "date_format": "%m-%d-%y", "since": 9, "file_names": "shoot", "files_since": 12}}
    sf.write_text(json.dumps(odd), encoding="utf-8")
    t.run("studio_file.py", "glance", env=w["env"])
    check("a file this version has already marked is never switched again", naming().get("file_names") == "shoot")
    # the mark of their own choice is what protects it, even on a file that has not been through this version's switch
    mine = {"drives": {"session": str(drive)}, "naming": {"folder_pattern": "{shoot}_{date}", "date_format": "%m-%d-%y", "since": 9, "file_names": "shoot", "file_names_chosen": True}}
    sf.write_text(json.dumps(mine), encoding="utf-8")
    t.run("studio_file.py", "glance", env=w["env"])
    check("a choice marked as theirs is never switched, whatever else the file says", naming().get("file_names") == "shoot" and naming().get("files_since"), naming())
    import studio_file
    check("one place knows the default (studio_file.camera_names), and it is the camera's own names",
          studio_file.FILE_NAMES_DEFAULT == "original" and studio_file.camera_names({}) is True
          and studio_file.camera_names({"file_names": "shoot"}) is False)
    scripts = "\n".join(p.read_text(encoding="utf-8") for p in t.SCRIPTS.glob("*.py"))
    check("no script spells the old default out for itself", 'get("file_names", "shoot")' not in scripts and "get('file_names', 'shoot')" not in scripts
          and 'setdefault("file_names", "shoot")' not in scripts)


def camera(work):
    print("A whole backup: photos keep the camera's names")
    w, b = world(work, "camera")
    if not b:
        return
    got = listing(w["drive"])
    want = (["Beach_06-04-26"] + [f"Beach_06-04-26/IMG_{4471 + n}.JPG" for n in range(4)]
            + ["Palms_06-04-26"] + [f"Palms_06-04-26/IMG_{4475 + n}.JPG" for n in range(3)])
    check("each shoot is in its folder, every photo under the name the camera gave it", got == want, got)
    index = records_right(w, b, "after the backup")
    check("each photo's place on the card is still in the records", all(p.get("original", "").startswith("DCIM/100CANON/IMG_") for p in index["photos"]),
          [p.get("original") for p in index["photos"]][:3])


def same_name(work):
    print("Two photos of one shoot with the same camera name")
    w, b = world(work, "twins", card=lambda w: backup_of(w, two_camera_card(w["base"] / "CARD"), "two cameras", ["Wedding"], sort_twice=True))
    if not b:
        return
    st = b["records"]
    got = [x for x in listing(w["drive"]) if x.startswith("Wedding_06-04-26/")]
    want = sorted([f"Wedding_06-04-26/IMG_{i:04d}.JPG" for i in (1, 2, 3)] + [f"Wedding_06-04-26/IMG_{i:04d}-2.JPG" for i in (1, 2, 3)]
                  + ["Wedding_06-04-26/IMG_0001-2.xmp"])
    check("all six photos are there: the later one of each pair has -2 before its ending, and nothing was written over", got == want, got)
    index = records_right(w, b, "after the backup")
    by_orig = {p["original"]: p["file"] for p in index["photos"]}
    check("the first camera's photos keep their names; the second camera's are the ones with -2",
          all(by_orig.get(f"DCIM/100CANON/IMG_{i:04d}.JPG") == f"Wedding_06-04-26/IMG_{i:04d}.JPG"
              and by_orig.get(f"DCIM/101CANON/IMG_{i:04d}.JPG") == f"Wedding_06-04-26/IMG_{i:04d}-2.JPG" for i in (1, 2, 3)), by_orig)
    xmp = w["drive"] / "Wedding_06-04-26" / "IMG_0001-2.xmp"
    check("the second camera's sidecar went with its own photo (the same -2), unchanged",
          xmp.is_file() and xmp.read_bytes() == (b["card"] / "DCIM" / "101CANON" / "IMG_0001.xmp").read_bytes())
    log = b["log"]      # as the sorter left it (a later run of the sorter starts a log of its own)
    marked = sorted(m["to"] for m in log.get("moves", []) if m.get("same_name"))
    check("the log marks each one that took another name, and the sorter said so in plain words",
          marked == sorted(x for x in want if "-2." in x) and b["sort"][0] == 0 and "3 photos had the same camera name as another photo" in b["sort"][1]
          and "nothing was written over" in b["sort"][1], str(marked) + b["sort"][1][-900:])
    check("the log finished with every one of its 7 moves checked and no problems",
          len(log.get("moves", [])) == 7 and log.get("finished") and not log.get("problems") and log.get("verified") == len(log.get("moves", [])), {k: log.get(k) for k in ("finished", "problems", "verified")})
    code, out = b["sort_again"]
    check("the sorter run a second time moves nothing and plans nothing", code == 0 and b["listing_again"] == b["listing"] and "0 files moved" in out
          and "already sorted on an earlier run, left alone: 7 files" not in out and "e.g." not in out, out)
    # the rule itself: a different photo never gets a stem that is taken, whatever the capitals; a pair shares one
    sys.path.insert(0, str(t.SCRIPTS))
    import sort
    s = sort.Stems()
    check("the rule: the same owner keeps its stem (a RAW and its JPEG), another owner gets -2, the next -3, capitals ignored",
          s.take("F", "IMG_1", "100/IMG_1") == ("IMG_1", False) and s.take("F", "IMG_1", "100/IMG_1") == ("IMG_1", False)
          and s.take("F", "img_1", "101/img_1") == ("img_1-2", True) and s.take("F", "IMG_1", "102/IMG_1") == ("IMG_1-3", True)
          and s.take("G", "IMG_1", "102/IMG_1") == ("IMG_1", False))


def folder(work):
    print("Renaming a shoot's folder renames the folder, not its files")
    for kind, chosen in (("camera names", None), ("shoot names, asked for in the chat", "shoot")):
        w, b = world(work, "folder-" + (chosen or "camera"), chosen=chosen)
        if not b:
            continue
        files_before = sorted(Path(x).name for x in listing(w["drive"]) if x.startswith("Beach_06-04-26/"))
        if chosen:
            check(f"({kind}: the backup named its photos for the shoot, as that photographer asked)",
                  files_before == [f"Beach_{n + 1:04d}_IMG_{4471 + n}.JPG" for n in range(4)], files_before)
        code, out = t.run("rename_shoot.py", b["records"], "--shoot", "s1", "--name", "Aurora", env=w["env"])
        files_after = sorted(Path(x).name for x in listing(w["drive"]) if x.startswith("Aurora_06-04-26/"))
        check(f"{kind}: the folder takes the new name", code == 0 and "Aurora_06-04-26" in os.listdir(w["drive"]) and "Beach_06-04-26" not in os.listdir(w["drive"]), out)
        check(f"{kind}: every file in it keeps the name it had", files_after == files_before, files_after)
        records_right(w, b, f"{kind}, after the folder rename")
        sh = {s["id"]: s for s in jread(b["records"] / "shoots.json")["shoots"]}
        check(f"{kind}: the records name the shoot and its folder anew", sh["s1"]["name"] == "Aurora" and sh["s1"]["folder"] == "Aurora_06-04-26", sh["s1"])
    sys.path.insert(0, str(t.SCRIPTS))
    import rename_shoot
    check("the one switch is off: FOLDER_RENAMES_FILES", rename_shoot.FOLDER_RENAMES_FILES is False)


def files(work):
    print("File names Rename: one shoot's files take a name and a number")
    w, b = world(work, "files", groups=(5, 3))
    if not b:
        return
    st = b["records"]
    beach = w["drive"] / "Beach_06-04-26"
    # a sidecar their editing program wrote since the backup, beside the third photo
    theirs = beach / "IMG_4473.xmp"
    theirs.write_bytes(b"<x:xmpmeta>their own edit</x:xmpmeta>")
    manifest_before = (st / "manifest.json").read_bytes()
    names_before = (st / "names.json").read_bytes() if (st / "names.json").exists() else None
    shoots_before = jread(st / "shoots.json")
    palms_before = [x for x in listing(w["drive"]) if x.startswith("Palms")]
    everything = listing(w["drive"])

    code, out = files_rename(w, b, "s1", "   ")
    check("no name: refused in plain words, exit 2, nothing changed", code == 2 and "Type a name for your files first" in out and listing(w["drive"]) == everything, out)
    code, out = files_rename(w, b, "s1", "The Smiths", "--dry-run") if False else t.run("rename_shoot.py", b["records"], "--shoot", "s1", "--files", "The Smiths", "--dry-run", env=w["env"])
    check("a dry run shows the plan and touches nothing", code == 0 and "Dry run. Nothing renamed." in out and listing(w["drive"]) == everything
          and not (st / "rename-log.json").exists(), out)

    # a name that is taken: a file of their own already called what a photo would be called
    stray = beach / "The-Smiths_0002.JPG"
    stray.write_bytes(b"their own export")
    code, out = files_rename(w, b, "s1", "The Smiths")
    check("a name another file in the folder already has: refused before anything moves, in plain words with no path",
          code != 0 and "is already called The-Smiths_0002.JPG" in out and "Pick a different name" in out and str(w["base"]) not in out.split("STOP:")[-1]
          and sorted(listing(w["drive"])) == sorted(everything + ["Beach_06-04-26/The-Smiths_0002.JPG"]) and stray.read_bytes() == b"their own export", out)
    check("and nothing is on record for it (the plan stopped before the log)", not (st / "rename-log.json").exists())
    stray.unlink()      # (the test's own stray file)

    code, out = files_rename(w, b, "s1", "The Smiths")
    got = sorted(Path(x).name for x in listing(w["drive"]) if x.startswith("Beach_06-04-26/"))
    want = sorted([f"The-Smiths_{n:04d}.JPG" for n in range(1, 6)] + ["The-Smiths_0003.xmp"])
    check("the files are Name_0001 ... in shooting order, with the name as a file can carry it", code == 0 and got == want, out + str(got))
    check("it says how many photos took the name (sidecars travel and are not counted)", "RENAMED 5" in out and "All done." in out, out)
    index = records_right(w, b, "after the files rename")
    by_orig = {p["original"]: p["file"] for p in index["photos"]}
    check("in shooting order: the first photo taken is 0001, and each photo's own place on the card is still in the records",
          all(by_orig.get(f"DCIM/100CANON/IMG_{4471 + n}.JPG") == f"Beach_06-04-26/The-Smiths_{n + 1:04d}.JPG" for n in range(5)), by_orig)
    moved = beach / "The-Smiths_0003.xmp"
    check("their own sidecar travelled with its photo under the same new name, unchanged",
          moved.is_file() and moved.read_bytes() == b"<x:xmpmeta>their own edit</x:xmpmeta>" and not theirs.exists())
    check("the folder kept its name, and the other shoot was not touched",
          "Beach_06-04-26" in os.listdir(w["drive"]) and [x for x in listing(w["drive"]) if x.startswith("Palms")] == palms_before)
    after = jread(st / "shoots.json")
    check("the shoot's name and folder in the records are exactly as they were",
          [(s["id"], s.get("name"), s.get("folder")) for s in after["shoots"]] == [(s["id"], s.get("name"), s.get("folder")) for s in shoots_before["shoots"]], after)
    check("names.json is as it was (a files rename never names a shoot)",
          ((st / "names.json").read_bytes() if (st / "names.json").exists() else None) == names_before)
    check("the backup's own manifest was not rewritten", (st / "manifest.json").read_bytes() == manifest_before)
    log = jread(st / "rename-log.json", {})
    entry = (log.get("renames") or [{}])[-1]
    check("the log, written first, holds every move from the camera's name to the new one, each proved, the entry marked files only",
          entry.get("files_only") is True and entry.get("file_base") == "The-Smiths" and entry.get("finished") and not entry.get("problems")
          and len(entry.get("moves", [])) == 6 and entry.get("verified") == 6
          and {"from": "Beach_06-04-26/IMG_4471.JPG", "to": "Beach_06-04-26/The-Smiths_0001.JPG"}.items() <= entry["moves"][0].items()
          and all(m.get("moved") and m.get("ident") and m.get("sha256") for m in entry["moves"]), entry)

    # safe twice
    snap = listing(w["drive"])
    code, out = files_rename(w, b, "s1", "The Smiths")
    check("asked again with the same name: nothing to do, nothing moved, nothing more in the log",
          code == 0 and "Nothing to do" in out and listing(w["drive"]) == snap and len(jread(st / "rename-log.json")["renames"]) == 1, out)
    # a photo culled since, then the same name asked again: the numbers already given stay
    (beach / "The-Smiths_0002.JPG").rename(w["base"] / "culled.JPG")       # (their own doing: moved out of the folder)
    code, out = files_rename(w, b, "s1", "The Smiths")
    check("after a photo was deleted from the folder, the same name again moves nothing: numbers already given are kept",
          code == 0 and "Nothing to do" in out and sorted(Path(x).name for x in listing(w["drive"]) if x.startswith("Beach_06-04-26/"))
          == sorted(n for n in want if n != "The-Smiths_0002.JPG"), out)
    # another name: the culled photo is left out and said, the rest are renamed
    code, out = files_rename(w, b, "s1", "Smith fam")
    got = sorted(Path(x).name for x in listing(w["drive"]) if x.startswith("Beach_06-04-26/"))
    check("a new name with one photo gone from the folder: it is left out and said, the rest are renamed and numbered on in shooting order",
          code == 0 and "no longer in its folder" in out and got == ["Smith-fam_0001.JPG", "Smith-fam_0002.JPG", "Smith-fam_0002.xmp", "Smith-fam_0003.JPG", "Smith-fam_0004.JPG"]
          and "RENAMED 4" in out, out + str(got))
    # no verified record for a photo: refused, nothing renamed
    snap = listing(w["drive"])
    man = jread(st / "manifest.json")
    whole = (st / "manifest.json").read_bytes()
    man["files"]["DCIM/100CANON/IMG_4471.JPG"].pop("sha256", None)
    (st / "manifest.json").write_text(json.dumps(man), encoding="utf-8")
    code, out = files_rename(w, b, "s1", "Other")
    check("a photo with no checked record behind it: refused, nothing renamed (a move that could not be proved is never made)",
          code != 0 and "no verified record" in out and listing(w["drive"]) == snap, out)
    (st / "manifest.json").write_bytes(whole)
    # a shoot the backup does not have
    code, out = files_rename(w, b, "s9", "Other")
    check("a shoot the backup does not have: refused", code != 0 and "no shoot s9" in out and listing(w["drive"]) == snap, out)
    # then the folder is renamed: the files keep the names they were given
    code, out = t.run("rename_shoot.py", b["records"], "--shoot", "s1", "--name", "Smith family", env=w["env"])
    got = sorted(Path(x).name for x in listing(w["drive"]) if x.startswith("Smith family_06-04-26/"))
    check("a folder rename afterwards keeps the file names they chose", code == 0 and got == ["Smith-fam_0001.JPG", "Smith-fam_0002.JPG", "Smith-fam_0002.xmp", "Smith-fam_0003.JPG", "Smith-fam_0004.JPG"], out + str(got))
    # a photo is still found by the name the camera gave it, from the records, whatever its file is called now
    sys.path.insert(0, str(t.SCRIPTS))
    import first_look
    import rename_shoot
    now = "Smith family_06-04-26/Smith-fam_0001.JPG"
    check("the records can say where a photo that was once Beach_06-04-26/IMG_4471.JPG is now (every rename and join is in the logs)",
          rename_shoot.now_named(st, "Beach_06-04-26/IMG_4471.JPG") == now and rename_shoot.now_named(st, "Nowhere/x.JPG") == "Nowhere/x.JPG",
          rename_shoot.now_named(st, "Beach_06-04-26/IMG_4471.JPG"))
    check("the report's pictures, which are named for the camera's name, still find their photo after the files were renamed",
          first_look.came_as(st, now, "IMG_4471") is True and first_look.came_as(st, now, "IMG_4473") is False)
    code, out = t.run("report_page.py", st, env=w["env"])
    page = (st / "report.html").read_text(encoding="utf-8")
    check("the report, rebuilt: File names shows the first photo's name as it is now, and the shoot still has its pictures",
          code == 0 and "<code>Smith-fam_0001.JPG</code>" in page and page.count("data-g='s1'") >= 1, page[page.find("class='files'"):][:400])


def cut_off(work):
    print("A files rename cut off part way is finished by the next run")
    w, b = world(work, "cut", groups=(4, 3))
    if not b:
        return
    st = b["records"]
    marker = w["base"] / "cut-once"
    code, out = files_rename(w, b, "s1", "Smith", STUDIO_RENAME_CUT_FOR_TESTS=f"after-first-move|{marker}")
    got = sorted(Path(x).name for x in listing(w["drive"]) if x.startswith("Beach_06-04-26/"))
    check("the run was cut off after its first move: one file has its new name, three still have the camera's",
          code == 9 and got == ["IMG_4472.JPG", "IMG_4473.JPG", "IMG_4474.JPG", "Smith_0001.JPG"], str(code) + str(got))
    entry = jread(st / "rename-log.json")["renames"][-1]
    check("the log, written before the first move, holds all four moves and no finish", len(entry["moves"]) == 4 and not entry.get("finished"), entry)
    # the next run of anything that renames finishes it first: here a rename of the OTHER shoot's folder
    code, out = t.run("rename_shoot.py", b["records"], "--shoot", "s2", "--name", "Garden", env=w["env"])
    got = sorted(Path(x).name for x in listing(w["drive"]) if x.startswith("Beach_06-04-26/"))
    check("the next run finishes it from the log: all four files have their new names",
          code == 0 and "Finishing a rename that was cut off" in out and got == [f"Smith_{n:04d}.JPG" for n in range(1, 5)], out + str(got))
    records_right(w, b, "after the finish")
    sh = {s["id"]: s for s in jread(st / "shoots.json")["shoots"]}
    names = jread(st / "names.json", {}) or {}
    check("finishing a files rename never renames the shoot or its folder (only the other shoot, which was asked for, changed)",
          sh["s1"].get("name") == "Beach" and sh["s1"]["folder"] == "Beach_06-04-26" and "s1" not in names
          and sh["s2"].get("name") == "Garden" and sh["s2"]["folder"] == "Garden_06-04-26", str(sh) + str(names))
    entry = jread(st / "rename-log.json")["renames"][0]
    check("the log entry is finished, every file verified, no problems", entry.get("finished") and not entry.get("problems") and entry.get("verified") == 4, entry)


def running(work):
    print("Refused while that backup is still being made")
    w, b = world(work, "running", groups=(3,), shoots=("Beach",))
    if not b:
        return
    stub = w["base"] / "stub"
    stub.mkdir()
    (stub / "sitecustomize.py").write_text(
        "import sys, os\n"
        "sys.path.insert(0, os.environ['SCRIPTS_FOR_STUB'])\n"
        "try:\n"
        "    import backup_lock\n"
        "    backup_lock.working_on = lambda studio: True\n"
        "except Exception:\n"
        "    pass\n", encoding="utf-8")
    snap = listing(w["drive"])
    code, out = files_rename(w, b, "s1", "Smith", PYTHONPATH=str(stub), SCRIPTS_FOR_STUB=str(t.SCRIPTS))
    check("with the backup still at work on these folders: exit 2, plain words, not one file renamed, nothing in the log",
          code == 2 and "STOP:" in out and listing(w["drive"]) == snap and not (b["records"] / "rename-log.json").exists(), out)
    code, out = files_rename(w, b, "s1", "Smith")
    check("once it is done, the same rename goes through", code == 0 and "RENAMED 3" in out, out)


def second(work):
    print("The second copy on another drive takes the same file names")
    w, b = world(work, "second", groups=(4,), shoots=("Beach",))
    if not b:
        return
    two = r.new_drive(w, "Second Drive", 2000)
    code, out = t.run("second_copy.py", b["records"], "--to", two, env=w["env"])
    before = [x for x in listing(two) if x.startswith("Beach_06-04-26/")]
    check("(a second copy is made, laid out like the photo drive, under the camera's names)",
          code == 0 and before == [f"Beach_06-04-26/IMG_{4471 + n}.JPG" for n in range(4)], out[-600:] + str(listing(two)))
    code, out = files_rename(w, b, "s1", "Smith")
    after = [x for x in listing(two) if x.startswith("Beach_06-04-26/")]
    check("after the files rename the second drive has the same names, and says so",
          code == 0 and after == [f"Beach_06-04-26/Smith_{n:04d}.JPG" for n in range(1, 5)], out + str(listing(two)))
    same = all(t.sha(two / f"Beach_06-04-26/Smith_{n:04d}.JPG") == t.sha(w["drive"] / f"Beach_06-04-26/Smith_{n:04d}.JPG") for n in range(1, 5))
    check("each file there is byte for byte the one on the photo drive under the same name", same)


def join(work):
    print("Joining two shoots keeps the names the photos have")

    def card(w):
        # two shoots 40 minutes apart, the second from another camera folder with the SAME names as the first
        c = w["base"] / "CARD"
        a, b2 = c / "DCIM" / "100CANON", c / "DCIM" / "101CANON"
        a.mkdir(parents=True)
        b2.mkdir(parents=True)
        when = datetime(2026, 6, 4, 9, 0, 0)
        for i in range(3):
            (a / f"IMG_{i + 1:04d}.JPG").write_bytes(photo(i, when))
            when += timedelta(seconds=45)
        when += timedelta(minutes=40)
        for i in range(3):
            (b2 / f"IMG_{i + 1:04d}.JPG").write_bytes(photo(i, when, shade=40))
            when += timedelta(seconds=45)
        return backup_of(w, c, "two shoots", ["Beach", "Palms"])
    w, b = world(work, "join", card=card)
    if not b:
        return
    check("(each shoot has IMG_0001 to IMG_0003 in its own folder)",
          [x for x in listing(w["drive"]) if x.endswith(".JPG")] == [f"{f}/IMG_{i:04d}.JPG" for f in ("Beach_06-04-26", "Palms_06-04-26") for i in (1, 2, 3)], listing(w["drive"]))
    code, out = t.run("join_shoots.py", b["records"], "--all", env=w["env"])
    got = [x for x in listing(w["drive"]) if x.endswith(".JPG")]
    want = sorted([f"Beach_06-04-26/IMG_{i:04d}.JPG" for i in (1, 2, 3)] + [f"Beach_06-04-26/IMG_{i:04d}-2.JPG" for i in (1, 2, 3)])
    check("joined: all six are in one folder, the second shoot's with -2, none written over", code == 0 and got == want, out + str(got))
    index = records_right(w, b, "after the join")
    by_orig = {p["original"]: p["file"] for p in index["photos"]}
    check("the first shoot's photos kept their names", all(by_orig[f"DCIM/100CANON/IMG_{i:04d}.JPG"] == f"Beach_06-04-26/IMG_{i:04d}.JPG" for i in (1, 2, 3)), by_orig)


def sort_cut(work):
    print("A sort cut off under one photo naming is finished the same way, whatever the Studio File says by then")
    # (review of Dec 1: the one-time switch to camera names made a cut-off shoot-names sort look for its moved
    # photos under camera names, call them missing, and stop for good.)
    for case, old_log in (("as an older version left it", False), ("the same, with a log from before the naming was written in it", True),
                          ("set to shoot names in the chat after a camera-names sort was cut off", False)):
        back = case.startswith("set to")
        w = r.new_world(work, "sortcut-" + str(abs(hash(case)) % 10000))
        w["drive"] = r.new_drive(w, "Big Kahuna", 2000)
        t.run(*(["studio_file.py", "set", "--drive", w["drive"], "--offered", "1"] + ([] if back else ["--file-names", "shoot"])), env=w["env"])
        card = two_camera_card(w["base"] / "CARD", per=4)
        before = t.card_snapshot(card)
        night = ["night.py", "--source", card, "--name", "k", "--date", r.DAY1, "--no-peeks"]
        code, out = t.run(*night, env=w["env"])
        sess = Path(w["drive"]) / f"{r.DAY1} k"
        st = sess / "_studio"
        if code != 4:
            check(f"({case}) the pretend backup reaches the look", False, out)
            continue
        g = jread(st / "groups.json")["groups"]
        (st / "shoots.json").write_text(json.dumps({"decided_by": "test", "shoots": [
            {"id": "s1", "suggested": "Beach", "groups": [x["id"] for x in g], "photos": 8, "recap": "x", "why": "t"}]}), encoding="utf-8")
        marker = w["base"] / "stopped-once"
        code, out = t.run("sort.py", sess, env=dict(w["env"], STUDIO_SORT_STOP_FOR_TESTS=f"after-three-moves|{marker}"))
        moved = sorted(x.name for x in sess.glob("Beach_*/*"))
        first = "IMG_0001.JPG" if back else "Beach_0001_IMG_0001.JPG"
        check(f"({case}) the sort was cut off after three files had moved, the rest still as the card laid them out",
              code == 9 and len(moved) == 3 and first in moved and len(list(sess.glob("DCIM/*/*.JPG"))) >= 5, str(code) + str(moved))
        # the Studio File changes under it
        sf = w["home"] / "studio.json"
        if back:
            t.run("studio_file.py", "set", "--file-names", "shoot", env=w["env"])
        else:
            d = jread(sf)
            d["naming"].pop("file_names_chosen", None)
            d["naming"].pop("files_since", None)      # 'shoot', unmarked: the next read switches it to camera names, once
            sf.write_text(json.dumps(d), encoding="utf-8")
        if old_log:
            log = jread(st / "sort-log.json")
            log.pop("file_names", None)
            (st / "sort-log.json").write_text(json.dumps(log), encoding="utf-8")
        code, out = t.run("sort.py", sess, env=w["env"])
        names = sorted(x.name for x in sess.glob("Beach_*/*"))
        want = (["IMG_%04d%s.JPG" % (i, tail) for i in range(1, 5) for tail in ("", "-2")] + ["IMG_0001-2.xmp"] if back else
                ["Beach_%04d_IMG_%04d.JPG" % (2 * i - 1 + k, i) for i in range(1, 5) for k in (0, 1)] + ["Beach_0002_IMG_0001.xmp"])
        check(f"({case}) the sort run again finishes it: every photo in the shoot folder under the kind of name the first run was giving, none left behind",
              code == 0 and names == sorted(want) and not list(sess.glob("DCIM/*/*.JPG")), out[-900:] + str(names))
        check(f"({case}) ... and it says it kept the earlier kind of name", "keep the kind of name that sort was already giving" in out, out[-600:])
        log = jread(st / "sort-log.json", {})
        check(f"({case}) the log is finished with every move checked, no problem, and says which naming it used",
              log.get("finished") and not log.get("problems") and log.get("verified") == len(log.get("moves", [])) == 9
              and log.get("file_names") == ("camera" if back else "shoot"), {k: log.get(k) for k in ("finished", "problems", "verified", "file_names")})
        bad, n = t.photos_match(sess, jread(st / "index.json", {}), card)
        check(f"({case}) every photo is byte for byte the card's ({n}); the card is as it was", not bad and n == 8 and t.card_snapshot(card) == before, bad[:4])
        code, out = t.run(*night, env=w["env"])
        check(f"({case}) the backup goes on to settle", code == 0 and (Path(w["drive"]) / ".studio" / f"{r.DAY1} k" / "settled.json").is_file(), out[-500:])
    # and nothing is inherited when nothing had moved: today's setting decides
    sys.path.insert(0, str(t.SCRIPTS))
    import sort
    empty = work / "sortcut-nothing"
    (empty / "DCIM").mkdir(parents=True)
    (empty / "DCIM" / "IMG_1.JPG").write_bytes(b"x")
    log = {"moves": [{"from": "DCIM/IMG_1.JPG", "to": "Beach/Beach_0001_IMG_1.JPG"}]}
    check("a log that never moved a file decides nothing (today's setting is used)", sort.started_as(empty, log) is None and sort.started_as(empty, {}) is None)
    (empty / "Beach").mkdir()
    os.rename(empty / "DCIM" / "IMG_1.JPG", empty / "Beach" / "Beach_0001_IMG_1.JPG")
    check("once a file is at the place the log planned: shoot names from the log's own moves, or from what the log says",
          sort.started_as(empty, log) is False and sort.started_as(empty, dict(log, file_names="camera")) is True)


def stranger(work):
    print("A files rename never puts a photo beside a stranger's file of the same name")
    w, b = world(work, "stranger", groups=(4,), shoots=("Beach",))
    if not b:
        return
    folder = Path(w["drive"]) / "Beach_06-04-26"
    (folder / "Smith_0001.xmp").write_bytes(b"<x:xmpmeta>left behind by a photo that was culled</x:xmpmeta>")
    before = listing(w["drive"])
    code, out = files_rename(w, b, "s1", "Smith")
    check("a sidecar already called Smith_0001.xmp that belongs to no photo of this rename: refused in plain words, before anything moved",
          code != 0 and "already called Smith_0001.xmp" in out and "Pick a different name" in out and listing(w["drive"]) == before
          and not (b["records"] / "rename-log.json").exists(), out + str(listing(w["drive"])))
    code, out = files_rename(w, b, "s1", "Jones")
    got = sorted(Path(x).name for x in listing(w["drive"]) if x.startswith("Beach_06-04-26/"))
    check("another name works, and the stranger is left exactly where it was",
          code == 0 and got == [f"Jones_{n:04d}.JPG" for n in range(1, 5)] + ["Smith_0001.xmp"], out + str(got))
    # a photo's OWN sidecar is not a stranger: the same name asked again changes nothing and refuses nothing
    (folder / "Jones_0002.xmp").write_bytes(b"<x:xmpmeta>their editing program wrote this for Jones_0002</x:xmpmeta>")
    code, out = files_rename(w, b, "s1", "Jones")
    check("a photo's own sidecar is never taken for a stranger (the same name again: nothing to do)", code == 0 and "already named" in out, out)
    code, out = files_rename(w, b, "s1", "Kim")
    got = sorted(Path(x).name for x in listing(w["drive"]) if x.startswith("Beach_06-04-26/"))
    check("... and it travels with its photo to the next name", code == 0 and "Kim_0002.xmp" in got and "Jones_0002.xmp" not in got, out + str(got))


def chosen_join(work):
    print("For a photographer on shoot names, joining shoots keeps a name they gave their files on the report")

    def card(w):
        return r.a_backup(w, "CARD", "first card", r.DAY1, (4, 3), ["Beach", "Palms"], w["drive"])
    w, b = world(work, "chosen-join", chosen="shoot", card=card)
    if not b:
        return
    got = sorted(Path(x).name for x in listing(w["drive"]) if x.startswith("Beach_06-04-26/"))
    check("(shoot names asked for in the chat: the sorter named the photos for the shoot)", got[:1] == ["Beach_0001_IMG_4471.JPG"], got)
    code, out = files_rename(w, b, "s1", "Wedding")
    check("(File names, Rename on the first shoot)", code == 0 and "RENAMED 4" in out, out)
    code, out = t.run("join_shoots.py", b["records"], "--all", env=w["env"])
    got = sorted(Path(x).name for x in listing(w["drive"]) if x.endswith(".JPG"))
    check("the join keeps Wedding_0001 ... and the other shoot's names as they are, and says so",
          code == 0 and got == [f"Palms_{n:04d}_IMG_{4474 + n}.JPG" for n in range(1, 4)] + [f"Wedding_{n:04d}.JPG" for n in range(1, 5)]
          and "keeps the name it has now" in out, out + str(got))
    records_right(w, b, "after that join")
    # untouched shoot-name files are still numbered on across the joined shoot, as before
    w2, b2 = world(work, "chosen-join-plain", chosen="shoot", card=card)
    if not b2:
        return
    code, out = t.run("join_shoots.py", b2["records"], "--all", env=w2["env"])
    got = sorted(Path(x).name for x in listing(w2["drive"]) if x.endswith(".JPG"))
    check("with no name given on the report, a shoot-names join numbers the photos on across the joined shoot, as it did",
          code == 0 and got == [f"Beach_{n:04d}_IMG_{4470 + n}.JPG" for n in range(1, 8)] and "keeps the name it has now" not in out, out + str(got))


def plan(work):
    print("The numbering rule")
    sys.path.insert(0, str(t.SCRIPTS))
    import rename_shoot

    def p(file, taken, original=None):
        return {"file": file, "taken": taken, "original": original or "DCIM/100/" + Path(file).name}
    pair = [p("S/IMG_2.CR2", "2026-06-04T09:01:00"), p("S/IMG_2.JPG", "2026-06-04T09:01:00"), p("S/IMG_1.CR2", "2026-06-04T09:00:00"),
            p("S/IMG_3.CR2", "2026-06-04T09:02:00")]
    got = rename_shoot.files_plan(pair, [], "Smith")
    check("a RAW and its JPEG are one frame and share one number, in shooting order",
          got == {"S/IMG_1.CR2": "Smith_0001", "S/IMG_2.CR2": "Smith_0002", "S/IMG_2.JPG": "Smith_0002", "S/IMG_3.CR2": "Smith_0003"}, got)
    both = [p("S/Photos/IMG_1.JPG", "2026-06-04T09:00:00"), p("S/Videos/MVI_2.MP4", "2026-06-04T09:01:00"), p("S/Photos/IMG_3.JPG", "2026-06-04T09:02:00")]
    got = rename_shoot.files_plan(both, [], "Smith")
    check("Photos and Videos are each numbered from 0001",
          got == {"S/Photos/IMG_1.JPG": "Smith_0001", "S/Photos/IMG_3.JPG": "Smith_0002", "S/Videos/MVI_2.MP4": "Smith_0001"}, got)
    kept = [p("S/Smith_0001.JPG", "2026-06-04T09:00:00"), p("S/Smith_0003.JPG", "2026-06-04T09:02:00"), p("S/IMG_9.JPG", "2026-06-04T09:01:00")]
    got = rename_shoot.files_plan(kept, [], "Smith")
    check("a file that already has this name and a number keeps it; a new one goes on after the highest, never into a gap another had",
          got == {"S/Smith_0001.JPG": "Smith_0001", "S/Smith_0003.JPG": "Smith_0003", "S/IMG_9.JPG": "Smith_0004"}, got)
    got = rename_shoot.files_plan(kept, ["S/Smith_0003.JPG"], "Smith")
    check("a photo that is gone from the folder is left out of the plan", got == {"S/Smith_0001.JPG": "Smith_0001", "S/IMG_9.JPG": "Smith_0002"}, got)
    fb = rename_shoot.file_base
    check("a typed name becomes one every drive takes: spaces to dashes, accents folded, nothing that is not a letter, number, dash or underscore, 60 at the most",
          [fb("At home with the little ones"), fb("  Zoë & Côte  "), fb("a/b\\c:d"), fb("..."), fb("x" * 90), fb("Smith_fam")]
          == ["At-home-with-the-little-ones", "Zoe-Cote", "a-b-c-d", "", "x" * 60, "Smith_fam"],
          [fb("At home with the little ones"), fb("  Zoë & Côte  "), fb("a/b\\c:d"), fb("..."), fb("x" * 90), fb("Smith_fam")])
    check("her page's form: Name_0001 and the ending (the camera's name is kept in the records, not in the file name)",
          rename_shoot.KEEP_CAMERA_NAME is False)


def main():
    work = Path(tempfile.mkdtemp(prefix="file-names-check-"))
    parts = [defaults, camera, same_name, folder, files, cut_off, running, second, join, sort_cut, stranger, chosen_join, plan]
    only = sys.argv[sys.argv.index("--only") + 1].split(",") if "--only" in sys.argv else None
    try:
        for part in parts:
            if not only or part.__name__ in only:
                part(work)
    finally:
        if FAILED:
            print(f"(scratch folder, kept to look at: {work})")
        else:
            shutil.rmtree(work, ignore_errors=True)
        shutil.rmtree(os.environ["STUDIO_HOME"], ignore_errors=True)
    if FAILED:
        print(f"\n{len(FAILED)} of {N[0]} FAILED:")
        for f in FAILED:
            print("  - " + f)
        return 1
    print(f"\nALL OK: {N[0]} of {N[0]} checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
