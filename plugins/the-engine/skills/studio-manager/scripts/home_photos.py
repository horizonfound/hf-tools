#!/usr/bin/env python3
"""The home page's photos: the best of their work, and a new set now and then (Nicole's v32, Nov 23, section 3).

Nicole: "I want it to look good... I want it to feel branded... the selections of the photos don't look great, like
at the header." And: "I want the Assistant to change the header every now and then so it's different, not just the
same forever." She does NOT want a picker: it should just look great without her doing anything.

So the hello and the four tiles draw from the photos the photographer already CHOSE, across every shoot:

  * the photos they picked for their grid in the posting queue (a posted or lined-up piece's "cover"),
  * every reel's order (the reel page's record, each reel of the shoot; and the kit's own reel pick),
  * the photos in their carousel designs and their sets of stories (the designers' records; a first design the
    Assistant laid out by itself that nobody changed or saved slides from is not a choice of theirs),
  * the carousel's order.

Only a shoot where nothing has been chosen yet falls back to its favorites (wrapped.py's `favs`, as before v32).
Everything here is READ ONLY in a post kit: the records are opened, never written, and a record that can't be read
is simply no choice. Numbers only ever leave here (a photo is a kit's folder name and its number), never a path.

A new set now and then. The set on the page (the hello's photos and each tile's few candidates) is kept by the
Assistant in ~/.studio/home-photos.json (written whole; the one before in home-photos.prev.json), the way the
hello's words are kept, for SET_HOURS. A new set is made sooner when a post kit comes or goes (a brand-new shoot
leads the new set: the hello opens on it and the first tile is it) or when a photo of the kept set can no longer be
shown. Each new set takes, shoot by shoot, the photos shown LEAST recently (never shown first, in the order they
were chosen), so nothing repeats until everything chosen has had its turn; and the shoots take turns leading, so
the first tile is not the same shoot for ever. No dice are thrown: the same records give the same sets.

Kept as v30 and v31 had it: wide photos for the hello, a different shoot on each tile when there are shoots
enough, the page choosing among a tile's few candidates by its faces (a face above the word; no face before a
covered face), the 1600 px copies.

The hello's own shoot (the one its words name) leads the hello, as in v30, but the hello never opens on the photo
the set before opened on while it has another, and no tile offers the photo the hello opens on.

What the kept record can't know (said plainly): which of a tile's candidates the page ended up showing (that is
decided in the browser, by the faces). All of a tile's candidates count as shown for that set.

    python3 home_photos.py show          what would be drawn from, shoot by shoot, and the kept set (changes nothing)

Python 3.9, standard library only; a Mac and a PC alike.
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
import this_computer  # noqa: E402  (the Mac way and the PC way of everything, in one place)

HOME = Path(os.environ.get("STUDIO_HOME", Path.home() / ".studio"))
STATE = HOME / "home-photos.json"
STATE_PREV = HOME / "home-photos.prev.json"

# Ours to confirm (hers: "a fresh set each day, or each visit after a few hours, the way the hello's words already
# change about every 3 hours"): the same 3 hours as the hello's words.
SET_HOURS = 3
HELLO_MOST = 8          # photos the hello goes through (v30)
HELLO_FEW = 3           # fewer wide photos than this: photos of any shape join after them (v30)
TILE_CANDS = 6          # photos a tile may choose from (v30)
TILES = 4
CHOSEN_MOST = 120       # the most chosen photos read from one shoot
SHOWN_KEEP = 4000       # the "when was it last shown" notes kept (the oldest go first; it is no record of theirs)
READ_BIGGEST = 4_000_000   # a record bigger than this is not read here

_LOCK = threading.Lock()
_CACHE = {}             # kit path -> (stamp, numbers): read again only when one of its records changed


def _nfc(t):
    return unicodedata.normalize("NFC", str(t))


def _read(path):
    """A JSON record as a dict, or {} (not there, too big, not JSON, not a dict). Never follows a link."""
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


# ---------- what they chose, shoot by shoot (read only) ----------

def _reel_orders(kit):
    """Every reel's order on the reel page's record: the open reel's (its fields at the top) and each other
    reel's (in its "data"). [[numbers]], the open reel first."""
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
    """The photos in each design of a kind (folder: "designs" or "story-designs"), newest design first. A first
    design the Assistant laid out by itself that nobody has changed (rev 0) or saved slides from is left out: it
    is not a choice of theirs."""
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
    """{a photo's file name: its number} for the kit's own photos (the first of a name, should two share it).
    ours (kit points): a photo a kit points at by "#<its number>", as its grid pick is kept ("Photos/#12"): two
    folders may both hold IMG_0001.jpg."""
    by_name = {}
    for r in rows:
        if isinstance(r.get("kp"), str):
            by_name["#%d" % r["n"]] = r["n"]
        elif not isinstance(r.get("kit"), str):
            by_name.setdefault(_nfc(Path(r["file"]).name), r["n"])
    return by_name


def _grid_picks(kit, by_name, pieces):
    """The photos they picked for their grid in the posting queue, for this kit: a piece's "cover" that names one
    of the kit's own photos ("Photos/<file name>"), the posted ones first. A carousel's cover is a slide, not a
    photo, and is not one of these (its photos are in its design)."""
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
    """One from each list in turn, then the second of each, and so on, up to most (none twice)."""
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
    """(the numbers chosen in the kit's own records, the reels, designs, stories and carousel order taking turns;
    {file name: number} of its photos). Read again only when one of those records changed."""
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
    except (Exception, SystemExit):  # noqa: BLE001
        rows = []
    on_list = {r["n"] for r in rows}
    out, by_name = [], {}
    if on_list:
        try:
            by_name = _names(rows)
            rec = _read(k / "kit.json")
            picks = rec.get("picks") if isinstance(rec.get("picks"), dict) else {}
            own = lambda piece: [n for n in (picks.get(piece) if isinstance(picks.get(piece), list) else []) if type(n) is int]  # noqa: E731
            reels = _reel_orders(kit)
            if own("reel"):
                reels.append(own("reel"))
            lists = reels + _design_orders(kit, "designs") + _design_orders(kit, "story-designs")
            if own("carousel"):
                lists.append(own("carousel"))
            out = [n for n in _turns(lists, CHOSEN_MOST * 2) if n in on_list]
        except (Exception, SystemExit):  # noqa: BLE001  (one odd record is no choice, never a page that fails)
            out, by_name = [], {}
    with _LOCK:
        if len(_CACHE) > 2000:
            _CACHE.clear()
        _CACHE[str(kit)] = (stamp, list(out), dict(by_name))
    return out, by_name


def chosen(kit, pieces=None):
    """The numbers of the photos they chose in this post kit, the strongest signal first: the photos picked for
    their grid, then the reels' orders, the carousel designs, the sets of stories and the carousel's order taking
    turns (so the set is a mix of all of them). Only numbers on the kit's list today. [] when nothing was chosen.
    kit: the post kit's folder (a Path). pieces: the posting queue's pieces, when the caller has read them already.
    Nothing is written."""
    kit = Path(kit)
    try:
        mine, by_name = _kit_choices(kit)
        grid = _grid_picks(kit, by_name, _pieces() if pieces is None else [p for p in pieces if isinstance(p, dict)]) if by_name else []
    except (Exception, SystemExit):  # noqa: BLE001
        return []
    out = []
    for n in grid + list(mine):
        if n not in out:
            out.append(n)
    return out[:CHOSEN_MOST]


def shoots_from(kits):
    """[(kit folder, numbers)] for the home page, from wrapped.gather's kits (already filtered and sorted by the
    caller): what they chose in each, and for a shoot with nothing chosen its favorites, as before v32."""
    try:
        pieces = _pieces()
    except (Exception, SystemExit):  # noqa: BLE001
        pieces = []
    out = []
    for k in kits:
        nums = []
        try:
            if k.get("path"):
                nums = chosen(k["path"], pieces)
        except (Exception, SystemExit):  # noqa: BLE001
            nums = []
        nums = nums or list(k.get("favs") or [])
        if nums:
            out.append((k["folder"], nums))
    return out


# ---------- the kept set ----------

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
    """Whole or not at all, the one before kept beside it (as the hello's words are kept)."""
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
    """A new set: {"hello": [[kit, n]], "tiles": [{"kit", "cands": [n]}]}. Each shoot's photos that can be shown,
    least recently shown first (never shown: first, in the order they were chosen); the shoots take turns leading
    (turn), a shoot that just came in (lead) first."""
    per = []
    for folder, nums in shoots:
        ps = [p for p in (pics.one(folder, n) for n in nums) if p]
        ps.sort(key=lambda p: shown.get(_key(folder, p["n"]), -1))      # stable: their own order within a turn
        if ps:
            per.append((folder, ps))
    if not per:
        return {"hello": [], "tiles": []}
    r = turn % len(per)
    order = per[r:] + per[:r]
    if lead:
        order.sort(key=lambda x: x[0] != lead)                           # stable: the new shoot first, the rest as they were
    # the hello: wide photos first, the shoots taking turns; photos of any shape only when there are few wide ones
    wide = [[(f, p["n"]) for p in ps if p.get("way") == "wide"] for f, ps in order]
    other = [[(f, p["n"]) for p in ps if p.get("way") != "wide"] for f, ps in order]
    hello = _turns(wide, HELLO_MOST)
    if len(hello) < HELLO_FEW:
        hello += _turns(other, HELLO_MOST - len(hello))
    # the tiles: a different shoot each while there are shoots enough; with fewer, the shoots take turns and each
    # turn uses photos of that shoot no tile has used yet; never the photo the hello opens on
    used = set(hello[:1])
    tiles = []
    for i in range(TILES):
        folder, ps = order[i % len(order)]
        fresh = [p for p in ps if (folder, p["n"]) not in used]
        cands = [p["n"] for p in (fresh or ps)][:TILE_CANDS]
        if len(order) < TILES:              # a shoot with more tiles to fill: this tile keeps only its share
            share = max(1, len(cands) // -(-(TILES - i) // len(order)))
            cands = cands[:share]
        used.update((folder, n) for n in cands)
        tiles.append({"kit": folder, "cands": cands} if cands else {})
    return {"hello": [list(x) for x in hello], "tiles": tiles}


def _usable(st, shoots, pics, now):
    """The kept set, when it is still the one to show: young enough, made for the same post kits, and every
    photo in it still one that can be shown. Else None."""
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
    """The set as the page draws it: the hello's own shoot (first: the shoot its words name) leads the hello, as
    in v30; but the hello never opens on the photo the set before opened on while it has another (the named shoot
    may have one wide photo only); and no tile offers the photo the hello opens on while it has another."""
    hello = sorted((list(x) for x in raw["hello"]), key=lambda x: x[0] != first)       # stable: the rest stay in the set's order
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
    """The set the home page shows now: {"hello": [[kit, n]], "tiles": [{"kit", "cands": [n]} x 4], "kept": bool,
    "turn": n}, as it is drawn (_drawn). shoots: [(kit folder, numbers)], newest first (shoots_from). pics: the
    page's own reader of small copies (home._Photos: .one(kit, n) answers a photo that can be shown, or None).
    first: the post kit the hello's words name, if any. The kept set while it holds; else a new one, which is then
    kept. A record that can't be saved is no trouble: the set is still shown."""
    now = now or datetime.now()
    with _LOCK:
        st = load_state()
    kept = _usable(st, shoots, pics, now)
    turn = st.get("turn") if type(st.get("turn")) is int and st["turn"] >= 0 else -1
    if kept is not None:
        hello, tiles = _drawn(kept, first, _pair(st.get("before")))
        if write and hello and _pair(st.get("opener")) != hello[0]:      # the hello's words now name another shoot: note what it opens on
            try:
                with _LOCK:
                    st2 = load_state()
                    if st2.get("at") == st.get("at") and st2.get("turn") == st.get("turn"):
                        st2["opener"] = hello[0]
                        save_state(st2)
            except OSError:
                pass
        return {"hello": hello, "tiles": tiles, "kept": True, "turn": max(turn, 0)}
    if not shoots:                       # no shoot with photos: nothing to show, nothing to keep, no turn used up
        return {"hello": [], "tiles": [], "kept": False, "turn": max(turn, 0)}
    names = sorted(f for f, _ in shoots)
    before_kits = st.get("kits") if isinstance(st.get("kits"), list) else None
    new = [f for f, _ in shoots if before_kits is not None and f not in before_kits]     # newest first, as shoots is
    shown = {k: v for k, v in (st.get("shown") if isinstance(st.get("shown"), dict) else {}).items()
             if isinstance(k, str) and type(v) is int}
    turn += 1
    made = _build(shoots, pics, shown, turn, lead=new[0] if new else None)
    if not (made["hello"] or any(made["tiles"])):      # no photo can be shown just now (small copies still being made)
        return dict(made, kept=False, turn=max(turn - 1, 0))
    for k, n in made["hello"]:
        shown[_key(k, n)] = turn
    for t in made["tiles"]:
        for n in t.get("cands") or []:
            shown[_key(t["kit"], n)] = turn
    if len(shown) > SHOWN_KEEP:
        shown = dict(sorted(shown.items(), key=lambda x: x[1])[-SHOWN_KEEP // 2:])
    before = _pair(st.get("opener"))                   # what the set before opened on, as it was drawn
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
