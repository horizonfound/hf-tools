#!/usr/bin/env python3
"""The Canva half of a post kit: the file moves around Claude's Canva connector."""
import argparse
import errno
import json
import os
import re
import shutil
import sys
import unicodedata
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import kit as kit_mod
import studio_file
import this_computer


def say(msg):
    try:
        print(msg, flush=True)
    except BrokenPipeError:
        pass
    except OSError as e:
        if not (this_computer.WINDOWS and e.errno == errno.EINVAL):
            raise


def curl():
    c = None
    if this_computer.WINDOWS:
        own = Path(os.environ.get("SystemRoot") or r"C:\Windows") / "System32" / "curl.exe"
        if own.is_file():
            c = str(own)
    c = c or shutil.which("curl")
    if not c:
        say("STOP: curl isn't on this computer, so I can't move files to Canva.")
        sys.exit(2)
    return c


def upload(path, url):
    p = Path(path)
    if not p.is_file():
        say(f"STOP: {p} isn't a file I can see.")
        return 2
    try:
        f = open(p, "rb")
    except OSError as e:
        say(f"STOP: I couldn't read {p.name} ({e.strerror or e}).")
        return 2
    with f:
        r = this_computer.run_curl([curl(), "-sS", "-m", "180", "-X", "POST", "-H", "Content-Type: application/octet-stream",
                                    "--data-binary", "@-", url, "-w", "\n%{http_code}"], stdin=f, capture_output=True,
                                   encoding="utf-8", errors="replace")
    body, _, code = r.stdout.rpartition("\n")
    if r.returncode != 0 or not code.startswith(("200", "201")):
        say(f"STOP: Canva didn't take {p.name} ({code or r.stderr.strip()[:120]}). Ask for a fresh upload link and try once more.")
        return 1
    try:
        d = json.loads(body)
    except ValueError:
        say(f"STOP: Canva answered with something I couldn't read for {p.name}.")
        return 1
    say(json.dumps(d))
    return 0


def kit_photo(kit, n):
    import arrange
    rec = kit_mod.load_rec(kit)
    row = next((r for r in arrange.sheet_rows(kit) if r["n"] == n), None)
    if row is not None and kit_mod.is_pointing(kit, rec):
        import kit_points
        got = kit_points.check(kit, numbers=[n], vnames=[])
        if not got["ok"]:
            return None, kit_points.file_of(kit, n=n)["words"] or got["words"]
    f = arrange.photo_path(kit, rec, row) if row is not None else None
    if f is None:
        return None, (f"There's no photo {n} in this post kit's numbered list." if row is None
                      else f"Photo {n} of this post kit can't be reached right now. Is its drive plugged in?")
    return f, ""


def photo_asked(path):
    import arrange
    p = Path(path)
    kit = p.parent.parent
    if p.parent.name != "Photos" or os.path.lexists(p) or not kit_mod.is_pointing(kit):
        return None
    ns = [r["n"] for r in arrange.sheet_rows(kit) if _fold(arrange.photo_name(r)) == _fold(p.name)]
    if len(ns) == 1:
        return kit, ns[0], ""
    if ns:
        return kit, None, (f"This post kit has {len(ns)} photos called {p.name} (numbers {', '.join(map(str, ns))}). "
                           f"Say which by its number: upload \"<kit>\" --photo {ns[0]}.")
    return kit, None, f"This post kit has no photo called {p.name}."


def _fold(name):
    return unicodedata.normalize("NFC", name).casefold()


def _in_the_way(folder, coming, older):
    listing = list(folder.iterdir())
    names = {p.name for p in listing}
    taken = {p.name for p in older}
    extra = []
    for d in coming:
        if d.name in names or not os.path.lexists(d):
            continue
        for p in listing:
            if p.name not in taken and _fold(p.name) == _fold(d.name) and p.is_file() and not p.name.endswith(".part"):
                extra.append(p)
                taken.add(p.name)
    return extra


def _older(folder, only=None, coming=()):
    older = [p for p in folder.iterdir() if p.is_file() and " (Canva)" in p.name and not p.name.endswith(".part")
             and (only is None or p.name in only)]
    return older + _in_the_way(folder, coming, older)


def set_aside_older(kit, into, folder, only=None, coming=(), moved=None, before=None):
    older = _older(folder, only, coming)
    if not older:
        return None
    stamp = datetime.now().strftime("%Y-%m-%d %H%M%S")
    dest = kit / ".kit" / "canva-older" / f"{into} {stamp}"
    dest.mkdir(parents=True, exist_ok=True)
    if before is not None:
        taken = {_fold(p.name) for p in dest.iterdir()}
        plan = []
        for p in sorted(older):
            name, k = p.name, 2
            while _fold(name) in taken:
                name, k = f"{Path(p.name).stem} ({k}){Path(p.name).suffix}", k + 1
            taken.add(_fold(name))
            plan.append((p, dest / name))
        before(plan)
    for p in sorted(older):
        target, k = dest / p.name, 2
        while not this_computer.rename_new(p, target):
            if k > 999:
                raise FileExistsError(f"no free name for {p.name} in {dest}")
            target, k = dest / f"{Path(p.name).stem} ({k}){Path(p.name).suffix}", k + 1
        if moved is not None:
            moved.append((p, target))
    return dest


SUMS_KEPT = 20


def _sha_or_none(p):
    try:
        return kit_mod._sha(p)
    except OSError:
        return None


def _theirs(kit, into, c, went):
    listed = (c.get("files") or {}).get(into)
    if not isinstance(listed, list):
        return []
    fetched = {_fold(n) for n in listed if isinstance(n, str)}
    sums = {_fold(n): set(s) for n, s in ((c.get("sums") or {}).get(into) or {}).items() if isinstance(s, list)}
    out = []
    for name, kept, sha in went:
        known = sums.get(_fold(name))
        if (_fold(name) not in fetched and known is None) or (known and sha and sha not in known):
            out.append({"name": name, "kept": kept.relative_to(kit / ".kit").as_posix(), "from": into,
                        "when": datetime.now().isoformat(timespec="seconds"), "sha256": sha})
    return out


def _finish_stopped(kit, rec):
    c = rec.setdefault("canva", {})
    for into, got in (c["coming"] if isinstance(c.get("coming"), dict) else {}).items():
        sums = got.get("sums") if isinstance(got, dict) else None
        for name, sha in (sums if isinstance(sums, dict) else {}).items():
            if isinstance(sha, str) and _sha_or_none(kit / into / name) == sha:
                _note_sum(c, into, name, sha)
    had = {x.get("kept") for x in rec.get(kit_mod.SET_ASIDE) or [] if isinstance(x, dict)}
    late = [x for x in kit_mod.aside_from_a_stop(kit, rec) if x["kept"] not in had]
    kit_mod.note_theirs(rec, late)
    c.pop("coming", None)
    return [x["name"] for x in late]


def _note_sum(c, into, name, sha):
    wrote = c.setdefault("sums", {}).setdefault(into, {})
    wrote[name] = ([s for s in wrote.get(name) or [] if s != sha] + [sha])[-SUMS_KEPT:]


def _drop(t):
    try:
        if t.exists():
            t.unlink()
    except OSError:
        pass


def _part_name(dst, i):
    name = dst.name + ".part"
    return name if name.isascii() else f".canva-download {i:02d}.part"


NAME_MOST = 255


def _places(name):
    return len(name.encode("utf-16-le", "surrogatepass")) // 2


def _shown(name):
    return name if len(name) <= 90 else name[:60] + "..." + name[-25:]


def _plan(folder, urls, names, start):
    plan = []
    for i, u in enumerate(urls, start):
        ext = ".jpg"
        m = re.search(r"\.(jpe?g|png|mp4|pdf)(?:\?|$)", u, re.I)
        if m:
            ext = "." + m.group(1).lower().replace("jpeg", "jpg")
        try:
            stem = names.format(n=f"{i:02d}")
        except (KeyError, IndexError, ValueError, AttributeError):
            return None, (f"STOP: the name pattern \"{names}\" can't be used: it may hold only {{n}}, where the number "
                          f"goes (\"Slide {{n}}\"). Nothing in the kit changed.")
        dst = folder / (this_computer.safe_name(stem, limit=NAME_MOST, fallback=f"{i:02d}") + f" (Canva){ext}")
        plan.append((dst, folder / _part_name(dst, i)))
    for dst, tmp in plan:
        if _places(dst.name) > NAME_MOST or _places(tmp.name) > NAME_MOST:
            return None, (f"STOP: \"{_shown(dst.name)}\" is too long for a file name. Nothing in the kit changed. "
                          f"A shorter name pattern fixes it.")
    seen = set()
    for dst, _ in plan:
        if _fold(dst.name) in seen:
            return None, (f"STOP: two of these downloads would both be called \"{_shown(dst.name)}\", and I never write "
                          f"over a file. Use a name pattern with {{n}} in it, where the number goes. Nothing in the kit changed.")
        seen.add(_fold(dst.name))
    return plan, None


def _too_deep(kit, into, plan, only):
    for dst, tmp in plan:
        if this_computer.path_too_long(dst) or this_computer.path_too_long(tmp):
            return dst.name
    going = [dst.name for dst, _ in plan]
    try:
        going += [p.name for p in _older(kit / into, only, [d for d, _ in plan])]
    except OSError:
        pass
    aside = kit / ".kit" / "canva-older" / f"{into} 0000-00-00 000000"
    for name in going:
        p = Path(name)
        if this_computer.records_path_too_long(aside / f"{p.stem} (999){p.suffix}"):
            return name
    return None


def fetch(kit, into, urls, names, start=1):
    folder = kit / into
    plan, words = _plan(folder, urls, names, start)
    if plan is None:
        say(words)
        return 1
    only = None if start == 1 and into != "Stories" else [d.name for d, _ in plan]
    deep = _too_deep(kit, into, plan, only)
    if deep:
        theirs = "" if deep in {d.name for d, _ in plan} else f" So does moving {_shown(deep)} out of the {into} folder."
        say(f"STOP: Windows can't keep {_shown(deep)} where it goes: the folders on the way to it have too "
            f"many letters in all. Nothing in the kit changed. A shorter name for the shoot, or the Assistant's folder "
            f"nearer the top of the drive, fixes it.{theirs}")
        return 1
    c_url = curl()
    made = False
    try:
        folder.mkdir()
        made = True
    except OSError:
        if not folder.is_dir():
            raise
    pending = []
    for (dst, tmp), (i, u) in zip(plan, enumerate(urls, start)):
        _drop(tmp)
        r = this_computer.run_curl([c_url, "-sS", "-L", "-m", "300", "-o", tmp.name, u, "-w", "%{http_code}"],
                                   cwd=str(folder), capture_output=True, encoding="utf-8", errors="replace")
        if r.returncode != 0 or not r.stdout.strip().startswith("200") or not tmp.exists() or tmp.stat().st_size == 0:
            for _, t in pending + [(dst, tmp)]:
                _drop(t)
            if made:
                try:
                    os.rmdir(folder)
                except OSError:
                    pass
            say(f"STOP: couldn't download file {i} from Canva ({r.stdout.strip() or r.stderr.strip()[:80]}). The links last a day; ask for a fresh export if it's older. Nothing in the kit changed.")
            return 1
        pending.append((dst, tmp))
    got, blocked, stop, aside, planned, late = [], [], None, [], [], []

    def write_down(plan):
        fresh = {d.name: _sha_or_none(t) for d, t in pending}
        went = [(p.name, t, _sha_or_none(p)) for p, t in plan]

        def noted(rec):
            late[:] = _finish_stopped(kit, rec)
            c = rec.setdefault("canva", {})
            planned[:] = _theirs(kit, into, c, went)
            c["coming"] = {into: {"sums": {n: s for n, s in fresh.items() if s}, "aside": list(planned)}}
        kit_mod.update_rec(kit, noted)
    try:
        if set_aside_older(kit, into, folder, only=only, coming=[d for d, _ in pending], moved=aside, before=write_down) is None:
            write_down([])
        for dst, tmp in pending:
            if this_computer.rename_new(tmp, dst):
                got.append(dst.name)
            else:
                blocked.append(dst.name)
                _drop(tmp)
    except OSError as e:
        stop = e
        for dst, tmp in pending:
            if dst.name not in got:
                _drop(tmp)
    except ValueError:
        for _, tmp in pending:
            _drop(tmp)
        say("STOP: this post kit's own record can't be read right now, so the fresh Canva files were not put in. Nothing in the kit changed.")
        return 1
    if stop is not None:
        why = (f"{Path(stop.filename).name}: " if getattr(stop, "filename", None) else "") + str(stop.strerror or stop)
        if isinstance(stop, PermissionError) and this_computer.WINDOWS:
            say(f"STOP: something on this {this_computer.COMPUTER} has a file in {into} open right now (a photo viewer, or a "
                f"folder window showing it), so not every fresh Canva file could go in. Nothing was written over or lost. "
                f"Close it and say go, then run the same command again (the links last a day).")
        elif isinstance(stop, PermissionError):
            hint = (f" One of them may be locked: select it in {this_computer.FILES_APP}, choose File > Get Info, and "
                    f"untick Locked. Then run" if this_computer.MAC else " Run")
            say(f"STOP: I wasn't allowed to change the files in {into} ({why}), so not every fresh Canva file could go "
                f"in. Nothing was written over or lost.{hint} the same command again (the links last a day).")
        else:
            say(f"STOP: I couldn't finish putting the fresh Canva files in {into} ({why}). Nothing was written over or "
                f"lost. Run the same command again (the links last a day).")
    if blocked:
        say(f"STOP: {', '.join(blocked)} didn't go in: a file by that name turned up in {into} while I was working, and I "
            f"never write over a file. Run the same command again (the links last a day).")
    stopped = stop is not None or bool(blocked)
    there = None
    if stopped:
        try:
            there = {p.name for p in folder.iterdir()}
        except OSError:
            there = set(got)

    shas = {n: _sha_or_none(folder / n) for n in got}
    went = {p.name: t for p, t in aside}
    theirs = [dict(x, kept=went[x["name"]].relative_to(kit / ".kit").as_posix()) for x in planned if x["name"] in went]

    def noted(rec):
        c = rec.setdefault("canva", {})
        c.pop("coming", None)
        kit_mod.note_theirs(rec, theirs)
        c.setdefault("sums", {}).setdefault(into, {})
        for name, sha in shas.items():
            if sha:
                _note_sum(c, into, name, sha)
        if stopped:
            got_all = sorted(n for n in set(c.get("files", {}).get(into, [])) | set(got) if n in there)
        elif into == "Stories" or start != 1:
            had = [n for n in c.get("files", {}).get(into, []) if n not in got]
            got_all = sorted(set(had + got))
        else:
            got_all = got
        c.setdefault("files", {})[into] = got_all
        if got or not stopped:
            c.setdefault("fetched", {})[into] = datetime.now().isoformat(timespec="seconds")
    kit_mod.update_rec(kit, noted)
    kit_mod.write_page(kit)
    refresh_posting(kit)
    if got or not stopped:
        say(f"{len(got)} file{'s' if len(got) != 1 else ''} from Canva in {into}: " + ", ".join(got))
    if aside and not stopped:
        say(f"The earlier Canva files from {into} were set aside (not deleted) in the kit's hidden folder.")
    elif aside:
        say(f"{len(aside)} of the earlier Canva files from {into} {'was' if len(aside) == 1 else 'were'} set aside (not "
            f"deleted) in the kit's hidden folder before it stopped.")
    if theirs or late:
        say(kit_mod.aside_words(kit, late + [x["name"] for x in theirs]))
    return 1 if stopped else 0


def refresh_posting(kit):
    try:
        import posting_queue as pq
        with pq.queue_lock():
            p = pq.load()
            if not any(Path(x.get("kit", "")).name == kit.name for x in p.get("pieces", [])):
                return
            pq.add_for_kit(p, kit)
            pq.save(p)
            pq.write_page(p)
    except Exception as e:
        say(f"(The posting queue's thumbnails weren't refreshed: {e})")


def design_for(kit, piece, n=None):
    rec = kit_mod.load_rec(kit)
    if piece == "story":
        allst = (rec.get("canva") or {}).get("stories") or {}
        if n is None:
            say(json.dumps({"stories": allst, "into": "Stories"}))
            return 0 if allst else 1
        d = allst.get(str(n))
        if not d:
            say(json.dumps({"design_id": None, "note": f"This kit has no Canva story {n} yet."}))
            return 1
        say(json.dumps({"design_id": d.get("design_id"), "edit_url": d.get("edit_url"), "template": d.get("template"), "into": "Stories", "n": n}))
        return 0
    d = (rec.get("canva") or {}).get(piece)
    if not d:
        say(json.dumps({"design_id": None, "note": f"This kit has no Canva {piece} yet."}))
        return 1
    say(json.dumps({"design_id": d.get("design_id"), "edit_url": d.get("edit_url"), "template": d.get("template"),
                    "into": {"carousel": "Carousel", "cover": "Covers", "single": "Singles", "story": "Stories"}[piece]}))
    return 0


def note(kit, piece, design_id, edit_url, template, n=None):
    def noted(rec):
        c = rec.setdefault("canva", {})
        entry = {"design_id": design_id, "edit_url": edit_url, "template": template, "made": datetime.now().isoformat(timespec="seconds")}
        if piece == "story":
            c.setdefault("stories", {})[str(n or 1)] = entry
        else:
            if piece == "carousel":
                entry["picks"] = list((rec.get("picks") or {}).get("carousel") or [])
            c[piece] = entry
    kit_mod.update_rec(kit, noted)
    kit_mod.write_page(kit)
    say(f"Noted: the {piece} is Canva design {design_id}. The kit page has an Open in Canva button for it.")


def templates(carousel, cover, story=None):
    sf = studio_file.load()
    c = sf.setdefault("canva", {})
    if carousel:
        c["carousel_template"] = carousel
    if cover:
        c["cover_template"] = cover
    if story:
        c["story_template"] = story
    if carousel or cover or story:
        sf["canva"] = c
        try:
            studio_file.save(sf)
        except OSError as e:
            sys.exit("STOP: " + (getattr(e, "words", None) or studio_file.OUR_WORDS["not_saved"]))
    say(json.dumps({"carousel_template": c.get("carousel_template"), "cover_template": c.get("cover_template"), "story_template": c.get("story_template")}))


def links(raw):
    try:
        a_file = Path(raw).is_file()
    except (OSError, ValueError):
        a_file = False
    try:
        urls = json.loads(Path(raw).read_bytes() if a_file else raw)
    except (OSError, ValueError):
        return None
    if isinstance(urls, dict):
        job = urls.get("job")
        urls = urls.get("urls") or (job.get("urls") if isinstance(job, dict) else None) or []
    if not isinstance(urls, list) or not urls or not all(isinstance(u, str) and u.strip() for u in urls):
        return None
    return urls


def main():
    this_computer.utf8_output()
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    u = sub.add_parser("upload"); u.add_argument("file", help="the file, or with --photo the post kit"); u.add_argument("--url", required=True)
    u.add_argument("--photo", type=int, help="with a post kit: the photo's number on its numbered list")
    f = sub.add_parser("fetch"); f.add_argument("kit"); f.add_argument("--into", required=True, choices=["Carousel", "Covers", "Singles", "Stories"])
    f.add_argument("--urls", required=True, help="a JSON file holding the list of download links, or the list itself")
    f.add_argument("--names", default=None, help='name pattern with {n}, e.g. "Slide {n}"')
    f.add_argument("--start", type=int, default=1, help="number the first file this (one story at a time: --into Stories --start 2)")
    n = sub.add_parser("note"); n.add_argument("kit"); n.add_argument("--piece", required=True, choices=["carousel", "cover", "single", "story"])
    n.add_argument("--design-id", required=True); n.add_argument("--edit-url", required=True); n.add_argument("--template"); n.add_argument("--n", type=int, help="which story (1, 2, 3...)")
    t = sub.add_parser("templates"); t.add_argument("--carousel"); t.add_argument("--cover"); t.add_argument("--story")
    w = sub.add_parser("which"); w.add_argument("kit"); w.add_argument("--piece", required=True, choices=["carousel", "cover", "single", "story"]); w.add_argument("--n", type=int)
    a = ap.parse_args()
    if a.cmd == "upload":
        asked = (kit_mod.find_kit(a.file), a.photo, "") if a.photo is not None else photo_asked(a.file)
        if asked is not None:
            f, why = kit_photo(asked[0], asked[1]) if asked[1] is not None else (None, asked[2])
            if f is None:
                say(f"STOP: {why} Nothing was sent to Canva.")
                return 2
            return upload(f, a.url)
        return upload(a.file, a.url)
    if a.cmd == "templates":
        templates(a.carousel, a.cover, a.story); return 0
    k = kit_mod.find_kit(a.kit)
    if a.cmd == "fetch":
        urls = links(a.urls)
        if urls is None:
            say("STOP: I couldn't read the list of download links. Save the list Canva gave to a file and pass the file "
                "(--urls <file>). Nothing in the kit changed.")
            return 1
        names = a.names or {"Carousel": "Slide {n}", "Covers": "Reel cover {n}", "Singles": "Single {n}", "Stories": "Story {n}"}[a.into]
        return fetch(k, a.into, urls, names, a.start)
    if a.cmd == "note":
        note(k, a.piece, a.design_id, a.edit_url, a.template, a.n); return 0
    if a.cmd == "which":
        return design_for(k, a.piece, a.n)


if __name__ == "__main__":
    sys.exit(main())
