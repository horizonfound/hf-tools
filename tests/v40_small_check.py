#!/usr/bin/env python3
"""Nicole's v40, the four small things, and what was mended under them.

    python3 tests/v40_small_check.py [--only bmp|about|design|steady] [--port 9700] [--work /private/tmp/<a new folder>]
    python3 tests/v40_small_check.py --chrome [--before <a copy of version 20's plugins/the-engine>]
    V40_PLUGIN=<a copy of plugins/the-engine>   try another copy (one with a fix taken out, to see its check FAIL)

Without --chrome nothing here needs a browser. Standard library only, both Pythons (3.9 and 3.12).
  * bmp      pictures.bmp_pixels: BMPs written here by hand. The old kinds (24- and 32-bit, plain) read exactly as before;
             32-bit with color masks (compression 3, what the Mac's sips writes for a photo with a see-through layer),
             with and without a see-through mask, top-down and bottom-up; a BMP cut short or lying about its size is a
             ValueError, quickly, with no big ask for memory, and a contact sheet leaves that square empty instead of
             stopping. On a Mac a real see-through PNG goes through sips and comes out in its colors.
  * about    the twelfth question (goals, after journey): answers saved by version 20 (eleven, finished) read cleanly,
             nothing nags, the page lands on the empty question, the counts say 12, the routes take it, and nothing in
             the parts or the home page still says eleven.
  * design   the designer: no Carousel / Stories switch by the title (the top bar still has both), the scrollbar and the
             wheel are on the page, the Assistant may lay a carousel out with any template but the two side-by-side ones (v41), while every
             layout the photographer can press is still saved as before, and stories are as they were.
  * steady   steady.py: the PC line, a file that is no video, a video under two seconds, more videos than one sheet
             holds, where its sheet goes, what it leaves behind, and that the instructions call it as it is.
             The part that takes stills needs a Mac; run the whole test under the guard then:
                 python3 tests/guard.py 800 python3 tests/v40_small_check.py --only steady
With --chrome (alone, under the guard: lockf -k /private/tmp/hf-chrome.lock python3 tests/guard.py 3000 python3
tests/v40_small_check.py --chrome), the real pages in a hidden Chrome: a normal scroll over the slides moves them
sideways, the wheel still zooms a photo being adjusted, the questions page for someone who finished in version 20, and
Save slides twice over on the same design (with --before, once by version 20's own designer): the same bytes.

Every line says PASS, FAIL or SKIP; it ends "N of M passed." and exits 1 when anything FAILED. Never the real ~/.studio,
never /Volumes, never a window, never ports 8790 to 8799.
"""
import argparse
import hashlib
import http.client
import io
import json
import os
import re
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import tracemalloc
import zlib
from contextlib import redirect_stdout
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PLUGIN = Path(os.environ.get("V40_PLUGIN") or (ROOT / "plugins" / "the-engine")).resolve()
SCRIPTS = PLUGIN / "skills" / "studio-manager" / "scripts"
REEL = PLUGIN / "skills" / "assistant-make-a-reel" / "scripts"
PARTS = PLUGIN / "skills" / "studio-manager" / "parts"
RESULTS = []
MAC = sys.platform == "darwin"

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except (AttributeError, ValueError):
    pass


def case(name, ok, detail=None):
    RESULTS.append((name, bool(ok)))
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok or detail is None else "   (" + str(detail)[:600] + ")"), flush=True)
    return bool(ok)


def skip(line):
    print("SKIP  " + line, flush=True)


def group(name, fn, *a):
    print("\n== " + name, flush=True)
    try:
        fn(*a)
    except BaseException as ex:  # noqa: BLE001
        if isinstance(ex, KeyboardInterrupt):
            raise
        traceback.print_exc()
        case(name + " ran to its end", False, ex.__class__.__name__ + ": " + str(ex)[:300])


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


# ====================================================================== (c) BMPs

def bmp(w, h, bpp=24, comp=0, masks=(), hdr=40, px=b"", off=None):
    """A BMP written by hand. masks: after a 40-byte header (comp 3), or inside a longer one (hdr 56, 108, 124)."""
    m = b"".join(struct.pack("<I", x) for x in masks)
    head = struct.pack("<IiiHHIIiiII", hdr, w, h, 1, bpp, comp, len(px), 2835, 2835, 0, 0)
    if hdr > 40:
        head += m + b"\0" * (hdr - 40 - len(m))
        m = b""
    body = head + m
    o = 14 + len(body) if off is None else off
    return b"BM" + struct.pack("<IHHI", 14 + len(body) + len(px), 0, 0, o) + body + px


def old_reader(d):
    """bmp_pixels as version 20 had it, for the two kinds it read (24- and 32-bit, plain)."""
    off = struct.unpack_from("<I", d, 10)[0]
    w, h = struct.unpack_from("<ii", d, 18)
    bpp = struct.unpack_from("<H", d, 28)[0]
    top_down = h < 0
    h = abs(h)
    step = bpp // 8
    stride = (w * step + 3) & ~3
    rows = []
    for y in range(h):
        src = off + y * stride
        row = bytearray(w * 3)
        for x in range(w):
            b, g, r = d[src + x * step], d[src + x * step + 1], d[src + x * step + 2]
            row[x * 3:x * 3 + 3] = bytes((r, g, b))
        rows.append(bytes(row))
    if not top_down:
        rows.reverse()
    return w, h, rows


def colour(x, y):
    return ((x * 37 + y * 11) % 256, (x * 5 + y * 71 + 9) % 256, (x * 91 + y * 3 + 200) % 256)


def plain_px(w, h, bpp):
    step = bpp // 8
    out = b""
    for y in range(h):
        row = b"".join(bytes(colour(x, y)[::-1]) + (b"\x7f" if step == 4 else b"") for x in range(w))
        out += row + b"\0" * ((4 - len(row) % 4) % 4)
    return out


def masked_px(w, h, masks):
    """Rows of 32-bit pixels laid out by these masks (r, g, b[, a]); each row as the file stores it."""
    sh = [(m & -m).bit_length() - 1 for m in masks]
    out = b""
    for y in range(h):
        for x in range(w):
            r, g, b = colour(x, y)
            v = (r << sh[0]) | (g << sh[1]) | (b << sh[2])
            if len(masks) > 3:
                v |= ((x * 50) % 256) << sh[3]                    # how see-through: never part of the color
            out += struct.pack("<I", v)
    return out


def png_bytes(w, h, px, alpha):
    raw = b"".join(b"\x00" + b"".join(px(x, y) for x in range(w)) for y in range(h))

    def ch(t, d):
        c = t + d
        return struct.pack(">I", len(d)) + c + struct.pack(">I", zlib.crc32(c) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6 if alpha else 2, 0, 0, 0))
            + ch(b"IDAT", zlib.compress(raw)) + ch(b"IEND", b""))


def check_bmp(work):
    import pictures
    work = Path(work) / "bmp"
    work.mkdir(parents=True)
    f = work / "t.bmp"

    def read(data):
        f.write_bytes(data)
        return pictures.bmp_pixels(f)

    def want(w, h, flip=False):
        rows = [b"".join(bytes(colour(x, y)) for x in range(w)) for y in range(h)]
        return w, h, rows[::-1] if flip else rows

    # ---- the old kinds, exactly as before
    same = []
    for bpp in (24, 32):
        for (w, h) in ((1, 1), (2, 2), (3, 5), (5, 3), (7, 4)):
            for sign in (1, -1):
                d = bmp(w, sign * h, bpp, px=plain_px(w, h, bpp))
                same.append(read(d) == old_reader(d) and read(d) == want(w, h, flip=sign > 0))
    case("24- and 32-bit plain BMPs (odd widths, bottom-up and top-down): read exactly as version 20 read them", all(same) and len(same) == 20, same)
    # ---- v40: 32-bit with color masks
    BGRA, RGBA = (0x00FF0000, 0x0000FF00, 0x000000FF, 0xFF000000), (0x000000FF, 0x0000FF00, 0x00FF0000, 0xFF000000)
    ARGB = (0x0000FF00, 0x00FF0000, 0xFF000000, 0x000000FF)
    got = {}
    for name, masks, hdr in (("three masks after a 40-byte header", BGRA[:3], 40), ("four masks after a 40-byte header", BGRA, 40),
                             ("a 56-byte header (masks inside it)", BGRA, 56), ("a 108-byte header", RGBA, 108),
                             ("a 124-byte header, as sips writes", BGRA, 124), ("red in the low byte, no see-through mask", RGBA[:3], 40),
                             ("see-through in the low byte", ARGB, 124)):
        for sign in (1, -1):
            w, h = 5, 3
            d = bmp(w, sign * h, 32, 3, masks=masks, hdr=hdr, px=masked_px(w, h, masks))
            try:
                got[(name, sign)] = read(d) == want(w, h, flip=sign > 0)
            except Exception as ex:  # noqa: BLE001
                got[(name, sign)] = repr(ex)
    for name in sorted({k[0] for k in got}):
        case(f"32-bit with color masks, {name}: every pixel's color, bottom-up and top-down", got[(name, 1)] is True and got[(name, -1)] is True,
             (got[(name, 1)], got[(name, -1)]))
    # ---- hostile and cut short
    good24 = bmp(2, 2, 24, px=plain_px(2, 2, 24))
    bf = bmp(2, 1, 32, 3, masks=BGRA[:3], px=masked_px(2, 1, BGRA[:3]))
    bad = [("a plain BMP cut short in its pixels", good24[:-9]), ("only the start of a header", good24[:30]), ("two letters", b"BM"),
           ("a width in the billions", bmp(0x7FFFFFFF, 1, 24, px=b"\0" * 8)), ("a height in the billions", bmp(2, 0x7FFFFFFF, 24, px=b"\0" * 8)),
           ("the most negative height", bmp(2, -0x80000000, 32, px=b"\0" * 8)), ("a width of nothing", bmp(0, 5, 24)), ("a negative width", bmp(-4, 2, 24, px=b"\0" * 32)),
           ("masks, cut short in its pixels", bf[:-3]), ("masks, cut short in the masks", bf[:58]),
           ("masks, a billion wide", bmp(0x7FFFFFF0, 1, 32, 3, masks=BGRA[:3], px=b"\0" * 8)),
           ("masks, its pixels said to start past the end", bmp(2, 1, 32, 3, masks=BGRA[:3], px=b"\0" * 8, off=5000)),
           ("pixels said to start inside the header", bmp(2, 2, 24, px=plain_px(2, 2, 24), off=4)),
           ("a mask of nothing", bmp(2, 1, 32, 3, masks=(0xFF0000, 0, 0xFF), px=b"\0" * 8)),
           ("16-bit with masks", bmp(2, 1, 16, 3, masks=(0xF800, 0x7E0, 0x1F), px=b"\0" * 4)), ("8-bit", bmp(2, 1, 8, px=b"\0" * 4)),
           ("run-length packed", bmp(2, 1, 24, 1, px=b"\0" * 8))]
    for name, data in bad:
        tracemalloc.start()
        t0 = time.time()
        try:
            read(data)
            out = "it was read"
        except ValueError:
            out = "ValueError"
        except Exception as ex:  # noqa: BLE001
            out = ex.__class__.__name__ + ": " + str(ex)[:120]
        peak = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
        case(f"a BMP that is {name}: a ValueError, at once, asking for no memory to speak of", out == "ValueError" and peak < 4_000_000 and time.time() - t0 < 2,
             (out, f"{peak / 1e6:.1f} MB", round(time.time() - t0, 2)))
    ten = bmp(1, 1, 32, 3, masks=(0x3FF00000, 0x000FFC00, 0x000003FF), px=struct.pack("<I", 0x3FFFFFFF))
    try:
        read(ten)
        out = "read, in some color"
    except ValueError:
        out = "ValueError"
    case("masks of ten bits a color (nothing sips writes) are refused, never read in the wrong colors", out == "ValueError", out)
    # ---- a contact sheet meets a BMP cut short: that square stays empty, the sheet goes on
    if pictures.use_sips():
        real = subprocess.run

        def short_sips(cmd, *a, **k):
            if cmd and cmd[0] == "sips" and "--out" in cmd:
                Path(cmd[cmd.index("--out") + 1]).write_bytes(good24[:-9])
                return subprocess.CompletedProcess(cmd, 0, b"", b"")
            return real(cmd, *a, **k)
        pictures.subprocess.run = short_sips
        try:
            try:
                out = pictures.thumb_rows(work / "any.jpg", 48, work / "thumb.bmp")
            except Exception as ex:  # noqa: BLE001
                out = ex.__class__.__name__
        finally:
            pictures.subprocess.run = real
        case("a small copy that came back cut short: the sheet's square stays empty (None), nothing stops", out is None, out)
        # a real see-through PNG, through sips
        png = work / "see-through.png"
        png.write_bytes(png_bytes(64, 48, lambda x, y: bytes((200, 40, 90, 255)) if x < 32 else bytes((20, 160, 230, 255 if y < 24 else 90)), True))
        tmp = work / "real.bmp"
        t = pictures.thumb_rows(png, 32, tmp)
        d = tmp.read_bytes() if tmp.exists() else b""
        kind = (struct.unpack_from("<H", d, 28)[0], struct.unpack_from("<I", d, 30)[0]) if len(d) > 34 else None
        ok = bool(t) and t[0] == 32 and t[1] == 24
        if ok:
            left, right = tuple(t[2][4][8 * 3:8 * 3 + 3]), tuple(t[2][4][24 * 3:24 * 3 + 3])
            ok = all(abs(a - b) <= 6 for a, b in zip(left, (200, 40, 90))) and all(abs(a - b) <= 6 for a, b in zip(right, (20, 160, 230)))
        case("on a Mac: a PNG with a see-through layer comes back from sips and is drawn in its own colors (it was an empty square)", ok,
             (kind, t and (t[0], t[1], tuple(t[2][4][8 * 3:8 * 3 + 3]), tuple(t[2][4][24 * 3:24 * 3 + 3]))))
        if kind != (32, 3):
            skip(f"sips wrote that PNG as {kind}, not 32-bit with masks, on this Mac: the masks were tried on the hand-made files only")
        plain = work / "plain.png"
        plain.write_bytes(png_bytes(60, 40, lambda x, y: bytes(colour(x // 10, y // 10)), False))
        t = pictures.thumb_rows(plain, 30, tmp)
        d = tmp.read_bytes()
        case("on a Mac: a plain photo's small copy is read exactly as version 20 read it", bool(t) and tuple(t) == old_reader(d)
             and struct.unpack_from("<I", d, 30)[0] == 0, t and t[:2])
    else:
        skip("sips' own BMPs: not on this computer")
    # ---- the PC's way never goes near a BMP
    src = (SCRIPTS / "pictures.py").read_text(encoding="utf-8")
    body = src[src.index("def thumb_rows("):src.index("def size_of(")]
    pc = body[body.index("    im = _open(src, size)"):]
    case("the PC's way (Pillow) is as it was: it never reads a BMP", "bmp_pixels" not in pc and "bmp_pixels" in body[:body.index("    im = _open(src, size)")])


# ====================================================================== (b) the goals question

V20_IDS = ("type", "where", "style", "feel", "journey", "more", "social", "hard", "unshared", "never", "else")
GOALS_Q = "What are your <em>goals</em> with photography?"
GOALS_HINT = ("Think short-term and long-term. Are you hoping to make it your full-time job, book a certain kind of client right "
              "now, make a certain amount of money, or move into a different niche? Whatever you’re working toward, big or small, "
              "tell me about it.")
GOALS_WHY = "This helps me point your posts toward where you want to go, so what you share gets you closer to it."


def v20_record(done=True, ids=V20_IDS):
    return {"v": 1, "answers": {q: "What I said about " + q + ", é and all." for q in ids}, "later": not done,
            "done_at": "2026-12-07T19:04:11" if done else None, "updated": "2026-12-07T19:04:11"}


class World:
    """A scratch Assistant: STUDIO_HOME, an Assistant folder, post kits written by hand (no pictures), a page server."""

    def __init__(self, work, port, plugin=PLUGIN):
        self.work, self.want, self.port, self.proc = Path(work), port, None, None
        self.scripts = Path(plugin) / "skills" / "studio-manager" / "scripts"
        self.studio = self.work / "studio"
        self.home = self.work / "The Assistant"
        self.content = self.home / "Your Content"
        self.env = dict(os.environ, STUDIO_HOME=str(self.studio), STUDIO_NO_WINDOWS_FOR_TESTS="1", STUDIO_IDEAS_POPUP_FOR_TESTS="off",
                        PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1", STUDIO_CARD_FOR_TESTS="none",
                        STUDIO_SAMPLES_FOR_TESTS=str(self.work / "no-samples"), STUDIO_FIRST_DESIGN_FOR_TESTS="plain", FACES_PRETEND="none")

    def run(self, script, *args, env=None):
        p = subprocess.run([sys.executable, str(self.scripts / script)] + [str(a) for a in args], capture_output=True, text=True,
                           encoding="utf-8", env=env or self.env, timeout=180)
        return p.returncode, (p.stdout or "") + (p.stderr or "")

    def setup(self):
        self.studio.mkdir(parents=True, exist_ok=True)
        code, out = self.run("posts.py", "setup", "--home", self.home)
        if code != 0:
            raise RuntimeError("posts.py setup: " + out[-400:])
        self.content.mkdir(parents=True, exist_ok=True)

    def kit(self, folder, name, photos=40):
        k = self.content / folder
        (k / ".kit").mkdir(parents=True)
        (k / "Photos").mkdir()
        rows = [{"n": i, "file": "IMG_%04d.jpg" % i, "w": 1080 if i % 3 else 1600, "h": 1350 if i % 3 else 1067, "way": "tall" if i % 3 else "wide"}
                for i in range(1, photos + 1)]
        for r in rows:
            (k / "Photos" / r["file"]).write_bytes(b"not a picture")
        rec = {"name": name, "folder": folder, "date": folder[:10], "source": "drop", "made": "2026-11-01T10:00:00", "photos": [r["file"] for r in rows]}
        (k / ".kit" / "kit.json").write_text(json.dumps(rec), encoding="utf-8")
        (k / ".kit" / "sheet.json").write_text(json.dumps({"photos": rows}), encoding="utf-8")
        return k

    def start(self):
        p = self.want
        for p in range(self.want, self.want + 80):
            if 8780 <= p <= 8810:
                raise RuntimeError("that port is one the real pages use")
            s = socket.socket()
            try:
                s.bind(("127.0.0.1", p))
                break
            except OSError:
                continue
            finally:
                s.close()
        self.proc = subprocess.Popen([sys.executable, str(self.scripts / "posting_queue.py"), "serve", "--port", str(p)], stdout=subprocess.PIPE,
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
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=90)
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


def check_about(w):
    import about_you as A
    f = w.studio / "about-you.json"
    # ---- the question itself
    at = A.IDS.index("goals") if "goals" in A.IDS else -1
    q = A.QUESTIONS[at] if at >= 0 else None
    case("twelve questions, the new one right after where they are now (question 6 of 12, in Your business)",
         len(A.IDS) == 12 and at == 5 and A.IDS[4] == "journey" and q[1] == 1 and A.PARTS[1] == "Your business"
         and tuple(x for x in A.IDS if x != "goals") == V20_IDS, A.IDS)
    case("her words for it, whole: the question, the line under it and why", q is not None and q[2:] == (GOALS_Q, GOALS_HINT, GOALS_WHY), q)
    case("its heading on Here's what you told me, and every question has one", A.HEADS.get("goals") == "Your goals" and set(A.HEADS) == set(A.IDS))
    # ---- someone who finished in version 20: eleven answers, done
    rec = v20_record()
    f.write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
    before = f.read_bytes()
    d = A.load()
    case("answers saved by version 20 (eleven, finished) read cleanly, every word", d["answers"] == rec["answers"] and d["done_at"] == rec["done_at"])
    case("they are still done: no card on home, no pop-up, nothing to nag", A.status(d) == "done" and A.home_card() == "" and A.home_popup() == "")
    code, out = w.run("about_you.py", "status")
    case("status counts twelve (done 11/12)", code == 0 and out.strip() == "done 11/12", out)
    code, out = w.run("about_you.py", "show")
    case("show counts twelve, gives their eleven answers word for word, and has no line nudging them to the new one",
         code == 0 and "done, 11 of 12 answered." in out and all(rec["answers"][k] in out for k in V20_IDS) and "Your goals" not in out
         and not re.search(r"(?i)remind|still to answer|hasn't answered|not answered|ask them", out), out[:300])
    case("only reading changed nothing in their file", f.read_bytes() == before)
    start, told = A.first_open(d)
    page = A.page_html()
    m = re.search(r"<script type='application/json' id='ay-data'>(.*?)</script>", page, re.S)
    data = json.loads(m.group(1)) if m else {}
    case("the page, opened again, lands on the new, empty question (never on Here's what you told me with a hole in it)",
         (start, told) == (5, False) and data.get("start") == 5 and data.get("told") is False and len(data.get("questions") or []) == 12
         and data["questions"][5]["id"] == "goals" and data["answers"] == rec["answers"], (start, told))
    case("the page counts by its own list (question {i} of {n}, {n} from the questions it was given)",
         "replace('{n}', Q.length)" in A.PAGE_JS and "{i} of {n}" in A.WORDS["of"])
    # ---- someone part way through in version 20
    f.write_text(json.dumps(v20_record(done=False, ids=V20_IDS[:3])), encoding="utf-8")
    card = A.home_card()
    case("part way through in version 20: the card counts out of twelve", "<i>3</i> of 12 answered" in card and A.home_popup() == "", card[:200])
    f.write_text(json.dumps(v20_record(done=False)), encoding="utf-8")
    case("all eleven said but not finished: the card says 11 of 12, and the page lands on goals", "<i>11</i> of 12 answered" in A.home_card()
         and A.first_open(A.load()) == (5, False))
    # ---- the routes take the new answer
    f.write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
    code, j, _ = w.http("POST", "/about-you-done", {})
    case("That's me with the new question unanswered is refused (409), and nothing is written", code == 409 and f.read_bytes() == before, (code, j))
    code, j, _ = w.http("POST", "/about-you-save", {"id": "goals", "text": "Full time by next spring, and more families.", "was": "", "page": "p1", "n": 1})
    now = json.loads(f.read_text(encoding="utf-8"))
    case("the goals answer is saved beside the eleven, which are word for word what they were", code == 200 and j.get("answered") == 12
         and now["answers"].get("goals") == "Full time by next spring, and more families." and {k: now["answers"][k] for k in V20_IDS} == rec["answers"]
         and now["done_at"] == rec["done_at"], (code, j))
    case("the version before is kept beside it", (w.studio / "about-you.prev.json").exists()
         and "goals" not in json.loads((w.studio / "about-you.prev.json").read_text(encoding="utf-8"))["answers"])
    code, j, _ = w.http("POST", "/about-you-save", {"id": "goal", "text": "x"})
    case("a question that isn't one of the twelve is refused", code == 400, code)
    code, j, _ = w.http("POST", "/about-you-done", {})
    case("with all twelve: That's me is taken, and the page now opens on Here's what you told me", code == 200 and j.get("status") == "done"
         and A.first_open(A.load()) == (0, True), (code, j))
    code, out = w.run("about_you.py", "show")
    case("show then gives the goals under Your goals, right after Where you are right now", code == 0 and "12 of 12 answered" in out
         and re.search(r"Where you are right now:\n[^\n]+\n\nYour goals:\nFull time by next spring, and more families\.\n\nWhat you'd love more of:", out) is not None, out[-500:])
    # ---- the autosave and leaving rules of version 20's fixes are still on the page
    js_ = A.PAGE_JS
    case("the page still saves as they talk and as they leave (a second after they stop; pagehide; hidden; a save that outlives the page; the box left half said)",
         all(x in js_ for x in ("setTimeout(auto, 1000)", "addEventListener('pagehide', leaving)", "visibilitychange", "keepalive: t.length < 15000",
                                "sessionStorage.setItem('ayBox'", "aside: true", "page: PAGE, n: ++N")))
    # ---- twelve, wherever it is said
    said = []
    for p in sorted(PARTS.rglob("*.md")) + sorted((PLUGIN / "shared").glob("*.md")) + [SCRIPTS / "home.py", SCRIPTS / "about_you.py", SCRIPTS / "home_base.py", SCRIPTS / "topnav.py"]:
        if not p.is_file():
            continue
        t = p.read_text(encoding="utf-8")
        for mm in re.finditer(r"(?i)\beleven\b[^.\n]{0,40}\b(questions?|answers?)\b|\b11 (questions|answers)\b|\bof 11\b", t):
            said.append(p.name + ": " + mm.group(0))
    part = (PARTS / "about-you.md").read_text(encoding="utf-8")
    case("the instructions say Twelve questions, and nothing the Assistant reads or the home page shows still says eleven", part.count("Twelve questions") == 1 and not said, said)
    case("the instructions say what the page does for someone with a question not answered yet (it opens on that question)",
         "opens on everything they told you" in part and "it opens on that question first" in part)


# ====================================================================== (a) the designer

def check_design(w):
    import arrange
    import design
    import design_page
    import ideas
    kit = w.content / "2026-11-01 Katie Maternity"
    rows = arrange.sheet_rows(kit)
    KQ = quote(kit.name)
    # ---- the page as written
    car, story = design_page.page_html(kit.name), design_page.page_html(kit.name, kind="stories")
    case("no Carousel / Stories switch beside the title, on either designer", all("id='kindnav'" not in p and "class='kindnav'" not in p for p in (car, story))
         and "<span class='eyebrow'>Carousel designer</span><h1 id='title'>" in car)
    code, _, body = w.http("GET", f"/design.html?kit={KQ}")
    served = body.decode("utf-8", "replace")
    code2, _, body2 = w.http("GET", f"/design.html?kit={KQ}&kind=stories")
    served2 = body2.decode("utf-8", "replace")
    href_c, href_s = f"/design.html?kit={KQ}", f"/design.html?kit={KQ}&kind=stories"

    def links(page):
        return [h.replace("&amp;", "&") for h in re.findall(r"<a\b[^>]*\bhref=['\"]([^'\"]+)['\"]", page)]
    case("the top bar's shoot row still leads to both: Carousel and Stories, from the carousel designer", code == 200 and href_c in links(served) and href_s in links(served),
         [h for h in links(served) if "design" in h])
    case("... and from the stories designer", code2 == 200 and href_c in links(served2) and href_s in links(served2), [h for h in links(served2) if "design" in h])
    css = design_page.PAGE_CSS if hasattr(design_page, "PAGE_CSS") else car
    case("the slides' scrollbar is drawn (10 px, with a thumb), and the strip still scrolls sideways only",
         ".stage::-webkit-scrollbar{height:10px}" in car and ".stage::-webkit-scrollbar-thumb{background:" in car and "overflow-x:auto;overflow-y:hidden" in car, css[:0])
    import design_js_edit
    ed = design_js_edit.DESIGN_EDIT_JS
    zoom_at, scroll_at = ed.find("strip.addEventListener('wheel'"), ed.find("stage.addEventListener('wheel'")
    case("the wheel: the photo being adjusted is asked first (it zooms and takes the scroll), then the slides move sideways; a pinch and a sideways swipe are left alone",
         0 < zoom_at < scroll_at and "if (e.defaultPrevented || e.ctrlKey || Math.abs(e.deltaX) > Math.abs(e.deltaY)) return;" in ed[scroll_at:scroll_at + 600]
         and "if (stage.scrollLeft !== was) e.preventDefault();" in ed[scroll_at:scroll_at + 600] and "M.zoomBy(b.zoom, e.deltaY)" in ed[zoom_at:scroll_at])
    # ---- the Assistant's carousel layouts: full and Four only
    lays, K = ideas._layouts_of("carousel")
    nums = iter(range(1, 10 ** 6))

    def part(t):
        return {"layout": t["id"], "photos": [((next(nums) - 1) % len(rows)) + 1 for _ in ideas._frames(t)]}
    refused, taken = [], []
    for t in lays:
        p_ = part(t)
        p_["photos"] = list(range(1, len(p_["photos"]) + 1))
        try:
            design.layout_state("carousel", [p_], rows)
            taken.append(t["id"])
        except ValueError as ex:
            refused.append((t["id"], str(ex)))
    # v41 (Nicole, Dec 14, "switch it back"): the designer's own templates again; only the two that squeeze people side
    # by side stay the photographer's alone (ideas.NOT_OUR_CAROUSEL_LAYOUTS). Her v40 rule (full and Four only) is history.
    NOT = set(ideas.NOT_OUR_CAROUSEL_LAYOUTS)
    case("the Assistant may lay a carousel out with any of the designer's templates but the two that squeeze people side by side (v41)",
         {"full", "cs-4"} <= set(taken) and sorted(i for i, _ in refused) == sorted(NOT) and len(taken) == len(lays) - len(NOT) and len(lays) > 10, (refused, len(lays)))
    case("... in plain words that say why and what to use instead", refused and all("squeezes photos side by side" in why and "Use another of the designer's templates" in why for _, why in refused), refused[:1])
    slays, _ = ideas._layouts_of("stories")
    ok = []
    for t in slays:
        n = len(ideas._frames(t))
        try:
            design.layout_state(design.STORIES, [{"layout": t["id"], "photos": list(range(1, n + 1))}], rows)
            ok.append(True)
        except ValueError as ex:
            ok.append((t["id"], str(ex)))
    SNOT = set(ideas.NOT_OUR_STORIES_LAYOUTS)      # v41: stories the Assistant lays out never put photos in strips on one story
    case("stories: every layout is the Assistant's to use but the ones that put photos in strips on one story (v41)",
         len(ok) > 5 and all((x is True) == (t["id"] not in SNOT) for t, x in zip(slays, ok)) and all("side by side on one story" in x[1] for x in ok if x is not True),
         [x for x in ok if x is not True][:2])
    autos = []
    for n in range(1, 21):
        p_ = design.auto_layout("carousel", list(range(1, n + 1)))
        try:
            st = design.layout_state("carousel", p_, rows) if p_ else None
            autos.append(bool(st) and not {x["layout"] for x in p_} & set(ideas.NOT_OUR_CAROUSEL_LAYOUTS) and sum(len(x["photos"]) for x in p_) == n)
        except ValueError as ex:
            autos.append(str(ex))
    case("a carousel laid out by rule (1 to 20 photos) takes every photo and never trips the refusal", all(x is True for x in autos), autos)
    # ---- the photographer's own designer is untouched: every layout they can press is saved as before
    stamp = w.http("GET", f"/design-state?kit={KQ}")[1].get("stamp")
    made, k = [], 0
    for t in lays:
        if t["id"] in ("full", "cs-4"):
            continue
        n = len(ideas._frames(t))
        st = ideas.design_state("carousel", [{"layout": t["id"], "photos": list(range(1, n + 1))}], {x["n"]: x for x in rows})
        k += 1
        code, j, _ = w.http("POST", "/design-new", {"kit": kit.name, "token": "v40small%04d" % k, "stamp": stamp, "state": st, "name": "Theirs " + t["id"]})
        did = ((j or {}).get("design") or {}).get("id")
        back = design.load_design(kit, did)["state"] if did else None
        made.append(code == 200 and bool(did) and back is not None and [(b.get("n"), b["x"], b["y"], b["w"], b["h"]) for b in back["blocks"]]
                    == [(b.get("n"), b["x"], b["y"], b["w"], b["h"]) for b in st["blocks"]] or (t["id"], code, (j or {}).get("words")))
    case(f"every other layout ({k} of them: two side by side, layered, across two slides, her templates) is still saved from the page as it was laid out",
         made and all(x is True for x in made), [x for x in made if x is not True][:3])
    # an older design with such a layout: opened, changed and saved from the page, and its own frames filled by the Assistant
    side = next(t for t in lays if t["id"] in ideas.NOT_OUR_CAROUSEL_LAYOUTS and len(ideas._frames(t)) == 2)
    st = ideas.design_state("carousel", [{"layout": side["id"], "photos": [1, 2]}, {"layout": "full", "photos": [3]}], {x["n"]: x for x in rows})
    for b in st["blocks"]:
        if b.get("n") == 2:
            b["n"] = None                                   # a frame they emptied
    code, j, _ = w.http("POST", "/design-new", {"kit": kit.name, "token": "v40small9001", "stamp": stamp, "state": st, "name": "Older, side by side"})
    did = ((j or {}).get("design") or {}).get("id")
    d = design.load_design(kit, did)
    st2 = json.loads(json.dumps(d["state"]))
    st2["blocks"][0]["zoom"] = 1.4
    code, j, _ = w.http("POST", "/design", {"kit": kit.name, "kind": "carousel", "design": did, "page": "v40smallpage0001", "base": d.get("rev") or 0, "stamp": stamp, "state": st2, "name": d["name"]})
    case(f"a saved design with two photos side by side (\"{side['id']}\"): a change made on the page is saved over it as ever", code == 200 and (j or {}).get("ok")
         and design.load_design(kit, did)["state"]["blocks"][0]["zoom"] == 1.4, (code, j))
    res, words, _ = design.fill(kit, [9], did, kind="carousel")
    back = design.load_design(kit, did)["state"]
    case("... and the Assistant can still put a photo in its empty frame (filling their frames is not laying out)", res == "done"
         and sorted(b["n"] for b in back["blocks"] if not b.get("type")) == [1, 3, 9] and len(back["blocks"]) == 3, (res, words))
    res, words, _ = design.fill(kit, [], did, replace=True, kind="carousel", layouts=[{"layout": side["id"], "photos": [4, 5]}])
    case("... while a side-by-side layout of the Assistant's own choosing is refused, and nothing is changed",
         res == "problem" and "squeezes photos side by side" in words and "Nothing was changed" in words and design.load_design(kit, did)["state"] == back, (res, words))
    res, words, _ = design.fill(kit, [], did, replace=True, kind="carousel", layouts=[{"layout": "CS-4", "photos": [4, 5, 6, 7]}, {"layout": "full", "photos": [8]}])
    case("full and Four, by their ids in any case, are laid out", res == "done" and sorted(b["n"] for b in design.load_design(kit, did)["state"]["blocks"]) == [4, 5, 6, 7, 8], (res, words))
    for junk in ("junk", [None], [{"photos": [1]}], [], [{"layout": 7, "photos": [1]}]):
        try:
            res, words, _ = design.fill(kit, [], did, replace=True, kind="carousel", layouts=junk)
        except Exception as ex:  # noqa: BLE001
            res, words = "raised", repr(ex)
        if not case(f"layouts that are no layouts ({json.dumps(junk)[:30]}) are a plain problem, never a Python error", res == "problem" and "Nothing was changed" in words, (res, words)):
            break
    # ---- what the Assistant is told before it picks
    buf = io.StringIO()
    with redirect_stdout(buf):
        design.cmd_note(kit, did, kind="carousel")
    note = buf.getvalue()
    lay_line = next((ln for ln in note.splitlines() if ln.startswith("LAYOUTS:")), "")
    case("design.py note for a carousel names the two layouts it may use, and no longer sends it to layouts it will be refused",
         '"full" and "cs-4"' in lay_line and "--layouts <file>" in lay_line and not re.search(r"layered|overlapping|across two slides|mixed sizes", lay_line), lay_line)
    buf = io.StringIO()
    with redirect_stdout(buf):
        design.cmd_note(kit, None, kind=design.STORIES)
    lay_line = next((ln for ln in buf.getvalue().splitlines() if ln.startswith("LAYOUTS:")), "")
    case("... and for stories it says what it always said", "ideas.py layouts --kind stories lists them" in lay_line and "a layered or overlapping set" in lay_line, lay_line)


# ====================================================================== (d) steady.py

def run_steady(args, env, timeout=300):
    p = subprocess.run([sys.executable, str(REEL / "steady.py")] + [str(a) for a in args], capture_output=True, env=env, timeout=timeout)
    return p.returncode, p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace")


def png_size(p):
    d = Path(p).read_bytes()
    return struct.unpack(">II", d[16:24]) if d[:8] == b"\x89PNG\r\n\x1a\n" else None


def check_steady(work):
    work = Path(work) / "steady"
    studio = work / "studio"
    studio.mkdir(parents=True)
    tmp = work / "tmp"
    tmp.mkdir()
    env = dict(os.environ, STUDIO_HOME=str(studio), TMPDIR=str(tmp), TEMP=str(tmp), TMP=str(tmp), PYTHONDONTWRITEBYTECODE="1", STUDIO_NO_WINDOWS_FOR_TESTS="1")
    env.pop("PYTHONIOENCODING", None)
    env.pop("PYTHONUTF8", None)
    src = (REEL / "steady.py").read_text(encoding="utf-8")
    # ---- as written
    case("it takes its stills through video.py (its turn, the Mac's own tools) and starts no program of its own",
         "video.stills(" in src and "video.facts(" in src and not re.search(r"\bsubprocess\b|osascript|ffmpeg|afconvert|\bsips\b|os\.system|Popen", src))
    case("nothing in it writes to, moves or removes a video (it opens no file itself; what it clears is its own scratch folder)",
         not re.search(r"\.unlink\(|os\.remove|\.rename\(|os\.replace|write_bytes|write_text|open\(", src)
         and re.findall(r"shutil\.\w+\(([^,)]*)", src) == ["scratch"], re.findall(r"shutil\.\w+\([^)]*\)", src))
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "check_pc.py")], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    mine = [ln for ln in (r.stdout + r.stderr).splitlines() if re.search(r"\b(steady|pictures|about_you|design|design_page|design_js_edit)\.py:", ln)]
    case("tools/check_pc.py finds nothing Mac-only in steady.py or the lane's other scripts", not mine, mine)
    # ---- the instructions call it as it is
    part = (PARTS / "single-post-ideas.md").read_text(encoding="utf-8") if (PARTS / "single-post-ideas.md").is_file() else ""
    calls = re.findall(r"`python3 <reel scripts>/steady\.py ([^`]*)`", part)
    sys.path.insert(0, str(REEL))
    good = []
    for c in calls:
        opts = re.findall(r"(--[a-z-]+)", re.sub(r'"[^"]*"', '""', c))
        good.append(set(opts) <= {"--out", "--span"} and re.match(r'^"<that post kit>/Footage"', c) is not None)
    case("parts/single-post-ideas.md calls it with what it takes (a post kit's Footage folder; only --out and --span beside it)", bool(calls) and all(good), calls)
    # ---- a PC, and nothing to look at
    foot = work / "The Assistant" / "Your Content" / "2026-11-01 Beach" / "Footage"
    foot.mkdir(parents=True)
    (foot.parent / ".kit").mkdir()
    (foot / "a clip.mov").write_bytes(b"\0" * 64)
    code, out, err = run_steady([foot], dict(env, ASSISTANT_NO_AVFOUNDATION="1"))
    if "can't look inside videos yet" in out or MAC:
        case("where the Mac's video tools aren't (a PC): one plain line, exit 2, no Python error, nothing made",
             code == 2 and out.strip().startswith("This computer can't look inside videos yet") and "Choose the clips by eye." in out and "Traceback" not in err
             and not (foot.parent / ".kit" / "steady").exists() and not list(tmp.iterdir()), (code, out, err[-200:]))
    else:
        skip("the PC line: this PC has its video add-on, so steady.py goes on to look")
    (foot / "a clip.mov").unlink()
    (foot / "notes.txt").write_text("not a video", encoding="utf-8")
    (foot / ".hidden.mov").write_bytes(b"x")
    code, out, err = run_steady([foot], env)
    if "can't look inside videos yet" not in out:
        case("a folder with no videos (a text file, a hidden file): \"No videos there.\", exit 2", code == 2 and out.strip() == "No videos there." and "Traceback" not in err, (code, out, err[-200:]))
    (foot / "notes.txt").unlink()
    (foot / ".hidden.mov").unlink()
    # ---- a file that only looks like a video: its own line, never the end of the run (any computer)
    import steady
    import video
    bad = work / "bad"
    bad.mkdir()
    (bad / "broken.mp4").write_bytes(b"this is not a video at all " * 40)
    (bad / "empty.mov").write_bytes(b"")
    got = []
    for name in ("broken.mp4", "empty.mov", "gone.mov"):
        try:
            got.append(steady.measure(bad / name))
        except Exception as ex:  # noqa: BLE001
            got.append(ex.__class__.__name__ + ": " + str(ex)[:80])
    case("a damaged file, an empty file and a file that has gone: each is {name, error} from measure(), never a Python error",
         all(isinstance(g, dict) and g.get("error") and set(g) == {"name", "error"} for g in got), got)
    # ---- how steady and shaky are told apart (the arithmetic, with the stills played by the test)
    real = (video.facts, video.stills, steady._pixels)
    flat, wild = [100] * (48 * 27), None

    def fake_stills(path, times, into, name="look", edge=0, f=None, **k):
        return {"ok": True, "folder": str(into), "stills": [{"asked": t, "at": t, "file": "%d-%s.jpg" % (i, "b" if i % 2 else "a")} for i, t in enumerate(times)]}
    try:
        video.facts = lambda p: {"length": 20.0, "fps": 30, "w": 1920, "h": 1080}
        video.stills = fake_stills
        steady._pixels = lambda jpg, tmp_: ([100 + (30 if str(jpg).endswith("b.jpg") else 0)] * (48 * 27), 48)
        shaky = steady.measure(bad / "x.mov")
        steady._pixels = lambda jpg, tmp_: (list(flat), 48)
        calm = steady.measure(bad / "x.mov")
        # a video this computer can't take stills from (an iPhone's High Efficiency video on a PC without its add-on)
        import this_computer as tc
        video.stills = lambda *a_, **k_: {"ok": False, "state": "hevc_pc", "words": tc.HEVC_HELP}
        hevc = steady.measure(bad / "x.mov")
        video.stills = lambda *a_, **k_: {"ok": True, "folder": str(bad), "stills": [{"asked": 1.0, "error": "out of time"}] * 24}
        none = steady.measure(bad / "x.mov")
    finally:
        video.facts, video.stills, steady._pixels = real
    case("a video no still can be taken from here (High Efficiency on a PC without its add-on; stills that all failed): said in that video's line, in the PC's own words, never an error",
         hevc == {"name": "x.mov", "error": tc.HEVC_HELP} and none == {"name": "x.mov", "error": "no stills"}, (hevc, none))
    case("a clip whose steadiest place still jumps past 10 is shaky all the way through; a still one is not",
         shaky.get("shaky") is True and shaky.get("jump") == 30.0 and calm.get("shaky") is False and calm.get("jump") == 0.0, (shaky, calm))
    case("a 20-second clip is looked at in its middle (4 to 15 s), and the two seconds it names lie inside the clip",
         0 <= calm["start"] < calm["end"] <= 20 and round(calm["end"] - calm["start"], 1) == 2.0, calm)
    # ---- more videos than one sheet holds (in this process, the measuring played by the test)
    import reel
    can_draw = video.can_look()
    if can_draw:
        many = work / "many"
        many.mkdir()
        pic = work / "one.png"
        pic.write_bytes(png_bytes(64, 36, lambda x, y: bytes((40, 120, 200)), False))
        n_vid = reel.PER_SHEET + 5
        for i in range(n_vid):
            (many / ("clip %03d.mov" % i)).write_bytes(b"x")
        out_dir = work / "many-out"
        real_measure, argv = steady.measure, sys.argv
        steady.measure = lambda p, span=2.0, scratch=None: {"name": Path(p).name, "length": 9.0, "start": 1.0, "end": 3.0, "jump": 0.5, "shaky": False, "still": str(pic)}
        sys.argv = ["steady.py", str(many), "--out", str(out_dir)]
        buf = io.StringIO()
        old_tmp = tempfile.tempdir
        tempfile.tempdir = str(tmp)
        try:
            with redirect_stdout(buf):
                steady.main()
        finally:
            steady.measure, sys.argv, tempfile.tempdir = real_measure, argv, old_tmp
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
        sheets = sorted(p.name for p in out_dir.glob("*.png"))
        said = re.findall(r"^Sheet: (.*)$", buf.getvalue(), re.M)
        rows1 = (reel.PER_SHEET + 5) // 6
        case(f"{n_vid} videos: two sheets, each under a name of its own (the second was written over the first)",
             sheets == ["steadiest 2.png", "steadiest.png"] and len(said) == 2 and len(set(said)) == 2
             and png_size(out_dir / "steadiest.png")[1] == rows1 * 208 + 8 and png_size(out_dir / "steadiest 2.png")[1] == 216, (sheets, said))
        case("... and its own stills folder is cleared afterwards (the picture it was handed is not its own, and stays)", not list(tmp.iterdir()) and pic.exists(), list(tmp.iterdir()))
    else:
        skip("the sheets: this computer can't look inside videos")
    # ---- real clips (a Mac): tiny ones made here, as tests/video_check.py makes them
    import this_computer
    if not (this_computer.MAC and video.avfoundation_here()):
        skip("steady.py on real clips: needs a Mac (AVFoundation)")
        return
    os.environ["STUDIO_HOME"] = str(studio)                 # the video lock is the test's own
    case("the video turn it waits for is the test's own (in its STUDIO_HOME), never the real ~/.studio's", str(video.lock_path()).startswith(str(work)), video.lock_path())
    sys.path.insert(0, str(HERE))
    import video_check as vc
    cols = ";".join(",".join(map(str, c)) for c in vc.COLOURS)
    vc.js("picture", str(foot / "long.mov"), "320", "180", "8", "30", cols)
    vc.js("picture", str(foot / "short.mov"), "320", "180", "1", "30", cols)
    vc.js("picture", str(foot / "tiny.mov"), "320", "180", "0.2", "30", cols)
    shutil.copyfile(str(foot / "short.mov"), str(foot / "Café été 🎬.mov"))
    (foot / "broken.mp4").write_bytes(b"this is not a video at all " * 40)
    (foot / "empty.mov").write_bytes(b"")
    # the first file it meets (by name: a plain A with its accent after it, as a Mac stores it) is damaged AND has letters plain output can't hold: its "couldn't look" line is
    # the first thing printed, before anything else has had the chance to set the output right
    (foot / "A\u0300lbum e\u0301.mp4").write_bytes(b"not a video either " * 40)
    before = {p.name: (sha(p), p.stat().st_mtime_ns) for p in foot.iterdir()}
    code, out, err = run_steady([foot], dict(env, PYTHONIOENCODING="ascii"))
    lines = [ln for ln in out.splitlines() if re.match(r"^\d+\. ", ln)]
    res = None
    try:
        res = json.loads(out.strip().splitlines()[-1])
    except (ValueError, IndexError):
        pass
    by = {r["name"].encode("utf-8", "replace").decode("utf-8"): r for r in (res or [])}
    case("seven files, two of them damaged (the first with accents in its name), one empty, one with an emoji in its name, output that can't hold those letters: it runs to its end (exit 0)",
         code == 0 and "Traceback" not in err and len(lines) == 7 and res is not None and len(res) == 7 and res[0].get("error") and "lbum" in res[0]["name"], (code, err[-300:], out[-300:]))
    if res is None:
        return
    errs = sorted(r["name"] for r in res if r.get("error") and "lbum" not in r["name"])
    case("the damaged files and the empty one each get a \"couldn't look\" line; the four videos are measured", errs == ["broken.mp4", "empty.mov"]
         and sum(1 for ln in lines if "couldn't look (" in ln) == 3 and sum(1 for ln in lines if "steadiest " in ln) == 4, (errs, lines))
    lng = next((r for r in res if r["name"] == "long.mov"), {})
    case("the 8-second video: its steadiest two seconds, inside its middle", lng.get("length") == 8.0 and 0 <= lng.get("start", -1) < lng.get("end", 0) <= 8.0
         and round(lng["end"] - lng["start"], 1) == 2.0 and lng.get("shaky") is False, lng)
    shorts = [r for r in res if not r.get("error") and r["name"] != "long.mov"]
    case("a video under two seconds (1 s, and 0.2 s): measured, its seconds from 0 to its own end, never past it",
         len(shorts) == 3 and all(r["start"] == 0.0 and r["end"] == r["length"] and r["length"] in (1.0, 0.2) for r in shorts), shorts)
    case("what it prints for Claude carries names and numbers only: no path to a video, no still", all("still" not in r and "/" not in r["name"] for r in res)
         and str(foot) not in out.replace(str(foot.parent / ".kit"), ""), out[-300:])
    kitdir = foot.parent / ".kit" / "steady"
    sheet1 = kitdir / "steadiest.png"
    said = re.findall(r"^Sheet: (.*)$", out, re.M)
    size = png_size(sheet1) if sheet1.exists() else None
    case("one sheet, a PNG, in the post kit's own hidden folder (.kit/steady), never beside their videos",
         said == [str(sheet1)] and size == (6 * 208 + 8, 216) and sorted(p.name for p in kitdir.iterdir()) == ["steadiest.png"], (said, size))
    d = zlib.decompress(sheet1.read_bytes()[41:-16]) if size else b""
    w_ = 6 * 208 + 8
    px = [tuple(d[(y * (w_ * 3 + 1)) + 1 + x * 3:(y * (w_ * 3 + 1)) + 4 + x * 3]) for y in (150,) for x in (2 * 208 + 150, 3 * 208 + 150)] if d else []
    case("the sheet has the videos' pictures on it (drawn here, with nothing installed), in the squares of the videos that could be looked at",
         len(px) == 2 and all(max(p) > 90 and p != (30, 30, 30) for p in px), px)
    after = {p.name: (sha(p), p.stat().st_mtime_ns) for p in foot.iterdir()}
    case("the Footage folder is exactly as it was: every video byte for byte, no new file", after == before, sorted(set(after) ^ set(before)))
    case("nothing is left in the computer's temp folder, and the only thing in the Assistant's own folder is the video turn's lock",
         not list(tmp.iterdir()) and sorted(p.name for p in studio.iterdir()) == ["video.lock"], (list(tmp.iterdir()), sorted(p.name for p in studio.iterdir())))
    first = sha(sheet1)
    code, out, err = run_steady([foot / "long.mov", "--span", "1"], env)
    res2 = json.loads(out.strip().splitlines()[-1]) if code == 0 else []
    case("run again on one video, with --span 1: a second sheet under a new name, the first never written over; one second named",
         code == 0 and sorted(p.name for p in kitdir.iterdir()) == ["steadiest 2.png", "steadiest.png"] and sha(sheet1) == first
         and len(res2) == 1 and round(res2[0]["end"] - res2[0]["start"], 1) == 1.0, (code, out[-200:], err[-200:]))
    loose = work / "loose"
    loose.mkdir()
    shutil.copyfile(str(foot / "short.mov"), str(loose / "clip.mov"))
    code, out, err = run_steady([loose / "clip.mov"], env)
    said = re.findall(r"^Sheet: (.*)$", out, re.M)
    case("a video that is in no post kit: its sheet goes in a scratch folder, never beside the video", code == 0 and len(said) == 1
         and str(tmp.resolve()) in str(Path(said[0]).resolve()) and Path(said[0]).is_file() and sorted(p.name for p in loose.iterdir()) == ["clip.mov"], (said, sorted(p.name for p in loose.iterdir())))
    out_dir = work / "asked"
    code, out, err = run_steady([loose, "--out", out_dir], env)
    case("--out: the sheet goes where it was told, in a folder made for it", code == 0 and sorted(p.name for p in out_dir.iterdir()) == ["steadiest.png"], (code, out[-200:]))
    # a turn that doesn't come: said in its line, never a hang or an error
    held = open(str(video.lock_path()), "a", encoding="utf-8")
    try:
        if this_computer.try_lock(held):
            real_wait = video.TURN_WAIT
            t0 = time.time()
            src_run = ("import sys; sys.path.insert(0, %r); import video; video.TURN_WAIT = 1.0\n"
                       "_s = video.stills\n"
                       "def quick(*a, **k):\n    k['wait'] = 1.0\n    return _s(*a, **k)\n"
                       "video.stills = quick\nimport steady; sys.argv = ['steady.py', %r]; steady.main()\n") % (str(REEL), str(loose / "clip.mov"))
            p = subprocess.run([sys.executable, "-c", src_run], capture_output=True, env=env, timeout=120)
            o = p.stdout.decode("utf-8", "replace")
            case("another video job holds the computer's one video turn: steady.py waits its turn, then says it couldn't look, and ends (no second video program beside it)",
                 p.returncode == 0 and "couldn't look (" in o and "Traceback" not in p.stderr.decode("utf-8", "replace") and time.time() - t0 < 60, (p.returncode, o[-300:], p.stderr[-300:]))
            del real_wait
            this_computer.unlock(held)
    finally:
        held.close()


# ====================================================================== --chrome

NO_FINDER_JS = "window.open = function(){ return null; };"


def fake_kit(target, name, photos):
    r = subprocess.run([sys.executable, str(HERE / "fake_kit.py"), str(target), "--photos", str(photos), "--name", name], capture_output=True, text=True, timeout=900)
    if r.returncode != 0:
        raise RuntimeError("fake_kit.py: " + (r.stdout + r.stderr)[-400:])


def frame(i, n, x, y=0, w=1080, h=1350):
    return {"id": i, "n": n, "x": x, "y": y, "w": w, "h": h, "ox": 0.5, "oy": 0.5, "zoom": 1}


class Fake(World):
    """A scratch Assistant made by tests/fake_kit.py (real pictures), served by this copy of the plugin."""

    def __init__(self, target, port, plugin=PLUGIN):
        World.__init__(self, target, port, plugin)
        self.studio = Path(target) / "studio"
        self.env["STUDIO_HOME"] = str(self.studio)
        self.env.pop("STUDIO_FIRST_DESIGN_FOR_TESTS", None)
        self.env["STUDIO_FIRST_DESIGN_FOR_TESTS"] = "plain"


def ready(c, n=None):
    c.wait_for("window.Designer && Designer.saver && Designer.st && Designer.S && document.querySelectorAll('#thumbs .th').length === Designer.S.total", 40,
               tell="document.body.innerText.slice(0, 200)")


def save_slides_run(cd, target, port, plugin, state, name, tag):
    """Make the same pretend shoot, lay the same design on it, press Save slides in a hidden Chrome: {file name: sha256}."""
    fake_kit(target, "Slide beach", 10)
    w = Fake(target, port, plugin)
    kit_name = "2026-11-01 Slide beach"
    kit = Path(target) / "The Assistant" / "Your Content" / kit_name
    KQ = quote(kit_name)
    w.start()
    try:
        stamp = w.http("GET", f"/design-state?kit={KQ}")[1]["stamp"]
        code, j, _ = w.http("POST", "/design-new", {"kit": kit_name, "token": "v40bytes0001", "stamp": stamp, "state": state, "name": name})
        did = j["design"]["id"]
        with cd.Chrome(work=Path(target) / ("chrome-" + tag), size=(1400, 1000)) as c:
            c.init_script(NO_FINDER_JS)
            c.open(w.url(f"/design.html?kit={KQ}&design={did}"))
            ready(c)
            # the shoot is brand new: let its small copies be made before Save slides is pressed (pressed in that
            # first second or two, the page said "Photo 2 can't be read", with this designer and version 20's alike)
            end = time.time() + 90
            prev = kit / ".kit" / "previews"
            while time.time() < end and len([x for x in (os.listdir(str(prev)) if prev.is_dir() else []) if "-1600-" in x and x.endswith(".jpg")]) < 10:
                time.sleep(0.3)
            c.wait_for("Array.from(document.querySelectorAll('#thumbs .th img')).every(function(i){ return i.complete && i.naturalWidth > 0; })", 60)
            time.sleep(1.0)
            c.click("#save-slides")
            c.wait_for("!Designer.saver.busy() || Designer.saver.asking()", 120, tell="document.getElementById('save-line').textContent")
            line = c.text("#save-line")
            errs = c.page_errors()
        files = sorted((kit / "Carousel").glob(name + " - slide *.jpg"))
        return {"line": line, "errors": errs, "files": {p.name: sha(p) for p in files}, "sizes": {p.name: p.stat().st_size for p in files}}
    finally:
        w.stop()


def check_chrome(work, port, before):
    sys.path.insert(0, str(HERE))
    import chrome_drive as cd
    if not cd.find_chrome():
        skip("the real pages: no Chrome on this computer")
        return
    work = Path(work)
    # ---------- the designer: scrolling ----------
    target = work / "scroll"
    fake_kit(target, "Scroll beach", 12)
    w = Fake(target, port)
    kit_name = "2026-11-01 Scroll beach"
    KQ = quote(kit_name)
    w.start()
    try:
        stamp = w.http("GET", f"/design-state?kit={KQ}")[1]["stamp"]
        st = {"slides": 9, "bg": "#ffffff", "blocks": [frame(i, i, (i - 1) * 1080) for i in range(1, 10)]}
        code, j, _ = w.http("POST", "/design-new", {"kit": kit_name, "token": "v40scroll0001", "stamp": stamp, "state": st, "name": "Nine slides"})
        did = j["design"]["id"]
        sst = {"slides": 8, "bg": "#ffffff", "blocks": [frame(i, i, (i - 1) * 1080, 0, 1080, 1920) for i in range(1, 9)]}
        code, j, _ = w.http("POST", "/design-new", {"kit": kit_name, "token": "v40scroll0002", "stamp": stamp, "state": sst, "name": "Eight stories", "kind": "stories"})
        sid = ((j or {}).get("design") or {}).get("id")
        with cd.Chrome(work=work / "chrome-scroll", size=(1280, 900)) as c:
            c.init_script(NO_FINDER_JS)
            c.open(w.url(f"/design.html?kit={KQ}&design={did}"))
            ready(c)
            S = "document.getElementById('stage')"

            def left():
                return c.js(S + ".scrollLeft")

            def watch():
                c.js("window.__dp = null; window.addEventListener('wheel', function(e){ window.__dp = e.defaultPrevented; }, {once: true});")
            case("designer: no Carousel / Stories switch by the title; the top bar's shoot row has both", c.count("#kindnav") == 0
                 and c.js("!!Array.from(document.querySelectorAll('a')).find(a => /kind=stories/.test(a.getAttribute('href') || ''))")
                 and c.js("!!Array.from(document.querySelectorAll('a')).find(a => /^\\/design\\.html\\?kit=[^&]+$/.test(a.getAttribute('href') || ''))"))
            wide = c.js(S + ".scrollWidth > " + S + ".clientWidth + 1")
            bar = c.js("getComputedStyle(" + S + ", '::-webkit-scrollbar').height")
            case("designer: nine slides are wider than the window, and the strip shows a scrollbar (10 px)", wide and left() == 0 and bar == "10px", (wide, bar))
            y0 = c.js("window.scrollY")
            watch()
            c.wheel("#stage", 300)
            c.wait_for(S + ".scrollLeft > 0", 5)
            case("designer: a normal scroll (the wheel, down) over the slides moves them sideways, and the page itself stays where it was",
                 left() > 0 and c.js("window.scrollY") == y0 and c.js("window.__dp") is True, (left(), c.js("window.scrollY"), c.js("window.__dp")))
            at = left()
            c.wheel("#stage", -120)
            c.wait_for(S + ".scrollLeft < %d" % at, 5)
            case("designer: scrolling up moves them back", left() < at, (at, left()))
            c.js(S + ".scrollLeft = 200")
            at = left()
            watch()
            c.wheel("#stage", 20, dx=160)
            time.sleep(0.4)
            case("designer: a sideways swipe is left to the browser, as before (the page's script doesn't take it)", c.js("window.__dp") is False, c.js("window.__dp"))
            c.js(S + ".scrollLeft = " + S + ".scrollWidth")
            time.sleep(0.2)
            end = left()
            watch()
            c.wheel("#stage", 300)
            time.sleep(0.3)
            case("designer: at the last slide the scroll is not swallowed (the page may scroll as usual)", left() == end and c.js("window.__dp") is False, (end, left(), c.js("window.__dp")))
            # a photo being adjusted: the wheel zooms it, the slides stay put
            c.js(S + ".scrollLeft = 60")
            time.sleep(0.2)
            c.double_click("#strip .blk")
            c.wait_for("Designer.adjust === true", 5)
            z0 = c.js("Designer.selected().zoom")
            c.wheel("#strip .blk", -240)
            c.wait_for("Designer.selected().zoom !== %s" % json.dumps(z0), 5)
            case("designer: while a photo is being adjusted in its frame the wheel still zooms it, and the slides do not move",
                 c.js("Designer.selected().zoom") > z0 and left() == 60, (z0, c.js("Designer.selected().zoom"), left()))
            c.key("Escape")
            case("designer: nothing went wrong on the page", not c.page_errors(), c.page_errors())
            # stories
            if sid:
                c.open(w.url(f"/design.html?kit={KQ}&kind=stories&design={sid}"))
                ready(c)
                c.js("var g = document.getElementById('gallery'); if (g && !g.hidden) { var x = g.querySelector('[data-close], .x, .close'); if (x) x.click(); }")
                if c.js(S + ".scrollWidth > " + S + ".clientWidth + 1"):
                    c.js(S + ".scrollLeft = 0")
                    c.wheel("#stage", 300)
                    try:
                        c.wait_for(S + ".scrollLeft > 0", 5)
                    except Exception:  # noqa: BLE001
                        pass
                    case("stories designer: a normal scroll moves the stories sideways too, and there is no switch by the title", left() > 0 and c.count("#kindnav") == 0, left())
                else:
                    skip("stories designer: eight stories fit this window, nothing to scroll")
                # the top bar is the way between the two
                href = c.js("(Array.from(document.querySelectorAll('a')).find(a => /^\\/design\\.html\\?kit=[^&]+$/.test(a.getAttribute('href') || '')) || {href: ''}).href")
                c.open(href)
                ready(c)
                case("from stories, the top bar's Carousel link opens the carousel designer", c.js("document.body.dataset.kind || 'carousel'") == "carousel" and "kind=stories" not in c.js("location.search"))
            else:
                skip("stories designer: the set of stories could not be made by request")
        # ---------- the questions page, for someone who finished in version 20 ----------
        f = w.studio / "about-you.json"
        rec = v20_record()
        f.write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
        with cd.Chrome(work=work / "chrome-about", size=(1100, 900)) as c:
            c.open(w.url("/about-you"))
            c.wait_for("!!document.getElementById('ayT')", 20)
            where = c.text(".where")
            case("questions page, finished in version 20: it opens on the new question, \"question 6 of 12\", with her words and an empty box",
                 "question 6 of 12" in where and "Your business" in where and c.text("h2.q") == "What are your goals with photography?"
                 and c.js("document.getElementById('ayT').value") == "" and c.js("document.getElementById('ayNext').disabled") is True
                 and GOALS_HINT in c.text(".hint") and GOALS_WHY in c.text(".why"), (where, c.text("h2.q")))
            c.click("#ayT")
            c.type_text("Full time by next spring.")
            end = time.time() + 6
            while time.time() < end and json.loads(f.read_text(encoding="utf-8"))["answers"].get("goals") != "Full time by next spring.":
                time.sleep(0.2)
            now = json.loads(f.read_text(encoding="utf-8"))
            case("questions page: what they type is saved a second after they stop, beside their eleven answers", now["answers"].get("goals") == "Full time by next spring."
                 and {k: now["answers"][k] for k in V20_IDS} == rec["answers"] and now["done_at"] == rec["done_at"], now["answers"].get("goals"))
            c.type_text(" And more families.")
            c.open(w.url("/about-you"))                      # they leave at once
            end = time.time() + 6
            while time.time() < end and json.loads(f.read_text(encoding="utf-8"))["answers"].get("goals") != "Full time by next spring. And more families.":
                time.sleep(0.2)
            case("questions page: words typed just before leaving are kept", json.loads(f.read_text(encoding="utf-8"))["answers"].get("goals") == "Full time by next spring. And more families.",
                 json.loads(f.read_text(encoding="utf-8"))["answers"].get("goals"))
            c.wait_for("document.getElementById('ayTold') && document.getElementById('ayTold').classList.contains('on')", 20)
            heads = json.loads(c.js("JSON.stringify(Array.from(document.querySelectorAll('#aySecs .sec .k')).map(e => e.textContent))"))
            case("questions page: with all twelve answered it opens on Here's what you told me, Your goals sixth", len(heads) == 12 and heads[5] == "Your goals" and heads[4] == "Where you are right now", heads)
            case("questions page: nothing went wrong on it", not c.page_errors(), c.page_errors())
    finally:
        w.stop()
    # ---------- Save slides: the same design, saved twice over, is the same bytes ----------
    import arrange
    import ideas
    os.environ["STUDIO_HOME"] = str(target / "studio")
    probe = work / "bytes-probe"
    fake_kit(probe, "Slide beach", 10)
    rows = json.loads((probe / "The Assistant" / "Your Content" / "2026-11-01 Slide beach" / ".kit" / "sheet.json").read_text(encoding="utf-8"))["photos"]
    lays, _ = ideas._layouts_of("carousel")
    side = next(t for t in lays if t["id"] not in ("full", "cs-4") and len(ideas._frames(t)) == 2 and t["template"]["slides"] == 1)
    state = ideas.design_state("carousel", [{"layout": "full", "photos": [1]}, {"layout": side["id"], "photos": [2, 3]}, {"layout": "cs-4", "photos": [4, 5, 6, 7]}],
                               {x["n"]: x for x in rows})
    a = save_slides_run(cd, work / "bytes-a", port + 20, PLUGIN, state, "Same bytes", "a")
    other = Path(before) if before else PLUGIN
    b = save_slides_run(cd, work / "bytes-b", port + 40, other, state, "Same bytes", "b")
    whose = "version 20's own designer (the copy given with --before)" if before else "this designer a second time (no --before copy was given)"
    case(f"Save slides on a design with a full slide, two side by side (\"{side['id']}\") and a Four: three slides saved", len(a["files"]) == 3 and a["line"].startswith("Saved 3 slides") and not a["errors"],
         (a["line"], a["errors"]))
    case(f"... and the same design saved by {whose} gives the same three files, byte for byte", len(b["files"]) == 3 and a["files"] == b["files"], (a["sizes"], b["sizes"], b["line"]))
    if not before:
        skip("Save slides against version 20: give --before <a copy of version 20's plugins/the-engine> to compare with it")


# ====================================================================== main

def check_instructions(work):
    """The review round: what a fresh chat is told. Read from the shipped files only."""
    skills = PLUGIN / "skills"
    core = (skills / "studio-manager" / "SKILL.md").read_text(encoding="utf-8")
    row = next((ln for ln in core.splitlines() if "`parts/single-post-ideas.md`" in ln and ln.startswith("|")), "")
    case("the core's table sends the ideas page's More like this line (\"Give me more ideas like ...\") to the single post ideas part",
         "Give me more ideas like" in row, row[:200])
    m = re.search(r"^description:(.*)$", core, re.M)
    case("...and the skill's description is still within 1,024 characters", m is not None and len(m.group(1).strip()) <= 1024, m and len(m.group(1).strip()))
    part = (skills / "studio-manager" / "parts" / "single-post-ideas.md").read_text(encoding="utf-8")
    case("the single post ideas part says how a clip id is matched to steady.py's video (by the video's file name, in find --clips)",
         "video's file name" in part and "find --clips" in part, None)
    for f in (skills / "studio-manager" / "parts" / "pages" / "reel-page.md", skills / "assistant-make-a-reel" / "pages.md"):
        t = f.read_text(encoding="utf-8")
        case("%s describes text on screen on every reel: + Add text, the four fonts, and that CapCut gets its own font" % f.name,
             all(w in t for w in ("+ Add text", "Typewriter", "Handwritten", "Delete text", "CapCut's own font")) and "Your text goes into your CapCut project as text" in t, None)
    case("...in the look-up files only (the parts read at every reel are no longer)", "+ Add text" not in (skills / "studio-manager" / "parts" / "reel-page.md").read_text(encoding="utf-8"), None)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=["bmp", "about", "design", "steady", "words"])
    ap.add_argument("--chrome", action="store_true", help="the real pages in a hidden Chrome (alone, under the guard)")
    ap.add_argument("--before", help="a copy of version 20's plugins/the-engine, for the Save slides comparison (--chrome)")
    ap.add_argument("--port", type=int, default=9700)
    ap.add_argument("--work", help="a new folder under /private/tmp to keep the run in")
    a = ap.parse_args()
    if 8700 <= a.port <= 8810:
        raise SystemExit("STOP: that port is too near the ones the real pages use.")
    base = Path("/private/tmp") if Path("/private/tmp").is_dir() else Path(tempfile.gettempdir())
    work = Path(a.work).resolve() if a.work else Path(tempfile.mkdtemp(prefix="v40-small-", dir=str(base))).resolve()
    if a.work:
        if work.exists():
            shutil.rmtree(str(work))
        work.mkdir(parents=True)
    real_home = (Path.home() / ".studio").resolve()
    if str(work).startswith(str(real_home)) or str(work).startswith("/Volumes"):
        raise SystemExit("STOP: never there.")
    os.environ.update(STUDIO_HOME=str(work / "studio"), STUDIO_NO_WINDOWS_FOR_TESTS="1", STUDIO_IDEAS_POPUP_FOR_TESTS="off", PYTHONDONTWRITEBYTECODE="1",
                      STUDIO_FIRST_DESIGN_FOR_TESTS="plain", FACES_PRETEND="none")
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(REEL))
    sys.path.insert(0, str(SCRIPTS))
    print(f"The plugin tried: {PLUGIN}\nWork folder: {work}", flush=True)
    if a.chrome:
        if not str(work).startswith("/private/tmp/"):
            raise SystemExit("STOP: --chrome makes its pretend shoots with tests/fake_kit.py, which wants a folder under /private/tmp (--work).")
        group("the real pages, in a hidden Chrome", check_chrome, work, a.port, a.before)
    else:
        if a.only in (None, "bmp"):
            group("pictures.bmp_pixels", check_bmp, work)
        if a.only in (None, "about", "design"):
            w = World(work, a.port)
            w.setup()
            w.kit("2026-11-01 Katie Maternity", "Katie Maternity")
            w.start()
            try:
                if a.only in (None, "about"):
                    group("the goals question", check_about, w)
                if a.only in (None, "design"):
                    group("the designer", check_design, w)
            finally:
                w.stop()
        if a.only in (None, "words"):
            group("the instructions (the review round)", check_instructions, work)
        if a.only in (None, "steady"):
            group("steady.py", check_steady, work)
    bad = [n for n, ok in RESULTS if not ok]
    print(f"\n{len(RESULTS) - len(bad)} of {len(RESULTS)} passed." + ("" if not bad else " FAILED: " + str(len(bad))), flush=True)
    for n in bad:
        print("  FAILED: " + n[:200], flush=True)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
