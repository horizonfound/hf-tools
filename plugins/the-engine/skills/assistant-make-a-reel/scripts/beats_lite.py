#!/usr/bin/env python3
"""The Studio by Horizon Found. Finds the beats in a song so a reel can cut on them,
with nothing to install.

    python3 beats_lite.py song.m4a            tempo and the first beats
    python3 beats_lite.py song.m4a --json     {ok, duration, tempo, period, beats, energy, how}

How it hears the song: sound.py turns it into plain sound samples. On a Mac that is
the Mac's own afconvert, as always (mp3, m4a, aac, wav, aiff all work). Elsewhere:
ffmpeg if this computer has it, then the imageio-ffmpeg add-on's ffmpeg, then a WAV
or AIFF read in plain Python, then on a PC Windows' own media parts (unproven).
Everything after that is plain Python: no numpy, no ffmpeg needed.

How it finds the beat: it listens for the moments the sound jumps (a kick, a
snare, a strum) in a low band and a high band, finds the steady pulse those
jumps repeat at, then walks through the song placing each beat on a real jump
near where the pulse says the next one should be (Ellis's beat tracker, 2007).
So a song that drifts a little stays on the beat all the way through.
"""
import json
import math
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "studio-manager" / "scripts"))
import sound  # noqa: E402  (a song's sound and length, on a Mac or a PC)
import this_computer  # noqa: E402  (the Mac way and the PC way of everything, in one place)
this_computer.utf8_output()

SR = 11025          # samples per second we listen at; plenty for rhythm
HOP = 128           # one envelope value every 11.6 ms
FPS = SR / HOP


# ---------------------------------------------------------------- hearing it

_read_wav = sound._read_wav
real_kind = sound.real_kind     # kept under its old name; it lives in sound.py now


def _resample(a, rate):
    """Crude but fine for rhythm: average blocks down to about SR."""
    return sound._resample(a, rate, SR)


def decode(path):
    """(samples, how) or (None, reason). Samples are mono 16-bit at SR. On a Mac this is afconvert, exactly
    as before; sound.decode has the other routes."""
    return sound.decode(path, SR)


# ---------------------------------------------------------------- the pulse

CUTS = (120, 300, 700, 1600, 3500)   # band edges in Hz: kick, bass, body, voice/strum, snare, hats


def envelopes(a):
    """Per-hop energy in six bands (kick, bass, body, voice and strums, snare, hats), and overall."""
    k = [1 - math.exp(-2 * math.pi * c / SR) for c in CUTS]
    k0, k1, k2, k3, k4 = k
    y0 = y1 = y2 = y3 = y4 = 0.0
    bands = [[] for _ in range(len(CUTS) + 1)]
    full = []
    n = len(a) // HOP
    for h in range(n):
        e0 = e1 = e2 = e3 = e4 = e5 = ef = 0.0
        for x in a[h * HOP:(h + 1) * HOP]:
            y0 += k0 * (x - y0)
            y1 += k1 * (x - y1)
            y2 += k2 * (x - y2)
            y3 += k3 * (x - y3)
            y4 += k4 * (x - y4)
            b = y1 - y0
            c = y2 - y1
            d = y3 - y2
            e = y4 - y3
            f = x - y4
            e0 += y0 * y0
            e1 += b * b
            e2 += c * c
            e3 += d * d
            e4 += e * e
            e5 += f * f
            ef += x * x
        for i, v in enumerate((e0, e1, e2, e3, e4, e5)):
            bands[i].append(v)
        full.append(ef)
    return bands, full


def onset_strength(bands, lag=2):
    """How much the sound jumps at each moment: the rise in log energy, averaged over the bands."""
    n = len(bands[0])
    o = [0.0] * n
    for e in bands:
        top = max(e) or 1.0
        lg = [math.log1p(1000.0 * v / top) for v in e]
        for i in range(lag, n):
            d = lg[i] - lg[i - lag]
            if d > 0:
                o[i] += d
    # a soft local average taken away, so a loud chorus does not swamp a quiet verse
    w = int(FPS * 1.0)
    pref = [0.0]
    for v in o:
        pref.append(pref[-1] + v)
    out = []
    for i in range(n):
        lo_i, hi_i = max(0, i - w), min(n, i + w + 1)
        v = o[i] - 0.5 * (pref[hi_i] - pref[lo_i]) / (hi_i - lo_i)
        out.append(v if v > 0 else 0.0)
    s = sum(out) / n if n else 0
    sd = math.sqrt(sum((v - s) ** 2 for v in out) / n) if n else 0
    return [v / sd for v in out] if sd > 0 else out


def smooth(o, period):
    """librosa's local score: the onsets blurred by a narrow bell (period/32 wide) so a beat may sit a hop off."""
    half = int(period)
    w = [math.exp(-0.5 * (j * 32.0 / period) ** 2) for j in range(-half, half + 1)]
    w = [(j - half, v) for j, v in enumerate(w) if v > 1e-3]
    n = len(o)
    return [sum(v * o[i + j] for j, v in w if 0 <= i + j < n) for i in range(n)]


def tempo_period(o, lo_bpm=70, hi_bpm=180, prior_bpm=120.0):
    """The steady pulse, in hops, by autocorrelation weighted toward everyday tempos (librosa's prior)."""
    n = len(o)
    if n < FPS * 4:
        return 0.0
    mean = sum(o) / n
    c = [v - mean for v in o]
    lags = range(int(FPS * 60 / hi_bpm), int(FPS * 60 / lo_bpm) + 1)
    best, best_lag, ac = -1e18, 0, {}
    for L in lags:
        s = 0.0
        for i in range(n - L):
            s += c[i] * c[i + L]
        ac[L] = s / (n - L)
    for L, s in ac.items():
        bpm = 60 * FPS / L
        weight = math.exp(-0.5 * (math.log2(bpm / prior_bpm) / 0.75) ** 2)
        if s * weight > best:
            best, best_lag = s * weight, L
    # a fraction of a hop matters over a whole song: interpolate around the peak
    L = best_lag
    if L - 1 in ac and L + 1 in ac:
        y0, y1, y2 = ac[L - 1], ac[L], ac[L + 1]
        den = y0 - 2 * y1 + y2
        if den < 0:
            return L + 0.5 * (y0 - y2) / den
    return float(L)


# Round 25 (Nicole, Dec 5: Funky Golden Sun, read at 99.4, was "completely off"; its count-in "1, 2, 3, go" and its beat
# are every 0.4 s, 150 a minute, and its kick plays off the beat). The beat you tap along to is checked against every
# onset: for each tempo from PULSE_LO to PULSE_HI (PULSE_STEP apart) and each phase, the share of the onsets (the
# stronger half of the peaks) that land within PULSE_TOL of a beat, over what chance would give, less half of those that
# land halfway between. The tempo read stays unless the best pulse is outside its family (the same, double or half,
# within PULSE_FAMILY) and scores at least PULSE_BETTER times the family's best; then the song gets that steady pulse,
# at the best of its own family's tempos, from its own phase (carried back through a count-in).
PULSE_LO, PULSE_HI, PULSE_STEP, PULSE_TOL = 60.0, 200.0, 0.5, 0.035
PULSE_FAMILY, PULSE_BETTER = 0.025, 1.2
# Round 31 (Nicole, Dec 6: Aurora's "new sound" landed perfectly on Dec 1 at 123, and Round 25 moved it to 162.5, "not
# right"). A pulse only replaces the tempo read when it clearly fits: its score at least PULSE_FLOOR. Aurora's best was
# 0.139, a near tie with many other tempos (a beat too faint to be sure of); Funky Golden Sun's is 0.299, minea's 0.222.
PULSE_FLOOR = 0.18


def _onset_events(o, frac=0.5):
    pk = [(i, o[i]) for i in range(3, len(o) - 3) if o[i] > 0 and o[i] == max(o[i - 3:i + 4])]
    if not pk:
        return []
    least = sorted(v for _, v in pk)[int(len(pk) * frac)]
    return [(i / FPS, v) for i, v in pk if v >= least]


def _pulse_score(ev, total, bpm):
    """(score, phase in seconds) of the best steady grid at bpm against the onsets ev."""
    P = 60.0 / bpm
    chance = 2 * PULSE_TOL / P
    best = None
    for k in range(40):
        ph = k * P / 40
        on = off = 0.0
        for t, v in ev:
            r = (t - ph) % P
            if r <= PULSE_TOL or P - r <= PULSE_TOL:
                on += v
            elif abs(r - P / 2) <= PULSE_TOL:
                off += v
        s = (on / total - chance) - 0.5 * (off / total - chance)
        if best is None or s > best[0]:
            best = (s, ph)
    return best


def steady_pulse(o, tempo):
    """Round 25: (bpm, phase) of a steady pulse that fits the onsets clearly better than `tempo` and its double and half,
    or None to keep the tempo read."""
    ev = _onset_events(o)
    total = sum(v for _, v in ev)
    if len(ev) < 16 or total <= 0 or not tempo:
        return None
    scores = {}
    bpm = PULSE_LO
    while bpm <= PULSE_HI + 1e-9:
        scores[round(bpm, 1)] = _pulse_score(ev, total, bpm)
        bpm += PULSE_STEP

    def family(b, of):
        return any(abs(b / (of * m) - 1) <= PULSE_FAMILY for m in (0.5, 1.0, 2.0))
    top = max(scores, key=lambda b: scores[b][0])
    if scores[top][0] < PULSE_FLOOR:                  # round 31: not clear enough to override the tempo read
        return None
    if family(top, tempo):
        return None
    mine = [scores[b][0] for b in scores if family(b, tempo)]
    if mine and scores[top][0] < PULSE_BETTER * max(max(mine), 1e-9):
        return None
    best = max((b for b in scores if family(b, top)), key=lambda b: scores[b][0])
    return best, scores[best][1]


def track(o, period, tightness=400.0):
    """Ellis's dynamic-programming beat tracker: beats sit on onsets, spaced close to the pulse."""
    n = len(o)
    if period <= 0 or n == 0:
        return []
    lo_off, hi_off = max(1, int(round(period / 2))), int(round(period * 2))
    score = [0.0] * n
    back = [-1] * n
    for t in range(n):
        best, arg = 0.0, -1
        for tau in range(t - hi_off, t - lo_off + 1):
            if tau < 0:
                continue
            gap = (t - tau) / period
            v = score[tau] - tightness * math.log(gap) ** 2
            if arg < 0 or v > best:
                best, arg = v, tau
        score[t] = o[t] + (best if arg >= 0 else 0.0)
        back[t] = arg
    # end on the best-scoring beat in the last stretch
    tail = range(max(0, n - int(period * 2)), n)
    end = max(tail, key=lambda t: score[t])
    beats = []
    t = end
    while t >= 0:
        beats.append(t)
        t = back[t]
    beats.reverse()
    # drop weak beats at the very start and end (silence, a fade)
    strong = sorted(o[b] for b in beats)
    floor = strong[len(strong) // 2] * 0.15 if strong else 0
    while beats and o[beats[0]] < floor:
        beats.pop(0)
    while beats and o[beats[-1]] < floor:
        beats.pop()
    return beats


def fill_gaps(beats, period, n):
    """Where the tracker left a hole (a breakdown), keep the pulse going so every beat exists."""
    if not beats:
        return beats
    out = [beats[0]]
    for b in beats[1:]:
        while b - out[-1] > period * 1.5:
            out.append(out[-1] + period)
        out.append(b)
    # and before the first / after the last, out to the song's edges
    while out[0] - period >= 0:
        out.insert(0, out[0] - period)
    while out[-1] + period < n:
        out.append(out[-1] + period)
    return out


def energy_per_beat(full, beats_hops):
    out = []
    for i, b in enumerate(beats_hops):
        e = beats_hops[i + 1] if i + 1 < len(beats_hops) else b + 20
        seg = full[int(b):int(e)]
        out.append(math.sqrt(sum(seg) / (len(seg) * HOP)) / 32768.0 if seg else 0.0)
    return out


def best_start(info, need, downbeats_only=True):
    """Where to start the song for a reel `need` seconds long: the start of the loudest stretch that fits, on the
    first beat of a bar, nudged toward a moment the energy jumps (a chorus coming in, a drop). The first downbeat
    when nothing is clearly better."""
    grid, energy = info.get("beats") or [], info.get("energy") or []
    pos = info.get("bar_pos") or []
    ok = (lambda i: pos[i] == 1) if (downbeats_only and len(pos) == len(grid)) else (lambda i: True)
    first_down = next((grid[i] for i in range(len(grid)) if ok(i)), 0.0)
    dur = info.get("duration", 0)
    if not grid or not energy or need <= 0 or dur - need < 2.0:
        return first_down
    n = len(grid)
    best_i, best_score, first_score = None, -1.0, None
    for i in range(n):
        if grid[i] + need > dur:
            break
        if not ok(i):
            continue
        j = i
        while j < n and grid[j] < grid[i] + need:
            j += 1
        win = energy[i:j]
        if not win:
            continue
        before = sum(energy[max(0, i - 4):i]) / max(1, len(energy[max(0, i - 4):i])) if i > 0 else 0.0
        after = sum(energy[i:i + 4]) / max(1, len(energy[i:i + 4]))
        score = sum(win) / len(win) + 0.6 * max(0.0, after - before)
        if first_score is None:
            first_score = score
        if score > best_score:
            best_i, best_score = i, score
    if best_i is None or (first_score is not None and best_score <= first_score * 1.08):
        return first_down
    return float(grid[best_i])


def accents(o_low, o_all, hops):
    """How strongly each beat lands: the biggest jump near it, the kick and bass counted double."""
    out = []
    n = len(o_all)
    for h in hops:
        h = int(round(h))
        w = range(max(0, h - 3), min(n, h + 4))
        out.append(max((2.0 * o_low[i] + o_all[i] for i in w), default=0.0))
    return out


def meter_and_one(acc):
    """Beats in a bar (3 or 4) and which beat is the 1, from how the accents repeat.
    Most songs are in 4; it takes a clearly stronger three-beat pattern to say 3."""
    n = len(acc)
    if n < 16:
        return 4, 0
    mean = sum(acc) / n
    c = [a - mean for a in acc]

    def ac(lag):
        return sum(c[i] * c[i + lag] for i in range(n - lag)) / (n - lag) if n > lag else 0.0
    a3 = ac(3) + 0.5 * ac(6)
    a4 = ac(4) + 0.5 * ac(8)
    m = 3 if a3 > 0 and a3 > 1.25 * max(a4, 0.0) else 4
    sums, cnt = [0.0] * m, [0] * m
    for i, a in enumerate(acc):
        sums[i % m] += a
        cnt[i % m] += 1
    one = max(range(m), key=lambda k: sums[k] / max(1, cnt[k]))
    return m, one


def capcut_beats(beat_file):
    """CapCut's own beat list for a library song: times, and each beat's place in the bar (1, 2, 3...)."""
    try:
        j = json.loads(open(beat_file, encoding="utf-8").read())
        times = [t / 1000.0 for t in j["time"]]
        pos = [int(v) for v in j.get("value") or []]
        # ours (v39 fix): a timing they picked (it has a bpm) may have few beats: a slow count on a short, trimmed song
        if len(times) < (4 if j.get("bpm") else 8) or len(pos) != len(times) or min(pos) < 1:
            return None
        return times, pos, (float(j["bpm"]), float(j.get("one") or 0)) if j.get("bpm") else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def analyze(path, beat_file=None, keep_onset=False):
    """The song's beats, where each bar starts, and how loud each beat is. With CapCut's own beat list
    (beat_file), its beats and bars are used, so the cuts match the beat marks CapCut shows (timing.py marks
    which of them have a hit you can hear and keeps cuts off the others, and never moves one: ON_CAPCUT_MARKS).
    keep_onset: also hand back "onset", how much the sound jumps at every moment (FPS a second), worked out
    here anyway; timing.py reads how hard the song hits at each cut from it."""
    a, how = decode(path)
    if a is None:
        return {"ok": False, "reason": how, "duration": 0, "tempo": 0, "period": 0, "beats": [], "energy": []}
    dur = len(a) / SR
    if len(a) < HOP:                     # nothing came out (a damaged or half-downloaded file): say so, never crash
        return {"ok": False, "reason": "there's no sound in that file (it may be damaged or only partly downloaded)",
                "duration": round(dur, 3), "tempo": 0, "period": 0, "beats": [], "energy": [], "how": how}
    bands, full = envelopes(a)
    o = onset_strength(bands)
    period = tempo_period(o)
    if not period:
        return {"ok": False, "reason": "the song is too short to find a beat", "duration": round(dur, 3),
                "tempo": 0, "period": 0, "beats": [], "energy": [], "how": how}
    cap = capcut_beats(beat_file) if beat_file else None
    if cap:
        times, pos, kept = cap
        hops = [t * FPS for t in times]
        gaps = sorted(times[i + 1] - times[i] for i in range(len(times) - 1))
        per_s = gaps[len(gaps) // 2]
        out = {"ok": True, "duration": round(dur, 3), "tempo": round(60 / per_s, 1), "period": round(per_s, 4),
               "beats": [round(t, 3) for t in times], "bar_pos": pos, "meter": max(pos),
               "energy": energy_per_beat(full, hops), "how": how, "beats_from": "capcut"}
        if kept:                         # round 26: a steady beat they picked (timing_fix.py keep): its quiet beats are fair cuts
            out["pulse"] = {"bpm": kept[0], "phase": kept[1], "was": None}
        if keep_onset:
            out["onset"] = o
            out["onset_low"] = onset_strength(bands[:2])     # round 24: the kick and bass, for the song's own hits
        return out
    steady = steady_pulse(o, 60 * FPS / period)       # round 25: the beat you tap along to, when the tempo read is off
    if steady:
        bpm_, ph = steady
        per_h = 60 * FPS / bpm_
        tracked = []
        h = ph * FPS
        while h < len(o):
            tracked.append(int(round(h)))
            h += per_h
    else:
        tracked = track(smooth(o, period), period)
    if len(tracked) < 4:
        return {"ok": False, "reason": "no steady beat (the song may be too quiet or too free-form)",
                "duration": round(dur, 3), "tempo": 0, "period": 0, "beats": [], "energy": [], "how": how}
    gaps = sorted(tracked[i + 1] - tracked[i] for i in range(len(tracked) - 1))
    per = gaps[len(gaps) // 2] if not steady else 60 * FPS / steady[0]
    hops = fill_gaps(tracked, per, len(o)) if not steady else [steady[1] * FPS + k * per for k in range(int((len(o) - steady[1] * FPS) / per) + 1)]
    beats = [round(h / FPS, 3) for h in hops]
    o_low = onset_strength(bands[:2])
    m, one = meter_and_one(accents(o_low, o, hops))
    pos = [((i - one) % m) + 1 for i in range(len(beats))]
    out = {"ok": True, "duration": round(dur, 3), "tempo": round(60 * FPS / per, 1),
           "period": round(per / FPS, 4), "beats": beats, "bar_pos": pos, "meter": m,
           "energy": energy_per_beat(full, hops), "how": how, "beats_from": "ours",
           "pulse": ({"bpm": steady[0], "phase": round(steady[1], 3), "was": round(60 * FPS / period, 1)} if steady else None)}
    if keep_onset:
        out["onset"] = o
        out["onset_low"] = o_low                             # round 24: the kick and bass, for the song's own hits
    return out


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    res = analyze(sys.argv[1])
    if "--json" in sys.argv:
        print(json.dumps(res))
        sys.exit(0 if res["ok"] else 1)
    if not res["ok"]:
        print("No beat found:", res.get("reason"))
        sys.exit(1)
    print(f"{res['duration']:.1f} s · about {res['tempo']:.0f} beats a minute, {res['meter']} to a bar · "
          f"{len(res['beats'])} beats ({res['how']})")
    print(" ".join(f"{b:.2f}" for b in res["beats"][:32]) + (" ..." if len(res["beats"]) > 32 else ""))
