#!/usr/bin/env python3
"""The talking reel on a post kit that POINTS at its photos and videos (ours, kit points).

    python3 tests/guard.py 800 python3 tests/kit_points_talking_check.py
    lockf -k /private/tmp/hf-chrome.lock python3 tests/guard.py 3000 python3 tests/kit_points_talking_check.py --chrome

A scratch Assistant and one pretend drive ("G PAPA"), never the real one: pretend photos and tiny self-made videos on
it, a post kit made from them by the Assistant's own command, and the talking reel's pages and commands driven with
the drive in, pulled and back:
  * Choose video points (no Talking folder, no link, no copy); Edit my video runs its job (the pretend transcriber);
  * placing, saving, show, photos, status and listen; Make it in CapCut into a pretend CapCut folder;
  * the drive pulled: nothing is gone, changed or empty, what needs no file still works, and what does need one stops
    first, names the drive and writes nothing; back in, it all goes on;
  * the video saved again, its folder renamed, in the cloud, the kit's record not readable;
  * an older kit: no strip, its own words, its Talking folder, its file in place.
--chrome: the same page in a hidden Chrome (the strip, the Add buttons, Make it in CapCut with the drive out).
KIT_POINTS_SCRIPTS_FOR_TESTS points it at another copy of the scripts. PASS, FAIL or SKIP; exit 1 on a FAIL. A Mac.
"""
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

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPTS = Path(os.environ.get("KIT_POINTS_SCRIPTS_FOR_TESTS") or ROOT / "plugins" / "the-engine" / "skills" / "studio-manager" / "scripts").resolve()
REEL = SCRIPTS.parent.parent / "assistant-make-a-reel" / "scripts"
CLIP = HERE / "fixtures" / "loud-tone-3s.mp4"
CHROME = "--chrome" in sys.argv
if sys.platform != "darwin" or not Path("/usr/bin/sips").exists():
    print("SKIP  the pretend photos are drawn with the Mac's own sips; nothing was checked here.")
    sys.exit(0)
sys.path.insert(0, str(HERE))

TMP = Path(tempfile.mkdtemp(prefix="hf-kp-talk-", dir="/private/tmp")).resolve()
DRIVE, DRIVES, CLOUD = TMP / "mnt" / "G PAPA", TMP / "drives.json", TMP / "cloud.json"
CONTENT = TMP / "one" / "The Assistant" / "Your Content"
PRETEND, STORE = TMP / "pretend.json", TMP / "capcut"
os.environ.update(
    STUDIO_HOME=str(TMP / "one" / "studio"), HOME=str(TMP / "home"), STUDIO_DRIVES_FOR_TESTS=str(DRIVES), STUDIO_CLOUD_FOR_TESTS=str(CLOUD),
    STUDIO_NO_WINDOWS_FOR_TESTS="1", STUDIO_IDEAS_POPUP_FOR_TESTS="off", STUDIO_KIT_POINTS_NO_JOB_FOR_TESTS="1", STUDIO_FIRST_DESIGN_FOR_TESTS="plain",
    FACES_PRETEND="none", PHOTO_WORDS_PRETEND="none", REMINDERS_BACKEND="none", PYTHONIOENCODING="utf-8", TALKING_NO_REAL="1",
    TALKING_TRANSCRIBER="pretend", TALKING_PRETEND=str(PRETEND), ASSISTANT_TEST_TALKING_STORE=str(STORE), ASSISTANT_TEST_CAPCUT="1")
for _k in ("STUDIO_PICK_FILES_FOR_TESTS", "STUDIO_BOX_COPIES_FOR_TESTS", "ASSISTANT_NO_AVFOUNDATION", "ASSISTANT_NO_AFCONVERT", "ASSISTANT_TEST_TALK_LIMITS"):
    os.environ.pop(_k, None)
(TMP / "home").mkdir()
STORE.mkdir()
CLOUD.write_text('{"cloud": []}')
FAILS, COUNT = [], [0]


def case(what, ok, got=None):
    COUNT[0] += 1
    print(("PASS  " if ok else "FAIL  ") + what + ("" if ok or got is None else f"\n        got: {str(got)[:900]}"), flush=True)
    if not ok:
        FAILS.append(what)
    return ok


def group(name):
    print("\n" + name, flush=True)


def forget():
    KP = sys.modules.get("kit_points")
    if KP is not None:
        KP.forget_drives()
        KP._STATUS.clear()
        KP._SAME.clear()
        KP._CACHE.clear()


def plug():
    DRIVE.mkdir(parents=True, exist_ok=True)
    DRIVES.write_text(json.dumps([{"path": str(DRIVE), "name": "G PAPA", "id": "GP-1", "total": 10 ** 12, "free": 10 ** 11}]))
    forget()


def unplug():
    DRIVE.rename(TMP / "mnt" / "pulled")
    DRIVES.write_text("[]")
    forget()


def replug():
    (TMP / "mnt" / "pulled").rename(DRIVE)
    plug()


def cmd(script, *args, **env):
    r = subprocess.run([sys.executable, str(script), *args], capture_output=True, text=True, encoding="utf-8", env=dict(os.environ, **env))
    return r.returncode, (r.stdout + r.stderr).strip()


def talk(*args):
    return cmd(SCRIPTS / "talking_rec.py", *args)


def raw(p):
    try:
        return Path(p).read_bytes()
    except OSError:
        return None


def tree(d):
    """Every file under a folder with its bytes' length and time (the originals must never move or change)."""
    return {str(p.relative_to(d)): (p.stat().st_size, p.stat().st_mtime_ns) for p in sorted(Path(d).rglob("*")) if p.is_file()}



def record(kit):
    """The kit's records, byte for byte (its small copies, and the logs and locks of a look, left out)."""
    return {p.name: raw(p) for p in sorted((kit / ".kit").iterdir()) if p.is_file() and p.suffix == ".json" and not p.name.startswith("kit-points-warm")}


def no_path(obj):
    s = json.dumps(obj, ensure_ascii=False, default=str) if not isinstance(obj, str) else obj
    return str(TMP) not in s and "/private/" not in s


def pick(*files):
    os.environ["STUDIO_PICK_FILES_FOR_TESTS"] = json.dumps([str(f) for f in files])


def a_clip(dst, tag):
    Path(dst).parent.mkdir(parents=True, exist_ok=True)
    Path(dst).write_bytes(CLIP.read_bytes() + b"\0\0\0\x10free" + tag.ljust(8, b".")[:8])
    return Path(dst)


def wait(cond, seconds=90):
    end = time.time() + seconds
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.2)
    return bool(cond())


SAID = "Testing the camera here. We were at the beach. It was a lovely day.".split()


# ---- the pretend Assistant
plug()
r = subprocess.run([sys.executable, str(HERE / "fake_kit.py"), str(TMP / "one"), "--photos", "12", "--name", "Old beach"], capture_output=True, text=True, env=dict(os.environ))
OLD = next((d for d in CONTENT.iterdir() if d.name.endswith("Old beach")), None) if CONTENT.is_dir() else None
if r.returncode:
    OLD = None
if OLD is None:
    print("FAIL  the pretend older kit could not be made: " + (r.stdout + r.stderr)[-600:])
    sys.exit(1)
SRC = DRIVE / "Exports" / "Rachel"
SRC.mkdir(parents=True)
for p in sorted(x for x in (OLD / "Photos").iterdir() if x.suffix == ".jpg" and "sideways" not in x.name)[:4]:
    (SRC / p.name).write_bytes(p.read_bytes() + b"\nrachel")
a_clip(SRC / "waves.mp4", b"waves")
SAYS = a_clip(DRIVE / "Clips" / "me talking.mp4", b"talking")
code, out = cmd(SCRIPTS / "new_kit_box.py", "new", "Rachel Family", str(SRC))
KIT = next((d for d in CONTENT.iterdir() if "Rachel Family" in d.name), None)
if KIT is None:
    print("FAIL  the pointing kit could not be made: " + out[-600:])
    sys.exit(1)

sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(REEL))
import arrange            # noqa: E402
import kit_points as KP   # noqa: E402
import talking_rec as TR  # noqa: E402
import talking_page as TP  # noqa: E402


def state(kit=None):
    forget()
    return TP.state(kit or KIT)


def load(kit=None):
    return TR.load(kit or KIT)


def made():
    return sorted(p.name for p in STORE.iterdir() if p.is_dir() and not p.name.startswith("."))


def make(kit=None, dry=False):
    """Make it in CapCut from the page, waited for: (code, answer, how it ended)."""
    forget()
    kit = kit or KIT
    code, ans = TP.make_from_page({"kit": kit.name, "dry": dry} if dry else {"kit": kit.name})
    end = None
    if ans.get("ok"):
        wait(lambda: (TR.make_for_page(kit) or {}).get("state") not in ("queued", "running"), 90)
        end = TR.make_for_page(kit)
    return code, ans, end


def save(saved, base=None):
    forget()
    return TP.save_from_page({"kit": KIT.name, "base": TR._rev(load()) if base is None else base, "page": "testpage0001", "saved": saved})


def the_script():
    group("Choose video, and Edit my video, with the drive in")
    case("the kit points: no Photos, Footage or Talking folder", KP.is_pointing(KIT) and sorted(os.listdir(KIT)) == [".kit"], os.listdir(KIT))
    before = tree(DRIVE)
    s = state()
    case("the page's state with no talking video: the footage video is counted, none is listed as talking", s.get("ok") and s["videos"] == [] and s["footage"] == 1
         and len(s["photos"]) == 4, {k: s.get(k) for k in ("videos", "footage")})
    pick(SAYS)
    code, a = TP.choose_video({"kit": KIT.name})
    case("Choose video: pointed at, by name; no Talking folder is made, nothing is linked or copied", (code, a) == (200, {"ok": True, "name": "me talking.mp4"})
         and sorted(os.listdir(KIT)) == [".kit"] and SAYS.stat().st_nlink == 1 and [v["name"] for v in KP.videos(KIT, "talking")] == ["me talking.mp4"], (a, os.listdir(KIT)))
    r0 = raw(KIT / ".kit" / "kit-points.json")
    case("... chosen a second time: the same answer, nothing written", TP.choose_video({"kit": KIT.name}) == (200, {"ok": True, "name": "me talking.mp4"})
         and raw(KIT / ".kit" / "kit-points.json") == r0)
    inside = a_clip(CONTENT / "inside.mp4", b"inside")
    pick(inside)
    code, a = TP.choose_video({"kit": KIT.name})
    case("... one inside the Assistant's own folder: refused in its own words, nothing written", a == {"ok": False, "words": TP.POINTS_CHOSE_INSIDE}
         and raw(KIT / ".kit" / "kit-points.json") == r0, a)
    inside.unlink()
    code, a = TP.open_talking({"kit": KIT.name})
    case("the older Add my video route makes and opens no folder on this kit", a == {"ok": False, "words": TP.POINTS_NO_FOLDER} and sorted(os.listdir(KIT)) == [".kit"], a)
    s = state()
    v = (s.get("videos") or [{}])[0]
    case("it is listed with its length read, and no path", len(s["videos"]) == 1 and v.get("name") == "me talking.mp4" and 2.5 < float(TR.list_talks(KIT)[0]["facts"].get("length") or 0) < 3.5 and no_path(s), s.get("videos"))
    PRETEND.write_text(json.dumps({"words": [{"w": w, "start": round(0.1 + i * 0.19, 3), "end": round(0.1 + i * 0.19 + 0.15, 3), "conf": 0.9} for i, w in enumerate(SAID)], "ondevice": True}))
    key = KP.videos(KIT, "talking")[0]["key"]
    unplug()
    rec0 = record(KIT)
    code, a = TP.start_from_page({"kit": KIT.name, "video": key})
    case("THE DRIVE PULLED, Edit my video on a video with no script: stopped before anything, the drive named, nothing written",
         a.get("ok") is False and a.get("why") == "points" and "G PAPA" in a["words"] and "Plug it in" in a["words"] and record(KIT) == rec0 and no_path(a), (a, [k for k in record(KIT) if record(KIT)[k] != rec0.get(k)]))
    replug()
    code, a = TP.start_from_page({"kit": KIT.name, "video": key})
    ok = wait(lambda: (TR.settle(KIT), load().get("status"))[1] in ("ready", "problem") and not TR.job_running(KIT))
    rec = load()
    case("plugged back in, Edit my video: the job makes the script from the file where it is", a.get("ok") is True and ok and rec.get("status") == "ready" and rec.get("video_key") == key
         and len(rec.get("words") or []) == len(SAID), (a, rec.get("status"), rec.get("problem")))
    case("... its small copy is in the kit's hidden folder, and the kit still has no other folder", TR.preview_for(KIT) is not None and sorted(os.listdir(KIT)) == [".kit"])
    case("nothing on the drive was changed, moved or added", tree(DRIVE) == before)
    return key


def unmeasured():
    """The script as one made before pauses were measured: no quiet kept, not closed by the sound."""
    for name in ("talking-words.json", "talking.json"):
        p = KIT / ".kit" / name
        p.write_text(re.sub(r'"tight": true', '"tight": false', re.sub(r'"quiet":', '"was_quiet":', p.read_text(encoding="utf-8"))), encoding="utf-8")


def placing(key):
    group("placing, saving and the commands, with the drive in")
    fkey = KP.videos(KIT, "footage")[0]["key"]
    nums = [r["n"] for r in arrange.sheet_rows(KIT)]
    code, p = talk("photos", "Rachel")
    case("`photos`: the numbers and the video to place, no folder named, no path to their photos", code == 0 and "waves.mp4" in p and "used where they are" in p and "Their photos: /" not in p
         and str(DRIVE) not in p, p[-900:])
    f = TMP / "place.json"
    f.write_text(json.dumps({"shots": [{"a": 4, "b": 6, "ns": nums[:2], "spot": "full"}, {"a": 9, "b": 11, "v": fkey, "from": 0.5, "spot": "full"}]}))
    code, p = talk("place", "Rachel", "--file", str(f), "--replace")
    shots = load().get("shots") or []
    case("`place`: photos and the footage video land on their words", code == 0 and [(x.get("ns"), x.get("v")) for x in shots] == [(nums[:2], None), ([], "waves.mp4")], (p[-500:], shots))
    s = state()
    x = [x for x in s["shots"] if x.get("v")]
    case("the page has the stretch with its video's key and shape, not gone", len(x) == 1 and x[0]["v"].get("key") == fkey and not x[0]["v"].get("gone") and x[0]["v"].get("w"), x)
    code, a = save({"shots": s["shots"]})
    case("sent back as it came: accepted, nothing changed", code == 200 and a.get("ok") and [x.get("v") for x in load()["shots"]] == [x.get("v") for x in shots], a.get("words"))
    code, p = talk("status", "Rachel")
    case("`status`: the video and where it is used from, no folder", code == 0 and "me talking.mp4" in p and "used where they are" in p and "folder" not in p.split("Video:")[0], p)
    unmeasured()
    code, p = talk("listen", "Rachel")
    case("`listen` measures the pauses from the file where it is", code == 0 and p.startswith("Done: the pauses are closed by the sound now"), p)
    return fkey, nums


def pulled(key, fkey, nums):
    group("THE DRIVE PULLED: what needs no file goes on, what does stops first")
    s0 = state()
    mark = s0["mark"]
    unplug()
    s = state()
    case("the state is the same state: the video, its script, the stretches, the photos; nothing gone, changed or empty", s.get("ok") and s.get("video_state") == "away"
         and [v["name"] for v in s["videos"]] == ["me talking.mp4"] and len(s["photos"]) == 4 and all(p["have"] and not p["missing"] for p in s["photos"])
         and s["shots"] == s0["shots"] and s["rec"]["words"] == s0["rec"]["words"] and s["footage"] == 1, {k: s.get(k) for k in ("ok", "video_state", "videos", "shots", "footage")} if not s.get("ok") or s.get("shots") != s0["shots"] else {"vs": s.get("video_state"), "photos": s["photos"]})
    case("... the video's length is still known", 2.5 < float(TR.list_talks(KIT)[0]["facts"].get("length") or 0) < 3.5)
    case("... and the strip's answer names the drive, with no path", (s.get("pts") or {}).get("state") == "away" and "G PAPA" in s["pts"]["words"] and no_path(s), s.get("pts"))
    case("... its mark moved, so an open page looks again by itself", s["mark"] != mark)
    case("... the small copy of the talking video is still served", TR.preview_for(KIT) is not None)
    h = TP.page_html(KIT.name)
    case("the page opens, with the strip under its bar and no path", "id='kpStrip'" in h and h.index("kpStrip") < h.index("class='head'") and "G PAPA" in h and no_path(h))
    code, a = save({"cut": [[0, 1]]})
    case("cutting words on the page: saved", code == 200 and a.get("ok") and load()["cut"] == [[0, 1]], a.get("words"))
    code, a = save({"shots": s["shots"], "cut": []})
    case("a save that carries the stretches keeps the footage video's", code == 200 and a.get("ok") and [x.get("v") for x in load()["shots"]] == [None, "waves.mp4"], load().get("shots"))
    code, p = talk("photos", "Rachel")
    case("`photos` lists the same photos and videos and says where things stand", code == 0 and "waves.mp4" in p and "it can still be placed" in p and "Right now: " in p and "G PAPA" in p and "no videos" not in p, p[-900:])
    f = TMP / "place.json"
    code, p = talk("place", "Rachel", "--file", str(f), "--replace")
    case("`place` still places them (their lengths were kept)", code == 0 and [x.get("v") for x in load()["shots"]] == [None, "waves.mp4"], p)
    for c in ("show", "status"):
        code, p = talk(c, "Rachel")
        case(f"`{c}` still answers, and never says it has gone or was exported again", code == 0 and "no longer" not in p and "exported again" not in p and ("G PAPA" in p or c == "show"), p[:700])
    unmeasured()
    b = record(KIT)
    code, p = talk("listen", "Rachel")
    case("`listen` stops before measuring, names the drive, writes nothing", code != 0 and "G PAPA" in p and record(KIT) == b, p)
    code, a = TP.start_from_page({"kit": KIT.name, "video": key})
    case("Edit my video on the video it is already on: its script is there, so nothing is asked of the drive", a == {"ok": True, "already": True}, a)
    m, b = made(), record(KIT)
    code, a, end = make()
    case("MAKE IT IN CAPCUT: stopped before anything is made, the drive named, one line, no path", a.get("ok") is False and a.get("why") == "points" and "G PAPA" in a["words"]
         and "\n" not in a["words"] and made() == m and record(KIT) == b and no_path(a), (a, end))
    code, p = cmd(REEL / "talking_make.py", "make", "--kit", str(KIT), "--store", str(STORE), "--ignore-open")
    case("... from the chat the same: one STOP line naming the drive, nothing made", code == 2 and p.startswith("STOP: ") and "G PAPA" in p and len(p.splitlines()) == 1 and made() == m, p)
    case("... and the kit's records did not move", record(KIT) == b)
    ok, words = TR.can_make(KIT)
    case("... can_make says the same line", ok is False and "G PAPA" in words, words)
    replug()


def making(key, nums):
    group("back in: Make it in CapCut, and what each reel really needs")
    case("the state is as it was before the drive was pulled", state()["video_state"] == "here")
    code, a, end = make()
    case("made, and the one line says where the files must stay and names the drive", a.get("ok") and (end or {}).get("state") == "done" and len(made()) == 1
         and "G PAPA" in json.dumps(end, ensure_ascii=False) and no_path(end), (a, end))
    d = STORE / made()[0] if made() else STORE
    draft = raw(d / "draft_info.json") or b""
    case("the project uses the files where they are (the talking video, the footage video, the photos); nothing was copied into the kit", all(x in draft for x in
         (b"me talking.mp4", b"waves.mp4")) and b"/Exports/Rachel/" in draft.replace(b"\\/", b"/") and sorted(os.listdir(KIT)) == [".kit"])
    # a photo that is gone, on words that are all cut: not in the reel, so it stops nothing
    row = next(p for p in KP.load(KIT).values() if p.get("n") == nums[3])
    lost = Path(row["place"])
    lost.rename(TMP / "lost.jpg")
    f = TMP / "p2.json"
    f.write_text(json.dumps({"shots": [{"a": 4, "b": 6, "ns": nums[:2], "spot": "full"}, {"a": 8, "b": 8, "ns": [nums[3]], "spot": "full"}]}))
    talk("place", "Rachel", "--file", str(f), "--replace")
    code, a, end = make()
    case("a photo of this reel not where it was: stopped, said as this kit says it, nothing made", a.get("ok") is False and a.get("why") == "points" and a.get("find") is True and len(made()) == 1, (a, end))
    save({"cut": [[8, 8]]})
    code, a, end = make()
    case("... its words cut, the reel doesn't use it any more: made", a.get("ok") and (end or {}).get("state") == "done" and len(made()) == 2, (a, end))
    (TMP / "lost.jpg").rename(lost)
    save({"cut": []})
    # the drive pulled between the check and the writing: the plan stops by itself
    import talking_make
    unplug()

    def plan():
        real = TR.make_problem
        TR.make_problem = lambda kit, rec=None: None
        try:
            talking_make.plan_for(KIT)
            return "a plan"
        except talking_make.Stop as e:
            return e.code
        finally:
            TR.make_problem = real
    got = plan()
    case("the drive pulled between the check and the plan: the plan itself stops on it (never 'gone')", got == "points", got)
    replug()
    CLOUD.write_text(json.dumps({"cloud": [str(SAYS)], "offline": True}))
    forget()
    got = plan()
    case("... the same for a video that is only a placeholder of one in the cloud: it is never opened", got == "points", got)
    CLOUD.write_text('{"cloud": []}')
    forget()


def other_ways(key):
    group("in the cloud, moved, saved again, and a record that can't be read")
    CLOUD.write_text(json.dumps({"cloud": [str(SAYS)], "offline": True}))
    forget()
    s = state()
    code, a, _ = make()
    case("the talking video only in the cloud: the script stays, making waits and says so", s["video_state"] == "away" and s["rec"]["words"] and a.get("ok") is False and a.get("why") == "points" and a["words"], a)
    CLOUD.write_text('{"cloud": []}')
    SAYS.rename(SAYS.with_name("renamed.mp4"))
    s = state()
    code, a, _ = make()
    case("the file not where it was: the script stays, Make offers Find my photos", s["video_state"] == "gone" and len(s["videos"]) == 1 and s["rec"]["words"] and a.get("find") is True and "Talking folder" not in a["words"], a)
    SAYS.with_name("renamed.mp4").rename(SAYS)
    keep, st = SAYS.read_bytes(), SAYS.stat()
    SAYS.write_bytes(keep + b"\0\0\0\x08free")
    s = state()
    code, a, _ = make()
    case("the file saved again: not used until they say so (accept is offered), and the script isn't thrown away", s["video_state"] == "resaved" and a.get("ok") is False and a.get("accept") is True and s["rec"]["words"], (s["video_state"], a))
    code, b = TP.start_from_page({"kit": KIT.name, "video": key})
    case("... Edit my video then says the same, and starts nothing", b.get("ok") is False and b.get("accept") is True and not TR.job_running(KIT), b)
    KP.accept_changed(KIT)
    s = state()
    case("... once they chose Use the new versions: the script is the older file's, so the page asks for Edit my video again", s["video_state"] == "changed", s["video_state"])
    code, a, _ = make()
    case("... and Make says so in the page's own line", a.get("why") == "changed" and a["words"] == TR.make_line("changed"), a)
    SAYS.write_bytes(keep)
    os.utime(SAYS, ns=(st.st_atime_ns, st.st_mtime_ns))
    KP.accept_changed(KIT)
    case("... the first file put back and accepted: its script goes with it again", state()["video_state"] == "here", state()["video_state"])
    # the record itself
    talk("place", "Rachel", "--file", str(TMP / "place.json"), "--replace")
    rec = KIT / ".kit" / "kit-points.json"
    s0 = state()
    b = record(KIT)
    rec.chmod(0)
    (KIT / ".kit" / "kit-points.prev.json").chmod(0)
    try:
        forget()
        s = state()
        case("the kit's record can't be read: never an empty page; plain words, and the page keeps what it has", s.get("ok") is False and s.get("why") == "trouble" and s["words"] and no_path(s), s)
        code, a = save({"shots": s0["shots"]}, base=s0["rev"])
        case("... a save is refused, and the footage stretch isn't dropped", code == 503 and a.get("ok") is False and [x.get("v") for x in load()["shots"]] == [None, "waves.mp4"], (code, a))
        code, a = save({"cut": [[0, 0]]}, base=s0["rev"])
        case("... so is a cut, and nothing is written", code == 503 and a.get("ok") is False and a.get("words") and not load().get("cut"), (code, a))
        code, a = TP.start_from_page({"kit": KIT.name, "video": key})
        case("... Edit my video says why, and never 'it isn't in the folder'", a.get("ok") is False and a.get("why") != "gone", a)
        code, p = talk("status", "Rachel")
        case("... `status` never says the video has gone", "no longer" not in p and "none yet" not in p, p)
        ok, words = TR.can_make(KIT)
        case("... Make stops", ok is False and words, words)
    finally:
        rec.chmod(0o644)
        (KIT / ".kit" / "kit-points.prev.json").chmod(0o644)
        forget()
    case("... and nothing was written meanwhile; readable again, everything is back", record(KIT) == b and state()["shots"] == s0["shots"])


def the_face():
    group("where their face is (only a real look is ever kept)")
    unplug()
    case("the drive pulled: not looked for, nothing kept", TR.look_for_face(KIT, "me talking.mp4") is None and not any("face" in k for k in record(KIT)), [k for k in record(KIT) if "face" in k])
    replug()
    CLOUD.write_text(json.dumps({"cloud": [str(SAYS)], "offline": True}))
    forget()
    case("only a placeholder of it here, the video in the cloud: not opened either, nothing kept", TR.look_for_face(KIT, "me talking.mp4") is None and TR.face_known(KIT, "me talking.mp4", KP.videos(KIT, "talking")[0]["key"]) is None)
    CLOUD.write_text('{"cloud": []}')
    forget()


def older():
    group("an older kit is what it was")
    h = TP.page_html(OLD.name)
    case("its page has no strip, no mark and no box, and its own words", "kpStrip" not in h and "data-points" not in h and "/box.js" not in h and "Open my Footage folder" in h and "Add videos" not in h)
    h2 = TP.page_html(KIT.name)
    case("the pointing kit's page: no line of it names a folder there isn't", "data-points='1'" in h2 and "/box.js" in h2 and not re.search(r"(Talking|Footage|Photos) folder", re.sub(r"<script.*?</script>", "", h2, flags=re.S)),
         re.findall(r".{50}(?:Talking|Footage|Photos) folder.{30}", re.sub(r"<script.*?</script>", "", h2, flags=re.S)))
    pick(SAYS)
    code, a = TP.choose_video({"kit": OLD.name})
    case("Choose video puts the same file in its Talking folder, as ever", a == {"ok": True, "name": "me talking.mp4"} and (OLD / "Talking" / "me talking.mp4").is_file()
         and not (OLD / ".kit" / "kit-points.json").exists(), a)
    s = state(OLD)
    case("its state has no word of pointing", s.get("ok") and "pts" not in s and len(s["videos"]) == 1 and not any(k in s["videos"][0] for k in ("state", "away")), s.get("videos"))
    (OLD / "Talking" / "me talking.mp4").unlink()
    case("a video taken out of its folder is gone from the list, as ever", state(OLD)["videos"] == [])


# ---------------------------------------------------------------- in a browser

def browser():
    import chrome_drive
    port = next(p for p in range(9900, 9960) if not _busy(p))
    log = open(TMP / "server.log", "wb")
    srv = subprocess.Popen([sys.executable, str(SCRIPTS / "posting_queue.py"), "serve", "--port", str(port)], stdout=log, stderr=subprocess.STDOUT, env=dict(os.environ))
    base = f"http://127.0.0.1:{port}"
    try:
        if not wait(lambda: _busy(port), 40):
            case("the page server started", False, raw(TMP / "server.log"))
            return
        with chrome_drive.Chrome(work=str(TMP), size=(1280, 1000)) as c:
            url = base + "/talking.html?kit=" + quote(KIT.name)
            c.open(url)
            c.wait_for("!!(window.Talk && Talk.loaded && Talk.ready())", 30)
            case("the page raised nothing", not getattr(c, "errors", None), getattr(c, "errors", None))
            case("the page opens on its script, with no strip showing", c.js("document.getElementById('kpStrip').hidden") is True)
            opened = "!!document.getElementById('nkbPop') && document.getElementById('nkbPop').classList.contains('on')"
            c.js("document.getElementById('vpOpen').click(); 1")
            c.wait_for(opened, 15)
            case("Add videos (in the video pop-up) opens the one box, never a folder", c.js(opened) is True)
            c.open(url)
            c.wait_for("!!(window.Talk && Talk.loaded && Talk.ready())", 30)
            c.js("document.getElementById('addPhotos').click(); 1")
            c.wait_for(opened, 15)
            case("+ Add more photos opens it too, and says nothing of a folder", c.js(opened) is True and "folder" not in c.js("document.getElementById('addPhotosSay').textContent"))
            c.open(url)
            c.wait_for("!!(window.Talk && Talk.loaded && Talk.ready())", 30)
            unplug()
            c.wait_for("!document.getElementById('kpStrip').hidden", 30)
            say = c.js("document.querySelector('#kpStrip .kp-say').textContent")
            case("the drive pulled with the page open: the strip says so by itself and names the drive", "G PAPA" in say, say)
            time.sleep(4)
            case("... the script and its stretches stay on the page", c.js("Talk.ready() && Talk.SH.length") == 2 and c.js("Talk.SH.some(x => x.v && x.v.gone)") is False)
            btn = c.js("(() => { const b = [...document.querySelectorAll('button')].find(b => /Make it in CapCut/.test(b.textContent) && b.offsetParent); if (b) b.click(); return !!b; })()")
            c.wait_for("document.getElementById('result').textContent.length > 5", 20)
            say = c.js("document.getElementById('result').textContent")
            case("Make it in CapCut then: the line that names the drive, in the result box", btn and "G PAPA" in say and "Plug it in" in say and "/" not in say, say)
            replug()
            c.wait_for("document.getElementById('kpStrip').hidden", 30)
            case("plugged back in: the strip goes by itself", c.js("document.getElementById('kpStrip').hidden") is True)
            c.open(base + "/talking.html?kit=" + quote(OLD.name))
            c.wait_for("!!(window.Talk && Talk.loaded)", 30)
            case("an older kit's page has no strip and no box", c.js("!document.getElementById('kpStrip') && !window.open_new_kit_box") is True)
    finally:
        srv.terminate()                                    # the one server this test started, by its own handle
        try:
            srv.wait(15)
        except subprocess.TimeoutExpired:
            srv.kill()
        log.close()


def _busy(port):
    import socket
    with socket.socket() as s:
        s.settimeout(0.3)
        return s.connect_ex(("127.0.0.1", port)) == 0


def the_words():
    """ours (v41 fix): what the Assistant is told to say on a talking reel names the buttons the page really has:
    Choose video for the video (every post kit's page has it since its new step 1), never Add my video, never a drag."""
    group("the instructions name the page's own buttons")
    parts = SCRIPTS.parent / "parts"
    for f in (parts / "talking-reel.md", parts / "pages" / "talking-reel.md"):
        t = f.read_text(encoding="utf-8")
        low = t.lower()
        case(f"{f.parent.name}/{f.name}: no Add my video, and Choose video named", "Add my video" not in t and "**Choose video**" in t)
        case(f"{f.parent.name}/{f.name}: never tells them to drag a video or photos in",
             not any(w in low for w in ("drag in the video", "drag their video", "drag the video", "photos they drag in")), f.name)
        case(f"{f.parent.name}/{f.name}: + Add more photos on a post kit that points opens the box, not a folder",
             "post kit that points" in t and "box that adds photos" in t)
    case("the page itself says Choose video on a pointing kit", "Choose video" in TP.POINTS_WORDS["s1_say"])


def main():
    try:
        if not CHROME:
            the_words()                                 # ours (v41 fix)
        key = the_script()
        fkey, nums = placing(key)
        if CHROME:
            talk("editing", "Rachel", "--step", "done")     # the full edit asked for by Edit my video is done: the page shows it
            group("the page in a hidden Chrome")
            browser()
        else:
            the_face()
            pulled(key, fkey, nums)
            making(key, nums)
            other_ways(key)
            older()
    except Exception as e:  # noqa: BLE001
        import traceback
        case(f"the test ran to its end ({e.__class__.__name__}: {e})", False, traceback.format_exc()[-900:])
    print(f"\n{COUNT[0] - len(FAILS)} of {COUNT[0]} passed." + ("" if not FAILS else "\nFAILED:\n  " + "\n  ".join(FAILS)))
    if not FAILS and "--keep" not in sys.argv:
        shutil.rmtree(TMP, ignore_errors=True)
    else:
        print(f"(kept: {TMP})")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
