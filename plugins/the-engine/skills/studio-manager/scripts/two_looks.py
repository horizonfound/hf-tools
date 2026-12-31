#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""

_S = "'Assistant Sans',-apple-system,BlinkMacSystemFont,'Helvetica Neue','Segoe UI',Arial,sans-serif"

_H = '"Helvetica Neue",Helvetica,Arial,sans-serif'

_BOXES = """
.R .ask .ibox,.R .ask .box,.R .kp{border-radius:22px!important;background:#fff!important;color:#1F2430}
.R .opt{border-radius:14px!important;border:1.5px solid rgba(31,36,48,.14)!important;font-family:S!important}.R .opt:hover{border-color:#D4643F!important}
.R .toast{border-radius:12px;background:#1F2430!important;font-family:S!important}
""".replace("S!", _H + "!")

KIT = """
#ideas{background:none;box-shadow:none;clip-path:none;width:auto!important;margin:0!important;padding:0;color:var(--ink)}
.head:has(~#ideas){padding-bottom:.9rem}#folderWent:empty,#rnWent:empty{display:none}#ideas .idc .ic-tr,#ideas #trFull{display:none}
#ideas *,#ideasFixed *{font-family:S!important}
#ideas .idc,#ideas .askcard.slim,#ideas .mkbox{background:var(--paper);border-radius:22px;padding:1.1rem 1.3rem 1.2rem;margin:0;color:var(--ink);box-shadow:0 0 0 1.5px #F6CDBB,0 10px 30px rgba(31,36,48,.05)}
#ideas .idc .ic-ak,#ideas .askcard .ak{font:600 11px/1.3 S;letter-spacing:.14em;color:var(--coral-2);margin:0 0 5px}
#ideas .idc h2,#ideas .askcard h2,#ideas .askcard.slim h2,#ideas .trend h2{font:600 24px/1.15 S;letter-spacing:-.01em}
#ideas .idc h2 span,#ideas .askcard h2 span{color:inherit}
#ideas .idc .ic-sub,#ideas .askcard .al,#ideas .askcard .an{color:var(--ink-2)}
#ideas .idc .ic-hd{align-items:center;margin-bottom:.8rem}#ideas .idc h2{font-size:20px}#ideas .idc .ic-ak{margin-bottom:3px}
#ideas .idc .ic-big{border-radius:999px;background:var(--ink);font:600 13px/1 S;padding:.65rem 1.05rem;margin:0}#ideas .idc .ic-big:hover{background:var(--coral-2)}
#ideas .idc .ic-list{background:none;display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:12px}
#ideas .idc .ic-ir{display:block;position:relative;border:0;padding:0}
#ideas .idc .ic-th{display:grid;width:100%;height:auto;aspect-ratio:4/5;border-radius:12px;font-size:28px;transition:box-shadow .2s}#ideas .idc .ic-ir:hover .ic-th{box-shadow:0 0 0 2px var(--coral)}
#ideas .idc .ic-tg{margin:.45rem 0 .1rem}#ideas .idc .ic-kd{font:600 10.5px/1.3 S;letter-spacing:.08em}#ideas .idc .ic-wh,#ideas .idc .ic-fl{display:none}
#ideas .idc .ic-tx b{font:600 13px/1.3 S}#ideas .idc .ic-tx small{display:none}
#ideas .idc .ic-tk{position:absolute;top:7px;right:7px;width:25px;height:25px;background:rgba(255,255,255,.94);border-color:rgba(31,36,48,.35)}#ideas .idc .ic-tk.ic-picked{background:var(--coral-2);border-color:var(--coral-2)}
#ideas .idc .ic-on{white-space:normal;font:600 11px/1.3 S}#ideas .idc .ic-onw{align-items:flex-start;margin-top:.5rem}#ideas .idc .ic-open{border-radius:999px;background:var(--ink);font:600 12.5px/1 S;padding:.5rem .85rem}
#ideas .idc .ic-tr{margin-top:1.1rem}#ideas .idc .ic-tl{font:600 11px/1 S;letter-spacing:.1em}#ideas .idc .ic-tp{border-radius:10px;background:var(--cream)}
#ideas .copyline code,#ideas .askcard .copyline code,#ideasFixed .copyline code{border:1.5px solid var(--line);border-radius:12px;background:var(--cream);font-size:16px}
#ideas .copyline .btn,#ideas .askcard .btn,#ideasFixed .copyline .btn{border-radius:999px;background:var(--ink);font:600 14px/1 S;padding:0 1.4rem}
#ideas .tcard{border-radius:18px}
.ic-bar{border-radius:18px;border-left:0;background:var(--paper);box-shadow:0 0 0 1.5px #F6CDBB;font-family:S}.ic-bar *{font-family:S}.ic-bar img{border-radius:6px}
#ideasFixed .ibar .btn{border-radius:999px;background:var(--coral-2);font:600 14px/1 S;padding:.85rem 1.4rem}
@media(max-width:700px){#ideas .idc .ic-list{grid-template-columns:repeat(3,minmax(0,1fr))}}
""".replace("S;", _H + ";").replace("S}", _H + "}").replace("S!", _H + "!") + _BOXES.replace(".R ", "#ideasFixed ")

IDEAS = """
:root{--bg:#FAFAF6;--card:#fff;--ink:#1F2430;--ink-2:#646B78;--line:rgba(31,36,48,.12);--orange:#D4643F;--sans:H}
body{background:#FAFAF6;font:400 16px/1.55 H;-webkit-font-smoothing:antialiased}
.wrap{max-width:1180px;padding:0 clamp(16px,4vw,40px) 140px}
.eyebrow{font:600 11px/1.3 H;letter-spacing:.14em;text-transform:uppercase;color:#D4643F;margin:3.2rem 0 .6rem}
h1{font:700 clamp(34px,5vw,56px)/1.02 H;letter-spacing:-.01em}h1 span,h1 em{font-style:normal;color:#D9603A}
h2,h3,.idea h3,.tcard h3,.getnew h2,.box h3{font-family:H!important;font-weight:700!important;letter-spacing:-.01em}
.lede{font-size:clamp(16px,1.4vw,18px);color:var(--ink-2);max-width:42em;margin:.6rem 0 1.3rem}
.btn{font:700 14px/1 H!important;border-radius:999px;background:var(--ink);padding:.8rem 1.3rem}.btn:hover{background:#D4643F}#newBtn{padding:.85rem 1.4rem;transition:background .15s}.bar .btn{background:#D4643F;padding:.85rem 1.4rem;transition:background .15s}.bar .btn:hover{background:#BC5230}
.grid{grid-template-columns:repeat(4,minmax(0,1fr));gap:18px;margin-top:1.6rem}@media(max-width:1000px){.grid{grid-template-columns:repeat(auto-fill,minmax(220px,1fr))}}
.idea{border-radius:0;overflow:hidden;border:0;background:#FDFBF7;box-shadow:0 0 0 1px #E9E4DA;transition:box-shadow .25s,transform .25s}.idea:hover{box-shadow:0 0 0 2px #F07F5A,0 10px 30px rgba(31,36,48,.08)}.idea.on{box-shadow:0 0 0 2.5px #D4643F}
.tick{border-color:rgba(31,36,48,.35)}.tx{padding:16px 18px 20px}
.tag{border-radius:0;padding:3px 10px;font:500 12px/1.4 H;background:#FCE6DD;border-color:#FCE6DD}.tag.feel{background:transparent;border-color:rgba(31,36,48,.2)}.tag.film{background:var(--ink);border-color:var(--ink)}
.idea h3{font-size:20px;line-height:1.15}.idea p{font-size:14.5px}.see{font-family:H}
.idea .openit{border-radius:999px;background:var(--ink);font:600 13px/1 H}.idea .oncal{font:600 12.5px/1.3 H}
.tcard{border-radius:0;border:0;background:#FDFBF7;box-shadow:0 0 0 1px #E9E4DA}.tcard.on{box-shadow:0 0 0 2.5px #D4643F}.snd{border-radius:0;background:#FAFAF6}
.trend h2{font-size:30px;line-height:1.1}.trend{margin-top:3.6rem!important;padding-top:2.4rem;border-top:1.5px solid #E4DFD5}.trend .tnote{max-width:46em}#trideas{margin-top:.4rem}#trideas:empty{display:none}.trday{font:600 11.5px/1.3 H;color:var(--ink-2);margin:0 0 .5rem}.trend .trline{margin-top:1.8rem}.trend h2 span{color:#D9603A}
.copyline code{border:1.5px solid var(--line)!important;border-radius:0;background:#FAFAF6!important;font:500 16px/1.3 H!important}
.getnew{margin-top:1.4rem!important;border-radius:0!important;background:#FDFBF7!important;border:0!important;box-shadow:0 0 0 1.5px #F6CDBB}
.bar{background:var(--ink);font-family:H}
html .tag.k-reel{--t:#FBE0D4;--i:#B8451F;--s:#D9603A}html .tag.k-carousel{--t:#DFEAF1;--i:#2F5A77;--s:#3F6E8C}html .tag.k-stories{--t:#F7E1EA;--i:#9E4469;--s:#C26A8D}
html .tag[class*=" k-"]{background:var(--t);border-color:var(--t);color:var(--i);font-weight:700;font-size:10.5px;line-height:1.7;letter-spacing:.07em;text-transform:uppercase}html .tag.tr{background:none;border-color:#EDBBA5}
""".replace("H;", _H + ";").replace("H}", _H + "}").replace("H!", _H + "!") + _BOXES.replace(".R ", "")

SINGLE_IDEAS = IDEAS + """
.wrap .lede{max-width:none}.ihead{display:block;padding-top:0}.ihead::before{content:"Single posts";display:block;font-size:11px;font-weight:600;line-height:1.3;letter-spacing:.14em;text-transform:uppercase;color:#D4643F;margin:3.2rem 0 .6rem}.ihead h1{margin:0}
.inew{border-radius:999px;background:#1F2430;font-size:14px;padding:.85rem 1.4rem;margin:0 0 .6rem;transition:background .15s}.inew:hover{background:#D4643F}.wrap .lede[hidden]+.inew{margin-top:1.1rem}
.wrap{padding-top:22px}.idea .tx{gap:8px;padding:16px 18px 20px}.idea .tick{border-color:rgba(31,36,48,.35)}.idea.on .tick{border-color:#1F2430}.idea.placed .tick{border-color:#2F7D4F}.idea.placed{box-shadow:0 0 0 1px #E9E4DA}.os{background:#FAFAF6;border-left-color:#F0A587}.oncal a{border-radius:999px;background:#1F2430}.saved2 h2{margin-top:2.2rem}.saved2+*,.saved2 .grid{margin-top:.8rem}
"""

LIBRARY = """
:root{--sans:H}
h1{font:700 40px/42px H;letter-spacing:-.01em}h1 em{color:#D9603A}
.wrap{max-width:1132px;box-sizing:border-box;padding-left:16px;padding-right:16px}header.head{padding:12px 0 0}header.head .lede{max-width:none;font-size:15px;line-height:21.75px;margin:-3px 0 0;color:var(--ink-2)}
.tab,.btn{font-weight:700}
#grid{display:block}#grid .lbx{display:grid;grid-template-columns:repeat(auto-fill,minmax(92px,1fr));gap:14px 10px;align-items:start;background:#fff;border-radius:22px;padding:18px 20px 20px;margin:0 0 20px;box-shadow:0 0 0 1.5px #F6CDBB,0 10px 30px rgba(31,36,48,.07)}
#grid .lbx .month{grid-column:1/-1;margin:0 0 2px;border-radius:0;overflow:visible;font:700 17px/1.2 H;color:var(--ink)}
#grid .t .im{border-radius:12px}.tools .shootsel,.ask{background-color:#fff}
""".replace("H;", _H + ";").replace("H}", _H + "}")

KIT += """
:root{--sans:H}
header.head h1{font:700 clamp(34px,5vw,56px)/1.02 H;letter-spacing:-.01em}
.piece h2,#ideas .idc h2,#ideas .askcard h2,#ideas .askcard.slim h2{font-weight:700;letter-spacing:-.01em}.piece .cta,#ideas .idc .ic-tx b{font-weight:700}
""".replace("H;", _H + ";").replace("H}", _H + "}")

SHOOT = """
:root{--sans:H}
h1{font-weight:700!important;letter-spacing:-.01em!important}h2{font-weight:700;letter-spacing:-.01em}
html.r-on #chooser .kind{background:#fff;align-content:start;border-color:transparent;box-shadow:0 0 0 1.5px #F6CDBB,0 10px 24px rgba(31,36,48,.06);transition:box-shadow .16s,transform .16s}html.r-on #chooser .kind:hover{box-shadow:0 0 0 var(--ol,2px) #D9603A,0 14px 30px rgba(31,36,48,.18);transform:translateY(-5px)}html.r-on #chooser .kind b{font-weight:700}
@media(prefers-reduced-motion:reduce){html.r-on #chooser .kind,html.r-on #chooser .kind:hover{transform:none;transition:none}}
""".replace("H}", _H + "}")

MAIN = """
.m-light{--cream:#FAFAF6!important;--bg:#FAFAF6!important;--paper:#FDFBF7!important;--card:#FDFBF7!important;--ink:#1F2430!important;--ink-2:#646B78!important;--line:#E4DFD5!important}
.m-light body,.m-light body.gridv{background:#FAFAF6!important}
.m-light .kit,.m-light .rowc,.m-light .idea:not(.gt),.m-light .phone,.m-light .selp,.m-light .chk,.m-light .dyw,.m-light .calwrap,.m-light .what,.m-light .ft{box-shadow:0 0 0 1px #E9E4DA}
.m-light .calwrap,.m-light .phone,.m-light .selp,.m-light .chk,.m-light .dyw{background:#FDFBF7!important;border-color:transparent!important}
.m-light .day:not(.past):not(.today):not(.wknd){background:#fff}
.m-btn button.new,.m-btn .rowc .go,.m-btn .plain,.m-btn .btn,.m-btn .inew,.m-btn .cnav button,.m-btn .tabs,.m-btn .tabs button,.m-btn #chkCopy,.m-btn .didyou button,.m-btn .dd2,.m-btn .ftok,.m-btn .ftgo,.m-btn .chk button,.m-btn .phone button,.m-btn .openit,.m-btn .tab{border-radius:999px!important}
.m-btn .cnav button,.m-btn .rowc .go,.m-btn .plain,.m-btn .didyou button:not(.yes),.m-btn .ftok{border:1.5px solid rgba(31,36,48,.22)!important}
.m-btn .calendar .tabs,.m-btn .tabs{overflow:hidden}.m-btn .find,.m-btn input[type=text],.m-btn input[type=search],.m-btn .ign input,.m-btn code,.m-btn .shootsel{border-radius:14px!important}.m-btn .ign{border-radius:14px!important;overflow:hidden}.m-btn .ign>*,.m-btn .ign input,.m-btn #igName{border-radius:14px!important}.m-btn .ign button,.m-btn .ign~button,.m-btn #igGo{border-radius:999px!important}.m-btn .ign{gap:8px}
.m-btn button.new:hover,.m-btn .inew:hover{background:#1F2430!important}
.m-btn .kit .more{border-radius:50%}
.m-card .kit,.m-card .rowc,.m-card .calwrap,.m-card .phone,.m-card .selp,.m-card .chk,.m-card .dyw,.m-card .didyou,.m-card .what,.m-card .ft,.m-card .kit .menu{border-radius:18px!important}
.m-card .kit .ims,.m-card .kit .pic{border-radius:18px 18px 0 0;overflow:hidden}.m-card .rowc .ims span{border-radius:10px}.m-card .rowc{padding:12px 16px 12px 12px}
.m-card .kit .tx{padding:11px 14px 14px}.m-card .kit .menu{overflow:hidden}
.m-card .idea:not(.gt){border-radius:18px!important;overflow:hidden}.m-card .tag,.m-card .kit .made span:not(.none){border-radius:999px;padding-left:9px;padding-right:9px}
.m-card .month{border-radius:12px;overflow:hidden}.m-card .phone{overflow:hidden}.m-card .ft{border-left:0!important}.m-card .ft .ftp{border-radius:12px}
.m-card .post{border-radius:10px}.m-card .nudge{border-left:0!important;border-radius:14px}.m-light .nudge{box-shadow:0 0 0 1px #E9E4DA;background:#FDFBF7!important}
.m-card .os,.m-card .snd{border-radius:10px}
.m-pop{--paper:#fff!important;--card:#fff!important}
.m-pop .kit,.m-pop .rowc,.m-pop .idea:not(.gt),.m-pop .calwrap,.m-pop .phone,.m-pop .selp,.m-pop .chk,.m-pop .dyw,.m-pop .nudge,.m-pop .what,.m-pop .ft{background:#fff!important;box-shadow:0 0 0 1px rgba(31,36,48,.05),0 2px 5px rgba(31,36,48,.05),0 12px 28px rgba(31,36,48,.10)!important;transition:box-shadow .18s,transform .18s}
.m-out .kit,.m-out .rowc,.m-out .idea:not(.gt),.m-out .calwrap,.m-out .phone,.m-out .selp,.m-out .chk,.m-out .dyw,.m-out .nudge,.m-out .what,.m-out .ft{box-shadow:0 0 0 1.5px #F6CDBB,0 10px 30px rgba(31,36,48,.07)!important}
.m-pop .kit,.m-pop .rowc,.m-pop .idea:not(.gt),#grid .t .im{transition:box-shadow .16s,transform .16s,opacity .16s}
html.m-pop .kit:hover,html.m-pop .kit:focus-visible,html.m-pop .rowc:hover,html.m-pop .rowc:focus-visible,html.m-pop .idea:not(.gt):hover{box-shadow:0 0 0 var(--ol,2px) #D9603A,0 16px 36px rgba(31,36,48,.18)!important;z-index:2}
html.m-pop .rowc{position:relative}#grid .t:hover .im,#grid .t:focus-visible .im{box-shadow:0 0 0 var(--ol,2px) #D9603A,0 10px 22px rgba(31,36,48,.2)}
html.h-up .kit:hover,html.h-up .kit:focus-visible,html.h-up .idea:not(.gt):hover,html.h-up #grid .t:hover .im{transform:translateY(-6px)}html.h-up .rowc:hover{transform:translateY(-3px)}
@media(prefers-reduced-motion:reduce){html.h-up .kit,html.h-up .rowc,html.h-up .idea,html.h-up #grid .t .im{transform:none!important;transition:none!important}}
#cal .fthow{margin-bottom:22px}
.m-light #cal .post{transition:box-shadow .16s,transform .16s}.m-light #cal .post:hover,.m-light #cal .post:focus-visible{outline:0;box-shadow:0 0 0 var(--ol,2px) #D9603A,0 10px 22px rgba(31,36,48,.22);transform:translateY(-4px);z-index:2}
.m-light #cal .post:active{transform:none}.m-light #cal .day.hov:hover:not(:has(.post:hover)){background:#FDEEE5!important;box-shadow:inset 0 0 0 var(--ol,2px) #D9603A}.m-light #cal .day.hov:hover:not(:has(.post:hover)) .plus{color:#D9603A;font-size:22px}
.g3 .gt img{transition:filter .15s}.g3 .gt{transition:opacity .15s}.g3:not(.moving) .gt[data-id]:not(.sel):hover::after{box-shadow:none}
.g-dark .g3:not(.moving) .gt:not(.feed):hover::after{content:"";position:absolute;inset:0;pointer-events:none;background:rgba(20,22,30,.36)}
html .kit .kind,html .kit .made span:not(.none){--c:#D9603A}html .kit .kind.k-carousel,html .kit .made span.k-carousel:not(.none){--c:#3F6E8C}html .kit .kind.k-stories,html .kit .made span.k-stories:not(.none){--c:#C26A8D}
.m-pop .kit .kind{color:var(--c);font:600 10.5px/1.3 S;letter-spacing:.08em;margin:0 0 3px}.m-pop .kit .nm{min-height:0}.m-pop .kit .nm b{font:700 13px/1.3 S;letter-spacing:-.01em}.m-pop .kit .meta{font-size:11.5px}.m-pop .kit .made span:not(.none){color:var(--c);border-color:currentColor;font-weight:600;background:#fff}
.k-small .kit{padding:8px}.k-small .kit .ims{display:block;position:relative;aspect-ratio:4/5;overflow:visible!important;background:none}.k-small .kit .ims span{border-radius:12px}.k-small .kit .ims span:first-child{position:relative;z-index:2;height:100%}
.k-small .kit .ims span:nth-child(n+2){display:none}.k-small .kit .ims img{object-position:center 30%}.k-small .kit .tx{padding:9px 4px 6px}.k-small .kit .more{top:14px;right:14px;z-index:3}.k-small .kit .menu{top:48px;right:18px;z-index:4}
.k-small .grid:has(>.kit){gap:16px 12px!important}@media(min-width:1001px){.k-small .grid:has(>.kit){grid-template-columns:repeat(6,minmax(0,1fr))}}
html.s-rows .grid:has(>.kit){grid-template-columns:repeat(3,minmax(0,1fr));gap:12px!important}@media(max-width:900px){html.s-rows .grid:has(>.kit){grid-template-columns:repeat(2,minmax(0,1fr))}}
html.s-rows .kit{display:grid;grid-template-columns:72px minmax(0,1fr);align-items:center;border-radius:16px!important}html.s-rows .kit .pic{border-radius:16px 0 0 16px!important;height:90px;aspect-ratio:auto}html.s-rows .kit .play{width:26px;height:26px;font-size:10px}
html.s-rows .kit .tx{padding:8px 38px 8px 14px}html.s-rows .kit .from{display:none}html.s-rows.h-up .kit:hover{transform:translateY(-3px)}html.s-rows .kit .more{background:none}
@media(prefers-reduced-motion:reduce){.m-light #cal .post{transition:none;transform:none!important}}
.m-pop .kit,.m-pop .rowc{outline:0!important}.m-pop .rowc{margin-bottom:20px}
.m-pop .kits,.m-pop .grid:has(>.kit){gap:16px!important}
html .tag.k-reel{--t:#FBE0D4;--i:#B8451F;--s:#D9603A}html .tag.k-carousel{--t:#DFEAF1;--i:#2F5A77;--s:#3F6E8C}html .tag.k-stories{--t:#F7E1EA;--i:#9E4469;--s:#C26A8D}
html .tag[class*=" k-"]{background:var(--t);border-color:var(--t);color:var(--i);font-weight:700;font-size:10.5px;line-height:1.7;letter-spacing:.07em;text-transform:uppercase}html .tag.tr{background:none;border-color:#EDBBA5}
.m-pop .kit .made{gap:3px 9px}html.m-pop .kit .made span:not(.none){border:0;padding:0;border-radius:0!important;background:none;font:600 10.5px/1.35 S;letter-spacing:.08em;text-transform:uppercase}
.k-small .kit .tx{display:flex;flex-direction:column;gap:5px;padding:11px 6px 9px}.k-small .kit .meta{display:none}.k-small .kit .nm b{font:700 14px/1.25 S;letter-spacing:-.01em}.k-small .kit .made{margin:0;gap:3px 10px}
html.k-small .kit .made .none{font:600 10.5px/1.35 S;letter-spacing:.08em;text-transform:uppercase;color:#8A8F99;padding:0}
@media(min-width:1001px){html.k-five .grid:has(>.kit){grid-template-columns:repeat(5,minmax(0,1fr));gap:18px 16px!important}}html.k-five .kit{padding:10px}html.k-five .kit .nm b{font-size:15px}
html.k-sq .kit,html.k-sq .kit:hover,html.k-sq .rowc,html.k-sq .kit .ims,html.k-sq .kit .ims span,html.k-sq .rowc .ims span,html.k-sq .kit .menu{border-radius:0!important}
html.c-line #cal .month,html.c-line #cal .day,html.c-line #cal .dow,html.c-line #cal .dows>*{border-color:#D3CCBF!important}html.c-line #cal .post{box-shadow:0 0 0 1px #D9D2C5,0 2px 6px rgba(31,36,48,.08)}html.c-line #cal .post:hover{box-shadow:0 0 0 2px #D9603A,0 10px 22px rgba(31,36,48,.22)!important}
html.k-sq .kit,html.k-sq .kit:hover,html.k-sq .kit:focus-visible,html.k-sq .kit .pic,html.k-sq .kit .ims,html.k-sq .kit .ims span,html.k-sq .rowc,html.k-sq .rowc .ims span,html.k-sq .kit .menu,html.k-sq .find,html.k-sq input[type=search],html.k-sq .kit input.rn{border-radius:0!important}
html[class] #cal{margin-top:34px}html[class] .gp .gph{padding-top:12px}html[class] #cal .calhead h2,html[class] .gp .gph h2{font-size:40px;line-height:42px}
html[class] #calsay,html[class] .gph .glede{font-size:15px;line-height:21.75px;margin:6px 0 0;color:var(--ink-2)}html[class] .gph .glede{margin-bottom:15px}
html.k-sq :is(.calwrap,.month,.post,.nudge,.phone,.selp,.chk,.dyw,.didyou,.ft,.ftp,.what,.lbx,.shootsel,.ask,.ask textarea,.askline span,.ign,.ign input,code,.os,.snd,.idea:not(.gt)),html.k-sq #grid .t .im,html.k-sq #igName{border-radius:0!important}html.k-sq .phone,html.k-sq .calwrap{overflow:visible}
""".replace(" S;", " " + _H + ";")

HOME = """
html.h-off{--ink:#1F2430;--ink-2:#646B78;--line:#E4DFD5}
html.h-off{--cream:#FAFAF6}
html.h-off{--paper:#FDFBF7;--tan:#F3EEE4}
html[class*="h-"] #ayCard{background:var(--paper)!important}
html.h-off :is(.pq,#ayCard):not(:hover){box-shadow:0 0 0 1px #E9E4DA}
html.h-soft .hv:hover,html.h-soft #ayCard:hover,html.h-soft #ayCard:focus-within{box-shadow:inset 0 0 0 2px #F6CDBB!important}
"""

BACKUPS = """
html.b-new{--cream:#FAFAF6;--paper:#fff;--ink:#1F2430;--ink-2:#646B78;--line:#E4DFD5;--sand-l:#F3EEE4;--coral-l:#FCE6DD}
html.b-new .wrap{max-width:1180px;padding:0 40px 64px}@media(max-width:700px){html.b-new .wrap{padding:0 18px 48px}}
html.b-new .head{margin-top:32px}html.b-new h1{font-size:40px;line-height:42px}@media(max-width:600px){html.b-new h1{font-size:32px;line-height:36px}}
html.b-new .new,html.b-new .srow .acts button,html.b-new .chips button,html.b-new .job .acts button,html.b-new .srow .rsave{border-radius:999px}
html.b-new .new{padding:13px 20px}html.b-new .new:hover{background:#1F2430}html.b-new .srow .acts button{padding:9px 13px}
html.b-new .srow .acts .fol{border-color:rgba(31,36,48,.22)}html.b-new .srow .acts .fol:hover{border-color:#1F2430}
html.b-new .where,html.b-new .step{box-shadow:0 0 0 1px #E9E4DA}
html.b-new .find,html.b-new .chips button{border-color:#DDD7CB}
html.b-new .month{border-bottom:0;padding-bottom:12px}
html.b-new .rows{background:#fff;box-shadow:0 0 0 1.5px #F6CDBB,0 10px 30px rgba(31,36,48,.07)}
html.b-new .srow{padding:14px 18px;border-bottom:1px solid #EDE8DF;transition:box-shadow .16s}html.b-new .srow:last-child{border-bottom:0}
html.b-new .srow:hover,html.b-new .srow:focus-within{background:#fff;box-shadow:0 0 0 2px #D9603A;position:relative;z-index:1}
"""

REPORT = """
:root{--sans:H;--coral:#D9603A;--coral-2:#D9603A}
.wrap{max-width:1164px}.nv{margin-bottom:0}body{padding-bottom:72px}
.rp-back{display:inline-block;margin:26px 0 0;font:400 13px/1.4 var(--sans);color:var(--ink-2);text-decoration:underline;text-underline-offset:3px}.rp-back:hover{color:var(--coral)}
.rp-back::before{content:"\\2190\\00a0 "}.wrap.hero{padding:24px clamp(16px,3vw,32px) clamp(1.6rem,3vw,2.4rem)}.wrap .wrap{padding-left:0;padding-right:0}
.h1,.opts .h2,.stat b,.big-ok,.card h3,.problems h2,.two-box h3,.nx-line b,.nx2-t b,.nx2-new b,.opt-q{font-weight:700;letter-spacing:-.01em}
.hero .h1:not(.bad){font-size:clamp(30px,4vw,48px);line-height:1.08}
.talk,.shoot,.next-step,.e3,.nx,.nx2,.nx2-new,.card,.opt,.problems,.note,.big .card,.two-box,.two-drv,.two-fold,.two-fold .frow,.two-fold input,.where-card .path,.queue .pick,.peeks-ask,.peeks-ask input,.peeks-more,.name input,.fl-ed input,.fl-val code,.copy-text,.bar-k,.bar-k *,.two-bar,.legend i{border-radius:0!important}
.name .go{border-radius:999px!important}
""".replace("--sans:H", "--sans:" + _H)

_BASE = "m-light m-btn m-card m-pop h-up"
WEARS = {"/backups": "b-new", "/make-posts": _BASE + " m-out k-small k-five k-sq", "/single-posts": _BASE + " s-rows k-sq", "/calendar": _BASE + " m-out g-dark c-line k-sq", "/library": _BASE + " m-out k-sq", "/reel.html": "r-on", "/home": "h-off h-soft"}


def dress(text, path):
    c = WEARS.get(path)
    return text.replace("<html lang='en'>", "<html lang='en' class='" + c + "'>", 1) if c else text
