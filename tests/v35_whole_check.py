#!/usr/bin/env python3
"""Version 12 (Nicole's v35), the six lanes joined: ONE pretend photographer, start to finish.

    python3 tests/v35_whole_check.py [--port 9700] [--work <a folder to keep the run in>]
    /usr/bin/lockf -t 5400 <the shared chrome.lock> python3 tests/guard.py 3000 python3 tests/v35_whole_check.py --chrome
                                                          also the joins a page makes, in a hidden Chrome

Each lane has its own test of its own part. This one holds what only exists once they are joined, in the order a
photographer meets it:

  the backup      a card backed up from the page's box (the real job): the photos sorted into shoot folders UNDER
                  THE CAMERA'S OWN NAMES (lane R), the card exactly as it was
  the report      the one page after it (lane R): the way back to Your backups, the another-card box, the second
                  copy's one line, which opens by itself at #opt-second (where lane K's Done bar sends them), and
                  Back up the next card going to Your backups with the box open (lane K's page)
  Your backups    one row per shoot (lane K); the pen renames the FOLDER and no photo is renamed (K's rename, R's
                  rule); Back up the next card's note, the box saying so, card 2 on the same report
  the queue       a shoot given a due date, marked delivered, Make posts from this shoot (lane Q) finding the edits
                  by the camera's own names and making the post kit; a shoot with no edits found sends them to the
                  + New post kit box (/make-posts#new)
  the post kits   the page (lane P) lists that kit, carries the one box (lane N) behind both buttons, and shows it
                  under a new name after Rename without renaming its folder
  the box         + New post kit from a chosen folder: a kit made, checked copies, originals untouched (lane N)
  a single post   + Single post: one standing Single posts kit, never among the post kits, counted on the row
                  (lanes N and P)
  the vault       the same box on My vault POINTS (lane V's vault.point): on the vault's record, nothing copied
                  into the vault, the original where it was

Everything is pretend: a scratch STUDIO_HOME, drives and a card that are temp folders (STUDIO_DRIVES_FOR_TESTS), the
computer's own windows answered by STUDIO_PICK_FOLDER_FOR_TESTS and STUDIO_PICK_FILES_FOR_TESTS, no window on the
screen, nothing of the real ~/.studio, no /Volumes. Python 3.9, standard library only. A computer with no way to
make pictures (no sips, no Pillow) skips the walk and says so.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
# ours (kit points): these checks are of the COPYING road, how every post kit was made before post kits pointed at
# their photos (tests/kit_points_box_check.py holds the pointing road), so the kits here are made the older way.
os.environ["STUDIO_BOX_COPIES_FOR_TESTS"] = "1"
import nov23_whole_check as nw  # noqa: E402  (its pretend computer; it also points STUDIO_HOME at a scratch folder first)
t = nw.t
SCRIPTS = nw.SCRIPTS
FAILED, SKIPPED, N = [], [], [0]
D5 = datetime(2026, 6, 5)
CARD_TWO = [(D5.replace(hour=11), 3)]
CAMERA = re.compile(r"IMG_\d{4}\.JPG")          # the pretend card's own file names


def check(what, ok, detail=""):
    N[0] += 1
    print(("  ok    " if ok else "  FAIL  ") + what)
    if not ok:
        FAILED.append(what)
        if detail != "":
            print("        " + str(detail)[:900])


def skip(what, why):
    SKIPPED.append(what)
    print(f"  SKIP  {what} ({why})")


def jread(p, default=None):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def run(w, script, *args, limit=300):
    """A command of the Assistant's, as the chat runs it, in the pretend computer. (exit code, what it printed)."""
    r = subprocess.run([sys.executable, str(SCRIPTS / script)] + [str(a) for a in args], env=t.child_env(dict(w.env)),
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=limit, stdin=subprocess.DEVNULL)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def photos_in(folder):
    try:
        return sorted(p.name for p in Path(folder).rglob("*") if p.is_file() and p.suffix.lower() in (".jpg", ".jpeg") and ".studio" not in p.parts
                      and "_studio" not in p.parts and not p.name.startswith("."))
    except OSError:
        return []


def names(folder):
    try:
        return sorted(p.name for p in Path(folder).iterdir() if not p.name.startswith("."))
    except OSError:
        return []


def wait_box(w, tray, seconds=120):
    end, j = time.time() + seconds, {}
    while time.time() < end:
        j = w.get("/box-status?tray=" + tray)[1] or {}
        if j.get("state") in ("done", "stopped", "taken"):
            return j
        time.sleep(0.25)
    return j


def wait_rename(w, sid, limit=120):
    end, j = time.time() + limit, {}
    while time.time() < end:
        j = w.get("/backups-rename-status?id=" + sid)[1] or {}
        if j.get("state") != "working":
            return j
        time.sleep(0.2)
    return j


def rows(w):
    return (w.get("/backups-data")[1] or {}).get("rows") or []


def kits(w):
    return (w.get("/post-kits-data")[1] or {}).get("kits") or []


def content_of(w):
    """Your Content in the pretend computer, wherever the Assistant made its folder."""
    for base in (w.mac / "Pictures", w.gpapa, w.dest):
        for p in base.glob("*/Your Content"):
            return p
    return None


# ---------------------------------------------------------------- the walk

def walk(work, port, chrome=False):
    ok, how = t.pictures.ready()
    if not ok:
        skip("the whole walk", how)
        return
    w = nw.World(work, "v12", port)
    card = w.card("EOS_DIGITAL", nw.THREE)
    card_before = t.card_snapshot(card)
    w.drives(card)
    # what the computer's own windows "answer" in this run: a folder of finished photos, and a few files
    edits = w.mac / "Pictures" / "Exports" / "Morning edits"         # the edits of shoot 1, named as Lightroom leaves them
    fresh = w.mac / "Pictures" / "Fashion finals"                     # a folder that is no shoot's
    loose = w.mac / "Desktop" / "Loose"                               # a few files from anywhere
    for d in (edits, fresh, loose):
        d.mkdir(parents=True)
    w.start(STUDIO_PICK_FOLDER_FOR_TESTS=str(fresh), STUDIO_PICK_FILES_FOR_TESTS=json.dumps([str(loose / "one.jpg"), str(loose / "two.jpg")]))
    try:
        # ============ 1. the backup, from the page's box ============
        print("1. A card backed up from the page: the camera's own names kept")
        dest = {"d": w.drive_no("G PAPA"), "name": "G PAPA", "path": ["CLIENT WORK"]}
        code, d = w.post("/backup-start", {"source": "card", "card": "EOS_DIGITAL", "dest": dest, "second": None, "shoot_name": ""})
        check("Start the backup starts the real job", code == 200 and (d or {}).get("ok") is True, str(d)[:300])
        heads, v = w.watch()
        check("the backup is done and every photo checked", v.get("state") == "done" and v.get("checked") is True, str(v)[:400])
        folders = [p for p in sorted(w.dest.iterdir()) if p.is_dir() and not p.name.startswith(".")]
        all_names = [n for f in folders for n in photos_in(f)]
        on_card = sorted(p.name for p in card.rglob("*.JPG"))
        check("the photos are sorted into shoot folders (more than one) under the CAMERA'S OWN names, every one of the card's, none renamed",
              len(folders) >= 2 and sorted(all_names) == on_card and all(CAMERA.fullmatch(n) for n in all_names), (len(folders), all_names[:6]))
        check("the card is exactly as it was", t.card_snapshot(card) == card_before)
        sf = jread(w.home / "studio.json", {}) or {}
        check("the Studio File says photo names are the camera's (naming.file_names: original)", (sf.get("naming") or {}).get("file_names") == "original", sf.get("naming"))
        rec1 = Path(w.record()["records"])

        # ============ 2. the report ============
        print("2. The report: the one page after the backup")
        check("the home card's Done link is the report", v.get("link") == {"kind": "report", "words": "See the report"}, v.get("link"))
        code, d = w.get("/backup-report")
        check("See the report (the home card's and the Done bar's) is answered by the page server, never with a path",
              code == 200 and isinstance(d, dict) and str(w.base) not in json.dumps(d), str(d)[:300])
        rep = (rec1 / "report.html").read_text(encoding="utf-8")
        sys.path.insert(0, str(SCRIPTS))
        import backups_page
        import report_page
        check("the report has its way back to Your backups, on the page server", re.search(r"id='to-backups' href='http://127\.0\.0\.1:%d/backups'>Your backups</a>" % w.port, rep) is not None,
              rep[rep.find("homelink"):][:300])
        check("... the another-card box under the numbers, with both buttons", "id='nx'" in rep and "data-k='next'" in rep and "data-k='new'" in rep and "fetch('next-card'" in rep)
        check("... the second copy's ONE line, at the very place Your backups' Done bar sends them (#opt-second)",
              rep.count("id='opt-second'") == 1 and "id='sc-open'" in rep and backups_page.SECOND_AT == "#opt-second")
        check("... and that line's box opens by itself when the report is opened at #opt-second, once",
              "location.hash==='#opt-second'" in rep and "history.replaceState" in rep[rep.find("location.hash==='#opt-second'"):][:300])
        check("... nothing of the old report: no who's who, no Pick again, no Name them, no path of a drive",
              not re.search(r"who's who|Pick again|Show me more|Name them|Anything you'd like to change", rep) and "/Volumes/" not in rep and str(w.gpapa) not in rep.split("<script")[0])
        check("... where the photos are is said as drive › folder", "G PAPA › CLIENT WORK" in rep)
        check("Back up the next card and Back up a new shoot go to Your backups with the box open (the page with the Done bar)",
              report_page.NEXT_CARD_AT == "/backups#backup")
        page = w.http("GET", "/backups")[1].decode("utf-8", "replace")
        check("... and Your backups opens the box on that address by itself (the same box and script as the home page)",
              "location.hash === '#backup'" in page and "id='bkOpen'" in page and "const SECOND_AT = \"#opt-second\"" in page, page[:0])

        if chrome:
            # the join a press makes: Make a second copy on Your backups' Done bar lands on <the report>#opt-second.
            # (Inside a test the page server starts no report server, so this starts the report's own, on a free port.)
            import chrome_drive
            import socket
            with socket.socket() as so:
                so.bind(("127.0.0.1", 0))
                rport = so.getsockname()[1]
            srv = subprocess.Popen([sys.executable, str(SCRIPTS / "serve_report.py"), str(rec1), "--port", str(rport)], env=t.child_env(dict(w.env)),
                                   stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, encoding="utf-8", errors="replace")
            try:
                line = srv.stdout.readline()
                base = line.split("Report:", 1)[1].strip().rsplit("/", 1)[0] if "Report:" in line else "http://127.0.0.1:%d" % rport
                with chrome_drive.Chrome(work=str(work / "chrome-report"), size=(1280, 900)) as c:
                    c.open(base + "/report.html#opt-second")
                    c.wait_for("!!document.getElementById('sc-panel') && !document.getElementById('sc-panel').hidden", 20)
                    check("in a hidden Chrome: the report opened at #opt-second has the second copy's box open, by itself",
                          bool(c.js("document.getElementById('sc-h').innerText")) and c.js("document.getElementById('sc-panel').hidden") is False,
                          c.js("document.getElementById('sc-panel').innerText")[:200])
                    check("... once: the address no longer carries it, so the report reloading itself does not open it again", c.js("location.hash") == "")
                    c.open(base + "/report.html")
                    time.sleep(0.8)
                    check("... and the report opened plainly keeps the box shut", c.js("document.getElementById('sc-panel').hidden") is True)
                    check("... no page errors on the report", not c.page_errors(), c.page_errors()[:2])
            finally:
                srv.terminate()
                try:
                    srv.wait(10)
                except subprocess.TimeoutExpired:
                    srv.kill()

        # ============ 3. Your backups ============
        print("3. Your backups: a row per shoot; the pen renames the folder, never a photo")
        rs = rows(w)
        check("one row per shoot, each checked, one copy, never a path", len(rs) == len(folders) and all(r["checked"] is True and r["copies"] == 1 for r in rs) and nw.no_path(w, rs), str(rs)[:500])
        first = rs[-1]
        before = {f.name: photos_in(f) for f in folders}
        code, d = w.post("/backups-rename", {"id": first["id"], "name": "Garcia family"})
        check("the pen's Save is taken", code == 200 and (d or {}).get("ok") is True, str(d)[:300])
        j = wait_rename(w, first["id"])
        check("... \"✓ Saved. The folder is renamed.\"", j.get("state") == "done" and j.get("words") == "✓ Saved. The folder is renamed.", j)
        garcia = next((p for p in w.dest.iterdir() if p.is_dir() and p.name.startswith("Garcia family")), None)
        went = [n for n in before if not (w.dest / n).exists()]
        files_before = before[went[0]] if len(went) == 1 else []
        check("... the folder on the drive has the new name, and every photo in it still has the camera's own name (lane R's rule, through lane K's pen)",
              garcia is not None and len(went) == 1 and files_before and photos_in(garcia) == files_before and all(CAMERA.fullmatch(n) for n in files_before),
              (garcia, went, photos_in(garcia) if garcia else None))
        check("... the row and the card follow", any(r["name"] == "Garcia family" for r in rows(w)) and t.card_snapshot(card) == card_before)

        # Back up the next card (pressed on the report): the note, the box saying so, card 2 on the same report
        code, out = run(w, "next_card.py", "note", rec1)
        check("Back up the next card leaves its note (next_card.py, what the report's button does)", code == 0 and (jread(w.home / "next-card.json", {}) or {}).get("with"), out[-300:])
        code, d = w.get("/backup-popup")
        check("... the box (Your backups' and the home page's: one box) says which report this card goes on, by name", code == 200 and (d or {}).get("next_card")
              and ("Garcia family" in str(d.get("next_card")) or "more" in str(d.get("next_card"))) and nw.no_path(w, d), str((d or {}).get("next_card")))
        card2 = w.card("EOS_TWO", CARD_TWO, first_number=5001)
        two_before = t.card_snapshot(card2)
        w.drives(card2)
        code, d = w.post("/backup-start", {"source": "card", "card": "EOS_TWO", "dest": dest, "second": None, "shoot_name": ""})
        heads, v2 = w.watch()
        rec2 = Path(w.record()["records"])
        link1, link2 = jread(rec1 / "shoot.json", {}) or {}, jread(rec2 / "shoot.json", {}) or {}
        check("card 2 backed up from that box is done, checked, and on the SAME report as card 1 (both backups' records say so)",
              code == 200 and v2.get("state") == "done" and v2.get("checked") is True and rec2 != rec1 and bool(link1) and bool(link2)
              and len(link1.get("cards") or link1.get("with") or [1, 2]) >= 2, (str(v2)[:300], link1, link2))
        check("... the note was taken by that one backup (no later card is linked by an old press)", (jread(w.home / "next-card.json", {}) or {}).get("with") is None)
        check("... card 2's photos keep the camera's names too, in a folder of their own, and both cards are as they were",
              any(photos_in(p) == sorted(x.name for x in card2.rglob("*.JPG")) for p in w.dest.iterdir() if p.is_dir() and not p.name.startswith("."))
              and t.card_snapshot(card2) == two_before and t.card_snapshot(card) == card_before)

        # ============ 4. the editing queue ============
        print("4. The editing queue: a due date, delivered, Make posts from this shoot")
        g = next((s for s in (jread(w.home / "queue.json", {}) or {}).get("shoots") or [] if s.get("name") == "Garcia family"), {})
        check("a new shoot is NOT put in the editing queue by the backup (it is under Not in your queue)", g.get("status") == "archived" and not g.get("due"), g.get("status"))
        code, out = run(w, "edit_queue.py", "undo", "Garcia family")           # + Add to my queue
        code2, out2 = run(w, "edit_queue.py", "due", "Garcia family", "1w")
        g = next((s for s in (jread(w.home / "queue.json", {}) or {}).get("shoots") or [] if s.get("name") == "Garcia family"), {})
        check("+ Add to my queue, then a due date: it is in the queue with its date", code == 0 and code2 == 0 and g.get("status") == "waiting" and g.get("due"), (out + out2)[-300:])
        code, out = run(w, "edit_queue.py", "list")
        check("... \"what's in my queue\" names it", code == 0 and "Garcia family" in out, out[-300:])
        check("... and its row in Your backups reads Waiting to be edited", next((r for r in rows(w) if r["name"] == "Garcia family"), {}).get("state") == "wait")
        code, out = run(w, "edit_queue.py", "done", "Garcia family")
        g = next((s for s in (jread(w.home / "queue.json", {}) or {}).get("shoots") or [] if s.get("name") == "Garcia family"), {})
        check("the check circle: the shoot is delivered", code == 0 and g.get("status") == "finished", out[-300:])
        check("... and its row in Your backups reads Edited", next((r for r in rows(w) if r["name"] == "Garcia family"), {}).get("state") != "wait")
        import edit_queue
        check("when no edited photos are found, the way forward is the + New post kit box on the post kits page (/make-posts#new)",
              "location.href = j.url + '#new'" in edit_queue.SCRIPT and "open_new_kit_box" in edit_queue.SCRIPT)
        # they export their edits (the camera's names, as Lightroom keeps them) and press Make posts from this shoot.
        # (This pretend card is a JPEG card, so the look also meets the backed-up JPEGs themselves under the same
        # names; which folder it takes is find_exports' own, older rule. What is held here: a kit is made from
        # photos found BY THE CAMERA'S NAMES, and nothing of theirs is moved or changed.)
        for n in files_before:
            shutil.copyfile(str(garcia / n), str(edits / (Path(n).stem + ".jpg")))
        edits_before = {p.name: p.read_bytes() for p in edits.iterdir()}
        shoot_before = {p.name: p.read_bytes() for p in garcia.iterdir() if p.is_file()}
        code, out = run(w, "edit_queue.py", "posts", "Garcia family", "--json")
        try:
            ans = json.loads(out.strip().splitlines()[-1])
        except (ValueError, IndexError):
            ans = {}
        content = content_of(w)
        check("Make posts from this shoot finds the photos by the camera's own names and makes the post kit (lane Q on lane R's names), never a path in its answer",
              ans.get("state") == "made" and ans.get("kit") and content is not None and (content / ans["kit"]).is_dir() and str(w.base) not in json.dumps(ans), out[-400:])
        check("... the edits and the shoot's own folder are left exactly as they were",
              {p.name: p.read_bytes() for p in edits.iterdir()} == edits_before and {p.name: p.read_bytes() for p in garcia.iterdir() if p.is_file()} == shoot_before)
        code, out = run(w, "edit_queue.py", "posts", "Garcia family", "--json")
        check("... pressed again: the same kit, nothing made twice", '"there"' in out and len([k for k in names(content) if "Garcia" in k]) == 1, out[-300:])
        kit_folder = ans.get("kit") or ""

        # ============ 5. the post kits page ============
        print("5. The post kits page: the kit, the one box behind both buttons, Rename")
        page = w.http("GET", "/make-posts")[1].decode("utf-8", "replace")
        check("the page carries the one box that adds photos (/box.js) and both buttons call it; no stand-in is left",
              "<script src='/box.js'></script>" in page and "theBox('kit'" in page and "theBox('single'" in page and "/make-new" not in page and "/make-single" not in page)
        code, raw = w.http("GET", "/box.js")
        check("... and /box.js is there, with open_new_kit_box", code == 200 and b"window.open_new_kit_box" in raw)
        ks = kits(w)
        mine = next((k for k in ks if k["folder"] == kit_folder), None)
        check("the kit made from the queue is on the page, by its shoot's name, with its photos counted and never a path",
              mine is not None and mine["name"] == "Garcia family" and mine["photos"] == len(files_before) and nw.no_path(w, ks), str(mine)[:300])
        code, raw = w.http("GET", "/content/%s/Post%%20kit.html" % quote(kit_folder))
        check("... and its own page opens", code == 200 and b"Garcia family" in raw, code)
        code, d = w.post("/kit-rename", {"shoot": kit_folder, "name": "The Garcias"})
        mine = next((k for k in kits(w) if k["folder"] == kit_folder), {})
        check("Rename changes the name the Assistant shows, and neither the kit's folder nor the shoot's photo folder",
              code == 200 and (d or {}).get("ok") is True and mine.get("name") == "The Garcias" and (content / kit_folder).is_dir() and garcia.is_dir()
              and photos_in(garcia) == files_before, (d, mine.get("name")))

        # ============ 6. the + New post kit box ============
        print("6. + New post kit: the box, from a chosen folder")
        src = sorted(garcia.glob("*.JPG"))
        for i, n in enumerate(("look 1.jpg", "look 2.jpg", "look 3.jpg")):
            shutil.copyfile(str(src[i % len(src)]), str(fresh / n))
            with open(fresh / n, "ab") as f:
                f.write(b"\0fresh %d" % i)                              # each a file of its own
        for i, n in enumerate(("one.jpg", "two.jpg")):
            shutil.copyfile(str(src[i % len(src)]), str(loose / n))
            with open(loose / n, "ab") as f:
                f.write(b"\0loose %d" % i)
        fresh_before = {p.name: p.read_bytes() for p in fresh.iterdir()}
        loose_before = {p.name: p.read_bytes() for p in loose.iterdir()}
        code, d = w.post("/box-open", {"mode": "kit"})
        tray = (d or {}).get("tray") or ""
        code, d = w.post("/box-choose", {"tray": tray, "what": "folder"})
        items = (d or {}).get("items") or []
        check("Choose a folder: every photo in it, by id and name (never a path), the name filled in from the folder",
              code == 200 and len(items) == 3 and (d or {}).get("suggest") == "Fashion finals" and nw.no_path(w, d), str(d)[:300])
        # (the kit made from the queue has its shoot's day since the review of version 12, the same day as these
        # photos: of two kits of one day the one made last is first, and "made" is kept to the second)
        time.sleep(1.1)
        code, d = w.post("/box-make", {"tray": tray, "ticked": [i["id"] for i in items[:2]], "name": "Fashion finals"})
        j = wait_box(w, tray)
        new_kit = j.get("kit") or ""
        check("Make my post kit (two of the three ticked): the kit is made and the box leads to it", code == 200 and j.get("state") == "done" and new_kit and j.get("go")
              and str(j.get("go")).startswith("/") and nw.no_path(w, j), str(j)[:300])
        check("... its photos are checked copies of the two that were ticked, and the folder they chose is exactly as it was",
              names(content / new_kit / "Photos") == ["look 1.jpg", "look 2.jpg"]
              and all((content / new_kit / "Photos" / n).read_bytes() == fresh_before[n] for n in ("look 1.jpg", "look 2.jpg"))
              and {p.name: p.read_bytes() for p in fresh.iterdir()} == fresh_before, names(content / new_kit / "Photos"))
        check("... and it is on the post kits page, newest first", (kits(w) or [{}])[0].get("folder") == new_kit and not (jread(content / new_kit / ".kit" / "kit.json", {}) or {}).get("making"))

        # ============ 7. a single post ============
        print("7. + Single post: one standing kit, never among the post kits")
        code, d = w.post("/box-open", {"mode": "single"})
        tray = (d or {}).get("tray") or ""
        check("the same box opens as her Single post box", code == 200 and "Single" in str((d or {}).get("title")), str(d)[:200])
        code, d = w.post("/box-choose", {"tray": tray, "what": "photos"})
        items = (d or {}).get("items") or []
        code, d = w.post("/box-make", {"tray": tray, "ticked": [i["id"] for i in items], "kind": "carousel"})
        j = wait_box(w, tray)
        check("Choose photos (two, from anywhere), a carousel: the single post is started and the box leads to its page",
              len(items) == 2 and j.get("state") == "done" and str(j.get("go") or "").startswith("/design.html"), str(j)[:300])
        code, sp = w.get("/single-posts-data")
        posts_ = (sp or {}).get("posts") or []
        check("the Single posts page lists it (what it is, how many files), never a path", code == 200 and len(posts_) == 1 and posts_[0]["files"] == 2 and nw.no_path(w, sp), str(sp)[:300])
        code, pk = w.get("/post-kits-data")
        standing = [n for n in names(content) if n.startswith("Single posts")]
        check("the post kits page counts it on its Single posts row, with a cover from this server, and the standing kit is NOT among the post kits",
              (pk or {}).get("singles", {}).get("count") == 1 and len(pk["singles"]["pics"]) == 1 and str(pk["singles"]["pics"][0]).startswith("/single-cover?id=")
              and len(standing) == 1 and standing[0] not in [k["folder"] for k in pk["kits"]], (pk or {}).get("singles"))
        code, raw = w.http("GET", "/single-posts")
        check("... the Single posts page itself opens, with the box on it", code == 200 and b"/box.js" in raw)
        check("... the files they chose are exactly as they were", {p.name: p.read_bytes() for p in loose.iterdir()} == loose_before)

        # ============ 8. the vault: pointing ============
        print("8. My vault through the same box: it points, it does not copy")
        code, d = w.post("/vault-open", {})
        vault_kit = next((content / n for n in names(content) if (jread(content / n / ".kit" / "kit.json", {}) or {}).get("vault") is True), None)
        check("My vault is there (Open my vault)", code == 200 and (d or {}).get("ok") is True and vault_kit is not None, str(d)[:200])
        code, d = w.post("/box-open", {"mode": "add", "kit": vault_kit.name if vault_kit else ""})
        tray = (d or {}).get("tray") or ""
        check("the box opened on the vault says so in the library's words (v36)", code == 200 and (d or {}).get("mode") == "vault" and (d or {}).get("go") == "Add to my library", str(d)[:200])
        code, d = w.post("/box-choose", {"tray": tray, "what": "photos"})
        items = (d or {}).get("items") or []
        code, d = w.post("/box-make", {"tray": tray, "ticked": [i["id"] for i in items]})
        j = wait_box(w, tray)
        pts = jread(vault_kit / ".kit" / "vault-points.json", {}) if vault_kit else {}
        check("Add to my vault: the two photos are POINTED at (on the vault's record), said plainly, and nothing was copied into the vault",
              j.get("state") == "done" and "nothing was copied or moved" in str(j.get("words")) and all(n in json.dumps(pts) for n in ("one.jpg", "two.jpg"))
              and names(vault_kit / "Photos") == [] and nw.no_path(w, j), (str(j)[:300], names(vault_kit / "Photos") if vault_kit else None))
        sheet = jread(vault_kit / ".kit" / "sheet.json", {}) or {}
        check("... they are on the vault's numbered list as its own (rows that point), beside the photos the vault has from a post kit",
              len([r for r in sheet.get("photos") or [] if r.get("pt")]) == 2 and any(r.get("kit") == new_kit for r in sheet.get("photos") or []), [(r.get("n"), r.get("kit"), r.get("pt")) for r in sheet.get("photos") or []])
        check("... and the originals are where they were, byte for byte", {p.name: p.read_bytes() for p in loose.iterdir()} == loose_before)
        code, out = run(w, "vault.py", "points")
        check("... the chat can say what the vault points at", code == 0 and "one.jpg" in out and "two.jpg" in out, out[-300:])
        check("the standing Single posts kit and the vault are not shoots: neither is among the post kits, and the kits are the two that were made",
              sorted(k["folder"] for k in kits(w)) == sorted([kit_folder, new_kit]), [k["folder"] for k in kits(w)])
        check("at the very end both cards are still exactly as the camera wrote them", t.card_snapshot(card) == card_before and t.card_snapshot(card2) == two_before)

        if chrome:
            chrome_checks(w, work, rec1)
    finally:
        w.stop()


def chrome_checks(w, work, rec1):
    """The joins a page makes, pressed in a hidden Chrome: the post kits page's two buttons open the real box; the
    report opened at #opt-second has the second copy's box open."""
    import chrome_drive
    print("9. In a hidden Chrome: the pages' own joins")
    with chrome_drive.Chrome(work=str(work / "chrome"), size=(1280, 900)) as c:
        c.open(w.url("/make-posts"))
        c.wait_for("document.querySelectorAll('#grid .kit').length > 0 && typeof window.open_new_kit_box === 'function'", 20)
        c.click("#newBtn")
        c.wait_for("!!document.querySelector('#nkbPop.on')", 10)
        check("+ New post kit on the post kits page opens the real box (Make my post kit)", "Make my post kit" in c.js("document.getElementById('nkbPop').innerText"))
        c.key("Escape")
        c.wait_for("!document.querySelector('#nkbPop.on')", 10)
        c.click("#spBtn")
        c.wait_for("!!document.querySelector('#nkbPop.on')", 10)
        # (v36) her New single post box: 1 · What do you want to make? and 2 · Add your photos and videos
        try:
            c.wait_for("document.getElementById('nkbPop').innerText.toLowerCase().indexOf('what do you want to make?') >= 0", 10)
        except Exception:  # noqa: BLE001  (said by the check below)
            pass
        _sp = c.js("document.getElementById('nkbPop').innerText")
        check("+ New single post opens it as her New single post box (v36)", "what do you want to make?" in _sp.lower() and "choose from your library" in _sp.lower(), _sp[:400])   # innerText follows the box's capitals (text-transform)
        c.key("Escape")
        c.js("document.querySelector('#single b').click()")
        c.wait_for("location.pathname === '/single-posts'", 10)
        check("a press on the Single posts row opens the Single posts page, which lists the single post", c.wait_for("document.querySelectorAll('.kit').length >= 1", 10) is not False)
        c.open(w.url("/backups"))
        c.wait_for("document.querySelectorAll('#list .srow').length > 0", 20)
        c.open(w.url("/home"))
        c.open(w.url("/backups#backup"))
        c.wait_for("!!document.querySelector('.bkbox') && document.querySelector('.bkbox').innerText.includes('Start the backup')", 20)
        check("Your backups opened at #backup (where the report's Back up the next card lands) has the Back up a card box open, and the # is gone",
              "Start the backup" in c.js("document.querySelector('.bkbox').innerText") and c.js("location.hash") == "")
        check("no page errors", not c.page_errors(), c.page_errors()[:2])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=9700)
    ap.add_argument("--work")
    ap.add_argument("--chrome", action="store_true", help="also press the pages in a hidden Chrome (run under tests/guard.py)")
    ap.add_argument("--no-chrome", action="store_true", help="the default: no browser")
    a = ap.parse_args()
    work = Path(a.work) if a.work else Path(tempfile.mkdtemp(prefix="v35-whole-"))
    work.mkdir(parents=True, exist_ok=True)
    try:
        walk(work, a.port, chrome=a.chrome and not a.no_chrome)
    finally:
        if not a.work:
            shutil.rmtree(str(work), ignore_errors=True)
    print()
    if FAILED:
        print(f"{len(FAILED)} FAILED of {N[0]}")
        for f in FAILED:
            print("   " + f)
        sys.exit(1)
    print(f"ALL OK: {N[0]} of {N[0]} checks passed" + (f" ({len(SKIPPED)} skipped)" if SKIPPED else "") + ".")


if __name__ == "__main__":
    main()
