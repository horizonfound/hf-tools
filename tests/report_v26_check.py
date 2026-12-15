#!/usr/bin/env python3
"""The report after a backup, as Nicole's notes of Nov 13 ask (section 2): why there are several folders, "Does
everything look right?" above Add to my editing queue, each shoot's own Open this folder, the sneak peeks
explained, and the next step in place of the old line about a reel.

    python3 tests/report_v26_check.py [--port 9470] [--work <a folder to keep the run in>] [--no-chrome]

What it checks:
  * the words: hers whole (compared with her notes file when it is on this computer: reference-private/, never
    pushed), ours named; the old reel line is in no script and no instruction any more
  * pretend backups made here with no add-on (so this runs on Apple's own Python too): two shoots on two days
    of RAW photos; two shoots in one day of JPEGs; one shoot with some RAW and some JPEG picks; four picks;
    a card of only video clips; shoots not filed yet; a shoot already in the editing queue; a shoot on two cards
  * the report's server: GET open-shoot opens only a shoot's own folder, by its id, follows a rename, says
    Nicole's line for a folder that is gone, and refuses another website
  * the real page in a hidden Chrome: every new line where it belongs, Open this folder, Add to my editing
    queue, Pick again, and (with Pillow, on tests/fake_night.py) Show me more and Rename, phone width

Nothing under ~/.studio is touched (STUDIO_HOME is a scratch folder), no window is ever opened
(STUDIO_NO_WINDOWS_FOR_TESTS), the servers are the test's own on 127.0.0.1 and are stopped before it ends.
"""
import argparse
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "plugins/the-engine/skills/studio-manager/scripts"
PARTS = ROOT / "plugins/the-engine/skills/studio-manager/parts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(ROOT / "tests"))
import chrome_drive  # noqa: E402
from chrome_drive import case, group  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/nicole_nov22.py
import nicole_nov22  # noqa: E402  Nicole, Nov 22: everything is the Assistant

# the smallest picture a browser will take: every "preview" in the pretend backups is this
TINY_JPEG = base64.b64decode(
    "/9j/4AAQSkZJRgABAQEASABIAAD/2wBDAP//////////////////////////////////////////////////////////////////////////////////////"
    "wgALCAABAAEBAREA/8QAFBABAAAAAAAAAAAAAAAAAAAAAP/aAAgBAQABPxA=")

HERS = {   # Nicole's notes of Nov 13, section 2, as she wrote them
    "why": "Since these were two days, I put them in two separate folders. You can name them in the boxes below.",
    "look_right": "Does everything look right? If so, add it to your editing queue.",
    "open": "Open this folder",
    "peeks": ("I picked six photos that could be great sneak peeks to send your client. They're marked 'sneak peek' in "
              "Lightroom, if you want to do a quick edit on them."),
    "start": "Open your folder to start editing",
    "gone": "When you're finished with your edits, let me know and I'll turn your favorites into a reel.",
}
ENV = {}


def skip(line):
    print("SKIP  " + line, flush=True)


def her_notes():
    roots = [ROOT / "reference-private"]
    try:                                                   # a worktree: the main checkout's reference-private too
        out = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--git-common-dir"], capture_output=True, text=True, timeout=20).stdout.strip()
        if out:
            roots.append((ROOT / out).resolve().parent / "reference-private")
    except (OSError, subprocess.SubprocessError):
        pass
    for r in roots:
        for f in sorted(r.glob("nicole-handoff-v26-*/Carousel designer and reel picker/NOTES-from-Nicole-Nov-13.md")):
            return f
    return None


def run(*args):
    r = subprocess.run([sys.executable, str(SCRIPTS / args[0]), *args[1:]], capture_output=True, text=True, env=dict(os.environ, **ENV))
    return r.returncode, r.stdout + r.stderr


def http(url, headers=None, method="GET", body=None):
    req = urllib.request.Request(url, method=method, data=body, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as ex:
        return ex.code, ex.read()


# ---------------------------------------------------------------- pretend backups, no add-on needed

def make_backup(night, shoots, session=None, build=True):
    """A day folder with records, as a sorted backup leaves it. shoots: [{"name", "day" (YYYY-MM-DD), "hour",
    "n" files, "ext", "peeks": [extensions of the picked photos], "filed": True, "clips": False}]."""
    night = Path(night)
    studio = night / "_studio"
    for d in ("groups", "sneak-peeks"):
        (studio / d).mkdir(parents=True, exist_ok=True)
    files, index, groups, out, picks = {}, [], [], [], []
    for si, s in enumerate(shoots, 1):
        gid, sid = "g%02d" % si, "s%d" % si
        folder = "%s %s" % (s["day"], s["name"])
        (night / folder).mkdir(exist_ok=True)
        slug = s["name"].replace(" ", "-")
        gfiles, previews = [], []
        peek_exts = list(s.get("peeks", []))
        for i in range(s["n"]):
            ext = peek_exts[i] if i < len(peek_exts) else s["ext"]
            rel = "%s/%s_%04d_IMG_%d%03d.%s" % (folder, slug, i + 1, si, i, ext)
            (night / rel).write_bytes(b"pretend photo %d" % i)
            files[rel] = {"size": (night / rel).stat().st_size, "sha256": "0" * 64, "dest": {"ok": True}}
            taken = "%sT%02d:%02d:%02d" % (s["day"], s.get("hour", 9), i // 60, i % 60)
            index.append({"file": rel, "taken": taken, "camera": "Canon R5", "serial": "123", "lens": "35mm"})
            gfiles.append(rel)
            if i < 3:
                pv = "%s_IMG_%d%03d.jpg" % (gid, si, i)
                (studio / "groups" / pv).write_bytes(TINY_JPEG)
                previews.append(pv)
            if i < len(peek_exts):
                picks.append({"file": rel, "shoot": sid, "why": "a pretend pick"})
                (studio / "sneak-peeks" / (Path(rel).stem + ".jpg")).write_bytes(TINY_JPEG)
        g = {"id": gid, "files": gfiles, "previews": previews, "start": index[-len(gfiles)]["taken"], "end": index[-1]["taken"],
             "bodies": 1, "lenses": ["35mm"], "photos": 0 if s.get("clips") else len(gfiles), "clips": len(gfiles) if s.get("clips") else 0}
        if s.get("clips"):
            g["clip_previews"] = list(previews)
        groups.append(g)
        rec = {"id": sid, "groups": [gid], "name": s["name"], "suggested": s["name"], "photos": s["n"],
               "recap": "%d frames, %s." % (s["n"], s["name"].lower()), "why": "same people, same place"}
        if s.get("filed", True):
            rec["folder"] = folder
        out.append(rec)
    w = lambda name, data: (studio / name).write_text(json.dumps(data, indent=1), encoding="utf-8")   # noqa: E731
    w("manifest.json", {"session": session or night.name, "dest": str(night), "files": files, "started": "2026-06-25T22:00:00",
                        "finished": "2026-06-25T22:07:00", "work_seconds": 420, "problems": [], "skipped_system_files": 0})
    w("index.json", {"photos": index})
    w("groups.json", {"groups": groups})
    w("shoots.json", {"shoots": out})
    if picks:
        w("sneak-peeks.json", {"picked_by": "the Assistant", "picks": picks})
    if build:
        code, said = run("report_page.py", str(night))
        assert code == 0, said
    return night


def page(night, name="report.html"):
    return (Path(night) / "_studio" / name).read_text(encoding="utf-8")


def text_of(html_text, cls):
    """The words of every element whose class list has `cls`, tags taken out, entities turned back."""
    import html as H
    out = []
    for m in re.finditer(r"<(\w+)[^>]*class='[^']*\b%s\b[^']*'[^>]*>(.*?)</\1>" % re.escape(cls), html_text, re.S):
        out.append(re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", "", m.group(2)))).strip())
    return out


class Server:
    def __init__(self, night, port):
        self.proc = subprocess.Popen([sys.executable, str(SCRIPTS / "serve_report.py"), str(night), "--port", str(port)],
                                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=dict(os.environ, **ENV))
        self.base = None
        for _ in range(200):
            line = self.proc.stdout.readline()
            if line.startswith("Report:"):
                self.base = line.split(":", 1)[1].split()[0].rsplit("/", 1)[0]
                break
            if not line:
                break
        self.port = int(self.base.rsplit(":", 1)[1]) if self.base else None

    def stop(self):
        try:
            self.proc.terminate()
            self.proc.wait(timeout=10)
        except Exception:  # noqa: BLE001
            try:
                self.proc.kill()
            except Exception:  # noqa: BLE001
                pass
        try:
            self.proc.stdout.close()
        except Exception:  # noqa: BLE001
            pass


# ---------------------------------------------------------------- the words

def check_words():
    import first_look
    import home_base
    W, O = first_look.WORDS, first_look.OUR_WORDS
    case("her line for two days of shooting, word for word", W["why_days"].format(n="two") == HERS["why"], W["why_days"])
    case("her line above Add to my editing queue, word for word", W["look_right"] == HERS["look_right"])
    case("her button's name: Open this folder", W["open_folder"] == HERS["open"])
    case("her Nov 13 sneak peeks line is kept in the table for the record, word for word (not shown since Nov 23)",
         W["peeks"].format(n="six") == HERS["peeks"], W["peeks"])
    case("her next step: Open your folder to start editing", W["start"].rstrip(".") == HERS["start"], W["start"])
    case("a folder that is gone is said in the Back up a card screen's own words",
         W["unplugged"] == home_base.WORDS["b_unplugged"] and W["moved"].format(files_app="Finder") == home_base.WORDS["b_moved"])
    notes = her_notes()
    if notes:
        hers = nicole_nov22.read(notes)   # Nicole, Nov 22: everything is the Assistant
        for k in ("why", "look_right", "open", "start", "gone"):   # ("peeks" was hers on Nov 13; gone from her pages since)
            case("her notes hold the line this test calls hers: %s" % k, HERS[k] in hers, HERS[k])
    else:
        skip("her notes are not on this computer (reference-private is never pushed): her lines are compared with this test's own copy")
    case("counts are written as words up to twelve, then as numbers",
         [first_look.count_word(n) for n in (2, 6, 12, 13, 1200)] == ["two", "six", "twelve", "13", "1,200"])
    every = list(W.values()) + list(O.values())
    case("no line says Claude, and none has an em dash", not any("Claude" in x or "—" in x for x in every))
    case("our line for a split that was not days claims no days", "day" not in O["why_shoots"].lower() and "{n}" in O["why_shoots"])
    # the line under the six photos (Nicole, Nov 23: "keep sneak peek out and give the 6 photos but it can say
    # something like a first look at your shoot"). Whatever kind of photo, however many: one line, and it never
    # says sneak peek, Lightroom, marked or client.
    for n, marked in ((6, 6), (6, 0), (6, 4), (4, 4)):
        got = first_look.peeks_words(n, marked)
        case("%d picks, %d of a kind that used to get a keyword: a first look, nothing about Lightroom or a client" % (n, marked),
             got == O["first_look"] == "A first look at your shoot."
             and not re.search(r"sneak|Lightroom|marked|client", got, re.I), got)
    case("the switches that would bring the old words, the note button and the note card back are all off",
         first_look.PEEKS_ARE_MARKED is False and first_look.NOTE_BUTTON is False and first_look.NOTE_CARD is False)
    # the old line is gone from everything a photographer or the assistant reads
    left = []
    for f in list((ROOT / "plugins").rglob("*.py")) + list((ROOT / "plugins").rglob("*.md")):
        t = f.read_text(encoding="utf-8", errors="replace")
        if "turn your favorites into a reel" in t or "I pulled six to get things rolling" in t:
            left.append(str(f.relative_to(ROOT)))
    case("the old reel line and the old sneak peeks line are in no script and no instruction", not left, left)
    for f in ("first_look.py", "report_page.py", "shoot_report.py", "serve_report.py"):
        t = (SCRIPTS / f).read_text(encoding="utf-8")
        said = [ln.strip()[:90] for ln in t.splitlines() if re.search(r"(tell|Tell|Ask|ask) Claude", ln)]
        case("%s: nothing the report says tells them to talk to Claude" % f, not said, said)
    # the instructions
    part = lambda n: (PARTS / n).read_text(encoding="utf-8")   # noqa: E731
    b = part("backup.md")
    case("backup.md: the closing words are the new next step, with the one-line why for several folders",
         "Open your folder to start editing." in b and O["come_back"] in b and "Never say days when it was a break in one day" in b)
    # (Nov 22, v30: the home page has no Make posts from a shoot button any more; the come-back line names the four
    # photo tiles that are there, in the report, the backup's closing words, the part after the report and the reel skill)
    reel_skill = (PARTS.parent.parent / "assistant-make-a-reel" / "SKILL.md").read_text(encoding="utf-8")
    # (her v34, Nov 30: Captions is off the home page, so the line names the three tiles that make something)
    # (her v35, Dec 1: the next step in her own words, which names no button at all)
    case("the come-back line is her v35 next step (to start creating your content), never the Make posts from a shoot button that is gone",
         "Make posts from a shoot" not in O["come_back"] and O["come_back"] == first_look.V35["come_back"] == "When your edits are done, come back to your home base to start creating your content."
         and "click Make posts from a shoot" not in b and O["come_back"] in reel_skill and "click Make posts from a shoot" not in reel_skill, O["come_back"])
    a = part("after-the-report.md")
    case("after-the-report.md: Open this folder, the look-right line, and the honest answer for a moved folder",
         "**Open the folder**" in a and first_look.E3["q"] in part("pages/report.md") and HERS["look_right"] not in a + " " + part("pages/report.md")   # (v41: step 3, Ready to edit?, took the look-right line's place)
         and "no command that re-points" in a and O["come_back"] in a)   # (Dec 3: the page's own line is in its look-up file)
    s = part("sneak-peeks.md")
    case("sneak-peeks.md: the six are a first look (with no line on the report since v35), and never 'marked in Lightroom' or for a client",
         "a first look, so the photographer sees what they got" in s and "has no Pick again or Show me more button" in s and HERS["peeks"] not in s and "no keyword, no mark in Lightroom" in s
         and "never suggest sending the six to anyone" in s)
    f = part("first-backup-setup.md") + "\n" + part("settings.md")   # (Dec 3, round 2: the table of where each old question lives is in settings.md)
    # Since Nov 19 (Dustin: nothing is asked before the copy) the first backup has no opening speech and no
    # folder-naming question: these two cases held the old run of questions, and now hold that it is gone. Why there
    # are several folders is said on the report itself (WORDS["why_days"], checked above) and in backup.md's closing.
    case("first-backup-setup.md: no questions before the copy; the starting message says what the report lets them change, and no more",
         "**Question " not in f and "On the report afterwards you can add a second copy and rename your shoots." in f and "change where the next backup goes" not in f)
    case("first-backup-setup.md: folder naming is not asked; year first is the usual way and the other ways are changed on ask",
         '"2026-10-18 Smith Family"' in f and "studio_file.py set --offered 2" in f and "studio_file.py set --example" in f)
    reel = (ROOT / "plugins/the-engine/skills/assistant-make-a-reel/SKILL.md").read_text(encoding="utf-8")
    case("the reel skill: with only a backup, it says the new next step", "Open your folder to start editing. When your edits are done" in reel)


# ---------------------------------------------------------------- the pages, as written

def check_pages(work):
    import first_look
    W, O = first_look.WORDS, first_look.OUR_WORDS
    RAW6, JPG6 = ["cr3"] * 6, ["jpg"] * 6
    two_days = make_backup(work / "2026-06-25 two days", [
        {"name": "Beach", "day": "2026-06-24", "n": 12, "ext": "cr3", "peeks": RAW6},
        {"name": "Palm grove", "day": "2026-06-25", "n": 10, "ext": "cr3", "peeks": RAW6}])
    p = page(two_days)
    # (her v35: "They were taken on 2 different days, so each one has its own folder.", with Put them in one folder instead)
    case("two shoots on two days: her v35 line says why there are two folders", text_of(p, "why-folders") == [first_look.V35["two_days"].format(n=2)], text_of(p, "why-folders"))
    case("... and it takes the place of the older line about folders (said once, not twice)", "Each one is already in its own folder" not in p)
    case("each shoot has its own Open this folder, by the shoot's id, with no place on the drive in it",
         p.count("class='open-row' data-shoot='s1'") == 1 and p.count("class='open-row' data-shoot='s2'") == 1
         and p.count("class='open-shoot'") == 2 and str(two_days) not in "".join(re.findall(r"<div class='open-row'.*?</div>", p, re.S)))
    case("the where-box at the bottom is still there", "where-card" in p and "Open photo folder" in p)
    # v41: the editing queue and Open the folder moved out of each shoot into step 3, Ready to edit?, under the shoots:
    # one row per shoot, by the shoot's id, the queue button and then the folder button
    E3 = first_look.E3
    step3 = p[p.find("id='edit3'"):]
    order = [m.start() if m else -1 for m in (re.search(r"class='name'", p), re.search(r"id='edit3'", p), re.search(r"class='queue'", p), re.search(r"class='open-row'", p))]
    case("the name box on each shoot; then step 3 under the shoots: the editing queue, then Open the folder (v41)", -1 not in order and order == sorted(order) and p.rfind("</article>") < order[1], order)
    case("step 3 asks once, in her words, with Add to my editing queue once per shoot, each under its shoot's name (v41)",
         p.count("<b>" + E3["q"] + "</b>") == 1 and E3["p_many"] in step3 and step3.count("<button class='add' type='button'>Add to my editing queue</button>") == 2
         and p.count("class='add'") == 2 and step3.count("class='e3name'") == 2 and "class='q-ask'" not in p)
    lines = text_of(p, "peeks-line")
    # (her v35: the first look's line and its two buttons are gone; the six picks are simply the shoot's pictures)
    case("RAW shooters: no first-look line any more; the six picks are the shoot's pictures",
         lines == [] and p.count("<div class='pics six'>") == 2, lines)
    case("nothing on the page says sneak peek, Lightroom or a note to a client",
         not re.search(r"sneak peek|Lightroom|note to (my|your) client", re.sub(r"<(style|script)[^>]*>.*?</\1>", "", p, flags=re.S), re.I))
    case("Pick again and Show me more are gone (v35)", "class='pk again'" not in p and "class='pk more'" not in p and "peekPicker" not in p)
    case("under the shoots, once: step 3 says to open the folder and start (v41: in place of the next-step line), and what comes after is there for when they are in the queue",
         text_of(p, "next-step") == [] and p.count("id='edit3'") == 1 and "then open its folder and start." in step3 and p.count(E3["bridge_many"]) >= 1, text_of(p, "next-step"))
    case("the page never says Claude, never offers a reel, and has no em dash in its new lines",
         "Claude" not in p and "into a reel" not in p and "—" not in "".join(text_of(p, "next-step") + lines + text_of(p, "why-folders")))

    one_day = make_backup(work / "2026-06-24 one day", [
        {"name": "Family one", "day": "2026-06-24", "hour": 9, "n": 8, "ext": "jpg", "peeks": JPG6},
        {"name": "Family two", "day": "2026-06-24", "hour": 15, "n": 8, "ext": "jpg", "peeks": JPG6}])
    p = page(one_day)
    why = text_of(p, "why-folders")
    case("two shoots in ONE day: the line never says days", why == [first_look.OUR_V35["two_shoots"].format(n=2)] and "day" not in why[0].lower(), why)
    lines = text_of(p, "peeks-line")
    case("JPEG shooters: no first-look line either (v35), and nothing about a mark", lines == [] and "Lightroom" not in p, lines)

    across = make_backup(work / "2026-06-26 across", [
        {"name": "Wedding", "day": "2026-06-24", "n": 8, "ext": "cr3", "peeks": RAW6},
        {"name": "Brunch", "day": "2026-06-25", "n": 8, "ext": "cr3", "peeks": RAW6},
        {"name": "Portraits", "day": "2026-06-25", "hour": 16, "n": 8, "ext": "cr3", "peeks": RAW6}])
    why = text_of(page(across), "why-folders")
    case("three shoots over two days: three folders, and no claim that they were three days", why == [first_look.OUR_V35["two_shoots"].format(n=3)], why)

    single = make_backup(work / "2026-06-24 single", [
        {"name": "Garcia", "day": "2026-06-24", "n": 10, "ext": "cr3", "peeks": ["cr3", "cr3", "jpg", "cr3", "jpg", "cr3"]}])
    p = page(single)
    case("one shoot: no line about several folders, no number, and the older 'named by date' line is gone too (v35)",
         text_of(p, "why-folders") == [] and "Each one is already in its own folder" not in p and "<span class='n'>" not in p)
    lines = text_of(p, "peeks-line")
    case("four RAW picks and two JPEG: no first-look line, and nothing about marks", lines == [] and p.count("<div class='pics six'>") == 1, lines)
    case("one shoot still has its folder button, Add to my editing queue and the next step, all in step 3 (v41)",
         p.count("class='open-shoot'") == 1 and p.count("class='add'") == 1 and first_look.E3["p"] in p and "class='e3name'" not in p)

    four = make_backup(work / "2026-06-24 four picks", [
        {"name": "Minis", "day": "2026-06-24", "n": 10, "ext": "cr3", "peeks": ["cr3"] * 4}])
    p = page(four)
    lines = text_of(p, "peeks-line")
    case("a shoot with four first-look photos: three frame the shoot and the fourth is in a row under it, with no words and no buttons (v35)",
         lines == [] and "class='pk again'" not in p and "A first look" not in p and p.count("src='sneak-peeks/") == 4
         and "Sneak peeks" not in p, lines)

    clips_only = make_backup(work / "2026-06-24 clips", [
        {"name": "Garden demo", "day": "2026-06-24", "n": 5, "ext": "mp4", "clips": True}])
    p = page(clips_only)
    case("a card of only video clips: no sneak peeks line, its own words kept (video clips, See all, Open video folder)",
         text_of(p, "peeks-line") == [] and "5 video clips" in p and "See all 5 video clips" in p and "Open video folder" in p and "photos" not in "".join(text_of(p, "next-step")))
    step3 = p[p.find("id='edit3'"):p.find("id='e3-words'")]
    case("... its shoot still has its folder button and Add to my editing queue in step 3, and step 3 never says photos (v41)",
         p.count("class='open-shoot'") == 1 and p.count("class='add'") == 1 and "photo" not in step3.lower() and first_look.E3["q"] in step3, step3[:300])

    unfiled = make_backup(work / "2026-06-24 unfiled", [
        {"name": "One", "day": "2026-06-24", "n": 6, "ext": "cr3", "filed": False},
        {"name": "Two", "day": "2026-06-25", "n": 6, "ext": "cr3", "filed": False}])
    p = page(unfiled)
    case("shoots not filed in folders yet: no line about folders, and no Open this folder button to nowhere",
         text_of(p, "why-folders") == [] and "class='open-shoot'" not in p and "Give each one a name and it is filed" in p)

    code, said = run("edit_queue.py", "add", "--night", str(two_days), "--shoot", "s1", "--due", "2027-01-15")
    case("(a shoot is put in the editing queue)", code == 0, said[-300:])
    run("report_page.py", str(two_days))
    p = page(two_days)
    case("a shoot already in the queue: step 3 says so on its row with its day; the other shoot keeps its button, and step 3 still asks (v41)",
         "In your editing queue, due <b>" in p and p.count("class='add'") == 1 and first_look.E3["q"] in p and "class='e3done'" not in p)
    before = p
    run("report_page.py", str(two_days))
    case("the report built twice is the same page", page(two_days) == before)
    return {"two_days": two_days, "one_day": one_day, "single": single, "clips": clips_only}


def check_cards(work):
    import first_look
    W, O = first_look.WORDS, first_look.OUR_WORDS
    c1 = make_backup(work / "2026-06-24 Fake wedding", [
        {"name": "Getting ready", "day": "2026-06-24", "n": 8, "ext": "cr3", "peeks": ["cr3"] * 6},
        {"name": "Ceremony", "day": "2026-06-25", "n": 8, "ext": "cr3", "peeks": ["cr3"] * 6}])
    c2 = make_backup(work / "2026-06-24 Fake wedding, card 2", [
        {"name": "Reception", "day": "2026-06-25", "hour": 19, "n": 8, "ext": "cr3", "peeks": ["cr3"] * 6}])
    code, said = run("shoot_report.py", "link", str(c1), str(c2))
    case("(two backups are linked as one shoot on two cards)", code == 0, said[-300:])
    card = page(c1, "report-card.html")
    case("a card's section of the shoot's page: why two folders, Open this folder on each shoot, the look-right line",
         text_of(card, "why-folders") == [first_look.V35["two_days"].format(n=2)] and card.count("class='open-shoot'") == 2 and card.count("class='q-ask'") == 2)
    case("... and no next-step line of its own (the shoot's page says it once)", text_of(card, "next-step") == [])
    shoot = page(c1, "shoot-report.html")
    case("the shoot's page says the next step once, for every card", text_of(shoot, "next-step") == [W["start"] + " " + O["come_back"]]
         and ".next-step{" in shoot, text_of(shoot, "next-step"))
    case("a card's own full report still has the next step (v41: step 3)", page(c1).count("id='edit3'") == 1 and first_look.E3["q"] in page(c1))
    return c1, c2


# ---------------------------------------------------------------- the report's server

def check_routes(base, night, cards_base, c1, c2):
    import first_look
    import this_computer
    APP = this_computer.FILES_APP
    ask = lambda q, headers=None, b=base: http(b + "/open-shoot" + q, headers)   # noqa: E731
    st, body = ask("?shoot=s1")
    d = json.loads(body) if st == 200 else {}
    case("open-shoot by a shoot's id: that shoot's own folder is opened, and the words name it", st == 200 and d.get("ok") and d.get("words") == "Opened 2026-06-24 Beach in %s." % APP, (st, body[:200]))
    st, body = ask("?shoot=s2")
    case("the second shoot opens its own folder, not the first's", st == 200 and json.loads(body).get("words") == "Opened 2026-06-25 Palm grove in %s." % APP, body[:200])
    st, body = ask("?shoot=s9")
    case("a shoot the backup does not have: nothing opened, said plainly", st == 200 and json.loads(body) == {"ok": False, "words": first_look.OUR_WORDS["no_shoot"]}, body[:200])
    st, body = ask("?path=" + urllib.parse.quote(str(night)))
    case("a place on the drive in the ask is not looked at: no shoot named, nothing opened", st == 200 and json.loads(body).get("ok") is False, body[:200])
    st, body = ask("?shoot=s1", {"Sec-Fetch-Site": "cross-site"})
    case("another website's ask is refused (403)", st == 403, st)
    st, body = ask("?shoot=s1", {"Host": "evil.example:%s" % base.rsplit(":", 1)[1]})
    case("an ask under another name is refused (403)", st == 403, st)
    st, body = ask("?shoot=s1", {"Sec-Fetch-Site": "same-origin"})
    case("the report's own page may ask", st == 200 and json.loads(body).get("ok") is True, (st, body[:120]))
    # the three older routes that open a folder window or play a clip: another website's ask is refused there too
    for route in ("/open?path=" + urllib.parse.quote(str(night)), "/play?file=x.mp4", "/open-clips?shoot=s1"):
        st, body = http(base + route, {"Sec-Fetch-Site": "cross-site"})
        case("another website's ask of %s is refused (403)" % route.split("?")[0], st == 403, st)
    st, body = http(base + "/open?path=" + urllib.parse.quote("/no folder of this report"), {"Sec-Fetch-Site": "same-origin"})
    case("...and the report's own page is still answered there (a folder the report does not name: said plainly, nothing opened)",
         st == 200 and json.loads(body).get("ok") is False, (st, body[:160]))
    # a folder that is gone, and one that the records point outside the backup
    studio = Path(night) / "_studio"
    keep = (studio / "shoots.json").read_text(encoding="utf-8")
    shutil.move(str(Path(night) / "2026-06-25 Palm grove"), str(Path(night) / "moved away"))
    st, body = ask("?shoot=s2")
    case("a folder moved or renamed by hand: her line, and nothing opened",
         st == 200 and json.loads(body) == {"ok": False, "words": first_look.WORDS["moved"].format(files_app=APP)}, body[:300])
    d = json.loads(keep)
    d["shoots"][1]["folder"] = "moved away"
    (studio / "shoots.json").write_text(json.dumps(d), encoding="utf-8")
    st, body = ask("?shoot=s2")
    case("the folder is read from the records each time: after a rename the same button opens the new folder", st == 200 and json.loads(body).get("words") == "Opened moved away in %s." % APP, body[:200])
    outside = Path(night).parent / "outside the backup"
    outside.mkdir(exist_ok=True)
    for bad in ("../outside the backup", str(outside), ".", ""):
        d["shoots"][1]["folder"] = bad
        (studio / "shoots.json").write_text(json.dumps(d), encoding="utf-8")
        st, body = ask("?shoot=s2")
        case("records that point %r: nothing outside the backup's own shoot folders is opened" % bad, st == 200 and json.loads(body).get("ok") is False, body[:200])
    d["shoots"][1]["folder"] = 7
    (studio / "shoots.json").write_text(json.dumps(d), encoding="utf-8")
    st, body = ask("?shoot=s2")
    case("a folder that is not text in the records: an answer in plain words, never an error page", st == 200 and json.loads(body).get("ok") is False, (st, body[:200]))
    shutil.move(str(Path(night) / "moved away"), str(Path(night) / "2026-06-25 Palm grove"))
    (studio / "shoots.json").write_text(keep, encoding="utf-8")
    st, body = ask("?shoot=s2")
    case("put back: it opens again", st == 200 and json.loads(body).get("ok") is True, body[:200])
    # a shoot on two cards: each card's section asks its own card
    st, body = ask("?shoot=s1", b=cards_base + "/card/1")
    case("card 1's section opens card 1's shoot", st == 200 and json.loads(body).get("words") == "Opened 2026-06-24 Getting ready in %s." % APP, (st, body[:200]))
    st, body = ask("?shoot=s1", b=cards_base + "/card/2")
    case("card 2's section opens card 2's shoot (the same id, another card)", st == 200 and json.loads(body).get("words") == "Opened 2026-06-25 Reception in %s." % APP, (st, body[:200]))
    st, body = http(cards_base + "/report.html")
    case("the shoot's page is served with its one next-step line", st == 200 and body.count(b"class='next-step'") == 1, st)


# ---------------------------------------------------------------- the real page

def no_sideways(c, width):
    """Nothing on the page is wider than the phone (measured against the phone's own width: a phone zooms out to
    fit a page that is too wide, so the window as it then stands proves nothing)."""
    return c.js("document.documentElement.scrollWidth <= %d + 1 && window.innerWidth <= %d + 1" % (width, width))


def check_browser(c, base, night):
    import first_look
    import this_computer
    W, O = first_look.WORDS, first_look.OUR_WORDS
    APP = this_computer.FILES_APP
    # put the queue back to empty for this backup's second shoot only: s1 was queued by the page checks
    c.open(base + "/report.html")
    c.wait_for("document.querySelectorAll('article.shoot').length === 2", 15)
    shown = lambda sel: c.js("(() => { const e = document.querySelector(%s); if (!e) return false; const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0 && getComputedStyle(e).visibility !== 'hidden'; })()" % json.dumps(sel))   # noqa: E731
    case("in the browser: her line about the two folders shows above the shoots", shown(".why-folders") and c.text(".why-folders") == first_look.V35["two_days"].format(n=2), c.text(".why-folders"))
    # v41: the folder button and the editing queue are step 3's now (Ready to edit?, under the shoots), a row per shoot
    R1, R2 = "#edit3 .e3row[data-shoot='s1'] ", "#edit3 .e3row[data-shoot='s2'] "
    E3 = first_look.E3
    case("each shoot has its Open the folder button in its own row of step 3, under the shoots, after its queue line (v41)",
         c.js("['s1','s2'].every(i => { const a = document.querySelector(\"#edit3 .e3row[data-shoot='\" + i + \"']\"); const o = a && a.querySelector('.open-row .open-shoot'), q = a && a.querySelector('.queue');"
              " return o && q && o.textContent.trim().startsWith(%s) && (q.compareDocumentPosition(o) & Node.DOCUMENT_POSITION_FOLLOWING) && o.getBoundingClientRect().height > 20; })"
              " && document.getElementById('edit3').getBoundingClientRect().top >= document.querySelector('.shoots article.shoot:last-of-type').getBoundingClientRect().bottom - 1"
              " && !document.querySelector('article.shoot .open-shoot, article.shoot .queue')" % json.dumps(E3["open_it"])))
    c.click(R2 + ".open-shoot")
    c.wait_for("document.querySelector(%s).textContent.startsWith('Opened')" % json.dumps(R2 + ".open-state"), 10)
    said = c.text(R2 + ".open-state")
    case("a press on it: what happened is said right by that button, and only there", said == "Opened 2026-06-25 Palm grove in %s." % APP
         and c.text(R1 + ".open-state") == "" and c.js("document.getElementById('open-toast').textContent") == "", said)
    r1, r2 = c.rect(R2 + ".open-shoot"), c.rect(R2 + ".open-state")
    case("... the line sits right beside or directly under the button it belongs to", -6 <= r2["y"] - r1["y"] < r1["h"] + 24, (r1, r2))
    # the first shoot is in the queue already; the second has its button; step 3 still asks
    case("the shoot already in the queue says so on its row; the other has Add to my editing queue; step 3 still asks, in her words (v41)",
         c.js("!document.querySelector(%s) && !!document.querySelector(%s) && !!document.querySelector(%s)" % (json.dumps(R1 + ".add"), json.dumps(R1 + ".queued"), json.dumps(R2 + ".add")))
         and E3["q"] in c.text("#e3t") and E3["p_many"] in c.text("#e3t"), c.text("#e3t"))
    c.click(R2 + ".add")
    case("Add to my editing queue still opens the calendar right there", shown(R2 + ".pick"))
    c.set_value(R2 + ".pick input[type=date]", "2027-02-03")
    c.click(R2 + ".save")
    c.wait_for("!!document.querySelector(%s)" % json.dumps(R2 + ".queued"), 15)
    c.wait_for("document.getElementById('e3t').innerText.indexOf(%s) >= 0" % json.dumps(E3["done_many"]), 15)
    case("Save: the shoot is in the queue, its row says so, the button is gone, and step 3's heading says every shoot is in, and what comes next (v41)",
         "In your editing queue, due" in c.text(R2 + ".queued") and c.js("!document.querySelector(%s)" % json.dumps(R2 + ".add"))
         and E3["go"] in c.js("document.getElementById('e3t').innerText") and E3["bridge_many"] in c.js("document.getElementById('e3t').innerText"), c.js("document.getElementById('e3t').innerText"))
    q = json.loads((Path(ENV["STUDIO_HOME"]) / "queue.json").read_text(encoding="utf-8"))
    case("... and it really is in the scratch queue with that date", any(x.get("shoot") == "s2" and x.get("due") == "2027-02-03" for x in q["shoots"]))
    # (her v35: the first-look line, Pick again and Show me more are gone from the page; the picks are the shoot's pictures)
    case("no first-look line and no Pick again or Show me more on the page; the six picks are the shoot's pictures",
         c.js("document.querySelectorAll('.peeks-line, .pk.again, .pk.more, .peeks-wrap').length") == 0
         and c.js("document.querySelectorAll('article.shoot:nth-of-type(1) .pics.six .ph').length") == 6)
    case("the next step (v41: step 3) is under the shoots and above the details", c.count(".next-step") == 0
         and c.js("(() => { const n = document.getElementById('edit3').getBoundingClientRect(), s = document.querySelector('.shoots article.shoot:last-of-type').getBoundingClientRect(), d = document.querySelector('.cards').getBoundingClientRect(); return n.top >= s.bottom - 1 && n.bottom <= d.top + 1; })()"))
    case("nothing the page shows says Claude or offers a reel", c.js("!/Claude|into a reel/.test(document.body.innerText)"))
    c.click("a.where")
    c.wait_for("document.getElementById('open-toast').classList.contains('on')", 10)
    case("the where-box's own button still works", c.js("document.getElementById('open-toast').textContent").startswith("Opened"), c.js("document.getElementById('open-toast').textContent"))
    case("the page asked for nothing outside this computer and threw no error", not c.outside_requests() and not c.page_errors(), (c.outside_requests(), c.page_errors()))
    # the server gone: the button says so in place
    c.js("window.__f = window.fetch; window.fetch = () => Promise.reject(new Error('gone'))")
    c.click(R1 + ".open-shoot")
    c.wait_for("document.querySelector(%s).textContent.length > 12" % json.dumps(R1 + ".open-state"), 10)
    case("the Assistant not answering: the line by the button says so, with 'the Assistant'", c.text(R1 + ".open-state") == O["not_running"])
    c.js("window.fetch = window.__f")
    for width in (390, 336):
        c.phone(width, 844)
        c.open(base + "/report.html")
        c.wait_for("document.querySelectorAll('article.shoot').length === 2", 15)
        case("a phone (%d wide): no sideways scroll, and Open this folder is big enough to press" % width,
             no_sideways(c, width) and c.rect("#edit3 .e3row[data-shoot='s1'] .open-shoot")["h"] >= 36,
             c.js("[document.documentElement.scrollWidth, window.innerWidth]"))
    c.desktop()


def check_cards_browser(c, cards_base):
    import this_computer
    APP = this_computer.FILES_APP
    c.open(cards_base + "/report.html")
    c.wait_for("document.querySelectorAll('iframe.card-frame').length === 2", 15)
    c.wait_for("Array.from(document.querySelectorAll('iframe.card-frame')).every(f => f.contentDocument && f.contentDocument.querySelector('.open-shoot'))", 20)
    case("the shoot's page: each card's section has Open this folder on every shoot",
         c.js("Array.from(document.querySelectorAll('iframe.card-frame')).map(f => f.contentDocument.querySelectorAll('.open-shoot').length)") == [2, 1])
    c.js("document.querySelectorAll('iframe.card-frame')[1].contentDocument.querySelector('.open-shoot').click()")
    c.wait_for("document.querySelectorAll('iframe.card-frame')[1].contentDocument.querySelector('.open-state').textContent.startsWith('Opened')", 10)
    case("pressed inside card 2's section, it opens card 2's shoot", c.js("document.querySelectorAll('iframe.card-frame')[1].contentDocument.querySelector('.open-state').textContent") == "Opened 2026-06-25 Reception in %s." % APP)
    case("the next step shows once, on the shoot's page, not inside the cards",
         c.js("document.querySelectorAll('.next-step').length") == 1
         and c.js("Array.from(document.querySelectorAll('iframe.card-frame')).every(f => !f.contentDocument.querySelector('.next-step'))"))


def check_fake_night(c, work, port):
    """With Pillow: the pretend backup with real pictures and a real index, so Show me more and Rename run for real."""
    import fake_night
    import first_look
    import this_computer
    APP = this_computer.FILES_APP
    night = work / "2026-06-24 fake card"
    fake_night.main(str(night))
    code, said = run("report_page.py", str(night))
    case("(the pretend backup with pictures is made)", code == 0, said[-200:])
    srv = Server(night, port)
    try:
        c.open(srv.base + "/report.html")
        c.wait_for("document.querySelectorAll('article.shoot').length === 2", 15)
        case("two JPEG shoots in one day: no 'days', nothing about Lightroom, and no Show me more (v35)",
             c.text(".why-folders") == first_look.OUR_V35["two_shoots"].format(n=2) and c.js("!/Lightroom|first look/i.test(document.body.innerText)")
             and c.js("document.querySelectorAll('.pk.more, .peeks-more').length") == 0)
        # Rename on the page: the press still reaches the Assistant and the card says what happened, in plain
        # words that say "the Assistant" (Nicole, Nov 22). (The pretend backup has no sorted-photo records, so the rename itself
        # stops, as it should; a rename followed by Open this folder is checked on the routes.)
        c.click("#s1")
        c.type_text("Lani swim")
        c.click(".go[data-shoot='s1']")
        c.wait_for("/the Assistant/.test(document.querySelector(\".state[data-for='s1']\").textContent)", 40)
        said = c.text(".state[data-for='s1']")
        case("Rename on the page still reaches the Assistant, and what stopped it is said with 'the Assistant', never Claude",
             "Tell the Assistant and it'll sort it out." in said and "Claude" not in said, said)
        c.click("#edit3 .e3row[data-shoot='s1'] .open-shoot")      # (v41: the folder button is in step 3)
        c.wait_for("document.querySelector(\"#edit3 .e3row[data-shoot='s1'] .open-state\").textContent.startsWith('Opened')", 10)
        case("Open the folder works on the pretend backup with pictures too", c.text("#edit3 .e3row[data-shoot='s1'] .open-state") == "Opened 2026-06-24 Beach in %s." % APP,
             c.text("#edit3 .e3row[data-shoot='s1'] .open-state"))
    finally:
        srv.stop()


def summary():
    res = chrome_drive._results
    bad = [n for n, ok in res if not ok]
    print("\n%d of %d passed." % (len(res) - len(bad), len(res)) + (" FAILED: %d" % len(bad) if bad else ""), flush=True)
    return 1 if bad else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--work", help="a folder for this run, kept afterwards (default: a throwaway folder, removed at the end)")
    ap.add_argument("--port", type=int, default=9470)
    ap.add_argument("--no-chrome", action="store_true", help="the words, the pages as written and the routes only")
    a = ap.parse_args()
    if any(p in chrome_drive.NEVER_PORTS or p in (8791, 8792, 8799) for p in range(a.port, a.port + 70)):
        print("STOP: that port is one a person's own page server uses")
        return 2
    keep = bool(a.work)
    work = Path(a.work).resolve() / time.strftime("run-%H%M%S") if a.work else Path(tempfile.mkdtemp(prefix="report-v26-check-")).resolve()
    work.mkdir(parents=True, exist_ok=True)
    ENV.update({"STUDIO_HOME": str(work / "studio-home"), "STUDIO_NO_WINDOWS_FOR_TESTS": "1", "STUDIO_CARD_FOR_TESTS": "none"})
    os.environ.update(ENV)   # this program reads first_look's words itself; nothing here may touch the real ~/.studio
    servers = []
    try:
        group("the words", check_words)
        made = group("the pages, as written", check_pages, work)
        cards = group("a shoot on two cards", check_cards, work)
        if made and cards:
            one = Server(made["two_days"], a.port)
            servers.append(one)
            two = Server(cards[1], a.port + 30)
            servers.append(two)
            case("the report servers are this test's own", bool(one.base and two.base) and a.port <= one.port < a.port + 20 and a.port + 30 <= two.port < a.port + 50)
            if one.base and two.base:
                group("the report's server", check_routes, one.base, made["two_days"], two.base, cards[0], cards[1])
                if a.no_chrome or not chrome_drive.find_chrome():
                    skip("the page in a browser: " + ("not asked for" if a.no_chrome else "no Chrome on this computer"))
                else:
                    with chrome_drive.Chrome(work=str(work), size=(1280, 1500)) as c:
                        group("the report in a browser", check_browser, c, one.base, made["two_days"])
                        group("a shoot on two cards in a browser", check_cards_browser, c, two.base)
                        try:
                            import PIL  # noqa: F401
                            have = True
                        except ImportError:
                            have = False
                        if have:
                            group("Show me more and Rename, on a pretend backup with pictures", check_fake_night, c, work, a.port + 55)
                        else:
                            skip("Show me more and Rename in a browser: no Pillow here, so the pretend backup with pictures cannot be made")
    finally:
        for s in servers:
            s.stop()
        chrome_drive.stop_all()
        if not keep:
            shutil.rmtree(str(work), ignore_errors=True)
        else:
            print("kept: %s" % work, flush=True)
    return summary()


if __name__ == "__main__":
    sys.exit(main())
