#!/usr/bin/env python3
"""Your library: every shoot's photos and clips in one place."""
import argparse
import hashlib
import json
import os
import re
import sys
import unicodedata
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import posts
import studio_file
import this_computer

HOME = Path(os.environ.get("STUDIO_HOME", Path.home() / ".studio"))
NAME = "My vault"
MARK = "vault"
OWN = ""
FOLDERS = ("Photos", "Footage", "Music", "Talking", "Carousel", "Stories", "Reels")
WHATS = ("photos", "clips")
EVERYTHING = True
NAMES_MOST = 99


class Trouble(RuntimeError):
    pass


def say(msg):
    try:
        print(msg, flush=True)
    except (BrokenPipeError, OSError):
        pass


def _nfc(s):
    return unicodedata.normalize("NFC", str(s))


def _kit():
    import kit as kit_mod
    return kit_mod


def _json(p):
    try:
        d = json.loads(Path(p).read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_whole(path, obj):
    path = Path(path)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        tmp.write_text(json.dumps(obj, indent=1, ensure_ascii=False), encoding="utf-8")
        this_computer.replace(tmp, path)
    except BaseException:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise


def content():
    try:
        h = posts.home()
    except (Exception, SystemExit):
        return None
    if not h:
        return None
    c = h / posts.CONTENT_NAME
    return c if c.is_dir() else None


def _why_no_content():
    try:
        h = posts.home()
        if h is None:
            return studio_file.CANT_READ if posts.settings_unread() else None
        return posts.content_gone(h) if h.is_dir() else None
    except (Exception, SystemExit):
        return None


def _away_words():
    try:
        h = posts.home()
        if h is not None and not h.is_dir():
            import new_shoot
            return new_shoot.WORDS["unplugged"]
        return _why_no_content() or ""
    except (Exception, SystemExit):
        return ""


def _kit_dirs(c):
    out = []
    try:
        names = sorted(os.listdir(c))
    except OSError:
        return out
    for name in names:
        if name.startswith("."):
            continue
        d = c / name
        try:
            if d.is_symlink() or not d.is_dir() or not (d / ".kit" / "kit.json").is_file():
                continue
        except OSError:
            continue
        out.append(d)
    return out


def is_vault(kit_or_rec):
    if isinstance(kit_or_rec, dict):
        return kit_or_rec.get(MARK) is True
    if kit_or_rec is None:
        return False
    rec, how = posts.kit_rec(kit_or_rec)
    return rec.get(MARK) is True or (how in ("unread", "none") and _vault_unread(kit_or_rec))


CANT_READ_VAULT = ("I can't read your vault's own record right now, so nothing was made, copied or changed. "
                   "Try again in a moment. If it keeps happening, tell the Assistant.")
CANT_READ_LIST = ("I can't read your vault's list of photo numbers right now, so nothing was changed. "
                  "Try again in a moment. If it keeps happening, tell the Assistant.")


def _vault_unread(d):
    d = Path(d)
    rec, how = posts.kit_rec(d)
    if how in ("ok", "prev"):
        return False
    if how == "none":
        return bool(_json(d / ".kit" / "vault.json").get("numbers"))
    try:
        if (d / ".kit" / "vault.json").is_file():
            return True
    except OSError:
        return True
    return _json(d / ".kit" / "sheet.json").get(MARK) is True


def find():
    c = content()
    if c is None:
        return None
    for d in _kit_dirs(c):
        if posts.kit_rec(d)[0].get(MARK) is True:
            return d
    try:
        names = sorted(os.listdir(c))
    except OSError:
        return None
    for name in names:
        d = c / name
        try:
            if not name.startswith(".") and not d.is_symlink() and (d / ".kit" / "vault.json").is_file() and is_vault(d):
                return d
        except OSError:
            continue
    return None


def mended(v):
    kit_mod = _kit()
    v = Path(v)
    if posts.kit_rec(v)[1] == "ok":
        return True
    try:
        with kit_mod._held(v / ".kit" / "kit.lock", 10.0) as got:
            rec, how = kit_mod._look_rec(v) if got is not False else (None, "busy")
            if how == "ok":
                return True
            if how == "busy":
                return False
            if not is_vault(rec or {}):
                rec = {"name": NAME, MARK: True, "folder": v.name, "source": "vault",
                       "made": datetime.now().isoformat(timespec="seconds")}
            kit_mod.save_rec(v, rec)
            return True
    except OSError:
        return False


def who(name):
    name = str(name or "").strip()
    return name if name == NAME else None


def _free_name(c):
    try:
        taken = {_nfc(e).casefold() for e in os.listdir(c)}
    except OSError:
        taken = set()
    for i in range(1, NAMES_MOST + 1):
        name = NAME if i == 1 else f"{NAME} {i}"
        if _nfc(name).casefold() not in taken:
            return name
    raise Trouble("There are too many folders called My vault in Your Content. Nothing was made.")


def ensure():
    c = content()
    if c is None:
        why = _why_no_content()
        if why:
            raise Trouble(why)
        raise Trouble("The Assistant's folder isn't set up yet, or its drive isn't plugged in. Nothing was made.")
    kit_mod = _kit()
    HOME.mkdir(parents=True, exist_ok=True)
    with kit_mod._held(HOME / "vault.lock", 30.0) as got:
        if got is False:
            raise Trouble("The vault is being made right now. Try again in a moment.")
        other = posts.home_other()
        if other:
            raise Trouble(other)
        v = find()
        if v is not None:
            if not mended(v):
                raise Trouble(CANT_READ_VAULT)
            return v, False
        for d in _kit_dirs(c):
            if _vault_unread(d):
                raise Trouble(CANT_READ_VAULT)
        v = c / _free_name(c)
        v.mkdir()
        for sub in FOLDERS:
            (v / sub).mkdir(exist_ok=True)
        hid = kit_mod.hidden(v)
        _write_whole(hid / "sheet.json", {MARK: True, "folder": str(v / "Photos"), "photos": [], "retired": []})
        _write_whole(hid / "vault.json", {"numbers": {}, "next": 1, "out": {}, "from": None})
        kit_mod.save_rec(v, {"name": NAME, MARK: True, "folder": v.name, "source": "vault",
                             "made": datetime.now().isoformat(timespec="seconds")})
        return v, True


def members(vault_kit=None):
    c = content()
    if c is None:
        return []
    out = []
    for d in _kit_dirs(c):
        rec, how = posts.kit_rec(d)
        if rec.get(MARK) is True or (how == "unread" and _vault_unread(d)):
            continue
        if rec.get("single") is True or (how == "unread" and (d / ".kit" / "single-post").exists()):
            continue
        sheet = d / ".kit" / "sheet.json"
        rows = _rows(sheet)
        day = rec.get("date") if isinstance(rec.get("date"), str) else ""
        out.append({"folder": d.name, "name": posts.shown_name(rec, d.name), "date": day, "photos": len(rows),
                    "listed": sheet.is_file(), "path": d})
    out.sort(key=lambda m: (m["date"], m["folder"]), reverse=True)
    return out


def _rows(sheet_file):
    try:
        d = json.loads(Path(sheet_file).read_text(encoding="utf-8"))
        return [x for x in d.get("photos", []) if isinstance(x, dict) and type(x.get("n")) is int and x["n"] >= 1
                and isinstance(x.get("file"), str) and x["file"]]
    except (OSError, ValueError, AttributeError, TypeError):
        return []


_REC = {}


def _member_photos(d):
    rec_file = d / ".kit" / "kit.json"
    try:
        st = rec_file.stat()
    except OSError:
        return None
    key = (st.st_mtime_ns, st.st_size)
    hit = _REC.get(str(d))
    if hit and hit[0] == key:
        return hit[1]
    rec = _json(rec_file)
    folder = None
    try:
        if not d.is_symlink() and rec.get(MARK) is not True:
            folder = Path(rec["photos_dir"]) if isinstance(rec.get("photos_dir"), str) and rec["photos_dir"] else d / "Photos"
    except OSError:
        folder = None
    if len(_REC) > 500:
        _REC.clear()
    _REC[str(d)] = (key, folder)
    return folder


POINT_WORDS = {
    "gone": "This one isn't where it was. If it's on a drive, plug it in. If you moved it, open its post kit and press Find my photos.",
    "changed": "This one was saved again since it went into its post kit. Open that post kit and press Use the new versions.",
    "away_some": "{n} of these are on {drive}. Plug it in to use them.",
    "away_some_noname": "{n} of these are on a drive that isn't plugged in. Plug it in to use them.",
    "keep_member": "That one is in a post kit, {shoot}, which uses it where it is. Nothing was copied.",
}
_POINTING = {}
_BY_N = {}


def points_at(d):
    import kit_points
    d = Path(d)
    try:
        st = (d / ".kit" / "kit.json").stat()
    except OSError:
        return kit_points.is_pointing(d)
    key = (st.st_mtime_ns, st.st_size)
    hit = _POINTING.get(str(d))
    if hit is None or hit[0] != key:
        if len(_POINTING) > 500:
            _POINTING.clear()
        hit = (key, kit_points.is_pointing(d))
        _POINTING[str(d)] = hit
    return hit[1]


def member_point(vault_kit, row):
    member = row.get("kit")
    if not isinstance(member, str) or not member or "/" in member or "\\" in member or "\x00" in member or member.startswith("."):
        return None
    home = Path(vault_kit).parent / member
    if _member_photos(home) is None or not points_at(home):
        return None
    import kit_points
    pts = kit_points.load(home)
    hit = _BY_N.get(str(home))
    if hit is None or hit[0] is not pts:
        if len(_BY_N) > 500:
            _BY_N.clear()
        hit = (pts, kit_points._by_number(home))
        _BY_N[str(home)] = hit
    pt = hit[1].get(row.get("src"))
    if pt is not None and _nfc(pt["name"]).casefold() != _nfc(Path(str(row.get("file") or "")).name).casefold():
        pt = None
    return home, pt


def _point_at(home, pt, ask=False, strict=False):
    import kit_points
    import vault_points as VP
    if pt is None:
        why = kit_points.why_unreadable(home)
        return {"s": "unreadable" if why else "gone", "w": why or POINT_WORDS["gone"], "l": ""}
    w = kit_points.where(home, pt, strict=True) if strict else kit_points.where(home, pt)
    if w["state"] == "here":
        return None
    if w["state"] == "away":
        words = VP.WORDS["away"].format(drive=w["drive"]) if w["drive"] else VP.OUR_WORDS["away_noname"]
    elif w["state"] == "cloud":
        if ask:
            kit_points._ask_cloud(home, [(pt, w.get("at"))])
        words = (VP.OUR_WORDS["cloud_pc"] if this_computer.WINDOWS else VP.WORDS["cloud_offline"] if this_computer.online() is False
                 else VP.OUR_WORDS["cloud_getting_plain"])
    else:
        words = POINT_WORDS[w["state"]]
    return {"s": w["state"], "w": words, "l": VP.label(w), "d": w["drive"]}


def member_at(vault_kit, row, ask=False, strict=False):
    got = member_point(vault_kit, row)
    return None if got is None else _point_at(got[0], got[1], ask, strict)


def video_point(home, name):
    import kit_points
    want = _nfc(kit_points._strip_footage(str(name or "").replace("\\", "/"))).casefold()
    return next((p for p in kit_points.load(home).values() if p["what"] == "video"
                 and _nfc(p.get("vname") or p["name"]).casefold() == want), None)


def for_page(at):
    return None if at is None else {k: at[k] for k in ("s", "w", "l")}


def stuck_words(ats):
    if not ats:
        return ""
    if len(ats) > 1 and all(a["s"] == "away" for a in ats) and len({a.get("d") for a in ats}) == 1:
        d = ats[0].get("d")
        return POINT_WORDS["away_some"].format(n=len(ats), drive=d) if d else POINT_WORDS["away_some_noname"].format(n=len(ats))
    return ats[0]["w"]


def row_file(vault_kit, row):
    try:
        name = Path(row["file"]).name
        member = row.get("kit")
        if not name or name.startswith(".") or not isinstance(member, str):
            return None
        vault_kit = Path(vault_kit)
        if member == OWN and isinstance(row.get("pt"), str):
            import vault_points
            pt = vault_points.load(vault_kit).get(row["pt"])
            return vault_points.file_of(vault_kit, pt) if pt is not None else None
        if member == OWN:
            return vault_kit / "Photos" / name
        if "/" in member or "\\" in member or "\x00" in member or member.startswith("."):
            return None
        folder = _member_photos(vault_kit.parent / member)
        if folder is not None and points_at(vault_kit.parent / member):
            import kit_points
            home, pt = member_point(vault_kit, row) or (None, None)
            return kit_points.where(home, pt)["path"] if pt is not None else None
        return folder / name if folder is not None else None
    except (OSError, KeyError, TypeError, ValueError, AttributeError):
        return None


UNUSABLE = "not-usable"


def with_files(vault_kit, rows):
    out = []
    for x in rows:
        p = row_file(vault_kit, x)
        if p is None and isinstance(x, dict) and x.get("kit") == OWN and isinstance(x.get("pt"), str) and x["pt"]:
            p = Path(vault_kit) / ".kit" / UNUSABLE / (Path(str(x.get("file") or "")).name or "photo")
        if p is None and isinstance(x, dict) and member_point(vault_kit, x) is not None:
            p = Path(vault_kit) / ".kit" / UNUSABLE / (Path(str(x.get("file") or "")).name or "photo")
        out.append(dict(x, file=str(p)) if p is not None else x)
    return out


def files(vault_kit):
    out = []
    for x in _rows(Path(vault_kit) / ".kit" / "sheet.json"):
        p = row_file(vault_kit, x)
        try:
            if p is not None and p.is_file():
                out.append(p)
        except OSError:
            pass
    return out


def _key(member, src):
    return f"{member}#{src}"


def _own_key(name):
    return "own:" + _nfc(name)


PT = "pt:"


def _is_own(key):
    return key.startswith("own:") or key.startswith(PT)


def _state(vault_kit, d=None):
    if d is None:
        d = _json(Path(vault_kit) / ".kit" / "vault.json")
    numbers = {k: n for k, n in (d.get("numbers") or {}).items() if isinstance(k, str) and type(n) is int and n >= 1} \
        if isinstance(d.get("numbers"), dict) else {}
    nxt = d.get("next") if type(d.get("next")) is int and d["next"] >= 1 else 1
    nxt = max([nxt] + [n + 1 for n in numbers.values()])
    out_ = d.get("out") if isinstance(d.get("out"), dict) else {}
    out_ = {w: dict(v) for w, v in out_.items() if w in WHATS and isinstance(v, dict)}
    return {"numbers": numbers, "next": nxt, "out": out_, "from": d.get("from")}


def _keys_of_list(d):
    out = {}
    if not isinstance(d, dict):
        return out
    for part in ("photos", "retired"):
        for x in d.get(part) if isinstance(d.get(part), list) else []:
            if not isinstance(x, dict) or type(x.get("n")) is not int or x["n"] < 1 or not isinstance(x.get("kit"), str):
                continue
            if x["kit"] == OWN and isinstance(x.get("pt"), str) and x["pt"]:
                k = PT + x["pt"]
            elif x["kit"] == OWN:
                name = Path(str(x.get("file") or "")).name
                if not name or name == "?":
                    continue
                k = _own_key(name)
            elif type(x.get("src")) is int:
                k = _key(x["kit"], x["src"])
            else:
                continue
            out.setdefault(k, x["n"])
    return out


def _state_to_write(vault_kit):
    hid = Path(vault_kit) / ".kit"
    f = hid / "vault.json"
    raw = None
    try:
        raw = f.read_bytes()
    except FileNotFoundError:
        pass
    except OSError:
        raise Trouble(CANT_READ_LIST)
    if raw is not None:
        try:
            d = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            d = None
        if isinstance(d, dict) and isinstance(d.get("numbers"), dict):
            return _state(vault_kit, d), False
    lists = []
    for name in ("sheet.json", "sheet.prev.json"):
        try:
            lists.append(json.loads((hid / name).read_text(encoding="utf-8")))
        except FileNotFoundError:
            lists.append(None)
        except ValueError:
            lists.append(None)
        except OSError:
            if name == "sheet.json":
                raise Trouble(CANT_READ_LIST)
            lists.append(None)
    before = _json(hid / "vault.prev.json")
    was = _state(vault_kit, before) if isinstance(before.get("numbers"), dict) else {"numbers": {}, "out": {}}
    numbers, used = {}, set()
    for src in (_keys_of_list(lists[0]), was["numbers"], _keys_of_list(lists[1])):
        for k, n in sorted(src.items(), key=lambda kv: kv[1]):
            if k not in numbers and n not in used:
                numbers[k] = n
                used.add(n)
    if raw is None and not numbers:
        return _state(vault_kit, {}), False
    if raw is not None:
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S") + f"-{os.getpid()}"
        try:
            tmp = hid / f".vault.damaged-{stamp}.tmp"
            tmp.write_bytes(raw)
            for i in range(1, 100):
                if this_computer.rename_new(tmp, hid / f"vault.damaged-{stamp}{'' if i == 1 else f'-{i}'}.json"):
                    break
            else:
                tmp.unlink()
        except OSError:
            pass
    st = _state(vault_kit, {"numbers": numbers, "out": was["out"], "from": None})
    return st, True


def _keep_prev(hid):
    try:
        was = (hid / "vault.json").read_bytes()
        if not isinstance(json.loads(was.decode("utf-8")), dict):
            return
        tmp = hid / f".vault.prev.json.{os.getpid()}.tmp"
        tmp.write_bytes(was)
        this_computer.replace(tmp, hid / "vault.prev.json")
    except (OSError, ValueError, UnicodeDecodeError):
        pass


def _follow_renames(vault_kit, mem, st, prev_rows):
    names = {m["folder"] for m in mem}
    claims = {}
    for m in mem:
        old = _json(m["path"] / ".kit" / "kit.json").get("folder")
        if isinstance(old, str) and old and old != m["folder"] and old not in names and "/" not in old and "\\" not in old:
            claims.setdefault(old, []).append(m["folder"])
    moved = {}
    for old, news in claims.items():
        if len(news) != 1:
            continue
        new = news[0]
        held = [k for k in st["numbers"] if not k.startswith("own:") and k.rpartition("#")[0] == old]
        if not held or any(not k.startswith("own:") and k.rpartition("#")[0] == new for k in st["numbers"]):
            continue
        moved[old] = new
    if not moved:
        return moved

    def photo_key(k):
        if k.startswith("own:"):
            return k
        member, _, src = k.rpartition("#")
        return _key(moved[member], src) if member in moved else k

    def clip_key(k):
        member, sep, cid = k.rpartition(":")
        return clip_out_key(moved[member], cid) if sep and member in moved else k

    st["numbers"] = {photo_key(k): n for k, n in st["numbers"].items()}
    if isinstance(st["out"].get("photos"), dict):
        st["out"]["photos"] = {photo_key(k): w for k, w in st["out"]["photos"].items()}
    if isinstance(st["out"].get("clips"), dict):
        st["out"]["clips"] = {clip_key(k): w for k, w in st["out"]["clips"].items()}
    for n, x in list(prev_rows.items()):
        if x.get("kit") in moved:
            prev_rows[n] = dict(x, kit=moved[x["kit"]])
    return moved


def _own_photos(vault_kit):
    kit_mod = _kit()
    folder = Path(vault_kit) / "Photos"
    try:
        import vault_points
        theirs = vault_points.copy_names(vault_kit, "photo")
    except (Exception, SystemExit):
        theirs = set()
    try:
        return [p for p in sorted(folder.iterdir(), key=lambda p: p.name.lower())
                if not p.name.startswith(".") and p.suffix.lower() in kit_mod.PHOTO and not p.is_symlink() and p.is_file()
                and _nfc(p.name).casefold() not in theirs]
    except OSError:
        return []


def _signature(vault_kit):
    c = Path(vault_kit).parent
    kits = {}
    for d in _kit_dirs(c):
        if d == Path(vault_kit):
            continue
        try:
            st = (d / ".kit" / "sheet.json").stat()
            kits[d.name] = [st.st_mtime_ns, st.st_size]
        except OSError:
            kits[d.name] = None
        if kits[d.name] is not None and points_at(d):
            try:
                st = (d / ".kit" / "kit-points.json").stat()
                kits[d.name] += [st.st_mtime_ns, st.st_size]
            except OSError:
                pass
    own = []
    for p in _own_photos(vault_kit):
        try:
            st = p.stat()
            own.append([_nfc(p.name), st.st_mtime_ns, st.st_size])
        except OSError:
            pass
    sig = {"kits": kits, "own": own}
    try:
        st = (Path(vault_kit) / ".kit" / "vault-points.json").stat()
        sig["points"] = [st.st_mtime_ns, st.st_size]
    except OSError:
        pass
    return sig


def changed(vault_kit):
    import time
    sig = _signature(vault_kit)
    now = time.time_ns()
    settled = all(now - t >= 2_000_000_000 for _, t, _ in sig["own"])
    return {"changed": _state(vault_kit)["from"] != sig, "settled": settled}


def _way(w, h):
    return "tall" if h > w * 1.05 else "wide" if w > h * 1.05 else "square"


def relist(vault_kit, quick=False):
    kit_mod = _kit()
    vault_kit = Path(vault_kit)
    hid = vault_kit / ".kit"
    if not is_vault(vault_kit):
        raise Trouble("That folder isn't the vault. Nothing was changed.")
    with kit_mod._held(hid / "vault.lock", 30.0) as got:
        if got is False:
            raise Trouble("The vault's list is being made right now. Try again in a moment.")
        import vault_points
        why_not = vault_points.why_unreadable(vault_kit)
        if why_not:
            raise Trouble(why_not)
        sig = _signature(vault_kit)
        st, recovered = _state_to_write(vault_kit)
        sheet_file = hid / "sheet.json"
        prev = _json(sheet_file)
        had = sheet_file.is_file()
        prev_rows = {x["n"]: x for x in _rows(sheet_file)}
        mem = sorted(members(vault_kit), key=lambda m: (m["date"], m["folder"]))
        renamed = _follow_renames(vault_kit, mem, st, prev_rows)
        numbers, nxt = dict(st["numbers"]), st["next"]
        out_photos = st["out"].get("photos") or {}
        prev_retired = {x["n"]: x for x in (prev.get("retired") or []) if isinstance(x, dict) and type(x.get("n")) is int} \
            if isinstance(prev.get("retired"), list) else {}
        prev_of = {}
        for x in prev_rows.values():
            prev_of.setdefault(x.get("kit"), []).append(x)

        found, waiting = [], []
        pointed = {}
        for pt in vault_points.photos(vault_kit):
            pointed.setdefault((_nfc(pt["name"]).casefold(), pt["size"]), set()).add(pt["id"])
            if pt.get("head"):
                pointed[(_nfc(pt["name"]).casefold(), pt["size"])].add("head:" + pt["head"])

        def twin_of_pointed(f):
            if not pointed:
                return False
            try:
                size = f.stat().st_size
                ids = pointed.get((_nfc(f.name).casefold(), size))
                return bool(ids) and vault_points.new_id(f.name, size, vault_points.head_hash(f), 0) in ids
            except OSError:
                return False

        def twin_in_record(m, x):
            pt = (member_point(vault_kit, {"kit": m["folder"], "src": x["n"], "file": x["file"]}) or (None, None))[1] if pointed else None
            if pt is None:
                return False
            have = pointed.get((_nfc(pt["name"]).casefold(), pt["size"])) or ()
            return bool(pt["id"] in have or (pt.get("head") and "head:" + pt["head"] in have))
        for m in mem:
            rows = _rows(m["path"] / ".kit" / "sheet.json")
            if not rows:
                if not m["listed"]:
                    waiting.append(m["folder"])
                for x in sorted(prev_of.get(m["folder"], []), key=lambda x: x["n"]):
                    found.append((_key(m["folder"], x.get("src")), {k: v for k, v in x.items() if k != "n"}))
                continue
            folder = _member_photos(m["path"])
            by_record = folder is not None and points_at(m["path"])
            for x in sorted(rows, key=lambda x: x["n"]):
                name = Path(x["file"]).name
                if not name or name.startswith("."):
                    continue
                if _key(m["folder"], x["n"]) not in numbers and folder is not None and (
                        twin_in_record(m, x) if by_record else twin_of_pointed(folder / name)):
                    continue
                found.append((_key(m["folder"], x["n"]),
                              {"file": str(folder / name) if folder is not None else x["file"], "w": x.get("w") or 0,
                               "h": x.get("h") or 0, "way": x.get("way") or "", "kit": m["folder"], "src": x["n"]}))
        for p in _own_photos(vault_kit):
            k = _own_key(p.name)
            old = prev_rows.get(numbers.get(k)) if k in numbers else None
            if old and old.get("w") and old.get("h") and old.get("kit") == OWN and _nfc(Path(old["file"]).name) == _nfc(p.name):
                w, h = old["w"], old["h"]
            else:
                got_size = kit_mod.size_of(p)
                w, h = (got_size if got_size else (0, 0))
            found.append((k, {"file": str(p), "w": w, "h": h, "way": _way(w, h) if w and h else "", "kit": OWN, "src": None}))
        for pt in vault_points.photos(vault_kit):
            k = PT + pt["id"]
            old = prev_rows.get(numbers.get(k)) if k in numbers else None
            if old and old.get("w") and old.get("h") and old.get("pt") == pt["id"] and old.get("sz") == pt["size"]:
                w, h = old["w"], old["h"]
            else:
                f = vault_points.file_of(vault_kit, pt)
                got_size = kit_mod.size_of(f) if f is not None else None
                w, h = (got_size if got_size else (0, 0))
            found.append((k, {"file": pt["place"], "w": w, "h": h, "way": _way(w, h) if w and h else "", "kit": OWN,
                              "src": None, "pt": pt["id"], "sz": pt["size"]}))
        kept_rows = [x for x in prev_retired.values() if isinstance(x.get("pt"), str) and x.get("lost") is True]
        lost = vault_points.lost_ids(vault_kit, list(prev_rows.values()) + kept_rows)
        if lost:
            places = {pt["place"] for pt in vault_points.photos(vault_kit)}
            for x in sorted(list(prev_rows.values()) + [{k: v for k, v in x.items() if k != "lost"} for x in kept_rows], key=lambda x: x["n"]):
                if x.get("pt") in lost and x["file"] not in places:
                    found.append((PT + x["pt"], {k: v for k, v in x.items() if k != "n"}))

        photos, here = [], set()
        for k, row in found:
            if k in here or k in out_photos:
                continue
            here.add(k)
            if k not in numbers:
                numbers[k] = nxt
                nxt += 1
            n = numbers[k]
            if row.get("kit") == OWN:
                row = dict(row, src=n)
            photos.append(dict({"n": n}, **row))
        photos.sort(key=lambda x: x["n"])
        now_ns = {x["n"] for x in photos}
        retired = []
        for k, n in sorted(numbers.items(), key=lambda kv: kv[1]):
            if n in now_ns:
                continue
            old = prev_rows.get(n) or prev_retired.get(n) or {}
            member, _, src = k.rpartition("#") if not _is_own(k) else (OWN, "", None)
            gone_row = {"n": n, "file": Path(str(old.get("file") or (k[4:] if k.startswith("own:") else "?"))).name,
                        "kit": member, "src": int(src) if isinstance(src, str) and src.isdigit() else None}
            if k.startswith(PT):
                gone_row["pt"] = k[len(PT):]
                if k in out_photos and (old.get("lost") is True or (gone_row["pt"] in lost and n in prev_rows)):
                    gone_row = dict(old, lost=True)
            retired.append(gone_row)
        new_list = {MARK: True, "folder": str(vault_kit / "Photos"), "photos": photos, "retired": retired}
        added = sorted(now_ns - set(prev_rows) - set(prev_retired))
        gone = sorted(set(prev_rows) - now_ns)
        back = sorted(set(prev_retired) & now_ns)
        same = had and prev.get("photos") == photos and (prev.get("retired") or []) == retired and prev.get(MARK) is True
        res = {"ok": True, "photos": len(photos), "added": added, "gone": gone, "back": back, "same": bool(same),
               "waiting": waiting, "sheets": [], "recovered": recovered, "renamed": renamed}
        new_state = {"numbers": numbers, "next": nxt, "out": st["out"], "from": sig}
        kept = False
        if not same:
            if had:
                new_list.update(added=added, gone=gone, back=back)
            _keep_prev(hid)
            kept = True
            _write_whole(hid / "vault.json", dict(new_state, **{"from": st["from"]}))
            if had:
                try:
                    tmp = hid / f".sheet.prev.json.{os.getpid()}.tmp"
                    tmp.write_bytes(sheet_file.read_bytes())
                    this_computer.replace(tmp, hid / "sheet.prev.json")
                except OSError:
                    pass
            _write_whole(sheet_file, new_list)
        if _json(hid / "vault.json") != new_state:
            if not kept:
                _keep_prev(hid)
            _write_whole(hid / "vault.json", new_state)
        if not same:
            count = len(photos)

            def note(r):
                r["numbered"] = count
            try:
                kit_mod.update_rec(vault_kit, note)
            except kit_mod.RecordUnread:
                pass
        if not quick and photos:
            try:
                res["sheets"] = [str(p) for p in _draw_sheets(vault_kit, photos)]
            except Exception as e:
                res["sheet_trouble"] = f"{e.__class__.__name__}: {str(e)[:160]}"
        return res


def _draw_sheets(vault_kit, photos, shortlist=False):
    kit_mod = _kit()
    d = str(kit_mod.REEL_PY.parent)
    saved = list(sys.path)
    if d not in sys.path:
        sys.path.append(d)
    try:
        import reel
    finally:
        sys.path[:] = saved + [x for x in sys.path if x not in saved]
    wd = Path(vault_kit) / ".kit" / "reels"
    wd.mkdir(exist_ok=True)
    if shortlist:
        wd = wd / "shortlist"
        wd.mkdir(exist_ok=True)
    rows = with_files(vault_kit, photos)
    return reel.make_sheets([Path(x["file"]) for x in rows], wd, labels=[x["n"] for x in rows])


ONLY_MOST = 480


def parse_numbers(text):
    out = []
    for part in str(text or "").replace(" to ", "-").replace(";", ",").split(","):
        part = part.strip()
        if not part:
            continue
        a, dash, b = part.partition("-")
        a, b = a.strip(), b.strip()
        a, b = a[1:] if a[:1] in ("p", "P") else a, b[1:] if b[:1] in ("p", "P") else b
        if not a.isdigit() or (dash and not b.isdigit()):
            raise Trouble(f"\"{part}\" is not a photo's number. Give the numbers as vault.py find prints them: 12, 15, 20 to 24.")
        lo, hi = int(a), int(b) if dash else int(a)
        if hi < lo or hi - lo > 5000:
            raise Trouble(f"\"{part}\" is not a run of numbers.")
        for n in range(lo, hi + 1):
            if n not in out:
                out.append(n)
    if not out:
        raise Trouble("No numbers given. Give the photos' numbers as vault.py find prints them: 12, 15, 20 to 24.")
    return out


def shortlist_sheets(vault_kit, numbers):
    res = relist(vault_kit, quick=True)
    by = {x["n"]: x for x in _rows(Path(vault_kit) / ".kit" / "sheet.json")}
    drawn = sorted(n for n in numbers if n in by)
    unknown = [n for n in numbers if n not in by]
    if len(drawn) > ONLY_MOST:
        raise Trouble(f"That is {len(drawn):,} photos, too many for a shortlist ({ONLY_MOST} at the most). Narrow the "
                      "search, or draw the whole vault's sheets with `vault.py relist --sheets`.")
    sheets = [str(p) for p in _draw_sheets(vault_kit, [by[n] for n in drawn], shortlist=True)] if drawn else []
    return {"sheets": sheets, "drawn": drawn, "unknown": unknown, "photos": res["photos"]}


def rows_by_group(vault_kit):
    rows = _rows(Path(vault_kit) / ".kit" / "sheet.json")
    gone = (_state(vault_kit)["out"].get("photos") or {})
    by = {}
    for x in rows:
        if gone and photo_out_key(x) in gone:
            continue
        by.setdefault(x.get("kit") if isinstance(x.get("kit"), str) else OWN, []).append(x)
    out = []
    if by.get(OWN):
        out.append({"group": "added", "kit": OWN, "name": "", "date": "", "rows": by.pop(OWN)})
    by.pop(OWN, None)
    for m in members(vault_kit):
        if m["folder"] in by:
            out.append({"group": "kit", "kit": m["folder"], "name": m["name"], "date": m["date"], "rows": by.pop(m["folder"])})
    for folder in sorted(by):
        out.append({"group": "kit", "kit": folder, "name": folder, "date": "", "rows": by[folder]})
    return out


ADDS = "vault-adds.json"
ADD_JOB = "vault-add-job.json"
ADD_NAMES_MOST = 500
ADD_ASIDE = "copies-set-aside"
ADD_SAVE_EVERY = 10

ADD_WORDS = {
    "copied": "Copied {n} finished photo{s} into your vault. Your originals weren't moved.",
    "already_some": " {n} {were} already in your vault.",
    "already_all": "Those photos are already in your vault. Nothing was copied.",
    "left": " {n} file{s} left where {they}: not finished photos.",
    "none": "No finished photos (JPEGs) in that folder. Nothing was copied.",
    "from_kit": "That shoot is already in your vault, from its post kit.",
    "pointed": ("Those photos are already in your vault: it points at them where they are. Nothing was copied. To keep a "
                "full copy of one in your vault, use Keep a copy on it."),
    "own": "That folder is your vault's own. Nothing was copied.",
    "inside": "That folder is part of your Assistant folder. Pick the folder your finished photos were exported to.",
    "no_folder": "I can't see that folder right now. Nothing was copied.",
    "busy": "Photos are being copied into your vault right now. Try again when that's done.",
    "held": "Something stopped the copy part way: {why}. {n} of {of} photos are in, each one checked. Nothing is lost and your originals weren't moved; add the same folder again to finish.",
    "mismatch": "{n} photo{s} did not match the original after copying, so {they} not in your vault. Your originals weren't moved. Tell the Assistant.",
    "unread": "{n} file{s} in that folder could not be read, so {they} not in your vault. Nothing was changed there. Tell the Assistant.",
    "working": "Copying {n} of {of}…",
    "starting": "Looking at the photos in that folder…",
    "stopped": "The copy stopped before it finished. Nothing is lost; add the same folder again to finish.",
    "shut": " {n} folder{s} in there couldn't be opened, so nothing in {it} was copied. Once {it} can be opened, add this folder again.",
    "shut_only": "That folder, or a folder in it, couldn't be opened, so nothing was copied. Check that it opens, then add it again.",
    "not_here": " {n} more {are} only in iCloud, not on this {computer} yet, so {they} copied. Open that folder in {files}, download {them}, then add this folder again.",
    "not_here_only": "Nothing was copied: the {n} photo{s} there {are} only in iCloud, not on this {computer} yet. Open that folder in {files}, download {them}, then add it again.",
}


def _s(n):
    return "" if n == 1 else "s"


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _adds(vault_kit):
    d = _json(Path(vault_kit) / ".kit" / ADDS)
    runs = d.get("adds") if isinstance(d.get("adds"), list) else []
    return {"adds": [r for r in runs if isinstance(r, dict) and isinstance(r.get("files"), list)]}


ADD_JOB_LOCK = "vault-add-job.lock"
_JOB_HOLD = []


def _hold_job(vault_kit):
    try:
        f = open(Path(vault_kit) / ".kit" / ADD_JOB_LOCK, "ab")
    except OSError:
        return
    if this_computer.try_lock(f):
        _JOB_HOLD.append(f)
    else:
        f.close()


def _job_running(vault_kit, d):
    if this_computer.still_running(d.get("pid")) is False:
        return False
    if d.get("lock") is not True:
        return True
    try:
        with open(Path(vault_kit) / ".kit" / ADD_JOB_LOCK, "ab") as f:
            if this_computer.try_lock(f):
                this_computer.unlock(f)
                return False
    except OSError:
        pass
    return True


def _job_write(vault_kit, **facts):
    if _JOB_HOLD:
        facts["lock"] = True
    try:
        _write_whole(Path(vault_kit) / ".kit" / ADD_JOB, dict(facts, pid=os.getpid(), when=datetime.now().isoformat(timespec="seconds")))
    except OSError:
        pass


def _job_write_pid(vault_kit, pid):
    f = Path(vault_kit) / ".kit" / ADD_JOB
    d = _json(f)
    if d.get("state") == "working" and d.get("of") in (0, None) and not d.get("done"):
        try:
            _write_whole(f, dict(d, pid=pid, kind=d.get("kind") or "point"))
        except OSError:
            pass


def add_job(vault_kit):
    d = _json(Path(vault_kit) / ".kit" / ADD_JOB)
    if d.get("state") == "working" and not _job_running(vault_kit, d):
        d = _json(Path(vault_kit) / ".kit" / ADD_JOB) or d
    state = d.get("state") if d.get("state") in ("working", "done", "stopped") else "none"
    if state == "working" and not _job_running(vault_kit, d):
        words = ADD_WORDS["stopped"]
        if d.get("kind") == "point":
            import vault_points
            words = vault_points.OUR_WORDS["stopped"]
        return {"state": "stopped", "words": words, "done": d.get("done") or 0, "of": d.get("of") or 0, "copied": 0}
    return {"state": state, "words": str(d.get("words") or ""), "done": d.get("done") or 0, "of": d.get("of") or 0,
            "copied": d.get("copied") or 0}


def _inside(child, parent):
    try:
        child, parent = Path(child).resolve(), Path(parent).resolve()
    except OSError:
        return False
    return child == parent or parent in child.parents


def add_refusal(vault_kit, folder):
    vault_kit, src = Path(vault_kit), Path(folder)
    try:
        if not src.is_dir():
            return "no_folder"
    except OSError:
        return "no_folder"
    if _inside(src, vault_kit):
        return "own"
    c = vault_kit.parent
    for d in _kit_dirs(c):
        if d == vault_kit:
            continue
        photos = _member_photos(d)
        try:
            if _inside(src, d) or (photos is not None and src.resolve() == Path(photos).resolve()):
                return "from_kit"
        except OSError:
            continue
    try:
        h = posts.home()
    except (Exception, SystemExit):
        h = None
    if _inside(src, c) or _inside(c, src):
        return "inside"
    if h and _inside(src, h) and not _inside(src, Path(h) / posts.DROP_NAME):
        return "inside"
    return None


def _numbered_name(name, i):
    p = Path(name)
    return name if i == 1 else f"{p.stem} ({i}){p.suffix}"


def _taken(folder):
    try:
        return {_nfc(e).casefold(): e for e in os.listdir(folder)}
    except OSError:
        return {}


def _place_for(photos_dir, name, want, taken, seen):
    for i in range(1, ADD_NAMES_MOST + 1):
        cand = _numbered_name(name, i)
        key = _nfc(cand).casefold()
        if key not in taken:
            return cand, "new"
        exact = taken[key]
        if exact.endswith(".studio-partial"):
            continue
        if exact not in seen:
            try:
                seen[exact] = _sha(photos_dir / exact)
            except OSError:
                seen[exact] = None
        if seen[exact] == want:
            return exact, "there"
    return None


def _own_by_size(vault_kit):
    kit_mod = _kit()
    folder = Path(vault_kit) / "Photos"
    idx = {}
    try:
        names = os.listdir(folder)
    except OSError:
        return idx
    for name in names:
        if name.startswith(".") or name.endswith(".studio-partial") or Path(name).suffix.lower() not in kit_mod.PHOTO:
            continue
        p = folder / name
        try:
            if p.is_symlink() or not p.is_file():
                continue
            idx.setdefault(p.stat().st_size, []).append(name)
        except OSError:
            continue
    return idx


def _own_same(vault_kit, idx, size, want, seen):
    photos_dir = Path(vault_kit) / "Photos"
    for name in idx.get(size, ()):
        if name not in seen:
            try:
                seen[name] = _sha(photos_dir / name)
            except OSError:
                seen[name] = None
        if seen[name] == want:
            return name
    return None


def _add_words(res):
    w = ADD_WORDS
    if res.get("refused"):
        return w[res["refused"]]
    if res.get("held"):
        return w["held"].format(why=res["held"], n=res["copied"] + res["there"], of=res["photos"])
    left = sum(res["left"].values())
    tail = w["left"].format(n=left, s=_s(left), they="it is" if left == 1 else "they are") if left else ""
    shut, away = len(res.get("shut") or []), len(res.get("not_here") or [])
    facts = {"n": away, "s": _s(away), "are": "is" if away == 1 else "are", "them": "it" if away == 1 else "them",
             "computer": this_computer.COMPUTER, "files": this_computer.FILES_APP}
    shut_line = w["shut"].format(n=shut, s=_s(shut), it="it" if shut == 1 else "them") if shut else ""
    if not res["photos"]:
        if away:
            return w["not_here_only"].format(**facts) + tail + shut_line
        return (w["shut_only"] if shut else w["none"]) + tail
    tail += (w["not_here"].format(they="it wasn't" if away == 1 else "they weren't", **facts) if away else "") + shut_line
    unread = len(res.get("unread") or [])
    bad = len(res["problems"]) - unread
    out = ""
    if res["copied"]:
        out = w["copied"].format(n=res["copied"], s=_s(res["copied"]))
        if res["there"]:
            out += w["already_some"].format(n=res["there"], were="was" if res["there"] == 1 else "were")
    elif not bad and not unread:
        out = w["already_all"]
    if bad:
        out = (out + " " if out else "") + w["mismatch"].format(n=bad, s=_s(bad), they="it is" if bad == 1 else "they are")
    if unread:
        out = (out + " " if out else "") + w["unread"].format(n=unread, s=_s(unread), they="it is" if unread == 1 else "they are")
    return out + tail


def _shoot_index(vault_kit):
    idx = {}
    for m in members(vault_kit):
        folder = _member_photos(m["path"])
        if folder is None:
            continue
        if points_at(m["path"]):
            import kit_points
            for pt in kit_points.load(m["path"]).values():
                f = kit_points.where(m["path"], pt)["path"] if pt["what"] == "photo" else None
                if f is not None:
                    idx.setdefault((_nfc(pt["name"]).casefold(), pt["size"]), []).append((m["folder"], f))
            continue
        for x in _rows(m["path"] / ".kit" / "sheet.json"):
            name = Path(x["file"]).name
            f = folder / name
            try:
                size = f.stat().st_size
            except OSError:
                continue
            idx.setdefault((_nfc(name).casefold(), size), []).append((m["folder"], f))
    return idx


def _in_a_shoot(idx, name, size, want, seen):
    for member, f in idx.get((_nfc(name).casefold(), size), ()):
        key = str(f)
        if key not in seen:
            try:
                seen[key] = _sha(f)
            except OSError:
                seen[key] = None
        if seen[key] == want:
            return member
    return None


def _pointed_already(vault_kit, src):
    try:
        import vault_points
        pts = vault_points.load(vault_kit)
    except (Exception, SystemExit):
        return None
    if not pts:
        return None
    vault_points.forget_drives()
    places = set()
    for p in pts.values():
        if p.get("what") != "photo":
            continue
        places.add(str(p.get("place", "")))
        try:
            now, _away = vault_points.place_now(p)
        except (OSError, ValueError, TypeError, KeyError):
            now = None
        if now is not None:
            places.add(str(now))
    for rel in posts.walk(src):
        if posts.kind(rel) != "photo":
            continue
        here = str(src / rel)
        if any(this_computer.same_place(k, here) for k in places):
            return "pointed"
    return None


def add(vault_kit, folder, progress=None):
    kit_mod = _kit()
    vault_kit = Path(vault_kit)
    if not is_vault(vault_kit):
        raise Trouble("That folder isn't the vault. Nothing was changed.")
    res = {"ok": False, "refused": None, "photos": 0, "copied": 0, "there": 0, "left": {}, "problems": [], "held": None,
           "unread": [], "shut": [], "not_here": []}
    try:
        src = Path(folder).expanduser()
        src = src.resolve() if src.is_dir() else src
    except OSError:
        src = Path(folder)
    why = add_refusal(vault_kit, src) or _pointed_already(vault_kit, src)
    if why:
        res["refused"] = why
        res["words"] = _add_words(res)
        return res
    hid = vault_kit / ".kit"
    photos_dir = vault_kit / "Photos"
    with kit_mod._held(hid / "vault-add.lock", 2.0) as got:
        if got is False:
            res["refused"] = "busy"
            res["words"] = _add_words(res)
            return res
        photos_dir.mkdir(exist_ok=True)
        log = _adds(vault_kit)
        where = str(src)
        earlier = {}
        for r in log["adds"]:
            if this_computer.same_place(r.get("from", ""), where):
                for f in r["files"]:
                    if isinstance(f, dict) and f.get("done") and isinstance(f.get("src"), str):
                        earlier[f["src"]] = f
        run = next((r for r in log["adds"] if r.get("status") == "copying" and this_computer.same_place(r.get("from", ""), where)), None)
        files, left = [], {}
        for rel in posts.walk(src, res["shut"]):
            k = posts.kind(rel)
            if k != "photo":
                label = {"raw": "RAW file", "video": "video", "working": posts.WORKING.get(Path(rel).suffix.lower(), "working file")}.get(k, "other file")
                left[label] = left.get(label, 0) + 1
                continue
            files.append(rel)
        res["photos"], res["left"] = len(files), left
        res["not_here"] = [Path(r).name for r in posts.only_in_icloud(src) if posts.kind(r) == "photo"]
        taken, seen, plan = _taken(photos_dir), {}, []
        shoots, shoot_seen = _shoot_index(vault_kit), {}
        own_sizes, own_seen = _own_by_size(vault_kit), {}
        if progress:
            progress(0, len(files), False)
        for rel in files:
            p = src / rel
            try:
                st = p.stat()
                want = None
                was = earlier.get(rel)
                if not (was and was.get("size") == st.st_size and was.get("mtime") == int(st.st_mtime)
                        and isinstance(was.get("dst"), str) and _nfc(was["dst"]).casefold() in taken):
                    want = _sha(p)
            except OSError:
                plan.append({"src": rel, "size": None, "mtime": None, "sha256": None, "dst": None, "done": False,
                             "state": "could not read"})
                continue
            line = {"src": rel, "size": st.st_size, "mtime": int(st.st_mtime), "sha256": None, "dst": None, "done": False}
            if (was and was.get("size") == st.st_size and was.get("mtime") == int(st.st_mtime) and isinstance(was.get("dst"), str)
                    and _nfc(was["dst"]).casefold() in taken):
                line.update(sha256=was.get("sha256"), dst=taken[_nfc(was["dst"]).casefold()], done=True, state="there")
                plan.append(line)
                continue
            line["sha256"] = want
            member = _in_a_shoot(shoots, Path(rel).name, st.st_size, want, shoot_seen)
            if member is not None:
                line.update(done=True, state="there", **{"in": member})
                plan.append(line)
                continue
            same = _own_same(vault_kit, own_sizes, st.st_size, want, own_seen)
            if same is not None:
                line.update(dst=same, done=True, state="there")
                plan.append(line)
                continue
            spot = _place_for(photos_dir, Path(rel).name, want, taken, seen)
            if spot is None:
                line["state"] = "no name free"
                plan.append(line)
                continue
            line["dst"], state = spot
            if state == "there":
                line.update(done=True, state="there")
            else:
                line["state"] = "to copy"
                taken[_nfc(line["dst"]).casefold()] = line["dst"]
                seen[line["dst"]] = want
            plan.append(line)
        todo = [f for f in plan if f.get("state") == "to copy"]
        if not todo and run is None:
            res["there"] = sum(1 for f in plan if f.get("state") == "there")
            res["unread"] = [f["src"] for f in plan if f.get("state") == "could not read"]
            res["problems"] = [f["src"] for f in plan if f.get("state") in ("no name free", "could not read")]
            res["ok"] = not res["problems"]
            res["words"] = _add_words(res)
            return res
        if run is None:
            run = {"id": datetime.now().strftime("%Y%m%d-%H%M%S") + f"-{os.getpid()}", "from": where,
                   "started": datetime.now().isoformat(timespec="seconds")}
            log["adds"].append(run)
        run.update({"status": "copying", "files": plan, "left": left})
        _write_whole(hid / ADDS, log)
        stop_after = int(os.environ.get("STUDIO_VAULT_ADD_STOP_FOR_TESTS") or 0)
        made = 0
        for f in todo:
            dst = photos_dir / f["dst"]
            try:
                got_hash = posts.copy_checked(src / f["src"], dst, aside=hid / ADD_ASIDE)
                tries = 0
                while got_hash is None and dst.exists() and tries < 5:
                    tries += 1
                    spot = _place_for(photos_dir, Path(f["src"]).name, f["sha256"], _taken(photos_dir), {})
                    if spot is None:
                        break
                    f["dst"] = spot[0]
                    dst = photos_dir / f["dst"]
                    got_hash = f["sha256"] if spot[1] == "there" else posts.copy_checked(src / f["src"], dst, aside=hid / ADD_ASIDE)
            except OSError as ex:
                res["held"] = posts.could_not(ex)
                _write_whole(hid / ADDS, log)
                break
            if got_hash is not None:
                if got_hash != f["sha256"]:
                    f["sha256"] = got_hash
                    try:
                        now = (src / f["src"]).stat()
                        f.update(size=now.st_size, mtime=int(now.st_mtime))
                    except OSError:
                        pass
                f.update(done=True, state="copied")
                res["copied"] += 1
            else:
                f["state"] = "did not match"
            made += 1
            if made % ADD_SAVE_EVERY == 0:
                _write_whole(hid / ADDS, log)
            if progress:
                progress(made, len(todo), False)
            if stop_after and made >= stop_after:
                _write_whole(hid / ADDS, log)
                os._exit(9)
        res["there"] = sum(1 for f in plan if f.get("state") == "there")
        res["unread"] = [f["src"] for f in plan if f.get("state") == "could not read"]
        res["problems"] = [f["src"] for f in plan if f.get("state") in ("did not match", "no name free", "could not read")]
        if res["held"] is None:
            run["status"] = "problems" if res["problems"] else "done"
            run["finished"] = datetime.now().isoformat(timespec="seconds")
        run["copied"] = sum(1 for f in plan if f.get("state") == "copied")
        _write_whole(hid / ADDS, log)
    res["ok"] = res["held"] is None and not res["problems"]
    res["words"] = _add_words(res)
    if res["copied"]:
        try:
            relist(vault_kit, quick=True)
        except Trouble:
            pass
    return res


def unfinished_adds(vault_kit):
    return [r["from"] for r in _adds(vault_kit)["adds"] if r.get("status") == "copying" and isinstance(r.get("from"), str)]


def add_and_finish(vault_kit, folder, progress=None):
    for old in unfinished_adds(vault_kit):
        if not this_computer.same_place(old, str(Path(folder).expanduser().resolve() if Path(folder).expanduser().is_dir() else folder)):
            try:
                if Path(old).is_dir():
                    add(vault_kit, old)
            except (OSError, Trouble):
                pass
    return add(vault_kit, folder, progress)


def clip_count(vault_kit):
    n = 0
    vault_kit = Path(vault_kit)
    for d in [vault_kit] + [m["path"] for m in members(vault_kit)]:
        if d != vault_kit and points_at(d):
            import kit_points
            n += sum(1 for p in kit_points.load(d).values() if p["what"] == "video" and "footage" in kit_points._roles(p)
                     and str(p.get("vname") or p["name"]).lower().endswith((".mov", ".mp4", ".m4v")))
            continue
        f = Path(d) / "Footage"
        try:
            if f.is_symlink() or not f.is_dir():
                continue
            for e in os.listdir(f):
                if not e.startswith(".") and e.lower().endswith((".mov", ".mp4", ".m4v")) and not (f / e).is_symlink() and (f / e).is_file():
                    n += 1
        except OSError:
            continue
    return n


EVERYDAY = frozenset("me my on the a an of with at in and i to".split())
CLIP_EVERYDAY = EVERYDAY | frozenset("find every clip clips from any".split())
SEARCH_WORDS = {"not_named": "Not named yet"}


def fold(text):
    t = unicodedata.normalize("NFKD", str(text or "")).casefold()
    return "".join(c if c.isalnum() else " " for c in t if not unicodedata.combining(c))


def search_words(query, clips=False):
    drop = CLIP_EVERYDAY if clips else EVERYDAY
    out = []
    for w in fold(query).split():
        if w not in drop and w not in out:
            out.append(w)
    return out


SMILE_WORDS = ("laugh", "smil", "happy", "grin", "joy")


def found(words, text):
    t = fold(text)
    return all(w in t or (w.startswith(SMILE_WORDS) and "smiling" in t) for w in words)


def _clips_of(kit_dir):
    import reel_page
    rec = reel_page.load(kit_dir)
    out, seen = [], set()
    first = reel_page.REEL_FIRST
    for _vid, data in reel_page.reels.each(rec, reel_page.REEL_LIVE, first):
        if not isinstance(data, dict):
            continue
        for m in reel_page.moments_of(data):
            if m["id"] in seen or isinstance(m.get("from"), dict):
                continue
            seen.add(m["id"])
            label = " ".join(str(m.get("label") or "").split())
            named = bool(label) and not label.startswith(reel_page.PICK_AT)
            out.append({"id": m["id"], "label": label if named else SEARCH_WORDS["not_named"], "named": named,
                        "by": "you" if m.get("by") == "you" else "assistant",
                        "video": Path(str(m["video"]).replace("\\", "/")).name,
                        "start": round(float(m["start"]), 2), "end": round(float(m["end"]), 2)})
    return out


def catalog(kit, photos=True, clips=True, with_out=False):
    import photo_words
    kit = Path(kit)
    rec = _json(kit / ".kit" / "kit.json")
    is_v = rec.get(MARK) is True
    want_clips = clips
    shoots, photo_list, clips = [], [], []
    groups = rows_by_group(kit) if is_v else [{"group": "kit", "kit": kit.name, "name": posts.shown_name(rec, kit.name),
                                               "date": rec.get("date") if isinstance(rec.get("date"), str) else "",
                                               "rows": _rows(kit / ".kit" / "sheet.json")}]
    seen = {}
    points, lost = {}, set()
    if is_v and photos:
        import vault_points
        points = vault_points.load(kit)
        lost = vault_points.lost_ids(kit, [x for g in groups for x in g["rows"]], points)
    for g in groups:
        own = g["group"] == "added" or not is_v
        home = kit if own else kit.parent / g["kit"]
        words = photo_words.read(home) if photos else {}
        name = g["name"]
        tagged = 0
        for x in g["rows"] if photos else ():
            num = str(x["n"] if own else x.get("src"))
            tagged += 1 if (words.get(num) or {}).get("tags_at") else 0
            text = " ".join(t for t in (photo_words.text_of(words.get(num)), name) if t)
            one = {"n": x["n"], "kit": g["kit"], "text": text, "words": str((words.get(num) or {}).get("words") or "")}
            pt = points.get(x.get("pt")) if isinstance(x.get("pt"), str) else None
            if x.get("pt") in lost:
                one["pt"], one["at"] = "points", vault_points.lost_at()
            elif pt is not None:
                one["pt"] = "kept" if vault_points.copy_of(kit, pt) is not None else "points"
                where_ = vault_points.at(kit, pt)
                if where_:
                    one["at"] = where_
            elif is_v and not own:
                at_ = for_page(member_at(kit, x))
                if at_:
                    one["at"] = at_
            photo_list.append(one)
        seen[g["kit"]] = {"kit": g["kit"], "group": g["group"], "name": name, "date": g["date"], "photos": len(g["rows"]),
                          "clips": 0, "thumb": g["rows"][0]["n"] if g["rows"] else None}
        if photos:
            seen[g["kit"]]["tagged"] = tagged
    homes = [(OWN if is_v else kit.name, "added" if is_v else "kit", kit, "" if is_v else posts.shown_name(rec, kit.name), "")]
    clips_out = (_state(kit)["out"].get("clips") or {}) if is_v else {}
    if is_v:
        homes += [(m["folder"], "kit", m["path"], m["name"], m["date"]) for m in members(kit)]
    for folder, group, path, name, day in homes if want_clips else ():
        try:
            got = _clips_of(path)
        except (Exception, SystemExit):
            got = []
        gone = clips_out if is_v else {}
        kept = [c for c in got if clip_out_key(folder, c["id"]) not in gone]
        if not kept and not (with_out and got):
            continue
        if folder not in seen:
            seen[folder] = {"kit": folder, "group": group, "name": name, "date": day, "photos": 0, "clips": 0, "thumb": None}
        seen[folder]["clips"] = len(kept)
        pointing = is_v and group == "kit" and points_at(path)
        ats = {}
        for c in got if with_out else kept:
            if pointing and c["video"] not in ats:
                ats[c["video"]] = for_page(_point_at(path, video_point(path, c["video"])))
            one = dict(c, kit=folder, text=" ".join(t for t in (c["label"] if c["named"] else "", name) if t))
            if clip_out_key(folder, c["id"]) in gone:
                one["out"] = True
            if ats.get(c["video"]):
                one["at"] = ats[c["video"]]
            clips.append(one)
    order = [g["kit"] for g in groups] + [h[0] for h in homes]
    for folder in order:
        if folder in seen and seen[folder] not in shoots:
            shoots.append(seen[folder])
    return {"vault": is_v, "shoots": shoots, "photos": photo_list, "clips": clips}


def find_in(kit, query, photos=True, clips=True):
    cat = catalog(kit)
    pw, cw = search_words(query), search_words(query, clips=True)
    return {"words": pw, "clip_words": cw,
            "photos": [p for p in cat["photos"] if found(pw, p["text"])] if photos else [],
            "clips": [c for c in cat["clips"] if found(cw, c["text"])] if clips else [],
            "shoots": {s["kit"]: s["name"] for s in cat["shoots"]}}


def _numbers(ns):
    ns, out, i = sorted(set(ns)), [], 0
    while i < len(ns):
        j = i
        while j + 1 < len(ns) and ns[j + 1] == ns[j] + 1:
            j += 1
        out.append(str(ns[i]) if j == i else f"{ns[i]} to {ns[j]}" if j > i + 1 else f"{ns[i]}, {ns[j]}")
        i = j + 1
    return ", ".join(out)


def _say_find(v, query, photos, clips):
    res = find_in(v, query, photos, clips)
    added = "Added to my vault"
    if photos:
        if not res["words"]:
            say("Photos: no word to search by (everyday words like \"me\" and \"the\" are ignored). Say what should be in the photo.")
        else:
            say(f"Photos matching \"{' '.join(res['words'])}\": {len(res['photos']):,} (the vault's own numbers).")
            by = {}
            for p in res["photos"]:
                by.setdefault(p["kit"], []).append(p["n"])
            for folder, ns in by.items():
                say(f"  {res['shoots'].get(folder) or folder or added}: {_numbers(ns)}")
            held = [p for p in res["photos"] if p.get("at")]
            if held:
                say(f"  Can't be used right now ({_numbers([p['n'] for p in held])}): {held[0]['at']['w']}")
            if not res["photos"]:
                say("  None. Photos are found by what this computer saw in them, by the Assistant's descriptions "
                    "(photo_words.py status shows which shoots have none), and by the shoot's name.")
    if clips:
        if not res["clip_words"]:
            say("Clips: no word to search by. Say what should be happening in the clip.")
        else:
            say(f"Clips matching \"{' '.join(res['clip_words'])}\": {len(res['clips']):,}.")
            for c in res["clips"]:
                say(f"  {c['id']} | {res['shoots'].get(c['kit']) or c['kit'] or added} | {c['label']} | {c['video']} "
                    f"{c['start']:g} to {c['end']:g} s" + (f" | can't be used right now: {c['at']['w']}" if c.get("at") else ""))
    return 0


def _mmss(t):
    t = max(0.0, float(t))
    return "%d:%02d" % (int(t // 60), int(round(t - int(t // 60) * 60)) % 60)


def _reel_for(v, words):
    import reel_page
    vid, why = reel_page.which_reel(v, words)
    if vid is None:
        return None, None, why
    vs, cur = reel_page.reel_names(v)
    name = next((x["name"] for x in vs if x["id"] == vid), reel_page.REEL_FIRST)
    line = ""
    if len(vs) > 1:
        line = (f"Your vault has {len(vs)} reels ({reel_page.reels_line(vs, cur)}). This is for \"{name}\""
                + (", the one open on the reel page." if vid == cur else ", not the one open on the reel page.")
                + " Name another with --reel \"<its name>\".")
    return vid, name, line


def _say_clips(v, reel_words):
    import reel_page
    vid, name, line = _reel_for(v, reel_words)
    if vid is None:
        say("STOP: " + line + " Nothing was changed.")
        return 2
    if line:
        say(line)
    saved = reel_page.as_reel(reel_page.load(v), vid).get("saved")
    saved = saved if isinstance(saved, dict) else {}
    note = " ".join(str(saved.get("vault_ask") or "").split())
    say("What they'd like you to find (their words, from the box on the reel page): " + (f"\"{note}\"" if note else "nothing typed. Ask them what the reel is about before choosing."))
    kind = reel_page.reel_kind(saved)
    most = reel_page.STYLE_MAX.get(reel_page.style_of(saved) if kind != "broll" else reel_page.BROLL_STYLE, reel_page.MAX_CLIPS)
    say("This reel is " + (reel_page.KIND_NAMES.get(kind) or "not started yet (no kind chosen on the page)") + f"; it plays up to {most} clip{'s' if most != 1 else ''}.")
    cat = catalog(v, photos=False)
    names = {s["kit"]: s["name"] for s in cat["shoots"]}
    have = set()
    for m in reel_page.moments_of(reel_page.as_reel(reel_page.load(v), vid)):
        f = m.get("from")
        have.add((f.get("kit"), f.get("id")) if isinstance(f, dict) else (OWN, m["id"]))
    if not cat["clips"]:
        say("No clips in the vault yet. A clip is made on a reel page: in a shoot's post kit (the footage look, or their own "
            "with Start here and End here), or in the vault from a video they added with + Add clips.")
        return 0
    named = [c for c in cat["clips"] if c["named"]]
    unnamed = [c for c in cat["clips"] if not c["named"]]
    say(f"{len(cat['clips'])} clip{'s' if len(cat['clips']) != 1 else ''} in the vault. Choose by these words only; never watch a video to choose.")
    say("shoot's folder:id | shoot | what it is | length")
    for c in named:
        say(f"  {c['kit']}:{c['id']} | {names.get(c['kit']) or 'Added to my vault'} | {c['label']} | {_mmss(c['end'] - c['start'])}"
            + ("   (in this reel already)" if (c["kit"], c["id"]) in have else "")
            + (f"   (can't be used right now: {c['at']['w']})" if c.get("at") else ""))
    if unnamed:
        say(f"Not named yet ({len(unnamed)}): these can only be told apart by their shoot. Offer to name them first.")
        by = {}
        for c in unnamed:
            by.setdefault(c["kit"], []).append(c)
        for folder, cs in by.items():
            who_ = names.get(folder) or "Added to my vault"
            say(f"  {who_}: " + ", ".join(f"{c['kit']}:{c['id']} ({_mmss(c['end'] - c['start'])})" for c in cs)
                + (f"   Offer: \"Name my clips for {who_}\"" if folder else "   Offer: \"Name my clips for My vault\""))
    say("To add your choices to this reel, in play order:")
    say(f"  python3 {Path(__file__).name} use-clips" + (f" --reel \"{name}\"" if line else "") + " --clips \"<shoot's folder>:<id>,<shoot's folder>:<id>\"")
    return 0


def _use_clips(v, reel_words, text):
    import reel_page
    vid, name, line = _reel_for(v, reel_words)
    if vid is None:
        say("STOP: " + line + " Nothing was changed.")
        return 2
    pairs = []
    for part in [p.strip() for p in str(text or "").split(",") if p.strip()]:
        folder, sep, cid = part.rpartition(":")
        if not sep or not cid.strip():
            say(f"STOP: \"{part}\" is not <shoot's folder>:<clip id> (as `vault.py clips` prints them). Nothing was changed.")
            return 2
        pairs.append((folder.strip(), cid.strip()))
    if not pairs:
        say("STOP: no clips named. --clips \"<shoot's folder>:<id>,...\" as `vault.py clips` prints them. Nothing was changed.")
        return 2
    if len(set(pairs)) != len(pairs):
        say("STOP: the same clip is named twice. Nothing was changed.")
        return 2
    code, res = reel_page.add_from(v, pairs, reel=vid)
    if code != 200 or not res.get("ok"):
        say("STOP: " + str(res.get("words") or "that could not be added.") + " Nothing was changed.")
        return 2
    n, had = len(res.get("added") or []), int(res.get("already") or 0)
    if line:
        say(line)
    say(f"Added {n} clip{'s' if n != 1 else ''} to {name!r}." if n else f"Nothing to add to {name!r}.")
    if had:
        say(f"{had} {'was' if had == 1 else 'were'} in that reel already and left as {'it is' if had == 1 else 'they are'}.")
    if n:
        say("They show under Your clips for this reel on the vault's reel page within a few seconds; the page is where "
            "they choose which ones play, and in what order.")
    return 0


def out(vault_kit):
    o = _state(vault_kit)["out"]
    return {w: dict(o.get(w) or {}) for w in WHATS}


def photo_out_key(row):
    if row.get("kit") == OWN and isinstance(row.get("pt"), str):
        return PT + row["pt"]
    if row.get("kit") == OWN:
        return _own_key(Path(row["file"]).name)
    return _key(row.get("kit"), row.get("src"))


def set_out(vault_kit, what, key, on=True):
    kit_mod = _kit()
    if what not in WHATS or not isinstance(key, str) or not 1 <= len(key) <= 600:
        raise Trouble("That isn't something the vault can take out. Nothing was changed.")
    hid = Path(vault_kit) / ".kit"
    with kit_mod._held(hid / "vault.lock", 30.0) as got:
        if got is False:
            raise Trouble("The vault's list is being made right now. Try again in a moment.")
        st, _recovered = _state_to_write(vault_kit)
        had = key in (st["out"].get(what) or {})
        if bool(on) == had:
            return False
        if on:
            st["out"].setdefault(what, {})[key] = datetime.now().isoformat(timespec="seconds")
        else:
            st["out"][what].pop(key, None)
        st["from"] = None
        _keep_prev(hid)
        _write_whole(hid / "vault.json", st)
        return True


CLIP_ID = re.compile(r"[mu][0-9]{1,4}-[0-9a-f]{6}")
OUT_WORDS = {
    "photo_out": "Taken out of your vault. The photo itself is still in its shoot, and nothing was deleted.",
    "clip_out": "Taken out of your vault. The clip itself is still in its shoot, and nothing was deleted.",
    "own_photo_out": "Taken out of your vault. The photo itself is still in your vault's Photos folder, and nothing was deleted.",
    "own_clip_out": "Taken out of your vault. The clip is still in the reel it was made in, and nothing was deleted.",
    "pointed_photo_out": "Taken out of your vault. The photo itself is still where it was, and nothing was deleted.",
    "back": "Back in your vault.",
    "already_out": "That was already taken out of your vault. Nothing changed.",
    "already_in": "That is already in your vault. Nothing changed.",
    "no_photo": "That photo isn't in your vault.",
    "no_clip": "That clip isn't in your vault.",
    "a_photo": "A photo",
    "added": "Added to my vault",
}


def clip_out_key(member, clip_id):
    return f"{member}:{clip_id}"


def _photo_key_of(vault_kit, n):
    return next((k for k, num in _state(vault_kit)["numbers"].items() if num == n), None)


def _list_reads(vault_kit):
    f = Path(vault_kit) / ".kit" / "vault.json"
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
        if isinstance(d, dict) and isinstance(d.get("numbers"), dict):
            return
    except (OSError, ValueError):
        pass
    relist(vault_kit, quick=True)


def in_or_out(vault_kit, what, ident, on):
    _list_reads(vault_kit)
    cur = out(vault_kit)
    if what == "photo":
        if type(ident) is not int or not 1 <= ident <= 999999:
            raise Trouble(OUT_WORDS["no_photo"])
        key = _photo_key_of(vault_kit, ident)
        if key is None:
            raise Trouble(OUT_WORDS["no_photo"])
        kind, own = "photos", _is_own(key)
    elif what == "clip":
        member, sep, cid = ident.rpartition(":") if isinstance(ident, str) else ("", "", "")
        if not sep or not CLIP_ID.fullmatch(cid) or len(ident) > 400:
            raise Trouble(OUT_WORDS["no_clip"])
        key, kind, own = clip_out_key(member, cid), "clips", member == OWN
        if key not in cur["clips"]:
            if not any(c["kit"] == member and c["id"] == cid for c in catalog(vault_kit, photos=False)["clips"]):
                raise Trouble(OUT_WORDS["no_clip"])
    else:
        raise Trouble("That isn't something the vault can take out. Nothing was changed.")
    is_out = key in cur[kind]
    if on:
        if not is_out:
            return {"changed": False, "words": OUT_WORDS["already_in"], "own": own}
        set_out(vault_kit, kind, key, on=False)
        if key.startswith(PT):
            import vault_points
            if vault_points.lost_ids(vault_kit, [{"pt": key[len(PT):]}]):
                return {"changed": True, "words": vault_points.OUR_WORDS["lost_one"], "own": own}
        return {"changed": True, "words": OUT_WORDS["back"], "own": own}
    if is_out:
        return {"changed": False, "words": OUT_WORDS["already_out"], "own": own}
    set_out(vault_kit, kind, key, on=True)
    if key.startswith(PT):
        return {"changed": True, "words": OUT_WORDS["pointed_photo_out"], "own": own}
    return {"changed": True, "words": OUT_WORDS[("own_" if own else "") + what + "_out"], "own": own}


def out_list(vault_kit):
    import photo_words
    vault_kit = Path(vault_kit)
    st = _state(vault_kit)
    names = {m["folder"]: m for m in members(vault_kit)}
    got = []
    words_of = {}
    for key, when in (st["out"].get("photos") or {}).items():
        n = st["numbers"].get(key)
        if n is None:
            continue
        if _is_own(key):
            member, num = OWN, str(n)
        else:
            member, _, num = key.rpartition("#")
        home = vault_kit if member == OWN else (names.get(member) or {}).get("path")
        if home is not None and member not in words_of:
            words_of[member] = photo_words.read(home)
        label = str(((words_of.get(member) or {}).get(num) or {}).get("words") or "")
        got.append({"what": "photo", "id": n, "kit": member, "shoot": (names.get(member) or {}).get("name") or member, "label": label, "when": str(when)})
    outs = st["out"].get("clips") or {}
    if outs:
        for c in catalog(vault_kit, photos=False, with_out=True)["clips"]:
            if c.get("out"):
                got.append({"what": "clip", "id": clip_out_key(c["kit"], c["id"]), "kit": c["kit"],
                            "shoot": (names.get(c["kit"]) or {}).get("name") or c["kit"], "label": c["label"],
                            "when": str(outs.get(clip_out_key(c["kit"], c["id"])) or "")})
    got.sort(key=lambda x: x["when"], reverse=True)
    return got


def _say_out(v, a, on):
    if a.photo is None and a.clip is None:
        if on:
            say("STOP: say which one: --photo <its vault number> or --clip \"<shoot's folder>:<id>\" (`vault.py out` with nothing after it lists what was taken out).")
            return 2
        _list_reads(v)
        lst = out_list(v)
        say(f"Taken out of the vault: {len(lst):,}." + ("" if lst else " Nothing has been taken out."))
        for x in lst:
            where = x["shoot"] or OUT_WORDS["added"]
            if x["what"] == "photo":
                say(f"  photo {x['id']} | {where}" + (f" | {x['label']}" if x["label"] else "") + f" | put back: vault.py back --photo {x['id']}")
            else:
                say(f"  clip {x['id']} | {where} | {x['label']} | put back: vault.py back --clip \"{x['id']}\"")
        return 0
    res = in_or_out(v, "photo" if a.photo is not None else "clip", a.photo if a.photo is not None else a.clip, on)
    say(res["words"])
    if res["changed"]:
        say("Only the vault's own list of what was taken out was written. No photo, video or post kit was touched; "
            + ("its number in the vault is the one it had." if on else "`vault.py back` puts it back, with the number it had."))
    return 0


def point(paths, vault_kit=None, progress=None):
    import vault_points
    return vault_points.point(paths, vault_kit, progress)


def use(vault_kit, numbers=(), ids=()):
    import vault_points
    numbers = list(numbers)
    held = members_held(vault_kit, numbers)
    if held:
        return {"ok": False, "copied": [], "shared": [], "stuck": held, "words": stuck_words([x["at"] for x in held])}
    try:
        return vault_points.use(vault_kit, numbers, ids)
    except Trouble as t:
        return {"ok": False, "copied": [], "stuck": [{"id": "", "n": None, "what": "", "state": "trouble", "words": str(t)}], "words": str(t)}


def members_held(vault_kit, numbers):
    want = {n for n in numbers if type(n) is int}
    if not want:
        return []
    import kit_points
    kit_points.forget_drives()
    out = []
    for x in _rows(Path(vault_kit) / ".kit" / "sheet.json"):
        if x["n"] in want:
            at = member_at(vault_kit, x, ask=True, strict=True)
            if at:
                out.append({"id": "", "n": x["n"], "what": "photo", "state": at["s"], "words": at["w"], "at": at})
    return out


def keep(vault_kit, number=None, pid=None):
    import vault_points
    try:
        return vault_points.keep(vault_kit, number, pid)
    except Trouble as t:
        return {"ok": False, "kept": False, "words": str(t)}


def _count_words(n, one, many):
    return f"{n:,} {one if n == 1 else many}"


def _say_shut(res):
    shut = list(res.get("shut") or [])
    for rel in shut[:20]:
        say(f"Couldn't be opened, so nothing in it was added: {rel or 'the folder itself'}")
    if len(shut) > 20:
        say(f"... and {len(shut) - 20} more folders that couldn't be opened.")


LOST_WORDS = ("LOST TRACK: {what} on the list ({ns}): the library no longer knows where to find the full files. Nothing was deleted or "
              "moved. Adding the same folder again brings them back with the same numbers; any video clips added in that same go "
              "need it too. They came from: {where}")


def _say_lost(v):
    import vault_points
    rows = _rows(Path(v) / ".kit" / "sheet.json")
    lost = vault_points.lost_ids(v, rows)
    gone = [x for x in rows if x.get("pt") in lost]
    if gone:
        folders = sorted({str(Path(x["file"]).parent) for x in gone})
        say(LOST_WORDS.format(what=_count_words(len(gone), "photo", "photos"), ns=_numbers([x["n"] for x in gone]),
                                     where=" | ".join(folders[:6]) + (f" | and {len(folders) - 6} more" if len(folders) > 6 else "")))


def _say_relist(res):
    say(_count_words(res["photos"], "photo", "photos") + " in the vault.")
    if res.get("recovered"):
        say("The vault's own record of its numbers was damaged or missing, so the numbers were put back from its list. "
            "The damaged file is kept beside it, and no photo was touched. If something was taken out of the vault just "
            "before, check `vault.py out`: the last one may need taking out again.")
    for old, new in sorted((res.get("renamed") or {}).items()):
        say(f"The post kit \"{old}\" is now called \"{new}\": its photos keep their vault numbers.")
    if res["same"]:
        say("The same photos as the last list, with the same numbers. Nothing was written.")
    else:
        for key, words in (("added", "New since the last list"), ("gone", "Gone since the last list"), ("back", "Back since the last list")):
            ns = res[key]
            if ns:
                say(f"{words}: {_count_words(len(ns), 'photo', 'photos')} (number{'s' if len(ns) != 1 else ''} "
                    + (f"{ns[0]} to {ns[-1]}" if len(ns) > 3 and ns == list(range(ns[0], ns[-1] + 1)) else ", ".join(map(str, ns)))
                    + "). Every other photo keeps its number.")
    if res["waiting"]:
        say("Not in yet (no numbered list of their own; kit.py sheet makes one, and so does opening the post kit): "
            + ", ".join(res["waiting"]) + ".")
    for s in res["sheets"]:
        say(f"Sheet: {s}")
    if res.get("sheet_trouble"):
        say(f"(could not draw the sheet: {res['sheet_trouble']})")


def main():
    this_computer.utf8_output()
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("show")
    sub.add_parser("ensure")
    rl = sub.add_parser("relist")
    rl.add_argument("--sheets", action="store_true", help="also draw the numbered contact sheets")
    rl.add_argument("--only", default=None, help="with --sheets: sheets of these vault numbers only (\"12, 15, 20 to 24\"), 48 to a sheet")
    sub.add_parser("members")
    ad = sub.add_parser("add", help="point at a folder's finished photos and videos where they are (nothing is copied)")
    ad.add_argument("folder")
    ad.add_argument("--copy", action="store_true", help="copy the folder's finished photos into the vault's own Photos folder now")
    po = sub.add_parser("point", help="point at these files where they are (nothing is copied)")
    po.add_argument("files", nargs="+")
    ke = sub.add_parser("keep", help="Keep a copy: a pointed item's full copy in the vault, now")
    kw = ke.add_mutually_exclusive_group(required=True)
    kw.add_argument("--photo", type=int, default=None, help="the photo's vault number")
    kw.add_argument("--video", default=None, help="the video's name, as `vault.py points` prints it")
    sub.add_parser("points", help="every pointed item and where it is right now")
    ad.add_argument("--job", action="store_true", help=argparse.SUPPRESS)
    fi = sub.add_parser("find", help="what matches these words in the vault (photos and clips)")
    fi.add_argument("words")
    only = fi.add_mutually_exclusive_group()
    only.add_argument("--photos", action="store_true", help="photos only")
    only.add_argument("--clips", action="store_true", help="clips only")
    cl = sub.add_parser("clips", help="every clip in the vault, and what they asked for (Find my clips in my vault)")
    cl.add_argument("--reel", default=None, help="which of the vault's reels (default: the one open on the reel page)")
    uc = sub.add_parser("use-clips", help="add the clips you chose to a vault reel")
    uc.add_argument("--reel", default=None)
    uc.add_argument("--clips", required=True, help="\"<shoot's folder>:<id>,...\" as `vault.py clips` prints them")
    for name, hlp in (("out", "take one photo or clip out of the vault (nothing is deleted); with nothing after it, list what was taken out"),
                      ("back", "put a photo or clip that was taken out back in the vault")):
        ob = sub.add_parser(name, help=hlp)
        which = ob.add_mutually_exclusive_group()
        which.add_argument("--photo", type=int, default=None, help="the photo's vault number")
        which.add_argument("--clip", default=None, help="\"<shoot's folder>:<id>\" as `vault.py clips` prints it")
    a = ap.parse_args()
    try:
        import fresh
        fresh.announce()
    except Exception:
        pass
    try:
        if a.cmd == "ensure":
            v, made = ensure()
            say(f"{'Made the vault' if made else 'The vault is already there'}: \"{v.name}\" in {posts.CONTENT_NAME}.")
            _say_relist(relist(v, quick=True))
            return 0
        if a.cmd in ("add", "point") and not getattr(a, "copy", False):
            import vault_points
            v, made = ensure()
            if made:
                say(f"Made the vault: \"{v.name}\" in {posts.CONTENT_NAME}.")
            job = getattr(a, "job", False)
            prog = None
            if job:
                _hold_job(v)
                _job_write(v, state="working", words=vault_points.OUR_WORDS["starting"], done=0, of=0, kind="point")

                def prog(done, of):
                    _job_write(v, state="working", words=vault_points.OUR_WORDS["working"].format(n=done, of=of) if of else vault_points.OUR_WORDS["starting"], done=done, of=of, kind="point")
            try:
                res = vault_points.point_folder(v, a.folder, prog) if a.cmd == "add" else vault_points.point(a.files, v, prog)
            except BaseException as e:
                if job:
                    _job_write(v, state="stopped", words=vault_points.OUR_WORDS["stopped"])
                if isinstance(e, Trouble):
                    raise
                say(f"STOP: adding stopped ({e.__class__.__name__}: {str(e)[:160]}). Nothing is lost and nothing was moved; "
                    "running the same command again finishes it.")
                return 2
            if job:
                _job_write(v, state="done", words=res["words"], copied=0)
            say(("" if res["ok"] or res.get("refused") else "STOP: ") + res["words"])
            for label, n in sorted(res["left"].items()):
                say(f"Left out: {n} {label}{'' if n == 1 else 's'}.")
            for name in res["unread"]:
                say(f"Could not be read, left out: {name}")
            _say_shut(res)
            away = list(res.get("not_here") or [])
            for name in away[:20]:
                say(f"Only in iCloud, not on this computer, not added: {name}")
            if len(away) > 20:
                say(f"... and {len(away) - 20} more that are only in iCloud.")
            if res["added"]:
                say("Nothing was copied or moved: the vault points at each file where it is, and keeps a small preview of its own. "
                    "A full copy is made only when one is used in a reel, a carousel or stories, or with `vault.py keep`.")
            if res.get("refused"):
                return 4
            return 0 if res["ok"] else 1
        if a.cmd == "add":
            v, made = ensure()
            if made:
                say(f"Made the vault: \"{v.name}\" in {posts.CONTENT_NAME}.")
            prog = None
            if a.job:
                _hold_job(v)
                _job_write(v, state="working", words=ADD_WORDS["starting"], done=0, of=0)

                def prog(done, of, _end):
                    _job_write(v, state="working", words=ADD_WORDS["working"].format(n=done, of=of) if of else ADD_WORDS["starting"], done=done, of=of)
            try:
                res = add_and_finish(v, a.folder, prog)
            except BaseException as e:
                if a.job:
                    _job_write(v, state="stopped", words=ADD_WORDS["stopped"])
                if isinstance(e, Trouble):
                    raise
                say(f"STOP: the copy stopped ({e.__class__.__name__}: {str(e)[:160]}). Nothing is lost and no original was "
                    "changed; running the same command again finishes it.")
                return 2
            if a.job:
                _job_write(v, state="done" if res["ok"] or res["refused"] else "stopped", words=res["words"], copied=res["copied"])
            say(("" if res["ok"] else "STOP: " if (res["held"] or res["problems"]) else "") + res["words"])
            for label, n in sorted(res["left"].items()):
                say(f"Left where it is, not copied: {n} {label}{'' if n == 1 else 's'}.")
            for name in res["problems"]:
                say(f"Not in the vault: {name}")
            _say_shut(res)
            for name in (res.get("not_here") or [])[:20]:
                say(f"Only in iCloud, not on this computer, not copied: {name}")
            if res["refused"] == "busy":
                return 2
            if res["refused"]:
                return 4
            return 0 if res["ok"] else 1
        v = find()
        if v is None and content() is None and _away_words():
            say("STOP: " + _away_words())
            return 2
        if v is None:
            say("NO VAULT: there is no vault yet. `vault.py ensure` makes it (an empty folder and its list; no photo is copied).")
            return 3 if a.cmd != "members" else 0
        if a.cmd == "show":
            mem = members(v)
            rows = _rows(v / ".kit" / "sheet.json")
            own = sum(1 for x in rows if x.get("kit") == OWN)
            say(f"The vault: \"{v.name}\" in {posts.CONTENT_NAME}.")
            say(f"{_count_words(len(mem), 'shoot', 'shoots')} in it, {_count_words(len(rows), 'photo', 'photos')} on its list"
                + (f" ({own} added to the vault itself)" if own else "") + ".")
            import vault_points
            pts = vault_points.load(v)
            if pts:
                kept = sum(1 for p in pts.values() if vault_points.copy_of(v, p) is not None)
                say(f"It points to {_count_words(len(pts), 'file', 'files')} where {'it is' if len(pts) == 1 else 'they are'}"
                    + (f"; a full copy of {kept} is kept in the vault" if kept else "") + ". `vault.py points` lists them.")
            _say_lost(v)
            ch = changed(v)
            if ch["changed"]:
                say("Its list is behind (photos were added or taken away since): `vault.py relist` brings it up to date.")
            return 0
        if a.cmd == "points":
            import vault_points
            return vault_points.say_points(v, say)
        if a.cmd == "keep":
            import vault_points
            pid = None
            if a.video is not None:
                pt = vault_points.video_by_name(v, a.video)
                if pt is None:
                    say("STOP: no video by that name is pointed at. `vault.py points` lists them. Nothing was changed.")
                    return 2
                pid = pt["id"]
            res = keep(v, a.photo, pid)
            say(("" if res["ok"] else "STOP: ") + res["words"])
            return 0 if res["ok"] else 1
        if a.cmd == "find":
            return _say_find(v, a.words, not a.clips, not a.photos)
        if a.cmd == "clips":
            return _say_clips(v, a.reel)
        if a.cmd == "use-clips":
            return _use_clips(v, a.reel, a.clips)
        if a.cmd in ("out", "back"):
            return _say_out(v, a, a.cmd == "back")
        if a.cmd == "members":
            for m in members(v):
                say(f"{m['folder']} | {m['name']} | {m['date'] or 'no date'} | "
                    + (_count_words(m["photos"], "photo", "photos") if m["listed"] else "no numbered list yet"))
            return 0
        if a.cmd == "relist":
            if a.only is not None:
                if not a.sheets:
                    say("STOP: --only goes with --sheets (sheets of a shortlist). Nothing was changed.")
                    return 2
                got = shortlist_sheets(v, parse_numbers(a.only))
                say(f"{_count_words(got['photos'], 'photo', 'photos')} in the vault; "
                    f"{_count_words(len(got['drawn']), 'photo', 'photos')} on this shortlist"
                    + (f", on {_count_words(len(got['sheets']), 'sheet', 'sheets')}" if got["sheets"] else "")
                    + ". Each photo is under its own vault number: pick by those numbers.")
                if got["unknown"]:
                    say("Not on the vault's list (left off the sheets): " + _numbers(got["unknown"]) + ".")
                for s in got["sheets"]:
                    say(f"Sheet: {s}")
                if not got["drawn"]:
                    say("STOP: none of those numbers is a photo in the vault. `vault.py find \"<words>\" --photos` prints the numbers.")
                    return 2
                return 0
            _say_relist(relist(v, quick=not a.sheets))
            _say_lost(v)
            return 0
    except Trouble as e:
        say(f"STOP: {e}")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
