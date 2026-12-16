#!/usr/bin/env python3
"""The talking reel PAGE after Nicole's v33 and v34 (Nov 30), in a hidden Chrome: the first cut is on the script
with no line to copy, the chat's cut is a small optional line, "you in a circle" beside "you in the corner", and a
clip's end on a reel whose pauses are closed by the sound.

    python3 tests/guard.py 3000 python3 tests/talking_v34_page_check.py [--no-chrome] [--port 9760] [--work <folder>]

Run it under the memory guard, ONE such test at a time (it drives a hidden Chrome).

In Python and by request (no browser):
  - v37: the copy lines' markup is kept, empty, in one hidden block; their words are still handed to the page;
    every new line of words is in OUR_WORDS with its reason and none says "Claude" or "your assistant";
  - the state says cut_by, tight and circle; the page's data carries the circle's own numbers (the engine's).
On the real page:
  - v37: no line to copy on step 1 at all (her big one, our small one, the place line are kept in the page, empty and
    hidden); a script nobody cut and one cut by rule both show the ready card; the rule's cut words are crossed out
    in the script and bringing one back makes the cut theirs (cut_by cleared); the chat's own cut, as before;
  - v41: a photo's menu has her four spots and, under them, Your corner box (Square, Rectangle, Circle): the circle
    is a shape of their ONE corner box now, not a spot of its own. The box is drawn 30% wide, bottom left; as a
    Circle the talking video is clipped to a circle there; a press on it drags the box (what is saved is where it
    was dropped, with their look, never in the stretch; the centered line still snaps); its round handle sizes it; a
    press beside the circle does NOT drag it; Put it back starts the box over; an older "you in a circle" stretch
    is drawn as that box;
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
    # v37 (Nicole, Dec 2): no line to copy on step 1 any more (Edit my video cuts it; "go" in the chat is the full
    # edit). Her copy lines and our small one are kept in the page, empty, inside a hidden block, for nothing else
    # to break; the words they were built from are still handed to the page
    held = html.split("<div hidden><div id='askCut'>", 1)
    case("v37: her copy lines and our small one are kept in the page, empty, inside one hidden block, never shown",
         len(held) == 2 and html.count("id='askCut'") == 1 and html.count("id='askFiner'") == 1 and html.count("id='placeAsk'") == 1
         and "<span id='cutLine'></span>" in html and "<span id='finerLine'></span>" in html and "<span id='placeLine'></span>" in html
         and "Cut my talking reel for " + SHORT not in held[1].split("</section>", 1)[0])
    data0 = json.loads(html.split("id='talkData'>", 1)[1].split("</script>", 1)[0])
    case("...and the words they were made from are still handed to the page as they were: her cut line and its say, our two sentences, the shoot's name",
         data0["words"]["cut_line"] == "Cut my talking reel for {short}" and data0["words"]["cut_say"] == tp.WORDS["cut_say"]
         and data0["words"]["first_cut_say"] == tp.OUR_WORDS["first_cut_say"][0] and data0["words"]["finer_cut_say"] == tp.OUR_WORDS["finer_cut_say"][0]
         and data0["short"] == SHORT, data0.get("short"))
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
    # v41: Edit my video also asks for the Assistant's full edit, and the page keeps the script back until the
    # Assistant says it is done (the chat's `editing --step done`); said here, so the page below shows the edit
    asked = (s.rec(KIT).get("full_edit") or {}).get("state")
    s.TR.set_full_edit(s.kit(KIT), "done")
    case("v41: Edit my video left the reel waiting for the Assistant's full edit ('asked'), and done is what brings the script back",
         asked == "asked" and s.rec(KIT)["full_edit"]["state"] == "done", asked)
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

    def seen(i):
        return c.js("(function(e){ return !!(e && e.offsetParent); })(document.getElementById(%s))" % json.dumps(i))

    # v37: nothing places their photos by itself here (Just the cuts), so the spots below start from what the test
    # puts down; Cuts and visuals is tried in talking_page_check
    for kit_name in (OLD, KIT):
        s.TR.change(s.kit(kit_name), lambda r: r.update({"photo_mode": "me"}))
    lines = ("askCut", "askFiner", "placeAsk")

    # ================= a script nobody cut: no line to copy (v37) =================
    open_it(OLD, 3)
    case("v37: a script nobody cut (made before Nov 30): no line to copy is shown (her big one, our small one, the place line), "
         "and (v41) the old ready card is gone: a reel nobody asked a full edit for shows its script with no card at all",
         not any(seen(i) for i in lines) and not seen("ready") and not any(seen(i) for i in ("ask2", "edWork", "edDone", "wait2")) and seen("editStep"),
         [seen(i) for i in lines + ("ready", "ask2", "edWork", "edDone", "wait2", "editStep")])

    # ================= cut by rule =================
    open_it(KIT, 2)
    case("v37: a script cut by rule: no line to copy either; v41: once the Assistant has said its edit is done the card reads Your edit is ready below, with the cuts line",
         not any(seen(i) for i in lines) and not seen("ready") and seen("edDone") and c.text("#edDoneSay") == W["ready2_cuts"],
         [seen(i) for i in lines] + [c.text("#edDoneSay")])
    cut_words = c.js("Array.from(document.querySelectorAll('#script .words span.cut')).map(function(e){ return +e.getAttribute('data-i'); })")
    case("the words the rule cut are crossed out in the script, still there to bring back (the filler word and the first 'hello')", cut_words == [0, 1], cut_words)
    case("the status line counts the reel after the cut, and nothing asks them anything", "after the cuts" in t.status(c) and c.js("window.__dialogs") == 0, t.status(c))
    # their own hand: bring the first "hello" back
    was = rev()
    save_js({"cut": [[0, 0]]})
    moved(was)
    case("once they bring a word back the cut is theirs (cut_by is cleared), and still no line to copy",
         not any(seen(i) for i in lines) and rec()["cut"] == [[0, 0]] and s.state(KIT)["rec"]["cut_by"] == "")
    s.cut(KIT, RULE_CUT, replace=True)                       # the chat's own cut now
    t.poll(c, True)
    c.wait_for("window.Talk.REC.cut.length === 1 && window.Talk.REC.cut[0][1] === 1", 10)
    case("after the chat's own cut: no line at all, as before", not any(seen(i) for i in lines) and "cut_by" not in rec())

    # ================= the menu (v41): four spots, and the circle is a SHAPE of their one corner box =================
    # v41 took "Full screen, you in a circle" off the menu on purpose: "you in the corner" is ONE box for every corner
    # photo of every talking reel (Square, Rectangle or Circle), kept beside the settings and never in the reel's
    # record. What v34's circle protected is kept here for the box's Circle: where it is drawn, that only the circle
    # itself takes a press, the drag, the centered line, the round handle, Put it back.
    BOX = ("(function(){ var v = document.getElementById('vid'), sc = document.getElementById('screen'), s = sc.getBoundingClientRect(), r = v.getBoundingClientRect(),"
           " cp = v.style.clipPath || v.style.webkitClipPath || '', n = '([-+0-9.e]+)px',"
           " m = (function(cp){ if (cp.indexOf('inset(') !== 0) return null; var a = cp.slice(6).split(' round ')[0].split(')')[0].trim().split(' ').map(parseFloat), T = a[0], R = a.length > 1 ? a[1] : T, B = a.length > 2 ? a[2] : T, L = a.length > 3 ? a[3] : R; return [0, T, R, B, L]; })(cp), q = new RegExp('^circle\\\\(' + n + ' at ' + n + ' ' + n + '\\\\)').exec(cp), o = null;"
           " if (m) o = {kind: 'inset', l: r.left + +m[4], t: r.top + +m[1], w: r.width - +m[4] - +m[2], h: r.height - +m[1] - +m[3]};"
           " if (q) o = {kind: 'circle', l: r.left + +q[2] - +q[1], t: r.top + +q[3] - +q[1], w: 2 * +q[1], h: 2 * +q[1]};"
           " if (!o) return {kind: 'none', clip: cp, pip: sc.classList.contains('pip')};"
           " return {kind: o.kind, x: (o.l + o.w / 2 - s.left) / s.width, y: (o.t + o.h / 2 - s.top) / s.height, w: o.w / s.width, h: o.h / s.height,"
           "         sw: s.width, sh: s.height, pip: sc.classList.contains('pip')}; })()")

    def box():
        return c.js(BOX)

    def box_me():
        return c.js("(window.Talk.REC.me_look || {}).me || null")

    def box_saved(before):
        c.wait_for("JSON.stringify((window.Talk.REC.me_look || {}).me || null) !== %s && window.Talk.previewHeld() === null"
                   % json.dumps(json.dumps(before, separators=(",", ":"))), 10, tell="JSON.stringify(window.Talk.REC.me_look)")

    def near(a, b, tol=0.004):
        return abs(a - b) <= tol

    t.wait_for(lambda: all(p["have"] for p in s.state(KIT)["photos"]), 60)
    save_js({"shots": [{"a": 4, "b": 6, "ns": [1], "v": None, "from": 0, "spot": "pip", "pos": None, "me": None}], "captions": False, "me_look": None})
    c.wait_for("document.querySelectorAll('#script .seg[data-a=\"4\"]').length > 0", 10)
    c.click('#script .seg[data-a="4"]', check=False)
    c.wait_for("document.getElementById('pmenu').classList.contains('open')", 5)
    m = c.js("window.__menu5()")
    shapes = c.js("Array.from(document.querySelectorAll('#pmenu .pm-box [data-box]')).map(function(b){ return [b.getAttribute('data-box'), b.textContent, b.classList.contains('on')]; })")
    case("v41: a photo's menu has her four spots, and under them Your corner box with three shapes, the circle one of them (no separate circle spot)",
         m == [["full", "Full screen", False], ["pip", "Full screen, you in the corner", True], ["center", "Center", False], ["corner", "Small corner", False]]
         and shapes == [["sq", "Square", True], ["tall", "Rectangle", False], ["circ", "Circle", False]], (m, shapes))
    c.key("Escape")
    mid = WORDS[5]["start"] + 0.02
    at(mid)
    c.wait_for("window.__pic().loaded", 10)
    me = c.js("window.Talk.DATA.box.def.sq")
    b0 = box()
    case("v41: 'you in the corner' is their box: 30% of the screen wide, square, 5% in from the left, its bottom 76.5% down, the talking video clipped to it",
         b0["kind"] == "inset" and b0["pip"] and near(b0["w"], 0.30) and near(b0["h"], 0.30 * b0["sw"] / b0["sh"]) and near(b0["x"], me["x"]) and near(b0["y"], me["y"])
         and near(b0["x"] - b0["w"] / 2, 0.05) and near(b0["y"] + b0["h"] / 2, 0.765), (b0, me))

    # ================= the circle =================
    was = rev()
    c.click('#script .seg[data-a="4"]', check=False)
    c.wait_for("document.getElementById('pmenu').classList.contains('open')", 5)
    c.click('#pmenu [data-box="circ"]')
    c.wait_for("(window.Talk.REC.me_look || {}).shape === 'circ'", 10)
    c.key("Escape")
    at(mid)
    c.wait_for(BOX + ".kind === 'circle'", 10)
    b1, st = box(), s.state(KIT)
    case("pick Circle: it is their box's shape for every talking reel (the state says so), the stretch is still 'you in the corner' with no place of its own, "
         "and the reel's own record and counter did not change",
         st["rec"]["me_look"]["shape"] == "circ" and shot(4)["spot"] == "pip" and shot(4)["me"] is None and "me_look" not in rec() and rev() == was, (st["rec"]["me_look"], shot(4)))
    case("the talking video is clipped to a circle as wide as the box (30% of the screen's width), in the box's own place",
         b1["pip"] and near(b1["w"], 0.30) and near(b1["x"], me["x"]) and near(b1["y"], me["y"]), (b1, me))
    k = c.js("window.__knob('meKnob')")
    case("...its round handle sits on the circle's edge, down and to the right",
         k["shown"] and near(k["x"], me["x"] + me["w"] * 0.3536) and near(k["y"], me["y"] + me["w"] * 0.3536 * b1["sw"] / b1["sh"]), k)
    case("...no zoom is drawn while they are in the circle (as in the corner)", c.js("window.__scale()") is None)
    inside = c.js("window.__hit(%r, %r)" % (me["x"], me["y"]))
    beside = c.js("window.__hit(%r, %r)" % (me["x"] + me["w"] * 0.47, me["y"] + me["w"] * 0.47 * b1["sw"] / b1["sh"]))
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
    box_saved(None)
    got = box_me()
    want = {"x": round(me["x"] + 60 / b1["sw"], 4), "y": round(me["y"] - 80 / b1["sh"], 4), "w": me["w"]}
    case("drag the circle: it follows the hand, and what is saved is where it was dropped, the same size; it is THE BOX that moved (kept with their look), "
         "never this stretch, and the reel's counter is as it was",
         h and h.get("boxme") and abs(got["x"] - want["x"]) < 0.0006 and abs(got["y"] - want["y"]) < 0.0006 and got["w"] == want["w"]
         and shot(4)["me"] is None and rev() == was, (got, want))
    at(mid)
    b2 = box()
    case("...and the circle is drawn there", b2["kind"] == "circle" and near(b2["x"], got["x"]) and near(b2["y"], got["y"]), b2)
    # the centered line still snaps for it
    cx, cy = c.js("(function(){ var s = document.getElementById('screen').getBoundingClientRect(); return [s.left + s.width * %r, s.top + s.height * %r]; })()" % (got["x"], got["y"]))
    to_mid = (0.5 - got["x"]) * b1["sw"]
    c.mouse_move(cx, cy)
    c.mouse_press()
    c.mouse_move(cx + to_mid / 2, cy + 5)
    c.mouse_move(cx + to_mid + 3, cy + 10)
    line = c.js("document.getElementById('cline').classList.contains('on')")
    c.mouse_release()
    box_saved(got)
    case("dragged to within 6 px of the preview's middle the circle snaps to it with the line, and x is saved as exactly 0.5 (the centered line, as for the corner)",
         line is True and box_me()["x"] == 0.5, (line, box_me()))
    # size it with the round handle
    at(mid)
    before = box_me()
    kr = c.rect("#meKnob")
    c.mouse_move(kr["cx"], kr["cy"])
    c.mouse_press()
    c.mouse_move(kr["cx"] + 20, kr["cy"] + 5)
    c.mouse_move(kr["cx"] + 40, kr["cy"] + 5)
    c.mouse_release()
    box_saved(before)
    after = box_me()
    grew = 40 / b1["sw"]
    sq = b1["sw"] / b1["sh"]
    case("its round handle sizes it: 40 px to the right makes it that much wider, its top left staying put (as a square that wide)",
         abs(after["w"] - (before["w"] + grew)) < 0.0006 and abs((after["x"] - after["w"] / 2) - (before["x"] - before["w"] / 2)) < 0.0006
         and abs((after["y"] - after["w"] * sq / 2) - (before["y"] - before["w"] * sq / 2)) < 0.0006, (before, after))
    at(mid)
    b3 = box()
    case("...and the circle drawn is that size", near(b3["w"], after["w"]), b3)
    # Put it back: the look and the box's place start over
    c.click('#script .seg[data-a="4"]', check=False)
    c.wait_for("document.getElementById('pmenu').classList.contains('open')", 5)
    c.js("Array.from(document.querySelectorAll('#pmenu .pm-link')).filter(function(b){ return b.textContent === 'Put it back'; })[0].click()")
    c.wait_for("!(window.Talk.REC.me_look || {}).me && (window.Talk.REC.me_look || {shape: 'sq'}).shape === 'sq'", 10, tell="JSON.stringify(window.Talk.REC.me_look)")
    at(mid)
    c.wait_for(BOX + ".kind === 'inset'", 10)
    b4 = box()
    case("Put it back on a box they shaped, moved and sized: the square box in its own place again, and the stretch is as it was",
         near(b4["w"], 0.30) and near(b4["x"], me["x"]) and near(b4["y"], me["y"]) and shot(4)["spot"] == "pip" and shot(4)["me"] is None, (b4, shot(4)))
    # an older record's "you in a circle" stretch (the page can no longer make one) is drawn as that same box
    save_js({"shots": [{"a": 4, "b": 6, "ns": [1], "v": None, "from": 0, "spot": "circle", "pos": None, "me": {"x": 0.6, "y": 0.5, "w": 0.5}}]})
    c.wait_for("window.Talk.SH.length === 1 && window.Talk.SH[0].spot === 'circle'", 10)
    at(mid)
    b5 = box()
    case("an older 'you in a circle' stretch is still taken and is drawn as their one corner box, in the box's place (not the place that stretch carried)",
         shot(4)["spot"] == "circle" and b5["kind"] == "inset" and near(b5["x"], me["x"]) and near(b5["w"], 0.30), (shot(4), b5))
    at(WORDS[2]["start"] + 0.02)
    b6 = box()
    case("off the stretch's words they are the whole screen again: no box, no clipping", b6["kind"] == "none" and b6["clip"] == "" and not b6["pip"], b6)
    faces = s.kit(KIT) / ".kit" / "talking-faces.json"
    if t.MAC:
        e = (json.loads(faces.read_text(encoding="utf-8")).get("videos") or {}).get(TALK) if faces.is_file() else None
        case("the first corner photo saved made the Assistant look for their face once (the pretend finder found none), kept in the kit's hidden folder",
             bool(e) and e["face"] is None, e)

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
    # her v39 (Dec 3): a clip's end goes by time, from where the clip really ends (where the voice stops); the cut word
    # it reaches stays cut, and what comes back plays
    out_s = (end_x - r["cx"]) / pps + 0.3
    e = rec().get("edges") or []
    case("v39: drag that clip's end OUT by 0.3 s: that much more of the video plays, from where the voice stopped; the cut words stay cut",
         rec()["cut"] == [[0, 1], [4, 4]] and len(e) == 1 and (e[0]["w"], e[0]["side"]) == (3, "b") and abs(e[0]["t"] - (1.05 + out_s)) < 0.02
         and toast() == W["edge_more"].replace("{s}", "%.2f" % (e[0]["t"] - 1.05)), (rec()["cut"], e, toast()))
    c.wait_for("document.querySelectorAll('#tlClips .tl-clip').length === 2", 10)
    time.sleep(0.5)                                        # what came after is still gliding over (her mock-up's 0.28 s)
    ps = s.state(KIT)["pieces"]
    p1 = ps[1]
    r = c.rect('#tlClips .tl-clip[data-w="%d"] .tl-clip-h.r' % p1["words"][0])
    word6 = p1["at"] + (WORDS[6]["start"] - p1["from"])
    was = rev()
    c.drag((r["cx"], r["cy"]), (c.js("window.__tlx(%r)" % (word6 - 0.08)), r["cy"]), steps=6, check=False)
    moved(was)
    e = [x for x in rec().get("edges") or [] if x["w"] != 3]
    case("v39: drag a clip's end IN: by time, and the word it passed wholly (the last) is cut with it, sound and picture",
         rec()["cut"] == [[0, 1], [4, 4], [6, 6]] and len(e) == 1 and (e[0]["w"], e[0]["side"]) == (5, "b") and toast().startswith("Trimmed "), (rec()["cut"], e, toast()))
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
