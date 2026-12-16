#!/usr/bin/env python3
"""The backup report as Nicole's v35 has it (section 7): Dustin's design, colours and font, with her fixes.

  words     her lines are in the tables word for word (and in her own notes, when her pack is beside the project)
  page      the report as written: Your backups beside Back to home; the headline's two sentences on their own
            lines; the quicker fall (her numbers); the another-card box under the numbers; "Just tell me who's
            who", the first-look line with Pick again and Show me more, and "Open the folder this video clip is
            in" gone; her two-folders sentence with Put them in one folder instead; each shoot's Folder name and
            File names; the one second-copy line and its box; her next step; the folder as "Drive > Folder",
            never a path; nothing about a different drive or how shoots are named
  routes    the report's server: rename-files, join-all, join-status, next-card, the second copy's done words;
            every POST through the same-page-only guard; a press can only name one of the backup's own shoots
  next      Back up the next card: the note, the Back up a card box's line and "Not the same shoot", and a
            page-started backup that takes the note and lands on the same report (records only)
  nopicks   a page-started backup no longer chooses first-look photos; the chat's backup still asks for them
  browser   (--chrome, under tests/guard.py) the page pressed in a hidden Chrome: a folder rename that leaves the
            files alone, File names Rename with its own Save and Cancel and the live line, Put them in one folder
            instead with its ask, the second copy box with a pretend second drive, the another-card buttons, a
            phone's width

Everything is pretend: a scratch STUDIO_HOME, pretend drives and cards (temp folders), whole pretend backups made
by night.py itself. No window, nothing on the real ~/.studio, no real card or drive.

    (fixes: the review's fixes of Dec 1)
    python3 tests/report_v35_check.py [--only words,page,routes,next,nopicks] [--chrome]
"""
import json
import os
import re
import shutil
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
os.environ["STUDIO_HOME"] = tempfile.mkdtemp(prefix="scratch-studio-home-")
os.environ["STUDIO_NO_WINDOWS_FOR_TESTS"] = "1"
import report_options_check as r  # noqa: E402  (its pretend world, whole pretend backups, a report server)
t = r.t

FAILED, SKIPPED = [], []
N = [0]


def check(what, ok, detail=""):
    N[0] += 1
    print(("  ok    " if ok else "  FAIL  ") + what + ("" if ok or not detail else f"\n        {str(detail)[-1200:]}"), flush=True)
    if not ok:
        FAILED.append(what)


def skip(what, why):
    SKIPPED.append(what)
    print(f"  SKIP  {what}   [{why}]", flush=True)


def jread(p, default=None):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def listing(folder):
    folder = Path(folder)
    return sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*") if ".studio" not in p.relative_to(folder).parts
                  and "_studio" not in p.relative_to(folder).parts)


def world(work, name, groups=(5, 4), shoots=("Beach", "Palms")):
    w = r.new_world(work, name)
    w["drive"] = r.new_drive(w, "G PAPA", 2000)
    place = w["drive"] / "CLIENT WORK"
    place.mkdir()
    w["place"] = place
    t.run("studio_file.py", "set", "--drive", place, "--offered", "1", env=w["env"])
    b = r.a_backup(w, "CARD", "first card", r.DAY1, groups, list(shoots), place)
    return w, b


def page_of(w, b):
    t.run("report_page.py", b["records"], env=w["env"])
    return (b["records"] / "report.html").read_text(encoding="utf-8")


def visible(page):
    """The page's words as a reader meets them: scripts and styles out, tags out."""
    page = re.sub(r"<(script|style)\b.*?</\1>", " ", page, flags=re.S)
    import html as h
    return " ".join(h.unescape(re.sub(r"<[^>]+>", " ", page)).split())


def wait(fn, seconds=60, every=0.3):
    end = time.monotonic() + seconds
    got = fn()
    while not got and time.monotonic() < end:
        time.sleep(every)
        got = fn()
    return got


HERS = {   # her lines, typed here from UPDATE-v35.md (section 7) and her mock-up, so a change to a table is caught
    "backups": "Your backups",
    "lede1": "Every photo was copied to your drive and checked against the card, byte for byte.",
    "lede2": "Your memory card is exactly as it was: nothing on it was changed, renamed or deleted.",
    "next_q": "Got another card from this shoot?", "next_small": "Its photos go in the same folder as these.", "next_btn": "Back up the next card",
    "new_q": "Have a different shoot to back up?", "new_small": "It gets its own folder and its own report.", "new_btn": "Back up a new shoot",
    "two_days": "They were taken on 2 different days, so each one has its own folder.",
    "one_instead": "Put them in one folder instead", "one_ask": "Put both in one folder?", "one_yes": "Yes, put them together", "cancel": "Cancel",
    "one_done": "✓ Done. They're in one folder now.",
    "folder_name": "Folder name", "folder_saved": "✓ Saved. The folder is renamed.",
    "file_names": "File names", "rename": "Rename", "save": "Save",
    "files_will": "Your files will be named Name_0001.CR2", "files_saved": "✓ Saved. 231 files renamed.",
    "two_q": "Want a second backup, for extra security?", "two_btn": "Make a second copy",
    "two_p": "The same folders and photos, on another drive, checked one by one the same way. Keep your card in until it's done.",
    "two_plug": "Don't see your drive? Plug it in and it shows up here.", "two_go": "Make the second copy",
    "two_done": "✓ Second copy made on Big Kahuna. Every photo checked.",
    "start": "Open your folder to start editing.",
    "come_back": "When your edits are done, come back to your home base to start creating your content.",
}


def words(work):
    print("Her words, whole")
    sys.path.insert(0, str(t.SCRIPTS))
    import first_look
    import report_page
    F, R = first_look.V35, report_page.V35
    got = {"backups": R["backups"], "next_q": R["next_q"], "next_small": R["next_small"], "next_btn": R["next_btn"],
           "new_q": R["new_q"], "new_small": R["new_small"], "new_btn": R["new_btn"],
           "two_days": F["two_days"].format(n=2), "one_instead": F["one_instead"], "one_ask": F["one_ask"], "one_yes": F["one_yes"],
           "cancel": F["cancel"], "one_done": F["one_done"], "folder_name": F["folder_name"], "folder_saved": F["folder_saved"],
           "file_names": F["file_names"], "rename": F["rename"], "save": F["save"],
           "files_will": F["files_will"].format(example="Name_0001.CR2"), "files_saved": F["files_saved"].format(n=231),
           "two_q": R["two_q"], "two_btn": R["two_btn"], "two_p": R["two_p"], "two_plug": R["two_plug"], "two_go": R["two_go"],
           "two_done": R["two_done"].format(drive="Big Kahuna"), "start": F["start"], "come_back": F["come_back"]}
    for k, want in HERS.items():
        if k in got:
            check(f"hers, word for word: {want}", got[k] == want, got[k])
    check("the heading of her box: Make a second backup (v41, the same words as step 2's button), the last two words in the report's coral",
          "".join(R["two_h"]) == "Make a second backup" == report_page.V41["step2_btn"] and R["two_h"][1] == "second backup")
    check("after a copy is made: her 'Two copies' line", R["two_both"].format(main="G PAPA", second="Big Kahuna") == "✓ Two copies: G PAPA and Big Kahuna")
    check("one file is 'file'", F["files_saved_one"] == "✓ Saved. 1 file renamed.")
    check("the next step the instructions and every other reader take is hers too", first_look.OUR_WORDS["come_back"] == HERS["come_back"])
    ours = list(first_look.OUR_V35.values()) + list(report_page.OUR_V35.values()) + list(F.values()) + [x for x in R.values() if isinstance(x, str)]
    check("no line of ours or hers says Claude or 'your assistant', and none has a long dash",
          not any(re.search(r"\bClaude\b|your assistant|—", x) for x in ours), [x for x in ours if re.search(r"Claude|your assistant|—", x)])
    # her own notes, when her pack is beside the project (never pushed): each line is really hers
    pack = next((p for p in (ROOT / "reference-private", ROOT.parent / "hf-tools" / "reference-private")
                 if (p / "nicole-handoff-v35-2026-12-01").is_dir()), None)
    if not pack:
        skip("her lines looked up in her own v35 notes", "her pack is not beside the project (it is never pushed)")
        return
    hers_dir = pack / "nicole-handoff-v35-2026-12-01" / "The Assistant - handoff v35"
    text = (hers_dir / "UPDATE-v35.md").read_text(encoding="utf-8") + (hers_dir / "mock-ups" / "backup-report-how-it-was-made.py").read_text(encoding="utf-8")
    flat = " ".join(text.replace("’", "'").split())
    for k in ("backups", "next_q", "next_small", "next_btn", "new_q", "new_small", "new_btn", "two_days", "one_instead", "one_ask", "one_yes",
              "one_done", "folder_saved", "two_q", "two_btn", "two_p", "two_plug", "two_go", "two_done", "start", "come_back", "lede2"):
        check(f"in her notes: {HERS[k]}", HERS[k].replace("’", "'") in flat)
    check("her fall numbers are in her own script: 40 flights, 2200, 1600 plus up to 400, no wait, 1.2 s for the pictures",
          all(x in text for x in ("const N=40, dur=2200", "const d=1600+Math.random()*400", "play(); },0)", "sleep(1200)")))


def page(work):
    print("The report as written")
    sys.path.insert(0, str(t.SCRIPTS))
    import first_look
    import report_page
    w, b = world(work, "page")
    if not b:
        return
    (w["home"] / "posting-url.txt").write_text("http://127.0.0.1:8999/posting.html\n", encoding="utf-8")
    os.environ.update(w["env"])        # what this test builds in its own process sees the same pretend drives
    html_ = page_of(w, b)
    seen = visible(html_)
    # 1. Your backups, beside Back to home
    bar = html_[html_.find("<div class='bar'>"):html_.find("<section class='wrap hero'>")]
    check("1. a Your backups button sits right after Back to home in the bar, and goes to the backups page on this computer",
          bar.find("Back to home") < bar.find(">Your backups</a>") and "href='http://127.0.0.1:8999/backups'" in bar and "href='http://127.0.0.1:8999/home'" in bar, bar[:600])
    (w["home"] / "posting-url.txt").write_text("http://evil.example/posting.html\n", encoding="utf-8")
    check("... and an address that is not this computer's is never written into the page", "evil.example" not in page_of(w, b))
    (w["home"] / "posting-url.txt").write_text("http://127.0.0.1:8999/posting.html\n", encoding="utf-8")
    # 2. the two sentences, each on its own line; full width
    check("2. the two sentences under the headline, the card sentence on its own line",
          HERS["lede1"] + "<br>" + HERS["lede2"] in html_, html_[html_.find("<p class='lede'>"):][:400])
    check("2. the headline and its lines run the full width (no max-width, no balancing), and so does What's on the card",
          ".hero .h1{max-width:none;text-wrap:initial}" in html_ and ".hero .lede{max-width:none}" in html_
          and ".shoots-head .h2{text-wrap:initial}" in html_ and ".shoots-head .lede{max-width:none}" in html_)
    check("the look is still the report's own (look.py's font and colours; no Helvetica, nothing from the home look)",
          "var(--sans)" in html_ and "var(--coral)" in html_ and "#EDEAE4" not in html_ and "#D9603A" not in html_ and "font-family:Helvetica" not in html_)
    # 3. the fall
    m = re.search(r"var D=(\{.*?\}), box=", html_)
    d = json.loads(m.group(1)) if m else {}
    check("3. the fall gets her numbers: 40 flights every time, 2200, 1600 plus up to 400, no wait, 1.2 s for pictures",
          (d.get("n"), d.get("dur"), d.get("flight"), d.get("more"), d.get("wait"), d.get("load")) == (40, 2200, 1600, 400, 0, 1200), d)
    js = report_page.FALL_JS
    check("3. ... and the script flies exactly that many, with those times, and still not at all with reduced motion",
          "const N=FALL_N, dur=FALL_DUR" in js and "FLIGHT_MS+Math.random()*FLIGHT_MORE" in js and "},FALL_WAIT)" in js and "sleep(LOAD_MS)" in js
          and "Math.max(24" not in js and "prefers-reduced-motion: reduce" in js and js.find("prefers-reduced-motion") < js.find("function play") )
    # 4. another card, right under the numbers
    at_stats, at_nx, at_shoots = html_.find("<div class='stats'>"), html_.find("id='nx'"), html_.find("class='shoots-head'")
    check("4. the another-card box is right under the numbers, above the shoots", 0 < at_stats < at_nx < at_shoots)
    box = html_[at_nx:html_.find("</div></div>", html_.find("id='nx-say'"))]
    # v41: the box is steps 1 and 2 (another card, then a second backup); a different shoot is its own line under the shoots
    V41 = report_page.V41
    new_at = html_.find("class='nx2-new'")
    new_line = html_[new_at:html_.find("</section>", new_at)]
    check("4. her two questions, each with its line and its button, the first one coral (v41: step 1 in the box, a different shoot under the shoots)",
          V41["step1_q"] in box and HERS["next_btn"] in box and "class='rp-pill coral' data-k='next'" in box
          and html_.rfind("</article>") < new_at and all(HERS[k] in new_line for k in ("new_q", "new_small", "new_btn")) and "class='rp-pill' data-k='new'" in new_line
          and html_.count("data-k='next'>") == 1 and html_.count("data-k='new'>") == 1, box)
    # (review of Dec 1) the small line says what really happens: the same report, a folder of its own. Her sentence
    # ("...the same folder as these") is kept in the table for the day it is true, behind one switch.
    check("4. under 'Got another card', the page says what happens today (same report, its own folder), not 'the same folder as these'",
          report_page.NEXT_CARD_SAME_FOLDER is False and report_page.OUR_V35["next_small_report"] in box and HERS["next_small"] not in seen
          and "same report" in report_page.OUR_V35["next_small_report"] and "folder of their own" in report_page.OUR_V35["next_small_report"], box)
    was = report_page.NEXT_CARD_SAME_FOLDER
    report_page.NEXT_CARD_SAME_FOLDER = True
    try:
        check("4. ... and the one switch puts her sentence back", HERS["next_small"] in report_page.next_card_box() and report_page.OUR_V35["next_small_report"] not in report_page.next_card_box())
    finally:
        report_page.NEXT_CARD_SAME_FOLDER = was
    check("4. what a press did is said inside the box itself", "id='nx-say' role='status'" in box)
    # 5. gone
    check("5. gone: Just tell me who's who (and its made-up names)", "who's who" not in seen and "Lani" not in seen and "class='talk'" not in html_)
    check("5. gone: the first-look line, Pick again and Show me more (and their script)",
          "Pick again" not in html_ and "Show me more" not in html_ and "peeks-wrap" not in html_.split("</style>")[-1] and "peekPicker" not in html_
          and first_look.OUR_WORDS["first_look"] not in seen)
    check("5. gone: Open the folder this video clip is in", "Open the folder this video clip is in" not in html_)
    # 6. two folders or one
    head = html_[at_shoots:html_.find("<div class='shoots'>")]
    check("6. two shoots in one day: our line that claims no days, with her button",
          first_look.OUR_V35["two_shoots"].format(n=2) in visible(head) and HERS["one_instead"] in head, visible(head))
    check("6. the button asks first: her question, Yes, put them together, Cancel, hidden until pressed",
          "class='tg-ask' hidden" in head and HERS["one_ask"] in head and HERS["one_yes"] in head and ">Cancel</button>" in head
          and "class='tg-state' role='status'" in head, head)
    groups = {"g1": {"start": "2026-06-04T09:00:00"}, "g2": {"start": "2026-06-05T09:00:00"}, "g3": {"start": "2026-06-05T15:00:00"}}
    two = [{"id": "s1", "folder": "A", "groups": ["g1"]}, {"id": "s2", "folder": "B", "groups": ["g2"]}]
    check("6. her sentence is used only when each shoot really was a day of its own",
          first_look.why_folders_v35(two, groups) == HERS["two_days"]
          and first_look.why_folders_v35([two[0], {"id": "s2", "folder": "B", "groups": ["g2"]}, {"id": "s3", "folder": "C", "groups": ["g3"]}], groups)
          == first_look.OUR_V35["two_shoots"].format(n=3)
          and first_look.why_folders_v35(two[:1], groups) == "" and first_look.why_folders_v35([two[0], {"id": "s2", "groups": ["g2"]}], groups) == "")
    # 7. each shoot's box
    arts = re.findall(r"<article class='shoot'>.*?</article>", html_, flags=re.S)
    check("7. two shoots: each has its number (01, 02)", len(arts) == 2 and "<span class='n'>01</span>" in arts[0] and "<span class='n'>02</span>" in arts[1])
    a = arts[0] if arts else ""
    check("7. Folder name: her label on his name field (the pen, the box, the coral Rename), with a new-folder-name hint",
          "<label for='s1'>Folder name</label>" in a and "<span class='pen'>" in a and "placeholder='Type a new folder name'" in a
          and "<button class='go' type='button' data-shoot='s1'>Rename</button>" in a, a[:1500])
    check("7. no 'Filed as... everything gets renamed to match' line, and no 'What should I call this one?'",
          "Filed as" not in a and "renamed to match" not in a and "What should I call this one" not in html_)
    files = a[a.find("<div class='files'"):a.find("<div class='open-row'")]
    check("7. File names: a small label, ONE example (the first photo's own name now), and a Rename link",
          "<span class='fl-lab'>File names</span>" in files and files.count("<code>") == 1 and "<code>IMG_4471.JPG</code>" in files
          and "class='fl-link fl-open'>Rename</button>" in files, files)
    check("7. ... which opens a box with its own Save and Cancel, hidden until then, starting from the shoot's name as a file can carry it",
          "class='fl-ed' hidden" in files and "data-start='Beach'" in files and "fl-save'>Save</button>" in files and "fl-cancel'>Cancel</button>" in files
          and "data-suffix='.JPG'" in files and "class='fl-note fl-pv' hidden" in files and "data-for='files:s1'" in files, files)
    # v41: the folder button and the editing queue moved out of each shoot into step 3 under the shoots
    order = [a.find(x) for x in ("class='recap'", "<div class='name'>", "<div class='files'")]
    check("7. in his order: the description, Folder name, File names (v41: the folder button and the queue are step 3's)", order == sorted(order) and min(order) > 0
          and "<div class='open-row'" not in a and "<div class='queue'" not in a, order)
    e3 = html_[html_.find("id='edit3'"):html_.find("id='e3-words'")]
    check("7. kept: the date tag on the shoot; and in step 3, under the shoots, a folder button and Add to my editing queue for each shoot, by its id",
          "class='tag sun'" in a and html_.rfind("</article>") < html_.find("id='edit3'") and first_look.E3["q"] in e3
          and all(f"class='queue' data-shoot='{i}'" in e3 and f"class='open-row' data-shoot='{i}'" in e3 for i in ("s1", "s2"))
          and e3.count("Add to my editing queue") == 2 and e3.count("class='open-shoot'") == 2, e3[:600])
    # one shoot: no number
    w1, b1 = world(work, "page-one", groups=(4,), shoots=("Beach",))
    if b1:
        one = page_of(w1, b1)
        check("7. one shoot on the card: no 01", "<span class='n'>" not in one and one.count("<article class='shoot'>") == 1)
        check("6. one shoot: no two-folders sentence and no button", "<div class='together'" not in one and "class='tg-pill tg-open'" not in one and "<p class='lede why-folders'>" not in one)
    # 9. one line, and its own box
    at_two = html_.find("id='opt-second'")
    line = html_[at_two:html_.find("</button>", at_two)]
    check("9. one line: her question and its button (v41: step 2, Make a second backup)", V41["step2_q"] in line and f"id='sc-open'>{V41['step2_btn']}" in line
          and html_.count("id='sc-open'") == 1, line[:400])
    at_box = html_.find("<section class='wrap' id='opts'>")
    line = html_[at_box:html_.find("</section>", at_box)]
    check("9. its own box, closed until pressed: her heading, her sentence, the plug-it-in line, Make the second copy, Cancel, a bar",
          "id='sc-panel' hidden" in line and "<h3 id='sc-h'>Make a <em>second backup</em></h3>" in line and HERS["two_p"].replace("'", "&#x27;") in line
          and HERS["two_plug"].replace("'", "&#x27;") in line and f"id='sc-go' disabled>{HERS['two_go']}</button>" in line
          and "id='sc-cancel'>Cancel</button>" in line and "id='sc-bar' hidden" in line, line)
    check("9. gone from the report: Anything you'd like to change?, Use a different drive next time, Change how my shoots are named, This shoot continues on another card, Do this after every backup",
          not any(x in html_ for x in ("like to change?", "Use a different drive next time", "Change how my shoots are named", "This shoot continues on another card",
                                       "Do this after every backup", "id='nd-open'", "id='nm-open'", "id='oc-open'", "id='ns-open'")))
    check("9. ... while the routes behind them still answer for the chat and the backups page (they are still in the server)",
          all(x in (t.SCRIPTS / "serve_report.py").read_text(encoding="utf-8") for x in ('"/next-drive"', '"/naming"', '"/link-card"')))
    # 10. the next step
    at_next = html_.find("<p class='next-step'>")
    at_next = html_.find("id='edit3'")
    check("10. the next step in her words, under the shoots (v41: step 3, Ready to edit?, in place of the next-step line; above a different shoot)",
          first_look.E3["q"] in html_[at_next:at_next + 400] and "<p class='next-step'>" not in html_ and html_.rfind("</article>") < at_next < new_at, html_[at_next:at_next + 300])
    # 11. the folder, never a path
    where = html_[html_.find("where-card"):]
    check("11. Where your photos are says the drive and the folder as names: G PAPA › CLIENT WORK",
          "<p class='path'>G PAPA › CLIENT WORK</p>" in where, where[:400])
    check("11. no place on a drive is among the words a reader sees anywhere on the report", r.no_path(w, seen) and "/Volumes" not in seen, seen[:300])
    check("11. the rule itself: a drive and its folders as names", report_page.path_words(w["place"] / "Sub") == "G PAPA › CLIENT WORK › Sub" and report_page.path_words("") == "")
    check("the page asks its routes by relative address (so they work inside /card/N/) and loads nothing from outside",
          "fetch('/" not in html_ and all(f"fetch('{x}'" in html_ for x in ("rename-files", "join-all", "join-status", "next-card", "second-drives", "second-copy"))
          and "https://" not in html_.replace("https:'", ""))
    check("nothing a reader sees says Claude or 'your assistant'", not re.search(r"\bClaude\b|your assistant", seen), re.findall(r".{30}(?:Claude|your assistant).{30}", seen))
    # never on a sample, a problem, a folder backup, or one card inside a shoot's page
    man = jread(b["records"] / "manifest.json")
    card_page = report_page.build(dict(man), b["records"], card={"n": 1, "of": 2, "shoot": "x"})
    check("the another-card box is not inside one card of a shoot's page", "id='nx'" not in card_page)
    check("... nor on a sample backup, nor one with a problem, nor a folder backup (which has no card)",
          "id='nx'" not in report_page.build(dict(man, sample={"kept": 2, "of": 9}), b["records"])
          and "id='nx'" not in report_page.build(dict(man, problems=["x"]), b["records"])
          and "id='nx'" not in report_page.build(dict(man, source_kind="folder"), b["records"]))
    check("a folder backup's second-copy box does not say to keep a card in",
          "Keep your card in" not in report_page.build(dict(man, source_kind="folder"), b["records"]).split("id='sc-panel'")[1].split("</section>")[0])
    check("the fall never plays on a sample or a problem (as before)",
          "FALL_N" not in report_page.build(dict(man, sample={"kept": 2, "of": 9}), b["records"]) and "FALL_N" not in report_page.build(dict(man, problems=["x"]), b["records"])
          and "FALL_N" in html_)
    # a backup that already has a second copy, every file checked: "Two copies"
    second = r.new_drive(w, "Big Kahuna", 1000)
    both = dict(man, second=str(second), second_layout="main", files={k: dict(v, second={"ok": True}) for k, v in man["files"].items()})
    made = report_page.build(both, b["records"])
    seg = made[made.find("id='opt-second'"):]
    check("a backup with a second copy, every file checked: 'Two copies: G PAPA and Big Kahuna' in place of the question and the button",
          "<span class='ok' id='sc-made'>✓ Two copies: G PAPA and Big Kahuna</span>" in seg and "id='sc-open' hidden" in seg, seg[:500])    # (v41: step 2's heading stays, the button goes)


def routes(work):
    print("The report's server")
    sys.path.insert(0, str(t.SCRIPTS))
    import first_look
    import report_page
    w, b = world(work, "routes", groups=(4, 3))
    if not b:
        return
    st = b["records"]
    srv, base = r.serve(w, st)
    try:
        port = base.rsplit(":", 1)[1]
        # the guards
        code, _ = r.post(base, "/rename-files", {"shoot": "s1", "name": "Smith"}, Origin="http://evil.example")
        check("rename-files from another website: refused, nothing renamed", code == 403 and not (st / "rename-log.json").exists(), code)
        code, _ = r.post(base, "/join-all", {}, Origin="http://evil.example")
        check("join-all from another website: refused", code == 403 and not (st / "join-log.json").exists(), code)
        code, _ = r.post(base, "/next-card", {"kind": "next"}, Origin="http://evil.example")
        check("next-card from another website: refused, no note written", code == 403 and not (w["home"] / "next-card.json").exists(), code)
        code, _ = r.post(base, "/rename-files", {"shoot": "s1", "name": "Smith"}, **{"Sec-Fetch-Site": "cross-site"})
        check("a cross-site press is refused too", code == 403)
        code, j = r.jpost(base, "/rename-files", {"shoot": "s1", "name": "Smith", "path": "/tmp/x"})
        check("rename-files with anything but a shoot and a name: refused", code == 400 and j.get("ok") is False, j)
        code, j = r.jpost(base, "/rename-files", {"shoot": "s1", "name": "   ...  "})
        check("no usable name: refused in plain words", code == 400 and j.get("words") == first_look.OUR_V35["files_type"], j)
        code, j = r.jpost(base, "/rename-files", {"shoot": "../../x", "name": "Smith"})
        check("a shoot that is not one of this backup's own: refused, nothing run", code == 404 and j.get("words") == first_look.OUR_WORDS["no_shoot"], j)
        code, j = r.jpost(base, "/join-all", {"shoots": ["s1"]})
        check("join-all takes nothing from the page", code == 400, j)
        code, j = r.jpost(base, "/next-card", {"kind": "other"})
        check("next-card takes only next or new", code == 400, j)
        req_status, body = r.get(base, "/join-status")
        check("join-status before any press: none", req_status == 200 and json.loads(body) == {"state": "none"}, body)
        import urllib.request
        try:
            q = urllib.request.Request(base + "/join-status", headers={"Origin": "http://evil.example"})
            urllib.request.urlopen(q, timeout=10)
            refused = False
        except Exception as e:  # noqa: BLE001
            refused = getattr(e, "code", None) == 403
        check("join-status asked by another website: refused", refused)

        # a folder rename from the page: the folder, not the files
        code, _ = r.post(base, "/rename", {"shoot": "s2", "name": "Garden"})
        got = wait(lambda: (r.jget(base, "/rename-status").get("s2") or {}).get("state") in ("done", "problem") and r.jget(base, "/rename-status")["s2"])
        check("Rename on a folder: 'Saved. The folder is renamed.' (her words), marked as really done",
              got and got.get("state") == "done" and got.get("line") == HERS["folder_saved"] and got.get("ok") is True, got)
        check("... the folder has the new name and its files kept theirs",
              [x for x in listing(w["place"]) if x.startswith("Garden_06-04-26/")] == [f"Garden_06-04-26/IMG_{4475 + n}.JPG" for n in range(3)], listing(w["place"]))
        r.post(base, "/rename", {"shoot": "s2", "name": "Garden"})
        got = wait(lambda: (r.jget(base, "/rename-status").get("s2") or {}).get("line") == first_look.OUR_V35["folder_same"] and r.jget(base, "/rename-status")["s2"])
        check("the same name again: 'Already called that.', not marked as a save", got and not got.get("ok"), r.jget(base, "/rename-status"))

        # File names Rename
        code, j = r.jpost(base, "/rename-files", {"shoot": "s1", "name": "The Smiths"})
        check("rename-files: queued", code == 200 and j == {"ok": True}, j)
        got = wait(lambda: (r.jget(base, "/rename-status").get("files:s1") or {}).get("state") in ("done", "problem") and r.jget(base, "/rename-status")["files:s1"])
        check("... and when it is done: 'Saved. 4 files renamed.' (her words, with the count the script gave)",
              got and got.get("state") == "done" and got.get("line") == "✓ Saved. 4 files renamed." and got.get("ok") is True, got)
        check("... on the drive: Name_0001 to 0004 in that shoot's folder, the folder's name as it was",
              [x for x in listing(w["place"]) if x.startswith("Beach_06-04-26/")] == [f"Beach_06-04-26/The-Smiths_{n:04d}.JPG" for n in range(1, 5)], listing(w["place"]))
        # the rebuild is a process of its own and lands a moment after the status says done (GitHub's slow Mac, Dec 1)
        again = wait(lambda: (lambda t: t if "<code>The-Smiths_0001.JPG</code>" in t else None)((st / "report.html").read_text(encoding="utf-8")), 60) or (st / "report.html").read_text(encoding="utf-8")
        check("... and the report, rebuilt, shows the new example", "<code>The-Smiths_0001.JPG</code>" in again)
        r.jpost(base, "/rename-files", {"shoot": "s1", "name": "The Smiths"})
        got = wait(lambda: (r.jget(base, "/rename-status").get("files:s1") or {}).get("line") == first_look.OUR_V35["files_same"] and r.jget(base, "/rename-status")["files:s1"])
        check("the same name again: 'Your files are already named that.'", bool(got) and not got.get("ok"), r.jget(base, "/rename-status"))
        # a name that is taken: the script's own plain words reach the page, with no path
        (w["place"] / "Beach_06-04-26" / "Other_0002.JPG").write_bytes(b"their own")
        r.jpost(base, "/rename-files", {"shoot": "s1", "name": "Other"})
        got = wait(lambda: (r.jget(base, "/rename-status").get("files:s1") or {}).get("state") == "problem" and r.jget(base, "/rename-status")["files:s1"])
        check("a name that is taken: said in plain words beside the box, no path, nothing renamed",
              got and "already called Other_0002.JPG" in got.get("line", "") and "Pick a different name" in got["line"] and r.no_path(w, got["line"])
              and (w["place"] / "Beach_06-04-26" / "The-Smiths_0001.JPG").is_file(), got)
        (w["place"] / "Beach_06-04-26" / "Other_0002.JPG").unlink()     # (the test's own file)

        # Put them in one folder instead: a refusal is said in plain words beside the button, and nothing moves
        before_join = listing(w["place"])
        code, _ = r.post(base, "/queue", {"shoot": "s2", "due": "2027-03-01"})
        r.jpost(base, "/join-all", {})
        got = wait(lambda: r.jget(base, "/join-status").get("state") in ("done", "problem") and r.jget(base, "/join-status"))
        check("a shoot that is in the editing queue with a due date: the join is refused, said in the script's own plain words, no path",
              code == 200 and got and got.get("state") == "problem" and "is in your editing queue with a due date" in got.get("line", "")
              and "Take it out of your queue first" in got["line"] and r.no_path(w, got["line"]) and "STOP" not in got["line"], got)
        check("... and nothing was moved or put on record", listing(w["place"]) == before_join and not (st / "join-log.json").exists())
        q = jread(w["home"] / "queue.json")
        for x in q["shoots"]:
            if x.get("shoot") == "s2":
                x["status"], x["due"] = "archived", None       # (taken out of the queue again, as Take out of my queue does)
        (w["home"] / "queue.json").write_text(json.dumps(q), encoding="utf-8")
        code, j = r.jpost(base, "/join-all", {})
        check("join-all: queued", code == 200 and j == {"ok": True}, j)
        got = wait(lambda: r.jget(base, "/join-status").get("state") in ("done", "problem") and r.jget(base, "/join-status"))
        check("... and when it is done: 'Done. They're in one folder now.' (her words)", got == {"state": "done", "line": HERS["one_done"], "ok": True}, got)
        folders = sorted(p.name for p in w["place"].iterdir() if p.is_dir() and not p.name.startswith("."))
        check("... on the drive: one shoot folder, with every photo of both in it under the names they had",
              folders == ["Beach_06-04-26"] and len([x for x in listing(w["place"]) if x.endswith(".JPG")]) == 7, listing(w["place"]))
        joined = (st / "report.html").read_text(encoding="utf-8")
        check("... and the report, rebuilt: one shoot, no number, no button, and a line that says they are together",
              joined.count("<article class='shoot'>") == 1 and "<span class='n'>" not in joined and "tg-open" not in joined.split("</style>")[-1].split("<script>")[0]
              and first_look.OUR_V35["together_plain"] in joined and "id='together'" in joined, joined[joined.find("shoots-head"):][:900])
        check("the together line is hers when the joined shoots were on different days",
              first_look.together_line({"joined": [{"id": "s2"}], "groups": ["a", "b"]}, {"a": {"start": "2026-06-04T09:00:00"}, "b": {"start": "2026-06-05T09:00:00"}})
              == first_look.V35["together"] and first_look.together_line({"groups": ["a"]}, {"a": {"start": "2026-06-04T09:00:00"}}) == "")

        # the next card
        code, j = r.jpost(base, "/next-card", {"kind": "next"})
        note = jread(w["home"] / "next-card.json", {})
        check("Back up the next card: the note names this backup (its records, the name a page shows, when)",
              code == 200 and Path(note.get("with") or "").resolve() == st.resolve() and note.get("name") == "Beach" and note.get("when"), str(j) + str(note))
        check("... with no page server (inside a test) the press says so in plain words rather than going nowhere",
              j.get("ok") is False and j.get("words") == report_page.OUR_V35["next_cant"] and r.no_path(w, j), j)
        code, j = r.jpost(base, "/next-card", {"kind": "new"})
        check("Back up a new shoot: the note is emptied (kept, never removed)", (w["home"] / "next-card.json").is_file() and jread(w["home"] / "next-card.json", {}).get("with") is None)
        # second-status: her done words
        second = r.new_drive(w, "Big Kahuna", 1000)
        code, out = t.run("second_copy.py", st, "--to", second, env=w["env"])
        s2 = r.jget(base, "/second-status")
        check("second-status for a copy that is made: her words for the box and for the line that stays",
              code == 0 and s2.get("state") == "done" and s2.get("made") == HERS["two_done"] and s2.get("both") == "✓ Two copies: G PAPA and Big Kahuna", s2)
        check("no answer of the server holds a path", r.no_path(w, json.dumps([s2, r.jget(base, "/rename-status"), r.jget(base, "/join-status"), r.jget(base, "/second-drives")])))
    finally:
        srv.terminate()


def next_(work):
    print("The next card of a shoot")
    sys.path.insert(0, str(t.SCRIPTS))
    w, b = world(work, "next", groups=(3,), shoots=("Wedding",))
    if not b:
        return
    env = w["env"]
    code, out = t.run("next_card.py", "show", env=env)
    check("nothing waiting to begin with", code == 0 and "No card is waiting" in out, out)
    code, out = t.run("next_card.py", "note", b["records"], env=env)
    check("a note: the next card goes on the same report as that backup, said by its shoot's name", code == 0 and "the same report as Wedding" in out, out)
    # the Back up a card box says so, with a way out
    snippet = ("import sys, json; sys.path.insert(0, %r); import backup_popup; s = backup_popup.state(); w = backup_popup.page_words(); "
               "print(json.dumps({'next': s.get('next_card'), 'line': w.get('next_line'), 'off': w.get('next_off')}))" % str(t.SCRIPTS))
    code, out = t.run_python(["-c", snippet], env=env)
    got = json.loads(out.strip().splitlines()[-1]) if code == 0 else {}
    check("the Back up a card box is told: this card goes on the same report as Wedding, with 'Not the same shoot'",
          got == {"next": "Wedding", "line": "This card goes on the same report as {name}.", "off": "Not the same shoot"}, out)
    box = (t.SCRIPTS / "backup_popup.py").read_text(encoding="utf-8")
    check("... its script draws that line and the way out, and the way out is a guarded POST of its own",
          "S.next_card && BW.next_line" in box and "'/backup-next-off'" in box and '"/backup-next-off"' in box.split("POST_ROUTES")[1][:300])
    # too old, or its backup gone: not used
    note = jread(w["home"] / "next-card.json")
    (w["home"] / "next-card.json").write_text(json.dumps(dict(note, when="2020-01-01T00:00:00")), encoding="utf-8")
    code, out = t.run("next_card.py", "show", env=env)
    check("a press from long ago is not used", "No card is waiting" in out, out)
    (w["home"] / "next-card.json").write_text(json.dumps(dict(note, **{"with": str(w["base"] / "nowhere")})), encoding="utf-8")
    code, out = t.run("next_card.py", "show", env=env)
    check("nor one for a backup that cannot be found", "No card is waiting" in out, out)
    # a page-started backup takes the note and lands on that report
    t.run("next_card.py", "note", b["records"], env=env)
    card2 = w["base"] / "CARD2"
    t.make_card(card2, groups=(2,))
    code, out = t.run("backup_job.py", "start", "--source", card2, "--dest", w["place"], env=env)
    check("(a backup is started the way the Back up a card box starts one)", code == 0, out)
    check("the note is taken by that backup at once (emptied), so no later backup uses it",
          jread(w["home"] / "next-card.json", {}).get("with") is None and jread(w["home"] / "next-card.json", {}).get("was"))
    done = wait(lambda: (jread(w["home"] / "backup-job.json", {}) or {}).get("state") in ("done", "problem"), seconds=240, every=0.5)
    job = jread(w["home"] / "backup-job.json", {}) or {}
    check("(the backup finishes)", done and job.get("state") == "done", {k: job.get(k) for k in ("state", "line", "step")})
    link = jread(b["records"] / "shoot.json", {}) or {}
    cards = [Path(c.get("found") or c.get("records") or "").name for c in link.get("cards", [])]
    check("the first backup's records now name two cards: itself and the new one (one report for both)",
          len(cards) == 2 and cards[0] == b["records"].name, link)
    check("the first card's photos are exactly where they were (records and pages only)",
          [x for x in listing(w["place"]) if x.startswith("Wedding_06-04-26/")] == [f"Wedding_06-04-26/IMG_{4471 + n}.JPG" for n in range(3)], listing(w["place"]))
    check("the shoot's page for both cards is written", (b["records"] / "shoot-report.html").is_file())
    # and the next backup after that is on its own
    check("nothing is waiting afterwards", "No card is waiting" in t.run("next_card.py", "show", env=env)[1])


def nopicks(work):
    print("First-look photos are no longer chosen for the page")
    sys.path.insert(0, str(t.SCRIPTS))
    w = r.new_world(work, "nopicks")
    drive = r.new_drive(w, "G PAPA", 2000)
    t.run("studio_file.py", "set", "--drive", drive, "--offered", "1", env=w["env"])
    card = w["base"] / "CARD"
    t.make_card(card, groups=(8,))
    code, out = t.run("night.py", "--source", card, "--name", "page card", "--date", r.DAY1, "--by-time", env=w["env"])
    rec = drive / ".studio" / f"{r.DAY1} page card"
    check("a backup with nobody looking (the page's kind) finishes without choosing any first-look photos",
          code == 0 and (rec / "settled.json").is_file() and not (rec / "sneak-peeks.json").exists() and not (rec / "peek-sheets.json").exists()
          and "Choosing six first-look photos" not in out, out[-1500:])
    page_ = (rec / "report.html").read_text(encoding="utf-8")
    check("its report shows the shoot's three previews as its collage, with no first-look words", page_.count("<div class='ph' data-g='s1'") == 3 and "first look" not in visible(page_).lower(), visible(page_)[:300])
    import night
    check("the one switch: BY_TIME_PICKS is off", night.BY_TIME_PICKS is False)
    src = (t.SCRIPTS / "night.py").read_text(encoding="utf-8")
    check("the chat's own backup still stops for the Assistant's picks (exit 7), and peek_sheets still has its commands",
          "NEEDS THE PICKS" in src and "sys.exit(7)" in src and all(x in (t.SCRIPTS / "peek_sheets.py").read_text(encoding="utf-8") for x in ("def candidates", '"closer"', '"pick"')))


def fixes(work):
    print("The review's fixes (Dec 1)")
    sys.path.insert(0, str(t.SCRIPTS))
    import ast
    import first_look
    import report_page
    # nothing in the report's code is written twice (a block of 218 lines was, and the later copy quietly won)
    for name in ("report_page.py", "first_look.py", "serve_report.py"):
        tree = ast.parse((t.SCRIPTS / name).read_text(encoding="utf-8"))
        seen_, twice = set(), []
        for node in tree.body:
            got = [node.name] if isinstance(node, (ast.FunctionDef, ast.ClassDef)) else \
                [x.id for x in node.targets if isinstance(x, ast.Name)] if isinstance(node, ast.Assign) else []
            for n in got:
                if n in seen_:
                    twice.append(n)
                seen_.add(n)
        allowed = {"REFRESH_SCRIPT"} if name == "report_page.py" else set()      # filled in once, right under its own text
        check(f"{name}: no function or table is defined twice at the top of the file", not (set(twice) - allowed), twice)
    # the reload waits while a box they opened is open
    rs = report_page.REFRESH_SCRIPT
    check("the page's own reload waits while the second copy's box, the one-folder ask, the File names box or the due date is open",
          all(x in rs for x in ("#sc-panel:not([hidden])", ".tg-ask:not([hidden])", ".fl-ed:not([hidden])", ".queue .pick:not([hidden])"))
          and "!inUse()" in rs and "__OPEN__" not in rs and "document.activeElement.matches('input,textarea')" in rs, rs)

    # a name that starts with a dash, from the report (it went to the command as a flag, and failed with nothing useful said)
    w, b = world(work, "fix-dash", groups=(4, 3))
    if not b:
        return
    st = b["records"]
    srv, base = r.serve(w, st)
    try:
        for name, stem in (("-Smith", "Smith"), ("--dry-run", "dry-run")):
            code, j = r.jpost(base, "/rename-files", {"shoot": "s1", "name": name}, Origin=base)
            got = wait(lambda: (r.jget(base, "/rename-status").get("files:s1") or {}).get("state") in ("done", "problem") and r.jget(base, "/rename-status")["files:s1"], 60)
            names = sorted(Path(x).name for x in listing(w["place"]) if x.startswith("Beach_06-04-26/"))
            check(f"File names with the name {name!r}: the files are renamed {stem}_0001 ... and the page says Saved",
                  code == 200 and got and got.get("state") == "done" and got.get("line") == "✓ Saved. 4 files renamed."
                  and names == [f"{stem}_{n:04d}.JPG" for n in range(1, 5)], str(got) + str(names))
        code, j = r.jpost(base, "/rename", {"shoot": "s2", "name": "-Garden party"}, Origin=base)
        got = wait(lambda: (r.jget(base, "/rename-status").get("s2") or {}).get("state") in ("done", "problem") and r.jget(base, "/rename-status")["s2"], 60)
        check("a FOLDER name that starts with a dash is a name too", got and got.get("state") == "done"
              and any(p.name.endswith("Garden party_06-04-26") for p in w["place"].iterdir()), str(got) + str(sorted(p.name for p in w["place"].iterdir())))
    finally:
        srv.terminate()

    # "Done. They're in one folder now." is never said over two folders
    w, b = world(work, "fix-left", groups=(4, 3))
    if not b:
        return
    st = b["records"]
    (w["place"] / "Palms_06-04-26" / "notes.txt").write_text("the couple's shot list", encoding="utf-8")
    srv, base = r.serve(w, st)
    try:
        code, j = r.jpost(base, "/join-all", {}, Origin=base)
        got = wait(lambda: r.jget(base, "/join-status").get("state") in ("done", "problem") and r.jget(base, "/join-status"), 90)
        left = [x for x in listing(w["place"]) if x.startswith("Palms_06-04-26")]
        check("(their notes file is still in its folder, untouched, and every photo is in the other folder)",
              "Palms_06-04-26/notes.txt" in left and not [x for x in left if x.endswith(".JPG")]
              and (w["place"] / "Palms_06-04-26" / "notes.txt").read_text(encoding="utf-8") == "the couple's shot list", left)
        check("the line beside the button says the photos are in one folder AND that Palms_06-04-26 is still there, and why",
              got and got.get("state") == "done" and got.get("line") != HERS["one_done"] and "Palms_06-04-26 is still there" in got.get("line", "")
              and "didn't put there" in got["line"] and "Nothing in it was touched" in got["line"] and "/" not in got["line"], got)
        seen = visible(page_of(w, b))
        check("the report afterwards says so too, under 'together in one folder'",
              first_look.OUR_V35["together_plain"].replace("’", "'") in seen.replace("’", "'") and "Palms_06-04-26 is still there" in seen, seen[:900])
        # once they have moved their file and the empty folder is gone, the line goes
        (w["place"] / "Palms_06-04-26" / "notes.txt").rename(w["base"] / "notes.txt")
        (w["place"] / "Palms_06-04-26").rmdir()
        check("... and no longer once that folder is gone", "is still there" not in visible(page_of(w, b)))
    finally:
        srv.terminate()
    w, b = world(work, "fix-left-clean", groups=(4, 3))
    if b:
        srv, base = r.serve(w, b["records"])
        try:
            r.jpost(base, "/join-all", {}, Origin=base)
            got = wait(lambda: r.jget(base, "/join-status").get("state") in ("done", "problem") and r.jget(base, "/join-status"), 90)
            check("a join that leaves no folder behind still says her line, word for word", got and got.get("line") == HERS["one_done"], got)
        finally:
            srv.terminate()

    # a FOLDER backed up while a Back up the next card note is waiting is not "card 2"
    w, b = world(work, "fix-folder", groups=(3,), shoots=("Wedding",))
    if not b:
        return
    env = w["env"]
    t.run("next_card.py", "note", b["records"], env=env)
    exports = w["base"] / "My exports"
    exports.mkdir()
    for i in range(2):
        (exports / f"a{i}.JPG").write_bytes(t.jpeg_bytes(600, 400, lambda x, y: (9, 9, 200), t.exif_blob(datetime(2024, 1, 2, 8, i, 0))))
    snippet = ("import sys, json; sys.path.insert(0, %r); import backup_job; print(json.dumps(backup_job.start(%r, %r, as_folder=True)))"
               % (str(t.SCRIPTS), str(exports), str(w["place"])))
    code, out = t.run_python(["-c", snippet], env=env)
    check("(a folder is backed up the way Back up a folder instead starts one)", code == 0 and '"ok": true' in out, out)
    done = wait(lambda: (jread(w["home"] / "backup-job.json", {}) or {}).get("state") in ("done", "problem"), seconds=240, every=0.5)
    job = jread(w["home"] / "backup-job.json", {}) or {}
    check("(it finishes)", done and job.get("state") == "done", {k: job.get(k) for k in ("state", "line", "step")})
    check("the folder's backup is NOT put on the card's report: no link, no shoot page saying 'both cards'",
          not (b["records"] / "shoot.json").exists() and not (b["records"] / "shoot-report.html").exists()
          and not (job.get("private") or {}).get("with"), jread(b["records"] / "shoot.json"))
    check("the note is still waiting for the card it was pressed for", "the same report as Wedding" in t.run("next_card.py", "show", env=env)[1])


def browser(work, port=None):
    print("The report, pressed in a hidden browser")
    import chrome_drive
    sys.path.insert(0, str(t.SCRIPTS))
    import first_look
    import report_page
    if not chrome_drive.find_chrome():
        skip("the page in a browser", "no Chrome on this computer")
        return
    w, b = world(work, "browser", groups=(5, 4))
    if not b:
        return
    st = b["records"]
    second = r.new_drive(w, "Big Kahuna", 2100)
    srv, base = r.serve(w, st)
    say = "document.querySelector(%r).textContent"
    try:
        with chrome_drive.Chrome(work=str(work / "chrome"), size=(1280, 900)) as c:
            # the fall plays only without reduced motion; a machine may itself ask for it (GitHub's Mac does), so say which is meant
            c.cdp("Emulation.setEmulatedMedia", {"features": [{"name": "prefers-reduced-motion", "value": "no-preference"}]})
            c.open(base + "/report.html")
            c.wait_for("document.querySelectorAll('article.shoot').length === 2", 20)
            h = c.rect(".hero .h1")
            check("the headline is on one line at a desk's width", h["h"] < 75, h)
            l1 = c.js("(() => { const p = document.querySelector('.hero .lede'); return Math.round(p.getBoundingClientRect().height / parseFloat(getComputedStyle(p).lineHeight)); })()")
            check("the two sentences under it are two lines, the card sentence on its own", l1 == 2 and c.js("!!document.querySelector('.hero .lede br')"), l1)
            nx, stats, head = c.rect("#nx"), c.rect(".stats"), c.rect(".shoots-head")
            check("the another-card box sits right under the numbers and above What's on the card", stats["bottom"] <= nx["y"] < nx["bottom"] <= head["y"] + 1, (stats, nx, head))
            # (v41: Back up a new shoot is on a line of its own under the shoots; the box above them is steps 1 and 2)
            check("its two buttons are there, the first one coral", c.text("#nx button[data-k=next]") == HERS["next_btn"] and c.text(".nx2-new button[data-k=new]") == HERS["new_btn"]
                  and c.count("button[data-k=new]") == 1
                  and c.js("getComputedStyle(document.querySelector('#nx button[data-k=next]')).backgroundColor !== getComputedStyle(document.querySelector('.nx2-new button[data-k=new]')).backgroundColor"))
            # the fall ran with her numbers and put the real numbers back
            c.wait_for("document.querySelector('.fall-again') && document.querySelector('.fall-again').classList.contains('on') && !document.querySelector('.stat b span')", 20)
            check("the numbers end as the real ones", c.js("[...document.querySelectorAll('.stat b')].map(b => b.textContent)")[0] == "10", c.js("[...document.querySelectorAll('.stat b')].map(b => b.textContent)"))
            # Back up the next card
            c.click("#nx button[data-k=next]")
            c.wait_for("document.getElementById('nx-say').textContent.length > 20 && document.getElementById('nx-say').textContent.indexOf('Opening') < 0", 15)
            check("Back up the next card: with no page server to go to, the box says so right there; the note is written",
                  c.text("#nx-say") == report_page.OUR_V35["next_cant"] and Path(jread(w["home"] / "next-card.json", {}).get("with") or "x").resolve() == st.resolve(), c.text("#nx-say"))
            c.click(".nx2-new button[data-k=new]")
            c.wait_for("true", 1)
            wait(lambda: jread(w["home"] / "next-card.json", {}).get("with") is None, 10)
            check("Back up a new shoot: the note is emptied", jread(w["home"] / "next-card.json", {}).get("with") is None)

            # Folder name: Rename renames the folder and says so under the box
            c.click("#s2")
            c.type_text("Garden")
            c.click("article.shoot:nth-of-type(2) .go")
            c.wait_for("document.querySelector('.state[data-for=s2]').textContent.indexOf('Saved') >= 0", 60)
            check("Folder name, Rename: 'Saved. The folder is renamed.' right under that box, in green",
                  c.js(say % ".state[data-for=s2]") == HERS["folder_saved"] and c.js("document.querySelector('.state[data-for=s2]').classList.contains('ok')"))
            check("... the folder is renamed and its files kept the camera's names",
                  [x for x in listing(w["place"]) if x.startswith("Garden_06-04-26/")] == [f"Garden_06-04-26/IMG_{4476 + n}.JPG" for n in range(4)], listing(w["place"]))
            # (the report reloads itself after the rebuild; the line is still there)
            c.wait_for("document.querySelector('#s2') && document.querySelector('#s2').value === 'Garden'", 30)
            c.wait_for("document.querySelector('.state[data-for=s2]').textContent.indexOf('Saved') >= 0", 20)
            check("... and after the page reloads itself the line is still under the box", c.js(say % ".state[data-for=s2]") == HERS["folder_saved"])

            # File names: Rename opens its own box
            F = "article.shoot:nth-of-type(1) .files "
            check("File names: one example and a Rename link; the box is closed", c.text(F + "code") == "IMG_4471.JPG" and c.text(F + ".fl-open") == "Rename"
                  and c.js("document.querySelector(%r).hidden" % (F + ".fl-ed")))
            c.click(F + ".fl-open")
            check("Rename opens a box with its own Save and Cancel, starting from the shoot's name, and says what the files will be called",
                  c.js("!document.querySelector(%r).hidden && document.querySelector(%r).hidden" % (F + ".fl-ed", F + ".fl-val"))
                  and c.js("document.querySelector(%r).value" % (F + ".fl-ed input")) == "Beach" and c.text(F + ".fl-save") == "Save" and c.text(F + ".fl-cancel") == "Cancel"
                  and c.text(F + ".fl-pv") == "Your files will be named Beach_0001.JPG", c.text(F + ".fl-pv"))
            c.set_value(F + ".fl-ed input", "The Smiths")
            c.js("document.querySelector(%r).dispatchEvent(new Event('input', {bubbles: true})); true" % (F + ".fl-ed input"))
            check("as they type the line follows", c.text(F + ".fl-pv") == "Your files will be named The-Smiths_0001.JPG", c.text(F + ".fl-pv"))
            c.click(F + ".fl-cancel")
            check("Cancel closes it and renames nothing", c.js("document.querySelector(%r).hidden" % (F + ".fl-ed"))
                  and [x for x in listing(w["place"]) if x.startswith("Beach_06-04-26/")] == [f"Beach_06-04-26/IMG_{4471 + n}.JPG" for n in range(5)])
            c.click(F + ".fl-open")
            c.set_value(F + ".fl-ed input", "The Smiths")
            c.js("document.querySelector(%r).dispatchEvent(new Event('input', {bubbles: true})); true" % (F + ".fl-ed input"))
            c.click(F + ".fl-save")
            c.wait_for("document.querySelector(%r).textContent.indexOf('Saved') >= 0" % (F + ".fl-state"), 60)
            check("Save: 'Saved. 5 files renamed.' right there in green", c.text(F + ".fl-state") == "✓ Saved. 5 files renamed."
                  and c.js("document.querySelector(%r).classList.contains('ok')" % (F + ".fl-state")), c.text(F + ".fl-state"))
            check("... on the drive the files are The-Smiths_0001 to 0005 and the folder kept its name",
                  [x for x in listing(w["place"]) if x.startswith("Beach_06-04-26/")] == [f"Beach_06-04-26/The-Smiths_{n:04d}.JPG" for n in range(1, 6)], listing(w["place"]))
            c.wait_for("document.querySelector(%r) && document.querySelector(%r).textContent === 'The-Smiths_0001.JPG'" % (F + "code", F + "code"), 30)
            check("... and the example on the page is the new name once the report has reloaded itself", True)

            # (review of Dec 1) the page's own reload never shuts a box they have just opened: it waits, then happens
            # (Dec 7: the report has only just reloaded itself, and its pictures move what is below them as they come in)
            c.wait_for("document.readyState === 'complete' && Array.from(document.images).every(i => i.complete || i.loading === 'lazy')", 30)
            c.click("#s2")
            c.type_text("Garden two")
            c.click("article.shoot:nth-of-type(2) .go")
            c.js("window.__same_page = 1; document.getElementById('sc-open').scrollIntoView({block:'center'}); true")
            c.click("#sc-open")
            c.wait_for("document.querySelector('.state[data-for=s2]').textContent.indexOf('Saved') >= 0", 60)
            time.sleep(10)      # the report has been rebuilt, and the page has looked for a newer one at least twice
            check("a folder Rename, then Make a second copy straight away: the box is still open ten seconds on (the page did not reload under it)",
                  c.js("!document.getElementById('sc-panel').hidden && window.__same_page === 1"), c.js("[document.getElementById('sc-panel').hidden, window.__same_page]"))
            c.key("Escape")
            c.wait_for("window.__same_page === undefined && !!document.querySelector('#s2') && document.querySelector('#s2').value === 'Garden two'", 30)
            check("... and once the box is closed the page reloads itself and shows the new folder name", c.js("document.querySelector('#s2').value") == "Garden two")
            c.wait_for("!!document.querySelector('.tg-open')", 10)
            c.js("window.__same_page = 1; document.querySelector('.tg-open').scrollIntoView({block:'center'}); true")
            F2 = "article.shoot:nth-of-type(2) .files "
            c.click(F2 + ".fl-open")
            c.set_value(F2 + ".fl-ed input", "Lopez")
            c.click(F2 + ".fl-save")
            c.click(".tg-open")
            c.wait_for("document.querySelector(%r).textContent.indexOf('Saved') >= 0" % (F2 + ".fl-state"), 60)
            time.sleep(10)
            check("a File names Save, then Put them in one folder instead straight away: the ask is still there ten seconds on",
                  c.js("!document.querySelector('.tg-ask').hidden && window.__same_page === 1"), c.js("[document.querySelector('.tg-ask').hidden, window.__same_page]"))
            c.click(".tg-no")
            c.wait_for("window.__same_page === undefined && !!document.querySelector(%r) && document.querySelector(%r).textContent === 'Lopez_0001.JPG'" % (F2 + "code", F2 + "code"), 30)
            check("... and after Cancel the page reloads itself and shows the new file names", True)

            # the second copy: its own box
            c.wait_for("!!document.getElementById('sc-open')", 10)
            c.js("document.getElementById('sc-open').scrollIntoView({block:'center'}); true")
            check("one line: her question (v41: step 2), and the box closed", c.text("#sc-q") == report_page.V41["step2_q"] and c.js("document.getElementById('sc-panel').hidden"))
            c.click("#sc-open")
            c.wait_for("document.querySelectorAll('#sc-drives .two-drv').length === 1", 20)
            check("the box: her heading and sentence, the drive by name with its room, the plug-it-in line, the button ready (one drive, already picked)",
                  c.text("#sc-h") == "Make a second backup" and c.text(".two-box p") == HERS["two_p"] and c.text("#sc-drives .two-drv b") == "Big Kahuna"
                  and c.text("#sc-drives .two-drv small") == "2.1 TB free" and c.text("#sc-none") == HERS["two_plug"]
                  and c.js("!document.getElementById('sc-go').disabled") and c.js("document.querySelector('#sc-drives .two-drv').getAttribute('aria-pressed')") == "true",
                  c.js("document.querySelector('.two-box').innerText"))
            lacie = r.new_drive(w, "LaCie", 500)
            c.wait_for("document.querySelectorAll('#sc-drives .two-drv').length === 2", 20)
            check("a drive plugged in while the box is open shows up by itself, and the one picked stays picked",
                  c.js("[...document.querySelectorAll('#sc-drives .two-drv')].map(b => b.querySelector('b').textContent + '|' + b.getAttribute('aria-pressed'))") == ["Big Kahuna|true", "LaCie|false"])
            c.key("Escape")
            check("Escape closes the box", c.js("document.getElementById('sc-panel').hidden"))
            c.click("#sc-open")
            c.wait_for("document.querySelectorAll('#sc-drives .two-drv').length === 2", 20)
            c.click("#sc-go")
            c.wait_for("!document.getElementById('sc-made').hidden", 120)
            check("Make the second copy: when it is done the line on the report says 'Two copies: G PAPA and Big Kahuna', the button gone (v41: step 2's heading stays)",
                  c.text("#sc-made") == "✓ Two copies: G PAPA and Big Kahuna" and c.js("document.getElementById('sc-open').hidden"), c.text("#sc-made"))
            check("... and the second drive really has the same folders and the same file names",
                  [x for x in listing(second) if x.endswith(".JPG")] == [x for x in listing(w["place"]) if x.endswith(".JPG")], listing(second))
            check("... nothing was copied onto the drive that was not picked", not [x for x in listing(lacie)])

            # two folders or one. The second copy's rebuild of the report is a process of its own and can land after
            # the page says made; the page reloads itself when the report changes, and on GitHub's slow Mac (Dec 1)
            # that reload fell between the two presses, so Yes pressed nothing. So: wait until the report has been
            # still for 5 s before opening it, and if the press started no join, open again and press once more.
            wait(lambda: time.time() - (st / "report.html").stat().st_mtime > 5, 120, 0.5)
            c.open(base + "/report.html")
            c.wait_for("document.querySelectorAll('article.shoot').length === 2", 20)
            # ours (v22 ci): a rebuild that changes nothing gives the open report no reason to reload itself (GitHub's
            # slow Mac: the second copy's own rebuild, the same page again, landed after the 5 s and the reload shut
            # the one-folder question under the press). Rebuilt now, the page must still be the one open here.
            c.js("window.__stay = 1")
            t.run("report_page.py", st, env=w["env"])
            time.sleep(5.5)                                      # past the page's own 4-second look
            check("OURS: the report rebuilt with nothing changed: the open page does not reload itself", c.js("window.__stay === 1"))
            c.click(".tg-open")
            check("Put them in one folder instead asks first: her question, Yes and Cancel", c.js("!document.querySelector('.tg-ask').hidden && document.querySelector('.tg-open').hidden")
                  and c.text(".tg-ask").startswith(HERS["one_ask"]) and c.text(".tg-yes") == HERS["one_yes"] and c.text(".tg-no") == "Cancel")
            c.click(".tg-no")
            check("Cancel: nothing happens, the button is back", c.js("document.querySelector('.tg-ask').hidden && !document.querySelector('.tg-open').hidden")
                  and len([p for p in w["place"].iterdir() if p.is_dir() and not p.name.startswith(".")]) == 2)
            for attempt in range(2):
                c.click(".tg-open")
                c.click(".tg-yes")
                if wait(lambda: (r.jget(base, "/join-status") or {}).get("state", "none") != "none", 15, 0.5):
                    break
                print("  (the Yes press started no join: the page reloaded under it; opening it again and pressing once more)", flush=True)
                c.open(base + "/report.html")
                c.wait_for("document.querySelectorAll('article.shoot').length === 2 && !document.querySelector('.tg-open').hidden", 20)
            # the join runs as a script of its own and the page reloads itself after; GitHub's Mac on a slow day took over 90 s (Dec 1)
            try:
                c.wait_for("document.querySelectorAll('article.shoot').length === 1 && document.querySelector('.tg-state') && document.querySelector('.tg-state').textContent.indexOf('Done') >= 0", 300)
            except chrome_drive.Timeout as e:
                raise chrome_drive.Timeout("%s; the page's line: %r; join-status: %r" % (e, c.js("(document.querySelector('.tg-state') || {}).textContent"), r.jget(base, "/join-status")))
            check("Yes, put them together: 'Done. They're in one folder now.', and the page shows one shoot",
                  c.text(".tg-state") == HERS["one_done"] and c.js("!document.querySelector('.tg-open')"), c.text(".tg-state"))
            folders = sorted(p.name for p in w["place"].iterdir() if p.is_dir() and not p.name.startswith("."))
            check("... on the drive: one folder with all nine photos", folders == ["Beach_06-04-26"] and len([x for x in listing(w["place"]) if x.endswith(".JPG")]) == 9, listing(w["place"]))
            check("the page threw no error and asked for nothing outside this computer", not c.page_errors() and not c.outside_requests(), (c.page_errors(), c.outside_requests()))
            for width in (390, 336):
                c.phone(width, 844)
                c.open(base + "/report.html")
                c.wait_for("document.querySelectorAll('article.shoot').length === 1", 20)
                check("a phone (%d wide): no sideways scroll, and the buttons are big enough to press" % width,
                      c.js("document.documentElement.scrollWidth <= %d + 1" % width) and c.rect("#nx button[data-k=next]")["h"] >= 34 and c.rect(".fl-open")["h"] >= 14,
                      c.js("[document.documentElement.scrollWidth, window.innerWidth]"))
            c.desktop()
    finally:
        srv.terminate()


def main():
    work = Path(tempfile.mkdtemp(prefix="report-v35-check-"))
    parts = {"words": words, "page": page, "routes": routes, "next": next_, "nopicks": nopicks, "fixes": fixes}
    only = sys.argv[sys.argv.index("--only") + 1].split(",") if "--only" in sys.argv else None
    try:
        for name, part in parts.items():
            if not only or name in only:
                part(work)
        if "--chrome" in sys.argv and (not only or "browser" in only):
            browser(work)
        elif not only:
            skip("the page pressed in a browser", "run with --chrome under tests/guard.py")
    finally:
        if FAILED:
            print(f"(scratch folder, kept to look at: {work})")
        else:
            shutil.rmtree(work, ignore_errors=True)
        shutil.rmtree(os.environ.get("STUDIO_HOME", ""), ignore_errors=True) if "scratch-studio-home-" in os.environ.get("STUDIO_HOME", "") else None
    if FAILED:
        print(f"\n{len(FAILED)} of {N[0]} FAILED:")
        for f in FAILED:
            print("  - " + f)
        return 1
    print(f"\nALL OK: {N[0]} of {N[0]} checks passed" + (f" ({len(SKIPPED)} skipped)." if SKIPPED else "."))
    return 0


if __name__ == "__main__":
    sys.exit(main())
