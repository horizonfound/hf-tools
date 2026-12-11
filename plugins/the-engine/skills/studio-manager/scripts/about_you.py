#!/usr/bin/env python3
"""Round 33 (Nicole's approved mock-ups, Dec 6 to 7, "brand-questions-v7.html" and the home card): getting to know the
photographer. Twelve questions (v40, Nicole Dec 8: "what are your goals?" after where they are) they answer in their own words, by talking (the computer's own dictation) or typing,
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

Kept in <STUDIO_HOME>/about-you.json: {"v": 1, "answers": {id: words}, "later": bool, "done_at": iso or null, "updated",
"earlier"?: {id: [{"words", "at"}]}}. ours (v39 fix): their words are never lost: every change is read, made and saved under
about-you.lock, the version before is about-you.prev.json, a damaged file is kept beside it, and a file that can't be
read right now stops the save (ideas.py's own reading and writing). "earlier" holds an answer that was replaced from
another window, or mostly cleared: nothing shows it.
The page routes (the page server hands them here): GET /about-you, POST /about-you-save {id, text[, was, page, n]},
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
MAX_WORDS_CHARS = 200000       # ours (v39 fix): "for as long as you like": a long dictation never meets it
POST_CAP = 1024 * 1024
EARLIER_MOST = 30             # ours (v39 fix): per question, the replaced answers kept beside the one in use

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
    ("goals", 1, "What are your <em>goals</em> with photography?",
     "Think short-term and long-term. Are you hoping to make it your full-time job, book a certain kind of client right "
     "now, make a certain amount of money, or move into a different niche? Whatever you’re working toward, big or small, "
     "tell me about it.",
     "This helps me point your posts toward where you want to go, so what you share gets you closer to it."),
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
         "feel": "How your work should make people feel", "journey": "Where you are right now", "goals": "Your goals",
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


def _empty():
    return {"v": 1, "answers": {}, "later": False, "done_at": None}


def load():
    """Their answers. None yet: empty. There but not readable this moment: ideas.Unreadable, never taken for empty."""
    import ideas                         # ours (v39 fix): a record is read and kept as ideas.py's are
    d = ideas._read(_path(), _empty())
    if "answers" in d and not isinstance(d["answers"], dict):
        raise ideas.Unreadable(FILE)
    a, was = d.get("answers") or {}, d.get("earlier")
    out = {"v": 1, "answers": {k: v for k, v in a.items() if isinstance(v, str)},
           "later": bool(d.get("later")), "done_at": d.get("done_at") if isinstance(d.get("done_at"), str) else None,
           "updated": d.get("updated")}
    if isinstance(was, dict) and was:
        out["earlier"] = was
    return out


def _load_or_none():
    """ours (v39 fix): for a page that only shows something: None when the answers can't be read right now."""
    try:
        return load()
    except Exception:  # noqa: BLE001
        return None


def lock():
    import arrange
    return arrange.locked(HOME / "about-you.lock")


def save(d):
    import ideas
    d["updated"] = datetime.now().isoformat(timespec="seconds")
    ideas._write(_path(), d)


def _keep_earlier(d, qid, text, was):
    """ours (v39 fix): the answer about to be replaced is kept when these words came from a page that had not seen it
    (two windows), or when most of it is gone."""
    old = d["answers"].get(qid, "").strip()
    unseen = was is not None and was.strip() != old
    if not old or old in text or not (unseen or len(text) * 2 < len(old)):
        return
    _aside(d, qid, old)


def _aside(d, qid, old):
    """Keep these words of theirs beside the answer, once."""
    here = d.setdefault("earlier", {}).get(qid)
    here = [x for x in here if isinstance(x, dict)] if isinstance(here, list) else []
    if not any(x.get("words") == old for x in here):
        here.append({"words": old, "at": datetime.now().isoformat(timespec="seconds")})
    d["earlier"][qid] = here[-EARLIER_MOST:]


_SEEN = {}          # ours (v39 fix): (page, question) -> the newest save taken from it, so a slower, older one can't land last


def set_answer(d, qid, text, was=None, page=None, n=0):
    """Put one answer into d. False when this page has sent a newer one already (nothing to do)."""
    if page is not None:
        if n < _SEEN.get((page, qid), -1):
            return False
        if len(_SEEN) > 500:
            _SEEN.clear()
        _SEEN[(page, qid)] = n
    text = text.strip()
    _keep_earlier(d, qid, text, was)
    d["answers"][qid] = text
    return True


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
  // ours (v39 fix): home doesn't reload itself under it; Escape, or a save that fails, closes it for this visit
  function shut(){ pop.hidden = true; window.AY_HOLD = false; }
  function open(){ pop.hidden = false; shown = true; window.AY_HOLD = true; var g = document.getElementById('ayGo'); if (g) g.focus(); }
  // the first click anywhere on home opens it (never on load: Nicole, "this can't be the first thing people see")
  document.addEventListener('click', function(ev){
    if (shown || pop.contains(ev.target)) return;
    ev.preventDefault(); ev.stopImmediatePropagation(); open();
  }, true);
  document.addEventListener('keydown', function(ev){ if (ev.key === 'Escape' && !pop.hidden) shut(); });
  document.getElementById('ayLt').addEventListener('click', function(){
    var b = this; b.disabled = true;
    fetch('/about-you-later', {method:'POST', headers:{'Content-Type':'application/json'}, body:'{}'})
      .then(function(r){ return r.json(); }).then(function(j){ if (j && j.ok) location.reload(); else shut(); })
      .catch(shut);
  });
})();
"""


def home_card(d=None):
    """The white card under Your posting calendar, while it's put off or unfinished; '' otherwise."""
    d = d or _load_or_none()
    if d is None or status(d) != "later":
        return ""
    n, of = answered(d), len(IDS)
    count = WORDS["card_n"].format(n=n, of=of) if n else WORDS["card_0"].format(of=of)
    go = WORDS["card_go"] if n else WORDS["card_go0"]
    return (f"<div class='rc pcal' id='ayCard'><a class='all' href='/about-you' aria-label='{e(go)}'></a>"
            f"<div><b>{WORDS['card_h']}</b><div class='chips'><span>{count}</span><span>{e(WORDS['card_say'])}</span></div></div>"
            f"<span class='sqbtn' aria-hidden='true'>{e(go)}</span></div>")


def home_popup(d=None):
    """The pop-up the first click on home opens, only before they've ever answered or put it off; '' otherwise."""
    d = d or _load_or_none()
    # ours (v39 fix): the tests' switch for pop-ups also keeps this one out from under a test's first press on home
    import ideas
    if d is None or status(d) != "new" or ideas.popup_off_for_tests():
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
    var t = JSON.stringify(body);
    return fetch(path, {method:'POST', headers:{'Content-Type':'application/json'}, body: t, keepalive: t.length < 15000})   // it outlives the page (a browser holds 64 KB for that)
      .then(function(r){ return r.json(); }).then(function(j){ return !!(j && j.ok); }).catch(function(){ return false; });
  }
  // ours (v39 fix): their words are saved as they talk or type (a second after they stop) and as they leave the page,
  // one question at a time, in order. An emptied box is not saved by itself. The box they left half said opens again.
  var PAGE = String(Math.random()).slice(2), N = 0, line = Promise.resolve(true), box = null, timer = null;
  function same(id, v){ return v === (A[id] || '').trim(); }
  function send(id, v){ return post('/about-you-save', {id: id, text: v, was: A[id] || '', page: PAGE, n: ++N}).then(function(good){ if (good) A[id] = v; return good; }); }
  function store(id, v){ line = line.then(function(){ return same(id, v) ? true : send(id, v); }); return line; }
  function oops(bad){ var m = $('#ayErr'); if (m) { m.textContent = W.didnt; m.hidden = !bad; } }
  function auto(){
    clearTimeout(timer);
    if (!box) return; var b = box, v = b.t.value.trim();
    if (v && !same(b.id, v)) store(b.id, v).then(function(good){ if (box === b) oops(!good); });
  }
  function leaving(){
    if (!box || !box.typed) return; var v = box.t.value.trim();
    clearTimeout(timer);
    try { sessionStorage.setItem('ayBox', JSON.stringify({id: box.id, v: v, was: (A[box.id] || '').trim()})); } catch (e) {}
    if (v && !same(box.id, v)) send(box.id, v);
  }
  addEventListener('pagehide', leaving);
  document.addEventListener('visibilitychange', function(){ if (document.visibilityState === 'hidden') leaving(); });
  function settled(){ box = null; clearTimeout(timer); try { sessionStorage.removeItem('ayBox'); } catch (e) {} }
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
    var me = box = {id: x.id, t: t, typed: false};
    ok(); t.oninput = function(){ me.typed = true; ok(); clearTimeout(timer); timer = setTimeout(auto, 1000); }; t.focus();
    function keep(then){
      var v = t.value.trim(); clearTimeout(timer);
      store(x.id, v).then(function(good){ if (box !== me) return; if (good) { settled(); then(); } else oops(true); });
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
  $('#ayYes').onclick = function(){ var b = this; b.disabled = true; $('#ayErr2').hidden = true;
    post('/about-you-done', {}).then(function(good){ if (good) location.href = '/home'; else { b.disabled = false; $('#ayErr2').hidden = false; } }); };
  var left = null; try { left = JSON.parse(sessionStorage.getItem('ayBox') || 'null'); } catch (e) {}
  if (left && typeof left.v === 'string') {
    var at = Q.map(function(x){ return x.id; }).indexOf(left.id);
    settled();
    if (at >= 0) { if (!D.told) i = at; var had = (A[left.id] || '').trim(); if (left.v && !same(left.id, left.v)) {
      // ours (v39 fix): an answer given somewhere else meanwhile (neither the one this page knew nor the start of these words) stays:
      // the half-said words are kept beside it
      if (had !== left.was && left.v.indexOf(had) < 0) post('/about-you-save', {id: left.id, text: left.v, aside: true}); else {
      line = send(left.id, left.v).then(function(good){ if (!good) { A[left.id] = had; oops(true); } return good; });
      A[left.id] = left.v; }
    } }
  }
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
            f"<div class='nav'><span class='sp'></span><button type='button' class='btn' id='ayYes'>{e(w['yes'])}</button></div>"
            f"<p class='err' id='ayErr2' hidden>{e(w['didnt'])}</p></section>"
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
        if path == "/about-you-save":
            qid, text, was, page, k = body.get("id"), body.get("text"), body.get("was"), body.get("page"), body.get("n", 0)
            aside = body.get("aside", False)         # ours (v39 fix): words left half said, when a newer answer is there: kept beside it
            if (set(body) - {"id", "text", "was", "page", "n", "aside"} or not isinstance(aside, bool) or qid not in IDS or not isinstance(text, str) or len(text) > MAX_WORDS_CHARS
                    or not (was is None or isinstance(was, str)) or not (page is None or (isinstance(page, str) and len(page) <= 40))
                    or type(k) is not int):
                return _send(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)
        elif path in ("/about-you-later", "/about-you-done"):
            if body:
                return _send(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)
        else:
            return _send(handler, {"ok": False}, 404)
        with lock():                     # ours (v39 fix): read, changed and saved in one go
            d = load()
            if path == "/about-you-save" and aside:
                had = json.dumps(d.get("earlier"))
                if text.strip() and text.strip() not in d["answers"].get(qid, ""):
                    _aside(d, qid, text.strip())
                if json.dumps(d.get("earlier")) == had:
                    return _send(handler, {"ok": True, "status": status(d), "answered": answered(d)})
            elif path == "/about-you-save":
                if not set_answer(d, qid, text, was, page, k):
                    return _send(handler, {"ok": True, "status": status(d), "answered": answered(d)})
            elif path == "/about-you-later":
                d["later"] = True
            else:
                if answered(d) < len(IDS):
                    return _send(handler, {"ok": False, "words": WORDS["didnt"]}, 409)
                d["done_at"] = datetime.now().isoformat(timespec="seconds")
            save(d)
        return _send(handler, {"ok": True, "status": status(d), "answered": answered(d)})
    except (Exception, SystemExit):  # noqa: BLE001  (it couldn't be read or saved just now: nothing was changed)
        return _send(handler, {"ok": False, "words": WORDS["didnt"]}, 500)


GET_ROUTES = ("/about-you",)
POST_ROUTES = ("/about-you-save", "/about-you-later", "/about-you-done")


# ---------- the chat's commands ----------

def show_text(d=None):
    d = d or _load_or_none()
    if d is None:                        # ours (v39 fix)
        return "Getting to know you: their answers can't be read right now. Make things as usual."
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
    import this_computer
    this_computer.utf8_output()          # ours (v39 fix): their words, whatever letters they hold, on a PC too
    cmd = argv[1] if len(argv) > 1 else "show"
    if cmd == "show":
        print(show_text())
    elif cmd == "status":
        d = _load_or_none()
        if d is None:
            print("Their answers can't be read right now.")
            return 1
        print(f"{status(d)} {answered(d)}/{len(IDS)}")
    elif cmd == "url":
        import fresh
        import home
        fresh.announce()
        base = home.url()                # ours (v39 fix): the page server, started if it isn't running
        if not base:
            print("STOP: the page couldn't be opened just now. Try again in a moment.")
            return 1
        print(base.rsplit("/", 1)[0] + "/about-you")
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
