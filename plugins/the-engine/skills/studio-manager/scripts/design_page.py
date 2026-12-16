#!/usr/bin/env python3
"""The carousel designer's page: a strip of slides the photographer lays photos out on.

    page_html(kit_name)     the page (served live by posting_queue.py through design.handle_get)
    plain_page(words)       a small page with the Back to home button, for "can't find that shoot"

The page is put together by plain joining. Only the kit's folder name goes into it (html-escaped, as a data-
attribute); the scripts ask /design-state for everything else. All JavaScript is in raw strings in sibling
files, so nothing Python does can change a character of it:

    design_js_model.py   DESIGN_MODEL_JS   the rules, with no page in them (window.DesignModel)
    design_js_core.py    DESIGN_CORE_JS    the state, one way to change it, one drawing pass, one save queue,
                                           Undo, and the places other parts add themselves (window.Designer)
    design_js_edit.py    DESIGN_EDIT_JS    the strip, the frames, the buttons, the Size slider, the keys, the tray of photos
    design_js_type.py    DESIGN_TYPE_JS    the rules for words, with no page in them (window.DesignType): where
                                           lines break, a font's name, a new text box
    design_js_text.py    DESIGN_TEXT_JS    text boxes, their style, the fonts and the font list (Designer.type)
    design_js_brand.py   DESIGN_BRAND_JS   the brand colors
    design_js_plan.py    DESIGN_PLAN_JS    the rules for templates, filling frames and saving, with no page in
                                           them (window.DesignPlan)
    design_js_paint.py   DESIGN_PAINT_JS   ONE way to draw a layout on a canvas: a saved slide, the preview and
                                           the gallery's little pictures (Designer.paint)
    design_js_designs.py DESIGN_DESIGNS_JS the shoot menu, the design's name, My designs, Duplicate, + New
                                           design (the gallery), Save as template, Fill empty frames
    design_js_save.py    DESIGN_SAVE_JS    Preview swipe, the profile grid's crop, and Save slides
    design_js_ask.py     DESIGN_ASK_JS     "Let my assistant choose the photos" (the note, the line to copy), both kinds
    design_js_crop.py    DESIGN_CROP_JS    the Crop window (hers, v27): the whole photo with a box, Done maps it onto the frame
    design_js_view.py    DESIGN_VIEW_JS    See a photo big (hers, v27): any tray photo in a dark window, ‹ › to browse, one button puts it in

SCRIPTS below is the order they go on the page. Each part finds window.Designer ready, and the page starts
(Designer.start()) only after every part is in place.

The look is the pickers' (arrange_page.CSS: its colours and font from look.py, light only; the fonts
themselves from the page server's own /look-font) with the designer's own pieces in DESIGN_CSS (and the text and brand-color parts' own, beside their scripts). The
page's own chrome loads nothing from the internet. The ONE thing the page may load from the internet is a
Google Fonts stylesheet and its font files, for the words on the slides, and only through the address the
Assistant sends with the state (design.GOOGLE_CSS): no address on the internet is written in this page.
Nothing that matters is kept in the browser: every change is saved to the kit by POST /design.
"""
import html
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import this_computer  # noqa: E402
import arrange_page  # noqa: E402
import brand  # noqa: E402
import look  # noqa: E402
from design_js_brand import DESIGN_BRAND_CSS, DESIGN_BRAND_JS  # noqa: E402
from design_js_core import DESIGN_CORE_JS  # noqa: E402
from design_js_crop import DESIGN_CROP_CSS, DESIGN_CROP_JS  # noqa: E402
from design_js_ask import DESIGN_ASK_CSS, DESIGN_ASK_JS, DESIGN_LIKES_CSS, DESIGN_LIKES_JS  # noqa: E402
from design_js_designs import DESIGN_DESIGNS_CSS, DESIGN_DESIGNS_JS  # noqa: E402
from design_js_edit import DESIGN_EDIT_JS  # noqa: E402
from design_js_model import DESIGN_MODEL_JS  # noqa: E402
from design_js_paint import DESIGN_PAINT_JS  # noqa: E402
from design_js_plan import DESIGN_PLAN_JS  # noqa: E402
from design_js_save import DESIGN_SAVE_CSS, DESIGN_SAVE_JS  # noqa: E402
from design_js_text import DESIGN_TEXT_CSS, DESIGN_TEXT_JS  # noqa: E402
from design_js_type import DESIGN_TYPE_JS  # noqa: E402
from design_js_view import DESIGN_VIEW_CSS, DESIGN_VIEW_JS  # noqa: E402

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
/* the bar for the selected thing: one line of words (the line a press brings, the help line, and Fill empty frames
   while there are any), then its buttons; with nothing selected, the help line alone in a quiet box. The lines a
   press on a tool brings (Slides, + Add text, Brand colors) are in this first line too, so a line never lies over
   other words and never covers a button. The help line has no claim of its own on the line (flex-basis 0): it
   fills what the lines a press brings and Fill leave, and gives way first when the line is full (its whole words
   are in its tooltip); a line a press brings is cut only when the lines alone are too long, and carries its words
   in its tooltip too. (A help line that shrank instead would leave the other line a fraction of a pixel short,
   and Chrome draws an ellipsis for that.) */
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
/* from 768 px up the bar's first line is one line (the help line gives way, cut at its end) and room is held under
   it for the selected thing's buttons: three rows between 768 and 1023 px, two from 1024 px up, where the rows
   are wide enough. So clicking a photo never moves the strip from under the pointer. */
@media(min-width:768px){
.selbar{min-height:calc(var(--row) * 4 + 40px)}
/* the Brand colors group takes whatever room is left in the slides' row and no more, so saving a fourth color
   never pushes Undo onto a row of its own: with more colors than fit, its swatches wrap inside the group (its
   row's own rule is in the brand colors' styles). The text's Color group does the same in its row. On a narrower
   window the rows are not rows, and the groups take their own width as before. The text's Color label and its
   picker never part (only its brand swatches wrap): in the page's own font (Nov 7) the style buttons came 5 px
   narrower, and the Color group was squeezed to fit them beside it, the label over the picker, a taller row, and
   the strip moved 22 px at 1280. */
#g-brand{flex:1 1 0;max-width:max-content}
.selrows #sel-color{flex:1 1 0;max-width:max-content}
.selrows #sel-color{flex-wrap:nowrap}
.selbar:not(.off) .selcap{flex-wrap:nowrap;height:24px}
.selbar:not(.off) .selcap #selhint,.selbar:not(.off) .selcap .gline{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
}
/* from 1024 px the four groups of a photo and the five of a text box fit three rows (measured: four at 768, three at 1024 and up;
   v27: the slide's group gained Save just this slide, so 900 to 1023 holds four rows again, as 768 does) */
@media(min-width:1024px){
.selbar{min-height:calc(var(--row) * 3 + 36px)}
}
/* between 1024 and 1180 the rows are tight: narrower boxes and sliders, a little less padding on a button and a
   group, the brand swatches the size of the background's, so six saved brand colors still sit on one line */
/* (v22: "+ Add slides" is in the design's row too, so from 1024 to 1179 the word "Design" before the name box is left
   out and "Duplicate design" reads "Duplicate": the row stays one row) */
@media(min-width:1024px) and (max-width:1179px){#g-design>.lbl{display:none}}
/* (v26: Redo sits beside Undo, so from 1024 to 1179 the slider that sizes the slides goes without its word "Size" and
   is a little shorter: the slides' row stays one row with five brand colors saved. Its tooltip and its name for a
   screen reader still say what it is.) */
@media(min-width:1024px) and (max-width:1179px){#g-view>.lbl{display:none}#view-size{width:44px}}
/* (v36: Your logo sits beside Brand colors in the slides' row, so from 1024 to 1179 its word is left out too (its + carries
   the name in its tooltip and for a screen reader), its small pictures are a little smaller, and every group of that row
   has a little less room at its sides: the row stays one row with four brand colors saved) */
@media(min-width:1024px) and (max-width:1179px){#g-logo>.lbl{display:none}#g-logo .lg-sw img{height:16px}#g-logo .lg-sw{min-width:20px;max-width:44px}#tools-main .group{padding:3px 4px}#brand-row .hint,#logo-row .hint{white-space:nowrap}}
@media(max-width:1179px){.d-tools{gap:3px}.group{padding:3px 5px}.group .dz-name{width:180px}.group .tb.dz-strong{max-width:180px}.group .tx-words{width:180px}.group .fp-btn{min-width:140px;max-width:170px}.group input[type=range]{width:68px}#view-size{width:64px}.tb{padding:4px 6px}.sw{width:20px;height:20px}#g-brand .bc-row{gap:4px}#g-brand .bc-sw{width:20px;height:20px}}
/* (v36: the 44 px slider meant for 1024 to 1179 was written before the 64 px rule above and never applied; it is said again here, after it) */
@media(min-width:1024px) and (max-width:1179px){#view-size{width:44px}}

.stage{position:sticky;top:0;z-index:20;background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:24px 18px 16px;overflow-x:auto;overflow-y:hidden;overscroll-behavior-x:contain;box-shadow:0 -6px 0 0 var(--bg),var(--shadow),0 12px 20px -16px rgba(31,36,48,.45)}
.stripwrap{position:relative;display:inline-block;vertical-align:top}
.labels{position:absolute;left:0;top:-22px;height:20px;width:100%;pointer-events:none}
/* a slide's label (hers, v27; a story's since v26): the name on a grip that drags the slide, a small + that adds a blank
   slide after it, a small x that removes it. The labels let presses through; the grip, the + and the x take them. */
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
/* while a slide is dragged by its grip: the piece it is in dimmed, and a line where it lands (her coral) */
.over.moveover{z-index:9600;overflow:visible}
.slidedim{position:absolute;background:rgba(212,100,63,.18);outline:2px solid var(--accent);pointer-events:none}
.dropline{position:absolute;width:4px;margin-left:-2px;background:var(--accent);border-radius:2px;pointer-events:none;box-shadow:0 0 0 3px rgba(212,100,63,.25)}
/* several photos at once (hers, v27): the bar inside the stage, above the labels, in her coral; it stays in sight while the
   strip is scrolled sideways (sticky at the stage's left edge). The global [hidden] rule hides it, flex and all. */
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
/* v42 (Nicole, Dec 16): the frame a photo is dragged over comes to the front with a thick edge, everything else on the
   strip dims, the photo shows inside it, and the lifted photo goes see-through so the frame can be seen */
.blk.droptarget{z-index:8000!important;outline:4px solid var(--accent);outline-offset:-4px;box-shadow:0 0 0 3000px rgba(22,22,26,.45)}
.blk .dropprev{position:absolute;left:0;top:0;width:100%;height:100%;object-fit:cover;opacity:.92;pointer-events:none;z-index:2}
.d-lift.seethru .pic{opacity:.25}
/* a new slide between two: an orange line with a + near its top */
.newline{position:absolute;top:0;bottom:0;width:6px;margin-left:-3px;background:var(--accent);border-radius:3px;pointer-events:none;display:none;z-index:9600;box-shadow:0 0 0 4px rgba(212,100,63,.25)}
.newline::after{content:'+';position:absolute;top:22px;left:50%;transform:translate(-50%,-50%);width:26px;height:26px;border-radius:50%;background:var(--accent);color:#fff;font:700 20px/26px var(--sans);text-align:center}
/* the slide-sized spot after the last slide: a blank slide when clicked, a new slide when a photo is dropped on it */
.endspot{position:absolute;top:0;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:6px;border:2px dashed #C9C2B6;border-radius:4px;background:rgba(255,255,255,.5);color:var(--soft);font:700 13px/1.2 var(--sans);text-align:center;cursor:pointer;box-sizing:border-box;padding:8px}
.endspot i{font-style:normal;font-size:28px;line-height:1;color:var(--accent)}
.endspot:hover,.endspot:focus-visible{border-color:var(--accent);color:var(--ink)}
.endspot.hot{border:3px solid var(--accent);background:rgba(212,100,63,.14);color:var(--ink)}
.endspot[disabled]{opacity:.5;cursor:default}
/* Copied / Pasted (v42) */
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
/* centered on the slide, on a seam, or half way up (Nicole, Nov 10): blue 2 px lines and a blue pill with the words */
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
/* the Carousel / Stories switch beside the page's name, and the way back to the post kit (hers, v19) */
.stage::-webkit-scrollbar{height:10px}.stage::-webkit-scrollbar-track{background:transparent}.stage::-webkit-scrollbar-thumb{background:#C9C3B8;border-radius:5px}   /* v40: the slides show they scroll */
.kindnav{display:inline-flex;gap:4px;margin-left:8px;vertical-align:middle}
.kindnav a{font:600 12.5px/1.2 var(--sans);text-decoration:none;color:var(--ink);border:1px solid var(--line);border-radius:999px;padding:3px 11px;letter-spacing:0;text-transform:none}
.kindnav a.on{background:var(--ink);color:var(--panel);border-color:var(--ink)}
.bar .kitlink .arr{margin-right:.35em}
/* stories (the same designer in 9:16): a solid line between two stories, and the bands where Instagram's own
   buttons sit, drawn over the strip only (never in a saved story) */
.seam.story{border-left:3px solid var(--panel)}
.safe{position:absolute;left:0;background:rgba(220,60,60,.10);border-color:rgba(220,60,60,.55);border-style:dashed;border-width:0;pointer-events:none;z-index:9001;display:flex;align-items:center;justify-content:center;color:rgba(160,40,40,.85);font-weight:600;overflow:hidden;white-space:nowrap}
.blk.words .bx2{position:absolute;pointer-events:none}
.st-only-line{font-size:12.5px;color:var(--soft)}
/* (v27: the slide's own group, Add a slide before / after and Remove this slide, shows for anything selected on both
   kinds, so a carousel now holds the rows a story's text needed: four from 768 px, three from 900 px) */
"""

# The page starts only when every part is on it.
DESIGN_START_JS = r"""
window.Designer.start();
"""

# The scripts, in the order they go on the page. A later part of the build appends (name, string) here.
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
    ("DESIGN_LIKES_JS", DESIGN_LIKES_JS),       # round 26
    ("DESIGN_CROP_JS", DESIGN_CROP_JS),
    ("DESIGN_VIEW_JS", DESIGN_VIEW_JS),
]

# The styles of the parts added after the strip, in the order their scripts go on the page.
PART_CSS = DESIGN_TEXT_CSS + DESIGN_BRAND_CSS + DESIGN_DESIGNS_CSS + DESIGN_SAVE_CSS + DESIGN_ASK_CSS + DESIGN_LIKES_CSS + DESIGN_CROP_CSS + DESIGN_VIEW_CSS

# The four background swatches (the prototype's): name, colour.
SWATCHES = (("White", "#ffffff"), ("Cream", "#f4efe6"), ("Sand", "#e9e1d6"), ("Black", "#111111"))

LEDE = ("Each box is one Instagram slide. A photo can stretch across slides, so they join up when people swipe. "
        "One slide on its own is a single post.")     # her last sentence (v19, pages/carousel-designer.html)
TRAY_HINT = ("Click a photo to add it: it goes in an empty spot on the slide you're on, or on a new slide right after it. "
             "Drag it onto a photo to swap them, or onto + Blank slide or the line between two slides for a new slide. "
             "Click it again to take it out.")  # v42 (her approved mock-up, Dec 16); v39's was hers
# The key that turns snapping off for a moment is Option on a Mac and Alt on a PC. A Mac's line is word for word
# what it was; a PC's names only its own key (unproven on a real PC: read from the browser's altKey, which is Alt there).
SNAP_TITLE = ("Photos line up with the slides and with each other as you drag. "
              + ("Hold Alt while you drag to turn it off for a moment." if this_computer.WINDOWS
                 else "Hold Option (Alt on a PC) while you drag to turn it off for a moment."))
# The bar at the bottom of the window: looking at the carousel as Instagram will show it, and saving it.
PREVIEW = "Preview swipe"
GRID_CROP = "Profile grid crop"
REDO = "Redo"                   # hers, v26: beside Undo (Cmd+Shift+Z or Cmd+Y; Ctrl on a PC)
# The label of the slider that sets how large the slides are drawn on this page ("Size", as on Nicole's page; a
# text box has a Size of its own, so the slider's name for a screen reader says which this one is).
VIEW = "Size"
VIEW_LABEL = "How big the slides look"
SAVE_SLIDES = "Save slides"
SAVE_ANYWAY = "Save anyway"
GO_BACK = "Go back"
OPEN_CAROUSEL = "Open folder"          # hers, v27 (Nicole, Nov 14: "i dont see the folder"): there all the time, beside Save slides
# Save just this slide (hers, v27; Nicole, Nov 15: "I just want to save number 3"): the button beside Save slides, whose
# label becomes "Save just slide N" once a slide is clicked (the saving script); its tooltip is hers
SAVE_ONE = "Save just one slide"
SAVE_ONE_TITLE = "Save only the slide you clicked"


# The stories designer's own words (Nicole's v19 page, ?kind=stories). Its "slide" words become "story" ones
# (decision 20), so the screen never names a button or a slide that is not there.
STORY_TITLE = "Stories designer"
STORY_TAB = "Stories Designer"
STORY_LEDE = ("Each box is one Instagram story (9:16). Behind the scenes, a sneak peek, a few favorites: make them here "
              "instead of on your phone. The red bands show where Instagram's own buttons sit, so keep your words out of them. "
              "Untick Show Instagram's guides to hide them.")       # her last sentence (v26)
STORY_PREVIEW = "Preview"
STORY_BANDS = "Show Instagram's guides"     # hers, v26: Nicole couldn't find it as "Show Instagram's buttons"
# "Let my assistant choose the photos" (hers, v26; stories only): a note for the assistant, kept with the set of
# stories, and a line to copy into the chat. Every line here is hers, whole.
ASK_BUTTON = "Let the Assistant choose the photos"
ASK_HEAD = "Tell the Assistant what you want"
ASK_SUB = "Optional. The Assistant picks a story with a good mix from this shoot, and follows your note."
ASK_EXAMPLE = "For example: \u201cStart with the big laugh, then the details, and end on the two of them walking away.\u201d"
ASK_PLACE = "Optional: what you'd like in your stories"
ASK_THEN = "Then copy this into the chat, and the Assistant fills in your stories:"
ASK_LINE = "Pick my story photos"           # the page adds " for <shoot>", and ", and follow my note" when there is one
ASK_COPY = "Copy"
ASK_MAX = 600
# ... and on a carousel too (hers, v27, Nov 14: "carousels too"): the same button and box, worded for slides.
ASK_SUB_CAROUSEL = "Optional. The Assistant fills your slides with a good mix from this shoot, in an order that flows, and follows your note."
ASK_PLACE_CAROUSEL = "Optional: what you'd like in your carousel"
ASK_THEN_CAROUSEL = "Then copy this into the chat, and the Assistant fills in your slides:"
ASK_LINE_CAROUSEL = "Pick my carousel photos"
SAVE_STORIES = "Save stories"
# Round 26: beside Save (her mock-up, word for word). The page puts the shoot's name for {shoot}.
LIKES_Q = "Do you like the photos and layouts I picked?"
LIKES_Q_STORIES = "Do you like the photos I picked for your stories?"
LIKES_SAY = "If not, tell me why. I'll learn your style and get closer every time."
LIKES_PLACE = "For example: \u201cI'd open on the smiley face close up.\u201d or \u201cKeep the brighter, yellow ones together in this one.\u201d"
LIKES_PLACE_STORIES = "For example: \u201cStart with the drawing, then the beach.\u201d"
LIKES_LINE = "Here's what I'd change about my {shoot} carousel"
LIKES_LINE_STORIES = "Here's what I'd change about my {shoot} stories"
OPEN_STORIES = "Open folder"           # hers, v27, the same button beside Save stories
# + Add photos (hers, v27; Nicole, Nov 14: "Add my photos"), beside "Let my assistant choose the photos": opens the shoot's
# Photos folder, and photos dragged in show up at the end of the tray by themselves, numbered after the last (the
# numbers that are there stay). Her words name Finder; a PC's name File Explorer (this_computer.FILES_APP).
ADD_PHOTOS = "+ Add photos"
ADD_PHOTOS_TITLE = "Opens this shoot's Photos folder in {app}"
# On a single post's own design the press opens the box that adds photos (v35), never a folder, so the button's
# tooltip says that (review of v12: it still named Finder). Ours, a draft.
ADD_PHOTOS_TITLE_SINGLE = "Opens a box where you choose more photos for this post"
# (v36 fix round) Let the Assistant choose on a single post's own designer looks through the WHOLE library (Nicole's
# v36, section 13, "needed for the beta"), as the reel page's does: the line to copy is the library's own. Drafts for
# Nicole, but the first line with a note, which is hers (the library page's and the reel page's line).
OUR_WORDS = {
    # under "Tell the Assistant what you want", on a single post's carousel or stories (hers says "from this shoot")
    "ask_sub_single": "Optional. The Assistant looks through your whole library, fills this post's slides with a good mix in an order that flows, and follows your note.",
    "ask_sub_single_story": "Optional. The Assistant looks through your whole library, fills this post's stories with a good mix, and follows your note.",
    # the line to copy: with a note, hers whole; with none, the post's own name, so the chat can tell which post
    "ask_line_lib_note": "Pick from my library: {note}",
    "ask_line_lib_plain": "Pick from my library for {name}",
}
ADD_PHOTOS_OPENING = "Opening your Photos folder in {app}..."
ADD_PHOTOS_OPEN = "Your Photos folder is open in {app}. Drag your finished photos in, and they show up here at the end."
ADD_PHOTOS_CANT = "Could not open the folder. Is the photo drive plugged in?"
KIT_BACK = "Back to the post kit"           # hers: "← Back to the post kit"
KIND_NAV = (("carousel", "Carousel"), ("stories", "Stories"))
# The path at the top (hers, v27, crumbs.js: Home › <shoot> post kit › Carousel | Stories), built on the server by look.crumbs
# (Lane D): the Home and the post kit steps are links to paths of this server; the last step is where they are. Her Back pills
# (Back to home, ← Back to the post kit) stay in the markup, hidden, as her page keeps them.
CRUMB_CAROUSEL = "Carousel"
CRUMB_STORIES = "Stories"


def _story(s):
    import design
    return design.story_words(s)


def plain_page(words):
    """A small page for when there is nothing to design: the words, and the way back home."""
    return arrange_page.plain_page(words)


# The path's rules (look.CRUMBS) with the one colour name they use that this page's own style does not define.
CRUMBS_CSS = ":root{--coral-2:" + look.COLOR["coral-2"] + "}" + look.CRUMBS


def _shell(title, body_attrs, inner, scripts="", crumbs=""):
    """The page around a designer: the bar (her path at the top when the page is a shoot's, with Back to home kept
    hidden in the markup as Lane D's rule has it), then the page's own markup."""
    back = arrange_page.BACK_HOME.replace("<a class='homelink'", "<a class='homelink' hidden", 1) if crumbs else arrange_page.BACK_HOME
    return ("<!doctype html><html lang='en'><head><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width,initial-scale=1'>"
            "<title>" + html.escape(title) + "</title><style>" + look.font_css() + look.SEARCH_MAG + arrange_page.CSS + CRUMBS_CSS + DESIGN_CSS + PART_CSS + "</style></head>"
            "<body class='designer'" + body_attrs + ">"
            "<div class='wrap'><div class='bar'>" + back + crumbs + brand.bar()
            + inner + scripts + "</body></html>")


def vault_part():
    """What My vault's designers get on top of the page (Nicole, Nov 23: the tray grouped by shoot, like the vault's
    reel page): the reel page's own words as data, the folds' styles and the script (design_js_vault.py). Goes on the
    page before it starts. A plain shoot's page gets none of it and is exactly what it was."""
    import design_js_vault
    words = json.dumps(design_js_vault.vault_words(), ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    return ("<style>" + design_js_vault.DESIGN_VAULT_CSS + "</style><script>window.DESIGN_VAULT_WORDS=" + words + ";</script>"
            "<script>" + design_js_vault.vault_js() + "</script>")


def _standing(kit_name):
    try:
        import single_posts
        return single_posts.is_standing_name(kit_name)
    except (Exception, SystemExit):  # noqa: BLE001
        return False


# In the standing Single posts kit (v35) a design is ONE single post: nothing on its page starts another design or
# goes to another single post's (those would belong to no single post; + Single post is the way), and + Add photos
# opens the one box (new_kit_box.py) so what comes in joins this single post. Put on the page only for that kit.
# The box's script is written INTO the page (the designer's own rule lets no script be loaded by address, ever:
# design.PAGE_CSP), exactly as /box.js serves it.
def single_part():
    import new_kit_box_js
    return ("<style>body[data-single] #designs-btn,body[data-single] #dup-design,body[data-single] #new-set,"
            "body[data-single] #kindnav,body[data-single]:not([data-kind='stories']) #new-design{display:none!important}</style>"
            "<script>" + new_kit_box_js.script().replace("</script", "<\\/script") + "</script>")


def _library_part(kit_name, kind):
    """A single post's designer (Nicole's v36, section 13; Lane L's library_page.section_html): the "From your library"
    section under the photo tray, every shoot as a fold, to tick and add to this post; the photos then join the end of
    the tray with no reload (Designer.takePhotos). Whatever goes wrong, the page is as it was without it."""
    try:
        import library_page
        return library_page.section_html(kit_name, "photos", "stories" if kind == "stories" else "carousel") or ""
    except (Exception, SystemExit):  # noqa: BLE001
        return ""


def _idea_banner(kit_name, idea):
    """v38 section 5: the idea's banner for a designer opened from a calendar post, with its CSS; "" otherwise."""
    if not idea:
        return ""
    try:
        import ideas_page
        got = ideas_page.reel_parts(kit_name, idea)
    except (Exception, SystemExit):  # noqa: BLE001  (the designer opens as it always did)
        got = None
    if not got:
        return ""
    return "<style>" + got[1] + "</style>" + got[0]


def page_html(kit_name, kind="carousel", vault=False, idea=None):
    """The designer for one shoot (kind "stories": the stories designer). Everything else arrives by /design-state.
    vault: the shoot is My vault, whose photo tray is grouped by shoot (vault_part). idea (v38 section 5): opened from a
    post on the posting calendar, the idea's banner over the designer (ideas_page; round 15: no back link, the top bar is the way back)."""
    import design
    from urllib.parse import quote
    story = kind == design.STORIES
    single = _standing(kit_name)        # the standing Single posts kit (v35): this design is one single post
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
        # v40 (Nicole, Dec 8: going from stories to carousels from here "we shouldn't do that"): no Carousel / Stories
        # switch beside the title any more; the shoot row in the top bar still has both.
        "<header class='head'><span class='eyebrow'>" + html.escape(title) + "</span><h1 id='title'></h1>"
        "<p class='lede'>" + html.escape(lede) + "</p>"
        "<p class='topline' id='l-reach' hidden></p><p class='topline' id='l-missing' hidden></p><p class='topline' id='l-dropped' hidden></p>"
        "</header>" + _idea_banner(kit_name, idea) +
        # The top row: the shoot and the open design. The scripts put the shoot menu before #g-design, a box to
        # type the name in beside #d-name (which is then hidden), and My designs, Duplicate design after it, then
        # + New design and Save as template in a group of their own.
        "<div class='d-tools' id='tools-designs'>"
        "<div class='group' id='g-design'><span class='lbl'>Design</span><b class='dname' id='d-name'></b>"
        "<span class='savestate' id='d-status' role='status'></span></div>"
        "</div>"
        # The second row: the whole carousel. The scripts add to it with Designer.tools.group(id, label): the
        # brand colors (put beside Background) and + Add text (before Size) are there. Preview swipe and Save
        # slides are in the bar at the bottom of the window.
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
        # The bar for the selected thing. One line first: the lines a press brings (#slides-line here; the + Add
        # text and Brand colors scripts put theirs beside it, and #selline is a selection button's), the help line
        # (#selhint), and, while the design has an empty frame, "Fill N empty frames" with its own line (both
        # put here by the designs script). Under it, the groups of buttons for the selected thing, added by the
        # scripts (Designer.selbar.group) into #selrows. With nothing selected the groups are hidden and the
        # help line sits alone in the room held for them, so the strip never moves when the selection changes.
        "<div class='selbar off' id='selbar'><div class='selcap' id='selcap'><span class='gline' id='slides-line' role='status'></span>"
        "<span class='gline' id='selline' role='status'></span>"
        "<span class='hint' id='selhint'></span></div><div class='selrows' id='selrows'></div></div>"
        "<section class='stage' id='stage'><div class='stripwrap' id='stripwrap'><div class='labels' id='labels'></div>"
        "<div class='strip' id='strip'></div><div class='over' id='over'></div></div></section>"
        "<section class='tray' id='tray'><div class='trayhead'><h2 id='trayname'>Photos</h2>"
        "<span class='prep' id='prep' hidden></span><span class='gline' id='trayline' role='status'></span>"
        # "+ Add photos" (hers, v27) and "Let my assistant choose the photos", beside the photos' heading: stories (hers, v26)
        # and carousels (hers, v27), the same box worded for each. Add photos' three lines go on the page as data, in this
        # computer's own words (Finder or File Explorer), for the script that says them.
        "<span class='tray-btns'><button class='tb add-photos' id='add-photos' type='button' title='" + html.escape(ADD_PHOTOS_TITLE_SINGLE if single else ADD_PHOTOS_TITLE.format(app=this_computer.FILES_APP), quote=True) + "'>" + html.escape(ADD_PHOTOS) + "</button>"
        "<button class='tb ask-btn' id='ask-pick' type='button' aria-expanded='false' aria-controls='ask-box'>" + html.escape(ASK_BUTTON) + "</button></span>"
        "</div>"
        "<p class='hint' id='add-photos-line' role='status' hidden data-opening='" + html.escape(ADD_PHOTOS_OPENING.format(app=this_computer.FILES_APP), quote=True)
        + "' data-open='" + html.escape(ADD_PHOTOS_OPEN.format(app=this_computer.FILES_APP), quote=True) + "' data-cant='" + html.escape(ADD_PHOTOS_CANT, quote=True) + "'></p>"
        "<div class='ask-box' id='ask-box' hidden>"
        "<label for='ask-note'><b>" + html.escape(ASK_HEAD) + "</b> "
        + html.escape((OUR_WORDS["ask_sub_single_story"] if story else OUR_WORDS["ask_sub_single"]) if single
                      else (ASK_SUB if story else ASK_SUB_CAROUSEL))
        + "<span class='ask-ex'>" + html.escape(ASK_EXAMPLE) + "</span></label>"
        "<textarea id='ask-note' rows='2' maxlength='" + str(ASK_MAX) + "' placeholder='" + html.escape(ASK_PLACE if story else ASK_PLACE_CAROUSEL, quote=True) + "'></textarea>"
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
        # a single post's "From your library", under the tray (v36, section 13; Lane L's section, whole)
        + (_library_part(kit_name, kind) if single else "") +
        # The bar at the bottom of the window. Every line Save slides says, its two questions' buttons, and
        # "Open folder" with the answer it brings, are here, beside the button that was pressed.
        # The bar is pinned to the bottom and grows upward, so the three buttons that are always there never
        # move when a line arrives.
        # Above its buttons the bar also holds every line the page says by itself (#d-note: a save that was
        # refused, a design changed somewhere else, the photos changed, with Reload beside it; #d-trouble: why
        # the last change is not saved yet; the fonts' line is put after these by its own script; #grid-line:
        # what the profile grid's tick shows). The bar is always in sight, and a line coming here moves nothing.
        "<div class='sv-bar' id='savebar'><div class='sv-notes' id='notes'>"
        "<p class='d-note' id='d-note' role='alert' hidden></p>"
        "<p class='d-note' id='d-trouble' role='status' hidden></p>"
        "<p class='d-note quiet' id='grid-line' hidden></p>"
        "</div><div class='sv-in'>"
        "<button class='tb' id='preview-btn' type='button' disabled>" + html.escape(STORY_PREVIEW if story else PREVIEW) + "</button>"
        # stories: the same tick shows Instagram's buttons over every story instead, and is on to start with (hers)
        + ("<label class='hint'><input type='checkbox' id='gridcrop' checked aria-label='" + html.escape(STORY_BANDS, quote=True) + "'> " + html.escape(STORY_BANDS) + "</label>"
           if story else
           "<label class='hint'><input type='checkbox' id='gridcrop' aria-label='" + html.escape(GRID_CROP, quote=True) + "'> " + html.escape(GRID_CROP) + "</label>")
        + "<button class='tb main' id='save-slides' type='button' disabled>" + html.escape(SAVE_STORIES if story else SAVE_SLIDES) + "</button>"
        # Save just slide N (hers, v27), right after Save slides, as on her page
        "<button class='tb' id='save-one' type='button' disabled title='" + html.escape(U(SAVE_ONE_TITLE), quote=True) + "'>" + html.escape(U(SAVE_ONE)) + "</button>"
        "<span class='gline' id='save-line' role='status'></span>"
        "<button class='tb main sv-ans' id='save-yes' type='button' hidden>" + html.escape(SAVE_ANYWAY) + "</button>"
        "<button class='tb sv-ans' id='save-no' type='button' hidden>" + html.escape(GO_BACK) + "</button>"
        # the folder button and what pressing it brings: the answer is a small note right over the button,
        # so its coming never moves the button from under the pointer. The button is there from the start (hers,
        # v27); before the first save its answer is her "There's no Carousel folder yet..." line.
        "<span class='sv-open sv-ans' id='open-wrap'><button class='tb' id='open-carousel' type='button'>" + html.escape(OPEN_STORIES if story else OPEN_CAROUSEL) + "</button>"
        "<span class='sv-bub' id='open-line' role='status'></span></span>"
        + _likes_box(story) +
        "</div></div>"
        "</div>"
    )
    # The numbers the scripts go by, before any of them runs: the size of one slide (a story: 1080 by 1920), how many
    # there may be, and for a story where Instagram's own buttons sit. Plain numbers and words from design.py, never
    # anything a page sent; "<" is written so that it can't end the script early.
    limits = json.dumps(design.limits_for(kind), separators=(",", ":")).replace("<", "\\u003c")
    scripts = ("<script>window.DESIGN_LIMITS=" + limits + ";</script>"
               + (single_part() if single else "")
               + "".join("<script>" + src + "</script>" for _, src in SCRIPTS) + (vault_part() if vault else "")
               + "<script>" + DESIGN_START_JS + "</script>"
               + _putday())       # round 4: "Put it on your calendar?" after Save slides
    crumbs = look.crumbs(look.kit_trail(kit_name) + [(CRUMB_STORIES if story else CRUMB_CAROUSEL, None)])
    return _shell(brand.title(STORY_TAB if story else "Carousel designer"), attrs, inner, scripts, crumbs)


def _likes_box(story):
    """Round 26 (her mock-up): the question beside Save, and the box it opens above the bar (DESIGN_LIKES_JS)."""
    e = html.escape
    q = LIKES_Q_STORIES if story else LIKES_Q
    return ("<span class='lk-wrap'><button class='tb lk-btn' id='lk-btn' type='button' aria-expanded='false' aria-controls='lk-box'>" + e(q) + "</button>"
            "<div class='lk-box' id='lk-box' hidden><label for='lk-note'><span class='ask-ex' style='margin-top:0'>" + e(LIKES_SAY) + "</span></label>"
            "<textarea id='lk-note' rows='2' maxlength='" + str(ASK_MAX) + "' aria-label='" + e(q, quote=True) + "' placeholder='" + e(LIKES_PLACE_STORIES if story else LIKES_PLACE, quote=True) + "'></textarea>"
            "<div class='ask-line'><span id='lk-words' data-line='" + e(LIKES_LINE_STORIES if story else LIKES_LINE, quote=True) + "'>"
            + e((LIKES_LINE_STORIES if story else LIKES_LINE).replace("{shoot}", "this shoot")) + "</span>"
            "<button class='tb' type='button' id='lk-copy'>" + e(ASK_COPY) + "</button></div></div></span>")


def _putday():
    """round 4: the "Put it on your calendar?" pop-up (ideas_page.putday_tag), or nothing when it can't be loaded."""
    try:
        import ideas_page
        return ideas_page.putday_tag()
    except (Exception, SystemExit):  # noqa: BLE001
        return ""


if __name__ == "__main__":
    print(len(page_html("A kit")), "characters")
