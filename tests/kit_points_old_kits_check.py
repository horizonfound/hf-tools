#!/usr/bin/env python3
"""Older post kits are untouched by post kits that point (kit_points.py).   # ours (kit points)

    lockf -k /private/tmp/hf-chrome.lock python3 tests/guard.py 3000 python3 tests/kit_points_old_kits_check.py [--port 9886] [--work <a folder to keep>] [--before <scripts folder as it was>]

A kit that holds copies, a kit that keeps one folder (photos_dir), Your library and the standing Single posts kit
are driven through their commands and their pages (a page server on a scratch port; no window, no Chrome), on
pretend kits under /private/tmp with a scratch STUDIO_HOME. Never the real ~/.studio, /Volumes or ports 8790-8799.

  1. ON THIS CODE: after their commands have run and their pages have been opened once (a first opening makes
     small copies and a first design, as it always has), every one of those kits is hashed, hidden files too; then
     every page is opened AGAIN; each kit must be BYTE FOR BYTE what it was. None of them gains a pointer record, a "points"
     mark, or a strip on its page.
  2. AGAINST THE CODE AS IT WAS (commit 0730a7f, the commit before post kits pointed; or --before): the very same
     steps are run in a second scratch world with the older scripts, and each kit's records are compared file by
     file (the scratch folder's own path, clock times and process numbers aside). SKIP when that commit can't be
     read here (no git, or a copy of the project without its history).

Every line says PASS, FAIL or SKIP; exit 1 only when something FAILED. Python 3.9, standard library only. A Mac.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
REL = Path("plugins") / "the-engine" / "skills" / "studio-manager" / "scripts"
SCRIPTS = Path(os.environ.get("KIT_POINTS_SCRIPTS_FOR_TESTS") or ROOT / REL)
BEFORE_COMMIT = "0730a7f"
sys.path.insert(0, str(HERE))
import chrome_drive  # noqa: E402
from chrome_drive import case, group  # noqa: E402
import new_kit_box_check as nb  # noqa: E402
import home_v28_check as v28  # noqa: E402

A = nb.A
FOLDER = "2026-11-02 Folder kit"
NOT_RECORDS = re.compile(r"(\.lock$|\.tmp$|(^|/)\.[^/]*\.tmp$|-job\.json$|job\.json$|\.log$|(^|/)logs/|photo-words-job|\.DS_Store$)")
CLOCK = re.compile(rb"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d+)?")
STAMP = re.compile(rb'"(pid|started|ended|at|when|tried|seen|mtime|mtime_ns|t|updated)": ?[0-9.]+')
# what is made from the clock, a file's time or chance, and so differs between any two runs of the SAME code: a
# picture's cache mark (v=...), a page's stamp, a time in nanoseconds, a run's or a post's own id
OF_THE_MOMENT = ((re.compile(rb"([?&;]v=)[0-9a-f]{8}"), rb"\1V"), (re.compile(rb'"stamp": ?"[0-9a-f]{12}"'), b'"stamp": "S"'),
                 (re.compile(rb"\b\d{13,}\b"), b"N"), (re.compile(rb'"[0-9a-f]{16}"'), b'"ID"'))
# N29 and T46, v26 drive safety: the version before of the picker's order and of the numbered list is kept beside it
# now. A new file of ours, never a changed record: left out by name here, and every other file is still compared.
# (P3, Dec 24: kit.prev.json too. The code as it was kept one only now and then, so there it can hold an older save.)
PREV_KEPT = {".kit/arrange.prev.json", ".kit/sheet.prev.json"}
KIT_PREV = ".kit/kit.prev.json"
DATED_FOLDER = re.compile(r"/\d{4}-\d\d-\d\d \d{6}(-\d+)?/")


def skip(line):
    print("SKIP  " + line, flush=True)


def snap(folder):
    """Every file under a kit (hidden ones too) by its bytes' hash, but for locks, scratch files and job notes."""
    out = {}
    folder = Path(folder)
    for root, dirs, files in os.walk(folder):
        for f in files:
            p = Path(root) / f
            rel = p.relative_to(folder).as_posix()
            if NOT_RECORDS.search(rel):
                continue
            try:
                out[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
            except OSError:
                pass
    return out


def records(folder, work):
    """The kit's own records as text to compare across two worlds: the scratch folder's path, clock times and process
    numbers taken out. Pictures (small copies, slides) by name only."""
    out = {}
    folder = Path(folder)
    for root, dirs, files in os.walk(folder):
        for f in files:
            p = Path(root) / f
            rel = p.relative_to(folder).as_posix()
            if NOT_RECORDS.search(rel):
                continue
            rel = DATED_FOLDER.sub("/<dated>/", rel)
            if not rel.endswith((".json", ".txt", ".html")):
                out[re.sub(r"-\d{15,}\.jpg$", "-T.jpg", rel)] = "a file"
                continue
            try:
                b = p.read_bytes()
            except OSError:
                continue
            b = b.replace(str(work).encode(), b"<W>").replace(quote(str(work)).encode(), b"<W>")
            b = CLOCK.sub(b"<T>", b)
            b = STAMP.sub(b'"\\1": 0', b)
            for pat, to in OF_THE_MOMENT:
                b = pat.sub(to, b)
            if rel.endswith(".html"):
                # v42 (Dec 16): Nicole changed the pages' styles and scripts on purpose (the kit header's fan, the
                # calendar pop-up's line for a single post), so those may differ from the code as it was; the page's
                # words, links and photos are still compared
                b = re.sub(rb"<(style|script)\b[^>]*>.*?</\1>", rb"<\1/>", b, flags=re.S)
            out[rel] = b
    return out


def settle(kits, quiet=3.0, most=120.0):
    end = time.time() + most
    last, since = {k.name: snap(k) for k in kits}, time.time()
    while time.time() < end and time.time() - since < quiet:
        time.sleep(0.5)
        now = {k.name: snap(k) for k in kits}
        if now != last:
            last, since = now, time.time()
    return last


def drive(w, kits, extra, commands=True):
    """Every page of the older kits and, the first time, their commands too (a command is asked to do something and
    notes when it did; a page that is only opened must change nothing). Returns {what: answer code}."""
    got = {}
    env = w.env

    def cmd(*a):
        r = subprocess.run([sys.executable, str(nb.SCRIPTS / a[0]), *a[1:]], env=env, capture_output=True, text=True, timeout=300)
        return r.returncode
    for k in ((kits["copied"], kits["folder"]) if commands else ()):
        got[f"sheet {k.name}"] = cmd("kit.py", "sheet", str(k))
        got[f"show {k.name}"] = cmd("kit.py", "show", str(k))
        got[f"picks {k.name}"] = cmd("kit.py", "picks", str(k), "--reel", "1,2,3", "--carousel", "1,2,3")
        got[f"build {k.name}"] = cmd("kit.py", "build", str(k))
    if commands:
        code, out, said = nb.make(w, mode="add", kit=kits["copied"].name, files=[str(extra)])
        got["add to the copied kit"] = 0 if out and out["code"] == 0 else 1
        cmd("vault.py", "relist")
    for name, k in kits.items():
        q = quote(k.name)
        for path in (f"/content/{q}/Post%20kit.html", f"/arrange-state?kit={q}&page=carousel", f"/arrange-state?kit={q}&page=reel", f"/arrange.html?kit={q}&piece=carousel",
                     f"/reel.html?kit={q}", f"/reel.html?kit={q}&kind=photos", f"/reel-state?kit={q}", f"/reel-footage?kit={q}", f"/design.html?kit={q}",
                     f"/design.html?kit={q}&kind=stories", f"/kit-photo?kit={q}&n=1&size=s", f"/kit-photo?kit={q}&n=1&size=l", f"/box-status?points={q}",
                     f"/photo-words-state?kit={q}", f"/words.html?kit={q}&piece=reel"):
            code = w.http("GET", path)[0]
            if "Post%20kit" in path or "box-status" in path:
                got[f"{name}: {path.split('?')[0].split('/')[-1]}"] = 0 if code in (200, 302, 303) else code
        code, d = nb.post(w, "/box-open", {"mode": "add", "kit": k.name})
        got[f"{name}: the box asked"] = 0 if code == 200 else code
    for path in ("/home", "/make-posts", "/post-kits-data", "/library", "/library-data", "/single-posts", "/single-posts-data", "/calendar", "/posting.html"):
        code = w.http("GET", path)[0]
        got[path] = 0 if code in (200, 302, 303) else code
    return got


def world(work, port, scripts):
    """A scratch Assistant made and driven with one copy of the scripts: (w, kits, the answers of two drives, the
    snapshot between them, the snapshot after)."""
    nb.SCRIPTS = scripts
    v28.SCRIPTS = scripts
    work.mkdir(parents=True, exist_ok=True)
    w = v28.World(work, port)
    w.env.update(STUDIO_NO_WINDOWS_FOR_TESTS="1", STUDIO_CARD_FOR_TESTS="none", PHOTO_WORDS_PRETEND="none", STUDIO_FIRST_DESIGN_FOR_TESTS="plain", FACES_PRETEND="1",
                 STUDIO_IDEAS_POPUP_FOR_TESTS="off", STUDIO_KIT_POINTS_NO_JOB_FOR_TESTS="1", STUDIO_BOX_COPIES_FOR_TESTS="1", HOME=str(work / "home"),
                 STUDIO_DRIVES_FOR_TESTS=str(work / "drives.json"))
    w.env.pop("STUDIO_PICK_FILES_FOR_TESTS", None)
    (work / "home").mkdir(exist_ok=True)
    (work / "drives.json").write_text("[]")
    os.environ.update(STUDIO_HOME=str(w.home), STUDIO_TODAY=v28.TODAY, STUDIO_NO_WINDOWS_FOR_TESTS="1", STUDIO_CARD_FOR_TESTS="none", PHOTO_WORDS_PRETEND="none")
    w.build()
    for k in (A, nb.B):
        w.previews(k)
    # a kit that keeps ONE folder somewhere else (a backed-up shoot's exports)
    exports = work / "Final exports" / "Wedding"
    exports.mkdir(parents=True)
    jpgs = sorted(p for p in (w.content / A / "Photos").iterdir() if p.suffix.lower() == ".jpg")[:5]
    for i, p in enumerate(jpgs, 1):
        nb.other_bytes(p, exports / f"wedding {i}.jpg", b"wedding")
        os.utime(exports / f"wedding {i}.jpg", (1790000000 + i, 1790000000 + i))
    fk = w.content / FOLDER
    (fk / ".kit").mkdir(parents=True)
    (fk / ".kit" / "kit.json").write_text(json.dumps({"name": "Folder kit", "date": "2026-11-02", "folder": FOLDER, "source": "folder", "photos_dir": str(exports),
                                                        "photos": sorted(p.name for p in exports.iterdir()), "made": "2026-11-02T10:00:00"}, indent=1))
    subprocess.run([sys.executable, str(scripts / "kit.py"), "sheet", str(fk)], env=w.env, capture_output=True, text=True, timeout=120)
    # Your library, and the standing Single posts kit
    subprocess.run([sys.executable, str(scripts / "vault.py"), "ensure"], env=w.env, capture_output=True, text=True, timeout=120)
    code, out, said = nb.make(w, mode="single", files=[str(exports / "wedding 1.jpg"), str(exports / "wedding 2.jpg")], kind="photos")
    if not (w.content / "Single posts" / ".kit" / "kit.json").is_file():
        raise RuntimeError("the Single posts kit was not made: " + said[-400:])
    lib = next((d for d in w.content.iterdir() if (d / ".kit" / "kit.json").is_file() and json.loads((d / ".kit" / "kit.json").read_text()).get("vault") is True), None)
    kits = {"copied": w.content / A, "folder": fk, "library": lib, "single": w.content / "Single posts"}
    extra = work / "one more.jpg"
    nb.other_bytes(jpgs[2], extra, b"one more")
    os.utime(extra, (1790000100, 1790000100))
    w.start()
    try:
        first = drive(w, kits, extra)
        drive(w, kits, extra, commands=False)      # a first opening may make small copies or a first design; that is settled here
        mid = settle(list(kits.values()) + [exports])
        mid_records = {n: records(k, work) for n, k in kits.items()}
        second = drive(w, kits, extra, commands=False)
        end = settle(list(kits.values()) + [exports])
    finally:
        w.stop()
    return w, kits, first, second, mid, end, mid_records, exports


def before_scripts(base, given):
    """The scripts folder as it was before post kits pointed: --before, or commit 0730a7f read into the scratch
    folder (git archive: nothing in the project is touched). None when it can't be had."""
    if given:
        return Path(given) if (Path(given) / "kit.py").is_file() else None
    dest = base / "as-it-was"
    dest.mkdir(parents=True, exist_ok=True)
    try:
        ar = subprocess.run(["git", "-C", str(ROOT), "archive", BEFORE_COMMIT, "plugins"], capture_output=True, timeout=120)
        if ar.returncode != 0 or not ar.stdout:
            return None
        subprocess.run(["tar", "-x", "-C", str(dest)], input=ar.stdout, check=True, timeout=120)
    except (OSError, subprocess.SubprocessError):
        return None
    got = dest / REL
    return got if (got / "kit.py").is_file() and not (got / "kit_points.py").exists() else None


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--port", type=int, default=9886)
    ap.add_argument("--work")
    ap.add_argument("--before")
    a = ap.parse_args()
    if sys.platform != "darwin":
        skip("this test's pretend kits are drawn with the Mac's own sips")
        return 0
    if any(p in chrome_drive.NEVER_PORTS or 8790 <= p <= 8799 for p in range(a.port, a.port + 30)):
        print("STOP: that port is never used by a test.")
        return 2
    keep = bool(a.work)
    base = (Path(a.work) if a.work else Path(tempfile.mkdtemp(prefix="hf-kpold-", dir="/private/tmp"))).resolve()
    base.mkdir(parents=True, exist_ok=True)
    try:
        w, kits, first, second, mid, end, now_records, exports = world(base / "now" / "w", a.port, SCRIPTS)
        case("every older kit is there: one that holds copies, one that keeps a folder, Your library, Single posts", all(k is not None and k.is_dir() for k in kits.values()), kits)
        bad = {k: v for k, v in first.items() if v != 0}
        case("every command and page of theirs answered (the first time)", not bad, bad)
        bad = {k: v for k, v in second.items() if v != 0}
        case("... and again the second time", not bad, bad)
        for name, k in kits.items():
            d = sorted(x for x in set(mid[k.name]) | set(end[k.name]) if mid[k.name].get(x) != end[k.name].get(x))
            case(f"{name}: every page of it opened again, it is BYTE FOR BYTE what it was (every file, hidden ones too)", d == [], d[:10])
            rec = json.loads((k / ".kit" / "kit.json").read_text())
            names = set(os.listdir(k / ".kit"))
            case(f"{name}: no pointer record, no 'points' mark, no warm note", "points" not in rec and not any(n.startswith("kit-points") for n in names), sorted(names)[:30])
        d = sorted(x for x in set(mid[exports.name]) | set(end[exports.name]) if mid[exports.name].get(x) != end[exports.name].get(x))
        case("the folder a folder kit keeps is byte for byte what it was, and nothing was written in it", d == [] and sorted(os.listdir(exports)) == [f"wedding {i}.jpg" for i in range(1, 6)], d)

        old = before_scripts(base, a.before)
        if old is None:
            skip(f"against the code as it was: commit {BEFORE_COMMIT} can't be read here (no git history), and no --before was given")
        else:
            w2, kits2, first2, second2, mid2, end2, old_records, exports2 = world(base / "was" / "w", a.port + 12, old)
            for name in kits:
                x, y = old_records[name], now_records[name]
                d = sorted(f for f in set(x) | set(y) if x.get(f) != y.get(f) and f != KIT_PREV and not (f in PREV_KEPT and f not in x))  # N29 and T46, v26 drive safety
                case(f"{name}: after the very same steps, its records are file for file what the code as it was leaves (clock times and the scratch path aside)", d == [], d[:12])
            was_fix = {name: sorted(f for f in set(mid2[k.name]) | set(end2[k.name]) if mid2[k.name].get(f) != end2[k.name].get(f)) for name, k in kits2.items()}
            case("(the code as it was holds still the same way when driven again)", all(v == [] for v in was_fix.values()), was_fix)
    finally:
        chrome_drive.stop_all()
        if not keep:
            shutil.rmtree(str(base), ignore_errors=True)        # the test's own scratch folder
        else:
            print("Kept: " + str(base))
    return v28.summary()


if __name__ == "__main__":
    sys.exit(main())
