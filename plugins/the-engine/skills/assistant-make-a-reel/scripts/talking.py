#!/usr/bin/env python3
"""The arithmetic of a talking-to-camera reel (Nicole's handoffs v23 and v24, Nov 11 and 12, built our way).

A photographer talks to the camera about a shoot, messy, with restarts. Their talking becomes words with the time
of every word; the assistant cuts the script like an editor; photos and videos sit on the words they cover. This
file only works things out from a record: which words are kept, where the sentences end, which stretches of the
video play and when, where each photo lands on the reel, and the captions. It reads no file, writes none and
starts nothing. Standard library only; the same on a Mac and a PC.

The record (her field names; they are the page's contract):
    words      [{"w", "start", "end"}]         every word they said, with its seconds in the video
    sentences  [[first word, last word], ...]
    cut        [[first word, last word], ...]  words taken out
    splits     [word number, ...]              where they split a clip (that word starts a new piece)
    speeds     [{"a", "b", "v"}]               sped-up stretches (1.25, 1.5 or 2)
    zooms      [{"a", "b", "kind"}]            "punch" (a punch in) or "zoom" (a slow zoom); ours, and only when
                                               they chose one (Dustin, Nov 13): "amount" and "pace", see ZOOM_AMOUNT
    shots      [{"a", "b", "ns", "v", "from", "spot", "pos", "me"}]   photos (ns) or one Footage video (v) on words
    moves, photos                              v23's one-per-sentence fields, read only when the newer ones are empty
    tight, quiet                               ours (her v34, section 5): see "closing the pauses by the sound" below

Her numbers, number for number: a pause over 0.45 s closes by itself; a piece starts 0.08 s before its first word
and ends 0.14 s after its last, or half way to the next kept word when that follows within 0.45 s; no moment plays
twice; a piece of 0.05 s or less is dropped. A sentence ends on . ? ! or at a pause of 1 s or more once it has six
words, unless its last word plainly runs on; thirty words with no end break at the widest pause from the eighth
word on. A caption is one word, on screen from its start to 0.12 s past its end, at least 0.3 s, and each one's
end is moved to the next one's start.

Closing the pauses by the sound (her v34, section 5, Nov 30): the Mac's speech-to-text sometimes stretches a word
over the quiet after it ("computer." lasting 2.1 s), so by the word times alone that quiet plays as part of the
word. When a record says "tight": true and carries "quiet" (the stretches of the video's SOUND that are quiet,
[[start, end], ...] in seconds, measured once when the script was made: sound.quiet_stretches), a word's time is
where the VOICE is (voiced()): it ends where a quiet that runs to the end of its time begins, and starts where a
quiet that covers its start ends. Everything else is the same arithmetic on those times, with a pause closing
at QUIET_GAP (a third of a second) in place of 0.45. A record with no "tight" is worked out exactly as it always
was, number for number: a reel made before this is the same reel until its script is made again.
Since the review of Nov 30, in a tight record only: an edge the sound moved keeps QUIET_PAD more around it; a
quiet longer than QUIET_GAP hidden inside ONE word's time is closed as well (_close_inside: a breath in the pause,
or the next word's voice begun before the computer ended the stretched word), which can make two pieces of one;
where real sound sits on both sides and no word says whose it is, the quiet is left to play. "tight": false is
`listen --off`: the word times alone, as before.

The first cut by rule (her v33, section 2: "The assistant cuts it every single time"): first_cut() below.

Ours, not hers: anything in a record that can't be read (a cut that isn't two numbers, a word with no time) is
left out instead of stopping everything; and a caption closes up every word that begins with an apostrophe
("you 're" shows as "you're"), where hers closed up only "'s".
"""
import math

VIDEO_EXTS = (".mov", ".mp4", ".m4v")                    # hers
SPOTS = ("full", "pip", "circle", "center", "corner")    # hers, v24: Full screen, Full screen you in the corner, Center, Small corner;
#                                                          and "circle" (her v34, section 6): full screen, you in a circle
ME_SPOTS = ("pip", "circle")                             # the two where they are on top of the photo, small
OLD_SPOTS = {"behind": "full", "top": "center"}          # hers: Behind you and Across the top were dropped (Nicole, Nov 12); read only
MOVES = ("", "punch", "zoom")                            # hers
SPEEDS = (1.0, 1.25, 1.5, 2.0)                           # hers

# How much and how fast a zoom moves (Dustin, Nov 13: the steady zoom felt "robotic", he wanted the amount and the
# speed, and chose presets over sliders: "keep it simple and consistent"). Every number is here and nowhere else:
# the CapCut builder and the page's preview both read these. FIRST VALUES, to be tuned by eye.
#   amount: the scale the zoom ends on. Medium is hers exactly (a slow zoom to 1.12, a punch in at 1.15), and is
#           what a zoom with no "amount" has. A punch in's Subtle is half its extra, its Strong 1.6 times it.
#   pace:   a slow zoom moves across its whole stretch ("whole", hers, the default) or in its first second and
#           then holds ("quick"); a punch in is simply closer from its first frame ("instant", hers, the default)
#           or pushes in over about a third of a second and then holds ("push").
# A default is never written into a record: a zoom nobody set has only a, b and kind, as it always had.
ZOOM_AMOUNT = {"zoom": {"subtle": 1.06, "medium": 1.12, "strong": 1.20},
               "punch": {"subtle": 1.075, "medium": 1.15, "strong": 1.24}}
ZOOM_AMOUNTS = ("subtle", "medium", "strong")            # the order the page shows them in
AMOUNT_DEFAULT = "medium"
ZOOM_PACE = {"zoom": ("quick", "whole"), "punch": ("instant", "push")}       # the order the page shows them in
PACE_DEFAULT = {"zoom": "whole", "punch": "instant"}
MOVE_SECS = {"quick": 1.0, "push": 0.35}                 # how long the move takes (or the whole stretch, if shorter)


def ease(x):
    """How far along a moving zoom is (0 to 1) when `x` (0 to 1) of its time has gone: slow, quicker, slow again
    (smoothstep), in place of a steady speed. The ONE curve: the page's preview has the same line of arithmetic,
    and the CapCut project is written as points on it. ease(0) is 0, ease(.5) is .5 and ease(1) is 1, exactly."""
    x = min(1.0, max(0.0, float(x)))
    return x * x * (3.0 - 2.0 * x)


def zoom_amount(z):
    """The scale a zoom ends on (ZOOM_AMOUNT). Anything unreadable is Medium, hers."""
    z = z if isinstance(z, dict) else {}
    table = ZOOM_AMOUNT.get(z.get("kind")) or ZOOM_AMOUNT["zoom"]
    a = z.get("amount")
    return table[a] if isinstance(a, str) and a in table else table[AMOUNT_DEFAULT]


def zoom_pace(z):
    """A zoom's pace by name (ZOOM_PACE). Anything unreadable, or a pace of the other kind, is that kind's own."""
    z = z if isinstance(z, dict) else {}
    kind = z.get("kind") if z.get("kind") in ZOOM_PACE else "zoom"
    p = z.get("pace")
    return p if isinstance(p, str) and p in ZOOM_PACE[kind] else PACE_DEFAULT[kind]


def zoom_move(z, span):
    """How long a zoom's move lasts, in the units of `span` when a second is 1 (seconds on the reel): the whole
    stretch for a slow zoom's "whole", MOVE_SECS (or the stretch, if shorter) for "quick" and "push", and 0 for a
    punch in's "instant" (no move: the stretch is simply closer)."""
    pace = zoom_pace(z)
    if pace == "instant":
        return 0.0
    if pace == "whole":
        return float(span)
    return min(float(span), MOVE_SECS[pace])


def zoom_value(z, t, span):
    """THE function of time: a zoom's scale `t` seconds into its stretch of `span` seconds on the reel. 1.0 at the
    start of a move, the amount from the move's end on. The page's preview draws this; CapCut gets points on it."""
    end = zoom_amount(z)
    move = zoom_move(z, span)
    if move <= 0:
        return end
    return 1.0 + (end - 1.0) * ease(t / move)
BIG = 10 ** 12                                           # ours: no word number, photo number or second is ever larger

# hers: a sentence never ends on one of these (the word plainly runs on: "the shoot for / Aurora's family")
CONT = {"for", "the", "a", "an", "to", "and", "of", "with", "at", "in", "on", "my", "her", "his", "their", "our", "your",
        "i", "we", "so", "but", "or", "is", "was", "were", "that", "this", "like"}

# Hers, word for word and line for line (talking.py, v24). Printed by `talking_rec.py show` every time.
RULES = """How to cut a talking reel (Nicole, Nov 11): you're the editor of what they said, never the writer.
  KEEP their words and their order. Cut only: the warm-up and sign-off that aren't the story ("OK so this is my
  test", "the end"), restarts and false starts (keep the LAST, complete take: "Her kids were picking up. Her older
  kids. Her, her, her older kids were picking up the baby" keeps "her older kids were picking up the baby"), words
  said twice ("when when"), and filler that breaks the flow ("um", "uh", "like" when it's filler). Pauses close by
  themselves (anything over 0.45 s), so don't cut for those.
  NEVER cut to change what they meant, never stitch half-sentences into something they didn't say, and never add.
  When in doubt, keep it: they can cut more on the page in one click.
  Then tell them in one line what you took out, and that it's on the page to watch."""

# Hers, word for word and line for line (talking.py, v24). Printed by `talking_rec.py photos` every time.
PHOTO_RULES = """How to place photos in a talking reel (Nicole, Nov 12): choosing and ordering photos is yours; the words are theirs.
  Put each photo with the words it shows when you can ("we were at the beach" -> the beach), otherwise the strongest
  frames, in a flow that changes one thing at a time (the curating rules). Leave the first line on them talking, so
  people meet them before the photos start. Mostly "pip" (full screen, them small in the corner) so they stay in the
  reel, with a few "full" where a photo should land on its own, and "center" now and then for a calmer beat.
  Anything named that you can see (toes, hands, paper boats) gets its own short stretch and one photo, starting on
  its word. Flash several ("ns", 3–6) only where nothing is named. Hold the last photo a moment.
  Never the same photo twice in a row, and don't use every photo. Cover kept words only, and no two stretches overlap.
  Then tell them in one line what you did, and that they can click any photo on the page to change it."""


# ---------- reading a record that may hold anything ----------

def _num(v):
    """A real, finite number (never True or False), or None."""
    if type(v) is int:
        return v if abs(v) <= BIG else None                 # a whole number too large to be a time or a size: not one
    if type(v) is float and math.isfinite(v):
        return v
    return None


def _d(rec):
    """The record as a dict (anything else reads as an empty one)."""
    return rec if isinstance(rec, dict) else {}


def _list(rec, key):
    """A field that should be a list: the list, or an empty one when the record holds anything else there
    (a number, a word, true). Hers stops on those; a record like that must never stop the page."""
    v = _d(rec).get(key)
    return v if isinstance(v, list) else []


def _whole(v):
    """A whole number from a record: an int, a float with nothing after the point, or a string of digits (with a
    minus). None for anything else. (Hers calls int() and stops on the first value it can't read.)"""
    if type(v) is int:
        return v if abs(v) <= BIG else None
    if type(v) is float and math.isfinite(v) and abs(v) <= BIG and v == int(v):
        return int(v)
    if isinstance(v, str):
        s = v.strip()
        body = s[1:] if s.startswith("-") else s
        # the ten plain digits only: "²" and "٣" count as digits to isdigit() and int() then refuses or misreads them
        if body and len(body) <= 12 and all(c in "0123456789" for c in body):
            return int(s)
    return None


def _pair(x):
    """[a, b] as two whole numbers, or None."""
    if isinstance(x, (list, tuple)) and len(x) == 2:
        a, b = _whole(x[0]), _whole(x[1])
        if a is not None and b is not None:
            return a, b
    return None


def heard(x):
    """The word as it was heard, when this word was fixed on the page (her w0, v27): a non-empty string, else None."""
    h = x.get("w0") if isinstance(x, dict) else None
    return h if isinstance(h, str) and h.strip() != "" else None


def _word_ok(x):
    """A word the engine can use: text and two times. A word fixed on the page (her v27) carries the heard word
    as "w0"; its text may then be empty (a word they typed away: it still plays, and shows no caption), so that
    every word keeps its number."""
    return (isinstance(x, dict) and isinstance(x.get("w"), str) and (x["w"].strip() != "" or heard(x) is not None)
            and _num(x.get("start")) is not None and _num(x.get("end")) is not None)


def clean(words):
    """The words as they are kept: every entry with a word and two times, times rounded to 3 places and how sure
    the computer was ("conf", 1 when it didn't say) to 2 (hers, when a video has just been turned into words).
    A word fixed on the page keeps the heard word beside it ("w0"), so a typed-away word (empty text with a
    heard word) is kept and numbered. Anything else is left out. Cleaning a clean list changes nothing."""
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


def _words(rec):
    """The record's words, as they are when every one can be read (so every word keeps its number), else cleaned."""
    w = _d(rec).get("words")
    if isinstance(w, list) and all(_word_ok(x) for x in w):
        return w
    return clean(w)


def _sents(rec, words):
    """The record's sentences when they are whole (pairs that follow one another and cover every word), else
    worked out again from the words."""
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


# ---------- the words ----------

def sentences(words):
    """Hers: split the words into sentences, so each holds a whole thought to put a photo with: at . ? ! ; at a
    pause of 1 s or more once there are 6 words, unless the last word plainly runs on; and a very long run (30
    words) splits at its longest pause from the 8th word on. [[first, last], ...]"""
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
        elif i - start >= 29:                               # too long: break at its longest pause
            k = max(range(start + 7, i), key=lambda m: words[m + 1]["start"] - words[m]["end"])
            out.append([start, k])
            start = k + 1
    return out


def kept(rec):
    """Hers: which words are kept, every word not inside a cut. [True, False, ...], one per word."""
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
    """Hers: zooms as word ranges [{"a", "b", "kind": "punch" | "zoom"}]. Older records kept one per sentence
    ("moves"), read only when there are no zooms. Ours: "amount" and "pace" come along only when they are set to
    something other than what a zoom has by itself, so a zoom nobody set reads exactly as it always did."""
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
    """A {x, y, w} they dragged something to, as it was saved; None for none (or for one that can't be read)."""
    if isinstance(v, dict) and all(_num(v.get(k)) is not None for k in ("x", "y", "w")):
        return {"x": v["x"], "y": v["y"], "w": v["w"]}
    return None


def _video_name(v):
    """A stretch's video: a plain file name (hers: no "/" and no leading dot; ours: no "\\" either), or None."""
    if isinstance(v, str) and v and "/" not in v and "\\" not in v and "\x00" not in v and not v.startswith("."):
        return v
    return None


def shots(rec):
    """Hers: photos as word ranges, in order of their first word:
    [{"a", "b", "ns": [photo numbers, shown one after another], "v": a video in the shoot's Footage folder
    instead (and "from", where it starts, in seconds), "spot", "pos": {x, y, w} or None, "me": {x, y, w} or None}].
    pos is where they put the photo on the screen (its centre and its width, as parts of the screen); me is where
    they put themselves for "you in the corner". Behind you reads as Full screen and Across the top as Center.
    Older records kept one photo per sentence ("photos"), read only when there are no shots."""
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
    """Hers: where each shot is on the reel, [{"at", "dur"} or None], from the pieces (which break at every shot's
    edge). None for a stretch none of whose pieces is left (every word cut)."""
    out = []
    for x in shots(rec):
        on = [p for p in pcs if x["a"] <= p["words"][0] <= x["b"]]
        out.append({"at": on[0]["at"], "dur": round(on[-1]["at"] + on[-1]["dur"] - on[0]["at"], 3)} if on else None)
    return out


def pieces(rec, gap=None, pad_in=0.08, pad_out=0.14):
    """Hers: the kept stretches of the video, in play order. A new piece starts where a cut, a pause longer than
    `gap`, a new sentence, a split they made, a change of speed, the edge of a zoom or the edge of a photo stretch
    falls. Each: {"from", "to" (seconds in the video), "speed", "zoom" (its place in zooms(), or None),
    "sentence", "words", "at", "dur" (seconds on the reel)}. A piece takes the speed and zoom of its first word.
    Ours (her v34, section 5): a record that is "tight" is worked out on where the VOICE is in each word's time
    (voiced()), and its pauses close at QUIET_GAP; any other record exactly as before (gap 0.45, the word times).
    In a tight record an edge the sound moved keeps QUIET_PAD more around it (a soft first or last sound), and a
    quiet longer than QUIET_GAP that the word times hid inside one word is closed too (_close_inside)."""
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
    shot = [None] * n                                       # a photo starts or ends: a new piece, so it lands exactly
    for k, r in enumerate(shots(rec)):
        for i in range(max(0, r["a"]), min(n - 1, r["b"]) + 1):
            shot[i] = k                                     # where two overlap, the later one has the word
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
        if tight:                                           # an edge the sound moved: a little more is kept around
            h0, h1 = heard_at[c[0]][0], heard_at[c[-1]][1]  # it, never past where the word times would have put it
            if words[c[0]]["start"] > h0:
                a = max(0.0, h0 - pad_in, a - QUIET_PAD)
            if words[c[-1]]["end"] < h1:
                b = min(h1 + pad_out, b + QUIET_PAD)
        nxt = c[-1] + 1                                     # touching the next kept word: meet it half way, no overlap
        if nxt < n and keep[nxt] and words[nxt]["start"] - words[c[-1]]["end"] <= gap:
            b = (words[c[-1]]["end"] + words[nxt]["start"]) / 2
        if res and a < res[-1]["to"]:                       # never play the same moment twice
            a = res[-1]["to"]
        if b - a > 0.05:
            sp = speed[c[0]]
            res.append({"from": round(a, 3), "to": round(b, 3), "speed": sp, "zoom": zoom[c[0]], "sentence": sid.get(c[0]),
                        "words": c, "at": round(at, 3), "dur": round((b - a) / sp, 3)})
            at += (b - a) / sp
    if tight:
        res = _close_inside(res, words, quiet_list(rec.get("quiet")), pad_in + QUIET_PAD, pad_out + QUIET_PAD)
    return _move_edges(res, _words(rec), edges(rec), rec)


# ---------- a clip's end moved by time (ours, Nicole's fine-tune mock-up, Dec 3) ----------
# "If you wanted to make tiny little micro adjustments, you would do that in the timeline." A talking clip's end
# dragged on the timeline goes by TIME, not to the nearest word: a split second in, or out to bring back a closed
# pause or a sound the speech-to-text missed. The record keeps it as "edges": [{"w", "side", "t"}]: the clip that
# starts ("a") or ends ("b") on word w starts or ends at t seconds in the video. It counts in word numbers, so it
# belongs to one script (an EDIT_FIELD). A record without it plays exactly as before. An edge whose word no longer
# starts or ends a clip, or whose time has wandered away from its word, is simply not used.

EDGE_REACH = 5.0           # a moved end sits within this of its own word (a pause brought back, a missed sound)
EDGE_LEAST = 0.05          # and always keeps at least this much of that word
EDGE_HAIR = 1e-6           # ours (v39 fix): a drag that stops exactly at that limit counts as inside it


def edges(rec):
    """The moved ends: {(word, "a" | "b"): seconds in the video}. Anything that can't be read is left out."""
    out = {}
    for x in _list(_d(rec), "edges"):
        if isinstance(x, dict) and x.get("side") in ("a", "b"):
            w, t = _whole(x.get("w")), _num(x.get("t"))
            if w is not None and w >= 0 and t is not None and t >= 0:
                out[(w, x["side"])] = float(t)
    return out


def _move_edges(res, words, eds, rec=None):
    """The pieces with their moved ends laid on (see above), each "at" and "dur" worked out again. Never before
    the video's start or past its end, never into the piece before or after it (no moment plays twice), and never
    a piece under 0.05 s (then it keeps its own ends). `words`: the heard times. No edges: the pieces as they are."""
    if not eds or not res:
        return res
    info = (rec or {}).get("info") if isinstance((rec or {}).get("info"), dict) else {}
    length = _num(info.get("dur"))
    # ours (v39 fix): from the last clip back, where each one really ends and whether its moved start holds. A clip
    # whose start was trimmed leaves room, and the clip before it may reach out that far, as the page lets it, but
    # only when it really begins there: a later split, photo or cut can leave it too short for that start.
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
                to = p["to"]                                # no room between its two moved ends: both go back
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


# ---------- closing the pauses by the sound (her v34, section 5) ----------

GAP = 0.45                 # hers: a pause over this closes by itself
QUIET_GAP = 0.34           # ours, from her "about 1/3 s": in a tight record a pause over this closes (voice to voice)
QUIET_TAIL = 0.12          # a quiet that runs to within this of a word's end (or past it) is that word's stretched tail
QUIET_HEAD = 0.05          # a quiet that begins within this of a word's start (or before it) covers that word's start
VOICE_LEAST = 0.06         # a word is never left with less voice than this: then its heard times stand
QUIET_MOST = 20000         # no talk of 30 minutes has more quiet stretches than this; a longer list is not read
QUIET_PAD = 0.06           # kept beyond the usual pad at an edge the sound moved (a soft "f", "s", "h", a trailing vowel)
NOISE_MOST = 0.1           # a sound shorter than this with quiet on both sides is a breath or a click, never a word
EARLY_MOST = 0.3           # the most of the next word's voice a word's stretched time is taken to hide at its end


def is_tight(rec):
    """Is this record's reel worked out by the sound? Only when it says so ("tight": true, set when its first cut
    was made) AND carries the measured quiet (a list, even an empty one). Anything else: as it always was."""
    rec = _d(rec)
    return rec.get("tight") is True and isinstance(rec.get("quiet"), list)


def quiet_list(quiet):
    """The measured quiet as [(start, end)] in order, each a real stretch (end after start); anything that can't
    be read is left out, and a list that is no list (or far too long) reads as none."""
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
    """Where the voice is in each word's time: [(start, end)], one per word, never outside the word's own heard
    time. A word ENDS where a quiet that runs to the end of its time (to within QUIET_TAIL of it, or past it)
    begins: the speech-to-text stretched the word over that quiet. A word STARTS where a quiet that covers its
    start (it begins before the word, or within QUIET_HEAD of its start) ends. A quiet with voice on both sides
    of it inside one word's time is left alone (nobody can say which side is the word), and so is a word that
    would be left with under VOICE_LEAST of voice, or that sits wholly inside a quiet (a soft word the computer
    heard and the measure did not): those keep their heard times. Nothing is ever made longer."""
    qs = quiet_list(quiet)
    out, k = [], 0
    for w in words:
        s, e = float(w["start"]), float(w["end"])
        a, b = s, e
        while k < len(qs) and qs[k][1] <= s:               # quiets wholly before this word are done with
            k += 1
        j = k
        while j < len(qs) and qs[j][0] < e:
            q0, q1 = qs[j]
            j += 1
            if q0 <= s + QUIET_HEAD and q1 >= e - QUIET_TAIL:
                a, b = s, e                                # the whole word lies in a quiet: its heard times stand
                break
            if q0 <= s + QUIET_HEAD:
                a = max(a, min(q1, e))                     # the quiet covers its start
            elif q1 >= e - QUIET_TAIL:
                b = min(b, max(q0, s))                     # the quiet runs to its end: the stretched tail
        if b - a < VOICE_LEAST:
            a, b = s, e
        out.append((round(a, 3), round(b, 3)))
    return out


def _close_inside(res, words, qs, pad_in, pad_out):
    """Close a measured quiet longer than QUIET_GAP that lies INSIDE one word's time in a kept piece (the review
    of Nov 30). voiced() leaves such a quiet alone, since nobody can say which side of it is the word, so it
    still played: a breath or click in a pause split the quiet in two, or the computer ended the stretched word a
    moment after the next word's voice had begun. Here the piece is cut in two around the quiet, and what is left
    on the far side of it, with no word of its own, is
      - dropped when it is under NOISE_MOST of sound (a breath, a click);
      - given to the next piece when that piece touches this one and it is at most EARLY_MOST of sound (the next
        word's voice, begun early);
      - otherwise real sound nobody can place: that quiet is left to play, as before, and nothing is lost.
    Only a quiet that begins at least VOICE_LEAST into the word's time and ends before it does counts, so a soft
    word that sits in a quiet is never cut out. `words`: as voiced() left them. Every piece's "at" and "dur" is worked out again."""
    def sound_in(a, b):
        return (b - a) - sum(max(0.0, min(b, q1) - max(a, q0)) for q0, q1 in qs)

    out, early = [], None
    for k, p in enumerate(res):
        a, b = p["from"], p["to"]
        if early is not None:                               # the piece before left this piece's early voice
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
                continue                                    # a breath or a click: it goes with the quiet
            if j == len(spans) - 1 and snd <= EARLY_MOST and nxt is not None and abs(nxt["from"] - b) < 1e-6:
                early = round(sp[0], 3)                     # the next word's voice, begun early: the next piece has it
                continue
            kept_spans[-1][1] = sp[1]                       # sound nobody can place: this quiet stays, nothing is lost
        for x, y, ws in kept_spans:
            out.append(dict(p, **{"from": round(x, 3), "to": round(y, 3), "words": ws}))
    at = 0.0
    for p in out:
        p["at"], p["dur"] = round(at, 3), round((p["to"] - p["from"]) / p["speed"], 3)
        at += (p["to"] - p["from"]) / p["speed"]
    return out


# ---------- the first cut, by rule (her v33, section 2) ----------
#
# "The assistant cuts it every single time. Once you add the video, it should just start cutting it immediately."
# A page has no Claude behind it, so the first cut is made by rule the moment the script is, from her Nov 11
# rules as far as a rule can honestly do them. It only ever CUTS (every cut word is one press to bring back on the
# page); it never adds, moves or rewrites a word. What it takes out:
#   the warm-up    only when it is CLEAR (the review of Nov 30: "Ready?", "Here we go.", "Take two." and "Try
#                  again." are also how a real talk opens or what a real talk says). Leading sentences that are
#                  nothing but a test ("OK so this is my test", "testing one two three", "is this recording"):
#                  WARMUP. A leading sentence that only MIGHT be one ("Ready?", "Here we go.", "Testing.", "Is this
#                  working?": WARMUP_MAYBE) goes only when a clear one stands beside it. And everything up to
#                  "let me start over" (START_OVER) said in the first WARMUP_WITHIN seconds; the short ones that
#                  are also plain speech ("Try again.", "One more time.", "Take two.": START_OVER_MAYBE) count
#                  only when the sentence after them starts the talk again, with the very words a sentence
#                  before them began with (AGAIN_WORDS of them);
#   filler         a word that is only ever filler (FILLER: um, uh, ...). Never "like", "so" or "you know": a rule
#                  cannot tell when those are filler. Never "mm" or "er" either: "an 85 mm lens" and "the ER" are
#                  real words (the review of Nov 30);
#   said twice     the same word twice running ("when when": the first goes), unless it is a word people double
#                  on purpose (DOUBLE_OK: "very very", "no no") or a number, and never across the end of a sentence;
#   restarts       the same run of 2 to RESTART_MOST words said twice running ("her older kids. Her older kids
#                  were picking up the baby"): the first take goes, the last, complete one stays.
# What a rule cannot catch, and so leaves for the chat's finer cut or their own hand: a false start worded
# differently from the take that follows ("Her kids were picking up. Her older kids..."), a sign-off ("the end":
# it may be their real last line), filler that is also a real word, a warm-up in words nobody listed, and anything
# that needs the meaning. When in doubt it keeps the word (her rule).

FILLER = ("um", "umm", "ummm", "uh", "uhh", "uhhh", "uhm", "erm", "hmm", "hm")
DOUBLE_OK = ("very", "really", "so", "no", "yes", "yeah", "bye", "ha", "haha", "that", "had", "far", "way", "super",
             "long", "big", "many", "much", "never", "ever", "wait", "okay", "ok", "oh", "go", "more", "little",
             "night", "knock", "blah", "now", "well", "please", "thank", "thanks", "wow", "yay", "love", "again")
NUMBER_WORDS = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven",
                "twelve", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety", "hundred",
                "thousand", "nineteen", "eighteen", "seventeen", "sixteen", "fifteen", "fourteen", "thirteen")
ECHO_JOINERS = ("and", "or", "by", "to", "after", "upon")    # "on and on and on" is no restart
RESTART_MOST = 6           # the longest run of words looked for as a restart
WARMUP_WITHIN = 30.0       # "let me start over" counts only this early in the video (seconds)
WARMUP_SENTENCES = 3       # at most this many leading sentences can be warm-up
# A whole sentence that is only a warm-up (matched against the sentence as plain lower-case words). Named, so
# Nicole can add to them or take from them.
_LEAD = r"(?:(?:ok|okay|alright|all right|so|and|um|uh|well|hi|hey|hello)\s+)*"
_TEST_TAIL = r"(?:test|testing|video|run|one|two|three|1|2|3)"
WARMUP = (                 # clear: nothing but a test of the camera
    _LEAD + r"(?:this is|it's|its|just|doing)\s+(?:just\s+)?(?:my|a|the)?\s*(?:quick\s+)?(?:test|testing)(?:\s+" + _TEST_TAIL + r")*",
    _LEAD + r"(?:my|a|the)?\s*(?:quick\s+)?(?:test|testing)(?:\s+" + _TEST_TAIL + r")+",
    _LEAD + r"(?:is|are)\s+(?:this|it|we|i)\s+(?:thing\s+)?(?:recording|rolling)(?:\s+(?:now|yet))?",
    _LEAD + r"is\s+this\s+thing\s+(?:on|working)(?:\s+(?:now|yet))?",
)
WARMUP_MAYBE = (           # may be a warm-up, may be their hook: only beside a clear one
    _LEAD + r"(?:my|a|the|quick)?\s*(?:quick\s+)?(?:test|testing)",
    _LEAD + r"(?:is|are)\s+(?:this|it|we|i)\s+(?:on|working|live)(?:\s+(?:now|yet))?",
    _LEAD + r"(?:here we go|here goes|let's go|lets go|let's do this|lets do this|let's start|lets start|ready|"
            r"one two three|1 2 3|three two one|3 2 1)",
)
START_OVER = (             # clear: nobody says these to their viewers
    _LEAD + r"(?:let me|let's|lets|i'm going to|im going to|i'll|ill|gonna)?\s*(?:just\s+)?start(?:ing)?\s+"
            r"(?:that|this|it)?\s*(?:over|again)(?:\s+again)?",
    _LEAD + r"(?:let me|i'm going to|im going to|i'll|ill|gonna)\s+(?:just\s+)?(?:try|do)\s+"
            r"(?:that|this|it)?\s*(?:over|again)(?:\s+again)?",
)
START_OVER_MAYBE = (       # also plain speech: only when the talk really starts again after them
    _LEAD + r"(?:let's|lets)?\s*(?:just\s+)?(?:try|do)\s+(?:that|this|it)?\s*(?:over|again)(?:\s+again)?",
    _LEAD + r"take\s+(?:two|three|four|five|2|3|4|5)",
    _LEAD + r"one more time",
)
LEAD_WORDS = ("ok", "okay", "alright", "so", "and", "well", "hi", "hey", "hello")     # _LEAD's, one word each
AGAIN_WORDS = 2            # the talk "starts again" when a sentence opens with this many words an earlier one opened with
WHY_WORDS = {"warm": "the warm-up", "filler": "filler words ({n})", "twice": "words said twice ({n})",
             "restart": "restarts ({n})"}
BY_RULE = "rule"           # the record's "cut_by" for a cut made here


def plain_word(w):
    """A word as the rule compares it: lower case, no punctuation at its ends, typographic apostrophes as plain."""
    t = str(w).lower().replace("\u2019", "'").replace("\u2018", "'")
    return t.strip(" \t.,!?;:\"()[]{}\u2026\u2014\u2013-")


def _ends_sentence(w):
    return str(w).rstrip().endswith((".", "?", "!"))


def first_cut(words, sents=None):
    """The first cut of a script, by rule (see the note above). `words` as the record holds them; `sents` the
    record's sentences (worked out from the words when not given).
    Answers (cut, why): cut is [[first word, last word], ...] in order, none touching; why is a short list of
    plain reasons for the record ("the warm-up", "filler words (3)", ...). ([], []) when there is nothing a rule
    would take, and also when the rule would take EVERY word (a script that is only a test: nothing is cut)."""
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

    # the warm-up, only when it is clear: leading sentences that are only a test (a "maybe" one goes only with a
    # clear one beside it); and everything up to an early "start over" (a "maybe" one only when the next sentence
    # opens with the words an earlier sentence opened with: the talk really did start again)
    def opening(a, b):                                      # how a sentence opens, past any "ok so um"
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

    # filler: a word that is only ever filler
    for i in range(n):
        if not gone[i] and plain[i] in FILLER:
            gone[i] = True
            counts["filler"] += 1

    # said twice, and restarts: the same run of words twice running; the first take goes, the last stays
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
                continue                                   # doubled on purpose ("very very", "no no no no", "twenty twenty")
            if m == 1 and _ends_sentence(words[one[0]]["w"]):
                continue                                   # "It was fun. Fun!": two sentences, not a stutter
            nxt = live[at + 2 * m] if at + 2 * m < len(live) else None
            prv = live[at - 1] if at else None
            if m == 2 and any(plain[i] in ECHO_JOINERS for i in one) and (
                    (nxt is not None and plain[nxt] == plain[one[0]]) or (prv is not None and plain[prv] == plain[one[1]])):
                continue                                   # "on and on and on", "little by little by little": meant
            hit = m
            break
        if hit:
            for i in live[at:at + hit]:
                gone[i] = True
            counts["twice" if hit == 1 else "restart"] += 1
            at += hit                                      # the take that stays is looked at next (a third take: again)
        else:
            at += 1

    if all(gone[i] or not plain[i] for i in range(n)):
        return [], []                                      # it would take everything they said: it takes nothing
    cut = []
    for i in range(n):
        if gone[i]:
            if cut and cut[-1][1] == i - 1:
                cut[-1][1] = i
            else:
                cut.append([i, i])
    why = [WHY_WORDS[k].format(n=counts[k]) for k in ("warm", "filler", "twice", "restart") if counts[k]]
    return cut, why


# ---------- you in a circle (her v34, section 6) ----------
#
# "Full screen, you in the corner" stays exactly as it is. Beside it: their face and shoulders in a circle,
# "cropped to start just above her head, not on the blank wall above it". Which part of the talking video the
# circle shows is worked out once per video from where the face is (the Mac's own face finder, on a still), by
# the ONE function below: the page's preview and the CapCut project both get its answer.
CIRCLE_FACE = 0.44         # the face's width as a share of the circle's: face and shoulders
CIRCLE_ABOVE = 0.42        # how far above the face box the circle starts, in face heights (the box stops at the
#                            forehead; the hair is above it), so it starts just above the head
CIRCLE_NO_FACE = {"x": 0.5, "y": 0.40, "s": 1.0}     # no face found: the full width, from 12% down (a 9:16 video)
ME_CIRCLE_W = 0.34         # the circle's width before they size it, as a part of the screen's width


def circle_crop(face, w, h):
    """The square of the talking video a circle shows: {"x", "y": its middle, as parts of the video's width and
    height from the top left; "s": its side, as a part of the video's WIDTH}. `face` is [x, y, w, h] (parts of the
    picture, from the top left: faces.py's box) or None; w and h the video's size as shown. Always inside the
    picture. With no face, or sizes nobody could read: a sensible middle (CIRCLE_NO_FACE, held inside the picture)."""
    w, h = _num(w) or 0, _num(h) or 0
    if w <= 0 or h <= 0:
        return dict(CIRCLE_NO_FACE)
    most = min(w, h)                                        # the square can be no bigger than the picture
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


# ---------- the corner box, framed on them (v41, Nicole, Dec 13) ----------
#
# "You in the corner" was a small copy of the whole talking video: lots of wall above the head, and its bottom
# under Instagram's caption and buttons. Now it is a box framed on them, top of the head to the shoulders, with a
# little room above ("you shouldn't be cut off... get rid of the negative space on top"), in one of three shapes,
# and they can make themselves bigger or smaller inside it and move themselves in it. ONE function says which part
# of the talking video the box shows (box_region); the page's preview and the CapCut project both use it.
BOX_FACE = 0.44            # the face's width as a share of the square: face and shoulders (the circle's own)
BOX_ABOVE = 0.75           # how far above the face box the square starts, in face heights: the face finder's box
#                            stops at the forehead and the hair goes on about 0.6 above it, so a little room is left
BOX_ASPECT = {"sq": 1.0, "tall": 1.25, "circ": 1.0}  # the box's height over its width: Square, Rectangle (4:5), Circle
ME_BOX_W = 0.30            # the box's width before they size it, as a part of the screen's width
ME_BOX_LEFT = 0.05         # ... its left edge, as a part of the screen's width
ME_BOX_BOTTOM = 0.765      # ... and its bottom, as a part of the screen's height: just above the phone guides'
#                            caption area (it starts 22% up from the bottom)
LOOK_DEFAULT = {"shape": "sq", "zoom": 1.0, "dx": 0.0, "dy": 0.0}
LOOK_ZOOM = (0.6, 1.8)     # "You in the box": smaller (more around them) to bigger


def box_crop(face, w, h):
    """The square of the talking video the corner box starts from: {"x", "y": its middle, as parts of the video's
    width and height; "s": its side, as a part of the video's WIDTH}. circle_crop's sum, with more room above the
    head (BOX_ABOVE), so the top of the head is never cut off."""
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
    """A corner box's look as stored: {"shape", "zoom", "dx", "dy"}; anything missing or wrong is the default.
    dx, dy move them inside the box, as parts of the video's width and height."""
    v = v if isinstance(v, dict) else {}
    shape = v.get("shape") if v.get("shape") in BOX_ASPECT else LOOK_DEFAULT["shape"]
    z = _num(v.get("zoom"))
    z = min(LOOK_ZOOM[1], max(LOOK_ZOOM[0], z)) if z else 1.0
    dx, dy = _num(v.get("dx")) or 0.0, _num(v.get("dy")) or 0.0
    out = {"shape": shape, "zoom": round(z, 3), "dx": round(min(0.5, max(-0.5, dx)), 4), "dy": round(min(0.5, max(-0.5, dy)), 4)}
    me = v.get("me")                                   # where the box sits and how wide (Dec 13: one place for every corner photo)
    if isinstance(me, dict) and all(_num(me.get(k)) is not None for k in ("x", "y", "w")):
        out["me"] = {"x": round(min(1.0, max(0.0, float(me["x"]))), 4), "y": round(min(1.0, max(0.0, float(me["y"]))), 4),
                     "w": round(min(1.0, max(0.12, float(me["w"]))), 4)}
    return out


def box_region(crop, look, w, h):
    """The part of the talking video (w x h) the corner box shows: {"x", "y", "w", "h"}: its top left and its size,
    as parts of the video's width and height. The starting square (box_crop) made smaller or bigger by the look's
    zoom about its middle, moved by dx, dy, as tall as the shape asks (a Rectangle goes on down), kept inside."""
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
    """Where the corner box sits before it is moved: {x, y (its middle), w}, as parts of the screen: bottom left,
    just above the phone guides' caption area."""
    asp = BOX_ASPECT.get(shape, 1.0)
    hh = ME_BOX_W * cw * asp / ch
    return {"x": round(ME_BOX_LEFT + ME_BOX_W / 2, 4), "y": round(ME_BOX_BOTTOM - hh / 2, 4), "w": ME_BOX_W}


def _caption_text(ws):
    """The words of one caption: a space between words, none before a word that begins with an apostrophe (ours:
    every such word; hers closed up only "'s"), and none before a comma standing alone (hers)."""
    text = ""
    for w in ws:
        text += w if (not text or w.startswith("'")) else " " + w
    return text.replace(" ,", ",").strip()


def captions(rec, max_words=1):
    """Hers: captions from the kept words, in reel time: [{"text", "start", "end"}]. One word at a time (Nicole,
    Nov 11), each on screen until the next one; a word that begins with an apostrophe stays with the word before
    it, inside one piece only. The last caption's end is left where it falls. A word fixed on the page (v27) is
    captioned as fixed, at the heard word's times; a word they typed away (empty text) shows no caption, and the
    caption before it stays up until the next one (her one-line change of Nov 17, `if text:`)."""
    words = _words(rec)
    out = []
    for p in pieces(rec):
        line = []

        def on(t, p=p):                                     # a moment in the video -> on the reel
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
                if text:                                    # a word they typed away (Nov 17) shows no caption
                    out.append({"text": text, "start": round(a, 3), "end": round(max(b, a + 0.3), 3)})
                line = []
    for k in range(len(out) - 1):                           # no gaps or overlaps between lines
        out[k]["end"] = out[k + 1]["start"]
    return out


def reel_seconds(pcs):
    """How long the reel is: each piece's time on the reel, added up (the number the page shows)."""
    return sum(p["dur"] for p in pcs)
