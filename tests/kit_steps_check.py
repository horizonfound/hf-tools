#!/usr/bin/env python3
"""The post kit's steps per piece (since Nicole's v36 two, with no words anywhere; since v39, one set of dates: Make it,
Put it on my calendar), checked by request and on the real page in a HIDDEN Chrome.

    python3 tests/kit_steps_check.py [--port 8880] [--work <a folder to keep the run in>] [--no-chrome]

What it does, on a pretend Assistant with one pretend kit it makes itself in a throwaway folder (the words page
check's own: a few tiny pictures; nothing of a client's, nothing of the real ~/.studio, no drive):
  * her words, word for word: every word in kit.KIT_WORDS against her own pages/post-kit.html (handoff v20), when
    her handoff is on this computer (it is never in the repository; without it that one part says SKIP);
  * the top of the page: her lede, her buttons (Open the kit folder, Open the Photos folder, My posting calendar →)
    and the line under them;
  * step 2, Put it on my calendar, in every state: not made (a grey disabled button), made ("It's ready! ..."), and on
    the calendar ("Ready · on your calendar Wed, Nov 11", or Posted); a kit with no carousel, a one-slide carousel;
  * a piece whose only caption is the one they typed themselves: the button the page shows adds it;
  * a second shoot whose folder name shortens to the same queue name: never shown, or changed, as the first one's;
  * the Stories card: no words box, no queue step;
  * NO link inside a link (the bug Nicole caught): every page served, in every state, is read tag by tag;
  * who may press: the queue's two requests from another page's Origin or another host are refused and change
    nothing; a folder the kit doesn't name is never opened;
  * one way to write a caption: no hashtags and no short caption anywhere on the page or in `kit.py facts`,
    `kit.py words` and `kit.py voice --hashtags` refused with nothing written, and an older kit's words.json and
    captions file left on the disk byte for byte, never shown;
  * that a shoot's name with <, &, quotes, an accent and an emoji only ever shows as text;
  * the page itself (when there is a Chrome): the cards whole, a press on a disabled button or anywhere in step 2 never
    opening the card's page, the "Put it on your calendar?" pop-up (the first free day picked, Not now changing
    nothing, Escape, a day with a post never a button), the step changing in place with nothing else moving, the
    folder buttons, a phone's width with six slides, no error, nothing asked of the internet.

No folder is ever opened (the page's folder requests are answered inside the page) and CapCut is never started.
The page server and the hidden Chrome are this test's own and are stopped at the end. Every line says PASS, FAIL
or SKIP; exit 1 only when something FAILED. Python 3.9, standard library only, a Mac or a PC.
"""
import argparse
import hashlib
import html
import json
import os
import re
import shutil
import sys
import tempfile
import time
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPTS = ROOT / "plugins" / "the-engine" / "skills" / "studio-manager" / "scripts"
sys.path.insert(0, str(HERE))
import chrome_drive  # noqa: E402
from chrome_drive import case, group  # noqa: E402
import words_page_check as wpc  # noqa: E402  (its pretend Assistant: one kit, the page server, words.py from the chat)
sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/nicole_nov22.py
import nicole_nov22  # noqa: E402  Nicole, Nov 22: everything is the Assistant

KIT, SHORT, PROJECT, HOOKS, WINDOWS = wpc.KIT, wpc.SHORT, wpc.PROJECT, wpc.HOOKS, wpc.WINDOWS
KQ = quote(KIT, safe="")
JSQ = quote(KIT, safe="!~*'()")              # as the page's own encodeURIComponent writes it
PAGE = "/content/%s/Post%%20kit.html" % KQ
LEDE = ("Everything you need to post this shoot, in one place. Make your reel, carousel or stories, then put it "
        "on your posting calendar. Nothing gets posted for you.")   # v39 (her v36, section 4: no words to write)
LOCK_TAIL = " first. Then put it on your calendar to give it a day."
READY = "It's ready! Put it on your calendar to give it a day."
PUT = "Put it on my calendar"
READY_NOCAP = "Add it to your posting queue so you can see it in your feed and give it a date. Its caption can come later, or not at all."
RHYTHMS = ["Every day", "Every other day", "3 a week", "Twice a week", "Once a week"]
OLD_WORDS = {"hooks": ["An older hook"], "caption": "An older caption", "short": "Old short one", "stories": ["An old story line"],
             "hashtags": "#oldtag #beachfamily", "leaned_on": "what you said"}
OLD_TEXT = "HOOKS\n\n1. An older hook\n\nCAPTION\n\nAn older caption\n\nHASHTAGS\n\n#oldtag #beachfamily\n"

# every request the page makes to open a folder is answered inside the page: no folder is ever opened
PAGE_HOOKS = r"""
(function(){
  var real = window.fetch;
  window.fetch = function(u, o){
    if (String(u).indexOf('/open') === 0) {
      try { var a = JSON.parse(sessionStorage.getItem('__opens') || '[]'); a.push(String(u)); sessionStorage.setItem('__opens', JSON.stringify(a)); } catch (e) {}
      return Promise.resolve(new Response(JSON.stringify({ok: true, words: 'Opened the folder in Finder.'}), {status: 200, headers: {'Content-Type': 'application/json'}}));
    }
    return real.apply(this, arguments);
  };
})();
"""


# a phone's width, measured against the page's own width (window.innerWidth grows with a page that overflows, so
# it can never show a sideways scroll): the page's width, how wide its contents are, and everything inside a card
# whose right edge passes the card's own
WIDE_JS = """(function(){
  var d = document.documentElement, out = [];
  document.querySelectorAll('a.piece').forEach(function(card){
    var edge = card.getBoundingClientRect().right + 0.5;
    card.querySelectorAll('.top, .cta, .sub, .strip, .w, .qbtn, .qchips, [data-box]').forEach(function(n){
      if (n.getBoundingClientRect().right > edge) out.push(card.dataset.piece + ' ' + (n.className || n.tagName));
    });
  });
  return {page: d.clientWidth, scroll: d.scrollWidth, out: out};
})()"""


def skip(line):
    print("SKIP  " + line, flush=True)


def her_page():
    """Her post kit page, the newest on this computer (v20 has the three steps; v24 adds the design preview's lines)."""
    for base in (ROOT, Path("/Users/dustindamron/Projects/hf-tools")):
        for h in sorted((base / "reference-private").glob("nicole-handoff-v2[0-9]-*"), reverse=True):
            f = h / "Carousel designer and reel picker" / "pages" / "post-kit.html"
            if f.is_file() and "Add to my queue" in f.read_text(encoding="utf-8"):
                return f
    return None


def her_v39_kit():
    """Her v39 kit.py (Dec 7): Put it on my calendar, the calendar's stage words. Read as text only, never run."""
    for base in (ROOT, Path("/Users/dustindamron/Projects/hf-tools")):
        for h in sorted((base / "reference-private").glob("nicole-handoff-v39-*"), reverse=True):
            for f in h.rglob("Changed files*/skills/studio-manager/scripts/kit.py"):
                return f
    return None


def her_v36_kit():
    """Her v36 practice copy of kit.py (Dec 1): the new lede, the Reels card's line and + Add photos and videos.
    Read as text only, never run."""
    for base in (ROOT, Path("/Users/dustindamron/Projects/hf-tools")):
        for h in sorted((base / "reference-private").glob("nicole-handoff-v36-*"), reverse=True):
            for f in h.rglob("Changed files*/skills/studio-manager/scripts/kit.py"):
                return f
    return None


# ---------- reading a page tag by tag ----------

VOID = {"img", "meta", "br", "hr", "input", "link", "source", "wbr", "area", "base", "col", "embed", "track"}


class Node:
    def __init__(self, tag, attrs, parent):
        self.tag, self.attrs, self.parent, self.kids, self.bits = tag, dict(attrs), parent, [], []

    def text(self):
        return re.sub(r"\s+", " ", "".join(b if isinstance(b, str) else b.text() for b in self.bits)).strip()

    def all(self):
        for k in self.kids:
            yield k
            for x in k.all():
                yield x

    def find(self, tag=None, **attrs):
        """Every node below this one with that tag and those attributes: class_ means "has that class"; any other
        name is the attribute itself, with _ for - (data_box is data-box)."""
        def fits(n):
            if tag is not None and n.tag != tag:
                return False
            for k, v in attrs.items():
                if k == "class_":
                    if v not in (n.attrs.get("class") or "").split():
                        return False
                elif n.attrs.get(k.replace("_", "-")) != v:
                    return False
            return True
        return [n for n in self.all() if fits(n)]

    def up(self, tag):
        n = self.parent
        while n is not None and n.tag != tag:
            n = n.parent
        return n


class Tree(HTMLParser):
    def __init__(self, text):
        HTMLParser.__init__(self, convert_charrefs=True)
        self.root = Node("#root", [], None)
        self.at = self.root
        self.nested = []                       # every <a> opened while another <a> was still open
        self.feed(text)
        self.close()

    def handle_starttag(self, tag, attrs):
        if tag == "a" and (self.at.tag == "a" or self.at.up("a") is not None):
            self.nested.append(dict(attrs))
        n = Node(tag, attrs, self.at)
        self.at.kids.append(n)
        self.at.bits.append(n)
        if tag not in VOID:
            self.at = n

    def handle_endtag(self, tag):
        n = self.at
        while n is not None and n.tag != tag:
            n = n.parent
        if n is not None and n.parent is not None:
            self.at = n.parent

    def handle_data(self, data):
        if self.at.tag not in ("script", "style"):
            self.at.bits.append(data)


class Kit:
    """One served kit page, read."""

    def __init__(self, s, headers=None):
        self.code, _, raw = s.http("GET", PAGE, headers=headers)
        self.raw = raw.decode("utf-8", "replace")
        self.tree = Tree(self.raw)
        self.root = self.tree.root

    def card(self, piece):
        got = self.root.find("a", data_piece=piece)
        return got[0] if got else None

    def box(self, name):
        got = self.root.find(data_box=name)
        return got[0] if got else None

    def words(self, piece):
        """(the step's label, the state line, the link's words, where it goes)."""
        b = self.box("words-" + piece)
        if b is None:
            return None
        return (b.find(class_="stepk")[0].text(), (b.find("p") or [None])[0].text(), b.find(class_="wl")[0].text(), b.attrs.get("data-href"))

    def queue(self, piece):
        """(the line, the button's words, is it disabled, its classes, the feed link's words or None, locked); on the
        calendar (v39), its row of words alone: ("Reels: Ready · on your calendar Wed, Nov 11", None, ...)."""
        b = self.box("queue-" + piece)
        if b is None:
            return None
        if b.find("ul", class_="qreels"):
            return (b.find("ul", class_="qreels")[0].text(), None, None, None, None, False)
        btn = b.find("button")[0]
        link = b.find(class_="qlink")
        return (b.find("p", class_="ws")[0].text(), btn.text(), "disabled" in btn.attrs, btn.attrs.get("class"),
                link[0].text() if link else None, "locked" in (b.attrs.get("class") or "").split())


def anchors_ok(k):
    """No <a> inside an <a>, and inside a card nothing that is an <a> at all."""
    inside = [n for p in ("reel", "carousel", "stories") for n in ((k.card(p).find("a")) if k.card(p) else [])]
    return k.code == 200 and not k.tree.nested and not inside and len(k.root.find("a", class_="piece")) == 3


SEEN = []


def look(s, what):
    """The page now; every look is also a look for a link inside a link."""
    k = Kit(s)
    SEEN.append((what, anchors_ok(k)))
    return k


def kit_module(s):
    os.environ["STUDIO_HOME"] = str(s.studio)
    sys.path.insert(0, str(SCRIPTS))
    import importlib
    return importlib.import_module("kit")


def digest(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def set_status(s, piece, status, **more):
    p = s.posting()
    for y in p["pieces"]:
        if y["id"].endswith("-" + piece):
            y["status"] = status
            for a, b in more.items():
                y[a] = b
                if b is None:
                    y.pop(a)
    s.write_posting(p)


# ---------- 1. her words ----------

def check_words(k):
    case("the lede is hers, word for word (v39's; v36 section 4: no words to write)", k.KIT_WORDS["lede"] == LEDE)
    f = her_page()
    f36 = her_v36_kit()
    if f is None:
        skip("her words against her own page: her handoff (reference-private) isn't on this computer")
    else:
        t = html.unescape(nicole_nov22.read(f)).replace("\\'", "'")   # Nicole, Nov 22: everything is the Assistant
        if f36 is not None:
            t += "\n" + re.sub(r'"\s*\n\s*"', "", f36.read_text(encoding="utf-8")).replace("\\'", "'")   # her v36 kit.py: the lede, reel_sub, add_photos (a line split over two quoted pieces joined)
        else:
            skip("her v36 practice copy of kit.py isn't on this computer: its three lines are checked against our own")
            t += "\n" + "\n".join(k.KIT_WORDS[x] for x in ("lede", "reel_sub", "add_photos"))
        f39 = her_v39_kit()
        if f39 is not None:
            t += "\n" + re.sub(r'"\s*\n\s*"', "", f39.read_text(encoding="utf-8")).replace("\\'", "'")     # v39: step 2 is the calendar's
        else:
            skip("her v39 kit.py isn't on this computer: the calendar's words are checked against our own")
            t += "\n" + "\n".join(str(v) for v in k.KIT_WORDS.values())
        bad = []
        for key, v in k.KIT_WORDS.items():
            if isinstance(v, dict):         # v39: the calendar's stage words
                bad += [(key, x) for x in v.values() if x not in t]
                continue
            if key.startswith("preview_") and "design_preview" not in t:
                continue            # the design preview's two lines are hers from v24 on (tests/kit_cards_check.py has them)
            for frag in re.split(r"\{\w+\}", v):
                if frag.strip() and frag not in t:
                    bad.append((key, frag))
        case("every word in kit.KIT_WORDS (%d) is in her pages/post-kit.html, word for word" % len(k.KIT_WORDS), not bad, bad[:5])
        case("her five rhythm chips, as she wrote them, are the words page's own list", all(("'" + r + "'") in t for r in RHYTHMS))
        case("her page has no <a> in the queue box either (her fix: a span with role=link)", '<span class="qlink" role="link"' in t)
    case("ours and hers say the same day: 'Wed, Nov 11'", k.nice_day("2026-11-11") == "Wed, Nov 11" and k.nice_day("2026-11-03") == "Tue, Nov 3"
         and k.nice_day("") == "" and k.nice_day(None) == "", k.nice_day("2026-11-11"))
    import words_page
    case("the chips the kit page shows are the words page's five", list(words_page.RHYTHMS) == RHYTHMS)
    src = (SCRIPTS / "kit.py").read_text(encoding="utf-8")
    case("the kit page has no queue logic of its own: it asks the words page's two routes", "/words-queue" in src and "/words-rhythm" in src
         and "add_for_kit" not in src and "set_status" not in src and "parse_interval" not in src)


# ---------- 2. every state, by request ----------

def check_states(s, k):
    # an older kit: the flat words file and the captions file an earlier version wrote, with hashtags in them
    old_words, old_text = s.kit / ".kit" / "words.json", s.kit / ".kit" / "Captions and hooks.txt"
    old_words.write_text(json.dumps(OLD_WORDS), encoding="utf-8")
    old_text.write_text(OLD_TEXT, encoding="utf-8")
    was = (digest(old_words), digest(old_text))

    p = look(s, "nothing made")
    case("the page answers, as HTML, with today's mark", p.code == 200 and p.raw.startswith("<!doctype html>") and k.PAGE_MARK in p.raw, p.code)
    case("her new lede under the shoot's name", p.root.find("p", class_="lede")[0].text() == LEDE)
    top = p.root.find("p", class_="folders")[0]
    btns = [(b.text(), b.attrs.get("data-sub")) for b in top.find("button")]
    link = top.find("a")
    # (+ Add photos is ours, since the review of version 12: the box that adds photos, on this kit's own page)
    case("her three buttons: Open the kit folder, Open the Photos folder, My posting calendar →, and her v36 + Add photos and videos before the link",
         btns == [("Open the kit folder", ""), ("Open the Photos folder", "Photos"), ("+ Add photos and videos", None)] and len(link) == 1
         and top.find("button")[2].attrs.get("id") == "kitAdd"
         and link[0].text() == "My posting calendar →" and link[0].attrs.get("href") == "/calendar", (btns, [a.attrs for a in link]))
    case("...and the line under them that says what happened", [n.attrs.get("id") for n in p.root.find("p", class_="went") if n.parent.tag == "header"] == ["folderWent"])
    for piece in ("reel", "carousel"):
        c = p.card(piece)
        steps = [(n.find(class_="stepno")[0].text(), n.text()) for n in c.find(class_="stepk")]
        case("the %s card: two numbered steps since v36 (section 4: no Your words), 1 Make it, 2 Put it on my calendar (v39)" % piece,
             steps == [("1", "1Make it"), ("2", "2" + PUT)], steps)
        case("...and no words box, no Write my words, no words page anywhere on the %s card" % piece,
             p.words(piece) is None and "Write my words" not in c.text() and "Your words" not in c.text() and "/words.html" not in p.raw, c.text()[:200])
    st = p.card("stories")
    case("the Stories card is as it was: no steps, no words box, no queue step",
         st is not None and not st.find(class_="stepk") and not st.find(class_="w") and not st.find("button") and "Make my stories →" in st.text())
    low = html.unescape(p.raw).lower()
    case("v36 section 4: no caption, hook or 'your words' anywhere on the page", "caption" not in low and "hook" not in low and "your words" not in low)

    q = p.queue("reel")
    case("step 2, a reel never made: 'Make your reel first. ...', locked, a grey disabled Put it on my calendar",
         q == ("Make your reel" + LOCK_TAIL, PUT, True, "qbtn", None, True), q)
    q = p.queue("carousel")
    case("step 2, no carousel: 'Make your carousel first. ...', locked",
         q == ("Make your carousel" + LOCK_TAIL, PUT, True, "qbtn", None, True), q)
    code, j, _ = s.http("POST", "/words-queue", {"kit": KIT, "piece": "reel"})
    case("...and a piece that is not made is refused by the Assistant too, whatever the page shows", code == 409 and not s.posting(), (code, j))
    case("no carousel: 'No slides yet.' and 'Not made yet'; no reel: 'Not made yet' and no Open in CapCut",
         "No slides yet." in p.card("carousel").text() and "Not made yet" in p.card("carousel").text()
         and "Not made yet" in p.card("reel").text() and not p.root.find(id="capcut"))

    # they answered in the chat, nothing written yet
    s.words("answer", "reel", {"about": "A mommy & me morning in Laguna."})
    s.words("answer", "carousel", {"about": "Hannah's baby boy was just turning one."})
    p = look(s, "answered")
    case("told in the chat (an older record's answers): the page is unchanged, nothing of it shows (v36)",
         p.words("reel") is None and p.words("carousel") is None and "Laguna" not in p.raw and "told me about it" not in p.raw, p.raw.count("Laguna"))

    # the caption and hooks are written; the reel is still not made
    s.words("draft", "reel", {"caption": "MINI SESSIONS are coming to Laguna Beach on December 4th!!!", "hooks": HOOKS})
    p = look(s, "written, not made")
    case("a caption in an older record, the reel not made: 'Make your reel first. ...', still locked, and no 'Caption ready' (v36)",
         p.queue("reel") == ("Make your reel" + LOCK_TAIL, PUT, True, "qbtn", None, True) and "Caption ready" not in p.raw, p.queue("reel"))
    s.save("reel", picked=[2])
    p = look(s, "a hook picked")
    # v38: the ideas section's own script and its class 'ic-picked' (an idea picked for the calendar) are not the word "picked"
    no_ideas = re.sub(r"<script\b.*?</script>", "", p.raw, flags=re.S).replace("ic-picked", "")
    case("the words themselves are never on the kit page (an older record's caption and hooks stay in their file, unread by the page)",
         "MINI SESSIONS" not in p.raw and HOOKS[0] not in html.unescape(p.raw) and "picked" not in no_ideas)

    # made, but the caption taken away again
    s.reel_made()
    s.save("reel", caption="")
    p = look(s, "made, no caption")
    b = p.box("queue-reel")
    btn = b.find("button")[0]
    case("step 2, made with no caption anywhere (v36: there are no captions): 'It's ready! Put it on your calendar ...' "
         "with a live Put it on my calendar that never asks about one",
         b.find("p", class_="ws")[0].text() == READY and btn.text() == PUT and "disabled" not in btn.attrs
         and btn.attrs.get("data-put") == "reel" and btn.attrs.get("data-reel") == "v1" and "data-nocap" not in btn.attrs and "locked" not in b.attrs["class"]
         and READY_NOCAP not in html.unescape(p.raw) and "data-nocap" not in p.raw, b.text())
    case("...and showing that page added nothing", not s.posting())
    case("made: 'In CapCut: <project>' with Open in CapCut, a button", PROJECT in p.card("reel").text() and p.root.find("button", id="capcut")[0].text() == "Open in CapCut")

    # ready
    s.words("draft", "reel", {"caption": "MINI SESSIONS are coming to Laguna Beach on December 4th!!!", "hooks": HOOKS})
    p = look(s, "ready")
    b = p.box("queue-reel")
    btn = b.find("button")[0]
    case("step 2, made (a caption in an older record changes nothing): 'It's ready! Put it on your calendar ...' with a live Put it on my calendar",
         b.find("p", class_="ws")[0].text() == READY and btn.text() == PUT and "disabled" not in btn.attrs
         and btn.attrs.get("data-put") == "reel" and "data-nocap" not in btn.attrs and "locked" not in b.attrs["class"] and not b.find(class_="qlink"), b.text())
    case("no chips about how often they post on the kit page (v39: the calendar asks)", not p.root.find(class_="qchips"))
    case("showing the kit page put nothing in the posting queue", not s.posting())

    # who may press
    port = s.port
    for path, body in (("/words-queue", {"kit": KIT, "piece": "reel"}), ("/words-rhythm", {"text": "3 a week"})):
        c1 = s.http("POST", path, body, headers={"Origin": "http://evil.example"})[0]
        c2 = s.http("POST", path, body, headers={"Origin": "http://127.0.0.1:%d" % (port + 1)})[0]
        c3 = s.http("POST", path, body, headers={"Host": "evil.example:%d" % port})[0]
        c4 = s.http("POST", path, json.dumps(body).encode("utf-8"), headers={"Content-Type": "text/plain"})[0]
        case("POST %s from another page's Origin, another host, or not as JSON: refused" % path, (c1, c2, c3) == (403, 403, 403) and c4 == 415, (c1, c2, c3, c4))
    body = {"action": "put", "kit": KIT, "reel": "v1", "day": "2026-11-18"}
    got = (s.http("POST", "/ideas", body, headers={"Origin": "http://evil.example"})[0], s.http("POST", "/ideas", body, headers={"Host": "evil.example:%d" % port})[0],
           s.http("POST", "/ideas", json.dumps(body).encode("utf-8"), headers={"Content-Type": "text/plain"})[0])
    case("Put it on my calendar (POST /ideas put) from another page's Origin, another host, or not as JSON: refused", got == (403, 403, 415) and not (s.studio / "calendar.json").exists(), got)
    case("...and nothing was queued and no rhythm set by them", not s.posting())
    case("a GET can't add (the kit page's requests are POSTs)", s.http("GET", "/words-queue?kit=%s&piece=reel" % KQ)[0] in (404, 405, 501) and not s.posting())
    c1 = s.http("GET", PAGE, headers={"Host": "evil.example:%d" % port})[0]
    case("the kit page itself, asked for under another host's name: refused", c1 == 403, c1)
    for sub in ("..", "../..", ".kit", "Elsewhere", "Photos/.."):
        code, j, _ = s.http("GET", "/open?kit=%s&sub=%s" % (KQ, quote(sub, safe="")))
        case("a folder the kit doesn't name (%r) is never opened" % sub, j is not None and j.get("ok") is False, (code, j))

    # added before any rhythm is set (the page asks the rhythm first; the Assistant copes either way)
    code, j, _ = s.http("POST", "/words-queue", {"kit": KIT, "piece": "reel"}, headers={"Origin": "http://127.0.0.1:%d" % port, "Sec-Fetch-Site": "same-origin"})
    p = look(s, "added, no date")
    case("in the queue with no day (no rhythm set): the page still offers Put it on my calendar (v39: the calendar gives the day)",
         code == 200 and p.queue("reel")[:3] == (READY, PUT, False), (code, p.queue("reel")))
    code, j, _ = s.http("POST", "/words-rhythm", {"text": "3 a week"})
    p = look(s, "added, dated")
    case("with a day: 'Ready · on your calendar Wed, Nov 11', and no button", code == 200 and p.queue("reel")[:2] == ("Reels: Ready · on your calendar Wed, Nov 11", None)
         and not p.box("queue-reel").find("button"), p.queue("reel"))
    x = s.queue_piece("reel") or {}
    case("decision 7: the piece is ready to post in the queue, with its date", x.get("status") == "green" and x.get("date") == "2026-11-11", x)

    # in progress in the queue (made, added by the kit) is on no day: the button still shows
    set_status(s, "reel", "yellow")
    p = look(s, "in progress")
    case("a piece the queue holds as in progress still shows 'It's ready!' and Put it on my calendar", p.queue("reel")[:3] == (READY, PUT, False), p.queue("reel"))
    set_status(s, "reel", "posted", posted_at="2026-11-09T10:00:00")
    p = look(s, "posted")
    case("posted: 'Posted · on your calendar Mon, Nov 9', and no button", p.queue("reel")[:2] == ("Reels: Posted · on your calendar Mon, Nov 9", None), p.queue("reel"))
    set_status(s, "reel", "green", posted_at=None)

    # their own caption, no draft: a caption all the same (hers)
    s.save("carousel", own="Hannah's boy turned one. We went to the beach.")
    p = look(s, "own caption")
    case("their own typed caption in an older record: nothing of it on the page (v36)", p.words("carousel") is None and "Caption ready" not in p.raw and "Hannah's boy" not in html.unescape(p.raw))
    case("...the carousel isn't made: 'Make your carousel first. ...'", p.queue("carousel")[0] == "Make your carousel" + LOCK_TAIL and p.queue("carousel")[5], p.queue("carousel"))

    # a one-slide carousel is a single post, and its words are the carousel's (decision 6)
    car = s.kit / "Carousel"
    car.mkdir(exist_ok=True)
    one = "Beach carousel 1 - slide 01.jpg"
    (car / one).write_bytes(wpc.TINY)
    rec = s.kit_rec()
    rec["carousel_set"] = {"kind": "laid-out", "base": "Beach carousel 1", "files": [one], "saved": "2026-11-09T10:00:00"}
    rec["laid_out"] = [dict(rec["carousel_set"])]
    s.write_kit(rec)
    # made, and the only caption is the one they typed themselves: the button the page shows must work
    p = look(s, "own caption, made")
    kept = s.posting()
    code, j, _ = s.http("POST", "/words-queue", {"kit": KIT, "piece": "carousel"})
    x = s.queue_piece("carousel") or {}
    p2 = look(s, "own caption, added")
    case("a made piece (whatever an older record's caption): the page says it's ready, and it goes in the queue and on its day (never 'write its caption')",
         p.queue("carousel")[:3] == (READY, PUT, False) and code == 200 and x.get("status") == "green"
         and "Ready · on your calendar Fri, Nov 13" in p2.queue("carousel")[0], (p.queue("carousel"), code, j, p2.queue("carousel")))
    s.write_posting(kept)                     # as it was, for what follows
    s.words("draft", "carousel", {"caption": "Hannah's baby boy was just turning one..."})
    p = look(s, "one slide")
    case("a one-slide carousel: '1 slide saved in the Carousel folder', no words box (v36), and it is ready",
         "1 slide saved in the Carousel folder" in p.card("carousel").text() and p.words("carousel") is None
         and p.queue("carousel")[:3] == (READY, PUT, False), p.queue("carousel"))
    code, j, _ = s.http("POST", "/words-queue", {"kit": KIT, "piece": "carousel"})
    p = look(s, "one slide, added")
    x = s.queue_piece("carousel") or {}
    case("...added: the queue holds it as a single post, ready, dated after the reel; the page says so",
         code == 200 and x.get("kind") == "single" and x.get("status") == "green" and "Ready · on your calendar Fri, Nov 13" in p.queue("carousel")[0], (x, p.queue("carousel")))

    # another shoot whose folder name comes out the same once the queue shortens it: never this one's pieces
    twin = KIT[:10] + "-" + KIT[11:]         # "2026-09-23-Zoë ...": a dash where the space was
    shutil.copytree(str(s.kit), str(s.kit.parent / twin))
    try:
        before = json.dumps(s.posting(), sort_keys=True)
        tq = quote(twin, safe="")
        code_t, _, raw_t = s.http("GET", "/content/%s/Post%%20kit.html" % tq)
        tw = Tree(raw_t.decode("utf-8", "replace")).root
        tb = {pc: tw.find(data_box="queue-" + pc)[0] for pc in ("reel", "carousel")} if code_t == 200 and tw.find(data_box="queue-reel") else {}
        lines = {pc: (b.find("p", class_="ws")[0].text(), b.find("button")[0].text()) for pc, b in tb.items()}
        case("a second shoot whose folder name shortens to the same one ('%s'): its page never shows the first shoot's day" % twin[:12],
             lines == {"reel": (READY, PUT), "carousel": (READY, PUT)}, (code_t, lines))
        code_a, j_a, _ = s.http("POST", "/words-queue", {"kit": twin, "piece": "reel"})
        first = json.loads(before).get("pieces", [])
        now_p = s.posting().get("pieces", [])
        mine = [x for x in now_p if re.split(r"[\\/]", str(x.get("kit") or ""))[-1] == twin]
        case("...and adding it works (stage 3: a name of its own in the queue), with the first shoot's pieces left exactly as they were",
             code_a == 200 and (j_a or {}).get("ok") and json.dumps(now_p[:len(first)], sort_keys=True) == json.dumps(first, sort_keys=True)
             and len(mine) == 2 and not {x["id"] for x in mine} & {x["id"] for x in first}
             and any(x["id"].endswith("-reel") and x["status"] == "green" for x in mine), (code_a, j_a, [x["id"] for x in now_p]))
        s.write_posting(json.loads(before))       # as it was, for what follows
    finally:
        shutil.rmtree(str(s.kit.parent / twin), ignore_errors=True)

    # the Assistant's own files beside it never show, and nothing of the old way is on the page
    low = html.unescape(p.raw).lower()
    case("no hashtags and no short caption anywhere on the page", "hashtag" not in low and "short caption" not in low and "#oldtag" not in low
         and "old short one" not in low and "an older caption" not in low and "an older hook" not in low and "story line" not in low and "written from" not in low)
    case("no Copy buttons, no word boxes of the old page, and no words box of v20 to v35 (v36)", "class='copy'" not in p.raw and "class='w hook'" not in p.raw
         and "data-box='words-" not in p.raw and "/words.html" not in p.raw)
    case("no path in the page, nothing from the internet, no serif",
         str(s.work) not in p.raw and ".kit/" not in p.raw and "kit.json" not in p.raw and not re.search(r"https?://|googleapis|Fraunces|--display", p.raw))
    if not WINDOWS:
        case("the shoot's name is never in the page as HTML", "<b>& the" not in p.raw and "<b>&amp; the" not in p.raw
             and all(b.up("h1") is None and not b.text().startswith("& the") for b in p.root.find("b")) and p.root.find("h1")[0].text() == SHORT + ".")
    code, _, raw = s.http("GET", "/content/%s/Captions%%20and%%20hooks.txt" % KQ)
    case("the older captions file is no longer handed out by the page server", code == 404 and b"#oldtag" not in raw, code)

    # the old way to write a caption is closed, and what it left is left
    f = s.work / "old-way.json"
    f.write_text(json.dumps({"hooks": ["A new hook"], "caption": "A new caption", "hashtags": "#new"}), encoding="utf-8")
    code, out = s.cmd("kit.py", "words", KIT, "--file", str(f))
    case("kit.py words: refused in plain words that point to the words page and words.py, nothing saved",
         code == 2 and out.startswith("STOP:") and "words.py" in out and "words page" in out and "Nothing was saved" in out and "Traceback" not in out, (code, out[-300:]))
    code, out = s.cmd("kit.py", "voice", "--hashtags", "#beach")
    case("kit.py voice --hashtags: no such thing any more, nothing kept", code == 2 and "hashtags" not in json.dumps(json.loads((s.studio / "studio.json").read_text(encoding="utf-8"))), (code, out[-200:]))
    sf = json.loads((s.studio / "studio.json").read_text(encoding="utf-8"))
    sf["voice"] = {"samples": ["A caption they posted."], "hashtags": "#fromlastyear"}
    (s.studio / "studio.json").write_text(json.dumps(sf), encoding="utf-8")
    code, out = s.cmd("kit.py", "facts", KIT)
    try:
        facts = json.loads(out)
    except ValueError:
        facts = {}
    case("kit.py facts: no hashtags (the ones an earlier version kept stay in the Studio File, unread), the words are the words page's",
         code == 0 and "hashtag" not in out.lower() and facts.get("voice") == {"samples": ["A caption they posted."]}
         and facts.get("words", {}).get("reel", {}).get("caption") is True and "existing_words" not in facts
         and json.loads((s.studio / "studio.json").read_text(encoding="utf-8"))["voice"]["hashtags"] == "#fromlastyear", (code, out[-300:]))
    code, out = s.cmd("kit.py", "show", KIT)
    case("kit.py show still runs (an older record's words line is the chat's, not the page's)", code == 0 and "Traceback" not in out, out[-300:])
    code, out = s.cmd("kit.py", "page", KIT)
    saved = s.kit / ".kit" / "Post kit.html"
    case("kit.py page: the saved copy is today's page too (the steps, no old words, no words box)", code == 0 and saved.is_file() and k.PAGE_MARK in saved.read_text(encoding="utf-8")
         and "#oldtag" not in saved.read_text(encoding="utf-8") and "data-box='queue-reel'" in saved.read_text(encoding="utf-8")
         and "data-box='words-" not in saved.read_text(encoding="utf-8"), (code, out[-200:]))
    case("the older kit's words.json and captions file are still on the disk, byte for byte", (digest(old_words), digest(old_text)) == was)
    case("the kit's record of the words page was never touched by the kit page", s.piece("reel").get("caption", "").startswith("MINI SESSIONS"))

    bad = [w for w, ok in SEEN if not ok]
    case("NO link inside a link, and no <a> at all inside a card, in every one of the %d states above" % len(SEEN), len(SEEN) >= 12 and not bad, bad)
    broken = "<a class='piece' href='/x'><div><a href='/posting.html'>See it in my feed</a></div></a>"
    case("(the check itself sees her bug: a link inside a card is caught)", Tree(broken).nested == [{"href": "/posting.html"}])


# ---------- 3. the page in a hidden Chrome ----------

def check_browser(c, s):
    s.reel_made()                             # (the carousel is made further down: until then its queue box is locked)
    s.words("draft", "reel", {"caption": "MINI SESSIONS are coming to Laguna Beach on December 4th!!!", "hooks": HOOKS})
    c.init_script(PAGE_HOOKS)
    url = s.url(PAGE)
    here = "location.pathname.indexOf('/content/') === 0"
    c.open(url)
    c.wait_for("document.body.classList.contains('live') && document.querySelectorAll('a.piece').length === 3", 10)
    case("in a browser: three cards, each whole (its steps inside it), and no link inside a link",
         c.js("document.querySelectorAll('#pieces > a.piece').length === 3 && document.querySelectorAll('#pieces > *').length === 3"
              " && document.querySelectorAll('a a').length === 0"
              " && ['reel','carousel'].every(function(p){var a=document.querySelector('a.piece[data-piece='+p+']');"
              "return !document.querySelector('[data-box=words-'+p+']') && a.contains(document.querySelector('[data-box=queue-'+p+']'))})") is True)
    case("in a browser: her lede, and the shoot's name only as text", c.text(".lede") == LEDE and c.text("h1") == SHORT + "."
         and c.js("document.querySelectorAll('h1 b').length === 0 && window.pwned === undefined") is True, c.text("h1"))
    steps = c.js("Array.from(document.querySelectorAll('.bar nav.crumbs > *')).map(function(n){ return [n.tagName, n.textContent, n.getAttribute('href'), n.getAttribute('aria-current')]; })")
    case("in a browser: her v27 path at the top, Home › %s post kit, in the bar (its one link is Home); the Back to home pill kept, hidden" % SHORT,
         steps == [["A", "Home", "/home", None], ["SPAN", "›", None, None], ["SPAN", SHORT + " post kit", None, "page"]]
         and c.js("getComputedStyle(document.querySelector('.bar .homelink')).display") == "none" and c.count(".bar a") == 2
         and c.js("document.querySelectorAll('a.piece nav, a.piece .crumbs').length") == 0, steps)
    nums = c.js("Array.from(document.querySelectorAll('a.piece')).map(function(a){return Array.from(a.querySelectorAll('.stepno')).map(function(n){return n.textContent}).join('')})")
    case("in a browser: 1 2 on the Reel and Carousel cards (v36), none on Stories", nums == ["12", "12", ""], nums)
    case("in a browser: two columns, the queue box beside the photos",
         c.rect("[data-box=queue-reel]")["x"] > c.rect("[data-piece=reel] .strip")["x"] + 100)

    # the folder buttons at the top
    c.click("button.go[data-sub='Photos']")
    c.wait_for("JSON.parse(sessionStorage.getItem('__opens') || '[]').length === 1 && document.getElementById('folderWent').textContent.indexOf('Opened') === 0", 5)
    c.click(".folders button.go[data-sub='']")
    c.wait_for("JSON.parse(sessionStorage.getItem('__opens') || '[]').length === 2 && document.getElementById('folderWent').textContent.indexOf('Opened') === 0", 5)
    case("Open the Photos folder and Open the kit folder ask the Assistant for exactly those, and the line under them says the answer",
         json.loads(c.js("sessionStorage.getItem('__opens')")) == ["/open?kit=%s&sub=Photos" % JSQ, "/open?kit=%s&sub=" % JSQ]
         and c.text("#folderWent") == "Opened the folder in Finder." and c.js(here) is True, c.js("sessionStorage.getItem('__opens')"))

    # the carousel is not made: its queue box is locked, and no press there opens the designer
    case("in a browser: the carousel's Put it on my calendar is grey and disabled until it is made", c.js("document.querySelector('[data-box=queue-carousel] .qbtn').disabled") is True
         and c.text("[data-box=queue-carousel] .ws") == "Make your carousel" + LOCK_TAIL)
    c.click("[data-box=queue-carousel] .qbtn", check=False)
    c.click("[data-box=queue-carousel] .ws")
    c.click("[data-box=queue-carousel] .stepk")
    time.sleep(0.5)
    case("a press on the disabled button, or anywhere in a locked queue box, never opens the card's page", c.js(here) is True, c.js("location.href"))

    # the reel is ready: Put it on my calendar asks which day, in her pop-up
    c.js("window.__same = 1")
    spot = c.rect("[data-box=queue-reel] [data-put]")
    c.mouse_move(spot["cx"], spot["cy"])          # the card lifts a little under the pointer: measured with the pointer already on it
    time.sleep(0.5)
    before = {k: c.rect(k) for k in ("a.piece[data-piece=reel]", "[data-piece=reel] .strip", "[data-piece=reel] .status", "a.piece[data-piece=carousel] h2")}
    c.click("[data-box=queue-reel] [data-put]")
    c.wait_for("!!document.getElementById('pdGo') && !document.querySelector('.pdwrap').hidden", 10)
    case("Put it on my calendar: her pop-up, two weeks from the coming Monday, the first free day picked, and the card's page not opened",
         c.text("#pdH") == "Put it on your calendar?" and c.text("#pdGo") == "Put it on Mon, Nov 16" and c.count(".pdbox .mc") == 14
         and c.js("Array.from(document.querySelectorAll('.pdbox .mc.free.on')).map(function(b){ return b.dataset.k; })") == ["2026-11-16"] and c.js(here) is True,
         (c.text("#pdH"), c.text("#pdGo"), c.count(".pdbox .mc")))
    case("...and nothing is on the calendar yet", not (s.studio / "calendar.json").exists())
    c.click("#pdNo")
    time.sleep(0.4)
    case("Not now: nothing is on the calendar, the button is live again", not (s.studio / "calendar.json").exists() and c.js("document.querySelector('.pdwrap').hidden") is True
         and c.js("document.querySelector('[data-box=queue-reel] [data-put]').disabled") is False)
    c.click("[data-box=queue-reel] [data-put]")
    c.wait_for("!!document.getElementById('pdGo') && !document.querySelector('.pdwrap').hidden", 10)
    c.key("Escape")
    case("Escape closes it too, nothing on the calendar", c.js("document.querySelector('.pdwrap').hidden") is True and not (s.studio / "calendar.json").exists())
    c.click("[data-box=queue-reel] [data-put]")
    c.wait_for("!!document.getElementById('pdGo') && !document.querySelector('.pdwrap').hidden", 10)
    c.click(".pdbox .mc.free[data-k='2026-11-19']")
    case("another day tapped: the button names it", c.text("#pdGo") == "Put it on Thu, Nov 19", c.text("#pdGo"))
    c.click("#pdGo")
    try:
        c.wait_for("document.querySelector('[data-box=queue-reel]').textContent.indexOf('on your calendar Thu, Nov 19') >= 0", 10)
        done = True
    except chrome_drive.Timeout:
        done = False
    cal = json.loads((s.studio / "calendar.json").read_text(encoding="utf-8"))["posts"] if (s.studio / "calendar.json").exists() else []
    case("put on Thu, Nov 19: on the calendar, the step says 'Ready · on your calendar Thu, Nov 19' in place, and the card's page is NOT opened",
         done and [(x.get("reel"), x["date"]) for x in cal] == [("v1", "2026-11-19")] and "Ready" in c.text("[data-box=queue-reel] .sw")
         and c.count("[data-box=queue-reel] button") == 0 and c.js(here) is True, (cal, c.text("[data-box=queue-reel]")))
    c.mouse_move(spot["cx"], spot["cy"])          # (the pop-up's button had the pointer: back where it was measured, the card lifted)
    time.sleep(0.5)
    after = {k: c.rect(k) for k in before}
    same = all(abs(before[k][d] - after[k][d]) < 0.5 for k in ("[data-piece=reel] .strip", "[data-piece=reel] .status") for d in ("x", "y", "w", "h"))
    case("the page was drawn again without a reload and nothing jumped: the photos and the status line are where they were",
         c.js("window.__same") == 1 and same, [(k, d, before[k][d], after[k][d]) for k in before for d in ("x", "y", "w", "h") if abs(before[k][d] - after[k][d]) >= 0.5])
    case("the card is still whole after the change", c.js("document.querySelectorAll('#pieces > *').length === 3 && document.querySelectorAll('a a').length === 0"
                                                          " && document.querySelector('a.piece[data-piece=reel]').contains(document.querySelector('[data-box=queue-reel]'))") is True)
    c.click("[data-box=queue-reel] li")
    time.sleep(0.4)
    case("a press on the step's words does nothing", c.js(here) is True)

    # the second piece: the day the reel has is no button
    s.slides_made(3)
    c.open(url)
    c.wait_for("!!document.querySelector('[data-box=queue-carousel] [data-put]')", 10)
    stories_y = c.rect("a.piece[data-piece=stories]")["y"]
    c.click("[data-box=queue-carousel] [data-put]")
    c.wait_for("!!document.getElementById('pdGo') && !document.querySelector('.pdwrap').hidden", 10)
    case("the carousel's pop-up: the reel's day shows its post and is no button",
         c.count(".pdbox .mc.free[data-k='2026-11-19']") == 0 and c.count(".pdbox .mc.taken") == 1, c.text(".pdbox"))
    c.click("#pdGo")
    try:
        c.wait_for("document.querySelector('[data-box=queue-carousel]').textContent.indexOf('on your calendar Mon, Nov 16') >= 0", 10)
        done = True
    except chrome_drive.Timeout:
        done = False
    case("put on: the step says its day, the designer not opened, the Stories card has not moved",
         done and c.js(here) is True and abs(c.rect("a.piece[data-piece=stories]")["y"] - stories_y) < 30, (c.text("[data-box=queue-carousel]"), stories_y, c.rect("a.piece[data-piece=stories]")["y"]))

    # (v36: there is no words box and no words page link anywhere on the page)
    case("in a browser: no words box and no words page link on the page (v36)", c.count("[data-box^=words-]") == 0 and c.count("[data-href*='words.html']") == 0
         and c.js("document.documentElement.outerHTML.indexOf('/words.html')") == -1)
    c.click("#queueLink")
    try:
        c.wait_for("location.pathname === '/calendar'", 10)
        went = True
    except chrome_drive.Timeout:
        went = False
    case("'My posting calendar →' at the top opens it", went, c.js("location.href"))

    # the card itself still opens its page
    c.open(url)
    c.wait_for("document.querySelectorAll('a.piece').length === 3", 10)
    c.click("[data-piece=carousel] h2")
    try:
        c.wait_for("location.pathname === '/design.html'", 15)
        went = True
    except chrome_drive.Timeout:
        went = False
    case("a press on the Make it half of the Carousel card still opens the designer", went, c.js("location.href"))

    # a phone's width
    s.slides_made(6)                          # six slides: a no-wrap row of pictures wider than a phone
    c.phone(390, 844)
    try:
        c.open(url)
        c.wait_for("document.querySelectorAll('a.piece').length === 3", 10)
        wide = c.js(WIDE_JS)
        case("at a phone's width: one column (the steps under the photos), no sideways scroll, nothing hanging out of a card (six slides)",
             wide == {"page": 390, "scroll": 390, "out": []} and c.count("[data-piece=carousel] .strip img") >= 6
             and c.rect("[data-box=queue-reel]")["y"] > c.rect("[data-piece=reel] .status")["y"], wide)
    finally:
        c.desktop()
    c.open(url)
    c.wait_for("document.querySelectorAll('a.piece').length === 3", 10)
    outside = [u for u in c.outside_requests() if not u.startswith(("data:", "blob:", "about:", "chrome"))]
    case("nothing was asked of the internet by the kit page", not outside, outside[:3])
    case("no error on the page", c.page_errors() == [], c.page_errors()[:3])


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--work", help="a folder for this run, kept afterwards (default: a throwaway folder, removed at the end)")
    ap.add_argument("--port", type=int, default=8880)
    ap.add_argument("--no-chrome", action="store_true", help="the page by request only")
    a = ap.parse_args()
    if any(p in chrome_drive.NEVER_PORTS for p in range(a.port, a.port + 10)):
        print("STOP: that port is one a person's own page server uses")
        return 2
    keep = bool(a.work)
    work = Path(a.work).resolve() / time.strftime("run-%H%M%S") if a.work else Path(tempfile.mkdtemp(prefix="kit-steps-check-")).resolve()
    work.mkdir(parents=True, exist_ok=True)
    s = wpc.Setup(work / "by request", a.port)
    s.make()
    k = kit_module(s)
    try:
        group("her words", check_words, k)
        s.start()
        case("the page server is this test's own (port %d)" % s.port, a.port <= s.port < a.port + 10)
        group("every state, by request", check_states, s, k)
        s.stop()
        if a.no_chrome or not chrome_drive.find_chrome():
            skip("the page in a browser: " + ("not asked for" if a.no_chrome else "no Chrome on this computer"))
        else:
            s = wpc.Setup(work / "in a browser", a.port)       # a fresh pretend Assistant: nothing queued, no rhythm
            s.make()
            s.start()
            with chrome_drive.Chrome(work=str(work), size=(1280, 1500)) as c:
                group("the page in a browser", check_browser, c, s)
    finally:
        s.stop()
        chrome_drive.stop_all()
        if not keep:
            shutil.rmtree(str(work), ignore_errors=True)
        else:
            print("kept: %s" % work, flush=True)
    return wpc.summary()


if __name__ == "__main__":
    sys.exit(main())
