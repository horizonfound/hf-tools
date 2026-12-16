#!/usr/bin/env python3
"""Nicole's v40: text on screen on every reel (reel_page.py, reel.py, capcut.py), on a pretend kit this test makes
itself, with a pretend CapCut folder. Standard library only; both Pythons.

    python3 tests/v40_reel_text_check.py [--work /private/tmp/somewhere] [--port 8861] [--only saves|make|hand|broll|page]
    lockf -k /private/tmp/hf-chrome.lock python3 tests/guard.py 3000 python3 tests/v40_reel_text_check.py --chrome [--only page]

What it holds:
  the words     her tx_ lines are on the page's table, and whole in her v40 file when her handoff is on this computer
  the saves     the reel's `texts` ({lines: [{t, from, to, r}], x, y, size, font}) is checked field by field; one bad
                field refuses the whole save and nothing is written (not the text, not the pace sent with it); a page a
                step behind and a page showing another reel are refused; a reel with no text reads as before
  the make      a reel with no text makes a project with no text track; with two rows: two text tracks, each line
                over the photos it sits on, on whole frames, where it was put and as big, the words as text (an <img>,
                quotes, an emoji); a photo taken out, a new order, an end that is gone; a test run writes no project
  by hand       ours (v40 fix): a record changed by hand (a place that is no number, a line that is no line) still
                makes the reel, with the lines that are right
  B-roll        its older words on screen AND the new text both reach CapCut (two kinds of text track); a line on a clip
                by its moment's id; a line on a clip that isn't in the reel is left out
  the page      (--chrome, a hidden Chrome) the timeline docks at the watch step; text typed is text (never HTML);
                ours (v40 fix): a line with no words in it never stops the rest of the page saving; + Add text stops at
                the most a reel may hold; a text saved in another window is taken, never saved over; a drag moves a
                line onto other photos, a stretch covers more, a line that overlaps drops a row, a drag ends when the
                button is let go off the page; the text on the phone is moved and Put it back; narrow widths and
                reduced motion; no errors; nothing asked of the internet

Nothing here touches the real ~/.studio, a real kit, CapCut or a visible window. Every line says PASS, FAIL or SKIP;
exit 1 only when something FAILED.
"""
import argparse
import json
import os
import re
import shutil
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPTS = ROOT / "plugins" / "the-engine" / "skills" / "studio-manager" / "scripts"
REEL = ROOT / "plugins" / "the-engine" / "skills" / "assistant-make-a-reel" / "scripts"
os.environ["STUDIO_NO_WINDOWS_FOR_TESTS"] = "1"
os.environ["STUDIO_IDEAS_POPUP_FOR_TESTS"] = "off"
os.environ.pop("GUARD_STOP_LEFTOVERS", None)
sys.path.insert(0, str(HERE))
import chrome_drive  # noqa: E402
from chrome_drive import case, group  # noqa: E402
import reel_page_check as rpc  # noqa: E402
import reel_footage_check as rfc  # noqa: E402   (its clips and its LIGHT Chrome; it sets rpc.PHOTOS to 12)

KIT = rpc.KIT
KQ = KIT.replace(" ", "%20")
PICKS = "3,1+,7,4,12-,9,2,10+"
NASTY = '<img src=x onerror="window.__x=1"> \U0001F600 "q" & \'s'
FPS = 30
US = 1000000


def rp():
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    import reel_page
    return reel_page


def record_bytes(s):
    return (s.kit / ".kit" / "reel-page.json").read_bytes()


def write_record(s, rec):
    (s.kit / ".kit" / "reel-page.json").write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")


def save(s, saved, **kw):
    code, j, _ = s.http("POST", "/reel-save", rpc.save_body(s.state(), saved, **kw))
    return code, j


def texts_of(s):
    return (s.state().get("saved") or {}).get("texts")


def wait_job(s, jid, seconds=180):
    end = time.time() + seconds
    while time.time() < end:
        _, jj, _ = s.http("GET", "/reel-job?kit=%s&id=%s" % (KQ, jid))
        job = (jj or {}).get("job")
        if job and job["state"] in ("done", "problem"):
            return job
        time.sleep(0.3)
    return None


def make(s, picks, song, test=False, **more):
    body = {"kit": KIT, "stamp": s.state()["stamp"], "picks": picks, "song": song, "vibe": "beat", "test": test}
    body.update(more)
    code, j, _ = s.http("POST", "/reel-make", body)
    if code != 200 or not (j or {}).get("job"):
        return {"state": "refused", "code": code, "answer": j}
    return wait_job(s, j["job"]["id"]) or {"state": "no answer"}


def draft_of(s, project):
    for d in s.store.iterdir():
        if d.is_dir() and d.name == project:
            for name in ("draft_info.json", "draft_content.json"):
                if (d / name).exists():
                    return json.loads((d / name).read_text(encoding="utf-8"))
    return None


def pieces_of(draft):
    v = next((t for t in draft["tracks"] if t.get("type") == "video"), {"segments": []})
    return [(g["target_timerange"]["start"], g["target_timerange"]["duration"]) for g in v["segments"]]


def text_rows(draft):
    """Every text track of a project, in the order written: a list of its segments as plain facts."""
    mats = {t["id"]: t for t in draft["materials"]["texts"]}
    rows = []
    for t in draft["tracks"]:
        if t.get("type") != "text":
            continue
        row = []
        for g in t["segments"]:
            c = g.get("clip") or {}
            row.append({"start": g["target_timerange"]["start"], "dur": g["target_timerange"]["duration"],
                        "text": json.loads(mats[g["material_id"]]["content"])["text"],
                        "x": (c.get("transform") or {}).get("x"), "y": (c.get("transform") or {}).get("y"),
                        "scale": (c.get("scale") or {}).get("x")})
        rows.append(row)
    return rows


def on_frames(us):
    f = us * FPS / US
    return abs(f - round(f)) < 0.01


def span_us(pieces, i, j):
    """From the start of piece i to the end of piece j, as CapCut times."""
    return pieces[i][0], pieces[j][0] + pieces[j][1] - pieces[i][0]


def near(a, b, by=2):
    return abs(a - b) <= by


def plan_texts(run):
    """The newest plan a make wrote (reel.json in the make's own folder): its texts, each with its frames."""
    files = sorted(run.rglob("reel.json"), key=lambda p: p.stat().st_mtime)
    if not files:
        return None, None
    plan = json.loads(files[-1].read_text(encoding="utf-8"))["plan"]
    return plan.get("texts"), plan


# ---------- 1. the words ----------

def check_words():
    R = rp()
    W = R.WATCH_WORDS
    want = {"tx_font": "Font", "tx_clean": "Clean", "tx_bold": "Bold", "tx_type": "Typewriter", "tx_hand": "Handwritten", "tx_add": "+ Add text",
            "tx_del": "Delete text", "tx_back": "Put it back", "tx_lane": "TEXT",
            "tx_capcut": "Your text goes into your CapCut project as text, so you can still change the words, the font and the size there too."}
    case("her text-on-screen words are on the watch step's table, as she wrote them", all(W.get(k) == v for k, v in want.items()), {k: W.get(k) for k in want if W.get(k) != want[k]})
    hers = None
    base = ROOT / "reference-private" / "nicole-handoff-v40-2026-12-11"
    for d in sorted(base.iterdir()) if base.is_dir() else []:      # no "**": Apple's Python 3.9 stops on a folder name too long to read
        p = d / "changed files" / "skills" / "studio-manager" / "scripts" / "reel_page.py"
        if p.is_file():
            hers = p.read_text(encoding="utf-8")
    if hers is None:
        print("SKIP  her v40 words against her own file: her handoff (reference-private) isn't on this computer", flush=True)
    else:
        bad = [k for k, v in W.items() if k.startswith("tx_") and json.dumps(v, ensure_ascii=False) not in hers and repr(v) not in hers and v not in hers]
        case("every tx_ line of ours is in her v40 reel_page.py, whole", not bad, bad)
    case("the fonts the Assistant takes are her four", R.TEXT_FONTS == ("clean", "bold", "type", "hand"))
    js = R.TEXT_JS
    case("ours (v40 fix): the page saves only lines that have words (fields sends kept(), never the raw list)",
         "fields: function(){ return {texts: kept()}; }" in js and "function kept()" in js and "return {texts: TX}" not in js)
    m = re.search(r"var MOST = (\d+);", js)
    case("ours (v40 fix): the page's most lines is the Assistant's (reel_page.TEXT_LINES_MOST)", bool(m) and int(m.group(1)) == R.TEXT_LINES_MOST, m and m.group(0))
    case("the text reaches the page through esc() or textContent only (no line's words are put into HTML raw)",
         "esc(l.t)" in js and not re.search(r"\+\s*l\.t\s*\+", js) and not re.search(r"innerHTML\s*=\s*[^;]*TX\.lines\[sel\]\.t", js))


# ---------- 2. the saves ----------

GOOD = {"lines": [{"t": "Golden hour", "from": "p:3", "to": "p:7", "r": 0},
                  {"t": NASTY, "from": "p:1", "to": "p:4", "r": 1},
                  {"t": "its photo is not in the reel", "from": "p:11", "to": "p:11", "r": 0},
                  {"t": "tail", "from": "p:9", "to": "p:11", "r": 0},
                  {"t": "its start is gone", "from": "p:11", "to": "p:2", "r": 2}],
        "x": 0.3, "y": 0.7, "size": 1.5, "font": "hand"}


def check_saves(s, sid):
    R = rp()
    one = {"t": "a", "from": "p:3", "to": "p:3", "r": 0}
    st = s.state()
    case("a reel with no text: the state has no texts, as before", "texts" not in (st.get("saved") or {}), st.get("saved"))
    # the pure check, field by field
    ok = R._texts(GOOD) == GOOD
    case("_texts takes her shape whole and gives it back as it is", ok, R._texts(GOOD))
    tidy = R._texts({"lines": [{"t": "  two\n lines\there ", "from": "c:u1-111111"}, {"t": "w" * 100, "from": "p:3", "to": "p:5", "r": 3}]})
    case("...white space made one space (a new line too), a line with no end ends where it starts, words cut at 80, the place and size its own when not sent",
         tidy == {"lines": [{"t": "two lines here", "from": "c:u1-111111", "to": "c:u1-111111", "r": 0}, {"t": "w" * 80, "from": "p:3", "to": "p:5", "r": 3}],
                  "x": 0.5, "y": 0.16, "size": 1.0, "font": "clean"}, tidy)
    bads = {
        "a line with no words": {"lines": [dict(one, t="  ")]},
        "words that are a number": {"lines": [dict(one, t=5)]},
        "words over 120": {"lines": [dict(one, t="w" * 121)]},
        "a nul in the words": {"lines": [dict(one, t="a\x00b")]},
        "a start that is a path": {"lines": [dict(one, **{"from": "p:3/../../x"})]},
        "a start on seconds": {"lines": [dict(one, **{"from": "1.5"})]},
        "a start that is a number": {"lines": [dict(one, **{"from": 3})]},
        "an end that is a file": {"lines": [dict(one, to="Photos/IMG_0001.jpg")]},
        "a clip id with a slash": {"lines": [dict(one, **{"from": "c:../x"})]},
        "a row of 40": {"lines": [dict(one, r=40)]},
        "a row below 0": {"lines": [dict(one, r=-1)]},
        "a row that is true": {"lines": [dict(one, r=True)]},
        "a row that is 1.0": {"lines": [dict(one, r=1.0)]},
        "a field a line doesn't have": {"lines": [dict(one, html="<b>")]},
        "a line that is a string": {"lines": ["<img>"]},
        "41 lines": {"lines": [dict(one)] * 41},
        "lines that are a string": {"lines": "abc"},
        "x as a string": {"lines": [one], "x": "0.5"},
        "x off the screen": {"lines": [one], "x": 0.99},
        "y off the screen": {"lines": [one], "y": 0.01},
        "a size of 4": {"lines": [one], "size": 4},
        "a size that is true": {"lines": [one], "size": True},
        "a font that isn't hers": {"lines": [one], "font": "comic"},
        "a field it doesn't know": {"lines": [one], "colour": "red"},
        "not a dict": "words",
    }
    for name, bad in bads.items():
        try:
            R._texts(bad)
            got = "taken"
        except R.Refused:
            got = "refused"
        except Exception as e:  # noqa: BLE001
            got = "crashed: %r" % e
        case("_texts refuses %s" % name, got == "refused", got)
    bad_json = '{"kit": %s, "stamp": %s, "base": %d, "page": "nanpage1", "saved": {"texts": {"lines": [], "x": NaN}}}' % (json.dumps(KIT), json.dumps(st["stamp"]), st["rev"])
    code, j, _ = s.http("POST", "/reel-save", bad_json.encode())
    case("a place that is not a number (NaN) is refused by the page server", code == 400 and texts_of(s) is None, (code, j))
    # through the page's own route: one bad field refuses the whole save
    before = record_bytes(s)
    vibe0 = (s.state()["saved"] or {}).get("vibe")
    for name in ("a line with no words", "a start that is a path", "a row of 40", "41 lines", "x off the screen", "a font that isn't hers", "a field it doesn't know"):
        code, j = save(s, {"texts": bads[name], "vibe": "calm"}, page="textpage1")
        case("a save with %s is refused whole: nothing written, not even the pace sent with it" % name,
             code == 400 and j["ok"] is False and record_bytes(s) == before and (s.state()["saved"] or {}).get("vibe") == vibe0, (code, j))
    code, j = save(s, {"texts": GOOD}, page="textpage1")
    rev = s.state()["rev"]
    case("her shape is saved as sent, and the counter moves on by one", code == 200 and j["ok"] and texts_of(s) == GOOD and j["rev"] == rev, (code, j, texts_of(s)))
    before = record_bytes(s)
    code, j = save(s, {"texts": GOOD}, page="textpage1")
    case("the same text sent again writes nothing", code == 200 and record_bytes(s) == before, (code, j))
    # the rev rule and the which-reel rule
    other = dict(GOOD, font="bold")
    code, j, _ = s.http("POST", "/reel-save", rpc.save_body(s.state(), {"texts": other}, page="textpage2", base=rev - 1))
    case("a page a step behind is told there is something newer, and its text is not written", code == 409 and j.get("why") == "newer" and record_bytes(s) == before, (code, j))
    body = rpc.save_body(s.state(), {"texts": other}, page="textpage1")
    body["reel"] = "v2"
    code, j, _ = s.http("POST", "/reel-save", body)
    case("a page that shows another reel cannot write its text into this one", code == 409 and record_bytes(s) == before, (code, j))
    rec = json.loads(before.decode("utf-8"))
    case("the record keeps the text under saved.texts, and nothing else of the reel moved",
         rec["saved"]["texts"] == GOOD and [p["n"] for p in rec["saved"]["picks"]] == [int(x.rstrip("+-")) for x in PICKS.split(",")] and rec["saved"].get("song") == sid, rec["saved"])
    st = s.state()
    case("no path in the state the page is given", rpc.no_path(st.get("saved")), st.get("saved"))


# ---------- 3. the make ----------

def check_make(s, sid, run, first_project):
    picks = rpc.pk(PICKS)
    d0 = draft_of(s, first_project)
    case("a reel with no text made a project with no text track and no text in it",
         d0 is not None and not [t for t in d0["tracks"] if t.get("type") == "text"] and not d0["materials"]["texts"], d0 and [t.get("type") for t in d0["tracks"]])
    stored = len(list(s.store.iterdir()))
    job = make(s, picks, sid, test=True)
    tx, plan = plan_texts(run)
    case("a test run with text: the plan is worked out with its lines, and no project is written",
         job["state"] == "done" and not job.get("project") and len(list(s.store.iterdir())) == stored and tx and len(tx) == 3, (job, tx))
    case("...each line on whole frames, the place and the size beside them",
         tx and all(type(x["start_f"]) is int and type(x["dur_f"]) is int and x["dur_f"] > 0 for x in tx)
         and plan.get("text_pos") == {"x": 0.3, "y": 0.7} and plan.get("text_size") == 1.5 and plan.get("text_font") == "hand", (tx, plan.get("text_pos")))
    case("no path in what the page is told about the make", rpc.no_path(job), job)
    job = make(s, picks, sid)
    case("Make my reel with text: made, a project in the pretend CapCut folder", job["state"] == "done" and bool(job.get("project")) and job["project"] != first_project, job)
    d = draft_of(s, job.get("project")) or {"tracks": [], "materials": {"texts": []}}
    pcs, rows = pieces_of(d), text_rows(d)
    case("two rows of text are two text tracks, apart from the photos' own", len(rows) == 2 and len(pcs) == 8 and [len(r) for r in rows] == [2, 1], rows)
    if len(rows) == 2 and len(pcs) == 8 and [len(r) for r in rows] == [2, 1]:
        a, b, c = rows[0][0], rows[0][1], rows[1][0]
        case("\"Golden hour\" (photo 3 to photo 7) runs from the first photo's start to the third's end",
             a["text"] == "Golden hour" and near(a["start"], span_us(pcs, 0, 2)[0]) and near(a["dur"], span_us(pcs, 0, 2)[1]), (a, pcs))
        case("the line whose end is not in the reel covers the photo it starts on (photo 9, the sixth)",
             b["text"] == "tail" and near(b["start"], span_us(pcs, 5, 5)[0]) and near(b["dur"], span_us(pcs, 5, 5)[1]), (b, pcs))
        case("the row below (photo 1 to photo 4) overlaps the first and still shows: the second photo's start to the fourth's end",
             near(c["start"], span_us(pcs, 1, 3)[0]) and near(c["dur"], span_us(pcs, 1, 3)[1]), (c, pcs))
        case("its words are in the project as text, exactly: the <img>, the quotes, the emoji", c["text"] == NASTY, c["text"])
        allseg = rows[0] + rows[1]
        case("every text starts and ends on a whole frame (CapCut moves anything else)", all(on_frames(x["start"]) and on_frames(x["start"] + x["dur"]) for x in allseg), allseg)
        case("the text sits where it was put (x 0.3, y 0.7 of the screen) and as big (1.5)",
             all(abs(x["x"] + 0.4) < 1e-6 and x["scale"] == 1.5 for x in allseg) and abs(a["y"] + 0.4) < 1e-6 and abs(b["y"] + 0.4) < 1e-6, allseg)
        case("the row below sits lower than the first", c["y"] < a["y"] - 0.05, (a["y"], c["y"]))
        end = max(st + du for st, du in pcs)
        case("no text runs past the reel's end", all(x["start"] + x["dur"] <= end + 2 for x in allseg), (allseg, end))
    case("the lines whose first photo is not in the reel are left out, not moved somewhere else",
         not [x for r in rows for x in r if x["text"] in ("its photo is not in the reel", "its start is gone")], rows)
    # a new order: the line stays with its photos
    back = list(reversed(picks))
    code, j = save(s, {"picks": back, "mine_picks": back}, page="textpage1")
    job = make(s, back, sid, test=True)
    tx, plan = plan_texts(run)
    ps = [(p["start_f"], p["dur_f"]) for p in (plan or {}).get("photos") or (plan or {}).get("pieces") or []]
    g = next((x for x in tx or [] if x["text"] == "Golden hour"), None)
    case("the order turned round: \"Golden hour\" still covers photos 7 to 3 (now the last three), start and end swapped over",
         job["state"] == "done" and g is not None and len(ps) == 8 and g["start_f"] == ps[5][0] and g["start_f"] + g["dur_f"] == ps[7][0] + ps[7][1], (g, ps, code))
    # the photo a line starts on taken out: that line is left out of the reel, and stays in the record
    less = [p for p in picks if p["n"] != 3]
    job = make(s, less, sid, test=True)
    tx, plan = plan_texts(run)
    case("photo 3 taken out of the reel: its line is left out of the make, the others stay, and the record still holds it for when the photo is back",
         job["state"] == "done" and tx is not None and sorted(x["text"] for x in tx) == sorted([NASTY, "tail"]) and texts_of(s) == GOOD, (job.get("state"), tx))
    save(s, {"picks": picks, "mine_picks": picks}, page="textpage1")
    return picks


# ---------- 4. a record changed by hand ----------

def check_by_hand(s, sid, run, picks):
    rec = s.record()
    kept = rec["saved"]["texts"]
    rec["saved"]["texts"] = {"lines": ["not a line", None, {"t": "still here", "from": "p:3", "to": "p:7", "r": "two"}, {"t": 7, "from": "p:1"},
                                       {"t": "", "from": "p:4", "to": "p:4", "r": 0}, {"t": "no start", "to": "p:4"}, {"t": "odd start", "from": ["p:4"], "to": {"a": 1}}],
                             "x": "left", "y": None, "size": "big", "font": 9}
    write_record(s, rec)
    job = make(s, picks, sid, test=True)
    tx, plan = plan_texts(run)
    case("ours (v40 fix): a text record changed by hand (a place that is no number, lines that are no lines) still makes the reel",
         job["state"] == "done", job)
    case("...with the lines that can be placed, and the place and size it has by itself",
         tx is not None and [x["text"] for x in tx] == ["still here", "7"] and plan.get("text_pos") == {"x": 0.5, "y": 0.16} and plan.get("text_size") == 1.0
         and all(type(x["row"]) is int for x in tx), (tx, plan and plan.get("text_pos"), plan and plan.get("text_size")))
    rec = s.record()
    rec["saved"]["texts"] = {"lines": {"t": "a dict, not a list"}, "x": 0.5}
    write_record(s, rec)
    job = make(s, picks, sid, test=True)
    tx, plan = plan_texts(run)
    case("ours (v40 fix): lines that are not a list at all: the reel is made, with no text", job["state"] == "done" and not tx, (job, tx))
    rec = s.record()
    rec["saved"]["texts"] = kept
    write_record(s, rec)


# ---------- 5. B-roll: the older words on screen and the new text ----------

def check_broll(s, sid, run, clips):
    s.http("POST", "/reel-open", {"kit": KIT, "what": "footage"})
    (s.kit / "Footage").mkdir(exist_ok=True)
    shutil.copy(clips["clip.mov"], s.kit / "Footage" / "clip.mov")
    j = rfc.wait_ready(s)
    case("(set up: a clip in the Footage folder, ready)", bool(j) and len(j["videos"]) == 1, j)
    rc, out = s.cmd("reel_page.py", "reels", KIT, "--new", "--kind", "broll")
    case("(set up: a B-roll reel started and open)", rc == 0, out[-200:])
    rec = s.record()
    ids = ["u1-111111", "u2-222222", "u3-333333"]
    rec["moments"] = [{"id": ids[0], "video": "Footage/clip.mov", "start": 0.5, "end": 2.5, "label": "One", "photo": None, "keep": True, "by": "you", "named": True},
                      {"id": ids[1], "video": "Footage/clip.mov", "start": 2.0, "end": 4.0, "label": "Two", "photo": None, "keep": True, "by": "you", "named": True},
                      {"id": ids[2], "video": "Footage/clip.mov", "start": 3.5, "end": 5.5, "label": "Three", "photo": None, "keep": True, "by": "you", "named": True},
                      {"id": "u4-444444", "video": "Footage/clip.mov", "start": 0.0, "end": 2.0, "label": "Not chosen", "photo": None, "keep": True, "by": "you", "named": True}]
    write_record(s, rec)
    words = {"text": "Golden hour at the barn", "font": "georgia", "style": "whitebox", "pos": "custom", "x": 0.31, "y": 0.72, "size": 1.4, "hold": "all"}
    tx = {"lines": [{"t": "first two clips", "from": "c:" + ids[0], "to": "c:" + ids[1], "r": 0}, {"t": "the last", "from": "c:" + ids[2], "to": "c:" + ids[2], "r": 0},
                    {"t": "on a clip that is not in the reel", "from": "c:u4-444444", "to": "c:u4-444444", "r": 1}, {"t": "under", "from": "c:" + ids[1], "to": "c:" + ids[2], "r": 1}],
          "x": 0.5, "y": 0.16, "size": 1.0, "font": "clean"}
    code, j = save(s, {"onscreen": words, "texts": tx, "kind": "broll", "song": sid, "vibe": "beat", "style": "broll", "sel": {"broll": ids}}, page="brollpage1")
    case("a B-roll reel saves both: its older words on screen and the new text, lines on clips by their moments' ids", code == 200 and texts_of(s) == tx, (code, j))
    st = s.state()
    code, jp, _ = s.http("POST", "/reel-preview", {"kit": KIT, "stamp": st["stamp"], "picks": [], "song": sid, "vibe": "beat", "footage": True, "style": "broll", "clips": ids})
    case("the watch step's cut names each clip by its moment's id (what a line sits on), and carries no text of its own: the page draws it",
         code == 200 and jp.get("ok") and [p.get("id") for p in jp["pieces"]] == ids and "texts" not in jp and rpc.no_path(jp), (code, jp))
    job = make(s, [], sid, footage=True, style="broll", clips=ids)
    case("the B-roll reel is made", job["state"] == "done" and bool(job.get("project")), job)
    d = draft_of(s, job.get("project")) or {"tracks": [], "materials": {"texts": []}}
    pcs, rows = pieces_of(d), text_rows(d)
    end = max([a + b for a, b in pcs] or [0])
    whole = [r for r in rows if len(r) == 1 and r[0]["text"] == words["text"]]
    case("its older words on screen are still one text over the whole reel", len(pcs) == 3 and len(whole) == 1 and whole[0][0]["start"] == 0 and near(whole[0][0]["dur"], end), rows)
    mine = [r for r in rows if r not in whole]
    case("...and the new text is there too, a track a row: both kinds of text are in the project (theirs to tidy in CapCut)",
         len(mine) == 2 and [x["text"] for x in mine[0]] == ["first two clips", "the last"] and [x["text"] for x in mine[1]] == ["under"], rows)
    if len(mine) == 2 and len(pcs) == 3 and len(mine[0]) == 2:
        a, b, u = mine[0][0], mine[0][1], mine[1][0]
        case("a line on clips covers them: the first clip's start to the second's end; the last clip alone; the row below from the second to the end",
             near(a["start"], 0) and near(a["dur"], span_us(pcs, 0, 1)[1]) and near(b["start"], pcs[2][0]) and near(b["dur"], pcs[2][1])
             and near(u["start"], pcs[1][0]) and near(u["dur"], span_us(pcs, 1, 2)[1]), (mine, pcs))
    case("the line on a clip that is not in the reel is left out", not [x for r in rows for x in r if x["text"].startswith("on a clip that is not")], rows)
    rc, out = s.cmd("reel_page.py", "reels", KIT, "--open", "Reel 1")
    case("(the first reel open again, its own text untouched by the B-roll reel's)", rc == 0 and texts_of(s) == GOOD, (out[-200:], texts_of(s)))


# ---------- 6. the page, in a hidden Chrome ----------

def wait(c, cond, seconds=8):
    return rfc.wait(c, cond, seconds)


def until(fn, seconds=8):
    """chrome_drive.wait_until, but a wait that runs out is a plain "no" (so the check that asked says FAIL by name)."""
    try:
        return chrome_drive.wait_until(fn, seconds)
    except chrome_drive.Timeout:
        return None


def tl(c):
    """The timeline as the page shows it."""
    return c.js("""(function(){
      var d = document.querySelector('.txdock');
      return {on: d.classList.contains('on'), pcs: document.querySelectorAll('#txPcs .pc').length,
        boxes: Array.from(document.querySelectorAll('#txRows .trow')).map(function(r){ return Array.from(r.querySelectorAll('.tb')).map(function(b){ return b.textContent; }); }),
        html: document.getElementById('txRows').innerHTML, phone: document.querySelector('#pvPhone .txw').innerHTML, phoneText: document.querySelector('#pvPhone .txw').textContent,
        field: document.getElementById('txIn').value, fieldOn: document.getElementById('txTf').classList.contains('on'), add: document.getElementById('txAdd').disabled,
        undo: document.getElementById('txUndo').disabled, ghost: document.querySelectorAll('.txdock .ghost').length, dragging: document.querySelectorAll('.txdock .tb.drag').length,
        notice: (document.getElementById('notice') || {}).textContent || '', font: document.getElementById('txFont').value}; })()""")


def box_point(c, i, fx=0.5):
    r = c.js("(function(){ var b = document.querySelectorAll('#txRows .tb')[%d].getBoundingClientRect(); return {x: b.left + b.width * %s, y: b.top + b.height / 2, l: b.left, r: b.right}; })()" % (i, fx))
    return r


def pc_mid(c, i):
    return c.js("(function(){ var b = document.querySelectorAll('#txPcs .pc')[%d].getBoundingClientRect(); return {x: b.left + b.width / 2, l: b.left, r: b.right}; })()" % i)


def check_page(c, s, sid):
    R = rp()
    W = R.WATCH_WORDS
    picks = rpc.pk(PICKS)
    s.cmd("reel_page.py", "reels", KIT, "--open", "Reel 1")
    start = {"lines": [{"t": NASTY, "from": "p:3", "to": "p:3", "r": 0}], "x": 0.5, "y": 0.16, "size": 1.0, "font": "clean"}
    code, j = save(s, {"picks": picks, "mine_picks": picks, "mine": True, "song": sid, "vibe": "beat", "footage": False, "kind": "photos", "texts": start}, page="pagetext0")
    case("(set up: Reel 1 as a just-photos reel with the test beat and one line of text)", code == 200 and j["ok"], (code, j))
    before = record_bytes(s)
    c.open(s.page_url("photos") + "&test=1")
    c.wait_for("window.Reel && window.Reel.state()", 20)
    ok = wait(c, "document.getElementById('pvWords').textContent.length > 5 && document.querySelectorAll('#txPcs .pc').length === 8", 90)
    case("the watch step's cut arrives and the timeline lays out its eight photos", ok, tl(c))
    time.sleep(1.2)
    case("opening the page writes nothing", record_bytes(s) == before)
    c.js("document.getElementById('watch').scrollIntoView()")
    ok = wait(c, "document.querySelector('.txdock').classList.contains('on')", 6)
    t = tl(c)
    geo = c.js("(function(){ var d = document.querySelector('.txdock').getBoundingClientRect(); return {top: d.top, bottom: d.bottom, ih: innerHeight, sw: document.documentElement.scrollWidth, iw: innerWidth, pad: parseFloat(document.body.style.paddingBottom) || 0, pos: getComputedStyle(document.querySelector('.txdock')).position}; })()")
    case("with the watch step in sight the timeline is docked at the bottom of the window, and the page leaves room under itself for it",
         ok and geo["pos"] == "fixed" and geo["bottom"] <= geo["ih"] + 1 and geo["top"] > 0 and geo["pad"] >= geo["bottom"] - geo["top"], geo)
    words = c.js("({add: document.getElementById('txAdd').textContent, del: document.getElementById('txDel').textContent, lane: document.querySelector('.txdock .lab').textContent,"
                 " fonts: Array.from(document.querySelectorAll('#txFont option')).map(function(o){ return [o.value, o.textContent]; }), hint: document.querySelector('.txdock .hint').textContent,"
                 " note: Array.from(document.querySelectorAll('#watch p.say.sm')).map(function(p){ return p.textContent; })})")
    case("her words: + Add text, Delete text, TEXT, the four fonts, her hint, and her CapCut line under Make this one in CapCut",
         words["add"] == W["tx_add"] and words["del"] == W["tx_del"] and words["lane"] == W["tx_lane"] and words["hint"] == W["tx_hint"]
         and words["fonts"] == [[k, W["tx_" + k]] for k in R.TEXT_FONTS] and W["tx_capcut"] in words["note"], words)
    case("the saved line is on the timeline and on the phone as TEXT: its <img> is words, nothing ran",
         t["boxes"] == [[NASTY]] and t["phoneText"] == NASTY and "<img" not in t["html"] and "<img" not in t["phone"] and c.js("window.__x") is None, t)
    # ---- a line with no words never stops the page saving (ours, v40 fix)
    c.click("#txAdd")
    ok = wait(c, "document.activeElement && document.activeElement.id === 'txIn' && document.getElementById('txIn').value === %s" % json.dumps(W["tx_new"]), 4)
    case("+ Add text: a new line, \"your text\", ready to type over", ok and len([b for r in tl(c)["boxes"] for b in r]) == 2, tl(c))
    c.type_text("Hello beach")
    c.key("Tab")
    ok = until(lambda: [x["t"] for x in (texts_of(s) or {}).get("lines", [])] == [NASTY, "Hello beach"] or None, 8)
    case("typed words are saved with the reel", bool(ok), texts_of(s))
    c.click("#txIn")
    c.key("Mod+A")
    c.key("Backspace")
    c.key("Tab")
    time.sleep(1.2)
    c.js("window.Reel.setVibe('calm')")
    ok = until(lambda: (s.state()["saved"] or {}).get("vibe") == "calm" or None, 8)
    t = tl(c)
    case("ours (v40 fix): with a line's words cleared, the page still saves (the pace changed right after is saved; no \"Reload the page\" line)",
         bool(ok) and W.get("tx_new") is not None and "Reload" not in t["notice"] and rp().WORDS.get("cant_reach", "~") not in t["notice"], (t["notice"], (s.state()["saved"] or {}).get("vibe")))
    case("...the empty line is left out of what is saved, and stays on the page to type into", [x["t"] for x in texts_of(s)["lines"]] == [NASTY] and len([b for r in t["boxes"] for b in r]) == 2, (texts_of(s), t["boxes"]))
    c.js("window.Reel.setVibe('beat')")
    c.click("#txIn")
    c.type_text("Second")
    c.key("Tab")
    ok = until(lambda: [x["t"] for x in (texts_of(s) or {}).get("lines", [])] == [NASTY, "Second"] or None, 8)
    case("words typed into it again are saved", bool(ok), texts_of(s))
    wait(c, "document.querySelectorAll('#txPcs .pc').length === 8 && document.getElementById('pvWords').textContent.length > 5", 30)
    time.sleep(1.0)
    # ---- drags on the timeline
    lines = texts_of(s)["lines"]
    i_sec = next(i for i, b in enumerate([b for r in tl(c)["boxes"] for b in r]) if b == "Second")
    p0, tgt = box_point(c, i_sec), pc_mid(c, 4)
    keys = c.js("window.Reel.pv.plan().pieces.map(function(p){ return 'p:' + p.n; })")
    c.drag((p0["x"], p0["y"]), (p0["x"] + (tgt["l"] - p0["l"]) + 4, p0["y"]), steps=10)
    ok = until(lambda: next((x for x in texts_of(s)["lines"] if x["t"] == "Second"), {}).get("from") == keys[4] or None, 8)
    t = tl(c)
    case("a text box dragged along the timeline lands on the photo under it (the fifth), saved by that photo's number, and the drag is over (no outline left)",
         bool(ok) and t["ghost"] == 0 and t["dragging"] == 0, (texts_of(s), keys, t["ghost"]))
    i_sec = next(i for i, b in enumerate([b for r in tl(c)["boxes"] for b in r]) if b == "Second")
    pr, tgt = box_point(c, i_sec, 0.999), pc_mid(c, 6)
    r = c.js("(function(){ var b = document.querySelectorAll('#txRows .tb')[%d].querySelector('.h.r').getBoundingClientRect(); return {x: b.left + b.width / 2, y: b.top + b.height / 2}; })()" % i_sec)
    c.drag((r["x"], r["y"]), (tgt["r"] - 6, r["y"]), steps=10)
    ok = until(lambda: (lambda x: x.get("from") == keys[4] and x.get("to") == keys[6])(next((x for x in texts_of(s)["lines"] if x["t"] == "Second"), {})) or None, 8)
    case("its right end dragged out stretches it over more photos (the fifth to the seventh)", bool(ok), texts_of(s))
    # the first line (on photo 3, the first) dragged onto the same photos: it drops to a row below, never lost
    i_n = next(i for i, b in enumerate([b for r in tl(c)["boxes"] for b in r]) if b == NASTY)
    p0, tgt = box_point(c, i_n), pc_mid(c, 5)
    c.drag((p0["x"], p0["y"]), (p0["x"] + (tgt["l"] - p0["l"]) + 4, p0["y"]), steps=10)
    ok = until(lambda: (lambda ls: len(ls) == 2 and sorted(x["r"] for x in ls) == [0, 1] and next(x for x in ls if x["t"] == NASTY)["from"] == keys[5])(texts_of(s)["lines"]) or None, 8)
    case("a line dragged onto photos another line covers goes on a row below: both kept", bool(ok) and len(tl(c)["boxes"]) == 2, (texts_of(s), tl(c)["boxes"]))
    # ours (v42 ci): the preview a change asked for, answered while a text box is in the hand (GitHub's slow Mac, Dec 16):
    # its answer redrew the timeline, so the box in the hand snapped back and its outline vanished mid-drag (and the
    # next check, pressing right after the last drop's preview, found no drag at all: (0, 0, 0, 0)). Held here, then let go.
    time.sleep(1.5)
    c.js("(function(){ var R = window.Reel; window.__held = []; window.__post = R.post; R.post = function(u, b){ if (u === '/reel-preview') return new Promise(function(res, rej){ window.__held.push(function(){ window.__post(u, b).then(res, rej); }); }); return window.__post(u, b); }; R.save(); })()")
    held = wait(c, "window.__held.length >= 1", 8)
    flat = [b for r in tl(c)["boxes"] for b in r]
    p0 = box_point(c, flat.index(NASTY))
    c.mouse_move(p0["x"], p0["y"])
    c.mouse_press(p0["x"], p0["y"])
    c.mouse_move(p0["x"] - 30, p0["y"])
    before = tl(c)
    left_before = c.js("(document.querySelector('#txRows .tb.drag') || {style: {}}).style.left || ''")
    c.js("(function(){ var R = window.Reel; R.post = window.__post; window.__held.splice(0).forEach(function(f){ f(); }); })()")
    wait(c, "document.getElementById('pvWords').textContent !== window.Reel.words.pv_working", 30)
    time.sleep(0.4)
    during = tl(c)
    left_during = c.js("(document.querySelector('#txRows .tb.drag') || {style: {}}).style.left || ''")
    c.mouse_move(p0["x"] - 31, p0["y"])
    c.mouse_release(p0["x"] - 31, p0["y"])
    time.sleep(0.5)
    after_t = tl(c)
    case("ours (v42 ci): a preview answered while a text box is in the hand leaves the box where the hand has it and its outline on",
         bool(held) and before["ghost"] == 1 and before["dragging"] == 1 and during["ghost"] == 1 and during["dragging"] == 1
         and left_during == left_before and after_t["ghost"] == 0 and after_t["dragging"] == 0,
         (held, before["ghost"], before["dragging"], during["ghost"], during["dragging"], left_before, left_during, after_t["ghost"], after_t["dragging"]))
    time.sleep(1.5)
    # a drag whose button is let go where the page can't see it ends at the next move
    flat = [b for r in tl(c)["boxes"] for b in r]
    i_n = flat.index(NASTY)
    p0 = box_point(c, i_n)
    c.mouse_move(p0["x"], p0["y"])
    c.mouse_press(p0["x"], p0["y"])
    c.mouse_move(p0["x"] - 30, p0["y"])
    mid = tl(c)
    c.buttons = 0                                   # the button was let go where the page couldn't see it
    c.mouse_move(p0["x"] - 60, p0["y"])
    time.sleep(0.3)
    t = tl(c)
    case("a drag ends the moment a move arrives with no button held (let go outside the window): no outline, nothing left in the hand",
         mid["ghost"] == 1 and mid["dragging"] == 1 and t["ghost"] == 0 and t["dragging"] == 0, (mid["ghost"], mid["dragging"], t["ghost"], t["dragging"]))
    time.sleep(1.0)
    # ours (v22 ci4): a preview asked for by an earlier change and answered late (a slow computer) must not send the
    # phone back to the first photo after a photo was clicked on the timeline: the text being reached for vanished
    # under the hand and the drag on the phone did nothing (GitHub's slow Mac, Dec 15). The answer is held here, then let go.
    c.js("(function(){ var R = window.Reel; window.__held = []; window.__post = R.post; R.post = function(u, b){ if (u === '/reel-preview') return new Promise(function(res, rej){ window.__held.push(function(){ window.__post(u, b).then(res, rej); }); }); return window.__post(u, b); }; R.save(); })()")
    held = wait(c, "window.__held.length >= 1", 8)
    c.click("#txPcs .pc", nth=5, check=False)
    wait(c, "document.querySelector('#pvPhone .txw').textContent.length > 0", 4)
    before_txt = c.js("document.querySelector('#pvPhone .txw').textContent")
    c.js("(function(){ var R = window.Reel; R.post = window.__post; window.__held.splice(0).forEach(function(f){ f(); }); })()")
    wait(c, "document.getElementById('pvWords').textContent !== window.Reel.words.pv_working", 30)
    time.sleep(0.3)
    after_txt = c.js("document.querySelector('#pvPhone .txw').textContent")
    case("ours (v22 ci4): a preview answered late keeps the photo clicked on the timeline (and its text) on the phone, not the first photo",
         bool(held) and bool(before_txt) and after_txt == before_txt and c.js("document.querySelector('#txPcs .pc.pick') === document.querySelectorAll('#txPcs .pc')[5]"),
         (held, before_txt, after_txt))
    # ---- the text on the phone: moved for all of it, Put it back
    c.click("#txPcs .pc", nth=5, check=False)
    wait(c, "document.querySelector('#pvPhone .txw').textContent.length > 0", 4)
    r0 = c.rect("#pvPhone .txw")
    c.drag((r0["cx"], r0["cy"]), (r0["cx"] - 40, r0["cy"] + 150), steps=10, check=False)
    ok = until(lambda: (lambda t2: t2["x"] < 0.45 and t2["y"] > 0.3)(texts_of(s)) or None, 8)
    case("the text dragged on the phone is saved as a new place for all the text", bool(ok), texts_of(s))
    case("...and Put it back shows", c.js("!document.getElementById('txBack').hidden"))
    c.js("document.getElementById('txBack').click()")
    ok = until(lambda: (lambda t2: (t2["x"], t2["y"], t2["size"]) == (0.5, 0.16, 1.0))(texts_of(s)) or None, 8)
    case("Put it back: the middle near the top, its own size", bool(ok), texts_of(s))
    c.set_value("#txFont", "type")
    ok = until(lambda: texts_of(s)["font"] == "type" or None, 8)
    case("the Font menu: Typewriter is saved, and the text on the phone wears it", bool(ok) and c.js("document.querySelector('#pvPhone .txw').classList.contains('lk-type')"), texts_of(s))
    # ---- saved somewhere else while this page has changes of its own (ours, v40 fix)
    time.sleep(1.0)
    theirs = {"lines": [{"t": "from the other window", "from": keys[0], "to": keys[1], "r": 0}], "x": 0.4, "y": 0.5, "size": 1.2, "font": "bold"}
    code, j = save(s, {"texts": theirs}, page="otherwin01")
    ok = wait(c, "document.querySelectorAll('#txRows .tb').length === 1 && document.querySelector('#txRows .tb').textContent === 'from the other window'", 12)
    t = tl(c)
    case("ours (v40 fix): a text saved in another window is shown here, though this page had changed its own text before (Undo is emptied: it could only bring the older text back)",
         code == 200 and ok and t["font"] == "bold" and t["undo"], (code, t["boxes"], t["font"], t["undo"]))
    c.js("window.Reel.setVibe('calm')")
    until(lambda: (s.state()["saved"] or {}).get("vibe") == "calm" or None, 8)
    time.sleep(0.5)
    case("...and this page's next save does not put its older text back over it", texts_of(s) == theirs, texts_of(s))
    c.js("window.Reel.setVibe('beat')")
    until(lambda: (s.state()["saved"] or {}).get("vibe") == "beat" or None, 8)
    # ---- the most a reel may hold
    many = {"lines": [{"t": "line %d" % k, "from": keys[k % 8], "to": keys[k % 8], "r": k // 8} for k in range(R.TEXT_LINES_MOST)], "x": 0.5, "y": 0.16, "size": 1.0, "font": "clean"}
    code, j = save(s, {"texts": many}, page="otherwin01")
    ok = wait(c, "document.querySelectorAll('#txRows .tb').length === %d" % R.TEXT_LINES_MOST, 12)
    t = tl(c)
    case("ours (v40 fix): at the most lines a reel may hold (%d), + Add text is off: one more would have had every save refused" % R.TEXT_LINES_MOST, code == 200 and ok and t["add"], (code, t["add"]))
    c.click("#txRows .tb", nth=0, check=False)
    wait(c, "document.getElementById('txTf').classList.contains('on')", 4)
    c.js("document.getElementById('txDel').click()")
    ok = until(lambda: len(texts_of(s)["lines"]) == R.TEXT_LINES_MOST - 1 or None, 8)
    case("...Delete text takes one away (saved), and + Add text is on again", bool(ok) and not tl(c)["add"], len(texts_of(s)["lines"]))
    code, j = save(s, {"texts": theirs}, page="otherwin01")
    wait(c, "document.querySelectorAll('#txRows .tb').length === 1", 12)
    # ---- the space bar, a narrow window, reduced motion
    c.js("document.activeElement && document.activeElement.blur()")
    c.key("Space")
    ok = wait(c, "window.Reel.pv.playing()", 4)
    c.key("Space")
    ok2 = wait(c, "!window.Reel.pv.playing()", 4)
    case("the space bar plays and pauses while the timeline is docked", ok and ok2)
    errs = c.page_errors()
    case("no errors on the page so far", not errs, errs[:3])
    for wdt, hgt in ((700, 900), (390, 844)):
        c.cdp("Emulation.setDeviceMetricsOverride", {"width": wdt, "height": hgt, "deviceScaleFactor": 1, "mobile": False})
        c.cdp("Emulation.setEmulatedMedia", {"features": [{"name": "prefers-reduced-motion", "value": "reduce"}]})
        time.sleep(0.5)
        c.js("document.getElementById('watch').scrollIntoView()")
        time.sleep(0.6)
        g = c.js("(function(){ var d = document.querySelector('.txdock'), r = d.getBoundingClientRect(), tr = document.getElementById('txTrack').getBoundingClientRect();"
                 " return {on: d.classList.contains('on'), l: r.left, r: r.right, top: r.top, bottom: r.bottom, iw: innerWidth, ih: innerHeight, sw: document.documentElement.scrollWidth,"
                 " trl: tr.left, trr: tr.right, boxes: document.querySelectorAll('#txRows .tb').length}; })()")
        case("%d px wide, reduced motion: the timeline is still docked inside the window, its track scrolls inside itself, and the page has no sideways scroll" % wdt,
             g["on"] and g["l"] >= 0 and g["r"] <= g["iw"] + 1 and g["trl"] >= 0 and g["trr"] <= g["iw"] + 1 and g["sw"] <= g["iw"] + 1 and g["bottom"] <= g["ih"] + 1 and g["boxes"] == 1, g)
        p0 = box_point(c, 0)
        if 0 <= p0["x"] <= wdt:
            c.mouse_move(p0["x"], p0["y"])
            c.mouse_press(p0["x"], p0["y"])
            c.mouse_move(p0["x"] + 25, p0["y"])
            c.mouse_release(p0["x"] + 25, p0["y"])
            time.sleep(0.3)
            t = tl(c)
            case("...and a drag there ends when the button is let go", t["ghost"] == 0 and t["dragging"] == 0, (t["ghost"], t["dragging"]))
    c.cdp("Emulation.clearDeviceMetricsOverride", {})
    c.cdp("Emulation.setEmulatedMedia", {"features": []})
    errs = c.page_errors()
    case("no errors on the page", not errs, errs[:3])
    case("nothing asked of the internet", not c.outside_requests(), c.outside_requests()[:3])
    case("nothing of the text ran as a script", c.js("window.__x") is None)


def check_page_fixes(c, s, sid):
    """The review round (three reviewers, Dec 11): the zoom group in its row, double-click plays and pauses, words being
    typed kept when something else saves, and + Add text after the clicked photo left the reel."""
    R = rp()

    def dock_in_sight():
        c.js("document.getElementById('watch').scrollIntoView()")
        time.sleep(0.7)
        return wait(c, "document.querySelector('.txdock').classList.contains('on') && document.querySelectorAll('#txPcs .pc').length > 0", 30)
    # ---- the zoom slider and + are in the window
    for wdt, hgt in ((1100, 1000), (800, 800), (390, 844)):
        c.cdp("Emulation.setDeviceMetricsOverride", {"width": wdt, "height": hgt, "deviceScaleFactor": 1, "mobile": False})
        time.sleep(0.5)
        dock_in_sight()
        g = c.js("(function(){ var o = {iw: innerWidth, ih: innerHeight}; ['txZo', 'txZ', 'txZi'].forEach(function(k){ var r = document.getElementById(k).getBoundingClientRect(); o[k] = [Math.round(r.left), Math.round(r.right), Math.round(r.top), Math.round(r.bottom)]; }); return o; })()")
        inside = all(g[k][0] >= 0 and g[k][1] <= g["iw"] + 1 and g[k][3] <= g["ih"] + 1 and g[k][1] - g[k][0] >= 20 for k in ("txZo", "txZ", "txZi"))
        case("ours (v40 fix): %d px wide, the timeline's zoom (the minus, the slider and the plus) is inside the window, the slider a slider's width" % wdt,
             inside and g["txZ"][1] - g["txZ"][0] >= 80, g)
    c.cdp("Emulation.clearDeviceMetricsOverride", {})
    time.sleep(0.5)
    dock_in_sight()
    w0 = c.rect("#txPcs .pc")["w"]
    c.click("#txZi")
    time.sleep(0.3)
    w1 = c.rect("#txPcs .pc")["w"]
    c.click("#txZo")
    time.sleep(0.3)
    case("...and the plus can be pressed: the photos on the timeline get wider, the minus brings them back", w1 > w0 + 5 and abs(c.rect("#txPcs .pc")["w"] - w0) < 2, (w0, w1))
    # ---- double-click plays and pauses
    c.js("document.activeElement && document.activeElement.blur()")
    r = c.rect("#txRuler")
    spot = (r["x"] + 90, r["cy"])
    c.double_click(spot)
    ok = wait(c, "window.Reel.pv.playing()", 4)
    time.sleep(0.7)
    c.double_click(spot)
    ok2 = wait(c, "!window.Reel.pv.playing()", 4)
    case("ours (v40 fix): a double-click on the timeline's ruler plays, and a second one pauses (the line under it says so; no double-click ever arrived)", ok and ok2, (ok, ok2))
    time.sleep(0.7)
    c.double_click("#txPcs .pc", nth=2, check=False)
    ok = wait(c, "window.Reel.pv.playing()", 4)
    time.sleep(0.9)
    still = c.js("window.Reel.pv.playing()")
    c.key("Space")
    ok2 = wait(c, "!window.Reel.pv.playing()", 4)
    case("...on a photo in the track too, and it keeps playing (the second press's click does not stop it)", ok and still and ok2, (ok, still, ok2))
    time.sleep(0.7)
    c.click("#txRows .tb", nth=0, check=False)
    time.sleep(0.4)
    case("...a single press still only selects (nothing plays)", not c.js("window.Reel.pv.playing()") and tl(c)["fieldOn"], tl(c)["fieldOn"])
    # ---- words being typed when something else saves the reel
    was = texts_of(s)["lines"][0]["t"]
    c.click("#txIn")
    c.key("End")
    c.type_text(" typed by hand")
    time.sleep(0.3)
    code, j = save(s, {"vibe": "calm"}, page="otherwin02")
    ok = until(lambda: (texts_of(s)["lines"] or [{}])[0].get("t") == was + " typed by hand" or None, 15)
    t = tl(c)
    focus = c.js("document.activeElement === document.getElementById('txIn')")
    case("ours (v40 fix): words being typed into a line while something else saves the reel (the chat, a second window) are kept: saved on top of what arrived",
         code == 200 and bool(ok), (code, texts_of(s)["lines"], t["notice"]))
    case("...the cursor is still in the box with the words in it, and what the other side saved is kept too (the pace)",
         focus and t["field"] == was + " typed by hand" and t["fieldOn"] and (s.state()["saved"] or {}).get("vibe") == "calm", (focus, t["field"], (s.state()["saved"] or {}).get("vibe")))
    c.key("Tab")
    time.sleep(0.5)
    c.js("window.Reel.setVibe('beat')")
    until(lambda: (s.state()["saved"] or {}).get("vibe") == "beat" or None, 8)
    wait(c, "document.querySelectorAll('#txPcs .pc').length === 8 && document.getElementById('pvWords').textContent.length > 5", 30)
    time.sleep(1.2)
    # ---- + Add text after the clicked photo was taken out of the reel
    dock_in_sight()
    n = c.count("#txPcs .pc")
    c.click("#txPcs .pc", nth=n - 1, check=False)
    time.sleep(0.5)
    gone = c.js("(function(){ var ps = window.Reel.pv.plan().pieces; return ps[ps.length - 1].n; })()")
    picked = c.js("document.querySelectorAll('#txPcs .pc.pick').length")
    took = c.js("(function(){ var bs = Array.from(document.querySelectorAll('button.x')).filter(function(b){ return /take/i.test(b.getAttribute('aria-label') || b.title || ''); });"
                " if (!bs.length) return 0; bs[bs.length - 1].click(); return bs.length; })()")
    ok = wait(c, "document.querySelectorAll('#txPcs .pc').length === %d" % (n - 1), 40)
    left = c.js("window.Reel.pv.plan().pieces.map(function(p){ return p.n; })")
    case("(the last photo is clicked in the timeline, then taken out of the reel with its own x)", picked == 1 and took and ok and gone not in left, (picked, took, gone, left))
    lines0 = len(texts_of(s)["lines"])
    dock_in_sight()
    c.click("#txAdd")
    time.sleep(0.6)
    c.js("document.activeElement && document.activeElement.blur()")
    c.js("window.Reel.setVibe('build')")
    ok = until(lambda: (s.state()["saved"] or {}).get("vibe") == "build" or None, 10)
    t = tl(c)
    ls = texts_of(s)["lines"]
    case("ours (v40 fix): + Add text after the clicked photo left the reel still saves: the pace changed right after is saved, no \"Reload the page\" line",
         bool(ok) and "Reload" not in t["notice"] and R.WORDS.get("cant_reach", "~") not in t["notice"], (t["notice"], (s.state()["saved"] or {}).get("vibe")))
    case("...and the new line sits on a photo that is in the reel", len(ls) == lines0 + 1 and all(isinstance(x.get("from"), str) and x["from"] for x in ls)
         and any(x["t"] == R.WATCH_WORDS["tx_new"] and x["from"] in ["p:%d" % k for k in left] for x in ls), ls)
    errs = c.page_errors()
    case("no errors on the page after all of it", not errs, errs[:3])


def check_broll_page(c, s):
    rc, out = s.cmd("reel_page.py", "reels", KIT, "--open", "Reel 2")
    kind = (s.state() or {}).get("kind")
    if rc != 0 or kind != "broll":
        print("SKIP  the B-roll page: no B-roll reel in this run (the broll part makes it)", flush=True)
        s.cmd("reel_page.py", "reels", KIT, "--open", "Reel 1")
        return
    c.open(s.page_url("broll") + "&test=1")
    c.wait_for("window.Reel && window.Reel.state()", 20)
    ok = wait(c, "document.querySelectorAll('#txPcs .pc.cl').length === 3", 90)
    t = tl(c)
    both = c.js("({os: !!document.getElementById('osBox') && !document.getElementById('osBox').hidden, dock: !!document.querySelector('.txdock'), font: !!document.getElementById('txFont')})")
    case("a B-roll reel's page: the timeline lays out its three clips, with the lines that sit on them (the one on a clip that isn't in the reel is not drawn)",
         ok and sorted(b for r in t["boxes"] for b in r) == ["first two clips", "the last", "under"], t["boxes"])
    case("...and it has both the older Words on screen box and the new text (both go into CapCut)", both["os"] and both["dock"] and both["font"], both)
    errs = c.page_errors()
    case("no errors on the B-roll page", not errs, errs[:3])
    s.cmd("reel_page.py", "reels", KIT, "--open", "Reel 1")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--work", help="a folder under /private/tmp for this run (made if missing)")
    ap.add_argument("--port", type=int, default=8861)
    ap.add_argument("--chrome", action="store_true", help="also drive the real page in a hidden Chrome (run alone, under tests/guard.py)")
    ap.add_argument("--only", choices=("words", "saves", "make", "hand", "broll", "page"))
    a = ap.parse_args()
    work = Path(a.work).resolve() if a.work else Path(tempfile.mkdtemp(prefix="v40-reel-text-", dir="/private/tmp"))
    if Path("/private/tmp") not in work.parents:
        print("STOP: --work must be under /private/tmp")
        return 2
    if 8790 <= a.port <= 8799:
        print("STOP: not on the Assistant's own ports")
        return 2
    run = work / time.strftime("text-%H%M%S")
    run.mkdir(parents=True)
    os.environ["STUDIO_HOME"] = str(run / "kit" / "studio")       # before reel_page is imported here: never the real one
    group("her words, and the page's own rules, read from the code", check_words)
    if a.only == "words":
        return rpc.summary()
    if not Path("/usr/bin/sips").exists():
        print("SKIP  the rest: the pretend kit is made with the Mac's own tools", flush=True)
        return rpc.summary()
    s = rpc.Setup(run, a.port)
    s.env["STUDIO_NO_WINDOWS_FOR_TESTS"] = "1"
    s.env["STUDIO_IDEAS_POPUP_FOR_TESTS"] = "off"
    s.make()
    s.start()
    want = a.only
    try:
        case("the page server is on a port of this test's own (%d)" % s.port, a.port <= s.port < a.port + 10 and not 8790 <= s.port <= 8799)
        code, out = s.cmd("reel_page.py", "open", str(s.kit))
        case("(set up: the page's small copies made first)", code == 0, out[-200:])
        music = s.kit / "Music"
        music.mkdir(exist_ok=True)
        shutil.copy(rpc.BEAT60, music / "Test beat.wav")
        sid = rpc.song_of(s, KIT, "Test beat")
        picks = rpc.pk(PICKS)
        code, j = save(s, {"picks": picks, "mine_picks": picks, "mine": True, "song": sid, "vibe": "beat", "kind": "photos"}, page="textpage1")
        case("(set up: a just-photos reel of eight photos on the test beat)", code == 200 and bool(sid), (code, j, sid))
        first = None
        if want in (None, "make"):
            job = make(s, picks, sid)
            first = job.get("project")
            case("(a reel made before any text was added)", job["state"] == "done" and bool(first), job)
        group("the saves: checked field by field, refused whole, the counter and the open reel", check_saves, s, sid)
        if want == "saves":
            return rpc.summary()
        if want in (None, "make"):
            group("the make: no text, two rows in a pretend CapCut folder, a new order, a photo taken out", check_make, s, sid, run, first)
        if want in (None, "hand"):
            group("a text record changed by hand still makes the reel", check_by_hand, s, sid, run, picks)
        if want in (None, "broll"):
            try:
                clips = rfc.make_clips(run / "clips")
            except Exception as e:  # noqa: BLE001
                clips = None
                print("SKIP  B-roll: this computer can't make the test clips (%s)" % e.__class__.__name__, flush=True)
            if clips:
                group("B-roll: the older words on screen and the new text, lines on clips", check_broll, s, sid, run, clips)
        if a.chrome and want in (None, "page", "broll"):
            if not chrome_drive.find_chrome():
                print("SKIP  the page in a browser: no Chrome on this computer", flush=True)
            else:
                if want in (None, "page"):
                    with chrome_drive.Chrome(work=str(run), size=(1100, 1000), extra_args=rfc.LIGHT) as c:
                        group("the text timeline on the real page", check_page, c, s, sid)
                        group("the review round's fixes on the real page", check_page_fixes, c, s, sid)
                with chrome_drive.Chrome(work=str(run), size=(1100, 1000), extra_args=rfc.LIGHT) as c:
                    group("a B-roll reel's page", check_broll_page, c, s)
        elif not a.chrome:
            print("SKIP  the page in a browser: run with --chrome (alone, under tests/guard.py)", flush=True)
    finally:
        s.stop()
    return rpc.summary()


if __name__ == "__main__":
    sys.exit(main())
