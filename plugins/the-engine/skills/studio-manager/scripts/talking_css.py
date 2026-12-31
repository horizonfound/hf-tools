#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""

VARS = ":root{--violet:#7A6FC9;--blue:#2F6F8F;--dock:300px}"

STYLE = r"""
body{padding-bottom:90px}
[hidden]{display:none!important}
.wrap{max-width:1180px;margin:0 auto;padding:0 clamp(16px,4vw,40px)}
.bar{display:flex;align-items:center;gap:1rem;min-height:64px;border-bottom:1px solid var(--line)}
.brand b{font:600 16px/1 var(--sans)}.brand small{display:block;margin-top:4px;font:600 10px/1 var(--sans);letter-spacing:.14em;text-transform:uppercase;color:var(--coral-2)}
.head{padding:1.1rem 0 .2rem;display:grid;gap:.35rem}
h1{margin:0;font:600 clamp(22px,2.6vw,30px)/1.1 var(--sans);letter-spacing:-.03em}
.lede{margin:0;color:var(--ink-2);font-size:14.5px;max-width:52em}
.step{background:var(--paper);border-radius:22px;padding:1.3rem;margin-top:1.1rem;box-shadow:0 1px 0 var(--line)}
.step h2{display:flex;align-items:center;gap:.6rem;margin:0 0 .3rem;font:600 21px/1.2 var(--sans);letter-spacing:-.02em}
.num{display:inline-grid;place-items:center;width:30px;height:30px;border-radius:50%;background:var(--ink);color:#fff;font:600 14px/1 var(--sans)}
.say{margin:.2rem 0 .8rem;color:var(--ink-2);font-size:15px;max-width:52em}
.btn{display:inline-flex;align-items:center;gap:.45rem;border:1px solid var(--line);background:var(--paper);color:var(--ink);border-radius:999px;padding:.55rem 1rem;font:600 14px/1 var(--sans);cursor:pointer}
.btn:hover{border-color:var(--coral)}.btn.main{background:var(--ink);color:#fff;border-color:var(--ink)}.btn.main:hover{background:var(--coral-2);border-color:var(--coral-2)}
.btn.small{padding:.38rem .75rem;font-size:13px}.btn[disabled]{opacity:.4;cursor:default}.btn[disabled]:hover{border-color:var(--line)}
.vids{display:flex;gap:.5rem;flex-wrap:wrap;margin:.6rem 0}
.vid{border:1.5px solid var(--line);border-radius:12px;padding:.55rem .8rem;background:var(--paper);cursor:pointer;font-size:14px}
.vid.on{border-color:var(--coral-2);background:#FFF6F2}
.status{font-size:14.5px;color:var(--ink-2);margin:.4rem 0 0}.status b{color:var(--ink)}
.status.bad{color:#a33}
.pcsetup{display:flex;align-items:center;gap:.7rem;flex-wrap:wrap;margin:.5rem 0 0}.pcsetup[hidden]{display:none}
.line{display:flex;align-items:center;gap:.8rem;flex-wrap:wrap;background:#FFF6F2;border:1.5px solid var(--coral-l);border-radius:14px;padding:.7rem .95rem;margin:.5rem 0 .2rem}
.line span{font:italic 400 16px/1.35 var(--sans);flex:1 1 220px}
.legend{display:flex;gap:1rem;flex-wrap:wrap;font-size:13px;color:var(--ink-2);margin:-.3rem 0 .9rem}
.legend span{padding-bottom:2px}
.edit{display:grid;grid-template-columns:auto minmax(0,1fr);gap:1.4rem;align-items:start}
@media(min-width:821px){.edit>.phone{position:sticky;top:12px;max-height:calc(100vh - 210px);overflow:auto;scrollbar-gutter:stable;max-width:360px}
.edit>.script{max-height:calc(100vh - 210px);overflow:auto;position:sticky;top:12px;padding-right:6px}}
.phone .ltray{margin-top:1rem}
#editStep>.libtray-mount{margin-top:1.4rem}
.plib{margin-top:1rem;border-top:1px solid var(--line);padding-top:.8rem}.plib[hidden]{display:none}
.plib-h{display:block;font:600 15px/1.3 var(--sans);margin-bottom:.4rem}
.plib-tools{display:flex;gap:.5rem;flex-wrap:wrap;margin:.3rem 0 .4rem}
.plib-tools input{flex:1;min-width:180px;font:500 14px/1.2 var(--sans);padding:.55rem .75rem;border-radius:12px;border:1.5px solid var(--line);background:var(--paper);color:var(--ink)}
.plib-tools select{font:500 14px/1.2 var(--sans);padding:.55rem .6rem;border-radius:12px;border:1.5px solid var(--line);background:var(--paper);color:var(--ink)}
.libdrag .script .sent{outline:1.5px dashed transparent;outline-offset:3px;border-radius:10px}
.libdrag .script .sent.dropon{outline-color:var(--coral,#F07F5A);background:var(--coral-l,#fdeee8)}
@media(max-width:820px){.edit{grid-template-columns:1fr}}
.phone{position:sticky;top:12px}
@media(max-width:820px){.phone{position:static}}
.screen{position:relative;height:min(600px,calc(100vh - var(--dock) - 70px));min-height:320px;aspect-ratio:9/16;margin:0 auto;background:#111;border-radius:22px;overflow:hidden;box-shadow:0 12px 30px -12px rgba(31,36,48,.45);cursor:pointer}
.screen #vid{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;transform-origin:50% 45%;z-index:2}
.screen .phw{position:absolute;z-index:3;display:none}
.screen .phw img{display:block;width:100%;height:100%;object-fit:cover;pointer-events:none}
.screen .phw video{display:none;width:100%;height:100%;object-fit:cover;pointer-events:none}
.screen .phw.movable img{border-radius:4px}
.screen.pip #vid{inset:auto;border-radius:10px;z-index:4;box-shadow:0 6px 18px rgba(0,0,0,.4)}
.screen .movable{cursor:move;outline:1.5px dashed transparent;outline-offset:1px}
.screen:hover .movable{outline-color:rgba(255,255,255,.8)}
.screen .knob{position:absolute;width:16px;height:16px;margin:-8px 0 0 -8px;border-radius:50%;background:#fff;border:2.5px solid var(--coral-2);z-index:12;display:none;cursor:nwse-resize;box-shadow:0 1px 4px rgba(0,0,0,.4)}
.screen .cap{position:absolute;left:50%;top:71%;transform:translate(-50%,-50%);z-index:7;text-align:center;color:#fff;font:800 21px/1.15 var(--sans);text-shadow:0 1px 4px rgba(0,0,0,.75);white-space:nowrap;padding:2px 6px;border-radius:6px;cursor:move;outline:1.5px dashed transparent}
.screen:hover .cap{outline-color:rgba(255,255,255,.8)}
.screen .cap:empty{display:none}
.guides{position:absolute;inset:0;z-index:8;pointer-events:none;color:#fff;font:600 11px/1.2 var(--sans)}
.g-top{position:absolute;left:0;right:0;top:0;height:10%;background:rgba(0,0,0,.42);display:flex;align-items:flex-end;justify-content:space-between;padding:0 6% 2.2%}
.g-top b{font:700 16px/1 var(--sans)}.g-top svg{width:20px;height:20px}
.g-side{position:absolute;right:0;top:50%;bottom:9%;width:14%;background:rgba(0,0,0,.42);display:flex;flex-direction:column;align-items:center;justify-content:space-evenly}
.g-side span{display:grid;justify-items:center;gap:2px}.g-side svg{width:19px;height:19px}.g-side i{font-style:normal;font-size:9px}
.g-sq{width:19px;height:19px;border-radius:5px;border:2px solid #fff}
.g-bottom{position:absolute;left:0;right:14%;bottom:7%;height:15%;background:rgba(0,0,0,.42);padding:0 5% 7px;display:flex;flex-direction:column;justify-content:flex-end;gap:5px}
.g-user{display:flex;align-items:center;gap:6px}.g-av{width:22px;height:22px;border-radius:50%;background:#ddd;display:inline-block}
.g-user em{font-style:normal;border:1px solid rgba(255,255,255,.8);border-radius:6px;padding:2px 6px;font-size:10px}
.g-cap{height:7px;border-radius:4px;background:rgba(255,255,255,.75);width:85%}.g-cap.s{width:55%}
.g-audio{font-size:10px;opacity:.9}
.g-nav{position:absolute;left:0;right:0;bottom:0;height:7%;background:rgba(0,0,0,.6)}
.controls{display:flex;gap:.9rem;align-items:center;justify-content:center;margin-top:.6rem;flex-wrap:wrap;font-size:13.5px;color:var(--ink-2)}
.script{display:grid;gap:0;align-content:start}
.sent{display:grid;grid-template-columns:46px minmax(0,1fr);gap:.7rem;align-items:end;border-bottom:1px solid var(--line);padding:.6rem .6rem .65rem .2rem;background:var(--paper)}
.sent .at{border:0;background:none;padding:0;text-align:right;font:500 13px/26px var(--sans);font-variant-numeric:tabular-nums;color:var(--ink-2);cursor:pointer;user-select:none}
.sent .at:hover{color:var(--coral-2);text-decoration:underline;text-underline-offset:3px}
.sent .words{line-height:26px}
.words span.picked{background-color:#FCE6DD}
.sent.now{background:#FDF6F1;box-shadow:inset 3px 0 0 var(--coral)}
.sent.now .at{color:#B94F24;font-weight:700}
.cutrow{padding:.5rem .6rem .5rem calc(46px + .9rem);border-bottom:1px solid var(--line)}
.cutrow .words{font-size:15px;line-height:1.6;padding:.15rem 0 .2rem}
.cuthead{border:0;border-radius:999px;background:#FDEEE6;color:#B94F24;padding:.28rem .65rem;font:600 12.5px/1.2 var(--sans);cursor:pointer;user-select:none;vertical-align:middle}
.cuthead::after{content:"";display:inline-block;width:5px;height:5px;margin-left:.45rem;border:solid currentColor;border-width:0 1.6px 1.6px 0;transform:translateY(-2px) rotate(45deg)}
.cuthead[aria-expanded=true]::after{transform:translateY(1px) rotate(225deg)}
.cuthead:hover{background:#FADCCD}
.words{font-size:16.5px;line-height:1.75;user-select:text}
.words span{cursor:pointer;border-radius:4px;padding:0 1px;background-repeat:no-repeat;background-position:0 100%}
.words span:hover{background-color:var(--sand-l)}
.words span.cut{text-decoration:line-through;color:#a7a2a0;text-decoration-color:#d4643f}
.words span.speaking{background-color:#FCE6DD}
.z-punch{background-image:linear-gradient(var(--coral),var(--coral));background-size:100% 2.5px;background-repeat:no-repeat;background-position:0 100%}
.z-zoom{background-image:linear-gradient(90deg,var(--violet) 60%,transparent 0);background-size:6px 2.5px;background-repeat:repeat-x!important;background-position:0 100%}
.fast{color:var(--blue);font-weight:600}
.tools{display:flex;gap:.45rem;flex-wrap:wrap;align-items:center;margin-top:.55rem;font-size:13px;color:var(--ink-2)}
.tools .lbl{font-weight:600;color:var(--ink);margin-right:.1rem}
.chip{border:1px solid var(--line);background:var(--paper);border-radius:999px;padding:.3rem .65rem;font:600 12.5px/1 var(--sans);cursor:pointer;color:var(--ink)}
.chip.on{background:var(--ink);color:#fff;border-color:var(--ink)}
.chip[disabled]{opacity:.4;cursor:default}
.s1{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,380px);gap:1.2rem;align-items:start}
.s1step{padding:1rem 1.1rem}
.say.sm{font-size:13.5px;margin:.15rem 0 .55rem}
.s1-row{display:flex;flex-wrap:wrap;gap:.45rem;align-items:center}
.s1-row .vids{margin:0}
.who-row{display:grid;grid-template-columns:1fr 1fr;gap:.45rem}
.n1{display:grid;gap:1.2rem}
.n1 h2{margin-bottom:0}
.n1 .q{font:600 15px/1.3 var(--sans);margin:0 0 .55rem}
.vchoose{display:flex;align-items:center;gap:14px;border:1.5px dashed var(--line);border-radius:18px;padding:14px;background:var(--paper)}
.vchoose .ic{width:54px;height:54px;border-radius:14px;background:var(--sand-l,#f2ede4);display:flex;align-items:center;justify-content:center;font-size:22px;flex:none}
.vchoose b{display:block;font:600 15px/1.25 var(--sans);overflow-wrap:anywhere}
.vchoose small{display:block;color:var(--ink-2);font-size:13px;margin-top:2px}
.vchoose .grow{flex:1;min-width:0}
.vchoose.on{border-style:solid;border-color:var(--ink)}
.vchoose.on .btn.main{background:var(--paper);color:var(--ink);border:1.5px solid var(--line)}
.vids-wrap{display:flex;gap:.5rem;align-items:center;flex-wrap:wrap;margin-top:-.4rem}
.vids-wrap[hidden]{display:none}
.vids-lab{font:600 12.5px/1 var(--sans);color:var(--ink-2)}
.modes{display:grid;grid-template-columns:1fr 1fr;gap:12px}
@media(max-width:640px){.modes{grid-template-columns:1fr}}
.mode{text-align:left;border:1.5px solid var(--line);border-radius:18px;background:var(--paper);padding:16px;cursor:pointer;font:inherit;color:inherit;display:flex;gap:12px;align-items:flex-start}
.mode:hover{border-color:var(--ink)}
.mode[hidden]{display:none}
.mode .dot{width:20px;height:20px;border-radius:50%;border:2px solid var(--line);flex:none;margin-top:2px;display:flex;align-items:center;justify-content:center}
.mode.on{border-color:var(--coral,#F07F5A);background:var(--coral-l,#fdeee8)}
.mode.on .dot{border-color:var(--coral,#F07F5A)}
.mode.on .dot::after{content:'';width:10px;height:10px;border-radius:50%;background:var(--coral,#F07F5A)}
.mode b{display:block;font:600 16px/1.25 var(--sans)}
.mode span{display:block;color:var(--ink-2);font-size:13.5px;line-height:1.4;margin-top:4px}
.mode .pics{display:flex;gap:4px;margin-top:10px}
.mode .pics i{width:26px;height:40px;border-radius:5px;background:#d9d3c8;display:block}
.mode .pics i.v{background:#1F2430;position:relative}
.mode .pics i.v::after{content:'\25B6';color:#fff;font-size:9px;position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);font-style:normal}
.vis{margin-top:12px}
.vis[hidden]{display:none}
.vis label{display:block;font:600 14px/1.3 var(--sans);margin-bottom:6px}
.vis label small{font-weight:500;color:var(--ink-2)}
.vis textarea{width:100%;box-sizing:border-box;min-height:84px;border-radius:14px;border:1.5px solid var(--line);background:var(--paper);padding:12px 14px;font:500 15px/1.45 var(--sans);color:var(--ink);resize:vertical}
.go{display:flex;align-items:center;gap:14px;flex-wrap:wrap}
.go .btn.main{padding:.85rem 1.6rem;font-size:16px}
.go small{color:var(--ink-2);font-size:13px}
.ready{border-radius:16px;background:#1F2430;color:#fff;padding:16px 18px}
.ready[hidden]{display:none}
.ready b{display:block;font:600 16px/1.3 var(--sans)}
.ready p{margin:.35rem 0 0;color:#d6d8de;font-size:14px;line-height:1.45}
.ready .go-chat{display:inline-block;margin-top:.6rem;background:#fff;color:#1F2430;border-radius:999px;padding:6px 14px;font:700 14px/1 var(--sans)}
.ready .go-chat[hidden]{display:none}
.ask2{border-radius:16px;background:#1F2430;color:#fff;padding:18px 20px;margin-top:14px}
.ask2[hidden]{display:none}
.ask2 b.h{display:block;font:600 16px/1.3 var(--sans)}
.ask2 p{margin:.35rem 0 0;color:#d6d8de;font-size:14px;line-height:1.45}
.ask2 .line2{display:flex;align-items:center;gap:10px;margin-top:12px;background:#fff;color:#1F2430;border-radius:12px;padding:10px 10px 10px 14px}
.ask2 .line2 span{flex:1;min-width:0;font:600 14.5px/1.4 var(--sans);overflow-wrap:anywhere}
.ask2 .line2 button{flex:none;background:var(--coral);color:#fff;border:0;border-radius:999px;padding:.6rem 1.2rem;font:700 14px/1 var(--sans);cursor:pointer}
.ask2 .line2 button:hover{background:var(--coral-2)}
.ask2 .line2 button.done{background:#2f7d57}
.ask2 .after2{margin-top:10px;color:#fff;font:600 14px/1.4 var(--sans)}
.ask2 .after2[hidden]{display:none}
.work2{display:flex;gap:16px;align-items:flex-start}
.spin2{flex:none;width:26px;height:26px;border-radius:50%;border:3px solid rgba(255,255,255,.25);border-top-color:var(--coral);animation:spin2 1s linear infinite;margin-top:2px}
@keyframes spin2{to{transform:rotate(360deg)}}
.steps2{list-style:none;margin:.7rem 0 0;padding:0;display:grid;gap:6px;font-size:14px}
.steps2 li{display:flex;gap:9px;align-items:center;color:#8d93a0}
.steps2 li[hidden]{display:none}
.steps2 li i{flex:none;width:18px;height:18px;border-radius:50%;border:2px solid #5a6170;display:grid;place-items:center;font-style:normal;font-size:11px;font-weight:700}
.steps2 li.ok{color:#d6d8de}.steps2 li.ok i{background:#2f7d57;border-color:#2f7d57;color:#fff}
.steps2 li.ok i::after{content:"\2713"}
.steps2 li.now{color:#fff;font-weight:600}.steps2 li.now i{border-color:var(--coral);background:var(--coral)}
.steps2 li.now i::after{content:"";width:6px;height:6px;border-radius:50%;background:#fff;animation:pulse2 1s ease-in-out infinite}
@keyframes pulse2{50%{opacity:.3}}
.wait2 h2{opacity:.45}
.wait2[hidden]{display:none}
.wait2box{border:1.5px dashed var(--line);border-radius:18px;padding:40px 20px;text-align:center;color:var(--ink-2);background:rgba(255,255,255,.5)}
.wait2box b{display:block;color:var(--ink);font:600 17px/1.3 var(--sans);margin-bottom:4px}
.who-row .opt{margin-top:.35rem}
@media(max-width:820px){.s1{grid-template-columns:1fr}}
.who{background:#F7F5FC;border-radius:14px;padding:.7rem .8rem}
.who-h{font:600 15px/1.2 var(--sans)}
.opt{display:block;width:100%;text-align:left;border:1.5px solid var(--line);background:var(--paper);border-radius:12px;padding:.6rem .8rem;margin-top:.45rem;cursor:pointer;font:inherit;color:var(--ink)}
.opt b{display:block;font:600 13.5px/1.25 var(--sans)}.opt span{display:block;font-size:12px;color:var(--ink-2);margin-top:2px;line-height:1.35}
.opt:hover{border-color:var(--violet)}.opt.on{border-color:var(--violet);box-shadow:0 0 0 2px #E2DEF4}
.sent.hasph .words span[data-i]{display:inline-block;position:relative;padding-top:27px;background-clip:content-box}
.seg{position:absolute;left:0;right:-.36em;top:2px;height:22px;background:#E6E0F8;cursor:pointer;z-index:1;font-style:normal}
.seg.st{border-radius:6px 0 0 6px;z-index:2}
.seg.en{right:0;border-radius:0 6px 6px 0}.seg.st.en{border-radius:6px}
.seg.vid{background:#D9EEF0}
.seg.hov{background:#D3C9F3}.seg.vid.hov{background:#BFE1E5}
.seg.on{background:#C4B8EF}.seg.vid.on{background:#B0D9DE}
.sthumbs{position:absolute;left:7px;top:2px;display:flex;gap:2px;align-items:center;white-space:nowrap;pointer-events:none}
.sthumbs img{width:16px;height:18px;object-fit:cover;border-radius:3px;display:block}
.sthumbs em{display:none}.seg.vid .sthumbs em{display:block;font:600 10.5px/1 var(--sans);font-style:normal;color:#2b6670}
.seg .sh{position:absolute;top:0;bottom:0;width:6px;cursor:ew-resize;background:var(--violet);opacity:0;transition:opacity .15s}
.seg .sh.l{left:0;border-radius:6px 0 0 6px}.seg .sh.r{right:0;border-radius:0 6px 6px 0}
.seg:hover .sh,.seg.hov .sh,.seg.on .sh{opacity:.85}
.words span.ghost{background-color:#E2DCF6}
.vlist{display:grid;grid-template-columns:repeat(auto-fill,minmax(130px,1fr));gap:10px;margin-top:.6rem}
.vcard{border:1.5px solid var(--line);border-radius:12px;background:var(--paper);padding:6px;cursor:pointer;text-align:left;font:inherit;color:var(--ink)}
.vcard:hover{border-color:var(--coral)}.vcard.on{border-color:var(--coral-2);box-shadow:0 0 0 2px var(--coral-l)}
.vcard .vs{aspect-ratio:9/16;max-height:150px;width:100%;border-radius:8px;background:#222 center/cover no-repeat;display:grid;place-items:center;color:#fff;font-size:22px}
.vcard b{display:block;font:600 12px/1.25 var(--sans);margin-top:5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.vcard span{font-size:11.5px;color:var(--ink-2)}
#vpick .sheet{max-width:1000px}#vpList{grid-template-columns:repeat(auto-fill,minmax(112px,1fr))}
.vt{position:relative;display:flex;flex-direction:column;justify-content:flex-start;align-self:start;border:0;background:none;padding:0;text-align:left;cursor:pointer;font:400 12px/1.3 var(--sans);color:var(--ink-2);min-width:0}.vt:disabled{opacity:.55;cursor:default}
.vt .pic{position:relative;display:block;width:100%;aspect-ratio:3/4;border-radius:11px;overflow:hidden;background:#222;margin-bottom:.3rem}.vt .pic img,.vt .pic video{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.vt .len{position:absolute;right:6px;bottom:6px;border-radius:6px;padding:3px 6px;font:600 11px/1 var(--sans);color:#fff;background:rgba(20,22,28,.72)}.vt.on .pic{box-shadow:0 0 0 3px var(--coral-2)}
.vt .fa{position:absolute;right:7px;top:7px;border:0;border-radius:999px;background:#fff;color:var(--ink);font:700 12.5px/1 var(--sans);padding:.42rem .65rem;cursor:pointer;box-shadow:0 1px 5px rgba(0,0,0,.25)}.vt .fa:hover{background:var(--coral-l)}
.vtl{position:absolute;top:0;bottom:0;width:2px;margin-left:-1px;background:#fff;box-shadow:0 0 3px rgba(0,0,0,.55);pointer-events:none;opacity:0}.vt:hover .vtl,.cutter .show:hover .vtl,.cutter .film:hover .vtl{opacity:1}
.cutter{display:grid;grid-template-columns:200px minmax(0,1fr);gap:1.1rem;background:#F3F1EB;border-radius:16px;padding:1rem;margin-top:.7rem}.cutter[hidden]{display:none}
.cutter .show{position:relative;height:300px;border-radius:12px;overflow:hidden;background:#222;cursor:pointer}.cutter .show img,.cutter .show video{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;pointer-events:none}.cutter .hintp{position:absolute;left:8px;right:8px;bottom:8px;background:rgba(20,22,28,.72);color:#fff;border-radius:8px;padding:6px 8px;font:600 12px/1.3 var(--sans);text-align:center;pointer-events:none}.cutter .hintp[hidden]{display:none}
.cutter p{margin:0 0 .5rem;font-size:14px;line-height:1.4;color:var(--ink-2)}.cutter .plays{margin:.9rem 0 0;color:var(--ink);font-weight:500}
.cutter .fw{overflow-x:auto;overflow-y:hidden;padding:4px 14px 6px}.cutter .film{position:relative;height:84px;background:#ddd;border-radius:10px;cursor:pointer;touch-action:none;user-select:none}.cutter .pics{display:flex;height:100%;border-radius:10px;overflow:hidden}.cutter .pics img{flex:1 1 0;min-width:0;height:100%;object-fit:cover;pointer-events:none}
.cutter .was{position:absolute;top:0;bottom:0;background:rgba(255,206,43,.3);border-bottom:11px solid #FFC61A;box-shadow:inset 0 0 0 1.5px #FFC61A;pointer-events:none}
.cutter .box{position:absolute;top:-2px;bottom:-2px;border:3px solid #D9603A;border-left:0;border-right:0;cursor:grab;box-sizing:border-box;z-index:2}.cutter .box.live{border:0;border-left:4px solid #D9603A;background:rgba(217,96,58,.45);pointer-events:none}
.cutter .gr{position:absolute;top:-3px;bottom:-3px;width:14px;background:#D9603A;cursor:ew-resize;touch-action:none}.cutter .gr.l{left:-14px;border-radius:8px 0 0 8px}.cutter .gr.r{right:-14px;border-radius:0 8px 8px 0}.cutter .gr::after{content:"";position:absolute;left:6px;top:35%;bottom:35%;width:2px;background:#fff;border-radius:1px}
.cutter .key{display:flex;gap:1rem;font-size:12.5px;color:var(--ink-2);margin:.35rem 0 0 14px;align-items:center;min-height:26px}.cutter .key i{display:inline-block;width:12px;height:12px;border-radius:3px;background:#FFC61A;margin-right:5px;vertical-align:-1px}.cutter .zz{margin-left:auto;display:flex;gap:5px}.cutter .zz button{width:26px;height:26px;border-radius:50%;border:1px solid var(--line);background:#fff;font:600 15px/1 var(--sans);cursor:pointer;color:var(--ink);padding:0}.cutter .zz button:disabled{opacity:.35}
.cutter .cbtns{display:flex;gap:.55rem;align-items:center;flex-wrap:wrap;margin-top:.8rem}.cutter .cbtns b{font:600 14px/1 var(--sans)}
@media (max-width:640px){.cutter{grid-template-columns:1fr}.cutter .show{height:240px;width:160px}}
.vplayer{margin-top:.8rem}.vplayer video{width:100%;max-height:46vh;border-radius:12px;background:#111}
.pmenu{position:fixed;z-index:65;background:var(--paper);border-radius:14px;padding:.6rem .7rem;box-shadow:0 0 0 1px var(--line),0 14px 34px -12px rgba(31,36,48,.45);width:300px;display:none}
.pmenu.open{display:block}
.pmenu .pm-box{margin-top:.55rem;padding-top:.5rem;border-top:1px solid var(--line)}
.pmenu .pm-bh{font:700 11px/1.2 var(--sans);letter-spacing:.06em;text-transform:uppercase;color:var(--ink-2);margin:0 0 .4rem}
.pmenu .pm-zoom{display:flex;align-items:center;gap:.6rem;margin-top:.55rem;font-size:13px}
.pmenu .pm-zoom input{flex:1;accent-color:var(--coral)}
.pmenu .pm-ck{display:flex;align-items:center;gap:.4rem;margin-top:.45rem;font-size:13px}
.pmenu .pm-tip{font-size:12.5px;color:var(--ink-2);margin:.45rem 0 0;line-height:1.35}
.pmenu .pm-link{border:0;background:none;padding:0;margin-top:.4rem;font:inherit;font-size:13px;color:var(--ink-2);text-decoration:underline;cursor:pointer}
.screen.mepan #vid{cursor:move;outline:none}
.pmenu .pm-w{font:italic 400 14px/1.3 var(--sans);margin:0 0 .45rem}
.pmenu .pm-s{display:flex;flex-wrap:wrap;gap:.3rem}
.pmenu .pm-a{display:flex;flex-wrap:wrap;gap:.35rem;margin-top:.55rem;padding-top:.5rem;border-top:1px solid var(--line)}
.hintsm{font-size:12.5px;color:var(--ink-2)}
.sel{position:fixed;z-index:50;display:none;flex-direction:column;gap:9px;background:var(--ink);padding:11px 13px 10px;border-radius:14px;box-shadow:0 8px 22px rgba(0,0,0,.25);width:max-content;max-width:calc(100vw - 16px);box-sizing:border-box}
.sel .sgs{display:flex;gap:16px;flex-wrap:wrap}
.sel .sg small{display:block;font:600 11.5px/1 var(--sans);color:rgba(255,255,255,.65);margin:0 0 6px 2px}
.sel .sg>div{display:flex;gap:5px}
.sel button{border:0;border-radius:999px;padding:.45rem .75rem;font:600 13px/1 var(--sans);cursor:pointer;background:#fff;color:var(--ink);white-space:nowrap}
.sel button[hidden]{display:none}
.sel button:hover{background:var(--coral-l)}
.sel p{margin:0;width:0;min-width:100%;box-sizing:border-box;padding:8px 2px 0;border-top:1px solid rgba(255,255,255,.18);font:400 13.5px/1.35 var(--sans);color:#fff}
.legend .lhead{font-weight:600}
.phint{font-size:12.5px;line-height:1.4;color:var(--ink-2);text-align:center;margin:.5rem 0 0}
#ftTalk{max-width:none;margin:6px 0 20px;box-shadow:none}
#ftTalk .fts{grid-template-columns:repeat(2,minmax(0,1fr))}
@media(max-width:760px){#ftTalk .fts{grid-template-columns:1fr}}
#ftTalk + .fthow{margin:0 0 14px}
.words span.fixed,.legend .fixed{text-decoration:underline dotted var(--coral-2) 1.5px;text-underline-offset:4px}
.words span.gone{color:#b9b4b2;font-style:italic}
.legend .lfix{margin-left:auto;font-style:italic}
.fixbox{position:fixed;z-index:60;display:flex;gap:5px;align-items:center;background:var(--ink);padding:6px;border-radius:14px;box-shadow:0 8px 22px rgba(0,0,0,.25)}
.fixbox[hidden]{display:none!important}
.fixbox input{font:500 15px/1.2 var(--sans);border:0;border-radius:9px;padding:.45rem .6rem;min-width:180px;outline:2px solid var(--coral)}
.fixbox button{border:0;border-radius:999px;padding:.42rem .8rem;font:600 13px/1 var(--sans);cursor:pointer;background:var(--coral);color:#fff}
.fixbox button.fx{background:#fff;color:var(--ink)}
.sel i{width:1px;height:20px;background:rgba(255,255,255,.3);margin:0 2px}
.modal{position:fixed;inset:0;background:rgba(20,22,28,.5);z-index:60;display:none;align-items:center;justify-content:center;padding:20px}
.modal.open{display:flex}
.sheet{background:var(--cream);border-radius:18px;max-width:900px;width:100%;max-height:86vh;overflow:auto;padding:1.1rem 1.2rem}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(96px,1fr));gap:8px;margin-top:.7rem}
.pk{position:relative;cursor:pointer}
.pk img{display:block;width:100%;aspect-ratio:4/5;object-fit:cover;border-radius:8px;box-shadow:0 0 0 1px var(--line)}
.pk:hover img{box-shadow:0 0 0 3px var(--coral)}
.pk.on img{box-shadow:0 0 0 3px var(--coral-2)}
.pk b{position:absolute;top:6px;right:6px;width:24px;height:24px;border-radius:50%;background:var(--coral-2);color:#fff;font:700 12.5px/1 var(--sans);display:none;place-items:center}
.pk.on b{display:grid}
.pickfoot .addph{margin:0 auto 0 0}
.pickfoot{position:sticky;bottom:-1.1rem;background:var(--cream);display:flex;gap:.8rem;align-items:center;justify-content:flex-end;padding:.8rem 0 .2rem;margin-top:.6rem}
.addph{display:flex;align-items:center;gap:.6rem;flex-wrap:wrap;margin:.35rem 0 .2rem}
.dock{position:fixed;left:0;right:0;bottom:0;z-index:40;box-shadow:0 -6px 20px -12px rgba(31,36,48,.25)}
.tl{background:#F3F1EB;border-top:1px solid var(--line)}
.tl-in{max-width:1180px;margin:0 auto;padding:.55rem clamp(16px,4vw,40px) .35rem}
.tl-row{display:flex;align-items:center;gap:.45rem;flex-wrap:wrap}
.tl-play{width:40px;height:40px;border-radius:50%;border:0;background:var(--ink);color:#fff;font-size:14px;cursor:pointer;flex:none}
.tl-play:hover{background:var(--coral-2)}
.tl-time{font:600 13.5px/1 var(--sans);font-variant-numeric:tabular-nums;min-width:104px;color:var(--ink)}
.tl-sep{width:1px;height:24px;background:var(--line);margin:0 .2rem}
.tl-group{display:inline-flex;align-items:center;gap:.3rem;font-size:12.5px;color:var(--ink-2)}
.tl-group .lbl{font-weight:600;color:var(--ink);margin-right:.1rem}
.tl-scale{margin-left:auto;display:inline-flex;align-items:center;gap:.35rem;font-size:12.5px;color:var(--ink-2)}
.tl-scale input{width:110px;accent-color:var(--coral-2)}
.tl-glass{flex:none}.tl-scale input{width:88px}
.tl-scale button{width:26px;height:26px;border-radius:50%;border:1px solid var(--line);background:var(--paper);cursor:pointer;font:600 15px/1 var(--sans);color:var(--ink)}
.tl-track{position:relative;overflow-x:auto;overflow-y:hidden;margin-top:.5rem;background:var(--paper);border-radius:12px;box-shadow:0 0 0 1px var(--line);user-select:none;touch-action:pan-x;cursor:col-resize}
.tl-inner{position:relative;min-width:100%}
.tl-ruler{position:relative;height:18px;border-bottom:1px solid var(--line);font:500 10px/18px var(--sans);color:var(--ink-2)}
.tl-ruler span{position:absolute;top:0;padding-left:3px;border-left:1px solid var(--line);height:100%;white-space:nowrap}
.tl-photos{position:relative;height:30px}
.tl-ph{position:absolute;top:3px;bottom:2px;border-radius:6px;background:var(--sand-l);display:flex;align-items:center;gap:2px;overflow:hidden;font:600 10.5px/1 var(--sans);color:var(--ink-2);white-space:nowrap;cursor:pointer;box-shadow:inset 0 0 0 1px rgba(122,111,201,.3);padding:0 9px}
.tl-ph img{height:100%;width:17px;object-fit:cover;flex:none}
.tl-ph span{margin-left:4px}
.tl-ph:hover{box-shadow:inset 0 0 0 1.5px var(--violet)}
.tl-ph.on{box-shadow:inset 0 0 0 2.5px var(--violet);background:#E2DEF4}
.tl-ph-h{position:absolute;top:0;bottom:0;left:0;width:8px;cursor:ew-resize;background:rgba(122,111,201,.4);z-index:2}
.tl-ph-h.r{left:auto;right:0}
.tl-ph-h:hover{background:var(--violet)}
.tl-clips{position:relative;height:44px}
.tl-clip{position:absolute;top:3px;bottom:3px;border-radius:7px;background:var(--coral-l);box-shadow:inset 0 0 0 1px rgba(212,100,63,.35);overflow:hidden;padding:4px 6px;font:500 11.5px/1.25 var(--sans);color:var(--ink);white-space:nowrap;cursor:pointer}
.tl-clip span{display:block;overflow:hidden;text-overflow:ellipsis}
.tl-x{position:absolute;top:2px;right:10px;width:18px;height:18px;border-radius:50%;background:var(--ink);color:#fff;font:700 13px/18px var(--sans);text-align:center;cursor:pointer;z-index:4}
.tl-x:hover{background:var(--coral-2)}
.tl-clip-h{position:absolute;top:0;bottom:0;left:0;width:8px;cursor:ew-resize;background:rgba(212,100,63,.45);z-index:2;opacity:0;transition:opacity .15s}
.tl-clip-h.r{left:auto;right:0}
.tl-new{position:absolute;top:0;bottom:0;background:repeating-linear-gradient(135deg,rgba(212,100,63,.28) 0 5px,rgba(255,255,255,.55) 5px 10px);box-shadow:inset 0 0 0 1.5px var(--coral-2);border-radius:6px;pointer-events:none}
.tl-gap{position:absolute;top:3px;bottom:3px;border:1.5px dashed var(--coral-2);border-radius:7px;background:rgba(255,255,255,.6);pointer-events:none;z-index:1;box-sizing:border-box}
.tl-tip{position:fixed;z-index:95;background:#1F2430;color:#fff;font:600 12.5px/1.3 var(--sans);padding:6px 10px;border-radius:8px;white-space:nowrap;pointer-events:none;transform:translate(-50%,-100%)}
.tl-tip[hidden]{display:none}.tl-clip.held{z-index:3}.tl-tip small{display:block;font-weight:400;opacity:.8}
.tl-clip:hover .tl-clip-h{opacity:1}.tl-clip-h:hover{background:var(--coral-2)}
.tl-clip .bd{display:inline-block;font:700 9.5px/1 var(--sans);background:rgba(31,36,48,.75);color:#fff;border-radius:4px;padding:2px 4px;margin:0 3px 3px 0}
.tl-clip.fast{background:repeating-linear-gradient(135deg,#DDEBF2 0 6px,#EAF3F7 6px 12px);box-shadow:inset 0 0 0 1px rgba(47,111,143,.35)}
.tl-clip.on{box-shadow:inset 0 0 0 2.5px var(--coral-2);background:#FFD9CB}
.tl-clip.fast.on{background:repeating-linear-gradient(135deg,#CFE2EC 0 6px,#E0EDF3 6px 12px)}
.tl-words{position:relative;height:22px;border-top:1px dashed var(--line)}
.tl-words.off{display:none}
.tl-w{position:absolute;top:3px;font:500 11px/16px var(--sans);white-space:nowrap;overflow:hidden;color:var(--ink);border-left:1px solid rgba(31,36,48,.15);padding-left:2px}
.tl-head{position:absolute;top:0;bottom:0;width:2px;margin-left:-1px;background:var(--coral-2);pointer-events:none;z-index:5}
.tl-head::before{content:"";position:absolute;top:0;left:-5px;width:12px;height:12px;border-radius:0 0 6px 6px;background:var(--coral-2)}
.tl-hint{font-size:12px;color:var(--ink-2);margin-top:.35rem}
.tl-hint.more{margin-top:.1rem}
.make{background:var(--paper);border-top:1px solid var(--line)}
.make .in{max-width:1180px;margin:0 auto;padding:.7rem clamp(16px,4vw,40px);display:flex;gap:1rem;align-items:center;justify-content:space-between;flex-wrap:wrap}
.make .sum{font-size:14px;color:var(--ink-2)}.make .sum b{color:var(--ink)}
#openCC{margin-left:auto;margin-right:.55rem}#openCC[hidden]{display:none!important}
.result{margin-top:1rem}
.result p{margin:.2rem 0}
.toast{position:fixed;left:50%;top:18px;transform:translateX(-50%);background:var(--ink);color:#fff;padding:.6rem 1rem;border-radius:999px;font-size:14px;opacity:0;transition:opacity .3s;pointer-events:none;z-index:70;max-width:90vw;text-align:center}
.toast.on{opacity:1}
"""

OUR_CSS = r"""
.finer{margin:.6rem 0 0}
.finer .say.sm{margin:.1rem 0 .2rem;font-size:12.5px}
.line.small{padding:.35rem .6rem;margin:.25rem 0 .1rem;border-width:1px;border-radius:10px;gap:.5rem}
.line.small span{font-size:13.5px;flex:1 1 160px}
.screen.pip.circ #vid{border-radius:0;box-shadow:none;max-width:none}
.vid{font:inherit;font-size:14px;color:var(--ink);max-width:100%;overflow-wrap:anywhere;text-align:left}
.vid:disabled{opacity:.5;cursor:default}
h1,.status,.line span,.say,.opt b,.opt span{overflow-wrap:anywhere}
.line span{min-width:0}
.s1>div{min-width:0}
.coming{font-size:13px;color:var(--ink-2);margin:.35rem 0 0}
.btn:focus-visible,.vid:focus-visible,.opt:focus-visible,.chip:focus-visible{outline:2px solid var(--coral-2);outline-offset:2px}
.tl-time{white-space:nowrap}
@media(max-width:520px){.who-row{grid-template-columns:1fr}.tl-scale{margin-left:0}}
.pk{display:block;width:100%;border:0;background:none;padding:0;font:inherit;color:inherit}
.pk:focus-visible,.vcard:focus-visible{outline:2px solid var(--coral-2);outline-offset:2px}
.vcard:disabled{opacity:.55;cursor:default}.vcard:disabled:hover{border-color:var(--line)}
.vcard b{overflow-wrap:anywhere}
.tools .chip{font-family:inherit}
.seg{user-select:none;-webkit-user-select:none;touch-action:none}
.sthumbs{user-select:none;-webkit-user-select:none}
.pmenu{max-width:calc(100vw - 16px)}
@media(max-width:520px){.fixbox{max-width:calc(100vw - 16px)}.fixbox input{min-width:0;width:120px;flex:1 1 100px}}
.screen{user-select:none;-webkit-user-select:none}
.screen .movable,.screen .knob,.screen .cap{touch-action:none}
.screen .cline{position:absolute;left:50%;top:0;bottom:0;width:1px;margin-left:-0.5px;background:#1f8fff;z-index:10;pointer-events:none;display:none}
.screen .cline.on{display:block}
.vol{position:absolute;left:10px;bottom:10px;z-index:11;display:flex;flex-direction:column;align-items:flex-start;gap:7px;max-width:calc(100% - 20px);cursor:default}
.volbar{display:flex;align-items:center;gap:6px;padding:4px 12px 4px 5px;border-radius:999px;background:rgba(20,22,28,.62);color:#fff}
.volbar button{display:grid;place-items:center;width:28px;height:28px;border:0;border-radius:50%;background:none;color:inherit;cursor:pointer;padding:0}
.volbar button:hover{background:rgba(255,255,255,.2)}
.volbar input{width:78px;margin:0;accent-color:#fff;cursor:pointer}
.vol .v-off,.vol.off .v-on{display:none}.vol.off .v-off{display:inline}
.volsay{border:0;border-radius:10px;padding:7px 11px;background:rgba(20,22,28,.85);color:#fff;font:600 13px/1.3 var(--sans);text-align:left;cursor:pointer}
.volbar button:focus-visible,.volbar input:focus-visible,.volsay:focus-visible{outline:2px solid #fff;outline-offset:2px}
html{scroll-padding-bottom:calc(var(--dock) + 12px)}
.tl-mb{gap:.3rem;white-space:nowrap}
@media(max-width:640px){#tlCut+.tl-sep{display:none}}
.tl-mb .nm{font-weight:500;color:var(--ink-2)}
.tl-mb .car{font-size:16px;line-height:1;color:var(--ink-2)}
.tl-row .vw{display:inline-grid;justify-items:start}
#tlCut .vw{justify-items:center}
.tl-row .vw>*{grid-area:1/1}
.tl-row .sz{visibility:hidden}
.tl-row .sz::before{content:attr(data-w)}
.tl-ur{display:inline-flex;align-items:center;gap:.45rem;flex:none}
.tl-mb.on{background:var(--ink);color:#fff;border-color:var(--ink)}
.tl-mb.on .nm,.tl-mb.on .car{color:rgba(255,255,255,.78)}
.tl-mb[aria-expanded=true]{border-color:var(--coral)}
.tl-ml{position:fixed;z-index:66;left:0;top:0;box-sizing:border-box;background:var(--paper);border-radius:12px;padding:.3rem;box-shadow:0 0 0 1px var(--line),0 14px 34px -12px rgba(31,36,48,.45);max-width:calc(100vw - 12px);max-height:calc(100vh - 12px);overflow-y:auto}
.tl-mi{display:flex;align-items:center;gap:.45rem;padding:.5rem .8rem .5rem .5rem;border-radius:8px;font:600 13px/1.2 var(--sans);color:var(--ink);cursor:pointer;white-space:nowrap;user-select:none;-webkit-user-select:none}
.tl-mi .tick{width:1em;text-align:center;visibility:hidden;color:var(--coral-2)}
.tl-mi[aria-checked=true] .tick{visibility:visible}
.tl-mi:hover,.tl-mi:focus-visible{background:#F3F1EB}
.tl-mi:focus{outline:none}
.tl-mi:focus-visible{outline:2px solid var(--coral-2);outline-offset:-2px}
.tl-x{user-select:none;-webkit-user-select:none}
.tl-mx{border-top:1px solid var(--line);margin-top:.3rem;padding:.5rem .5rem .35rem}
.tl-mx[hidden],.tl-mg[hidden]{display:none}
.tl-mg+.tl-mg{margin-top:.5rem}
.tl-mg .lb{display:block;font:600 11.5px/1.2 var(--sans);color:var(--ink-2);margin:0 0 .28rem .1rem}
.tl-seg{display:flex;border-radius:8px;box-shadow:inset 0 0 0 1px var(--line);overflow:hidden}
.tl-so{flex:1 1 auto;min-width:0;text-align:center;padding:.42rem .4rem;font:600 12.5px/1.2 var(--sans);color:var(--ink);cursor:pointer;white-space:nowrap;border-left:1px solid var(--line);user-select:none;-webkit-user-select:none}
.tl-so:first-child{border-left:0}
.tl-so:hover,.tl-so:focus-visible{background:#F3F1EB}
.tl-so[aria-checked=true]{background:var(--ink);color:#fff}
.tl-so:focus{outline:none}
.tl-so:focus-visible{outline:2px solid var(--coral-2);outline-offset:-2px}
"""


REELS_CSS = r"""
.reels{display:flex;flex-wrap:wrap;align-items:center;gap:.55rem;margin-top:.9rem;padding:.6rem .8rem;background:var(--paper);border:1px solid var(--line);border-radius:14px;max-width:52em}
.reels label{font:600 12.5px/1 var(--sans);color:var(--ink-2);letter-spacing:.02em}
.reels select,.reels input{font:600 13.5px/1.2 var(--sans);color:var(--ink);background:var(--cream);border:1px solid var(--line);border-radius:999px;padding:.5rem 2rem .5rem .85rem;min-width:11em;max-width:100%}
.reels select{appearance:none;-webkit-appearance:none;cursor:pointer;background-image:linear-gradient(45deg,transparent 50%,var(--ink-2) 50%),linear-gradient(135deg,var(--ink-2) 50%,transparent 50%);background-position:calc(100% - 16px) 52%,calc(100% - 11px) 52%;background-size:5px 5px;background-repeat:no-repeat}
.reels input{padding-right:.85rem}
.reels .btn{padding:.5rem .9rem;font-size:13px}
.reels .btn.new{background:var(--ink);color:#fff;border-color:var(--ink)}
.reels .msg{font-size:12.5px;color:var(--ink-2);flex-basis:100%}
.reels .msg:empty{display:none}
.reels [hidden]{display:none!important}
.reels #verRenBox{display:inline-flex;flex-wrap:wrap;align-items:center;gap:.55rem}
"""


def css():
    return VARS + STYLE + REELS_CSS + OUR_CSS
