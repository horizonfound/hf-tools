#!/usr/bin/env python3
"""The review of + New post kit and Single posts (v35, lane N): one check per fault the two reviewers found, each
written to FAIL on the code as it was before its fix.

    python3 tests/new_kit_box_review_check.py [--port 9872] [--work <a folder to keep>]

On the pretend Assistant tests/new_kit_box_check.py builds (a scratch STUDIO_HOME, pretend kits and a pretend folder
of finished photos; nothing of the real ~/.studio, no /Volumes, no window on the screen; no Chrome):
  1. a chosen file that is not where it was when its copy comes is SAID (how many are in, which are not, the bar at
     2 of 4, never "Done"), and the run waits in the log instead of being called finished;
  2. a run cut off whose originals can't be reached when the next job runs is not given up: it is finished once they
     are back (by `finish`, or the button again), and `finish` says it is still waiting meanwhile;
  3. the log first, for the kit itself: a stop as the log is about to be written leaves nothing at all; a stop right
     after it leaves a line the next run makes the kit from;
  4. a single post whose first try missed a file gets that file when the button is pressed again;
  5. adding to My vault through the box never copies a photo the vault already has from a shoot;
  6. nothing twice: the same bytes are never copied in under two names (added again after its name was taken; the
     same file chosen and dragged in; dragged in twice);
  7. in the standing Single posts kit the reel page has no "Your reels" bar and a page can't start, switch or
     rename a reel there; Single posts itself still opens each one;
  8. the designer can't start a design there, lists only the single post's own design, and never makes one by a visit;
  9. + Add photos from a single post's designer brings the photo into THAT single post's tray;
 10. the talking page shows a talking single post only its own photos and videos, and can't start another;
 11. a single post's reel in the posting queue brings no "Single posts carousel" with it, and a rename on the Single
     posts page reaches the reel's name and the queue;
 12. Choose a folder names what it left where it is (a TIFF, a RAW).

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

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import chrome_drive  # noqa: E402
from chrome_drive import case, group  # noqa: E402
import home_v28_check as v28  # noqa: E402
import new_kit_box_check as nb  # noqa: E402

SCRIPTS = nb.SCRIPTS
BOX = nb.BOX
names, sha, hashes, make, py, post, log, rec, sheet = nb.names, nb.sha, nb.hashes, nb.make, nb.py, nb.post, nb.log, nb.rec, nb.sheet


def box(w, *args, env=None):
    return subprocess.run([sys.executable, str(BOX)] + [str(a) for a in args], env=dict(w.env, STUDIO_NO_WINDOWS_FOR_TESTS="1", **(env or {})),
                          capture_output=True, text=True, timeout=300)


def photos(w, folder, n, tag):
    """n pretend photos of their own (each a different file) in a folder outside the Assistant folder."""
    d = w.work / "Review" / folder
    d.mkdir(parents=True, exist_ok=True)
    jpgs = sorted(p for p in (w.content / nb.A / "Photos").iterdir() if p.suffix.lower() == ".jpg")
    out = []
    for i in range(1, n + 1):
        f = d / f"{tag}{i}.jpg"
        nb.other_bytes(jpgs[(i - 1) % len(jpgs)], f, f"{folder}-{tag}-{i}".encode())
        out.append(f)
    return out


def run_of(w, kit_name):
    return next((r for r in reversed(log(w)["runs"]) if r["kit"] == kit_name), {})


# ---------------------------------------------------------------- 1 and 2: what can't be reached is said, and waited for

GONE = r"""
import os
t = B.tray_new(args["mode"], args.get("kit"))
B.add_paths(t, args["files"])
t["ask"] = {"ticked": [i["id"] for i in t["items"]], "name": args.get("name"), "make": None, "kind": args.get("kind")}
B.tray_save(t)
for f in args["away"]:
    os.rename(f, f + ".away")            # its drive unplugged, or the file moved, between the choosing and the copy
code = B.run_job(t["id"])
print(json.dumps({"tray": t["id"], "code": code, "job": B.job(t["id"])}))
"""


def back(files):
    for f in files:
        if os.path.exists(str(f) + ".away"):
            os.rename(str(f) + ".away", str(f))


def check_gone(w, kit):
    f = photos(w, "Gone", 4, "m")
    code, out, said = py(w, GONE, {"mode": "add", "kit": kit.name, "files": [str(x) for x in f], "away": [str(f[2]), str(f[3])]})
    job = (out or {}).get("job") or {}
    case("two of four chosen files are not where they were when the copy comes: it is NOT called done",
         out and out["code"] == 1 and job.get("state") == "stopped", (out, said[-300:]))
    case("... the line says how many are in, names the two that are not, and how to finish",
         "2 of 4 are in" in job.get("words", "") and "m3.jpg" in job["words"] and "m4.jpg" in job["words"] and "press the button again" in job["words"], job.get("words"))
    case("... the bar stands at 2 of 4, never all of all", (job.get("done"), job.get("of")) == (2, 4), job)
    run = run_of(w, kit.name)
    case("... the two that could be reached are in, checked; the run waits in the log (it is not finished)",
         {"m1.jpg", "m2.jpg"} <= set(names(kit / "Photos")) and "m3.jpg" not in names(kit / "Photos") and run.get("status") == "waiting"
         and sum(1 for m in run["moves"] if m.get("done")) == 2, run.get("status"))
    r = box(w, "finish")
    case("`finish` while they are still away: nothing is given up, and it says a run is still waiting", r.returncode == 0 and "Still waiting" in r.stdout
         and "Nothing was cut off" not in r.stdout and run_of(w, kit.name).get("status") == "waiting", r.stdout[-300:])
    back(f)
    r = box(w, "finish")
    run = run_of(w, kit.name)
    case("their drive back: the next look finishes it, all four in and checked, the log done", r.returncode == 0 and "Finished 1 run" in r.stdout
         and run.get("status") == "done" and {"m1.jpg", "m2.jpg", "m3.jpg", "m4.jpg"} <= set(names(kit / "Photos"))
         and all(sha(kit / "Photos" / x.name) == sha(x) for x in f) and all(x.name in sheet(kit) for x in f), (r.stdout[-300:], run.get("status")))
    # nothing at all could be reached: said, nothing copied, and the button again does it
    g = photos(w, "Gone all", 1, "z")
    code, out, said = py(w, GONE, {"mode": "add", "kit": kit.name, "files": [str(g[0])], "away": [str(g[0])]})
    job = (out or {}).get("job") or {}
    case("the one chosen file is away: said, with nothing copied", out and out["code"] == 1 and "z1.jpg isn't where it was" in job.get("words", "")
         and "z1.jpg" not in names(kit / "Photos"), job)
    back(g)
    code2, out2, said2 = py(w, "print(json.dumps({'code': B.run_job(args['tray']), 'job': B.job(args['tray'])}))", {"tray": out["tray"]})
    case("... and the button pressed again, once it is back, brings it in", out2 and out2["code"] == 0 and out2["job"]["state"] == "done" and "z1.jpg" in names(kit / "Photos"), said2[-300:])
    # unticked before pressing again: a photo that is really gone can be let go of
    u = photos(w, "Gone untick", 2, "u")
    code, out, said = py(w, GONE, {"mode": "add", "kit": kit.name, "files": [str(x) for x in u], "away": [str(u[1])]})
    code3, out3, said3 = py(w, "t = B.tray_load(args['tray']); t['ask']['ticked'] = [i['id'] for i in t['items'] if i['name'] == 'u1.jpg']; B.tray_save(t)\n"
                               "print(json.dumps({'code': B.run_job(args['tray']), 'job': B.job(args['tray'])}))", {"tray": out["tray"]})
    case("the missing one unticked and the button pressed again: done, with what is in", out3 and out3["code"] == 0 and out3["job"]["state"] == "done"
         and (out3["job"]["done"], out3["job"]["of"]) == (1, 1) and run_of(w, kit.name).get("status") == "done", (out3, said3[-300:]))
    back(u)


def check_cut_off_away(w):
    f = photos(w, "Wedding", 6, "w")
    content0 = names(w.content)
    code, out, said = make(w, mode="kit", files=[str(x) for x in f], name="Review wedding", env={"STUDIO_BOX_STOP_FOR_TESTS": "2"})
    made = [n for n in names(w.content) if n not in content0]
    kit = w.content / made[0] if made else w.content / "none"
    case("a new kit of six photos is cut off after two", code == 9 and len(made) == 1 and len(names(kit / "Photos")) == 2 and rec(kit).get("making") is True, (code, made))
    tid = next((r["id"] for r in log(w)["runs"] if r["kit"] == kit.name), "")
    away = f[0].parent
    os.rename(away, str(away) + ".unplugged")           # the drive its originals are on is unplugged
    try:
        other = photos(w, "Another box", 1, "o")
        r = box(w, "new", "Review other", other[0])     # the NEXT job, of another box
        run = run_of(w, kit.name)
        case("the next job, with its originals out of reach, does NOT give the cut-off run up: it waits, with what is in made ready",
             r.returncode == 0 and run.get("status") == "waiting" and "making" not in rec(kit) and rec(kit).get("photos") == ["w1.jpg", "w2.jpg"]
             and sorted(sheet(kit)) == ["w1.jpg", "w2.jpg"], (run.get("status"), rec(kit)))
        r = box(w, "finish")
        case("... `finish` says it is still waiting, not that nothing was cut off", "Still waiting" in r.stdout and "Nothing was cut off" not in r.stdout, r.stdout[-300:])
    finally:
        os.rename(str(away) + ".unplugged", away)
    r = box(w, "finish")
    run = run_of(w, kit.name)
    case("the drive plugged in again: the next look finishes it, all six in and checked, no half-written file left",
         r.returncode == 0 and "Finished 1 run" in r.stdout and run.get("status") == "done" and names(kit / "Photos") == [f"w{i}.jpg" for i in range(1, 7)]
         and all(sha(kit / "Photos" / x.name) == sha(x) for x in f) and rec(kit).get("photos") == [f"w{i}.jpg" for i in range(1, 7)]
         and not [p.name for p in kit.rglob("*.studio-partial")], (r.stdout[-300:], run.get("status"), names(kit / "Photos")))
    code2, out2, said2 = py(w, "print(json.dumps(B.job(args['tray'])))", {"tray": tid})
    case("... and the box it was started from now reads done", out2 and out2.get("state") == "done", out2)


# ---------------------------------------------------------------- 3: the log first, for the kit itself

DIE = r"""
import os
t = B.tray_new("kit")
B.add_paths(t, args["files"])
t["ask"] = {"ticked": [i["id"] for i in t["items"]], "name": args["name"], "make": None, "kind": None}
B.tray_save(t)
print(json.dumps({"tray": t["id"]}), flush=True)
if args["at"] == "before the log":
    B.write_log = lambda h, log: os._exit(9)            # the computer goes off as the log is about to be written
else:
    B._ensure_kit = lambda content, run: os._exit(9)    # ... or right after it, before the kit's folder is made
B.run_job(t["id"])
"""


def check_log_first(w):
    f = photos(w, "Log first", 3, "l")
    content0 = names(w.content)
    runs0 = len(log(w)["runs"])
    code, out, said = py(w, DIE, {"files": [str(x) for x in f], "name": "Review log first", "at": "before the log"})
    case("a stop as the log is about to be written: nothing at all was made (no kit, no line in the log)",
         code == 9 and names(w.content) == content0 and len(log(w)["runs"]) == runs0, (code, [n for n in names(w.content) if n not in content0]))
    r = box(w, "new", "Review log first", *f)
    made = [n for n in names(w.content) if n not in content0]
    case("... so the same name is free, and the kit is simply made", r.returncode == 0 and len(made) == 1 and "making" not in rec(w.content / made[0])
         and len(names(w.content / made[0] / "Photos")) == 3, r.stdout[-300:])
    content1 = names(w.content)
    g = photos(w, "Log first 2", 3, "k")
    code, out, said = py(w, DIE, {"files": [str(x) for x in g], "name": "Review after log", "at": "after the log"})
    run = next((r for r in log(w)["runs"] if r.get("name") == "Review after log"), {})
    case("a stop right after the log is written: the run is in the log with its whole plan, and no folder is half-made",
         code == 9 and run.get("status") == "copying" and len(run.get("moves", [])) == 3 and names(w.content) == content1, (code, run.get("status")))
    r = box(w, "finish")
    kit = w.content / run.get("kit", "none")
    case("... and the next run makes the kit from the log alone: every photo in, the kit not left as being made",
         r.returncode == 0 and "Finished 1 run" in r.stdout and kit.is_dir() and names(kit / "Photos") == ["k1.jpg", "k2.jpg", "k3.jpg"]
         and "making" not in rec(kit) and rec(kit).get("name") == "Review after log", r.stdout[-300:])


# ---------------------------------------------------------------- 4: a single post that missed a file

def check_single_retry(w):
    f = photos(w, "Single retry", 3, "s")
    code, out, said = py(w, GONE, {"mode": "single", "kind": "photos", "files": [str(x) for x in f], "away": [str(f[2])]})
    job = (out or {}).get("job") or {}
    case("a single post whose third photo is away: said (2 of 3), not done", out and out["code"] == 1 and "2 of 3 are in" in job.get("words", "") and "s3.jpg" in job["words"], job)
    back(f)
    code2, out2, said2 = py(w, "print(json.dumps({'code': B.run_job(args['tray']), 'job': B.job(args['tray'])}))", {"tray": out["tray"]})
    s = nb.singles(w)
    mine = next((p for p in s.get("raw") or [] if p["id"] == out["tray"]), {})
    kit = w.content / "Single posts"
    case("the button again: the third photo comes in AND joins that single post (it is no orphan)", out2 and out2["code"] == 0
         and mine.get("photos") == ["s1.jpg", "s2.jpg", "s3.jpg"] and "s3.jpg" in names(kit / "Photos"), (mine, said2[-300:]))
    sc = (s.get("scope") or {}).get(out["tray"]) or {}
    case("... so its own page shows all three", len(sc.get("photos") or []) == 3, sc)
    return kit


# ---------------------------------------------------------------- 5 and 6: nothing twice

TWICE = r"""
import hashlib
t = B.tray_new("add", args["kit"])
B.add_paths(t, [args["a"]])
for name, path in ((args["a_name"], args["a"]), (args["b_name"], args["b"]), (args["b_name"], args["b"])):
    data = open(path, "rb").read()
    iid, why = B.drop_start(t, name, len(data))
    import io
    B.drop_piece(t["id"], iid, 0, hashlib.sha256(data).hexdigest(), io.BytesIO(data), len(data))
    t = B.tray_load(t["id"])
t["ask"] = {"ticked": [i["id"] for i in t["items"]], "name": None, "make": None, "kind": None}
B.tray_save(t)
code = B.run_job(t["id"])
staged = B.tray_dir(t["id"]) / "staged"
print(json.dumps({"code": code, "job": B.job(t["id"]), "staged": sorted(os.listdir(staged)) if staged.is_dir() else []}))
"""


def check_nothing_twice(w, kit):
    f = photos(w, "Twice", 1, "b")[0]
    r1 = box(w, "add", kit.name, f)
    clash = w.work / "Review" / "Twice other" / "b1.jpg"            # the same name, other bytes
    nb.other_bytes(f, clash, b"clash")
    got = [box(w, "add", kit.name, clash) for _ in range(3)]
    mine = [n for n in names(kit / "Photos") if n.startswith("b1")]
    case("a photo whose name is taken by another comes in ONCE under a free name, however often it is added again",
         r1.returncode == 0 and mine == ["b1 (2).jpg", "b1.jpg"] and sha(kit / "Photos" / "b1 (2).jpg") == sha(clash) and sha(kit / "Photos" / "b1.jpg") == sha(f)
         and "Done. 1 added." in got[0].stdout and all("already there" in g.stdout for g in got[1:]), (mine, got[1].stdout[-200:]))
    a, b = photos(w, "Twice box", 2, "t")
    code, out, said = py(w, "import os\n" + TWICE, {"kit": kit.name, "a": str(a), "a_name": "t1.jpg", "b": str(b), "b_name": "t2.jpg"})
    mine = [n for n in names(kit / "Photos") if n.startswith("t")]
    case("inside one box: the same file chosen and also dragged in, and one dragged in twice, each land once",
         out and out["code"] == 0 and mine == ["t1.jpg", "t2.jpg"] and "2 added; 2 already there" in out["job"]["words"], (mine, out and out["job"], said[-300:]))
    case("... and every staged copy (our own scratch) is cleared", out and out["staged"] == [], out and out["staged"])


def check_vault(w, kit):
    code, v, said = py(w, "import vault; k, made = vault.ensure(); vault.relist(k, quick=True); print(json.dumps({'kit': k.name}))")
    vk = w.content / (v or {}).get("kit", "none")
    own = sorted(p for p in (kit / "Photos").iterdir() if p.suffix.lower() == ".jpg")[0]      # a photo the vault has from this shoot
    src = w.work / "Review" / "For the vault" / own.name
    src.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(str(own), str(src))
    before = names(vk / "Photos")
    r = box(w, "add", vk.name, src)
    # (since the lanes were joined: My vault POINTS at what is chosen, vault.point; only a file DRAGGED in is copied)
    case("adding to My vault a photo it already has from a shoot's post kit: not taken a second time, and said so",
         r.returncode == 0 and names(vk / "Photos") == before and "already in your library" in r.stdout and "1 already there" in r.stdout, (r.stdout[-300:], names(vk / "Photos")))
    fresh = photos(w, "For the vault new", 1, "v")[0]
    r = box(w, "add", vk.name, fresh)
    try:
        pts = (vk / ".kit" / "vault-points.json").read_text(encoding="utf-8")
    except OSError:
        pts = ""
    case("... a photo no shoot has is POINTED at where it is: on the vault's record, said plainly, and not copied into the vault's Photos",
         r.returncode == 0 and "v1.jpg" not in names(vk / "Photos") and "v1.jpg" in pts and "Added 1 photo to your library" in r.stdout and "nothing was copied or moved" in r.stdout
         and fresh.is_file(), r.stdout[-200:])
    # a file DRAGGED into the box has no place of its own to point at (a page is only given its bytes): that one is
    # still copied into the vault's own Photos, checked, and our staged scratch copy is cleared
    drag = photos(w, "For the vault dragged", 1, "d")[0]
    code, out, said = py(w, "import os\n" + DRAGGED, {"kit": vk.name, "f": str(drag), "name": "d1.jpg"})
    case("... a photo DRAGGED into the vault's box is copied into the vault's own Photos, byte for byte (there is nowhere to point), and the staged copy cleared",
         out and out["code"] == 0 and "d1.jpg" in names(vk / "Photos") and sha(vk / "Photos" / "d1.jpg") == sha(drag) and out["staged"] == [] and "d1.jpg" not in
         (vk / ".kit" / "vault-points.json").read_text(encoding="utf-8"), (out, said[-300:]))
    code, out2, said2 = py(w, "B.VAULT_POINTS = False\n" + CHOSEN, {"kit": vk.name, "f": str(photos(w, "For the vault copied", 1, "c")[0])})
    case("... and the switch (new_kit_box.VAULT_POINTS) is what makes it point: off, a chosen photo is copied as before",
         out2 and out2["code"] == 0 and "c1.jpg" in names(vk / "Photos"), (out2, said2[-300:]))


DRAGGED = r"""
import hashlib, io
t = B.tray_new("vault", args["kit"])
data = open(args["f"], "rb").read()
iid, why = B.drop_start(t, args["name"], len(data))
B.drop_piece(t["id"], iid, 0, hashlib.sha256(data).hexdigest(), io.BytesIO(data), len(data))
t = B.tray_load(t["id"])
t["ask"] = {"ticked": [i["id"] for i in t["items"]], "name": None, "make": None, "kind": None}
B.tray_save(t)
code = B.run_job(t["id"])
staged = B.tray_dir(t["id"]) / "staged"
print(json.dumps({"code": code, "job": B.job(t["id"]), "staged": sorted(os.listdir(staged)) if staged.is_dir() else []}))
"""
CHOSEN = r"""
t = B.tray_new("vault", args["kit"])
B.add_paths(t, [args["f"]])
t["ask"] = {"ticked": [i["id"] for i in t["items"]], "name": None, "make": None, "kind": None}
B.tray_save(t)
code = B.run_job(t["id"])
print(json.dumps({"code": code, "job": B.job(t["id"])}))
"""


# ---------------------------------------------------------------- the pages (a page server; no Chrome)

def wait_job(w, tid, secs=60):
    end = time.time() + secs
    j = {}
    while time.time() < end:
        j = w.get_json("/box-status?tray=" + tid)[1] or {}
        if j.get("state") in ("done", "stopped", "taken"):
            return j
        time.sleep(0.3)
    return j


def check_folder_note(w, src):
    code, d = post(w, "/box-open", {"mode": "kit"})
    code, d = post(w, "/box-choose", {"tray": d["tray"], "what": "folder"})
    case("Choose a folder NAMES what it left where it is (a TIFF and a RAW), in the box's note", code == 200 and d.get("ok")
         and "big.tif" in d.get("note", "") and "IMG_0001.CR3" in d["note"] and "2 left where they are" in d["note"] and str(w.work) not in json.dumps(d), d.get("note"))


def check_standing_pages(w, src):
    kit = w.content / "Single posts"
    f = photos(w, "Pages", 5, "p")
    made = {}
    for kind, files in (("photos", f[0:2]), ("carousel", f[2:4]), ("stories", f[4:5]), ("talking", [src / "talk.mp4"])):
        if kind == "talking" and sys.platform != "darwin":
            continue
        c, o, s = make(w, mode="single", files=[str(x) for x in files], kind=kind)
        made[kind] = (o or {}).get("tray")
    raw = {p["id"]: p for p in nb.singles(w).get("raw") or []}
    P = {k: raw.get(t, {}) for k, t in made.items()}
    q = quote(kit.name)
    # ---- 7: the reel page
    code, d = post(w, "/single-open", {"id": P["photos"]["id"]})
    # (v36 fix round) a single post's page is its own address, &reel=<its reel> (single_posts.page_for); the bare kind
    # address settles there with a 303 (reel_page._standing_page)
    c0, page = w.http("GET", (d or {}).get("url") or ("/reel.html?kit=" + q + "&kind=photos"))
    case("in the standing kit the reel page does not show the Your reels bar", c0 == 200 and b"id='reels' style='display:none'" in page, c0)
    c1, other = w.http("GET", "/reel.html?kit=" + quote(nb.A) + "&kind=photos")
    case("... every other post kit's reel page shows it as ever", c1 == 200 and b"<div class='reels' id='reels'>" in other, c1)
    n0 = len(json.loads((kit / ".kit" / "reel-page.json").read_text(encoding="utf-8")).get("versions", []))
    c_new, d_new = post(w, "/reel-version", {"kit": kit.name, "op": "new", "kind": "photos"})
    c_sw, d_sw = post(w, "/reel-version", {"kit": kit.name, "op": "switch", "id": "v1"})
    n1 = len(json.loads((kit / ".kit" / "reel-page.json").read_text(encoding="utf-8")).get("versions", []))
    case("a page can't start a reel there (it would be no single post's, showing every single post's photos), nor switch to another's",
         c_new == 409 and c_sw == 409 and n0 == n1 and "+ Single post" in (d_new or {}).get("words", ""), (c_new, d_new, c_sw))
    code, d = post(w, "/single-open", {"id": P["photos"]["id"]})
    st = w.get_json("/reel-state?kit=" + q)[1] or {}
    mine = set(nb.py(w, "import single_posts as SP; k = SP.standing_kit(make=False); print(json.dumps(sorted(SP.scope(k, 'reel', args['r'])['photos'])))", {"r": P["photos"]["reel"]})[1] or [])
    case("... Single posts itself still opens each one, on its own photos", code == 200 and d.get("ok") and {x["n"] for x in st.get("photos", [])} == mine and len(mine) == 2, (d, mine))
    c_ok, d_ok = post(w, "/reel-version", {"kit": nb.A, "op": "rename", "id": "v1", "name": "Still works"})
    case("... and a shoot's own post kit starts, switches and renames reels as ever", c_ok == 200 and (d_ok or {}).get("ok"), (c_ok, d_ok))
    # ---- 8: the designer
    did = P["carousel"]["design"]
    c_d, d_d = post(w, "/design-new", {"kit": kit.name, "kind": "carousel", "name": "Loose design"})
    ds = w.get_json("/design-state?kit=" + q + "&design=" + did)[1] or {}
    case("a page can't start a design there (it would be no single post's)", c_d == 409 and "+ Single post" in (d_d or {}).get("words", ""), (c_d, d_d))
    case("... the designer lists only this single post's own design, and says it is a single post's",
         [x["id"] for x in ds.get("designs", [])] == [did] and ds.get("single_post") is True, ds.get("designs"))
    c_p, dpage = w.http("GET", "/design.html?kit=" + q + "&design=" + did)
    case("... its page is marked so (nothing on it starts another design) and carries the box", c_p == 200 and b"data-single='1'" in dpage and b"nkbPop" in dpage
         and b"<script src=" not in re.sub(rb"(?s)<script>.*?</script>", b"", dpage) and b"#new-design{display:none" in dpage, c_p)   # (v39: one of the inline scripts speaks of a script tag in a comment)
    c_o, opage = w.http("GET", "/design.html?kit=" + quote(nb.A))
    case("... a shoot's own designer is as it was", c_o == 200 and b"data-single=" not in opage and b"nkbPop" not in opage, c_o)
    # ---- 9: + Add photos from the single post's designer
    code, d = post(w, "/box-open", {"mode": "add", "kit": kit.name, "piece": "design:" + did})
    tid = (d or {}).get("tray")
    extra = photos(w, "Pages add", 1, "x")[0].read_bytes()
    code, ds0 = post(w, "/box-drop-start", {"tray": tid, "name": "added later.jpg", "size": len(extra)})
    iid = (ds0 or {}).get("id")
    c_piece, _ = post(w, f"/box-drop?tray={tid}&id={iid}&at=0&sha={hashlib.sha256(extra).hexdigest()}", None, raw=extra, ctype="application/octet-stream")
    code, mk = post(w, "/box-make", {"tray": tid, "ticked": [iid]})
    j = wait_job(w, tid)
    n_new = sheet(kit).get("added later.jpg")
    ds2 = w.get_json("/design-state?kit=" + q + "&design=" + did)[1] or {}
    post_now = next((p for p in nb.singles(w).get("raw") or [] if p["id"] == P["carousel"]["id"]), {})
    case("+ Add photos from a single post's designer (the box, for that design): the photo comes in and is numbered",
         c_piece == 200 and j.get("state") == "done" and n_new and "added later.jpg" in names(kit / "Photos"), (j, n_new))
    case("... it joins THAT single post, so its tray shows it; no other single post gets it", "added later.jpg" in post_now.get("photos", [])
         and n_new in [x["n"] for x in ds2.get("photos", [])]
         and n_new not in [x["n"] for x in (w.get_json("/reel-state?kit=" + q)[1] or {}).get("photos", [])], ([x["n"] for x in ds2.get("photos", [])], post_now.get("photos")))
    case("... a page that names anything else as the piece is refused", post(w, "/box-open", {"mode": "add", "kit": kit.name, "piece": "../x"})[0] == 400
         and post(w, "/box-open", {"mode": "kit", "piece": "reel"})[0] == 400)
    case("a first visit never makes a design there: the stories designer of a kit with one stories single post lists that one only",
         [x["id"] for x in (w.get_json("/design-state?kit=" + q + "&kind=stories")[1] or {}).get("designs", [])] == [P["stories"]["design"]])
    # ---- 10: the talking page
    if "talking" in P:
        ts = w.get_json("/talking-state?kit=" + q)[1] or {}
        case("the talking page shows a talking single post its own photos (none here), not every single post's",
             ts.get("ok") and ts.get("photos") == [] and all(v.get("name") == "talk.mp4" for v in ts.get("videos", [])), (ts.get("photos"), ts.get("videos")))
        c_t, d_t = post(w, "/talking-version", {"kit": kit.name, "op": "new"})
        case("... and a page can't start another talking reel there", c_t == 409 and "+ Single post" in (d_t or {}).get("words", ""), (c_t, d_t))
        c_tp, tpage = w.http("GET", "/talking.html?kit=" + q)
        case("... its page hides the Your talking reels bar and carries the box for + Add more photos", c_tp == 200 and b"data-single='1'" in tpage and b"/box.js" in tpage
             and b"id='reels' style='display:none'" in tpage, c_tp)
    else:
        nb.skip("the talking page in the standing kit: a Mac only")
    # ---- 11: the posting queue
    p = kit / ".kit" / "reel-page.json"
    r = json.loads(p.read_text(encoding="utf-8"))
    r.setdefault("made", []).append({"project": "Review reel", "version": P["photos"]["reel"], "when": "2026-12-01T10:00:00"})
    p.write_text(json.dumps(r), encoding="utf-8")
    code, dq = post(w, "/words-queue", {"kit": kit.name, "piece": "reel", "reel": P["photos"]["reel"]})
    queue = json.loads((w.home / "posting.json").read_text(encoding="utf-8")) if (w.home / "posting.json").exists() else {"pieces": []}
    mine = [x for x in queue.get("pieces", []) if isinstance(x, dict) and str(x.get("kit", "")).endswith("Single posts")]
    case("a single post's reel added to the posting queue brings NO \"Single posts carousel\" with it", code == 200 and (dq or {}).get("ok")
         and [x["kind"] for x in mine] == ["reel"], (code, dq, [(x["id"], x["kind"]) for x in mine]))
    code, dr = post(w, "/single-rename", {"id": P["photos"]["id"], "name": "Garcia teaser"})
    queue = json.loads((w.home / "posting.json").read_text(encoding="utf-8"))
    mine = [x for x in queue.get("pieces", []) if isinstance(x, dict) and str(x.get("kit", "")).endswith("Single posts")]
    vers = {v["id"]: v["name"] for v in (w.get_json("/reel-state?kit=" + q)[1] or {}).get("versions", [])}
    case("a rename on the Single posts page reaches the reel's own name and the posting queue", code == 200 and (dr or {}).get("ok")
         and vers.get(P["photos"]["reel"]) == "Garcia teaser" and [x.get("reel_name") for x in mine] == ["Garcia teaser"], (vers, [x.get("reel_name") for x in mine]))
    # (v39: the posting page is the calendar's Grid view; a post is there once it has a day)
    c_p, d_p = post(w, "/ideas", {"action": "put", "kit": kit.name, "what": "reel", "reel": P["photos"]["reel"]})
    c_q, qstate = w.http("GET", "/calendar-state")
    case("... so the posting page says the name they gave it", c_q == 200 and b"Garcia teaser" in qstate, (c_q, qstate[:300]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=9872)
    ap.add_argument("--work")
    a = ap.parse_args()
    if sys.platform != "darwin":
        nb.skip("the review of the box and Single posts: this test's pretend kits are drawn with the Mac's own sips")
        return 0
    keep = bool(a.work)
    base = Path(a.work) if a.work else Path(tempfile.mkdtemp(prefix="hf-boxr-", dir="/private/tmp"))
    work = base / "w"
    work.mkdir(parents=True, exist_ok=True)
    w = v28.World(work, a.port)
    w.env.update(STUDIO_NO_WINDOWS_FOR_TESTS="1", STUDIO_CARD_FOR_TESTS="none", PHOTO_WORDS_PRETEND="none", STUDIO_FIRST_DESIGN_FOR_TESTS="plain",
                 REMINDERS_BACKEND="none")
    w.env.pop("STUDIO_PICK_FILES_FOR_TESTS", None)
    os.environ.update(STUDIO_HOME=str(w.home), STUDIO_TODAY=v28.TODAY, STUDIO_NO_WINDOWS_FOR_TESTS="1", STUDIO_CARD_FOR_TESTS="none", PHOTO_WORDS_PRETEND="none")
    os.environ.pop("STUDIO_PICK_FILES_FOR_TESTS", None)
    try:
        w.build()
        for k in (nb.A, nb.B):
            w.previews(k)
        sys.path.insert(0, str(SCRIPTS))
        import new_kit_box
        case("the test's own scratch home, never the real one", Path(new_kit_box.HOME) == w.home and str(Path.home() / ".studio") != str(new_kit_box.HOME))
        src = nb.exports(w)
        code, out, said = make(w, mode="kit", folder=str(src), name="Review kit")
        kit = next((w.content / n for n in names(w.content) if n.startswith("Review kit")), None)
        if not case("a post kit to work on", bool(out and out["code"] == 0 and kit), said[-300:]) or kit is None:
            return v28.summary()
        group("1. what can't be reached is said, and waited for", check_gone, w, kit)
        group("2. a run cut off whose originals are away is not given up", check_cut_off_away, w)
        group("3. the log first, for the kit itself", check_log_first, w)
        group("4. a single post that missed a file", check_single_retry, w)
        group("6. nothing twice", check_nothing_twice, w, kit)
        group("5. the vault never takes a photo it has from a shoot", check_vault, w, kit)
        # a plain, empty posting queue (the pretend world's own has odd pieces on purpose, for other tests)
        (w.home / "posting.json").write_text(json.dumps({"interval": None, "reminded": {}, "pieces": []}), encoding="utf-8")
        w.start(STUDIO_PICK_FOLDER_FOR_TESTS=str(src))
        group("12. Choose a folder names what it left", check_folder_note, w, src)
        group("7 to 11. the standing kit's pages", check_standing_pages, w, src)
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
