#!/usr/bin/env python3
"""kit_ready and the standing Single posts kit (Nicole's v36, section 13, third round): the ONE kit allowed an empty
numbered list. No browser, no page server.

    python3 tests/kit_ready_standing_check.py

Pretend kits under a scratch folder in /private/tmp; a scratch STUDIO_HOME; never the real ~/.studio.

  * the standing kit with an empty readable list: ready, no line; empty_ok True;
  * the standing kit with no list yet: the empty list is written (the box's own writer) and it is ready;
  * the standing kit with a list that can't be read: failed, and the list is never made again from nothing;
  * an ordinary post kit with no photos: not ready (her line), empty_ok False: every other kit as it was;
  * the vault with an empty list: as v29 (none, her vault line); empty_ok True;
  * the kit is told by its MARK, not its folder name ("Single posts" with no mark is an ordinary kit).

Every line says PASS or FAIL; exit 1 when something FAILED. Python 3.9, standard library only.
"""
import json
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parent / "plugins" / "the-engine" / "skills" / "studio-manager" / "scripts"
WORK = Path(tempfile.mkdtemp(prefix="hf-kitready-", dir="/private/tmp" if os.path.isdir("/private/tmp") else None))
os.environ["STUDIO_HOME"] = str(WORK / "studio")
os.environ["STUDIO_NO_WINDOWS_FOR_TESTS"] = "1"
sys.path.insert(0, str(SCRIPTS))
import kit_ready  # noqa: E402

FAILED = []
COUNT = [0]


def case(name, ok, detail=None):
    COUNT[0] += 1
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok or detail is None else "   " + repr(detail)[:300]))
    if not ok:
        FAILED.append(name)


def kit(name, rec, sheet=None, photos=()):
    d = WORK / "content" / name
    (d / ".kit").mkdir(parents=True, exist_ok=True)
    (d / "Photos").mkdir(exist_ok=True)
    (d / ".kit" / "kit.json").write_text(json.dumps(rec), encoding="utf-8")
    if sheet is not None:
        (d / ".kit" / "sheet.json").write_text(sheet if isinstance(sheet, str) else json.dumps(sheet), encoding="utf-8")
    for p in photos:
        (d / "Photos" / p).write_bytes(b"\xff\xd8\xff not really a photo")
    return d


def main():
    empty = {"single": True, "folder": "", "photos": [], "retired": []}
    sp = kit("Single posts", {"name": "Single posts", "single": True, "singles": True, "photos": []}, sheet=empty)
    case("the standing kit with an empty, readable list: ready, no line", kit_ready.look(sp, start=False) == {"state": "ready", "words": ""}, kit_ready.look(sp, start=False))
    case("... and empty_ok says so (for the designers)", kit_ready.empty_ok(sp) is True)

    sp2 = kit("Single posts 2", {"name": "Single posts 2", "single": True, "singles": True, "photos": []})
    got = kit_ready.look(sp2, start=True)
    lst = sp2 / ".kit" / "sheet.json"
    case("the standing kit with no list yet: the empty list is written, and it is ready", got["state"] == "ready" and lst.is_file()
         and json.loads(lst.read_text(encoding="utf-8")).get("photos") == [], (got, lst.is_file()))

    sp3 = kit("Single posts 3", {"name": "Single posts 3", "single": True, "singles": True, "photos": []}, sheet="{not a list")
    got = kit_ready.look(sp3, start=True)
    case("the standing kit with a list that can't be read: failed, and the list is left as it was (never made again from nothing)",
         got["state"] == "failed" and (sp3 / ".kit" / "sheet.json").read_text(encoding="utf-8") == "{not a list", got)
    case("... and empty_ok is False there", kit_ready.empty_ok(sp3) is False)

    plain = kit("Hannah", {"name": "Hannah", "photos": []}, sheet={"photos": [], "retired": []})
    got = kit_ready.look(plain, start=False)
    case("an ordinary post kit with an empty list and no photos: not ready (every other kit as it was)", got["state"] != "ready", got)
    case("... and empty_ok is False", kit_ready.empty_ok(plain) is False)

    named = kit("Single posts 4", {"name": "Single posts", "single": True, "photos": []}, sheet=empty)
    case("a kit called Single posts WITHOUT the mark is an ordinary single kit: not ready on an empty list", kit_ready.look(named, start=False)["state"] != "ready" and kit_ready.empty_ok(named) is False,
         kit_ready.look(named, start=False))

    v = kit("My vault", {"name": "My vault", "vault": True}, sheet={"photos": [], "retired": []})
    got = kit_ready.look(v, start=False)
    case("the vault with an empty list: as v29 (none, its own line); empty_ok True", got["state"] == "none" and got["words"] == kit_ready.VAULT_NONE and kit_ready.empty_ok(v) is True, got)

    print()
    print("%d of %d passed%s" % (COUNT[0] - len(FAILED), COUNT[0], "" if not FAILED else "; FAILED: %d" % len(FAILED)))
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
