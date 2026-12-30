#!/usr/bin/env python3
"""Sample photos for a brand-new Assistant's home page, until the first post kit exists.

    python3 samples.py show             what is in the folder, and whether the home page would use it now
"""
import json
import os
import stat as stat_mod
import struct
import sys
import threading
from pathlib import Path
from urllib.parse import parse_qs

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

FOLDER = HERE.parent / "samples"
KINDS = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}
MOST = 12
BIGGEST = 6_000_000
GET_ROUTES = ("/home-sample", "/home-sample-faces")
WIDE = 1.15
HELLO_MOST = 8
HELLO_FEW = 3
TILES = 4
TILE_CANDS = 6
LAYOUT = "samples.json"
LAYOUT_BIGGEST = 20_000
FRAME_XY = (0.0, 100.0)
FRAME_Z = (1.0, 4.0)

WORDS = {"note": "Sample photos. Yours show up here after your first shoot."}

_LOCK = threading.Lock()
_DIMS = {}
_FACES = {}


def folder():
    d = os.environ.get("STUDIO_SAMPLES_FOR_TESTS")
    return Path(d) if d else FOLDER


def _key(st, name):
    return (name, st.st_size, st.st_mtime_ns)


def listed():
    d = folder()
    try:
        names = sorted(os.listdir(d))
    except OSError:
        return []
    out = []
    for n in names:
        if n.startswith(".") or "/" in n or "\\" in n or Path(n).suffix.lower() not in KINDS:
            continue
        try:
            st = os.lstat(d / n)
        except OSError:
            continue
        if not stat_mod.S_ISREG(st.st_mode) or st.st_size <= 0 or st.st_size > BIGGEST:
            continue
        out.append((n, st))
        if len(out) >= MOST:
            break
    return out


def _dims(path):
    try:
        with open(path, "rb") as f:
            head = f.read(26)
            if head[:8] == b"\x89PNG\r\n\x1a\n" and head[12:16] == b"IHDR":
                f.seek(16)
                return struct.unpack(">II", f.read(8))
            if head[:2] != b"\xff\xd8":
                return None
            f.seek(2)
            for _ in range(500):
                b = f.read(1)
                while b and b != b"\xff":
                    b = f.read(1)
                while b == b"\xff":
                    b = f.read(1)
                if not b:
                    return None
                m = b[0]
                if m in (0xD8, 0x01) or 0xD0 <= m <= 0xD7:
                    continue
                ln = f.read(2)
                if len(ln) < 2:
                    return None
                size = struct.unpack(">H", ln)[0]
                if m in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                    data = f.read(5)
                    h, w = struct.unpack(">HH", data[1:5])
                    return (w, h) if w and h else None
                f.seek(size - 2, 1)
    except (OSError, struct.error):
        return None
    return None


def no_kit_yet():
    try:
        import home_base
        return not home_base.kits()
    except (Exception, SystemExit):
        return False


def _num(v, lo, hi):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and lo <= v <= hi else None


HER_TILE_ORDER = ("t_reel", "t_carousel", "t_stories", "t_kits")
PAGE_TILE_ORDER = ("t_kits", "t_reel", "t_carousel", "t_stories")


def _in_page_order(tiles, given=None):
    order = tuple(given) if (isinstance(given, list) and len(given) == TILES and set(given) == set(HER_TILE_ORDER)) else HER_TILE_ORDER
    try:
        import home
        page = tuple(k for _, k in home.TILES)
    except Exception:
        page = PAGE_TILE_ORDER
    by = dict(zip(order, tiles))
    return [list(by.get(k) or []) for k in page]


def layout():
    names = [n for n, _ in listed()]
    if not names:
        return None
    try:
        p = folder() / LAYOUT
        st = os.lstat(p)
        if not stat_mod.S_ISREG(st.st_mode) or st.st_size > LAYOUT_BIGGEST:
            return None
        d = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(d, dict):
        return None
    have = set(names)
    ok = lambda v: [n for n in (v if isinstance(v, list) else []) if isinstance(n, str) and n in have]
    hello = ok(d.get("hello"))[:HELLO_MOST]
    raw = d.get("tiles") if isinstance(d.get("tiles"), list) else []
    tiles = [ok(t)[:TILE_CANDS] for t in raw[:TILES]]
    tiles += [[] for _ in range(TILES - len(tiles))]
    tiles = _in_page_order(tiles, d.get("tile_order"))
    if not hello and not any(tiles):
        return None
    framing = {}
    for n, fr in (d.get("framing") if isinstance(d.get("framing"), dict) else {}).items():
        if n not in have or not isinstance(fr, dict):
            continue
        x, y, z = _num(fr.get("x"), *FRAME_XY), _num(fr.get("y"), *FRAME_XY), _num(fr.get("z", 1), *FRAME_Z)
        if None not in (x, y, z):
            framing[n] = {"x": x, "y": y, "z": z}
    return {"hello": hello, "tiles": tiles, "framing": framing}


def for_home():
    got = listed()
    if not got or not no_kit_yet():
        return None
    hers = layout()
    if hers:
        return dict(hers, note=WORDS["note"])
    d = folder()
    wide, other = [], []
    for n, st in got:
        k = _key(st, n)
        with _LOCK:
            if k not in _DIMS:
                _DIMS[k] = _dims(d / n)
            wh = _DIMS[k]
        (wide if wh and wh[0] >= wh[1] * WIDE else other).append(n)
    hello = wide[:HELLO_MOST]
    if len(hello) < HELLO_FEW:
        hello += other[:HELLO_MOST - len(hello)]
    first = hello[:1]
    rest = [n for n in other + wide if n not in first] or [n for n, _ in got]
    tiles = []
    for i in range(TILES):
        cands = rest[i::TILES][:TILE_CANDS] or [rest[i % len(rest)]]
        tiles.append(cands)
    return {"hello": hello, "tiles": tiles, "framing": {}, "note": WORDS["note"]}


def faces():
    got = listed()
    d = folder()
    with _LOCK:
        new = [(n, st) for n, st in got if _key(st, n) not in _FACES]
    if new:
        import faces as faces_mod
        found = faces_mod.find([d / n for n, _ in new])
        with _LOCK:
            for (n, st), fc in zip(new, found):
                _FACES[_key(st, n)] = fc
    out = {}
    with _LOCK:
        for n, st in got:
            fc = _FACES.get(_key(st, n))
            if fc:
                out[n] = fc
    return out


def _send(handler, code, body, kind, cache="no-store"):
    try:
        handler.send_response(code)
        handler.send_header("Content-Type", kind)
        handler.send_header("Content-Length", str(len(body)))
        handler.send_header("Cache-Control", cache)
        handler.send_header("X-Content-Type-Options", "nosniff")
        handler.end_headers()
        handler.wfile.write(body)
    except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
        pass


def _json(handler, obj, code=200):
    _send(handler, code, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")


def handle_get(handler, path, query):
    import arrange
    try:
        if not arrange.our_host(handler) or (handler.headers.get("Sec-Fetch-Site") or "").strip().lower() == "cross-site":
            return _json(handler, {"ok": False}, 403)
        if not no_kit_yet():
            return _json(handler, {"ok": False}, 404)
        if path == "/home-sample-faces":
            return _json(handler, {"ok": True, "faces": faces()})
        if path != "/home-sample":
            return _json(handler, {"ok": False}, 404)
        try:
            names = parse_qs(query or "", strict_parsing=False).get("name") or []
        except ValueError:
            names = []
        name = names[0] if len(names) == 1 else None
        hit = next(((n, st) for n, st in listed() if n == name), None) if name else None
        if not hit:
            return _json(handler, {"ok": False}, 404)
        p = folder() / hit[0]
        with open(p, "rb") as f:
            body = f.read(BIGGEST + 1)
        if len(body) > BIGGEST:
            return _json(handler, {"ok": False}, 404)
        return _send(handler, 200, body, KINDS[Path(hit[0]).suffix.lower()], cache="private, max-age=300")
    except (Exception, SystemExit):
        try:
            _json(handler, {"ok": False}, 500)
        except (Exception, SystemExit):
            pass


def main():
    args = sys.argv[1:]
    if args[:1] != ["show"]:
        print(__doc__.strip())
        return 0
    got = listed()
    print(f"{len(got)} sample photo{'' if len(got) == 1 else 's'} in the plugin's samples folder.")
    hers = layout()
    for n, st in got:
        fr = (hers or {}).get("framing", {}).get(n)
        print(f"  {n}  ({st.st_size // 1024} KB)" + (f"  framed by hand: {fr['x']:g}% {fr['y']:g}%, zoom {fr['z']:g}" if fr else ""))
    if hers:
        print("Laid out by samples.json: the hello is " + (", ".join(hers["hello"]) or "nothing") + "; the tiles are "
              + " | ".join(", ".join(t) or "nothing" for t in hers["tiles"]) + ".")
    print("The home page shows them now." if for_home() else
          "The home page shows them only until the first post kit exists." if got else
          "With none, the home page keeps its grey placeholders.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
