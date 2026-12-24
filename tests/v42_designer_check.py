#!/usr/bin/env python3
"""Nicole's v42 in the carousel and stories designers (adding photos and text), and our fixes to it.

    python3 tests/v42_designer_check.py                 the rules (osascript, a Mac), the server side, the page's source
    python3 tests/v42_designer_check.py --chrome        and the real page in a hidden Chrome, on a pretend kit
    lockf -k /private/tmp/hf-chrome.lock python3 tests/guard.py 3000 python3 tests/v42_designer_check.py --chrome

Hers (v42, as she built it): a click on a tray photo ADDS it and never replaces one (the selected frame when it is
empty, else an empty frame on the slide they're on, else a new slide right after it; nothing known: a new slide at the
end); two quick clicks both go in; + Blank slide and the dashed Blank slide spot; "Swap it for this photo" and "New
slide here" while dragging; + Add text starts with the look of the text used last; Cmd+C / Cmd+V; a text box's
corners size its words, its side bars its width.

Ours (each with a check that fails without the fix):
  * a click with a photo stretched across the slide's right edge goes after the stretch (hers refused: nothing went in);
  * a corner pull keeps the letter spacing inside the Assistant's limits (hers passed them and the design stopped saving);
  * the big view's "Put it in the selected frame" puts it in the selected frame (with her change it added a slide);
  * the look of the text used last is kept by the Assistant (STUDIO_HOME/design-text-style.json, one per kind), never in
    the browser (hers: localStorage, lost on another port, and a carousel's look became a story's first text);
  * "New slide here" is not offered on a line a photo stretches across (the drop was then refused);
  * Cmd+C with words highlighted on the page leaves the browser's own copy alone;
  * a paste refused for too many text boxes says the text-box line;
  * the Size slider's small end counts the Blank slide spot, so everything fits across with no sideways scroll;
  * + Blank slide is left out of the design's row from 1024 to 1279 px (it wrapped to two rows there).

Never the real ~/.studio, never a drive, never ports 8790 to 8799: a scratch STUDIO_HOME under /private/tmp, the page
server on --port (default 9720), STUDIO_NO_WINDOWS_FOR_TESTS. Python 3.9 standard library.
"""
import argparse
import json
import os
import platform
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "plugins" / "the-engine" / "skills" / "studio-manager" / "scripts"
PARTS = ROOT / "plugins" / "the-engine" / "skills" / "studio-manager" / "parts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(ROOT / "tests"))

RESULTS = []


def case(name, ok, detail=None):
    ok = bool(ok)
    RESULTS.append((name, ok))
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok or detail is None else f" -> {detail}"), flush=True)
    return ok


# ---------------------------------------------------------------------------------------------------------------
# the rules, under the Mac's own JavaScript (no page)
# ---------------------------------------------------------------------------------------------------------------
RULES_JS = r"""
var out = [];
function t(name, ok, detail){ out.push([name, !!ok, detail === undefined ? '' : JSON.stringify(detail)]); }
var window = this;
window.DESIGN_LIMITS = LIMITS;
eval(MODEL_SRC);
var M = window.DesignModel, W = 1080, H = 1350;
function F(id, n, x, y, w, h){ return {id: id, n: n, x: x, y: y, w: w, h: h, ox: 0.5, oy: 0.5, zoom: 1}; }
function ST(slides, blocks){ return {slides: slides, bg: '#ffffff', blocks: blocks}; }
var r;
// hers
r = M.clickPhoto(ST(2, [F(1, null, 0, 0, W, H), F(2, 3, W, 0, W, H)]), 1, 9, 0);
t('hers: the selected frame is empty: the photo goes there', !r.why && M.find(r.st, 1).n === 9 && r.st.slides === 2 && r.sel === 1);
r = M.clickPhoto(ST(2, [F(1, 4, 0, 0, W, H), F(2, 3, W, 0, W, H)]), 1, 9, 0);
t('hers: the selected frame holds a photo: it is never replaced; a new slide right after its slide takes the photo',
  !r.why && M.find(r.st, 1).n === 4 && r.st.slides === 3 && M.find(r.st, r.sel).x === W && M.find(r.st, 2).x === 2 * W, r.st);
r = M.clickPhoto(ST(2, [F(1, 4, 0, 0, W, H), F(2, null, W, 0, W, H)]), null, 9, 0);
t('hers: an empty frame on another slide waits; the photo goes on a new slide after the one they are on',
  !r.why && M.find(r.st, 2).n === null && r.st.slides === 3 && M.find(r.st, r.sel).x === W, r.st);
r = M.clickPhoto(ST(2, [F(1, 4, 0, 0, W, H), F(2, null, W, 0, 500, 500), F(3, null, W + 520, 0, 500, 500)]), null, 9, 1);
t('hers: an empty frame on the slide they are on takes it (left to right)', !r.why && M.find(r.st, 2).n === 9 && M.find(r.st, 3).n === null && r.st.slides === 2);
r = M.clickPhoto(ST(2, [F(1, 4, 0, 0, W, H), F(2, null, W, 0, W, H)]), null, 9, null);
t('hers: nothing selected or clicked yet: a new slide at the end', !r.why && r.st.slides === 3 && M.find(r.st, r.sel).x === 2 * W && M.find(r.st, 2).n === null);
// ours: a photo stretched across the slide's right edge
var across = ST(3, [F(1, 4, 0, 0, 2 * W, H), F(2, 5, 2 * W, 0, W, H)]);
r = M.clickPhoto(across, 1, 9, 0);
t('ours: a photo stretched across slides 1 and 2, slide 1 clicked: the new slide goes after the stretch (slide 3), not refused',
  !r.why && r.st.slides === 4 && M.find(r.st, r.sel).x === 2 * W && M.find(r.st, 1).x === 0 && M.find(r.st, 1).w === 2 * W && M.find(r.st, 2).x === 3 * W, r);
var three = ST(4, [F(1, 4, 0, 0, 3 * W, H)]);
r = M.clickPhoto(three, 1, 9, 1);
t('ours: a three-slide stretch with its middle slide clicked: after the stretch (slide 4)', !r.why && r.st.slides === 5 && M.find(r.st, r.sel).x === 3 * W, r);
t('hers, kept: a new slide straight onto a line a photo stretches across is refused (newSlideWith says across)', M.newSlideWith(across, 9, 1).why === 'across');
// scaleBox: hers
var tb = {id: 5, type: 'text', x: 100, y: 200, w: 400, h: 100, size: 80, ls: 0};
r = M.scaleBox(tb, 'br', 40, 10, {size: [8, 600], ls: [-20, 200], minW: 80, maxW: 3240});
t('hers: pulling the bottom-right corner out grows the box and its words evenly; the top-left stays', r.x === 100 && r.y === 200 && r.w > 400 && Math.abs(r.w / 400 - r.size / 80) < 0.01 && Math.abs(r.h / 100 - r.size / 80) < 0.01, r);
r = M.scaleBox(tb, 'tl', -40, -10, {size: [8, 600], ls: [-20, 200], minW: 80, maxW: 3240});
t('hers: pulling the top-left corner out: the bottom-right stays', Math.abs(r.x + r.w - 500) < 0.02 && Math.abs(r.y + r.h - 300) < 0.02 && r.size > 80, r);
// scaleBox: ours, the letter spacing stays inside its limits
var wide = {id: 6, type: 'text', x: 0, y: 0, w: 300, h: 100, size: 40, ls: 40};
r = M.scaleBox(wide, 'br', 3000, 3000, {size: [8, 600], ls: [-20, 200], minW: 80, maxW: 3240});
t('ours: wide letter spacing grown big from a corner stays at most 200', r.ls <= 200 && r.size > 40, r);
r = M.scaleBox(wide, 'br', 3000, 3000, {size: [8, 600], minW: 80, maxW: 3240});
t('ours: and with no limits handed in, the Assistant\'s own [-20, 200] hold', r.ls <= 200, r);
var tight = {id: 7, type: 'text', x: 0, y: 0, w: 300, h: 100, size: 40, ls: -10};
r = M.scaleBox(tight, 'br', 600, 200, {size: [8, 600], ls: [-20, 200], minW: 80, maxW: 3240});
t('ours: tight letter spacing grown stays at least -20', r.ls >= -20 && r.size > 80, r);
JSON.stringify(out);
"""


def check_rules():
    if platform.system() != "Darwin":
        print("SKIP  the rules run under the Mac's own JavaScript (osascript); not a Mac", flush=True)
        return
    import design
    import design_js_model
    f = Path(tempfile.mkdtemp(prefix="v42-designer-", dir="/private/tmp")) / "rules.js"
    f.write_text("var MODEL_SRC = " + json.dumps(design_js_model.DESIGN_MODEL_JS) + ";\nvar LIMITS = "
                 + json.dumps(design.limits_for("carousel")) + ";\n" + RULES_JS, encoding="utf-8")
    r = subprocess.run(["osascript", "-l", "JavaScript", str(f)], capture_output=True, text=True, timeout=120)
    try:
        rows = json.loads(r.stdout)
    except ValueError:
        rows = None
    if case("rules: ran by themselves (no page)", isinstance(rows, list) and len(rows) >= 12, (r.stdout[-300:], r.stderr[-300:])):
        for name, ok, detail in rows:
            case("rules: " + name, ok, detail)


# ---------------------------------------------------------------------------------------------------------------
# the server side: the look of the text used last, kept by the Assistant
# ---------------------------------------------------------------------------------------------------------------
def check_server():
    import design
    home = design.HOME
    f = design.TEXT_STYLE_FILE
    case("server: the look is kept in the Assistant's own folder (a scratch STUDIO_HOME here), beside Yours fonts",
         f.parent == home and f.name == "design-text-style.json" and str(home).startswith("/private/tmp"), str(f))
    case("server: nothing kept yet: no look for either kind", design.load_text_style("carousel") is None and design.load_text_style("stories") is None)
    look = {"font": "Inter", "size": 150, "weight": 700, "italic": False, "upper": True, "al": "left", "ls": 12, "lh": 1.2, "color": "#ff0000", "w": 700}
    code, out = design.save_text_style("carousel", look)
    case("server: a carousel's look is kept", code == 200 and out.get("ok") and design.load_text_style("carousel") == look, (code, out, design.load_text_style("carousel")))
    case("server: ...and only a carousel's: a story's first text is never given it", design.load_text_style("stories") is None)
    t0 = f.stat().st_mtime_ns
    time.sleep(0.02)
    design.save_text_style("carousel", dict(look))
    case("server: the same look again writes nothing", f.stat().st_mtime_ns == t0)
    slook = dict(look, look="box", boxColor="#ffffff", font="Figtree", color="#111111")
    code, _ = design.save_text_style("stories", slook)
    case("server: a story's look keeps its own look and box color", code == 200 and design.load_text_style("stories") == slook and design.load_text_style("carousel") == look)
    code, _ = design.save_text_style("carousel", dict(look, look="box"))
    case("server: a carousel's look drops a story's box look (as a carousel's text does)", code == 200 and "look" not in (design.load_text_style("carousel") or {}))
    design.save_text_style("carousel", look)
    for label, bad in (("letter spacing 300 (over 200)", dict(look, ls=300)), ("letter spacing -30 (under -20)", dict(look, ls=-30)),
                       ("a size of 900", dict(look, size=900)), ("a font name that is not one", dict(look, font="x<script>")),
                       ("words (only a look is kept, never words)", dict(look, text="Hi")), ("a place (never a place)", dict(look, x=10)),
                       ("a color that is not one", dict(look, color="red")), ("not a dict", ["Inter"])):
        code, out = design.save_text_style("carousel", bad)
        case(f"server: refused: {label}; what was kept stays", code == 400 and design.load_text_style("carousel") == look, (code, out))
    code, _ = design.save_text_style("posters", look)
    case("server: refused: a kind that is not one", code == 400)
    case("server: the page is handed it with its fonts (fonts.last), per kind",
         design.fonts_for_page("carousel").get("last") == look and design.fonts_for_page("stories").get("last") == slook)
    f.write_text("{not json", encoding="utf-8")
    case("server: a damaged file reads as nothing kept (never a crash)", design.load_text_style("carousel") is None and design.fonts_for_page("carousel").get("last") is None)
    f.write_text(json.dumps({"carousel": dict(look, ls=999)}), encoding="utf-8")
    case("server: a look changed by hand past the limits is not handed to the page", design.load_text_style("carousel") is None)


# ---------------------------------------------------------------------------------------------------------------
# the page's own source
# ---------------------------------------------------------------------------------------------------------------
def check_source():
    import design_page
    import design_js_core, design_js_designs, design_js_edit, design_js_model, design_js_text, design_js_view
    allsrc = "".join(v for n, v in vars(design_page).items() if n.endswith("_JS") and isinstance(v, str))
    allsrc += "".join(m.__dict__[k] for m in (design_js_core, design_js_designs, design_js_edit, design_js_model, design_js_text, design_js_view)
                      for k in m.__dict__ if k.endswith("_JS") and isinstance(m.__dict__[k], str))
    case("source: nothing in the designer keeps anything in the browser (no localStorage, no sessionStorage)",
         "localStorage" not in allsrc and "sessionStorage" not in allsrc)
    text = design_js_text.DESIGN_TEXT_JS
    case("source: the look of the text used last is sent to the Assistant (POST /design-font with lastStyle and the kind), with the design's own saves",
         "lastStyle: s" in text and "kind: D.STORY ? 'stories' : 'carousel'" in text and "D.on('saved', keepStyle);" in text)
    case("source: a corner pull is handed the letter spacing's limits", "cornerScale: {size: T.RULES.size, ls: T.RULES.ls}" in text
         and "ls: T.cornerScale.ls" in design_js_edit.DESIGN_EDIT_JS)
    edit = design_js_edit.DESIGN_EDIT_JS
    case("source: New slide here is not offered on a line a photo stretches across", "!M.crosses(D.st, kk)) target = {kind: 'newslide', at: kk};" in edit)
    case("source: Cmd+C with words highlighted on the page leaves the browser's copy alone", "if (hs && !hs.isCollapsed && String(hs).length) return false;" in edit)
    case("source: a paste refused for too many text boxes says the text-box line", "WORDS.type.manyTexts(TT.RULES.texts)" in edit)
    case("source: the big view's button puts the photo into the selected frame", "D.putInSelected = putInSelected;" in edit
         and "(D.putInSelected || D.clickPhoto)(n)" in design_js_view.DESIGN_VIEW_JS)
    case("source: the Size slider's small end counts the Blank slide spot", "M.viewLow(room() - SPOT_GAP, (D.st ? D.st.slides : M.RULES.slides[0]) + 1)" in edit)
    case("source: + Blank slide is left out from 1024 to 1279 px", "@media(min-width:1024px) and (max-width:1279px){#blank-slide{display:none}}" in design_js_designs.DESIGN_DESIGNS_CSS
         if hasattr(design_js_designs, "DESIGN_DESIGNS_CSS") else "{#blank-slide{display:none}}" in "".join(v for v in vars(design_js_designs).values() if isinstance(v, str)))
    core = design_js_core.DESIGN_CORE_JS
    for w in ("Swap it for this photo", "New slide here", "Drop it here for a new slide", "+ Blank slide", "Add a blank slide at the end"):
        case(f"source: her words in the core's table: {w}", "'" + w + "'" in core)
    case("source: her tray line, whole", design_page.TRAY_HINT == ("Click a photo to add it: it goes in an empty spot on the slide you're on, or on a new slide right after it. "
                                                                    "Drag it onto a photo to swap them, or onto + Blank slide or the line between two slides for a new slide. "
                                                                    "Click it again to take it out."))
    md = (PARTS / "pages" / "designer.md").read_text(encoding="utf-8")
    case("instructions: designer.md carries no version marker (history stays out of the parts)", "(v42)" not in md and "v42" not in md)
    case("instructions: designer.md says the big view's button puts it into the selected frame, and a tray click adds after a stretched photo",
         "**Put it in the selected frame** when a frame is selected" in md and "after the stretched photo" in md)


# ---------------------------------------------------------------------------------------------------------------
# the real page in a hidden Chrome
# ---------------------------------------------------------------------------------------------------------------
def check_chrome(work, port):
    import chrome_drive as cd
    import design_check as dc
    if not cd.find_chrome():
        print("SKIP  no Chrome on this computer", flush=True)
        return
    target = work / "kit"
    ok, out = dc.make_kit(target, "Adding photos", 14)
    if not case("chrome: the pretend kit was made", ok, out):
        return
    studio = target / "studio"
    env = dict(os.environ, STUDIO_HOME=str(studio))
    kit = "2026-11-01 Adding photos"
    KQ = quote(kit)
    sheet = json.loads((target / "The Assistant" / "Your Content" / kit / ".kit" / "sheet.json").read_text(encoding="utf-8"))["photos"]
    nums = [x["n"] for x in sheet]
    W, H = 1080, 1350
    toks = [0]
    srv = dc.Server(env, port)
    P = srv.start()

    def frame(i, n, x, w=W):
        return {"id": i, "n": n, "x": x, "y": 0, "w": w, "h": H, "ox": 0.5, "oy": 0.5, "zoom": 1}

    def text(i, x, y, **more):
        b = {"id": i, "type": "text", "text": "Their words", "font": "Inter", "size": 96, "weight": 400, "italic": False, "upper": False,
             "al": "center", "ls": 0, "lh": 1.15, "color": "#2a2622", "x": x, "y": y, "w": 820, "h": 110.4}
        b.update(more)
        return b

    def new_design(state, name, kind=None):
        toks[0] += 1
        body = {"kit": kit, "token": f"v42design{toks[0]:04d}", "state": state, "name": name}
        if kind:
            body["kind"] = kind
        code, out = dc.post(P, "/design-new", body)
        assert code == 200 and out.get("ok"), (code, out)
        return out["design"]["id"]

    try:
        with cd.Chrome(work=work / "chrome", size=(1440, 900)) as c:
            def J(expr):
                return json.loads(c.js("JSON.stringify(" + expr + ")"))

            def open_page(did, kind=""):
                c.open(f"http://127.0.0.1:{P}/design.html?kit={KQ}&design={did}" + (f"&kind={kind}" if kind else ""))
                c.wait_for("window.Designer && Designer.saver && Designer.st && Designer.S && document.querySelectorAll('#thumbs .th').length === Designer.S.total", 25,
                           tell="document.body.innerText.slice(0, 300)")

            def st():
                return J("Designer.st")

            def centre(i):
                r = c.rect(f"#strip .blk[data-id='{i}']")
                return (r["cx"], r["cy"])

            def tile(n):
                c.js(f"document.querySelector(\"#thumbs .th[data-n='{n}']\").scrollIntoView({{block: 'center'}})")
                r = c.rect(f"#thumbs .th[data-n='{n}']")
                return (r["cx"], r["cy"])

            def settled():
                try:
                    c.wait_for("Designer.saver && !Designer.saver.busy()", 6)
                except Exception:   # noqa: BLE001
                    pass
                time.sleep(0.9)
                return True

            # ---- hers: + Blank slide and the dashed spot; two quick clicks both go in ----
            D1 = new_design({"slides": 2, "bg": "#ffffff", "blocks": [frame(1, nums[0], 0), frame(2, nums[1], W)]}, "Blank")
            open_page(D1)
            case("hers: + Blank slide is at the top, after + New design", J("Array.prototype.map.call(document.querySelectorAll('#g-new > button'), function(b){ return b.id; })")[:3]
                 == ["add-slides", "new-design", "blank-slide"] and c.text("#blank-slide") == "+ Blank slide")
            c.click("#blank-slide")
            c.wait_for("Designer.st.slides === 3", 3)
            case("hers: + Blank slide adds a blank slide at the end", st()["slides"] == 3 and len(st()["blocks"]) == 2)
            c.js("document.getElementById('stage').scrollLeft = 99999")
            c.click(".endspot")
            c.wait_for("Designer.st.slides === 4", 3)
            case("hers: a click on the dashed Blank slide spot adds one too", st()["slides"] == 4)
            c.key("Meta+Z"); c.key("Meta+Z")
            c.wait_for("Designer.st.slides === 2", 3)
            c.js("document.getElementById('stage').scrollLeft = 0")
            c.click(centre(1))
            c.key("Escape")
            n_a, n_b = nums[5], nums[6]
            pa, pb = tile(n_a), tile(n_b)
            c.click(pa); c.click(pb)
            c.wait_for("Designer.st.slides === 4", 3)
            got = [b["n"] for b in sorted(st()["blocks"], key=lambda b: b["x"])]
            case("hers: two quick clicks both go in, in order, each on a new slide after the slide clicked (first, then right after it)",
                 got == [nums[0], n_a, n_b, nums[1]] or got == [nums[0], n_b, n_a, nums[1]], got)

            # ---- ours: the big view's Put it in the selected frame ----
            D2 = new_design({"slides": 2, "bg": "#ffffff", "blocks": [frame(1, nums[0], 0), frame(2, nums[1], W)]}, "Big view")
            open_page(D2)
            c.wait_for("Designer.S.photos.every(function(p){ return p.have; })", 30)      # every small copy made (what a press before that does is below)
            c.click(centre(2))
            c.double_click(tile(nums[7]))
            c.wait_for("Designer.big && Designer.big.isOpen()", 3)
            case("ours: the big view says Put it in the selected frame with a photo selected", c.text("#view-use") == "Put it in the selected frame", c.text("#view-use"))
            c.click("#view-use")
            c.wait_for(f"DesignModel.find(Designer.st, 2).n === {nums[7]}", 3)
            case("ours: ...and does it: the selected frame now holds that photo, and no slide was added",
                 J("DesignModel.find(Designer.st, 2).n") == nums[7] and st()["slides"] == 2 and len(st()["blocks"]) == 2)

            # ---- ours: a double-click made slowly (its second press after her 230 ms wait: a slow hand, or a busy computer) ----
            # The first click has then already put the photo in; the double-click takes that back before it shows the photo.
            def second_press():
                c.mouse_press(count=2)
                c.mouse_release(count=2)
                c.wait_for("Designer.big && Designer.big.isOpen()", 3)

            D2b = new_design({"slides": 2, "bg": "#ffffff", "blocks": [frame(1, nums[0], 0), frame(2, nums[1], W)]}, "Slow double-click")
            open_page(D2b)
            c.click(centre(2))
            was = st()
            c.click(tile(nums[7]))
            c.wait_for("Designer.st.slides === 3", 3)                 # the first click's wait is over: the photo went in on a slide of its own
            second_press()
            case("ours: a slow double-click on a photo shows it big and leaves the design as it was (no slide added by its first click)",
                 st() == was and J("Designer.sel") == 2 and not J("Designer.canUndo()") and not J("Designer.canRedo()"),
                 (st(), J("Designer.sel"), J("Designer.canUndo()"), J("Designer.canRedo()")))
            c.click("#view-use")
            c.wait_for("Designer.st.blocks.some(function(b){ return b.n === %d; })" % nums[7], 3)
            case("ours: ...and Put it in the selected frame then fills the frame they had selected",
                 J("DesignModel.find(Designer.st, 2).n") == nums[7] and st()["slides"] == 2 and len(st()["blocks"]) == 2, st())
            was = st()
            c.click(tile(nums[0]))
            c.wait_for("DesignModel.find(Designer.st, 1).n == null", 3)     # a photo already in the design: a click takes it out
            second_press()
            case("ours: a slow double-click on a photo already in the design shows it big and does not take it out", st() == was, st())
            c.key("Escape")
            c.wait_for("!Designer.big.isOpen()", 3)
            c.click(tile(nums[9]))
            c.wait_for("Designer.st.slides === 3", 3)
            was = st()
            time.sleep(0.8)                                            # a click of its own, over and done
            c.double_click(tile(nums[9]))
            c.wait_for("Designer.big && Designer.big.isOpen()", 3)
            case("ours: a photo put in by an earlier click stays in when it is double-clicked later", st() == was, st())
            c.key("Escape")
            c.wait_for("!Designer.big.isOpen()", 3)
            c.click(centre(1))
            c.key("Escape")                                            # nothing selected
            was = st()
            c.click(tile(nums[7]))
            c.wait_for("DesignModel.find(Designer.st, 2).n == null", 3)
            second_press()
            case("ours: the same with nothing selected: nothing is selected afterwards, so the big view says Use this photo",
                 st() == was and J("Designer.sel") is None and c.text("#view-use") == "Use this photo", (J("Designer.sel"), c.text("#view-use")))
            c.key("Escape")

            # ---- ours: the button under the big photo does not move when the photo comes (a press just before it was lost) ----
            D2c = new_design({"slides": 2, "bg": "#ffffff", "blocks": [frame(1, nums[0], 0), frame(2, nums[1], W)]}, "Slow picture")
            open_page(D2c)
            c.hold_requests(["*/kit-photo*size=l*"])
            n_slow = nums[12]                                          # its large copy was not on this page yet
            c.click(centre(2))
            c.double_click(tile(n_slow))
            c.wait_for("Designer.big && Designer.big.isOpen()", 3)
            early = c.rect("#view-use")
            came_early = J("document.getElementById('view-img').naturalWidth > 0")
            c.let_go()
            c.wait_for("document.getElementById('view-img').naturalWidth > 0", 10)
            late = c.rect("#view-use")
            case("ours: the big view's button is in its place before the large picture comes, and does not move when it does",
                 not came_early and abs(early["y"] - late["y"]) < 1.5 and abs(early["x"] - late["x"]) < 1.5, (came_early, early, late))
            shape = J("(function(){ var i = document.getElementById('view-img'), r = i.getBoundingClientRect(); return [r.width, r.height, i.naturalWidth, i.naturalHeight, innerWidth, innerHeight]; })()")
            case("ours: the big photo keeps its shape, no larger than its copy, and at most four fifths of the window tall",
                 abs(shape[0] / shape[1] - shape[2] / shape[3]) < 0.01 and shape[0] <= shape[2] + 1 and shape[1] <= shape[5] * 0.8 + 1
                 and (shape[1] >= shape[5] * 0.8 - 2 or shape[0] >= min(shape[2], shape[4] * 0.92, 1400) - 2), shape)
            c.click("#view-use")
            c.wait_for(f"DesignModel.find(Designer.st, 2).n === {n_slow}", 3)

            # ---- ours: a double-click on a photo whose small copy is still being made is not lost ----
            def copy_made(made):
                c.js("Designer.by[%d].have = %s; Designer.emit('photos')" % (nums[10], "true" if made else "false"))

            copy_made(False)
            c.double_click(tile(nums[10]))
            shut = not J("Designer.big.isOpen()")
            copy_made(True)
            case("ours: a double-click on a photo that is not ready yet: it opens big as soon as it is",
                 shut and J("Designer.big.n()") == nums[10], (shut, J("Designer.big.n()")))
            c.key("Escape")
            copy_made(False)
            c.double_click(tile(nums[10]))
            c.click(centre(1))
            copy_made(True)
            case("ours: ...but not when they have pressed something else meanwhile", not J("Designer.big.isOpen()"))

            # ---- ours: a click with a stretched photo, and no New slide here on its line ----
            D3 = new_design({"slides": 3, "bg": "#ffffff", "blocks": [frame(1, nums[0], 0, 2 * W), frame(2, nums[1], 2 * W)]}, "Across")
            open_page(D3)
            c.click(centre(1))
            c.key("Escape")
            c.click(tile(nums[8]))
            c.wait_for("Designer.st.slides === 4", 3)
            new = [b for b in st()["blocks"] if b["n"] == nums[8]]
            case("ours: Across 2 slides, slide 1 clicked, a tray click: the photo goes on a new slide after the stretch (slide 3)",
                 len(new) == 1 and new[0]["x"] == 2 * W and J("DesignModel.find(Designer.st, 1).w") == 2 * W and J("DesignModel.find(Designer.st, 2).x") == 3 * W, new)
            c.key("Meta+Z")
            c.wait_for("Designer.st.slides === 3", 3)
            tp = tile(nums[9])
            sr = c.rect("#strip")
            s = J("Designer.scale")
            seam = (sr["x"] + W * s, sr["y"] + 120 * s)
            c.drag(tp, seam, steps=8, release=False)
            say = c.text(".d-lift .say")
            shown = J("getComputedStyle(document.querySelector('#over .newline')).display")
            c.key("Escape")
            c.mouse_release()
            case("ours: dragged over the line a photo stretches across: no New slide here (the photo under it is offered instead)",
                 say != "New slide here" and shown == "none", (say, shown))
            tp = tile(nums[9])
            sr = c.rect("#strip")
            seam2 = (sr["x"] + 2 * W * s, sr["y"] + 120 * s)
            c.drag(tp, seam2, steps=8, release=False)
            say2 = c.text(".d-lift .say")
            c.mouse_release()
            c.wait_for("Designer.st.slides === 4", 3)
            case("hers: dragged onto a clear line between two slides: New slide here, and a drop makes it",
                 say2 == "New slide here" and [b["x"] for b in st()["blocks"] if b["n"] == nums[9]] == [2 * W], say2)

            # ---- Cmd+C / Cmd+V: hers, and ours with words highlighted ----
            D4 = new_design({"slides": 2, "bg": "#ffffff", "blocks": [frame(1, nums[0], 0), frame(2, nums[1], W)]}, "Copy")
            open_page(D4)
            c.click(centre(1))
            c.key("Meta+C"); c.key("Meta+V")
            c.wait_for("Designer.st.blocks.length === 3", 3)
            pasted = max(st()["blocks"], key=lambda b: b["id"])
            case("hers: Cmd+C then Cmd+V puts a copy on the slide, a little down and to the right", pasted["n"] == nums[0] and pasted["x"] > 0 and pasted["y"] > 0, pasted)
            c.key("Meta+Z")
            c.wait_for("Designer.st.blocks.length === 2", 3)
            case("hers: one Undo takes the paste away", len(st()["blocks"]) == 2)
            # a fresh page (nothing copied yet), a photo selected, words on the page highlighted, Cmd+C
            open_page(D4)
            c.click(centre(2))
            c.js("(function(){ var t = document.getElementById('trayname') || document.querySelector('h1'); var r = document.createRange(); r.selectNodeContents(t); var s = getSelection(); s.removeAllRanges(); s.addRange(r); })()")
            c.key("Meta+C")
            c.js("getSelection().removeAllRanges()")
            c.click(centre(2))
            c.key("Meta+V")
            time.sleep(0.4)
            case("ours: Cmd+C with words highlighted on the page copied nothing of the design (a Cmd+V after pastes nothing)", len(st()["blocks"]) == 2, len(st()["blocks"]))

            # ---- ours: a corner pull on wide letter spacing keeps saving ----
            D5 = new_design({"slides": 2, "bg": "#ffffff", "blocks": [text(1, 200, 500, ls=40, size=60, h=69, w=600, upper=True)]}, "Spacing")
            open_page(D5)
            c.click(centre(1))
            r = c.rect("#over .selbox .h.br")
            grab = J("(function(){ var out = {}; ['tl', 'tr', 'bl', 'br', 'ml', 'mr'].forEach(function(k){ var r = document.querySelector('#over .selbox .h.' + k).getBoundingClientRect(); var e = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); out[k] = e && e.dataset ? e.dataset.h : null; }); return out; })()")
            case("ours: on a one-line text box drawn short, each of its four corners and two side bars can be taken hold of (hers: the bars lay over the corners)",
                 grab == {k: k for k in ("tl", "tr", "bl", "br", "ml", "mr")}, grab)
            c.drag((r["cx"], r["cy"]), (r["cx"] + 900, r["cy"] + 600), steps=6, alt=True)
            settled()
            b = J("DesignModel.find(Designer.st, 1)")
            code, disk = dc.get_json(P, f"/design-state?kit={KQ}&design={D5}")
            dsk = [x for x in ((disk or {}).get("design") or {}).get("state", {}).get("blocks", []) if x.get("id") == 1] if disk else []
            case("ours: a corner pulled far on wide letter spacing: the words grew, the spacing stopped at 200, and it was saved",
                 b["size"] > 60 and b["ls"] <= 200 and dsk and dsk[0]["size"] == b["size"] and c.text("#d-status") != "Not saved", (b, dsk, c.text("#d-status")))

            # ---- ours: the look of the text used last, kept by the Assistant, one per kind ----
            D6 = new_design({"slides": 2, "bg": "#ffffff", "blocks": [frame(1, nums[0], 0), text(2, 150, 400, color="#ff0000", size=150, h=172.5, ls=6)]}, "Red words")
            open_page(D6)
            c.click(centre(2))
            c.key("ArrowRight")          # a change, so the design saves (the look goes with the design's save)
            sf = studio / "design-text-style.json"
            deadline = time.time() + 6
            while time.time() < deadline and not sf.exists():
                time.sleep(0.1)
            kept = json.loads(sf.read_text(encoding="utf-8")) if sf.exists() else {}
            case("ours: the look of the text used last is kept by the Assistant (design-text-style.json), not in the browser",
                 (kept.get("carousel") or {}).get("color") == "#ff0000" and (kept.get("carousel") or {}).get("size") == 150 and "stories" not in kept
                 and J("localStorage.length + sessionStorage.length") == 0, kept)
            srv.stop()
            srv = dc.Server(env, port + 3)       # another port: the browser's storage would be another one
            P = srv.start()
            D7 = new_design({"slides": 2, "bg": "#ffffff", "blocks": [frame(1, nums[0], 0)]}, "No words yet")
            open_page(D7)
            c.click("#add-text")
            c.wait_for("Designer.st.blocks.some(function(b){ return b.type === 'text'; })", 3)
            nt = [b for b in st()["blocks"] if b.get("type") == "text"][0]
            case("ours (her feature): a new design on a page server on another port: + Add text starts with the red, size-150 look used last",
                 nt["color"] == "#ff0000" and nt["size"] == 150 and nt["ls"] == 6 and nt["text"] != "Their words", nt)
            S1 = new_design({"slides": 2, "bg": "#ffffff", "blocks": []}, "Stories", kind="stories")
            open_page(S1, "stories")
            c.click("#add-text")
            c.wait_for("Designer.st.blocks.some(function(b){ return b.type === 'text'; })", 3)
            ns = [b for b in st()["blocks"] if b.get("type") == "text"][0]
            case("ours: a story's first text is never given a carousel's look: it has the Assistant's own story look (its box)",
                 ns["color"] != "#ff0000" and ns["size"] != 150 and ns.get("look") == "box", ns)
            case("chrome: no error on the page", c.page_errors() == [], c.page_errors())
    except Exception as e:   # noqa: BLE001
        case("chrome: the browser part ran to the end", False, f"{e.__class__.__name__}: {str(e)[:300]}")
    finally:
        srv.stop()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--chrome", action="store_true")
    ap.add_argument("--port", type=int, default=9720)
    a = ap.parse_args()
    if any(8790 <= p <= 8799 for p in range(a.port, a.port + 25)):
        raise SystemExit("STOP: that port range reaches one the real pages use.")
    work = Path(tempfile.mkdtemp(prefix="v42-designer-", dir="/private/tmp"))
    os.environ["STUDIO_HOME"] = str(work / "studio")
    os.environ["STUDIO_NO_WINDOWS_FOR_TESTS"] = "1"
    os.environ["STUDIO_IDEAS_POPUP_FOR_TESTS"] = "off"
    (work / "studio").mkdir(parents=True, exist_ok=True)
    check_source()
    check_server()
    check_rules()
    if a.chrome:
        check_chrome(work, a.port)
    bad = [n for n, ok in RESULTS if not ok]
    print(f"\n{len(RESULTS)} cases, {len(RESULTS) - len(bad)} passed, {len(bad)} failed.  Work folder: {work}")
    for n in bad:
        print("  FAILED: " + n)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
