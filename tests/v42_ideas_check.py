#!/usr/bin/env python3
"""Nicole's v42, the ideas side: text on screen over an idea's clips (`clip` / `to_clip` on a line), an idea card's
words in the middle, a draft reel's text in the middle, and every drawing of an idea's card with its own scratch
files. Each mend of ours ("ours (v42)" in the scripts) has a check here that fails without it (they say OURS).

    python3 tests/v42_ideas_check.py [--port 9961] [--work <a folder to keep the run in>] [--chrome]

Three parts:
  * on a pretend Assistant (a scratch STUDIO_HOME, a post kit written by hand; no pictures, so a PC runs it too):
    the clip lines as they are checked and kept, a draft reel's text from them, which clip a card's clip is, the
    card drawings' scratch files (two drawings of one card at the same moment);
  * on a Mac (the pretend post kit's photos drawn with sips, its clips with the Mac's video tools; SKIP elsewhere):
    a B-roll and a behind the scenes idea with words over their clips, saved, made into their draft reels, and
    their cards with a clip gone;
  * --chrome: the post kit's ideas page in a hidden Chrome (run alone, under tests/guard.py).

Every line says PASS or FAIL; it ends with "N of M passed." and exits 1 when anything FAILED. Never the real ~/.studio,
never a window, never ports 8790 to 8799. Python 3.9, standard library only. (V42_SCRIPTS_FOR_TESTS points it at
another copy of studio-manager/scripts, to see the checks fail.)
"""
import argparse
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ideas_v38_check as iv  # noqa: E402
import v40_ideas_check as v40  # noqa: E402
import v41_ideas_check as v41  # noqa: E402
import vault_core_check as core  # noqa: E402

if os.environ.get("V42_SCRIPTS_FOR_TESTS"):
    iv.SCRIPTS = core.SCRIPTS = Path(os.environ["V42_SCRIPTS_FOR_TESTS"]).resolve()
case, group, js, WHY = iv.case, iv.group, iv.js, iv.WHY
A = core.A
AQ = quote(A)


def skip(line):
    print("SKIP  " + line, flush=True)


ask = v41.ask

BROLL = {"kind": "B-roll reel", "title": "Down here, up here", "why": WHY, "photos": [4],
         "clips": [{"video": "clip.mov", "start": 1, "end": 4}, {"video": "b.mov", "start": 2, "end": 6}, {"video": "c.mov", "start": 0, "end": 3}]}


# ---------- the lines, as checked and kept ----------

def check_lines(work):
    group("text on an idea's clips: kept as checked, refused plainly")
    e = v40.fresh(work, "lines")
    out = ask(e, """
rows = ideas.kit_rows(arrange.kit_by_name(sys.argv[1]))
res = []
for t in json.loads(sys.argv[2]):
    x = dict(json.loads(sys.argv[3]), **t)
    try:
        res.append(['ok', ideas.check_idea(x, rows, {}, set()).get('text')])
    except ValueError as ex:
        res.append(['no', str(ex)])
out = res""", e.a.name, json.dumps([
        {"text": [{"text": "down here", "clip": 1}, {"text": "up here", "clip": 2, "to_clip": 3}]},     # 0 kept
        {"text": [{"text": "x", "clip": 0}]}, {"text": [{"text": "x", "clip": 4}]},                      # 1 2
        {"text": [{"text": "x", "clip": 3, "to_clip": 2}]}, {"text": [{"text": "x", "clip": True}]},     # 3 4
        {"text": [{"text": "x", "clip": 1.0}]},                                                         # 5
        {"text": [{"text": "x", "clip": 1, "on": 4}]},                                                  # 6 OURS both
        {"text": [{"text": "x", "to_clip": 2}]},                                                        # 7 OURS to_clip alone
        {"kind": "Stories", "clips": None, "text": [{"text": "x", "clip": 1}]},                         # 8 no clips
        {"text": [{"text": "on the photo", "on": 4}, {"text": "on a clip", "clip": 2}]},                # 9 both kinds of line
    ]), json.dumps(BROLL))
    ok = isinstance(out, list) and len(out) == 10
    case("a line on clips is kept as the idea's own clip places (clip 1 is the first): ca and cb", ok and out[0] == ["ok", [
        {"text": "down here", "ca": 0, "cb": 0}, {"text": "up here", "ca": 1, "cb": 2}]], out if not ok else out[0])
    case("clip 0, a clip past the last, to_clip before clip, true or 1.0: each refused", ok and all(out[k][0] == "no" for k in (1, 2, 3, 4, 5)), ok and out[1:6])
    case("OURS: a line given both clip and on is refused (one of them was dropped without a word)", ok and out[6][0] == "no" and "not both" in out[6][1], ok and out[6])
    case("OURS: to_clip with no clip is refused and says so (it was told about photos)", ok and out[7][0] == "no" and "needs" in out[7][1] and "clip" in out[7][1], ok and out[7])
    case("a clip line on an idea with no clips is refused", ok and out[8][0] == "no", ok and out[8])
    case("a photo line and a clip line together are both kept", ok and out[9] == ["ok", [{"text": "on the photo", "a": 0, "b": 0}, {"text": "on a clip", "ca": 1, "cb": 1}]], ok and out[9])

    group("OURS: a draft reel's text takes the lines on clips too, in the middle")
    out = ask(e, """
idea = {'photos': [7, 9], 'text': [{'text': 'on the photos', 'a': 0, 'b': 1}, {'text': 'down here', 'ca': 0, 'cb': 0},
        {'text': 'up here', 'ca': 1, 'cb': 2}, {'text': 'only gone', 'ca': 3, 'cb': 3}]}
moms = [{'id': 'm1', 'video': 'Footage/clip.mov', 'start': 1.0}, {'id': 'm2', 'video': 'C.MOV', 'start': 0.0}, {'id': 'm9', 'video': 'other.mov', 'start': 1.0}]
idea['clips'] = [{'video': 'clip.mov', 'start': 1}, {'video': 'b.mov', 'start': 2}, {'video': 'c.mov', 'start': 0}, {'video': 'd.mov', 'start': 0}]
ids = ideas._clip_moment_ids(idea, moms)
out = [ids, ideas._idea_texts(idea, ids), ideas._idea_texts(idea)]""")
    ok = isinstance(out, list) and len(out) == 3
    case("each of the idea's clips is matched to the draft's clip made from it (same video, same start; capitals and Footage/ aside), or none",
         ok and out[0] == ["m1", None, "m2", None], out)
    tx = ok and out[1] or {}
    lines = tx.get("lines") or []
    case("the lines on clips go on those clips as c:<id>; a line whose clips are partly gone keeps the ones the reel has; one with none is left out",
         [(ln["t"], ln["from"], ln["to"]) for ln in lines] == [("on the photos", "p:7", "p:9"), ("down here", "c:m1", "c:m1"), ("up here", "c:m2", "c:m2")], lines)
    case("a clip line never shares a row with a photo line (clips and photos take turns in a behind the scenes reel)", [ln["r"] for ln in lines] == [0, 1, 1], lines)
    case("the text starts in the middle (y 0.5), in the reel page's own size and font", (tx.get("x"), tx.get("y"), tx.get("size"), tx.get("font")) == (0.5, 0.5, 1.0, "clean"), tx)
    case("with no clips known, only the photo lines, as before", ok and [ln["t"] for ln in (out[2] or {}).get("lines") or []] == ["on the photos"]
         and (out[2] or {}).get("lines", [{}])[0].get("r") == 0, ok and out[2])

    group("OURS: a card's clip says which of the idea's clips it is")
    out = ask(e, """
import reel_page, kit_points
kit = arrange.kit_by_name(sys.argv[1])
kit_points.is_pointing = lambda k: False
reel_page.list_videos = lambda k: []
reel_page.video_by_name = lambda k, n, v: None if n == 'clip.mov' else {'key': 'k-' + n, 'facts': {'plays_as_is': True}}
out = ideas.clip_urls(kit, json.loads(sys.argv[2]))""", e.a.name, json.dumps(BROLL["clips"]))
    case("a clip whose video is gone is left off the card, and the ones after it keep their places in the idea (i 1 and 2, not 0 and 1)",
         isinstance(out, list) and [c.get("i") for c in out] == [1, 2], out)


# ---------- a card's drawing: its own scratch files ----------

def check_scratch(work):
    group("OURS: two drawings of one idea's card at the same moment (the chat and an open post kit page)")
    e = v40.fresh(work, "scratch")
    d = e.a / ".kit"
    out = ask(e, """
import threading, look_closer as lc, pictures, sheet
d = Path(sys.argv[1])
lc.design_strip = lambda kit, kind, state, scale=None, missed=None: (sheet.Canvas(8, 10, bg=(200, 10, 10)), 8, 10, 2)
def slow(src, dst, size, q=82):
    time.sleep(0.4)
    data = Path(src).read_bytes()
    Path(dst).write_bytes(b'JPEG' + data[:16])
    return True
import time
pictures.make_jpeg = slow
errs = []
def go():
    try:
        lc.slide_jpegs(d, 'carousel', {}, d / 'cards', 'i1-0123456789', 0.5)
    except Exception as ex:
        errs.append(repr(ex))
ts = [threading.Thread(target=go) for _ in range(2)]
ts[0].start(); time.sleep(0.15); ts[1].start()
for t in ts: t.join()
names = sorted(p.name for p in (d / 'cards').iterdir())
out = [errs, names, [(d / 'cards' / n).read_bytes()[:4].decode('latin-1') for n in names]]""", str(d))
    ok = isinstance(out, list) and len(out) == 3
    case("both drawings finish (one used to remove the other's picture, so its card fell back to photos in order)", ok and out[0] == [], out)
    case("...and only the slides are left, each a whole JPEG: no scratch file behind", ok and out[1] == ["i1-0123456789-1.jpg", "i1-0123456789-2.jpg"] and out[2] == ["JPEG", "JPEG"], out)

    group("OURS: a scratch file left by a drawing that was cut off is cleared, only ours and only when old")
    cl = d / "closer"
    cl.mkdir(parents=True, exist_ok=True)
    old, new, other = cl / ".proof-11-22.bmp", cl / ".proof-33-44.bmp", cl / ".proof.bmp"
    theirs = cl / "proof-11-22.bmp"
    for f in (old, new, other, theirs):
        f.write_bytes(b"x")
    os.utime(old, (time.time() - 7200, time.time() - 7200))
    os.utime(theirs, (time.time() - 7200, time.time() - 7200))
    out = ask(e, "import look_closer as lc\nlc._sweep_scratch(Path(sys.argv[1]), lc.PROOF_SCRATCH)\nout = sorted(p.name for p in Path(sys.argv[1]).iterdir())", str(cl))
    case("an hour-old .proof-<program>-<thread>.bmp goes; a fresh one, and files named otherwise, stay",
         out == [".proof-33-44.bmp", ".proof.bmp", "proof-11-22.bmp"], out)


# ---------- on a Mac: real clips ----------

MAC = [
    {"kind": "B-roll reel", "title": "Down here, up here", "why": WHY, "photos": [12],
     "clips": [{"video": "clip.mov", "start": 0.5, "end": 5.0}, {"video": "Sideways é.mov", "start": 0, "end": 6.0}],
     "text": [{"text": "down here", "clip": 1}, {"text": "up here", "clip": 2}, {"text": "on a photo", "on": 12}]},
    {"kind": "Behind the scenes reel", "feel": "playful", "title": "My phone, my camera", "why": WHY, "photos": [10, 11],
     "clips": [{"video": "clip.mov", "start": 1, "end": 5.5}, {"video": "Sideways é.mov", "start": 1, "end": 5.5}],
     "text": [{"text": "my phone", "clip": 1, "to_clip": 2}, {"text": "my camera", "on": 10, "to": 11}]},
]


def check_mac(s):
    group("ideas with words over their clips, saved and made into drafts (real clips)")
    c, o = v41.msave(s, MAC)
    by = v41.mideas(s) if (s.kit / ".kit" / "ideas.json").exists() else {}
    ids = sorted(by, key=lambda i: int(i[1:]))
    br = next((by[k] for k in ids if by[k].get("title") == "Down here, up here"), {})
    bt = next((by[k] for k in ids if by[k].get("title") == "My phone, my camera"), {})
    case("both save, their clip lines kept", c == 0 and br.get("text") == [{"text": "down here", "ca": 0, "cb": 0}, {"text": "up here", "ca": 1, "cb": 1},
                                                              {"text": "on a photo", "a": 0, "b": 0}], o[-300:])
    c, o = s.cmd("ideas.py", "draft", A, "--idea", br.get("id", "i0"))
    r = js(s.kit / ".kit" / "reel-page.json") if (s.kit / ".kit" / "reel-page.json").exists() else {}
    ms = [m["id"] for m in r.get("moments") or []]
    tx = (r.get("saved") or {}).get("texts") or {}
    case("OURS: the B-roll draft has its words on its clips (hers made it with none)", c == 0 and len(ms) == 2
         and [(ln["t"], ln["from"], ln["to"]) for ln in tx.get("lines") or []] == [("down here", "c:" + ms[0], "c:" + ms[0]), ("up here", "c:" + ms[1], "c:" + ms[1])], (o[-300:], tx))
    case("OURS: ...and no line on a photo the B-roll reel doesn't have", not any(ln["from"].startswith("p:") for ln in tx.get("lines") or []), tx)
    case("...in the middle", tx.get("y") == 0.5, tx)
    c, o = s.cmd("ideas.py", "draft", A, "--idea", bt.get("id", "i0"))
    r = js(s.kit / ".kit" / "reel-page.json") if (s.kit / ".kit" / "reel-page.json").exists() else {}
    ms = [m["id"] for m in r.get("moments") or []]
    tx = (r.get("saved") or {}).get("texts") or {}
    case("OURS: the behind the scenes draft: \"my phone\" over both its clips, \"my camera\" over its photos, on rows of their own",
         c == 0 and len(ms) == 2 and [(ln["t"], ln["from"], ln["to"], ln["r"]) for ln in tx.get("lines") or []]
         == [("my phone", "c:" + ms[0], "c:" + ms[1], 0), ("my camera", "p:10", "p:11", 1)], (o[-300:], tx))

    group("OURS: a card with one of its clips gone keeps each line on its own clip")
    aside = s.work / "clip-aside.mov"
    shutil.move(str(s.kit / "Footage" / "clip.mov"), str(aside))
    st = v41.mask(s, "out = ideas.kit_state(arrange.kit_by_name(sys.argv[1]))", A)
    card = next((x for x in (st.get("ideas") or []) if x.get("title") == "Down here, up here"), {}) if isinstance(st, dict) else {}
    case("the card's one clip left is the idea's second (i 1)", [c_.get("i") for c_ in card.get("clips") or []] == [1], card.get("clips"))
    s.aside = aside
    return br.get("id")


def check_chrome(s, work):
    import chrome_drive
    group("--chrome: the post kit's ideas page")
    base = "http://127.0.0.1:%d" % s.port
    CAP = ("(function(t){ var el = [].find.call(document.querySelectorAll('.idea'), function(e){ var h = e.querySelector('h3'); return h && h.textContent === t; });"
           " if (!el) return null; var rp = el.querySelector('.rp'), cap = el.querySelector('.rp .cap'); if (!rp || !cap) return {cap: null};"
           " var a = rp.getBoundingClientRect(), b = cap.getBoundingClientRect();"
           " return {cap: cap.textContent, mid: (b.top + b.bottom) / 2 - (a.top + a.bottom) / 2, h: a.height, videos: el.querySelectorAll('.rp video').length}; })")
    for n in range(3):
        with chrome_drive.Chrome(work=str(Path(work) / ("chrome-profile-%d" % n)), size=(1280, 900)) as c:
            c.open(base + "/shoot-ideas?kit=" + AQ)
            c.wait_for("document.querySelectorAll('.idea h3').length >= 2", 30)
            time.sleep(0.8)
            got = c.js(CAP + "('Down here, up here')") or {}
            case("[%d] OURS: with the first clip's video gone, the card opens on the clip that is left with ITS words (\"up here\", not \"down here\")" % n,
                 got.get("videos") == 1 and got.get("cap") == "up here", got)
            case("[%d] the words sit in the middle of the card, not at the top" % n, got.get("h") and abs(got.get("mid", 999)) < got["h"] * 0.06, got)
            case("[%d] the ideas page made no error of its own" % n, not c.page_errors(), c.page_errors()[:3])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=9961)
    ap.add_argument("--work")
    ap.add_argument("--chrome", action="store_true")
    a = ap.parse_args()
    if any(8790 <= p <= 8799 for p in range(a.port, a.port + 60)):
        print("STOP: that port is the real Assistant's.")
        return 2
    work = Path(a.work) if a.work else Path(tempfile.mkdtemp(prefix="hf-v42-ideas-", dir="/private/tmp" if Path("/private/tmp").is_dir() else None))
    if a.work:
        shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True, exist_ok=True)
    work = work.resolve()
    import traceback

    def part(fn, *args):
        try:
            return fn(*args)
        except Exception as x:  # noqa: BLE001
            traceback.print_exc()
            case(fn.__name__ + " ran to its end", False, "%s: %s" % (x.__class__.__name__, x))
    try:
        part(check_lines, work)
        part(check_scratch, work)
        can = Path("/usr/bin/sips").exists() and Path("/private/tmp") in work.parents
        if can:
            c, o = iv.snippet(v40.fresh(work, "can-look"), "sys.path.insert(0, %r); import video; print('LOOK', bool(video.can_look()))" % str(core.REEL))
            can = "LOOK True" in o
        if not can:
            skip("ideas with words over real clips: the pretend post kit's photos are drawn with the Mac's own sips and its clips with the Mac's video tools")
        else:
            s = None
            try:
                s = v41.mac_world(work, a.port + 20)
                part(check_mac, s)
                if not a.chrome:
                    skip("the page in a browser: not asked for (--chrome)")
                else:
                    import chrome_drive
                    if not chrome_drive.find_chrome():
                        skip("the page in a browser: no Chrome on this computer")
                    else:
                        s.start()
                        part(check_chrome, s, work)
            except Exception as x:  # noqa: BLE001
                traceback.print_exc()
                case("the Mac part ran to its end", False, "%s: %s" % (x.__class__.__name__, x))
            finally:
                if s is not None:
                    s.stop()
    finally:
        if not a.work:
            shutil.rmtree(work, ignore_errors=True)
    bad = [n for n, ok in iv.RESULTS if not ok]
    print("\n%d of %d passed." % (len(iv.RESULTS) - len(bad), len(iv.RESULTS)) + (" FAILED: %d" % len(bad) if bad else ""), flush=True)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
