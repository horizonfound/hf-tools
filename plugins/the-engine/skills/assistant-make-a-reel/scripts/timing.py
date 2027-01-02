#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""
import copy
import hashlib
import json
import math
import os
import random
import re
import zlib

import beats_lite

VIBES = ("beat", "mixed", "calm", "build")
DEFAULT_PACE = "beat"
OLD_NAMES = {"fast": "beat", "steady": "calm"}
NAMES = {"beat": "On every beat", "mixed": "A little of everything", "calm": "Calm", "build": "Build"}
WORDS = {"beat": "one photo on every beat", "mixed": "a little of everything", "calm": "calm", "build": "building"}

EVEN_BPM = 100.0
MIN_SHOW = 0.45
W_HIT, W_DOWN = 0.6, 0.35
CLIP_OVERSHOOT = 0.2
W_EMPTY = 0.9
HIT_STANDS_OUT, HIT_AROUND, HIT_APART = 0.8, 1.5, 0.2
SNAP_PART, SNAP_MOST = 6, 0.09
HITS_AT_LEAST = 8
FELT_LEAST = 45.0
ON_CAPCUT_MARKS = True
CALM_PLAIN, CALM_LONGER, CALM_QUICKER = 8, 12, 4
CALM_CHOICES = [4, 6, 8, 12, 16]
CALM_ODD_COST, CALM_ONE_BEAT_COST = 0.45, 3.0
BUILD_STAGES = (6, 4, 2)
BUILD_CHOICES = [2, 4, 6, 8]
MIXED_HOLD_EVERY, MIXED_HOLD, MIXED_LONGER_LEAST = 4, 8, 6
MIXED_CHOICES = [2, 4, 6, 8, 12]
HEAVY_FLASH, HEAVY_ONE = 0.62, 0.38
FLASH_LEAST = 0.2
FLASH_OFF_HIT = 1.5
TICK_PART = 0.9
BUILD_FLASH = 2 / 30.0
BUILD_HOLD_MOST = 0.6
BUILD_AT_LEAST = 3
DROP_IN, DROP_HARDER, DROP_AFTER = 0.45, 1.4, 0.6
DROP_LOUDER = 4.0
DROP_GAP = 0.3
BUSY_HITS, BUSY_GAP, BUSY_STRONG = 4, 0.35, 0.6
OPENER_RULES_ON = False
KICK_TOP, HIT_MERGE, ONE_NEAR, AIM_COST = 0.25, 0.08, 0.09, 1.0
BEAT_NEAR, COUNTIN_LEAST, COUNTIN_SPAN, COUNTIN_JUMP, COUNTIN_WITHIN = 0.06, 3, 4, 2.0, 0.4
W_ONE, W_THREE = 0.5, 0.3
W_SILENT, COUNTIN_START = 0.9, 4.0
LATE, FIRM = 1.05, 0.1
LONGEST_PHOTO = 6.0
AIM_STRETCH = 1.6
GAP_MOST = 8.0
OPENER_RULES = {"beat_opener": (4, [2, 4, 6], 0.6), "mixed_first": 4, "felt_first_last": 4}


def vibe_of(name):
    name = (name or "").strip().lower()
    name = OLD_NAMES.get(name, name)
    return name if name in VIBES else None


class Grid:

    def __init__(self, T, P, HIT, ENERGY, period, tempo, meter, info, song, beats_from=None, ON=None, hits=None):
        self.T, self.P, self.HIT, self.ENERGY = T, P, HIT, ENERGY
        self.ON = ON if ON is not None else [1] * len(T)
        self.hits = hits or []
        self.period, self.half = period, period / 2
        self.tempo, self.meter, self.info, self.song, self.beats_from = tempo, meter, info, song, beats_from
        self.TICK = [1] * len(T)
        self.drop = None
        self.BUSY = [0] * len(T)
        self.busy = []
        self.cut_hits = []
        self.countin = None
        self.steady = False
        self.felt = False


def rank(v):
    if not v:
        return []
    order = sorted(range(len(v)), key=lambda k: v[k])
    out = [0.0] * len(v)
    for r, k in enumerate(order):
        out[k] = r / max(1, len(v) - 1)
    return out


def audible_hits(o, fps=None):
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


HEARD_SHAPE, HEARD_MOST = 1, 200
_OURS = {}


def _heard_file(path, beat_file):
    if os.environ.get("STUDIO_SONGS_HEARD_FOR_TESTS") == "off":
        return None
    if not _OURS:
        here = os.path.dirname(os.path.abspath(__file__))
        mark = hashlib.sha256()
        for n in ("timing.py", "beats_lite.py", "sound.py"):
            with open(os.path.join(here, n), "rb") as h:
                mark.update(h.read())
        _OURS["mark"] = mark.hexdigest()
    st = os.stat(path)
    key = hashlib.sha256("|".join([str(HEARD_SHAPE), _OURS["mark"], os.path.abspath(path), str(st.st_size), str(st.st_mtime_ns)])
                         .encode("utf-8", "surrogatepass"))
    if beat_file:
        with open(beat_file, "rb") as h:
            key.update(b"|beats|" + h.read())
    home = os.environ.get("STUDIO_HOME") or os.path.expanduser("~/.studio")
    return os.path.join(home, "songs-heard", key.hexdigest()[:32] + ".json")


def _heard_grid(got):
    def nums(v):
        return isinstance(v, list) and all(type(x) in (int, float) and math.isfinite(x) for x in v)
    if not isinstance(got, dict) or got.pop("v", None) != HEARD_SHAPE:
        return None
    fresh = Grid([], [], [], [], 1.0, 0, 4, {}, None)
    if set(got) != set(fresh.__dict__) or not nums(got["T"]) or not got["T"]:
        return None
    if any(not nums(got[k]) or len(got[k]) != len(got["T"]) for k in ("P", "HIT", "ENERGY", "ON", "BUSY", "TICK")):
        return None
    if not nums([got["period"], got["half"], got["tempo"], got["meter"]]) or got["period"] <= 0 or got["half"] <= 0:
        return None
    info = got["info"]
    if not isinstance(info, dict) or any(not nums(info.get(k)) for k in ("beats", "bar_pos", "energy")) \
            or not nums([info.get("duration"), info.get("period")]) or not nums(got["hits"]):
        return None
    if any(not isinstance(got[k], list) or any(not nums(x) or len(x) < least for x in got[k])
           for k, least in (("cut_hits", 2), ("busy", 3))):
        return None
    if got["countin"] is not None and not (nums(got["countin"]) and len(got["countin"]) == 2):
        return None
    fresh.__dict__.update(got)
    fresh.info["beats"] = fresh.T
    return fresh


def _keep_few(folder):
    found = []
    for n in os.listdir(folder):
        if re.fullmatch(r"[0-9a-f]{32}\.json|[0-9a-f]{16}\.pickle", n):
            f = os.path.join(folder, n)
            try:
                found.append((os.stat(f).st_mtime, f))
            except OSError:
                pass
    for _, f in sorted(found, reverse=True)[HEARD_MOST:]:
        try:
            os.remove(f)
        except OSError:
            pass


def song_grid(path, beat_file=None):
    f = None
    try:
        f = _heard_file(str(path), str(beat_file) if beat_file else None)
        if f:
            with open(f, encoding="utf-8") as h:
                got = _heard_grid(json.load(h))
            if got is not None:
                try:
                    os.utime(f)
                except OSError:
                    pass
                return got, None
    except (OSError, ValueError, TypeError, KeyError, RecursionError, OverflowError):
        pass
    grid, why = _song_grid(path, beat_file)
    if grid is not None and f:
        tmp = f + ".%d" % os.getpid()
        try:
            os.makedirs(os.path.dirname(f), exist_ok=True)
            with open(tmp, "w", encoding="utf-8") as h:
                json.dump(dict(grid.__dict__, v=HEARD_SHAPE), h)
            os.replace(tmp, f)
            _keep_few(os.path.dirname(f))
        except (OSError, ValueError, TypeError):
            try:
                os.remove(tmp)
            except OSError:
                pass
    return grid, why


def _song_grid(path, beat_file=None):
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
    if felt:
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
    for t in nb:
        h = int(round(t * beats_lite.FPS))
        hits.append(max(o[max(0, h - 2):h + 3], default=0.0) if o else 0.0)
    half = i["period"] / 2
    heard = audible_hits(o) if o else []
    ON, hit_times = None, []
    if len(heard) >= HITS_AT_LEAST:
        hit_times = [round(t, 4) for t, _ in heard]
        ON = onto_hits(nb, hit_times, half * 2,
                       move=not ((ON_CAPCUT_MARKS and i.get("beats_from") == "capcut") or i.get("pulse")))
    info = {"beats": nb, "bar_pos": pos, "energy": en, "duration": i.get("duration", 0), "period": half}
    g = Grid(nb, pos, rank(hits or [0.0] * len(nb)), rank(en or [0.0] * len(nb)), half * 2,
             i.get("tempo") or 0, i.get("meter") or 4, info, str(path), i.get("beats_from"), ON, hit_times)
    g.felt = felt
    g.steady = bool(i.get("pulse"))
    if o:
        nz = sorted(x for x in o if x > 0)
        typical = nz[int(len(nz) * 0.7)] if nz else 0.0
        g.TICK = []
        for t in nb:
            h = int(round(t * beats_lite.FPS))
            near = max(o[max(0, h - 3):h + 4], default=0.0)
            g.TICK.append(1 if typical and near >= TICK_PART * typical else 0)
    if o:
        beats_ = [t for t, q in zip(nb, pos) if q]
        heard_ = song_hits(o, i.get("onset_low") or [])
        near_ = ONE_NEAR if felt else BEAT_NEAR
        bp_ = [p_ for p_ in pos if p_]
        g.countin = count_in(beats_, bp_, i.get("energy") or [], beat_hits(heard_, beats_, near_), dur, i.get("meter") or 4)
        g.cut_hits = beat_hits(heard_, beats_, near_, start=g.countin[0] if g.countin else None, bar_pos=bp_)
    if o and not felt:
        g.busy = busy_runs(audible_hits(o))
        for j, t in enumerate(nb):
            g.BUSY[j] = 1 if any(a - 0.05 <= t <= z + 0.05 for a, z, _ in g.busy) else 0
    if key:
        _GRIDS[key] = g
    return g, None


def felt_in_ones(info):
    return (info.get("beats_from") != "capcut" and info.get("meter") == 3 and bool(info.get("tempo"))
            and float(info["tempo"]) / 3.0 >= FELT_LEAST)


def felt_bars(n):
    return [(k % 4) + 1 for k in range(n)]


def felt_holds(c, first=False, last=False):
    out = {}
    for h, k in c:
        f = 2 * max(1, math.ceil(h / 4))
        if (first or last) and OPENER_RULES_ON:
            f = max(OPENER_RULES["felt_first_last"], f)
        out[f] = min(k, out.get(f, k))
    return sorted(out.items(), key=lambda x: x[1])


def song_hits(o, o_low, ones=None, fps=None):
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
            continue
        begun = True
        pt = (round(b, 4), (0.05 + 0.95 * best[1]) if best is not None else 0.0, (bar_pos[n_] if bar_pos else 0))
        if not out or pt[0] - out[-1][0] > 0.05:
            out.append(pt)
    return out


def count_in(beats, bar_pos, energy, heard, dur, meter=4):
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
    ht = [h[0] for h in heard if h[1] > 0]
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
        run -= run % meter
    if beats[at - run] > COUNTIN_START:
        return None
    return (round(beats[at - run], 3), round(beats[at], 3))


def busy_runs(heard):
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
    period = 60.0 / bpm
    half = period / 2
    T = [k * half for k in range(1200)]
    P = [((k // 2) % 4) + 1 if k % 2 == 0 else 0 for k in range(1200)]
    return Grid(T, P, [0.0] * len(T), [0.5] * len(T), period, bpm, 4, None, None)


def _names(items):
    if all(x.get("kind", "photo") == "photo" for x in items):
        return ["%d photos" % len(items)]
    return [os.path.basename(str(x["path"])) for x in items]


def seed_for(items, vibe, variation=0):
    return zlib.crc32(("|".join(_names(items)) + f"#{vibe}#{variation}").encode())


def _costs(target, choices, k=0.5):
    return sorted(((h, k * abs(h - target) / max(target, 1)) for h in set(choices) | {target}), key=lambda x: x[1])


def _mixed_targets(n, seed):
    blocks = [[2, 2, 4, 2, 4], [2, 2, 4], [2, 4], [4, 2, 2], [2, 2, 2, 4], [2, 4, 2], [2, 2]]
    pick = random.Random(seed)
    out, last = [], None
    while len(out) < n:
        b = pick.choice([x for x in blocks if x is not last])
        out += b
        last = b
    return out[:n]


def _beat_targets(n, seed):
    blocks = [[2, 2, 4], [2, 4], [4, 2], [2, 4, 2], [4, 2, 2]]
    pick = random.Random(seed + 7)
    out, last = [], None
    while len(out) < n:
        ok = [x for x in blocks if x is not last and not (out[-2:] == [2, 2] and x[0] == 2)
              and not (out[-1:] == [2] and x[:2] == [2, 2])]
        b = pick.choice(ok or blocks)
        out += b
        last = b
    return out[:n]


def beat_plan(marks, seed):
    mix = _beat_targets(len(marks), seed)
    t = [6 if m == "+" else 2 if m == "-" else (OPENER_RULES["beat_opener"][0] if k == 0 and OPENER_RULES_ON else mix[k])
         for k, m in enumerate(marks)]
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
    try:
        import sound
        rate = 4000
        smp, _how = sound.decode(path, rate=rate)
    except Exception:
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
    if not grid.song or not grid.hits or not grid.T:
        return False
    end = grid.T[-1]
    return sum(1 for t in grid.hits if t >= end - 1.0) >= 2


def heaviness(grid, at):
    if at is None or not grid.song or at >= len(grid.HIT):
        return 0.5
    w = range(at, min(len(grid.HIT), at + 4))
    hit = sum(grid.HIT[j] for j in w) / len(w)
    if not grid.hits:
        return hit
    dense = sum(grid.ON[j] for j in w) / len(w)
    return 0.5 * hit + 0.5 * dense


def _whole_beats(c, period, flash=False):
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
    period = grid.period
    photos = [k for k, x in enumerate(items) if x["kind"] == "photo"]
    n = len(photos)
    mix = _mixed_targets(n, seed)
    beat_t = beat_plan([x.get("mark") or "" for x in items if x["kind"] == "photo"], seed)
    out = []
    pk = 0
    at = j0
    for idx, x in enumerate(items):
        if x["kind"] == "clip":
            card = float(x["seconds"])
            if x.get("length") is not None:
                card = max(0.0, min(card, float(x["length"]) - float(x.get("src") or 0.0)))
            if x.get("keep_by"):
                most = max(1, int((_footage(x) + CLIP_OVERSHOOT + 1e-6) / period))
                k = min(most, max(1, int(float(x["keep"]) / period + 0.5)))
                out.append([(2 * k, 0.0)] + [(2 * j, 3.0) for j in (k - 1, k + 1) if 1 <= j <= most])
                if at is not None:
                    at += 2 * k
                continue
            kmax = max(1, int((card + 0.02) / period))
            if card <= 4.2:
                floor_s = 2.95 if idx == 0 else 1.95
                kmin = min(kmax, max(2, math.ceil(floor_s / period)))
            else:
                kmin = max(1, kmax - 1)
            out.append([(2 * k, 0.5 * (kmax - k)) for k in range(kmax, kmin - 1, -1)])
            if at is not None:
                at += 2 * kmax
            continue
        if x.get("near"):
            c = _costs(x["near"], [max(1, x["near"] - 2), x["near"] + 2], 2.0)
            if x.get("firm"):
                c = [(h, 0.0 if h == x["near"] else FIRM) for h, _ in c]
            c = _whole_beats(c, period, flash=vibe in ("beat", "mixed"))
            out.append(c)
            pk += 1
            if at is not None:
                at += c[0][0]
            continue
        last = idx == len(items) - 1
        first = idx == 0
        mark = x.get("mark") or ""
        frac = pk / max(1, n)
        hv = heaviness(grid, at)
        busy = (at is not None and at < len(grid.BUSY) and grid.BUSY[at] == 1 and vibe in ("beat", "mixed"))
        if vibe == "beat":
            if mark == "+":
                t, c = 6, _costs(6, [2, 4, 6, 8], 0.8)
            elif mark == "-":
                t, c = 2, _costs(2, [2], 1.0)
            elif first and OPENER_RULES_ON:
                h0, ch0, k0 = OPENER_RULES["beat_opener"]
                t, c = h0, _costs(h0, ch0, k0)
            else:
                t = beat_t[pk]
                c = _costs(t, [2, 4], 0.9)
            if mark == "-" and busy:
                t, c = 1, _costs(1, [1, 2], 0.6)
            elif mark != "+" and busy:
                c = c + [(1, 0.5)]
        elif vibe == "calm":
            t = {"+": CALM_LONGER, "-": CALM_QUICKER}.get(mark, CALM_PLAIN)
            c = _costs(t, CALM_CHOICES, 1.0)
            c = sorted(((h, k + (CALM_ODD_COST if (h // 2) % 2 else 0)) for h, k in c), key=lambda x: x[1])
            c.append((2, CALM_ONE_BEAT_COST))
        elif vibe == "build":
            t = BUILD_STAGES[0] if frac < 1 / 3 else BUILD_STAGES[1] if frac < 2 / 3 else BUILD_STAGES[2]
            t = {"+": t + 2, "-": max(2, t - 2)}.get(mark, t)
            c = _costs(t, BUILD_CHOICES, 2.0)
        else:
            if not first and pk % MIXED_HOLD_EVERY == MIXED_HOLD_EVERY - 1:
                mix[pk] = MIXED_HOLD
            t = OPENER_RULES["mixed_first"] if first and OPENER_RULES_ON else mix[pk]
            if at is not None and at < len(grid.ENERGY):
                if grid.ENERGY[at] > 0.85 and t == 4:
                    t = 2
                elif grid.ENERGY[at] < 0.25 and t == 1:
                    t = 2
            t = {"+": max(MIXED_LONGER_LEAST, t * 2), "-": 2}.get(mark, t)
            if mark == "-" and busy:
                t = 1
            c = _costs(t, MIXED_CHOICES + ([1] if busy and mark != "+" else []), 0.9)
        if last:
            t = (6 if mark == "+" else 4) if vibe == "beat" else 8
            c = _costs(t, [4, 6, 8], 1.0)
            if vibe in ("beat", "mixed") and mark != "+" and ends_hitting(grid):
                t, c = 2, _costs(2, [2, 4, 6], 0.6)
        if getattr(grid, "felt", False):
            c = felt_holds(c, first=first, last=last)
            t = c[0][0]
        out.append(_whole_beats(c, period, flash=vibe in ("beat", "mixed") and not last))
        pk += 1
        if at is not None:
            at += t
    return out


def plan_holds(items, grid, vibe, seed, j0, j_end):
    cand = candidates(items, grid, vibe, seed, j0)
    INF = float("inf")
    HIT, P, ON = grid.HIT, grid.P, grid.ON
    best = {j0: (0.0, None, None)}
    layers = [best]
    for i, x in enumerate(items):
        nxt = {}
        for j, (c0, _, _) in best.items():
            for h, hc in cand[i]:
                e = j + h
                if e > j_end or not _within(x, grid.T[j], grid.T[e], grid.period):
                    continue
                c = c0 + hc + _late(x, grid.T[e], grid.period) - W_HIT * HIT[e] + (0 if ON[e] else W_EMPTY)
                if h == 1 and not _flash_ok(grid, e):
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
    B = getattr(grid, "BUSY", None) or []
    return 0 < e < len(B) and B[e] == 1 and B[e - 1] == 1 and grid.ON[e] == 1


def _fits_its_pace(holds, grid, vibe, j0):
    least = {"calm": 4, "build": 2}.get(vibe, 2)
    if getattr(grid, "felt", False):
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


def _times_of(got, grid):
    if got.get("times"):
        return list(got["times"])
    out, e = [grid.T[got["j0"]]], got["j0"]
    for h in got["holds"]:
        e += h
        out.append(grid.T[e])
    return out


def _next_beat(grid, a, b):
    want = a + grid.period * max(1, math.ceil(MIN_SHOW / grid.period - 1e-6))
    lo, hi = max(a + MIN_SHOW, want - 0.3 * grid.period), min(b - 0.5 * grid.period, want + 0.35 * grid.period)
    hits = [h[0] for h in (getattr(grid, "cut_hits", None) or []) if h[1] > 0 and lo - 1e-6 <= h[0] <= hi + 1e-6]
    beats = [t for t, q in zip(grid.T, grid.P) if q and lo - 1e-6 <= t <= hi + 1e-6]
    near = hits or beats
    return min(near, key=lambda t: abs(t - want)) if near else None


def plan(items, grid, vibe, song_start=None, variation=0, song_length=0.0, _j0=None):
    if any(x.get("keep") for x in items):
        for loose in (0.55, 1.1):
            got = _plan_marks([dict(x, seconds=x["keep"], keep_by=loose) if x.get("keep") else x for x in items],
                              grid, vibe, song_start, variation, song_length, _j0)
            if got["ok"] and not got.get("left_out") and _clips_fit(items, _times_of(got, grid)):
                return got
        items = [dict(x, keep=None) for x in items]
        return dict(_plan_marks(items, grid, vibe, song_start, variation, song_length, _j0), clips_free=True)
    return _plan_marks(items, grid, vibe, song_start, variation, song_length, _j0)


def _clips_fit(items, times, whole=False):
    at = [int(t * 30 + 1e-6) for t in times]
    return all(x["kind"] != "clip" or (b - a) / 30 <= _footage(dict(x, src=0.0) if whole else x) + CLIP_OVERSHOOT + 1e-6
               for x, a, b in zip(items, at, at[1:]))


def _within(x, a, b, period):
    w = x.get("within")
    return w is None or (w[0] - 1e-6 <= b <= w[1] + 1e-6 and
                         (not x.get("firm") or -x["less"] * period <= b - a - x["firm"] <= 1.05 * period))


def _late(x, t, period, silent=False):
    return LATE * abs(t - x["due"]) / period + (0.6 if silent else 0.0) if x.get("within") else 0.0


def _rest(items, want, c, start, extra, grid, vibe, song_start, variation, song_length, seed, ends=None):
    at = min((j for j in range(len(grid.T)) if grid.P[j]), key=lambda j: abs(grid.T[j] - start), default=None)
    if at is None or abs(grid.T[at] - start) > 0.12:
        return None
    todo = list(extra)
    for x, secs in zip(items[c:], want[c:]):
        if x["kind"] == "photo":
            todo.append(dict(x, mark="", near=max(1, int(round(secs / grid.half)))))
        elif x.get("keep_by"):
            todo.append(dict(x, keep=secs) if ends else x)
        else:
            card = min(float(x["seconds"]), _footage(x))
            todo.append(dict(x, seconds=card, length=float(x.get("src") or 0.0) + card, keep=secs, keep_by=0.55))
    if ends:
        todo = [dict(x, within=w, due=w[2], **({"firm": secs, "less": 1.05} if x["kind"] == "photo" else {}))
                for x, w, secs in zip(todo, ends, want[c:])]
        if "less" in todo[-1]:
            todo[-1]["less"] = 0.55
    for loose in (None, 1.1):
        if loose:
            todo = [dict(x, keep_by=max(loose, x["keep_by"])) if x.get("keep_by") else x for x in todo]
        got = _plan(todo, grid, vibe, song_start, variation, song_length, at, seed)
        if got["ok"] and not got.get("left_out"):
            times = _times_of(got, grid)
            if _clips_fit(todo, times):
                return times
    return None


def _longer_by_clips(items, cuts, want, longer, grid, vibe, song_start, variation, song_length, seed):
    end, own = len(items) - 1, {}
    for k in longer:
        c = next((j for j in range(k + 1, len(items)) if items[j]["kind"] == "clip" or j == end), len(items))
        turn = k - 1 if k == end and k and items[k - 1]["kind"] == "photo" else c - 1
        secs = 2 * grid.period if k == end and turn == k else want[turn]
        more = dict(items[turn], mark="", near=max(1, int(round(secs / grid.half))))
        new = _rest(items, want, c, cuts[c], [more], grid, vibe, song_start, variation, song_length, seed)
        if new is None:
            return None, None
        own[k] = cuts[k + 1] - cuts[k]
        turns = want[:c] + [secs]
        want = turns[:k] + [turns[k] + turns[k + 1]] + turns[k + 2:] + want[c:]
        cuts = cuts[:k + 1] + cuts[k + 2:c + 1] + new[1:]
    return cuts, own


def _frame(t):
    return int(round(t, 4) * 30 + 1e-6)


def _tail(grid, t, song_length):
    left = float(song_length or 0.0) - t if grid.song else 0.0
    return left if 0 < left <= 3 else 0.0


def _too_long(a, b):
    return _frame(b) - _frame(a) > int(LONGEST_PHOTO * 30)


def _beats(grid):
    return [h[0] for h in (getattr(grid, "cut_hits", None) or [])] or [t for t, q in zip(grid.T, grid.P) if q]


def _longest_end(grid, a, least, by=1e9):
    return max((t for t in _beats(grid) if t - a >= least and t <= by and not _too_long(a, t)), default=None)


def _sooner(items, was, own, grid, vibe, song_start, variation, song_length, seed):
    want, last = [b - a for a, b in zip(was, was[1:])], len(items) - 1
    beats = _beats(grid)
    cuts, gave = list(was), 0.0
    for k, x in enumerate(items):
        if x["kind"] != "photo" or not (k in own or (x.get("mark") == "-" and k < last)):
            continue
        if k in own:
            if not _too_long(cuts[k], cuts[k + 1]):
                continue
            q = (_longest_end(grid, cuts[k], own[k] + 0.5 * grid.period, cuts[k + 1] + 0.001)
                 or _longest_end(grid, cuts[k], own[k] + 0.5 * grid.period)
                 or _longest_end(grid, cuts[k], max(MIN_SHOW, own[k] - 1.05 * grid.period)))
            if q is None:
                continue
        else:
            q = _next_beat(grid, cuts[k], cuts[k + 1])
        if q is None:
            q = cuts[k + 1]
            if want[k] - (q - cuts[k]) < 0.3 * grid.period:
                continue
        gave += max(0.0, want[k] - (q - cuts[k]))
        c, aim = k + 1, [t - gave for t in was[k + 2:]]
        loose = [1.05] * (len(aim) - 1) + [0.55]
        ends = [(t - by * grid.period, min(t + by * grid.period, old + 0.001), t) for t, by, old in zip(aim, loose, cuts[c + 1:])]
        new = _rest(items, want, c, q, [], grid, vibe, song_start, variation, song_length, seed, ends)
        cuts[c:] = [q] + (new[1:] if new and _clips_fit(items[c:], [q] + new[1:], whole=True) else
                          _one_by_one(items[c:], want[c:], q, aim, cuts[c + 1:], beats, grid))
    return cuts


def _one_by_one(items, want, at, aim, old, beats, grid):
    out = []
    for x, secs, t, was in zip(items, want, aim, old):
        least, most = max(MIN_SHOW - 0.05, secs - 1.05 * grid.period), secs + 1.05 * grid.period
        if x["kind"] == "clip":
            least, most = MIN_SHOW, max(secs, min(float(x["seconds"]), _footage(x))) + 0.01
        ok = [b for b in beats if least <= b - at <= most and b <= was + 0.001 and _clips_fit([x], [at, b], whole=True)]
        if not ok and x["kind"] == "clip":
            ok = [b for b in beats if most < b - at <= secs + 1.05 * grid.period and b <= was + 0.001 and _clips_fit([x], [at, b], whole=True)][:1]
        at = min(ok, key=lambda b: (abs(b - t), b)) if ok else min(at + secs - (1 / 30 if x["kind"] == "clip" else 0.0), was)
        out.append(at)
    return out


def _footage(x):
    return float(x["length"]) - float(x.get("src") or 0.0) if x.get("length") is not None else 1e9


def _plan_marks(items, grid, vibe, song_start=None, variation=0, song_length=0.0, _j0=None):
    seed = seed_for(items, vibe, variation)
    marked = [k for k, x in enumerate(items) if x["kind"] == "photo" and x.get("mark")]
    plain = [dict(x, mark="") if x["kind"] == "photo" else x for x in items]
    base = _plan(plain, grid, vibe, song_start, variation, song_length, _j0, seed)
    if not marked or not base["ok"] or base.get("left_out"):
        return base
    longer = [k for k in marked if items[k]["mark"] == "+"]
    got, held, slots = base, [], None
    times, own = None, {}
    if longer and any(x["kind"] == "clip" for x in items):
        now = _times_of(base, grid)
        times, own = _longer_by_clips(items, now, [b - a for a, b in zip(now, now[1:])], longer, grid, vibe, song_start, variation,
                                      song_length, seed)
        if times is not None:
            longer = []
    elif longer and all(x["kind"] == "photo" for x in items):
        end = _times_of(base, grid)
        at = min((j for j in range(len(grid.T)) if grid.P[j]), key=lambda j: abs(grid.T[j] - end[-1]), default=None)
        if at is not None and abs(grid.T[at] - end[-1]) <= 0.12:
            extra = [dict(x) for x in (plain * 2)[:len(longer)]]
            try_ = _plan(extra, grid, vibe, song_start, variation, song_length, at, seed)
            if try_["ok"] and not try_.get("left_out"):
                held, slots, longer = list(longer), end + _times_of(try_, grid)[1:], []
    while longer:
        more = []
        for k, x in enumerate(plain):
            more += [x, dict(x)] if k in longer else [x]
        try_ = _plan(more, grid, vibe, song_start, variation, song_length, base["j0"], seed)
        if try_["ok"] and not try_.get("left_out") and _clips_fit(more, _times_of(try_, grid), whole=True):
            got, held = try_, list(longer)
            break
        longer = longer[:-1]
    if times is None:
        slots = slots or _times_of(got, grid)
        times, at, own = [slots[0]], 0, {}
        for k in range(len(items)):
            if k in held:
                own[k] = slots[at + 1] - slots[at]
            at += 2 if k in held else 1
            times.append(slots[at])
    last = len(items) - 1
    bare = _times_of(base, grid)
    last_alone = bare[-1] - bare[-2] + _tail(grid, bare[-1], song_length) if last in own else None
    own.pop(last, None)
    for k in sorted(own):
        alone = bare[k + 1] - bare[k]
        if not _too_long(times[k], times[k + 1]):
            continue
        for least in sorted({own[k], alone}, reverse=True):
            own[k] = least
            if _longest_end(grid, times[k], least + 0.5 * grid.period) is not None:
                break
        else:
            return _plan_marks([dict(x, mark="") if j == k else x for j, x in enumerate(items)], grid, vibe, song_start,
                               variation, song_length, _j0)
    cuts = _sooner(items, times, own, grid, vibe, song_start, variation, song_length, seed)
    gave = times[-1] - cuts[-1]
    holds = [max(1, int(round((b - a) / grid.half))) for a, b in zip(cuts, cuts[1:])]
    return {"ok": True, "holds": holds, "times": [round(t, 4) for t in cuts], "j0": got["j0"], "squeezed": got["squeezed"],
            "gave": round(gave, 4), "last_alone": last_alone}


def last_end(grid, start_f, end_f, alone, song_from, fps):
    most, alone_f = int(LONGEST_PHOTO * fps), int(round(alone * fps))
    if end_f - start_f <= most:
        return end_f
    on = [f for f in (int((t - song_from) * fps + 1e-6) for t in _beats(grid)) if start_f < f <= start_f + most]
    return min(end_f, max(max(on, default=start_f + most), start_f + alone_f))


def _plan(items, grid, vibe, song_start=None, variation=0, song_length=0.0, _j0=None, seed=0):
    song = grid.song
    j_end = len(grid.T) - 1 if song else len(grid.T) - 2
    natural = sum(c[0][0] for c in candidates(items, grid, vibe, seed))
    if _j0 is not None:
        j0 = _j0
    elif not song:
        j0 = 0
    elif song_start is not None:
        j0 = next((j for j in range(0, len(grid.T), 2) if grid.T[j] >= float(song_start) - 0.02), None)
    else:
        j0 = downbeat_at_or_after(grid, beats_lite.best_start(grid.info, natural * grid.half + grid.period))
    if j0 is None:
        j0 = downbeat_at_or_after(grid, 0) or 0
    if song and getattr(grid, "cut_hits", None):
        got = _plan_whole_on_hits(items, grid, vibe, seed, j0, song_length, natural)
        if _j0 is None and (not got["ok"] or got.get("left_out")):
            first_down = downbeat_at_or_after(grid, 0) or 0
            if first_down < j0:
                top = _plan_whole_on_hits(items, grid, vibe, seed, first_down, song_length, natural)
                if top["ok"] and (not got["ok"] or top.get("left_out", 0) < got["left_out"]):
                    got = top
        if got["ok"]:
            return got
    holds = plan_holds(items, grid, vibe, seed, j0, j_end) or []
    if not holds and song and _j0 is None:
        first_down = downbeat_at_or_after(grid, 0) or 0
        if first_down < j0:
            j0 = first_down
            holds = plan_holds(items, grid, vibe, seed, j0, j_end) or []
    kept, left = None, 0
    if song and (not holds or not _fits_its_pace(holds, grid, vibe, j0)):
        holds = []
        kept = list(range(len(items)))
        while not holds or not _fits_its_pace(holds, grid, vibe, j0):
            ph = [k for k in kept if items[k]["kind"] == "photo"]
            if len(ph) <= 1:
                kept, left = None, 0
                holds = plan_holds(items, grid, vibe, seed, j0, j_end) or []
                break
            kept.remove(ph[-1])
            left += 1
            holds = plan_holds([items[k] for k in kept], grid, vibe, seed, j0, j_end) or []
        if holds:
            return {"ok": True, "holds": holds, "j0": j0, "squeezed": False, "kept": kept, "left_out": left}
    if not holds:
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
    here = sum(c[0][0] for c in candidates(items, grid, vibe, seed, j0))
    squeezed = j0 + here > j_end and sum(holds) < 0.85 * natural
    return {"ok": True, "holds": holds, "j0": j0, "squeezed": squeezed}


def beats_line(items, holds):
    return "Beats per piece: " + ", ".join(("clip " if x["kind"] == "clip" else "")
                                           + (str(h // 2) if h % 2 == 0 else f"{h / 2:g}") for x, h in zip(items, holds))


def hits_line(grid, j0, holds):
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
    if not grid.song or not grid.hits or len(holds) < 2:
        return None
    cuts, e = [], j0
    for h in holds:
        e += h
        cuts.append(e)
    return f"Real hits: {sum(grid.ON[c] for c in cuts[:-1])} of {len(cuts) - 1} cuts land on a hit you can hear."


def kind_note(items, vibe, song, song_length=0.0):
    n_ph = sum(1 for x in items if x["kind"] == "photo")
    n_cl = len(items) - n_ph
    what = f"all {n_ph} photos" + (f" and your clip{'s' if n_cl != 1 else ''}" if n_cl else "")
    if song:
        return (f"Your song is only {song_length or 0:.0f} seconds, so I kept {what} and made "
                f"{NAMES.get(vibe, 'the vibe')} quicker to fit. A longer song, or fewer photos, gives it more room.")
    return f"I kept {what} and made it quicker to keep it short."


def describe(items, beats, period, vibe):
    photo_secs = [b * period for x, b in zip(items, beats) if x["kind"] == "photo"]
    mid = [b * period for k, (x, b) in enumerate(zip(items, beats))
           if x["kind"] == "photo" and 0 < k < len(items) - 1]
    secs = mid or photo_secs or [b * period for b in beats]
    return WORDS[vibe], round(min(secs), 1), round(max(secs), 1)


def _busy_at(grid, t):
    return any(a - 0.05 <= t <= z + 0.05 for a, z, _ in (getattr(grid, "busy", None) or []))


def plan_on_hits(items, grid, vibe, seed, j0, t_end):
    return (plan_on_hits_once(items, grid, vibe, seed, j0, t_end)
            or plan_on_hits_once(items, grid, vibe, seed, j0, t_end, gaps=True))


def plan_on_hits_once(items, grid, vibe, seed, j0, t_end, gaps=False):
    cand = candidates(items, grid, vibe, seed, j0)
    half, period = grid.half, grid.period
    t0 = grid.T[j0]
    meter = grid.meter or 4
    def strong(q):
        return W_ONE if q == 1 else (W_THREE if q == 3 and meter == 4 else 0.0)
    pts = [(t0, 0.0, 0.0)] + [(h[0], h[1], strong(h[2] if len(h) > 2 else 0))
                              for h in grid.cut_hits if t0 + 0.05 < h[0] <= t_end + 1e-6]
    end_ok = [False] * len(pts)
    if t_end - pts[-1][0] > 0.05:
        pts.append((t_end, 0.0, 0.0))
        end_ok.append(True)
    T = [p_[0] for p_ in pts]
    S = [p_[1] for p_ in pts]
    ST = [p_[2] for p_ in pts]
    if not getattr(grid, "steady", False):
        ST = [st - (W_SILENT if s <= 0 and k and not end_ok[k] else 0.0) for k, (st, s) in enumerate(zip(ST, S))]
    F = [int(round(t, 4) * 30 + 1e-6) for t in T]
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
            if x.get("keep_by"):
                near = x["keep_by"] * period
                dmin, dmax = max(MIN_SHOW, float(x["keep"]) - near), min(float(x["keep"]) + near, _footage(x) + CLIP_OVERSHOOT)
            most_f = int((_footage(x) + CLIP_OVERSHOOT + 1e-6) * 30)
        quick = (not clip) and any(h == 1 for h, _ in aims) and half >= FLASH_LEAST
        ci = getattr(grid, "countin", None)
        nxt = {}
        for a, (c0, _) in best.items():
            far = dmax
            if gaps and not clip:
                near = next((T[b] - T[a] for b in range(a + 1, len(T)) if T[b] - T[a] >= MIN_SHOW - 1e-6
                             and (last or not end_ok[b])), 0.0)
                far = max(dmax, min(near + 1e-6, GAP_MOST))
            for b in range(a + 1, len(T)):
                d = T[b] - T[a]
                if d > far:
                    break
                if end_ok[b] and not last:
                    continue
                if not _within(x, T[a], T[b], period):
                    continue
                counting = (ci is not None and not clip and vibe in ("beat", "mixed") and ci[0] - 0.08 <= T[a] < ci[1] - 0.05
                            and T[b] <= ci[1] + 0.08)
                if clip:
                    if d < dmin or F[b] - F[a] > most_f:
                        continue
                elif d < MIN_SHOW - 1e-6 and not counting:
                    if not (quick and d >= FLASH_LEAST - 1e-6 and _busy_at(grid, T[a]) and _busy_at(grid, T[b])):
                        continue
                if counting:
                    aim = AIM_COST * abs(math.log2(max(d, 1e-3) / period))
                else:
                    aim = min(hc + AIM_COST * abs(math.log2(max(d, 1e-3) / max(h * half, 1e-6))) for h, hc in aims)
                if x.get("firm"):
                    aim = FIRM * abs(d - x["firm"]) / period
                elif x.get("near"):
                    aim += min(0.4, aim)
                c = c0 + aim + _late(x, T[b], period, ST[b] <= W_ONE - W_SILENT) - W_HIT * S[b] - ST[b]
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
    first = grid.cut_hits[0][0]
    quiet = [(t, 0.0, q) for t, q in zip(grid.T, grid.P) if q and grid.T[j0] + 0.05 < t < first - 0.05]
    if not quiet:
        return None
    g = copy.copy(grid)
    g.cut_hits = quiet + list(grid.cut_hits)
    return g


def _plan_whole_on_hits(items, grid, vibe, seed, j0, song_length, natural):
    dur = float((grid.info or {}).get("duration") or 0.0) or grid.T[-1]
    t_end = min(dur, float(song_length)) if song_length else dur
    times = plan_on_hits(items, grid, vibe, seed, j0, t_end)
    kept, left = None, 0
    if times is None:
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
    if not grid.song or len(times) < 3:
        return None
    hs = {round(h[0], 4) for h in getattr(grid, "cut_hits", []) if h[1] > 0}
    cuts = times[1:-1]
    return f"Real hits: {sum(1 for t in cuts if round(t, 4) in hs)} of {len(cuts)} cuts land on a hit you can hear."
