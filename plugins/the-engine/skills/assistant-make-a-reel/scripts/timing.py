#!/usr/bin/env python3
"""The Assistant by Horizon Found. How long each piece of a reel stays on screen: Nicole's timing engine
(her bts_reel.py, handoff v19, Nov 6, 2026; the song's real hits from her handoff v25, Nov 13), written as
plain code that reel.py calls. Photos and video clips alike, every vibe, with a song or without.

Her rules, in her words where she gave them:
  - Every cut lands on a whole beat, whichever vibe they pick. "The a little bit of everything is awesome. I
    love how some are short and fast, but they still need to land on the beat... And that goes for calm and
    build."
  - Every photo stays at least one whole beat and about half a second (MIN_SHOW, measured on the even beat,
    before any tick moves onto a hit): no half-beat cuts. On one of
    her test reels the half-beat pairs were 0.3 s a photo: "so fast it like disappears before you even see anything".
    Quicker means the shortest: one beat. The last photo always gets at least two beats.
  - On every beat has rhythm (her handoff v22, Nov 10): plain photos run one beat or two in a mix that is the
    reel's own, a Longer photo aims for three beats, a plain opener for two, and three one-beat photos never
    sit in a row in the plan unless they marked them all Quicker.
  - Every vibe lands on the song's real hits (her handoff v25, Nov 13: "They all have to land on beats and have
    to actually listen to the song. It can't be auto or random, it has to actually work for each individual
    song."). The beat grid is evenly spaced, so on a song with a loose beat (a screen recording, a ballad) its
    ticks drift off what you hear. Three steps, for every vibe: (1) find the hits you can hear (audible_hits);
    (2) move each grid tick onto the hit nearest it, when one is within a sixth of a beat, and mark the ticks
    with no hit near them (onto_hits, Grid.ON); (3) in the one search, a cut on a tick with no hit costs
    W_EMPTY, so cuts move onto beats you can hear wherever the photo lengths allow. Her "cut purely from hit
    to hit" (HITGRID), which she tried and left switched off, is not here.
    A song from CapCut's own music, which hers does not have, keeps its beats exactly on the beat marks CapCut
    shows in the project (Oct 25): steps 1 and 3 apply, and step 2 only marks, it moves nothing (ON_CAPCUT_MARKS).
    Because a tick may move, a one-beat photo can come out a little under MIN_SHOW (about a third of a second
    at the least, on a song of about 111 to 133 beats a minute): hers is the same, and it is theirs to settle.
  - The paces are clearly different (her handoff v27, Nov 16: changing the pace "does nothing change", because
    Longer and Quicker held in every pace). Calm: a plain photo 4 beats, Longer 6, Quicker 2, even counts preferred
    (she heard 3-beat holds as "missing the beat"), one beat only when nothing else fits. Build: three stages, 3
    beats, then 2, then 1, then the last photo lands; Longer one more, Quicker one less. A little of everything: as
    before, and every fourth photo holds 4 beats; Longer at least 3, Quicker 1. On every beat is untouched. The
    numbers are the CALM_, BUILD_ and MIXED_ constants above candidates(); her v27 acceptance file proves them.
  - The vibes are not fixed templates: "those are not set in stone templates. Those should change for every
    single thing that's made." One search over the whole reel (dynamic programming) picks every length
    together: each piece has a natural length for the vibe and a few others it may take at a small cost; cuts
    land where the song really hits (its onset strength there); a long hold or a clip ends on the 1 of a bar
    when it can; everything fits in the song.
  - Nothing is ever left out to fit: "you shouldn't be removing" photos or footage. When the song is short the
    longer holds shrink (and they are told kindly, kind_note); when even one beat each can't fit, nothing is
    made and they are told exactly why (the STOP line).
  - A clip runs whole beats, never longer than its card or what is left of its video. An opening clip is 3 to 4 seconds and never under 3;
    later clips may shrink to 2 seconds on a short song; a card they made longer than 4.2 s keeps its length,
    give or take a beat. A clip that is the whole of a video a hair shorter than one beat (under CLIP_OVERSHOOT)
    is held for the beat and plays a touch slower in the project (her v27: "long clips work"); shorter than that,
    the reel stops and says so.
  - "A little of everything" is mixed differently for every reel: seeded by the file names, the vibe and how
    many reels were already made with the same choices (variation), so Make my reel again gives a fresh mix,
    and the same choices give the same reel on any computer.

How it counts (as hers): the song's beats and the points halfway between them make one grid, counted in half
beats. Every length below is in half beats, and every length a piece may take is a whole number of beats, so
every cut sits on a beat; the half points only carry the vibe's targets and how loud the song is there.

Plain Python, the same on a Mac and a PC: the song is heard by beats_lite.py (sound.py underneath), nothing
else is read or run here.
"""
import math
import os
import random
import zlib

import beats_lite

VIBES = ("beat", "mixed", "calm", "build")
# The vibe a reel gets when nobody picked one, and the one the reel page marks Recommended (decision 7 of the v19
# plan: Nicole's On every beat, in place of "a little of everything"; Dustin to confirm). Change it here only.
DEFAULT_PACE = "beat"
# The old pace names still work (reel.py --pace): "fast" was about half a second a photo, and Nicole's answer to
# "too slow" was one photo on every beat ("that's it", Nov 5), so fast is On every beat; "steady" was about a
# second a photo, even, which is what Calm's two beats come to at an everyday tempo.
OLD_NAMES = {"fast": "beat", "steady": "calm"}
NAMES = {"beat": "On every beat", "mixed": "A little of everything", "calm": "Calm", "build": "Build"}
WORDS = {"beat": "one photo on every beat", "mixed": "a little of everything", "calm": "calm", "build": "building"}

EVEN_BPM = 100.0          # no song: an even 100 beats a minute (the footage keeps its own sound)
MIN_SHOW = 0.45           # no photo on screen for less than about half a second (on a very fast song: two beats)
W_HIT, W_DOWN = 0.6, 0.35  # landing on a hit; a long hold or a clip ending on the 1 of a bar
# A clip that is the whole of a short video (a 2.4 s phone clip used whole; her v27 editor makes 1 to 15 s clips
# from any video) can come out a hair shorter than the one beat it must hold. Up to CLIP_OVERSHOOT seconds short
# it is held anyway: in the project it plays a touch slower (capcut.py), never past the video's end. Shorter than
# that, the reel stops and says so (reel.plan_reel). Ours (Nov 17); Nicole's call whether a held last frame would
# be better than a slightly slowed clip.
CLIP_OVERSHOOT = 0.2
W_EMPTY = 0.9             # a cut where the song doesn't hit at all (Nicole, Nov 12; her handoff v25)
# A hit you can hear (hers, v25): a jump in the sound that stands out HIT_STANDS_OUT standard deviations above
# the music HIT_AROUND seconds either side of it, never two closer than HIT_APART. A grid tick moves onto a hit
# within a sixth of a beat (SNAP_MOST seconds at the most). A song with fewer than HITS_AT_LEAST such hits keeps
# its plain grid, every tick counted as heard.
HIT_STANDS_OUT, HIT_AROUND, HIT_APART = 0.8, 1.5, 0.2
SNAP_PART, SNAP_MOST = 6, 0.09
HITS_AT_LEAST = 8
# A song from CapCut's own music comes with CapCut's beat list, and CapCut shows those beat marks in the project.
# Its ticks stay on those marks: a tick with a hit within reach is marked as heard and left where CapCut put it.
# Nicole's has no CapCut songs, so this is ours; False would move them like any other song. Theirs to settle.
ON_CAPCUT_MARKS = True
# The paces are clearly different (hers, v27, Nov 16: changing the pace "does nothing change"; Quicker and Longer
# held in every pace, so the paces felt alike). What a plain photo, a Longer one and a Quicker one aim for, in half
# beats (4 = two beats), and the other lengths each may take at a cost. Every number is hers, to the number; the
# 22 lines in her acceptance file are what they prove. On every beat is untouched.
#   Calm: a plain photo 4 beats, Longer 6, Quicker 2; even counts preferred (an odd count costs CALM_ODD_COST, since
#   3-beat holds were what she heard as "missing the beat"); one beat only when nothing else fits (CALM_ONE_BEAT_COST:
#   a 10-photo Calm on a 15 s song is made rather than stopped with the wrong reason).
CALM_PLAIN, CALM_LONGER, CALM_QUICKER = 8, 12, 4
CALM_CHOICES = [4, 6, 8, 12, 16]
CALM_ODD_COST, CALM_ONE_BEAT_COST = 0.45, 3.0
#   Build: three stages, 3 beats each, then 2, then 1, then the last photo lands; Longer one beat more, Quicker one
#   beat less; it costs more to stray (2.0), so Build keeps its shape.
BUILD_STAGES = (6, 4, 2)
BUILD_CHOICES = [2, 4, 6, 8]
#   A little of everything: as before, and every MIXED_HOLD_EVERY-th photo holds MIXED_HOLD (4 beats); Longer at
#   least 3 beats (MIXED_LONGER_LEAST, or twice the aim), Quicker 1.
MIXED_HOLD_EVERY, MIXED_HOLD, MIXED_LONGER_LEAST = 4, 8, 6
MIXED_CHOICES = [2, 4, 6, 8, 12]
# v37 (Nicole, Dec 2): the song decides, the vibe says how to react. How heavy the song is at a point: how hard it hits
# and how many hits you can hear in the next two beats (0 to 1). On every beat and A little of everything flash on heavy
# hits: half a beat, never under FLASH_LEAST seconds, and only where a hit really is (FLASH_OFF_HIT otherwise).
HEAVY_FLASH, HEAVY_ONE = 0.62, 0.38   # On every beat: at or above, a flash; at or above, one beat; under, two beats
FLASH_LEAST = 0.2                     # a flash is never shorter than this (about a quarter of a second at most tempos)
FLASH_OFF_HIT = 1.5                   # what a flash costs where the song doesn't really hit
# v37, second round: a TICK is any sound you can hear starting at a point (its onset at least TICK_PART of the song's
# typical onset, so a quiet build-up counts); the DROP is the first hit, in the first DROP_IN of the song, at least
# DROP_HARDER times harder than anything before it, after at least DROP_AFTER seconds of build-up.
TICK_PART = 0.9
BUILD_FLASH = 2 / 30.0       # v37 (her example, Dec 2): a build-up photo every two frames, about 1/15 of a second
BUILD_HOLD_MOST = 0.6        # the photo held after the flashes, up to the drop, at most this many seconds
BUILD_AT_LEAST = 3           # fewer build-up flashes than this and the build-up is planned on the beat grid as before
DROP_IN, DROP_HARDER, DROP_AFTER = 0.45, 1.4, 0.6
DROP_LOUDER = 4.0            # section 12: the two seconds after a drop are at least this many dB louder than the build-up
DROP_GAP = 0.3               # section 12: a silence this long in the build-up means it isn't one (a recording switching songs)


def vibe_of(name):
    """The engine's vibe for a pace name, old or new; None if it is neither."""
    name = (name or "").strip().lower()
    name = OLD_NAMES.get(name, name)
    return name if name in VIBES else None


# ---------------------------------------------------------------- the grid

class Grid:
    """The song's beats and the points halfway between them.
    T: the time of every grid point (moved onto the hit you can hear there, when there is one; never moved for
    a CapCut song's own beat marks); P: its place in
    the bar (1, 2, 3, 4; 0 for a half point); HIT: how hard the song hits there and ENERGY: how loud that beat
    is, each ranked 0 (weakest) to 1; ON: 1 where the point sits on a hit you can hear, 0 where the song doesn't
    hit (all 1 with no song, or a song with too few hits to tell); hits: the times of those hits, [] when ON
    says nothing; period: one beat in seconds; info: the half-point grid as beats_lite.best_start reads it."""

    def __init__(self, T, P, HIT, ENERGY, period, tempo, meter, info, song, beats_from=None, ON=None, hits=None):
        self.T, self.P, self.HIT, self.ENERGY = T, P, HIT, ENERGY
        self.ON = ON if ON is not None else [1] * len(T)
        self.hits = hits or []
        self.period, self.half = period, period / 2
        self.tempo, self.meter, self.info, self.song, self.beats_from = tempo, meter, info, song, beats_from
        self.TICK = [1] * len(T)       # v37: a sound you can hear starts here (song_grid fills it)
        self.drop = None               # v37: the grid point of the drop, or None


def rank(v):
    """Each value's place among all of them, 0 (weakest) to 1 (strongest)."""
    if not v:
        return []
    order = sorted(range(len(v)), key=lambda k: v[k])
    out = [0.0] * len(v)
    for r, k in enumerate(order):
        out[k] = r / max(1, len(v) - 1)
    return out


def audible_hits(o, fps=None):
    """Step 1 (hers, v25). The moments the song really hits, from o, how much the sound jumps at every moment
    (beats_lite's own listening, fps values a second): a peak (nothing higher three values either side) that
    stands out HIT_STANDS_OUT standard deviations above the music HIT_AROUND seconds either side of it. Never
    two closer than HIT_APART: the louder is kept. [(seconds, how hard), ...] in time order."""
    fps = fps or beats_lite.FPS
    n = len(o)
    win = int(HIT_AROUND * fps)
    found = []
    for i in range(2, n - 2):
        v = o[i]
        if v <= 0 or any(v < o[k] for k in range(max(0, i - 3), min(n, i + 4))):
            continue
        seg = o[max(0, i - win):min(n, i + win)]
        m = sum(seg) / len(seg)
        sd = (sum((x - m) ** 2 for x in seg) / len(seg)) ** 0.5
        if v >= m + HIT_STANDS_OUT * sd:
            found.append((i / fps, v))
    hits = []
    for t, v in found:
        if hits and t - hits[-1][0] < HIT_APART:
            if v > hits[-1][1]:
                hits[-1] = (t, v)
            continue
        hits.append((t, v))
    return hits


def onto_hits(T, hit_times, period, move=True):
    """Step 2 (hers, v25). Moves each grid point in T (changed in place) onto the hit nearest it, when that hit
    is within a sixth of a beat (SNAP_MOST seconds at the most) and still between the points either side, so the
    grid never folds over. Returns ON: 1 for a point now on a hit, 0 for one with no hit near it.
    move=False (a CapCut song's own beat marks): the same marks, and no point moves."""
    ON = [0] * len(T)
    if not hit_times:
        return ON
    snap = min(SNAP_MOST, period / SNAP_PART)
    k = 0
    for j in range(len(T)):
        while k + 1 < len(hit_times) and hit_times[k + 1] <= T[j]:
            k += 1
        d, q = min((abs(hit_times[q] - T[j]), q) for q in (k, k + 1) if q < len(hit_times))
        before = T[j - 1] if j else -1.0
        after = T[j + 1] if j + 1 < len(T) else 1e9
        if d <= snap and before < hit_times[q] < after:
            if move:
                T[j] = hit_times[q]
            ON[j] = 1
    return ON


_GRIDS = {}


def song_grid(path, beat_file=None):
    """(Grid, None) for a song, or (None, the reason in plain words). Heard once per file and kept while this
    program runs (a test or a page making several reels of one song)."""
    try:
        st = os.stat(path)
        key = (str(path), str(beat_file or ""), st.st_size, st.st_mtime_ns)
    except OSError:
        key = None
    if key and key in _GRIDS:
        return _GRIDS[key], None
    i = beats_lite.analyze(str(path), beat_file, keep_onset=True)
    if not i.get("ok"):
        return None, i.get("reason") or "no steady beat"
    b, e = i["beats"], i.get("energy") or []
    bp = i.get("bar_pos") or [(k % 4) + 1 for k in range(len(b))]
    nb, pos, en = [], [], []
    for k, t in enumerate(b):
        nb.append(t)
        pos.append(bp[k])
        if e:
            en.append(e[k])
        if k + 1 < len(b):
            nb.append(round((t + b[k + 1]) / 2, 4))
            pos.append(0)
            if e:
                en.append(e[k])
    # v37: the grid carries on past the last beat it heard, to the song's real end (the beat, kept going), so the end of the
    # song can be cut to as well. Every point there still moves onto a hit you can hear, below, like any other.
    dur = float(i.get("duration") or 0)
    if nb and dur:
        meter_ = i.get("meter") or 4
        last_pos = next((q for q in reversed(pos) if q), 1)
        while nb[-1] + i["period"] / 2 <= dur - 0.06:
            nb.append(round(nb[-1] + i["period"] / 2, 4))
            if pos[-1]:
                pos.append(0)
            else:
                last_pos = last_pos % meter_ + 1
                pos.append(last_pos)
            if en:
                en.append(en[-1])
    o = i.get("onset") or []
    hits = []
    for t in nb:                                       # how hard the song hits at each grid point
        h = int(round(t * beats_lite.FPS))
        hits.append(max(o[max(0, h - 2):h + 3], default=0.0) if o else 0.0)
    half = i["period"] / 2
    # The song's real hits (hers, v25). How hard each point hits was read above, where the even grid put it; the
    # point's time then moves onto the hit, and nb is the same list best_start and the cuts read.
    heard = audible_hits(o) if o else []
    ON, hit_times = None, []
    if len(heard) >= HITS_AT_LEAST:
        hit_times = [round(t, 4) for t, _ in heard]
        ON = onto_hits(nb, hit_times, half * 2,
                       move=not (ON_CAPCUT_MARKS and i.get("beats_from") == "capcut"))
    info = {"beats": nb, "bar_pos": pos, "energy": en, "duration": i.get("duration", 0), "period": half}
    g = Grid(nb, pos, rank(hits or [0.0] * len(nb)), rank(en or [0.0] * len(nb)), half * 2,
             i.get("tempo") or 0, i.get("meter") or 4, info, str(path), i.get("beats_from"), ON, hit_times)
    if o:                                              # v37: the ticks, and the drop
        nz = sorted(x for x in o if x > 0)
        typical = nz[int(len(nz) * 0.7)] if nz else 0.0
        g.TICK = []
        for t in nb:
            h = int(round(t * beats_lite.FPS))
            near = max(o[max(0, h - 3):h + 4], default=0.0)
            g.TICK.append(1 if typical and near >= TICK_PART * typical else 0)
        dur = i.get("duration") or (len(o) / beats_lite.FPS)
        best = 0.0
        for k in range(1, min(len(o), int(dur * DROP_IN * beats_lite.FPS))):
            v = o[k]
            if k / beats_lite.FPS >= DROP_AFTER and best > 0 and v >= DROP_HARDER * best and v >= max(o[k - 3:k + 4]):
                t_drop = k / beats_lite.FPS
                if _real_drop(str(path), t_drop):
                    g.drop = min(range(len(nb)), key=lambda j: abs(nb[j] - t_drop))
                break
            best = max(best, v)
    if key:
        _GRIDS[key] = g
    return g, None


def even_grid(bpm=EVEN_BPM):
    """No song: an even pulse, counted in half beats like the rest, bars of four."""
    period = 60.0 / bpm
    half = period / 2
    T = [k * half for k in range(1200)]
    P = [((k // 2) % 4) + 1 if k % 2 == 0 else 0 for k in range(1200)]
    return Grid(T, P, [0.0] * len(T), [0.5] * len(T), period, bpm, 4, None, None)


# ---------------------------------------------------------------- what each piece may take

def seed_for(items, vibe, variation=0):
    """File names only (never the folders they sit in), so the same reel comes out the same anywhere."""
    return zlib.crc32(("|".join(os.path.basename(str(x["path"])) for x in items) + f"#{vibe}#{variation}").encode())


def _costs(target, choices, k=0.5):
    """Each length it may take and its cost; the natural length (cost 0) first."""
    return sorted(((h, k * abs(h - target) / max(target, 1)) for h in set(choices) | {target}), key=lambda x: x[1])


def _mixed_targets(n, seed):
    """A little of everything: short and long mixed differently for every reel (blocks in a shuffled order).
    Nicole's own example, "1 second, 1 second, 2 seconds, 1 second, 2 seconds", is the first block."""
    blocks = [[2, 2, 4, 2, 4], [2, 2, 4], [2, 4], [4, 2, 2], [2, 2, 2, 4], [2, 4, 2], [2, 2]]
    pick = random.Random(seed)                         # the same reel's targets every time they're asked for
    out, last = [], None
    while len(out) < n:
        b = pick.choice([x for x in blocks if x is not last])
        out += b
        last = b
    return out[:n]


def _beat_targets(n, seed):
    """On every beat: plain photos in a rhythm of one and two beats (half beats 2 and 4), mixed differently for
    every reel, so it never plays as one beat each (Nicole, Nov 10, handoff v22, on a reel that did: "All of the
    photos are on the same beat... it needs to be engaging, it needs to be beautiful"). No block may follow one
    that would make three one-beat photos in a row. Longer and Quicker marks, and the song's hits, still lead."""
    blocks = [[2, 2, 4], [2, 4], [4, 2], [2, 4, 2], [4, 2, 2]]
    pick = random.Random(seed + 7)                     # its own draw, apart from "a little of everything"
    out, last = [], None
    while len(out) < n:
        ok = [x for x in blocks if x is not last and not (out[-2:] == [2, 2] and x[0] == 2)
              and not (out[-1:] == [2] and x[:2] == [2, 2])]
        b = pick.choice(ok or blocks)
        out += b
        last = b
    return out[:n]


def beat_plan(marks, seed):
    """On every beat, planned around the marks (hers, v22): what each photo aims for, in half beats, in play order.
    Longer 3 beats, Quicker 1, a plain opener 2, the other plain photos from the rhythm; then any run of three or
    more one-beat photos in a row gets a plain photo in it (never a Quicker one, the middle first) lifted to two."""
    mix = _beat_targets(len(marks), seed)
    t = [6 if m == "+" else 2 if m == "-" else (4 if k == 0 else mix[k]) for k, m in enumerate(marks)]
    run = []
    for k, v in enumerate(t + [0]):
        if v == 2:
            run.append(k)
            continue
        while len(run) >= 3:
            plain = [r for r in run[1:-1] if marks[r] != "-"] or [r for r in run if marks[r] != "-"]
            if not plain:
                break
            t[plain[0]] = 4
            run = run[run.index(plain[0]) + 1:]
        run = []
    return t


def _real_drop(path, t_drop):
    """Section 12: is this a real drop? The build-up before it (from the start) is at least DROP_LOUDER dB quieter than the two
    seconds after it, and has no silence of DROP_GAP seconds or more in it."""
    try:
        import sound
        rate = 4000
        smp, _how = sound.decode(path, rate=rate)
    except Exception:  # noqa: BLE001  (a song that can't be read has no drop)
        return False
    if not smp:
        return False
    k = int(t_drop * rate)
    def db(a, b):
        seg = smp[max(0, a):max(a + 1, b)]
        return 10 * math.log10(sum(v * v for v in seg[::4]) / max(1, len(seg[::4])) + 1.0)
    if db(k, k + 2 * rate) - db(0, k) < DROP_LOUDER:
        return False
    gaps = sound.silences(smp[:k], rate, least=DROP_GAP)
    return not any(a > 0.05 for a, b in gaps)


def ends_hitting(grid):
    """v37: does the song keep hitting to its very end (two hits you can hear in its last second), rather than ring out or fade?"""
    if not grid.song or not grid.hits or not grid.T:
        return False
    end = grid.T[-1]
    return sum(1 for t in grid.hits if t >= end - 1.0) >= 2


def heaviness(grid, at):
    """v37: how heavy the song is from grid point `at` over the next two beats, 0 (calm) to 1 (heaviest): how hard it hits
    there (ranked against the whole song) and how many of those points are hits you can hear."""
    if at is None or not grid.song or at >= len(grid.HIT):
        return 0.5
    w = range(at, min(len(grid.HIT), at + 4))
    hit = sum(grid.HIT[j] for j in w) / len(w)
    if not grid.hits:
        return hit
    dense = sum(grid.ON[j] for j in w) / len(w)
    return 0.5 * hit + 0.5 * dense


def _whole_beats(c, period, flash=False):
    """Every length a whole number of beats, and never under about half a second. v37: with flash, half a beat (1) may
    stay, when half a beat is at least FLASH_LEAST seconds."""
    hmin = 2 * max(1, math.ceil(MIN_SHOW / period))
    out = {}
    for h, k in c:
        if flash and h == 1 and period / 2 >= FLASH_LEAST:
            out[1] = min(k, out.get(1, k))
            continue
        h = max(hmin, h + (h % 2))
        out[h] = min(k, out.get(h, k))
    return sorted(out.items(), key=lambda x: x[1])


def candidates(items, grid, vibe, seed, j0=None):
    """For each piece: the lengths it may take (in half beats), and what each costs against its natural length."""
    period = grid.period
    photos = [k for k, x in enumerate(items) if x["kind"] == "photo"]
    n = len(photos)
    mix = _mixed_targets(n, seed)
    beat_t = beat_plan([x.get("mark") or "" for x in items if x["kind"] == "photo"], seed)
    out = []
    pk = 0
    at = j0                                                    # roughly where each piece falls in the song
    for idx, x in enumerate(items):
        if x["kind"] == "clip":
            card = float(x["seconds"])
            if x.get("length") is not None:                    # never past the end of its video
                card = max(0.0, min(card, float(x["length"]) - float(x.get("src") or 0.0)))
            kmax = max(1, int((card + 0.02) / period))        # whole beats, never longer than the card
            if card <= 4.2:                                    # the Assistant's length (or shorter): 3 to 4 seconds
                floor_s = 2.95 if idx == 0 else 1.95           # the opening clip never under 3 s; later ones 2 s at the least
                kmin = min(kmax, max(2, math.ceil(floor_s / period)))
            else:                                              # they made it longer: keep it, a beat less at most
                kmin = max(1, kmax - 1)
            out.append([(2 * k, 0.5 * (kmax - k)) for k in range(kmax, kmin - 1, -1)])
            if at is not None:
                at += 2 * kmax
            continue
        last = idx == len(items) - 1
        first = idx == 0
        mark = x.get("mark") or ""
        frac = pk / max(1, n)
        hv = heaviness(grid, at)                               # v37: how heavy the song is where this photo falls
        drop = getattr(grid, "drop", None)
        building = drop is not None and at is not None and at < drop and vibe in ("beat", "mixed")
        landing = drop is not None and at is not None and at == drop and vibe in ("beat", "mixed")
        if vibe == "beat":
            # v37 (Nicole, Dec 2): it listens. Heavy, a flash on the next hit (half a beat); medium, one beat; light, two.
            # No fixed two-beat opener and no fixed rhythm: the song gives the rhythm. Longer still aims for three beats;
            # Quicker is the shortest the song allows there.
            # v37, section 12 (Nicole: "it was way better before"): the body is version 13's rhythm again (her v22): a plain
            # photo one beat or two, Longer three, Quicker one, a plain opener two. Only a real build-up flashes (below).
            if mark == "+":
                t, c = 6, _costs(6, [2, 4, 6, 8], 0.8)
            elif mark == "-":
                t, c = 2, _costs(2, [2], 1.0)
            elif first:
                t, c = 4, _costs(4, [2, 4, 6], 0.6)
            else:
                t = beat_t[pk]
                c = _costs(t, [2, 4], 0.9)
            if mark != "+" and building:                   # v37: flash through the build-up
                t, c = 1, _costs(1, [1, 2], 0.6)
            elif mark != "+" and landing:                  # v37: the photo on the drop holds a beat or two
                t, c = 4, _costs(4, [2, 4, 6], 0.5)
        elif vibe == "calm":
            # Her v27 (Nicole, Nov 16: "a definite change"): Calm really breathes. A plain photo 4 beats, Longer 6,
            # Quicker still 2, since in Calm even the quick ones get a moment.
            t = {"+": CALM_LONGER, "-": CALM_QUICKER}.get(mark, CALM_PLAIN)
            c = _costs(t, CALM_CHOICES, 1.0)
            # Even counts (2, 4, 6, 8 beats) keep Calm on the count; a 3-beat hold only when the song really needs
            # it (Nicole, Nov 16: Calm felt like it was "missing the beat on a couple").
            c = sorted(((h, k + (CALM_ODD_COST if (h // 2) % 2 else 0)) for h, k in c), key=lambda x: x[1])
            # One beat, only when the song is too short for anything else (a 10-photo Calm on a 15 s song used to
            # stop with the wrong reason; now it is made, as before).
            c.append((2, CALM_ONE_BEAT_COST))
        elif vibe == "build":
            # Her v27 (Nov 16): Build in three clear stages: 3 beats each, then 2, then 1, then the last photo lands.
            # Longer is one beat more, Quicker one beat less (never under one).
            t = BUILD_STAGES[0] if frac < 1 / 3 else BUILD_STAGES[1] if frac < 2 / 3 else BUILD_STAGES[2]
            t = {"+": t + 2, "-": max(2, t - 2)}.get(mark, t)
            c = _costs(t, BUILD_CHOICES, 2.0)                  # Build keeps its shape: it costs more to stray
        else:
            # Her v27 (Nov 16): a little of everything, with real long moments: every fourth photo holds 4 beats.
            if not first and pk % MIXED_HOLD_EVERY == MIXED_HOLD_EVERY - 1:
                mix[pk] = MIXED_HOLD
            t = 4 if first else mix[pk]
            if at is not None and at < len(grid.ENERGY):       # busier music, quicker photos; quieter, longer
                if grid.ENERGY[at] > 0.85 and t == 4:
                    t = 2
                elif grid.ENERGY[at] < 0.25 and t == 1:
                    t = 2
            t = {"+": max(MIXED_LONGER_LEAST, t * 2), "-": 2}.get(mark, t)   # Longer at least 3 beats, Quicker 1
            if mark != "+" and building:                     # v37: a flash only in a real build-up (section 12)
                t = 1
            elif mark != "+" and landing:
                t = 4
            c = _costs(t, MIXED_CHOICES + ([1] if building and mark != "+" else []), 0.9)
        if last:                                               # the last photo lands
            t = (6 if mark == "+" else 4) if vibe == "beat" else 8
            c = _costs(t, [4, 6, 8], 1.0)
            if vibe in ("beat", "mixed") and mark != "+" and ends_hitting(grid):
                # v37: the song keeps hitting to its very end, so the reel keeps cutting: the last photo is a beat, on the last hit
                t, c = 2, _costs(2, [2, 4, 6], 0.6)
        out.append(_whole_beats(c, period, flash=vibe in ("beat", "mixed") and not last))
        pk += 1
        if at is not None:
            at += t
    return out


# ---------------------------------------------------------------- the one search

def plan_holds(items, grid, vibe, seed, j0, j_end):
    """The cheapest way to lay every piece from grid point j0 so the reel ends by j_end, in half beats (every
    one a whole number of beats). None if it can't fit."""
    cand = candidates(items, grid, vibe, seed, j0)
    INF = float("inf")
    HIT, P, ON = grid.HIT, grid.P, grid.ON
    best = {j0: (0.0, None, None)}                             # position -> (cost, previous position, hold)
    layers = [best]
    for i, x in enumerate(items):
        nxt = {}
        for j, (c0, _, _) in best.items():
            for h, hc in cand[i]:
                e = j + h
                if e > j_end:
                    continue
                c = c0 + hc - W_HIT * HIT[e] + (0 if ON[e] else W_EMPTY)   # step 3: not where the song doesn't hit
                if h == 1 and not _flash_ok(grid, e):              # v37: a flash only on a hit you can hear
                    c += FLASH_OFF_HIT
                if grid.drop is not None and e == grid.drop and vibe in ("beat", "mixed"):
                    c -= 2.0                                     # v37: a cut right on the drop
                if grid.drop is not None and j == grid.drop and vibe in ("beat", "mixed") and x["kind"] == "photo":
                    c += 3.0 if h < 2 else 0.4 if h < 4 else 0.0    # v37: the photo on the drop holds, a beat or two
                if P[e] == 1 and (h >= 4 or x["kind"] == "clip"):
                    c -= W_DOWN
                if c < nxt.get(e, (INF,))[0]:
                    nxt[e] = (c, j, h)
        best = nxt
        layers.append(best)
        if not best:
            return None
    _, e = min((c, e) for e, (c, _, _) in best.items())
    holds = []
    for layer in reversed(layers[1:]):
        c, j, h = layer[e]
        holds.append(h)
        e = j
    return holds[::-1]


def _flash_ok(grid, e):
    """v37: may a flash end at grid point e? On a hit you can hear; or, in the build-up before the drop, on any tick."""
    return grid.drop is not None and e <= grid.drop        # section 12: only in a real build-up, up to the drop


def _fits_its_pace(holds, grid, vibe, j0):
    """v37: when photos have to wait anyway, the ones that stay keep the vibe's own pace: Calm at least two beats a photo,
    Build and On every beat / A little of everything at least one beat, and a flash only on a hit you can hear."""
    least = {"calm": 4, "build": 2}.get(vibe, 2)
    e = j0
    for h in holds:
        e += h
        if h == 1 and vibe in ("beat", "mixed"):
            if not _flash_ok(grid, e):
                return False
        elif h < least:
            return False
    return True


def downbeat_at_or_after(grid, t):
    return next((j for j in range(0, len(grid.T), 2) if grid.P[j] == 1 and grid.T[j] >= t - 0.02), None)


def _what(n_cl, n_ph):
    return (f"{n_cl} clip{'s' if n_cl != 1 else ''} and {n_ph} photo{'s' if n_ph != 1 else ''}"
            if n_cl else f"{n_ph} photos")


def plan(items, grid, vibe, song_start=None, variation=0, song_length=0.0, _j0=None):
    """items: in play order, each {"kind": "photo", "path", "mark": "+" | "-" | ""} or {"kind": "clip", "path",
    "seconds"}. Returns {"ok": True, "holds": [half beats per piece], "j0": the grid point it starts on,
    "squeezed": bool} or {"ok": False, "stop": the STOP line, word for word, "short": True when it was the song
    that was too short (the reel page shows her "Your song is a little short for this" from this, never from the words)}."""
    seed = seed_for(items, vibe, variation)
    song = grid.song
    j_end = len(grid.T) - 1 if song else len(grid.T) - 2   # v37: to the song's real end
    # v37 (her example, Dec 2): the build-up flashes fast, from the song's start to the drop; the rest is planned from the drop
    if _j0 is None and song and getattr(grid, "drop", None) is not None and vibe in ("beat", "mixed"):
        t0 = float(song_start or 0.0)
        span = grid.T[grid.drop] - t0
        lead = 0
        while lead < len(items) and items[lead]["kind"] == "photo" and items[lead].get("mark") != "+":
            lead += 1
        n_flash = min(int(span / BUILD_FLASH + 1e-6), len(items) // 2, lead, len(items) - 1)
        hold = 1 if (span - n_flash * BUILD_FLASH > 0.15 and n_flash + 1 <= min(lead, len(items) - 1)) else 0
        n_build = n_flash + hold          # her example: the flashes at full speed, then one photo held to the drop
        # a long build-up (the flashes would leave a photo sitting there for more than BUILD_HOLD_MOST seconds) is planned on
        # the grid instead, flashing on its half beats as in 9b
        if span >= DROP_AFTER and n_flash >= BUILD_AT_LEAST and span - n_flash * BUILD_FLASH <= BUILD_HOLD_MOST:
            r = plan(items[n_build:], grid, vibe, None, variation, song_length, _j0=grid.drop)
            if r.get("ok") and r.get("j0") == grid.drop:
                r = dict(r, build={"n": n_build, "flashes": n_flash, "start": round(t0, 3)})
                if r.get("kept") is not None:
                    r["kept"] = list(range(n_build)) + [n_build + k for k in r["kept"]]
                return r
    natural = sum(c[0][0] for c in candidates(items, grid, vibe, seed))
    if _j0 is not None:
        j0 = _j0
    elif not song:
        j0 = 0
    elif song_start is not None:
        # v37: the first beat at or after where the song starts (a trimmed song starts at 0), not the next bar
        j0 = next((j for j in range(0, len(grid.T), 2) if grid.T[j] >= float(song_start) - 0.02), None)
    else:
        j0 = downbeat_at_or_after(grid, beats_lite.best_start(grid.info, natural * grid.half + grid.period))
    if j0 is None:
        j0 = downbeat_at_or_after(grid, 0) or 0
    holds = plan_holds(items, grid, vibe, seed, j0, j_end) or []
    if not holds and song and _j0 is None:              # v37: after the drop, the reel starts at the drop, never earlier
        first_down = downbeat_at_or_after(grid, 0) or 0
        if first_down < j0:
            j0 = first_down
            holds = plan_holds(items, grid, vibe, seed, j0, j_end) or []
    kept, left = None, 0
    if song and (not holds or not _fits_its_pace(holds, grid, vibe, j0)):   # v37: too short, or only by rushing the vibe
        holds = []
        # v37 (Nicole, Dec 2): "It should just play it, and it should just say... your last photo is not included."
        # The song is too short for every photo even at its quickest: the last photos in her order wait, one at a time,
        # until the rest fit. A clip is never dropped; at least one photo stays.
        kept = list(range(len(items)))
        while not holds or not _fits_its_pace(holds, grid, vibe, j0):
            ph = [k for k in kept if items[k]["kind"] == "photo"]
            if len(ph) <= 1:
                kept, left = None, 0
                holds = plan_holds(items, grid, vibe, seed, j0, j_end) or []   # keep them all, quicker, as before
                break
            kept.remove(ph[-1])
            left += 1
            holds = plan_holds([items[k] for k in kept], grid, vibe, seed, j0, j_end) or []
        if holds:
            return {"ok": True, "holds": holds, "j0": j0, "squeezed": False, "kept": kept, "left_out": left}
    if not holds:                                      # nothing is ever left out to fit (Nicole, Nov 6)
        quickest = sum(min(h for h, _ in c) for c in candidates(items, grid, vibe, seed)) * grid.half
        n_cl = sum(1 for x in items if x["kind"] == "clip")
        what = _what(n_cl, len(items) - n_cl)
        if not song:
            return {"ok": False, "stop": f"STOP: {what} need at least {quickest:.1f} seconds, even with every photo "
                                         f"at one beat, which is longer than a reel can run. Take a few photos out."}
        room = grid.T[j_end] - grid.T[j0]
        return {"ok": False, "short": True, "stop": f"STOP: Your song is only {song_length or room:.1f} seconds, and {what} need at "
                                     f"least {quickest:.1f} seconds, even with every photo at one beat. "
                + ("Select fewer clips, take a few photos out, or use a longer song." if n_cl > 1
                   else "Take a few photos out, or use a longer song.")}
    # The kind note is for a song that really was too short: the vibe's own lengths, from where the reel starts,
    # run past the song's end. Her engine also said it when the search simply chose quicker holds on a song with
    # room to spare (a mixed reel using a third of a 50-second song), which isn't true; the holds are the same.
    here = sum(c[0][0] for c in candidates(items, grid, vibe, seed, j0))
    squeezed = j0 + here > j_end and sum(holds) < 0.85 * natural
    return {"ok": True, "holds": holds, "j0": j0, "squeezed": squeezed}


# ---------------------------------------------------------------- her words

def beats_line(items, holds):
    """'Beats per piece: clip 6, 1, 1, 2, ...' (her dry run's line, word for word)."""
    return "Beats per piece: " + ", ".join(("clip " if x["kind"] == "clip" else "")
                                           + (str(h // 2) if h % 2 == 0 else f"{h / 2:g}") for x, h in zip(items, holds))


def hits_line(grid, j0, holds):
    """How strong the beats the cuts land on are, against every beat in that stretch (a dry run's check)."""
    if not grid.song or not holds:
        return None
    cuts, e = [], j0
    for h in holds:
        e += h
        cuts.append(e)
    beats_only = list(range(j0, cuts[-1] + 1, 2))
    avg = sum(grid.HIT[j] for j in beats_only) / len(beats_only)
    return (f"Hits: the cuts land on beats {sum(grid.HIT[j] for j in cuts) / len(cuts):.2f} strong on average "
            f"(0 weakest, 1 strongest), against {avg:.2f} for every beat in that stretch.")


def real_hits_line(grid, j0, holds):
    """'Real hits: 13 of 14 cuts land on a hit you can hear.' (her dry run's line, v25). The cuts between the
    pieces are counted, not the reel's end. None with no song, a song with too few hits to tell, or a reel of
    one piece (no cut to count; hers would say "0 of 0")."""
    if not grid.song or not grid.hits or len(holds) < 2:
        return None
    cuts, e = [], j0
    for h in holds:
        e += h
        cuts.append(e)
    return f"Real hits: {sum(grid.ON[c] for c in cuts[:-1])} of {len(cuts) - 1} cuts land on a hit you can hear."


def kind_note(items, vibe, song, song_length=0.0):
    """When the song is short and the vibe was made quicker to fit, said kindly (her words)."""
    n_ph = sum(1 for x in items if x["kind"] == "photo")
    n_cl = len(items) - n_ph
    what = f"all {n_ph} photos" + (f" and your clip{'s' if n_cl != 1 else ''}" if n_cl else "")
    if song:
        return (f"Your song is only {song_length or 0:.0f} seconds, so I kept {what} and made "
                f"{NAMES.get(vibe, 'the vibe')} quicker to fit. A longer song, or fewer photos, gives it more room.")
    return f"I kept {what} and made it quicker to keep it short."


def describe(items, beats, period, vibe):
    """Words for the vibe, and the shortest and longest photo in the middle of the reel, in seconds (the first
    and last always linger a little; clips are left out)."""
    photo_secs = [b * period for x, b in zip(items, beats) if x["kind"] == "photo"]
    mid = [b * period for k, (x, b) in enumerate(zip(items, beats))
           if x["kind"] == "photo" and 0 < k < len(items) - 1]
    secs = mid or photo_secs or [b * period for b in beats]
    return WORDS[vibe], round(min(secs), 1), round(max(secs), 1)
