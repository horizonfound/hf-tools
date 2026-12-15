#!/usr/bin/env python3
"""The vault points to files, it never copies them (Nicole's v35, section 4; vault_points.py).

    python3 tests/vault_points_check.py [--chrome] [--port 9981] [--work <a folder under /private/tmp>] [--scripts <folder>]

On pretend post kits, pretend drives and pretend iCloud placeholders it makes itself (tests/fake_kit.py under
/private/tmp; a scratch STUDIO_HOME and HOME; STUDIO_DRIVES_FOR_TESTS and STUDIO_CLOUD_FOR_TESTS; a page server of
its own on a scratch port; never the real ~/.studio, /Volumes, iCloud, a window or a browser).

  * + Add a shoot and vault.point(paths) POINT: nothing is copied into the vault, the originals are byte for byte
    what they were, the record keeps the drive's name, its own number and the file's size, time and first
    megabyte; twice adds nothing and writes nothing; a photo a shoot already holds, and a photo the vault COPIED
    in an earlier version, is not added again, and those earlier copies stay exactly as they are;
  * a pointed photo is a row of the vault's list with a number that never moves; its small copy is the vault's
    own and is still served with its drive unplugged;
  * unplugged: "This one's on Big Kahuna. Plug it in to use it."; nothing is used, nothing is copied; plugged back
    in under another place it is followed by the drive's own number; another drive with the same name is not it;
  * used (a reel, slides, stories): a checked copy into the vault's own Photos, never over a file, the name
    written down first; twice copies nothing; a run cut off after the copy is finished by the next and never
    shows as a second photo; the list (and so every page's stamp) does not change;
  * changed or gone: said plainly, never used, even when only the first megabyte differs;
  * Keep a copy; the vault's record unreadable: nothing is listed, added or copied from "empty";
  * iCloud: a placeholder is detected and never read, the computer is asked to fetch it, her three lines;
  * videos: listed on the vault's reel page under "Added to my vault/", the same key unplugged and after its copy;
  * the routes (POST /vault-ask, /vault-keep) and the commands; no page or answer carries a path.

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
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import vault_core_check as core  # noqa: E402

case, group, tree, A, B = core.case, core.group, core.tree, core.A, core.B
AWAY = "This one's on Big Kahuna. Plug it in to use it."


def skip(line):
    print("SKIP  " + line, flush=True)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


class World(core.Run):
    def __init__(self, work, port, scripts):
        super().__init__(work, port)
        self.scripts = scripts
        self.drives_file = self.work / "drives.json"
        self.cloud_file = self.work / "cloud.json"
        self.kahuna = self.work / "mnt" / "Big Kahuna"
        self.plugged = {"Big Kahuna": (self.kahuna, "BK-0001")}
        self.cloud = {"cloud": [], "offline": False, "percent": {}}

    def cmd(self, script, *args, env=None):
        r = subprocess.run([sys.executable, str(self.scripts / script), *args], capture_output=True, text=True, env=env or self.env)
        return r.returncode, (r.stdout + r.stderr).strip()

    def start(self):
        core.SCRIPTS = self.scripts
        super().start()

    def write_drives(self):
        rows = [{"path": str(p), "name": name, "id": vid, "total": 10**12, "free": 10**11} for name, (p, vid) in self.plugged.items()]
        self.drives_file.write_text(json.dumps(rows), encoding="utf-8")
        import vault_points
        vault_points.forget_drives()

    def write_cloud(self):
        self.cloud_file.write_text(json.dumps(self.cloud), encoding="utf-8")

    def unplug(self):
        """The drive goes: it is off the list of drives, and nothing is at its place."""
        p, vid = self.plugged.pop("Big Kahuna")
        p.rename(self.work / "mnt" / "unplugged")
        self.write_drives()

    def plug(self, at="Big Kahuna", vid="BK-0001", name="Big Kahuna"):
        (self.work / "mnt" / "unplugged").rename(self.work / "mnt" / at)
        self.plugged[name] = (self.work / "mnt" / at, vid)
        self.kahuna = self.work / "mnt" / at
        self.write_drives()

    def pic(self, tag):
        base = sorted((self.content / A / "Photos").glob("beach-00*.jpg"))[0]
        return base.read_bytes() + b"|" + str(tag).encode()

    def put(self, folder, files):
        folder = Path(folder)
        for rel, data in files.items():
            p = folder / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
        return folder

    def points(self):
        try:
            return json.loads((self.vault() / ".kit" / "vault-points.json").read_text(encoding="utf-8"))["points"]
        except (OSError, ValueError):
            return {}

    def pt(self, name):
        return next(((i, p) for i, p in self.points().items() if p["name"] == name), (None, None))

    def n_pt(self, name):
        i, _ = self.pt(name)
        return next((x["n"] for x in self.rows() if x.get("pt") == i), None)

    def own(self):
        return {k: v for k, v in tree(self.vault() / "Photos").items()}

    def no_path(self, text):
        return [w for w in (str(self.work), "/private/tmp", "/Users/", "/Volumes/", str(self.studio), "mnt/") if w in text]


def mods():
    import arrange
    import vault
    import vault_points
    return vault, vault_points, arrange


def check_point(s):
    group("adding to the vault points: nothing is copied")
    V, P, arrange = mods()
    v = s.vault()
    old = s.put(s.work / "old exports", {"keep-1.jpg": s.pic("k1"), "keep-2.jpg": s.pic("k2")})
    res = V.add(v, old)                                 # the way it was before v35: these two are COPIED (an earlier version's photos)
    V.relist(v, quick=True)
    earlier = {x["n"]: (x["file"], x.get("pt")) for x in s.rows() if x["kit"] == ""}
    earlier_tree = s.own()
    case("(setting up) two photos the vault copied the old way are its own photos", res["copied"] == 2 and len(earlier) == 2 and all(p is None for _f, p in earlier.values()), res)
    src = s.put(s.kahuna / "Hawaii 2021", {"IMG_0001.jpg": s.pic("h1"), "IMG_0002.jpg": s.pic("h2"), "sub/IMG_0003.JPG": s.pic("h3"),
                                           "clip.MOV": b"not really a video " * 400, "raw.CR3": b"raw" * 900, "notes.psd": b"psd" * 900})
    before = tree(src)
    sheet_before = s.rows()
    code, out = s.cmd("vault.py", "add", str(src))
    case("vault.py add: exit 0 and its line: Added 3 photos and 1 video to your library. They stay where they are: nothing was copied or moved. 2 files left out: not finished photos or videos.",
         code == 0 and "Added 3 photos and 1 video to your library. They stay where they are: nothing was copied or moved. 2 files left out: not finished photos or videos." in out, (code, out))
    case("nothing was copied: the vault's Photos and Footage folders are what they were", s.own() == earlier_tree and not any((v / "Footage").iterdir()), sorted(s.own()))
    case("the originals are byte for byte what they were", tree(src) == before)
    pts = s.points()
    i1, p1 = s.pt("IMG_0001.jpg")
    case("the record has the four, each with its place, size, time, the hash of its first megabyte, and its drive's name and own number",
         len(pts) == 4 and p1 and p1["place"] == str(src / "IMG_0001.jpg") and p1["size"] == (src / "IMG_0001.jpg").stat().st_size
         and p1["head"] == hashlib.sha256((src / "IMG_0001.jpg").read_bytes()[:1 << 20]).hexdigest()
         and p1["drive"] == {"name": "Big Kahuna", "shown": "Big Kahuna", "id": "BK-0001", "rel": "Hawaii 2021/IMG_0001.jpg"}, p1)
    rows = s.rows()
    mine = [x for x in rows if x.get("pt")]
    case("the three photos are rows of the vault's list, numbered after every photo that was there, each with its id",
         len(mine) == 3 and min(x["n"] for x in mine) > max(x["n"] for x in sheet_before) and all(x["kit"] == "" and x["w"] and x["h"] for x in mine), mine)
    case("every row that was there keeps its number and its file", {x["n"]: x for x in sheet_before} == {x["n"]: x for x in rows if not x.get("pt")})
    keys = json.loads((v / ".kit" / "vault.json").read_text())["numbers"]
    case("their numbers are kept under pt:<id>, never under a file name", all(keys.get("pt:" + x["pt"]) == x["n"] for x in mine))
    case("the vault's own record and its list are found by the command (show)", "It points to 4 files where they are." in s.cmd("vault.py", "show")[1])
    rec, sheet, vj = (v / ".kit" / "vault-points.json").read_bytes(), (v / ".kit" / "sheet.json").read_bytes(), (v / ".kit" / "vault.json").read_bytes()
    code, out = s.cmd("vault.py", "add", str(src))
    case("the same folder again: Those are already in your library. Nothing was changed. (and the 2 left out named)",
         code == 0 and "Those are already in your library. Nothing was changed." in out, (code, out))
    case("... and the record, the list and the numbers are byte for byte what they were",
         (v / ".kit" / "vault-points.json").read_bytes() == rec and (v / ".kit" / "sheet.json").read_bytes() == sheet and (v / ".kit" / "vault.json").read_bytes() == vj)
    # what is in already is not added a second time
    got = P.point([old / "keep-1.jpg", old / "keep-2.jpg"], v)
    case("photos the vault COPIED in an earlier version are not pointed at too (already in), and stay exactly as they were",
         got["added"] == 0 and got["there"] == 2 and len(s.points()) == 4 and s.own() == earlier_tree
         and {x["n"]: (x["file"], x.get("pt")) for x in s.rows() if x["kit"] == "" and not x.get("pt")} == earlier, got)
    shoot_photo = sorted((s.content / A / "Photos").glob("*.jpg"))[2]
    twin = s.put(s.kahuna / "exports of A", {shoot_photo.name: shoot_photo.read_bytes()})
    got = P.point([twin / shoot_photo.name, shoot_photo, v / "Photos" / "keep-1.jpg"], v)
    case("a photo a shoot's post kit already holds (the same bytes elsewhere, the shoot's own file, the vault's own file) is not added again",
         got["added"] == 0 and got["there"] == 3 and len(s.points()) == 4, got)
    got = P.point([src / "nothing-here.jpg", src / "raw.CR3"], v)
    case("a file that is not there is named and left; one that is not a finished photo or video is left out; nothing else stops",
         got["added"] == 0 and got["unread"] == ["nothing-here.jpg"] and sum(got["left"].values()) == 1 and not got["ok"], got)
    case("vault.point is the door for a list of files (it is vault_points.point)", callable(V.point) and V.point([src / "IMG_0001.jpg"], v)["there"] == 1)
    cat = V.catalog(v)
    told = [p for p in cat["photos"] if p.get("pt")]
    case("a page is told which photos the vault points at ('points'), with nothing to say while they can be used", len(told) == 3 and all(p["pt"] == "points" and "at" not in p for p in told), told)
    import vault_page
    case("no path in what the pages are given (the catalog, See everything in it)", not s.no_path(json.dumps(cat)) and not s.no_path(json.dumps(vault_page.every_data(v))),
         s.no_path(json.dumps(cat)) + s.no_path(json.dumps(vault_page.every_data(v))))
    job = v / ".kit" / "vault-add-job.json"
    job.write_text(json.dumps({"state": "working", "kind": "point", "pid": 2 ** 22 + 12345, "done": 3, "of": 9}))
    got = V.add_job(v)
    case("an add that stopped before it finished says so in its own words (nothing was being copied): " + P.OUR_WORDS["stopped"],
         got["state"] == "stopped" and got["words"] == P.OUR_WORDS["stopped"] and "moved" in got["words"], got)
    job.write_text(json.dumps({"state": "done", "kind": "point", "words": ""}))
    s.untouched("pointing")
    return src


def check_previews(s, src):
    group("its small copy is the vault's own, and is still there with the drive unplugged")
    V, P, arrange = mods()
    v = s.vault()
    arrange.make_previews(v)
    rec = V._kit().load_rec(v)
    n = s.n_pt("IMG_0001.jpg")
    row = next(x for x in s.rows() if x["n"] == n)
    f = arrange.copy_to_serve(v, rec, row, arrange.SIZES["s"])
    case("a small copy of a pointed photo is made in the vault's hidden folder", f is not None and f.is_file() and v / ".kit" in f.parents, f)
    case("... and nothing was written beside the original", sorted(p.name for p in src.iterdir()) == ["IMG_0001.jpg", "IMG_0002.jpg", "clip.MOV", "notes.psd", "raw.CR3", "sub"])
    return n, row


def check_away(s, src, n, row):
    group("unplugged: Plug it in")
    V, P, arrange = mods()
    v = s.vault()
    rec = V._kit().load_rec(v)
    sheet = (v / ".kit" / "sheet.json").read_bytes()
    s.unplug()
    i, pt = s.pt("IMG_0001.jpg")
    pt = dict(pt, id=i)
    w = P.where(v, pt)
    case("where: away, with the drive's name", w["state"] == "away" and w["drive"] == "Big Kahuna" and w["path"] is None, w)
    case("her line, the drive's name filled in: " + AWAY, P.line(v, pt) == AWAY, P.line(v, pt))
    case("the file a reader may open: none (never another file in its place)", V.row_file(v, row) is None and arrange.photo_path(v, rec, row) is None)
    f = arrange.copy_to_serve(v, rec, row, arrange.SIZES["s"])
    case("its preview is still served (the copy made while it was plugged in)", f is not None and f.is_file(), f)
    told = next(p for p in V.catalog(v)["photos"] if p["n"] == n)
    case("a page is told why, the line, and the small label for its preview (On Big Kahuna)", told.get("at") == {"s": "away", "w": AWAY, "l": "On Big Kahuna"}, told)
    own = s.own()
    got = V.use(v, [n])
    case("used while unplugged: not ok, her line, nothing copied", got["ok"] is False and got["words"] == AWAY and got["copied"] == [] and s.own() == own, got)
    import design
    state = {"slides": 1, "blocks": [{"type": "photo", "n": n}, {"type": "text", "n": None}]}
    case("Save slides in the vault with it on a slide is stopped with her line (design._vault_use)", design._vault_use(v, state) == AWAY, design._vault_use(v, state))
    case("... and a plain post kit is none of its business", design._vault_use(s.content / A, state) == "")
    res = V.relist(v, quick=True)
    case("a look at the vault with the drive unplugged keeps every row and number (nothing is 'gone')", (v / ".kit" / "sheet.json").read_bytes() == sheet and not res["gone"], res)
    # another drive that happens to have the same name is not it
    other = s.work / "mnt" / "Impostor"
    s.put(other / "Hawaii 2021", {"IMG_0001.jpg": s.pic("not the same photo")})
    s.plugged["Big Kahuna"] = (other, "ZZ-9999")
    s.write_drives()
    case("another drive with the same name and another number is not taken for it: still away", P.where(v, pt)["state"] == "away" and V.use(v, [n])["ok"] is False)
    s.plugged.pop("Big Kahuna")
    s.plug(at="Kahuna remounted")
    w = P.where(v, pt)
    case("plugged back in under another place: followed by the drive's own number, usable again",
         w["state"] == "here" and w["path"] == s.kahuna / "Hawaii 2021" / "IMG_0001.jpg" and "at" not in next(p for p in V.catalog(v)["photos"] if p["n"] == n), w)
    return s.kahuna / "Hawaii 2021"


def check_use(s, src):
    group("used: a checked copy, only then")
    V, P, arrange = mods()
    v = s.vault()
    n1, n2, n3 = s.n_pt("IMG_0001.jpg"), s.n_pt("IMG_0002.jpg"), s.n_pt("IMG_0003.JPG")
    before = tree(src)
    sheet = (v / ".kit" / "sheet.json").read_bytes()
    own = s.own()
    got = V.use(v, [n1, 1, 2])                          # with two numbers that are shoots' photos: none of its business
    i1, p1 = s.pt("IMG_0001.jpg")
    copy = v / "Photos" / "IMG_0001.jpg"
    case("use copies the pointed photo into the vault's own Photos folder, and only it", got["ok"] and got["copied"] == [i1] and set(s.own()) - set(own) == {"IMG_0001.jpg"}, got)
    case("the copy is the original, byte for byte, and the original is untouched", sha(copy) == sha(src / "IMG_0001.jpg") and tree(src) == before)
    case("the record says so: copied, with the whole file's hash", p1.get("copied") == "IMG_0001.jpg" and p1.get("sha256") == sha(copy) and "copying" not in p1, p1)
    row = next(x for x in s.rows() if x["n"] == n1)
    case("the file a reader opens is now the vault's copy", V.row_file(v, row) == copy)
    res = V.relist(v, quick=True)
    case("the list did not change (no second row for the copy, the same numbers, the same stamp for every open page)",
         (v / ".kit" / "sheet.json").read_bytes() == sheet and res["same"] and not res["added"], res)
    rec = (v / ".kit" / "vault-points.json").read_bytes()
    got = V.use(v, [n1])
    case("used again: nothing copied, nothing written", got["ok"] and got["copied"] == [] and (v / ".kit" / "vault-points.json").read_bytes() == rec and s.own() == dict(own, **{"IMG_0001.jpg": sha(copy)}))
    case("a page is told a copy is kept ('kept')", next(p for p in V.catalog(v)["photos"] if p["n"] == n1).get("pt") == "kept")
    # a name already taken by another picture: never over it
    (v / "Photos" / "IMG_0002.jpg").write_bytes(s.pic("somebody else's IMG_0002"))
    theirs = sha(v / "Photos" / "IMG_0002.jpg")
    got = V.use(v, [n2])
    i2, p2 = s.pt("IMG_0002.jpg")
    case("a name another picture holds is never written over: the copy is IMG_0002 (2).jpg, and the other picture is as it was",
         got["ok"] and p2.get("copied") == "IMG_0002 (2).jpg" and sha(v / "Photos" / "IMG_0002 (2).jpg") == sha(src / "IMG_0002.jpg") and sha(v / "Photos" / "IMG_0002.jpg") == theirs, (got, p2))
    V.relist(v, quick=True)                             # (the other picture the test put there is a photo of the vault's own: listed)
    sheet2 = (v / ".kit" / "sheet.json").read_bytes()
    # a run cut off after the copy, before the record says so
    env = dict(s.env, STUDIO_VAULT_USE_STOP_FOR_TESTS="after-copy")
    code, out = s.cmd("vault.py", "keep", "--photo", str(n3), env=env)
    i3, p3 = s.pt("IMG_0003.JPG")
    case("(a run cut off right after the copy) the name was written down first, the copy is there, the record does not say copied yet",
         code == 9 and p3.get("copying") == "IMG_0003.JPG" and not p3.get("copied") and (v / "Photos" / "IMG_0003.JPG").is_file(), (code, out, p3))
    V.relist(v, quick=True)
    case("the half-recorded copy is never listed as another photo of the vault's own (the list is what it was before the cut)", (v / ".kit" / "sheet.json").read_bytes() == sheet2)
    names = sorted(os.listdir(v / "Photos"))
    got = V.use(v, [n3])
    i3, p3 = s.pt("IMG_0003.JPG")
    case("the next use finishes it under the same name: one file, compared, not copied twice",
         got["ok"] and p3.get("copied") == "IMG_0003.JPG" and "copying" not in p3 and sorted(os.listdir(v / "Photos")) == names, (got, p3, sorted(os.listdir(v / "Photos"))))
    s.unplug()
    case("with their copies kept, all three can be used with the drive unplugged", V.use(v, [n1, n2, n3])["ok"] and all("at" not in p for p in V.catalog(v)["photos"]))
    s.plug(at="Kahuna remounted")
    case("the originals were only ever read", tree(src) == before)
    s.untouched("use")


def check_changed(s):
    group("changed or gone: said plainly, never used")
    V, P, arrange = mods()
    v = s.vault()
    src = s.put(s.kahuna / "Later", {"a.jpg": s.pic("a"), "b.jpg": s.pic("b"), "c.jpg": s.pic("c"), "d.jpg": s.pic("d")})
    P.point(sorted(src.glob("*.jpg")), v)
    na, nb, nc, nd = (s.n_pt(x) for x in ("a.jpg", "b.jpg", "c.jpg", "d.jpg"))
    own = s.own()
    (src / "a.jpg").write_bytes(s.pic("a, edited and saved again, longer"))
    ia, pa = s.pt("a.jpg")
    case("a file saved over (another size): changed", P.where(v, dict(pa, id=ia))["state"] == "changed")
    got = V.use(v, [na])
    case("... it is not used and not copied, and the line says so plainly",
         got["ok"] is False and got["words"] == P.OUR_WORDS["changed"] and "changed since you added it" in got["words"] and s.own() == own, got)
    st = (src / "b.jpg").stat()
    data = bytearray((src / "b.jpg").read_bytes())
    data[100] ^= 0xFF
    (src / "b.jpg").write_bytes(bytes(data))
    os.utime(src / "b.jpg", (st.st_atime, st.st_mtime))
    ib, pb = s.pt("b.jpg")
    case("(the hard case) the same size and the same time, another first megabyte: it still looks 'here'", P.where(v, dict(pb, id=ib))["state"] == "here")
    got = V.use(v, [nb])
    case("... and use still refuses it: the first megabyte is checked before a byte is copied",
         got["ok"] is False and got["stuck"][0]["state"] == "changed" and s.own() == own and not s.pt("b.jpg")[1].get("copying"), got)
    (src / "moved").mkdir()
    (src / "c.jpg").rename(src / "moved" / "c.jpg")
    ic, pc = s.pt("c.jpg")
    got = V.use(v, [nc])
    case("a file that is not where it was: gone, said plainly, nothing copied",
         P.where(v, dict(pc, id=ic))["state"] == "gone" and got["ok"] is False and got["words"] == P.OUR_WORDS["gone"] and s.own() == own, got)
    told = {p["n"]: p.get("at") for p in V.catalog(v)["photos"]}
    case("a page is told which and why (changed, gone), and nothing about the ones that are fine", told[na]["s"] == "changed" and told[nc]["s"] == "gone" and told[nd] is None, (told[na], told[nc], told[nd]))
    got = P.point([src / "a.jpg", src / "moved" / "c.jpg"], v)
    ia2, pa2 = s.pt("a.jpg")
    case("added again: the changed one is pointed at as it is now (the same number), the moved one is found again where it is",
         ia2 == ia and s.n_pt("a.jpg") == na and P.where(v, dict(pa2, id=ia2))["state"] == "here"
         and s.pt("c.jpg")[0] == ic and s.pt("c.jpg")[1]["place"] == str(src / "moved" / "c.jpg") and s.n_pt("c.jpg") == nc and V.use(v, [na, nc])["ok"], got)
    return nd


def check_keep(s, nd):
    group("Keep a copy")
    V, P, arrange = mods()
    v = s.vault()
    own = s.own()
    got = V.keep(v, nd)
    case("Keep a copy makes the checked copy now and says so", got == {"ok": True, "kept": True, "words": P.OUR_WORDS["kept"]} and set(s.own()) - set(own) == {"d.jpg"}, got)
    now = s.own()
    case("again: a copy is already kept, nothing written", V.keep(v, nd)["words"] == P.OUR_WORDS["kept_already"] and s.own() == now)
    got = V.keep(v, 1)
    case("a shoot's photo is not a pointed item: nothing to copy, said so", got["ok"] is False and got["words"] == P.OUR_WORDS["not_pointed"] and s.own() == now, got)
    case("a number that is no photo: said so", V.keep(v, 99999)["words"] == P.OUR_WORDS["no_item"])
    case("her button's words", P.WORDS["keep"] == "Keep a copy")


def check_out(s):
    group("Remove from my vault and Put it back, for a pointed photo")
    V, P, arrange = mods()
    v = s.vault()
    n = s.n_pt("IMG_0002.jpg")
    files = tree(v / "Photos")
    got = V.in_or_out(v, "photo", n, False)
    V.relist(v, quick=True)
    case("taken out: its own line (the photo itself is still where it was), off the list, nothing deleted",
         got["changed"] and got["words"] == V.OUT_WORDS["pointed_photo_out"] and n not in [x["n"] for x in s.rows()] and tree(v / "Photos") == files, got)
    case("it is on the list of what was taken out", any(o["what"] == "photo" and o["id"] == n for o in V.out_list(v)))
    V.in_or_out(v, "photo", n, True)
    V.relist(v, quick=True)
    case("put back: the number it had", s.n_pt("IMG_0002.jpg") == n)


def check_unreadable(s):
    group("the vault's record of what it points at: can't read it is never it is empty")
    V, P, arrange = mods()
    v = s.vault()
    f = v / ".kit" / "vault-points.json"
    sheet, vj, rec = (v / ".kit" / "sheet.json").read_bytes(), (v / ".kit" / "vault.json").read_bytes(), f.read_bytes()
    os.chmod(f, 0)
    try:
        if os.access(f, os.R_OK):
            skip("this user can read a file with no permissions: the unreadable record can't be staged")
        else:
            try:
                V.relist(v, quick=True)
                stopped = False
            except V.Trouble as t:
                stopped = str(t) == P.OUR_WORDS["cant_read_points"]
            case("a look at the vault stops in plain words and writes nothing (no pointed photo drops off the list)",
                 stopped and (v / ".kit" / "sheet.json").read_bytes() == sheet and (v / ".kit" / "vault.json").read_bytes() == vj)
            try:
                P.point([s.kahuna / "Later" / "d.jpg"], v)
                stopped = False
            except V.Trouble:
                stopped = True
            case("adding stops too", stopped)
    finally:
        os.chmod(f, 0o644)
    case("... and the record is byte for byte what it was", f.read_bytes() == rec)
    f.write_bytes(b'{"points": {"half')                # damaged: a write cut off by something that is not ours
    P._CACHE.clear()
    case("a damaged record reads as the version before (every pointed photo still there)", len(P.load(v)) >= len(json.loads((v / ".kit" / "vault-points.prev.json").read_text())["points"]) > 0)
    res = V.relist(v, quick=True)
    case("a look with it damaged keeps the pointed rows the version before knew", all(x["n"] for x in s.rows()) and res["ok"])
    extra = s.put(s.kahuna / "Later", {"e.jpg": s.pic("e")})
    P.point([extra / "e.jpg"], v)
    kept = [x for x in os.listdir(v / ".kit") if x.startswith("vault-points.damaged-")]
    case("the next write starts from the version before and keeps the damaged file beside it", len(kept) == 1 and s.pt("e.jpg")[0] is not None and (v / ".kit" / kept[0]).read_bytes() == b'{"points": {"half', kept)
    # back to the full record for what follows (the version before lacked the last few lines: add them again)
    f.write_bytes(rec)
    P._CACHE.clear()
    P.point([extra / "e.jpg"], v)
    V.relist(v, quick=True)


def check_cloud(s):
    group("iCloud: a placeholder is never read; her lines")
    V, P, arrange = mods()
    import this_computer
    v = s.vault()
    src = s.put(s.work / "icloud drive", {"phone-1.jpg": s.pic("p1"), "phone-2.mov": b"clip two " * 300, "phone-3.mov": b"clip three " * 300})
    # the real detection, on real files: a plain file is here; a ".name.icloud" stub with no file is cloud-only
    real = dict(os.environ)
    os.environ.pop("STUDIO_CLOUD_FOR_TESTS")
    try:
        (src / ".only-in-icloud.jpg.icloud").write_bytes(b"stub")
        case("the computer's own check: a plain file is here; a .<name>.icloud stub with no file beside it is only in iCloud",
             this_computer.cloud_only(src / "phone-1.jpg") is False and this_computer.cloud_only(src / "only-in-icloud.jpg") is True
             and this_computer.cloud_only(src / "no such file.jpg") is False)
    finally:
        os.environ.update(real)
    s.cloud["cloud"] = [str(src / "phone-1.jpg"), str(src / "phone-2.mov"), str(src / "phone-3.mov")]
    s.write_cloud()
    asked = Path(str(s.cloud_file) + ".asked")
    got = P.point(sorted(p for p in src.iterdir() if not p.name.startswith(".")), v)
    i1, p1 = s.pt("phone-1.jpg")
    case("a placeholder can be added: it is pointed at with no first-megabyte hash (its bytes were never read), and the line says so",
         got["added"] == 3 and got["cloud"] == 3 and p1["head"] is None and "3 are in iCloud: they come down when you use them." in got["words"] and not asked.exists(), (got, p1))
    n1 = s.n_pt("phone-1.jpg")
    pt = dict(p1, id=i1)
    case("where: cloud; no file for any reader to open (so nothing downloads it by accident)",
         P.where(v, pt)["state"] == "cloud" and V.row_file(v, next(x for x in s.rows() if x["n"] == n1)) is None)
    told = next(p for p in V.catalog(v)["photos"] if p["n"] == n1)
    case("a page is told (In iCloud) without anything being asked for", told["at"]["s"] == "cloud" and told["at"]["l"] == "In iCloud" and not asked.exists(), told)
    own = s.own()
    got = V.use(v, [n1])
    case("picked: the computer is asked to fetch it, nothing is copied, and the line is the plain one when it gives no percent",
         got["ok"] is False and got["words"] == P.OUR_WORDS["cloud_getting_plain"] and asked.read_text().split("\n")[0] == str(src / "phone-1.jpg") and s.own() == own, got)
    s.cloud["percent"] = {str(src / "phone-1.jpg"): 40}
    s.write_cloud()
    case("her line when the computer says how far: Getting it from iCloud · 40%", P.line(v, pt) == "Getting it from iCloud · 40%", P.line(v, pt))
    lines = len(asked.read_text().splitlines())
    V.use(v, [n1])
    case("asked again a moment later: the computer is not asked twice", len(asked.read_text().splitlines()) == lines)
    for name in ("phone-2.mov", "phone-3.mov"):
        V.use(v, ids=[s.pt(name)[0]])
    case("her line for several: Getting 2 clips from iCloud", P.getting(v) == "Getting 2 clips from iCloud" or P.getting(v) == P.OUR_WORDS["cloud_many_mixed"].format(n=3), P.getting(v))
    s.cloud["cloud"] = [str(src / "phone-2.mov"), str(src / "phone-3.mov")]      # the photo has come down
    s.write_cloud()
    case("... with only the two clips still coming: Getting 2 clips from iCloud", P.getting(v) == "Getting 2 clips from iCloud", P.getting(v))
    got = V.use(v, [n1])
    i1, p1 = s.pt("phone-1.jpg")
    case("once it is here it is used like any other: copied, checked, and known by its bytes from now on",
         got["ok"] and p1.get("copied") == "phone-1.jpg" and p1["head"] == hashlib.sha256((src / "phone-1.jpg").read_bytes()[:1 << 20]).hexdigest(), (got, p1))
    s.cloud["offline"] = True
    s.write_cloud()
    i2, p2 = s.pt("phone-2.mov")
    lines = len(asked.read_text().splitlines())
    got = V.use(v, ids=[i2])
    case("no internet: her line, This one's in iCloud. Connect to the internet to use it. (and nothing is asked for)",
         got["words"] == "This one's in iCloud. Connect to the internet to use it." and len(asked.read_text().splitlines()) == lines, got)
    s.cloud = {"cloud": [], "offline": False, "percent": {}}
    s.write_cloud()


def check_videos(s):
    group("a pointed video on the vault's reel page")
    V, P, arrange = mods()
    import reel_page
    v = s.vault()
    i, pt = s.pt("clip.MOV")
    pt = dict(pt, id=i)
    key = P.video_key(pt)
    facts = v / ".kit" / "footage" / "facts.json"
    facts.parent.mkdir(parents=True, exist_ok=True)
    kept = json.loads(facts.read_text()) if facts.exists() else {}
    kept[key] = {"length": 6.0, "w": 1080, "h": 1920, "plays_as_is": True}     # as if its header had been read while it was plugged in
    facts.write_text(json.dumps(kept))
    with reel_page._FACTS_LOCK:
        reel_page._FACTS.clear()
    vids = reel_page.list_videos(v, members=False)
    mine = [x for x in vids if x.get("pt") == i]
    case("it is listed as Added to my vault/clip.MOV, by its own key, asleep like a shoot's video until it is wanted",
         len(mine) == 1 and mine[0]["name"] == "Added to my vault/clip.MOV" and mine[0]["key"] == key and mine[0]["member"] == "Added to my vault"
         and mine[0]["path"] == s.kahuna / "Hawaii 2021" / "clip.MOV" and "away" not in mine[0], mine)
    case("a moment's name finds it (Footage/Added to my vault/clip.MOV)", (reel_page.video_by_name(v, "Footage/Added to my vault/clip.MOV", vids) or {}).get("key") == key)
    s.unplug()
    with reel_page._FACTS_LOCK:
        reel_page._FACTS.clear()
    away = [x for x in reel_page.list_videos(v, members=False) if x.get("pt") == i]
    page = [x for x in reel_page.videos_for_page(v, reel_page.list_videos(v, members=False), []) if x["key"] == key]
    case("unplugged: still listed, from the facts the vault kept, under the same key, with her line",
         len(away) == 1 and away[0]["key"] == key and away[0]["away"] == AWAY and len(page) == 1 and page[0]["words"] == AWAY and page[0]["length"] == 6.0 and "path" not in page[0], (away, page))
    got = V.use(v, ids=[i])
    case("a reel that uses it is stopped with her line while it is unplugged", got["ok"] is False and got["words"] == AWAY and not any((v / "Footage").iterdir()), got)
    s.plug(at="Kahuna remounted")
    got = V.use(v, ids=[i])
    copy = v / "Footage" / "clip.MOV"
    case("plugged in and used: a checked copy in the vault's own Footage folder", got["ok"] and copy.is_file() and sha(copy) == sha(s.kahuna / "Hawaii 2021" / "clip.MOV"), got)
    with reel_page._FACTS_LOCK:
        reel_page._FACTS.clear()
    vids = reel_page.list_videos(v, members=False)
    names = [x["name"] for x in vids]
    case("after the copy it is the same one video under the same name and key (never a second 'clip.MOV' of the vault's own), read from the copy",
         names.count("Added to my vault/clip.MOV") == 1 and "clip.MOV" not in names
         and next(x for x in vids if x.get("pt") == i)["key"] == key and next(x for x in vids if x.get("pt") == i)["path"] == copy, names)
    case("the picks line's photo numbers are read for the make (7+,2,11-,c1 -> 7, 2, 11)", reel_page._pick_numbers("7+,2,11-,c1") == [7, 2, 11])
    code, out = s.cmd("vault.py", "keep", "--video", "clip.MOV")
    case("vault.py keep --video: a copy is already kept", code == 0 and P.OUR_WORDS["kept_already"] in out, (code, out))


def check_routes(s):
    group("the routes and the commands")
    V, P, arrange = mods()
    v = s.vault()
    n = s.n_pt("e.jpg")
    # (v36 fix round) the vault's own reel page and designer are opened below for the script they carry; they lead to
    # Your library since v36 (posting_queue.vault_piece_to_library, held by tests/v36_fix_check.py), so the tests'
    # switch keeps them here
    s.env = dict(s.env, STUDIO_VAULT_PIECES_FOR_TESTS="1")
    s.start()
    try:
        def post(path, body, origin=None):
            import http.client
            c = http.client.HTTPConnection("127.0.0.1", s.port, timeout=60)
            h = {"Host": "127.0.0.1:%d" % s.port, "Content-Type": "application/json", "Origin": origin or ("http://127.0.0.1:%d" % s.port)}
            c.request("POST", path, body=json.dumps(body).encode(), headers=h)
            r = c.getresponse()
            raw = r.read()
            c.close()
            try:
                return r.status, json.loads(raw.decode())
            except ValueError:
                return r.status, None
        code, j = post("/vault-ask", {"n": n})
        case("POST /vault-ask for a photo that can be used: ok, nothing to say", code == 200 and j == {"ok": True, "words": ""}, (code, j))
        s.unplug()
        code, j = post("/vault-ask", {"n": n})
        case("... unplugged: her line", code == 200 and j.get("ok") is False and j.get("words") == AWAY and j.get("state") == "away", (code, j))
        code, j, raw = s.http("GET", "/reel-vault-photos?kit=" + v.name.replace(" ", "%20"))
        one = next((p for p in (j or {}).get("photos", []) if p["n"] == n), {})
        case("the vault's photos step (and both designers' trays, which read the same answer) is told: the line and the label, no path",
             code == 200 and one.get("at") == {"s": "away", "w": AWAY, "l": "On Big Kahuna"} and not s.no_path(raw.decode()), (code, one, s.no_path(raw.decode())))
        code, j, raw = s.http("GET", "/vault-data")
        one = next((p for p in (j or {}).get("photos", []) if p["n"] == n), {})
        case("See everything in it is told too, and which photos it points at, no path",
             code == 200 and one.get("at", {}).get("w") == AWAY and one.get("pt") == "points" and not s.no_path(raw.decode()), (one, s.no_path(raw.decode())))
        own = s.own()
        code, j = post("/vault-keep", {"n": n})
        case("POST /vault-keep while unplugged: her line, nothing copied", code == 200 and j.get("ok") is False and j.get("words") == AWAY and s.own() == own, (code, j))
        s.plug(at="Kahuna remounted")
        for path in ("/vault-ask", "/vault-keep"):
            code, j = post(path, {"n": n}, origin="http://evil.example")
            case(f"{path} from another website is refused (403)", code == 403 and not (j or {}).get("ok"), (code, j))
            for bad in ({}, {"n": "1"}, {"n": n, "path": "/etc/passwd"}, {"n": -4}, {"n": True}):
                code, j = post(path, bad)
                if code != 400:
                    break
            case(f"{path}: a body that is not exactly one photo number is refused whole (400)", code == 400, (bad, code, j))
            code, _j, _raw = s.http("GET", path)
            case(f"{path} is never a GET", code == 404, code)
        case("none of that copied anything", s.own() == own)
        code, j = post("/vault-keep", {"n": n})
        case("POST /vault-keep, plugged in: kept, said so, and the page's data comes back with it marked kept",
             code == 200 and j.get("kept") is True and j.get("words") == P.OUR_WORDS["kept"]
             and next(p for p in j["data"]["photos"] if p["n"] == n).get("pt") == "kept" and "e.jpg" in s.own(), (code, {k: j[k] for k in j if k != "data"}))
        # v36 (Dec 1): See everything in it is the library page (/library); /vault.html leads there
        for path, mark in (("/reel.html?kit=" + v.name.replace(" ", "%20") + "&kind=photos", "function vaultAway(opts)"), ("/library", "id='vkeep'")):
            code, _j, raw = s.http("GET", path)
            case(f"{path.split('?')[0]} carries it ({mark})", code == 200 and mark in raw.decode("utf-8", "replace"), code)
        code, _j, _raw = s.http("GET", "/vault.html")
        case("/vault.html leads to the library page now (302)", code in (301, 302), code)
        code, _j, raw = s.http("GET", "/design.html?kit=" + v.name.replace(" ", "%20"))
        page = raw.decode("utf-8", "replace")
        case("the vault's carousel designer carries the same script and its styles", code == 200 and "function vaultAway(opts)" in page and ".vaway-say" in page, code)
    finally:
        s.stop()
    code, out = s.cmd("vault.py", "points")
    case("vault.py points lists every pointed item by name and where it is, and no place on this computer",
         code == 0 and "e.jpg | on Big Kahuna | a copy is kept in the vault" in out and not s.no_path(out), out[-400:])
    two = s.put(s.kahuna / "Loose", {"x.jpg": s.pic("x"), "y.jpg": s.pic("y")})
    code, out = s.cmd("vault.py", "point", str(two / "x.jpg"), str(two / "y.jpg"))
    case("vault.py point <files>: Added 2 photos to your library. They stay where they are: nothing was copied or moved.",
         code == 0 and "Added 2 photos to your library. They stay where they are: nothing was copied or moved." in out and "x.jpg" not in s.own(), (code, out))
    own = s.own()
    more = s.put(s.work / "to copy", {"copied-now.jpg": s.pic("cn")})
    code, out = s.cmd("vault.py", "add", str(more), "--copy")
    case("vault.py add --copy still copies a folder in, checked, as before v35", code == 0 and "Copied 1 finished photo into your vault." in out and set(s.own()) - set(own) == {"copied-now.jpg"}, (code, out))


def check_make(s):
    group("Make my reel in the vault: the full copy is made then, and only then")
    V, P, arrange = mods()
    import http.client
    v = s.vault()
    (s.work / "home" / "Movies" / "CapCut" / "User Data" / "Projects" / "com.lveditor.draft").mkdir(parents=True, exist_ok=True)     # a pretend CapCut
    src = s.put(s.kahuna / "For a reel", {"m1.jpg": s.pic("m1"), "m2.jpg": s.pic("m2")})
    P.point(sorted(src.glob("*.jpg")), v)
    n1, n2 = s.n_pt("m1.jpg"), s.n_pt("m2.jpg")
    arrange.make_previews(v)
    VQ = v.name.replace(" ", "%20")
    s.start()
    try:
        def post(path, body):
            c = http.client.HTTPConnection("127.0.0.1", s.port, timeout=60)
            c.request("POST", path, body=json.dumps(body).encode(), headers={"Host": "127.0.0.1:%d" % s.port, "Content-Type": "application/json", "Origin": "http://127.0.0.1:%d" % s.port})
            r = c.getresponse()
            raw = r.read()
            c.close()
            try:
                return r.status, json.loads(raw.decode())
            except ValueError:
                return r.status, None

        def make(**more):
            st = s.http("GET", "/reel-state?kit=" + VQ)[1] or {}
            body = dict({"kit": v.name, "stamp": st.get("stamp"), "picks": [{"n": n1, "h": ""}, {"n": n2, "h": "+"}, {"n": 1, "h": ""}], "song": "", "vibe": "beat"}, **more)
            code, j = post("/reel-make", body)
            jid = ((j or {}).get("job") or {}).get("id")
            end = time.time() + 180
            while jid and time.time() < end:
                job = (s.http("GET", "/reel-job?kit=%s&id=%s" % (VQ, jid))[1] or {}).get("job")
                if job and job["state"] in ("done", "problem"):
                    return job
                time.sleep(0.4)
            return {"state": "never", "said": (code, j)}
        own = s.own()
        job = make(test=True)
        case("a test run (and the watch step's preview) copies nothing", job.get("state") == "done" and s.own() == own, job)
        s.unplug()
        job = make()
        case("Make my reel with the drive unplugged is stopped with her line, and nothing is made or copied",
             job.get("state") == "problem" and job.get("problem") == AWAY and s.own() == own, job)
        s.plug(at="Kahuna remounted")
        job = make()
        now = s.own()
        case("plugged in: the reel is made, and the two pointed photos (only they) got their full copies in the vault's Photos folder, each the original byte for byte",
             job.get("state") == "done" and set(now) - set(own) == {"m1.jpg", "m2.jpg"} and now["m1.jpg"] == sha(src / "m1.jpg") and now["m2.jpg"] == sha(src / "m2.jpg"), (job, sorted(set(now) - set(own))))
        try:
            plan = json.loads((v / ".kit" / "reels" / "reel.json").read_text())["plan"]["photos"]
            paths = [x["path"] for x in plan]
        except (OSError, ValueError, KeyError):
            paths = []
        case("the reel was made from the vault's own copies, never from the drive", str(v / "Photos" / "m1.jpg") in paths and str(v / "Photos" / "m2.jpg") in paths and not any(str(s.kahuna) in x for x in paths), paths)
        s.unplug()
        job = make()
        case("made again with the drive unplugged: it works, from the copies", job.get("state") == "done" and s.own() == now, job)
        s.plug(at="Kahuna remounted")
    finally:
        s.stop()


def check_browser(s):
    """--chrome: the pages themselves, in a hidden Chrome of the test's own (never a visible window)."""
    group("in a browser: a preview that can't be used right now")
    V, P, arrange = mods()
    import chrome_drive
    v = s.vault()
    VQ = v.name.replace(" ", "%20")
    src = s.put(s.kahuna / "For the pages", {"b1.jpg": s.pic("b1"), "b2.jpg": s.pic("b2")})
    P.point(sorted(src.glob("*.jpg")), v)
    n1, n2 = s.n_pt("b1.jpg"), s.n_pt("b2.jpg")
    arrange.make_previews(v)
    # (v36 fix round) the vault's own reel page and designer below are the v35 pages, which lead to Your library since
    # v36 (posting_queue.vault_piece_to_library); the tests' switch keeps them for this check, as vault_page_check has
    s.env = dict(s.env, STUDIO_VAULT_EVERY_FOR_TESTS="1", STUDIO_VAULT_PIECES_FOR_TESTS="1")
    s.start()
    url = lambda path: "http://127.0.0.1:%d%s" % (s.port, path)  # noqa: E731
    try:
        with chrome_drive.Chrome(work=str(s.work), size=(1280, 1000)) as c:
            # --- See everything in it is the library page since v36 (Dec 1); Keep a copy and her "On Big Kahuna" are there
            c.open(url("/library"))
            # (v36 fix round) the library opens on Clips, and this library has none: wait for its counts, then Photos
            c.wait_for("/[0-9]/.test(document.getElementById('tPhotos').textContent)", 30)
            c.click("#tPhotos")
            tile = "#grid .t[data-n='%d']" % n1
            c.wait_for("!!document.querySelector(%s)" % json.dumps(tile), 10)
            c.js("document.querySelector(%s).scrollIntoView({block: 'center'})" % json.dumps(tile))
            # ours (v41 fix): the big photo is held back, as a slow computer makes it (its 1600 copy is made the first
            # time it is opened): GitHub's Mac pressed Keep a copy just as the photo came in, the button jumped
            # sideways under the press, and nothing was kept (job 150359383884)
            c.hold_requests(["*/kit-photo?*size=l*"])
            c.click(tile)
            c.wait_for("!document.getElementById('view').hidden", 5)
            case("See everything in it: a photo the vault points at has her button, Keep a copy, when it is opened", not c.js("document.getElementById('vkeep').hidden") and c.text("#vkeep").strip() == "Keep a copy", c.text("#vkeep"))
            c.wait_for("document.querySelectorAll('#vmedia img').length === 1", 5)
            before = {k: c.rect("#vkeep")[k] for k in ("x", "y")}
            own = s.own()
            c.mouse_move(*c.point("#vkeep"))
            c.mouse_press()
            let = c.let_go()
            c.wait_for("(function(i){ return !!i && i.complete && i.naturalWidth > 0; })(document.querySelector('#vmedia img'))", 30)
            after = {k: c.rect("#vkeep")[k] for k in ("x", "y")}
            case("the big photo arriving late moves nothing: Keep a copy stays exactly where it was",
                 let >= 1 and abs(before["x"] - after["x"]) < 1 and abs(before["y"] - after["y"]) < 1, (let, before, after))
            c.mouse_release()
            c.wait_for("document.getElementById('vkeep').hidden", 30)
            case("pressed: the line right there says a copy is kept, the button goes, and the copy is in the vault's Photos folder",
                 c.text("#vnote").strip() == P.OUR_WORDS["kept"] and set(s.own()) - set(own) == {"b1.jpg"}, (c.text("#vnote"), sorted(set(s.own()) - set(own))))
            # ours (v18 fix): the close button sits above the photo's stage, so a wide photo never covers it (GitHub's window did)
            case("the close button is drawn above the photo (a wide photo never covers the x)",
                 c.js("(function(){var x=getComputedStyle(document.getElementById('vx')).zIndex, s=getComputedStyle(document.querySelector('#view .vstage')).zIndex; return (parseInt(x)||0) > (parseInt(s)||0);})()") is True)
            c.click("#vx")
            s.unplug()
            c.reload()
            # (v36 fix round) the library opens on Clips, and this library has none: wait for its counts, then Photos
            c.wait_for("/[0-9]/.test(document.getElementById('tPhotos').textContent)", 30)
            c.click("#tPhotos")
            tile2 = "#grid .t[data-n='%d']" % n2
            c.wait_for("!!document.querySelector(%s + '.vaway')" % json.dumps(tile2), 15)
            case("unplugged: the other photo's preview is dimmed and wears the drive's name (On Big Kahuna); the one with a copy is not",
                 c.text(tile2 + " .atl").strip() == "On Big Kahuna" and not c.js("document.querySelector(%s).classList.contains('vaway')" % json.dumps(tile)), c.text(tile2 + " .atl"))
            c.js("document.querySelector(%s).scrollIntoView({block: 'center'})" % json.dumps(tile2))
            c.click(tile2)
            c.wait_for("!document.getElementById('view').hidden", 5)
            case("opened: her line, and no Keep a copy to press", c.text("#vnote").strip() == AWAY and c.js("document.getElementById('vkeep').hidden"), c.text("#vnote"))
            # --- the vault's reel page, the photos step
            c.open(url("/reel.html?kit=" + VQ + "&kind=photos"))
            c.wait_for("window.Reel && Reel.vaultPhotos && Reel.vaultPhotos.look().ready", 60)
            pick = "#all .pick[data-n='%d']" % n2
            c.wait_for("!!document.querySelector(%s + '.vaway')" % json.dumps(pick), 20)
            case("the vault's reel page: the unplugged photo's tile is dimmed with the drive's name on it",
                 c.js("document.querySelector(%s).dataset.at" % json.dumps(pick)) == "On Big Kahuna" and n2 in c.js("Reel.vaultPhotos.look().away"))
            before = c.count("#reel .tile")
            c.js("document.querySelector(%s).scrollIntoView({block: 'center'})" % json.dumps(pick))
            c.click(pick)
            c.wait_for("Reel.vaultPhotos.look().said !== ''", 10)
            case("a press on it says her line right over its row, and does not put it in the reel",
                 c.js("Reel.vaultPhotos.look().said") == AWAY and c.count("#reel .tile") == before
                 and c.js("(function(){ var m = document.querySelector('#all .vaway-say'), t = document.querySelector(%s); return !!m && m.nextElementSibling === t.parentNode; })()" % json.dumps(pick)),
                 (c.js("Reel.vaultPhotos.look().said"), c.count("#reel .tile"), before))
            ok = "#all .pick[data-n='%d']" % n1
            c.js("document.querySelector(%s).scrollIntoView({block: 'center'})" % json.dumps(ok))
            c.click(ok)
            c.wait_for("document.querySelectorAll('#reel .tile').length === %d" % (before + 1), 10)
            case("the photo whose copy is kept is picked like any other", c.count("#reel .tile") == before + 1, c.count("#reel .tile"))
            s.plug(at="Kahuna remounted")
            c.click(pick)
            c.wait_for("!document.querySelector(%s).classList.contains('vaway')" % json.dumps(pick), 20)
            case("plugged back in and pressed again: the tile is a plain tile again (the page read the states afresh)", n2 not in c.js("Reel.vaultPhotos.look().away"))
            s.unplug()
            # --- the carousel designer's tray
            c.open(url("/design.html?kit=" + VQ))
            c.wait_for("window.Designer && Designer.st && Designer.vaultTray && Designer.vaultTray.look().ready", 60)
            th = "#thumbs .th[data-n='%d']" % n2
            c.wait_for("!!document.querySelector(%s + '.vaway')" % json.dumps(th), 20)
            blocks = c.js("JSON.stringify(Designer.st.blocks || Designer.S && Designer.S.blocks || [])")
            c.js("document.querySelector(%s).scrollIntoView({block: 'center'})" % json.dumps(th))
            c.click(th)
            c.wait_for("Designer.vaultTray.look().said !== ''", 10)
            case("the carousel designer's tray: the same dimmed tile, and a press says her line instead of putting it on a slide",
                 c.js("Designer.vaultTray.look().said") == AWAY and c.js("JSON.stringify(Designer.st.blocks || Designer.S && Designer.S.blocks || [])") == blocks, c.js("Designer.vaultTray.look().said"))
            s.plug(at="Kahuna remounted")
    finally:
        s.stop()


def check_words(s, scripts):
    group("her words, whole")
    V, P, arrange = mods()
    pack = None
    for r in (ROOT / "reference-private", ROOT.parent / "hf-tools" / "reference-private"):
        for f in sorted(r.glob("nicole-handoff-v35-*/*/UPDATE-v35.md")):
            pack = f
    if pack is None:
        skip("her v35 notes are not on this computer: her lines are not compared with them")
    else:
        hers = pack.read_text(encoding="utf-8")
        case("This one's on Big Kahuna. Plug it in to use it. / Getting it from iCloud · 40% / Getting 3 clips from iCloud / "
             "This one's in iCloud. Connect to the internet to use it. / Keep a copy: each is in her notes word for word",
             all(x in hers for x in (P.WORDS["away"].format(drive="Big Kahuna"), P.WORDS["cloud_getting"].format(n=40), P.WORDS["cloud_many"].format(n=3),
                                     P.WORDS["cloud_offline"], P.WORDS["keep"])))
    ours = " ".join(list(P.OUR_WORDS.values()) + list(P.WORDS.values()))
    case("no line of ours says 'your assistant' or 'Claude'", "your assistant" not in ours.lower() and "claude" not in ours.lower())
    src = (scripts / "vault_points.py").read_text(encoding="utf-8")
    case("the Photos app's library and a phone are not read (direction only): nothing in the script names either", "photoslibrary" not in src.lower() and "PhotoKit" not in src)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--port", type=int, default=9981)
    ap.add_argument("--work")
    ap.add_argument("--chrome", action="store_true", help="also the pages themselves, in a hidden Chrome")
    ap.add_argument("--scripts", help="another copy of the scripts folder to test (for taking a guard out and seeing its check fail)")
    a = ap.parse_args()
    if not Path("/usr/bin/sips").exists():
        skip("the pretend photos are drawn with the Mac's own sips: nothing to run on this computer")
        return 0
    if a.port in (8790, 8791, 8792, 8799):
        print("STOP: that port is the real Assistant's.")
        return 2
    work = Path(a.work).resolve() if a.work else Path(tempfile.mkdtemp(prefix="hf-vault-points-", dir="/private/tmp")).resolve()
    if Path("/private/tmp") not in work.parents:
        print("STOP: --work must be under /private/tmp.")
        return 2
    scripts = Path(a.scripts).resolve() if a.scripts else core.SCRIPTS
    work.mkdir(parents=True, exist_ok=True)
    (work / "home").mkdir(exist_ok=True)
    os.environ.update(STUDIO_HOME=str(work / "one" / "studio"), STUDIO_NO_WINDOWS_FOR_TESTS="1", HOME=str(work / "home"),
                      STUDIO_DRIVES_FOR_TESTS=str(work / "drives.json"), STUDIO_CLOUD_FOR_TESTS=str(work / "cloud.json"),
                      STUDIO_PICK_FOLDER_FOR_TESTS=str(work / "nothing picked"))
    os.environ.pop("STUDIO_VAULT_USE_STOP_FOR_TESTS", None)
    sys.path.insert(0, str(scripts))
    s = World(work, a.port, scripts)
    s.kahuna.mkdir(parents=True)
    s.write_cloud()
    try:
        s.fake(s.target, "Fake beach", 8)
        s.fake(s.target, "Other farm", 9)
        s.write_drives()
        code, out = s.cmd("vault.py", "ensure")
        if code != 0:
            raise RuntimeError("vault.py ensure: " + out[-300:])
        case("this run is on a scratch home, pretend drives and a pretend cloud", str(s.studio).startswith(str(work)) and os.environ["STUDIO_DRIVES_FOR_TESTS"].startswith(str(work)))
        s.note()
        src = check_point(s)
        n, row = check_previews(s, src)
        src = check_away(s, src, n, row)
        check_use(s, src)
        nd = check_changed(s)
        check_keep(s, nd)
        check_out(s)
        check_unreadable(s)
        check_cloud(s)
        check_videos(s)
        check_routes(s)
        check_make(s)
        if a.chrome:
            import chrome_drive
            if chrome_drive.find_chrome():
                check_browser(s)
            else:
                skip("the pages in a browser: no Chrome on this computer")
        else:
            skip("the pages in a browser: run with --chrome (under the one-Chrome-at-a-time lock and tests/guard.py 3000)")
        check_words(s, scripts)
        s.untouched("everything")
    finally:
        s.stop()
        if not a.work and not core.FAILED:
            shutil.rmtree(work, ignore_errors=True)
    print(f"\n{core.COUNT[0] - len(core.FAILED)} of {core.COUNT[0]} passed" + (f"; FAILED: {len(core.FAILED)}" if core.FAILED else ""))
    for f in core.FAILED:
        print("  FAILED: " + f)
    return 1 if core.FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
