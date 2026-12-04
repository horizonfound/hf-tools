#!/usr/bin/env python3
"""Bringing carousel designs, sets of stories and templates made on the older pages into today's designers
(bring_older_designs.py, Nov 30; Nicole's v32, section 2).

    python3 tests/bring_older_designs_check.py
    python3 tests/bring_older_designs_check.py --scripts <a copy of studio-manager/scripts>     (to try a guard taken out)

The older records here are hand-built in the older pages' shape (nothing of the prototype is run or copied):
<The Assistant>/.studio/designs/<shoot>/<id>.json, story-designs/<shoot>/<id>.json (a "stories.json" among them),
templates/<id>.json, story-templates/<id>.json and cache/photos/<mark>/photos.json.

What it holds:
  look            changes nothing at all (every file under the scratch folder, byte for byte), and says what it
                  would do: the kit, each design, every photo number both ways, the name it lands under, what can't come
  beside ours     a shoot with a design of theirs, saved slides and a kit record: all byte for byte the same after;
                  hers is ADDED under "<name> (older)", a new file under a new id; the page still opens theirs
  our shape       her blocks stacked by z become ours in that ORDER; numbers that differ between the two numberings
                  land on the same FILE NAMES; the designer's own check passes on every record written; our readers
                  (load_design, list_designs, set_info, count_worked_on) read them; not saved yet
  a photo gone    a photo her list names that left the shoot: that frame comes over empty, and the line says so
  no numbers yet  a kit with no numbered list is numbered first (kit.py's own sheet); with nothing of theirs there,
                  the page opens on her newest
  not faithful    too many slides, a key ours has no place for, a zoom the check would bend, a number her list lacks,
                  a frame off the slides, an empty design, a record that is not one: each is not brought, says why,
                  and the good one beside them still comes
  no older list   asks; --photos-unchanged shows names (not proof); bring wants --names-confirmed; a design with no
                  photo on it needs no list at all
  ours unread     a design file of ours that can't be read stops that shoot's designs (never taken for none)
  templates       hers comes over as a template of theirs (slots in her order, stacked by z), under "(older)" when the
                  name is taken; ours is byte for byte the same; a story template goes to the story templates
  twice           a second bring writes nothing; after a save from the page; with the mark lost; with the note lost
  cut off         at four points, finished by the next run under the SAME ids, nothing twice
  the lock        while something else holds the designer's lock nothing is written
  limits          a full shoot takes no more; photos that changed under a plan are not written
  no path         nothing written holds the older folder's path
  the older       unchanged byte for byte at the end
  records
  the review      (Nov 30) our own numbered list cut short stops the shoot and nothing is numbered again; a hole in
                  one design's blocks stops that ONE design; "already brought" needs the record to HOLD the same, not
                  only carry the same file name (changed since, another older folder); her list cut short is never
                  "no list"; a record with no usable name lands under one our page can open, and nothing our reader
                  would refuse is ever written; look writes nothing, the Studio File and a content folder's name
                  included; one --names-confirmed never covers two shoots
  instructions    the part and the table row name the command, look first, bring on their yes

Nothing here touches the real ~/.studio, a real kit, a drive or a window: a scratch folder only.
Python 3.9, standard library only.
"""
import argparse
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ap = argparse.ArgumentParser()
ap.add_argument("--scripts", default=str(ROOT / "plugins" / "the-engine" / "skills" / "studio-manager" / "scripts"))
ap.add_argument("--show", action="store_true", help="also print what look and bring say, to read the words")
ARGS = ap.parse_args()
SCRIPTS = Path(ARGS.scripts).resolve()

TMP = Path(tempfile.mkdtemp(prefix="bring-designs-")).resolve()
STUDIO = TMP / "studio"
HOME = TMP / "The Assistant"
CONTENT = HOME / "Your Content"
OLD = HOME / ".studio"
OLD2 = TMP / "another older folder"
STOP = "ASSISTANT_TEST_BRING_DESIGNS_STOP"
os.environ.update(STUDIO_HOME=str(STUDIO), STUDIO_NO_WINDOWS_FOR_TESTS="1", STUDIO_FIRST_DESIGN_FOR_TESTS="plain",
                  FACES_PRETEND="none", PYTHONIOENCODING="utf-8")
os.environ.pop(STOP, None)
sys.path.insert(0, str(SCRIPTS))

PASSED, FAILED = [], []


def check(name, ok, detail=""):
    (PASSED if ok else FAILED).append(name)
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else f"   [{str(detail)[:1200]}]"), flush=True)


def run(*args, stop=None, env=None):
    env = dict(os.environ, **(env or {}))
    if stop:
        env[STOP] = stop
    r = subprocess.run([sys.executable, str(SCRIPTS / "bring_older_designs.py"), *args], capture_output=True, encoding="utf-8",
                       errors="replace", env=env, timeout=300)
    if ARGS.show and not stop and args in (("look",), ("bring",)):
        print("\n----- " + " ".join(args) + " says -----\n" + r.stdout + r.stderr + "-----\n", flush=True)
    return r.returncode, r.stdout + r.stderr


def tree(folder):
    out = {}
    for d, _dirs, files in os.walk(folder):
        for f in files:
            if f.endswith("design.lock"):            # a lock another process holds can't be read on Windows
                continue
            p = Path(d) / f
            out[str(p.relative_to(folder))] = hashlib.sha1(p.read_bytes()).hexdigest()
    return out


def changed(a, b):
    return sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))


def strings(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for k, v in x.items():
            yield from strings(k)
            yield from strings(v)
    elif isinstance(x, list):
        for v in x:
            yield from strings(v)


def sect(out, name):
    mark = f"(the older records are named \"{name}\")"
    if mark not in out:
        return ""
    rest = out.split(mark, 1)[1]
    return rest.split("(the older records are named", 1)[0].split("\nTemplates  (", 1)[0]


def line_of(text, words):
    return next((ln for ln in text.splitlines() if words in ln), "")


def jpeg(path, w=1200, h=1800):
    path.write_bytes(b"\xff\xd8\xff\xc0\x00\x11\x08" + struct.pack(">HH", h, w) + b"\x03" + bytes(9) + b"\xff\xd9" + path.name.encode("utf-8"))


def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=1, ensure_ascii=False), encoding="utf-8")


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def make_kit(folder, photos, sheet=None, retired=(), extra=()):
    k = CONTENT / folder
    for d in (".kit", "Photos", "Carousel", "Stories"):
        (k / d).mkdir(parents=True)
    for f in list(photos) + list(extra):
        jpeg(k / "Photos" / f)
        t = time.time() - 40 * 86400
        os.utime(k / "Photos" / f, (t, t))
    write(k / ".kit" / "kit.json", {"name": folder.split(" ", 1)[1], "folder": folder})
    if sheet:
        write(k / ".kit" / "sheet.json", {"folder": str(k / "Photos"),
                                          "photos": [{"n": n, "file": str(k / "Photos" / f), "w": 1200, "h": 1800, "way": "tall"} for n, f in sheet],
                                          "retired": [{"n": n, "file": f} for n, f in retired]})
    return k


def plain(names):
    return [(i, f) for i, f in enumerate(names, 1)]


def old_list(shoot, names, old=None):
    mark = hashlib.sha1(shoot.encode("utf-8")).hexdigest()[:12]
    write((old or OLD) / "cache" / "photos" / mark / "photos.json",
          [{"n": i, "src": f"/s/x/thumbs/{i:02d}.jpg", "w": 1200, "h": 1800, "file": f, "way": "tall"} for i, f in enumerate(names, 1)])


# her blocks, as her page made them (every one carries z; ours go by their order)
def P(i, n, x, y, w, h, z, **more):
    return dict({"id": i, "n": n, "x": x, "y": y, "w": w, "h": h, "ox": 0.5, "oy": 0.5, "zoom": 1, "z": z}, **more)


def T(i, text, x, y, z, **more):
    return dict({"id": i, "type": "text", "text": text, "font": "Playfair Display", "size": 96, "weight": 400, "italic": False,
                 "upper": False, "al": "center", "ls": 0, "lh": 1.15, "color": "#2A2622", "x": x, "y": y, "w": 820,
                 "h": 110.39999999999999, "z": z}, **more)


def hers(shoot, kind, fid, name, blocks, slides=2, bg="#f4efe6", updated=1794000000.5, old=None, **state):
    folder = (old or OLD) / ("story-designs" if kind == "stories" else "designs") / shoot
    write(folder / f"{fid}.json", {"id": fid, "name": name, "updated": updated, "state": dict({"slides": slides, "bg": bg, "blocks": blocks}, **state)})
    return folder / f"{fid}.json"


def ours(kit, kind="carousel"):
    """{file name: record} of the design files in a kit, as they are on the drive."""
    d = kit / ".kit" / ("story-designs" if kind == "stories" else "designs")
    return {f.name: read(f) for f in sorted(d.glob("*.json")) if not f.name.endswith(".prev.json")} if d.is_dir() else {}


def brought(kit, kind="carousel"):
    return {r["brought_from"]["file"]: r for r in ours(kit, kind).values() if isinstance(r.get("brought_from"), dict)}


def names_by_n(kit):
    try:
        return {x["n"]: Path(x["file"]).name for x in read(kit / ".kit" / "sheet.json")["photos"]}
    except (OSError, ValueError, KeyError):
        return {}


try:
    STUDIO.mkdir(parents=True)
    write(STUDIO / "studio.json", {"posts": {"home": str(HOME)}})
    (HOME / "Drop a shoot here").mkdir(parents=True)
    CONTENT.mkdir()
    import arrange, design  # noqa: E401,E402
    import bring_older_designs as BD  # noqa: E402

    # ----- Hannah: a design of theirs, saved slides and a kit record here; a list with a gap; a photo that left -----
    HANNAH = "2026-09-23 Hannah"
    hannah = make_kit(HANNAH, ["h1.jpg", "h2.jpg", "h4.jpg", "h5.jpg"], sheet=[(1, "h1.jpg"), (2, "h2.jpg"), (4, "h4.jpg"), (5, "h5.jpg")],
                      retired=[(3, "h3.jpg")])
    old_list(HANNAH, ["h1.jpg", "h2.jpg", "h4.jpg", "h5.jpg", "gone.jpg"])     # hers numbered again from 1: h4 is 3, h5 is 4, gone.jpg 5
    code, made = design.new_design(hannah, state={"slides": 1, "bg": "#ffffff", "blocks": [
        {"id": 1, "n": 2, "x": 0, "y": 0, "w": 1080, "h": 1350, "ox": 0.5, "oy": 0.5, "zoom": 1}]}, name="Hannah carousel 1", token="page12345678")
    THEIRS = made["design"]["id"]
    (hannah / "Carousel" / "Hannah carousel 1 - slide 01.jpg").write_bytes(b"\xff\xd8 a slide they saved")
    (hannah / "Stories" / "Hannah stories - 01.jpg").write_bytes(b"\xff\xd8 a story they saved")
    write(hannah / ".kit" / "kit.json", dict(read(hannah / ".kit" / "kit.json"), carousel_set={"base": "Hannah carousel 1", "design": "dolder00000001"}))
    hers(HANNAH, "carousel", "dmw4kv46863of", "Hannah carousel 1", [
        T(17, "the paper\r\nboat", 80, 492.29877717391287, 15),                # kept first, drawn on top: z decides
        P(1, 3, 0, 0, 1080, 1350, 2),
        P(4, 1, 1080, 726.8987771739129, 940, 570, 3, oy=0.3),
        P(5, 5, 2160, 0, 1080, 1350, 4, ox=0.2, zoom=1.4),                     # gone.jpg: no longer in the shoot
        P(9, None, 3310, 70, 940, 570, 5, slot=4),
    ], slides=4, updated=1794008312.07)
    write(OLD / "designs" / HANNAH / "dmw4kv46863of.prev.json", {"id": "dmw4kv46863of", "name": "an earlier version", "updated": 1, "state": {"slides": 1, "bg": "#ffffff", "blocks": [P(1, 1, 0, 0, 1080, 1350, 1)]}})
    (OLD / "designs" / HANNAH / "dmw4kv46863of.preview.jpg").write_bytes(b"\xff\xd8 her preview")
    shutil.copyfile(OLD / "designs" / HANNAH / "dmw4kv46863of.json", OLD / "designs" / HANNAH / ".dhidden000001.json")
    try:
        os.symlink(OLD / "designs" / HANNAH / "dmw4kv46863of.json", OLD / "designs" / HANNAH / "dlink00000001.json")
        LINKED = True
    except (OSError, NotImplementedError):
        LINKED = False                                                          # a PC that may not make links
    hers(HANNAH, "carousel", "dmw5newcarous", "new carousel", [P(1, 4, 0, 0, 1080, 1350, 1)], slides=1, updated=1794000000.0,
         ask="  the ones on the rocks  ")
    hers(HANNAH, "stories", "dmw62x59fagy7", "Hannah stories 7", [
        P(57, 4, 90, 320, 863.10546875, 1229.86328125, 1, slot=1),
        T(58, "behind the scenes", 90, 1400, 2, font="Courier Prime", size=60, weight=700, lh=1.3, color="#ffffff", look="box", boxColor="#111111", w=900, h=78),
    ], slides=1, bg="#ffffff", updated=1794037072.4)
    hers(HANNAH, "stories", "stories", "Hannah stories", [P(1, 2, 0, 0, 1080, 1920, 1)], slides=1, bg="#111111", updated=1793000000.0)

    # ----- Katie: no numbered list yet; the two numberings differ (capitals first there) -----
    KATIE = "2026-08-20 Katie Austin Maternity"
    K_OLD = ["B_002.jpg", "a_001.jpg", "c_003.jpg"]
    katie = make_kit(KATIE, K_OLD, extra=["a_000.png"])                        # ours: a_000.png 1, a_001 2, B_002 3, c_003 4
    old_list(KATIE, K_OLD)
    hers(KATIE, "carousel", "dkatiecarou01", "Katie Austin Maternity carousel 1", [P(1, 1, 0, 0, 1080, 1350, 1), P(2, 2, 1080, 0, 1080, 1350, 2)], updated=1794000100.0)
    hers(KATIE, "carousel", "dkatiecollage", "collage test", [P(1, 3, 0, 0, 540, 675, 2), T(2, "hello", 100, 800, 1)], slides=1, updated=1794000200.0)
    hers(KATIE, "stories", "stories", "Katie Austin Maternity stories", [P(1, 1, 0, 0, 1080, 1920, 1)], slides=1, updated=1794000300.0)

    # ----- Aurora: only the example the Assistant made by itself is here -----
    AURORA = "2026-10-14 Aurora Family Christmas Card"
    A_NOW = ["a1.jpg", "a2.jpg", "a3.jpg"]
    aurora = make_kit(AURORA, A_NOW, sheet=plain(A_NOW))
    old_list(AURORA, A_NOW)
    EXAMPLE = design.ensure_design(aurora)["id"]
    hers(AURORA, "carousel", "dfamilycard01", "family card", [P(1, 2, 0, 0, 1080, 1350, 1)], slides=1)

    # ----- Bad: designs that can't come faithfully, and one that can -----
    BAD = "2026-07-01 Bad"
    B_NOW = ["b1.jpg", "b2.jpg"]
    bad = make_kit(BAD, B_NOW, sheet=plain(B_NOW))
    old_list(BAD, B_NOW)
    one = [P(1, 1, 0, 0, 1080, 1350, 1)]
    hers(BAD, "carousel", "dbadslides001", "too many slides", one, slides=21)
    hers(BAD, "carousel", "dbadkey000001", "a key of hers", [P(1, 1, 0, 0, 1080, 1350, 1, fit="contain")])
    hers(BAD, "carousel", "dbadzoom00001", "zoomed far", [P(1, 1, 0, 0, 1080, 1350, 1, zoom=40)])
    hers(BAD, "carousel", "dbadnumber001", "a number too many", [P(1, 1, 0, 0, 1080, 1350, 1), P(2, 99, 1080, 0, 1080, 1350, 2)])
    hers(BAD, "carousel", "dbadoffstrip1", "off the slides", [P(1, 1, 9000, 0, 1080, 1350, 1)])
    hers(BAD, "carousel", "dbadempty0001", "nothing on it", [])
    hers(BAD, "carousel", "dbadstate0001", "look on a carousel", [T(1, "hi", 80, 80, 1, look="neon")])
    (OLD / "designs" / BAD / "dbadjson00001.json").write_text("{ this is not json", encoding="utf-8")
    write(OLD / "designs" / BAD / "dbadshape0001.json", {"id": "dbadshape0001", "name": "no state"})
    hers(BAD, "carousel", "dgood00000001", "the good one", [P(7, 2, 0, 0, 1080, 1350, 3, role="x", fit=""), T(8, "", 80, 80, 9, role="q-list")], slides=1)
    hers(BAD, "stories", "dbadstories01", "forty-one stories", [P(1, 1, 0, 0, 1080, 1920, 1)], slides=41)

    # ----- Nolist: her list of photos isn't there -----
    NOLIST = "2026-06-01 Nolist"
    nolist = make_kit(NOLIST, ["Z9.jpg", "a1.jpg"], sheet=[(1, "a1.jpg"), (2, "Z9.jpg")])
    f1 = hers(NOLIST, "carousel", "dnolist000001", "with photos", [P(1, 1, 0, 0, 1080, 1350, 1)], slides=1)       # her 1 is Z9.jpg (capitals first)
    hers(NOLIST, "carousel", "dnolisttext01", "only words", [T(1, "just words", 80, 80, 1)], slides=1)

    # ----- Trouble: a design file of ours that can't be read -----
    TROUBLE = "2026-05-01 Trouble"
    trouble = make_kit(TROUBLE, ["t1.jpg"], sheet=plain(["t1.jpg"]))
    old_list(TROUBLE, ["t1.jpg"])
    (trouble / ".kit" / "designs").mkdir()
    (trouble / ".kit" / "designs" / "dours000000001.json").write_text('{"id": "dours000000001", "name": "cut sh', encoding="utf-8")
    hers(TROUBLE, "carousel", "dtrouble00001", "would come", one, slides=1)
    hers(TROUBLE, "stories", "dtroublestory", "stories still come", [P(1, 1, 0, 0, 1080, 1920, 1)], slides=1)

    # ----- Nokit: an older shoot with no post kit -----
    hers("2026-01-01 Nokit", "carousel", "dnokit0000001", "nowhere to go", one, slides=1)

    # ----- Cut1..3: for runs cut off part way; Locked; Full and Stale (in-process) -----
    CUTS = {}
    for tag in ("Cut1", "Cut2", "Cut3", "Locked", "Full", "Stale", "Saved", "Lost"):
        nm = f"2026-04-01 {tag}"
        names = [f"{tag.lower()}{i}.jpg" for i in (1, 2, 3)]
        CUTS[tag] = make_kit(nm, names, sheet=plain(names))
        old_list(nm, names)
        hers(nm, "carousel", "dcutcarousel1", f"{tag} one", [P(1, 3, 0, 0, 1080, 1350, 1)], slides=1, updated=1794000300.0)
        hers(nm, "carousel", "dcutcarousel2", f"{tag} two", [P(1, 2, 0, 0, 1080, 1350, 1)], slides=1, updated=1794000200.0)
        hers(nm, "stories", "stories", f"{tag} stories", [P(1, 1, 0, 0, 1080, 1920, 1)], slides=1, updated=1794000100.0)

    # ----- templates: hers, one of ours with the same name, a story template, one that is not a template -----
    code, t_ours = design.save_template("My Test Template", {"slides": 1, "bg": "#ffffff", "blocks": [
        {"id": 1, "n": None, "x": 0, "y": 0, "w": 1080, "h": 1350}]}, from_name="Aurora", token="tpl123456789")
    T_OURS = t_ours["template"]["id"]
    write(OLD / "templates" / "tmw5m7o1gjiy5.json", {"id": "tmw5m7o1gjiy5", "name": "My Test Template", "from": "Hannah", "updated": 1794008285.04,
                                                     "template": {"slides": 2, "bg": "#f4efe6", "frames": [
                                                         {"x": 1080, "y": 0, "w": 1080, "h": 1350, "z": 5}, {"x": 0, "y": 0, "w": 1080, "h": 1350, "z": 3}],
                                                         "texts": [{"type": "text", "text": "title", "font": "Poppins", "size": 96, "weight": 400, "italic": False,
                                                                    "upper": False, "al": "center", "ls": 0, "lh": 1.15, "color": "#ffffff", "x": 80, "y": 500, "w": 820, "h": 110, "z": 4}]}})
    write(OLD / "templates" / "tmw5m7o1gjiy5.prev.json", {"id": "tmw5m7o1gjiy5", "name": "before"})
    write(OLD / "templates" / "tbadtemplate1.json", {"id": "tbadtemplate1", "name": "not a template", "template": {"slides": 1, "bg": "#ffffff"}})
    write(OLD / "templates" / "tbadslides001.json", {"id": "tbadslides001", "name": "Twenty-one slides", "from": "", "updated": 1794008000.0,
                                                     "template": {"slides": 21, "bg": "#ffffff", "frames": [{"x": 0, "y": 0, "w": 1080, "h": 1350, "z": 1}], "texts": []}})
    write(OLD / "story-templates" / "tstorytempl01.json", {"id": "tstorytempl01", "name": "Story two up", "from": "Hannah", "updated": 1794008000.0,
                                                           "template": {"slides": 1, "bg": "#111111", "frames": [{"x": 60, "y": 270, "w": 960, "h": 680},
                                                                                                                {"x": 60, "y": 980, "w": 960, "h": 680}], "texts": []}})
    write(OLD2 / "templates" / "tcuttemplate1.json", {"id": "tcuttemplate1", "name": "Cut template", "from": "", "updated": 1794008000.0,
                                                      "template": {"slides": 1, "bg": "#ffffff", "frames": [{"x": 0, "y": 0, "w": 1080, "h": 1350, "z": 1}], "texts": []}})

    OLD_BEFORE, OLD2_BEFORE = tree(OLD), tree(OLD2)
    ours_before = {"hannah": tree(hannah), "templates": tree(STUDIO / "design-templates")}
    theirs_first = design.list_designs(hannah)[0]["id"]

    # ================= look =================
    before = tree(TMP)
    code, out = run("look")
    check("look changes nothing at all, anywhere", not changed(before, tree(TMP)), changed(before, tree(TMP)))
    check("look ends by saying nothing was changed, and to bring only on their yes (exit 1: some can't come)",
          code == 1 and "Nothing was changed." in out and "only when they say yes" in out, (code, out[-400:]))
    h = sect(out, HANNAH)
    check("look: the kit, and how the numbers were checked", f"Post kit: \"{HANNAH}\"." in h and "older page's own numbered list" in h, h[:500])
    ln = line_of(h, "Carousel design \"Hannah carousel 1\"")
    check("look: a name that is taken lands under \"(older)\", beside the one here, which stays as it is and still opens",
          "can be brought" in ln and "called \"Hannah carousel 1 (older)\" because \"Hannah carousel 1\" is taken" in ln
          and "beside the 1 already here, which stays as it is" in ln and "opens on the same one as before" in ln, ln)
    check("look: what is on it, and that it is not saved yet (the Carousel folder is not touched)",
          "4 slides, 2 photos, 2 empty frames, 1 text box" in ln and "Not saved yet here" in ln and "Carousel folder is touched" in ln, ln)
    check("look: every photo number both ways, by file name", "photo 3 there is \"h4.jpg\", number 4 here" in h and "photo 1 there is \"h1.jpg\", number 1 here" in h, h)
    check("look: a photo that left the shoot is said, with a Not brought line", "photo 5 there is \"gone.jpg\", not in this shoot now" in h
          and "Not brought: the photo in one frame (photo 5 there, \"gone.jpg\")" in h and "comes over empty" in h, h)
    check("look: sets of stories, the one from before there were sets among them; with none here the page opens on her newest",
          "Set of stories \"Hannah stories 7\": can be brought" in h and "Set of stories \"Hannah stories\": can be brought" in h
          and "the page opens on this one" in line_of(h, "Hannah stories 7") and "the page opens on this one" not in line_of(h, "\"Hannah stories\""), h)
    k = sect(out, KATIE)
    check("look: a kit with no numbers yet says so, and shows them as they will be", "have no numbers here yet" in k
          and "photo 1 there is \"B_002.jpg\", number 3 here" in k and "photo 3 there is \"c_003.jpg\", number 4 here" in k, k)
    b = sect(out, BAD)
    for name, words in (("too many slides", "it has 21 slides, and a carousel here holds 1 to 20"), ("a key of hers", "no place for (\"fit\")"),
                        ("zoomed far", "zoom inside its frame is outside what this page keeps"), ("a number too many", "photo 99: the older list has no photo with that number"),
                        ("off the slides", "sits off the slides"), ("nothing on it", "there is nothing on it"), ("look on a carousel", "no place for (\"look\")"),
                        ("dbadjson00001", "the older record can't be read"), ("no state", "the older record can't be read"),
                        ("forty-one stories", "it has 41 stories, and a set of stories here holds 1 to 40")):
        ln = line_of(b, f"\"{name}\"")
        check(f"look: \"{name}\" can't be brought, and says why ({words[:40]}...)", "can't be brought" in ln and words in ln, ln or b[:300])
    check("look: the good one beside them can be brought (keys that change nothing are let through)", "\"the good one\": can be brought" in b, b)
    n = sect(out, NOLIST)
    check("look: no older list: says so, and what to ask; the design with photos can't come, the one with only words can",
          "The photo numbers can't be checked" in n and "did you ever add photos" in n and "\"with photos\": can't be brought" in n
          and "\"only words\": can be brought" in n, n)
    t = sect(out, TROUBLE)
    check("look: a design of ours that can't be read stops that shoot's carousel designs; its stories still can come",
          "\"would come\": can't be brought" in t and "can't be read right now" in t and "\"stories still come\": can be brought" in t, t)
    check("look: an older shoot with no post kit is said", "No post kit by that name" in sect(out, "2026-01-01 Nokit"), out[-600:])
    tp = out.split("\nTemplates  (", 1)[1] if "\nTemplates  (" in out else ""
    check("look: the template comes as a template of theirs, under \"(older)\" since the name is taken; the one that is not a template says so",
          "\"My Test Template\": can be brought: comes over as a template of theirs" in tp and "called \"My Test Template (older)\"" in tp
          and "2 slides, 2 empty frames, 1 text box" in tp and "\"not a template\": can't be brought" in tp and "Story template \"Story two up\": can be brought" in tp
          and "it has 21 slides" in line_of(tp, "\"Twenty-one slides\": can't be brought"), tp)
    code, out = run("look", "--shoot", "Hannah")
    check("look --shoot: only that shoot, and the templates wait", code == 0 and HANNAH in out and KATIE not in out and "Templates  (" not in out, (code, out[-300:]))
    code, out = run("look", "--shoot", "Nobody")
    check("look --shoot with no such shoot: STOP, exit 2", code == 2 and out.startswith("STOP:"), (code, out))
    code, out = run("look", "--from", str(TMP / "not there"))
    check("look --from a folder that isn't there: STOP, exit 2", code == 2 and out.startswith("STOP:"), (code, out))
    code, out = run("look", "--shoot", "Nolist", "--photos-unchanged")
    check("look --photos-unchanged: the names by name order, marked NOT checked (capitals first: her 1 is Z9.jpg, our 2)",
          "NOT checked" in out and "photo 1 there is \"Z9.jpg\", number 2 here" in out, out)

    # ================= in-process: limits =================
    A = argparse.Namespace(photos_unchanged=False, names_confirmed=False, old=None, shoot=None)
    full = CUTS["Full"]
    s = BD.Shoot(OLD, full.name, BD.old_shoots(OLD)[full.name], A, True)
    keep = design.DESIGNS_MAX
    design.DESIGNS_MAX = 1
    try:
        s.plan()
    finally:
        design.DESIGNS_MAX = keep
    got = [(p["ok"], p["why"]) for p in s.plans["carousel"]]
    check("a shoot that is full takes no more than fit (the first comes, the second says why)",
          [g[0] for g in got] == [True, False] and "as many as fit" in got[1][1], got)
    stale = CUTS["Stale"]
    s = BD.Shoot(OLD, stale.name, BD.old_shoots(OLD)[stale.name], A, True)
    s.plan()
    p = next(p for p in s.plans["carousel"] if p["rows"].get(3))
    rows = [x for x in arrange.sheet_rows(stale) if x["n"] != 3]
    wrote = s._write(p, rows, arrange.sheet_stamp(stale))
    check("a photo that left the list between the plan and the write: that design is not written",
          wrote is False and not ours(stale), (wrote, list(ours(stale))))
    p2 = next(x for x in s.plans["carousel"] if x is not p)
    (stale / ".kit" / "designs").mkdir(exist_ok=True)
    inway = stale / ".kit" / "designs" / f"{p2['as_id']}.prev.json"
    inway.write_text("{}", encoding="utf-8")
    wrote = s._write(p2, arrange.sheet_rows(stale), arrange.sheet_stamp(stale))
    check("a file already carrying the id a design was to get: nothing is written under it",
          wrote is False and os.listdir(stale / ".kit" / "designs") == [inway.name], (wrote, os.listdir(stale / ".kit" / "designs")))
    inway.unlink()

    # ================= cut off, then finished =================
    def cut(tag, stop):
        kit = CUTS[tag]
        c1, o1 = run("bring", "--shoot", tag, stop=stop)
        note = read(kit / ".kit" / "brought-older-designs.json") if (kit / ".kit" / "brought-older-designs.json").exists() else {"items": {}}
        mid = (len(ours(kit)), len(ours(kit, "stories")))
        c2, o2 = run("bring", "--shoot", tag)
        ids = {k: v["id"] for k, v in note["items"].items()}
        now = read(kit / ".kit" / "brought-older-designs.json")["items"]
        have = {f"carousel/{f}": r["id"] for f, r in brought(kit).items()}
        have.update({f"stories/{f}": r["id"] for f, r in brought(kit, "stories").items()})
        return c1, mid, c2, o2, ids, now, have

    c1, mid, c2, o2, ids, now, have = cut("Cut1", "after-journal")
    check("cut off right after the note: nothing was written yet, and the note holds three ids (names and ids only)",
          c1 == 9 and mid == (0, 0) and len(ids) == 3, (c1, mid, ids))
    check("...the next run finishes it under the SAME ids, each once", c2 == 0 and have == ids and len(ours(CUTS["Cut1"])) == 2
          and len(ours(CUTS["Cut1"], "stories")) == 1 and all(v["state"] == "brought" for v in now.values()), (c2, have, ids, now, o2[-300:]))
    c1, mid, c2, o2, ids, now, have = cut("Cut2", "after-first")
    check("cut off after the first design: one is here; the next run brings the other two under the ids noted, none twice",
          c1 == 9 and mid == (1, 0) and c2 == 0 and have == ids and len(ours(CUTS["Cut2"])) == 2 and len(ours(CUTS["Cut2"], "stories")) == 1
          and "already brought" in o2, (c1, mid, c2, have, ids, o2[-400:]))
    c1, mid, c2, o2, ids, now, have = cut("Cut3", "after-designs")
    check("cut off after the last design, before the note was finished: the next run brings nothing twice and finishes the note",
          c1 == 9 and mid == (2, 1) and c2 == 0 and have == ids and len(ours(CUTS["Cut3"])) == 2 and o2.count("already brought") == 3
          and all(v["state"] == "brought" for v in now.values()), (c1, mid, c2, have, ids, now))
    c1, o1 = run("bring", "--from", str(OLD2), stop="after-template-journal")
    tnote = read(STUDIO / "brought-older-templates.json")["items"]
    n_mid = len(design.list_templates())
    c2, o2 = run("bring", "--from", str(OLD2))
    c3, o3 = run("bring", "--from", str(OLD2))
    cut_t = [t for t in design.list_templates() if t["name"] == "Cut template"]
    check("a template cut off right after its note: finished by the next run under the same id, and never twice",
          c1 == 9 and n_mid == 1 and c2 == 0 and len(cut_t) == 1 and cut_t[0]["id"] == tnote["carousel/tcuttemplate1.json"]["id"]
          and c3 == 0 and "already brought" in o3 and len(design.list_templates()) == 2, (c1, n_mid, c2, cut_t, tnote, o3))

    # a template of ours that can't be read: no template is brought beside it
    garbage = STUDIO / "design-templates" / "tgarbage000001.json"
    garbage.write_text('{"id": "tgarbage000001", "name": "cut sh', encoding="utf-8")
    write(OLD2 / "templates" / "tsecond0000001.json", {"id": "tsecond0000001", "name": "Second", "from": "", "updated": 1794008001.0,
                                                       "template": {"slides": 1, "bg": "#ffffff", "frames": [{"x": 0, "y": 0, "w": 1080, "h": 1350, "z": 1}], "texts": []}})
    names_before = sorted(os.listdir(STUDIO / "design-templates"))
    c4, o4 = run("bring", "--from", str(OLD2))
    check("a template of ours that can't be read: no template is brought beside it, and it says why",
          c4 == 1 and "\"Second\": can't be brought" in o4 and "can't be read right now" in o4 and sorted(os.listdir(STUDIO / "design-templates")) == names_before, (c4, o4))
    garbage.unlink()                                            # the test's own file
    (OLD2 / "templates" / "tsecond0000001.json").unlink()
    OLD2_BEFORE = tree(OLD2)

    # ================= the lock =================
    locked = CUTS["Locked"]
    holder = subprocess.Popen([sys.executable, "-c",
                               "import sys, time; sys.path.insert(0, sys.argv[1]); import arrange, design; from pathlib import Path\n"
                               "with arrange.locked(design.design_lock(Path(sys.argv[2]))):\n    print('held', flush=True); time.sleep(120)",
                               str(SCRIPTS), str(locked)], stdout=subprocess.PIPE, encoding="utf-8")
    try:
        holder.stdout.readline()
        mine = tree(locked)
        code, out = run("bring", "--shoot", "Locked")
        left = [k for k in changed(mine, tree(locked)) if not k.endswith("design.lock")]
        check("while something else holds the designer's lock, nothing is written, and it says to try again",
              code == 1 and "something else is saving this shoot's designs" in out and not left, (code, out[-300:], left))
    finally:
        holder.kill()
        holder.wait()

    # ================= bring =================
    code, out = run("bring")
    check("bring: exit 1 (some can't come) and a count", code == 1 and "Done: " in out and "could not be (see above)" in out, (code, out[-300:]))

    # --- Hannah: beside ours ---
    after = tree(hannah)
    diff = changed(ours_before["hannah"], after)
    new = [k for k in diff if k not in ours_before["hannah"]]
    check("Hannah: nothing that was there changed (their design, its folder, the saved slide and story, kit.json, the list): only new files",
          diff == new and all(k.startswith(".kit" + os.sep) for k in new), [k for k in diff if k in ours_before["hannah"]])
    got = brought(hannah)
    check("Hannah: both carousel designs came, as new files under new ids (not hers); her .prev, her preview picture, a hidden file and a link are not designs",
          sorted(got) == ["dmw4kv46863of.json", "dmw5newcarous.json"] and len(ours(hannah)) == 3
          and all(r["id"] not in ("dmw4kv46863of", "dmw5newcarous", THEIRS) and design.ID.fullmatch(r["id"]) for r in got.values()), (sorted(got), list(ours(hannah))))
    r = got.get("dmw4kv46863of.json", {})
    st = r.get("state", {})
    bl = st.get("blocks", [])
    check("Hannah: under \"(older)\"; where it came from is a file NAME and her id",
          r.get("name") == "Hannah carousel 1 (older)" and r.get("brought_from", {}).get("file") == "dmw4kv46863of.json"
          and r["brought_from"].get("id") == "dmw4kv46863of" and r.get("made_by") == "brought" and r.get("rev") == 0, {k: v for k, v in r.items() if k != "state"})
    check("Hannah: her blocks, stacked by z, are ours in that ORDER (the text she kept first is last, on top), ids 1 to 5",
          [b.get("type", "photo") for b in bl] == ["photo", "photo", "photo", "photo", "text"] and [b["id"] for b in bl] == [1, 2, 3, 4, 5]
          and bl[-1]["text"] == "the paper\nboat" and bl[-1]["color"] == "#2a2622", bl)
    by = names_by_n(hannah)
    check("Hannah: her photo 3 and 1 are h4.jpg and h1.jpg here (numbers 4 and 1), and the record keeps those names",
          [by.get(b["n"]) for b in bl[:2]] == ["h4.jpg", "h1.jpg"] and r.get("names") == {"4": "h4.jpg", "1": "h1.jpg"} and bl[1]["oy"] == 0.3
          and bl[1]["y"] == 726.9, (bl[:2], r.get("names")))
    check("Hannah: the photo that left the shoot: its frame is empty, back to the middle, and the design says one was dropped; her empty frame keeps its slot",
          bl[2]["n"] is None and (bl[2]["ox"], bl[2]["zoom"]) == (0.5, 1) and r.get("dropped") == 1 and bl[3]["n"] is None and bl[3].get("slot") == 4, bl[2:4])
    r2 = got.get("dmw5newcarous.json", {})
    check("Hannah: the note for the Assistant comes with its design; her time of the last change is kept",
          r2.get("ask") == "the ones on the rocks" and r2.get("updated", "").startswith("2026-") and r2.get("name") == "new carousel", {k: v for k, v in r2.items() if k != "state"})
    lst = design.list_designs(hannah)
    check("Hannah: the page still opens on THEIR design (the brought ones sort under it, her newest first)",
          lst[0]["id"] == theirs_first == THEIRS and [d["name"] for d in lst[1:]] == ["Hannah carousel 1 (older)", "new carousel"], [(d["name"], d["t"]) for d in lst])
    check("Hannah: every record written passes the designer's own check, and is not saved yet (no set is claimed)",
          all(design.load_design(hannah, x["id"]) is not None and design.set_info(hannah, x) is None for x in lst[1:])
          and design.count_worked_on(hannah) == 3 and read(hannah / ".kit" / "kit.json")["carousel_set"]["design"] == "dolder00000001", lst)
    sg = brought(hannah, "stories")
    s7 = sg.get("dmw62x59fagy7.json", {})
    tb = [b for b in s7.get("state", {}).get("blocks", []) if b.get("type") == "text"]
    check("Hannah: both sets of stories came (\"stories.json\" too), a story's text keeps its look and box colour, widths are rounded as ours are",
          sorted(sg) == ["dmw62x59fagy7.json", "stories.json"] and tb and tb[0].get("look") == "box" and tb[0].get("boxColor") == "#111111"
          and s7["state"]["blocks"][0]["w"] == 863.11 and by.get(s7["state"]["blocks"][0]["n"]) == "h5.jpg"
          and sg["stories.json"]["id"] != "stories", sg)
    sl = design.list_designs(hannah, "stories")
    check("Hannah: with no stories of theirs here, the stories page opens on her newest set", [d["name"] for d in sl] == ["Hannah stories 7", "Hannah stories"]
          and all(design.load_design(hannah, d["id"], "stories") for d in sl), [(d["name"], d["t"]) for d in sl])

    # --- Katie: numbered first ---
    by = names_by_n(katie)
    got = brought(katie)
    c1 = got.get("dkatiecarou01.json", {}).get("state", {}).get("blocks", [])
    c2 = got.get("dkatiecollage.json", {}).get("state", {}).get("blocks", [])
    check("Katie: the photos were numbered first (kit.py's own sheet), and her 1, 2 and 3 are B_002, a_001 and c_003 here",
          by == {1: "a_000.png", 2: "a_001.jpg", 3: "B_002.jpg", 4: "c_003.jpg"} and [by.get(b["n"]) for b in c1] == ["B_002.jpg", "a_001.jpg"]
          and len(c2) == 2 and c2[0].get("type") == "text" and by.get(c2[1]["n"]) == "c_003.jpg", (by, c1, c2))
    check("Katie: nothing of theirs was here, so the page opens on her newest (\"collage test\")",
          [d["name"] for d in design.list_designs(katie)] == ["collage test", "Katie Austin Maternity carousel 1"]
          and len(brought(katie, "stories")) == 1, [d["name"] for d in design.list_designs(katie)])

    # --- Aurora: only the Assistant's own example was here ---
    lst = design.list_designs(aurora)
    check("Aurora: the example the Assistant made by itself is as it was, and the page opens on hers",
          [d["name"] for d in lst][0] == "family card" and any(d["id"] == EXAMPLE and d.get("made_by") == "assistant" for d in lst) and len(lst) == 2, [(d["name"], d["id"]) for d in lst])

    # --- Bad, Nolist, Trouble ---
    check("Bad: only the good one came (keys that change nothing left out), and no set of stories",
          sorted(brought(bad)) == ["dgood00000001.json"] and not ours(bad, "stories")
          and all(set(b) <= {"id", "n", "x", "y", "w", "h", "ox", "oy", "zoom", "type", "text", "font", "size", "weight", "italic", "upper", "al", "ls", "lh", "color"}
                  for b in brought(bad)["dgood00000001.json"]["state"]["blocks"]), sorted(brought(bad)))
    check("Nolist: the design with only words came; the one with photos did not (nobody was asked)", sorted(brought(nolist)) == ["dnolisttext01.json"], sorted(brought(nolist)))
    tfile = trouble / ".kit" / "designs" / "dours000000001.json"
    check("Trouble: no carousel design was brought beside the one of ours that can't be read, which is untouched; its stories came",
          sorted(os.listdir(trouble / ".kit" / "designs")) == ["dours000000001.json"] and tfile.read_text(encoding="utf-8").endswith("cut sh")
          and len(brought(trouble, "stories")) == 1, os.listdir(trouble / ".kit" / "designs"))

    # --- templates ---
    ts = design.list_templates()
    mine = next((t for t in ts if t["id"] == T_OURS), None)
    hers_t = next((t for t in ts if t["name"] == "My Test Template (older)"), None)
    check("templates: ours is byte for byte what it was; hers is a template of theirs beside it, under \"(older)\", from \"Hannah\"",
          not [k for k in changed(ours_before["templates"], tree(STUDIO / "design-templates")) if k in ours_before["templates"]]
          and mine is not None and hers_t is not None and hers_t["from"] == "Hannah" and hers_t["id"] not in (T_OURS, "tmw5m7o1gjiy5"), ts)
    tb = hers_t["template"]["blocks"] if hers_t else []
    check("templates: stacked by her z (frame, text, frame), every frame empty, slots in HER frame order",
          [(b.get("type", "photo"), b.get("slot"), b.get("x")) for b in tb] == [("photo", 2, 0), ("text", None, 80), ("photo", 1, 1080)]
          and all(b.get("n") is None for b in tb if b.get("type") != "text"), tb)
    st_t = design.list_templates("stories")
    check("templates: a story template goes to the story templates; the two that can't come were not brought (three files of ours, no more)",
          [t["name"] for t in st_t] == ["Story two up"] and sorted(t["name"] for t in ts) == ["Cut template", "My Test Template", "My Test Template (older)"]
          and len([f for f in os.listdir(STUDIO / "design-templates") if f.endswith(".json")]) == 3, (st_t, [t["name"] for t in ts], os.listdir(STUDIO / "design-templates")))

    # ================= no path =================
    ob, ob2 = str(OLD), OLD.as_posix()
    leaks = []
    for d, _dirs, files in os.walk(TMP):
        if Path(d) == OLD or OLD in Path(d).parents or Path(d) == OLD2 or OLD2 in Path(d).parents:
            continue
        for f in files:
            if f.endswith(".json") and ("brought" in f or (Path(d).name in ("designs", "story-designs", "design-templates", "story-templates"))):
                txt = (Path(d) / f).read_text(encoding="utf-8", errors="replace")
                if ob in txt or ob2 in txt or str(OLD2) in txt:
                    leaks.append(f)
    check("nothing written (designs, templates, notes) holds the older folder's path", not leaks, leaks)

    # ================= twice =================
    before = tree(TMP)
    code, out = run("bring")
    check("a second bring writes nothing at all, and says each one is already brought",
          not changed(before, tree(TMP)) and out.count("already brought") >= 15, (changed(before, tree(TMP)), out.count("already brought")))
    code, out = run("bring", "--shoot", "Katie")
    check("...and with nothing left for a shoot it says so (exit 0)", code == 0 and "Done: 0 brought." in out, (code, out[-300:]))
    code, out = run("look", "--shoot", "Katie")
    check("...and look says everything there is here already", code == 0 and "everything there is here already" in out, (code, out[-300:]))

    # after a save from the page (the mark rides along), with the mark lost, with the note lost
    saved = CUTS["Saved"]
    run("bring", "--shoot", "Saved")
    d = next(iter(brought(saved).values()))
    st2 = dict(d["state"], bg="#000000")
    code, ans = design.save_from_page({"kit": saved.name, "design": d["id"], "page": "testpage0001", "base": 0, "stamp": arrange.sheet_stamp(saved), "state": st2})
    n_before = (len(ours(saved)), len(ours(saved, "stories")))
    c2, o2 = run("bring", "--shoot", "Saved")
    check("a brought design changed on the page keeps where it came from, and is never brought a second time",
          code == 200 and ans.get("rev") == 1 and read(saved / ".kit" / "designs" / f"{d['id']}.json").get("brought_from", {}).get("file") == d["brought_from"]["file"]
          and (len(ours(saved)), len(ours(saved, "stories"))) == n_before == (2, 1) and c2 == 0, (code, ans, n_before))
    lost = CUTS["Lost"]
    run("bring", "--shoot", "Lost")
    for f, rec in ours(lost).items():
        rec.pop("brought_from", None)
        write(lost / ".kit" / "designs" / f, rec)
    c2, o2 = run("bring", "--shoot", "Lost")
    check("with the mark gone from the records, the note alone keeps them from coming twice", c2 == 0 and len(ours(lost)) == 2 and o2.count("already brought") == 3, (c2, len(ours(lost)), o2[-300:]))
    os.replace(lost / ".kit" / "brought-older-designs.json", TMP / "set-aside-note.json")
    c2, o2 = run("bring", "--shoot", "Lost")
    check("with the note gone, the mark alone keeps the stories from coming twice (and the note is made again)",
          len(ours(lost, "stories")) == 1 and "\"Lost stories\": already brought" in o2, (len(ours(lost, "stories")), o2[-400:]))

    # ================= --photos-unchanged, for real =================
    code, out = run("bring", "--shoot", "Nolist", "--photos-unchanged")
    check("--photos-unchanged without their yes to the names: nothing with a photo is brought", code == 1 and sorted(brought(nolist)) == ["dnolisttext01.json"]
          and "not proof" in out, (code, out[-400:]))
    code, out = run("bring", "--shoot", "Nolist", "--photos-unchanged", "--names-confirmed")
    r = brought(nolist).get("dnolist000001.json", {})
    check("--photos-unchanged --names-confirmed: brought by name order, capitals first (her 1 is Z9.jpg, number 2 here)",
          code == 0 and r and names_by_n(nolist).get(r["state"]["blocks"][0]["n"]) == "Z9.jpg", (code, r, out[-300:]))
    os.utime(nolist / "Photos" / "a1.jpg", None)                # a photo saved again after the older design was: name order proves nothing
    hers(NOLIST, "carousel", "dnolistlater1", "after a photo changed", [P(1, 2, 0, 0, 1080, 1350, 1)], slides=1)
    t0 = time.time() - 3600
    os.utime(OLD / "designs" / NOLIST / "dnolistlater1.json", (t0, t0))
    code, out = run("bring", "--shoot", "Nolist", "--photos-unchanged", "--names-confirmed")
    check("...but not when a photo was saved again after the oldest older design: name order no longer shows which photo it was",
          "dnolistlater1.json" not in brought(nolist) and "added or saved again after" in out, (sorted(brought(nolist)), out[-500:]))
    for k in [k for k in tree(OLD) if "dnolistlater1" in k]:
        OLD_BEFORE[k] = tree(OLD)[k]                             # the test's own addition

    # ================= the older records =================
    check("the older records are unchanged, byte for byte, and nothing was added beside them",
          not changed(OLD_BEFORE, tree(OLD)) and not changed(OLD2_BEFORE, tree(OLD2)), changed(OLD_BEFORE, tree(OLD)))

    # ================= the review's fixes (Nov 30) =================
    # --- our own numbered list, there but cut short: never "no numbers yet" ---
    SHEETCUT = "2026-03-01 Sheetcut"
    names = ["a.jpg", "b.jpg", "c.jpg", "d.jpg"]
    sheetcut = make_kit(SHEETCUT, names, sheet=[(2, "a.jpg"), (5, "b.jpg"), (7, "c.jpg"), (9, "d.jpg")])
    old_list(SHEETCUT, names)
    hers(SHEETCUT, "carousel", "dsheetcut0001", "sheet cut", [P(1, 3, 0, 0, 1080, 1350, 1)], slides=1)
    hers(SHEETCUT, "carousel", "dsheetcutword", "sheet cut words", [T(1, "words", 80, 80, 1)], slides=1)
    whole = (sheetcut / ".kit" / "sheet.json").read_text(encoding="utf-8")
    (sheetcut / ".kit" / "sheet.json").write_text(whole[:len(whole) // 2], encoding="utf-8")
    mine = tree(sheetcut)
    code, out = run("look", "--shoot", "Sheetcut")
    check("our numbered list cut short: look says it can't be read, and never \"no numbers here yet\"",
          code == 1 and out.count("numbered list of photos here is there but can't be read right now") == 2 and "no numbers here yet" not in out
          and "can be brought" not in out, (code, out[-600:]))
    code, out = run("bring", "--shoot", "Sheetcut")
    check("...and bring numbers nothing again and writes nothing in that shoot (the cut list is as it was)",
          code == 1 and not [k for k in changed(mine, tree(sheetcut)) if not k.endswith("design.lock")] and "Done: 0 brought" in out
          and (sheetcut / ".kit" / "sheet.json").read_text(encoding="utf-8") == whole[:len(whole) // 2], (code, changed(mine, tree(sheetcut)), out[-300:]))

    # --- a hole in one design's list of blocks stops that ONE design ---
    HOLE = "2026-03-02 Hole"
    names = ["o1.jpg", "o2.jpg"]
    hole = make_kit(HOLE, names, sheet=plain(names))
    old_list(HOLE, names)
    hers(HOLE, "carousel", "dholegood0001", "beside the hole", [P(1, 1, 0, 0, 1080, 1350, 1)], slides=1)
    hers(HOLE, "carousel", "dholenull0001", "a hole in it", [P(1, 2, 0, 0, 1080, 1350, 1), None], slides=1)
    hers(HOLE, "carousel", "dholelist0001", "a list in it", [[1, 2]], slides=1)
    hers(HOLE, "stories", "stories", "Hole stories", [P(1, 1, 0, 0, 1080, 1920, 1)], slides=1)
    code, out = run("bring", "--shoot", "Hole")
    check("a block that is null, or a list: that design is refused by name with the reason, and the good ones beside it come",
          code == 1 and sorted(brought(hole)) == ["dholegood0001.json"] and len(brought(hole, "stories")) == 1
          and "neither a photo frame nor a text box" in line_of(out, "\"a hole in it\": can't be brought")
          and "neither a photo frame nor a text box" in line_of(out, "\"a list in it\": can't be brought") and "make sense of" not in out, (code, out[-700:]))
    keep = getattr(BD, "_plan_design", None)

    def boom(*a, **k):
        raise AttributeError("a shape nobody foresaw")
    BD._plan_design = boom
    try:
        pp = BD.plan_design(OLD / "designs" / HOLE / "dholegood0001.json", "carousel", s.numbers, False, False) if keep else {}
    finally:
        BD._plan_design = keep
    check("...and a shape nobody foresaw in one design is that design's own \"can't be brought\", never the shoot's",
          pp.get("ok") is False and pp.get("why") == BD.NOT_A_DESIGN and pp.get("shown") == "dholegood0001", pp)

    # --- "already brought" is what the record HOLDS, not only its file name ---
    AGAIN = "2026-03-03 Again"
    names = ["g1.jpg", "g2.jpg"]
    again = make_kit(AGAIN, names, sheet=plain(names))
    old_list(AGAIN, names)
    sfile = hers(AGAIN, "stories", "stories", "Again stories", [P(1, 1, 0, 0, 1080, 1920, 1)], slides=1, updated=1794000000.0)
    hers(AGAIN, "carousel", "dagaincarous1", "Again carousel", [P(1, 1, 0, 0, 1080, 1350, 1)], slides=1)
    run("bring", "--shoot", "Again")
    first = dict(ours(again, "stories"))
    hers(AGAIN, "stories", "stories", "Again stories", [P(1, 1, 0, 0, 1080, 1920, 1)], slides=1, updated=1794999999.0)
    code, out = run("look", "--shoot", "Again")
    check("the same older record saved again with only its time moved on is still already brought",
          code == 0 and "\"Again stories\": already brought" in out and "everything there is here already" in out, (code, out[-400:]))
    hers(AGAIN, "stories", "stories", "Again stories", [P(1, 1, 0, 0, 1080, 1920, 1), P(2, 2, 1080, 0, 1080, 1920, 2), T(3, "more", 80, 80, 3)],
         slides=2, updated=1794999999.0)
    code, out = run("look", "--shoot", "Again")
    ln = line_of(out, "Set of stories \"Again stories\"")
    check("an older record changed after it was brought is NOT told as already brought: it can come, as one more, under \"(older)\"",
          code == 0 and "can be brought" in ln and "not the same" in ln and "one more" in ln and "\"Again stories (older)\"" in ln
          and "\"Again carousel\": already brought" in out, (code, out[-700:]))
    code, out = run("bring", "--shoot", "Again")
    now = ours(again, "stories")
    newer = [r for f, r in now.items() if f not in first]
    check("...bring adds it beside the one brought before, which is byte for byte as it was; a third run brings nothing",
          code == 0 and len(now) == 2 and all(now[f] == first[f] for f in first) and len(newer) == 1 and newer[0]["state"]["slides"] == 2
          and newer[0]["name"] == "Again stories (older)" and newer[0]["brought_from"].get("sha") != next(iter(first.values()))["brought_from"].get("sha")
          and "Done: 0 brought." in run("bring", "--shoot", "Again")[1] and len(ours(again, "stories")) == 2, (code, list(now), out[-300:]))
    OLD3 = TMP / "an older folder on another drive"
    hers(AGAIN, "stories", "stories", "Second drive stories", [P(1, 2, 0, 0, 1080, 1920, 1)], slides=1, old=OLD3)
    shutil.copyfile(OLD / "designs" / AGAIN / "dagaincarous1.json", (OLD3 / "designs" / AGAIN).mkdir(parents=True) or OLD3 / "designs" / AGAIN / "dagaincarous1.json")
    old_list(AGAIN, names, old=OLD3)
    code, out = run("look", "--from", str(OLD3))
    check("another older folder: its stories.json holding something else can be brought; the design that is the very same one is already brought",
          code == 0 and "can be brought" in line_of(out, "\"Second drive stories\"") and "\"Again carousel\": already brought" in out, (code, out[-600:]))
    code, out = run("bring", "--from", str(OLD3))
    check("...and it comes, a third set beside the two", code == 0 and len(ours(again, "stories")) == 3 and len(ours(again)) == 1
          and any(r["name"] == "Second drive stories" for r in ours(again, "stories").values()), (code, out[-300:]))

    # --- HER list of photos, there but cut short: never "there is no list" ---
    HERLIST = "2026-03-04 Herlist"
    herlist = make_kit(HERLIST, ["Z.jpg", "a.jpg", "b.jpg"], sheet=plain(["Z.jpg", "a.jpg", "b.jpg"]))
    cutlist = OLD / "cache" / "photos" / hashlib.sha1(HERLIST.encode("utf-8")).hexdigest()[:12] / "photos.json"
    cutlist.parent.mkdir(parents=True)
    cutlist.write_text('[{"n": 1, "file": "b.jpg"}, {"n": 2, "file": "a.j', encoding="utf-8")     # her 1 is b.jpg; name order would say Z.jpg
    hers(HERLIST, "carousel", "dherlist00001", "her list cut", [P(1, 1, 0, 0, 1080, 1350, 1)], slides=1)
    code, out = run("look", "--shoot", "Herlist")
    check("her list cut short: \"is there but can't be read\", and the name-order question is NOT offered",
          "is there but can't be read as a list of photos" in out and "did you ever add photos" not in out and "isn't there" not in out, out[-600:])
    code, out = run("bring", "--shoot", "Herlist", "--photos-unchanged", "--names-confirmed")
    check("...and --photos-unchanged --names-confirmed brings nothing by name order past it", code == 1 and not ours(herlist)
          and "is there but can't be read as a list of photos" in out, (code, list(ours(herlist)), out[-400:]))

    # --- a record with no usable name: nothing our own page can't open is ever written ---
    NONAME = "2026-03-05 Noname"
    names = ["n1.jpg", "n2.jpg"]
    noname = make_kit(NONAME, names, sheet=plain(names))
    old_list(NONAME, names)
    long_id = "x" * 95
    hers(NONAME, "carousel", long_id, None, [P(1, 1, 0, 0, 1080, 1350, 1)], slides=1, updated=1794000300.0)
    hers(NONAME, "carousel", "dnonamegood01", "Noname good", [P(1, 2, 0, 0, 1080, 1350, 1)], slides=1, updated=1794000200.0)
    code, out = run("bring", "--shoot", "Noname")
    lst = design.list_designs(noname)
    check("an older record with no name and a file name too long for one: brought under a name the designer keeps, and our page reads it",
          code == 0 and len(lst) == 2 == design.count_designs(noname) and sorted(d["name"] for d in lst) == ["Noname good", "x" * design.NAME_MAX]
          and "read back" not in out, (code, [d["name"] for d in lst], design.count_designs(noname), out[-400:]))
    hers(NONAME, "carousel", "dnonamelater1", "Noname later", [P(1, 1, 0, 0, 1080, 1350, 1)], slides=1)
    code, out = run("bring", "--shoot", "Noname")
    check("...and the shoot is not jammed: a later older design still comes", code == 0 and len(design.list_designs(noname)) == 3, (code, out[-400:]))
    hers(NONAME, "carousel", "dnonamewrite1", "Noname write", [P(1, 1, 0, 0, 1080, 1350, 1)], slides=1)
    s = BD.Shoot(OLD, NONAME, BD.old_shoots(OLD)[NONAME], A, True)
    s.plan()
    p = next(x for x in s.plans["carousel"] if x["her_id"] == "dnonamewrite1")
    p["as"] = "y" * 95                                           # a name our reader refuses, however it got here
    listing = sorted(os.listdir(noname / ".kit" / "designs"))
    wrote = s._write(p, arrange.sheet_rows(noname), arrange.sheet_stamp(noname))
    check("a record our own reader would refuse is never written (checked before the file exists)",
          wrote is False and sorted(os.listdir(noname / ".kit" / "designs")) == listing, (wrote, sorted(os.listdir(noname / ".kit" / "designs"))))
    bad_id = "dunreadable0001"
    (noname / ".kit" / "designs" / f"{bad_id}.json").write_text('{"id": "dunreadable0001", "name": "cut sh', encoding="utf-8")
    note_path = noname / ".kit" / "brought-older-designs.json"
    note_keep = note_path.read_text(encoding="utf-8")
    note = read(note_path)
    note["items"]["carousel/dnonamewrite1.json"] = {"id": bad_id, "name": "Noname write", "kind": "carousel", "state": "brought", "when": "2026-11-30T10:00:00"}
    write(note_path, note)
    code, out = run("look", "--shoot", "Noname")
    ln = line_of(out, "\"Noname write\"")
    check("a note that points at a file of ours that can't be read is never told as \"already brought\"",
          "already brought" not in ln and "can't be read right now" in ln, ln or out[-400:])
    (noname / ".kit" / "designs" / f"{bad_id}.json").unlink()   # the test's own files
    note_path.write_text(note_keep, encoding="utf-8")

    # --- look changes nothing: the Studio File and a content folder's name included ---
    TMP2 = TMP / "second computer"
    STUDIO2, HOME2 = TMP2 / "studio", TMP2 / "The Assistant"
    LOOKY = "2026-03-06 Looky"
    k2 = HOME2 / "Your content" / LOOKY
    for d in (".kit", "Photos"):
        (k2 / d).mkdir(parents=True)
    jpeg(k2 / "Photos" / "l1.jpg")
    write(k2 / ".kit" / "kit.json", {"name": "Looky", "folder": LOOKY})
    write(k2 / ".kit" / "sheet.json", {"folder": str(k2 / "Photos"), "photos": [{"n": 1, "file": str(k2 / "Photos" / "l1.jpg"), "w": 1200, "h": 1800, "way": "tall"}]})
    write(STUDIO2 / "studio.json", {"posts": {"home": str(HOME2)}, "naming": {"folder_pattern": "{date} {shoot}", "date_format": "%Y-%m-%d", "photos": "shoot"}})
    write(HOME2 / ".studio" / "designs" / LOOKY / "dlooky0000001.json", {"id": "dlooky0000001", "name": "Looky one", "updated": 1794000000.0,
                                                                        "state": {"slides": 1, "bg": "#ffffff", "blocks": [T(1, "words", 80, 80, 1)]}})
    b2 = tree(TMP2)
    code, out = run("look", env={"STUDIO_HOME": str(STUDIO2)})
    check("look with a Studio File whose naming is a version behind, and a content folder under its earlier name: not one byte changes, and no name",
          code in (0, 1) and "Looking only: nothing is changed" in out and not changed(b2, tree(TMP2)) and os.listdir(HOME2) and "Your content" in os.listdir(HOME2)
          and sorted(os.listdir(STUDIO2)) == ["studio.json"], (code, changed(b2, tree(TMP2)), os.listdir(HOME2), os.listdir(STUDIO2), out[-300:]))

    # --- one yes to the photo names is for ONE shoot ---
    yes = {}
    for tag in ("YesA", "YesB"):
        nm = f"2026-03-07 {tag}"
        names = [f"IMG_{i:04d}.jpg" for i in (1, 2, 3)]
        yes[tag] = make_kit(nm, names, sheet=plain(names))
        hers(nm, "carousel", "dyesphoto0001", f"{tag} photos", [P(1, 2, 0, 0, 1080, 1350, 1)], slides=1)
    mine = {t: tree(k) for t, k in yes.items()}
    code, out = run("bring", "--shoot", "Yes", "--photos-unchanged", "--names-confirmed")
    check("--names-confirmed over two shoots that would both lean on name order: STOP, exit 2, both named, nothing changed",
          code == 2 and out.startswith("STOP:") and "ONE shoot" in out and "YesA" in out and "YesB" in out
          and not any(changed(mine[t], tree(k)) for t, k in yes.items()), (code, out[-500:]))
    code, out = run("bring", "--shoot", "YesA", "--photos-unchanged", "--names-confirmed")
    check("...and one shoot by itself comes; the other, whose names nobody heard, does not", code == 0 and len(brought(yes["YesA"])) == 1 and not ours(yes["YesB"]), (code, out[-300:]))

    # ================= the instructions =================
    skill = ROOT / "plugins" / "the-engine" / "skills" / "studio-manager"
    part = (skill / "parts" / "bring-older.md").read_text(encoding="utf-8")   # (Dec 3: bringing old work over has a part of its own)
    core = (skill / "SKILL.md").read_text(encoding="utf-8")
    where = (skill / "parts" / "where-things-live.md").read_text(encoding="utf-8")
    sec = part.split("## \"Bring my old stories and carousels over\"", 1)[1].split("\n## ", 1)[0] if "## \"Bring my old stories and carousels over\"" in part else ""
    check("the part: its own section beside the reels', look first, read it back, bring only on their yes",
          "bring_older_designs.py look" in sec and "bring_older_designs.py bring" in sec and sec.index("bring_older_designs.py look") < sec.index("bring_older_designs.py bring")
          and "Only on their yes" in sec and "It changes nothing" in sec and part.index("## \"Bring my old reels over\"") < part.index("## \"Bring my old stories and carousels over\""), sec[:300])
    check("the part says what it promises and what it doesn't: by file name, beside theirs, an empty frame, not saved yet, never --names-confirmed on its own",
          all(w in sec for w in ("file name", "(older)", "empty", "not saved yet", "--names-confirmed", "Save slides", "template")), sec)
    row = next((ln for ln in core.splitlines() if "bring_older_designs.py" in ln), "")
    check("the core's table has a row for it that points at the part", "bring my old stories and carousels over" in row and "parts/bring-older.md" in row and row.startswith("|"), row)
    check("the part: one yes is one shoot, a cut list (hers, ours) is said as it is, and a changed one comes as one more",
          all(w in sec for w in ("One yes is for one shoot", "is there but can't be read\":", "numbered list of photos here is there but can't be read", "one more")), sec[-900:])
    check("where-things-live names the note and the mark", "brought-older-designs.json" in where and "brought-older-templates.json" in where and "bring_older_designs.py" in where, "")
    for name, text in (("the part", sec), ("the row", row)):
        low = text.lower()
        check(f"{name} never says \"your assistant\" or Claude", "your assistant" not in low and "claude" not in low, "")
finally:
    shutil.rmtree(TMP, ignore_errors=True)

print(f"\n{len(PASSED)} passed, {len(FAILED)} failed")
sys.exit(1 if FAILED else 0)
