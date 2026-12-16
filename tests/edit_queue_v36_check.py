#!/usr/bin/env python3
"""The editing queue after Nicole's v36 (Dec 1, sections 7 and 15): Dustin's version 10 page is back, with Rename
and Delivered opening after the check mark.

    python3 tests/guard.py 3000 python3 tests/edit_queue_v36_check.py [--port 9970] [--work <a folder to keep the run in>] [--no-chrome]

What it does, on a pretend Assistant in a throwaway folder (a scratch STUDIO_HOME; a pretend drive with a pretend
backup whose "photos" are a few bytes each; nothing of the real ~/.studio, no drive, no real photo, no window):
  * the words: her three Rename lines are in the page's words; the page's new lines are hers or in OUR_WORDS;
  * the name shown in the queue: rename_shown's rules (tidied, empty or over 80 refused, the same name changes
    nothing, the shoot's own name typed back clears it); the state hands the page the shown name; the chat finds a
    shoot by either name; `edit_queue.py rename`; the backup's records byte for byte as they were; a backup
    registered again keeps the shown name;
  * the page's source: version 10's pieces (the talk line, + Add a shoot, Find a shoot drawing its own glass with
    data-nomag, Uploaded shoots, the two folds), her v35 page only at page_html_v35 and /queue-v35.html, nothing
    links there, no path on either page;
  * the page server: the rename action (a shoot by id only; empty, too long and unknown refused; another
    website's press refused), and every action of version 12 still answering (done, undo, due, requeue, unqueue,
    undue, store, unstore, order, add, posts);
  * the page in a HIDDEN Chrome (when there is one): the version 10 look; Rename with Save, Cancel, Enter and Esc,
    the shown name in queue.json while the backup's name is untouched, the original typed back clearing it, a
    name with <, & and a script shown as text only, one box at a time and the card not draggable meanwhile;
    Remove the due date in the small menu of a dated card; Delivered opening after the check with the card in
    view and outlined a moment (and not after the ?try=delivered preview); Make posts from this shoot's line
    under a delivered card; her v35 page still drawn at its own address; a phone.

The page server and the hidden Chrome are this test's own and are stopped at the end. Every line says PASS, FAIL
or SKIP; exit 1 only when something FAILED. Python 3.9, standard library only, a Mac or a PC.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPTS = ROOT / "plugins" / "the-engine" / "skills" / "studio-manager" / "scripts"
sys.path.insert(0, str(HERE))
import chrome_drive  # noqa: E402
from chrome_drive import case, group  # noqa: E402
import edit_queue_v26_check as base  # noqa: E402  (its pretend Assistant, page server and helpers)
import edit_queue_v35_check as v35  # noqa: E402  (its pretend backup)

TODAY = "2026-12-02"
NASTY = "Tom & <img src=x onerror=\"window.__got=1\"> 'Jo'"
HERS_V36 = ["Rename", "Renamed. Your folder keeps its name.", "Name in your queue"]


def sha_tree(folder):
    folder = Path(folder)
    return {p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(folder.rglob("*")) if p.is_file()}


class World:
    def __init__(self, work, port):
        self.work = work
        self.s = base.Setup(work, port)
        self.s.env.update(STUDIO_TODAY=TODAY)
        os.environ.update(STUDIO_HOME=str(self.s.home), STUDIO_TODAY=TODAY, STUDIO_NO_WINDOWS_FOR_TESTS="1",
                          STUDIO_POSTING_PORT=str(port + 10), REMINDERS_BACKEND="none")
        self.drive = work / "drive"
        self.drive.mkdir()
        self.night = v35.pretend_backup(self.drive)
        # the Assistant's own page server's address, as it writes it: the pretend server main() starts (port + 15)
        (self.s.home / "posting-url.txt").write_text("http://127.0.0.1:%d/posting.html\n" % (port + 15), encoding="utf-8")

    def shoots(self):
        """The queue: Zoë Garcia (from the backup, due Dec 20), Patio session (due Dec 10), Beach day and NASTY
        (no date); Lee wedding delivered; Tiff people and the backup's other shoots in Uploaded shoots."""
        s = self.s
        code, out = s.run("add", "--night", str(self.night), "--shoot", "s1", "--due", "2026-12-20")
        case("a shoot from the backup is in the queue", code == 0, out)
        for n, due in (("Patio session", "2026-12-10"), ("Beach day", None), (NASTY, None), ("Lee wedding", None)):
            code, out = s.run("add-manual", "--name", n, *(["--due", due] if due else []))
            case("added: " + n[:20], code == 0, out)
        code, out = s.run("done", "lee wedding")
        case("Lee wedding delivered", code == 0, out)
        code, out = s.run("register", "--night", str(self.night))
        case("the backup registered: its other shoots in Uploaded shoots", code == 0, out)


def check_words(w):
    import edit_queue as eq
    said = list(eq.WORDS.values())
    case("her three Rename lines are in the page's words, whole", all(h in said for h in HERS_V36), [h for h in HERS_V36 if h not in said])
    loose = [m.group(2) for m in re.finditer(r"toast\((['\"`])(.+?)\1\)", eq.V10_SCRIPT)]
    case("every line the version 10 script says on its own is one of version 10's own (Dustin's page, Nov 23): nothing new of ours is written into the script",
         set(loose) <= V10_OWN, sorted(set(loose) - V10_OWN))
    case("no key in the two tables is shared", not set(eq.WORDS) & set(eq.OUR_WORDS))
    for k in ("rename", "renamed", "rename_label"):
        case("the version 10 script says W.%s" % k, ("W." + k) in eq.V10_SCRIPT)
    case("no long dash in the new words", "—" not in "".join(said + list(eq.OUR_WORDS.values())))
    case("nothing on the page comes from the internet", "https://" not in eq.V10_SCRIPT and "https://" not in eq.V10_CSS)


# the lines version 10's script says on its own (Dustin's page, Nov 23); each is on the page as it shipped then
V10_OWN = {
    "${s.name} is back in your uploaded shoots", "Added to your editing queue. No due date yet.",
    "Kept the date, so ${s.name} goes back in due-date order", "${s.name}: delivered, moved to Delivered below",
}


def check_shown(w):
    """The name shown in the queue (her 'shown'): the rules, the record, the backup untouched, the chat."""
    import edit_queue as eq
    s = w.s
    before_night = sha_tree(w.night)
    rec = {"id": "x", "name": "Zoë Garcia"}
    case("a new name is kept as shown, tidied to one space between words", eq.rename_shown(rec, "  The   Garcias ") is True and rec["shown"] == "The Garcias")
    case("the same name again changes nothing", eq.rename_shown(rec, "The Garcias") is False and rec["shown"] == "The Garcias")
    case("the shoot's own name typed back clears the shown one", eq.rename_shown(rec, "Zoë Garcia") is True and "shown" not in rec)
    case("clearing it twice changes nothing", eq.rename_shown(rec, "Zoë Garcia") is False)
    for bad in ("", "   ", "x" * 81, None, 12):
        try:
            eq.rename_shown(rec, bad)
            case("refused: %r" % (bad,)[:20], False)
        except ValueError:
            case("refused, nothing changed: %s" % (repr(bad)[:12]), "shown" not in rec)
    case("80 letters is allowed", eq.rename_shown(rec, "x" * 80) is True and len(rec["shown"]) == 80)
    case("shown_name: the shown name, else the shoot's own; a shown that is the shoot's own counts as none",
         eq.shown_name({"name": "A", "shown": "B"}) == "B" and eq.shown_name({"name": "A"}) == "A" and eq.shown_name({"name": "A", "shown": "A"}) == "A"
         and eq.shown_name({"name": "A", "shown": "  "}) == "A" and eq.shown_name({"name": "A", "shown": 3}) == "A")
    # the chat
    code, out = s.run("rename", "garcia", "--to", "The Garcias")
    rec = s.shoot("Zoë Garcia")
    case("edit_queue.py rename: the shown name is kept, the shoot's own name is not changed, and it says so",
         code == 0 and out == "Renamed: Zoë Garcia is The Garcias in your queue now. Your folder keeps its name." and rec.get("shown") == "The Garcias" and rec["name"] == "Zoë Garcia", (out, rec.get("shown"), rec["name"]))
    case("the backup's records and folders are byte for byte what they were", sha_tree(w.night) == before_night)
    code, out = s.run("rename", "garcias", "--to", "The Garcias")
    case("asked twice: nothing changed, said so", code == 0 and out == "The Garcias is already called that in your queue.", out)
    code, out = s.run("list")
    case("list shows the shown name", "1. The Garcias:" in out or ". The Garcias:" in out, out)
    code, out = s.run("where", "the garcias")
    case("the chat finds the shoot by the shown name", code == 0 and out.startswith("The Garcias:"), out)
    code, out = s.run("where", "zoë")
    case("and by the shoot's own name", code == 0 and out.startswith("The Garcias:"), out)
    q = eq.load()
    st = eq.state(q)
    case("the state hands the page the shown name (never the shoot's own beside it)", any(x["name"] == "The Garcias" for x in st["waiting"]) and not any(x["name"] == "Zoë Garcia" for x in st["waiting"])
         and not any("shown" in x for x in st["waiting"]))
    code, out = s.run("register", "--night", str(w.night))
    rec = s.shoot("Zoë Garcia")
    case("the backup registered again: its own name refreshed from the backup, the shown name kept", code == 0 and rec["name"] == "Zoë Garcia" and rec.get("shown") == "The Garcias", rec)
    code, out = s.run("rename", "garcias", "--to", "x" * 81)
    case("a name over 80 letters is refused in the chat, nothing changed", code != 0 and "80 letters" in out and s.shoot("Zoë Garcia").get("shown") == "The Garcias", out)
    code, out = s.run("rename", "garcias", "--to", "Zoë Garcia")
    rec = s.shoot("Zoë Garcia")
    case("the shoot's own name typed back clears the shown one, said so", code == 0 and out == "Zoë Garcia shows its own name again in your queue. Your folder keeps its name." and "shown" not in rec, (out, rec))
    code, out = s.run("rename", "lee wedding", "--to", "The Lees")
    case("a delivered shoot can be renamed from the chat too", code == 0 and s.shoot("Lee wedding").get("shown") == "The Lees", out)
    s.run("rename", "lees", "--to", "Lee wedding")
    return eq


def check_fixes(eq, w):
    """The review round (Dec 2): two shoots that read alike, the register line, the move line, Make posts' words,
    the instructions."""
    import subprocess
    s = w.s
    # 1. a shown name that is another shoot's name: said at the rename, and the chat never acts on the wrong shoot
    code, out = s.run("add-manual", "--name", "Shoot 2")
    code, out = s.run("rename", "shoot 2", "--to", "Lee wedding")
    case("renaming to another shoot's name: her Renamed line, then a line that says the two read alike, with the id to tell them apart",
         code == 0 and out.startswith("Renamed: Shoot 2 is Lee wedding in your queue now. Your folder keeps its name.")
         and "Another shoot is called that too (Lee wedding (in Delivered)), so the two read alike in your queue." in out and s.shoot("Shoot 2")["id"] in out, out)
    code, out = s.run("done", "lee wedding")
    case("a command on the shared name takes the one shoot in the queue (never the delivered one, silently)",
         code == 0 and s.shoot("Shoot 2")["status"] == "finished" and s.shoot("Lee wedding")["status"] == "finished" and "Lee wedding" in out, out)
    code, out = s.run("where", "lee wedding")
    case("with both out of the queue the chat stops and names each shoot by its own name, its shown name and where it is",
         code != 0 and out.startswith("STOP: more than one shoot is called 'lee wedding': ") and "Shoot 2 (shown as Lee wedding in your queue, in Delivered)" in out
         and "Lee wedding (in Delivered)" in out and out.endswith("Say which (its own name, or its id)."), out)
    code, out = s.run("where", s.shoot("Shoot 2")["id"])
    case("its id finds it", code == 0 and out.startswith("Lee wedding: in Delivered"), out)
    code, out = s.run("where", "shoot 2")
    case("and so does its own name", code == 0 and out.startswith("Lee wedding: in Delivered"), out)
    code, out = s.run("rename", "shoot 2", "--to", "Shoot Two")
    case("renamed to a name nobody else has: no alike line", code == 0 and "Another shoot" not in out, out)
    # 2. Make posts from this shoot says the name the queue shows
    code, out = s.run("posts", "shoot two")
    case("Make posts' line says the name the queue shows, not the shoot's own", out.startswith("Shoot Two was added by name") and "Shoot 2 was" not in out, out)
    code, st = s.run("undo", "shoot two")
    code, out = s.run("rename", "shoot two", "--to", "Shoot 2")
    code, out = s.run("unqueue", "shoot 2")
    case("Shoot 2 back in Uploaded shoots (the page's cards as before)", code == 0 and s.shoot("Shoot 2")["status"] == "archived", out)
    # 3. the move refusal names the other shoot as the queue shows it
    s.run("rename", "patio", "--to", "Patio Deck")
    code, out = s.run("move", "garcia", "--to", "1")
    case("the move line names the other shoot by the name the queue shows", "Patio Deck is due" in out and "Patio session is due" not in out, out)
    s.run("rename", "patio", "--to", "Patio session")
    case("Patio's shown name cleared again", "shown" not in s.shoot("Patio session"))
    # 4. the register line names the fold the page has
    other = w.work / "other-home"
    other.mkdir()
    drive2 = w.work / "drive2"
    drive2.mkdir()
    night2 = v35.pretend_backup(drive2)
    env = dict(s.env, STUDIO_HOME=str(other))
    r = subprocess.run([sys.executable, str(SCRIPTS / "edit_queue.py"), "register", "--night", str(night2)], env=env, capture_output=True, text=True, encoding="utf-8", timeout=60)
    case("edit_queue.py register (the line night.py reads after every backup) says Uploaded shoots, the fold the page has",
         r.returncode == 0 and r.stdout.strip().endswith("shoots added, in Uploaded shoots.") and "Not in your queue" not in r.stdout, r.stdout + r.stderr)
    src = (SCRIPTS / "edit_queue.py").read_text(encoding="utf-8")
    case("\"Not in your queue\" is left in the script only as her v35 page's words and comments that say so",
         all("v35" in ln for ln in src.splitlines() if "Not in your queue" in ln), [ln.strip()[:90] for ln in src.splitlines() if "Not in your queue" in ln and "v35" not in ln])
    case("version 10's due toast no longer escapes a name it sets as text (Tom & Jo, not Tom &amp; Jo)", "toast(esc(" not in eq.V10_SCRIPT)
    # 5. the instructions know the queue's own rename and the shown field
    sm = SCRIPTS.parent
    skill = (sm / "SKILL.md").read_text(encoding="utf-8")
    row = next((r for r in skill.splitlines() if r.startswith("|") and r.rstrip().endswith("`parts/editing-queue.md` |") and "what's in my queue" in r), "")
    case("the core's editing-queue row sends \"rename the Garcias in my queue\" to the queue's rename, never the folder's",
         "rename the Garcias in my queue" in row and "edit_queue.py rename" in row, row[:200])
    after = (sm / "parts" / "after-the-report.md").read_text(encoding="utf-8")
    case("after-the-report.md: a name asked for in the queue is the shown name, not the folder", "is the editing queue's own shown name" in after and "edit_queue.py rename" in after)
    where = (sm / "parts" / "where-things-live.md").read_text(encoding="utf-8")
    case("where-things-live.md names `shown` in queue.json and calls the fold Uploaded shoots",
         "`shown`, the name the queue page shows" in where and "(the page's Uploaded shoots)" in where and "the page's Not in your queue" not in where)
    part = (sm / "parts" / "editing-queue.md").read_text(encoding="utf-8")
    case("editing-queue.md says what happens when two shoots read alike", "two shoots then read alike" in part and "by its own name or id" in part)
    # 6. the home page's My editing queue box (the review round of Dec 2 found it still said the shoot's own name after
    # a Rename; home.py reads edit_queue.shown_name since the join)
    hb = w.work / "home-box-home"         # a Studio of its own, so the shoots the page checks see are not changed
    hb.mkdir()
    henv = dict(s.env, STUDIO_HOME=str(hb))
    for args in (("add-manual", "--name", "Home box shoot"), ("rename", "home box shoot", "--to", "Home Box Shown")):
        subprocess.run([sys.executable, str(SCRIPTS / "edit_queue.py"), *args], env=henv, capture_output=True, text=True, encoding="utf-8", timeout=60)
    r = subprocess.run([sys.executable, "-c", "import sys, json; sys.path.insert(0, sys.argv[1]); import home; print(json.dumps(home.facts()['queue']))", str(SCRIPTS)],
                       env=henv, capture_output=True, text=True, encoding="utf-8", timeout=60)
    try:
        names = [x.get("name") for x in json.loads(r.stdout.strip().splitlines()[-1])]
    except (ValueError, IndexError):
        names = None
    case("the home page's My editing queue box says the name the queue shows (home.py reads edit_queue.shown_name)", names is not None and "Home Box Shown" in names and "Home box shoot" not in names, (names, r.stderr[-300:]))


def check_source(eq, w):
    page = eq.page_html(eq.load())
    v = eq.page_html_v35(eq.load())
    case("the page is version 10's: its talk line, + Add a shoot, Find a shoot, Uploaded shoots, the two folds",
         all(x in page for x in ("class='talk'", "<span class='plus'>+</span> Add a shoot", "placeholder='Find a shoot'", "<span>Uploaded shoots</span>",
                                 "<details class='fold' id='delivered'>", "<details class='fold' id='stored'>", "Looks through every shoot: your queue, uploaded, delivered and archived.")))
    case("Find a shoot draws its own glass (the svg beside the box) and says so with data-nomag, so the shared rule draws none",
         "<svg viewBox='0 0 24 24'><circle cx='11' cy='11' r='7'/><path d='M20 20l-3.5-3.5'/></svg>" in page and "<input id='q' type='search' data-nomag" in page)
    import first_time   # v42 (Nicole, Dec 15): the first-time how-to's look follows version 10's
    case("the page's styles: the shared head, then version 10's, then the first-time how-to's (v42)",
         "<style>" + eq.look.head_css() + eq.V10_CSS + first_time.CSS + ".head .talk[hidden]{display:none}</style>" in page)
    case("the words reach the page as a table, and the script reads it", "id='words'" in page and "const W = JSON.parse(document.getElementById('words').textContent);" in eq.V10_SCRIPT)
    case("her v35 to-do list is page_html_v35: its heading and its one line there, and not on the page",
         "<h1>My editing <em>queue</em></h1>" in v and "class='how'" in v and "<h1>My editing <em>queue</em></h1>" not in page and "class='how'" not in page and "id='sub'" not in page)
    case("the version 10 page uses none of her v35 page's styles or script", eq.LOOK not in page and eq.CSS not in page and eq.SCRIPT not in page)
    case("nothing links to her v35 page", "queue-v35" not in page and "queue-v35" not in v and "queue-v35" not in eq.V10_SCRIPT and "queue-v35" not in eq.SCRIPT)
    everything = page + v
    case("no path on either page", not re.search(r"/Volumes|/Users|[A-Za-z]:\\\\|~/|" + re.escape(str(w.work)), everything))
    case("\"the Assistant\", never \"Claude\", on either page", "Claude" not in everything)
    case("Rename is on the card, beside Take out of my queue, as hers; Remove the due date keeps a small menu on a dated card",
         '<button class="ren" type="button">${esc(W.rename)}</button>' in eq.V10_SCRIPT and 'Take out of my queue</button><button class="ren"' in eq.V10_SCRIPT
         and '${s.due ? `<span class="more">' in eq.V10_SCRIPT and 'class="undue">${esc(W.undue)}' in eq.V10_SCRIPT)
    case("after the check mark the page opens Delivered at the shoot (showDelivered, from finish)", "function showDelivered(id)" in eq.V10_SCRIPT and "render(); showDelivered(s.id)" in eq.V10_SCRIPT)
    case("Make posts from this shoot is a button that runs version 12's look (makePosts), never a link that could be dead",
         '<button class="mk" type="button">${esc(W.posts)}</button>' in eq.V10_SCRIPT and "async function makePosts(s, btn, note)" in eq.V10_SCRIPT and "Q.make_posts" not in eq.V10_SCRIPT)
    part = (SCRIPTS.parent / "parts" / "editing-queue.md").read_text(encoding="utf-8")
    need = ("**Rename**", "Renamed. Your folder keeps its name.", "`edit_queue.py rename \"johnson\" --to \"The Johnsons\"`", "**Remove the due date**", "**Mark as delivered**",
            "**Uploaded shoots**", "Delivered opens by itself", "**Find a shoot**", "**Make posts from this shoot**", "**Choose the photos myself**")
    case("the instructions describe the page as it is and know the rename command", all(x in part for x in need), [x for x in need if x not in part])
    case("the instructions no longer describe her v35 page (the date block, Not in your queue, the ⋯ with Take out)",
         "big block" not in part and "**Not in your queue (n)**" not in part and "The three dots are a small menu: **Take out of my queue**" not in part)


def check_server(w):
    s = w.s
    ids = {n: s.shoot(n)["id"] for n in ("Zoë Garcia", "Patio session", "Beach day", NASTY, "Lee wedding", "Tiff people")}
    before_night = sha_tree(w.night)
    code, st = s.post({"action": "rename", "id": ids["Zoë Garcia"], "name": "  The  Garcias "})
    rec = s.shoot("Zoë Garcia")
    case("rename on the page: the shown name kept and handed back, the shoot's own name untouched",
         code == 200 and rec.get("shown") == "The Garcias" and rec["name"] == "Zoë Garcia" and any(x["name"] == "The Garcias" for x in st["waiting"]), (code, rec))
    case("the backup's records are byte for byte what they were", sha_tree(w.night) == before_night)
    bad = (s.home / "queue.json").read_bytes()
    for body, why in (({"action": "rename", "id": ids["Zoë Garcia"], "name": ""}, "an empty name"),
                      ({"action": "rename", "id": ids["Zoë Garcia"], "name": "x" * 81}, "a name over 80 letters"),
                      ({"action": "rename", "id": ids["Zoë Garcia"], "name": 7}, "a name that is not text"),
                      ({"action": "rename", "id": "nobody", "name": "X"}, "a shoot that does not exist"),
                      ({"action": "rename", "name": "X"}, "no shoot named"),
                      ({"action": "rename", "id": ids["Zoë Garcia"]}, "no name")):
        code, out = s.post(body)
        case("refused, nothing changed: " + why, code == 400 and (s.home / "queue.json").read_bytes() == bad, (code, str(out)[:80]))
    code, out = s.post({"action": "rename", "id": ids["Zoë Garcia"], "name": "The Garcias"}, headers={"Origin": "http://evil.example"})
    case("another website's press is refused", code == 403 and (s.home / "queue.json").read_bytes() == bad, code)
    code, st = s.post({"action": "rename", "id": ids["Zoë Garcia"], "name": "The Garcias"})
    case("the same name again: answered, nothing changed on disk, and the answer says so", code == 200 and (s.home / "queue.json").read_bytes() == bad and st.get("changed") is False, st.get("changed"))
    code, st = s.post({"action": "rename", "id": ids["Zoë Garcia"], "name": "The  Garcias"})
    case("the same name with other spacing: nothing changed, the answer says so", code == 200 and (s.home / "queue.json").read_bytes() == bad and st.get("changed") is False)
    code, st = s.post({"action": "rename", "id": ids["Zoë Garcia"], "name": "lee wedding"})
    case("a name another shoot has (its own, letters' case aside): changed, and the answer names that shoot as the queue shows it",
         code == 200 and st.get("changed") is True and st.get("alike") == "Lee wedding" and s.shoot("Zoë Garcia").get("shown") == "lee wedding", (code, st.get("changed"), st.get("alike")))
    code, st = s.post({"action": "rename", "id": ids["Zoë Garcia"], "name": "The Garcias"})
    case("a name nobody else has: no alike in the answer", code == 200 and st.get("changed") is True and "alike" not in st, st.get("alike"))
    code, st = s.post({"action": "rename", "id": ids["Zoë Garcia"], "name": "Zoë Garcia"})
    case("the shoot's own name typed back clears the shown one", code == 200 and "shown" not in s.shoot("Zoë Garcia") and any(x["name"] == "Zoë Garcia" for x in st["waiting"]))
    # every action of version 12 still answers
    patio, beach, lee, tiff = ids["Patio session"], ids["Beach day"], ids["Lee wedding"], ids["Tiff people"]
    steps = (
        ("due", {"action": "due", "id": beach, "due": "2026-12-15"}, lambda: s.shoot("Beach day").get("due") == "2026-12-15"),
        ("undue", {"action": "undue", "id": beach}, lambda: not s.shoot("Beach day").get("due") and s.shoot("Beach day").get("due_before") == "2026-12-15"),
        ("order", {"action": "order", "ids": [beach, ids[NASTY]]}, lambda: True),
        ("unqueue", {"action": "unqueue", "id": beach}, lambda: s.shoot("Beach day")["status"] == "archived"),
        ("requeue", {"action": "requeue", "id": beach}, lambda: s.shoot("Beach day")["status"] == "waiting"),
        ("done", {"action": "done", "id": beach}, lambda: s.shoot("Beach day")["status"] == "finished"),
        ("store", {"action": "store", "id": beach}, lambda: s.shoot("Beach day").get("stored") is True),
        ("unstore", {"action": "unstore", "id": beach}, lambda: "stored" not in s.shoot("Beach day")),
        ("undo", {"action": "undo", "id": beach}, lambda: s.shoot("Beach day")["status"] == "waiting"),
        ("add", {"action": "add", "name": "Smith wedding", "due": "2026-12-24"}, lambda: s.shoot("Smith wedding").get("due") == "2026-12-24"),
        ("requeue from Uploaded shoots", {"action": "requeue", "id": tiff}, lambda: s.shoot("Tiff people")["status"] == "waiting"),
        ("unqueue back", {"action": "unqueue", "id": tiff}, lambda: s.shoot("Tiff people")["status"] == "archived"),
    )
    for name, body, ok in steps:
        code, st = s.post(body)
        case("version 12's action still answers: " + name, code == 200 and isinstance(st, dict) and ok(), (code, str(st)[:80]))
        if name == "due":
            case("other actions carry no rename fields", "changed" not in st and "alike" not in st)
    code, st = s.post({"action": "posts", "id": patio})
    case("posts on a shoot still in the queue: refused with the lists (409)", code == 409 and isinstance(st, dict) and "waiting" in st, code)
    code, st = s.post({"action": "posts", "id": lee})
    case("posts on a delivered shoot added by name: answered with its line and Choose the photos myself",
         code == 200 and isinstance(st.get("posts"), dict) and st["posts"]["words"].startswith("Lee wedding was added by name") and st["posts"]["choose"] is True, (code, str(st.get("posts"))[:120]))
    code, raw = s.http("GET", "/queue-v35.html")
    case("her v35 page answers at its own address", code == 200 and b"<h1>My editing <em>queue</em></h1>" in raw)
    code, raw = s.http("GET", "/queue.html")
    case("and the page a photographer opens is version 10's", code == 200 and b"class='talk'" in raw and b"<h1>My editing <em>queue</em></h1>" not in raw)


def card(s, name):
    return "#list .card[data-id=%s]" % json.dumps(s.shoot(name)["id"])


def rect_in_view(c, sel):
    return c.js("(() => { const r = document.querySelector(%s).getBoundingClientRect(); return r.top >= 0 && r.bottom <= window.innerHeight })()" % json.dumps(sel))


# every line the page's toast shows, noted the moment it is put on (her toast stays on for only 2.2 s)
TOAST_LOG = """(() => { window.__toasts = [];
  const hook = () => { const t = document.getElementById('toast'); if (!t) return false;
    new MutationObserver(() => { if (t.classList.contains('on') && window.__toasts[window.__toasts.length - 1] !== t.textContent) window.__toasts.push(t.textContent); })
      .observe(t, {attributes: true, childList: true, characterData: true, subtree: true}); return true; };
  if (!hook()) document.addEventListener('DOMContentLoaded', hook); })();"""


def check_page(c, w):
    s = w.s
    c.open(s.url())
    c.wait_for("document.querySelectorAll('#list .card').length == 5", 10)
    c.wait_for("Array.from(document.querySelectorAll('#list .card')).every(e => getComputedStyle(e).opacity === '1' && e.getAnimations().every(a => a.playState === 'finished'))", 8)
    # ---- the look: Dustin's version 10 (her screenshot 06)
    case("the eyebrow, the count and the Next up line", c.text(".eyebrow") == "Editing queue" and c.text("#count") == "5 shoots to edit" and c.text("#next").startswith("Next up: "), (c.text("#count"), c.text("#next")))
    case("the yellow talk line, + Add a shoot under it", c.text(".talk").startswith("This is your editing queue: the client shoots you need to edit and deliver.") and c.text("#addbtn").strip() == "+ Add a shoot")
    case("each card: the fanned photos, the due tag, Set a due date, Take out of my queue, Rename, the number and the check mark",
         c.js("Array.from(document.querySelectorAll('#list .card')).every(x => x.querySelector('.pics') && x.querySelector('.tag') && x.querySelector('.setdue') && x.querySelector('.unq') && x.querySelector('.ren') && x.querySelector('.n') && x.querySelector('.check') && x.draggable)"))
    case("the buttons in her order: Set a due date / Change the date, Take out of my queue, Rename",
         c.js("Array.from(document.querySelectorAll(%s)).map(b => b.textContent)" % json.dumps(card(s, "Patio session") + " .meta button:not(.dots):not(.undue)")) == ["Change the date", "Take out of my queue", "Rename"])
    case("the check mark says Mark as delivered", c.js("document.querySelector('#list .card .check').title") == "Mark as delivered")
    case("Find a shoot with the glass drawn beside it, above Uploaded shoots", c.count(".findall .search svg") == 1 and c.js("document.querySelector('#q').hasAttribute('data-nomag')")
         and c.rect("#q")["y"] < c.rect("#archive")["y"] and c.text("#archive span") == "Uploaded shoots")
    case("the shared rule draws no second glass on it (data-nomag)", c.js("getComputedStyle(document.querySelector('#q')).backgroundImage") == "none")
    case("Delivered and Archived start closed, counted", not c.js("document.querySelector('#delivered').open") and c.text("#dtitle") == "Delivered (1)" and c.text("#stitle") == "Archived (0)")
    case("the page's font is the look's own, not Helvetica (her v35 page's)", "Assistant Sans" in c.js("getComputedStyle(document.body).fontFamily"))
    case("Back to home is the pill at the top left", "Back to home" in c.text(".homelink") and c.rect(".homelink")["x"] < c.rect(".brand")["x"], (c.text(".homelink"), c.rect(".homelink"), c.rect(".brand")))
    case("a name with <, & and a script is shown as text only", NASTY in base.shown(c, "#list .card") and c.js("window.__got === undefined && !document.querySelector('#list img[src=x]')"))

    # ---- Rename
    sel = card(s, "Zoë Garcia")
    before_night = sha_tree(w.night)
    c.click(sel + " .ren")
    c.wait_for("!!document.querySelector(%s)" % json.dumps(sel + " .rnbox input"), 5)
    case("Rename: the name turns into a box holding the name, with Save and Cancel",
         c.js("document.querySelector(%s).value" % json.dumps(sel + " .rnbox input")) == "Zoë Garcia" and c.text(sel + " .rnsave") == "Save" and c.text(sel + " .rncancel") == "Cancel"
         and c.js("document.activeElement === document.querySelector(%s)" % json.dumps(sel + " .rnbox input")))
    case("the box is labelled for a screen reader with her words", c.js("document.querySelector(%s).getAttribute('aria-label')" % json.dumps(sel + " .rnbox input")) == "Name in your queue")
    case("while the box is open the card cannot be dragged", not c.js("document.querySelector(%s).draggable" % json.dumps(sel)))
    c.click(sel + " .ren")
    case("a second press on Rename opens no second box, and puts the keyboard back in the one box", c.count(sel + " .rnbox") == 1 and c.js("document.activeElement === document.querySelector(%s)" % json.dumps(sel + " .rnbox input")))
    c.js("(() => { window.__toasts = []; const t = document.querySelector('#toast'); new MutationObserver(() => window.__toasts.push(t.textContent)).observe(t, {childList:true, characterData:true, subtree:true}) })()")
    c.key("Escape")
    case("Esc cancels: the name is back, the card can be dragged, nothing sent", c.count(sel + " .rnbox") == 0 and c.text(sel + " .name") == "Zoë Garcia" and c.js("document.querySelector(%s).draggable" % json.dumps(sel))
         and "shown" not in s.shoot("Zoë Garcia"), (c.count(sel + " .rnbox"), c.text(sel + " .name"), s.shoot("Zoë Garcia").get("shown")))
    c.click(sel + " .ren")
    c.wait_for("!!document.querySelector(%s)" % json.dumps(sel + " .rnbox input"), 5)
    c.click(sel + " .rncancel")
    case("Cancel does the same", c.count(sel + " .rnbox") == 0 and c.text(sel + " .name") == "Zoë Garcia")
    c.click(sel + " .ren")
    c.wait_for("!!document.querySelector(%s)" % json.dumps(sel + " .rnbox input"), 5)
    c.key("Mod+a")
    c.key("Backspace")
    c.click(sel + " .rnsave")
    time.sleep(0.5)
    case("Save with nothing typed: the box stays, nothing sent, the keyboard back in the box", c.count(sel + " .rnbox") == 1 and "shown" not in s.shoot("Zoë Garcia")
         and c.js("document.activeElement === document.querySelector(%s)" % json.dumps(sel + " .rnbox input")))
    c.type_text("The Garcias")
    c.key("Enter")
    base.toast(c, "Renamed. Your folder keeps its name.")
    rec = s.shoot("Zoë Garcia")
    case("Enter saves: her line, the card shows the new name, queue.json keeps it as shown",
         c.text(sel + " .name") == "The Garcias" and rec.get("shown") == "The Garcias", (c.text(sel + " .name"), rec.get("shown")))
    case("the shoot's own name is untouched, and so is its backup on the drive", rec["name"] == "Zoë Garcia" and sha_tree(w.night) == before_night)
    case("the Next up line and the search read the new name", "The Garcias" in c.js("document.body.innerText"))
    base.search(c, "garcias")
    case("Find a shoot finds it by the new name", base.shown(c, "#list .card") == ["The Garcias"])
    base.search(c, "")
    c.click(sel + " .ren")
    c.wait_for("!!document.querySelector(%s)" % json.dumps(sel + " .rnbox input"), 5)
    case("Rename again opens on the shown name", c.js("document.querySelector(%s).value" % json.dumps(sel + " .rnbox input")) == "The Garcias")
    c.key("Mod+a")
    c.type_text("Zoë Garcia")
    c.js("document.querySelector('#toast').classList.remove('on')")   # the earlier toast may still be up: the next wait must see a fresh one
    c.click(sel + " .rnsave")
    base.toast(c, "Renamed. Your folder keeps its name.")
    c.wait_for("!document.querySelector(%s)" % json.dumps(sel + " .rnbox"), 5)
    case("the original name typed back clears the shown one", "shown" not in s.shoot("Zoë Garcia") and c.text(sel + " .name") == "Zoë Garcia", (s.shoot("Zoë Garcia").get("shown"), c.text(sel + " .name"), c.js("window.__toasts")))
    c.click(sel + " .ren")
    c.wait_for("!!document.querySelector(%s)" % json.dumps(sel + " .rnbox input"), 5)
    c.key("Mod+a")
    c.type_text("Zoë Garcia")
    c.js("window.__toasts.length = 0")
    c.key("Enter")
    time.sleep(0.5)
    case("the same name saved again: the box just closes, nothing sent, no toast", c.count(sel + " .rnbox") == 0 and c.js("window.__toasts") == [] and "shown" not in s.shoot("Zoë Garcia"), (c.count(sel + " .rnbox"), c.js("window.__toasts"), s.shoot("Zoë Garcia").get("shown")))
    c.click(sel + " .ren")
    c.wait_for("!!document.querySelector(%s)" % json.dumps(sel + " .rnbox input"), 5)
    c.key("Mod+a")
    c.type_text("Zoë   Garcia")
    c.js("window.__toasts.length = 0")
    c.key("Enter")
    time.sleep(0.5)
    case("the same name with other spacing: the box closes, nothing changed, and no Renamed toast that is not true",
         c.count(sel + " .rnbox") == 0 and c.js("window.__toasts") == [] and "shown" not in s.shoot("Zoë Garcia") and c.text(sel + " .name") == "Zoë Garcia", (c.js("window.__toasts"), s.shoot("Zoë Garcia").get("shown")))
    c.click(sel + " .ren")
    c.wait_for("!!document.querySelector(%s)" % json.dumps(sel + " .rnbox input"), 5)
    c.key("Mod+a")
    c.type_text("Lee wedding")
    c.js("document.querySelector('#toast').classList.remove('on')")
    c.key("Enter")
    base.toast(c, "Renamed. Your folder keeps its name. Another shoot is called Lee wedding too, so the two read alike here.")
    c.wait_for("!document.querySelector(%s)" % json.dumps(sel + " .rnbox"), 5)
    case("renamed to a name another shoot has (the delivered Lee wedding): her Renamed line, then the line that says the two read alike",
         c.text(sel + " .name") == "Lee wedding" and s.shoot("Zoë Garcia").get("shown") == "Lee wedding", c.js("window.__toasts"))
    c.click(sel + " .ren")
    c.wait_for("!!document.querySelector(%s)" % json.dumps(sel + " .rnbox input"), 5)
    c.key("Mod+a")
    c.type_text("Zoë Garcia")
    c.js("document.querySelector('#toast').classList.remove('on')")
    c.js("window.__toasts.length = 0")     # the alike toast just before is still in the list: only this save's toasts count
    c.key("Enter")
    base.toast(c, "Renamed. Your folder keeps its name.")
    c.wait_for("!document.querySelector(%s)" % json.dumps(sel + " .rnbox"), 5)
    case("back to its own name: the plain Renamed line, no alike", "shown" not in s.shoot("Zoë Garcia") and not any("alike" in x for x in c.js("window.__toasts")), c.js("window.__toasts"))
    c.click(sel + " .ren")
    c.wait_for("!!document.querySelector(%s)" % json.dumps(sel + " .rnbox input"), 5)
    c.key("Mod+a")
    c.type_text("<b>Zoë</b> & 'co' <img src=y onerror=\"window.__got=2\">")
    c.js("document.querySelector('#toast').classList.remove('on')")
    c.key("Enter")
    base.toast(c, "Renamed. Your folder keeps its name.")
    c.wait_for("!document.querySelector(%s)" % json.dumps(sel + " .rnbox"), 5)
    case("a new name with <, & and a script reaches the card as text only", c.text(sel + " .name") == "<b>Zoë</b> & 'co' <img src=y onerror=\"window.__got=2\">"
         and c.js("window.__got === undefined && !document.querySelector('#list img[src=y]') && document.querySelector(%s).children.length === 0" % json.dumps(sel + " .name")), (c.text(sel + " .name"), s.shoot("Zoë Garcia").get("shown")))
    s.run("rename", "garcia", "--to", "Zoë Garcia")
    c.reload()
    c.wait_for("document.querySelectorAll('#list .card').length == 5", 10)
    case("the chat's rename shows on the page after a reload", c.text(sel + " .name") == "Zoë Garcia")

    # ---- Remove the due date, in the small menu of a dated card
    c.wait_for("Array.from(document.querySelectorAll('#list .card')).every(e => getComputedStyle(e).opacity === '1' && e.getAnimations().every(a => a.playState === 'finished'))", 8)
    patio = card(s, "Patio session")
    case("only a dated card has the small menu", c.count(patio + " .dots") == 1 and c.count(card(s, "Beach day") + " .dots") == 0)
    c.click(patio + " .dots")
    c.wait_for("document.querySelector(%s).classList.contains('on')" % json.dumps(patio + " .menu"), 5)
    case("it holds Remove the due date", c.js("Array.from(document.querySelectorAll(%s)).map(b => b.textContent)" % json.dumps(patio + " .menu button")) == ["Remove the due date"])
    c.key("Escape")
    case("Escape closes it", c.count(".menu.on") == 0)
    c.click(patio + " .dots")
    c.wait_for("document.querySelector(%s).classList.contains('on')" % json.dumps(patio + " .menu"), 5)
    c.click(patio + " .undue")
    base.toast(c, "Patio session has no due date, so it stays below the shoots that have one.")
    case("Remove the due date: the date is gone, kept in the record, the card below the dated ones with no menu now",
         not s.shoot("Patio session").get("due") and s.shoot("Patio session").get("due_before") == "2026-12-10" and c.count(patio + " .dots") == 0
         and base.shown(c, "#list .card")[0] == "Zoë Garcia", base.shown(c, "#list .card"))

    # ---- Delivered opens after the check, with the card in view
    sel = card(s, "Patio session")
    c.js("window.scrollTo(0, 0)")
    c.click(sel + " .check")
    c.wait_for("!document.querySelector(%s)" % json.dumps(sel), 12)
    c.wait_for("document.querySelector('#delivered').open", 5)
    dcard = "#dlist .acard[data-id=%s]" % json.dumps(s.shoot("Patio session")["id"])
    c.wait_for("!!document.querySelector(%s)" % json.dumps(dcard + ".justnow"), 5)
    time.sleep(0.9)     # the smooth scroll
    case("after the check mark Delivered is open, with the shoot's card in view and outlined",
         c.js("document.querySelector('#delivered').open") and rect_in_view(c, dcard) and c.js("getComputedStyle(document.querySelector(%s)).outlineStyle" % json.dumps(dcard)) == "solid", c.js("document.querySelector(%s).getBoundingClientRect().toJSON()" % json.dumps(dcard)))
    case("Make posts from this shoot is right there on it", c.text(dcard + " .mk") == "Make posts from this shoot")
    case("the record says delivered", s.shoot("Patio session")["status"] == "finished")
    c.wait_for("!document.querySelector(%s)" % json.dumps(dcard + ".justnow"), 6)
    case("the outline goes after a moment", c.count(dcard + ".justnow") == 0)
    c.click(dcard + " .mk")
    c.wait_for("!!document.querySelector(%s)" % json.dumps(dcard + " .pnote .choose"), 20)
    case("Make posts from this shoot says its line under the card's buttons, with Choose the photos myself",
         c.text(dcard + " .pnote").startswith("Patio session was added by name") and c.text(dcard + " .pnote .choose") == "Choose the photos myself")
    # the computer set to reduce motion: no flip, Delivered still opens at the shoot
    c.cdp("Emulation.setEmulatedMedia", {"features": [{"name": "prefers-reduced-motion", "value": "reduce"}]})
    c.reload()
    c.wait_for("document.querySelectorAll('#list .card').length == 4", 10)
    sel = card(s, "Beach day")
    c.click(sel + " .check")
    c.wait_for("!document.querySelector(%s)" % json.dumps(sel), 12)
    dcard = "#dlist .acard[data-id=%s]" % json.dumps(s.shoot("Beach day")["id"])
    c.wait_for("!!document.querySelector(%s)" % json.dumps(dcard + ".justnow"), 5)
    case("with reduced motion too: Delivered open at the shoot", c.js("document.querySelector('#delivered').open") and rect_in_view(c, dcard))
    c.cdp("Emulation.setEmulatedMedia", {"features": [{"name": "prefers-reduced-motion", "value": "no-preference"}]})
    # the ?try=delivered preview opens nothing (nothing was delivered)
    # The preview is a chain of the page's own timers (1.8 s, the flip, 2 s, 0.6 s, 1.9 s), and its last line is a toast
    # that is on for only 2.2 s. GitHub's busy Mac (Dec 3) once missed it inside one 12 s wait, while the same step passed
    # on the next run. So every toast the page shows is noted as it happens (a watcher set up before the page's own
    # script), and the chain is followed stage by stage, each with its own wait: the card flips (or leaves), the
    # pretend Delivered is drawn, then her line. A stage that never comes is named in the failure.
    watch = c.init_script(TOAST_LOG)
    try:
        c.open(s.url() + "?try=delivered")
        c.wait_for("document.querySelectorAll('#list .card').length == 3", 10)
        c.wait_for("(() => { const li = document.querySelector('#list .card'); return !!li && (li.classList.contains('flipped') || li.classList.contains('leaving')"
                   " || (window.__toasts || []).length > 0) })()", 20, tell="window.__toasts")
        c.wait_for("(window.__toasts || []).indexOf(%s) >= 0" % json.dumps("That was a preview. Nothing changed."), 20,
                   tell="[window.__toasts, document.querySelectorAll('#list .card').length]")
    finally:
        c.drop_init_script(watch)
    case("the preview does not open Delivered (nothing was delivered)", not c.js("document.querySelector('#delivered').open") and c.count("#dlist .justnow") == 0)
    case("nothing went wrong on the page", c.page_errors() == [], c.page_errors())
    case("the page asked for nothing outside this computer", not c.outside_requests(), c.outside_requests())

    # ---- her v35 page lives on at its own address
    c.open(s.url_v35())
    c.wait_for("document.querySelectorAll('#list .card').length == 3", 10)
    case("her v35 to-do list is drawn at /queue-v35.html (its heading, its rows with the date block)", c.text("#sub").endswith("to edit · Next up: Zoë Garcia") and c.count("#list .card .who") == 3, c.text("#sub"))

    # ---- a phone, with the rename box open
    c.phone(390, 844)
    c.open(s.url())
    c.wait_for("document.querySelectorAll('#list .card').length == 3", 10)
    c.wait_for("Array.from(document.querySelectorAll('#list .card')).every(e => getComputedStyle(e).opacity === '1' && e.getAnimations().every(a => a.playState === 'finished'))", 8)
    c.click(card(s, "Zoë Garcia") + " .ren")
    c.wait_for("!!document.querySelector('#list .card .rnbox input')", 5)
    case("at phone width, with the rename box open, nothing runs off the side", c.js("document.documentElement.scrollWidth <= window.innerWidth + 1"), c.js("document.documentElement.scrollWidth"))
    c.desktop()


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--work", help="a folder for this run, kept afterwards (default: a throwaway folder, removed at the end)")
    ap.add_argument("--port", type=int, default=9970)
    ap.add_argument("--no-chrome", action="store_true", help="the words, the record and the routes only")
    a = ap.parse_args()
    if any(p in chrome_drive.NEVER_PORTS or p in (8791, 8792, 8799) for p in range(a.port, a.port + 20)):
        print("STOP: that port is one a person's own page server uses")
        return 2
    keep = bool(a.work)
    work = Path(a.work).resolve() / time.strftime("run-%H%M%S") if a.work else Path(tempfile.mkdtemp(prefix="edit-queue-v36-check-")).resolve()
    work.mkdir(parents=True, exist_ok=True)
    w = World(work, a.port)
    pretend = None
    try:
        sys.path.insert(0, str(SCRIPTS))
        group("the pretend queue", w.shoots)
        group("the words", check_words, w)
        eq = group("the name shown in the queue", check_shown, w)
        if eq:
            group("the review round's fixes", check_fixes, eq, w)
            group("the page's source", check_source, eq, w)
        pretend = base.pretend_server(a.port + 15)      # stands in for the Assistant's own page server (/home, /make-posts)
        w.s.start()
        case("the page server is this test's own (port %d)" % w.s.port, a.port <= w.s.port < a.port + 20)
        group("the page server", check_server, w)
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
            shutil.rmtree(work, ignore_errors=True)
    return base.summary()


if __name__ == "__main__":
    sys.exit(main())
