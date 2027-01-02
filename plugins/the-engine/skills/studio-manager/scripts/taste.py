#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
PACES = {"beat": "On every beat", "mixed": "A little of everything", "calm": "Calm", "build": "Build", "own": "their own timing"}


def _read(p):
    try:
        d = json.loads(Path(p).read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _nums(v):
    if isinstance(v, str):
        v = [x.rstrip("+-") for x in v.split(",") if x.strip()]
    out = []
    for p in v if isinstance(v, list) else []:
        n = p.get("n") if isinstance(p, dict) else p
        if str(n).isdigit() and int(n) not in out:
            out.append(int(n))
    return out


FIRST = "v1"


def _dict(v):
    return v if isinstance(v, dict) else {}


def _list(v):
    return v if isinstance(v, list) else []


def _when(v):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else 0.0


def reels_of(kit):
    d = _read(Path(kit) / ".kit" / "reel-page.json")
    made = [m for m in _list(d.get("made")) if isinstance(m, dict)]
    for v in [v for v in _list(d.get("versions")) if isinstance(v, dict)] or [{"id": None, "name": "Reel 1"}]:
        x = d if v.get("id") in (None, d.get("current")) else _dict(v.get("data"))
        s = _dict(x.get("saved"))
        theirs, mine = _nums(s.get("picks")), _nums(x.get("claude"))
        if (v.get("id") or FIRST) == FIRST:
            mine = _nums(_dict(_read(Path(kit) / ".kit" / "kit.json").get("picks")).get("reel")) or mine
        done = [m for m in made if (m.get("version") or FIRST) == (v.get("id") or FIRST)]
        if s.get("mine") is not True or not theirs:
            continue
        pace = done[-1].get("vibe") if done else s.get("vibe")
        yield {"name": str(v.get("name") or "Reel"), "theirs": theirs, "pick": mine, "made": bool(done),
               "pace": pace if isinstance(pace, str) else None, "kind": s.get("kind"),
               "when": max([_when(s.get("updated"))] + [_when(m.get("when")) for m in done])}


def _changed(kit):
    try:
        return (Path(kit) / ".kit" / "reel-page.json").stat().st_mtime
    except OSError:
        return 0.0


def latest(kits):
    rows = []
    for at, kit in sorted(((_changed(k), k) for k in kits), key=lambda x: x[0], reverse=True):
        if not at or (len(rows) >= NEWEST and rows[NEWEST - 1][1]["when"] >= at):
            break
        try:
            rows += [(kit, dict(r, when=r["when"] or at)) for r in reels_of(kit)]
        except Exception:
            continue
        rows.sort(key=lambda x: x[1]["when"], reverse=True)
    return rows[:NEWEST]


def words_of(kit):
    photos = _dict(_read(Path(kit) / ".kit" / "photo-words.json").get("photos"))
    rows = {str(x.get("n")): x for x in _list(_read(Path(kit) / ".kit" / "sheet.json").get("photos")) if isinstance(x, dict)}

    def same(key, row):
        if not isinstance(key, str) or "-" not in key or not isinstance(row.get("file"), str):
            return True
        if key.startswith("kp-"):
            return key.startswith(f"kp-{row.get('kp')}-")
        name = row["file"].replace("\\", "/").rsplit("/", 1)[-1]
        return key.split("-", 1)[0] == hashlib.sha1(name.encode("utf-8", "replace")).hexdigest()[:6]

    def say(n):
        e = _dict(photos.get(str(n)))
        return e["words"] if isinstance(e.get("words"), str) and same(e.get("words_key") or e.get("key"), _dict(rows.get(str(n)))) else ""
    return say


NEWEST, ABOUT = 30, 3


def _mid(v):
    v = sorted(v)
    return v[len(v) // 2] if v else 0


def _common(words, least=2):
    skip = set("a an and the of in on at with her his their by to up for from over under off into out looking standing sitting holding wearing white blue black red pink".split())
    got = Counter()
    for line in words:
        got.update({w for w in "".join(c if c.isalpha() else " " for c in line.lower()).split() if len(w) > 3 and w not in skip})
    return [w for w, n in got.most_common(8) if n >= least][:6]


def show(kits, shown=str):
    rows, words = [], {}
    for kit, r in latest(kits):
        if str(kit) not in words:
            words[str(kit)] = words_of(kit)
        word = words[str(kit)]
        a, b = r["pick"], r["theirs"]
        rows.append(dict(r, shoot=shown(Path(kit).name), kept=len(set(a) & set(b)), out=[word(x) for x in a if x not in b],
                         new=[word(x) for x in b if x not in a] if a else [], opens=word(b[0]), ends=word(b[-1])))
    if not rows:
        print("No reels they've changed yet, so nothing to learn from here.")
        return 2
    sure = [r for r in rows if r["made"]] or rows
    print(f"What their own changes say, from their latest {len(rows)} reels ({len([r for r in rows if r['made']])} made in CapCut):")
    print(f"- How many photos: usually about {_mid([len(r['theirs']) for r in sure])} (from {min(len(r['theirs']) for r in sure)} to {max(len(r['theirs']) for r in sure)}).")
    picked = [r for r in rows if r["pick"]]
    if picked:
        print(f"- Of the photos picked for them they keep about {round(100 * sum(r['kept'] for r in picked) / sum(len(r['pick']) for r in picked))}%, and usually add about {_mid([len(r['new']) for r in picked])} more.")
    pace = Counter(r["pace"] for r in sure if r["pace"]).most_common(1)
    if pace:
        print(f"- Pace: most often {PACES.get(pace[0][0], pace[0][0])}.")
    for key, label in (("new", "They add"), ("out", "They take out")):
        by = {}
        for r in rows:
            by.setdefault(r["shoot"], []).extend(r[key])
        w = _common([" ".join(v) for v in by.values()])
        if w:
            print(f"- {label} photos with: {', '.join(w)}.")
    print("The latest ones they made:" if sure is not rows else "The latest ones:")
    for r in sure[:ABOUT]:
        print(f"- {r['shoot']}, {r['name']}: {len(r['theirs'])} photos. Opens on \"{r['opens'][:70]}\", ends on \"{r['ends'][:70]}\"." + (f" Kept {r['kept']} of {len(r['pick'])}, added {len(r['new'])}." if r["pick"] else ""))
    print("Weigh it, never apply it as a rule: this shoot's best photos and their own words come first.")
    return 0


def main():
    import posts
    h = posts.home()
    root = Path(h) / posts.CONTENT_NAME if h else None
    if len(sys.argv) > 2 and sys.argv[1] == "--in":
        root = Path(sys.argv[2])
    if root is None:
        print("No reels they've changed yet, so nothing to learn from here.")
        return 2
    try:
        kits = list(Path(root).iterdir())
    except OSError:
        print("I can't reach their content folder right now.")
        return 1
    return show(kits)


if __name__ == "__main__":
    sys.exit(main())
