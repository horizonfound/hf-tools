#!/usr/bin/env python3
"""The editing queue as a to-do list led by due dates (Nicole's v35, section 8; her screenshot 10 and
mock-ups/editing-queue.html).

Since her v36 (Dec 1, section 15) the page a photographer opens is Dustin's version 10 look again
(tests/edit_queue_v26_check.py, v28 and v36). Her v35 page is kept whole as page_html_v35, at /queue-v35.html
(nothing links to it), and this test drives it there; the back end (Remove the due date, Make posts from this
shoot, every route) is the one both pages share.

    python3 tests/guard.py 3000 python3 tests/edit_queue_v35_check.py [--port 9560] [--work <a folder to keep the run in>] [--no-chrome]

What it does, on a pretend Assistant in a throwaway folder (a scratch STUDIO_HOME; a pretend drive with a pretend
backup whose "photos" are a few bytes each; Pictures, Desktop and Downloads are folders of the test's own
(STUDIO_FOLDERS_FOR_TESTS); nothing of the real ~/.studio, no drive, no real photo, no window):
  * the look: the page's ONE block of colours and its font are the home page's, value for value; nothing red;
  * the words: her v35 lines are the page's, whole, and (when her pack is on this computer) each is in her
    mock-up and every sentence her mock-up shows is on our page; "the Assistant", never "Claude"; no path;
  * Remove the due date (new): one action, the date before kept in the record; twice changes nothing; only a
    shoot in the queue; the chat's `undue`;
  * Make posts from this shoot: no edited photos (nothing made, not even an Assistant folder); too few that match;
    only TIFFs; found (the post kit is made from the export folder, which is left exactly as it was: same files,
    same bytes); pressed again (the kit handed back byte for byte); a post kit of that name made some other way
    (never re-pointed); a plain folder of that name (left alone); a shoot added by name; a backup that is gone; an
    unplugged drive; never a path in what is said; the page's route (only a delivered shoot, the post kit's own
    page as the address, one look at a time, a look that takes too long);
  * the page in a HIDDEN Chrome (when there is one): the top; each row (the date block, "No date" dashed, her due
    words with nothing red, the fanned photos or one); Open this folder with its result in the row; Set a due
    date / Change due date opening a date and Save right in the row; the menu; Remove the due date; the
    drag-past-a-date rule as it reads in the new rows; Not in your queue and its "See all"; + Add a shoot (pick,
    search, by name); the check circle, the green row, Make posts from this shoot (opens the post kit; or says
    why not, with Choose the photos myself, which goes to the post kits page with the + New post kit box open); a phone.

The page server and the hidden Chrome are this test's own and are stopped at the end. Every line says PASS, FAIL
or SKIP; exit 1 only when something FAILED. Python 3.9, standard library only, a Mac or a PC.
"""
import argparse
import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPTS = ROOT / "plugins" / "the-engine" / "skills" / "studio-manager" / "scripts"
sys.path.insert(0, str(HERE))
import chrome_drive  # noqa: E402
from chrome_drive import case, group  # noqa: E402
import edit_queue_v26_check as base  # noqa: E402  (its pretend Assistant, page server and helpers)

WINDOWS = os.name == "nt"
TODAY = "2026-11-30"
INK, ACCENT, CREAM = "rgb(17, 17, 17)", "rgb(217, 96, 58)", "rgb(237, 234, 228)"
SHOOT = "Zoë Garcia"                    # the backed-up shoot with edited photos to find (an accent, a space)
SHOOT_FOLDER = "Zoë Garcia_06-24-26"
# the smallest picture a browser will draw (1 x 1, grey)
JPEG = base64.b64decode(
    "/9j/4AAQSkZJRgABAQEASABIAAD/2wBDAAMCAgICAgMCAgIDAwMDBAYEBAQEBAgGBgUGCQgKCgkICQkKDA8MCgsOCwkJDRENDg8QEBEQCgwSExIQEw8QEBD/"
    "yQALCAABAAEBAREA/8wABgAQEAX/2gAIAQEAAD8A0s8g/9k=")

# (ours, as her mock-up writes it). Ours has {name} where her script has ${...}.
HERS_V35 = [
    ("My editing <em>queue</em>", "<h1>My editing <em>queue</em></h1>"),
    ("+ Add a shoot", '<button class="new" type="button" id="addBtn">+ Add a shoot</button>'),
    ("Soonest due date on top. Drag a shoot to move it. Check it off when the gallery is delivered.",) * 2,
    ("{n} {shoots} to edit · Next up: ", "to edit · Next up: <b>"),
    ("All caught up.", "'All caught up.'"),
    ("Drag to move", 'title="Drag to move"'),
    ("No date", "<span>No date</span>"),
    ("No due date", ">No due date</span>"),
    ("Was due {day}", "Was due ${fmt(x.due)}"),
    ("Due today", ">Due today</span>"),
    ("Due {day} · in {k} {days}", "Due ${day} · in ${k} ${k === 1 ? 'day' : 'days'}"),
    ("Shot {day}", "<small>Shot ${fmt(x.shot"),
    ("Open this folder", '>Open this folder</button>'),
    ("Set a due date", "'Change due date' : 'Set a due date'"),
    ("Change due date", "'Change due date' : 'Set a due date'"),
    ("Save", 'data-a="save">Save</button>'),
    ("Cancel", 'data-a="cancel">Cancel</button>'),
    ("More", 'aria-label="More"'),
    ("Take out of my queue", 'data-a="out">Take out of my queue</button>'),
    ("Remove the due date", 'data-a="nodate">Remove the due date</button>'),
    ("Delivered", 'title="Delivered"'),
    ("Mark {name} delivered", 'aria-label="Mark ${esc(x.name)} delivered"'),
    ("✓ {name} is delivered.", "<b>✓ ${esc(x.name)} is delivered.</b> Nice work."),
    ("Nice work.", "</b> Nice work.</span>"),
    ("Make posts from this shoot", 'data-b="posts">Make posts from this shoot</button>'),
    ("Later", 'data-b="later">Later</button>'),
    ("Nothing to edit right now. Enjoy it.", '<p class="empty">Nothing to edit right now. Enjoy it.</p>'),
    ("Not in your queue", "<h2>Not in your queue <small"),
    ("Shoots you've backed up that aren't client galleries to edit, or not yet.",) * 2,
    ("+ Add to my queue", 'data-m="add">+ Add to my queue</button>'),
    ("Archived", "<summary>Archived (0)</summary>"),
    ("Delivered {day}", "'Delivered ' + fmt(x.on)"),
    ("Nothing archived.", ">Nothing archived.</p>"),
    ("Add a shoot to <em>your queue</em>", "<h2>Add a shoot to <em>your queue</em></h2>"),
    ("Pick a shoot you've backed up. You can set its due date next.",) * 2,
    ("Every shoot you've backed up is already in your queue.", "Every shoot you\\'ve backed up is already in your queue."),
    ("Close", 'aria-label="Close"'),
    ("Due {day}", "say(`Due ${fmt(v, {weekday: 'long', month: 'long', day: 'numeric'})}`)"),
    ("{name} is out of your queue. It's under Not in your queue.", "say(`${x.name} is out of your queue. It's under Not in your queue.`)"),
    ("{name} is in your queue. Set a due date when you know it.", "say(`${x.name} is in your queue. Set a due date when you know it.`)"),
    ("That one has a due date, so it stays in date order. Remove its date to move it freely.",) * 2,
]
# what her mock-up shows that is hers alone: it is a mock-up, and says so
HERS_NOT_OURS = ["Mock-up · nothing saves"]


def her_mockup():
    f = base.her_file()                 # .../reference-private/nicole-handoff-v26-*/.../edit_queue.py, when it is here
    roots = [ROOT / "reference-private"] + ([f.parents[4]] if f else [])
    try:
        out = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--git-common-dir"], capture_output=True, text=True, timeout=20).stdout.strip()
        if out:
            roots.append((ROOT / out).resolve().parent / "reference-private")
    except (OSError, subprocess.SubprocessError):
        pass
    for r in roots:
        for g in sorted(r.glob("nicole-handoff-v35-*/*/mock-ups/editing-queue.html")):
            return g
    return None


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def tree(folder):
    """Every file under a folder with its hash: what "left exactly as it was" is held to."""
    folder = Path(folder)
    return {p.relative_to(folder).as_posix(): sha(p) for p in sorted(folder.rglob("*")) if p.is_file()}


def pretend_backup(drive):
    """A pretend backup on a pretend drive: three shoots of five "photos" each (a few bytes), with the records the
    queue and the look for exports read. Nothing here is a real photo."""
    night = drive / "2026-06-24 card"
    studio = night / "_studio"
    studio.mkdir(parents=True)
    index, groups, shoots = [], [], []
    for n, (name, folder) in enumerate(((SHOOT, SHOOT_FOLDER), ("Lee family", "Lee family_06-24-26"), ("Tiff people", "Tiff people_06-24-26"),
                                        ("Few match", "Few match_06-24-26"), ("Taken name", "Taken name_06-24-26"), ("Other kit", "Other kit_06-24-26")), 1):
        (night / folder).mkdir()
        files = []
        for i in range(5):
            rel = "%s/IMG_%d%03d.CR3" % (folder, n, i)
            (night / rel).write_bytes(b"raw %d %d" % (n, i))
            files.append(rel)
            index.append({"file": rel, "original": rel, "taken": "2026-06-24T1%d:00:0%d" % (n, i), "serial": "123"})
        groups.append({"id": "g%02d" % n, "start": "2026-06-24T1%d:00:00" % n, "end": "2026-06-24T1%d:00:04" % n, "files": files, "previews": []})
        shoots.append({"id": "s%d" % n, "name": name, "folder": folder, "groups": ["g%02d" % n]})
    (studio / "manifest.json").write_text(json.dumps({"session": night.name, "files": {}, "problems": []}), encoding="utf-8")
    (studio / "index.json").write_text(json.dumps({"photos": index}), encoding="utf-8")
    (studio / "groups.json").write_text(json.dumps({"groups": groups}), encoding="utf-8")
    (studio / "shoots.json").write_text(json.dumps({"shoots": shoots}), encoding="utf-8")
    return night


def exports(folder, n, count=5, ext=".jpg"):
    """Edited copies of shoot n's photos, named as Lightroom leaves them."""
    # Each carries the moment its photo was taken, as a real export does: since version 12 a file name alone no
    # longer proves a folder is this shoot's edits (every card starts at IMG_0001; tests/v12_fixes_check.py).
    import pc_smoke
    from datetime import datetime
    folder.mkdir(parents=True, exist_ok=True)
    for i in range(count):
        when = datetime(2026, 6, 24, 10 + n, 0, i)
        body = pc_smoke.jpeg_bytes(16, 16, lambda bx, by: (40 + n, 90 + i, 120), pc_smoke.exif_blob(when)) if ext == ".jpg" else b""
        (folder / ("IMG_%d%03d%s" % (n, i, ext))).write_bytes(body + b"edited %d %d" % (n, i))
    return folder


class World:
    def __init__(self, work, port):
        self.work = work
        self.s = base.Setup(work, port)
        self.folders = work / "folders"                      # Pictures, Desktop, Downloads of the test's own
        for n in ("Pictures", "Desktop", "Downloads"):
            (self.folders / n).mkdir(parents=True)
        self.s.env.update(STUDIO_TODAY=TODAY, STUDIO_FOLDERS_FOR_TESTS=str(self.folders))
        os.environ.update(STUDIO_HOME=str(self.s.home), STUDIO_TODAY=TODAY, STUDIO_FOLDERS_FOR_TESTS=str(self.folders),
                          STUDIO_NO_WINDOWS_FOR_TESTS="1", STUDIO_POSTING_PORT=str(port + 10), REMINDERS_BACKEND="none")
        self.drive = work / "drive"
        self.drive.mkdir()
        self.night = pretend_backup(self.drive)
        self.pictures = self.folders / "Pictures"
        self.assistant = self.pictures / "The Assistant"     # where an Assistant folder is made unasked (new_shoot)

    def posts(self, which):
        """edit_queue.py posts "<shoot>" --json: (exit code, the answer)."""
        r = subprocess.run([sys.executable, str(SCRIPTS / "edit_queue.py"), "posts", which, "--json"], env=self.s.env, capture_output=True,
                           text=True, encoding="utf-8", timeout=120)
        try:
            return r.returncode, json.loads(r.stdout.strip().splitlines()[-1])
        except (ValueError, IndexError):
            return r.returncode, {"state": "?", "words": r.stdout + r.stderr}

    def content(self):
        return self.assistant / "Your Content"


def check_look(w):
    sys.path.insert(0, str(SCRIPTS))
    import edit_queue as eq
    import home
    case("the test's own Assistant, not the real one", Path(eq.HOME) == w.s.home)
    tok = lambda css: dict(re.findall(r"--([a-z0-9-]+):([^;}]+)", css))  # noqa: E731
    ours, theirs = tok(eq.LOOK), tok(home.HOME_LOOK)
    shared = [k for k in theirs if k != "name-on-photo"]
    case("the page's look is the home page's, value for value (%d names)" % len(shared), shared and all(ours.get(k) == theirs[k] for k in shared),
         {k: (ours.get(k), theirs[k]) for k in shared if ours.get(k) != theirs[k]})
    for name, val in (("cream", "#EDEAE4"), ("paper", "#F5F3EF"), ("ink", "#111"), ("ink-2", "#6E6A64"), ("accent", "#D9603A")):
        case("her colour --%s is %s" % (name, val), ours.get(name) == val, ours.get(name))
    case("Helvetica (Dustin, Dec 1), in the one block", ours.get("sans", "").startswith('"Helvetica Neue",Helvetica,Arial'))
    case("the look is ONE block: no colour name is set anywhere else in the page's styles", ":root" not in eq.CSS and eq.LOOK.count(":root{") == 1)
    page = eq.page_html_v35(eq.load())
    case("the page's styles: the shared head, then the one block, then the page's own", "<style>" + eq.look.head_css() + eq.LOOK + eq.CSS + "</style>" in page)
    case("nothing red: the late colour is carried and never used; no other red is written", "var(--late)" not in eq.CSS and not re.search(r"#C8442A|#B3402A|\bred\b", eq.CSS, re.I))
    case("no rounded pills left from the old look (square corners, as hers), but for the check circle and the confetti",
         set(re.findall(r"border-radius:([^;}]+)", eq.CSS)) <= {"0", "50%", "2px"}, set(re.findall(r"border-radius:([^;}]+)", eq.CSS)))
    return eq


def check_words(eq, w):
    said = eq.WORDS
    vals = list(said.values())
    missing = [o for o, _ in HERS_V35 if o not in vals]
    case("her v35 lines are the page's words, whole (%d)" % len(HERS_V35), not missing, missing)
    both = sorted(set(eq.WORDS) & set(eq.OUR_WORDS))
    case("hers and ours are two tables with no line in both", not both, both)
    everything = vals + list(eq.OUR_WORDS.values())
    case("\"the Assistant\", never \"your assistant\" or \"Claude\", in any line", not [t for t in everything if re.search(r"your assistant|claude", t, re.I)])
    case("no long dash in any line", not [t for t in everything if "—" in t])
    case("no line carries a path or a folder's address", not [t for t in everything if re.search(r"/Volumes|/Users|[A-Za-z]:\\\\|~/", t)])
    page = eq.page_html_v35(eq.load())
    case("her heading and her one line are written into the page", "<h1>My editing <em>queue</em></h1>" in page
         and "<p class='how'>Soonest due date on top. Drag a shoot to move it. Check it off when the gallery is delivered.</p>" in page)
    case("the page never says \"One moment\" (the words of the page a server shows while it starts over: tests/pc_servers.py tells the two apart by them)", "One moment" not in page)
    case("the long v26 paragraph is gone (one line instead)", "This is your editing queue" not in page and "class='talk'" not in page)
    src = (SCRIPTS / "edit_queue.py").read_text(encoding="utf-8")
    script = eq.SCRIPT
    loose = [t for t in re.findall(r"toast\((['\"`])(.+?)\1\)", script)]
    case("the page's script says nothing of its own: every toast is a line from the two tables", not loose, loose)
    used = lambda k: ("W." + k) in script or ("W." + k) in eq.V10_SCRIPT or ("WORDS['%s']" % k) in src or ('WORDS["%s"]' % k) in src or k.startswith("posts_")  # noqa: E731
    case("no line in the two tables is left over: each is said by the page, its script or Make posts", all(used(k) for k in eq.page_words()), [k for k in eq.page_words() if not used(k)])
    case("the chat's Take out line names the page's section (Uploaded shoots, since v36)", "is out of your queue. It's back in Uploaded shoots." in src.split("# ---------- commands ----------")[1])
    parts = SCRIPTS.parent / "parts"
    part = (parts / "editing-queue.md").read_text(encoding="utf-8")
    # (the page is Dustin's version 10 look again since v36; the lines of her v35 page that live on are the back end's)
    need = ("+ Add a shoot", "**Take out of my queue**", "**Remove the due date**", "Moved up. New due date?",
            "**Make posts from this shoot**", "**Choose the photos myself**", "**Uploaded shoots**",
            "`edit_queue.py undue \"beach\"`", "`edit_queue.py posts \"garcia\"`")
    case("the Assistant's instructions describe the page as it is and know the two new commands", all(x in part for x in need), [x for x in need if x not in part])
    case("each line Make posts from this shoot can say is in the instructions as the page says it",
         all(eq.OUR_WORDS[k].replace("{name}", "<shoot>").replace("{drive}", "<drive>") in part for k in ("posts_none", "posts_unplugged", "posts_there"))
         and eq.OUR_WORDS["posts_nobackup"].replace("{name}", "<shoot>").split(" Choose")[0] in part)
    case("the table in SKILL.md sends the new asks to the queue's part",
         "\"take the due date off\"" in (SCRIPTS.parent / "SKILL.md").read_text(encoding="utf-8").split("`parts/editing-queue.md` |")[0].splitlines()[-1])
    case("where things live names the kept date", "`due_before`" in (parts / "where-things-live.md").read_text(encoding="utf-8"))
    mock = her_mockup()
    if not mock:
        base.skip("her words against her own mock-up: her v35 pack (reference-private) isn't on this computer")
        return
    theirs = mock.read_text(encoding="utf-8")
    absent = [h for _, h in HERS_V35 if h not in theirs]
    case("each of those lines is in her mock-up, letter for letter", not absent, absent)
    body = theirs[theirs.index("<body>"):theirs.index("<script>")]
    shown = set(re.sub(r"\s*\(\d+\)$", "", t.strip()) for t in re.findall(r">([^<>]{12,})<", body) if t.strip())   # "Archived (0)": the count is the page's
    ours_text = (re.sub(r"<[^>]+>", "", page.split("<script")[0]) + " ".join(everything)).lower()
    lost = sorted(t for t in shown if t.lower() not in ours_text and t not in HERS_NOT_OURS)
    case("every sentence her mock-up's page shows is on ours (%d)" % len(shown), shown and not lost, lost)
    toasts = set(m.group(2) for m in re.finditer(r"say\((['`])(.+?)\1\)", theirs))
    # what her mock-up says INSTEAD of doing a thing ("Opens the ... folder on G PAPA"): ours does the thing
    stand_ins = [t for t in toasts if t.startswith(("Opens the", "Makes a post kit", "Goes back"))]
    kept = [re.sub(r"\$\{x\.name\}", "{name}", re.sub(r"\$\{fmt\(v[^}]*\}\)\}", "{day}", t)) for t in toasts if t not in stand_ins]
    lost = [t for t in kept if t not in vals]
    case("every toast of her mock-up is one of ours (%d), but for the %d that stand in for a real press" % (len(kept), len(stand_ins)), len(kept) >= 4 and not lost and stand_ins, (lost, stand_ins))


def check_undue(eq, w):
    s = w.s
    for n, due in (("Fashion BTS", "2026-11-28"), ("Fashion shoot", "2026-12-05"), ("At home with the little ones", None), ("Patio", None), ("Katie", None)):
        code, out = s.run("add-manual", "--name", n, "--shot", "2026-11-21", *(["--due", due] if due else []))
        if code:
            case("add-manual " + n, False, out)
    s.run("done", "katie")
    code, out = s.run("undue", "fashion shoot")
    rec = s.shoot("Fashion shoot")
    case("undue: the date is off, the shoot is still in the queue, and the date it had is kept in the record",
         code == 0 and out == "Fashion shoot: no due date now (it was Sat Dec 5)." and rec["status"] == "waiting" and rec["due"] is None
         and rec.get("due_before") == "2026-12-05" and rec.get("due_removed_at"), (out, rec))
    before = (s.home / "queue.json").read_bytes()
    code, out = s.run("undue", "fashion shoot")
    case("undue again: said so, nothing changed (the kept date is not written over with nothing)", code == 0 and out == "Fashion shoot has no due date." and (s.home / "queue.json").read_bytes() == before, out)
    code, out = s.run("undue", "katie")
    case("undue on a delivered shoot: stops and says where it is", code != 0 and "Katie is in Delivered" in out and "only a shoot in the queue has one" in out and (s.home / "queue.json").read_bytes() == before, out)
    code, out = s.run("due", "fashion shoot", "2026-12-05")
    rec = s.shoot("Fashion shoot")
    case("a new date afterwards: set, and the note of the date before is still there", code == 0 and rec["due"] == "2026-12-05" and rec.get("due_before") == "2026-12-05", rec)
    import edit_queue
    q = edit_queue.load()
    order = [x["name"] for x in edit_queue.waiting(q)]
    case("the order: dated shoots soonest first, then the undated ones as they were put in", order == ["Fashion BTS", "Fashion shoot", "At home with the little ones", "Patio"], order)


def check_posts(eq, w):
    """Make posts from this shoot, by its command (what the page's press runs)."""
    s = w.s
    for sid in ("s1", "s2", "s3", "s4", "s5", "s6"):
        code, out = s.run("add", "--night", str(w.night), "--shoot", sid, "--due", "2026-12-10")
        if code:
            case("add " + sid, False, out)
    work = str(w.work)
    card_before = tree(w.night)

    def clean(ans):
        return work not in json.dumps(ans, ensure_ascii=False) and "/_studio" not in ans.get("words", "") and "\\" not in ans.get("words", "")

    # nothing exported yet
    code, ans = w.posts(SHOOT)
    case("no edited photos anywhere: said plainly, with the way forward (exit 7)",
         code == 7 and ans["state"] == "none" and ans["choose"] is True and ans["kit"] is None
         and ans["words"] == "I couldn't find edited photos from %s yet. Export them the way you always do, then press Make posts from this shoot again. Or choose the photos yourself." % SHOOT, (code, ans))
    sf = json.loads((s.home / "studio.json").read_text(encoding="utf-8")) if (s.home / "studio.json").exists() else {}
    case("and nothing was made: no Assistant folder, nothing in the Studio File about one", not w.assistant.exists() and "posts" not in sf, sf)
    # too few that match (2 of 5): a folder is never taken unasked on that
    exports(w.pictures / "Exports" / "few", 4, count=2)
    code, ans = w.posts("Few match")
    case("two edited photos that match (of five): not enough to take a folder unasked (POSTS_MIN_MATCH = 3)", code == 7 and ans["state"] == "none" and not w.assistant.exists() and eq.POSTS_MIN_MATCH == 3, (code, ans))
    # only TIFFs: found by name, and nothing a post kit takes
    exports(w.pictures / "Exports" / "tiffs", 3, ext=".tif")
    code, ans = w.posts("Tiff people")
    case("only TIFFs exported: nothing a post kit takes, so none, and nothing made", code == 7 and ans["state"] == "none" and not w.assistant.exists(), (code, ans))
    # found
    out_folder = exports(w.pictures / "Exports" / "Garcia edits", 1)
    (out_folder / "notes.txt").write_text("theirs", encoding="utf-8")
    exp_before = tree(w.pictures / "Exports")
    code, ans = w.posts(SHOOT)
    kit = w.content() / SHOOT_FOLDER
    rec = json.loads((kit / ".kit" / "kit.json").read_text(encoding="utf-8")) if (kit / ".kit" / "kit.json").is_file() else {}
    case("edited photos found: the post kit is made, named as the shoot's folder (exit 0)",
         code == 0 and ans["state"] == "made" and ans["kit"] == SHOOT_FOLDER and ans["choose"] is False
         and ans["words"] == "Found 5 edited photos from %s. Opening its post kit…" % SHOOT, (code, ans))
    case("its record names the backup and the shoot, and points at the export folder (the photos are left where they are)",
         rec.get("shoot_id") == "s1" and rec.get("night") and Path(rec.get("photos_dir", "")) == out_folder and sorted(rec.get("photos", [])) == ["IMG_1%03d.jpg" % i for i in range(5)], rec)
    case("nothing was copied into the kit: only its own hidden record", sorted(p.name for p in kit.iterdir()) == [".kit"], sorted(p.name for p in kit.iterdir()))
    case("the export folder is exactly as it was: the same files, the same bytes", tree(w.pictures / "Exports") == exp_before)
    case("the backup's own folder is exactly as it was", tree(w.night) == card_before)
    case("what was said carries no path", clean(ans), ans)
    # again: the kit as it is
    rec_bytes = (kit / ".kit" / "kit.json").read_bytes()
    code, ans = w.posts(SHOOT)
    case("pressed again: it already has a post kit, handed back byte for byte (nothing made twice)",
         code == 0 and ans["state"] == "there" and ans["kit"] == SHOOT_FOLDER and ans["words"] == "%s already has a post kit. Opening it…" % SHOOT
         and (kit / ".kit" / "kit.json").read_bytes() == rec_bytes and sorted(p.name for p in w.content().iterdir() if not p.name.startswith(".")) == [SHOOT_FOLDER], (code, ans))
    # its post kit under another folder name (the shoot was renamed since, say): found by what its record says
    moved = w.content() / "Garcia, renamed"
    kit.rename(moved)
    code, ans = w.posts(SHOOT)
    case("its post kit under another name is still its post kit (found by its record): opened, no second one made",
         code == 0 and ans["state"] == "there" and ans["kit"] == "Garcia, renamed" and not kit.exists() and (moved / ".kit" / "kit.json").read_bytes() == rec_bytes, (code, ans))
    moved.rename(kit)
    # a post kit of that name made some other way: never re-pointed at another folder
    other = w.content() / "Other kit_06-24-26"
    (other / ".kit").mkdir(parents=True)
    (other / "Photos").mkdir()
    (other / "Photos" / "theirs.jpg").write_bytes(b"x")
    (other / ".kit" / "kit.json").write_text(json.dumps({"name": "Other kit", "source": "picked", "folder": other.name}), encoding="utf-8")
    exports(w.pictures / "Exports" / "other", 6)
    obefore = tree(other)
    code, ans = w.posts("Other kit")
    case("a post kit of that name made some other way is opened as it is, never pointed at another folder",
         code == 0 and ans["state"] == "there" and ans["kit"] == other.name and tree(other) == obefore, (code, ans))
    # a plain folder of that name: left alone
    plain = w.content() / "Taken name_06-24-26"
    plain.mkdir()
    (plain / "mine.txt").write_text("theirs", encoding="utf-8")
    exports(w.pictures / "Exports" / "taken", 5)
    code, ans = w.posts("Taken name")
    case("a folder of that name that is not a post kit: left alone, and said so",
         code == 2 and ans["state"] == "taken" and ans["choose"] is True and sorted(p.name for p in plain.iterdir()) == ["mine.txt"]
         and "“Taken name_06-24-26”" in ans["words"] and "isn't a post kit" in ans["words"] and clean(ans), (code, ans))
    # a shoot added by name
    code, ans = w.posts("Patio")
    case("a shoot added by name: no backed-up photos to match", code == 2 and ans["state"] == "nobackup" and ans["choose"] is True
         and ans["words"] == "Patio was added by name, so there are no backed-up photos to match its edits to. Choose its finished photos yourself.", (code, ans))
    # the backup gone, and a drive unplugged (read from the record only)
    import edit_queue
    gone = edit_queue.make_posts({"name": "Old one", "studio": str(w.work / "no-such-drive" / ".studio" / "x"), "shoot": "s1"})
    case("a backup that can't be found: said so, and nothing made", gone["state"] == "gone" and gone["choose"] and "I can't find the backup Old one came from" in gone["words"] and clean(gone), gone)
    if WINDOWS:
        base.skip("an unplugged drive by its name: a Mac's /Volumes")
    else:
        un = edit_queue.make_posts({"name": "Old one", "studio": "/Volumes/No Such Drive 4471/.studio/2026-01-01 card", "shoot": "s1"})
        case("an unplugged drive: her plug-it-in line, with the drive's name and no path",
             un["state"] == "unplugged" and un["words"] == "This one's on No Such Drive 4471. Plug it in to make its posts." and not un["choose"], un)
    case("every state the page then offers Choose the photos myself for", set(edit_queue.CHOOSE_AFTER) == {"none", "nobackup", "gone", "taken", "slow", "problem"})
    # one look at a time, and a look that takes too long (the page's own way in)
    edit_queue._POSTS_LOCK.acquire()
    try:
        busy = edit_queue.posts_for_page(s.shoot(SHOOT)["id"])
    finally:
        edit_queue._POSTS_LOCK.release()
    case("a second look while one is running: told to wait, nothing started", busy == {"state": "busy", "words": "Still looking for another shoot's photos. Try again in a little while.", "choose": False, "url": None}, busy)
    was = edit_queue.POSTS_LIMIT
    edit_queue.POSTS_LIMIT = 0.001
    try:
        slow = edit_queue.posts_for_page(s.shoot("Lee family")["id"])
    finally:
        edit_queue.POSTS_LIMIT = was
    case("a look that takes too long is stopped and said so (with the way forward)", slow["state"] == "slow" and slow["choose"] and slow["url"] is None and "took too long" in slow["words"], slow)
    case("and the lock is let go afterwards", edit_queue._POSTS_LOCK.acquire(False) and (edit_queue._POSTS_LOCK.release() or True))
    case("the backup's own folder is still exactly as it was", tree(w.night) == card_before)


def check_server(w):
    """The two new presses, by request."""
    s = w.s
    bts, fashion, katie, garcia, lee = (s.shoot(n)["id"] for n in ("Fashion BTS", "Fashion shoot", "Katie", SHOOT, "Lee family"))
    before = (s.home / "queue.json").read_bytes()
    code, st = s.post({"action": "undue", "id": "nobody-here"})
    case("undue, no such shoot: a plain 400", code == 400 and (s.home / "queue.json").read_bytes() == before, code)
    code, st = s.post({"action": "undue", "id": katie})
    case("undue on a delivered shoot: 409 with the newest lists, nothing changed", code == 409 and isinstance(st, dict) and "waiting" in st and (s.home / "queue.json").read_bytes() == before, code)
    code, st = s.post({"action": "undue", "id": bts}, headers={"Origin": "http://evil.example", "Sec-Fetch-Site": "cross-site"})
    case("undue from another website: refused (403), nothing changed", code == 403 and (s.home / "queue.json").read_bytes() == before, code)
    code, st = s.post({"action": "undue", "id": bts})
    rec = s.shoot("Fashion BTS")
    case("undue: 200, the lists, the date off and kept as due_before", code == 200 and rec["due"] is None and rec["due_before"] == "2026-11-28"
         and [x["name"] for x in st["waiting"] if not x["due"]][-1:] != [] and next(x for x in st["waiting"] if x["id"] == bts)["due"] is None, (code, rec))
    after = (s.home / "queue.json").read_bytes()
    code, st = s.post({"action": "undue", "id": bts})
    case("undue twice (a double press): 200, the record byte for byte as it was", code == 200 and (s.home / "queue.json").read_bytes() == after, code)
    s.post({"action": "due", "id": bts, "due": "2026-11-28"})
    # Make posts from this shoot
    before = (s.home / "queue.json").read_bytes()
    code, st = s.post({"action": "posts", "id": "nobody-here"})
    case("posts, no such shoot: a plain 400", code == 400, code)
    code, st = s.post({"action": "posts", "id": garcia})
    case("posts on a shoot that is not delivered (a page a step behind): 409 with the newest lists, nothing made or looked for", code == 409 and "posts" not in st, (code, str(st)[:120]))
    code, st = s.post({"action": "posts", "id": katie}, headers={"Sec-Fetch-Site": "cross-site"})
    case("posts from another website: refused (403)", code == 403, code)
    s.run("done", SHOOT)
    s.run("done", "Lee family")
    kit_rec = (w.content() / SHOOT_FOLDER / ".kit" / "kit.json").read_bytes()
    queue_then = (s.home / "queue.json").read_bytes()
    code, raw = s.http("POST", "/queue", {"action": "posts", "id": garcia})
    st = json.loads(raw.decode("utf-8"))
    want = "http://127.0.0.1:%d/content/%s/Post%%20kit.html" % (s.port0 + 15, quote(SHOOT_FOLDER, safe=""))
    case("posts on a delivered shoot: the lists and what happened, with the post kit's own page as the address",
         code == 200 and st["posts"]["state"] == "there" and st["posts"]["url"] == want and set(st) >= {"waiting", "delivered", "posts"}, (code, st.get("posts")))
    case("the answer carries no path of theirs", str(w.work).encode() not in raw and b"photos_dir" not in raw)
    case("and the post kit is byte for byte what it was", (w.content() / SHOOT_FOLDER / ".kit" / "kit.json").read_bytes() == kit_rec)
    code, st = s.post({"action": "posts", "id": lee})
    case("posts where no edited photos are found: 200, her way forward offered, no address", code == 200 and st["posts"]["state"] == "none" and st["posts"]["choose"] is True and st["posts"]["url"] is None, st.get("posts"))
    case("a press on Make posts never changes the queue itself", (s.home / "queue.json").read_bytes() == queue_then)
    s.run("undo", SHOOT)
    s.run("due", SHOOT, "2026-12-10")
    s.run("undo", "Lee family")


DND = r"""
window.__dnd = (fromId, toId, top) => {
  const card = id => document.querySelector('#list .card[data-id="' + CSS.escape(id) + '"]');
  const a = card(fromId), b = card(toId), dt = new DataTransfer();
  a.dispatchEvent(new DragEvent('dragstart', {bubbles:true, cancelable:true, dataTransfer:dt}));
  const r = b.getBoundingClientRect(), y = top ? r.top + 3 : r.bottom - 3;
  b.dispatchEvent(new DragEvent('dragover', {bubbles:true, cancelable:true, dataTransfer:dt, clientY:y}));
  b.dispatchEvent(new DragEvent('drop', {bubbles:true, cancelable:true, dataTransfer:dt, clientY:y}));
  a.dispatchEvent(new DragEvent('dragend', {bubbles:true}));
};
"""


def rows(c):
    return c.js("Array.from(document.querySelectorAll('#list .card:not(.done) .name')).map(e => e.textContent)")


def card(s, name):
    return "#list .card[data-id=%s]" % json.dumps(s.shoot(name)["id"])


def check_page(c, w):
    """Before: the queue = Fashion BTS (Nov 28), Fashion shoot (Dec 5), the six backed-up shoots (Dec 10), At home,
    Patio; Delivered = Katie. Today is Nov 30."""
    s = w.s
    q = s.queue()
    # pictures behind two shoots (three, and one), and ten shoots that are not in the queue
    for name, n in (("Fashion BTS", 3), ("Patio", 1)):
        x = next(z for z in q["shoots"] if z["name"] == name)
        d = s.home / "queue-thumbs" / x["id"]
        d.mkdir(parents=True, exist_ok=True)
        x["thumbs"] = []
        for k in range(n):
            (d / ("%d.jpg" % k)).write_bytes(JPEG)
            x["thumbs"].append("queue-thumbs/%s/%d.jpg" % (x["id"], k))
    (s.home / "queue.json").write_text(json.dumps(q, indent=1), encoding="utf-8")
    for n in ("Few match", "Tiff people", "Taken name", "Other kit"):
        s.run("unqueue", n)
    for i in range(1, 6):
        s.run("add-manual", "--name", "Old shoot %d" % i, "--shot", "2025-0%d-01" % i)
        s.run("unqueue", "Old shoot %d" % i)
    s.run("add-manual", "--name", "Hannah", "--shot", "2026-09-23")
    s.run("unqueue", "Hannah")
    c.init_script(DND)
    c.open(s.url_v35())
    c.wait_for("document.querySelectorAll('#list .card').length == 6", 10)

    # ---- the top
    case("the heading, with queue in the orange", c.text("h1") == "My editing queue" and c.js("getComputedStyle(document.querySelector('h1 em')).color") == ACCENT)
    case("\"N shoots to edit · Next up: <the first>\"", c.text("#sub") == "6 shoots to edit · Next up: Fashion BTS" and c.js("getComputedStyle(document.querySelector('#sub b')).color") == INK, c.text("#sub"))
    case("the orange + Add a shoot, and her one line", c.text("#addbtn") == "+ Add a shoot" and c.js("getComputedStyle(document.querySelector('#addbtn')).backgroundColor") == ACCENT
         and c.text(".how") == "Soonest due date on top. Drag a shoot to move it. Check it off when the gallery is delivered.")
    case("the home look: Helvetica on the greige", c.js("getComputedStyle(document.body).fontFamily").startswith('"Helvetica Neue"') and c.js("getComputedStyle(document.body).backgroundColor") == CREAM,
         c.js("getComputedStyle(document.body).fontFamily"))

    # ---- the rows
    case("soonest due on top, the undated ones below in the order they were put in",
         rows(c) == ["Fashion BTS", "Fashion shoot", SHOOT, "Lee family", "At home with the little ones", "Patio"], rows(c))
    case("the big date block: the month and the day", c.js("Array.from(document.querySelectorAll('#list .card .date')).slice(0, 3).map(d => d.innerText.replace(/\\s+/g, ' ').trim().toUpperCase())") == ["NOV 28", "DEC 5", "DEC 10"],
         c.js("Array.from(document.querySelectorAll('#list .card .date')).map(d => d.innerText)"))
    case("no date: a dashed \"No date\"", c.js("(() => { const d = document.querySelector(%s); return d.textContent.trim() + '|' + getComputedStyle(d).borderTopStyle })()" % json.dumps(card(s, "Patio") + " .date")) == "No date|dashed")
    due = lambda name: c.text(card(s, name) + " .due")  # noqa: E731
    case("her calm due words", (due("Fashion BTS"), due("Fashion shoot"), due("Patio")) == ("Was due Nov 28", "Due Sat, Dec 5 · in 5 days", "No due date"), (due("Fashion BTS"), due("Fashion shoot"), due("Patio")))
    case("a date that has passed is bold and black, never red (the words and the date block)",
         c.js("(() => { const r = document.querySelector(%s); const a = getComputedStyle(r.querySelector('.due')), b = getComputedStyle(r.querySelector('.date small')); return [a.color, a.fontWeight, b.color].join('|') })()" % json.dumps(card(s, "Fashion BTS"))) == "%s|700|%s" % (INK, INK))
    case("nothing drawn on the page is red", c.js("Array.from(document.querySelectorAll('body *')).filter(e => { const st = getComputedStyle(e); return [st.color, st.backgroundColor, st.borderTopColor].some(v => /rgb\\((1[5-9]\\d|2\\d\\d), (\\d|[1-7]\\d), (\\d|[1-6]\\d)\\)/.test(v)) }).length") == 0)
    case("\"Shot <day> · <count>\", a backed-up shoot with its count", c.text(card(s, SHOOT) + " .who small") == "Shot Jun 24, 2026 · 5 photos" and c.text(card(s, "Patio") + " .who small") == "Shot Nov 21, 2026",
         c.text(card(s, SHOOT) + " .who small"))
    case("the fanned photos: three, or one (never empty squares beside a single photo), or one quiet square",
         [c.count(card(s, n) + " .fan span") for n in ("Fashion BTS", "Patio", "Fashion shoot")] == [3, 1, 1] and c.count(card(s, "Fashion BTS") + " .fan img") == 3
         and c.count(card(s, "Patio") + " .fan img") == 1 and c.count(card(s, "Fashion shoot") + " .fan img") == 0)
    case("each row: a grip, Set a due date or Change due date, a menu, a check circle",
         c.js("Array.from(document.querySelectorAll('#list .card')).every(r => r.querySelector('.grip') && r.querySelector('.setdue') && r.querySelector('.dots') && r.querySelector('button.check') && r.draggable)")
         and c.text(card(s, "Patio") + " .setdue") == "Set a due date" and c.text(card(s, "Fashion shoot") + " .setdue") == "Change due date")
    case("Open this folder only on a shoot that has a folder", c.count(card(s, SHOOT) + " .open-folder") == 1 and c.text(card(s, SHOOT) + " .open-folder") == "Open this folder" and c.count(card(s, "Patio") + " .open-folder") == 0)
    c.click(card(s, SHOOT) + " .open-folder")
    c.wait_for("document.querySelector(%s).textContent !== ''" % json.dumps(card(s, SHOOT) + " .rnote"), 8)
    said = c.text(card(s, SHOOT) + " .rnote")
    case("what Open this folder did is said in its own row, with no path", said.startswith("Opened " + SHOOT_FOLDER) and str(w.work) not in said and "/" not in said, said)

    # ---- Set a due date: a date and Save right in the row
    row = card(s, "At home with the little ones")
    before = (s.home / "queue.json").read_bytes()
    c.click(row + " .setdue")
    case("a date and Save open in the row itself (the button gives way to them)",
         c.js("(() => { const r = document.querySelector(%s); return !r.querySelector('.pick').hidden && r.querySelector('.setdue').hidden && r.querySelector('.pick input').type === 'date' && r.querySelector('.pick .save').textContent === 'Save' && r.querySelector('.pick .cancel').textContent === 'Cancel' })()" % json.dumps(row)))
    c.click(row + " .pick .save")
    time.sleep(0.3)
    case("Save with no date picked saves nothing", (s.home / "queue.json").read_bytes() == before)
    c.set_value(row + " .pick input", "2026-12-03")
    time.sleep(0.2)
    case("picking a date alone saves nothing (Save is the save)", (s.home / "queue.json").read_bytes() == before)
    c.click(row + " .pick .cancel")
    case("Cancel puts the button back and saves nothing", c.js("(() => { const r = document.querySelector(%s); return r.querySelector('.pick').hidden && !r.querySelector('.setdue').hidden })()" % json.dumps(row)) and (s.home / "queue.json").read_bytes() == before)
    c.click(row + " .setdue")
    c.set_value(row + " .pick input", "2026-12-03")
    c.click(row + " .pick .save")
    case("Save: her line", base.toast(c, "Due Thursday, December 3"))
    case("saved, and the shoot moved up into date order with its date block", s.shoot("At home with the little ones")["due"] == "2026-12-03"
         and rows(c)[:3] == ["Fashion BTS", "At home with the little ones", "Fashion shoot"] and c.text(row + " .setdue") == "Change due date", rows(c))

    # ---- the menu, and Remove the due date
    c.click(row + " .dots")
    case("the menu of a dated shoot: Take out of my queue, Remove the due date",
         c.js("(() => { const m = document.querySelector(%s); return m.classList.contains('on') && Array.from(m.querySelectorAll('button')).map(b => b.textContent).join('|') })()" % json.dumps(row + " .menu")) == "Take out of my queue|Remove the due date")
    c.click(card(s, "Patio") + " .dots")
    case("opening another row's menu closes the first; a shoot with no date has no Remove the due date",
         c.js("document.querySelectorAll('.menu.on').length") == 1 and c.js("Array.from(document.querySelectorAll(%s)).map(b => b.textContent).join('|')" % json.dumps(card(s, "Patio") + " .menu button")) == "Take out of my queue")
    c.key("Escape")
    case("Escape closes the menu", c.js("document.querySelectorAll('.menu.on').length") == 0)
    c.click(row + " .dots")
    c.click("h1")
    case("a press anywhere else closes it", c.js("document.querySelectorAll('.menu.on').length") == 0)
    c.js("(() => { window.__toasts = []; const t = document.querySelector('#toast'); new MutationObserver(() => window.__toasts.push(t.textContent)).observe(t, {childList:true, characterData:true, subtree:true}); const b = document.querySelector(%s); b.click(); b.click() })()" % json.dumps(row + " .undue"))
    c.wait_for("document.querySelector(%s).textContent.trim() === 'No date'" % json.dumps(row + " .date"), 8)
    time.sleep(0.5)
    rec = s.shoot("At home with the little ones")
    case("Remove the due date: the date is off and kept as the date before; still in the queue, below the dated shoots",
         rec["due"] is None and rec["due_before"] == "2026-12-03" and rec["status"] == "waiting" and rows(c)[-2:] == ["At home with the little ones", "Patio"] and due("At home with the little ones") == "No due date", (rec, rows(c)))
    case("a double press on it never says \"That did not save\"", not c.js("window.__toasts.some(t => t.includes('did not save'))"), c.js("window.__toasts"))

    # ---- dragging: the drag-past-a-date rule, as it reads in the new rows
    fs, bts, zg, patio, home_ = (s.shoot(n)["id"] for n in ("Fashion shoot", "Fashion BTS", SHOOT, "Patio", "At home with the little ones"))
    before = (s.home / "queue.json").read_bytes()
    c.js("window.__dnd(%s, %s, false)" % (json.dumps(fs), json.dumps(s.shoot("Lee family")["id"])))
    c.wait_for("!!document.querySelector(%s)" % json.dumps(card(s, "Fashion shoot") + " .ask"), 8)
    ask = card(s, "Fashion shoot") + " .ask"
    case("a dated shoot dragged below a later one: one line in ITS row, where it was dropped",
         c.text(ask + " b") == "Moved down. New due date?" and c.text(ask + " .keep") == "Keep Sat, Dec 5" and c.text(ask + " .pickd") == "Pick a date"
         and rows(c)[:4] == ["Fashion BTS", SHOOT, "Lee family", "Fashion shoot"], (c.text(ask), rows(c)))
    case("nothing is saved by the drop itself", (s.home / "queue.json").read_bytes() == before)
    c.click(ask + " .keep")
    case("Keep: her line says why it slides back", base.toast(c, "That one has a due date, so it stays in date order. Remove its date to move it freely."))
    case("and it is back in date order, nothing saved", rows(c)[:2] == ["Fashion BTS", "Fashion shoot"] and (s.home / "queue.json").read_bytes() == before, rows(c))
    c.js("window.__dnd(%s, %s, false)" % (json.dumps(fs), json.dumps(s.shoot("Lee family")["id"])))
    c.wait_for("!!document.querySelector(%s)" % json.dumps(ask), 8)
    c.click(ask + " .pickd")
    case("Pick a date opens a date with its own Save, off until a new date is in", c.js("(() => { const a = document.querySelector(%s); return !a.querySelector('.when').hidden && a.querySelector('.go').textContent === 'Save' && a.querySelector('.go').disabled })()" % json.dumps(ask)))
    c.set_value(ask + " input", "2026-12-12")
    c.click(ask + " .go")
    case("Save: the new date, her line", base.toast(c, "Due Saturday, December 12") and s.shoot("Fashion shoot")["due"] == "2026-12-12")
    case("and now it stays below the shoots due sooner", rows(c)[:4] == ["Fashion BTS", SHOOT, "Lee family", "Fashion shoot"], rows(c))
    c.js("window.__dnd(%s, %s, true)" % (json.dumps(patio), json.dumps(home_)))
    c.wait_for("(() => { const n = Array.from(document.querySelectorAll('#list .card .name')).map(e => e.textContent); return n.indexOf('Patio') < n.indexOf('At home with the little ones') })()", 8)
    case("shoots with no date drag freely among themselves: saved, no question", c.count("#list .ask") == 0 and s.queue().get("manual_order") is True and rows(c)[-2:] == ["Patio", "At home with the little ones"], rows(c))
    before = (s.home / "queue.json").read_bytes()
    c.js("window.__dnd(%s, %s, true)" % (json.dumps(patio), json.dumps(bts)))
    c.wait_for("!!document.querySelector(%s)" % json.dumps(card(s, "Patio") + " .ask"), 8)
    case("a shoot with no date dragged above a dated one: \"Moved up. New due date?\" with Keep no due date",
         c.text(card(s, "Patio") + " .ask b") == "Moved up. New due date?" and c.text(card(s, "Patio") + " .ask .keep") == "Keep no due date")
    c.click(card(s, "Patio") + " .ask .keep")
    case("Keep: our line for a shoot with no date", base.toast(c, "Patio has no due date, so it stays below the shoots that have one.") and (s.home / "queue.json").read_bytes() == before and rows(c)[0] == "Fashion BTS")

    # ---- Not in your queue
    case("Not in your queue counts them all and shows the newest eight", c.text("#nqN") == "(10)" and c.count("#alist .acard") == 8 and c.text("#allnq") == "See all 10" and not c.js("document.querySelector('#allnq').hidden"),
         (c.text("#nqN"), c.count("#alist .acard")))
    case("newest first, each with + Add to my queue", base.shown(c, "#alist .acard")[0] == "Hannah" and c.js("Array.from(document.querySelectorAll('#alist .acard .addq')).every(b => b.textContent === '+ Add to my queue')"), base.shown(c, "#alist .acard"))
    c.click("#allnq")
    case("See all shows every one, and the link goes", c.count("#alist .acard") == 10 and c.js("document.querySelector('#allnq').hidden"))

    # ---- + Add a shoot
    c.click("#addbtn")
    c.wait_for("document.querySelector('#pop').classList.contains('on')", 5)
    case("the box: her heading and line, the shoots that are not in the queue, a search (seven or more)",
         c.text("#poph") == "Add a shoot to your queue" and c.text("#pop .box > p") == "Pick a shoot you've backed up. You can set its due date next."
         and c.count("#plist .acard") == 10 and not c.js("document.querySelector('#pfind').hidden") and c.js("document.querySelector('#pfind').placeholder") == "Search your shoots")
    c.click("#pfind")
    c.type_text("hann")
    c.wait_for("document.querySelectorAll('#plist .acard').length == 1", 5)
    case("the search narrows the list", base.shown(c, "#plist .acard") == ["Hannah"])
    c.type_text("zzz")
    c.wait_for("document.querySelectorAll('#plist .acard').length == 0", 5)
    case("nothing by that name says so", c.text("#plist") == "No shoot by that name.")
    c.set_value("#pfind", "hann")
    c.wait_for("document.querySelectorAll('#plist .acard').length == 1", 5)
    c.click("#plist .acard .addq")
    case("picking one: her line", base.toast(c, "Hannah is in your queue. Set a due date when you know it."))
    case("it is in the queue (no date yet, at the end), the box is closed, and the list below is one shorter",
         s.shoot("Hannah")["status"] == "waiting" and rows(c)[-1] == "Hannah" and not c.js("document.querySelector('#pop').classList.contains('on')") and c.text("#nqN") == "(9)", rows(c))
    c.click("#addbtn")
    c.wait_for("document.querySelector('#pop').classList.contains('on')", 5)
    c.key("Escape")
    case("Escape closes the box", not c.js("document.querySelector('#pop').classList.contains('on')"))
    c.click("#addbtn")
    c.click("#addname")
    c.type_text("Smith wedding")
    c.click("#addform button[type=submit]")
    case("a shoot by name alone (ours): added, with her in-your-queue line", base.toast(c, "Smith wedding is in your queue. Set a due date when you know it.") and s.shoot("Smith wedding")["status"] == "waiting"
         and not s.shoot("Smith wedding").get("due") and not c.js("document.querySelector('#pop').classList.contains('on')"))

    # ---- Delivered: the green row, and Make posts from this shoot
    c.js("window.__sent = []; (() => { const f = window.fetch; window.fetch = function(u, o){ if(o && o.method == 'POST') window.__sent.push(JSON.parse(o.body).action); return f.apply(this, arguments) } })()")
    c.click(card(s, SHOOT) + " .check")
    c.wait_for("!!document.querySelector(%s)" % json.dumps(card(s, SHOOT) + ".done .donemsg"), 8)
    case("the check circle: the row turns green with her line and the two ways on",
         c.text(card(s, SHOOT) + " .donemsg .name") == "✓ %s is delivered." % SHOOT and "Nice work." in c.text(card(s, SHOOT) + " .donemsg")
         and c.js("Array.from(document.querySelectorAll(%s)).map(b => b.textContent)" % json.dumps(card(s, SHOOT) + " button")) == ["Make posts from this shoot", "Later"]
         and c.js("getComputedStyle(document.querySelector(%s)).backgroundColor" % json.dumps(card(s, SHOOT))) == "rgb(238, 246, 240)")
    case("it was saved first (one press, action done)", c.js("window.__sent") == ["done"] and s.shoot(SHOOT)["status"] == "finished")
    kit_rec = (w.content() / SHOOT_FOLDER / ".kit" / "kit.json").read_bytes()
    c.click(card(s, SHOOT) + " .posts")
    c.wait_for("location.pathname.startsWith('/content/')", 30)
    case("Make posts from this shoot opens the shoot's own post kit", c.js("location.href") == "http://127.0.0.1:%d/content/%s/Post%%20kit.html" % (s.port0 + 15, quote(SHOOT_FOLDER, safe="")), c.js("location.href"))
    case("the post kit it opened is the one already made, byte for byte", (w.content() / SHOOT_FOLDER / ".kit" / "kit.json").read_bytes() == kit_rec)
    c.open(s.url_v35())
    c.wait_for("document.querySelectorAll('#list .card').length > 0", 10)
    case("back on the queue the shoot is under Delivered (the green row was only for that moment)", c.count("#list .card.done") == 0 and c.text("#dtitle") == "Delivered (2)")
    # no edited photos: the plain line and the way forward, right there
    c.click(card(s, "Lee family") + " .check")
    c.wait_for("!!document.querySelector(%s)" % json.dumps(card(s, "Lee family") + ".done .posts"), 8)
    c.click(card(s, "Lee family") + " .posts")
    c.wait_for("!!document.querySelector(%s)" % json.dumps(card(s, "Lee family") + " .pnote .choose"), 30)
    note = card(s, "Lee family") + " .pnote"
    case("no edited photos found: said in the row, in plain words",
         c.js("document.querySelector(%s).firstChild.textContent" % json.dumps(note)) == "I couldn't find edited photos from Lee family yet. Export them the way you always do, then press Make posts from this shoot again. Or choose the photos yourself.",
         c.text(note))
    case("with the way forward beside it, and the row still there", c.text(note + " .choose") == "Choose the photos myself" and c.count(card(s, "Lee family") + ".done") == 1 and not c.js("document.querySelector(%s).disabled" % json.dumps(card(s, "Lee family") + " .posts")))
    c.click(note + " .choose")
    c.wait_for("location.pathname === '/make-posts'", 10)
    case("Choose the photos myself goes to the post kits page with the + New post kit box already open (/make-posts#new: the box is the page server's, open_new_kit_box)",
         c.js("location.href") == "http://127.0.0.1:%d/make-posts#new" % (s.port0 + 15), c.js("location.href"))

    # ---- a phone
    c.phone(390, 844)
    c.open(s.url_v35())
    c.wait_for("document.querySelectorAll('#list .card').length > 0", 10)
    case("at phone width nothing runs off the side", c.js("document.documentElement.scrollWidth <= window.innerWidth + 1"), c.js("document.documentElement.scrollWidth"))
    case("and the check circle stays on the row's first line, beside the name",
         c.js("(() => { const r = document.querySelector('#list .card'), a = r.querySelector('.check').getBoundingClientRect(), b = r.querySelector('.who').getBoundingClientRect(); return a.top < b.bottom && a.left >= b.right - 1 })()"))
    c.desktop()
    case("no errors on the page", not c.page_errors(), c.page_errors())
    case("the page asked for nothing outside this computer", not c.outside_requests(), c.outside_requests())


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--work", help="a folder for this run, kept afterwards (default: a throwaway folder, removed at the end)")
    ap.add_argument("--port", type=int, default=9560)
    ap.add_argument("--no-chrome", action="store_true", help="the look, the words, the commands and the routes only")
    a = ap.parse_args()
    if any(p in chrome_drive.NEVER_PORTS or p in (8791, 8792, 8799) for p in range(a.port, a.port + 20)):
        print("STOP: that port is one a person's own page server uses")
        return 2
    keep = bool(a.work)
    work = Path(a.work).resolve() / time.strftime("run-%H%M%S") if a.work else Path(tempfile.mkdtemp(prefix="edit-queue-v35-check-")).resolve()
    work.mkdir(parents=True, exist_ok=True)
    w = World(work, a.port)
    pretend = None
    try:
        eq = group("the look", check_look, w)
        if eq:
            group("the words", check_words, eq, w)
            group("Remove the due date", check_undue, eq, w)
            pretend = base.pretend_server(a.port + 15)      # stands in for the Assistant's own page server
            (w.s.home / "posting-url.txt").write_text("http://127.0.0.1:%d/posting.html" % (a.port + 15), encoding="utf-8")
            group("Make posts from this shoot", check_posts, eq, w)
            w.s.start()
            case("the page server is this test's own (port %d)" % w.s.port, a.port <= w.s.port < a.port + 20)
            group("the two new presses, by request", check_server, w)
            if a.no_chrome or not chrome_drive.find_chrome():
                base.skip("the page in a browser: " + ("not asked for" if a.no_chrome else "no Chrome on this computer"))
            else:
                with chrome_drive.Chrome(work=str(work), size=(1280, 1500)) as c:
                    group("the page", check_page, c, w)
    finally:
        w.s.stop()
        if pretend:
            pretend.shutdown()
        chrome_drive.stop_all()
        if not keep:
            shutil.rmtree(str(work), ignore_errors=True)
        else:
            print("kept: %s" % work, flush=True)
    return base.summary()


if __name__ == "__main__":
    sys.exit(main())
