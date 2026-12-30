#!/usr/bin/env python3
"""The home page's photos, chosen from the photos the photographer already picked for their posts.

    python3 home_photos.py show          what would be drawn from, shoot by shoot, and the kept set (changes nothing)
"""
import json
import os
import re
import sys
import threading
import unicodedata
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import this_computer

HOME = Path(os.environ.get("STUDIO_HOME", Path.home() / ".studio"))
STATE = HOME / "home-photos.json"
STATE_PREV = HOME / "home-photos.prev.json"

SET_HOURS = 3
HELLO_MOST = 8
HELLO_FEW = 3
TILE_CANDS = 6
TILES = 4
CHOSEN_MOST = 120
SHOWN_KEEP = 4000
READ_BIGGEST = 4_000_000

_LOCK = threading.Lock()
_CACHE = {}


def _nfc(t):
    return unicodedata.normalize("NFC", str(t))


def _read(path):
    try:
        st = os.lstat(path)
        if not os.path.isfile(path) or os.path.islink(path) or st.st_size > READ_BIGGEST:
            return {}
        d = json.loads(Path(path).read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _stamp(*paths):
    out = []
    for p in paths:
        try:
            st = os.stat(p)
            out.append((st.st_mtime_ns, st.st_size))
        except OSError:
            out.append(None)
    return tuple(out)


def _reel_orders(kit):
    rec = _read(kit / ".kit" / "reel-page.json")
    out = []

    def picks(holder):
        saved = holder.get("saved") if isinstance(holder.get("saved"), dict) else {}
        got = saved.get("picks") if isinstance(saved.get("picks"), list) else []
        nums = [p.get("n") for p in got if isinstance(p, dict) and type(p.get("n")) is int]
        if nums:
            out.append(nums)
    picks(rec)
    for v in rec.get("versions") if isinstance(rec.get("versions"), list) else []:
        if isinstance(v, dict) and isinstance(v.get("data"), dict):
            picks(v["data"])
    return out


def _design_orders(kit, folder):
    d = kit / ".kit" / folder
    try:
        names = sorted(n for n in os.listdir(d) if n.endswith(".json") and not n.endswith(".prev.json") and not n.startswith("."))
    except OSError:
        return []
    try:
        saved_from = {n.rsplit("-", 1)[0] for n in os.listdir(d / "sets") if n.endswith(".json")}
    except OSError:
        saved_from = set()
    got = []
    for name in names[:200]:
        rec = _read(d / name)
        state = rec.get("state") if isinstance(rec.get("state"), dict) else {}
        blocks = state.get("blocks") if isinstance(state.get("blocks"), list) else []
        if rec.get("made_by") == "assistant" and rec.get("rev") == 0 and not rec.get("from") and name[:-5] not in saved_from:
            continue
        nums = [b.get("n") for b in blocks if isinstance(b, dict) and b.get("type") != "text" and type(b.get("n")) is int]
        if nums:
            try:
                t = float(rec.get("t") or 0)
            except (TypeError, ValueError):
                t = 0.0
            got.append((t, name, nums))
    got.sort(key=lambda x: (x[0], x[1]), reverse=True)
    return [nums for _, _, nums in got]


def _names(rows):
    by_name = {}
    for r in rows:
        if isinstance(r.get("kp"), str):
            by_name["#%d" % r["n"]] = r["n"]
        elif not isinstance(r.get("kit"), str):
            by_name.setdefault(_nfc(Path(r["file"]).name), r["n"])
    return by_name


def _grid_picks(kit, by_name, pieces):
    posted, lined = [], []
    for p in pieces:
        was, cover = p.get("kit"), p.get("cover")
        if not isinstance(was, str) or not isinstance(cover, str) or not cover.startswith("Photos/"):
            continue
        if _nfc(re.split(r"[\\/]", was.rstrip("\\/ "))[-1]) != _nfc(kit.name):
            continue
        n = by_name.get(_nfc(cover[len("Photos/"):]))
        if n is not None:
            (posted if p.get("status") == "posted" else lined).append(n)
    return posted + lined


def _turns(lists, most):
    out, seen, r = [], set(), 0
    while len(out) < most and any(r < len(x) for x in lists):
        for x in lists:
            if r < len(x) and x[r] not in seen and len(out) < most:
                seen.add(x[r])
                out.append(x[r])
        r += 1
    return out


def _pieces():
    d = _read(HOME / "posting.json").get("pieces")
    return [p for p in (d if isinstance(d, list) else []) if isinstance(p, dict)]


def _kit_choices(kit):
    k = kit / ".kit"
    stamp = _stamp(k / "sheet.json", k / "kit.json", k / "reel-page.json", k / "designs", k / "story-designs",
                   k / "designs" / "sets", k / "story-designs" / "sets")
    with _LOCK:
        hit = _CACHE.get(str(kit))
        if hit and hit[0] == stamp:
            return hit[1], hit[2]
    try:
        import arrange
        rows = arrange.sheet_rows(kit)
    except (Exception, SystemExit):
        rows = []
    on_list = {r["n"] for r in rows}
    out, by_name = [], {}
    if on_list:
        try:
            by_name = _names(rows)
            rec = _read(k / "kit.json")
            picks = rec.get("picks") if isinstance(rec.get("picks"), dict) else {}
            own = lambda piece: [n for n in (picks.get(piece) if isinstance(picks.get(piece), list) else []) if type(n) is int]
            reels = _reel_orders(kit)
            if own("reel"):
                reels.append(own("reel"))
            lists = reels + _design_orders(kit, "designs") + _design_orders(kit, "story-designs")
            if own("carousel"):
                lists.append(own("carousel"))
            out = [n for n in _turns(lists, CHOSEN_MOST * 2) if n in on_list]
        except (Exception, SystemExit):
            out, by_name = [], {}
    with _LOCK:
        if len(_CACHE) > 2000:
            _CACHE.clear()
        _CACHE[str(kit)] = (stamp, list(out), dict(by_name))
    return out, by_name


def chosen(kit, pieces=None):
    kit = Path(kit)
    try:
        mine, by_name = _kit_choices(kit)
        grid = _grid_picks(kit, by_name, _pieces() if pieces is None else [p for p in pieces if isinstance(p, dict)]) if by_name else []
    except (Exception, SystemExit):
        return []
    out = []
    for n in grid + list(mine):
        if n not in out:
            out.append(n)
    return out[:CHOSEN_MOST]


def shoots_from(kits):
    try:
        pieces = _pieces()
    except (Exception, SystemExit):
        pieces = []
    out = []
    for k in kits:
        nums = []
        try:
            if k.get("path"):
                nums = chosen(k["path"], pieces)
        except (Exception, SystemExit):
            nums = []
        nums = nums or list(k.get("favs") or [])
        if nums:
            out.append((k["folder"], nums))
    return out


def _iso(dt):
    return dt.isoformat(timespec="seconds")


def _when(s):
    try:
        return datetime.fromisoformat(str(s)[:19])
    except (TypeError, ValueError):
        return None


def load_state():
    try:
        d = json.loads(STATE.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def save_state(d):
    HOME.mkdir(parents=True, exist_ok=True)
    mark = f"{os.getpid()}-{threading.get_ident()}"
    if STATE.is_file():
        tmp = STATE_PREV.with_name(f"{STATE_PREV.name}.{mark}.tmp")
        try:
            tmp.write_bytes(STATE.read_bytes())
            this_computer.replace(tmp, STATE_PREV)
        except OSError:
            try:
                tmp.unlink()
            except OSError:
                pass
    tmp = STATE.with_name(f"{STATE.name}.{mark}.tmp")
    try:
        tmp.write_text(json.dumps(d, indent=1, ensure_ascii=False), encoding="utf-8")
        this_computer.replace(tmp, STATE)
    except OSError:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise


def _key(kit, n):
    return f"{kit}|{n}"


def _build(shoots, pics, shown, turn, lead=None):
    per = []
    for folder, nums in shoots:
        ps = [p for p in (pics.one(folder, n) for n in nums) if p]
        ps.sort(key=lambda p: shown.get(_key(folder, p["n"]), -1))
        if ps:
            per.append((folder, ps))
    if not per:
        return {"hello": [], "tiles": []}
    r = turn % len(per)
    order = per[r:] + per[:r]
    if lead:
        order.sort(key=lambda x: x[0] != lead)
    wide = [[(f, p["n"]) for p in ps if p.get("way") == "wide"] for f, ps in order]
    other = [[(f, p["n"]) for p in ps if p.get("way") != "wide"] for f, ps in order]
    hello = _turns(wide, HELLO_MOST)
    if len(hello) < HELLO_FEW:
        hello += _turns(other, HELLO_MOST - len(hello))
    used = set(hello[:1])
    tiles = []
    for i in range(TILES):
        folder, ps = order[i % len(order)]
        fresh = [p for p in ps if (folder, p["n"]) not in used]
        cands = [p["n"] for p in (fresh or ps)][:TILE_CANDS]
        if len(order) < TILES:
            share = max(1, len(cands) // -(-(TILES - i) // len(order)))
            cands = cands[:share]
        used.update((folder, n) for n in cands)
        tiles.append({"kit": folder, "cands": cands} if cands else {})
    return {"hello": [list(x) for x in hello], "tiles": tiles}


def _usable(st, shoots, pics, now):
    kept = st.get("set") if isinstance(st.get("set"), dict) else None
    at = _when(st.get("at"))
    if not kept or at is None or not timedelta(0) <= now - at < timedelta(hours=SET_HOURS):
        return None
    if st.get("kits") != sorted(f for f, _ in shoots):
        return None
    try:
        hello = [(k, n) for k, n in kept.get("hello") or []]
        tiles = kept.get("tiles") or []
        if not isinstance(tiles, list) or len(tiles) != TILES or not (hello or any(tiles)):
            return None
        for k, n in hello:
            if not isinstance(k, str) or type(n) is not int or not pics.one(k, n):
                return None
        for t in tiles:
            if not isinstance(t, dict):
                return None
            if not t:
                continue
            if not isinstance(t.get("kit"), str) or not isinstance(t.get("cands"), list) or not t["cands"]:
                return None
            if any(type(n) is not int or not pics.one(t["kit"], n) for n in t["cands"]):
                return None
    except (TypeError, ValueError):
        return None
    return {"hello": [list(x) for x in hello], "tiles": tiles}


def _drawn(raw, first, before):
    hello = sorted((list(x) for x in raw["hello"]), key=lambda x: x[0] != first)
    if before and len(hello) > 1 and hello[0] == list(before):
        hello = hello[1:] + hello[:1]
    op = hello[0] if hello else None
    tiles = []
    for t in raw["tiles"]:
        if t and op and t["kit"] == op[0] and op[1] in t["cands"] and len(t["cands"]) > 1:
            t = dict(t, cands=[n for n in t["cands"] if n != op[1]])
        tiles.append(t)
    return hello, tiles


def _pair(v):
    return [v[0], v[1]] if isinstance(v, list) and len(v) == 2 and isinstance(v[0], str) and type(v[1]) is int else None


def current(shoots, pics, now=None, write=True, first=None):
    now = now or datetime.now()
    with _LOCK:
        st = load_state()
    kept = _usable(st, shoots, pics, now)
    turn = st.get("turn") if type(st.get("turn")) is int and st["turn"] >= 0 else -1
    if kept is not None:
        hello, tiles = _drawn(kept, first, _pair(st.get("before")))
        if write and hello and _pair(st.get("opener")) != hello[0]:
            try:
                with _LOCK:
                    st2 = load_state()
                    if st2.get("at") == st.get("at") and st2.get("turn") == st.get("turn"):
                        st2["opener"] = hello[0]
                        save_state(st2)
            except OSError:
                pass
        return {"hello": hello, "tiles": tiles, "kept": True, "turn": max(turn, 0)}
    if not shoots:
        return {"hello": [], "tiles": [], "kept": False, "turn": max(turn, 0)}
    names = sorted(f for f, _ in shoots)
    before_kits = st.get("kits") if isinstance(st.get("kits"), list) else None
    new = [f for f, _ in shoots if before_kits is not None and f not in before_kits]
    shown = {k: v for k, v in (st.get("shown") if isinstance(st.get("shown"), dict) else {}).items()
             if isinstance(k, str) and type(v) is int}
    turn += 1
    made = _build(shoots, pics, shown, turn, lead=new[0] if new else None)
    if not (made["hello"] or any(made["tiles"])):
        return dict(made, kept=False, turn=max(turn - 1, 0))
    for k, n in made["hello"]:
        shown[_key(k, n)] = turn
    for t in made["tiles"]:
        for n in t.get("cands") or []:
            shown[_key(t["kit"], n)] = turn
    if len(shown) > SHOWN_KEEP:
        shown = dict(sorted(shown.items(), key=lambda x: x[1])[-SHOWN_KEEP // 2:])
    before = _pair(st.get("opener"))
    hello, tiles = _drawn(made, first, before)
    if write:
        try:
            with _LOCK:
                save_state({"v": 1, "at": _iso(now), "turn": turn, "kits": names, "set": made, "shown": shown,
                            "before": before, "opener": hello[0] if hello else None})
        except OSError:
            pass
    return {"hello": hello, "tiles": tiles, "kept": False, "turn": turn}


def main():
    args = sys.argv[1:]
    if args[:1] != ["show"]:
        print(__doc__.strip())
        return 0
    this_computer.utf8_output()
    import wrapped
    import home_base
    listed = {k["folder"] for k in home_base.kits() if not k["archived"]}
    kits = [k for k in wrapped.gather().get("kits", []) if k.get("folder") in listed]
    kits.sort(key=lambda k: (k.get("date") or "", k.get("folder") or ""), reverse=True)
    out = {"shoots": [], "kept": load_state().get("set"), "kept_at": load_state().get("at"), "set_hours": SET_HOURS}
    for k in kits:
        c = chosen(k["path"]) if k.get("path") else []
        out["shoots"].append({"shoot": k["folder"], "chosen": c, "favorites_instead": [] if c else list(k.get("favs") or [])})
    print(json.dumps(out, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
