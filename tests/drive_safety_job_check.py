#!/usr/bin/env python3
"""The job lane of the drive-safety fixes (Dec 23, 2026; docs/drive-safety-fix-plan-2026-12-23.md, "Lane: job"):
the card list (cards.py), the page-started backup (backup_job.py) and the Back up a card box (backup_popup.py).
One group per entry, each with the fault it closes and the ordinary day it must leave alone.

  t21   the card list is saved whole with the version before kept; a list that can't be read is never taken
        for an empty one (load, state, check, save, repoint)
  d9    a card whose photos are all one size, two deleted and two new ones: not "already backed up"
        (the listing beside the key; cards.same_card); cards and jobs saved before this are still known
  d18   a page backup that died before it recorded its finish is Done only when the backup found is its own
  t9    Try again with another card in the reader starts nothing; with the same card it carries on
  t4    the watchdog: a copy that says it is still reading one file back is left alone; a silent one is stopped,
        and what the stop says about the chat is true
  t33   a card whose chat backup waits for the Assistant's look is not taken over by a start from a page
  n2    Done says which card, when more than one is in or it can't be told
  n7    See the report is offered only when there is a report
  The halves of other lanes' entries that live in this lane's files:
  d6    a card with a folder that would not list: not in the card list, not ejected as safe, never "safe to format"
  says  D8, D17, T34: night.py's own lines about how a backup came out, on the home card, never as a Done
  t5    a drive they said is theirs is not a memory card in the box, and is not ejected as one
  t6    a backup is found on its own drive when the drive comes back under another name
  t8    Start on the saved drive: another drive in its place is not filled; the same drive under a new name is
  t20   settings that can't be read: the box says so and nothing is started or saved
  t22   the computer's own disk is full: said before anything is started
  d2    Your backups: "Two copies" is not said over a copy that is gone from its drive
  t3    the live picture takes every raw kind there is
  joined  the other areas' real code on the far side of every call: night.py, backup.py, settle.py, second_copy.py,
        name_shoots.py, home_base.py, edit_queue.py and sort.py, end to end on pretend cards and drives
  page  (--chrome only) n2, n7, d6 and t20 on the pages themselves, in a hidden Chrome

Everything is pretend: a scratch STUDIO_HOME per group, pretend drives and cards (temp folders handed over
through STUDIO_DRIVES_FOR_TESTS, so the drives really plugged in are never looked at). No browser, page
server or port without --chrome; never a window. Nothing on the real ~/.studio, no real card or drive.

    python3 tests/drive_safety_job_check.py [--only t21,d9,d18,t9,t4,t33,n2,n7,d6,says,t5,t6,t8,t20,t22,d2,t3,joined]
    lockf -k <the shared chrome lock> python3 tests/guard.py 3000 python3 tests/drive_safety_job_check.py --chrome [--port 9711]

DRIVE_SAFETY_SCRIPTS=<folder> points the test at another copy of the scripts (how each check was seen to fail
on the scripts as they were before the change).
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pc_smoke as t  # noqa: E402  (a real small JPEG with a date in it; the environment a script is started with)
import backup_job_check as B  # noqa: E402  (a pretend computer, a pretend card)

SCRIPTS = Path(os.environ.get("DRIVE_SAFETY_SCRIPTS") or t.SCRIPTS)
GB = 1024 ** 3
WINDOWS = os.name == "nt"
FAILED, SKIPPED = [], []
D4 = datetime(2026, 6, 4)
SAFE = "This card is already safe"
OTHER_CARD = "The card in the reader isn't the one whose backup stopped."
DONE_HEAD = "Done. Every photo checked."        # hers (backup_popup.WORDS["done_head"])

PRELUDE = f"""
import json, os, sys, time
from pathlib import Path
sys.path.insert(0, {str(SCRIPTS)!r})
sys.dont_write_bytecode = True
def out(x):
    print("JSON:" + json.dumps(x, default=str))
"""


if hasattr(sys.stdout, "reconfigure"):      # a PC's own code page has no letter for some names a failure would print
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def check(what, ok, detail=""):
    print(("  ok    " if ok else "  FAIL  ") + what + ("" if ok or not detail else f"\n        {str(detail)[-1500:]}"), flush=True)
    if not ok:
        FAILED.append(what)


def skip(what, why):
    SKIPPED.append(what)
    print(f"  SKIP  {what}   [{why}]", flush=True)


def world(work, name):
    base, home, env = B.world(work, name)
    env = dict(env, STUDIO_IDEAS_POPUP_FOR_TESTS="off", PYTHONDONTWRITEBYTECODE="1")
    return base, home, env


def run(script, *args, env=None, timeout=600):
    r = subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)], capture_output=True, encoding="utf-8",
                       errors="replace", env=t.child_env(env), timeout=timeout)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def py(env, code, timeout=300):
    """A small program of its own with the scripts on its path. What it handed out(...), else {"_raw": all it said}."""
    r = subprocess.run([sys.executable, "-c", PRELUDE + code], capture_output=True, encoding="utf-8", errors="replace",
                       env=t.child_env(dict(env, PYTHONUTF8="1")), timeout=timeout)
    for line in reversed((r.stdout or "").splitlines()):
        if line.startswith("JSON:"):
            return json.loads(line[5:])
    return {"_raw": ((r.stdout or "") + (r.stderr or ""))[-1500:]}


def status(env):
    code, out = run("backup_job.py", "status", env=env)
    try:
        return json.loads(out.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return {"_raw": out}


def wait(env, seconds=240):
    end = time.time() + seconds
    r = {}
    while time.time() < end:
        r = status(env)
        if r.get("state") != "running":
            return r
        time.sleep(0.4)
    return r


def view(env):
    """What the home card would say (backup_popup.job_view), in a program of its own. No server."""
    return py(env, "import backup_popup as p\nv = p.job_view()\n"
                   "out({k: v.get(k) for k in ('state', 'head', 'sub', 'safe_format', 'checked', 'other_card', 'again', 'link')})")


def photos_on(root, pattern="*.JPG"):
    return sorted(p.name for p in Path(root).rglob(pattern) if ".studio" not in p.parts and "_studio" not in p.parts)


def add_card_slot(base, name="EOS_DIGITAL"):
    """A slot in the pretend drive list that reads as a card reader: whatever folder sits there is "the card in"."""
    listing = base / "drives.json"
    rows = json.loads(listing.read_text(encoding="utf-8"))
    slot = base / "drives" / name
    rows.append({"path": str(slot), "name": name, "shown": name, "total": 64 * GB, "free": 10 * GB, "system": False,
                 "removable": True, "id": None})
    listing.write_text(json.dumps(rows), encoding="utf-8")
    return slot


def night(env, card, dest, name, date, *more):
    return run("night.py", "--source", card, "--dest", dest, "--by-time", "--no-second", "--name", name, "--date", date, *more, env=env)


def fingerprint(env, card):
    """{"key", "listing", "kept"} of a card, by the scripts under test (kept is None on scripts from before)."""
    return py(env, f"import cards\nfp = cards.fingerprint({str(card)!r})\n"
                   "out({'key': cards.key(fp), 'listing': fp.get('listing'), 'kept': cards.kept(fp) if hasattr(cards, 'kept') else None})")


def records_of(dest, name):
    """A settled backup's records folder: <dest>/.studio/<date name>."""
    return Path(dest) / ".studio" / name


def job_record(home, env, card, dest, session, state, name, date, kept=True, **private):
    """A page job's record written by hand, as the job itself leaves it: "running" with no process behind it (a
    job that died without recording its finish), or "problem" (a backup that stopped). No program is started."""
    fp = fingerprint(env, card)
    p = {"pid": None, "source": str(card), "dest": str(dest), "second": None, "shoot_name": None, "name": name, "date": date,
         "session": str(session), "is_card": True, "as_folder": False, "with": None, "card_key": fp.get("key")}
    if kept and fp.get("kept"):
        p["made_from"] = fp["kept"]
    p.update(private)
    then = (datetime.now() - timedelta(minutes=10)).isoformat(timespec="seconds")
    rec = {"state": state, "step": "copying", "done": 0, "total": 5, "card": Path(card).name, "drive": Path(dest).parent.name,
           "folders": [Path(dest).name], "second": None, "shoots": None, "backup": Path(session).name, "records": None,
           "line": "The backup stopped before it finished." if state == "problem" else "", "started": then,
           "finished": then if state == "problem" else None, "private": p}
    (home / "backup-job.json").write_text(json.dumps(rec), encoding="utf-8")
    return rec


# ---------------------------------------------------------------- T21: the card list

def t21_checks(work):
    print("T21. The card list: saved whole, the version before kept, and never taken for empty when it can't be read")
    base, home, env = world(work, "t21")
    dest = base / "drives" / "G PAPA" / "CLIENT WORK"
    dest.mkdir()
    card_a, card_b, card_c = base / "cardA" / "EOS_DIGITAL", base / "cardB" / "EOS_DIGITAL", base / "cardC" / "EOS_DIGITAL"
    B.card_at(card_a, [(D4.replace(hour=9), 4)], first_number=1001)
    B.card_at(card_b, [(D4.replace(day=5, hour=9), 3)], first_number=2001)
    B.card_at(card_c, [(D4.replace(day=6, hour=9), 3)], first_number=3001)
    led, prev = home / "cards.json", home / "cards.prev.json"
    code, out = night(env, card_a, dest, "monday card", "2026-12-21")
    check("(card A is backed up, start to finish)", code == 0 and led.is_file(), out[-600:])

    # the ordinary day
    whole = led.read_bytes()
    check("the ordinary day: cards.json is written exactly as it always was (the same text, indent 1)",
          whole == json.dumps(json.loads(whole.decode("utf-8")), indent=1).replace("\n", os.linesep).encode("utf-8"), whole[:200])
    check("... and the list as it was before the last save is kept beside it (cards.prev.json)", prev.is_file(), sorted(p.name for p in home.glob("cards*")))
    r = py(env, "import cards\nl = cards.load()\ncards.save(l)\nout({'state': cards.state(), 'n': len(l['cards'])})")
    check("... a good list reads 'ok', and saving it back unchanged leaves the very same bytes", r.get("state") == "ok" and r.get("n") == 1 and led.read_bytes() == whole, str(r))
    code, out = night(env, card_a, dest, "tuesday card", "2026-12-22", "--check")
    check("... card A again: already safe, as before", out.strip().startswith(SAFE), out[:300])

    # cut short, with a good version before
    cut = whole[: len(whole) // 2]
    led.write_bytes(cut)
    r = py(env, f"import cards\nl = cards.load()\nfp, held = cards.check({str(card_a)!r})\n"
                "out({'state': cards.state(), 'n': len(l['cards']), 'held': bool(held)})")
    check("a card list cut short is read from the version before: card A is still known (never 'no cards')",
          r.get("state") == "prev" and r.get("n") == 1 and r.get("held") is True, str(r))
    code, out = night(env, card_a, dest, "tuesday card", "2026-12-22", "--check")
    check("... so card A put in again is still 'already safe', not copied a second time", out.strip().startswith(SAFE), out[:400])
    code, out = night(env, card_b, dest, "tuesday card", "2026-12-22")
    try:
        now_ = json.loads(led.read_text(encoding="utf-8"))["cards"]
    except (OSError, ValueError, KeyError):
        now_ = {}
    check("... and backing up card B then keeps card A in the list (before: the list was emptied and held B alone)",
          code == 0 and len(now_) == 2, f"{code} {list(now_)}")
    aside = sorted(home.glob("cards.damaged-*.json"))
    check("... the damaged file's bytes are kept beside the list, never thrown away", bool(aside) and aside[0].read_bytes() == cut, [p.name for p in aside])
    r = py(env, f"import eject_card\nout({{'a': eject_card.backed_up({str(card_a)!r}), 'b': eject_card.backed_up({str(card_b)!r})}})")
    check("... Eject my card still knows both cards are backed up", r == {"a": True, "b": True}, str(r))

    # cut short, with no version before either
    whole2 = led.read_bytes()
    cut2 = whole2[: len(whole2) // 2]
    led.write_bytes(cut2)
    if prev.exists():
        prev.unlink()
    r = py(env, f"import cards\nl = cards.load()\nst = cards.state()\nfp, held = cards.check({str(card_a)!r})\n"
                "try:\n    cards.save(l)\n    saved = True\nexcept OSError:\n    saved = False\n"
                "n = cards.repoint('/nowhere/a', '/nowhere/b')\n"
                "out({'state': st, 'n': len(l['cards']), 'fp': bool(fp), 'held': held, 'saved': saved, 'moved': n})")
    check("with no version before either, the list reads 'unreadable' and the card is 'not known' (never 'known', never raises)",
          r.get("state") == "unreadable" and r.get("fp") is True and r.get("held") is None and r.get("n") == 0, str(r))
    check("... and an empty list is never saved over it: save refuses, repoint leaves it, the file is byte for byte as it was",
          r.get("saved") is False and r.get("moved") == 0 and led.read_bytes() == cut2, str(r))
    code, out = night(env, card_c, dest, "wednesday card", "2026-12-23")
    try:
        now_ = json.loads(led.read_text(encoding="utf-8"))["cards"]
    except (OSError, ValueError, KeyError):
        now_ = None
    check("... the next card backed up is not stopped by it: the list starts again with that card, and the unreadable file is kept beside it",
          code == 0 and now_ is not None and len(now_) == 1 and any(p.read_bytes() == cut2 for p in home.glob("cards.damaged-*.json")),
          f"{code} {now_} {sorted(p.name for p in home.glob('cards*'))} {out[-300:]}")

    # a list that is whole JSON but not a card list
    for p in home.glob("cards*.json"):
        p.unlink()
    led.write_text("{}", encoding="utf-8")
    r = py(env, "import cards\nout({'load': cards.load(), 'state': cards.state()})")
    check("a list that is whole but holds no 'cards' still comes back in the list's own shape, and is not called good",
          r.get("load") == {"cards": {}} and r.get("state") == "unreadable", str(r))
    code, out = night(env, card_c, dest, "thursday card", "2026-12-24", "--check")
    check("... and a backup is not broken by it (before: a KeyError, and the home page's backup stopped)", code == 0 and "KeyError" not in out, out[-400:])

    # repoint, and two programs at once
    for p in home.glob("cards*"):
        p.unlink()
    was, now_at = base / "sess" / "2026-12-21 monday card", base / "sess" / ".studio" / "2026-12-21 monday card"
    was.mkdir(parents=True)
    r = py(env, f"import cards\ncards.register({str(card_a)!r}, {str(was)!r})\n"
                f"was = [s['folder'] for e in cards.load()['cards'].values() for s in e['sessions']][0]\n"
                f"n1 = cards.repoint(was, {str(now_at)!r})\nb1 = cards.LEDGER.read_bytes()\nt1 = cards.LEDGER.stat().st_mtime_ns\n"
                f"n2 = cards.repoint(was, {str(now_at)!r})\n"
                "out({'n1': n1, 'n2': n2, 'same': cards.LEDGER.read_bytes() == b1 and cards.LEDGER.stat().st_mtime_ns == t1,\n"
                "     'folders': [s['folder'] for e in cards.load()['cards'].values() for s in e['sessions']]})")
    check("cards.repoint moves a backup's rows to its new records folder, with no card in the reader",
          r.get("n1") == 1 and r.get("folders") == [str(now_at)], str(r))
    check("... run a second time it moves nothing and writes nothing", r.get("n2") == 0 and r.get("same") is True, str(r))
    many = []
    for i in range(6):
        c = base / "many" / f"CARD{i}"
        (c / "DCIM" / "100CANON").mkdir(parents=True)
        (c / "DCIM" / "100CANON" / f"IMG_{i:04d}.JPG").write_bytes(bytes([i]) * (2000 + i))
        (base / "many" / f"sess{i}").mkdir()
        many.append(subprocess.Popen([sys.executable, "-c", PRELUDE + f"import cards\ncards.register({str(c)!r}, {str(base / 'many' / f'sess{i}')!r})\n"],
                                     env=t.child_env(dict(env, PYTHONUTF8="1")), stdout=subprocess.DEVNULL, stderr=subprocess.PIPE))
    errs = [(p.communicate(timeout=120)[1] or b"").decode("utf-8", "replace")[-300:] for p in many]
    r = py(env, "import cards\nout({'n': len(cards.load()['cards']), 'state': cards.state()})")
    check("six programs putting six cards in the list at the same moment: all six are in it (one at a time, under the list's lock)",
          r.get("n") == 7 and r.get("state") == "ok" and not any(errs), f"{r} {[e for e in errs if e]}")


# ---------------------------------------------------------------- D9: the listing beside the key

SIZE = 9000


def same_size_photo(path, when, n):
    base = (40 + (n * 9) % 200, 120 + (n * 5) % 120, 200 - (n * 7) % 180)
    raw = t.jpeg_bytes(600, 400, lambda bx, by: base, t.exif_blob(when))
    assert len(raw) < SIZE
    path.write_bytes(raw + b"\0" * (SIZE - len(raw)))       # every photo the very same size, as uncompressed raw is


def sony_card(card):
    """Twelve photos of one size, with the camera's small index folders either side of DCIM (so the first, the
    last and the middle file the key looks at are never the newest photos)."""
    d = card / "DCIM" / "100MSDCF"
    d.mkdir(parents=True)
    for n in range(1, 13):
        same_size_photo(d / f"DSC{n:05d}.JPG", D4.replace(hour=9) + timedelta(seconds=40 * n), n)
    (card / "AVF_INFO").mkdir()
    for fn in ("AVIN0001.BNP", "AVIN0001.INP", "AVIN0001.INT", "PRV00001.BIN"):
        (card / "AVF_INFO" / fn).write_bytes(b"camera index " + fn.encode())
    (card / "PRIVATE" / "SONY").mkdir(parents=True)
    (card / "PRIVATE" / "SONY" / "SONYCARD.IND").write_bytes(b"card id")
    return d


def two_swapped(d):
    """Back in the camera: two photos deleted, two new ones taken, the same size as every other."""
    (d / "DSC00009.JPG").unlink()
    (d / "DSC00010.JPG").unlink()
    same_size_photo(d / "DSC00013.JPG", D4.replace(day=6, hour=17), 13)
    same_size_photo(d / "DSC00014.JPG", D4.replace(day=6, hour=17, second=30), 14)


def as_version_25(led):
    """The card list as version 25 and earlier saved it: no listing anywhere (the same text otherwise)."""
    d = json.loads(led.read_text(encoding="utf-8"))
    for e in d["cards"].values():
        e["fingerprint"].pop("listing", None)
        for s in e["sessions"]:
            s.pop("listing", None)
    led.write_text(json.dumps(d, indent=1), encoding="utf-8")
    return led.read_bytes()


def d9_checks(work):
    print("D9. A card with two photos swapped for two of the very same size is not 'already backed up'")
    base, home, env = world(work, "d9")
    dest = base / "drives" / "G PAPA" / "CLIENT WORK"
    dest.mkdir()
    led = home / "cards.json"
    card = base / "sony" / "SONY_CARD"
    d = sony_card(card)
    plain = base / "plain" / "EOS_DIGITAL"
    B.card_at(plain, [(D4.replace(hour=9), 4)], first_number=1001)
    f1 = fingerprint(env, card)
    f_plain = fingerprint(env, plain)
    code, out = night(env, card, dest, "monday card", "2026-12-21")
    check("(the card is backed up)", code == 0, out[-500:])
    code, out = night(env, plain, dest, "monday card 2", "2026-12-21")
    check("(and an everyday card)", code == 0, out[-500:])
    r = py(env, f"import cards, hashlib\nfp = cards.fingerprint({str(plain)!r})\n"
                "out({'key': cards.key(fp), 'old': f\"{fp['count']}:{fp['bytes']}:{fp['sample']}\", 'fields': sorted(fp)})")
    check("the ordinary day: a card's key is exactly what it always was (count, size, sample); the listing sits beside it",
          r.get("key") == r.get("old") == f_plain.get("key") and set(r.get("fields") or []) >= {"uuid", "name", "count", "bytes", "first", "last", "sample"}, str(r))
    code, out = night(env, plain, dest, "tuesday card", "2026-12-22", "--check")
    check("... the everyday card put in again is 'already safe', as before", out.strip().startswith(SAFE), out[:300])
    code, out = night(env, card, dest, "tuesday card", "2026-12-22", "--check")
    check("... and so is the one-size card, untouched", out.strip().startswith(SAFE), out[:300])

    # cards and rows saved by version 25 are still known, and not rewritten
    newer = led.read_bytes()
    old_bytes = as_version_25(led)
    r = py(env, f"import cards\nout({{'plain': bool(cards.check({str(plain)!r})[1]), 'sony': bool(cards.check({str(card)!r})[1])}})")
    check("a card list saved by version 25 (no listing in it): every card in it is still known", r == {"plain": True, "sony": True}, str(r))
    code, out = night(env, plain, dest, "tuesday card", "2026-12-22", "--check")
    check("... 'already safe' as before, and the rows already saved are not rewritten (the file is byte for byte as it was)",
          out.strip().startswith(SAFE) and led.read_bytes() == old_bytes, out[:300])

    # the fault: two deleted, two new, all one size
    two_swapped(d)
    f2 = fingerprint(env, card)
    if f1.get("key") != f2.get("key"):
        skip("the swapped card", "its key changed by itself on this computer, so the fault can't be shown")
    else:
        r = py(env, f"import cards\nfp, held = cards.check({str(card)!r})\nout({{'held': bool(held)}})")
        check("the same key as before (six files looked into, none of them new), and a list saved by version 25: the two new photos' "
              "names are not in that backup's own list, so the card is NOT known", r.get("held") is False, str(r))
        code, out = night(env, card, dest, "tuesday card", "2026-12-22", "--check")
        check("... 'backup now' does not say 'already safe' (before: it did, and the two new photos were never copied)",
              code == 0 and SAFE not in out, out[:400])
        led.write_bytes(newer)          # the list as this version saves it: the row carries its listing
        r = py(env, f"import cards\nfp, held = cards.check({str(card)!r})\nout({{'held': bool(held), 'listing': fp.get('listing')}})")
        check("with the listing in the row (every file's path and size): not known either, and the listing differs from the backed-up card's",
              r.get("held") is False and r.get("listing") and r.get("listing") != f1.get("listing"), f"{r} {f1}")
        code, out = night(env, card, dest, "tuesday card", "2026-12-22")
        have = set(photos_on(dest))
        check("... the card is backed up again and the two new photos are on the drive",
              code == 0 and {"DSC00013.JPG", "DSC00014.JPG"} <= have, f"{code} {sorted(have)[-4:]} {out[-300:]}")
        rows = [s for e in json.loads(led.read_text(encoding="utf-8"))["cards"].values() for s in e["sessions"]]
        check("... both backups sit under the one key, each row with its own listing", len([s for s in rows if s.get("listing") in (f1.get("listing"), f2.get("listing"))]) == 2
              and len({s.get("listing") for s in rows if s.get("listing") in (f1.get("listing"), f2.get("listing"))}) == 2, str(rows))
        r = py(env, f"import cards\nfp, held = cards.check({str(card)!r})\nout({{'folder': Path(held['folder']).name if held else None}})")
        check("... and the card as it is now is known by its newest backup", r.get("folder") == "2026-12-22 tuesday card", str(r))

    # cards.same_card, piece by piece
    rec = records_of(dest, "2026-12-21 monday card 2")
    r = py(env, f"import cards\nfp = cards.fingerprint({str(plain)!r})\nk, L = cards.key(fp), fp['listing']\n"
                f"rec = {str(rec)!r}\n"
                "out({'both': cards.same_card({'key': k, 'listing': L}, fp),\n"
                "     'other_listing': cards.same_card({'key': k, 'listing': 'x' * 24}, fp),\n"
                "     'old_form': cards.same_card(k, fp),\n"
                "     'old_names_ok': cards.same_card(k, fp, studio=rec),\n"
                "     'old_dict': cards.same_card({'key': k, 'listing': None}, fp, studio=rec),\n"
                "     'no_list': cards.same_card(k, fp, studio=rec + '-not-there'),\n"
                "     'other_key': cards.same_card('1:2:abc', fp), 'nothing': cards.same_card(None, fp), 'no_card': cards.same_card(k, None)})")
    check("cards.same_card compares in the stored side's own form: both listings must agree; a key from version 25 is compared the old way",
          r.get("both") is True and r.get("other_listing") is False and r.get("old_form") is True and r.get("old_names_ok") is True
          and r.get("old_dict") is True and r.get("other_key") is False and r.get("nothing") is False and r.get("no_card") is False, str(r))
    check("... and a backup whose own list can't be read is 'can't tell', which leaves the old answer standing", r.get("no_list") is True, str(r))
    (plain / "DCIM" / "100CANON" / "IMG_9999.JPG").write_bytes(b"x")
    r = py(env, f"import cards\nfp = cards.fingerprint({str(plain)!r})\n"
                f"out({{'old': cards.same_card(cards.key(fp), fp, studio={str(rec)!r})}})")
    check("... a name on the card that the backup's list does not have means 'not this backup'", r.get("old") is False, str(r))
    (plain / "DCIM" / "100CANON" / "IMG_9999.JPG").unlink()

    # a folder backed up by version 25 with a half-written copy of the Assistant's own left in it: still known
    folder = base / "Old copies"
    B.card_at(folder, [(D4.replace(hour=15), 3)], first_number=5001, folder="r", housekeeping=False)
    (folder / "r" / "IMG_1.JPG.studio-partial").write_bytes(b"half")
    frec = base / "frec" / "_studio"
    frec.mkdir(parents=True)
    (frec / "manifest.json").write_text(json.dumps({"files": {f"r/IMG_{n}.JPG": {} for n in range(5001, 5004)}}), encoding="utf-8")
    ask = f"import cards\nfp = cards.fingerprint({str(folder)!r})\nout(cards.same_card(cards.key(fp), fp, studio={str(frec)!r}))"
    check("a half-written copy left in a folder (no backup ever has it on its list) does not make it another folder", py(env, ask) is True)
    (folder / "r" / "IMG_9.JPG").write_bytes(b"new")
    check("... a real file the backup does not have still does", py(env, ask) is False)

    # one page server, all day: Done, the card out, back in the camera, and in again with two photos swapped
    b2, h2, e2 = world(work, "d9-server")
    s2 = add_card_slot(b2)
    s2.mkdir(parents=True, exist_ok=True)
    sony_card(s2)
    to = b2 / "drives" / "G PAPA" / "CLIENT WORK"
    to.mkdir()
    run("backup_job.py", "start", "--source", s2, "--dest", to, env=e2)
    st = wait(e2)
    r = py(e2, f"""
import backup_popup as p, cards
sys.path.insert(0, {str(HERE)!r})
import drive_safety_job_check as J
slot, away = Path({str(s2)!r}), Path({str(b2 / 'camera')!r})
real, took = cards.fingerprint, []
cards.fingerprint = lambda c: (took.append(1), real(c))[1]
def v():
    x = p.job_view()
    return [x.get('safe_format'), bool(x.get('other_card'))]
def swap(d):
    t = os.stat(d).st_mtime_ns, os.stat(d.parent).st_mtime_ns
    J.two_swapped(d)
    for q, ns in ((d, t[0]), (d.parent, t[1])):         # a camera's card (exFAT) need not move a folder's time
        os.utime(q, ns=(ns, ns))
a, b = v(), v()
n = len(took)
os.rename(slot, away)
v()
kept = len(p._CARD_KEYS)
os.rename(away, slot)
c = v()
swap(slot / 'DCIM' / '100MSDCF')                        # (and with no look while it was out)
out({{'a': a, 'b': b, 'n': n, 'kept': kept, 'back': c, 'swapped': v()}})
""")
    check("one page server: the card is Done and safe to format, and its card is read once, not at every look",
          st.get("state") == "done" and r.get("a") == r.get("b") == [True, False] and r.get("n") == 1, f"{st.get('state')} {r}")
    check("... card out: what was known of it is forgotten; the same card back in: safe to format again", r.get("kept") == 0 and r.get("back") == [True, False], str(r))
    check("... two photos deleted and two taken (the same count, the folders' times unmoved): never safe to format over them "
          "(before: still \"safe to format\" for as long as the page server ran)", r.get("swapped") == [False, True], str(r))

    # a page job's record from before the update: the home card still knows its card
    slot = add_card_slot(base)
    shutil.copytree(plain, slot)
    job_record(home, env, slot, dest, dest / "2026-12-21 monday card 2", "done", "monday card 2", "2026-12-21", kept=False)
    rec_file = home / "backup-job.json"
    j = json.loads(rec_file.read_text(encoding="utf-8"))
    j.update(records=str(rec), finished=datetime.now().isoformat(timespec="seconds"), shoots=1)
    rec_file.write_text(json.dumps(j), encoding="utf-8")
    r = py(env, "import backup_popup as p\nout({'other': p.other_card_in(p.job_record())})")
    check("a finished job's record from before this update (a key, no listing): the card in the reader is still its card", r.get("other") is False, str(r))
    (slot / "DCIM" / "100CANON" / "IMG_9999.JPG").write_bytes(b"x" * 10)
    r = py(env, "import backup_popup as p\nout({'other': p.other_card_in(p.job_record())})")
    check("... and another card in the reader is still told apart", r.get("other") is True, str(r))


# ---------------------------------------------------------------- D18: a job that died is Done only with proof

def d18_checks(work):
    print("D18. A page backup that died before it recorded its finish is Done only when the backup found is its own")
    # 1. another card's backup took the day's name (the job for card A died before it copied anything)
    base, home, env = world(work, "d18-name")
    dest = base / "drives" / "G PAPA" / "CLIENT WORK"
    dest.mkdir()
    slot = add_card_slot(base)
    B.card_at(slot, [(D4.replace(hour=9), 6)], first_number=1001)                  # card A, in the reader
    card_b = base / "cardB" / "EOS_DIGITAL"
    B.card_at(card_b, [(D4.replace(day=5, hour=9), 4)], first_number=2001)
    code, out = night(env, card_b, dest, "monday card", "2026-12-21")              # card B, from the chat, the same day
    check("(card B is backed up from the chat under the day's name)", code == 0, out[-400:])
    job_record(home, env, slot, dest, dest / "2026-12-21 monday card", "running", "monday card", "2026-12-21")
    st = status(env)
    v = view(env)
    check("card A's job died before it copied anything, and card B took the day's name: card A's job is a problem with Try again, never Done "
          "(before: 'Done. Every photo checked.' and safe to format, with not one of card A's photos on the drive)",
          st.get("state") == "problem" and v.get("state") == "problem" and v.get("again") and not v.get("safe_format"), f"{st.get('state')} {v}")
    check("... (none of card A's photos are on the drive)", not [n for n in photos_on(dest) if n.startswith("IMG_10")], str(photos_on(dest)))

    # 2. the card was backed up before, onto ANOTHER drive; today's job for a new drive died before its first file
    base, home, env = world(work, "d18-drive")
    old = base / "drives" / "G PAPA" / "CLIENT WORK"
    old.mkdir()
    new = base / "drives" / "LaCie" / "NEW DRIVE SHOOTS"
    new.mkdir()
    card = base / "card" / "EOS_DIGITAL"
    B.card_at(card, [(D4.replace(hour=9), 5)])
    code, out = night(env, card, old, "monday card", "2026-12-21")
    check("(the card is backed up onto G PAPA)", code == 0, out[-400:])
    job_record(home, env, card, new, new / "2026-12-23 wednesday card", "running", "wednesday card", "2026-12-23", again=True)
    st = status(env)
    check("the same card, started for LaCie, died before its first file: a problem with Try again, never Done on a drive that holds nothing",
          st.get("state") == "problem" and not photos_on(base / "drives" / "LaCie"), str({k: st.get(k) for k in ("state", "drive", "line")}))

    # 3. backed up before in this very place, but the photos are no longer there
    base, home, env = world(work, "d18-moved")
    dest = base / "drives" / "G PAPA" / "CLIENT WORK"
    dest.mkdir()
    card = base / "card" / "EOS_DIGITAL"
    B.card_at(card, [(D4.replace(hour=9), 5)])
    code, out = night(env, card, dest, "monday card", "2026-12-21")
    away = base / "elsewhere"
    away.mkdir()
    for x in list(dest.iterdir()):
        if x.name != ".studio":
            shutil.move(str(x), str(away / x.name))
    job_record(home, env, card, dest, dest / "2026-12-23 wednesday card", "running", "wednesday card", "2026-12-23")
    st = status(env)
    check("backed up before in this very place, the photos moved away since, and today's job died: a problem, never Done over an empty drive",
          code == 0 and st.get("state") == "problem" and not photos_on(dest), str({k: st.get(k) for k in ("state", "line")}))

    # the ordinary day on that road: a job that died while its backup finished by itself
    base, home, env = world(work, "d18-ok")
    dest = base / "drives" / "G PAPA" / "CLIENT WORK"
    dest.mkdir()
    card = base / "card" / "EOS_DIGITAL"
    B.card_at(card, [(D4.replace(hour=9), 5)])
    code, out = night(env, card, dest, "monday card", "2026-12-21")
    job_record(home, env, card, dest, dest / "2026-12-21 monday card", "running", "monday card", "2026-12-21")
    st = status(env)
    check("the ordinary day on that road: the job died and its own backup finished by itself: Done, every file, as before",
          code == 0 and st.get("state") == "done" and st.get("done") == st.get("total") == 6 and st.get("shoots") == 1, str(st))
    v = view(env)
    check("... and the home card says her Done words", v.get("head") == DONE_HEAD and v.get("checked") is True, str(v))
    job_record(home, env, card, dest, dest / "2026-12-23 wednesday card", "running", "wednesday card", "2026-12-23")
    st = status(env)
    check("... and a card backed up before in this very place, its photos all there: Done as before (nothing needed copying)",
          st.get("state") == "done" and st.get("done") == st.get("total") == 6, str({k: st.get(k) for k in ("state", "done", "total", "line")}))
    job_record(home, env, card, dest, dest / "2026-12-21 monday card", "running", "monday card", "2026-12-21", kept=False)
    st = status(env)
    check("... a job from before this update (it kept the card's key, no listing) is proved the same way: Done", st.get("state") == "done", str(st.get("state")))

    # a card that could not be read whole is never in the card list (D6): the card itself is the proof
    base, home, env = world(work, "d18-unlisted")
    dest = base / "drives" / "G PAPA" / "CLIENT WORK"
    dest.mkdir()
    slot = add_card_slot(base)
    B.card_at(slot, [(D4.replace(hour=9), 3)], first_number=1001)
    night(env, slot, dest, "monday card", "2026-12-21")
    (home / "cards.json").write_text(json.dumps({"cards": {}}, indent=1), encoding="utf-8")
    man = records_of(dest, "2026-12-21 monday card") / "manifest.json"
    whole = json.loads(man.read_text(encoding="utf-8"))

    def died(**change):
        man.write_text(json.dumps(dict(whole, **change)), encoding="utf-8")
        job_record(home, env, slot, dest, dest / "2026-12-21 monday card", "running", "monday card", "2026-12-21")
        return status(env)
    st = died(unlisted=["DCIM/101CANON"])
    check("the job died, its backup finished and says a folder would not list: finished, with Keep the card "
          "(before: \"stopped before it finished\", and Try again copied the whole card a second time)",
          st.get("state") == "done" and st.get("unlisted") is True and view(env).get("sub") == UNLISTED and not view(env).get("safe_format"), str(st))
    check("... with nothing left out, a backup the card list does not know is still no proof", died().get("state") == "problem")
    fewer = dict(list(whole["files"].items())[1:])
    check("... nor is one that lacks a file the card has and does not say so", died(unlisted=["DCIM/101CANON"], files=fewer).get("state") == "problem")
    job_record(home, env, slot, dest, dest / "2026-12-21 monday card", "running", "monday card", "2026-12-21")
    man.write_text(json.dumps(dict(whole, unlisted=["DCIM/101CANON"])), encoding="utf-8")
    os.rename(slot, base / "card-out")
    check("... nor when the card is out: can't be told, so never Done", status(env).get("state") == "problem")

    # a job whose OWN record reached done keeps its Done view, whatever is culled afterwards
    base, home, env = world(work, "d18-cull")
    dest = base / "drives" / "G PAPA" / "CLIENT WORK"
    dest.mkdir()
    card = base / "card" / "EOS_DIGITAL"
    B.card_at(card, [(D4.replace(hour=9), 5)])
    code, out = run("backup_job.py", "start", "--source", card, "--dest", dest, env=env)
    st = wait(env)
    v1 = view(env)
    shoot = [x for x in dest.iterdir() if x.is_dir() and x.name != ".studio"]
    culled = sorted(shoot[0].rglob("*.JPG"))[0] if shoot else None
    if culled is not None:
        culled.unlink()             # they cull one photo from the shoot's folder on their own drive
    v2 = view(env)
    check("a job that finished and recorded it: her Done words, and the same Done card after they cull a photo from the shoot's folder",
          st.get("state") == "done" and culled is not None and v1.get("head") == DONE_HEAD and v2 == v1, f"{st.get('state')} {v1} {v2}")


# ---------------------------------------------------------------- T9: Try again with another card in the reader

def stopped_backup(work, name):
    """Card 1's backup, started for the home page, stopped after its first file: a half-made folder with its own
    records, and the job's record saying "problem". (night.py with a budget of a thousandth of a second makes the
    stop, a clean pause after one file; no page job is run.)"""
    base, home, env = world(work, name)
    dest = base / "drives" / "G PAPA" / "CLIENT WORK"
    dest.mkdir()
    slot = add_card_slot(base)
    B.card_at(slot, [(D4.replace(hour=9), 5)], first_number=1001)
    code, out = night(env, slot, dest, "monday card", "2026-12-21", "--budget", "0.001")
    first = dest / "2026-12-21 monday card"
    ok = code == 3 and (first / "_studio" / "manifest.json").is_file()
    job_record(home, env, slot, dest, first, "problem", "monday card", "2026-12-21")
    return base, home, env, dest, slot, first, ok, out


def swap_in(base, slot, other):
    """Card 1 out of the reader, another card in: it mounts at the same place under the same name."""
    shutil.move(str(slot), str(base / "card1-out"))
    shutil.move(str(other), str(slot))


def t9_checks(work):
    print("T9. Try again with another card in the reader starts nothing; with the same card it carries on")
    base, home, env, dest, slot, first, ok, out = stopped_backup(work, "t9")
    check("(card 1's backup stopped after its first file: a half-made folder, and a job that says 'problem')", ok, out[-500:])
    v = view(env)
    check("(the home card offers Try again)", v.get("state") == "problem" and bool(v.get("again")), str(v))
    manifest_before = (first / "_studio" / "manifest.json").read_bytes()
    card2 = base / "card2" / "EOS_DIGITAL"
    B.card_at(card2, [(D4.replace(day=5, hour=9), 4)], first_number=2001)
    swap_in(base, slot, card2)
    r = py(env, "import backup_popup as p\na = p.again()\nout({'ok': a.get('ok'), 'words': a.get('words')})")
    st = status(env)
    started = st.get("state") != "problem"
    check("card 2 is in the reader and Try again is pressed: nothing is started, and it says so in plain words "
          "(before: card 2 was quietly backed up as a new backup, and card 1's was never finished)",
          r.get("ok") is False and str(r.get("words") or "").startswith(OTHER_CARD) and not started, f"{r} {st.get('state')}")
    if started:
        wait(env)                   # (the scripts from before started a backup here: let it end before going on)
    check("... nothing of card 2 was copied, and card 1's half-made backup is as it was",
          not [n for n in photos_on(dest) if n.startswith("IMG_20")] and (first / "_studio" / "manifest.json").read_bytes() == manifest_before
          and sorted(x.name for x in dest.iterdir() if x.name != ".studio") == [first.name], str(sorted(x.name for x in dest.iterdir())))
    check("... the line holds no file path", "/" not in str(r.get("words") or "") and "\\" not in str(r.get("words") or ""), str(r))

    # what another_card answers, case by case (the stopped job's record read from the file, changed in memory only)
    ask = ("import json, backup_job as b\nrec = json.loads((b.HOME / 'backup-job.json').read_text(encoding='utf-8'))\np = rec['private']\n"
           "def said(change=None):\n    r = json.loads(json.dumps(rec))\n    b._ANOTHER.clear()\n    change and change(r['private'])\n    return b.another_card(r)\n")
    r = py(env, ask + "out({'whole': said(), 'old_job': said(lambda p: p.pop('made_from', None)),\n"
                      "     'no_key': said(lambda p: (p.pop('made_from', None), p.pop('card_key', None))),\n"
                      "     'nothing_copied': said(lambda p: p.update(session=p['session'] + ' not made')),\n"
                      "     'nothing_copied_old_job': said(lambda p: (p.update(session=p['session'] + ' not made'), p.pop('made_from', None))),\n"
                      "     'nothing_known': said(lambda p: (p.update(session=p['session'] + ' not made'), p.pop('made_from', None), p.pop('card_key', None))),\n"
                      "     'a_folder': said(lambda p: p.update(is_card=False, as_folder=True))})")
    check("another card is told from what the stopped backup had copied (its own records), with or without a key kept by the job",
          r.get("whole") is True and r.get("old_job") is True and r.get("no_key") is True, str(r))
    check("... or, when nothing was copied yet, from the card's key as the job kept it (a job stopped before this update too)",
          r.get("nothing_copied") is True and r.get("nothing_copied_old_job") is True, str(r))
    check("... a job that kept nothing and copied nothing can't be told, and a folder is never asked: both go on as before",
          r.get("nothing_known") is False and r.get("a_folder") is False, str(r))
    r = py(env, ask + "import cards\ncards.answers = lambda *a, **k: False\ncards.fingerprint = lambda *a: 1 / 0\nout({'quiet': said()})")
    check("... a card that does not answer is not waited for: can't tell, so nothing is refused", r.get("quiet") is False, str(r))

    # card 1 back in, with one photo taken since the stop: it is still that card, and its backup carries on
    shutil.move(str(slot), str(base / "card2-out"))
    shutil.move(str(base / "card1-out"), str(slot))
    B.card_at(slot, [(D4.replace(hour=11), 1)], first_number=1006, folder="DCIM/101CANON", housekeeping=False)
    r = py(env, ask + "out({'same': said(), 'old_job': said(lambda p: p.pop('made_from', None))})")
    check("the ordinary day: card 1 back in (even with a photo taken since) is that card", r == {"same": False, "old_job": False}, str(r))
    r = py(env, "import backup_popup as p\na = p.again()\nout({'ok': a.get('ok'), 'words': a.get('words')})")
    rec = json.loads((home / "backup-job.json").read_text(encoding="utf-8"))
    st = wait(env)
    check("... Try again starts, as the same backup carried on (the same name and day)",
          r.get("ok") is True and (rec.get("private") or {}).get("resume") == {"name": "monday card", "date": "2026-12-21"}, f"{r} {rec.get('private')}")
    have = photos_on(dest)
    check("... and finishes under that name: every photo of card 1 on the drive once, the new one too, none of card 2's",
          st.get("state") == "done" and st.get("backup") == "2026-12-21 monday card" and len(have) == 6 and len(set(have)) == 6
          and not [n for n in have if n.startswith("IMG_20")], f"{st.get('state')} {st.get('backup')} {st.get('line')} {have}")
    kept = (json.loads((home / "backup-job.json").read_text(encoding="utf-8")).get("private") or {}).get("made_from") or {}
    fp = fingerprint(env, slot)
    check("... the job keeps the card's key and, beside it, its listing", kept.get("key") == fp.get("key") and kept.get("listing") and kept.get("listing") == fp.get("listing"), f"{kept} {fp}")

    # Start pressed (not Try again) with another card in: a backup of its own, never "the stopped one carried on"
    base, home, env, dest, slot, first, ok, out = stopped_backup(work, "t9-start")
    manifest_before = (first / "_studio" / "manifest.json").read_bytes() if ok else b""
    card2 = base / "card2" / "EOS_DIGITAL"
    B.card_at(card2, [(D4.replace(day=5, hour=9), 4)], first_number=2001)
    swap_in(base, slot, card2)
    code, out = run("backup_job.py", "start", "--source", slot, "--dest", dest, env=env)
    rec = json.loads((home / "backup-job.json").read_text(encoding="utf-8"))
    st = wait(env)
    check("Start pressed for the card that is in (the way the refusal points to): it starts as a backup of its own, not as the stopped one carried on",
          ok and code == 0 and "resume" not in (rec.get("private") or {}), f"{code} {out[-200:]} {rec.get('private')}")
    have = photos_on(dest)
    check("... card 2 is backed up under a name of its own; card 1's half-made backup is untouched and none of its photos are mixed in",
          st.get("state") == "done" and st.get("backup") != first.name and len([n for n in have if n.startswith("IMG_20")]) == 4
          and (first / "_studio" / "manifest.json").read_bytes() == manifest_before, f"{st.get('state')} {st.get('backup')} {st.get('line')} {have}")


def t9_turned(work):
    """The same card of clips, its backup stopped after clips.py turned the copies upright (the records then hold the
    turned file's own hash, and the card's beside it)."""
    import hashlib
    base, home, env = world(work, "t9-turned")
    dest = base / "drives" / "G PAPA" / "CLIENT WORK"
    dest.mkdir()
    slot = add_card_slot(base)
    d = slot / "DCIM" / "100CANON"
    d.mkdir(parents=True)
    for i in range(3):
        (d / f"MVI_{i + 1:04}.MP4").write_bytes(b"clip%d" % i * 5000)
    code, out = run("backup.py", "--source", slot, "--dest", dest, "--name", "monday card", "--date", "2026-12-21", env=env)
    first = dest / "2026-12-21 monday card"
    man = first / "_studio" / "manifest.json"
    m = json.loads(man.read_text(encoding="utf-8"))
    for k, e in m["files"].items():
        raw = bytearray((first / k).read_bytes())
        raw[10:46] = b"R" * 36
        (first / k).write_bytes(bytes(raw))
        e.update(card_sha256=e["sha256"], sha256=hashlib.sha256(bytes(raw)).hexdigest(), turned=90)
    man.write_text(json.dumps(m), encoding="utf-8")
    job_record(home, env, slot, dest, first, "problem", "monday card", "2026-12-21")
    r = py(env, "import backup_job as b\nout({'other': b.another_card(json.loads((b.HOME / 'backup-job.json').read_text(encoding='utf-8')))})")
    check("the same card, its clips turned upright in the copy before the stop: that card, so Try again is not refused "
          "(before: \"The card in the reader isn't the one\")", code == 0 and r.get("other") is False, f"{code} {out[-200:]} {r}")
    (d / "MVI_0002.MP4").write_bytes(b"clipX" * 5000)
    (d / "MVI_0002.MP4").rename(d / "MVI_0009.MP4")
    r = py(env, "import backup_job as b\nout({'other': b.another_card(json.loads((b.HOME / 'backup-job.json').read_text(encoding='utf-8')))})")
    check("... another card of clips is still told apart", r.get("other") is True, str(r))


# ---------------------------------------------------------------- T4: the watchdog and one very large file

# A stand-in for night.py: three files to copy, one of them read back for SECONDS. MODE: "beat" (the copy's beat
# moves on every half second), "stuck" (the progress file is written again and again with the SAME beat), "silent".
STAND_IN = """
import json, os, sys, time
p, mode, secs = os.environ["STUDIO_BACKUP_PROGRESS"], os.environ["MODE"], float(os.environ["SECONDS"])
print("  dest: 1/3 files", flush=True)
end, beat = time.time() + secs, 7
def tell(b):
    with open(p + ".tmp", "w", encoding="utf-8") as f:
        f.write(json.dumps({"done": 1, "total": 3, "n": 1, "secs": 1.0, "last": None, "beat": b, "at": time.time()}))
    for _ in range(20):
        try:
            os.replace(p + ".tmp", p)
            return
        except OSError:
            time.sleep(0.05)
while time.time() < end:
    if mode != "silent":
        tell(beat)
        beat += mode == "beat"
    time.sleep(0.5)
print("  dest: 3/3 files", flush=True)
"""


def t4_checks(work):
    print("T4. One very large file being read back is not a card that has stopped answering")
    base, home, env = world(work, "t4")
    fake = base / "stand-in"
    fake.mkdir()
    (fake / "night.py").write_text(STAND_IN, encoding="utf-8")
    dest = base / "drives" / "G PAPA" / "CLIENT WORK"
    dest.mkdir()
    code = (f"import backup_job as b\nb.HERE = Path({str(fake)!r})\n"
            "rec = b.blank(state='running', step='copying')\n"
            f"rec['private'] = {{'source': {str(base)!r}, 'dest': {str(dest)!r}, 'name': 'x', 'date': '2026-12-21', 'session': {str(base / 'none')!r}}}\n"
            "saves = []\nreal = b.write\nb.write = lambda r: (saves.append(1), real(r))\n"
            "t0 = time.time()\ncode, why, tail = b.Job(rec).night()\n"
            "out({'code': code, 'secs': round(time.time() - t0, 1), 'done': rec['done'], 'total': rec['total'], 'saves': len(saves)})")

    def go(mode, seconds):
        return py(dict(env, STUDIO_BACKUP_JOB_QUIET_FOR_TESTS="4", MODE=mode, SECONDS=str(seconds)), code)
    a = go("beat", 10)
    check("a read-back two and a half times as long as the watchdog's limit, the copy saying it is at work: left to finish "
          "(before: stopped at the limit, and stopped again at every Try again)", a.get("code") == 0 and a.get("secs", 0) >= 9, str(a))
    check("... and the page's numbers are what they always were; the job's record is not saved again for a beat",
          (a.get("done"), a.get("total")) == (3, 3) and 0 < a.get("saves", 99) <= 5, str(a))
    b = go("stuck", 30)
    check("the same beat said again and again is nobody at work: stopped at the limit", b.get("code") == "quiet" and b.get("secs", 99) < 15, str(b))
    c = go("silent", 30)
    check("a copy that says nothing at all: stopped at the limit, as before", c.get("code") == "quiet" and c.get("secs", 99) < 15, str(c))

    long_ = py(env, "import backup_job as b\nw = b.OUR_WORDS\nwhole = dict(w, quiet=w['quiet'] + ' ' + w['quiet_chat'])\n"
                    "out([k for k in ('quiet', 'problem', 'problem_no_report', 'died', 'stopped', 'still_going', 'empty_card', 'empty_folder', 'cant_start') if len(whole[k]) > 300])")
    check("every line a stopped backup shows fits the home card whole (it is cut at 300 letters)", long_ == [], str(long_))

    # the stop that remains, with a real half-made backup under it: what it says, and that it is true
    slot = add_card_slot(base)
    B.card_at(slot, [(D4.replace(hour=9), 4)], first_number=1001)
    r = py(env, "import backup_job as b\nreal = b.Job.night\n"
                "def night(self, budget=None):\n    real(self, budget=0.001)\n    return 'quiet', [], []\n"
                "b.Job.night = night\n"
                f"rec = b.blank(state='running', step='copying', card='EOS_DIGITAL', drive='G PAPA', started=b.now(), private={{'pid': None, 'source': {str(slot)!r}, "
                f"'dest': {str(dest)!r}, 'second': None, 'shoot_name': 'Aurora', 'is_card': True, 'as_folder': False, 'with': None}})\n"
                "b.write(rec)\nb.Job(rec).run()\nout({'state': rec['state'], 'line': rec['line'], 'said': b.words(rec), 'shown': None})")
    v = view(env)
    line = str(r.get("line") or "")
    check("a backup the watchdog stopped says, after the words it always said, that the chat's \"backup now\" carries it on",
          line.startswith("Your memory card or your drive has stopped answering") and "backup now" in line, str(r))
    check("... and the home card shows the whole line, with Try again and no file path", v.get("head") == line and bool(v.get("again")) and str(work) not in line, str(v))
    args = next((json.loads(x[x.index("["):]) for x in r.get("said") or [] if "exactly these arguments" in x), None)
    check("... the chat is told exactly how that backup is carried on (the same card, place, name and day)",
          isinstance(args, list) and "--source" in args and "Aurora" in args and "--by-time" in args, str(r.get("said")))
    if args:
        half = photos_on(dest)
        code_, out = run("night.py", *args, env=env)
        check("... and doing that finishes it: every photo once, nothing copied into a second folder",
              0 < len(half) < 4 and code_ == 0 and photos_on(dest) == [f"IMG_{n}.JPG" for n in range(1001, 1005)], f"{half} {code_} {out[-600:]} {photos_on(dest)}")
        a = py(env, "import backup_popup as p\na = p.again()\nout({'ok': a.get('ok'), 'words': a.get('words')})")
        st = wait(env)
        check("... after which Try again on the home page ends at Done, with nothing copied again",
              a.get("ok") is True and st.get("state") == "done" and len(photos_on(dest)) == 4 and view(env).get("head") == DONE_HEAD, f"{a} {st.get('state')} {st.get('line')}")
    r = py(env, "import backup_job as b\nrec = json.loads((b.HOME / 'backup-job.json').read_text(encoding='utf-8'))\n"
                "out({'done': b.carry_on_args(rec), 'other': b.carry_on_args(dict(rec, state='problem', private=dict(rec['private'], stopped_quiet=None)))})")
    check("every other record says none of this", r == {"done": None, "other": None}, str(r))


# ---------------------------------------------------------------- T33: a chat backup waiting for the Assistant's look

WAITING = "This card's backup is waiting on the Assistant."


def t33_checks(work):
    print("T33. A chat backup waiting for the Assistant's look is not taken over by a start from the home page")
    base, home, env = world(work, "t33")
    drive = base / "drives" / "G PAPA"
    slot = add_card_slot(base)
    B.card_at(slot, [(D4.replace(hour=9), 4), (D4.replace(hour=11), 3)], first_number=1001)
    chat = ["--source", slot, "--dest", drive, "--name", "monday card", "--date", "2026-12-21"]
    code, out = run("night.py", *chat, env=env)
    session = drive / "2026-12-21 monday card"
    st = session / "_studio"
    check("(the chat's backup copied the card and stopped for the look)", code == 4 and (st / "groups.json").is_file(), f"{code} {out[-400:]}")
    note = home / "backup-waiting.json"
    # (night.py leaves the note itself once the copy lane's half is in; said again here it is still one note)
    r = py(env, f"import backup_lock as b\nout([b.note_waiting({str(st)!r}, {str(slot)!r}), b.note_waiting({str(st)!r}, {str(slot)!r}), len(b.waiting())])")
    check("the note is left as the chat stops for the look, once however often it is said", r == [True, True, 1] and note.is_file(), str(r))
    before = sorted(str(p.relative_to(drive)) for p in drive.rglob("*"))
    code, out = run("backup_job.py", "start", "--source", slot, "--dest", drive, env=env)
    started = code == 0
    check("a start from a page for that very card: nothing is started, and it says how to carry on "
          "(before: a second backup of the card took the waiting one over)", code == 2 and WAITING in out and "backup now" in out and str(work) not in out, f"{code} {out[-300:]}")
    if started:
        wait(env)
    press = ("import backup_popup as p\ncard = p.the_card()\n"
             "try:\n    a = p.start({'source': 'card', 'card': card['name'], 'dest': {'d': next(i for i, d in enumerate(p.drive_rows()) if d['name'] == 'G PAPA'), 'name': 'G PAPA', 'path': []}, 'shoot_name': ''})\n"
             "except p.Refused as e:\n    a = {'refused': str(e)}\nout({k: a.get(k) for k in ('ok', 'waiting', 'words', 'refused')})")
    r = py(env, press)
    check("... Start in the Back up a card box says the same", r.get("ok") is False and r.get("waiting") is True and str(r.get("words")).startswith(WAITING), str(r))
    check("... nothing on the drive changed, no job was recorded, and where backups go was not saved",
          sorted(str(p.relative_to(drive)) for p in drive.rglob("*")) == before and not (home / "backup-job.json").exists() and not (home / "studio.json").exists(),
          str(sorted(x.name for x in home.iterdir())))

    ask = "import backup_job as b, backup_lock as l\n"
    asked = f"b.waiting_on_assistant({str(slot)!r})"
    check("(asked by itself: waiting)", py(env, ask + f"out({asked})") is True)
    text = note.read_text(encoding="utf-8")
    old = json.loads(text)
    old["waiting"][0]["at"] = (datetime.now() - timedelta(minutes=31)).isoformat(timespec="seconds")
    note.write_text(json.dumps(old), encoding="utf-8")
    check("a note more than half an hour old is ignored: the page finishes the backup itself, as it always did", py(env, ask + f"out({asked})") is False)
    note.write_text(text[: len(text) // 2], encoding="utf-8")
    check("a note that can't be read holds nothing up", py(env, ask + f"out({asked})") is False)
    note.write_text(text, encoding="utf-8")
    other = base / "card2" / "EOS_DIGITAL"
    B.card_at(other, [(D4.replace(day=5, hour=9), 4)], first_number=2001)
    swap_in(base, slot, other)
    check("another card at the same place under the same name is not the waiting one", py(env, ask + f"out({asked})") is False)
    shutil.move(str(slot), str(other))
    shutil.move(str(base / "card1-out"), str(slot))
    os.rename(session, base / "put away")
    check("a backup that is no longer where it stopped is not waiting", py(env, ask + f"out({asked})") is False)
    os.rename(base / "put away", session)
    check("(and with everything back: waiting)", py(env, ask + f"out({asked})") is True)

    # card 2 of the day, in the same reader under the same name: its own backup never takes card 1's note away
    sess2 = base / "sess2" / "_studio"
    sess2.mkdir(parents=True)
    swap_in(base, slot, other)
    r = py(env, f"import backup_lock as b\nout([b.clear_waiting({str(sess2)!r}, {str(slot)!r}), b.clear_waiting({str(sess2)!r}), b.clear_waiting(None, {str(slot)!r}), b.clear_waiting({str(slot)!r}), len(b.waiting())])")
    check("card 2 in the same reader, backed up from the chat: card 1's note stays (before: it was taken away with the path)", r == [0, 0, 0, 0, 1], str(r))
    shutil.move(str(slot), str(other))
    shutil.move(str(base / "card1-out"), str(slot))
    check("(card 1 back in: still waiting)", py(env, ask + f"out({asked})") is True)
    r = py(env, f"import backup_lock as b\na = b.clear_waiting(None, {str(slot)!r})\nb.note_waiting({str(st)!r}, {str(slot)!r})\nout([a, len(b.waiting())])")
    check("the card alone handed over, and it is that card: its note goes", r == [1, 1], str(r))

    groups = [g["id"] for g in json.loads((st / "groups.json").read_text(encoding="utf-8"))["groups"]]
    names = ["Beach", "Palms"]
    (st / "shoots.json").write_text(json.dumps({"decided_by": "test", "shoots": [
        {"id": f"s{i + 1}", "suggested": names[min(i, 1)], "groups": [g], "photos": 1, "recap": "x", "why": "t"} for i, g in enumerate(groups)]}), encoding="utf-8")
    r = py(env, f"import backup_lock as b\nout([b.clear_waiting({str(st)!r}), b.clear_waiting({str(st)!r}), b.waiting(), b.WAITING.exists()])")
    check("carrying it on takes the note away; doing it twice is harmless", r == [1, 0, [], False], str(r))
    check("... and the card can be started from a page again", py(env, ask + f"out({asked})") is False)
    code, out = run("night.py", *chat, "--no-peeks", env=env)
    check("the chat carries its own backup on, with the names it gave: nothing was taken over",
          code == 0 and any("Beach" in x.name for x in drive.iterdir()) and any("Palms" in x.name for x in drive.iterdir()) and len(photos_on(drive)) == 7,
          f"{code} {out[-400:]} {sorted(x.name for x in drive.iterdir())}")
    r = py(env, "import backup_job as b\nimport cards\ncards.fingerprint = cards.answers = lambda *a, **k: 1 / 0\n" + f"out({asked})")
    check("the ordinary day, no note: the card is not even looked at", r is False, str(r))


# ---------------------------------------------------------------- N2: which card is safe to format

LOOK = ("import backup_popup as p\ndef v():\n    p._CARD_KEYS.clear()\n    x = p.job_view()\n"
        "    return {'safe': x.get('safe_format'), 'other': x.get('other_card', False), 'which': x.get('which_card'), 'head': x.get('head'), 'box': p.card_box(x)}\n")


def done_backup(work, name):
    """One card backed up by the page's own job, Done, and still in the reader."""
    base, home, env = world(work, name)
    slot = add_card_slot(base)
    B.card_at(slot, [(D4.replace(hour=9), 4)], first_number=1001)
    dest = base / "drives" / "G PAPA" / "CLIENT WORK"
    dest.mkdir()
    code, out = run("backup_job.py", "start", "--source", slot, "--dest", dest, env=env)
    return base, home, env, slot, dest, wait(env)


def n2_checks(work):
    print("N2. With more than one card in, Done says which card is safe to format")
    base, home, env, slot, dest, st = done_backup(work, "n2")
    check("(a card backed up from the page)", st.get("state") == "done", str(st))
    one = py(env, LOOK + "out(v())")
    check("the ordinary day, one card in: her Done words, safe to format, nothing added",
          one.get("safe") is True and one.get("which") is None and one.get("head") == DONE_HEAD and "bkwhich" not in str(one.get("box")), str(one))
    second = add_card_slot(base, "EOS_DIGITAL 1")
    B.card_at(second, [(D4.replace(day=5, hour=9), 5)], first_number=2001)
    two = py(env, LOOK + "out(v())")
    check("two cards in: still safe to format, and our line names the card that was backed up (before: nothing said which)",
          two.get("safe") is True and two.get("which") == "That is the card called EOS_DIGITAL. The other card was not part of this backup.", str(two))
    check("... on the home card as the server draws it, too", str(two.get("which")) in str(two.get("box")), str(two))
    # the cards the other way round in the computer's own list: the page looks at every card, not only the first
    rows = json.loads((base / "drives.json").read_text(encoding="utf-8"))
    (base / "drives.json").write_text(json.dumps(rows[:-2] + [rows[-1], rows[-2]]), encoding="utf-8")
    r = py(env, LOOK + "out(v())")
    check("... whichever of them the computer lists first", r.get("safe") is True and r.get("other") is False and "called EOS_DIGITAL." in str(r.get("which")), str(r))
    (base / "drives.json").write_text(json.dumps(rows), encoding="utf-8")
    third = add_card_slot(base, "NIKON")
    B.card_at(third, [(D4.replace(day=6, hour=9), 2)], first_number=3001)
    r = py(env, LOOK + "out(v())")
    check("three cards in: \"the other cards\"", r.get("safe") is True and "The other cards were not" in str(r.get("which")), str(r))
    (base / "drives.json").write_text(json.dumps(rows), encoding="utf-8")

    forget = ("rec = p.job_record()\nrec['private'] = dict(rec['private'], card_key=None, made_from=None)\np.job_record = lambda: rec\n")
    r = py(env, LOOK + forget + "out(v())")
    check("two cards in and the job kept nothing to know its card by: it says it can't tell, and never \"safe to format\"",
          r.get("safe") is False and "can't tell which one" in str(r.get("which")) and "safe to format" not in str(r.get("box")), str(r))
    os.rename(slot, base / "card1-out")
    os.rename(second, slot)
    (base / "drives.json").write_text(json.dumps(rows[:-1]), encoding="utf-8")
    r = py(env, LOOK + forget + "out(v())")
    check("one card in and it can't be told whether it is that card: it says so (before: \"safe to format\", over a card nobody had backed up)",
          r.get("safe") is False and "can't tell whether" in str(r.get("which")) and r.get("head") == DONE_HEAD, str(r))
    r = py(env, LOOK + forget + "rec['private'].pop('card_key')\nout(v())")
    check("... a record from before the job noted its card at all reads as it always did", r.get("safe") is True and r.get("which") is None, str(r))
    r = py(env, LOOK + "import cards\ndef no(*a):\n    raise OSError('quiet')\ncards.fingerprint = no\nout(v())")
    check("... the same when the card in the reader can't be read just now", r.get("safe") is False and "can't tell whether" in str(r.get("which")), str(r))
    r = py(env, "import backup_popup as p, cards\np.UNSURE_SECONDS = 0.2\ntook = []\nreal = cards.fingerprint\n"
                "cards.fingerprint = lambda c: (took.append(1), dict(real(c), partial=True))[1]\n"
                "a = p.job_view().get('which_card')\np.job_view()\nn = len(took)\ntime.sleep(0.4)\ncards.fingerprint = real\nout([bool(a), n, p.job_view().get('other_card')])")
    check("a card that would not list whole for a moment: can't tell, and once it reads again it is known again", r == [True, 1, True], str(r))
    r = py(env, LOOK + "out(v())")
    check("another card alone in the reader: as since Nov 23, no format line and no line of ours", r.get("safe") is False and r.get("other") is True and r.get("which") is None, str(r))
    os.rename(slot, base / "card2-out")
    r = py(env, LOOK + forget + "out(v())")
    check("no card in at all: her words, nothing added", r.get("safe") is True and r.get("which") is None, str(r))
    os.rename(base / "card1-out", slot)
    r = py(env, LOOK + "out(v())")
    check("the card back in by itself: exactly what it said at first", r == one, f"{r}\n{one}")


# ---------------------------------------------------------------- N7: See the report, only when there is one

def stopped_with(work, name, report):
    """A page backup that stopped with a problem after copying: its records there, with or without a report."""
    base, home, env = world(work, name)
    slot = add_card_slot(base)
    B.card_at(slot, [(D4.replace(hour=9), 3)], first_number=1001)
    dest = base / "drives" / "G PAPA" / "CLIENT WORK"
    dest.mkdir()
    night(env, slot, dest, "monday card", "2026-12-21", "--budget", "0.001")
    session = dest / "2026-12-21 monday card"
    rec = job_record(home, env, slot, dest, session, "problem", "monday card", "2026-12-21")
    rec["records"] = str(session / "_studio")
    (home / "backup-job.json").write_text(json.dumps(rec), encoding="utf-8")
    (session / "_studio" / "report.html").unlink() if (session / "_studio" / "report.html").exists() else None
    if report:
        (session / "_studio" / "report.html").write_text("<!doctype html><title>report</title>", encoding="utf-8")
    return base, home, env, slot, dest, session


def n7_checks(work):
    print("N7. See the report is offered only when there is a report")
    end = ("import backup_job as b\nb.Job.night = lambda self, budget=None: (1, [], [])\n"
           "b.facts_of = lambda p, road=None: (Path(p['records']), 'monday card', None, None, None)\n"
           "rec = json.loads((b.HOME / 'backup-job.json').read_text(encoding='utf-8'))\nrec['private']['records'] = rec['records']\n"
           "b.Job(rec).run()\nout({'line': rec['line'], 'said': b.words(rec)})")
    base, home, env, slot, dest, session = stopped_with(work, "n7-none", False)
    v = view(env)
    check("a stop that left no report: Try again alone (before: See the report, which opened nothing)", v.get("link") is None and bool(v.get("again")), str(v))
    r = py(env, end)
    check("... the job's own words don't point at one either", "See the report" not in str(r.get("line")) and "Try again" in str(r.get("line")), str(r))
    check("... and the chat is told that none was written", any("no report was written" in x for x in r.get("said") or []), str(r))
    os.rename(base / "drives" / "G PAPA", base / "unplugged")
    said = run("backup_job.py", "status", "--words", env=env)[1]
    check("... with the drive unplugged nothing is claimed about a report", "no report was written" not in said, said)
    base, home, env, slot, dest, session = stopped_with(work, "n7-there", True)
    v = view(env)
    check("the ordinary stop, with a report: See the report beside Try again, as before", (v.get("link") or {}).get("words") == "See the report" and bool(v.get("again")), str(v))
    r = py(env, end)
    check("... in the same words as before", r.get("line") == "The backup stopped with a problem. Nothing on your card was changed. See the report for what it found."
          and any(x.startswith("Its records (for the report):") for x in r.get("said") or []), str(r))


# ---------------------------------------------------------------- halves of other lanes' entries

UNLISTED = "Keep the card: not everything on it could be read."
# A folder that will not list, the same on every computer: the listing itself answers with an error.
NO_LIST = ("def shut(name):\n    real = os.scandir\n    def scandir(p='.'):\n        if str(p).rstrip('/\\\\').endswith(name):\n"
           "            raise OSError(5, 'Input/output error', str(p))\n        return real(p)\n    os.scandir = scandir\n    return real\n")


def scripts_with_night(base, body):
    """A copy of the scripts under test with a pretend night.py in it (the real one beside it as night_real.py)."""
    d = base / "skills" / "studio-manager" / "scripts"
    shutil.copytree(str(SCRIPTS), str(d), ignore=shutil.ignore_patterns("__pycache__"))
    os.rename(d / "night.py", d / "night_real.py")
    (d / "night.py").write_text("import json, subprocess, sys\nfrom pathlib import Path\nHERE = Path(__file__).resolve().parent\n"
                              "if __name__ != '__main__':      # imported by the job for a word or two: the real one\n"
                              "    import night_real\n    sys.modules[__name__] = night_real\nelse:\n"
                              + "".join("    " + x + "\n" for x in body.splitlines()), encoding="utf-8")
    return d


def run_in(d, script, *args, env=None):
    r = subprocess.run([sys.executable, str(d / script), *map(str, args)], capture_output=True, encoding="utf-8", errors="replace",
                       env=t.child_env(env), timeout=600)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def set_rows(base, **by_name):
    """Give drives of the pretend list their own ID, path or name: set_rows(base, **{"G PAPA": {"id": "A"}})."""
    f = base / "drives.json"
    rows = json.loads(f.read_text(encoding="utf-8"))
    for row in rows:
        row.update(by_name.get(row["name"], {}))
    f.write_text(json.dumps(rows), encoding="utf-8")


def d6_checks(work):
    print("D6. A card with a folder that would not list is never \"already safe\", ejected as safe, or \"safe to format\"")
    base, home, env = world(work, "d6")
    card = base / "card" / "EOS_DIGITAL"
    B.card_at(card, [(D4.replace(hour=9), 3)], first_number=1001)
    B.card_at(card, [(D4.replace(hour=11), 3)], first_number=2001, folder="DCIM/101CANON", housekeeping=False)
    sess = base / "sess" / "monday"
    (sess / "_studio").mkdir(parents=True)
    r = py(env, NO_LIST + f"import cards\nc = {str(card)!r}\nwhole = cards.fingerprint(c)\nreal = shut('101CANON')\npart = cards.fingerprint(c)\n"
           f"got = cards.register(c, {str(sess)!r})\nn = len(cards.load()['cards'])\nos.scandir = real\ncards.register(c, {str(sess)!r})\n"
           "out({'whole': 'partial' in whole, 'part': part.get('partial'), 'got': bool(got), 'n': n, 'after': len(cards.load()['cards'])})")
    check("a card that lists whole carries no mark at all, one with a shut folder says partial", r.get("whole") is False and r.get("part") is True, str(r))
    check("... it is not put in the card list (the backup is not stopped by that); listing whole again, it is", r.get("got") is True and r.get("n") == 0 and r.get("after") == 1, str(r))
    one = "DCIM/100CANON/IMG_1001.JPG"
    (sess / one).parent.mkdir(parents=True)
    (sess / one).write_bytes((card / one).read_bytes())     # (its one photo is on the drive: since B3 the look is for that too)
    m = {"files": {one: {"size": (card / one).stat().st_size, "dest": {"ok": True}}}, "problems": []}
    (sess / "_studio" / "manifest.json").write_text(json.dumps(m), encoding="utf-8")
    ask = f"import eject_card\nout({{'ok': eject_card.backed_up({str(card)!r})}})"
    r = py(env, ask)
    check("Eject my card, the ordinary day: backed up", r.get("ok") is True, str(r))
    check("... with a folder that won't list: not backed up", py(env, NO_LIST + "shut('101CANON')\n" + ask).get("ok") is False)
    held = "import night\nnight.held_backup = lambda root, studio, card=None: (%r, 1)\n"
    check("... its copies on the drive known to be damaged by now (the copy lane's look): not backed up", py(env, held % "damaged" + ask).get("ok") is False)
    check("... or some of them not there any more (B3): not backed up", py(env, held % "gone" + ask).get("ok") is False)
    check("... any other answer of that look changes nothing", all(py(env, held % x + ask).get("ok") is True for x in ("safe", "join", "cant-tell")))
    (sess / "_studio" / "manifest.json").write_text(json.dumps(dict(m, unlisted=["DCIM/101CANON"])), encoding="utf-8")
    check("... and when the backup itself says a folder would not list: not backed up", py(env, ask).get("ok") is False)

    base, home, env, slot, dest, st = done_backup(work, "d6-done")
    v = view(env)
    check("(the ordinary Done)", v.get("head") == DONE_HEAD and v.get("safe_format") is True, str(v))
    rec = json.loads((home / "backup-job.json").read_text(encoding="utf-8"))
    man = Path(rec["records"]) / "manifest.json"
    was = man.read_bytes()
    man.write_text(json.dumps(dict(json.loads(was.decode("utf-8")), unlisted=[])), encoding="utf-8")
    check("... an empty list of unlisted folders changes nothing", view(env) == v, str(view(env)))
    man.write_text(json.dumps(dict(json.loads(was.decode("utf-8")), unlisted=["DCIM/101CANON"])), encoding="utf-8")
    u = view(env)
    check("a finished backup with an unlisted folder: \"Keep the card\", See the report, never safe to format, never every photo checked",
          u.get("head") == "Done." and u.get("sub") == UNLISTED and not u.get("safe_format") and not u.get("checked") and (u.get("link") or {}).get("words") == "See the report", str(u))
    box = py(env, "import backup_popup as p\nout({'b': p.card_box(p.job_view())})")
    check("... the card drawn by the server says it too", UNLISTED in str(box.get("b")) and "afe to format" not in str(box.get("b")), str(box))
    rows = py(env, "import backups_page as b\nd = b.data()\nout([{k: r.get(k) for k in ('checked', 'unlisted')} for r in d['rows']])")
    check("Your backups: the row says keep the card, not \"Every photo checked\"", isinstance(rows, list) and rows and all(x["checked"] is None and x["unlisted"] == UNLISTED for x in rows), str(rows))
    man.write_bytes(was)
    rows = py(env, "import backups_page as b\nd = b.data()\nout([{'c': r.get('checked'), 'k': sorted(r)} for r in d['rows']])")
    check("... an ordinary row is what it was, with no new field", isinstance(rows, list) and rows and all(x["c"] is True and "unlisted" not in x["k"] and "second_gone" not in x["k"] for x in rows), str(rows))

    # a folder of theirs with photos that were only in iCloud (the backup's "not_here", D13)
    base, home, env = world(work, "d6-cloud")
    src = base / "Exports"
    B.card_at(src, [(D4.replace(hour=9), 3)], first_number=1001, folder="set", housekeeping=False)
    dest = base / "drives" / "G PAPA" / "CLIENT WORK"
    dest.mkdir()
    run("backup_job.py", "start", "--source", src, "--dest", dest, "--as-folder", env=env)
    st = wait(env)
    v = view(env)
    check("(a folder backed up whole: her Done words)", v.get("head") == DONE_HEAD and v.get("checked") is True, f"{st} {v}")
    man = Path(st["records"]) / "manifest.json"
    man.write_text(json.dumps(dict(json.loads(man.read_text(encoding="utf-8")), not_here=["set/IMG_1009.JPG"])), encoding="utf-8")
    v = view(env)
    line = "Not everything in the folder could be read. The report names what was left out."
    check("photos left in iCloud: never \"Every photo checked\"; it says so and points at the report",
          v.get("head") == "Done." and v.get("sub") == line and not v.get("checked") and (v.get("link") or {}).get("words") == "See the report", str(v))
    rows = py(env, "import backups_page as b\nout([r.get('checked') for r in b.data()['rows']])")
    check("... nor on Your backups", rows == [None], str(rows))

    # the job itself, told by night.py's line
    base, home, env = world(work, "d6-job")
    d = scripts_with_night(base, "r = subprocess.run([sys.executable, str(HERE / 'night_real.py'), *sys.argv[1:]])\n"
                                 "print('Keep the card: not everything on it could be read (1 folder).')\nsys.exit(r.returncode)\n")
    slot = add_card_slot(base)
    B.card_at(slot, [(D4.replace(hour=9), 3)], first_number=1001)
    dest = base / "drives" / "G PAPA" / "CLIENT WORK"
    dest.mkdir()
    run_in(d, "backup_job.py", "start", "--source", slot, "--dest", dest, env=env)
    st = wait(env)
    v = view(env)
    check("night.py ends with that line: the job is finished and the card says keep the card", st.get("state") == "done" and v.get("sub") == UNLISTED and not v.get("safe_format"), f"{st} {v}")
    check("... and the chat is told the same", UNLISTED in run("backup_job.py", "status", "--words", env=env)[1])


def says_checks(work):
    print("D8, D17, T34. What night.py says about a backup is what the home card says, never a Done")
    base, home, env = world(work, "says")
    same = py(env, "import backup_job, night\nout({'mine': backup_job.SAYS, 'its': getattr(night, 'SAYS', None)})")
    check("the six lines start here as they do in night.py (when night.py has them)",
          len(same.get("mine") or {}) == 6 and (same.get("its") is None or sorted(same["mine"].values()) == sorted(same["its"].values())), str(same))
    slot = add_card_slot(base)
    B.card_at(slot, [(D4.replace(hour=9), 3)], first_number=1001)
    dest = base / "drives" / "G PAPA" / "CLIENT WORK"
    dest.mkdir()
    said = base / "say.json"
    d = scripts_with_night(base, f"line, code = json.loads(Path({str(said)!r}).read_text(encoding='utf-8'))\nprint(line, flush=True)\nsys.exit(code)\n")
    for what, line, code, again in (
            ("damaged copies (D8, exit 0)", "This card was backed up, but 3 of its copies are damaged now. Keep the card, and ask the Assistant.", 0, False),
            ("can't tell (D17, exit 2)", "I can't tell whether this card is already backed up. Plug the photo drive in and try again.", 2, True),
            ("a join has to finish (T34, exit 2)", "STOP: A rename or join of this backup has to finish first. Ask the Assistant to finish it.", 2, True)):
        said.write_text(json.dumps([line, code]), encoding="utf-8")
        run_in(d, "backup_job.py", "start", "--source", slot, "--dest", dest, env=env)
        st = wait(env)
        v = view(env)
        words = line.replace("STOP: ", "")
        check(f"{what}: the home card says that very line", st.get("state") == "problem" and v.get("head") == words, f"{st} {v}")
        check("... never Done, never every photo checked, never safe to format", "Done" not in str(v.get("head")) and not v.get("checked") and not v.get("safe_format"), str(v))
        check("... " + ("with Try again" if again else "and no Try again, which would only say it again"), bool(v.get("again")) is again, str(v))


def t5_checks(work):
    print("T5. A drive they said is theirs is not a memory card")
    base, home, env = world(work, "t5")
    slot = add_card_slot(base, "SHOOTS")
    B.card_at(slot, [(D4.replace(hour=9), 2)], first_number=1001)
    set_rows(base, SHOOTS={"id": "MINE-1"})
    ask = (f"import backup_popup as p, eject_card\nos.path.ismount = lambda x: str(x) == {str(slot)!r}\n"
           f"out({{'cards': [c['name'] for c in p.cards_now()], 'card': eject_card.is_card({str(slot)!r})}})")
    check("a drive with camera folders, nothing said about it: a card, as before", py(env, ask) == {"cards": ["SHOOTS"], "card": True}, str(py(env, ask)))
    r = py(env, f"import studio_file\nout({{'ok': studio_file.mark_mine({str(slot)!r})}})")
    got = py(env, ask)
    check("marked as theirs: not in the box's cards, and never ejected as a card", r.get("ok") is True and got == {"cards": [], "card": False}, f"{r} {got}")
    set_rows(base, SHOOTS={"id": "ANOTHER"})
    check("... another card in that very slot is still a card", py(env, ask) == {"cards": ["SHOOTS"], "card": True})


def t6_checks(work):
    print("T6. A backup is found on its own drive when the drive comes back under another name")
    base, home, env = world(work, "t6")
    set_rows(base, **{"G PAPA": {"id": "PHOTO"}, "LaCie": {"id": "OTHER"}})
    drive, moved = base / "drives" / "G PAPA", base / "drives" / "G PAPA 1"
    dest = drive / "CLIENT WORK"
    dest.mkdir()
    card = base / "card" / "EOS_DIGITAL"
    B.card_at(card, [(D4.replace(hour=9), 3)], first_number=1001)
    code, out = night(env, card, dest, "monday card", "2026-12-21")
    led = home / "cards.json"
    held = [s for e in json.loads(led.read_text(encoding="utf-8"))["cards"].values() for s in e["sessions"]]
    check("a backup's row notes its drive's own ID", code == 0 and len(held) == 1 and (held[0].get("drive") or {}).get("id") == "PHOTO", str(held))
    known = f"import cards\nfp, h = cards.check({str(card)!r})\nout({{'held': bool(h)}})"
    check("(at the same name: known)", py(env, known).get("held") is True)
    os.rename(drive, moved)
    set_rows(base, **{"G PAPA": {"path": str(moved), "name": "G PAPA 1", "shown": "G PAPA 1"}})
    before = led.read_bytes()
    check("the drive under another name: the card is still known (before: \"new\", copied again)", py(env, known).get("held") is True)
    check("... looking changed nothing in the list", led.read_bytes() == before)
    drive.mkdir()
    (base / "drives.json").write_text(json.dumps(json.loads((base / "drives.json").read_text(encoding="utf-8")) + [
        {"path": str(drive), "name": "G PAPA", "shown": "G PAPA", "total": 4 * GB, "free": 2 * GB, "system": False, "removable": False, "id": "STRANGER"}]), encoding="utf-8")
    check("... also with a stranger's drive at the old path", py(env, known).get("held") is True)
    shutil.copytree(str(moved), str(drive), dirs_exist_ok=True)
    set_rows(base, **{"G PAPA 1": {"id": None, "path": str(base / "nowhere")}})
    check("its own drive away and another drive at the old path: not known by that path's word", py(env, known).get("held") is False)
    # a list from before: no note, reads as it did, and gets its note the next time a card is put in the list
    base, home, env = world(work, "t6-old")
    dest = base / "drives" / "G PAPA" / "CLIENT WORK"
    dest.mkdir()
    led = home / "cards.json"
    night(env, card, dest, "monday card", "2026-12-21")
    d = json.loads(led.read_text(encoding="utf-8"))
    check("a drive with no ID of its own: no new field in the row, the list as it always was", all("drive" not in s for e in d["cards"].values() for s in e["sessions"]), str(d)[:300])
    set_rows(base, **{"G PAPA": {"id": "PHOTO"}})
    was = led.read_bytes()
    check("... that older row is known as before, and a look writes nothing", py(env, known).get("held") is True and led.read_bytes() == was)
    card_b = base / "cardB" / "EOS_DIGITAL"
    B.card_at(card_b, [(D4.replace(day=5, hour=9), 3)], first_number=2001)
    night(env, card_b, dest, "tuesday card", "2026-12-22")
    rows = [s for e in json.loads(led.read_text(encoding="utf-8"))["cards"].values() for s in e["sessions"]]
    check("... and gets its note when the next card is put in the list", len(rows) == 2 and all((s.get("drive") or {}).get("id") == "PHOTO" for s in rows), str(rows))
    # Your backups finds a queue row's records the same way
    r = py(env, "import backups_page as b, home_base, where\nseen = []\nhome_base.records_of = lambda s: seen.append(s) or Path(s)\n"
                f"p = {str(dest)!r}\nn = where.drive_note(p)\nb._records_of({{'studio': p}})\nb._records_of({{'studio': p, 'drive': n}})\n"
                "gone = p.replace('G PAPA', 'G PAPA 9')\nb._records_of({'studio': gone, 'drive': n})\nb._records_of({'studio': gone})\n"
                "out({'same': [x == p for x in seen[:3]], 'plain': seen[3] == gone})")
    check("Your backups: a row with a note is looked for on its own drive, one without reads as it did", r.get("same") == [True, True, True] and r.get("plain") is True, str(r))


ASK = ("import backup_popup as p, studio_file\ndef go(body):\n    try:\n        x = p.start(body)\n    except p.Refused as r:\n        x = {'ok': False, 'words': r.words}\n"
       "    return {'ok': x.get('ok'), 'words': x.get('words')}\n"
       "class M:\n    OUR_WORDS = {}\n    calls = []\n    def start(self, source, dest, **k):\n        self.calls.append(str(dest))\n        return {'ok': True}\n"
       "m = M()\np.job_module = lambda: m\n")


def t8_checks(work):
    print("T8. Start on the saved drive, not picked again this time")
    base, home, env = world(work, "t8")
    set_rows(base, **{"G PAPA": {"id": "PHOTO"}, "LaCie": {"id": "OTHER"}})
    slot = add_card_slot(base)
    B.card_at(slot, [(D4.replace(hour=9), 2)], first_number=1001)
    drive = base / "drives" / "G PAPA"
    dest = drive / "CLIENT WORK"
    dest.mkdir()
    r = py(env, f"import studio_file\nout({{'r': bool(studio_file.set_backup_place({str(dest)!r}))}})")
    saved = "b = {'source': 'card', 'card': 'EOS_DIGITAL', 'dest': {'saved': True}}\n"
    r = py(env, ASK + saved + "out({'r': go(b), 'calls': m.calls})")
    check("the ordinary day: Start goes to the saved folder", r.get("r", {}).get("ok") is True and r.get("calls") == [str(dest)], str(r))
    sj = home / "studio.json"
    # the very same drive, under another name
    moved = base / "drives" / "G PAPA 1"
    os.rename(drive, moved)
    set_rows(base, **{"G PAPA": {"path": str(moved), "name": "G PAPA 1", "shown": "G PAPA 1"}})
    was = sj.read_bytes()
    if WINDOWS:
        skip("the saved drive under another name, through the box", "a PC finds a drive by its letter, and these pretend drives are all folders on C: "
             "(played with letters in drive_safety_foundation_check.py, a_pc_and_its_letters)")
        py(env, f"import studio_file\nout(studio_file.set_backup_place({str(moved / 'CLIENT WORK')!r}, picked=True))")
    else:
        r = py(env, "import backup_popup as p\ns = p.state()\nout({'here': (s.get('saved') or {}).get('here'), 'first': s.get('first')})")
        check("the saved drive under another name: the box finds it, and looking saves nothing", r == {"here": True, "first": False} and sj.read_bytes() == was, str(r))
        r = py(env, ASK + saved + "out({'r': go(b), 'calls': m.calls, 'file': studio_file.load()['drives']['session']})")
        check("... Start goes to that drive, and the Studio File follows it", r.get("r", {}).get("ok") is True and r.get("calls") == [str(moved / "CLIENT WORK")] and r.get("file") == r["calls"][0], str(r))
    # another drive in its place, the saved one not plugged in
    set_rows(base, **{"G PAPA 1": {"id": "STRANGER"}})
    was = sj.read_bytes()
    r = py(env, ASK + saved + "out({'r': go(b), 'calls': m.calls, 'words': studio_file.drive_today(studio_file.load()['drives'], 'session')['words']})")
    check("another drive at the saved path: nothing is started, and the drive's own words are said (before: it was filled)",
          r.get("r", {}).get("ok") is False and r.get("calls") == [] and r.get("words") and r["r"]["words"] == r["words"] and sj.read_bytes() == was, str(r))
    r = py(env, ASK + "d = next(i for i, x in enumerate(p.drive_rows()) if x['name'] == 'G PAPA 1')\n"
           "b = {'source': 'card', 'card': 'EOS_DIGITAL', 'dest': {'d': d, 'name': p.drive_rows()[d]['name'], 'path': ['CLIENT WORK']}}\n"
           "x = go(b)\nout({'r': x, 'calls': m.calls, 'id': studio_file.load()['drives'].get('session_id')})")
    check("... picking that drive in the box is their yes: it starts, and that drive is on file from now on",
          r.get("r", {}).get("ok") is True and r.get("calls") == [str(moved / "CLIENT WORK")] and r.get("id") == "STRANGER", str(r))
    # Try again, after where backups go was changed: the stopped backup's own drive is what counts
    b2, h2, e2 = world(work, "t8-again")
    set_rows(b2, **{"G PAPA": {"id": "PHOTO"}, "LaCie": {"id": "OTHER"}})
    s2 = add_card_slot(b2)
    B.card_at(s2, [(D4.replace(hour=9), 2)], first_number=1001)
    top = b2 / "drives" / "G PAPA"
    run("backup_job.py", "start", "--source", s2, "--dest", top, env=e2)
    wait(e2)
    f = h2 / "backup-job.json"
    j = json.loads(f.read_text(encoding="utf-8"))
    f.write_text(json.dumps(dict(j, state="problem", line="Stopped.")), encoding="utf-8")
    py(e2, f"import studio_file\nout(studio_file.set_backup_place({str(b2 / 'drives' / 'LaCie')!r}, picked=True))")
    again = "import backup_popup as p\nx = p.again()\nout([x.get('ok'), x.get('words')])"
    shutil.move(str(top), str(b2 / "unplugged"))
    top.mkdir()
    set_rows(b2, **{"G PAPA": {"id": "STRANGER"}})
    r = py(e2, again)
    check("Try again with another drive at the stopped backup's place, the settings changed since: nothing starts "
          "(before: that drive got the photos)", r[0] is False and ("G PAPA isn't plugged in" if WINDOWS else "is not the one") in str(r[1])
          and not list(top.iterdir()), str(r))
    set_rows(b2, **{"G PAPA": {"id": "PHOTO"}})
    check("... its own drive back: it starts", py(e2, again)[0] is True)
    wait(e2)

    set_rows(base, **{"G PAPA 1": {"id": None}})
    r = py(env, ASK + saved + "out({'r': go(b), 'calls': m.calls})")
    check("an ID that can't be read today never stops a backup", r.get("r", {}).get("ok") is True and len(r.get("calls") or []) == 1, str(r))


def t20_checks(work):
    print("T20. Settings that can't be read: said, and nothing is started or saved over them")
    base, home, env = world(work, "t20")
    slot = add_card_slot(base)
    B.card_at(slot, [(D4.replace(hour=9), 2)], first_number=1001)
    (base / "drives" / "G PAPA" / "CLIENT WORK").mkdir()
    r = py(env, "import backup_popup as p\ns = p.state()\nout({'first': s.get('first'), 'cant': s.get('cant_read')})")
    check("no settings yet is a first-timer, as before", r == {"first": True, "cant": None}, str(r))
    f = home / "studio.json"
    f.write_bytes(b'{"drives": {"session": "/somewh')
    was = f.read_bytes()
    r = py(env, "import backup_popup as p, studio_file, backup_job\ns = p.state()\nout({'first': s.get('first'), 'cant': s.get('cant_read'), 'words': studio_file.CANT_READ, 'named': backup_job.ensure_naming()})")
    check("a damaged Studio File with no version before: the box says so, and is not shown as a first time", r.get("first") is False and r.get("cant") and r["cant"] == r["words"], str(r))
    check("... the job leaves the naming alone", not r.get("named") and f.read_bytes() == was, str(r))
    r = py(env, ASK + "d = next(i for i, x in enumerate(p.drive_rows()) if x['name'] == 'G PAPA')\n"
           "x = go({'source': 'card', 'card': 'EOS_DIGITAL', 'dest': {'d': d, 'name': p.drive_rows()[d]['name'], 'path': ['CLIENT WORK']}})\nout({'r': x, 'calls': m.calls, 'words': studio_file.CANT_READ})")
    check("... Start starts nothing and says the same; the file is byte for byte what it was", r.get("r") == {"ok": False, "words": r.get("words")} and r.get("calls") == [] and f.read_bytes() == was, str(r))


def t22_checks(work):
    print("T22. The computer's own disk is full: said before anything starts")
    base, home, env = world(work, "t22")
    slot = add_card_slot(base)
    B.card_at(slot, [(D4.replace(hour=9), 2)], first_number=1001)
    dest = base / "drives" / "G PAPA" / "CLIENT WORK"
    dest.mkdir()
    full = "import studio_file\nstudio_file.own_disk_full = lambda: 'NO ROOM.'\n"
    r = py(env, full + f"import backup_job\nout(backup_job.start({str(slot)!r}, {str(dest)!r}))")
    check("the job says so and starts nothing", r.get("ok") is False and r.get("why") == "NO ROOM." and not (home / "backup-job.json").exists() and not list(dest.iterdir()), str(r))
    r = py(env, ASK + full + "d = next(i for i, x in enumerate(p.drive_rows()) if x['name'] == 'G PAPA')\n"
           "x = go({'source': 'card', 'card': 'EOS_DIGITAL', 'dest': {'d': d, 'name': p.drive_rows()[d]['name'], 'path': ['CLIENT WORK']}})\nout({'r': x, 'calls': m.calls})")
    check("the box says so, before where backups go is saved", r.get("r") == {"ok": False, "words": "NO ROOM."} and r.get("calls") == [] and not (home / "studio.json").exists(), str(r))


def d2_checks(work):
    print("D2. Your backups: Two copies, unless the copy is gone from its drive")
    base, home, env = world(work, "d2")
    dest = base / "drives" / "G PAPA" / "CLIENT WORK"
    dest.mkdir()
    slot = add_card_slot(base)
    B.card_at(slot, [(D4.replace(hour=9), 3)], first_number=1001)
    run("backup_job.py", "start", "--source", slot, "--dest", dest, "--second", base / "drives" / "LaCie", env=env)
    st = wait(env)
    look = ("import backups_page as b, second_copy\nasked = []\n{patch}"
            "d = b.data()\nout({{'rows': [{{k: r.get(k) for k in ('copies', 'second_gone', 'checked')}} for r in d['rows']], 'asked': asked}})")
    r = py(env, look.format(patch=""))
    check("a backup with a second copy: two copies, as before", st.get("state") == "done" and r.get("rows") == [{"copies": 2, "second_gone": None, "checked": True}], f"{st} {r}")
    pretend = ("def status(studio, quick=False):\n    asked.append(quick)\n    return {'state': %r, 'line': %r, 'lost': %r}\nsecond_copy.status = status\n")
    r = py(env, look.format(patch=pretend % ("stopped", "Your second copy is no longer on LaCie.", "all")))
    check("the second lane's quick look says it is gone: its line, in place of Two copies; only the quick look is asked",
          [x.get("second_gone") for x in r.get("rows") or []] == ["Your second copy is no longer on LaCie."] and r.get("asked") == [True], str(r))
    long_ = "I can't find your second copy on the " + "Big drive " * 20 + "that is in. Press Make a second copy."
    r = py(env, look.format(patch=pretend % ("stopped", long_, "all")))
    check("... a long line is shown whole, never cut part way", [x.get("second_gone") for x in r.get("rows") or []] == [long_], str(r))
    r = py(env, look.format(patch=pretend % ("done", "Second copy on LaCie", "")))
    check("... it is there (or its drive is not plugged in): as before", [x.get("second_gone") for x in r.get("rows") or []] == [None], str(r))
    r = py(env, look.format(patch=pretend % ("stopped", "It stopped part way.", "")))
    check("... a copy that stopped part way, with nothing lost: as before", [x.get("second_gone") for x in r.get("rows") or []] == [None], str(r))
    r = py(env, look.format(patch=pretend % ("done", "", "") + "b.data()\n"))
    check("... looked at again within the minute, the copy is not asked again", r.get("asked") == [True], str(r))
    for p_ in list((base / "drives" / "LaCie").iterdir()):
        shutil.rmtree(p_) if p_.is_dir() else p_.unlink()
    if py(env, "import inspect, second_copy\nout('quick' in inspect.signature(second_copy.status).parameters)") is True:
        r = py(env, look.format(patch=""))
        check("the real second copy, deleted from its drive with the drive plugged in: its own line, not Two copies",
              ["LaCie" in str(x.get("second_gone")) for x in r.get("rows") or []] == [True], str(r))
    else:
        skip("the real second copy deleted from its drive", "second_copy.status has no quick look in this working copy yet; runs once the lanes are joined")
    r = py(env, look.format(patch="def status(studio, quick=False):\n    raise OSError('quiet')\nsecond_copy.status = status\n"))
    check("... it can't be told: as before", [x.get("second_gone") for x in r.get("rows") or []] == [None], str(r))


def t3_checks(work):
    print("T3. The live picture takes every raw kind there is")
    base, home, env = world(work, "t3")
    s = base / "day" / "DCIM"
    s.mkdir(parents=True)
    for n in ("A.CR3", "A.3FR", "A.IIQ", "A.GPR", "A.TXT"):
        (s / n).write_bytes(b"x")
    r = py(env, "import backup_popup as p, pictures\npictures.embedded_jpeg = lambda f, edge: b'JPEG ' + Path(f).suffix.encode()\n"
           f"p._job_session = lambda rec: Path({str(base / 'day')!r})\ngot = {{}}\n"
           "for n in ('A.CR3', 'A.3FR', 'A.IIQ', 'A.GPR', 'A.TXT'):\n"
           "    p.job_record = lambda: {'state': 'running', 'step': 'copying', 'private': {'last': 'DCIM/' + n}}\n"
           "    b = p.live_preview()\n    got[n] = b.decode() if b else None\nout(got)")
    check("a Hasselblad, Phase One and GoPro raw show as they copy, a Canon one as before, and anything else shows nothing",
          r == {"A.CR3": "JPEG .CR3", "A.3FR": "JPEG .3FR", "A.IIQ": "JPEG .IIQ", "A.GPR": "JPEG .GPR", "A.TXT": None}, str(r))


# ---------------------------------------------------------------- the areas joined: the real code on both sides

# One very long clip: every block backup.py reads back of BIG.MOV takes a second and a half (a program's own start-up file).
SLOW_READ = """import hashlib, os, sys, time
if os.path.basename(sys.argv[0] or "") == "backup.py":
    real = hashlib.sha256
    class Slow:
        def __init__(self, *a):
            f = sys._getframe(1)
            self.h, self.slow = real(*a), f.f_code.co_name == "sha256_of" and "BIG.MOV" in str(f.f_locals.get("path", ""))
        def update(self, b):
            if self.slow:
                time.sleep(1.5)
            self.h.update(b)
        def hexdigest(self): return self.h.hexdigest()
        def digest(self): return self.h.digest()
    hashlib.sha256 = Slow
"""


def go_job(env, slot, dest, *more):
    code, out = run("backup_job.py", "start", "--source", slot, "--dest", dest, *more, env=env)
    return wait(env) if code == 0 else {"state": "not started", "line": out}


def plain_day(work, name, photos=4):
    base, home, env = world(work, name)
    slot = add_card_slot(base)
    B.card_at(slot, [(D4.replace(hour=9), photos)], first_number=1001)
    dest = base / "drives" / "G PAPA" / "CLIENT WORK"
    dest.mkdir()
    return base, home, env, slot, dest


def on_card(slot):
    return sorted((str(p.relative_to(slot)), p.stat().st_size, p.stat().st_mtime_ns) for p in Path(slot).rglob("*") if p.is_file())


def settled_records(dest):
    return sorted((x for x in (Path(dest) / ".studio").iterdir() if (x / "manifest.json").is_file()), key=lambda x: x.stat().st_mtime)


def j_beat(work):
    print("T4 joined. The real copy says it is still reading; the page's watchdog waits for it")
    base, home, env, slot, dest = plain_day(work, "j-beat", 2)
    with open(slot / "DCIM" / "100CANON" / "BIG.MOV", "wb") as f:
        f.truncate(9 * 8 * 1024 * 1024)
    hook = base / "hook"
    hook.mkdir()
    (hook / "sitecustomize.py").write_text(SLOW_READ, encoding="utf-8")
    t0 = time.monotonic()
    st = go_job(dict(env, PYTHONPATH=str(hook), STUDIO_BACKUP_JOB_QUIET_FOR_TESTS="7"), slot, dest)
    log = (home / "logs" / "backup-job.log").read_text(encoding="utf-8", errors="replace")
    check("a clip that takes twice the watchdog's limit to read back: the backup finishes "
          "(before: stopped there, and stopped again at every Try again)", st.get("state") == "done" and time.monotonic() - t0 > 13 and "WATCHDOG" not in log, f"{st} {log[-800:]}")


def j_waiting(work):
    print("T33 joined. The chat's own command leaves the note, and takes it away")
    base, home, env, slot, dest = plain_day(work, "j-wait", 12)
    chat = ["--source", slot, "--dest", dest, "--name", "monday card", "--date", "2026-12-21"]
    code, out = run("night.py", *chat, env=env)
    note = home / "backup-waiting.json"
    check("night.py stops for the look and leaves the note itself", code == 4 and note.is_file(), f"{code} {out[-300:]}")
    code, out = run("backup_job.py", "start", "--source", slot, "--dest", dest, env=env)
    check("... a start from the home page is refused, by that note alone", code == 2 and WAITING in out, f"{code} {out}")
    st = dest / "2026-12-21 monday card" / "_studio"
    groups = [g["id"] for g in json.loads((st / "groups.json").read_text(encoding="utf-8"))["groups"]]
    (st / "shoots.json").write_text(json.dumps({"decided_by": "test", "shoots": [{"id": "s1", "suggested": "Beach", "groups": groups, "photos": 12, "recap": "x", "why": "t"}]}), encoding="utf-8")
    code, out = run("night.py", *chat, env=env)
    waits = run("backup_job.py", "start", "--source", slot, "--dest", dest, env=env)
    check("... stopped again for the picks: still waiting, still refused", code == 7 and note.is_file() and waits[0] == 2 and WAITING in waits[1], f"{code} {out[-300:]} {waits}")
    code, out = run("night.py", *chat, "--no-peeks", env=env)
    check("... carried on to its end: the note is gone, the page can start that card again", code == 0 and not note.exists()
          and py(env, f"import backup_job as b\nout(b.waiting_on_assistant({str(slot)!r}))") is False, f"{code} {out[-300:]}")


def j_outcomes(work):
    print("D8, D17, T34 joined. The real night.py's answer about a card that was backed up before")
    base, home, env, slot, dest = plain_day(work, "j-say")
    before = on_card(slot)
    st = go_job(env, slot, dest)
    check("(the card is backed up)", st.get("state") == "done" and view(env).get("safe_format") is True, str(st))
    st = go_job(env, slot, dest)
    v = view(env)
    check("the ordinary second time: Done, already backed up, as before", st.get("state") == "done" and st.get("already") is True
          and st.get("line") == "This card was already backed up, so there was nothing to copy." and v.get("head") == DONE_HEAD, f"{st} {v}")
    rec = settled_records(dest)[-1]
    man, prev = rec / "manifest.json", rec / "manifest.prev.json"
    good, good_prev = man.read_bytes(), prev.read_bytes() if prev.exists() else None

    man.write_bytes(b"")
    if good_prev is not None:
        prev.write_bytes(b"")
    st = go_job(env, slot, dest)
    v = view(env)
    check("its list of files can't be read: \"I can't tell\", nothing copied, never Done", st.get("state") == "problem"
          and str(v.get("head")).startswith("I can't tell whether this card is already backed up") and bool(v.get("again")) and len(photos_on(dest)) == 4, f"{st} {v} {photos_on(dest)}")
    man.write_bytes(good)
    if good_prev is not None:
        prev.write_bytes(good_prev)

    sid = json.loads((rec / "shoots.json").read_text(encoding="utf-8"))["shoots"][0]["id"]
    run("rename_shoot.py", rec, "--shoot", sid, "--name", "Aurora", env=dict(env, STUDIO_RENAME_CUT_FOR_TESTS=f"after-first-move|{base / 'cut'}"))
    half = py(env, f"import second_copy\nout(second_copy.join_in_hand({str(rec)!r}))")
    if half is True:
        st = go_job(env, slot, dest)
        v = view(env)
        check("a rename of it was cut off: it has to finish first, nothing copied, never Done", st.get("state") == "problem"
              and str(v.get("head")).startswith("A rename or join of this backup has to finish first") and len(photos_on(dest)) == 4, f"{st} {v}")
        run("rename_shoot.py", rec, "--shoot", sid, "--name", "Aurora", env=env)
        st = go_job(env, slot, dest)
        check("... the rename finished: Done again", st.get("state") == "done", str(st))
    else:
        check("a rename can be cut off part way for the test", False, str(half))

    hurt = sorted(x for x in dest.rglob("*.JPG") if ".studio" not in x.parts)[1]
    old = hurt.stat()
    hurt.write_bytes(b"")
    os.utime(hurt, ns=(old.st_atime_ns, old.st_mtime_ns))
    st = go_job(env, slot, dest)
    v = view(env)
    check("one of its photos on the drive is empty now: the card says so, no Try again, never Done", st.get("state") == "problem" and st.get("damaged") is True
          and str(v.get("head")).startswith("This card was backed up, but 1") and not v.get("again") and not v.get("safe_format"), f"{st} {v}")
    check("... and Eject my card does not call it backed up", py(env, f"import eject_card\nout(eject_card.backed_up({str(slot)!r}))") is False)
    check("(nothing on the card changed in any of it)", on_card(slot) == before)


def j_unlisted(work):
    print("D6 joined. A folder on the card that would not list, through the real copy, the real job, and a second start")
    if os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0):
        skip("a folder that will not list, for real", "this computer lets every folder be listed")
        return
    base, home, env, slot, dest = plain_day(work, "j-unlisted")
    B.card_at(slot, [(D4.replace(hour=11), 3)], first_number=2001, folder="DCIM/101CANON", housekeeping=False)
    shut = slot / "DCIM" / "101CANON"
    os.chmod(shut, 0)
    try:
        st = go_job(env, slot, dest, "--second", base / "drives" / "LaCie")
        v = view(env)
        check("finished, \"Keep the card\", the second copy made, never safe to format", st.get("state") == "done" and st.get("unlisted") is True and v.get("sub") == UNLISTED
              and not v.get("safe_format") and st.get("second_ok") is True, f"{st} {v}")
        r = py(env, "import backup_popup as p, cards\nout({'recent': [x['checked'] for x in p.recent_backups()], 'cards': len(cards.load()['cards'])})")
        check("... the box's last backups don't say every one checked, and the card is not on the list of safe cards", r == {"recent": [False], "cards": 0}, str(r))
        st = go_job(env, slot, dest)
        said = run("backup_job.py", "status", "--words", env=env)[1]
        check("... started again with nothing changed: never \"there was nothing to copy\"", st.get("state") == "done" and "nothing to copy" not in str(st.get("line")) + said
              and UNLISTED in said, f"{st} {said}")
        if st.get("already"):
            check("... it says the card was backed up as far as it could be read", "as far as it could be read" in str(st.get("line")), str(st))
        check("... and Eject my card refuses", py(env, f"import eject_card\nout(eject_card.backed_up({str(slot)!r}))") is False)
    finally:
        os.chmod(shut, 0o755)
    st = go_job(env, slot, dest)
    v = view(env)
    check("the folder lists again: its photos are copied, and only then is the card safe to format", st.get("state") == "done" and v.get("safe_format") is True
          and {f"IMG_{n}.JPG" for n in range(2001, 2004)} <= set(photos_on(dest)), f"{st} {v} {photos_on(dest)}")


def j_not_listed(work):
    print("T23 joined. Whole, but not on Your backups: finished, and said")
    for how in ("damaged", "a folder"):     # the list of shoots can't be read, two ways
        if how == "a folder" and WINDOWS:
            skip("the list's place taken by a folder", "a PC answers that as 'in use', which is done later and is no failure")
            continue
        base, home, env, slot, dest = plain_day(work, "j-list-" + how.replace(" ", "-"))
        q = home / "queue.json"
        q.write_bytes(b'{"shoots": [') if how == "damaged" else q.mkdir()
        st = go_job(env, slot, dest, "--second", base / "drives" / "LaCie")
        v = view(env)
        check(f"every photo is copied, checked and in its folder: finished, with the line, and the second copy is still made ({how}) "
              "(before: \"The backup stopped with a problem\")", st.get("state") == "done" and str(st.get("line")).startswith("The backup itself is whole")
              and v.get("checked") is True and st.get("second_ok") is True and str(work) not in str(st.get("line")), f"{st} {v}")
        q.unlink() if how == "damaged" else os.rmdir(q)
        st = go_job(env, slot, dest)
        rows = py(env, "import backups_page as b\nout(len(b.data()['rows']))")
        check(f"... the same card again, as the line says: its shoot is on Your backups, nothing copied twice ({how})", st.get("state") == "done" and rows == 1 and len(photos_on(dest)) == 4, f"{st} {rows}")


def j_reader(work):
    print("D5 joined. A second drive that is in a card reader: asked in the box, before the backup")
    base, home, env, slot, dest = plain_day(work, "j-reader")
    lacie = base / "drives" / "LaCie"
    set_rows(base, LaCie={"removable": True, "id": "SECOND"})
    rows = py(env, "import backup_popup as p\nout(p.state()['drives'])")
    by = {r["name"]: r for r in rows} if isinstance(rows, list) else {}
    check("the drive in a card reader carries the second copy's own line; the ordinary drive is what it was",
          "is in a card reader" in by.get("LaCie", {}).get("reader", "") and sorted(by.get("G PAPA", {})) == ["d", "free", "name"], str(rows))
    press = ("import backup_popup as p\nn = {{x['name']: i for i, x in enumerate(p.drive_rows())}}\n"
             "b = {{'source': 'card', 'card': 'EOS_DIGITAL', 'shoot_name': '', 'dest': {{'d': n['G PAPA'], 'name': 'G PAPA', 'path': ['CLIENT WORK']}}, "
             "'second': dict({{'d': n['LaCie'], 'name': 'LaCie', 'path': []}}{asked})}}\n"
             "try:\n    x = p.start(b)\nexcept p.Refused as r:\n    x = {{'ok': False, 'words': r.words}}\nout({{'ok': x.get('ok'), 'words': x.get('words')}})")
    r = py(env, press.format(asked=""))
    check("without their yes: said before anything starts, nothing saved, nothing written on it (before: refused only after the backup)",
          r.get("ok") is False and "card reader" in str(r.get("words")) and not (home / "backup-job.json").exists() and not (home / "studio.json").exists() and not list(lacie.iterdir()), str(r))
    check("... any other answer than yes is not one", py(env, press.format(asked=", asked=False")).get("ok") is False)
    r = py(env, press.format(asked=", asked=True"))
    st = wait(env)
    check("with their yes: the backup runs and the real second copy is made", r.get("ok") is True and st.get("state") == "done" and st.get("second_ok") is True
          and [x for x in photos_on(lacie)] == [x for x in photos_on(dest)], f"{r} {st}")
    rows = py(env, "import backup_popup as p\nout([sorted(x) for x in p.state()['drives']])")
    check("... and that drive is not asked about again", rows == [["d", "free", "name"]] * 2, str(rows))
    # Try again keeps the yes
    f = home / "backup-job.json"
    j = json.loads(f.read_text(encoding="utf-8"))
    check("(the yes is on the job's record, for Try again)", j["private"].get("second_asked") is True)
    r = py(env, "import backup_popup as p\ngot = {}\nclass M:\n    OUR_WORDS = {}\n    def start(self, s, d, **k):\n        got.update(k)\n        return {'ok': True}\np.job_module = lambda: M()\n"
                "rec = p.job_record()\nrec = dict(rec, state='problem')\np.job_record = lambda: rec\np.again()\nout(got.get('second_asked'))")
    check("... Try again carries it", r is True, str(r))


def j_damaged(work):
    print("T24 joined. Photos on the drive that went bad before the backup was put away")
    base, home, env, slot, dest = plain_day(work, "j-damaged")
    chat = ["--source", slot, "--dest", dest, "--name", "monday card", "--date", "2026-12-21", "--by-time", "--no-second"]
    code, out = run("night.py", *chat, env=dict(env, STUDIO_HOME=str(home)))
    rec = settled_records(dest)[-1]
    ask = f"import eject_card, backup_job, backups_page, backup_popup\nout({{'ok': eject_card.backed_up({str(slot)!r}), 'line': backup_job.damaged_in({str(rec)!r}), 'rows': [x['checked'] for x in backups_page.data()['rows']], 'recent': [x['checked'] for x in backup_popup.recent_backups()]}})"
    r = py(env, ask)
    check("the ordinary day: backed up, checked, nothing to say", code == 0 and r == {"ok": True, "line": "", "rows": [True], "recent": [True]}, f"{code} {r}")
    log = rec / "settle-log.json"
    was, mark = log.read_text(encoding="utf-8"), (rec / "settled.json").read_text(encoding="utf-8")
    name = photos_on(dest)[0]
    log.write_text(json.dumps(dict(json.loads(was), damaged=[name])), encoding="utf-8")
    check("... a note left from before, the backup put away since: still nothing", py(env, ask) == r)
    (rec / "settled.json").unlink()
    r = py(env, ask)
    check("the last step found damaged photos and did not put the backup away: the card is kept everywhere",
          r.get("ok") is False and "may be damaged" in str(r.get("line")) and "Keep the card" in r["line"] and r.get("rows") == [False] and r.get("recent") == [False], str(r))
    (rec / "settled.json").write_text(mark, encoding="utf-8")
    log.write_text(was, encoding="utf-8")

    # the last step's own stops, word for word, reach the home card
    r = py(env, "import backup_job as b, settle\nout({k: b.settle_said(['x', '  ' + settle.OUR_WORDS[k], 'STOP']) for k in b.SETTLE_SAYS})")
    check("each stop of the last step is said in its own words, with Try again in place of say go",
          len(r) == 7 and all(r.values()) and not any("ay go" in x for x in r.values()) and all(len(x) <= 300 for x in r.values()), str(r))
    check("... and any other line is none of them", py(env, "import backup_job as b\nout(b.settle_said(['Say go and more', '']))") is None)


# the last step, stopped as a pulled drive stops it: its list of moves is written, nothing is moved yet
CUT_SETTLE = """
import os, sys
if os.path.basename((sys.argv or [""])[0]) == "settle.py":
    def hook(ev, args):
        if ev in ("os.rename", "os.link") and str(args[1]).rstrip("/").endswith(os.environ["CUT_AT"]):
            os._exit(9)
    sys.addaudithook(hook)
"""


def j_missing(work):
    print("B1, B3 joined. A photo that is not on the drive any more when the backup is put away")
    base, home, env, slot, dest = plain_day(work, "j-missing")
    B.card_at(slot, [(D4.replace(hour=16), 3)], first_number=2001, folder="DCIM/101CANON", housekeeping=False)
    hook = base / "hook"
    hook.mkdir()
    (hook / "sitecustomize.py").write_text(CUT_SETTLE, encoding="utf-8")
    from datetime import datetime
    chat = ["--source", slot, "--dest", dest, "--name", "monday card", "--date", datetime.now().strftime("%Y-%m-%d"), "--by-time", "--no-second"]
    code, out = run("night.py", *chat, env=dict(env, PYTHONPATH=str(hook), CUT_AT="Shoot 2"))
    p = next((p for p in dest.rglob("IMG_2002.JPG") if p.parent.name.startswith("Shoot 2")), None)      # (never a picture in the records)
    check("(cut off while the shoots were put away)", code != 0 and p is not None and not settled_done(dest), f"{code} {p} {out[-300:]}")
    good, st0 = p.read_bytes(), os.stat(p)
    p.unlink()
    before = on_card(slot)
    st = go_job(env, slot, dest)
    v = view(env)
    line = "1 file from this backup is no longer on your drive: IMG_2002.JPG. Keep the card as it is."
    check("Try again: never Done, never every photo checked, never safe to format: the photo is named and the card is kept",
          st.get("state") == "problem" and str(st.get("line")).startswith(line) and v.get("safe_format") is not True and v.get("checked") is not True
          and "Done" not in str(v.get("head")) and str(v.get("head")).startswith(line), f"{st} {v}")
    check("... with Try again, and no word that nothing is copied again", v.get("again") == "Try again" and "not copied again" not in str(v.get("sub")), str(v))
    recs = settled_records(dest)
    check("the backup is put away all the same", bool(recs) and (recs[-1] / "settled.json").exists(), str(recs))
    rec = recs[-1]
    page = (rec / "report.html").read_text(encoding="utf-8").split("<body", 1)[-1]
    check("the report says the same, never safe to format", line in page and "safe to format" not in page and "Keep the card for now" in page, page[:300])
    ask = f"import eject_card, backup_job, backups_page, backup_popup, name_shoots, this_computer\nthis_computer.WINDOWS = False\neject_card.is_card = lambda p: True\neject_card.let_go = lambda p: (False, 'NEVER')\nout({{'eject': eject_card.eject({str(slot)!r}), 'ok': eject_card.backed_up({str(slot)!r}), 'line': backup_job.damaged_in({str(rec)!r}), 'rows': sorted(set(x['checked'] for x in backups_page.data()['rows'])), 'recent': [x['checked'] for x in backup_popup.recent_backups()], 'names': name_shoots.facts({str(rec)!r})['safe']}})"
    r = py(env, ask)
    check("Your backups, the box and Name your shoots: not checked", str(r.get("line")).startswith(line) and r.get("rows") == [False] and r.get("recent") == [False] and r.get("names") is False, str(r))
    check("Eject my card refuses, in words of its own that say how to go on", r.get("ok") is False and "no longer where the backup put them (moved, renamed or deleted since)" in str(r.get("eject")) and "eject the card in" in str(r.get("eject")), str(r))
    code, out = run("night.py", *chat, "--check", env=env)
    check("the check before a backup: never already safe", "already safe" not in out and "no longer where the backup put" in out, out[:400])
    back = next(x for x in dest.iterdir() if x.name.startswith("Shoot 2")) / "IMG_2002.JPG"
    back.write_bytes(good)
    os.utime(back, ns=(st0.st_atime_ns, st0.st_mtime_ns))
    r = py(env, ask.replace("eject_card.eject(", "bool("))
    check("the photo put back: everything is as on an ordinary day", r.get("ok") is True and r.get("line") == "" and r.get("rows") == [True] and r.get("recent") == [True] and r.get("names") is True, str(r))
    back.unlink()
    st = go_job(env, slot, dest)
    v = view(env)
    check("Try again with it still gone: the card is copied afresh, and that one is Done and safe", st.get("state") == "done" and v.get("safe_format") is True and v.get("checked") is True
          and len(settled_records(dest)) == 2 and photos_on(dest).count("IMG_2002.JPG") == 1, f"{st} {v}")
    check("the card is exactly as it was", on_card(slot) == before)


def j_missing_died(work):
    print("BR4. The same, when the page's own job died in the moment before it wrote how the backup ended")
    base, home, env, slot, dest = plain_day(work, "j-missing-died")
    B.card_at(slot, [(D4.replace(hour=16), 3)], first_number=2001, folder="DCIM/101CANON", housekeeping=False)
    hook = base / "hook"
    hook.mkdir()
    (hook / "sitecustomize.py").write_text(CUT_SETTLE, encoding="utf-8")
    st = go_job(dict(env, PYTHONPATH=str(hook), CUT_AT="Shoot 2_06-04-26"), slot, dest)
    p = next((p for p in dest.rglob("IMG_2002.JPG") if p.parent.name.startswith("Shoot 2")), None)
    check("(cut off while the shoots were put away)", st.get("state") == "problem" and p is not None and not settled_done(dest), str(st))
    p.unlink()
    st, v = go_job(env, slot, dest), view(env)
    line = "1 file from this backup is no longer on your drive: IMG_2002.JPG. Keep the card as it is."
    check("(alive to its end: the photo is named, with Try again and See the report)", str(v.get("head")).startswith(line) and v.get("again") == "Try again" and (v.get("link") or {}).get("words") == "See the report", str(v))
    f = home / "backup-job.json"
    d = json.loads(f.read_text(encoding="utf-8"))
    for k in ("gone", "finished", "line", "records"):
        d.pop(k, None)
    d["state"] = "running"
    d["private"]["pid"] = 99999999
    f.write_text(json.dumps(d), encoding="utf-8")
    u = view(env)
    check("the job died first: the very same card, with no word that nothing is copied again (Try again copies the card afresh), and See the report", u == v and "not copied again" not in str(u), f"{u}\n{v}")
    st, v = go_job(env, slot, dest), view(env)
    check("... and Try again does copy it afresh: Done and safe", st.get("state") == "done" and v.get("safe_format") is True and len(settled_records(dest)) == 2, f"{st} {v}")


def j_eject(work):
    print("D2. Eject my card on an ordinary day: a test shot deleted, a shoot folder renamed in Finder")
    out_line = "Your card is out. Pull it from the reader, and put the next one in."
    base, home, env, slot, dest = plain_day(work, "j-eject", photos=12)
    B.card_at(slot, [(D4.replace(hour=16), 3)], first_number=2001, folder="DCIM/101CANON", housekeeping=False)
    st = go_job(env, slot, dest)
    before = on_card(slot)
    ask = (f"import eject_card, this_computer\nthis_computer.WINDOWS = False\neject_card.is_card = lambda p: True\neject_card.let_go = lambda p: (True, '')\n"
           f"out(eject_card.eject({str(slot)!r}))")
    n = len(json.loads((settled_records(dest)[-1] / "manifest.json").read_text(encoding="utf-8"))["files"])      # (the camera's own small file too)
    r = py(env, ask)
    check("nothing touched since the backup: the card is out, word for word as ever", st.get("state") == "done" and r == [0, out_line], f"{st} {r}")
    few = " {n} of this card's {t} files {are} no longer where the backup put {them} (moved, renamed or deleted since). If that wasn't you, keep the card as it is and tell the Assistant."
    folders = sorted({p.parent for p in dest.rglob("IMG_*.JPG") if ".studio" not in p.parts})
    big = max(folders, key=lambda f: len(list(f.iterdir())))
    k = len(list(big.glob("IMG_*.JPG")))
    big.rename(big.with_name("Beach finals"))
    r = py(env, ask)
    check("a shoot folder renamed in Finder (more than half the card): the card is out, one line says how many are elsewhere",
          k * 2 > n and r == [0, out_line + few.format(n=k, t=n, are="are", them="them")], f"{k} of {n} {r}")
    shot = big.with_name("Beach finals") / sorted(x.name for x in big.with_name("Beach finals").glob("*.JPG"))[0]
    kept = shot.read_bytes()
    finals = big.with_name("Beach finals")
    aside = base / "culled"
    aside.mkdir()
    names, moved = sorted(x.name for x in finals.glob("*.JPG")), 0
    for x in names[:-1]:                # every shot but the last: the first frames are the test shots, the ones most often deleted
        os.rename(finals / x, aside / x)
        moved += 1
        r = py(env, ask)
        check(f"... renamed, and its first {moved} shot{'s' if moved > 1 else ''} deleted too: " + ("the card is out" if moved * 2 <= n else "refused, most of the card is really gone"),
              r[0] == (0 if moved * 2 <= n else 2), f"{moved} of {n} {r}")
    check("(that went past the first five)", moved >= 5, str(moved))
    for x in names[:-1]:
        os.rename(aside / x, finals / x)
    finals.rename(big)
    (big / shot.name).unlink()
    r = py(env, ask)
    check("one test shot deleted: the card is out, and it says so", r == [0, out_line + few.format(n=1, t=n, are="is", them="it")], str(r))
    other = sorted(big.glob("*.JPG"))[0]
    was, s = other.read_bytes(), other.stat()
    other.write_bytes(b"")
    os.utime(other, ns=(s.st_atime_ns, s.st_mtime_ns))
    r = py(env, ask)
    check("... and another photo there is empty now: never ejected", r[0] == 2, str(r))
    other.write_bytes(was)
    os.utime(other, ns=(s.st_atime_ns, s.st_mtime_ns))
    for f in folders:
        for x in f.glob("*.JPG"):
            x.unlink()
    r = py(env, ask)
    check("all of them gone: refused, and it never says more than it knows", r[0] == 2 and "no longer where the backup put them (moved, renamed or deleted since)" in r[1]
          and "no longer on your drive" not in r[1], str(r))
    check("(nothing on the card changed in any of it)", on_card(slot) == before and bool(kept))


# A record that is there and can't be opened (a PC's virus checker, another program), played the same on both computers.
UNREAD = """import record_file, settle, home_base, night, report_page, serve_report, eject_card, this_computer
this_computer.WINDOWS, eject_card.is_card, eject_card.let_go = False, (lambda p: True), (lambda p: (True, ''))
real, shut = record_file.look, {}
record_file.look = lambda path, *a, **k: (shut[Path(path).name], None) if Path(path).name in shut else real(path, *a, **k)
s, slot = Path(%r), %r
def says():
    k = settle.keep_card(s)
    return dict(line=k['line'], unread=k.get('unread', False), safe=home_base.backup_status(s)['safe'], held=night.held_backup(s.parent.parent, s, card=slot)[0], eject=list(eject_card.eject(slot)))
"""


def j_unread(work):
    print("BR1. The record that says to keep the card can't be read for a moment: never safe, and never remembered as safe")
    base, home, env, slot, dest = plain_day(work, "j-unread", photos=6)
    st = go_job(env, slot, dest)
    rec = settled_records(dest)[-1]
    pre = UNREAD % (str(rec), str(slot))
    out_line = "Your card is out. Pull it from the reader, and put the next one in."
    unsure = out_line + " I can't tell right now whether every photo from this card is still safe on your drive. Keep the card as it is, and tell the Assistant before you format it."
    fine = {"line": "", "unread": False, "safe": True, "held": "safe", "eject": [0, out_line]}
    r = py(env, pre + "out(says())")
    check("the ordinary day: nothing to say", st.get("state") == "done" and r == fine, f"{st} {r}")
    logs = ("rename-log.json", "join-log.json", "clip-rotations.json", "damage-found.json")
    for name in logs:
        (rec / name).write_text("{}", encoding="utf-8")
    r = py(env, pre + "got = {}\nfor n in " + repr(logs) + ":\n    for how in ('busy', 'damaged'):\n        settle._FOUND.clear()\n        shut[n] = how\n        a = says()\n        shut.clear()\n        got[n + ' ' + how] = [a, says()]\nout(got)")
    want = "I can't read one of my own notes about this backup right now, so I can't tell whether it is still safe. Keep the card as it is"
    for k, v in r.items():
        a, b = v if isinstance(v, list) else ({}, {})
        check(f"{k}: can't tell, never safe, and Eject my card says to keep it as it is; and as ever again the moment it can be read",
              str(a.get("line")).startswith(want) and a.get("unread") is True and a.get("safe") is False and a.get("held") == "cant-tell" and a.get("eject") == [0, unsure] and b == fine, f"{a} {b}")
    check("(all of them were asked)", len(r) == 8, str(r))
    r = py(env, pre + "shut['settled.json'] = 'busy'\nout(says())")
    check("settled.json can't be read, and the settle's own finished log says nothing is missing: that answers it", r == fine, str(r))
    r = py(env, pre + "shut.update({'settled.json': 'busy', 'settle-log.json': 'busy'})\nout(says())")
    check("... neither of the two can be read: can't tell", r.get("unread") is True and r.get("safe") is False, str(r))
    r = py(env, pre + "shut['rename-log.json'] = 'busy'\nreport_page.write_page(s)\na = (s / 'report.html').read_text(encoding='utf-8')\nshut.clear()\n"
           "serve_report.say_what_was_found(s)\nb = (s / 'report.html').read_text(encoding='utf-8')\nout([('safe to format' in x.split('<body', 1)[-1], 'my own notes about this backup' in x) for x in (a, b)])")
    check("a report written in that moment never says safe to format, and is written again when it is next opened", r == [[False, True], [True, False]], str(r))
    for name in logs:
        (rec / name).unlink()

    # BR2: a record Eject's look goes by is damaged, and every photo is gone: before, the ordinary words
    r = py(env, pre + "night.held_backup = lambda *a, **k: ('cant-tell', None)\nout(list(eject_card.eject(slot)))")
    check("BR2. the look at the backup says \"can't tell\": the card is out, with one line to keep it as it is", r == [0, unsure], str(r))
    r = py(env, pre + "night.held_backup = lambda *a, **k: ('join', None)\na = list(eject_card.eject(slot))\nnight.photos_gone = lambda *a: (2, 6)\nout([a, list(eject_card.eject(slot))])")
    check("... a rename at work with every photo in place: the ordinary words; with a photo at neither end of it: that line", r == [[0, out_line], [0, unsure]], str(r))
    shoots = [d for d in dest.iterdir() if d.is_dir() and not d.name.startswith(".")]
    aside = base / "aside"
    aside.mkdir()
    for d in shoots:
        d.rename(aside / d.name)
    kept_index = (rec / "index.json").read_bytes()
    r1 = py(env, pre + "out(list(eject_card.eject(slot)))")
    (rec / "index.json").write_bytes(b"")
    r2 = py(env, pre + "out(list(eject_card.eject(slot)))")
    (rec / "index.json").write_bytes(kept_index)
    for d in shoots:
        (aside / d.name).rename(d)
    check("... every shoot folder gone: refused; and its list of photos empty as well: never let go without a word", r1[0] == 2 and r2 == [0, unsure], f"{r1} {r2}")

    # the page's job died as the backup ended, and a note can't be read that instant: shown, never kept as how it ended
    (rec / "rename-log.json").write_text("{}", encoding="utf-8")
    f = home / "backup-job.json"
    d = json.loads(f.read_text(encoding="utf-8"))
    d.pop("finished", None)
    d["state"] = "running"
    d["private"]["pid"] = 99999999
    f.write_text(json.dumps(d), encoding="utf-8")
    r = py(env, pre + "import backup_job\nshut['rename-log.json'] = 'busy'\na = backup_job.status()\nshut.clear()\nb = backup_job.status()\nout([[x.get('state'), x.get('line')] for x in (a, b)])")
    check("a page's job that died, asked in that moment: can't tell; asked again: Done", r[0][0] == "problem" and str(r[0][1]).startswith(want) and r[1][0] == "done", str(r))
    (rec / "rename-log.json").unlink()

    # with something really found: a photo gone since a settle that was cut off, and one cut short
    p, q = sorted(x for x in dest.rglob("IMG_*.JPG") if ".studio" not in x.parts)[1:3]
    good, was = p.read_bytes(), (rec / "settled.json").read_text(encoding="utf-8")
    slog = (rec / "settle-log.json").read_text(encoding="utf-8")
    gone = p.relative_to(dest).as_posix()
    p.unlink()
    (rec / "settled.json").write_text(json.dumps(dict(json.loads(was), gone=[gone])), encoding="utf-8")
    (rec / "settle-log.json").write_text(json.dumps(dict(json.loads(slog), notes={"gone": [gone], "saved_again": []})), encoding="utf-8")
    r = py(env, pre + "shut['settled.json'] = 'busy'\na = says()\nshut.clear()\nout([a, says()])")
    check("a photo is gone and settled.json can't be read: the settle's own log names it, and so does the same page server afterwards",
          all(p.name in x["line"] and x["safe"] is False for x in r), str(r))
    (rec / "settle-log.json").write_text(slog, encoding="utf-8")
    r = py(env, pre + "shut['settled.json'] = 'busy'\nsays()\nshut.clear()\nout(says())")
    check("... an answer the log gave in its place is not remembered: once settled.json can be read, it is what counts", p.name in r["line"] and r["safe"] is False, str(r))
    r = py(env, pre + "shut.update({'sort-log.json': 'busy'})\na = says()\nshut.clear()\nout([a, says()])")
    check("... the list that says which photo that is can't be read: it still stands", all(p.name in x["line"] and x["safe"] is False for x in r), str(r))
    p.write_bytes(good)
    (rec / "settled.json").write_text(was, encoding="utf-8")
    (rec / "settle-log.json").write_text(slog, encoding="utf-8")
    key = next(k for k in json.loads((rec / "manifest.json").read_text(encoding="utf-8"))["files"] if k.endswith(q.name))
    s0 = q.stat()
    q.write_bytes(q.read_bytes()[:-50])
    os.utime(q, ns=(s0.st_atime_ns, s0.st_mtime_ns))
    (rec / "damage-found.json").write_text(json.dumps({"files": [key], "when": "2026-12-24"}), encoding="utf-8")
    r = py(env, pre + "shut['damage-found.json'] = 'busy'\na = says()\nsettle.note_found(s, ['DCIM/another.JPG'])\nshut.clear()\nout([a, says(), real(s / 'damage-found.json')[1]['files']])")
    check("a photo cut short, its note can't be read: never safe, and told by name of what it is once it can be, by the same page server",
          r[0]["safe"] is False and r[1]["safe"] is False and "may be damaged" in r[1]["line"], str(r))
    check("... and a note that can't be read is never saved over with only the newest find", r[2] == [key], str(r[2]))


def settled_done(dest):
    return any((x / "settled.json").exists() for x in (Path(dest) / ".studio").iterdir()) if (Path(dest) / ".studio").is_dir() else False


def j_rename(work):
    print("Rename on Your backups, joined with the rename's own words, and T6's other drive")
    base, home, env = world(work, "j-rename")
    set_rows(base, **{"G PAPA": {"id": "PHOTO"}, "LaCie": {"id": "OTHER"}})
    slot = add_card_slot(base)
    B.card_at(slot, [(D4.replace(hour=9), 3)], first_number=1001)
    drive = base / "drives" / "G PAPA"
    dest = drive / "CLIENT WORK"
    dest.mkdir()
    go_job(env, slot, dest)
    rec = settled_records(dest)[-1]
    press = "import backups_page as b, name_shoots, time\ni = b.data()['rows'][0]['id']\na = b.rename({'id': i, 'name': 'Aurora'})[0]\n"
    log = rec / "rename-log.json"
    log.write_bytes(b'{"renames": [')
    r = py(env, press + f"out({{'words': a.get('words'), 'mine': name_shoots.stuck_line({str(rec)!r}), 'needs': name_shoots.OUR_WORDS['needs_look']}})")
    check("its list of renames can't be read: the rename's own plain words, not \"needs a look\"", r.get("words") and r["words"] == r.get("mine") and r["words"] != r.get("needs") and str(work) not in r["words"], str(r))
    log.unlink()
    r = py(env, press + "for _ in range(200):\n    s = b.rename_status(i)\n    if s['state'] != 'working':\n        break\n    time.sleep(0.2)\n"
                "out({'a': a, 's': s['state'], 'rows': [x['name'] for x in b.data()['rows']]})")
    check("(the ordinary rename: the folder is renamed)", r.get("s") == "done" and r.get("rows") == ["Aurora"] and any(x.name.startswith("Aurora") for x in dest.iterdir()), str(r))
    ident = json.loads((home / "queue.json").read_text(encoding="utf-8"))["shoots"][0]["id"]
    os.rename(drive, base / "away")
    shutil.copytree(str(base / "away"), str(drive))
    set_rows(base, **{"G PAPA": {"id": "STRANGER"}})
    r = py(env, f"import backups_page as b\nout(b.rename({{'id': {ident!r}, 'name': 'Borealis'}})[0])")
    rows = json.loads((rec / "manifest.json").read_text(encoding="utf-8"))
    (rec / "manifest.json").write_text(json.dumps(dict(rows, unlisted=["DCIM/101CANON"])), encoding="utf-8")
    s = py(env, "import backups_page as b\nout([[bool(b._found(r)), bool(b._records_of(r))] for r in __import__('edit_queue').load()['shoots']])")
    (rec / "manifest.json").write_text(json.dumps(rows), encoding="utf-8")
    check("... while a look finds this very backup there, as the editing queue does", s == [[True, False]], str(s))
    check("another drive at that path today: nothing on it is renamed, and it says to plug in the photo drive", r.get("ok") is False and "G PAPA" in str(r.get("words"))
          and not any(x.name.startswith("Borealis") for x in (drive / "CLIENT WORK").iterdir()), str(r))


def j_kinds(work):
    print("T3 joined. A kind the Assistant can't show is not \"not a photo\"")
    base, home, env, slot, dest = plain_day(work, "j-kinds")
    (slot / "DCIM" / "100CANON" / "CLIP.MTS").write_bytes(b"a clip of a kind nothing here reads" * 40)
    st = go_job(env, slot, dest)
    line = str(st.get("line"))
    check("a camcorder's .mts on a card: copied, set aside, and called what it is", st.get("state") == "done" and "a kind the Assistant can't show (mts)" in line
          and "not a photo or a video clip" not in line, str(st))


def j_ledger(work):
    print("T21 joined. The card list after the settle, and after it is lost")
    base, home, env, slot, dest = plain_day(work, "j-ledger")
    go_job(env, slot, dest)
    rec = settled_records(dest)[-1]
    r = py(env, "import cards\nout({'state': cards.state(), 's': [s['folder'] for e in cards.load()['cards'].values() for s in e['sessions']]})")
    check("the settle's own repoint: the list names where the records are now", r.get("state") == "ok" and r.get("s") == [str(rec)], str(r))
    for f in home.glob("cards*.json"):
        f.write_bytes(b"")
    st = go_job(env, slot, dest)
    check("the list emptied: the card is found on the drive all the same, nothing is copied twice", st.get("state") == "done" and st.get("already") is True and len(photos_on(dest)) == 4, f"{st} {photos_on(dest)}")


def j_second_limit(work):
    print("T4. The second copy's watchdog allows for one very long clip")
    base, home, env = world(work, "j-limit")
    s = base / "rec"
    s.mkdir()
    ask = f"import backup_job as b\nout(b.Job({{'private': {{}}}}).second_limit({str(s)!r}))"
    got = []
    for size in (30_000_000, 4_000_000_000, 30_000_000_000):
        (s / "manifest.json").write_text(json.dumps({"files": {"a": {"size": size}, "b": {"size": 5}}}), encoding="utf-8")
        got.append(py(env, ask))
    (s / "manifest.json").write_text("", encoding="utf-8")
    check("ordinary files: ten minutes, as before; a 30 GB clip: long enough to write it and read it back", got + [py(env, ask)] == [600, 600, 3000, 600], str(got))


def j_updated(work):
    print("N7 joined. The Assistant is updated while its backup runs")
    base, home, env, slot, dest = plain_day(work, "j-update", 3)
    d = base / "skills" / "studio-manager" / "scripts"
    shutil.copytree(str(SCRIPTS), str(d), ignore=shutil.ignore_patterns("__pycache__"))
    (d / "index.py").write_text("import sys\nsys.exit(2)\n", encoding="utf-8")       # what a script that is gone answers with
    run_in(d, "backup_job.py", "start", "--source", slot, "--dest", dest, env=env)
    st = wait(env)
    v = view(env)
    check("a step that is gone after the copy: \"stopped before it finished\", never \"before it started copying\"", st.get("state") == "problem"
          and st.get("done") == 4 and "before it finished" in str(st.get("line")) and v.get("again"), f"{st} {v}")
    st = go_job(env, slot, dest)
    check("... Try again with the new version finishes it, nothing copied twice", st.get("state") == "done" and len(photos_on(dest)) == 3, f"{st} {photos_on(dest)}")


def j_waits(work):
    print("T25 joined. The last step met a rename that was still at work (exit 3): run again, and said as it is")
    line = "import settle\nprint(' '.join(settle.OUR_WORDS['busy'].split()), flush=True)\n"
    count = "n = Path(__import__('os').environ['STUDIO_HOME']) / 'runs.txt'\nn.write_text((n.read_text() if n.exists() else '') + 'x')\n"
    for name, first in (("once", "if len(n.read_text()) > 1:\n    sys.exit(subprocess.run([sys.executable, str(HERE / 'night_real.py'), *sys.argv[1:]]).returncode)\n"), ("still", "")):
        base, home, env, slot, dest = plain_day(work, "j-waits-" + name, 3)
        d = scripts_with_night(base, count + first + line + "sys.exit(3)")
        run_in(d, "backup_job.py", "start", "--source", slot, "--dest", dest, env=env)
        st = wait(env)
        runs = len((home / "runs.txt").read_text())
        if name == "once":
            check("the second run finishes it", st.get("state") == "done" and runs == 2 and len(photos_on(dest)) == 3, f"{runs} {st}")
        else:
            check("still at work the second time: the line names what is at work, with Try again, never a general one", st.get("state") == "problem" and runs == 2
                  and "video clips are being turned upright" in str(st.get("line")) and "Press Try again" in str(st.get("line")), f"{runs} {st}")


def joined_checks(work):
    for fn in (j_waits, j_beat, j_waiting, j_outcomes, j_unlisted, j_not_listed, j_reader, j_damaged, j_missing, j_missing_died, j_eject, j_unread, j_rename, j_kinds, j_ledger, j_second_limit, j_updated):
        try:
            fn(work)
        except Exception:  # noqa: BLE001
            check(f"{fn.__name__}: ran to its end", False, traceback.format_exc())


# ---------------------------------------------------------------- the pages themselves (--chrome)

def page_checks(work, port):
    print("N2 and N7 on the home page and on Your backups, in a hidden Chrome")
    import chrome_drive
    if not chrome_drive.find_chrome():
        skip("the pages in a browser", "no Chrome on this computer")
        return
    base, home, env, slot, dest, st = done_backup(work, "page")
    log = open(base / "server.log", "wb")
    server = subprocess.Popen([sys.executable, str(SCRIPTS / "posting_queue.py"), "serve", "--port", str(port)], stdout=log, stderr=log, env=t.child_env(env))
    try:
        with chrome_drive.Chrome(work=str(work), size=(1280, 1200)) as c:
            url = f"http://127.0.0.1:{port}"
            import urllib.request
            for _ in range(120):
                try:
                    urllib.request.urlopen(url + "/backup-job", timeout=2).read()
                    break
                except OSError:
                    time.sleep(0.5)
            bar = "document.getElementById('bkJob')"
            c.open(url + "/backups")
            c.wait_for(f"{bar} && !{bar}.hidden", 30)
            text = c.js(f"{bar}.innerText")
            check("Your backups, one card in: her Done bar, nothing added", "Safe to format your card." in text and not c.js(f"!!{bar}.querySelector('.bkwhich')"), text)
            second = add_card_slot(base, "EOS_DIGITAL 1")
            B.card_at(second, [(D4.replace(day=5, hour=9), 5)], first_number=2001)
            c.wait_for(f"!!{bar}.querySelector('.bkwhich')", 20)
            text = c.js(f"{bar}.innerText")
            check("... a second card goes in while the page is open: the bar says which card is meant",
                  "Safe to format your card." in text and "That is the card called EOS_DIGITAL." in text, text)
            os.rename(slot, base / "card1-out")
            c.wait_for(f"!{bar}.innerText.includes('Safe to format')", 20)
            check("... the card that was backed up is taken out, the other left in: the bar no longer says safe to format",
                  "Safe to format" not in c.js(f"{bar}.innerText"), c.js(f"{bar}.innerText"))
            os.rename(base / "card1-out", slot)
            c.open(url + "/home")
            c.wait_for("!!document.querySelector('#bkPan .bkwhich')", 30)
            c.wait_for("!!document.querySelector('#n1 .bkwhich')", 30)
            got = c.js("(() => { const q = s => [...document.querySelectorAll(s)].map(x => x.textContent); return {pan: q('#bkPan .bkwhich'), card: q('#n1 .bkwhich'), "
                       "note: q('#bkNote .bkwhich'), safe: q('#bkPan .bkleft')[0], grid: getComputedStyle(document.querySelector('#n1 .bkwhich')).display}; })()")
            line = ["That is the card called EOS_DIGITAL. The other card was not part of this backup."]
            check("the home page: the panel, the card and the note each name the card, under her line, as plain text",
                  got["pan"] == line and got["card"] == line and got["note"] == line and "safe to format" in got["safe"] and got["grid"] != "grid", str(got))
            os.rename(slot, base / "card1-out")
            c.wait_for("!document.querySelector('#bkPan').innerText.includes('safe to format')", 20)
            check("... and the panel stops saying safe to format when only the other card is left in", "safe to format" not in c.js("document.querySelector('#bkPan').innerText"))
            os.rename(base / "card1-out", slot)
            rec = json.loads((home / "backup-job.json").read_text(encoding="utf-8"))
            empty = base / "records-without-a-report"
            empty.mkdir()
            shutil.copy(str(Path(rec["records"]) / "manifest.json"), str(empty / "manifest.json"))
            rec.update(state="problem", line="The backup stopped with a problem.", records=str(empty))
            (home / "backup-job.json").write_text(json.dumps(rec), encoding="utf-8")
            c.open(url + "/backups")
            c.wait_for(f"{bar} && !{bar}.hidden", 30)
            btns = c.js(f"[...{bar}.querySelectorAll('.acts button')].map(b => b.textContent)")
            check("a stop with no report: Try again and Close, no See the report", btns == ["Try again", "Close"], str(btns))
            # D5 in the box: the line about a drive in a card reader, and the press that is their yes
            for reader in (False, True):
                set_rows(base, LaCie={"removable": reader})
                c.open(url + "/home")
                c.wait_for("!!document.getElementById('s1')", 30)
                c.js("document.getElementById('s1').click()")
                c.wait_for("!!document.querySelector('#bkDrives .dv')", 20)
                c.js("[...document.querySelectorAll('#bkDrives .dv')].find(x => x.innerText.includes('G PAPA')).click()")
                c.wait_for("!!document.querySelector('#bkFl .bkfrow')", 20)
                c.js("[...document.querySelectorAll('#bkFl .bkfrow')].find(x => x.innerText.includes('CLIENT WORK')).click()")
                c.wait_for("!!document.getElementById('bkHere')", 20)
                c.js("document.getElementById('bkHere').click()")
                c.wait_for("!!document.getElementById('bkAdd2')", 20)
                c.js("document.getElementById('bkAdd2').click()")
                c.wait_for("!!document.getElementById('bkSecHere')", 20)
                line = c.js("(document.getElementById('bkSecReader') || {}).textContent || ''")
                c.js("document.getElementById('bkSecHere').click()")
                sec = c.js("BK.state().SECOND")
                if reader:
                    check("the box: a second drive in a card reader says so above the press that picks it, and that press is the yes",
                          "LaCie is in a card reader." in line and sec.get("asked") is True, f"{line} {sec}")
                else:
                    check("the box: an ordinary second drive, no line and nothing extra sent", line == "" and sorted(sec) == ["d", "name", "path"], f"{line} {sec}")
            set_rows(base, LaCie={"removable": False})
            # D6 and D2 on the list, T20 in the box
            real = next(p.parent for p in (dest / ".studio").glob("*/manifest.json"))
            m = json.loads((real / "manifest.json").read_text(encoding="utf-8"))
            (real / "manifest.json").write_text(json.dumps(dict(m, unlisted=["DCIM/101CANON"])), encoding="utf-8")
            (home / "studio.json").write_bytes(b'{"drives": {"sess')
            for f in home.glob("studio.prev*"):
                f.unlink()
            c.open(url + "/backups")
            c.wait_for("!!document.querySelector('.chk')", 30)
            chk = c.js("[...document.querySelectorAll('.chk')].map(x => x.innerText).join('|')")
            check("Your backups: a card that could not be read whole says so in its row", UNLISTED in chk and "Every photo checked" not in chk, chk)
            c.open(url + "/home")
            c.wait_for("!!document.getElementById('s1')", 30)
            c.js("document.getElementById('s1').click()")
            c.wait_for("!!document.getElementById('bkMsg') && !document.getElementById('bkMsg').hidden", 20)
            check("the box, with settings that can't be read: it says so", "can't read" in c.js("document.getElementById('bkMsg').textContent").replace("\u2019", "'").lower(),
                  c.js("document.getElementById('bkMsg').textContent"))
    finally:
        server.terminate()
        server.wait(timeout=20)
        log.close()


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    ap.add_argument("--chrome", action="store_true", help="also the two pages in a hidden Chrome (run under tests/guard.py)")
    ap.add_argument("--port", type=int, default=9711)
    a = ap.parse_args()
    only = {x for x in a.only.split(",") if x}
    for k in ("STUDIO_DRIVES_FOR_TESTS", "STUDIO_BACKUP_JOB", "STUDIO_FOLDERS_FOR_TESTS"):
        os.environ.pop(k, None)
    os.environ["STUDIO_NO_WINDOWS_FOR_TESTS"] = "1"
    os.environ["STUDIO_IDEAS_POPUP_FOR_TESTS"] = "off"
    work = Path(tempfile.mkdtemp(prefix="drive-safety-job-")).resolve()     # (a drive is told by its path: spelled one way)
    os.environ["STUDIO_HOME"] = str(work / "never-used-home")     # nothing here may ever look at the real ~/.studio
    try:
        for name, fn in (("t21", t21_checks), ("d9", d9_checks), ("d18", d18_checks), ("t9", t9_checks), ("t9", t9_turned), ("t4", t4_checks), ("t33", t33_checks),
                         ("n2", n2_checks), ("n7", n7_checks), ("d6", d6_checks), ("says", says_checks), ("t5", t5_checks), ("t6", t6_checks),
                         ("t8", t8_checks), ("t20", t20_checks), ("t22", t22_checks), ("d2", d2_checks), ("t3", t3_checks), ("joined", joined_checks), ("page", lambda w: page_checks(w, a.port))):
            if name == "page" and not a.chrome:
                continue
            if only and name not in only:
                continue
            try:
                fn(work)
            except Exception:  # noqa: BLE001  (one group that breaks is a FAIL, and the others still run)
                check(f"{name}: the group ran to its end", False, traceback.format_exc())
    finally:
        shutil.rmtree(work, ignore_errors=True)
    if SKIPPED:
        print(f"\nSkipped: {len(SKIPPED)}")
    print(f"\n{'ALL OK' if not FAILED else str(len(FAILED)) + ' FAILED'}")
    for f in FAILED:
        print("   " + f)
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
