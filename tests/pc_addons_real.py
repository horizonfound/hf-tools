#!/usr/bin/env python3
"""A PC's add-ons really added, taken apart and put right, on GitHub's own Windows machine and nowhere else (it adds to,
and breaks, the add-ons of the Python running it).

    python tests/pc_addons_real.py arriving     a page goes on looking while "addons.py add basics" runs: it sees the
                                                video add-on by itself, with nothing restarted
    python tests/pc_addons_real.py broken       after that: a program that is gone, cut short, damaged, or that Windows
                                                won't let run; what check says of each, and what add puts right
    python tests/pc_addons_real.py download     "add talking" ended part way: nothing is left downloading, and the next
                                                one carries on to the end (SKIPs when the model is already there)

Every line says PASS, FAIL or SKIP. Exit 1 when something FAILED.
"""
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
S = ROOT / "plugins" / "the-engine" / "skills" / "studio-manager" / "scripts"
R = ROOT / "plugins" / "the-engine" / "skills" / "assistant-make-a-reel" / "scripts"
if os.environ.get("GITHUB_ACTIONS") != "true" or os.name != "nt" or not os.environ.get("STUDIO_HOME"):
    print("SKIP  only on GitHub's own Windows machine, with a Studio home of its own")
    sys.exit(0)
sys.path[:0] = [str(S), str(R)]
import this_computer  # noqa: E402
import addons  # noqa: E402
this_computer.utf8_output()
fails = []


def check(what, ok, got=None):
    fails.append(what) if not ok else None
    print(("PASS  " if ok else "FAIL  ") + what + ("" if ok or got is None else f"\n        got: {str(got)[:1500]}"), flush=True)


def run(*a):
    r = subprocess.run([sys.executable, str(S / "addons.py"), *a], capture_output=True, encoding="utf-8", errors="replace", timeout=1500)
    return r.returncode, r.stdout + r.stderr


def arriving():
    import video
    check("before: this page can't look through a video", not video.can_look() and not video.stopped_by_windows())
    addons.AGAIN = addons.AGAIN_BAD = 0.05                 # (a busy page: it looks, and looks, while pip is writing)
    p = subprocess.Popen([sys.executable, str(S / "addons.py"), "add", "basics"])
    looks, half = 0, 0
    while p.poll() is None:
        video.can_look()
        looks += 1
        half += bool(addons.version("imageio-ffmpeg")) and not addons.have("imageio-ffmpeg")
        time.sleep(0.02)
    check("the add-ons were added, READY", p.returncode == 0, p.returncode)
    end = time.time() + 30
    while time.time() < end and not video.can_look():
        time.sleep(0.1)
    check(f"the page that went on looking ({looks} times) sees it by itself, with nothing restarted", video.can_look(), addons._FOUND)
    check("and Windows was never blamed", not addons.blocked_path().exists() or "imageio-ffmpeg" not in addons._notes(), addons._notes())
    code, out = run("check")
    check("check says READY, and means it runs", code == 0 and "READY" in out, (code, out))


def broken_one(what, which, name, path, spoil):
    spoil(path)
    code, out = run("check", which)
    check(f"{name}, {what}: never READY; offered again", code == 3 and f"MISSING for {which}" in out and "READY" not in out, (code, out))
    code, out = run("add", which)
    check(f"{name}, {what}: put right on their yes", code == 0 and "READY" in out, (code, out))
    code, out = run("check", which)
    check(f"{name}, {what}: and it runs", code == 0, (code, out))


def gone(p):
    os.unlink(p)


def short(p):
    with open(p, "r+b") as f:
        f.truncate(os.path.getsize(p) // 2)


def spoilt(p):
    with open(p, "r+b") as f:
        f.write(b"not a program" * 200)


def blocked_one(which, name, path, page):
    subprocess.run(["icacls", path, "/deny", "*S-1-1-0:(X)"], check=True, stdout=subprocess.DEVNULL)      # nobody may start it
    try:
        code, out = run("check", which)
        check(f"Windows won't let {name} run: said as that, exit 5, no question", code == 5 and "Windows won't let it run" in out and "ASK" not in out and "READY" not in out, (code, out))
        code, out = run("add", which)
        check(f"Windows won't let {name} run: adding again downloads nothing", code == 1 and "doesn't run on this PC" in out and "Adding" not in out and "Downloading" not in out, (code, out))
        page()
    finally:
        subprocess.run(["icacls", path, "/remove:d", "*S-1-1-0"], check=True, stdout=subprocess.DEVNULL)
    code, out = run("check", which)
    check(f"once Windows lets {name} run: READY, and forgotten", code == 0 and "READY" in out and not addons._notes(), (code, out, addons._notes()))


def broken():
    import transcribe
    import video
    ff = addons._video_file()
    check("(the video add-on's own program)", bool(ff), ff)
    for what, spoil in (("gone", gone), ("cut short", short), ("damaged", spoilt)):
        broken_one(what, "basics", "imageio-ffmpeg", addons._video_file(), spoil)

    def page():
        addons._FOUND.clear()
        check("a page says so too, and not to set this PC up", not video.can_look() and video._pc_gap({"codec": "hvc1"})["words"] == this_computer.VIDEO_STOPPED_PC,
              (video.can_look(), video._pc_gap({"codec": "hvc1"})))
    blocked_one("basics", "imageio-ffmpeg", addons._video_file(), page)
    part = addons._own_file("pillow-heif", lambda f: f.name.startswith("_pillow_heif") and f.name.endswith(".pyd"))
    broken_one("gone", "basics", "pillow-heif", part, gone)
    if addons.model_dir() is None:
        return print("SKIP  the speech program   [talking isn't added here]")
    broken_one("gone", "talking", "sherpa-onnx", addons._find_speech(), gone)
    broken_one("damaged", "talking", "sherpa-onnx", addons._find_speech(), spoilt)
    dll = str(Path(addons._find_speech()).with_name("onnxruntime.dll"))
    broken_one("with its other half gone", "talking", "sherpa-onnx", dll, gone)

    def talk():
        addons._FOUND.clear()
        check("Edit my video says so too, and not to add it", transcribe.PcSpeech(addons.talking_home()).cant_start() == "pc_blocked")
    blocked_one("talking", "sherpa-onnx", addons._find_speech(), talk)


def curls():
    r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq curl.exe", "/NH"], capture_output=True, encoding="utf-8", errors="replace").stdout
    return r.lower().count("curl.exe")


def download():
    if addons.model_dir() is not None:
        return print("SKIP  the download   [the model is already here]")
    get = addons.talking_home() / "get"
    p = subprocess.Popen([sys.executable, str(S / "addons.py"), "add", "talking"])

    def size():
        return sum(x.stat().st_size for x in get.glob("*.part")) if get.is_dir() else 0
    end = time.time() + 600
    while time.time() < end and p.poll() is None and size() < 10_000_000:
        time.sleep(0.02)
    check("(it is downloading)", p.poll() is None and size() >= 10_000_000 and curls() >= 1, (p.poll(), size(), curls()))
    p.kill()                                               # only it: what it started is left to itself
    p.wait()
    time.sleep(3)
    a = size()
    time.sleep(2)
    check("ended part way: nothing is left downloading", curls() == 0 and size() == a, (curls(), a, size()))
    code, out = run("add", "talking")
    check("the next one carries on from there to the end", code == 0 and "READY: everything for talking" in out and addons.model_dir() is not None, (code, out))


{"arriving": arriving, "broken": broken, "download": download}[sys.argv[1]]()
print(f"\n{len(fails)} FAILED" if fails else "\nALL PASS")
sys.exit(1 if fails else 0)
