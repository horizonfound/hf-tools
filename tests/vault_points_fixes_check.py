#!/usr/bin/env python3
"""The vault's pointing, the review's fixes (Nicole's v35, section 4; vault_points.py, vault.py, reel.py, kit.py).

    python3 tests/vault_points_fixes_check.py [--work <a folder under /private/tmp>] [--scripts <folder>]

One check per finding of Lane V's review (version 12), each reproduced first on the code as it was. On pretend post
kits and a pretend drive it makes itself (tests/fake_kit.py under /private/tmp; a scratch STUDIO_HOME and HOME;
STUDIO_DRIVES_FOR_TESTS; a pretend CapCut folder; never the real ~/.studio, /Volumes, CapCut or a window):

  1. a pointed photo that CHANGED since it was added is never used by the chat's own makes: `reel.py make --kit
     <vault>` and `kit.py build` stop in plain words (vault.use first), and vault.with_files never hands back the
     changed original's place for a row the vault points at;
  2. using a pointed photo never costs a photo of the vault's OWN its number: a file of the vault's own that already
     holds the same bytes IS the copy (`shared`), and stays on the list; a cut-off `copying` note hides only the
     file whose bytes are the ones being copied, never a photo of their own put there under that name;
  3. a damaged vault-points.json with no version before STOPS relist, point and use in plain words, nothing is
     written and no pointed photo drops off the list; with a version before it still falls back to that;
  4. a photo the vault COPIED in an earlier version under a numbered name ("IMG_0001 (2).jpg") is found by its
     bytes and not pointed at a second time;
  5. `vault.py add <folder> --copy` after the vault points at that folder is refused, and copies nothing.

Every line says PASS, FAIL or SKIP; exit 1 only when something FAILED. Python 3.9, standard library only. A Mac
(the pretend photos are drawn with the Mac's own sips); anywhere else it says SKIP and exits 0.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import vault_core_check as core  # noqa: E402
import vault_points_check as vp  # noqa: E402

case, group, tree = core.case, core.group, core.tree
REEL_PY = ROOT / "plugins" / "the-engine" / "skills" / "assistant-make-a-reel" / "scripts" / "reel.py"


def skip(line):
    print("SKIP  " + line, flush=True)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def no_slides(v):
    """The Carousel folder holds no slide (it may exist, empty: the kit's own commands make the folder)."""
    try:
        return not [n for n in os.listdir(v / "Carousel") if not n.startswith(".")]
    except OSError:
        return True


def own_rows(s):
    """The vault's own rows: {number: (file name, the pointed id or None)}."""
    return {x["n"]: (Path(x["file"]).name, x.get("pt")) for x in s.rows() if x["kit"] == ""}


def mods():
    import vault
    import vault_points
    return vault, vault_points


def world(work, scripts, name):
    """A fresh pretend Assistant (two shoots and the vault) in its own folder, on a pretend Big Kahuna."""
    w = work / name
    if w.exists():
        shutil.rmtree(w)
    (w / "home").mkdir(parents=True)
    os.environ.update(STUDIO_HOME=str(w / "one" / "studio"), HOME=str(w / "home"), STUDIO_DRIVES_FOR_TESTS=str(w / "drives.json"),
                      STUDIO_CLOUD_FOR_TESTS=str(w / "cloud.json"), STUDIO_PICK_FOLDER_FOR_TESTS=str(w / "nothing picked"))
    s = vp.World(w, 9983, scripts)
    s.env = dict(os.environ)
    s.env.update(ASSISTANT_TEST_OPEN="front", ASSISTANT_TEST_CAPCUT="1")
    s.kahuna.mkdir(parents=True)
    s.write_cloud()
    s.fake(s.target, "Fake beach", 8)
    s.fake(s.target, "Other farm", 9)
    s.write_drives()
    code, out = s.cmd("vault.py", "ensure")
    if code != 0:
        raise RuntimeError("vault.py ensure: " + out[-300:])
    V, P = mods()
    P._CACHE.clear()
    P.forget_drives()
    V._REC.clear()
    return s


# ---------------------------------------------------------------- 1. a changed pointed photo and the chat's makes

def check_changed_never_used(s):
    group("1. a pointed photo that changed is never used by the chat's own makes (reel.py make, kit.py build)")
    V, P = mods()
    v = s.vault()
    (s.work / "home" / "Movies" / "CapCut" / "User Data" / "Projects" / "com.lveditor.draft").mkdir(parents=True, exist_ok=True)
    src = s.put(s.kahuna / "R", {"m1.jpg": s.pic("m1"), "m2.jpg": s.pic("m2"), "m3.jpg": s.pic("m3")})
    P.point(sorted(src.glob("*.jpg")), v)
    n1, n2, n3 = (s.n_pt(x) for x in ("m1.jpg", "m2.jpg", "m3.jpg"))
    (src / "m1.jpg").write_bytes(s.pic("m1 saved over since it was added, a different picture now"))
    i1, p1 = s.pt("m1.jpg")
    row1 = next(x for x in s.rows() if x["n"] == n1)
    case("(setting up) the saved-over original is 'changed', and the row's reader gets no file", P.where(v, dict(p1, id=i1))["state"] == "changed" and V.row_file(v, row1) is None)
    placed = {x["n"]: x["file"] for x in V.with_files(v, s.rows())}
    case("with_files never hands back the changed original's place for a pointed row: a place under the vault's hidden folder that is never there",
         placed[n1] != str(src / "m1.jpg") and str(src) not in placed[n1] and placed[n1].startswith(str(v / ".kit" / getattr(V, "UNUSABLE", "not-usable"))) and not Path(placed[n1]).exists()
         and placed[n2] == str(src / "m2.jpg"), (placed[n1], placed[n2]))
    own = s.own()
    r = subprocess.run([sys.executable, "-B", str(REEL_PY), "make", "--folder", str(v / "Photos"), "--shoot", "My vault", "--kit", str(v),
                        "--picks", f"{n1},{n2},{n3},1,2,3", "--song", "none", "--name", "fixes direct reel"], capture_output=True, text=True, env=s.env)
    out = r.stdout + r.stderr
    case("reel.py make --kit <vault> with a changed pointed photo: STOP (exit 2) with our 'changed' line, no reel made",
         r.returncode == 2 and "STOP: " + P.OUR_WORDS["changed"] in out and "Made " not in out and not (v / ".kit" / "reels" / "reel.json").exists(), (r.returncode, out[-400:]))
    case("... the changed original was never copied into the vault (the two that are fine were: the copies are the originals byte for byte)",
         "m1.jpg" not in set(s.own()) - set(own) and s.own().get("m2.jpg") == sha(src / "m2.jpg") and s.own().get("m3.jpg") == sha(src / "m3.jpg"), sorted(set(s.own()) - set(own)))
    r = subprocess.run([sys.executable, "-B", str(REEL_PY), "make", "--folder", str(v / "Photos"), "--shoot", "My vault", "--kit", str(v),
                        "--picks", f"{n2},{n3},1,2,3", "--song", "none", "--name", "fixes direct reel 2"], capture_output=True, text=True, env=s.env)
    try:
        paths = [x["path"] for x in json.loads((v / ".kit" / "reels" / "reel.json").read_text())["plan"]["photos"]]
    except (OSError, ValueError, KeyError):
        paths = []
    case("without the changed one the chat's reel is made, from the vault's own copies, never from the drive",
         r.returncode == 0 and paths and str(v / "Photos" / "m2.jpg") in paths and not any(str(s.kahuna) in x for x in paths), (r.returncode, paths))
    r = subprocess.run([sys.executable, "-B", str(REEL_PY), "make", "--folder", str(v / "Photos"), "--shoot", "My vault", "--kit", str(v),
                        "--picks", f"{n1},{n2}", "--song", "none", "--dry-run"], capture_output=True, text=True, env=s.env)
    case("a dry run copies nothing and asks the vault for nothing", "m1.jpg" not in s.own(), (r.returncode, (r.stdout + r.stderr)[-200:]))
    # kit.py build in the vault
    src2 = s.put(s.kahuna / "C", {"c1.jpg": s.pic("c1"), "c2.jpg": s.pic("c2")})
    P.point(sorted(src2.glob("*.jpg")), v)
    k1, k2 = s.n_pt("c1.jpg"), s.n_pt("c2.jpg")
    (src2 / "c1.jpg").write_bytes(s.pic("c1 saved over, another size"))
    own = s.own()
    code, out = s.cmd("kit.py", "picks", str(v), "--carousel", f"{k1},{k2},1")
    code, out = s.cmd("kit.py", "build", str(v))
    case("kit.py build in the vault with a changed pointed photo: STOP (exit 2) with our line, no slide made, the changed original never copied in",
         code == 2 and P.OUR_WORDS["changed"] in out and "Nothing was made." in out and no_slides(v) and "c1.jpg" not in s.own(), (code, out[-400:]))
    import kit as kit_mod
    res = kit_mod.rebuild_carousel(v, [k1, k2, 1])
    case("the carousel maker itself (the page's road too) says why: 'vault', with our line, and the Carousel folder is left as it was",
         res["state"] == "problem" and res.get("why") == "vault" and res.get("detail") == P.OUR_WORDS["changed"] and res.get("photos") == [k1] and no_slides(v), res)
    import arrange
    case("the page's line under the button is that line", arrange._job_line(res, 3) == ("problem", P.OUR_WORDS["changed"]))
    case("the chat's line names it too", P.OUR_WORDS["changed"] in kit_mod.carousel_trouble(res))
    code, out = s.cmd("kit.py", "picks", str(v), "--carousel", f"{k2},1")
    code, out = s.cmd("kit.py", "build", str(v))
    case("without the changed one kit.py build makes the slides, from the vault's own copy", code == 0 and "Carousel: 2 made." in out and s.own().get("c2.jpg") == sha(src2 / "c2.jpg"), (code, out[-300:]))
    s.unplug()
    r = subprocess.run([sys.executable, "-B", str(REEL_PY), "make", "--folder", str(v / "Photos"), "--shoot", "My vault", "--kit", str(v),
                        "--picks", f"{n2},{n3},1", "--song", "none", "--name", "fixes direct reel away"], capture_output=True, text=True, env=s.env)
    case("with the drive unplugged the chat's reel still works from the copies kept", r.returncode == 0 and 'Made "fixes direct reel away"' in r.stdout + r.stderr, (r.returncode, (r.stdout + r.stderr)[-300:]))
    s.plug(at="Kahuna remounted")


# ---------------------------------------------------------------- 2. a photo of the vault's own keeps its number

def check_own_number_kept(s):
    group("2. using a pointed photo never costs a photo of the vault's own its number")
    V, P = mods()
    v = s.vault()
    src = s.put(s.kahuna / "Trip", {"a.jpg": s.pic("a"), "b.jpg": s.pic("b")})
    P.point(sorted(src.glob("*.jpg")), v)
    na = s.n_pt("a.jpg")
    shutil.copy2(src / "a.jpg", v / "Photos" / "a.jpg")           # they dragged the same photo into the vault's Photos folder too
    V.relist(v, quick=True)
    rows = own_rows(s)
    n_own = next(n for n, (f, pt) in rows.items() if pt is None and f == "a.jpg")
    case("(setting up) the pointed a.jpg and their own a.jpg, the same bytes, are two rows with two numbers", na in rows and n_own != na, rows)
    own = s.own()
    rec_before = s.points()
    got = V.use(v, [na])
    ia, pa = s.pt("a.jpg")
    case("use: the file of the vault's own that holds the same bytes IS the copy: nothing written beside or over it, the record says copied and shared, the answer says shared (not copied)",
         got["ok"] and got["copied"] == [] and got.get("shared") == [ia] and pa.get("copied") == "a.jpg" and pa.get("shared") is True and s.own() == own, (got, pa))
    res = V.relist(v, quick=True)
    case("the photo of the vault's own keeps its number on the list (nothing gone)", n_own in own_rows(s) and own_rows(s)[n_own] == ("a.jpg", None) and res.get("gone") == [], (res, own_rows(s)))
    row = next(x for x in s.rows() if x["n"] == na)
    case("the pointed row reads from that file now, drive or no drive", V.row_file(v, row) == v / "Photos" / "a.jpg")
    case("copy_names hides nothing for a shared copy", "a.jpg" not in P.copy_names(v, "photo"))
    s.unplug()
    case("unplugged, the pointed photo can still be used (its copy is the shared file)", V.use(v, [na])["ok"])
    s.plug(at="Kahuna remounted")
    # a cut-off copying note, with a photo of THEIR OWN under that name meanwhile
    src3 = s.put(s.kahuna / "T", {"t3.jpg": s.pic("t3")})
    P.point([src3 / "t3.jpg"], v)
    n3 = s.n_pt("t3.jpg")
    (v / "Photos" / "t3.jpg").write_bytes(s.pic("their own other t3"))
    V.relist(v, quick=True)
    rows = own_rows(s)
    n_their = next(n for n, (f, pt) in rows.items() if pt is None and f == "t3.jpg")
    f = v / ".kit" / "vault-points.json"
    pts = json.loads(f.read_text())
    i3 = s.pt("t3.jpg")[0]
    pts["points"][i3]["copying"] = "t3.jpg"
    pts["points"][i3]["copying_sha"] = sha(src3 / "t3.jpg")
    f.write_text(json.dumps(pts))
    P._CACHE.clear()
    res = V.relist(v, quick=True)
    case("a cut-off 'copying: t3.jpg' note with THEIR t3.jpg under that name: their photo stays on the list (the bytes are not the ones being copied)",
         n_their in own_rows(s) and res.get("gone") == [], (res, own_rows(s)))
    got = V.use(v, [n3])
    p3 = s.pt("t3.jpg")[1]
    case("the next use copies under the next free name, never over theirs", got["ok"] and p3.get("copied") == "t3 (2).jpg" and sha(v / "Photos" / "t3 (2).jpg") == sha(src3 / "t3.jpg") and sha(v / "Photos" / "t3.jpg") == hashlib.sha256(s.pic("their own other t3")).hexdigest(), p3)
    res = V.relist(v, quick=True)
    case("... and the list keeps both numbers, the copy never a photo of their own", n_their in own_rows(s) and n3 in own_rows(s) and "t3 (2).jpg" not in {f for f, _ in own_rows(s).values()} and res.get("gone") == [] and res.get("added") == [], own_rows(s))
    # a cut-off copying note whose file IS ours (the copy made, the record not yet saying so): hidden, as before
    src4 = s.put(s.kahuna / "U", {"u4.jpg": s.pic("u4")})
    P.point([src4 / "u4.jpg"], v)
    n4 = s.n_pt("u4.jpg")
    env = dict(s.env, STUDIO_VAULT_USE_STOP_FOR_TESTS="after-copy")
    sheet = (v / ".kit" / "sheet.json").read_bytes()
    code, out = s.cmd("vault.py", "keep", "--photo", str(n4), env=env)
    p4 = s.pt("u4.jpg")[1]
    case("(a run cut off right after the copy) the name and the hash it must have were written down first", code == 9 and p4.get("copying") == "u4.jpg" and p4.get("copying_sha") == sha(src4 / "u4.jpg") and (v / "Photos" / "u4.jpg").is_file(), (code, p4))
    V.relist(v, quick=True)
    case("our own half-recorded copy is still never listed as a photo of the vault's own", (v / ".kit" / "sheet.json").read_bytes() == sheet)
    got = V.use(v, [n4])
    case("the next use finishes it under the same name", got["ok"] and s.pt("u4.jpg")[1].get("copied") == "u4.jpg" and "copying_sha" not in s.pt("u4.jpg")[1])


# ---------------------------------------------------------------- 3. a damaged record with nothing before it

def check_damaged_stops(s):
    group("3. a damaged record of what the vault points at, with no version before: a stop, never 'empty'")
    V, P = mods()
    v = s.vault()
    src = s.put(s.kahuna / "D", {"a.jpg": s.pic("da"), "b.jpg": s.pic("db")})
    P.point(sorted(src.glob("*.jpg")), v)
    na, nb = s.n_pt("a.jpg"), s.n_pt("b.jpg")
    f = v / ".kit" / "vault-points.json"
    prev = v / ".kit" / "vault-points.prev.json"
    case("(setting up) a first add is one save: there is no version before", na and nb and not prev.exists())
    rec = f.read_bytes()
    sheet, vj = (v / ".kit" / "sheet.json").read_bytes(), (v / ".kit" / "vault.json").read_bytes()
    f.write_bytes(rec[:40])
    P._CACHE.clear()
    case("the record is not readable now, and says why: " + P.OUR_WORDS.get("damaged_points", "<no damaged line>")[:60] + "...", P.readable(v) is False and getattr(P, "why_unreadable", lambda v: None)(v) == P.OUR_WORDS.get("damaged_points", "<no damaged line>"))
    try:
        V.relist(v, quick=True)
        stopped = None
    except V.Trouble as t:
        stopped = str(t)
    case("relist stops in plain words, writes nothing, and no pointed photo drops off the list",
         stopped == P.OUR_WORDS.get("damaged_points", "<no damaged line>") and (v / ".kit" / "sheet.json").read_bytes() == sheet and (v / ".kit" / "vault.json").read_bytes() == vj and na in own_rows(s) and nb in own_rows(s), stopped)
    z = s.put(s.kahuna / "Z", {"z.jpg": s.pic("z")})
    try:
        P.point([z / "z.jpg"], v)
        stopped = None
    except V.Trouble as t:
        stopped = str(t)
    case("adding stops too, and the damaged file is left as it is (nothing written, no new record that lost them all)", stopped == P.OUR_WORDS.get("damaged_points", "<no damaged line>") and f.read_bytes() == rec[:40] and not prev.exists(), stopped)
    got = V.use(v, [na])
    case("use says so too, and copies nothing", got["ok"] is False and got["words"] == P.OUR_WORDS.get("damaged_points", "<no damaged line>") and "a.jpg" not in s.own(), got)
    case("the line names no path", not s.no_path(P.OUR_WORDS.get("damaged_points", "<no damaged line>")))
    f.write_bytes(rec)
    P._CACHE.clear()
    case("the record put back: everything reads again", P.readable(v) and len(P.load(v)) == 2 and V.relist(v, quick=True)["ok"])
    # with a version before, a damaged record still falls back to it (the lane's own rule)
    P.point([z / "z.jpg"], v)
    case("(setting up) a second add keeps the version before", prev.exists() and s.n_pt("z.jpg"))
    f.write_bytes(b'{"points": {"half')
    P._CACHE.clear()
    case("damaged WITH a version before: readable, read as that version, and the next write starts from it",
         P.readable(v) and len(P.load(v)) == 2 and V.relist(v, quick=True)["ok"] and P.point([z / "z.jpg"], v)["ok"] and len(s.points()) == 3)


# ---------------------------------------------------------------- 4. an earlier copy under a numbered name

def check_numbered_twin(s):
    group("4. a photo the vault copied earlier under a numbered name is found by its bytes, not pointed at twice")
    V, P = mods()
    v = s.vault()
    f1 = s.put(s.work / "exp1", {"IMG_0001.jpg": s.pic("one")})
    f2 = s.put(s.work / "exp2", {"IMG_0001.jpg": s.pic("two")})
    V.add(v, f1)
    V.add(v, f2)                                                   # the way it was before v35: copied, the second as "IMG_0001 (2).jpg"
    V.relist(v, quick=True)
    before = own_rows(s)
    case("(setting up) two shoots' IMG_0001.jpg were copied in earlier, the second under a numbered name",
         sorted(os.listdir(v / "Photos")) == ["IMG_0001 (2).jpg", "IMG_0001.jpg"] and sha(v / "Photos" / "IMG_0001 (2).jpg") == sha(f2 / "IMG_0001.jpg"), sorted(os.listdir(v / "Photos")))
    rec = (v / ".kit" / "vault-points.json").read_bytes() if (v / ".kit" / "vault-points.json").exists() else None
    code, out = s.cmd("vault.py", "add", str(f2))
    case("+ Add a shoot on the second folder again: already in your vault, nothing added, the list unchanged",
         code == 0 and "already in your vault" in out and "Added" not in out and own_rows(s) == before, (code, out[-200:], own_rows(s)))
    now = (v / ".kit" / "vault-points.json").read_bytes() if (v / ".kit" / "vault-points.json").exists() else None
    case("... and the record is as it was (no new line)", now == rec)
    got = P.point([f1 / "IMG_0001.jpg"], v)
    case("the first folder's photo (under the plain name) is already in too", got["added"] == 0 and got["there"] == 1, got)
    f3 = s.put(s.work / "exp3", {"IMG_0001.jpg": s.pic("three, a third picture")})
    got = P.point([f3 / "IMG_0001.jpg"], v)
    case("a third IMG_0001.jpg with other bytes is a new photo, pointed at (one row, nothing copied)", got["added"] == 1 and s.n_pt("IMG_0001.jpg") and sorted(os.listdir(v / "Photos")) == ["IMG_0001 (2).jpg", "IMG_0001.jpg"], got)


# ---------------------------------------------------------------- 5. --copy after pointing

def check_copy_after_point(s):
    group("5. vault.py add <folder> --copy after the vault points at that folder is refused")
    V, P = mods()
    v = s.vault()
    src = s.put(s.kahuna / "Trip2", {"c.jpg": s.pic("c"), "d.jpg": s.pic("d")})
    code, out = s.cmd("vault.py", "add", str(src))
    nc = s.n_pt("c.jpg")
    case("(setting up) the folder is pointed at", code == 0 and nc and "d.jpg" in {p["name"] for p in s.points().values()})
    own = s.own()
    rows = own_rows(s)
    log = (v / ".kit" / V.ADDS).read_bytes() if (v / ".kit" / V.ADDS).exists() else None
    code, out = s.cmd("vault.py", "add", str(src), "--copy")
    case("--copy on the same folder: refused (exit 4) with its line: " + V.ADD_WORDS.get("pointed", "<no pointed line>")[:50] + "...", code == 4 and V.ADD_WORDS.get("pointed", "<no pointed line>") in out, (code, out[-300:]))
    case("nothing copied, no second row, the log untouched", s.own() == own and own_rows(s) == rows and ((v / ".kit" / V.ADDS).read_bytes() if (v / ".kit" / V.ADDS).exists() else None) == log)
    res = V.add(v, src)
    case("the function says the same: refused 'pointed'", res["refused"] == "pointed" and res["words"] == V.ADD_WORDS.get("pointed", "<no pointed line>") and res["copied"] == 0, res)
    got = V.use(v, [nc])
    res = V.relist(v, quick=True)
    case("using the pointed photo afterwards: one copy, every number where it was", got["ok"] and got["copied"] and res.get("gone") == [] and res.get("added") == [] and own_rows(s)[nc] == ("c.jpg", s.pt("c.jpg")[0]), (got, res))
    other = s.put(s.kahuna / "Trip3", {"e.jpg": s.pic("e")})
    res = V.add(v, other)
    case("a folder the vault does not point at is still copied with --copy (the way before v35)", res["ok"] and res["copied"] == 1, res)
    case("the refusal's line names no path", not s.no_path(V.ADD_WORDS.get("pointed", "<no pointed line>")))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--work")
    ap.add_argument("--scripts", help="another copy of the scripts folder to test (for taking a fix out and seeing its check fail)")
    a = ap.parse_args()
    if not Path("/usr/bin/sips").exists():
        skip("the pretend photos are drawn with the Mac's own sips: nothing to run on this computer")
        return 0
    work = Path(a.work).resolve() if a.work else Path(tempfile.mkdtemp(prefix="hf-vault-points-fixes-", dir="/private/tmp")).resolve()
    if Path("/private/tmp") not in work.parents:
        print("STOP: --work must be under /private/tmp.")
        return 2
    scripts = Path(a.scripts).resolve() if a.scripts else core.SCRIPTS
    work.mkdir(parents=True, exist_ok=True)
    os.environ.update(STUDIO_NO_WINDOWS_FOR_TESTS="1")
    os.environ.pop("STUDIO_VAULT_USE_STOP_FOR_TESTS", None)
    sys.path.insert(0, str(scripts))
    core.SCRIPTS = scripts
    global REEL_PY
    if a.scripts:                               # the other copy's reel.py too (it sits in the reel skill beside the scripts folder)
        REEL_PY = scripts.parent.parent / "assistant-make-a-reel" / "scripts" / "reel.py"
    try:
        for name, check in (("w1", check_changed_never_used), ("w2", check_own_number_kept), ("w3", check_damaged_stops),
                            ("w4", check_numbered_twin), ("w5", check_copy_after_point)):
            s = world(work, scripts, name)
            case(f"({name}) this run is on a scratch home and a pretend drive", str(s.studio).startswith(str(work)) and os.environ["STUDIO_DRIVES_FOR_TESTS"].startswith(str(work)))
            s.note()
            check(s)
            s.untouched(check.__name__)
    finally:
        if not a.work and not core.FAILED:
            shutil.rmtree(work, ignore_errors=True)
    print(f"\n{core.COUNT[0] - len(core.FAILED)} of {core.COUNT[0]} passed" + (f"; FAILED: {len(core.FAILED)}" if core.FAILED else ""))
    for f in core.FAILED:
        print("  FAILED: " + f)
    return 1 if core.FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
