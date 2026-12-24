#!/usr/bin/env python3
"""The chat side after v19 (stage e): what Claude reads says what the new pages do.

    /usr/bin/python3 tests/skill_text_check.py

Reads text only; nothing is run, started or written. What it checks:
  * a scripted search over every instruction Claude reads (the two skills, every part, shared/, the commands)
    and the lines the scripts hand Claude: no step asks the song or the vibe in the chat, and nothing opens the
    old reel picker for a reel (arrange.py open ... --piece reel), or names it except as the older page;
  * the core table: a row for each thing the photographer says that the new pages answer ("make a reel",
    "pick my reel photos for <shoot>", "look through my footage for <shoot>", "lay out my stories" / "make my
    stories", "make a single post", "show my post kit"); every file a row names exists, and every section a row
    names by its title is in that file;
  * both skills' descriptions stay within 1,024 characters (Claude's own limit, tools/check_plugin.py);
  * shared/curating.md by decision 10: Nicole's rules decide what goes in (the best photos, stories in the shoot, a
    shortlist each, close calls side by side, similar photos when they tell a story, the same expression a moment
    later left out), the Assistant's flow rules decide the order (with the emotion building and coming back down),
    "8 to 14" is a guide, Claude's own judgment is labelled as Claude's, and the old lines that contradict hers
    are gone;
  * the reel skill: Nicole's choosing rules in Step 2, her footage rules 4 to 6, "nothing is ever left out to fit";
  * the hello, the home page, the kit and the Canva part: the reel page named where the old flow was, and the
    stories designer offered where only plain or Canva stories were;
  * nothing of a client's in the text this stage wrote;
  * the words (Nicole's v20, stage 5 of the v21 build): each of the three lines the words page hands out, and a
    caption or hooks asked for in their own words, leads through the core's table to parts/words.md; that part
    has the interview order, answers through a file, the Brand Homebase read in full and never another brand's
    file, the goal first, a carousel a caption only, no words for stories, no hashtags and no short caption; and
    no instruction still describes the old way of writing a caption or a hook.
;
  * the talking reel (Nicole's v23 and v24, stage E of the v24 build): each of the three lines the talking reel
    page hands out, and "set up talking reels", has one row in the core's table, to parts/talking-reel.md; that
    part exists and holds her two rule blocks word for word, every command it names, --replace only after asking,
    the place step sent to shared/curating.md, never a zoom, a speed or a caption word, never "ready" before
    status says so, the setup talk and Apple's window only with their yes, files in the scratchpad, never a click
    on a system box, and what is not proven; both descriptions stay within 1,024 characters with the new trigger
    words in the reel skill's only; the reel skill no longer says "no zooms" without saying it is about a photo
    reel; the reel page's third card is named in parts/arrange.md; the PC gap is in parts/on-a-pc.md and the PC
    guide in the same words; and parts/where-things-live.md names every file the talking reel keeps, by the
    scripts' own names. (For this last part the talking scripts are imported, only to read their words.);
  * the photographer picks (Nicole's v25, stage H of the v26 build): nothing is picked until they ask; the pasted
    line "Pick my reel photos for <shoot>" is answered with reel_page.py note first, the note followed exactly,
    the pick saved for that reel only; "make my posts" and a new kit only number the photos and open the post
    kit (no pick, no build, no question); the page's own lines are quoted word for word;
  * Posted on the post itself, the Reels card and the path at the top (Nicole's v27, Lane D of the v27 build): the
    Not posted / Posted switch, the posted post in the feed and "that one didn't go out after all" (unposted) are
    in parts/posting-queue.md in the page's own words, the command exists and its printed line is quoted, the
    core's row sends the new lines there; the Reels card's name and its two buttons are quoted from kit.py and no
    part still says "Reel card"; the path (Home › Beach post kit, › Captions) is told in the kit part and the
    words part from look.py's and words_page.py's own words, and the posting queue page still keeps Back to home;
    "What's a post kit?" is answered with her Make posts paragraph, whole, when her pack is here to compare;
    where-things-live.md says what posted_at, feed.json and read_at decide; no new line says "Claude".

Every line says PASS or FAIL; exit 1 only when something FAILED.
"""
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PLUGIN = ROOT / "plugins" / "the-engine"
SKILLS = PLUGIN / "skills"
SM = SKILLS / "studio-manager"
REEL = SKILLS / "assistant-make-a-reel"
SCRIPTS = SM / "scripts"

_results = []


def case(name, ok, detail=""):
    _results.append(bool(ok))
    print(("PASS  " if ok else "FAIL  ") + name + ((" -> " + str(detail)[:400]) if (detail != "" and not ok) else ""), flush=True)
    return bool(ok)


def _read1(p):
    return Path(p).read_text(encoding="utf-8")


# Since the Dec 3 split by moment, four big files became several, so each moment reads only what it needs:
# parts/arrange.md is a hub plus reel-page.md, designer.md, stories-designer.md and arrange-shared.md; parts/post-kit.md
# kept the kit and gave single-posts.md, library.md and bring-older.md their own files; parts/on-a-pc.md is a core plus
# one file a topic in parts/on-a-pc/; the reel skill's SKILL.md kept its steps and gave picking.md, footage.md,
# library-and-vault.md, edit-my-reel.md, song-and-vibe.md and clips-and-broll.md the rest. A check that asks for a
# text "in" one of the old files reads that file together with the files its text moved to (nothing was dropped:
# the text only moved). What the core table sends each moment to is checked by its exact file, in check_table.
# A second round the same day split more by moment: backup.md gave backup-from-home.md, first-backup-setup.md gave
# settings.md (with backup.md's "What are my settings?"), after-the-report.md gave second-copy.md and report-changes.md,
# photos-in.md gave new-kit-box.md and its single-post paragraphs to single-posts.md, post-kit.md gave post-kits-page.md,
# library.md gave describing-photos.md, reel-page.md gave reel-page-vault-and-single.md, designer.md gave
# carousel-picker.md and designer-shared.md, talking-reel.md gave talking-reel-setup.md, posting-queue.md gave
# posting-reminders.md (and its PC section went to on-a-pc/posting-queue.md).
_PARTS = SM / "parts"
_SPLIT = {
    _PARTS / "arrange.md": [_PARTS / n for n in ("arrange.md", "reel-page.md", "reel-page-vault-and-single.md", "carousel-picker.md", "designer.md", "designer-shared.md", "stories-designer.md", "arrange-shared.md")],
    _PARTS / "post-kit.md": [_PARTS / n for n in ("post-kit.md", "post-kits-page.md", "single-posts.md", "library.md", "describing-photos.md", "bring-older.md")],
    _PARTS / "backup.md": [_PARTS / n for n in ("backup.md", "backup-from-home.md")],
    _PARTS / "posting-queue.md": [_PARTS / n for n in ("posting-queue.md", "posting-reminders.md", "on-a-pc/posting-queue.md")],
    _PARTS / "talking-reel.md": [_PARTS / n for n in ("talking-reel.md", "talking-reel-setup.md")],
    _PARTS / "photos-in.md": [_PARTS / n for n in ("photos-in.md", "new-kit-box.md", "single-posts.md")],
    _PARTS / "first-backup-setup.md": [_PARTS / n for n in ("first-backup-setup.md", "settings.md")],
    _PARTS / "after-the-report.md": [_PARTS / n for n in ("after-the-report.md", "second-copy.md", "report-changes.md")],
    _PARTS / "on-a-pc.md": [_PARTS / "on-a-pc.md"] + sorted((_PARTS / "on-a-pc").glob("*.md")),
    _PARTS / "pages" / "arrange.md": [_PARTS / "pages" / n for n in ("arrange.md", "reel-page.md", "designer.md", "stories-designer.md")],
    REEL / "SKILL.md": [REEL / n for n in ("SKILL.md", "picking.md", "footage.md", "library-and-vault.md", "edit-my-reel.md",
                                           "song-and-vibe.md", "clips-and-broll.md")],
}


def _members(p):
    return _SPLIT.get(Path(p).resolve(), [Path(p)]) if Path(p).resolve() in {k.resolve() for k in _SPLIT} else [Path(p)]


def read(p):
    return "\n".join(_read1(q) for q in _members(p))


# Since the Dec 3 trim, what a page shows (its buttons, labels and wording) is in a look-up file Claude opens only
# when asked: parts/pages/<part>.md (hello.md's is home.md, after-the-report.md's is report.md), and the reel skill's
# pages.md. A check of page wording reads the part together with its look-up file; a check of what to do reads the
# part alone.
_TOUR = {"hello.md": "home.md", "after-the-report.md": "report.md"}


def _tour1(p):
    p = Path(p)
    t = _read1(p)
    if p.parent.name == "parts":
        q = p.parent / "pages" / _TOUR.get(p.name, p.name)
        if q.exists():
            t += "\n" + _read1(q)
    elif p.name == "SKILL.md" and p.parent.name == "assistant-make-a-reel":
        t += "\n" + _read1(p.parent / "pages.md")
    return t


def tour(p):
    return "\n".join(_tour1(q) for q in _members(p))


def _tour_sec1(p, head):
    p = Path(p)
    out = [_read1(p).split(head, 1)[-1].split("\n## ", 1)[0] if head in _read1(p) else ""]
    q = (p.parent / "pages" / _TOUR.get(p.name, p.name)) if p.parent.name == "parts" else (p.parent / "pages.md")
    if q.exists() and head in _read1(q):
        out.append(_read1(q).split(head, 1)[-1].split("\n## ", 1)[0])
    return "\n".join(out)


def tour_sec(p, head):
    """A section of a part together with the section of the same name in its look-up file (when there is one)."""
    return "\n".join(x for x in (_tour_sec1(q, head) for q in _members(p)) if x)


def _secs(text, head):
    """Every section under the heading head, joined: since the Dec 3 split a heading can stand twice in the text read
    (a one-line pointer where the section was, and the section itself in the file it moved to)."""
    parts = text.split(head)[1:]
    return "\n".join(x.split("\n## ", 1)[0] for x in parts) if parts else text.split("\n## ", 1)[0]


def instruction_files():
    """Every text Claude reads as instructions: the skills, their parts, shared/, the slash commands."""
    out = [p for p in SKILLS.rglob("*.md") if "references" not in p.parts]
    out += sorted((PLUGIN / "shared").glob("*.md")) + sorted((PLUGIN / "commands").glob("*.md"))
    return sorted(set(out))


def rel(p):
    return str(Path(p).relative_to(PLUGIN))


# ---------- 1. the scripted search: no song or vibe asked in the chat, no reel picker opened for a reel ----------

ASKS = [
    # a question put to them with buttons ('"...?" [') that is about the song or the vibe
    (r'"([^"\n]{3,200}\?)"\s*\[', lambda q: re.search(r"\b(song|songs|music|vibe|feel|pace|move)\b", q, re.I)),
    # 'Ask with buttons: "...' about the song or the vibe
    (r'Ask with buttons[^:\n]*:\s*"([^"\n]{3,200})', lambda q: re.search(r"\b(song|vibe|pace)\b", q, re.I)),
]
TELLS = [
    r"(?<!don't )(?<!never )(?<!Never )\b[Aa]sk (?:them )?(?:which|what) (?:song|vibe)",   # "ask which song" (not "don't ask which song")
    r"\bI(?:'|’)ll ask which song",                            # the old picker's line
    r'"Which song\?"', r'"How should it move\?"', r'"What vibe\?"',
    r"Always ask this question",
    r"\bthen ask (?:the|for the) (?:song|vibe)",
]


def check_search():
    files = instruction_files()
    case("the search covers the two skills, every part, shared/ and the commands (at least 20 files)", len(files) >= 20, len(files))
    for p in files:
        t = read(p)
        bad = []
        for pat, about in ASKS:
            bad += [m.group(1) for m in re.finditer(pat, t) if about(m.group(1))]
        for pat in TELLS:
            bad += [m.group(0) for m in re.finditer(pat, t)]
        case(f"{rel(p)}: no step asks the song or the vibe in the chat", not bad, bad[:3])
        opens = re.findall(r"arrange\.py open [^\n`]*--piece reel", t)
        case(f"{rel(p)}: nothing opens the old reel picker for a reel", not opens, opens[:2])
        named = [ln for ln in t.splitlines() if re.search(r"reel(?:'s)? picker", ln, re.I)]
        stale = [ln[:160] for ln in named if not re.search(r"older reel picker|old reel picker", ln, re.I)]
        case(f"{rel(p)}: the reel picker is named only as the older page", not stale, stale[:2])
    # the lines the scripts hand Claude or the photographer
    ap = read(SCRIPTS / "arrange_page.py")
    said = [ln for ln in ap.splitlines() if re.match(r"\s*done(?:Again)?: '", ln)]
    case("the old reel picker's saved lines send them to the reel page, not to a song question in the chat",
         len(said) >= 2 and not any("which song" in ln for ln in said)
         and sum("I’ll put this order on the reel page" in ln for ln in said) == 2, said)
    kit = read(SCRIPTS / "kit.py")
    m = re.search(r'REEL_LINE = \("(.*?)"\s*\n\s*"(.*?)"\)', kit, re.S)
    line = (m.group(1) + m.group(2)) if m else ""
    case("kit.py build's reel line says the reel is made on the reel page, not now",
         line.startswith("Reel: the pick is saved; the reel is made on the reel page") and "not here" in line
         and not re.search(r'say\("Reel: run reel\.py make', kit) and kit.count("say(REEL_LINE + ") == 2, line[:200])
    home = read(SCRIPTS / "home.py")
    # (v39: the missed post's own "day picker" is on this page; no REEL picker is named)
    case("the home page names no reel picker", not re.search(r"\breel(?:'s)? picker", home.split("# ---------- the page ----------", 1)[-1].split("def _in_address", 1)[0], re.I)
         and not re.search(r"reel picker", read(SCRIPTS / "home_base.py"), re.I))


# ---------- 2. the core table ----------

def table_rows(core):
    return [ln for ln in core.splitlines() if ln.startswith("| ") and not ln.startswith("| When") and not ln.startswith("|---")]


def check_table():
    core = read(SM / "SKILL.md")
    rows = table_rows(core)
    case("the core table has its rows", len(rows) >= 15, len(rows))
    wanted = {
        # (Dec 3, the split by moment: each row names the file that holds what that moment needs)
        '"make a reel"': ["../assistant-make-a-reel/SKILL.md", "../assistant-make-a-reel/picking.md", "parts/reel-page.md"],
        '"pick my reel photos for <shoot>"': ["../assistant-make-a-reel/SKILL.md", "../assistant-make-a-reel/picking.md", "parts/reel-page.md"],
        '"save my video"': ["../assistant-make-a-reel/clips-and-broll.md", "parts/reel-page.md"],
        '"look through my footage for <shoot>" (and "... and follow my notes")': ["../assistant-make-a-reel/footage.md", "parts/reel-page.md"],
        '"Name my clips for <shoot>"': ["../assistant-make-a-reel/footage.md"],
        '"Edit my reel for <shoot>[, <reel>], and follow my direction"': ["../assistant-make-a-reel/edit-my-reel.md", "../assistant-make-a-reel/picking.md"],
        '"lay out my stories"': ["parts/stories-designer.md"],
        '"make my stories"': ["parts/stories-designer.md"],
        '"Pick my story photos for <shoot>"': ["parts/stories-designer.md"],
        '"make a single post"': ["parts/single-posts.md", "parts/designer.md"],
        '"show my post kit"': ["parts/post-kit.md"],
        '"lay out my carousel"': ["parts/designer.md"],
        '"put my logo on my stories"': ["parts/designer-shared.md"],
        '"change the carousel"': ["parts/carousel-picker.md"],
        '"show my library"': ["parts/library.md"],
        '"bring my old reels over"': ["parts/bring-older.md"],
        '"bring my old stories and carousels over"': ["parts/bring-older.md"],
        '"+ New single post"': ["parts/single-posts.md"],
    }
    # no row may send a moment to a file whose text moved out: the hub parts/arrange.md is only for an ARRANGED line
    for r in rows:
        if "`parts/arrange.md`" in r.split(" | ", 1)[-1]:
            case(f"only the ARRANGED row names the hub parts/arrange.md: {r[:60]}", "ARRANGED" in r, r[:200])
    for phrase, files in wanted.items():
        hit = [r for r in rows if phrase in r.split(" | ")[0]]
        case(f"exactly one row answers {phrase}", len(hit) == 1, len(hit))
        if hit:
            named = re.findall(r"`([^`]+\.md)`", hit[0].split(" | ", 1)[1])
            case(f"... and it sends Claude to {', '.join(files)}", all(f in named for f in files), named)
    # every file a row names exists; every section it names by title is in that file
    missing, no_section = [], []
    for r in rows:
        right = r.split(" | ", 1)[1] if " | " in r else r
        for f in re.findall(r"`([^`]+\.md)`", right):
            p = (SM / f).resolve()
            if not p.is_file():
                missing.append(f)
        for f, title in re.findall(r"`([^`]+\.md)`[^|`]*?, \"([^\"]+)\"", right):
            p = (SM / f).resolve()
            if p.is_file() and title not in read(p):
                no_section.append((f, title))
    case("every file the core table names exists", not missing, missing)
    case("every section the core table names by its title is in that file", not no_section, no_section)
    for title, f in (("## The reel's page", "parts/reel-page.md"), ("## Making stories: the stories designer", "parts/stories-designer.md"),
                     ('**A single post: "make a single post".**', "parts/designer.md"), ('## "Show my post kit"', "parts/post-kit.md"),
                     ("## Behind-the-scenes footage", "../assistant-make-a-reel/footage.md"),
                     ("## Name my clips", "../assistant-make-a-reel/footage.md"),
                     ("## Edit my reel", "../assistant-make-a-reel/edit-my-reel.md"),
                     ("## Step 2: when they ask for your pick", "../assistant-make-a-reel/picking.md"),
                     ("## The vault's reel page", "parts/reel-page-vault-and-single.md"),
                     ("## Your library", "parts/library.md"), ("## Shoot notes", "parts/describing-photos.md"), ("## What a line may say", "parts/describing-photos.md"),
                     ("## A single post: one thing with no shoot", "parts/single-posts.md"),
                     ('## "Bring my old reels over"', "parts/bring-older.md"), ('## "Bring my old stories and carousels over"', "parts/bring-older.md")):
        case(f"{f} has the section {title!r}", title in read((SM / f).resolve()))


# ---------- 3. descriptions ----------

def check_descriptions():
    for skill in (SM, REEL):
        t = read(skill / "SKILL.md")
        d = re.search(r"^description: (.*)$", t, re.M)
        n = len(d.group(1)) if d else 0
        case(f"{skill.name}: the description is within 1,024 characters ({n})", d and n <= 1024, n)
    d = re.search(r"^description: (.*)$", read(SM / "SKILL.md"), re.M).group(1)
    case("studio-manager's description names the new phrases (show my post kit, make a single post, make my stories)",
         all(x in d for x in ("show my post kit", "make a single post", "make my stories", "lay out my carousel")))
    d = re.search(r"^description: (.*)$", read(REEL / "SKILL.md"), re.M).group(1)
    case("the reel skill's description names make a reel, pick my reel photos and look through my footage",
         all(x in d for x in ("make a reel", "pick my reel photos", "look through my footage")))


# ---------- 4. curating.md: decision 10 ----------

def check_curating():
    t = read(PLUGIN / "shared" / "curating.md")
    what = _secs(t, "## What goes in")
    order = _secs(t, "## The order")
    case("curating.md says whose each half is: what goes in is Nicole's, the order is the Assistant's (decision 10)",
         "## What goes in: the best photos" in t and "## The order: how the set flows" in t)
    case("... what goes in: the photos are the point, the best photos on their own merit",
         "The photos are the point" in what and "Choose the best photos" in what and all(
             x in what for x in ("stop the scroll", "the best story", "variety", "emotion", "the story the photographer is trying to tell")))
    case("... similar photos are allowed when they tell a story; the same pose and expression a moment apart is out (v39: only the best of twins)",
         "Similar is welcome when together they tell a story" in what and "of the same pose and expression a moment apart, only the best goes in" in what)
    case("... '8 to 14' is a guide, not a rule", "8 to 14" in t and "a guide, not a rule" in t and "Pick 8 to 14" not in t)
    steps = _secs(t, "## How to choose, step by step")
    case("... her method: the whole shoot at once, the stories in it, a shortlist each, close calls side by side",
         all(x in steps for x in ("See the whole shoot at once", "Find the stories in the shoot", "Shortlist the strongest frames for each story",
                                  "Settle the close calls side by side", "Keep sequences that tell a story")))
    case("... the order: the most beautiful photo opens, the emotion builds, it ends strong on one of the best (v39)",
         "Let the emotion build" in order and "Open on the most beautiful photo" in order and "end strong, on one of the best" in order)
    case("... how a feel turns into picks is labelled Claude's judgment, not a rule",
         "**your judgment, not a rule**" in t and "When it's unclear, ask them." in t)
    case("... never turn one of her comments into a rule she didn't say",
         "Never turn one of Nicole's comments about a particular photo or clip into a rule she didn't say" in t)
    case("... the old lines that contradict hers are gone (not to judge whether a photo is good; a great photo that breaks the flow stays out; three frames of one laugh)",
         not re.search(r"not to judge whether a photo is good|breaks the flow stays out|three frames of one laugh", t))
    case("... the flow decides the order, not what goes in: a best photo that jolts gets a better place, not left out",
         "The flow decides the order, not what goes in" in t and "rather than leaving it out" in t)
    case("... their own order is always kept on the page; yours never replaces it", "yours never replaces it" in t)
    case("... nothing of a client's: no name from her example shoot, no numbers from her example picks",
         not re.search(r"Hannah|\b(41|42|45|46|49|51)\b", t))
    case("... step 7, for a reel: mark its rhythm fully (Nicole, Nov 10): a third Longer, a quarter Quicker, the rest plain, "
         "never three of a kind in a row, a Longer after a few quick ones; the photographer's own marks win",
         all(x in steps for x in ("mark its rhythm: every reel, fully.**", "about a third of the photos", "about a quarter",
                                  "**The rest plain.**", "never three Longers or three Quickers in a row",
                                  "a Longer comes after a few quick ones", "and theirs win", "A carousel has no marks"))
         and "Aurora" not in t)
    case("... step 7: On every beat's lengths are aims; the song's hits still decide (review, Nov 11)",
         "a Longer photo aims for about three beats" in steps and "those are aims, and the song's hits still decide" in steps
         and "a Longer photo holds about three beats" not in t)
    them = [ln for ln in t.splitlines() if "Nicole" not in ln]           # Nicole is "she"; the photographer never is
    case("... the photographer is never 'she' or 'he'", not any(re.search(r"\b(she|he|his|hers?)\b", ln) for ln in them),
         [ln[:120] for ln in them if re.search(r"\b(she|he|his|hers?)\b", ln)][:3])


# ---------- 5. the reel skill ----------

def check_reel_skill():
    t = read(REEL / "SKILL.md")
    step2 = _secs(t, "## Step 2")
    case("Step 2 reads curating.md and chooses by Nicole's rule: the best photos on their own merit",
         "<shared>/curating.md" in step2 and "**What goes in: the best photos, on their own merit**" in step2)
    case("... stories in the shoot, a shortlist each, close calls side by side with the strip, a handful of larger looks at most",
         all(x in step2 for x in ("Find the stories in the shoot", "shortlist the strongest frames for each", "settle the close calls side by side",
                                  "`--picks 7,8,9`, draws them in a row", "a handful at most")))
    case("... the order is the Assistant's flow rules, opening on the most beautiful, ending strong, tall photos first (v39)",
         "The order is the Assistant's flow rules" in step2 and "open on the most beautiful photo" in step2 and "end strong, on one of the best" in step2 and "tall photos first" in step2)
    case("... about 8 to 14 is a guide, not a rule", "About 8 to 14 photos is a guide, not a rule" in step2 and "Pick 8 to 14" not in t)
    # (v39: what gets Longer and Quicker is told once, in curating.md's step 7; check_curating holds it there)
    case("... every reel is marked fully (Nicole, Nov 10): about a third Longer, about a quarter Quicker, the rest plain",
         "**Mark every reel's rhythm, fully,** as curating.md's step 7 sets out: Longer on about a third, Quicker on about a quarter, the rest plain." in step2
         and "Most photos get no mark" not in t)
    case("... what gets Longer and what gets Quicker, in her words, in curating.md's step 7; never three of a kind in a row; not frames of one laugh",
         all(x in _secs(read(PLUGIN / "shared" / "curating.md"), "## How to choose, step by step")
             for x in ("the photo you open on", "the emotional peaks", "a wide frame with a lot to take in", "and the closer",
                       "details (shoes, hands)", "quick fun bursts", "the middle of a fast run",
                       "never three Longers or three Quickers in a row", "a Longer comes after a few quick ones"))
         and "frames of one laugh" not in t)
    step4 = _secs(t, "## Step 4")
    case("Step 4: On every beat has rhythm (her v22): Longer about three beats, Quicker one, plain one or two, never one beat each",
         "**On every beat has rhythm.**" in step4 and "about three beats" in step4 and "never one beat each" in step4
         and "planned so that three one-beat plain photos don't come in a row" in step4)
    case("Step 4: every vibe lands on beats you can hear (her v25, Nov 13), the chat's reel maker the same, her dry-run line, "
         "and most cuts, never a promise of every one",
         "**Every vibe lands on beats you can hear in their song,**" in step4
         and "for a reel made from the chat with `reel.py make` just the same" in step4
         and "Real hits: 13 of 14 cuts land on a hit you can hear." in step4
         and "**Most cuts, not a promise of every one:**" in step4 and "With no song there are no hits to find" in step4)
    case("the reel skill: a CapCut song's beats stay on CapCut's own marks, and the half second is 'about', never a promise "
         "(review, Nov 14)",
         "those beats are never moved (CapCut shows the marks in the project)" in t
         and "cuts still keep off the marks where the song doesn't hit" in t
         and "never promise the half second to the frame" in t)
    alike = "When the photos are much alike, keep it fast."
    case("photos that are much alike (her v25 pacing note): the opener plain, few Longers, more Quickers, in curating.md's step 7, "
         "in her words, and the reel skill's Step 2 sends them there",
         all(x in read(PLUGIN / "shared" / "curating.md") for x in (alike, "a first photo that is not long", "leave the opener plain"))
         and "as curating.md's step 7 sets out" in _secs(t, "## Step 2"))
    case("parts/arrange.md: whichever vibe, the cuts land on beats you can hear",
         "the cuts land on beats you can hear in their song" in read(PLUGIN / "skills" / "studio-manager" / "parts" / "arrange.md"))
    # The made reel does not always keep the plan (same in her engine: the song's hits and the bar can pull a plain
    # opener or a Longer photo to one beat), so the words say "aims" and never promise it (review, Nov 11).
    case("... and those lengths are aims, not promises: a Longer or the opener can land on one beat, one-beat photos can fall together",
         "**Those are aims, not promises.**" in step4 and "a Longer photo or a plain opener lands on one beat" in step4
         and "three or four one-beat photos fall together" in step4 and "never tell them it can't happen" in step4
         and "never three one-beat plain photos in a row" not in t and "(two to four, wherever the song hits)" not in t
         and "at least two beats" not in step4 and "opener two" not in step4)   # (v39: no opener rule, and the last photo plays to the end)
    case("... a reel pick is fully marked whenever it is saved (and \"make my posts\" is no longer where one is saved: v25)",
         "**This holds whenever a reel pick is saved** with `kit.py picks --reel`" in step2
         and "`--reel 7+,2,11-,4,9+`" in step2 and "is where most reel picks are first saved" not in t)
    case("... their own order is kept on the page (v39: your pick shows, theirs is one press away)", "Their own order is always kept." in step2
         and 'An order of their own is kept, one press of "I\'ll drag them in myself" away' in step2)
    foot = _secs(t, "## Behind-the-scenes footage")
    case("her footage rules 4 to 6: never a photo because of a clip, never limited to the footage's setting, the same picks with or without",
         "Never choose, leave out or move a photo because of a clip" in foot and "never limit the photos to the setting the footage shows" in foot
         and "the same with footage or without" in foot)
    # (v37, v39: on too short a song the last photos wait, and the page says so; a clip never does)
    case("the rules: a clip is never left out, a photo only when the song is too short, and nothing still says otherwise",
         "**A clip is never left out; a photo only when the song is too short" in t and "I left out your last 2 photos" in t
         and "Nothing is ever left out to fit" not in t and "Nothing is left out to fit" not in t and "nothing is left out to fit" not in t)


# ---------- 6. the hello, the home page, the kit and Canva ----------

def check_doors():
    hello = read(SM / "parts" / "hello.md")
    case("the hello's Make posts explanation names the reel page and the two designers",
         "the reel is made on its own page beside the chat" in hello and "the carousel and the stories each have a designer" in hello)
    arr = read(SM / "parts" / "arrange.md")
    case("arrange.md: a reel pick goes to the page fully marked (Nicole, Nov 10), and the page keeps the marks that are theirs",
         "Every reel you pick goes to the page fully marked" in arr and "**Your marks and theirs.**" in arr and "keeps theirs**, marks and all" in arr)
    case("arrange.md: fresh marks show on an order they never changed, and never over marks they set (the whole-build fix round)",
         "**an order they never changed takes your new marks**" in arr and "**an order they marked themselves keeps theirs**" in arr
         and "reel_earlier" in read(SCRIPTS / "kit.py") and "claude_earlier" in read(SCRIPTS / "reel_page.py"))
    case("arrange.md: On every beat's lengths are aims, not promises (the song's hits still decide)",
         "a Longer photo aims for about three beats" in arr and "Those are aims, not promises" in arr
         and "never that it can't happen" in arr and "a Longer photo holds about three beats" not in arr)
    kitp = read(SM / "parts" / "post-kit.md")
    case("post-kit.md: plain stories are the kit's, the stories designer is theirs from the Stories card",
         "plain stories (one photo each" in kitp and "they make in the stories designer, from the kit page's Stories card" in kitp)
    case("post-kit.md: 'show my post kit' loads the kit page in the pane through home.py url", '## "Show my post kit"' in kitp and "home.py url" in kitp.split('## "Show my post kit"', 1)[1])
    case("post-kit.md: the kit's reel count is a guide, and the carousel's is carousels.md's (v39)", "about 8 to 14, a guide, not a rule" in kitp
         and "how many and in what order: `../../shared/carousels.md`" in kitp and "15 to 20 slides when the shoot has variety" in read(PLUGIN / "shared" / "carousels.md")
         and "5 to 8" not in kitp)
    # the design preview on the kit's cards (Nicole's v24, section 7; the stage G fix round): the assistant is told
    # what the picture is, in the kit page's own two lines
    kitsrc = read(SCRIPTS / "kit.py")
    flatk, flata = re.sub(r"\s+", " ", kitp), re.sub(r"\s+", " ", arr)
    pv = tuple(re.search(r'"%s": "([^"]+)"' % k, kitsrc).group(1).replace("{name}", "<name>") for k in ("preview_of", "preview_stories"))
    case("post-kit.md says what the small picture on a card is before anything is saved, in the kit page's own two lines, and that Put it on my calendar stays locked",
         all(('"' + x + '"') in re.sub(r"\s+", " ", tour(SM / "parts" / "post-kit.md")) for x in pv) and "Put it on my calendar stays locked until they press Save slides (Save stories)" in flatk, pv)
    case("arrange.md says the same where it says which slides count as the carousel",
         all(('"' + x + '"') in re.sub(r"\s+", " ", tour(SM / "parts" / "arrange.md")) for x in pv) and "nothing to queue until Save slides" in flata)
    photos = read(SM / "parts" / "photos-in.md")
    case("photos-in.md: 'make the reel for the park shoot' goes to the pick and the reel page", "then the reel page, where they add the song" in photos)
    canva = read(SM / "parts" / "canva.md")
    case("canva.md: with no story template, the stories designer is offered beside a Canva template",
         "offer both ways to finished stories" in canva and "stories designer" in canva.split("No story template set", 1)[-1][:600])
    arr = read(SM / "parts" / "arrange.md")
    single = arr.split('**A single post: "make a single post".**', 1)[-1].split("\n\n", 1)[0]
    case("arrange.md: a single post is one slide in the designer, with the page's own words for the buttons",
         "One slide on its own is a single post" in single and 'design.py open "<kit>"' in single and all(
             x in single for x in ("+ New design", "Blank", "Slides", "Save slides", "Singles folder")))
    page = read(SCRIPTS / "design_page.py") + read(SCRIPTS / "design_js_designs.py")
    case("... and those words are on the designer page", all(x in page for x in ("+ New design", "'Blank'", '"Slides"', "One slide on its own is a single post.")))
    readme = read(PLUGIN / "README.md")
    case("the plugin's README: make a reel opens the reel page; make my stories opens the stories designer",
         "opens the reel page beside the chat" in readme and "**make my stories** | Opens the stories designer" in readme)


# ---------- 7. the words: one way to write a caption and hooks (Nicole's v20) ----------

OLD_WAY = [
    # (what it is, a pattern that must not be in any instruction)
    ("captions written as part of making a kit", r"kit\.py words \"<kit>\" --file"),
    ("a captions file handed to the photographer", r"Captions and hooks\.txt"),
    ("hooks written five at a time, in the reel skill", r"write five short options"),
    ("hooks written from what is seen in the photos", r"hook options for the on-screen text, based on what it sees"),
    ("ten to twenty hooks", r"offers ten to twenty hook"),
    ("three hooks of different kinds", r"three hooks|hooks \(three"),
    ("a hashtags question or hashtags in a draft", r"(?i)\b(?:ask|add|write|their) (?:for )?(?:their )?hashtags\b(?! question)"),
    ("a short caption being written", r"(?i)\b(?:and|write|with) a short caption\b"),
    ("story lines written by the Assistant", r"(?i)\bwrite (?:the )?story lines\b"),
    ("the caption written from the photos", r"(?i)captions? (?:written )?from (?:what is in )?the photos"),
]


def check_words_v36():
    """v36 section 4 (Nicole, Dec 1: "We're no longer doing captions at all"): the instructions offer no caption,
    hook or words anywhere, words.md is a stub that says so, the core sends every ask for words to post-kit.md's
    step 4 and no row to words.md, and the pages say none of the old caption lines."""
    print("\nNo captions anywhere (Nicole, Dec 1, v36)")
    core = read(SM / "SKILL.md")
    rows = table_rows(core)
    part = read(SM / "parts" / "words.md")
    flat = re.sub(r"\s+", " ", part)
    case("words.md is a stub that says the words are retired and never written", "retired" in part.lower() and "no captions" in flat.lower()
         and "Don't run `words.py`" in flat and "don't open `/words.html`" in flat and len(part) < 2500, len(part))
    case("words.md names the three older lines so a pasted one is answered, not written", all(x in flat for x in ('"Ask me about the beach reel"', '"Write my words for the beach reel"', '"Polish my caption for the beach carousel"')))
    hit = [r for r in rows if "`parts/words.md`" in r.split(" | ", 1)[1]]
    case("no row of the core's table sends anyone to words.md", not hit, hit[:1])
    cap = [r for r in rows if re.search(r"caption|hooks", r.split(" | ")[0])]
    case("exactly one row of the core's table takes captions and hooks, and it says none are written since Dec 1 (post-kit.md step 4)",
         len(cap) == 1 and "none are written: say so once" in cap[0] and "`parts/post-kit.md`, step 4" in cap[0] and "learn how I write" in cap[0], cap)
    kitp = re.sub(r"\s+", " ", read(SM / "parts" / "post-kit.md"))
    case("post-kit.md step 4: no words anywhere, in her words, and what to say when asked", "4. **No words, anywhere.**" in kitp
         and "doesn't write captions any more" in kitp and "Don't run `words.py` or open a words page" in kitp and "never read back, never shown" in kitp)
    kitt = re.sub(r"\s+", " ", tour(SM / "parts" / "post-kit.md"))      # the kit page's own wording is in its look-up file
    case("post-kit.md: the kit has two steps per piece (make it, put it on your calendar: v39) and no words step", "two steps each (make it, put it on your calendar" in kitp
         and "each have two numbered steps" in kitt and "**2 Put it on my calendar:**" in kitt and "**2 Your words:**" not in kitp and "Add to my queue" not in kitt)
    case("post-kit.md: Put it on my calendar asks nothing about a caption, and the voice question is retired", "no caption question: there are no captions" in kitt
         and "**The voice question is retired with the captions.**" in kitp and "**The voice, asked once" not in kitp)
    case("post-kit.md never promises a caption or offers one after a piece is made", "I'll write your" not in kitp and "Write my words" not in kitp and "Open my words" not in kitp)
    post = re.sub(r"\s+", " ", read(SM / "parts" / "posting-queue.md"))
    case("posting-queue.md: no words on Selected post, none in a reminder, none from the chat", "not on Selected post, not in its reminder, not from you" in post
         and "**No words anywhere.**" in post and "No caption and no hook go in" in post and "caption or not" not in post
         and "Write my caption" not in post and "words.md" not in post)
    hello = re.sub(r"\s+", " ", read(SM / "parts" / "hello.md"))
    case("hello.md: no captions anywhere, not on the home page and not on a post kit", "there are no captions anywhere" in hello and "Your words" not in hello)
    case("rule 11 in the core no longer lists a caption, a hook or a story line as something written", "a caption, a hook or a story line is never written" in core)
    # the pages themselves
    pq = read(SCRIPTS / "posting_queue.py").replace("’", "'")
    page_js = pq.split("const PW={", 1)[1].split("// ---------- posting-day reminders", 1)[0]     # the panel's own words and script
    for old in ("'Copy caption'", "'Copy my hook'", "'Open my words'", "'Write my words'", "'No caption yet.'", "with your caption", "copy its caption", "Pick a hook on your words page"):
        case(f"the posting page's script and words no longer say: {old}", old not in page_js and old not in pq.split("def page_html", 1)[1].split("class Handler", 1)[0])
    case("the posting page's grid tiles, hint and reminder lines carry no caption",
         "Click to change its photo · drag to move it" in pq and "Click on a post to change the photo it shows in your grid.</p>" in pq
         and "Your phone will tell you when to post.'" in pq and "on3:' calendar.'" in pq and "I'll make a calendar file to add to your calendar.'" in pq)
    case("the panel's answer carries no words (panel_for never reads words.py), and says whether the kit can be reached (the reminder row)",
         'out = {"ok": True, "id": pid, "choices": [], "cover": None, "words": None, "reach": False}' in pq and 'out["reach"] = True' in pq
         and "drawWords(el,x,P.words,!!P.reach)" in pq
         and "out[\"words\"] = panel_words(" not in pq)
    import kit
    K = kit.KIT_WORDS
    case("kit.py: the lede, the two steps, no caption question", K["lede"].startswith("Everything you need to post this shoot, in one place. Make your reel, carousel or stories, then put it on your posting calendar.")
         and kit.QUEUE_STEP == 2 and "caption" not in K["ready_nocap"] and "reels_words_box(" not in read(SCRIPTS / "kit.py").split("def steps_col", 1)[1].split("reel_sub, car_sub", 1)[0]
         and "function askNoCaption" not in read(SCRIPTS / "kit.py"))
    import reminders as R
    case("reminders.py: an event's notes carry no caption and no hook, and the words are never read for them",
         R.notes({"kind": "reel", "cover": "x"}, {"caption": "SECRET", "hooks": ["H"], "picked": [0]}) == "When you post, tap Edit cover and choose the photo you picked for your grid."
         and R.notes({"kind": "reel"}, {"caption": "SECRET"}) == "" and "words = words or (lambda x: {})" in read(SCRIPTS / "reminders.py"))


def check_words():
    """Retired in v36 (no captions); kept as code nothing calls. The checks of the words part as it was."""
    core = read(SM / "SKILL.md")
    rows = table_rows(core)
    part_path = SM / "parts" / "words.md"
    case("parts/words.md exists", part_path.is_file())
    part = read(part_path) if part_path.is_file() else ""
    flat = re.sub(r"\s+", " ", part)
    # the page's own lines, read from the page, so a change there is caught here
    page = read(SCRIPTS / "words_page.py")
    lines = {k: re.search(r'"%s": "([^"]+)"' % k, page) for k in ("talk_line", "write_line", "polish_quoted")}
    case("the words page still hands out its three lines", all(lines.values()), [k for k, v in lines.items() if not v])
    for k, m in lines.items():
        if not m:
            continue
        line = m.group(1).strip("“”").replace("{short}", "<shoot>")
        for piece in ("reel", "carousel"):
            said = line.replace("{piece}", piece)
            lead = said.rsplit(" ", 1)[0]                     # e.g. 'Ask me about the <shoot>'
            hit = [r for r in rows if ('"' + said + '"') in r.split(" | ")[0]
                   or (('"' + lead + ' reel"') in r.split(" | ")[0] and "(or carousel)" in r.split(" | ")[0])]
            case(f'exactly one row answers "{said}"', len(hit) == 1, len(hit))
            if hit:
                named = re.findall(r"`([^`]+\.md)`", hit[0].split(" | ", 1)[1])
                case("... and it sends Claude to parts/words.md and nowhere else", named == ["parts/words.md"], named)
        case(f'parts/words.md names the line "{line.replace("{piece}", "reel")}"', ('"' + line.replace("{piece}", "reel") + '"') in part)
    for phrase in ('"write a caption for the beach reel"', '"I need hooks"', '"redo the captions"'):
        hit = [r for r in rows if phrase in r.split(" | ")[0]]
        case(f"exactly one row answers {phrase}, and it is the words part",
             len(hit) == 1 and re.findall(r"`([^`]+\.md)`", hit[0].split(" | ", 1)[1]) == ["parts/words.md"], len(hit))
    case("no other row of the core's table still takes captions", not [r for r in rows if re.search(r"\bcaptions?\b", r.split(" | ")[0]) and "parts/words.md" not in r])
    d = re.search(r"^description: (.*)$", core, re.M).group(1)
    case("studio-manager's description names write my words", "write my words" in d)

    # the commands, as words.py has them
    for cmd in ("ask", "answer", "show", "draft", "carry"):
        case(f"words.md names words.py {cmd}", re.search(r"words\.py %s\b" % cmd, part))
    wpy = read(SCRIPTS / "words.py")
    case("... and words.py has each of them", all(('"%s"' % c) in wpy for c in ("ask", "answer", "show", "draft", "carry")))
    case("words.md: what they said goes through a file, never the command line",
         "**Anything they said goes through a file, never the command line.**" in part and "--file" in part and "--text " not in part)
    keys = re.findall(r'^\{"(\w+)":', part, re.M)
    case("words.md's example files use only the names words.py takes",
         set(keys) <= {"about", "who", "who_text", "where", "purpose", "purpose_text", "notes", "caption"}
         and {"about", "who", "who_text", "where", "purpose", "purpose_text", "notes", "caption"} <= set(keys), keys)
    for name, group in (("who", "WHO"), ("where", "WHERE"), ("purpose", "PURPOSE")):
        m = re.search(r"^%s = \{(.*)\}" % group, wpy, re.M)
        buttons = re.findall(r'"(\w+)":', m.group(1)) if m else []
        case(f"words.md names every button words.py takes for {name} ({', '.join(buttons)})",
             buttons and all(("`%s`" % b) in part for b in buttons), buttons)

    # the interview
    order = ["1 the shoot", "1b whether to use the people's names", "2 who they're trying to reach", "2b tell me about them",
             "2c, reels only, feed or trial reel", "3 what the post is for", "3b the follow-up to that", "4 anything to include or leave out"]
    at = [flat.find(x) for x in order]
    case("words.md: the interview order, with 1b, 2b, 2c and 3b", all(a >= 0 for a in at) and at == sorted(at), at)
    case("... which is the order words.py ask prints", all(x in wpy for x in ("\n  1. Tell me about this shoot", "\n  1b. ", "\n  2. Who are you trying", "\n  2b. ", "\n  2c. ", "\n  3. What is this post", "\n  3b. ", "\n  4. Anything else")))
    case("words.md: one question at a time, each answer saved at once, their words as said",
         "Never two at once" in part and "**Save each answer the moment you have it,**" in part and "**Their words, as they said them.**" in part)
    case("words.md: the follow-ups are always asked; saving notes keeps what was there",
         "**1b, 2b and 3b are always asked**" in part and "**Saving notes replaces notes.**" in part)
    case("words.md: ask, don't guess (a slip of the microphone, a missing detail)", "**Ask, don't guess.**" in part and "Never fill a gap" in part)
    case("words.md: what they said when the kit was made is offered for question 1, saved only on their yes",
         "[Use that] [Let me add to it]" in part and "Never save it there without asking" in part)

    # the writing
    case("words.md: read the Brand Homebase in full, every time, before writing", "**Read their Brand Homebase in full,**" in part and "every time, before you write a word" in part)
    case("words.md: never another brand's file", "**The mistake to avoid: never another brand's file.**" in part and "Never search the computer for one" in part)
    case("words.md: no Homebase found: say so and ask; the fallback until the brand interview is in setup",
         'If `show` says "No Brand Homebase found"' in part and "No Brand Homebase found" in wpy
         and "That is the fallback until the brand interview is part of setup" in part and "It isn't checked against your brand yet." in part)
    case("words.md: the goal first", "**the goal first**" in part and "Even when they said the offer last, it opens the caption" in part)
    case("words.md: specifics only from them; an invented feeling is an invented fact", "**Specifics come only from them:**" in part and "is an invented fact" in part)
    case("words.md: her hook rules as printed, not pasted again", "her hook rules stand as written" in part and "what the command prints wins" in part
         and "YOU'RE THE EDITOR" not in part and "OPTIMIZE FOR THE GOAL" not in part)
    case("... and words.py still prints them (hers, word for word)", "YOU'RE THE EDITOR (Nicole, Nov 10)" in wpy and "Never describe the shoot as a hook" in wpy)
    case("words.md: a second caption is genuinely different", "The second caption is genuinely different" in part)
    case("words.md: a carousel gets a caption only", "**A carousel:** one caption, and nothing else. No hooks, no cover lines" in part)
    case("words.md: a one-slide carousel is a single post, and its words are the carousel's", "**A single post** is a one-slide carousel, and its words are the carousel's" in part)
    case("words.md: no words for stories", "**Stories get no words from you.**" in part)
    case("words.md: no hashtags, no short caption", "**Never hashtags, and never a second, short caption**" in part)
    case("words.md: polishing never replaces their caption", "**Never replace it and never add a fact.**" in part and '{"caption": "..."}' in part)
    case("words.md: each ends with one line that it is on the page", all(x in part for x in (
        '"That\'s all on the page."', '"Your caption and ten hooks are on the page. Pick the hooks you love there."',
        '"Your caption is on the page."', '"Your polished caption is on the page, above your own."')))
    case("words.md: new hooks clear their picks, and it says so", "**Saving any change to the hooks clears their picks on the page,**" in part)
    case("words.py show marks the hooks they picked (canva.md and the reel skill lean on it)", "<- picked" in wpy
         and "<- picked" in read(SM / "parts" / "canva.md") and "<- picked" in read(REEL / "SKILL.md"))
    case("words.md has nothing of a client's in it", not re.search(r"Hannah|Laguna|Nicole Hill|mommy|\$400|December 4", part), re.findall(r"Hannah|Laguna|Nicole Hill|mommy|\$400|December 4", part))

    # the fix round (Nov 11): things a cold read got wrong
    row2 = [r for r in rows if '"I need hooks"' in r.split(" | ")[0]]
    case("the words row also takes hashtags, a short caption and what a story should say",
         row2 and all(x in row2[0].split(" | ")[0] for x in ("hashtags", "a short caption", '"what should my story say"')))
    case("words.md: hashtags, a short version, story and slide words asked for in their own words", '"Write me some hashtags"' in part and '"what should my story say?"' in part)
    case("words.md: the Brand Homebase file is named exactly, as words.py names it",
         "named exactly `brand-homebase.md`" in part and 'HOMEBASE = "brand-homebase.md"' in wpy and "text file called brand-homebase," not in part)
    case("... and words.py show prints where it would be read from", "no other name or ending" in wpy)
    case("words.md: a skip saves nothing, and a later pass offers the open follow-up once more",
         "**A skip saves nothing.**" in part and "**On a later pass**" in part and 'offer it once more, lightly' in part)
    case("words.md: the other piece's answers are offered before the interview starts again",
         "**If nothing is answered for this piece but the other one is,**" in part and "[Use what I said for the reel] [Ask me again]" in part
         and "Nothing is answered for the {piece} yet, but the {other} is" in wpy)
    case("words.md: a closing thank-you is not a rule for every caption",
         "**How a caption closes is theirs:**" in part and "when names are in, a thank-you" not in part and "Then thanks to the client by name" not in part)
    case("words.md: polishing a caption said in the chat doesn't claim their own box", "and no word about their own" in part and "or to say it here." not in part)
    arr = read(SM / "parts" / "arrange.md")
    case("arrange.md no longer points to hooks or story lines on the kit page",
         "story lines on the kit page" not in arr and "hooks and caption for this shoot are on the kit page" not in arr
         and arr.count("(`parts/words.md`)") >= 2)
    told = [f"{rel(p)}:{i}" for p in instruction_files() for i, ln in enumerate(read(p).splitlines(), 1)
            if re.search(r"kit\.py told\b(?!.*--text-file)", ln) or re.search(r'kit\.py told [^`]*--text "', ln)]
    case("what they said about a shoot always goes through a file (kit.py told --text-file)", not told, told)

    # the neighbours
    kitp = read(SM / "parts" / "post-kit.md")
    step4 = kitp.split("4. **The words are not written here.**", 1)[-1].split("\n5. ", 1)[0]
    case("post-kit.md step 4 is a short pointer to the words part", "read `parts/words.md` in full" in step4 and len(step4) < 1200 and "words.py answer" not in step4, len(step4))
    case("post-kit.md: the voice question is a stand-in until the brand interview is in setup", "stays only until the brand interview is part of setup" in kitp)
    case("post-kit.md: what they said at the kit's start is never copied into a words page by itself", "never copied into a words page by itself" in kitp)
    case("canva.md: the cover's hook is one they picked, never one Claude chose", "a hook they chose, never one you chose" in read(SM / "parts" / "canva.md"))
    case("the reel skill: a hook comes from the words page, never written in the reel step",
         "Never write hooks here, from the photos, or five at a time" in read(REEL / "SKILL.md") and "parts/words.md" in read(REEL / "SKILL.md"))
    case("hello.md and photos-in.md send captions to the words part", "parts/words.md" in read(SM / "parts" / "hello.md") and "parts/words.md" in read(SM / "parts" / "photos-in.md"))
    for what, pat in OLD_WAY:
        hits = []
        for p in instruction_files():
            for i, ln in enumerate(read(p).splitlines(), 1):
                if re.search(pat, ln):
                    hits.append(f"{rel(p)}:{i}")
        case(f"no instruction still has the old way: {what}", not hits, hits)
    # whoever tells Claude how to write a caption or hooks points at the words part (or is it)
    stray = []
    for p in instruction_files():
        if p.name in ("words.md", "playbook.md", "guardrails.md", "voice-of-the-assistant.md"):
            continue
        for i, ln in enumerate(read(p).splitlines(), 1):
            if re.search(r"words\.py (?:ask|answer|draft|carry)\b", ln):
                stray.append(f"{rel(p)}:{i}")
    case("the words commands that save are told in one place, parts/words.md", not stray, stray)
    case("the playbook's hooks and captions sections give way to the words part", "they win.**" in read(PLUGIN / "shared" / "playbook.md") and "`parts/words.md`" in read(PLUGIN / "shared" / "playbook.md"))


# ---------- 8. the posting queue's part: the panel, the grid photo, posting-day reminders ----------

def check_posting():
    part_path = SM / "parts" / "posting-queue.md"
    part = read(part_path)
    flat = re.sub(r"\s+", " ", part).replace("’", "'")
    flat_tour = re.sub(r"\s+", " ", tour(part_path)).replace("’", "'")     # the page's own wording is in its look-up file
    page = read(SCRIPTS / "posting_queue.py").replace("’", "'")
    rem = read(SCRIPTS / "reminders.py")
    rows = table_rows(read(SM / "SKILL.md"))
    for phrase in ('"remind me to post the beach reel"', '"is my reminder set"', '"show my posting queue"', "\"the beach reel's ready\""):
        hit = [r for r in rows if phrase in r.split(" | ")[0]]
        case(f"exactly one row answers {phrase}", len(hit) == 1, len(hit))
        if hit:
            want = "`parts/posting-reminders.md`" if "remind" in phrase else "`parts/posting-queue.md`"   # reminders have their own part (Dec 3, round 2)
            case(f"... and it sends Claude to {want}", want in hit[0].split(" | ", 1)[1])
    case("the part no longer says the calendar dates are not built", "Not built yet" not in part and "posting dates on their calendar" not in part)
    # the page's own words, read from the page, so a change there is caught here
    said = {
        "the reel's cover line": r"reel_line:'([^']+)'", "the carousel's first-slide line": r"carousel_line:'([^']+)'",
        # (Copy caption, Copy my hook, Open my words, Write my words, "No caption yet." and the no-hook line: gone in v36, check_words_v36)
        "the can't-find-the-photos line": r"\bcant:'(I can't find[^']+)'",
        "Set a reminder to post": r"RW=\{set:'([^']+)'", "Remind me": r"yes:'([^']+)'", "I'll post it myself": r'no:"([^"]+)"',
        "Which calendar does your phone show?": r"which:'([^']+)'", "What time?": r"what:'([^']+)'",
        "the Mac's say-yes line": r"slow:' ([^']+)'", "I can't reach your Calendar right now.": r"cant:'(I can't reach[^']+)'",
        "Try again": r"again:'([^']+)'", "the trouble line": r"trouble:'([^']+)'", "Change time": r"change:'([^']+)'", "Turn off": r"off:'([^']+)'",
        "Add to my calendar": r"pc_add:'([^']+)'", "Add it again": r"pc_add_again:'([^']+)'", "Take it off my calendar": r"pc_take:'([^']+)'",
    }
    for what, pat in said.items():
        m = re.search(pat, page)
        case(f"the posting page still says: {what}", bool(m))
        if m:
            case(f"... and the part says it the same way: {m.group(1)[:60]}", m.group(1) in flat_tour, m.group(1))
    # every command the part names is one the scripts have
    have = {"posting_queue.py": set(re.findall(r'add_parser\("([a-z-]+)"\)', page)) | {"ready", "unready", "posted", "skip"},
            "reminders.py": set(re.findall(r'add_parser\("([a-z-]+)"\)', rem))}
    named = re.findall(r"`(?:python3 <scripts>/)?(posting_queue\.py|reminders\.py) ([a-z-]+)", part)
    bad = [f"{f} {c}" for f, c in named if c not in have[f]]
    case("every posting_queue.py and reminders.py command the part names exists", named and not bad, bad)
    for c in ("status", "calendars", "sync", "open", "calendar"):
        case(f"the part names reminders.py {c}", ("reminders.py", c) in named)
    # the chat cannot set a reminder: there is no such command, and the part says so (if one is ever added, say it here).
    # Choosing the calendar again is the one thing the chat can do (reminders.py calendar <name>, Nov 11).
    setter = [c for c in have["posting_queue.py"] | have["reminders.py"] if c in ("remind", "set", "on", "off", "time")]
    case("there is still no command that sets a reminder, its time, or turns it off", not setter, setter)
    case("reminders.py has the command that changes the calendar, and the part tells it: the names, their choice, then the command",
         "calendar" in have["reminders.py"] and "**Changing the calendar**" in flat and 'reminders.py calendar "<the name, exactly as listed>"' in flat
         and "never choose for them" in flat and "Changing the calendar afterwards is not built" not in flat and "I can't change which calendar yet" not in flat)
    case("the part says the chat cannot set one, and where the button is", "The chat cannot set one." in flat and "Tap the beach reel in your grid" in flat and "Set a reminder to post" in flat)
    case("reminders are offered, never assumed, each post its own time", "Offered, never assumed." in flat and "each post gets its own" in flat)
    case("never say a reminder is set before status says so", "Don't say a reminder is set until `reminders.py status` says so." in flat)
    case("the Mac's permission question: say yes, and where to turn it back on",
         "Press Allow on both" in flat and "System Settings, Privacy & Security, Automation" in flat
         and "System Settings, Privacy & Security, " in re.sub(r'"\s+"', "", rem) and "Automation" in rem)
    hist = re.sub(r"\s+", " ", read(ROOT / "docs" / "manual-history" / "parts-posting-queue.md"))   # our testing notes are history now (Dec 3 trim)
    case("the history keeps what was proven on the real Calendar and what was not", "What is proven (Dustin's Mac, Nov 11" in hist and "Not tried: saying Don't Allow" in hist)
    case("a calendar that is gone sends them to choosing another, not to a dead end", "they choose another" in flat and "there is no way to choose another yet" not in flat)
    case("the page still never offers the calendar question once one is chosen (else the part's line is wrong)",
         "mode==='cal'||(mode==='time'&&!pc&&!R.calendar)" in page and page.count("'cal')") == 0)
    case('"reminders not updated": the days are right, do not run the command again, then status and sync',
         "(reminders not updated: ...)" in flat and "Don't run the command again. It worked." in flat and "reminders.py sync" in flat
         and "(reminders not updated: " in page and "(reminders not updated: " in rem)
    case("a PC: a calendar file they add themselves, and never 'your reminder is set'",
         "a calendar file" in flat and 'Never tell a PC photographer "your reminder is set"' in flat and "None of it has been tried on a real PC yet." in flat)
    case("a PC: the alert may not come through, said plainly", "The alert may not come through." in flat and "Google Calendar" in flat)
    case("a PC: the file lines the commands print are in the part as printed",
         "waiting to be opened in your calendar app. Nothing changes on your calendar until then." in flat
         and "waiting to be opened in your calendar app. Nothing changes on your calendar until then." in page
         and "Nothing is waiting to be opened." in flat and "Nothing is waiting to be opened." in rem)
    # v39: one set of dates. Put it on my calendar is the way; from the chat, `ready` keeps the calendar's own day, and a
    # shoot the queue doesn't know needs add --kit first (dropped by the import, put back)
    case("ready to post normally comes from Put it on my calendar; from the chat the calendar's day is kept, add --kit first; never a caption",
         "point them at **Put it on my calendar**" in flat and "keeps the day it has on the calendar" in flat
         and 'a shoot it doesn\'t know yet: `posting_queue.py add --kit "<kit>"` first' in flat
         and "Never a word about a caption or a hook" in flat and 'never "Add to my queue"' not in flat)
    case("two shoots with nearly the same name: kept apart, never guess",
         "Each kit's pieces are kept apart" in flat and "Never guess." in flat
         and "could mean more than one" in flat and "could mean more than one" in page and "def kit_sid" in page)
    case("the old refusal line is nowhere in the scripts (else the part must say what to do about it)",
         not any("nearly the same name" in read(f) for f in SCRIPTS.glob("*.py")))
    stray = []
    for q in instruction_files():
        if q.name in ("posting-queue.md", "posting-reminders.md"):
            continue
        for i, ln in enumerate(_read1(q).splitlines(), 1):
            if re.search(r"reminders\.py (?:status|sync|calendars|calendar|open)\b", ln):
                stray.append(f"{rel(q)}:{i}")
    case("the calendar reminder commands are told in one place, parts/posting-reminders.md (and its PC file)", not stray, stray)


def check_whole_build():
    """The whole-build fix round (Nov 11): three promises Nicole ruled out, the PC's honest list, where things live."""
    import json
    # Nicole, v20: never say on a page that the words "sound like you". The Assistant shapes what they said like an editor would.
    banned = re.compile(r"sounds? like you|in your voice|the way you write", re.I)
    # (Nov 14: the home base's words are Nicole's v26, whole, in home_base.WORDS. Her Make posts card names
    # "reels, carousels, single photos, stories and captions"; a single post is made in the carousel designer.)
    # (Nov 17, her v28: the home page's own words moved to home.py; its step 3 says "reels, carousels, stories, and captions".)
    base = read(SCRIPTS / "home_base.py")
    cards = re.findall(r'"s3_p": "([^"]+)"', read(SCRIPTS / "home.py")) + re.findall(r'"m_lede": "([^"]+)"', base)
    case("the home base's Make posts card and screen promise no captions that 'sound like you' or are 'written the way you write'",
         len(cards) == 2 and not any(banned.search(c) for c in cards)
         # (her v34, Nov 30: Captions is off the HOME PAGE, so its line under the heading names none; the post kits
         # screen's own line still does, since the words page stays in the post kit)
         and "caption" not in cards[0] and cards[0] == "Turn your shoot into reels, carousels, and stories." and "captions" in cards[1], cards)
    case("... and name what the kit makes, in her words (v26)",
         len(cards) == 2 and all(all(w in c for w in ("reels", "carousels", "stories")) for c in cards))
    # (Nov 17, Nicole's v27 section 8) the Make posts screen says what a post kit is, and its third step happens inside the kit
    wk = re.search(r'"m_what_h": "([^"]+)",\s*"m_what_p": "([^"]+)"', base)
    # (her v35, Dec 1: that screen is the post kits page, post_kits.py: a What's a post kit? link that opens her two
    # sentences, and no steps before the kits)
    pkp = read(SCRIPTS / "post_kits.py")
    wk = re.search(r'"what": "([^"]+)",\s*"what_p": "([^"]+)"', pkp)
    case("the post kits page says what a post kit is, in her v35 words, behind a What's a post kit? link",
         wk is not None and wk.group(1) == "What's a post kit?" and wk.group(2).startswith("One place for everything you'll post from a shoot.")
         and wk.group(2).endswith("Nothing is ever posted for you.") and "return post_kits.page_html()" in base)
    hello_flat = re.sub(r"\s+", " ", read(SM / "parts" / "hello.md"))
    # (Nov 30, the review of version 11) the screen's button makes the shoot itself, so its paste step is not drawn:
    # two steps, and neither part tells anyone to paste "make my posts" on that screen
    case("hello.md knows the page's What's a post kit? link and its one + New post kit button (no steps before the kits, no line to paste), and answers \"what's a post kit?\" in her v35 words",
         "What's a post kit?" in hello_flat and "One place for everything you'll post from a shoot. Inside it you make your reels" in hello_flat and "**+ New post kit**" in hello_flat
         and "shows only to someone with no post kit yet" in re.sub(r"\s+", " ", tour(SM / "parts" / "hello.md")) and "never tell them to paste it there" in hello_flat
         and "shows the steps and the words to paste" not in hello_flat and "It's one place for everything you'll post from a shoot." not in hello_flat)
    case("photos-in.md: \"make my posts\" only brings the photos in and opens the post kit, and the screen's own button does the same with no chat",
         "The post kits screen's own button does the same for one folder with no chat" in re.sub(r"\s+", " ", read(SM / "parts" / "photos-in.md")))
    plug = json.loads(read(PLUGIN / ".claude-plugin" / "plugin.json"))["description"]
    market = json.loads(read(ROOT / ".claude-plugin" / "marketplace.json"))["plugins"][0]["description"]
    case("the plugin's one-line description promises no captions 'in your voice'", not banned.search(plug), plug)
    case("... and the marketplace's description is the same line, word for word", plug == market)
    kit_part = read(SM / "parts" / "post-kit.md")
    said = [m for m in re.findall(r'"([^"\n]+)"', kit_part) if banned.search(m)]
    case("no line the Assistant says in parts/post-kit.md promises words that 'sound like you' (v36: the rule's own mention went with the voice question)",
         said == [], said)
    pages = [f.name for f in sorted(SCRIPTS.glob("*.py")) if re.search(r"captions? (?:that )?sounds? like you|captions in your voice|captions written the way you write", read(f))]
    case("no page script promises captions that sound like them", not pages, pages)
    # (Nov 14, the home base's review round) the folder picker's button is on the Make posts screen, not the home page
    flat = lambda p: re.sub(r"\s+", " ", read(SM / "parts" / p))  # noqa: E731
    case("photos-in.md and on-a-pc.md send them to the post kits page for its + New post kit button (her v35), never to the home page, and no part still names the old button as the page's",
         "the post kits page's **+ New post kit** button opens it" in flat("photos-in.md")
         and "use the + New post kit button on the post kits page" in flat("on-a-pc.md")
         and not re.search(r"home page's \"Select the folder|Select the folder button on the home page|Make posts screen's \"Select the folder", flat("photos-in.md") + flat("on-a-pc.md") + flat("hello.md")))
    # a press on step 1 or 3 opens a screen that also lists backups and kits: it may be someone only looking
    case("hello.md: a press on the Post kits tile (See all my post kits before her v34) may only be someone looking; what they asked is answered, then home.py seen (Back up a card never shows as a press since Nov 23)",
         "may only be someone looking" in flat("hello.md") and "answer what they asked, say nothing about the press, and run `home.py seen`" in flat("hello.md")
         and "may only be someone looking" in re.sub(r"\s+", " ", read(SM / "SKILL.md")))
    # the PC's "what can't you do" list names reminders, and the PC part points at the reminder section
    pc = re.sub(r"\s+", " ", read(SM / "parts" / "on-a-pc.md"))
    lst = pc.split('## "What can\'t you do on a PC?"', 1)[-1].split("## ", 1)[0]
    case("on a PC, 'what can't you do' names posting-day reminders: a calendar file added by hand, again after any change, check the alert",
         "Posting-day reminders" in lst and "calendar file" in lst and "again after any change" in lst and "alert" in lst)
    case("the PC part points at the reminder section and never names a reminders command itself",
         "On a PC: a calendar file they add themselves" in pc and "`parts/posting-reminders.md`" in pc
         and "The words page (`parts/words.md`) and" not in pc)       # v36: no captions, so no words page on a PC either
    guide = re.sub(r"\s+", " ", read(ROOT / "docs" / "SETUP-GUIDE-PC.md")) if (ROOT / "docs" / "SETUP-GUIDE-PC.md").is_file() else None
    if guide is not None:        # the guide is not part of the installed plugin; checked where the project is
        case("the PC setup guide's 'Not on a PC yet' list names reminders too",
             "Posting-day reminders" in guide.split("### Not on a PC yet", 1)[-1][:2500])
    # where things live: the new records
    where = re.sub(r"\s+", " ", read(SM / "parts" / "where-things-live.md"))
    words_py, rem_py = read(SCRIPTS / "words.py"), read(SCRIPTS / "reminders.py")
    for name, src in (("post-words.json", words_py), ("post-words.prev.json", words_py), ("brand-homebase.md", words_py),
                      ("made.json", rem_py), ("state.json", rem_py), ("event_uid", rem_py), ("event_sig", rem_py), ("event_cal", rem_py)):
        case(f"where-things-live names {name}, and the script still uses that name", f"`{name}`" in where and f'"{name}"' in src)
    case("where-things-live names the reminders' folder, posting.json's reminder fields and the log",
         all(w in where for w in ("`reminders/`", "`posting.json`", "`remind_on`", "`remind_time`", "`logs/reminders.log`", "`last.json`")))


# ---------- the talking reel (Nicole's v23 and v24, stage E of the v24 build) ----------

def check_talking():
    # The scripts are only imported, to read their own words and names (nothing of theirs is run). The Assistant's
    # own folder is pointed at a scratch folder first, so nothing can land in the real one.
    import os
    import tempfile
    import atexit
    import shutil
    scratch = tempfile.mkdtemp(prefix="skill-text-check-")
    atexit.register(shutil.rmtree, scratch, True)
    os.environ["STUDIO_HOME"] = scratch
    os.environ["TALKING_TRANSCRIBER"] = "none"
    os.environ["TALKING_NO_REAL"] = "1"
    sys.path.insert(0, str(SCRIPTS))
    sys.path.insert(0, str(REEL / "scripts"))
    import talking            # her two rule blocks, word for word (tests/talking_rec_check.py holds them to her file)
    import talking_page
    import talking_rec
    import this_computer
    import reel_page
    core = read(SM / "SKILL.md")
    rows = table_rows(core)
    part_path = SM / "parts" / "talking-reel.md"
    case("parts/talking-reel.md exists", part_path.is_file())
    part = read(part_path) if part_path.is_file() else ""
    flat = re.sub(r"\s+", " ", part)
    flat_t = re.sub(r"\s+", " ", tour(part_path)) if part_path.is_file() else ""   # with the page's own look-up file (parts/pages/talking-reel.md)
    quoted = re.sub(r"\s+", " ", re.sub(r"(?m)^> ?", "", part))       # with the quote marks of a quoted block taken off

    # the three lines the page hands out, read from the page, so a change there is caught here
    W = talking_page.WORDS
    for k in ("cut_line", "place_line", "cut_place_line"):
        said = W[k].replace("{short}", "<shoot>")
        hit = [r for r in rows if ('"' + said + '"') in r.split(" | ")[0]]
        case(f'exactly one row answers the page\'s line "{said}"', len(hit) == 1, len(hit))
        if hit:
            named = re.findall(r"`([^`]+\.md)`", hit[0].split(" | ", 1)[1])
            case("... and it sends Claude to parts/talking-reel.md and nowhere else (on a PC, to its PC file as well)", named == ["parts/talking-reel.md", "parts/on-a-pc/talking-reel.md"], named)
        case(f'the part names the line "{said}"', ('"' + said + '"') in part)
    hit = [r for r in rows if '"set up talking reels"' in r.split(" | ")[0]]
    case('the line the page tells them to say when the Mac needs setting up ("set up talking reels") has its row too',
         len(hit) == 1 and "parts/talking-reel-setup.md" in hit[0] and "Tell the Assistant: set up talking reels." in talking_rec.line_for("no_tools"))
    case("the three lines lead nowhere else: no other row of the table takes a talking reel",
         not [r for r in rows if "talking" in r.split(" | ")[0].lower() and "parts/talking-reel.md" not in r and "parts/talking-reel-setup.md" not in r])

    # the descriptions: no new trigger words in the core's (it has no room), they are in the reel skill's
    d_core = re.search(r"^description: (.*)$", core, re.M).group(1)
    reel = read(REEL / "SKILL.md")
    d_reel = re.search(r"^description: (.*)$", reel, re.M).group(1)
    case("the core's description is as it was (no talking words squeezed into its last 8 characters)", "talking" not in d_core.lower() and len(d_core) <= 1024, len(d_core))
    case("the reel skill's description has the talking reel's trigger words, within 1,024 characters (%d)" % len(d_reel),
         len(d_reel) <= 1024 and all(x in d_reel for x in ("cut my talking reel", "place the photos in my talking reel", "set up talking reels", "make a talking reel")))
    case("...and nothing in it a strict reader stops on (a colon followed by a space, an angle bracket)", ": " not in d_reel and "<" not in d_reel and ">" not in d_reel)
    case("the reel skill points to the part near Steps 1 and 2, before Step 1",
         "<assistant>/parts/talking-reel.md" in reel and 0 < reel.find("## A talking reel is its own thing") < reel.find("## Step 1:")
         and all(('"' + W[k].replace("{short}", "<shoot>") + '"') in reel for k in ("cut_line", "place_line", "cut_place_line")))

    # rule 2 of the reel skill (decision 2b.3): "no zooms" only with its scope
    m = re.search(r"(?m)^2\. \*\*Every frame is theirs\.\*\*.*$", reel)
    rule2 = m.group(0) if m else ""
    case("the reel skill's rule 2 says no zooms or motion \"in a photo reel\", and names the talking reel's three moves as the photographer's own",
         "**In a photo reel**" in rule2 and "no zooms or motion" in rule2.split("**In a photo reel**")[-1].split("**A talking reel**")[0]
         and all(x in rule2 for x in ("Punch in", "Slow zoom", "a faster speed", "the photographer presses", "You never add one")), rule2[:300])
    bare = [ln[:140] for f in instruction_files() for ln in read(f).splitlines()
            if re.search(r"\bno zooms?\b", ln, re.I) and "photo reel" not in ln.lower()]
    case("nothing Claude reads says \"no zooms\" without saying it is about a photo reel", not bare, bare)
    case("rule 2 still keeps what nothing changes: every frame theirs, hard cuts, no transitions, no effects, nothing generated",
         all(x in rule2 for x in ("Every frame is theirs", "Hard cuts", "no transitions", "no effects", "no generated anything")))

    # her two rule blocks are the rules, word for word
    for name, block in (("cutting", talking.RULES), ("photo", talking.PHOTO_RULES)):
        want = re.sub(r"\s+", " ", block).strip()
        case(f"Nicole's {name} rules are in the part word for word, as the engine prints them", want in quoted, want[:80])
    case("the part says the commands print the rules every time, and to follow what they print",
         "every time" in flat and "`show` prints Nicole's cutting rules and `photos` prints her photo rules" in flat and talking_rec.cmd_show and talking_rec.cmd_photos)

    # each command the part names is one the script takes
    src = read(SCRIPTS / "talking_rec.py")
    cmds = re.findall(r"python3 <scripts>/talking_rec\.py (\w+)", part)
    case("every talking_rec.py command the part names is a command (show, cut, photos, place, status, setup, and listen since v34)",
         set(cmds) == {"show", "cut", "photos", "place", "status", "setup", "listen"} and all(('"%s"' % c) in src for c in set(cmds)), sorted(set(cmds)))
    case("the part opens the page with talking_page.py open, in the pane, never Chrome",
         'python3 <scripts>/talking_page.py open' in part and hasattr(talking_page, "cmd_open") and "Never Chrome" in part and "mcp__ccd_view__show_pane" in part)
    # talking_page.py open finds the shoot as every other command does (talking_rec.find -> kit.find_kit), so two
    # shoots matching is its exit 1 too; the part once said never to read open's 1 that way
    import inspect
    import kit as kit_for_find
    case("the part says talking_page.py open answers 'more than one shoot' as the other commands do, as the code does",
         "TR.find(a.words)" in inspect.getsource(talking_page.main)
         and "kitmod.find_kit(words)" in inspect.getsource(talking_rec.find)
         and "could mean more than one" in inspect.getsource(kit_for_find.find_kit)
         and "`talking_page.py open` finds the shoot the same way as the others, so it too answers 1 with the line that says the words fit more than one shoot" in flat
         and "`open` answers 1 with a STOP when the shoot isn't in Your Content or its photos couldn't be numbered. Never read those" not in flat
         and 'For `open`, an exit 1 means "more than one shoot" only when its line says so.' in flat)
    case("the part's Saved lines are the commands' own",
         "Saved: 4 cuts. The reel is now 28.4 seconds of talking. The page shows it in a few seconds." in flat
         and 'say(f"Saved: {n} cuts. The reel is now {secs:.1f} seconds of talking. The page shows it in a few seconds.")' in src
         and "Saved: 12 photo stretches, 21 photos. The page shows them in a few seconds." in flat
         # since v33 a place may hold videos: her line word for word when there is none, ours when there is
         and 'what = (f"{n} photo stretches, {m} photos" if not nv else' in src
         and 'say(f"Saved: {what}. The page shows them in a few seconds.")' in src
         and "Saved: 14 stretches, 21 photos and 2 videos." in flat
         and "f\"{n} stretches, {m} photos and {nv} video{'s' if nv != 1 else ''}\")" in src)
    case("the part's two STOP lines are the commands' own", ("`STOP: " + talking_rec.THEIR_CUTS.split(". ")[0] + ".`") in part
         and ("`STOP: " + talking_rec.THEIR_PHOTOS.split(". ")[0] + ".`") in part and talking_rec.PHOTOS_PLACED in flat)
    spots = re.search(r"The spots, as the page names them: (.*?)Stretches go in order", flat)
    all_w = talking_page.page_words()                    # hers and ours: the circle's name is ours (her v34 names none)
    case("the spots (her four, and the circle since v34), in the script's order, each with the page's own name for it",
         bool(spots) and re.findall(r"`(\w+)` is \"([^\"]+)\"", spots.group(1))
         == [(s, all_w["spot_" + s]) for s in talking_rec.PLACE_SPOTS], spots and spots.group(1)[:200])
    # v33 and v34 (Nov 30): the part says what the page now does by itself, and what is and is not proven
    case("v33: the part says the script is cut by rule the moment it is made, that nobody has to ask, and what a rule cannot catch",
         "The Assistant cuts it every single time" in flat and "## The first cut, by rule" in part
         and "What a rule cannot catch" in flat and "Never call the first cut finished or perfect." in flat
         and "Never tell them to copy a line so that it gets cut: it is cut already." in flat
         and talking_rec.FIRST_CUT is True)
    case("v33: place takes Footage videos by key and start point, chosen by what they say; when it can't tell, it asks",
         '"v"' in part and '"from"' in part and "ask them, one short question, and never guess" in flat
         and "place takes photos only" not in part and "place takes photos only" not in src
         and "Photos only:" not in part)
    case("v34: the pauses close by the sound; an older reel is as it was until `listen`; never cut a word to close a pause",
         "## The pauses" in part and "So never cut a word to close a pause." in flat and "talking_rec.py listen" in part
         and "is exactly as it was" in flat and hasattr(talking_rec, "cmd_listen"))
    case("v34: the circle is named as the page names it, and the part says nobody has seen it in CapCut",
         ("**" + all_w["spot_circle"] + "**") in part and "nobody has seen one of ours open in CapCut yet" in flat
         and "click the small clip, Mask, Circle" in flat)

    # the things the assistant never does
    for what, words in (
        ("--replace only after asking, every time", ("`--replace` goes on a command only after they have said yes", "Only on Replace them, run the same command again with `--replace`",
                                                     "Only on Replace them all, run again with `--replace`", "ask every time")),
        ("the place step goes to shared/curating.md first", ("Read `curating.md` in the plugin's `shared` folder first, every time", "${CLAUDE_SKILL_DIR}/../../shared/curating.md")),
        ("never a zoom, a speed or a caption word", ("You never add a zoom, never change a speed, and never touch a caption word", "you have no command for them")),
        ("never \"the script is ready\" before status says so", ("Never say the script is ready, or that anything is on the page, before a command says so", "answered from `status`")),
        ("the setup talk: through talking_rec.py setup, Apple's window in the core's own words", ("`talking_rec.py setup --check`", "click Install, then Agree. It takes five to ten minutes. Tell me when it says it's done.")),
        ("xcode-select --install never without their yes", ("**Never run `xcode-select --install` without their yes:**",)),
        ("cuts and stretches through a file in the scratchpad", ("go through a file in your scratchpad", "never on the command line and never in their folders")),
        ("the assistant never clicks a system box", ("You never click it, and you never use computer control on any system box or on System Settings", "The Mac never asks twice".lower())),
        ("an empty cut is a cut", ('{"cut": [], "why": []}',)),
        ("cut first, then place", ("Cut first, all the way through to its Saved line, then place", "Do the whole cut first")),
        ("what is not proven yet", ("## Not proven yet, honestly", "has run on one Mac only", "Three talking reels have been made and opened in CapCut", "Slow zoom looked smooth on a steady clip", "Any language but English")),
        ("Make it in CapCut is theirs, on the page", ("You have no command to press it for them", "A project already in CapCut is never changed")),
        ("several clips at once is theirs to press, and rule 3 stands",
         ("Holding Command (Ctrl on a PC) and clicking another adds it", "holding Shift and clicking picks every clip from the one clicked last to that one",
          "Slow zoom on clips that sit side by side becomes one long zoom across all of them", "one Undo takes that whole press back",
          "rule 3 stands, and you still have no command for a zoom or a speed", "tell them how to make them one",
          "nobody has yet pressed it by hand or opened a joined zoom in CapCut")),
        ("Speed and Zoom are a small menu each (Dustin, Nov 13), and no line still speaks of chips on the timeline",
         ("Speed and Zoom are a small menu each", "To take a zoom off, they choose None.", "Both are grey until a clip is picked")),
        ("How much and How fast (Dustin, Nov 13) are theirs to press too: the rows are said in the page's own words, no command sets them, and nobody has watched an eased zoom in CapCut",
         ("**How much** (Subtle, Medium, Strong)", "**How fast**", "Quick push", "Whole clip", "the menu stays open for both",
          "these are theirs to press: you have no command for them (rule 3)", "nobody has watched an eased zoom in a real CapCut project yet")),
    ):
        look = flat_t if what.startswith(("several clips", "Speed and Zoom", "How much")) else flat   # the page's own words are in the look-up file
        miss = [w for w in words if w not in look and w not in look.lower()]
        case(f"the part: {what}", not miss, miss)
    case("the part: the word chip is nowhere in it (the timeline has menus now)", "chip" not in flat.lower(), [m.start() for m in re.finditer("chip", flat.lower())][:3])
    case("(the core's own words for Apple's window are still the ones the part borrows)", "click Install, then Agree. It takes five to ten minutes." in core)
    case("where the Mac's switch is, the part says as the page does", "Privacy & Security, then Speech Recognition" in flat and "Privacy & Security, then Speech Recognition" in talking_rec.line_for("refused")
         and "then Keyboard, and switch on Dictation" in flat and "then Keyboard, and switch on Dictation" in talking_rec.line_for("dictation_off"))
    case("the part reads a stop of the setup from the script's own lines", "Not possible here" in src and "Not possible here" in flat and "Nothing to set up: it is ready." in src
         and "Nothing to set up: it is ready." in flat and "STOP: a talking video is being turned into a script right now" in flat
         and "a talking video is being turned into a script right now" in src)
    case("the part reads status from the script's own lines", all(x in src and x in flat for x in ("No script yet", "No video has been turned into a script yet", "exported again since its script was made")))
    case("the photographer has no gender in the part, and nothing of a client's", not re.search(r"\b(she|he|her|his|him)\b", re.sub(r"Nicole's|her photo rules|\"Her .*?baby\"|her older kids[^\"]*", "", quoted.replace(re.sub(r"\s+", " ", talking.RULES).strip(), "")), re.I)
         , re.findall(r".{30}\b(?:she|he|her|his|him)\b.{30}", re.sub(r"Nicole's|her photo rules", "", quoted.replace(re.sub(r"\s+", " ", talking.RULES).strip(), "")), re.I)[:3])

    # stage E's review: each of these was a finding, and each check fails with its fix taken out
    # the hand test (Nov 12, macOS 27.2): the Mac's box names "Assistant Transcriber" and its buttons are Don't Allow
    # and Allow, so the part and the page name that app and that button, and nothing says the box is unseen
    case("the part names what the Mac's real box names: Assistant Transcriber, and its button, Allow (never \"The Assistant\" as the app the Mac asks about)",
         "Assistant Transcriber may use Speech Recognition" in flat and "The Assistant may use" not in flat and "switch on The Assistant" not in flat
         and "switch on Assistant Transcriber" in flat and "Press Allow in that box" in flat and "Press Allow in that box" in talking_rec.OUR_JOB_WORDS["asking"][0]
         and "press Allow when the Mac asks" in flat and "ay yes in that box" not in flat,
         re.findall(r".{20}(?:The Assistant may use|switch on The Assistant|ay yes in that box).{20}", flat))
    case("the part no longer says nobody has seen the Mac's box, or that turning talking into words has never run",
         "Nobody has seen the Mac's real box" not in flat and "has never run" not in flat and "Nobody has opened a talking reel" not in flat
         and "seen Nov 12 on macOS 27.2" in flat and "Not tried: Don't Allow and the way back" in flat)
    case("the box's \"sent to Apple\" sentence: the part answers as the page does (what the Assistant asks for), and neither says nothing leaves the computer",
         "Speech data from this app will be sent to Apple to process your requests." in flat and "only asks your Mac to do it by itself" in flat
         and "I only ask your Mac to do it by itself" in talking_rec.APPLE_NOTE and "Never say nothing is sent" in flat
         and "nothing leaves" not in flat and not re.search(r"nothing leaves|never sent|is not sent|isn't sent", talking_rec.APPLE_NOTE),
         re.findall(r".{20}nothing leaves.{20}", flat))
    case("the replace-my-cuts question never uses \"mine\" for two people: [Keep my cuts], not [Keep mine]", "[Keep my cuts] [Replace them]" in flat and "[Keep mine]" not in flat)
    case("the part goes by the line, not the exit number, and names setup's and open's own exits as the scripts give them",
         "Go by the line, not the exit number" in flat and "`setup` has exits of its own: 3 with its STOP" in flat and "1 with \"Not possible here\"" in flat
         and "it also answers 1 with a STOP when the shoot isn't in Your Content" in flat and "never read that 1 as \"more than one shoot\"" in flat
         and re.search(r"being turned into a script right now.*?return 3", src, re.S) and re.search(r"Not possible here.*?\n\s+return 1", src)
         and "Exit 1: the words fit more than one shoot" not in flat)
    case("a second run of the same file asks them nothing, and the part says so (place too)",
         "changes nothing and asks nothing" in flat and "sent again, is the one thing that doesn't stop" in flat and "before you ask them anything" in flat)
    case("a full bring-back is their own work, in the part as in the script", "Bringing back every word you cut is their own work too" in flat)
    case("show and photos both end with the exported-again note, and both flows in the part stop on it",
         flat.count("If it ends with a line starting `NOTE: their talking video was exported again`, stop here") == 2
         and talking_rec.EXPORTED_AGAIN.startswith("NOTE: their talking video was exported again")
         and src.count("EXPORTED_AGAIN +") == 2)
    case("the part quotes the who-places-them question as the page has it: a heading, then the question",
         ('the heading "' + W["who_h"] + '", and under it "' + W["who_say"] + '"') in flat)
    case("arriving from the reel skill, the part's <scripts> and its core are named on both sides",
         "where it writes `<scripts>`, that is `<assistant scripts>` here" in reel and "`<assistant>/SKILL.md`, which you read first if you haven't this conversation" in reel
         and "`<scripts>` is what it calls `<assistant scripts>`" in flat and "read `<assistant>/SKILL.md` first" in flat
         and "../../shared/curating.md`" not in part.replace("${CLAUDE_SKILL_DIR}/../../shared/curating.md`", ""))

    # the door, in what Claude reads
    arr = re.sub(r"\s+", " ", tour(SM / "parts" / "arrange.md"))   # the card's words are the page's, in the look-up file
    case("parts/arrange.md names the chooser's Talking to camera card (v27) in her words, as a link and not a choice",
         ('"' + reel_page.KIND_WORDS["kind_talk_b"] + '"') in arr and ('"' + reel_page.KIND_WORDS["kind_talk_s"] + '"') in arr
         and "is a link, not a choice" in arr and "changes nothing on the reel page" in arr and "`parts/talking-reel.md`" in arr)

    # the PC: they work there with one add-on, asked for once; off both "can't" lists
    pc = read(SM / "parts" / "on-a-pc.md")
    pcflat = re.sub(r"\s+", " ", pc)
    guide = read(ROOT / "docs" / "SETUP-GUIDE-PC.md")
    pctalk = read(SM / "parts" / "on-a-pc" / "talking-reel.md")
    pctflat = re.sub(r"\s+", " ", pctalk)
    case("on a PC, the talking part's own file: the page's line whole, the question only through addons.py, adding only on their yes, in the background",
         this_computer.TALKING_SETUP_PC in pctflat and "addons.py\" check talking" in pctflat and "addons.py\" add talking" in pctflat
         and pctflat.index("check talking") < pctflat.index("On yes") < pctflat.index("add talking") and "[Yes, add it (recommended)] [Not now]" in pctflat
         and "Never run anything until they have said yes" in pctflat and "pip install" not in pctflat)
    case("... Windows' own protection is never to be switched off for it, and `setup` there never adds anything",
         "never suggest switching off anything of Windows' own protection" in pctflat and "they never add anything" in pctflat)
    case("... each line the page can stop with on a PC is answered there, and nothing anywhere still says talking reels aren't on a PC",
         all(x in pctflat for x in (this_computer.TALKING_STOPPED_PC[:27], this_computer.TALKING_MEMORY_PC[:36], "That took too long"))
         and not [p.name for p in list((SM / "parts").rglob("*.md")) + [SM / "SKILL.md", ROOT / "docs" / "SETUP-GUIDE-PC.md"]
                  if re.search(r"(?i)talking reels aren.t on a PC", read(p))])
    cant = pc[pc.index('## "What can\'t you do on a PC?"'):pc.index("## Your grid and posting-day reminders")]
    case("\"What can't you do on a PC?\" no longer lists talking reels, and says they work with an add-on",
         "\n> - Talking reels" not in cant and "Talking reels work too, with an add-on of their own (`parts/on-a-pc/talking-reel.md`)" in cant)
    not_yet = guide[guide.index("### Not on a PC yet"):]
    not_yet = not_yet[:not_yet.index("\n> ")]
    case("the PC guide's \"Not on a PC yet\" no longer lists talking reels", "Talking reels" not in not_yet)
    said = re.findall(r"(?m)^> - ([^.]+)\.", cant)
    listed = re.findall(r"(?m)^- \*\*([^*]+?)\.?\*\*", not_yet)
    case("the two lists name the same gaps, in the same order", [re.sub(r"\W+", " ", x).lower().strip()[:18] for x in said] == [re.sub(r"\W+", " ", x).lower().strip()[:18] for x in listed], (said, listed))

    # where things live: every name there is one the scripts use
    live = read(SM / "parts" / "where-things-live.md")
    import talking_make
    import transcribe
    names = {"Talking": talking_rec.TALKING, "talking-job.json": talking_rec.JOB, "talking-job.lock": talking_rec.JOB_LOCK,
             "talking-make-job.json": talking_rec.MAKE_JOB, "talking-make-job.lock": talking_rec.MAKE_JOB_LOCK,
             "talking-make-status.json": talking_rec.MAKE_STATUS, "talking-make.json": talking_make.PLAN_FILE,
             "talking-make.lock": talking_make.MAKE_LOCK, "turn.lock": talking_rec.TALK_TURN, "built.json": transcribe.BUILT,
             "permission.json": transcribe.PERMISSION, "Assistant Transcriber.app": transcribe.APP_NAME}
    case("where-things-live names every talking file, and each name is the script's own (%d)" % len(names),
         not [k for k, v in names.items() if k != v or ("`" + k + "`") not in live], [k for k, v in names.items() if k != v or ("`" + k + "`") not in live])
    for n in ("talking.json", "talking.prev.json", "talking.lock", "talking-words.json", "talking/<video key>/preview.mp4", "talking/facts.json",
              "talking.damaged-<date>-<time>.json", "~/.studio/talking/", "older/", "work/<job>/", "~/.studio/logs/talking.log"):
        case(f"where-things-live names {n}", ("`" + n + "`") in live)
    case("...and the scripts still keep them there", all(x in src for x in ('"talking.json"', "talking.prev.json", "talking.lock", "talking-words.json", "preview.mp4", "facts.json", "talking.damaged-"))
         and str(talking_rec.LOG).replace("\\", "/").endswith("logs/talking.log") and talking_rec.TALK_HOME.name == "talking" and talking_rec.WORK.name == "work")
    case("the part says what status says once they have changed the photos the assistant placed, in status's own words (stage G)",
         "changed on the page since you placed them: ask before replacing them" in flat and "(changed on the page since you placed them: ask before replacing them)" in src)
    # the stage G fix round: the files the first pass left unnamed, and the honest line about a job cut off
    more = {"talking-words.prev.json": talking_rec.WORDS_PREV, "made-again": talking_rec.MADE_AGAIN}
    case("where-things-live names the words as they were before, and the made-again mark, by the script's own names",
         not [k for k, v in more.items() if k != v or ("`" + k + "`") not in live], more)
    for n, has in (("talking-words.lock", '"talking-words.lock"'), ("talking/facts.lock", '"facts.lock"'),
                   ("talking/<video key>/preview.unusable-<date>-<time>.mp4", "preview.unusable-")):
        case(f"where-things-live names {n}, and the scripts still use that name", ("`" + n + "`") in live and has in src + read(SCRIPTS / "reel_page.py"))
    case("where-things-live says the unusable small copy is kept and counts toward the room on the drive", "kept, never deleted; it counts toward the same room on the drive" in live)
    flat_live = re.sub(r"\s+", " ", live)
    case("where-things-live no longer says a job's sound is always removed when the job ends: a job cut off leaves it until the Assistant next sees the job is gone",
         "removed when the job ends. Nothing of the photographer's is kept there" not in flat_live
         and "A job cut off outright (a power cut, a force quit) can't tidy up" in flat_live and "clear_stale_work()" in src.split("def settle(", 1)[1].split("\ndef ", 1)[0]
         and "shutil.rmtree(WORK / jid" in src.split("def _watchdog(", 1)[1].split("\ndef ", 1)[0])
    case("where-things-live says the small copies are kept, and how big they can get", "kept on purpose" in live and "1.3 GB" in live)
    case("where-things-live says the earlier edits and what a --replace replaced are kept", "`earlier`" in live and "`replaced`" in live and "the last 12" in live)

    # Nicole's v27 (Nov 17, Lane C): Fix a word, Open CapCut and + Add more photos are the photographer's, on the page; the
    # part tells the assistant what they are, in the page's own words, and that it never presses or fixes for them
    case("the part tells Fix a word in the page's own words (double-click, Fix the words, Enter, Undo fix, the hover line) and that the assistant never fixes one (rule 3)",
         all(x in flat_t for x in ("A word the Mac misheard they fix themselves", "**" + W["sel_fix"] + "**", "double-click it", "type the right words, Enter",
                                 W["fix_back"] + " puts the heard word back", "You fixed this. It was heard as", "You never fix a word for them (rule 3)",
                                 "Double-click the word on the page and type the right one."))
         and W["sel_fix"] == "Fix the words" and W["fix_back"] == "Undo fix" and W["fixed_title"].startswith("You fixed this. It was heard as"))
    case("rule 3 still says the assistant never touches a caption word, and that the photographer can, on the page",
         "never touch a caption word" in flat and "never fix, tidy or reword one (they can, on the page" in flat)
    case("the part says the fixed word is simply the word to show and photos, and that status counts the fixes and never names them, as the script does",
         "`show` and `photos` print the fixed word as the word; `status` says how many they fixed, never which" in flat
         and "how many words they fixed on the page (never which: rule 3)" in flat and talking_rec.FIXED_COUNT.strip().startswith("Words fixed on the page:"))
    case("the part tells Open CapCut as the page has it (beside Make it in CapCut once made, and in the result box that names the project), with no command for it",
         ("**" + W["open_capcut"] + "**") in flat and "beside Make it in CapCut once this talking reel has been made, and in the result box" in flat
         and "You have no command for that either" in flat and "free from capcut.com" in flat and "free from capcut.com" in W["capcut_missing"]
         and ('"' + W["made_h2"] + '", which names the project to click') in flat and W["open_capcut"] == "Open CapCut")
    case("the part tells + Add more photos as the page has it (the photo pop-up's footer, the Photos folder, new photos at the end), and that every photo keeps its number",
         ("**" + W["add_photos"] + "**") in flat and "sits in the photo pop-up's footer" in flat_t and "opens the shoot's Photos folder" in flat
         and "show up in the grid at the end, with the next numbers" in flat_t and "**Every photo keeps its number**" in flat
         and "run the sheet command again before you place" in flat and W["add_photos"] == "+ Add more photos")
    case("...and the numbering the part promises is the one the code keeps (reel.py number_photos: the next after the highest ever given, a photo gone keeps its number unused)",
         "a photo that is gone keeps its number unused" in flat and "after the highest ever given" in flat
         and "nxt = max(before.values(), default=0) + 1" in read(REEL / "scripts" / "reel.py") and "def number_photos(photos, before):" in read(REEL / "scripts" / "reel.py"))
    v27 = [ln for ln in part.splitlines() if ln.startswith(("- **Fixing a misheard word", "- **+ Add more photos**", "**Open CapCut**"))]
    case("the three v27 paragraphs are there and say the Assistant, never Claude (the app's own name stays where the part names the Claude app's pane)",
         len(v27) == 3 and not any("Claude" in ln for ln in v27), [ln[:60] for ln in v27])


# ---------- Nicole's v26: sets of stories, and the assistant choosing a story's photos ----------

# ---------- Nicole's v27: the assistant choosing a carousel's photos (Lane B, stage 1) ----------

def check_carousel_v27():
    arr = read(SM / "parts" / "arrange.md")
    part = _secs(arr, "## Laying out the slides: the designer")
    flat = " ".join(part.split())
    arr_t = " ".join(tour(SM / "parts" / "arrange.md").split())   # with parts/pages/arrange.md, where the page's own words are
    look = read(SM / "parts" / "pages" / "arrange.md")
    part_page = _secs(look, "## The designer (carousel)") if "## The designer (carousel)" in look else ""
    part_t = " ".join((part + "\n" + part_page).split())
    design = read(SCRIPTS / "design.py")
    page = read(SCRIPTS / "design_page.py")
    skill = read(SM / "SKILL.md")
    where = read(SM / "parts" / "where-things-live.md")
    case("carousel v27: SKILL.md has a row for the line pasted from the carousel designer, word for word, pointing at the designer's section",
         '| a line pasted from the carousel designer: "Pick my carousel photos for <shoot>" (and "..., and follow my note").' in skill
         and '| `parts/designer.md`, "Laying out the slides: the designer" |' in skill)
    # (v36 fix round: on a single post's designer the line is the library's, never kit.py sheet / design.py fill there)
    case("v36 fix round: the carousel row sends a single post's designer line to the library, never to kit.py sheet or fill on Single posts",
         'On a single post\'s carousel or stories designer the line is "Pick from my library: <their words>" or "Pick from my library for <the post\'s name>": that is the library row below, never `kit.py sheet` or `design.py fill` on the Single posts kit' in skill)
    case("carousel v27: the two commands are in the designer's command block, as design.py has them",
         'design.py note "<kit>" [--design <id>]' in part and 'design.py fill "<kit>" --photos 3,8,12 [--design <id>] [--replace]' in part
         and 'sub.add_parser("note"' in design and 'sub.add_parser("fill"' in design and 'sub.add_parser("story-note"' in design)
    case("carousel v27: the page's line and its button are named as the page has them",
         '**"Pick my carousel photos for <shoot>"** (and "..., and follow my note")' in part and '**"Let the Assistant choose the photos"**' in part
         and 'ASK_LINE_CAROUSEL = "Pick my carousel photos"' in page and 'ASK_BUTTON = "Let the Assistant choose the photos"' in page)
    case("carousel v27: the five steps mirror the stories' (note, the closer look with curating.md, the shape each frame wants, fill in the frames' order, the page shows it by itself)",
         "1. `design.py note \"<kit>\"`" in part and "2. `kit.py sheet \"<kit>\"`, then `ideas.py closer \"<kit>\"`" in part and "shared/carousels.md" in part and "3. Give each frame a photo of the shape it wants" in part
         and "4. `design.py fill \"<kit>\" --photos N,N,N --design <id>`" in part and "The open page shows your pick by itself" in part)
    case("carousel v27: choosing is the assistant's job, the note is theirs and comes first, never pretend (v39: the order is carousels.md's and curating.md's)",
         "Choosing and ordering the photos is your job (rule 11); the note is theirs and outranks your taste" in flat and "the way `../../shared/carousels.md` and `curating.md` say" in flat
         and "never pretend" in flat)
    case("carousel v27: with no empty frame a laid-out design is left alone and the assistant names what to press; --replace only when they asked; the words are theirs",
         "**With no empty frame**" in part and "one with its own layout you leave alone, adding no slides and replacing nothing" in flat and "press Take the photo out" in flat and "+ Add slides" in flat
         and "that is `--replace`" in flat and "`fill` changes photos only: it never adds, changes or removes a text box" in flat)
    case("carousel v27: a rerun is harmless and the design before is kept, as design.py has it",
         "the very same command again answers `SAME:`" in flat and "the design before your pick is kept beside it" in flat and "changes nothing then" in flat and "def _pick_there(" in design)
    case("carousel v27: where-things-live names the three fields on a carousel design's record and the two commands",
         "A carousel design's record (`designs/<id>.json`) may hold the same three (`ask`, `asked`, `filled_by`; read with `design.py note`, filled with `design.py fill`)." in " ".join(where.split()))
    case("carousel v27: the stories' section says its two commands are the same two with --kind stories",
         "(`story-note` and `story-fill` are `design.py note` and `design.py fill` with `--kind stories`" in " ".join(arr.split()))
    case("carousel v27: no leftover says the carousel's designer takes no note or has no such button",
         not re.search(r"carousel[^.]*\b(no|never)\b[^.]*\bnote\b[^.]*assistant", flat, re.I) and "a carousel's page has neither" not in read(SCRIPTS / "design_js_ask.py"))
    # Open folder (B15) and the three collages (B7c), as the part names them
    case("carousel v27: the designer's folder button is \"Open folder\" in both sections, with her not-yet line, and no leftover \"Open the Carousel folder\" said of the designer",
         'with an "Open folder" button on the same line' in part_t and "Press Save slides first and it's made for you." in part_t
         and 'with "Open folder" on the same line' in arr_t and "Press Save stories first and it's made for you." in arr_t
         and '"Open the Carousel folder" button on the same line' not in part and '"Open the Stories folder"' not in arr)
    case("carousel v27: the three story collages are named among the stories' templates", "**Playful mosaic**, **Mood board** and **Overlapping collage**" in arr_t)
    pc = read(SM / "parts" / "on-a-pc.md")
    case("carousel v27: the PC part says the button's new name and its answer on a PC", '"Open folder" opens File Explorer' in pc and "Your Carousel folder is open in File Explorer." in pc and "Open the Carousel folder" not in pc)
    # the page's v27 buttons (B8 to B17), named in the part as the page has them, so the assistant points at the button and does nothing from the chat
    core_js = read(SCRIPTS / "design_js_core.py")
    save_js = read(SCRIPTS / "design_js_save.py")
    crop_js = read(SCRIPTS / "design_js_crop.py")
    view_js = read(SCRIPTS / "design_js_view.py")
    sect = part.split("**The photo inside its frame, several photos at once, one slide on its own, and more photos.**", 1)
    case("carousel v27: the designer's section has the paragraph for her v27 page buttons, before Adding slides", len(sect) == 2 and "**Adding slides, and the templates" in sect[1])
    para = " ".join(sect[1].split("**Adding slides, and the templates", 1)[0].split()) if len(sect) == 2 else ""
    # the buttons themselves are in the look-up file's paragraph of the same name (parts/pages/arrange.md)
    sect_page = part_page.split("**The photo inside its frame, several photos at once, one slide on its own, more photos.**", 1)
    para += " " + (" ".join(sect_page[1].split("**Adding slides, and the templates", 1)[0].split()) if len(sect_page) == 2 else "")
    # + Add photos and its numbers, for both designers, moved to parts/designer-shared.md (Dec 3, round 2)
    para += " " + " ".join(_secs(read(SM / "parts" / "designer-shared.md"), "## More photos").split())
    for words, src in (("Show the whole photo", "whole: 'Show the whole photo'"), ("Crop", "btn: 'Crop'"), ("Keep the frame's shape", "Keep the frame\\'s shape"), ("Done", "done: 'Done'"),
                       ("Even them out", "even: 'Even them out'"), ("Same size", "sameSize: 'Same size'"), ("Line up tops", "tops: 'Line up tops'"), ("Remove them", "removeThem: 'Remove them'"),
                       ("Use this photo", "viewUse: 'Use this photo'"), ("Put it in the selected frame", "viewPut: 'Put it in the selected frame'"),
                       ("Save just this slide", "saveOne: 'Save just this slide'"), ("Save just one slide", "saveOneAny: 'Save just one slide'")):
        case(f"carousel v27: the part names the page's button as the page has it: {words}", f"**{words}**" in para or f'"{words}"' in para, words)
        case(f"carousel v27: ... and the page has it: {words}", src in core_js + save_js + crop_js + view_js, src)
    case("carousel v27: the part says a single slide's name and that nothing else changes (not the kit page, the queue or the design), as design.py has it, which sends no line to the assistant",
         '"Beach carousel 1 - slide 03 updated.jpg"' in para and '"... updated 2.jpg"' in para and "not which set the kit page and the posting queue show, not the design" in para
         and 'ONE_NAME = "{base} - slide {i:02d} updated.jpg"' in design and "add_waiting" not in design.split("def _finish_one(")[1].split("def _one_words(")[0])
    case("carousel v27: the part tells the assistant what to say for \"I just want to save number 3\" (Nicole, Nov 15), naming the button",
         "then press Save just slide 3 beside Save slides" in para and "Slide 3 on its own" in para and "on its own:" in design)
    case("carousel v27: the part says + Add photos opens the Photos folder, new photos join the end with the next numbers, every number stays, a removal still asks for Reload, and kit.py sheet keeps the numbers",
         "**+ Add photos**" in para and "numbered after the last" in para and "every photo that was there keeps its number" in para and "stops the page until Reload" in para
         and "`kit.py sheet \"<kit>\"` keeps every number" in para and "never number a shoot's photos any other way" in para and "--before" in read(SCRIPTS / "kit.py"))
    case("carousel v27: her line for photos that joined is quoted as the page says it", '"2 new photos in, at the end of your photos (#31\u201332)."' in para
         and "' new photo' + (k === 1 ? '' : 's') + ' in, at the end of your photos (#'" in read(SCRIPTS / "design_js_ask.py"))
    case("carousel v27: the stories' section carries the same in a story's words: Save just this story, the single story's name, + Add photos",
         "**Save just this story** / **Save just story N**" in arr_t and '"Beach stories - 03 updated.jpg"' in arr_t and "Story 3 on its own" in arr and 'STORY_ONE_NAME = "{base} - {i:02d} updated.jpg"' in design)
    case("carousel v27: where-things-live names the single slide's record (`one`, `again`), its file name beside the set, and that kit.json is untouched",
         "A press of Save just this slide leaves a record of the same shape with `one`, the slide's number, and `again`" in " ".join(where.split())
         and "\"<the set's name> - slide 03 updated.jpg\"" in where and "nothing in `kit.json` changes for it" in where)
    case("carousel v27: the PC part says + Add photos' lines name File Explorer and that a single slide's name is held to the 260 characters",
         '"+ Add photos" opens the shoot\'s Photos folder in File Explorer too' in pc and "Your Photos folder is open in File Explorer. Drag your finished photos in, and they show up here at the end." in pc
         and 'A slide saved on its own ("Save just slide 3") is held to the same 260 characters' in pc)


def check_stories_v26():
    arr = read(SM / "parts" / "arrange.md")
    part = _secs(arr, "## Making stories: the stories designer")
    flat = " ".join(part.split())
    look = read(SM / "parts" / "pages" / "arrange.md")   # the page's own words are in the look-up file
    flat_t = flat + " " + " ".join((_secs(look, "## The stories designer") if "## The stories designer" in look else "").split())
    design = read(SCRIPTS / "design.py")
    page = read(SCRIPTS / "design_page.py")
    case("stories: a shoot's stories come in sets, and nothing says there is only one design any more",
         "**A shoot's stories come in sets**" in part and "My story sets" in part and "+ New set of stories" in part and "has **one** stories design" not in arr
         and "one stories design" not in read(SM / "parts" / "where-things-live.md"))
    case("stories: the two commands of the assistant's pick are in the part, as design.py has them",
         'design.py story-note "<kit>" [--design <id>]' in part and 'design.py story-fill "<kit>" --photos 3,8,12 [--design <id>] [--replace]' in part
         and 'sub.add_parser("story-note"' in design and 'sub.add_parser("story-fill"' in design and '"--replace"' in design)
    case("stories: the part says which set a command takes (Copy pressed, or changed, last), that a rerun is harmless, and the record's name for it; design.py has all three",
         "the set they pressed Copy on, or changed, last" in part and "the very same command again answers `SAME:`" in part
         and "already in the set" in part and "`asked`, the time they last pressed Copy there" in read(SM / "parts" / "where-things-live.md")
         and "def _post_asked(" in design and "def _pick_there(" in design and '"/design-asked"' in design)
    case("stories: the page's line and its button are named as the page has them",
         '"Pick my story photos for <shoot>"' in part and '"..., and follow my note"' in part and '"Let the Assistant choose the photos"' in part
         and 'ASK_BUTTON = "Let the Assistant choose the photos"' in page and 'ASK_LINE = "Pick my story photos"' in page)
    case("stories: choosing is the assistant's job, the note is theirs and comes first, the closer sheets and never photo by photo",
         "Choosing and ordering the photos is your job (rule 11); the note is theirs and outranks your taste" in flat and "Never photo by photo" in flat and "once per shoot" in flat
         and "never pretend" in flat)
    case("stories: --replace only when they asked; a refusal changes nothing; the set before is kept",
         "only when they asked you to choose again" in flat and "changes nothing then" in flat and "the set before your pick is kept beside it" in flat)
    case("stories: the assistant never touches the words (rule 11), also when the note asks for words",
         "**You never touch the words.**" in part and "it never adds, changes or removes a text box, and neither do you" in flat and "The words are yours" in flat
         and "**The words on a story are theirs.**" in part)
    case("stories: the template words are placeholders the assistant never fills in; the editing queue fills nothing in the window any more (v36), and its code stays unused",
         "Any words on a story are theirs to write, and you never fill them in" in flat and "nothing in the window fills itself from the editing queue" in flat
         and "fills its list by itself from their editing queue" not in flat
         and 'QUEUE_CLOSING = "If your shoot is on here, your gallery is on its way."' in design and 'QUEUE_CANT = "I can\'t reach your editing queue right now."' in design)
    case("stories (v36): the window is laid out like the carousel's, her four sections and their cards named in her order; the retired sets named as gone; the guides' new name, Redo and the x on a label are in the part; the old name of the tick is gone",
         all(x in flat_t for x in ("The window is laid out like the carousel's", "**Start with**", "**Blank story**", "**One photo per story**", "**Editorial borders**", "**Single stories**",
                                 "**One with a border**", "**Two up**", "**Three strips**", "**Four**", "**Six**", "**Nine**", "**Twelve**", "**Playful mosaic**", "**Mood board**", "**Overlapping collage**",
                                 "**Your templates**", "**Starter templates**", "**The full story**", "**Collage story**", "**Sneak peek**",
                                 "**Gallery delivered, Seamless swipe, Grid to full and My editing queue are no longer offered**", "\"Show Instagram's guides\"", "**Redo** sits beside Undo",
                                 "has a small x that removes that story, even an empty one")) and "Show Instagram's buttons" not in arr
         and "four stories for delivery day" not in flat)
    whole = " ".join(tour(SM / "parts" / "arrange.md").split())   # (v36: the logo and the single post's designer are in the carousel's section, above the stories'; the page's words in the look-up file)
    case("designer (v36): Your logo is in the part: beside Brand colors, kept once for every shoot, a click puts it on, drawn whole, not a frame, the x keeps the file, our two lines, no chat command",
         all(x in whole for x in ("**Your logo.**", "Beside Brand colors in the slides' row", "`<studio>/brand-logos/`", "up to six", "never written over and never deleted",
                                 "**a click puts it on the slide**", "about a third of the slide wide", "Your logo. Drag it where you want it, or pull a corner to size it.", "**Put it back**",
                                 "drawn whole inside its box, never cropped", "it is not a photo frame", "That logo is over 2 MB even made smaller.", "Your logo can't be read right now, so nothing was saved.",
                                 "there is no chat command for it")))
    case("designer (v36): the vault's empty Added to my vault group is not drawn; a single post's designer shows its own photos, From your library, and the standing kit's empty design",
         "with nothing there the group is not drawn" in whole and "**A single post's designer.**" in whole
         and "**that post's own photos**" in whole and "**From your library** under the tray" in whole and "the one kit allowed an empty numbered list" in whole)
    case("stories: Save stories names a set after the set, and the kit shows the set saved last",
         "named after the set" in flat and "shows the set that was saved last as the stories" in flat)
    case("stories: an open page takes the pick by itself; otherwise open that set by its id", "The open page shows your pick by itself" in flat
         and 'design.py open "<kit>" --kind stories --design <id>' in flat)
    case("where-things-live.md: the note and who filled a set are named, and a saved set is named after the set",
         "`ask`, the note they wrote for you" in read(SM / "parts" / "where-things-live.md") and "`filled_by`" in read(SM / "parts" / "where-things-live.md")
         and '"<the set\'s name> - 01.jpg"' in read(SM / "parts" / "where-things-live.md"))


def check_several_reels():
    """Several reels from one shoot (Nicole's v25, stage G of the v26 build): the instructions say what the scripts do."""
    arr = read(SM / "parts" / "arrange.md")
    part = arr.split("**Several reels from one shoot", 1)[1].split('**"Look through my footage for <shoot>"**', 1)[0]
    flat = " ".join(part.split())
    rp, kit, foot, tr = read(SCRIPTS / "reel_page.py"), read(SCRIPTS / "kit.py"), read(SCRIPTS / "footage.py"), read(SCRIPTS / "talking_rec.py")
    case("several reels: the bar is named as the page has it (Your reels, + Start a new reel, Rename), with her default names",
         "**Your reels**" in part and "**+ Start a new reel**" in part and "**Rename**" in part and '"Reel 1", "Reel 2"' in part
         and '"reels_label": "Your reels"' in rp and '"reels_new": "+ Start a new reel"' in rp and 'REEL_FIRST = "Reel 1"' in rp)
    case("several reels: a new reel is blank on \"I'll drag them in myself\", with every clip found; every reel fully separate; the folders are the shoot's",
         "\"I'll drag them in myself\" with nothing in it, no pick of yours, footage not chosen, no song, and every clip you have found for the shoot, as found" in flat
         and "**Every reel is fully separate:**" in part and "Nothing done in one reel changes another." in flat and "shared by all its reels" in flat)
    case("several reels: every command acts on the reel open on the page and says which; the part names each command's way to name another, as the scripts have them",
         "**Every command acts on the reel that is open on the page**" in part and "each of them says first which reel it is about" in flat
         and '--for-reel "Reel 2"' in part and 'footage.py scan "<kit>" --reel "Reel 2"' in part and 'footage.py moments "<kit>" --file <file> --reel "Reel 2"' in part
         and 'reel_page.py show "<kit>" --reel "Reel 2"' in part and 'reel_page.py make "<kit>" --reel "Reel 2"' in part
         and 'reel_page.py direct "<kit>" --reel "Reel 2"' in part
         and '"--for-reel"' in kit and 'x.add_argument("--reel"' in foot and rp.count('.add_argument("--reel"') == 4)
    case("several reels: the chat's reels command, as reel_page.py has it, in the part and in the part's command block",
         'reel_page.py reels "<kit>" --new [--name "Kitchen"]' in flat and '--rename "Reel 2" --to "Kitchen"' in flat and '--open "Reel 1"' in flat
         and 'python3 <scripts>/reel_page.py reels "<kit>" [--new [--name "<name>"] | --open "<reel\'s name>" | --rename "<reel\'s name>" --to "<name>"]' in arr
         and 'sub.add_parser("reels"' in rp and all(('rl.add_argument("%s"' % a) in rp for a in ("--new", "--name", "--open", "--rename", "--to")))
    case("several reels: a pasted line that names a reel is checked against the reel open on the page first",
         "run `reel_page.py note \"<kit>\" --reel \"Kitchen\"` first: it checks that the reel named is the one open on the page" in flat
         and "say which reel your pick went to" in flat and 'sub.add_parser("note"' in rp)
    case("several reels: a new reel has no pick until they ask, and a pick puts it on Let the Assistant choose (v39)",
         "Pick for it only when they ask" in flat and 'saving your pick puts it on "Let the Assistant choose"' in flat and "tell them to press it" not in flat)
    case("several reels: a reel is never removed, said plainly; two reels never share a name (the scripts refuse it)",
         "**A reel can never be removed** (nothing is deleted)" in part and "Two reels of one shoot never share a name" in flat and "NAME_TAKEN" in read(SCRIPTS / "reels.py"))
    case("several reels: CapCut's projects are named for the shoot and the reel (v38); each reel's mixes are its own",
         'a project is named for the shoot and the reel ("Beach · Kitchen", then "Beach · Kitchen (2)")' in flat and 'the first one made is "<shoot> reel"' not in flat
         and "def mix_number(" in rp)
    reel = read(REEL / "SKILL.md")
    case("several reels: the reel skill says so in a paragraph and sends to the part",
         "**A shoot can have several reels.**" in reel and '`--for-reel "<reel\'s name>"` saves it for another' in " ".join(reel.split())
         and '"Several reels from one shoot"' in reel)
    talk = " ".join(read(SM / "parts" / "talking-reel.md").split())
    case("several talking reels: the bar, a new one at step 1, each its own, --reel on the five commands, her refusal line word for word, never removed",
         "**Your talking reels**" in talk and "**+ Start a new talking reel**" in talk and "A new one starts at step 1 with no video chosen" in talk
         and '"Talking reel 1", "Talking reel 2"' in talk and "`status`, `show`, `cut`, `photos` and `place` act on the one open on the page" in talk
         and 'add `--reel "<its name>"`' in talk and "I'm still turning your video into a script. Give it a minute, then try again." in talk
         and 'STILL_SCRIPT = "I\'m still turning your video into a script. Give it a minute, then try again."' in tr and "Rename always works" in talk
         and "A talking reel can never be removed" in talk and 's.add_argument("--reel"' in tr)
    where = " ".join(read(SM / "parts" / "where-things-live.md").split())
    case("where-things-live.md names the list of reels in both records, every clip found, and where the first reel's pick stays",
         "the others wait in `versions`" in where and "`current` naming the open one" in where and "`moments_found` is every clip found for the shoot" in where
         and "the first reel's pick of yours stays in `kit.json`" in where and where.count("wait in `versions`") == 2
         and '"moments_found"' in foot and "REEL_KEYS" in rp)


def check_photographer_picks():
    """The photographer picks (Nicole's v25, sections 3 and 10; stage H of the v26 build): nothing is picked until
    they ask, the photo note is read first and followed, and "make my posts" only brings the photos in and opens
    the post kit. The instructions say what the page and the scripts do, in the page's own words."""
    rp, kitsrc, foot = read(SCRIPTS / "reel_page.py"), read(SCRIPTS / "kit.py"), read(SCRIPTS / "footage.py")
    arr, kitp, photos = read(SM / "parts" / "arrange.md"), read(SM / "parts" / "post-kit.md"), read(SM / "parts" / "photos-in.md")
    reel, cur, core = read(REEL / "SKILL.md"), read(PLUGIN / "shared" / "curating.md"), read(SM / "SKILL.md")
    flat = lambda t: " ".join(t.split())  # noqa: E731
    words = dict(re.findall(r'^    "(not_picked|photo_ask_b|photo_for|photo_note)": "([^"]+)"', rp, re.M))
    case("the page's four lines are in reel_page.PICK_WORDS (the not-picked line, the box's title, the line to copy, its ending)", len(words) == 4, sorted(words))
    not_picked, box = words.get("not_picked", "?"), words.get("photo_ask_b", "?")
    case("arrange.md and post-kit.md quote the page's not-picked line word for word", ('"' + not_picked + '"') in flat(arr) and ('"' + not_picked + '"') in flat(kitp))
    case("arrange.md and the reel skill name the note box by its title on the page", box in flat(arr) and box in flat(reel) and box in flat(cur))
    case("arrange.md gives the line as the page builds it: the reel's name only with several reels, 'and follow my note' only with a note",
         '**"Pick my reel photos for <shoot>"**' in arr and '**", and follow my note"**' in arr and '"Pick my reel photos for Beach, Kitchen, and follow my note"' in arr
         and words.get("photo_for") == "Pick my reel photos for {short}" and words.get("photo_note") == ", and follow my note")
    para = arr.split('**"Pick my reel photos for <shoot>"** (and', 1)[-1].split("\n\n", 1)[0]
    case("arrange.md: the pasted line is answered in order: reel_page.py note first, the note decides, the pick saved for that reel only",
         para.index('reel_page.py note "<kit>"') < para.index("**The note decides what may go in.**") < para.index("**for that reel only**")
         and "It changes nothing." in para and '--for-reel "<name>"' in para and "A pick for one reel never changes another." in para)
    case("... pick only what the note allows, never widen it, never fill in; ask when nothing fits",
         "Pick only what it allows" in para and "never widen it" in para and "never fill in with photos it leaves out" in para and "ask one short question" in para)
    case("... it is the only time a reel's photos are picked, and the marking rule still holds then",
         "**It is the only time you pick a reel's photos**" in para and "about a third Longer, about a quarter Quicker" in para)
    case("the command the instructions name is the script's: reel_page.py note, with --reel, and it prints the note word for word",
         'sub.add_parser("note"' in rp and 'nt.add_argument("--reel"' in rp and "word for word" in rp.split("def cmd_note", 1)[1].split("\ndef ", 1)[0])
    case("kit.py picks says the note again after a reel pick is saved (and the instructions lean on it)",
         "_say_photo_note(kit, later)" in kitsrc and "prints their note again after" in flat(arr) and "prints their note again after it saves" in flat(reel))
    case("arrange.md opens with who chooses: the photographer, and the assistant only when asked (her words)",
         '**The photographer chooses; you pick only when they ask.**' in arr
         and "Choosing and ordering the photos is your job and stays so. These pages are how the photographer moves things after you have picked" not in arr)
    case("arrange.md: opening the reel page is not a reason to pick, and there is a line to say when nothing was picked",
         "**Opening the page is not a reason to pick:**" in arr and "**When you have not picked** (the usual case):" in arr
         and "put your photos in, add your song, and press Make my reel" in arr)
    case("arrange.md: the carousel is picked only when they ask", "**Pick the carousel only when they ask you to**" in arr)
    # the post kit: "make my posts" only brings the photos in and opens the post kit
    steps = kitp.split("**Then, in order, without stopping:**", 1)[-1].split("**Only when they ask", 1)[0]
    case("post-kit.md: making a kit only numbers the photos and opens the kit page: no pick, no build, no question",
         "**This step is only the numbering: don't read the sheets and don't pick.**" in steps and "2. **Nothing is picked here.** No `kit.py picks`" in steps
         and "no `kit.py build` as part of a kit" in steps and "**The reel is not made here**" in steps)
    case("... none of the kit's steps runs kit.py picks or kit.py build as a command to do",
         not re.search(r"^\d\. `kit\.py (picks|build)", steps, re.M))
    case("post-kit.md: no question when a kit starts, about the shoot or how they write; what they say unasked is still kept through a file",
         "**No question when a kit starts" in kitp and "Don't ask them to tell you about the shoot, and don't ask how they write." in kitp
         and "tell me about this shoot. Who they are, what the day was like" not in kitp and "**If they tell you about the shoot anyway, unasked, keep it word for word.**" in kitp
         and "kit.py told \"<kit>\" --text-file" in kitp)
    case("post-kit.md: the voice question is retired with the captions (v36), never asked at a kit", "**The voice question is retired with the captions.**" in kitp and "never when a kit is made" not in kitp)
    case("post-kit.md says it in her words, and what to say when the kit opens promises no pick",
         "the choosing is theirs" in kitp and "Nothing is picked yet" in kitp
         and "Never add a pick, a caption or an offer to choose for them to that" in kitp)
    case("post-kit.md: the picks and the plain pieces are still there, only when they ask",
         "**Only when they ask: your pick for the carousel, and the plain singles, stories and cover.**" in kitp and "None of this is part of making a kit." in kitp
         and "`kit.py build \"<kit>\"`" in kitp)
    case("post-kit.md: \"I'm done with the shoot\" ends on the kit page too: nothing picked, no question",
         "**Nothing is picked or made in the chat, and there is no question about the shoot**" in kitp.split("## The post kit", 1)[0])
    case("photos-in.md: \"make my posts\" only brings the photos in and opens the post kit",
         '**"Make my posts" only brings the photos in and opens the post kit' in photos and "Don't read the photos to pick, don't ask about the shoot, don't write anything." in photos
         and "you pick them only if they ask" in photos)
    case("kit.py start's own next-step line no longer sends the assistant to a question or a pick",
         "Nothing is picked or made until they ask." in kitsrc and "Next: the question, then kit.py sheet." not in kitsrc)
    case("the reel skill: they choose; Step 2 runs only when they ask, their note first",
         '**They choose which photos go in**' in reel and "## Step 2: when they ask for your pick, curate the set and put it on the page" in reel
         and "**Nothing is picked until they ask.**" in reel and "**Their note first.**" in reel and "**Pick only what the note allows**" in reel
         and "**Stop here and open the page unless they asked for your pick:**" in reel and "(your main job)" not in reel)
    case("the reel skill: a footage look is not a reason to pick photos, and footage.py says the same",
         "don't pick photos because they asked for a footage look" in reel and "If the shoot has no reel pick yet, do Step 2 first." not in reel
         and "Pick the photos first, exactly as for a reel with no footage" not in foot and "Find the moments only" in foot)
    case("curating.md: you choose only when they ask; their photo note decides what may go in; the marking rule stays for when you do",
         "**You choose only when they ask.**" in cur and "**Their photo note decides what may go in.**" in cur
         and "mark its rhythm: every reel, fully" in cur and "When the photos are much alike, keep it fast" in cur)
    case("the core's rule: choosing is the assistant's when it is asked of it; the sneak peeks always",
         "**Choosing and ordering photos is yours, when it is asked of you:**" in core and "**nothing is picked until they ask**" in core
         and "you pick its photos only when they ask" in core)
    case("hello.md's first-time explanation of Make posts no longer says the assistant picks the photos",
         "you pick the photos; each piece's caption" not in read(SM / "parts" / "hello.md") and "you pick only when they ask" in read(SM / "parts" / "hello.md"))
    case("canva.md: the Canva fill is never run by itself when a kit is made", "never by itself when a kit is made" in read(SM / "parts" / "canva.md"))
    case("where-things-live.md names the note in the reel page's record", "`photo_ask`" in read(SM / "parts" / "where-things-live.md") and '"photo_ask"' in rp)
    said = [ln[:140] for name, t in (("arrange", arr), ("post-kit", kitp), ("photos-in", photos), ("reel", reel))
            for ln in t.splitlines() if re.search(r"\bClaude\b", ln) and re.search(r"hasn't picked|which photos you'd like", ln)]
    case("the page's lines are quoted as the page has them: 'the Assistant', never 'Claude'", not said, said)


def check_trim_and_select():
    """Select several photos like Lightroom (Nicole's v25, section 8), and the footage editor that replaced her v25
    Trim panel (her v27, section 3; Lane A's stage 3). Both are the page's own: the instructions say what the page
    does, in the page's words, and that the assistant has no command for either; naming their clips is the
    assistant's (the reel skill's section "Name my clips")."""
    rp = read(SCRIPTS / "reel_page.py")
    arr, pc = " ".join(read(SM / "parts" / "arrange.md").split()), " ".join(read(SM / "parts" / "on-a-pc.md").split())
    reel, core = " ".join(read(REEL / "SKILL.md").split()), read(SM / "SKILL.md")
    arr_t = " ".join(tour(SM / "parts" / "arrange.md").split())   # the page's own words are in the look-up file
    words = dict(re.findall(r'^    "(sel_longer|sel_quicker|sel_neither|sel_out|sel_clear|sel_add|editor_no_stills_pc)": "([^"]+)"', rp, re.M))
    ed = dict(re.findall(r'^    "(ed_h3|ed_footage|ed_make|ed_in|ed_out|ed_add|ed_clear|ed_zoom|ed_whole|clips_wl|use|in_reel|play_clip|not_named|desc_say|desc_line)": "([^"]+)"', rp, re.M))
    case("the page's words for selecting several and for the editor are in reel_page.py (7 and 16 of them)", len(words) == 7 and len(ed) == 16, (sorted(words), sorted(ed)))
    case("the v25 Trim panel is off the page (TRIM_PANEL = False), its code kept behind the switch", "TRIM_PANEL = False" in rp and "if TRIM_PANEL:" in rp)
    case("arrange.md names the editor's parts as the page shows them: Your footage, Footage, Make a clip, Start here, End here, Add clip, Clear, Your clips, Zoom in, Show the whole video",
         all(("**" + ed[k] + "**") in arr_t for k in ("ed_h3", "ed_footage", "ed_make", "ed_zoom", "ed_whole", "clips_wl", "use", "in_reel"))
         and all(ed[k] in arr_t for k in ("ed_in", "ed_out", "ed_add", "ed_clear")) and "**Add clip**" in arr_t, [k for k in ed if ed[k] not in arr_t])
    case("arrange.md says how a clip is made (the orange stretch that grows, End here, the ends and the middle, 1 to 15 seconds, Add clip) and what happens after Add clip",
         all(x in arr_t for x in ("Start here turns orange and plays", "orange striped stretch grows", "End here makes it solid", "drag an end to trim it", "the middle to slide it",
                                "a clip is 1 to 15 seconds", "dashed with \"✓ Added\"", "the clip just added is never changed")))
    case("arrange.md: a click on a card opens the clip, a drag across a clip only scrubs, a trimmed clip keeps its name, the assistant has no command that trims, makes or removes a clip",
         all(x in arr_t for x in ("A click on a card opens that clip in the editor", ed["play_clip"], "Dragging across a clip on the timeline only scrubs; a plain click picks it"))
         and all(x in arr for x in ("A trimmed clip keeps a name it was given", "You have no command that trims, makes or removes a clip", "The old ✂ Trim button on a card is gone")))
    case("arrange.md names YOUR PICK, Not named yet and the Name my clips line, and sends the naming to the reel skill",
         "**YOUR PICK**" in arr_t and ("**\"" + ed["not_named"] + "\"**") in arr and ("**\"" + ed["desc_say"] + "\"**") in arr_t and ("**\"" + ed["desc_line"].replace("{short}", "<shoot>") + "\"**") in arr
         and 'the reel skill\'s section "Name my clips"' in arr)
    case("the reel skill has the section Name my clips: picks, read each sheet once, a short plain name (never a name, a feeling), no about, describe, the page shows them",
         '## Name my clips: "Name my clips for <shoot>"' in reel and "footage.py picks" in reel and "Read each sheet once" in reel and "Never a person's name, a feeling, an occasion" in reel
         and 'refuses an "about"' in reel and "footage.py describe" in reel and "Never write a clip's name into the reel page's records any other way" in reel)
    case("the reel skill's footage look names any unnamed picks at its end, and sends the moments to Your clips (not Select your clips)",
         "Then name any clips of their own that aren't named yet" in reel and 'under "Your clips" in the footage editor' in reel and "Select your clips" not in reel)
    case("the core table sends Name my clips to the reel skill", '| "Name my clips for <shoot>"' in core and 'the reel skill\'s "Name my clips"' in core)
    case("arrange.md: selecting several, key by key (click, Shift-click, Cmd-click or Ctrl-click on a PC, Escape), and a drag moves the whole selection in order",
         all(x in arr_t for x in ("a click on a photo in the order selects it", "Shift-click selects everything between it and the last one clicked",
                                "Cmd-click (Ctrl-click on a PC) adds or drops one", "Escape lets them all go",
                                "Dragging any selected photo moves the whole selection to where it lands, in order", "a tag on it says how many photos are moving")))
    bar = "**%s, %s, %s, %s** and **%s**" % tuple(words.get(k, "?") for k in ("sel_longer", "sel_quicker", "sel_neither", "sel_out", "sel_clear"))
    case("arrange.md names the bar's five buttons as the page has them, and Add them to the end below", bar in arr_t and ("**" + words.get("sel_add", "?") + "**") in arr_t, bar)
    case("arrange.md: in All your photos a plain click still adds or takes out; one press of Undo takes a whole batch back; a selection is the page's own",
         "a plain click still adds a photo or takes it out" in arr_t and "one press of Undo takes the whole batch back" in arr_t and "you can't see it and nothing saves it" in arr)
    case("on-a-pc.md: without the video helper the editor's gap is named honestly, in the page's own line (no pictures along the timeline), Start here and End here, and clips can't be named",
         ('"' + words.get("editor_no_stills_pc", "?") + '"') in pc and "**Start here**, **End here** and **Add clip** work on it" in pc and "Use this moment" not in pc
         and "can't see your clips to name them" in pc and "Naming their clips" in pc and "works as on a Mac once the video helper (imageio-ffmpeg) is there" in pc)


def check_songs_v25():
    """Songs (Nicole's v25, section 5; stage J of the v26 build): a short song starts after a glitchy opening, a
    replaced recording gets its sound taken again, and Remove this song (her v27, built Nov 17, Lane E's E12):
    the instructions say the page's button moves a song, and a recording's sounds, to the computer's own Trash,
    never a delete, Put Back brings it back, a song in the Photos folder stays, and the assistant has no command
    for it and never moves a song itself."""
    rp = read(SCRIPTS / "reel_page.py")
    tc = read(SCRIPTS / "this_computer.py")
    arr, where = " ".join(read(SM / "parts" / "arrange.md").split()), " ".join(read(SM / "parts" / "where-things-live.md").split())
    reel = " ".join(read(REEL / "SKILL.md").split())
    gone = re.search(r'^    "song_gone": "([^"]+)"', rp, re.M)
    case("the short-song line is 40 seconds in reel_page.py, and the gap is hers (-50 dB, 0.3 s, the first 12 seconds) in sound.py",
         "SHORT_SONG_FROM_TOP = 40 " in rp and all(x in read(REEL / "scripts" / "sound.py") for x in ("LEAD_NOISE_DB = -50.0", "LEAD_GAP = 0.3 ", "LEAD_WITHIN = 12.0")))
    arr_t, reel_t = " ".join(tour(SM / "parts" / "arrange.md").split()), " ".join(tour(REEL / "SKILL.md").split())   # with the look-up files
    for name, t, t_t in (("arrange.md", arr, arr_t), ("the reel skill", reel, reel_t)):
        # (v37, v39: no automatic start any more, a song plays from its very beginning; Trim takes a glitchy opening off)
        case(f"{name}: a song starts at its very beginning, and Trim takes a glitch or a silence off (the page picks no start by itself)",
             "starts at the song's very beginning" in t and ("**Trim this song**" in t or "**✂ Trim** beside the song" in t)
             and "silent gap" not in t and rp.count("short_song_start(") == 1)
        case(f"{name}: a replaced recording's sound is taken again as \"<name> sound 2.m4a\", the first never written over, the recording listed once",
             '"<name> sound 2.m4a"' in t and "never written over" in t and "shows the recording once" in t)
        # (v37, Dec 2: Remove this song only takes the song off the post kit's list; nothing goes to the Trash; Undo right after)
        case(f"{name}: Remove this song is the page's button, and (v37) it only takes the song off the list: nothing moved, nothing to the Trash, Undo brings it back",
             "**Remove this song**" in t and "only takes the song off" in t and "nothing goes to the Trash" in t and "Undo" in t
             and "Move it to the Trash?" not in t and "Put Back" not in t and "no button for that yet" not in t)
        case(f"{name}: the reel that had it picked goes back to no song, and a reel whose song's file is gone says her line when opened",
             'goes back to "no song picked yet"' in t_t and ('"' + (gone.group(1) if gone else "?") + '"') in t_t)
        case(f"{name}: the file stays where it is, in their Music folder, and the page's own line says so",
             "Music folder" in t and "The song itself is still in the Music folder." in t_t and '"song_off": "Taken off your list. The song itself is still in the Music folder."' in rp)
        case(f"{name}: the assistant has no command for it, never moves, renames or deletes a song itself, and points at the button",
             "You have no command for it" in t and "never move, rename or delete a song or a recording yourself" in t and "point at the button" in t)
    case("the route exists: POST /reel-song-remove in reel_page.py's list, and (v37) Remove only takes the song off the list: no Trash from remove_song",
         '"/reel-song-remove"' in rp and "def remove_song(body):" in rp and "this_computer.trash_many(paths, music_dir(kit))" not in rp and "def trash_many(paths, inside):" in tc)
    case("her four page lines and her two server lines are in reel_page.WORDS, word for word",
         all(x in rp for x in ('"song_remove": "Remove this song"', '"song_sure": "Move it to the Trash?"', '"song_removing": "Removing…"',
                               '"song_trashed": "Moved to the Trash. To get it back, open the Trash in Finder and choose Put Back."',
                               '"song_not_here": "That song isn\'t in this shoot\'s folder anymore."',
                               '"song_cant_trash": "I couldn\'t move that song to the Trash. Drag it out of the shoot\'s Music folder in Finder instead."')))
    case("where-things-live.md says a removed song is only taken off the kit's song list (v37): song-list.json's off, nothing to the Trash",
         "**Remove this song**" in where and "is only taken off that post kit's song list" in where
         and "`song-list.json`" in where and "`song-list.prev.json`" in where and "nothing goes to the Trash" in where and "def change_song_list(" in rp)
    case("arrange.md gives the page's own line for a picked song that is gone", bool(gone) and ('"' + gone.group(1) + '"') in arr_t, gone and gone.group(1))
    case("where-things-live.md names the note of which recording each sound came from, and what is in it",
         "`reel-sounds.json`" in where and "`reel-sounds.prev.json`" in where and "`reel-sounds.lock`" in where and "a hash of its first megabyte, never a path" in where
         and 'SOUNDS = "reel-sounds.json"' in rp and 'SOUNDS_PREV = "reel-sounds.prev.json"' in rp and 'SOUNDS_LOCK = "reel-sounds.lock"' in rp)
    case("where-things-live.md: \"sound 2\" up to 99, none written over, and a sound with no line goes by the files' times",
         'up to 99' in where and "SOUND_SPARES = 98 " in rp and "goes by the files' times" in where)


def check_queue_v25():
    """The post kit and the posting queue with several reels, captions optional (Nicole's v25, sections 6 and 7;
    stage K of the v26 build): the instructions say what the pages say, and name commands that exist."""
    sys.path.insert(0, str(SCRIPTS))
    import kit
    pq = read(SCRIPTS / "posting_queue.py")
    rem = read(SCRIPTS / "reminders.py")
    post = " ".join(read(SM / "parts" / "posting-queue.md").split())
    kitp = " ".join(read(SM / "parts" / "post-kit.md").split())
    arr, where = " ".join(read(SM / "parts" / "arrange.md").split()), " ".join(read(SM / "parts" / "where-things-live.md").split())
    K = kit.KIT_WORDS
    post_t, kitp_t = " ".join(tour(SM / "parts" / "posting-queue.md").split()), " ".join(tour(SM / "parts" / "post-kit.md").split())   # with the look-up files
    for name, t in (("posting-queue.md", post), ("post-kit.md", kitp)):
        case(f"{name} no longer says Add to my queue needs a caption, or asks about one (v36: no captions)", "only works once the piece is made and has its caption" not in t
             and "once it is made and has its caption" not in t and "write its caption first" not in t and K["nocap_title"].format(piece="reel") not in t)
    case("post-kit.md: step 2 is locked only until the piece is made, in the page's own words (v39: Put it on my calendar)", ('"' + K["need_made"].format(piece="reel") + K["locked"] + '"') in kitp_t
         and '"' + K["ready"] + '"' in kitp_t and "**" + K["step_queue"] + "**" in kitp_t and "Its caption can come later" not in kitp)
    case("the chat's ready can name which reel, and the command takes it", '`posting_queue.py ready "beach reel" --reel "White Backdrop"`' in post
         and 'sp.add_argument("--reel"' in pq and "def reel_piece_for(" in pq)
    case("posting-queue.md: from the chat a reel that isn't made is refused (the page takes it as a Draft), and never pick one for them",
         "A reel not made in CapCut yet is refused there (on the page it can go on the calendar unmade, as a Draft)" in post and "never pick one for them" in post
         and "isn't made in CapCut yet" in pq)
    case("posting-queue.md: the chat's name for a reel's post", '"<shoot> reel (<reel name>)"' in post and "({p['reel_name']})" in pq)
    case("posting-queue.md and post-kit.md: step 2's rows and each reel's place, in the page's own words (v39: the calendar's)",
         all("Ready · on your calendar Fri, Dec 18" in t for t in (post_t, kitp_t)) and K["c_on"].format(day="Fri, Dec 18") == "on your calendar Fri, Dec 18"
         and all(K[k] in post_t for k in ("c_made_not", "r_not", "c_put")) and K["which_title"] not in post_t + kitp_t)
    case("posting-queue.md: the reel cover picker in her words", all(x in post_t for x in ('"From your reel, in the order it plays"', "**+ Use a different photo**",
                                                                                         '"Any other photo from the shoot"', "**Hide the other photos**"))
         and all(("'" + x + "'") in pq for x in ("From your reel, in the order it plays", "+ Use a different photo", "Any other photo from the shoot", "Hide the other photos")))
    case("posting-queue.md says what a reminder's notes hold (v36: the cover line only, no caption), as reminders.py writes it",
         "its notes hold only the cover to choose" in post and "No caption and no hook go in" in post and "NO_CAPTION" not in rem.split("def notes", 1)[1].split("def signature", 1)[0])
    case("posting-queue.md: each reel is its own post with its own day; no reel has words (v36)",
         "Each is its own post on the calendar, with its own day, grid photo and reminder" in post and "one caption and one set of hooks for the shoot's reels" not in post
         and "**No words anywhere.**" in post)
    case("arrange.md points a second reel at its own place in the queue", '`posting_queue.py ready "<shoot> reel" --reel "<name>"`' in arr)
    case("where-things-live.md names what a reel's piece carries", "`version`" in where and "`reel_name`" in where and "`...-reel-v2`" in where
         and 'x["version"], x["reel_name"] = ' in pq)


def check_trash_helper():
    """The Trash helper (Nicole's v27, Nov 17; Lane E's E11): parts/where-things-live.md says nothing of the
    photographer's is ever deleted, that the one door out is the computer's own Trash (the Recycle Bin on a PC)
    through this_computer.py, names the way back in Nicole's words, and gives the assistant no command for it."""
    where = " ".join(read(SM / "parts" / "where-things-live.md").split())
    tc = read(SCRIPTS / "this_computer.py")
    case("where-things-live.md says nothing of the photographer's is ever deleted, and the Assistant keeps no Trash of its own",
         "never delete a file or a folder of the photographer's" in where and "keeps no Trash of its own" in where)
    case("where-things-live.md names the computer's own Trash and the Recycle Bin as the one door out, through this_computer.py's trash",
         "Finder's Trash on a Mac, the Recycle Bin on a PC" in where and "`this_computer.py`'s `trash`" in where and "the only door" in where
         and "def trash(path, inside):" in tc)
    case("where-things-live.md says what the door refuses, in the helper's own terms (a link, a path outside the one folder, a drive with no Trash, never a delete)",
         "refuses a link, a path outside the one folder it is told to work in, and a drive with no Trash, and it is never a delete" in where)
    case("the way back is Nicole's line on a Mac (TRASH_BACK) and ours on a PC, in where-things-live.md word for word",
         "open the Trash in Finder and choose Put Back" in where and "open the Recycle Bin in File Explorer and choose Restore" in where
         and '"open the Trash in Finder and choose Put Back"' in tc and '"open the Recycle Bin in File Explorer and choose Restore"' in tc)
    case("the assistant has no chat command that moves anything to the Trash, and asked to delete says it never deletes",
         "You have no chat command that moves anything to the Trash" in where and "say you never delete" in where)
    case("this_computer.py's own words name no Claude and no path", "Claude" not in tc[tc.index("TRASH_WORD ="):tc.index("def trash_for_tests")])


def check_watch_direct_broll():
    """Nicole's v27, Lane A's stage 4: Watch your reel before you make it, Would you like to direct this edit? and
    B-roll on the page. The reel skill has the section "Edit my reel" (read the direction, arrange within it, set
    it up with reel_page.py direct, say what was arranged), the core table sends the line there, arrange.md says
    the two steps in the page's words and that the watch step is the page's (not the assistant's), the make takes
    --variation and --song-start, and where-things-live.md names direct, onscreen and the preview's folder."""
    rp = read(SCRIPTS / "reel_page.py")
    arr, where = " ".join(read(SM / "parts" / "arrange.md").split()), " ".join(read(SM / "parts" / "where-things-live.md").split())
    reel, core = " ".join(read(REEL / "SKILL.md").split()), read(SM / "SKILL.md")
    arr_t, reel_t = " ".join(tour(SM / "parts" / "arrange.md").split()), " ".join(tour(REEL / "SKILL.md").split())   # with their look-up files (the page's words)
    words = dict(re.findall(r'^    "(direct_h2|direct_b|direct_for|direct_note|watch_h2|pv_part|pv_mix|pv_undo|pv_redo|pv_make|os_wl|os_save|sum_broll)": "([^"]+)"', rp, re.M))
    case("the page's words for the direct step, the watch step and B-roll are in reel_page.py (13 of them)", len(words) == 13, sorted(words))
    case("the reel skill has the section Edit my reel: read the direction with note, follow it exactly, never widen it, the style that fits, a moment not on a card is a look for that moment only, reel_page.py direct, say what was arranged",
         '## Edit my reel: "Edit my reel for <shoot>[, <reel>], and follow my direction"' in reel and "reel_page.py note" in reel and "follow it exactly, never widen it" in reel
         and "a footage look for that moment only" in reel and "reel_page.py direct" in reel and "--style first|reveal|backforth|bookends --clips" in reel
         and "Never write the style, the clips or the order into the reel page's records any other way" in reel and "Say in two lines what you arranged" in reel)
    case("the reel skill says the watch step is the page's: press play on the page, Try another mix, Undo; never describe a cut you haven't seen the plan of",
         "**Watch your reel before you make it.**" in reel and "press play on the page to watch it" in reel and "Another part of this song" in reel and "Try another mix" in reel
         and "never \"make it\"" in reel and "You never describe a cut you haven't seen the plan of" in reel)
    case("the reel skill's make takes --variation and --song-start, and says what they are", "[--variation N] [--song-start S]" in reel and "`--variation N` is which mix" in reel and "`--song-start S` where the song starts" in reel)
    case("the reel skill says what B-roll is (clips only, no photos, Words on screen, into CapCut as plain text) and what Save my video does (the finished MP4 in the shoot's Reels folder, never over the first, counts as made, no command of yours, the PC gap)",
         "B-roll is a kind of reel with no photos" in reel and "Words on screen" in reel and "plain text over the whole reel" in reel
         and "**Save my video** is the main button of a B-roll reel's watch step" in reel and "not built yet" not in reel and "isn't ready yet" not in reel
         and "Saving your video, with your song and words. This takes about a minute." in reel_t and "in this shoot's Reels folder. It's ready to post." in reel_t
         and "**Open the folder**" in reel_t and "never over the first" in reel and "A saved video counts as made" in reel and "You have no command for it" in reel
         and "saving a finished video isn't on a PC yet" in reel and "Videos saved from the page" in reel)
    case("the core table sends Edit my reel to the reel skill", '| "Edit my reel for <shoot>[, <reel>], and follow my direction"' in core and 'the reel skill\'s "Edit my reel"' in core)
    case("arrange.md: the direct step in the page's words, its line's shapes, sent to the reel skill's Edit my reel, and told apart from the footage box",
         ("**" + words["direct_h2"] + "**") in arr_t and ('"' + words["direct_b"] + '"') in arr_t and "**\"Edit my reel for <shoot>\"**" in arr and ", and follow my direction" in arr
         and 'the reel skill\'s section "Edit my reel"' in arr and "reel_page.py direct" in arr and "This is a different note from the footage box" in arr)
    case("arrange.md: the watch step in the page's words (Another part of this song, Try another mix, Undo and Redo, Make this one in CapCut), the last step, and the page's not the assistant's",
         ("**" + words["watch_h2"] + "**") in arr_t and all(("**" + words[k] + "**") in arr_t for k in ("pv_part", "pv_mix", "pv_make")) and "**Undo** and **Redo**" in arr_t and "the last step, on every kind" in arr
         and "Press play on the page beside us" in arr)
    case("arrange.md: B-roll is clips only with Words on screen, Save my video built (the Reels folder, never over the first, Open the folder, counts as made, the PC gap, no command); make takes --variation and --song-start",
         "A B-roll reel is clips only" in arr and ("**" + words["os_wl"] + "**") in arr and "**Save my video** saves the very cut they watched" in arr
         and "in the shoot's Reels folder" in arr and "never over the first" in arr and "**Open the folder**" in arr_t and "a saved video counts as made" in arr
         and "saving a finished video isn't on a PC yet" in arr and "You have no command for it; asked for the file" in arr
         and "`--variation N` and `--song-start S`" in arr and "[--variation N] [--song-start S]" in arr and "isn't ready yet" not in arr and "still being built" not in arr)
    case("where-things-live.md names direct, onscreen, the made entries' variation and song_start, and the preview's own folder",
         "(`direct`; read it with `reel_page.py note`)" in where and "`onscreen`: the words, the font, the style" in where and "`variation`, which mix it was, and `song_start`" in where and "`reel-preview/`" in where)
def check_instructions_v27_lane_a():
    """Nicole's v27, Lane A's A17: the instructions say the reel page as it is. The chooser is the way in (the door
    lines say "pick the kind"), the path at the top is the way back, the three chat lines of hers are in the reel
    skill and the core table, nothing still says Use this moment, Watch your footage and pick your own, the Trim
    panel as a thing on the page or "there's no Remove yet", the PC gaps (Save my video, the editor without stills,
    naming) are named in the PC part and the PC guide in this_computer's own words, and the core's description
    stays under 1,024 characters."""
    sys.path.insert(0, str(SCRIPTS))
    import this_computer
    reel = " ".join(read(REEL / "SKILL.md").split())
    core = read(SM / "SKILL.md")
    arr = " ".join(read(SM / "parts" / "arrange.md").split())
    pc = " ".join(read(SM / "parts" / "on-a-pc.md").split())
    where = " ".join(read(SM / "parts" / "where-things-live.md").split())
    guide = " ".join(read(ROOT / "docs" / "SETUP-GUIDE-PC.md").split())
    parts = {p.name: " ".join(read(p).split()) for p in sorted((SM / "parts").glob("*.md"))}
    case("the reel skill and arrange.md open the page on the chooser: the door line says pick the kind of reel in her v36 order (Just photos, Behind the scenes, B-roll or Talking to camera)",
         "Pick the kind of reel you want (Just photos, Behind the scenes, B-roll or Talking to camera)" in reel
         and arr.count("Pick the kind of reel you want (Just photos, Behind the scenes, B-roll or Talking to camera)") == 1 and "Pick Just photos (or Behind the scenes, with your footage)" in arr
         and "Choose Just photos (or add your footage)" not in reel + arr)
    case("arrange.md says the shoot's row at the top is the way back (v39: no path), not the old link",
         "The shoot's row at the top (Post kit, Ideas, Reels, Carousel, Stories) is the way back." in arr and "The path at the top" not in arr and "goes back to the chooser" not in arr)
    for line in ('"Name my clips for <shoot>"', '"Edit my reel for <shoot>[, <reel>], and follow my direction"', '"Pick my reel photos for <shoot>"', '"Look through my footage for <shoot>"'):
        case("her line %s is in the reel skill and in the core's table (the core's rows say it in their own case)" % line, line in reel and line.lower() in core.lower())
    case("the core's table sends \"save my video\" and \"where did my B-roll video go\" to the reel skill",
         '"save my video", "where did my B-roll video go"' in core and "the reel skill, `../assistant-make-a-reel/SKILL.md`" in core.split('"save my video"')[1][:600])
    stale = ("Use this moment", "Watch your footage and pick your own", "there's no Remove", "Remove a song isn't built", "not built yet", "still being built", "isn't ready yet")
    found = [(name, w) for name, text in list(parts.items()) + [("reel SKILL.md", reel), ("core SKILL.md", " ".join(core.split()))] for w in stale if w in text]
    case("no part, the reel skill or the core still says Use this moment, Watch your footage and pick your own, there's no Remove, not built yet, still being built or isn't ready yet", not found, found)
    case("the Trim panel is only ever said to be gone from the page (since the Dec 3 trim, not named at all)", "Trim panel" not in reel
         and all("Trim panel" not in t or "is gone from the page" in t for n, t in parts.items()))
    case("the PC part names Save my video's gap in this_computer.NO_VIDEO_PC's own words, with or without the video helper",
         this_computer.NO_VIDEO_PC in pc and "Save my video (a B-roll reel's finished MP4) isn't on a PC yet,** with or without the helper" in pc
         and "Don't offer to install anything for it" in pc)
    sys.path.insert(0, str(SCRIPTS))
    import addons
    raw = read(SM / "parts" / "on-a-pc.md")
    case("the PC part's add-ons question is addons.py's own, its buttons are there, and adding is only ever on their yes, through addons.py",
         addons.question("basics", ["pillow", "pillow-heif", "imageio-ffmpeg"]) in raw and "[Yes, add it (recommended)] [Not now]" in raw
         and "Nothing is ever added without their yes" in raw and "addons.py\" add basics" in raw and "pip install" not in pc)
    case("... \"set up my PC\", which the pages say, is in it; and Windows' own protection is never to be switched off",
         "**\"Set up my PC\"**" in raw and "never suggest switching off anything of Windows' own protection" in raw)
    cannot = raw.split('## "What can\'t you do on a PC?"')[1].split("\n## ")[0]
    listed = [ln for ln in cannot.splitlines() if ln.startswith("> - ")]
    case("what works with the add-ons is off both \"can't\" lists (iPhone photos and videos, looking through footage, naming clips)",
         len(listed) == 3 and not any(x in " ".join(listed) for x in ("HEIC", "High Efficiency", "Looking through", "naming the clips"))
         and not any(x in read(ROOT / "docs" / "SETUP-GUIDE-PC.md").split("### Not on a PC yet")[1].split("\n> ")[0] for x in ("HEIC", "High Efficiency", "Looking through")), listed)
    case("the PC part's \"What can't you do on a PC?\" box and the PC guide's list both name it, in this_computer's words", ("> - Saving a B-roll reel as a finished video. " + this_computer.NO_VIDEO_PC) in read(SM / "parts" / "on-a-pc.md")
         and ("- **Saving a B-roll reel as a finished video.** " + this_computer.NO_VIDEO_PC) in read(ROOT / "docs" / "SETUP-GUIDE-PC.md"))
    case("the PC guide's footage lines say the editor's clips (Start here, End here, Add clip), not Use this moment, and the Save my video gap", "Use this moment" not in guide
         and "Start here, End here and Add clip" in guide and "Save my video (a B-roll reel's finished MP4) isn't on a PC yet" in guide)
    case("this_computer.NO_VIDEO_PC says what works instead (CapCut) and that the words go with it, no Finder or QuickTime",
         "Make this one in CapCut works here, and your words go with it." in this_computer.NO_VIDEO_PC and not any(w in this_computer.NO_VIDEO_PC for w in ("Finder", "QuickTime")))
    case("where-things-live.md: the Reels folder (theirs, beside Photos, Footage and Music, never written over), the made entry's video and seconds, reel-video/",
         "`Reels`, inside the kit's folder beside Photos, Footage and Music" in where and "Nothing in it is ever written over" in where
         and "with `video`, the file's name in the shoot's Reels folder, and `seconds`, and counts as made" in where and "`reel-video/` (Save my video's own" in where)
    desc = re.search(r"^description:\s*(.*)$", core, re.M)
    case("the core's description stays under 1,024 characters (the new lines live in the body)", desc and len(desc.group(1)) <= 1024, len(desc.group(1)) if desc else None)


def check_posted_and_path_v27():
    """Posted on the post itself, the Reels card and the path at the top (Nicole's v27, Lane D): the instructions
    say what the pages say, in the pages' own words, and name commands that exist."""
    import html as _html
    sys.path.insert(0, str(SCRIPTS))
    import kit
    import look
    import words_page
    pq = read(SCRIPTS / "posting_queue.py").replace("\u2019", "'")
    post = " ".join(read(SM / "parts" / "posting-queue.md").split()).replace("\u2019", "'")
    kitp = " ".join(read(SM / "parts" / "post-kit.md").split())
    post_t = " ".join(tour(SM / "parts" / "posting-queue.md").split()).replace("\u2019", "'")   # with the look-up file: the pages' own words
    kitp_t = " ".join(tour(SM / "parts" / "post-kit.md").split())
    arr_t = " ".join(tour(SM / "parts" / "arrange.md").split())
    wordsp = " ".join(read(SM / "parts" / "words.md").split())
    where = " ".join(read(SM / "parts" / "where-things-live.md").split())
    arr = " ".join(read(SM / "parts" / "arrange.md").split())
    rows = table_rows(read(SM / "SKILL.md"))
    # --- the switch and the posted post, in the page's own words (v39: on Your grid, ideas_page.py; the old posting page only leads there) ---
    grid = read(SCRIPTS / "ideas_page.py").replace("’", "'")
    said = {"Not posted": r'"not_posted": "([^"]+)"', "Posted": r'"posted1": "([^"]+)"'}
    for what, pat in said.items():
        m = re.search(pat, grid)
        case(f"Your grid still says: {what}", bool(m))
        if m:
            case(f"... and posting-queue.md says it the same way: {m.group(1)[:50]}", f"**{m.group(1)}**" in post_t, m.group(1))
    sect = re.search(r"\*\*Posted, on the post itself.*?(?=- \*\*|## )", post)
    case("posting-queue.md has the Posted-on-the-post bullet: the switch on Selected post, the same as posted and unposted, no posted-on day, until the real grid is read again",
         bool(sect) and all(x in sect.group(0) for x in ("Selected post on Your grid has a **Not posted** / **Posted** switch", "is the same as `posted`", 'no "posted on" day',
                                                         "until the real grid is read again", "is the same as `unposted`")))
    case("... and that section never says Claude (the pages say the Assistant)", bool(sect) and "Claude" not in sect.group(0))
    case("the page draws posted posts from the server's list, never filtering by read_at itself (so the part's rule is the server's)",
         "S.posted" in pq and "def posted_in_grid" in pq or ("S.posted" in pq and "POSTED_DAYS" in pq))
    # --- unposted: the command, its line, the row ---
    have = set(re.findall(r'add_parser\("([a-z-]+)"\)', pq))
    case("posting_queue.py has the unposted command and the part names it with its line", "unposted" in have
         and '`posting_queue.py unposted "beach reel"`' in post and "That one didn\'t go out after all" in post)
    case("the part says where an unposted post goes (v39: a queue post a new day at their rhythm, a calendar post keeps its day)",
         "A queue post goes back on the calendar on a new day at their rhythm; a calendar post keeps its day." in post and "ideas.py posted <post id> --off" in post
         and 'back in your queue, ready to post" + (f", down for' in pq)
    case("the part says unposted looks only among the posted pieces (so the shoot's other reel in line is never taken)",
         "looks only among the posted pieces" in post and 'find(p, a.piece, statuses=("posted",))' in pq)
    case("the part says a reminder that was on comes back on the new date, the same event, never a second one",
         "the same event, moved; never a second one" in post and "the same event moved, never a second one" in post)
    hit = [r for r in rows if "\"that one didn't go out after all\"" in r.split(" | ")[0].replace("\u2019", "'")]
    case("the core's row for the posting queue takes \"that one didn't go out after all\" and \"it's in my feed now\" to parts/posting-queue.md",
         len(hit) == 1 and "`parts/posting-queue.md`" in hit[0] and "\"it's in my feed now\"" in hit[0].replace("\u2019", "'"), hit)
    # --- the Reels card: its name and its two buttons, from kit.py ---
    case("kit.py's card is Reels, and its buttons are Create my reels / Create another reel",
         kit.KIT_WORDS["reel"] == "Reels" and kit.REEL_CREATE == "Create my reels" and kit.REEL_AGAIN == "Create another reel")
    for name, t in (("post-kit.md", kitp_t), ("arrange.md", arr_t)):
        case(f"{name} names the Reels card and quotes both buttons with their arrow", "Reels card" in t
             and f'"{kit.REEL_CREATE} \u2192"' in t and f'"{kit.REEL_AGAIN} \u2192"' in t and "once any reel of the shoot is made" in t)
    stale = [f"{rel(q)}:{i}" for q in instruction_files() for i, ln in enumerate(read(q).splitlines(), 1) if re.search(r"\bReel card\b|\(Reel, Carousel", ln)]
    case("no instruction still calls it the Reel card", not stale, stale)
    # --- the bar at the top (v39, topnav.py): one bar on every page but home, and the shoot's own row; no path, no Back pills ---
    topnav = read(SCRIPTS / "topnav.py")
    case("the kit part's look-up names the bar's links and the shoot's row as topnav.py has them",
         "**Home · Post kits · Single posts · Calendar · Grid · Library**" in kitp_t and "**Post kit · Ideas · Reels · Carousel · Stories**" in kitp_t
         and all(f'"{w}"' in topnav for w in ("Home", "Post kits", "Single posts", "Calendar", "Grid", "Library", "Post kit", "Ideas", "Reels", "Carousel", "Stories")))
    case("post-kit.md says the way back is the bar: Home, or Post kit in the shoot's row, and tells no path (v36: no words page is named)",
         "Press Home at the top of the page" in kitp and "Press Post kit in the row with Beach's name" in kitp and "There are no Back pills" in kitp_t
         and " › " not in kitp_t and "on the words page" not in kitp)
    case("the kit page's and the words page's bars are built by look.crumbs (else the parts' path is a story)",
         "trail if trail is not None else [(here, None)]" in read(SCRIPTS / "kit.py") and "look.crumbs(trail)" in read(SCRIPTS / "kit.py") and "look.crumbs(look.kit_trail(kit_name) + [(w[\"crumb_captions\"], None)])" in read(SCRIPTS / "words_page.py"))
    # --- "What's a post kit?": her Make posts paragraph, whole ---
    m = re.search(r'\*\*"What\'s a post kit\?"\*\* Answer in the post kits page\'s words, whole: "([^"]+)"', kitp)
    case("post-kit.md answers \"What's a post kit?\" with one quoted paragraph", bool(m))
    # (v39: the paragraph ends on the posting calendar now, so it is held to the page itself, post_kits.py)
    if m:
        page = " ".join(re.sub(r'"\s*\n\s*"', "", read(SCRIPTS / "post_kits.py")).split()).replace("’", "'")
        case("... and it is the post kits page's own paragraph, word for word", m.group(1).replace("’", "'") in page, m.group(1))
    # --- where things live ---
    case("where-things-live.md says what posted_at, feed.json and read_at decide, with the script's 30 days",
         all(x in where for x in ("`posted_at`", "`feed.json`", "`read_at`", "last 30 days", "(`unposted`)")) and re.search(r"^POSTED_DAYS = 30\b", pq, re.M))


def check_second_copy():
    """Make a second copy, from the report, after the backup (Dustin, Nov 19): the instructions for it."""
    print("\nA second copy after the backup (Nov 19)")
    flat = lambda n: re.sub(r"\s+", " ", read(SM / "parts" / n))   # noqa: E731
    a, f, w, b = (flat(n) for n in ("after-the-report.md", "first-backup-setup.md", "where-things-live.md", "backup.md"))
    a_t = re.sub(r"\s+", " ", tour(SM / "parts" / "after-the-report.md"))   # with its look-up file: the report's own words
    core = re.sub(r"\s+", " ", read(SM / "SKILL.md"))
    case("the core's table sends \"make a second copy\" to after-the-report.md",
         "\"make a second copy\"" in core and "A second copy, after the backup" in core)
    case("after-the-report.md: the section, the check first, then the copy in the background",
         "## A second copy, after the backup" in read(SM / "parts" / "after-the-report.md")
         and "second_copy.py \"<the backup's folder>\" --to \"<that drive>\" --check" in a
         and a.index("--to \"<that drive>\" --check") < a.index("# in the background") and "Run `--check` first, every time." in a)
    # (her v35, Dec 1: one line on the report, and Make a second copy opens a box of its own)
    case("after-the-report.md: what the report's line and its box say, word for word (v35)",
         all(x in a_t for x in ("Want a second backup, for extra security?", "**Make a second copy**",
                              "The same folders and photos, on another drive, checked one by one the same way. Keep your card in until it's done.",
                              "Don't see your drive? Plug it in and it shows up here.", "**Make the second copy**", "Keep your card in until this is done.",
                              "✓ Second copy made on LaCie Rugged. Every photo checked.", "✓ Two copies: Big Kahuna and LaCie Rugged"))
         and "**Look again**" not in a)
    case("after-the-report.md: no tick box for every backup, and nothing about it is remembered (Nicole, Nov 23: ask each time)",
         "**Do this after every backup**" not in a and "There is no tick box for every backup." in a
         and "no drive is saved for the next backup" in a and "there is no such setting any more" in a
         and "`--always` is still taken by the command and saves nothing" in a
         and "I ask each time now instead: press Make a second copy whenever you want one." in a)
    case("after-the-report.md: it looks like the photo drive (Nicole, Nov 23), and the honest lines are said as they are",
         "the same shoot folders with the same photo names as on their photo drive" in a and "never sorted or renamed" not in a
         and "It was made from the copy on Big Kahuna, since the card wasn't in." in a
         and "5 video clips are the upright ones from your drive." in a and "never more than it says" in a
         and "It has the same folders and photo names as Big Kahuna." in a
         and "A video clip the backup turned upright is always read from their drive" in a)
    case("after-the-report.md: the copy follows a rename or a join, waits for its drive, and their own files in the way are theirs to move",
         "**It follows a rename or a join.**" in a and "second_copy.py follow \"<the backup's folder>\"" in a and "follow --all" in a
         and "Your second copy on LaCie Rugged still has the folders and names from before. Plug LaCie Rugged in and it will catch up." in a
         and "never move, rename or delete their file to make it pass" in a)
    case("after-the-report.md: a second copy from before Nov 23 is left as it is and said truthfully; a folder of theirs with a shoot's name is refused",
         "**A second copy made before Nov 23**" in a and "never converted" in a and "its folders and names are the memory card's, not your shoots'" in a
         and "that isn't part of this second copy." in a and "nothing is copied into a folder of theirs" in a)
    case("after-the-report.md: never called made before the last line says so; nothing deleted to make it pass; never a cloud folder",
         "Never say there is a second copy until the command's last line says it is made." in a
         and "never delete or move anything to make it pass" in a and "Never a cloud folder" in a)
    case("after-the-report.md: the four exit codes, the missed second drive, and the eject line",
         all(x in a for x in ("0 done", "2 refused before anything was written", "3 stopped part way", "1 problems"))
         and "A second copy is still being made from this card. It won't be long." in a and "It won't be long." in b)
    case("backup.md: a second copy is never made by itself; a drive named for one backup gets its copy after the shoots are put away",
         "A second copy is never made by itself" in b and "with a second copy on your LaCie afterwards." in b
         and "it is made after the shoots are sorted and put away, with the same folders and names as the photo drive" in b
         and "If they keep a second copy, the first line says so" not in b)
    case("first-backup-setup.md: the table's second-copy row points at the report's button and second_copy.py, and offers nothing for every backup",
         "**Make a second copy** on the report" in f and "second_copy.py" in f and "never remembered" in f
         and "with a tick box for every backup" not in f and "studio_file.py set --second" not in f)
    case("where-things-live.md names the records, the copy's hidden folder on the second drive, and the earlier kind",
         all(x in w for x in ("second-copy.json", "manifest.before-second-copy.json", "second-missed.json", "second-copy.lock",
                              "second-follow-log.json", ".studio-second/<the backup's name>/", "`layout`", "`second_layout: \"main\"`",
                              "**A second copy made by an earlier version**", "asked_each_time")))
    case("the core's table sends \"my second drive still has the old names\" there too",
         "\"my second drive still has the old names\"" in core)
    sc = read(SM / "scripts" / "second_copy.py")
    case("the lines the instructions quote are the script's own",
         all(x in sc for x in ("still has the folders and names from before. \"", "has the same folders and names as {photos} again.",
                               " It has the same folders and photo names as {photos}.", "that isn't part of this second copy.",
                               "I ask each time now instead: \"")) and "REMEMBER_SECOND = False" in sc)


def check_backup_options():
    """The other options on the report (Dustin, Nov 19): another card, naming, the next drive, the note line."""
    print("\nWhat the report lets them change (Nov 19)")
    flat = lambda n: re.sub(r"\s+", " ", read(SM / "parts" / n))   # noqa: E731
    a, f = flat("after-the-report.md"), flat("first-backup-setup.md")
    a_t = re.sub(r"\s+", " ", tour(SM / "parts" / "after-the-report.md"))   # with its look-up file: the report's own words
    core = re.sub(r"\s+", " ", read(SM / "SKILL.md"))
    case("the core's table has the three new asks and sends them to report-changes.md (split from after-the-report.md)",
         all(x in core for x in ("\"this shoot was on two cards\"", "\"change how my shoots are named\"", "\"use a different drive next time\"",
                                 "`parts/report-changes.md`")))
    case("after-the-report.md: the section, and that a press on the page needs nothing run",
         "## What the report lets them change" in read(SM / "parts" / "after-the-report.md")
         and "\"Anything you'd like to change?\" is gone from the report" in a and "Never tell them to press one of those three on the report." in a)
    case("after-the-report.md: another card, word for word, with the chat way and what it does not do",
         all(x in a_t for x in ("**Back up the next card**", "**Back up a new shoot**", "This card goes on the same report as <the shoot's name>.", "**Not the same shoot**",
                              "next_card.py show | note", "Each card's photos stay in their own folders.",
                              "shoot_report.py link \"<card 1's backup>\" \"<card 2's backup>\"", "nothing can merge two cards' photos into one folder today"))
         and "Which backup is the other card?" not in a)
    case("after-the-report.md: naming, word for word, with the chat ways",
         all(x in a_t for x in ("\"change how my shoots are named\"", "Never tell them to press one of those three on the report.", "studio_file.py set --example", "studio_file.py set --offered 1",
                              "--offered 2", "studio_file.py set --file-names shoot", "Photos keep the camera's own names when they are backed up",
                              "rename_shoot.py \"<backup>\" --shoot s1 --files \"Smith\"", "Your files will be named Smith_0001.CR2", "✓ Saved. 231 files renamed."))
         and "How should a shoot folder be named?" not in a)
    case("after-the-report.md: the next drive, word for word, and that nothing is ever moved",
         all(x in a for x in ("\"use a different drive next time\"", "The Back up a card box on the home page shows where backups go",
                              "studio_file.py set --drive", "no button and no command moves a finished backup to another drive"))
         and "Where should your next backup go?" not in a)
    case("after-the-report.md: no Write a note to my client button any more (Nov 23), and where to read if they ask outright",
         "There is no Write a note to my client button any more" in a and "Write a note for the <shoot's name> shoot" not in a
         and "Never offer one" in a and "parts/client-note.md" in a and "has no **Pick again** or **Show me more**" in a)
    case("after-the-report.md: the own-disk line as the report says it, and never a speech",
         "Your photos are on this Mac's own disk. An external drive is safer: if anything happens to the computer, the photos on it go too. "
         "Plug one in before your next backup and pick it in Back up a card." in a_t and "Never say it before a backup" in a)
    case("first-backup-setup.md: the table names each button",
         all(x in f for x in ("The Back up a card box on the home page changes it for the next backup", "The Back up a card box on the home page shows how folders are named",
                              "**Back up the next card** on a backup's report"))
         and "**Use a different drive next time** on the report" not in f and "**Write a note to my client**" not in f)
    sys.path.insert(0, str(SM / "scripts"))
    try:
        import report_page
        import first_look
        R, V, O = report_page.V35, first_look.V35, report_page.OUR_V35
        import next_card
        # v41: the report's steps 1 and 2 under the numbers and step 3 under the shoots (V41, first_look.E3) took the
        # places of "Got another card from this shoot?" and the next-step line, which no report shows any more
        W41, E3 = report_page.V41, first_look.E3
        said = all(x in a_t for x in (W41["step1_q"], O["next_small_report"], W41["step1_btn"], W41["step2_q"], W41["step2_btn"], W41["new_q"], W41["new_small"],
                                    W41["new_btn"], E3["q"], E3["p"], E3["add"], E3["open_it"], E3["see"], E3["go"], E3["bridge"], R["two_q"], R["two_btn"], R["two_p"],
                                    R["two_plug"], R["two_go"], R["two_done"].format(drive="LaCie Rugged"), V["two_days"].format(n=2), V["one_instead"],
                                    V["one_ask"], V["one_yes"], V["one_done"], V["folder_saved"], V["files_will"].format(example="Smith_0001.CR2"),
                                    V["files_saved"].format(n=231), first_look.OUR_V35["two_shoots"].format(n=2),
                                    next_card.OUR_WORDS["box_line"].format(name="<the shoot's name>"), next_card.OUR_WORDS["box_off"],
                                    O["own_disk"].format(computer="Mac")))
    except Exception as ex:  # noqa: BLE001
        said = False
        print("        ", ex)
    case("and every line it quotes is the line the page itself says (read from the scripts)", said)


def check_backup_zero():
    """A backup asks nothing before it copies (Dustin, Nov 19): the instructions as rewritten for it."""
    print("\nNo questions before the copy (Nov 19)")
    flat = lambda n: re.sub(r"\s+", " ", read(SM / "parts" / n))   # noqa: E731
    b, f, a, h, pc, c = (flat(n) for n in ("backup.md", "first-backup-setup.md", "after-the-report.md", "hello.md",
                                            "on-a-pc.md", "client-note.md"))
    gone = [w for w in ("Same as usual?", "How many memory cards for this shoot?", "What's on the card?",
                        "Looks good (recommended)", "Change something", "one screen, every time") if w in b]
    case("backup.md: the screen of questions before the copy is gone (Same as usual?, the cards question, What's on the card?, Change something)",
         not gone, gone)
    case("backup.md: the new starting line, and the walk-away line last and in bold",
         "Found your card: 3,931 photos, 127 GB. Copying to Big Kahuna now. Nothing on your card will be changed." in b
         and "**You can walk away. I'll have the report ready when you're back.**" in b)
    case("backup.md: the one extra sentence on a first backup, word for word",
         "This is our first backup together, so I'm doing it the usual way. On the report afterwards you can add a second copy and rename your shoots." in b
         and "This is our first backup together, so I'm doing it the usual way. On the report afterwards you can add a second copy and rename your shoots." in f)
    case("backup.md: the quiet check comes before the starting message and speaks only on a STOP; every STOP's words are still there",
         b.index("night.py --source \"<the card's path>\" --check") < b.index("Copying to Big Kahuna now.")
         and "It speaks only on a STOP" in b
         and all(w in b for w in ("Your memory card has stopped answering", "already holds a backup made from a different memory card",
                                  "would go onto the memory card itself", "onto the same drive the photos are coming from",
                                  "Windows gave your drives different letters today", "the card is already safe")))
    case("backup.md: the drive is chosen by `studio_file.py defaults`, and exit 5 is the one question",
         "studio_file.py defaults --source" in b and "ONE QUESTION before the first backup" in b and "NEEDS SETUP" not in b)
    case("backup.md: every card is its own backup now; the closing box has Show the report and Eject my card; --with only when they say the card continues the last one",
         "every card is its own \"backup now\"" in b and "Never ask how many cards there are" in b
         and "**Show the report** first and **Eject my card** second" in b and "--with" in b and "never guess that two cards belong together" in b)
    case("backup.md: what they say unasked about the card is still used for the name and kept word for word",
         "without being asked" in b and "client_note.py told --night" in b and "Never ask what is on the card" in b)
    case("backup.md: the phone page only when they ask, and the pointer the PC part follows is really there",
         "Phone taps: only when they ask" in b and "**Somewhere else this time.**" in b and "\"Somewhere else this time\"" in pc)
    case("backup.md: the glance is only the answer to \"what are my settings?\"",
         "studio_file.py glance" in f and "never shown before a backup" in f)
    numbered = re.findall(r"\*\*Question \d", f)
    case("first-backup-setup.md: no numbered questions and no conversation before the copy", not numbered and "asks nothing before it copies" in f
         and "I need to ask you a few quick questions" not in f, numbered)
    case("first-backup-setup.md: the defaults command and its three answers, and the one question in its two shapes",
         all(w in f for w in ("studio_file.py defaults --source", "`CHOSE:", "`ASK which-drive`", "`ASK no-drive`",
                              "\"Which drive should your photos go on?\"", "\"I don't see an external drive. Where should your photos go?\"",
                              "\"I'll plug one in\"", "\"On this Mac for now\"", "\"On this PC for now\"",
                              "studio_file.py defaults --drive", "studio_file.py defaults --computer")))
    case("first-backup-setup.md: the computer's own disk is their call, with no speech",
         "with no speech" in f and "Never refuse, never lecture" in f and "Quick note before we go on" not in f)
    case("first-backup-setup.md: the table of where each old question lives now; how they write to clients is never asked (Nov 23)",
         "| Was asked before the copy | Where it lives now |" in f and "Asked later, only when it is needed" in f
         and "How they write to clients is never asked" in f and "How do you usually write to clients?" not in f
         and "posting_queue.py interval" in f)
    case("after-the-report.md: nothing is asked by itself when they come back",
         "Ask nothing by yourself" in a and "Two one-time questions" not in a and "Ask them before anything else" not in a
         and "Never ask whether there are any" in a and "Never offer it by yourself" in a)
    case("client-note.md: retired (Nov 23): never offered, never 'on the report', saved nowhere; what they say about a card is still kept",
         "A backup does not come with a note to the client." in c and "you never offer a note" in c and "save it nowhere" in c
         and "client_note.py told --night" in c and "client_note.py save" not in c and "Question 5" not in c)
    case("hello.md: a first backup is described with no questions first",
         "I'll ask a few quick questions first" not in h and "There's nothing to answer first" in h)
    case("on-a-pc.md: the drive-letter stops stay, and nothing points at the old check-in screen",
         "Drive letters move, so check them before every backup" in pc and "one-screen check-in" not in pc and "never guess which letter is which" in pc)
    # the Nov 19 review of the zero-questions backup: what the instructions must say, and must no longer say
    case("the first-backup sentence no longer promises that anything can be changed on the report (rule 7)",
         "You can change any of it on the report afterwards" not in b + f + h and "you can change anything on the report afterwards" not in h
         and "nothing moves a finished backup" in f and "photo names for every new backup are changed from the chat" in f
         and "the report has no button for the drive or the folder naming; its File names renames one shoot's photos, not every backup's" in f)
    case("first-backup-setup.md: the drive is worked out with --dry-run, and saved only by the backup once its checks pass",
         'studio_file.py defaults --source "<the card\'s path>" --dry-run' in f and "`WOULD CHOOSE:" in f
         and "only after its own checks have passed" in f and '--dry-run' in b)
    case("first-backup-setup.md: the new answers: a maybe-card is asked about, an unusable only drive is said, a card is never the drive",
         all(x in f for x in ("`ASK is-this-the-drive`", "cannot be used today", "**A memory card is never the drive.**")))
    case("first-backup-setup.md: a wrong drive on file has a way out (SET-OTHER, then set --drive)",
         "`SET-OTHER` (exit 6)" in f and "**When the drive on file is the wrong one.**" in f and "studio_file.py set --drive" in f)
    case("first-backup-setup.md: where on the drive is in plain sight unless a folder is plainly named for shoots, and the starting message names a folder",
         "right on the drive, where they will see it" in f and "Never inside a photo library or catalog" in f
         and "into your Photo Shoots folder" in f and "into your Photo Shoots folder" in b)
    case("backup.md: a second card of the day takes the next name by itself; only a name they gave stops",
         "With no name given this never stops" in b and "saturday card 2" in b and "the name THEY gave" in b)
    case("backup.md: a second copy named for one backup is made after the shoots are put away and never holds the backup up",
         "it is made once the shoots are sorted and put away, with the same folders and names, and never holds the backup up" in b)
    case("hello.md: backup now pasted from the home page starts the backup, with no Want to dive in?",
         'never explain and never ask "Want to dive in?"' in h and "start the backup straight away" in h)
    a2 = re.sub(r"\s+", " ", read(SM / "parts" / "after-the-report.md"))
    src = read(SM / "scripts" / "shoot_report.py")
    case("after-the-report.md: a wrong card can be taken off a shoot's report, with a command shoot_report.py has",
         "shoot_report.py unlink" in a2 and 'add_parser("unlink"' in src and "no command that takes a card off" not in a2)
    case("after-the-report.md: a second copy refuses any memory card, and changed photos are never called lost",
         "It refuses a memory card (this backup's own or any other" in a2 and '"could not be found" when it says they were changed' in a2
         and "**A second drive named for one backup had trouble**" in a2 and "**A second drive saved by an earlier version**" in a2)
    import home_base
    case("the backups screen no longer says a question or two is asked (its steps box went with her v31: backing up starts in the box on the home page)",
         "b_s2_small" not in home_base.WORDS and "b_s2_small" not in home_base.OUR_WORDS
         and "quick question" not in " ".join(list(home_base.WORDS.values()) + list(home_base.OUR_WORDS.values())))


LIB_SEC = "## Your library: everything they have, in one place (My vault before Dec 1)"     # v36 (Dec 1): the part's section for the vault, now Your library


def check_vault_core():
    """The vault as a real post kit (Nicole's v29, 1.3; stage 6): where it lives, and the designer's blank first design."""
    print("\nThe vault's folder and records (Nov 19)")
    where = re.sub(r"\s+", " ", read(SM / "parts" / "where-things-live.md"))
    src = read(SM / "scripts" / "vault.py")
    for name in ("vault.json", "sheet.prev.json"):
        case(f"where-things-live names {name}, and vault.py still uses that name", f"`{name}`" in where or f"`.kit/{name}`" in where and f'"{name}"' in src)
    for key in ("numbers", "next", "out", "from"):
        case(f"where-things-live names vault.json's `{key}`, and vault.py still writes it", f"`{key}`" in where and f'"{key}"' in src)
    case("it says the vault is found by its mark, is made only by a command, and copies no photo",
         '"vault": true' in where and "never by its name" in where and "`vault.py ensure`" in where and "no photo is copied to be in it" in where)
    case("it says the vault only reads other post kits (version 14: but for that kit's own small copies and search words)",
         "the vault only reads other post kits; the only things written into one for it are that kit's own small copies and search words" in where)
    case("it says how the vault's small copies are kept since version 14 (a kit's own copies; a tile up front and the 1600 when opened big; earlier copies left)",
         "its tile (520) and its big view (1600) are that post kit's own" in where and "its 1600 copy is made the first time someone opens it big" in where
         and "are left where they are" in where and "def copy_home" in read(SM / "scripts" / "arrange.py"))
    case("it names the library's folder for big copies made when opened, and their 2 GB limit, as arrange.py has them",
         "`.kit/opened/`" in where and "`arrange.LIBRARY_BIG_MOST`" in where and "Those big copies are kept within 2 GB in all" in where
         and "LIBRARY_BIG_MOST = 2 * 1024 ** 3" in read(SM / "scripts" / "arrange.py") and '/ ".kit" / "opened"' in read(SM / "scripts" / "arrange.py"))
    for cmd in ("show", "ensure", "relist", "members"):
        case(f"`vault.py {cmd}` is a command vault.py has", f"`vault.py {cmd}" in where and f'add_parser("{cmd}")' in src)
    arr = re.sub(r"\s+", " ", read(SM / "parts" / "arrange.md"))
    des = read(SM / "scripts" / "design.py")
    case("the designer's blank first design in the vault: the line design.py prints starts BLANK:, and arrange.md says what to say for it",
         'OPEN_NEW_BLANK = "BLANK:' in des and "If it starts `BLANK:`" in arr and "blank slides to start" in arr)


def check_vault_everything():
    """See everything in it (Nicole's v29, 1.6; stage 11): what the parts say, held to the code."""
    print("\nSee everything in it, Remove from my vault, Put it back (Nov 19)")
    kitp, core, where = read(SM / "parts" / "post-kit.md"), read(SM / "SKILL.md"), read(SM / "parts" / "where-things-live.md")
    src, page = read(SM / "scripts" / "vault.py"), read(SM / "scripts" / "vault_page.py")
    sec = _secs(kitp, LIB_SEC)
    lib = read(SM / "scripts" / "library_page.py")
    # v36 (Dec 1): See everything in it is the library page itself; /vault.html leads there
    case("the library page is the one page: the part says there is no separate See everything page, and /vault.html goes to /library",
         "`/library`" in sec and '"Location", "/library"' in page and '"/library"' in lib)
    case("her rule is there: nothing gets picked by tapping; making is Make a single post with this",
         "**Nothing gets picked by tapping; making is Make a single post with this.**" in sec and '"make_one": "Make a single post with this"' in lib)
    case("take this out of my library: `vault.py out`, a command vault.py has, by --photo or --clip", "`python3 <scripts>/vault.py out --photo <its vault number>`" in sec
         and '`python3 <scripts>/vault.py out --clip "<shoot\'s folder>:<id>"`' in sec and '("out", "take one photo or clip out' in src and '"--photo"' in src and '"--clip"' in src)
    case("it says nothing is deleted or moved, and to ask when more than one could be meant", "**Nothing is deleted and nothing is moved:**" in sec and "ask before taking anything out" in sec)
    case("the lines it tells the assistant to say are the ones vault.py says", "Taken out of your vault. The photo itself is still in its shoot, and nothing was deleted." in sec
         and '"photo_out": "Taken out of your vault. The photo itself is still in its shoot, and nothing was deleted."' in src
         and "\"Back in your vault.\"" in sec and '"back": "Back in your vault."' in src)
    case("put it back: `vault.py back`, a command vault.py has; the photo keeps its number and is not put back into a reel by itself",
         "`python3 <scripts>/vault.py back --photo <number>`" in sec and '("back", "put a photo or clip that was taken out back' in src
         and "comes back with the number it had" in sec and "not put back into a reel's order by itself" in sec)
    case("the part says the v36 library page has no Remove or Put it back of its own, and the library page has no such route",
         "has no Remove button of its own" in sec and "There is no button for it on the library page; this command is the way." in sec and "/library-remove" not in lib and "/library-back" not in lib)
    case("the core's table sends what's in my library, take this out and put it back to that section",
         '"take this out of my library", "remove that clip from my library", "put it back in my library" | `parts/library.md`, "Your library"' in core)
    case("where-things-live says what the out list holds, that only vault.json is written, and names vault.prev.json", "`vault.prev.json`" in where and '"vault.prev.json"' in src
         and "`<shoot's folder>:<the clip's id>`" in where and "writes only this file" in where and "`vault.py out`" in where and "`vault.py back`" in where)


def check_vault_search():
    """Photo descriptions and the search rule (Nicole's v29, 1.4 and 1.5; stage 8): what the parts say, held to the code."""
    print("\nDescribing photos so they can be found, and search (Nov 19)")
    kitp, where, core, pcp = read(SM / "parts" / "post-kit.md"), read(SM / "parts" / "where-things-live.md"), read(SM / "SKILL.md"), read(SM / "parts" / "on-a-pc.md")
    src, vsrc, tc = read(SM / "scripts" / "photo_words.py"), read(SM / "scripts" / "vault.py"), read(SM / "scripts" / "this_computer.py")
    guide = read(ROOT / "docs" / "SETUP-GUIDE-PC.md")
    # v39: lines and shoot notes are written once per shoot, when its ideas are written (or in a library pick); nothing describes in the background
    sec = read(SM / "parts" / "describing-photos.md")
    case("describing-photos.md has its four sections", all(("\n" + h + "\n") in sec for h in ("## Two kinds of words", "## Shoot notes", "## What a line may say", '## "Find ... in my library"')))
    case("it says no photo is ever renamed or changed, in her words", "**No photo is ever renamed or changed for this.**" in sec)
    case("her progress line is in the part and in the code, whole", "Getting your photos ready to search: 40 of 72." in sec and '"getting": "Getting your photos ready to search: {done} of {total}."' in src)
    # v36 section 3: the quiet line is off the post kit page; the chat's own describe command stays
    case("the quiet line is off the page (MORE_ON_PAGE False), and the part offers no describing ask", "MORE_ON_PAGE = False" in src and 'no "Describe my photos" ask' in sec)
    case("lines and notes are written once per shoot, with its ideas; never in the background, and never at the start of a conversation",
         "**Lines and shoot notes, from you, written once per shoot.**" in sec and "**no describing in the background" in sec
         and "describe up to 60 of them this conversation" not in core and "for search while we talked" not in core)
    case("smiles (v36 section 8): the part names the tag and the five words, as the code has them", '**"smiling"**' in sec and "laughing, smile, happy, grin or joy" in sec
         and 'SMILE_TAG = "smiling"' in src and 'SMILE_WORDS = ("laugh", "smil", "happy", "grin", "joy")' in vsrc and '`python3 <scripts>/photo_words.py smiles "My vault"`' in sec and '"smiles"' in src)
    case("smiles for photos tagged before v36 come by themselves (the job, no chat), the command only when asked (review, Dec 2)",
         "does the smile check at once, if they ask" in sec and "You start nothing and say nothing" in sec and '"smile_only"' in src and "smiles_at" in src)
    for cmd in ("status", "sheets", "notes"):
        case(f"the part names `photo_words.py {cmd}`, a command the script has", f"photo_words.py {cmd} " in sec and (f'"{cmd}"' in src))
    case("the shoot notes' file is as the script takes it: every photo a line, the paragraph, the best frames, twins and blinks, only what is missing written",
         all(f'"{k}"' in sec for k in ("about", "best", "twins", "blinks", "photos")) and "**Only what is missing is written:**" in sec and "more than a quarter is refused" in sec
         and "BEST_SHARE = 0.25" in src and "WORDS_MAX = 140" in src)
    case("looking uses their plan: at most one shoot with no notes a request, ask before about 300 photos, never the whole library (dropped by the v39 import, put back)",
         "**Looking uses their plan.**" in sec and "no more than ONE shoot with no notes per request" in sec and "**More than about 300 photos in it: say the number and ask before you start.**" in sec
         and "Never the whole library at once." in sec and "ASK_ABOVE = 300" in src)
    case("what a line may say, and never a person's name unless the photographer said it",
         "## What a line may say" in sec and "**Never a person's name unless the photographer said it**" in sec and "never guess who someone is" in sec)
    case("lines and notes are for finding photos only, never a fact in a note or in what is said of the day (rule 11; v36: no captions to name)",
         "**Lines and notes are for finding photos only (rule 11).**" in sec and "as a fact in a note to a client or in anything you say about the day" in sec)
    lib = read(SM / "scripts" / "library_page.py")
    case("find in my library: `library_page.py find`, a command it has, with --photos and --clips (vault.py find still there)", '`python3 <scripts>/library_page.py find "<their words>"`' in sec
         and 'add_parser("find")' in lib and '"--photos"' in lib and '"--clips"' in lib and 'add_parser("find"' in vsrc)
    case("the search rule the part tells is the code's: everyday words ignored, every other word must match, tags, descriptions and the shoot's name",
         "Everyday words (me, my, the, with, on...) are ignored and every other word has to match" in sec
         and 'EVERYDAY = frozenset("me my on the a an of with at in and i to".split())' in vsrc and 'frozenset("find every clip clips from any".split())' in vsrc)
    case("the core's table sends find in my library and the Getting your photos ready line to that file",
         '"find ... in my library"' in core and '| `parts/describing-photos.md` (lines and shoot notes, written once per shoot when its ideas are written) |' in core
         and '"Describe my photos for <shoot>"' not in core)
    case("where-things-live names the store, the version before, its lock, its fields and its one writer",
         all(x in where for x in ("`.kit/photo-words.json`", "`photo-words.prev.json`", "`photo-words.lock`", "`key`", "`tags`", "`words`", "`words_key`", "`unread`", "`photo_words.py` is its one writer"))
         and all(x in src for x in ('STORE = "photo-words.json"', 'PREV = "photo-words.prev.json"', 'LOCK = "photo-words.lock"', '"words_key"', '"unread"')))
    case("where-things-live says a shoot's photo keeps its words in the shoot's own file, and that the words are never a source for a caption",
         "under the shoot's own number" in where and "never a source for a caption, a note or a hook" in where)
    m = re.search(r'NO_TAGS_PC = \("([^"]+)"\s+"([^"]+)"\)', tc)
    pc_line = (m.group(1) + m.group(2)) if m else ""
    # (v36 fix round: since Dec 1 the page shows no line to copy on any computer, kit.py hides #pwMore; the PC part says so)
    case("the PC line is in this_computer, and the PC part says the page shows no line to copy", pc_line == "On a PC, search finds your photos by shoot name and by anything the Assistant has described. To have them described, copy this into the chat:"
         and pc_line not in pcp and "shows no line to copy either" in pcp and "## Finding photos by what is in them" in pcp)
    first = "On a PC, search finds your photos by shoot name and by what "
    case("the PC gap is on the PC part's list and the PC guide's list, saying the same (v39: by what was written when the shoot was looked at)",
         ("> - Photo tags for search. " + first + "I wrote about them when I looked at that shoot.") in pcp
         and ("- **Photo tags for search.** " + first + "the Assistant wrote about them when it looked at that shoot.") in guide)


def check_vault_points():
    """The vault points to files (Nicole's v35, section 4): what the parts say, held to the code."""
    print("\nMy vault points to files, it never copies them (v35, Dec 1)")
    kitp, where, core = read(SM / "parts" / "post-kit.md"), read(SM / "parts" / "where-things-live.md"), read(SM / "SKILL.md")
    src, pts, tc = read(SM / "scripts" / "vault.py"), read(SM / "scripts" / "vault_points.py"), read(SM / "scripts" / "this_computer.py")
    sec = _secs(kitp, LIB_SEC)
    for cmd, parser in (('`python3 <scripts>/vault.py point "<file>" "<file>"`', 'add_parser("point"'), ("`python3 <scripts>/vault.py keep --photo <its vault number>`", 'add_parser("keep"'),
                        ("`python3 <scripts>/vault.py points`", 'add_parser("points"')):
        case(f"the part names a command vault.py has: {cmd}", cmd in sec and parser in src)
    for key, line in (("away", "This one's on Big Kahuna. Plug it in to use it."), ("cloud_many", "Getting 3 clips from iCloud"),
                      ("cloud_offline", "This one's in iCloud. Connect to the internet to use it."), ("cloud_getting", "Getting it from iCloud · 40%")):
        case(f"her line is in the part as the script says it: {line}", line in sec and line.replace("Big Kahuna", "{drive}").replace("3 clips", "{n} clips").replace("40%", "{n}%") in pts)
    for key in ("changed", "gone", "kept", "cloud_getting_plain"):
        line = re.search(r'"%s": "([^"]+)"' % key, pts).group(1)
        case(f"our draft line is in the part word for word ({key})", line in sec, line)
    case("it says when the full file is copied (only when used, or Keep a copy), and that nobody runs a command for it",
         "**When the full file is copied.** Only when it is used" in sec and "you never run a command for it" in sec and "def use(vault_kit, numbers=(), ids=()):" in pts)
    case("it says what is not built, plainly: the Photos app's library and a phone are not read, nothing drops in by itself, a PC only names a cloud file",
         "the Photos app's library and a phone are not read" in sec and "nothing drops in by itself" in sec and "on a PC a cloud-only file is only named as one" in sec)
    case("it never tells the Assistant to say or print a folder path for a pointed file", "it never prints a folder path, and neither do you" in sec)
    case("where-things-live names the record, its version before, what a line holds and what is never read",
         "**What the vault points to.**" in where and "`.kit/vault-points.json`" in where and "`vault-points.prev.json`" in where and "`pt:<id>`" in where
         and "`.kit/vault-cloud.json`" in where and "Not read at all: the Photos app's library, and a phone." in where
         and 'POINTS = "vault-points.json"' in pts and 'PREV = "vault-points.prev.json"' in pts and 'CLOUD = "vault-cloud.json"' in pts)
    case("the core's table has a row for the new things they say (keep a copy, plug it in, getting it from iCloud)",
         '| "keep a copy of that one", "why does it say plug it in?"' in core and '"Your library" ("When the full file is copied", "Plug it in", "Changed or gone", "In iCloud") |' in core)
    case("the computer's differences are in this_computer.py (the drive's own number, a cloud placeholder, the fetch), not in the vault's scripts",
         "def drive_of(path):" in tc and "def drive_there(drive, strict=False):" in tc and "def cloud_only(path):" in tc and "def cloud_fetch(path):" in tc  # v26 drive safety: drive_there gained strict=False
         and "brctl" not in pts and "diskutil" not in pts and "st_flags" not in pts)


def check_vault_page():
    """My vault on the pages (Nicole's v29, 1.3; stage 7): what the parts say, held to the code."""
    print("\nMy vault: the card, its page and adding a folder (Nov 19)")
    kitp, hello, where, core = read(SM / "parts" / "post-kit.md"), read(SM / "parts" / "hello.md"), read(SM / "parts" / "where-things-live.md"), read(SM / "SKILL.md")
    src, page = read(SM / "scripts" / "vault.py"), read(SM / "scripts" / "vault_page.py")
    case("post-kit.md has the library's section (My vault before Dec 1)", "\n" + LIB_SEC + "\n" in kitp)
    lib = read(SM / "scripts" / "library_page.py")
    sec = _secs(kitp, LIB_SEC)
    case("it says what the library is (v36): everything from every post kit plus what they add, nothing made in it, only single posts draw from it",
         "It is not a post kit any more: nothing is made in it" in sec and "Only single posts draw from it" in sec and "points to where they are" in sec)
    case("show my library: `vault.py ensure`, then the library page", "`python3 <scripts>/vault.py ensure`" in sec and "with `/library`" in sec and 'add_parser("ensure")' in src and '"/library"' in lib)
    case("nothing is picked until they ask", "**Nothing is picked until they ask.**" in sec and "Never pick, mark or make anything in the library because it was opened" in sec)
    case("Pick from my library: the page's line, then find and pick, nothing made", '"ask_line": "Pick from my library"' in lib and '**"Pick from my library: <their words>"**' in sec
         and '`python3 <scripts>/library_page.py pick --for "<their words>" <ids>`' in sec and "**Nothing is made:**" in sec and 'add_parser("pick")' in lib and "--clear" in sec)
    case("add this folder to my library: `vault.py add`, a command vault.py has", '`python3 <scripts>/vault.py add "<the folder>"`' in sec and 'add_parser("add"' in src)
    points = read(SM / "scripts" / "vault_points.py")
    case("(v35) it says the vault POINTS: finished photos and videos, nothing copied or moved, the originals never moved, renamed or changed",
         "finished photos (JPEG, HEIC, PNG, WebP)" in sec and "it copies nothing and moves nothing" in sec and "**the originals are never moved, renamed or changed.**" in sec)
    case("(v35) it says twice adds nothing; the full copy, made only when used, is checked, finished by the next when cut off, and nothing is written over",
         "the second time adds nothing" in sec and "finished by the next one" in sec and "never over a file" in sec and "IMG_0001 (2).jpg" in sec)
    case("(v35) the lines it tells the Assistant to say are the ones the scripts print", "Added 48 photos and 3 videos to your library. They stay where they are: nothing was copied or moved." in sec
         and '"added": "Added {what} to your library. {they} where {are}: nothing was copied or moved."' in points and "That shoot is already in your vault, from its post kit." in sec
         and '"from_kit": "That shoot is already in your vault, from its post kit."' in src)
    case("(v35) the old way is still a command, asked for by name: `vault.py add \"<the folder>\" --copy`, and its line is still vault.py's",
         '`python3 <scripts>/vault.py add "<the folder>" --copy`' in sec and 'ad.add_argument("--copy"' in src
         and "Copied {n} finished photo{s} into your vault. Your originals weren't moved." in src)
    case("the exit codes the part names are the ones vault.py gives (4 not a folder to add, 1 a copy stopped or did not match)",
         "Exit 4 means" in sec and "Exit 1 means" in sec and "return 4" in src and "return 0 if res[\"ok\"] else 1" in src)
    tsec = re.sub(r"\s+", " ", tour(SM / "parts" / "post-kit.md"))     # the page's own buttons are in its look-up file
    case("+ Add to my library: the two adds the part names are the page's own", "**Add an older shoot (a folder)**" in tsec and "**Add photos or clips**" in tsec
         and '"add_shoot": "Add an older shoot (a folder)"' in lib and '"add_files": "Add photos or clips"' in lib and '"add": "+ Add to my library"' in lib)
    case("the core's table sends show my library, show my vault and add this folder to my library to that section",
         '| "show my library", "open my library", "what\'s my library?", "show my vault", "open my vault"' in core and '"add this folder to my library", "put these photos in my library", "add my old Hawaii shoot" | `parts/library.md`, "Your library" |' in core)
    # (her v35, Dec 1: My vault is a cream row on the post kits page, not the dark card; the page is headed Your post kits)
    # (v36 fix round: the page's two cards are Your library and Single posts, as post_kits.py draws them)
    case("hello.md says the post kits page has Single posts as a cream card and Your library in the top bar (v42), and names the page",
         "Your library is in the top bar" in tour(SM / "parts" / "hello.md") and "**Open my library**" not in tour(SM / "parts" / "hello.md") and "**+ New single post**" in hello   # v42: no library card on the post kits page and "**My vault** first" not in hello
         and "**+ Single post** asks" not in hello and "a dark card" not in hello
         and "The post kits page" in tour(SM / "parts" / "hello.md"))
    hb = read(SM / "scripts" / "post_kits.py")
    case("... and the page's title in the code is hers", '"h1": "Your <em>post kits</em>"' in hb and '"v_open": "Open my library"' in hb and '"v_name": "Your library"' in hb)
    case("where-things-live names the add log and what the page follows, as vault.py names them",
         "`.kit/vault-adds.json`" in where and 'ADDS = "vault-adds.json"' in src and "`.kit/vault-add-job.json`" in where and 'ADD_JOB = "vault-add-job.json"' in src)
    for key in ("status", "size", "mtime", "sha256"):
        case(f"where-things-live names the log's `{key}`, and vault.py writes it", f"`{key}`" in where and f'"{key}"' in src)
    case("it says what makes the vault: ensure, add, or the card's press, never a page being opened",
         "or `vault.py add`, or the press of Open the post kit on My vault's card" in where and "never because a page was opened" in where)


def check_vault_reel_clips():
    """The vault's reel page and "Find my clips in my vault" (Nicole's v29, 1.5; stage 9): the instructions, held to the code."""
    print("\nThe vault's reel page: clips from every shoot, and Find my clips in my vault (Nov 19)")
    core, reel, arr, where = read(SM / "SKILL.md"), read(REEL / "SKILL.md"), read(SM / "parts" / "arrange.md"), read(SM / "parts" / "where-things-live.md")
    src, page = read(SM / "scripts" / "vault.py"), read(SM / "scripts" / "reel_page.py")
    case("the reel skill has a Find my clips in my vault section", '\n## Find my clips in my vault: "Find my clips in my vault"\n' in reel)
    sec = _secs(reel, '## Find my clips in my vault: "Find my clips in my vault"')
    case("the line it names is the one the page hands out", '"vc_line": "Find my clips in my vault"' in page and '**"Find my clips in my vault"**' in sec)
    case("`vault.py clips` and `vault.py use-clips`, commands vault.py has, with --reel and --clips as the part writes them",
         '`python3 <assistant scripts>/vault.py clips [--reel "<the vault reel\'s name>"]`' in sec and 'add_parser("clips"' in src
         and '`python3 <assistant scripts>/vault.py use-clips [--reel "<name>"] --clips "<shoot\'s folder>:<id>,<shoot\'s folder>:<id>"`' in sec and 'add_parser("use-clips"' in src)
    case("choose by the words, never by watching a video; what they typed is the whole brief; nothing typed, ask", "**Choose by the words, never by watching.**" in sec
         and "never open a video to choose" in sec and "is the whole brief (rule 11)" in sec and "ask what the reel is about, one short question" in sec)
    case("unnamed clips: offer Name my clips for <shoot>, never guess", '"Name my clips for <shoot>"' in sec and "Never guess what an unnamed clip shows." in sec and 'Offer: \\"Name my clips for' in src)
    case("the same add as the page's, checked whole, twice changes nothing, never any other way and never a copied video", "the same add as the page's + Add" in sec
         and "running it twice changes nothing" in sec and "**Never write a clip into the vault's records any other way,**" in sec and "never copy a video into the vault to use it" in sec
         and "reel_page.add_from(" in src)
    case("it says what is different in the vault: the look is of the vault's own videos, a photo is needed, the talking page's videos",
         '**"Look through my footage for My vault" looks only through videos they added to the vault itself**' in sec and "needs at least one photo somewhere in the vault" in sec
         and "the videos it can lay over the talk are the vault's own" in sec and "members=False" in read(SM / "scripts" / "footage.py"))
    case("arrange.md has The vault's reel page", "\n## The vault's reel page\n" in arr)
    sec = tour_sec(SM / "parts" / "arrange.md", "## The vault's reel page")     # the part's section with its look-up section
    case("its words are the page's: the top, Your clips, Added to my vault, From its post kit, + Add and ✓ Added, Your clips for this reel",
         all(x in sec for x in ('"My vault · Reel"', '"Make my reel."', "From your vault: any clips and photos, from any of your shoots.", 'Step 1 is "Your clips"', "**Added to my vault**",
                                '"From its post kit · 10 clips"', "**+ Add**", "**✓ Added**", "**Your clips for this reel**", '"1 found"'))
         and all(x in page for x in ('"My vault · Reel"', '"title_vault": "Make my reel"', '"vc_added": "Added to my vault"', '"vc_from": "From its post kit · {n} clips"', '"vc_add": "+ Add"',
                                     '"vc_added_tile": "✓ Added"', '"clips_wl": "Your clips for this reel"', '"vc_found": "{n} found"')))
    case("no video is copied, nothing is written into the shoot's post kit, and what is not there yet is said", "No video is copied and nothing is written into the shoot's post kit." in sec
         and "**Not there yet, say so plainly if asked:**" in sec and "does not open while the vault has no photo at all" not in sec
         and "**A vault with video clips and no photo at all** still opens its reel page" in sec and "No photos in the vault yet" in sec)
    # (v36 fix round: the vault reel's line is an older line now; their own words go the library way)
    case("the core's table sends the pasted line to the reel skill's section and to arrange.md's, and their own words to the library",
         '| only "Find my clips in my vault" pasted from an old vault reel\'s page' in core
         and 'the reel skill\'s "Find my clips in my vault" (`../assistant-make-a-reel/library-and-vault.md`), and `parts/reel-page-vault-and-single.md`, "The vault\'s reel page" |' in core
         and '"make a B-roll from my vault" or "from my library") it is + New single post (B-roll), then "Pick from my library"' in core)
    case("where-things-live says where the vault's clips live: nothing copied, from {kit, id}, the vault's own .kit/footage, vault_ask",
         "**The vault's clips.**" in where and "`Footage/<shoot's folder>/<file name>`" in where and "`from: {kit: <shoot's folder>, id: <that clip's id>}`" in where
         and "`<vault>/.kit/footage/`" in where and "`vault_ask`" in where and '"vault_ask"' in page and '"from": {"kit": fk, "id": fid}' in page)


def check_vault_reel_photos():
    """The vault's photos step and "Pick my reel photos from my vault" (Nicole's v29, 1.5; stage 10): the instructions, held to the code."""
    print("\nThe vault's reel page: photos folded by shoot, photo search, Pick my reel photos from my vault (Nov 19)")
    core, reel, arr, where = read(SM / "SKILL.md"), read(REEL / "SKILL.md"), read(SM / "parts" / "arrange.md"), read(SM / "parts" / "where-things-live.md")
    src, page = read(SM / "scripts" / "vault.py"), read(SM / "scripts" / "reel_page.py")
    step2 = _secs(reel, "## Step 2: when they ask for your pick")
    case("the reel skill's Step 2 has the vault's line, the one the page hands out", '**In My vault the line is "Pick my reel photos from my vault"**' in step2
         and '"photo_for": "Pick my reel photos from my vault"' in page and '"photo_plain": "Pick my reel photos from my vault"' in page)
    case("the note first, with the command as it is", '`python3 <assistant scripts>/reel_page.py note "My vault" [--reel "<the reel\'s name>"]`' in step2 and "This is the vault:" in page)
    case("narrow before looking: the shoots' notes, then vault.py find with the note's own words, then sheets of the shortlist only, commands vault.py has",
         "**Notes first, then narrow before you look** (never every sheet of the library)" in step2 and "library_page.py shoots" in step2
         and '`python3 <assistant scripts>/vault.py find "<the note\'s own words>" --photos`' in step2 and '`python3 <assistant scripts>/vault.py relist --sheets --only "<the numbers find printed>"`' in step2
         and '"--only"' in src and "def shortlist_sheets(" in src and "never search for something the note did not say" in step2 and "It is a shortlist, not the answer" in step2)
    case("48 to a sheet is the reel script's own number", "48 to a sheet" in step2 and "PER_SHEET = 48" in read(REEL / "scripts" / "reel.py"))
    case("with no note: the shoots' best frames; the whole vault's sheets only when they ask, saying how many photos first",
         "**With no note:** the shoots' best frames are the shortlist" in step2 and "Only when they ask you to look through everything, say how many photos first" in step2
         and "`vault.py relist --sheets` draws every photo" in step2)
    case("saved with kit.py picks under the vault's numbers, for that reel; the note decides what may go in",
         '`python3 <assistant scripts>/kit.py picks "My vault" --reel <vault numbers, in play order, marked> [--for-reel "<reel\'s name>"]`' in step2
         and "**The note decides what may go in**" in step2 and "never widen it" in step2)
    case("the strip in the vault names the vault as --kit and its own Photos folder", '`reel.py strip --kit "<the vault\'s folder>" --folder "<the vault\'s own Photos folder>" --picks ...`' in step2)
    sec = tour_sec(SM / "parts" / "arrange.md", "## The vault's reel page")     # the part's section with its look-up section
    case("arrange.md's words for the photos step are the page's: the grid's heading, Added to my vault, + Add photos, From its post kit, found, her progress line",
         all(x in sec for x in ('**Photos.** "Choose your photos"', "**All your photos, from every shoot in your vault**", "**Added to my vault** open on top", "**+ Add photos**",
                                '"From its post kit · 72 photos"', '"3 found"', '"Getting your photos ready to search: 40 of 72."'))
         and all(x in page for x in ('"all_summary": "All your photos, from every shoot in your vault"', '"vp_added": "Added to my vault"', '"vp_add_photos": "+ Add photos"',
                                     '"vp_from": "From its post kit · {n} photos"'))
         and '"getting": "Getting your photos ready to search: {done} of {total}."' in read(SM / "scripts" / "photo_words.py"))
    case("it says search finds what is in a photo, and what to say while a shoot is still being looked at", "**The search finds what is in a photo**" in sec
         and "tell them to give it a moment rather than that nothing matches" in sec and "`parts/describing-photos.md`" in sec)
    case("it points the pasted line at the reel skill's Step 2 with the same commands", '**The line to copy there is "Pick my reel photos from my vault"**' in sec
         and '`vault.py find "<the note\'s own words>" --photos`' in sec and '`vault.py relist --sheets --only "<those numbers>"`' in sec and "The note decides what may go in." in sec)
    case("the stage 9 line that the photos step is the plain one is gone", "the photos step in the vault is still the plain one" not in arr)
    case("the core's table has a row for the pasted line, as an older line, and their own words go to the library (the description is not touched)",
         'only a line pasted from an old vault reel\'s page' in core and '"Pick my reel photos from my vault" (the reel\'s name and ", and follow my note" may follow)' in core
         and 'the reel skill\'s Step 2, "In My vault the line is..." (`../assistant-make-a-reel/picking.md`), and `parts/reel-page-vault-and-single.md`, "The vault\'s reel page" |' in core
         and '"moms laughing, from any shoot") it is the library: + New single post, then "Pick from my library"' in core)
    case("where-things-live says where the shortlist's sheets go", "**The vault's sheets.**" in where and "`.kit/reels/shortlist/`" in where and 'wd / "shortlist"' in src)
    case("our search placeholder is in OUR words, a draft, and her mock-up's is nowhere", '"vp_search_ph": "laughing, a kiss, green backdrop, Hannah"' in page and "Search by shoot: maternity" not in page.split("VAULT_PICK_OUR_WORDS = {", 1)[1].split("}", 1)[0])


def check_create_tiles():
    """The home page's four tiles ask which shoot (Nicole's v30, section 4; stage C): what the parts say, held to the code."""
    print("\nThe four tiles: Create a reel, which shoot? (Nov 21)")
    hello, photos, where = read(SM / "parts" / "hello.md"), read(SM / "parts" / "photos-in.md"), read(SM / "parts" / "where-things-live.md")
    home, ns, cd = read(SCRIPTS / "home.py"), read(SCRIPTS / "new_shoot.py"), read(SCRIPTS / "create_dialog.py")
    # (since Nicole's v35 the small line under + A new shoot is cut from her New post kit box's own line: the box adds
    # photos like Lightroom, so "Pick the folder" is no longer what the row does)
    for line in ("Start something new, or pick a post kit.", "Add the finished photos and videos from your shoot. One, ten or all of them.", "Build a new post kit",
                 "Create a single post", "When you just want to make one post, not a whole post kit", "Your most recent post kits",
                 "Start something new.", "Search your post kits"):
        case(f"hello.md says her line, and the home page has it: {line}", line in tour(SM / "parts" / "hello.md") and line in home)
    case("hello.md says where each tile lands (her v34: no Captions tile; Post kits opens the post kits screen and asks nothing; v36: Post kits first)",
         all(t in hello for t in ("Reels to the reel page", "Carousels to the carousel designer", "Stories to the stories designer",
                                  "it just opens the post kits screen")) and "four photo tiles: Post kits, Reels, Carousels, Stories" in tour(SM / "parts" / "hello.md")
         and "Captions to the words page" not in hello and '"t_kits": "Post kits"' in home and "t_captions" not in home
         and 'TILES = (("", "t_kits"), ("reel", "t_reel"), ("carousel", "t_carousel"), ("stories", "t_stories"))' in home)
    case("hello.md says the window's six most recent, the search through all, and Back (v36 sections 16 and 18)",
         all(x in tour(SM / "parts" / "hello.md") for x in ("the six worked on last", "Search to find any of your N post kits.", "Back works in the window", "leaves no dead Back press behind")) and "const RECENT = 6;" in home and '"mk_more": "Search to find any of your {n} post kits."' in home)
    case("hello.md and photos-in.md say + A new shoot copies, never moves, and lands on the page they tapped",
         "copied and checked, never moved" in hello and "not on the post kit" in hello and "the folder they picked is only read" in photos)
    case("photos-in.md's by-hand line is a command new_shoot.py has", '`python3 <scripts>/new_shoot.py make "<folder>"`' in photos and 'add_parser("make"' in ns)
    # (v35: the home page's + A new shoot opens the New post kit box, so hello.md names that box and its part; the
    # status command stays new_shoot.py's and photos-in.md's, for a shoot made from the chat)
    case("hello.md sends + A new shoot to the New post kit box, and photos-in.md keeps new_shoot.py's status line",
         "`new_kit_box.py`" in hello and "+ New post kit" in hello and "`python3 <scripts>/new_shoot.py status`" in read(SM / "parts" / "photos-in.md") and 'add_parser("status"' in ns)
    case("where-things-live names the log and the job record new_shoot.py writes", ".studio/new-shoots.json" in where and "new-shoot-job.json" in where
         and 'LOG_NAME = "new-shoots.json"' in ns and '"new-shoot-job.json"' in ns)
    case("the routes the page asks are create_dialog.py's", all(r in cd for r in ('"/make-list"', '"/make-new-status"', '"/make-new"', '"/make-vault"')))



def check_v30_finish():
    """Stage F of v30 (Nov 22): the core sends + A new shoot to its part, a PC hears about the tiles, the parts count
    the home page's files right, and nothing tells them to click a Make posts from a shoot button the home page no
    longer has."""
    print("\nv30's loose ends: + A new shoot in the core, on a PC, and the come-back line (Nov 22)")
    skill, photos, pc = read(SM / "SKILL.md"), read(SM / "parts" / "photos-in.md"), read(SM / "parts" / "on-a-pc.md")
    where, hello = read(SM / "parts" / "where-things-live.md"), read(SM / "parts" / "hello.md")
    rows = [ln for ln in skill.splitlines() if ln.startswith("|") and "+ A new shoot" in ln]
    # (v36 fix round: + Build a new post kit opens the + New post kit box, so the row sends it to that section)
    case("the core's table has a row for + A new shoot (+ Build a new post kit), sending it to the box's section in new-kit-box.md (split from photos-in.md)",
         len(rows) == 1 and "`parts/new-kit-box.md`, \"+ New post kit: adding photos is like Lightroom\"" in rows[0]
         and "`new_kit_box.py finish`" in rows[0] and "**+ New post kit: adding photos is like Lightroom" in photos, rows)
    case("photos-in.md says new_shoot.py status answers what happened", "`python3 <scripts>/new_shoot.py status`" in photos)
    case("on-a-pc.md says how the tiles and + A new shoot work on a PC, and the chat's way when the window can't open",
         "+ A new shoot" in pc and "no face finder" in pc and '`python3 <scripts>/new_shoot.py make "<folder>"`' in pc)
    case("where-things-live counts three small files of the home page's own (the hello's is the third)",
         "keeps three small files of its own" in where and "two small files" not in where and "home-hello.json" in where)
    # v38 (Nicole, Dec 2): Back up a card and My editing queue are stacked on the LEFT now, My posting queue on the right
    case("hello.md no longer says the three cards sit side by side", "three light cards side by side" not in hello and "stacked on the left" in tour(SM / "parts" / "hello.md"))
    told = {n: read(SM / "parts" / n) for n in ("backup.md", "after-the-report.md")}
    told["the reel skill"] = read(SKILLS / "assistant-make-a-reel" / "SKILL.md")
    told["first_look.py"] = read(SCRIPTS / "first_look.py")
    stale = [n for n, x in told.items() if "click Make posts from a shoot" in x]
    case("nothing tells them to click Make posts from a shoot (the home page has no such button since v30)", not stale, stale)


def check_chat_no_reminders():
    """Nicole, Nov 22: "i dont think the chat needs the reminders. either." The chat never leads with what is due or
    late, in any conversation or hello: the first-thing checks no longer run the two reminders commands or say
    "Heads up: ...", and the chat's hello stages say no due or late items. The page check-offs, updates and
    home.py pending stay; asked "what's due?", the chat answers; calendar reminders and a phone tap they asked for
    are untouched. (Before this, SKILL.md opened every conversation with those lines on purpose.)"""
    print("\nThe chat never opens with reminders (Nicole, Nov 22)")
    skill = read(SM / "SKILL.md")
    first = skill.split("## First thing, every time", 1)[-1].split("## Read the part before you act", 1)[0]
    case("the first-thing checks no longer run edit_queue.py reminders or posting_queue.py reminders",
         "## First thing, every time" in skill and not re.search(r"`python3 <scripts>/(?:edit|posting)_queue\.py reminders", first), first[:300])
    case("...and say the chat never opens with reminders, naming where they live and that a question is answered",
         "**The chat never opens with reminders" in first and "Don't run `edit_queue.py reminders` or `posting_queue.py reminders`" in first
         and "My editing queue and Your grid cards" in first and "answer it (`parts/editing-queue.md`, `parts/posting-queue.md`)" in first)
    case("...while the page check-offs, the update check, home.py pending and Pick again still run first",
         "`python3 <scripts>/edit_queue.py offers --mark`" in first and "updates.py check" in first
         and "home.py pending" in first and "peek_sheets.py asks" in first)
    case("...and calendar reminders and a phone tap they asked for are kept", "Posting-day reminders on their calendar" in first and "phone tap" in first)
    stale = [rel(f) for f in instruction_files() if "Heads up: the Garcia" in read(f) or "Anything they print goes first" in read(f)]
    case("no instruction still opens a conversation with \"Heads up: ...\" lines", not stale, stale)
    named = []
    for f in instruction_files():
        for ln in read(f).splitlines():
            if re.search(r"(?:edit|posting)_queue\.py reminders", ln) and "Don't run" not in ln and "scheduled task" not in ln:
                named.append((rel(f), ln[:120]))
    case("the reminders commands are named only for a phone tap they asked for (a scheduled task), never to say in the chat", not named, named)
    hello = read(SM / "parts" / "hello.md")
    stages = {k: next((ln for ln in hello.splitlines() if ln.lstrip().startswith(f'- **"{k}"')), "") for k in ("getting-started", "regular")}
    case("the chat's hello: getting-started and regular no longer say what is due or late",
         all(stages.values()) and not any(re.search(r"due or late[,)]|anything due or late", v) for v in stages.values()), stages)
    case("...and every stage is told never to open with what is due or late", "never open with what is due or late:" in hello)
    pq, pc, after = read(SM / "parts" / "posting-queue.md"), read(SM / "parts" / "on-a-pc.md"), read(SM / "parts" / "after-the-report.md")
    case("posting-queue.md no longer says the start-of-conversation lines are said in the chat",
         "Those are said in the chat" not in pq and "The chat never opens with what is due to post" in pq)
    case("on-a-pc.md's first conversation no longer lists the reminders as a first-thing check", "(the reminders, `home.py pending`)" not in pc)
    case("after-the-report.md no longer promises the heads-up whenever they open the Assistant",
         "will show whenever they open the Assistant" not in after and "My editing queue card" in after)
    # The final check of v31-prep (Nov 22): home.py's hello words are what `home.py hello` hands Claude, so they say the same.
    hw = read(SM / "scripts" / "home.py").split("HELLO_WORDS = {", 1)[-1].split("}", 1)[0]
    case("home.py's hello words for getting-started and regular no longer ask for the day's rundown, and say never what is due",
         "The day in" not in hw and hw.count("never what is due") + hw.count("Never what is due") == 2, hw)
    case("the core no longer counts a tile press among presses that may only be someone looking (tiles never reach pending)",
         "See all my post kits or a tile may only be" not in skill and "a press on the Post kits tile may only be someone looking" in skill
         and "a press on See all my post kits may only be" not in skill   # (her v34, Nov 30: that button is the Post kits tile now)
         and "Back up a card or See all my post kits may only be someone looking" not in skill)
    # (v39: the old posting page is Your grid; how many tiles it draws is the page's own, GRID_MOST, and the part claims no number)
    case("posting-queue.md claims no number of posts for Your grid that the page could contradict",
         "12 to 15 posts" not in pq and "up to five rows" not in pq and "const GRID_MOST = 12;" in read(SCRIPTS / "ideas_page.py")
         and "three across" in tour(SM / "parts" / "posting-queue.md"))
    q = read(SM / "parts" / "editing-queue.md")
    case("asked, the chat still answers: \"what's due\" is in the core's table and opens the queue in editing-queue.md",
         any("\"what's due\"" in r and "parts/editing-queue.md" in r for r in table_rows(skill)) and "\"what's due?\"" in q)


def check_reel_words():
    """Retired in v36 (no captions); kept as code nothing calls. Nicole, Nov 23: "each reel gets its own caption". The instructions say so wherever a reel's words are
    written, read or queued, name the command's --reel and carry-reel as words.py has them, never tell the chat
    to guess a reel, and no longer say a shoot's reels share one caption."""
    print("\nEach reel has its own words (Nicole, Nov 23)")
    skill = read(SM / "SKILL.md")
    part, post, kitp, where = (read(SM / "parts" / n) for n in ("words.md", "posting-queue.md", "post-kit.md", "where-things-live.md"))
    w, wp = read(SM / "scripts" / "words.py"), read(SM / "scripts" / "words_page.py")
    case("words.md has the section, in her words", '## Each reel has its own words (Nicole, Nov 23: "each reel gets its own caption")' in part
         and "**Every reel has its own answers, its own caption, its own ten hooks and its own picked hook.**" in part)
    case("...the lines the page hands out name the reel after a comma, as the page writes them",
         '"Ask me about the Beach reel, White Backdrop"' in part and '"talk_line_reel": "Ask me about the {short} reel, {reel}"' in wp
         and '"write_line_reel": "Write my words for the {short} reel, {reel}"' in wp)
    case("...every reel command takes --reel, and words.py has it on each of them",
         'add `--reel "<reel name>"` to `ask`, `answer`, `show`, `draft`' in part and w.count('add_argument("--reel"') >= 3)
    case("...never guess which reel: the command stops and lists the names, and the chat asks",
         "**Never guess which reel.**" in part and "the command stops, saves nothing, and lists the reels by name" in part
         and "each reel has its own words. Say which one with --reel" in w and '"this shoot has 2 reels, and each reel has its own words"' in part)
    case("...a shoot with one reel needs none of it", "**A shoot with one reel needs none of this.**" in part)
    case("...carry-reel is named as words.py has it, answers only, never over a reel's own",
         '`words.py carry-reel "<kit>" --from "Reel 1" --reel "<this reel>"`' in part and 'sub.add_parser("carry-reel")' in w
         and "The caption and the hooks are never copied" in part and "It never writes over answers a reel already has." in part)
    case("...the page's own button for it is named as the page writes it", '"Use my answers from Reel 1"' in part and '"from_yes": "Use my answers from {from}"' in wp)
    case("...no command copies a caption between reels, and the chat says so", "there is no command that copies a caption from one reel to another" in part)
    case("...reels made before this: the one caption is the first reel's, the others have none", "that caption and those hooks are the shoot's first reel's now" in part)
    case("...the commands block has carry-reel and says --reel is needed with several reels",
         'words.py carry-reel "<kit>" --from "<a reel\'s name>" --reel "<another reel\'s name>"' in part
         and '`words.py draft "<kit>" reel --reel "White Backdrop" --file <d.json>`' in part)
    case("...and the traps name both mistakes", "Writing one reel's words without `--reel` when the shoot has several" in part
         and "Giving two reels of one shoot the same caption." in part)
    case("posting-queue.md: the caption question, the panel, the reminder and Open my words are that reel's own",
         "when THAT reel has no caption" in post and "shows that reel's own caption and its own picked hook" in post
         and "never borrows another reel's" in post and "a reel's post reads that reel's own words" in post
         and '`--reel "<reel name>"`, since each reel has its own caption' in post)
    case("...and it names the kit page's list of reels in Your words as the page writes it",
         all(('"' + x + '"') in read(SM / "scripts" / "kit.py") for x in ("caption ready", "told, not written yet", "not written yet"))
         and '"caption ready · 10 hooks, 2 picked", "told, not written yet", "not written yet"' in post)
    case("post-kit.md points a shoot with several reels at each reel's own words", "**A shoot with several reels: each reel has its own caption and hooks**" in kitp)
    case("where-things-live.md says where a later reel's words are kept, as words.py keeps them",
         "`pieces.reels.<the reel's id>`" in where and 'LATER = "reels"' in w and "a shoot with one reel has no such part" in where)
    case("the core's table sends a line with a reel's name after a comma to words.md",
         any("with a reel's name after a comma" in r and "parts/words.md" in r for r in table_rows(skill)))
    stale = [rel(f) for f in instruction_files() if re.search(r"one caption (and one set of hooks )?for (all of )?(the|a) shoot's reels|words page has one Reel tab", read(f))]
    case("no instruction still says a shoot's reels share one caption", not stale, stale)
def check_nov23_engine():
    """Nicole's Nov 23 answers, the backup's engine: the six photos are a first look (no keyword, no client note),
    and a backup started from the home page can be read and carried on from the chat."""
    print("\nNov 23: a first look, no client note, and a backup started from the home page")
    part = lambda n: read(SM / "parts" / n)   # noqa: E731
    skill, b, s, c, a, w = read(SM / "SKILL.md"), part("backup.md"), part("sneak-peeks.md"), part("client-note.md"), part("after-the-report.md"), part("where-things-live.md")
    case("sneak-peeks.md is the first look now: the page's line, six per shoot, the close look and the checked lines kept",
         "a first look, so the photographer sees what they got" in s and "no Pick again or Show me more button" in s and "six per shoot, always" in s and "peek_sheets.py closer" in s and "--checked" in s
         and "peek_sheets.py taste" in s)
    case("... and it never says the six are for a client, are sneak peeks to send, or are marked in Lightroom",
         "send your client" not in s and "marks each pick in Lightroom" not in s and "to send the client" not in s
         and "Never say a photo is marked, tagged or findable in Lightroom" in s)
    case("... an older backup's 'sneak peek' sidecars are left where they are, and it says what to answer",
         "They are left exactly where they are" in s and "New backups don't." in s)
    case("... a backup started from the home page picks none (BY_TIME_PICKS is off), and no Pick again is offered for it",
         "A backup started from the home page picks none" in s and "Never offer to \"pick again\"" in s and "BY_TIME_PICKS = False" in read(SCRIPTS / "night.py"))
    case("backup.md: step 8b is the first look, step 8c says no note is written or offered",
         "8b. **The first look (exit code 7).**" in b and "8c. **No note to the client.**" in b
         and "the sneak peeks are in it" not in b and "the notes (8c)" not in b)
    case("no instruction still tells the Assistant to save a client note onto the report",
         not [n for n in ("backup.md", "after-the-report.md", "first-backup-setup.md", "client-note.md", "hello.md", "sneak-peeks.md")
              if "client_note.py save" in part(n) or "client_note.py setup" in part(n) or "client_note.py facts" in part(n)])
    case("what they say about a card is still kept (client_note.py told), in backup.md and in the retired part",
         "client_note.py told --night" in b and "client_note.py told --night" in c)
    rows = [ln for ln in skill.splitlines() if ln.startswith("|") and "A backup started from the home page" in ln]
    case("the core's table sends 'is my backup done?' and 'A backup is already running.' to backup.md's own section",
         len(rows) == 1 and "is my backup done?" in rows[0] and "A backup is already running." in rows[0]
         and "## A backup started from the home page\n" in b, rows)
    case("the core's first-thing check and table call the six first-look photos, never sneak peeks",
         "six first-look photos" in skill and "sneak peek" not in skill.lower())
    sec = b[b.find("## A backup started from the home page"):b.find('## "What are my settings?"')]
    case("backup.md: how a page-started backup went is read with backup_job.py status --words, and never a path read out",
         "backup_job.py status --words" in sec and "Never read a path from it out loud" in sec and "serve_report.py" in sec)
    case("... split by time at four quiet hours, placeholder names, the six chosen by a script",
         "quiet for four hours" in sec and "\"Shoot 1\", \"Shoot 2\"" in sec and "No first-look photos are chosen for it" in sec and "past midnight stays one shoot" in sec)
    case("... a problem is carried on with Try again or backup_job.py start, under the same name",
         "**Try again**" in sec and "backup_job.py start --source" in sec and "picks up under the same name" in sec)
    case("... one backup at a time, and eject's own line while a backup runs from the card",
         "A backup is already running." in sec and "start nothing" in sec and "A backup is still running from this card. It won't be long." in sec)
    case("... a folder instead: a HEIC by the file's own time, an undated file kept and said, never hidden",
         "by the file's own time" in sec and "kept with the backup's records" in sec)
    sys.path.insert(0, str(SM / "scripts"))
    try:
        import backup_lock
        import backup_job
        case("the lines the instructions quote are the ones the scripts say",
             backup_lock.BUSY in sec and backup_lock.BUSY_CARD in sec and backup_job.OUR_WORDS["busy"] == backup_lock.BUSY)
    except Exception as e:  # noqa: BLE001
        case("the lines the instructions quote are the ones the scripts say", False, repr(e))
    case("where-things-live.md names the job's record, the two locks, the log, and the by-time marks in a backup's records",
         all(x in w for x in ("backup-job.json", "backup-job.lock", "backup.lock", "backup.running.json", "logs/backup-job.log",
                              "\"placeholder\": true", "the backup, by time", "the file's own time")))
    case("after-the-report.md offers no note and names the first look",
         "Never offer one" in a and "The report has no **Pick again** or **Show me more**." in a)
def check_nov23_whole():
    """The four Nov 23 lanes together: the instructions say what the wired pages and scripts really do."""
    print("\nNov 23, the lanes together: Try again, a second copy not made, a backup still being made, the typed name")
    b, a = read(SM / "parts" / "backup-from-home.md"), read(SM / "parts" / "after-the-report.md")
    sys.path.insert(0, str(SM / "scripts"))
    import backup_popup as bp
    import backup_lock
    import name_shoots
    two = b[:b.find("## A backup started from the home page")]   # the status bullets moved out of "Two ways to start a backup"
    case("backup.md: a stopped page backup has Try again on the home card, as the page words it, and it starts the same backup again",
         "**Try again**" in two and bp.OUR_WORDS["try_again"] == "Try again" and "under the same name" in two)
    case("... a second copy that was not made leaves the backup Done, says so on the card in the page's words, and points at Make a second copy",
         '"' + bp.OUR_WORDS["second_not"] + '"' in two and "**Make a second copy**" in two and "the backup itself is whole" in two)
    case("after-the-report.md: nothing is renamed or joined while a backup is still being made, in the scripts' own line",
         backup_lock.BEING_MADE in a and "A second copy of this backup is being made right now. Try this again when it's done." in a and "never work around it" in a)
    case("... placeholder names are never typed into a box, and the name typed before the backup is said back as the page says it",
         '"Folder: Shoot 1_11-22-26"' in tour(SM / "parts" / "after-the-report.md") and name_shoots.OUR_WORDS["typed_before"].format(name="Aurora") in tour(SM / "parts" / "after-the-report.md")
         and "never guesses which shoot" in a)


def check_backup_box_nov23():
    """Back up a card is a box on the home page that starts the backup itself (Nicole's v31; built Nov 23)."""
    hello, backup, skill, where = (re.sub(r"\s+", " ", read(SM / "parts" / n)) for n in ("hello.md", "backup.md", "../SKILL.md", "where-things-live.md"))
    sys.path.insert(0, str(SM / "scripts"))
    import backup_popup as bp
    hello_t = re.sub(r"\s+", " ", tour(SM / "parts" / "hello.md"))   # with its look-up file, where the page's own words are
    case("hello.md: Back up a card opens a box on the home page; See all my backups opens Your backups, each shoot with See the report",
         "**Back up a card opens a box on the home page itself" in hello and "opens **Your backups**, the list of every card they've backed up" in hello
         and "each shoot with **See the report**" in hello and 'has the two steps (card in, paste "backup now")' not in hello)
    case("hello.md says the box's words as the page has them", bp.W("safe") in hello_t and bp.W("safety") in hello_t and bp.W("only_once").split(" After")[0] in hello_t
         and "Copying and checking (128 of 181)" in hello_t and bp.W("sorting") in hello_t and bp.OUR_WORDS["second_step"] in hello_t and bp.W("done_head") in hello_t
         and bp.W("no_wait") in hello_t and bp.W("second_add") in hello_t and bp.W("who_label") in hello_t)
    case("hello.md: a press on Back up a card never reaches the chat; nothing promises a notification",
         "`home.py pending` leaves it out, as it leaves out a tile" in hello and "never promise a tap or a notification for a backup started there" in hello)
    case("hello.md: asked how a backup works, the answer is the box, and the one thing it asks the first time",
         "The first time it asks one thing, where your backups should go" in hello and "I see we haven't backed up a card together yet" not in hello)
    case("backup.md: two ways to start; backup now in the chat still works; a running backup from the page is never doubled",
         "## Two ways to start a backup\n" in read(SM / "parts" / "backup.md") and '**"backup now" in the chat still works**' in backup
         and "never start another backup" in backup and "`python3 <scripts>/backup_job.py status`" in backup
         and "Never promise a notification or a phone tap for a backup started from the page" in backup
         and "asked every time and never remembered" in backup and "never at the same moment" in backup)
    case("the core: a press on Back up a card never shows in pending, and \"how's my backup going?\" goes to backup.md",
         "a press on Back up a card never shows here" in skill and "\"how's my backup going?\"" in skill)
    case("where-things-live.md names what the box keeps: the exact folder, never the second drive, and its one small note",
         "exactly the folder picked in the box" in where and "the second drive picked there is never saved" in where and "`~/.studio/backup-popup-start.json`" in where)
    case("hello.md no longer speaks of a Back up a card screen: the list is the Your backups screen",
         "Back up a card screen" not in hello and "**The Your backups screen.**" in hello)
    # her v35 (Dec 1): Your backups is a list of shoots by month, and the report is the one page after a backup
    after = re.sub(r"\s+", " ", read(SM / "parts" / "after-the-report.md"))
    case("v35: backup.md says the Done card's link is the report, the Done bar's four buttons, and that Card 2 is in puts two cards on one report with their photos in folders of their own",
         "has **See the report**" in backup and "**Make a second copy**" in backup and "**Card 2 is in (same shoot)**" in backup and "**Close**" in backup
         and bp.OUR_WORDS["join_on"] in backup and "**Each card's photos stay in folders of their own**" in backup and "the card on the home page has Name them" not in backup)
    case("v35: after-the-report.md: the report is the one page after a backup, and a shoot can be renamed from its row in Your backups, said as the page says it",
         "The report is the one page after a backup" in after and "✓ Saved. The folder is renamed." in tour(SM / "parts" / "after-the-report.md") and "· Name them\")" not in after)
    case("v35: the core's table no longer sends anyone to the home page's Name them", "the home page's Name them" not in skill and "the pen on its row in Your backups" in skill)
    case("v35: where-things-live.md names what Card 2 is in keeps (private.with), and that the Your backups page keeps nothing", "`private.with`" in where and "The Your backups page itself keeps nothing" in where)
    case("v35: hello.md says Your backups as it is now: one row per shoot by month, the same box, the Saving to line, checked only when the records say so",
         "**one row per shoot**" in hello_t and "+ Back up a card" in hello_t and "Saving to G PAPA › CLIENT WORK" in hello_t
         and "\"✓ Every photo checked\" only when that backup finished with no problems and every copy was checked" in hello_t
         and "\"Two copies\" only when a second copy was made and checked too" in hello_t
         and "Say \"every photo checked\" or \"two copies\" only when the records say so" in hello and "Just for you" not in hello and "Card safe to format" not in hello)
    case("v35: hello.md no longer says her \"Optional. Leave it blank\" idea of the name box", "blank when the card holds more than one shoot" not in hello)


def check_home_v34():
    """The home page after Nicole's v34 and v32 section 3 (Nov 30): what the parts say, held to the code."""
    print("\nThe home page, her v34 and v32: the first hello, Post kits, her starter photos, photos they chose (Nov 30)")
    hello, photos, pc, where = (read(SM / "parts" / n) for n in ("hello.md", "photos-in.md", "on-a-pc.md", "where-things-live.md"))
    home, hl, hp, sm = (read(SCRIPTS / n) for n in ("home.py", "hello_lines.py", "home_photos.py", "samples.py"))
    hello_t = tour(SM / "parts" / "hello.md")      # with its look-up file, where the page's own words are
    heading = re.search(r'FIRST_HEADING = "([^"]+)"', hl).group(1)
    under = re.search(r'FIRST_LINE = "([^"]+)"', hl).group(1)
    case("hello.md says the first hello's two lines exactly as the page says them, for everyone",
         heading == "Hi! I\u2019m your Assistant." and under == "I\u2019m so glad you\u2019re here. I can\u2019t wait to get started with you."
         and f'"{heading}"' in hello_t and f'"{under}"' in hello_t and "the same two lines for everyone" in hello_t
         and "and I\u2019m so glad you\u2019re here.\", with no greeting over it" not in hello)
    case("hello.md says the line under the heading as the page has it, and that the button under the tiles is gone",
         '"Turn your shoot into reels, carousels, and stories."' in hello_t and '"s3_p": "Turn your shoot into reels, carousels, and stories."' in home
         and "no button under the tiles" in hello_t and "s3_see" not in home and "s3_create" not in home)
    case("hello.md says Captions is off the home page, and since v36 off everything",
         "There is no Captions tile" in hello_t and "there are no captions anywhere" in hello and "Your words" not in hello)
    case("hello.md's chat hellos name the three tiles that make something, never Captions",
         hello.count("Click Reels (or Carousels or Stories) on the page") + hello.count("click Reels (or Carousels or Stories) on the page") == 3
         and "Click Reels, Carousels or Stories on the page" in hello and "Stories or Captions" not in hello)
    case("a press on Post kits is kept as posts in the code, and hello.md and the core say so",
         'TILE_KITS_ITEM = "posts"' in home and "the Post kits tile as posts" in hello
         and "A press on the Post kits tile may only be someone looking" in hello)
    case("photos-in.md and on-a-pc.md name the tiles as they are now", "(Reels, Carousels or Stories; the Post kits tile opens the post kits screen and asks nothing)" in photos
         and "Reels, Carousels, Stories and Post kits" in pc)
    case("hello.md says the home photos are the ones they chose, a new set about every three hours, and that there is no picker on purpose",
         "the ones they already chose" in hello and "about every three hours" in hello and "SET_HOURS = 3" in hp and "There is no picker for these, on purpose" in hello
         and "home_photos.py show" in hello and 'if args[:1] != ["show"]' in hp)
    case("where-things-live.md names the kept set and its earlier version, and says a post kit's records are only read",
         "`~/.studio/home-photos.json`" in where and "`home-photos.prev.json`" in where and "never written there" in where
         and 'STATE = HOME / "home-photos.json"' in hp and 'STATE_PREV = HOME / "home-photos.prev.json"' in hp)
    case("hello.md and where-things-live.md say the starter photos ship now, framed by Nicole (no more 'none ship yet')",
         "none ship yet" not in hello and "five starter photos" in hello and "five starter photos" in where and "`samples.json`" in where and 'LAYOUT = "samples.json"' in sm)
    names = sorted(x.name for x in (SM / "samples").iterdir())
    case("... and they are in the plugin: her five photos, her samples.json, the README", names == ["01 header.jpg", "02 reels.jpg", "03 carousels.jpg", "04 stories.jpg", "05 post kits.jpg", "README.txt", "samples.json"], names)
    come = re.search(r'"come_back": "([^"]+)"', read(SCRIPTS / "first_look.py")).group(1)
    reel_skill = read(SM.parent / "assistant-make-a-reel" / "SKILL.md")
    # (her v35, Dec 1: the next step in her own words; it names no button on the home page any more)
    case("the report's come-back line is her v35 next step, and the backup part, the part after the report and the reel skill say it word for word",
         come == "When your edits are done, come back to your home base to start creating your content."
         and all(come in t for t in (read(SM / "parts" / "backup.md"), read(SM / "parts" / "after-the-report.md"), reel_skill)))


def check_v34_review_fixes():
    """The review of the joined version 11 (Nov 30): what the parts say about a single post, Just one video and
    "The Assistant places them", held to the code."""
    print("\nVersion 11's review: a single post in the parts, Just one video in the hello part, placing videos (Nov 30)")
    hello, photos, kitp, talk = (re.sub(r"\s+", " ", read(SM / "parts" / n)) for n in ("hello.md", "photos-in.md", "post-kit.md", "talking-reel.md"))
    reel_skill = re.sub(r"\s+", " ", read(SM.parent / "assistant-make-a-reel" / "SKILL.md"))
    core = read(SM / "SKILL.md")
    home, tp, tr, rp, kit = (read(SCRIPTS / n) for n in ("home.py", "talking_page.py", "talking_rec.py", "reel_page.py", "kit.py"))
    # (Nicole's v35 replaces Just one video with Single posts: the row is "Single post", in her row's own line, in every
    # one of the three boxes; version 11's row and its words are kept in home.py behind BOX_V35)
    small = re.search(r'"mk_single_post_small": "([^"]+)"', home).group(1)
    case("hello.md's description of the window has Create a single post in the page's words, and no Single posts row (v36 section 16)",
         "**Create a single post**" in hello and small in re.sub(r"\s+", " ", tour(SM / "parts" / "hello.md")) and '"mk_single_post": "Create a single post"' in home
         and "$('mkOne').hidden = make !== 'reel'" in home
         and "$('mkOne').hidden = make === 'captions'" in home and "BOX_V35 = True" in home and "mkSinglesRow" not in home)
    case("photos-in.md says how to get the single post's page address after one_video.py make (it prints only the tail)",
         "talking_page.py open \"<the name it printed>\"" in photos and "reel_page.py open \"<the name it printed>\"" in photos
         and "which prints the page to show in the pane" not in photos and "Its page: " in read(SCRIPTS / "one_video.py"))
    case("talking-reel.md: a single post has no sheet, so step 2 is skipped there and only Footage videos are placed",
         "## A single post" in read(SM / "parts" / "talking-reel.md") and "never run `kit.py sheet`" in talk
         and "A single post, or any post with no photos: there is no sheet." in talk and "place Footage videos only" in talk)
    case("... the reel skill no longer sends a single post through Step 1 for its numbered photos",
         "The one exception is a single post" in reel_skill and "never run Step 1 or `kit.py sheet` on it" in reel_skill)
    case("... and `photos` itself prints no sheet command for a post with no photos (talking_rec.NO_PHOTOS_HERE)",
         "NO_PHOTOS_HERE" in tr and "if no_photos(kit):" in tr and "do NOT run kit.py sheet" in tr)
    line = re.search(r'OUR_WORDS\["place_line_v"\] = \("([^"]+)"', tp).group(1)
    both, vids = (line.replace("{things}", t).replace("{short}", "<shoot>") for t in ("photos and videos", "videos"))
    case("the page's line to copy for photos and videos, and for videos alone, is in talking-reel.md word for word, and the core's row and the reel skill take it",
         both == "Place the photos and videos in my talking reel for <shoot>" and ('"' + both + '"') in talk and ('"' + vids + '"') in talk
         and '"the photos and videos" or "the videos"' in core and '"the photos and videos" or "the videos"' in reel_skill)
    case("post-kit.md says what a single post's own pages show now: its Reels card, its two-kind chooser, placing videos once one is in Footage",
         re.search(r'"single_reel_sub": "(Make a reel from this one video: talking to camera, or B-roll\.)', kit) is not None
         and "Make a reel from this one video: talking to camera, or B-roll." in re.sub(r"\s+", " ", tour(SM / "parts" / "post-kit.md")) and "offers only Talking to camera and B-roll" in kitp
         and 'SINGLE_NEEDS_PHOTOS = ("bts", "photos")' in rp and "only once a video is in its Footage folder" in kitp
         and "its talking page does not offer \"The Assistant places them\"," not in kitp)
    # (her v35, Dec 1: the post kits page has a Single posts ROW above the kits, post_kits.py)
    case("photos-in.md no longer says a single post is nowhere on the post kits page (it has a Single posts row there)",
         "**Single posts** row above the kits" in photos and '"sp_name": "Single posts"' in read(SCRIPTS / "post_kits.py"))


def check_v35_post_kits_page():
    """Nicole's v35, section 1 (Dec 1): the post kits page and Rename, as the parts tell the Assistant."""
    print("The post kits page and renaming a post kit (v35, Dec 1)")
    kitp = re.sub(r"\s+", " ", read(SM / "parts" / "post-kit.md"))
    core = read(SM / "SKILL.md")
    where = re.sub(r"\s+", " ", read(SM / "parts" / "where-things-live.md"))
    kit_py = read(SCRIPTS / "kit.py")
    case("post-kit.md has the post kits page as a section, with its button, its two rows and what a card shows",
         "## The post kits page" in read(SM / "parts" / "post-kit.md") and all(x in re.sub(r"\s+", " ", tour(SM / "parts" / "post-kit.md")) for x in ("**+ New post kit**", "**+ New single post**", "**Single posts** as a cream card", "it is in the top bar", "See archived", "Nothing made yet", "each reel once")))
    case("... renaming: the three places and the chat command, and that only the shown name changes",
         'kit.py rename "<a few words of the kit>" --to "<the new name>"' in kitp and "**It changes only the name the Assistant shows.**" in kitp
         and "Never rename a kit's folder or their photo folder yourself" in kitp and "**Your library keeps its name.**" in kitp
         and 'sub.add_parser("rename"' in kit_py and "def set_shown_name(kit, name):" in kit_py)
    case("... and it says honestly what keeps the earlier name (a post already on the calendar, the headings inside the pages, CapCut projects)",
         "What keeps the earlier name: a post already on the calendar (and its reminder)" in kitp and "CapCut projects already made" in kitp)
    case("... the name's cap in the part is the code's", "up to 60 letters" in kitp and re.search(r"^SHOWN_NAME_MAX = 60\b", read(SCRIPTS / "posts.py"), re.M))
    case("... the page's own cap for the kits shown at first is the code's", "Past 40 post kits" in re.sub(r"\s+", " ", tour(SM / "parts" / "post-kit.md")) and re.search(r"^SHOWN_AT_FIRST = 40\b", read(SCRIPTS / "post_kits.py"), re.M))
    case("the core's table sends rename a post kit and show my post kits to that section",
         '"rename the Hannah kit"' in core and '`parts/post-kits-page.md`, "The post kits page" |' in core)
    case("where-things-live names shown_name and that the folders are never changed by a rename",
         "`shown_name` in the kit's own `.kit/kit.json`" in where and "`shown_names_before`" in where and "are never changed by a rename" in where
         and re.search(r"^SHOWN_BEFORE_KEEP = 12\b", kit_py, re.M) and "the last 12 names" in where)
    case("no part still sends anyone to paste make my posts on the page", not re.search(r"Then paste this in the chat: make my posts\"? on", kitp)
         and "nothing on that page asks them to paste anything" in re.sub(r"\s+", " ", read(SM / "parts" / "photos-in.md")))


def check_v12_review_fixes():
    """The review of version 12: instruction lines that named things the pages no longer have (skill_text_check
    passed 915 of 915 with them in), and the lines for what the fix round changed."""
    print("\nversion 12's review: nothing in the instructions names a button or a section that is gone")
    skill, hello, after = read(SM / "SKILL.md"), read(SM / "parts" / "hello.md"), read(SM / "parts" / "after-the-report.md")
    queue, photos, backup = read(SM / "parts" / "editing-queue.md"), read(SM / "parts" / "photos-in.md"), read(SM / "parts" / "backup.md")
    case("hello.md: the home card after a backup has See the report, and no Name them button",
         'with **Name them**' not in hello and '"We found 3 shoots on your card" with **See the report**' in tour(SM / "parts" / "hello.md"))
    every = "\n".join(read(p) for p in sorted((SM / "parts").glob("*.md"))) + skill
    case("no part tells the Assistant the card has a Name them button to press (the ones that mention it say it is gone)",
         all("no " in ln.lower() or "gone" in ln.lower() or "any more" in ln.lower() or "before dec 1" in ln.lower() or "used to" in ln.lower()
             for ln in every.splitlines() if "**Name them**" in ln), [ln[:160] for ln in every.splitlines() if "**Name them**" in ln])
    case("after-the-report.md: a backed-up shoot lands in Uploaded shoots (the section's name again since her v36, Dec 1)",
         'lands in Uploaded shoots on the queue page' in after and 'lands under "Not in your queue"' not in after and "Uploaded shoots" in queue)
    case("the report gives no line to copy for naming folders any more, and nothing says it does",
         "the line the report gives to copy" not in skill and "When that line arrives" not in after and "Never tell them to press one of those three on the report." in after)
    sys.path.insert(0, str(SCRIPTS))
    import rename_shoot
    case("after-the-report.md: File names on a shoot whose post kit reads those files is refused, in the script's own words, and a folder rename is followed",
         rename_shoot.FILES_WORDS["has_kit"] in after and "the post kit follows the folder to its new name by itself" in after)
    case("editing-queue.md: Make posts from this shoot takes a folder only when its photos were taken at this shoot's moments, never on a file name alone",
         "a file name alone proves nothing" in queue and "another shoot's folder is never taken for this one" in queue)
    case("photos-in.md: + Add photos is on a post kit's own page too, and what it does on a kit whose photos were left where they were exported",
         "**+ Add photos** on a post kit's own page and on its reel page" in photos and "the reel page's button opens that folder instead" in photos)


def check_drive_safety():
    """The drive safety build: "is my card safe to format?", what to do at a stop, their own words in a command, and
    every new command, flag and line the parts name (each held to the script that has it)."""
    print("\nDrive safety: the card question, the stops, and the new ways on")
    core, part = read(SM / "SKILL.md"), lambda n: re.sub(r"\s+", " ", read(SM / "parts" / n)) if (SM / "parts" / n).exists() else ""
    stops, backup = part("stops.md"), part("backup.md")
    whole = " ".join(re.sub(r'"[ \t]*(?:#[^\n]*)?\n\s*(?:\+\s*)?f?"', "", read(p)) for p in sorted(SCRIPTS.glob("*.py")))
    row = next((ln for ln in core.splitlines() if ln.startswith("|") and "`parts/stops.md`" in ln), "")
    case("the core's table sends the card question, a stop and Tell the Assistant to parts/stops.md",
         "is my card safe to format?" in row and "a command stops" in row and "Tell the Assistant" in row, row)
    case("D3: the answer never comes from memory or an old report, only from the card that is in now",
         "Never answer from memory or a past backup's report." in stops and "studio_file.py cards" in stops and "night.py --check --source" in stops
         and "No card in:" in stops)
    yes, no = stops.partition("**Anything else: \"Keep the card.\"**")[::2]
    case("... only two lines mean yes, and both are night.py's own", '"This card is already safe"' in yes and '"The card is in the ledger."' in yes
         and "This card is already safe" in whole and "The card is in the ledger." in whole)
    case("... every doubtful case keeps the card: another card, unfinished, damaged, can't tell, a rename, a sample, an unread folder, a stop",
         all(x in no for x in ("PREFLIGHT OK", "Picking up where the backup left off", "damaged copies", "I can't tell", "a rename or join to finish",
                               "a sample", "not everything on it could be read", "any STOP or question")))
    case("... backup.md sends the question there, and its Done line calls a card safe only after a clean end",
         'or "is my card safe to format?": `parts/stops.md`' in backup and 'only when it ended clean, no "Keep the card"' in backup
         and "Keep the card: not everything on it could be read" in backup)
    never = stops[stops.find("**Never, to get past a stop:**"):stops.find("| The line |")]
    case("T17: a stop is never got past by hand: no file moved, renamed, copied or deleted, no record edited, no log used to undo, no card touched",
         all(x in never for x in ("move, rename, copy or delete a file of theirs with the shell", "edit, delete or swap a record", "undo moves by hand from a log",
                                  "write to, eject or format a card", "without the yes it names")))
    case("... with nothing left to try: change nothing more, say what is known, and keep the card",
         "change nothing more, say what is known, say this one needs Horizon Found, and keep the card" in stops)
    case("... the core holds the same rule", "never repair a file or record by hand" in core)
    lines = ("I can't tell whether this card is already backed up", "This card was backed up, but", "A rename or join of this backup has to finish first",
             "already exists at the destination and is different", "You already have a folder called", "is not the one your photos go on",
             "I can't read your settings", "own disk is full", "no longer match what came off the card", "I can't read my own note",
             "own records can't be read", "could not be matched", "STILL NEEDS A LOOK")
    missing = [x for x in lines if '"' + x not in stops or x not in whole]
    case("... each line the table names is one a script really says", not missing, missing)
    asked = [ln for ln in read(SM / "parts" / "stops.md").splitlines() if ln.startswith("|")] if stops else []
    flags = {"--again": "only when they ask", "--set-aside-differing": "On a yes", "--mine": "Only when they say it is their own drive", "adopt": "on their yes", "--another": "only if they ask",
             "reel_page.py set-aside": "only on a yes"}
    bad = [f for f, w in flags.items() if not any(f in ln and w in ln for ln in asked)]
    case("... and a flag that changes something stands beside the yes it needs", not bad, bad)
    n = len(read(SM / "parts" / "stops.md").split()) if stops else 0
    case("... the part stays short (1,000 words at most; 700 before the review's new stops)", 0 < n <= 1000, n)
    # every script and flag named by the new text exists in that script
    named = {"stops.md": ("night.py --check", "night.py --again", "night.py --set-aside-differing", "join_shoots.py --finish", "studio_file.py --mine", "studio_file.py --drive",
                          "studio_file.py found", "studio_file.py adopt", "edit_queue.py --place", "posts.py --another", "posts.py --home", "rename_shoot.py --standing", "reel_page.py set-aside"),
             "backup.md": ("night.py --second-asked", "clips.py --undo", "clips.py --only", "clips.py rotate", "client_note.py --text-file"),
             "backup-from-home.md": ("backup_job.py --words",), "second-copy.md": ("second_copy.py --asked", "second_copy.py --replace-lost"),
             "kit-points.md": ("kit_points.py repair", "kit_points.py back"), "new-kit-box.md": ("new_kit_box.py mend", "new_shoot.py --add", "new_shoot.py --name"),
             "arrange-shared.md": ("kit.py --from-before", "kit.py --number-again"), "carousel-picker.md": ("kit.py --bring-back", "kit.py set-aside"),
             "report-changes.md": ("shoot_report.py --card", "shoot_report.py unlink")}
    bad = [(p, x) for p, xs in named.items() for x in xs if x.split()[1] not in part(p) or '"' + x.split()[1] + '"' not in read(SCRIPTS / x.split()[0])]
    case("every command and flag the parts now name is in the part and in its script", not bad, bad)
    sec = part("second-copy.md")
    case("second-copy.md: --asked and --replace-lost only on their yes, never for a drive merely unplugged, and their changed files are theirs to move",
         "Only on a yes, the same command with `--asked`" in sec and "never merely unplugged" in sec and "only on a yes `--to" in sec and "They move them out of that folder first; you never do." in sec)
    home = part("backup-from-home.md")
    case("backup-from-home.md: a watchdog's stop is carried on with the printed arguments and no others; another card is refused",
         "backup_job.py status --words" in home and "use those and no others" in home and "Another card in the reader is refused" in home)
    case("first-backup-setup.md names the drives that get the one question", "Untitled or NO NAME, or sits in a card reader" in part("first-backup-setup.md")
         and "`NOT OFFERED: ...`" in part("first-backup-setup.md") and "NOT OFFERED" in whole)
    case("hello.md: settings that can't be read are not a first hello", '"settings-unreadable": they are not new' in part("hello.md") and '"settings-unreadable"' in whole)
    case("kit-points.md and new-kit-box.md: a damaged record is repaired by its command, and what it could not put back is added again",
         "read its lines back" in part("kit-points.md") and "add again with + Add photos and videos" in part("kit-points.md") and "`new_kit_box.py mend`" in part("new-kit-box.md"))
    case("arrange-shared.md: photos are numbered again only on their yes, told what it can do", "`--number-again` only on their yes, after saying" in part("arrange-shared.md"))
    case("photos-in.md: the drop box is called clear only when the command says so", "Say \"clear\" only when the command's own last line does" in part("photos-in.md"))
    after = part("after-the-report.md")
    case("after-the-report.md: a refused folder rename is run again, not --finish", "(not `--finish`)" in after and "(or `--finish`)" not in after)
    small = part("where-things-live.md")
    case("where-things-live.md names the new small files, to be left alone", all(x in small for x in (".prev.json", ".damaged-", "set-aside/", "partly-read.json", "card-key.json", "Leave them all.")))
    # N50
    case("N50: the core says their own words go by a file, else in single quotes, never double",
         "by `--text-file` or `--file` where it has one, else in single quotes, never double" in core and "`--name='-Kim'`" in core)
    left = [p.name for p in [SM / "SKILL.md", *sorted((SM / "parts").rglob("*.md"))] if re.search(r"client_note\.py told[^`\n]*--text \"|kit\.py told[^`\n]*--text \"", read(p))]
    case("... and no part passes what they said inside double quotes", not left, left)
    for g in ("SETUP-GUIDE.md", "SETUP-GUIDE-PC.md"):
        case(f"docs/{g} says the one question a first backup may ask about an Untitled drive, and that protected photos are backed up like any other",
             "Should your photos go on Untitled?" in read(ROOT / "docs" / g) and "marked Protect in the camera" in read(ROOT / "docs" / g))


def check_drive_safety_review():
    """The whole-build review of the drive safety build: O2 (the card question answered from a report), O3 (a way on that was
    refused), and what the Assistant does at each stop the review's fixes brought."""
    print("\nDrive safety, the review: one answer to the card question, ways on that work, and the newest stops")
    flat = lambda p: re.sub(r"\s+", " ", read(p))  # noqa: E731
    part = lambda n: flat(SM / "parts" / n)  # noqa: E731
    stops, hello, backup = part("stops.md"), part("hello.md"), part("backup.md")
    rows = [ln for ln in read(SM / "parts" / "stops.md").splitlines() if ln.startswith("|")]
    row = lambda words: next((ln for ln in rows if words in ln.split("|")[1]), "")  # noqa: E731
    # O2
    everywhere = sorted((ROOT / "plugins").rglob("*.md")) + sorted((ROOT / "docs").glob("SETUP-GUIDE*.md"))
    bad = [rel(p) for p in everywhere if re.search(r"go by the report|safe to format[^.]{0,60}(ask|see|read|check) the report|after the report says it is safe", flat(p))]
    case("O2: nothing tells the Assistant to answer the card question from a report", not bad, bad)
    asks = [p for p in sorted(SM.rglob("*.md")) if p.name != "stops.md" and re.search(r"is my card safe to format", flat(p))]
    bad = [rel(p) for p in asks if any("parts/stops.md" not in flat(p)[m.end():m.end() + 160] for m in re.finditer(r"is my card safe to format", flat(p)))]
    case("O2: every place that takes the question sends it to parts/stops.md (hello.md, backup.md and the core among them)",
         not bad and {"hello.md", "backup.md", "SKILL.md"} <= {p.name for p in asks}, (bad, [p.name for p in asks]))
    case("O2: ... a yes never stands beside a Keep the card line", 'with no "Keep the card" line after it: yes' in stops)
    # O3
    ask, camera = row('"Should your photos go on ...?"'), row("camera folder (DCIM) at its top")
    case("O3: 'Should your photos go on ...?' is answered with the command its Yes: line prints, defaults --drive for a drive called Untitled",
         "`Yes:` line prints" in ask and 'studio_file.py defaults --drive "<drive>"' in ask and "On their yes" in ask and "--mine" not in ask, ask)
    case("O3: a camera folder at a drive's top has a row of its own: set --mine, only when they say it is their own drive",
         ask != camera and 'studio_file.py set --mine "<drive>"' in camera and "Only when they say it is their own drive, never a card" in camera, camera)
    _untitled_drive(ask)
    # the newest stops: (what the row is found by, the yes or the care it needs, the command)
    for words, care, command in (("no longer on your drive", "If they took them out themselves, nothing is wrong", "keep the card"),
                                 ("no longer match what came off the card", "on their yes", "--again"),
                                 ("Your Assistant folder isn't there right now", "on their yes", "posts.py setup --home"),
                                 ('"The record of ... is damaged"', "only on a yes", 'kit.py mend "<kit>"'),
                                 ("the posting queue", "only on a yes", "posting_queue.py set-aside"),
                                 ("LOST TRACK", "On their yes", 'vault.py add "<the folder it names>"')):
        ln = row(words)
        case(f"stops.md: {words}: {command}, and the yes or the care it needs", care in ln and command in ln, ln)
    case("... a fresh post kit record and a new posting queue are said to lose what they lose, before the yes",
         "Say what a fresh one won't know" in row('"The record of ... is damaged"') and "the line-up and its dates go, the post kits stay" in row("the posting queue"))
    case("hello.md: a posting queue that can't be read is one line after the hello, and never in place of it",
         '"posting_queue" line beside any stage' in hello and "The hello still comes." in hello)
    case("backup.md: a second copy still owed is made by the same command, with nothing copied from the card again",
         "A NOTE that the second copy isn't made or finished: the same command without `--check` makes it; the card is not copied again." in backup
         and "finishes one that was cut off" in part("second-copy.md"))
    case("backup.md: Eject my card is never worked around", "never eject around a refusal" in backup and "no longer where the backup put them" in backup)
    case("library.md sends LOST TRACK to parts/stops.md", '"LOST TRACK" from `vault.py show` or `relist`: `parts/stops.md`' in part("library.md"))
    case("where-things-live.md names damage-found.json and the note of the Assistant folder's drive, and calls no record the word on a card",
         "`damage-found.json`" in part("where-things-live.md") and "`posts.drive`" in part("where-things-live.md") and "says whether the card is safe to format" not in part("where-things-live.md"))
    # and each of them is really in the scripts. (Each script is asked only once it holds that part of the review's fixes.)
    for script, sign, needs in (("settle.py", "def keep_card", ("no longer on your drive", "no longer where the backup put")),
                                ("kit.py", "class RecordUnread", ('"mend"', 'The record of \\"{kit}\\" is damaged')),
                                ("posting_queue.py", "def queue_trouble", ('"set-aside"', "can't be read right now", "could not be read", "there is no earlier save")),
                                ("home.py", "queue_trouble", ('out["posting_queue"]',)),
                                ("vault.py", "def _say_lost", ("LOST TRACK",)), ("vault_points.py", "def lost_ids", ("lost track of where this one is",)),
                                ("night.py", "def second_owed", ("the second copy of this backup is not made",)),
                                ("studio_file.py", "def keep_home_facts", ("home_lost", 'p["drive"]'))):
        src = read(SCRIPTS / script)
        if sign not in src:
            print(f"  (skipped: {script} does not hold this part of the review's fixes yet: {sign})")
            continue
        joined = re.sub(r'"[ \t]*\n\s*f?"', "", src)
        missing = [x for x in needs if x not in joined]
        case(f"... and {script} really says or takes it", not missing, missing)


def _untitled_drive(ask):
    """O3, run: a pretend card and one pretend drive called Untitled. The question comes, the row's own command answers it, and
    the same check then passes. Everything in a scratch folder."""
    import json
    import subprocess
    import tempfile
    found = re.search(r"`studio_file\.py ([^`]*)`", ask)
    with tempfile.TemporaryDirectory(prefix="hf-words-") as tmp:
        base = Path(tmp).resolve()
        card, drive, mac = base / "vol" / "EOS_DIGITAL", base / "vol" / "Untitled", base / "mac"
        for d in (card / "DCIM" / "100CANON", drive, mac / "Pictures", base / "home"):
            d.mkdir(parents=True)
        (card / "DCIM" / "100CANON" / "IMG_0001.CR2").write_bytes(b"II*\0" + b"a pretend photo" * 200)
        gb = 1024 ** 3
        rows = [{"path": str(p), "name": n, "total": t * gb, "free": t * gb // 2, "system": s, "removable": r, "id": i}
                for p, n, t, s, r, i in ((mac, "Macintosh HD", 500, True, False, None), (card, "EOS_DIGITAL", 64, False, True, "C1"),
                                         (drive, "Untitled", 4000, False, False, "U1"))]
        (base / "drives.json").write_text(json.dumps(rows), encoding="utf-8")
        env = dict(os.environ, STUDIO_HOME=str(base / "home"), STUDIO_DRIVES_FOR_TESTS=str(base / "drives.json"), STUDIO_FOLDERS_FOR_TESTS=str(mac),
                   STUDIO_NO_WINDOWS_FOR_TESTS="1", PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1")

        def run(*a):
            r = subprocess.run([sys.executable, str(SCRIPTS / a[0]), *map(str, a[1:])], capture_output=True, text=True, encoding="utf-8", errors="replace",
                               env=env, timeout=120)
            return r.returncode, r.stdout + r.stderr

        code, out = run("night.py", "--check", "--source", card)
        case("O3, run: a lone drive called Untitled gets the one question", code == 5 and "Should your photos go on Untitled" in out, out[-600:])
        code, out = run("studio_file.py", *[str(drive) if w == '"<drive>"' else w for w in (found.group(1).split() if found else [])])
        case("O3, run: the row's own command takes their yes", bool(found) and code == 0 and "STOP" not in out, out[-400:])
        code, out = run("night.py", "--check", "--source", card)
        case("O3, run: ... and the question does not come back", "Should your photos go on" not in out and (code == 0 or "Pillow" in out), out[-600:])


def main():
    for fn in (check_drive_safety, check_drive_safety_review, check_v12_review_fixes, check_v34_review_fixes, check_home_v34, check_words_v36, check_search, check_table, check_descriptions, check_curating, check_reel_skill, check_doors, check_posting, check_whole_build, check_talking,
               check_stories_v26, check_carousel_v27, check_several_reels, check_photographer_picks, check_trim_and_select, check_songs_v25, check_queue_v25, check_trash_helper,
               check_watch_direct_broll, check_instructions_v27_lane_a, check_posted_and_path_v27, check_backup_zero, check_second_copy, check_backup_options, check_vault_core, check_vault_page, check_vault_points, check_vault_search, check_vault_reel_clips, check_vault_reel_photos, check_vault_everything, check_create_tiles, check_v30_finish, check_chat_no_reminders, check_nov23_engine, check_backup_box_nov23, check_nov23_whole, check_v35_post_kits_page):
        try:
            fn()
        except Exception as e:  # noqa: BLE001
            case(f"{fn.__name__} ran to its end", False, f"{type(e).__name__}: {e}")
    failed = _results.count(False)
    print(f"\n{len(_results) - failed} of {len(_results)} passed." + (f" {failed} FAILED." if failed else ""))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
