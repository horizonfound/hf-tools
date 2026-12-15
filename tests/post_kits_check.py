#!/usr/bin/env python3
"""The post kits page, after Nicole's v35, section 1 (Dec 1): the post kits first, in the home look, and Rename.

    python3 tests/post_kits_check.py [--port 9960] [--work <a folder to keep the run in>] [--no-chrome]

On a pretend Assistant in a throwaway folder (a scratch STUDIO_HOME; pretend post kits that are a record and a few
small pictures; nothing of the real ~/.studio, no drive, no real kit; no window is ever opened):
  * the name: ONE function reads a kit's name for showing (posts.shown_name); kit.set_shown_name changes ONLY
    "shown_name" (and the names before it) in the kit's own record: the kit's folder, the record's own name and the
    photo folder are never renamed (the exact listing of Your Content is the same before and after); the same name
    twice writes nothing; empty, too long, not text, the vault, an unreadable record and a held lock are refused
    with nothing written; the pages that read the name through it (the kits list, the vault's chips, the designers'
    shoot menu, the recap, the kit page, a new queue piece); `kit.py rename`; a kit found by its new name;
  * what was made, counted as the recap counts (each reel once), and the three pictures a card shows;
  * the words: hers, whole, compared with her mock-up when her pack is on this computer; "the Assistant";
  * the routes: /make-posts is this page; /post-kits-data and /kit-cover only for this server's own page, never a
    path; a cover is a 520 px copy; POST /kit-rename through the pickers' guard, every field checked;
  * the page in a HIDDEN Chrome: her top (one orange button), the how-to only with no post kits, the two matching
    rows (same-size buttons, lined up; one + spot when empty), five across, the whole card opens the kit, the menu,
    Rename on the card and at the top of the kit, what's made, See archived, one photo filling a card, the two
    one box that adds photos (open_new_kit_box) behind both buttons, /make-posts#new, phone width.

Every line says PASS, FAIL or SKIP; exit 1 only when something FAILED. Python 3.9, standard library only.
"""
import argparse
import html as html_mod
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPTS = ROOT / "plugins" / "the-engine" / "skills" / "studio-manager" / "scripts"
sys.path.insert(0, str(HERE))
import chrome_drive  # noqa: E402
from chrome_drive import case, group  # noqa: E402
import home_base_check as hbc  # noqa: E402  (its pretend photographer and its browser helpers)

NASTY = hbc.NASTY
TODAY = "2026-12-01"
MAC = sys.platform == "darwin"



def hers_v36():
    """Her v36 pack (Dec 1), when it is beside the project: the practice copies of the scripts the words live in, and
    her notes, as one text (data only, never run). Empty when it is not there."""
    out = []
    for r in (ROOT / "reference-private", ROOT.parent / "hf-tools" / "reference-private"):
        for d in sorted(r.glob("nicole-handoff-v36-*/*/")):
            for f in list((d / "Changed files (practice copy)" / "skills" / "studio-manager" / "scripts").glob("*.py")) + list(d.glob("*notes*.md")):
                try:
                    out.append(f.read_text(encoding="utf-8"))
                except OSError:
                    pass
            if out:
                break
        # her v39 pack (Dec 7): the newest words of hers, her own finished scripts
        for d in sorted(r.glob("nicole-handoff-v39-*/*/*/Changed files/skills/studio-manager/scripts")):
            for f in d.glob("*.py"):
                try:
                    out.append(f.read_text(encoding="utf-8"))
                except OSError:
                    pass
        if out:
            return "\n".join(out)
    return ""

def skip(line):
    print("SKIP  " + line, flush=True)


def listing(folder):
    return sorted(os.listdir(str(folder)))


def jpeg_size(b):
    """(width, height) of a JPEG, read from its own header."""
    i = 2
    while i + 9 < len(b):
        if b[i] != 0xFF:
            i += 1
            continue
        m = b[i + 1]
        if m in (0xC0, 0xC1, 0xC2):
            return int.from_bytes(b[i + 7:i + 9], "big"), int.from_bytes(b[i + 5:i + 7], "big")
        if m in (0xD8, 0x01) or 0xD0 <= m <= 0xD7:
            i += 2
            continue
        i += 2 + int.from_bytes(b[i + 2:i + 4], "big")
    return None


def big_jpeg(dst):
    """A 1500 x 1000 JPEG for the sharper-copies check, or False when this computer can't make one."""
    tiny = dst.with_name("tiny-for-" + dst.name)
    tiny.write_bytes(hbc.TINY_JPEG)
    try:
        if MAC:
            subprocess.run(["/usr/bin/sips", "-z", "1000", "1500", str(tiny), "--out", str(dst)], capture_output=True, timeout=60)
        else:
            from PIL import Image
            Image.open(str(tiny)).resize((1500, 1000)).save(str(dst), "JPEG")
    except Exception:  # noqa: BLE001
        pass
    finally:
        try:
            tiny.unlink()
        except OSError:
            pass
    return dst.is_file() and (jpeg_size(dst.read_bytes()) or (0, 0))[0] == 1500


class World(hbc.World):
    """Post kits only: no backups. kits: [(folder, name, day, photos)]."""

    def __init__(self, work, port, kits=True):
        super().__init__(work, port)
        self.env["STUDIO_TODAY"] = TODAY
        self.with_kits = kits

    def build(self):
        self.assistant.parent.mkdir(parents=True, exist_ok=True)
        code, out = self.run("posts.py", "setup", "--home", self.assistant)
        if code:
            raise RuntimeError("posts.py setup: " + out)
        self.kits = []
        self.content = self.assistant / "Your Content"
        if not self.with_kits:
            return
        self.kit("2026-11-23 Assistant ohotos", "Assistant ohotos", "2026-11-23", photos=1)
        self.kit("2026-10-14 Aurora Family", "Aurora Family", "2026-10-14", photos=5)
        self.kit("2026-09-23 Hannah", "Hannah", "2026-09-23", photos=3)
        self.kit("2026-08-20 Katie Austin Maternity", "Katie Austin Maternity", "2026-08-20", photos=2)
        self.kit(hbc.ODD_FOLDER, NASTY, "2026-08-01")
        for i in range(4):
            self.kit("2026-07-%02d Older %d" % (20 - i, i), "Older %d" % i, "2026-07-%02d" % (20 - i))
        # what was made: Katie 3 reels (one made twice), 2 carousels, 5 sets of stories; Hannah 1 reel, 1 talking
        # reel, 1 carousel, 1 set of stories
        k = self.content / "2026-08-20 Katie Austin Maternity" / ".kit"
        (k / "reel-page.json").write_text(json.dumps({"made": [
            {"project": "Katie reel", "when": "2026-08-21T10:00:00", "version": "v1"},
            {"project": "Katie reel 2", "when": "2026-08-22T10:00:00", "version": "v1"},        # the same reel made again: still one
            {"project": "Katie reel 3", "when": "2026-08-23T10:00:00", "version": "v2"},
            {"video": "Katie B-roll.mp4", "when": "2026-08-24T10:00:00", "version": "v3"},
            {"when": "2026-08-25T10:00:00", "version": "v4"}]}), encoding="utf-8")              # named nothing: not made
        rec = json.loads((k / "kit.json").read_text(encoding="utf-8"))
        rec["laid_out"] = [{"design": "c1", "saved": "2026-08-21T10:00:00"}, {"design": "c1", "saved": "2026-08-22T10:00:00"},
                           {"design": "c2", "saved": "2026-08-23T10:00:00"}]
        rec["stories_laid_out"] = [{"design": "s%d" % i, "saved": "2026-08-2%dT10:00:00" % i} for i in range(1, 6)]
        (k / "kit.json").write_text(json.dumps(rec, indent=1), encoding="utf-8")
        h = self.content / "2026-09-23 Hannah" / ".kit"
        (h / "reel-page.json").write_text(json.dumps({"made": [{"project": "Hannah reel", "when": "2026-09-24T10:00:00", "version": "v1"}]}), encoding="utf-8")
        (h / "talking.json").write_text(json.dumps({"current": "v1", "made": [{"project": "Hannah talking reel", "when": "2026-09-25T10:00:00"},
                                                                              {"project": "Hannah talking reel 2", "when": "2026-09-26T10:00:00"}]}), encoding="utf-8")
        rec = json.loads((h / "kit.json").read_text(encoding="utf-8"))
        rec["laid_out"] = [{"design": "c1", "saved": "2026-09-24T10:00:00"}]
        rec["stories_laid_out"] = [{"design": "s1", "saved": "2026-09-24T10:00:00"}]
        (h / "kit.json").write_text(json.dumps(rec, indent=1), encoding="utf-8")
        # one real-sized photo, so a cover can be measured
        self.big = big_jpeg(self.content / "2026-10-14 Aurora Family" / "Photos" / "photo 1.jpg.big.jpg")
        if self.big:
            os.replace(str(self.content / "2026-10-14 Aurora Family" / "Photos" / "photo 1.jpg.big.jpg"),
                       str(self.content / "2026-10-14 Aurora Family" / "Photos" / "photo 1.jpg"))

    def get(self, path, headers=None):
        code, raw = self.http("GET", path, headers=headers)
        return code, raw

    def kdata(self):
        code, raw = self.http("GET", "/post-kits-data")
        return json.loads(raw.decode("utf-8"))

    def rename(self, shoot, name, **kw):
        code, raw = self.http("POST", "/kit-rename", {"shoot": shoot, "name": name}, **kw)
        try:
            return code, json.loads(raw.decode("utf-8"))
        except ValueError:
            return code, raw.decode("utf-8", "replace")

    def rec(self, folder):
        return json.loads((self.content / folder / ".kit" / "kit.json").read_text(encoding="utf-8"))


# ---------------------------------------------------------------- the name, and what was made (in this process)

def check_names(w):
    os.environ.update({k: w.env[k] for k in ("STUDIO_HOME", "STUDIO_TODAY", "STUDIO_NO_WINDOWS_FOR_TESTS", "STUDIO_CARD_FOR_TESTS", "REMINDERS_BACKEND")})
    sys.path.insert(0, str(SCRIPTS))
    import posts
    import kit as kit_mod
    import post_kits
    import wrapped
    import vault
    import design
    case("the scripts read this test's own scratch folder, never the real ~/.studio", Path(post_kits.HOME) == w.home and Path(kit_mod.posts.studio_file.HOME if hasattr(kit_mod.posts.studio_file, "HOME") else w.home) == w.home)

    # --- ONE function reads the name
    sn = posts.shown_name
    case("shown_name: what they renamed it to, else the name it was made under, else the fallback",
         sn({"name": "A", "shown_name": "B"}, "f") == "B" and sn({"name": "A"}, "f") == "A" and sn({}, "f") == "f" and sn(None, "f") == "f")
    case("shown_name: a shown_name changed by hand into a number, a list or only spaces is passed over",
         sn({"name": "A", "shown_name": 7}) == "A" and sn({"name": "A", "shown_name": ["x"]}) == "A" and sn({"name": "A", "shown_name": "  \n "}) == "A")
    case("shown_name: one longer than the cap is shown cut, and line breaks are spaces",
         len(sn({"shown_name": "x" * 500})) == posts.SHOWN_NAME_MAX and sn({"shown_name": "Two\nlines\there"}) == "Two lines here")

    kit = w.content / "2026-11-23 Assistant ohotos"
    before_listing, before_rec = listing(w.content), w.rec(kit.name)
    photos_before = listing(kit)
    r = kit_mod.set_shown_name(kit, "  Assistant   photos ")
    after = w.rec(kit.name)
    case("rename: the new name is kept tidied, and says it changed", r == {"name": "Assistant photos", "changed": True} and after.get("shown_name") == "Assistant photos", (r, after.get("shown_name")))
    same_but = {k: v for k, v in after.items() if k not in ("shown_name", "shown_names_before")}
    case("rename: ONLY shown_name and the names before it changed in the record: its own name and folder are as they were",
         same_but == before_rec and after["name"] == "Assistant ohotos" and after["folder"] == "2026-11-23 Assistant ohotos", sorted(set(after) ^ set(before_rec)))
    case("rename: the kit's folder and its photo folder are NEVER renamed (the exact listing of Your Content and of the kit are the same)",
         listing(w.content) == before_listing and listing(kit) == photos_before and (kit / "Photos" / "photo 1.jpg").is_file())
    case("rename: the name it had before is kept in the record", [x.get("name") for x in after.get("shown_names_before", [])] == ["Assistant ohotos"], after.get("shown_names_before"))
    stamp = (kit / ".kit" / "kit.json").stat().st_mtime_ns, (kit / ".kit" / "kit.json").read_bytes()
    time.sleep(0.02)
    r2 = kit_mod.set_shown_name(kit, "Assistant photos")
    case("rename: the same name again writes nothing (safe twice)", r2 == {"name": "Assistant photos", "changed": False}
         and ((kit / ".kit" / "kit.json").stat().st_mtime_ns, (kit / ".kit" / "kit.json").read_bytes()) == stamp)

    def refused(name, why, k=kit):
        was = (k / ".kit" / "kit.json").read_bytes() if (k / ".kit" / "kit.json").is_file() else None
        try:
            kit_mod.set_shown_name(k, name)
        except kit_mod.RenameTrouble as e:
            now = (k / ".kit" / "kit.json").read_bytes() if (k / ".kit" / "kit.json").is_file() else None
            return e.why == why and now == was and bool(str(e))
        return False
    case("rename: an empty name is refused, and one of only spaces; nothing written", refused("", "empty") and refused("   \n\t ", "empty"))
    case("rename: a name over %d letters is refused (never cut without a word); exactly %d is taken" % (posts.SHOWN_NAME_MAX, posts.SHOWN_NAME_MAX),
         refused("x" * (posts.SHOWN_NAME_MAX + 1), "long") and kit_mod.set_shown_name(kit, "y" * posts.SHOWN_NAME_MAX)["changed"])
    case("rename: a name that is not text is refused", refused(7, "not_text") and refused(["a"], "not_text") and refused(None, "not_text"))
    kit_mod.set_shown_name(kit, "Tags <b>stay</b> & \"text\"")
    case("rename: a name with tags is kept as the text it is", w.rec(kit.name)["shown_name"] == "Tags <b>stay</b> & \"text\"")
    kit_mod.set_shown_name(kit, "One\nline\x00 only here")
    case("rename: line breaks and control characters become spaces: one line", w.rec(kit.name)["shown_name"] == "One line only here", repr(w.rec(kit.name)["shown_name"]))
    for i in range(kit_mod.SHOWN_BEFORE_KEEP + 5):
        kit_mod.set_shown_name(kit, "Name %d" % i)
    case("rename: the names before are kept, the last %d of them" % kit_mod.SHOWN_BEFORE_KEEP,
         len(w.rec(kit.name)["shown_names_before"]) == kit_mod.SHOWN_BEFORE_KEEP and w.rec(kit.name)["shown_names_before"][-1]["name"] == "Name %d" % (kit_mod.SHOWN_BEFORE_KEEP + 3))
    kit_mod.set_shown_name(kit, "Assistant photos")

    # an unreadable record, a missing one, the vault, a held lock
    odd = w.content / "2026-07-17 Older 3"
    good = (odd / ".kit" / "kit.json").read_bytes()
    (odd / ".kit" / "kit.json").write_bytes(b"{ not a record")
    case("rename: a record that can't be read is refused and left byte for byte as it was", refused("New", "unread", odd))
    (odd / ".kit" / "kit.json").write_bytes(b"[1, 2]")
    case("rename: a record that is not a record is refused the same way", refused("New", "unread", odd))
    os.replace(str(odd / ".kit" / "kit.json"), str(odd / ".kit" / "kit.json.away"))
    case("rename: a kit with no record is refused, and none is made", refused("New", "unread", odd) and not (odd / ".kit" / "kit.json").exists())
    os.replace(str(odd / ".kit" / "kit.json.away"), str(odd / ".kit" / "kit.json"))
    (odd / ".kit" / "kit.json").write_bytes(good)
    v = w.content / "My vault"
    (v / ".kit").mkdir(parents=True)
    (v / "Photos").mkdir()
    (v / ".kit" / "kit.json").write_text(json.dumps({"name": "My vault", "vault": True, "folder": "My vault", "source": "vault"}), encoding="utf-8")
    case("rename: My vault keeps its name", refused("My stuff", "vault", v))
    # a lock another writer holds: refused as busy, nothing written
    import this_computer
    wait_was, kit_mod.RENAME_LOCK_WAIT = kit_mod.RENAME_LOCK_WAIT, 0.4
    held = open(str(kit / ".kit" / "kit.lock"), "ab")
    got = this_computer.try_lock(held)
    try:
        if got:
            case("rename: while another writer holds the kit's lock it is refused as busy, nothing written", refused("While locked", "busy"))
        else:
            skip("rename under a held lock (this drive has no locks)")
    finally:
        if got:
            this_computer.unlock(held)
        held.close()
        kit_mod.RENAME_LOCK_WAIT = wait_was
    case("rename: ... and once the lock is let go it goes through", kit_mod.set_shown_name(kit, "After the lock")["changed"] and kit_mod.set_shown_name(kit, "Assistant photos")["changed"])
    # two renames at the same moment: both land whole, the record is never half of each
    errs = []

    def one(n):
        try:
            kit_mod.set_shown_name(w.content / "2026-07-18 Older 2", "Racer %d" % n)
        except Exception as e:  # noqa: BLE001
            errs.append(e)
    ts = [threading.Thread(target=one, args=(n,)) for n in range(6)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    racer = w.rec("2026-07-18 Older 2")
    case("rename: six at the same moment all land, one after another: the record is whole and holds every name before",
         not errs and racer["shown_name"].startswith("Racer ") and len(racer["shown_names_before"]) == 6 and racer["name"] == "Older 2", (errs[:1], racer.get("shown_names_before")))
    kit_mod.set_shown_name(w.content / "2026-07-18 Older 2", "Older 2")

    # --- the pages that read the name through the one function
    h = posts.home()
    by = {k["folder"]: k for k in posts.kits(h)}
    case("the list of kits (posts.kits: the post kits page, the Create box, the home page) shows the new name, under the same folder",
         by["2026-11-23 Assistant ohotos"]["name"] == "Assistant photos" and by["2026-09-23 Hannah"]["name"] == "Hannah")
    case("the vault's chips (vault.members) show it", {m["folder"]: m["name"] for m in vault.members(v)}.get("2026-11-23 Assistant ohotos") == "Assistant photos")
    case("the designers' shoot menu shows it, still keyed by the folder", {s["kit"]: s["name"] for s in design.shoots_for_page()}.get("2026-11-23 Assistant ohotos") == "Assistant photos")
    shorts = {k["folder"]: k["short"] for k in wrapped._kits()}
    case("the recap names a renamed kit by its new name, and any other by its folder's name without the date, as before",
         shorts.get("2026-11-23 Assistant ohotos") == "Assistant photos" and shorts.get("2026-09-23 Hannah") == "Hannah", shorts)
    page = kit_mod.page_html(kit)
    case("the kit page's heading, title and path at the top show it", "<h1>Assistant photos<em>.</em></h1>" in page and "<title>Assistant photos · Post kit" in page
         and "Assistant photos post kit</span>" in page, re.findall(r"<title>[^<]*", page))
    case("a kit nobody renamed keeps its heading and its path exactly as they were", "<h1>Hannah<em>.</em></h1>" in kit_mod.page_html(w.content / "2026-09-23 Hannah")
         and "Hannah post kit</span>" in kit_mod.page_html(w.content / "2026-09-23 Hannah"))
    case("the kit page has Rename at its top with its own Save, and says the folders keep their names",
         "id='rnGo'" in page and "id='rnSave'" in page and kit_mod.OUR_KIT_WORDS["rename_note"] in html_mod.unescape(page) and "/kit-rename" in page)
    case("My vault's page has no Rename", "id='rnGo'" not in kit_mod.page_html(v))
    import posting_queue
    p = {"pieces": []}
    try:
        posting_queue.add_for_kit(p, kit)
        names = {x.get("shoot_name") for x in p["pieces"]}
    except Exception as e:  # noqa: BLE001
        names = {"(couldn't add: %s)" % e.__class__.__name__}
    case("a NEW piece in the posting queue is named for the kit as it is shown", names == {"Assistant photos"}, names)

    # --- the chat: kit.py rename, and a kit found by its new name
    code, out = w.run("kit.py", "rename", "Hannah", "--to", "Hannah R.")
    case("kit.py rename changes the shown name and says the folders keep theirs", code == 0 and w.rec("2026-09-23 Hannah")["shown_name"] == "Hannah R." and "nothing on the drive was renamed" in out
         and (w.content / "2026-09-23 Hannah" / "Photos").is_dir(), out)
    code, out = w.run("kit.py", "rename", "Hannah", "--to", "Hannah R.")
    case("... the same again says so and changes nothing", code == 0 and "Already called" in out, out)
    code, out = w.run("kit.py", "rename", "Hannah", "--to", "   ")
    case("... an empty name stops in plain words", code == 2 and out.startswith("STOP:") and "Nothing was changed" in out, out)
    code, out = w.run("kit.py", "show", "assistant photos")
    case("a kit is found from the chat by the name it is shown under (its folder still says ohotos)", code == 0 and "ohotos" in out, out[:200])
    code, out = w.run("kit.py", "show", "ohotos")
    case("... and still by its folder's name", code == 0, out[:200])
    code, out = w.run("kit.py", "rename", "Hannah", "--to", "Hannah")
    case("renaming back to the name it was made under works too", code == 0 and w.rec("2026-09-23 Hannah")["shown_name"] == "Hannah", out)

    # --- the review's four findings (Dec 1)
    # 1. a writer that read the record BEFORE a rename and saves it AFTER never puts the earlier name back
    race = w.content / "2026-07-19 Older 1"
    kit_mod.set_shown_name(race, "Before the race")
    stale = kit_mod.load_rec(race)                       # an older writer reads the whole record ...
    kit_mod.set_shown_name(race, "Renamed meanwhile")    # ... the photographer renames on the page ...
    stale["photos"] = ["kept.jpg"]
    kit_mod.save_rec_keeping_name(race, stale)           # ... and the older writer saves what it read
    after = w.rec(race.name)
    case("a record read before a rename and saved after it keeps the NEW name and its list of names before, and the writer's own change",
         after.get("shown_name") == "Renamed meanwhile" and [x["name"] for x in after["shown_names_before"]][-1] == "Before the race" and after.get("photos") == ["kept.jpg"], after)
    import canva_kit
    real_load = kit_mod.load_rec

    def renamed_under(fn, to):
        """Run one of the older writers with a rename landing right after its first read of the record."""
        state = {"n": 0}

        def load(k):
            rec = real_load(k)
            state["n"] += 1
            if state["n"] == 1:
                kit_mod.set_shown_name(race, to)
            return rec
        kit_mod.load_rec = load
        try:
            fn()
        except BaseException as e:  # noqa: BLE001
            return "%s: %s" % (e.__class__.__name__, e)
        finally:
            kit_mod.load_rec = real_load
        return w.rec(race.name).get("shown_name")
    said, kit_mod.say = kit_mod.say, (lambda *a, **k: None)
    numbered_was, kit_mod.numbered = kit_mod.numbered, (lambda k: {})     # this pretend kit has no numbered list; the pick itself is empty
    csaid, canva_kit.say = canva_kit.say, (lambda *a, **k: None)
    try:
        for label, fn in (("the reel's note (kit.py reel-made)", lambda: kit_mod.note_reel(race, "Race reel", picks=[1])),
                          ("a pick (kit.py picks)", lambda: kit_mod.set_picks(race, None, None, None, None)),
                          ("a Canva note (canva_kit.py note)", lambda: canva_kit.note(race, "cover", "D1", "https://example.invalid/d", "T1"))):
            to = "Under " + label.split(" (")[0]
            got = renamed_under(fn, to)
            case("a rename that lands while %s is being written is still there afterwards" % label, got == to, got)
    finally:
        kit_mod.say, canva_kit.say = said, csaid
        kit_mod.numbered = numbered_was
    src = (SCRIPTS / "kit.py").read_text(encoding="utf-8") + (SCRIPTS / "canva_kit.py").read_text(encoding="utf-8")
    bare = [m.start() for m in re.finditer(r"(?<![\w.])(?:kit_mod\.)?save_rec\(kit, rec\)", src)]
    case("every writer of a kit's record saves under kit.lock (set_shown_name, update_rec, the keep-the-name save): the only bare save_rec calls are those three and its own def",
         len(bare) == 4, len(bare))
    kit_mod.set_shown_name(race, "Older 1")

    # 3. the cleaner keeps joined emoji and the non-joiner; it still drops what could mislead
    cl = posts.clean_shown_name
    fam, flag, persian = "Fam \U0001F468‍\U0001F469‍\U0001F467 day", "\U0001F3F3️‍\U0001F308", "می‌خواهم"
    case("the name cleaner keeps a family emoji, a rainbow flag and a Persian word with its non-joiner exactly as typed",
         cl(fam) == fam and cl(flag) == flag and cl(persian) == persian, [ascii(cl(x)) for x in (fam, flag, persian)])
    r = kit_mod.set_shown_name(race, "Fam \U0001F468‍\U0001F469‍\U0001F467")
    case("... and a rename saves it that way", r["name"] == "Fam \U0001F468‍\U0001F469‍\U0001F467" and w.rec(race.name)["shown_name"] == r["name"], ascii(r))
    case("the name cleaner still turns direction-override characters, the zero-width space, the byte-order mark and a soft hyphen into spaces",
         cl("abc‮gpj.exe") == "abc gpj.exe" and cl("a⁦b⁩c") == "a b c" and cl("a​b﻿c­d") == "a b c d", ascii(cl("abc‮gpj.exe")))
    case("a name of only joiners or marks is an empty name (refused), never an invisible one",
         cl("‍‌ ‍") == "" and cl("️") == "" and refused("‍‍", "empty", race))
    kit_mod.set_shown_name(race, "Older 1")

    # 2. a single post they renamed is listed under the new name on the post kits page
    one = w.content / "2026-11-20 Studoi tour"
    (one / ".kit").mkdir(parents=True)
    (one / ".kit" / "kit.json").write_text(json.dumps({"name": "Studoi tour", "date": "2026-11-20", "folder": one.name, "single": True, "single_as": "clip",
                                                        "made": "2026-11-20T10:00:00"}), encoding="utf-8")
    # (since the lanes were joined the list is the Single posts page's own, single_posts.all_posts; the row on the
    # post kits page only counts them and shows their covers)
    import single_posts
    before = [x["name"] for x in single_posts.all_posts()]
    kit_mod.set_shown_name(one, "Studio tour")
    after = single_posts.all_posts()
    row = post_kits.singles_row()
    case("the Single posts list shows a renamed single post under its new name, still by its folder",
         before == ["Studoi tour"] and [(x["id"], x["name"]) for x in after] == [("old:" + one.name, "Studio tour")], (before, after))
    case("... and the post kits page's row counts it, with a play mark where a single post has no photo (never a path, never a list)",
         row == {"count": 1, "pics": [None]}, row)
    shutil.rmtree(str(one))

    # 4. the path at the top of the pages inside a kit (look.kit_trail) names the kit as its own page does
    import look
    case("the path on the reel, words, talking and designer pages names a renamed kit by its new name, linked by its folder as before",
         look.kit_trail("2026-11-23 Assistant ohotos") == [("Assistant photos post kit", "/content/2026-11-23%20Assistant%20ohotos/Post%20kit.html")], look.kit_trail("2026-11-23 Assistant ohotos"))
    case("... a kit nobody renamed, one that isn't there, and a name that is not a folder's name are the folder name without its date, as before",
         look.kit_trail("2026-10-14 Aurora Family")[0][0] == "Aurora Family post kit" and look.kit_trail("2026-01-01 Nobody")[0][0] == "Nobody post kit"
         and look.kit_trail("../2026-11-23 Assistant ohotos")[0][0] == look.short_name("../2026-11-23 Assistant ohotos") + " post kit")
    import words_page
    wp = words_page.page_html("2026-11-23 Assistant ohotos", "reel")
    if wp:
        case("the words page of a renamed kit carries the new name in its path", "Assistant photos post kit" in html_mod.unescape(wp), re.findall(r"[^<>]*post kit[^<>]*", wp)[:3])

    # --- what was made, counted as the recap counts
    mk = wrapped.made_counts(w.content / "2026-08-20 Katie Austin Maternity")
    case("what's made: 3 reels (one made twice counts once; a saved video counts; one named nothing doesn't), 2 carousels (a design saved twice is one), 5 sets of stories",
         mk == {"reels": 3, "talking": 0, "carousels": 2, "stories": 5}, mk)
    mh = wrapped.made_counts(w.content / "2026-09-23 Hannah")
    case("what's made: a talking reel made twice is one talking reel, beside the reel", mh == {"reels": 1, "talking": 1, "carousels": 1, "stories": 1}, mh)
    case("what's made: nothing made is all zeros, and a kit with no record at all too",
         wrapped.made_counts(w.content / "2026-10-14 Aurora Family") == {"reels": 0, "talking": 0, "carousels": 0, "stories": 0}
         and wrapped.made_counts(w.content / "nothing here") == {"reels": 0, "talking": 0, "carousels": 0, "stories": 0})
    days = wrapped._reel_days(w.content / "2026-08-20 Katie Austin Maternity", w.rec("2026-08-20 Katie Austin Maternity"))
    case("the recap's own count of reels is what it was (each reel once, by its first day)", days == ["2026-08-21", "2026-08-23", "2026-08-24"], days)

    # --- a card's pictures
    case("a card shows three pictures, or ONE when the kit has fewer than three photos, or none",
         len(post_kits._pics("k", 5)) == 3 and len(post_kits._pics("k", 3)) == 3 and len(post_kits._pics("k", 2)) == 1 and len(post_kits._pics("k", 1)) == 1 and post_kits._pics("k", 0) == [])
    au = w.content / "2026-10-14 Aurora Family"
    plain = [p.name for _, p in post_kits._cover_photos(au, w.rec(au.name))]
    case("with no numbered list a card's pictures are the kit's first photos", plain == ["photo 1.jpg", "photo 2.jpg", "photo 3.jpg"], plain)
    (au / ".kit" / "sheet.json").write_text(json.dumps({"photos": [{"n": i, "file": "photo %d.jpg" % i} for i in range(1, 6)]}), encoding="utf-8")
    (au / ".kit" / "reel-page.json").write_text(json.dumps({"saved": {"picks": [{"n": 4}, {"n": 2}]}}), encoding="utf-8")
    picked = [p.name for _, p in post_kits._cover_photos(au, w.rec(au.name))]
    case("with a list, the photos they chose for the reel come first, then the first ones", picked == ["photo 4.jpg", "photo 2.jpg", "photo 1.jpg"], picked)
    return post_kits


# ---------------------------------------------------------------- the words

def her_mock():
    for r in hbc.her_roots():
        for f in sorted(r.glob("nicole-handoff-v35-*/*/mock-ups/post-kits.html")):
            return f
    return None


def check_words(pk):
    page = pk.page_html()
    shown = hbc.shown_text(page) if hasattr(hbc, "shown_text") else page
    text = html_mod.unescape(page)
    case("her heading, her one line, What's a post kit?, ONE + New post kit at the top", "<h1>Your <em>post kits</em></h1>" in page
         and "Everything you make from a shoot lives in its post kit." in text and text.count(">+ New post kit<") == 1 and ">What's a post kit?<" in text.replace("&#x27;", "'"))
    case("no explanation first, no three steps, and nothing to paste in the chat", "make my posts" not in text.split("<script>")[0] and "Then paste this in the chat" not in text
         and "Turn your shoots" not in text.split("<script>")[0] and "class='paste'" not in page)
    case("the how-to is hers: a paragraph, two steps, + Make my first post kit, and it starts hidden",
         "id='first' hidden" in page and pk.WORDS["first_p"] in text and pk.WORDS["first_1"] in text and pk.WORDS["first_2"] in text and ">+ Make my first post kit<" in text)
    case("the page says the Assistant, never your assistant or Claude", not re.search(r"your assistant|Claude", text, re.I))
    case("the look is the home look, in one block: Helvetica, her greige, cream, black, gray and orange; no web font, nothing from the internet",
         all(x in page for x in ("#EDEAE4", "#F5F3EF", "#D9603A", "#6E6A64", "Helvetica")) and "DM Sans" not in page and "http://" not in page and "https://" not in page)
    case("the page keeps nothing in the browser and has no path in it", not re.search(r"localStorage|sessionStorage", page) and "/Users/" not in page and "/private/" not in page)
    case("the one box that adds photos is on the page by its script (/box.js), the two buttons call it by name, and the version 11 stand-ins are gone",
         "<script src='/box.js'></script>" in page and "window.open_new_kit_box({mode: mode})" in page and "theBox('kit'" in page and "theBox('single'" in page
         and "/make-new" not in page and "/make-single" not in page and "open_single_post_box" not in page and "spAsk" not in page and "mName" not in page)
    case("a press on the Single posts row goes to the Single posts page", 'SINGLES_HREF = "/single-posts"' in page)
    mock = her_mock()
    if not mock:
        skip("her words compared with her mock-up (her v35 pack is not on this computer)")
        return shown
    hers = html_mod.unescape(mock.read_text(encoding="utf-8"))
    hers_flat = re.sub(r"\s+", " ", hers)
    v36_flat = re.sub(r"\s+", " ", re.sub(r"</?em>", "", hers_v36()))
    notes = None
    for f in mock.parent.parent.glob("UPDATE-v35.md"):
        notes = re.sub(r"\s+", " ", f.read_text(encoding="utf-8"))
    missing = []
    for k, v in pk.WORDS.items():
        if k == "first_1s":         # ours (kit points): hers promised copies, and a new post kit makes none any more
            case("the first step never promises copies: it says the files are used where they are", "copies" not in v and "keep them there" in v, v)
            continue
        for piece in [p for p in re.split(r"\{\w+\}", re.sub(r"</?em>", "", v)) if p.strip(" ()")]:
            p = re.sub(r"\s+", " ", piece).strip(" ()")
            if p in ("photo", "photos", "reel", "reels", "carousel", "carousels", "story", "stories", "talking reel", "talking reels", "posts", "←"):
                continue
            if p not in re.sub(r"</?em>", "", hers_flat) and not (notes and p in notes) and p not in v36_flat:
                missing.append((k, p))
    case("every line of hers on the page is in her mock-up, her notes or her v36 or v39 practice files, word for word", not missing, missing[:4])
    for word in ("3 reels", "2 carousels", "5 stories", "1 talking reel", "1 story"):
        if word not in hers_flat:
            missing.append(word)
    case("... and the words on the chips are the ones her cards use", not [m for m in missing if isinstance(m, str)])
    return shown


# ---------------------------------------------------------------- the routes

def check_routes(w):
    code, page = w.page("/make-posts")
    case("/make-posts is the post kits page", code == 200 and "<h1>Your <em>post kits</em></h1>" in page)
    code, raw = w.get("/post-kits-data")
    d = json.loads(raw.decode("utf-8"))
    flat = raw.decode("utf-8")
    case("/post-kits-data: every kit, newest first, by the name it is shown under", code == 200 and [k["name"] for k in d["kits"]][:3] == ["Assistant photos", "Aurora Family", "Hannah"],
         [k["name"] for k in d["kits"]][:4])
    case("... never a path: only folder names, numbers and this server's own picture addresses", str(w.work) not in flat and "/Users/" not in flat and "/private/" not in flat and "Your Content" not in flat)
    kt = {k["folder"]: k for k in d["kits"]}
    case("... what was made rides with each kit", kt["2026-08-20 Katie Austin Maternity"]["made"] == {"reels": 3, "talking": 0, "carousels": 2, "stories": 5}
         and kt["2026-09-23 Hannah"]["made"] == {"reels": 1, "talking": 1, "carousels": 1, "stories": 1})
    case("... three pictures for a kit with three or more photos, ONE for a kit with one or two, none with none",
         len(kt["2026-09-23 Hannah"]["pics"]) == 3 and len(kt["2026-08-20 Katie Austin Maternity"]["pics"]) == 1 and len(kt["2026-11-23 Assistant ohotos"]["pics"]) == 1
         and kt[hbc.ODD_FOLDER]["pics"] == [] and all(p.startswith("/kit-cover?kit=") for k in d["kits"] for p in k["pics"]))
    case("... My vault is a row, not a kit, with up to three previews; Single posts has none yet",
         "My vault" not in kt and d["vault"] and 1 <= len(d["vault"]["pics"]) <= 3 and d["singles"] == {"count": 0, "pics": []}, (d.get("vault"), d.get("singles")))
    for path in ("/post-kits-data", "/kit-cover?kit=%s&i=1" % quote("2026-09-23 Hannah")):
        c1, _ = w.get(path, headers={"Sec-Fetch-Site": "cross-site"})
        c2, _ = w.get(path, headers={"Host": "evil.example:%d" % w.port})
        case("%s: refused for another website and for any other Host" % path.split("?")[0], c1 == 403 and c2 in (403, 400, 404), (c1, c2))
    code, raw = w.get("/kit-cover?kit=%s&i=1" % quote("2026-09-23 Hannah"))
    case("/kit-cover: a kit's picture is a JPEG", code == 200 and raw[:2] == b"\xff\xd8", code)
    for bad in ("kit=%s&i=4" % quote("2026-09-23 Hannah"), "kit=%s&i=0" % quote("2026-09-23 Hannah"), "kit=Nobody&i=1", "kit=..&i=1", "kit=%s&i=1" % quote("../Your Content old"),
                "kit=%s&i=1" % quote(hbc.ODD_FOLDER), "i=1", "kit=%s&i=1&i=2" % quote("2026-09-23 Hannah")):
        code, raw = w.get("/kit-cover?" + bad)
        case("/kit-cover?%s: nothing" % bad[:40], code == 404, code)
    if getattr(w, "big", False):
        which = max((1, 2, 3), key=lambda i: len(w.get("/kit-cover?kit=%s&i=%d" % (quote("2026-10-14 Aurora Family"), i))[1]))     # the large photo's place among the three
        code, raw = w.get("/kit-cover?kit=%s&i=%d" % (quote("2026-10-14 Aurora Family"), which))
        size = jpeg_size(raw) if code == 200 else None
        t_code, t_raw = w.get("/kit-thumb?kit=%s&i=1" % quote("2026-10-14 Aurora Family"))
        tsize = jpeg_size(t_raw) if t_code == 200 else None
        case("the sharper copies: a card's picture is 520 px on its long edge (the old small thumb was 240)", size and max(size) == 520 and (not tsize or max(tsize) <= 240), (size, tsize))
        made = [n for n in os.listdir(str(w.home / "home-thumbs")) if "-520-" in n]
        code, raw2 = w.get("/kit-cover?kit=%s&i=%d" % (quote("2026-10-14 Aurora Family"), which))
        size2 = jpeg_size(raw2) if code == 200 else None
        case("... made once: asked again it is a 520 px picture again (the same file, or the pickers' own small copy once that is made), no second copy in our cache, no scratch file left",
             size2 and max(size2) == 520 and [n for n in os.listdir(str(w.home / "home-thumbs")) if "-520-" in n] == made
             and not [n for n in os.listdir(str(w.home / "home-thumbs")) if ".part" in n], (size2, sorted(os.listdir(str(w.home / "home-thumbs")))))
    else:
        skip("the sharper copies measured (this computer couldn't make a large test photo)")

    # --- POST /kit-rename
    f = "2026-10-14 Aurora Family"
    lst = listing(w.content)
    code, r = w.rename(f, "Aurora Family Christmas Card")
    case("/kit-rename: the new name is saved and answered", code == 200 and r == {"ok": True, "name": "Aurora Family Christmas Card", "changed": True} and w.rec(f)["shown_name"] == "Aurora Family Christmas Card", (code, r))
    case("... the folder is not renamed, nor the record's own name", listing(w.content) == lst and w.rec(f)["name"] == "Aurora Family" and w.rec(f)["folder"] == f)
    code, r = w.rename(f, "Aurora Family Christmas Card")
    case("... the same name again: ok, nothing changed", code == 200 and r.get("changed") is False, (code, r))
    was = (w.content / f / ".kit" / "kit.json").read_bytes()
    same = lambda: (w.content / f / ".kit" / "kit.json").read_bytes() == was  # noqa: E731
    code, r = w.rename(f, "")
    case("... an empty name is refused in plain words", code == 400 and r.get("ok") is False and r.get("why") == "empty" and r.get("words") and same(), (code, r))
    code, r = w.rename(f, "x" * 61)
    case("... a name over the cap is refused in plain words", code == 400 and r.get("why") == "long" and "60" in r.get("words", "") and same(), (code, r))
    code, r = w.rename(f, "x" * 500)
    case("... a far longer one is not even looked at", code == 400 and r.get("ok") is False and same(), (code, r))
    for name, body in (("a number for a name", {"shoot": f, "name": 5}), ("a field too many", {"shoot": f, "name": "A", "folder": "/tmp"}),
                       ("no name", {"shoot": f}), ("a list", [f, "A"]), ("a shoot that is not text", {"shoot": 3, "name": "A"})):
        code, raw = w.http("POST", "/kit-rename", body)
        case("... %s: refused, nothing written" % name, code == 400 and json.loads(raw).get("ok") is False and same(), code)
    for name, shoot in (("a kit that isn't there", "Nobody"), ("a path", "../Your Content old/Sneaky"), ("a folder with no kit record", "Just a folder"), ("a dot name", ".kit")):
        code, r = w.rename(shoot, "A")
        case("... %s: refused" % name, code == 400 and r.get("ok") is False, (code, r))
    code, r = w.rename("My vault", "Mine")
    case("... My vault keeps its name", code == 400 and r.get("why") == "vault" and "shown_name" not in w.rec("My vault"), (code, r))
    code, r = w.rename(f, "Evil", headers={"Origin": "http://evil.example"})
    case("... a press from another website's page (its Origin) is refused", code == 403 and same(), (code, r))
    code, r = w.rename(f, "Evil", headers={"Sec-Fetch-Site": "cross-site"})
    case("... a cross-site press is refused", code == 403 and same(), (code, r))
    code, r = w.rename(f, "Evil", headers={"Host": "evil.example:%d" % w.port})
    case("... another Host is refused", code in (403, 400) and same(), (code, r))
    code, raw = w.http("POST", "/kit-rename", raw=json.dumps({"shoot": f, "name": "Evil"}).encode(), headers={"Content-Type": "text/plain"})
    case("... a form's plain-text body is refused", code in (400, 415) and same(), code)
    code, raw = w.http("POST", "/kit-rename", raw=b"x" * 5000, headers={"Content-Type": "application/json"})
    case("... a body over the cap is refused before it is read", code in (400, 413) and same(), code)
    code, r = w.rename(hbc.ODD_FOLDER, "A <b>bold</b> name")
    case("... a name with tags is taken as the text it is", code == 200 and w.rec(hbc.ODD_FOLDER)["shown_name"] == "A <b>bold</b> name", (code, r))
    w.rename(hbc.ODD_FOLDER, NASTY)
    code, a = w.archive("2026-07-17 Older 3", True)
    case("Archive is the same route as before", code == 200 and a.get("archived") == ["2026-07-17 Older 3"], (code, a))
    w.archive("2026-07-17 Older 3", False)
    code, kp = w.page("/content/%s/Post%%20kit.html" % quote(f))
    case("the kit's own page, served, shows the new name", code == 200 and "<h1>Aurora Family Christmas Card<em>.</em></h1>" in kp)


# ---------------------------------------------------------------- the page, in a hidden Chrome

STUB = hbc.STUB_JS

def texts(c, sel):
    return hbc.texts(c, sel)


def card_js(name):
    return "Array.from(document.querySelectorAll('#grid .kit')).find(k => k.querySelector('.nm b') && k.querySelector('.nm b').textContent === %s)" % json.dumps(name)


def check_page(c, w):
    c.open(w.url("/make-posts"))
    c.wait_for("document.querySelectorAll('#grid .kit').length > 0", 15)
    case("the top: Your post kits, her one line, and ONE orange + New post kit", c.text("h1") == "Your post kits" and c.text(".sub").startswith("Everything you make from a shoot lives in its post kit.")
         and c.js("Array.from(document.querySelectorAll('.new')).filter(b => b.offsetParent).map(b => b.textContent)") == ["+ New post kit"]
         and c.js("getComputedStyle(document.getElementById('newBtn')).backgroundColor") == "rgb(217, 96, 58)" and c.js("getComputedStyle(document.querySelector('h1 em')).color") == "rgb(217, 96, 58)")
    case("the home look: her greige page, cream cards, Helvetica", c.js("getComputedStyle(document.body).backgroundColor") == "rgb(237, 234, 228)"
         and c.js("getComputedStyle(document.querySelector('#grid .kit')).backgroundColor") == "rgb(245, 243, 239)" and "Helvetica" in c.js("getComputedStyle(document.body).fontFamily"))
    case("What's a post kit? opens her two sentences, and closes them", c.js("document.getElementById('what').hidden"))
    c.click("#whatBtn")
    opened = (not c.js("document.getElementById('what').hidden")) and "One place for everything you'll post from a shoot." in c.text("#what")
    c.click("#whatBtn")
    case("... (pressed)", opened and c.js("document.getElementById('what').hidden"))
    case("with post kits, the how-to is not shown", c.js("document.getElementById('first').hidden") and not c.js("document.body.classList.contains('empty')"))
    case("the search box and the count, hers", c.js("document.getElementById('find').placeholder") == "Find a post kit" and c.text("#count") == "9 post kits, newest first", c.text("#count"))
    # the two rows
    c.wait_for("document.querySelectorAll('#vIms img').length > 0 || !!document.querySelector('#vIms .plus')", 10)
    case("Your library, then Single posts, as two cards before the kits (v36)", c.js("(() => { const v = document.getElementById('vault').getBoundingClientRect(), s = document.getElementById('single').getBoundingClientRect(), g = document.getElementById('grid').getBoundingClientRect(); return v.bottom <= s.top && s.bottom <= g.top; })()")
         and c.text("#vault b") == "Your library" and c.text("#single b") == "Single posts")
    # (v39: the Single posts row has one more line, Not sure what to post? Get ideas, so it may be a little taller)
    case("the rows are cream, not black, and match", c.js("getComputedStyle(document.getElementById('vault')).backgroundColor") == "rgb(245, 243, 239)"
         and c.js("getComputedStyle(document.getElementById('single')).backgroundColor") == "rgb(245, 243, 239)"
         and 0 <= c.js("document.getElementById('single').getBoundingClientRect().height") - c.js("document.getElementById('vault').getBoundingClientRect().height") <= 20
         and c.js("document.getElementById('spIdeas').getAttribute('href')") == "/single-ideas",
         (c.js("document.getElementById('vault').getBoundingClientRect().height"), c.js("document.getElementById('single').getBoundingClientRect().height")))
    case("the library's line is hers (v36), with its count", re.match(r"Every photo and clip from every shoot, plus anything you add · \d+ photos?$", c.text("#vSmall")), c.text("#vSmall"))
    case("the two buttons are the same size and line up: Open my library, + New single post (v36)",
         c.text("#vGo") == "Open my library" and c.text("#spBtn") == "+ New single post"
         and c.js("(() => { const a = document.getElementById('vGo').getBoundingClientRect(), b = document.getElementById('spBtn').getBoundingClientRect(); return Math.abs(a.width - b.width) < 0.6 && Math.abs(a.height - b.height) < 0.6 && Math.abs(a.left - b.left) < 0.6; })()"))
    case("the vault row shows up to three small previews", 1 <= c.count("#vIms img") <= 3 and c.count("#vIms .plus") == 0, c.count("#vIms img"))
    case("Single posts with nothing in it: its line with no count, and ONE small + spot, never three empty squares",
         c.text("#spSmall") == "One reel, carousel or stories without a whole post kit" and c.js("document.getElementById('spIms').children.length") == 1 and c.count("#spIms .plus") == 1)
    # the grid
    case("the post kits are five across", c.js("(() => { const t = document.querySelector('#grid .kit').getBoundingClientRect().top; return Array.from(document.querySelectorAll('#grid .kit')).filter(k => Math.abs(k.getBoundingClientRect().top - t) < 2).length; })()") == 5)
    case("newest first, by the name each kit is shown under", texts(c, "#grid .kit .nm b")[:4] == ["Assistant photos", "Aurora Family Christmas Card", "Hannah", "Katie Austin Maternity"], texts(c, "#grid .kit .nm b")[:4])
    case("a card's line: its day and how many photos (one photo is '1 photo')", c.js(card_js("Assistant photos") + ".querySelector('.meta').textContent") == "Nov 23, 2026 · 1 photo"
         and c.js(card_js("Hannah") + ".querySelector('.meta').textContent") == "Sep 23, 2026 · 3 photos")
    case("what's made, on each card", c.js("Array.from(" + card_js("Katie Austin Maternity") + ".querySelectorAll('.made span')).map(s => s.textContent)") == ["3 reels", "2 carousels", "5 stories"]
         and c.js("Array.from(" + card_js("Hannah") + ".querySelectorAll('.made span')).map(s => s.textContent)") == ["1 reel", "1 talking reel", "1 carousel", "1 story"]
         and c.js("Array.from(" + card_js("Assistant photos") + ".querySelectorAll('.made span')).map(s => s.textContent)") == ["Nothing made yet"],
         c.js("Array.from(" + card_js("Hannah") + ".querySelectorAll('.made span')).map(s => s.textContent)"))
    case("with fewer than 3 photos ONE photo fills the card; with three or more, three", c.js(card_js("Assistant photos") + ".querySelector('.ims').className") == "ims one"
         and c.js(card_js("Assistant photos") + ".querySelectorAll('.ims span').length") == 1 and c.js(card_js("Katie Austin Maternity") + ".querySelectorAll('.ims span').length") == 1
         and c.js(card_js("Hannah") + ".querySelector('.ims').className") == "ims" and c.js(card_js("Hannah") + ".querySelectorAll('.ims span').length") == 3)
    try:
        c.wait_for("(() => { const i = " + card_js("Hannah") + ".querySelector('.ims img'); return i && i.complete && i.naturalWidth > 0; })()", 15)
        loaded = True
    except chrome_drive.Timeout:
        loaded = False
    case("a card's pictures load, from /kit-cover", loaded and "/kit-cover?kit=" in c.js(card_js("Hannah") + ".querySelector('.ims img').getAttribute('src')"))
    case("no black Open the post kit button on a card: the card itself is the way in", c.count("#grid .kit a.btn, #grid .kit .btn") == 0 and "Open the post kit" not in c.js("document.getElementById('grid').innerText"))
    case("a name with <, & and a script is shown as text only", c.js("window.__got === undefined && !document.querySelector('#grid img[src=x]')") and NASTY in texts(c, "#grid .kit .nm b"))
    # the menu
    c.js(card_js("Hannah") + ".querySelector('.more').click()")
    case("the ⋯ menu has Rename and Archive", c.js("Array.from(" + card_js("Hannah") + ".querySelectorAll('.menu button')).map(b => b.textContent)") == ["Rename", "Archive"]
         and not c.js(card_js("Hannah") + ".querySelector('.menu').hidden") and c.js("location.pathname") == "/make-posts")
    c.js("document.querySelector('h1').click()")
    case("... a click anywhere else closes it", c.js(card_js("Hannah") + ".querySelector('.menu').hidden"))
    # rename on the card, by the pen
    c.js(card_js("Hannah") + ".querySelector('.pen').click()")
    case("the ✎ by the name opens a box with the name in it, right on the card (the kit does not open)",
         c.js("document.querySelector('#grid input.rn').value") == "Hannah" and c.js("document.querySelector('#grid input.rn').maxLength") == 60 and c.js("location.pathname") == "/make-posts")
    lst = listing(w.content)
    c.js("(() => { const i = document.querySelector('#grid input.rn'); i.value = 'Hannah & Co <i>'; i.dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', bubbles: true})); })()")
    c.wait_for("!!" + card_js("Hannah & Co <i>"), 10)
    case("Enter saves: the card shows the new name (as text), the page says so, and the record holds it",
         "Renamed to Hannah & Co <i>" == c.text("#toast") and w.rec("2026-09-23 Hannah")["shown_name"] == "Hannah & Co <i>" and c.count("#grid .kit .nm i") == 0, c.text("#toast"))
    case("... their folder was not renamed", listing(w.content) == lst and (w.content / "2026-09-23 Hannah" / "Photos").is_dir())
    # rename from the menu, Escape leaves it
    c.js(card_js("Hannah & Co <i>") + ".querySelector('.more').click()")
    c.js(card_js("Hannah & Co <i>") + ".querySelector('.menu [data-a=rename]').click()")
    c.js("(() => { const i = document.querySelector('#grid input.rn'); i.value = 'Thrown away'; i.dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape', bubbles: true})); })()")
    time.sleep(0.3)
    case("Rename from the menu opens the same box; Escape leaves the name as it was", w.rec("2026-09-23 Hannah")["shown_name"] == "Hannah & Co <i>" and c.count("#grid input.rn") == 0)
    c.js(card_js("Hannah & Co <i>") + ".querySelector('.pen').click()")
    c.js("(() => { const i = document.querySelector('#grid input.rn'); i.value = '   '; i.dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', bubbles: true})); })()")
    time.sleep(0.4)
    case("an empty name changes nothing", w.rec("2026-09-23 Hannah")["shown_name"] == "Hannah & Co <i>" and c.count("#grid input.rn") == 0)
    c.js(card_js("Hannah & Co <i>") + ".querySelector('.pen').click()")
    c.js("(() => { const i = document.querySelector('#grid input.rn'); i.value = 'Hannah'; i.blur(); })()")
    c.wait_for("!!" + card_js("Hannah"), 10)
    case("a click away saves too", w.rec("2026-09-23 Hannah")["shown_name"] == "Hannah")
    # a rename that is refused says so on that card
    shutil.move(str(w.content / "2026-07-19 Older 1"), str(w.work / "Older 1 (moved by the test)"))
    c.js(card_js("Older 1") + ".querySelector('.pen').click()")
    c.js("(() => { const i = document.querySelector('#grid input.rn'); i.value = 'Gone'; i.dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', bubbles: true})); })()")
    try:
        c.wait_for("!!(" + card_js("Older 1") + " && " + card_js("Older 1") + ".querySelector('.err'))", 8)
        said = c.js(card_js("Older 1") + ".querySelector('.err').textContent")
    except chrome_drive.Timeout:
        said = None
    case("a rename that can't be done says why on that card, and the name stays", said == "That post kit isn't in your content folder anymore.", said)
    shutil.move(str(w.work / "Older 1 (moved by the test)"), str(w.content / "2026-07-19 Older 1"))
    # a kit that has gone meanwhile: Archive says so on that card too (in her words)
    shutil.move(str(w.content / "2026-07-19 Older 1"), str(w.work / "Older 1 (moved by the test)"))
    c.js(card_js("Older 1") + ".querySelector('.more').click()")
    c.js(card_js("Older 1") + ".querySelector('.menu [data-a=arch]').click()")
    try:
        c.wait_for("!!(" + card_js("Older 1") + " && " + card_js("Older 1") + ".querySelector('.err') && " + card_js("Older 1") + ".querySelector('.err').textContent.indexOf('shoot') > 0)", 8)
    except chrome_drive.Timeout:
        pass
    said = c.js("(k => k && k.querySelector('.err') ? k.querySelector('.err').textContent : null)(" + card_js("Older 1") + ")")
    case("Archive on a kit that is no longer there says so by that kit (her words), and archives nothing",
         said == "That shoot isn't in your content folder." and "Older 1" not in ((w.home / "kit-archive.json").read_text(encoding="utf-8") if (w.home / "kit-archive.json").exists() else ""), said)
    shutil.move(str(w.work / "Older 1 (moved by the test)"), str(w.content / "2026-07-19 Older 1"))
    # archive, See archived, Put it back
    case("See archived is a link at the bottom, with its count, and the archived kits are not shown", c.text("#archBtn") == "See archived (0)" and c.js("document.getElementById('arch').hidden")
         and c.js("document.getElementById('archBtn').getBoundingClientRect().top > document.getElementById('grid').getBoundingClientRect().bottom"))
    c.js(card_js("Older 0") + ".querySelector('.more').click()")
    c.js(card_js("Older 0") + ".querySelector('.menu [data-a=arch]').click()")
    c.wait_for("document.getElementById('archBtn').textContent === 'See archived (1)'", 10)
    case("Archive from the menu: the kit leaves the grid, the page says nothing was deleted, and the count drops",
         "Older 0" not in texts(c, "#grid .kit .nm b") and c.text("#toast") == "Older 0 archived. Nothing was deleted." and c.text("#count") == "8 post kits, newest first"
         and json.loads((w.home / "kit-archive.json").read_text(encoding="utf-8")) == {"archived": ["2026-07-20 Older 0"]} and (w.content / "2026-07-20 Older 0" / ".kit" / "kit.json").is_file(), c.text("#toast"))
    c.click("#archBtn")
    case("See archived opens them (Hide archived), each with Rename and Put it back", c.text("#archBtn") == "Hide archived (1)" and texts(c, "#arch .kit .nm b") == ["Older 0"]
         and c.js("Array.from(document.querySelectorAll('#arch .kit .menu button')).map(b => b.textContent)") == ["Rename", "Put it back"])
    c.js("document.querySelector('#arch .kit .more').click()")
    c.js("document.querySelector('#arch .kit .menu [data-a=unarch]').click()")
    c.wait_for("document.getElementById('archBtn').textContent.indexOf('(0)') > 0", 10)
    case("Put it back returns it to the grid, in its place", "Older 0" in texts(c, "#grid .kit .nm b") and c.text("#toast") == "Older 0 is back")
    c.click("#archBtn")
    # search
    hbc.search(c, "older")
    case("the search narrows the kits by name", sorted(texts(c, "#grid .kit .nm b")) == ["Older %d" % i for i in range(4)], texts(c, "#grid .kit .nm b"))
    hbc.search(c, "ohotos")
    case("... and still finds a renamed kit by its folder's name", texts(c, "#grid .kit .nm b") == ["Assistant photos"])
    hbc.search(c, "zzz nobody")
    case("... nothing by that name: her line", texts(c, "#grid > p") == ["No post kit called “zzz nobody”."], texts(c, "#grid > p"))
    case("... the two rows are never hidden by the search", not c.js("document.getElementById('vault').hidden") and c.js("document.getElementById('single').offsetParent !== null"))
    hbc.search(c, "")
    # the two buttons open the ONE box that adds photos (new_kit_box.py's, /box.js on this same server), each in its mode
    c.wait_for("typeof window.open_new_kit_box === 'function'", 10)
    c.js("window.__asked = []; window.__box = []; window.__real_box = window.open_new_kit_box; window.open_new_kit_box = function(o){ window.__box.push(o); };")
    c.click("#newBtn")
    time.sleep(0.3)
    case("+ New post kit calls open_new_kit_box({mode: 'kit'}) and asks nothing itself (no folder window of its own)",
         c.js("window.__box") == [{"mode": "kit"}] and not [a for a in c.js("window.__asked") if a in ("/make-new", "/make-single")], (c.js("window.__box"), c.js("window.__asked")))
    c.click("#spBtn")
    time.sleep(0.3)
    case("+ Single post calls open_new_kit_box({mode: 'single'}), and the page stays where it is",
         c.js("window.__box[1]") == {"mode": "single"} and c.js("location.pathname") == "/make-posts" and not c.count("#spAsk"), c.js("window.__box"))
    c.js("window.open_new_kit_box = window.__real_box")
    c.click("#newBtn")
    c.wait_for("!!document.querySelector('#nkbPop.on')", 10)
    case("... the real box opens on the page, in her words (New post kit, Make my post kit)",
         "New post kit" in c.js("document.getElementById('nkbPop').innerText") and "Make my post kit" in c.js("document.getElementById('nkbPop').innerText"), c.js("document.getElementById('nkbPop').innerText")[:200])
    c.key("Escape")
    c.wait_for("!document.querySelector('#nkbPop.on')", 10)
    c.click("#spBtn")
    c.wait_for("!!document.querySelector('#nkbPop.on')", 10)
    case("... and + New single post opens it as her New single post box (v36: 1 · What do you want to make?)",
         "New single post" in c.js("document.getElementById('nkbPop').innerText") and "What do you want to make?" in c.js("document.getElementById('nkbPop').innerText").replace("WHAT", "What").replace("DO YOU WANT TO MAKE", "do you want to make"), c.js("document.getElementById('nkbPop').innerText")[:200])
    c.key("Escape")
    c.wait_for("!document.querySelector('#nkbPop.on')", 10)
    # single posts there are: the count, the previews' fall-back, a video's play mark, the row opens their page
    # set, draw and read in ONE call: the page's own poll redraws from the real list (no single posts) and on GitHub's
    # slow Mac (Dec 1) it landed between the draw and the read, so the line had lost its count
    sp = c.js("SINGLES = {count: 3, pics: ['/kit-cover?kit=Nobody&i=1']}; drawRows(); [document.getElementById('spSmall').textContent, document.getElementById('spIms').children.length]")
    try:
        c.wait_for("!!document.querySelector('#spIms .plus')", 8)      # the + spot comes when the picture fails to load
        plus = True
    except Exception:
        plus = False
    case("Single posts with some: '· 3 posts' on its line; a preview that can't be had leaves the + spot, never an empty square",
         sp[0] == "One reel, carousel or stories without a whole post kit · 3 posts" and sp[1] == 1 and plus, (sp, plus))
    vid = c.js("SINGLES = {count: 2, pics: [null, null]}; drawRows(); [document.querySelectorAll('#spIms .vid').length, document.querySelectorAll('#spIms .plus').length]")
    case("... a single post that is a video (no photo to show) gets a play mark, not the + spot", vid == [2, 0], vid)
    c.js("document.querySelector('#single b').click()")
    c.wait_for("location.pathname === '/single-posts'", 10)
    case("... a press on the row opens the Single posts page (her screenshot 04), with its way back to the post kits",
         c.js("location.pathname") == "/single-posts" and "/make-posts" in c.js("document.body.innerHTML"))
    case("no page errors", not c.page_errors(), c.page_errors()[:2])
    # when the kits can't be read just now: the list it had stays; with no list yet it says so, never "no post kits"
    c.open(w.url("/make-posts"))
    c.wait_for("document.querySelectorAll('#grid .kit').length > 0", 15)
    had = c.count("#grid .kit")
    c.js("(() => { const real = window.fetch; window.fetch = function(u, o){ if (String(u).split('?')[0] === '/post-kits-data') return Promise.resolve(new Response(JSON.stringify({ok: true, kits: [], vault: null, singles: {count: 0, pics: [], list: []}, problem_kits: 'KeyError', stamp: ''}), {status: 200})); return real.apply(this, arguments); }; })()")
    c.js("load()")
    time.sleep(0.4)
    case("the kits could not be read just now: the list it had stays, and the how-to does not appear", c.count("#grid .kit") == had and had > 0 and c.js("document.getElementById('first').hidden"), (had, c.count("#grid .kit")))
    c.js("got = false; document.getElementById('grid').innerHTML = ''")
    c.js("load()")
    time.sleep(0.4)
    case("... and with no list yet it says it can't reach them, never that there are none", c.text("#grid") == "I can't reach your post kits right now." and c.js("document.getElementById('first').hidden")
         and not c.js("document.body.classList.contains('empty')"), c.text("#grid"))
    # the whole card opens the kit
    c.open(w.url("/make-posts"))
    c.wait_for("document.querySelectorAll('#grid .kit').length > 0", 15)
    c.js(card_js("Older 2") + ".querySelector('.meta').click()" if False else card_js("Hannah") + ".querySelector('.meta').click()")
    c.wait_for("location.pathname.indexOf('/content/') === 0 && document.readyState === 'complete'", 15)
    case("a click anywhere on a card opens that kit", c.js("location.pathname") == "/content/2026-09-23%20Hannah/Post%20kit.html", c.js("location.pathname"))
    # Rename at the top of the kit
    c.wait_for("!!document.getElementById('rnGo')", 10)
    c.click("#rnGo")
    case("the kit's own page: Rename under the name opens a box with the name in it and its own Save", c.js("document.getElementById('rnName').value") == "Hannah" and c.text("#rnSave") == "Save"
         and not c.js("document.getElementById('rnForm').hidden"))
    c.js("document.getElementById('rnName').value = 'Hannah at the beach'")
    c.click("#rnSave")
    try:
        c.wait_for("document.querySelector('.head h1') && document.querySelector('.head h1').textContent === 'Hannah at the beach.'", 15)
        ok = True
    except chrome_drive.Timeout:
        ok = False
    case("... Save renames what the Assistant shows: the heading says it, the record holds it, the folder keeps its name",
         ok and w.rec("2026-09-23 Hannah")["shown_name"] == "Hannah at the beach" and (w.content / "2026-09-23 Hannah").is_dir() and c.js("location.pathname") == "/content/2026-09-23%20Hannah/Post%20kit.html")
    w.rename("2026-09-23 Hannah", "Hannah")
    # the vault row
    c.open(w.url("/make-posts"))
    c.wait_for("document.querySelectorAll('#grid .kit').length > 0", 15)
    c.click("#vGo")
    try:
        c.wait_for("location.pathname === '/library'", 15)
    except chrome_drive.Timeout:
        pass
    case("Open my library opens Your library (v36)", c.js("location.pathname") == "/library", c.js("location.pathname"))


def check_empty(c, w):
    c.open(w.url("/make-posts"))
    c.wait_for("document.body.classList.contains('empty')", 15)
    case("with no post kits: the how-to shows (her paragraph, two steps, + Make my first post kit)", not c.js("document.getElementById('first').hidden")
         and c.text("#first p").startswith("When your editing is done, start here.") and texts(c, "#first .step i") == ["1", "2"] and c.text("#firstBtn") == "+ Make my first post kit"
         and texts(c, "#first .step b") == ["Add your finished photos and videos.", "Name it and press Make my post kit."])
    case("... and the search, the count, the grid and See archived are not", all(c.js("document.querySelector(%s).offsetParent === null" % json.dumps(s)) for s in (".tools", "#grid", ".archived")))
    # (v36 fix round: her section 13 puts both cards above the shoots, so Your library is there for someone brand new too)
    case("... the Your library card is there with nothing in it (its + spot), and the Single posts row with its + spot",
         not c.js("document.getElementById('vault').hidden") and c.count("#vIms .plus") == 1 and c.count("#spIms .plus") == 1)
    c.js("window.__box = []; window.open_new_kit_box = function(o){ window.__box.push(o); };")
    c.click("#firstBtn")
    time.sleep(0.3)
    case("... + Make my first post kit does what + New post kit does (the same box)", c.js("window.__box") == [{"mode": "kit"}], c.js("window.__box"))
    # /make-posts#new (where the editing queue's Choose the photos myself lands): the box is open already, once
    c.open(w.url("/single-posts"))           # (from another page: the same page with a # added would not load again)
    c.open(w.url("/make-posts#new"))
    c.wait_for("!!document.querySelector('#nkbPop.on')", 15)
    case("/make-posts#new opens the + New post kit box by itself, and takes the #new off so a reload does not open it again",
         c.js("location.hash") == "" and "Make my post kit" in c.js("document.getElementById('nkbPop').innerText"), c.js("location.href"))
    c.key("Escape")
    case("no page errors", not c.page_errors(), c.page_errors()[:2])
    # many post kits: the newest SHOWN_AT_FIRST at first, a button for the rest (ours; her page has no such button)
    sys.path.insert(0, str(SCRIPTS))
    import post_kits
    n = post_kits.SHOWN_AT_FIRST + 3
    for i in range(n):
        w.kit("2026-%02d-%02d Many %02d" % (1 + i // 28, 1 + i % 28, i), "Many %02d" % i, "2026-%02d-%02d" % (1 + i // 28, 1 + i % 28))
    c.open(w.url("/make-posts"))
    c.wait_for("document.querySelectorAll('#grid .kit').length > 0", 15)
    case("with post kits the how-to goes and the kits show", c.js("document.getElementById('first').hidden") and not c.js("document.body.classList.contains('empty')"))
    case("past %d post kits: the newest %d, the count of all of them, and a button for the rest" % (post_kits.SHOWN_AT_FIRST, post_kits.SHOWN_AT_FIRST),
         c.count("#grid .kit") == post_kits.SHOWN_AT_FIRST and c.text("#count") == "%d post kits, newest first" % n and c.text("#older") == "Show 3 older post kits", (c.count("#grid .kit"), c.text("#count")))
    c.click("#older")
    case("... the button shows them all, and puts them away again", c.count("#grid .kit") == n and c.text("#older") == "Show only the %d most recent" % post_kits.SHOWN_AT_FIRST)
    hbc.search(c, "many 4")
    case("... the search looks through all of them, shown or not", len(texts(c, "#grid .kit .nm b")) == 3, texts(c, "#grid .kit .nm b"))


def check_phone(c, w):
    for width in (375, 336):
        c.phone(width=width, height=800)
        c.open(w.url("/make-posts"))
        c.wait_for("document.querySelectorAll('#grid .kit').length > 0", 15)
        case("phone width %d: nothing wider than the phone, the kits two across, the pen always in sight" % width,
             hbc.no_sideways(c, width) and c.js("(() => { const t = document.querySelector('#grid .kit').getBoundingClientRect().top; return Array.from(document.querySelectorAll('#grid .kit')).filter(k => Math.abs(k.getBoundingClientRect().top - t) < 2).length; })()") == 2
             and c.js("getComputedStyle(document.querySelector('#grid .kit .pen')).opacity") == "1",
             (c.js("document.documentElement.scrollWidth"), c.js("window.innerWidth")))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--work")
    ap.add_argument("--port", type=int, default=9960)
    ap.add_argument("--no-chrome", action="store_true")
    a = ap.parse_args()
    if any(p in chrome_drive.NEVER_PORTS or p in (8791, 8792, 8799) for p in range(a.port, a.port + 40)):
        print("STOP: that port is one a person's own page server uses")
        return 2
    keep = bool(a.work)
    work = Path(a.work).resolve() / time.strftime("run-%H%M%S") if a.work else Path(tempfile.mkdtemp(prefix="post-kits-check-")).resolve()
    work.mkdir(parents=True, exist_ok=True)
    w = World(work / "full", a.port)
    e = World(work / "empty", a.port + 20, kits=False)
    try:
        w.build()
        (w.content / "Just a folder").mkdir()
        (w.assistant / "Your Content old" / "Sneaky" / ".kit").mkdir(parents=True)
        (w.assistant / "Your Content old" / "Sneaky" / ".kit" / "kit.json").write_text(json.dumps({"name": "Sneaky"}), encoding="utf-8")
        pk = group("the name, and what was made", check_names, w)
        if pk:
            group("the words", check_words, pk)
        w.start()
        group("the routes", check_routes, w)
        if a.no_chrome or not chrome_drive.find_chrome():
            skip("the page in a browser: " + ("not asked for" if a.no_chrome else "no Chrome on this computer"))
        else:
            e.build()
            e.start()
            with chrome_drive.Chrome(work=str(work), size=(1280, 1500)) as c:
                c.init_script(STUB)
                group("the post kits page", check_page, c, w)
                group("someone with no post kits", check_empty, c, e)
                group("phone width", check_phone, c, w)
    finally:
        for x in (w, e):
            x.stop()
            if x.port:
                hbc.stop_listener(x.port)
        chrome_drive.stop_all()
        if not keep:
            shutil.rmtree(str(work), ignore_errors=True)
        else:
            print("kept: %s" % work, flush=True)
    return hbc.summary()


if __name__ == "__main__":
    sys.exit(main())
