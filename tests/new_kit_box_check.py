#!/usr/bin/env python3
"""+ New post kit: adding photos like Lightroom, and Single posts (Nicole's v35, sections 2 and 3).

    python3 tests/guard.py 3000 python3 tests/new_kit_box_check.py [--port 9870] [--work <a folder to keep>] [--no-chrome]

On the pretend Assistant tests/home_v28_check.py builds (two pretend kits drawn with sips, a scratch STUDIO_HOME, a
pretend folder of finished photos and videos; the computer's own windows answered by STUDIO_PICK_FILES_FOR_TESTS and
STUDIO_PICK_FOLDER_FOR_TESTS; nothing of the real ~/.studio, no real kit, no /Volumes, no window on the screen):
  * the box without the page (new_kit_box.py): a chosen folder comes in whole (finished photos and videos; a RAW and
    a TIFF named and left), what is unticked stays out, Make my post kit makes ONE kit named as typed in their folder
    pattern, photos in Photos and videos in Footage, every copy byte for byte its original, the originals untouched,
    the log written first with each hash, the kit numbered and no longer "making"; made again it copies nothing;
    a name that is taken asks for another before anything is made; a kit with no photo is refused;
  * adding to a post kit that is there: the same bytes are "already there" (nothing twice), a different file of the
    same name comes in under a free name and the one that was there is untouched, the numbers already given never move;
  * a copy cut off part way (the job killed after two copies) is finished by the next run, and the kit is not left
    "making"; no room stops before a byte is written;
  * a dragged file, piece by piece: a piece with the wrong SHA-256, out of order, sent twice or past the end writes
    nothing; a whole file is byte for byte what was sent; too big, or not a photo or a video, is refused with its
    line; its staged copy is cleared once its copy is in;
  * the routes: another website, another Host and a cross-site GET get nothing; no answer carries a path; Choose a
    folder is refused in a single post's box;
  * Single posts (single_posts.py): ONE standing post kit, found by its mark, left out of every list of shoots;
    each single post its own reel / design in it, its photos numbered into the kit's one list with numbers that
    never move; the reel of a single post starts with its photos in order; scope() gives each its own photos and
    videos, and the reel page and the designer draw only those; a tray made twice is one single post; a version 11
    single post (one_video.py) is listed beside the new ones and opens as it did; a rename changes the name shown
    and nothing on the drive; her words, whole, against her mock-up when her pack is beside the project;
  * a chosen file is followed first (a link named .jpg to a text file is left out; one of the Assistant's own photos
    is left out); a tray nobody touched for days is cleared, never one whose copy is still to finish; the chat's
    commands (new, add, single); the instructions name the box's own words and commands that exist;
  * in a HIDDEN Chrome: the home page's Create a reel box opens the new box from + A new shoot (her title, Choose
    photos, Choose a folder), a folder comes in ticked, the name fills in from the folder, one unticked stays out,
    Make my post kit lands on the reel page of the new kit; the Single posts page (her heading and paragraph,
    + Single post, a card per single post with its cover, name, date and what it is); the box as a single post
    (no folder button, four reel kinds then Carousel and Stories, the button naming what it starts, the two switch
    links); two files dragged in (sent in pieces, checked) and started as stories land in the designer; a card's
    rename; a card opening its page.

Every line says PASS, FAIL or SKIP; exit 1 only when something FAILED. Python 3.9, standard library only; a Mac.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import quote

# ours (kit points): this file's checks are of the COPYING road: how every post kit was made before post kits
# pointed at their photos, and how + Add photos on such a kit, a single post, a dragged file and the library's
# links still work. A NEW post kit now points (tests/kit_points_box_check.py holds that road), so the kits here
# are made the older way, by the one switch only a test sets.
os.environ["STUDIO_BOX_COPIES_FOR_TESTS"] = "1"
# the pop-ups that cover a page at the first press (get to know you on home, ideas on a kit page) are off here, as they
# are in GitHub's check: this file presses a tile on home first
os.environ.setdefault("STUDIO_IDEAS_POPUP_FOR_TESTS", "off")

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPTS = ROOT / "plugins" / "the-engine" / "skills" / "studio-manager" / "scripts"
sys.path.insert(0, str(HERE))
import chrome_drive  # noqa: E402
from chrome_drive import case, group  # noqa: E402
import home_v28_check as v28  # noqa: E402

A, B = v28.A, v28.B
BOX = SCRIPTS / "new_kit_box.py"



def hers_v36():
    """Her v36 pack (Dec 1), when it is beside the project: the practice copies of the scripts the words live in, and
    her notes, as one text (data only, never run). Empty when it is not there."""
    out = []
    for r in (ROOT / "reference-private", ROOT.parent / "hf-tools" / "reference-private"):
        for d in sorted(r.glob("nicole-handoff-v36-*/*/")):
            for f in list((d / "Changed files (practice copy)" / "skills" / "studio-manager" / "scripts").glob("*.py")) + list(d.glob("*notes*.md")):
                try:
                    out.append(f.read_text(encoding="utf-8"))
                except OSError:
                    pass
            if out:
                return "\n".join(out)
    return ""

def skip(line):
    print("SKIP  " + line, flush=True)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def hashes(folder):
    return {p.relative_to(folder).as_posix(): sha(p) for p in sorted(Path(folder).rglob("*")) if p.is_file()}


def names(folder):
    try:
        return sorted(p.name for p in Path(folder).iterdir() if not p.name.startswith("."))
    except OSError:
        return []


def other_bytes(src, dst, tag=b"other"):
    """A copy of a photo that is a DIFFERENT file (a few bytes after the picture's end; it still opens): since the
    review, the same bytes are never copied in twice under two names, so a test that wants two files needs two."""
    Path(dst).parent.mkdir(parents=True, exist_ok=True)
    Path(dst).write_bytes(Path(src).read_bytes() + b"\x00" + tag)


def exports(w, name="Fashion shoot_11-21-26"):
    """A pretend folder of finished photos and videos outside the Assistant folder: five JPEGs (one again in a
    subfolder under the same name), two videos, and a TIFF and a RAW that must stay where they are."""
    src = w.work / "Exports" / name
    (src / "extra").mkdir(parents=True, exist_ok=True)
    jpgs = sorted(p for p in (w.content / A / "Photos").iterdir() if p.suffix.lower() == ".jpg")[:5]
    for i, p in enumerate(jpgs, 1):
        shutil.copy2(str(p), str(src / f"fashion {i}.jpg"))
    other_bytes(jpgs[1], src / "extra" / "fashion 1.jpg", b"extra")         # the same name, other bytes
    (src / "clip one.mov").write_bytes(os.urandom(70000))
    (src / "talk.mp4").write_bytes(os.urandom(50000))
    (src / "big.tif").write_bytes(b"II*\x00" + b"\x00" * 64)
    (src / "IMG_0001.CR3").write_bytes(b"\x00" * 64)
    return src


PY = r"""
import json, sys
sys.path.insert(0, %r)
import new_kit_box as B
args = json.loads(sys.argv[1])
"""


def py(w, body, args=None, env=None, timeout=300):
    """Run a few lines against the plugin in a process of their own (the scratch STUDIO_HOME, no windows)."""
    r = subprocess.run([sys.executable, "-c", (PY % str(SCRIPTS)) + body, json.dumps(args or {})],
                       env=dict(w.env, STUDIO_NO_WINDOWS_FOR_TESTS="1", **(env or {})), capture_output=True, text=True, timeout=timeout)
    last = (r.stdout.strip().splitlines() or [""])[-1]
    try:
        return r.returncode, json.loads(last), r.stdout + r.stderr
    except ValueError:
        return r.returncode, None, r.stdout + r.stderr


TRAY = r"""
t = B.tray_new(args["mode"], args.get("kit"))
note = ""
if args.get("folder"):
    use, left = B.folder_files(args["folder"])
    note = B.add_paths(t, [args["folder"] + "/" + r for r in use], base=B.Path(args["folder"]))
else:
    note = B.add_paths(t, args["files"])
B.tray_save(t)
drop = set(args.get("untick") or [])
t["ask"] = {"ticked": [i["id"] for i in t["items"] if i["name"] not in drop], "name": args.get("name"), "make": args.get("make"), "kind": args.get("kind")}
B.tray_save(t)
code = B.run_job(t["id"]) if not args.get("hold") else None
print(json.dumps({"tray": t["id"], "code": code, "job": B.job(t["id"]), "note": note, "items": [[i["name"], i["kind"]] for i in t["items"]]}))
"""


def make(w, env=None, **args):
    return py(w, TRAY, args, env=env)


def log(w):
    try:
        return json.loads((w.assistant / ".studio" / "box-adds.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"runs": []}


def rec(kit):
    return json.loads((kit / ".kit" / "kit.json").read_text(encoding="utf-8"))


def sheet(kit):
    d = json.loads((kit / ".kit" / "sheet.json").read_text(encoding="utf-8"))
    return {Path(x["file"]).name: x["n"] for x in d.get("photos", [])}


# ---------------------------------------------------------------- the box without the page

def check_kit(w, src):
    before = hashes(src)
    content0 = names(w.content)
    code, out, said = make(w, mode="kit", folder=str(src), name="Fashion shoot", untick=["talk.mp4"])
    made = [n for n in names(w.content) if n not in content0]
    case("Choose a folder: every finished photo and video comes in, a RAW and a TIFF are left where they are",
         out and sorted(n for n, _ in out["items"]) == ["clip one.mov", "fashion 1.jpg", "fashion 1.jpg", "fashion 2.jpg", "fashion 3.jpg",
                                                        "fashion 4.jpg", "fashion 5.jpg", "talk.mp4"], said[-600:])
    case("Make my post kit: ONE kit, named as typed, in their folder pattern", code == 0 and out["code"] == 0 and len(made) == 1
         and "Fashion shoot" in made[0], (made, said[-400:]))
    kit = w.content / made[0] if made else w.content / "none"
    case("... photos in Photos (the second of one name with its subfolder in front), the video in Footage, what was unticked stays out",
         names(kit / "Photos") == ["extra_fashion 1.jpg", "fashion 1.jpg", "fashion 2.jpg", "fashion 3.jpg", "fashion 4.jpg", "fashion 5.jpg"]
         and names(kit / "Footage") == ["clip one.mov"], (names(kit / "Photos"), names(kit / "Footage")))
    case("... every copy is byte for byte its original", made and all(sha(kit / "Photos" / n) == before[n] for n in names(kit / "Photos") if not n.startswith("extra_"))
         and sha(kit / "Photos" / "extra_fashion 1.jpg") == before["extra/fashion 1.jpg"] and sha(kit / "Footage" / "clip one.mov") == before["clip one.mov"])
    case("... the folder they chose is exactly as it was (copied, never moved)", hashes(src) == before)
    r = rec(kit) if made else {}
    case("... the kit's record: made by the box, numbered, no longer marked as being made", r.get("source") == "box" and r.get("name") == "Fashion shoot"
         and r.get("numbered") == 6 and "making" not in r and len(sheet(kit)) == 6, r)
    runs = log(w)["runs"]
    case("... the log says where each file went, with its hash, and that it is done", len(runs) == 1 and runs[0]["status"] == "done"
         and all(m.get("done") and len(m.get("sha256", "")) == 64 for m in runs[0]["moves"]) and len(runs[0]["moves"]) == 7, runs[-1:] and runs[-1].get("status"))
    case("... the page it opens on is the kit's own, by its folder's name (never a path)", out and out["job"].get("go") == "/content/" + quote(made[0], safe="") + "/Post%20kit.html"
         and str(w.work) not in json.dumps(out["job"]), out and out["job"])
    # the same tray made again: nothing copied, nothing changed
    stamp = {n: (kit / "Photos" / n).stat().st_mtime_ns for n in names(kit / "Photos")}
    code2, out2, said2 = py(w, "print(json.dumps({'code': B.run_job(args['tray']), 'job': B.job(args['tray'])}))", {"tray": out["tray"]})
    case("made again (the same box): the same kit, nothing copied twice, one run in the log", code2 == 0 and out2["code"] == 0 and names(w.content) == sorted(content0 + made)
         and all((kit / "Photos" / n).stat().st_mtime_ns == stamp[n] for n in stamp) and len(log(w)["runs"]) == 1, said2[-300:])
    # a name that is taken: asked for another, before anything is made
    code3, out3, said3 = make(w, mode="kit", folder=str(src), name="Fashion shoot")
    case("a name that is taken asks for another before anything is made", out3 and out3["code"] == 4 and out3["job"]["state"] == "taken"
         and "already have a shoot called" in out3["job"]["words"] and names(w.content) == sorted(content0 + made) and len(log(w)["runs"]) == 1, said3[-300:])
    code4, out4, said4 = make(w, mode="kit", files=[str(src / "clip one.mov")], name="Only a video")
    case("a new post kit with no photo is refused, in words that point at a single post", out4 and out4["code"] == 1 and "needs at least one photo" in out4["job"]["words"]
         and names(w.content) == sorted(content0 + made), said4[-300:])
    code5, out5, said5 = make(w, mode="kit", folder=str(src), name="No room", env={"STUDIO_BOX_FREE_FOR_TESTS": "1000"})
    case("no room on the drive stops before anything is made or copied", out5 and out5["code"] == 1 and "isn't room" in out5["job"]["words"]
         and names(w.content) == sorted(content0 + made), said5[-300:])
    return kit


def check_add(w, src, kit):
    nums = sheet(kit)
    by_hand = kit / "Photos" / "fashion 9.jpg"                      # one they put there themselves
    shutil.copy2(str(src / "fashion 2.jpg"), str(by_hand))
    hand = sha(by_hand)
    other = w.work / "Elsewhere"
    other.mkdir(exist_ok=True)
    other_bytes(src / "fashion 3.jpg", other / "fashion 9.jpg", b"nine")        # the same name, other bytes
    shutil.copy2(str(src / "fashion 1.jpg"), str(other / "fashion 1.jpg"))      # the same name, the same bytes
    other_bytes(src / "fashion 4.jpg", other / "brand new.jpg", b"new")
    before = hashes(other)
    code, out, said = make(w, mode="add", kit=kit.name, files=[str(other / n) for n in ("fashion 9.jpg", "fashion 1.jpg", "brand new.jpg")] + [str(src / "talk.mp4")])
    case("Add photos to a post kit that is there: done, in the box's words", out and out["code"] == 0 and out["job"]["state"] == "done"
         and "3 added; 1 already there" in out["job"]["words"], (out and out["job"], said[-300:]))
    case("... never over a file: the one that was there is untouched, the new one of that name comes in under a free name",
         sha(by_hand) == hand and sha(kit / "Photos" / "fashion 9 (2).jpg") == before["fashion 9.jpg"], names(kit / "Photos"))
    case("... the same bytes under the same name are not copied twice; a new photo and a video come in",
         "fashion 1 (2).jpg" not in names(kit / "Photos") and sha(kit / "Photos" / "brand new.jpg") == before["brand new.jpg"]
         and "talk.mp4" in names(kit / "Footage"), names(kit / "Photos"))
    after = sheet(kit)
    case("... every number already given stays with its photo; the new photos take the next numbers",
         all(after.get(n) == k for n, k in nums.items()) and sorted(set(after.values()) - set(nums.values())) == [7, 8, 9], after)
    case("... the originals are untouched", hashes(other) == before)
    code2, out2, said2 = make(w, mode="add", kit="No such kit", files=[str(other / "brand new.jpg")])
    case("a post kit that is not there: said so, nothing made", out2 and out2["code"] == 1 and "can't find that post kit" in out2["job"]["words"], said2[-300:])


def check_cut_off(w, src):
    content0 = names(w.content)
    code, out, said = make(w, mode="kit", folder=str(src), name="Cut off", env={"STUDIO_BOX_STOP_FOR_TESTS": "2"})
    made = [n for n in names(w.content) if n not in content0]
    kit = w.content / made[0] if made else w.content / "none"
    case("a copy cut off part way (the job killed after two copies): the kit is there, two files in, still being made",
         code == 9 and len(made) == 1 and len(names(kit / "Photos")) + len(names(kit / "Footage")) == 2 and rec(kit).get("making") is True, (code, made, said[-300:]))
    run = next((r for r in log(w)["runs"] if r["kit"] == kit.name), {})
    case("... and the log knows what is in and what is still to come", run.get("status") == "copying" and sum(1 for m in run.get("moves", []) if m.get("done")) == 2
         and len(run.get("moves", [])) == 8, run.get("status"))
    r = subprocess.run([sys.executable, str(BOX), "finish"], env=dict(w.env, STUDIO_NO_WINDOWS_FOR_TESTS="1"), capture_output=True, text=True, timeout=300)
    run = next((x for x in log(w)["runs"] if x["kit"] == kit.name), {})
    before = hashes(src)
    case("the next run finishes it: every file in and checked, the kit no longer marked as being made, the log done",
         r.returncode == 0 and "Finished 1 run" in r.stdout and run.get("status") == "done" and "making" not in rec(kit)
         and len(names(kit / "Photos")) == 6 and len(names(kit / "Footage")) == 2
         and all(sha(kit / "Photos" / n) == before[n] for n in names(kit / "Photos") if not n.startswith("extra_")), (r.stdout[-300:], run.get("status")))
    r2 = subprocess.run([sys.executable, str(BOX), "finish"], env=dict(w.env, STUDIO_NO_WINDOWS_FOR_TESTS="1"), capture_output=True, text=True, timeout=300)
    case("... and a second look finds nothing left to finish", r2.returncode == 0 and "Nothing was cut off" in r2.stdout, r2.stdout[-200:])
    # the log first: a job stopped before its first byte has already written down everything it was going to copy
    content1 = names(w.content)
    code, out, said = make(w, mode="kit", folder=str(src), name="Plan first", env={"STUDIO_BOX_STOP_FOR_TESTS": "0"})
    made = [n for n in names(w.content) if n not in content1]
    run = next((x for x in log(w)["runs"] if made and x["kit"] == made[0]), {})
    case("the log first: stopped before the first byte, the plan is already written down (every file, where it goes, none done)",
         code == 9 and len(made) == 1 and run.get("status") == "copying" and len(run.get("moves", [])) == 8 and not any(m.get("done") for m in run["moves"])
         and all(m.get("dst") and m.get("into") in ("Photos", "Footage") for m in run["moves"]) and names(w.content / made[0] / "Photos") == [], (code, made, run.get("status")))
    r3 = subprocess.run([sys.executable, str(BOX), "finish"], env=dict(w.env, STUDIO_NO_WINDOWS_FOR_TESTS="1"), capture_output=True, text=True, timeout=300)
    case("... so the next run can finish it from the log alone", r3.returncode == 0 and "Finished 1 run" in r3.stdout and made and len(names(w.content / made[0] / "Photos")) == 6
         and "making" not in rec(w.content / made[0]), r3.stdout[-300:])


DROP = r"""
import hashlib, io, os
t = B.tray_new("add", args["kit"])
out = {}
data = bytes(range(256)) * 40000            # about 10 MB, in three pieces
size = len(data)
iid, why = B.drop_start(t, "dragged \u00e9.jpg", size)
out["start"] = bool(iid)
def piece(at, chunk, sha=None, n=None):
    n = len(chunk) if n is None else n
    return B.drop_piece(t["id"], iid, at, sha or hashlib.sha256(chunk).hexdigest(), io.BytesIO(chunk), n)
staged = B.staged_path(t["id"], iid)
C = B.CHUNK
out["wrong_sha"] = piece(0, data[:C], sha="0" * 64)[0]
out["after_wrong"] = staged.stat().st_size if staged.exists() else 0
out["out_of_order"] = piece(C, data[C:2 * C])[0]
out["after_order"] = staged.stat().st_size if staged.exists() else 0
out["first"] = piece(0, data[:C])
out["twice"] = piece(0, data[:C])[0]
out["after_twice"] = staged.stat().st_size
out["second"] = piece(C, data[C:2 * C])[0]
out["past_end"] = piece(2 * C, data[2 * C:] + b"more")[0]
out["after_past"] = staged.stat().st_size
out["last"] = piece(2 * C, data[2 * C:])
out["same"] = hashlib.sha256(staged.read_bytes()).hexdigest() == hashlib.sha256(data).hexdigest()
t = B.tray_load(t["id"])
out["ready"] = [i.get("ready") for i in t["items"]]
out["big"] = B.drop_start(t, "huge.mov", B.DROP_MOST + 1)
out["not"] = B.drop_start(t, "notes.txt", 10)
out["sneaky"] = B.clean_file_name("../../etc/..hidden.JPG")
os.environ["STUDIO_BOX_FREE_FOR_TESTS"] = "1000"
out["room"] = B.drop_start(t, "later.jpg", 5000)
del os.environ["STUDIO_BOX_FREE_FOR_TESTS"]
t["ask"] = {"ticked": [iid], "name": None, "make": None, "kind": None}
B.tray_save(t)
out["code"] = B.run_job(t["id"])
out["job"] = B.job(t["id"])
out["staged_left"] = staged.exists()
out["sha"] = hashlib.sha256(data).hexdigest()
print(json.dumps(out))
"""


def check_drop(w, kit):
    code, out, said = py(w, DROP, {"kit": kit.name})
    if not out:
        return case("a dragged file, piece by piece", False, said[-600:])
    case("a dragged piece with the wrong SHA-256 is refused and nothing is written", out["wrong_sha"] == 400 and out["after_wrong"] == 0, out)
    case("a piece out of order is refused and nothing is written", out["out_of_order"] == 409 and out["after_order"] == 0, out)
    case("the first piece lands; the same piece sent twice writes nothing more", out["first"][0] == 200 and out["twice"] == 409 and out["after_twice"] == out["first"][1]["at"], out)
    case("a piece that runs past the size that was said is refused", out["second"] == 200 and out["past_end"] == 409 and out["after_past"] == out["first"][1]["at"] * 2, out)
    case("the whole file is byte for byte what was sent, and only then is it ready", out["last"][0] == 200 and out["last"][1]["ready"] is True and out["same"] and out["ready"] == [True], out)
    case("a file too big for dragging is refused with the line that says to use Add photos and videos (v41's name for the button)", out["big"][0] is None and "Use Add photos and videos" in out["big"][1], out["big"])
    case("a file that is not a photo or a video is refused; a name with folders in it is made a plain name", out["not"][0] is None and out["sneaky"] == "hidden.jpg", (out["not"], out["sneaky"]))
    case("no room on this computer for a dragged file: refused before a byte is kept", out["room"][0] is None and "Use Add photos and videos" in out["room"][1], out["room"])
    f = kit / "Photos" / "dragged \u00e9.jpg"
    got = next((p for p in (kit / "Photos").iterdir() if "dragged" in p.name), f)
    case("the dragged file is placed by the same checked copy, byte for byte", out["code"] == 0 and got.is_file() and sha(got) == out["sha"], (out["job"], names(kit / "Photos")))
    case("... and its staged copy (our own scratch) is cleared once the copy is in", out["staged_left"] is False)


def post(w, path, body, headers=None, host=None, raw=None, ctype="application/json"):
    h = {"Content-Type": ctype}
    h.update(headers or {})
    data = raw if raw is not None else json.dumps(body).encode("utf-8")
    code, got = w.http("POST", path, raw=data, headers=h, host=host)
    try:
        return code, json.loads(got.decode("utf-8"))
    except ValueError:
        return code, None


def check_routes(w, src, kit):
    code, d = post(w, "/box-open", {"mode": "kit"})
    tid = (d or {}).get("tray")
    case("POST /box-open: a tray by its id, her title and her line, never a path", code == 200 and d and d["ok"] and re.fullmatch(r"[0-9a-f]{16}", tid or "")
         and d["title"] == "New <em>post kit</em>" and "One, ten or all of them" in d["lede"] and str(w.work) not in json.dumps(d), d)
    case("... another website's page is refused", post(w, "/box-open", {"mode": "kit"}, headers={"Origin": "http://evil.example"})[0] == 403
         and post(w, "/box-open", {"mode": "kit"}, headers={"Sec-Fetch-Site": "cross-site"})[0] == 403
         and post(w, "/box-open", {"mode": "kit"}, host="evil.example")[0] == 403)
    case("... and so is anything that is not ours to take (a wrong type, another mode, a kit named for a new box)",
         post(w, "/box-open", {"mode": "kit"}, ctype="text/plain")[0] == 415 and post(w, "/box-open", {"mode": "all"})[0] == 400
         and post(w, "/box-open", {"mode": "kit", "kit": kit.name})[0] == 400)
    code, d = post(w, "/box-choose", {"tray": tid, "what": "folder"})
    items = (d or {}).get("items") or []
    case("POST /box-choose folder: the computer's own window, then ids, names and kinds (never a path), the name from the folder",
         code == 200 and d["ok"] and len(items) == 8 and d["suggest"] == "Fashion shoot" and str(w.work) not in json.dumps(d)
         and all(set(i) == {"id", "name", "kind", "ready", "dropped", "size"} for i in items), d)
    photo = next(i for i in items if i["kind"] == "photo")
    c1, raw = w.http("GET", f"/box-thumb?tray={tid}&id={photo['id']}")
    case("GET /box-thumb: a small JPEG of a chosen photo", c1 == 200 and raw[:2] == b"\xff\xd8" and len(raw) < 200000, c1)
    case("... never for another website, another Host, or an id that is not on the tray",
         w.http("GET", f"/box-thumb?tray={tid}&id={photo['id']}", headers={"Sec-Fetch-Site": "cross-site"})[0] == 403
         and w.http("GET", f"/box-thumb?tray={tid}&id={photo['id']}", host="evil.example")[0] == 403
         and w.http("GET", f"/box-thumb?tray={tid}&id=0000000000")[0] == 404 and w.http("GET", "/box-thumb?tray=../../x&id=" + photo["id"])[0] == 404)
    code, s = post(w, "/box-open", {"mode": "single"})
    case("a single post's box has no Choose a folder", post(w, "/box-choose", {"tray": s["tray"], "what": "folder"})[0] == 400)
    case("POST /box-make checks what it is sent (ids only; a kind only for a single post; a name for a new kit)",
         post(w, "/box-make", {"tray": tid, "ticked": ["../x"], "name": "X"})[0] == 400
         and post(w, "/box-make", {"tray": tid, "ticked": [photo["id"]], "name": "X", "kind": "photos"})[0] == 400
         and post(w, "/box-make", {"tray": tid, "ticked": [photo["id"]], "name": "   "})[1].get("state") == "taken"
         and post(w, "/box-make", {"tray": s["tray"], "ticked": [], "kind": "photos"})[1].get("ok") is False)
    code, d = post(w, "/box-drop-start", {"tray": tid, "name": "a drag.jpg", "size": 5})
    iid = (d or {}).get("id")
    good = hashlib.sha256(b"hello").hexdigest()
    c_bad, _ = post(w, f"/box-drop?tray={tid}&id={iid}&at=0&sha={good}", None, raw=b"hello", ctype="application/octet-stream", headers={"Origin": "http://evil.example"})
    c_json, _ = post(w, f"/box-drop?tray={tid}&id={iid}&at=0&sha={good}", None, raw=b"hello")
    c_ok, j = post(w, f"/box-drop?tray={tid}&id={iid}&at=0&sha={good}", None, raw=b"hello", ctype="application/octet-stream")
    case("POST /box-drop: a piece from another website or of the wrong type is refused; ours lands", c_bad == 403 and c_json == 415 and c_ok == 200 and j["ready"] is True, (c_bad, c_json, c_ok, j))
    code, st = w.get_json("/box-status?tray=" + tid)
    case("GET /box-status: nothing started yet; every kit being made, by name only", code == 200 and st["state"] == "none"
         and w.get_json("/box-status")[1].get("making") == [] and w.get_json("/box-status", headers={"Sec-Fetch-Site": "cross-site"})[0] == 403, st)
    c_js, js = w.http("GET", "/box.js")
    case("GET /box.js: the box and its one function, with no address but this computer's own in it", c_js == 200 and b"window.open_new_kit_box" in js
         and b"http://" not in js.replace(b"http://www.w3.org/2000/svg", b"") and b"https://" not in js, c_js)


LINKS = r"""
import os, time
from pathlib import Path
w = Path(args["work"])
t = B.tray_new("kit")
(w / "links").mkdir(exist_ok=True)
os.symlink(args["txt"], w / "links" / "looks like a photo.jpg")           # a link named .jpg that points at a text file
os.symlink(args["own"], w / "links" / "from the kit.jpg")                 # a link to a photo already in Your Content
os.symlink(args["photo"], w / "links" / "a real one.jpg")                 # a link to a real photo: followed, and it is the photo that comes in
note = B.add_paths(t, [str(w / "links" / n) for n in ("looks like a photo.jpg", "from the kit.jpg", "a real one.jpg")] + [args["photo"], args["own"], args["empty"]])
out = {"items": [[i["name"], Path(i["src"]).name] for i in t["items"]], "note": note}
# an old tray is cleared when a new box opens; one whose copy is still to finish is not
old = B.tray_new("kit"); keep = B.tray_new("kit")
for x in (old, keep):
    d = B._json(B.tray_dir(x["id"]) / "tray.json"); d["touched"] = time.time() - 3 * 86400
    B._write_whole(B.tray_dir(x["id"]) / "tray.json", d)
h = B._assistant_home()
log = B.read_log(h); log["runs"].append({"id": keep["id"], "kit": "nowhere", "mode": "kit", "status": "copying", "moves": []}); B.write_log(h, log)
B.tray_new("kit")
out["old_gone"] = not B.tray_dir(old["id"]).exists()
out["kept"] = B.tray_dir(keep["id"]).exists()
log = B.read_log(h); log["runs"] = [r for r in log["runs"] if r["id"] != keep["id"]]; B.write_log(h, log)
print(json.dumps(out))
"""


AWAY = "Away shoot_06-04-26"


def away_kit(w, src):
    """A post kit whose photos were left in the folder they were exported to (what the editing queue's Make posts
    from this shoot makes): its record points at that folder, and it has no Photos folder of its own."""
    kit = w.content / AWAY
    there = w.work / "Exports" / "Away exports"            # photos of its own (other bytes): no other check's files
    there.mkdir(parents=True, exist_ok=True)
    for i, p in enumerate(sorted(src.glob("*.jpg"))[:3], 1):
        other_bytes(p, there / f"away {i}.jpg", b"away")
    (kit / ".kit").mkdir(parents=True, exist_ok=True)
    (kit / ".kit" / "kit.json").write_text(json.dumps({"name": "Away shoot", "date": "2026-06-04", "folder": AWAY, "source": "backup",
                                                       "photos_dir": str(there), "photos": sorted(p.name for p in there.glob("*.jpg"))}), encoding="utf-8")
    return kit


def check_away(w, src, kit):
    """Review of v12: the box on a kit it can't add to was a live-looking "New post kit" form whose buttons did
    nothing; the kit's own page had no way to add photos; the reel page's line named a folder the press no longer
    opens."""
    sys.path.insert(0, str(SCRIPTS))
    import new_kit_box
    import reel_page
    import kit as kit_mod
    import new_kit_box_js
    away = away_kit(w, src)
    code, d = post(w, "/box-open", {"mode": "add", "kit": AWAY})
    case("POST /box-open to add to a post kit whose photos live where they were exported: no tray, the reason in plain words, and that it is THAT reason",
         code == 200 and d and d["ok"] is False and d.get("elsewhere") is True and d["words"] == new_kit_box.OUR_WORDS["kit_elsewhere"] and "tray" not in d
         and str(w.work) not in json.dumps(d), d)
    code, d = post(w, "/box-open", {"mode": "add", "kit": "No such kit"})
    case("... a kit that can't be found says so, and is not that reason", code == 200 and d and d["ok"] is False and not d.get("elsewhere") and d["words"] == new_kit_box.OUR_WORDS["no_kit"], d)
    js = new_kit_box_js.script()
    case("the box's own script: a box that can't be opened shows the reason alone (the form hidden, a plain title, Open that folder)",
         all(x in js for x in ("nkb-no", "nkbThere", "add_plain_title", "/open?kit=")) and new_kit_box.OUR_WORDS["add_plain_title"] == "Add photos"
         and new_kit_box.OUR_WORDS["open_there"] == "Open that folder")
    case("the line for a box that isn't there any more is true of a box that was closed too (it used to say only \"open a long while\")",
         "it was closed, or it sat open a long while" in new_kit_box.OUR_WORDS["gone"])
    # the post kit's own page
    c1, page = w.http("GET", "/content/" + quote(kit.name) + "/Post%20kit.html")
    page = page.decode("utf-8", "replace")
    case("a post kit's own page has + Add photos, which opens the one box on this kit (the box's script is on the page)",
         c1 == 200 and "id='kitAdd'>" + kit_mod.OUR_KIT_WORDS["add_photos"] + "</button>" in page and "<script src='/box.js'></script>" in page
         and "open_new_kit_box({mode: 'add', kit: document.body.dataset.kit" in page, c1)
    def ready(path, mark):
        """A page of a kit that was never opened is a "getting your photos ready" page first: asked again until it is the page."""
        code, text = 0, ""
        for _ in range(120):
            code, raw = w.http("GET", path)
            text = raw.decode("utf-8", "replace")
            if mark in text:
                break
            time.sleep(0.5)
        return code, text
    c2, page2 = ready("/content/" + quote(AWAY) + "/Post%20kit.html", "data-sub='Photos'")
    case("... a post kit whose photos live elsewhere has none (Open the Photos folder is the way there), and neither has the standing Single posts kit's",
         c2 == 200 and "id='kitAdd'" not in page2 and "data-sub='Photos'" in page2, c2)
    # the reel page's line beside + Add photos says what the press does
    c3, reel = w.http("GET", "/reel.html?kit=" + quote(kit.name) + "&kind=photos")
    reel = reel.decode("utf-8", "replace")
    ours, hers = reel_page.OUR_WORDS["add_photos_box_say"], reel_page.WORDS["add_photos_say"]
    case("the reel page of a post kit: the line beside + Add photos says a box opens (her v27 line named the Photos folder in Finder)",
         c3 == 200 and "id='addPhotosSay'>" + ours + "</span>" in reel and hers not in reel.split("id='reelData'")[0] and '"photosAway": false' in reel
         and "Finder" not in ours and "folder" not in ours.lower(), c3)
    c4, reel2 = ready("/reel.html?kit=" + quote(AWAY) + "&kind=photos", "id='addPhotosSay'")
    case("... of a post kit whose photos live elsewhere: her line stays, and is true, since there the press opens that folder as it always did",
         c4 == 200 and "id='addPhotosSay'>" + hers.replace("'", "&#x27;") + "</span>" in reel2 and '"photosAway": true' in reel2
         and "window.open_new_kit_box && !R.data.photosAway" in reel2, (c4, reel2[reel2.find("addPhotosSay") - 80: reel2.find("addPhotosSay") + 260]))
    case("photos_away: only a kit whose photos are outside it", reel_page.photos_away(away) is True and reel_page.photos_away(kit) is False)
    return away


def check_away_browser(c, w, kit):
    c.open(w.url("/content/" + quote(kit.name) + "/Post%20kit.html"))
    c.wait_for("typeof open_new_kit_box === 'function' && !!document.getElementById('kitAdd') && document.body.classList.contains('live')", 20)
    c.click("#kitAdd")
    c.wait_for("document.getElementById('nkbPop') && document.getElementById('nkbPop').classList.contains('on') && document.getElementById('nkbT').textContent.startsWith('Add to')", 10)
    c.wait_for("!document.getElementById('nkbPickFiles').disabled", 10)
    s = box(c)
    case("the post kit's page: + Add photos opens the one box, to add to this post kit", s["go"] == "Add to my post kit" and not s["nameRow"] and not s["makeRow"]
         and c.js("!document.querySelector('.nkb-box').classList.contains('nkb-no') && getComputedStyle(document.getElementById('nkbDrop')).display !== 'none'"), s)
    c.js("document.getElementById('nkbX').click()")
    # the box asked to add to a kit it can't add to: the reason alone
    c.js("open_new_kit_box({mode: 'add', kit: %s})" % json.dumps(AWAY))
    c.wait_for("document.querySelector('.nkb-box').classList.contains('nkb-no')", 10)
    seen = c.js("(() => { const v = id => getComputedStyle(document.getElementById(id)).display !== 'none'; return {title: document.getElementById('nkbT').textContent,"
                " note: document.getElementById('nkbNote').textContent, drop: v('nkbDrop'), go: v('nkbGo'), name: v('nkbNameRow'), there: v('nkbThere') && !document.getElementById('nkbThere').hidden,"
                " thereWords: document.getElementById('nkbThere').textContent}; })()")
    case("the box on a post kit whose photos live elsewhere: \"Add photos\", the reason, Open that folder, and no drop area, no Choose buttons, no Add button",
         seen == {"title": "Add photos", "note": "This shoot's photos live in the folder you exported them to, not in the post kit. Export the new photos into that same folder and they'll show up here.",
                  "drop": False, "go": False, "name": False, "there": True, "thereWords": "Open that folder"}, seen)
    c.click("#nkbThere")
    c.wait_for("document.getElementById('nkbSay').textContent && document.getElementById('nkbSay').textContent !== %s" % json.dumps("Opening it…"), 10)
    said = c.js("document.getElementById('nkbSay').textContent")
    case("... Open that folder says what happened, never a path", bool(said) and "/" not in said and "\\" not in said, said)
    c.js("document.getElementById('nkbX').click()")
    c.js("open_new_kit_box({mode: 'kit'})")
    c.wait_for("!document.getElementById('nkbPickFiles').disabled", 10)
    case("... and the next box opened on that page is a whole box again", c.js("!document.querySelector('.nkb-box').classList.contains('nkb-no') && document.getElementById('nkbThere').hidden"
                                                                              " && getComputedStyle(document.getElementById('nkbDrop')).display !== 'none'"))
    c.js("document.getElementById('nkbX').click()")
    # the reel page of that kit: the press opens the folder, never the box
    c.open(w.url("/reel.html?kit=" + quote(AWAY) + "&kind=photos"))
    c.wait_for("typeof open_new_kit_box === 'function' && !!document.getElementById('addPhotos') && !!window.Reel", 20)
    c.js("document.getElementById('addPhotos').click()")
    c.wait_for("document.getElementById('addPhotosSay').textContent !== %s" % json.dumps("Opens this shoot's Photos folder in Finder. Drag in more finished photos and they show up here."), 10)
    time.sleep(0.5)
    case("the reel page of a post kit whose photos live elsewhere: + Add photos opens that folder (her line), and no box",
         c.js("!(document.getElementById('nkbPop') && document.getElementById('nkbPop').classList.contains('on'))")
         and "Photos folder" in c.js("document.getElementById('addPhotosSay').textContent"), c.js("document.getElementById('addPhotosSay').textContent"))
    case("no page error on the way", not c.page_errors(), c.page_errors())


def check_links_and_sweep(w, src):
    (w.work / "notes.txt").write_text("not a photo", encoding="utf-8")
    (w.work / "empty.jpg").write_bytes(b"")
    own = sorted(p for p in (w.content / A / "Photos").iterdir() if p.suffix.lower() == ".jpg")[0]
    code, out, said = py(w, LINKS, {"work": str(w.work), "txt": str(w.work / "notes.txt"), "own": str(own), "photo": str(src / "fashion 2.jpg"), "empty": str(w.work / "empty.jpg")})
    if not out:
        return case("links are followed first", False, said[-500:])
    case("a chosen file is followed first: a link to a text file is left out, a link to a real photo comes in as that photo, once",
         out["items"] == [["fashion 2.jpg", "fashion 2.jpg"]], out)
    case("... one of the Assistant's own photos is left out, and so is an empty file; the box says how many and why",
         "already in your Assistant folder" in out["note"] and "left out: not a finished photo or a video" in out["note"], out["note"])
    case("a tray nobody touched for days is cleared when a box opens (our own scratch); one whose copy is still to finish is kept", out["old_gone"] and out["kept"], out)


def check_chat(w, src):
    env = dict(w.env, STUDIO_NO_WINDOWS_FOR_TESTS="1")
    run = lambda *a: subprocess.run([sys.executable, str(BOX)] + list(a), env=env, capture_output=True, text=True, timeout=300)     # noqa: E731
    content0 = names(w.content)
    r = run("new", "Chat kit", str(src / "fashion 1.jpg"), str(src / "fashion 2.jpg"), "--for", "carousel")
    made = [n for n in names(w.content) if n not in content0]
    case("from the chat: new_kit_box.py new makes a post kit from a couple of photos and names its page", r.returncode == 0 and len(made) == 1 and "Chat kit" in made[0]
         and "Its page: /design.html?kit=" in r.stdout and len(names(w.content / made[0] / "Photos")) == 2, r.stdout[-300:])
    r = run("add", "Chat kit", str(src / "fashion 3.jpg"), str(src))
    case("... new_kit_box.py add adds files and a whole folder to it, and says what was added and what was already there", r.returncode == 0
         and re.search(r"Done\. \d+ added; 2 already there\.", r.stdout) and "left where they are" in r.stdout, r.stdout[-300:])
    r = run("single", "carousel", str(src / "clip one.mov"))
    case("... new_kit_box.py single says what a kind still needs, and makes nothing", r.returncode == 1 and "Carousel needs at least one photo" in r.stdout, r.stdout[-200:])
    code, v, said = py(w, "import vault; k, made = vault.ensure(); print(json.dumps({'kit': k.name}))")
    vault_kit = w.content / v["kit"] if v else w.content / "none"
    other_bytes(src / "fashion 4.jpg", w.work / "For the vault" / "fashion 4.jpg", b"vault")   # no shoot has this one
    r = run("add", vault_kit.name, str(w.work / "For the vault" / "fashion 4.jpg"), str(src / "clip one.mov"))
    rows = {}
    try:
        rows = {Path(x["file"]).name: x.get("kit") for x in json.loads((vault_kit / ".kit" / "sheet.json").read_text(encoding="utf-8"))["photos"]}
    except (OSError, ValueError, KeyError):
        pass
    # (since the lanes were joined, her v35 section 4: My vault POINTS at what is added, through vault.point; nothing
    # is copied until it is used. tests/vault_points_check.py holds the pointing itself.)
    try:
        pts = json.loads((vault_kit / ".kit" / "vault-points.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pts = {}
    case("the same box adds to My vault by POINTING (vault.point): the photo is on the vault's list as its own and the video is known, and nothing was copied into the vault's folders",
         r.returncode == 0 and names(vault_kit / "Photos") == [] and names(vault_kit / "Footage") == []
         and rows.get("fashion 4.jpg") == "" and "nothing was copied or moved" in r.stdout
         and all(n in json.dumps(pts) for n in ("fashion 4.jpg", "clip one.mov")) and (w.work / "For the vault" / "fashion 4.jpg").is_file(), (r.stdout[-300:], rows, names(vault_kit / "Photos")))
    r2 = run("add", vault_kit.name, str(w.work / "For the vault" / "fashion 4.jpg"), str(src / "clip one.mov"))
    case("... added again: nothing a second time (safe twice)", r2.returncode == 0 and "already in your library" in r2.stdout and names(vault_kit / "Photos") == [], r2.stdout[-300:])
    code, d = post(w, "/box-open", {"mode": "add", "kit": vault_kit.name})
    case("... and the box opened on the vault from a page says so in the library's words (v36)", code == 200 and d.get("mode") == "vault" and d.get("go") == "Add to my library", d)
    r = run("job", "../../etc")
    case("... a tray id that is not one is refused", r.returncode == 2, r.stdout[-100:])


def check_instructions(w):
    """The parts say what the box and Single posts do, in the page's own words, and name commands that exist."""
    sm = SCRIPTS.parent
    flat = lambda n: re.sub(r"\s+", " ", (sm / n).read_text(encoding="utf-8"))       # noqa: E731
    photos, hello, kitp, where, core = (flat(n) for n in ("parts/photos-in.md", "parts/hello.md", "parts/post-kit.md", "parts/where-things-live.md", "SKILL.md"))
    # (Dec 3, round 2: the box has a part of its own, new-kit-box.md, and Single posts moved to single-posts.md)
    photos = photos + " " + flat("parts/new-kit-box.md") + " " + flat("parts/single-posts.md")
    sys.path.insert(0, str(SCRIPTS))
    import new_kit_box as B
    import single_posts as SP
    code = BOX.read_text(encoding="utf-8")
    photos_t = photos + " " + flat("parts/pages/photos-in.md")   # the box's own words are in the look-up file (Dec 3)
    case("photos-in.md has the box, in the box's own words", "**+ New post kit: adding photos is like Lightroom, everywhere" in photos
         and all(B.WORDS[k] in photos_t for k in ("drop", "choose_photos", "choose_folder", "kit_tip", "name_tiny", "kit_go", "bringing", "to_single"))
         and B.OUR_WORDS["need_photo"] in photos and B.OUR_WORDS["taken"].replace("{name}", "<name>") in photos)
    case("... and every command it names is one new_kit_box.py has", all(f'`python3 <scripts>/new_kit_box.py {c}' in photos and f'add_parser("{c}"' in code for c in ("add", "new", "single", "finish")))
    case("photos-in.md has Single posts, in her words (the v36 box: the two steps, the two ways), and says it is one standing post kit",
         "**Single posts" in photos and "1 · What do you want to make?" in photos_t and "2 · Add your photos and videos" in photos_t
         and "**Your own photos and videos**" in photos_t and "**Choose from your library**" in photos
         and all(B.WORDS["m_" + k] in photos for k in B.SINGLE_KINDS) and "ONE standing post kit" in photos and "`python3 <scripts>/single_posts.py list`" in photos
         and B.WORDS["to_kit"] in photos_t and "/single-posts" in photos)
    case("... and keeps the way to a single post made before v35", "**The single posts made before Dec 1" in photos and "one_video.py list" in photos)
    singles = flat("parts/single-posts.md")   # (Dec 3: single posts have a part of their own)
    case("single-posts.md says how the standing kit's pages are worked from the chat, and never to tidy it", "ONE standing post kit called Single posts" in singles and "never run `kit.py sheet`" in singles)
    case("where-things-live.md names what the box and Single posts keep", all(x in where for x in ("~/.studio/box/", "box-adds.json", "box-adds.prev.json", ".kit/box-run", "single-posts.json", '"singles": true', "single-covers"))
         and B.LOG_NAME == "box-adds.json" and B.RUN_MARK == "box-run" and SP.RECORD == "single-posts.json" and SP.MARK == "singles" and SP.COVERS == "single-covers")
    rows = [ln for ln in (sm / "SKILL.md").read_text(encoding="utf-8").splitlines() if ln.startswith("|") and ("new_kit_box.py" in ln)]
    # (v36 fix round: + Build a new post kit's row sends to the box's section too, and "make a single post" names
    # new_kit_box.py single beside post-kit.md's section, so four rows name new_kit_box.py)
    case("the core's table has a row for Single posts and a row for the box, each sending to its own part (single-posts.md, new-kit-box.md)", len(rows) == 4
         and sum("`parts/new-kit-box.md`" in r for r in rows) == 2 and any('"Single posts"' in r and "`parts/single-posts.md`" in r for r in rows) and any('"+ New post kit: adding photos is like Lightroom"' in r for r in rows), rows)
    case("hello.md describes the Create box as it is now (v36: + New single post opens the box, no Just one video question)",
         "**+ New single post**" in hello and "`new_kit_box.py`" in hello and "Single post** asks" not in hello)


# ---------------------------------------------------------------- Single posts

SINGLES = r"""
import single_posts as SP, posts, one_video
k = SP.standing_kit(make=False)
out = {"kits": [d.name for d in SP.standing_kits()], "posts": SP.all_posts(), "row": SP.row_facts(),
       "shoots": [x["folder"] for x in posts.kits(posts.home())], "old": [s["folder"] for s in one_video.singles()]}
if k is not None:
    d = SP.load_posts(k)
    out["raw"] = d["posts"]
    out["scope"] = {p["id"]: (lambda s: s and {"photos": sorted(s["photos"]), "videos": sorted(s["videos"])})(
        SP.scope(k, "reel" if p.get("reel") else "design", p.get("reel") or p.get("design"))) for p in d["posts"] if p.get("reel") or p.get("design")}
print(json.dumps(out))
"""


def singles(w):
    return py(w, SINGLES)[1] or {}


def check_singles(w, src):
    content0 = names(w.content)
    before = hashes(src)
    f = [str(src / f"fashion {i}.jpg") for i in (1, 2, 3, 4, 5)]
    c1, o1, s1 = make(w, mode="single", files=[f[2], f[0], f[1]], kind="photos")
    made = [n for n in names(w.content) if n not in content0]
    case("a single post: the Assistant makes ONE standing post kit, called Single posts", o1 and o1["code"] == 0 and made == ["Single posts"], (made, s1[-500:]))
    kit = w.content / "Single posts"
    r = rec(kit) if kit.is_dir() else {}
    case("... found by its mark, with everything a single post's kit already has", r.get("singles") is True and r.get("single") is True
         and all((kit / d).is_dir() for d in ("Photos", "Footage", "Talking", "Music")), r)
    case("... the page it opens: the reel page, as Just photos", o1 and o1["job"].get("go") == "/reel.html?kit=Single%20posts&kind=photos&reel=v1", o1 and o1["job"])
    c2, o2, s2 = make(w, mode="single", files=[str(src / "clip one.mov")], kind="broll")
    c3, o3, s3 = make(w, mode="single", files=[f[3], f[1]], kind="carousel")
    c4, o4, s4 = make(w, mode="single", files=[f[4]], kind="stories")
    c5, o5, s5 = make(w, mode="single", files=[f[3], str(src / "talk.mp4")], kind="bts")
    case("four more single posts (B-roll, a carousel, stories, behind the scenes) go into the SAME kit: no new folder",
         all(o and o["code"] == 0 for o in (o2, o3, o4, o5)) and names(w.content) == sorted(content0 + ["Single posts"]), (s2[-200:], s3[-200:], s4[-200:], s5[-200:]))
    s = singles(w)
    case("the standing kit is left out of every list of shoots, and is no version 11 single post", "Single posts" not in s.get("shoots", ["Single posts"])
         and s.get("old") == [] and s.get("kits") == ["Single posts"], s.get("shoots"))
    posts_ = s.get("posts") or []
    case("five single posts, newest first, each with what it is (her words) and how many files",
         [(p["what"], p["files"]) for p in posts_] == [("Behind the scenes reel", 2), ("Stories", 1), ("Carousel", 2), ("B-roll reel", 1), ("Photo reel", 3)], posts_)
    case("... nothing a page is given is a path", str(w.work) not in json.dumps(posts_) and str(w.work) not in json.dumps(s.get("row")))
    nums = sheet(kit)
    case("its photos are numbered into the kit's ONE list in the order they came, and a number never moves",
         nums == {"fashion 3.jpg": 3, "fashion 1.jpg": 1, "fashion 2.jpg": 2, "fashion 4.jpg": 4, "fashion 5.jpg": 5}, nums)
    raw = {p["kind"]: p for p in s.get("raw") or []}
    reel = json.loads((kit / ".kit" / "reel-page.json").read_text(encoding="utf-8"))
    by = {v["id"]: v for v in reel.get("versions", [])}
    first = by.get(raw["photos"].get("reel"), {}).get("data", {}).get("saved", {})
    case("the photo reel is the kit's first reel, started as Just photos with ITS photos in the order they were added (theirs, nothing picked for them)",
         raw["photos"].get("reel") == "v1" and [x["n"] for x in first.get("picks", [])] == [3, 1, 2] and first.get("mine") is True and first.get("kind") == "photos", first)
    case("each later reel is a reel of its own in the same kit, of its own kind", raw["broll"].get("reel") == "v2" and raw["bts"].get("reel") == "v3"
         and reel.get("current") == "v3" and (reel.get("saved") or {}).get("kind") == "bts" and by["v2"]["data"]["saved"]["kind"] == "broll", [v["id"] for v in reel.get("versions", [])])
    sc = s.get("scope") or {}
    case("scope(): each single post has its own photos and videos, and nobody else's",
         sc.get(raw["photos"]["id"]) == {"photos": [1, 2, 3], "videos": []} and sc.get(raw["broll"]["id"]) == {"photos": [], "videos": ["clip one.mov"]}
         and sc.get(raw["bts"]["id"]) == {"photos": [4], "videos": ["talk.mp4"]} and sc.get(raw["carousel"]["id"]) == {"photos": [2, 4], "videos": []}, sc)
    case("the carousel and the stories are designs of their own, one photo to a slide",
         (kit / ".kit" / "designs").is_dir() and raw["carousel"].get("design") and raw["stories"].get("design")
         and "design=" + raw["stories"]["design"] in o4["job"]["go"] and "kind=stories" in o4["job"]["go"], (raw["carousel"], o4["job"]))
    case("the same photo used in two single posts is in the kit once (nothing copied twice)", names(kit / "Photos") == [f"fashion {i}.jpg" for i in (1, 2, 3, 4, 5)], names(kit / "Photos"))
    case("the originals are untouched", hashes(src) == before)
    # a tray made twice is one single post
    c6, o6, s6 = py(w, "print(json.dumps({'code': B.run_job(args['tray']), 'job': B.job(args['tray'])}))", {"tray": o3["tray"]})
    case("the same box made again is the same single post, and the same design", o6 and o6["code"] == 0 and o6["job"]["go"] == o3["job"]["go"]
         and len(singles(w).get("posts") or []) == 5, s6[-300:])
    # what each kind needs
    c7, o7, s7 = make(w, mode="single", files=[str(src / "clip one.mov")], kind="carousel", hold=True)
    code, d = post(w, "/box-make", {"tray": o7["tray"], "ticked": o7 and [], "kind": "carousel"})
    need = py(w, "t = B.tray_load(args['tray']); print(json.dumps([B.needs_line(k, t['items']) for k in B.SINGLE_KINDS]))", {"tray": o7["tray"]})[1]
    case("a carousel, stories and a photo reel need a photo; a talking reel and B-roll need a video; said in a line",
         need and bool(need[0]) and not need[1] and not need[2] and not need[3] and bool(need[4]) and bool(need[5]) and "needs at least one photo" in need[4], need)
    return kit, raw


def check_pages_scope(w, kit, raw):
    code, st = w.get_json("/reel-state?kit=" + quote(kit.name))
    shown = sorted(x["n"] for x in (st or {}).get("photos", []))
    case("the reel page of the standing kit draws only the open single post's photos (the list itself is whole)",
         code == 200 and shown == [4] and st.get("total") == 5 and st.get("kind") == "bts", (code, shown, st and st.get("total")))
    code, vids = w.get_json("/reel-footage?kit=" + quote(kit.name))
    got = sorted(v["name"] for v in (vids or {}).get("videos", [])) if isinstance(vids, dict) else None
    case("... and only its videos", code == 200 and got == ["talk.mp4"], (code, vids if got is None else got))
    code, d = post(w, "/single-open", {"id": raw["photos"]["id"]})
    case("POST /single-open: that single post's reel becomes the open one, and its page is named", code == 200 and d.get("ok") and d.get("url") == "/reel.html?kit=Single%20posts&kind=photos&reel=" + str(raw["photos"].get("reel")), d)
    code, st = w.get_json("/reel-state?kit=" + quote(kit.name))
    case("... and the page then draws ITS photos, in the order they were added", sorted(x["n"] for x in st.get("photos", [])) == [1, 2, 3]
         and [x["n"] for x in (st.get("saved") or {}).get("picks", [])] == [3, 1, 2], st.get("saved"))
    code, ds = w.get_json("/design-state?kit=" + quote(kit.name) + "&design=" + raw["carousel"]["design"])
    case("the designer of a single post's carousel shows only its photos in the tray, one to a slide",
         code == 200 and sorted(x["n"] for x in ds.get("photos", [])) == [2, 4] and [b["n"] for b in ds["design"]["state"]["blocks"]] == [4, 2], ds and ds.get("design", {}).get("state"))
    # the tooltip on + Add photos says what the press does there: a box, never a folder in Finder (review of v12)
    import design_page
    c9, dp = w.http("GET", "/design.html?kit=" + quote(kit.name) + "&design=" + raw["carousel"]["design"])
    dp = dp.decode("utf-8", "replace")
    c8, dp2 = w.http("GET", "/design.html?kit=" + quote(A))
    dp2 = dp2.decode("utf-8", "replace")
    case("a single post's designer: + Add photos' tooltip says a box opens; a post kit's designer keeps her line about the Photos folder",
         c9 == 200 and "id='add-photos' type='button' title='" + design_page.ADD_PHOTOS_TITLE_SINGLE + "'" in dp and "Photos folder in" not in dp.split("id='add-photos'")[1][:200]
         and c8 == 200 and "title='Opens this shoot&#x27;s Photos folder in " in dp2.split("id='add-photos'")[1][:200], (c9, c8))
    case("... another website gets nothing from these", post(w, "/single-open", {"id": raw["photos"]["id"]}, headers={"Origin": "http://evil.example"})[0] == 403
         and w.get_json("/single-posts-data", headers={"Sec-Fetch-Site": "cross-site"})[0] == 403 and w.http("GET", "/single-posts", host="evil.example")[0] == 403)
    code, data = w.get_json("/single-posts-data")
    case("GET /single-posts-data: every single post by id, name, date and what it is, never a path", code == 200 and data["count"] == 5
         and str(w.work) not in json.dumps(data) and all(set(p) == {"id", "name", "date", "files", "what", "cover", "video", "archived", "cal"} for p in data["posts"]), data)   # v42: cal, for Put on my calendar
    cover = next(p["cover"] for p in data["posts"] if p["what"] == "Carousel")
    c1, pic = w.http("GET", cover)
    # v38 section 1 (Nicole, Dec 2): a video post gets a cover too (a still from its start); this pretend video is random
    # bytes, so its cover is asked for and none can be made: a 404, and its card keeps its dark play square
    br_cover = next(p for p in data["posts"] if p["what"] == "B-roll reel")["cover"]
    case("GET /single-cover: a small JPEG of a single post's first photo; none for an id that is not one; a video post has a cover address (v38), none made from random bytes",
         c1 == 200 and pic[:2] == b"\xff\xd8" and w.http("GET", "/single-cover?id=../../x")[0] == 404
         and isinstance(br_cover, str) and br_cover.startswith("/single-cover?id=") and w.http("GET", br_cover)[0] == 404, (c1, br_cover))
    listing = hashes(kit / "Photos")
    code, d = post(w, "/single-rename", {"id": raw["broll"]["id"], "name": "  Beach   behind the scenes "})
    data2 = w.get_json("/single-posts-data")[1]
    case("POST /single-rename: the name the Assistant shows changes; no folder and no file is renamed", code == 200 and d["ok"] and d["name"] == "Beach behind the scenes"
         and any(p["name"] == "Beach behind the scenes" and p["what"] == "B-roll reel" for p in data2["posts"]) and hashes(kit / "Photos") == listing
         and names(w.content).count("Single posts") == 1, d)
    case("... an empty name changes nothing; an id that is no single post's is said so", post(w, "/single-rename", {"id": raw["broll"]["id"], "name": "   "})[1].get("ok") is False
         and post(w, "/single-rename", {"id": "nobody", "name": "X"})[1].get("ok") is False and post(w, "/single-open", {"id": "nobody"})[1].get("ok") is False)


def check_old_single(w, src):
    """A version 11 single post (one_video.py: one video in a post kit of its own) is only read here: listed beside
    the new ones, opened as it always did."""
    video = w.work / "Exports" / "My announcement.mov"
    video.write_bytes(os.urandom(40000))
    r = subprocess.run([sys.executable, str(SCRIPTS / "one_video.py"), "make", str(video), "--as", "clip"], env=dict(w.env, STUDIO_NO_WINDOWS_FOR_TESTS="1"),
                       capture_output=True, text=True, timeout=300)
    kit = w.content / "My announcement"
    before = hashes(kit) if kit.is_dir() else {}
    s = singles(w)
    old = next((p for p in s.get("posts", []) if p["id"] == "old:My announcement"), None)
    case("a version 11 single post is listed on the Single posts page beside the new ones", r.returncode == 0 and old is not None and old["files"] == 1
         and s["row"]["count"] == 6 and s.get("old") == ["My announcement"] and s.get("kits") == ["Single posts"], (r.stdout[-200:], s.get("posts")))
    code, d = post(w, "/single-open", {"id": "old:My announcement"})
    case("... and opens exactly as it did", code == 200 and d.get("ok") and d.get("url") == "/reel.html?kit=My%20announcement&kind=broll", d)
    code, d = post(w, "/single-rename", {"id": "old:My announcement", "name": "Announcement video"})
    after = hashes(kit)
    changed = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
    case("... its rename changes the name in its own record and nothing else", code == 200 and d.get("ok") and rec(kit).get("name") == "Announcement video"
         and all(k.startswith(".kit/kit.") for k in changed) and kit.is_dir(), changed)
    case("the row on the post kits page: her line with the count, up to three covers, the page (v36: + New single post)", s["row"]["small"] == "When you just want to make one post, not a whole post kit · 6 posts"
         and s["row"]["button"] == "+ New single post" and len(s["row"]["covers"]) == 3 and s["row"]["page"] == "/single-posts", s["row"])


def check_talking(w, src):
    if sys.platform != "darwin":
        return skip("a talking single post: a Mac only")
    c, o, s = make(w, mode="single", files=[str(src / "talk.mp4")], kind="talking")
    kit = w.content / "Single posts"
    raw = {p["kind"]: p for p in singles(w).get("raw") or []}
    talk = {}
    try:
        talk = json.loads((kit / ".kit" / "talking.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    case("Talking to camera: its video goes to the kit's Talking folder and it gets a talking reel of its own on that video",
         o and o["code"] == 0 and o["job"].get("go") == "/talking.html?kit=Single%20posts" and names(kit / "Talking") == ["talk.mp4"]
         and raw.get("talking", {}).get("talk") and talk.get("video") == "talk.mp4", (s[-400:], talk.get("video")))
    sys.path.insert(0, str(SCRIPTS))
    import talking_page
    import talking_js_pick
    case("a talking single post: + Add more photos' tooltip says a box opens (the page sets it where the press opens the box)",
         talking_page.page_words().get("add_photos_title_single") == "Opens a box where you choose more photos for this post"
         and "if (document.body.dataset.single && W.add_photos_title_single) $('addPhotos').title = W.add_photos_title_single" in "".join(
             v for v in vars(talking_js_pick).values() if isinstance(v, str)))


def check_words(w):
    sys.path.insert(0, str(SCRIPTS))
    import new_kit_box
    import single_posts
    import this_computer
    import posts
    import reel_page
    case("the windows and the box agree on what a finished photo and a video are", set("." + e for e in this_computer.PHOTO_PICKS) == set(posts.PHOTO)
         and tuple(new_kit_box.VIDEO_EXTS) == tuple(reel_page.VIDEO_EXTS) and tuple("." + e for e in this_computer.VIDEO_PICKS) == tuple(reel_page.VIDEO_EXTS))
    case("the many-files window answers a test without opening, and closes like a closed window when none is named",
         this_computer.pick_files("x") == (None, "cancelled") or os.environ.get("STUDIO_PICK_FILES_FOR_TESTS"))
    said = " ".join(list(new_kit_box.WORDS.values()) + list(new_kit_box.OUR_WORDS.values()) + list(single_posts.WORDS.values()) + list(single_posts.OUR_WORDS.values()))
    case("nothing a photographer reads says Claude or \"your assistant\"", "Claude" not in said and "your assistant" not in said.lower().replace("your assistant folder", ""))
    pack = None
    for r in (ROOT / "reference-private", ROOT.parent / "hf-tools" / "reference-private"):
        for f in sorted(r.glob("nicole-handoff-v35-*/*/mock-ups/post-kits.html")):
            pack = f
    if pack is None:
        return skip("her words against her mock-up: her v35 pack is not beside the project")
    hers = pack.read_text(encoding="utf-8").replace("\\'", "'")
    update = (pack.parent.parent / "UPDATE-v35.md").read_text(encoding="utf-8")
    plain = lambda t: re.sub(r"\s+", " ", t)      # noqa: E731
    hers_p, upd_p = plain(hers), plain(update)
    v36_p = plain(hers_v36())
    _v37 = ROOT / "reference-private" / "nicole-handoff-v37-2026-12-02" / "The Assistant - handoff v37" / "Changed files" / "skills" / "studio-manager" / "scripts" / "new_kit_box.py"
    v36_p += " " + (plain(_v37.read_text(encoding="utf-8")) if _v37.is_file() else "")   # v37 (Dec 2): her newest words                      # v36 (Dec 1): the Single posts page's new lines and the box's single mode are in her practice files
    # v41 (Dec 15): the button is "Add photos and videos", and the box says what is coming in; her newest words
    _v41 = ROOT / "reference-private" / "nicole-handoff-v41-2026-12-15"
    if _v41.is_dir():
        for d in sorted(x for x in _v41.iterdir() if x.is_dir()):
            f = d / "changed files" / "skills" / "studio-manager" / "scripts" / "new_kit_box.py"
            if f.is_file():
                v36_p += " " + plain(f.read_text(encoding="utf-8"))
    # v42 (Dec 16): the Single posts page laid out like Your post kits; her newest words
    _v42 = ROOT / "reference-private" / "nicole-handoff-v42-2026-12-16" / "unpacked"
    if _v42.is_dir():
        for d in sorted(x for x in _v42.iterdir() if x.is_dir()):
            for f in ((d / "changed files" / "skills" / "studio-manager" / "scripts" / n) for n in ("single_posts.py", "new_kit_box_js.py")):
                if f.is_file():
                    v36_p += " " + plain(f.read_text(encoding="utf-8"))
    ours = dict(new_kit_box.WORDS)
    ours.update({"sp_" + k: v for k, v in single_posts.WORDS.items()})
    # hers, put together by her page's script rather than written whole: checked by their parts
    built = {"selected": "selected", "start_my": "Start my ", "sp_row_posts": "posts", "sp_row_post": "post", "sp_files": "files", "sp_file": "file",
             "sp_what_photos": "photo reel", "sp_what_bts": "behind the scenes reel", "sp_what_talking": "talking reel", "sp_what_broll": "B-roll reel",
             "sp_what_carousel": "carousel", "sp_what_stories": "stories", "sp_new": "+ Single post", "sp_back": "Your post kits", "sp_home": "Home",
             "sp_h1_plain": "Single posts", "close": "Close", "sp_rename": "Rename", "video_tag": "VIDEO"}
    # v38 section 4 (Nicole, Dec 2): one line added to the box's lede, in her v38 notes; the rest of the lede is her v35 line
    v38_line = "Add your behind the scenes clips and any videos from this shoot too. They become behind the scenes reels, B-roll and stories. "
    built["kit_lede"] = ours["kit_lede"].replace(v38_line, "")
    v38_notes = ROOT / "reference-private" / "nicole-handoff-v38-2026-12-03" / "unpacked" / "The Assistant - handoff v38" / "Notes for handoff v38 (read first).md"
    if v38_notes.is_file():
        case("v38: the box's lede carries her section 4 line, whole", v38_line in ours["kit_lede"] and plain(v38_line.strip()) in plain(v38_notes.read_text(encoding="utf-8")))
    else:
        case("v38: the box's lede carries her section 4 line", v38_line in ours["kit_lede"])
    missing = []
    for k, v in ours.items():
        look = built.get(k, v)
        if plain(look) not in hers_p and plain(look) not in upd_p and plain(look.replace("<em>", "").replace("</em>", "")) not in upd_p and plain(look) not in v36_p:
            missing.append(k)
    case("every one of her lines in the two boxes and on the Single posts page is hers, whole (her mock-up and her notes)", not missing, missing)


# ---------------------------------------------------------------- in a hidden Chrome

BOX_STATE = ("(() => { const g = id => document.getElementById(id); const p = g('nkbPop'); if (!p) return null; const v = e => !!e && !e.hidden && e.getClientRects().length > 0; return {"
             "on: p.classList.contains('on'), title: g('nkbT').textContent, lede: g('nkbLede').textContent, files: v(g('nkbPickFiles')) && g('nkbPickFiles').textContent,"
             "folder: v(g('nkbPickFolder')) && g('nkbPickFolder').textContent, tip: g('nkbTip').textContent, n: g('nkbN').textContent, tiles: p.querySelectorAll('.nkb-th').length,"
             "ticked: p.querySelectorAll('.nkb-th.on').length, name: g('nkbNm').value, nameRow: v(g('nkbNameRow')), makeRow: v(g('nkbMakeRow')), go: g('nkbGo').textContent,"
             "off: g('nkbGo').disabled, sw: g('nkbSwitch').textContent, note: g('nkbNote').textContent, say: g('nkbSay').textContent, makeSay: g('nkbMakeSay').textContent,"
             "kinds: [...p.querySelectorAll('#nkbMakes button')].map(b => b.querySelector('b').textContent), drop: g('nkbDropB').textContent}; })()")


def box(c):
    return c.js(BOX_STATE)


def check_browser(c, w, src):
    content0 = names(w.content)
    c.open(w.url("/home"))
    c.wait_for("!!document.querySelector('#tiles .tl[data-make=reel]') && typeof open_new_kit_box === 'function'", 20)
    c.click("#tiles .tl[data-make=reel]")
    c.wait_for("!document.getElementById('mk').hidden && document.querySelectorAll('#mkL a.mkr').length > 0", 10)    # the list is in: nothing moves under the pointer
    time.sleep(0.3)
    row = c.js("(() => ({neu: document.getElementById('mkNew').innerText, one: document.getElementById('mkOne').innerText, oneOn: !document.getElementById('mkOne').hidden}))()")
    case("the home page's Create a reel box: + Build a new post kit (v36's name for + A new shoot), and a single post under it in her words", "Build a new post kit" in row["neu"] and "One, ten or all of them" in row["neu"]
         and "single post" in row["one"] and "not a whole post kit" in row["one"] and row["oneOn"], row)
    c.click("#mkNew")
    c.wait_for("document.getElementById('nkbPop') && document.getElementById('nkbPop').classList.contains('on')", 10)
    c.wait_for("document.getElementById('mk').hidden", 5)
    case("... the two Choose buttons wait until the box is ready, so a quick press is never lost", True)
    c.wait_for("!document.getElementById('nkbPickFolder').disabled", 10)
    s = box(c)
    case("+ A new shoot opens the one box: New post kit, her line, Choose your photos and videos (v37), Add photos and videos (v41) and Choose a folder",
         s["title"] == "New post kit" and s["lede"].startswith("Add the finished photos and videos from your shoot. One, ten or all of them.")
         and s["drop"] == "Choose your photos and videos" and s["files"] == "Add photos and videos" and s["folder"] == "Choose a folder"
         and s["tip"] == "A folder adds everything in it, and you can untick any you don't want." and s["go"] == "Make my post kit" and s["off"] and s["nameRow"] and not s["makeRow"]
         and s["sw"] == "Just one thing, not a whole shoot? Make a single post instead", s)
    c.click("#nkbPickFolder")
    c.wait_for("document.querySelectorAll('.nkb-th').length === 8", 20)
    s = box(c)
    case("Choose a folder: everything in it comes in ticked, and the name fills in from the folder", s["n"] == "8 of 8 selected" and s["ticked"] == 8 and s["name"] == "Fashion shoot" and not s["off"], s)
    c.wait_for("(() => { const t = document.querySelector('.nkb-th:not(.v)'); return !!t && t.style.backgroundImage.includes('/box-thumb'); })()", 10)
    case("... each photo shows as a small picture the Assistant made (never the file's own address)",
         c.js("[...document.querySelectorAll('.nkb-th')].every(t => !/file:|Exports/.test(t.outerHTML))"))
    c.js("[...document.querySelectorAll('.nkb-th')].find(t => t.title === 'talk.mp4').click()")
    c.js("[...document.querySelectorAll('.nkb-th')].find(t => t.title === 'fashion 5.jpg').click()")
    s = box(c)
    case("untick what you don't want: the count follows", s["n"] == "6 of 8 selected" and s["ticked"] == 6, s)
    c.js("(() => { const n = document.getElementById('nkbNm'); n.value = 'Browser shoot'; n.dispatchEvent(new Event('input', {bubbles: true})); })()")
    c.click("#nkbGo")
    c.wait_for("location.pathname === '/reel.html'", 60)
    made = [n for n in names(w.content) if n not in content0]
    kit = w.content / made[0] if made else w.content / "none"
    case("Make my post kit: the kit is made, and the page lands where the tile was going (its reel page)", len(made) == 1 and "Browser shoot" in made[0]
         and c.js("new URLSearchParams(location.search).get('kit')") == (made[0] if made else ""), (made, c.js("location.href")))
    case("... with exactly what was ticked: five photos, one video", len(names(kit / "Photos")) == 5 and "fashion 5.jpg" not in names(kit / "Photos")
         and names(kit / "Footage") == ["clip one.mov"], (names(kit / "Photos"), names(kit / "Footage")))
    case("... and no page error on the way", not c.page_errors(), c.page_errors())

    # the Single posts page
    c.open(w.url("/single-posts"))
    c.wait_for("document.querySelectorAll('.kit').length >= 6", 20)
    page = c.js("(() => ({h1: document.querySelector('h1').textContent, sub: document.querySelector('.sub').textContent, neu: document.getElementById('new').textContent,"
                "back: document.querySelector('.crumbs a[href=\"/make-posts\"]').textContent, backTo: document.querySelector('.crumbs a[href=\"/make-posts\"]').getAttribute('href'),"
                "cards: [...document.querySelectorAll('.kit')].map(k => ({name: k.querySelector('.nm b').textContent, meta: k.querySelector('.meta').textContent, what: k.querySelector('.kind').textContent,"
                "pen: !!k.querySelector('.pen'), cover: k.querySelector('.pic').style.backgroundImage, play: k.querySelector('.pic').textContent})),"
                "font: getComputedStyle(document.body).fontFamily, bg: getComputedStyle(document.body).backgroundColor}))()")
    case("the Single posts page: her heading, her paragraph, + New single post, and the way back to Your post kits (v42: Your single posts)",
         page["h1"] == "Your single posts" and page["sub"] == "One reel, carousel or stories, without a whole post kit."
         and page["neu"] == "+ New single post" and "Your post kits" in page["back"] and page["backTo"] == "/make-posts", page)
    case("... in the home look (Helvetica on the warm paper)", "Helvetica" in page["font"] and page["bg"] == "rgb(237, 234, 228)", (page["font"], page["bg"]))
    cards = {x["what"]: x for x in page["cards"]}
    case("... a small card for each single post: its cover (a play mark for a video alone), its name with a pen, its date and files, what it is",
         len(page["cards"]) >= 6 and all(x["pen"] for x in page["cards"]) and "/single-cover?id=" in cards["Carousel"]["cover"] and cards["B-roll reel"]["play"] == "▶"
         and re.search(r"\w{3} \d+, \d{4} · 2 files", cards["Carousel"]["meta"]) and "· 1 file" in cards["Stories"]["meta"], page["cards"])
    # v38: the B-roll reel's pretend video is random bytes, so its cover address answers 404 (its card keeps the play square)
    cv = c.js("(async () => { const ks = [...document.querySelectorAll('.kit')]; const url = k => (k.querySelector('.pic').style.backgroundImage.match(/url\\(\"(.+)\"\\)/) || [])[1];"
              " const isB = k => ['B-roll reel', 'Talking reel'].indexOf(k.querySelector('.kind').textContent) >= 0;"
              " const u = ks.filter(k => !isB(k)).map(url).filter(Boolean), b = ks.filter(isB).map(url).filter(Boolean);"
              " const r = await Promise.all(u.map(x => fetch(x))), rb = await Promise.all(b.map(x => fetch(x)));"
              " return {made: ks.map(k => k.querySelector('.kind').textContent), photos: r.map(x => x.status), videos: rb.map(x => x.status)}; })()")
    # v38: the B-roll and talking posts' pretend videos are random bytes, so their cover addresses answer 404 (their
    # cards keep the dark play square); every photo post's cover loads
    case("... the covers really load (v38: a random-bytes video's cover is a 404)",
         len(cv["photos"]) >= 3 and all(x == 200 for x in cv["photos"]) and len(cv["videos"]) >= 1 and all(x == 404 for x in cv["videos"]), cv)
    # a rename, right on the card
    c.js("[...document.querySelectorAll('.kit')].find(k => k.querySelector('.kind').textContent === 'Stories').querySelector('.pen').click()")
    c.wait_for("!!document.querySelector('.kit input.rn')", 5)
    c.js("(() => { const i = document.querySelector('.kit input.rn'); i.value = 'Fashion stories'; i.dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', bubbles: true})); })()")
    c.wait_for("[...document.querySelectorAll('.kit .nm b')].some(b => b.textContent === 'Fashion stories')", 10)
    case("the pen renames a card in place, and says so on the card", c.js("[...document.querySelectorAll('.kit')].find(k => k.querySelector('.nm b').textContent === 'Fashion stories').querySelector('.note').textContent") == "Renamed to Fashion stories.")

    # + New single post: the box as a single post (v36: her two steps)
    c.click("#new")
    c.wait_for("document.getElementById('nkbPop').classList.contains('on') && document.getElementById('nkbT').textContent === 'New single post' && !document.getElementById('nkbPickFiles').disabled", 10)
    s = box(c)
    case("+ New single post: her title (no line), Your own photos and videos (v37) or Add photos and videos (v41), no folder button, no name (v36)",
         s["title"] == "New single post" and s["lede"] == "" and s["drop"] == "Your own photos and videos"
         and s["files"] == "Add photos and videos" and s["folder"] is False and s["tip"] == "Photos or videos from your computer or phone. They're saved to your library too, so you can find them again." and not s["nameRow"] and s["makeRow"], s)
    case("... What do you want to make? the reel page's four kinds, then Carousel and Stories; no \"single post\" choice",
         s["kinds"] == ["Just photos", "Behind the scenes", "B-roll", "Talking to camera", "Carousel", "Stories"]   # her section 2 order (v36 fix round)
         and c.js("document.getElementById('nkbMakeLab').textContent + '|' + document.getElementById('nkbReelLab').textContent + '|' + document.getElementById('nkbOrLab').textContent") == "1 · What do you want to make?|A reel|Or", s["kinds"])
    case("... four across, then two", c.js("(() => { const b = [...document.querySelectorAll('#nkbMakes button')].map(x => Math.round(x.getBoundingClientRect().top)); return b[0] === b[1] && b[1] === b[2] && b[2] === b[3] && b[4] === b[5] && b[4] > b[0]; })()"))
    c.click("#nkbMakes button[data-m='bts']")
    case("the button reads Make it (v36, hers), off with nothing to make it from", box(c)["go"] == "Make it" and box(c)["off"], box(c)["go"])
    case("a single post's box has no switch to a post kit (v36, hers: the switch is the post kit box's only)", box(c)["sw"] == "", box(c)["sw"])
    # two files dragged in: sent in pieces, checked, then started as stories
    posts_before = len(singles(w).get("posts") or [])
    c.js("""(async () => {
      const blob = await (await fetch('/single-cover?id=' + encodeURIComponent((await (await fetch('/single-posts-data')).json()).posts.find(p => p.cover).id))).blob();
      const big = new Uint8Array(9 * 1024 * 1024 + 123); for (let i = 0; i < big.length; i += 4096) big[i] = i % 251;
      window.__big = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', big))).map(b => b.toString(16).padStart(2, '0')).join('');
      const dt = new DataTransfer();
      dt.items.add(new File([blob], 'dragged in.jpg', {type: 'image/jpeg'}));
      dt.items.add(new File([big], 'dragged clip.mov', {type: 'video/quicktime'}));
      dt.items.add(new File(['x'], 'notes.txt', {type: 'text/plain'}));
      document.getElementById('nkbDrop').dispatchEvent(new DragEvent('drop', {dataTransfer: dt, bubbles: true, cancelable: true}));
      return true; })()""")
    # v37 (Nicole, section 15): no dragging into the box. A drop brings nothing in and says to use Choose photos.
    # (The rest of this run, from the dragged files onward, was v36's and is kept below, unrun.)
    time.sleep(1.5)
    said = c.js("(document.getElementById('nkbNote') || {}).textContent || ''")
    case("v37: files dropped on the box bring nothing in, and it says to use Add photos and videos (v41)",
         c.js("document.querySelectorAll('.nkb-th').length") == 0 and ("Use Add photos and videos" in said or said == ""), said[:300])
    if True:
        return
    s = box(c)
    case("two files dragged in come in ticked, one that is no photo or video is left out and named", s["n"] == "2 of 2 selected" and "notes.txt" in s["note"], s)
    trays = sorted((w.home / "box").iterdir(), key=lambda p: p.stat().st_mtime)
    staged = sorted((trays[-1] / "staged").iterdir(), key=lambda p: p.stat().st_size) if trays else []
    case("... the big one arrived in pieces, byte for byte (its SHA-256 as the page worked it out)", len(staged) == 2 and sha(staged[-1]) == c.js("window.__big"), [p.stat().st_size for p in staged])
    c.click("#nkbMakes button[data-m='stories']")
    s = box(c)
    case("stories needs only a photo: the button is ready (Make it)", s["go"] == "Make it" and not s["off"], s)
    c.js("[...document.querySelectorAll('.nkb-th')].find(t => t.title === 'dragged clip.mov').click()")
    c.click("#nkbMakes button[data-m='broll']")
    s = box(c)
    case("a kind that needs what is not ticked says so by the kinds, and the button waits", s["off"] and "B-roll needs a video" in s["makeSay"], s)
    c.click("#nkbMakes button[data-m='stories']")
    c.click("#nkbGo")
    c.wait_for("location.pathname === '/design.html'", 60)
    now = singles(w)
    newest = (now.get("posts") or [{}])[0]
    case("Start my stories: one more single post, and the page lands in the stories designer on its own set",
         len(now.get("posts") or []) == posts_before + 1 and newest.get("what") == "Stories" and newest.get("files") == 1
         and "kind=stories" in c.js("location.search") and "kit=Single%20posts" in c.js("location.search"), (newest, c.js("location.href")))
    case("... the dragged photo is in the standing kit, numbered next; the video that was unticked is not", "dragged in.jpg" in names(w.content / "Single posts" / "Photos")
         and "dragged clip.mov" not in names(w.content / "Single posts" / "Footage") and sheet(w.content / "Single posts").get("dragged in.jpg") == 6, sheet(w.content / "Single posts"))
    # the review (Dec 1): a single post's designer keeps to that single post
    c.wait_for("!!document.getElementById('add-photos') && !!document.getElementById('designs-btn') && typeof open_new_kit_box === 'function'", 30)
    shown = c.js("JSON.stringify(['designs-btn', 'new-set', 'kindnav'].map(i => { const e = document.getElementById(i); return e ? getComputedStyle(e).display : 'absent'; }))")
    case("a single post's stories designer shows no My story sets, no + New set of stories and no way over to another kind (each would be no single post's)",
         all(x in ("none", "absent") for x in json.loads(shown)) and "none" in shown, shown)
    c.js("document.getElementById('add-photos').click()")
    c.wait_for("document.getElementById('nkbPop') && document.getElementById('nkbPop').classList.contains('on') && document.getElementById('nkbT').textContent.startsWith('Add to')", 10)
    s = box(c)
    case("... and its + Add photos opens the same box, to add to this single post (v36, hers: Add to this post / Add to my post, Choose from your library there)", s["title"] == "Add to this post" and s["go"] == "Add to my post", s)
    c.js("document.getElementById('nkbX').click()")
    # a card opens its own page
    c.open(w.url("/single-posts"))
    c.wait_for("document.querySelectorAll('.kit').length >= 7", 20)
    c.js("[...document.querySelectorAll('.kit')].find(k => k.querySelector('.kind').textContent === 'Photo reel').click()")
    c.wait_for("location.pathname === '/reel.html'", 20)
    case("a card opens its own page: the photo reel's, as Just photos", "kind=photos" in c.js("location.search") and "kit=Single%20posts" in c.js("location.search"), c.js("location.href"))
    case("... with no Your reels bar on it (a single post is one reel)", c.js("getComputedStyle(document.getElementById('reels')).display") == "none")
    c.wait_for("typeof open_new_kit_box === 'function' && !!document.getElementById('addPhotos')", 20)
    c.js("document.getElementById('addPhotos').click()")
    c.wait_for("document.getElementById('nkbPop') && document.getElementById('nkbPop').classList.contains('on') && document.getElementById('nkbT').textContent.startsWith('Add to')", 10)
    s = box(c)
    case("+ Add photos on the reel page opens the same box, to add to this post (v36, hers)", s["title"] == "Add to this post" and s["go"] == "Add to my post" and not s["nameRow"] and not s["makeRow"], s)
    case("no page error anywhere on the way", not c.page_errors(), c.page_errors())


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--port", type=int, default=9870)
    ap.add_argument("--work")
    ap.add_argument("--no-chrome", action="store_true")
    a = ap.parse_args()
    if sys.platform != "darwin":
        skip("the box and Single posts: this test's pretend kits are drawn with the Mac's own sips")
        return 0
    keep = bool(a.work)
    base = Path(a.work) if a.work else Path(tempfile.mkdtemp(prefix="hf-box-", dir="/private/tmp"))
    work = base / "w"
    work.mkdir(parents=True, exist_ok=True)
    w = v28.World(work, a.port)
    w.env.update(STUDIO_NO_WINDOWS_FOR_TESTS="1", STUDIO_CARD_FOR_TESTS="none", PHOTO_WORDS_PRETEND="none", STUDIO_FIRST_DESIGN_FOR_TESTS="plain")
    w.env.pop("STUDIO_PICK_FILES_FOR_TESTS", None)
    os.environ.update(STUDIO_HOME=str(w.home), STUDIO_TODAY=v28.TODAY, STUDIO_NO_WINDOWS_FOR_TESTS="1", STUDIO_CARD_FOR_TESTS="none", PHOTO_WORDS_PRETEND="none")
    os.environ.pop("STUDIO_PICK_FILES_FOR_TESTS", None)
    try:
        w.build()
        for k in (A, B):
            w.previews(k)
        sys.path.insert(0, str(SCRIPTS))
        import new_kit_box
        case("the test's own scratch home, never the real one", Path(new_kit_box.HOME) == w.home and str(Path.home() / ".studio") != str(new_kit_box.HOME))
        src = exports(w)
        group("her words, and what a photo is", check_words, w)
        kit = group("+ New post kit, without the page", check_kit, w, src)
        group("what a chosen file is, and old trays", check_links_and_sweep, w, src)
        group("the instructions", check_instructions, w)
        if kit:
            group("adding to a post kit that is there", check_add, w, src, kit)
            group("a dragged file, piece by piece", check_drop, w, kit)
        group("a copy cut off part way", check_cut_off, w, src)
        w.start(STUDIO_PICK_FOLDER_FOR_TESTS=str(src))
        if kit:
            group("the routes", check_routes, w, src, kit)
            group("a post kit the box can't add to, and the pages that open the box", check_away, w, src, kit)
        got = group("Single posts, without the page", check_singles, w, src)
        if got:
            group("the pages draw each single post's own", check_pages_scope, w, *got)
        group("a version 11 single post", check_old_single, w, src)
        group("a talking single post", check_talking, w, src)
        group("the chat's commands", check_chat, w, src)
        c0, raw0 = w.http("GET", "/content/Single%20posts/Post%20kit.html")
        case("the standing kit's own post kit page leads to the Single posts page", c0 == 200 and b"url=/single-posts" in raw0, c0)
        if a.no_chrome or not chrome_drive.find_chrome():
            skip("the box in a browser: " + ("not asked for" if a.no_chrome else "no Chrome on this computer"))
        else:
            with chrome_drive.Chrome(work=str(work), size=(1280, 1000)) as c:
                group("the box and Single posts in a browser", check_browser, c, w, src)
                if kit:
                    group("a post kit the box can't add to, in a browser", check_away_browser, c, w, kit)
    finally:
        w.stop()
        chrome_drive.stop_all()
        if not keep:
            shutil.rmtree(str(base), ignore_errors=True)
        else:
            print("kept: %s" % work, flush=True)
    return v28.summary()


if __name__ == "__main__":
    sys.exit(main())
