#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""
import html
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import this_computer
import arrange_page
import brand
import look
from design_js_brand import DESIGN_BRAND_CSS, DESIGN_BRAND_JS
from design_js_core import DESIGN_CORE_JS
from design_js_crop import DESIGN_CROP_CSS, DESIGN_CROP_JS
from design_js_ask import DESIGN_ASK_CSS, DESIGN_ASK_JS, DESIGN_LIKES_CSS, DESIGN_LIKES_JS
from design_js_designs import DESIGN_DESIGNS_CSS, DESIGN_DESIGNS_JS
from design_js_edit import DESIGN_EDIT_JS
from design_js_model import DESIGN_MODEL_JS
from design_js_paint import DESIGN_PAINT_JS
from design_js_plan import DESIGN_PLAN_JS
from design_js_save import DESIGN_SAVE_CSS, DESIGN_SAVE_JS
from design_js_text import DESIGN_TEXT_CSS, DESIGN_TEXT_JS
from design_js_type import DESIGN_TYPE_JS
from design_js_view import DESIGN_VIEW_CSS, DESIGN_VIEW_JS

DESIGN_CSS = """
:root{--sel:#2f7cf6;--wide:1320px;--row:34px}
html{scrollbar-gutter:stable}
html.d-locked{overflow:hidden}
body.designer .bar,body.designer .head{max-width:var(--wide)}
body.designer .bar{min-height:40px;padding:4px 0}
body.designer .bar .homelink{padding:5px 12px 5px 10px}
body.designer .head{padding:6px 0 4px;grid-template-columns:auto 1fr;column-gap:10px;row-gap:1px;align-items:baseline}
body.designer .head .eyebrow{grid-column:1}
body.designer h1{grid-column:2;font-size:19px}
body.designer .lede,body.designer .topline{grid-column:1/-1}
body.designer .lede{font-size:13.5px;line-height:1.4}
body.designer .topline{margin-top:6px}
.d-tools,.selbar,.stage,.tray{flex:none;width:100%;max-width:var(--wide);margin-left:auto;margin-right:auto}
.d-tools{display:flex;flex-wrap:wrap;gap:4px;align-items:stretch;margin-bottom:4px}
.group{position:relative;display:flex;flex-wrap:wrap;gap:4px;align-items:center;min-height:var(--row);background:var(--panel);border:1px solid var(--line);border-radius:9px;padding:3px 7px}
.group .lbl{color:var(--soft);font-size:12.5px;margin-right:1px;white-space:nowrap}
.group b{font-weight:600}
#slides-count{display:inline-block;min-width:2ch;text-align:center;font-variant-numeric:tabular-nums}
.tb{font:600 13px/1.2 var(--sans);border:1px solid var(--line);background:var(--chip);color:var(--ink);border-radius:8px;padding:4px 8px;cursor:pointer;white-space:nowrap}
.tb:hover{border-color:var(--soft)}
.tb:disabled{opacity:.4;cursor:default}
.tb:disabled:hover{border-color:var(--line)}
.tb.main{background:var(--accent);border-color:var(--accent);color:#fff}
.tb.on{background:var(--sel);border-color:var(--sel);color:#fff}
@media(pointer:coarse){.tb{padding:9px 12px}}
.sw{width:22px;height:22px;border-radius:50%;padding:0;border:2px solid var(--line);cursor:pointer}
.sw.on{border-color:var(--sel)}
.group input[type=color]{width:26px;height:26px;border:0;padding:0;background:none;cursor:pointer}
.group input[type=range]{width:96px;margin:0}
#view-size{width:90px}
.hint{color:var(--soft);font-size:12.5px;margin:0}
label.hint{display:inline-flex;align-items:center;gap:5px;cursor:pointer;white-space:nowrap}
.gline{font-size:13px;color:var(--accent-d)}
.gline:empty{display:none}
.gline .tb{padding:2px 8px;font-size:12.5px}
.dname{font:600 14.5px/1.3 var(--sans);overflow-wrap:anywhere}
.savestate{display:inline-block;width:86px;font-size:12.5px;color:var(--soft);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;vertical-align:middle}
.savestate.bad{color:var(--accent-d)}
#toolline{margin:0 0 5px}
.selbar{display:flex;flex-direction:column;gap:4px;margin-bottom:6px}
.selcap{display:flex;flex-wrap:wrap;align-items:center;gap:4px 10px;min-height:24px;font-size:12.5px;color:var(--soft)}
.selcap #selhint{flex:1 1 0%;min-width:0}
.selcap .gline{flex:0 1 auto;min-width:0;max-width:100%}
.selcap #fill-holes{flex:none;margin-left:auto}
.selrows{display:flex;flex-wrap:wrap;gap:4px;align-items:stretch}
.selbar.off .selrows{display:none}
.selbar.off .selcap{flex:1 1 auto;justify-content:center;border:1px solid var(--line);border-radius:10px;padding:6px 12px}
.selbar.off .selcap #selhint{text-align:center}
@media(max-width:767px){.selcap #fill-holes{margin-left:0}.selcap #selhint{flex-basis:auto}}
@media(min-width:768px){
.selbar{min-height:calc(var(--row) * 4 + 40px)}
#g-brand{flex:1 1 0;max-width:max-content}
.selrows #sel-color{flex:1 1 0;max-width:max-content}
.selrows #sel-color{flex-wrap:nowrap}
.selbar:not(.off) .selcap{flex-wrap:nowrap;height:24px}
.selbar:not(.off) .selcap #selhint,.selbar:not(.off) .selcap .gline{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
}
@media(min-width:1024px){
.selbar{min-height:calc(var(--row) * 3 + 36px)}
}
@media(min-width:1024px) and (max-width:1179px){#g-design>.lbl{display:none}}
@media(min-width:1024px) and (max-width:1179px){#g-view>.lbl{display:none}#view-size{width:44px}}
@media(min-width:1024px) and (max-width:1179px){#g-logo>.lbl{display:none}#g-logo .lg-sw img{height:16px}#g-logo .lg-sw{min-width:20px;max-width:44px}#tools-main .group{padding:3px 4px}#brand-row .hint,#logo-row .hint{white-space:nowrap}}
@media(max-width:1179px){.d-tools{gap:3px}.group{padding:3px 5px}.group .dz-name{width:180px}.group .tb.dz-strong{max-width:180px}.group .tx-words{width:180px}.group .fp-btn{min-width:140px;max-width:170px}.group input[type=range]{width:68px}#view-size{width:64px}.tb{padding:4px 6px}.sw{width:20px;height:20px}#g-brand .bc-row{gap:4px}#g-brand .bc-sw{width:20px;height:20px}}
@media(min-width:1024px) and (max-width:1179px){#view-size{width:44px}}

.stage{position:sticky;top:0;z-index:20;background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:24px 18px 16px;overflow-x:auto;overflow-y:hidden;overscroll-behavior-x:contain;box-shadow:0 -6px 0 0 var(--bg),var(--shadow),0 12px 20px -16px rgba(31,36,48,.45)}
.stripwrap{position:relative;display:inline-block;vertical-align:top}
.labels{position:absolute;left:0;top:-22px;height:20px;width:100%;pointer-events:none}
.labels .lab{position:absolute;top:0;font-size:12px;color:var(--soft);transform:translateX(-50%);white-space:nowrap;display:inline-flex;align-items:center;gap:5px}
.labels span.slab{pointer-events:auto;cursor:grab;padding:1px 6px;border-radius:8px}
.labels span.slab::before{content:'⠿' / '';opacity:.55;font-size:11px;margin-right:4px}
.labels span.slab:hover{background:var(--chip);color:var(--ink)}
.labels span.slab.dragging{background:var(--accent);color:#fff;cursor:grabbing}
.labels .labx,.labels .labp{pointer-events:auto;position:relative;border:0;background:var(--chip);color:var(--ink);width:17px;height:17px;border-radius:50%;font:700 12px/1 var(--sans);cursor:pointer;padding:0;display:grid;place-items:center}
.labels .labx::after,.labels .labp::after{content:'';position:absolute;top:-5px;right:-5px;bottom:-5px;left:-5px}
.labels .labx:hover,.labels .labp:hover{background:var(--accent);color:#fff}
.labels .labx[hidden]{display:none}
.labels .labx:focus-visible,.labels .labp:focus-visible{outline:2px solid var(--sel);outline-offset:1px}
.strip.grab{cursor:grab}
.over.moveover{z-index:8400;overflow:visible}
.divider{position:absolute;width:2px;margin-left:-1px;background:var(--ink);border-radius:2px;pointer-events:none;box-shadow:0 0 0 2px rgba(255,255,255,.8)}
.divider.here{width:4px;margin-left:-2px;background:var(--accent)}
.slidecard{position:absolute;pointer-events:none;box-shadow:0 0 0 3px var(--accent),0 14px 30px -6px rgba(0,0,0,.5)}
body.d-sliding,body.d-sliding *{cursor:grabbing!important}
body.d-sliding .blk,body.d-sliding .safe,body.d-sliding .lab{transition:transform .18s ease-out}
body.d-sliding .held{transition:none}
body.d-sliding .labels{z-index:8450}body.d-sliding .lab.held{z-index:2}
body.d-sliding .seam,body.d-sliding .selbox{display:none}
.pick{position:absolute;top:0;bottom:0;box-sizing:border-box;border:3px solid #D9603A;pointer-events:none;z-index:9100}
.labels .lab.on span.slab{background:#D9603A;color:#fff}
body.d-sliding .pick,body.d-lifting .pick{display:none}
body.d-sliding .labx,body.d-sliding .labp{visibility:hidden}
@media(prefers-reduced-motion:reduce){body.d-sliding .blk,body.d-sliding .safe,body.d-sliding .lab{transition:none}}
.multibar{position:sticky;left:0;display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:-10px 0 26px;padding:8px 10px;border-radius:10px;background:#fbeee8;border:1px solid #f0cdbf}
.multibar b{color:var(--accent);font-size:13px;font-weight:600;margin-right:4px}
.multibar .hint{margin:0}
.multibar .gline{min-width:0}
.blk.many{outline:2px solid var(--sel);outline-offset:-2px}
.strip{position:relative;overflow:hidden;touch-action:none;user-select:none;-webkit-user-select:none;box-shadow:0 0 0 1px var(--line)}
.over{position:absolute;top:0;right:0;bottom:0;left:0;pointer-events:none;z-index:5}
.seam{position:absolute;top:0;bottom:0;width:0;border-left:1.5px dashed rgba(47,124,246,.75);pointer-events:none;z-index:9000}
.blk{position:absolute;overflow:hidden;cursor:move;background:var(--line)}
.blk img{position:absolute;max-width:none;pointer-events:none;-webkit-user-drag:none;user-select:none}
.blk.hole{background:repeating-linear-gradient(45deg,rgba(100,107,120,.16) 0 10px,rgba(100,107,120,.26) 10px 20px);box-shadow:inset 0 0 0 1.5px rgba(100,107,120,.55);display:flex;align-items:center;justify-content:center;text-align:center;color:#4B5160;font-weight:600}
.blk .drop{background:rgba(255,253,249,.85);border-radius:6px;padding:2px 6px;pointer-events:none}
.blk .cant{position:absolute;top:0;right:0;bottom:0;left:0;display:grid;place-items:center;padding:6px;text-align:center;font-size:11.5px;line-height:1.3;color:var(--ink);pointer-events:none}
.blk .bd{position:absolute;top:0;right:0;bottom:0;left:0;pointer-events:none}
.blk.adj{cursor:grab}
.blk.droptarget{outline:3px solid var(--accent);outline-offset:-3px}
.blk.droptarget{z-index:8000!important;outline:4px solid var(--accent);outline-offset:-4px;box-shadow:0 0 0 3000px rgba(22,22,26,.45)}
.blk .dropprev{position:absolute;left:0;top:0;width:100%;height:100%;object-fit:cover;opacity:.92;pointer-events:none;z-index:2}
.d-lift.seethru .pic{opacity:.25}
.newline{position:absolute;top:0;bottom:0;width:6px;margin-left:-3px;background:var(--accent);border-radius:3px;pointer-events:none;display:none;z-index:9600;box-shadow:0 0 0 4px rgba(212,100,63,.25)}
.newline::after{content:'+';position:absolute;top:22px;left:50%;transform:translate(-50%,-50%);width:26px;height:26px;border-radius:50%;background:var(--accent);color:#fff;font:700 20px/26px var(--sans);text-align:center}
.endspot{position:absolute;top:0;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:6px;border:2px dashed #C9C2B6;border-radius:4px;background:rgba(255,255,255,.5);color:var(--soft);font:700 13px/1.2 var(--sans);text-align:center;cursor:pointer;box-sizing:border-box;padding:8px}
.endspot i{font-style:normal;font-size:28px;line-height:1;color:var(--accent)}
.endspot:hover,.endspot:focus-visible{border-color:var(--accent);color:var(--ink)}
.endspot.hot{border:3px solid var(--accent);background:rgba(212,100,63,.14);color:var(--ink)}
.endspot[disabled]{opacity:.5;cursor:default}
.d-toast{position:fixed;left:50%;bottom:70px;transform:translateX(-50%);background:#16161A;color:#fff;font:600 13px/1 var(--sans);padding:10px 14px;border-radius:999px;opacity:0;transition:opacity .2s;pointer-events:none;z-index:99999}
.d-toast.on{opacity:1}
.blk.other{background:transparent;outline:1.5px dashed rgba(100,107,120,.7);outline-offset:-1px;color:var(--ink);white-space:pre-wrap;text-align:center;line-height:1.15}
.selbox{position:absolute;display:none;pointer-events:none}
.selbox.on{display:block}
.selbox .ring{position:absolute;top:0;right:0;bottom:0;left:0;outline:2px solid var(--sel);pointer-events:none}
.selbox.adj .ring{outline:2px dashed #f0a020}
.h.out{display:none}
.h{position:absolute;width:14px;height:14px;background:#fff;border:2px solid var(--sel);border-radius:3px;pointer-events:auto;touch-action:none}
.h::after{content:'';position:absolute;top:-6px;right:-6px;bottom:-6px;left:-6px}
.h.tl{left:-7px;top:-7px;cursor:nwse-resize}.h.br{right:-7px;bottom:-7px;cursor:nwse-resize}
.h.tr{right:-7px;top:-7px;cursor:nesw-resize}.h.bl{left:-7px;bottom:-7px;cursor:nesw-resize}
.selbox.adj .h,.selbox.fixed .h{display:none}
.guide{position:absolute;background:#f0508c;pointer-events:none}
.over.midover{z-index:9500}
.guide.mid{background:#1f8fff}
.guide.mid-v{width:2px;margin-left:-1px}
.guide.mid-h{height:2px;margin-top:-1px}
.midtag{position:absolute;z-index:3;pointer-events:none;background:#1f8fff;color:#fff;font:600 11px/1 var(--sans);padding:4px 7px;border-radius:999px;white-space:nowrap;transform:translate(-50%,-50%)}
.slidemark{position:absolute;top:0;bottom:0;display:none;outline:3px solid var(--accent);outline-offset:-3px;background:rgba(212,100,63,.14);pointer-events:none}
.d-note{margin:0 0 8px;font-size:13.5px;color:var(--accent-d);display:flex;flex-wrap:wrap;gap:8px;align-items:center;overflow-wrap:anywhere}
.d-note.quiet{color:var(--soft)}
.blk:focus-visible{outline:3px solid var(--accent);outline-offset:-3px}

.tray{flex:1 0 auto;margin-top:14px;padding-bottom:28px}
.trayhead{display:flex;flex-wrap:wrap;align-items:baseline;gap:2px 12px;margin:0 0 2px}
.tray h2{margin:0;font:600 16px/1.3 var(--sans)}
.tray .prep{font-size:13.5px;color:var(--soft)}
.tray .hint{margin:0 0 10px}
.thumbs{display:grid;grid-template-columns:repeat(auto-fill,minmax(78px,1fr));gap:8px;align-items:start}
@media(max-width:520px){.thumbs{grid-template-columns:repeat(auto-fill,minmax(68px,1fr));gap:6px}}
.th{position:relative;aspect-ratio:2/3;border-radius:8px;overflow:hidden;cursor:grab;background:var(--line);touch-action:pan-y;user-select:none;-webkit-user-select:none;outline:0}
.th.wide{aspect-ratio:3/2;grid-column:span 2}
.th img{position:absolute;top:0;left:0;display:block;width:100%;height:100%;object-fit:cover;pointer-events:none;-webkit-user-drag:none;user-select:none;transition:opacity .15s}
.th .num{position:absolute;top:4px;left:4px;padding:0 5px;border-radius:5px;background:rgba(20,22,30,.72);color:#fff;font:400 11.5px/1.5 var(--sans);pointer-events:none}
.th .tick{position:absolute;right:5px;bottom:5px;width:20px;height:20px;border-radius:50%;background:var(--accent);color:#fff;font:600 12px/20px var(--sans);text-align:center;pointer-events:none;display:none}
.th.used .tick{display:block}
.th.used img{opacity:.6}
.th .cant{position:absolute;top:0;right:0;bottom:0;left:0;display:none;place-items:center;padding:22px 5px 5px;text-align:center;font-size:11px;line-height:1.3;color:var(--ink);pointer-events:none}
.th.cantread .cant{display:grid}
.th.dragging{opacity:.35}
.th:focus-visible{outline:3px solid var(--accent);outline-offset:-3px}

body.d-dragging,body.d-dragging *{user-select:none!important;-webkit-user-select:none!important}
.d-lift{position:fixed;left:0;top:0;z-index:9999;pointer-events:none;will-change:transform;transform-origin:0 0}
.d-lift .pic{width:100%;height:100%;border-radius:8px;overflow:hidden;background:var(--line);box-shadow:0 0 0 3px #fff,0 18px 36px -12px rgba(0,0,0,.5)}
.d-lift .pic img{display:block;width:100%;height:100%;object-fit:cover}
.d-lift .say{position:absolute;left:50%;top:100%;transform:translateX(-50%);margin-top:8px;white-space:nowrap;background:var(--ink);color:#fff;font:600 12.5px/1 var(--sans);padding:6px 10px;border-radius:8px;display:none}
.d-lift .say.on{display:block}
.stage::-webkit-scrollbar{height:10px}.stage::-webkit-scrollbar-track{background:transparent}.stage::-webkit-scrollbar-thumb{background:#C9C3B8;border-radius:5px}
.kindnav{display:inline-flex;gap:4px;margin-left:8px;vertical-align:middle}
.kindnav a{font:600 12.5px/1.2 var(--sans);text-decoration:none;color:var(--ink);border:1px solid var(--line);border-radius:999px;padding:3px 11px;letter-spacing:0;text-transform:none}
.kindnav a.on{background:var(--ink);color:var(--panel);border-color:var(--ink)}
.bar .kitlink .arr{margin-right:.35em}
.seam.story{border-left:3px solid var(--panel)}
.safe{position:absolute;left:0;background:rgba(220,60,60,.10);border-color:rgba(220,60,60,.55);border-style:dashed;border-width:0;pointer-events:none;z-index:9001;display:flex;align-items:center;justify-content:center;color:rgba(160,40,40,.85);font-weight:600;overflow:hidden;white-space:nowrap}
.blk.words .bx2{position:absolute;pointer-events:none}
.st-only-line{font-size:12.5px;color:var(--soft)}
"""

DESIGN_START_JS = r"""
window.Designer.start();
"""

SCRIPTS = [
    ("DESIGN_MODEL_JS", DESIGN_MODEL_JS),
    ("DESIGN_CORE_JS", DESIGN_CORE_JS),
    ("DESIGN_EDIT_JS", DESIGN_EDIT_JS),
    ("DESIGN_TYPE_JS", DESIGN_TYPE_JS),
    ("DESIGN_TEXT_JS", DESIGN_TEXT_JS),
    ("DESIGN_BRAND_JS", DESIGN_BRAND_JS),
    ("DESIGN_PLAN_JS", DESIGN_PLAN_JS),
    ("DESIGN_PAINT_JS", DESIGN_PAINT_JS),
    ("DESIGN_DESIGNS_JS", DESIGN_DESIGNS_JS),
    ("DESIGN_SAVE_JS", DESIGN_SAVE_JS),
    ("DESIGN_ASK_JS", DESIGN_ASK_JS),
    ("DESIGN_LIKES_JS", DESIGN_LIKES_JS),
    ("DESIGN_CROP_JS", DESIGN_CROP_JS),
    ("DESIGN_VIEW_JS", DESIGN_VIEW_JS),
]

PART_CSS = DESIGN_TEXT_CSS + DESIGN_BRAND_CSS + DESIGN_DESIGNS_CSS + DESIGN_SAVE_CSS + DESIGN_ASK_CSS + DESIGN_LIKES_CSS + DESIGN_CROP_CSS + DESIGN_VIEW_CSS

SWATCHES = (("White", "#ffffff"), ("Cream", "#f4efe6"), ("Sand", "#e9e1d6"), ("Black", "#111111"))

LEDE = ("Each box is one Instagram slide. A photo can stretch across slides, so they join up when people swipe. "
        "One slide on its own is a single post.")
TRAY_HINT = ("Click a photo to add it: it goes in an empty spot on the slide you're on, or on a new slide right after it. "
             "Drag it onto a photo to swap them, or onto + Blank slide or the line between two slides for a new slide. "
             "Click it again to take it out.")
SNAP_TITLE = ("Photos line up with the slides and with each other as you drag. "
              + ("Hold Alt while you drag to turn it off for a moment." if this_computer.WINDOWS
                 else "Hold Option (Alt on a PC) while you drag to turn it off for a moment."))
PREVIEW = "Preview swipe"
GRID_CROP = "Profile grid crop"
REDO = "Redo"
VIEW = "Size"
VIEW_LABEL = "How big the slides look"
SAVE_SLIDES = "Save slides"
SAVE_ANYWAY = "Save anyway"
GO_BACK = "Go back"
OPEN_CAROUSEL = "Open folder"
SAVE_ONE = "Save just one slide"
SAVE_ONE_TITLE = "Save only the slide you clicked"


STORY_TITLE = "Stories designer"
STORY_TAB = "Stories Designer"
STORY_LEDE = ("Each box is one Instagram story (9:16). Behind the scenes, a sneak peek, a few favorites: make them here "
              "instead of on your phone. The red bands show where Instagram's own buttons sit, so keep your words out of them. "
              "Untick Show Instagram's guides to hide them.")
STORY_PREVIEW = "Preview"
STORY_BANDS = "Show Instagram's guides"
ASK_BUTTON = "Let the Assistant choose the photos"
ASK_HEAD = "Optional: tell the Assistant if you want something specific."
ASK_SUB = "Not sure what you want? Leave this blank, and the Assistant picks a good mix of photos from this shoot for your stories."
ASK_HOW = "You can be as specific as you want. For example, let's say you shot a wedding. You could say:"
ASK_EXAMPLES = [
    "Make {what} of this whole wedding day, from start to finish. Choose photos that make it feel dynamic, and as loving and emotional as it was.",
    "Create {what} with only detail shots, like the rings, the shoes and the flowers.",
    "Make {what} using only the portraits of the couple after the ceremony."]


def ask_examples(story, single):
    if single:
        return "</label>"
    return ("<span class='ask-ex'>" + html.escape(ASK_HOW) + "</span><span class='ask-exs'>"
            + "".join("<span>\u201c" + html.escape(x.replace("{what}", "stories" if story else "a carousel")) + "\u201d</span>"
                      for x in ASK_EXAMPLES) + "</span></label>")


ASK_PLACE = "Type what you want here, or leave it blank. This part is entirely optional."
ASK_THEN = "Then copy this into the chat, and the Assistant fills in your stories:"
ASK_LINE = "Pick my story photos"
ASK_COPY = "Copy"
ASK_OK = "OK"
ASK_EDIT = "Edit"
ASK_CHECK = ("<svg id='ask-check' viewBox='0 0 16 16' width='15' height='15' role='img' aria-label='Saved'>"
             "<path d='M3 8.5l3.2 3.2L13 4.8' fill='none' stroke='#2F7D4F' stroke-width='2.2' stroke-linecap='round' stroke-linejoin='round'/></svg>")
ASK_MAX = 600
ASK_SUB_CAROUSEL = "Not sure what you want? Leave this blank, and the Assistant picks a good mix of photos from this shoot and puts them in an order that flows."
ASK_PLACE_CAROUSEL = "Type what you want here, or leave it blank. This part is entirely optional."
ASK_THEN_CAROUSEL = "Then copy this into the chat, and the Assistant fills in your slides:"
ASK_LINE_CAROUSEL = "Pick my carousel photos"
SAVE_STORIES = "Save stories"
LIKES_Q = "Do you like the photos and layouts I picked?"
LIKES_Q_STORIES = "Do you like the photos I picked for your stories?"
LIKES_SAY = "If not, tell me why. I'll learn your style and get closer every time."
LIKES_PLACE = "For example: \u201cI'd open on the smiley face close up.\u201d or \u201cKeep the brighter, yellow ones together in this one.\u201d"
LIKES_PLACE_STORIES = "For example: \u201cStart with the drawing, then the beach.\u201d"
LIKES_LINE = "Here's what I'd change about my {shoot} carousel"
LIKES_LINE_STORIES = "Here's what I'd change about my {shoot} stories"
OPEN_STORIES = "Open folder"
ADD_PHOTOS = "+ Add photos"
ADD_PHOTOS_TITLE = "Opens this shoot's Photos folder in {app}"
ADD_PHOTOS_TITLE_SINGLE = "Opens a box where you choose more photos for this post"
OUR_WORDS = {
    "ask_sub_single": "Not sure what you want? Leave this blank, and the Assistant looks through your whole library, picks a good mix of photos and puts them in an order that flows.",
    "ask_sub_single_story": "Not sure what you want? Leave this blank, and the Assistant looks through your whole library and picks a good mix of photos for your stories.",
    "ask_line_lib_note": "Pick from my library: {note}",
    "ask_line_lib_plain": "Pick from my library for {name}",
}
ADD_PHOTOS_OPENING = "Opening your Photos folder in {app}..."
ADD_PHOTOS_OPEN = "Your Photos folder is open in {app}. Drag your finished photos in, and they show up here at the end."
ADD_PHOTOS_CANT = "Could not open the folder. Is the photo drive plugged in?"
KIT_BACK = "Back to the post kit"
KIND_NAV = (("carousel", "Carousel"), ("stories", "Stories"))
CRUMB_CAROUSEL = "Carousel"
CRUMB_STORIES = "Stories"


def _story(s):
    import design
    return design.story_words(s)


def plain_page(words):
    return arrange_page.plain_page(words)


CRUMBS_CSS = ":root{--coral-2:" + look.COLOR["coral-2"] + "}" + look.CRUMBS


def _shell(title, body_attrs, inner, scripts="", crumbs=""):
    back = arrange_page.BACK_HOME.replace("<a class='homelink'", "<a class='homelink' hidden", 1) if crumbs else arrange_page.BACK_HOME
    return ("<!doctype html><html lang='en'><head><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width,initial-scale=1'>"
            "<title>" + html.escape(title) + "</title><style>" + look.font_css() + look.SEARCH_MAG + arrange_page.CSS + CRUMBS_CSS + DESIGN_CSS + PART_CSS + "</style></head>"
            "<body class='designer'" + body_attrs + ">"
            "<div class='wrap'><div class='bar'>" + back + crumbs + brand.bar()
            + inner + scripts + "</body></html>")


def vault_part():
    import design_js_vault
    words = json.dumps(design_js_vault.vault_words(), ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    return ("<style>" + design_js_vault.DESIGN_VAULT_CSS + "</style><script>window.DESIGN_VAULT_WORDS=" + words + ";</script>"
            "<script>" + design_js_vault.vault_js() + "</script>")


def _standing(kit_name):
    try:
        import single_posts
        return single_posts.is_standing_name(kit_name)
    except (Exception, SystemExit):
        return False


def single_part():
    import new_kit_box_js
    return ("<style>body[data-single] #designs-btn,body[data-single] #dup-design,body[data-single] #new-set,"
            "body[data-single] #kindnav,body[data-single]:not([data-kind='stories']) #new-design{display:none!important}</style>"
            "<script>" + new_kit_box_js.script().replace("</script", "<\\/script") + "</script>")


def _library_part(kit_name, kind):
    try:
        import library_page
        return library_page.section_html(kit_name, "photos", "stories" if kind == "stories" else "carousel") or ""
    except (Exception, SystemExit):
        return ""


def _idea_banner(kit_name, idea):
    if not idea:
        return ""
    try:
        import ideas_page
        got = ideas_page.reel_parts(kit_name, idea)
    except (Exception, SystemExit):
        got = None
    if not got:
        return ""
    return "<style>" + got[1] + "</style>" + got[0]


def page_html(kit_name, kind="carousel", vault=False, idea=None):
    import design
    from urllib.parse import quote
    story = kind == design.STORIES
    single = _standing(kit_name)
    attrs = " data-kit='" + html.escape(kit_name, quote=True) + "'" + (" data-kind='stories'" if story else "") + (" data-single='1'" if single else "")
    U = _story if story else (lambda x: x)
    title = STORY_TITLE if story else "Carousel designer"
    lede = STORY_LEDE if story else LEDE
    nav = "".join("<a href='/design.html?kit=" + html.escape(quote(kit_name), quote=True) + ("&amp;kind=stories" if k == "stories" else "")
                  + "'" + (" class='on' aria-current='page'" if (k == "stories") == story else "") + ">" + html.escape(w) + "</a>"
                  for k, w in KIND_NAV)
    swatches = "".join(
        "<button class='sw' type='button' data-c='" + c + "' style='background:" + c + "' aria-label='" + name + "' title='" + name + "'></button>"
        for name, c in SWATCHES)
    inner = (
        "<a class='kitlink' id='kitlink' hidden><span class='arr' aria-hidden='true'>&larr;</span>" + html.escape(KIT_BACK) + "</a></div>"
        "<header class='head'><span class='eyebrow'>" + html.escape(title) + "</span><h1 id='title'></h1>"
        "<p class='lede'>" + html.escape(lede) + "</p>"
        "<p class='topline' id='l-reach' hidden></p><p class='topline' id='l-missing' hidden></p><p class='topline' id='l-dropped' hidden></p>"
        "</header>" + _idea_banner(kit_name, idea) +
        "<div class='d-tools' id='tools-designs'>"
        "<div class='group' id='g-design'><span class='lbl'>Design</span><b class='dname' id='d-name'></b>"
        "<span class='savestate' id='d-status' role='status'></span></div>"
        "</div>"
        "<div class='d-tools' id='tools-main'>"
        "<div class='group' id='g-slides'><span class='lbl'>" + U("Slides") + "</span>"
        "<button class='tb' id='slides-minus' type='button' aria-label='" + U("One fewer slide") + "'>&minus;</button><b id='slides-count'></b>"
        "<button class='tb' id='slides-plus' type='button' aria-label='" + U("One more slide") + "'>+</button></div>"
        "<div class='group' id='g-bg'><span class='lbl'>Background</span>" + swatches +
        "<input type='color' id='bgc' value='#ffffff' aria-label='Pick any background color' title='Pick any color'></div>"
        "<div class='group' id='g-view'><span class='lbl'>" + html.escape(VIEW) + "</span>"
        "<input type='range' id='view-size' min='40' max='480' value='230' aria-label='" + html.escape(U(VIEW_LABEL), quote=True) + "' title='" + html.escape(U(VIEW_LABEL), quote=True) + "'></div>"
        "<div class='group' id='g-snap'><label class='hint' title='" + html.escape(U(SNAP_TITLE), quote=True) + "'>"
        "<input type='checkbox' id='snap' checked aria-label='Snap into line'> Snap into line</label></div>"
        "<div class='group' id='g-undo'><button class='tb' id='undo' type='button' disabled>Undo</button>"
        "<button class='tb' id='redo' type='button' disabled>" + html.escape(REDO) + "</button></div>"
        "</div>"
        "<p class='gline' id='toolline' role='status'></p>"
        "<div class='selbar off' id='selbar'><div class='selcap' id='selcap'><span class='gline' id='slides-line' role='status'></span>"
        "<span class='gline' id='selline' role='status'></span>"
        "<span class='hint' id='selhint'></span></div><div class='selrows' id='selrows'></div></div>"
        "<section class='stage' id='stage'><div class='stripwrap' id='stripwrap'><div class='labels' id='labels'></div>"
        "<div class='strip' id='strip'></div><div class='over' id='over'></div></div></section>"
        "<section class='tray' id='tray'><div class='trayhead'><h2 id='trayname'>Photos</h2>"
        "<span class='prep' id='prep' hidden></span><span class='gline' id='trayline' role='status'></span>"
        "<span class='tray-btns'><button class='tb add-photos' id='add-photos' type='button' title='" + html.escape(ADD_PHOTOS_TITLE_SINGLE if single else ADD_PHOTOS_TITLE.format(app=this_computer.FILES_APP), quote=True) + "'>" + html.escape(ADD_PHOTOS) + "</button>"
        "<button class='tb ask-btn' id='ask-pick' type='button' aria-expanded='false' aria-controls='ask-box'>" + html.escape(ASK_BUTTON) + "</button></span>"
        "</div>"
        "<p class='hint' id='add-photos-line' role='status' hidden data-opening='" + html.escape(ADD_PHOTOS_OPENING.format(app=this_computer.FILES_APP), quote=True)
        + "' data-open='" + html.escape(ADD_PHOTOS_OPEN.format(app=this_computer.FILES_APP), quote=True) + "' data-cant='" + html.escape(ADD_PHOTOS_CANT, quote=True) + "'></p>"
        "<div class='ask-box' id='ask-box' hidden>"
        "<label for='ask-note'><b>" + html.escape(ASK_HEAD) + "</b> "
        + html.escape((OUR_WORDS["ask_sub_single_story"] if story else OUR_WORDS["ask_sub_single"]) if single
                      else (ASK_SUB if story else ASK_SUB_CAROUSEL))
        + ask_examples(story, single) +
        "<textarea id='ask-note' rows='3' maxlength='" + str(ASK_MAX) + "' placeholder='" + html.escape(ASK_PLACE if story else ASK_PLACE_CAROUSEL, quote=True) + "'></textarea>"
        "<div class='ask-okrow' id='ask-okrow'><button class='tb' type='button' id='ask-ok'>" + html.escape(ASK_OK) + "</button></div>"
        "<div class='ask-saved' id='ask-saved' hidden>" + ASK_CHECK + "<span id='ask-text'></span>"
        "<button type='button' id='ask-edit'>" + html.escape(ASK_EDIT) + "</button></div>"
        "<p>" + html.escape(ASK_THEN if story else ASK_THEN_CAROUSEL) + "</p>"
        "<div class='ask-line'><span id='ask-words'"
        + ((" data-lib-note='" + html.escape(OUR_WORDS["ask_line_lib_note"], quote=True) + "' data-lib-plain='"
            + html.escape(OUR_WORDS["ask_line_lib_plain"], quote=True) + "'") if single else "")
        + ">" + html.escape(ASK_LINE if story else ASK_LINE_CAROUSEL) + "</span>"
        "<button class='tb' type='button' id='ask-copy'>" + html.escape(ASK_COPY) + "</button></div>"
        "<p class='gline' id='ask-said' role='status'></p>"
        "</div>"
        + "<p class='hint' id='trayhint'>" + html.escape(U(TRAY_HINT)) + "</p>"
        "<div class='thumbs' id='thumbs'></div></section>"
        + (_library_part(kit_name, kind) if single else "") +
        "<div class='sv-bar' id='savebar'><div class='sv-notes' id='notes'>"
        "<p class='d-note' id='d-note' role='alert' hidden></p>"
        "<p class='d-note' id='d-trouble' role='status' hidden></p>"
        "<p class='d-note quiet' id='grid-line' hidden></p>"
        "</div><div class='sv-in'>"
        "<button class='tb' id='preview-btn' type='button' disabled>" + html.escape(STORY_PREVIEW if story else PREVIEW) + "</button>"
        + ("<label class='hint'><input type='checkbox' id='gridcrop' checked aria-label='" + html.escape(STORY_BANDS, quote=True) + "'> " + html.escape(STORY_BANDS) + "</label>"
           if story else
           "<label class='hint'><input type='checkbox' id='gridcrop' aria-label='" + html.escape(GRID_CROP, quote=True) + "'> " + html.escape(GRID_CROP) + "</label>")
        + "<button class='tb main' id='save-slides' type='button' disabled>" + html.escape(SAVE_STORIES if story else SAVE_SLIDES) + "</button>"
        "<button class='tb' id='save-one' type='button' disabled title='" + html.escape(U(SAVE_ONE_TITLE), quote=True) + "'>" + html.escape(U(SAVE_ONE)) + "</button>"
        "<span class='gline' id='save-line' role='status'></span>"
        "<button class='tb main sv-ans' id='save-yes' type='button' hidden>" + html.escape(SAVE_ANYWAY) + "</button>"
        "<button class='tb sv-ans' id='save-no' type='button' hidden>" + html.escape(GO_BACK) + "</button>"
        "<span class='sv-open sv-ans' id='open-wrap'><button class='tb' id='open-carousel' type='button'>" + html.escape(OPEN_STORIES if story else OPEN_CAROUSEL) + "</button>"
        "<span class='sv-bub' id='open-line' role='status'></span></span>"
        + _likes_box(story) +
        "</div></div>"
        "</div>"
    )
    limits = json.dumps(design.limits_for(kind), separators=(",", ":")).replace("<", "\\u003c")
    scripts = ("<script>window.DESIGN_LIMITS=" + limits + ";</script>"
               + (single_part() if single else "")
               + "".join("<script>" + src + "</script>" for _, src in SCRIPTS) + (vault_part() if vault else "")
               + "<script>" + DESIGN_START_JS + "</script>"
               + _putday())
    crumbs = look.crumbs(look.kit_trail(kit_name) + [(CRUMB_STORIES if story else CRUMB_CAROUSEL, None)])
    return _shell(brand.title(STORY_TAB if story else "Carousel designer"), attrs, inner, scripts, crumbs)


def _likes_box(story):
    e = html.escape
    q = LIKES_Q_STORIES if story else LIKES_Q
    return ("<span class='lk-wrap'><button class='tb lk-btn' id='lk-btn' type='button' aria-expanded='false' aria-controls='lk-box'>" + e(q) + "</button>"
            "<div class='lk-box' id='lk-box' hidden><label for='lk-note'><span class='ask-ex' style='margin-top:0'>" + e(LIKES_SAY) + "</span></label>"
            "<textarea id='lk-note' rows='2' maxlength='" + str(ASK_MAX) + "' aria-label='" + e(q, quote=True) + "' placeholder='" + e(LIKES_PLACE_STORIES if story else LIKES_PLACE, quote=True) + "'></textarea>"
            "<div class='ask-line'><span id='lk-words' data-line='" + e(LIKES_LINE_STORIES if story else LIKES_LINE, quote=True) + "'>"
            + e((LIKES_LINE_STORIES if story else LIKES_LINE).replace("{shoot}", "this shoot")) + "</span>"
            "<button class='tb' type='button' id='lk-copy'>" + e(ASK_COPY) + "</button></div></div></span>")


def _putday():
    try:
        import ideas_page
        return ideas_page.putday_tag()
    except (Exception, SystemExit):
        return ""


if __name__ == "__main__":
    print(len(page_html("A kit")), "characters")
