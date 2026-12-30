#!/usr/bin/env python3
"""The first-look photos on a backup's report."""
import argparse
import errno
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from where import locate
import this_computer
import clips
import record_file
import pictures
this_computer.utf8_output()

TOOL = "The Assistant, by Horizon Found"
OLD_TOOLS = ("The Studio, by Horizon Found",)
NO_SIDECAR = {".jpg", ".jpeg", ".heic", ".heif", ".dng", ".tif", ".tiff", ".png"}
KEYWORD = "sneak peek"
OLD_KEYWORD = "Studio pick"
SIDECAR = """<x:xmpmeta xmlns:x="adobe:ns:meta/" x:xmptk="{tool}">
 <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
  <rdf:Description rdf:about=""
    xmlns:dc="http://purl.org/dc/elements/1.1/">
   <dc:subject>
    <rdf:Bag>
     <rdf:li>{keyword}</rdf:li>
    </rdf:Bag>
   </dc:subject>
  </rdf:Description>
 </rdf:RDF>
</x:xmpmeta>
"""
OLD_SIDECARS = ["""<x:xmpmeta xmlns:x="adobe:ns:meta/" x:xmptk="{tool}">
 <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
  <rdf:Description rdf:about=""
    xmlns:xmp="http://ns.adobe.com/xap/1.0/"
    xmlns:dc="http://purl.org/dc/elements/1.1/"
   xmp:Rating="1">
   <dc:subject>
    <rdf:Bag>
     <rdf:li>{keyword}</rdf:li>
    </rdf:Bag>
   </dc:subject>
  </rdf:Description>
 </rdf:RDF>
</x:xmpmeta>
""", """<x:xmpmeta xmlns:x="adobe:ns:meta/" x:xmptk="{tool}">
 <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
  <rdf:Description rdf:about=""
    xmlns:xmp="http://ns.adobe.com/xap/1.0/"
   xmp:Rating="1"/>
 </rdf:RDF>
</x:xmpmeta>
"""]


def current():
    return SIDECAR.format(tool=TOOL, keyword=KEYWORD)


def old_ours(sidecar):
    try:
        text = sidecar.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return False
    tools = (TOOL,) + OLD_TOOLS
    if any(text == SIDECAR.format(tool=t, keyword=k) for t in tools for k in (OLD_KEYWORD, KEYWORD)) and text != current():
        return True
    return any(text == o.format(tool=t, keyword=k) for o in OLD_SIDECARS for t in tools for k in (OLD_KEYWORD, KEYWORD))


def say(msg):
    try:
        print(msg, flush=True)
    except BrokenPipeError:
        pass
    except OSError as e:
        if not (this_computer.WINDOWS and e.errno == errno.EINVAL):
            raise


def existing_sidecar(photo):
    want = (photo.stem + ".xmp").lower()
    try:
        for p in photo.parent.iterdir():
            if p.name.lower() == want:
                return p
    except OSError:
        pass
    return None


def ours(sidecar):
    try:
        return sidecar.read_text(encoding="utf-8") == current()
    except (OSError, UnicodeDecodeError):
        return False


def rating_in(sidecar):
    try:
        text = sidecar.read_text(errors="replace", encoding="utf-8")
    except OSError:
        return None
    i = text.find("xmp:Rating=")
    if i < 0:
        i = text.find("<xmp:Rating>")
        if i < 0:
            return None
        return text[i + 12:text.find("<", i + 12)].strip()
    q = text[i + 11]
    return text[i + 12:text.find(q, i + 12)]


def plan(root, files):
    todo, upgrade, skipped, problems = [], [], [], []
    for f in files:
        photo = Path(f) if os.path.isabs(f) else root / f
        if not photo.is_file():
            problems.append(f"{f}: not on the drive where the records say.")
            continue
        if photo.suffix.lower() in NO_SIDECAR:
            skipped.append((f, "this kind of file keeps its rating inside, which the Studio never writes into"))
            continue
        side = existing_sidecar(photo)
        if side:
            if ours(side):
                skipped.append((f, "already marked by the Studio"))
            elif old_ours(side):
                upgrade.append((f, photo, side))
            else:
                r = rating_in(side)
                skipped.append((f, f"already has a sidecar{' rated ' + r if r else ''}; left exactly as it is"))
            continue
        todo.append((f, photo, photo.with_suffix(".xmp")))
    return todo, upgrade, skipped, problems


SHOOT_FOLDER_OK = re.compile(r"^[A-Za-z0-9_-]{1,40}$")
PREVIEWS = "sneak-peeks"


def _picture_name(file):
    return Path(str(file)).stem + ".jpg"


def _own_folder(studio, shoot_id):
    sid = "" if shoot_id is None else str(shoot_id)
    return Path(studio) / PREVIEWS / sid if SHOOT_FOLDER_OK.match(sid) else None


def _shared_by_another(studio, shoot_id, name):
    try:
        with os.scandir(Path(studio) / PREVIEWS) as it:
            for d in it:
                if d.is_dir() and d.name != str(shoot_id) and os.path.isfile(os.path.join(d.path, name)):
                    return True
    except OSError:
        pass
    return False


def preview_path(studio, shoot_id, file):
    name = _picture_name(file)
    old = Path(studio) / PREVIEWS / name
    own = _own_folder(studio, shoot_id)
    if own is None:
        return old
    if (own / name).is_file():
        return own / name
    if _shared_by_another(studio, shoot_id, name):
        return own / name
    return old


def _shared_names(studio):
    _state, index = record_file.look(Path(studio) / "index.json")
    tops = {}
    for r in (index or {}).get("photos") or []:
        parts = str(r.get("file") or "").replace("\\", "/").split("/") if isinstance(r, dict) else []
        if len(parts) > 1 and not clips.is_clip(parts[-1]):
            tops.setdefault(_name_key(parts[-1]), set()).add(parts[0])
    return {k for k, folders in tops.items() if len(folders) > 1}


def _name_key(file):
    return this_computer.name_key(_picture_name(file)).casefold()


def make_previews(root, files, studio, size=2000, shoots=None):
    ok, words = pictures.ready()
    if not ok:
        say(f"No previews of the sneak peeks for the report yet: {words}")
        return 0, []
    out = studio / PREVIEWS
    out.mkdir(parents=True, exist_ok=True)
    shoots = list(shoots) if shoots is not None and len(shoots) == len(files) else [None] * len(files)
    shared, in_shoots = _shared_names(studio), {}
    for f, sid in zip(files, shoots):
        if _own_folder(studio, sid) is not None:
            in_shoots.setdefault(_name_key(f), set()).add(str(sid))
    names, made = [], 0

    for f, sid in zip(files, shoots):
        photo = Path(f) if os.path.isabs(f) else root / f
        dst = out / (photo.stem + ".jpg")
        own = _own_folder(studio, sid)
        if own is not None and (_name_key(f) in shared or len(in_shoots.get(_name_key(f), ())) > 1 or (own / dst.name).is_file()):
            dst = own / dst.name
            dst.parent.mkdir(parents=True, exist_ok=True)
        if dst.exists():
            names.append(dst.name)
            continue
        if pictures.make_jpeg(photo, dst, size, 82):
            names.append(dst.name)
            made += 1
        else:
            why = pictures.why_not(photo)
            say(f"Could not make a preview of {photo.name} (the photo is fine; the report just won't show it)." + (f" {why}" if why else ""))
    return made, names


def set_aside_dropped(root, studio, files):
    log = studio / "picks-log.json"
    try:
        entries = json.loads(log.read_text(encoding="utf-8")) if log.exists() else []
    except ValueError:
        entries = []
    marked = set()
    for e in entries:
        for rel in e.get("marked", []) + e.get("updated", []):
            marked.add(rel)
        for rel in e.get("set_aside", []):
            marked.discard(rel)
    want = set()
    for f in files:
        photo = Path(f) if os.path.isabs(f) else root / f
        want.add(photo.with_suffix(".xmp").relative_to(root).as_posix() if photo.is_relative_to(root) else str(photo.with_suffix(".xmp")))
    moved, left = [], []
    aside = studio / "sidecars-set-aside"
    for rel in sorted(marked - want):
        side = root / rel if not os.path.isabs(rel) else Path(rel)
        if not side.is_file():
            continue
        if not (ours(side) or old_ours(side)):
            left.append(rel)
            continue
        aside.mkdir(parents=True, exist_ok=True)
        dst = aside / (Path(rel).stem + "_" + datetime.now().strftime("%Y%m%d-%H%M%S") + ".xmp")
        try:
            this_computer.replace(side, dst)
            moved.append(rel)
        except OSError as ex:
            left.append(f"{rel} ({ex})")
    if moved:
        write_log(studio, {"at": datetime.now().isoformat(timespec="seconds"), "set_aside": moved, "to": str(aside)})
    return moved, left


def write_log(studio, entry):
    log = studio / "picks-log.json"
    state, data = record_file.look(log, want=list)
    if state == "busy":
        raise record_file.Busy(log)
    record_file.write_whole(log, (data or []) + [entry], prev=state == "damaged", ensure_ascii=False)


MARK_IN_LIGHTROOM = False


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--night", required=True)
    ap.add_argument("--picks")
    ap.add_argument("--files", nargs="+")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-previews", action="store_true", help="only the sidecars, no previews for the report")
    a = ap.parse_args()

    root, studio = locate(a.night)
    shoots = None
    if a.files:
        files = a.files
    else:
        pf = Path(a.picks) if a.picks else studio / "sneak-peeks.json"
        if not pf.exists() and not a.picks and (studio / "picks.json").exists():
            pf = studio / "picks.json"
        if not pf.exists():
            say(f"STOP: no sneak peeks to mark ({pf} is not there).")
            return 1
        try:
            picks = record_file.read(pf, prev=False)[0]["picks"]
        except record_file.Busy:
            say("STOP: " + record_file.BUSY_WORDS)
            return 1
        except record_file.Unreadable:
            say("STOP: " + record_file.UNREADABLE_WORDS)
            return 1
        files = [p["file"] for p in picks]
        shoots = [p.get("shoot") for p in picks]

    if not MARK_IN_LIGHTROOM:
        if not a.dry_run and not a.no_previews:
            made, names = make_previews(root, files, studio, shoots=shoots)
            say(f"Pictures for the report's first look: {len(names)} ({made} new).")
        else:
            say("Nothing to do: the first-look photos are not marked in Lightroom.")
        return 0
    todo, upgrade, skipped, problems = plan(root, files)
    if not a.dry_run and not a.files:
        moved, left = set_aside_dropped(root, studio, files)
        for rel in moved:
            say(f"No longer a sneak peek: {Path(rel).stem} (its keyword was set aside, not deleted).")
        for rel in left:
            say(f"Left alone: {Path(rel).stem} was a sneak peek before, but its sidecar has your own changes in it.")
    if problems:
        say("STOP: nothing was written, because:")
        for p in problems:
            say("  " + p)
        return 1
    for f, why in skipped:
        say(f"Left alone: {Path(f).name} ({why}).")
    if not a.dry_run and not a.no_previews:
        made, names = make_previews(root, files, studio, shoots=shoots)
        say(f"Previews for the report: {len(names)} ({made} new) in the records' sneak-peeks folder.")
    if not todo and not upgrade:
        say("Nothing to mark.")
        return 2
    if a.dry_run:
        for f, _, side in todo:
            say(f"Would mark: {Path(f).name} (new file {side.name})")
        for f, _, side in upgrade:
            say(f"Would update: {Path(f).name} ({side.name} is still exactly as the Studio wrote it)")
        say(f"Dry run: {len(todo)} new, {len(upgrade)} brought up to date; nothing was written.")
        return 0
    rel = lambda side: side.relative_to(root).as_posix() if side.is_relative_to(root) else str(side)

    write_log(studio, {"at": datetime.now().isoformat(timespec="seconds"),
                       "marked": [rel(side) for _, _, side in todo],
                       "updated": [rel(side) for _, _, side in upgrade],
                       "keyword": KEYWORD,
                       "skipped": [[f, why] for f, why in skipped]})
    made = 0
    for f, photo, side in todo:
        try:
            with open(side, "x", encoding="utf-8", newline="\n") as fh:
                fh.write(current())
            made += 1
        except FileExistsError:
            say(f"Left alone: {photo.name} (a sidecar appeared while working; not touched).")
    updated = 0
    for f, photo, side in upgrade:
        if not old_ours(side):
            say(f"Left alone: {photo.name} (its sidecar changed while working; not touched).")
            continue
        tmp = side.with_name(side.name + ".studio-partial")
        with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(current())
        this_computer.replace(tmp, side)
        updated += 1
    say(f"Done: {made} new, {updated} brought up to date. In Lightroom, filter by the keyword {KEYWORD!r} to jump to them.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
