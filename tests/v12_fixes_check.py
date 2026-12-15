#!/usr/bin/env python3
"""What the review of version 12 found in the parts that touch files and records on a drive, each held by a check
that fails without its fix.

  other_shoot  Make posts from this shoot never builds a shoot's post kit from ANOTHER shoot's photos. Photos keep
               the camera's names now, so two shoots both hold IMG_0001...: a folder counts as this shoot's edits
               only when its photos were taken at the moments this shoot's were (find_exports.same_moments). Also a
               remembered Exports folder that holds an earlier shoot's exports under the same names, and a folder
               of same-named pictures that don't say when they were taken.
  kit_date     a post kit made from the queue carries the day the shoot was shot, and sorts by it
  kit_rename   a post kit made that way, when its shoot is renamed afterwards: the FILES rename is refused in plain
               words and nothing moves; a FOLDER rename is followed (only photos_dir in the kit's own record), the
               kit's numbers and its reel pick stay, a second run changes nothing, and a kit that was not told (a
               run cut off) is told by the next run. Also exports kept in a folder inside the shoot's folder.
  vault        a photo the vault points at is not listed a second time when a post kit is later made from the same
               files (point, then + New post kit); the other order is as it was
  backups      Your backups: of the cards of one shoot, only the shoots that carry on from one card to the next say
               "from 2 cards" (the rows function by itself, on made-up groups)

Everything is pretend: a scratch STUDIO_HOME, pretend drives and cards (temp folders), whole pretend backups made
by night.py itself. No page server, no browser, no window.

    python3 tests/v12_fixes_check.py [--only other_shoot,kit_date,kit_rename,vault,backups]
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
# Nothing here may ever look at the real ~/.studio: even the modules this test imports itself get a scratch home.
os.environ["STUDIO_HOME"] = tempfile.mkdtemp(prefix="scratch-studio-home-")
os.environ["STUDIO_NO_WINDOWS_FOR_TESTS"] = "1"
# ours (kit points): these checks are of the COPYING road, how every post kit was made before post kits pointed at
# their photos (tests/kit_points_box_check.py holds the pointing road), so the kits here are made the older way.
os.environ["STUDIO_BOX_COPIES_FOR_TESTS"] = "1"
import file_names_check as f  # noqa: E402  (its pretend world, its photos with a real capture time, whole pretend backups)
r, t = f.r, f.t
SCRIPTS = HERE.parent / "plugins" / "the-engine" / "skills" / "studio-manager" / "scripts"

FAILED = []
N = [0]


def check(what, ok, detail=""):
    N[0] += 1
    print(("  ok    " if ok else "  FAIL  ") + what + ("" if ok or not detail else f"\n        {str(detail)[-1500:]}"), flush=True)
    if not ok:
        FAILED.append(what)


f.check = check          # the helper's own "the pretend backup finishes" lines count here


def jread(p, default=None):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def world(work, name):
    w = r.new_world(work, name)
    w["drive"] = r.new_drive(w, "Big Kahuna", 2000)
    w["env"] = dict(w["env"], PHOTO_WORDS_PRETEND="1", FACES_PRETEND="1", STUDIO_FIRST_DESIGN_FOR_TESTS="plain", STUDIO_SAMPLES_FOR_TESTS="")
    t.run("studio_file.py", "set", "--drive", w["drive"], "--offered", "1", env=w["env"])
    return w


def card(w, name, when, shade, n=4):
    c = w["base"] / name
    a = c / "DCIM" / "100CANON"
    a.mkdir(parents=True)
    for i in range(n):
        (a / f"IMG_{i + 1:04d}.JPG").write_bytes(f.photo(i, when, shade))
        when += timedelta(seconds=45)
    return c


def py(w, body, *args):
    """A few lines of Python run with the plugin's scripts, in this world's own scratch home."""
    env = dict(os.environ, **{k: str(v) for k, v in w["env"].items()})
    p = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, %r)\n" % str(SCRIPTS) + body] + [str(x) for x in args],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=300)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def queue_id(w, starts):
    q = jread(w["home"] / "queue.json", {})
    return next((s["id"] for s in q.get("shoots", []) if str(s.get("name") or "").startswith(starts)), None)


def kits(w):
    """{kit folder name: its record} for every post kit in this world."""
    sf = jread(w["home"] / "studio.json", {})
    home = Path(((sf.get("posts") or {}).get("home")) or w["drive"] / "none")
    return {k.parent.parent.name: (k.parent.parent, jread(k, {})) for k in home.rglob("kit.json") if k.parent.name == ".kit"}


def posts(w, sid):
    code, out = t.run("edit_queue.py", "posts", "--id", sid, "--json", env=w["env"])
    res = None
    for line in reversed(out.splitlines()):
        try:
            res = json.loads(line)
            break
        except ValueError:
            continue
    return code, res or {}, out


def shoots_listing(w):
    """Every file of theirs on the pretend drive by its exact name (the Assistant's own folder, where a post kit's
    small copies are made in the background, left out)."""
    return [x for x in f.listing(w["drive"]) if not x.startswith("The Assistant")]


def sha_of(folder):
    import hashlib
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(Path(folder).iterdir()) if p.is_file() and not p.name.startswith(".")}


# ---------------------------------------------------------------- another shoot's photos

def other_shoot(work):
    w = world(work, "other")
    b1 = f.backup_of(w, card(w, "CARD1", datetime(2026, 6, 4, 9), 0), "card one", ["Garcia wedding"])
    b2 = f.backup_of(w, card(w, "CARD2", datetime(2026, 6, 20, 9), 40), "card two", ["Smith family"])
    if not (b1 and b2):
        return
    garcia, smith = w["drive"] / "Garcia wedding_06-04-26", w["drive"] / "Smith family_06-20-26"
    g0, s0 = sha_of(garcia), sha_of(smith)
    check("two shoots from two cards hold photos with the very same names (IMG_0001...), different pictures",
          sorted(p.name for p in garcia.iterdir()) == sorted(p.name for p in smith.iterdir()) and sha_of(garcia) != sha_of(smith))
    code, out = t.run("find_exports.py", "--night", b2["records"], "--shoot", "s1", "--json", env=w["env"])
    got = jread_text(out)
    check("the look for Smith family's edits finds Smith family's own folder, and never names Garcia wedding's",
          code == 0 and Path(((got.get("found") or {}).get("folder")) or "x").name == smith.name
          and all(Path(o["folder"]).name != garcia.name for o in got.get("others") or []), out)
    # an Exports folder they exported the EARLIER shoot into, remembered as where exports go: same names again
    ex = w["folders"] / "Pictures" / "Exports"
    ex.mkdir(parents=True)
    for p in garcia.iterdir():
        shutil.copy2(p, ex / p.name.replace(".JPG", ".jpg"))
        os.utime(ex / p.name.replace(".JPG", ".jpg"), None)          # exported today
    t.run("find_exports.py", "--night", b2["records"], "--shoot", "s1", "--remember", ex, env=w["env"])
    # ... and a folder of same-named pictures that do not say when they were taken (a name proves nothing)
    blank = w["folders"] / "Pictures" / "Stripped"
    blank.mkdir()
    for i in range(4):
        (blank / f"IMG_{i + 1:04d}.jpg").write_bytes(t.jpeg_bytes(600, 400, lambda bx, by: (9, 9, 9)))
    code, out = t.run("find_exports.py", "--night", b2["records"], "--shoot", "s1", "--json", env=w["env"])
    got = jread_text(out)
    folders = [Path(x["folder"]).name for x in [got.get("found") or {}] + (got.get("others") or []) if x.get("folder")]
    check("... nor a remembered Exports folder holding the earlier shoot's exports, nor same-named pictures that don't say when they were taken",
          code == 0 and folders == [smith.name], (folders, out))
    sid = queue_id(w, "Smith")
    code, res, out = posts(w, sid)
    made = kits(w)
    kit, rec = made.get("Smith family_06-20-26", (None, {}))
    check("Make posts from this shoot on Smith family makes its post kit from Smith family's photos",
          res.get("state") == "made" and kit is not None and Path(rec.get("photos_dir") or "x").name == smith.name, (res, {k: v[1].get("photos_dir") for k, v in made.items()}))
    check("... and nothing of either shoot was touched", sha_of(garcia) == g0 and sha_of(smith) == s0 and t.card_snapshot(b1["card"]) == b1["before"]
          and t.card_snapshot(b2["card"]) == b2["before"])
    # their real exports are still found: the earlier shoot's, in that remembered folder, matched by name AND moment
    code, out = t.run("find_exports.py", "--night", b1["records"], "--shoot", "s1", "--json", env=w["env"])
    got = jread_text(out)
    folders = {Path(x["folder"]).name for x in [got.get("found") or {}] + (got.get("others") or []) if x.get("folder")}
    check("the earlier shoot's exports ARE still found in that Exports folder (same names, the same moments)",
          code == 0 and "Exports" in folders and smith.name not in folders and "Stripped" not in folders, out)
    # pictures that don't say when they were taken still count INSIDE the shoot's own folder (an export with its details stripped)
    inner = smith / "For Instagram"
    inner.mkdir()
    for i in range(4):
        (inner / f"IMG_{i + 1:04d}.png").write_bytes(b"\x89PNG\r\n\x1a\n" + bytes([i]) * 40)
    code, out = t.run("find_exports.py", "--night", b2["records"], "--shoot", "s1", "--json", env=w["env"])
    got = jread_text(out)
    folders = {Path(x["folder"]).name for x in [got.get("found") or {}] + (got.get("others") or []) if x.get("folder")}
    check("pictures that don't say when they were taken still count in a folder inside the shoot's own folder", "For Instagram" in folders, out)
    return w, b2, kit


def jread_text(out):
    try:
        return json.loads(out[out.index("{"):])
    except ValueError:
        return {}


# ---------------------------------------------------------------- the kit's day

def kit_date(got):
    if not got:
        return
    w, b2, kit = got
    rec = jread(kit / ".kit" / "kit.json", {})
    check("a post kit made from the queue carries the day its shoot was shot", rec.get("date") == "2026-06-20", rec.get("date"))
    code, out = py(w, "import json, home_base\nprint(json.dumps([(k['folder'], k['date']) for k in home_base.kits()]))")
    rows = jread_text("{\"rows\": " + out.strip().splitlines()[-1] + "}").get("rows") if out.strip() else None
    check("... and the post kits page has it by that day", rows == [["Smith family_06-20-26", "2026-06-20"]], out)
    # of two shoots of one day, the kit made last is first ("newest first"), whatever its folder is called
    import time
    ex = w["folders"] / "Pictures" / "Aardvark day"
    ex.mkdir(parents=True)
    (ex / "a.jpg").write_bytes(f.photo(1, datetime(2026, 6, 20, 15), 70))
    time.sleep(1.1)
    code, out = t.run("new_kit_box.py", "new", "Aardvark", ex, env=w["env"])
    c2, out2 = py(w, "import json, home_base\nprint(json.dumps([(k['folder'], k['date']) for k in home_base.kits()]))")
    rows = jread_text("{\"rows\": " + out2.strip().splitlines()[-1] + "}").get("rows") if out2.strip() else None
    check("of two shoots of the same day, the post kit made last comes first (before: by how its folder is spelled)",
          code == 0 and rows and [x[1] for x in rows] == ["2026-06-20", "2026-06-20"] and rows[0][0].startswith("Aardvark") and rows[1][0] == "Smith family_06-20-26", (rows, out[-300:]))
    # a kit whose record has no day (made before this fix) falls back to the day it was made, never to nothing
    code, out = py(w, "import json, sys, kit\nfrom pathlib import Path\nk = Path(sys.argv[1])\n"
                      "kit.update_rec(k, lambda r: r.update(date=''))\nimport posts\nprint(json.dumps([x['date'] for x in posts.kits(posts.home()) if x['folder'] == k.name]))", kit)
    check("a kit record with no day shows the day it was made", out.strip().splitlines()[-1:] == [json.dumps([datetime.now().strftime("%Y-%m-%d")])], out)


# ---------------------------------------------------------------- the shoot renamed after its kit was made

def kit_rename(work):
    for mode in ("files", "folder", "inside"):
        w = world(work, "rename-" + mode)
        b = f.backup_of(w, card(w, "CARD1", datetime(2026, 6, 4, 9), 0), "card one", ["Garcia wedding"])
        if not b:
            return
        shoot = w["drive"] / "Garcia wedding_06-04-26"
        if mode == "inside":
            # the edits exported into a folder inside the shoot's own, named as Lightroom leaves them; the kit is
            # made from THAT folder (as the queue does when it is the best match)
            ex = shoot / "Exports"
            ex.mkdir()
            for i in range(4):
                shutil.copy2(shoot / f"IMG_{i + 1:04d}.JPG", ex / f"IMG_{i + 1:04d}-Edit.jpg")
            py(w, "import sys, posts, kit\nposts.setup_home(sys.argv[3]) if hasattr(posts, 'setup_home') else None\n", b["records"], ex, w["drive"])
            t.run("posts.py", "setup", "--home", w["drive"], env=w["env"])
            code, out = py(w, "import sys, kit\nprint(kit.start_from_night(sys.argv[1], 's1', folder=sys.argv[2], only_new=True))", b["records"], ex)
            check("[inside] a post kit made from an Exports folder inside the shoot's folder", code == 0, out)
        else:
            code, res, out = posts(w, queue_id(w, "Garcia"))
            check(f"[{mode}] Make posts from this shoot makes the kit (a JPEG shooter: its photos are the backed-up files themselves)", res.get("state") == "made", out)
        made = kits(w)
        if len(made) != 1:
            check(f"[{mode}] one post kit", False, made)
            continue
        kit, rec = next(iter(made.values()))
        t.run("kit.py", "sheet", kit, env=w["env"])
        t.run("kit.py", "picks", kit, "--reel", "1,2,3", env=w["env"])
        rec = jread(kit / ".kit" / "kit.json", {})
        before_list = [(p["n"], Path(p["file"]).name) for p in (jread(kit / ".kit" / "sheet.json", {}).get("photos") or [])]
        before_files, before_hash = shoots_listing(w), sha_of(Path(rec["photos_dir"]))
        if mode == "files":
            code, out = t.run("rename_shoot.py", b["records"], "--shoot", "s1", "--files", "Garcia", env=w["env"])
            check("[files] the report's File names Rename is refused in plain words, with no path",
                  code == 2 and "You already made a post kit from these photos" in out and "So the file names stay as they are" in out
                  and str(w["drive"]) not in out.split("STOP:")[-1], out)
            check("[files] ... and not one file was renamed", shoots_listing(w) == before_files, sorted(set(shoots_listing(w)) ^ set(before_files)))
            code, out = t.run("kit.py", "sheet", kit, env=w["env"])
            now = [(p["n"], Path(p["file"]).name) for p in (jread(kit / ".kit" / "sheet.json", {}).get("photos") or [])]
            check("[files] ... the kit's photos keep their numbers, and its reel pick still points at them",
                  now == before_list and len(now) == 4 and (jread(kit / ".kit" / "kit.json", {}).get("picks") or {}).get("reel") == [1, 2, 3], (now, out))
            import serve_report
            check("[files] the report says that line as it is (no \"Tell the Assistant\" after it: nothing to sort out)",
                  any(x in "So the file names stay as they are, and nothing was renamed." for x in serve_report.SAYS_WHAT_TO_DO))
            # a shoot with NO kit is renamed as ever (the refusal is only for files a kit reads)
            continue
        code, out = t.run("rename_shoot.py", b["records"], "--shoot", "s1", "--name", "Garcia-Lopez wedding", env=w["env"])
        new_shoot = w["drive"] / "Garcia-Lopez wedding_06-04-26"
        rec2 = jread(kit / ".kit" / "kit.json", {})
        want = new_shoot / "Exports" if mode == "inside" else new_shoot
        check(f"[{mode}] the shoot's folder is renamed, and the post kit is told where its photos went",
              code == 0 and new_shoot.is_dir() and not shoot.exists() and Path(rec2.get("photos_dir") or "x").resolve() == want.resolve() and want.is_dir()
              and rec2.get("photos_dir_before") == [rec["photos_dir"]], (out, rec2.get("photos_dir")))
        check(f"[{mode}] ... only that changed in the kit's record, and every photo is byte for byte what it was",
              {k: v for k, v in rec2.items() if k not in ("photos_dir", "photos_dir_before")} == {k: v for k, v in rec.items() if k != "photos_dir"}
              and sha_of(want) == before_hash, (rec, rec2))
        code, out = t.run("kit.py", "sheet", kit, env=w["env"])
        now = [(p["n"], Path(p["file"]).name) for p in (jread(kit / ".kit" / "sheet.json", {}).get("photos") or [])]
        check(f"[{mode}] ... the kit's list is made again with every number where it was, and the reel pick stands",
              code == 0 and now == before_list and (jread(kit / ".kit" / "kit.json", {}).get("picks") or {}).get("reel") == [1, 2, 3], (now, out))
        raw = (kit / ".kit" / "kit.json").read_bytes()
        code, out = t.run("rename_shoot.py", b["records"], "--shoot", "s1", "--name", "Garcia-Lopez wedding", env=w["env"])
        check(f"[{mode}] run again, nothing changes", code == 0 and (kit / ".kit" / "kit.json").read_bytes() == raw, out)
        # a rename that was cut off before the kit was told: the record still names the old folder. The next run tells it.
        py(w, "import sys, kit\nfrom pathlib import Path\nkit.update_rec(Path(sys.argv[1]), lambda r: r.update(photos_dir=sys.argv[2]))", kit, rec["photos_dir"])
        code, out = t.run("rename_shoot.py", b["records"], "--shoot", "s1", "--name", "Garcia-Lopez wedding", env=w["env"])
        check(f"[{mode}] a kit that was never told (a run cut off) is told by the next run",
              code == 0 and Path(jread(kit / ".kit" / "kit.json", {}).get("photos_dir") or "x").resolve() == want.resolve(), out)
        # a kit that points somewhere of its own (not inside any folder this shoot ever had) is never re-pointed
        elsewhere = w["folders"] / "Pictures" / "Mine"
        elsewhere.mkdir(parents=True, exist_ok=True)
        gone = str(w["folders"] / "Pictures" / "No longer there")
        py(w, "import sys, kit\nfrom pathlib import Path\nkit.update_rec(Path(sys.argv[1]), lambda r: r.update(photos_dir=sys.argv[2]))", kit, gone)
        code, out = t.run("rename_shoot.py", b["records"], "--shoot", "s1", "--name", "Garcia wedding", env=w["env"])
        check(f"[{mode}] a kit whose photos were somewhere else entirely is left exactly as it is",
              code == 0 and jread(kit / ".kit" / "kit.json", {}).get("photos_dir") == gone, out)
        check(f"[{mode}] the card is exactly as it was", t.card_snapshot(b["card"]) == b["before"])


# ---------------------------------------------------------------- the vault never lists one photo twice

def vault(work):
    for order in ("point-then-kit", "kit-then-point"):
        w = world(work, "vault-" + order)
        t.run("posts.py", "setup", "--home", w["drive"], env=w["env"])
        ex = w["folders"] / "Pictures" / "Final Exports"
        ex.mkdir(parents=True)
        when = datetime(2026, 6, 4, 9)
        for i in range(4):
            (ex / f"IMG_{i + 1:04d}.jpg").write_bytes(f.photo(i, when))
            when += timedelta(seconds=40)
        files = sorted(ex.glob("*.jpg"))
        if order == "point-then-kit":
            c1, o1 = t.run("vault.py", "point", *files, env=w["env"])
            c2, o2 = t.run("new_kit_box.py", "new", "Beach", ex, env=w["env"])
        else:
            c2, o2 = t.run("new_kit_box.py", "new", "Beach", ex, env=w["env"])
            t.run("vault.py", "ensure", env=w["env"])
            t.run("vault.py", "relist", env=w["env"])
            c1, o1 = t.run("vault.py", "point", *files, env=w["env"])
        t.run("vault.py", "relist", env=w["env"])
        v = next((k for k, (d, rec) in kits(w).items() if rec.get("vault") is True), None)
        vk = kits(w)[v][0] if v else None
        rows = (jread(vk / ".kit" / "sheet.json", {}).get("photos") or []) if vk else []
        check(f"[{order}] the vault lists each of the four photos once", c1 == 0 and c2 == 0 and len(rows) == 4 and sorted(x["n"] for x in rows) == [1, 2, 3, 4],
              ([(x.get("n"), x.get("kit"), x.get("pt")) for x in rows], o1[-300:], o2[-300:]))
        if order == "point-then-kit":
            check("[point-then-kit] ... the pointed ones, with the numbers they had; the post kit has its own four all the same",
                  all(x.get("pt") for x in rows) and len(list((kits(w)["Beach_06-04-26"][0] / "Photos").glob("*.jpg"))) == 4 if "Beach_06-04-26" in kits(w)
                  else any(len(list((d / "Photos").glob("*.jpg"))) == 4 for k, (d, rec) in kits(w).items() if not rec.get("vault")), rows)
            raw = (vk / ".kit" / "sheet.json").read_bytes()
            t.run("vault.py", "relist", env=w["env"])
            check("[point-then-kit] ... and another look changes nothing", (vk / ".kit" / "sheet.json").read_bytes() == raw)
            # a photo the kit has that the vault does NOT point at still joins the list
            kd = next(d for k, (d, rec) in kits(w).items() if not rec.get("vault"))
            (kd / "Photos" / "IMG_0009.jpg").write_bytes(f.photo(7, when, 20))
            t.run("kit.py", "sheet", kd, env=w["env"])
            t.run("vault.py", "relist", env=w["env"])
            rows = jread(vk / ".kit" / "sheet.json", {}).get("photos") or []
            check("[point-then-kit] a photo of the kit's that the vault doesn't point at still joins, with the next number",
                  len(rows) == 5 and rows[-1]["n"] == 5 and rows[-1].get("kit") == kd.name, rows[-1:])


# ---------------------------------------------------------------- Your backups: which rows say "from 2 cards"

def backups():
    sys.path.insert(0, str(SCRIPTS))
    import backups_page

    def shoot(i, name, shot):
        return {"id": i, "name": name, "shot": shot, "count": 3, "clips": 0, "status": "archived", "thumbs": [], "drive": None, "plugged": True, "found": True}
    two = {"added": "2026-06-06", "backups": [
        {"card_no": 1, "added": "2026-06-05", "known": True, "safe": True, "shoots": [shoot("a", "Shoot 1", "2026-06-04"), shoot("b", "Shoot 2", "2026-06-04"), shoot("c", "Garcia family", "2026-06-04")]},
        {"card_no": 2, "added": "2026-06-06", "known": True, "safe": True, "shoots": [shoot("d", "Shoot 1", "2026-06-05")]}]}
    one = {"added": "2026-06-01", "backups": [{"card_no": 1, "added": "2026-06-01", "known": True, "safe": True, "shoots": [shoot("z", "Alone", "2026-05-30")]}]}
    by = {x["id"]: x for x in backups_page.rows([two, one])}
    check("of the cards of one shoot, only the last shoot of card 1 and the first shoot of card 2 say \"from 2 cards\"",
          (by["c"]["cards"], by["c"]["card_no"], by["d"]["cards"], by["d"]["card_no"]) == (2, 1, 2, 2), by)
    check("... a shoot that is only on card 1 claims no second card", (by["a"]["cards"], by["a"]["card_no"], by["b"]["cards"], by["b"]["card_no"]) == (0, 0, 0, 0), by)
    check("... and a backup of one card says nothing about cards", (by["z"]["cards"], by["z"]["card_no"]) == (0, 0))
    three = {"added": "2026-06-07", "backups": [
        {"card_no": 1, "added": "2026-06-05", "known": True, "safe": True, "shoots": [shoot("p", "Prep", "2026-06-04"), shoot("q", "Wedding", "2026-06-04")]},
        {"card_no": 2, "added": "2026-06-06", "known": True, "safe": True, "shoots": [shoot("r", "Wedding", "2026-06-04")]},
        {"card_no": 3, "added": "2026-06-07", "known": True, "safe": True, "shoots": [shoot("s", "Wedding", "2026-06-04"), shoot("u", "Brunch", "2026-06-05")]}]}
    by = {x["id"]: x for x in backups_page.rows([three])}
    check("three cards: the middle card's shoot, the one before it and the one after it say \"from 3 cards\"; the shoots at the far ends don't",
          [by[k]["cards"] for k in "pqrsu"] == [0, 3, 3, 3, 0] and [by[k]["card_no"] for k in "qrs"] == [1, 2, 3], by)
    old = backups_page.CARDS_LINE_ON
    backups_page.CARDS_LINE_ON = "all"
    try:
        by = {x["id"]: x for x in backups_page.rows([two])}
        check("the switch brings back the line on every shoot (theirs to choose)", [by[k]["cards"] for k in "abcd"] == [2, 2, 2, 2])
    finally:
        backups_page.CARDS_LINE_ON = old


PARTS = ("other_shoot", "kit_date", "kit_rename", "vault", "backups")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--only", default="")
    ap.add_argument("--work")
    a = ap.parse_args()
    only = [x for x in a.only.split(",") if x] or list(PARTS)
    work = Path(a.work) if a.work else Path(tempfile.mkdtemp(prefix="hf-v12-fixes-"))
    work.mkdir(parents=True, exist_ok=True)
    try:
        got = None
        if "other_shoot" in only or "kit_date" in only:
            print("another shoot's photos", flush=True)
            got = other_shoot(work)
        if "kit_date" in only:
            print("the kit's day", flush=True)
            kit_date(got)
        if "kit_rename" in only:
            print("the shoot renamed after its post kit was made", flush=True)
            kit_rename(work)
        if "vault" in only:
            print("the vault and a post kit made from the same files", flush=True)
            vault(work)
        if "backups" in only:
            print("Your backups: from 2 cards", flush=True)
            backups()
    finally:
        if not a.work:
            shutil.rmtree(str(work), ignore_errors=True)
        shutil.rmtree(os.environ["STUDIO_HOME"], ignore_errors=True)
    print(f"\n{N[0] - len(FAILED)} of {N[0]} passed" + ("" if not FAILED else "\nFAILED:\n  " + "\n  ".join(FAILED)), flush=True)
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
