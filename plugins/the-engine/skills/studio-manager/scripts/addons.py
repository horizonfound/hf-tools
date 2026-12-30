#!/usr/bin/env python3
"""A PC's free add-ons: which are there, and adding them once the photographer says yes.

    python3 addons.py check [basics | talking]   changes nothing: what is missing, how big it is, and the question to ask
    python3 addons.py add basics | talking       only after their yes in the chat: adds what is missing. Safe to run again.

A Mac needs none of this.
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
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import this_computer

BASICS = (("pillow", "PIL", 8), ("pillow-heif", "pillow_heif", 7), ("imageio-ffmpeg", "imageio_ffmpeg", 39))
VIDEO = "imageio-ffmpeg"
SPEECH = ("sherpa-onnx-bin", "2.0.3", 39)
SPEECH_PARTS = "sherpa-onnx-core"
NAMES = {"pillow": "Pillow", "sherpa-onnx-bin": "sherpa-onnx", "model": "Parakeet, NVIDIA's speech model"}
MODEL = {
    "url": "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/"
           "sherpa-onnx-nemo-parakeet-unified-en-0.6b-int8-non-streaming.tar.bz2",
    "sha256": "b27b56caa981ab573c6768ba1fb54a00775b34634ac69d8950059f0b3f790eeb",
    "bytes": 501143838,
    "folder": "parakeet-unified-en",
    "files": ("encoder.int8.onnx", "encoder.int8.weights", "decoder.int8.onnx", "joiner.int8.onnx", "tokens.txt"),
}
ALL_IN_ONE = 100_000_000
PYPI = "https://pypi.org/simple"
PIP_LIMIT = 600
MODEL_LIMIT = 2400
UNPACK_LIMIT = 900
MODEL_ROOM = 3_000_000_000
FETCH_TRIES = 3
AGAIN = 5.0
AGAIN_BAD = 60.0
HELD = 600.0
WHICH = ("basics", "talking")
STOPPED_BY_WINDOWS = (4551, 225, 1260, 5)


def say(msg=""):
    try:
        print(msg, flush=True)
    except (OSError, ValueError):
        pass


def pretend():
    p = os.environ.get("STUDIO_ADDONS_FOR_TESTS")
    if not p:
        return None
    try:
        d = json.loads(Path(p).read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def needed():
    t = pretend()
    return bool(t.get("windows")) if t is not None else this_computer.WINDOWS


def sixty_four():
    t = pretend()
    return (int(t.get("bits") or 64) == 64) if t is not None else sys.maxsize > 2 ** 32


def talking_possible():
    return not needed() or sixty_four()


def studio_home():
    return Path(os.environ.get("STUDIO_HOME") or (Path.home() / ".studio"))


def talking_home():
    return studio_home() / "talking"


def look_again():
    importlib.invalidate_caches()
    if not this_computer.WINDOWS:
        return
    try:
        import site
        user = site.getusersitepackages()
        if site.ENABLE_USER_SITE is not False and user not in sys.path and os.path.isdir(user):
            site.addsitedir(user)
    except Exception:
        pass


def version(name):
    t = pretend()
    if t is not None:
        return str((t.get("have") or {}).get(name) or "")
    try:
        return importlib.metadata.version(name) or ""
    except Exception:
        return ""


def _own_file(name, wanted):
    try:
        files = importlib.metadata.files(name) or []
    except Exception:
        return ""
    for f in files:
        if wanted(f):
            p = os.path.abspath(str(f.locate()))
            try:
                if os.path.isfile(p) and (not f.size or os.path.getsize(p) == f.size):
                    return p
            except OSError:
                pass
    return ""


def _video_file():
    return _own_file(VIDEO, lambda f: f.parent.name == "binaries" and f.name.lower().startswith("ffmpeg"))


def have(name):
    t = pretend()
    if t is not None:
        return bool(version(name)) and (t.get("wont") or {}).get(name) != "gone"
    if name == VIDEO:
        return bool(_video_file())
    if name == SPEECH[0]:
        return version(name) == SPEECH[1] and bool(_find_speech())
    if version(name):
        return True
    try:
        return name == "pillow" and importlib.util.find_spec("PIL") is not None
    except (ImportError, ValueError):
        return False


class Couldnt(Exception):

    def __init__(self, words, kind=""):
        super().__init__(words)
        self.kind = kind


BLOCKED = "Windows won't let it run"
BROKEN = "it doesn't start on this PC"
TAKEN = "something on this PC took it away again (a virus checker, most likely)"


def blocked_path():
    return studio_home() / "addons-blocked.json"


def _notes():
    try:
        d = json.loads(blocked_path().read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_notes(d):
    p = blocked_path()
    part = p.with_name(f"{p.name}.{os.getpid()}-{threading.get_ident()}")
    try:
        part.write_text(json.dumps(d), encoding="utf-8")
        this_computer.replace(part, p)
    except OSError:
        try:
            part.unlink()
        except OSError:
            pass


def note(name, why):
    v = version(name) if needed() else ""
    if v:
        _write_notes(dict(_notes(), **{name: {"version": v, "why": why, "at": time.time()}}))


def unnote(name):
    d = _notes() if needed() else {}
    if name in d:
        _write_notes({k: v for k, v in d.items() if k != name})


def noted(name):
    n = _notes().get(name) if needed() else None
    return n if isinstance(n, dict) and n.get("version") and n["version"] == version(name) else None


def stopped(name, again=True):
    n = noted(name)
    if not n or n.get("why") != "blocked":
        return False
    if not again or time.time() - float(n.get("at") or 0) < HELD:
        return True
    try:
        prove(name)
        return False
    except Couldnt as e:
        return e.kind == "blocked"


_FOUND = {}
_LOOKING = threading.Lock()


def _kept(what, find):
    if pretend() is not None:
        return find()
    with _LOOKING:
        path, again = _FOUND.get(what, ("", 0.0))
        if path and os.path.isfile(path):
            return path
        if time.time() < again:
            return ""
        look_again()
        wait = AGAIN
        try:
            path = find() or ""
        except Couldnt:
            path, wait = "", AGAIN_BAD
        except Exception:
            path = ""
        _FOUND[what] = (path, time.time() + wait)
        return path


def _find_ffmpeg():
    t = pretend()
    if t is not None:
        p = str(t.get("ffmpeg") or "")
        return p if p and os.path.isfile(p) else ""
    p, bad = _video_file(), None
    if p:
        try:
            n = noted(VIDEO) or {}
            if n.get("why") == "blocked" and time.time() - float(n.get("at") or 0) < HELD:
                raise Couldnt(BLOCKED, "blocked")
            _starts(VIDEO, [p, "-hide_banner", "-version"], 30, lambda code: code == 0)
            return p
        except Couldnt as e:
            bad = e
    other = shutil.which("ffmpeg")
    if other is None and bad is not None:
        raise bad
    return other or ""


def ffmpeg_exe():
    if os.environ.get("ASSISTANT_NO_FFMPEG"):
        return ""
    return _kept("ffmpeg", _find_ffmpeg)


def _find_speech():
    t = pretend()
    if t is not None:
        p = str(t.get("speech") or "")
        return p if p and os.path.isfile(p) else ""
    p = _own_file(SPEECH[0], lambda f: f.name.lower() in ("sherpa-onnx-offline.exe", "sherpa-onnx-offline"))
    if p and this_computer.WINDOWS and not _own_file(SPEECH_PARTS, lambda f: f.name.lower() == "onnxruntime.dll"
                                                     and os.path.dirname(os.path.abspath(str(f.locate()))) == os.path.dirname(p)):
        return ""
    return p


def speech_exe():
    return _kept("speech", _find_speech)


def model_dir():
    d = talking_home() / MODEL["folder"]
    try:
        older = (d / MODEL["files"][0]).stat().st_size > ALL_IN_ONE
        return d if all((d / f).stat().st_size > 0 for f in MODEL["files"] if not (older and f.endswith(".weights"))) else None
    except OSError:
        return None


def wanted(which):
    return [n for n, _m, _mb in BASICS] if which == "basics" else [VIDEO, SPEECH[0], "model"]


def missing(which="basics"):
    if not needed():
        return []
    look_again()

    def here(n):
        if n == "model":
            return model_dir() is not None
        if n == SPEECH[0]:
            return version(n) == SPEECH[1] and bool(_find_speech())
        return have(n) or (which == "talking" and n == VIDEO and bool(ffmpeg_exe()))
    return [n for n in wanted(which) if not here(n)]


def standing(which, trying=False):
    gone, todo, wont = missing(which), [], {}
    for n in wanted(which):
        if n in gone:
            if noted(n) and not trying:
                wont[n] = TAKEN
            else:
                todo.append(n)
        elif n != "model" and have(n) and not (which == "talking" and n == VIDEO and ffmpeg_exe()):
            before = noted(n)
            try:
                prove(n)
            except Couldnt as e:
                if e.kind == "blocked" or (before and not trying):
                    wont[n] = str(e)
                else:
                    todo.append(n)
    return todo, wont


def megabytes(names):
    sizes = {n: mb for n, _m, mb in BASICS}
    sizes.update({SPEECH[0]: SPEECH[2], "model": round(MODEL["bytes"] / 1e6)})
    return sum(sizes.get(n, 0) for n in names)


def about(mb):
    return f"About {mb} MB" if mb < 100 else f"About {(mb + 60) // 100 * 100} MB"


def question(which, names):
    size = about(megabytes(names))
    if which == "talking":
        what = [w for n, w in ((SPEECH[0], "a free speech program (sherpa-onnx)"), ("model", "NVIDIA's free speech model (Parakeet)"),
                               (VIDEO, "a small free helper that reads videos (imageio-ffmpeg)")) if n in names]
        return (f"To turn your talking into a script, your PC needs {_listed(what)}. {size}, once. "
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
    names, wont = standing(which)
    for n, why in wont.items():
        out(f"WON'T RUN: {NAMES.get(n, n)} was added to this PC, but {why}.")
    if wont and (which == "talking" or not names):
        out(f"(Only when they say they have changed something on this PC since: python3 addons.py add {which})")
        return 5
    if not names:
        out(f"READY: everything for {which} is on this PC.")
        return 0
    out(f"MISSING for {which}: " + ", ".join(NAMES.get(n, n) for n in names) + f" ({about(megabytes(names)).lower()})")
    out("ASK (once, in the chat, with [Yes, add it] [Not now]): " + question(which, names))
    out(f"ON YES: python3 addons.py add {which}")
    return 3


def log(text):
    try:
        d = studio_home() / "logs"
        d.mkdir(parents=True, exist_ok=True)
        with open(d / "addons.log", "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + str(text)[-6000:] + "\n")
    except OSError:
        pass


def why_pip(text):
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


def pip_command(name, again=False):
    cmd = [sys.executable, "-m", "pip", "install", "--isolated", "--index-url", PYPI, "--only-binary=:all:", "--no-input",
           "--disable-pip-version-check", "--no-warn-script-location"]
    if again:
        cmd += ["--force-reinstall", "--no-deps"]
    if name == SPEECH[0]:
        return cmd + [f"{n}=={SPEECH[1]}" for n in ([name, SPEECH_PARTS] if again else [name])]
    cmd.append(name)
    if name == "pillow-heif" and version("pillow") and not again:
        cmd.append("pillow==" + version("pillow"))
    return cmd


def add_pip(name, again=False):
    cmd = pip_command(name, again)
    t = pretend()
    if t is not None:
        got = str((t.get("pip") or {}).get(name) or "ok")
        if got != "ok":
            raise Couldnt(why_pip(got))
        t.setdefault("have", {})[name] = SPEECH[1] if name == SPEECH[0] else "1.0"
        t.setdefault("ran", []).append(cmd[4:])
        if t.get("mends"):
            (t.get("wont") or {}).pop(name, None)
        Path(os.environ["STUDIO_ADDONS_FOR_TESTS"]).write_text(json.dumps(t), encoding="utf-8")
        return
    kw = {"creationflags": 0x08000000} if this_computer.WINDOWS else {}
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
         "pillow-heif": "import pillow_heif; pillow_heif.register_heif_opener(); pillow_heif.libheif_version()"}


def _starts(name, cmd, seconds, good):
    try:
        code, _out, err = this_computer.run_program(cmd, seconds)
        stop = stopped_code(code)
    except subprocess.TimeoutExpired:
        raise Couldnt(BROKEN, "broken")
    except OSError as e:
        code, err, stop = None, repr(e), getattr(e, "winerror", None) in STOPPED_BY_WINDOWS
    if code is not None and good(code):
        unnote(name)
        return
    log(f"{name} doesn't start: {code} {err[-800:]}")
    if stop:
        note(name, "blocked")
        raise Couldnt(BLOCKED, "blocked")
    raise Couldnt(BROKEN, "broken")


STOPPED_CODES = (0xC0E90002, 0xC0000022, 0xC0000428)


def stopped_code(code):
    return code is not None and (code & 0xFFFFFFFF) in STOPPED_CODES


def prove(name):
    t = pretend()
    if t is not None:
        why = (t.get("wont") or {}).get(name)
        if why == "blocked":
            note(name, "blocked")
            raise Couldnt(BLOCKED, "blocked")
        if why:
            raise Couldnt(TAKEN if why == "gone" else BROKEN, "broken")
        return unnote(name)
    if name == VIDEO:
        p = _video_file()
        if not p:
            raise Couldnt(TAKEN, "broken")
        return _starts(name, [p, "-hide_banner", "-version"], 60, lambda code: code == 0)
    if name == SPEECH[0]:
        p = _find_speech()
        if not p:
            raise Couldnt(TAKEN, "broken")
        return _starts(name, [p, "--help"], 90, lambda code: 0 <= code <= 255)
    if name not in PROVE:
        return None
    kw = {"creationflags": 0x08000000} if this_computer.WINDOWS else {}
    try:
        r = subprocess.run([sys.executable, "-c", PROVE[name]], stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8",
                           errors="replace", timeout=90, **kw)
    except (OSError, subprocess.SubprocessError) as e:
        log(f"{name} couldn't be tried: {e!r}")
        raise Couldnt(BROKEN, "broken")
    if r.returncode == 0:
        return unnote(name)
    log(f"{name} doesn't run: {(r.stderr or '')[-1500:]}")
    if stopped_words(r.stderr):
        note(name, "blocked")
        raise Couldnt(BLOCKED, "blocked")
    raise Couldnt(BROKEN, "broken")


def stopped_words(text):
    low = (text or "").lower()
    return any(f"winerror {n}]" in low for n in STOPPED_BY_WINDOWS) or (
        "dll load failed" in low and any(x in low for x in ("application control", "policy", "virus", "access is denied", "blocked")))


def _curl_program():
    own = Path(os.environ.get("SystemRoot") or r"C:\Windows") / "System32" / "curl.exe"
    if this_computer.WINDOWS and own.is_file():
        return str(own)
    c = shutil.which("curl")
    if not c:
        raise Couldnt("this PC has no way to download it (curl, which Windows 10 and 11 come with)")
    return c


CARRIES_ON = "the download stopped part way. What has come so far is kept: say \"set up talking reels\" again and it carries on"


def why_curl(code, err, grew):
    if code == 22:
        if any(f"error: {n}" in (err or "") for n in ("429", "500", "502", "503", "504")):
            return "the place it comes from isn't answering properly just now"
        return "the file isn't where it should be any more, or this PC's internet won't let it through"
    if code == 23:
        return "the download couldn't be saved on this PC"
    if grew:
        return CARRIES_ON
    return "I couldn't reach the internet" if code in (5, 6, 7, 28, 35, 52, 55, 56, 60) else "the download didn't start"


def _size(p):
    try:
        return p.stat().st_size
    except OSError:
        return 0


def _curl(url, part, more, until):
    at = _size(part)
    cmd = [_curl_program(), "-fL", "-sS", *more, "--connect-timeout", "30", "--speed-limit", "1000", "--speed-time", "120",
           "--proto", "=https", "--proto-redir", "=https", *(["-C", str(at)] if at else []), "-o", "-", url]
    p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         **({"creationflags": 0x08000000} if this_computer.WINDOWS else {}))
    try:
        with open(part, "ab") as dst:
            for b in iter(lambda: p.stdout.read1(1 << 18), b""):
                try:
                    dst.write(b)
                except OSError as e:
                    log(f"the download couldn't be saved: {e!r}")
                    raise Couldnt("this PC's disk is full" if e.errno == 28 else why_curl(23, "", False))
                if time.time() > until:
                    p.kill()
                    return 28, "it took too long"
        err = p.stderr.read().decode("utf-8", "replace")
        return p.wait(), err
    finally:
        if p.poll() is None:
            p.kill()
            p.wait()
        p.stdout.close()
        p.stderr.close()


def _fetch(url, part):
    start = _size(part)
    t = pretend()
    if t is not None:
        with open(t["archive"], "rb") as src, open(part, "ab") as dst:
            src.seek(start)
            dst.write(src.read(t.get("cut") or (0 if t.get("curl") else -1)))
        if t.get("curl"):
            raise Couldnt(why_curl(int(t["curl"]), str(t.get("err") or ""), _size(part) > start))
        return
    until, more, code, err = time.time() + MODEL_LIMIT, [], None, ""
    for n in range(FETCH_TRIES + 1):
        try:
            code, err = _curl(url, part, more, until)
        except OSError as e:
            raise Couldnt(why_pip(str(e)))
        if code == 0:
            return
        log(f"curl {code}: {err[-1000:]}")
        if not more and this_computer.cant_ask_revoked(code, err):
            more = ["--ssl-revoke-best-effort"]
            continue
        if more and code == 2:
            code, more = 35, []
            break
        if code == 22 or time.time() > until or n >= FETCH_TRIES - 1:
            break
        time.sleep(1 + n)
    raise Couldnt(why_curl(code, err, _size(part) > start))


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def add_model(out=say):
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
    for old in get.glob("*.wrong"):
        old.unlink()
    if have_ > want["bytes"]:
        _drop(part)
        have_ = 0
    if have_ < want["bytes"]:
        out("Downloading the speech model (about 500 MB). This is the long part.")
        _fetch(want["url"], part)
    if not part.exists() or part.stat().st_size < want["bytes"]:
        raise Couldnt(CARRIES_ON)
    if part.stat().st_size != want["bytes"] or _sha(part) != want["sha256"]:
        _drop(part)
        raise Couldnt("what came down isn't the file it should be, so I didn't open it")
    for old in home.glob("building-*"):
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
                    continue
                with tar.extractfile(m) as src, open(build / name, "wb") as dst:
                    for b in iter(lambda: src.read(1 << 20), b""):
                        dst.write(b)
                        if time.time() > until:
                            raise Couldnt("it took too long to get ready. Say \"set up talking reels\" again")
        if any(not (build / f).is_file() or not (build / f).stat().st_size for f in want["files"]):
            raise Couldnt("the speech model wasn't all there")
        dst = home / want["folder"]
        if dst.exists():
            os.rename(dst, home / f"building-old-{os.getpid()}")
            shutil.rmtree(home / f"building-old-{os.getpid()}", ignore_errors=True)
        this_computer.rename(build, dst)
    except (OSError, EOFError, tarfile.TarError) as e:
        log(f"the speech model couldn't be opened: {e!r}")
        raise Couldnt("the speech model couldn't be put on this PC's disk")
    finally:
        shutil.rmtree(build, ignore_errors=True)
    try:
        part.unlink()
    except OSError:
        pass


def _drop(part):
    try:
        part.unlink()
    except OSError:
        this_computer.replace(part, part.with_name(part.name + ".wrong"))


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
            todo, wont = standing(which, trying=True)
            bad, done = [], []
            for n, why in wont.items():
                bad.append((n, True))
                out(f"COULDN'T ADD {NAMES.get(n, n)}: {why}.")
            for n in todo:
                shown = NAMES.get(n, n)
                try:
                    if n == "model":
                        if any(b in wanted("talking") for b, _k in bad):
                            raise Couldnt("what it works with has to run on this PC first")
                        add_model(out)
                    else:
                        out(f"Adding {shown}...")
                        add_pip(n, again=bool(version(n)))
                        _prove_added(n)
                    done.append(n)
                    out(f"Added {shown}.")
                except Couldnt as e:
                    bad.append((n, bool(e.kind)))
                    out(f"COULDN'T ADD {shown}: {e}.")
                except OSError as e:
                    log(f"adding {n}: {e!r}")
                    bad.append((n, False))
                    out(f"COULDN'T ADD {shown}: " + ("this PC's disk is full." if e.errno == 28 or getattr(e, "winerror", None) == 112 else
                        "something on this PC has one of its files open (a virus checker, most likely). It can be tried again in a minute."))
        finally:
            this_computer.unlock(lock)
    _FOUND.clear()
    if bad:
        away, stuck = [NAMES.get(n, n) for n, k in bad if not k], [NAMES.get(n, n) for n, k in bad if k]
        out("NOT READY: " + " ".join(
            ([_listed(away) + (" isn't" if len(away) == 1 else " aren't") + " on this PC yet, and can be tried again any time."] if away else [])
            + ([_listed(stuck) + (" doesn't" if len(stuck) == 1 else " don't") + " run on this PC."] if stuck else [])
            + (["The rest was added."] if done else [])))
        return 1
    out(f"READY: everything for {which} is on this PC.")
    return 0


def _prove_added(n):
    _FOUND.clear()
    look_again()
    try:
        if not have(n):
            raise Couldnt(TAKEN, "broken")
        prove(n)
    except Couldnt as e:
        note(n, e.kind or "broken")
        raise Couldnt(f"it was added, but {e}", e.kind or "broken")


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
