#!/usr/bin/env python3
"""A page never sends them to the chat, and a brought reel opens (Nicole's v32, sections 1 and 2).

    python3 tests/guard.py 3000 python3 tests/kit_ready_check.py [--port 9620] [--work <a folder to keep>] [--no-chrome]

What it holds, on pretend post kits under /private/tmp (tests/fake_kit.py, a scratch STUDIO_HOME, a page server on
a port of its own; nothing of the real ~/.studio, no real kit, no /Volumes, no window on the screen):

  section 1, kit_ready.py:
  * a post kit with photos and NO numbered list (.kit/sheet.json taken away, as a kit from the older pages): the
    reel chooser, a reel page, the carousel and stories designers, the talking page, the words page, both pickers
    and the post kit page each open, the list made by the page itself; none says "make posts from this shoot";
    the list made is the one `kit.py sheet` makes (the same numbers for the same names);
  * while the list takes longer than a moment the page is her "Getting your photos ready…", with a look that
    answers "making" then "ready"; two pages opened at once make ONE list; in a hidden Chrome the waiting page
    turns into the real page by itself;
  * a kit with no photos says her line on the pages that need photos, and its post kit page and words page still
    open; a kit whose photos are kept in a folder that isn't there says ours (the drive); a list that is there and
    can't be read is never made again (its bytes are as they were) and says ours; nothing is ever started for
    another website, another Host, or twice;
  * a list that is there with no photo on it and a retired row: the photo that comes back takes its old number
    (the list is handed to the one writer, never made from nothing);
  * photos still being copied in (changed in the last 2 s) hold the list until they have settled;
  * the JSON routes of a kit with no list say a line of the new ones, never the old one; no path in any of it.

  section 2:
  * the reel page: the open reel holds nothing and a brought reel is there -> the brought one is opened (the
    record's `current`, the version before kept, the counter moved on, once), the posting queue's file untouched,
    no reel's id or name changed; opened again nothing is written; gone back to the empty reel on purpose, it
    stays; an open reel that holds something, or a first reel with the Assistant's pick waiting, is left open;
  * the talking reels bar: the same, by the talking record's own rules.

Every line says PASS, FAIL or SKIP; exit 1 only when something FAILED. Python 3.9, standard library only; a Mac.
"""
import argparse
import hashlib
import html as html_mod
import http.client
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

AUR, HAN = "2026-11-01 Aurora", "2026-11-01 Hannah"
OLD = "make posts from this shoot"
HER_GETTING = "Getting your photos ready…"
HER_NO_PHOTOS = "There are no photos in this shoot's Photos folder yet. Add your finished photos, then try again."


def skip(line):
    print("SKIP  " + line, flush=True)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def put(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=1, ensure_ascii=False), encoding="utf-8")


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


class World:
    def __init__(self, work, port):
        self.work, self.port0, self.port, self.proc = work, port, None, None
        self.home = work / "studio"
        self.assistant = work / "The Assistant"
        self.content = self.assistant / "Your Content"
        self.aside = work / "aside"
        self.env = dict(os.environ, STUDIO_HOME=str(self.home), PYTHONIOENCODING="utf-8", ASSISTANT_TEST_OPEN="front",
                        STUDIO_NO_WINDOWS_FOR_TESTS="1", STUDIO_CARD_FOR_TESTS="none", PHOTO_WORDS_PRETEND="none",
                        FACES_PRETEND=str(work / "faces-pretend.json"), STUDIO_FIRST_DESIGN_FOR_TESTS="plain",
                        STUDIO_SAMPLES_FOR_TESTS=str(work / "no-samples"))
        self.n = 0

    def build(self):
        for name, n in (("Aurora", 9), ("Hannah", 8)):
            r = subprocess.run([sys.executable, str(HERE / "fake_kit.py"), str(self.work), "--photos", str(n), "--name", name],
                               capture_output=True, text=True, timeout=300)
            if r.returncode != 0:
                raise RuntimeError("fake_kit.py: " + (r.stdout + r.stderr)[-300:])
        self.first_list = read(self.content / AUR / ".kit" / "sheet.json")
        # Aurora as a kit from the older pages: no pick of the Assistant's, no count of numbered photos
        rec = read(self.content / AUR / ".kit" / "kit.json")
        for k in ("picks", "reel_marks", "numbered", "reel_earlier"):
            rec.pop(k, None)
        put(self.content / AUR / ".kit" / "kit.json", rec)
        self.unlist(AUR)

    def kit(self, name):
        return self.content / name

    def unlist(self, name):
        """Take the kit's numbered list away (moved out of the kit into this run's own scratch, never deleted)."""
        p = self.kit(name) / ".kit" / "sheet.json"
        if p.exists():
            self.n += 1
            self.aside.mkdir(parents=True, exist_ok=True)
            p.rename(self.aside / ("sheet-%03d.json" % self.n))

    def listed(self, name):
        p = self.kit(name) / ".kit" / "sheet.json"
        try:
            return {x["n"]: Path(x["file"]).name for x in read(p)["photos"]}
        except (OSError, ValueError, KeyError):
            return None

    def hand_kit(self, short, photos=0, rec=None, folder=True):
        """A small kit made by hand: its record, a Photos folder (or none), `photos` JPEGs copied from Hannah's."""
        k = self.content / ("2026-11-01 " + short)
        put(k / ".kit" / "kit.json", dict({"name": short, "date": "2026-11-01", "folder": k.name, "source": "drop"}, **(rec or {})))
        if folder:
            (k / "Photos").mkdir(exist_ok=True)
            src = sorted(p for p in (self.content / HAN / "Photos").iterdir() if p.suffix.lower() == ".jpg")[:photos]
            for p in src:
                shutil.copy2(str(p), str(k / "Photos" / p.name))
        return k

    def start(self, **env):
        f = self.home / "posting-url.txt"
        if f.exists():
            f.unlink()
        self.proc = subprocess.Popen([sys.executable, str(SCRIPTS / "posting_queue.py"), "serve", "--port", str(self.port0)], env=dict(self.env, **env),
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        chrome_drive.wait_until(lambda: f.exists() and f.read_text(encoding="utf-8").strip(), 30, every=0.1, what="the page server's address")
        self.port = int(re.search(r":(\d+)/", f.read_text(encoding="utf-8")).group(1))
        chrome_drive.wait_until(lambda: self.http("GET", "/home")[0] == 200, 30, every=0.1, what="the home page")

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(10)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        self.proc = None

    def http(self, method, path, raw=None, headers=None, host=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=60)
        try:
            h = dict(headers or {})
            if host:
                h["Host"] = host
            c.request(method, path, body=raw, headers=h)
            r = c.getresponse()
            return r.status, r.read()
        finally:
            c.close()

    def page(self, path, headers=None):
        code, raw = self.http("GET", path, headers=headers)
        return code, html_mod.unescape(raw.decode("utf-8", "replace"))

    def get_json(self, path, headers=None, host=None):
        code, raw = self.http("GET", path, headers=headers, host=host)
        try:
            return code, json.loads(raw.decode("utf-8"))
        except ValueError:
            return code, None

    def post_json(self, path, body):
        raw = json.dumps(body).encode("utf-8")
        code, out = self.http("POST", path, raw=raw, headers={"Content-Type": "application/json", "Content-Length": str(len(raw)),
                                                               "Origin": "http://127.0.0.1:%d" % self.port})
        try:
            return code, json.loads(out.decode("utf-8"))
        except ValueError:
            return code, None

    def ready(self, name):
        return self.get_json("/arrange-state?page=ready&kit=" + quote(name))

    def wait_ready(self, name, seconds=30):
        chrome_drive.wait_until(lambda: (self.ready(name)[1] or {}).get("ready") == "ready", seconds, every=0.1, what="the list of " + name)

    def url(self, path):
        return "http://127.0.0.1:%d%s" % (self.port, path)


def pages(name):
    k = quote(name)
    return [
        ("the reel chooser", "/reel.html?kit=" + k, "kinds"),
        ("a reel page", "/reel.html?kit=" + k + "&kind=photos", "data-kit"),
        ("the carousel designer", "/design.html?kit=" + k, "data-kit"),
        ("the stories designer", "/design.html?kit=" + k + "&kind=stories", "data-kit"),
        ("the talking page", "/talking.html?kit=" + k, "data-kit"),
        ("the words page", "/words.html?kit=" + k + "&piece=reel", "data-kit"),
        ("the reel picker", "/arrange.html?kit=" + k + "&piece=reel", "data-kit"),
        ("the carousel picker", "/arrange.html?kit=" + k + "&piece=carousel", "data-kit"),
        ("the post kit page", "/content/" + k + "/Post%20kit.html", "id='pieces'"),
    ]


def is_waiting(page):
    return HER_GETTING in page and "kitReady" in page


def is_plain(page):
    return "class='plain'" in page or "class='problem'" in page


# ---------------------------------------------------------------- section 1, through the page server

def check_pages_open(w):
    """Each page, on a kit with photos and no list: the list is made by the page, and the page opens."""
    want = {x["n"]: Path(x["file"]).name for x in w.first_list["photos"]}
    for what, path, _mark in pages(AUR):
        w.unlist(AUR)
        code, page = w.page(path)
        first = "the page itself" if not is_waiting(page) else "her waiting line"
        case("%s, no numbered list: it answers (%s), and never \"%s\"" % (what, first, OLD), code == 200 and OLD not in page
             and "isn't ready for this" not in page, (code, page[:200]))
        try:
            w.wait_ready(AUR)
            ok = True
        except chrome_drive.Timeout:
            ok = False
        case("... the list is made by the page itself, the one `kit.py sheet` makes (same numbers, same names)", ok and w.listed(AUR) == want, w.listed(AUR))
        code, page = w.page(path)
        case("... and the page opens", code == 200 and not is_waiting(page) and not is_plain(page) and OLD not in page, (code, page[:300]))
        case("... no path in it", str(w.work) not in page and "/private/tmp" not in page, None)
    rec = read(w.kit(AUR) / ".kit" / "kit.json")
    case("the kit's record has the count, written the list's own way (kit.py sheet), and nothing else new", rec.get("numbered") == len(want)
         and not rec.get("picks"), {k: rec.get(k) for k in ("numbered", "picks")})
    photos = sorted(p.name for p in (w.kit(AUR) / "Photos").iterdir())
    case("the Photos folder holds exactly what it held", photos == sorted(read(w.kit(AUR) / ".kit" / "kit.json").get("photos") or photos), photos)


def check_waiting(w):
    """The making takes 5 seconds here (the tests' own pause): her line, the look, one list for two pages."""
    w.unlist(AUR)
    t0 = time.time()
    code, page = w.page("/reel.html?kit=" + quote(AUR))
    took = time.time() - t0
    case("a list that takes a while: the page is her line, \"%s\"" % HER_GETTING, code == 200 and is_waiting(page) and OLD not in page, page[:300])
    case("... sent after a moment, never held until the list is done", took < 2.6, took)
    case("... the kit is named by its folder name only, and no path is in the page", json.dumps(AUR) in page and str(w.work) not in page, None)
    code, j = w.ready(AUR)
    case("... the look says it is being made, with her line", code == 200 and j == {"ok": True, "ready": "making", "words": HER_GETTING}, (code, j))
    code2, page2 = w.page("/design.html?kit=" + quote(AUR))
    code3, page3 = w.page("/content/" + quote(AUR) + "/Post%20kit.html")
    case("a second and a third page opened meanwhile wait on the same list", is_waiting(page2) and is_waiting(page3), (code2, code3))
    case("... the post kit page's waiting line wears the post kit's own look", "class='problem'" in page3 and "kitReady" in page3, page3[:200])
    code, j = w.get_json("/arrange-state?page=ready&kit=" + quote(AUR), headers={"Sec-Fetch-Site": "cross-site"})
    case("the look refuses another website", code == 403 and (j or {}).get("ok") is False, (code, j))
    code, _ = w.http("GET", "/arrange-state?page=ready&kit=" + quote(AUR), host="evil.example:%d" % w.port)
    case("... and another Host", code == 403, code)
    w.wait_ready(AUR)
    p = w.kit(AUR) / ".kit" / "sheet.json"
    made_at, made = p.stat().st_mtime_ns, sha(p)
    time.sleep(4.5)
    case("ONE list was made for the three pages (nothing wrote it again afterwards)", p.stat().st_mtime_ns == made_at and sha(p) == made, None)
    code, page = w.page("/reel.html?kit=" + quote(AUR))
    case("... and the page opens", code == 200 and not is_waiting(page) and not is_plain(page), page[:200])
    # another website's link starts nothing
    w.unlist(AUR)
    for what, path, _m in pages(AUR)[:7]:
        code, page = w.page(path, headers={"Sec-Fetch-Site": "cross-site"})
        if is_waiting(page):
            case("a link from another website to %s starts nothing" % what, False, page[:200])
    time.sleep(6.5)
    case("links from another website to the pages that need the list: no list was made, and no waiting page sent", w.listed(AUR) is None, w.listed(AUR))
    # the JSON routes of a kit with no list
    w.unlist(AUR)
    said = []
    for path in ("/reel-state?kit=", "/design-state?kit=", "/arrange-state?page=reel&kit=", "/talking-state?kit="):
        code, j = w.get_json(path + quote(AUR))
        said.append((path, code, (j or {}).get("words")))
    case("the pages' own questions about a kit with no list answer with her waiting line, never the old one",
         all(c == 404 and wd == HER_GETTING for _p, c, wd in said), said)
    w.wait_ready(AUR)


def check_cant(w):
    """Kits that truly can't be used: plain words, with what to do."""
    empty = w.hand_kit("Empty", 0)
    nofolder = w.hand_kit("No folder", 0, folder=False)
    away = w.hand_kit("Away", 0, rec={"photos_dir": str(w.work / "unplugged drive" / "Exports")}, folder=False)
    bad = w.hand_kit("Bad list", 3)
    (bad / ".kit" / "sheet.json").write_text("{ this is not a list", encoding="utf-8")
    bad_was = sha(bad / ".kit" / "sheet.json")
    for kit, why, line in ((empty, "no photos in its Photos folder", HER_NO_PHOTOS), (nofolder, "no Photos folder at all", HER_NO_PHOTOS)):
        got = []
        for what, path, _m in [x for x in pages(kit.name) if x[0] not in ("the words page", "the post kit page")]:
            code, page = w.page(path)
            got.append((what, code == 200 and line in page and is_plain(page) and not is_waiting(page) and OLD not in page))
        case("a kit with %s: every page that needs photos says her line, plainly" % why, all(ok for _w, ok in got), [x for x, ok in got if not ok])
        code, j = w.ready(kit.name)
        case("... the look says so too, and nothing is made", j == {"ok": True, "ready": "none", "words": line} and not (kit / ".kit" / "sheet.json").exists(), j)
        code, page = w.page("/content/" + quote(kit.name) + "/Post%20kit.html")
        case("... its post kit page still opens (it works without photos)", code == 200 and "id='pieces'" in page and "class='problem'" not in page and OLD not in page, page[:200])
        code, page = w.page("/words.html?kit=" + quote(kit.name) + "&piece=reel")
        case("... and its words page", code == 200 and not is_plain(page) and not is_waiting(page), page[:200])
    sys.path.insert(0, str(SCRIPTS))
    import kit_ready
    code, page = w.page("/reel.html?kit=" + quote(away.name))
    case("a kit whose photos are kept in a folder that isn't there (a drive unplugged): our line, plain, with what to do",
         code == 200 and kit_ready.AWAY in page and is_plain(page) and "plug it in" in page and OLD not in page, page[:300])
    case("... no path in it", "unplugged drive" not in page and str(w.work) not in page, None)
    code, j = w.ready(away.name)
    case("... the look says so", j == {"ok": True, "ready": "away", "words": kit_ready.AWAY}, j)
    code, page = w.page("/design.html?kit=" + quote(bad.name))
    case("a list that is there and can't be read: our line, and it is never made again from nothing (its bytes are as they were)",
         code == 200 and kit_ready.DAMAGED.replace("'", "&#x27;") in page.replace("'", "&#x27;") and is_plain(page) and sha(bad / ".kit" / "sheet.json") == bad_was, page[:200])      # v26 drive safety (T46): a damaged list says to tell the Assistant; waiting never mends it
    time.sleep(1.0)
    case("... still as it was a moment later", sha(bad / ".kit" / "sheet.json") == bad_was, None)
    for line in (kit_ready.AWAY, kit_ready.FAILED, kit_ready.DAMAGED, kit_ready.VAULT_NONE, kit_ready.GETTING, kit_ready.NO_PHOTOS):
        if "make posts" in line or "Claude" in line or "your assistant" in line.lower():
            case("no line sends them to the chat to unlock a page", False, line)
    case("her two lines are hers, whole", kit_ready.GETTING == HER_GETTING and kit_ready.NO_PHOTOS == HER_NO_PHOTOS, None)


def check_numbers_and_settling(w):
    kept = w.hand_kit("Kept numbers", 2)
    names = sorted(p.name for p in (kept / "Photos").iterdir())
    put(kept / ".kit" / "sheet.json", {"folder": "", "photos": [], "retired": [{"n": 7, "file": names[1]}]})
    w.page("/reel.html?kit=" + quote(kept.name) + "&kind=photos")
    w.wait_ready(kept.name)
    got = w.listed(kept.name)
    case("a list with no photo on it and a retired row: the photo that is back takes its old number (the list is handed to the one writer)",
         got is not None and {v: k for k, v in got.items()}.get(names[1]) == 7, got)
    fresh = w.hand_kit("Still copying", 2)
    for p in (fresh / "Photos").iterdir():
        os.utime(str(p), None)                       # changed this second: still being copied in
    code, page = w.page("/reel.html?kit=" + quote(fresh.name))
    code, j = w.ready(fresh.name)
    case("photos changed in the last 2 seconds (still being copied in): her waiting line, and no list yet", is_waiting(page)
         and (j or {}).get("ready") == "making" and not (fresh / ".kit" / "sheet.json").exists(), (j, page[:120]))
    w.wait_ready(fresh.name, 20)
    case("... once they have settled the list is made", len(w.listed(fresh.name) or {}) == 2, w.listed(fresh.name))


# ---------------------------------------------------------------- section 1, in this process

def check_in_process(w):
    """kit_ready itself, with kit.py's sheet counted: one list for many looks, safe twice, a failure tried again
    only after a while."""
    import kit_ready
    import kit as kit_mod
    import arrange
    case("the test's own scratch home, never the real one", Path(arrange.HOME) == w.home and ".studio" not in str(arrange.HOME), arrange.HOME)
    real, calls = kit_mod.sheet, []

    def counted(kit, quick=False):
        calls.append((str(kit), quick))
        time.sleep(0.6)
        return real(kit, quick=quick)
    kit_mod.sheet = counted
    try:
        w.unlist(AUR)
        kit = w.kit(AUR)
        got = []
        ts = [threading.Thread(target=lambda: got.append(kit_ready.look(kit)["state"])) for _ in range(8)]
        for t in ts:
            t.start()
        for t in ts:
            t.join()
        last = kit_ready.settle(kit, 20)
        case("eight looks at once at a kit with no list: all told it is being made, ONE list made, a quick one",
             got == ["making"] * 8 and last["state"] == "ready" and calls == [(str(kit), True)], (got, last, calls))
        again = [kit_ready.look(kit)["state"], kit_ready.settle(kit, 1)["state"], kit_ready.page_instead(kit, lambda x: x)]
        case("looked at again: ready, and nothing more is made (safe twice)", again == ["ready", "ready", None] and len(calls) == 1, (again, calls))
        # a list that can't be made
        del calls[:]
        kit_mod.sheet = lambda kit, quick=False: (calls.append("x"), 1)[1]
        w.unlist(AUR)
        kit_ready._forget_for_tests()
        one = kit_ready.settle(kit, 10)
        two = kit_ready.settle(kit, 1)
        three = kit_ready.page_instead(kit, lambda x: "PLAIN:" + x)
        case("a list that can't be made: our line, and it is not tried again at once (no loop)",
             one == {"state": "failed", "words": kit_ready.FAILED} and two["state"] == "failed" and three == "PLAIN:" + kit_ready.FAILED and len(calls) == 1,
             (one, two, three, calls))
        # ours (v22 ci): the try that fails at once can be over before settle() looks for it (GitHub's Mac). settle()
        # then said "making" for a list that had already failed: the page sent the waiting line, not ours.
        kit_ready._forget_for_tests()
        del calls[:]
        w.unlist(AUR)
        seen = kit_ready._being_made

        def late(k):
            time.sleep(0.4)             # the failed try ends before settle() asks whether it is still being made
            return seen(k)
        kit_ready._being_made = late
        try:
            quick = kit_ready.settle(kit, 10)
        finally:
            kit_ready._being_made = seen
        case("OURS: a try that failed before settle() looked for it: our line at once, never the waiting line",
             quick == {"state": "failed", "words": kit_ready.FAILED} and len(calls) == 1, (quick, calls))
        kit_ready._forget_for_tests()
        kit_mod.sheet = counted
        del calls[:]
        case("... later it is tried again, and works", kit_ready.settle(kit, 20)["state"] == "ready" and len(calls) == 1, calls)
    finally:
        kit_mod.sheet = real
    fut = w.hand_kit("Dated ahead", 1)
    for f in (fut / "Photos").iterdir():
        os.utime(str(f), (time.time() + 86400, time.time() + 86400))
    case("a photo dated in the future is not taken for one still being copied in (the page would wait for ever)", kit_ready.photos_there(fut) == "have", kit_ready.photos_there(fut))
    page = kit_ready.waiting_page("</script><b>x</b> & 'q' \"z\"", lambda words: "<html><body><p>" + html_mod.escape(words) + "</p></body></html>")
    case("the waiting page: a kit's name can never end the script or draw anything", "</script><b>" not in page and "<b>x</b>" not in page
         and page.count("</script>") == 1 and page.rstrip().endswith("</body></html>"), page[:200])
    case("... it asks only this server, by the kit's folder name", "/arrange-state?page=ready&kit=" in page and "http" not in page.split("<script>")[1], None)
    import design
    import reel_page
    import talking_page
    gone = [m.__name__ for m in (arrange, design, reel_page, talking_page) if hasattr(m, "NOT_READY")]
    case("no page keeps the old \"isn't ready... make posts\" line at all", not gone and "not_ready" not in talking_page.OUR_WORDS, gone)
    src = "".join(p.read_text(encoding="utf-8") for p in SCRIPTS.glob("*.py") if p.name != "kit_ready.py")
    case("... and no script says \"Say \\\"make posts from this shoot\\\"\" to a photographer", "Say \\\"make posts from this shoot\\\"" not in src
         and "Tell the Assistant: make posts from this shoot" not in src, None)


def check_instructions():
    """What the Assistant is told (parts/arrange.md, parts/post-kit.md, parts/where-things-live.md)."""
    parts = ROOT / "plugins" / "the-engine" / "skills" / "studio-manager" / "parts"
    arr = (parts / "arrange-shared.md").read_text(encoding="utf-8")   # (Dec 3: "If the page can't show a shoot" has a file of its own)
    kit = (parts / "bring-older.md").read_text(encoding="utf-8")      # (Dec 3: bringing old reels over has a part of its own)
    where = (parts / "where-things-live.md").read_text(encoding="utf-8")
    import kit_ready
    case("the instructions: a page never sends them to the chat to get a shoot ready, and the Assistant never says it either",
         "A page never sends them to the chat to get a shoot ready" in arr and "numbers the photos itself" in arr and "you never tell them to say that either" in arr, None)
    case("... each line a page can say is quoted there word for word, with what to do",
         all(x in arr for x in (kit_ready.GETTING, kit_ready.NO_PHOTOS, kit_ready.AWAY, kit_ready.FAILED, kit_ready.VAULT_NONE)), None)
    every = "".join(p.read_text(encoding="utf-8") for p in sorted(parts.rglob("*.md"))) + (parts.parent / "SKILL.md").read_text(encoding="utf-8") \
        + "".join(p.read_text(encoding="utf-8") for p in sorted((parts.parent.parent / "assistant-make-a-reel").glob("*.md")))
    case("... no part still says a page reads \"isn't ready for this yet\" when photos were never numbered",
         "when its photos have never been numbered" not in every and "fixes the second by itself" not in every, None)
    case("the instructions: the reel page opens a brought reel when the open one holds nothing, once, and the queue's post is not re-pointed",
         "the reel page opens the brought one" in kit and "the open talking reel has no video" in kit and "still points at the reel it pointed at" in kit
         and "leaves them there" in kit, None)
    case("... where-things-live names the two small notes", "`brought_opened`" in where and "`passed_over`" in where, None)


# ---------------------------------------------------------------- section 2: a brought reel opens

SAVED = {"picks": [{"n": 2, "h": ""}, {"n": 5, "h": "+"}, {"n": 3, "h": ""}], "mine": True, "vibe": "calm", "kind": "photos"}


def brought_record(open_data=None):
    """A reel record as bring_older.py leaves it: a "Reel 1" that is open and holds nothing (or `open_data`), and
    the older reel beside it, marked as brought."""
    rec = {"v": 1, "rev": 4, "versions": [{"id": "v1", "name": "Reel 1"}, {"id": "v2", "name": "Reel 1 (older)", "data": {"saved": dict(SAVED)}}],
           "current": "v1", "brought_from": {"v2": {"file": "2026-11-01 Hannah.json", "id": "v1", "when": "2026-11-23 10:00:00"}}}
    rec.update(open_data or {})
    return rec


def check_brought_reel(w):
    kit = w.kit(HAN)
    rp, prev = kit / ".kit" / "reel-page.json", kit / ".kit" / "reel-page.prev.json"
    rec_kit = read(kit / ".kit" / "kit.json")
    with_pick = dict(rec_kit)
    no_pick = {k: v for k, v in rec_kit.items() if k not in ("picks", "reel_marks", "reel_earlier")}
    posting = w.home / "posting.json"
    put(posting, {"interval": 3.5, "reminded": {}, "pieces": [
        {"id": "kit:hannah-reel", "shoot_name": "Hannah", "kind": "reel", "status": "green", "slot": 1, "date": "2026-12-01", "kit": HAN}]})
    posting_was = sha(posting)
    path = "/reel.html?kit=" + quote(HAN) + "&kind=photos"

    # the first reel still shows the Assistant's pick from the kit's record: it is not empty, and stays open
    put(kit / ".kit" / "kit.json", with_pick)
    put(rp, brought_record())
    w.page(path)
    case("a first reel with the Assistant's pick waiting in the kit is not empty: it stays open", read(rp).get("current") == "v1" and "brought_opened" not in read(rp), read(rp).get("current"))

    put(kit / ".kit" / "kit.json", no_pick)
    put(rp, brought_record({"saved": {"picks": [{"n": 1, "h": ""}], "mine": True}}))
    w.page(path)
    case("an open reel that holds something stays open", read(rp).get("current") == "v1" and "brought_opened" not in read(rp), read(rp).get("current"))

    put(rp, brought_record())
    before = read(rp)
    code, page = w.page(path)
    now = read(rp)
    case("the open reel holds nothing and a brought one is there: the page opens the brought one", code == 200 and now.get("current") == "v2"
         and (now.get("saved") or {}).get("picks") == SAVED["picks"], (code, now.get("current"), now.get("saved")))
    case("... the reels are the same reels: no id and no name changed, the empty one kept as it was",
         [(v["id"], v["name"]) for v in now["versions"]] == [("v1", "Reel 1"), ("v2", "Reel 1 (older)")] and now.get("brought_from") == before["brought_from"], now["versions"])
    case("... the counter moved on and the version before is kept beside it", now.get("rev") == before["rev"] + 1 and prev.is_file()
         and read(prev).get("current") == "v1", (now.get("rev"), prev.is_file()))
    case("... it notes that it did so, once", (now.get("brought_opened") or {}).get("from") == "v1" and now["brought_opened"].get("to") == "v2", now.get("brought_opened"))
    case("... which reel a queued post points at is not rewritten: the posting queue's file is byte for byte as it was", sha(posting) == posting_was, None)
    code, st = w.get_json("/reel-state?kit=" + quote(HAN))
    case("... the page's state is the brought reel's (its photos in its order)", code == 200 and st.get("current") == "v2"
         and [x["n"] for x in (st.get("saved") or {}).get("picks") or []] == [2, 5, 3], (code, (st or {}).get("current")))
    was = sha(rp)
    w.page(path)
    w.page("/reel.html?kit=" + quote(HAN))
    case("opened again: nothing is written", sha(rp) == was, None)
    code, j = w.post_json("/reel-version", {"kit": HAN, "op": "switch", "id": "v1"})
    case("they go back to the empty reel on purpose (Your reels)", code == 200 and (j or {}).get("current") == "v1", (code, j))
    was = sha(rp)
    w.page(path)
    case("... and it stays open: the page does not move them again", read(rp).get("current") == "v1" and sha(rp) == was, read(rp).get("current"))

    put(rp, {"v": 1, "rev": 2, "versions": [{"id": "v1", "name": "Reel 1"}, {"id": "v2", "name": "Reel 2", "data": {"saved": dict(SAVED)}}], "current": "v1"})
    w.page(path)
    case("an empty open reel beside a reel that was NOT brought: left alone", read(rp).get("current") == "v1" and "brought_opened" not in read(rp), None)
    put(rp, {"v": 1, "saved": dict(SAVED)})
    was = sha(rp)
    w.page(path)
    case("a shoot with one reel: its record is byte for byte what it was", sha(rp) == was, None)
    put(kit / ".kit" / "kit.json", rec_kit)


def check_brought_talking(w):
    import talking_rec as TR
    kit = w.kit(HAN)
    tp = kit / ".kit" / "talking.json"
    brought = {"video": "hannah talk.mov", "status": "ready", "step": "", "problem": "", "captions": True, "photo_mode": "", "cut": [],
               "brought_from": {"file": "2026-11-01 Hannah.json", "id": "v1", "when": "2026-11-23 10:00:00"}}

    def record(open_fields=None, mark=True):
        d = dict(brought)
        if not mark:
            d.pop("brought_from")
        rec = {"v": 1, "rev": 3, "versions": [{"id": "v1", "name": "Talking reel 1"}, {"id": "v2", "name": "Hannah talking reel", "data": d}],
               "current": "v1", "captions": True, "photo_mode": ""}
        rec.update(open_fields or {})
        return rec

    put(tp, record({"video": "new talk.mov", "status": "ready"}))
    w.page("/talking.html?kit=" + quote(HAN))
    case("talking reels: an open one that has a video stays open", read(tp).get("current") == "v1", read(tp).get("current"))
    put(tp, record(mark=False))
    w.page("/talking.html?kit=" + quote(HAN))
    case("talking reels: an empty open one beside one that was NOT brought is left alone", read(tp).get("current") == "v1", None)
    put(tp, record())
    code, page = w.page("/talking.html?kit=" + quote(HAN))
    now = read(tp)
    case("talking reels: the open one has no video and a brought one is there: the page opens the brought one",
         code == 200 and now.get("current") == "v2" and now.get("video") == "hannah talk.mov", (code, now.get("current"), now.get("video")))
    v1 = next(v for v in now["versions"] if v["id"] == "v1")
    case("... the same reels, by id and name; the empty one is kept and marked as passed over; the version before is kept",
         [(v["id"], v["name"]) for v in now["versions"]] == [("v1", "Talking reel 1"), ("v2", "Hannah talking reel")]
         and (v1.get("data") or {}).get(TR.PASSED_OVER) and now.get("rev") == 4 and (kit / ".kit" / "talking.prev.json").is_file(), (v1, now.get("rev")))
    was = sha(tp)
    w.page("/talking.html?kit=" + quote(HAN))
    case("... opened again: nothing is written", sha(tp) == was, None)
    code, j = w.post_json("/talking-version", {"kit": HAN, "op": "switch", "id": "v1"})
    case("... they go back to the empty one on purpose", code == 200 and (j or {}).get("current") == "v1", (code, j))
    w.page("/talking.html?kit=" + quote(HAN))
    case("... and it stays open", read(tp).get("current") == "v1", read(tp).get("current"))
    put(tp, {"v": 1, "captions": True, "photo_mode": ""})
    was = sha(tp)
    w.page("/talking.html?kit=" + quote(HAN))
    case("talking reels: a shoot with one talking reel: its record is byte for byte what it was", sha(tp) == was, None)


# ---------------------------------------------------------------- in a hidden Chrome

def check_browser(c, w):
    w.unlist(AUR)
    c.open(w.url("/reel.html?kit=" + quote(AUR)))
    said = c.js("(document.getElementById('kitReadyLine')||{}).textContent||''")
    case("in a browser: the page that opens is her line, \"%s\", told to screen readers as a status" % HER_GETTING,
         said == HER_GETTING and c.js("document.getElementById('kitReadyLine').getAttribute('role')") == "status", said)
    c.wait_for("!document.getElementById('kitReadyLine') && document.querySelectorAll('a').length > 2", 30)
    case("... and it turns into the real page by itself, with nobody typing anything", OLD not in c.js("document.body.innerText")
         and HER_GETTING not in c.js("document.body.innerText"), c.js("document.body.innerText")[:200])
    errs = c.page_errors()
    case("... no error on the page", not errs, errs)
    empty = "2026-11-01 Empty"
    put(w.kit(empty) / ".kit" / "kit.json", dict(read(w.kit(empty) / ".kit" / "kit.json")))
    c.open(w.url("/design.html?kit=" + quote(empty)))
    case("in a browser: a kit with no photos reads her line, with no waiting", HER_NO_PHOTOS in c.js("document.body.innerText"), c.js("document.body.innerText")[:200])
    # photos still being copied in, then none after all: the waiting line becomes the line that says why
    late = w.hand_kit("Late", 1)
    only = next((late / "Photos").iterdir())
    os.utime(str(only), None)
    c.open(w.url("/arrange.html?kit=" + quote(late.name) + "&piece=reel"))
    ok = c.js("(document.getElementById('kitReadyLine')||{}).textContent||''") == HER_GETTING
    only.rename(w.aside / "late-photo.jpg")
    c.wait_for("(document.getElementById('kitReadyLine')||{}).textContent===" + json.dumps(HER_NO_PHOTOS), 20)
    case("in a browser: a kit that turns out to have no photos: the waiting line becomes her no-photos line", ok, None)


def summary():
    bad = [n for n, ok in chrome_drive._results if not ok]
    print("\n%d of %d passed" % (len(chrome_drive._results) - len(bad), len(chrome_drive._results)), flush=True)
    for n in bad:
        print("FAILED  " + n, flush=True)
    return 1 if bad else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--work", help="a folder under /private/tmp for this run, kept afterwards")
    ap.add_argument("--port", type=int, default=9620)
    ap.add_argument("--no-chrome", action="store_true")
    a = ap.parse_args()
    if any(p in chrome_drive.NEVER_PORTS or p in (8790, 8791, 8792, 8799) for p in range(a.port, a.port + 20)):
        print("STOP: that port is one a person's own page server uses")
        return 2
    if os.name == "nt" or not shutil.which("sips"):
        skip("the pretend kits are drawn with the Mac's own sips: nothing here runs on this computer")
        return 0
    keep = bool(a.work)
    base = Path(a.work).resolve() if a.work else Path(tempfile.mkdtemp(prefix="kit-ready-check-", dir="/private/tmp")).resolve()
    work = base / time.strftime("run-%H%M%S")
    w = World(work, a.port)
    os.environ.update({k: v for k, v in w.env.items() if k.startswith(("STUDIO_", "ASSISTANT_", "PHOTO_WORDS", "FACES_"))})
    try:
        w.build()
        w.start()
        group("every page makes the list itself and opens", check_pages_open, w)
        group("kits that can't be used say so plainly", check_cant, w)
        group("numbers stay, and photos still being copied are waited for", check_numbers_and_settling, w)
        group("a brought reel opens (the reel page)", check_brought_reel, w)
        group("a brought talking reel opens", check_brought_talking, w)
        w.stop()
        w.start(STUDIO_KIT_READY_PAUSE_FOR_TESTS="5")
        group("her waiting line, and one list for many pages", check_waiting, w)
        if a.no_chrome or not chrome_drive.find_chrome():
            skip("the waiting page in a browser: " + ("not asked for" if a.no_chrome else "no Chrome on this computer"))
        else:
            w.stop()
            w.start(STUDIO_KIT_READY_PAUSE_FOR_TESTS="2")
            with chrome_drive.Chrome(work=str(work), size=(1200, 800)) as c:
                group("the waiting page in a browser", check_browser, c, w)
        w.stop()
        group("kit_ready itself", check_in_process, w)
        group("what the Assistant is told", check_instructions)
    finally:
        w.stop()
        chrome_drive.stop_all()
        if not keep:
            shutil.rmtree(str(base), ignore_errors=True)
        else:
            print("kept: %s" % work, flush=True)
    return summary()


if __name__ == "__main__":
    sys.exit(main())
