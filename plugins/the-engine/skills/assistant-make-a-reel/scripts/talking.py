#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""
import math

VIDEO_EXTS = (".mov", ".mp4", ".m4v")
SPOTS = ("full", "pip", "circle", "center", "corner")
ME_SPOTS = ("pip", "circle")
OLD_SPOTS = {"behind": "full", "top": "center"}
MOVES = ("", "punch", "zoom")
SPEEDS = (1.0, 1.25, 1.5, 2.0)

ZOOM_AMOUNT = {"zoom": {"subtle": 1.06, "medium": 1.12, "strong": 1.20},
               "punch": {"subtle": 1.075, "medium": 1.15, "strong": 1.24}}
ZOOM_AMOUNTS = ("subtle", "medium", "strong")
AMOUNT_DEFAULT = "medium"
ZOOM_PACE = {"zoom": ("quick", "whole"), "punch": ("instant", "push")}
PACE_DEFAULT = {"zoom": "whole", "punch": "instant"}
MOVE_SECS = {"quick": 1.0, "push": 0.35}


def ease(x):
    x = min(1.0, max(0.0, float(x)))
    return x * x * (3.0 - 2.0 * x)


def zoom_amount(z):
    z = z if isinstance(z, dict) else {}
    table = ZOOM_AMOUNT.get(z.get("kind")) or ZOOM_AMOUNT["zoom"]
    a = z.get("amount")
    return table[a] if isinstance(a, str) and a in table else table[AMOUNT_DEFAULT]


def zoom_pace(z):
    z = z if isinstance(z, dict) else {}
    kind = z.get("kind") if z.get("kind") in ZOOM_PACE else "zoom"
    p = z.get("pace")
    return p if isinstance(p, str) and p in ZOOM_PACE[kind] else PACE_DEFAULT[kind]


def zoom_move(z, span):
    pace = zoom_pace(z)
    if pace == "instant":
        return 0.0
    if pace == "whole":
        return float(span)
    return min(float(span), MOVE_SECS[pace])


def zoom_value(z, t, span):
    end = zoom_amount(z)
    move = zoom_move(z, span)
    if move <= 0:
        return end
    return 1.0 + (end - 1.0) * ease(t / move)
BIG = 10 ** 12

CONT = {"for", "the", "a", "an", "to", "and", "of", "with", "at", "in", "on", "my", "her", "his", "their", "our", "your",
        "i", "we", "so", "but", "or", "is", "was", "were", "that", "this", "like"}

RULES = """How to cut a talking reel: you're the editor of what they said, never the writer.
  KEEP their words and their order. Cut only: the warm-up and sign-off that aren't the story ("OK so this is my
  test", "the end"), restarts and false starts (keep the LAST, complete take: "Her kids were picking up. Her older
  kids. Her, her, her older kids were picking up the baby" keeps "her older kids were picking up the baby"), words
  said twice ("when when"), and filler that breaks the flow ("um", "uh", "like" when it's filler). Pauses close by
  themselves (anything over 0.45 s), so don't cut for those.
  NEVER cut to change what they meant, never stitch half-sentences into something they didn't say, and never add.
  When in doubt, keep it: they can cut more on the page in one click.
  Then tell them in one line what you took out, and that it's on the page to watch."""

PHOTO_RULES = """How to place photos in a talking reel: choosing and ordering photos is yours; the words are theirs.
  Put each photo with the words it shows when you can ("we were at the beach" -> the beach), otherwise the strongest
  frames, in a flow that changes one thing at a time (the curating rules). Leave the first line on them talking, so
  people meet them before the photos start. Mostly "pip" (full screen, them small in the corner) so they stay in the
  reel, with a few "full" where a photo should land on its own, and "center" now and then for a calmer beat.
  Anything named that you can see (toes, hands, paper boats) gets its own short stretch and one photo, starting on
  its word. Flash several ("ns", 3–6) only where nothing is named. Hold the last photo a moment.
  Never the same photo twice in a row, and don't use every photo. Cover kept words only, and no two stretches overlap.
  Then tell them in one line what you did, and that they can click any photo on the page to change it."""


def _num(v):
    if type(v) is int:
        return v if abs(v) <= BIG else None
    if type(v) is float and math.isfinite(v):
        return v
    return None


def _d(rec):
    return rec if isinstance(rec, dict) else {}


def _list(rec, key):
    v = _d(rec).get(key)
    return v if isinstance(v, list) else []


def _whole(v):
    if type(v) is int:
        return v if abs(v) <= BIG else None
    if type(v) is float and math.isfinite(v) and abs(v) <= BIG and v == int(v):
        return int(v)
    if isinstance(v, str):
        s = v.strip()
        body = s[1:] if s.startswith("-") else s
        if body and len(body) <= 12 and all(c in "0123456789" for c in body):
            return int(s)
    return None


def _pair(x):
    if isinstance(x, (list, tuple)) and len(x) == 2:
        a, b = _whole(x[0]), _whole(x[1])
        if a is not None and b is not None:
            return a, b
    return None


def heard(x):
    h = x.get("w0") if isinstance(x, dict) else None
    return h if isinstance(h, str) and h.strip() != "" else None


def _word_ok(x):
    return (isinstance(x, dict) and isinstance(x.get("w"), str) and (x["w"].strip() != "" or heard(x) is not None)
            and _num(x.get("start")) is not None and _num(x.get("end")) is not None)


def clean(words):
    out = []
    for x in words if isinstance(words, (list, tuple)) else []:
        if not _word_ok(x):
            continue
        conf = _num(x.get("conf"))
        one = {"w": x["w"], "start": round(float(x["start"]), 3), "end": round(float(x["end"]), 3),
               "conf": round(float(1 if conf is None else conf), 2)}
        if heard(x) is not None:
            one["w0"] = x["w0"]
        out.append(one)
    return out


def one_by_one(words):
    out, where = [], []
    for w in words:
        parts = w["w"].split()
        if len(parts) == 1 and parts[0].replace("\u2019", "'").rstrip(".,?!").lower() in ("'s", "'re", "'ll", "'d", "'ve", "'m", "n't", "'t") and out and "w0" not in w and "w0" not in out[-1]:
            out[-1] = dict(out[-1], w=out[-1]["w"].rstrip() + parts[0], end=w["end"])
            where.append((len(out) - 1, len(out) - 1))
            continue
        if len(parts) < 2 or "w0" in w:
            out.append(w)
            where.append((len(out) - 1, len(out) - 1))
            continue
        size, at, a = [len(p) + 1 for p in parts], w["start"], len(out)
        for n, p in enumerate(parts):
            end = w["end"] if n == len(parts) - 1 else round(at + (w["end"] - w["start"]) * size[n] / sum(size), 3)
            out.append(dict(w, w=p, start=at, end=end))
            at = end
        where.append((a, len(out) - 1))
    return out, where


def _words(rec):
    w = _d(rec).get("words")
    if isinstance(w, list) and all(_word_ok(x) for x in w):
        return w
    return clean(w)


def _sents(rec, words):
    s = _d(rec).get("sentences")
    n = len(words)
    if isinstance(s, list) and s:
        at, ok = 0, True
        for x in s:
            p = _pair(x)
            if p is None or p[0] != at or p[1] < p[0]:
                ok = False
                break
            at = p[1] + 1
        if ok and at == n:
            return [list(_pair(x)) for x in s]
    return sentences(words)


def sentences(words):
    words = words if isinstance(words, list) and all(_word_ok(x) for x in words) else clean(words)
    out, start = [], 0
    for i, w in enumerate(words):
        last = i == len(words) - 1
        gap = (words[i + 1]["start"] - w["end"]) if not last else 0
        word = w["w"].rstrip()
        runs_on = word.lower().strip(",.") in CONT
        if last or word.endswith((".", "?", "!")) or (gap >= 1.0 and i - start >= 5 and not runs_on):
            out.append([start, i])
            start = i + 1
        elif i - start >= 29:
            k = max(range(start + 7, i), key=lambda m: words[m + 1]["start"] - words[m]["end"])
            out.append([start, k])
            start = k + 1
    return out


def kept(rec):
    rec = _d(rec)
    n = len(_words(rec))
    keep = [True] * n
    for x in _list(rec, "cut"):
        p = _pair(x)
        if p is None:
            continue
        for i in range(max(0, p[0]), min(n - 1, p[1]) + 1):
            keep[i] = False
    return keep


def zooms(rec):
    rec = _d(rec)
    z = []
    for x in _list(rec, "zooms"):
        if not isinstance(x, dict) or x.get("kind") not in ("punch", "zoom"):
            continue
        a, b = _whole(x.get("a")), _whole(x.get("b"))
        if a is None or b is None:
            continue
        r = {"a": a, "b": b, "kind": x["kind"]}
        am, pc = x.get("amount"), x.get("pace")
        if isinstance(am, str) and am in ZOOM_AMOUNT[r["kind"]] and am != AMOUNT_DEFAULT:
            r["amount"] = am
        if isinstance(pc, str) and pc in ZOOM_PACE[r["kind"]] and pc != PACE_DEFAULT[r["kind"]]:
            r["pace"] = pc
        z.append(r)
    moves = rec.get("moves")
    if not z and isinstance(moves, dict) and moves:
        sents = _list(rec, "sentences")
        for k, v in moves.items():
            i = _whole(k)
            if isinstance(v, str) and v in ("punch", "zoom") and i is not None and 0 <= i < len(sents) and _pair(sents[i]):
                a, b = _pair(sents[i])
                z.append({"a": a, "b": b, "kind": v})
    return z


def _box(v):
    if isinstance(v, dict) and all(_num(v.get(k)) is not None for k in ("x", "y", "w")):
        return {"x": v["x"], "y": v["y"], "w": v["w"]}
    return None


def _video_name(v):
    if isinstance(v, str) and v and "/" not in v and "\\" not in v and "\x00" not in v and not v.startswith("."):
        return v
    return None


def shots(rec):
    rec = _d(rec)
    out = []
    for x in _list(rec, "shots"):
        if not isinstance(x, dict):
            continue
        a, b = _whole(x.get("a")), _whole(x.get("b"))
        if a is None or b is None:
            continue
        ns = [k for k in (_whole(n) for n in (x.get("ns") if isinstance(x.get("ns"), (list, tuple)) else [])) if k is not None and k >= 0]
        spot = x.get("spot") if isinstance(x.get("spot"), str) else None
        spot = OLD_SPOTS.get(spot, spot)
        v = _video_name(x.get("v"))
        frm = _num(x.get("from"))
        if (ns or v) and spot in SPOTS:
            out.append({"a": a, "b": b, "ns": [] if v else ns, "v": v, "from": float(frm or 0),
                        "spot": spot, "pos": _box(x.get("pos")), "me": _box(x.get("me"))})
    photos = rec.get("photos")
    if not out and isinstance(photos, dict) and photos:
        sents = _list(rec, "sentences")
        old = []
        for k, v in photos.items():
            i = _whole(k)
            n = _whole(v.get("n")) if isinstance(v, dict) else None
            if i is None or n is None or not (0 <= i < len(sents)) or not _pair(sents[i]):
                continue
            old.append((i, n, v.get("spot") if isinstance(v.get("spot"), str) else None))
        for i, n, spot in sorted(old, key=lambda t: t[0]):
            a, b = _pair(sents[i])
            spot = OLD_SPOTS.get(spot, spot) if isinstance(spot, str) and (spot in SPOTS or spot in OLD_SPOTS) else "full"
            out.append({"a": a, "b": b, "ns": [n], "v": None, "from": 0.0, "spot": spot, "pos": None, "me": None})
    return sorted(out, key=lambda x: x["a"])


def shot_spans(rec, pcs):
    out = []
    for x in shots(rec):
        on = [p for p in pcs if x["a"] <= p["words"][0] <= x["b"]]
        out.append({"at": on[0]["at"], "dur": round(on[-1]["at"] + on[-1]["dur"] - on[0]["at"], 3)} if on else None)
    return out


def pieces(rec, gap=None, pad_in=0.08, pad_out=0.14):
    rec = _d(rec)
    words = _words(rec)
    tight, heard_at = is_tight(rec), None
    if tight:
        heard_at = [(w["start"], w["end"]) for w in words]
        words = [dict(w, start=a, end=b) for w, (a, b) in zip(words, voiced(words, rec.get("quiet")))]
        gap = QUIET_GAP if gap is None else gap
    gap = GAP if gap is None else gap
    keep, sents = kept(rec), _sents(rec, words)
    n = len(words)
    sid = {}
    for k, (a, b) in enumerate(sents):
        for i in range(a, b + 1):
            sid[i] = k
    splits = set()
    for x in _list(rec, "splits"):
        if _whole(x) is not None:
            splits.add(_whole(x))
    speed = [1.0] * n
    for r in _list(rec, "speeds"):
        if not isinstance(r, dict):
            continue
        a, b, v = _whole(r.get("a")), _whole(r.get("b")), _num(r.get("v"))
        if a is None or b is None or v is None:
            continue
        for i in range(max(0, a), min(n - 1, b) + 1):
            speed[i] = float(v) if float(v) in SPEEDS else 1.0
    zoom = [None] * n
    for k, r in enumerate(zooms(rec)):
        for i in range(max(0, r["a"]), min(n - 1, r["b"]) + 1):
            zoom[i] = k
    shot = [None] * n
    for k, r in enumerate(shots(rec)):
        for i in range(max(0, r["a"]), min(n - 1, r["b"]) + 1):
            shot[i] = k
    out, cur = [], []
    for i, w in enumerate(words):
        if not keep[i]:
            if cur:
                out.append(cur)
                cur = []
            continue
        if cur and (w["start"] - words[cur[-1]]["end"] > gap or sid.get(i) != sid.get(cur[-1]) or i in splits
                    or speed[i] != speed[cur[-1]] or zoom[i] != zoom[cur[-1]] or shot[i] != shot[cur[-1]]):
            out.append(cur)
            cur = []
        cur.append(i)
    if cur:
        out.append(cur)
    res, at = [], 0.0
    for c in out:
        a = max(0.0, words[c[0]]["start"] - pad_in)
        b = words[c[-1]]["end"] + pad_out
        if tight:
            h0, h1 = heard_at[c[0]][0], heard_at[c[-1]][1]
            if words[c[0]]["start"] > h0:
                a = max(0.0, h0 - pad_in, a - QUIET_PAD)
            if words[c[-1]]["end"] < h1:
                b = min(h1 + pad_out, b + QUIET_PAD)
        nxt = c[-1] + 1
        if nxt < n and keep[nxt] and words[nxt]["start"] - words[c[-1]]["end"] <= gap:
            b = (words[c[-1]]["end"] + words[nxt]["start"]) / 2
        if res and a < res[-1]["to"]:
            a = res[-1]["to"]
        if b - a > 0.05:
            sp = speed[c[0]]
            res.append({"from": round(a, 3), "to": round(b, 3), "speed": sp, "zoom": zoom[c[0]], "sentence": sid.get(c[0]),
                        "words": c, "at": round(at, 3), "dur": round((b - a) / sp, 3)})
            at += (b - a) / sp
    if tight:
        res = _close_inside(res, words, quiet_list(rec.get("quiet")), pad_in + QUIET_PAD, pad_out + QUIET_PAD)
    return _move_edges(res, _words(rec), edges(rec), rec)


EDGE_REACH = 5.0
EDGE_LEAST = 0.05
EDGE_HAIR = 1e-6


def edges(rec):
    out = {}
    for x in _list(_d(rec), "edges"):
        if isinstance(x, dict) and x.get("side") in ("a", "b"):
            w, t = _whole(x.get("w")), _num(x.get("t"))
            if w is not None and w >= 0 and t is not None and t >= 0:
                out[(w, x["side"])] = float(t)
    return out


def _move_edges(res, words, eds, rec=None):
    if not eds or not res:
        return res
    info = (rec or {}).get("info") if isinstance((rec or {}).get("info"), dict) else {}
    length = _num(info.get("dur"))
    ends, starts, after = [None] * len(res), [None] * len(res), length if length else None
    for k in range(len(res) - 1, -1, -1):
        p, first, last = res[k], res[k]["words"][0], res[k]["words"][-1]
        a, b, to = eds.get((first, "a")), eds.get((last, "b")), p["to"]
        if b is not None and last < len(words) and words[last]["start"] + EDGE_LEAST - EDGE_HAIR <= b <= words[last]["end"] + EDGE_REACH:
            to = round(b, 3)
        if after is not None and to > after:
            to = round(max(after, p["to"]), 3)
        if a is not None and first < len(words) and words[first]["start"] - EDGE_REACH <= a <= words[first]["end"] - EDGE_LEAST + EDGE_HAIR:
            if to - round(a, 3) < 0.05 - EDGE_HAIR:
                to = p["to"]
            else:
                starts[k] = round(a, 3)
        ends[k] = to
        after = p["from"] if starts[k] is None else max(p["from"], starts[k])
    out = []
    for k, p in enumerate(res):
        q, lo = dict(p), out[-1]["to"] if out else 0.0
        q["from"], q["to"] = round(max(p["from"] if starts[k] is None else starts[k], lo), 3), ends[k]
        if q["to"] - q["from"] < 0.05 - EDGE_HAIR:
            q["from"], q["to"] = round(max(p["from"], lo), 3), p["to"]
        out.append(q)
    at = 0.0
    for q in out:
        q["at"], q["dur"] = round(at, 3), round((q["to"] - q["from"]) / q["speed"], 3)
        at += (q["to"] - q["from"]) / q["speed"]
    return out


GAP = 0.45
QUIET_GAP = 0.34
QUIET_TAIL = 0.12
QUIET_HEAD = 0.05
VOICE_LEAST = 0.06
QUIET_MOST = 20000
QUIET_PAD = 0.06
NOISE_MOST = 0.1
EARLY_MOST = 0.3


def is_tight(rec):
    rec = _d(rec)
    return rec.get("tight") is True and isinstance(rec.get("quiet"), list)


def quiet_list(quiet):
    out = []
    if not isinstance(quiet, list) or len(quiet) > QUIET_MOST:
        return out
    for x in quiet:
        if isinstance(x, (list, tuple)) and len(x) == 2:
            a, b = _num(x[0]), _num(x[1])
            if a is not None and b is not None and b > a >= 0:
                out.append((float(a), float(b)))
    out.sort()
    return out


def voiced(words, quiet):
    qs = quiet_list(quiet)
    out, k = [], 0
    for w in words:
        s, e = float(w["start"]), float(w["end"])
        a, b = s, e
        while k < len(qs) and qs[k][1] <= s:
            k += 1
        j = k
        while j < len(qs) and qs[j][0] < e:
            q0, q1 = qs[j]
            j += 1
            if q0 <= s + QUIET_HEAD and q1 >= e - QUIET_TAIL:
                a, b = s, e
                break
            if q0 <= s + QUIET_HEAD:
                a = max(a, min(q1, e))
            elif q1 >= e - QUIET_TAIL:
                b = min(b, max(q0, s))
        if b - a < VOICE_LEAST:
            a, b = s, e
        out.append((round(a, 3), round(b, 3)))
    return out


def _close_inside(res, words, qs, pad_in, pad_out):
    def sound_in(a, b):
        return (b - a) - sum(max(0.0, min(b, q1) - max(a, q0)) for q0, q1 in qs)

    out, early = [], None
    for k, p in enumerate(res):
        a, b = p["from"], p["to"]
        if early is not None:
            a, early = early, None
        holes = []
        for i in p["words"]:
            s, e = max(a, words[i]["start"]), min(b, words[i]["end"])
            for q0, q1 in qs:
                if q1 - q0 > QUIET_GAP and q0 >= s + VOICE_LEAST and q1 < e - 1e-9:
                    holes.append((q0, q1))
        if not holes:
            out.append(dict(p, **{"from": a}))
            continue
        holes.sort()
        spans = [[a, holes[0][0] + pad_out]]
        for j, (q0, q1) in enumerate(holes):
            spans.append([q1 - pad_in, holes[j + 1][0] + pad_out if j + 1 < len(holes) else b])
        has = [[] for _ in spans]
        for i in p["words"]:
            at = 0
            for j, sp in enumerate(spans):
                if sp[0] <= words[i]["start"] + 1e-9:
                    at = j
            has[at].append(i)
        kept_spans = []
        for j, sp in enumerate(spans):
            if has[j] or not kept_spans:
                kept_spans.append([sp[0], sp[1], has[j]])
                continue
            snd = sound_in(sp[0], sp[1])
            nxt = res[k + 1] if k + 1 < len(res) else None
            if snd < NOISE_MOST:
                continue
            if j == len(spans) - 1 and snd <= EARLY_MOST and nxt is not None and abs(nxt["from"] - b) < 1e-6:
                early = round(sp[0], 3)
                continue
            kept_spans[-1][1] = sp[1]
        for x, y, ws in kept_spans:
            out.append(dict(p, **{"from": round(x, 3), "to": round(y, 3), "words": ws}))
    at = 0.0
    for p in out:
        p["at"], p["dur"] = round(at, 3), round((p["to"] - p["from"]) / p["speed"], 3)
        at += (p["to"] - p["from"]) / p["speed"]
    return out


FILLER = ("um", "umm", "ummm", "uh", "uhh", "uhhh", "uhm", "erm", "hmm", "hm")
DOUBLE_OK = ("very", "really", "so", "no", "yes", "yeah", "bye", "ha", "haha", "that", "had", "far", "way", "super",
             "long", "big", "many", "much", "never", "ever", "wait", "okay", "ok", "oh", "go", "more", "little",
             "night", "knock", "blah", "now", "well", "please", "thank", "thanks", "wow", "yay", "love", "again")
NUMBER_WORDS = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven",
                "twelve", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety", "hundred",
                "thousand", "nineteen", "eighteen", "seventeen", "sixteen", "fifteen", "fourteen", "thirteen")
ECHO_JOINERS = ("and", "or", "by", "to", "after", "upon")
RESTART_MOST = 6
WARMUP_WITHIN = 30.0
WARMUP_SENTENCES = 3
_LEAD = r"(?:(?:ok|okay|alright|all right|so|and|um|uh|well|hi|hey|hello)\s+)*"
_TEST_TAIL = r"(?:test|testing|video|run|one|two|three|1|2|3)"
WARMUP = (
    _LEAD + r"(?:this is|it's|its|just|doing)\s+(?:just\s+)?(?:my|a|the)?\s*(?:quick\s+)?(?:test|testing)(?:\s+" + _TEST_TAIL + r")*",
    _LEAD + r"(?:my|a|the)?\s*(?:quick\s+)?(?:test|testing)(?:\s+" + _TEST_TAIL + r")+",
    _LEAD + r"(?:is|are)\s+(?:this|it|we|i)\s+(?:thing\s+)?(?:recording|rolling)(?:\s+(?:now|yet))?",
    _LEAD + r"is\s+this\s+thing\s+(?:on|working)(?:\s+(?:now|yet))?",
)
WARMUP_MAYBE = (
    _LEAD + r"(?:my|a|the|quick)?\s*(?:quick\s+)?(?:test|testing)",
    _LEAD + r"(?:is|are)\s+(?:this|it|we|i)\s+(?:on|working|live)(?:\s+(?:now|yet))?",
    _LEAD + r"(?:here we go|here goes|let's go|lets go|let's do this|lets do this|let's start|lets start|ready|"
            r"one two three|1 2 3|three two one|3 2 1)",
)
START_OVER = (
    _LEAD + r"(?:let me|let's|lets|i'm going to|im going to|i'll|ill|gonna)?\s*(?:just\s+)?start(?:ing)?\s+"
            r"(?:that|this|it)?\s*(?:over|again)(?:\s+again)?",
    _LEAD + r"(?:let me|i'm going to|im going to|i'll|ill|gonna)\s+(?:just\s+)?(?:try|do)\s+"
            r"(?:that|this|it)?\s*(?:over|again)(?:\s+again)?",
)
START_OVER_MAYBE = (
    _LEAD + r"(?:let's|lets)?\s*(?:just\s+)?(?:try|do)\s+(?:that|this|it)?\s*(?:over|again)(?:\s+again)?",
    _LEAD + r"take\s+(?:two|three|four|five|2|3|4|5)",
    _LEAD + r"one more time",
)
LEAD_WORDS = ("ok", "okay", "alright", "so", "and", "well", "hi", "hey", "hello")
AGAIN_WORDS = 2
WHY_WORDS = {"warm": "the warm-up", "filler": "filler words ({n})", "twice": "words said twice ({n})",
             "restart": "restarts ({n})"}
BY_RULE = "rule"


def plain_word(w):
    t = str(w).lower().replace("\u2019", "'").replace("\u2018", "'")
    return t.strip(" \t.,!?;:\"()[]{}\u2026\u2014\u2013-")


def _ends_sentence(w):
    return str(w).rstrip().endswith((".", "?", "!"))


def first_cut(words, sents=None):
    import re
    words = words if isinstance(words, list) and all(_word_ok(x) for x in words) else clean(words)
    n = len(words)
    if not n:
        return [], []
    sents = sents if sents else sentences(words)
    plain = [plain_word(w["w"]) for w in words]
    gone, counts = [False] * n, {"warm": 0, "filler": 0, "twice": 0, "restart": 0}

    def whole(pats, a, b):
        text = " ".join(t for t in plain[a:b + 1] if t)
        return bool(text) and any(re.fullmatch(p, text) for p in pats)

    def opening(a, b):
        ts = [t for t in plain[a:b + 1] if t]
        while ts and (ts[0] in LEAD_WORDS or ts[0] in FILLER):
            ts = ts[1:]
        return ts[:AGAIN_WORDS]

    def starts_again(k):
        if k + 1 >= len(sents):
            return False
        nxt = opening(*sents[k + 1])
        return len(nxt) == AGAIN_WORDS and any(opening(*sents[j]) == nxt for j in range(k))

    lead, run, clear = 0, 0, False
    for k, (a, b) in enumerate(sents[:WARMUP_SENTENCES]):
        if whole(WARMUP + START_OVER, a, b):
            clear = True
        elif not whole(WARMUP_MAYBE + START_OVER_MAYBE, a, b):
            break
        run = b + 1
    if clear:
        lead = run
    for k, (a, b) in enumerate(sents):
        if float(words[b]["end"]) > WARMUP_WITHIN:
            break
        if whole(START_OVER, a, b) or (whole(START_OVER_MAYBE, a, b) and starts_again(k)):
            lead = max(lead, b + 1)
    if 0 < lead < n:
        for i in range(lead):
            gone[i] = True
        counts["warm"] = 1

    for i in range(n):
        if not gone[i] and plain[i] in FILLER:
            gone[i] = True
            counts["filler"] += 1

    def is_number(t):
        return t in NUMBER_WORDS or (t != "" and all(c in "0123456789" for c in t))

    live = [i for i in range(n) if not gone[i] and plain[i]]
    at = 0
    while at < len(live):
        hit = 0
        for m in range(min(RESTART_MOST, (len(live) - at) // 2), 0, -1):
            one, two = live[at:at + m], live[at + m:at + 2 * m]
            if [plain[i] for i in one] != [plain[i] for i in two]:
                continue
            if all(plain[i] in DOUBLE_OK or is_number(plain[i]) for i in one):
                continue
            if m == 1 and _ends_sentence(words[one[0]]["w"]):
                continue
            nxt = live[at + 2 * m] if at + 2 * m < len(live) else None
            prv = live[at - 1] if at else None
            if m == 2 and any(plain[i] in ECHO_JOINERS for i in one) and (
                    (nxt is not None and plain[nxt] == plain[one[0]]) or (prv is not None and plain[prv] == plain[one[1]])):
                continue
            hit = m
            break
        if hit:
            for i in live[at:at + hit]:
                gone[i] = True
            counts["twice" if hit == 1 else "restart"] += 1
            at += hit
        else:
            at += 1

    if all(gone[i] or not plain[i] for i in range(n)):
        return [], []
    cut = []
    for i in range(n):
        if gone[i]:
            if cut and cut[-1][1] == i - 1:
                cut[-1][1] = i
            else:
                cut.append([i, i])
    why = [WHY_WORDS[k].format(n=counts[k]) for k in ("warm", "filler", "twice", "restart") if counts[k]]
    return cut, why


CIRCLE_FACE = 0.44
CIRCLE_ABOVE = 0.42
CIRCLE_NO_FACE = {"x": 0.5, "y": 0.40, "s": 1.0}
ME_CIRCLE_W = 0.34


def circle_crop(face, w, h):
    w, h = _num(w) or 0, _num(h) or 0
    if w <= 0 or h <= 0:
        return dict(CIRCLE_NO_FACE)
    most = min(w, h)
    ok = (isinstance(face, (list, tuple)) and len(face) == 4 and all(_num(v) is not None for v in face)
          and face[2] > 0 and face[3] > 0)
    if ok:
        fx, fy, fw, fh = (float(v) for v in face)
        side = min(most, max(fw * w / CIRCLE_FACE, fw * w * 1.2, fh * h * 1.2))
        cx = (fx + fw / 2) * w
        top = (fy - CIRCLE_ABOVE * fh) * h
    else:
        side = min(most, CIRCLE_NO_FACE["s"] * w)
        cx = CIRCLE_NO_FACE["x"] * w
        top = CIRCLE_NO_FACE["y"] * h - side / 2
    cx = min(w - side / 2, max(side / 2, cx))
    top = min(h - side, max(0.0, top))
    return {"x": round(cx / w, 4), "y": round((top + side / 2) / h, 4), "s": round(side / w, 4)}


BOX_FACE = 0.44
BOX_ABOVE = 0.75
BOX_ASPECT = {"sq": 1.0, "tall": 1.25, "circ": 1.0}
ME_BOX_W = 0.30
ME_BOX_LEFT = 0.05
ME_BOX_BOTTOM = 0.765
LOOK_DEFAULT = {"shape": "sq", "zoom": 1.0, "dx": 0.0, "dy": 0.0}
LOOK_ZOOM = (0.6, 1.8)


def box_crop(face, w, h):
    w, h = _num(w) or 0, _num(h) or 0
    if w <= 0 or h <= 0:
        return dict(CIRCLE_NO_FACE)
    most = min(w, h)
    ok = (isinstance(face, (list, tuple)) and len(face) == 4 and all(_num(v) is not None for v in face)
          and face[2] > 0 and face[3] > 0)
    if ok:
        fx, fy, fw, fh = (float(v) for v in face)
        side = min(most, max(fw * w / BOX_FACE, fw * w * 1.2, fh * h * 1.2))
        cx = (fx + fw / 2) * w
        top = (fy - BOX_ABOVE * fh) * h
    else:
        side = min(most, CIRCLE_NO_FACE["s"] * w)
        cx = CIRCLE_NO_FACE["x"] * w
        top = CIRCLE_NO_FACE["y"] * h - side / 2
    cx = min(w - side / 2, max(side / 2, cx))
    top = min(h - side, max(0.0, top))
    return {"x": round(cx / w, 4), "y": round((top + side / 2) / h, 4), "s": round(side / w, 4)}


def look_clean(v):
    v = v if isinstance(v, dict) else {}
    shape = v.get("shape") if v.get("shape") in BOX_ASPECT else LOOK_DEFAULT["shape"]
    z = _num(v.get("zoom"))
    z = min(LOOK_ZOOM[1], max(LOOK_ZOOM[0], z)) if z else 1.0
    dx, dy = _num(v.get("dx")) or 0.0, _num(v.get("dy")) or 0.0
    out = {"shape": shape, "zoom": round(z, 3), "dx": round(min(0.5, max(-0.5, dx)), 4), "dy": round(min(0.5, max(-0.5, dy)), 4)}
    me = v.get("me")
    if isinstance(me, dict) and all(_num(me.get(k)) is not None for k in ("x", "y", "w")):
        out["me"] = {"x": round(min(1.0, max(0.0, float(me["x"]))), 4), "y": round(min(1.0, max(0.0, float(me["y"]))), 4),
                     "w": round(min(1.0, max(0.12, float(me["w"]))), 4)}
    return out


def box_region(crop, look, w, h):
    look = look_clean(look)
    w, h = _num(w) or 1080, _num(h) or 1920
    c = crop if isinstance(crop, dict) and _num(crop.get("s")) else CIRCLE_NO_FACE
    asp = BOX_ASPECT[look["shape"]]
    side = min(float(c["s"]) * w / look["zoom"], w, h / asp)
    tall = side * asp
    cx = (float(c["x"]) + look["dx"]) * w
    top = (float(c["y"]) + look["dy"]) * h - side / 2
    left = min(w - side, max(0.0, cx - side / 2))
    top = min(h - tall, max(0.0, top))
    return {"x": round(left / w, 5), "y": round(top / h, 5), "w": round(side / w, 5), "h": round(tall / h, 5)}


def me_box_default(shape, cw=1080, ch=1920):
    asp = BOX_ASPECT.get(shape, 1.0)
    hh = ME_BOX_W * cw * asp / ch
    return {"x": round(ME_BOX_LEFT + ME_BOX_W / 2, 4), "y": round(ME_BOX_BOTTOM - hh / 2, 4), "w": ME_BOX_W}


def _caption_text(ws):
    text = ""
    for w in ws:
        text += w if (not text or w.startswith("'")) else " " + w
    return text.replace(" ,", ",").strip()


def captions(rec, max_words=1):
    words = _words(rec)
    out = []
    for p in pieces(rec):
        line = []

        def on(t, p=p):
            return p["at"] + (t - p["from"]) / p["speed"]

        for k, i in enumerate(p["words"]):
            line.append(i)
            w = words[i]["w"]
            nxt = words[p["words"][k + 1]]["w"] if k + 1 < len(p["words"]) else ""
            if nxt.startswith("'"):
                continue
            if len(line) >= max_words or w.endswith((".", ",", "?", "!")) or k == len(p["words"]) - 1:
                a = on(max(p["from"], words[line[0]]["start"]))
                b = on(min(p["to"], words[line[-1]]["end"] + 0.12))
                text = _caption_text([words[j]["w"] for j in line])
                if text:
                    out.append({"text": text, "start": round(a, 3), "end": round(max(b, a + 0.3), 3)})
                line = []
    for k in range(len(out) - 1):
        out[k]["end"] = out[k + 1]["start"]
    return out


def reel_seconds(pcs):
    return sum(p["dur"] for p in pcs)
