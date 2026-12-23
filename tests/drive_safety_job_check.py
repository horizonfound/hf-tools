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

Everything is pretend: a scratch STUDIO_HOME per group, pretend drives and cards (temp folders handed over
through STUDIO_DRIVES_FOR_TESTS, so the drives really plugged in are never looked at). No browser, no page
server, no port, no window. Nothing on the real ~/.studio, no real card or drive.

    python3 tests/drive_safety_job_check.py [--only t21,d9,d18,t9]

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
          whole == json.dumps(json.loads(whole.decode("utf-8")), indent=1).encode("utf-8"), whole[:200])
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

    # a job whose OWN record reached done keeps its Done view, whatever is culled afterwards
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


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    only = {x for x in a.only.split(",") if x}
    for k in ("STUDIO_DRIVES_FOR_TESTS", "STUDIO_BACKUP_JOB", "STUDIO_FOLDERS_FOR_TESTS"):
        os.environ.pop(k, None)
    os.environ["STUDIO_NO_WINDOWS_FOR_TESTS"] = "1"
    os.environ["STUDIO_IDEAS_POPUP_FOR_TESTS"] = "off"
    work = Path(tempfile.mkdtemp(prefix="drive-safety-job-"))
    os.environ["STUDIO_HOME"] = str(work / "never-used-home")     # nothing here may ever look at the real ~/.studio
    try:
        for name, fn in (("t21", t21_checks), ("d9", d9_checks), ("d18", d18_checks), ("t9", t9_checks)):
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
