#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""
import argparse
import errno
import hashlib
import json
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import studio_file
import clips
import this_computer
import record_file
this_computer.utf8_output()


def say(msg):
    try:
        print(msg, flush=True)
    except BrokenPipeError:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    except OSError as e:
        if not (this_computer.WINDOWS and e.errno == errno.EINVAL):
            raise
        sys.stdout = open(os.devnull, "w", encoding="utf-8")


def safe_folder(name):
    name = re.sub(r'[\\/:*?"<>|]+', " ", name).strip(" .")
    name = re.sub(r"\s+", " ", name)
    return this_computer.unreserved(name[:80].strip(" .") or "Untitled shoot")


def slug(name):
    s = re.sub(r"[^A-Za-z0-9]+", "-", name).strip("-")
    return s[:40] or "Shoot"


LITTLE_WORDS = {"the", "a", "an"}


def prefix_for(name):
    import unicodedata
    plain = "".join(c for c in unicodedata.normalize("NFKD", name) if not unicodedata.combining(c))
    words = [w for w in re.split(r"[^A-Za-z0-9]+", plain) if w]
    for w in words:
        if w.lower() not in LITTLE_WORDS:
            return w[:40]
    return (words[0][:40] if words else "Shoot")


CLASH_MARK = "-"


def name_key(name):
    import unicodedata
    return unicodedata.normalize("NFC", str(name)).casefold()


class Stems:

    def __init__(self):
        self.owner = {}

    def take(self, folder, stem, owner):
        folder = Path(folder).as_posix()
        k = 1
        while True:
            cand = stem if k == 1 else f"{stem}{CLASH_MARK}{k}"
            had = self.owner.setdefault((name_key(folder), name_key(cand)), owner)
            if had == owner:
                return cand, k > 1
            k += 1


def sha256_of(path, chunk=4 * 1024 * 1024):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


_SAID = set()


def load(studio, name, required=True):
    p = studio / name
    try:
        d, how = record_file.read(p, prev=(name == "manifest.json"), missing=None)
    except record_file.Unreadable as e:
        sys.exit("STOP: " + OUR_WORDS["busy_record" if isinstance(e, record_file.Busy) else "cant_read_record"].format(name=name))
    if how == "missing":
        if required:
            sys.exit(f"STOP: {p} is missing. Run the earlier steps first.")
        return None
    if how == "prev":
        from settle import list_covers
        if not list_covers(studio, d):
            sys.exit("STOP: " + OUR_WORDS["cant_read_record"].format(name=name))
    if how == "prev" and name not in _SAID:
        _SAID.add(name)
        say(OUR_WORDS["record_prev"])
    return forward_slashes(name, d)


def forward_slashes(name, d):
    if not this_computer.WINDOWS or not isinstance(d, dict):
        return d
    fix = lambda s: s.replace("\\", "/") if isinstance(s, str) else s
    if name == "manifest.json" and isinstance(d.get("files"), dict):
        d["files"] = {fix(k): v for k, v in d["files"].items()}
    elif name == "index.json":
        for p in d.get("photos", []):
            for k in ("file", "original"):
                if k in p:
                    p[k] = fix(p[k])
    elif name == "groups.json":
        for g in d.get("groups", []):
            g["files"] = [fix(f) for f in g.get("files", [])]
    elif name == "shoots.json":
        for s in d.get("shoots", []):
            if s.get("folder"):
                s["folder"] = fix(s["folder"])
    return d


def text_key(p):
    if this_computer.WINDOWS:
        return os.path.normcase(Path(p).as_posix())
    return Path(p).as_posix()


TOO_LONG = (f"a photo's new place would be longer than {this_computer.FILES_APP} can open (260 characters, counting the "
            "drive and every folder on the way). A shorter name for the shoot fixes it.")


def new_places(session, plan):
    aside = session / "_studio" / "from-the-card"
    photos = [session / m["to"] for m in plan["moves"] if not m.get("already")]
    kept = [aside / rel for rel in plan["untouched"]]
    tops = {Path(r).parts[0] for r in [m["from"] for m in plan["moves"]] + plan["untouched"] if len(Path(r).parts) > 1}
    for top in sorted(tops):
        for dirpath, _, names in os.walk(session / top):
            here = Path(dirpath)
            kept += [aside / here.relative_to(session) / n for n in names if this_computer.housekeeping_file(n)]
    return ([(f, False, False) for f in photos] + [(d, True, False) for d in sorted({f.parent for f in photos})]
            + [(f, False, True) for f in kept] + [(d, True, True) for d in sorted({f.parent for f in kept})])


def started_as(session, before):
    moves = [m for m in (before or {}).get("moves") or [] if m.get("from") and m.get("to")]
    if not any(not (session / m["from"]).exists() and (session / m["to"]).exists() for m in moves):
        return None
    if before.get("file_names") in ("camera", "shoot"):
        return before["file_names"] == "camera"
    for m in moves:
        if Path(m["from"]).suffix.lower() != ".xmp":
            return not re.match(r"^.+_\d{4}_" + re.escape(Path(m["from"]).name) + "$", Path(m["to"]).name)
    return None


OUR_WORDS = {
    "naming_back": ("A sort of this backup was cut off part way, and I can't read where it was putting the photos. "
                    "If the way shoot folders or photos are named was changed since then, put it back the way it was "
                    "and say go. Nothing was moved."),
    "as_planned": "  (finishing a sort that was cut off: its photos go into the folders that sort was already using)",
    "cant_read_record": ("One of this backup's own records ({name}) can't be read right now, so I haven't moved "
                         "anything. Every photo is still on your drive. Tell the Assistant."),
    "busy_record": ("One of this backup's own records ({name}) is in use right now, so I haven't moved anything. "
                    "Say go in a moment and I'll carry on."),
    "record_prev": "  (this backup's list of files was damaged; reading the copy of it saved just before)",
    "cant_read_log": ("I can't read my own note of where this backup's photos were being sorted, so I haven't moved "
                      "anything. Every photo is still on your drive. Tell the Assistant."),
    "log_prev": ("  (my newest note of this sort can't be read; the one saved just before it matches where the photos "
                 "are, so I'm carrying on from that one)"),
    "log_from_drive": ("  (my note of an earlier sort can't be read; every photo was found either where the card had it "
                       "or where it belongs, and each one already moved is read again in full)"),
    "cant_save_log": ("I couldn't save my note of where the photos are going, so I haven't moved anything. "
                      "Every photo is still on your drive. Say go and I'll try again."),
    "unlocked": ("  ({n} photo{s} {was} protected in the camera, and the copy on your drive carried that lock, so it "
                 "could not be moved. I took the lock off my {copies} only; the memory card is as it was.)"),
    "locked": ("I couldn't move {name}: my copy of it is locked (it was protected in the camera) and the drive won't "
               "let me unlock it. Nothing is lost: every photo is still on your drive. Tell the Assistant."),
    "cant_move": ("I couldn't move {name}: the drive wouldn't let me. Nothing is lost: every photo is still on your "
                  "drive. Check the drive can be written to, and say go."),
    "unknown_kind": ("{n} file{s} the Assistant doesn't know how to show ({kinds}) set aside in _studio/from-the-card, "
                     "copied and checked"),
    "left_where": "(no capture time, or not a photo or a clip)",
    "left_where_unknown": "(no capture time, not a photo or a clip, or a kind the Assistant doesn't know how to show)",
}

SEEN_ELSEWHERE = {".mts", ".m2ts", ".mpg", ".mpeg", ".wmv", ".mkv", ".webm", ".3gp", ".insv", ".360", ".braw", ".r3d",
                  ".crm", ".crw", ".insp", ".eip", ".cap", ".webp", ".avif", ".jxl"}


def undated_names(studio):
    return {this_computer.name_key(f) for f in (load(studio, "index.json", required=False) or {}).get("no_date") or []}


def unknown_kinds(files):
    kinds = SEEN_ELSEWHERE | set(clips.VIDEO) | set(getattr(this_computer, "MORE_RAW", ()))
    return [f for f in files if Path(f).suffix.lower() in kinds and not this_computer.housekeeping_file(Path(f).name)]


def as_planned_before(session, plan, before):
    if not before:
        return 0, None
    first = {}
    for m in before.get("moves") or []:
        if isinstance(m, dict) and m.get("from") and m.get("to"):
            first.setdefault(m["from"], m)
    if not first:
        return 0, "no_plan"
    if not any(not (session / m["from"]).exists() and (session / m["to"]).exists() for m in first.values()):
        return 0, None
    put = []
    for m in plan["moves"]:
        o = first.get(m["from"])
        if not o or o.get("shoot") != m["shoot"] or (o.get("sha256") and o["sha256"] != m["sha256"]):
            return 0, "differs"
        put.append(o["to"])
    if len({name_key(t) for t in put}) != len(put):
        return 0, "differs"
    changed = 0
    for m, to in zip(plan["moves"], put):
        if to == m["to"]:
            continue
        o = first[m["from"]]
        m["to"] = to
        if o.get("name"):
            m["name"] = o["name"]
        m.pop("same_name", None)
        if o.get("same_name"):
            m["same_name"] = True
        changed += 1
    return changed, None


def on_the_card(m):
    return m.get("listed") or m.get("from")


def make_plan(session, studio, as_started=None):
    manifest = load(studio, "manifest.json")
    index = load(studio, "index.json")
    groups = {g["id"]: g for g in load(studio, "groups.json")["groups"]}
    shoots = load(studio, "shoots.json")["shoots"]
    names = load(studio, "names.json", required=False) or {}

    files = manifest.get("files", {})
    not_ok = [k for k, v in files.items() if not v.get("dest", {}).get("ok")]
    if manifest.get("problems") or not_ok:
        sys.exit(f"STOP: the backup is not fully verified ({len(not_ok)} files unchecked, "
                 f"{len(manifest.get('problems') or [])} problems). Nothing sorted.")

    by_file = {p["file"]: p for p in index["photos"]}
    listed = clips.spelled_on_list(files)
    naming = studio_file.load().get("naming", {})
    keep_names = studio_file.camera_names(naming) if as_started is None else as_started
    already = sum(1 for p in index["photos"] if p.get("original"))
    moves, used_dest, stems, planned_from = [], set(), Stems(), set()
    for s in shoots:
        name = (names.get(s["id"]) or s.get("suggested") or s["id"]).strip()
        photos = sorted((by_file[f] for g in s["groups"] for f in groups[g]["files"]
                         if f in by_file and not by_file[f].get("original")),
                        key=lambda p: (p.get("taken") or "", p["file"]))
        if not photos:
            continue
        shoot_date = photos[0].get("taken") or groups[s["groups"][0]]["start"]
        folder = safe_folder(studio_file.render(naming, name, shoot_date)) if naming.get("folder_pattern") else safe_folder(name)
        prefix = prefix_for(name)
        stills, videos = [p for p in photos if not clips.is_clip(p)], [p for p in photos if clips.is_clip(p)]
        if stills and videos:
            placed = ([(Path(folder) / clips.PHOTOS_FOLDER, n, p) for n, p in enumerate(stills, 1)]
                      + [(Path(folder) / clips.VIDEOS_FOLDER, n, p) for n, p in enumerate(videos, 1)])
        else:
            placed = [(Path(folder), n, p) for n, p in enumerate(photos, 1)]
        for into, n, p in placed:
            src = Path(p["file"])
            clash = False
            if keep_names:
                stem, clash = stems.take(into, src.stem, src.with_suffix("").as_posix())
                namer = lambda f, stem=stem: stem + f.suffix
            else:
                namer = lambda f, n=n: f"{prefix}_{n:04d}_{f.name}"
            cands = [(src, into / namer(src))]
            for sc in (src.with_suffix(".xmp"), src.with_suffix(".XMP")):
                if listed(sc.as_posix()) and sc.as_posix() not in planned_from:
                    cands.append((sc, into / namer(sc)))
            for a, b in cands:
                key = name_key(b.as_posix()) if keep_names else text_key(b)
                if key in used_dest:
                    sys.exit(f"STOP: two files would land on {b}. Nothing sorted.")
                card_way = listed(a.as_posix())
                rec = files.get(card_way)
                if not rec or not rec.get("sha256"):
                    sys.exit(f"STOP: {a} has no verified record in the backup manifest. Nothing sorted.")
                used_dest.add(key)
                planned_from.add(a.as_posix())
                moves.append({"from": a.as_posix(), "to": b.as_posix(), "shoot": s["id"], "name": name,
                              "sha256": rec["sha256"], "size": rec.get("size"), **({"same_name": True} if clash else {}),
                              **({"listed": card_way} if card_way != a.as_posix() else {})})
    planned = {m["from"] for m in moves}
    planned_listed = planned | {listed(f) for f in planned}
    untouched = [k for k in files if k not in planned_listed and (session / k).exists()]
    return {"session": manifest.get("session"), "planned": datetime.now().isoformat(timespec="seconds"),
            "moves": moves, "already_sorted": already, "untouched": untouched,
            "file_names": "camera" if keep_names else "shoot"}


def check_plan(session, plan):
    problems = []
    seen = set()
    for m in plan["moves"]:
        if m["from"] in seen:
            problems.append(f"planned twice, so nothing moves: {m['from']}")
            continue
        seen.add(m["from"])
        src, dst = session / m["from"], session / m["to"]
        if not src.exists():
            if dst.exists() and m["size"] is not None and dst.stat().st_size == m["size"]:
                m["already"] = True
                continue
            problems.append(f"missing: {m['from']}")
            continue
        if m["size"] is not None and src.stat().st_size != m["size"]:
            problems.append(f"size changed since the backup: {m['from']}")
        if dst.exists():
            problems.append(f"already exists, would not overwrite: {m['to']}")
    long = [str(p) for p, folder, own in new_places(session, plan)
            if (this_computer.records_path_too_long if own else this_computer.path_too_long)(p, folder=folder)]
    if long:
        problems.insert(0, TOO_LONG)
        problems += [f"too long: {p}" for p in long[:5]]
    return problems


def stopped(log, log_path, e, phase):
    log["problems"].append(f"stopped part way while {phase}: another program had {Path(e.src).name} open")
    log["stopped"] = {"when": datetime.now().isoformat(timespec="seconds"), "while": phase, "file": e.src, "detail": str(e)}
    put_log(log_path, log)
    what = "take down the empty folder" if e.src == e.dst else "move"
    say(f"\nStopped part way ({log['done']} of {len(log['moves'])} files moved): the {this_computer.COMPUTER} "
        f"would not {what} {Path(e.src).name} ({e.cause}). Every move so far is in _studio/sort-log.json.")
    say(e.words)
    sys.exit(1)


def write_whole(path, obj):
    path = Path(path)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        tmp.write_text(json.dumps(obj, indent=1), encoding="utf-8")
        this_computer.replace(tmp, path)
    except BaseException:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise


def put_log(log_path, log, between_moves=False):
    if between_moves:
        return record_file.write_whole(log_path, log, sync=False, patient=False)
    return record_file.write_whole(log_path, log, prev=True)


def log_agrees(session, studio, log):
    moves = log.get("moves") if isinstance(log, dict) else None
    if not isinstance(moves, list):
        return False
    made = {}
    for m in moves:
        if not isinstance(m, dict) or not m.get("from") or not m.get("to"):
            return False
        try:
            a, b = (session / m["from"]).exists(), (session / m["to"]).exists()
        except OSError:
            return False
        if a == b:
            return False
        made.setdefault(on_the_card(m), m["to"])
    try:
        photos = record_file.read(studio / "index.json", prev=False)[0] or {}
    except record_file.Unreadable:
        return False
    return all(made.get(p["original"]) == p.get("file") for p in photos.get("photos") or [] if p.get("original"))


def earlier_log(session, studio):
    log_path = studio / "sort-log.json"
    state, log = record_file.look(log_path)
    if state == "ok":
        return log, "ok"
    if state == "busy":
        say(OUR_WORDS["busy_record"].format(name=log_path.name))
        sys.exit(2)
    pstate, prev = record_file.look(record_file.prev_path(log_path), wait=0.3)
    if state == "missing" and pstate != "ok":
        return {}, "none"
    if pstate == "ok" and log_agrees(session, studio, prev):
        say(OUR_WORDS["log_prev"])
        return prev, "prev"
    if state == "missing":
        return {}, "none"
    index = load(studio, "index.json", required=False) or {}
    if any(p.get("original") for p in index.get("photos") or []):
        moves = moves_from_index(session, studio, index)
        if not moves:
            say(OUR_WORDS["cant_read_log"])
            sys.exit(2)
        return {"moves": moves}, "drive"
    return {}, "drive"


def moves_from_index(session, studio, index):
    files = load(studio, "manifest.json").get("files", {})
    on_list = clips.spelled_on_list(files)
    shoots = {}
    of_group = {g["id"]: g for g in (load(studio, "groups.json").get("groups") or [])}
    for s in load(studio, "shoots.json").get("shoots") or []:
        for g in s.get("groups") or []:
            for f in (of_group.get(g) or {}).get("files") or []:
                shoots[f] = s
    out, sidecars = [], {}

    def one(frm, to, s):
        rec = files.get(on_list(frm)) or {}
        a, b = session / frm, session / to
        if not rec.get("sha256") or a.exists() or not b.is_file():
            return None
        st = os.stat(b)
        if sha256_of(b) != rec["sha256"]:
            return None
        return {"from": frm, "to": to, "shoot": s.get("id"), "name": s.get("name") or s.get("suggested") or s.get("id"),
                "sha256": rec["sha256"], "size": rec.get("size"), "moved": True, "ident": [st.st_ino, st.st_size, st.st_mtime_ns]}

    try:
        for p in index.get("photos") or []:
            frm, to = p.get("original"), p["file"]
            if not frm:
                continue
            s = shoots.get(to) or shoots.get(frm) or {}
            m = one(frm, to, s)
            if m is None:
                return None
            out.append(m)
            for ext in (".xmp", ".XMP"):
                sc = Path(frm).with_suffix(ext).as_posix()
                if sc in files:
                    beside = sidecars.setdefault(sc, None) or one(sc, Path(to).with_suffix(ext).as_posix(), s)
                    sidecars[sc] = beside
    except OSError:
        return None
    if any(m is None and not (session / sc).exists() for sc, m in sidecars.items()):
        return None
    return out + [m for m in sidecars.values() if m]


def move(src, dst):
    try:
        this_computer.rename(src, dst)
        return False
    except (this_computer.HeldOpen, FileExistsError):
        raise
    except PermissionError:
        if not this_computer.clear_lock_mark(src):
            raise
    this_computer.rename(src, dst)
    return True


def cant_move(log, log_path, src, e, phase):
    locked = this_computer.locked_mark(src)
    log["problems"].append(f"stopped part way while {phase}: {Path(src).name} could not be moved "
                           f"({'the copy is locked' if locked else e.__class__.__name__})")
    log["stopped"] = {"when": datetime.now().isoformat(timespec="seconds"), "while": phase, "file": str(src), "detail": str(e)}
    try:
        put_log(log_path, log)
    except OSError:
        pass
    say(f"\nStopped part way ({log['done']} of {len(log['moves'])} files moved). Every move so far is in _studio/sort-log.json.")
    say(OUR_WORDS["locked" if locked else "cant_move"].format(name=Path(src).name))
    sys.exit(1)


def _stop_for_tests(where):
    spec = os.environ.get("STUDIO_SORT_STOP_FOR_TESTS") or ""
    at, _, marker = spec.partition("|")
    if at == where and marker and not os.path.exists(marker):
        Path(marker).write_text("stopped here once", encoding="utf-8")
        os._exit(9)


def carried_over(session, studio, plan, log_path, before=None):
    if before is None:
        state, before = record_file.look(log_path)
        if state != "ok":
            return []
    moves = before.get("moves") or []
    if before.get("finished") and not before.get("problems") and before.get("verified", 0) >= len(moves):
        return []
    index = load(studio, "index.json")
    now = {p.get("original"): p["file"] for p in index["photos"] if p.get("original")}
    stems = {Path(o).with_suffix("").as_posix() for o in now}
    planned = {m["from"] for m in plan["moves"]}
    out = []
    for m in moves:
        frm, to = m.get("from"), m.get("to")
        if not frm or not to or frm in planned:
            continue
        sidecar = Path(frm).suffix.lower() == ".xmp" and Path(on_the_card(m)).with_suffix("").as_posix() in stems
        if now.get(on_the_card(m)) == to or sidecar:
            out.append(dict(m, already=True))
    return out


def earlier_stop(log_path):
    state, old = record_file.look(log_path)
    if state != "ok":
        return {}
    return {} if old.get("finished") else old


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("session")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-verify", action="store_true", help="skip the check after moving (not recommended)")
    ap.add_argument("--deep", action="store_true", help="re-read and hash every moved file instead of the identity check")
    a = ap.parse_args()
    session = Path(a.session).expanduser().resolve()
    studio = session / "_studio"

    studio_file.load()
    if studio_file.cant_read():
        say(studio_file.CANT_READ)
        sys.exit(2)
    whole_log, log_how = earlier_log(session, studio)
    cut_off = {} if whole_log.get("finished") else whole_log
    as_started = started_as(session, cut_off)
    plan = make_plan(session, studio, as_started)
    if as_started is not None and as_started != studio_file.camera_names(studio_file.load().get("naming", {})):
        say("  (finishing a sort that was cut off: its photos keep the kind of name that sort was already giving them, "
            + ("the camera's own" if as_started else "the shoot's name with the camera's inside") + ")")
    put_back, no_plan = as_planned_before(session, plan, cut_off)
    if put_back:
        say(OUR_WORDS["as_planned"])
    carried = carried_over(session, studio, plan, studio / "sort-log.json", before=whole_log) if whole_log else []
    if carried:
        plan["moves"] = carried + plan["moves"]
        plan["already_sorted"] = max(0, plan["already_sorted"] - len(carried))
        say(f"  (finishing a sort that was cut off: {len(carried)} files it moved are checked again)")
    problems = check_plan(session, plan)
    by_shoot = {}
    for m in plan["moves"]:
        where = Path(m["to"]).parent.as_posix()
        by_shoot.setdefault(where, 0)
        by_shoot[where] += 1
    say(f"Plan for {plan['session']}:")
    if plan["already_sorted"]:
        say(f"  already sorted on an earlier run, left alone: {plan['already_sorted']} files")
    for where, n in by_shoot.items():
        say(f"  {where}/   {n} files")
    no_date = undated_names(studio)
    odd = unknown_kinds(f for f in plan["untouched"] if this_computer.name_key(f) not in no_date)
    say(f"  left where they are: {len(plan['untouched'])} {OUR_WORDS['left_where_unknown' if odd else 'left_where']}")
    first = next((m for m in plan["moves"] if not m.get("already")), None)
    if first:
        say(f"  e.g. {first['from']}  ->  {first['to']}")
    twins = [m for m in plan["moves"] if m.get("same_name") and Path(m["from"]).suffix.lower() != ".xmp"]
    if twins:
        say(f"  {len(twins)} photo{'s' if len(twins) != 1 else ''} had the same camera name as another photo of the same shoot: "
            f"{'each keeps' if len(twins) != 1 else 'it keeps'} its name with {CLASH_MARK}2 at the end (e.g. {Path(twins[0]['to']).name}); nothing was written over")
    if problems:
        say("\nSTOP, nothing moved:")
        for p in problems[:20]:
            say(f"  - {p}")
        if no_plan and any(p.startswith("missing: ") for p in problems):
            say(OUR_WORDS["naming_back"])
        elif log_how == "drive":
            say(OUR_WORDS["cant_read_log"])
            if any(p.startswith("missing: ") for p in problems):
                say(OUR_WORDS["naming_back"])
        sys.exit(2)
    if log_how == "drive" and any(m.get("already") for m in plan["moves"]):
        say(OUR_WORDS["log_from_drive"])
    if a.dry_run:
        (studio / "sort-plan.json").write_text(json.dumps(plan, indent=1), encoding="utf-8")
        say(f"\nDry run. The plan is in {studio / 'sort-plan.json'}. Nothing moved.")
        return

    log_path = studio / "sort-log.json"
    before = cut_off
    proved = {(m["from"], m["to"], m.get("sha256")): m["ident"] for m in before.get("moves", [])
              if m.get("moved") and m.get("ident") and m.get("sha256")}
    for m in plan["moves"]:
        if m.get("already") and (m["from"], m["to"], m["sha256"]) in proved:
            m["ident"] = proved[(m["from"], m["to"], m["sha256"])]
    log = {"session": plan["session"], "started": datetime.now().isoformat(timespec="seconds"),
           "moves": plan["moves"], "done": 0, "verified": 0, "problems": [], "file_names": plan["file_names"]}
    if before.get("stopped"):
        log["stopped_before"] = before["stopped"]
    try:
        put_log(log_path, log)
    except OSError:
        say("\nSTOP, nothing moved:")
        say(OUR_WORDS["cant_save_log"])
        sys.exit(2)

    t0 = time.time()
    unlocked = 0
    try:
        for m in plan["moves"]:
            if m.get("already"):
                log["done"] += 1
                continue
            src, dst = session / m["from"], session / m["to"]
            dst.parent.mkdir(parents=True, exist_ok=True)
            if os.stat(src).st_dev != os.stat(dst.parent).st_dev:
                log["problems"].append(f"{m['from']}: destination is on a different drive; refusing to copy-and-delete")
                break
            if dst.exists():
                log["problems"].append(f"{m['to']} appeared since the plan was checked; not overwritten")
                break
            st = os.stat(src)
            m["ident"] = [st.st_ino, st.st_size, st.st_mtime_ns]
            try:
                if move(src, dst):
                    m["was_locked"] = True
                    unlocked += 1
            except FileExistsError:
                log["problems"].append(f"{m['to']} appeared since the plan was checked; not overwritten")
                break
            except this_computer.HeldOpen:
                raise
            except OSError as e:
                cant_move(log, log_path, src, e, "moving the photos")
            m["moved"] = True
            log["done"] += 1
            if log["done"] == 3:
                _stop_for_tests("after-three-moves")
            if log["done"] % 200 == 0:
                put_log(log_path, log, between_moves=True)
                say(f"  {log['done']} of {len(plan['moves'])} moved")
    except this_computer.HeldOpen as e:
        stopped(log, log_path, e, "moving the photos")
    if unlocked:
        log["unlocked"] = unlocked
    put_log(log_path, log)
    say(f"{log['done']} files moved in {time.time() - t0:.0f} s")
    if unlocked:
        say(OUR_WORDS["unlocked"].format(n=unlocked, s="" if unlocked == 1 else "s", was="was" if unlocked == 1 else "were",
                                         copies="copy" if unlocked == 1 else "copies"))

    aside = []
    if not log["problems"]:
        if before or log_how == "drive":
            planned = {m["from"] for m in plan["moves"]}
            aside = [e for e in before.get("set_aside", []) if (session / e["to"]).exists()]
            done = {e["from"] for e in aside}
            for rel in sorted(load(studio, "manifest.json").get("files", {})):
                if rel in planned or rel in done or rel in plan["untouched"]:
                    continue
                if not (session / rel).exists() and (studio / "from-the-card" / rel).exists():
                    aside.append({"from": rel, "to": (studio / "from-the-card" / rel).relative_to(session).as_posix()})
        from settle import rmdir_any_spelling
        try:
            for rel in plan["untouched"]:
                src, dst = session / rel, studio / "from-the-card" / rel
                if not src.exists() or dst.exists():
                    continue
                dst.parent.mkdir(parents=True, exist_ok=True)
                try:
                    move(src, dst)
                except this_computer.HeldOpen:
                    raise
                except OSError as e:
                    log["set_aside"] = aside
                    cant_move(log, log_path, src, e, "setting aside what is not a photo")
                aside.append({"from": rel, "to": dst.relative_to(session).as_posix()})
            for d in sorted((p for p in session.rglob("*") if p.is_dir() and "_studio" not in p.parts), key=lambda p: -len(p.parts)):
                entries = list(d.iterdir())
                if entries and all(x.is_file() and this_computer.housekeeping_file(x.name) for x in entries):
                    for x in entries:
                        rel = x.relative_to(session)
                        dst = studio / "from-the-card" / rel
                        if not dst.exists():
                            dst.parent.mkdir(parents=True, exist_ok=True)
                            move(x, dst)
                            aside.append({"from": rel.as_posix(), "to": dst.relative_to(session).as_posix()})
                try:
                    rmdir_any_spelling(d)
                except this_computer.HeldOpen:
                    raise
                except OSError:
                    pass
        except this_computer.HeldOpen as e:
            log["set_aside"] = aside
            stopped(log, log_path, e, "setting aside what is not a photo")
        log["set_aside"] = aside
        no_date = undated_names(studio)
        undated = [e for e in aside if this_computer.name_key(e["from"]) in no_date]
        log["set_aside_undated"] = [e["from"] for e in undated]
        odd = unknown_kinds(e["from"] for e in aside if this_computer.name_key(e["from"]) not in no_date)
        other = len(aside) - len(undated) - len(odd)
        if undated:
            say(f"{len(undated)} photo{'s' if len(undated) != 1 else ''} or video clip{'s' if len(undated) != 1 else ''} with no date "
                f"could not be sorted into a shoot: set aside, copied and checked, in _studio/from-the-card")
        if odd:
            say(OUR_WORDS["unknown_kind"].format(n=len(odd), s="" if len(odd) == 1 else "s",
                                                 kinds=", ".join(sorted({Path(f).suffix.lower().lstrip(".") for f in odd}))))
        if other:
            say(f"{other} file{'s that are not photos' if other != 1 else ' that is not a photo'} set aside in _studio/from-the-card")

    if not a.no_verify and not log["problems"]:
        say("Checking every moved file is the same file it was..." if not a.deep else "Reading every moved file again against the backup's hashes...")
        t1 = time.time()
        hashed = 0
        for m in plan["moves"]:
            dst = session / m["to"]
            if not dst.exists():
                log["problems"].append(f"after the move, {m['to']} is not there")
                continue
            same = False
            if not a.deep and m.get("ident") and m["ident"][0]:
                st = os.stat(dst)
                same = [st.st_ino, st.st_size, st.st_mtime_ns] == m["ident"] and (m["size"] is None or st.st_size == m["size"])
            if not same:
                if not m["sha256"]:
                    log["problems"].append(f"no hash to check against: {m['to']}")
                    continue
                if sha256_of(dst) != m["sha256"]:
                    log["problems"].append(f"hash mismatch after the move: {m['to']}")
                    continue
                hashed += 1
            log["verified"] += 1
            if log["verified"] % 500 == 0:
                say(f"  {log['verified']} of {len(plan['moves'])} checked")
        log["hashed_in_full"] = hashed
        say(f"{log['verified']} of {len(plan['moves'])} checked in {time.time() - t1:.0f} s"
            + (f" ({hashed} read in full)" if hashed else ""))
        put_log(log_path, log)

    if any(not (m.get("moved") or m.get("already")) for m in plan["moves"]):
        log["finished"] = datetime.now().isoformat(timespec="seconds")
        log["records_left_as_they_were"] = True
        put_log(log_path, log)
        say("\nPROBLEMS (nothing deleted, nothing overwritten, every move is in sort-log.json):")
        for p in log["problems"][:20]:
            say(f"  - {p}")
        sys.exit(1)
    new_path = {m["from"]: m["to"] for m in plan["moves"]}
    card_way = {m["from"]: on_the_card(m) for m in plan["moves"]}
    index = load(studio, "index.json")
    for p in index["photos"]:
        if p["file"] in new_path:
            p["original"] = card_way[p["file"]]
            p["file"] = new_path[p["file"]]
    write_whole(studio / "index.json", index)
    _stop_for_tests("after-index")
    g = load(studio, "groups.json")
    for grp in g["groups"]:
        grp["files"] = [new_path.get(f, f) for f in grp["files"]]
    write_whole(studio / "groups.json", g)
    sh = load(studio, "shoots.json")
    for s in sh["shoots"]:
        fs = [m for m in plan["moves"] if m["shoot"] == s["id"]]
        if fs:
            s["name"] = fs[0]["name"]
            s["folder"] = Path(fs[0]["to"]).parts[0]
    write_whole(studio / "shoots.json", sh)

    log["finished"] = datetime.now().isoformat(timespec="seconds")
    put_log(log_path, log)
    if log["problems"]:
        say("\nPROBLEMS (nothing deleted, every move is in sort-log.json):")
        for p in log["problems"][:20]:
            say(f"  - {p}")
        sys.exit(1)
    say("Sorted. Every move is in _studio/sort-log.json.")


if __name__ == "__main__":
    try:
        main()
    except OSError as err:
        from settle import drive_said_no
        line = drive_said_no(err)
        if not line:
            raise
        say(line)
        sys.exit(1)
