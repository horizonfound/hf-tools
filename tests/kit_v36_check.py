#!/usr/bin/env python3
"""The post kit page as Nicole's v36 (Dec 1) has it: two steps per piece and no words anywhere (section 4), the Reels
card's line in her order and "+ Add photos and videos" (section 6). Checked by request against the real page server.

    python3 tests/kit_v36_check.py [--port 9440] [--work <a folder to keep the run in>]

On the words page check's pretend Assistant (one pretend kit, tiny pictures, a scratch STUDIO_HOME):
  * the lede, in v39's words ("... then put it on your posting calendar. Nothing gets posted for you.");
  * the Reel and Carousel cards: 1 Make it, 2 Put it on my calendar (v39), nothing else numbered; the Stories card unchanged;
  * no words box, no "Your words", no "Write my words", no caption, no hook, no words page link anywhere on the page,
    with a caption and hooks sitting in an older record all the same;
  * step 2 never asks about a caption: a made reel with no caption has a live button, and once it is on the calendar
    the step says its stage and its day; POST /words-queue still adds it, and refuses one not made (409);
  * the Reels card's line: "just photos, behind the scenes, B-roll or talking to camera" (her order);
  * "+ Add photos and videos" at the top (section 6), before My posting calendar →;
  * her v36 words are hers word for word (against her practice copy of kit.py, when it is on this computer);
  * the saved copy kit.py page writes is the same page.

The page server is this test's own and is stopped at the end. Every line says PASS, FAIL or SKIP; exit 1 only when
something FAILED. Python 3.9, standard library only, a Mac or a PC.
"""
import argparse
import html
import json
import os
import re
import shutil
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
import words_page_check as wpc  # noqa: E402
import kit_steps_check as ksc  # noqa: E402   (its tag-by-tag page reader, Kit, and her_v36_kit)

KIT, HOOKS = wpc.KIT, wpc.HOOKS
KQ = quote(KIT, safe="")
PAGE = "/content/%s/Post%%20kit.html" % KQ
# v39 (one set of dates): step 2 is Put it on my calendar
LEDE = ("Everything you need to post this shoot, in one place. Make your reel, carousel or stories, then put it "
        "on your posting calendar. Nothing gets posted for you.")
REEL_SUB = ("Create as many reels as you like from this shoot: just photos, behind the scenes, B-roll or talking to camera. "
            "Each one is cut on the beat of your song and opens in CapCut, ready for your look.")
READY = "It's ready! Put it on your calendar to give it a day."
BAD_WORDS = ("caption", "hook", "your words", "write my words", "words.html", "words page", "not written yet", "hashtag")


def skip(line):
    print("SKIP  " + line, flush=True)


def summary():
    res = chrome_drive._results
    bad = [n for n, ok in res if not ok]
    print("\n%d of %d passed." % (len(res) - len(bad), len(res)) + (" FAILED: %d" % len(bad) if bad else ""), flush=True)
    return 1 if bad else 0


def steps_of(p, piece):
    c = p.card(piece)
    return [(n.find(class_="stepno")[0].text(), n.text()) for n in c.find(class_="stepk")] if c else None


def check_words(k):
    case("the lede is hers, word for word (v39's)", k.KIT_WORDS["lede"] == LEDE, k.KIT_WORDS.get("lede"))
    case("the Reels card's line names the kinds in her order: just photos, behind the scenes, B-roll or talking to camera", k.KIT_WORDS["reel_sub"] == REEL_SUB, k.KIT_WORDS.get("reel_sub"))
    case("\"+ Add photos and videos\" (section 6)", k.OUR_KIT_WORDS["add_photos"] == "+ Add photos and videos", k.OUR_KIT_WORDS.get("add_photos"))
    case("Put it on my calendar is step 2 (QUEUE_STEP)", k.QUEUE_STEP == 2 and k.KIT_WORDS["step_queue"] == "Put it on my calendar", k.KIT_WORDS["step_queue"])
    # (KIT_WORDS keeps the older words boxes' lines for the unused words_box code; what reaches the page is held below)
    f36 = ksc.her_v36_kit()
    if f36 is None:
        skip("her v36 practice copy of kit.py isn't on this computer: her lines are checked against our constants only")
    else:
        t = re.sub(r'"\s*\n\s*"', "", f36.read_text(encoding="utf-8")).replace("\\'", "'")   # her lines may be split over two quoted pieces
        case("her v36 lines are in her practice copy of kit.py word for word (read as text, never run)",
             all(x in t for x in (REEL_SUB, "+ Add photos and videos")))


def check_page(s, k):
    # an older record with a caption and hooks, and their own typed caption: none of it may show
    s.words("draft", "reel", {"caption": "MINI SESSIONS are coming to Laguna Beach on December 4th!!!", "hooks": HOOKS})
    s.save("carousel", own="Their own typed caption.")
    p = ksc.Kit(s)
    case("the page answers", p.code == 200 and k.PAGE_MARK in p.raw, p.code)
    case("her lede under the shoot's name", p.root.find("p", class_="lede")[0].text() == LEDE)
    top = p.root.find("p", class_="folders")[0]
    btns = [(b.text(), b.attrs.get("data-sub")) for b in top.find("button")]
    link = top.find("a")
    case("the top: Open the kit folder, Open the Photos folder, + Add photos and videos, then My posting calendar →",
         btns == [("Open the kit folder", ""), ("Open the Photos folder", "Photos"), ("+ Add photos and videos", None)]
         and len(link) == 1 and link[0].text() == "My posting calendar →" and link[0].attrs.get("href") == "/calendar", (btns, [x.text() for x in link]))
    for piece in ("reel", "carousel"):
        case("the %s card: 1 Make it, 2 Put it on my calendar, nothing else numbered (section 4)" % piece,
             steps_of(p, piece) == [("1", "1Make it"), ("2", "2Put it on my calendar")], steps_of(p, piece))
        case("...no words box on the %s card" % piece, p.box("words-" + piece) is None and p.words(piece) is None)
    st = p.card("stories")
    case("the Stories card as it was: no steps, no button", st is not None and not st.find(class_="stepk") and not st.find("button") and "Make my stories →" in st.text())
    low = html.unescape(p.raw).lower()
    hits = [b for b in BAD_WORDS if b in low]
    case("no caption, hook, words box, words page or words link anywhere on the page, with a caption and hooks in the older record", not hits
         and "MINI SESSIONS" not in p.raw and HOOKS[0] not in html.unescape(p.raw) and "Their own typed caption" not in html.unescape(p.raw), hits)
    case("...\"Create as many reels\" line in her order on the Reel card", REEL_SUB in html.unescape(p.card("reel").text()), p.card("reel").text()[:300])
    q = p.queue("reel")
    case("a reel not made: 'Make your reel first. ...', locked, a disabled button", q[0].startswith("Make your reel first.") and q[2] is True and q[5] is True, q)
    code, j, _ = s.http("POST", "/words-queue", {"kit": KIT, "piece": "reel"})
    case("...and the Assistant refuses to add it (409)", code == 409 and not s.posting(), (code, j))
    # made, and the caption taken out of the older record: the button is live and never asks
    s.reel_made()
    s.save("reel", caption="")
    p = ksc.Kit(s)
    b = p.box("queue-reel")
    btn = b.find("button")[0]
    case("a made reel with no caption anywhere: 'It's ready! ...', a live Put it on my calendar, no data-nocap, no asking box text",
         b.find("p", class_="ws")[0].text() == READY and btn.text() == "Put it on my calendar" and btn.attrs.get("data-put") == "reel" and "disabled" not in btn.attrs and "data-nocap" not in btn.attrs
         and "Its caption can come later" not in html.unescape(p.raw) and "<p id='nocapText'></p>" in p.raw, b.text())
    case("...and no askNoCaption in the page's script: a press adds at once", "askNoCaption" not in p.raw and "const then = function(reel){ add(piece, reel); };" in p.raw)
    code, j, _ = s.http("POST", "/words-queue", {"kit": KIT, "piece": "reel"})
    x = s.queue_piece("reel") or {}
    case("POST /words-queue on it: added, ready to post (green), with no caption asked for", code == 200 and (j or {}).get("ok") and x.get("status") == "green", (code, j, x))
    p = ksc.Kit(s)
    case("...in the queue with no day yet: the page still offers Put it on my calendar (v39)", p.queue("reel")[:2] == (READY, "Put it on my calendar"), p.queue("reel"))
    code, j, _ = s.http("POST", "/ideas", {"action": "put", "kit": KIT, "reel": "v1", "day": "2026-11-18"})
    p = ksc.Kit(s)
    case("put on the calendar for Nov 18: the step says 'Ready · on your calendar Wed, Nov 18', and offers no second day",
         code == 200 and (j or {}).get("ok") and "Ready · on your calendar Wed, Nov 18" in p.box("queue-reel").text() and not p.box("queue-reel").find("button"), (code, j and j.get("words"), p.box("queue-reel").text()))
    code, out = s.cmd("kit.py", "page", KIT)
    saved = (s.kit / ".kit" / "Post kit.html").read_text(encoding="utf-8")
    low2 = html.unescape(saved).lower()
    case("kit.py page: the saved copy is the same page (two steps, no words)", code == 0 and k.PAGE_MARK in saved and "data-box='words-" not in saved
         and not any(b in low2 for b in BAD_WORDS) and saved.count("class='stepno'") == 4, (code, [b for b in BAD_WORDS if b in low2]))
    case("the older record's words are still on the disk, untouched by the page", s.piece("reel").get("hooks") == HOOKS)
    case("no path in the page", str(s.work) not in p.raw and ".kit/" not in p.raw)
    # fix round, Dec 2 (section 3, hers in kit.py): the "copy this into the chat" line for fuller photo descriptions
    # (the Mac's "laughing or a kiss" line, the PC's line) is drawn hidden for good; the search-ready line stays
    case("section 3: the line to copy into the chat (#pwMore) is there only hidden for good (display:none!important); 'Getting your photos ready' stays",
         re.search(r"<div\b[^>]*\bid='pwMore'[^>]*display:none!important", p.raw) is not None and "id='pwGetting'" in p.raw,
         re.findall(r"<div\b[^>]*\bid='pwMore'[^>]*>", p.raw))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--work", help="a folder for this run, kept afterwards")
    ap.add_argument("--port", type=int, default=9440)
    a = ap.parse_args()
    if any(p in chrome_drive.NEVER_PORTS or p in (8790, 8791, 8792, 8799) for p in range(a.port, a.port + 20)):
        print("STOP: that port is one a person's own page server uses")
        return 2
    keep = bool(a.work)
    work = Path(a.work).resolve() / time.strftime("run-%H%M%S") if a.work else Path(tempfile.mkdtemp(prefix="kit-v36-check-")).resolve()
    work.mkdir(parents=True, exist_ok=True)
    os.environ["STUDIO_NO_WINDOWS_FOR_TESTS"] = "1"
    s = wpc.Setup(work, a.port)
    s.env["STUDIO_NO_WINDOWS_FOR_TESTS"] = "1"
    s.make()
    k = ksc.kit_module(s)
    try:
        case("the test's own scratch home, never the real one", str(k.HOME) == str(s.studio) if hasattr(k, "HOME") else True)
        group("her words", check_words, k)
        s.start()
        group("the page, by request", check_page, s, k)
    finally:
        s.stop()
        if not keep:
            shutil.rmtree(str(work), ignore_errors=True)
        else:
            print("kept: %s" % work, flush=True)
    return summary()


if __name__ == "__main__":
    sys.exit(main())
