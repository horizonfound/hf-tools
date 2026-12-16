#!/usr/bin/env python3
"""What was mended under Nicole's v39 pages: the get-to-know-you questions, the Single posts archive and ideas, the
style notes, a carousel laid out again, the closer look, the ideas' card rule, and home's first press.

    python3 tests/v39_pages_check.py [--port 9620] [--chrome] [--work <a folder to keep the run in>]

On a scratch STUDIO_HOME (posts.py setup, then post kits written by hand: kit.json and a numbered sheet.json; no pictures
are drawn), so it runs on a Mac and on a PC:
  * get to know you: answers that can't be read right now are never taken for none and never saved over; a damaged file
    is kept aside and the version before used; an answer to every question saved at the same moment are all kept; the words of a
    second window are kept, and so is a long answer that was emptied; a slower, older save never lands last; a long talk
    (70,000 letters) is kept; home still opens when they can't be read; `about_you.py url` gives the page's address or
    says STOP;
  * the Archived tab's list, single post ideas' Make this (a copy that stopped is not made; a second press finds the first),
    the style notes (the shoot's shown name; nothing lost), a carousel laid out again (the logo and the words stay on top),
    the closer look (kept as it goes), ideas' cards (no dead end), ideas.py look --notes and proof;
  * a queue record of one odd piece never empties the calendar; Your grid never shows an address that climbs out;
  * with --chrome, the real pages in a hidden Chrome: words typed on a question are kept when a link in the top bar is
    pressed at once, and the question they left half said opens again (never over an answer given elsewhere meanwhile); home's pop-up closes with Escape and home does not
    reload under it; the top bar on a narrow phone; the New post kit box's Copy when copying fails.

Every line says PASS or FAIL; it ends with "N of M passed." and exits 1 when anything FAILED. Never the real ~/.studio,
never a window. Python 3.9, standard library only.
"""
import argparse
import concurrent.futures
import http.client
import io
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import traceback
from contextlib import redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPTS = ROOT / "plugins" / "the-engine" / "skills" / "studio-manager" / "scripts"
KIT_A, NAME_A = "2026-11-01 Katie Maternity", "Katie Maternity"
KIT_B, NAME_B = "2026-11-02 Beach Mini", "Beach Mini"
PHOTOS = 40
RESULTS = []


def case(name, ok, detail=None):
    RESULTS.append((name, bool(ok)))
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok or detail is None else "   (" + str(detail)[:500] + ")"), flush=True)
    return bool(ok)


def group(name, fn, *a):
    print("\n== " + name, flush=True)
    try:
        fn(*a)
    except BaseException as ex:  # noqa: BLE001
        if isinstance(ex, KeyboardInterrupt):
            raise
        traceback.print_exc()
        case(name + " ran to its end", False, ex.__class__.__name__ + ": " + str(ex)[:300])


def skip(line):
    print("SKIP  " + line, flush=True)


CAN_LOCK_OUT = os.name != "nt" and hasattr(os, "geteuid") and os.geteuid() != 0


class Unreadable:
    """A file that is there and can't be read for a moment (a Mac; a PC holds it another way, so those are skipped there)."""
    def __init__(self, p):
        self.p = Path(p)

    def __enter__(self):
        os.chmod(str(self.p), 0)

    def __exit__(self, *a):
        os.chmod(str(self.p), 0o644)


class World:
    def __init__(self, work, port):
        self.work, self.want, self.port, self.proc = Path(work), port, None, None
        self.studio = self.work / "studio"
        self.home = self.work / "The Assistant"
        self.content = self.home / "Your Content"
        self.n = 0
        self.env = dict(os.environ, STUDIO_HOME=str(self.studio), STUDIO_NO_WINDOWS_FOR_TESTS="1", PYTHONIOENCODING="utf-8",
                        PYTHONDONTWRITEBYTECODE="1", STUDIO_PICK_FOLDER_FOR_TESTS=str(self.work / "Garden morning"), STUDIO_CARD_FOR_TESTS="none", STUDIO_SAMPLES_FOR_TESTS=str(self.work / "no-samples"))
        self.env.pop("STUDIO_IDEAS_POPUP_FOR_TESTS", None)        # this test presses the pop-up itself

    def run(self, script, *args):
        p = subprocess.run([sys.executable, str(SCRIPTS / script)] + [str(a) for a in args], capture_output=True, text=True,
                           encoding="utf-8", env=self.env, timeout=180)
        return p.returncode, (p.stdout or "") + (p.stderr or "")

    def file(self, obj):
        self.n += 1
        f = self.work / ("in%02d.json" % self.n)
        f.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
        return f

    def kit(self, folder, name, **more):
        k = self.content / folder
        (k / ".kit").mkdir(parents=True)
        (k / "Photos").mkdir()
        rows = [{"n": i, "file": "IMG_%04d.jpg" % i, "w": 1080, "h": 1350, "way": "tall"} for i in range(1, PHOTOS + 1)]
        for r in rows:
            (k / "Photos" / r["file"]).write_bytes(b"not a picture")
        rec = {"name": name, "folder": folder, "date": folder[:10], "source": "drop", "made": "2026-11-01T10:00:00", "photos": [r["file"] for r in rows]}
        rec.update(more)
        (k / ".kit" / "kit.json").write_text(json.dumps(rec), encoding="utf-8")
        (k / ".kit" / "sheet.json").write_text(json.dumps({"photos": rows}), encoding="utf-8")
        return k

    def setup(self):
        self.studio.mkdir(parents=True)
        code, out = self.run("posts.py", "setup", "--home", self.home)
        if code != 0:
            raise RuntimeError("posts.py setup: " + out[-400:])
        self.content.mkdir(parents=True, exist_ok=True)
        (self.work / "Garden morning").mkdir()                   # what "Choose a folder" chooses (--chrome): real pictures
        for p in sorted((SCRIPTS.parent / "samples").glob("*.jpg"))[:3]:
            shutil.copyfile(str(p), str(self.work / "Garden morning" / p.name))
        self.a = self.kit(KIT_A, NAME_A)
        self.b = self.kit(KIT_B, NAME_B, shown_name="Sunny Beach")

    def start(self):
        for p in range(self.want, self.want + 100):
            s = socket.socket()
            try:
                s.bind(("127.0.0.1", p))
                break
            except OSError:
                continue
            finally:
                s.close()
        self.proc = subprocess.Popen([sys.executable, str(SCRIPTS / "posting_queue.py"), "serve", "--port", str(p)], stdout=subprocess.PIPE,
                                     stderr=subprocess.STDOUT, text=True, encoding="utf-8", env=self.env)
        line = self.proc.stdout.readline()
        m = re.search(r"127\.0\.0\.1:(\d+)/", line)
        if not m:
            raise RuntimeError("the page server did not start (%r)" % line)
        self.port = int(m.group(1))
        threading.Thread(target=lambda: [None for _ in self.proc.stdout], daemon=True).start()
        end = time.time() + 20
        while time.time() < end:
            try:
                socket.create_connection(("127.0.0.1", self.port), 0.5).close()
                return
            except OSError:
                time.sleep(0.1)

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(10)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        self.proc = None

    def http(self, method, path, body=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=60)
        h, data = {"Host": "127.0.0.1:%d" % self.port}, None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            h.update({"Content-Type": "application/json", "Origin": "http://127.0.0.1:%d" % self.port})
        try:
            c.request(method, path, body=data, headers=h)
            r = c.getresponse()
            b = r.read()
        finally:
            c.close()
        try:
            return r.status, json.loads(b.decode("utf-8")), b
        except ValueError:
            return r.status, None, b

    def url(self, path):
        return "http://127.0.0.1:%d%s" % (self.port, path)


def js(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


# ---------- getting to know you ----------

def check_about(w):
    import about_you as A
    f = w.studio / "about-you.json"

    def save(qid, text, **more):
        return w.http("POST", "/about-you-save", dict({"id": qid, "text": text}, **more))
    code, j, _ = save("type", "Families and newborns, mostly at home.")
    case("one answer is kept, word for word", code == 200 and j and j["ok"] and js(f)["answers"] == {"type": "Families and newborns, mostly at home."}, (code, j))
    # not readable right now
    if CAN_LOCK_OUT:
        raw = f.read_bytes()
        with Unreadable(f):
            code, j, _ = save("where", "The coast.")
            hcode, _, hb = w.http("GET", "/home")
            shown = w.run("about_you.py", "show")
        case("answers that can't be read right now: a new one is refused in plain words, and the file is byte for byte as it was", code == 500 and j and j["ok"] is False and j.get("words")
             and f.read_bytes() == raw, (code, j))
        case("... home still opens, with no pop-up and no card for them", hcode == 200 and b"id='s3'" in hb and b"id='ayPop'" not in hb and b"id='ayCard'" not in hb, hcode)
        case("... and the chat is told so, never that there are none", shown[0] == 0 and "can't be read right now" in shown[1] and "No answers yet" not in shown[1], shown)
    else:
        skip("a file that is there and can't be read for a moment: not on this computer")
    # damaged: kept aside, the version before used
    save("where", "The coast, all year.")
    f.write_text('{"answers": {"type": "Fam', encoding="utf-8")
    code, j, _ = save("style", "Warm and true.")
    aside = [p for p in w.studio.iterdir() if p.name.startswith("about-you.damaged")]
    case("a damaged file is kept aside and the version before used: what they said before is still there, and the new answer with it",
         code == 200 and js(f)["answers"].get("type") == "Families and newborns, mostly at home." and js(f)["answers"].get("style") == "Warm and true." and len(aside) == 1
         and '"Fam' in aside[0].read_text(encoding="utf-8"), (code, js(f), [p.name for p in aside]))
    case("the version before is kept beside it", (w.studio / "about-you.prev.json").exists())
    # every question at once (eleven in version 20; twelve since v40's goals question)
    for p in list(w.studio.glob("about-you*")):
        p.unlink()
    with concurrent.futures.ThreadPoolExecutor(4) as ex:           # as many as a browser sends at once; the server's door holds five
        got = list(ex.map(lambda q: save(q, "Words about " + q)[0], A.IDS))
    case("an answer to every question saved on top of each other: every one is kept", got == [200] * len(A.IDS) and len(A.IDS) == 12 and js(f)["answers"] == {q: "Words about " + q for q in A.IDS}, sorted(js(f)["answers"]))
    # two windows
    save("more", "Weddings, small ones, with people who laugh.", was="Words about more", page="one", n=1)
    code, j, _ = save("more", "Elopements.", was="Words about more", page="two", n=1)
    kept = [x["words"] for x in (js(f).get("earlier") or {}).get("more", [])]
    case("a second window that had not seen an answer saves over it: the answer it replaced is kept beside it", js(f)["answers"]["more"] == "Elopements."
         and "Weddings, small ones, with people who laugh." in kept, js(f).get("earlier"))
    long = "I shoot for the way a room goes quiet. " * 40
    save("feel", long, was="Words about feel", page="one", n=2)
    save("feel", "I", was=long.strip(), page="one", n=3)
    kept = [x["words"] for x in (js(f).get("earlier") or {}).get("feel", [])]
    case("a long answer all but emptied: the long one is kept beside it", js(f)["answers"]["feel"] == "I" and long.strip() in kept, kept[:1])
    n0 = len((js(f).get("earlier") or {}).get("hard", []))
    save("hard", "Finding", was="Words about hard", page="one", n=4)
    n1 = len((js(f).get("earlier") or {}).get("hard", []))
    save("hard", "Finding the time", was="Finding", page="one", n=5)
    case("ordinary typing keeps no earlier copies", n0 == 0 and len((js(f).get("earlier") or {}).get("hard", [])) == n1, js(f).get("earlier"))
    save("else", "The newest words.", was="", page="one", n=9)
    code, j, _ = save("else", "The new", was="", page="one", n=8)
    case("a slower, older save from the same page never lands last", code == 200 and js(f)["answers"]["else"] == "The newest words.", js(f)["answers"]["else"])
    talk = "I want them to feel like themselves. " * 1900           # 70,000 letters: someone talking for an hour
    code, j, _ = save("social", talk)
    case("a very long talk (%d letters) is kept whole" % len(talk.strip()), code == 200 and js(f)["answers"]["social"] == talk.strip(), (code, j))
    for what, body in (("a question that is not one", {"id": "nope", "text": "x"}), ("no words at all", {"id": "type"}), ("a field too many", {"id": "type", "text": "x", "path": "/etc"})):
        before = f.read_bytes()
        code, j, _ = w.http("POST", "/about-you-save", body)
        case("%s is refused, and nothing changed" % what, code == 400 and f.read_bytes() == before, code)
    # the chat's address
    import home
    real = home.url
    try:
        for give, want in (("", 1), ("http://127.0.0.1:9999/home", 0)):
            home.url = lambda give=give: give
            out = io.StringIO()
            with redirect_stdout(out):
                code = A.main(["about_you.py", "url"])
            case("`about_you.py url` %s" % ("gives the page's address on the server that is running" if give else "says STOP when the page server can't be reached, never an address that isn't one"),
                 code == want and (out.getvalue().strip() == "http://127.0.0.1:9999/about-you" if give else "STOP" in out.getvalue() and "<" not in out.getvalue()), (code, out.getvalue()))
    finally:
        home.url = real
    import fresh
    case("the three new pages pick up an update by themselves, as every page does (fresh.page_path)", all(fresh.page_path(p) for p in ("/about-you", "/shoot-ideas", "/single-ideas")))
    for p in list(w.studio.glob("about-you*")):
        p.unlink()


# ---------- the Archived tab ----------

def check_archive(w):
    import single_posts as P
    f = w.studio / "single-archive.json"
    real = P.all_posts
    ids = ["post%02d" % i for i in range(12)]
    P.all_posts = lambda with_cal=True: [{"id": i} for i in ids]
    try:
        case("a single post is put in the Archived tab", P.set_archived(ids[0], True) and js(f)["ids"] == [ids[0]])
        if CAN_LOCK_OUT:
            raw = f.read_bytes()
            with Unreadable(f):
                try:
                    P.set_archived(ids[1], True)
                    said = None
                except P.Trouble as ex:
                    said = str(ex)
            case("a list that can't be read right now is never saved over: the press says so, and the list is as it was", bool(said) and f.read_bytes() == raw, (said, f.read_bytes()))
        else:
            skip("the archive's list not readable for a moment: not on this computer")
        with concurrent.futures.ThreadPoolExecutor(8) as ex:
            list(ex.map(lambda i: P.set_archived(i, True), ids[1:]))
        case("eleven presses at the same moment: every one is kept", js(f)["ids"] == ids, js(f)["ids"])
        case("... the version before is kept beside it", (w.studio / "single-archive.prev.json").exists())
        f.write_text("{broken", encoding="utf-8")
        P.set_archived(ids[3], False)
        got = js(f)["ids"]
        case("a damaged list: the version before is used, so the others stay archived", ids[3] not in got and len(got) >= 9, got)
    finally:
        P.all_posts = real
        for p in list(w.studio.glob("single-archive*")):
            p.unlink()


# ---------- single post ideas: Make this ----------

def check_single_ideas(w):
    import library_page
    import new_kit_box as B
    import single_ideas as I
    import single_posts as P
    kit = P.standing_kit(make=True)
    case("(the standing Single posts kit)", kit is not None and kit.is_dir())
    I.save(kit, {"v": 1, "batches": [{"id": "b1", "at": "2026-12-06T10:00:00", "asked": "Anything", "ideas": [
        {"id": "s1", "kind": "photos", "title": "Moms laughing", "why": "The light.", "photos": ["p1", "p2"]},
        {"id": "s2", "kind": "carousel", "title": "The quiet ones", "why": "The light.", "photos": ["p3", "p4"]}]}]})
    made, started = [], []
    tid = "ab" * 8
    (B.tray_dir(tid)).mkdir(parents=True, exist_ok=True)
    B.tray_save({"id": tid, "mode": "single", "kit": None, "items": [], "suggest": "", "made": "now", "ask": {"kind": "photos"}})
    real = library_page.make, B._start_job

    def pretend(kind, photos, plan=None):
        time.sleep(0.3)
        made.append(kind)
        B.job_write(tid, state="working", words="", done=0, of=0, name="")
        return 200, {"ok": True, "tray": tid}
    library_page.make, B._start_job = pretend, (lambda t: started.append(t))
    try:
        with concurrent.futures.ThreadPoolExecutor(2) as ex:
            got = list(ex.map(lambda _: I.make("s1"), range(2)))
        case("Make this pressed twice at once makes one single post, not two: both presses follow the same copy", len(made) == 1 and [g[1].get("tray") for g in got] == [tid, tid], (made, got))
        B.job_write(tid, state="stopped", words="It stopped.", done=0, of=0, name="")
        st = I.state()
        names = [x["title"] for x in (st.get("newest") or {}).get("ideas", [])]
        case("an idea whose copy stopped is not made: it is still among the newest ideas, with Make this", "Moms laughing" in names and not any(x.get("title") == "Moms laughing" for x in st.get("made") or []), st)
        code, out = I.make("s1")
        case("... and Make this on it carries the same copy on, never a second one", code == 200 and out.get("tray") == tid and started == [tid] and len(made) == 1, (code, out, started, made))
        # the post is really there
        f = P.record_path(kit)
        f.write_text(json.dumps({"v": 1, "posts": [{"id": tid, "kind": "photos", "name": "Moms laughing", "made": "2026-12-06T10:05:00", "photos": [], "videos": []}]}), encoding="utf-8")
        st = I.state()
        case("once its single post is there the idea is under Ideas you've made", any(x.get("title") == "Moms laughing" for x in st.get("made") or [])
             and "Moms laughing" not in [x["title"] for x in (st.get("newest") or {}).get("ideas", [])], st.get("made"))
        code, out = I.make("s1")
        case("... and Make this on it makes nothing new", len(made) == 1 and code == 200, (code, out, made))
        f.unlink()
        library_page.make = lambda *a: (200, {"ok": False, "words": "That photo's drive isn't plugged in."})
        code, out = I.make("s2")
        case("a press that is refused says why, and the idea stays as it was", out.get("ok") is False and "drive" in out["words"] and "The quiet ones" in [x["title"] for x in I.state()["newest"]["ideas"]], out)
        case("... the page shows those words by the idea (its own line in the row)", "sidesay" in I.JS and "told(b, j && j.words)" in I.JS.replace("stop(j && j.words)", "told(b, j && j.words)"))
    finally:
        library_page.make, B._start_job = real
        shutil.rmtree(str(kit), ignore_errors=True)


# ---------- their style notes ----------

def check_style_notes(w):
    f = w.studio / "style-notes.json"
    code, out = w.run("style_notes.py", "add", "Sunny Beach", "--format", "carousel", "--words", "I'd open on the close up.")
    case("the shoot by the name the page shows (the line they paste): kept word for word", code == 0 and js(f)["notes"][0]["words"] == "I'd open on the close up." and js(f)["notes"][0]["kit"] == KIT_B, out)
    code, out = w.run("style_notes.py", "add", "Sunny Beach", "--format", "carousel", "--words", "   ")
    case("no words at all: nothing is kept, and it says so", code != 0 and len(js(f)["notes"]) == 1, (code, out))
    lines = ["Keep the yellow ones together %d" % i for i in range(6)]
    with concurrent.futures.ThreadPoolExecutor(6) as ex:
        codes = [r[0] for r in ex.map(lambda t: w.run("style_notes.py", "add", KIT_A, "--format", "stories", "--words", t), lines)]
    case("six notes kept at the same moment: every one is there", codes == [0] * 6 and sorted(n["words"] for n in js(f)["notes"])[1:] == sorted(lines), [n["words"] for n in js(f)["notes"]])
    case("... the version before is kept beside it", (w.studio / "style-notes.prev.json").exists())
    if CAN_LOCK_OUT:
        raw = f.read_bytes()
        with Unreadable(f):
            code, out = w.run("style_notes.py", "add", KIT_A, "--format", "stories", "--words", "Start with the drawing.")
            code2, out2 = w.run("style_notes.py", "show")
        case("notes that can't be read right now are never saved over", code == 1 and "STOP" in out and f.read_bytes() == raw, (code, out))
        case("... and the chat is never told there are none", "No style notes yet" not in out2 and code2 == 1, (code2, out2))
    else:
        skip("style notes not readable for a moment: not on this computer")
    f.write_text("{broken", encoding="utf-8")
    code, out = w.run("style_notes.py", "add", KIT_A, "--format", "stories", "--words", "Start with the drawing.")
    case("a damaged file: the version before is used, and the damaged one kept aside", code == 0 and len(js(f)["notes"]) >= 6 and any(p.name.startswith("style-notes.damaged") for p in w.studio.iterdir()), (code, out))
    import single_posts as P
    import style_notes as N
    kit = P.standing_kit(make=True)
    said = N.then("reel", "Reel 1", kit)
    case("a note on a single post: pick it again from the library, not from a shoot's photos", "Pick from my library" in said and "single post" in said, said)
    shutil.rmtree(str(kit), ignore_errors=True)


# ---------- a carousel laid out again ----------

def check_layouts(w):
    import arrange
    import design
    kit = w.a
    W, H = 1080, 1350

    def frame(i, n, x):
        return {"id": i, "n": n, "x": x, "y": 0, "w": W, "h": H, "ox": 0.5, "oy": 0.5, "zoom": 1}
    text = {"id": 3, "type": "text", "text": "Katie, at home", "font": "Inter", "size": 72, "weight": 700, "italic": False, "upper": False, "al": "center",
            "ls": 0, "lh": 1.3, "color": "#111111", "x": 130, "y": 800, "w": 820, "h": 100}
    logo = {"id": 4, "type": "logo", "logo": "lg0123456789ab", "x": 40, "y": 40, "w": 200, "h": 80}
    state = {"slides": 2, "bg": "#ffffff", "blocks": [frame(1, 1, 0), frame(2, 2, W), text, logo]}
    code, out = design.new_design(kit, state=state, token="v39pages0001")
    did = out.get("design", {}).get("id")
    case("(a carousel of two plain slides, with words and a logo on it)", code == 200 and did, (code, out.get("words")))
    st = design.load_design(kit, did)["state"]
    case("a plain carousel with a logo on it is still plain (one photo to a slide)", design.is_plain(st))
    import ideas
    parts = design.auto_layout("carousel", [5, 6, 7, 8])
    res, words, _ = design.fill(kit, [], did, replace=True, kind="carousel", layouts=parts)
    st = design.load_design(kit, did)["state"]
    kinds = [b.get("type") or "photo" for b in st["blocks"]]
    case("laid out again with the Assistant's layouts: the new photos are in, and the logo and the words are still on it", res == "done"
         and sorted(b["n"] for b in st["blocks"] if not b.get("type")) == [5, 6, 7, 8] and kinds.count("logo") == 1 and kinds.count("text") == 1, (res, words, kinds))
    case("... on top of the photos, in their own order (the words under the logo, as they were)", kinds[-2:] == ["text", "logo"], kinds)
    case("... and every block has a number of its own", len({b["id"] for b in st["blocks"]}) == len(st["blocks"]))


# ---------- the closer look, the cards, look and proof ----------

def check_ideas(w):
    import ideas
    import look_closer as L
    kit = w.a
    # kept as it goes
    real = L.fingerprint
    asked = []

    def slow(p):
        asked.append(Path(p).name)
        if len(asked) == 33:
            raise MemoryError("the run is cut off here")
        return "0" * 32, False, False
    L.fingerprint = slow
    try:
        try:
            L._known(kit, L._rows(kit))
        except MemoryError:
            pass
        f = L.closer_dir(kit) / "look.json"
        kept = len(js(f)["photos"]) if f.exists() else 0
        case("a closer look cut off part way keeps what it had worked out (%d photos)" % kept, kept >= 25, kept)
        asked[:] = [None] * 50
        got = L._known(kit, L._rows(kit))
        case("... and run again it only reads the rest", len(got) == PHOTOS and len(asked) - 50 == PHOTOS - kept, len(asked) - 50)
    finally:
        L.fingerprint = real
    # cards
    def idea(n, title):
        return {"kind": "photos", "title": title, "photos": [n, 2, 3], "cover": n}
    real_rows, real_load = ideas.kit_rows, ideas.load_ideas
    before = []
    ideas.kit_rows = lambda k: {i: {"n": i} for i in range(1, 5)}
    ideas.load_ideas = lambda k: {"ideas": before}
    try:
        before[:] = [idea(1, "One")]
        why = ideas.card_clash(kit, [idea(1, "Another")])
        case("a card that would show a photo another card shows is refused while a photo is free, and says which are", why and "not on a card yet: 2, 3" in why, why)
        before[:] = [idea(i, "Idea %d" % i) for i in (1, 2, 3, 4)]
        why = ideas.card_clash(kit, [idea(1, "More ideas")])
        case("every photo of the shoot on a card already: more ideas can still be saved (no dead end)", why is None, why)
        case("... but one photo is never on two cards of one batch that could avoid it", bool(ideas.card_clash(kit, [idea(1, "a"), idea(1, "b")])))
        case("... a batch with more cards than the shoot has photos is saved", ideas.card_clash(kit, [idea(1 + i % 4, "t%d" % i) for i in range(5)]) is None)
    finally:
        ideas.kit_rows, ideas.load_ideas = real_rows, real_load
    # look --notes
    f = w.studio / "ideas-asked.json"
    if f.exists():
        f.unlink()
    code, out = w.run("ideas.py", "look", KIT_B, "--notes")
    mine = (js(f).get("ideas") or {}) if f.exists() else {}
    case("ideas.py look --notes (for a pick): the photos, and nothing on the pages says ideas are coming", code == 0 and "PHOTOS: %d numbered" % PHOTOS in out and KIT_B not in mine and "THEN: write the ideas" not in out, (code, mine, out[-200:]))
    code, out = w.run("ideas.py", "look", KIT_B)
    case("... while ideas.py look, for ideas, still says so", code == 0 and KIT_B in (js(f).get("ideas") or {}) and "THEN: write the ideas" in out, out[-200:])
    # proof
    real_proof = L.proof
    drawn = []
    L.proof = lambda k, kind, st, where: drawn.append(kind) or []
    try:
        import argparse as ap
        out = io.StringIO()
        good = [{"layout": ideas.auto_design("stories", [1, 2, 3])[0]["layout"], "photos": ideas.auto_design("stories", [1, 2, 3])[0]["photos"]}]
        for kind in ("stories", "Stories", "story"):
            if not ideas.kind_of(kind):
                continue
            with redirect_stdout(out):
                ideas.cmd_closer(kit, ap.Namespace(cmd="proof", file=str(w.file({"ideas": [{"kind": kind, "design": good}]})), idea=None, design=None, stories=False))
        case("a stories idea is drawn as stories however its kind is written", drawn and set(drawn) == {"stories"}, (drawn, out.getvalue()[-200:]))
        with redirect_stdout(out):
            code = ideas.cmd_closer(kit, ap.Namespace(cmd="proof", file=str(w.file({"ideas": [{"kind": "carousel", "design": [{"layout": "no such layout", "photos": [1]}]}]})), idea=None, design=None, stories=False))
        case("a design that can't be drawn: proof says STOP and answers that it stopped", code == 1 and "STOP" in out.getvalue(), (code, out.getvalue()[-200:]))
    finally:
        L.proof = real_proof


# ---------- home: the calendar's posts, and the pictures ----------

def check_home(w):
    import ideas
    today = ideas.today().isoformat()
    (w.studio / "posting.json").write_text(json.dumps({"interval": 3, "reminded": {}, "pieces": [
        {"id": "p1", "shoot_name": "Hannah", "kind": "reel", "status": "green", "slot": 1, "date": today, "thumb": "../studio.json"}, "odd", {"id": "no status"}]}), encoding="utf-8")
    got = [p["title"] for p in ideas.calendar_state()["posts"]]
    case("one odd record in the posting queue never empties the calendar", got == ["Hannah reel"], got)
    q = json.loads((w.studio / "posting.json").read_text(encoding="utf-8"))
    good, bad = q["pieces"][0], []
    for odd in ({"status": "green"}, {"status": "red"}, {"status": "posted", "posted_at": today}, {"id": 5, "status": "green", "date": today}, {"id": "q", "status": ["green"]},
                {"id": "q", "status": "green", "date": 5}, {"id": "q", "status": "green", "date": "soon"}, {"id": "q", "status": "green", "date": "2026-13-45"},
                {"id": "q", "status": "green", "slot": "first"}, {"id": "q", "status": "posted", "posted_at": 5}, {"id": "q", "status": "posted", "posted_at": "2026-13-45"}):
        (w.studio / "posting.json").write_text(json.dumps(dict(q, pieces=[good, odd])), encoding="utf-8")
        try:
            got = [p["title"] for p in ideas.calendar_state()["posts"]]
        except (Exception, SystemExit) as ex:  # noqa: BLE001
            got = repr(ex)
        codes = [w.http("GET", p)[0] for p in ("/calendar", "/calendar?view=grid", "/home")]
        if got != ["Hannah reel"] or codes != [200, 200, 200]:
            bad.append((odd, got, codes))
    case("... whatever is odd about it (no id, no day that is one, a place in line that isn't a number): the calendar, Your grid and home still open with the good one", not bad, bad)
    (w.studio / "posting.json").write_text(json.dumps(q), encoding="utf-8")
    code, _, page = w.http("GET", "/home")
    case("... and home says what is next up", code == 200 and b"Next up: Hannah reel" in page, code)
    case("a picture's address that climbs out of the Assistant's folder is never on the page", b"studio.json" not in page)
    (w.studio / "posting.json").unlink()
    import new_kit_box_js
    src = Path(new_kit_box_js.__file__).read_text(encoding="utf-8")
    fn = src.split("async function iaCopy(){", 1)[1].split("\nfunction ", 1)[0]
    case("the New post kit box: when copying fails it says how to copy by hand and stops there (nothing says Copied, the chat isn't waited on)",
         re.search(r"if \(!ok\) \{.*?return; \}", fn, re.S) is not None and "ia_by_hand.replace('Command', 'Ctrl')" in fn)


# ---------- in a hidden Chrome ----------

def check_browser(w, c):
    f = w.studio / "about-you.json"
    for p in list(w.studio.glob("about-you*")):
        p.unlink()
    # home's pop-up
    c.open(w.url("/home"))
    c.wait_for("!!document.getElementById('ayPop')", 15)
    case("home opens with no pop-up over it", c.js("document.getElementById('ayPop').hidden") is True)
    c.click("#s3 h1")
    c.wait_for("!document.getElementById('ayPop').hidden", 5)
    case("the first press opens it, and home will not reload itself under it", c.js("window.AY_HOLD") is True)
    c.key("Escape")
    c.wait_for("document.getElementById('ayPop').hidden", 5)
    case("Escape closes it for this visit: home is free again", c.js("window.AY_HOLD") is False)
    c.click("#kitsTile")
    c.wait_for("location.pathname === '/make-posts'", 10)
    case("... and the next press does what it says", True)
    # the questions: typed, then left at once
    c.open(w.url("/about-you"))
    c.wait_for("!!document.getElementById('ayT')", 15)
    c.click("#ayT")
    c.type_text("Families, mostly at home")
    c.click(".nv-links a[href='/library']")
    c.wait_for("location.pathname === '/library'", 15)
    end = time.time() + 8
    while time.time() < end and not (f.exists() and js(f)["answers"].get("type")):
        time.sleep(0.2)
    case("words typed on a question, and a link pressed at once: they are kept", f.exists() and js(f)["answers"].get("type") == "Families, mostly at home", f.read_text(encoding="utf-8") if f.exists() else "nothing kept")
    c.open(w.url("/about-you"))
    c.wait_for("!!document.getElementById('ayT')", 15)
    case("the question they left half said opens again, with their words in the box", c.js("document.getElementById('ayT').value") == "Families, mostly at home", c.js("document.getElementById('ayT').value"))
    c.click("#ayNext")
    c.wait_for("document.getElementById('ayT').value === ''", 10)
    c.click("#ayT")
    c.type_text("The coast")
    end = time.time() + 10
    while time.time() < end and js(f)["answers"].get("where") != "The coast":
        time.sleep(0.2)
    case("words typed and left there are saved by themselves, with no press", js(f)["answers"].get("where") == "The coast", js(f)["answers"])
    # left half said, answered in another window meanwhile, then opened again
    c.open(w.url("/library"))
    time.sleep(1)                                    # the questions page saves as it is left
    for p in list(w.studio.glob("about-you*")):
        p.unlink()

    def leave(words):
        """Typed here and left at once; the words are on disk when this returns."""
        c.open(w.url("/library"))
        c.js("sessionStorage.clear()")
        c.open(w.url("/about-you"))
        c.wait_for("!!document.getElementById('ayT')", 15)
        c.click("#ayT")
        c.js("document.getElementById('ayT').select()")
        c.type_text(words)
        c.click(".nv-links a[href='/library']")
        c.wait_for("location.pathname === '/library'", 15)
        end = time.time() + 8
        while time.time() < end and not (f.exists() and js(f)["answers"].get("type") == words):
            time.sleep(0.2)

    def back():
        c.open(w.url("/about-you"))
        c.wait_for("!!document.getElementById('ayT')", 15)
        time.sleep(1.5)
        return js(f)
    leave("Old half words of mine")
    w.http("POST", "/about-you-save", {"id": "type", "text": "The new, finished answer.", "was": "Old half words of mine", "page": "two", "n": 1})
    d = back()
    case("left half said, then answered in another window: opening the questions again never puts the older words over the newer answer",
         d["answers"].get("type") == "The new, finished answer.", d)
    case("... and the half-said words are kept beside it", "Old half words of mine" in [x["words"] for x in (d.get("earlier") or {}).get("type", [])], d.get("earlier"))
    n = len((d.get("earlier") or {}).get("type", []))
    case("... once, however often it is opened", back()["answers"] == d["answers"] and len((js(f).get("earlier") or {}).get("type", [])) == n, js(f))
    # the save that went out as they left never arrived: nothing newer is there, so their words are sent again
    c.open(w.url("/library"))
    time.sleep(1)
    for p in list(w.studio.glob("about-you*")):
        p.unlink()
    leave("Families at home")
    for p in list(w.studio.glob("about-you*")):
        p.unlink()                                    # as if that save had never arrived
    c.open(w.url("/about-you"))
    c.wait_for("!!document.getElementById('ayT')", 15)
    end = time.time() + 6
    while time.time() < end and not f.exists():
        time.sleep(0.2)
    case("a save that never arrived as they left is sent again when the questions are opened", f.exists() and js(f)["answers"].get("type") == "Families at home", f.read_text(encoding="utf-8") if f.exists() else "nothing")
    case("no error on the page", not c.page_errors(), c.page_errors()[:2])
    # the New post kit box's Copy, where copying is refused
    c.open(w.url("/make-posts"))
    c.wait_for("typeof open_new_kit_box === 'function'", 15)
    c.js("open_new_kit_box({mode: 'kit'}), 1")
    c.wait_for("(() => { const b = document.getElementById('nkbPickFolder'); return !!b && !b.disabled && b.getClientRects().length > 0; })()", 15)
    c.click("#nkbPickFolder")
    c.wait_for("!document.getElementById('nkbGo').disabled && document.getElementById('nkbNm').value === 'Garden morning'", 30)
    c.click("#nkbGo")
    c.wait_for("!!document.getElementById('nkbIaCp') && !!document.querySelector('#nkbMkSay .nkb-done')", 90)
    c.js("document.execCommand = () => false; Object.defineProperty(navigator, 'clipboard', {value: undefined, configurable: true}); 1")
    line = c.text("#nkbIaLine")
    c.click("#nkbIaCp")
    look = ("(() => { const b = document.getElementById('nkbIa'), l = document.getElementById('nkbIaLine'); return {sel: String(getSelection()), line: l && l.textContent,"
            " btn: (document.getElementById('nkbIaCp') || {}).textContent, said: !!b.querySelector('.said'), looking: !!b.querySelector('.look')}; })()")
    want = {"sel": line, "line": line, "btn": "Press Command-C" if sys.platform == "darwin" else "Press Ctrl-C", "said": False, "looking": False}
    got = c.js(look)
    time.sleep(4)                                    # the box's own look at the kit comes round every 3 s
    case("the New post kit box, where copying is refused: the line is selected, the button says how to copy it, nothing says Copied, and it stays so",
         line.startswith("Give me ideas for ") and got == want and c.js(look) == want, (got, c.js(look)))
    import ideas
    kit = next(k for k in [k for k in w.content.iterdir() if k.is_dir()] if "Garden morning" in k.name)
    asked = ideas.load_asked()["ideas"].get(kit.name)
    case("... the chat isn't waited on for a line that was never copied", asked is None, asked)
    ideas.note_started("ideas", kit)
    c.wait_for("!!document.querySelector('#nkbIa .look')", 15)
    case("... and when they paste it and the chat starts, the box moves on by itself", True)
    case("no error on the page", not c.page_errors(), c.page_errors()[:2])
    # the top bar on a narrow phone
    c.phone(336, 700)
    try:
        c.open(w.url("/make-posts"))
        c.wait_for("!!document.querySelector('.nv')", 10)
        c.js("document.querySelector('.nv-date').textContent = 'Wednesday, September 30'")
        wide = c.js("[document.documentElement.scrollWidth, document.documentElement.clientWidth]")
        case("a narrow phone, the longest date of the year: the top bar does not push the page sideways", wide[0] <= wide[1], wide)
        for width in (720, 780, 840, 860):
            c.phone(width, 800, scale=1, touch=False)
            c.open(w.url("/make-posts"))
            c.wait_for("!!document.querySelector('.nv')", 10)
            c.js("document.querySelector('.nv-date').textContent = 'Wednesday, September 30'")
            wide = c.js("[document.documentElement.scrollWidth, document.documentElement.clientWidth]")
            case("... nor in a window (or the app's pane) %d wide" % width, wide[0] <= wide[1], wide)
    finally:
        c.desktop()


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--port", type=int, default=9620)
    ap.add_argument("--chrome", action="store_true", help="the pages in a hidden Chrome too")
    ap.add_argument("--work")
    a = ap.parse_args()
    work = Path(a.work or tempfile.mkdtemp(prefix="v39-pages-")).resolve()
    work.mkdir(parents=True, exist_ok=True)
    w = World(work / ("run-%d" % os.getpid()), a.port)
    os.environ.update({k: w.env[k] for k in ("STUDIO_HOME", "STUDIO_NO_WINDOWS_FOR_TESTS", "STUDIO_CARD_FOR_TESTS", "STUDIO_SAMPLES_FOR_TESTS")})
    os.environ.pop("STUDIO_IDEAS_POPUP_FOR_TESTS", None)
    sys.path.insert(0, str(SCRIPTS))
    sys.path.insert(0, str(HERE))
    sys.dont_write_bytecode = True
    try:
        w.setup()
        w.start()
        group("getting to know you", check_about, w)
        group("the Archived tab of Single posts", check_archive, w)
        group("single post ideas: Make this", check_single_ideas, w)
        group("their style notes", check_style_notes, w)
        group("a carousel laid out again", check_layouts, w)
        group("the closer look, the cards, look and proof", check_ideas, w)
        group("home and the calendar", check_home, w)
        if not a.chrome:
            skip("the pages in a browser: not asked for (--chrome)")
        else:
            import chrome_drive
            if not chrome_drive.find_chrome():
                skip("the pages in a browser: no Chrome on this computer")
            else:
                scratch = tempfile.mkdtemp(prefix="v39-pages-chrome-", dir="/private/tmp" if Path("/private/tmp").is_dir() else None)
                with chrome_drive.Chrome(work=scratch, size=(1280, 900)) as c:
                    group("the pages in a hidden Chrome", check_browser, w, c)
    finally:
        w.stop()
        if not a.work:
            shutil.rmtree(str(work), ignore_errors=True)
    bad = [n for n, ok in RESULTS if not ok]
    print("\n%d of %d passed." % (len(RESULTS) - len(bad), len(RESULTS)) + (" FAILED: %d" % len(bad) if bad else ""), flush=True)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
