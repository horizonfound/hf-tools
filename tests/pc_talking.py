#!/usr/bin/env python3
"""Talking reels on a PC whose add-ons aren't there (and on a Mac pretending to be one): Edit my video says what is
needed and what to say in the chat, at once, and makes nothing; setup only ever says what is missing; and how the PC's
own transcriber cuts a talk up and reads what the speech program answers, with a pretend program.

    python3 tests/pc_talking.py

Everywhere this is a pretend PC (STUDIO_ADDONS_FOR_TESTS), so nothing is ever installed or downloaded; on a Mac also
ASSISTANT_NO_AVFOUNDATION=1 (video.py's switch). No clip is made on either computer: the one video is the tiny tests/fixtures/loud-tone-3s.mp4, copied into a pretend
shoot's Talking folder and only ever read by its header. STUDIO_HOME is a scratch folder; the real app is never
built or started (TALKING_NO_REAL=1). Starts no server.

Every line says PASS (or SKIP). Python 3.9, standard library only, a Mac or a PC.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "plugins" / "the-engine" / "skills"
SCRIPTS = SKILLS / "studio-manager" / "scripts"
REEL = SKILLS / "assistant-make-a-reel" / "scripts"
CLIP = ROOT / "tests" / "fixtures" / "loud-tone-3s.mp4"
SHOOT = "2026-09-23 Hannah & Zoë's beach"
fails = 0

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except (AttributeError, ValueError):
    pass

TMP = Path(tempfile.mkdtemp(prefix="pc-talking-")).resolve()
STUDIO = TMP / "studio"
HOME = TMP / "The Assistant"
KIT = HOME / "Your Content" / SHOOT
os.environ["STUDIO_HOME"] = str(STUDIO)
os.environ["PYTHONIOENCODING"] = "utf-8"
os.environ["ASSISTANT_NO_AVFOUNDATION"] = "1"
os.environ["TALKING_NO_REAL"] = "1"
PC = TMP / "pretend-pc.json"
PC.write_text(json.dumps({"windows": True, "have": {"pillow": "13.0.0"}}), encoding="utf-8")
os.environ["STUDIO_ADDONS_FOR_TESTS"] = str(PC)
for k in ("TALKING_TRANSCRIBER", "TALKING_PRETEND"):
    os.environ.pop(k, None)

REAL = Path.home() / (".stu" + "dio")


def real_listing():
    try:
        return sorted((p.name, p.stat().st_mtime_ns, p.stat().st_size) for p in REAL.iterdir())
    except OSError:
        return None


REAL_BEFORE = real_listing()


def check(name, cond, got=None):
    global fails
    print(("PASS  " if cond else "FAIL  ") + name + ("" if cond or got is None else f"\n        got: {got!r}"), flush=True)
    fails += 0 if cond else 1


def tree(root):
    return sorted(str(p.relative_to(root)).replace("\\", "/") for p in root.rglob("*"))


try:
    STUDIO.mkdir(parents=True)
    (STUDIO / "studio.json").write_text(json.dumps({"posts": {"home": str(HOME)}}), encoding="utf-8")
    (KIT / ".kit").mkdir(parents=True)
    (KIT / "Photos").mkdir()
    (KIT / "Talking").mkdir()
    (KIT / ".kit" / "kit.json").write_text(json.dumps({"name": "Hannah & Zoë's beach"}), encoding="utf-8")
    (KIT / ".kit" / "sheet.json").write_text(json.dumps({"photos": [{"n": 1, "file": "IMG_0001.jpg"}]}), encoding="utf-8")
    shutil.copyfile(CLIP, KIT / "Talking" / "talk.mp4")

    sys.path.insert(0, str(SCRIPTS))
    sys.path.insert(0, str(REEL))
    import this_computer      # noqa: E402
    import talking_rec as TR  # noqa: E402
    import transcribe as T    # noqa: E402
    import sound              # noqa: E402

    check("this computer answers as a PC", T.as_pc())
    tr = T.pick(TR.TALK_HOME)
    check("picked by itself, the transcriber is the PC's own, and what stops it is the add-ons", tr.name == "pc-speech" and tr.cant_start() == "pc_addons"
          and tr.needs_setup(), (tr.name, tr.cant_start()))
    try:
        tr.setup(time.time() + 5, None)
        check("its setup adds nothing: it only says the add-ons are missing", False)
    except T.TalkProblem as e:
        check("its setup adds nothing: it only says the add-ons are missing", e.state == "pc_addons" and not TR.TALK_HOME.exists(), e.state)
    check("the Mac's own Speech Recognition says it is not available here", T.MacSpeech(TR.TALK_HOME).available() is False)
    os.environ["TALKING_TRANSCRIBER"] = "mac-speech"
    try:
        T.pick(TR.TALK_HOME).setup(time.time() + 5, None)
        check("even asked for by name, the Mac's own stops with the PC state and builds nothing", False)
    except T.TalkProblem as e:
        check("even asked for by name, the Mac's own stops with the PC state and builds nothing", e.state == "pc" and not TR.TALK_HOME.exists())
    os.environ.pop("TALKING_TRANSCRIBER")

    before_kit, before_studio = tree(KIT), tree(STUDIO)
    t0 = time.time()
    code, ans = TR.start(KIT, "talk.mp4")
    took = time.time() - t0
    check("Edit my video says at once what is needed and what to say in the chat",
          ans == {"ok": False, "why": "pc_addons", "words": this_computer.TALKING_SETUP_PC} and took < 2, (code, ans, took))
    check("...in plain words: free, how big, once, and the very words to say",
          all(x in this_computer.TALKING_SETUP_PC for x in ("free", "about 600 MB", "just once", "Tell the Assistant: set up talking reels.")))
    time.sleep(0.5)
    check("...and makes nothing: no record, no job, no small copy, no scratch", tree(KIT) == before_kit and tree(STUDIO) == before_studio
          and not TR.job_running(KIT), (tree(KIT), tree(STUDIO)))
    code, ans = TR.start(KIT, "not-there.mp4")
    check("that comes before anything else is looked at", ans.get("why") == "pc_addons")
    PC.write_text(json.dumps({"windows": True, "bits": 32}), encoding="utf-8")
    code, ans = TR.start(KIT, "talk.mp4")
    check("a 32-bit PC: said plainly, with what does work there", ans == {"ok": False, "why": "pc", "words": this_computer.NO_TALKING_PC}
          and "Your photo reel, carousel and stories all work here." in this_computer.NO_TALKING_PC, ans)
    PC.write_text(json.dumps({"windows": True, "have": {"pillow": "13.0.0"}}), encoding="utf-8")

    st = TR.state_for_page(KIT)
    check("the page's state still opens: the video is listed, nothing is working, no script",
          st.get("ok") and [v["name"] for v in st["videos"]] == ["talk.mp4"] and st["working"] is False and st["rec"]["words"] == [], st)
    check("no make without a script", TR.can_make(KIT)[0] is False)

    env = dict(os.environ)
    r = subprocess.run([sys.executable, str(SCRIPTS / "talking_rec.py"), "setup", "--check"], capture_output=True, text=True, encoding="utf-8", env=env)
    check("setup --check says what is missing and the question to ask, adds nothing, and no Python error",
          r.returncode == 3 and "MISSING for talking" in r.stdout and "ASK (once, in the chat" in r.stdout and "Traceback" not in r.stdout + r.stderr, r.stdout + r.stderr)
    r = subprocess.run([sys.executable, str(SCRIPTS / "talking_rec.py"), "setup"], capture_output=True, text=True, encoding="utf-8", env=env)
    check("setup itself says the same and adds nothing", r.returncode == 3 and "MISSING for talking" in r.stdout and not TR.TALK_HOME.exists()
          and not (STUDIO / "addons.lock").exists(), r.stdout + r.stderr)
    r = subprocess.run([sys.executable, str(SCRIPTS / "talking_rec.py"), "status", SHOOT], capture_output=True, text=True, encoding="utf-8", env=env)
    check("the chat's status command still works here", r.returncode == 0 and "talk.mp4" in r.stdout, r.stdout + r.stderr)

    # Open CapCut (v27) on a PC: the talking page's route goes through posting_queue.open_capcut, whose PC words
    # name this PC and the Start menu; they pass through whole. Her "this Mac" line is a Mac's only.
    import talking_page as tp
    import posting_queue
    TR.note_made(KIT, "Hannah talking reel")
    real_open, real_mac, real_win = posting_queue.open_capcut, this_computer.MAC, this_computer.WINDOWS
    answers = {}
    try:
        this_computer.MAC, this_computer.WINDOWS = False, True
        for name, line in (("cant", "I couldn't open CapCut on this PC. Open it from the Start menu, then click “Hannah talking reel” in its project list (near the top, newest first). CapCut is free from capcut.com."),
                           ("missing", "CapCut doesn't seem to be installed on this PC. It's free from capcut.com."),
                           ("slow", "CapCut is taking a while to start on this PC. Give it a moment, then click “Hannah talking reel” in its project list (near the top, newest first).")):
            posting_queue.open_capcut = (lambda l: lambda rec, ok_words=None, button="Open in CapCut": (False, l))(line)
            answers[name] = (line, tp.open_capcut_for_page({"kit": SHOOT}))
        posting_queue.open_capcut = lambda rec, ok_words=None, button="Open in CapCut": (True, ok_words)
        answers["ok"] = tp.open_capcut_for_page({"kit": SHOOT})
    finally:
        posting_queue.open_capcut, this_computer.MAC, this_computer.WINDOWS = real_open, real_mac, real_win
    check("Open CapCut on a PC: posting_queue's own words pass through whole (this PC, the Start menu), never her Mac line, never Finder or Applications",
          all(ans == (200, {"ok": False, "words": line}) for line, ans in answers.values() if isinstance(ans, tuple) and line)
          and all(not any(x in line for x in ("Mac", "Finder", "Applications")) for line, _a in (v for k, v in answers.items() if k != "ok")), answers)
    check("...a PC with no CapCut keeps posting_queue's PC line (her \"this Mac\" line is said on a Mac only)",
          answers["missing"][1][1]["words"] == "CapCut doesn't seem to be installed on this PC. It's free from capcut.com.", answers["missing"])
    check("...and when it opened, her line is the one said", answers["ok"] == (200, {"ok": True, "words": tp.WORDS["capcut_opening_say"]}), answers["ok"])
    check("the kit's record now notes the make, under the reel being worked on", TR.last_made(KIT) == "Hannah talking reel")

    # + Add more photos (v27) on a PC: the button's title and her two Finder lines read File Explorer (reel_page.pc_words,
    # as every Finder line of this page does); her "plugged in" line names no app. On a Mac the PC is pretended here
    # (WINDOWS and the files app's name); a real PC runs it as it is.
    real_win, real_app = this_computer.WINDOWS, this_computer.FILES_APP
    try:
        this_computer.WINDOWS, this_computer.FILES_APP = True, "File Explorer"
        pw = tp.page_words()
    finally:
        this_computer.WINDOWS, this_computer.FILES_APP = real_win, real_app
    pc_lines = {k: pw[k] for k in ("add_photos_title", "add_photos_opening", "add_photos_open")}
    check("+ Add more photos on a PC: the title and her two Finder lines read File Explorer, never Finder (her words otherwise)",
          all("File Explorer" in v and "Finder" not in v and v == tp.WORDS[k].replace("Finder", "File Explorer") for k, v in pc_lines.items())
          and pw["add_photos_cant"] == tp.WORDS["add_photos_cant"] == "Could not open the folder. Is the photo drive plugged in?"
          and pw["add_photos"] == "+ Add more photos", pc_lines)

    got = sound.speech_wav(str(KIT / "Talking" / "talk.mp4"), TMP / "speech.wav")
    check("without the add-on the talking's sound file is not made, and the page's line is the same one",
          got == (None, sound.NEEDS_ADDON) and not (TMP / "speech.wav").exists() and TR.line_for(TR.sound_code(got[1])) == this_computer.TALKING_SETUP_PC, got)
    check("each thing a small copy can say on a PC has its line: no add-on, and Windows not letting it run",
          TR.copy_code({"state": "pc", "words": this_computer.NO_PREVIEW}) == "pc_addons" and TR.copy_code({"state": "hevc_pc", "words": this_computer.HEVC_HELP}) == "pc_addons"
          and TR.copy_code({"state": "pc", "words": this_computer.VIDEO_STOPPED_PC}) == "pc_blocked" and TR.copy_code({"state": "failed", "detail": "it took too long"}) == "too_long"
          and TR.sound_code(sound.ADDON_STOPPED) == "pc_blocked" and TR.sound_code(sound._NO_SOUND) == "no_talking")

    # ---- the PC's own transcriber, with a pretend speech program
    check("a short talk is one piece", T.pc_pieces(9.0, [], None) == [(0.0, 9.0)])
    got = T.pc_pieces(40.0, [(9.0, 9.4), (11.0, 12.0), (24.0, 24.2)], lambda a, b: a + 1)
    check("a longer one is cut in the middle of its longest pause, and at its softest moment where there is no pause",
          got == [(0.0, 11.5), (11.5, 24.1), (24.1, 32.6), (32.6, 40.0)] or all(b - a <= T.PC_PIECE for a, b in got) and got[0] == (0.0, 11.5) and abs(got[1][1] - 24.1) < 0.01, got)
    got = T.pc_pieces(60.0, [(10.0, 50.0)], lambda a, b: a)
    check("a piece that is all pause is left out", all(not (a >= 10.0 and b <= 50.0) for a, b in got) and got[0][0] == 0.0 and got[-1][1] == 60.0, got)
    ws = T.pc_words([" O", "kay", ",", " so", " ", "20", "25", " I", "'", "m", "<unk>", "."], [0.5, 0.6, 0.7, 1.0, 1.2, 1.3, 1.4, 2.0, 2.0, 2.1, 2.1, 2.2], [0.0] * 12, 10.0)
    check("the program's pieces of words become words, marks with the word before them", [w[0] for w in ws] == ["Okay,", "so", "2025", "I'm."]
          and [round(w[1], 2) for w in ws] == [10.5, 11.0, 11.3, 12.0], ws)
    st = T.pc_settle([["one", 1.2, 1.2, 1.0], ["two", 1.5, 1.6, 1.0], ["three", 3.3, 3.4, 1.0]], [(0.0, 0.9), (1.6, 3.0)], 4.0)
    check("a word after a pause starts where the pause ends, one before it ends where it begins, and none runs over the next",
          st[0]["start"] == 0.9 and abs(st[1]["end"] - 1.6) < 0.01 and st[2]["start"] == 3.0 and all(a["end"] <= b["start"] + 1e-9 for a, b in zip(st, st[1:])), st)

    st = T.pc_settle([["end", 0.9, 0.9, 1.0], ["um", 3.16, 3.16, 1.0], ["person", 3.5, 3.6, 1.0]], [(1.2, 3.0)], 6.0)
    check("a pause starts one word, the first after it: the one after an um is never pulled up onto it",
          st[1]["start"] == 3.0 and abs(st[2]["start"] - 3.24) < 0.01 and st[1]["end"] - st[1]["start"] > 0.2, st)
    for toks in ([" you", "r", "s", ",", "'", "ca", "use", " I"], [" you", "r", "s", ",", " '", "cause", " I"], [" yours", ",", " 'cause", " I"]):
        ws = T.pc_words(toks, [0.1 * k for k in range(len(toks))], [0.0] * len(toks), 0.0)
        check(f"a 'cause is a word of its own ({'+'.join(toks)})", [w[0] for w in ws] == ["yours,", "\u2019cause", "I"] and ws[0][1] < ws[1][1] < ws[2][1], ws)
    ws = T.pc_words([" I", "'", "m", " Zoe", "'", "s", " them", " don", "'", "t"], [0.1 * k for k in range(10)], [0.0] * 10, 0.0)
    check("and I'm, Zoe's and don't stay whole", [w[0] for w in ws] == ["I'm", "Zoe's", "them", "don't"], ws)
    import talking
    rec = {"words": [{"w": w, "start": k * 1.0, "end": k + 0.8} for k, w in enumerate(["September", "\u2019cause", "we"])], "sentences": [[0, 2]], "cut": []}
    check("...and a caption of its own", [c["text"] for c in talking.captions(rec)] == ["September", "\u2019cause", "we"], talking.captions(rec))

    def sent(*rows):
        return [w["w"] for w in T.pc_sentences([{"w": w, "start": a, "end": b} for w, a, b in rows])]
    check("a comma with a real pause after it becomes the end of a sentence; a short pause, an um or a word that runs on doesn't",
          sent(("test,", 0, 1), ("let", 1.7, 2), ("over,", 2, 2.5), ("hi,", 2.7, 3)) == ["test.", "Let", "over,", "hi,"]
          and sent(("um,", 0, 1), ("the", 2, 3)) == ["um,", "the"] and sent(("and,", 0, 1), ("then", 2, 3)) == ["and,", "then"]
          and sent(("beach", 0, 1), ("But", 2, 3)) == ["beach.", "But"] and sent(("beach", 0, 1), ("I'm", 2, 3)) == ["beach", "I'm"]
          and sent(("done.", 0, 1), ("next", 3, 4)) == ["done.", "next"])
    check("a word is never changed by it, only its mark and a first letter", [x.lower().strip(",.") for x in sent(("test,", 0, 1), ("let", 1.7, 2))] == ["test", "let"])

    model = TR.TALK_HOME / "parakeet-unified-en"
    model.mkdir(parents=True)
    for n in ("encoder.int8.onnx", "decoder.int8.onnx", "joiner.int8.onnx", "tokens.txt"):
        (model / n).write_bytes(b"x")
    import video
    import addons
    held = []
    prog, seen = TMP / ("speech.exe" if os.name == "nt" else "speech"), []
    prog.write_bytes(b"x")
    PC.write_text(json.dumps({"windows": True, "speech": str(prog), "ffmpeg": str(prog)}), encoding="utf-8")
    real_run, real_free = this_computer.run_program, this_computer.memory_free
    this_computer.memory_free = lambda: None
    say_how = {"mode": "ok"}

    def pretend_run(cmd, timeout, cwd=None):
        wavs = [c for c in cmd[1:] if not c.startswith("--")]
        held.append(video.holding_turn())
        seen.append((wavs, [c for c in cmd[1:] if c.startswith("--")], cwd, [(Path(cwd) / w).is_file() for w in wavs]))
        m = say_how["mode"]
        if m == "slow":
            raise subprocess.TimeoutExpired(cmd, timeout)
        if m in (4551, 225, 5):
            e = OSError("no")
            e.winerror = m
            raise e
        if m == "missing":
            raise FileNotFoundError("gone")
        out = "".join('{"lang": "", "tokens": [" word"], "timestamps": [1.0], "ys_log_probs": [-0.1]}\n' for _ in wavs)
        return {"ok": (0, out.encode(), ""), "alloc": (3, b"", "std::bad_alloc"), "crash": (3221225477, b"", "boom"),
                "refused": (0xC0E90002, b"", ""), "short": (0, b"", "")}[m]
    this_computer.run_program = pretend_run
    import wave
    job = TR.TALK_HOME / "work" / "0123456789ab"
    job.mkdir(parents=True)
    with wave.open(str(job / "sound.wav"), "wb") as f:
        f.setnchannels(1), f.setsampwidth(2), f.setframerate(16000)
        f.writeframes((b"\x10\x27\xf0\xd8" * 8) * 1000 * 70)
    try:
        tr = T.pick(TR.TALK_HOME)
        check("with the add-ons there nothing stops it", tr.cant_start() == "" and not tr.needs_setup(), tr.cant_start())
        this_computer.memory_free = lambda: 900_000_000
        check("a PC low on memory says so before anything starts", tr.cant_start() == "pc_memory" and "memory" in TR.line_for("pc_memory"))
        this_computer.memory_free = lambda: None
        got = tr.run(job / "sound.wav", "en-US", time.time() + 60)
        n = sum(len(s[0]) for s in seen)
        check("never more than two short pieces are handed over at once (a whole talk at once takes 15 GB)", n >= 5 and all(1 <= len(s[0]) <= 2 for s in seen), [s[0] for s in seen])
        check("every piece is there when it is asked for, under a plain short name, from inside the Assistant's own folder",
              all(all(s[3]) and Path(s[2]) == TR.TALK_HOME and all(w.isascii() and "\\" not in w and not os.path.isabs(w) for w in s[0]) for s in seen)
              and all(a.split("=", 1)[-1].isascii() and not os.path.isabs(a.split("=", 1)[-1]) for s in seen for a in s[1]), seen[:1])
        check("and each is cleared once it is read; the words are in order, on this computer", sorted(p.name for p in job.iterdir()) == ["sound.wav"]
              and len(got["words"]) == n and got["how"] == "pc-speech" and got["ondevice"] is True
              and all(a["start"] < b["start"] for a, b in zip(got["words"], got["words"][1:])), got)
        # the computer's one video turn: taken once, for the whole talk; waiting for it costs the words none of their time
        import threading
        import video
        check("the whole talk is listened to in the computer's one video turn (the job holds it, too)", held and all(held) and tr.holds_turn and not T.MacSpeech.holds_turn, held)
        seen.clear()
        video.lock_path().parent.mkdir(parents=True, exist_ok=True)
        busy = open(video.lock_path(), "a", encoding="utf-8")
        this_computer.try_lock(busy)
        real_wait, T.PC_TURN_WAIT = T.PC_TURN_WAIT, 0.5
        try:
            tr.run(job / "sound.wav", "en-US", time.time() + 60)
            check("another video being worked on: it never runs beside it", False)
        except T.TalkProblem as e:
            check("another video being worked on: it never runs beside it, and says why", e.state == "waited" and not seen and "Another video" in TR.line_for("waited"), (e.state, seen))
        T.PC_TURN_WAIT = 30
        threading.Timer(2.0, lambda: this_computer.unlock(busy)).start()
        try:
            got = tr.run(job / "sound.wav", "en-US", time.time() + 1.5)
            check("the wait for its turn is no part of the time it has", len(got["words"]) == n, len(got["words"]))
        except T.TalkProblem as e:
            check("the wait for its turn is no part of the time it has", False, e.state)
        T.PC_TURN_WAIT = real_wait
        busy.close()
        # an add-on that is here and that Windows won't let run: said as that, never "add it" again
        for name in ("sherpa-onnx-bin", "imageio-ffmpeg"):
            PC.write_text(json.dumps({"windows": True, "speech": str(prog), "ffmpeg": "" if name == "imageio-ffmpeg" else str(prog),
                                      "have": {"imageio-ffmpeg": "1", "sherpa-onnx-bin": "2.0.3"}, "wont": {name: "blocked"}}), encoding="utf-8")
            addons.note(name, "blocked")
            code, ans = TR.start(KIT, "talk.mp4")
            check(f"Windows won't let {name} run: Edit my video says that, not to add it", ans == {"ok": False, "why": "pc_blocked", "words": this_computer.TALKING_STOPPED_PC}, ans)
            addons.unnote(name)
        say_how["mode"] = 4551
        PC.write_text(json.dumps({"windows": True, "speech": str(prog), "ffmpeg": str(prog), "have": {"sherpa-onnx-bin": "2.0.3"}}), encoding="utf-8")
        try:
            tr.run(job / "sound.wav", "en-US", time.time() + 60)
        except T.TalkProblem:
            pass
        check("and the first time Windows stops it is remembered", tr.cant_start() == "pc_blocked", tr.cant_start())
        addons.unnote("sherpa-onnx-bin")
        check("until it runs", tr.cant_start() == "", tr.cant_start())
        PC.write_text(json.dumps({"windows": True, "speech": str(prog), "ffmpeg": str(prog)}), encoding="utf-8")
        for mode, want in (("slow", "too_long"), (4551, "pc_blocked"), (225, "pc_blocked"), ("refused", "pc_blocked"), ("missing", "failed"),
                           ("alloc", "pc_memory"), ("crash", "failed"), ("short", "failed")):
            say_how["mode"] = mode
            try:
                tr.run(job / "sound.wav", "en-US", time.time() + 60)
                check(f"the speech program, {mode}: {want}", False)
            except T.TalkProblem as e:
                check(f"the speech program, {mode}: {want}, and a plain line for it", e.state == want and len(TR.line_for(want)) > 30, (e.state, e.detail))
        os.environ["STUDIO_ADDONS_FOR_TESTS"] = ""
        try:
            tr.run(job / "sound.wav", "en-US", time.time() + 60)
            check("a test that forgets its pretend PC can never start the real one", False)
        except RuntimeError as e:
            check("a test that forgets its pretend PC can never start the real one", "TALKING_NO_REAL" in str(e))
        except T.TalkProblem as e:
            check("a test that forgets its pretend PC can never start the real one", False, e.state)
    finally:
        os.environ["STUDIO_ADDONS_FOR_TESTS"] = str(PC)
        this_computer.run_program, this_computer.memory_free = real_run, real_free
    check("the real Assistant folder on this computer was not touched", real_listing() == REAL_BEFORE)
except Exception as e:  # noqa: BLE001
    import traceback
    traceback.print_exc()
    check(f"the test ran to its end ({e.__class__.__name__}: {e})", False)

if fails:
    print(f"\n{fails} FAILED   (scratch folder kept: {TMP})")
    sys.exit(1)
shutil.rmtree(TMP, ignore_errors=True)
print("\nALL PASS")
