#!/usr/bin/env python3
"""Nicole's v42 on Home's How it works (the ? at the top) and the post kit page's fanned photos.

  * How it works: her new words (step 2 "Add it to your editing queue", step 3 "a post kit or a single post", the
    chat line naming editing your videos and going through your footage); every card one square picture set a little
    high (.wi 1:1 at 50% 22%); step 4 is ONE picture (the fourth tile's, else the feed's first), never the old 3x2
    grid of the feed.
  * ours (v42): a starter photo keeps the point Nicole framed it on (samples.json "framing"): cut square from the
    middle, "05 post kits.jpg" lost her model at the left edge. A kit photo in a card is framed on its faces as the
    tiles are, once the box is open (in a browser, --chrome).
  * the post kit page: the fan of photos beside the name is anchored to the top of the header (top 22px), not set
    in its middle over the buttons; with --chrome, measured at 1280 and 1000 px wide.

Everything runs in the test's own scratch STUDIO_HOME with pretend kits; never the real ~/.studio, never ports
8790 to 8799. The Chrome part needs the Mac's sips (the pretend kits are drawn with it).
"""
import argparse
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
SAMPLES = SCRIPTS.parent / "samples"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(SCRIPTS))
import chrome_drive  # noqa: E402
from chrome_drive import case, group  # noqa: E402


def skip(line):
    print("SKIP: " + line, flush=True)


def cards(box):
    """The four <li> cards of How it works, each as its markup."""
    ol = re.search(r"<ol class='wc'>(.*?)</ol>", box, re.S)
    return re.findall(r"<li>(.*?)</li>", ol.group(1), re.S) if ol else []


def check_words():
    import home
    W = home.WORDS
    case("v42: step 2 is 'Add it to your editing queue'", W["how_2"] == "Add it to your editing queue", W["how_2"])
    case("v42: step 3 names a post kit or a single post",
         W["how_3p"] == "Bring your finished photos and videos into a post kit or a single post. Make the posts yourself, or ask me for ideas and I'll draft them for you.", W["how_3p"])
    case("v42: the chat line names editing your videos and going through your footage",
         W["how_think"].startswith("The chat box is where I do the thinking: ideas for a shoot, drafts, editing your videos, picking your best photos and going through your footage."), W["how_think"])
    css = home.CSS_EXTRA
    case("v42: every card's picture is square and set a little high (.wi 1:1 at 50% 22%)",
         ".wi{display:block;width:100%;aspect-ratio:1/1;object-fit:cover;object-position:50% 22%;" in css)
    case("v42: the old 3x2 feed grid's style is gone", ".wg{" not in css)


def check_box():
    import home
    import samples
    os.environ["STUDIO_SAMPLES_FOR_TESTS"] = str(SAMPLES)       # her starter photos, as a brand-new Assistant sees them
    sm = samples.for_home()
    case("her starter photos are there to try (samples.json with framing)", bool(sm and sm.get("tiles") and sm.get("framing")), sm and list(sm))
    box = home.how_box({"tiles": [], "grid": [], "samples": sm})
    cs = cards(box)
    case("How it works has four cards, each ONE picture (no grid of the feed)", len(cs) == 4 and all(c.count("<img") == 1 and "class='wg'" not in c for c in cs), [c[:90] for c in cs])
    post = next((c for c in cs if "name=05%20post%20kits.jpg" in c), "")
    case("for a brand-new Assistant her '05 post kits.jpg' (1600x763, her model at the left) is one of the cards", bool(post), [c[:90] for c in cs])
    case("OURS (v42): ... framed on her own point (23.85% 100%), not cut square from the middle with her model off the edge",
         "style='object-position:23.85% 100%'" in post, post[:200])
    case("OURS (v42): ... and every starter photo in the cards keeps hers (02 reels.jpg at 27.55% 75.75%)",
         all("object-position:" in c for c in cs) and any("name=02%20reels.jpg" in c and "object-position:27.55% 75.75%" in c for c in cs),
         [re.findall(r"style='[^']*'", c) for c in cs])
    bad = home._her_framing({"framing": {"x.jpg": {"x": "50; background:url(x)", "y": 1}, "y.jpg": {"x": 140, "y": 10}, "z.jpg": {"x": 10}}}, "x.jpg")
    case("OURS (v42): a framing that isn't two numbers from 0 to 100 is passed over (the square's own 50% 22% stays)",
         bad == "" and home._her_framing({"framing": {"y.jpg": {"x": 140, "y": 10}}}, "y.jpg") == ""
         and home._her_framing({"framing": {"z.jpg": {"x": 10}}}, "z.jpg") == "" and home._her_framing(None, "a") == "", bad)
    # a kit photo: the kit and its number ride along for the page's face framing; never a path
    t = {"kit": "2026-11-01 Ha'nnah <b>", "cands": [{"n": 3, "v": "1"}]}
    real = home._photograph
    home._photograph = lambda k, n, rows: True
    try:
        kb = home.how_box({"tiles": [t, t, t], "grid": ["/feed/one.jpg", "/feed/two.jpg"], "samples": None})
    finally:
        home._photograph = real
    kc = cards(kb)
    case("OURS (v42): a kit photo carries its kit and number (escaped) for the face framing",
         "data-kit='2026-11-01 Ha&#x27;nnah &lt;b&gt;' data-n='3'" in (kc[0] if kc else ""), kc[:1])
    case("v42: with three tile photos, step 4 is the feed's first photo, one picture",
         len(kc) == 4 and kc[3].count("<img") == 1 and "src='/feed/one.jpg'" in kc[3], kc[3:] if kc else None)
    nb = home.how_box({"tiles": [], "grid": [], "samples": None})
    case("with nothing at all, the four cards are grey squares", cards(nb) and all("<span class='wi'></span>" in c for c in cards(nb)), cards(nb))


def check_kit_css():
    import kit
    css = kit.HEAD_CSS
    rule = re.search(r"\.kcol\{[^}]*\}", css)
    case("v42: the fan beside the post kit's name is anchored to the top of the header (top 22px), not centered",
         bool(rule) and "top:22px" in rule.group(0) and "top:50%" not in rule.group(0) and "translateY(-50%)" not in rule.group(0), rule and rule.group(0))
    case("v42: on a wide screen the name leaves room for the fan, as the lede does",
         "header.head:has(.kcol) .lede,header.head:has(.kcol) h1{max-width:calc(100% - 320px)}" in css)


HOW = ("(() => [...document.querySelectorAll('#howWrap img.wi[data-kit]')].map(i => ({n: i.dataset.n, faces: i.dataset.faces || '',"
       " pos: i.style.objectPosition, w: i.clientWidth, h: i.clientHeight})))()")


def check_browser(c, w, v28):
    c.cdp("Emulation.setEmulatedMedia", {"features": [{"name": "prefers-reduced-motion", "value": "no-preference"}]})
    c.open(w.url("/home"))
    c.wait_for("!!document.getElementById('howQ') && document.querySelectorAll('#howWrap img.wi[data-kit]').length >= 1", 25)
    c.js("document.getElementById('howQ').click()")
    c.wait_for("!document.getElementById('howWrap').hidden", 10)
    try:
        c.wait_for("[...document.querySelectorAll('#howWrap img.wi[data-kit]')].some(i => i.dataset.faces)", 15)
    except Exception:  # noqa: BLE001
        pass
    imgs = c.js(HOW)
    faced = [i for i in imgs if int(i["n"]) % 2]          # the pretend faces are on the odd-numbered photos
    case("the cards' kit photos are square on screen", imgs and all(abs(i["w"] - i["h"]) <= 1 and i["w"] > 0 for i in imgs), imgs)
    print("  how it works' kit photos:", imgs, flush=True)
    case("OURS (v42): a kit photo with a face is framed on it once the box is open, as the tiles are",
         faced and all(i["faces"] == "1" and i["pos"] and i["pos"] != "50% 22%" for i in faced), imgs)
    case("... and a photo with no face keeps the square's own 50% 22%",
         all(not i["pos"] for i in imgs if not int(i["n"]) % 2), imgs)
    # the post kit page's fan
    out = {}
    for wd in (1280, 1000):
        c.cdp("Emulation.setDeviceMetricsOverride", {"width": wd, "height": 900, "deviceScaleFactor": 1, "mobile": False})
        c.open(w.url("/content/%s/Post%%20kit.html" % quote(v28.B)))
        c.wait_for("!!document.querySelector('header.head') && !!document.querySelector('.kcol') && [...document.querySelectorAll('.kcol img')].every(i => i.complete)", 25)
        time.sleep(0.8)
        out[wd] = c.js("(() => { const k = document.querySelector('.kcol').getBoundingClientRect(), h = document.querySelector('header.head').getBoundingClientRect();"
                       " const btns = [...document.querySelectorAll('header.head button, header.head a')].filter(e => { const b = e.getBoundingClientRect();"
                       " return b.width > 0 && b.left < k.right - 1 && b.right > k.left + 1 && b.top < k.bottom - 1 && b.bottom > k.top + 1; });"
                       " return {top: Math.round(k.top - h.top), mid: Math.round((k.top + k.bottom) / 2 - (h.top + h.bottom) / 2), hh: Math.round(h.height), under: btns.length}; })()")
    c.cdp("Emulation.setDeviceMetricsOverride", {"width": 1280, "height": 1000, "deviceScaleFactor": 1, "mobile": False})
    print("  the fan:", out, flush=True)
    for wd, r in out.items():
        case("v42: at %d px wide the fan sits 22 px from the top of the header, not in its middle, with no button under it" % wd,
             r and r["top"] == 22 and (r["hh"] < 260 or abs(r["mid"]) > 20) and r["under"] == 0, r)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--chrome", action="store_true", help="also the home page's How it works and a post kit page in a hidden Chrome")
    ap.add_argument("--port", type=int, default=9930)
    ap.add_argument("--work")
    a = ap.parse_args()
    if any(p in chrome_drive.NEVER_PORTS or 8790 <= p <= 8799 for p in range(a.port, a.port + 20)):
        print("STOP: that port is one a person's own page server uses")
        return 2
    keep = bool(a.work)
    base = Path(a.work).resolve() if a.work else Path(tempfile.mkdtemp(prefix="v42-home-kit-", dir="/private/tmp" if os.path.isdir("/private/tmp") else None)).resolve()
    work = base / time.strftime("run-%H%M%S")
    work.mkdir(parents=True, exist_ok=True)
    os.environ.update(STUDIO_HOME=str(work / "studio"), STUDIO_NO_WINDOWS_FOR_TESTS="1", STUDIO_IDEAS_POPUP_FOR_TESTS="off", STUDIO_CARD_FOR_TESTS="none")
    w = None
    try:
        import home
        case("the test's own scratch home, never the real one", Path(home.HOME) == work / "studio" and str(Path.home() / ".studio") != str(home.HOME))
        group("How it works: her words and the square pictures", check_words)
        group("How it works: the four cards", check_box)
        group("the post kit page's fan", check_kit_css)
        if not a.chrome:
            skip("the pages in a browser: not asked for (--chrome)")
        elif os.name == "nt" or not shutil.which("sips") or not chrome_drive.find_chrome():
            skip("the pages in a browser: the pretend kits are drawn with the Mac's own sips, and Chrome is needed")
        else:
            import home_v28_check as v28
            import home_v30_check as v30
            w = v28.World(work / "w", a.port)
            (work / "no-samples").mkdir(exist_ok=True)
            w.env.update(STUDIO_NO_WINDOWS_FOR_TESTS="1", STUDIO_CARD_FOR_TESTS="none", STUDIO_IDEAS_POPUP_FOR_TESTS="off",
                         STUDIO_SAMPLES_FOR_TESTS=str(work / "no-samples"), PHOTO_WORDS_PRETEND="none")
            os.environ.update(STUDIO_HOME=str(w.home), STUDIO_TODAY=v28.TODAY, FACES_PRETEND=str(w.pretend), STUDIO_SAMPLES_FOR_TESTS=str(work / "no-samples"))
            w.build()
            for k in (v28.A, v28.B):
                w.previews(k)
            v30.pretend_faces(w)
            w.start()
            case("the page server is this test's own (port %d)" % w.port, a.port <= w.port < a.port + 20)
            with chrome_drive.Chrome(work=str(work), size=(1440, 900)) as c:
                group("the pages in a browser", check_browser, c, w, v28)
    finally:
        if w:
            w.stop()
        chrome_drive.stop_all()
        if not keep:
            shutil.rmtree(str(base), ignore_errors=True)
    res = chrome_drive._results
    bad = [n for n, ok in res if not ok]
    print("\n%d cases, %d passed, %d failed" % (len(res), len(res) - len(bad), len(bad)))
    for n in bad:
        print("  failed: " + n)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
