#!/usr/bin/env python3
"""The instructions and the setup guides after v39 (INS-1 to INS-14 of its review): what the Assistant is told matches
what the pages and commands do.

v39 changed how posts get their days (one calendar), how photos are chosen (closer looks and shoot notes), how a reel
is timed and how a page's line to copy reaches the Assistant. Each check here failed on the handoff as it came. Only
files are read: nothing is run, nothing is written, no page server, so it runs the same on a Mac and on a PC.

Run:  python3 tests/v39_words_check.py [--root <another checkout>]
"""
import argparse
import re
import sys
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
ROOT = Path(ap.parse_args().root).resolve()
PLUGIN = ROOT / "plugins" / "the-engine"
SM = PLUGIN / "skills" / "studio-manager"
REEL = PLUGIN / "skills" / "assistant-make-a-reel"
PARTS, SCRIPTS = SM / "parts", SM / "scripts"
for s in (sys.stdout, sys.stderr):
    try:
        s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass

_bad = []
_n = [0]


def check(name, ok, detail=""):
    _n[0] += 1
    print(("ok    " if ok else "FAIL  ") + name + ((" -> " + str(detail)[:300]) if detail and not ok else ""), flush=True)
    if not ok:
        _bad.append(name)


def flat(p):
    """A file as one line of text, with straight apostrophes (a missing file reads as nothing)."""
    try:
        return " ".join(Path(p).read_text(encoding="utf-8").split()).replace("’", "'")
    except OSError:
        return ""


def rows():
    return [ln.replace("’", "'") for ln in (SM / "SKILL.md").read_text(encoding="utf-8").splitlines() if ln.startswith("| ")]


def one_row(words):
    hit = [r for r in rows() if words in r.split(" | ")[0]]
    return hit[0] if len(hit) == 1 else ""


def description(p):
    m = re.search(r"^description: (.*)$", p.read_text(encoding="utf-8"), re.M)
    return m.group(1) if m else ""


# ---------- the lines a page gives them to paste (INS-2, INS-7, INS-11) ----------

def pasted_lines():
    print("\nThe lines a page gives them to paste")
    d, rd = description(SM / "SKILL.md"), description(REEL / "SKILL.md")
    check("the Assistant's description is 1,024 letters at most", 0 < len(d) <= 1024, len(d))
    check("... it wakes for ideas, their answers and the grid check, and not for the retired words",
          all(w in d for w in ("give me ideas", "update my answers", "check my grid")) and "write my words" not in d)
    check("... and keeps every way in it had", all(w in d for w in (
        "backup now", "back up my card", "the card's in", "show me the report", "show me what's on the card", "rename a shoot", "what's in my queue", "what's due",
        "add this to my queue", "make it due Friday", "I'm done with a shoot", "I finished editing", "make my posts", "make posts from a shoot", "I've got photos",
        "I dropped something in", "sort these", "make me a post kit", "show my post kit", "lay out my carousel", "make a single post", "make my stories",
        "show my posting queue", "read my Instagram grid", "what can you do", "/assistant", "/studio")))
    check("the reel skill wakes for the two lines under its player", "fix the timing on my reel" in rd and "here's what I'd change about" in rd and len(rd) <= 1024)
    r = one_row('"Fix the timing on my reel for <shoot>"')
    check("the timing line's row names the command, and which reel", "timing_fix.py hear" in r and "--reel" in r, r)
    r = one_row('"Here\'s what I\'d change about the photos in my <shoot> reel"')
    check("the style note's row names the command, and which reel", "style_notes.py add" in r and "--reel" in r and "carousel" in r and "stories" in r, r)
    r = one_row('"Give me single post ideas: carousels and stories, about Christmas"')
    check("the single post ideas line with a kind goes to its own part", "`parts/single-post-ideas.md`" in r, r)
    for w in ('"show my posting queue"', '"it\'s in my feed now"'):
        check(f"one row answers {w}", "`parts/posting-queue.md`" in one_row(w))
    t = flat(REEL / "SKILL.md")
    check("the reel skill itself says what to run for both lines", "timing_fix.py hear" in t and "style_notes.py add" in t)


# ---------- one set of dates (INS-3, INS-4, INS-8, INS-9, INS-10) ----------

def dates():
    print("\nOne set of dates: the posting calendar")
    q, rem = flat(PARTS / "posting-queue.md"), flat(PARTS / "posting-reminders.md")
    check("\"the beach reel's ready\" points at Put it on my calendar and keeps the day it has", "point them at **Put it on my calendar**" in q
          and "keeps the day it has on the calendar" in q)
    check("... and a shoot the queue doesn't know is added first", 'posting_queue.py add --kit "<kit>"' in q)
    check("a made reel no longer asks them to say it's ready (that gave it another day)",
          'say \\"the reel is ready\\"' not in flat(REEL / "scripts" / "reel.py"))
    check("... and says nothing about a queue (to them there is only the calendar)", not re.search(r"say\([^)]*posting queue", flat(REEL / "scripts" / "reel.py")))
    check("how much content they have counts the calendar's posts", "`posting_queue.py tank` (it counts the calendar's posts too)" in q)
    check("an unmade reel on the calendar is a Draft, never an Idea", "as a Draft" in q and "as an Idea" not in q)
    check("the grid check stops when the photos can't be read, and writes no notes", "a STOP means the photos couldn't be read" in q)
    check("a missed post is asked about on Your grid, and no part sends them to home or the calendar's top for it",
          "a post whose day went by is asked about on Your grid" in rem and "at the top of the calendar" not in rem)
    check("reminder trouble is where it shows now: Selected post on Your grid, with Try again", "Selected post on Your grid may say" in rem and "**Try again**" in rem)
    k, kp, rp = flat(PARTS / "post-kit.md"), flat(PARTS / "post-kits-page.md"), flat(PARTS / "pages" / "reel-page.md")
    check("the way back is the bar at the top, on every page that had a path", "Press Post kit in the row with Beach's name" in k and "Press Beach post kit" not in k + kp + rp
          and " › <shoot> post kit" not in flat(PARTS / "reel-page.md"))
    check("the get-to-know-you questions exist: nothing calls the brand interview unbuilt", not re.search(r"brand interview", flat(PARTS / "ideas.md"), re.I)
          and "about_you.py" in flat(PARTS / "about-you.md"))


# ---------- choosing photos, and how much of their plan it takes (INS-5, INS-6, INS-10) ----------

def choosing():
    print("\nChoosing photos")
    for f in (PLUGIN / "shared" / "curating.md", REEL / "picking.md", PARTS / "designer.md", PARTS / "stories-designer.md"):
        t = flat(f)
        plain = [m.start() for m in re.finditer(r"`ideas\.py look(?! \"<kit>\" --notes| --notes)", t)]
        check(f"{f.name}: a pick reads the shoot's notes without the pages saying ideas are coming", "--notes`" in t and not plain, plain[:3])
    d = flat(PARTS / "describing-photos.md")
    check("a library look is at most one new shoot a request, asks before about 300 photos, never everything",
          "no more than ONE shoot with no notes per request" in d and "More than about 300 photos in it: say the number and ask" in d and "Never the whole library at once." in d)
    for f in (REEL / "picking.md", PARTS / "library.md", PARTS / "single-post-ideas.md"):
        t = flat(f)
        check(f"{f.name}: it keeps to that cap", "Looking uses their plan" in t or "one such shoot" in t or "ONE shoot" in t)
    check("a carousel's length is carousels.md's (15 to 20 with variety), and no part still says 5 to 8",
          "15 to 20 slides" in flat(PLUGIN / "shared" / "carousels.md") and not any("5 to 8" in flat(p) for p in sorted(PARTS.rglob("*.md"))))
    rules = flat(REEL / "SKILL.md")
    check("a reel pick reads the closer sheets, not the small numbered ones", "read the numbered sheets once" not in flat(PARTS / "reel-page.md"))
    check("... and no rule above that step says one look at the one small sheet is enough",
          "The closer sheets (Step 2) are how you see the shoot" in rules and "contact sheet is how you see the shoot" not in rules
          and not re.search(r"one look at the sheet", rules + flat(REEL / "footage.md"), re.I) and "the one contact sheet" not in flat(SM / "SKILL.md"))
    p = flat(PARTS / "reel-page.md")
    check("the Assistant's pick shows on the page, and an order of their own is one press away",
          'saving your pick puts it on "Let the Assistant choose"' in p and 'one press of "I\'ll drag them in myself" away' in p)


# ---------- how a reel is timed (INS-7 and the timing findings) ----------

def timing():
    print("\nHow a reel is timed and named")
    allr = " ".join(flat(f) for f in sorted(REEL.glob("*.md"))) + " " + flat(PARTS / "reel-page.md")
    check("nothing promises that no photo is ever left out", not re.search(r"nothing is (?:ever )?left out to fit", allr, re.I))
    check("a short song: the last photos wait, and it is said in the page's words", "I left out your last 2 photos" in allr and "lip is never left out" in allr)
    check("nothing promises a longer opener, or two beats at the end", "opener two" not in allr and "at least two beats" not in allr)
    sv = flat(REEL / "song-and-vibe.md")
    check("half a beat where the song is busy: the same file never promises a whole beat", "half a beat" in sv and "whole beat" not in sv)
    check("a song starts at its very beginning; Trim takes a glitch off (the page picks no start by itself)",
          "song's very beginning" in allr and "silent gap" not in allr)
    check("a CapCut project is named for the shoot and the reel", "· Kitchen" in allr and '"<shoot> reel 2"' not in allr and "2026-06-24 Beach reel" not in allr)


# ---------- dragging in, the setup guides (INS-12) ----------

def guides():
    print("\nAdding photos, and the setup guides")
    h = flat(PARTS / "hello.md")
    check("the hello never tells them to drag photos in (the box is Choose photos or Choose a folder)", "drag them in, or choose" not in h and "drag them in or choose" not in h
          and "they drag photos and videos in" not in h)
    mac, pc = flat(ROOT / "docs" / "SETUP-GUIDE.md"), flat(ROOT / "docs" / "SETUP-GUIDE-PC.md")
    if not mac:
        print("skip  the guides are not beside this copy")
        return
    n = len(re.findall(r'^    \("[a-z]+", \d, "', (SCRIPTS / "about_you.py").read_text(encoding="utf-8"), re.M))
    asked = {11: "eleven", 12: "twelve"}.get(n, n)   # v40: a twelfth question (goals); the guides say twelve
    for name, t in (("the Mac guide", mac), ("the PC guide", pc)):
        old = [w for w in ("My posting queue", "Add to my queue", "words page", "drag your photos and videos in", "a few quick questions", "a few setup questions", "sneak peek", "Select the folder button",
                           "caption is optional", "with your caption") if w in t]
        check(f"{name} teaches nothing that is gone", not old, old)
        check(f"{name} names the calendar, Your grid and Put it on my calendar, and says captions are theirs",
              all(w in t for w in ("**Put it on my calendar**", "**Your posting calendar**", "**Your grid**")) and "doesn't write captions" in t)
        check(f"{name} says the first click opens the get-to-know-you pop-up, how many questions it offers, and to click again",
              "The first time you click something on" in t and f'a "get to know you" pop-up opens instead, offering {asked} questions' in t
              and "**Let's start**" in t and "**I'll do it later**" in t and "Then click again." in t)
    check("the way home is named as the pages have it (the report and the editing queue say Back to home)", "a way home at the top (**Home**, or **Back to home**)" in mac
          and all("Back to home" in flat(SCRIPTS / f) for f in ("report_page.py", "edit_queue.py")))


# ---------- nothing a customer's Claude could repeat (INS-14) ----------

# Lines kept on purpose: the cutting and placing rules the talking reel's command prints word for word, whose rules the
# choosing guide follows, and a test switch.
KEPT = (r"Nicole's cutting rules", r"\(Nicole, Nov 1[12]\)", r"by Nicole's (?:photo )?rules", r"Nicole's rules for choosing", r"one of Nicole's comments", r"what Nicole would call",
        r"when Dustin or Nicole ask for a sample")


def no_history():
    print("\nNo names, dates or build notes in what is shipped to read")
    bad = []
    for p in [SM / "SKILL.md"] + sorted(REEL.glob("*.md")) + sorted(PARTS.rglob("*.md")) + sorted((PLUGIN / "shared").glob("c*.md")):
        for i, ln in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            for k in KEPT:
                ln = re.sub(k, "", ln)
            if re.search(r"\b(?:Nicole|Dustin)\b|practice copy|\((?:Nov|Dec) \d+\):", ln):
                bad.append(f"{p.name}:{i}")
    check("no part names Nicole or Dustin, a date a thing was said, or the practice copy", not bad, bad)
    t = flat(PARTS / "talking-reel.md")
    check("the talking part never has the Assistant write zooms into the record", 'rec["zooms"]' not in t and "You never add a zoom" in t)
    moves = re.findall(r"(?<!\S)(\d+)\. \*\*", t[t.find("## Editing it like an editor"):])
    named = [n for n in moves if re.search(r"punch in|slow zoom", re.search(rf"(?<!\S){n}\. \*\*.*?(?=(?<!\S)\d+\. \*\*|The face moves)", t[t.find("## Editing it like an editor"):]).group(0))]
    said = re.search(r"The face moves \(in ([\d, and]+)\) are theirs to press", t)
    check("... every editor rule that speaks of a punch in or a zoom is named as theirs to press", bool(named) and said and re.findall(r"\d+", said.group(1)) == named, named)
    check("the single posts page's tour never calls the photographer she", not re.search(r"\b(?:she|her|hers)\b", flat(PARTS / "pages" / "single-posts.md"), re.I))
    src = (SCRIPTS / "ideas.py").read_text(encoding="utf-8")
    said = [ln.strip() for ln in src.splitlines() if re.match(r"\s*(?:raise ValueError\(|say\(\"FOR EACH|say\(\"  BEHIND|\+ \" \()", ln) and re.search(r"Nicole|round \d", ln.split("   #")[0])]
    check("ideas.py's refusals and draft steps print no names or rounds", not said, said[:3])
    # v40: single_ideas.py refuses in the same words (its refusals are `return None, "..."`); ours (v40 fix) took the name out
    src2 = (SCRIPTS / "single_ideas.py").read_text(encoding="utf-8")
    said2 = [ln.strip() for ln in src2.splitlines() if re.match(r"\s*(?:return None, \"|raise ValueError\()", ln) and re.search(r"Nicole|Dustin|round \d", ln.split("   #")[0])]
    check("single_ideas.py's refusals print no names or rounds either (v40)", not said2, said2[:3])
    check("a carousel's or stories' draft is always given as a file (a PC's command line strips a pasted list's quotes)",
          "--design '[" not in src and src.count("--design <file>") >= 2)
    n = sum(len(p.read_text(encoding="utf-8").split()) for p in (ROOT / "plugins").rglob("*.md"))
    # v40: Nicole's v40 added to the ideas parts on purpose (her READ THIS FIRST: "about 1,300 more words, almost all in
    # parts/single-post-ideas.md, which is only read when someone asks for single post ideas"), and the lanes added three
    # sentences; the ceiling moves with it and still stops the instructions growing unnoticed.
    # v41: Nicole's v41 added about 1,430 words on purpose (the talking reel's full edit and its page, the ideas parts,
    # shared/carousels.md); its review fixes and the never-touch rule about 770; post kits that point about 800 (one
    # part, parts/kit-points.md, read only when a kit's files can't be reached, and short lines where pages changed).
    # v42: her Fresh ideas bullet in parts/ideas.md (trimmed of its history) adds about 340 words on purpose
    check("the instructions stay near the size drive safety came in at (about 137,300 words; 137,500 at most; +1,700 on purpose: parts/stops.md and the new stops' ways on)", n <= 137500, n)


for fn in (pasted_lines, dates, choosing, timing, guides, no_history):
    fn()
print(f"\n{_n[0] - len(_bad)} of {_n[0]} passed." + (f" {len(_bad)} FAILED." if _bad else ""))
sys.exit(1 if _bad else 0)
