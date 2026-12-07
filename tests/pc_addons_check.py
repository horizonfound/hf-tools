#!/usr/bin/env python3
"""A PC's free add-ons (studio-manager/scripts/addons.py) and what they bring: iPhone photos (HEIC), iPhone videos
that play, stills from a video. Written to run on GitHub's Windows machine, and on a Mac.

    python tests/pc_addons_check.py            part A (any computer, no internet, nothing installed), then part B
                                               when this Python has the real add-ons (else part B is one SKIP)
    python tests/pc_addons_check.py --must     part B must run: no add-ons is a FAIL (GitHub's Windows, after
                                               "addons.py add basics" put the real ones there)
    python tests/pc_addons_check.py --model    also: "add talking" for real (500 MB), by itself

Part A uses a pretend PC (STUDIO_ADDONS_FOR_TESTS, a JSON file): nothing is ever installed or downloaded by it.
Part B on a Mac is the PC's own route: the add-ons must be in the Python running this (a venv), AVFoundation and sips
are switched off (ASSISTANT_NO_AVFOUNDATION, ASSISTANT_NO_SIPS), and the pretend PC names the venv's ffmpeg. Its clips
are made here (a 3-second iPhone-like video: HEVC, 10-bit, HLG, held upright); the HEIC is tests/fixtures/
made-up-iphone.heic, a made-up picture (upright 3024 x 4032, a red square in its top right corner).
Every line says PASS, FAIL or SKIP. Exit 1 only when something FAILED; the scratch folder is then kept.
"""
import contextlib
import hashlib
import io
import json
import os
import shutil
import struct
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
S = ROOT / "plugins" / "the-engine" / "skills" / "studio-manager" / "scripts"
R = ROOT / "plugins" / "the-engine" / "skills" / "assistant-make-a-reel" / "scripts"
FIX = ROOT / "tests" / "fixtures"
results = []
work = Path(tempfile.mkdtemp(prefix="assistant pc add-ons Zoë "))
STUDIO = work / "studio"
STUDIO.mkdir()
os.environ["STUDIO_HOME"] = str(STUDIO)
os.environ["STUDIO_NO_WINDOWS_FOR_TESTS"] = "1"
os.environ["ASSISTANT_TEST_OPEN"] = "front"
os.environ["ASSISTANT_TEST_CAPCUT"] = "1"
os.environ["PYTHONUTF8"] = "1"
for k in ("STUDIO_ADDONS_FOR_TESTS", "ASSISTANT_NO_FFMPEG", "ASSISTANT_NO_AVFOUNDATION", "ASSISTANT_NO_SIPS"):
    os.environ.pop(k, None)
sys.path[:0] = [str(S), str(R)]
import this_computer  # noqa: E402
import addons  # noqa: E402
this_computer.utf8_output()


def check(what, ok, detail=""):
    results.append(bool(ok))
    print(("PASS  " if ok else "FAIL  ") + what + (f"   [{str(detail)[:700]}]" if detail and not ok else ""), flush=True)


def skip(what, why):
    print(f"SKIP  {what}   [{why}]", flush=True)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


# ---------------------------------------------------------------- part A: a pretend PC

ALL = {"pillow": "13.0.0", "pillow-heif": "1.9.0", "imageio-ffmpeg": "0.8.2"}


class Pc:
    """A pretend PC: its add-ons in a JSON file, its own Studio home."""

    def __init__(self, name, **d):
        self.home = work / name
        self.home.mkdir()
        self.file = self.home / "addons.json"
        self.put(**dict({"windows": True, "bits": 64, "have": {}}, **d))

    def put(self, **d):
        self.file.write_text(json.dumps(d), encoding="utf-8")

    def now(self):
        return json.loads(self.file.read_text(encoding="utf-8"))

    def run(self, *args, **env):
        e = dict(os.environ, STUDIO_HOME=str(self.home), STUDIO_ADDONS_FOR_TESTS=str(self.file), **env)
        r = subprocess.run([sys.executable, str(S / "addons.py"), *args], capture_output=True, encoding="utf-8", errors="replace",
                           env=e, timeout=120)
        return r.returncode, r.stdout + r.stderr


def a_question():
    if this_computer.MAC:
        for cmd in (("check",), ("check", "talking"), ("add", "basics"), ("add", "talking")):
            r = subprocess.run([sys.executable, str(S / "addons.py"), *cmd], capture_output=True, encoding="utf-8", env=dict(os.environ), timeout=60)
            check(f"a Mac, addons.py {' '.join(cmd)}: nothing needs adding, exit 0",
                  r.returncode == 0 and r.stdout.strip() == "READY: nothing needs adding on this computer.", r.stdout + r.stderr)
        check("and a Mac is left exactly as it was (no lock, no log, no folder)", not any(STUDIO.iterdir()), list(STUDIO.iterdir()))
    pc = Pc("bare")
    before = pc.file.read_bytes()
    code, out = pc.run("check")
    check("a new PC: check names what is missing, its size, the one question and the command; exit 3; changes nothing",
          code == 3 and "MISSING for basics: Pillow, pillow-heif, imageio-ffmpeg (about 54 mb)" in out.replace("MB", "mb")
          and "It's called Pillow, and I can add it now" in out and "About 54 MB" in out and "addons.py add basics" in out
          and pc.file.read_bytes() == before and sorted(p.name for p in pc.home.iterdir()) == ["addons.json"], (code, out))
    pc = Pc("half", have={"pillow": "12.0.0"})
    code, out = pc.run("check", "basics")
    check("with Pillow there already: only the two others, and what they are for in plain words",
          code == 3 and "open iPhone photos and play iPhone videos and look through your footage" in out and "Pillow" not in out.replace("pillow-heif", ""), out)
    code, out = Pc("heic", have={k: v for k, v in ALL.items() if k != "pillow-heif"}).run("check")
    check("one missing: one small add-on, named, with its size", code == 3 and "To open iPhone photos on this PC I need one small free add-on (pillow-heif). About 7 MB" in out, out)
    code, out = Pc("ready", have=dict(ALL), ffmpeg=sys.executable).run("check")
    check("nothing missing: READY, exit 0", code == 0 and out.strip() == "READY: everything for basics is on this PC.", out)
    code, out = Pc("talk", have=dict(ALL)).run("check", "talking")
    check("talking: the speech program and the model, named, about 600 MB, and that their voice stays on the PC",
          code == 3 and "sherpa-onnx" in out and "Parakeet" in out and "About 600 MB" in out and "stay on your PC" in out and "imageio" not in out, out)
    check("and the page says the same size", "about 600 MB" in this_computer.TALKING_SETUP_PC, this_computer.TALKING_SETUP_PC)
    code, out = Pc("turned pillow down").run("check", "talking")
    check("talking on a PC with nothing yet: every one its yes adds is named, and nothing a talking reel doesn't use",
          code == 3 and all(x in out.split("ASK")[1] for x in ("(sherpa-onnx)", "(Parakeet)", "(imageio-ffmpeg)")) and "illow" not in out, out)
    code, out = Pc("small", bits=32, have=dict(ALL)).run("check", "talking")
    check("a 32-bit PC: talking can't be done here, said so, exit 4", code == 4 and out.startswith("NOT POSSIBLE HERE: "), (code, out))
    code, out = pc.run("add", "everything")
    check("a word it doesn't know: the commands, and nothing done", code == 64 and "addons.py check" in out, (code, out))


def a_adding():
    pc = Pc("yes")
    code, out = pc.run("add", "basics")
    check("on their yes: all three added, READY, exit 0", code == 0 and [x for x in out.splitlines() if x.startswith("Added")]
          == ["Added Pillow.", "Added pillow-heif.", "Added imageio-ffmpeg."] and out.strip().endswith("READY: everything for basics is on this PC."), out)
    b = pc.file.read_bytes()
    code, out = pc.run("add", "basics")
    check("run again: nothing to add, nothing changed", code == 0 and "Adding" not in out and pc.file.read_bytes() == b, out)
    pc = Pc("offline", pip={"pillow-heif": "NewConnectionError: Failed to establish a new connection"})
    code, out = pc.run("add", "basics")
    check("one that couldn't come: the others are still added, and it says which and why; exit 1",
          code == 1 and "COULDN'T ADD pillow-heif: I couldn't reach the internet." in out and "Added Pillow." in out
          and "Added imageio-ffmpeg." in out and "NOT READY: pillow-heif isn't on this PC yet, and can be tried again any time. The rest was added." in out, (code, out))
    pc.put(**dict(pc.now(), pip={}))
    code, out = pc.run("add", "basics")
    check("the next try adds only that one", code == 0 and [x for x in out.splitlines() if x.startswith("Adding")] == ["Adding pillow-heif..."], out)
    for text, want in (("No module named pip", "came without the part that adds things"), ("OSError: [Errno 28] No space left", "disk is full"),
                       ("ERROR: No matching distribution found for pillow-heif", "isn't made for this PC's Python yet"),
                       ("[WinError 4551] An Application Control policy has blocked this file", "Windows stopped it"),
                       ("ERROR: Could not install packages due to an OSError: [WinError 5] Access is denied", "something may have it open"),
                       ("ReadTimeoutError: Read timed out.", "couldn't reach the internet"), ("a thing nobody has seen", "something went wrong")):
        got = addons.why_pip(text)
        check(f"pip's \"{text[:34]}...\" in plain words: {got}", want in got and "Error" not in got, got)
    was = os.environ.get("STUDIO_ADDONS_FOR_TESTS")
    os.environ["STUDIO_ADDONS_FOR_TESTS"] = str(Pc("pins", have={"pillow": "11.1.0"}).file)
    try:
        cmd, plain, talk = addons.pip_command("pillow-heif"), addons.pip_command("imageio-ffmpeg"), addons.pip_command("sherpa-onnx-bin")
        check("a Pillow that works is never changed: pillow-heif is added beside pillow==11.1.0", cmd[-2:] == ["pillow-heif", "pillow==11.1.0"], cmd)
        check("only from PyPI, only ready-made, no settings of this PC's own read, nothing asked",
              all(x in cmd for x in ("--isolated", "--only-binary=:all:", "--no-input")) and cmd[cmd.index("--index-url") + 1] == "https://pypi.org/simple"
              and plain[-1] == "imageio-ffmpeg" and talk[-1] == "sherpa-onnx-bin==2.0.3", cmd)
    finally:
        os.environ.pop("STUDIO_ADDONS_FOR_TESTS") if was is None else os.environ.update(STUDIO_ADDONS_FOR_TESTS=was)
    pc = Pc("busy")
    with open(pc.home / "addons.lock", "a", encoding="utf-8") as f:
        check("(this test holds the one add-ons lock)", this_computer.try_lock(f) is True)
        code, out = pc.run("add", "basics")
        check("a second add at the same time is told, exit 2, nothing added", code == 2 and "right now" in out and pc.now()["have"] == {}, (code, out))
        this_computer.unlock(f)


def tar_of(path, extra=()):
    """A pretend model: the four files in a folder, as the real one has them, and anything else asked for."""
    with tarfile.open(path, "w:bz2") as t:
        def put(name, data):
            m = tarfile.TarInfo(name)
            m.size = len(data)
            t.addfile(m, io.BytesIO(data))
        for name, data in extra:
            if name.startswith("LINK "):
                m = tarfile.TarInfo(name[5:])
                m.type, m.linkname = tarfile.SYMTYPE, data
                t.addfile(m)
            else:
                put(name, data)
        for k, name in enumerate(addons.MODEL["files"]):
            put("parakeet/" + name, (b"%d model " % k) * 400)
        put("parakeet/test_wavs/0.wav", b"RIFF")
    return {"sha256": sha(path), "bytes": path.stat().st_size}


def a_model():
    base = {"have": dict(ALL, **{"sherpa-onnx-bin": "2.0.3"}), "speech": sys.executable, "ffmpeg": sys.executable, "room": 1000}
    arc = work / "model.tar.bz2"
    good = tar_of(arc, [("../../evil.txt", b"out"), ("LINK parakeet/tokens.txt", "/etc/hosts"), ("parakeet/decoder.int8.onnx/x", b"no")])
    pc = Pc("model", **dict(base, archive=str(arc), model=good, cut=200))
    code, out = pc.run("add", "talking")
    get = pc.home / "talking" / "get"
    part = next(get.glob("*.part"), None)
    check("a download that stops part way: said so, what came is kept, nothing opened; exit 1",
          code == 1 and "stopped part way. What has come so far is kept" in out and part and part.stat().st_size == 200
          and not (pc.home / "talking" / addons.MODEL["folder"]).exists(), (code, out))
    pc.put(**{k: v for k, v in pc.now().items() if k != "cut"})
    code, out = pc.run("add", "talking")
    d = pc.home / "talking" / addons.MODEL["folder"]
    check("the next run carries on from there, checks it, and puts the model in place; READY, exit 0",
          code == 0 and "READY: everything for talking is on this PC." in out and d.is_dir(), (code, out))
    check("only the four files it needs came out of it: no other file, no link, nothing outside its folder",
          d.is_dir() and sorted(x.name for x in d.iterdir()) == sorted(addons.MODEL["files"]) and not any(x.is_symlink() for x in d.iterdir())
          and not list(work.glob("evil.txt")) and not list(pc.home.rglob("evil.txt")), [str(x) for x in pc.home.rglob("*")])
    check("the download itself and the half-made folder are cleared away (both ours)", not list(get.iterdir()) and not list((pc.home / "talking").glob("building-*")))
    stamp = {x.name: x.stat().st_mtime_ns for x in d.iterdir()} if d.is_dir() else {}
    code, out = pc.run("add", "talking")
    check("run again: nothing downloaded, nothing changed", code == 0 and "Downloading" not in out and stamp == {x.name: x.stat().st_mtime_ns for x in d.iterdir()}, out)
    for what, model in (("another file of the same size (its sha256 is wrong)", dict(good, sha256="0" * 64)),
                        ("a longer file than it should be", dict(good, bytes=good["bytes"] - 50))):
        pc = Pc("wrong " + model["sha256"][:4] + str(model["bytes"]), **dict(base, archive=str(arc), model=model))
        code, out = pc.run("add", "talking")
        check(f"{what}: never opened, said so; exit 1", code == 1 and "isn't the file it should be, so I didn't open it" in out
              and not (pc.home / "talking" / addons.MODEL["folder"]).exists() and not list((pc.home / "talking" / "get").glob("*.part")), (code, out))
    broken = work / "broken.tar.bz2"
    broken.write_bytes(b"BZh9 this is not one")
    pc = Pc("broken", **dict(base, archive=str(broken), model={"sha256": sha(broken), "bytes": broken.stat().st_size}))
    code, out = pc.run("add", "talking")
    check("a file that can't be opened: plain words, nothing half-made left", code == 1 and "couldn't be put on this PC's disk" in out
          and "Traceback" not in out and not list((pc.home / "talking").glob("building-*")), (code, out))
    pc = Pc("full", **dict(base, archive=str(arc), model=good, room=10 ** 18))
    code, out = pc.run("add", "talking")
    check("a disk too full for it: said before anything is downloaded", code == 1 and "too full" in out and not list((pc.home / "talking" / "get").iterdir()), (code, out))
    stop = {"have": dict(ALL), "pip": {addons.SPEECH[0]: "[WinError 4551] An Application Control policy has blocked this file"}}
    pc = Pc("no speech program", **dict(base, **stop, speech="", archive=str(arc), model=good))
    code, out = pc.run("add", "talking")
    check("a speech program that couldn't be added: its model (500 MB, no use without it) isn't downloaded either",
          code == 1 and out.count("COULDN'T ADD") == 2 and "Windows stopped it" in out and not (pc.home / "talking").exists(), (code, out))


def a_talking_only():
    """Talking adds what a talking reel uses and nothing else, and READY goes by the same."""
    arc = work / "model2.tar.bz2"
    good = tar_of(arc)
    pc = Pc("only talking", speech=sys.executable, archive=str(arc), model=good, room=1000)
    code, out = pc.run("add", "talking")
    check("their yes to talking adds the three it named, and never the Pillow they said Not now to",
          code == 0 and sorted(pc.now()["have"]) == ["imageio-ffmpeg", "sherpa-onnx-bin"] and "READY: everything for talking" in out, (code, out, pc.now()))
    code, out = pc.run("check", "talking")
    check("and then talking is READY, whatever else this PC is without", code == 0 and out.startswith("READY"), (code, out))
    base = {"have": {"imageio-ffmpeg": "1", "sherpa-onnx-bin": "2.0.3"}, "speech": sys.executable, "room": 1000, "archive": str(arc), "model": good}
    for what, more, want, never in (
            ("no internet", {"curl": 6}, "I couldn't reach the internet", "kept"),
            ("the file is gone from where it was", {"curl": 22, "err": "curl: (22) The requested URL returned error: 404"}, "isn't where it should be any more", "again"),
            ("the place it comes from is unwell", {"curl": 22, "err": "curl: (22) The requested URL returned error: 503"}, "isn't answering properly just now", "kept"),
            ("a connection that drops half way", {"curl": 56, "cut": 200}, "What has come so far is kept", "internet."),
            ("a disk it can't be saved on", {"curl": 23}, "couldn't be saved on this PC", "kept")):
        pc = Pc("curl " + what, **dict(base, **more))
        code, out = pc.run("add", "talking")
        line = next((x for x in out.splitlines() if x.startswith("COULDN'T ADD")), "")
        check(f"the model's download, {what}: said as that", code == 1 and want in line and never not in line and "Traceback" not in out, (code, out))
    get = pc.home / "talking" / "get"
    (get / "old.tar.bz2.part.wrong").write_bytes(b"x" * 99)
    pc.put(**{k: v for k, v in pc.now().items() if k not in ("curl", "err")})
    code, out = pc.run("add", "talking")
    check("what an earlier run left that wasn't the right file is cleared", code == 0 and not list(get.iterdir()), (code, out, list(get.iterdir())))
    pc = Pc("in the way", **base)
    (pc.home / "talking").write_text("a file where the folder goes", encoding="utf-8")
    code, out = pc.run("add", "talking")
    check("a file in the way (or one held open): plain words, never Python's own", code == 1 and "COULDN'T ADD Parakeet" in out and "Traceback" not in out, (code, out))


def a_wont_run():
    """One that is on this PC and won't run: never READY, never asked for over and over, and said on the pages too."""
    pc = Pc("blocked", have=dict(ALL), wont={"imageio-ffmpeg": "blocked"})
    code, out = pc.run("check")
    check("Windows won't let it run: check says so, exit 5; not READY, and no question", code == 5 and out.startswith("WON'T RUN: imageio-ffmpeg was added to this PC, but Windows won't let it run.")
          and "READY" not in out and "ASK" not in out, (code, out))
    code, out = pc.run("add", "basics")
    check("adding again downloads nothing, and says the same", code == 1 and "COULDN'T ADD imageio-ffmpeg: Windows won't let it run." in out
          and "NOT READY: imageio-ffmpeg doesn't run on this PC." in out and "ran" not in pc.now() and "Nothing else changed" not in out, (code, out, pc.now()))
    check("it is remembered, for the pages", "imageio-ffmpeg" in json.loads((pc.home / "addons-blocked.json").read_text(encoding="utf-8")))
    pc.put(**dict(pc.now(), wont={}))
    code, out = pc.run("check")
    check("once it runs: READY, and forgotten", code == 0 and json.loads((pc.home / "addons-blocked.json").read_text(encoding="utf-8")) == {}, (code, out))
    pc = Pc("blocked and bare", have={k: v for k, v in ALL.items() if k == "imageio-ffmpeg"}, wont={"imageio-ffmpeg": "blocked"})
    code, out = pc.run("check")
    check("one that won't run never stops the others being offered", code == 3 and "WON'T RUN: imageio-ffmpeg" in out and "MISSING for basics: Pillow, pillow-heif (" in out, (code, out))
    pc = Pc("speech blocked", have=dict(ALL, **{"sherpa-onnx-bin": "2.0.3"}), speech=sys.executable, ffmpeg=sys.executable, wont={"sherpa-onnx-bin": "blocked"})
    code, out = pc.run("check", "talking")
    check("a speech program Windows stops: its 500 MB model is never asked for again", code == 5 and "WON'T RUN: sherpa-onnx" in out and "ASK" not in out, (code, out))
    code, out = pc.run("add", "talking")
    check("nor downloaded", code == 1 and "what it works with has to run on this PC first" in out and not (pc.home / "talking").exists(), (code, out))
    for what, words in (("broken", "it doesn't start on this PC"), ("gone", "took it away again (a virus checker, most likely)")):
        pc = Pc("is " + what, have=dict(ALL), wont={"imageio-ffmpeg": what})
        code, out = pc.run("check")
        check(f"{what}: offered, to be put there again", code == 3 and "MISSING for basics: imageio-ffmpeg" in out, (code, out))
        code, out = pc.run("add", "basics")
        check(f"{what}: pip is told to put it there all the same; still {what}, it says so", code == 1 and f"COULDN'T ADD imageio-ffmpeg: it was added, but " in out and words in out
              and pc.now()["ran"][-1][-3:] == ["--force-reinstall", "--no-deps", "imageio-ffmpeg"], (code, out, pc.now()))
        code, out = pc.run("check")
        check(f"{what}, and tried: not asked for again (exit 5)", code == 5 and "WON'T RUN" in out and "ASK" not in out, (code, out))
        pc.put(**dict(pc.now(), mends=True))
        code, out = pc.run("add", "basics")
        check(f"{what}: if they do ask, it is tried again, and READY when it works", code == 0 and "READY" in out and pc.run("check")[0] == 0, (code, out))
    was = os.environ.get("STUDIO_ADDONS_FOR_TESTS")
    os.environ["STUDIO_ADDONS_FOR_TESTS"] = str(Pc("put again", have={"pillow": "11.1.0", "sherpa-onnx-bin": "2.0.3"}).file)
    try:
        check("the speech program's two halves are put there again together", addons.pip_command("sherpa-onnx-bin", again=True)[-4:]
              == ["--force-reinstall", "--no-deps", "sherpa-onnx-bin==2.0.3", "sherpa-onnx-core==2.0.3"])
    finally:
        os.environ.pop("STUDIO_ADDONS_FOR_TESTS") if was is None else os.environ.update(STUDIO_ADDONS_FOR_TESTS=was)
    check("Windows' own words for a part it won't let in are known", addons.stopped_words("ImportError: DLL load failed while importing _pillow_heif: An Application Control policy has blocked this file.")
          and addons.stopped_words("OSError: [WinError 4551] x") and not addons.stopped_words("ImportError: DLL load failed while importing _x: The specified module could not be found."))


def a_arriving():
    """The video add-on arriving while one program (a page) goes on looking: its folder first, its program later."""
    import importlib
    import video
    import reel_page
    site = work / "site"
    pkg, info = site / "imageio_ffmpeg", site / "imageio_ffmpeg-0.8.2.dist-info"
    (pkg / "binaries").mkdir(parents=True)
    (pkg / "__init__.py").write_text("ASKED = []\ndef get_ffmpeg_exe():\n    ASKED.append(1)\n    raise RuntimeError('no')\n", encoding="utf-8")
    exe = pkg / "binaries" / "ffmpeg-win-x86_64-v9.0.2.exe"
    real = addons.needed, addons.AGAIN, addons.AGAIN_BAD, this_computer.run_program, list(sys.path), os.environ.get("PATH")
    seen, how, look = [], {"mode": "ok"}, addons.look_again

    def run(cmd, timeout, cwd=None):
        seen.append((list(cmd), timeout))
        if how["mode"] == "blocked":
            e = OSError("no")
            e.winerror = 4551
            raise e
        return (0 if how["mode"] == "ok" else 3), b"", ""
    had = sys.modules.pop("imageio_ffmpeg", None)
    addons._FOUND.clear()
    try:
        addons.needed, addons.AGAIN, addons.AGAIN_BAD, this_computer.run_program = (lambda: True), 0.0, 0.0, run
        addons.look_again = importlib.invalidate_caches        # (only this test's own add-on, where the real one is here too)
        sys.path[:] = [str(site)] + [x for x in sys.path if "site-packages" not in x]
        os.environ["PATH"] = str(work)
        importlib.invalidate_caches()
        check("its folder is there and its program isn't: not there yet", addons.ffmpeg_exe() == "" and not addons.have("imageio-ffmpeg"))
        exe.write_bytes(b"x" * 40)
        check("its program is still being written: not there yet, and not started", addons.ffmpeg_exe() == "" and not seen, seen)
        info.mkdir()
        (info / "METADATA").write_text("Metadata-Version: 2.1\nName: imageio-ffmpeg\nVersion: 0.8.2\n", encoding="utf-8")
        (info / "RECORD").write_text("imageio_ffmpeg/__init__.py,,\nimageio_ffmpeg/binaries/ffmpeg-win-x86_64-v9.0.2.exe,sha256=x,100\n", encoding="utf-8")
        check("its notes say it is bigger than it is so far: still not", addons.ffmpeg_exe() == "" and not addons.have("imageio-ffmpeg") and not seen, seen)
        exe.write_bytes(b"x" * 100)
        check("all of it there: the same program, still running, finds it", addons.ffmpeg_exe() == str(exe) and addons.have("imageio-ffmpeg"), addons._FOUND)
        check("having started it itself, with a limit, and once", len(seen) == 1 and seen[0][0][0] == str(exe) and seen[0][1] <= 60 and addons.ffmpeg_exe() and len(seen) == 1, seen)
        check("and never by asking the add-on, which remembers a no", "imageio_ffmpeg" not in sys.modules)
        how["mode"] = "bad"
        addons._FOUND.clear()
        check("a program that doesn't start: no, and not called Windows' doing", addons.ffmpeg_exe() == "" and not addons.stopped("imageio-ffmpeg"))
        how["mode"] = "blocked"
        addons._FOUND.clear()
        n = len(seen)
        gap = ""
        mac, video.avfoundation_here = video.avfoundation_here, (lambda: False)
        try:
            check("Windows stops it: no, and known as Windows' doing", addons.ffmpeg_exe() == "" and addons.stopped("imageio-ffmpeg") and video.stopped_by_windows() and not video.can_look())
            gap = video._pc_gap({"codec": "hvc1"})["words"]
            page = reel_page._footage_section(dict(reel_page.WORDS, **reel_page.EDITOR_WORDS), 1)
        finally:
            video.avfoundation_here = mac
        check("the page says that, and never to set this PC up", gap == this_computer.VIDEO_STOPPED_PC and "Windows won" in page and "set up my PC" not in page, gap)
        check("and it isn't tried over and over (each try shows them a box)", len(seen) == n + 1, len(seen) - n)
        how["mode"] = "ok"
        d = json.loads(addons.blocked_path().read_text(encoding="utf-8"))
        d["imageio-ffmpeg"]["at"] -= addons.HELD + 1
        addons.blocked_path().write_text(json.dumps(d), encoding="utf-8")
        check("later it is, and once it runs it is used, and forgotten", addons.ffmpeg_exe() == str(exe) and not addons.noted("imageio-ffmpeg"))
    finally:
        addons.needed, addons.AGAIN, addons.AGAIN_BAD, this_computer.run_program = real[:4]
        sys.path[:], addons.look_again = real[4], look
        os.environ["PATH"] = real[5] or ""
        addons._FOUND.clear()
        importlib.invalidate_caches()
        addons.blocked_path().unlink(missing_ok=True)
        if had is not None:
            sys.modules["imageio_ffmpeg"] = had


def a_heif():
    """The iPhone photo add-on, looked for by a page while only half of it is there."""
    import pictures
    try:
        import PIL  # noqa: F401
    except ImportError:
        return skip("the iPhone photo add-on arriving", "no Pillow in this Python")
    site = work / "site2"
    (site / "pillow_heif").mkdir(parents=True)
    f = site / "pillow_heif" / "__init__.py"
    half = "def register_heif_opener():\n    pass\n\n\ndef libheif_version():\n    %s\n"
    real, mods = (pictures._heif_ok, pictures._heif_when, list(sys.path)), {m: sys.modules.pop(m) for m in list(sys.modules) if m.split(".")[0] == "pillow_heif"}
    try:
        sys.path.insert(0, str(site))
        f.write_text(half % "raise ImportError('DLL load failed while importing _pillow_heif')", encoding="utf-8")
        pictures._heif_ok, pictures._heif_when = False, 0.0
        pictures._pillow()
        check("half of the iPhone photo add-on: not there yet", not pictures._heif_ok)
        f.write_text(half % "return '1.23.7'", encoding="utf-8")
        pictures._heif_when = 0.0
        pictures._pillow()
        check("all of it there: the same program, still running, finds it", pictures._heif_ok)
    finally:
        pictures._heif_ok, pictures._heif_when, sys.path[:] = real
        for m in [m for m in sys.modules if m.split(".")[0] == "pillow_heif"]:
            del sys.modules[m]
        sys.modules.update(mods)


CURL = """#!%s
import sys, time
a = sys.argv[1:]
at = int(a[a.index('-C') + 1]) if '-C' in a else 0
data = bytes(range(256)) * 40
out = sys.stdout.buffer
if 'forever' in a[-1]:
    open(a[-1].split('=')[1], 'w').write('up')
    while True:
        out.write(b'x' * 1000); out.flush(); time.sleep(0.05)
out.write(data[at:at + 4000]); out.flush()
sys.exit(0 if at + 4000 >= len(data) else 56)
"""


def a_download():
    """The model's download itself, with a pretend curl: carried on from where it stopped; ended with the one that started it."""
    if this_computer.WINDOWS:
        return skip("a pretend curl", "a script can't stand in for a program on a PC; part --model downloads for real")
    prog, part = work / "curl", work / "x.part"
    prog.write_text(CURL % sys.executable, encoding="utf-8")
    prog.chmod(0o755)
    real, addons._curl_program = addons._curl_program, (lambda: str(prog))
    sleep, addons.time.sleep = addons.time.sleep, (lambda s: None)
    try:
        addons._fetch("https://x/model", part)
        check("a download that drops is carried on by itself, every byte in its place", part.read_bytes() == bytes(range(256)) * 40, part.stat().st_size)
    finally:
        addons._curl_program, addons.time.sleep = real, sleep
    up, part = work / "up", work / "y.part"
    child = subprocess.Popen([sys.executable, "-c", f"import sys; sys.path.insert(0, {str(S)!r}); import addons; from pathlib import Path\n"
                              f"addons._curl_program = lambda: {str(prog)!r}\naddons._fetch('https://x/forever={up}', Path({str(part)!r}))"], env=dict(os.environ))
    end = time.time() + 20
    while time.time() < end and not (up.exists() and part.exists() and part.stat().st_size):
        time.sleep(0.05)
    child.kill()
    child.wait()
    time.sleep(1.0)
    a = part.stat().st_size
    time.sleep(0.6)
    left = subprocess.run(["pgrep", "-f", f"forever={up}"], capture_output=True, text=True).stdout.split()
    check("a run that is ended part way leaves nothing still downloading", a > 0 and part.stat().st_size == a and not left, (a, part.stat().st_size, left))


def a_words():
    """What a PC without them says: in plain words, and the one thing that fixes it."""
    for name in ("NO_PREVIEW", "HEVC_HELP", "NO_LOOK_PC", "NO_NAMES_PC", "NO_LOOK_CHAT"):
        w = getattr(this_computer, name)
        check(f"this_computer.{name} says what fixes it (set up my PC), with no jargon",
              "set up my PC" in w and not any(x in w for x in ("ffmpeg", "pip", "codec")), w)
    w = this_computer.VIDEO_STOPPED_PC
    check("when Windows won't let the add-on run: said plainly, and never to switch Windows' protection off",
          "Windows won't let" in w and not any(x in w.lower() for x in ("turn off", "switch off", "disable", "smart app")), w)


# ---------------------------------------------------------------- part B: the real add-ons

def real_ones():
    """imageio-ffmpeg's own ffmpeg, when this Python has all three add-ons; else (None, why)."""
    try:
        import imageio_ffmpeg
        import pillow_heif  # noqa: F401
        from PIL import Image  # noqa: F401
        return imageio_ffmpeg.get_ffmpeg_exe(), ""
    except Exception as e:  # noqa: BLE001
        return None, f"this Python doesn't have the add-ons ({e})"


COLOURS = ("red", "lime", "blue")


def clip(ff, out, hevc=True, turn=True):
    """Three seconds, one colour a second, a white band down the stored left side, a tone; held upright like a phone."""
    g = ";".join(f"color=c={c}:s=1280x720:r=30:d=1[c{k}]" for k, c in enumerate(COLOURS))
    g += ";" + "".join(f"[c{k}]" for k in range(3)) + "concat=n=3:v=1,drawbox=x=0:y=0:w=160:h=720:color=white:t=fill"
    flat = out.with_name("flat " + out.name)
    enc = (["-c:v", "libx265", "-preset", "ultrafast", "-pix_fmt", "yuv420p10le", "-tag:v", "hvc1", "-x265-params",
            "log-level=error:keyint=60:pools=2:colorprim=bt2020:transfer=arib-std-b67:colormatrix=bt2020nc"] if hevc else
           ["-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-profile:v", "high"])
    subprocess.run([ff, "-v", "error", "-y", "-f", "lavfi", "-i", g, "-f", "lavfi", "-i", "sine=f=440:r=44100:d=3", *enc,
                    "-c:a", "aac", str(flat)], check=True, timeout=300)
    subprocess.run([ff, "-v", "error", "-y", *(["-display_rotation", "-90"] if turn else []), "-i", str(flat), "-c", "copy",
                    *(["-tag:v", "hvc1"] if hevc else []), str(out)], check=True, timeout=120)
    flat.unlink()
    return out


def colour(rgb):
    r, g, b = rgb
    return ("white" if min(rgb) > 150 else "red" if r > 1.6 * max(g, b) else "lime" if g > 1.6 * max(r, b) else "blue" if b > 1.6 * max(r, g) else str(rgb))


def picture(p):
    from PIL import Image
    im = Image.open(p).convert("RGB")
    w, h = im.size
    return (w, h), colour(im.getpixel((w // 2, h // 2))), colour(im.getpixel((w // 2, 6))), colour(im.getpixel((w // 2, h - 7)))


def b_video(ff, phone, d):
    import video
    check("this computer can look through a video", video.can_look() and not video.avfoundation_here())
    f = video.facts(phone)
    check("(the pretend iPhone video: HEVC, 10-bit, held upright, doesn't play as it is)",
          f["codec"] in video.HEVC and f["bits"] == 10 and (f["w"], f["h"]) == (720, 1280) and not f["plays_as_is"], f)
    h = sha(phone)
    r = video.stills(phone, [0, 0.5, 0.95, 1.0, 1.5, 2.5, 2.99, 50], d / "looks", edge=480)
    st = r.get("stills") or []
    check("eight stills asked for, eight taken", r.get("ok") and len(st) == 8 and all(x.get("file") for x in st), r)
    got = [picture(Path(r["folder"]) / x["file"]) for x in st if x.get("file")] if r.get("ok") else []
    check("each shows the moment asked for (red, then green from 1.0, then blue; past the end, the last)",
          [g[1] for g in got] == ["red", "red", "red", "lime", "lime", "blue", "blue", "blue"], [g[1] for g in got])
    check("each stands upright: 270 x 480, the band at the top", all(g[0] == (270, 480) and (g[2], g[3]) == ("white", g[1]) for g in got), got)
    check("each is labelled with the time it really is, within a picture's length",
          all(abs(x["at"] - min(x["asked"], 2.97)) < 0.05 for x in st if "at" in x), [(x.get("asked"), x.get("at")) for x in st])
    out = d / "copy" / "preview.mp4"
    r = video.preview_copy(phone, out, f=f)
    g = video.facts(out) if out.is_file() else {}
    check("the small copy: H.264, 540 x 960, upright, plays in a page, the same length, with its sound",
          r.get("ok") and g.get("plays_as_is") and (g["w"], g["h"]) == (540, 960) and abs(g["length"] - f["length"]) < 0.15 and g["has_audio"], (r, g))
    if out.is_file():
        r2 = video.stills(out, [0.5, 1.5, 2.5], d / "looks2", edge=480)
        cols = [picture(Path(r2["folder"]) / x["file"])[1:3] for x in r2.get("stills") or [] if x.get("file")]
        check("the copy's colours are the video's own (an iPhone's HDR brought down, not washed out)", cols == [(c, "white") for c in COLOURS], cols)
    check("no half-made file is left beside the copy", [x.name for x in (d / "copy").iterdir()] == ["preview.mp4"], list((d / "copy").iterdir()))
    check("the video itself is byte for byte what it was", sha(phone) == h)
    bad = d / "cut off.mov"
    bad.write_bytes(phone.read_bytes()[:phone.stat().st_size * 2 // 3])
    try:
        r = video.stills(bad, [1], d / "looks3")
        r2 = video.preview_copy(bad, d / "copy3" / "preview.mp4")
        check("a video cut off part way: plain words, no copy", not r.get("ok") and not r2.get("ok") and r.get("words") and not (d / "copy3" / "preview.mp4").exists(), (r, r2))
    except Exception as e:  # noqa: BLE001
        check("a video cut off part way: plain words, no copy", False, repr(e))
    old = video.preview_copy(phone, d / "copy4" / "preview.mp4", f=f, timeout=1.2)
    check("a copy past its time is stopped, and nothing is left of it (or it was that quick)",
          old.get("ok") or not list((d / "copy4").iterdir()), (old, list((d / "copy4").iterdir())))
    r = video.render_broll([{"path": phone, "src": 0, "dur": 1.0}], d / "Reels" / "B-roll.mp4", words={"text": "Hi"})
    check("Save my video still answers as a PC (it is a Mac's), and makes nothing", r.get("state") == "pc" and r.get("words") == this_computer.NO_VIDEO_PC and not (d / "Reels").exists(), r)
    os.environ["ASSISTANT_NO_FFMPEG"] = "1"
    try:
        check("switched off, it can't (the next check asks for that)", not video.can_look())
    finally:
        os.environ.pop("ASSISTANT_NO_FFMPEG")
    # Windows itself stops the program: said as that, and not tried again and again
    real = this_computer.run_program

    def stopped(*_a, **_k):
        e = OSError("blocked")
        e.winerror = 4551
        raise e
    this_computer.run_program = stopped
    try:
        r = video.stills(phone, [1], d / "looks4")
        r2 = video.preview_copy(phone, d / "copy5" / "preview.mp4")
        check("Windows won't let it start: said in those words, nothing made, and not asked again for a while",
              r.get("words") == this_computer.VIDEO_STOPPED_PC and r2.get("words") == this_computer.VIDEO_STOPPED_PC
              and not video.can_look() and not (d / "looks4").exists(), (r, r2))
    finally:
        this_computer.run_program = real
        video._STOPPED[0] = 0.0
        check("and every other program of the Assistant's knows", addons.stopped("imageio-ffmpeg", again=False))
        addons.unnote("imageio-ffmpeg")
    check("and it works again once Windows lets it", video.can_look())


def tiny_jpeg(path, w, h):
    sof = b"\xff\xc0" + struct.pack(">HBHHB", 17, 8, h, w, 3) + bytes([1, 0x11, 0, 2, 0x11, 1, 3, 0x11, 1])
    path.write_bytes(b"\xff\xd8" + sof + b"\xff\xd9")


def make_kit():
    home = work / "The Assistant"
    subprocess.run([sys.executable, str(S / "posts.py"), "setup", "--home", str(home)], capture_output=True, env=dict(os.environ), timeout=60)
    kit = home / "Your Content" / "2026-11-04 Zoë"
    (kit / "Photos").mkdir(parents=True)
    (kit / ".kit").mkdir()
    rows = []
    for n in range(1, 7):
        f = kit / "Photos" / f"p-{n:03d}.jpg"
        tiny_jpeg(f, 1080, 1350)
        rows.append({"n": n, "file": str(f), "w": 1080, "h": 1350, "way": "tall"})
    (kit / ".kit" / "kit.json").write_text(json.dumps({"name": "Zoë", "date": "2026-11-04", "folder": kit.name, "source": "drop",
                                                       "photos": [Path(r["file"]).name for r in rows], "picks": {"reel": [1, 2, 3]}}), encoding="utf-8")
    (kit / ".kit" / "sheet.json").write_text(json.dumps({"folder": str(kit / "Photos"), "photos": rows}), encoding="utf-8")
    return kit


def settled(reel_page, kit, seconds=300):
    end = time.time() + seconds
    while True:
        f = reel_page.footage_for_page(kit)
        if all(v["preview"] not in ("waiting", "making", "coming") for v in f["videos"]) or time.time() > end:
            return {v["name"]: v for v in f["videos"]}
        time.sleep(0.3)


def b_page(phone, plain):
    import reel_page
    import video
    kit = make_kit()
    fd = kit / "Footage"
    fd.mkdir()
    shutil.copyfile(phone, fd / "IMG 1.MOV")
    shutil.copyfile(plain, fd / "plain.mp4")
    was = {p.name: sha(p) for p in fd.iterdir()}
    for p in fd.iterdir():                         # (a file changed in the last moments counts as still being copied in)
        os.utime(p, (time.time() - 60, time.time() - 60))
    os.environ["ASSISTANT_NO_FFMPEG"] = "1"
    v = settled(reel_page, kit)
    check("without the add-on the iPhone video can't be played (plain words), and the other plays with no strip",
          v["IMG 1.MOV"]["preview"] in ("pc", "hevc_pc") and "set up my PC" in (v["IMG 1.MOV"]["words"] or "")
          and (v["plain.mp4"]["preview"], v["plain.mp4"]["strip"]) == ("ready", []), v)
    page = reel_page.page_html(kit.name, "Zoë")
    check("and the page says so (its own lines for a PC without it)", "can&#x27;t look through your videos" in page or "can't look through your videos" in page, "")
    os.environ.pop("ASSISTANT_NO_FFMPEG")
    t0 = time.time()
    v = settled(reel_page, kit)
    check("the add-on arrives while the page is open: both play, with a strip of stills, and nothing was restarted (%.0f s)" % (time.time() - t0),
          all(x["preview"] == "ready" and x["strip"] for x in v.values()), v)
    key = v["IMG 1.MOV"]["key"]
    copy = reel_page._prev_dir(kit, key) / "preview.mp4"
    check("the iPhone video plays from a small copy in the Assistant's own hidden folder", copy.is_file() and video.facts(copy)["plays_as_is"] and ".kit" in copy.parts, copy)
    rec = reel_page._prev_rec(kit, key)
    p = reel_page._prev_dir(kit, key) / rec["strip"] / rec["stills"][0]["file"]
    check("its strip's stills are real and upright", picture(p)[1:3] == ("red", "white"), p)
    page = reel_page.page_html(kit.name, "Zoë")
    check("and the page is the whole one now: the line to copy for a footage look, no line for a PC without it",
          "set up my PC" not in page and "class='line' hidden" not in page and not reel_page.pc_footage(), "")
    check("B-roll's finished video is still said to be a Mac's", reel_page.no_saved_video())
    code, j = reel_page.change_moments({"kit": kit.name, "do": "add", "video": key, "start": 1.2, "seconds": 1})
    mid = j["moments"][0]["id"] if code == 200 else ""
    f = reel_page.moment_still_file(kit, mid) if mid else None
    check("a clip's card gets its own still", f is not None and picture(f)[1] == "lime", (code, j, f))

    def run(*a):
        r = subprocess.run([sys.executable, str(S / "footage.py"), *a], capture_output=True, encoding="utf-8", errors="replace",
                           env=dict(os.environ), timeout=400)
        return r.returncode, r.stdout + r.stderr
    looks = kit / ".kit" / "footage" / "looks"
    code, out = run("scan", kit.name)
    png = sorted(p.name for p in looks.rglob("*.png"))
    check("\"Look through my footage\" makes its sheets (exit 0)", code == 0 and len(png) >= 2, (code, png, out[-600:]))
    if png:
        pics = next(p for p in looks.rglob("*.png"))
        from PIL import Image
        im = Image.open(pics).convert("RGB")
        cols = {colour(im.getpixel((x, y))) for x in range(5, im.width, 12) for y in range(5, im.height, 12)}
        check("a sheet really has the pictures on it (the three colours)", {"red", "lime", "blue"} <= cols, cols)
    code, out = run("close", kit.name, key, "0", "2")
    check("the close look makes its sheets too", code == 0 and len(list(looks.rglob("*.png"))) > len(png), (code, out[-500:]))
    n = len(list(looks.rglob("*.png")))
    code, out = run("picks", kit.name)
    check("\"Name my clips\" has a sheet to read for each of their clips", code == 0 and len(list(looks.rglob("*.png"))) == n + 1 and mid in out, (code, out[-500:]))
    import single_posts
    cover = work / "cover.jpg"
    check("a single post made of a video shows a picture of it", single_posts._video_cover(("video", fd / "IMG 1.MOV"), cover) and picture(cover)[1] == "red", "")
    check("their videos are byte for byte what they were", was == {p.name: sha(p) for p in fd.iterdir()})


def b_backup(phone):
    """A backup of clips: each gets a still, and the pages the look reads."""
    import clips
    d = work / "Card"
    (d / "_studio").mkdir(parents=True)
    shutil.copyfile(phone, d / "C0001.MOV")
    (d / "_studio" / "manifest.json").write_text("{}", encoding="utf-8")
    (d / "_studio" / "groups.json").write_text(json.dumps({"groups": [{"id": "g01", "files": ["C0001.MOV"]}]}), encoding="utf-8")
    h = sha(d / "C0001.MOV")
    out = d / "_studio" / "groups" / "clip.jpg"
    out.parent.mkdir()
    check("a clip on a card gets a still for the report", clips.still(d / "C0001.MOV", out, 500) is True and out.is_file() and picture(out)[0][1] == 500, out.is_file() and picture(out))
    check("and the pages the Assistant names clips from", clips.sheets(d) == 0 and list((d / "_studio" / "clip-sheets").glob("*.png")), "")
    check("the clip is byte for byte what it was", sha(d / "C0001.MOV") == h)


def b_heic():
    import pictures
    src = work / "IMG_4471 Zoë.HEIC"
    shutil.copyfile(FIX / "made-up-iphone.heic", src)
    h = sha(src)
    out = work / "small.jpg"
    check("an iPhone photo becomes a small picture", pictures.heic_ok() and pictures.make_jpeg(src, out, 800), pictures.why_not(src))
    if out.is_file():
        from PIL import Image
        im = Image.open(out).convert("RGB")
        corner = [colour(im.getpixel(p)) for p in ((im.width - 20, 20), (20, 20), (20, im.height - 20), (im.width - 20, im.height - 20))]
        check("upright, with the red corner where it belongs", im.size == (600, 800) and corner[0] == "red" and "red" not in corner[1:], (im.size, corner))
    check("and its size is read upright", tuple(pictures.size_of(src)[:2]) == (3024, 4032), pictures.size_of(src))
    import capcut
    store = work / "CapCut"
    store.mkdir()
    real = this_computer.WINDOWS, capcut.capcut_open
    this_computer.WINDOWS, capcut.capcut_open = True, (lambda: False)
    plan = {"name": "Zoë reel", "photos": [{"path": str(src), "w": 3024, "h": 4032, "start": 0.0, "dur": 1.5},
                                           {"path": str(FIX / "made-up-iphone.heic"), "start": 1.5, "dur": 1.0},
                                           {"path": str(src), "w": 3024, "h": 4032, "start": 2.5, "dur": 1.0}], "song": None}
    said = io.StringIO()
    try:
        with contextlib.redirect_stdout(said):
            dest, draft = capcut.write(plan, store)
        mats = draft["materials"]["videos"]
        names = sorted(p.name for p in Path(dest).glob("*.jpg"))
        check("on a PC a reel's iPhone photos go to CapCut as full-size JPEGs, in the project's own folder, one each",
              names == ["IMG_4471 Zoë.jpg", "draft_cover.jpg", "made-up-iphone.jpg"]
              and [Path(m["path"].replace("\\", "/")).name for m in mats[:3]] == ["IMG_4471 Zoë.jpg", "made-up-iphone.jpg", "IMG_4471 Zoë.jpg"]
              and all(Path(m["path"]).is_file() and (m["width"], m["height"]) == (3024, 4032) for m in mats[:3]), (names, [m["path"] for m in mats]))
        from PIL import Image
        check("full size, and upright", Image.open(Path(dest) / "made-up-iphone.jpg").size == (3024, 4032))
        check("the plan handed in is left as it was", plan["photos"][0]["path"] == str(src))
    except (Exception, SystemExit) as e:  # noqa: BLE001
        check("on a PC a reel's iPhone photos go to CapCut as JPEGs", False, f"{e!r} {said.getvalue()[-300:]}")
    finally:
        this_computer.WINDOWS, capcut.capcut_open = real
    if not this_computer.WINDOWS:
        check("a Mac's plan is handed on exactly as it came", capcut._pc_iphone_photos(plan, store, store) is plan)
    check("the iPhone photo is byte for byte what it was", sha(src) == h)


def part(name, fn, *a):
    print(f"\n-- {name}", flush=True)
    try:
        fn(*a)
    except BaseException as e:  # noqa: BLE001
        import traceback
        check(f"{name}: ran to the end", False, f"{e!r} | {traceback.format_exc()[-900:]}")
        if isinstance(e, KeyboardInterrupt):
            raise


def main():
    print(f"This is a {this_computer.COMPUTER}, Python {sys.version.split()[0]}.", flush=True)
    part("A1: what is missing, and the question", a_question)
    part("A2: adding, after a yes", a_adding)
    part("A3: the speech model (a pretend one)", a_model)
    part("A4: the words of a PC without them", a_words)
    part("A5: talking, and nothing it doesn't use", a_talking_only)
    part("A6: one that is here and won't run", a_wont_run)
    part("A7: one that arrives while a page is open", a_arriving)
    part("A8: the download", a_download)
    part("A9: iPhone photos, half of it there", a_heif)
    ff, why = real_ones()
    if ff is None:
        if "--must" in sys.argv:
            check("part B: the real add-ons are here", False, why)
        else:
            skip("part B: videos and iPhone photos with the real add-ons", why)
    else:
        if not this_computer.WINDOWS:
            f = work / "pretend.json"
            f.write_text(json.dumps({"windows": True, "ffmpeg": ff, "have": dict(ALL)}), encoding="utf-8")
            os.environ.update(STUDIO_ADDONS_FOR_TESTS=str(f), ASSISTANT_NO_AVFOUNDATION="1", ASSISTANT_NO_SIPS="1")
        d = work / "Clips 50% off"
        d.mkdir()
        phone, plain = clip(ff, d / "IMG 1.MOV"), clip(ff, d / "plain.mp4", hevc=False)
        part("B1: an iPhone video, with the real add-on", b_video, ff, phone, d)
        part("B2: the reel page and the footage look", b_page, phone, plain)
        part("B3: clips on a card", b_backup, phone)
        part("B4: iPhone photos", b_heic)
    if "--model" in sys.argv:
        r = subprocess.run([sys.executable, str(S / "addons.py"), "add", "talking"], env=dict(os.environ), timeout=3600)
        check("add talking, for real", r.returncode == 0 and addons.speech_exe() and addons.model_dir(), r.returncode)
    failed = results.count(False)
    print(f"\n{len(results)} checks, {sum(results)} passed, {failed} failed." + (f"  Scratch folder, kept to look at: {work}" if failed else ""))
    if not failed:
        shutil.rmtree(work, ignore_errors=True)
    return 1 if failed else 0


if __name__ == "__main__":
    code = main()
    sys.stdout.flush()
    os._exit(code)           # (the reel page's preview worker is a thread that never ends)
