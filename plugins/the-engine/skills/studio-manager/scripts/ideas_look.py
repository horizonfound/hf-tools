#!/usr/bin/env python3
"""The look of Nicole's approved ideas-and-calendar mock-up (round 8, Dec 2), as the pages draw it (v38 section 5).

Nicole, Dec 2: "Shouldn't you be showing it exact... how we did when we made that flow?" So the ideas section, the questions,
the calendar page, its grid and the banners use the mock-up's own rules, word for word (MOCK_CSS, copied from
G PAPA › The Assistant › .studio › mockups › "ideas and calendar (Dec 2)" › round 8). The one difference allowed: the font
was the pages' font until Nicole compared them (Dec 3: "It's more spaced out. It's not as bold."): now the mock-up's own type,
"Helvetica Neue", Helvetica, Arial, everywhere this look is drawn.

scoped(prefix, rename): the same rules for a part of a page that has rules of its own (the post kit page): every rule put
under `prefix`, a few class names the page already uses renamed, the page-level rules (body, the top bar, the path, the
mock-up label) left out.
"""
import re

import look

MOCK_CSS = r"""
:root{--bg:#EDEAE4;--card:#F5F3EF;--ink:#16161A;--ink-2:#55545A;--line:#D8D3CA;--orange:#D9603A;--white:#fff}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 "Helvetica Neue",Helvetica,Arial,sans-serif}
.wrap{max-width:1180px;margin:0 auto;padding:22px 16px 140px}
.top{display:flex;justify-content:space-between;align-items:center;border-bottom:1.5px solid var(--ink);padding-bottom:10px;font-size:12px;letter-spacing:.04em}
.top b{color:var(--orange)}
.crumb{font-size:13px;color:var(--ink-2);margin:22px 0 6px}.crumb u{color:var(--ink)}
h1,h2,h3{font-weight:700;letter-spacing:-.01em;margin:0}
h1{font-size:clamp(34px,5vw,56px);line-height:1.02}
h1 span,h2 span{color:var(--orange)}
h2{font-size:clamp(26px,3.4vw,38px);line-height:1.05}
.lede{font-size:17px;color:var(--ink-2);max-width:640px;margin:10px 0 24px}
.mock{display:inline-block;background:var(--ink);color:#fff;font-size:11px;padding:3px 8px;letter-spacing:.06em;margin-bottom:14px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:16px}
.idea{background:var(--card);border:1.5px solid transparent;cursor:pointer;display:flex;flex-direction:column;position:relative;transition:border-color .15s}
.idea:hover{border-color:var(--line)}
.idea.on{border-color:var(--ink)}
.pic{aspect-ratio:4/5;background:#ddd center/cover no-repeat;position:relative;display:flex}
.pic .half{flex:1;background:center/cover no-repeat}
.pic.film{background:repeating-linear-gradient(135deg,#E4E0D8 0 12px,#EAE6DF 12px 24px);display:grid;place-items:center;color:var(--ink-2);font-size:13px;text-align:center}
.pic.film .cam{font-size:34px;display:block;margin-bottom:6px}
.tick{position:absolute;top:10px;right:10px;width:30px;height:30px;border-radius:50%;background:rgba(255,255,255,.92);border:1.5px solid var(--ink);display:grid;place-items:center;font-size:16px;font-weight:700}
.idea.on .tick{background:var(--orange);border-color:var(--orange);color:#fff}
.tx{padding:14px 16px 16px;display:flex;flex-direction:column;gap:8px;flex:1}
.tags{display:flex;flex-wrap:wrap;gap:6px}
.tag{font-size:11.5px;border:1px solid var(--ink);padding:2px 7px}
.tag.feel{border-color:var(--line);color:var(--ink-2)}
.tag.film{background:var(--ink);color:#fff}
.idea h3{font-size:21px;line-height:1.12}
.idea p{margin:0;color:var(--ink-2);font-size:14px}
.see{margin-top:auto;font-size:13px;text-decoration:underline;color:var(--ink);background:none;border:0;padding:4px 0 0;text-align:left;cursor:pointer;font-family:inherit}
.strip{display:none;gap:4px;overflow-x:auto;padding-top:6px;padding-bottom:6px}
.strip img{height:74px;flex:0 0 auto}
.strip::-webkit-scrollbar{height:6px}.strip::-webkit-scrollbar-track{background:transparent}.strip::-webkit-scrollbar-thumb{background:#B9B3A8;border-radius:3px}
.exnote{display:none;font-size:12px;color:var(--ink-2);padding-top:4px}
.idea.open .exnote,.tcard.open .exnote{display:block}
.tcard{cursor:pointer;position:relative;border:1.5px solid transparent;border-left:4px solid var(--orange)}
.tcard.on{border-color:var(--ink);border-left-color:var(--orange)}
.tcard .tick{top:14px;right:14px}
.tcard.on .tick{background:var(--orange);border-color:var(--orange);color:#fff}
.snd{font-size:13.5px;margin:0 0 10px;padding:8px 10px;background:var(--card)}
.snd b{font-size:12px;letter-spacing:.03em;text-transform:uppercase;margin-right:6px}
.steps{display:none;margin:4px 0 10px;padding-left:18px;font-size:13.5px;color:var(--ink)}
.steps li{margin-bottom:4px}
.tcard.open .steps,.tcard.open .strip{display:flex}
.tcard.open .steps{display:block}
.fade{font-size:12px;color:var(--orange);margin-bottom:6px}
.mk{font-size:13.5px;margin:0 0 8px;color:var(--ink)}
.mk b{display:block;font-size:11px;letter-spacing:.05em;text-transform:uppercase;color:var(--ink-2);margin-bottom:1px}
.post.tr{border-color:var(--ink)}
.post.tr small{color:var(--orange)}
.idea.open .strip{display:flex}
.trend{margin-top:56px}
.tgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:16px;margin-top:16px}
.tcard{background:var(--white);padding:18px 18px 16px}
.tcard .what{font-size:12px;color:var(--orange);font-weight:700;letter-spacing:.03em;text-transform:uppercase}
.tcard h3{font-size:19px;margin:4px 0 8px}
.tcard p{margin:0 0 10px;color:var(--ink-2);font-size:14px}
.tcard .src{font-size:12px;color:var(--ink-2)}.tcard .src a{color:var(--ink-2)}
.tnote{font-size:13px;color:var(--ink-2);margin-top:6px}
.bar{position:fixed;left:0;right:0;bottom:0;background:var(--ink);color:#fff;padding:14px 16px;display:flex;justify-content:center;gap:18px;align-items:center;transform:translateY(110%);transition:transform .2s}
.bar.show{transform:none}
.btn{background:var(--orange);color:#fff;border:0;padding:12px 20px;font:700 15px "Helvetica Neue",Helvetica,Arial,sans-serif;cursor:pointer}
.btn.ghost{background:transparent;border:1.5px solid var(--ink);color:var(--ink)}
.ask{position:fixed;inset:0;background:rgba(22,22,26,.45);display:none;place-items:center;padding:16px}
.ask.show{display:grid}
.box{background:var(--card);max-width:480px;width:100%;padding:26px}
.box h3{font-size:24px;margin-bottom:8px}
.box p{color:var(--ink-2);margin:0 0 18px}
.opt{display:block;width:100%;text-align:left;background:#fff;border:1.5px solid var(--line);padding:14px 16px;margin-bottom:10px;cursor:pointer;font:15px "Helvetica Neue",Helvetica,Arial,sans-serif}
.opt b{display:block;font-size:16px}.opt span{color:var(--ink-2);font-size:13.5px}
.opt:hover{border-color:var(--ink)}
.cal{margin-top:56px;display:none}
.cal.show{display:block}
.calhead{display:flex;justify-content:space-between;align-items:end;flex-wrap:wrap;gap:12px;margin-bottom:14px}
.calhead .small{color:var(--ink-2);font-size:14px}
.month{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:4px}
.dow{font-size:12px;color:var(--ink-2);padding:0 4px 4px;font-weight:700}
.day{background:var(--card);min-height:116px;padding:6px;display:flex;flex-direction:column;gap:5px}
.day.past{opacity:.45}
.day.today{outline:2px solid var(--orange);outline-offset:-2px}
.day .n{font-size:12px;font-weight:700}
.day .n i{font-style:normal;color:var(--orange);font-weight:400;margin-left:4px}
.day.over{background:#fff;outline:2px dashed var(--ink);outline-offset:-2px}
.post{display:flex;gap:6px;background:#fff;padding:4px;cursor:grab;border:1px solid var(--line);align-items:center}
.post img,.post .fi{width:30px;height:38px;object-fit:cover;flex:0 0 auto}
.post .fi{background:repeating-linear-gradient(135deg,#E4E0D8 0 6px,#EAE6DF 6px 12px)}
.post b{font-size:11.5px;line-height:1.2;display:block}
.post small{font-size:10.5px;color:var(--ink-2)}
.post.had{background:#F0EDE7;cursor:default}
.post.new{border-color:var(--orange)}
.why{font-size:12.5px;color:var(--ink-2);margin-top:12px}
.more{margin-top:40px}
.more ul{list-style:none;padding:0;margin:10px 0 0;display:flex;flex-wrap:wrap;gap:8px}
.more li{background:var(--card);padding:8px 12px;font-size:14px}
.toast{position:fixed;left:50%;bottom:80px;transform:translateX(-50%);background:var(--ink);color:#fff;padding:10px 16px;font-size:14px;display:none}
@media (max-width:700px){.day{min-height:90px}.post b{font-size:10px}.post small{display:none}.post img,.post .fi{width:22px;height:28px}}

/* ---- round 3: the calendar */
:root{--reel:#D9603A;--carousel:#3F6E8C;--stories:#C26A8D;--trend:#B8892B}
.legend{display:flex;flex-wrap:wrap;gap:14px;font-size:13px;color:var(--ink-2);margin-top:8px}
.legend span{display:inline-flex;align-items:center;gap:6px}
.legend i{width:12px;height:12px;border-radius:3px;display:inline-block}
.calwrap{background:var(--white);padding:14px;border:1px solid var(--line)}
.mtitle{font-size:22px;font-weight:700;letter-spacing:-.01em;margin:0 0 10px}
.month{gap:0;border-top:1px solid var(--line);border-left:1px solid var(--line)}
.dow{padding:8px 8px 6px;font-size:11px;letter-spacing:.06em;text-transform:uppercase;border-right:1px solid var(--line);border-bottom:1px solid var(--line);background:var(--card)}
.day{background:#fff;min-height:128px;padding:8px;gap:6px;border-right:1px solid var(--line);border-bottom:1px solid var(--line)}
.day.wknd{background:#FBFAF8}
.day.past{opacity:1;background:#F7F5F1}.day.past .n{color:#B5B0A7}
.day.today{outline:none;background:#FDEEE5}   /* Dec 11 (Nicole): a soft color so today is easy to find */
.day .n{font-size:13px;font-weight:700;display:flex;align-items:center;gap:6px;flex-wrap:wrap}
.day .n .d{width:24px;height:24px;display:inline-grid;place-items:center;border-radius:50%}
.day.today .n .d{background:var(--orange);color:#fff}
.day .n .mo{font-size:11px;color:var(--ink-2);font-weight:400;text-transform:uppercase;letter-spacing:.04em}
.day .n i{font-size:10.5px;color:var(--ink-2);font-weight:400;font-style:normal;background:var(--card);padding:1px 6px;border-radius:10px;margin-left:0}
.day .tdy{font-size:10.5px;color:var(--orange);font-weight:700;letter-spacing:.04em;text-transform:uppercase}
.post{display:block;padding:0;border:0;background:#fff;border-radius:6px;overflow:hidden;box-shadow:0 1px 0 rgba(0,0,0,.04),0 0 0 1px var(--line);position:relative;cursor:grab}
.post:hover{box-shadow:0 4px 14px rgba(0,0,0,.10),0 0 0 1px var(--line)}
.post .ph{height:58px;background:center 30%/cover no-repeat;background-color:#EDE9E2}
.post .ph.fi{background:repeating-linear-gradient(135deg,#E9E5DE 0 8px,#F0EDE7 8px 16px)}
.post .pt{padding:6px 8px 7px;border-top:3px solid var(--c)}
.post .ty{display:block;font-size:10px;font-weight:700;letter-spacing:.05em;text-transform:uppercase;color:var(--c);margin-bottom:2px}
.post b{font-size:12px;line-height:1.25;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;font-weight:700}
.post small{display:none}
.post.t-reel{--c:var(--reel)}.post.t-carousel{--c:var(--carousel)}.post.t-stories{--c:var(--stories)}.post.t-trend{--c:var(--trend)}
.post.had{cursor:default;opacity:.85}
.post.had .ph{height:0}
.post.had .ex{display:block;font-size:10px;color:var(--ink-2);margin-top:2px}
.post .ex{display:none}
.post.tr .pt{background:#FBF6EA}
.more h3{font-size:24px}
.lgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:12px;margin-top:12px}
.lcard{background:var(--card);display:flex;gap:10px;align-items:center;padding:8px}
.lcard .ph{width:56px;height:70px;background:center/cover no-repeat;flex:0 0 auto;background-color:#E6E2DA}
.lcard .ph.fi{background:repeating-linear-gradient(135deg,#E4E0D8 0 8px,#EAE6DF 8px 16px)}
.lcard b{display:block;font-size:13.5px;line-height:1.25}
.lcard .ty{font-size:10px;font-weight:700;letter-spacing:.05em;text-transform:uppercase;color:var(--c)}
.lcard button{margin-top:6px;background:none;border:0;padding:0;font:700 12.5px "Helvetica Neue",Helvetica,Arial,sans-serif;color:var(--ink);text-decoration:underline;cursor:pointer}
.lcard.t-reel{--c:var(--reel)}.lcard.t-carousel{--c:var(--carousel)}.lcard.t-stories{--c:var(--stories)}
@media (max-width:700px){.day{min-height:96px;padding:4px}.post .ph{height:34px}.post b{font-size:10px}.post .ty{font-size:8.5px}.post .pt{padding:4px 5px}}

/* ---- round 6: stages, drafts, the drawer, the grid */
.post .st{display:block;font-size:10px;margin-top:3px;color:var(--ink-2)}
/* round 13 (Nicole, Dec 4: "it is technically a draft"): no hazy look for a post whose draft isn't made yet */
.post.s-draft .st{color:var(--c);font-weight:700}
.post.s-ready .st{color:#2F7D4F;font-weight:700}
.post.s-posted .st{color:#2F7D4F;font-weight:700}
.post.s-posted::after{content:"✓";position:absolute;top:6px;right:6px;width:20px;height:20px;border-radius:50%;background:#2F7D4F;color:#fff;font-size:12px;display:grid;place-items:center}
.post.flash{animation:fl .6s}
@keyframes fl{0%{transform:scale(1)}40%{transform:scale(1.06)}100%{transform:scale(1)}}
.stages{display:flex;flex-wrap:wrap;gap:14px;font-size:12.5px;color:var(--ink-2);margin-top:6px}
.stages span{display:inline-flex;align-items:center;gap:6px}
.stages em{font-style:normal;display:inline-block;width:22px;height:14px;border-radius:3px;background:#fff;border:1px solid var(--line)}
.stages em.i{border:1.5px dashed var(--ink-2);opacity:.6}
.stages em.p{background:#2F7D4F;border-color:#2F7D4F}
.nudge{display:none;background:var(--white);border-left:4px solid var(--orange);padding:12px 14px;margin:0 0 12px;font-size:14.5px;align-items:center;gap:12px;flex-wrap:wrap}
.nudge.show{display:flex}
.nudge button{background:none;border:0;padding:0;font:700 14px "Helvetica Neue",Helvetica,Arial,sans-serif;text-decoration:underline;cursor:pointer;color:var(--ink)}
.tabs{display:inline-flex;border:1.5px solid var(--ink);margin:4px 0 14px}
.tabs button{background:none;border:0;padding:8px 18px;font:700 14px "Helvetica Neue",Helvetica,Arial,sans-serif;cursor:pointer;color:var(--ink)}
.tabs button.on{background:var(--ink);color:#fff}
.copyline{display:flex;gap:8px;margin:6px 0 10px}
.copyline code{flex:1;background:#fff;border:1.5px solid var(--ink);padding:11px 12px;font:15px "Helvetica Neue",Helvetica,Arial,sans-serif}
.small2{font-size:13px;color:var(--ink-2)}
.mockbtn{margin-top:14px;background:none;border:1px dashed var(--ink-2);color:var(--ink-2);padding:8px 12px;font:13px "Helvetica Neue",Helvetica,Arial,sans-serif;cursor:pointer;width:100%}
.drawer{position:fixed;top:0;right:0;bottom:0;width:min(440px,100%);background:var(--card);box-shadow:-10px 0 40px rgba(0,0,0,.18);transform:translateX(105%);transition:transform .22s;z-index:20;overflow-y:auto}
.drawer.show{transform:none}
.dr{padding:22px 22px 40px}
.dr .x{float:right;background:none;border:0;font-size:26px;line-height:1;cursor:pointer;color:var(--ink)}
.dr .from{font-size:12.5px;color:var(--ink-2);margin-bottom:12px}
.dr .ty{font-size:11.5px;font-weight:700;letter-spacing:.05em;text-transform:uppercase;color:var(--c)}
.dr h3{font-size:26px;line-height:1.08;margin:4px 0 6px}
.dr .when{font-size:14px;color:var(--ink-2)}
.pill{display:inline-block;font-size:12px;font-weight:700;padding:3px 9px;border-radius:12px;margin:10px 0 4px;background:#fff;border:1px solid var(--line)}
.pill.s-idea,.pill.s-draft{color:var(--c);border-color:var(--c)}.pill.s-ready,.pill.s-posted{color:#fff;background:#2F7D4F;border-color:#2F7D4F}
.blk{background:#fff;padding:14px;margin-top:12px}
.blk h4{margin:0 0 6px;font-size:12px;letter-spacing:.05em;text-transform:uppercase;color:var(--ink-2)}
.blk p{margin:0;font-size:14px}
.dstrip{display:flex;gap:4px;overflow-x:auto;padding-top:4px}
.dstrip div{position:relative;flex:0 0 auto}
.dstrip img{height:92px;display:block}
.dstrip span{position:absolute;left:4px;top:4px;background:rgba(0,0,0,.6);color:#fff;font-size:10.5px;padding:1px 5px;border-radius:8px}
.dr .btn{width:100%;margin-top:14px}
.dr .btn.ghost{margin-top:8px}
.drawer.t-reel{--c:var(--reel)}.drawer.t-carousel{--c:var(--carousel)}.drawer.t-stories{--c:var(--stories)}.drawer.t-trend{--c:var(--trend)}
.gridview{display:none}
.gridview.show{display:block}
.ig{max-width:620px;background:#fff;padding:14px;border:1px solid var(--line)}
.ighead{display:flex;align-items:center;gap:10px;margin-bottom:12px;font-size:14px}
.ighead i{width:40px;height:40px;border-radius:50%;background:var(--card);display:inline-block}
.igg{display:grid;grid-template-columns:repeat(3,1fr);gap:3px}
.tile{aspect-ratio:4/5;background:#EEE center/cover no-repeat;position:relative;cursor:pointer;overflow:hidden}
.tile .lb{position:absolute;left:0;right:0;bottom:0;padding:16px 6px 5px;font-size:10.5px;color:#fff;background:linear-gradient(transparent,rgba(0,0,0,.6))}
.tile .lb b{display:block;font-size:11px}

.tile.s-draft{opacity:.82}
.tile.s-posted::after{content:"✓";position:absolute;top:6px;right:6px;width:20px;height:20px;border-radius:50%;background:#2F7D4F;color:#fff;font-size:12px;display:grid;place-items:center}
.tile.had{background:#E9E6E0;cursor:default;display:grid;place-items:center;text-align:center;color:var(--ink-2);font-size:11px;padding:6px}
.tile.old{background:#DCD8D0;cursor:default}
.tile .fi{position:absolute;inset:0;background:repeating-linear-gradient(135deg,#E4E0D8 0 10px,#EAE6DF 10px 20px)}
.gnote{font-size:13px;color:var(--ink-2);margin-top:10px}

/* ---- round 7: the stand-in pages, and Posted on the calendar */
.post .pk{position:absolute;top:6px;right:6px;width:24px;height:24px;border-radius:50%;background:rgba(255,255,255,.95);border:1.5px solid #2F7D4F;color:#2F7D4F;font-size:12px;display:none;place-items:center;cursor:pointer;z-index:2}
.post.s-ready .pk,.post.s-posted .pk{display:grid}
.post.s-posted .pk{background:#2F7D4F;color:#fff}
.post.s-posted::after{display:none}
.post.s-posted .ph{filter:saturate(.55)}
.post.pop .pk{animation:pop .5s}
.post .dt{position:absolute;top:5px;left:5px;width:24px;height:24px;border-radius:50%;background:rgba(255,255,255,.95);border:1px solid var(--line);color:var(--ink);font:700 11px/1 system-ui,sans-serif;letter-spacing:-1px;display:grid;place-items:center;cursor:pointer;z-index:3;opacity:0;transition:opacity .12s;padding:0}
.post:hover .dt,.post .dt[aria-expanded=true],.post .dt:focus-visible{opacity:1}
@media (hover:none){.post .dt{opacity:1}}
.offmenu{position:absolute;z-index:10000;background:#fff;border-radius:10px;box-shadow:0 10px 30px rgba(0,0,0,.18),0 0 0 1px rgba(0,0,0,.06);padding:6px;min-width:220px;font:500 14px/1.3 var(--sans,system-ui)}
.offmenu button{display:flex;align-items:center;width:100%;text-align:left;background:none;border:0;padding:9px 10px;border-radius:7px;cursor:pointer;font:inherit;color:var(--ink)}
.offmenu button:hover{background:#F3F1EC}
.offmenu button.rm{color:#B3402A}
.offmenu button[disabled]{opacity:.45;cursor:default;background:none}
.offmenu .why{font-size:12px;color:var(--ink-2);padding:2px 10px 8px;max-width:230px}
.offtoast{position:fixed;left:50%;bottom:28px;transform:translateX(-50%);z-index:10001;background:#1F2430;color:#fff;border-radius:10px;padding:11px 14px;font:500 14px/1.3 var(--sans,system-ui);display:flex;gap:14px;align-items:center;box-shadow:0 8px 24px rgba(0,0,0,.2);max-width:calc(100vw - 32px)}
.offtoast button{background:none;border:0;color:#F7A98C;font:700 14px var(--sans,system-ui);cursor:pointer;padding:0;flex:0 0 auto}
@keyframes pop{0%{transform:scale(.6)}60%{transform:scale(1.35)}100%{transform:scale(1)}}
.page{position:fixed;inset:0;background:var(--bg);z-index:30;overflow-y:auto;display:none}
.page.show{display:block}
.pg{max-width:1100px;margin:0 auto;padding:18px 16px 60px}
.pgtop{display:flex;justify-content:space-between;align-items:center;border-bottom:1.5px solid var(--ink);padding-bottom:10px;font-size:12px;letter-spacing:.04em}
.pgtop b{color:var(--orange)}
.back{background:none;border:0;font:700 14px "Helvetica Neue",Helvetica,Arial,sans-serif;cursor:pointer;color:var(--ink);padding:0}
.idea-banner{background:var(--white);border-left:4px solid var(--c);padding:12px 14px;margin:16px 0 18px;display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap;align-items:center}
.idea-banner .ty{font-size:11px;font-weight:700;letter-spacing:.05em;text-transform:uppercase;color:var(--c)}
.idea-banner h2{font-size:28px;margin:2px 0}
.idea-banner small{color:var(--ink-2);font-size:13px}
.cols{display:grid;grid-template-columns:300px 1fr;gap:22px;align-items:start}
@media (max-width:760px){.cols{grid-template-columns:1fr}}
.pv{position:sticky;top:12px}
.pvbox{aspect-ratio:9/16;background:#111 center/cover no-repeat;position:relative;overflow:hidden}
.pvbox .bars{position:absolute;top:8px;left:8px;right:8px;display:flex;gap:3px}
.pvbox .bars i{flex:1;height:2.5px;background:rgba(255,255,255,.35)}
.pvbox .bars i.on{background:#fff}
.pvbox .txt{position:absolute;left:0;right:0;top:42%;text-align:center;color:#fff;font:700 20px "Helvetica Neue",Helvetica,Arial,sans-serif;text-shadow:0 2px 10px rgba(0,0,0,.5);padding:0 14px}
.pvsay{font-size:12.5px;color:var(--ink-2);margin-top:6px}
.sec{background:var(--card);padding:16px;margin-bottom:14px}
.sec h3{font-size:19px;margin-bottom:4px}
.sec .say{font-size:13.5px;color:var(--ink-2);margin:0 0 10px}
.order{display:flex;flex-wrap:wrap;gap:6px}
.order div{position:relative;width:74px;cursor:grab}
.order img{width:74px;height:92px;object-fit:cover;display:block}
.order span{position:absolute;left:4px;top:4px;background:rgba(0,0,0,.65);color:#fff;font-size:10.5px;padding:1px 6px;border-radius:8px}
.order div.over{outline:2px solid var(--orange)}
.vibes{display:grid;grid-template-columns:repeat(auto-fill,minmax(180px,1fr));gap:8px}
.vibes button{text-align:left;background:#fff;border:1.5px solid var(--line);padding:10px 12px;cursor:pointer;font:14px "Helvetica Neue",Helvetica,Arial,sans-serif}
.vibes button b{display:block;font-size:15px}
.vibes button span{font-size:12.5px;color:var(--ink-2)}
.vibes button.on{border-color:var(--ink);box-shadow:inset 0 0 0 1px var(--ink)}
.vibes .m{display:inline-block;font-size:10.5px;font-weight:700;color:#fff;background:var(--orange);padding:1px 6px;margin-left:6px;vertical-align:middle}
.hint{background:#FBF6EA;border-left:3px solid var(--trend);padding:10px 12px;font-size:14px;margin-bottom:10px}
.songs{display:flex;flex-direction:column;gap:6px}
.songs label{display:flex;align-items:center;gap:10px;background:#fff;padding:9px 12px;cursor:pointer;font-size:14.5px;border:1.5px solid transparent}
.songs label.on{border-color:var(--ink)}
.songs label small{margin-left:auto;color:var(--ink-2);font-size:12px}
.linkb{background:none;border:0;padding:8px 0 0;font:700 14px "Helvetica Neue",Helvetica,Arial,sans-serif;text-decoration:underline;cursor:pointer;color:var(--ink)}
.makebtn{width:100%;font-size:17px;padding:15px}
.makebtn[disabled]{opacity:.45;cursor:not-allowed}
.made{background:#fff;border-left:4px solid #2F7D4F;padding:14px;font-size:15px;margin-top:10px;display:none}
.made.show{display:block}
.slides{display:flex;gap:10px;overflow-x:auto;padding-bottom:6px}
.slides img{height:300px;flex:0 0 auto;object-fit:cover;background:#fff;padding:10px;box-shadow:0 1px 0 rgba(0,0,0,.05),0 0 0 1px var(--line)}
.slides.st img{height:360px;aspect-ratio:9/16;padding:0}
.slides.car img{aspect-ratio:4/5}
.mocknote{font-size:12px;color:var(--ink-2);margin-top:8px}
"""


FONT = '"Helvetica Neue",Helvetica,Arial,sans-serif'
PAGE_ONLY = (".wrap", ".top", ".crumb", ".mock", "body", "*", ".top b", ".crumb u")


def css(font=None):
    """The mock-up's rules, its own type too (Nicole, Dec 3: the calendar "had the correct font and spacing" in the mock-up;
    the earlier exception for the pages' font is off). `font` only for a page that asks for another."""
    return MOCK_CSS if font is None else MOCK_CSS.replace(FONT, font)


def _split(text):
    """Top-level blocks: (selector or @-rule head, body)."""
    out, i, n = [], 0, len(text)
    while i < n:
        j = text.find("{", i)
        if j < 0:
            break
        head = text[i:j].strip()
        depth, k = 1, j + 1
        while k < n and depth:
            if text[k] == "{":
                depth += 1
            elif text[k] == "}":
                depth -= 1
            k += 1
        out.append((head, text[j + 1:k - 1]))
        i = k
    return out


def _rename(sel, rename):
    for a, b in rename.items():
        sel = re.sub(r"\.%s(?![\w-])" % re.escape(a), "." + b, sel)
    return sel


def scoped(prefix, rename=None, font=None):
    rename = rename or {}
    out = []
    for head, body in _split(re.sub(r"/\*.*?\*/", "", css(font), flags=re.S)):
        if head.startswith("@keyframes"):
            out.append(f"{head}{{{body}}}")
            continue
        if head.startswith("@media"):
            inner = scoped_rules(body, prefix, rename)
            if inner:
                out.append(f"{head}{{{inner}}}")
            continue
        r = scoped_rules(f"{head}{{{body}}}", prefix, rename)
        if r:
            out.append(r)
    return "\n".join(out)


def scoped_rules(text, prefix, rename):
    out = []
    for head, body in _split(text):
        sels = []
        for s in head.split(","):
            s = s.strip()
            if not s or s in PAGE_ONLY or s.startswith((".wrap", ".top", ".crumb", ".mock")):
                continue
            if s == ":root":
                sels.append(prefix)
                continue
            sels.append(prefix + " " + _rename(s, rename))
        if sels:
            out.append(",".join(sels) + "{" + body + "}")
    return "".join(out)
