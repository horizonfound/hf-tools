#!/usr/bin/env python3
"""The talking reel after Nicole's v33 and v34 (Nov 30): the first cut by rule, the pauses closed by the sound,
Footage videos placed from the chat, and "you in a circle". No browser (the page's half is
tests/talking_v34_page_check.py).

    python3 tests/guard.py 800 python3 tests/talking_v34_check.py [--no-job]

Run it under the memory guard: on a Mac its last part runs the real job (the pretend transcriber, the tiny
3-second fixture clip) and takes three stills of that clip.

What it holds:
  the engine (talking.py), every expected number worked by hand beside its check:
    - first_cut(): the warm-up, filler, a word said twice, a restart of the same words; and what it must NOT take
      ("very very", "twenty twenty", "It was fun. Fun!", "on and on and on", "like", a script that is only a test);
      it only ever cuts (the kept words are the said words, in order); run twice it answers the same;
    - voiced(): a word's stretched tail, a quiet over its start, a quiet in its middle (left), a word wholly in a
      quiet (left), too little voice (left); a list nobody can read;
    - pieces(): a record that is not "tight" gives the very numbers it always gave, with or without a quiet list
      beside it; a tight one ends where the voice stops and closes a pause over a third of a second;
    - circle_crop(): from a face, with none, at the picture's edges, for a wide video;
  the sound (sound.quiet_stretches) on a .wav this test writes itself: where it is quiet, the line used, a quiet
    talk measured under its own loudest moment, a file that is nearly all quiet (no measure), a file that is no sound;
  the record (talking_rec.py), on a pretend kit in a scratch STUDIO_HOME:
    - a script that lands from the job is cut by rule as the Assistant's own cut ("cut_by": "rule"), tight only
      when its sound was measured; put_words by itself (older callers) cuts nothing; a record that already has a
      cut is left alone; another talking reel of the same video gets its own first cut; an edit that comes back
      is left as it was;
    - the chat's cut replaces the rule's without --replace and takes the mark off; their own change stops it;
    - a record made before this (no "tight") is the same reel, to the number, with the sound measured or not;
      `listen` on a PC (or with no sound) changes nothing;
    - place takes a Footage video by key or by name with a start point, and refuses: a video that is not there, a
      start past its end, a video too short for its words, photos and a video together, cut words, an overlap;
      their own stretches still stop it; the page's save takes the circle;
    - the face is looked for once per video (the pretend face finder), kept in the kit's hidden folder, and the
      circle's crop is the engine's own from it;
  CapCut (capcut.py): a circle is CapCut's own Circle mask on the small copy when the photographer's CapCut names
    one (a pretend settings file in Qt's own format), the square copy when it names none or the switch says so;
    the mask's numbers are the crop's; a reel with no circle has no mask and the same tracks as before;
  on a Mac, the job itself (pretend transcriber): the script comes back cut by rule, its sound measured.

What it never does: touch the real ~/.studio (listed before and after), start the real transcriber, open CapCut,
read the real CapCut folder, or ask the real face finder.

Every line says PASS, FAIL or SKIP. Python 3.9, standard library only, a Mac or a PC.
"""
import copy
import json
import math
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "plugins" / "the-engine" / "skills"
SCRIPTS = SKILLS / "studio-manager" / "scripts"
REEL = SKILLS / "assistant-make-a-reel" / "scripts"
CLI = SCRIPTS / "talking_rec.py"
CLIP = ROOT / "tests" / "fixtures" / "loud-tone-3s.mp4"
SHOOT = "2026-11-23 Assistant ohotos"
SHORT = "Assistant ohotos"
MAC = sys.platform == "darwin"
fails = skips = 0

TMP = Path(tempfile.mkdtemp(prefix="talking-v34-check-", dir="/private/tmp" if MAC else None)).resolve()
STUDIO = TMP / "studio"
HOME = TMP / "The Assistant"
CONTENT = HOME / "Your Content"
KIT = CONTENT / SHOOT
PRETEND = TMP / "pretend.json"
FACES = TMP / "faces.json"
os.environ.update({"STUDIO_HOME": str(STUDIO), "PYTHONIOENCODING": "utf-8", "TALKING_NO_REAL": "1",
                   "TALKING_TRANSCRIBER": "pretend", "TALKING_PRETEND": str(PRETEND), "FACES_PRETEND": str(FACES),
                   "STUDIO_NO_WINDOWS_FOR_TESTS": "1", "ASSISTANT_TEST_TALKING_STORE": str(TMP / "capcut-never")})
for _k in ("ASSISTANT_NO_AVFOUNDATION", "ASSISTANT_NO_AFCONVERT", "ASSISTANT_TEST_TALK_LIMITS"):
    os.environ.pop(_k, None)
ENV = dict(os.environ)
REAL = Path.home() / (".stu" + "dio")


def real_listing():
    try:
        return sorted((p.name, p.stat().st_mtime_ns, p.stat().st_size) for p in REAL.iterdir())
    except OSError:
        return None


REAL_BEFORE = real_listing()
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except (AttributeError, ValueError):
    pass


def check(name, cond, got=None):
    global fails
    print(("PASS  " if cond else "FAIL  ") + name + ("" if cond or got is None else f"\n        got: {got!r}"), flush=True)
    fails += 0 if cond else 1


def skip(name):
    global skips
    skips += 1
    print("SKIP  " + name, flush=True)


def near(a, b, tol=1e-6):
    if isinstance(a, dict) and isinstance(b, dict):
        return set(a) == set(b) and all(near(a[k], b[k], tol) for k in a)
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(near(x, y, tol) for x, y in zip(a, b))
    if type(a) in (int, float) and type(b) in (int, float):
        return abs(a - b) < tol
    return a == b


def said(text, step=0.4, dur=0.3, t0=0.0):
    """Words at an even pace: each `dur` long, one every `step` seconds."""
    return [{"w": w, "start": round(t0 + i * step, 3), "end": round(t0 + i * step + dur, 3)} for i, w in enumerate(text.split())]


def kept_text(words, cut):
    return " ".join(w["w"] for i, w in enumerate(words) if not any(a <= i <= b for a, b in cut))


def run(*args, **env):
    return subprocess.run([sys.executable, str(CLI), *args], capture_output=True, text=True, encoding="utf-8", env=dict(ENV, **env))


N = [0]


def jfile(d):
    N[0] += 1
    f = TMP / f"in{N[0]}.json"
    f.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    return str(f)


# ====================================================================================== the engine
sys.path.insert(0, str(REEL))
import talking as T      # noqa: E402


def engine():
    print("\nthe first cut, by rule (her v33, section 2)")
    # 0 OK 1 so 2 this 3 is 4 my 5 test. | 6 Um 7 today 8 we 9 we 10 went 11 to 12 the 13 beach. |
    # 14 Her 15 older 16 kids. | 17 Her 18 older 19 kids 20 were 21 picking 22 up 23 the 24 baby 25 and 26 it 27 was 28 very 29 very 30 good.
    w = said("OK so this is my test. Um today we we went to the beach. Her older kids. Her older kids were picking up the baby "
             "and it was very very good.")
    cut, why = T.first_cut(w)
    check("the warm-up (0-5), a filler word (6), a word said twice (8: the FIRST 'we' goes) and a restart (14-16: the first take goes); "
          "the 5 and 6 touch, so they are one cut",
          cut == [[0, 6], [8, 8], [14, 16]], cut)
    check("...what is left is what they said, in their order: the last, complete take, and 'very very' whole",
          kept_text(w, cut) == "today we went to the beach. Her older kids were picking up the baby and it was very very good.", kept_text(w, cut))
    check("...and the reasons are plain words, one per kind, with how many",
          why == ["the warm-up", "filler words (1)", "words said twice (1)", "restarts (1)"], why)
    check("run again on the same script, it answers the same (nothing is remembered)", T.first_cut(w) == (cut, why))
    check("it never adds, moves or rewrites a word: the words handed in are untouched", w == said(
        "OK so this is my test. Um today we we went to the beach. Her older kids. Her older kids were picking up the baby and it was very very good."))

    w = said("Testing testing. Let me start over. Hi I'm Nicole and and this is the Assistant.")
    cut, why = T.first_cut(w)
    check("'Testing testing.' and 'Let me start over.' at the top are warm-up; 'and and' keeps one",
          cut == [[0, 5], [9, 9]] and kept_text(w, cut) == "Hi I'm Nicole and this is the Assistant.", (cut, kept_text(w, cut)))

    # "take two" 12 s in: everything before it is the take they threw away; the same words 40 s in are left alone
    early = said("So the thing about the Assistant is that it. Take two. The Assistant backs up your photos.", step=1.0)
    cut, _ = T.first_cut(early)
    check("'Take two.' said in the first half minute: everything up to it goes (the take they threw away)",
          cut == [[0, 10]] and kept_text(early, cut) == "The Assistant backs up your photos.", cut)
    late = said("So the thing about the Assistant is that it works. Take two. The Assistant backs up your photos.", step=4.0)
    cut, _ = T.first_cut(late)
    check("...the same words past the first half minute (WARMUP_WITHIN) are left alone: a rule can't know they threw 40 seconds away",
          cut == [] and T.WARMUP_WITHIN == 30.0, cut)

    for text, want, what in (
            ("It was fun. Fun! We loved it.", [], "'fun. Fun!' is two sentences, not a stutter"),
            ("twenty twenty was a hard year", [], "a number said twice is a number ('twenty twenty')"),
            ("it was very very good and no no no not bad", [], "words people double on purpose (very very, no no no) stay"),
            ("it went on and on and on for hours", [], "'on and on and on' is no restart"),
            ("she was like so happy you know", [], "'like' and 'you know' are never cut: a rule can't tell when they are filler"),
            ("we were, we were so happy", [[0, 1]], "a restart across a comma: the first take goes"),
            ("I I I think so", [[0, 1]], "said three times: the first two go, the last stays"),
            ("I was I was I was going home", [[0, 3]], "a restart said three times: the first two takes go"),
            ("um uh hmm okay here it is", [[0, 2]], "three filler words in a row are one cut"),
            ("When when the kids ran in", [[0, 0]], "capital letters and none are the same word"),
    ):
        w = said(text)
        cut, _ = T.first_cut(w)
        check(f"{what}: {text!r} -> {cut}", cut == want, cut)
    check("a script that is ONLY a test is not cut to nothing: it would take every word, so it takes none",
          T.first_cut(said("OK this is my test.")) == ([], []) and T.first_cut(said("um uh")) == ([], []))
    check("no words, or words nobody can read: nothing to cut, never an error",
          T.first_cut([]) == ([], []) and T.first_cut(None) == ([], []) and T.first_cut([{"w": 3}]) == ([], []))
    check("the word lists are named, each in one place (Nicole can add to them)",
          "um" in T.FILLER and "like" not in T.FILLER and "very" in T.DOUBLE_OK and T.RESTART_MOST == 6 and T.BY_RULE == "rule")
    sign = said("We had the best day. The end.")
    check("a sign-off is NOT cut by rule ('the end' may be their real last line): that is the chat's cut, or theirs",
          T.first_cut(sign) == ([], []))
    fixed = [dict(x) for x in said("the the beach")]
    fixed[0].update(w="", w0="the")                          # a word they typed away on the page keeps its number
    check("a word typed away on the page (empty, with its heard word) is passed over, never counted as a double",
          T.first_cut(fixed)[0] == [], T.first_cut(fixed))

    print("\nwhere the voice is in each word's time (her v34, section 5)")
    # "computer." is heard from 0.40 to 2.50 (2.1 s, her own example); the sound is quiet from 0.90 to 2.55.
    words = [{"w": "The", "start": 0.0, "end": 0.3}, {"w": "computer.", "start": 0.4, "end": 2.5},
             {"w": "It", "start": 2.6, "end": 2.8}, {"w": "works.", "start": 2.85, "end": 3.3}]
    quiet = [[0.9, 2.55]]
    v = T.voiced(words, quiet)
    check("a word stretched over the quiet after it ends where the quiet begins: 'computer.' 0.40-2.50 is voiced 0.40-0.90; the others as heard",
          v == [(0.0, 0.3), (0.4, 0.9), (2.6, 2.8), (2.85, 3.3)], v)
    check("a quiet over a word's START moves its start: heard 5.0-5.6, quiet 4.2-5.3 -> voiced 5.3-5.6",
          T.voiced([{"w": "And", "start": 5.0, "end": 5.6}], [[4.2, 5.3]]) == [(5.3, 5.6)])
    check("a word wholly inside a quiet keeps its heard times (a soft word the computer heard and the measure did not)",
          T.voiced([{"w": "oh", "start": 7.0, "end": 7.2}], [[6.5, 8.0]]) == [(7.0, 7.2)])
    check("a quiet with voice on both sides of it inside one word's time is left alone (nobody can say which side is the word)",
          T.voiced([{"w": "well", "start": 11.0, "end": 13.0}], [[11.5, 12.5]]) == [(11.0, 13.0)])
    check("a word that would be left with under 0.06 s of voice keeps its heard times (head quiet to 9.20, tail quiet from 9.24)",
          T.voiced([{"w": "a", "start": 9.0, "end": 9.5}], [[8.5, 9.2], [9.24, 10.0]]) == [(9.0, 9.5)] and T.VOICE_LEAST == 0.06)
    check("a quiet that stops just short of the word's end (within 0.12 s) still counts as its tail: 1.0-2.0 with quiet 1.3-1.9 -> 1.0-1.3",
          T.voiced([{"w": "so", "start": 1.0, "end": 2.0}], [[1.3, 1.9]]) == [(1.0, 1.3)] and T.QUIET_TAIL == 0.12)
    check("nothing is ever made longer, and no quiet means the heard times",
          T.voiced(words, []) == [(w["start"], w["end"]) for w in words] and T.voiced(words, None) == T.voiced(words, []))
    check("a quiet list nobody can read is no quiet: a number, a pair the wrong way round, text, a list far too long",
          T.quiet_list(7) == [] and T.quiet_list([[2, 1], "x", [1], [None, 3], [True, 2]]) == [] and T.quiet_list([[0, 1]] * (T.QUIET_MOST + 1)) == []
          and T.quiet_list([[3, 4], [1, 2.5]]) == [(1.0, 2.5), (3.0, 4.0)])

    print("\nthe pieces: a record made before this is the same reel; a tight one closes by the sound")
    rec = {"words": words, "sentences": [[0, 1], [2, 3]]}
    # Not tight, hers: piece 1 = words 0-1: from max(0, 0-0.08) = 0; its end 2.5+0.14, but 'It' follows 0.1 s later
    # (within 0.45), so half way: (2.5+2.6)/2 = 2.55. Piece 2 = words 2-3: from 2.6-0.08 = 2.52, which is before 2.55,
    # so 2.55; to 3.3+0.14 = 3.44. On the reel: 2.55 + 0.89 = 3.44 s.
    old = [{"from": 0.0, "to": 2.55, "speed": 1.0, "zoom": None, "sentence": 0, "words": [0, 1], "at": 0.0, "dur": 2.55},
           {"from": 2.55, "to": 3.44, "speed": 1.0, "zoom": None, "sentence": 1, "words": [2, 3], "at": 2.55, "dur": 0.89}]
    check("a record that is not tight: hers, number for number (the 1.6 s of quiet after 'computer.' plays)", near(T.pieces(rec), old), T.pieces(rec))
    check("...and exactly the same with the measured quiet beside it, as long as it does not say tight (a reel made before Nov 30 is the same reel)",
          T.pieces(dict(rec, quiet=quiet)) == T.pieces(rec) and T.pieces(dict(rec, quiet=quiet, tight=False)) == T.pieces(rec)
          and T.pieces(dict(rec, tight=True)) == T.pieces(rec) and T.pieces(dict(rec, tight="yes", quiet=quiet)) == T.pieces(rec)
          and not T.is_tight(dict(rec, tight=True)) and not T.is_tight(dict(rec, quiet=quiet)) and T.is_tight(dict(rec, tight=True, quiet=[])))
    # Tight: 'computer.' is voiced to 0.90. Piece 1 = words 0-1: from 0, to 0.90+0.14 = 1.04 ('It' starts 1.7 s after the
    # voice stops, over 0.34, so no half way). Piece 2 = words 2-3: from 2.6-0.08 = 2.52, to 3.3+0.14 = 3.44, at 1.04.
    # On the reel: 1.04 + 0.92 = 1.96 s; 1.48 s of quiet no longer plays, and 0.14 + 0.08 = 0.22 s of air is left at the cut.
    tight = [{"from": 0.0, "to": 1.04, "speed": 1.0, "zoom": None, "sentence": 0, "words": [0, 1], "at": 0.0, "dur": 1.04},
             {"from": 2.52, "to": 3.44, "speed": 1.0, "zoom": None, "sentence": 1, "words": [2, 3], "at": 1.04, "dur": 0.92}]
    got = T.pieces(dict(rec, tight=True, quiet=quiet))
    check("a tight record: the clip ends where the voice stops (1.04, not 2.55) and the next starts at its own word (2.52): 3.44 s is now 1.96",
          near(got, tight) and near(T.reel_seconds(got), 1.96), got)
    # captions, hers on the new pieces: 'computer.' starts at 0.4 and would end with its piece (1.04), but each caption
    # ends where the next begins: 'It' starts 0.08 into piece 2 (2.6 - 2.52), at 1.04 + 0.08 = 1.12. 'works.' starts at
    # 1.04 + (2.85 - 2.52) = 1.37 and ends 0.12 past its word: 1.04 + (3.42 - 2.52) = 1.94.
    check("...its captions sit on the new pieces, each to the next (hers, on the new times)",
          near(T.captions(dict(rec, tight=True, quiet=quiet)),
               [{"text": "The", "start": 0.0, "end": 0.4}, {"text": "computer.", "start": 0.4, "end": 1.12},
                {"text": "It", "start": 1.12, "end": 1.37}, {"text": "works.", "start": 1.37, "end": 1.94}]),
          T.captions(dict(rec, tight=True, quiet=quiet)))
    # a pause of 0.4 s (between a third of a second and hers of 0.45): X 0-0.3, Y 0.7-1.0, one sentence
    two = {"words": [{"w": "so", "start": 0.0, "end": 0.3}, {"w": "yes", "start": 0.7, "end": 1.0}], "sentences": [[0, 1]]}
    a, b = T.pieces(two), T.pieces(dict(two, tight=True, quiet=[]))
    check("a pause of 0.4 s: hers keeps it (one piece, 0 to 1.14); tight closes it (0-0.44 and 0.62-1.14: 0.96 s), since it is over a third of a second",
          near([(p["from"], p["to"]) for p in a], [(0.0, 1.14)]) and near([(p["from"], p["to"]) for p in b], [(0.0, 0.44), (0.62, 1.14)])
          and T.GAP == 0.45 and T.QUIET_GAP == 0.34, (a, b))
    check("a pause of 0.3 s is kept either way (it is under a third of a second)",
          len(T.pieces({"words": [{"w": "so", "start": 0.0, "end": 0.3}, {"w": "yes", "start": 0.6, "end": 0.9}], "sentences": [[0, 1]], "tight": True, "quiet": []})) == 1)
    cutrec = dict(rec, tight=True, quiet=quiet, cut=[[2, 3]], shots=[{"a": 0, "b": 1, "ns": [1], "spot": "circle"}])
    check("cuts, stretches and spans work on a tight record as on any other (the stretch covers the one piece left)",
          near(T.shot_spans(cutrec, T.pieces(cutrec)), [{"at": 0.0, "dur": 1.04}]) and T.shots(cutrec)[0]["spot"] == "circle", T.pieces(cutrec))

    print("\nwhich square of the video a circle shows (her v34, section 6)")
    # A 1080x1920 video, a face box 30% wide and 20% tall whose top left is at (35%, 25%):
    # the face is 324 px wide, so the square is 324/0.44 = 736.36 px, s = 0.6818 of the width; its middle is the face's
    # (x 0.5); it starts 0.42 face heights above the box: (0.25 - 0.42*0.2)*1920 = 318.72 px; its middle is at
    # (318.72 + 368.18)/1920 = 0.3578.
    check("from a face: face and shoulders (the face 44% of the circle), starting 0.42 face heights above the face box",
          T.circle_crop([0.35, 0.25, 0.3, 0.2], 1080, 1920) == {"x": 0.5, "y": 0.3578, "s": 0.6818}, T.circle_crop([0.35, 0.25, 0.3, 0.2], 1080, 1920))
    check("no face found: the full width, from 12% down (a sensible middle), for a tall video; a wide one gets the biggest square that fits",
          T.circle_crop(None, 1080, 1920) == {"x": 0.5, "y": 0.4, "s": 1.0} and T.circle_crop(None, 1920, 1080) == {"x": 0.5, "y": 0.5, "s": 0.5625})
    c = T.circle_crop([0.0, 0.0, 0.3, 0.1], 1080, 1920)        # a face in the top left corner
    check("a face at the picture's edge: the square is held inside the picture (never off the top or the side)",
          near(c["x"] - c["s"] / 2, 0, 1e-3) and near(c["y"] * 1920 - c["s"] * 1080 / 2, 0, 1.5), c)
    c = T.circle_crop([0.1, 0.1, 0.9, 0.8], 1080, 1920)        # a face that fills the frame
    check("a face that fills the frame: the square is never bigger than the picture", c["s"] <= 1.0 and 0 <= c["x"] - c["s"] / 2 and c["x"] + c["s"] / 2 <= 1.0001, c)
    check("a face nobody can read, or sizes nobody could read: the sensible middle, never an error",
          T.circle_crop([1, 2], 1080, 1920) == T.circle_crop(None, 1080, 1920) and T.circle_crop("x", 0, 0) == T.CIRCLE_NO_FACE
          and T.circle_crop([0.2, 0.2, 0, 0.1], 1080, 1920) == T.circle_crop(None, 1080, 1920))


# ====================================================================================== the sound
def tone_wav(path, parts, rate=16000):
    """A 16-bit mono .wav: parts is [(seconds, loudness 0..1)], a 440 Hz tone at that loudness (0 is silence)."""
    frames = bytearray()
    n = 0
    for secs, amp in parts:
        for _ in range(int(round(secs * rate))):
            frames += struct.pack("<h", int(32767 * amp * math.sin(2 * math.pi * 440 * n / rate)))
            n += 1
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(rate)
        f.writeframes(bytes(frames))
    return path


def sound_part():
    print("\nwhere a talk's sound is quiet (sound.quiet_stretches)")
    import sound
    # 1 s of voice, 0.5 s quiet, 0.6 s voice, 0.1 s quiet (too short to note), 0.4 s voice, 0.8 s quiet to the end
    f = tone_wav(TMP / "talk.wav", [(1.0, 0.9), (0.5, 0.0), (0.6, 0.9), (0.1, 0.0), (0.4, 0.9), (0.8, 0.0)])
    got = sound.quiet_stretches(f)
    check("the quiet stretches, to a hundredth of a second, in order; one of a tenth of a second is not noted (QUIET_LEAST 0.15)",
          bool(got) and near(got["quiet"], [[1.0, 1.5], [2.6, 3.4]], 0.011) and near(got["length"], 3.4, 0.011), got)
    check("...the line is hers, -35 dB, for a talk recorded at full loudness", bool(got) and got["db"] == -35.0 and sound.QUIET_DB == -35.0, got)
    # a talk recorded quietly: its voice peaks at -34 dB (0.02); by her -35 dB nearly all of it would read as quiet.
    # The line is 30 dB under the talk's own loudest moment instead (-64 dB); its pause hisses at -74 dB (0.0002).
    f = tone_wav(TMP / "soft.wav", [(1.0, 0.02), (0.5, 0.0002), (1.0, 0.02)])
    got = sound.quiet_stretches(f)
    check("a talk recorded quietly is measured under its own loudest moment (30 dB under it), so its voice is not 'quiet' and its pause still is",
          bool(got) and near(got["quiet"], [[1.0, 1.5]], 0.011) and near(got["db"], -64.0, 0.11) and sound.QUIET_BELOW_PEAK == 30.0, got)
    f = tone_wav(TMP / "hiss.wav", [(1.0, 0.02), (0.5, 0.001), (1.0, 0.02)])
    got = sound.quiet_stretches(f)
    check("...and a pause that hisses only 26 dB under the voice is not called quiet (when in doubt nothing closes by the sound)",
          bool(got) and got["quiet"] == [], got)
    f = tone_wav(TMP / "hush.wav", [(0.1, 0.5), (3.0, 0.0)])
    check("a sound that is nearly all quiet gives no measure at all (no measure is better than a wrong one)", sound.quiet_stretches(f) is None)
    f = tone_wav(TMP / "none.wav", [(1.0, 0.0)])
    (TMP / "junk.wav").write_bytes(b"this is not a sound")
    check("silence only, a file that is no sound, a file that is not there: None, never an error",
          sound.quiet_stretches(f) is None and sound.quiet_stretches(TMP / "junk.wav") is None and sound.quiet_stretches(TMP / "nope.wav") is None)
    f = tone_wav(TMP / "loud.wav", [(2.0, 0.5)])
    got = sound.quiet_stretches(f)
    check("a talk with no pause in it: measured, and the list is empty (so the reel can still say it was listened to)",
          bool(got) and got["quiet"] == [] and near(got["length"], 2.0, 0.011), got)
    before = (TMP / "talk.wav").read_bytes()
    sound.quiet_stretches(TMP / "talk.wav")
    check("the sound file is only read", (TMP / "talk.wav").read_bytes() == before)


# ====================================================================================== the record
def make_kit(folder, photos=8):
    k = CONTENT / folder
    (k / ".kit").mkdir(parents=True)
    (k / "Photos").mkdir()
    (k / ".kit" / "kit.json").write_text(json.dumps({"name": folder.split(" ", 1)[1]}), encoding="utf-8")
    (k / ".kit" / "sheet.json").write_text(json.dumps({"photos": [{"n": i, "file": f"IMG_{i:04d}.jpg"} for i in range(1, photos + 1)]}), encoding="utf-8")
    return k


# 0 OK 1 so 2 this 3 is 4 my 5 test. 6 It 7 backs 8 up 9 your 10 photos. 11 And 12 and 13 it 14 makes 15 reels.
SAID = "OK so this is my test. It backs up your photos. And and it makes reels.".split()
WORDS = [{"w": w, "start": round(i * 0.5, 3), "end": round(i * 0.5 + 0.25, 3), "conf": 0.9} for i, w in enumerate(SAID)]
RULE_CUT = [[0, 5], [11, 11]]


def record_part():
    print("\nthe record: the first cut lands with the script")
    STUDIO.mkdir(parents=True)
    (STUDIO / "studio.json").write_text(json.dumps({"posts": {"home": str(HOME)}}), encoding="utf-8")
    make_kit(SHOOT)
    sys.path.insert(0, str(SCRIPTS))
    import talking_rec as TR      # noqa: E402
    import arrange                # noqa: E402
    import reel_page              # noqa: E402
    eng = TR._engine()
    check("the test's own Assistant folder is the scratch one", Path(arrange.HOME) == STUDIO, str(arrange.HOME))
    rec_file = KIT / ".kit" / "talking.json"

    def rec():
        return json.loads(rec_file.read_text(encoding="utf-8"))

    (KIT / "Talking").mkdir()
    shutil.copyfile(str(CLIP), str(KIT / "Talking" / "talk.mp4"))
    shutil.copyfile(str(CLIP), str(KIT / "Talking" / "second.mp4"))
    (KIT / "Footage").mkdir()
    shutil.copyfile(str(CLIP), str(KIT / "Footage" / "backup clip.mp4"))
    shutil.copyfile(str(CLIP), str(KIT / "Footage" / "reels clip.mp4"))
    (KIT / "Footage" / "notes.mp4").write_bytes(b"not a video at all")
    key = TR._key_of(KIT / "Talking" / "talk.mp4")
    key2 = TR._key_of(KIT / "Talking" / "second.mp4")

    # put_words by itself (older callers, and every older test): nothing is cut
    TR.put_words(KIT, "second.mp4", key2, WORDS, info={"dur": 3.0, "w": 1080, "h": 1920})
    r = rec()
    check("put_words by itself cuts nothing (first_cut is asked for by the job, and by Edit my video on the page)",
          "cut" not in r and "claude_cut" not in r and "cut_by" not in r and "tight" not in r and r["status"] == "ready", sorted(r))
    plain_pieces = eng.pieces(TR.load(KIT))

    # the job's own save: first_cut=True, with the sound measured
    TR.put_words(KIT, "talk.mp4", key, WORDS, info={"dur": 3.0, "w": 1080, "h": 1920}, more={"quiet": [[1.3, 1.9]], "quiet_db": -35.0}, first_cut=True)
    r = rec()
    check("a script that lands from the job is cut by rule, as the Assistant's own cut: cut and claude_cut the same, the reasons kept, cut_by 'rule'",
          r.get("cut") == RULE_CUT and r.get("claude_cut") == RULE_CUT and r.get("claude_why") == ["the warm-up", "words said twice (1)"] and r.get("cut_by") == "rule", r)
    check("...and its pauses close by the sound from here on, because its sound was measured", r.get("tight") is True)
    if r.get("cut") != RULE_CUT:
        raise SystemExit("the first cut did not land: the rest of this part stands on it")
    words_file = json.loads((KIT / ".kit" / "talking-words.json").read_text(encoding="utf-8"))
    check("the measure is kept with the video's words (never in the record a page saves), and joined on when the record is read",
          words_file["videos"]["talk.mp4"]["quiet"] == [[1.3, 1.9]] and "quiet" not in r and TR.load(KIT)["quiet"] == [[1.3, 1.9]]
          and eng.is_tight(TR.load(KIT)))
    st = TR.state_for_page(KIT)
    check("the page is told: rec.cut_by is 'rule', claude_cut is the cut, tight is true; the quiet list itself is not sent",
          st["rec"]["cut_by"] == "rule" and st["rec"]["claude_cut"] == RULE_CUT and st["tight"] is True and "quiet" not in st["rec"] and "quiet" not in st, sorted(st["rec"]))
    rev = r["rev"]
    TR.put_words(KIT, "talk.mp4", key, WORDS, info={"dur": 3.0}, more={"quiet": [[1.3, 1.9]], "quiet_db": -35.0}, first_cut=True)
    check("the same job run twice changes nothing (the same words, the same cut, the counter where it was)", rec()["rev"] == rev and rec()["cut"] == RULE_CUT)

    r = run("status", SHORT)
    check("status says whose cut it is and that the pauses are closed by the sound",
          "the first cut, made by rule when the script was: yours to improve" in r.stdout and "its pauses closed by the sound." in r.stdout, r.stdout)
    r = run("show", SHORT)
    check("show tells the assistant the cut is by rule, that its own file is the WHOLE cut, and lists the ranges",
          TR.RULE_CUT_SHOW in r.stdout and "0-5, 11-11" in r.stdout and "Already cut (theirs or yours)" not in r.stdout, r.stdout[-500:])

    print("\nthe chat's finer cut, and their own hand")
    r = run("cut", SHORT, "--file", jfile({"cut": [[0, 5], [11, 11], [1, 2]], "why": ["the warm-up", "a doubled word"]}))
    now = rec()
    check("the chat's cut replaces the first cut by rule WITHOUT --replace (the rule's cut is the Assistant's own), and takes the mark off",
          r.returncode == 0 and "Saved: 2 cuts." in r.stdout and now["cut"] == RULE_CUT and "cut_by" not in now and now["tight"] is True, r.stdout)
    check("...nothing of theirs was replaced, so nothing went into 'replaced'", not now.get("replaced"), now.get("replaced"))
    check("...and status then calls it the chat's own cut", "your cut" in run("status", SHORT).stdout)

    def bring_back(rc):
        rc["cut"] = [[0, 5]]                                 # they brought "And" back on the page
    TR.change(KIT, bring_back)
    r = run("cut", SHORT, "--file", jfile({"cut": [[0, 5]], "why": []}))
    check("once they have changed the cut on the page it is theirs: the chat's cut stops and asks, as ever",
          r.returncode == 2 and TR.THEIR_CUTS in r.stdout, r.stdout)

    # the first cut by rule, then their own hand: also theirs
    TR.put_words(KIT, "talk.mp4", key, WORDS, info={"dur": 3.0}, again=True, first_cut=True)
    after_again = rec()
    check("Edit my video again starts the edit afresh and cuts it by rule again; what was there is kept in 'replaced'",
          after_again["cut"] == RULE_CUT and after_again["cut_by"] == "rule" and after_again["replaced"][-1]["cut"] == [[0, 5]], after_again.get("replaced"))
    TR.change(KIT, bring_back)
    check("...the page is no longer told 'rule' once they have changed it (the small line goes)", TR.state_for_page(KIT)["rec"]["cut_by"] == "" and not TR.by_rule(rec()))
    r = run("cut", SHORT, "--file", jfile({"cut": [], "why": []}))
    check("...and the chat's cut stops for their changes to the rule's cut too", r.returncode == 2 and TR.THEIR_CUTS in r.stdout, r.stdout)

    def all_back(rc):
        rc["cut"] = []
    TR.change(KIT, all_back)
    TR.put_words(KIT, "talk.mp4", key, WORDS, info={"dur": 3.0}, first_cut=True)
    check("they brought every word back: the rule never cuts again behind their back (an empty cut of theirs stands)", rec()["cut"] == [])

    print("\nanother talking reel, another video")
    # second.mp4's script was made the old way and never edited. Edit my video pressed on it (the page's use_video with
    # first_cut) cuts it by rule: "the Assistant cuts it every single time". Not tight: its sound was never measured.
    TR.use_video(KIT, "second.mp4", first_cut=True)
    r2 = rec()
    check("Edit my video on a script nobody ever edited cuts it by rule (not tight: its sound was never measured)",
          r2["video"] == "second.mp4" and r2["cut"] == RULE_CUT and r2["cut_by"] == "rule" and "tight" not in r2
          and eng.pieces(TR.load(KIT)) != plain_pieces, sorted(r2))

    def their_edit(rc):
        rc["cut"], rc["splits"] = [[0, 5], [13, 13]], [8]    # their own hand on it
        rc.pop("cut_by", None)
    TR.change(KIT, their_edit)
    TR.use_video(KIT, "talk.mp4", first_cut=True)
    TR.use_video(KIT, "second.mp4", first_cut=True)
    r2 = rec()
    check("...an edit that comes back when they go back to a video is left exactly as it was, never cut by rule over",
          r2["video"] == "second.mp4" and r2["cut"] == [[0, 5], [13, 13]] and r2["splits"] == [8] and "cut_by" not in r2, {k: r2.get(k) for k in ("cut", "splits", "cut_by")})
    code, ans = TR.version_op(KIT, {"op": "new"})
    TR.use_video(KIT, "talk.mp4", first_cut=True)
    r3 = TR.load(KIT)
    check("a NEW talking reel of a video that already has a script (no job runs) gets its own first cut by rule, tight because the sound was measured",
          code == 200 and r3["cut"] == RULE_CUT and r3["cut_by"] == "rule" and r3["tight"] is True, (code, ans, r3.get("cut")))
    TR.use_video(KIT, "second.mp4")
    TR.use_video(KIT, "talk.mp4", first_cut=True)
    check("...and coming back to it brings that edit back, never a second cut over it", TR.load(KIT)["cut"] == RULE_CUT)

    print("\na record made before this is the same reel")
    old_kit = make_kit("2026-11-01 Older reel")
    (old_kit / "Talking").mkdir()
    shutil.copyfile(str(CLIP), str(old_kit / "Talking" / "old.mp4"))
    okey = TR._key_of(old_kit / "Talking" / "old.mp4")
    TR.put_words(old_kit, "old.mp4", okey, WORDS, info={"dur": 3.0})
    TR.save_cut(old_kit, {"cut": [[0, 5]], "why": ["the warm-up"]})
    before_bytes = (old_kit / ".kit" / "talking.json").read_bytes()
    before_pieces = eng.pieces(TR.load(old_kit))
    # hers, by hand: words 6-10 from 3.0-0.08 = 2.92 to half way to "And" ((5.25+5.5)/2 = 5.375: 2.455 s); words 11-15
    # (a new sentence) from 5.5-0.08 = 5.42 to 7.75+0.14 = 7.89 (2.47 s): every gap is 0.25 s, so nothing closes.
    check("its pieces are hers, number for number",
          near([(p["from"], p["to"], p["at"]) for p in before_pieces], [(2.92, 5.375, 0.0), (5.42, 7.89, 2.455)]), before_pieces)
    st_old = TR.state_for_page(old_kit)
    check("opening it changes nothing: the record's bytes are the same, the page is told tight false and no rule",
          (old_kit / ".kit" / "talking.json").read_bytes() == before_bytes and st_old["tight"] is False and st_old["rec"]["cut_by"] == ""
          and st_old["pieces"] == before_pieces)
    # even with the sound measured into its words (as `listen` would), it is the same reel until the record says tight
    wf = json.loads((old_kit / ".kit" / "talking-words.json").read_text(encoding="utf-8"))
    wf["videos"]["old.mp4"]["quiet"] = [[3.3, 3.48]]
    (old_kit / ".kit" / "talking-words.json").write_text(json.dumps(wf), encoding="utf-8")
    check("...with its sound measured but the record not saying tight, it is still the same reel",
          eng.pieces(TR.load(old_kit)) == before_pieces and (old_kit / ".kit" / "talking.json").read_bytes() == before_bytes)
    wf["videos"]["old.mp4"].pop("quiet")
    (old_kit / ".kit" / "talking-words.json").write_text(json.dumps(wf), encoding="utf-8")
    r = run("listen", "Older reel", ASSISTANT_NO_AVFOUNDATION="1", ASSISTANT_NO_AFCONVERT="1")
    check("`listen` when the sound can't be had (a PC, or a Mac that can't read it): STOP in plain words, and nothing at all is changed",
          r.returncode == 2 and r.stdout.startswith("STOP: ") and (old_kit / ".kit" / "talking.json").read_bytes() == before_bytes
          and "quiet" not in json.loads((old_kit / ".kit" / "talking-words.json").read_text(encoding="utf-8"))["videos"]["old.mp4"], r.stdout + r.stderr)
    if MAC:
        r = run("listen", "Older reel")
        after = json.loads((old_kit / ".kit" / "talking.json").read_text(encoding="utf-8"))
        wf2 = json.loads((old_kit / ".kit" / "talking-words.json").read_text(encoding="utf-8"))["videos"]["old.mp4"]
        check("`listen` on a Mac: the sound is measured once and kept with the words, the record says tight, their cut is as it was, and it says how long the reel was and is",
              r.returncode == 0 and r.stdout.startswith("Done: the pauses are closed by the sound now. The reel was 4.9 seconds and is ")
              and after["tight"] is True and after["cut"] == [[0, 5]] and isinstance(wf2.get("quiet"), list) and wf2["words"] == wf["videos"]["old.mp4"]["words"]
              and (old_kit / ".kit" / "talking-words.prev.json").is_file(), r.stdout + r.stderr)
        r = run("listen", "Older reel")
        check("...run again it says there is nothing to do, and writes nothing", r.returncode == 0 and TR.LISTEN_ALREADY in r.stdout
              and json.loads((old_kit / ".kit" / "talking.json").read_text(encoding="utf-8"))["rev"] == after["rev"], r.stdout)
        check("...and no scratch sound is left behind", not [p for p in (STUDIO / "talking" / "work").glob("listen-*")] if (STUDIO / "talking" / "work").is_dir() else True)
    else:
        skip("`listen` measuring a real video's sound (a Mac only)")

    print("\nplacing Footage videos from the chat (her v33, section 3)")
    TR.use_video(KIT, "talk.mp4")
    check("before anything asks for a circle nothing is looked for: no faces file, and the page is given the sensible middle of the video as its words' facts have it",
          not (KIT / ".kit" / "talking-faces.json").exists() and TR.state_for_page(KIT)["circle"] == eng.circle_crop(None, 1080, 1920), TR.state_for_page(KIT)["circle"])
    r = run("photos", SHORT)
    vids = TR.footage_list(KIT)
    bkey = next(v["key"] for v in vids if v["name"] == "backup clip.mp4")
    check("`photos` prints her photo rules, then the rule for videos and the shoot's Footage videos with their keys and lengths",
          eng.PHOTO_RULES in r.stdout and TR.VIDEO_RULES in r.stdout and f"{bkey}  3.0  backup clip.mp4" in r.stdout
          and r.stdout.index(eng.PHOTO_RULES) < r.stdout.index(TR.VIDEO_RULES) < r.stdout.index("Their Footage videos (key, seconds, name):")
          and "notes.mp4" not in r.stdout, r.stdout[-900:])
    check("...the video rule says to choose by what they say and to ask when it can't tell (the ideas are theirs)",
          "Choose it by what they SAY" in TR.VIDEO_RULES and "ask them; never guess" in TR.VIDEO_RULES)

    def place(shots, *more):
        return run("place", SHORT, "--file", jfile({"shots": shots}), *more)

    # kept words now: 6-10 "It backs up your photos." and 12-15 "and it makes reels." (0-5 and 11 are cut)
    r = place([{"a": 6, "b": 10, "v": bkey, "from": 0.5, "spot": "pip"}, {"a": 13, "b": 15, "ns": [3, 4], "spot": "circle"}])
    now = TR.load(KIT)
    sh = eng.shots(now)
    check("place takes a Footage video by its key with a start point, beside photos; the record names the video by its file name",
          r.returncode == 0 and "Saved: 2 stretches, 2 photos and 1 video." in r.stdout and len(sh) == 2
          and sh[0] == {"a": 6, "b": 10, "ns": [], "v": "backup clip.mp4", "from": 0.5, "spot": "pip", "pos": None, "me": None}
          and sh[1]["ns"] == [3, 4] and sh[1]["spot"] == "circle" and now["claude_shots"] is True, r.stdout + r.stderr)
    stv = TR.state_for_page(KIT)["shots"][0]["v"]
    check("...the page is handed that video as {key, name}, the key the Footage list gives", stv.get("key") == bkey and stv.get("name") == "backup clip.mp4", stv)
    r = place([{"a": 6, "b": 10, "v": bkey, "from": 0.5, "spot": "pip"}, {"a": 13, "b": 15, "ns": [3, 4], "spot": "circle"}])
    check("the very same set sent again is already there: Saved, nothing asked", r.returncode == 0 and "Saved:" in r.stdout, r.stdout)
    r = place([{"a": 6, "b": 10, "v": "Backup Clip.mp4", "spot": "full"}])
    check("a different set stops: they already have photos placed (ask before replacing)", r.returncode == 2 and TR.THEIR_PHOTOS in r.stdout, r.stdout)
    r = place([{"a": 6, "b": 10, "v": "Backup Clip.mp4", "spot": "full"}], "--replace")
    sh = eng.shots(TR.load(KIT))
    check("...with --replace it is saved; a video may be named by its file name too (capitals or not), and starts at 0 when no start is given; what it replaced is kept",
          r.returncode == 0 and "Saved: 1 stretches, 0 photos and 1 video." in r.stdout and sh[0]["v"] == "backup clip.mp4" and sh[0]["from"] == 0.0
          and len(TR.load(KIT)["replaced"][-1]["shots"]) == 2, r.stdout + r.stderr)

    def stop(what, shots, line):
        r = place(shots, "--replace")
        check(f"place refused: {what}", r.returncode == 2 and ("STOP: " + line) in r.stdout and "Saved" not in r.stdout and eng.shots(TR.load(KIT)) == sh, r.stdout + r.stderr)

    stop("a video that is not in the Footage folder", [{"a": 6, "b": 10, "v": "nope.mp4", "spot": "pip"}], "6-10: 'nope.mp4' isn't a video in this shoot's Footage folder")
    stop("a key no video has", [{"a": 6, "b": 10, "v": "0123456789ab", "spot": "pip"}], "6-10: '0123456789ab' isn't a video in this shoot's Footage folder")
    stop("a file in Footage that is no video (it is never on the list)", [{"a": 6, "b": 10, "v": "notes.mp4", "spot": "pip"}], "6-10: 'notes.mp4' isn't a video in this shoot's Footage folder")
    stop("a start past the video's end", [{"a": 6, "b": 10, "v": bkey, "from": 3.0, "spot": "pip"}], "6-10: backup clip.mp4 is 3.0 s long, so it can't start at 3.0 s")
    stop("a start that is no number", [{"a": 6, "b": 10, "v": bkey, "from": "soon", "spot": "pip"}], '6-10: "from" is the second the video starts at')
    stop("a start before the video's start", [{"a": 6, "b": 10, "v": bkey, "from": -1, "spot": "pip"}], '6-10: "from" is the second the video starts at')
    # words 6-10 take 2.47 s on the reel (2.92 to 5.39); from 1.0 the 3-second video has 2.0 s left
    stop("a video too short for the words it covers, from where it starts",
         [{"a": 6, "b": 10, "v": bkey, "from": 1.0, "spot": "pip"}], "6-10: backup clip.mp4 has 2.0 s left from 1.0 s, and those words take 2.5 s. Start it earlier, cover fewer words, or use a longer video")
    stop("photos and a video on one stretch", [{"a": 6, "b": 10, "v": bkey, "ns": [2], "spot": "pip"}], "6-10: a stretch is photos or one video, not both")
    stop("a video on words that are all cut", [{"a": 0, "b": 4, "v": bkey, "spot": "pip"}], "0-4: every word there is cut, so the video would never show. Cover kept words only")
    stop("two stretches that share a word", [{"a": 6, "b": 10, "v": bkey, "spot": "pip"}, {"a": 10, "b": 14, "ns": [1], "spot": "pip"}],
         "10-14 isn't a range of word numbers that follows the one before it")
    stop("a video with no spot, or a spot that is none of the page's", [{"a": 6, "b": 10, "v": bkey, "spot": "behind"}], "6-10: each stretch needs a spot (pip, circle, full, center, corner)")
    stop("a video that is not a name at all", [{"a": 6, "b": 10, "v": 7, "spot": "pip"}], '6-10: "v" should be a video\'s key from the Footage list')
    r = place([{"a": 6, "b": 8, "v": bkey, "from": 1.0, "spot": "pip"}], "--replace")
    check("...the same video on fewer words fits (words 6-8 take 1.5 s; 2.0 s are left from 1.0)", r.returncode == 0 and eng.shots(TR.load(KIT))[0]["from"] == 1.0, r.stdout)
    src = (SCRIPTS / "talking_rec.py").read_text(encoding="utf-8")
    check("'place takes photos only' is gone from the code", "place takes photos only" not in src)
    check("no Footage video was changed, copied or moved by any of it",
          sorted(p.name for p in (KIT / "Footage").iterdir()) == ["backup clip.mp4", "notes.mp4", "reels clip.mp4"]
          and (KIT / "Footage" / "backup clip.mp4").read_bytes() == CLIP.read_bytes())

    print("\nthe circle in the record, and the face it is cut around (her v34, section 6)")
    TR.use_video(KIT, "talk.mp4")
    faces_file = KIT / ".kit" / "talking-faces.json"
    if MAC:
        placed = (json.loads(faces_file.read_text(encoding="utf-8")).get("videos") or {}).get("talk.mp4") if faces_file.is_file() else None
        check("`place` with a circle (above) already looked once: no face was found then (the pretend finder knew none), and that too is kept, so nothing is looked for on every save",
              bool(placed) and placed["key"] == key and placed["face"] is None and (placed["w"], placed["h"]) == (320, 180), placed)
    for f in (faces_file, faces_file.with_name("talking-faces.prev.json")):
        if f.exists():
            f.unlink()                                       # the test's own scratch record: start this part with nothing known
    base = rec()["rev"]
    page = "testpage1234"
    body = {"kit": SHOOT, "base": base, "page": page,
            "saved": {"shots": [{"a": 6, "b": 8, "ns": [2], "v": None, "from": 0, "spot": "circle", "pos": None, "me": {"x": 0.3, "y": 0.8, "w": 0.4}}]}}
    # the pretend face finder, by the stills' own names (video.stills numbers them): a face in the first two stills
    # (a second, smaller one beside it in still 2), none in the third
    FACES.write_text(json.dumps({"000001.jpg": {"w": 320, "h": 180, "faces": [[0.35, 0.25, 0.3, 0.2]]},
                                 "000002.jpg": {"w": 320, "h": 180, "faces": [[0.1, 0.1, 0.05, 0.05], [0.36, 0.26, 0.3, 0.2]]},
                                 "000003.jpg": {"w": 320, "h": 180, "faces": []}}), encoding="utf-8")
    code, ans = TR.save_from_page(KIT, body)
    sh = eng.shots(TR.load(KIT))
    check("the page's save takes the circle as a spot, with their own box for it (dragged and sized as the corner's)",
          code == 200 and sh[0]["spot"] == "circle" and sh[0]["me"] == {"x": 0.3, "y": 0.8, "w": 0.4}, (code, ans.get("words")))
    if MAC:
        got = json.loads(faces_file.read_text(encoding="utf-8")) if faces_file.is_file() else {}
        e = (got.get("videos") or {}).get("talk.mp4") or {}
        check("that first circle made the Assistant look for their face, once: three stills, the biggest face in each, the middle one of those kept "
              "in the kit's hidden folder by the video's key (a box as parts of the picture, never a picture)",
              e.get("key") == key and e.get("face") == [0.36, 0.26, 0.3, 0.2] and (e.get("w"), e.get("h")) == (320, 180) and set(e) == {"key", "face", "w", "h", "at"}, e)
        check("...the page's circle is the engine's own crop from that face, in the same answer as the save", ans["circle"] == eng.circle_crop([0.36, 0.26, 0.3, 0.2], 320, 180)
              and ans["circle"] != eng.circle_crop(None, 320, 180), ans.get("circle"))
        stamp = faces_file.stat().st_mtime_ns
        body2 = dict(body, base=TR._rev(rec()), saved={"shots": [dict(body["saved"]["shots"][0], me={"x": 0.4, "y": 0.8, "w": 0.4})]})
        TR.save_from_page(KIT, body2)
        check("...and never again for that video: a second save with a circle writes nothing there", faces_file.stat().st_mtime_ns == stamp)
        check("...the stills' scratch folder is gone", not list((STUDIO / "talking" / "work").glob("face-*")) if (STUDIO / "talking" / "work").is_dir() else True)
    else:
        check("on a PC there is no face finder and no still: the circle shows the sensible middle, and the save is taken all the same",
              ans["circle"] == eng.circle_crop(None, 1080, 1920), ans.get("circle"))
    # the look itself, with a face handed in (the kept answer is replaced by hand, as if the finder had found this one)
    d = {"v": 1, "videos": {"talk.mp4": {"key": key, "face": [0.35, 0.25, 0.3, 0.2], "w": 1080, "h": 1920, "at": 1}}}
    (KIT / ".kit").mkdir(exist_ok=True)
    faces_file.write_text(json.dumps(d), encoding="utf-8")
    check("with their face known the circle starts just above their head: the engine's crop (x 0.5, y 0.3578, s 0.6818)",
          TR.state_for_page(KIT)["circle"] == {"x": 0.5, "y": 0.3578, "s": 0.6818} and TR.look_for_face(KIT)["face"] == [0.35, 0.25, 0.3, 0.2])
    d["videos"]["talk.mp4"]["key"] = "000000000000"
    faces_file.write_text(json.dumps(d), encoding="utf-8")
    check("a face kept for the video as it WAS (another key: exported again) is not used", TR.face_known(KIT, "talk.mp4", key) is None)
    faces_file.write_text("{ this is not json", encoding="utf-8")
    check("a faces file nobody can read is no face, never an error: the sensible middle", TR.state_for_page(KIT)["circle"] == eng.circle_crop(None, 1080, 1920))
    faces_file.unlink()
    bad = dict(body, base=TR._rev(rec()), saved={"shots": [dict(body["saved"]["shots"][0], spot="oval")]})
    check("a spot that is none of the page's is still refused whole", TR.save_from_page(KIT, bad)[0] == 400)
    return TR, key


# ====================================================================================== CapCut
def qt_string(text):
    """A string as Qt's settings write one inside a variant map: its type (10), its length in bytes, UTF-16."""
    raw = text.encode("utf-16-be")
    return b"\x00\x00\x00\x0a" + len(raw).to_bytes(4, "big") + raw


def qt_escape(blob):
    """Bytes as a Qt .ini writes them: printable ASCII as it is, everything else as a backslash escape; a hex
    digit straight after a \\x escape is escaped too (Qt's own rule)."""
    out, after_hex = [], False
    for b in blob:
        ch = chr(b)
        if b == 0:
            out.append("\\0")
            after_hex = False
        elif 32 <= b < 127 and ch not in '\\"' and not (after_hex and ch in "0123456789abcdefABCDEF"):
            out.append(ch)
            after_hex = False
        else:
            out.append("\\x%x" % b)
            after_hex = True
    return "".join(out)


def mask_ini(store, sections):
    """A pretend CapCut settings file beside a pretend projects folder, in Qt's own format (as read on Dustin's
    Mac, Nov 30): one section a shape, its data a variant map."""
    ini = store.parent.parent / "Config" / "Modules" / "complex_video_mask.ini"
    ini.parent.mkdir(parents=True, exist_ok=True)
    text = ""
    for name, fields in sections.items():
        blob = b"\x00\x00\x00\x08" + len(fields).to_bytes(4, "big")
        for k, v in fields.items():
            raw = k.encode("utf-16-be")
            blob += len(raw).to_bytes(4, "big") + raw + qt_string(v)
        text += f"[{name}]\ndata=@Variant({qt_escape(blob)})\n\n"
    ini.write_text(text, encoding="utf-8")
    return ini


def capcut_part():
    print("\nthe circle in the CapCut project (written, never seen in CapCut)")
    import capcut
    parts = capcut.load_parts()
    store = TMP / "CapCut" / "User Data" / "Projects" / "com.lveditor.draft"
    store.mkdir(parents=True)
    cache = TMP / "CapCut" / "User Data" / "Cache" / "effect" / "1068046517" / "3ab1c4"
    check("no settings file beside the projects folder: CapCut names no Circle here", capcut.circle_mask_resource(store) is None)
    mask_ini(store, {"Brush": {"effectID": "1", "name": "Brush", "path": str(cache), "resourceID": "111"},
                     "Circle": {"effectID": "1068046517", "md5": "3ab1c4", "name": "Circle", "path": str(cache), "resourceID": "7374021188315517456"}})
    check("CapCut names a Circle but its folder is not on this computer: no mask (the square instead)", capcut.circle_mask_resource(store) is None)
    cache.mkdir(parents=True)
    res = capcut.circle_mask_resource(store)
    check("CapCut's own Circle is read from its settings (Qt's format): its resource id, its effect id and the folder it is kept in; the Brush's are not taken for it",
          res == {"resource_id": "7374021188315517456", "effect_id": "1068046517", "path": str(cache)}, res)
    listing = sorted(str(p.relative_to(TMP / "CapCut")) for p in (TMP / "CapCut").rglob("*"))
    capcut.circle_mask_resource(store)
    check("...only ever read: nothing under CapCut's folder is made or changed", sorted(str(p.relative_to(TMP / "CapCut")) for p in (TMP / "CapCut").rglob("*")) == listing)
    (store.parent.parent / "Config" / "Modules" / "complex_video_mask.ini").write_text("[Circle]\ndata=@Variant(garbage)\n", encoding="utf-8")
    check("a settings file that can't be understood: no mask, never an error", capcut.circle_mask_resource(store) is None)
    mask_ini(store, {"Circle": {"effectID": "1068046517", "name": "Circle", "path": str(cache), "resourceID": "7374021188315517456"}})
    res = capcut.circle_mask_resource(store)

    crop = {"x": 0.5, "y": 0.3578, "s": 0.6818}
    me = {"x": 0.3, "y": 0.8, "w": 0.4}

    def plan(spot="circle", **more):
        p = {"name": "t", "photos": [], "song": None, "hook": None, "files": [], "cover": None,
             "video": {"path": str(TMP / "talk.mp4"), "w": 1080, "h": 1920, "length": 10.0},
             "pieces": [{"from": 0.0, "to": 2.0, "speed": 1.0, "zoom": None, "sentence": 0, "at": 0.0, "dur": 2.0},
                        {"from": 3.0, "to": 5.0, "speed": 1.5, "zoom": None, "sentence": 1, "at": 2.0, "dur": 1.333}],
             "zooms": [], "captions": None, "cap_pos": None, "cap_size": 1.0,
             "shots": [{"at": 0.0, "dur": 3.333, "spot": spot, "pos": None, "me": me,
                        "photos": [{"path": str(TMP / "p.jpg"), "w": 1200, "h": 1500}]}]}
        p.update(more)
        return p

    d, _meta = capcut.build_talking(plan(circle=crop, circle_mask=res), parts, None)
    copies = d["tracks"][2]["segments"]
    masks = d["materials"]["common_mask"]
    # The circle is 0.4 of 1080 = 432 px across; the square it shows is 0.6818 x 1080 = 736.344 px of the video; a 9:16
    # video is fitted at 1 canvas px a pixel, so the copy's scale is 432/736.344 = 0.586683. The square's middle is
    # 0.3578 down the video: (0.3578-0.5) x 1920 x 0.586683 = -160.18 px from the copy's middle, so the copy's middle is
    # at y = 0.8 x 1920 + 160.18 = 1696.18 px -> CapCut's y = (960 - 1696.18)/960 = -0.766856; x = 0.3 x 1080 = 324 -> -0.4.
    check("with CapCut's Circle: three layers (the talk, the photo, the copies), one small copy per piece of the stretch, each with ONE mask of its own",
          len(d["tracks"]) == 3 and len(copies) == 2 and len(masks) == 2 and capcut.build_talking.circle == "mask"
          and all(sum(1 for m in masks if m["id"] in s["extra_material_refs"]) == 1 for s in copies), (len(d["tracks"]), len(copies), len(masks)))
    s0 = copies[0]
    check("...the copy is scaled so the square it shows is the circle's size, and moved so that square's middle is the circle's (worked by hand)",
          near(s0["clip"]["scale"]["x"], 0.586683, 2e-6) and near(s0["clip"]["transform"], {"x": -0.4, "y": -0.766856}, 2e-5), s0["clip"])
    m0 = masks[0]
    check("...the mask is CapCut's own Circle (its resource id, the folder it is kept in on this computer), placed on that square: "
          "centerY (0.5-0.3578) x 2 = 0.2844 up from the middle, 0.6818 of the width, 0.3835 of the height",
          m0["resource_type"] == "circle" and m0["type"] == "mask" and m0["resource_id"] == "7374021188315517456" and m0["path"] == capcut.native(str(cache))
          and near(m0["config"]["centerX"], 0.0) and near(m0["config"]["centerY"], 0.2844) and near(m0["config"]["width"], 0.6818)
          and near(m0["config"]["height"], 0.383513, 2e-6) and m0["config"]["aspectRatio"] == 1.0 and m0["config"]["feather"] == 0.0, m0)
    check("...the copy is muted, sits on its piece's frames and plays at its piece's speed, as the corner's copy does",
          all(s["volume"] == 0.0 for s in copies) and copies[1]["speed"] == 1.5
          and [s["target_timerange"] for s in copies] == [s["target_timerange"] for s in d["tracks"][0]["segments"]], copies[1]["speed"])
    check("...the mask's pattern was not changed by building (each project gets a copy)", capcut.CIRCLE_MASK["id"] == "" and capcut.CIRCLE_MASK["config"]["centerY"] == 0.0)

    d2, _ = capcut.build_talking(plan(circle=crop, circle_mask=None), parts, None)
    c2 = d2["tracks"][2]["segments"]
    check("CapCut names no Circle: the reel is still made, with the small square-cornered copy where the circle was (its width, its place), no mask anywhere, and it says so",
          capcut.build_talking.circle == "square" and d2["materials"]["common_mask"] == [] and len(c2) == 2
          and near(c2[0]["clip"]["scale"]["x"], 0.4) and near(c2[0]["clip"]["transform"], capcut.canvas_xy(0.3 * 1080, 0.8 * 1920)), c2[0]["clip"])
    was = capcut.CIRCLE_AS
    try:
        capcut.CIRCLE_AS = "square"
        d3, _ = capcut.build_talking(plan(circle=crop, circle_mask=res), parts, None)
        check("the switch: CIRCLE_AS = 'square' never writes a mask, whatever CapCut names, and never reads CapCut's settings",
              capcut.build_talking.circle == "square" and d3["materials"]["common_mask"] == [] and capcut.circle_mask_resource(store) is None)
    finally:
        capcut.CIRCLE_AS = was
    check("the switch is on 'mask' as shipped (the most likely form; nobody has seen it in CapCut)", capcut.CIRCLE_AS == "mask")
    d4, _ = capcut.build_talking(plan(circle_mask=res), parts, None)
    check("a circle with no crop handed over shows the sensible middle (the engine's own), still as a mask",
          capcut.build_talking.circle == "mask" and near(d4["materials"]["common_mask"][0]["config"]["width"], 1.0)
          and near(d4["materials"]["common_mask"][0]["config"]["centerY"], round((0.5 - T.CIRCLE_NO_FACE["y"]) * 2, 6)))
    d5, _ = capcut.build_talking(plan(spot="pip"), parts, None)
    d6, _ = capcut.build_talking(plan(spot="pip", circle=crop, circle_mask=res), parts, None)
    c5 = d5["tracks"][2]["segments"]
    check("'you in the corner' is exactly as it was: no mask, the copy at their box's width (0.4), and a circle's crop beside it changes nothing",
          capcut.build_talking.circle is None and d5["materials"]["common_mask"] == [] and d6["materials"]["common_mask"] == []
          and near(c5[0]["clip"]["scale"]["x"], 0.4) and c5[0]["clip"]["transform"] == d6["tracks"][2]["segments"][0]["clip"]["transform"]
          and [len(t["segments"]) for t in d5["tracks"]] == [len(t["segments"]) for t in d6["tracks"]])
    wide = plan(circle={"x": 0.5, "y": 0.5, "s": 0.5625}, circle_mask=res)
    wide["video"].update(w=1920, h=1080)
    d7, _ = capcut.build_talking(wide, parts, None)
    m7, s7 = d7["materials"]["common_mask"][0], d7["tracks"][2]["segments"][0]
    # a wide video is fitted at 1080/1920 = 0.5625 canvas px a pixel; its square is 1080 px = 607.5 canvas px at scale 1;
    # the circle is 432 px, so the scale is 432/607.5 = 0.711111
    check("a talking video held sideways: the circle shows its middle square (0.5625 of the width, all of the height), the copy scaled to fit it",
          near(m7["config"]["width"], 0.5625) and near(m7["config"]["height"], 1.0) and near(s7["clip"]["scale"]["x"], 0.711111, 2e-6), (m7["config"], s7["clip"]))
    check("the circle sits where capcut.ME_CIRCLE says before they move it: 50 px from the left and 60 px from the bottom, as her corner box",
          near((capcut.ME_CIRCLE["x"] - capcut.ME_CIRCLE["w"] / 2) * 1080, 50) and near(1920 - (capcut.ME_CIRCLE["y"] * 1920 + capcut.ME_CIRCLE["w"] * 1080 / 2), 60)
          and capcut.ME_CIRCLE["w"] == T.ME_CIRCLE_W)


# ====================================================================================== the maker, and the job
def maker_part(TR, key):
    print("\nMake it in CapCut with a circle (a pretend CapCut folder)")
    import talking_make
    import capcut
    store = TMP / "CapCut2" / "User Data" / "Projects" / "com.lveditor.draft"
    store.mkdir(parents=True)
    # a real small photo for the stretch (the kit's list names files that are not there)
    photos = KIT / "Photos"
    tiny = (b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xdb\x00C\x00" + bytes([8] * 64) +
            b"\xff\xc0\x00\x0b\x08\x00\x01\x00\x01\x01\x01\x11\x00\xff\xc4\x00\x14\x00\x01" + bytes(15) +
            b"\xff\xc4\x00\x14\x10\x01" + bytes(15) + b"\xff\xda\x00\x08\x01\x01\x00\x00?\x00\x7f\xff\xd9")
    rows = []
    for i in range(1, 9):
        f = photos / f"IMG_{i:04d}.jpg"
        f.write_bytes(tiny)
        rows.append({"n": i, "file": str(f), "w": 24, "h": 30, "way": "tall"})
    (KIT / ".kit" / "sheet.json").write_text(json.dumps({"folder": str(photos), "photos": rows}), encoding="utf-8")
    TR.save_place(KIT, {"shots": [{"a": 6, "b": 8, "ns": [2], "spot": "circle"}]}, replace=True)
    plan = talking_make.plan_for(KIT)
    check("the plan carries the circle's crop (the same answer the page draws) and leaves CapCut's Circle to be found by the folder it writes to",
          plan["circle"] == TR.circle_for(KIT, TR.load(KIT)) and plan["circle_mask"] is None and plan["shots"][0]["spot"] == "circle", plan.get("circle"))
    TR.save_place(KIT, {"shots": [{"a": 6, "b": 8, "ns": [2], "spot": "pip"}]}, replace=True)
    plan = talking_make.plan_for(KIT)
    check("a reel with no circle has neither key in its plan: its project is built exactly as before", "circle" not in plan and "circle_mask" not in plan)
    TR.save_place(KIT, {"shots": [{"a": 6, "b": 8, "ns": [2], "spot": "circle"}]}, replace=True)
    status = TMP / "make-status.json"
    r = subprocess.run([sys.executable, str(REEL / "talking_make.py"), "make", "--kit", str(KIT), "--store", str(store), "--ignore-open", "--status", str(status)],
                       capture_output=True, text=True, encoding="utf-8", env=ENV)
    st = json.loads(status.read_text(encoding="utf-8")) if status.is_file() else {}
    check("made with no Circle in that CapCut: ONE line, her made line and then, honestly, that the circle came in as a small square and how to make it a circle there",
          r.returncode == 0 and r.stdout.strip().endswith(talking_make.CIRCLE_SQUARE) and r.stdout.strip().startswith('Made "Assistant ohotos talking reel" in CapCut.')
          and len(r.stdout.strip().splitlines()) == 1 and st.get("circle") == "square" and st.get("ok") is True, r.stdout + r.stderr)
    cache = TMP / "CapCut2" / "User Data" / "Cache" / "effect" / "9" / "abc"
    cache.mkdir(parents=True)
    mask_ini(store, {"Circle": {"effectID": "9", "name": "Circle", "path": str(cache), "resourceID": "7374021188315517456"}})
    r = subprocess.run([sys.executable, str(REEL / "talking_make.py"), "make", "--kit", str(KIT), "--store", str(store), "--ignore-open", "--status", str(status)],
                       capture_output=True, text=True, encoding="utf-8", env=ENV)
    st = json.loads(status.read_text(encoding="utf-8"))
    draft = json.loads((store / st["project"] / capcut.draft_file_name()).read_text(encoding="utf-8")) if st.get("project") else {}
    check("made with CapCut's Circle there: her made line alone, a NEW project (talking reel 2), and the mask is in it",
          r.returncode == 0 and talking_make.CIRCLE_SQUARE not in r.stdout and st.get("circle") == "mask" and st["project"] == "Assistant ohotos talking reel 2"
          and len(draft.get("materials", {}).get("common_mask", [])) >= 1, r.stdout + r.stderr)
    check("no path of CapCut's or of theirs was printed", str(TMP) not in r.stdout)


def job_part(TR):
    print("\nthe job itself, with the pretend transcriber (a Mac)")
    if not MAC:
        return skip("the job that makes a script (a Mac only: a PC has no talking reels)")
    kit = make_kit("2026-11-30 Job test")
    (kit / "Talking").mkdir()
    shutil.copyfile(str(CLIP), str(kit / "Talking" / "said.mp4"))
    words = [{"w": w, "start": round(0.1 + i * 0.3, 3), "end": round(0.1 + i * 0.3 + 0.2, 3), "conf": 0.9}
             for i, w in enumerate("Testing testing. Um this this is it.".split())]
    PRETEND.write_text(json.dumps({"words": words, "ondevice": True}), encoding="utf-8")
    code, ans = TR.start(kit, "said.mp4")
    check("Edit my video starts the job", code == 200 and ans.get("ok") is True, (code, ans))
    end = time.time() + 120
    rec = {}
    while time.time() < end:
        TR.settle(kit)
        try:
            rec = json.loads((kit / ".kit" / "talking.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            rec = {}
        if rec.get("status") in ("ready", "problem") and not TR.job_running(kit):
            break
        time.sleep(0.3)
    entry = (json.loads((kit / ".kit" / "talking-words.json").read_text(encoding="utf-8")).get("videos") or {}).get("said.mp4") if (kit / ".kit" / "talking-words.json").is_file() else {}
    check("the script comes back READY and ALREADY CUT, with no line to copy and nobody asked: the warm-up, the filler word and the doubled word are out",
          rec.get("status") == "ready" and rec.get("cut") == [[0, 3]] and rec.get("claude_cut") == [[0, 3]] and rec.get("cut_by") == "rule"
          and rec.get("claude_why") == ["the warm-up", "filler words (1)", "words said twice (1)"], (rec.get("status"), rec.get("problem"), rec.get("cut"), rec.get("claude_why")))
    q = (entry or {}).get("quiet")
    check("...the job listened to the sound: the measure is kept with the words (the test clip is silent for its first half: one quiet stretch from 0) and the reel is tight",
          isinstance(q, list) and len(q) == 1 and q[0][0] == 0.0 and 1.0 < q[0][1] < 2.0 and entry.get("quiet_db") is not None and rec.get("tight") is True,
          entry and {k: entry.get(k) for k in ("quiet", "quiet_db")})
    st = TR.state_for_page(kit)
    check("...the page is told it is cut by rule and tight, and every cut word is still in the script to bring back",
          st["rec"]["cut_by"] == "rule" and st["tight"] is True and len(st["rec"]["words"]) == 7 and st["rec"]["cut"] == [[0, 3]], st["rec"].get("cut_by"))
    check("...no scratch sound of the job is left behind", not [p for p in (STUDIO / "talking" / "work").iterdir() if p.is_dir()] if (STUDIO / "talking" / "work").is_dir() else True)


def main():
    no_job = "--no-job" in sys.argv[1:]
    try:
        engine()
        sound_part()
        TR, key = record_part()
        capcut_part()
        maker_part(TR, key)
        if no_job:
            skip("the job itself: not asked for (--no-job)")
        else:
            job_part(TR)
    finally:
        check("the real Assistant folder on this computer is exactly as it was", real_listing() == REAL_BEFORE)
        if not fails:
            shutil.rmtree(str(TMP), ignore_errors=True)
        else:
            print(f"kept: {TMP}")
    print("\n" + ("ALL PASS" if not fails else f"{fails} FAILED") + (f" ({skips} skipped)" if skips else ""))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
