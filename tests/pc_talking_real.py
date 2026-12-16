#!/usr/bin/env python3
"""Talking reels on a PC, for real: a made-up talk (Windows' own voice reads it), in an iPhone's kind of video, through
Edit my video's own job with the real add-ons, to a script with its first cut, to a CapCut project.

    python tests/pc_talking_real.py           SKIPs when this Python's talking add-ons aren't there
    python tests/pc_talking_real.py --must    no add-ons is a FAIL (GitHub's Windows, after "addons.py add talking")
                                    --page    by real presses on the talking page, in a hidden Chrome

On GitHub's Windows the add-ons are the ones addons.py put in STUDIO_HOME; this test gets a Studio home of its own
beside it (with an accent in its name) and the model's four files as second names of the same files. On a Mac it is the
PC's own route: PC_TALK_SPEECH (the speech program), PC_TALK_MODEL (its folder) and PC_TALK_FFMPEG name the pieces, and
`say` is the voice. Nothing is installed or downloaded here, and no real CapCut is ever touched.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
S = ROOT / "plugins" / "the-engine" / "skills" / "studio-manager" / "scripts"
R = ROOT / "plugins" / "the-engine" / "skills" / "assistant-make-a-reel" / "scripts"
WIN = os.name == "nt"
MUST, PAGE = "--must" in sys.argv, "--page" in sys.argv
sys.path[:0] = [str(S), str(R)]
import this_computer  # noqa: E402
import addons  # noqa: E402
this_computer.utf8_output()

# (what is said, the silence after it). The first cut should take the first two, the "um", and one "I kept thinking".
TALK = [("Okay, so this is my test.", 1.2), ("Let me start over.", 1.3),
        ("Hi, I'm Hannah, and today I want to tell you about a family session we did at the beach.", 1.0),
        ("The wind was crazy that morning.", 0.9), ("Um,", 0.8),
        ("the little one would not stop running.", 1.0),
        ("I kept thinking, I kept thinking, we are going to lose the light.", 1.1),
        ("But then she sat down in the sand, and her dad picked her up.", 0.9),
        ("And that was the photo hanging in their living room now.", 0.8)]
fails = []


def check(what, ok, got=None):
    fails.append(what) if not ok else None
    print(("PASS  " if ok else "FAIL  ") + what + ("" if ok or got is None else f"\n        got: {str(got)[:1500]}"), flush=True)
    return ok


def plain(w):
    return re.sub(r"[^a-z0-9']", "", w.lower().replace("’", "'"))


def voice(folder):
    """Each line of TALK read aloud into its own wav: [(samples, the silence after)], 16,000 a second."""
    if WIN:
        ps = folder / "say.ps1"
        lines = "\n".join("$s.SetOutputToWaveFile('%s', $f); $s.Speak('%s'); $s.SetOutputToNull()" %
                          (folder / f"{i}.wav", t.replace("'", "''")) for i, (t, _q) in enumerate(TALK))
        ps.write_text("Add-Type -AssemblyName System.Speech\n$s = New-Object System.Speech.Synthesis.SpeechSynthesizer\n"
                      "$f = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(16000,[System.Speech.AudioFormat."
                      "AudioBitsPerSample]::Sixteen,[System.Speech.AudioFormat.AudioChannel]::Mono)\n" + lines + "\n$s.Dispose()\n",
                      encoding="utf-8-sig")
        subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(ps)],
                       stdin=subprocess.DEVNULL, timeout=120, check=True)
    else:
        for i, (t, _q) in enumerate(TALK):
            subprocess.run(["say", "-o", str(folder / f"{i}.wav"), "--data-format=LEI16@16000", t], timeout=60, check=True)
    out = []
    for i, (_t, q) in enumerate(TALK):
        with wave.open(str(folder / f"{i}.wav"), "rb") as f:
            assert f.getframerate() == 16000 and f.getnchannels() == 1 and f.getsampwidth() == 2
            out.append((f.readframes(f.getnframes()), q))
    return out


def trimmed(raw):
    """The voice with the silence the voice itself put at both ends taken off."""
    from array import array
    a = array("h")
    a.frombytes(raw)
    on = [i for i, v in enumerate(a) if abs(v) > 500]
    return a[max(0, on[0] - 160):on[-1] + 800].tobytes()


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


model = os.environ.get("PC_TALK_MODEL") if not WIN else addons.model_dir()
speech = os.environ.get("PC_TALK_SPEECH") if not WIN else addons.speech_exe()
ffmpeg = os.environ.get("PC_TALK_FFMPEG") if not WIN else addons.ffmpeg_exe()
if not (model and speech and ffmpeg):
    print(("FAIL" if MUST else "SKIP") + f"  the talking add-ons aren't here (model {model}, program {speech}, ffmpeg {ffmpeg})")
    sys.exit(1 if MUST else 0)

class Page:
    """The talking page, in a hidden Chrome, from a page server of the test's own (--page)."""
    srv = chrome = None

    def start(self):
        sys.path.insert(0, str(ROOT / "tests"))
        import socket
        from urllib.parse import quote
        import chrome_drive
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
        s.close()
        self.srv = subprocess.Popen([sys.executable, str(S / "posting_queue.py"), "serve", "--port", str(port)], stdin=subprocess.DEVNULL,
                                    stdout=open(TMP / "server.log", "w", encoding="utf-8"), stderr=subprocess.STDOUT, env=dict(os.environ))

        def up():
            got = re.search(r"127\.0\.0\.1:(\d+)/", (TMP / "server.log").read_text(encoding="utf-8", errors="replace"))
            return got and int(got.group(1))
        port = chrome_drive.wait_until(up, 40, what="the page server")
        self.url = f"http://127.0.0.1:{port}/talking.html?kit=" + quote(KIT.name, safe="")
        self.chrome = chrome_drive.Chrome(work=str(TMP / "chrome"), size=(1280, 1000))
        self.chrome.start()
        self.c = self.chrome
        self.c.open(self.url)
        self.c.wait_for("window.Talk && window.Talk.loaded && !document.getElementById('startBtn').disabled", 30)

    def stop(self):
        for what in (self.chrome and self.chrome.stop, self.srv and self.srv.kill):
            try:
                what and what()
            except Exception:  # noqa: BLE001
                pass


near = Path(model).parent.parent.parent if WIN else Path(os.environ.get("PC_TALK_SCRATCH") or Path(model).parent)
TMP = Path(tempfile.mkdtemp(prefix="pc talking Zoë ", dir=str(near))).resolve()
STUDIO, HOME = TMP / "studio", TMP / "The Assistant"
KIT = HOME / "Your Content" / "2026-09-23 Hannah & Zoë's beach"
STORE = TMP / "CapCut projects"
os.environ.update(STUDIO_HOME=str(STUDIO), STUDIO_NO_WINDOWS_FOR_TESTS="1", PYTHONUTF8="1", TALKING_REAL_OK="1",
                  ASSISTANT_TEST_TALKING_STORE=str(STORE), ASSISTANT_TEST_OPEN="front")
for k in ("TALKING_NO_REAL", "TALKING_TRANSCRIBER", "TALKING_PRETEND", "ASSISTANT_NO_FFMPEG"):
    os.environ.pop(k, None)
STUDIO.mkdir()
if not WIN:
    os.environ["ASSISTANT_NO_AVFOUNDATION"] = "1"
    (TMP / "pretend.json").write_text(json.dumps({"windows": True, "ffmpeg": ffmpeg, "speech": speech, "have": {
        "pillow": "1", "pillow-heif": "1", "imageio-ffmpeg": "1", "sherpa-onnx-bin": addons.SPEECH[1]}}), encoding="utf-8")
    os.environ["STUDIO_ADDONS_FOR_TESTS"] = str(TMP / "pretend.json")

page = None
try:
    (STUDIO / "studio.json").write_text(json.dumps({"posts": {"home": str(HOME)}}), encoding="utf-8")
    for d in (".kit", "Photos", "Talking"):
        (KIT / d).mkdir(parents=True, exist_ok=True)
    STORE.mkdir()
    (KIT / ".kit" / "kit.json").write_text(json.dumps({"name": "Hannah & Zoë's beach"}), encoding="utf-8")
    (KIT / ".kit" / "sheet.json").write_text(json.dumps({"photos": [{"n": 1, "file": "IMG_0001.jpg"}]}), encoding="utf-8")
    import talking_rec as TR  # noqa: E402
    import talking_page as tp  # noqa: E402
    import transcribe as T  # noqa: E402
    import talking as eng  # noqa: E402
    import video as vm  # noqa: E402

    # ---- the talk, and a phone's kind of video of it (HEVC, 10-bit, held upright, its sound AAC)
    vf = Path(tempfile.mkdtemp(prefix="pc-voice-"))
    sound, starts, at = b"\0\0" * 8000, [], 0.5
    for raw, quiet in voice(vf):
        raw = trimmed(raw)
        starts.append(at)
        sound += raw + b"\0\0" * int(quiet * 16000)
        at = len(sound) / 32000.0
    with wave.open(str(vf / "talk.wav"), "wb") as f:
        f.setnchannels(1), f.setsampwidth(2), f.setframerate(16000)
        f.writeframes(sound)
    length = len(sound) / 32000.0
    first, clip = vf / "first.mov", KIT / "Talking" / "IMG 8088.MOV"
    subprocess.run([ffmpeg, "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=s=1280x720:r=30:d={length:.2f}", "-i", str(vf / "talk.wav"),
                    "-c:v", "libx265", "-preset", "ultrafast", "-x265-params", "log-level=error:keyint=60", "-pix_fmt", "yuv420p10le",
                    "-tag:v", "hvc1", "-color_primaries", "bt2020", "-color_trc", "arib-std-b67", "-colorspace", "bt2020nc",
                    "-c:a", "aac", "-ar", "48000", "-shortest", str(first)], stdin=subprocess.DEVNULL, timeout=240, check=True)
    subprocess.run([ffmpeg, "-v", "error", "-y", "-display_rotation", "-90", "-i", str(first), "-c", "copy", "-tag:v", "hvc1", str(clip)],
                   stdin=subprocess.DEVNULL, timeout=60, check=True)
    subprocess.run([ffmpeg, "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=900x1200:d=1", "-frames:v", "1", "-update", "1",
                    str(KIT / "Photos" / "IMG_0001.jpg")], stdin=subprocess.DEVNULL, timeout=60, check=True)
    was = sha(clip)
    facts = vm.facts(clip)
    print(f"      the talk: {length:.1f} s, {facts.get('codec')}, {facts.get('w')}x{facts.get('h')}", flush=True)
    key = TR.list_talks(KIT)[0]["key"]

    # ---- not set up yet: said at once, nothing made
    tree = sorted(str(p) for p in HOME.rglob("*"))
    code, ans = tp.start_from_page({"kit": KIT.name, "video": key})
    check("before the model is there, Edit my video says what is needed and what to say, and makes nothing",
          ans == {"ok": False, "why": "pc_addons", "words": this_computer.TALKING_SETUP_PC}
          and sorted(str(p) for p in HOME.rglob("*")) == tree, (code, ans))
    html = tp.page_html(KIT.name)
    html = html if isinstance(html, str) else html.decode("utf-8")
    check("the page has the words to copy into the chat", "id='pcSetup'" in html and this_computer.TALKING_SETUP_SAY in html)
    if PAGE:
        page = Page()
        page.start()
        page.c.click("#startBtn")
        page.c.wait_for("!document.getElementById('pcSetup').hidden", 15, tell="document.getElementById('status').textContent")
        said_ = page.c.text("#status")
        page.c.click("#copySetup")
        page.c.wait_for("window.Talk.lastCopied", 5)
        check("pressed on the page: its line, and beside it the words to copy, which Copy copies", said_ == this_computer.TALKING_SETUP_PC
              and page.c.js("window.Talk.lastCopied") == "Set up talking reels", (said_, page.c.js("window.Talk.lastCopied")))
    mine = STUDIO / "talking" / addons.MODEL["folder"]
    mine.mkdir(parents=True)
    for n in addons.MODEL["files"]:
        os.link(Path(model) / n, mine / n)
    tr = T.pick(TR.TALK_HOME)
    if not check("with it there, the PC's own transcriber is the one picked, and nothing stops it", tr.name == "pc-speech" and tr.cant_start() == "",
                 (tr.name, tr.cant_start(), this_computer.memory_free())):
        raise SystemExit

    # ---- Edit my video, as the page asks for it: the real job
    t0 = time.time()
    if page:
        page.c.click("#startBtn")
        page.c.wait_for("document.getElementById('pcSetup').hidden", 10)
        code, ans = 200, {"ok": True}
        while time.time() - t0 < 15 and TR.load(KIT).get("status") != "working" and not TR.load(KIT).get("words"):
            time.sleep(0.1)
    else:
        code, ans = tp.start_from_page({"kit": KIT.name, "video": key})
    check("Edit my video starts", code == 200 and ans.get("ok") is True, (code, ans))
    seen = set()
    while time.time() - t0 < 240:
        rec = TR.load(KIT)
        seen.add(rec.get("step"))
        if rec.get("status") in ("ready", "problem") and not TR.job_running(KIT):
            break
        time.sleep(0.3)
    took = time.time() - t0
    rec = TR.load(KIT)
    log = ""
    for p in (STUDIO / "logs").glob("*.log"):
        log += p.read_text(encoding="utf-8", errors="replace")[-1500:]
    ok = check("the script is ready", rec.get("status") == "ready" and bool(rec.get("words")), (rec.get("status"), rec.get("problem"), log))
    print(f"      {took:.1f} s for {length:.1f} s of talk; the page said: {sorted(str(x) for x in seen if x)}", flush=True)
    if not ok:
        raise SystemExit
    words = rec["words"]
    heard = [plain(w["w"]) for w in words]
    print("      heard: " + " ".join(w["w"] for w in words), flush=True)
    said = [plain(x) for t, _q in TALK for x in t.split()]
    import difflib
    same = sum(m.size for m in difflib.SequenceMatcher(None, said, heard, autojunk=False).get_matching_blocks())
    check(f"the words are the words that were said ({same} of {len(said)})", same >= 0.88 * len(said), heard)
    check("every word has its times, in order, inside the video", all(0 <= w["start"] < w["end"] <= length + 0.1 for w in words)
          and all(a["start"] < b["start"] and a["end"] <= b["start"] + 0.001 for a, b in zip(words, words[1:])))
    # each line began where we put it: the first word of each, found by its place among the words
    off = []
    for (t, _q), st in zip(TALK, starts):
        w0 = plain(t.split()[0])
        near_ = [w for w in words if plain(w["w"]) == w0]
        if near_:
            off.append(round(min((w["start"] - st for w in near_), key=abs), 2))
    check(f"a line starts where it was said to start ({off})", len(off) >= len(TALK) - 2 and sum(abs(x) <= 0.2 for x in off) >= len(off) - 1, off)
    entry = TR.words_for(KIT, clip.name)
    check("it was done on this computer, and the quiet was measured", entry.get("how") == "pc-speech" and entry.get("ondevice") is True
          and len(entry.get("quiet") or []) >= len(TALK) - 1, {k: entry.get(k) for k in ("how", "ondevice", "quiet")})
    gone = [plain(w["w"]) for i, w in enumerate(words) if not eng.kept(rec)[i]]
    check("the first cut took the warm-up and the start over", gone[:4] == ["okay", "so", "this", "is"] and "over" in gone and "hi" not in gone, gone)
    check("...and one of the two \"I kept thinking\"", gone.count("kept") == 1 and gone.count("thinking") == 1, gone)
    if "um" in heard:
        check("...and the um", "um" in gone, gone)
    else:
        print("SKIP  the um   [this voice's um was not heard as one]")
    check("the first cut is marked as the rule's own", rec.get("cut_by") == "rule", rec.get("cut_by"))
    pv = TR.preview_path(KIT, key)
    pf = vm.facts(pv) if pv.is_file() else {}
    check("the page has a small copy it can play (H.264, upright)", pf.get("codec") in ("avc1", "h264") and pf.get("h", 0) > pf.get("w", 0)
          and abs(pf.get("length", 0) - length) < 0.3, pf)
    check("their video was only read", sha(clip) == was)
    left = [p.name for p in (TR.TALK_HOME / "work").rglob("*")] if (TR.TALK_HOME / "work").exists() else []
    check("the sound of their talk isn't kept", left == [], left)

    if page:
        c = page.c
        # ours (v22 ci): since v41 Edit my video also asks for the Assistant's full edit, and the page keeps the script
        # back (the old ready card is never shown) until the Assistant says the edit is done. So: the words arrive and
        # the page asks for the edit with its line to copy; then the chat's `editing --step done`, and the script shows.
        # (Before, this waited for the old ready card, which v41 hides for good: it could only time out.)
        c.wait_for("window.Talk.edState() === 'asked' && !document.getElementById('ask2').hidden"
                   " && document.getElementById('editLine').textContent.trim().length > 0", 20,
                   tell="[window.Talk.edState(), document.getElementById('status').textContent]")
        check("the words arrived and the page asks for the edit, with the line to copy",
              (TR.load(KIT).get("words") or []) and c.js("document.getElementById('ready').hidden"), c.text("#editLine"))
        TR.set_full_edit(KIT, "done")
        c.js("window.Talk.poll(true)")
        c.wait_for("window.Talk.edState() === 'done' && window.Talk.ready() && !document.getElementById('edDone').hidden"
                   " && document.querySelectorAll('#script .sent').length > 3", 20,
                   tell="[window.Talk.edState(), document.getElementById('status').textContent]")
        c.wait_for("(function(){ var v = document.querySelector('#screen video'); return v && v.readyState >= 2 && v.videoHeight > v.videoWidth; })()", 30,
                   tell="(function(){ var v = document.querySelector('#screen video'); return v ? [v.readyState, v.videoWidth, v.videoHeight, v.error && v.error.message] : 'no video'; })()")
        c.js("(function(){ var v = document.querySelector('#screen video'); v.muted = true; window.__t0 = v.currentTime; return v.play().then(function(){ return 1; }); })()")
        c.wait_for("document.querySelector('#screen video').currentTime > window.__t0 + 0.7", 20)
        check("the script is on the page, and its preview plays there, upright", True)
        c.js("document.querySelector('#screen video').pause()")
        check("nothing on the page went wrong", not c.page_errors(), c.page_errors())

    # ---- a longer talk, straight to the transcriber; and one that has no time left
    long = TR.TALK_HOME / "work" / "0123456789ab"
    long.mkdir(parents=True)
    with wave.open(str(long / "sound.wav"), "wb") as f:
        f.setnchannels(1), f.setsampwidth(2), f.setframerate(16000)
        for _ in range(4):
            f.writeframes(sound)
    t0 = time.time()
    got = tr.run(long / "sound.wav", "en-US", time.time() + 240)
    took = time.time() - t0
    check(f"four times as long a talk: every bit of it heard ({len(got['words'])} words, {took:.1f} s for {4 * length:.0f} s)",
          abs(len(got["words"]) - 4 * len(words)) <= 12 and [p.name for p in long.iterdir()] == ["sound.wav"], len(words))
    t0 = time.time()
    try:
        tr.run(long / "sound.wav", "en-US", time.time() + 0.4)
        check("a talk that runs out of time is stopped", False)
    except T.TalkProblem as e:
        check("a talk that runs out of time is stopped, at once", e.state == "too_long" and time.time() - t0 < 10, (e.state, time.time() - t0))
    shutil.rmtree(long, ignore_errors=True)

    # ---- Make it in CapCut
    code, ans = tp.make_from_page({"kit": KIT.name})
    check("Make it in CapCut starts", code == 200 and ans.get("ok") is True, (code, ans))
    t0 = time.time()
    while time.time() - t0 < 90:
        j = TR.make_for_page(KIT) or {}
        if j.get("state") not in ("queued", "running", "working"):
            break
        time.sleep(0.3)
    check("the CapCut project is made", j.get("state") == "done", j)
    found = [p for p in STORE.rglob("draft_content.json" if WIN else "draft_info.json")]
    check("it is the file CapCut reads on this computer", len(found) == 1, [str(p) for p in STORE.rglob("*")])
    if found:
        d = json.loads(found[0].read_text(encoding="utf-8"))
        text = json.dumps(d)
        clips = [m.get("path") for m in d["materials"]["videos"]]
        mine_ = {m["id"] for m in d["materials"]["videos"] if m.get("path") and Path(m["path"]) == clip}
        segs = max(([s for s in t["segments"] if s["material_id"] in mine_] for t in d["tracks"] if t["type"] == "video"), key=len)
        pieces = eng.pieces(TR.load(KIT))
        check("it plays their own video, by its real place", any(Path(p) == clip for p in clips if p) and all("\\" not in (p or "") for p in clips), clips)
        check(f"one clip for each piece that was kept ({len(pieces)})", len(segs) == len(pieces) and abs(d["duration"] / 1e6 - eng.reel_seconds(pieces)) < 0.2,
              (len(segs), d["duration"], eng.reel_seconds(pieces)))
        caps = [m for m in d["materials"]["texts"]]
        check(f"the words are on it ({len(caps)})", len(caps) >= 30, len(caps))
        if WIN:
            check("nothing in it points at a Mac", "/Applications" not in text and (d.get("platform") or {}).get("os") == "windows", d.get("platform"))
    shutil.rmtree(vf, ignore_errors=True)
except SystemExit:
    pass
except Exception as e:  # noqa: BLE001
    import traceback
    traceback.print_exc()
    check(f"the test ran to its end ({e.__class__.__name__})", False)

if page:
    page.stop()
if fails:
    print(f"\n{len(fails)} FAILED   (scratch kept: {TMP})")
    sys.exit(1)
shutil.rmtree(TMP, ignore_errors=True)
print("\nALL PASS")
