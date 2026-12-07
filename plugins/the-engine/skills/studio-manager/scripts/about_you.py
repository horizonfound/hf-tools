#!/usr/bin/env python3
"""Round 33 (Nicole's approved mock-ups, Dec 6 to 7, "brand-questions-v7.html" and the home card): getting to know the
photographer. Eleven questions they answer in their own words, by talking (the computer's own dictation) or typing,
so the Assistant can make their content better.

    python3 about_you.py show        their answers, word for word, under each question (read before ideas, picks,
                                     a reel's order and pace, carousel and stories layouts, single post ideas)
    python3 about_you.py status      new | later | done, and how many are answered
    python3 about_you.py url         the questions page's address (to open it when they ask to update their answers)

How it shows (Nicole):
  * Never the first thing they see. Home loads first; the first time they click anything on home, a pop-up asks
    ("I'd love to get to know you and your photography..."), with Let's start and I'll do it later.
  * I'll do it later (or Finish later on the questions page) keeps every answer, and a white card sits at the bottom of
    home, under Your posting calendar, with an orange square button, until they finish. No more pop-ups.
  * When they finish, the card goes. Nothing anywhere reminds them. To change an answer later they ask in the chat
    ("I want to update my answers"): open the questions page in the pane (`url`).
  * No skipping a question, no tap buttons, no limits. Their words, as they say them.

Kept in <STUDIO_HOME>/about-you.json: {"v": 1, "answers": {id: words}, "later": bool, "done_at": iso or null, "updated"}.
The page routes (the page server hands them here): GET /about-you, POST /about-you-save {id, text},
POST /about-you-later {}, POST /about-you-done {}.
"""
import html
import json
import os
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
HOME = Path(os.environ.get("STUDIO_HOME", Path.home() / ".studio"))
FILE = "about-you.json"
MAX_WORDS_CHARS = 20000
POST_CAP = 64 * 1024

PARTS = ("Your photography", "Your business", "Before we finish")

# The questions, in Nicole's approved words: (id, part, question with the coral words in <em>, the line under it,
# "This helps me...")
QUESTIONS = (
    ("type", 0, "What type of <em>photography</em> do you do?",
     "Tell me about everything you shoot right now, whether that’s one thing or a little bit of everything. If you’re "
     "still finding your niche, that’s completely okay. Just tell me what you’ve been shooting and what you love most.",
     "Knowing this helps me make posts and bring you ideas that fit the kind of work you do."),
    ("where", 0, "Where do you live, and are there any <em>locations you usually shoot in?</em>",
     "Maybe it’s a favorite beach, your clients’ homes, a field you go back to every spring, or your studio. Tell me "
     "about the places that show up in your work.",
     "This helps me suggest ideas around your seasons and the places you love."),
    ("style", 0, "How would you describe your <em>style</em> of photography?",
     "Think about how your photos look and how you work. Is your light warm and golden, bright and airy, or moody? Do you "
     "direct your clients, or let moments happen? How do you edit? If you’re still figuring out your style, just "
     "describe what your photos look like right now.",
     "This helps me choose your photos, put them in an order that flows, and lay out your carousels so they look like you."),
    ("feel", 0, "How do you want your work to <em>make people feel?</em>",
     "When someone scrolls past your photos, or a client opens their gallery for the first time, what do you hope they feel?",
     "This helps me set the pace and feel of your reels, suggest songs that fit, and choose the photos that open your posts."),
    ("journey", 1, "Where are you in your <em>photography business</em> right now?",
     "Are you full-time, part-time, or just getting started? About how many sessions do you shoot in a month, and does that "
     "change with the seasons?",
     "This helps me plan how much to suggest, so your ideas fit the photos you’ll actually have."),
    ("more", 1, "What would you love to <em>book more of?</em>",
     "Maybe it’s a type of session you love, or the clients you wish you had more of. Tell me about them.",
     "This helps me point your posts toward the work you want."),
    ("social", 1, "What do you want your <em>social media</em> to do for your business?",
     "Tell me what you’re hoping your posts will do for you, and what’s going on in your business right now.",
     "This helps me shape your posts and ideas around what you need most right now."),
    ("hard", 1, "What’s the <em>hardest part</em> of social media for you right now?",
     "Maybe it’s finding the time, deciding what to post, being on camera, or just feeling stuck. Whatever it is, you can "
     "be honest with me.",
     "This helps me know where I can take the most off your plate."),
    ("unshared", 1, "Do you have photos you’ve <em>never shared?</em>",
     "Lots of photographers have whole sessions, old favorites or behind the scenes clips sitting in a folder. Tell me what "
     "you have, even if it’s been a while.",
     "This helps me bring you ideas from work you already have, not just your newest shoots."),
    ("never", 2, "Is there anything you’d <em>never want to share</em> or post?",
     "About your clients, your family, or yourself.",
     "I’ll keep it out of everything I suggest."),
    ("else", 2, "Is there anything else you’d like me to <em>know?</em>",
     "About you, your business, or what you’re working toward.",
     "Anything you share here helps me make your content feel more like you."),
)
IDS = tuple(q[0] for q in QUESTIONS)
# the headings on "Here's what you told me", and in `show`
HEADS = {"type": "Your photography", "where": "Where you shoot", "style": "Your style",
         "feel": "How your work should make people feel", "journey": "Where you are right now",
         "more": "What you'd love more of", "social": "What social media should do for you",
         "hard": "What's hardest right now", "unshared": "Photos you haven't shared", "never": "Never",
         "else": "Also"}

WORDS = {
    "pop_tag": "Before we get started",
    "pop_h": "I'd love to get to know you and your <em>photography.</em>",
    "pop_1": "I have a few questions for you. Everything you share helps me understand your work, and it's what I'll use to "
             "make your content better.",
    "pop_2": "There are no right or wrong answers, and it doesn't need to be serious. Just talk to me the way you'd talk to a "
             "friend. Please don't use AI to write your answers. I want to hear it in your own words, so try not to "
             "overthink it. You can talk instead of typing, for as long as you like. The more natural you are, the better "
             "your content will be.",
    "pop_3": "If now isn't a good time, that's completely okay. You can come back whenever you're ready, and I'll keep "
             "everything you've already shared. You can also come back to these anytime, even once a year as your "
             "business grows and changes.",
    "start": "Let's start", "later": "I'll do it later",
    "card_h": "Your get-to-know-you <em>questions</em>",
    "card_n": "<i>{n}</i> of {of} answered", "card_0": "{of} questions",
    "card_say": "Whenever you're ready. I'll keep everything you've said.",
    "card_go": "Pick up where you left off", "card_go0": "Let's start",
    "how_mac": "To talk instead of type: click in the box, then press the <b>microphone key</b> on your keyboard (or press "
               "<b>Fn</b> twice). Your words show up as you talk. Press it again when you’re done.",
    "how_pc": "To talk instead of type: click in the box, then press the <b>Windows key and H</b> together. Your words show up "
              "as you talk.",
    "ph": "Click here, then talk or type",
    "next": "Next", "finish": "Finish", "back": "Back", "save": "Save",
    "stop": "Need to stop? <button type='button' class='lnk' id='ayLater'>Finish later</button>. Everything you've said is kept.",
    "of": "Part {p} of {pp} · {part} <span>· question {i} of {n}</span>",
    "told_tag": "All done", "told_h": "Here's what you <em>told me.</em>",
    "told_lede": "This is what I'll keep in mind for everything I make for you. Change anything that isn't quite right. "
                 "You can come back to these anytime: just ask me in the chat.",
    "change": "Change", "yes": "That's me",
    "didnt": "That didn't save. Try again in a moment.",
}


def _path():
    return HOME / FILE


def load():
    try:
        d = json.loads(_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        d = {}
    if not isinstance(d, dict):
        d = {}
    a = d.get("answers") if isinstance(d.get("answers"), dict) else {}
    return {"v": 1, "answers": {k: v for k, v in a.items() if k in IDS and isinstance(v, str)},
            "later": bool(d.get("later")), "done_at": d.get("done_at") if isinstance(d.get("done_at"), str) else None,
            "updated": d.get("updated")}


def save(d):
    import arrange
    d["updated"] = datetime.now().isoformat(timespec="seconds")
    HOME.mkdir(parents=True, exist_ok=True)
    arrange.write_whole(_path(), d)


def answered(d=None):
    d = d or load()
    return sum(1 for k in IDS if d["answers"].get(k, "").strip())


def status(d=None):
    """new (never asked), later (put off, or started and not finished) or done."""
    d = d or load()
    if d["done_at"]:
        return "done"
    if d["later"] or answered(d):
        return "later"
    return "new"


def e(s):
    return html.escape(str(s), quote=True)


# ---------- home ----------

HOME_CSS = """
#ayCard{background:#fff !important;margin-top:12px}
#ayCard .sqbtn{background:#D9603A;color:#fff;border-radius:0;padding:12px 18px;font-weight:700;font-size:14px;white-space:nowrap;margin-left:auto;position:relative;z-index:1;pointer-events:none}
#ayCard:hover .sqbtn{background:#16161A}
#ayPop{position:fixed;inset:0;background:rgba(22,22,26,.5);display:grid;place-items:center;padding:16px;z-index:200}
#ayPop[hidden]{display:none}
#ayPop .ayb{background:#EDEAE4;max-width:620px;width:100%;padding:clamp(22px,4vw,34px);box-shadow:0 30px 80px rgba(0,0,0,.35);max-height:calc(100vh - 32px);overflow:auto;color:#16161A;font:15px/1.55 "Helvetica Neue",Helvetica,Arial,sans-serif}
#ayPop .ayt{font-size:12px;letter-spacing:.08em;text-transform:uppercase;color:#D9603A;font-weight:700;margin:0 0 14px}
#ayPop h2{font:700 clamp(26px,3.6vw,36px)/1.12 "Helvetica Neue",Helvetica,Arial,sans-serif;letter-spacing:-.01em;margin:0 0 12px}
#ayPop h2 em{font-style:normal;color:#D9603A}
#ayPop p{margin:0 0 12px;color:#55545A;font-size:16px}#ayPop p.sm{font-size:13.5px}
#ayPop .ayn{display:flex;align-items:center;gap:18px;margin-top:20px;flex-wrap:wrap}
#ayPop .aygo{border:0;border-radius:999px;padding:13px 24px;font:700 15px/1 "Helvetica Neue",Helvetica,Arial,sans-serif;background:#16161A;color:#fff;cursor:pointer;text-decoration:none}
#ayPop .aygo:hover{background:#D9603A}
#ayPop .aylt{background:none;border:0;padding:0;color:#55545A;font:inherit;text-decoration:underline;cursor:pointer}
"""

HOME_JS = r"""
(function(){
  var pop = document.getElementById('ayPop'); if (!pop) return;
  var shown = false;
  function open(){ pop.hidden = false; shown = true; var g = document.getElementById('ayGo'); if (g) g.focus(); }
  // the first click anywhere on home opens it (never on load: Nicole, "this can't be the first thing people see")
  document.addEventListener('click', function(ev){
    if (shown || pop.contains(ev.target)) return;
    ev.preventDefault(); ev.stopImmediatePropagation(); open();
  }, true);
  document.getElementById('ayLt').addEventListener('click', function(){
    var b = this; b.disabled = true;
    fetch('/about-you-later', {method:'POST', headers:{'Content-Type':'application/json'}, body:'{}'})
      .then(function(r){ return r.json(); }).then(function(j){ if (j && j.ok) location.reload(); else b.disabled = false; })
      .catch(function(){ b.disabled = false; });
  });
})();
"""


def home_card(d=None):
    """The white card under Your posting calendar, while it's put off or unfinished; '' otherwise."""
    d = d or load()
    if status(d) != "later":
        return ""
    n, of = answered(d), len(IDS)
    count = WORDS["card_n"].format(n=n, of=of) if n else WORDS["card_0"].format(of=of)
    go = WORDS["card_go"] if n else WORDS["card_go0"]
    return (f"<div class='rc pcal' id='ayCard'><a class='all' href='/about-you' aria-label='{e(go)}'></a>"
            f"<div><b>{WORDS['card_h']}</b><div class='chips'><span>{count}</span><span>{e(WORDS['card_say'])}</span></div></div>"
            f"<span class='sqbtn' aria-hidden='true'>{e(go)}</span></div>")


def home_popup(d=None):
    """The pop-up the first click on home opens, only before they've ever answered or put it off; '' otherwise."""
    d = d or load()
    if status(d) != "new":
        return ""
    w = WORDS
    return (f"<div id='ayPop' hidden role='dialog' aria-modal='true' aria-labelledby='ayH'><div class='ayb'>"
            f"<p class='ayt'>{e(w['pop_tag'])}</p><h2 id='ayH'>{w['pop_h']}</h2>"
            f"<p>{e(w['pop_1'])}</p><p>{e(w['pop_2'])}</p><p class='sm'>{e(w['pop_3'])}</p>"
            f"<div class='ayn'><a class='aygo' id='ayGo' href='/about-you'>{e(w['start'])}</a>"
            f"<button type='button' class='aylt' id='ayLt'>{e(w['later'])}</button></div></div></div>"
            f"<script>{HOME_JS}</script>")


# ---------- the questions page ----------

PAGE_CSS = """
:root{--bg:#EDEAE4;--card:#F5F3EF;--white:#fff;--ink:#16161A;--ink2:#55545A;--coral:#D9603A;--line:#D8D3CA;--sans:"Helvetica Neue",Helvetica,Arial,sans-serif}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.55 var(--sans);-webkit-font-smoothing:antialiased}
.wrap{max-width:760px;margin:0 auto;padding:22px clamp(16px,4vw,40px) 80px}
.screen{display:none}.screen.on{display:block;animation:in .35s ease}
@keyframes in{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:none}}
.parts{display:flex;gap:6px;margin:18px 0 8px}.parts i{flex:1;height:5px;border-radius:9px;background:var(--line)}.parts i.done{background:var(--coral)}
.parts i.now{background:linear-gradient(90deg,var(--coral) var(--p),var(--line) var(--p))}
.where{font-size:12px;letter-spacing:.08em;text-transform:uppercase;color:var(--coral);font-weight:700;margin:0 0 22px}
.where span{color:var(--ink2);font-weight:400;letter-spacing:.02em;text-transform:none}
.q{font:700 clamp(28px,4vw,40px)/1.1 var(--sans);letter-spacing:-.01em;margin:0 0 10px}
.q em,h1 em{font-style:normal;color:var(--coral)}
.hint{color:var(--ink2);margin:0 0 22px;font-size:16px;max-width:34em}
.why{font-size:13.5px;color:var(--ink2);margin:-12px 0 20px;padding-left:12px;border-left:2px solid var(--line)}
.talk{background:var(--white);border:1.5px solid var(--line);padding:18px}
.talk:focus-within{border-color:var(--coral)}
.talk .st{font-size:13px;color:var(--ink2);margin:0 0 8px}
.talk textarea{width:100%;border:0;resize:vertical;font:16px/1.55 var(--sans);color:var(--ink);background:transparent;min-height:120px;padding:0}
.talk textarea:focus{outline:none}
.nav{display:flex;align-items:center;gap:16px;margin-top:24px}.nav .sp{flex:1}
.btn{display:inline-flex;align-items:center;gap:8px;border:0;border-radius:999px;padding:13px 24px;font:700 15px/1 var(--sans);cursor:pointer;background:var(--ink);color:#fff}
.btn:hover{background:var(--coral)}.btn[disabled]{opacity:.3;cursor:default;background:var(--ink)}
.lnk{background:none;border:0;padding:0;color:var(--ink2);font:inherit;text-decoration:underline;cursor:pointer}
.small{font-size:13px;color:var(--ink2);margin-top:16px}
.err{color:#B3261E;font-size:14px;margin-top:10px}
h1{margin:18px 0 10px;font:700 clamp(34px,5.4vw,52px)/1.03 var(--sans);letter-spacing:-.01em}
.lede{margin:0 0 20px;color:var(--ink2);font-size:17px;max-width:34em}
.sec{background:var(--card);padding:18px 20px;margin:0 0 10px;display:grid;grid-template-columns:1fr auto;gap:4px 16px}
.sec .k{font-size:11.5px;letter-spacing:.08em;text-transform:uppercase;color:var(--coral);font-weight:700;margin:0}
.sec .v{margin:0;font-size:16px;white-space:pre-wrap;grid-column:1}
.sec .lnk{grid-row:1/3;grid-column:2;align-self:center}
"""

PAGE_JS = r"""
(function(){
  var D = JSON.parse(document.getElementById('ay-data').textContent), W = D.words, Q = D.questions, A = D.answers;
  var MAC = /Mac/i.test(navigator.platform || navigator.userAgent);
  var i = D.start, editing = false, $ = function(s){ return document.querySelector(s); };
  function show(id){ document.querySelectorAll('.screen').forEach(function(s){ s.classList.toggle('on', s.id === id); }); scrollTo(0, 0); }
  function esc(s){ return String(s == null ? '' : s).replace(/[&<>"']/g, function(c){ return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]; }); }
  function post(path, body){
    return fetch(path, {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(body)})
      .then(function(r){ return r.json(); }).then(function(j){ return !!(j && j.ok); }).catch(function(){ return false; });
  }
  function draw(){
    var x = Q[i], inPart = Q.filter(function(y){ return y.part === x.part; }), pos = inPart.indexOf(x);
    var bars = D.parts.map(function(_, k){ return '<i class="' + (k < x.part ? 'done' : k === x.part ? 'now' : '') + '" style="--p:' + ((pos + 1) / inPart.length * 100) + '%"></i>'; }).join('');
    var of = W.of.replace('{p}', x.part + 1).replace('{pp}', D.parts.length).replace('{part}', esc(D.parts[x.part])).replace('{i}', i + 1).replace('{n}', Q.length);
    $('#ayQ').innerHTML = '<div class="parts">' + bars + '</div><p class="where">' + of + '</p>'
      + '<h2 class="q">' + x.q + '</h2><p class="hint">' + esc(x.hint) + '</p><p class="why">' + esc(x.why) + '</p>'
      + '<div class="talk"><p class="st">' + (MAC ? W.how_mac : W.how_pc) + '</p><textarea id="ayT" rows="5" placeholder="' + esc(W.ph) + '">' + esc(A[x.id] || '') + '</textarea></div>'
      + '<p class="err" id="ayErr" hidden></p>'
      + '<div class="nav">' + (i ? '<button type="button" class="lnk" id="ayBack">' + esc(W.back) + '</button>' : '') + '<span class="sp"></span>'
      + '<button type="button" class="btn" id="ayNext">' + esc(editing ? W.save : i === Q.length - 1 ? W.finish : W.next) + '</button></div>'
      + '<p class="small">' + W.stop + '</p>';
    var t = $('#ayT'), nx = $('#ayNext');
    function ok(){ nx.disabled = !t.value.trim(); }
    ok(); t.oninput = ok; t.focus();
    function keep(then){
      var v = t.value.trim();
      if (v === (A[x.id] || '').trim()) return then();
      post('/about-you-save', {id: x.id, text: v}).then(function(good){
        if (good) { A[x.id] = v; then(); } else { var m = $('#ayErr'); m.textContent = W.didnt; m.hidden = false; }
      });
    }
    nx.onclick = function(){ if (!t.value.trim()) return; keep(function(){ if (editing) { editing = false; told(); return; } i++; if (i >= Q.length) { i = Q.length - 1; told(); } else draw(); }); };
    var b = $('#ayBack'); if (b) b.onclick = function(){ keep(function(){ i--; draw(); }); };
    $('#ayLater').onclick = function(){ keep(function(){ post('/about-you-later', {}).then(function(){ location.href = '/home'; }); }); };
    show('ayQ');
  }
  function told(){
    $('#aySecs').innerHTML = Q.map(function(x, k){
      return '<div class="sec"><p class="k">' + esc(D.heads[x.id]) + '</p><p class="v">' + esc(A[x.id] || '') + '</p>'
        + '<button type="button" class="lnk" data-q="' + k + '">' + esc(W.change) + '</button></div>'; }).join('');
    $('#aySecs').querySelectorAll('[data-q]').forEach(function(b){ b.onclick = function(){ i = +b.dataset.q; editing = true; draw(); }; });
    show('ayTold');
  }
  $('#ayYes').onclick = function(){ var b = this; b.disabled = true;
    post('/about-you-done', {}).then(function(good){ if (good) location.href = '/home'; else b.disabled = false; }); };
  if (D.told) told(); else draw();
})();
"""


def first_open(d):
    """Where the page opens: "Here's what you told me" once every question has an answer (finished, or coming back to
    update them), else the first question with no answer."""
    for k, qid in enumerate(IDS):
        if not d["answers"].get(qid, "").strip():
            return k, False
    return 0, True


def page_html():
    d = load()
    start, told = first_open(d)
    data = {"words": WORDS, "parts": list(PARTS), "heads": HEADS, "start": start, "told": told,
            "questions": [{"id": q, "part": p, "q": t, "hint": h, "why": w} for q, p, t, h, w in QUESTIONS],
            "answers": d["answers"]}
    js_data = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    w = WORDS
    return ("<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>Getting to know you · The Assistant</title><style>{PAGE_CSS}</style></head><body><div class='wrap'>"
            "<section class='screen' id='ayQ'></section>"
            f"<section class='screen' id='ayTold'><p class='where' style='margin-top:18px'>{e(w['told_tag'])}</p><h1>{w['told_h']}</h1>"
            f"<p class='lede'>{e(w['told_lede'])}</p><div id='aySecs'></div>"
            f"<div class='nav'><span class='sp'></span><button type='button' class='btn' id='ayYes'>{e(w['yes'])}</button></div></section>"
            f"</div><script type='application/json' id='ay-data'>{js_data}</script><script>{PAGE_JS}</script></body></html>")


# ---------- the routes (the page server hands them over) ----------

def _send(handler, obj, code=200):
    body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
    _send_bytes(handler, body, "application/json; charset=utf-8", code)


def _send_bytes(handler, body, ctype, code=200):
    try:
        handler.send_response(code)
        handler.send_header("Content-Type", ctype)
        handler.send_header("Content-Length", str(len(body)))
        handler.send_header("Cache-Control", "no-store")
        handler.end_headers()
        handler.wfile.write(body)
    except (BrokenPipeError, ConnectionResetError):
        pass


def _cross_site(handler):
    return (handler.headers.get("Sec-Fetch-Site") or "").strip().lower() == "cross-site"


def handle_get(handler, path, query):
    import arrange
    try:
        if not arrange.our_host(handler) or _cross_site(handler):
            return _send(handler, {"ok": False}, 403)
        if path == "/about-you":
            return _send_bytes(handler, page_html().encode("utf-8"), "text/html; charset=utf-8")
        return _send(handler, {"ok": False}, 404)
    except (Exception, SystemExit):  # noqa: BLE001  (the server answers and stays up)
        return _send(handler, {"ok": False, "words": WORDS["didnt"]}, 500)


def handle_post(handler, path, query):
    import arrange
    try:
        refused = arrange.guard(handler, "application/json", POST_CAP, path)
        if refused is None and _cross_site(handler):
            refused = (403, arrange.NOT_UNDERSTOOD)
        if refused:
            arrange._drain(handler)
            return _send(handler, {"ok": False, "words": refused[1]}, refused[0])
        n = int(handler.headers.get("Content-Length"))
        try:
            body = json.loads(handler.rfile.read(n).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return _send(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)
        if not isinstance(body, dict):
            return _send(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)
        d = load()
        if path == "/about-you-save":
            qid, text = body.get("id"), body.get("text")
            if set(body) - {"id", "text"} or qid not in IDS or not isinstance(text, str) or len(text) > MAX_WORDS_CHARS:
                return _send(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)
            d["answers"][qid] = text.strip()
        elif path == "/about-you-later":
            if body:
                return _send(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)
            d["later"] = True
        elif path == "/about-you-done":
            if body:
                return _send(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)
            if answered(d) < len(IDS):
                return _send(handler, {"ok": False, "words": WORDS["didnt"]}, 409)
            d["done_at"] = datetime.now().isoformat(timespec="seconds")
        else:
            return _send(handler, {"ok": False}, 404)
        save(d)
        return _send(handler, {"ok": True, "status": status(d), "answered": answered(d)})
    except (Exception, SystemExit):  # noqa: BLE001
        return _send(handler, {"ok": False, "words": WORDS["didnt"]}, 500)


GET_ROUTES = ("/about-you",)
POST_ROUTES = ("/about-you-save", "/about-you-later", "/about-you-done")


# ---------- the chat's commands ----------

def show_text(d=None):
    d = d or load()
    st = status(d)
    lines = [f"Getting to know you: {st}, {answered(d)} of {len(IDS)} answered."]
    if not answered(d):
        lines.append("No answers yet. Make things as usual; never ask these questions in the chat or nudge them to answer.")
        return "\n".join(lines)
    lines.append("Their own words. Let them steer what you choose and suggest, the way a person who knows them would; they "
                 "are not rules, except Never, which is: keep it out of everything.")
    for qid in IDS:
        v = d["answers"].get(qid, "").strip()
        if v:
            lines.append(f"\n{HEADS[qid]}:\n{v}")
    return "\n".join(lines)


def main(argv):
    cmd = argv[1] if len(argv) > 1 else "show"
    if cmd == "show":
        print(show_text())
    elif cmd == "status":
        d = load()
        print(f"{status(d)} {answered(d)}/{len(IDS)}")
    elif cmd == "url":
        try:
            url = (HOME / "posting-url.txt").read_text(encoding="utf-8").strip()
        except OSError:
            url = ""
        base = url.split("/posting")[0].rstrip("/") if url else ""
        print((base or "http://127.0.0.1:<the page server's port>") + "/about-you")
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
