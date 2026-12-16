#!/usr/bin/env python3
"""Your backups as a list of shoots by month, and the report as the one page after a backup (Nicole's v35,
sections 5 and 6; screenshots 05, 06a, 06b; her mock-ups/backups.html).

    python3 tests/backups_v35_check.py                    the words, what the page reads, the routes, a real rename,
                                                          Card 2 is in (same shoot) through the real job
    /usr/bin/lockf -t 5400 <the shared chrome.lock> python3 tests/guard.py 3000 python3 tests/backups_v35_check.py --chrome
                                                          also the page itself in a hidden Chrome
        [--only units,whole] [--port 9940] [--work <a folder to keep>]

What it holds:
  * the words: hers whole (compared with her backups.html both ways when her pack is on this computer), "the
    Assistant", "backed up" where her mock-up says "in your editing queue", her "Optional. Leave it blank..." line
    gone from the box and "What would you like to name this shoot?" kept;
  * the rows the page is given: ONE PER SHOOT, newest backup first; "checked" only when that backup's own records
    say every copy was checked (never a sample, never one with a problem, never one that did not finish); two
    copies only when the second copy was checked too; a clip never counted as a photo; the cards of one shoot;
    a shoot on a drive that is not plugged in; where backups go as a drive and folder NAMES; never a path;
  * the home card's Done link opens the REPORT (never Name your shoots), and nothing links to that page any more,
    while its own address still answers;
  * a rename from a row, through the one rename job: the folder on the drive really renamed, the queue and the
    backup's records following, the card exactly as it was; and every refusal by request (another website, a
    field too many, an empty or too long name, a shoot it does not know, a name that is taken), nothing changed;
  * Card 2 is in (same shoot): the box's Start with {"with": {"job": true}} runs the REAL job with night.py --with,
    and both cards are on one report (shoot.json in both backups' records); refused in plain words when there is
    no finished backup to go with, or when the job does not know the word (never started on its own instead);
  * in a HIDDEN Chrome (--chrome): her heading and line, the Saving to line, the search and the filter, the month
    headings, a row's every part, the pen with its own Save and "✓ Saved. The folder is renamed." beside it, the
    Done bar in her words with See the report / Make a second copy / Card 2 is in (same shoot) / Close, the SAME
    box as the home page opening from + Back up a card, Change and Card 2, and phone width.

Everything is pretend: a scratch STUDIO_HOME, drives and cards that are temp folders named in
STUDIO_DRIVES_FOR_TESTS, whole pretend backups made by the real job, no window on the screen, nothing of the real
~/.studio, no /Volumes. Python 3.9, standard library only.
"""
import argparse
import importlib
import json
import os
import re
import shutil
import sys
import tempfile
import time
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import nov23_whole_check as nw  # noqa: E402  (its pretend computer; it also points STUDIO_HOME at a scratch folder first)
import home_base_check as hbc  # noqa: E402  (its pretend backups in every state, and how her pages are read)
t = nw.t
SCRIPTS = nw.SCRIPTS
FAILED, SKIPPED, N = [], [], [0]
D5 = datetime(2026, 6, 4)
CARD_TWO = [(D5.replace(hour=18), 3)]
SHOT = [False]              # --shot: keep pictures of the page in the work folder (use with --work)


def check(what, ok, detail=""):
    N[0] += 1
    print(("  ok    " if ok else "  FAIL  ") + what + ("" if ok or not detail else f"\n        {str(detail)[-1100:]}"), flush=True)
    if not ok:
        FAILED.append(what)
    return bool(ok)


def skip(what, why):
    SKIPPED.append(what)
    print(f"  SKIP  {what}: {why}", flush=True)


def jread(p, default=None):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def her_pack():
    for r in hbc.her_roots():
        for f in sorted(r.glob("nicole-handoff-v35-*/*/mock-ups/backups.html")):
            return f.parent.parent
    return None


# ---------------------------------------------------------------- the words, the rows, the page as written

def unit_checks(work):
    print("The words, the rows and the page as it is written")
    home = work / "units-home"
    home.mkdir(parents=True)
    os.environ["STUDIO_HOME"] = str(home)
    os.environ["STUDIO_DRIVES_FOR_TESTS"] = str(work / "units-drives.json")
    (work / "units-drives.json").write_text("[]", encoding="utf-8")
    sys.path.insert(0, str(SCRIPTS))
    for m in ("backups_page", "backup_popup", "home_base", "home", "studio_file", "edit_queue", "name_shoots"):
        if m in sys.modules:
            importlib.reload(sys.modules[m])
    import backup_popup
    import backups_page as bp
    import home_base
    check("the test's own scratch home, never the real one", Path(bp.HOME) == home and Path(home_base.HOME) == home and ".studio" not in str(bp.HOME))

    # ---- the words
    every = list(bp.WORDS.values()) + list(bp.OUR_WORDS.values())
    check("\"the Assistant\", never \"your assistant\" or Claude, on the page", not any(re.search(r"your assistant|\bClaude\b", x, re.I) for x in every))
    check("nothing on the page says a new shoot is in the editing queue (her Nov 23 answer: new shoots go to Your backups)",
          not any("in your editing queue" in x for x in every) and "backed up" in bp.OUR_WORDS["done_many"] and "backed up" in bp.OUR_WORDS["done_one"])
    check("the Done bar's buttons, in her words", [bp.W(k) for k in ("see_report", "make_second", "card_2", "close")]
          == ["See the report", "Make a second copy", "Card 2 is in (same shoot)", "Close"])
    check("... and its headline: \"Done.\" and \"Every photo checked. Safe to format your card.\"", bp.W("done") == "Done." and bp.W("done_checked") == "Every photo checked. Safe to format your card.")
    pw = backup_popup.page_words()
    check("the box: her \"Optional. Leave it blank...\" line is gone; \"What would you like to name this shoot?\" stays",
          "who_note" not in pw and not any("Leave it blank" in str(v) for v in pw.values()) and pw["who_label"] == "What would you like to name this shoot?"
          and "who_note" not in backup_popup.JS)
    check("the box no longer knows \"Name them\" / \"Name it\"", "name_them" not in pw and "name_it" not in pw and "Name them" not in backup_popup.JS and "BNAME" not in backup_popup.script())
    pack = her_pack()
    if pack is None:
        skip("her words compared with her backups.html", "her v35 pack is not on this computer")
    else:
        raw = (pack / "mock-ups" / "backups.html").read_text(encoding="utf-8")
        notes = (pack / "UPDATE-v35.md").read_text(encoding="utf-8")
        hers = hbc.norm(re.sub(r"<[^>]+>", " ", raw.replace("&amp;", "&"))) + " " + hbc.norm(hbc.untag(raw)) + " " + hbc.norm(notes)
        hers_flat = re.sub(r"\$\{[^}]*\}", " ", hers)
        missing = []
        for k, v in bp.WORDS.items():
            for piece in hbc.pieces(v):
                if piece not in hers and piece not in hers_flat and piece.replace("’", "'") not in hers:
                    missing.append((k, piece))
        # three of hers are built by her script from parts, or shortened by the template's gaps
        allowed = {"shot", "from_cards", "job_backing", "rename_aria", "no_match"}
        missing = [m for m in missing if m[0] not in allowed]
        check("every line of hers on the page is in her backups.html or her v35 notes, word for word", not missing, missing)
        mine = " ".join(hbc.norm(hbc.untag(x)) for x in list(bp.WORDS.values()) + list(bp.OUR_WORDS.values()) + list(pw.values())
                        + list(home_base.WORDS.values()) + ["THE ASSISTANT", "by Horizon Found"]).replace("\u2019", "'")
        shown = [x.replace("\u2019", "'") for x in hbc.shown_text(raw)]
        left = []
        for line in shown:
            if line in bp.HERS_NOT_OURS or line in mine:
                continue
            # her example names and numbers (a card, a drive, a folder), and the box's own lines with a gap in them
            if re.fullmatch(r"(EOS_DIGITAL|G PAPA|▰ CLIENT WORK|CLIENT WORK|About 181 files|Big Kahuna|EOS_DIGITAL is in\.|→|×|▭|▬|1|2|3|·)", line):
                continue
            if all(p in mine for p in re.split(r"\s*(?:G PAPA › CLIENT WORK|CLIENT WORK|Shoot name_Date|Big Kahuna|EOS_DIGITAL)\s*", line) if len(p) > 2):
                continue
            left.append(line)
        check("every line her page shows is one of ours, whole (but for her example names and the lines named in HERS_NOT_OURS)", not left, left)

    # ---- the rows
    groups = [
        {"added": "2026-11-13T18:00:00", "backups": [{"added": "2026-11-13T18:00:00", "known": True, "safe": True, "second": True, "sample": False, "card_no": 1, "shoots": [
            {"id": "a1", "name": "Aurora", "shot": "2026-10-14", "count": 56, "clips": 0, "status": "finished", "thumbs": ["queue-thumbs/a1/0.jpg"], "drive": None, "plugged": True, "found": True},
            {"id": "a2", "name": "Patio", "shot": "2026-07-13", "count": 1, "clips": 0, "status": "archived", "thumbs": [], "drive": None, "plugged": True, "found": True}]}]},
        {"added": "2026-11-20T10:30:00", "backups": [
            {"added": "2026-11-20T10:00:00", "known": True, "safe": True, "second": False, "sample": False, "card_no": 1, "shoots": [
                {"id": "k1", "name": "Katie", "shot": "2026-08-20", "count": 100, "clips": 2, "status": "waiting", "thumbs": [], "drive": None, "plugged": True, "found": True}]},
            {"added": "2026-11-20T10:30:00", "known": True, "safe": True, "second": False, "sample": False, "card_no": 2, "shoots": [
                {"id": "k2", "name": "Katie details", "shot": "2026-08-20", "count": 0, "clips": 4, "status": "archived", "thumbs": [], "drive": None, "plugged": True, "found": True}]}]},
        {"added": "2026-10-02T09:00:00", "backups": [{"added": "2026-10-02T09:00:00", "known": True, "safe": None, "second": False, "sample": True, "card_no": 1, "shoots": [
            {"id": "s1", "name": "Sample", "shot": None, "count": 3, "clips": 0, "status": "archived", "thumbs": [], "drive": None, "plugged": True, "found": True}]}]},
        {"added": "2026-10-01T09:00:00", "backups": [{"added": "2026-10-01T09:00:00", "known": True, "safe": False, "second": True, "sample": False, "card_no": 1, "shoots": [
            {"id": "p1", "name": "Trouble", "shot": "2026-09-30", "count": 9, "clips": 0, "status": "archived", "thumbs": [], "drive": None, "plugged": True, "found": True}]}]},
        {"added": "2026-09-01T09:00:00", "backups": [{"added": "2026-09-01T09:00:00", "known": False, "safe": None, "second": False, "sample": False, "card_no": 1, "shoots": [
            {"id": "u1", "name": "Iceland", "shot": "2026-08-30", "count": 880, "clips": 0, "status": "archived", "thumbs": [], "drive": "Big Kahuna", "plugged": False, "found": False}]}]},
    ]
    rows = bp.rows(groups)
    by = {r["id"]: r for r in rows}
    check("one row per shoot, the newest backup first, then by the day it was shot", [r["id"] for r in rows] == ["k1", "k2", "a1", "a2", "s1", "p1", "u1"], [r["id"] for r in rows])
    check("\"checked\" only when the backup's own records say so: a sample is not, a backup with a problem is not, one that can't be read says nothing",
          by["a1"]["checked"] is True and by["s1"]["checked"] is None and by["s1"]["sample"] is True and by["p1"]["checked"] is False and by["u1"]["checked"] is None, by)
    check("two copies only when the second copy was checked too; one copy otherwise; none said for a backup that is not checked",
          by["a1"]["copies"] == 2 and by["k1"]["copies"] == 1 and by["p1"]["copies"] is None and by["s1"]["copies"] is None and by["u1"]["copies"] is None)
    check("the cards of one shoot: each row says how many cards, and which card it is", (by["k1"]["cards"], by["k1"]["card_no"], by["k2"]["cards"], by["k2"]["card_no"]) == (2, 1, 2, 2)
          and by["a1"]["cards"] == 0 and by["a1"]["card_no"] == 0, by["k1"])
    check("a delivered shoot is Edited; one in the queue, and one backed up and not in it, are Waiting to be edited",
          (by["a1"]["state"], by["k1"]["state"], by["a2"]["state"]) == ("done", "wait", "wait"))
    bp.NOT_QUEUED_SAYS_WAITING = False
    check("... and with the switch the other way, a shoot that is not in the queue carries no word", bp.rows(groups)[3]["state"] == "" and {r["id"]: r for r in bp.rows(groups)}["k1"]["state"] == "wait")
    bp.NOT_QUEUED_SAYS_WAITING = True
    check("a clip is counted as a clip", (by["k1"]["count"], by["k1"]["clips"], by["k2"]["count"], by["k2"]["clips"]) == (100, 2, 0, 4))
    check("a shoot on a drive that is not plugged in: named, and it can't be renamed from here", by["u1"]["plugged"] is False and by["u1"]["drive"] == "Big Kahuna" and by["u1"]["can_rename"] is False
          and by["a1"]["can_rename"] is True)

    # ---- the page as written
    page = bp.page_html()
    check("the page: her heading with the accent word, her line, + Back up a card, Back up a folder instead",
          "<h1>Your <em>backups</em></h1>" in page and "Every card you&#x27;ve backed up, newest first." in page and ">+ Back up a card</button>" in page
          and ">Back up a folder instead</button>" in page)
    check("... the search, the two filters, and no column headings", "placeholder='Find a shoot'" in page and ">All</button>" in page and ">Waiting to be edited</button>" in page
          and "colh" not in page and "<th" not in page)
    check("... the home look in ONE block (home.HOME_LOOK), Helvetica, and the box's own styles and markup, the same as the home page's",
          __import__("home").HOME_LOOK in page and backup_popup.CSS in page and backup_popup.box_html() in page and backup_popup.JS in page)
    check("... ← Home goes to the real home page", "class='homelink' href='/home'" in page and "← Home" in page)
    check("... keeps nothing in the browser, and loads nothing from the internet", not re.search(r"localStorage|sessionStorage", bp.JS) and not re.search(r"https?://(?!127\.0\.0\.1)", bp.JS + bp.CSS))
    check("... no path of this computer anywhere in it", str(home) not in page and str(work) not in page and "/Volumes" not in page)
    check("home_base hands the screen over: backups_html() is this page", home_base.backups_html().split("<script>")[0] == page.split("<script>")[0])

    # ---- a job that does not know "the next card of a shoot" is not started on its own
    class Old:
        calls = []

        @staticmethod
        def start(source, dest, second=None, shoot_name=None):
            Old.calls.append(source)
            return {"ok": True}

    try:
        backup_popup._start_job(Old, "/a", "/b", None, None, False, with_="/records")
        refused = None
    except backup_popup.Refused as r:
        refused = r
    check("a job that does not know \"with\": the Start is refused in plain words, and nothing is started on its own",
          refused is not None and refused.code == 409 and "one report" in refused.words and Old.calls == [], refused and refused.words)
    check("... while a plain Start still starts it", backup_popup._start_job(Old, "/a", "/b", None, None, False) == {"ok": True} and Old.calls == ["/a"])

    # ---- the job itself: the backup a card goes with must be there; Try again keeps it
    import backup_job
    src, dst = work / "units-card", work / "units-dest"
    (src / "DCIM").mkdir(parents=True)
    dst.mkdir()
    ans = backup_job.start(src, dst, with_records=work / "no such records")
    check("the job refuses a next card whose first backup can't be found, in plain words, and starts nothing",
          ans.get("ok") is False and "can't find the backup this card goes with" in ans.get("why", "") and not (home / "backup-job.json").exists(), ans)
    stand = work / "units-stand-in.py"
    stand.write_text("import json, os\nfrom pathlib import Path\nHOME = Path(os.environ['STUDIO_HOME'])\n"
                     "def status():\n    try:\n        return json.loads((HOME / 'backup-job.json').read_text(encoding='utf-8'))\n    except (OSError, ValueError):\n        return {'state': 'idle'}\n"
                     "def start(source, dest, second=None, shoot_name=None, as_folder=False, with_records=None):\n"
                     "    (HOME / 'stand-in-call.json').write_text(json.dumps({'source': str(source), 'with': with_records}), encoding='utf-8')\n    return {'ok': True}\n", encoding="utf-8")
    os.environ["STUDIO_BACKUP_JOB_FOR_TESTS"] = str(stand)
    try:
        (home / "backup-job.json").write_text(json.dumps({"state": "problem", "step": "copying", "card": "EOS_DIGITAL", "drive": "G PAPA", "folders": [], "line": "It stopped.",
                                                          "started": datetime.now().isoformat(timespec="seconds"), "finished": datetime.now().isoformat(timespec="seconds"),
                                                          "private": {"source": str(src), "dest": str(dst), "second": None, "shoot_name": None, "is_card": True, "with": "/the/first/records"}}), encoding="utf-8")
        got = backup_popup.again()
        call = jread(home / "stand-in-call.json", {})
        check("Try again on a next card that stopped: started again for the same shoot's report (the record's own \"with\", never the page's)",
              got.get("ok") is True and call == {"source": str(src), "with": "/the/first/records"}, (got, call))
        check("... and what the page is told about that job never holds the records' place", "/the/first/records" not in json.dumps(backup_popup.job_view()))
    finally:
        os.environ.pop("STUDIO_BACKUP_JOB_FOR_TESTS", None)
        backup_popup._PRETEND_JOB.clear()
        for f in ("backup-job.json", "stand-in-call.json"):
            try:
                (home / f).unlink()
            except OSError:
                pass


# ---------------------------------------------------------------- the real thing: backups, a rename, the next card

def fakes(w):
    """More backups in the queue's list, in the states a row has words for (hbc's pretend backups: records and a
    manifest each, an empty folder per shoot), beside the real ones."""
    fw = hbc.World.__new__(hbc.World)
    fw.work, fw.home, fw.place, fw.shoots, fw.records = w.base, w.home, w.dest, [], {}
    fw.backup("a sample", "2026-10-10T09:00:00", [("Sample shoot", "archived", {})], sample={"kept": 3, "of": 9})
    fw.backup("went wrong", "2026-10-09T09:00:00", [("Trouble shoot", "archived", {})], problems=["IMG_0001.CR3: the copy does not match the card"])
    fw.backup("two copies", "2026-09-24T09:00:00", [("Hannah", "finished", {"finished_at": "2026-09-25T10:00:00", "shot": "2026-09-23", "count": 72}),
                                                     (hbc.NASTY, "archived", {})], second=str(w.base / "second" / "x"))
    fw.backup("half second", "2026-09-05T09:00:00", [("Half second shoot", "archived", {})], second=str(w.base / "second" / "half"), second_ok=False)
    fw.backup("clips day", "2026-08-21T09:00:00", [("Clips only", "archived", {"count": 0, "clips": 6}), ("Both kinds", "waiting", {"count": 20, "clips": 4, "due": "2026-12-20"})])
    fw.backup("moved away", "2026-08-07T09:00:00", [("Moved shoot", "archived", {"_moved": True})])
    gone = "/Volumes/%s" % hbc.NO_DRIVE
    fw.shoots.append({"id": "unplugged-1", "name": "Iceland", "shot": "2026-08-04", "due": None, "count": 880, "clips": 0,
                      "folder": gone + "/2026 Iceland", "studio": gone + "/.studio/iceland card", "shoot": "s1", "thumbs": [],
                      "status": "archived", "added": "2026-08-04T09:00:00"})
    fw.shoots.append({"id": "typed-1", "name": "Typed in only", "shot": None, "due": None, "count": None, "folder": None, "studio": None,
                      "shoot": None, "thumbs": [], "status": "waiting", "added": "2026-11-13T19:00:00"})
    q = jread(w.home / "queue.json", {}) or {}
    q.setdefault("shoots", []).extend(fw.shoots)
    (w.home / "queue.json").write_text(json.dumps(q, indent=1), encoding="utf-8")


def data(w):
    code, d = w.get("/backups-data")
    return d or {}


def row(w, name):
    return next((r for r in data(w).get("rows") or [] if r["name"] == name), None)


def wait_rename(w, sid, limit=120):
    end, j = time.time() + limit, {}
    while time.time() < end:
        code, j = w.get("/backups-rename-status?id=" + sid)
        if (j or {}).get("state") != "working":
            return j or {}
        time.sleep(0.2)
    return j or {}


def whole_checks(work, port, chrome=False):
    print("Real backups started from the page: the rows, the report link, a rename from a row, Card 2 is in (same shoot)")
    ok, how = t.pictures.ready()
    if not ok:
        skip("the whole walk", how)
        return None
    w = nw.World(work, "k", port)
    card = w.card("EOS_DIGITAL", nw.THREE)
    before = t.card_snapshot(card)
    w.drives(card)
    w.start()
    try:
        code, d = w.get("/backups-data")
        check("someone brand new: no rows, nowhere saved yet, and that is not called a problem", code == 200 and d["rows"] == [] and d["where"] is None and "problem" not in d, str(d)[:300])
        dest = {"d": w.drive_no("G PAPA"), "name": "G PAPA", "path": ["CLIENT WORK"]}
        code, d = w.post("/backup-start", {"source": "card", "card": "EOS_DIGITAL", "dest": dest, "second": None, "shoot_name": "", "with": {"job": True}})
        check("Card 2 is in with no finished backup to go with: refused in plain words (409), nothing started", code == 409 and d.get("ok") is False and "can't find the backup" in d.get("words", "")
              and w.record() == {}, str(d)[:300])
        code, d = w.post("/backup-start", {"source": "card", "card": "EOS_DIGITAL", "dest": dest, "second": None, "shoot_name": "", "with": {"backup": "x"}})
        check("... and \"with\" is only ever {\"job\": true}: a backup named by the page is refused (400)", code == 400 and w.record() == {}, str(d)[:300])
        code, d = w.post("/backup-start", {"source": "card", "card": "EOS_DIGITAL", "dest": dest, "second": None, "shoot_name": ""})
        check("card 1: Start the backup starts the real job", code == 200 and d.get("ok") is True, str(d)[:400])
        heads, v = w.watch()
        check("card 1 is done and checked", v.get("state") == "done" and v.get("checked") is True and v.get("head") == "Done. Every photo checked.", str(v)[:500])
        check("the Done link is the REPORT (See the report), never Name your shoots", v.get("link") == {"kind": "report", "words": "See the report"}, v.get("link"))
        check("... the job says its shoots by name, and that the next card would be card 2", v.get("shoots") == 3 and len(v.get("names") or []) == 3 and v.get("next_card") == 2
              and nw.no_path(w, v), str(v)[:500])
        page = w.http("GET", "/home")[1].decode("utf-8", "replace")
        # (v41: the button has an arrow)
        check("the home page's card, drawn by the server: Done, with See the report as its link and no \"Name them\"",
              ("data-bk='report'>See the report</button>" in page or "data-bk='report'>See the report \u2192</button>" in page) and "Name them" not in page and "Name it" not in page and "name-shoots" not in page, page[-0:200])
        rec1 = Path(w.record()["records"])
        code, raw = w.http("GET", "/name-shoots.html?backup=" + rec1.name.replace(" ", "%20"))
        check("the Name your shoots page still answers at its own address (an old link works)", code == 200 and b"Name your" in raw)

        d = data(w)
        rows = d.get("rows") or []
        check("Your backups: one row per shoot (3), each checked, one copy, backed up today, never a path",
              len(rows) == 3 and all(r["checked"] is True and r["copies"] == 1 and r["added"] == datetime.now().strftime("%Y-%m-%d") and r["cards"] == 0 for r in rows)
              and nw.no_path(w, d), str(d)[:700])
        check("... where backups go: the drive and the folder as names", d.get("where") == {"drive": "G PAPA", "folders": ["CLIENT WORK"], "here": True}, d.get("where"))
        check("... each row can be renamed, opened and its report seen (its folder is there)", all(r["can_rename"] and r["plugged"] and r["found"] for r in rows))
        check("... a new shoot is not in the editing queue, and still reads Waiting to be edited (the switch)", all(r["state"] == "wait" for r in rows)
              and all(s.get("status") != "waiting" for s in jread(w.home / "queue.json")["shoots"]))

        # ---- a rename from a row
        first = rows[-1]
        folders0 = sorted(p.name for p in w.dest.iterdir() if p.is_dir() and not p.name.startswith("."))
        tree0 = nw.shoots_tree(w.dest)
        for label, body, want in (
                ("a field too many", {"id": first["id"], "name": "X", "path": "/tmp"}, 400),
                ("no name", {"id": first["id"], "name": "   "}, 400),
                ("a name of 61 letters", {"id": first["id"], "name": "x" * 61}, 400),
                ("a name that is not text", {"id": first["id"], "name": 5}, 400),
                ("a shoot it does not know", {"id": "nobody-9", "name": "X"}, 404)):
            code, j = w.post("/backups-rename", body)
            check(f"rename refused: {label} ({want}), in plain words", code == want and j.get("ok") is False and j.get("words") and nw.no_path(w, j), (code, j))
        code, raw = w.http("POST", "/backups-rename", raw=json.dumps({"id": first["id"], "name": "Evil"}).encode(), headers=dict(nw.JSON_H, Origin="http://evil.example"))
        check("rename refused: another website (403)", code == 403, (code, raw[:120]))
        code, raw = w.http("GET", "/backups-data", headers={"Sec-Fetch-Site": "cross-site"})
        check("the rows are for the page only: another website is refused (403)", code == 403, code)
        code, raw = w.http("GET", "/backups-data", headers={"Host": "evil.example"})
        check("... and any other Host", code in (400, 403, 404), code)
        other = rows[0]["name"]
        code, j = w.post("/backups-rename", {"id": first["id"], "name": other})
        check("rename refused: a name another shoot of the backup has (they would share a folder), in plain words", code == 200 and j.get("ok") is False and other in j.get("words", ""), j)
        check("... and after every refusal nothing on the drive moved", nw.shoots_tree(w.dest) == tree0)
        code, j = w.post("/backups-rename", {"id": first["id"], "name": first["name"]})
        check("the name it already has: nothing to do, nothing started", j == {"ok": True, "state": "same"}, j)
        code, j = w.post("/backups-rename", {"id": first["id"], "name": "  Aurora   Family "})
        check("Save: the rename job is started (the one rename job there already is)", code == 200 and j == {"ok": True, "state": "working"}, j)
        j = wait_rename(w, first["id"])
        check("... and ends \"✓ Saved. The folder is renamed.\"", j.get("state") == "done" and j.get("words") == "✓ Saved. The folder is renamed.", j)
        folders1 = sorted(p.name for p in w.dest.iterdir() if p.is_dir() and not p.name.startswith("."))
        new_folder = [f for f in folders1 if f not in folders0]
        check("the folder on the drive is really renamed (one folder, named the usual way), and nothing else", len(new_folder) == 1 and new_folder[0].startswith("Aurora Family")
              and len(folders1) == len(folders0), (folders0, folders1))
        r2 = row(w, "Aurora Family")
        check("the row follows: its new name, the same shoot, still checked", r2 is not None and r2["id"] == first["id"] and r2["checked"] is True and r2["found"] is True, r2)
        sh = jread(rec1 / "shoots.json")["shoots"]
        check("the backup's own records follow", any(s.get("name") == "Aurora Family" for s in sh), [s.get("name") for s in sh])
        check("no file was lost or changed by the rename (the same photos, by size, under the new folder)",
              sorted(nw.shoots_tree(w.dest).values()) == sorted(tree0.values()))
        code, v = w.get("/backup-job")
        check("the Done bar's names follow the rename", "Aurora Family" in (v.get("names") or []), v.get("names"))
        check("the card is exactly as it was", t.card_snapshot(card) == before)

        # ---- Card 2 is in (same shoot)
        card2 = w.card("CARD_TWO", CARD_TWO, first_number=9001)
        before2 = t.card_snapshot(card2)
        w.drives(card2)
        code, d = w.post("/backup-start", {"source": "card", "card": "CARD_TWO", "dest": {"saved": True}, "second": None, "shoot_name": "", "with": {"job": True}})
        check("Card 2 is in (same shoot): Start with {\"with\": {\"job\": true}} starts the real job", code == 200 and d.get("ok") is True and nw.no_path(w, d), str(d)[:400])
        check("... which was told which backup it goes with by the server, from the last job's own record (never by the page)",
              Path((w.record().get("private") or {}).get("with") or "/x").resolve() == rec1.resolve(), (w.record().get("private") or {}).get("with"))
        heads, v = w.watch()
        check("card 2 is done and checked", v.get("state") == "done" and v.get("checked") is True, str(v)[:500])
        rec2 = Path(w.record()["records"])
        l1, l2 = jread(rec1 / "shoot.json", {}), jread(rec2 / "shoot.json", {})
        check("both cards are on one report: each backup's records list the two cards", len(l1.get("cards") or []) == 2 and len(l2.get("cards") or []) == 2 and rec1 != rec2, (l1, l2))
        check("... and the next card would be card 3", v.get("next_card") == 3, v.get("next_card"))
        rows = data(w).get("rows") or []
        mine = [r for r in rows if r["cards"] == 2]
        # (review of v12: every shoot of card 1 said "from 2 cards", also the ones that are only on card 1)
        check("Your backups: only the shoots that carry on from card 1 to card 2 say \"from 2 cards\": the last shoot of card 1 and card 2's own",
              len(rows) == 4 and len(mine) == 2 and sorted(r["card_no"] for r in mine) == [1, 2]
              and all(r["card_no"] == 0 for r in rows if r["cards"] == 0), [(r["name"], r["cards"], r["card_no"]) for r in rows])
        check("each card's photos stay in a folder of their own (nothing was moved into card 1's folders)",
              len([p for p in w.dest.iterdir() if p.is_dir() and not p.name.startswith(".")]) == 4)
        check("both cards are exactly as they were", t.card_snapshot(card) == before and t.card_snapshot(card2) == before2)

        # ---- more backups, in every state a row has words for
        fakes(w)
        d = data(w)
        by = {r["name"]: r for r in d.get("rows") or []}
        check("a sample backup never says checked", by["Sample shoot"]["checked"] is None and by["Sample shoot"]["sample"] is True and by["Sample shoot"]["copies"] is None, by.get("Sample shoot"))
        check("a backup with a problem never says checked", by["Trouble shoot"]["checked"] is False and by["Trouble shoot"]["copies"] is None, by.get("Trouble shoot"))
        check("two copies only when the second copy was checked too", by["Hannah"]["copies"] == 2 and by["Half second shoot"]["copies"] is None and by["Half second shoot"]["checked"] is False,
              (by.get("Hannah"), by.get("Half second shoot")))
        check("a delivered shoot is Edited", by["Hannah"]["state"] == "done")
        check("a shoot on a drive that is not plugged in is named with its drive; one whose folder was moved is not called unplugged",
              by["Iceland"]["plugged"] is False and by["Iceland"]["drive"] == hbc.NO_DRIVE and by["Moved shoot"]["plugged"] is True and by["Moved shoot"]["found"] is False)
        check("a shoot only typed into the queue is not a backup: no row", "Typed in only" not in by)
        check("the rows are in backup order, newest first", [r["added"] for r in d["rows"]] == sorted((r["added"] for r in d["rows"]), reverse=True))
        check("never a path in what the page is given", nw.no_path(w, d) and "/Volumes" not in json.dumps(d))
        code, j = w.post("/backups-rename", {"id": "unplugged-1", "name": "Iceland trip"})
        check("renaming a shoot whose drive is not plugged in: her plug-it-in line (409)", code == 409 and j.get("words") == "This one's on %s. Plug it in to open it." % hbc.NO_DRIVE, j)
        if chrome:
            chrome_checks(w, work)
    finally:
        w.stop()
    return w


# ---------------------------------------------------------------- the page itself, in a hidden Chrome

ROW = "(n => { const r = [...document.querySelectorAll('.srow')].find(x => x.querySelector('.nm b') && x.querySelector('.nm b').textContent === n); return r; })"


def in_row(c, name, expr):
    return c.js("(() => { const r = %s(%s); if (!r) return null; return (%s); })()" % (ROW, json.dumps(name), expr))


def chrome_checks(w, work):
    import chrome_drive
    if not chrome_drive.find_chrome():
        skip("the page in a browser", "no Chrome on this computer")
        return
    print("The page in a hidden Chrome")
    now = datetime.now().isoformat(timespec="seconds")
    with chrome_drive.Chrome(work=str(work), size=(1280, 1400)) as c:
        c.open(w.url("/backups"))
        c.wait_for("document.querySelectorAll('.srow').length > 0", 20)
        time.sleep(0.4)
        top = c.js("(() => ({h1: document.querySelector('h1').textContent, sub: document.querySelector('.sub').textContent, nb: document.getElementById('bkOpen').textContent,"
                   " fol: document.getElementById('bkFolderTop').textContent, where: document.getElementById('where').innerText.replace(/\\s+/g, ' ').trim(),"
                   " whereHidden: document.getElementById('where').hidden, months: [...document.querySelectorAll('.month')].map(x => x.textContent),"
                   " font: getComputedStyle(document.body).fontFamily, bg: getComputedStyle(document.body).backgroundColor, accent: getComputedStyle(document.getElementById('bkOpen')).backgroundColor,"
                   " firstHidden: document.getElementById('first').hidden, heads: document.querySelectorAll('th, .colh').length,"
                   " home: (h => ({t: h.textContent, bg: getComputedStyle(h).backgroundColor, color: getComputedStyle(h).color, to: h.getAttribute('href')}))(document.querySelector('.homelink'))}))()")
        check("← Home, a plain underlined link in dark words (not the other pages' dark pill), to the home page",
              top["home"] == {"t": "← Home", "bg": "rgba(0, 0, 0, 0)", "color": "rgb(17, 17, 17)", "to": "/home"}, top["home"])
        if SHOT[0]:
            c.screenshot("backups-1-list.png")
        check("her heading and line", top["h1"] == "Your backups" and top["sub"] == "Every card you've backed up, newest first.", top)
        check("the orange + Back up a card, and Back up a folder instead under it", top["nb"] == "+ Back up a card" and top["fol"] == "Back up a folder instead" and top["accent"] == "rgb(217, 96, 58)", top)
        check("\"Saving to G PAPA › CLIENT WORK · each shoot gets its own folder, named your way · Change\": names, never a path",
              top["where"] == "Saving to G PAPA › CLIENT WORK · each shoot gets its own folder, named your way Change" and not top["whereHidden"], top["where"])
        check("the home look: Helvetica on warm paper", "Helvetica" in top["font"] and top["bg"] == "rgb(237, 234, 228)", (top["font"], top["bg"]))
        this_month = datetime.now().strftime("%B %Y")
        check("the shoots under the month they were backed up in, newest first, with no column headings",
              top["months"] == [this_month, "October 2026", "September 2026", "August 2026"] and top["heads"] == 0 and top["firstHidden"], top["months"])
        check("one row per shoot", c.count(".srow") == len(data(w)["rows"]), c.count(".srow"))
        r = in_row(c, "Hannah", "({shot: r.querySelector('.when2').textContent.trim(), num: r.querySelector('.num').innerText.replace(/\\s+/g, ' ').trim(), chk: r.querySelector('.chk').innerText.replace(/\\s+/g, ' ').trim(),"
                   " st: r.querySelector('.stc').innerText.trim(), acts: [...r.querySelectorAll('.acts button')].map(b => b.textContent), pen: !!r.querySelector('.pen'), ims: r.querySelectorAll('.ims span').length})")
        check("a row: \"Shot Sep 23, 2026\", \"72 photos\", \"✓ Every photo checked\" with the backup's day and Two copies, Edited, See the report and Open folder",
              r == {"shot": "Shot Sep 23, 2026", "num": "72 photos", "chk": "✓ Every photo checked Sep 24 · Two copies", "st": "Edited",
                    "acts": ["See the report", "Open folder"], "pen": True, "ims": 1}, r)
        check("a shoot of one card says \"One copy\"", "One copy" in in_row(c, "Aurora Family", "r.querySelector('.chk').innerText"))
        check("the cards of one shoot: \"from 2 cards\", and which card the row is", "· from 2 cards (card 1)" in in_row(c, "Aurora Family", "r.querySelector('.when2').textContent"),
              in_row(c, "Aurora Family", "r.querySelector('.when2').textContent"))
        check("a sample never says checked: \"Keep the card: this was a sample\"", in_row(c, "Sample shoot", "r.querySelector('.chk').innerText.replace(/\\s+/g, ' ').trim()") == "Keep the card: this was a sample Oct 10")
        check("a backup with a problem never says checked: \"Something needs a look: see the report\"",
              in_row(c, "Trouble shoot", "r.querySelector('.chk').innerText.replace(/\\s+/g, ' ').trim()") == "Something needs a look: see the report Oct 9")
        check("a second copy that was not checked is not counted: no \"Two copies\"", "copies" not in in_row(c, "Half second shoot", "r.querySelector('.chk').innerText").lower())
        check("a clip is never called a photo: \"6 video clips\", and \"20 photos\" with \"4 video clips\"",
              in_row(c, "Clips only", "r.querySelector('.num').innerText.replace(/\\s+/g, ' ').trim()") == "6 video clips"
              and in_row(c, "Both kinds", "r.querySelector('.num').innerText.replace(/\\s+/g, ' ').trim()") == "20 photos 4 video clips"
              and in_row(c, "Clips only", "r.querySelector('.chk').firstChild.textContent") == "✓ Every video clip checked"
              and in_row(c, "Both kinds", "r.querySelector('.chk').firstChild.textContent") == "✓ Every photo and video clip checked")
        check("a shoot on a drive that is not plugged in: her line in place of the buttons, and no pen",
              in_row(c, "Iceland", "({w: r.querySelector('.warn').textContent, b: r.querySelectorAll('.acts button').length, pen: !!r.querySelector('.pen')})")
              == {"w": "This one's on %s. Plug it in to open it." % hbc.NO_DRIVE, "b": 0, "pen": False})
        check("a name with <, & and a script in it is shown as text only", c.js("window.__got === undefined && !document.querySelector('.srow img')") and in_row(c, hbc.NASTY, "true") is True)

        # ---- the filter and the search
        c.click("#chips button[data-f='wait']")
        names = c.js("[...document.querySelectorAll('.srow .nm b')].map(b => b.textContent)")
        check("Waiting to be edited: the delivered shoot is left out", "Hannah" not in names and "Aurora Family" in names and c.js("document.querySelector('#chips button.on').textContent") == "Waiting to be edited", names)
        c.click("#chips button[data-f='']")
        c.click("#find")
        c.type_text("hANN")
        check("the search finds a shoot by name, whatever the capitals", c.js("[...document.querySelectorAll('.srow .nm b')].map(b => b.textContent)") == ["Hannah"])
        c.js("(() => { const f = document.getElementById('find'); f.value = '<img src=x onerror=\"window.__got2=1\">'; f.dispatchEvent(new Event('input')); })()")
        check("nothing by that name: her line, and what was typed is only ever text", c.text(".none").startswith("No shoot called “<img") and c.js("window.__got2 === undefined"), c.text(".none"))
        c.js("(() => { const f = document.getElementById('find'); f.value = ''; f.dispatchEvent(new Event('input')); })()")

        # ---- the buttons ask by a shoot's id
        c.js("window.__asked = []; const f0 = window.fetch; window.fetch = function(u, o){ window.__asked.push(String(u)); return f0.apply(this, arguments); }")
        rid = in_row(c, "Hannah", "r.dataset.id")
        c.js("%s('Hannah').querySelector('[data-a=fol]').click()" % ROW)
        c.wait_for("%s('Hannah').querySelector('.said').textContent.length > 0 && window.__asked.some(u => u.startsWith('/open-shoot'))" % ROW, 10)
        time.sleep(0.4)
        check("Open folder asks for that shoot by its id (never a path), and what happened is said in that row",
              ("/open-shoot?id=" + rid) in c.js("window.__asked") and len(in_row(c, "Hannah", "r.querySelector('.said').textContent")) > 3, c.js("window.__asked"))
        c.js("%s('Hannah').querySelector('.acts [data-a=rep]').click()" % ROW)
        c.wait_for("window.__asked.some(u => u.startsWith('/report-url'))", 10)
        check("See the report asks for that shoot's backup by the shoot's id", ("/report-url?id=" + rid) in c.js("window.__asked"))
        c.js("%s('Aurora Family').querySelector('[data-a=queue]').click()" % ROW)
        c.wait_for("window.__asked.some(u => u.startsWith('/queue-url'))", 10)
        check("Waiting to be edited is a link to the editing queue", "/queue-url" in c.js("window.__asked"))

        # ---- the pen: its own Save, and the result beside it
        c.js("%s('Aurora Family').querySelector('.pen').click()" % ROW)
        box = c.js("(() => { const r = document.querySelector('.srow input.rn').closest('.srow'); return {v: r.querySelector('input.rn').value, save: r.querySelector('.rsave').textContent, cancel: r.querySelector('.rcancel').textContent,"
                   " focus: document.activeElement === r.querySelector('input.rn'), max: r.querySelector('input.rn').maxLength}; })()")
        check("the pen opens the name in a box of its own, with its own Save and Cancel", box == {"v": "Aurora Family", "save": "Save", "cancel": "Cancel", "focus": True, "max": 60}, box)
        c.key("Escape")
        check("Escape puts the name back as it was, and nothing was asked", c.count(".srow input.rn") == 0 and in_row(c, "Aurora Family", "true") is True and not any("/backups-rename" in u for u in c.js("window.__asked")))
        c.js("%s('Aurora Family').querySelector('.pen').click()" % ROW)
        c.js("(() => { const i = document.querySelector('.srow input.rn'); i.value = 'Aurora at home'; })()")
        c.click(".srow .rsave")
        c.wait_for("!!%s('Aurora at home') && %s('Aurora at home').querySelector('.rsay').textContent.length > 0" % (ROW, ROW), 90)
        said = in_row(c, "Aurora at home", "({t: r.querySelector('.rsay').textContent, ok: r.querySelector('.rsay').classList.contains('ok')})")
        check("Save renames it, and \"✓ Saved. The folder is renamed.\" is said right beside the name", said == {"t": "✓ Saved. The folder is renamed.", "ok": True}, said)
        # ours (v22 ci2): the page looks again every 4 s, and the rename itself changes what it sees, so a look can come
        # right after "Saved" is written; that redraw used to wipe the line (GitHub's slow Mac, Dec 16)
        c.js("load()")
        c.wait_for("!!%s('Aurora at home')" % ROW, 10)
        time.sleep(0.3)
        kept = in_row(c, "Aurora at home", "r.querySelector('.rsay').textContent")
        check("... and the line stays beside the name when the page looks again", kept == "✓ Saved. The folder is renamed.", kept)
        check("... and the folder on the drive really is", any(p.name.startswith("Aurora at home") for p in w.dest.iterdir()), [p.name for p in w.dest.iterdir()])
        c.js("%s('Aurora at home').querySelector('.pen').click()" % ROW)
        taken = c.js("[...document.querySelectorAll('.srow .nm b')].map(b => b.textContent)")
        other = next(n for n in taken if n.startswith("Shoot "))
        c.js("(() => { const i = document.querySelector('.srow input.rn'); i.value = %s; })()" % json.dumps(other))
        c.click(".srow .rsave")
        c.wait_for("document.querySelector('.srow input.rn') && !document.querySelector('.srow input.rn').disabled && document.querySelector('.srow input.rn').closest('.srow').querySelector('.rsay').textContent.length > 12", 30)
        refused = c.js("document.querySelector('.srow input.rn').closest('.srow').querySelector('.rsay').textContent")
        check("a name that is taken: said beside the box in plain words, the box still open with what they typed", other in refused and c.js("document.querySelector('.srow input.rn').value") == other, refused)
        c.click(".srow .rcancel")
        check("Cancel puts the name back", in_row(c, "Aurora at home", "true") is True and c.count(".srow input.rn") == 0)

        # ---- the Done bar (the job's own record says card 2 just finished)
        bar = c.js("(() => { const b = document.getElementById('bkJob'); return {hidden: b.hidden, head: b.querySelector('b').textContent, green: (b.querySelector('.ok2') || {}).textContent,"
                   " sub: b.querySelector('small').textContent, btns: [...b.querySelectorAll('.acts button')].map(x => x.textContent), solid: b.querySelector('.acts .solid').textContent}; })()")
        check("the Done bar, her words: \"Done. Every photo checked. Safe to format your card.\"", not bar["hidden"] and bar["head"] == "Done. Every photo checked. Safe to format your card."
              and bar["green"] == "Every photo checked. Safe to format your card.", bar)
        check("... \"backed up\", never \"in your editing queue\", with the shoot's name", re.fullmatch(r"1 shoot is backed up: .+", bar["sub"]) and "editing queue" not in bar["sub"], bar["sub"])
        check("... See the report (the main one), Make a second copy, the next card (card 3 here), Close",
              bar["btns"] == ["See the report", "Make a second copy", "Card 3 is in (same shoot)", "Close"] and bar["solid"] == "See the report", bar["btns"])
        c.js("window.__asked = []")
        c.click("#bkJob [data-j='rep']")
        c.wait_for("window.__asked.some(u => u.startsWith('/backup-report'))", 10)
        check("See the report asks for the report of the backup the job made", "/backup-report" in c.js("window.__asked"))
        c.click("#bkJob [data-j='card']")
        c.wait_for("!document.getElementById('bk').hidden && !!document.getElementById('bkJoin')", 15)
        join = c.js("({line: document.getElementById('bkJoin').textContent, title: document.getElementById('bkT').textContent, who: document.querySelector('.bkwho label').textContent,"
                    " small: document.querySelectorAll('.bkwho label small').length, recent: getComputedStyle(document.getElementById('bkLab')).display, join: BK.state().JOIN})")
        if SHOT[0]:
            c.screenshot("backups-2-next-card-box.png")
        check("the next card opens THE SAME BOX as the home page, saying this card is part of the same shoot", join["title"] == "Back up a card" and "same shoot" in join["line"] and join["join"] is True, join)
        check("the box: \"What would you like to name this shoot?\" with no \"Optional. Leave it blank...\" line under it", join["who"] == "What would you like to name this shoot?" and join["small"] == 0, join)
        check("... and the box's own list of the last backups is not drawn on this page (the page is that list)", join["recent"] == "none")
        c.click("#bkJoinOff")
        check("\"It's a different shoot\" takes that back", c.count("#bkJoin") == 0 and c.js("BK.state().JOIN") is False)
        c.key("Escape")
        c.click("#bkOpen")
        c.wait_for("!document.getElementById('bk').hidden && !!document.getElementById('bkCard')", 15)
        time.sleep(0.3)
        plain = c.js("({join: !!document.getElementById('bkJoin'), drive: document.getElementById('bkDrive').innerText.replace(/\\s+/g, ' '), start: document.getElementById('bkGo').textContent})")
        check("+ Back up a card opens the box filled in, with nothing about another card", plain["join"] is False and "G PAPA" in plain["drive"] and "CLIENT WORK" in plain["drive"] and plain["start"] == "Start the backup", plain)
        c.key("Escape")
        c.click("#whereChange")
        c.wait_for("!document.getElementById('bk').hidden && !!document.getElementById('bkDrives')", 15)
        check("Change opens the drive and folder list, like the first time", c.js("[...document.querySelectorAll('#bkDrives .bkr b')].map(b => b.textContent)") == ["G PAPA", "LaCie"])
        c.key("Escape")
        c.click("#bkFolderTop")
        c.wait_for("!document.getElementById('bk').hidden && !!document.getElementById('bkFolder')", 15)
        time.sleep(0.3)
        check("Back up a folder instead opens the box with that link in front of them (nothing starts by itself)", c.js("document.activeElement && document.activeElement.id") == "bkFolder"
              and w.record().get("state") == "done")
        c.key("Escape")
        c.click("#bkJob [data-j='close']")
        check("Close puts the bar away", c.js("document.getElementById('bkJob').hidden") is True)

        # ---- the bar in its other states, from the job's own record
        rec = w.record()

        def job(**kw):
            new = dict(rec, **kw)
            tmp = w.home / "backup-job.json.part"
            tmp.write_text(json.dumps(new), encoding="utf-8")
            os.replace(str(tmp), str(w.home / "backup-job.json"))

        def bar_now(want):
            c.reload()
            c.wait_for("document.querySelectorAll('.srow').length > 0", 20)
            c.wait_for(want, 15)
            return c.js("(() => { const b = document.getElementById('bkJob'); return {hidden: b.hidden, text: b.innerText.replace(/\\s+/g, ' ').trim(), btns: [...b.querySelectorAll('.acts button')].map(x => x.textContent)}; })()")
        try:
            job(private=dict(rec.get("private") or {}, is_card=False, as_folder=True))
            b = bar_now("!document.getElementById('bkJob').hidden")
            check("a FOLDER that was backed up: \"Every photo checked.\" and never \"Safe to format your card\", and no next card",
                  "Every photo checked." in b["text"] and "Safe to format" not in b["text"] and not any("same shoot" in x for x in b["btns"]), b)
            job(second="LaCie", second_ok=True)
            b = bar_now("!document.getElementById('bkJob').hidden")
            check("a backup that already has its second copy: no Make a second copy", "Make a second copy" not in b["btns"] and "See the report" in b["btns"], b)
            bad = hbc.manifest("x", problems=["one file did not match"])
            keep = (Path(rec["records"]) / "manifest.json").read_bytes()
            (Path(rec["records"]) / "manifest.json").write_text(json.dumps(bad), encoding="utf-8")
            try:
                job()
                b = bar_now("!document.getElementById('bkJob').hidden")
                check("a backup whose records do NOT say every copy was checked: only \"Done.\" and see the report; never checked, never safe to format, no second copy, no next card",
                      b["text"].startswith("Done. Something needs a look: see the report") and "Every photo checked" not in b["text"] and "Safe to format" not in b["text"]
                      and b["btns"] == ["See the report", "Close"], b)
            finally:
                (Path(rec["records"]) / "manifest.json").write_bytes(keep)
            job(finished=(datetime.now() - timedelta(hours=13)).isoformat(timespec="seconds"))
            c.reload()
            c.wait_for("document.querySelectorAll('.srow').length > 0", 20)
            time.sleep(0.5)
            check("yesterday's backup: no bar (its news is on the report, not on every old row)", c.js("document.getElementById('bkJob').hidden") is True)
        finally:
            job()

        # ---- phone width
        c.cdp("Emulation.setDeviceMetricsOverride", {"width": 390, "height": 844, "deviceScaleFactor": 2, "mobile": True})
        c.reload()
        c.wait_for("document.querySelectorAll('.srow').length > 0", 20)
        time.sleep(0.3)
        if SHOT[0]:
            c.screenshot("backups-3-phone.png")
        check("at phone width nothing scrolls sideways, and the pen is always shown", c.js("document.documentElement.scrollWidth <= window.innerWidth + 1")
              and c.js("getComputedStyle(document.querySelector('.srow .pen')).opacity") == "1", c.js("[document.documentElement.scrollWidth, window.innerWidth]"))
        c.cdp("Emulation.clearDeviceMetricsOverride", {})
        errs = c.page_errors() if hasattr(c, "page_errors") else []
        check("no error on the page through all of it", not errs, errs[:3])

        # ---- someone brand new
        q = (w.home / "queue.json").read_bytes()
        (w.home / "queue.json").write_text(json.dumps({"shoots": []}), encoding="utf-8")
        try:
            c.reload()
            c.wait_for("!document.getElementById('first').hidden", 20)
            first = c.js("({p: document.querySelector('#first p').textContent, steps: [...document.querySelectorAll('#first .step b')].map(b => b.textContent), go: document.getElementById('firstGo').textContent,"
                         " tools: getComputedStyle(document.querySelector('.tools')).display, top: getComputedStyle(document.querySelector('.head .go')).display})")
            if SHOT[0]:
                c.screenshot("backups-4-brand-new.png")
            check("someone brand new: her three steps and + Back up my first card, with the search and the top button put away",
                  first["steps"] == ["Put your memory card in.", "Pick where your backups go.", "Press Start the backup."] and first["go"] == "+ Back up my first card"
                  and first["tools"] == "none" and first["top"] == "none", first)
            (w.home / "queue.json").write_text("{ not json", encoding="utf-8")
            c.reload()
            c.wait_for("!!document.querySelector('#list .none') && document.querySelector('#list .none').textContent.length > 12", 20)
            check("a queue that can't be read is said as that, never as someone brand new", c.text("#list .none") == "I can't reach the Assistant's records right now." and c.js("document.getElementById('first').hidden") is True, c.text("#list .none"))
        finally:
            (w.home / "queue.json").write_bytes(q)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    ap.add_argument("--work", help="a folder under /private/tmp for this run, kept afterwards")
    ap.add_argument("--port", type=int, default=9940)
    ap.add_argument("--chrome", action="store_true", help="also press the page in a hidden Chrome (run under tests/guard.py)")
    ap.add_argument("--no-chrome", action="store_true", help="the default: no browser")
    ap.add_argument("--shot", action="store_true", help="keep pictures of the page (backups-*.png) in the work folder; use with --work and --chrome")
    a = ap.parse_args()
    SHOT[0] = a.shot
    nw.this_computer.utf8_output()
    if any(p in (8790, 8791, 8792, 8799) for p in range(a.port, a.port + 20)):
        print("STOP: that port is one a person's own page server uses")
        return 2
    only = [x for x in a.only.split(",") if x]
    work = Path(a.work) if a.work else Path(tempfile.mkdtemp(prefix="backups-v35-"))
    if a.work:
        shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True, exist_ok=True)
    work = work.resolve()
    w = None
    try:
        if not only or "units" in only:
            unit_checks(work)
        if not only or "whole" in only:
            w = whole_checks(work, a.port, chrome=a.chrome and not a.no_chrome)
    finally:
        if w is not None:
            w.stop()
        try:
            import chrome_drive
            chrome_drive.stop_all()
        except Exception:  # noqa: BLE001
            pass
        if not a.work:
            shutil.rmtree(work, ignore_errors=True)
        shutil.rmtree(nw._SCRATCH, ignore_errors=True)
    print()
    if SKIPPED:
        print(f"{len(SKIPPED)} skipped.")
    if FAILED:
        print(f"{len(FAILED)} FAILED:")
        for f in FAILED:
            print("  - " + f)
        return 1
    print(f"ALL OK ({N[0]} checks)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
