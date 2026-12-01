#!/usr/bin/env python3
"""The talking reel PAGE after Nicole's v33 and v34 (Nov 30), in a hidden Chrome: the first cut is on the script
with no line to copy, the chat's cut is a small optional line, "you in a circle" beside "you in the corner", and a
clip's end on a reel whose pauses are closed by the sound.

    python3 tests/guard.py 3000 python3 tests/talking_v34_page_check.py [--no-chrome] [--port 9760] [--work <folder>]

Run it under the memory guard, ONE such test at a time (it drives a hidden Chrome).

In Python and by request (no browser):
  - the page has the small line's markup, hidden; every new line of words is in OUR_WORDS with its reason and none
    says "Claude" or "your assistant"; her cut line is still on the page word for word (for a script nobody cut);
  - the state says cut_by, tight and circle; the page's data carries the circle's own numbers (the engine's).
On the real page:
  - a script nobody cut (made before Nov 30): her big line to copy, as ever, and no small line;
  - a script cut by rule: NO big line, the small line instead (our two sentences, her line to copy, a small Copy
    that copies it); the cut words are crossed out in the script and Bring back brings one back, after which the
    small line goes (the cut is theirs now);
  - the chat's own cut: no line at all, as before;
  - a photo's menu has five spots, the circle right after "you in the corner", and the corner one is unchanged
    (the tall box, her numbers);
  - the circle: the talking video is clipped to a circle of the right size where capcut.ME_CIRCLE puts it, showing
    the square the state names; a press on the circle drags it (what is saved is where it was dropped, and the
    centered line still snaps); its round handle sizes it; a press beside the circle, inside the video's own box, does
    NOT drag it; going between the corner and the circle starts their own box afresh, and Put it back resets it;
  - a tight reel: the clip ends where the voice stops; dragging its end out by a little brings back the cut word
    beside it (the reach is measured from the word's own time, as before); dragging in still cuts whole words;
  - no page error, nothing asked of the internet.

What it never does: touch the real ~/.studio (listed before and after), start the real transcriber, write into
CapCut, ask the real face finder (FACES_PRETEND). The page server (port 9760 up) and the hidden Chrome are this
test's own and are stopped at the end.

Every line says PASS, FAIL or SKIP; exit 1 only when something FAILED. Python 3.9, standard library only.
"""
import argparse
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import chrome_drive  # noqa: E402
from chrome_drive import case, group  # noqa: E402
import talking_page_check as t  # noqa: E402
import talking_page_preview as tpp  # noqa: E402

PORT = 9760
OLD = tpp.KIT                                   # a script made the old way: never cut
KIT = "2026-11-30 Circle and cut"
SHORT = KIT[11:]
TALK = "talk.mp4"
OTHER = "other take.mp4"
# 0 Um 1 hello 2 hello 3 there. | 4 It 5 works 6 well.      "there." is heard from 0.60 to 1.60: the voice stops at 0.85.
WORDS = [{"w": "Um", "start": 0.05, "end": 0.15, "conf": 0.9}, {"w": "hello", "start": 0.20, "end": 0.32, "conf": 0.9},
         {"w": "hello", "start": 0.36, "end": 0.50, "conf": 0.9}, {"w": "there.", "start": 0.60, "end": 1.60, "conf": 0.9},
         {"w": "It", "start": 1.70, "end": 1.85, "conf": 0.9}, {"w": "works", "start": 1.90, "end": 2.10, "conf": 0.9},
         {"w": "well.", "start": 2.15, "end": 2.40, "conf": 0.9}]
QUIET = [[0.85, 1.65]]
RULE_CUT = [[0, 1]]                              # the filler word, and the first "hello"

HELPERS = r"""
window.__vid = function(){
  var v = document.getElementById('vid'), s = document.getElementById('screen').getBoundingClientRect(), r = v.getBoundingClientRect();
  var cp = v.style.clipPath || v.style.webkitClipPath || '', m = /circle\(([0-9.]+)px at ([0-9.-]+)px ([0-9.-]+)px\)/.exec(cp);
  return {sw: s.width, sh: s.height, l: r.left - s.left, t: r.top - s.top, w: r.width, h: r.height, clip: cp,
          r: m ? +m[1] : null, cx: m ? +m[2] : null, cy: m ? +m[3] : null,
          pip: document.getElementById('screen').classList.contains('pip'), circ: document.getElementById('screen').classList.contains('circ'),
          movable: v.classList.contains('movable'), vw: v.videoWidth, vh: v.videoHeight};
};
window.__knob = function(id){
  var k = document.getElementById(id), s = document.getElementById('screen').getBoundingClientRect(), r = k.getBoundingClientRect();
  return {shown: getComputedStyle(k).display !== 'none', x: (r.left + r.width / 2 - s.left) / s.width, y: (r.top + r.height / 2 - s.top) / s.height};
};
window.__hit = function(fx, fy){
  var s = document.getElementById('screen').getBoundingClientRect(), e = document.elementFromPoint(s.left + s.width * fx, s.top + s.height * fy);
  return e ? e.id || e.className : null;
};
window.__menu5 = function(){
  var m = document.getElementById('pmenu');
  if (!m.classList.contains('open')) return null;
  return Array.from(m.querySelectorAll('[data-mspot]')).map(function(b){ return [b.getAttribute('data-mspot'), b.textContent, b.classList.contains('on')]; });
};
window.__tlx = function(R){ var tr = document.getElementById('tlTrack'); return tr.getBoundingClientRect().left - tr.scrollLeft + 12 + R * window.Talk.tl().pps; };
"""


def make(s):
    kit = s.kit(KIT)
    if (kit / ".kit" / "talking.json").exists():
        return kit
    kit = s.make_kit(KIT, photos=4)
    key = s.add_talk(kit, TALK)
    other = s.add_talk(kit, OTHER)
    s.TR.put_words(kit, OTHER, other, WORDS, info={"dur": 3.0})        # a second video's script, made the old way: nobody cut it
    # as the job's own save does it: the words with the sound's measure, cut by rule there and then
    s.TR.put_words(kit, TALK, key, WORDS, info={"dur": 3.0, "w": 320, "h": 180}, more={"quiet": QUIET, "quiet_db": -35.0}, first_cut=True)
    return kit


def run_python(s):
    tp, TR = s.tp, s.TR
    eng = TR._engine()
    make(s)
    tpp.make(t, s)
    import urllib.request
    html = urllib.request.build_opener(urllib.request.ProxyHandler({})).open(s.url("/talking.html" + s.q(KIT)), timeout=20).read().decode("utf-8")
    w = tp.page_words()
    case("the small line is in the page, hidden until the script says it was cut by rule: our two sentences, her line to copy, a small Copy",
         "<div id='askFiner' class='finer' hidden>" in html and html.count("id='finerLine'") == 1 and "id='copyFiner'" in html
         and tp.OUR_WORDS["first_cut_say"][0] in html and tp.OUR_WORDS["finer_cut_say"][0] in html
         and ("<span id='finerLine'>Cut my talking reel for " + SHORT + "</span>") in html)
    case("her own cut line is still on the page, word for word, for a script nobody has cut (one made before Nov 30)",
         tp.WORDS["cut_say"] in html and ("<span id='cutLine'>Cut my talking reel for " + SHORT + "</span>") in html and "id='askCut' hidden" in html)
    new = ("first_cut_say", "finer_cut_say", "spot_circle", "spot_short_circle")
    case("every new line of words is ours, each with why, none hers, and none says Claude or 'your assistant'",
         all(k in tp.OUR_WORDS and k not in tp.WORDS and len(tp.OUR_WORDS[k]) == 2 and tp.OUR_WORDS[k][1] for k in new)
         and not [k for k in new if "claude" in w[k].lower() or "your assistant" in w[k].lower()])
    case("her 'Full screen, you in the corner' is word for word as it was, and the circle's name sits beside it",
         tp.WORDS["spot_pip"] == "Full screen, you in the corner" and w["spot_circle"] == "Full screen, you in a circle" and w["spot_short_circle"] == "You in circle")
    import talking_make
    case("the line the result box adds when a circle had to come into CapCut as a square is the maker's own, listed among our words",
         tp.OUR_WORDS["made_circle_square"][0] == talking_make.CIRCLE_SQUARE and "Mask, then Circle" in talking_make.CIRCLE_SQUARE)
    data = json.loads(html.split("id='talkData'>", 1)[1].split("</script>", 1)[0])
    case("the page is handed the circle's own numbers from the engine: its width, where it sits (50 px from the left, 60 from the bottom) and the sensible middle",
         data["circle"]["w"] == eng.ME_CIRCLE_W and abs((data["circle"]["x"] - data["circle"]["w"] / 2) * 1080 - 50) < 1e-6
         and abs(1920 - (data["circle"]["y"] * 1920 + data["circle"]["w"] * 1080 / 2) - 60) < 1e-6 and data["circle"]["none"] == eng.CIRCLE_NO_FACE, data["circle"])
    st, st_old = s.state(KIT), s.state(OLD)
    case("the state says: cut by rule, tight, and which square the circle shows; the old script: none of the first two",
         st["rec"]["cut_by"] == "rule" and st["rec"]["cut"] == RULE_CUT and st["tight"] is True and set(st["circle"]) == {"x", "y", "s"}
         and st_old["rec"]["cut_by"] == "" and st_old["tight"] is False and st_old["rec"]["claude_cut"] is None, (st["rec"]["cut_by"], st["tight"], st["circle"]))
    # words 2-3 ("hello there."): from 0.36-0.08 = 0.28 to where the voice stops, 0.85+0.14 = 0.99, and 0.06 more
    # (QUIET_PAD: an end the sound moved keeps a little more, since the review of Nov 30) = 1.05 (not 1.60+): 0.77 s
    case("the tight reel's first clip ends where the voice stops (1.05 s into the video, not 1.65), and the next starts at its own word",
         [(p["from"], p["to"]) for p in st["pieces"]] == [(0.28, 1.05), (1.62, 2.54)], st["pieces"])
    # Edit my video on the other video, whose script is there and was never cut: no job runs, and it is cut by rule
    keys = {v["name"]: v["key"] for v in st["videos"]}
    code, ans = s.post("/talking-start", {"kit": KIT, "video": keys[OTHER]})
    r = s.rec(KIT)
    case("Edit my video on a video whose script is there and was never cut: nothing is transcribed again, and it is cut by rule there and then "
         "(not tight: its sound was never measured)",
         (code, ans) == (200, {"ok": True, "back": True}) and r["video"] == OTHER and r["cut"] == RULE_CUT and r["cut_by"] == "rule" and "tight" not in r
         and not s.job(KIT), (code, ans, r.get("cut")))
    code, ans = s.post("/talking-start", {"kit": KIT, "video": keys[TALK]})
    r = s.rec(KIT)
    case("...and back on the first video its own edit comes back exactly as it was (cut by rule, tight)",
         (code, ans) == (200, {"ok": True, "back": True}) and r["video"] == TALK and r["cut"] == RULE_CUT and r["cut_by"] == "rule" and r["tight"] is True, (code, ans))
    st = s.state(KIT)
    code, ans = s.post("/talking-save", {"kit": KIT, "base": st["rev"], "page": "abcdefgh1234",
                                         "saved": {"shots": [{"a": 2, "b": 3, "ns": [1], "v": None, "from": 0, "spot": "oval", "pos": None, "me": None}]}})
    case("a spot that is none of the page's is refused whole by the save", code == 400 and s.state(KIT)["rev"] == st["rev"], (code, ans))


def run_page(c, s):
    make(s)
    tpp.make(t, s)
    W = s.tp.page_words()
    eng = s.TR._engine()
    c.init_script("window.__dialogs = 0; ['alert','confirm','prompt'].forEach(function(k){ window[k] = function(){ window.__dialogs++; return true; }; });")
    c.init_script(tpp.HELPERS)
    c.init_script(HELPERS)
    c.clear_errors()

    def rev():
        return c.js("window.Talk.rev")

    def moved(was, seconds=10):
        c.wait_for("window.Talk.rev !== %d" % was, seconds, tell="document.getElementById('toast').textContent")
        c.wait_for("window.Talk.previewHeld() === null", 5)

    def save_js(body):
        c.js("Promise.resolve(window.Talk.save(%s)).then(function(){ return 1; })" % json.dumps(body))
        c.wait_for("window.Talk.previewHeld() === null", 5)

    def rec(kit=KIT):
        return s.rec(kit) or {}

    def shot(a=2):
        return next((x for x in rec().get("shots") or [] if x["a"] == a), None)

    def at(tm):
        return c.js("window.__at(%r)" % float(tm))

    def vid():
        return c.js("window.__vid()")

    def hidden(i):
        return c.js("document.getElementById(%s).hidden" % json.dumps(i))

    def toast():
        return c.text("#toast")

    def open_it(name, sents):
        t.open_page(c, s, name)
        c.wait_for("document.querySelectorAll('#script .sent').length === %d" % sents, 10, tell="document.getElementById('status').textContent")
        c.wait_for("document.getElementById('vid').readyState >= 1", 15)

    # ================= a script nobody cut: her line, as ever =================
    open_it(OLD, 3)
    case("a script nobody cut (made before Nov 30): her big line to copy is there, as ever, and the small line is not",
         not hidden("askCut") and hidden("askFiner") and c.text("#cutLine") == "Cut my talking reel for " + tpp.SHORT)
    c.click("#copyCut")
    c.wait_for("window.Talk.lastCopied === %s" % json.dumps("Cut my talking reel for " + tpp.SHORT), 5)
    case("...and its Copy copies it, as ever", toast() == W["copied"], toast())
    c.click("#whoAsst")
    c.wait_for("!document.getElementById('placeAsk').hidden", 5)
    case("...The Assistant places them and nothing cut yet: ONE line does both, and the cut line hides (hers, unchanged)",
         c.text("#placeLine") == "Cut my talking reel and place the photos for " + tpp.SHORT and hidden("askCut") and hidden("askFiner"), c.text("#placeLine"))
    c.click("#whoAsst")
    c.wait_for("document.getElementById('placeAsk').hidden", 5)

    # ================= cut by rule: the small line =================
    open_it(KIT, 2)
    case("a script cut by rule: NO big line to copy (nobody has to ask for the cut), the small line instead",
         hidden("askCut") and not hidden("askFiner") and c.text("#finerLine") == "Cut my talking reel for " + SHORT)
    says = " ".join(c.text("#askFiner").split())
    case("...it says what was done and how to bring a word back, then offers the closer cut, in our draft words",
         W["first_cut_say"] in says and W["finer_cut_say"] in says, says)
    big, small = c.js("(function(){ var a = document.getElementById('copyFiner').getBoundingClientRect(), f = parseFloat(getComputedStyle(document.getElementById('finerLine')).fontSize),"
                      " g = parseFloat(getComputedStyle(document.getElementById('cutLine')).fontSize); return [g, f]; })()")
    case("...and it is small: its line is set smaller than her big one (%s px against %s)" % (small, big), small < big, (small, big))
    c.click("#copyFiner")
    c.wait_for("window.Talk.lastCopied != null", 5)
    case("its Copy copies the line for the chat", c.js("window.Talk.lastCopied") == "Cut my talking reel for " + SHORT and toast() == W["copied"], c.js("window.Talk.lastCopied"))
    cut_words = c.js("Array.from(document.querySelectorAll('#script .words span.cut')).map(function(e){ return +e.getAttribute('data-i'); })")
    case("the words the rule cut are crossed out in the script, still there to bring back (the filler word and the first 'hello')", cut_words == [0, 1], cut_words)
    case("the status line counts the reel after the cut, and nothing asks them anything", "after the cuts" in t.status(c) and c.js("window.__dialogs") == 0, t.status(c))
    who = c.js("(function(){ document.getElementById('whoAsst').click(); return 1; })()")
    c.wait_for("!document.getElementById('placeAsk').hidden", 5)
    case("The Assistant places them: the line to copy is the plain place line (the script is cut already, so not 'Cut ... and place')",
         who == 1 and c.text("#placeLine") == "Place the photos in my talking reel for " + SHORT, c.text("#placeLine"))
    c.js("document.getElementById('whoAsst').click()")
    c.wait_for("document.getElementById('placeAsk').hidden", 5)
    # their own hand: bring the first "hello" back
    was = rev()
    save_js({"cut": [[0, 0]]})
    moved(was)
    case("once they bring a word back the cut is theirs: the small line goes too (and her big line stays away: it was cut)",
         hidden("askFiner") and hidden("askCut") and rec()["cut"] == [[0, 0]] and s.state(KIT)["rec"]["cut_by"] == "")
    s.cut(KIT, RULE_CUT, replace=True)                       # the chat's own cut now
    t.poll(c, True)
    c.wait_for("window.Talk.REC.cut.length === 1 && window.Talk.REC.cut[0][1] === 1", 10)
    case("after the chat's own cut: no line at all, as before", hidden("askFiner") and hidden("askCut") and "cut_by" not in rec())

    # ================= the menu: five spots =================
    t.wait_for(lambda: all(p["have"] for p in s.state(KIT)["photos"]), 60)
    save_js({"shots": [{"a": 4, "b": 6, "ns": [1], "v": None, "from": 0, "spot": "pip", "pos": None, "me": None}], "captions": False})
    c.wait_for("document.querySelectorAll('#script .seg[data-a=\"4\"]').length > 0", 10)
    c.click('#script .seg[data-a="4"]', check=False)
    c.wait_for("document.getElementById('pmenu').classList.contains('open')", 5)
    m = c.js("window.__menu5()")
    case("a photo's menu has five spots: her four, and the circle right after 'you in the corner'",
         m == [["full", "Full screen", False], ["pip", "Full screen, you in the corner", True], ["circle", "Full screen, you in a circle", False],
               ["center", "Center", False], ["corner", "Small corner", False]], m)
    c.key("Escape")
    mid = WORDS[5]["start"] + 0.02
    at(mid)
    c.wait_for("window.__pic().loaded", 10)
    v = vid()
    # hers: w .36, 50 px from the left and 60 px from the bottom of a 1080x1920 frame; that share of the screen wide AND tall
    case("'you in the corner' is exactly as it was: the tall box (36% of the screen wide and tall), her spot, no clipping",
         v["pip"] and not v["circ"] and v["clip"] == "" and abs(v["w"] / v["sw"] - 0.36) < 0.004 and abs(v["h"] / v["sh"] - 0.36) < 0.004
         and abs(v["l"] / v["sw"] - 50 / 1080) < 0.004 and abs((v["t"] + v["h"]) / v["sh"] - (1 - 60 / 1920)) < 0.004, v)

    # ================= the circle =================
    was = rev()
    c.click('#script .seg[data-a="4"]', check=False)
    c.wait_for("document.getElementById('pmenu').classList.contains('open')", 5)
    c.click("#pmenu [data-mspot='circle']")
    moved(was)
    at(mid)
    c.wait_for("window.__vid().circ", 10)
    v, st = vid(), s.state(KIT)
    crop, me = st["circle"], c.js("window.Talk.MEC")
    case("pick the circle: saved as the spot 'circle' with no box of their own yet; the bar says its short name",
         shot(4)["spot"] == "circle" and shot(4)["me"] is None and c.text('#script .seg[data-a="4"] em') == "You in circle", shot(4))
    d = me["w"] * v["sw"]
    case("the talking video is clipped to a circle %d px across (34%% of the screen's width), where the engine puts it: 50 px from the left and 60 from the bottom of the frame"
         % round(d), v["circ"] and v["pip"] and v["r"] is not None and abs(v["r"] * 2 - d) < 1.0
         and abs((v["l"] + v["cx"]) - me["x"] * v["sw"]) < 1.0 and abs((v["t"] + v["cy"]) - me["y"] * v["sh"]) < 1.0
         and abs(me["x"] - me["w"] / 2 - 50 / 1080) < 1e-6, (v, me))
    case("...showing the square of the video the state names: the video is drawn so that square is the circle's size and its middle the circle's",
         abs(v["w"] - d / crop["s"]) < 1.0 and abs(v["cx"] / v["w"] - crop["x"]) < 0.003 and abs(v["cy"] / v["h"] - crop["y"]) < 0.003
         and abs(v["h"] / v["w"] - v["vh"] / v["vw"]) < 0.01, (v, crop))
    k = c.js("window.__knob('meKnob')")
    case("...its round handle sits on the circle's edge, down and to the right",
         k["shown"] and abs(k["x"] - (me["x"] + me["w"] * 0.3536)) < 0.004 and abs(k["y"] - (me["y"] + me["w"] * 0.3536 * v["sw"] / v["sh"])) < 0.004, k)
    case("...no zoom is drawn while they are in the circle (as in the corner)", c.js("window.__scale()") is None)
    inside = c.js("window.__hit(%r, %r)" % (me["x"], me["y"]))
    beside = c.js("window.__hit(%r, %r)" % (me["x"] + me["w"] * 0.47, me["y"] + me["w"] * 0.47 * v["sw"] / v["sh"]))
    case("a press on the circle is a press on them; a press just outside it (still inside the video's own box) is not: the clipped part takes no press",
         inside == "vid" and beside != "vid", (inside, beside))
    # drag it
    was = rev()
    sx, sy = c.js("(function(){ var s = document.getElementById('screen').getBoundingClientRect(); return [s.left + s.width * %r, s.top + s.height * %r]; })()" % (me["x"], me["y"]))
    c.mouse_move(sx, sy)
    c.mouse_press()
    c.mouse_move(sx + 20, sy - 30)
    c.mouse_move(sx + 60, sy - 80)
    h = c.js("window.Talk.previewHeld()")
    c.mouse_release()
    moved(was)
    got = shot(4)["me"]
    want = {"x": round(me["x"] + 60 / v["sw"], 4), "y": round(me["y"] - 80 / v["sh"], 4), "w": me["w"]}
    case("drag the circle: it follows the hand, and what is saved is where it was dropped, the same size (one Undo step)",
         h and h.get("me") and abs(got["x"] - want["x"]) < 0.0006 and abs(got["y"] - want["y"]) < 0.0006 and got["w"] == want["w"], (got, want))
    at(mid)
    v2 = vid()
    case("...and the circle is drawn there", abs((v2["l"] + v2["cx"]) - got["x"] * v2["sw"]) < 1.0 and abs((v2["t"] + v2["cy"]) - got["y"] * v2["sh"]) < 1.0, v2)
    # the centered line still snaps for it
    was = rev()
    cx, cy = c.js("(function(){ var s = document.getElementById('screen').getBoundingClientRect(); return [s.left + s.width * %r, s.top + s.height * %r]; })()" % (got["x"], got["y"]))
    to_mid = (0.5 - got["x"]) * v["sw"]
    c.mouse_move(cx, cy)
    c.mouse_press()
    c.mouse_move(cx + to_mid / 2, cy + 5)
    c.mouse_move(cx + to_mid + 3, cy + 10)
    line = c.js("document.getElementById('cline').classList.contains('on')")
    c.mouse_release()
    moved(was)
    case("dragged to within 6 px of the preview's middle the circle snaps to it with the line, and x is saved as exactly 0.5 (the centered line, as for the corner)",
         line is True and shot(4)["me"]["x"] == 0.5, (line, shot(4)["me"]))
    # size it with the round handle
    at(mid)
    before = shot(4)["me"]
    was = rev()
    kr = c.rect("#meKnob")
    c.mouse_move(kr["cx"], kr["cy"])
    c.mouse_press()
    c.mouse_move(kr["cx"] + 20, kr["cy"] + 5)
    c.mouse_move(kr["cx"] + 40, kr["cy"] + 5)
    c.mouse_release()
    moved(was)
    after = shot(4)["me"]
    grew = 40 / v["sw"]
    sq = v["sw"] / v["sh"]
    case("its round handle sizes it: 40 px to the right makes it that much wider, its top left staying put (as a square that wide)",
         abs(after["w"] - (before["w"] + grew)) < 0.0006 and abs((after["x"] - after["w"] / 2) - (before["x"] - before["w"] / 2)) < 0.0006
         and abs((after["y"] - after["w"] * sq / 2) - (before["y"] - before["w"] * sq / 2)) < 0.0006, (before, after))
    at(mid)
    v3 = vid()
    case("...and the circle drawn is that size", abs(v3["r"] * 2 - after["w"] * v3["sw"]) < 1.0, v3)
    # back to the corner: their own box starts afresh (the two are sized differently)
    was = rev()
    c.click('#script .seg[data-a="4"]', check=False)
    c.wait_for("document.getElementById('pmenu').classList.contains('open')", 5)
    reset_there = c.js("!!document.querySelector('#pmenu [data-m=\"reset\"]')")
    c.click("#pmenu [data-mspot='pip']")
    moved(was)
    at(mid)
    v4 = vid()
    case("from the circle back to 'you in the corner': their own box starts afresh, and the corner is her tall box in her spot again",
         reset_there and shot(4)["spot"] == "pip" and shot(4)["me"] is None and not v4["circ"] and v4["clip"] == "" and abs(v4["w"] / v4["sw"] - 0.36) < 0.004, (shot(4), v4))
    was = rev()
    save_js({"shots": [{"a": 4, "b": 6, "ns": [1], "v": None, "from": 0, "spot": "circle", "pos": None, "me": {"x": 0.6, "y": 0.5, "w": 0.5}}]})
    c.click('#script .seg[data-a="4"]', check=False)
    c.wait_for("document.getElementById('pmenu').classList.contains('open')", 5)
    was = rev()
    c.click("#pmenu [data-m='reset']")
    moved(was)
    case("Put it back on a circle they moved: back to where the circle sits by itself", shot(4)["spot"] == "circle" and shot(4)["me"] is None, shot(4))
    at(WORDS[2]["start"] + 0.02)
    v5 = vid()
    case("off the stretch's words they are the whole screen again: no circle, no clipping", not v5["pip"] and not v5["circ"] and v5["clip"] == "", v5)
    faces = s.kit(KIT) / ".kit" / "talking-faces.json"
    if t.MAC:
        e = (json.loads(faces.read_text(encoding="utf-8")).get("videos") or {}).get(TALK) if faces.is_file() else None
        case("the first circle saved made the Assistant look for their face once (the pretend finder found none: the sensible middle), kept in the kit's hidden folder",
             bool(e) and e["face"] is None and st["circle"] == eng.circle_crop(None, e["w"], e["h"]), (e, st["circle"]))

    # ================= a tight reel's clip end =================
    save_js({"shots": [], "cut": [[0, 1], [4, 4]]})        # "It" is cut too: the cut word right after the stretched "there."
    c.wait_for("document.querySelectorAll('#tlClips .tl-clip').length === 2", 10)
    ps = s.state(KIT)["pieces"]
    case("the clip that ends on the stretched word ends where the voice stops (1.05), and on the timeline it is that long (0.77 s), not 1.3",
         [(p["from"], p["to"]) for p in ps] == [(0.28, 1.05), (1.82, 2.54)] and c.js("window.Talk.ST.tight") is True, ps)
    pps = c.js("window.Talk.tl().pps")
    r = c.rect('#tlClips .tl-clip[data-w="2"] .tl-clip-h.r')
    end_x = c.js("window.__tlx(%r)" % (ps[0]["at"] + ps[0]["dur"]))
    was = rev()
    c.drag((r["cx"], r["cy"]), (end_x + 0.3 * pps, r["cy"]), steps=6, check=False)
    moved(was)
    # "It" starts at 1.70, 0.10 s past the END of "there."'s own time (1.60): a drag of 0.3 s reaches it, as it always
    # would have. Measured from where the voice stops (1.05) it would have taken 0.65 s of dragging.
    case("drag that clip's end OUT by 0.3 s: the cut word beside it comes back, the reach measured from the word's own time (not from where the voice stops)",
         rec()["cut"] == [[0, 1]] and toast() == W["brought_back"].replace("{words}", "It"), (rec()["cut"], toast()))
    c.wait_for("document.querySelectorAll('#tlClips .tl-clip').length === 2", 10)
    ps = s.state(KIT)["pieces"]
    r = c.rect('#tlClips .tl-clip[data-w="4"] .tl-clip-h.r')
    p1 = ps[1]
    word6 = p1["at"] + (WORDS[6]["start"] - p1["from"])
    was = rev()
    c.drag((r["cx"], r["cy"]), (c.js("window.__tlx(%r)" % word6), r["cy"]), steps=6, check=False)
    moved(was)
    case("drag a clip's end IN: it still cuts by whole words (the last word goes), sound and picture",
         rec()["cut"] == [[0, 1], [6, 6]] and toast() == W["cut_said"].replace("{words}", "well."), (rec()["cut"], toast()))
    case("no browser pop-up, no page error, no part of the page failed, nothing asked of the internet",
         c.js("window.__dialogs") == 0 and not c.page_errors() and not c.js("window.Talk.faults.length") and not c.outside_requests(),
         (c.page_errors()[:3], c.js("window.Talk.faults"), c.outside_requests()[:3]))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--work", help="a folder for this run, kept afterwards (default: a throwaway folder, removed at the end)")
    ap.add_argument("--port", type=int, default=PORT)
    ap.add_argument("--no-chrome", action="store_true", help="the checks that need no browser only")
    a = ap.parse_args()
    if any(p in chrome_drive.NEVER_PORTS or p in (8791, 8792) for p in range(a.port, a.port + 10)):
        print("STOP: that port is one a person's own page server uses")
        return 2
    real_before = t.real_listing()
    keep = bool(a.work)
    base = Path(a.work).resolve() if a.work else None
    if base:
        base.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="talking-v34-page-", dir=str(base) if base else ("/private/tmp" if t.MAC else None))).resolve()
    os.environ["FACES_PRETEND"] = "none"                    # the real face finder is never asked from a test
    s = t.Setup(work, a.port)
    s.env["FACES_PRETEND"] = "none"
    s.make()
    try:
        s.start()
        case("the page server is this test's own (port %d)" % s.port, a.port <= s.port < a.port + 10)
        group("v33 and v34 on the talking page, in Python and by request", run_python, s)
        if a.no_chrome or not chrome_drive.find_chrome():
            t.skip("v33 and v34 on the page: " + ("not asked for" if a.no_chrome else "no Chrome on this computer"))
        else:
            with chrome_drive.Chrome(work=str(work / "chrome"), size=(1280, 1100)) as c:
                group("v33 and v34 on the page", run_page, c, s)
    finally:
        s.stop()
        chrome_drive.stop_all()
        case("the real Assistant folder on this computer is exactly as it was", t.real_listing() == real_before)
        if not keep and not [1 for _n, ok in chrome_drive._results if not ok]:
            shutil.rmtree(str(work), ignore_errors=True)
        else:
            print("kept: %s" % work, flush=True)
    return t.summary()


if __name__ == "__main__":
    sys.exit(main())
