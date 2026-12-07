#!/usr/bin/env python3
"""The Assistant, by Horizon Found. A PC's free add-ons: which are there, and adding them once the photographer says yes.

    python3 addons.py check [basics | talking]   changes nothing: what is missing, how big it is, and the question to ask
    python3 addons.py add basics | talking       ONLY after their yes in the chat: adds what is missing. Safe to run again.

A Mac needs none of this: both commands say so and change nothing (exit 0).

basics   Pillow (small pictures), pillow-heif (iPhone photos, HEIC) and imageio-ffmpeg (stills from a video, the small
         copy a page can play, a talking video's sound). Ordinary Python add-ons, from PyPI, ready-made only.
talking  the basics, plus the speech program (sherpa-onnx) and NVIDIA's speech model (Parakeet): the one file here that
         is not a Python add-on, so its size and its sha256 are written below and checked before it is opened.

The rules: nothing is added without their yes (the chat asks; this file only adds); everything else still runs with
none of it; nothing of theirs is sent anywhere (these are downloads only); a Pillow that works is never changed (a
running page has it open, and Windows can't replace a file in use); one add at a time on this computer; every step has
a time limit, and a run that was cut off carries on when it is run again.

check: exit 0 ready, 3 something is missing, 4 can't be done on this computer. add: exit 0 ready, 1 something couldn't
be added (it says what, in plain words; running it again is safe), 2 another add is at work, 4 can't be done here.

STUDIO_ADDONS_FOR_TESTS: a test's own JSON file in place of this computer's add-ons (see pretend()). With it nothing
is ever installed or downloaded.

Python 3.9, standard library only.
"""
import hashlib
import importlib
import importlib.metadata
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tarfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import this_computer  # noqa: E402

# (the add-on's name on PyPI, what Python calls it, about how many MB it downloads)
BASICS = (("pillow", "PIL", 8), ("pillow-heif", "pillow_heif", 7), ("imageio-ffmpeg", "imageio_ffmpeg", 39))
SPEECH = ("sherpa-onnx-bin", "2.0.3", 39)          # held to one version: what it prints is read word by word
NAMES = {"pillow": "Pillow", "sherpa-onnx-bin": "sherpa-onnx", "model": "Parakeet, NVIDIA's speech model"}
MODEL = {
    "url": "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/"
           "sherpa-onnx-nemo-parakeet-unified-en-0.6b-int8-non-streaming.tar.bz2",
    "sha256": "99f63605b3a85a54c250c0869670a687b7d6598a47bf2421515e1f839a76e150",
    "bytes": 501350460,
    "folder": "parakeet-unified-en",               # in <Studio home>/talking
    "files": ("encoder.int8.onnx", "decoder.int8.onnx", "joiner.int8.onnx", "tokens.txt"),
}
PYPI = "https://pypi.org/simple"
PIP_LIMIT = 600                # seconds one add-on may take
MODEL_LIMIT = 2400             # seconds the model's download may take (run again: it carries on)
UNPACK_LIMIT = 900
MODEL_ROOM = 3_000_000_000     # bytes free before the model is started (its download and itself, with room to spare)
AGAIN = 5.0                    # seconds before something that wasn't there is looked for again
WHICH = ("basics", "talking")
# Windows' own numbers when it will not let a program start: app control (4551), the virus checker (225), a policy
# (1260), access denied (5)
STOPPED_BY_WINDOWS = (4551, 225, 1260, 5)


def say(msg=""):
    try:
        print(msg, flush=True)
    except (OSError, ValueError):
        pass


# ---------------------------------------------------------------- this computer, or a test's pretend one

def pretend():
    """A test's add-ons (STUDIO_ADDONS_FOR_TESTS, a JSON file), or None. {"windows": true, "bits": 64, "have":
    {"pillow": "13.0.0", ...}, "ffmpeg": a program or "", "speech": a program or "", "pip": {"pillow-heif": "ok" or
    one of pip's failures as text}, "archive": a file in place of the model's download, "model": {"sha256", "bytes"}}."""
    p = os.environ.get("STUDIO_ADDONS_FOR_TESTS")
    if not p:
        return None
    try:
        d = json.loads(Path(p).read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def needed():
    """True on a PC: the one computer these are for."""
    t = pretend()
    return bool(t.get("windows")) if t is not None else this_computer.WINDOWS


def sixty_four():
    """A 64-bit Windows and a 64-bit Python (the speech program is made for nothing else)."""
    t = pretend()
    return (int(t.get("bits") or 64) == 64) if t is not None else sys.maxsize > 2 ** 32


def talking_possible():
    """Can talking reels be made on this computer at all (a Mac, or a 64-bit PC)? Not whether they are set up."""
    return not needed() or sixty_four()


def studio_home():
    return Path(os.environ.get("STUDIO_HOME") or (Path.home() / ".studio"))


def talking_home():
    return studio_home() / "talking"


def look_again():
    """Let a program that has been running since before an add-on was added (a page server) see it."""
    importlib.invalidate_caches()
    if not this_computer.WINDOWS:
        return
    try:
        import site
        user = site.getusersitepackages()
        if site.ENABLE_USER_SITE is not False and user not in sys.path and os.path.isdir(user):
            site.addsitedir(user)
    except Exception:  # noqa: BLE001  (no such folder on this computer)
        pass


def version(name):
    """The add-on's version, or "" when it isn't here."""
    t = pretend()
    if t is not None:
        return str((t.get("have") or {}).get(name) or "")
    try:
        return importlib.metadata.version(name) or ""
    except Exception:  # noqa: BLE001  (not here, or its own notes can't be read)
        return ""


def have(name):
    if version(name):
        return True
    if pretend() is not None:
        return False
    module = next((m for n, m, _mb in BASICS if n == name), None)
    try:
        return bool(module) and importlib.util.find_spec(module) is not None
    except (ImportError, ValueError):
        return False


# ---------------------------------------------------------------- the programs inside them

_FOUND = {}              # what -> (path or "", when it was looked for)


def _kept(what, find):
    """A program found once is remembered; one that isn't there is looked for again after a few seconds, so a page
    that is already open sees an add-on the moment it is added."""
    if pretend() is not None:
        return find()
    path, when = _FOUND.get(what, ("", 0.0))
    if path and os.path.isfile(path):
        return path
    if time.time() - when < AGAIN:
        return ""
    look_again()
    try:
        path = find() or ""
    except Exception:  # noqa: BLE001
        path = ""
    _FOUND[what] = (path, time.time())
    return path


def _find_ffmpeg():
    t = pretend()
    if t is not None:
        p = str(t.get("ffmpeg") or "")
        return p if p and os.path.isfile(p) else ""
    try:
        import imageio_ffmpeg
        p = imageio_ffmpeg.get_ffmpeg_exe()          # the add-on's own, whose parts are known
        if p and os.path.isfile(p):
            return p
    except Exception:  # noqa: BLE001  (not here)
        pass
    return shutil.which("ffmpeg") or ""


def ffmpeg_exe():
    """The program that reads a video on a PC (imageio-ffmpeg's own, else one already on the PC), or ""."""
    if os.environ.get("ASSISTANT_NO_FFMPEG"):
        return ""
    return _kept("ffmpeg", _find_ffmpeg)


def _find_speech():
    t = pretend()
    if t is not None:
        p = str(t.get("speech") or "")
        return p if p and os.path.isfile(p) else ""
    for f in importlib.metadata.files(SPEECH[0]) or []:
        if f.name.lower() in ("sherpa-onnx-offline.exe", "sherpa-onnx-offline"):
            p = os.path.abspath(str(f.locate()))
            if os.path.isfile(p):
                return p
    return ""


def speech_exe():
    """The speech program, or ""."""
    return _kept("speech", _find_speech)


def model_dir():
    """The speech model's folder when all of it is there, else None."""
    d = talking_home() / MODEL["folder"]
    try:
        return d if all((d / f).stat().st_size > 0 for f in MODEL["files"]) else None
    except OSError:
        return None


# ---------------------------------------------------------------- what is missing, and the question

def missing(which="basics"):
    """The names of what isn't here yet, in the order it is added. [] on a Mac, always."""
    if not needed():
        return []
    look_again()
    out = [n for n, _m, _mb in BASICS if not have(n)]
    if which == "talking":
        if version(SPEECH[0]) != SPEECH[1] or not speech_exe():
            out.append(SPEECH[0])
        if model_dir() is None:
            out.append("model")
    return out


def megabytes(names):
    sizes = {n: mb for n, _m, mb in BASICS}
    sizes.update({SPEECH[0]: SPEECH[2], "model": round(MODEL["bytes"] / 1e6)})
    return sum(sizes.get(n, 0) for n in names)


def about(mb):
    return f"About {mb} MB" if mb < 100 else f"About {int(round(mb / 100.0)) * 100} MB"


def question(which, names):
    """What to ask them, once, in plain words: what it is, how big, and what it is for."""
    size = about(megabytes(names))
    speech = [n for n in names if n in (SPEECH[0], "model")]
    if speech:                                         # (the yes covers any of the basics that are missing too)
        what = ("a free speech program (sherpa-onnx) and NVIDIA's speech model, Parakeet" if len(speech) == 2 else
                "a free speech program (sherpa-onnx)" if speech == [SPEECH[0]] else "NVIDIA's free speech model, Parakeet")
        return (f"To turn your talking into a script, your PC needs {what}. {size}, once. "
                "Your video and your voice stay on your PC. OK?")
    helpers = [n for n in names if n != "pillow"]
    if "pillow" in names:
        more = (f", with two small helpers for iPhone photos and videos ({_listed(helpers)})" if len(helpers) == 2 else
                f", with one small helper ({helpers[0]})" if helpers else "")
        return (f"Your PC needs one more free piece so I can work with your photos. It's called Pillow, and I can add it "
                f"now{more}. {size}, a minute or two. OK?")
    use = {"pillow-heif": "open iPhone photos", "imageio-ffmpeg": "play iPhone videos and look through your footage"}
    what = " and ".join(use[n] for n in helpers)
    n = "two small free add-ons" if len(helpers) == 2 else "one small free add-on"
    return f"To {what} on this PC I need {n} ({_listed(helpers)}). {size}, a minute or two. OK?"


def _listed(names):
    return " and ".join(names) if len(names) < 3 else ", ".join(names[:-1]) + " and " + names[-1]


def check(which="basics", out=say):
    if not needed():
        out("READY: nothing needs adding on this computer.")
        return 0
    if which == "talking" and not sixty_four():
        out("NOT POSSIBLE HERE: " + this_computer.NO_TALKING_PC)
        return 4
    names = missing(which)
    if not names:
        out(f"READY: everything for {which} is on this PC.")
        return 0
    out(f"MISSING for {which}: " + ", ".join(NAMES.get(n, n) for n in names) + f" ({about(megabytes(names)).lower()})")
    out("ASK (once, in the chat, with [Yes, add it] [Not now]): " + question(which, names))
    out(f"ON YES: python3 addons.py add {which}")
    return 3


# ---------------------------------------------------------------- adding, after a yes

class Couldnt(Exception):
    """Something couldn't be added: plain words for the photographer."""


def log(text):
    try:
        d = studio_home() / "logs"
        d.mkdir(parents=True, exist_ok=True)
        with open(d / "addons.log", "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + str(text)[-6000:] + "\n")
    except OSError:
        pass


def why_pip(text):
    """What pip's own lines mean, in plain words."""
    t = (text or "").lower()
    if "no module named pip" in t:
        return "this PC's Python came without the part that adds things (pip)"
    if any(x in t for x in ("no space left", "errno 28", "winerror 112", "not enough space")):
        return "this PC's disk is full"
    if any(x in t for x in ("newconnectionerror", "getaddrinfo", "connection broken", "failed to establish", "proxyerror",
                            "read timed out", "could not fetch url", "connectionreset", "max retries", "temporary failure")):
        return "I couldn't reach the internet"
    if any(x in t for x in ("winerror 4551", "winerror 225", "winerror 1260")):
        return "Windows stopped it"
    if any(x in t for x in ("winerror 5", "winerror 32", "access is denied", "permission denied", "errno 13")):
        return "Windows wouldn't let it be put in place (something may have it open)"
    if any(x in t for x in ("no matching distribution", "could not find a version", "requires a different python",
                            "resolutionimpossible", "conflicting dependencies")):
        return "it isn't made for this PC's Python yet"
    return "something went wrong"


def pip_command(name):
    cmd = [sys.executable, "-m", "pip", "install", "--isolated", "--index-url", PYPI, "--only-binary=:all:", "--no-input",
           "--disable-pip-version-check", "--no-warn-script-location"]
    if name == SPEECH[0]:
        return cmd + [f"{SPEECH[0]}=={SPEECH[1]}"]
    cmd.append(name)
    if name == "pillow-heif" and version("pillow"):
        cmd.append("pillow==" + version("pillow"))     # a Pillow that works is never changed
    return cmd


def add_pip(name):
    """Add one Python add-on. Raises Couldnt with plain words."""
    cmd = pip_command(name)
    t = pretend()
    if t is not None:                                  # a test: nothing is ever installed
        got = str((t.get("pip") or {}).get(name) or "ok")
        if got != "ok":
            raise Couldnt(why_pip(got))
        t.setdefault("have", {})[name] = SPEECH[1] if name == SPEECH[0] else "1.0"
        Path(os.environ["STUDIO_ADDONS_FOR_TESTS"]).write_text(json.dumps(t), encoding="utf-8")
        return
    kw = {"creationflags": 0x08000000} if this_computer.WINDOWS else {}        # CREATE_NO_WINDOW
    try:
        r = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", errors="replace",
                           timeout=PIP_LIMIT, **kw)
    except subprocess.TimeoutExpired:
        raise Couldnt("it was taking too long (a slow connection, most likely)")
    except OSError as e:
        raise Couldnt(why_pip(str(e)))
    log(" ".join(cmd[1:]) + f" -> {r.returncode}\n" + (r.stdout or "")[-2000:] + (r.stderr or "")[-3000:])
    if r.returncode != 0:
        raise Couldnt(why_pip((r.stdout or "") + (r.stderr or "")))


PROVE = {"pillow": "from PIL import Image; Image.new('RGB', (2, 2)).tobytes()",
         "pillow-heif": "import pillow_heif; pillow_heif.register_heif_opener()",
         "imageio-ffmpeg": "import imageio_ffmpeg, subprocess, sys\n"
                           "sys.exit(subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), '-version'], stdin=subprocess.DEVNULL,"
                           " stdout=subprocess.DEVNULL, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)).returncode)"}


def _prove_speech():
    """Does the speech program start on this PC? Raises Couldnt. (Asked again before its model, which is ten times as
    big and no use without it.)"""
    _FOUND.pop("speech", None)
    exe = speech_exe()
    if not exe:
        raise Couldnt("the speech program it goes with isn't on this PC yet")
    if pretend() is not None and not (pretend() or {}).get("prove"):
        return
    try:
        code, _out, err = this_computer.run_program([exe, "--help"], 90)
    except subprocess.TimeoutExpired:
        raise Couldnt("the speech program doesn't start on this PC")
    except OSError as e:
        log(f"the speech program doesn't start: {e!r}")
        raise Couldnt("Windows won't let the speech program run" if getattr(e, "winerror", None) in STOPPED_BY_WINDOWS
                      else "the speech program doesn't start on this PC")
    if code is not None and (code < 0 or code > 255):      # Windows stopped it as it started (a wrong word gives 1 or 255)
        log(f"the speech program ended with {code}: {err[-800:]}")
        raise Couldnt("Windows won't let the speech program run" if stopped_code(code) else
                      "the speech program doesn't start on this PC")


# what Windows' own app control, a refused file or a bad signature end a program with
STOPPED_CODES = (0xC0E90002, 0xC0000022, 0xC0000428)


def stopped_code(code):
    """Did Windows itself end the program that gave this exit code?"""
    return code is not None and (code & 0xFFFFFFFF) in STOPPED_CODES


def prove(name):
    """Does it really run? Asked in a Python of its own, so what was just added is seen. Raises Couldnt."""
    if name == SPEECH[0]:
        return _prove_speech()
    if name not in PROVE or pretend() is not None:
        return
    kw = {"creationflags": 0x08000000} if this_computer.WINDOWS else {}
    try:
        r = subprocess.run([sys.executable, "-c", PROVE[name]], stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8",
                           errors="replace", timeout=90, **kw)
    except (OSError, subprocess.SubprocessError) as e:
        raise Couldnt("it was added, but it doesn't start on this PC (" + type(e).__name__ + ")")
    if r.returncode != 0:
        log(f"{name} was added and doesn't run: {(r.stderr or '')[-1500:]}")
        low = (r.stderr or "").lower()
        if any(f"winerror {n}]" in low for n in STOPPED_BY_WINDOWS):
            raise Couldnt("it was added, but Windows won't let it run")
        raise Couldnt("it was added, but it doesn't start on this PC")


def _curl_program():
    own = Path(os.environ.get("SystemRoot") or r"C:\Windows") / "System32" / "curl.exe"
    if this_computer.WINDOWS and own.is_file():
        return str(own)
    c = shutil.which("curl")
    if not c:
        raise Couldnt("this PC has no way to download it (curl, which Windows 10 and 11 come with)")
    return c


def _fetch(url, part):
    """Carry the download on from where it stopped, into `part`. Raises Couldnt."""
    t = pretend()
    if t is not None:                                  # a test: a file of its own stands in for the internet
        have_ = part.stat().st_size if part.exists() else 0
        with open(t["archive"], "rb") as src, open(part, "ab") as dst:
            src.seek(have_)
            dst.write(src.read(t.get("cut") or -1))
        return
    cmd = [_curl_program(), "-fL", "-sS", "-C", "-", "--retry", "3", "--connect-timeout", "30", "--speed-limit", "1000",
           "--speed-time", "120", "--proto", "=https", "--proto-redir", "=https", "-o", part.name, url]
    try:
        # run inside the folder and handed only the file's own plain name: an accent in their user name never reaches it
        r = this_computer.run_curl(cmd, cwd=str(part.parent), stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8",
                                   errors="replace", timeout=MODEL_LIMIT,
                                   **({"creationflags": 0x08000000} if this_computer.WINDOWS else {}))
    except subprocess.TimeoutExpired:
        raise Couldnt("the download is taking a long time. What has come so far is kept: say \"set up talking reels\" again and it carries on")
    except OSError as e:
        raise Couldnt(why_pip(str(e)))
    if r.returncode != 0:
        log(f"curl {r.returncode}: {(r.stderr or '')[-1000:]}")
        if r.returncode == 23:
            raise Couldnt("the download couldn't be saved on this PC")
        raise Couldnt("the download stopped part way. What has come so far is kept: say \"set up talking reels\" again and it carries on")


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def add_model(out=say):
    """The speech model into <Studio home>/talking/<folder>: downloaded (or carried on), its size and sha256 checked
    BEFORE it is opened, the four files it needs taken out of it and nothing else, and given its name last. Everything
    removed here is our own download or our own half-made folder. Raises Couldnt."""
    t = pretend() or {}
    want = dict(MODEL, **(t.get("model") or {}))
    if model_dir() is not None:
        return
    home = talking_home()
    get = home / "get"
    get.mkdir(parents=True, exist_ok=True)
    free = this_computer.free_bytes(home)
    part = get / (want["folder"] + ".tar.bz2.part")
    if free is not None and free < (t.get("room") or MODEL_ROOM):
        raise Couldnt("this PC's disk is too full for it: it needs about 3 GB free for a moment, and 700 MB after")
    have_ = part.stat().st_size if part.exists() else 0
    if have_ > want["bytes"]:
        _aside(part)
        have_ = 0
    if have_ < want["bytes"]:
        out("Downloading the speech model (about 500 MB). This is the long part.")
        _fetch(want["url"], part)
    if not part.exists() or part.stat().st_size < want["bytes"]:
        raise Couldnt("the download stopped part way. What has come so far is kept: say \"set up talking reels\" again and it carries on")
    if part.stat().st_size != want["bytes"] or _sha(part) != want["sha256"]:
        _aside(part)
        raise Couldnt("what came down isn't the file it should be, so I didn't open it")
    for old in home.glob("building-*"):                # our own folder from a run that was cut off
        shutil.rmtree(old, ignore_errors=True)
    out("Getting the speech model ready. About a minute.")
    build = home / f"building-{os.getpid()}"
    build.mkdir()
    try:
        until = time.time() + UNPACK_LIMIT
        with tarfile.open(part, "r:bz2") as tar:
            for m in tar:
                name = m.name.replace("\\", "/").split("/")[-1]
                if not m.isreg() or name not in want["files"] or (build / name).exists():
                    continue                           # never a link, a folder or any other name: only these four files
                with tar.extractfile(m) as src, open(build / name, "wb") as dst:
                    for b in iter(lambda: src.read(1 << 20), b""):
                        dst.write(b)
                        if time.time() > until:
                            raise Couldnt("it took too long to get ready. Say \"set up talking reels\" again")
        if any(not (build / f).is_file() or not (build / f).stat().st_size for f in want["files"]):
            raise Couldnt("the speech model wasn't all there")
        dst = home / want["folder"]
        if dst.exists():                               # a folder that isn't whole (model_dir said no): ours, moved aside
            os.rename(dst, home / f"building-old-{os.getpid()}")
            shutil.rmtree(home / f"building-old-{os.getpid()}", ignore_errors=True)
        this_computer.rename(build, dst)
    except (OSError, EOFError, tarfile.TarError) as e:
        log(f"the speech model couldn't be opened: {e!r}")
        raise Couldnt("the speech model couldn't be put on this PC's disk")
    finally:
        shutil.rmtree(build, ignore_errors=True)
    try:
        part.unlink()                                  # our own download, opened and done with
    except OSError:
        pass


def _aside(part):
    """A download that isn't what it should be: kept once under another name (so it is never carried on from), ours."""
    try:
        this_computer.replace(part, part.with_name(part.name + ".wrong"))
    except OSError:
        pass


def add(which, out=say):
    if not needed():
        out("READY: nothing needs adding on this computer.")
        return 0
    if which == "talking" and not sixty_four():
        out("NOT POSSIBLE HERE: " + this_computer.NO_TALKING_PC)
        return 4
    studio_home().mkdir(parents=True, exist_ok=True)
    with open(studio_home() / "addons.lock", "a", encoding="utf-8") as lock:
        if this_computer.try_lock(lock) is False:
            out("They're being added right now, from another conversation. Give it a few minutes.")
            return 2
        try:
            names = missing(which)
            bad = []
            for n in names:
                shown = NAMES.get(n, n)
                try:
                    if n == "model":
                        _prove_speech()
                        add_model(out)
                    else:
                        out(f"Adding {shown}...")
                        add_pip(n)
                        look_again()
                        prove(n)
                    out(f"Added {shown}.")
                except Couldnt as e:
                    bad.append((shown, str(e)))
                    out(f"COULDN'T ADD {shown}: {e}.")
        finally:
            this_computer.unlock(lock)
    _FOUND.clear()
    if bad:
        out("NOT READY: " + _listed([b[0] for b in bad]) + (" isn't" if len(bad) == 1 else " aren't") + " on this PC yet. "
            "Nothing else changed, and it can be tried again any time.")
        return 1
    out(f"READY: everything for {which} is on this PC.")
    return 0


def main():
    this_computer.utf8_output()
    a = sys.argv[1:]
    if a and a[0] == "check" and (len(a) == 1 or a[1] in WHICH) and len(a) <= 2:
        return check(a[1] if len(a) == 2 else "basics")
    if len(a) == 2 and a[0] == "add" and a[1] in WHICH:
        return add(a[1])
    say(__doc__.split("\n\n")[1])
    return 64


if __name__ == "__main__":
    sys.exit(main())
