#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent.parent / "studio-manager" / "scripts"))
import addons
import this_computer

SOURCE = HERE / "transcriber" / "transcribe.swift"
PLIST = HERE / "transcriber" / "Info.plist"
APP_NAME = "Assistant Transcriber.app"
APP_ID = "found.horizon.assistant.transcriber"
EXECUTABLE = "transcribe"
BUILT = "built.json"
PERMISSION = "permission.json"
MIN_MACOS = 13
LANG = "en-US"
ASK_WAIT = 300.0
ALIVE_EVERY = 1.0
BUILD_LIMIT = 240.0
NO_AV = "ASSISTANT_NO_AVFOUNDATION"
NO_REAL = "TALKING_NO_REAL"
REAL_OK = "TALKING_REAL_OK"
SCRATCH_HOME = "STUDIO_HOME"
PICK = "TALKING_TRANSCRIBER"
PRETEND = "TALKING_PRETEND"

APP_CODES = {"denied": "refused", "restricted": "restricted", "not_asked": "no_answer", "unavailable": "dictation_off",
             "servers": "servers", "no_words": "no_talking", "deadline": "too_long", "language": "failed",
             "failed": "failed", "stopped": "failed", "args": "failed"}
STATES = ("pc", "old_mac", "no_tools", "old_tools", "licence", "setup_failed", "no_answer", "refused", "restricted",
          "dictation_off", "servers", "no_talking", "too_long", "failed", "waited", "pc_addons", "pc_blocked", "pc_memory")


class TalkProblem(Exception):

    def __init__(self, state, words="", detail=""):
        super().__init__(f"{state}: {detail}" if detail else state)
        self.state, self.words, self.detail = state, words, str(detail or "")[:2000]


def as_pc():
    return not this_computer.MAC or bool(os.environ.get(NO_AV))


def macos():
    try:
        return int((platform.mac_ver()[0] or "0").split(".")[0])
    except ValueError:
        return 0


def _never_real(what):
    if os.environ.get(NO_REAL):
        raise RuntimeError(f"{NO_REAL} is set: {what} is not allowed here (a test must use the pretend transcriber)")
    if os.environ.get(SCRATCH_HOME) and os.environ.get(REAL_OK) != "1":
        raise RuntimeError(f"{SCRATCH_HOME} is set and {REAL_OK} is not 1: {what} is not allowed in a scratch home "
                           f"(a test must use the pretend transcriber; only the hand step sets {REAL_OK}=1)")


def _time_left(limit, deadline):
    if deadline is None:
        return float(limit)
    left = float(deadline) - time.time()
    if left <= 0:
        raise TalkProblem("too_long", detail="the setup's time was up before the build finished")
    return min(float(limit), left)


def _tool(cmd, timeout):
    if not cmd or not os.path.isabs(str(cmd[0])):
        raise ValueError(f"a program is only ever run by its full path here, never as {(cmd or [''])[0]!r}")
    _never_real("running " + os.path.basename(str(cmd[0])))
    r = subprocess.run([str(c) for c in cmd], stdin=subprocess.DEVNULL, capture_output=True, timeout=timeout,
                       encoding="utf-8", errors="replace")
    return r.returncode, ((r.stdout or "") + (r.stderr or "")).strip()


_KINDS = {}
_ORDER = []


def register(name, cls, auto=True):
    _KINDS[name] = (cls, auto)
    if name not in _ORDER:
        _ORDER.append(name)


def pick(home=None):
    want = (os.environ.get(PICK) or "").strip().lower()
    if want:
        cls = _KINDS.get(want, (Nobody, False))[0]
        return cls(home)
    for name in _ORDER:
        cls, auto = _KINDS[name]
        if auto:
            tr = cls(home)
            if tr.available():
                return tr
    return Nobody(home)


class Transcriber:
    name = ""
    holds_turn = False

    def __init__(self, home=None):
        self.home = Path(home) if home else None

    def available(self):
        return False

    def needs_setup(self):
        return False

    def cant_start(self):
        return ""

    def setup(self, deadline, say=None):
        return None

    def run(self, wav, lang, deadline, say=None):
        raise TalkProblem("failed")

    def report(self):
        return {"how": self.name, "available": self.available()}


class Nobody(Transcriber):
    name = "none"

    def available(self):
        return True

    def why(self):
        if as_pc():
            return "pc"
        if macos() and macos() < MIN_MACOS:
            return "old_mac"
        return "pc" if not this_computer.MAC else "failed"

    def setup(self, deadline, say=None):
        raise TalkProblem(self.why())

    def run(self, wav, lang, deadline, say=None):
        raise TalkProblem(self.why())

    def report(self):
        return {"how": self.name, "available": False, "why": self.why()}


class Pretend(Transcriber):
    name = "pretend"

    def spec(self):
        p = os.environ.get(PRETEND)
        if not p:
            raise TalkProblem("failed", detail="TALKING_PRETEND names no file")
        try:
            d = json.loads(Path(p).read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            raise TalkProblem("failed", detail=f"the pretend answer can't be read: {e}")
        return d if isinstance(d, dict) else {}

    def available(self):
        return True

    def needs_setup(self):
        return bool(self.spec().get("needs_setup"))

    @staticmethod
    def _sleep(seconds, deadline):
        end = time.time() + float(seconds or 0)
        while time.time() < end:
            if deadline is not None and time.time() > deadline:
                raise TalkProblem("too_long", detail="pretend: past its deadline")
            time.sleep(0.05)

    def setup(self, deadline, say=None):
        s = self.spec()
        if s.get("needs_setup") and say:
            say("setup")
        self._sleep(s.get("setup_sleep"), deadline)
        if s.get("setup"):
            raise TalkProblem(str(s["setup"]), detail="pretend setup")

    def run(self, wav, lang, deadline, say=None):
        s = self.spec()
        if s.get("saw"):
            saw = {"wav": str(wav), "lang": lang}
            try:
                import sound
                with open(str(wav), "rb") as f:
                    lay = sound._wav_layout(f, os.fstat(f.fileno()).st_size)
                code, ch, rate, bits, align, _per, _start, data = lay
                saw.update(rate=rate, channels=ch, bits=bits, plain=code == 1, seconds=round(data / float(align * rate or 1), 3))
            except (OSError, TypeError, ValueError) as e:
                saw["error"] = str(e)
            Path(s["saw"]).write_text(json.dumps(saw), encoding="utf-8")
        if s.get("asking"):
            if say:
                say("asking")
            self._sleep(s["asking"], deadline)
        self._sleep(s.get("sleep"), deadline)
        if s.get("hang"):
            time.sleep(float(s["hang"]))
        if s.get("crash"):
            raise RuntimeError("pretend: something broke that nobody planned for")
        if s.get("error"):
            raise TalkProblem(str(s["error"]), detail="pretend run")
        return {"words": tidy(s.get("words")), "how": self.name, "ondevice": s.get("ondevice", True) is not False}


def tidy(words):
    out = []
    for x in words if isinstance(words, list) else []:
        if not isinstance(x, dict) or not str(x.get("w", "")).strip():
            continue
        try:
            a, b = float(x["start"]), float(x["end"])
            c = float(x.get("conf", 1))
        except (KeyError, TypeError, ValueError):
            continue
        if not (a == a and b == b and c == c) or abs(a) > 1e7 or abs(b) > 1e7:
            continue
        out.append({"w": str(x["w"]), "start": round(a, 3), "end": round(b, 3), "conf": round(c, 2)})
    return out


def source_mark():
    h = hashlib.sha256()
    for p in (SOURCE, PLIST):
        h.update(p.read_bytes())
        h.update(b"\0")
    return h.hexdigest()


def read_built(home):
    try:
        d = json.loads((Path(home) / BUILT).read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def needs_build(home, mark=None, chip=None):
    home = Path(home)
    b = read_built(home)
    if not (home / APP_NAME / "Contents" / "MacOS" / EXECUTABLE).is_file():
        return True
    return b.get("source") != (mark or source_mark()) or b.get("chip") != (chip or platform.machine())


def place_app(home, new_app, mark=None, chip=None, more=None):
    home = Path(home)
    app = home / APP_NAME
    if os.path.lexists(app):
        older = home / "older"
        older.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        for k in range(1, 100):
            dst = older / (stamp + ("" if k == 1 else f"-{k}"))
            if not os.path.lexists(dst):
                dst.mkdir()
                os.rename(app, dst / APP_NAME)
                break
        else:
            raise OSError("no free name to set the older app aside under")
    try:
        (home / BUILT).unlink()
    except OSError:
        pass
    os.rename(new_app, app)
    built = dict(more or {}, source=mark or source_mark(), chip=chip or platform.machine(),
                 built=time.strftime("%Y-%m-%d %H:%M:%S"))
    tmp = home / f".{BUILT}.{os.getpid()}.tmp"
    tmp.write_text(json.dumps(built, indent=1), encoding="utf-8")
    os.replace(tmp, home / BUILT)
    return app


def find_tools():
    try:
        code, out = _tool(["/usr/bin/xcode-select", "-p"], 20)
    except (OSError, subprocess.SubprocessError) as e:
        raise TalkProblem("no_tools", detail=f"Apple's tools could not be asked after: {e}")
    dev = Path((out.splitlines() or [""])[-1].strip())
    if code != 0 or not dev.is_absolute() or not dev.is_dir():
        raise TalkProblem("no_tools", detail=f"asked where Apple's tools are, the Mac said: {out[:300]}")
    compilers = [dev / "usr" / "bin" / "swiftc",
                 dev / "Toolchains" / "XcodeDefault.xctoolchain" / "usr" / "bin" / "swiftc"]
    sdks = [dev / "SDKs" / "MacOSX.sdk", dev / "Platforms" / "MacOSX.platform" / "Developer" / "SDKs" / "MacOSX.sdk"]
    comp = next((c for c in compilers if c.is_file() and os.access(c, os.X_OK)), None)
    sdk = next((s for s in sdks if (s / "System" / "Library" / "Frameworks" / "Speech.framework").is_dir()), None)
    if comp is None or sdk is None:
        raise TalkProblem("no_tools", detail=f"in {dev}: compiler {'found' if comp else 'missing'}, "
                                             f"an SDK with Speech {'found' if sdk else 'missing'}")
    version = ""
    try:
        version = str(json.loads((sdk / "SDKSettings.json").read_text(encoding="utf-8")).get("Version") or "")
    except (OSError, ValueError):
        pass
    return {"dev": str(dev), "compiler": str(comp), "sdk": str(sdk), "sdk_version": version}


def _why_not_built(out, tools):
    low = out.lower()
    if "license" in low and ("agree" in low or "accept" in low):
        return "licence"
    if "sdk is not supported by the compiler" in low or "built with a newer version" in low \
            or "compiled module was created by a" in low:
        return "old_tools"
    return "setup_failed"


def real_builder(scratch, tools, deadline=None):
    _never_real("building the transcriber app")
    app = Path(scratch) / APP_NAME
    (app / "Contents" / "MacOS").mkdir(parents=True)
    shutil.copyfile(PLIST, app / "Contents" / "Info.plist")
    exe = app / "Contents" / "MacOS" / EXECUTABLE
    chip = "arm64" if platform.machine() == "arm64" else "x86_64"
    code, out = _tool([tools["compiler"], "-O", "-swift-version", "5", "-sdk", tools["sdk"],
                       "-target", f"{chip}-apple-macos{MIN_MACOS}.0", str(SOURCE), "-o", str(exe)], _time_left(BUILD_LIMIT, deadline))
    if code != 0 or not exe.is_file():
        raise TalkProblem(_why_not_built(out, tools), detail=f"the compiler said: {out[-1500:]}")
    code, out = _tool(["/usr/bin/codesign", "--force", "--sign", "-", str(app)], _time_left(60, deadline))
    if code != 0:
        raise TalkProblem("setup_failed", detail=f"signing said: {out[-800:]}")
    code, out = _tool(["/usr/bin/codesign", "--verify", "--strict", str(app)], _time_left(60, deadline))
    if code != 0:
        raise TalkProblem("setup_failed", detail=f"the signature did not check: {out[-800:]}")
    return app


def app_command(app, args):
    return ["/usr/bin/open", "-n", "-g", "-W", str(app), "--args", *[str(a) for a in args]]


def real_starter(cmd):
    _never_real("starting the transcriber app")
    if not os.path.isabs(cmd[0]):
        raise ValueError("a program is only ever run by its full path here")
    return subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _on_a_drive(path):
    p = os.path.realpath(str(path))
    return p.startswith("/Volumes/")


def _no_speech(detail):
    low = str(detail or "").lower()
    return "no speech" in low or bool(re.search(r"\bkafassistanterrordomain 1110\b", low))


def _read(p):
    try:
        d = json.loads(Path(p).read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else None
    except (OSError, ValueError):
        return None


class MacSpeech(Transcriber):
    name = "mac-speech"

    def __init__(self, home=None, builder=None, starter=None, tools=None):
        super().__init__(home)
        self.builder = builder or real_builder
        self.starter = starter or real_starter
        self.tools = tools or find_tools

    def available(self):
        return not as_pc() and macos() >= MIN_MACOS and self.home is not None

    def app(self):
        return self.home / APP_NAME

    def needs_setup(self):
        return needs_build(self.home)

    def setup(self, deadline, say=None):
        if not self.available():
            raise TalkProblem(Nobody(self.home).why())
        if not self.needs_setup():
            return None
        if say:
            say("setup")
        return self.build(deadline)

    def build(self, deadline=None):
        home = self.home
        if _on_a_drive(home):
            raise TalkProblem("setup_failed", detail="the app is never built on a plugged-in drive")
        tools = self.tools()
        home.mkdir(parents=True, exist_ok=True)
        scratch = home / f"build-{os.getpid()}-{os.urandom(3).hex()}"
        scratch.mkdir()
        try:
            try:
                new_app = self.builder(scratch, tools, deadline)
            except subprocess.TimeoutExpired as e:
                late = deadline is not None and time.time() >= float(deadline) - 1
                raise TalkProblem("too_long" if late else "setup_failed", detail=f"the build took too long: {e}")
            except OSError as e:
                raise TalkProblem("setup_failed", detail=f"the build could not run: {e}")
            if deadline is not None and time.time() > float(deadline):
                raise TalkProblem("too_long", detail="the build ended after the setup's time was up; it was not put in place")
            return place_app(home, new_app, more={"compiler": tools.get("compiler"), "sdk_version": tools.get("sdk_version"),
                                                  "macos": platform.mac_ver()[0]})
        finally:
            shutil.rmtree(scratch, ignore_errors=True)

    def note_permission(self, state):
        try:
            tmp = self.home / f".{PERMISSION}.{os.getpid()}.tmp"
            tmp.write_text(json.dumps({"state": state, "when": time.strftime("%Y-%m-%d %H:%M:%S")}), encoding="utf-8")
            os.replace(tmp, self.home / PERMISSION)
        except OSError:
            pass

    def run(self, wav, lang, deadline, say=None):
        wav = Path(wav)
        work = wav.parent
        home = os.path.realpath(str(self.home))
        if _on_a_drive(wav) or os.path.commonpath([home, os.path.realpath(str(work))]) != home:
            raise TalkProblem("failed", detail="the app is only ever handed files inside the Assistant's own talking folder")
        app = self.app()
        if not (app / "Contents" / "MacOS" / EXECUTABLE).is_file():
            raise TalkProblem("setup_failed", detail="the app is not built")
        answer, state, alive = work / "words.json", work / "state.json", work / "alive"
        for p in (answer, state):
            try:
                p.unlink()
            except OSError:
                pass
        alive.write_text("", encoding="utf-8")
        hard = float(deadline) + ASK_WAIT
        cmd = app_command(app, [wav, lang or LANG, answer, state, alive, f"{hard:.0f}"])
        try:
            p = self.starter(cmd)
        except OSError as e:
            raise TalkProblem("failed", detail=f"the app could not be started: {e}")
        asked_at, asked_for, told = None, 0.0, False
        try:
            while p.poll() is None:
                time.sleep(min(ALIVE_EVERY, 0.25))
                now = time.time()
                try:
                    os.utime(alive, None)
                except OSError:
                    pass
                st = (_read(state) or {}).get("state")
                if st == "asking":
                    if asked_at is None:
                        asked_at = now
                        self.note_permission("asking")
                    if not told and say:
                        say("asking")
                        told = True
                    if now - asked_at > ASK_WAIT:
                        self.note_permission("no_answer")
                        raise TalkProblem("no_answer", detail="nobody answered the Mac's question in time")
                elif asked_at is not None and not asked_for:
                    asked_for = now - asked_at
                    if say:
                        say("working")
                if st != "asking" and now > float(deadline) + asked_for:
                    raise TalkProblem("too_long", detail="the words took longer than their limit")
        finally:
            if p.poll() is None:
                try:
                    alive.unlink()
                except OSError:
                    pass
                try:
                    p.wait(timeout=20)
                except subprocess.TimeoutExpired:
                    p.kill()
        got = _read(answer)
        if got is None:
            raise TalkProblem("failed", detail=f"the app gave no answer (open ended with {p.returncode})")
        if got.get("error"):
            code = str(got["error"])
            detail = str(got.get("detail") or "")
            st = APP_CODES.get(code, "failed")
            if st == "failed" and ("dictation" in detail.lower() or "siri" in detail.lower()):
                st = "dictation_off"
            elif code == "failed" and _no_speech(detail):
                st = "no_talking"
            if st in ("refused", "restricted", "no_answer"):
                self.note_permission(st)
            raise TalkProblem(st, detail=f"the app said {code}: {detail}")
        self.note_permission("allowed")
        return {"words": tidy(got.get("words")), "how": self.name, "ondevice": got.get("ondevice") is not False}

    def report(self):
        out = {"how": self.name, "available": self.available(), "macos": platform.mac_ver()[0],
               "built": not needs_build(self.home) if self.home else False,
               "app_there": bool(self.home and self.app().is_dir()),
               "permission": (_read(self.home / PERMISSION) or {}) if self.home else {}}
        try:
            t = self.tools()
            out["tools"] = {"found": True, "sdk_version": t.get("sdk_version")}
        except TalkProblem as e:
            out["tools"] = {"found": False, "why": e.state}
        except RuntimeError as e:
            out["tools"] = {"found": None, "why": str(e)}
        return out


PC_PIECE = 15.0
PC_PIECE_LEAST = 7.5
PC_AT_ONCE = 2
PC_PAD = 0.5
PC_LATE = 0.26
PC_TURN_WAIT = 900.0
PC_MEMORY = 1_200_000_000
PC_GAP = 0.6
PC_FILLER = ("um", "umm", "uh", "uhh", "uhm", "erm", "hm", "hmm")
PC_RUNS_ON = ("for", "the", "a", "an", "to", "and", "of", "with", "at", "in", "on", "my", "her", "his", "their", "our",
              "your", "i", "we", "so", "but", "or", "is", "was", "were", "that", "this", "like", "because")


def pc_pieces(length, quiet, softest):
    out, a = [], 0.0
    while length - a > PC_PIECE:
        lo, hi = a + PC_PIECE_LEAST, a + PC_PIECE
        c = [(min(y, hi) - max(x, lo), (min(y, hi) + max(x, lo)) / 2) for x, y in quiet if min(y, hi) > max(x, lo)]
        b = max(c)[1] if c else min(hi, max(lo, float(softest(lo, hi))))
        out.append((a, b))
        a = b
    out.append((a, length))
    return [(a, b) for a, b in out if b - a > 0.05 and not any(x <= a + 0.02 and y >= b - 0.02 for x, y in quiet)]


PC_SHORT = ("cause", "em", "til", "bout")


def _cut_short(tokens, k):
    word = ""
    for j in range(k, len(tokens)):
        t = str(tokens[j])
        if j > k and t.startswith((" ", "\u2581")):
            break
        word += t.strip(" \u2581")
    return word[:1] in ("'", "\u2019") and "".join(c for c in word.lower() if c.isalnum()) in PC_SHORT


def pc_words(tokens, times, probs, shift):
    out, fresh = [], True
    for k, (t, s) in enumerate(zip(tokens, times)):
        t, s = str(t), float(s) + shift
        if t.startswith("<") and t.endswith(">"):
            continue
        p = float(probs[k]) if k < len(probs) else 0.0
        spaced = t.startswith((" ", "\u2581"))
        text = t.strip(" \u2581")
        letters = any(c.isalnum() for c in text)
        if _cut_short(tokens, k):
            out.append(["\u2019" + text[1:], s, s, [p]])
        elif (spaced or fresh) and (letters or not text):
            out.append([text, s, s, [p]])
        elif out:
            out[-1][0] += text
            if letters:
                if not any(c.isalnum() for c in out[-1][0][:-len(text)]):
                    out[-1][1] = s
                out[-1][2] = s
            out[-1][3].append(p)
        else:
            continue
        fresh = False
    import math
    return [[w, a, b, math.exp(min(0.0, sum(ps) / len(ps)))] for w, a, b, ps in out if any(c.isalnum() for c in w)]


def pc_settle(words, quiet, length):
    rows = [[w, max(0.0, a - PC_LATE), max(0.0, b - PC_LATE), c] for w, a, b, c in words]
    starts = []
    for i, (_w, a, _b, _c) in enumerate(rows):
        before = max(rows[i - 1][2], starts[-1]) if i else -1.0
        ends = [q[1] for q in quiet if before < q[1] <= a + 0.12 and a - q[1] < 0.6]
        a = max(ends) if ends else a
        starts.append(min(max(a, (starts[-1] + 0.04) if starts else 0.0), max(0.0, length - 0.06)))
    out = []
    for i, (w, _a, b, c) in enumerate(rows):
        nxt = starts[i + 1] if i + 1 < len(rows) else length
        stops = [q[0] for q in quiet if b - 0.05 < q[0] < min(nxt, b + 0.8) and q[0] > starts[i]]
        end = min(min(stops) if stops else b + 0.32, nxt)
        out.append({"w": w, "start": starts[i], "end": max(end, min(starts[i] + 0.06, max(nxt, starts[i] + 0.04))), "conf": c})
    return out


def pc_sentences(words):
    for i in range(len(words) - 1):
        w, nxt = words[i]["w"], words[i + 1]["w"]
        if nxt and words[i + 1]["start"] - words[i]["end"] >= PC_GAP - 1e-6:
            plain = w.strip(" ,.!?;:").lower()
            if plain in PC_FILLER or plain in PC_RUNS_ON:
                continue
            capital = nxt[:1].isupper() and nxt.split("'")[0].split("\u2019")[0].strip(",.!?") != "I"
            if w.endswith(",") or (w[-1:].isalnum() and capital):
                words[i]["w"] = w.rstrip(",") + "."
                words[i + 1]["w"] = nxt[:1].upper() + nxt[1:]
    return words


class PcSpeech(Transcriber):
    name = "pc-speech"
    holds_turn = True

    def available(self):
        return addons.needed() and addons.sixty_four()

    def needs_setup(self):
        return not addons.speech_exe() or addons.model_dir() is None or not addons.ffmpeg_exe()

    def cant_start(self):
        if addons.stopped(addons.SPEECH[0]) or (not addons.ffmpeg_exe() and addons.stopped(addons.VIDEO)):
            return "pc_blocked"
        if self.needs_setup():
            return "pc_addons"
        free = this_computer.memory_free()
        return "pc_memory" if free is not None and free < PC_MEMORY else ""

    def setup(self, deadline, say=None):
        if self.needs_setup():
            raise TalkProblem("pc_addons", detail="missing: " + ", ".join(addons.missing("talking")))

    def report(self):
        return {"how": self.name, "available": True, "missing": addons.missing("talking")}

    @staticmethod
    def _softest(f, rate):
        from array import array

        def find(lo, hi):
            f.setpos(min(f.getnframes(), int(lo * rate)))
            a = array("h")
            a.frombytes(f.readframes(int((hi - lo) * rate)))
            step = max(1, rate // 50)
            loud = [sum(abs(v) for v in a[i:i + step]) for i in range(0, len(a) - step, step)]
            n = 10
            if len(loud) <= n:
                return hi
            k = min(range(len(loud) - n), key=lambda i: sum(loud[i:i + n]))
            return lo + (k + n / 2.0) * step / float(rate)
        return find

    def _run(self, exe, model, names, deadline, cwd):
        left = float(deadline) - time.time()
        if left <= 0:
            raise TalkProblem("too_long", detail="the words took longer than their limit")
        folder = model.name
        cmd = [exe, f"--tokens={folder}/tokens.txt", f"--encoder={folder}/encoder.int8.onnx",
               f"--decoder={folder}/decoder.int8.onnx", f"--joiner={folder}/joiner.int8.onnx", "--model-type=nemo_transducer",
               f"--num-threads={min(4, max(1, (os.cpu_count() or 2) // 2))}", *names]
        try:
            code, out, err = this_computer.run_program(cmd, left, cwd=str(cwd))
        except subprocess.TimeoutExpired:
            raise TalkProblem("too_long", detail="the words took longer than their limit")
        except OSError as e:
            blocked = getattr(e, "winerror", None) in addons.STOPPED_BY_WINDOWS
            if blocked:
                addons.note(addons.SPEECH[0], "blocked")
            raise TalkProblem("pc_blocked" if blocked else "failed", detail=f"the speech program didn't start: {e!r}")
        got = []
        for line in out.decode("utf-8", "replace").splitlines():
            if line.lstrip().startswith('{"lang'):
                try:
                    got.append(json.loads(line))
                except ValueError:
                    pass
        if code == 0 and len(got) == len(names):
            return got
        detail = f"the speech program ended with {code}, {len(got)} of {len(names)} answers: {err[-900:]}"
        low = err.lower()
        free = this_computer.memory_free()
        if addons.stopped_code(code):
            addons.note(addons.SPEECH[0], "blocked")
            raise TalkProblem("pc_blocked", detail=detail)
        if "bad_alloc" in low or "bad allocation" in low or "allocate memory" in low or (free is not None and free < PC_MEMORY / 2):
            raise TalkProblem("pc_memory", detail=detail)
        raise TalkProblem("failed", detail=detail)

    def run(self, wav, lang, deadline, say=None):
        import video
        asked = time.time()
        with video.turn(PC_TURN_WAIT) as mine:
            if not mine:
                raise TalkProblem("waited", detail="the computer's video turn didn't come")
            return self._listen(wav, float(deadline) + (time.time() - asked))

    def _listen(self, wav, deadline):
        if addons.pretend() is None:
            _never_real("the speech program")
        exe, model = addons.speech_exe(), addons.model_dir()
        if not exe or model is None:
            raise TalkProblem("pc_addons", detail="missing: " + ", ".join(addons.missing("talking")))
        import sound
        import wave
        wav = Path(wav)
        base = model.parent
        try:
            inside = wav.parent.resolve().relative_to(base.resolve()).as_posix()
        except ValueError:
            raise TalkProblem("failed", detail="the sound isn't inside the Assistant's own talking folder")
        heard = sound.quiet_stretches(wav) or {}
        quiet = [tuple(q) for q in heard.get("quiet") or []]
        words = []
        with wave.open(str(wav), "rb") as f:
            rate = f.getframerate()
            if f.getsampwidth() != 2 or f.getnchannels() != 1 or rate <= 0:
                raise TalkProblem("failed", detail="the sound isn't in the shape it should be")
            length = f.getnframes() / float(rate)
            pieces = pc_pieces(length, quiet, self._softest(f, rate))
            for at in range(0, len(pieces), PC_AT_ONCE):
                these, names = pieces[at:at + PC_AT_ONCE], []
                for k, (a, b) in enumerate(these):
                    p = wav.parent / f"p{at + k:03d}.wav"
                    f.setpos(int(a * rate))
                    still = b"\0\0" * int(PC_PAD * rate)
                    with wave.open(str(p), "wb") as o:
                        o.setnchannels(1)
                        o.setsampwidth(2)
                        o.setframerate(rate)
                        o.writeframes(still + f.readframes(int((b - a) * rate)) + still)
                    names.append(p.name if inside == "." else f"{inside}/{p.name}")
                got = self._run(exe, model, names, deadline, base)
                for (a, _b), n, g in zip(these, names, got):
                    words += pc_words(g.get("tokens") or [], g.get("timestamps") or [], g.get("ys_log_probs") or [], a - PC_PAD)
                    try:
                        (base / n).unlink()
                    except OSError:
                        pass
        return {"words": tidy(pc_sentences(pc_settle(words, quiet, length))), "how": self.name, "ondevice": True}


register("mac-speech", MacSpeech)
register("pc-speech", PcSpeech)
register("pretend", Pretend, auto=False)
register("none", Nobody)
