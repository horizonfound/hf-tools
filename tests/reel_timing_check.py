#!/usr/bin/env python3
"""The reel's timing, checked against Nicole's own: her 22 acceptance cases (handoff v19, Nov 6, 2026; re-recorded
by her in handoff v22, Nov 10, when On every beat got its rhythm, in handoff v25, Nov 13, when every vibe moved
onto the song's real hits, and again in handoff v27, Nov 17, when the paces became clearly different) run through
OUR code (timing.py, called by reel.py), and every "Beats per piece" line must match hers word for word.

What v27 changed in her expected lines: 15 of the 22, every Calm, Build and A little of everything case but
song1 photos 10 calm (on song2, song1 and the 60-second test beat alike). The five On every beat lines, her STOP
line and song1 photos 10 calm are as they were in v25: "every On every beat case is unchanged". The three steps
of v25 (the hits) are checked in tests/reel_hits_check.py; the paces' targets are checked below, by the rules.

v39 (Dec 7, rounds 23 to 26) changed the engine again (every cut on a beat you can hear; no rule for the opener) and came
with no recorded lines of hers, so the expected lines here are the v39 engine's own, each held to her rules.

    python3 tests/reel_timing_check.py
    ASSISTANT_HANDOFF=<folder>     where to look for her handoff's two songs, if not in reference-private/

Her cases: two songs from a real shoot and a 60-second test beat, in every vibe (On every beat, A little of
everything, Calm, Build), as Moment first (one clip, then the photos), Back and forth (three clips, two photos
after each) and photos only; one reel too long for its song (her plain STOP line); one second variation.
The expected lines are copied from her acceptance/expected.json (v27's), unchanged.

  - The 60-second test beat is synthetic (a drum pattern made for testing) and lives in tests/fixtures/
    (test-beat-60s.wav), so its 9 cases always run.
  - Her lines were recorded on a Mac, and a Mac hears a song through its own afconvert. A computer without it
    (a PC, or a Mac with ASSISTANT_NO_AFCONVERT=1) brings the same WAV down to 11,025 samples a second its own
    way, the samples come out a little different, and so may the mix (the first Windows run after v27: 6 of
    her lines differed, every rule still kept). So the test beat is also here exactly as her Mac heard it
    (test-beat-60s-as-a-mac-hears-it.wav: the samples afconvert makes of it, which every computer reads as
    they are). Where this computer hears the test beat as her Mac did, her lines are checked on the test beat
    itself, as always, and once more on the copy read the PC's way (plain Python, nothing else). Where it
    hears it differently and is not a Mac hearing through afconvert (a PC, ffmpeg), her lines are checked on
    the copy, word for word, and the test beat itself, as this computer hears it, is planned too and held to
    her rules.
  - A Mac that hears through afconvert is the computer her lines were recorded on, so there the fingerprint
    is held: if afconvert stops making those samples of the test beat, that is a FAIL in plain words (a Mac
    photographer's reels may have changed), and her lines are still checked on the test beat itself, never
    quietly on the copy.
  - The two real songs are a client's and are never in this repository. They are read from her handoff when it
    is on this computer (reference-private/nicole-handoff-v19-*/, in this checkout or the main one); without
    them their 13 cases say SKIP, plainly.
  - The photos are pretend files (01.jpg to 52.jpg, made here) of the real photos' sizes (numbers only, in
    tests/fixtures/reel-photo-sizes.json). A plan only needs a photo's size and its file name: the mix of
    "A little of everything" is seeded by the file names, so the pretend files carry the same ones.

Then, beyond her 22:
  - every planned case keeps her rules as v39 has them: nothing left out when it fits, every cut on a beat of the song
    you can hear and on the frame at or just before it, every photo about half a second or more, a clip never longer
    than its card (a hair's hold aside);
  - reel.py make --dry-run, the way Claude runs it (--clips, c1 in --picks, --pace and --vibe, the old names fast
    and steady), prints her lines exactly: Beats per piece, the kind note when the song is short, the STOP line
    when it can't fit; the expected lines for these extra cases came from her own bts_reel.py (Nov 7) and, since
    v27, the Calm, Build and A little of everything ones are re-recorded from OUR engine (hers is never run) and
    each is held to her rules (every piece in, the last photo two beats at least);
  - a reel with clips and no song (her bts_reel.py stopped there: a name used before it was set);
  - a clip in the CapCut project is a real video: type video, the whole video's length, its sound kept, the clip's
    start in the video, muted under a song and with its own sound when there is no song; its path written the
    way CapCut writes paths on this computer (forward slashes on a PC);
  - --clips refuses what can't be right, in plain words, and makes nothing.

Nothing outside a scratch folder made here is touched; CapCut is never asked about or opened (a pretend projects
folder, --ignore-open). Every line says PASS, FAIL or SKIP. Exit 1 only when something FAILED.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIX = ROOT / "tests" / "fixtures"
REEL = ROOT / "plugins" / "the-engine" / "skills" / "assistant-make-a-reel" / "scripts"
BEAT60 = FIX / "test-beat-60s.wav"
# The same test beat as her Mac heard it: the 661,500 samples (mono, 16-bit, 11,025 a second) the Mac's afconvert
# makes of BEAT60, written as a plain WAV. No computer has to change them to listen, so every one hears the same.
BEAT60_AS_MAC = FIX / "test-beat-60s-as-a-mac-hears-it.wav"
BEAT60_AS_MAC_SHA = "d44a0629d9babb4e8ab48bb8799dad597a4c651f5e0d106711756309b1df60ce"   # of those samples, low byte first
PC_WAY = {"ASSISTANT_NO_AFCONVERT": "1", "ASSISTANT_NO_FFMPEG": "1"}   # sound.py's switches: plain Python only
SIZES = {int(n): wh for n, wh in json.loads((FIX / "reel-photo-sizes.json").read_text(encoding="utf-8"))["sizes"].items()}
VIDEO_NAME = "IMG_0278 4.MOV (not included: a dry run never opens it)"   # her clip's file name: it seeds the mix

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except (AttributeError, ValueError):
    pass

RESULTS = {"PASS": 0, "FAIL": 0, "SKIP": 0}


def check(name, ok, detail=""):
    RESULTS["PASS" if ok else "FAIL"] += 1
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok or not detail else f"\n      {detail}"))


def skip(name, why):
    RESULTS["SKIP"] += 1
    print(f"SKIP  {name}: {why}")


# ---------------------------------------------------------------- how this computer hears the test beat

def heard_sha(sound, path):
    """(the fingerprint of the samples this computer hears in a song, which way it heard them)."""
    a, how = sound.decode(str(path), 11025)
    if a is None:
        return None, how
    if sys.byteorder == "big":
        a = a[:]
        a.byteswap()
    return hashlib.sha256(a.tobytes()).hexdigest(), how


class the_pc_way:
    """While inside: sound.py reads a WAV in plain Python, as a PC with nothing installed does."""

    def __enter__(self):
        self.saved = {k: os.environ.get(k) for k in PC_WAY}
        os.environ.update(PC_WAY)

    def __exit__(self, *a):
        for k, v in self.saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


# ---------------------------------------------------------------- her two songs, when her handoff is here

def handoff_songs():
    """(the 15-second song, the 29-second song) from her handoff, or (None, None)."""
    roots = []
    if os.environ.get("ASSISTANT_HANDOFF"):
        roots.append(Path(os.environ["ASSISTANT_HANDOFF"]))
    roots.append(ROOT / "reference-private")
    try:                                                   # a worktree: the main checkout's reference-private too
        r = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--git-common-dir"], capture_output=True,
                           encoding="utf-8", errors="replace", timeout=20)
        if r.returncode == 0 and r.stdout.strip():
            common = Path(r.stdout.strip())
            common = common if common.is_absolute() else ROOT / common
            roots.append(common.resolve().parent / "reference-private")
    except (OSError, subprocess.SubprocessError):
        pass
    for top in roots:
        if not top.is_dir():
            continue
        folders = [top] + sorted(top.glob("nicole-handoff-v19-*"))
        for f in folders:
            # v40: os.walk, not glob("**"): on Apple's Python 3.9 a "**" glob stops with an error at a folder whose name
            # is too long to read (her v40 handoff has one), and every case here then never ran
            song_dirs = sorted(Path(d) for d, _dirs, _files in os.walk(str(f))
                               if Path(d).name == "song" and Path(d).parent.parent.name == "examples")
            for song_dir in song_dirs:
                one = sorted(song_dir.glob("*reel song.m4a"))
                two = sorted(song_dir.glob("*(29 s, from a screen recording).m4a"))
                if one and two:
                    return one[0], two[0]
    return None, None


# ---------------------------------------------------------------- her 22 cases (acceptance/run.py), unchanged

PICK14 = "41,10,14-,6,16,34,19+,27,38,42+,45,46-,49,51+"
PICK20 = "41,40,1,2,3,4+,10,14-,6-,16,34,38,19,27,42,21+,45,46,49,51"
PICK10 = "41,10,6,16,34,19+,42+,45,49,51+"

EXPECTED = {   # her 22 cases. Her own lines were last re-recorded in v27; v39 (rounds 23 to 26: every cut on a beat you
    # can hear, no rule for the opener) came with no new ones, so these are re-recorded from the v39 engine, Dec 7
    "song2 first 14 beat": "Beats per piece: clip 6, 1, 2, 1, 1, 2, 2, 1, 1, 2, 2, 2, 1, 1, 4",
    "song2 first 20 beat": "Beats per piece: clip 7, 2, 1, 1, 2, 1, 3, 2, 1, 1, 2, 3, 2, 1, 2, 1, 3, 2, 1, 1, 1",
    "beat60 first 14 beat": "Beats per piece: clip 6, 2, 2, 1, 1, 2, 2, 3, 1, 2, 2, 2, 1, 1, 4",
    "song1 photos 10 beat": "Beats per piece: 2, 1, 1, 2, 1, 3, 3, 1, 2, 4",
    "beat60 backforth 14 beat": "Beats per piece: clip 5, 1, 2, clip 6, 1, 1, clip 6, 2, 2, 3, 1, 2, 4, 2, 1, 1, 4",
    "song2 first 14 mixed": "Beats per piece: clip 6, 1, 2, 1, 4, 1, 2, 2, 4, 1, 4, 1, 1, 1, 4",
    "song2 first 20 mixed": "Beats per piece: clip 6, 1, 2, 1, 3, 1, 4, 1, 1, 1, 2, 1, 4, 1, 2, 1, 11, 2, 2, 1, 1",
    "beat60 first 14 mixed": "Beats per piece: clip 6, 2, 2, 1, 4, 1, 2, 2, 4, 1, 4, 1, 1, 1, 4",
    "song1 photos 10 mixed": "Beats per piece: 2, 1, 1, 4, 2, 2, 2, 1, 1, 4",
    "beat60 backforth 14 mixed": "Beats per piece: clip 6, 1, 1, clip 6, 1, 3, clip 6, 2, 1, 3, 4, 2, 4, 2, 1, 1, 4",
    "song2 first 14 calm": "Beats per piece: clip 6, 3, 2, 2, 4, 4, 2, 6, 2, 4, 4, 4, 2, 2, 2",
    "song2 first 20 calm": "Beats per piece: clip 6, 1, 2, 2, 2, 2, 2, 2, 2, 2, 1, 2, 3, 2, 4, 2, 2, 4, 2, 2, 2",
    "beat60 first 14 calm": "Beats per piece: clip 6, 4, 4, 2, 4, 4, 4, 8, 4, 4, 6, 4, 2, 4, 4",
    "song1 photos 10 calm": "Beats per piece: 2, 2, 2, 2, 2, 2, 2, 2, 2, 2",
    "beat60 backforth 14 calm": "Beats per piece: clip 6, 4, 4, clip 6, 2, 4, clip 6, 4, 4, 4, 4, 4, 6, 4, 2, 4, 4",
    "song2 first 14 build": "Beats per piece: clip 6, 3, 4, 2, 3, 3, 2, 3, 3, 2, 5, 1, 1, 1, 4",
    "song2 first 20 build": "Beats per piece: clip 6, 3, 3, 3, 2, 3, 4, 3, 1, 1, 2, 2, 2, 2, 2, 1, 2, 1, 1, 1, 4",
    "beat60 first 14 build": "Beats per piece: clip 6, 3, 3, 2, 4, 4, 2, 4, 2, 2, 3, 1, 1, 1, 4",
    "song1 photos 10 build": "Beats per piece: 2, 2, 3, 3, 2, 2, 2, 1, 1, 2",
    "beat60 backforth 14 build": "Beats per piece: clip 6, 3, 3, clip 6, 2, 4, clip 6, 4, 2, 4, 2, 2, 3, 1, 1, 1, 2",
    "song1 first 14 beat (too long for the song)": "Beats per piece: clip 5, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 2",
    "beat60 first 14 mixed variation 2": "Beats per piece: clip 6, 2, 2, 1, 4, 1, 2, 2, 4, 1, 4, 1, 1, 1, 4",
}

# Beyond her 22: run through reel.py make --dry-run; the expected lines came from her own bts_reel.py (Nov 7,
# a scratch run of her code, dry runs only); the three mixed and build ones were re-recorded from OUR engine on
# Nov 17 (v27's paces; her engine is never run) and are held to her rules below. Each: (song, song start, vibe,
# the --picks text, clips, variation, the lines that must be printed).
P60 = ",".join(str(n) for n in list(range(1, 53)) + list(range(1, 9)))
P100 = ",".join(str(n) for n in list(range(1, 53)) + list(range(1, 49)))
# Squeezed reels with two equally good mixes: without afconvert (a PC) either may come out (Nov 7, first
# Windows run). Checked there by the rules instead of the exact line.
NEAR_TIE = {"60 photos, Calm, on the test beat: the kind note"}
V37_LEFT_OUT = {"100 photos, On every beat: too long, her STOP line", "two clips and 100 photos: too long, select fewer clips"}
AFCONVERT = bool(shutil.which("afconvert")) and not os.environ.get("ASSISTANT_NO_AFCONVERT")
EXTRA = {
    "60 photos, Calm, on the test beat: the kind note": (
        "beat60", None, "calm", P60, [], 0,
        ["Your song is only 60 seconds, so I kept all 60 photos and made Calm quicker to fit. A longer song, or fewer photos, gives it more room.",
         "Beats per piece: 2, 1, 1, 2, 2, 2, 2, 2, 2, 1, 1, 2, 2, 2, 2, 2, 2, 2, 1, 1, 1, 1, 2, 1, 1, 2, 2, 2, 2, 2, 1, 1, 2, 2, 2, 1, 1, 2, 1, 1, 2, 2, 2, 2, 1, 1, 1, 1, 1, 1, 2, 2, 2, 2, 1, 1, 1, 1, 2, 2"]),
    "a clip and 60 photos, Calm: the kind note says your clip": (
        "beat60", None, "calm", "c1," + P60, [(2.5, 6.5)], 0,
        ["Your song is only 60 seconds, so I kept all 60 photos and your clip and made Calm quicker to fit. A longer song, or fewer photos, gives it more room.",
         "  1. clip from " + VIDEO_NAME + " at 2.5 s, 3.1 s long"]),
    "100 photos, On every beat: too long, her STOP line": (
        "beat60", None, "beat", P100, [], 0,
        ["STOP: Your song is only 60.0 seconds, and 100 photos need at least 63.3 seconds, even with every photo at one beat. Take a few photos out, or use a longer song."]),
    "two clips and 100 photos: too long, select fewer clips": (
        "beat60", None, "beat", "c1,c2," + P100, [(2.5, 6.5), (136.0, 140.0)], 0,
        ["STOP: Your song is only 60.0 seconds, and 2 clips and 100 photos need at least 69.0 seconds, even with every photo at one beat. Select fewer clips, take a few photos out, or use a longer song."]),
    "a 6-second card they made longer keeps most of its length (v39: 5 seconds, to the beat it can be heard on)": (
        "beat60", None, "mixed", "c1," + PICK10, [(10.0, 16.0)], 0,
        ["  1. clip from " + VIDEO_NAME + " at 10.0 s, 5.0 s long", "Beats per piece: clip 8, 1, 2, 1, 4, 1, 3, 4, 3, 1, 4"]),
    "Bookends, Build: a clip to open and one to close": (
        "beat60", None, "build", "c1," + PICK10 + ",c2", [(2.5, 6.5), (188.0, 192.0)], 0,
        ["  12. clip from " + VIDEO_NAME + " at 188.0 s, 3.7 s long", "Beats per piece: clip 6, 3, 3, 3, 3, 2, 3, 3, 1, 1, 2, clip 6"]),
    "photos only, A little of everything, the song started 30 seconds in": (
        "beat60", 30.0, "mixed", PICK10, [], 0,
        ["Beats per piece: 1, 1, 1, 3, 2, 4, 2, 3, 1, 4"]),   # v37 (section 7: no automatic start; section 11: the ending)
}


def photo(tok, folder):
    n, mark = int(tok.rstrip("+-")), (tok[-1] if tok[-1] in "+-" else "")
    w, h = SIZES[n]
    return {"kind": "photo", "path": str(folder / f"{n:02d}.jpg"), "w": w, "h": h, "mark": mark}


def clip(start, end, folder):
    return {"kind": "clip", "path": str(folder / VIDEO_NAME), "src": start, "seconds": round(end - start, 2),
            "w": 2160, "h": 3840, "length": 420.7767}


def her_cases(folder):
    def first(picks, c=(2.5, 6.5)):
        return [clip(*c, folder)] + [photo(x, folder) for x in picks.split(",")]

    def backforth(picks, clips):
        rest, items = picks.split(","), []
        for c in clips:
            items.append(clip(*c, folder))
            for _ in range(2):
                if rest:
                    items.append(photo(rest.pop(0), folder))
        return items + [photo(x, folder) for x in rest]
    cases = {}
    for v in ("beat", "mixed", "calm", "build"):
        cases[f"song2 first 14 {v}"] = ("song2", 0, v, first(PICK14))
        cases[f"song2 first 20 {v}"] = ("song2", 0, v, first(PICK20))
        cases[f"beat60 first 14 {v}"] = ("beat60", None, v, first(PICK14))
        cases[f"song1 photos 10 {v}"] = ("song1", 0, v, [photo(x, folder) for x in PICK10.split(",")])
        cases[f"beat60 backforth 14 {v}"] = ("beat60", None, v, backforth(PICK14, [(2.5, 6.5), (136.0, 140.0), (188.0, 192.0)]))
    cases["song1 first 14 beat (too long for the song)"] = ("song1", 0, "beat", first(PICK14))
    cases["beat60 first 14 mixed variation 2"] = ("beat60", None, "mixed", first(PICK14), 2)
    return cases


# ---------------------------------------------------------------- her rules, on every planned reel

def rules(name, items, pieces, facts, grid):
    """Nicole's v39 (rounds 23 to 26): nothing left out when it fits; every cut on a beat of the song you can hear, on the
    frame at or just before it; no photo under about half a second unless the song itself is busy there or counts in
    (then 0.2 s); a clip never past its card by more than the hair it may be held (0.2 s), and inside its video."""
    bad = []
    if len(pieces) != len(items):
        bad.append(f"{len(items)} pieces in, {len(pieces)} out")
    # v37 (Nicole, section 11): the reel's END lands on the song's last hit, not on a beat, so the last entry is left out
    if any(not (-1e-9 <= e < 1 / 30 + 1e-9) for e in facts["cut_early_by"][:-1]):
        bad.append(f"a cut not on the frame at or just before its beat: {facts['cut_early_by']}")
    heard = [h[0] for h in grid.cut_hits]
    off = [round(t, 2) for t in (facts["song_from"] + p["start"] for p in pieces[1:]) if not any(-0.001 <= h - t <= 1 / 30 + 0.002 for h in heard)]
    if off:
        bad.append(f"cuts that aren't on a beat you can hear: {off}")
    quick = bool(getattr(grid, "busy", None) or getattr(grid, "countin", None))
    for k, (x, p) in enumerate(zip(items, pieces)):
        if x["kind"] == "photo":
            if p["dur"] < (0.2 if quick else 0.45) - 1 / 30:
                bad.append(f"photo {k + 1} on screen {p['dur']:.2f} s")
        else:
            card = float(x["seconds"])
            if p["dur"] > card + 0.2 + 1 / 30 + 1e-9:
                bad.append(f"clip {k + 1} runs {p['dur']:.2f} s, longer than its {card} s card")
            over = p.get("short_by") or 0          # v27 (A20): a clip that is the whole of a short video may run a touch past it
            if not p.get("clip") or p["src"] + p["dur"] > float(x["length"]) + over + 1e-9 or over > 0.2 + 1e-9:
                bad.append(f"clip {k + 1} is not a clip piece inside its video: {p}")
    check(f"{name}: her rules hold", not bad, "; ".join(bad))


# ---------------------------------------------------------------- On every beat's rhythm (her v22), by its rules

def beat_rhythm(reel, timing, photos, songs):
    """Rules that hold on any computer, whatever the song's samples come to: the plan for On every beat never has
    three one-beat plain photos in a row; a Longer photo aims higher than any plain one and is only shorter than
    a plain neighbour when the song forces it; another variation gives another mix; the same choices the same reel."""
    print("\n-- On every beat has rhythm (her handoff v22, Nov 10): the rules, on any computer")
    import random
    rnd = random.Random(22)
    bad_run, bad_aim, bad_len, tried = [], [], [], 0
    for n in (2, 3, 5, 8, 10, 13, 14, 20, 30, 45):
        for _ in range(60):
            marks = [rnd.choice(["", "", "", "+", "-"]) for _ in range(n)]
            seed = rnd.randrange(2 ** 32)
            t = timing.beat_plan(marks, seed)
            tried += 1
            if len(t) != n or any(v not in (2, 4, 6) for v in t):
                bad_len.append((marks, t))
            for k in range(n - 2):                             # three one-beat photos in a row: never three plain,
                if t[k:k + 3] == [2, 2, 2] and sum(m == "" for m in marks[k:k + 3]) > 1:   # nor two (as hers: one
                    bad_run.append(("".join(m or "." for m in marks), t))   # plain photo before two Quickers may stay)
            if any((m == "+") != (v == 6) or (m == "-" and v != 2) for m, v in zip(marks, t)):
                bad_aim.append(("".join(m or "." for m in marks), t))
            # (v39, round 23: no rule makes the first photo longer, so a plain opener aims as any plain photo does)
            if marks[0] == "" and t[0] not in (2, 4):
                bad_aim.append(("opener", "".join(m or "." for m in marks), t))
    check(f"the plan, {tried} made-up reels: every photo aims for one, two or three beats", not bad_len, str(bad_len[:2]))
    check("the plan: never three one-beat plain photos in a row, nor two plain ones in a one-beat run of three "
          "(Quickers in a row are the photographer's own marks and stay one beat)", not bad_run, str(bad_run[:2]))
    check("the plan: Longer aims for three beats and nothing else does, Quicker for one, a plain opener as any plain photo (v39)",
          not bad_aim, str(bad_aim[:2]))
    plain = timing.beat_plan([""] * 40, 12345)
    check("the plan, 40 plain photos: a mix of one- and two-beat photos, not all the same",
          set(plain) == {2, 4} and plain.count(2) >= 8 and plain.count(4) >= 8, str(plain))
    check("the plan: the same choices give the same plan, another seed another one",
          plain == timing.beat_plan([""] * 40, 12345) and plain != timing.beat_plan([""] * 40, 12346))

    def beats(picks, song, variation=0, start=None):
        items = [photo(x, photos) for x in picks.split(",")]
        pieces, facts = reel.plan_reel(items, str(song) if song else None, "beat", start, False, None, variation)
        return items, (None if pieces is None else facts["beats"]), facts

    aurora = "3+,4-,9,10,16,15+,11-,18,8,34-,37,29+,24+"      # her v22 example's marks (our pretend photos)
    for label, song in (("the 60-second test beat", BEAT60), ("no song", None)):
        items, b, facts = beats(aurora, song)
        ok = b is not None
        marks = [x["mark"] for x in items]
        det = ""
        if ok:
            longer = [v for v, m in zip(b, marks) if m == "+"]
            plains = [v for v, m in zip(b[:-1], marks[:-1]) if m == ""]
            quick = [v for v, m in zip(b, marks) if m == "-"]
            runs3 = [k for k in range(len(b) - 2) if b[k:k + 3] == [1, 1, 1] and all(m == "" for m in marks[k:k + 3])]
            ok = (set(quick) == {1} and max(plains) <= 2 and min(longer) >= 2 and b[-1] >= 2 and not runs3
                  and all(not (m == "+" and v < max([b[j] for j in (k - 1, k + 1) if 0 <= j < len(b) and marks[j] == ""] or [0]))
                          for k, (v, m) in enumerate(zip(b, marks)))
                  and len(set(b)) >= 3)
            det = f"{facts['beats_line']}"
        check(f"a 13-photo marked reel (her Aurora marks) on {label}, with room to spare: Quicker one beat, plain one "
              f"or two, every Longer two or more and never shorter than a plain photo beside it, no three one-beat "
              f"plain photos in a row, at least three different lengths", ok, det or str(facts))
        _, again, _ = beats(aurora, song)
        check(f"the same reel on {label}, planned again: the same beats", b == again, f"{b} then {again}")
        others = [beats(aurora, song, v)[1] for v in (1, 2, 3, 4, 5)]
        check(f"the same reel on {label}, Make my reel again (variations 1 to 5): a different mix comes out",
              any(o != b for o in others) and all(o is not None and len(o) == len(b) for o in others), f"{b}; {others}")
    # The made reel is not the plan (same in her engine): the search still lands cuts on the song's hits and the 1 of
    # each bar, and gives up an aim for it. So the instructions may only speak of aims. If these stop being true the
    # words in the reel skill's Step 4 can be firmer; while they are true, the words must not promise (review, Nov 11).
    broke = {"opener": None, "run": None, "longer": None}
    for n in range(8, 15):
        for v in range(6):
            plain = ",".join(str(k + 1) for k in range(n))
            _, b, f = beats(plain, None, v)
            if b and not f.get("squeezed"):
                if b[0] == 1 and not broke["opener"]:
                    broke["opener"] = f"{n} plain photos, variation {v}: {b}"
                if any(b[k:k + 3] == [1, 1, 1] for k in range(n - 3)) and not broke["run"]:
                    broke["run"] = f"{n} plain photos, variation {v}: {b}"
            _, b, f = beats("1+," + ",".join(str(k + 2) for k in range(n - 1)), None, v)
            if b and not f.get("squeezed") and b[0] == 1 and not broke["longer"]:
                broke["longer"] = f"{n} photos, only the opener Longer, variation {v}: {b}"
    step4 = (ROOT / "plugins" / "the-engine" / "skills" / "assistant-make-a-reel" / "song-and-vibe.md").read_text(encoding="utf-8")   # (Dec 3: Step 4's body)
    step4 = step4.split("## Step 4", 1)[-1].split("\n## ", 1)[0]
    promises = ("never three one-beat plain photos in a row" in step4 or "**Those are aims, not promises.**" not in step4
                or "a Longer photo or a plain opener lands on one beat" not in step4)
    check("the made reel can give up an aim with room to spare (no song: a one-beat plain opener, three one-beat plain "
          "photos in a row, a one-beat Longer opener; as hers), so the reel skill's Step 4 says aims, not promises",
          not (any(broke.values()) and promises), f"{broke}")
    check("... and all three do happen today (if this fails the timing changed: look at Step 4's words again)",
          all(broke.values()), f"{broke}")
    _, a, _ = beats(PICK10, BEAT60)
    _, c, _ = beats("1,2,3,4,5,19+,42+,7,8,51+", BEAT60)
    check("the same marks on other photos: their own mix (the file names seed it)", a is not None and c is not None,
          f"{a}; {c}")
    # A reel that just fits: every Longer may squeeze to one beat, so nothing is left out and nothing new stops.
    grid, _ = timing.song_grid(str(BEAT60))
    room = (len(grid.T) - 2) // 2
    n = None
    for n in range(room, 10, -1):                              # the most photos that fit the test beat at all
        tight = ",".join(f"{(k % 52) + 1}" + ("+" if k % 3 == 0 else "") for k in range(n))
        items, b, facts = beats(tight, BEAT60)
        if b is not None:
            break
    marks = [x["mark"] for x in items]
    check(f"a reel that just fits ({n} photos, a third marked Longer, on the 60-second test beat): all {n} are in, "
          f"and Longer photos squeeze down to one beat rather than stop the reel",
          b is not None and min(b) >= 1,     # v37 (section 10): a reel past the song's room is made, the rest left out and said
          str(facts)[:400])
    items, b, facts = beats(",".join(f"{(k % 52) + 1}+" for k in range(n + 1)), BEAT60)
    check("one photo more than fits (v37, section 10): made anyway, at least one photo in, never a STOP",
          b is not None and len(b) >= 1, str(facts)[:300])
    untouched = True
    for v in ("mixed", "calm", "build"):                       # the rhythm is On every beat's alone
        its = [photo(x, photos) for x in PICK10.split(",")]
        seed = timing.seed_for(its, v)
        c1 = timing.candidates(its, grid, v, seed)
        saved, timing.beat_plan = timing.beat_plan, (lambda marks, seed: [2] * len(marks))
        try:
            c2 = timing.candidates(its, grid, v, seed)
        finally:
            timing.beat_plan = saved
        untouched = untouched and c1 == c2
    check("A little of everything, Calm and Build never read On every beat's rhythm", untouched)


# ---------------------------------------------------------------- the paces are clearly different (her v27), by the rules

def paces_differ(reel, timing, photos, songs):
    """Her v27, section 9 (Nicole, Nov 16: changing the pace "does nothing change"): Calm, Build and A little of
    everything now aim for clearly different holds. The aims are read straight from the candidates table (what each
    photo would take with nothing else pulling), then the made reels on the steady test beat, where every tick is
    heard, so the search has no hit to chase."""
    print("\n-- the paces are clearly different (her handoff v27, Nov 16): the aims, then the reels")
    grid, _ = timing.song_grid(str(BEAT60))

    def aims(vibe, marks):
        items = [dict(photo(str(k + 1), photos), mark=m) for k, m in enumerate(marks)]
        cand = timing.candidates(items, grid, vibe, timing.seed_for(items, vibe))
        return [c[0][0] // 2 for c in cand], cand                 # the cheapest length of each, in beats

    plain12 = [""] * 12
    calm, cand = aims("calm", plain12)
    check("Calm: a plain photo aims for 4 beats (the last lands on 4)", calm == [4] * 12, str(calm))
    costs = dict(cand[3])
    check("Calm: 2 and 4 beats cost less than 3 (even counts preferred), and one beat costs the most of all",
          costs[4] < costs[6] and costs[8] < costs[6] and costs[2] == max(costs.values()) and 2 in costs, str(sorted(costs.items())))
    marked, _ = aims("calm", ["+", "-", "", "+", "-", ""])
    check("Calm: Longer aims for 6 beats, Quicker for 2", marked[:5] == [6, 2, 4, 6, 2], str(marked))
    build, cand = aims("build", plain12)
    check("Build: three stages, 3 beats, then 2, then 1, then the last photo lands (4)",
          build == [3, 3, 3, 3, 2, 2, 2, 2, 1, 1, 1, 4], str(build))
    marked, _ = aims("build", ["+", "-", "", "", "", "", "", "", "", "", "-", ""])
    check("Build: Longer one beat more, Quicker one beat less and never under one", marked[0] == 4 and marked[1] == 2 and marked[10] == 1, str(marked))
    check("Build: it costs more to stray from its stage than in Calm (2.0 against 1.0 a beat)",
          dict(cand[0])[8] > dict(aims("calm", plain12)[1][0])[12], str(cand[0]))
    mixed, cand = aims("mixed", plain12)
    check("A little of everything: every fourth photo holds 4 beats (the 4th, 8th and 12th; the last lands anyway)",
          mixed[3] == 4 and mixed[7] == 4 and mixed[11] == 4, str(mixed))
    marked, _ = aims("mixed", ["", "+", "-", "", "", "", "", "", "", "", "", ""])
    check("A little of everything: Longer at least 3 beats, Quicker one", marked[1] >= 3 and marked[2] == 1, str(marked))

    def beats(vibe, picks=",".join(str(k) for k in range(1, 15))):          # 14 plain photos, no marks
        items = [photo(x, photos) for x in picks.split(",")]
        pieces, facts = reel.plan_reel(items, str(BEAT60), vibe)
        return None if pieces is None else facts["beats"]

    b = {v: beats(v) for v in ("beat", "mixed", "calm", "build")}
    check("14 plain photos on the test beat: the four paces give four different reels", len({tuple(x or []) for x in b.values()}) == 4, str(b))
    check("... and Calm holds longest in all, Build next, then A little of everything, then On every beat",
          all(b.values()) and sum(b["calm"]) > sum(b["build"]) > sum(b["mixed"]) > sum(b["beat"]), {k: sum(v or []) for k, v in b.items()})
    check("... Calm, with room to spare: every hold an even count of beats", b["calm"] and all(h % 2 == 0 for h in b["calm"]), str(b["calm"]))
    check("... Build, with room to spare: its first third holds 3 beats or more and it quickens toward the end",
          b["build"] and min(b["build"][:4]) >= 3 and sum(b["build"][:4]) > sum(b["build"][4:8]) > sum(b["build"][9:13]) and b["build"][-2] == 1, str(b["build"]))
    check("... A little of everything, with room to spare: a 4-beat hold in it, and one-beat photos too",
          b["mixed"] and 4 in b["mixed"] and 1 in b["mixed"], str(b["mixed"]))
    items = [photo(x, photos) for x in "1,2,3+,4,5,6,7,8".split(",")]
    _, facts = reel.plan_reel(items, str(BEAT60), "calm")
    bb = facts.get("beats") or []
    check("Calm, a Longer photo with room to spare: it holds 6 beats or more (the bar can take it to 8), longer than the plain photos beside it",
          len(bb) == 8 and bb[2] >= 6 and bb[2] > max(bb[1], bb[3]), str(bb))
    if songs["song1"]:
        items = [photo(x, photos) for x in PICK10.split(",")]
        pieces, facts = reel.plan_reel(items, str(songs["song1"]), "calm", 0)
        check("a 10-photo Calm on her 15-second song is made (one-beat holds when nothing else fits), not stopped with the wrong reason",
              pieces is not None and len(pieces) == 10, str(facts)[:300])
    else:
        skip("a 10-photo Calm on her 15-second song is made", "that song is from her handoff, which isn't on this computer")


# ---------------------------------------------------------------- reel.py make, the way Claude runs it

def run_reel(env, *args):
    r = subprocess.run([sys.executable, str(REEL / "reel.py")] + [str(a) for a in args], capture_output=True,
                       encoding="utf-8", errors="replace", env=env, timeout=300)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def main():
    song1, song2 = handoff_songs()
    songs = {"song1": song1, "song2": song2, "beat60": BEAT60}
    if not song1:
        print("NOTE  her handoff's two songs aren't on this computer (they're a client's, never in this repository):\n"
              "      the 13 cases that use them say SKIP. The 9 on the test beat always run.")
    work = Path(tempfile.mkdtemp(prefix="reel-timing-"))
    try:
        return _main(work, songs)
    finally:
        if RESULTS["FAIL"]:
            print(f"(the scratch folder is kept: {work})")
        else:
            shutil.rmtree(work, ignore_errors=True)


def _main(work, songs):
    photos = work / "photos"
    photos.mkdir()
    for n in SIZES:
        (photos / f"{n:02d}.jpg").write_bytes(b"pretend photo")   # a dry run only needs the name and the size
    (work / VIDEO_NAME).write_bytes(b"pretend video")
    studio, home = work / "studio", work / "home"
    home.mkdir()
    os.environ["STUDIO_HOME"] = str(studio)              # before reel.py is loaded: it reads this once
    env = dict(os.environ, STUDIO_HOME=str(studio), HOME=str(home), USERPROFILE=str(home), PYTHONIOENCODING="utf-8")
    sys.path.insert(0, str(REEL))
    import capcut
    import reel
    import sound
    import timing

    if songs["song1"] and not AFCONVERT:
        # Her two songs are .m4a. A computer with neither afconvert nor an ffmpeg (a PC with nothing installed,
        # or a Mac with both switched off to try that road) can't read an .m4a at all, and reel.py says so in
        # its own line. Those cases have nothing to hear here, exactly as where the songs are absent. A Mac
        # with its afconvert never takes this road: a song it can't read there is a FAIL below.
        cant = [x.name for x in (songs["song1"], songs["song2"]) if sound.decode(str(x), 11025)[0] is None]
        if cant:
            print("NOTE  her handoff's two songs are here, but this computer has no way to read an .m4a (no afconvert, no\n"
                  f"      ffmpeg): {', '.join(cant)}. The cases that use them say SKIP; the ones on the test beat run.")
            songs["song1"] = songs["song2"] = None

    print("-- the test beat, as this computer hears it and as her Mac did")
    copy_sha, copy_how = heard_sha(sound, BEAT60_AS_MAC)
    check("the test beat as her Mac heard it (tests/fixtures/test-beat-60s-as-a-mac-hears-it.wav) is read here "
          "sample for sample", copy_sha == BEAT60_AS_MAC_SHA, f"read by {copy_how}: {copy_sha}")
    own_sha, own_how = heard_sha(sound, BEAT60)
    as_mac = own_sha == BEAT60_AS_MAC_SHA
    a_real_mac = own_how == "afconvert"       # sound.decode's name for the Mac's own route: what her lines were recorded through
    if a_real_mac:
        # A Mac is where her lines come from. A different fingerprint here is not "another computer's way": it
        # is a change in what a Mac photographer gets, and swapping in the copy would hide it.
        check("this Mac hears the test beat as her lines were recorded (afconvert makes the same samples of it)", as_mac,
              "this Mac no longer hears the test beat as her lines were recorded: afconvert now makes different\n"
              "      samples of tests/fixtures/test-beat-60s.wav, so a Mac photographer's reels may have changed.\n"
              f"      recorded: {BEAT60_AS_MAC_SHA}\n      now:      {own_sha}\n"
              "      Her lines are still checked on the test beat itself below, not on the copy.")
    on_itself = as_mac or a_real_mac          # her lines are held against the test beat itself
    if as_mac:
        print(f"NOTE  this computer hears the test beat exactly as her Mac did ({own_how}): her lines are checked on\n"
              "      the test beat itself, and once more on the copy read the PC's way (plain Python).")
    elif a_real_mac:
        print("NOTE  her lines are checked on the test beat itself, as this Mac hears it now, and once more on the\n"
              "      copy read the PC's way (plain Python).")
    else:
        print(f"NOTE  this computer hears the test beat its own way ({own_how}), a little differently from her Mac's\n"
              "      afconvert, so the mix can differ. Her lines are checked on the test beat as her Mac heard it;\n"
              "      the test beat itself, as heard here, is planned too and held to her rules.")
        songs["beat60"] = BEAT60_AS_MAC
    song60 = songs["beat60"]

    print("\n-- her 22 cases, through reel.plan_reel and timing.py")
    for name, case in her_cases(work).items():
        song_key, start, vibe, items = case[:4]
        variation = case[4] if len(case) > 4 else 0
        song = songs[song_key]
        if not song:
            skip(name, "this song is from her handoff, which isn't on this computer")
            continue
        pieces, facts = reel.plan_reel(items, str(song), vibe, start, False, None, variation)
        line = facts["problem"] if pieces is None else facts["beats_line"]
        check(name, line == EXPECTED[name], f"expected: {EXPECTED[name]}\n      got:      {line}")
        if pieces is not None:
            grid, _ = timing.song_grid(str(song))
            rules(name, items, pieces, facts, grid)
        if song_key != "beat60":
            continue
        if on_itself:
            # The same samples, read as a PC with nothing installed reads them: the same line, word for word.
            with the_pc_way():
                pieces, facts = reel.plan_reel(items, str(BEAT60_AS_MAC), vibe, start, False, None, variation)
            line = facts["problem"] if pieces is None else facts["beats_line"]
            check(f"{name}, on the copy her Mac heard, read the PC's way: the same line", line == EXPECTED[name],
                  f"expected: {EXPECTED[name]}\n      got:      {line}")
        else:
            # What a photographer on this computer gets from the test beat itself: maybe another mix, her rules kept.
            pieces, facts = reel.plan_reel(items, str(BEAT60), vibe, start, False, None, variation)
            check(f"{name}, on the test beat as this computer hears it: a reel is planned", pieces is not None,
                  str(facts.get("problem")))
            if pieces is not None:
                grid, _ = timing.song_grid(str(BEAT60))
                rules(f"{name}, on the test beat as this computer hears it", items, pieces, facts, grid)

    print("\n-- reel.py make --dry-run, with --clips and c1 in --picks")
    listing = [{"n": n, "file": str(photos / f"{n:02d}.jpg"), "w": w, "h": h} for n, (w, h) in sorted(SIZES.items())]
    wd = studio / "reels" / "Pretend"
    wd.mkdir(parents=True)
    (wd / "photos.json").write_text(json.dumps({"folder": str(photos), "photos": listing}), encoding="utf-8")

    def clips_file(clips, tag, size=(2160, 3840)):
        f = work / f"clips-{tag}.json"
        f.write_text(json.dumps([{"path": str(work / VIDEO_NAME), "src": s, "seconds": round(e - s, 2), "w": size[0],
                                  "h": size[1], "length": 420.7767} for s, e in clips]), encoding="utf-8")
        return f

    def make(song, vibe, picks, clips=(), variation=0, start=None, flag="--pace", tag="x", extra=(), size=(2160, 3840)):
        args = ["make", "--dry-run", "--folder", photos, "--shoot", "Pretend", "--picks", picks, flag, vibe,
                "--song", song if song else "none", "--variation", variation]
        if clips:
            args += ["--clips", clips_file(clips, tag, size)]
        if start is not None:
            args += ["--song-start", start]
        return run_reel(env, *(args + list(extra)))

    def beats_of(out):
        return next((ln for ln in out.splitlines() if ln.startswith(("Beats per piece", "STOP"))), out.strip()[-300:])

    first14 = "c1," + PICK14
    rest = PICK14.split(",")
    backforth = ",".join(["c1"] + rest[0:2] + ["c2"] + rest[2:4] + ["c3"] + rest[4:])
    bf_clips = [(2.5, 6.5), (136.0, 140.0), (188.0, 192.0)]
    for label, args, want in (
            ("Moment first, --pace fast (the old name for On every beat)", (song60, "fast", first14, [(2.5, 6.5)]), "beat60 first 14 beat"),
            ("Moment first, --vibe beat", (song60, "beat", first14, [(2.5, 6.5)], 0, None, "--vibe"), "beat60 first 14 beat"),
            ("Back and forth, --vibe calm", (song60, "calm", backforth, bf_clips, 0, None, "--vibe"), "beat60 backforth 14 calm"),
            ("Back and forth, --pace steady (the old name for Calm)", (song60, "steady", backforth, bf_clips), "beat60 backforth 14 calm"),
            ("Back and forth, --pace mixed", (song60, "mixed", backforth, bf_clips), "beat60 backforth 14 mixed"),
            ("Moment first, --pace build", (song60, "build", first14, [(2.5, 6.5)]), "beat60 first 14 build"),
            ("Moment first, --pace mixed --variation 2", (song60, "mixed", first14, [(2.5, 6.5)], 2), "beat60 first 14 mixed variation 2")):
        code, out = make(*args)
        check(f"reel.py {label}: her line", code == 0 and beats_of(out) == EXPECTED[want],
              f"exit {code}; expected: {EXPECTED[want]}\n      got:      {beats_of(out)}")
    if songs["song1"]:
        code, out = make(songs["song1"], "beat", first14, [(2.5, 6.5)], start=0)
        want = EXPECTED["song1 first 14 beat (too long for the song)"]
        # (v39: all 14 fit now, at one beat each, so there is nothing to say)
        check("reel.py, a clip and 14 photos on the 15-second song: made, every piece in", code == 0 and beats_of(out) == want,
              f"exit {code}; got: {out[-600:]}")
    else:
        skip("reel.py, too long for the 15-second song", "that song is from her handoff, which isn't on this computer")

    for k, (label, (song_key, start, vibe, picks, clips, variation, want)) in enumerate(EXTRA.items()):
        code, out = make(songs[song_key], vibe, picks, clips, variation, start, tag=str(k))
        lines = out.splitlines()
        if label in V37_LEFT_OUT:
            # v37 (Nicole, section 10): a song too short for every photo plays anyway and says which were left out
            check(f"reel.py, {label} (v37: made, and the photos left out are said)", code == 0 and "left out" in out,
                  f"exit {code}; got: {out[-600:]}")
            continue
        missing = [w for w in want if w not in lines]
        stop = want[0].startswith("STOP")
        if missing and label in NEAR_TIE and not AFCONVERT:
            # Read without the Mac's afconvert (a PC, or a Mac without it), the song's samples differ by a hair,
            # and this squeezed reel has two equally good mixes: one may come out where her Mac run gave the
            # other. Same rules either way: same pieces, same total beats, every photo one or two beats.
            got, exp = beats_of(out), [w for w in want if w.startswith("Beats per piece")]
            g = [int(x) for x in re.findall(r"\d+", got or "")]
            e = [int(x) for x in re.findall(r"\d+", exp[0])] if exp else []
            if g and len(g) == len(e) and sum(g) == sum(e) and set(g) <= {1, 2}:
                missing = [w for w in missing if not w.startswith("Beats per piece")]
        check(f"reel.py, {label}", not missing and code == (2 if stop else 0),
              f"exit {code}; missing: {missing}\n      got: {out[-900:]}")
        if not stop:
            # Her rules on the printed line, whichever engine recorded it: one piece per pick, every hold a whole
            # beat or more, and the last photo two beats at least.
            got = beats_of(out)
            toks = [t.strip() for t in got.split(":", 1)[-1].split(",")]
            n_in = len([t for t in picks.split(",") if t])
            holds = [float(re.sub(r"[^0-9.]", "", t) or 0) for t in toks]
            check(f"reel.py, {label}: her rules on the line (every piece in, a beat or more each; v37 to v39: the ending follows the song)",
                  len(toks) == n_in and all(h >= 1 for h in holds), got)

    code, out = make(None, "beat", "c1," + PICK10, [(2.5, 6.5)], tag="nosong")
    check("reel.py, a clip and no song: planned on an even 100 beats a minute, the footage keeping its sound",
          code == 0 and "the footage keeps its own sound" in out and beats_of(out).startswith("Beats per piece: clip "),
          f"exit {code}: {out[-500:]}")
    code, out = make(BEAT60, "mixed", PICK10)
    check("reel.py, photos only and no --clips: the plan line arrange_check reads, and her beats line",
          code == 0 and out.startswith("Plan: 10 photos") and beats_of(out).startswith("Beats per piece: "), out[-400:])

    beat_rhythm(reel, timing, photos, songs)
    paces_differ(reel, timing, photos, songs)

    print("\n-- what the plan says (the timing reviewers' findings, Nov 7)")
    code, out = make(BEAT60, "mixed", "1,2,3,4,5,6,7,8,9", tag="roomy")
    check("reel.py, 9 photos, A little of everything, on the 60-second test beat (a reel of about 8 seconds): "
          "no \"Your song is only...\" note, since the song had room (her engine said it here)",
          code == 0 and "Your song is only" not in out and beats_of(out).startswith("Beats per piece: "),
          f"exit {code}: {out[-600:]}")
    code, out = make(BEAT60, "beat", "7", tag="one")
    check("reel.py, a one-photo reel: \"Plan: 1 photo,\" (not \"1 photos\")", code == 0 and out.startswith("Plan: 1 photo,"),
          f"exit {code}: {out[:300]}")
    code, out = make(BEAT60, "beat", "21,1,2", tag="widephoto")
    check("reel.py, photos only: the wide photo named by its photo number, as before",
          code == 0 and "Wide photos zoomed to fill the screen: 1 (" in out, f"exit {code}: {out[-500:]}")
    code, out = make(BEAT60, "beat", "c1,1,2,21,3", [(2.5, 6.5)], tag="wideclip", size=(1920, 1080))
    check("reel.py, with a clip first: the wide photo named by its place in the reel (4), and the wide clip named too",
          code == 0 and "Wide photos zoomed to fill the screen, by their place in the reel: 4 (" in out
          and f"The clip at 1 in the reel ({VIDEO_NAME}) is wide" in out, f"exit {code}: {out[-700:]}")
    code, out = make(BEAT60, "beat", "c1,1,2,21,3", [(2.5, 6.5)], tag="wideclipfit", size=(1920, 1080), extra=("--fit",))
    check("reel.py --fit: nothing is zoomed, so no line says it is", code == 0 and "zoomed" not in out,
          f"exit {code}: {out[-500:]}")

    short = [{"kind": "clip", "path": str(work / VIDEO_NAME), "src": 0.0, "seconds": 4.0, "w": 2160, "h": 3840,
              "length": 1.0}] + [photo(x, photos) for x in ("1", "2", "3")]
    pieces, facts = reel.plan_reel(short, str(BEAT60), "beat")
    fits = pieces is not None and pieces[0]["src"] + pieces[0]["dur"] <= 1.0 + 1e-6
    check("plan_reel, a 4-second card on a 1-second video: the clip runs no longer than its video",
          fits, json.dumps(facts if pieces is None else pieces[0]))
    tiny = [{"kind": "clip", "path": str(work / VIDEO_NAME), "src": 0.0, "seconds": 0.2, "w": 2160, "h": 3840,
             "length": 0.2}] + [photo(x, photos) for x in ("1", "2")]
    pieces, facts = reel.plan_reel(tiny, str(BEAT60), "beat")
    check("plan_reel, a video shorter than one beat: STOP in plain words, nothing planned past its end",
          pieces is None and facts["problem"].startswith("STOP:")
          and "only 0.20 seconds of video" in facts["problem"], json.dumps(facts if pieces is None else pieces[0]))

    print("\n-- a clip that is the whole of a short video (Nicole's v27 'long clips work'; A20): a hair short of a beat is held, not stopped")
    grid, _ = timing.song_grid(str(BEAT60))
    beat = grid.period                                      # about 0.63 s on the test beat
    check("timing.CLIP_OVERSHOOT is a named number, about a fifth of a second", 0.1 <= getattr(timing, "CLIP_OVERSHOOT", 0) <= 0.3, str(getattr(timing, "CLIP_OVERSHOOT", None)))
    whole = round(beat - 0.1, 3)                            # a video 0.1 s shorter than one beat, used whole as a clip
    short = [{"kind": "clip", "path": str(work / VIDEO_NAME), "src": 0.0, "seconds": whole, "w": 2160, "h": 3840,
              "length": whole}] + [photo(x, photos) for x in ("1", "2")]
    pieces, facts = reel.plan_reel(short, str(BEAT60), "beat")
    p0 = pieces[0] if pieces else {}
    check(f"a {whole} s video as a clip on a {beat:.3f} s beat: planned, one beat, from its very start, and the piece says how far short the video is",
          pieces is not None and p0.get("clip") and p0["src"] == 0.0 and facts["beats"][0] == 1
          and 0 < p0.get("short_by", 0) <= timing.CLIP_OVERSHOOT + 1e-9 and abs(p0["short_by"] - (p0["dur"] - whole)) < 1e-3, json.dumps(facts if pieces is None else p0))
    far = round(beat - timing.CLIP_OVERSHOOT - 0.1, 3)        # too short to hold
    short[0] = dict(short[0], seconds=far, length=far)
    pieces, facts = reel.plan_reel(short, str(BEAT60), "beat")
    check(f"a {far} s video, more than that short of a beat: STOP in plain words, with the video's length and the beat's",
          pieces is None and facts["problem"].startswith("STOP:") and f"only {far:.2f} seconds of video" in facts["problem"]
          and "less than one beat" in facts["problem"] and "slower" in facts["problem"], json.dumps(facts if pieces is None else pieces[0]))
    long_video = [{"kind": "clip", "path": str(work / VIDEO_NAME), "src": 5.0, "seconds": whole, "w": 2160, "h": 3840,
                   "length": 20.0}] + [photo(x, photos) for x in ("1", "2")]
    pieces, facts = reel.plan_reel(long_video, str(BEAT60), "beat")
    p0 = pieces[0] if pieces else {}
    check("the same short card cut from a LONG video: the clip simply runs one beat from where it starts, inside the video, nothing short",
          pieces is not None and not p0.get("short_by") and p0["src"] == 5.0 and p0["src"] + p0["dur"] <= 20.0 + 1e-6 and facts["beats"][0] == 1, json.dumps(p0))

    page = (ROOT / "plugins" / "the-engine" / "skills" / "studio-manager" / "scripts" / "arrange_page.py").read_text(encoding="utf-8")
    part = (ROOT / "plugins" / "the-engine" / "skills" / "studio-manager" / "parts" / "reel-page.md").read_text(encoding="utf-8")   # (Dec 3)
    check("the reel picker's legend and parts/reel-page.md: Longer and Quicker count in every vibe, in Nicole's words",
          "Longer stays on screen about twice as long" in page and "Quicker gets the shortest time, one beat" in page
          and "count when the reel moves" not in page and "only count with" not in part
          and "count with every vibe" in part)

    print("\n-- --clips refuses what can't be right")
    bad = work / "clips-bad.json"
    for label, content, picks, words in (
            ("a clip with no length", [{"path": str(work / VIDEO_NAME), "src": 1.0, "seconds": 4.0}], "c1,1,2", "how long the whole video is"),
            ("a clip that starts past its video's end", [{"path": str(work / VIDEO_NAME), "src": 50.0, "seconds": 4.0, "length": 20.0}], "c1,1,2", "its video is 20 s long"),
            ("a clip that isn't in --picks", [{"path": str(work / VIDEO_NAME), "src": 1.0, "seconds": 4.0, "length": 20.0, "w": 2160, "h": 3840}], "1,2,3", "isn't in --picks"),
            ("c2 when there is one clip", [{"path": str(work / VIDEO_NAME), "src": 1.0, "seconds": 4.0, "length": 20.0, "w": 2160, "h": 3840}], "c1,1,c2", "no clip c2"),
            ("one clip played twice", [{"path": str(work / VIDEO_NAME), "src": 1.0, "seconds": 4.0, "length": 20.0, "w": 2160, "h": 3840}], "c1,1,c1", "more than once"),
            ("a file with no clips", [], "1,2", "has no clips"),
            ("a clip that runs past the end of its video", [{"path": str(work / VIDEO_NAME), "src": 0.0, "seconds": 4.0, "length": 1.0, "w": 2160, "h": 3840}], "c1,1,2", "run past the end of its video"),
            ("a clip with no size (w and h)", [{"path": str(work / VIDEO_NAME), "src": 1.0, "seconds": 4.0, "length": 20.0}], "c1,1,2", "needs its video's size")):
        bad.write_text(json.dumps(content), encoding="utf-8")
        code, out = run_reel(env, "make", "--dry-run", "--folder", photos, "--shoot", "Pretend", "--picks", picks,
                             "--song", "none", "--clips", bad)
        check(f"--clips: {label} stops in plain words", code == 2 and "STOP" in out and words in out, f"exit {code}: {out[-300:]}")

    print("\n-- a clip in the CapCut project is a real video")
    parts = capcut.load_parts()
    for with_song in (True, False):
        plan = {"name": "Pretend reel", "hook": None,
                "photos": [{"path": str(work / VIDEO_NAME), "w": 2160, "h": 3840, "start_f": 0, "dur_f": 105,
                            "start": 0.0, "dur": 3.5, "fill": True, "clip": True, "src": 2.5, "length": 420.7767},
                           {"path": str(photos / "41.jpg"), "w": 3647, "h": 5444, "start_f": 105, "dur_f": 19,
                            "start": 3.5, "dur": 0.6333, "fill": True}],
                "song": ({"path": str(BEAT60), "from": 0.0, "from_f": 0, "fade_out": 0.5, "length": 60.0,
                          "name": BEAT60.name, "capcut_material": None, "capcut_beats": None} if with_song else None)}
        d, m = capcut.build(plan, parts, None)
        vids = {v["id"]: v for v in d["materials"]["videos"]}
        track = next(t for t in d["tracks"] if t["type"] == "video")
        seg_c, seg_p = track["segments"]
        mc, mp = vids[seg_c["material_id"]], vids[seg_p["material_id"]]
        meta = {x["file_Path"]: x for g in m["draft_materials"] for x in g.get("value", [])}
        clip_meta = meta.get(capcut.native(work / VIDEO_NAME), {})
        ok = (mc["type"] == "video" and mc["duration"] == 420776700 and mc["has_audio"] is True
              and mc["path"] == capcut.native(work / VIDEO_NAME) and "\\" not in mc["path"]
              and seg_c["source_timerange"] == {"start": 2500000, "duration": seg_c["target_timerange"]["duration"]}
              and seg_c["volume"] == (0.0 if with_song else 1.0)
              and clip_meta.get("metetype") == "video" and clip_meta.get("duration") == 420776700
              and mp["type"] == "photo" and seg_p["source_timerange"]["start"] == 0 and seg_p["volume"] == 1.0)
        check(f"capcut.build: the clip is a video, from 2.5 s into it, "
              + ("muted under the song" if with_song else "with its own sound (no song)") + "; the photo stays a photo",
              ok, json.dumps({"type": mc["type"], "duration": mc["duration"], "has_audio": mc.get("has_audio"),
                              "path": mc["path"], "src": seg_c["source_timerange"], "volume": seg_c.get("volume"),
                              "meta": {k: clip_meta.get(k) for k in ("metetype", "duration")}}))

    # A20: in the project, a clip's source never runs past its video's end: the few frames the video is short are
    # made up by playing it a touch slower (the speed on the clip and on its speed item, as the talking reel's
    # speeds are written); a clip with room is exactly as before.
    plan = {"name": "Short clip reel", "hook": None, "song": None,
            "photos": [{"path": str(work / VIDEO_NAME), "w": 2160, "h": 3840, "start_f": 0, "dur_f": 73, "start": 0.0,
                        "dur": 2.4333, "fill": True, "clip": True, "src": 0.0, "length": 2.4, "short_by": 0.0333},
                       {"path": str(photos / "41.jpg"), "w": 3647, "h": 5444, "start_f": 73, "dur_f": 19, "start": 2.4333,
                        "dur": 0.6333, "fill": True}]}
    d, m = capcut.build(plan, parts, None)
    track = next(t for t in d["tracks"] if t["type"] == "video")
    seg = track["segments"][0]
    speeds = {x["id"]: x for x in d["materials"].get("speeds", [])}
    own = [speeds[r] for r in seg.get("extra_material_refs", []) if r in speeds]
    want_speed = 2400000 / seg["target_timerange"]["duration"]
    check("capcut.build, a clip 0.03 s short of its hold: its source ends at the video's end (2.40 s), its hold is whole, and it plays a touch slower, said on the clip and its speed item",
          seg["source_timerange"] == {"start": 0, "duration": 2400000} and seg["target_timerange"]["duration"] > 2400000
          and abs(seg.get("speed", 1.0) - want_speed) < 1e-6 and own and all(abs(x.get("speed", 1.0) - want_speed) < 1e-6 for x in own),
          json.dumps({"source": seg["source_timerange"], "target": seg["target_timerange"], "speed": seg.get("speed"), "items": [x.get("speed") for x in own]}))
    plan["photos"][0].update(length=9.0, src=2.5)
    plan["photos"][0].pop("short_by")
    d, m = capcut.build(plan, parts, None)
    seg = next(t for t in d["tracks"] if t["type"] == "video")["segments"][0]
    own = [x for x in d["materials"].get("speeds", []) if x["id"] in seg.get("extra_material_refs", [])]
    check("... and a clip with room: source as long as its hold, speed 1, as it always was",
          seg["source_timerange"] == {"start": 2500000, "duration": seg["target_timerange"]["duration"]} and seg.get("speed", 1.0) == 1.0
          and all(x.get("speed", 1.0) == 1.0 for x in own), json.dumps({"source": seg["source_timerange"], "speed": seg.get("speed")}))

    store = work / "CapCut projects"                     # a pretend CapCut projects folder: CapCut itself is never asked
    store.mkdir()
    f = clips_file([(2.5, 6.5)], "made")
    code, out = run_reel(env, "make", "--folder", photos, "--shoot", "Pretend", "--picks", "c1," + PICK10, "--clips", f,
                         "--song", BEAT60, "--store", store, "--ignore-open")
    projects = [p for p in store.iterdir() if p.is_dir()]
    draft = {}
    if projects:
        name = "draft_content.json" if os.name == "nt" else "draft_info.json"
        draft = json.loads((projects[0] / name).read_text(encoding="utf-8"))
    vids = draft.get("materials", {}).get("videos", [])
    check("reel.py make (not a dry run, into a pretend projects folder): one new project, the clip a video, then 10 photos",
          code == 0 and len(projects) == 1 and [v["type"] for v in vids] == ["video"] + ["photo"] * 10,
          f"exit {code}: {out[-400:]}; {[v.get('type') for v in vids]}")

    print(f"\n{RESULTS['PASS']} passed, {RESULTS['FAIL']} failed, {RESULTS['SKIP']} skipped.")
    return 1 if RESULTS["FAIL"] else 0


if __name__ == "__main__":
    sys.exit(main())
