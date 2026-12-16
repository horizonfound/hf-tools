#!/usr/bin/env python3
"""The reel page, the footage look and the reel's own commands on a post kit that POINTS at its photos and videos
where they are (kit_points.py), with the drive in, pulled, and back.   # ours (kit points)

    python3 tests/guard.py 800 python3 tests/kit_points_reel_check.py [--work <a folder under /private/tmp to keep>] [--port 9741]
    lockf -k /private/tmp/hf-chrome.lock python3 tests/guard.py 3000 python3 tests/kit_points_reel_check.py --chrome      (the page itself too)

On pretend post kits, a pretend drive ("G PAPA") and tiny clips it makes itself, a scratch STUDIO_HOME, a pretend
CapCut folder and a page server on a scratch port. No window, never the real ~/.studio, /Volumes, CapCut
or ports 8790-8799. `KIT_POINTS_SCRIPTS_FOR_TESTS` may name another copy of the plugin's studio-manager/scripts
(with the reel skill beside it, as in the plugin): how each guard is seen to fail.

  * THE DRIVE IN: the videos are the record's (no Footage folder is ever made), the page carries the strip, a clip is
    added, a reel is planned and made into CapCut from the files where they are, the footage look reads them;
  * THE DRIVE PULLED: the same videos, the same clips, the same numbers; the small copies play; the watch step still
    plans; Make my reel, Save my video, the chat's make, reel.py make, a timing test, the footage look and steady.py
    stop with the drive's name and write nothing; a preview asked for meanwhile is never "failed"; nothing says "no
    footage" or "changed"; never a path;
  * BACK: all of it works again with nothing to do;
  * the vault lists a pointing shoot's videos with keys that never move; songs are only looked for in Music;
  * an older kit's page is byte for byte what it was without any of this.

Every line says PASS, FAIL or SKIP; exit 1 only when something FAILED. Python 3.9, standard library only. A Mac.
"""
import argparse
import http.client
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
sys.path.insert(0, str(HERE))
import kit_points_check as kpc  # noqa: E402
from kit_points_check import COUNT, FAILED, SCRIPTS, case, group, raw, skip, tree  # noqa: E402

REEL = SCRIPTS.parent.parent / "assistant-make-a-reel" / "scripts"
DRIVE = "G PAPA"


class Server:
    def __init__(self, w, port):
        self.w, self.want, self.proc, self.port = w, port, None, None

    def start(self):
        self.proc = subprocess.Popen([sys.executable, str(SCRIPTS / "posting_queue.py"), "serve", "--port", str(self.want)],
                                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=self.w.env)
        line = self.proc.stdout.readline()
        m = re.search(r"127\.0\.0\.1:(\d+)/", line)
        if not m:
            raise RuntimeError("the page server did not start (%r)" % line)
        self.port = int(m.group(1))
        import threading
        threading.Thread(target=lambda: [None for _ in self.proc.stdout], daemon=True).start()

    def stop(self):
        if self.proc is not None and self.proc.poll() is None:
            self.proc.terminate()
            self.proc.wait(timeout=10)

    def http(self, method, path, body=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=60)
        h = {"Host": "127.0.0.1:%d" % self.port}
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            h.update({"Content-Type": "application/json", "Origin": "http://127.0.0.1:%d" % self.port})
        c.request(method, path, body=data, headers=h)
        r = c.getresponse()
        got = r.read()
        c.close()
        try:
            j = json.loads(got.decode())
        except ValueError:
            j = None
        return r.status, j, got


def clean(w, s):
    """No path in what a page or the chat's plain words say."""
    s = s if isinstance(s, str) else json.dumps(s, ensure_ascii=False, default=str)
    return str(w.work) not in s and "/private/" not in s and ".kit/" not in s and "not-usable" not in s


def wait_for(fn, seconds=90):
    end = time.time() + seconds
    while time.time() < end:
        got = fn()
        if got:
            return got
        time.sleep(0.4)
    return fn()


def quiet_tree(kit, *but):
    """The kit's folder, without what a plain look at a page may write (locks, logs) and the names given."""
    return {k: v for k, v in tree(kit).items() if not re.search(r"\.lock$|photo-words|/\.{1}tmp|reel-preview|kit-points-cloud" + "".join("|" + b for b in but), str(k))}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--work")
    ap.add_argument("--port", type=int, default=9741)
    ap.add_argument("--chrome", action="store_true", help="the page itself too, in a hidden Chrome (then: lockf and guard.py 3000, as any Chrome test)")
    a = ap.parse_args()
    if sys.platform != "darwin" or not Path("/usr/bin/sips").exists():
        print("SKIP  the pretend photos are drawn with the Mac's own sips; nothing was checked here.")
        return 0
    if 8790 <= a.port <= 8799:
        print("STOP: that port is never used by a test.")
        return 2
    work = Path(a.work or tempfile.mkdtemp(prefix="hf-kpr-", dir="/private/tmp")).resolve()
    if Path("/private/tmp") not in work.parents:
        print("STOP: the work folder must be under /private/tmp.")
        return 2
    work.mkdir(parents=True, exist_ok=True)
    w = kpc.World(work)
    w.chrome = a.chrome
    os.environ.update(ASSISTANT_TEST_OPEN="front", ASSISTANT_TEST_CAPCUT="1")
    store = Path(os.environ["HOME"]) / "Movies" / "CapCut" / "User Data" / "Projects" / "com.lveditor.draft"
    store.mkdir(parents=True, exist_ok=True)
    w.env = dict(os.environ)
    sys.path.insert(0, str(SCRIPTS))
    sys.path.insert(0, str(REEL))
    srv = Server(w, a.port)
    try:
        run(w, srv, store)
    finally:
        srv.stop()
    print(f"\n{COUNT[0]} checks, {len(FAILED)} failed." + ("" if not FAILED else " " + "; ".join(FAILED)))
    print("Work folder:", work)
    return 1 if FAILED else 0


def check_page(w, srv, q, store):
    """The B-roll reel's own page in a hidden Chrome, the drive out when it opens and plugged in while it is open."""
    import chrome_drive
    group("the page itself, in a hidden Chrome")
    if not chrome_drive.find_chrome():
        return skip("no Chrome on this computer")
    strip = "(() => { const s = document.getElementById('kpStrip'); return s && !s.hidden ? s.textContent : ''; })()"
    made = lambda: sum(1 for x in store.iterdir() if x.is_dir() and not x.name.startswith("."))      # noqa: E731  (CapCut's own list and its copy aside)
    n0 = made()
    with chrome_drive.Chrome(work=str(w.work), size=(1280, 1000)) as c:
        # ours (v22 ci): a song chosen before the page has its record (held back here, slow on GitHub's Mac) is kept
        # once the record comes in, and saved; it used to be put back to the saved song with nothing said
        was_song = (srv.http("GET", "/reel-state?" + q)[1].get("saved") or {}).get("song")
        c.hold_requests("*reel-state*")
        c.open("http://127.0.0.1:%d/reel.html?%s&kind=broll" % (srv.port, q))
        c.wait_for("!!window.Reel && !!document.querySelector('#songSel')", 20)
        c.set_value("#songSel", "")
        c.let_go()
        c.wait_for("!!Reel.state()", 20)
        time.sleep(1.5)
        kept = c.js("JSON.stringify(Reel.song())")
        on_disk = c.js("fetch('/reel-state?' + Reel.q, {cache: 'no-store'}).then(r => r.json()).then(j => JSON.stringify((j.saved || {}).song))")
        case("No song chosen before the page had its record is still the choice once it comes in, and is saved", kept == '""' and on_disk == '""', [kept, on_disk])
        if was_song:                        # the song the rest of this test was picked with, put back
            c.set_value("#songSel", was_song)
            c.wait_for("fetch('/reel-state?' + Reel.q, {cache: 'no-store'}).then(r => r.json()).then(j => (j.saved || {}).song === %s)" % json.dumps(was_song), 20)
        c.open("http://127.0.0.1:%d/reel.html?%s&kind=broll" % (srv.port, q))
        c.wait_for("(document.getElementById('kpStrip') || {}).hidden === false", 20)
        case("the strip is in sight and names the drive", DRIVE in c.js(strip), c.js(strip))
        c.wait_for("/clips/.test(document.getElementById('pvWords').textContent)", 40)
        case("the watch step has its plan, and its phone plays the small copy", c.js("document.getElementById('pvVid').src.indexOf('/reel-video?') > 0 && document.getElementById('pvEmpty').hidden"))
        c.wait_for("document.getElementById('pvVid').readyState >= 1", 20)
        c.click("#makeBtn")
        c.wait_for("/%s/.test(document.getElementById('result').textContent)" % DRIVE, 20)
        case("Make my reel says which drive to plug in, right where it was pressed, and can be pressed again",
             clean(w, c.text("#result")) and not c.js("document.getElementById('makeBtn').disabled") and made() == n0, c.text("#result"))
        c.click("#pvSaveVid")
        c.wait_for("/%s/.test(document.getElementById('pvSaved').textContent)" % DRIVE, 20)
        case("Save my video too, beside its own button", clean(w, c.text("#pvSaved")), c.text("#pvSaved"))
        # ours (v22 ci): the box's own answer held back, so its x is aimed at before the answer comes in and pressed
        # after (as on GitHub's slow Mac): the box must not move under the press, and the press closes it
        c.hold_requests("*box-open*")
        c.click("#addFootage")
        c.wait_for("!!document.querySelector('.nkb-pop.on')", 10)
        case("Add my footage opens the box", True)
        x, y = c.point("#nkbX")
        c.let_go()
        c.wait_for("!document.getElementById('nkbPickFiles').disabled", 20)
        c.mouse_move(x, y)
        c.mouse_press()
        c.mouse_release()
        try:
            c.wait_for("!document.querySelector('.nkb-pop.on')", 5)
            shut = True
        except chrome_drive.Timeout:
            shut = False
            c.click("#nkbX")
        case("... its x stays where it was aimed at when its answer comes in, and the press closes it", shut, [x, y, c.js("JSON.stringify(document.getElementById('nkbX').getBoundingClientRect())")])
        w.replug()
        c.wait_for("(document.getElementById('kpStrip') || {}).hidden === true", 40)
        case("the drive back: the strip goes by itself", c.js(strip) == "")
        c.click("#makeBtn")
        c.wait_for("!!document.getElementById('capcut')", 120)
        case("... and the same press makes the reel, saying to keep the drive plugged in", DRIVE in c.text("#result") and made() == n0 + 1, c.text("#result"))
        case("no page error on the way", not c.page_errors(), c.page_errors())


def run(w, srv, store):
    w.fake("--photos", "12", "--name", "Old beach")
    old = next(d for d in w.content.iterdir() if "Old beach" in d.name)
    w.fake("--points", "--photos", "10", "--name", "Rachel", "--originals", str(w.drive / "Exports" / "Rachel"))
    kit = next(d for d in w.content.iterdir() if "Rachel" in d.name)
    import fresh
    fresh.announce()                    # the page server stays on the copy of the plugin being tested (fake_kit ran this project's own)
    import arrange
    import kit_points as KP
    import reel_page as R
    import reel_footage_check as RF
    clips = RF.make_clips(w.drive / "Video" / "Rachel")
    KP.point(kit, [str(p) for p in clips.values()], role="footage")
    KP.point(kit, [str(clips["clip.mov"])], role="talking")
    w.forget()
    theirs = tree(w.drive)
    name = kit.name
    q = "kit=" + quote(name)

    def env_cmd(folder, script, *args):
        r = subprocess.run([sys.executable, str(folder / script), *args], capture_output=True, text=True, env=w.env)
        return r.returncode, (r.stdout + r.stderr).strip()

    srv.start()

    group("the drive in: the videos are the record's")
    vids = R.list_videos(kit)
    recs = {v["name"]: v for v in KP.videos(kit)}
    case("both videos are listed under their names, with the record's own keys and their real lengths, and none is away",
         [(v["name"], v["key"]) for v in vids] == [(n, recs[n]["key"]) for n in ("clip.mov", "sideways.mov")]
         and all(abs(v["facts"]["length"] - 6) < .3 and "away" not in v for v in vids), vids)
    talk = R.list_videos(kit, folder="Talking")
    case("the Talking list is the record's too (one video is on both pages, with one key)", [(v["name"], v["key"]) for v in talk] == [("clip.mov", recs["clip.mov"]["key"])], talk)
    got = wait_for(lambda: (lambda j: j if j and all(v["preview"] == "ready" for v in j["videos"]) else None)(srv.http("GET", "/reel-footage?" + q)[1]))
    case("the page gets both, ready, each with its strip; no path in it", bool(got) and [v["name"] for v in got["videos"]] == ["clip.mov", "sideways.mov"]
         and all(v["strip"] for v in got["videos"]) and clean(w, got), got)
    case("no Footage, Talking or Photos folder was made", not {"Footage", "Talking", "Photos"} & set(os.listdir(kit)), os.listdir(kit))
    KP.warm(kit, background=True)                       # what the box's own background job does
    st = srv.http("GET", "/reel-state?" + q)[1]
    case("the page's state says how the kit stands (pts, ok)", st["pts"]["points"] is True and st["pts"]["state"] == "ok" and clean(w, st), st.get("pts"))
    for kind in ("", "&kind=bts", "&kind=photos", "&kind=broll"):
        page = srv.http("GET", "/reel.html?" + q + kind)[2].decode()
        case(f"the page {kind or '(the chooser)'} has the strip right under its top bar, and no path", page.count("id='kpStrip'") == 1
             and page.index("id='kpStrip'") < page.index("<header class='head'>") and clean(w, page))
        if kind == "&kind=bts":
            case("... Add my footage opens the box there, and step 1 speaks of choosing videos, not of a Footage folder in Finder",
                 "open_new_kit_box({mode: 'add', kit: R.kit, onDone: function(j){ if (say)" in page and R.KP_WORDS["foot_say_html"] in page
                 and "<p class='say'>" + R.WORDS["foot_say2_html"] not in page and '"photosAway": false' in page)
    for what, word in (("footage", "add_footage"), ("photos", "add_photos")):
        code, j, _ = srv.http("POST", "/reel-open", {"kit": name, "what": what})
        case(f"asked to open the {what} folder it has none: plain words, and none is made", code == 200 and not j["ok"] and j["words"] == R.KP_WORDS[word]
             and not {"Footage", "Photos"} & set(os.listdir(kit)), j)
    key = recs["clip.mov"]["key"]
    size = clips["clip.mov"].stat().st_size
    plays = R.list_videos(kit)[0]["facts"].get("plays_as_is")
    got_v = srv.http("GET", f"/reel-video?{q}&key={key}")
    case("the video plays from where it is", got_v[0] == 200 and (len(got_v[2]) == size if plays else len(got_v[2]) > 1000), (got_v[0], len(got_v[2]), size))

    group("clips, a song and a reel")
    n0 = [m["id"] for m in R.moments_of(R.load(kit))]
    for k, at in ((key, 0.5), (key, 2.5), (recs["sideways.mov"]["key"], 1.0)):
        code, j, _ = srv.http("POST", "/reel-moment", {"kit": name, "do": "add", "video": k, "start": at, "seconds": 2})
    ms = j.get("moments") or []
    case("three clips made from them", code == 200 and len(ms) == len(n0) + 3 and all(m["key"] for m in ms), j)
    (kit / "Music").mkdir()
    shutil.copy2(w.drive / "Video" / "made-tone.m4a", kit / "Music" / "tone.m4a")
    shutil.copy2(w.drive / "Video" / "made-tone.m4a", w.drive / "Exports" / "Rachel" / "theirs.m4a")
    theirs = tree(w.drive)
    songs = R.list_songs(kit)
    case("songs are only looked for in the shoot's Music folder, never in the folder their photos are in", [(s["name"], s["where"]) for s in songs] == [("tone", "Music")], songs)
    st = srv.http("GET", "/reel-state?" + q)[1]
    body = {"kit": name, "stamp": st["stamp"], "picks": [{"n": n, "h": ""} for n in (1, 3, 5, 7)], "song": "", "vibe": "beat"}
    bts = dict(body, footage=True, style="first", clips=[ms[0]["id"]])
    code, plan_in, _ = srv.http("POST", "/reel-preview", bts)
    case("the watch step plans the reel: four photos and the clip", code == 200 and plan_in.get("ok") and [p["kind"] for p in plan_in["pieces"]].count("photo") == 4
         and clean(w, plan_in), plan_in)

    def make_and_wait(b, route="/reel-make"):
        code, j, _ = srv.http("POST", route, b)
        if code != 200 or not (j or {}).get("job"):
            return code, j, None
        jid = j["job"]["id"]
        done = wait_for(lambda: (lambda x: x if x and x["job"]["state"] in ("done", "problem") else None)(srv.http("GET", f"/reel-job?{q}&id={jid}")[1]), 180)
        return code, j, (done or {}).get("job")

    code, j, job = make_and_wait(bts)
    proj = sorted(p for p in store.iterdir() if p.is_dir() and not p.name.startswith("."))
    draft = (proj[-1] / "draft_info.json").read_text() if proj else ""
    case("Make my reel makes it from the files where they are: the project names each photo and the video on the drive",
         job and job["state"] == "done" and len(proj) == 1 and str(w.drive / "Exports" / "Rachel") in draft and str(clips["clip.mov"]) in draft and str(kit / "Photos") not in draft, (code, j, job))
    case("... and the line under it names the drive to keep plugged in", job and DRIVE in (job.get("capcut_say") or "") and job["capcut_say"].startswith(R.WORDS["open_capcut_say"]) and clean(w, job), job)
    code, out = env_cmd(SCRIPTS, "reel_page.py", "make", str(kit), "--no-song", "--dry-run")
    case("the chat's make, as a dry run", code in (0, 1) and "Traceback" not in out, out[-300:])
    case("their drive is byte for byte what it was", tree(w.drive) == theirs)
    code, out = env_cmd(SCRIPTS, "footage.py", "scan", str(kit))
    case("the footage look reads both videos where they are, its sheets in the kit's hidden folder", code == 0 and "clip.mov" in out and "sideways.mov" in out
         and len(list((kit / ".kit" / "footage" / "looks").iterdir())) == 1, out[-400:])
    code, out = env_cmd(REEL, "steady.py", "--kit", str(kit))
    case("steady.py --kit measures them by their names in the kit, its sheet in .kit/steady", code == 0 and "1. clip.mov: steadiest" in out and "2. sideways.mov" in out
         and (kit / ".kit" / "steady" / "steadiest.png").is_file(), out[-300:])
    code, out = env_cmd(REEL, "steady.py", str(kit / "Footage"))
    case("... and \"<kit>/Footage\", as the instructions ask for it, finds the same videos", code == 0 and "1. clip.mov: steadiest" in out, out[-300:])
    code, out = env_cmd(REEL, "steady.py", str(old / "Footage"))
    case("... an older kit with no footage still says there are none", code == 2 and "No videos there." in out, out)
    code, out = env_cmd(REEL, "reel.py", "strip", "--folder", str(kit / "Photos"), "--kit", str(kit), "--picks", "1,3,5")
    def strip_size(text):
        m = re.search(r"Strip: (.+?\.png)", text)
        return Path(m.group(1)).stat().st_size if m else 0
    drawn = strip_size(out)
    case("reel.py strip --kit draws the photos where they are", code == 0 and drawn > 5000, out)
    code, out = env_cmd(REEL, "reel.py", "strip", "--folder", str(kit / "Photos"), "--picks", "1,3,5", "--shoot", "x")
    case("... without --kit it says why there is no Photos folder, never \"no folder at\"", code == 2 and "uses its photos where they are" in out and "no folder at" not in out, out)

    # a video added that nothing has ever made small copies of, and one never read at all
    fresh = w.drive / "Video" / "late.mov"
    fresh.write_bytes(clips["sideways.mov"].read_bytes() + b"\x00\x00\x00\x08free")
    old_t = time.time() - 3600
    os.utime(fresh, (old_t, old_t))
    KP.point(kit, [str(fresh)], role="footage")
    w.forget()
    theirs = tree(w.drive)
    facts_f = kit / ".kit" / "footage" / "facts.json"
    facts_before = json.loads(facts_f.read_text())
    late_key = next(v["key"] for v in KP.videos(kit) if v["name"] == "late.mov")
    facts_before.pop(late_key, None)
    facts_f.write_text(json.dumps(facts_before))
    st = srv.http("GET", "/reel-state?" + q)[1]

    srv.stop()
    group("THE DRIVE PULLED")
    late = next(v for v in KP.videos(kit) if v["name"] == "late.mov")
    late_v = {"key": late["key"], "name": "late.mov", "path": late["path"], "size": late["size"], "facts": dict(R.list_videos(kit)[0]["facts"], plays_as_is=False), "kp": late["kp"]}
    facts_f.write_text(json.dumps(facts_before))
    R._FACTS.pop(late_key, None)
    w.unplug()
    R._make_preview(kit, late_v)                    # it was being made when the drive went
    case("a preview caught by the pull is never written down as failed", R._prev_rec(kit, late_key).get("state") not in R.DONE_STATES, R._prev_rec(kit, late_key))
    from unittest import mock
    vm = R._video()
    tries = []
    with mock.patch.object(R, "_out_of_reach", side_effect=lambda k, v: tries.append(1) or len(tries) > 1), \
            mock.patch.object(vm, "stills", return_value={"ok": False, "state": "failed"}):
        R._make_preview_now(kit, late_v)            # the file was there when it began, and gone when the stills were taken
    case("... nor one whose stills fail because the drive went half way", R._prev_rec(kit, late_key).get("state") == "waiting", R._prev_rec(kit, late_key))
    fx = R._facts(kit, late["path"], late_key)
    case("its facts, asked for while it is out, are not kept as a refusal", late_key not in json.loads(facts_f.read_text()) and late_key not in R._FACTS, fx)
    srv.start()
    before = quiet_tree(kit)
    vids = R.list_videos(kit)
    case("every video is still listed, same names, same keys, the kept lengths, each away with the drive's name; also the one never read",
         [(v["name"], v["key"]) for v in vids] == [(n, recs[n]["key"]) if n in recs else (n, late_key) for n in ("clip.mov", "late.mov", "sideways.mov")]
         and all(DRIVE in v["away"] for v in vids) and abs(vids[0]["facts"]["length"] - 6) < .3 and vids[1]["facts"]["length"] == 0, vids)
    case("the Talking list too", [(v["name"], DRIVE in v.get("away", "")) for v in R.list_videos(kit, folder="Talking")] == [("clip.mov", True)])
    j = srv.http("GET", "/reel-footage?" + q)[1]
    by = {v["name"]: v for v in j["videos"]}
    case("on the page: the two with small copies are ready with their strips; the third says which drive to plug in; nothing says failed; no path",
         by["clip.mov"]["preview"] == "ready" and by["clip.mov"]["strip"] and by["sideways.mov"]["preview"] == "ready"
         and by["late.mov"]["preview"] == "pc" and DRIVE in by["late.mov"]["words"] and clean(w, j), j)
    case("the clips keep their video", [m["key"] for m in j["moments"]] == [m["key"] for m in ms], j["moments"])
    copy = KP.kept_video(kit, key)
    code, _, got = srv.http("GET", f"/reel-video?{q}&key={key}")
    case("the video still plays, from the small copy the kit kept", code == 200 and copy is not None and len(got) == copy.stat().st_size, (code, len(got)))
    n1 = by["clip.mov"]["strip"][0]["n"]
    case("... its strip is served", srv.http("GET", f"/reel-strip?{q}&key={key}&n={n1}")[0] == 200)
    case("... and each clip's card has its still", all(srv.http("GET", f"/reel-moment-still?{q}&id={m['id']}")[0] == 200 for m in ms))
    st2 = srv.http("GET", "/reel-state?" + q)[1]
    case("the state: the same stamp, the same photos (none missing), and pts names the drive", st2["stamp"] == st["stamp"] and [p["n"] for p in st2["photos"]] == list(range(1, st["total"] + 1))
         and not any(p["missing"] for p in st2["photos"]) and st2["pts"]["state"] == "away" and DRIVE in st2["pts"]["words"] and clean(w, st2), st2.get("pts"))
    page = srv.http("GET", "/reel.html?" + q + "&kind=bts")[2].decode()
    case("the page opens as ever, with the strip", "id='kpStrip'" in page and DRIVE in page and "id='makeBtn'" in page and clean(w, page))
    bts["stamp"] = body["stamp"] = st2["stamp"]
    code, plan_out, _ = srv.http("POST", "/reel-preview", bts)
    case("the watch step still plans the very same reel, from what the kit kept", code == 200 and plan_out.get("ok") and plan_out["pieces"] == plan_in["pieces"], plan_out)
    broll = dict(body, picks=[], footage=True, style="broll", clips=[m["id"] for m in ms])
    code, j, _ = srv.http("POST", "/reel-preview", broll)
    case("... B-roll too", code == 200 and j.get("ok") and len(j["pieces"]) == 3, j)
    ids = [m["id"] for m in ms]
    def order_words(**kw):
        try:
            R.footage_order(kit, R.load(kit), "broll", ids, [], set(), **kw)
            return ""
        except R.NoFootage as e:
            return str(e)
    with mock.patch.object(R, "_kept_copy", return_value=None):
        case("... but a clip with no small copy stops it, naming the drive", DRIVE in order_words(kept=True))
    case("... and anything but the watch step never takes a small copy for the video", order_words(kept=True) == "" and DRIVE in order_words())
    code, j, _ = srv.http("POST", "/reel-moment", {"kit": name, "do": "add", "video": key, "start": 1.5, "seconds": 2})
    new_id = next((m["id"] for m in j.get("moments") or [] if m["id"] not in [x["id"] for x in ms]), "")
    case("a clip can still be made, with its still taken from the small copy", code == 200 and new_id and wait_for(
        lambda: any(x.endswith(".jpg") for x in (os.listdir(kit / ".kit/footage/moments" / new_id) if (kit / ".kit/footage/moments" / new_id).is_dir() else [])), 60), j)
    srv.http("POST", "/reel-moment", {"kit": name, "do": "remove", "id": new_id})
    case("so far nothing in the kit changed but that clip's own record and still", {k for k, v in quiet_tree(kit, "reel-page", "moments", "kit-points-warm", "journey").items() if before.get(k) != v} <= set(), sorted(
        k for k, v in quiet_tree(kit, "reel-page", "moments").items() if before.get(k) != v)[:8])

    group("pulled: what needs the full-size files stops first")
    projects = sorted(os.listdir(store))                # (the page's own make, with --chrome, comes after these)

    def stops(line, fn, *also):
        a0 = quiet_tree(kit, "reel-page\\.lock")
        got = fn()
        words = got if isinstance(got, str) else json.dumps(got, ensure_ascii=False)
        a1 = quiet_tree(kit, "reel-page\\.lock")
        diff = sorted(str(k) for k in set(a0) | set(a1) if a0.get(k) != a1.get(k))
        case(f"{line}: the drive is named, no path, and nothing at all is written", DRIVE in words and clean(w, words) and not diff
             and sorted(os.listdir(store)) == projects and "changed" not in words.replace("Nothing was changed", "") and all(x in words for x in also), (words[-400:], diff[:6]))

    stops("Make my reel", lambda: srv.http("POST", "/reel-make", bts)[1])
    stops("Make my reel, photos only", lambda: srv.http("POST", "/reel-make", body)[1])
    case("... told as a refusal the page shows (no job), not as photos that changed", srv.http("POST", "/reel-make", body)[1].get("why") == "drive" and srv.http("POST", "/reel-make", body)[0] == 409)
    stamp = arrange.sheet_stamp(kit)
    stops("the job itself, had the press got through", lambda: R._make(kit, {"picks": "1,3", "song": "", "vibe": "beat", "stamp": stamp, "footage": None, "clips": None}, "t", time.time())["problem"])
    stops("the job of Save my video", lambda: R._make_video(kit, {"picks": "", "song": "", "vibe": "beat", "stamp": stamp, "footage": "broll", "clips": [m["id"] for m in ms], "dry": True, "video": True}, "t", time.time())["problem"])
    sv = srv.http("POST", "/reel-save", {"kit": name, "stamp": stamp, "base": int(R.load(kit).get("rev") or 0), "page": "testpage1", "saved": {"kind": "broll", "footage": True, "style": "broll", "sel": {"broll": [m["id"] for m in ms]}}})
    case("(the reel is a B-roll reel now)", R.reel_kind(R.load(kit).get("saved")) == "broll", sv[1])
    stops("Save my video", lambda: srv.http("POST", "/reel-video", {"kit": name, "stamp": stamp, "song": "", "clips": [m["id"] for m in ms]})[1])
    stops("the chat's make", lambda: env_cmd(SCRIPTS, "reel_page.py", "make", str(kit), "--no-song")[1], "Nothing was made")
    stops("reel.py make --kit", lambda: env_cmd(REEL, "reel.py", "make", "--folder", str(kit / "Photos"), "--kit", str(kit), "--picks", "1,3,5", "--song", "none", "--shoot", "x")[1])
    cj = w.work / "clips.json"
    cj.write_text(json.dumps([{"path": str(clips["clip.mov"]), "src": 1.0, "seconds": 2.0, "w": 640, "h": 360, "length": 6.0}]))
    stops("reel.py make with only a clip on that drive", lambda: env_cmd(REEL, "reel.py", "make", "--folder", str(kit / "Photos"), "--kit", str(kit), "--picks", "c1", "--clips", str(cj), "--song", "none", "--shoot", "x")[1])
    stops("the footage look", lambda: env_cmd(SCRIPTS, "footage.py", "scan", str(kit))[1])
    stops("a close look", lambda: env_cmd(SCRIPTS, "footage.py", "close", str(kit), key, "1", "3")[1])
    stops("steady.py --kit", lambda: env_cmd(REEL, "steady.py", "--kit", str(kit))[1])
    stops("steady.py on <kit>/Footage (never \"No videos there\")", lambda: env_cmd(REEL, "steady.py", str(kit / "Footage"))[1])
    song = R.list_songs(kit)[0]
    rev = int(R.load(kit).get("rev") or 0)
    code, sj, _ = srv.http("POST", "/reel-save", {"kit": name, "stamp": stamp, "base": rev, "page": "testpage1", "saved": {"song": song["id"]}})
    case("(a song is picked)", code == 200 and (R.load(kit).get("saved") or {}).get("song") == song["id"], sj)
    stops("a timing test (timing_fix.py try)", lambda: env_cmd(REEL, "timing_fix.py", "try", str(kit), "--name", "A", "--bpm", "100", "--one", "0.2")[1], "Nothing was changed")
    code, out = env_cmd(REEL, "reel.py", "make", "--folder", str(kit / "Photos"), "--kit", str(kit), "--picks", "1,3,5", "--song", "none", "--shoot", "x", "--dry-run")
    case("reel.py make --dry-run still plans (it needs no file)", code == 0 and "Plan: 3 photos" in out, out[-300:])
    code, out = env_cmd(REEL, "reel.py", "strip", "--folder", str(kit / "Photos"), "--kit", str(kit), "--picks", "1,3,5")
    case("reel.py strip still draws the photos, from the small copies (never empty cells)", code == 0 and strip_size(out) > drawn * .6, (out, strip_size(out), drawn))
    code, out = env_cmd(SCRIPTS, "reel_page.py", "show", str(kit))
    case("the chat's show: three videos, where they are, and the drive to plug in", "3 videos" in out and DRIVE in out and "Footage folder" not in out, out[-900:])
    names_f = w.work / "names.json"
    names_f.write_text(json.dumps({"clips": {ms[0]["id"]: {"label": "Laughing on the sand"}}}))
    code, out = env_cmd(SCRIPTS, "footage.py", "picks", str(kit), "--all")
    case("Name my clips works from the small copies", code == 0 and out.count(" - pick 01.png") == 3 and "no sheet" not in out, out[-500:])
    code, out = env_cmd(SCRIPTS, "footage.py", "describe", str(kit), "--file", str(names_f))
    case("... and a name is saved", code == 0 and "Laughing on the sand" in out, out)
    mo = w.work / "moments.json"
    mo.write_text(json.dumps({"moments": [{"video": "clip.mov", "start": 1.0, "end": 4.5, "label": "found"}]}))
    code, out = env_cmd(SCRIPTS, "footage.py", "moments", str(kit), "--file", str(mo))
    case("moments found earlier can be saved (the record and the kept lengths are enough)", code == 0 and "Saved 1 moment" in out, out)
    R._RELIST.clear()
    case("the page's own look for new photos never compares a folder: the list stays", R.relist_if_changed(kit) is False and arrange.sheet_stamp(kit) == stamp)

    if w.chrome:
        check_page(w, srv, q, store)
    group("a photo added to the folder by hand is not in the kit")
    if w.drive.is_dir() is False:
        w.replug()
    extra = w.drive / "Exports" / "Rachel" / "by hand.jpg"
    shutil.copy2(next((w.drive / "Exports" / "Rachel").glob("*.jpg")), extra)
    R._RELIST.clear()
    case("relist_if_changed leaves the list alone with the drive in too", R.relist_if_changed(kit) is False and arrange.sheet_stamp(kit) == stamp)
    (kit / "Photos").mkdir()                           # a Photos folder made by hand inside the kit: still not what is in it
    shutil.copy2(extra, kit / "Photos" / "by hand.jpg")
    shutil.copy2(kit / "Music" / "tone.m4a", kit / "Photos" / "other.m4a")
    for f in (kit / "Photos").iterdir():
        os.utime(f, (old_t, old_t))
    R._RELIST.clear()
    case("... nor does a Photos folder somebody made inside the kit: not in the list, not among the songs",
         R.relist_if_changed(kit) is False and arrange.sheet_stamp(kit) == stamp and [s["name"] for s in R.list_songs(kit)] == ["tone"])
    shutil.rmtree(kit / "Photos")                      # the test's own folder
    os.remove(extra)                                   # the test's own file

    group("BACK")
    case("their drive is byte for byte what it was", tree(w.drive) == theirs)
    vids = R.list_videos(kit)
    case("all three are here again, with the same keys, and the third's length is read now", not any(v.get("away") for v in vids) and len(vids) == 3 and vids[1]["key"] == late_key and vids[1]["facts"]["length"] > 5, vids)
    got = wait_for(lambda: (lambda j: j if j and all(v["preview"] == "ready" for v in j["videos"]) else None)(srv.http("GET", "/reel-footage?" + q)[1]), 120)
    case("the third video's stills and small copy are made by themselves once its drive is back", bool(got), got or srv.http("GET", "/reel-footage?" + q)[1])
    bts["stamp"] = body["stamp"] = arrange.sheet_stamp(kit)
    code, j, job = make_and_wait(body)
    case("Make my reel works with nothing to do first", job and job["state"] == "done" and len(os.listdir(store)) > len(projects), (code, j, job))
    ms_now = [m["id"] for m in R.moments_of(R.load(kit)) if m.get("by") == "you"]
    code, j, job = make_and_wait({"kit": name, "stamp": body["stamp"], "song": "", "clips": ms_now}, "/reel-video")
    if job and job["state"] == "problem" and not R._video().avfoundation_here():
        skip("Save my video: no AVFoundation here")
    else:
        case("Save my video too, into the kit's Reels folder", job and job["state"] == "done" and len(list((kit / "Reels").glob("*.mp4"))) == 1, (code, j, job))
    code, out = env_cmd(REEL, "timing_fix.py", "try", str(kit), "--name", "A", "--bpm", "100", "--one", "0.2")
    tw = json.loads((kit / ".kit" / "timing-work" / "photos.json").read_text())
    case("the timing test too, with a video of it, made from the photos where they are", code == 0 and "Video:" in out
         and all(Path(x["file"]).is_file() and str(x["file"]).startswith(str(w.drive)) for x in tw["photos"]), out[-400:])

    group("a video saved again, and one that is gone")
    was = fresh.read_bytes()
    t = fresh.stat()
    fresh.write_bytes(clips["clip.mov"].read_bytes() + b"\x00\x00\x00\x0cfreexxxx")
    w.forget()
    KPF = KP.FOLLOW_RESAVED
    KP.FOLLOW_RESAVED = False
    v = next(x for x in R.list_videos(kit) if x["name"] == "late.mov")
    why = R.points_gate(kit, [], ["late.mov"])
    case("saved again: still listed under its key, its line says so, and the gate is shut", v["key"] == late_key and v.get("away") and why and clean(w, why), (v, why))
    fresh.write_bytes(was)
    os.utime(fresh, (t.st_atime, t.st_mtime))
    KP.FOLLOW_RESAVED = KPF
    w.forget()
    KP.warm(kit, background=True)                      # its small copy, as the box's own job makes it
    aside = fresh.with_suffix(".aside")
    fresh.rename(aside)
    w.forget()
    v = next(x for x in R.list_videos(kit) if x["name"] == "late.mov")
    case("gone from where it was: still listed, its small copy still plays on the page", v.get("away") and next(x for x in R.videos_for_page(kit) if x["name"] == "late.mov")["preview"] == "ready", v)
    case("... and a reel without it is not stopped by it", R.points_gate(kit, [1, 3], ["clip.mov"]) == "")
    aside.rename(fresh)
    w.forget()

    group("the vault and the single posts: a pointing shoot's videos")
    import vault
    vk = vault.ensure()[0] if isinstance(vault.ensure(), tuple) else vault.ensure()
    vk = Path(vk)
    inv = {v["name"]: v for v in R.list_videos(vk) if v.get("member") == name}
    case("the vault lists all three under the shoot's name, with lengths", sorted(inv) == sorted(f"{name}/{n}" for n in ("clip.mov", "late.mov", "sideways.mov")) and all(v["facts"]["length"] > 5 for v in inv.values()), inv)
    sid = ms[0]["id"]
    code, ans = R.add_from(vk, [(name, sid)])
    case("a clip of it goes into a vault reel", code == 200 and len(ans["added"]) == 1, ans)
    m, vp = R.shoot_clip(name, sid)
    case("shoot_clip (the library's and the single posts' door to a shoot's clip) gives the video where it is", m and Path(vp) == clips["clip.mov"], (m, vp))
    vt = tree(kit)
    w.unplug()
    inv2 = {v["name"]: v for v in R.list_videos(vk) if v.get("member") == name}
    case("pulled: the same three, the same keys, away with the drive named", {k: v["key"] for k, v in inv2.items()} == {k: v["key"] for k, v in inv.items()} and all(DRIVE in v["away"] for v in inv2.values()), inv2)
    pg = {v["name"]: v for v in R.videos_for_page(vk)}
    one = pg[f"{name}/clip.mov"]
    case("... the shoot's own small copy and stills are shown for it", one["preview"] == "ready" and one["strip"], one)
    code, _, got = srv.http("GET", f"/reel-video?kit={quote(vk.name)}&key={inv[name + '/clip.mov']['key']}")
    case("... and it plays", code == 200 and len(got) == KP.kept_video(kit, key).stat().st_size, (code, len(got)))
    why = R.make_gate(vk, R.load(vk), {"picks": "", "footage": "broll", "clips": ans["added"]})
    case("... a vault reel of that clip stops, naming the drive", DRIVE in why and clean(w, why), why)
    m, words = R.shoot_clip(name, sid)
    case("... shoot_clip says which drive, never that the video is gone", m is None and DRIVE in words, words)
    case("nothing was written into the shoot's kit by the vault", quiet_tree(kit) == {k: v for k, v in vt.items() if k in quiet_tree(kit)})
    w.replug()

    group("an older kit")
    st = srv.http("GET", "/reel-state?kit=" + quote(old.name))[1]
    page = srv.http("GET", f"/reel.html?kit={quote(old.name)}&kind=bts")[2].decode()
    case("no pts, no strip, no new script; its step 1 is as it was", "pts" not in st and "kpStrip" not in page and R.WORDS["foot_say2_html"] in page and "behind-the-scenes videos. They stay where they are" not in page)
    case("the gate is always open for it and asks nothing", R.points_gate(old, [1, 99], ["nothing.mov"]) == "")
    code, j, _ = srv.http("POST", "/reel-open", {"kit": old.name, "what": "footage"})
    case("its Footage folder is made and opened, as ever", j["ok"] and (old / "Footage").is_dir(), j)
    shutil.copy2(clips["clip.mov"], old / "Footage" / "clip.mov")
    ov = R.list_videos(old)
    case("its videos are its folder's, keyed as ever", len(ov) == 1 and set(ov[0]) == {"key", "name", "path", "size", "facts"} and ov[0]["key"] == R._video().key(old / "Footage" / "clip.mov"), ov)


if __name__ == "__main__":
    sys.exit(main())
