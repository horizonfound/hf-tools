#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""
import argparse
import json
import os
import random
import re
import sys
import threading
from datetime import datetime, date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import this_computer

HOME = Path(os.environ.get("STUDIO_HOME", Path.home() / ".studio"))
STATE = HOME / "home-hello.json"
STATE_PREV = HOME / "home-hello.prev.json"
DATA = HERE.parent / "hellos" / "approved-hellos-by-when.json"

KEEP_HOURS = 3
AWAY_DAYS = 14
LEFT_OUT = ("later",)
GREET_GROUPS = ("greet", "morning", "afternoon", "evening", "greetday")
RECENT = 4
NOON, EVENING = 12, 17

WEIGHTS = {"newest": 4, "newest_new": 12, "top": 1, "photos": 1.5, "shoots": 1, "reels": 1, "carousels": 0.7,
           "posted": 0.7, "hours": 0.8, "week": 2, "week1": 1.5, "warm": 3, "monday": 1, "friday": 1, "weekend": 0.6,
           "anyday": 0.4, "morningline": 0.5, "eveningline": 0.6, "away": 6, "first": 1}

FIRST_HEADING = "Hi! I’m your Assistant."
FIRST_LINE = "I’m so glad you’re here. I can’t wait to get started with you."
FIRST_FOR_EVERY_HELLO = True

KIND_WORDS = {"reel": "reel", "carousel": "carousel", "single": "post", "story": "stories", "stories": "stories"}

_LOCK = threading.Lock()
_LINES = None


def say(msg):
    try:
        print(msg, flush=True)
    except (BrokenPipeError, OSError):
        pass


def lines():
    global _LINES
    if _LINES is None:
        d = json.loads(DATA.read_text(encoding="utf-8"))
        _LINES = {k: [t for t in v if isinstance(t, str)] for k, v in d.items() if isinstance(v, list)}
    return _LINES


def _empty_facts():
    return {"name": "", "kits": [], "kits_seen": [], "any_shoot": False,
            "year": {"photos": 0, "shoots": 0, "shared": 0, "reels": 0, "carousels": 0, "posted": 0, "hours": 0},
            "top": None, "posted_week": []}


def gather(now=None):
    now = now or datetime.now()
    day = now.date()
    f = _empty_facts()
    got = None
    try:
        import wrapped
        got = wrapped.gather()
        f["name"] = str(got.get("me") or "").strip()
        f["any_shoot"] = bool([k for k in got.get("kits") or [] if not k.get("vault")] or got.get("backups"))
    except (Exception, SystemExit):
        got = None
    try:
        import home_base
        import look
        every = home_base.kits()
        f["kits_seen"] = sorted(k["folder"] for k in every)
        f["kits"] = [{"folder": k["folder"], "short": look.short_name(look.kit_shown(k["folder"])) or k["folder"]}
                     for k in every if not k.get("archived")]
        if every:
            f["any_shoot"] = True
    except (Exception, SystemExit):
        pass
    try:
        import home_base
        if home_base.settings_unreadable():
            f["any_shoot"] = f["cant_tell"] = True
    except (Exception, SystemExit):
        pass
    f["samples"] = not f["kits"] and not f.get("cant_tell")
    if got:
        try:
            import wrapped
            y = wrapped.data(year=str(day.year), got=got, day=day)
            t = y["totals"]
            made = lambda s: s["reels"] + s["carousels"] + s["stories"]
            worked = [s for s in y["shoots"] if made(s)]
            f["year"] = {"photos": int(t.get("photos") or 0), "shoots": int(t.get("photo_shoots") or 0),
                         "shared": int(t.get("made_shoots", t.get("shared_shoots")) or 0),
                         "reels": int(t.get("reels") or 0),
                         "carousels": int(t.get("carousels") or 0), "posted": int(t.get("posted") or 0),
                         "hours": int(round((t.get("minutes_saved") or 0) / 60.0))}
            top = next((s for s in worked if s["name"] == y.get("top")), None)
            if top and len(worked) >= 2 and made(top) >= 2:
                f["top"] = {"folder": top["name"], "short": top["short"]}
        except (Exception, SystemExit):
            pass
    try:
        f["posted_week"] = posted_this_week(now)
    except (Exception, SystemExit):
        pass
    return f


def posted_this_week(now):
    import posting_queue
    p = posting_queue.load()
    monday = (now.date() - timedelta(days=now.weekday())).isoformat()
    upto = now.isoformat(timespec="seconds")
    out = []
    for x in p.get("pieces") or []:
        if not isinstance(x, dict) or x.get("status") != "posted":
            continue
        at = x.get("posted_at")
        if isinstance(at, str) and monday <= at[:10] and at[:19] <= upto:
            out.append((at, KIND_WORDS.get(x.get("kind"), "post")))
    try:
        import ideas
        out += [(at, KIND_WORDS.get(kind, "post")) for at, kind, _ in ideas.posted_posts(p) if monday <= at[:10] and at[:19] <= upto]
    except (Exception, SystemExit):
        pass
    out.sort(reverse=True)
    return [{"kind": k} for _, k in out]


def part_of_day(now):
    return "morning" if now.hour < NOON else "afternoon" if now.hour < EVENING else "evening"


def _count_for(group, template, facts):
    y = facts["year"]
    if "{n} shoots turned into posts" in template:
        return y["shared"]
    if "{n} shoots" in template:
        return y["shoots"]
    if group == "week":
        return len(facts["posted_week"])
    return y.get(group, 0)


def greetings(facts, now, away=False):
    L = lines()
    wd = now.weekday()
    out = [("greet", t) for t in L.get("greet", [])]
    out += [(part_of_day(now), t) for t in L.get(part_of_day(now), [])]
    for t in L.get("greetday", []):
        if "Monday" in t and wd != 0:
            continue
        if "Friday" in t and wd != 4:
            continue
        if "weekend" in t and wd not in (5, 6):
            continue
        out.append(("greetday", t))
    if not facts["any_shoot"]:
        out = [(g, t) for g, t in out if not re.search(r"\b(back|again)\b", t)]
    return [(g, t) for g, t in out if facts["name"] or "{name}" not in t]


def line_pool(facts, now, away=False, new_kit=None):
    L = lines()
    wd, hr = now.weekday(), now.hour
    pool = []

    def add(key, slots=None, weight_key=None):
        ts = [t for t in L.get(key, []) if facts["name"] or "{name}" not in t]
        out = []
        for t in ts:
            s = dict(slots or {})
            if "{n}" in t:
                n = _count_for(key, t, facts)
                if n < 2:
                    continue
                s["n"] = n
            out.append((t, s))
        w = WEIGHTS[weight_key or key]
        for t, s in out:
            pool.append((w / len(out), key, t, s))

    if not facts["any_shoot"] and FIRST_FOR_EVERY_HELLO:
        return pool
    if away:
        add("away")
    own = not facts.get("samples")
    if own and facts["kits"]:
        k = facts["kits"][0]
        add("newest", {"shoot": k["short"], "kit": k["folder"]}, "newest_new" if new_kit == k["folder"] else "newest")
    if own and facts["top"]:
        add("top", {"shoot": facts["top"]["short"], "kit": facts["top"]["folder"]})
    for g in ("photos", "shoots", "reels", "carousels", "posted", "hours") if own else ():
        add(g)
    pw = facts["posted_week"] if own else []
    if len(pw) >= 2:
        add("week")
    if pw:
        add("week1", {"kind": pw[0]["kind"]})
    add("warm")
    if wd == 0:
        add("monday")
    if wd == 4:
        add("friday")
    if wd in (4, 5, 6):
        add("weekend")
    add("anyday")
    if hr < NOON:
        add("morningline")
    if hr >= EVENING:
        add("eveningline")
    return pool


def fill(template, facts, now, slots):
    vals = {"name": facts["name"], "day": now.strftime("%A"), "shoot": slots.get("shoot") or "",
            "kind": slots.get("kind") or "", "n": ("{:,}".format(slots["n"]) if isinstance(slots.get("n"), int) else "")}
    parts, text = [], ""
    for bit in re.split(r"(\{[a-z]+\})", template):
        if not bit:
            continue
        m = re.fullmatch(r"\{([a-z]+)\}", bit)
        if m:
            v = vals.get(m.group(1))
            if not v:
                return None
            parts.append({"text": v, "name": m.group(1) == "name"})
        elif parts and not parts[-1]["name"]:
            parts[-1]["text"] += bit
        else:
            parts.append({"text": bit, "name": False})
        text += v if m else bit
    merged = []
    for p in parts:
        if merged and not merged[-1]["name"] and not p["name"]:
            merged[-1]["text"] += p["text"]
        else:
            merged.append(dict(p))
    return text, merged


def _words(t):
    return re.findall(r"[a-z]+", t.replace("{name}", " ").replace("’", "").replace("'", "").lower())


def clash(greeting_t, line_t):
    if "{name}" in greeting_t and "{name}" in line_t:
        return True
    a, b = _words(greeting_t), _words(line_t)
    if a and b and a[0] == b[0]:
        return True
    pairs = lambda w: {(w[i], w[i + 1]) for i in range(len(w) - 1)}
    return bool(pairs(a) & pairs(b))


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


def _answer(chosen, facts, now, kept):
    g = fill(chosen["greeting_t"], facts, now, {})
    ln = fill(chosen["line_t"], facts, now, chosen.get("slots") or {})
    if not g or not ln:
        return None
    at = _when(chosen.get("at")) or now
    slots = chosen.get("slots") or {}
    return {"greeting": g[0], "line": ln[0], "greeting_parts": g[1], "line_parts": ln[1], "name": facts["name"],
            "group": chosen["group"], "greeting_group": chosen["greeting_group"], "kit": slots.get("kit") or "",
            "shoot": slots.get("shoot") or "", "chosen_at": _iso(at), "keep_until": _iso(at + timedelta(hours=KEEP_HOURS)),
            "kept": kept, "only": bool(chosen.get("only"))}


def first_hello(facts, st):
    if facts.get("any_shoot"):
        return False
    return FIRST_FOR_EVERY_HELLO or (not st.get("last_visit") and not st.get("chosen"))


def _first_chosen(now):
    return {"only": True, "greeting_group": "first", "greeting_t": FIRST_HEADING, "group": "first", "line_t": FIRST_LINE,
            "slots": {}, "away": False, "at": _iso(now)}


def _still_true(chosen, facts, now):
    away = bool(chosen.get("away"))
    if chosen.get("only"):
        return not facts.get("any_shoot") and chosen.get("greeting_t") == FIRST_HEADING and chosen.get("line_t") == FIRST_LINE
    if (chosen.get("greeting_group"), chosen.get("greeting_t")) not in greetings(facts, now, away):
        return False
    slots = chosen.get("slots") or {}
    for _, grp, t, s in line_pool(facts, now, away):
        if grp == chosen.get("group") and t == chosen.get("line_t") and s.get("kit", "") == slots.get("kit", "") \
                and s.get("kind", "") == slots.get("kind", ""):
            chosen["slots"] = s
            return True
    return False


def choose(facts, now, rng, away=False, new_kit=None, recent=None):
    recent = recent or {}
    last_g, last_l = list(recent.get("greetings") or []), list(recent.get("lines") or [])
    gs = greetings(facts, now, away)
    pool = [x for x in line_pool(facts, now, away, new_kit) if fill(x[2], facts, now, x[3])]
    if not gs or not pool:
        return None

    def narrowed(items, key, last):
        for avoid in (last[-RECENT:], last[-1:], []):
            got = [x for x in items if key(x) not in avoid]
            if got:
                return got
        return items
    gs = narrowed(gs, lambda x: x[1], last_g)
    pool = narrowed(pool, lambda x: x[2], last_l)
    for _ in range(3):
        total = sum(w for w, *_ in pool)
        r = rng.random() * total
        pick = pool[-1]
        for x in pool:
            r -= x[0]
            if r <= 0:
                pick = x
                break
        _, grp, lt, slots = pick
        ok = [g for g in gs if not clash(g[1], lt) and fill(g[1], facts, now, {})]
        if ok:
            gg, gt = ok[int(rng.random() * len(ok)) % len(ok)]
            return {"greeting_group": gg, "greeting_t": gt, "group": grp, "line_t": lt, "slots": slots,
                    "away": away, "at": _iso(now)}
    for _, grp, lt, slots in pool:
        for gg, gt in gs:
            if not clash(gt, lt) and fill(gt, facts, now, {}):
                return {"greeting_group": gg, "greeting_t": gt, "group": grp, "line_t": lt, "slots": slots,
                        "away": away, "at": _iso(now)}
    return None


def pick(now=None, rng=None, facts=None, fresh=False, write=True, samples=None):
    now = now or datetime.now()
    rng = rng or random.Random()
    facts = facts if facts is not None else gather(now)
    if samples is not None:
        facts = dict(facts, samples=bool(samples))
    with _LOCK:
        st = load_state()
        last_visit = _when(st.get("last_visit"))
        seen = set(st.get("kits_seen") or [])
        new_kits = [k for k in facts.get("kits_seen") or [] if k not in seen] if st.get("kits_seen") is not None else []
        chosen = st.get("chosen") if isinstance(st.get("chosen"), dict) else None
        out = None
        if chosen and not fresh and not new_kits:
            at = _when(chosen.get("at"))
            if at and timedelta(0) <= now - at < timedelta(hours=KEEP_HOURS) and _still_true(chosen, facts, now):
                out = _answer(chosen, facts, now, kept=True)
        if out is None:
            away = bool(last_visit) and now - last_visit >= timedelta(days=AWAY_DAYS)
            newest = facts["kits"][0]["folder"] if facts["kits"] else None
            new_kit = newest if newest and newest in new_kits else None
            recent = st.get("recent") if isinstance(st.get("recent"), dict) else {}
            first = first_hello(facts, st)
            if first:
                chosen = _first_chosen(now)
            else:
                chosen = choose(facts, now, rng, away=away, new_kit=new_kit, recent=recent)
            if chosen is None:
                return None
            out = _answer(chosen, facts, now, kept=False)
            if not first:
                recent = {"greetings": (list(recent.get("greetings") or []) + ([chosen["greeting_t"]] if chosen["greeting_t"] else []))[-RECENT:],
                          "lines": (list(recent.get("lines") or []) + [chosen["line_t"]])[-RECENT:]}
            st["recent"] = recent
            st["kits_seen"] = list(facts.get("kits_seen") or [])
        st["chosen"] = chosen
        st["last_visit"] = _iso(now)
        if write and not facts.get("cant_tell"):
            save_state(st)
        return out


def show(now=None):
    now = now or datetime.now()
    facts = gather(now)
    st = load_state()
    last_visit = _when(st.get("last_visit"))
    away = bool(last_visit) and now - last_visit >= timedelta(days=AWAY_DAYS)
    pool = line_pool(facts, now, away)
    groups = {}
    for _, g, t, s in pool:
        if fill(t, facts, now, s):
            groups[g] = groups.get(g, 0) + 1
    return {"now": _iso(now), "facts": facts, "away": away, "greetings": len(greetings(facts, now, away)),
            "line_groups": groups, "kept": st.get("chosen"), "last_visit": st.get("last_visit")}


def main():
    ap = argparse.ArgumentParser(description="The home page's hello.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("show")
    p = sub.add_parser("pick")
    p.add_argument("--now", help="pretend it is this time on this computer, 2026-11-21T09:30")
    p.add_argument("--seed", type=int)
    p.add_argument("--fresh", action="store_true", help="a new hello even when one is kept")
    p.add_argument("--dry-run", action="store_true", help="keep nothing")
    a = ap.parse_args()
    if a.cmd == "show":
        say(json.dumps(show(), indent=1, ensure_ascii=False))
        return 0
    now = None
    if a.now:
        now = _when(a.now)
        if now is None:
            say("--now wants a time like 2026-11-21T09:30")
            return 2
    rng = random.Random(a.seed) if a.seed is not None else None
    say(json.dumps(pick(now=now, rng=rng, fresh=a.fresh, write=not a.dry_run), indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
