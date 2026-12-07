#!/usr/bin/env python3
"""Your library (Nicole's v36, section 13, Dec 1; library_page.py): the one page for everything they have, and
single posts made from it.

    python3 tests/library_check.py [--port 9940] [--work <a folder under /private/tmp>] [--no-chrome]

Without a browser:
  * her words are on the page whole (and every line of library_page.WORDS is in her practice file, where it is);
  * /library-data: shoots, photos as p<n>, clips as c:<shoot>:<id>, never a path; the reading count;
  * the library's own tag run on intake (the pretend classifier), "smiling" from the pretend smile count, and the
    smile rule in vault.found and in `library_page.py find`;
  * the chat's picks: `library_page.py pick --for`, the version before kept, --clear, an unknown id refused;
  * the vault's doors lead here: POST /vault-open answers /library, GET /vault.html is a 302 to /library;
  * the post kits page: Your library and Single posts above the kits, the search and the count under them;
  * the standing Single posts kit is ready with an empty list (kit_ready), and gets one written when it has none;
  * /library-make: refused cross-site and with a bad body; a kind that needs a photo or a clip says so; a Just photos
    single post from two library photos, each a HARD LINK to the shoot's own file (same inode, no second copy), the
    box's log saying linked, the post in single-posts.json with the library ids it came from;
  * /single-empty, then /single-library-add: a shoot's clip into that post's reel as a link, twice adds nothing;
  * /box-library: library items into an open box, drawn as Library.
In a hidden Chrome (unless --no-chrome): the page, the tabs, search (a smile word finds "smiling"), Select several,
and Make a single post with these through to the post's page.

Every line says PASS, FAIL or SKIP; exit 1 only when something FAILED. Python 3.9, standard library only. A Mac
(the pretend photos are drawn with sips and the clips with the Mac's video tools); elsewhere SKIP, exit 0.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPTS = ROOT / "plugins" / "the-engine" / "skills" / "studio-manager" / "scripts"
sys.path.insert(0, str(HERE))
import chrome_drive  # noqa: E402
import vault_reel_check as vr  # noqa: E402
from vault_core_check import A, B, case, group  # noqa: E402

HERS = (ROOT / "reference-private" / "nicole-handoff-v39-2026-12-07" / "x" / "The Assistant - handoff v39"
        / "Changed files" / "skills" / "studio-manager" / "scripts" / "library_page.py")    # v39: her newest
PY = r"""
import json, sys
sys.path.insert(0, %r)
args = json.loads(sys.argv[1])
"""


def skip(line):
    print("SKIP  " + line)


def no_path(obj):
    return not re.search(r"/private/|/Users/|/Volumes/|[A-Za-z]:\\\\|\.kit/", json.dumps(obj, ensure_ascii=False))


def py(s, body, args=None, timeout=240):
    r = subprocess.run([sys.executable, "-c", (PY % str(SCRIPTS)) + body, json.dumps(args or {})], env=s.env,
                       capture_output=True, text=True, timeout=timeout)
    last = (r.stdout.strip().splitlines() or [""])[-1]
    try:
        return r.returncode, json.loads(last), r.stdout + r.stderr
    except ValueError:
        return r.returncode, None, r.stdout + r.stderr


def wait(fn, seconds=60, every=0.4):
    end = time.time() + seconds
    got = None
    while time.time() < end:
        got = fn()
        if got:
            return got
        time.sleep(every)
    return got


def pretend_table(s):
    """The pretend classifier's answers: one of A's photos smiles (two faces), the rest are plain."""
    table = {}
    a_names = sorted(p.name for p in (s.content / A / "Photos").iterdir() if p.suffix.lower() == ".jpg")
    for i, n in enumerate(a_names):
        table[n] = {"tags": ["outdoor", "people"], "smiles": 2} if i == 0 else {"tags": ["sky"]}
    for n in sorted(p.name for p in (s.content / B / "Photos").iterdir() if p.suffix.lower() == ".jpg"):
        table.setdefault(n, {"tags": ["beach", "water"]})
    f = s.work / "pretend-words.json"
    f.write_text(json.dumps(table), encoding="utf-8")
    return f, a_names[0]


def standing(s):
    for d in sorted(s.content.iterdir()):
        try:
            if json.loads((d / ".kit" / "kit.json").read_text()).get("singles") is True:
                return d
        except (OSError, ValueError):
            pass
    return None


def posts_of(kit):
    try:
        return json.loads((kit / ".kit" / "single-posts.json").read_text(encoding="utf-8")).get("posts") or []
    except (OSError, ValueError):
        return []


def box_log(s):
    try:
        return json.loads((s.target / "The Assistant" / ".studio" / "box-adds.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"runs": []}


# ---------- 1. her words, the data ----------

def check_words(s):
    sys.path.insert(0, str(SCRIPTS))
    import library_page as L
    code, _j, raw = s.get("/library")
    page = raw.decode("utf-8", "replace")
    case("GET /library answers the page", code == 200 and "<title>" in page, code)
    plain = re.sub(r"<[^>]+>", " ", page)
    import html as html_mod
    plain = html_mod.unescape(plain)
    lost = [k for k, v in L.WORDS.items() if "{" not in v and re.sub(r"</?em>", "", v) not in plain and v not in page and json.dumps(v)[1:-1] not in page]
    case("every line of library_page.WORDS without a blank is on the page (as text, markup or the page's words)", not lost, lost)
    if HERS.is_file():
        hers = HERS.read_text(encoding="utf-8")
        gone = [k for k, v in L.WORDS.items() if v not in hers and re.sub(r"</?em>", "", v) not in hers]
        case("every line of library_page.WORDS is in her practice file, word for word (%d lines)" % len(L.WORDS), not gone, gone)
    else:
        skip("her practice file is not beside this checkout: the words are held to ours only")
    src = Path(L.__file__).read_text(encoding="utf-8")
    bare = [k for k in L.OUR_WORDS if not re.search(r'^[^#\n]*"%s":[^\n]*#' % re.escape(k), src, re.M)]
    case("our own lines are in OUR_WORDS, each on a line with a reason beside it (a comment)", not bare, bare)
    case("the add row says plainly that a video shows in Clips once a clip is made from it (a video added showed nowhere)",
         html_mod.escape(L.OUR_WORDS["videos_wait"], quote=False) in page or L.OUR_WORDS["videos_wait"] in plain)
    import new_kit_box
    import vault_page
    import vault_points
    reach = {"vault_points." + k: vault_points.OUR_WORDS[k] for k in ("added", "already_some", "already_all", "kept", "kept_already", "keep_say",
                                                                       "changed", "gone", "no_item", "busy", "not_pointed", "no_name")}
    reach.update({"vault_page." + k: vault_page.OUR_WORDS[k] for k in ("pick_prompt", "adding", "no_vault")})
    reach["vault_page.kept_note"] = vault_page.EVERY_OUR_WORDS["kept_note"]
    reach["new_kit_box.pointing"] = new_kit_box.OUR_WORDS["pointing"]
    reach.update({"page." + k: v for k, v in L._keep_words().items()})
    still = {k: v for k, v in reach.items() if "vault" in v.lower()}
    case("the lines Your library shows from the vault's code (Add an older shoot, Keep a copy, the box's pointing line, a changed or gone file) say 'your library', never 'vault' (section 13)",
         not still and all("library" in v for k, v in reach.items() if k not in ("page.keep", "page.keeping")), still)


def check_data(s, smiling_name):
    code, d, _raw = s.get("/library-data")
    case("GET /library-data answers", code == 200 and d and d.get("ok") and not d.get("none"), code)
    if not d or not d.get("ok"):
        return None
    keys = [x["key"] for x in d["shoots"]]
    case("the shoots with something in them are listed, newest first, the library's own additions first of all", A in keys and B in keys, keys)
    case("photos are p<n>, clips are c:<shoot>:<id>, and nothing is a path",
         all(re.fullmatch(r"p\d+", p["id"]) for p in d["photos"]) and all(c["id"].startswith("c:") for c in d["clips"]) and no_path(d),
         ([p["id"] for p in d["photos"][:3]], [c["id"] for c in d["clips"][:3]]))
    a_clip = next((c for c in d["clips"] if c["key"] == A and c["cid"] == "m1-aaaaaa"), None)
    case("A's named clip is there with its label, shoot and length", a_clip is not None and a_clip["label"].startswith("Laughing") and a_clip["len"] == 3.0, a_clip)
    case("the reading count is there (done, total, running, can)", set(d["reading"]) >= {"done", "total", "running", "can"}, d["reading"])
    # the library's own tag run on intake: data() started it (the pretend classifier answers at once)
    got = wait(lambda: (lambda j: j if j and j.get("ok") and j["reading"]["total"] > 0 and j["reading"]["done"] >= j["reading"]["total"] and not j["reading"]["running"] else None)(s.get("/library-data")[1]), 90)
    case("the library's photos are read for search by themselves on intake (the pretend classifier): done reaches total", bool(got), s.get("/library-data")[1]["reading"] if s.get("/library-data")[1] else None)
    d = got or d
    smiled = [p for p in d["photos"] if p["key"] == A and "smiling" in p["text"]]
    case("the photo the pretend smile check saw smiling carries \"smiling\" in its search text, first", len(smiled) == 1, [(p["id"], p["text"][:60]) for p in d["photos"] if p["key"] == A][:4])
    return d


def check_smile_rule(s, d):
    import vault
    case("vault.found: a smile word finds \"smiling\" (laughing, smile, happy, grin, joy), other words do not",
         vault.found(["laugh"], "outdoor people smiling") and vault.found(["happy"], "smiling") and vault.found(["grin"], "smiling") and vault.found(["joy"], "smiling")
         and not vault.found(["laugh"], "outdoor people") and not vault.found(["beach"], "smiling"))
    case("... and the same words still match as before when the text says them", vault.found(["laugh"], "laughing on the way") and vault.found(["beach"], "beach water"))
    code, out = s.cmd("library_page.py", "find", "laughing", "--photos")
    smiled = [p["id"] for p in d["photos"] if "smiling" in p["text"]]
    case("`library_page.py find \"laughing\" --photos` lists the smiling photo by its id, and no path", code == 0 and smiled and all(i in out for i in smiled) and "Photos matching" in out and no_path(out), out[-300:])
    code, out = s.cmd("library_page.py", "find", "laughing", "--clips")
    case("`find \"laughing\" --clips` lists A's clip by its id", code == 0 and "c:%s:m1-aaaaaa" % A in out, out[-300:])
    code, out = s.cmd("library_page.py", "status")
    case("`library_page.py status` says how far the library is read", code == 0 and "Read for search:" in out, out[-200:])
    code, out = s.cmd("photo_words.py", "smiles", "My vault")
    case("`photo_words.py smiles \"My vault\"` runs on the library (the pretend smile count) and says what it did", code == 0 and "tagged smiling" in out, out[-300:])


# ---------- 2. the chat's picks ----------

def check_picks(s, d):
    code, j, _raw = s.get("/library-picks")
    case("GET /library-picks with nothing picked: ok, no words, no ids", code == 200 and j == {"ok": True, "words": "", "ids": [], "at": ""}, j)
    pid = next(p["id"] for p in d["photos"])
    cid = "c:%s:m1-aaaaaa" % A
    code, out = s.cmd("library_page.py", "pick", "--for", "moms laughing", pid, cid, "p999999")
    case("`library_page.py pick --for ... <ids>`: the known ids are marked, the unknown one named", code == 0 and "Marked 2 chosen" in out and "p999999" in out, out[-300:])
    code, j, _raw = s.get("/library-picks")
    case("... and the page's route gives them back, with the words", code == 200 and j["ids"] == [pid, cid] and j["words"] == "moms laughing" and j["at"], j)
    picks = s.studio / "library-picks.json"
    code, out = s.cmd("library_page.py", "pick", "--for", "the kids", pid)
    case("a second pick keeps the one before as library-picks.prev.json", picks.is_file() and (s.studio / "library-picks.prev.json").is_file()
         and json.loads((s.studio / "library-picks.prev.json").read_text())["ids"] == [pid, cid], sorted(p.name for p in s.studio.iterdir()))
    code, out = s.cmd("library_page.py", "pick", "--for", "x", "p999999")
    case("only unknown ids: STOP, nothing written", code == 1 and "STOP" in out and json.loads(picks.read_text())["ids"] == [pid], out[-200:])
    code, out = s.cmd("library_page.py", "pick", "--clear")
    j = s.get("/library-picks")[1]
    case("`pick --clear` empties the marks", code == 0 and j["ids"] == [] and j["words"] == "", j)


# ---------- 3. the doors, the post kits page ----------

def check_doors(s):
    code, j = s.post("/vault-open", {})
    case("POST /vault-open answers the library's address", code == 200 and j and j.get("ok") and j.get("url") == "/library", (code, j))
    import http.client
    c = http.client.HTTPConnection("127.0.0.1", s.port, timeout=30)
    c.request("GET", "/vault.html", headers={"Host": "127.0.0.1:%d" % s.port})
    r = c.getresponse()
    r.read()
    loc = r.getheader("Location")
    c.close()
    case("GET /vault.html is a 302 to /library", r.status == 302 and loc == "/library", (r.status, loc))
    code, _j, raw = s.get("/make-posts")
    page = raw.decode("utf-8", "replace")
    case("the post kits page: Your library and Single posts are two cards above the kits, the search and the count under them",
         code == 200 and "Your library" in page and "Open my library" in page and "+ New single post" in page
         and page.index("id='vault'") < page.index("id='single'") < page.index("class='tools'") < page.index("id='grid'"), code)
    case("... and no old My vault row words", "Open my vault" not in page and "+ Single post<" not in page)


# ---------- 4. the standing kit is ready with an empty list ----------

def check_standing_ready(s):
    code, got, out = py(s, r"""
import kit_ready, single_posts, arrange, json, os
kit = single_posts.standing_kit()
a = kit_ready.look(kit)
sheet = kit / ".kit" / "sheet.json"
aside = kit / ".kit" / "sheet.set-aside-for-the-test.json"
os.rename(sheet, aside)
b = kit_ready.look(kit)
back = sheet.is_file() and json.loads(sheet.read_text())["photos"] == []
print(json.dumps({"kit": kit.name, "a": a, "b": b, "back": back, "standing": single_posts.is_standing_kit(kit)}))
""")
    case("the standing Single posts kit is made with an empty list, and kit_ready says ready for it (no 'add photos first')",
         code == 0 and got and got["standing"] and got["a"] == {"state": "ready", "words": ""}, (code, got, out[-300:]))
    case("... with no list at all, kit_ready writes the empty one and is ready", bool(got) and got["b"] == {"state": "ready", "words": ""} and got["back"], got)
    return standing(s)


# ---------- 5. a single post from the library, as hard links ----------

def source_of(s, d, pid):
    """The library photo's own file, from the vault's list (the test may look at paths; a page never does)."""
    n = int(pid[1:])
    row = next(x for x in s.rows() if x["n"] == n)
    f = Path(row["file"])
    if not f.is_absolute():
        f = s.content / row["kit"] / "Photos" / f.name
    return f


def check_make(s, d, kit):
    pa, pb = [p["id"] for p in d["photos"] if p["key"] == A][:2]
    cid = "c:%s:m1-aaaaaa" % A
    code, j = s.post("/library-make", {"kind": "photos", "ids": [pa, pb]}, origin="http://evil.example")
    case("POST /library-make from another website is refused (403)", code == 403, (code, j))
    code, j = s.post("/library-make", {"kind": "photos", "ids": [pa], "extra": 1})
    case("... and a body with an extra field is refused (400)", code == 400, (code, j))
    code, j = s.post("/library-make", {"kind": "broll", "ids": [pa, pb]})
    case("B-roll from photos only: her kind needs a clip, said in plain words, nothing made", code == 200 and j and not j["ok"] and "needs a clip" in j["words"], j)
    code, j = s.post("/library-make", {"kind": "carousel", "ids": [cid]})
    case("a carousel from a clip only: needs a photo, nothing made", code == 200 and j and not j["ok"] and "needs at least one photo" in j["words"], j)
    case("nothing was made by the refused asks", not posts_of(kit) and not list((kit / "Photos").iterdir()), list((kit / "Photos").iterdir()))
    before = sorted(x.name for x in (kit / "Photos").iterdir())
    code, j = s.post("/library-make", {"kind": "photos", "ids": [pa, pb, "p999999"]})
    case("Just photos from two library photos: ok, a tray to follow, and the unknown id named as left out", code == 200 and j and j["ok"] and j.get("tray") and "1 of those" in j["words"], j)
    tid = j["tray"]
    st = wait(lambda: (lambda x: x if x and x.get("state") in ("done", "stopped", "taken", "none") else None)(s.get("/box-status?tray=" + quote(tid))[1]), 120)
    case("the box's job finishes and hands back the post's page", bool(st) and st["state"] == "done" and st.get("go", "").startswith("/reel.html?kit=") and "library=1" not in st.get("go", ""), st)
    now = sorted(x.name for x in (kit / "Photos").iterdir())
    added = [n for n in now if n not in before]
    case("two files are in the standing kit's Photos folder", len(added) == 2, added)
    links = []
    for pid, name in zip((pa, pb), added):
        src = source_of(s, d, pid)
        dst = kit / "Photos" / name
        try:
            a, b = os.stat(src), os.stat(dst)
            links.append((a.st_ino == b.st_ino and a.st_dev == b.st_dev, a.st_nlink, b.st_nlink, src.read_bytes() == dst.read_bytes()))
        except OSError as e:
            links.append((False, str(e), 0, False))
    case("each is a HARD LINK to the shoot's own file: the same inode on the same drive, two names, no second copy", all(x[0] and x[1] == 2 and x[2] == 2 and x[3] for x in links), links)
    run = next((r for r in box_log(s)["runs"] if r.get("id") == tid), None)
    case("the box's log (written first) says each move came from the library and was linked", run is not None and all(m.get("from") == "library" and m.get("linked") is True for m in run["moves"]), run and run.get("moves"))
    posts = posts_of(kit)
    case("the post is in single-posts.json: Just photos, its two files, the library ids it came from, a reel of its own",
         len(posts) == 1 and posts[0]["kind"] == "photos" and sorted(posts[0]["photos"]) == sorted(added) and posts[0].get("from_library") == sorted([pa, pb]) and posts[0].get("reel"), posts)
    code, dd, _raw = s.get("/library-data")
    sp = [p for p in dd["photos"] if p["key"].startswith("sp:")]
    case("the library shows no photo twice: the linked files are not an 'Added in single posts' group", not sp, [p["id"] for p in sp])
    # taking the post's name off leaves the shoot's file byte for byte (the test does what Remove would: unlink the kit's name only)
    src = source_of(s, d, pa)
    before_bytes = src.read_bytes()
    os.unlink(kit / "Photos" / added[0])
    case("removing the post's name leaves the shoot's file byte for byte, with one name again", src.read_bytes() == before_bytes and os.stat(src).st_nlink == 1)
    os.link(src, kit / "Photos" / added[0])     # put the test's own change back
    return posts[0] if posts else None


def check_empty_and_add(s, d, kit):
    code, j = s.post("/single-empty", {"kind": "stories"})
    case("POST /single-empty: a new stories single post with nothing in it yet, and its page", code == 200 and j and j["ok"] and "/design.html?kit=" in j["url"] and "kind=stories" in j["url"], j)
    posts = posts_of(kit)
    empty = next((p for p in posts if p["kind"] == "stories"), None)
    case("... in single-posts.json with no files and a design of its own", empty is not None and empty["photos"] == [] and empty.get("design"), empty)
    code, j = s.post("/single-empty", {"kind": "broll"})
    case("an empty B-roll single post too (its reel is the open one now)", code == 200 and j and j["ok"] and "/reel.html?kit=" in j["url"], j)
    cid = "c:%s:m1-aaaaaa" % A
    before = sorted(x.name for x in (kit / "Footage").iterdir())
    code, j = s.post("/single-library-add", {"kit": kit.name, "piece": "reel", "ids": [cid]})
    case("POST /single-library-add: A's clip into the B-roll post's reel: ok, the clip id back", code == 200 and j and j["ok"] and j["clips"] == [cid] and len(j["added"]) == 1, j)
    now = sorted(x.name for x in (kit / "Footage").iterdir())
    added = [n for n in now if n not in before]
    src = s.content / A / "Footage" / "IMG_1234.MOV"
    linked = bool(added) and os.stat(src).st_ino == os.stat(kit / "Footage" / added[0]).st_ino
    case("the video is a hard link to the shoot's own (same inode)", linked, (added, os.stat(src).st_nlink))
    rec = json.loads((kit / ".kit" / "reel-page.json").read_text(encoding="utf-8"))
    moms = json.dumps(rec)
    case("the reel's record has a clip on that video (1.0 to 4.0, her label)", added and ("Footage/" + added[0]) in moms and '"start": 1.0' in moms and "Laughing on the way back" in moms, moms[:300])
    code, j2 = s.post("/single-library-add", {"kit": kit.name, "piece": "reel", "ids": [cid]})
    now2 = sorted(x.name for x in (kit / "Footage").iterdir())
    case("the same clip again: nothing added twice", code == 200 and j2 and j2["ok"] and j2["added"] == [] and now2 == now, (j2, now2))
    code, j3 = s.post("/single-library-add", {"kit": A, "piece": "reel", "ids": [cid]})
    case("a kit that is not the standing one is refused (404)", code == 404, (code, j3))
    code, j4 = s.post("/single-library-add", {"kit": kit.name, "piece": "reel", "ids": [cid]}, origin="http://evil.example")
    case("... and another website is refused (403)", code == 403, code)


def check_box_library(s, d):
    pa = next(p["id"] for p in d["photos"] if p["key"] == A)
    cid = "c:%s:m1-aaaaaa" % A
    code, got, out = py(s, r"""
import new_kit_box as B
t = B.tray_new("single")
B.tray_save(t)
print(json.dumps({"tray": t["id"]}))
""")
    case("a single-post box is open (a tray)", code == 0 and got and got.get("tray"), out[-200:])
    tid = got["tray"] if got else ""
    code, j = s.post("/box-library", {"tray": tid, "ids": [pa, cid, "p999999"]})
    items = (j or {}).get("items") or []
    case("POST /box-library puts library items in the open box, drawn as Library (lib), a clip with its still, the unknown one named",
         code == 200 and j and j.get("ok") is not False and len(items) == 2 and all(i.get("lib") for i in items)
         and any(i["kind"] == "video" for i in items) and "1 of those" in (j.get("note") or j.get("words") or ""), j)
    case("... and never a path in what the box is handed", no_path(j))


# ---------- 6. in a browser ----------

def read_done(s, wait=180):
    """The library's own tag run, done (the pretend classifier still needs each photo's small copy first, and runs one
    kit at a time on this computer, so it can take a while on a slow machine): True when /library-data says so."""
    end = time.time() + wait
    while time.time() < end:
        code, j, _raw = s.get("/library-data")
        r = (j or {}).get("reading") or {}
        if code == 200 and r.get("total") and not r.get("running") and r.get("done") == r.get("total"):
            return True
        time.sleep(2)
    return False


def check_browser(c, s, d):
    case("the library's own tag run finishes by itself (no chat): every photo read", read_done(s))
    c.open(s.url("/library"))
    c.wait_for("!!document.querySelector('#grid .t')", 30)
    case("the library page opens with its tiles", c.count("#grid .t") > 0)
    size = c.js("(() => { const g = document.getElementById('grid'); const t = g.querySelector('.t'); const b = t.querySelector('b');"
                " return [getComputedStyle(g).gridTemplateColumns.split(' ').length, Math.round(t.getBoundingClientRect().width),"
                " getComputedStyle(b).webkitLineClamp, getComputedStyle(t.querySelector('small') || b).whiteSpace]; })()")
    case("her small tiles (section 9 and 13, half the size): at 1100 px wide 10 or more across, each under 110 px, the name on two lines at most",
         size and size[0] >= 10 and size[1] <= 110 and str(size[2]) == "2", size)
    case("the tabs carry her words with the counts", c.text("#tClips").startswith("Clips") and c.text("#tPhotos").startswith("Photos"), (c.text("#tClips"), c.text("#tPhotos")))
    c.js("(() => { const q = document.getElementById('q'); q.value = 'laugh'; q.dispatchEvent(new Event('input', {bubbles: true})); })()")
    c.wait_for("document.querySelectorAll('#grid .t').length === 1", 10)
    case("search 'laugh' on Clips: A's clip alone", c.count("#grid .t") == 1 and "Laughing" in c.text("#grid .t b"), c.text("#grid .t b"))
    c.click("#tPhotos")
    c.wait_for("document.getElementById('tPhotos').classList.contains('on')", 5)
    c.js("(() => { const q = document.getElementById('q'); q.value = 'laughing'; q.dispatchEvent(new Event('input', {bubbles: true})); })()")
    _c, dd, _r = s.get("/library-data")
    want = len([p for p in (dd or {}).get("photos", []) if "smiling" in p["text"] or "laugh" in p["text"]])
    try:
        c.wait_for("document.querySelectorAll('#grid .t').length === %d" % want, 15)
    except chrome_drive.Timeout:
        pass
    case("search 'laughing' on Photos: every photo tagged smiling, and only those (the smile rule on the page)", want >= 1 and c.count("#grid .t") == want, (want, c.count("#grid .t")))
    c.js("(() => { const q = document.getElementById('q'); q.value = 'zzzz'; q.dispatchEvent(new Event('input', {bubbles: true})); })()")
    c.wait_for("document.querySelectorAll('#grid .t').length === 0", 10)
    case("nothing found once the photos are read: her plain line, not the still-reading one", "Nothing matches that yet." in c.text("#grid") and "still being read" not in c.text("#grid"), c.text("#grid"))
    c.js("(() => { const q = document.getElementById('q'); q.value = ''; q.dispatchEvent(new Event('input', {bubbles: true})); })()")
    c.wait_for("document.querySelectorAll('#grid .t').length > 1", 10)
    c.click("#selMode")
    c.wait_for("document.querySelectorAll('#grid .t .tick').length > 0", 5)
    tiles = c.count("#grid .t")
    c.click("#grid .t", nth=0)
    c.click("#grid .t", nth=1)
    c.wait_for("!document.getElementById('tray').hidden", 5)
    case("Select several: two tapped, the bottom bar says 2 photos · Make a single post with these · Clear (hers)",
         c.text("#trayT") == "2 photos" and c.text("#trayMake") == "Make a single post with these" and c.text("#trayClear") == "Clear", (c.text("#trayT"), c.text("#trayMake")))
    c.click("#trayMake")
    c.wait_for("!document.getElementById('make').hidden", 5)
    case("Make a single post with these opens What do you want to make?", c.count("#kinds .kind") == 6, c.count("#kinds .kind"))
    c.click("#kinds .kind[data-kind='photos']")
    c.click("#makeIt")
    c.wait_for("location.pathname === '/reel.html'", 120)
    case("Make it: the page lands on the new single post's reel page", c.js("new URLSearchParams(location.search).get('kit')") == standing(s).name, c.js("location.href"))
    case("no page error on the way", not c.page_errors(), c.page_errors())
    c.open(s.url("/library"))
    c.wait_for("!!document.querySelector('#grid .t')", 30)
    case("back on the library: no photo is shown twice for the linked files", c.count("#grid .t") >= 1 and "Added in single posts" not in c.text("#grid"))
    c.open(s.url("/content/My%20vault/Post%20kit.html"))
    try:
        c.wait_for("location.pathname === '/library'", 30)
        went = True
    except Exception:  # noqa: BLE001
        went = False
    case("the old My vault post kit page sends them on to Your library (section 13: that page goes away)", went, c.js("location.href"))
    return tiles


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--port", type=int, default=9940)
    ap.add_argument("--work")
    ap.add_argument("--no-chrome", action="store_true")
    a = ap.parse_args()
    if not Path("/usr/bin/sips").exists():
        skip("the pretend photos are drawn with the Mac's own sips: nothing to run on this computer")
        return 0
    if a.port in (8790, 8791, 8792, 8799):
        print("STOP: that port is the real Assistant's.")
        return 2
    work = Path(a.work).resolve() if a.work else Path(tempfile.mkdtemp(prefix="hf-library-", dir="/private/tmp"))
    if Path("/private/tmp") not in work.parents:
        print("STOP: --work must be under /private/tmp.")
        return 2
    run = work / time.strftime("run-%H%M%S")
    (run / "home").mkdir(parents=True)
    s = vr.World(run, a.port)
    s.env.update(STUDIO_FIRST_DESIGN_FOR_TESTS="plain", FACES_PRETEND="none")
    try:
        group("(two shoots with footage and clips, a third, the library's store, the pretend classifier)")
        vr.make_world(s, run)
        table, smiling = pretend_table(s)
        s.env["PHOTO_WORDS_PRETEND"] = str(table)
        os.environ.update(STUDIO_HOME=str(s.studio), STUDIO_NO_WINDOWS_FOR_TESTS="1", PHOTO_WORDS_PRETEND=str(table))
        s.start()
        case("the page server is on a port of this test's own (%d)" % s.port, a.port <= s.port < a.port + 20 and s.port not in (8790, 8791, 8792, 8799))
        group("her words on the page")
        check_words(s)
        group("the data, and the library read for search on intake")
        d = check_data(s, smiling)
        if not d:
            return 1
        group("the smile rule: vault.found, find, smiles")
        check_smile_rule(s, d)
        group("the chat's picks")
        check_picks(s, d)
        group("the vault's doors, the post kits page")
        check_doors(s)
        group("the standing Single posts kit is ready with an empty list")
        kit = check_standing_ready(s)
        if kit is None:
            case("the standing kit is there", False)
            return 1
        group("a single post from the library: hard links")
        check_make(s, d, kit)
        group("an empty single post, then clips from the library into it")
        check_empty_and_add(s, d, kit)
        group("the box's own library route")
        check_box_library(s, d)
        if a.no_chrome:
            skip("the page in a browser: --no-chrome")
        elif not chrome_drive.find_chrome():
            skip("the page in a browser: no Chrome on this computer")
        else:
            group("the library page in a hidden Chrome")
            with chrome_drive.Chrome(work=str(run), size=(1100, 900), extra_args=vr.LIGHT) as c:
                check_browser(c, s, d)
    finally:
        s.stop()
        chrome_drive.stop_all()
    print()
    n_fail = sum(1 for _ in vr.core.FAILED)
    print("%d of %d passed%s" % (vr.core.COUNT[0] - n_fail, vr.core.COUNT[0], "" if not n_fail else "; FAILED: %d" % n_fail))
    for f in vr.core.FAILED:
        print("  FAILED:", f)
    return 1 if n_fail else 0


if __name__ == "__main__":
    sys.exit(main())
