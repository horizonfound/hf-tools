#!/usr/bin/env python3
"""The sorter: arrange the verified copy on their drive into one folder per
shoot. Since version 12 (Nicole, v35) every photo keeps the name the camera gave
it; a photographer who asked for shoot names in the chat still gets each photo
named for the shoot with its original filename kept inside the new one, in
shooting order. Two photos of one shoot that carry the same camera name (two
cameras, a counter that went round) never land on one name: the later one gets
"-2" before its ending (IMG_0001-2.CR2), and the log says so. Rule 1 in code:

  - the card is never changed; this only ever works on the copy
  - it refuses to run unless backup.py verified every file and saw no problems
  - nothing is deleted or overwritten: a destination that already exists stops it
  - files are renamed on the same drive (no data is copied), then every moved
    file is read again and checked against the hash backup.py recorded
  - every move is written to _studio/sort-log.json first, so anything can be
    traced back and the run can pick up where it left off

    python3 sort.py "<session folder>" --dry-run      show the plan, touch nothing
    python3 sort.py "<session folder>"                do it, then re-verify

Names come from _studio/names.json (what they said) or the suggested name in
_studio/shoots.json (date-based) when they left one blank. A photo's sidecar
(.xmp) travels with it. Files with no capture time stay where they are.

A shoot with photos and video clips gets two folders inside its own, Photos and
Videos, each numbered from 0001 in shooting order (Dustin, Nov 11). A shoot of
only photos, or only clips, stays one flat folder, as before.
"""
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
import studio_file  # noqa: E402
import clips  # noqa: E402  (which files are video, and the Photos and Videos folders)
import this_computer  # noqa: E402  (the Mac way and the PC way of everything, in one place)
this_computer.utf8_output()


def say(msg):
    """Print, but never let a closed pipe (someone ran us through `head`) stop the work on their files."""
    try:
        print(msg, flush=True)
    except BrokenPipeError:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    except OSError as e:
        # A PC only (as kit.py's say): Windows reports a reader that has gone away as "invalid argument" (EINVAL),
        # not as a broken pipe. A Mac raises anything else, as before. unproven on a real PC
        if not (this_computer.WINDOWS and e.errno == errno.EINVAL):
            raise
        sys.stdout = open(os.devnull, "w", encoding="utf-8")


def safe_folder(name):
    """A folder name macOS, Windows and cloud drives all accept. The same on both computers on purpose, so a
    drive can move between them (readiness row B5): the cut at 80 never leaves a space or a dot at the end
    (a PC drops it, and the folder could not be found again), and a name Windows keeps for itself gets an
    underscore ("Con" -> "Con_", "Nul. Family" -> "Nul_. Family"). Every other name is exactly as before."""
    name = re.sub(r'[\\/:*?"<>|]+', " ", name).strip(" .")
    name = re.sub(r"\s+", " ", name)
    return this_computer.unreserved(name[:80].strip(" .") or "Untitled shoot")


def slug(name):
    """A name with only letters, numbers and dashes: Lani swim shoot -> Lani-swim-shoot."""
    s = re.sub(r"[^A-Za-z0-9]+", "-", name).strip("-")
    return s[:40] or "Shoot"


LITTLE_WORDS = {"the", "a", "an"}


def prefix_for(name):
    """What goes in front of every photo's name: the first word of the shoot's name, so a long name never makes
    a long file name (Nicole, Nov 23: "The Johnson Family" -> Johnson_0001_IMG_4471.jpg). A leading The, A or An
    is passed over; a name that is only such a word keeps it. Accents are folded to plain letters (Côte -> Cote), since
    a file name with an accent is spelled two ways by two kinds of drive."""
    import unicodedata
    plain = "".join(c for c in unicodedata.normalize("NFKD", name) if not unicodedata.combining(c))   # Zoë -> Zoe
    words = [w for w in re.split(r"[^A-Za-z0-9]+", plain) if w]
    for w in words:
        if w.lower() not in LITTLE_WORDS:
            return w[:40]
    return (words[0][:40] if words else "Shoot")


CLASH_MARK = "-"     # IMG_0001.CR2 and another camera's IMG_0001.CR2 in one shoot: the later one is IMG_0001-2.CR2


def name_key(name):
    """A name as a drive that ignores capital letters, and spells an accent either way, would compare it."""
    import unicodedata
    return unicodedata.normalize("NFC", str(name)).casefold()


class Stems:
    """Who has which name in each folder of a plan, for photos that keep the camera's own names. A photo, the
    other kind of the same frame (its JPEG beside its RAW) and its sidecar share one stem and are one owner: they
    keep the same stem together. A different photo that would take a stem that is owned gets the next free one:
    IMG_0001, IMG_0001-2, IMG_0001-3. Nothing is looked up on the drive here; the plan is checked against the
    drive afterwards (check_plan), as ever."""

    def __init__(self):
        self.owner = {}

    def take(self, folder, stem, owner):
        """The stem this owner gets in this folder, and whether it had to change."""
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


def load(studio, name, required=True):
    p = studio / name
    if not p.exists():
        if required:
            sys.exit(f"STOP: {p} is missing. Run the earlier steps first.")
        return None
    return forward_slashes(name, json.loads(p.read_text(encoding="utf-8")))


def forward_slashes(name, d):
    """Every record spells a photo's place with forward slashes, on a Mac and on a PC, so a drive can move
    between them. On a PC an older record might say DCIM\\100CANON\\IMG_1.CR3; it is read the same way and
    written back the new way. Never on a Mac, where a backslash is an ordinary letter in a file name."""
    if not this_computer.WINDOWS or not isinstance(d, dict):
        return d
    # unproven on a real PC (no record with backslashes has ever been written: nothing ran on a PC before)
    fix = lambda s: s.replace("\\", "/") if isinstance(s, str) else s  # noqa: E731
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
    """A path as text for "would two files land in the same place": on a PC, where the drive ignores upper and
    lower case, IMG_1.JPG and img_1.jpg are one place; on a Mac the text itself, as before."""
    if this_computer.WINDOWS:  # unproven on a real PC
        return os.path.normcase(Path(p).as_posix())
    return Path(p).as_posix()


TOO_LONG = (f"a photo's new place would be longer than {this_computer.FILES_APP} can open (260 characters, counting the "
            "drive and every folder on the way). A shorter name for the shoot fixes it.")


def new_places(session, plan):
    """Every file and folder the sort would make, as (path, is a folder, is the Assistant's own): each photo's
    new place and its folder (theirs), and where whatever is left (camera housekeeping, undated files, the
    computer's own notes) is set aside in the hidden records (the Assistant's own)."""
    aside = session / "_studio" / "from-the-card"
    photos = [session / m["to"] for m in plan["moves"] if not m.get("already")]
    kept = [aside / rel for rel in plan["untouched"]]
    # the card's own folders (DCIM...), where the computer's notes are set aside once the photos have gone
    tops = {Path(r).parts[0] for r in [m["from"] for m in plan["moves"]] + plan["untouched"] if len(Path(r).parts) > 1}
    for top in sorted(tops):
        for dirpath, _, names in os.walk(session / top):
            here = Path(dirpath)
            kept += [aside / here.relative_to(session) / n for n in names if this_computer.housekeeping_file(n)]
    return ([(f, False, False) for f in photos] + [(d, True, False) for d in sorted({f.parent for f in photos})]
            + [(f, False, True) for f in kept] + [(d, True, True) for d in sorted({f.parent for f in kept})])


def started_as(session, before):
    """How an earlier sort that never finished was naming this backup's photos, when it had already moved some:
    True for the camera's own names, False for shoot names, None when there is nothing to carry on (no such
    log, or not one file moved). A sort is finished the way it was started: the Studio File may say something
    else by now (the one-time switch to camera names, or `set --file-names`), and a plan made from today's
    setting would look for the moved photos under names they were never given, call them missing, and stop for
    good with the backup never sorted (review of Dec 1). The log is written only now and then while files move,
    so "moved" is read from the drive itself: the file is at the place the log planned and gone from its old."""
    moves = [m for m in (before or {}).get("moves") or [] if m.get("from") and m.get("to")]
    if not any(not (session / m["from"]).exists() and (session / m["to"]).exists() for m in moves):
        return None
    if before.get("file_names") in ("camera", "shoot"):
        return before["file_names"] == "camera"
    # a log from before this was written down: a shoot-named photo is <First word>_<NNNN>_<the camera's name>
    for m in moves:
        if Path(m["from"]).suffix.lower() != ".xmp":
            return not re.match(r"^.+_\d{4}_" + re.escape(Path(m["from"]).name) + "$", Path(m["to"]).name)
    return None


# Our words (drafts for Dustin and Nicole). Plain; said only when something is not as usual.
OUR_WORDS = {
    # T26: a cut-off sort whose own plan could not be used, and photos it had moved can't be found under today's names
    "naming_back": ("A sort of this backup was cut off part way, and I can't read where it was putting the photos. "
                    "If the way shoot folders or photos are named was changed since then, put it back the way it was "
                    "and say go. Nothing was moved."),
    "as_planned": "  (finishing a sort that was cut off: its photos go into the folders that sort was already using)",
}


def as_planned_before(session, plan, before):
    """T26: a sort that was cut off is finished from the plan it wrote down before its first move (sort-log.json),
    never from a new plan made with today's naming. Before, a change to how shoot folders are named between the
    cut-off and the next run (the Change how my shoots are named button, the one-time switch of an update) made
    the new plan look for the photos already moved under folder names they were never given: "missing", on every
    run, and the backup was never sorted.

    Changes plan["moves"] in place: each photo not yet on record as sorted gets the destination (and the shoot's
    name) the first plan gave it. All or nothing: only when that sort had really moved something, every photo of
    today's plan is in the first plan, in the same shoot, with the same fingerprint, and no two would share a
    place. Returns (how many destinations were put back, why it could not be done or None): "no_plan" when the
    log has no plan to read (then today's behaviour, and main says in plain words what to do if photos are
    missing), "differs" when the first plan does not cover today's."""
    if not before:
        return 0, None
    first = {}
    for m in before.get("moves") or []:
        if isinstance(m, dict) and m.get("from") and m.get("to"):
            first.setdefault(m["from"], m)   # the first time a file is named is the move that happened
    if not first:
        return 0, "no_plan"
    if not any(not (session / m["from"]).exists() and (session / m["to"]).exists() for m in first.values()):
        return 0, None      # nothing had moved yet: a plan made today is as good, as before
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


def make_plan(session, studio, as_started=None):
    manifest = load(studio, "manifest.json")
    index = load(studio, "index.json")
    groups = {g["id"]: g for g in load(studio, "groups.json")["groups"]}
    shoots = load(studio, "shoots.json")["shoots"]
    names = load(studio, "names.json", required=False) or {}

    # the gate: every file verified, no problems
    files = manifest.get("files", {})
    not_ok = [k for k, v in files.items() if not v.get("dest", {}).get("ok")]
    if manifest.get("problems") or not_ok:
        sys.exit(f"STOP: the backup is not fully verified ({len(not_ok)} files unchecked, "
                 f"{len(manifest.get('problems') or [])} problems). Nothing sorted.")

    by_file = {p["file"]: p for p in index["photos"]}
    # their naming, from the Studio File: how folders are named, and whether photos keep the camera's own names
    # (they do, unless the photographer asked for shoot names in the chat)
    naming = studio_file.load().get("naming", {})
    keep_names = studio_file.camera_names(naming) if as_started is None else as_started
    # a photo the sorter already placed carries its original path; it is never planned again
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
        # photos and clips together: two folders inside the shoot's, each numbered on its own, so a clip never
        # sits in among the photos or takes one of their numbers (Dustin, Nov 11). One kind only: one flat folder.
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
                # the camera's own name; a second photo of this shoot with the same name (another camera, a
                # counter that went round) takes the next free one, and its sidecar goes with it
                stem, clash = stems.take(into, src.stem, src.with_suffix("").as_posix())
                namer = lambda f, stem=stem: stem + f.suffix  # noqa: E731
            else:
                namer = lambda f, n=n: f"{prefix}_{n:04d}_{f.name}"  # noqa: E731
            cands = [(src, into / namer(src))]
            # the sidecar travels with its photo, same new stem (once: a RAW and its JPEG share one sidecar).
            # Once with shoot names too (T27): it goes with the first photo of its pair. Planned for both, the
            # second move found it gone and the sort ended in a Python error after it had started moving.
            for sc in (src.with_suffix(".xmp"), src.with_suffix(".XMP")):
                if sc.as_posix() in files and sc.as_posix() not in planned_from:
                    cands.append((sc, into / namer(sc)))
            for a, b in cands:
                key = name_key(b.as_posix()) if keep_names else text_key(b)
                if key in used_dest:
                    sys.exit(f"STOP: two files would land on {b}. Nothing sorted.")
                rec = files.get(a.as_posix())
                if not rec or not rec.get("sha256"):
                    # no verified record means we could not prove the move safe afterwards: refuse
                    sys.exit(f"STOP: {a} has no verified record in the backup manifest. Nothing sorted.")
                used_dest.add(key)
                planned_from.add(a.as_posix())
                moves.append({"from": a.as_posix(), "to": b.as_posix(), "shoot": s["id"], "name": name,
                              "sha256": rec["sha256"], "size": rec.get("size"), **({"same_name": True} if clash else {})})
    planned = {m["from"] for m in moves}
    # untouched: files still sitting at their card path (housekeeping, undated), not the ones already sorted
    untouched = [k for k in files if k not in planned and (session / k).exists()]
    return {"session": manifest.get("session"), "planned": datetime.now().isoformat(timespec="seconds"),
            "moves": moves, "already_sorted": already, "untouched": untouched,
            "file_names": "camera" if keep_names else "shoot"}


def check_plan(session, plan):
    """Nothing moves until every source is there at the recorded size and no destination exists."""
    problems = []
    seen = set()
    for m in plan["moves"]:
        # one file can only move once (T27): a plan that names a source twice is refused whole, before the first move
        if m["from"] in seen:
            problems.append(f"planned twice, so nothing moves: {m['from']}")
            continue
        seen.add(m["from"])
        src, dst = session / m["from"], session / m["to"]
        if not src.exists():
            if dst.exists() and m["size"] is not None and dst.stat().st_size == m["size"]:
                m["already"] = True  # a previous run moved it; verify will confirm the hash
                continue
            problems.append(f"missing: {m['from']}")
            continue
        if m["size"] is not None and src.stat().st_size != m["size"]:
            problems.append(f"size changed since the backup: {m['from']}")
        if dst.exists():
            problems.append(f"already exists, would not overwrite: {m['to']}")
    # on a PC, a place longer than Windows allows would stop the sort part way: found now, before anything moves
    long = [str(p) for p, folder, own in new_places(session, plan)
            if (this_computer.records_path_too_long if own else this_computer.path_too_long)(p, folder=folder)]
    if long:
        problems.insert(0, TOO_LONG)
        problems += [f"too long: {p}" for p in long[:5]]
    return problems


def stopped(log, log_path, e, phase):
    """A PC would not move a file because another program had it, or its folder, open (this_computer.HeldOpen).
    Every move so far is in the log, and the photos not yet moved are still where the backup put them, so
    running the sort again finishes it. The log keeps a problem until then, so nothing settles in between."""
    log["problems"].append(f"stopped part way while {phase}: another program had {Path(e.src).name} open")
    log["stopped"] = {"when": datetime.now().isoformat(timespec="seconds"), "while": phase, "file": e.src, "detail": str(e)}
    log_path.write_text(json.dumps(log, indent=1), encoding="utf-8")
    what = "take down the empty folder" if e.src == e.dst else "move"
    say(f"\nStopped part way ({log['done']} of {len(log['moves'])} files moved): the {this_computer.COMPUTER} "
        f"would not {what} {Path(e.src).name} ({e.cause}). Every move so far is in _studio/sort-log.json.")
    say(e.words)
    sys.exit(1)


def write_whole(path, obj):
    """A record written whole or not at all (a scratch name of our own, then put in place), so a sort that is
    killed in the middle of a write never leaves half a record behind."""
    path = Path(path)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        tmp.write_text(json.dumps(obj, indent=1), encoding="utf-8")
        this_computer.replace(tmp, path)
    except BaseException:
        try:
            tmp.unlink()        # our own scratch copy, never the real file
        except OSError:
            pass
        raise


def _stop_for_tests(where):
    """For the tests only (never a photographer's computer): STUDIO_SORT_STOP_FOR_TESTS="<where>|<a marker file>"
    ends this run on the spot at that point, once (the marker file is made first, and a run that finds it carries
    on), as a kill or the power going would."""
    spec = os.environ.get("STUDIO_SORT_STOP_FOR_TESTS") or ""
    at, _, marker = spec.partition("|")
    if at == where and marker and not os.path.exists(marker):
        Path(marker).write_text("stopped here once", encoding="utf-8")
        os._exit(9)


def carried_over(session, studio, plan, log_path):
    """The moves of an earlier sort whose log does not say "finished, every move checked, no problems", for the
    photos that no plan holds any more because the index already carries their new place (Nov 23 review: a sort
    killed while its last records were being written left the index saying "sorted" and the log saying no move
    had been checked; the settle refused for good, and running the sort again wrote an empty log over the
    unchecked one, so 600 moves were never proved). They are put back in the plan as moves already made, with the
    proof the first run took, and are checked like any other: nothing passes unchecked, and an earlier problem is
    found again or cleared by the check itself, never by an empty log."""
    try:
        before = json.loads(Path(log_path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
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
        sidecar = Path(frm).suffix.lower() == ".xmp" and Path(frm).with_suffix("").as_posix() in stems
        if now.get(frm) == to or sidecar:
            out.append(dict(m, already=True))
    return out


def earlier_stop(log_path):
    """The log of a sort that stopped part way (a file held open, the power), or {}."""
    if not log_path.exists():
        return {}
    try:
        old = json.loads(log_path.read_text(encoding="utf-8"))
    except (ValueError, OSError):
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

    cut_off = earlier_stop(studio / "sort-log.json")
    as_started = started_as(session, cut_off)
    plan = make_plan(session, studio, as_started)
    if as_started is not None and as_started != studio_file.camera_names(studio_file.load().get("naming", {})):
        say("  (finishing a sort that was cut off: its photos keep the kind of name that sort was already giving them, "
            + ("the camera's own" if as_started else "the shoot's name with the camera's inside") + ")")
    put_back, no_plan = as_planned_before(session, plan, cut_off)      # T26
    if put_back:
        say(OUR_WORDS["as_planned"])
    carried = carried_over(session, studio, plan, studio / "sort-log.json")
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
    say(f"  left where they are: {len(plan['untouched'])} (no capture time, or not a photo or a clip)")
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
            say(OUR_WORDS["naming_back"])       # T26: the cut-off sort's own plan could not be used
        sys.exit(2)
    if a.dry_run:
        (studio / "sort-plan.json").write_text(json.dumps(plan, indent=1), encoding="utf-8")
        say(f"\nDry run. The plan is in {studio / 'sort-plan.json'}. Nothing moved.")
        return

    # write the log before touching anything, so every move is on record first
    log_path = studio / "sort-log.json"
    before = earlier_stop(log_path)
    # a sort that stopped part way proved each file it moved by its identity on the drive just before the
    # move; those proofs still hold (a rename never rewrites a byte), so the second run need not read them all
    proved = {(m["from"], m["to"], m.get("sha256")): m["ident"] for m in before.get("moves", [])
              if m.get("moved") and m.get("ident") and m.get("sha256")}
    for m in plan["moves"]:
        if m.get("already") and (m["from"], m["to"], m["sha256"]) in proved:
            m["ident"] = proved[(m["from"], m["to"], m["sha256"])]
    log = {"session": plan["session"], "started": datetime.now().isoformat(timespec="seconds"),
           "moves": plan["moves"], "done": 0, "verified": 0, "problems": [], "file_names": plan["file_names"]}
    if before.get("stopped"):
        log["stopped_before"] = before["stopped"]
    log_path.write_text(json.dumps(log, indent=1), encoding="utf-8")

    t0 = time.time()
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
            m["ident"] = [st.st_ino, st.st_size, st.st_mtime_ns]  # the file's identity on this drive, before the move
            try:
                this_computer.rename(src, dst)
            except FileExistsError:  # a PC refuses to move onto a name that is there (a Mac checks above); unproven on a real PC
                log["problems"].append(f"{m['to']} appeared since the plan was checked; not overwritten")
                break
            m["moved"] = True
            log["done"] += 1
            if log["done"] == 3:
                _stop_for_tests("after-three-moves")
            if log["done"] % 200 == 0:
                log_path.write_text(json.dumps(log, indent=1), encoding="utf-8")
                say(f"  {log['done']} of {len(plan['moves'])} moved")
    except this_computer.HeldOpen as e:
        stopped(log, log_path, e, "moving the photos")
    log_path.write_text(json.dumps(log, indent=1), encoding="utf-8")
    say(f"{log['done']} files moved in {time.time() - t0:.0f} s")

    # whatever was not sorted (camera housekeeping, anything with no capture time) is set aside
    # inside _studio, original path kept, so their folder shows only the shoots. Nothing is deleted.
    aside = []
    if not log["problems"]:
        if before:
            # anything a run that stopped part way had already set aside stays on the list, so the report names it all
            planned = {m["from"] for m in plan["moves"]}
            aside = [e for e in before.get("set_aside", []) if (session / e["to"]).exists()]
            done = {e["from"] for e in aside}
            for rel in sorted(load(studio, "manifest.json").get("files", {})):
                if rel in planned or rel in done or rel in plan["untouched"]:
                    continue
                if not (session / rel).exists() and (studio / "from-the-card" / rel).exists():
                    aside.append({"from": rel, "to": (studio / "from-the-card" / rel).relative_to(session).as_posix()})
        try:
            for rel in plan["untouched"]:
                src, dst = session / rel, studio / "from-the-card" / rel
                if not src.exists() or dst.exists():
                    continue
                dst.parent.mkdir(parents=True, exist_ok=True)
                this_computer.rename(src, dst)
                aside.append({"from": rel, "to": dst.relative_to(session).as_posix()})
            # folders the card layout left behind come down once only the computer's hidden notes (Finder's
            # .DS_Store and the like; on a PC also Thumbs.db) remain; those are set aside too, never deleted.
            # rmdir refuses a folder with anything in it.
            for d in sorted((p for p in session.rglob("*") if p.is_dir() and "_studio" not in p.parts), key=lambda p: -len(p.parts)):
                entries = list(d.iterdir())
                if entries and all(x.is_file() and this_computer.housekeeping_file(x.name) for x in entries):
                    for x in entries:
                        rel = x.relative_to(session)
                        dst = studio / "from-the-card" / rel
                        if not dst.exists():
                            dst.parent.mkdir(parents=True, exist_ok=True)
                            this_computer.rename(x, dst)
                            aside.append({"from": rel.as_posix(), "to": dst.relative_to(session).as_posix()})
                try:
                    this_computer.rmdir(d)
                except this_computer.HeldOpen:
                    raise  # on a PC a folder window can hold an empty folder: stop and say so, never leave it quietly
                except OSError:
                    pass
        except this_computer.HeldOpen as e:
            log["set_aside"] = aside
            stopped(log, log_path, e, "setting aside what is not a photo")
        log["set_aside"] = aside
        # Said honestly (Nov 23): a photo or a video clip whose date could not be read is set aside too, and it IS
        # a photo. Before, every file set aside was called "not a photo", which hid an undated photo out of sight.
        no_date = set((load(studio, "index.json", required=False) or {}).get("no_date") or [])
        undated = [e for e in aside if e["from"] in no_date]
        log["set_aside_undated"] = [e["from"] for e in undated]
        other = len(aside) - len(undated)
        if undated:
            say(f"{len(undated)} photo{'s' if len(undated) != 1 else ''} or video clip{'s' if len(undated) != 1 else ''} with no date "
                f"could not be sorted into a shoot: set aside, copied and checked, in _studio/from-the-card")
        if other:
            say(f"{other} file{'s that are not photos' if other != 1 else ' that is not a photo'} set aside in _studio/from-the-card")

    if not a.no_verify and not log["problems"]:
        # A rename on the same drive never rewrites a byte: the file keeps its identity (inode), size and
        # modified time. Checking those proves the file at the new name is the very same file, instantly.
        # Any file that cannot be proved that way (moved by an earlier run, or an odd drive) is read and
        # hashed in full instead. Nothing passes without one of the two. --deep hashes everything.
        say("Checking every moved file is the same file it was..." if not a.deep else "Reading every moved file again against the backup's hashes...")
        t1 = time.time()
        hashed = 0
        for m in plan["moves"]:
            dst = session / m["to"]
            if not dst.exists():
                log["problems"].append(f"after the move, {m['to']} is not there")
                continue
            same = False
            if not a.deep and m.get("ident") and m["ident"][0]:  # a drive that numbers no file (0) proves nothing
                st = os.stat(dst)
                same = [st.st_ino, st.st_size, st.st_mtime_ns] == m["ident"] and (m["size"] is None or st.st_size == m["size"])
            if not same:
                if not m["sha256"]:
                    log["problems"].append(f"no hash to check against: {m['to']}")  # must never pass silently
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
        # what was proved is on record before any other record changes: a run cut off from here on is finished
        # by the next one from this log, never taken for a sort whose moves nobody checked
        write_whole(log_path, log)

    # the index and groups now point at the new names; the original path stays beside it. Records say where
    # the files are, never where they were meant to go: if a move did not happen (a stop above), the records
    # stay as they were, so the next run plans the same names again and finishes from the log's evidence.
    if any(not (m.get("moved") or m.get("already")) for m in plan["moves"]):
        log["finished"] = datetime.now().isoformat(timespec="seconds")
        log["records_left_as_they_were"] = True
        log_path.write_text(json.dumps(log, indent=1), encoding="utf-8")
        say("\nPROBLEMS (nothing deleted, nothing overwritten, every move is in sort-log.json):")
        for p in log["problems"][:20]:
            say(f"  - {p}")
        sys.exit(1)
    new_path = {m["from"]: m["to"] for m in plan["moves"]}
    index = load(studio, "index.json")
    for p in index["photos"]:
        if p["file"] in new_path:
            p["original"] = p["file"]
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
            s["folder"] = Path(fs[0]["to"]).parts[0]   # the shoot's own folder (Photos and Videos sit inside it)
    write_whole(studio / "shoots.json", sh)

    log["finished"] = datetime.now().isoformat(timespec="seconds")
    write_whole(log_path, log)
    if log["problems"]:
        say("\nPROBLEMS (nothing deleted, every move is in sort-log.json):")
        for p in log["problems"][:20]:
            say(f"  - {p}")
        sys.exit(1)
    say("Sorted. Every move is in _studio/sort-log.json.")


if __name__ == "__main__":
    main()
