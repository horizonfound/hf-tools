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
import copy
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
# Round 21 (Nicole, Dec 5, on Rachel's "Circle of Life", slowed: the cuts weren't "landing on any of the beats"). A song read
# in 3 at a quick grid (156.6 a minute) is felt in ones: the beat you clap is the bar, three grid steps (1.15 s there), on
# its 1. Her test B, a photo on every 1 from 0.19 s, "lands". So when the grid is in 3 and its bars come at least
# FELT_LEAST a minute, the grid's beats are those 1s, and every vibe counts in them (felt_holds). A song in 4, or in 3 at an
# everyday tempo (its bars slower than FELT_LEAST: the grid beat is the one you feel), is exactly as before.
FELT_LEAST = 45.0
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
# Round 22 (Nicole, Dec 5: "There shouldn't be these rules flashing photos quickly into a drop... listen to the song, see the
# marks, and place them at them. If you see that there's craziness, place it at it."). A drop is never a reason to flash:
# the drop and build-up (DROP_*, BUILD_FLASH, _real_drop) no longer plan anything. Photos go quick (half a beat) only where
# the song itself is busy: a run of at least BUSY_HITS hits you can hear, each within BUSY_GAP seconds of the next, all of
# them stronger than BUSY_STRONG of the song's hits (busy_runs). Never on a song felt in ones (its half beats are off the
# beat). No hold has a rule of its own for the opener; every one comes from the song's hits and the marks.
BUSY_HITS, BUSY_GAP, BUSY_STRONG = 4, 0.35, 0.6
# Round 23 (Nicole, Dec 5: "let's remove, just so we can see"): the three rules that made the first photo longer are off, to
# try it. The opener is any other photo with its mark, and every hold comes from the song and the marks. To put them back,
# set OPENER_RULES_ON = True; the old values are here:
#   "beat_opener": On every beat aimed a plain opener at 2 beats (4 half beats; her v22, Nov 10) and let it take 1 to 3;
#   "mixed_first": A little of everything aimed its first photo at 2 beats;
#   "felt_first_last": a song felt in ones (round 21) held its first and last photo at least 2 felt beats (her test B).
OPENER_RULES_ON = False
# Round 24 (Nicole, Dec 5: Funky Golden Sun "has the perfect beats for you to hit on... no music is the same"). With a song,
# EVERY cut lands on one of the song's own hits: a hit you can hear (audible_hits) or a kick or bass accent (the low bands'
# onset, its peaks in the top KICK_TOP), the two merged when closer than HIT_MERGE seconds. On a song felt in ones (round
# 21) only the hits on its 1s, within ONE_NEAR seconds. The tempo grid no longer places cuts: it only measures how long a
# beat is, so the vibe and the marks can say how many beats a photo should stay; they choose which hit comes next, never
# a point between hits (plan_on_hits). A length off its aim costs AIM_COST for each doubling or halving; a stronger hit is
# preferred (W_HIT).
KICK_TOP, HIT_MERGE, ONE_NEAR, AIM_COST = 0.25, 0.08, 0.09, 1.0
# Round 25 (Nicole, Dec 5: her test D, "perfect"): cuts go only on BEATS of the song's pulse that you can hear: a beat
# with one of the song's hits within BEAT_NEAR seconds (on a song felt in ones, its 1s, within ONE_NEAR), the cut on that
# sound. An off-beat kick is not a cut point. A COUNT-IN ("1, 2, 3, go") is the run of at least COUNTIN_LEAST heard beats
# right before the song comes in (the bar where the next COUNTIN_SPAN beats are at least COUNTIN_JUMP times louder than
# the ones before, in its first COUNTIN_WITHIN): each count may be a photo of its own, one beat, however quick.
BEAT_NEAR, COUNTIN_LEAST, COUNTIN_SPAN, COUNTIN_JUMP, COUNTIN_WITHIN = 0.06, 3, 4, 2.0, 0.4
# ...and a cut on a strong beat (the bar's 1, W_ONE; in four, its 3 too, W_THREE) costs a little less, so a photo two beats
# long lands on 1 and 3, as in test D, not on 2 and 4.
W_ONE, W_THREE = 0.5, 0.3
# A beat the song is silent on is a fair cut on a steady pulse (a rest in the groove, as in D); on a tracked beat it is
# usually only the tracker filling a gap, so a cut there costs W_SILENT. A count-in's first count is within COUNTIN_START s.
W_SILENT, COUNTIN_START = 0.9, 4.0
AIM_STRETCH = 1.6         # a photo stays at most this many times the longest length its vibe and mark allow (then a hit)
GAP_MOST = 8.0            # ...unless the song has a stretch with no hit that long: then a photo may stay up to this, to the
                          # next hit, rather than any photo being left out or a cut going between hits
OPENER_RULES = {"beat_opener": (4, [2, 4, 6], 0.6), "mixed_first": 4, "felt_first_last": 4}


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
        self.drop = None               # v37: the grid point of the drop; round 22: never found, a drop plans nothing
        self.BUSY = [0] * len(T)       # round 22: 1 where the song is busy (a run of rapid, strong hits you can hear)
        self.busy = []                 # round 22: those runs, [(first hit, last hit, how many hits), ...] in seconds
        self.cut_hits = []             # round 24: the song's own hits, [(seconds, strength 0..1), ...]: every cut is on one
        self.countin = None            # round 25: (first count, where the song comes in), in seconds, or None
        self.steady = False            # round 25: the beats are a steady pulse found from the onsets (beats_lite.steady_pulse)
        self.felt = False              # round 21: a song in 3 felt in ones (its beats are the bars' 1s)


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
    felt = felt_in_ones(i)
    if felt:                                           # round 21: the 1s are the beats, three grid steps apart
        keep = [k for k in range(len(b)) if bp[k] == 1]
        b = [b[k] for k in keep]
        e = [e[k] for k in keep] if e else []
        bp = felt_bars(len(b))
        i = dict(i, beats=b, energy=e, bar_pos=bp, period=i["period"] * 3, meter=4, tempo=round(i["tempo"] / 3, 1))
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
        ON = onto_hits(nb, hit_times, half * 2,       # round 25: a steady pulse's beats stay exact, as CapCut's marks do
                       move=not ((ON_CAPCUT_MARKS and i.get("beats_from") == "capcut") or i.get("pulse")))
    info = {"beats": nb, "bar_pos": pos, "energy": en, "duration": i.get("duration", 0), "period": half}
    g = Grid(nb, pos, rank(hits or [0.0] * len(nb)), rank(en or [0.0] * len(nb)), half * 2,
             i.get("tempo") or 0, i.get("meter") or 4, info, str(path), i.get("beats_from"), ON, hit_times)
    g.felt = felt
    g.steady = bool(i.get("pulse"))                    # round 25: a steady pulse found from the song's onsets
    if o:                                              # v37: the ticks, and the drop
        nz = sorted(x for x in o if x > 0)
        typical = nz[int(len(nz) * 0.7)] if nz else 0.0
        g.TICK = []
        for t in nb:
            h = int(round(t * beats_lite.FPS))
            near = max(o[max(0, h - 3):h + 4], default=0.0)
            g.TICK.append(1 if typical and near >= TICK_PART * typical else 0)
    if o:                                              # round 25: the beats you can hear, where every cut goes
        beats_ = [t for t, q in zip(nb, pos) if q]
        heard_ = song_hits(o, i.get("onset_low") or [])
        near_ = ONE_NEAR if felt else BEAT_NEAR
        bp_ = [p_ for p_ in pos if p_]
        g.countin = count_in(beats_, bp_, i.get("energy") or [], beat_hits(heard_, beats_, near_), dur, i.get("meter") or 4)
        g.cut_hits = beat_hits(heard_, beats_, near_, start=g.countin[0] if g.countin else None, bar_pos=bp_)
    if o and not felt:                                 # round 22: where the song itself is busy
        g.busy = busy_runs(audible_hits(o))
        for j, t in enumerate(nb):
            g.BUSY[j] = 1 if any(a - 0.05 <= t <= z + 0.05 for a, z, _ in g.busy) else 0
    if key:
        _GRIDS[key] = g
    return g, None


def felt_in_ones(info):
    """Round 21: is this song, read in 3 by beats_lite, felt in ones (its bars at least FELT_LEAST a minute)? Never for
    CapCut's own beat marks, which stay as CapCut shows them."""
    return (info.get("beats_from") != "capcut" and info.get("meter") == 3 and bool(info.get("tempo"))
            and float(info["tempo"]) / 3.0 >= FELT_LEAST)


def felt_bars(n):
    """The felt beats in fours (a phrase), for best_start and a long hold ending on the 1."""
    return [(k % 4) + 1 for k in range(n)]


def felt_holds(c, first=False, last=False):
    """Round 21: a vibe's lengths, in half beats of the grid in 3 (two to a grid beat), in felt beats instead: about half
    as many beats, each a whole felt beat, never under one. One or two grid beats is one felt beat, three or four is two,
    and so on, so a plain photo on On every beat is one felt beat, Longer two, Quicker one (her test B). The first and the
    last photo hold at least two felt beats, as in B."""
    out = {}
    for h, k in c:
        f = 2 * max(1, math.ceil(h / 4))
        if (first or last) and OPENER_RULES_ON:          # round 23: off to try (OPENER_RULES)
            f = max(OPENER_RULES["felt_first_last"], f)
        out[f] = min(k, out.get(f, k))
    return sorted(out.items(), key=lambda x: x[1])


def song_hits(o, o_low, ones=None, fps=None):
    """Round 24: the song's own hits, [(seconds, strength ranked 0 to 1), ...] in time order: every hit you can hear and
    every strong kick or bass accent, merged when closer than HIT_MERGE (the stronger kept). ones: on a song felt in ones,
    the 1s; only hits within ONE_NEAR of one are kept."""
    fps = fps or beats_lite.FPS
    found = [(t, v) for t, v in audible_hits(o, fps)]
    if o_low:
        n = len(o_low)
        pk = [(i, o_low[i]) for i in range(6, n - 6) if o_low[i] > 0 and o_low[i] == max(o_low[i - 6:i + 7])]
        if pk:
            least = sorted(v for _, v in pk)[int(len(pk) * (1 - KICK_TOP))]
            for i, v in pk:
                if v >= least:
                    found.append((i / fps, max(o[max(0, i - 2):i + 3], default=0.0)))
    found.sort()
    out = []
    for t, v in found:
        if out and t - out[-1][0] < HIT_MERGE:
            if v > out[-1][1]:
                out[-1] = (t, v)
            continue
        out.append((t, v))
    if ones is not None:
        import bisect
        keep = []
        for t, v in out:
            k = bisect.bisect_left(ones, t)
            if any(abs(ones[q] - t) <= ONE_NEAR for q in (k - 1, k) if 0 <= q < len(ones)):
                keep.append((t, v))
        out = keep
    r = rank([v for _, v in out])
    return [(round(t, 4), r[k]) for k, (t, _) in enumerate(out)]


def beat_hits(hits, beats, near, start=None, bar_pos=None):
    """Round 25: where cuts may go: the beats of the song's pulse (the beat you tap along to, through a rest too), from the
    first one you can hear (or `start`, a count-in's first count) on; each on its sound when one of the song's hits is
    within `near` seconds of it (strength that hit's), else at the beat itself (strength 0). An off-beat hit is never one.
    [(seconds, strength 0..1, place in the bar), ...]. The cut is at the beat's own time (a tracked beat was already moved onto
    the hit you hear there; a steady pulse's beat is exact)."""
    import bisect
    ht = [t for t, _ in hits]
    out = []
    begun = False
    for n_, b in enumerate(beats):
        if start is not None and b < start - 0.05:
            continue
        k = bisect.bisect_left(ht, b - near)
        best = None
        while k < len(ht) and ht[k] <= b + near:
            if best is None or hits[k][1] > best[1]:
                best = hits[k]
            k += 1
        if best is None and not begun:
            continue                                   # before the music starts: no beat to cut on yet
        begun = True
        pt = (round(b, 4), (0.05 + 0.95 * best[1]) if best is not None else 0.0, (bar_pos[n_] if bar_pos else 0))
        if not out or pt[0] - out[-1][0] > 0.05:
            out.append(pt)
    return out


def count_in(beats, bar_pos, energy, heard, dur, meter=4):
    """Round 25: (first count, where the song comes in) for a count-in, or None. The song comes in on the bar's 1, in its
    first COUNTIN_WITHIN, where the next COUNTIN_SPAN beats are at least COUNTIN_JUMP times louder than the ones before;
    the count-in is the run of heard beats right before it, at least COUNTIN_LEAST, one on every beat."""
    if not beats or len(energy) < len(beats) or not heard:
        return None
    best, at = 0.0, None
    for k in range(COUNTIN_SPAN, len(beats) - COUNTIN_SPAN):
        if beats[k] > dur * COUNTIN_WITHIN:
            break
        if bar_pos[k] != 1:
            continue
        before = sum(energy[k - COUNTIN_SPAN:k]) / COUNTIN_SPAN
        after = sum(energy[k:k + COUNTIN_SPAN]) / COUNTIN_SPAN
        if before > 0 and after / before > best:
            best, at = after / before, k
    if at is None or best < COUNTIN_JUMP:
        return None
    import bisect
    ht = [h[0] for h in heard if h[1] > 0]             # beats with a sound on them
    period = (beats[-1] - beats[0]) / max(1, len(beats) - 1)
    run, k = 0, at - 1
    while k >= 0 and run < 8:
        q = bisect.bisect_left(ht, beats[k] - 0.07)
        if q < len(ht) and abs(ht[q] - beats[k]) <= 0.07:
            run += 1
            k -= 1
        else:
            break
    if run < COUNTIN_LEAST:
        return None
    if run > meter:
        run -= run % meter                             # whole bars: "1, 2, 3, go" is one bar
    if beats[at - run] > COUNTIN_START:                # a count-in comes at the very start of the song
        return None
    return (round(beats[at - run], 3), round(beats[at], 3))


def busy_runs(heard):
    """Round 22: the song's busy stretches, from its hits you can hear [(seconds, how hard), ...]: runs of at least
    BUSY_HITS hits, each within BUSY_GAP seconds of the next, all stronger than BUSY_STRONG of the song's hits.
    [(first hit, last hit, how many), ...]."""
    if not heard:
        return []
    vals = sorted(v for _, v in heard)
    least = vals[int(len(vals) * BUSY_STRONG)]
    strong = [t for t, v in heard if v >= least]
    out, run = [], strong[:1]
    for a, b in zip(strong, strong[1:]):
        if b - a <= BUSY_GAP:
            run.append(b)
            continue
        if len(run) >= BUSY_HITS:
            out.append((round(run[0], 3), round(run[-1], 3), len(run)))
        run = [b]
    if len(run) >= BUSY_HITS:
        out.append((round(run[0], 3), round(run[-1], 3), len(run)))
    return out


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
    t = [6 if m == "+" else 2 if m == "-" else (OPENER_RULES["beat_opener"][0] if k == 0 and OPENER_RULES_ON else mix[k])
         for k, m in enumerate(marks)]                    # round 23: the plain opener's two beats only with OPENER_RULES_ON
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
        busy = (at is not None and at < len(grid.BUSY) and grid.BUSY[at] == 1 and vibe in ("beat", "mixed"))   # round 22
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
            elif first and OPENER_RULES_ON:                # round 23: off to try (OPENER_RULES)
                h0, ch0, k0 = OPENER_RULES["beat_opener"]
                t, c = h0, _costs(h0, ch0, k0)
            else:
                t = beat_t[pk]
                c = _costs(t, [2, 4], 0.9)
            if mark == "-" and busy:                       # round 22: Quicker, where the song is busy, goes quick
                t, c = 1, _costs(1, [1, 2], 0.6)
            elif mark != "+" and busy:                     # round 22: a plain photo may go quick there too
                c = c + [(1, 0.5)]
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
            t = OPENER_RULES["mixed_first"] if first and OPENER_RULES_ON else mix[pk]   # round 23: off to try
            if at is not None and at < len(grid.ENERGY):       # busier music, quicker photos; quieter, longer
                if grid.ENERGY[at] > 0.85 and t == 4:
                    t = 2
                elif grid.ENERGY[at] < 0.25 and t == 1:
                    t = 2
            t = {"+": max(MIXED_LONGER_LEAST, t * 2), "-": 2}.get(mark, t)   # Longer at least 3 beats, Quicker 1
            if mark == "-" and busy:                         # round 22: quick only where the song is busy
                t = 1
            c = _costs(t, MIXED_CHOICES + ([1] if busy and mark != "+" else []), 0.9)
        if last:                                               # the last photo lands
            t = (6 if mark == "+" else 4) if vibe == "beat" else 8
            c = _costs(t, [4, 6, 8], 1.0)
            if vibe in ("beat", "mixed") and mark != "+" and ends_hitting(grid):
                # v37: the song keeps hitting to its very end, so the reel keeps cutting: the last photo is a beat, on the last hit
                t, c = 2, _costs(2, [2, 4, 6], 0.6)
        if getattr(grid, "felt", False):                       # round 21: counted in felt beats
            c = felt_holds(c, first=first, last=last)
            t = c[0][0]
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
                if h == 1 and not _flash_ok(grid, e):              # round 22: quick only inside a busy stretch, on a hit
                    continue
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
    """v37: may a flash end at grid point e? Round 22: only inside a busy stretch of the song (both ends of the half beat in
    it) and on a hit you can hear; never because of a drop."""
    B = getattr(grid, "BUSY", None) or []
    return 0 < e < len(B) and B[e] == 1 and B[e - 1] == 1 and grid.ON[e] == 1


def _fits_its_pace(holds, grid, vibe, j0):
    """v37: when photos have to wait anyway, the ones that stay keep the vibe's own pace: Calm at least two beats a photo,
    Build and On every beat / A little of everything at least one beat, and a flash only on a hit you can hear."""
    least = {"calm": 4, "build": 2}.get(vibe, 2)
    if getattr(grid, "felt", False):                 # round 21: one felt beat (three grid steps) is already over a second
        least = 2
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
    # round 22: the v37 build-up (photos flashing every two frames from the song's start to the drop) is gone: a drop plans nothing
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
    if song and getattr(grid, "cut_hits", None):       # round 24: every cut on one of the song's own hits
        got = _plan_whole_on_hits(items, grid, vibe, seed, j0, song_length, natural)
        if _j0 is None and (not got["ok"] or got.get("left_out")):
            # ours (v39 fix): photos only wait when the whole song is too short for them: a reel that doesn't fit after the
            # part of the song it was started on goes back to the top of the song, as version 19's did
            first_down = downbeat_at_or_after(grid, 0) or 0
            if first_down < j0:
                top = _plan_whole_on_hits(items, grid, vibe, seed, first_down, song_length, natural)
                if top["ok"] and (not got["ok"] or top.get("left_out", 0) < got["left_out"]):
                    got = top
        if got["ok"]:
            return got
        # ours (v39 fix): a reel that can't be cut on its hits is planned on the beat grid below, as version 19 did, and
        # only a song that really is too short is ever called short. (A clip of about 1 s on a song felt in slow ones
        # still stops there: the grid counts in the same slow beats.)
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


# ---------------------------------------------------------------- round 24: every cut on one of the song's own hits

def _busy_at(grid, t):
    return any(a - 0.05 <= t <= z + 0.05 for a, z, _ in (getattr(grid, "busy", None) or []))


def plan_on_hits(items, grid, vibe, seed, j0, t_end):
    """Round 24: every cut on a hit (plan_on_hits_once), each photo at most AIM_STRETCH the longest length its vibe allows;
    where a stretch of the song has no hit for longer than that, a photo may cross it (up to GAP_MOST)."""
    return (plan_on_hits_once(items, grid, vibe, seed, j0, t_end)
            or plan_on_hits_once(items, grid, vibe, seed, j0, t_end, gaps=True))


def plan_on_hits_once(items, grid, vibe, seed, j0, t_end, gaps=False):
    """Round 24: the cheapest way to lay every piece from the reel's start (grid point j0) with EVERY cut on one of the
    song's own hits (grid.cut_hits), the reel ending on a hit or the song's end by t_end. The vibe's and the marks'
    lengths (candidates, in half beats) are only aims: a piece whose length misses its aim costs AIM_COST times the miss
    over the aim; a stronger hit costs less. A photo stays at least MIN_SHOW, or half a beat (at least FLASH_LEAST) only
    when the vibe lets it go quick there and the song is busy at both ends; a clip stays within its card. Returns the
    times [start, cut, cut, ..., end], or None when it can't fit."""
    cand = candidates(items, grid, vibe, seed, j0)
    half, period = grid.half, grid.period
    t0 = grid.T[j0]
    meter = grid.meter or 4
    def strong(q):                                     # round 25: the 1 (and, in four, the 3)
        return W_ONE if q == 1 else (W_THREE if q == 3 and meter == 4 else 0.0)
    pts = [(t0, 0.0, 0.0)] + [(h[0], h[1], strong(h[2] if len(h) > 2 else 0))
                              for h in grid.cut_hits if t0 + 0.05 < h[0] <= t_end + 1e-6]
    end_ok = [False] * len(pts)
    if t_end - pts[-1][0] > 0.05:                      # the song's own end may close the reel too
        pts.append((t_end, 0.0, 0.0))
        end_ok.append(True)
    T = [p_[0] for p_ in pts]
    S = [p_[1] for p_ in pts]
    ST = [p_[2] for p_ in pts]
    if not getattr(grid, "steady", False):             # round 25: a tracked beat with no sound on it is a last resort
        ST = [st - (W_SILENT if s <= 0 and k and not end_ok[k] else 0.0) for k, (st, s) in enumerate(zip(ST, S))]
    n = len(items)
    INF = float("inf")
    best = {0: (0.0, None)}
    layers = [best]
    for i, x in enumerate(items):
        last = i == n - 1
        aims = cand[i]
        hmax = max(h for h, _ in aims)
        dmax = hmax * half * AIM_STRETCH + 0.1
        clip = x["kind"] == "clip"
        if clip:
            card = float(x["seconds"])
            if x.get("length") is not None:
                card = max(0.0, min(card, float(x["length"]) - float(x.get("src") or 0.0)))
            dmin, dmax = max(0.0, min(h for h, _ in aims) * half - 0.3), card + CLIP_OVERSHOOT
        quick = (not clip) and any(h == 1 for h, _ in aims) and half >= FLASH_LEAST
        ci = getattr(grid, "countin", None)
        nxt = {}
        for a, (c0, _) in best.items():
            far = dmax
            if gaps and not clip:
                # ours (v39 fix): longer than its vibe allows only across a stretch with no hit, and only to the first one
                # after it. It was every photo at every point, so an opener sat for 7 s with beats to cut on (round 23).
                near = next((T[b] - T[a] for b in range(a + 1, len(T)) if T[b] - T[a] >= MIN_SHOW - 1e-6
                             and (last or not end_ok[b])), 0.0)
                far = max(dmax, min(near + 1e-6, GAP_MOST))
            for b in range(a + 1, len(T)):
                d = T[b] - T[a]
                if d > far:
                    break
                if end_ok[b] and not last:
                    continue
                # (ours, v39 fix: On every beat and A little of everything only; Calm and Build keep their own lengths)
                counting = (ci is not None and not clip and vibe in ("beat", "mixed") and ci[0] - 0.08 <= T[a] < ci[1] - 0.05
                            and T[b] <= ci[1] + 0.08)          # round 25: a count-in, one photo a count
                if clip:
                    if d < dmin:
                        continue
                elif d < MIN_SHOW - 1e-6 and not counting:
                    if not (quick and d >= FLASH_LEAST - 1e-6 and _busy_at(grid, T[a]) and _busy_at(grid, T[b])):
                        continue
                # a length off its aim costs by how many times off it is: half the aim as much as twice it
                if counting:
                    aim = AIM_COST * abs(math.log2(max(d, 1e-3) / period))
                else:
                    aim = min(hc + AIM_COST * abs(math.log2(max(d, 1e-3) / max(h * half, 1e-6))) for h, hc in aims)
                c = c0 + aim - W_HIT * S[b] - ST[b]
                if c < nxt.get(b, (INF,))[0]:
                    nxt[b] = (c, a)
        if not nxt:
            return None
        best = nxt
        layers.append(best)
    e = min(best, key=lambda b: best[b][0])
    path = [e]
    for layer in reversed(layers[1:]):
        e = layer[e][1]
        path.append(e)
    return [round(T[k], 4) for k in reversed(path)]


def _with_quiet_start(grid, j0):
    """ours (v39 fix): the grid with its beats before the first one you can hear as cut points too (strength 0, as a rest
    later in the song already is), for a song that opens with silence longer than its first clip or photo may hold: a
    screen recording of a song. None when there are none from the reel's start on."""
    first = grid.cut_hits[0][0]
    quiet = [(t, 0.0, q) for t, q in zip(grid.T, grid.P) if q and grid.T[j0] + 0.05 < t < first - 0.05]
    if not quiet:
        return None
    g = copy.copy(grid)
    g.cut_hits = quiet + list(grid.cut_hits)
    return g


def _plan_whole_on_hits(items, grid, vibe, seed, j0, song_length, natural):
    """Round 24: plan()'s answer for a song, every cut on a hit (plan_on_hits). Too short for every photo: the last photos
    in her order wait, one at a time, until the rest fit (v37); a clip is never dropped. "times" carries the real times."""
    dur = float((grid.info or {}).get("duration") or 0.0) or grid.T[-1]
    t_end = min(dur, float(song_length)) if song_length else dur
    times = plan_on_hits(items, grid, vibe, seed, j0, t_end)
    kept, left = None, 0
    if times is None:                                  # ours (v39 fix): a silent start is cut on its beats before any photo waits
        quiet = _with_quiet_start(grid, j0)
        if quiet is not None:
            grid = quiet
            times = plan_on_hits(items, grid, vibe, seed, j0, t_end)
    if times is None:
        kept = list(range(len(items)))
        while times is None:
            ph = [k for k in kept if items[k]["kind"] == "photo"]
            if len(ph) <= 1:
                kept = None
                break
            kept.remove(ph[-1])
            left += 1
            times = plan_on_hits([items[k] for k in kept], grid, vibe, seed, j0, t_end)
    if times is None:
        n_cl = sum(1 for x in items if x["kind"] == "clip")
        what = _what(n_cl, len(items) - n_cl)
        quickest = len(items) * MIN_SHOW
        return {"ok": False, "short": True, "stop": f"STOP: Your song is only {song_length or dur:.1f} seconds, and {what} need at "
                                     f"least {quickest:.1f} seconds, even with every photo at one beat. "
                + ("Select fewer clips, take a few photos out, or use a longer song." if n_cl > 1
                   else "Take a few photos out, or use a longer song.")}
    holds = [max(1, int(round((b - a) / grid.half))) for a, b in zip(times, times[1:])]
    out = {"ok": True, "holds": holds, "times": times, "j0": j0,
           "squeezed": times[-1] >= t_end - 0.1 and (times[-1] - times[0]) < 0.85 * natural * grid.half}
    if kept is not None:
        out.update(kept=kept, left_out=left, squeezed=False)
    return out


def real_hits_times(grid, times):
    """'Real hits: 12 of 12 cuts land on a hit you can hear.' for a plan with real times (round 24)."""
    if not grid.song or len(times) < 3:
        return None
    hs = {round(h[0], 4) for h in getattr(grid, "cut_hits", []) if h[1] > 0}      # round 25: a beat with a sound on it
    cuts = times[1:-1]
    return f"Real hits: {sum(1 for t in cuts if round(t, 4) in hs)} of {len(cuts)} cuts land on a hit you can hear."
