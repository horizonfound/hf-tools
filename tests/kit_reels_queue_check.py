#!/usr/bin/env python3
"""The post kit and the posting queue with several reels, and captions optional (Nicole's v25, sections 6 and 7),
checked by request and on the real pages in a HIDDEN Chrome.

    python3 tests/kit_reels_queue_check.py [--port 9940] [--work <a folder to keep the run in>] [--no-chrome]
                                           [--only words|optional|reels|video|names|cover|chat|reminders|guard|page|posting]

What it does, on pretend Assistants it makes itself in a throwaway folder (the words page check's own: one kit, a
few tiny pictures; nothing of a client's, nothing of the real ~/.studio, no drive, never the real Calendar):
  * her words: every new line on the kit page and in the cover picker against her own v25 page and her own
    posting queue changes, when her handoff is on this computer (it is never in the repository; else SKIP);
  * captions are optional: Put it on my calendar (step 2 since v39) works once the piece is made, and nothing is
    asked about a caption; a piece that is not made is still refused;
  * a shoot with more than one reel: a preview of each reel by name on the Reel card (up to 7 photos, "In CapCut:
    <newest project>" or "Not made yet", "No photos picked yet."), and each reel in step 2 as the calendar says it
    ("Ready · on your calendar Wed, Nov 11"), with a Put it on my calendar button of its own when it isn't on it;
  * each reel its own piece: the first keeps the kit's existing reel piece (no id renamed, its date and place
    kept), every other gets one of its own under the kit's own collision-proof name; pieces carry which reel and
    its name; a reel renamed is shown by its new name; a shoot with ONE reel is in the queue with the very same
    fields as before;
  * the queue's names: "<shoot> reel · <reel name>" on the page, "<shoot> reel (<reel name>)" in the chat;
  * the reel cover picker's photos: that reel's own, in the order it plays, whichever reel is open;
  * the chat: ready "<piece>" --reel "<name>" (a reel that isn't made, or a name that fits none, changes
    nothing), and a reel found by its name;
  * reminders (a pretend calendar only): each reel's piece has its own event, and one with no caption says so in
    its notes;
  * who may press and what a press may say: a reel id that isn't one, another page's Origin, a field too many;
  * the kit page itself (when there is a Chrome): each reel's own Put it on my calendar, which day in her pop-up, the
    reel pressed is the one that goes on, a name with a tag in it shown as letters; a phone's width;
  * Your grid (since v39 the posting queue's page is gone): each reel's own photos in the cover picker, in the order
    it plays, "+ Use a different photo" opening "Any other photo from the shoot" (open already when the cover is
    one of those); a carousel's slides.

No folder is ever opened and CapCut is never started. The page servers and the hidden Chrome are this test's own
and are stopped at the end. Every line says PASS, FAIL or SKIP; exit 1 only when something FAILED. Python 3.9,
standard library only, a Mac or a PC.
"""
import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPTS = ROOT / "plugins" / "the-engine" / "skills" / "studio-manager" / "scripts"
sys.path.insert(0, str(HERE))
import chrome_drive  # noqa: E402
from chrome_drive import case, group  # noqa: E402
import words_page_check as wpc  # noqa: E402  (its pretend Assistant: one kit, the page server, words.py from the chat)
import posting_panel_check as ppc  # noqa: E402  (the panel's own helpers)
import posting_reminders_page_check as rpc  # noqa: E402  (the pretend calendar's helpers)

KIT, SHORT, PROJECT, HOOKS = wpc.KIT, wpc.SHORT, wpc.PROJECT, wpc.HOOKS
KQ = quote(KIT, safe="")
PAGE = "/content/%s/Post%%20kit.html" % KQ
SECOND = "White <b>Backdrop"                 # a reel's name is theirs: a tag in it must only ever show as letters
# The same name where it is part of a FILE's name: a PC cannot make a file with < or > in its name, so there it is the
# name the reel page itself gives a saved video (those characters become a space); a Mac keeps the tag, to show as letters.
SECOND_FILE = "White b Backdrop" if wpc.WINDOWS else SECOND
THIRD = "Zoë's 🌊 third"
P1, P2, P3 = PROJECT, SHORT + " reel 4", SHORT + " reel 5"
LOCK_TAIL = " first. Then put it on your calendar to give it a day."
READY = "It's ready! Put it on your calendar to give it a day."
PUT = "Put it on my calendar"
MADE_NOT = ": made, not on your calendar yet " + PUT        # a reel's row in step 2, with its button
NOT_MADE = ": not made yet " + PUT
NOCAP_TITLE = "You haven't written a caption for your %s yet"
NOCAP_TEXT = "That's okay. Do you still want to add it to your posting queue, or write your caption first?"
FROM_REEL = "From your reel, in the order it plays"
USE_OTHER = "+ Use a different photo"
HIDE_OTHER = "Hide the other photos"
ANY_OTHER = "Any other photo from the shoot"
NO_CAPTION_NOTE = "No caption yet. Write it on your words page in the post kit."
ONLY = None


def skip(line):
    print("SKIP  " + line, flush=True)


def want(name):
    return ONLY is None or ONLY == name


def her(*parts):
    """A file of her newest handoff from v25 on (v25 brought these pages; v27 changed only the bar and the Reels card), or
    None when it is not on this computer."""
    for base in (ROOT, Path("/Users/dustindamron/Projects/hf-tools")):
        for h in sorted((base / "reference-private").glob("nicole-handoff-v2[5-9]-*"), reverse=True):
            f = h.joinpath("Carousel designer and reel picker", *parts)
            if f.is_file():
                return f
    return None


# ---------- a pretend Assistant, and its reels ----------

def fresh(work, name, port, backend="none"):
    s = wpc.Setup(work / name, port)
    s.env.update(STUDIO_NO_WINDOWS_FOR_TESTS="1", STUDIO_CARD_FOR_TESTS="none", REMINDERS_BACKEND=backend)
    s.make()
    return s


def rrec(s):
    f = s.kit / ".kit" / "reel-page.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.is_file() else {}      # no record until the reel page is first opened


def wrec(s, rec):
    f = s.kit / ".kit" / "reel-page.json"
    tmp = f.with_name("reel-page.json.test")
    tmp.write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
    os.replace(str(tmp), str(f))


def new_reel(s, name):
    code, out = s.cmd("reel_page.py", "reels", KIT, "--new", "--name", name)
    if code != 0:
        raise RuntimeError("a new reel could not be started: " + out[-300:])


def fields(rec, vid):
    """One reel's own fields in the record, to change: the top of the record for the open reel, its "data" else."""
    if rec.get("current", "v1") == vid or not rec.get("versions"):
        return rec
    v = next(x for x in rec["versions"] if x["id"] == vid)
    return v.setdefault("data", {})


def set_picks(s, vid, ns):
    """Their own order for one reel ("I'll drag them in myself"), as the reel page saves it."""
    rec = rrec(s)
    f = fields(rec, vid)
    order = [{"n": n, "h": ""} for n in ns]
    saved = dict(f.get("saved") or {"song": None, "vibe": "beat", "footage": None, "style": "first", "ask": "", "feel": "", "sel": {}})
    saved.update(mine=True, picks=order, mine_picks=order, updated=time.time())
    f["saved"] = saved
    wrec(s, rec)


def set_made(s, vid, project):
    """A reel made on the reel page: its "made" entry, marked with which reel (as reel_page.py writes it)."""
    rec = rrec(s)
    rec.setdefault("made", []).append({"project": project, "picks": "1,2", "vibe": "beat", "footage": None, "version": vid, "when": time.time()})
    wrec(s, rec)


def set_video(s, vid, name):
    """A B-roll reel saved whole from the reel page (Save my video, Nicole's v27): its "made" entry carries the video's
    file name and no CapCut project (reel_page.py writes it so), and the file is in the shoot's Reels folder."""
    rec = rrec(s)
    rec.setdefault("made", []).append({"video": name, "picks": "", "vibe": "beat", "footage": "broll", "clips": ["u1-aaaaaa"],
                                       "song": "", "song_id": "", "version": vid, "when": time.time(), "variation": 0,
                                       "song_start": None, "seconds": 4.5})
    wrec(s, rec)
    (s.kit / "Reels").mkdir(exist_ok=True)
    (s.kit / "Reels" / name).write_bytes(b"\x00" * 2000)


def video_stem(s):
    """The name reel_page.py itself would give the open reel's saved video (without ".mp4"), asked of it in its own process."""
    ask = ("import sys; from pathlib import Path; sys.stdout.reconfigure(encoding='utf-8'); sys.path.insert(0, sys.argv[2]); "
           "import reel_page as rp; k = Path(sys.argv[1]); sys.stdout.write(rp.video_stem(k, rp.load(k)))")
    r = subprocess.run([sys.executable, "-c", ask, str(s.kit), str(SCRIPTS)], capture_output=True, text=True, encoding="utf-8", env=s.env, cwd=str(SCRIPTS))
    if r.returncode != 0:
        raise RuntimeError("reel_page.video_stem: " + (r.stdout + r.stderr)[-300:])
    return r.stdout


def two_reels(s, second_made=True):
    """Reel 1 (the kit's pick 1,2,3,4; made from the chat: P1) and a second reel with its own order 6,5 (made: P2)."""
    s.reel_made()
    new_reel(s, SECOND)
    set_picks(s, "v2", [6, 5])
    if second_made:
        set_made(s, "v2", P2)


def look(s):
    code, _, raw = s.http("GET", PAGE)
    return code, raw.decode("utf-8")


def box(t, name):
    """The text of one data-box of the kit page, tags taken out."""
    m = re.search(r"<div class='w q[^']*' data-box='%s'>(.*?)</div>(?=</div></a>|<div class='w|</div>\s*</a>)" % name, t, re.S)
    return m.group(1) if m else ""


def text_of(fragment):
    return html.unescape(re.sub(r"<[^>]+>", "\x1f", fragment))


def add_button(t, piece="reel"):
    m = re.search(r"<button class='qbtn' type='button' data-put='%s'([^>]*)>" % piece, t)
    return m.group(1) if m else None


def put_buttons(t):
    """Which reels have a Put it on my calendar of their own in step 2."""
    return re.findall(r"<button class='putit' type='button' data-put='reel' data-reel='(v\d+)'>" + PUT + "</button>", t)


def reel_rows(t):
    m = re.search(r"<ul class='qreels'>(.*?)</ul>", t, re.S)
    return [html.unescape(re.sub(r"<[^>]+>", "", li)) for li in re.findall(r"<li[^>]*>(.*?)</li>", m.group(1), re.S)] if m else []


def previews(t):
    """[(the reel's name, how many photos its strip draws, its +N, its status line)] for each .onereel of the Reel card.
    (v38, Nicole Dec 2: each preview opens THAT reel, and is titled 'Open this reel'; a preview without it is not found.)"""
    out = []
    for m in re.finditer(r"<div class='onereel' data-reel='(v\d+)' title='Open this reel'><div class='rn'>(.*?)</div>(.*?)(?=<div class='onereel'|<div class='status'><button|<p class='went'>)", t, re.S):
        body = m.group(3)
        more = re.search(r"<span class='more'>(\+\d+)</span>", body)
        st = re.search(r"<div class='status'>(.*?)</div>", body, re.S)
        out.append((m.group(1), html.unescape(m.group(2)), len(re.findall(r"<img ", body)), more.group(1) if more else "",
                    html.unescape(re.sub(r"<[^>]+>", "", st.group(1))) if st else "", "No photos picked yet." in body))
    return out


def reel_pieces(s):
    return {x["id"]: x for x in s.posting().get("pieces", []) if re.search(r"-reel(-v\d+)?$", x.get("id", ""))}


def add(s, piece="reel", **more):
    return s.http("POST", "/words-queue", dict({"kit": KIT, "piece": piece}, **more))[:2]


# ---------- 1. her words ----------

def check_words(s):
    os.environ["STUDIO_HOME"] = str(s.studio)
    sys.path.insert(0, str(SCRIPTS))
    import kit as k
    import posting_queue as pq
    K = k.KIT_WORDS
    case("the kit page's lines are hers, word for word",
         K["reel_empty"] == "No photos picked yet." and (K["r_not"], K["c_made_not"], K["c_on"], K["c_put"]) == ("not made yet", "made, not on your calendar yet", "on your calendar {day}", PUT)
         and K["ready"] == READY and K["locked"] == LOCK_TAIL)
    case("the two v24 lines that asked for a caption first are gone (captions are optional now)", "need_both" not in K and "need_caption" not in K
         and "write its caption" not in json.dumps(K).lower())
    case("no line of the page says Claude, and none has an em dash", not any("Claude" in v or "—" in v for v in K.values()))
    import ideas_page as ipg
    js = ipg.GRIDV_JS + json.dumps(ipg.CAL_WORDS, ensure_ascii=False)
    for w in (FROM_REEL, USE_OTHER, HIDE_OTHER, ANY_OTHER):
        case("Your grid's cover picker says her %r" % w, w in js)
    f = her("pages", "post-kit.html")
    if f is None:
        skip("her words against her own page (v25 or newer): her handoff (reference-private) isn't on this computer")
    else:
        t = html.unescape(f.read_text(encoding="utf-8")).replace("\\'", "'")
        new = ("reel_empty", "r_not")
        bad = [(key, frag) for key in new for frag in re.split(r"\{\w+\}", K[key]) if frag.strip() and frag not in t]
        case("each of those %d lines is in her newest pages/post-kit.html (v25 or later)" % len(new), not bad, bad)
        raw = f.read_text(encoding="utf-8")
        rules = [ln for ln in k.REELS_STYLE.splitlines() if ln.strip() and not ln.strip().startswith("/*")]   # her rules; a comment is ours
        missing = [ln for ln in rules if ln not in raw]
        case("her %d style lines for the reel previews, the list of reels and the question box are in our page as she wrote them" % len(rules),
             len(rules) >= 11 and not missing and k.REELS_STYLE in k.CSS, missing[:3])
        case("her box's markup: a dialog, labelled by its title, with a close button", "role=\"dialog\" aria-modal=\"true\" aria-labelledby=\"nocapTitle\"" in raw
             and "role='dialog' aria-modal='true' aria-labelledby='nocapTitle'" in k.ASK_BOX and "aria-label='Close'" in k.ASK_BOX)
    d = her("plugin-changes", "posting_queue-since-v24.diff")
    if d is None:
        skip("her posting queue changes: her handoff (reference-private) isn't on this computer")
    else:
        t = d.read_text(encoding="utf-8")
        for w in (FROM_REEL, USE_OTHER, HIDE_OTHER, ANY_OTHER):
            case("her posting queue has %r" % w, w in t)
        case("her chat name for a reel's piece: '<shoot> reel (<reel name>)'", "(f\" ({p['reel_name']})\" if p.get(\"reel_name\") else \"\")" in t
             and pq.piece_name({"shoot_name": "Katie", "kind": "reel", "reel_name": "Fun Maternity"}) == "Katie reel (Fun Maternity)"
             and pq.piece_name({"shoot_name": "Katie", "kind": "reel"}) == "Katie reel"
             and pq.piece_name({"shoot_name": "Katie", "kind": "single", "n": 2}) == "Katie single 2")
    # which reel a piece is, from its name alone
    ids = {"kit:a-reel": "v1", "kit:a-reel-v2": "v2", "kit:a-reel-v12": "v12", "kit:smith-reel-v2-reel": "v1", "kit:a-reel-v0": "v1"}
    got = {i: pq.reel_version({"id": i}) for i in ids}
    case("which reel a piece is, is read from its name: '...-reel' the first, '...-reel-v2' the second", got == ids, got)
    roles = {i: pq.kit_role({"id": i, "kit": "/x/A"}) for i in ("kit:a-reel", "kit:a-reel-v2", "kit:a-carousel", "kit:a-single-3", "kit:a-reel-v0", "kit:a-reel-vx")}
    case("a reel's own piece is a reel; nothing else became one", roles == {"kit:a-reel": "reel", "kit:a-reel-v2": "reel", "kit:a-carousel": "carousel",
                                                                           "kit:a-single-3": "single", "kit:a-reel-v0": "", "kit:a-reel-vx": ""}, roles)


# ---------- 2. captions are optional ----------

def check_optional(s):
    s.start()
    code, t = look(s)
    case("nothing made: 'Make your reel first. Then put it on your calendar ...', locked, for the reel and the carousel", code == 200
         and ("Make your reel" + LOCK_TAIL) in text_of(t) and ("Make your carousel" + LOCK_TAIL) in text_of(t) and add_button(t) is None)
    code, j = add(s)
    case("a reel that isn't made is refused, and nothing is written", code == 409 and j["ok"] is False and not s.posting(), (code, j))
    s.reel_made()
    s.slides_made(3)
    code, t = look(s)
    case("made, no caption: 'It's ready! ...' all the same (v36 section 4: nothing is said about words)",
         text_of(box(t, "queue-reel")).count(READY) == 1 and "caption" not in text_of(box(t, "queue-reel")).lower(), text_of(box(t, "queue-reel")))
    case("...Put it on my calendar is live and asks nothing first (no data-nocap on the reel or the carousel)", add_button(t) is not None
         and "data-nocap" not in add_button(t) and "data-nocap" not in add_button(t, "carousel") and "disabled" not in add_button(t))
    body = t.split("<script", 1)[0]                   # the page itself, before its words and its script
    case("the page's question box is on it once, hidden, after the last card; the caption question's words are nowhere",
         body.count("id='nocap'") == 1 and "<div class='nocap' id='nocap' hidden" in body and body.index("id='nocap'") > body.rindex("</a>")
         and NOCAP_TEXT not in t and (NOCAP_TITLE % "reel") not in t, (body.count("id='nocap'"), NOCAP_TEXT in t))
    case("the page never asks with a browser pop-up", not re.search(r"\b(alert|confirm|prompt)\s*\(", t))
    case("showing the page added nothing", not s.posting())
    code, j = add(s)
    x = s.queue_piece("reel") or {}
    case("Add to my queue with no caption: added, ready to post", code == 200 and j["ok"] and j["queue"]["status"] == "green" and x.get("status") == "green", (code, j))
    case("a shoot with one reel is in the queue with the same fields as ever: no version, no reel name",
         "version" not in x and "reel_name" not in x and x["id"] == "kit:" + re.sub(r"[^a-z0-9]+", "-", KIT.lower()).strip("-")[:40] + "-reel", sorted(x))
    code, j = add(s, "carousel")
    case("a carousel with no caption too", code == 200 and (s.queue_piece("carousel") or {}).get("status") == "green", (code, j))
    code, j = add(s)
    case("added twice: still one reel piece", code == 200 and len(reel_pieces(s)) == 1)
    st = ppc.page_state(s)
    g = next(x for x in st["greens"] if x["role"] == "reel")
    case("the queue's state holds no reel name for a shoot with one reel", g.get("reel_name") is None, g)
    code, p, _ = ppc.panel(s, g["id"])
    case("its panel: no words row at all (v36 section 4: no captions in the queue)", code == 200 and p.get("words") is None, p.get("words"))
    # with a caption the page says it's ready and asks nothing
    s2 = s
    s2.words("draft", "reel", {"caption": "MINI SESSIONS are coming to Laguna Beach on December 4th!!!", "hooks": HOOKS})
    p_ = s2.posting()
    for y in p_["pieces"]:
        if y["id"].endswith("-reel"):
            y["status"] = "yellow"
            y.pop("slot", None)
            y.pop("date", None)
    s2.write_posting(p_)
    code, t = look(s2)
    case("with a caption in an older record: 'It's ready! ...' and a button that asks nothing, just the same", READY in text_of(box(t, "queue-reel")) and add_button(t) is not None
         and "data-nocap" not in add_button(t), text_of(box(t, "queue-reel")))
    s.stop()


# ---------- 3. a shoot with more than one reel ----------

def check_reels(s):
    s.reel_made()
    s.start()
    add(s)                                           # in the queue while the shoot still has one reel
    was = dict(s.queue_piece("reel"))
    two_reels(s, second_made=False)
    code, t = look(s)
    pv = previews(t)
    case("the Reel card shows a preview of each reel by name, each titled 'Open this reel' (v38)", [(v, n) for v, n, *_ in pv] == [("v1", "Reel 1"), ("v2", SECOND)], pv)
    case("...the first: its 4 photos and 'In CapCut: <its project>'; the second: its 2 photos and 'Not made yet'",
         len(pv) == 2 and pv[0][2:5] == (4, "", "In CapCut: " + P1) and pv[1][2:5] == (2, "", "Not made yet"), pv)
    case("a reel's name with a tag in it is only ever letters", "<b>Backdrop" not in t and "White &lt;b&gt;Backdrop" in t)
    case("one Open in CapCut under the previews (a reel is made)", t.count("id='capcut'") == 1)
    rows = reel_rows(t)
    case("step 2 lists each reel as the calendar says it, each with a Put it on my calendar of its own (neither has a day yet: no rhythm)",
         rows == ["Reel 1" + MADE_NOT, SECOND + NOT_MADE] and put_buttons(t) == ["v1", "v2"], (rows, put_buttons(t)))
    case("...and nothing on the card says queue or feed", add_button(t) is None and "queue" not in text_of(box(t, "queue-reel")).lower() and "feed" not in text_of(box(t, "queue-reel")).lower())
    x = s.queue_piece("reel")
    case("the first reel kept the kit's existing piece: the same id, the same place in line", x["id"] == was["id"] and x.get("slot") == was.get("slot")
         and x["status"] == "green" and len(reel_pieces(s)) == 1, (x["id"], was["id"]))
    before = (s.studio / "posting.json").read_bytes()
    code, j = add(s, reel="v2")
    case("a reel that isn't made can't be added (her locked line), nothing written", code == 409 and j["ok"] is False
         and (s.studio / "posting.json").read_bytes() == before, (code, j))
    set_made(s, "v2", P2)
    code, out = s.cmd("posting_queue.py", "add", "--kit", KIT)
    case("the kit added again from the chat: a reel nobody asked to queue gets no piece (hers: only when it goes in)",
         code == 0 and sorted(reel_pieces(s)) == [was["id"]], sorted(reel_pieces(s)))
    code, t = look(s)
    case("the second reel made: 'In CapCut: <its own project>' under its own name, and 'made, not on your calendar yet'",
         previews(t)[1][4] == "In CapCut: " + P2 and previews(t)[0][4] == "In CapCut: " + P1
         and reel_rows(t)[1] == SECOND + MADE_NOT, (previews(t), reel_rows(t)))
    code, j = add(s, reel="v2")
    pcs = reel_pieces(s)
    v2 = pcs.get(was["id"] + "-v2") or {}
    case("the second reel got a piece of its own, named after the kit's reel piece: '<it>-v2'", code == 200 and sorted(pcs) == [was["id"], was["id"] + "-v2"]
         and v2.get("status") == "green", sorted(pcs))
    case("the pieces carry which reel and its name", (v2.get("version"), v2.get("reel_name")) == ("v2", SECOND)
         and (pcs[was["id"]].get("version"), pcs[was["id"]].get("reel_name")) == ("v1", "Reel 1"), (v2.get("version"), v2.get("reel_name")))
    case("it is this kit's own: the same shoot, the folder it was made from, a reel", v2.get("shoot_id") == was["shoot_id"] and v2.get("kit") == was.get("kit")
         and v2.get("kind") == "reel" and v2.get("shoot_name") == was["shoot_name"])
    case("the first reel's piece was not renamed and kept its day", pcs[was["id"]].get("date") == "" or pcs[was["id"]].get("date") == was.get("date"))
    case("its tile is its own picture (the reel's own first photo), under its own name", isinstance(v2.get("thumb"), str) and v2["thumb"] != pcs[was["id"]].get("thumb")
         and (s.studio / v2["thumb"]).is_file(), v2.get("thumb"))
    code, t = look(s)
    case("both in, and still with no day (no rhythm yet): neither is on the calendar, and each can be put on it",
         reel_rows(t) == ["Reel 1" + MADE_NOT, SECOND + MADE_NOT] and put_buttons(t) == ["v1", "v2"], reel_rows(t))
    code, j = add(s, reel="v2")
    case("added twice: still two reel pieces", code == 200 and len(reel_pieces(s)) == 2)
    # a rhythm: each gets a date, and the list says the day
    s.http("POST", "/words-rhythm", {"text": "3 a week"})
    code, t = look(s)
    case("with a rhythm the list says each reel's day: 'on your calendar Wed, Nov 11' and 'Fri, Nov 13', and no button is left",
         reel_rows(t) == ["Reel 1: Ready · on your calendar Wed, Nov 11", SECOND + ": Ready · on your calendar Fri, Nov 13"] and not put_buttons(t), reel_rows(t))
    code, j = s.http("POST", "/ideas", {"action": "put", "kit": KIT, "reel": "v2", "day": "2026-11-20"})[:2]
    code2, t = look(s)
    case("a reel that is on the calendar can't be put on it a second time: its day is as it was", reel_rows(t)[1] == SECOND + ": Ready · on your calendar Fri, Nov 13", (code, j, reel_rows(t)))
    p = s.posting()
    for y in p["pieces"]:
        if y["id"] == was["id"]:
            y["status"] = "posted"
            y["posted_at"] = "2026-11-10T09:00:00"
            y.pop("slot", None)
    s.write_posting(p)
    code, t = look(s)
    case("a reel that went out: 'Posted', on its day", reel_rows(t)[0].startswith("Reel 1: Posted · on your calendar "), reel_rows(t))
    # a third reel: seven photos and more, and no photos
    new_reel(s, THIRD)
    code, t = look(s)
    case("a new reel with nothing in it: 'No photos picked yet.' and 'Not made yet'", previews(t)[2][1] == THIRD and previews(t)[2][5] is True
         and previews(t)[2][4] == "Not made yet", previews(t)[2:])
    set_picks(s, "v3", [1, 2, 3, 4, 5, 6, 1, 2, 3][:6] + [])
    code, t = look(s)
    case("its photos show once they are in", previews(t)[2][2] == 6 and previews(t)[2][5] is False, previews(t)[2])
    set_made(s, "v3", P3)
    code, t = look(s)
    case("the third reel made: it is the only one with a button (the others are on the calendar or posted)", put_buttons(t) == ["v3"] and reel_rows(t)[2] == THIRD + MADE_NOT, reel_rows(t))
    code, j = s.http("POST", "/ideas", {"action": "put", "kit": KIT, "reel": "v3", "day": "2026-11-20"})[:2]
    code2, t = look(s)
    case("put on Fri, Nov 20: that reel, by its name, and no other", code == 200 and j.get("ok") and reel_rows(t)[2] == THIRD + ": Ready · on your calendar Fri, Nov 20"
         and reel_rows(t)[1] == SECOND + ": Ready · on your calendar Fri, Nov 13" and not put_buttons(t), (code, j, reel_rows(t)))
    # the open reel when none is named (hers)
    code, j = add(s)
    case("a press that names no reel adds the one being worked on (hers)", code == 200 and (was["id"] + "-v3") in reel_pieces(s)
         and reel_pieces(s)[was["id"] + "-v3"]["reel_name"] == THIRD, sorted(reel_pieces(s)))
    case("...and it keeps the day it was put on (one set of dates)", reel_pieces(s)[was["id"] + "-v3"].get("date") == "2026-11-20", reel_pieces(s)[was["id"] + "-v3"])
    # a reel renamed is shown by its new name
    code, out = s.cmd("reel_page.py", "reels", KIT, "--rename", THIRD, "--to", "Golden hour")
    code2, out2 = s.cmd("posting_queue.py", "add", "--kit", KIT)
    case("a reel renamed: the queue's piece follows the new name the next time the kit is added",
         code == 0 and code2 == 0 and reel_pieces(s)[was["id"] + "-v3"]["reel_name"] == "Golden hour" and "reel (Golden hour): green" in out2, (out[-200:], out2[-300:]))
    case("...and no piece was made for a reel nobody asked to queue; none was renamed", sorted(reel_pieces(s)) == [was["id"], was["id"] + "-v2", was["id"] + "-v3"])
    s.stop()


SAVED_VIDEO = "Saved as a video, in this shoot's Reels folder:"       # ours: her v27 card has no line for a saved video


def check_video(s):
    """A B-roll video saved from the reel page counts as made (the stage-1 contract; the review of Nov 17 found a shoot
    with ONE reel went by CapCut projects alone, so Add this reel to my posting queue showed and then failed)."""
    s.start()
    video = SHORT + " B-roll.mp4"
    set_video(s, "v1", video)
    code, t = look(s)
    r = box(t, "queue-reel")
    st = re.search(r"<div class='status'>(.*?)</div>", t.split("data-piece='carousel'", 1)[0], re.S)
    status = re.sub(r"\s+", " ", text_of(st.group(1))).replace("\x1f", "").strip() if st else ""
    case("one reel, a saved video, no CapCut project: the Reel card says our 'Saved as a video, in this shoot's Reels folder: <file>'",
         code == 200 and status == SAVED_VIDEO + " " + video, status)
    case("...never 'In CapCut' or 'Not made yet', and no Open in CapCut (there is no project to open)",
         "In CapCut" not in text_of(t.split("data-piece='carousel'", 1)[0]) and "Not made yet" not in status and "id='capcut'" not in t)
    case("...and her 'Create another reel' (the reel is made), with the queue step live: 'It's ready! ...', nothing asked first",
         "Create another reel" in text_of(t) and READY in text_of(r) and "data-nocap" not in (add_button(t) or "") and add_button(t) is not None and "disabled" not in add_button(t), text_of(r)[:300])
    code, j = add(s)
    x = s.queue_piece("reel") or {}
    case("Add to my queue on that one reel: added, ready to post (hers refused it with the locked line)",
         code == 200 and j.get("ok") and j["queue"]["status"] == "green" and x.get("status") == "green", (code, j))
    case("a shoot with one reel keeps the queue's same fields as ever", "version" not in x and "reel_name" not in x, sorted(x))
    code, t = look(s)
    s.http("POST", "/ideas", {"action": "put", "kit": KIT, "reel": "v1", "day": "2026-11-12"})
    code, t = look(s)
    case("put on Thu, Nov 12: the page says so, Ready, and the queue's piece has that day", reel_rows(t) and reel_rows(t)[0].endswith(": Ready · on your calendar Thu, Nov 12")
         and (s.queue_piece("reel") or {}).get("date") == "2026-11-12", (reel_rows(t), s.queue_piece("reel")))
    # a second reel, saved as a video too: each reel's own preview says so, and it can be added by its id
    new_reel(s, SECOND)
    set_picks(s, "v2", [6, 5])
    stem = video_stem(s)
    case("the name the reel page itself gives that reel's saved video is one a PC can make: none of  \\ / : * ? \" < > |  in it, the rest kept",
         not re.search(r'[\\/:*?"<>|]', stem) and stem.endswith(" B-roll - White b Backdrop") and "'boys' 🌊" in stem and "Zoë" in stem, stem)
    video2 = SHORT + " B-roll - " + SECOND_FILE + ".mp4"
    set_video(s, "v2", video2)
    code, t = look(s)
    pv = previews(t)
    case("two reels, both saved as videos: each preview says 'Saved as a video, ...: <its file>', no Open in CapCut under them",
         [(v, n, st) for v, n, _c, _m, st, _e in pv] == [("v1", "Reel 1", SAVED_VIDEO + " " + video), ("v2", SECOND, SAVED_VIDEO + " " + video2)]
         and "id='capcut'" not in t, pv)
    code, j = add(s, reel="v2")
    case("the second reel, saved as a video, goes in the queue by its id", code == 200 and j.get("ok") and len(reel_pieces(s)) == 2, (code, j))
    set_made(s, "v2", P2)
    code, t = look(s)
    pv = previews(t)
    case("a reel made in CapCut after its video: 'In CapCut: <project>' again, and one Open in CapCut under the previews",
         pv[1][4] == "In CapCut: " + P2 and t.count("id='capcut'") == 1, (pv, t.count("id='capcut'")))


def check_twin(s):
    """Two shoots whose names shorten alike, each with two reels: every piece is its own kit's."""
    two_reels(s)
    twin = ppc.make_twin(s)
    s.start()
    c1, _ = add(s, reel="v2")
    c2 = s.http("POST", "/words-queue", {"kit": ppc.TWIN, "piece": "reel", "reel": "v2"})[0]
    p = s.posting()["pieces"]
    mine = [x for x in p if re.split(r"[\\/]", x["kit"])[-1] == KIT and re.search(r"-reel(-v\d+)?$", x["id"])]
    theirs = [x for x in p if re.split(r"[\\/]", x["kit"])[-1] == ppc.TWIN and re.search(r"-reel(-v\d+)?$", x["id"])]
    ids = [x["id"] for x in p]
    case("two shoots whose names shorten alike, each with a second reel: four reel pieces, no id twice",
         c1 == 200 and c2 == 200 and len(mine) == 2 and len(theirs) == 2 and len(set(ids)) == len(ids), ids)
    case("...each second reel's piece is named after its own kit's reel piece", sorted(x["id"] for x in mine)[1] == sorted(x["id"] for x in mine)[0] + "-v2"
         and sorted(x["id"] for x in theirs)[1] == sorted(x["id"] for x in theirs)[0] + "-v2"
         and {x["status"] for x in mine if x["id"].endswith("-v2")} == {"green"} and {x["status"] for x in theirs if x["id"].endswith("-v2")} == {"green"})
    case("the twin folder is still there", twin.is_dir())
    s.stop()


# ---------- 4. the queue's names, and the cover picker's photos ----------

def check_names(s):
    two_reels(s)
    s.start()
    s.http("POST", "/words-rhythm", {"text": "3 a week"})
    add(s, reel="v1")
    add(s, reel="v2")
    st = ppc.page_state(s)
    g = {x["id"]: x for x in st["greens"]}
    base = next(i for i in g if i.endswith("-reel"))
    case("the queue's state holds each reel's name, as text", g[base]["reel_name"] == "Reel 1" and g[base + "-v2"]["reel_name"] == SECOND
         and g[base + "-v2"]["role"] == "reel" and g[base + "-v2"]["kind"] == "reel", [(i, x.get("reel_name")) for i, x in g.items()])
    cal = s.http("GET", "/calendar-state")[1]
    q = {x["id"]: x for x in cal["posts"]}
    case("Your calendar and Your grid are told which reel each post is", (q.get("q:" + base) or {}).get("reel") == "v1" and (q.get("q:" + base + "-v2") or {}).get("reel") == "v2"
         and SECOND in (q.get("q:" + base + "-v2") or {}).get("title", ""), [(i, x.get("reel"), x.get("title")) for i, x in q.items()])
    st = [st, cal]
    case("no path in what the page is handed", str(s.kit) not in json.dumps(st) and str(s.work) not in json.dumps(st))

    # the cover picker: that reel's own photos, in the order it plays, whichever reel is open on the reel page
    c1, p1, _ = ppc.panel(s, base)
    c2, p2, _ = ppc.panel(s, base + "-v2")
    in1 = [c["rel"] for c in p1["choices"] if c.get("in_reel")]
    in2 = [c["rel"] for c in p2["choices"] if c.get("in_reel")]
    case("the first reel's picker: its own photos first, in play order (1,2,3,4)", c1 == 200
         and in1 == ["Photos/beach-%03d.jpg" % n for n in (1, 2, 3, 4)] and [c["rel"] for c in p1["choices"]][:4] == in1, in1)
    case("the second reel's picker: ITS photos, in ITS order (6,5), then the rest of the shoot", c2 == 200
         and in2 == ["Photos/beach-006.jpg", "Photos/beach-005.jpg"]
         and [c["rel"] for c in p2["choices"]] == in2 + ["Photos/beach-%03d.jpg" % n for n in (1, 2, 3, 4)], [c["rel"] for c in p2["choices"]])
    code, out = s.cmd("reel_page.py", "reels", KIT, "--open", "Reel 1")
    c2b, p2b, _ = ppc.panel(s, base + "-v2")
    c1b, p1b, _ = ppc.panel(s, base)
    case("...the same whichever reel is open on the reel page", code == 0 and [c["rel"] for c in p2b["choices"]] == [c["rel"] for c in p2["choices"]]
         and [c["rel"] for c in p1b["choices"]] == [c["rel"] for c in p1["choices"]], out[-200:])
    case("the cover in use is the reel's own first photo until they pick", p1["cover"] == "Photos/beach-001.jpg" and p2["cover"] == "Photos/beach-006.jpg", (p1["cover"], p2["cover"]))
    code, j, _ = ppc.cover(s, base + "-v2", "Photos/beach-003.jpg")
    x = ppc.piece(s, base + "-v2")
    case("any other photo from the shoot can be the cover: saved on that reel's piece only", code == 200 and x["cover"] == "Photos/beach-003.jpg"
         and "cover" not in ppc.piece(s, base) and ppc.panel(s, base + "-v2")[1]["cover"] == "Photos/beach-003.jpg", (code, x.get("cover")))
    code, _, _ = ppc.cover(s, base + "-v2", "Photos/../../kit.json")
    case("a cover that isn't a photo of the kit is refused", code == 400 and ppc.piece(s, base + "-v2")["cover"] == "Photos/beach-003.jpg", code)
    cc, pc, _ = ppc.panel(s, base.replace("-reel", "-carousel"))
    case("a carousel's panel is as it was (not an upcoming post here: no panel)", cc in (200, 404))
    s.stop()


# ---------- 5. the chat ----------

def check_chat(s):
    two_reels(s, second_made=False)
    code, out = s.cmd("posting_queue.py", "add", "--kit", KIT)
    base = next(i for i in reel_pieces(s))
    case("add --kit with several reels: the kit's reel piece is the first reel's, named, and no piece is made for the others",
         code == 0 and sorted(reel_pieces(s)) == [base] and reel_pieces(s)[base]["reel_name"] == "Reel 1" and reel_pieces(s)[base]["status"] == "yellow"
         and "reel (Reel 1): yellow" in out, out[-300:])
    before = (s.studio / "posting.json").read_bytes()
    code, out = s.cmd("posting_queue.py", "ready", "boys reel", "--reel", "white")
    case("ready --reel for a reel that isn't made: stops in plain words, nothing changed", code != 0 and "isn't made in CapCut yet" in out
         and "Nothing changed" in out and (s.studio / "posting.json").read_bytes() == before, out[-300:])
    code, out = s.cmd("posting_queue.py", "ready", "boys reel", "--reel", "sunset")
    case("ready --reel with a name that fits no reel: stops and lists the shoot's reels, nothing changed", code != 0 and "Reel 1" in out and "White <b>Backdrop" in out
         and (s.studio / "posting.json").read_bytes() == before, out[-300:])
    code, out = s.cmd("posting_queue.py", "ready", "no such shoot reel", "--reel", "white")
    case("ready --reel for a shoot that isn't in the queue: stops, nothing changed", code != 0 and "Nothing changed" in out
         and (s.studio / "posting.json").read_bytes() == before, out[-300:])
    set_made(s, "v2", P2)
    code, out = s.cmd("posting_queue.py", "ready", "boys reel", "--reel", "white")
    v2 = reel_pieces(s).get(base + "-v2") or {}
    case("ready --reel \"white\": that reel's own piece is made and marked ready; the first reel's is as it was",
         code == 0 and v2.get("status") == "green" and v2.get("reel_name") == SECOND and reel_pieces(s)[base]["status"] == "yellow"
         and "reel (%s): ready to post" % SECOND in out, out[-300:])
    code, out = s.cmd("posting_queue.py", "list")
    case("the list names each reel: '<shoot> reel (<reel name>)'", code == 0 and "reel (%s)" % SECOND in out and "reel (Reel 1)" in out, out[-400:])
    code, out = s.cmd("posting_queue.py", "posted", "boys reel")
    case("'the <shoot> reel' alone, with two reels in the queue, could mean more than one: it asks which, nothing changed",
         code != 0 and "could mean more than one" in out and "(Reel 1)" in out and "(%s)" % SECOND in out and reel_pieces(s)[base + "-v2"]["status"] == "green", out[-300:])
    code, out = s.cmd("posting_queue.py", "posted", "boys reel white backdrop")
    case("a reel is found by its name: posted \"<shoot> reel white backdrop\"", code == 0 and reel_pieces(s)[base + "-v2"]["status"] == "posted"
         and reel_pieces(s)[base]["status"] == "yellow", out[-300:])
    code, out = s.cmd("posting_queue.py", "ready", "boys reel", "--reel", "Reel 1")
    case("ready --reel \"Reel 1\": the kit's own reel piece, never a second one", code == 0 and reel_pieces(s)[base]["status"] == "green"
         and sorted(reel_pieces(s)) == [base, base + "-v2"], out[-300:])
    was = json.dumps(reel_pieces(s), sort_keys=True)
    code, out = s.cmd("posting_queue.py", "made", SHORT + " reel", "--where", "A newer project")
    case("the reel maker's 'made' for a shoot with several reels never puts a ready reel back to in progress",
         code == 0 and "more than one reel" in out and reel_pieces(s)[base]["status"] == "green" and reel_pieces(s)[base + "-v2"]["status"] == "posted"
         and json.dumps(reel_pieces(s), sort_keys=True) == was, out[-300:])
    code, out = s.cmd("posting_queue.py", "ready", "boys carousel")
    case("ready without --reel is as it always was", code == 0 and "carousel: ready to post" in out, out[-200:])


# ---------- 6. reminders: each reel's piece its own (a pretend calendar only) ----------

def check_reminders(s):
    two_reels(s)
    rpc.cfg(s)
    s.start()
    s.http("POST", "/words-rhythm", {"text": "3 a week"})
    add(s, reel="v1")
    add(s, reel="v2")
    base = next(i for i in reel_pieces(s) if i.endswith("-reel"))
    v2 = base + "-v2"
    rpc.settle(s)
    rpc.press(s, {"action": "remind-calendar", "calendar": "Home"})
    rpc.press(s, {"action": "remind", "id": v2, "time": "09:00"})
    ok = rpc.until(lambda: len(rpc.events(s, v2)) == 1) and rpc.settle(s)
    ev = (rpc.events(s, v2) or [{}])[0]
    case("a reminder on the second reel's post: one event, on that reel's own day, for that piece only",
         ok and ev.get("date") == reel_pieces(s)[v2]["date"] and ev.get("time") == "09:00" and not rpc.events(s, base), ev)
    # v36 (Nicole, Dec 1: no captions): a reminder's notes never name a caption, written or not
    case("v36: the reminder's notes say nothing of a caption (never 'No caption yet.')",
         ok and NO_CAPTION_NOTE not in ev.get("notes", "") and "caption" not in ev.get("notes", "").lower(), ev.get("notes"))
    rpc.press(s, {"action": "remind", "id": base, "time": "18:00"})
    ok = rpc.until(lambda: len(rpc.events(s, base)) == 1) and rpc.settle(s)
    case("...and the first reel's has its own event at its own time", ok and rpc.events(s, base)[0]["time"] == "18:00"
         and rpc.events(s, base)[0]["date"] != ev.get("date") and len(rpc.book(s)) == 2, rpc.book(s))
    # since Nov 23 each reel has its own caption: the second reel's is written for the second reel, by name
    f = s.work / "second-reel-draft.json"
    f.write_text(json.dumps({"caption": "A caption written later.", "hooks": HOOKS}, ensure_ascii=False), encoding="utf-8")
    code, out = s.cmd("words.py", "draft", KIT, "reel", "--reel", SECOND, "--file", str(f))
    rpc.press(s, {"action": "remind-sync"})
    ok = code == 0 and not rpc.until(lambda: "A caption written later." in (rpc.events(s, v2) or [{}])[0].get("notes", ""), 6) and rpc.settle(s)
    case("v36: a caption written later in the older words record never reaches a reminder's notes, of either reel",
         ok and all("A caption written later." not in e.get("notes", "") for e in rpc.book(s).values()), (out[-200:], [e.get("notes") for e in rpc.book(s).values()]))
    rpc.press(s, {"action": "unready", "id": v2})
    ok = rpc.until(lambda: not rpc.events(s, v2)) and rpc.settle(s)
    case("that reel taken out of line: its event goes, the other reel's stays", ok and len(rpc.events(s, base)) == 1, rpc.book(s))
    s.stop()


# ---------- 7. who may press, and what a press may say ----------

def check_guard(s):
    two_reels(s)
    s.start()
    nothing = not s.posting()
    bad = [add(s, reel=r)[0] for r in ("v0", "v", "2", "../v2", "v2 ", 2, ["v2"], {"id": "v2"}, "")]
    case("a reel id that isn't one is refused (400 each), nothing written", bad == [400] * 9 and nothing and not s.posting(), bad)
    code, j = add(s, reel="v9")
    case("a reel that isn't in the shoot: refused in her words, nothing written", code == 409 and j["words"] == "That reel isn't there anymore." and not s.posting(), (code, j))
    code, j = add(s, "carousel", reel="v2")
    case("a reel named for a carousel is refused", code == 400 and not s.posting(), (code, j))
    code, j = add(s, reel="v2", extra=1)
    case("a field too many is refused", code == 400 and not s.posting(), (code, j))
    codes = [s.http("POST", "/words-queue", {"kit": KIT, "piece": "reel", "reel": "v2"}, headers=h)[0]
             for h in ({"Origin": "http://evil.example"}, {"Sec-Fetch-Site": "cross-site"}, {"Host": "evil.example:80"})]
    case("another page's press, a cross-site press and another host are refused (403 each), nothing written", codes == [403] * 3 and not s.posting(), codes)
    code, _, _ = s.http("GET", "/words-queue?kit=%s&piece=reel&reel=v2" % KQ)
    case("a GET can't add", code in (404, 405, 501) and not s.posting(), code)
    code, j = add(s, reel="v2")
    case("(the same press from the page itself adds it)", code == 200 and len(reel_pieces(s)) == 2)
    # a one-reel shoot: a reel id is ignored, the kit's own piece (hers)
    s.stop()


# ---------- 8. the kit page in a hidden Chrome ----------

POPUPS = "window.__pop = []; ['alert','confirm','prompt'].forEach(function(k){ window[k] = function(){ window.__pop.push(k); return true; }; });"
PD = "(function(){ var b = document.querySelector('.pdwrap'); return !!b && !b.hidden && !!document.getElementById('pdGo'); })()"
ROWS = "Array.from(document.querySelectorAll('.qreels li')).map(function(n){ return n.textContent; })"


def put_on(c, selector, day=None):
    """Press a Put it on my calendar, pick a day in her pop-up (the one it starts on when None), and put it on."""
    c.click(selector)
    c.wait_for(PD, 10)
    if day:
        c.click(".pdbox .mc.free[data-k='%s']" % day)
    c.click("#pdGo")
    c.wait_for("!%s" % PD, 10)


def on_calendar(s):
    f = s.studio / "calendar.json"
    return sorted((x.get("reel") or x.get("piece"), x["date"]) for x in json.loads(f.read_text(encoding="utf-8"))["posts"]) if f.exists() else []


def check_page(c, s):
    s.reel_made()
    s.slides_made(3)
    s.start()
    c.init_script(POPUPS)
    url = s.url(PAGE)
    here = "location.pathname.indexOf('/content/') === 0"
    c.open(url)
    c.wait_for("document.body.classList.contains('live') && !!document.querySelector('[data-box=queue-reel] [data-put]')", 10)
    case("in a browser: made, no caption: 'It's ready! ...' and a live Put it on my calendar; no pop-up is showing",
         c.text("[data-box=queue-reel] .ws") == READY and c.js(PD) is False)
    put_on(c, "[data-box=queue-reel] [data-put]", "2026-11-18")
    c.wait_for("document.querySelector('[data-box=queue-reel]').textContent.indexOf('on your calendar Wed, Nov 18') >= 0", 10)
    case("a press with no caption asks which day and nothing about words; then it is on the calendar, and the page is still the kit's",
         on_calendar(s) == [("v1", "2026-11-18")] and c.js("window.__pop") == [] and c.js(here) is True, on_calendar(s))

    # ---- several reels
    new_reel(s, SECOND)
    set_picks(s, "v2", [6, 5])
    set_made(s, "v2", P2)
    new_reel(s, THIRD)
    set_picks(s, "v3", [3])
    set_made(s, "v3", P3)
    c.open(url)
    c.wait_for("document.body.classList.contains('live') && document.querySelectorAll('.onereel').length === 3", 10)
    names = c.js("Array.from(document.querySelectorAll('.onereel .rn')).map(function(n){ return n.textContent; })")
    case("in a browser: a preview of each reel by name, the names only ever letters", names == ["Reel 1", SECOND, THIRD]
         and c.js("document.querySelectorAll('.onereel b').length") == 3 and c.count(".onereel .rn *") == 0 and c.js("window.pwned === undefined") is True, names)
    lines = c.js(ROWS)
    case("step 2 lists each reel: the first is on its day, the others are 'made, not on your calendar yet' with a button each",
         lines == ["Reel 1: Ready · on your calendar Wed, Nov 18", SECOND + MADE_NOT, THIRD + MADE_NOT], lines)
    case("the card is whole: its previews and its steps inside one link, no link inside a link",
         c.js("document.querySelectorAll('#pieces > *').length === 3 && document.querySelectorAll('a a').length === 0"
              " && document.querySelector('a.piece[data-piece=reel]').contains(document.querySelector('.qreels'))") is True)
    c.click("[data-put=reel][data-reel=v3]")
    c.wait_for(PD, 10)
    case("the third reel's own button: her pop-up, over the page; the first reel's day is taken", c.count(".pdbox .mc.free[data-k='2026-11-18']") == 0 and c.count(".pdbox .mc.taken") == 1
         and c.js("getComputedStyle(document.querySelector('.pdwrap')).position") == "fixed" and c.js(here) is True, c.text(".pdbox"))
    c.key("Escape")
    time.sleep(0.3)
    case("Escape closes it with nothing done", c.js(PD) is False and on_calendar(s) == [("v1", "2026-11-18")])
    put_on(c, "[data-put=reel][data-reel=v3]", "2026-11-20")
    c.wait_for("%s[2].indexOf('on your calendar') > 0 && !document.querySelector('[data-put=reel][data-reel=v3]')" % ROWS, 10)
    lines = c.js(ROWS)
    case("the reel whose button was pressed is the one that went on, by name; the one before it has not",
         on_calendar(s) == [("v1", "2026-11-18"), ("v3", "2026-11-20")] and lines[2] == THIRD + ": Ready · on your calendar Fri, Nov 20" and lines[1] == SECOND + MADE_NOT, (on_calendar(s), lines))
    case("the page was drawn again in place: still on the kit page", c.js(here) is True and c.js(PD) is False)
    put_on(c, "[data-put=reel][data-reel=v2]")
    c.wait_for("document.querySelectorAll('.qreels .putit').length === 0", 10)
    case("the last one too, on the day it offered: every reel has its own day, no button is left", len(on_calendar(s)) == 3 and len({d for _, d in on_calendar(s)}) == 3, on_calendar(s))
    case("no error on the page, nothing asked of a browser pop-up", not c.page_errors() and c.js("window.__pop") == [], c.page_errors())

    # ---- a phone's width: the pop-up fits
    (s.studio / "calendar.json").unlink()
    c.phone(375, 800)
    c.open(url)
    c.wait_for("document.body.classList.contains('live') && !!document.querySelector('[data-put=reel][data-reel=v2]')", 10)
    c.js("document.querySelector('[data-put=reel][data-reel=v2]').click()")
    c.wait_for(PD, 10)
    r, g = c.rect(".pdbox"), c.rect("#pdGo")
    case("at a phone's width the pop-up and its button are inside the screen", r["x"] >= 0 and r["x"] + r["w"] <= 375.5 and g["x"] >= r["x"] and g["x"] + g["w"] <= r["x"] + r["w"] + 0.5, (r, g))
    case("...and the page is no wider than the phone", c.js("document.documentElement.scrollWidth") <= 375, c.js("document.documentElement.scrollWidth"))
    c.desktop()
    s.stop()


# ---------- 9. Your grid in a hidden Chrome ----------

SEEN = ppc.PICKS.replace(").map(", ").filter(function(e){ return e.offsetParent !== null; }).map(")       # only what is showing


def check_posting(c, s):
    two_reels(s)
    s.slides_made(3)
    s.start()
    s.http("POST", "/words-rhythm", {"text": "3 a week"})
    add(s, reel="v1")
    add(s, reel="v2")
    add(s, "carousel")
    base = next(i for i in reel_pieces(s) if i.endswith("-reel"))
    v2 = base + "-v2"
    cid = base[:-5] + "-carousel"
    ppc.open_grid(c, s, 3)
    case("Your grid shows each reel and the carousel as a post of its own", sorted(c.js(ppc.ORDER)) == sorted("q:" + i for i in (base, v2, cid)), c.js(ppc.ORDER))
    ppc.open_cover(c, v2)
    case("the Selected post names the reel, as text", SECOND in c.text("#selp .selb") and c.count("#selp .selb b *") == 0 and c.js("window.pwned === undefined") is True, c.text("#selp .selb"))
    strip = c.js(SEEN)
    case("'From your reel, in the order it plays' first: this reel's own photos, the one in use marked; the rest of the shoot closed",
         strip == ["P:" + FROM_REEL, "Photos/beach-006.jpg ON", "Photos/beach-005.jpg", "BUTTON:" + USE_OTHER], strip)
    c.click("#xCover .ghost")
    opened = ppc.chrome_wait(c, "%s.length === 9" % SEEN, 5)
    strip = c.js(SEEN)
    case("a press opens it: 'Any other photo from the shoot', the rest of the shoot; the button says 'Hide the other photos'",
         opened and strip[3:] == ["BUTTON:" + HIDE_OTHER, "P:" + ANY_OTHER] + ["Photos/beach-%03d.jpg" % n for n in (1, 2, 3, 4)], strip)
    c.click("#xCover .cv[data-k='Photos/beach-003.jpg']")
    ok = ppc.chrome_wait(c, "!!document.querySelector(\"#xCover .cv.on[data-k='Photos/beach-003.jpg']\")")
    case("one of those picked: saved as that reel's cover only, and the other photos are still open after the page drew again",
         ok and ppc.piece(s, v2).get("cover") == "Photos/beach-003.jpg" and len(c.js(SEEN)) == 9 and c.count("#xCover .cv.on") == 1
         and "cover" not in ppc.piece(s, base), ppc.piece(s, v2).get("cover"))
    ppc.open_cover(c, base)
    strip = c.js(SEEN)
    case("the first reel's picker shows ITS photos in ITS order, and its other photos closed",
         [x.replace(" ON", "") for x in strip[:5]] == ["P:" + FROM_REEL] + ["Photos/beach-%03d.jpg" % n for n in (1, 2, 3, 4)] and strip[5:] == ["BUTTON:" + USE_OTHER], strip)
    c.open(s.url(ppc.GRID))
    c.wait_for("document.querySelectorAll('#g3 .gt.up').length === 3", 10)
    ppc.open_cover(c, v2)
    case("opened again: the cover is one of the other photos, so they are open already (hers)",
         ppc.chrome_wait(c, "!!document.querySelector(\"#xCover .cv.on[data-k='Photos/beach-003.jpg']\")", 5) and len(c.js(SEEN)) == 9 and ("BUTTON:" + HIDE_OTHER) in c.js(SEEN), c.js(SEEN))
    ppc.open_cover(c, cid)
    strip = [x.replace(" ON", "") for x in c.js(ppc.PICKS)]
    case("a carousel's picker: its slides, no headings, no 'Use a different photo'", len(strip) == 3 and all(x.startswith("Carousel/Slide %02d" % n) for n, x in enumerate(strip, 1)), strip)
    case("no error on the page", not c.page_errors(), c.page_errors())
    c.phone(375, 800)
    case("at a phone's width the page is no wider than the phone with a picker open", ppc.chrome_wait(c, "document.documentElement.scrollWidth <= 375", 5), c.js("document.documentElement.scrollWidth"))
    c.desktop()
    s.stop()


def summary():
    res = chrome_drive._results
    bad = [n for n, ok in res if not ok]
    print("\n%d of %d passed." % (len(res) - len(bad), len(res)) + (" FAILED: %d" % len(bad) if bad else ""), flush=True)
    return 1 if bad else 0


def main():
    global ONLY
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--work", help="a folder for this run, kept afterwards (default: a throwaway folder, removed at the end)")
    ap.add_argument("--port", type=int, default=9940)
    ap.add_argument("--no-chrome", action="store_true", help="the routes only")
    ap.add_argument("--only", choices=("words", "optional", "reels", "video", "names", "cover", "chat", "reminders", "guard", "page", "posting"))
    a = ap.parse_args()
    ONLY = a.only
    if any(p in chrome_drive.NEVER_PORTS for p in range(a.port, a.port + 30)):
        print("STOP: that port is one a person's own page server uses")
        return 2
    keep = bool(a.work)
    work = Path(a.work).resolve() / time.strftime("run-%H%M%S") if a.work else Path(tempfile.mkdtemp(prefix="kit-reels-queue-check-")).resolve()
    work.mkdir(parents=True, exist_ok=True)
    os.environ["STUDIO_NO_WINDOWS_FOR_TESTS"] = "1"
    os.environ["REMINDERS_BACKEND"] = "none"          # this program itself never asks a calendar
    made = []

    def one(name, backend="none"):
        s = fresh(work, name, a.port + 2 * len(made), backend)
        made.append(s)
        return s
    try:
        if want("words"):
            group("her words", check_words, one("words"))
        if want("optional"):
            group("captions are optional", check_optional, one("optional"))
        if want("reels"):
            group("a shoot with more than one reel", check_reels, one("reels"))
            group("two shoots whose names shorten alike", check_twin, one("twin"))
        if want("video"):
            group("a B-roll video saved from the reel page counts as made (v27)", check_video, one("video"))
        if want("names") or want("cover"):
            group("the queue's names and the cover picker's photos", check_names, one("names"))
        if want("chat"):
            group("the chat", check_chat, one("chat"))
        if want("reminders"):
            group("reminders, on a pretend calendar", check_reminders, one("reminders", "pretend"))
        if want("guard"):
            group("who may press", check_guard, one("guard"))
        if (want("page") or want("posting")) and (a.no_chrome or not chrome_drive.find_chrome()):
            skip("the pages in a browser: " + ("not asked for" if a.no_chrome else "no Chrome on this computer"))
        elif want("page") or want("posting"):
            with chrome_drive.Chrome(work=str(work), size=(1280, 1500)) as c:
                if want("page"):
                    group("the kit page", check_page, c, one("page"))
                if want("posting"):
                    group("Your grid", check_posting, c, one("posting"))
    finally:
        for s in made:
            s.stop()
        chrome_drive.stop_all()
        if not keep:
            shutil.rmtree(str(work), ignore_errors=True)
        else:
            print("kept: %s" % work, flush=True)
    return summary()


if __name__ == "__main__":
    sys.exit(main())
