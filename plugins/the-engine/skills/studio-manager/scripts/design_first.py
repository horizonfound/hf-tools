#!/usr/bin/env python3
"""The carousel designer's first design for a shoot: an example the photographer can change.

    python3 design_first.py plan "<kit folder name>"     print the example that would be made (changes nothing)

It never changes a photo.
"""
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import this_computer
this_computer.utf8_output()

W, H = 1080, 1350
SLIDES_MOST = 10
POOL_MOST = 12
SQUARE = 0.13
HEAD_TOP, HEAD_SIDE, HEAD_BELOW = 0.6, 0.3, 0.25
FULL_SHOWS = 0.75
GUESS_SHOWS = 0.93
SPREADS_MOST = 2
SPREAD_NEEDS_FACES = True
MARGIN, GAP = 70, 24
BORDER_BOX = (90, 110, 900, 1130)
INSET_BOX = (190, 235, 700, 880)
CLOSER_BOX = (230, 290, 620, 770)
CYCLE = ("pair", "spread", "border", "full", "inset")
MAKE_WAIT = 25.0
PLAIN_FOR_TESTS = "STUDIO_FIRST_DESIGN_FOR_TESTS"


def plain_for_tests():
    return os.environ.get(PLAIN_FOR_TESTS) == "plain"


def can_look():
    pretend = os.environ.get("FACES_PRETEND")
    if pretend:
        return pretend != "none"
    return bool(this_computer.MAC)


def shape(a):
    if not a or a <= 0:
        return None
    if a > 1 + SQUARE + 0.02:
        return "wide"
    if a < 1 - SQUARE:
        return "tall"
    return "square"


def head_box(face):
    x, y, w, h = face
    x0, y0 = max(0.0, x - HEAD_SIDE * w), max(0.0, y - HEAD_TOP * h)
    x1, y1 = min(1.0, x + w + HEAD_SIDE * w), min(1.0, y + h + HEAD_BELOW * h)
    return x0, y0, x1, y1


def _place(v, spans):
    if v >= 0.9995:
        return 0.0
    mid = (1 - v) / 2
    if not spans:
        return mid
    lo, hi = min(s[0] for s in spans), max(s[1] for s in spans)
    if hi - lo > v + 1e-9:
        return None
    least, most = max(0.0, hi - v), min(1 - v, lo)
    if least > most + 1e-9:
        return None
    return min(max(mid, least), most)


def shows(fw, fh, a):
    fa = fw / fh
    return (fa / a, 1.0) if a >= fa else (1.0, a / fa)


def crop(fw, fh, p, seam=None):
    a = p.get("a")
    if not a:
        return None
    vw, vh = shows(fw, fh, a)
    whole = min(vw, vh) >= 0.995
    faces = p.get("faces")
    if faces is None:
        if seam is not None and SPREAD_NEEDS_FACES:
            return None
        return {"ox": 0.5, "oy": 0.5} if (whole or min(vw, vh) >= GUESS_SHOWS) else None
    if not whole and min(vw, vh) < FULL_SHOWS:
        return None
    heads = [head_box(f) for f in faces]
    x0 = _place(vw, [(b[0], b[2]) for b in heads])
    y0 = _place(vh, [(b[1], b[3]) for b in heads])
    if x0 is None or y0 is None:
        return None
    if seam is not None:
        at = x0 + vw * seam
        if any(b[0] < at < b[2] for b in heads):
            return None
    ox = round(x0 / (1 - vw), 4) if vw < 0.9995 else 0.5
    oy = round(y0 / (1 - vh), 4) if vh < 0.9995 else 0.5
    return {"ox": min(1.0, max(0.0, ox)), "oy": min(1.0, max(0.0, oy))}


def fit(a, box):
    x, y, w, h = box
    if not a:
        return x, y, w, h
    fw, fh = (w, w / a) if w / a <= h else (h * a, h)
    return x + (w - fw) / 2, y + (h - fh) / 2, fw, fh


def _frame(p, x, y, w, h, c=None):
    c = c or {"ox": 0.5, "oy": 0.5}
    return {"n": p["n"], "x": round(x, 2), "y": round(y, 2), "w": round(w, 2), "h": round(h, 2), "ox": c["ox"], "oy": c["oy"], "zoom": 1}


def _whole(kind, p, box):
    return {"kind": kind, "slides": 1, "photos": [p["n"]], "frames": [_frame(p, *fit(p.get("a"), box))]}


def unit(kind, ps, room, spreads=0):
    if not ps or room < 1:
        return None
    p = ps[0]
    if kind == "full":
        c = crop(W, H, p)
        return {"kind": kind, "slides": 1, "photos": [p["n"]], "frames": [_frame(p, 0, 0, W, H, c)]} if c else None
    if kind == "spread":
        if room < 2 or spreads >= SPREADS_MOST or shape(p.get("a")) != "wide":
            return None
        c = crop(2 * W, H, p, seam=0.5)
        return {"kind": kind, "slides": 2, "photos": [p["n"]], "frames": [_frame(p, 0, 0, 2 * W, H, c)]} if c else None
    if kind == "pair":
        if len(ps) < 2:
            return None
        q = ps[1]
        sp, sq = shape(p.get("a")), shape(q.get("a"))
        if sp is None or sq is None or (sp == "wide") != (sq == "wide"):
            return None
        if sp == "wide":
            hh = H / 2 - 1.5 * MARGIN
            boxes = [(MARGIN, MARGIN, W - 2 * MARGIN, hh), (MARGIN, H / 2 + MARGIN / 2, W - 2 * MARGIN, hh)]
        else:
            ww = (W - 2 * MARGIN - GAP) / 2
            boxes = [(MARGIN, MARGIN, ww, H - 2 * MARGIN), (MARGIN + ww + GAP, MARGIN, ww, H - 2 * MARGIN)]
        return {"kind": kind, "slides": 1, "photos": [p["n"], q["n"]],
                "frames": [_frame(p, *fit(p["a"], boxes[0])), _frame(q, *fit(q["a"], boxes[1]))]}
    if kind == "border":
        return _whole(kind, p, BORDER_BOX)
    if kind == "inset":
        return _whole(kind, p, INSET_BOX)
    if kind == "closer":
        return _whole(kind, p, CLOSER_BOX)
    return None


def plan(photos, ours=False):
    ps = list(photos)[:POOL_MOST]
    if not ps:
        return []
    if ours:
        for i, p in enumerate(ps[:-1] if len(ps) > 1 else ps):
            if unit("full", [p], 1):
                ps.insert(0, ps.pop(i))
                break
    units = [unit("full", ps[:1], 1) or unit("border", ps[:1], 1)]
    ps = ps[1:]
    last = ps.pop() if ps else None
    room = SLIDES_MOST - 1 - (1 if last else 0)
    turn, spreads = 0, 0
    while ps and room > 0:
        before = units[-1]["kind"]
        got = None
        for k in range(len(CYCLE)):
            kind = CYCLE[(turn + k) % len(CYCLE)]
            if kind == before:
                continue
            got = unit(kind, ps, room, spreads)
            if got:
                turn = (turn + k + 1) % len(CYCLE)
                break
        if got is None:
            got = unit("inset" if before == "border" else "border", ps, room)
        units.append(got)
        ps = ps[len(got["photos"]):]
        room -= got["slides"]
        spreads += 1 if got["kind"] == "spread" else 0
    if last:
        units.append(unit("closer", [last], 1))
    return units


def state_of(units, bg="#ffffff"):
    blocks, at = [], 0
    for u in units:
        for f in u["frames"]:
            blocks.append(dict(f, id=len(blocks) + 1, x=round(f["x"] + at * W, 2), slot=len(blocks) + 1))
        at += u["slides"]
    if not blocks:
        return None
    return {"slides": at, "bg": bg, "blocks": blocks}


def pool(order, on_sheet):
    have = set(on_sheet)
    order = [n for i, n in enumerate(order) if n in have and n not in order[:i]]
    if order:
        if len(order) > POOL_MOST:
            order = order[:POOL_MOST - 1] + [order[-1]]
        return order, False
    nums = list(on_sheet)
    if len(nums) > POOL_MOST:
        step = (len(nums) - 1) / (POOL_MOST - 1)
        nums = [nums[int(round(i * step))] for i in range(POOL_MOST)]
        nums = [n for i, n in enumerate(nums) if n not in nums[:i]]
    return nums, True


def gather(kit, rec, rows, nums):
    import arrange
    by = {r["n"]: r for r in rows}
    found = {}
    if can_look():
        try:
            import faces
            end = time.time() + MAKE_WAIT
            for n in nums:
                if time.time() > end:
                    break
                try:
                    if arrange.copy_to_serve(kit, rec, by[n], arrange.SIZES["s"]) is None:
                        arrange.make_one(kit, by[n], arrange.SIZES["s"], rec=rec)
                except (Exception, SystemExit):
                    pass
            found = faces.for_kit(kit, nums)
        except (Exception, SystemExit) as e:
            arrange.log(f"first design: the faces couldn't be looked for: {e.__class__.__name__}: {str(e)[:160]}")
            found = {}
    out = []
    for n in nums:
        r, f = by[n], found.get(n)
        a = (r["w"] / r["h"]) if (r.get("w") or 0) > 0 and (r.get("h") or 0) > 0 else None
        if f and f.get("w") and f.get("h"):
            fa = f["w"] / f["h"]
            if a is None or (a > 1) != (fa > 1):
                a = fa
        out.append({"n": n, "a": a, "faces": list(f["faces"]) if f else None})
    return out


def first_state(kit, rec, order, rows, bg="#ffffff"):
    nums, ours = pool(list(order or []), [r["n"] for r in rows])
    if not nums:
        return None, None
    photos = gather(kit, rec, rows, nums)
    units = plan(photos, ours)
    st = state_of(units, bg)
    if st is None:
        return None, None
    used = {n for u in units for n in u["photos"]}
    return st, {"by": "rule", "looked": sum(1 for p in photos if p["n"] in used and p["faces"] is not None), "of": len(used),
                "kinds": [u["kind"] for u in units]}


def main():
    import arrange
    import kit as kit_mod
    if len(sys.argv) != 3 or sys.argv[1] != "plan":
        print(__doc__.split("\n\n")[-2].strip())
        return 2
    kit = arrange.kit_by_name(sys.argv[2])
    if kit is None:
        print("STOP: no post kit by that folder name.")
        return 1
    rows = arrange.sheet_rows(kit)
    rec = kit_mod.load_rec(kit)
    _, p = arrange.sync(kit, "carousel")
    st, facts = first_state(kit, rec, list(p["now"]["nums"]) if p else [], rows)
    print(json.dumps({"facts": facts, "state": st}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
