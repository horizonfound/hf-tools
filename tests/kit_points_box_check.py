#!/usr/bin/env python3
"""The + New post kit box POINTS at what was chosen (kit_points.py): the box's road, the routes, the kit page.   # ours (kit points)

    lockf -k /private/tmp/hf-chrome.lock python3 tests/guard.py 3000 python3 tests/kit_points_box_check.py [--port 9884] [--work <a folder to keep>] [--no-chrome]

On pretend post kits, a pretend folder of exports on a pretend drive ("G PAPA", STUDIO_DRIVES_FOR_TESTS), a scratch
STUDIO_HOME and a page server on a scratch port, all under /private/tmp. No window is ever shown (the folder the
test "chose" is STUDIO_PICK_FOLDER_FOR_TESTS). Never the real ~/.studio, /Volumes or ports 8790-8799.

  * + New post kit: ONE kit, marked as pointing, with NO Photos and NO Footage folder; what was unticked is never in
    it, then or later; two files of one name are two photos; the folder chosen is byte for byte what it was and
    nothing was written in it; the kit's small copies are made; the run is in the log with its plan before
    anything is written; the box says its own line (never "each one checked");
  * the same box pressed again writes nothing; a run cut off before, or right after, the record was written is
    finished by the next from the log, with no photo numbered twice;
  * a file that can't be read when the box goes to add it is never numbered and never passed over: the run waits,
    says which, and the button pressed again finishes it;
  * + Add photos on a kit that points: pointed at too, the next numbers, every old number where it was;
  * + Add photos on an OLDER kit (one that holds copies) still copies, exactly as before, and is never turned
    into a kit that points;
  * the routes: GET /box-status?points=, POST /box-open {"what": "find" | "accept"}: another website is refused,
    a kit that is not there or does not point is said so, never a path in an answer;
  * the drive pulled, through the page server: the same count on the post kits page, the kit page opens, its
    photos' small copies are served, the strip says the drive's name; plugged back in, it clears;
  * the kit page: the strip, Find my photos in place of Open the Photos folder, + Add photos and videos; an older
    kit's page has none of it and is the page it was;
  * with Chrome (hidden): the box makes the kit from a chosen folder and lands on its page; the strip shows and
    clears by itself; Find my photos finds a renamed folder and says so beside the button.

Every line says PASS, FAIL or SKIP; exit 1 only when something FAILED. Python 3.9, standard library only. A Mac.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPTS = Path(os.environ.get("KIT_POINTS_SCRIPTS_FOR_TESTS") or ROOT / "plugins" / "the-engine" / "skills" / "studio-manager" / "scripts")
sys.path.insert(0, str(HERE))
import chrome_drive  # noqa: E402
from chrome_drive import case, group  # noqa: E402
import new_kit_box_check as nb  # noqa: E402  (its helpers; it sets the copying switch for ITSELF, taken off again here)
import home_v28_check as v28  # noqa: E402
from vault_core_check import tree  # noqa: E402

os.environ.pop("STUDIO_BOX_COPIES_FOR_TESTS", None)        # this file is the POINTING road
nb.SCRIPTS = SCRIPTS
v28.SCRIPTS = SCRIPTS
BOX = SCRIPTS / "new_kit_box.py"
A = nb.A


def raw(p):
    try:
        return Path(p).read_bytes()
    except OSError:
        return None


def points(kit):
    return json.loads((kit / ".kit" / "kit-points.json").read_text(encoding="utf-8"))


def by_n(kit):
    return {p["n"]: dict(p, id=k) for k, p in points(kit)["points"].items() if p["what"] == "photo"}


def rows(kit):
    return json.loads((kit / ".kit" / "sheet.json").read_text(encoding="utf-8"))["photos"]


class Drive:
    def __init__(self, w):
        self.w = w
        self.at = w.work / "mnt" / "G PAPA"
        self.file = w.work / "drives.json"
        self.at.mkdir(parents=True)
        self.plug()

    def plug(self):
        self.file.write_text(json.dumps([{"path": str(self.at), "name": "G PAPA", "id": "GP-1", "total": 10 ** 12, "free": 10 ** 11}]))

    def unplug(self):
        self.at.rename(self.at.parent / "pulled")
        self.file.write_text("[]")

    def replug(self):
        (self.at.parent / "pulled").rename(self.at)
        self.plug()

    def back_in(self):
        """ours (v22 ci): put the drive back if a step that pulled it stopped part way, so one failure can't stop
        every case after it (it did on GitHub: the next unplug, and the rename in main, found no drive)."""
        if (self.at.parent / "pulled").exists() and not self.at.exists():
            self.replug()


def exports(w, d):
    """The folder they choose, on the drive: five photos (one again in a subfolder under the same name), two videos,
    a TIFF and a RAW."""
    made = nb.exports(w, "Rachel")                      # under <work>/Exports/Rachel
    src = d.at / "Exports" / "Rachel"
    src.parent.mkdir(parents=True)
    shutil.move(str(made), str(src))
    return src


def finish(w, env=None):
    return subprocess.run([sys.executable, str(BOX), "finish"], env=dict(w.env, **(env or {})), capture_output=True, text=True, timeout=300)


def check_new(w, d, src):
    before = tree(src)
    content0 = nb.names(w.content)
    code, out, said = nb.make(w, mode="kit", folder=str(src), name="Rachel Family", untick=["talk.mp4", "fashion 5.jpg"])
    made = [n for n in nb.names(w.content) if n not in content0]
    case("Make my post kit: ONE kit, named as typed", code == 0 and out and out["code"] == 0 and len(made) == 1 and "Rachel Family" in made[0], (made, said[-500:]))
    kit = w.content / made[0] if made else w.content / "none"
    r = nb.rec(kit)
    case("the kit POINTS: its record says so, it is no longer being made, and it has NO Photos and NO Footage folder (nothing was copied)",
         r.get("points") is True and "making" not in r and "photos_dir" not in r and sorted(os.listdir(kit)) == [".kit"], (r, os.listdir(kit)))
    pts = points(kit)["points"]
    names = sorted(p["name"] for p in pts.values())
    case("what was ticked is in the record, and what was UNTICKED is not (a photo and a video)",
         names == ["clip one.mov", "fashion 1.jpg", "fashion 1.jpg", "fashion 2.jpg", "fashion 3.jpg", "fashion 4.jpg"], names)
    same = sorted(p["n"] for p in pts.values() if p["name"] == "fashion 1.jpg")
    case("two files of one name are two photos with two numbers; five photos are numbered 1 to 5", len(same) == 2 and sorted(by_n(kit)) == [1, 2, 3, 4, 5]
         and [x["n"] for x in rows(kit)] == [1, 2, 3, 4, 5] and r.get("numbered") == 5, (same, sorted(by_n(kit))))
    case("the kit's record lists its photos' names, from the pointer record", r.get("photos") == ["fashion 1.jpg", "fashion 1.jpg", "fashion 2.jpg", "fashion 3.jpg", "fashion 4.jpg"]
         or sorted(r.get("photos") or []) == ["fashion 1.jpg", "fashion 1.jpg", "fashion 2.jpg", "fashion 3.jpg", "fashion 4.jpg"], r.get("photos"))
    case("THE FOLDER THEY CHOSE IS BYTE FOR BYTE WHAT IT WAS, and nothing was written in it", tree(src) == before)
    prev = nb.names(kit / ".kit" / "previews")
    case("the kit's own small copies were made before it said done: a 520 and a 1600 of every photo",
         sum(1 for n in prev if "-520-" in n) == 5 and sum(1 for n in prev if "-1600-" in n) == 5, prev)
    case("the box says its own line: the photos stay where they are, nothing copied (never 'each one checked')",
         out and out["job"]["state"] == "done" and out["job"].get("points") is True and "nothing was copied or moved" in out["job"]["words"]
         and "checked" not in out["job"]["words"] and out["job"]["done"] == out["job"]["of"] == 6, out and out["job"])
    case("... and the page it opens on is the kit's own, by its folder's name (never a path)", out and out["job"].get("go") == "/content/" + quote(made[0], safe="") + "/Post%20kit.html"
         and str(w.work) not in json.dumps(out["job"]), out and out["job"])
    runs = [x for x in nb.log(w)["runs"] if x["kit"] == kit.name]
    case("the log holds the run: the pointing road, every chosen file it points at (each done, with its id), nothing to copy",
         len(runs) == 1 and runs[0]["status"] == "done" and runs[0].get("road") == "points" and runs[0]["moves"] == []
         and len([x for x in runs[0]["points"] if x.get("done") and x.get("id") in pts]) == 6 and not any("fashion 5" in x["src"] or "talk" in x["src"] for x in runs[0]["points"]), runs and runs[0])
    rec_bytes, sheet_bytes = raw(kit / ".kit" / "kit-points.json"), raw(kit / ".kit" / "sheet.json")
    code2, out2, said2 = nb.py(w, "print(json.dumps({'code': B.run_job(args['tray']), 'job': B.job(args['tray'])}))", {"tray": out["tray"]})
    case("made again (the same box): the same kit, NOTHING written to its record or its list, one run in the log",
         code2 == 0 and out2["code"] == 0 and raw(kit / ".kit" / "kit-points.json") == rec_bytes and raw(kit / ".kit" / "sheet.json") == sheet_bytes
         and len([x for x in nb.log(w)["runs"] if x["kit"] == kit.name]) == 1 and nb.names(w.content) == sorted(content0 + made), said2[-300:])
    r3 = subprocess.run([sys.executable, str(SCRIPTS / "kit.py"), "sheet", str(kit)], env=w.env, capture_output=True, text=True, timeout=120)
    case("the list made again (kit.py sheet): what was unticked is STILL not in it, though it sits in the same folder; the list is the very one it was",
         r3.returncode == 0 and raw(kit / ".kit" / "sheet.json") == sheet_bytes and len(rows(kit)) == 5, r3.stdout[-200:])
    code4, out4, said4 = nb.make(w, mode="kit", folder=str(src), name="Rachel Family")
    case("a name that is taken asks for another before anything is made", out4 and out4["code"] == 4 and out4["job"]["state"] == "taken"
         and nb.names(w.content) == sorted(content0 + made), said4[-300:])
    code5, out5, said5 = nb.make(w, mode="kit", folder=str(src), name="No room needed", env={"STUDIO_BOX_FREE_FOR_TESTS": "1000"})
    kit5 = next((w.content / n for n in nb.names(w.content) if n.startswith("No room needed")), None)
    case("a drive with no room left is no reason to stop: nothing is copied, so the kit is made",
         out5 and out5["code"] == 0 and kit5 is not None and nb.rec(kit5).get("points") is True and sorted(os.listdir(kit5)) == [".kit"], said5[-300:])
    return kit


def check_cut_off(w, src):
    before = tree(src)
    for stop, what in (("0", "before anything was pointed at"), ("1", "right after the record was written, before the list")):
        content0 = nb.names(w.content)
        code, out, said = nb.make(w, mode="kit", folder=str(src), name="Cut " + stop, env={"STUDIO_BOX_STOP_FOR_TESTS": stop})
        made = [n for n in nb.names(w.content) if n not in content0]
        kit = w.content / made[0] if made else w.content / "none"
        run = next((x for x in nb.log(w)["runs"] if made and x["kit"] == made[0]), {})
        n_pts = len(points(kit)["points"]) if (kit / ".kit" / "kit-points.json").exists() else 0
        case(f"cut off {what}: the kit is there and still being made, and THE LOG ALREADY HOLDS THE PLAN (every file to point at)",
             code == 9 and len(made) == 1 and nb.rec(kit).get("making") is True and nb.rec(kit).get("points") is True and run.get("road") == "points"
             and len(run.get("points", [])) == 8 and run.get("status") == "copying" and n_pts == (0 if stop == "0" else 8)
             and not (kit / ".kit" / "sheet.json").exists(), (code, made, run.get("status"), n_pts, said[-300:]))
        r = finish(w)
        run = next((x for x in nb.log(w)["runs"] if made and x["kit"] == made[0]), {})
        got = by_n(kit) if (kit / ".kit" / "kit-points.json").exists() else {}
        case("... the next run finishes it from the log: every file in, no photo numbered twice, the list made, no longer being made",
             r.returncode == 0 and "Finished 1 run" in r.stdout and run.get("status") == "done" and "making" not in nb.rec(kit) and sorted(got) == [1, 2, 3, 4, 5, 6]
             and len(points(kit)["points"]) == 8 and [x["n"] for x in rows(kit)] == [1, 2, 3, 4, 5, 6] and sorted(os.listdir(kit)) == [".kit"], (r.stdout[-300:], sorted(got)))
        r2 = finish(w)
        case("... and a second look finds nothing left to finish", r2.returncode == 0 and "Nothing was cut off" in r2.stdout, r2.stdout[-200:])
    case("the folder they chose is still byte for byte what it was", tree(src) == before)


def check_waiting(w, src):
    """A file that can't be read when the box goes to add it (here: gone between the choosing and the making)."""
    hold = w.work / "Hold"
    hold.mkdir()
    for n in ("fashion 2.jpg", "fashion 3.jpg", "fashion 4.jpg"):
        nb.other_bytes(src / n, hold / n, b"hold")
    content0 = nb.names(w.content)
    code, out, said = nb.make(w, mode="kit", folder=str(hold), name="Waits", hold=True)
    (hold / "fashion 3.jpg").rename(w.work / "fashion 3 away.jpg")
    code, o, said = nb.py(w, "print(json.dumps({'code': B.run_job(args['tray']), 'job': B.job(args['tray'])}))", {"tray": out["tray"]})
    made = [n for n in nb.names(w.content) if n not in content0]
    kit = w.content / made[0] if made else w.content / "none"
    run = next((x for x in nb.log(w)["runs"] if made and x["kit"] == made[0]), {})
    case("one file gone when the box went to add it: the other two are in and numbered, the run WAITS in the log, and the box says which one in plain words",
         o and o["job"]["state"] == "stopped" and "fashion 3.jpg" in o["job"]["words"] and "Nothing of yours was moved" in o["job"]["words"] and run.get("status") == "waiting"
         and sorted(by_n(kit)) == [1, 2] and len(rows(kit)) == 2 and str(w.work) not in json.dumps(o["job"]), (o and o["job"], run.get("status")))
    case("... nothing was numbered for the one that could not be read", "fashion 3.jpg" not in [p["name"] for p in points(kit)["points"].values()])
    (w.work / "fashion 3 away.jpg").rename(hold / "fashion 3.jpg")
    code, o, said = nb.py(w, "print(json.dumps({'code': B.run_job(args['tray']), 'job': B.job(args['tray'])}))", {"tray": out["tray"]})
    run = next((x for x in nb.log(w)["runs"] if made and x["kit"] == made[0]), {})
    case("put back, and the button pressed again: it comes in with the NEXT number; the two that were in keep theirs; the run is done",
         o and o["job"]["state"] == "done" and run.get("status") == "done" and sorted(by_n(kit)) == [1, 2, 3] and by_n(kit)[3]["name"] == "fashion 3.jpg", (o and o["job"], sorted(by_n(kit))))


def check_pulled(w, d, src):
    """The drive pulled after the photos are in the record and before their small copies are made."""
    code, o, said = nb.py(w, """
import kit_points
t = B.tray_new("kit", None)
use, _ = B.folder_files(args["src"])
B.add_paths(t, [args["src"] + "/" + r for r in use], base=B.Path(args["src"]))
t["ask"] = {"ticked": [i["id"] for i in t["items"]], "name": "Pulled early", "make": None, "kind": None}
B.tray_save(t)
was = kit_points.relist
def pulled(k):
    r = was(k)
    os.rename(args["at"], args["away"])
    open(args["drives"], "w").write("[]")
    return r
kit_points.relist = pulled
import os
B.run_job(t["id"])
kit = B.Path(args["content"]) / B.job(t["id"])["kit"]
kit_points._STATUS.clear()
print(json.dumps({"job": B.job(t["id"]), "pts": kit_points.status(kit)}))
""", {"src": str(src), "at": str(d.at), "away": str(d.at.parent / "pulled"), "drives": str(d.file), "content": str(w.content)})
    if (d.at.parent / "pulled").exists():
        d.replug()
    j = (o or {}).get("job") or {}
    case("the drive pulled before the small copies were made: the box says the kit is made and its pictures are still to come, on which drive (never simply 'ready')",
         j.get("state") == "done" and "6 photos" in j.get("words", "") and "G PAPA was unplugged" in j["words"] and "is ready" not in j["words"], (j, said[-400:]))
    warm = ((o or {}).get("pts") or {}).get("warm") or {}
    case("... and the kit's standing carries the line for its page, in plain words", warm.get("state") == "waiting" and "small pictures for 6 photos" in warm.get("words", "")
         and "G PAPA" in warm["words"] and "ready to play" not in warm["words"], warm)
    return j.get("kit")


def check_add(w, src, kit, old):
    nums = {p["id"]: p["n"] for p in by_n(kit).values()}
    other = w.work / "Elsewhere"
    other.mkdir(exist_ok=True)
    nb.other_bytes(src / "fashion 3.jpg", other / "fashion 9.jpg", b"nine")
    nb.other_bytes(src / "fashion 4.jpg", other / "brand new.jpg", b"new")
    before, before_src = tree(other), tree(src)
    code, out, said = nb.make(w, mode="add", kit=kit.name, files=[str(other / "fashion 9.jpg"), str(other / "brand new.jpg"), str(src / "fashion 1.jpg"), str(src / "talk.mp4")])
    now = by_n(kit)
    case("+ Add photos on a kit that points: pointed at too (2 new photos, 1 video; the one it had is said), nothing copied, no Photos folder made",
         out and out["code"] == 0 and out["job"]["state"] == "done" and out["job"].get("points") is True and "Added 2 photos and 1 video" in out["job"]["words"]
         and "already in" in out["job"]["words"] and "nothing was copied or moved" in out["job"]["words"] and sorted(os.listdir(kit)) == [".kit"], (out and out["job"], said[-300:]))
    case("... every number already given stays with its photo; the new photos take the next numbers (6 and 7), in name order",
         all(now[n]["id"] == i for i, n in nums.items()) and sorted(set(now) - set(nums.values())) == [6, 7] and now[6]["name"] == "brand new.jpg" and now[7]["name"] == "fashion 9.jpg"
         and [x["n"] for x in rows(kit)] == [1, 2, 3, 4, 5, 6, 7], sorted(now))
    case("... their files are byte for byte what they were", tree(other) == before and tree(src) == before_src)
    run = [x for x in nb.log(w)["runs"] if x["kit"] == kit.name][-1]
    case("... the run is in the log as the pointing road", run.get("mode") == "add" and run.get("road") == "points" and run["moves"] == [] and run["status"] == "done", run)
    # an OLDER kit: it holds copies, and + Add photos still copies into it, exactly as before
    old0 = nb.rec(old)
    photos0 = nb.names(old / "Photos")
    code, out, said = nb.make(w, mode="add", kit=old.name, files=[str(other / "brand new.jpg")])
    case("+ Add photos on an OLDER kit (one that holds copies): the photo is COPIED into its Photos folder and checked, in the old words",
         out and out["code"] == 0 and out["job"]["state"] == "done" and not out["job"].get("points") and "1 added" in out["job"]["words"]
         and nb.names(old / "Photos") == sorted(photos0 + ["brand new.jpg"]) and nb.sha(old / "Photos" / "brand new.jpg") == nb.sha(other / "brand new.jpg"), (out and out["job"], said[-300:]))
    case("... and it is never turned into a kit that points: no pointer record, no 'points' in its record",
         not (old / ".kit" / "kit-points.json").exists() and "points" not in nb.rec(old) and {k: v for k, v in nb.rec(old).items() if k not in ("photos", "numbered")}
         == {k: v for k, v in old0.items() if k not in ("photos", "numbered")}, nb.rec(old))
    run = [x for x in nb.log(w)["runs"] if x["kit"] == old.name][-1]
    case("... its run in the log is a copying one (a hash for the copy, no road)", "road" not in run and len(run["moves"]) == 1 and len(run["moves"][0].get("sha256", "")) == 64, run)
    # a dragged file (no page sends one any more) ticked beside a picked one: said, never left out in silence
    content0 = nb.names(w.content)
    code, out, said = nb.py(w, """
t = B.tray_new("kit", None)
B.add_paths(t, [args["file"]])
t["items"].append({"id": "a" * 10, "name": "dragged.jpg", "kind": "photo", "size": 10, "from": "dropped", "got": 10, "ready": True, "src": args["file"]})
t["ask"] = {"ticked": [i["id"] for i in t["items"]], "name": "Mixed", "make": None, "kind": None}
B.tray_save(t)
B.run_job(t["id"])
print(json.dumps(B.job(t["id"])))
""", {"file": str(sorted(src.glob("*.jpg"))[0])})
    case("a dragged file beside a picked one: the box stops and says how, before anything is made (a file is never left out in silence)",
         out and out.get("state") != "done" and "Use Add photos and videos" in str(out.get("words")) and nb.names(w.content) == content0, (out, said[-300:]))



def get_pts(w, kit_name, **kw):
    code, d = w.get_json("/box-status?points=" + quote(kit_name, safe=""), **kw)
    return code, (d or {}).get("pts") if isinstance(d, dict) else None


def wait_pts(w, kit_name, want, seconds=15):
    got = [None]

    def ok():
        got[0] = get_pts(w, kit_name)[1]
        return bool(got[0]) and want(got[0])
    try:
        chrome_drive.wait_until(ok, seconds, every=0.5, what="the kit's standing")
    except Exception:  # noqa: BLE001
        pass
    return got[0]


def check_routes(w, d, src, kit, old):
    code, pts = get_pts(w, kit.name)
    case("GET /box-status?points=<kit folder>: how the kit stands (ok, 7 photos, 2 videos), no path", code == 200 and pts and pts["state"] == "ok" and pts["photos"] == 7
         and pts["videos"] == 2 and str(w.work) not in json.dumps(pts), pts)
    case("... a kit that does not point answers with nothing to show; a kit that is not there is a 404; another website is refused",
         get_pts(w, old.name) == (200, None) and get_pts(w, "No such kit")[0] == 404 and get_pts(w, kit.name, headers={"Sec-Fetch-Site": "cross-site"})[0] == 403
         and w.http("GET", "/box-status?points=" + quote(kit.name), host="evil.example")[0] == 403)
    code, dd = nb.post(w, "/box-open", {"mode": "kit"})
    code2, d2 = nb.post(w, "/box-open", {"mode": "add", "kit": kit.name})
    code3, d3 = nb.post(w, "/box-open", {"mode": "add", "kit": old.name})
    case("the box knows which road it is on: a new post kit and + Add photos on a pointing kit point; + Add photos on an older kit does not",
         dd.get("points") is True and d2.get("points") is True and d3.get("points") is False, (dd.get("points"), d2.get("points"), d3.get("points")))
    case("POST /box-open with 'what': another website is refused, anything but find or accept is refused, a kit that is not there or does not point is said so",
         nb.post(w, "/box-open", {"what": "find", "kit": kit.name}, headers={"Origin": "http://evil.example"})[0] == 403
         and nb.post(w, "/box-open", {"what": "find", "kit": kit.name}, headers={"Sec-Fetch-Site": "cross-site"})[0] == 403
         and nb.post(w, "/box-open", {"what": "delete", "kit": kit.name})[0] == 400 and nb.post(w, "/box-open", {"what": "find", "kit": kit.name, "folder": "/tmp"})[0] == 400
         and nb.post(w, "/box-open", {"what": "find", "kit": "No such kit"})[1].get("ok") is False
         and "nothing to find" in nb.post(w, "/box-open", {"what": "find", "kit": old.name})[1].get("words", ""))
    code, page = w.http("GET", "/content/" + quote(kit.name) + "/Post%20kit.html")
    page = page.decode("utf-8", "replace")
    case("the pointing kit's page: the strip, Find my photos where Open the Photos folder would be, + Add photos and videos, and no path",
         code == 200 and "id='kpStrip'" in page and "id='kpFind'" in page and "data-sub='Photos'" not in page and "id='kitAdd'" in page and str(w.work) not in page, code)
    code, page_old = w.http("GET", "/content/" + quote(old.name) + "/Post%20kit.html")
    page_old = page_old.decode("utf-8", "replace")
    case("an older kit's page has none of it: no strip, no Find my photos, and Open the Photos folder as ever",
         code == 200 and "kpStrip" not in page_old and "kpFind" not in page_old and "kp-strip" not in page_old and "data-sub='Photos'" in page_old, code)
    code, o1 = w.get_json("/open?kit=" + quote(kit.name) + "&sub=")
    code, o2 = w.get_json("/open?kit=" + quote(kit.name) + "&sub=Photos")
    code, o3 = w.get_json("/open?kit=" + quote(old.name) + "&sub=")
    case("Open the kit folder on a pointing kit says why the folder looks empty (an older kit's answer is the old one); its Photos folder is never 'is the drive plugged in?'",
         o1["ok"] and "Your photos and videos stay where they are" in o1["words"] and "stay where they are" not in o3["words"]
         and not o2["ok"] and "where they are" in o2["words"] and "plugged in" not in o2["words"], (o1, o2, o3))
    case("its page doesn't ask for clips it already has", "class='ifoot'" not in page and "class='ifoot'" in w.http("GET", "/content/" + quote(old.name) + "/Post%20kit.html")[1].decode("utf-8", "replace"))
    code, mk = w.http("GET", "/make-posts")
    case("the post kits page, the door to the box, never says the Assistant makes copies: it says to keep the files where they are",
         code == 200 and b"own copies" not in mk and b"uses them where they are, so keep them there" in mk, code)
    code, data = w.get_json("/post-kits-data")
    count0 = json.dumps(data)

    def card(dd_):
        for k in (dd_ or {}).get("kits", []) if isinstance(dd_, dict) else []:
            if k.get("folder") == kit.name or k.get("kit") == kit.name:
                return k
        return None
    c0 = card(data)
    # ---- the drive pulled
    kitjson, sheet_b, rec_b = raw(kit / ".kit" / "kit.json"), raw(kit / ".kit" / "sheet.json"), raw(kit / ".kit" / "kit-points.json")
    d.unplug()
    pts = wait_pts(w, kit.name, lambda p: p["state"] != "ok")
    case("THE DRIVE PULLED: the kit stands 'away', and the line names the drive and the shoot (the photos on the computer are not counted in)",
         pts and pts["state"] == "away" and pts["drive"] == "G PAPA" and "on G PAPA. Plug it in to keep going." in pts["words"] and pts["photos"] == 7
         and pts["find_small"] and not pts["find"] and str(w.work) not in json.dumps(pts), pts)
    code, data = w.get_json("/post-kits-data")
    case("... the post kits page shows the same kit with the same count (never 0, never gone)", c0 is not None and card(data) is not None and card(data).get("photos") == c0.get("photos"), (c0, card(data)))
    _ = count0
    code, page = w.http("GET", "/content/" + quote(kit.name) + "/Post%20kit.html")
    case("... the kit's page opens, with its strip", code == 200 and b"kpStrip" in page, code)
    got_small = {(n, t): w.http("GET", "/kit-photo?kit=%s&n=%d&size=%s" % (quote(kit.name), n, t))[0] for n in range(1, 8) for t in ("s", "l")}
    case("... every photo's small copies (520 and 1600) are still served from the kit", all(v == 200 for v in got_small.values()), got_small)
    code, state = w.get_json("/arrange-state?kit=%s&page=carousel" % quote(kit.name))
    case("... the picker still lists all 7 photos", code == 200 and isinstance(state, dict) and len(state.get("photos") or []) == 7, (code, state and list(state)[:8]))
    case("... with none of them marked 'can't be read right now'", all(x["have"] and not x["missing"] for x in (state or {}).get("photos") or [{"have": 0}]))
    code, pick = w.http("GET", "/arrange.html?kit=%s&piece=carousel" % quote(kit.name))
    case("... the carousel picker opens, with the same strip under its top bar, and no path", code == 200 and b"id='kpStrip'" in pick and str(w.work).encode() not in pick, code)
    code, pick_old = w.http("GET", "/arrange.html?kit=%s&piece=carousel" % quote(old.name))
    case("... an older kit's picker has no strip", code == 200 and b"kpStrip" not in pick_old, code)
    case("... and not a byte of the kit's record, list or picks moved while it was away", raw(kit / ".kit" / "kit.json") == kitjson and raw(kit / ".kit" / "sheet.json") == sheet_b
         and raw(kit / ".kit" / "kit-points.json") == rec_b)
    d.replug()
    pts = wait_pts(w, kit.name, lambda p: p["state"] == "ok")
    case("plugged back in: ok again by itself, nothing to press", pts and pts["state"] == "ok" and pts["words"] == "", pts)
    # ---- Use the new versions, through the route
    f1 = Path(by_n(kit)[3]["place"])
    f1.write_bytes(f1.read_bytes() + b"\nsaved again")
    pts = wait_pts(w, kit.name, lambda p: p["state"] == "changed")
    case("a photo saved again: the kit stands 'changed' and offers Use the new versions", pts and pts["state"] == "changed" and pts["accept"] and "saved again" in pts["words"], pts)
    code, a1 = nb.post(w, "/box-open", {"what": "accept", "kit": kit.name})
    case("POST /box-open {what: accept}: recorded as it is now (same number), and the kit is ok", code == 200 and a1.get("ok") and "Using the new version" in a1.get("words", "")
         and a1["pts"]["state"] == "ok" and by_n(kit)[3]["size"] == f1.stat().st_size and str(w.work) not in json.dumps(a1), a1)


def check_find_route(w, d, kit, moved_to):
    """The server was started with the moved folder as the one "chosen" in the computer's folder window."""
    pts = wait_pts(w, kit.name, lambda p: p["state"] != "ok")
    case("the folder renamed: the kit can't find its photos on the drive, and offers Find my photos (the photos on the computer are still fine)",
         pts and pts["state"] in ("gone", "mixed") and pts["find"] and "Find my photos" in pts["words"], pts)
    nums = {n: p["id"] for n, p in by_n(kit).items()}
    code, f = nb.post(w, "/box-open", {"what": "find", "kit": kit.name})
    case("POST /box-open {what: find}: the folder window's choice is searched; every missing one is found, said with the folder's NAME, never a path",
         code == 200 and f.get("ok") and f.get("found") == 7 and moved_to.name in f.get("words", "") and str(w.work) not in json.dumps(f) and f["pts"]["state"] == "ok", f)
    case("... same ids, same numbers", {n: p["id"] for n, p in by_n(kit).items()} == nums)
    rec_b = raw(kit / ".kit" / "kit-points.json")
    code, f2 = nb.post(w, "/box-open", {"what": "find", "kit": kit.name})
    case("... pressed again: everything is already found, nothing written", f2.get("words") == "Everything is already found. Nothing was changed." and raw(kit / ".kit" / "kit-points.json") == rec_b, f2)


STRIP = ("(() => { const s = document.getElementById('kpStrip'); if (!s) return null; const v = e => !!e && !e.hidden && e.offsetParent !== null;"
         "return {shown: v(s), say: s.querySelector('.kp-say').textContent, find: v(s.querySelector('.kp-find')), small: v(s.querySelector('.kp-small')),"
         "accept: v(s.querySelector('.kp-accept')), went: s.querySelector('.kp-went').textContent}; })()")
SLOT = "document.getElementById('folderWent').textContent"
SEEN = ("(q => { const r = document.querySelector(q).getBoundingClientRect(); return r.height > 0 && r.top >= 0 && r.bottom <= innerHeight; })")


def at_width(c, x, y):
    c.cdp("Emulation.setDeviceMetricsOverride", {"width": x, "height": y, "deviceScaleFactor": 1, "mobile": False})


def wide_again(c):
    """ours (v22 ci): the window back to its own size, and wait until the page is laid out at it. Right after the
    override is cleared the page can still be 800 wide for a moment; a press aimed then (the strip's Find link at
    x 558) lands at 1280 wide on nothing, so its answer never came (GitHub's slower Mac)."""
    c.cdp("Emulation.clearDeviceMetricsOverride", {})
    c.wait_for("innerWidth >= 1000", 10)


def check_browser_box(c, w, d, src2):
    content0 = nb.names(w.content)
    c.open(w.url("/make-posts"))
    c.wait_for("typeof open_new_kit_box === 'function'", 20)
    c.js("open_new_kit_box({mode: 'kit'}); 1")
    c.wait_for("!!document.getElementById('nkbPop') && document.getElementById('nkbPop').classList.contains('on') && !document.getElementById('nkbPickFolder').disabled", 15)
    case("before anything is chosen the box says its files are used where they are, and to keep them there",
         "uses them right where they are, so keep them there" in c.js("document.getElementById('nkbLede').textContent"), c.js("document.getElementById('nkbLede').textContent"))
    c.click("#nkbPickFolder")
    c.wait_for("document.querySelectorAll('.nkb-th').length === 4", 30)
    c.js("(() => { const i = document.getElementById('nkbNm'); i.value = 'Browser kit'; i.dispatchEvent(new Event('input', {bubbles: true})); return 1; })()")
    c.wait_for("!document.getElementById('nkbGo').disabled", 10)
    c.click("#nkbGo")
    note = c.js("(document.getElementById('nkbMkNote') || {}).textContent || ''")
    c.wait_for("/nothing was copied or moved/.test((document.getElementById('nkbMkSay') || {}).textContent || '')", 60)
    said = c.js("document.getElementById('nkbMkSay').textContent")
    made = [n for n in nb.names(w.content) if n not in content0]
    kit = w.content / made[0] if made else w.content / "none"
    case("in the box: Choose a folder, a name, Make my post kit: ONE kit that points (no Photos folder, 3 photos and the video pointed at)",
         len(made) == 1 and nb.rec(kit).get("points") is True and sorted(os.listdir(kit)) == [".kit"] and len(by_n(kit)) == 3 and len(points(kit)["points"]) == 4, made)
    case("... when it is done the box says the pointing road's own line, never 'each one checked'",
         said == "Your post kit is ready. Your photos stay where they are: nothing was copied or moved." and "checked" not in c.js("document.getElementById('nkbPop').innerText"), said)
    case("... and while it worked it did not say photos were being brought in", "bring" not in note.lower(), note)
    case("... no page error on the way", not c.page_errors(), c.page_errors())
    return kit


def check_browser_page(c, w, d, kit):
    try:
        _browser_page(c, w, d, kit)
    finally:
        d.back_in()


def _browser_page(c, w, d, kit):
    c.open(w.url("/content/" + quote(kit.name) + "/Post%20kit.html"))
    c.wait_for("!!document.getElementById('kpStrip') && !!document.getElementById('kpFind')", 20)
    s = c.js(STRIP)
    case("the kit's page, drive plugged in: the strip is there and says nothing; Find my photos sits with the folder buttons",
         s and not s["shown"] and c.js("!!document.querySelector('p.folders #kpFind') && !document.querySelector(\"button[data-sub='Photos']\")"), s)
    d.unplug()
    c.wait_for("(() => { const s = document.getElementById('kpStrip'); return !s.hidden && /G PAPA/.test(s.textContent); })()", 25)
    s = c.js(STRIP)
    case("the drive pulled while the page is open: within a few seconds the strip says where the photos are, with the small Find link beside the line (the button right there)",
         s["shown"] and "on G PAPA. Plug it in to keep going." in s["say"] and s["small"] and not s["find"] and not s["accept"], s)
    case("... and the page shows no path anywhere", c.js("document.body.innerText.indexOf('/private/') < 0 && document.body.innerText.indexOf('/mnt/') < 0"))
    for x, y in ((390, 700), (800, 700)):
        at_width(c, x, y)
        c.js("scrollTo(0, 0); 1")
        case(f"... the strip is on the screen at {x} wide without scrolling (right under the top bar)", c.js(SEEN + "('#kpStrip')"), c.js("document.getElementById('kpStrip').getBoundingClientRect().top"))
    wide_again(c)
    c.click("#kpStrip .kp-small")
    c.wait_for("/can't see that folder/.test(document.querySelector('#kpStrip .kp-went').textContent)", 30)
    d.replug()
    c.wait_for("document.getElementById('kpStrip').hidden", 25)
    case("plugged back in: the strip clears by itself, with what the last press said", c.js(STRIP)["went"] == "", c.js(STRIP))
    c.click("#kpFind")
    c.wait_for("/already found/.test(" + SLOT + ")", 30)
    case("Find my photos on the page with nothing the matter: answered right under the button, and no warning box appears", not c.js(STRIP)["shown"], c.js(STRIP))
    d.unplug()
    c.wait_for("!document.getElementById('kpStrip').hidden", 25)
    s = c.js(STRIP)
    case("... the drive pulled after that: 'already found' is gone, not left beside 'plug it in'", "Plug it in" in s["say"] and s["went"] == "" and c.js(SLOT) == "", (s, c.js(SLOT)))
    d.replug()
    c.wait_for("document.getElementById('kpStrip').hidden", 25)


def check_browser_pulled(c, w, d, kit_name):
    """A kit whose small copies are still to make, its drive out."""
    try:
        _browser_pulled(c, w, d, kit_name)
    finally:
        d.back_in()


def _browser_pulled(c, w, d, kit_name):
    d.unplug()
    c.open(w.url("/content/" + quote(kit_name) + "/Post%20kit.html"))
    c.wait_for("(() => { const s = document.getElementById('kpStrip'); return !!s && !s.hidden; })()", 25)
    s = c.js(STRIP)
    case("the strip says where the photos are AND that their small pictures are still to come", "Plug it in to keep going." in s["say"] and "small pictures for 6 photos" in s["say"], s)
    d.replug()


def check_browser_find(c, w, kit, moved_to):
    c.open(w.url("/content/" + quote(kit.name) + "/Post%20kit.html"))
    c.wait_for("(() => { const s = document.getElementById('kpStrip'); return !!s && !s.hidden; })()", 25)
    s = c.js(STRIP)
    case("the folder renamed: the strip says it can't find the photos, with the Find my photos button beside the line", s["shown"] and s["find"] and "Find my photos" in s["say"], s)
    c.click("#kpStrip .kp-find")
    c.wait_for("/\\S/.test(document.querySelector('#kpStrip .kp-went').textContent) && !/^Pick the folder in the window/.test(document.querySelector('#kpStrip .kp-went').textContent)", 30)     # (while it works: pick the folder in the window that opens)
    s = c.js(STRIP)
    case("Find my photos pressed: what was found is said right there in the strip, with the folder's name; the trouble line is gone",
         "Found" in s["went"] and moved_to.name in s["went"] and s["say"] == "" and not s["find"], s)
    case("... said quietly, not in the warning's colours", c.js("document.getElementById('kpStrip').classList.contains('quiet')"))
    for x, y in ((390, 700), (800, 700)):
        at_width(c, x, y)
        c.open(w.url("/content/" + quote(kit.name) + "/Post%20kit.html"))
        c.wait_for("!!document.getElementById('kpFind')", 20)
        c.click("#kpFind")
        c.wait_for("/already found/.test(" + SLOT + ")", 30)
        case(f"the page's own Find my photos button (always there) does the same press, and its answer is on the screen right under it at {x} wide",
             c.js(SEEN + "('#folderWent') && " + SEEN + "('#kpFind')"), c.js("document.getElementById('folderWent').getBoundingClientRect().top"))
    wide_again(c)
    case("no page error on the way", not c.page_errors(), c.page_errors())


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--port", type=int, default=9884)
    ap.add_argument("--work")
    ap.add_argument("--no-chrome", action="store_true")
    a = ap.parse_args()
    if sys.platform != "darwin":
        print("SKIP  this test's pretend kits are drawn with the Mac's own sips")
        return 0
    if any(p in chrome_drive.NEVER_PORTS or 8790 <= p <= 8799 for p in range(a.port, a.port + 10)):
        print("STOP: that port is never used by a test.")
        return 2
    keep = bool(a.work)
    base = Path(a.work) if a.work else Path(tempfile.mkdtemp(prefix="hf-kpbox-", dir="/private/tmp"))
    work = (base / "w").resolve()
    work.mkdir(parents=True, exist_ok=True)
    w = v28.World(work, a.port)
    w.env.pop("STUDIO_BOX_COPIES_FOR_TESTS", None)
    drives = work / "drives.json"
    w.env.update(STUDIO_NO_WINDOWS_FOR_TESTS="1", STUDIO_CARD_FOR_TESTS="none", PHOTO_WORDS_PRETEND="none", STUDIO_FIRST_DESIGN_FOR_TESTS="plain",
                 STUDIO_DRIVES_FOR_TESTS=str(drives), STUDIO_KIT_POINTS_NO_JOB_FOR_TESTS="1", STUDIO_IDEAS_POPUP_FOR_TESTS="off", HOME=str(work / "home"))
    w.env.pop("STUDIO_PICK_FILES_FOR_TESTS", None)
    (work / "home").mkdir(exist_ok=True)
    os.environ.update(STUDIO_HOME=str(w.home), STUDIO_TODAY=v28.TODAY, STUDIO_NO_WINDOWS_FOR_TESTS="1", STUDIO_CARD_FOR_TESTS="none", PHOTO_WORDS_PRETEND="none",
                      STUDIO_DRIVES_FOR_TESTS=str(drives))
    try:
        w.build()
        for k in (A, nb.B):
            w.previews(k)
        d = Drive(w)
        src = exports(w, d)
        old = w.content / A
        kit = group("+ New post kit points at what was chosen", check_new, w, d, src)
        group("a run cut off part way", check_cut_off, w, src)
        group("a file that can't be read when the box goes to add it", check_waiting, w, src)
        early = group("the drive pulled before the small copies are made", check_pulled, w, d, src)
        group("+ Add photos: on a kit that points, and on an older kit", check_add, w, src, kit, old)
        w.start(STUDIO_PICK_FOLDER_FOR_TESTS=str(src))
        group("the routes, the kit page, and the drive pulled", check_routes, w, d, src, kit, old)
        d.back_in()                             # ours (v22 ci): a group above that pulled it and stopped
        browser = not a.no_chrome and bool(chrome_drive.find_chrome())
        if not browser:
            print("SKIP  the box and the strip in a browser: " + ("not asked for" if a.no_chrome else "no Chrome on this computer"), flush=True)
        c = None
        try:
            if browser:
                src2 = d.at / "Exports" / "Small"
                src2.mkdir()
                for i, n in enumerate(("fashion 2.jpg", "fashion 3.jpg", "fashion 4.jpg"), 1):
                    nb.other_bytes(src / n, src2 / f"small {i}.jpg", b"small")
                (src2 / "clip.mov").write_bytes(os.urandom(30000))
                w.stop()
                w.start(STUDIO_PICK_FOLDER_FOR_TESTS=str(src2))
                c = chrome_drive.Chrome(work=str(work), size=(1280, 1000))
                c.__enter__()
                bkit = group("the box in a browser", check_browser_box, c, w, d, src2)
                group("the strip on the kit's page, in a browser", check_browser_page, c, w, d, bkit or kit)
                if early:
                    group("a kit whose small copies are still to make, in a browser", check_browser_pulled, c, w, d, early)
            d.back_in()                         # ours (v22 ci): whatever stopped above, the drive is in for what follows
            # the folder is renamed on the drive; the server comes up again with the new folder as the one "chosen"
            moved_to = d.at / "Clients 2026"
            (d.at / "Exports").rename(moved_to)
            w.stop()
            w.start(STUDIO_PICK_FOLDER_FOR_TESTS=str(moved_to))
            if browser and bkit:
                group("Find my photos, in a browser", check_browser_find, c, w, bkit, moved_to)
            group("Find my photos, through the route", check_find_route, w, d, kit, moved_to)
        finally:
            if c is not None:
                c.__exit__(None, None, None)
    finally:
        w.stop()
        chrome_drive.stop_all()
        if not keep:
            shutil.rmtree(str(base), ignore_errors=True)    # the test's own scratch folder
        else:
            print("Kept: " + str(base))
    return v28.summary()


if __name__ == "__main__":
    sys.exit(main())
