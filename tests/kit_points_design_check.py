#!/usr/bin/env python3
"""Both designers on a post kit that POINTS at its photos where they are (kit_points.py).   # ours (kit points)

    lockf -k /private/tmp/hf-chrome.lock python3 tests/guard.py 3000 python3 tests/kit_points_design_check.py [--port 9944] [--work <a folder to keep>] [--no-chrome]

A pretend post kit made by the + New post kit box from a folder of photos on a pretend drive ("G PAPA",
STUDIO_DRIVES_FOR_TESTS), beside an older kit that holds copies; a scratch STUDIO_HOME, a page server on a scratch
port, all under /private/tmp. Never the real ~/.studio, /Volumes or ports 8790-8799; no window is ever shown.

  * the drive in, pulled, and back: the designers open, keep every photo and every frame, save the design itself, and
    say "exported again" about nothing; the chat's commands (open, note, fill) go on and name the drive;
  * the gate before a slide is drawn: only the photos on those slides, only when the copy they are drawn from isn't
    kept; another website and a made-up ask are refused;
  * the last step: slides already drawn go in with the drive out; a photo saved again, or a record that can't be read,
    stops it and nothing is written; Use the new versions makes it another edit, so old slides are refused;
  * a time that shifted, and a folder found again somewhere else, are the same photos;
  * photos added through the box join the end with the drive out; an older kit has none of this and is as it was;
  * with Chrome (hidden), carousel and stories: Save slides and Save just slide N stop before anything is drawn, with
    the drive's name beside the button; plugged in again the line goes and the press works; Find my photos and Use the
    new versions sit beside the line; + Add photos opens the box;
  * THE PHOTOS ARE BYTE FOR BYTE WHAT THEY WERE, and nothing was written beside them.

Every line says PASS, FAIL or SKIP; exit 1 only when something FAILED. Python 3.9, standard library only. A Mac.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPTS = Path(os.environ.get("KIT_POINTS_SCRIPTS_FOR_TESTS") or ROOT / "plugins" / "the-engine" / "skills" / "studio-manager" / "scripts")
sys.path.insert(0, str(HERE))
import chrome_drive  # noqa: E402
from chrome_drive import case, group  # noqa: E402
import new_kit_box_check as nb  # noqa: E402
import home_v28_check as v28  # noqa: E402
import kit_points_box_check as kb  # noqa: E402
from vault_core_check import tree  # noqa: E402

os.environ.pop("STUDIO_BOX_COPIES_FOR_TESTS", None)        # the POINTING road
for m in (nb, v28, kb):
    m.SCRIPTS = SCRIPTS
kb.BOX = SCRIPTS / "new_kit_box.py"
OLD = nb.A
PLUG = "on G PAPA. Plug it in to keep going."
SIZE = {"carousel": (1080, 1350), "stories": (1080, 1920)}
FOLDER = {"carousel": "Carousel", "stories": "Stories"}


def sh(*cmd):
    subprocess.run([str(x) for x in cmd], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def shoot(w, d):
    """Seven photos on the drive, each 3000 px on its long edge (so a full slide is drawn from the 2400 copy)."""
    src = d.at / "Exports" / "Rachel"
    src.mkdir(parents=True)
    got = [p for p in sorted((w.content / nb.B / "Photos").iterdir()) if p.suffix == ".jpg" and "small" not in p.name and "sideways" not in p.name]
    for i, p in enumerate(got[:7], 1):
        sh("sips", "-Z", "3000", p, "--out", src / f"rachel {i}.jpg")
    return src


def slide_jpeg(w, kind):
    f = w.work / f"slide-{kind}.jpg"
    if not f.exists():
        x, y = SIZE[kind]
        sh("sips", "-s", "format", "jpeg", "-z", y, x, w.content / OLD / "Photos" / "beach-001.jpg", "--out", f)
    return f.read_bytes()


def token():
    return "s" + hashlib.sha1(os.urandom(9)).hexdigest()[:14]


def cmd(w, *args):
    r = subprocess.run([sys.executable, str(SCRIPTS / "design.py"), *[str(a) for a in args]], env=w.env, capture_output=True, text=True, timeout=180)
    return r.returncode, r.stdout + r.stderr


def state(w, kit, kind="carousel", did=None):
    return w.get_json(f"/design-state?kit={quote(kit.name)}&kind={kind}" + (f"&design={did}" if did else ""))


def save(w, kit, s, kind="carousel", **more):
    d = s["design"]
    return nb.post(w, "/design", dict({"kit": kit.name, "kind": kind, "design": d["id"], "stamp": s["stamp"], "base": d["rev"], "page": "testpage12", "state": d["state"]}, **more))


def gate(w, kit, need, kind="carousel", **kw):
    return nb.post(w, "/design-photos", {"kit": kit.name, "kind": kind, "need": need}, **kw)


def drawn(s):
    v = {p["n"]: p["v"] for p in s["photos"]}
    return {"photos": {str(n): v[n] for n in sorted({b["n"] for b in s["design"]["state"]["blocks"] if b.get("n")})}, "fell": []}


def stage(w, kit, s, kind="carousel", tok=None):
    tok, n = tok or token(), s["design"]["state"]["slides"]
    for i in range(1, n + 1):
        code, j = nb.post(w, f"/design-slide?kit={quote(kit.name)}&kind={kind}&design={s['design']['id']}&set={tok}&i={i}&of={n}", None, raw=slide_jpeg(w, kind), ctype="image/jpeg")
        if code != 200:
            raise RuntimeError(f"slide {i} was not taken: {code} {j}")
    return tok


def commit(w, kit, s, tok, kind="carousel", dr=None, **more):
    return nb.post(w, "/design-commit", dict({"kit": kit.name, "kind": kind, "design": s["design"]["id"], "set": tok, "rev": s["design"]["rev"],
                                             "count": s["design"]["state"]["slides"], "drawn": dr or drawn(s)}, **more))


def folder(kit, kind="carousel"):
    return nb.names(kit / FOLDER[kind])


def frames(s):
    return [b.get("n") for b in s["design"]["state"]["blocks"] if b.get("type") != "text"]


def stories_with_photos(w, kit, nums):
    """The first set of stories, each photo filling its own (three photos in frames, so it is not plain by accident)."""
    s = state(w, kit, "stories")[1]
    st = {"slides": len(nums), "bg": "#ffffff", "blocks": [{"id": i + 1, "n": n, "x": i * 1080, "y": 0, "w": 1080, "h": 1920, "ox": .5, "oy": .5, "zoom": 1, "slot": i + 1}
                                                       for i, n in enumerate(nums)]}
    s["design"]["state"] = st
    save(w, kit, s, "stories")
    return state(w, kit, "stories")[1]


def full_slides(w, kit, nums):
    """The first carousel design with each photo filling its slide: drawn larger than the 1600 copy."""
    s = state(w, kit)[1]
    s["design"]["state"] = {"slides": len(nums), "bg": "#ffffff", "blocks": [{"id": i + 1, "n": n, "x": i * 1080, "y": 0, "w": 1080, "h": 1350, "ox": .5, "oy": .5, "zoom": 1, "slot": i + 1}
                                                                          for i, n in enumerate(nums)]}
    return save(w, kit, s)[0]


# ---------------------------------------------------------------- requests and commands

def check_open_away(w, d, kit):
    """The very first visit with the drive already out (the small copies were made by the box)."""
    d.unplug()
    for kind in ("carousel", "stories"):
        code, page = w.http("GET", f"/design.html?kit={quote(kit.name)}&kind={kind}")
        page = page.decode("utf-8", "replace")
        case(f"{kind}: the designer opens with the drive out, the strip above the title, the box that adds photos on the page, and no path",
             code == 200 and "id='kpStrip'" in page and page.index("id='kpStrip'") < page.index("<header class='head'>") and "open_new_kit_box" in page and str(w.work) not in page, code)
        code, s = state(w, kit, kind)
        case(f"{kind}: ... all seven photos, every one with its small copy and none 'can't be read'; how the kit stands comes along, with the drive's name and no path",
             code == 200 and len(s["photos"]) == 7 and all(p["have"] and not p["missing"] and p["v"] for p in s["photos"]) and s["pts"]["state"] == "away"
             and PLUG in s["pts"]["words"] and str(w.work) not in json.dumps(s), (code, s and s.get("pts")))
    s = state(w, kit)[1]
    case("the shoot's first design is made with the drive out, with photos on its slides", len([n for n in frames(s) if n]) >= 5, frames(s))
    d.replug()
    kb.wait_pts(w, kit.name, lambda p: p["state"] == "ok")      # (how a kit stands is kept for 3 s)
    s2 = state(w, kit)[1]
    case("the drive back: the same design, the same photos, and every photo's mark is the one it had (so nothing is 'exported again')",
         s2["design"]["state"] == s["design"]["state"] and s2["design"]["rev"] == s["design"]["rev"] and [p["v"] for p in s2["photos"]] == [p["v"] for p in s["photos"]]
         and s2["stamp"] == s["stamp"] and s2["pts"]["words"] == "", s2["pts"])


def check_commands(w, d, kit):
    d.unplug()
    for kind in ("carousel", "stories"):
        code, out = cmd(w, "open", kit.name, "--kind", kind)
        case(f"design.py open ({kind}) with the drive out: it opens, says where the photos are by the drive's name, and never that they couldn't be read",
             code == 0 and PLUG in out and "couldn't be read" not in out and "/design.html?" in out and str(w.work) not in out, (code, out[-500:]))
    code, out = cmd(w, "note", kit.name)
    case("design.py note: the frames and all 7 photos, as ever", code == 0 and "PHOTOS: 7 in this shoot" in out, (code, out[-300:]))
    code, out = cmd(w, "fill", kit.name, "--kind", "stories", "--photos", "2,4,6")
    s = state(w, kit, "stories")[1]
    case("design.py fill puts a pick in with the drive out", code == 0 and {2, 4, 6} <= set(frames(s)), (code, out[-300:], frames(s)))
    d.replug()
    rec = kit / ".kit" / "kit-points.json"
    sheet = kit / ".kit" / "sheet.json"
    keep, b = sheet.read_bytes(), rec.stat().st_mode
    sheet.unlink()
    rec.chmod(0)
    code, out = cmd(w, "note", kit.name)
    rec.chmod(b)
    sheet.write_bytes(keep)
    case("a kit whose record can't be read right now says that, not 'are they where the kit says they are?'", code == 1 and "can't read this post kit's record" in out and "where the kit says" not in out, (code, out[-300:]))


def check_gate(w, d, kit, old):
    code, g = gate(w, kit, {"1": [2400], "2": [1600]})
    case("the gate, the drive in: ok, nothing to say", code == 200 and g["gate"]["ok"] and not g["gate"]["words"], g)
    d.unplug()
    before = tree(kit)
    code, g = gate(w, kit, {"1": [2400], "2": [1600]})
    case("the drive out and a slide that needs the 2400 copy of photo 1: not ok, the drive's name, no path; no big button for a drive that is only out",
         code == 200 and not g["gate"]["ok"] and PLUG in g["gate"]["words"] and g["gate"]["find"] == "" and g["gate"]["accept"] == "" and str(w.work) not in json.dumps(g), g)
    case("... a slide drawn from copies the kit already keeps needs no drive", gate(w, kit, {"1": [1600], "2": [520]})[1]["gate"]["ok"])
    case("... and one photo that is large on one slide and small on another is asked about at both sizes", not gate(w, kit, {"1": [520, 2400]})[1]["gate"]["ok"]
         and not gate(w, kit, {"3": [520], "1": [2400, 520]})[1]["gate"]["ok"])
    case("... asking writes nothing in the kit", tree(kit) == before)
    bad = [gate(w, kit, x)[0] for x in ({"a": [520]}, {"1": []}, {"1": [999]}, {"1": "2400"}, [1], "1", {"1": [True]})]
    case("a made-up ask is refused", bad == [400] * 7, bad)
    case("another website is refused", gate(w, kit, {"1": [2400]}, headers={"Origin": "http://evil.example"})[0] == 403)
    case("an older kit is never in the way", gate(w, old, {"1": [2400]})[1]["gate"]["ok"])
    d.replug()
    gate(w, kit, {"1": [2400]})         # (the press's own first step: it looks at the drives afresh, so the photo can be drawn at once)
    code = w.http("GET", f"/kit-photo?kit={quote(kit.name)}&n=1&size=x")[0]
    d.unplug()
    case("once photo 1's 2400 copy has been made, its slide needs no drive either", code == 200 and gate(w, kit, {"1": [2400]})[1]["gate"]["ok"], code)
    aside = [(f, f.with_name("aside-" + f.name)) for f in (kit / ".kit" / "previews").glob("0001-1600-*")]
    for f, x in aside:
        f.rename(x)
    ok = gate(w, kit, {"1": [1600, 2400]})[1]["gate"]["ok"]
    for f, x in aside:
        x.rename(f)
    case("... but a slide that also needs a smaller copy that isn't kept does need it", aside and not ok)
    d.replug()


def check_commit(w, d, kit, kind):
    s = state(w, kit, kind)[1]
    tok = stage(w, kit, s, kind)
    d.unplug()
    code, r = save(w, kit, s, kind)
    case(f"{kind}: the design itself is saved with the drive out, and the Assistant's marks are the page's own", code == 200 and r["ok"] and r["marks"] == drawn(s)["photos"], r)
    code, r = commit(w, kit, s, tok, kind)
    n = s["design"]["state"]["slides"]
    case(f"{kind}: slides that were drawn before the drive was pulled still go in (never 'exported again')", code == 200 and r["ok"] and len(folder(kit, kind)) == n, (code, r))
    code, r = commit(w, kit, s, stage(w, kit, s, kind), kind)
    case(f"{kind}: pressed again with the drive out: already saved, nothing new", code == 200 and r.get("already") and len(folder(kit, kind)) == n, (code, r))
    d.replug()
    code, r = commit(w, kit, s, stage(w, kit, s, kind), kind)
    case(f"{kind}: ... and with the drive back: still the same set", code == 200 and r.get("already") and len(folder(kit, kind)) == n, (code, r))


def check_changed(w, d, kit, src):
    """A photo saved again; a time that shifted; the folder moved."""
    s = state(w, kit)[1]
    n = next(x for x in frames(s) if x)
    f = Path(kb.by_n(kit)[n]["place"])
    was, st0 = f.read_bytes(), f.stat()
    # the same photo at another time (a drive that keeps times its own way)
    os.utime(f, (st0.st_mtime + 3600, st0.st_mtime + 3600))
    s1 = state(w, kit)[1]
    case("a file whose time alone moved is the same photo: the same mark, and the saved set is still the one saved",
         [p["v"] for p in s1["photos"]] == [p["v"] for p in s["photos"]] and s1["design"]["set"]["same"], s1["design"]["set"])
    os.utime(f, (st0.st_mtime, st0.st_mtime))
    # saved again
    f.write_bytes(was + b"\nsaved again")
    kb.wait_pts(w, kit.name, lambda p: p["state"] == "changed")
    g = gate(w, kit, {str(n): [520]})[1]["gate"]
    case("a photo saved again: the gate stops whatever copies are kept, and both buttons belong beside the line",
         not g["ok"] and "saved again" in g["words"] and g["find"] == "Find my photos" and g["accept"] == "Use the new versions", g)
    files, kj, jn = folder(kit), kb.raw(kit / ".kit" / "kit.json"), nb.names(kit / ".kit" / "designs" / "sets")
    tok = stage(w, kit, s)
    code, r = commit(w, kit, s, tok)
    case("... the last step refuses slides drawn of it, in the same words (not 'exported again', which a Reload would not cure)",
         code == 409 and r["why"] == "points" and "saved again" in r["words"], (code, r))
    code, r = commit(w, kit, s, tok, one=1)
    case("... so does Save just slide 1", code == 409 and r["why"] == "points", (code, r))
    code, out = cmd(w, "commit", kit, "--design", s["design"]["id"], "--set", tok, "--rev", s["design"]["rev"])
    case("... and the command behind it", code != 0 and "saved again" in out, (code, out[-300:]))
    case("... nothing was added to the folder, written down, or changed in the kit's record", folder(kit) == files and kb.raw(kit / ".kit" / "kit.json") == kj
         and nb.names(kit / ".kit" / "designs" / "sets") == jn)
    nb.post(w, "/box-open", {"what": "accept", "kit": kit.name})
    s2 = state(w, kit)[1]
    v = lambda x: {p["n"]: p["v"] for p in x["photos"]}  # noqa: E731
    case("Use the new versions: that one photo has another mark, no other has, and every frame keeps its photo", v(s2)[n] != v(s)[n]
         and all(v(s2)[k] == v(s)[k] for k in v(s) if k != n) and frames(s2) == frames(s) and not s2["design"]["dropped"], (v(s)[n], v(s2)[n]))
    code, r = commit(w, kit, s2, tok, dr=drawn(s))
    case("... slides drawn of the version before are refused now as 'exported again'", code == 409 and r["why"] == "photos", (code, r))
    code, r = commit(w, kit, s2, stage(w, kit, s2))
    case("... and slides of the new one make a new set beside the old", code == 200 and not r.get("already") and len(folder(kit)) == 2 * len(files), (code, r))
    # the record can't be read for a moment
    rec = kit / ".kit" / "kit-points.json"
    mode = rec.stat().st_mode
    tok = stage(w, kit, s2)
    rec.chmod(0)
    time.sleep(3.2)                     # (how the kit stands is kept for 3 s)
    sx = state(w, kit)[1]
    look = nb.post(w, "/design-photos", {"kit": kit.name, "kind": "carousel"})
    code, r = commit(w, kit, s2, tok)
    rec.chmod(mode)
    case("a record that can't be read: the page's own look for new photos answers the same list, nothing gone", look[0] == 200 and look[1]["kept"] and look[1]["stamp"] == s2["stamp"] and not look[1]["relisted"], look)
    case("a record that can't be read: the page keeps all 7 photos and every frame, and the last step stops with that, not with 'exported again'",
         len(sx["photos"]) == 7 and frames(sx) == frames(s2) and code == 409 and r["why"] == "points" and "can't read this post kit's record" in r["words"], (code, r))
    f.write_bytes(was)
    os.utime(f, (st0.st_mtime, st0.st_mtime))
    nb.post(w, "/box-open", {"what": "accept", "kit": kit.name})
    # the folder moved, and found
    s3 = state(w, kit)[1]
    moved = src.parent / "Rachel finals"
    src.rename(moved)
    kb.wait_pts(w, kit.name, lambda p: p["state"] == "gone")
    s4 = state(w, kit)[1]
    g = gate(w, kit, {"2": [2400]})[1]["gate"]
    case("the folder renamed: the page is as it was, and the gate offers Find my photos", v(s4) == v(s3) and frames(s4) == frames(s3) and not g["ok"] and g["find"] and not g["accept"], g)
    r = subprocess.run([sys.executable, str(SCRIPTS / "kit_points.py"), "find", str(kit), str(moved)], env=w.env, capture_output=True, text=True)
    s5 = state(w, kit)[1]
    case("... found in its new place: the same photos, the same marks, nothing to reload", r.returncode == 0 and v(s5) == v(s3) and s5["stamp"] == s3["stamp"] and gate(w, kit, {"2": [2400]})[1]["gate"]["ok"],
         r.stdout + r.stderr)
    moved.rename(src)
    subprocess.run([sys.executable, str(SCRIPTS / "kit_points.py"), "find", str(kit), str(src)], env=w.env, capture_output=True, text=True)


def check_added(w, d, kit, src):
    """Photos that join through the box while a designer is open; and the page's own look with the drive out."""
    s = state(w, kit)[1]
    d.unplug()
    code, r = nb.post(w, "/design-photos", {"kit": kit.name, "kind": "carousel"})
    case("the page's look for new photos, the drive out: nothing joined, nothing gone, the same list", code == 200 and r["added"] == 0 and r["kept"] is True and not r["relisted"]
         and r["stamp"] == s["stamp"], r)
    d.replug()
    (src / "Not chosen.jpg").write_bytes((src / "rachel 2.jpg").read_bytes() + b"\nx")
    code, r = nb.post(w, "/design-photos", {"kit": kit.name, "kind": "carousel"})
    case("... a photo that turned up in their folder is never brought in by a look", r["added"] == 0 and not r["relisted"], r)
    (src / "Not chosen.jpg").unlink()
    more = w.work / "More"
    more.mkdir()
    for i in (1, 2):
        (more / f"more {i}.jpg").write_bytes((src / f"rachel {i}.jpg").read_bytes() + b"\nmore %d" % i)
    nb.make(w, mode="add", kit=kit.name, folder=str(more))
    code, r = nb.post(w, "/design-photos", {"kit": kit.name, "kind": "carousel"})
    s2 = state(w, kit)[1]
    case("two photos added through the box: the open page is told a longer list, every number kept, 8 and 9 at the end, no frame changed",
         s2["stamp"] != s["stamp"] and r["kept"] and [p["n"] for p in s2["photos"]] == list(range(1, 10)) and frames(s2) == frames(s) and s2["design"]["rev"] == s["design"]["rev"], r)


def check_older(w, old):
    code, page = w.http("GET", f"/design.html?kit={quote(old.name)}")
    page = page.decode("utf-8", "replace")
    s = state(w, old)[1]
    case("an older kit's designer has no strip and no box, and its state says nothing of where photos are", code == 200 and "id='kpStrip'" not in page and "nkbPop" not in page and "pts" not in s, code)
    n = next(x for x in frames(s) if x)
    f = old / "Photos" / next(Path(x["file"]).name for x in kb.rows(old) if x["n"] == n)
    was, st0 = f.read_bytes(), f.stat()
    tok = stage(w, old, s)
    f.write_bytes(was + b"\nagain")
    code, r = commit(w, old, s, tok)
    case("... and a photo exported again there is still said so, with Reload", code == 409 and r["why"] == "photos", (code, r))
    f.write_bytes(was)
    os.utime(f, (st0.st_atime, st0.st_mtime))


# ---------------------------------------------------------------- the pages in a hidden Chrome

LINE = "document.getElementById('save-line').textContent"
SEEN = "(q => { const e = document.querySelector(q); if (!e || e.hidden) return false; const r = e.getBoundingClientRect(); return r.width > 0 && r.top >= 0 && r.bottom <= innerHeight && r.right <= innerWidth; })"
READY = "!!(window.Designer && Designer.S && Designer.st) && !document.getElementById('save-slides').disabled"


def opened(c, w, kit, kind):
    c.open(w.url(f"/design.html?kit={quote(kit.name)}&kind={kind}"))
    c.wait_for(READY, 30)


def said(c, words, seconds=40):
    c.wait_for("new RegExp(%s).test(%s)" % (json.dumps(words), LINE), seconds, tell=LINE)
    return c.js(LINE)


def answers(c):
    """The two in-page questions are answered Save anyway, so a layout with a hole never holds the test."""
    c.js("window.putOnCalendar = null; 1")          # "Put it on your calendar?" is ideas_v38_check's and v39's, never asked here
    c.js("setInterval(() => { const y = document.getElementById('save-yes'); if (!y.hidden) y.click(); }, 200); 1")


def clear_big(kit):
    for f in (kit / ".kit" / "previews").glob("*-2400-*.jpg"):
        f.unlink()                      # the test's own scratch copies, so a slide needs the photo itself again


def check_browser_small(c, w, d, kit):
    """The shoot's first design holds photos in frames: every one is drawn from a copy the kit already keeps."""
    clear_big(kit)
    opened(c, w, kit, "carousel")
    answers(c)
    n0 = folder(kit)
    d.unplug()
    c.wait_for("!document.getElementById('kpStrip').hidden", 25)
    c.js("Designer.setState(s => Object.assign({}, s, {bg: '#faf7f0'}))")
    c.click("#save-slides")
    c.wait_for("/^Saved /.test(" + LINE + ")", 90, tell=LINE)
    case("slides whose photos are drawn small enough for the copies the kit keeps are saved with the drive out: it isn't needed, so it isn't asked for", len(folder(kit)) > len(n0))
    d.replug()
    kb.wait_pts(w, kit.name, lambda p: p["state"] == "ok")


def check_browser(c, w, d, kit, kind):
    clear_big(kit)
    opened(c, w, kit, kind)
    one = "Story" if kind == "stories" else "Slide"
    _ = one
    n0, staged = folder(kit, kind), kit / ".kit"
    case(f"{kind}: the drive in: nothing said at the top, every tile has its picture", c.js("document.getElementById('kpStrip').hidden")
         and c.js("Designer.S.photos.every(p => p.have && !p.missing)"))
    d.unplug()
    c.wait_for("!document.getElementById('kpStrip').hidden", 25)
    case(f"{kind}: the drive pulled: the strip names it, the page's own 'is the drive plugged in?' stays away, the photos stay on the slides and in the tray",
         PLUG in c.js("document.getElementById('kpStrip').innerText") and c.js("document.getElementById('l-missing').hidden") and c.js("Designer.st.blocks.every(b => b.type === 'text' || b.n)")
         and c.js("[...document.querySelectorAll('#thumbs img')].length") >= 7)
    # a change to the design is still saved
    c.js("Designer.setState(s => Object.assign({}, s, {bg: '#f4efe6'}))")
    c.wait_for("Designer.save.idle()", 15)
    case(f"{kind}: a change to the design is saved with the drive out", state(w, kit, kind)[1]["design"]["state"]["bg"] == "#f4efe6" and c.js("document.getElementById('d-status').textContent") == "Saved")
    before = tree(staged)
    c.js("window.__sent = []; (f => { window.fetch = function(u, o){ __sent.push(String(u).split('?')[0]); return f.apply(this, arguments); }; })(window.fetch); 1")
    c.click("#save-slides")
    words = said(c, "Plug it in")
    case(f"{kind}: Save {'stories' if kind == 'stories' else 'slides'}, the drive out: where the photos are, right beside the button", PLUG in words and c.js(SEEN + "('#save-line')") and "/private" not in words, words)
    sent = c.js("__sent")
    after = tree(staged)
    case(f"{kind}: ... said BEFORE anything was drawn: no slide sent, no last step asked for, nothing new in the folder or the kit", "/design-slide" not in sent and "/design-commit" not in sent
         and folder(kit, kind) == n0 and {k for k in after if k not in before and "preview" not in k} == set(), (sent, [k for k in after if k not in before]))
    case(f"{kind}: ... no big button for a drive that is only out; the Save buttons work again", c.js("!document.getElementById('save-gate') || document.getElementById('save-gate').hidden")
         and not c.js("document.getElementById('save-slides').disabled || document.getElementById('save-one').disabled"))
    c.js("Designer.saveOne(0); 1")
    words = said(c, "Plug it in")
    case(f"{kind}: Save just one is stopped the same way", PLUG in words and "Stopped" not in words and "/design-slide" not in c.js("__sent"), words)
    c.screenshot(f"away-{kind}.png")
    d.replug()
    c.wait_for(LINE + " === ''", 25)
    case(f"{kind}: plugged in again: the line beside the button goes by itself, and the strip", c.js("document.getElementById('kpStrip').hidden"))
    answers(c)
    c.click("#save-slides")
    c.wait_for("/^Saved /.test(" + LINE + ")", 90, tell=LINE)
    n1 = folder(kit, kind)
    case(f"{kind}: the same press works now: a new set in the folder", len(n1) > len(n0), (n0, n1, c.js(LINE)))
    d.unplug()
    c.wait_for("!document.getElementById('kpStrip').hidden", 25)
    c.click("#save-slides")
    words = said(c, "Already saved")
    case(f"{kind}: pulled again with nothing changed: 'Already saved', since nothing is needed for that", folder(kit, kind) == n1, words)
    d.replug()
    c.wait_for("document.getElementById('kpStrip').hidden", 25)
    case(f"{kind}: no page error on the way", not c.page_errors(), c.page_errors())


def check_browser_changed(c, w, d, kit, src):
    opened(c, w, kit, "carousel")
    answers(c)
    n = c.js("Designer.st.blocks.find(b => b.n).n")
    f = Path(kb.by_n(kit)[n]["place"])
    was, st0 = f.read_bytes(), f.stat()
    f.write_bytes(was + b"\nsaved again")
    n0 = folder(kit)
    c.click("#save-slides")
    words = said(c, "saved again")
    case("a photo saved again while the page is open: Save slides says so, with Use the new versions and Find my photos right beside the line",
         c.js(SEEN + "('#gate-accept') && " + SEEN + "('#gate-find')") and c.js("document.getElementById('gate-accept').textContent") == "Use the new versions"
         and c.js("document.getElementById('gate-find').textContent") == "Find my photos" and folder(kit) == n0, words)
    case("... and the bar they are in stays a low one", c.js("document.getElementById('save-slides').closest('.sv-in').getBoundingClientRect().height") < 110)
    c.screenshot("changed.png")
    for x, y in ((800, 800), (390, 800)):
        kb.at_width(c, x, y)
        case(f"... the line and both buttons are on the screen at {x} wide", c.js(SEEN + "('#save-line') && " + SEEN + "('#gate-accept') && " + SEEN + "('#gate-find') && " + SEEN + "('#save-slides')"),
             c.js("['#save-line','#gate-accept','#gate-find','#save-slides'].map(q => { const r = document.querySelector(q).getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom].map(Math.round); })"))
        c.screenshot(f"changed-{x}.png")
    c.cdp("Emulation.clearDeviceMetricsOverride", {})
    v0 = c.js(f"Designer.by[{n}].v")
    c.click("#gate-accept")
    words = said(c, "Using the new version")
    case("Use the new versions: said there, the button goes, and the page has the new photo with no Reload", c.js("document.getElementById('save-gate').hidden") and c.js(f"Designer.by[{n}].v") != v0
         and not c.js("Designer.blocked"), words)
    c.click("#save-slides")
    c.wait_for("/^Saved /.test(" + LINE + ")", 90, tell=LINE)
    case("... and Save slides makes a new set from it, never 'exported again'", len(folder(kit)) > len(n0), c.js(LINE))
    f.write_bytes(was)
    os.utime(f, (st0.st_atime, st0.st_mtime))
    nb.post(w, "/box-open", {"what": "accept", "kit": kit.name})
    # the folder renamed: Find my photos from beside the button (the server's "chosen" folder is the new one)
    clear_big(kit)
    src.rename(src.parent / "Found here")
    opened(c, w, kit, "carousel")
    c.js("Designer.setState(s => Object.assign({}, s, {bg: '#ece7df'}))")
    c.click("#save-slides")
    words = said(c, "Find my photos")
    case("the folder renamed: the line says so, with Find my photos beside it and nothing else to press", c.js(SEEN + "('#gate-find')") and not c.js("!!document.getElementById('gate-accept')"), words)
    c.click("#gate-find")
    words = said(c, "Found ", 60)
    case("... pressed: what was found is said in the same place, by the folder's name, and the button goes", "Found here" in words and "/private" not in words and c.js("document.getElementById('save-gate').hidden"), words)
    (src.parent / "Found here").rename(src)
    subprocess.run([sys.executable, str(SCRIPTS / "kit_points.py"), "find", str(kit), str(src)], env=w.env, capture_output=True, text=True)
    case("no page error on the way", not c.page_errors(), c.page_errors())


def check_browser_add(c, w, kit, old):
    opened(c, w, kit, "carousel")
    case("+ Add photos says it opens a box, not a folder", "box" in c.js("document.getElementById('add-photos').title") and "Finder" not in c.js("document.getElementById('add-photos').title"))
    n = c.js("Designer.S.total")
    c.js("window.__asked = []; (f => { window.fetch = function(u, o){ __asked.push(String(u)); return f.apply(this, arguments); }; })(window.fetch); 1")
    c.click("#add-photos")
    c.wait_for("!!document.getElementById('nkbPop') && document.getElementById('nkbPop').classList.contains('on') && !document.getElementById('nkbPickFolder').disabled", 20)
    case("... and the press opens it, for this post kit; no folder is asked for", not c.js("__asked.some(u => u.indexOf('/open?') === 0)"), c.js("__asked"))
    c.click("#nkbPickFolder")
    c.wait_for("document.querySelectorAll('.nkb-th').length >= 1 && !document.getElementById('nkbGo').disabled", 30)
    c.click("#nkbGo")
    c.wait_for(f"Designer.S.total > {n}", 60, tell="document.getElementById('nkbPop').innerText")
    case("... what was chosen joins the end of the tray with no Reload, and nothing on the slides moves", not c.js("Designer.blocked") and c.js("document.querySelectorAll('#thumbs img').length") > n
         and c.js("location.pathname") == "/design.html", c.js("document.getElementById('add-photos-line').textContent"))
    opened(c, w, old, "carousel")
    case("an older kit's + Add photos is as it was", "Photos folder" in c.js("document.getElementById('add-photos').title") and c.js("Designer.points") is False and not c.js("!!window.open_new_kit_box"))
    case("no page error on the way", not c.page_errors(), c.page_errors())


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--port", type=int, default=9944)
    ap.add_argument("--work")
    ap.add_argument("--no-chrome", action="store_true")
    a = ap.parse_args()
    if sys.platform != "darwin":
        print("SKIP  this test's pretend kits are drawn with the Mac's own sips")
        return 0
    if any(p in chrome_drive.NEVER_PORTS or 8790 <= p <= 8799 for p in range(a.port, a.port + 10)):
        print("STOP: that port is never used by a test.")
        return 2
    base = Path(a.work) if a.work else Path(tempfile.mkdtemp(prefix="hf-kpdesign-", dir="/private/tmp"))
    work = (base / "w").resolve()
    work.mkdir(parents=True, exist_ok=True)
    w = v28.World(work, a.port)
    w.env.pop("STUDIO_BOX_COPIES_FOR_TESTS", None)
    drives = work / "drives.json"
    more = dict(STUDIO_NO_WINDOWS_FOR_TESTS="1", STUDIO_CARD_FOR_TESTS="none", PHOTO_WORDS_PRETEND="none", STUDIO_DRIVES_FOR_TESTS=str(drives),
                STUDIO_KIT_POINTS_NO_JOB_FOR_TESTS="1", STUDIO_IDEAS_POPUP_FOR_TESTS="off", FACES_PRETEND="none")
    w.env.update(more, HOME=str(work / "home"))
    w.env.pop("STUDIO_PICK_FILES_FOR_TESTS", None)
    (work / "home").mkdir(exist_ok=True)
    os.environ.update(more, STUDIO_HOME=str(w.home), STUDIO_TODAY=v28.TODAY)
    c = None
    try:
        w.build()
        w.previews(nb.A)
        d = kb.Drive(w)
        src = shoot(w, d)
        first = tree(src)
        nb.make(w, mode="kit", folder=str(src), name="Rachel Family")
        kit = next(p for p in sorted(w.content.iterdir()) if "Rachel" in p.name)
        old = w.content / OLD
        older_before = kb.raw(old / ".kit" / "kit.json"), kb.raw(old / ".kit" / "sheet.json")
        picked = d.at / "Exports" / "Found here"        # what the folder window "chooses", once there is one by that name
        w.start(STUDIO_PICK_FOLDER_FOR_TESTS=str(picked))
        group("the first visit, with the drive already out", check_open_away, w, d, kit)
        group("the chat's commands", check_commands, w, d, kit)
        group("the gate before a slide is drawn", check_gate, w, d, kit, old)
        stories_with_photos(w, kit, [2, 4, 6])
        for kind in ("carousel", "stories"):
            group(f"the last step ({kind})", check_commit, w, d, kit, kind)
        group("saved again, a shifted time, a record that can't be read, a folder moved", check_changed, w, d, kit, src)
        group("photos that join", check_added, w, d, kit, src)
        group("an older kit", check_older, w, old)
        if a.no_chrome or not chrome_drive.find_chrome():
            print("SKIP  the designers in a browser: " + ("not asked for" if a.no_chrome else "no Chrome on this computer"), flush=True)
        else:
            c = chrome_drive.Chrome(work=str(work), size=(1280, 900))
            c.__enter__()
            group("small frames, in a browser", check_browser_small, c, w, d, kit)
            full_slides(w, kit, [1, 3, 5])
            for kind in ("carousel", "stories"):
                group(f"the {kind} designer in a browser", check_browser, c, w, d, kit, kind)
            group("saved again and moved, in a browser", check_browser_changed, c, w, d, kit, src)
            same = tree(src) == first
            picked.mkdir()
            shutil.copy(str(src / "rachel 3.jpg"), str(picked / "one more.jpg"))
            with open(picked / "one more.jpg", "ab") as f:
                f.write(b"\nanother")
            group("+ Add photos in a browser", check_browser_add, c, w, kit, old)
            case("(between) their folder was as it was", same)
        case("THEIR PHOTOS ARE BYTE FOR BYTE WHAT THEY WERE, and nothing was written beside them", tree(src) == first)
        case("the older kit's record and list were not touched", (kb.raw(old / ".kit" / "kit.json"), kb.raw(old / ".kit" / "sheet.json")) == older_before
             or kb.raw(old / ".kit" / "sheet.json") == older_before[1])
    finally:
        if c is not None:
            c.__exit__(None, None, None)
        w.stop()
        chrome_drive.stop_all()
        if a.work:
            print("Kept: " + str(base))
        else:
            shutil.rmtree(str(base), ignore_errors=True)    # the test's own scratch folder
    return v28.summary()


if __name__ == "__main__":
    sys.exit(main())
