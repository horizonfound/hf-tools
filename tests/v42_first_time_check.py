#!/usr/bin/env python3
"""Nicole's v42 first-time how-tos (first_time.py), and the fixes we made underneath them (ours, v42).

    python3 tests/v42_first_time_check.py [--port 9420] [--work <a folder under /private/tmp>] [--chrome]
    lockf -k /private/tmp/hf-chrome.lock python3 tests/guard.py 3000 python3 tests/v42_first_time_check.py --chrome

Without a browser:
  * the record: first visit, seen, done (never unmarked), done also sets seen, unknown names refused;
  * OURS: a damaged first-time.json falls back to the version before, so a page already done stays done (hers saved
    only the one page over every other page's "done");
  * OURS: a first-time.json that is there and can't be read is never written over, and the how-to stays hidden for
    that visit (hers read it as empty and showed every how-to again);
  * OURS: a page name this version doesn't know is kept when the record is written;
  * POST /first-time on the main page server: a known page and what, nothing else, never from another website;
  * the editing queue's own server notes its own how-to only (OURS: any other page is refused);
  * + Add to my library with no library yet makes the library itself (hers), and with the photo drive unplugged
    makes nothing anywhere;
  * OURS: Your library with the photo drive unplugged says so (not the first-time how-to), on the page's data and in
    the chat's commands, which no longer send anyone to Open my library on Your post kits (gone in v42).
With --chrome, in a hidden Chrome (one at a time): Your library's how-to the first time, Got it, then the empty
line (OURS: the page was blank); the drive away (OURS: said, and not counted as seeing the how-to); the editing
queue's how-to and Got it remembered across a reload; the calendar's how-to noted while the grid's (hidden) is not.

Scratch STUDIO_HOME under /private/tmp; never the real ~/.studio, /Volumes or ports 8790-8799.
"""
import argparse
import http.client
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
SCRATCH = "/private/tmp" if os.path.isdir("/private/tmp") else tempfile.gettempdir()   # a PC has no /private/tmp
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPTS = ROOT / "plugins" / "the-engine" / "skills" / "studio-manager" / "scripts"
sys.path.insert(0, str(HERE))
import chrome_drive  # noqa: E402

FAILED, COUNT = [], [0]


def case(name, ok, detail=None):
    COUNT[0] += 1
    if ok:
        print("PASS  " + name, flush=True)
    else:
        FAILED.append(name)
        print("FAIL  " + name + ("   " + repr(detail)[:600] if detail is not None else ""), flush=True)


def group(name):
    print("\n== " + name, flush=True)


def skip(line):
    print("SKIP  " + line, flush=True)


def tree(folder):
    out = []
    for d, ds, fs in os.walk(folder):
        for x in ds + fs:
            out.append(Path(os.path.relpath(os.path.join(d, x), folder)).as_posix())   # the same spelling on a Mac and a PC
    return sorted(out)


import contextlib


@contextlib.contextmanager
def held(f):
    """first-time.json held so another program can't read it or save over it just now. A Mac: no one may read it
    (chmod 0). A PC: chmod only makes a file read-only there (reading still works), so the file is held open with a
    byte-range lock, as a virus checker or another page server holds it: reading it fails (lock violation) and so
    does saving over it (os.replace, WinError 5 or 32)."""
    if os.name == "nt":
        import msvcrt
        size = max(1, f.stat().st_size)
        fh = open(f, "rb+")
        try:
            fh.seek(0)
            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, size)
            try:
                yield
            finally:
                fh.seek(0)
                msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, size)
        finally:
            fh.close()
    else:
        os.chmod(f, 0)
        try:
            yield
        finally:
            os.chmod(f, stat.S_IRUSR | stat.S_IWUSR)


class World:
    """A scratch Assistant: STUDIO_HOME, an Assistant folder with Your Content and no post kit, and its page servers."""

    def __init__(self, work, port):
        self.work = Path(work)
        self.studio = self.work / "studio"
        self.home = self.work / "drive" / "The Assistant"
        self.content = self.home / "Your Content"
        self.away = self.home / "Your Content (away for the test)"
        self.env = dict(os.environ, STUDIO_HOME=str(self.studio), STUDIO_NO_WINDOWS_FOR_TESTS="1",
                        STUDIO_IDEAS_POPUP_FOR_TESTS="off", HOME=str(self.work / "home"))
        self.env.pop("STUDIO_PICK_FOLDER_FOR_TESTS", None)      # the folder window is "closed" in this test
        self.env.pop("GUARD_STOP_LEFTOVERS", None)
        self.want, self.port, self.proc, self.qproc, self.qport = port, None, None, None, None
        self.studio.mkdir(parents=True, exist_ok=True)
        (self.work / "home").mkdir(parents=True, exist_ok=True)
        (self.work / "drive").mkdir(parents=True, exist_ok=True)

    def py(self, code):
        r = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, %r)\n" % str(SCRIPTS) + code],
                           capture_output=True, text=True, env=self.env, timeout=120)
        return r.returncode, (r.stdout + r.stderr).strip()

    def cmd(self, script, *args):
        r = subprocess.run([sys.executable, str(SCRIPTS / script), *args], capture_output=True, text=True, env=self.env, timeout=120)
        return r.returncode, (r.stdout + r.stderr).strip()

    def setup_home(self):
        code, out = self.py("import posts; posts.setup(home_path=%r)" % str(self.home))
        if code != 0:
            raise RuntimeError("posts.setup: " + out[-300:])

    def ft(self):
        try:
            return json.loads((self.studio / "first-time.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def vault(self):
        if not self.content.is_dir():
            return None
        for d in sorted(self.content.iterdir()):
            try:
                if json.loads((d / ".kit" / "kit.json").read_text()).get("vault") is True:
                    return d
            except (OSError, ValueError):
                pass
        return None

    def start(self):
        self.proc = subprocess.Popen([sys.executable, str(SCRIPTS / "posting_queue.py"), "serve", "--port", str(self.want)],
                                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=self.env)
        line = self.proc.stdout.readline()
        m = re.search(r"127\.0\.0\.1:(\d+)/", line)
        if not m:
            raise RuntimeError("the page server did not start (%r)" % line)
        self.port = int(m.group(1))
        import threading
        threading.Thread(target=lambda: [None for _ in self.proc.stdout], daemon=True).start()
        chrome_drive.wait_until(lambda: self.http("GET", "/library")[0] == 200, 30, every=0.1, what="the page server")

    def start_queue(self):
        f = self.studio / "queue-url.txt"
        if f.exists():
            f.unlink()
        self.qproc = subprocess.Popen([sys.executable, str(SCRIPTS / "edit_queue.py"), "serve", "--port", str(self.want + 30)],
                                      env=self.env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        chrome_drive.wait_until(lambda: f.exists() and f.read_text(encoding="utf-8").strip(), 30, every=0.1, what="the queue server")
        self.qport = int(re.search(r":(\d+)/", f.read_text(encoding="utf-8")).group(1))

    def stop(self):
        for p in (self.proc, self.qproc):
            if p and p.poll() is None:
                p.terminate()
                try:
                    p.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    p.kill()
        self.proc = self.qproc = None

    def http(self, method, path, body=None, origin=None, port=None, raw_body=None):
        port = port or self.port
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=60)
        h = {"Host": "127.0.0.1:%d" % port}
        data = None
        if body is not None or raw_body is not None:
            data = raw_body if raw_body is not None else json.dumps(body).encode()
            h["Content-Type"] = "application/json"
            h["Origin"] = origin or ("http://127.0.0.1:%d" % port)
        c.request(method, path, body=data, headers=h)
        r = c.getresponse()
        raw = r.read()
        c.close()
        try:
            j = json.loads(raw.decode())
        except ValueError:
            j = None
        return r.status, j, raw


# ---------- 1. the record ----------

def check_record(w):
    group("the record: seen and done")
    code, out = w.py(r"""
import json, first_time as F
r = {}
r['empty'] = F.load()
r['b0'] = F.block('lead', [('a', 'b')], 'note', page='queue')
r['bad'] = [F.mark('nope', 'seen'), F.mark('queue', 'maybe')]
F.mark('queue', 'seen'); r['b1'] = F.block('lead', [('a', 'b')], 'note', page='queue')
F.mark('library', 'done'); r['lib'] = F.load()['library']
F.mark('queue', 'done'); r['b2'] = F.block('lead', [('a', 'b')], 'note', page='queue')
before = json.dumps(F.load(), sort_keys=True); F.mark('queue', 'seen'); r['never_unmarks'] = json.dumps(F.load(), sort_keys=True) == before
print(json.dumps(r))
""")
    r = json.loads(out.splitlines()[-1]) if code == 0 else {}
    case("no record yet: load is {} and the how-to is drawn hidden, not seen, not done", r.get("empty") == {}
         and "data-seen='0' data-done='0'" in r.get("b0", "") and " hidden" in r.get("b0", ""), (code, out[-400:]))
    case("a name or a what we don't know is refused (False), nothing noted", r.get("bad") == [False, False], r.get("bad"))
    case("seen: drawn with data-seen='1'", "data-seen='1' data-done='0'" in r.get("b1", ""), r.get("b1", "")[:200])
    case("done also notes seen", bool(r.get("lib", {}).get("seen")) and r["lib"].get("seen") == r["lib"].get("done"), r.get("lib"))
    case("done: drawn with data-done='1'; never unmarked", "data-done='1'" in r.get("b2", "") and r.get("never_unmarks") is True, r)


def check_damaged(w):
    group("OURS: a damaged or unreadable record never brings the how-tos back")
    f = w.studio / "first-time.json"
    for x in (f, f.with_name("first-time.prev.json")):
        if x.exists():
            x.unlink()                                       # this test's own scratch record
    code, out = w.py("import first_time as F; F.mark('queue', 'done'); F.mark('calendar', 'seen'); F.mark('library', 'done')")
    f.write_text('{"queue": {"seen": "2026', encoding="utf-8")   # cut short, as a damaged file is
    code, out = w.py("import json, first_time as F; print(json.dumps(F.load())); F.mark('grid', 'seen'); print(json.dumps(F.load()))")
    lines = out.splitlines()
    try:
        first, after = json.loads(lines[-2]), json.loads(lines[-1])
    except (ValueError, IndexError):
        first, after = {}, {}
    case("a damaged first-time.json is read from the version before: the queue and calendar stay noted", code == 0
         and (first.get("queue") or {}).get("done") and (first.get("calendar") or {}).get("seen"), (code, out[-300:]))
    case("... and noting another page keeps them (hers kept only the page just noted)", (after.get("queue") or {}).get("done")
         and (after.get("calendar") or {}).get("seen") and (after.get("grid") or {}).get("seen"), after)
    # a page this version doesn't know (a newer version's) is kept
    d = json.loads(f.read_text(encoding="utf-8"))
    d["someday"] = {"seen": "2027-01-01T00:00:00"}
    f.write_text(json.dumps(d), encoding="utf-8")
    code, out = w.py("import first_time as F; F.mark('ideas', 'seen')")
    d2 = json.loads(f.read_text(encoding="utf-8"))
    case("a page name this version doesn't know is kept when the record is written", code == 0 and d2.get("someday") and d2.get("ideas"), d2)
    # held: a record that is there and can't be read is never written over
    keep = f.read_bytes()
    with held(f):
        code, out = w.py(r"""
import json, first_time as F, this_computer
F.READ_GAP = 0.01
try:
    F.mark('library', 'seen'); r = 'wrote'
except F.CantRead:
    r = 'refused'
print(json.dumps({'mark': r, 'block': F.block('lead', [('a', 'b')], 'note', page='grid')}))
""")
    r = json.loads(out.splitlines()[-1]) if code == 0 else {}
    case("a record that can't be read: mark refuses (CantRead) and the file is byte for byte as it was",
         r.get("mark") == "refused" and f.read_bytes() == keep, (code, out[-300:]))
    case("... and the page draws the how-to hidden for that visit (data-done='1'), never shown again by mistake",
         "data-done='1'" in r.get("block", ""), r.get("block", "")[:200])
    # ours (v42 pc): a record that reads fine but can't be SAVED over just now (a PC: the virus checker or another page
    # server has it open, so os.replace says WinError 5 even after this_computer.replace has waited) is busy too:
    # CantRead, the file as it was, no scratch copy left behind. Played here on either computer by Windows' refusal.
    keep = f.read_bytes()
    code, out = w.py(r"""
import errno, json, os, first_time as F, this_computer
real = os.replace
def refuse(src, dst):
    if str(dst).endswith('first-time.json'):
        raise PermissionError(errno.EACCES, 'Access is denied (played)', str(dst))
    return real(src, dst)
os.replace = refuse
# (a Mac passes the refusal on at once; a PC's this_computer.replace waits its few seconds first)
try:
    F.mark('library', 'seen'); r = 'wrote'
except F.CantRead:
    r = 'refused'
except PermissionError:
    r = 'crashed'
print(json.dumps({'mark': r}))
""")
    r = json.loads(out.splitlines()[-1]) if code == 0 and out else {}
    left = [x.name for x in w.studio.iterdir() if x.name.startswith("first-time.json.") and x.name.endswith(".tmp")]
    case("OURS (v42 pc): a record that can't be saved over (a PC's WinError 5): mark refuses (CantRead), the file is byte "
         "for byte as it was, and no scratch copy is left", r.get("mark") == "refused" and f.read_bytes() == keep and not left,
         (code, out[-300:], left))


# ---------- 2. the routes ----------

def check_routes(w):
    group("POST /first-time (main page server) and the editing queue's own")
    code, j, _ = w.http("POST", "/first-time", {"page": "ideas", "what": "done"})
    case("a known page and what: ok, noted", code == 200 and j.get("ok") and (w.ft().get("ideas") or {}).get("done"), (code, j))
    for body, why in (({"page": "nope", "what": "seen"}, "an unknown page"), ({"page": "grid", "what": "gone"}, "an unknown what"),
                      ({"page": "grid", "what": "seen", "x": 1}, "an extra field"), (["grid"], "a list")):
        code, j, _ = w.http("POST", "/first-time", body)
        case(f"{why} is refused (400)", code == 400 and not (j or {}).get("ok"), (code, j))
    code, j, _ = w.http("POST", "/first-time", {"page": "calendar", "what": "done"}, origin="http://evil.example")
    case("another website is refused (403) and nothing is noted", code == 403 and not (w.ft().get("calendar") or {}).get("done"), (code, w.ft().get("calendar")))
    w.start_queue()
    code, j, _ = w.http("POST", "/queue", {"action": "first_time", "page": "queue", "what": "seen"}, port=w.qport)
    case("the editing queue's server notes its own how-to", code == 200 and (j or {}).get("ok") and (w.ft().get("queue") or {}).get("seen"), (code, j))
    code, j, _ = w.http("POST", "/queue", {"action": "first_time", "page": "calendar", "what": "done"}, port=w.qport)
    case("OURS: ... and refuses any other page's (the calendar's here)", code == 400 and not (w.ft().get("calendar") or {}).get("done"), (code, j))


def check_busy_routes(w):
    group("OURS (v42 pc): both routes answer quietly when first-time.json is busy, and change nothing")
    f = w.studio / "first-time.json"
    d = json.loads(f.read_text(encoding="utf-8"))
    d.pop("queue", None)              # this test's own scratch record: the queue's how-to not noted yet, so a save is due
    d.pop("grid", None)
    f.write_text(json.dumps(d), encoding="utf-8")
    keep = f.read_bytes()
    with held(f):                     # can't be read (a Mac) / held open (a PC)
        code, j, _ = w.http("POST", "/first-time", {"page": "grid", "what": "done"})
        case("held: POST /first-time answers busy (503, ok false, busy), not an error", code == 503 and (j or {}).get("busy") is True
             and (j or {}).get("ok") is False, (code, j))
        code, j, _ = w.http("POST", "/queue", {"action": "first_time", "page": "queue", "what": "done"}, port=w.qport)
        case("held: the editing queue's server answers busy too (not 'the editing queue couldn't be saved')", code == 503
             and (j or {}).get("busy") is True, (code, j))
    case("... and the record is byte for byte as it was", f.read_bytes() == keep)
    if os.name == "nt":
        skip("a folder that can't be written: chmod on a folder does nothing on a PC (the held file above covers it)")
        return
    os.chmod(w.studio, stat.S_IRUSR | stat.S_IXUSR)      # readable, nothing can be saved in it: the PC's refused save
    try:
        code, j, _ = w.http("POST", "/first-time", {"page": "grid", "what": "done"})
        case("can't be saved: POST /first-time answers busy (503), not a 500", code == 503 and (j or {}).get("busy") is True, (code, j))
        code, j, _ = w.http("POST", "/queue", {"action": "first_time", "page": "queue", "what": "done"}, port=w.qport)
        case("can't be saved: the editing queue's server answers busy too", code == 503 and (j or {}).get("busy") is True, (code, j))
    finally:
        os.chmod(w.studio, stat.S_IRWXU)
    case("... and the record is byte for byte as it was", f.read_bytes() == keep)


# ---------- 3. Your library: + Add to my library, and the drive away ----------

def check_library(w):
    group("+ Add to my library with no library yet, and with the drive away")
    os.rename(w.content, w.away)                             # the test's own scratch folder: the "drive" is away
    try:
        before = tree(w.work / "drive")
        code, j, _ = w.http("POST", "/vault-add", {})
        case("the drive away: + Add to my library makes nothing anywhere and says so", code == 200 and not j.get("ok")
             and tree(w.work / "drive") == before, (code, j))
        code, j, _ = w.http("GET", "/library-data")
        case("OURS: /library-data says the drive is away (not the first-time how-to)", code == 200 and j.get("none") and j.get("away") is True, j)
        code, out = w.cmd("library_page.py", "find", "beach")
        case("OURS: the chat's find says the drive isn't plugged in, and never names Open my library", code == 2
             and "plugged in" in out and "Open my library" not in out and "post kits page" not in out, out[-300:])
    finally:
        os.rename(w.away, w.content)
    code, j, _ = w.http("GET", "/library-data")
    case("drive back, no library yet: none, not away", code == 200 and j.get("none") and not j.get("away"), j)
    outside = lambda: [x for x in tree(w.work) if not x.startswith(("drive/The Assistant/Your Content", "studio", "home", "drive/The Assistant/.studio"))]
    before = outside()
    code, j, _ = w.http("POST", "/vault-add", {})
    v = w.vault()
    case("+ Add to my library makes the library itself before it asks for the folder (hers); the window was closed",
         v is not None and v.parent == w.content and (v / "Photos").is_dir() and (v / "Footage").is_dir() and not j.get("ok"), (j, v))
    case("... the library was made only inside Your Content (nothing else on the drive)", outside() == before, (before, outside()))
    code, j, _ = w.http("POST", "/vault-add", {})
    case("a second press makes no second library", len([d for d in w.content.iterdir() if d.name.startswith("My vault")]) == 1, os.listdir(w.content))
    import importlib
    sys.path.insert(0, str(SCRIPTS))
    L = importlib.import_module("library_page")
    case("OURS: no line of Your library sends anyone to Open my library on Your post kits (gone in v42)",
         all("Open my library" not in v for v in L.OUR_WORDS.values() if isinstance(v, str)), [k for k, v in L.OUR_WORDS.items() if isinstance(v, str) and "Open my library" in v])
    src = (SCRIPTS / "library_page.py").read_text(encoding="utf-8")
    case("OURS: the chat commands no longer say Open Your library from the post kits page", "from the post kits page first" not in src)


# ---------- 4. in a browser ----------

def soft_wait(c, cond, secs):
    """Wait, but a page that never gets there is a FAIL in the checks after it, not a stop (so the run reports them)."""
    try:
        c.wait_for(cond, secs)
        return True
    except chrome_drive.Timeout:
        return False


def check_browser(c, w):
    base = "http://127.0.0.1:%d" % w.port
    group("Your library in a browser: the drive away, the first time, Got it, the empty line")
    ft = w.studio / "first-time.json"
    d = w.ft()
    d.pop("library", None)
    ft.write_text(json.dumps(d), encoding="utf-8")            # this test's own scratch record: the library unseen
    # the library made above sits in Your Content; take it out of the way so the page has no library (the test's own folder)
    v = w.vault()
    parked = w.work / "parked-library"
    if v is not None:
        shutil.move(str(v), str(parked))
    os.rename(w.content, w.away)
    try:
        c.open(base + "/library")
        soft_wait(c, "!!document.querySelector('#grid p.empty') && !/^Loading/.test(document.querySelector('#grid p.empty').textContent)", 15)
        time.sleep(2.0)
        q = c.js("({ft: document.getElementById('ftLib').hidden, line: (document.querySelector('#grid p.empty') || {}).textContent || ''})")
        case("OURS: the drive away: the line says so, the how-to is hidden", q["ft"] and "plugged in" in q["line"], q)
        case("OURS: ... and that visit isn't counted as seeing the how-to", "library" not in w.ft(), w.ft().get("library"))
    finally:
        os.rename(w.away, w.content)
    c.open(base + "/library")
    c.wait_for("!document.getElementById('ftLib').hidden", 15)
    chrome_drive.wait_until(lambda: (w.ft().get("library") or {}).get("seen"), 10, every=0.2, what="the library's how-to noted as seen")
    q = c.js("({lede: document.querySelector('header.head .lede').hidden, steps: document.querySelectorAll('#ftLib .ftp').length, label: document.querySelector('#ftLib .fte').textContent})")
    case("no library yet: her how-to shows (How this page works, her four steps), in place of the lede, and is noted seen",
         q["lede"] and q["steps"] == 4 and q["label"] == "How this page works" and (w.ft().get("library") or {}).get("seen"), q)
    c.click("#ftLib .ftok")
    c.wait_for("document.getElementById('ftLib').hidden", 10)
    chrome_drive.wait_until(lambda: (w.ft().get("library") or {}).get("done"), 10, every=0.2, what="Got it noted")
    q = c.js("({line: (document.querySelector('#grid p.empty') || {}).textContent || '', lede: document.querySelector('header.head .lede').hidden})")
    case("OURS: Got it: the how-to goes and the page says the library is empty (it was blank), the lede back",
         q["line"].startswith("Your library is empty so far") and not q["lede"], q)
    # an empty library (made, nothing in it), a later visit: no how-to, the empty line
    if parked.exists():
        shutil.move(str(parked), str(w.content / parked.name.replace("parked-library", "My vault")))
    c.open(base + "/library")
    soft_wait(c, "!!document.querySelector('#grid p.empty') && !/^Loading/.test(document.querySelector('#grid p.empty').textContent)", 15)
    q = c.js("({ft: document.getElementById('ftLib').hidden, line: (document.querySelector('#grid p.empty') || {}).textContent || ''})")
    case("OURS: a later visit to the empty library: no how-to, and the empty line (it was blank)",
         q["ft"] and q["line"].startswith("Your library is empty so far"), q)
    case("no error on the library page", not c.errors, c.errors[:3])

    group("the editing queue in a browser: once Got it, never again")
    qbase = "http://127.0.0.1:%d" % w.qport
    d = w.ft()
    d.pop("queue", None)
    ft.write_text(json.dumps(d), encoding="utf-8")
    c.open(qbase + "/queue.html")
    c.wait_for("!document.getElementById('ft').hidden", 15)
    q = c.js("({h: document.getElementById('count').textContent, talk: [...document.querySelectorAll('.head .talk')].every(t => t.hidden)})")
    case("an empty queue the first time: Your editing queue, her how-to, the long line hidden", q["h"] == "Your editing queue" and q["talk"], q)
    c.click("#ft .ftok")
    chrome_drive.wait_until(lambda: (w.ft().get("queue") or {}).get("done"), 10, every=0.2, what="the queue's Got it noted")
    q = c.js("({h: document.getElementById('count').textContent, empty: !!document.querySelector('#list .empty')})")
    case("Got it: noted done; the queue says All caught up and Nothing waiting", q["h"] == "All caught up" and q["empty"], q)
    c.open(qbase + "/queue.html")
    time.sleep(1.0)
    case("a reload: the how-to stays gone", c.js("document.getElementById('ft').hidden"))

    group("the calendar and the grid: one page, only the view on screen is noted")
    d = w.ft()
    d.pop("calendar", None)
    d.pop("grid", None)
    ft.write_text(json.dumps(d), encoding="utf-8")
    c.open(base + "/calendar")
    c.wait_for("!document.getElementById('ftCal').hidden", 15)
    chrome_drive.wait_until(lambda: (w.ft().get("calendar") or {}).get("seen"), 10, every=0.2, what="the calendar's how-to noted")
    time.sleep(2.0)
    case("the calendar's how-to is noted seen, the grid's (not on screen) is not", (w.ft().get("calendar") or {}).get("seen") and "grid" not in w.ft(), w.ft())
    c.click("button[data-v='grid']")
    chrome_drive.wait_until(lambda: (w.ft().get("grid") or {}).get("seen"), 10, every=0.2, what="the grid's how-to noted")
    case("the grid view shows its how-to, now noted seen", (w.ft().get("grid") or {}).get("seen") and not c.js("document.getElementById('ftGrid').hidden"), w.ft())
    case("no error on the queue or calendar pages", not c.errors, c.errors[:3])


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--port", type=int, default=9420)
    ap.add_argument("--work")
    ap.add_argument("--chrome", action="store_true")
    ap.add_argument("--scripts", help="another copy of the scripts (to see a check fail without its fix)")
    a = ap.parse_args()
    if a.scripts:
        global SCRIPTS
        SCRIPTS = Path(a.scripts).resolve()
    if 8790 <= a.port <= 8799 or a.port in getattr(chrome_drive, "NEVER_PORTS", ()):
        print("STOP: that port is the real Assistant's.")
        return 2
    work = Path(a.work).resolve() if a.work else Path(tempfile.mkdtemp(prefix="hf-v42-ft-", dir=SCRATCH)).resolve()
    if Path(SCRATCH).resolve() not in work.parents:
        print("STOP: --work must be under %s." % SCRATCH)
        return 2
    w = World(work, a.port)
    os.environ.update(STUDIO_HOME=str(w.studio), STUDIO_NO_WINDOWS_FOR_TESTS="1", HOME=str(work / "home"))
    try:
        check_record(w)
        check_damaged(w)
        w.setup_home()
        w.start()
        check_routes(w)
        check_busy_routes(w)
        check_library(w)
        if a.chrome and chrome_drive.find_chrome():
            with chrome_drive.Chrome(work=str(work), size=(1280, 1000)) as c:
                check_browser(c, w)
        else:
            skip("the pages in a browser: " + ("no Chrome on this computer" if a.chrome else "not asked for (--chrome)"))
    finally:
        w.stop()
        chrome_drive.stop_all()
        if not a.work:
            shutil.rmtree(work, ignore_errors=True)     # this run's own scratch folder
    n, bad = COUNT[0], FAILED
    print(f"\n{n - len(bad)} of {n} passed" + (f"; FAILED: {len(bad)}" if bad else ""))
    for f in bad:
        print("  FAILED: " + f)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
