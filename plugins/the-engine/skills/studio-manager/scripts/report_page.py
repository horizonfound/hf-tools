#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""
import html
import json
import os
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

MEDIA = {".cr2", ".cr3", ".arw", ".nef", ".dng", ".raf", ".orf", ".rw2", ".jpg", ".jpeg", ".heic", ".png", ".tif", ".tiff",
         ".mov", ".mp4", ".mxf", ".avi"}

CSS = """
:root{color-scheme:light}
*{box-sizing:border-box}
body{margin:0;background:var(--cream);color:var(--ink);font:400 16px/1.6 var(--sans);-webkit-font-smoothing:antialiased}
img{max-width:100%;display:block}h1,h2,h3,p{margin:0}
.wrap{max-width:1100px;margin:0 auto;padding:0 clamp(16px,3vw,32px)}
.bar{display:flex;align-items:center;gap:1rem;min-height:64px;border-bottom:1px solid var(--line)}
.brand{display:flex;align-items:baseline;gap:.6rem;white-space:nowrap}
.brand b{font:600 16px/1 var(--sans);letter-spacing:-.01em}
.brand small{font:600 10px/1 var(--sans);letter-spacing:.14em;text-transform:uppercase;color:var(--coral-2)}
.bar .when{margin-left:auto;font:500 13px/1 var(--sans);color:var(--ink-2);white-space:nowrap}
.bar .homelink{display:inline-flex;align-items:center;gap:.45em;margin-right:.25rem;font:600 13.5px/1 var(--sans);color:#fff;background:var(--ink);text-decoration:none;padding:10px 16px 10px 13px;border-radius:999px;white-space:nowrap;transition:background .2s}.bar .homelink:hover{background:var(--coral-2)}.bar .homelink .short{display:none}@media(max-width:560px){.bar .homelink .long{display:none}.bar .homelink .short{display:inline}}
.bar .nav{display:inline-flex;align-items:center;gap:.8rem;font:600 16px/1 var(--sans);color:#fff;text-decoration:none;padding:.5rem .5rem .5rem 1.3rem;border-radius:999px;background:var(--coral);border:1.5px solid var(--coral);white-space:nowrap;box-shadow:0 14px 28px -18px rgba(240,127,90,.9);transition:transform .35s var(--ease),box-shadow .35s var(--ease)}
.bar .nav .arr{width:34px;height:34px;border-radius:50%;background:var(--paper);color:var(--coral);display:grid;place-items:center;font-size:15px;transition:transform .35s var(--ease)}
.bar .nav:hover{transform:translateY(-2px);box-shadow:var(--shadow)}.bar .nav:hover .arr{transform:translate(2px,-2px)}
@media(max-width:600px){.bar .nav{font-size:14px;padding-left:1rem}}
.eyebrow{font:600 11px/1.3 var(--sans);letter-spacing:.14em;text-transform:uppercase;color:var(--coral-2)}
.h1{font:600 clamp(36px,5.4vw,64px)/1.02 var(--sans);letter-spacing:-.035em;text-wrap:balance;max-width:14em}
.h1.bad{max-width:16em}
.lede{font-size:clamp(16px,1.4vw,19px);color:var(--ink-2);max-width:36em;text-wrap:pretty}
.hero{display:grid;gap:1.2rem;padding:clamp(2.2rem,5vw,4rem) 0 clamp(1.6rem,3vw,2.4rem)}
.pill{display:inline-flex;align-items:center;gap:.7rem;padding:.4rem 1.2rem .4rem .45rem;border-radius:999px;font:500 14px/1 var(--sans);background:var(--paper);border:1.5px solid var(--ink);white-space:nowrap;width:max-content}
@media(max-width:420px){.pill{white-space:normal;width:auto;max-width:100%;line-height:1.3;justify-self:start}.pill .dot{flex:none}}
.pill .dot{width:30px;height:30px;border-radius:50%;background:var(--lime);display:grid;place-items:center;flex:none;color:var(--ink)}
.pill.bad{background:var(--coral);border-color:var(--coral);color:#fff}.pill.bad .dot{background:var(--paper);color:var(--coral)}
.pill.wait{background:var(--sun-l);border-color:var(--sun)}.pill.wait .dot{background:var(--sun)}
.stats{display:grid;grid-template-columns:repeat(4,1fr);border-top:1px solid var(--line);border-bottom:1px solid var(--line)}
.stat{padding:1.5rem 1.2rem;border-left:1px solid var(--line)}.stat:first-child{border-left:0}
.stat b{display:block;font:600 clamp(34px,4.2vw,54px)/1 var(--sans);letter-spacing:-.04em;font-variant-numeric:tabular-nums}
.stat span{display:block;margin-top:.6rem}
.problems{background:var(--coral);color:#fff;border-radius:var(--r);padding:clamp(1.4rem,3vw,2.2rem);display:grid;gap:.8rem;margin-top:1.4rem}
.problems .eyebrow{color:#fff;opacity:.85}.problems h2{font:600 clamp(22px,2.4vw,30px)/1.15 var(--sans);letter-spacing:-.02em}
.problems ul{margin:0;padding-left:1.2rem;display:grid;gap:.4rem;font-size:16px}.problems p{opacity:.92}
.teasers{position:relative;display:grid;grid-template-columns:repeat(6,1fr);gap:clamp(.6rem,1.6vw,1.2rem);padding:clamp(2.4rem,5vw,3.6rem) 0 clamp(1.8rem,3vw,2.6rem);align-items:end}
.teasers .ph{border-radius:22px;overflow:hidden;aspect-ratio:4/5;background:var(--sand-l);transform:rotate(var(--rot,0deg));transition:transform .6s var(--ease),box-shadow .6s var(--ease)}
.teasers .ph:hover{transform:rotate(0) translateY(-8px);box-shadow:var(--shadow)}
.teasers .ph img{width:100%;height:100%;object-fit:cover}
.teasers .ph:nth-child(2n){margin-bottom:1.6rem}
.chip{position:absolute;padding:.55rem 1rem;border-radius:999px;font:500 13px/1 var(--sans);color:var(--ink);border:3px solid var(--paper);box-shadow:0 12px 26px -12px rgba(31,36,48,.4);transform:rotate(var(--rot,0deg));z-index:2}
.f-sun{background:var(--sun-l)}.f-ocean{background:var(--ocean-l)}.f-lime{background:var(--lime)}.f-sand{background:var(--sand-l)}.f-paper{background:var(--paper)}
.teaser-note{font-size:13px;color:var(--ink-2);margin-top:-.6rem}
.peeks{padding:clamp(1.6rem,3vw,2.4rem) 0 .4rem}
.peeks .grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:clamp(.6rem,1.6vw,1.1rem);margin-top:1rem;align-items:end}
.peeks .ph{border-radius:18px;overflow:hidden;aspect-ratio:4/5;background:var(--sand-l);transform:rotate(var(--rot,0deg));transition:transform .6s var(--ease),box-shadow .6s var(--ease);position:relative}
.peeks .ph:hover{transform:rotate(0) translateY(-6px);box-shadow:var(--shadow)}
.peeks .ph img{width:100%;height:100%;object-fit:cover;display:block}
.peeks .ph small{position:absolute;left:.6rem;bottom:.5rem;font-size:11px;color:#fff;background:rgba(0,0,0,.42);padding:.15rem .5rem;border-radius:999px;backdrop-filter:blur(4px)}
.peeks .lede{margin-top:.4rem}
.ph[data-g]{cursor:zoom-in}
.big{position:fixed;inset:0;z-index:50;background:transparent;display:none;align-items:center;justify-content:center;cursor:zoom-out;padding:4vh 4vw}
.big.on{display:flex}.big .card{position:relative;background:var(--paper);border-radius:22px;padding:14px;box-shadow:0 40px 100px -24px rgba(31,36,48,.45),0 0 0 1px var(--line);cursor:default}
.big img{max-width:86vw;max-height:84vh;object-fit:contain;border-radius:12px;display:block}
.big .x{position:absolute;top:-14px;right:-14px;width:36px;height:36px;font:600 16px/1 var(--sans);color:var(--ink);background:var(--paper);border:1px solid var(--line);border-radius:50%;box-shadow:var(--shadow);cursor:pointer}
.big .nav{position:absolute;top:50%;transform:translateY(-50%);width:44px;height:44px;font:400 26px/1 var(--sans);color:var(--ink);background:var(--paper);border:1px solid var(--line);border-radius:50%;box-shadow:var(--shadow);cursor:pointer;opacity:.9}.big .nav:hover{opacity:1}.big .prev{left:-22px}.big .next{right:-22px}
.big small{position:absolute;bottom:-26px;left:50%;transform:translateX(-50%);color:var(--ink-2);font:500 12px var(--sans)}
.notes{padding:clamp(1.2rem,2.6vw,2rem) 0 .6rem}
.notes .grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,420px),1fr));gap:1rem;margin-top:1rem}
.note{background:#fff;border:1px solid var(--line,#e6e0d6);border-radius:22px;padding:1.4rem 1.5rem 1.2rem;display:flex;flex-direction:column;gap:.7rem}
.open-toast{position:fixed;left:50%;bottom:24px;transform:translateX(-50%) translateY(20px);background:var(--ink);color:#fff;padding:.7rem 1.2rem;border-radius:999px;font:500 14px var(--sans);opacity:0;transition:opacity .3s,transform .3s;pointer-events:none;z-index:60;max-width:90vw;text-align:center}.open-toast.on{opacity:1;transform:translateX(-50%) translateY(0)}.note-wrap{display:flex;flex-direction:column;gap:.55rem}.note-label{font-size:13px;letter-spacing:.12em}.note .to{font-size:13px;color:var(--ink-2);display:flex;justify-content:flex-end;gap:1rem;align-items:baseline}
.note .subj{font-weight:600;font-size:15px}
.note .body{white-space:pre-wrap;font-size:15px;line-height:1.55;margin:0;font-family:inherit}
.note .row{display:flex;gap:.6rem;align-items:center;margin-top:.3rem;flex-wrap:wrap}
.note .copy{border:0;border-radius:999px;padding:.6rem 1.1rem;background:var(--ink,#1e1e22);color:#fff;font:inherit;font-size:14px;cursor:pointer}
.note .copy.sub{background:transparent;color:var(--ink,#1e1e22);border:1px solid var(--line,#d8d1c6)}
.note .did{font-size:13px;color:var(--ink-2);opacity:0;transition:opacity .3s}
.note .did.on{opacity:1}
.note .empty{font-size:14px;color:var(--ink-2)}
.cards{display:grid;grid-template-columns:1fr 1fr;gap:1.25rem;padding:1rem 0 clamp(2.5rem,5vw,4rem)}
.where-card{justify-content:center}
.where-card .path{font:400 14px/1.45 var(--sans);color:var(--ink-2);word-break:break-all;background:var(--paper);border-radius:14px;padding:.75rem .9rem}
a.go{display:inline-flex;align-items:center;gap:.9rem;align-self:flex-start;padding:.5rem .5rem .5rem 1.4rem;border-radius:999px;background:var(--coral);color:#fff;font:500 17px/1 var(--sans);text-decoration:none;border:1.5px solid var(--coral);transition:transform .35s var(--ease),box-shadow .35s var(--ease)}
a.go:hover{transform:translateY(-2px);box-shadow:var(--shadow)}
a.go .arr{width:38px;height:38px;border-radius:50%;background:var(--paper);color:var(--coral);display:grid;place-items:center;font-size:17px;transition:transform .35s var(--ease)}
a.go:hover .arr{transform:translate(2px,-2px)}
.where-card .also{font-size:13px;color:var(--ink-2);word-break:break-all}
.card{border-radius:var(--r);padding:1.6rem;background:var(--paper);display:flex;flex-direction:column;gap:.8rem;min-height:220px}
.card h3{font:600 20px/1.25 var(--sans);letter-spacing:-.015em}
.card p{color:var(--ink-2);font-size:15px}.card p b{color:var(--ink);font-weight:600}
.bar-k{display:flex;height:12px;border-radius:6px;overflow:hidden;background:var(--sand-l)}.bar-k span{display:block;height:100%}
.legend{display:flex;flex-wrap:wrap;gap:6px 18px;color:var(--ink-2);font-size:13.5px}
.legend i{display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:6px;vertical-align:-1px}
.row{display:grid;gap:.15rem;padding:.7rem 0;border-top:1px solid var(--line)}.row:first-of-type{border-top:0;padding-top:0}
.row b{font-size:13px;font-weight:600}.row span{color:var(--ink-2);font-size:14px;word-break:break-all}
.card.f-lime p,.card.f-sun p{color:var(--ink)}
.big-ok{font:600 clamp(24px,2.4vw,30px)/1.15 var(--sans);letter-spacing:-.02em;text-wrap:balance}
.foot{background:var(--ink);color:var(--cream);overflow:hidden;margin-top:1rem}
.foot .wrap{padding-top:2rem;font-size:14px;text-align:center;opacity:.9}
.wordmark{font:600 clamp(40px,11.2vw,144px)/.78 var(--sans);letter-spacing:-.04em;white-space:nowrap;text-transform:uppercase;text-align:center;margin:1.2rem 0 -.22em;color:var(--coral)}
@media(max-width:900px){.stats{grid-template-columns:1fr 1fr}.stat:nth-child(3){border-left:0}.stat:nth-child(n+3){border-top:1px solid var(--line)}
.teasers{grid-template-columns:repeat(3,1fr)}.cards{grid-template-columns:1fr}}
@media(max-width:600px){.teasers{grid-template-columns:repeat(2,1fr)}.bar .when{display:none}}
"""

sys.path.insert(0, str(Path(__file__).resolve().parent))
from first_look import CSS as SHOOTS_CSS, shoots_section
import first_look
import brand
import look
import this_computer
import clips
import record_file
this_computer.utf8_output()
MEDIA |= set(getattr(this_computer, "MORE_RAW", ()))

PALETTE = ["#F07F5A", "#5EB5A9", "#F2CF72", "#9C8BD6", "#2F6F6B", "#CDE9D6"]
ROTS = [-3, 2, -1.5, 2.5, -2, 1.5]


FALL_WORDS = {"again": "Play it again"}
FALL_MOST = 40
FALL_FLIGHTS = 40
FALL_DUR = 2200
FALL_FLIGHT = 1600
FALL_FLIGHT_MORE = 400
FALL_WAIT = 0
FALL_LOAD = 1200
FALL_CSS = """
.fallp{position:fixed;left:0;top:0;height:92px;border-radius:6px;overflow:hidden;pointer-events:none;z-index:60;will-change:transform,opacity;box-shadow:0 0 0 2px rgba(255,255,255,.9),0 0 18px rgba(255,236,190,.75),0 10px 22px rgba(31,36,48,.25)}
.fallp img{height:100%;width:auto;max-width:none;display:block}
.twk{position:fixed;left:0;top:0;width:14px;height:14px;pointer-events:none;z-index:61;will-change:transform,opacity}
.twk::before,.twk::after{content:'';position:absolute;left:50%;top:50%;background:#fff;border-radius:2px;box-shadow:0 0 8px 2px rgba(255,214,140,.9)}
.twk::before{width:2px;height:14px;margin:-7px 0 0 -1px}.twk::after{width:14px;height:2px;margin:-1px 0 0 -7px}
.stats.falls{position:relative}.stats.falls .stat{transition:background .4s}
.stats.falls .stat.catch{animation:statpop .32s var(--ease)}@keyframes statpop{50%{transform:scale(1.06)}}
.stats.falls .stat.glow{background:linear-gradient(180deg,rgba(242,207,114,.22),rgba(242,207,114,0))}
.stats.falls .stat b span{display:inline;margin:0}
.stats.falls .stat b .fall-real{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);clip-path:inset(50%);white-space:nowrap}
.fall-again{position:absolute;right:0;top:100%;margin-top:4px;font:600 12px/1 var(--sans);color:var(--ink-2);background:none;border:0;cursor:pointer;padding:8px 2px;visibility:hidden;opacity:0;transition:opacity .4s}
.fall-again.on{visibility:visible;opacity:1}.fall-again:hover{color:var(--ink)}
"""
FALL_JS = r"""<script>
(function(){
  var D=__FALL__, box=document.querySelector('.stats');
  if(!box||!D.pics.length||!window.IntersectionObserver||!Element.prototype.animate||!window.matchMedia) return;
  if(matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  const bs=[...box.querySelectorAll('.stat b')], target=box.querySelector('.stat'), finals=bs.map(b=>b.textContent);
  if(!target) return;
  const sleep=ms=>new Promise(r=>setTimeout(r,ms));
  const FALL_N=D.n, FALL_DUR=D.dur, FLIGHT_MS=D.flight, FLIGHT_MORE=D.more, FALL_WAIT=D.wait, LOAD_MS=D.load;
  let run=0, playing=false, ticks=null, good=[];
  const at=(text,f)=>text.split(/(\d[\d,]*\.?\d*)/).map((x,i)=>{ if(i%2===0) return x;
    const dec=(x.split('.')[1]||'').length, n=parseFloat(x.replace(/,/g,''))*f;
    return dec?n.toFixed(dec):Math.round(n).toLocaleString('en-US'); }).join('');
  function zero(){ box.style.minHeight=box.offsetHeight+'px';
    ticks=bs.map((b,k)=>{ b.textContent='';
    const t=document.createElement('span'); t.setAttribute('aria-hidden','true'); t.textContent=at(finals[k],0);
    const r=document.createElement('span'); r.className='fall-real'; r.textContent=finals[k];
    b.appendChild(t); b.appendChild(r); return t; }); }
  function settle(){ ticks=null; bs.forEach((b,k)=>{ b.textContent=finals[k]; }); box.style.minHeight=''; }
  function stop(){ run++; playing=false; document.querySelectorAll('.fallp,.twk').forEach(n=>n.remove());
    target.classList.remove('catch','glow'); settle(); btn.classList.add('on'); }
  box.classList.add('falls');
  const btn=document.createElement('button'); btn.className='fall-again'; btn.type='button';
  btn.textContent='↻ '+D.again; box.appendChild(btn);
  function twinkle(x,y){ const s=document.createElement('i'); s.className='twk'; s.setAttribute('aria-hidden','true'); document.body.appendChild(s);
    const a=s.animate([{transform:'translate('+x+'px,'+y+'px) scale(0) rotate(0)',opacity:0},
      {transform:'translate('+x+'px,'+y+'px) scale(1) rotate(45deg)',opacity:1,offset:.4},
      {transform:'translate('+x+'px,'+(y+30)+'px) scale(0) rotate(90deg)',opacity:0}],{duration:900,easing:'ease-out'});
    a.onfinish=a.oncancel=()=>s.remove(); }
  async function fly(i,N,dur,me){
    await sleep(i*(dur*.62/N)+Math.random()*120); if(me!==run) return;
    const W=innerWidth, H=innerHeight, tr=target.getBoundingClientRect(), tx=tr.left+tr.width*.35, ty=tr.top+tr.height*.4;
    const el=document.createElement('div'); el.className='fallp'; el.setAttribute('aria-hidden','true');
    const im=document.createElement('img'); im.alt=''; im.src=good[i%good.length]; el.appendChild(im); document.body.appendChild(el);
    const x0=W*(.06+Math.random()*.88), y0=-120-Math.random()*80, yMid=H*(.18+Math.random()*.22), sw=24+Math.random()*40,
      ph=Math.random()*6.28, spin=(Math.random()-.5)*50, flip=(Math.random()<.5?-1:1)*(18+Math.random()*28), f=[], Q=40;
    for(let q=0;q<=Q;q++){ const t=q/Q; let x,y,rz,ry,sc,op;
      if(t<.62){ const u=t/.62;
        x=x0+Math.sin(ph+u*5)*sw; y=y0+(yMid-y0)*u; rz=spin*Math.sin(ph+u*4); ry=flip*Math.sin(ph+u*3); sc=1; op=Math.min(1,u*3); }
      else{ const u=(t-.62)/.38, g=u*u*(3-2*u), xs=x0+Math.sin(ph+5)*sw;
        x=xs+(tx-xs)*g; y=yMid+(ty-yMid)*g-Math.sin(u*Math.PI)*60; rz=spin*(1-u); ry=flip*Math.sin(ph+3)*(1-u); sc=1-.78*g; op=u>.92?(1-u)/.08:1; }
      f.push({transform:'translate('+x.toFixed(1)+'px,'+y.toFixed(1)+'px) rotate('+rz.toFixed(1)+'deg) rotateY('+ry.toFixed(1)+'deg) scale('+sc.toFixed(3)+')',opacity:op,offset:t}); }
    const d=FLIGHT_MS+Math.random()*FLIGHT_MORE, a=el.animate(f,{duration:d,easing:'linear',fill:'forwards'});
    for(let k=1;k<=3;k++) setTimeout(()=>{ if(me!==run||!el.isConnected) return; const r=el.getBoundingClientRect();
      if(r.width) twinkle(r.left+Math.random()*r.width,r.top+Math.random()*r.height); },d*(k*.18));
    try{ await a.finished; }catch(e){}
    el.remove(); if(me!==run) return;
    target.classList.remove('catch'); void target.offsetWidth; target.classList.add('catch','glow');
    clearTimeout(target._g); target._g=setTimeout(()=>target.classList.remove('glow'),500);
    twinkle(tx+(Math.random()-.5)*40,ty-10);
  }
  async function play(){
    if(playing||!good.length) return;
    playing=true; const me=++run; btn.classList.remove('on'); if(!ticks) zero();
    const N=FALL_N, dur=FALL_DUR, t0=performance.now();
    (function tick(){ if(me!==run||!ticks) return;
      const f=Math.min(1,(performance.now()-t0)/(dur+900)), e=f<.5?2*f*f:1-Math.pow(-2*f+2,2)/2;
      ticks.forEach((t,k)=>{ t.textContent=at(finals[k],e); });
      if(f<1) requestAnimationFrame(tick); else settle(); })();
    try{ await Promise.all(Array.from({length:N},(_,i)=>fly(i,N,dur,me))); if(me===run) await sleep(900); }catch(e){}
    if(me===run) stop();
  }
  btn.addEventListener('click',play);
  document.addEventListener('visibilitychange',()=>{ if(document.hidden&&(playing||ticks)) stop(); });
  window.addEventListener('beforeprint',()=>{ if(playing||ticks) stop(); });
  let nav='navigate'; try{ nav=(performance.getEntriesByType('navigation')[0]||{}).type||'navigate'; }catch(e){}
  const load=()=>Promise.all(D.pics.map(u=>{ const i=new Image(); i.src=u; return i.decode().then(()=>{ if(i.naturalWidth) good.push(u); },()=>{}); }));
  if(nav!=='navigate'||document.hidden){ load().then(()=>{ if(good.length) btn.classList.add('on'); }); return; }
  zero();
  Promise.race([load(),sleep(LOAD_MS)]).then(()=>{
    if(!good.length||document.hidden){ if(ticks&&!playing) settle(); if(good.length) btn.classList.add('on'); return; }
    const io=new IntersectionObserver(es=>{ if(es.some(e=>e.isIntersecting)){ io.disconnect(); setTimeout(()=>{ if(!document.hidden) play(); },FALL_WAIT); } },{threshold:.6});
    io.observe(box);
  });
})();
</script>"""


def fall_pictures(studio, most=FALL_MOST):
    import urllib.parse as up
    studio = Path(studio)
    out, seen = [], set()

    def take(folder, name):
        name = str(name)
        if name.count("/") == 1 and folder == "sneak-peeks":
            folder, name = folder + "/" + name.split("/")[0], name.split("/")[1]
        if "/" in name or "\\" in name or not name.lower().endswith((".jpg", ".jpeg")) or (folder, name) in seen:
            return
        if (studio / folder / name).is_file():
            seen.add((folder, name))
            out.append(up.quote(folder) + "/" + up.quote(name))

    try:
        groups = json.loads((studio / "groups.json").read_text(encoding="utf-8")).get("groups", [])
    except (ValueError, OSError, AttributeError):
        groups = []
    for g in groups if isinstance(groups, list) else []:
        if isinstance(g, dict):
            for name in list(g.get("previews") or []) + list(g.get("clip_previews") or []):
                take("groups", name)
    if not out and (studio / "groups").is_dir():
        for f in sorted((studio / "groups").glob("g*.jpg")):
            take("groups", f.name)
    try:
        for pv, _ in sneak_peeks(studio)[0]:
            take("sneak-peeks", pv.relative_to(studio / "sneak-peeks").as_posix())
    except (KeyError, TypeError, AttributeError):
        pass
    if not out and (studio / "previews").is_dir():
        for f in sorted((studio / "previews").glob("*.jpg")):
            take("previews", f.name)
    if len(out) > most:
        step = (len(out) - 1) / (most - 1)
        out = [out[round(i * step)] for i in range(most)]
    return out


def fall_script(manifest, studio, all_good, card=None):
    if not all_good or manifest.get("sample") or card or not manifest.get("files"):
        return ""
    pics = fall_pictures(studio)
    if not pics:
        return ""
    data = json.dumps({"pics": pics, "again": FALL_WORDS["again"], "n": FALL_FLIGHTS, "dur": FALL_DUR, "flight": FALL_FLIGHT,
                       "more": FALL_FLIGHT_MORE, "wait": FALL_WAIT, "load": FALL_LOAD}).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    return FALL_JS.replace("__FALL__", data)


V35 = {
    "backups": "Your backups",
    "next_q": "Got another card from this shoot?",
    "next_small": "Its photos go in the same folder as these.",
    "next_btn": "Back up the next card",
    "new_q": "Have a different shoot to back up?",
    "new_small": "It gets its own folder and its own report.",
    "new_btn": "Back up a new shoot",
    "two_q": "Want a second backup, for extra security?",
    "two_btn": "Make a second copy",
    "two_h": ("Make a ", "second backup"),
    "two_p": "The same folders and photos, on another drive, checked one by one the same way. Keep your card in until it's done.",
    "two_plug": "Don't see your drive? Plug it in and it shows up here.",
    "two_go": "Make the second copy",
    "two_cancel": "Cancel",
    "two_done": "\u2713 Second copy made on {drive}. Every photo checked.",
    "two_both": "\u2713 Two copies: {main} and {second}",
    "free": "{free} free",
}
NEXT_CARD_SAME_FOLDER = False
OUR_V35 = {
    "next_small_report": "It goes on this same report. Its photos get a folder of their own, next to these.",
    "next_opening": "Opening Back up a card...",
    "next_cant": "I couldn't open Back up a card just now. Go back to home and press Back up a card.",
    "next_not_live": "Ask the Assistant to show the report, and this button will work.",
    "two_p_folder": "The same folders and photos, on another drive, checked one by one the same way.",
    "two_close": "Close",
    "two_made_plain": "\u2713 Second copy made on {drive}.",
    "own_disk": ("Your photos are on this {computer}'s own disk. An external drive is safer: if anything happens to "
                 "the computer, the photos on it go too. Plug one in before your next backup and pick it in Back up a card."),
}
V41 = {
    "step1_q": "Do you have another card from this shoot?",
    "step1_btn": "Back up the next card",
    "step2_q": "No more cards? Make a second backup for extra security.",
    "step2_small": "Best once every card from this shoot is in. The same folders and photos go on another drive, checked one by one.",
    "step2_btn": "Make a second backup",
    "new_q": "Have a different shoot to back up?",
    "new_small": "It gets its own folder and its own report.",
    "new_btn": "Back up a new shoot",
    "ctg": ("Your camera also keeps {n} small file{s} on the card ({kinds}) to track its photo numbers. {it_isnt} a photo, so "
            "{it} kept with the backup's records instead of in your shoot's folder. You don't need to do anything with {them}."),
    "fold_q": "Which folder on {drive}?",
    "fold_in": "It goes in {where}. Each shoot gets a folder there, named the same as on {main}.",
    "fold_new": "+ New folder",
    "fold_make": "Make it",
    "fold_name": "Name the new folder",
    "fold_none": "No folders in here yet. It can go right here.",
    "fold_more": "There are more folders in here than fit. Open one, or make a new one.",
    "loading": "Loading…",
    "other_files": ("{n} file{s} on the card {isnt} a photo or a video clip ({kinds}). {it_was} copied and checked, and kept with "
                    "the backup's records instead of in your shoot's folder. Nothing was deleted."),
}
CAMERA_FILES = {"ctg", "thm", "lrv", "bdm", "cpi", "mpl"}
NEXT_CARD_BOX = True
NEXT_CARD_AT = "/backups#backup"
OUR_V35.update({
    "short_card_h": "Keep the card: not everything on it could be read",
    "short_folder_h": "Not everything in the folder could be read",
    "short_away_h": "Not everything in the folder is on this computer",
    "short_p": "{ok} file{s} that could be read {is_} copied, and every one was {checked}.",
    "short_checked_card": "checked against the card, byte for byte",
    "short_pill_card": "Keep the card for now",
    "short_pill_folder": "Not everything was copied",
    "unlisted_card": "I couldn't read the folder {folder} on the card, so nothing in it was copied.",
    "unlisted_folder": "I couldn't read the folder {folder} inside it, so nothing in it was copied.",
    "unlisted_top": "the top folder",
    "not_here": ("{n} photo{s} in this folder {is_} only in iCloud, not on this computer, so {they} could not be copied: "
                 "{names}. Let {them} download first (open the folder in iCloud Drive and wait until the cloud mark is "
                 "gone), then back the folder up again."),
    "gone_card": "{n} file{s} that would not copy {is_} no longer on the card: {names}.",
    "gone_folder": "{n} file{s} that would not copy {is_} no longer in the folder you backed up: {names}.",
    "left_out_h": "Everything else in the folder, {n} file{s}, safely backed up and ",
    "left_out_v": "verified.",
    "left_out": ("{n} folder{s} inside it {was} left out: {names}. Hidden folders, and links to folders kept somewhere "
                 "else, are not followed. If there are photos in {them} you want backed up, back {them} up on {own} own."),
    "locked": ("{n} file{s} {was} protected in your camera. The mark stays on the card; the cop{ies} on your drive {is_} not "
               "locked, so you can rename and edit {them}."),
    "aside": "{n} earlier cop{ies} that did not match {was} kept aside with the backup's records. Nothing was deleted.",
    "moved_aside": ("{n} file{s} already on your drive {was} different from the card's, so {it} {was} moved out of the way, as "
                    "you asked, and the card's own used: {names}. Nothing was deleted: what was there is kept with the backup's records."),
})
OUR_V35.update({
    "hurt_h": "Something needs you before this is ",
    "hurt_v": "safe.",
    "hurt_p": "Nothing on the memory card has been changed. Keep it until this is sorted out.",
    "hurt_p_folder": "Nothing in the folder you backed up has been changed. Keep it until this is sorted out.",
    "hurt_box": "What needs a look",
    "unshown": ("{n} file{s} of a kind the Assistant can't show ({kinds}) {was} copied and checked, and kept with the "
                "backup's records instead of in your shoot's folder. Nothing was deleted."),
})
OLD_OPTIONS = False

OUR_WORDS = {
    "opts_h": "Anything you'd like to change?",
    "opts_lede": "Your photos are safe either way. These are here if you want them.",
    "sc_button": "Make a second copy",
    "sc_which": "Which drive should the second copy go on?",
    "sc_none": "I can't see another drive. Plug one in, then press Look again.",
    "sc_look": "Look again",
    "sc_always": "Do this after every backup",
    "sc_go": "Make the second copy",
    "sc_made": "Second copy made on {drive}.",
    "sc_starting": "Starting the copy to {drive}...",
    "sc_changed": "The drives changed since this was opened. Pick your drive again.",
    "sc_cant": "I couldn't start the copy just now. Tell the Assistant and it'll sort it out.",
    "sc_not_live": "Ask the Assistant to show the report, and this button will work.",
    "sc_looking": "Looking for your drives...",
    "sc_reader": "{drive} is in a card reader. Use it for your second copy only if it is a drive you never format.",
    "opt_cant": "That didn't work just now. Tell the Assistant and it'll sort it out.",
    "opt_looking": "One moment...",
    "copy": "Copy",
    "copied": "Copied. Paste it in the chat.",
    "copy_cant": "I couldn't copy it for you. Select the line and copy it yourself.",
    "oc_button": "This shoot continues on another card",
    "oc_which": "Which backup is the other card?",
    "oc_none": "Back up the other card first: put it in and say backup now. Then come back here and pick it.",
    "oc_go": "Put them on one report",
    "oc_quiet": "Each card's photos stay in their own folders.",
    "oc_done": "Done. Both cards are on one report now. Picked the wrong one? Tell the Assistant and it will take them apart.",
    "oc_done_many": "Done. All {n} cards are on one report now. Picked the wrong one? Tell the Assistant and it will take them apart.",
    "oc_changed": "Your backups changed since this was opened. Press the button again.",
    "oc_cant": "I couldn't put them on one report just now. Tell the Assistant and it'll sort it out.",
    "nm_button": "Change how my shoots are named",
    "nm_q": "How should a shoot folder be named?",
    "nm_now": "how they're named now",
    "nm_apply": "Rename this backup's shoots to match",
    "nm_save": "Save",
    "nm_own": "Name them your own way? Copy this into the chat:",
    "nm_own_line": "Change how my shoots are named",
    "nm_saved": "Saved. Your next backup's shoots will be named like {example}.",
    "nm_saved_renaming": "Saved. Renaming this backup's shoots to match...",
    "nm_renaming": "Renaming this backup's shoots to match: {done} of {total}.",
    "nm_done": "Done. This backup's shoots are renamed to match, and your next backup's will be named like {example}.",
    "nm_problem": "Saved for your next backup, but a shoot here could not be renamed. Tell the Assistant and it'll sort it out.",
    "nm_cant": "I couldn't save that just now. Tell the Assistant and it'll sort it out.",
    "nm_wait": "A second copy of this backup is being made right now. Try this again when it's done.",
    "nd_button": "Use a different drive next time",
    "nd_q": "Where should your next backup go?",
    "nd_now": "where they go now",
    "nd_save": "Save",
    "nd_saved": "Saved. Your next backup goes to {drive}. The photos from this backup stay where they are.",
    "nd_same": "Your backups already go to {drive}. Nothing changed.",
    "ns_button": "Put these shoots in one folder",
    "ns_note": ("For mini sessions, or one shoot that was split in two. This opens Name your shoots, where you can keep "
                "them together. To put only some of them together, tell the Assistant which ones."),
    "ns_opening": "Opening Name your shoots...",
    "nd_second": ("{drive} is where your second copies go, so your photos can't go there first as well. "
                  "Pick another drive, or tell the Assistant to change your second copy."),
    "nd_gone": "I can't see {drive} right now. Is it plugged in?",
    "nd_changed": "The drives changed since this was opened. Press the button again.",
    "f_unchanged_now": "Nothing in the folder you backed up has been changed",
    "f_checked": "checked against the original, byte for byte",
    "f_as_it_was": "The folder you backed up is exactly as it was: nothing in it was changed, renamed or deleted.",
    "f_pill": "Everything is copied and checked",
    "f_pill_wait": "Not finished yet",
    "f_chip": "copied and checked",
    "f_chip_wait": "not finished yet",
    "f_keep": "Nothing in the folder you backed up was changed. Leave it as it is until this report says every file is checked.",
    "f_foot": "The folder you backed up is exactly as it was.",
    "aside_undated": "{n} with no date could not be sorted into a shoot: set aside, not deleted.",
    "own_disk": ("Your photos are on this {computer}'s own disk. An external drive is safer: if anything happens to "
                 "the computer, the photos on it go too. Plug one in and press Use a different drive next time."),
}
OPTIONS_CSS = """
.opts{display:grid;gap:.5rem;padding-top:clamp(2rem,4vw,3rem);padding-bottom:.6rem}
.opts .h2{font:600 clamp(24px,3vw,34px)/1.1 var(--sans);letter-spacing:-.025em;text-wrap:balance}
.opt{display:grid;gap:.8rem;background:var(--paper);border-radius:var(--r);padding:1.1rem 1.3rem;margin-top:.8rem}
.opt-row{display:flex;flex-wrap:wrap;align-items:center;gap:.7rem 1.1rem}
.opt-btn,.opt-go{font:600 15px/1 var(--sans);padding:.8rem 1.25rem;border-radius:999px;border:1.5px solid var(--ink);background:var(--paper);color:var(--ink);cursor:pointer}
.opt-go{background:var(--ink);color:#fff;justify-self:start}
.opt-btn:disabled,.opt-go:disabled{opacity:.45;cursor:default}
.opt-say,.opt-made{font-size:15px;line-height:1.45;color:var(--ink-2);max-width:40em}
.opt-made{color:var(--ink);font-weight:500}
.opt-note{font-size:14px;color:var(--ink-2)}
.opt-panel{display:grid;gap:.7rem;border-top:1px solid var(--line);padding-top:.9rem}
.opt-q{font:600 16px/1.3 var(--sans)}
.opt-drives{display:grid;gap:.45rem}
.opt-drives label,.opt-tick{display:flex;align-items:center;gap:.6rem;font-size:15px;cursor:pointer}
.opt-link{font:600 14px/1 var(--sans);background:none;border:0;padding:0;color:var(--coral-2);text-decoration:underline;cursor:pointer;justify-self:start}
.opt [hidden]{display:none}
.opt-now{color:var(--ink-2);font-size:13.5px}
.opt-own{display:grid;gap:.45rem;border-top:1px solid var(--line);padding-top:.8rem}
.where-card .own-disk{font-size:13.5px;line-height:1.5;color:var(--ink-2)}
"""
V35_CSS = """
.hero .h1{max-width:none;text-wrap:initial}.hero .lede{max-width:none}
.hero .h1:not(.bad){font-size:clamp(30px,4.6vw,56px)}
.bar .homelink.plain{background:transparent;color:var(--ink);border:1.5px solid var(--ink);padding:8.5px 14px}
.bar .homelink.plain:hover{background:var(--ink);color:#fff}
.nx{margin:28px 0 0;background:var(--paper);border-radius:22px;box-shadow:0 18px 40px -30px rgba(31,36,48,.45);padding:4px 22px}
.nx-line{display:flex;gap:16px;align-items:center;justify-content:space-between;flex-wrap:wrap;padding:16px 0}
.nx-line+.nx-line{border-top:1px solid var(--line)}
.nx-line b{display:block;font:600 17px/1.25 var(--sans)}
.nx-line span{display:block;font-size:14px;color:var(--ink-2);margin-top:2px}
.nx-say{font-size:14px;color:var(--ink-2);margin:0;padding:0 0 12px}.nx-say:empty{display:none}
.rp-pill{font:600 14px/1 var(--sans);border-radius:999px;padding:11px 17px;cursor:pointer;border:1.5px solid var(--ink);background:var(--paper);color:var(--ink);white-space:nowrap}
.rp-pill:hover{background:var(--ink);color:#fff}
.rp-pill.coral{background:var(--coral);border-color:var(--coral);color:#fff;box-shadow:0 14px 28px -18px rgba(240,127,90,.9)}
.rp-pill.coral:hover{background:var(--coral-2);border-color:var(--coral-2)}
.rp-pill:disabled{opacity:.45;cursor:default}
.rp-link{background:none;border:0;padding:0;font:600 14px/1 var(--sans);text-decoration:underline;text-underline-offset:3px;cursor:pointer;color:var(--ink)}
.two{margin:26px 0 0;display:flex;gap:14px;align-items:center;flex-wrap:wrap;font-size:15px}
.two [hidden],.two-pop [hidden]{display:none}
.two .ok,.two-box .ok{color:#2f7d57;font-weight:600}
.two-notes{display:grid;gap:.3rem;margin:.5rem 0 0}.two-notes p{font-size:14px;color:var(--ink-2)}.two-notes p[hidden]{display:none}
.two-pop{position:fixed;inset:0;z-index:90;background:rgba(31,36,48,.45);display:grid;place-items:center;padding:16px}
.two-pop[hidden]{display:none}
.two-box{width:min(540px,100%);background:var(--cream);border-radius:24px;padding:26px;max-height:calc(100vh - 32px);overflow:auto}
.two-box h3{margin:0;font:600 26px/1.15 var(--sans)}.two-box h3 em{font-style:normal;color:var(--coral-2)}
.two-box p{margin:10px 0 0;font-size:15px;color:var(--ink-2)}
.two-box p.small{font-size:13.5px}
.two-drives{display:grid;gap:8px;margin-top:16px}
.two-drv{display:flex;gap:12px;align-items:center;background:#fff;border:1.5px solid var(--line);border-radius:16px;padding:12px 14px;cursor:pointer;text-align:left;font:inherit;color:var(--ink);width:100%}
.two-drv[aria-pressed=true]{border-color:var(--ink)}
.two-drv i{width:46px;height:32px;background:#222;border-radius:6px;flex:none}
.two-drv b{display:block;font:600 16px/1.25 var(--sans)}.two-drv small{color:var(--ink-2);font-size:13.5px}.two-drv small.two-ask{display:block;margin-top:4px;color:var(--ink)}
.two-go{display:flex;gap:10px;margin-top:16px;align-items:center;flex-wrap:wrap}
.two-bar{height:6px;background:var(--line);border-radius:6px;margin-top:16px;overflow:hidden}.two-bar i{display:block;height:100%;width:0;background:var(--coral);transition:width .25s}
.where-card .path{word-break:normal;overflow-wrap:anywhere}
.two-fold{margin-top:14px;background:#fff;border-radius:16px;padding:12px 14px}.two-fold[hidden]{display:none}
.two-fold .fq{margin:0 0 6px;font:600 14px var(--sans);color:var(--ink)}
.two-fold .fcr{display:flex;flex-wrap:wrap;gap:4px;align-items:center;font-size:13px;color:var(--ink-2);margin-bottom:6px}
.two-fold .fcr button{border:0;background:none;padding:2px 4px;font:600 13px var(--sans);color:var(--ink);cursor:pointer;text-decoration:underline;text-underline-offset:2px}
.two-fold .flist{display:grid;gap:4px;max-height:220px;overflow:auto}
.two-fold .frow{display:flex;gap:10px;align-items:center;width:100%;text-align:left;background:var(--cream);border:0;border-radius:10px;padding:9px 12px;font:inherit;color:var(--ink);cursor:pointer}
.two-fold .frow i{width:18px;height:14px;background:#C9A86A;border-radius:2px;flex:none}.two-fold .frow .ar{margin-left:auto;color:var(--ink-2)}
.two-fold .fnew{display:flex;gap:8px;margin-top:8px}.two-fold .fnew input{flex:1;min-width:0;padding:9px 11px;border:1px solid var(--line);border-radius:10px;font:15px var(--sans)}
.two-fold .rp-link{margin-top:8px}
.two-fold .fin{margin:10px 0 0;font-size:13.5px;color:var(--ink-2)}
.nx2{background:var(--paper);border-radius:22px;box-shadow:0 18px 40px -30px rgba(31,36,48,.45);padding:6px 24px;margin:28px 0 8px}
.nx2-step{display:grid;grid-template-columns:34px minmax(0,1fr) auto;gap:16px;align-items:center;padding:16px 0}
.nx2-step+.nx2-step{border-top:1px solid var(--line)}
.nx2-step [hidden]{display:none}
.nx2-n{width:30px;height:30px;border-radius:50%;background:var(--ink);color:#fff;display:grid;place-items:center;font:700 14px/1 var(--sans)}
.nx2-step+.nx2-step .nx2-n{background:var(--line);color:var(--ink)}
.nx2-t b{display:block;font:600 19px/1.25 var(--sans);margin-bottom:4px}
.nx2-t span{display:block;font-size:14px;color:var(--ink-2);line-height:1.45}
.nx2-t .ok{color:#2f7d57;font-weight:600;margin-top:4px}
.nx2 .nx-say{padding:0 0 12px}
.nx2-new{display:flex;gap:16px;align-items:center;justify-content:space-between;border:1px solid var(--line);border-radius:18px;padding:16px 20px;margin:26px 0 8px}
.nx2-new b{display:block;font:600 16px/1.25 var(--sans)}
.nx2-new span{display:block;font-size:13.5px;color:var(--ink-2);margin-top:2px}
.ctg{font-size:14px;line-height:1.5}
@media (max-width:640px){.nx2-step{grid-template-columns:34px minmax(0,1fr)}.nx2-step .rp-pill{grid-column:2;justify-self:start}.nx2-new{flex-direction:column;align-items:flex-start}}
.bkfr{position:fixed;inset:0;z-index:95;background:transparent}
.bkfr[hidden]{display:none}
.bkfr iframe{position:absolute;inset:0;width:100%;height:100%;border:0;background:transparent}
"""
NEXT_SCRIPT = r"""<script>
(function(){
  var box=document.getElementById('nx'); if(!box) return;
  var W=JSON.parse(document.getElementById('nx-words').textContent), live=location.protocol==='http:'||location.protocol==='https:', busy=false, fr=null, from='';
  function shut(){ if(fr){ fr.remove(); fr=null; } }
  window.addEventListener('message',function(ev){
    if(!fr||ev.origin!==from||!ev.data||typeof ev.data!=='object') return;
    if(ev.data.bk==='close') shut();
    else if(ev.data.bk==='started'&&typeof ev.data.home==='string'&&ev.data.home.indexOf(from+'/')===0){ (window.top||window).location.href=ev.data.home; }
  });
  document.addEventListener('click',function(ev){
    var b=ev.target.closest('button[data-k]'); if(!b||busy) return;
    var say=b.closest('section,.nx2')&&b.closest('section,.nx2').querySelector('.nx-say')||document.getElementById('nx-say');
    if(!live){ say.textContent=W.next_not_live; return; }
    busy=true; say.textContent=W.next_opening;
    fetch('next-card',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({kind:b.dataset.k})})
      .then(function(r){ return r.json(); }).then(function(j){ busy=false;
        if(j&&j.ok&&j.url&&/^http:\/\/(127\.0\.0\.1|localhost):\d+\//.test(j.url)){
          say.textContent=''; from=j.url.match(/^http:\/\/[^\/]+/)[0]; shut();
          fr=document.createElement('div'); fr.className='bkfr'; var f=document.createElement('iframe'); f.title=b.textContent;
          f.src=from+'/backup-box'; fr.appendChild(f); document.body.appendChild(fr); try{ f.focus(); }catch(e){}
        }
        else say.textContent=(j&&j.words)||W.next_cant;
      }).catch(function(){ busy=false; say.textContent=W.next_cant; });
  });
})();
</script>"""
TWO_SCRIPT = r"""<script>
(function(){
  var line=document.getElementById('opt-second'); if(!line) return;
  var W=JSON.parse(document.getElementById('sc-words').textContent);
  function $(id){ return document.getElementById(id); }
  var open=$('sc-open'), q=$('sc-q'), say=$('sc-say'), keep=$('sc-keep'), made=$('sc-made'), behind=$('sc-behind'),
      pop=$('sc-panel'), list=$('sc-drives'), none=$('sc-none'), go=$('sc-go'), row=$('sc-gorow'), bar=$('sc-bar'), done=$('sc-done'), msg=$('sc-msg');
  var live=location.protocol==='http:'||location.protocol==='https:', drives=[], pick=null, timer=null, looker=null, copying=false, last='';
  function tell(t){ say.textContent=t||''; }
  function close(){ pop.hidden=true; clearInterval(looker); looker=null; try{ open.focus(); }catch(e){} }
  function draw(){
    list.textContent='';
    drives.forEach(function(d){
      var b=document.createElement('button'), i=document.createElement('i'), t=document.createElement('span'), n=document.createElement('b'), f=document.createElement('small');
      b.type='button'; b.className='two-drv'; b.dataset.i=String(d.i); i.setAttribute('aria-hidden','true');
      n.textContent=d.name; f.textContent=W.free.replace('{free}',String(d.free||'').replace(/ free$/,'')); t.appendChild(n); t.appendChild(f); b.appendChild(i); b.appendChild(t);
      var on=!!pick&&pick.i===d.i&&pick.name===d.name; b.setAttribute('aria-pressed',on?'true':'false');
      if(d.confirm){ var w=document.createElement('small'); w.className='two-ask'; w.textContent=String(d.line||''); t.appendChild(w); }
      b.addEventListener('click',function(){ if(!(pick&&pick.i===d.i&&pick.name===d.name)){ pick={i:d.i,name:d.name,asked:!!d.confirm}; fpath=[]; flist=null; loadF(); } draw(); });
      list.appendChild(b);
    });
    go.disabled=!pick||copying;
    drawF();
  }
  var fold=$('sc-fold'), fpath=[], flist=null, fnew=false;
  function el(t,c,x){ var n=document.createElement(t); if(c) n.className=c; if(x!=null) n.textContent=x; return n; }
  function drawF(){
    if(!fold) return; fold.textContent=''; fold.hidden=!pick||copying; if(!pick||copying) return;
    fold.appendChild(el('p','fq',W.fold_q.replace('{drive}',pick.name)));
    var cr=el('div','fcr'); var c0=el('button','',pick.name); c0.type='button'; c0.onclick=function(){ fpath=[]; flist=null; loadF(); drawF(); }; cr.appendChild(c0);
    fpath.forEach(function(n,i){ cr.appendChild(el('span','','\u203a')); var c=el('button','',n); c.type='button'; c.onclick=function(){ fpath=fpath.slice(0,i+1); flist=null; loadF(); drawF(); }; cr.appendChild(c); });
    fold.appendChild(cr);
    var l=el('div','flist');
    if(!flist) l.appendChild(el('p','small',W.loading));
    else { flist.folders.forEach(function(n){ var r=el('button','frow'); r.type='button'; r.appendChild(el('i')); r.appendChild(el('span','',n)); r.appendChild(el('span','ar','\u203a'));
        r.onclick=function(){ fpath=fpath.concat([n]); flist=null; loadF(); drawF(); }; l.appendChild(r); });
      if(!flist.folders.length) l.appendChild(el('p','small',W.fold_none)); if(flist.more) l.appendChild(el('p','small',W.fold_more)); }
    fold.appendChild(l);
    if(fnew){ var nf=el('div','fnew'), inp=el('input'), mk=el('button','rp-pill',W.fold_make); inp.type='text'; inp.maxLength=80; inp.placeholder=W.fold_name; inp.setAttribute('aria-label',W.fold_name); mk.type='button';
      var make=function(){ var v=(inp.value||'').trim(); if(!v) return; mk.disabled=true;
        fetch('second-folder-new',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({drive:pick.i,name:pick.name,path:fpath,'new':v})})
          .then(function(r){ return r.json(); }).then(function(j){ mk.disabled=false; if(j&&j.ok){ fpath=j.path; fnew=false; flist=null; loadF(); drawF(); } else msg.textContent=(j&&j.words)||W.sc_cant; })
          .catch(function(){ mk.disabled=false; msg.textContent=W.sc_cant; }); };
      mk.onclick=make; inp.onkeydown=function(e){ if(e.key==='Enter'){ e.preventDefault(); make(); } };
      nf.appendChild(inp); nf.appendChild(mk); fold.appendChild(nf); setTimeout(function(){ try{ inp.focus(); }catch(e){} },0); }
    else { var nb=el('button','rp-link',W.fold_new); nb.type='button'; nb.onclick=function(){ fnew=true; drawF(); }; fold.appendChild(nb); }
    fold.appendChild(el('p','fin',W.fold_in.replace('{where}',[pick.name].concat(fpath).join(' \u203a ')).replace('{main}',W.main||'')));
  }
  function loadF(){ if(!pick) return; var at=pick, p=fpath.slice();
    fetch('second-folders',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({drive:at.i,name:at.name,path:p})})
      .then(function(r){ return r.json(); }).then(function(j){ if(pick!==at||JSON.stringify(fpath)!==JSON.stringify(p)) return;
        if(j&&j.ok){ flist={folders:j.folders||[],more:!!j.more}; } else { fpath=[]; flist={folders:[],more:false}; msg.textContent=(j&&j.words)||W.sc_cant; } drawF(); })
      .catch(function(){ flist={folders:[],more:false}; drawF(); }); }
  function look(){
    fetch('second-drives',{cache:'no-store'}).then(function(r){ return r.json(); }).then(function(j){
      var now=j.drives||[], key=JSON.stringify(now); if(key===last&&list.childNodes.length===now.length) return;
      last=key; drives=now;
      if(pick&&!drives.some(function(d){ return d.i===pick.i&&d.name===pick.name; })) pick=null;
      if(!pick&&drives.length===1&&!drives[0].confirm){ pick={i:drives[0].i,name:drives[0].name}; fpath=[]; flist=null; loadF(); }
      draw();
    }).catch(function(){});
  }
  function show(st){
    clearTimeout(timer);
    if(behind){ behind.textContent=st.behind||''; behind.hidden=!st.behind; }
    copying=st.state==='copying';
    if(copying){
      open.disabled=true; tell(st.line); keep.hidden=!st.card;
      row.hidden=true; bar.hidden=false; msg.textContent=st.line||'';
      var f=st.total?Math.min(1,(st.done||0)/st.total):0; bar.firstChild.style.width=Math.round(100*f)+'%';
      timer=setTimeout(ask,1500);
    } else if(st.state==='done'){
      keep.hidden=true; open.hidden=true; if(q) q.hidden=true; tell('');
      made.hidden=false; made.textContent=st.both||st.line||made.textContent;
      bar.hidden=true; row.hidden=true; msg.textContent='';
      if(!pop.hidden){ done.hidden=false; done.textContent=st.made||st.line||''; setTimeout(close,1400); }
    } else if(st.state==='stopped'){
      if(st.lost){ made.hidden=true; open.hidden=false; if(q) q.hidden=false; }
      keep.hidden=true; open.disabled=false; tell(st.line); bar.hidden=true; row.hidden=false; msg.textContent=st.line||''; go.disabled=!pick;
    } else { keep.hidden=true; }
    if(st.behind && st.state!=='copying') timer=setTimeout(ask,6000);
  }
  function ask(){
    fetch('second-status',{cache:'no-store'}).then(function(r){ return r.json(); }).then(show)
      .catch(function(){ timer=setTimeout(ask,4000); });
  }
  open.addEventListener('click',function(){
    if(!live){ tell(W.sc_not_live); return; }
    tell(''); msg.textContent=''; done.hidden=true; pop.hidden=false; last=''; look();
    clearInterval(looker); looker=setInterval(function(){ if(!copying) look(); },3000);
    try{ pop.querySelector('.two-box').focus(); }catch(e){}
  });
  $('sc-cancel').addEventListener('click',close);
  pop.addEventListener('click',function(ev){ if(ev.target===pop) close(); });
  document.addEventListener('keydown',function(ev){ if(ev.key==='Escape'&&!pop.hidden){ ev.preventDefault(); close(); } });
  go.addEventListener('click',function(){
    if(!pick) return; var d=pick;
    go.disabled=true; msg.textContent='';
    fetch('second-copy',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(d.asked?{drive:d.i,name:d.name,path:fpath,always:false,asked:true}:{drive:d.i,name:d.name,path:fpath,always:false})})
      .then(function(r){ return r.json(); }).then(function(j){
        if(j.ok){ copying=true; row.hidden=true; bar.hidden=false; msg.textContent=j.words||''; open.disabled=true; tell(j.words); timer=setTimeout(ask,800); }
        else { msg.textContent=j.words||W.sc_cant; go.disabled=false; last=''; look(); }
      }).catch(function(){ msg.textContent=W.sc_cant; go.disabled=false; });
  });
  if(live) ask();
  if(live && location.hash==='#opt-second' && !open.hidden && !open.disabled){
    try{ history.replaceState(null,'',location.pathname+location.search); }catch(e){}
    open.click();
  }
})();
</script>"""


def path_words(place):
    if not place:
        return ""
    try:
        import backup_job
        drive, folders = backup_job.place_words(place)
        return " \u203a ".join([str(drive)] + [str(f) for f in folders])
    except Exception:
        return Path(str(place)).name or ""


def next_card_box(manifest=None, studio=None):
    e = html.escape
    words = {k: OUR_V35[k] for k in ("next_opening", "next_cant", "next_not_live")}
    step2 = ""
    try:
        import second_copy
        if manifest is not None and not second_copy.whole(manifest):
            had, st = second_now(manifest, studio)
            step2 = (f"<div class='nx2-step' id='opt-second'><span class='nx2-n'>2</span><div class='nx2-t'><b id='sc-q'>{e(V41['step2_q'])}</b>"
                     f"<span>{e(V41['step2_small'])}</span>"
                     f"<span class='ok' id='sc-made'{'' if had else ' hidden'}>{e(two_copies_words(manifest, had) if had else '')}</span>"
                     f"<span class='opt-say' id='sc-say' role='status' aria-live='polite'>{e(second_trouble(st))}</span></div>"
                     f"<button type='button' class='rp-pill' id='sc-open'{' hidden' if had else ''}>{e(V41['step2_btn'])}</button></div>")
    except Exception:
        step2 = ""
    return ("<div class='wrap'><div class='nx2' id='nx'>"
            f"<div class='nx2-step'><span class='nx2-n'>1</span><div class='nx2-t'><b>{e(V41['step1_q'])}</b>"
            f"<span>{e(V35['next_small'] if NEXT_CARD_SAME_FOLDER else OUR_V35['next_small_report'])}</span></div>"
            f"<button type='button' class='rp-pill coral' data-k='next'>{e(V41['step1_btn'])}</button></div>"
            + step2 +
            "<p class='nx-say' id='nx-say' role='status' aria-live='polite'></p></div></div>"
            "<script type='application/json' id='nx-words'>" + json.dumps(words).replace("</", "<\\/") + "</script>")


def new_shoot_line():
    e = html.escape
    return ("<section class='wrap'><div class='nx2-new'><div><b>" + e(V41["new_q"]) + "</b><span>" + e(V41["new_small"]) + "</span></div>"
            f"<button type='button' class='rp-pill' data-k='new'>{e(V41['new_btn'])}</button></div>"
            "<p class='nx-say' id='nx-say2' role='status' aria-live='polite'></p></section>")


def reader_line(row):
    return str(row.get("line") or OUR_WORDS["sc_reader"].format(drive=row.get("name") or ""))


def second_now(manifest, studio):
    import second_copy
    had = second_copy.has_second(manifest)
    try:
        st = second_copy.status(studio) or {}
    except Exception:
        st = {}
    if had and (st.get("lost") or st.get("state") == "stopped"):
        had = None
    return had, st


def settled_notes(studio):
    try:
        import settle
        return settle.settled_notes(studio)
    except (Exception, SystemExit):
        return {}


def damage_line(studio):
    return str(settled_notes(studio).get("keep") or "")


def changed_notes(studio):
    notes = settled_notes(studio)
    words = [str(w).strip() for w in notes.get("words") or []]
    if notes.get("keep"):
        words = words[:-1]
    out = []
    for w in words:
        w = w[1:-1] if w.startswith("(") and w.endswith(")") else w
        out.append(w[:1].upper() + w[1:])
    return out


def second_trouble(st):
    return str(st.get("line") or "") if st.get("lost") else ""


def two_copies_words(manifest, second):
    import second_copy
    return V35["two_both"].format(main=second_copy.drive_name(manifest.get("dest") or ""), second=second_copy.drive_name(second))


def second_line(manifest, studio, in_steps=False):
    import second_copy
    if second_copy.whole(manifest):
        return "", ""
    e = html.escape
    W = OUR_WORDS
    had, st = second_now(manifest, studio)
    behind = str(st.get("behind") or "")
    old = second_copy.OUR_WORDS["card_layout"] if had and manifest.get("second_layout") != second_copy.LAYOUT_MAIN else ""
    a_folder = manifest.get("source_kind") == "folder"
    words = dict({k: W[k] for k in ("sc_cant", "sc_not_live")}, free=V35["free"],
                 **{k: V41[k] for k in ("fold_q", "fold_in", "fold_new", "fold_make", "fold_name", "fold_none", "fold_more", "loading")},
                 main=second_copy.drive_name(manifest.get("dest") or ""))
    h1, h2 = V35["two_h"]
    line = [] if in_steps else [
           "<div class='two' id='opt-second'>",
           f"<span id='sc-q'{' hidden' if had else ''}>{e(V35['two_q'])}</span>",
           f"<button type='button' class='rp-pill' id='sc-open'{' hidden' if had else ''}>{e(V35['two_btn'])}</button>",
           f"<span class='ok' id='sc-made'{'' if had else ' hidden'}>{e(two_copies_words(manifest, had) if had else '')}</span>",
           f"<span class='opt-say' id='sc-say' role='status' aria-live='polite'>{e(second_trouble(st))}</span></div>"]
    out = ["<section class='wrap' id='opts'>", *line,
           "<div class='two-notes'>",
           f"<p id='sc-keep' hidden>{e(second_copy.OUR_WORDS['keep_card'])}</p>",
           f"<p id='sc-behind' role='status'{'' if behind else ' hidden'}>{e(behind)}</p>",
           *([f"<p id='sc-old'>{e(old)}</p>"] if old else []),
           "</div>",
           "<div class='two-pop' id='sc-panel' hidden><div class='two-box' role='dialog' aria-modal='true' aria-labelledby='sc-h' tabindex='-1'>",
           f"<h3 id='sc-h'>{e(h1)}<em>{e(h2)}</em></h3>",
           f"<p>{e(OUR_V35['two_p_folder'] if a_folder else V35['two_p'])}</p>",
           "<div class='two-drives' id='sc-drives'></div>",
           "<div class='two-fold' id='sc-fold' hidden></div>",
           f"<p class='small' id='sc-none'>{e(V35['two_plug'])}</p>",
           f"<div class='two-go' id='sc-gorow'><button type='button' class='rp-pill coral' id='sc-go' disabled>{e(V35['two_go'])}</button>"
           f"<button type='button' class='rp-link' id='sc-cancel'>{e(V35['two_cancel'])}</button></div>",
           "<div class='two-bar' id='sc-bar' hidden><i></i></div>",
           "<p class='small' id='sc-msg' role='status' aria-live='polite'></p>",
           "<p class='ok' id='sc-done' hidden></p>",
           "</div></div></section>",
           "<script type='application/json' id='sc-words'>" + json.dumps(words).replace("</", "<\\/") + "</script>"]
    return "\n".join(out), TWO_SCRIPT


OPTIONS_SCRIPT = r"""<script>
(function(){
  var data=document.getElementById('opt-words'); if(!data) return;
  var W=JSON.parse(data.textContent);
  function $(id){ return document.getElementById(id); }
  var live=location.protocol==='http:'||location.protocol==='https:';
  function get(route){ return fetch(route,{cache:'no-store'}).then(function(r){ return r.json(); }); }
  function post(route,body){
    return fetch(route,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})
      .then(function(r){ return r.json(); });
  }
  function rows(list,name,items,go,nowWords){
    list.textContent='';
    items.forEach(function(d){
      var l=document.createElement('label'), i=document.createElement('input'), t=document.createElement('span');
      i.type='radio'; i.name=name; i.value=String(d.i); t.textContent=d.text;
      if(d.now){ var n=document.createElement('span'); n.className='opt-now'; n.textContent=' ('+nowWords+')'; t.appendChild(n); i.checked=true; }
      else if(items.length===1) i.checked=true;
      i.addEventListener('change',function(){ go.disabled=picked(list)<0; });
      l.appendChild(i); l.appendChild(t); list.appendChild(l);
    });
    go.disabled=picked(list)<0;
  }
  function picked(list){ var r=list.querySelector('input:checked'); return r?parseInt(r.value,10):-1; }
  function panel(open,pan,say,load){
    open.addEventListener('click',function(){
      if(!live){ say.textContent=W.sc_not_live; return; }
      pan.hidden=!pan.hidden; if(!pan.hidden){ say.textContent=''; load(); }
    });
  }

  (function(){
    var open=$('oc-open'); if(!open) return;
    var say=$('oc-say'), pan=$('oc-panel'), list=$('oc-list'), none=$('oc-none'), q=$('oc-q'), go=$('oc-go'), quiet=$('oc-quiet'), found=[];
    function load(){
      say.textContent=W.opt_looking; go.disabled=true;
      get('other-backups').then(function(j){
        found=j.backups||[]; say.textContent='';
        rows(list,'oc-backup',found.map(function(b){ return {i:b.i,text:[b.name,b.day,b.count].filter(Boolean).join(' · ')}; }),go);
        var any=found.length>0; none.hidden=any; q.hidden=!any; go.hidden=!any; quiet.hidden=!any;
      }).catch(function(){ say.textContent=W.opt_cant; });
    }
    panel(open,pan,say,load);
    go.addEventListener('click',function(){
      var i=picked(list), b=found.filter(function(x){ return x.i===i; })[0]; if(!b) return;
      go.disabled=true; say.textContent=W.opt_looking;
      post('link-card',{backup:b.i,name:b.name}).then(function(j){
        say.textContent=j.words||W.opt_cant;
        if(j.ok){ pan.hidden=true; open.disabled=true;
          setTimeout(function(){ var t=window; try{ if(window.top&&window.top!==window&&window.top.location.host===location.host) t=window.top; }catch(e){}
            if(t!==window) t.location.reload(); else location.href='report.html'; },1600); }
        else { go.disabled=false; if(j.again) load(); }
      }).catch(function(){ say.textContent=W.opt_cant; go.disabled=false; });
    });
  })();

  (function(){
    var open=$('nm-open'); if(!open) return;
    var say=$('nm-say'), pan=$('nm-panel'), list=$('nm-list'), tick=$('nm-apply'), tickRow=$('nm-apply-row'), go=$('nm-go'), timer=null;
    function status(j){
      if(j&&j.line){ say.textContent=j.line; }
      clearTimeout(timer);
      if(j&&j.busy){ open.disabled=true; timer=setTimeout(watch,1500); } else { open.disabled=false; }
    }
    function watch(){ get('naming').then(status).catch(function(){ timer=setTimeout(watch,4000); }); }
    function load(){
      say.textContent=W.opt_looking; go.disabled=true;
      get('naming').then(function(j){
        say.textContent='';
        rows(list,'nm-way',(j.ways||[]).map(function(w){ return {i:w.n,text:w.example,now:w.n===j.current}; }),go,W.nm_now);
        tickRow.hidden=!(j.shoots>0); tick.checked=j.shoots>0;
      }).catch(function(){ say.textContent=W.opt_cant; });
    }
    panel(open,pan,say,load);
    go.addEventListener('click',function(){
      var n=picked(list); if(n<0) return;
      go.disabled=true;
      post('naming',{offered:n,apply:!tickRow.hidden&&!!tick.checked}).then(function(j){
        say.textContent=j.words||W.nm_cant;
        if(j.ok){ pan.hidden=true; if(j.busy){ open.disabled=true; timer=setTimeout(watch,1200); } }
        else go.disabled=false;
      }).catch(function(){ say.textContent=W.nm_cant; go.disabled=false; });
    });
    if(live) get('naming').then(function(j){ if(j&&(j.line||j.busy)) status(j); }).catch(function(){});
  })();

  (function(){
    var open=$('nd-open'); if(!open) return;
    var say=$('nd-say'), pan=$('nd-panel'), list=$('nd-list'), go=$('nd-go'), found=[];
    function load(){
      say.textContent=W.opt_looking; go.disabled=true;
      get('next-drives').then(function(j){
        found=j.drives||[]; say.textContent='';
        rows(list,'nd-drive',found.map(function(d){ return {i:d.i,text:d.name+(d.free?', '+d.free:''),now:d.now}; }),go,W.nd_now);
      }).catch(function(){ say.textContent=W.opt_cant; });
    }
    panel(open,pan,say,load);
    go.addEventListener('click',function(){
      var i=picked(list), d=found.filter(function(x){ return x.i===i; })[0]; if(!d) return;
      go.disabled=true;
      post('next-drive',{drive:d.i,name:d.name}).then(function(j){
        say.textContent=j.words||W.opt_cant;
        if(j.ok) pan.hidden=true; else { go.disabled=false; if(j.again) load(); }
      }).catch(function(){ say.textContent=W.opt_cant; go.disabled=false; });
    });
  })();
})();
</script>"""


def more_options(W):
    e = html.escape
    copy_row = first_look.copy_row
    return [
        "<div class='opt' id='opt-card'><div class='opt-row'>"
        f"<button type='button' class='opt-btn' id='oc-open'>{e(W['oc_button'])}</button>"
        "<span class='opt-say' id='oc-say' role='status' aria-live='polite'></span></div>"
        "<div class='opt-panel' id='oc-panel' hidden>"
        f"<p class='opt-q' id='oc-q'>{e(W['oc_which'])}</p>"
        "<div class='opt-drives' id='oc-list'></div>"
        f"<p class='opt-note' id='oc-none' hidden>{e(W['oc_none'])}</p>"
        f"<button type='button' class='opt-go' id='oc-go' disabled>{e(W['oc_go'])}</button>"
        f"<p class='opt-note' id='oc-quiet'>{e(W['oc_quiet'])}</p>"
        "</div></div>",
        "<div class='opt' id='opt-naming'><div class='opt-row'>"
        f"<button type='button' class='opt-btn' id='nm-open'>{e(W['nm_button'])}</button>"
        "<span class='opt-say' id='nm-say' role='status' aria-live='polite'></span></div>"
        "<div class='opt-panel' id='nm-panel' hidden>"
        f"<p class='opt-q'>{e(W['nm_q'])}</p>"
        "<div class='opt-drives' id='nm-list'></div>"
        f"<label class='opt-tick' id='nm-apply-row'><input type='checkbox' id='nm-apply' checked><span>{e(W['nm_apply'])}</span></label>"
        f"<button type='button' class='opt-go' id='nm-go' disabled>{e(W['nm_save'])}</button>"
        f"<div class='opt-own'><p class='opt-note'>{e(W['nm_own'])}</p>{copy_row(W['nm_own_line'], W)}</div>"
        "</div></div>",
        "<div class='opt' id='opt-drive'><div class='opt-row'>"
        f"<button type='button' class='opt-btn' id='nd-open'>{e(W['nd_button'])}</button>"
        "<span class='opt-say' id='nd-say' role='status' aria-live='polite'></span></div>"
        "<div class='opt-panel' id='nd-panel' hidden>"
        f"<p class='opt-q'>{e(W['nd_q'])}</p>"
        "<div class='opt-drives' id='nd-list'></div>"
        f"<button type='button' class='opt-go' id='nd-go' disabled>{e(W['nd_save'])}</button>"
        "</div></div>",
    ]


JOIN_OPTION_SCRIPT = r"""<script>
(function(){
  var open=document.getElementById('ns-open'); if(!open) return;
  var say=document.getElementById('ns-say'), W=JSON.parse(document.getElementById('ns-words').textContent);
  var live=location.protocol==='http:'||location.protocol==='https:';
  open.addEventListener('click',function(){
    if(!live){ say.textContent=W.sc_not_live; return; }
    say.textContent=W.ns_opening;
    fetch('name-shoots-url',{cache:'no-store'}).then(function(r){ return r.json(); }).then(function(j){
      if(j&&j.url&&/^http:\/\/(127\.0\.0\.1|localhost):\d+\//.test(j.url)){ (window.top||window).location.href=j.url; }
      else say.textContent=W.opt_cant;
    }).catch(function(){ say.textContent=W.opt_cant; });
  });
})();
</script>"""


def join_option(studio):
    try:
        sh = json.loads((Path(studio) / "shoots.json").read_text(encoding="utf-8")).get("shoots") or []
    except (OSError, ValueError, AttributeError):
        sh = []
    if len([s for s in sh if isinstance(s, dict) and s.get("folder")]) < 2:
        return [], ""
    e = html.escape
    W = OUR_WORDS
    words = {k: W[k] for k in ("ns_opening", "opt_cant", "sc_not_live")}
    return ["<div class='opt' id='opt-join'><div class='opt-row ns'>"
            f"<button type='button' class='opt-btn' id='ns-open'>{e(W['ns_button'])}</button>"
            "<span class='opt-say' id='ns-say' role='status' aria-live='polite'></span></div>"
            f"<p class='opt-note' id='ns-note'>{e(W['ns_note'])}</p></div>",
            "<script type='application/json' id='ns-words'>" + json.dumps(words).replace("</", "<\\/") + "</script>"], JOIN_OPTION_SCRIPT


def options_section(manifest, studio):
    import second_copy
    if second_copy.whole(manifest):
        return "", ""
    e = html.escape
    W = OUR_WORDS
    had, st = second_now(manifest, studio)
    made = W["sc_made"].format(drive=second_copy.drive_name(had)) if had else ""
    behind = str(st.get("behind") or "")
    old = second_copy.OUR_WORDS["card_layout"] if had and manifest.get("second_layout") != second_copy.LAYOUT_MAIN else ""
    tick = (f"<label class='opt-tick'><input type='checkbox' id='sc-always'><span>{e(W['sc_always'])}</span></label>"
            if second_copy.REMEMBER_SECOND else "")
    words = {k: W[k] for k in ("sc_cant", "sc_not_live", "sc_looking")}
    more = {k: W[k] for k in ("sc_not_live", "opt_cant", "opt_looking", "nm_now", "nm_cant", "nd_now")}
    out = ["<section class='wrap opts' id='opts'>",
           f"<h2 class='h2'>{e(W['opts_h'])}</h2>",
           f"<p class='lede'>{e(W['opts_lede'])}</p>",
           "<div class='opt' id='opt-second'>",
           "<div class='opt-row'>"
           f"<button type='button' class='opt-btn' id='sc-open'{' hidden' if had else ''}>{e(W['sc_button'])}</button>"
           f"<span class='opt-made' id='sc-made'{'' if had else ' hidden'}>{e(made)}</span>"
           "<span class='opt-say' id='sc-say' role='status' aria-live='polite'></span></div>",
           f"<p class='opt-note' id='sc-keep' hidden>{e(second_copy.OUR_WORDS['keep_card'])}</p>",
           f"<p class='opt-note' id='sc-behind' role='status'{'' if behind else ' hidden'}>{e(behind)}</p>",
           *([f"<p class='opt-note' id='sc-old'>{e(old)}</p>"] if old else []),
           "<div class='opt-panel' id='sc-panel' hidden>",
           f"<p class='opt-q'>{e(W['sc_which'])}</p>",
           "<div class='opt-drives' id='sc-drives'></div>",
           f"<p class='opt-note' id='sc-none' hidden>{e(W['sc_none'])}</p>",
           f"<button type='button' class='opt-link' id='sc-look'>{e(W['sc_look'])}</button>",
           *([tick] if tick else []),
           f"<button type='button' class='opt-go' id='sc-go' disabled>{e(W['sc_go'])}</button>",
           "</div></div>"]
    out += more_options(W)
    join_html, join_script = join_option(studio)
    out += join_html
    out += ["</section>",
            "<script type='application/json' id='sc-words'>" + json.dumps(words).replace("</", "<\\/") + "</script>",
            "<script type='application/json' id='opt-words'>" + json.dumps(more).replace("</", "<\\/") + "</script>"]
    return "\n".join(out), OPTIONS_SCRIPT + MORE_OPTIONS_SCRIPT + join_script + first_look.COPY_SCRIPT


def human(n):
    for unit in ("bytes", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:.0f} {unit}" if unit == "bytes" else f"{n:.1f} {unit}"
        n /= 1024


def nice_time(iso):
    try:
        d = datetime.fromisoformat(iso)
        return this_computer.strftime(d, "%A, %B %-d · %-I:%M %p").replace("AM", "am").replace("PM", "pm")
    except (TypeError, ValueError):
        return ""


def seconds_text(s):
    if s < 90:
        return f"{s:.0f} sec"
    if s < 5400:
        return f"{s / 60:.0f} min"
    return f"{s / 3600:.1f} hrs"


def duration(start, end):
    try:
        return seconds_text((datetime.fromisoformat(end) - datetime.fromisoformat(start)).total_seconds())
    except (TypeError, ValueError):
        return ""


def sort_aside(studio):
    p = studio / "sort-log.json"
    if not p.exists():
        return []
    try:
        return [a["from"] for a in json.loads(p.read_text(encoding="utf-8")).get("set_aside", [])]
    except (ValueError, OSError):
        return []


def sort_undated(studio):
    try:
        return set(json.loads((studio / "sort-log.json").read_text(encoding="utf-8")).get("set_aside_undated") or [])
    except (ValueError, OSError, AttributeError):
        return set()


def index_facts(studio):
    p = studio / "index.json"
    if not p.exists():
        return None
    try:
        ix = json.loads(p.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return None
    if not ix.get("first"):
        return None

    def day(iso):
        return this_computer.strftime(datetime.fromisoformat(iso), "%b %-d, %Y")

    def clock(iso):
        return this_computer.strftime(datetime.fromisoformat(iso), "%-I:%M %p").replace("AM", "am").replace("PM", "pm")

    first, last = ix["first"], ix["last"]
    if first[:10] == last[:10]:
        span = f"{day(first)}, {clock(first)} to {clock(last)}"
    else:
        span = f"{day(first)} to {day(last)}"
    ndays = len(ix.get("days", {}))
    days = f" · {ndays} days of shooting" if ndays > 1 else ""
    cams = ix.get("cameras", {})
    bodies = ix.get("bodies", 0)
    cam_text = ", ".join(f"{c} ({n:,})" for c, n in cams.items()) if len(cams) > 1 else next(iter(cams), "")
    if bodies > 1:
        cam_text += f" · {bodies} camera bodies"
    return {"span": span, "days": days, "cameras": cam_text}


def teasers(studio):
    folder = studio / "previews"
    if not folder.is_dir():
        return [], ""
    picks, note = [], ""
    tj = studio / "teasers.json"
    if tj.exists():
        try:
            d = json.loads(tj.read_text(encoding="utf-8"))
            picks = [folder / f for f in d.get("files", []) if (folder / f).exists()]
            note = d.get("picked_by", "")
        except (ValueError, OSError):
            picks = []
    if not picks:
        allp = sorted(p for p in folder.glob("*.jpg"))
        if len(allp) > 6:
            step = (len(allp) - 1) / 5
            allp = [allp[round(i * step)] for i in range(6)]
        picks, note = allp, "evenly across the shoot; the good ones get chosen later"
    return picks[:6], note


def sneak_peeks(studio):
    folder = studio / "sneak-peeks"
    pj = studio / "sneak-peeks.json"
    if not pj.exists() and (studio / "picks.json").exists():
        pj = studio / "picks.json"
    if not pj.exists() or not folder.is_dir():
        return [], ""
    try:
        d = json.loads(pj.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return [], ""
    names = {}
    try:
        if (studio / "shoots.json").exists():
            given = json.loads((studio / "names.json").read_text(encoding="utf-8")) if (studio / "names.json").exists() else {}
            for sh in json.loads((studio / "shoots.json").read_text(encoding="utf-8"))["shoots"]:
                names[sh["id"]] = given.get(sh["id"]) or sh.get("name") or sh.get("suggested", "")
    except (ValueError, OSError, KeyError):
        pass
    out = []
    for pk in d.get("picks", []):
        pv = first_look.peek_picture(studio, pk.get("shoot"), pk["file"])
        if pv.exists():
            out.append((pv, names.get(pk.get("shoot", ""), "")))
    return out, d.get("picked_by", "")


def client_notes(studio):
    try:
        from client_note import all_notes, shoot_names
    except ImportError:
        return []
    names = shoot_names(studio)
    notes = all_notes(studio)
    order = list(names) + [k for k in notes if k not in names]
    return [(names.get(k, k), notes[k]) for k in order if k in notes]


PEEK_SCRIPT = """<div class='big' id='big'><div class='card'><button class='x' aria-label='Close'>&#215;</button><button class='nav prev' aria-label='Previous'>&#8249;</button><img alt=''><button class='nav next' aria-label='Next'>&#8250;</button><small></small></div></div>
<script>(()=>{const all=[...document.querySelectorAll('.ph[data-g] img')],big=document.getElementById('big'),img=big.querySelector('img'),cap=big.querySelector('small');let pics=[],at=0;
const show=i=>{at=(i+pics.length)%pics.length;img.src=pics[at].dataset.big||pics[at].src;cap.textContent=(at+1)+' of '+pics.length;big.classList.add('on')};
all.forEach(p=>p.parentElement.addEventListener('click',()=>{pics=all.filter(q=>q.parentElement.dataset.g===p.parentElement.dataset.g);show(pics.indexOf(p))}));
big.querySelector('.x').onclick=()=>big.classList.remove('on');
big.querySelector('.prev').onclick=ev=>{ev.stopPropagation();show(at-1)};big.querySelector('.next').onclick=ev=>{ev.stopPropagation();show(at+1)};
big.addEventListener('click',ev=>{if(ev.target===big)big.classList.remove('on')});
document.addEventListener('keydown',ev=>{if(!big.classList.contains('on'))return;if(ev.key==='Escape')big.classList.remove('on');if(ev.key==='ArrowLeft')show(at-1);if(ev.key==='ArrowRight')show(at+1)});
const q=new URLSearchParams(location.search).get('show');
if(q==='big'&&pics.length){pics=all.filter(x=>x.parentElement.dataset.g===all[0].parentElement.dataset.g);show(0)}
if(q==='calendar'){const a=document.querySelector('.queue .add');if(a){a.click();}}
})();</script>"""

NOTES_SCRIPT = """
<script>
(function(){
  function copyText(t){
    if(navigator.clipboard && navigator.clipboard.writeText){ return navigator.clipboard.writeText(t); }
    return new Promise(function(ok, bad){
      var ta=document.createElement('textarea'); ta.value=t; ta.style.position='fixed'; ta.style.opacity='0';
      document.body.appendChild(ta); ta.focus(); ta.select();
      try{ document.execCommand('copy') ? ok() : bad(); } catch(e){ bad(e); } document.body.removeChild(ta);
    });
  }
  document.querySelectorAll('.note').forEach(function(card){
    var body=card.querySelector('.body'), subj=card.querySelector('.subj'), did=card.querySelector('.did');
    function flash(msg){ did.textContent=msg; did.classList.add('on'); setTimeout(function(){did.classList.remove('on')}, 2200); }
    card.querySelectorAll('.copy').forEach(function(b){
      b.onclick=function(){
        var t = b.dataset.what==='subject' ? subj.textContent : body.textContent;
        copyText(t).then(function(){ flash(b.dataset.what==='subject' ? 'Subject copied.' : 'Copied. Paste it into your email.'); },
                         function(){ flash('Select the text and copy it.'); });
      };
    });
  });
})();
</script>
"""


REFRESH_SCRIPT = """
<script>
(function(){
  if(location.protocol!=='http:' && location.protocol!=='https:') return;
  var seen=null;
  var OPEN='__OPEN__';
  function inUse(){ return document.activeElement.matches('input,textarea') || !!document.querySelector(OPEN); }
  function check(){
    fetch(location.href,{method:'HEAD',cache:'no-store'}).then(function(r){
      var m=r.headers.get('Last-Modified'); if(!m) return;
      if(seen===null){ seen=m; return; }
      if(m!==seen && !inUse()){ location.reload(); }
    }).catch(function(){});
  }
  check();
  setInterval(check, 4000);
})();
</script>
"""


RELOAD_WAITS_FOR = "#sc-panel:not([hidden]),.tg-ask:not([hidden]),.fl-ed:not([hidden]),.queue .pick:not([hidden])"
REFRESH_SCRIPT = REFRESH_SCRIPT.replace("__OPEN__", RELOAD_WAITS_FOR)


def home_link():
    try:
        f = Path(os.environ.get("STUDIO_HOME", Path.home() / ".studio")) / "posting-url.txt"
        if f.exists():
            base = f.read_text(encoding='utf-8').strip().rsplit('/', 1)[0]
            if not base.startswith(("http://127.0.0.1:", "http://localhost:")) or any(c in base for c in "'\"<> "):
                return ""
            return (f"<a class='homelink' href='{base}/home'><span aria-hidden='true'>&larr;</span><span class='long'>Back to home</span><span class='short'>Home</span></a>"
                    f"<a class='homelink plain' id='to-backups' href='{base}/backups'>{html.escape(V35['backups'])}</a>")
    except OSError:
        pass
    return ""


CARD_SCRIPT = """
<script>
(function(){
  if(window===window.parent||!window.frameElement) return;
  var sel='.big,.pkbig,.open-toast,.two-pop';
  function place(){
    var r=window.frameElement.getBoundingClientRect(), top=Math.max(0,-r.top), h=parent.innerHeight;
    document.querySelectorAll(sel).forEach(function(el){
      var on=el.classList.contains('open-toast')?el.classList.contains('on'):getComputedStyle(el).display!=='none';
      if(!on){ el.style.top=''; el.style.height=''; el.style.bottom=''; return; }
      if(el.classList.contains('open-toast')){ el.style.top=(top+h-70)+'px'; el.style.bottom='auto'; }
      else { el.style.top=top+'px'; el.style.height=h+'px'; el.style.bottom='auto'; }
    });
  }
  new MutationObserver(place).observe(document.documentElement,{attributes:true,subtree:true,attributeFilter:['style','class','hidden']});
  parent.addEventListener('scroll',place,{passive:true}); parent.addEventListener('resize',place);
})();
</script>
"""

CARD_CSS = ".card-hero{padding-top:1.2rem;padding-bottom:1rem}.card-hero .h1{font-size:clamp(26px,3.6vw,40px)}"


def build(manifest, studio, card=None):
    files = manifest.get("files", {})
    total = len(files)
    total_bytes = sum(e.get("size", 0) for e in files.values() if e.get("size", 0) > 0)
    ok_dest = sum(1 for e in files.values() if e.get("dest", {}).get("ok"))
    second = manifest.get("second")
    ok_second = sum(1 for e in files.values() if e.get("second", {}).get("ok")) if second else None
    problems = manifest.get("problems") or []
    kinds = Counter(Path(k).suffix.lower().lstrip(".") or "other" for k in files)
    media = sum(n for k, n in kinds.items() if f".{k}" in MEDIA)
    n_clips = sum(n for k, n in kinds.items() if f".{k}" in clips.VIDEO)
    media_words = clips.words(media - n_clips, n_clips)
    skipped = manifest.get("skipped_system_files", 0)
    session = manifest.get("session", "Session")
    name = session.split(" ", 1)[1] if session[:10].count("-") == 2 and " " in session else session
    finished = manifest.get("finished")
    work = manifest.get("work_seconds")
    took = seconds_text(work) if work else duration(manifest.get("started"), finished)
    all_good = bool(finished) and total > 0 and not problems and ok_dest == total and (ok_second == total if second else True)
    unlisted, not_here = as_list(manifest.get("unlisted")), as_list(manifest.get("not_here"))
    short = bool(unlisted or not_here)
    hurt = damage_line(studio)
    safe = all_good and not short and not hurt
    left_out = as_list(manifest.get("left_out"))
    a_folder = manifest.get("source_kind") == "folder"
    pics, pick_note = teasers(studio)
    peeks, _ = sneak_peeks(studio)
    notes = client_notes(studio)
    e = html.escape

    out = [f"<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>",
           f"<title>{e(brand.title(name))}</title><style>{look.head_css()}{CSS}{SHOOTS_CSS}{CARD_CSS if card else FALL_CSS}{OPTIONS_CSS}{V35_CSS}</style></head><body>"]
    if not card:
        out.append(f"<div class='wrap'><div class='bar'>{home_link()}{brand.bar()}"
                   f"<span class='when'>{e(nice_time(finished)) if finished else 'Still running'}</span>"
                   + "</div></div>")

    out.append("<section class='wrap hero card-hero'>" if card else "<section class='wrap hero'>")
    if card:
        out.append(f"<span class='eyebrow'>Card {int(card['n'])} of {int(card['of'])} · {e(name)}"
                   + (f" · {e(nice_time(finished))}" if finished else "") + "</span>")
    else:
        out.append(f"<span class='eyebrow'>Backup report · {e(name)}</span>")
    if problems:
        out.append(f"<h1 class='h1 bad'>Something needs you before this is <span class='swap'>safe.</span></h1>")
        out.append(f"<p class='lede'>{ok_dest:,} of {total:,} files are copied and checked. {e(OUR_WORDS['f_unchanged_now']) if a_folder else 'Nothing on the memory card has been changed'}; "
                   "fix what's below, run it again, and it picks up where it left off.</p>")
        out.append("<span class='pill bad'><span class='dot'>!</span>Not finished</span>")
        out.append("<div class='problems'><span class='eyebrow'>Needs you first</span><h2>What stopped it</h2><ul>"
                   + "".join(f"<li>{e(p)}</li>" for p in problems) + "</ul></div>")
    elif hurt:
        O = OUR_V35
        out.append(f"<h1 class='h1 bad'>{e(O['hurt_h'])}<span class='swap'>{e(O['hurt_v'])}</span></h1>")
        out.append(f"<p class='lede'>{e(O['hurt_p_folder'] if a_folder else O['hurt_p'])}</p>")
        out.append(f"<span class='pill bad'><span class='dot'>!</span>{e(OUR_WORDS['f_pill_wait']) if a_folder else 'Keep the card for now'}</span>")
        out.append(f"<div class='problems'><span class='eyebrow'>Needs you first</span><h2>{e(O['hurt_box'])}</h2><ul><li>{e(hurt)}</li></ul></div>")
    elif all_good and manifest.get("sample"):
        smp = manifest["sample"]
        out.append(f"<h1 class='h1'>A sample: {total:,} of the {smp.get('of', 0):,} files on the card, copied and <span class='swap'>verified.</span></h1>")
        out.append(f"<p class='lede'>This was a test run on part of the card. The other {max(0, smp.get('of', 0) - total):,} files were not copied, "
                   "so the card is not backed up and is not safe to format. Nothing on the memory card has been changed.</p>")
        out.append("<span class='pill wait'><span class='dot'>…</span>Keep the card: this was a sample</span>")
    elif all_good and short:
        O = OUR_V35
        head = O["short_card_h"] if not a_folder else O["short_folder_h"] if unlisted else O["short_away_h"]
        out.append(f"<h1 class='h1 bad'>{e(head)}</h1>")
        out.append("<p class='lede'>" + e(O["short_p"].format(ok=f"{total:,}", s="" if total == 1 else "s", is_="is" if total == 1 else "are",
                   checked=OUR_WORDS["f_checked"] if a_folder else O["short_checked_card"])) + "</p>")
        out.append(f"<span class='pill wait'><span class='dot'>…</span>{e(O['short_pill_folder'] if a_folder else O['short_pill_card'])}</span>")
    elif all_good:
        where = "your drive and your second copy" if second else "your drive"
        try:
            if second and second_trouble(second_now(manifest, studio)[1]):
                where = "your drive"
        except Exception:
            pass
        if left_out and a_folder:
            h, v = OUR_V35["left_out_h"], OUR_V35["left_out_v"]
            out.append(f"<h1 class='h1'>{e(h.format(n=f'{total:,}', s='' if total == 1 else 's'))}<span class='swap'>{e(v)}</span></h1>")
        else:
            out.append(f"<h1 class='h1'>All {total:,} files, safely backed up and <span class='swap'>verified.</span></h1>")
        out.append(f"<p class='lede'>Every {'video clip' if n_clips and media == n_clips else 'photo and video clip' if n_clips else 'photo'} was copied to {where} and {e(OUR_WORDS['f_checked']) if a_folder else 'checked against the card, byte for byte'}.<br>"
                   + (e(OUR_WORDS["f_as_it_was"]) if a_folder else "Your memory card is exactly as it was: nothing on it was changed, renamed or deleted.") + "</p>")
        out.append("<span class='pill'><span class='dot'>&#10003;</span>"
                   + (e(OUR_WORDS["f_pill"]) if a_folder else "The card is safe to format when you're ready") + "</span>")
        try:
            import second_copy
            missed = second_copy.missed(studio)
        except Exception:
            missed = None
        if missed:
            out.append(f"<p class='lede' id='second-missed'>{e(missed)}</p>")
    else:
        out.append(f"<h1 class='h1'>Not finished <span class='swap'>yet.</span></h1>")
        out.append(f"<p class='lede'>{ok_dest:,} of {total:,} files are copied and checked so far. Run it again to continue.</p>")
        out.append(f"<span class='pill wait'><span class='dot'>…</span>{e(OUR_WORDS['f_pill_wait']) if a_folder else 'Keep the card for now'}</span>")
    for line in untold(manifest):
        out.append(f"<p class='lede untold'>{e(line)}</p>")
    out.append("</section>")

    out.append("<div class='wrap'><div class='stats'>"
               f"<div class='stat'><b>{total:,}</b><span class='eyebrow'>files</span></div>"
               f"<div class='stat'><b>{e(human(total_bytes))}</b><span class='eyebrow'>copied</span></div>"
               f"<div class='stat'><b>{ok_dest:,}</b><span class='eyebrow'>checked byte for byte</span></div>"
               f"<div class='stat'><b>{e(took) or '—'}</b><span class='eyebrow'>to finish</span></div>"
               "</div></div>")
    fall = fall_script(manifest, studio, safe, card)
    if fall:
        out.append(fall)
    next_box = NEXT_CARD_BOX and safe and not manifest.get("sample") and not card and not a_folder and bool(files)
    if next_box:
        out.append(next_card_box(manifest, studio))

    shoots_html, shoots_script = (shoots_section(studio, closing=not card) or (None, ""))
    if shoots_html:
        out.append(shoots_html)
    elif pics and not peeks:
        out.append("<div class='wrap'><div class='teasers'>")
        for i, p in enumerate(pics):
            out.append(f"<div class='ph' style='--rot:{ROTS[i % len(ROTS)]}deg'><img src='previews/{e(p.name)}' alt=''></div>")
        chips = [("f-sun", "-6deg", "top:1.2rem;left:-.4rem", media_words),
                 ("f-ocean", "5deg", "top:.6rem;right:-.2rem", "a few from the shoot"),
                 ("f-lime", "-4deg", "bottom:.8rem;right:12%", (OUR_WORDS["f_chip"] if safe else OUR_WORDS["f_chip_wait"]) if a_folder
                  else "safe to format" if safe and not manifest.get("sample") else "keep the card")]
        for cls, rot, pos, text in chips:
            out.append(f"<span class='chip {cls}' style='--rot:{rot};{pos}'>{e(text)}</span>")
        out.append("</div>")
        if pick_note:
            out.append(f"<p class='teaser-note'>Teasers picked {e(pick_note)}.</p>")
        out.append("</div>")


    try:
        options_html, options_script = options_section(manifest, studio) if OLD_OPTIONS else second_line(manifest, studio, in_steps=next_box)
    except Exception:
        options_html, options_script = "", ""
    if options_html:
        out.append(options_html)
    if next_box:
        out.append(new_shoot_line())

    out.append("<div class='wrap'><div class='cards'>")
    out.append("<div class='card'><span class='eyebrow'>What's on it</span>"
               f"<h3>{media_words}</h3>")
    if total:
        parts = kinds.most_common()
        out.append("<div class='bar-k'>" + "".join(
            f"<span style='width:{100 * n / total:.2f}%;background:{PALETTE[i % len(PALETTE)]}' title='{e(k)}: {n:,}'></span>"
            for i, (k, n) in enumerate(parts)) + "</div>")
        out.append("<div class='legend'>" + "".join(
            f"<span><i style='background:{PALETTE[i % len(PALETTE)]}'></i>{n:,} .{e(k)}</span>" for i, (k, n) in enumerate(parts)) + "</div>")
    ix = index_facts(studio)
    if ix:
        out.append(f"<p>Taken: <b>{e(ix['span'])}</b>{e(ix['days'])}</p>")
        out.append(f"<p>{e(ix['cameras'])}</p>")
    else:
        out.append("<p>Taken: dates will show here once the index is built.</p>")
    if skipped:
        mac = "Mac " if this_computer.MAC else ""
        out.append(f"<p>{skipped} hidden {mac}system file{'s' if skipped != 1 else ''} left behind, as they should be.</p>")
    aside = sort_aside(studio)
    undated = sort_undated(studio)
    aside = [a for a in aside if a not in undated and not this_computer.housekeeping_file(Path(a).name)]
    if undated:
        n = len(undated)
        out.append("<p>" + e(OUR_WORDS["aside_undated"].format(n=f"{n:,} photo{'s' if n != 1 else ''} or video clip{'s' if n != 1 else ''}")) + "</p>")
    if aside:
        kinds = sorted({Path(a).suffix.lower().lstrip('.') for a in aside})
        cam = [a for a in aside if Path(a).suffix.lower().lstrip('.') in CAMERA_FILES] if manifest.get("source_kind") != "folder" else []
        try:
            import sort
            unshown = [a for a in sort.unknown_kinds(aside) if a not in cam]
        except (Exception, SystemExit):
            unshown = []
        rest = [a for a in aside if a not in cam and a not in unshown]
        if unshown:
            n, ks = len(unshown), sorted({Path(a).suffix.lower() for a in unshown})
            out.append("<p>" + e(OUR_V35["unshown"].format(n=f"{n:,}", s="" if n == 1 else "s", kinds=", ".join(ks), was="was" if n == 1 else "were")) + "</p>")
        if cam:
            n, ks = len(cam), sorted({Path(a).suffix.lower().lstrip('.') for a in cam})
            out.append("<p class='ctg'>" + e(V41["ctg"].format(n="one" if n == 1 else f"{n:,}", s="" if n == 1 else "s",
                       kinds=", ".join("a ." + k + " file" if n == 1 else "." + k for k in ks), it_isnt="It isn't" if n == 1 else "They aren't",
                       it="it's" if n == 1 else "they're", them="it" if n == 1 else "them")) + "</p>")
        if rest:
            n, ks = len(rest), sorted({Path(a).suffix.lower().lstrip('.') for a in rest})
            said = V41["other_files"].format(n=f"{n:,}", s="" if n == 1 else "s", isnt="that isn't" if n == 1 else "that aren't",
                                             kinds=", ".join(ks), it_was="It was" if n == 1 else "They were")
            if manifest.get("source_kind") == "folder":
                said = said.replace(" on the card ", " in the folder ", 1)
            out.append("<p>" + e(said) + "</p>")
    turned = clips.turned_words(studio)
    if turned:
        out.append(f"<p>{e(turned)}</p>")
    for line in kept_notes(manifest) + changed_notes(studio):
        out.append(f"<p class='kept'>{e(line)}</p>")
    out.append("</div>")

    def photos_folder(root):
        if not root:
            return root
        paths = list(files)
        ixp = studio / "index.json"
        if ixp.exists():
            try:
                paths = [p["file"] for p in json.loads(ixp.read_text(encoding="utf-8")).get("photos", [])] or paths
            except (ValueError, OSError):
                pass
        parents = {Path(k).parent for k in paths if Path(k).suffix.lower() in MEDIA}
        if not parents:
            return root
        common = Path(*os.path.commonprefix([list(p.parts) for p in parents])) if len(parents) > 1 else parents.pop()
        return str(Path(root) / common) if str(common) not in (".", "") else root

    where = photos_folder(manifest.get("dest", ""))
    url = Path(where).as_uri() + "/" if where else ""
    only_clips = bool(n_clips) and media == n_clips
    both = bool(n_clips) and media > n_clips
    where_title = "Where your video clips are" if only_clips else "Where your photos and video clips are" if both else "Where your photos are"
    where_button = "Open video folder" if only_clips else "Open photo folder"
    out.append(f"<div class='card f-sand where-card'><span class='eyebrow'>{where_title}</span>")
    out.append(f"<p class='path'>{e(path_words(where))}</p>")
    if url:
        plain = f" data-path='{e(str(where))}'" if this_computer.WINDOWS else ""
        out.append(f"<a class='go where' href='{e(url)}'{plain} title='Open this folder in {this_computer.FILES_APP}'>{where_button}"
                   "<span class='arr'>&#8599;</span></a>")
    if second:
        tail = "" if ok_second == total else f" ({ok_second:,} of {total:,} checked)"
        try:
            lost = second_trouble(second_now(manifest, studio)[1])
        except Exception:
            lost = ""
        out.append(f"<p class='also'>{e(lost)}</p>" if lost else
                   f"<p class='also'>Second copy{e(tail)}: {e(path_words(second))}</p>")
    if not safe:
        out.append(f"<p class='also'>{e(OUR_WORDS['f_keep'])}</p>" if a_folder else
                   "<p class='also'>Nothing on the memory card was changed. Keep it until this report says every file is checked.</p>")
    try:
        import studio_file
        own = bool(options_html) and bool(manifest.get("dest")) and studio_file.on_internal_disk(manifest["dest"])
    except Exception:
        own = False
    if own:
        out.append(f"<p class='own-disk' id='own-disk'>{e((OUR_WORDS if OLD_OPTIONS else OUR_V35)['own_disk'].format(computer=this_computer.COMPUTER))}</p>")
    out.append("</div>")
    out.append("</div></div>")

    if not card:
        out.append(f"<footer class='foot'><div class='wrap'>{e(OUR_WORDS['f_foot']) if a_folder else 'Your memory card is exactly as it was.'}</div>"
                   f"<div class='wordmark'>{e(brand.name())}</div></footer>")
    out.append("<div class='open-toast' id='open-toast'></div>"
               "<script>if(location.protocol.startsWith('http')){let last=0;const t=document.getElementById('open-toast');"
               "const tell=m=>{t.textContent=m;t.classList.add('on');clearTimeout(t._t);t._t=setTimeout(()=>t.classList.remove('on'),3200)};"
               "for(const a of document.querySelectorAll('a.where')){"
               "a.addEventListener('click',async ev=>{ev.preventDefault();ev.stopPropagation();const now=Date.now();if(now-last<800)return;last=now;"
               "const p=" + ("a.dataset.path||" if this_computer.WINDOWS else "") + "decodeURIComponent(a.getAttribute('href').replace(/^file:\\/\\//,'').replace(/\\/$/,''));"
               "try{const r=await fetch('open?path='+encodeURIComponent(p),{cache:'no-store'});const j=await r.json();tell(j.words||(j.ok?'Opened in " + this_computer.FILES_APP + ".':'Could not open it.'));}"
               "catch(e){tell('" + e(brand.name()).replace("'", "\\\\'") + " isn\\'t running right now, so this button can\\'t open " + this_computer.FILES_APP + ". Ask the Assistant to show the report, or open the folder yourself: '+p);}});}}</script>")
    out.append(shoots_script + (NEXT_SCRIPT if next_box else "") + options_script + (NOTES_SCRIPT if notes else "") + (PEEK_SCRIPT if (peeks or shoots_html) else "") + REFRESH_SCRIPT
               + (CARD_SCRIPT if card else "") + "</body></html>")
    return "\n".join(out)


def as_list(x):
    if isinstance(x, dict):
        return [str(k) for k in x]
    if not isinstance(x, (list, tuple)):
        return []
    return [str((r.get("file") or r.get("name") or r.get("path") or "") if isinstance(r, dict) else r) for r in x]


def few(names, most=5):
    return ", ".join(names[:most]) + (f" and {len(names) - most:,} more" if len(names) > most else "")


def _n(names):
    n = len(names)
    one = n == 1
    return {"n": f"{n:,}", "s": "" if one else "s", "is_": "is" if one else "are", "was": "was" if one else "were", "they": "it" if one else "they",
            "it": "it" if one else "they", "them": "it" if one else "them", "own": "its" if one else "their", "ies": "y" if one else "ies",
            "names": few(names)}


def untold(manifest):
    O, out = OUR_V35, []
    folder = manifest.get("source_kind") == "folder"
    for u in as_list(manifest.get("unlisted")):
        out.append(O["unlisted_folder" if folder else "unlisted_card"].format(folder=O["unlisted_top"] if u in (".", "?", "") else u))
    away = as_list(manifest.get("not_here"))
    if away:
        out.append(O["not_here"].format(**_n(away)))
    gone = as_list(manifest.get("no_longer_on_card"))
    if gone:
        out.append(O["gone_folder" if folder else "gone_card"].format(**_n(gone)))
    left = as_list(manifest.get("left_out"))
    if left:
        out.append(O["left_out"].format(**_n(left)))
    return out


def kept_notes(manifest):
    O, out = OUR_V35, []
    files = manifest.get("files") or {}
    locked = [k for k, v in files.items() if isinstance(v, dict) and v.get("locked") is True]
    if locked:
        out.append(O["locked"].format(**_n(locked)))
    rows = [r for r in (manifest.get("recopied") or []) if isinstance(r, dict) and r.get("set_aside")]
    aside = as_list(manifest.get("set_aside")) + [f"{r.get('file')} {r.get('copy')}" for r in rows]
    aside += [k for k, v in (manifest.get("no_longer_on_card") or {}).items() if isinstance(v, dict) and v.get("set_aside")] if isinstance(manifest.get("no_longer_on_card"), dict) else []
    if aside:
        out.append(O["aside"].format(**_n(aside)))
    moved = list(dict.fromkeys(as_list(manifest.get("moved_aside"))))
    if moved:
        out.append(O["moved_aside"].format(**_n(moved)))
    return out


def put_whole(page, text):
    page = Path(page)
    try:
        if page.read_text(encoding="utf-8") == text:
            return
    except (OSError, UnicodeDecodeError):
        pass
    tmp = page.with_name(f".{page.name}.{os.getpid()}.tmp")
    try:
        tmp.write_text(text, encoding="utf-8")
        this_computer.replace(tmp, page)
    except OSError:
        try:
            tmp.unlink()
        except OSError:
            pass
        page.write_text(text, encoding="utf-8")


TEXT_CHANGED = "**This has changed since this report was written.** "


def text_report_follows(studio):
    path = Path(studio) / "morning-report.md"
    try:
        line = damage_line(studio)
        text = path.read_text(encoding="utf-8")
        rest = text.split("\n\n", 1)[-1] if text.startswith(TEXT_CHANGED) else text
        now = f"{TEXT_CHANGED}{line}\n\n{rest}" if line else rest
        if now != text:
            record_file.write_text_whole(path, now)
    except (OSError, ValueError):
        pass


def put_only(page, text):
    try:
        if page.read_text(encoding="utf-8") == text:
            return
    except (OSError, UnicodeDecodeError):
        pass
    record_file.write_text_whole(page, text)


def only_pages(studio):
    import shoot_report
    recs = {n: record_file.look(studio / n)[0] for n in ("manifest.json", "index.json", "groups.json", "shoots.json", "names.json", shoot_report.SHOOT)}
    bad = [n for n, st in recs.items() if st != "ok" and (st != "missing" or n in ("manifest.json", "groups.json", "shoots.json"))]
    if bad:
        raise OSError("not built again: " + ", ".join(f"{n} {recs[n]}" for n in bad))
    first_look.MAKE_PICTURES = False
    manifest = record_file.look(studio / "manifest.json")[1]
    card = shoot_report.card_of(studio, heal=False)
    pages = [("report.html", build(manifest, studio))]
    if card:
        pages.append((shoot_report.CARD_PAGE, build(manifest, studio, card=card)))
        shoot = shoot_report.read(studio, heal=False)
        if all(c.get("found") and (Path(c["found"]) / "manifest.json").is_file() for c in shoot["cards"]):
            pages.append((shoot_report.PAGE, shoot_report.build(shoot)))
    for name, text in pages:
        put_only(studio / name, text)


def write_page(session_dir):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from where import locate
    _, studio = locate(session_dir)
    manifest = record_file.read(studio / "manifest.json")[0]
    if manifest is None:
        raise FileNotFoundError(str(studio / "manifest.json"))
    page = studio / "report.html"
    put_whole(page, build(manifest, studio))
    text_report_follows(studio)
    import shoot_report
    card = shoot_report.card_of(studio)
    if card:
        put_whole(studio / "report-card.html", build(manifest, studio, card=card))
        shoot_report.write_pages(studio)
    return page


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--only-pages":
        from where import locate
        only_pages(locate(sys.argv[2])[1])
        sys.exit(0)
    if len(sys.argv) != 2:
        sys.exit("usage: report_page.py <session folder>")
    try:
        print(write_page(sys.argv[1]))
    except record_file.Unreadable as err:
        sys.exit("STOP: " + err.words)
