#!/usr/bin/env python3
"""Smiles in the photo search, and no "Describe my photos" offer on the post kit page (Nicole's v36, sections 8
and 3; photo_words.py, vault.py, vault_page.py, library_page.py).

    python3 tests/guard.py 3000 python3 tests/photo_words_v36_check.py [--port 9983] [--work <folder under /private/tmp>]

On pretend post kits it makes itself (tests/fake_kit.py, under /private/tmp; a scratch STUDIO_HOME; never the real
~/.studio, no drive; STUDIO_NO_WINDOWS_FOR_TESTS). The classifier and the smile check are pretend ones
(PHOTO_WORDS_PRETEND: a file of photo name -> tags, an entry may carry {"smiles": n}), so nothing asks the Mac's
Vision or Core Image.

  * with_smiles: "smiling" goes first when a face smiles, nothing changes otherwise, None stays None;
  * smiles(): the pretend table's count, 0 for a photo with no entry, None for "none" and for a table that can't be
    read, [] for nothing asked;
  * the real check's script asks Core Image for faces with CIDetectorSmile and the picture's own turn;
  * the job: a photo the pretend check sees a smile in is tagged "smiling" first, the others are not; a second run
    writes nothing; the check not answering only leaves the tag off (the classifier's tags are still recorded);
  * `photo_words.py smiles`: a kit tagged before the smile check gets "smiling" where a smile is seen now, the
    version before kept, twice writes nothing; no answer stops in plain words with nothing written; a PC says so;
    the vault's run writes into each shoot's own file;
  * her rule: laugh, smile, happy, grin and joy also find a photo tagged "smiling" (vault.found, and the same rule
    in the two pages' scripts);
  * the post kit page: the "Describe my photos" offer is hidden for good (data-off), her "getting ready" line still
    there; the switch MORE_ON_PAGE puts the offer back.

Every line says PASS, FAIL or SKIP; exit 1 only when something FAILED. Python 3.9, standard library only. A Mac
(the pretend photos are drawn with the Mac's own sips); anywhere else it says SKIP and exits 0.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPTS = ROOT / "plugins" / "the-engine" / "skills" / "studio-manager" / "scripts"
sys.path.insert(0, str(HERE))
import vault_core_check as core  # noqa: E402
from vault_core_check import A, B, case, group  # noqa: E402
from photo_words_check import World, skip, sha  # noqa: E402

# Fake beach (8 photos): 002 and 005 smile; Other farm (9 photos): tags without smiles, then a smile seen in 003
TABLE = {
    "beach-001.jpg": ["outdoor", "beach"],
    "beach-002.jpg": {"tags": ["ring", "jewelry"], "faces": 1, "smiles": 1},
    "beach-003.jpg": {"tags": ["sand"], "faces": 2, "smiles": 0},
    "beach-005.png": {"tags": ["cake"], "smiles": 3},
    "BEACH-007.JPG": {"tags": ["smiling", "dog"], "smiles": 2},        # the classifier itself said smiling: once only
}
LATER = dict(TABLE, **{"beach-003.jpg": {"tags": ["sand"], "faces": 2, "smiles": 2}})


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--port", type=int, default=9983)
    ap.add_argument("--work")
    a = ap.parse_args()
    if not Path("/usr/bin/sips").exists():
        skip("the pretend photos are drawn with the Mac's own sips: nothing to run on this computer")
        return 0
    if a.port in (8790, 8791, 8792, 8799):
        print("STOP: that port is the real Assistant's.")
        return 2
    work = Path(a.work).resolve() if a.work else Path(tempfile.mkdtemp(prefix="hf-smiles-", dir="/private/tmp")).resolve()
    if Path("/private/tmp") not in work.parents:
        print("STOP: --work must be under /private/tmp.")
        return 2
    work.mkdir(parents=True, exist_ok=True)
    (work / "home").mkdir(exist_ok=True)
    s = World(work, a.port)
    s.table.write_text(json.dumps(TABLE), encoding="utf-8")
    os.environ.update(STUDIO_HOME=str(s.studio), STUDIO_NO_WINDOWS_FOR_TESTS="1", HOME=str(work / "home"))
    try:
        s.fake(s.target, "Fake beach", 8)
        s.fake(s.target, "Other farm", 9)

        group("with_smiles and smiles() (the pretend check)")
        code, out = s.py("""
import json, photo_words as pw
print(json.dumps({
  "two": pw.with_smiles(["a", "b"], 2), "zero": pw.with_smiles(["a"], 0), "neg": pw.with_smiles(["a"], -1),
  "none": pw.with_smiles(None, 3), "has": pw.with_smiles(["x", "smiling"], 1), "notint": pw.with_smiles(["a"], "2"),
  "empty_tags": pw.with_smiles([], 1), "tag": pw.SMILE_TAG, "batch": pw.SMILE_BATCH,
  "pretend": pw.smiles([("/no/such/small.jpg", "beach-002.jpg"), ("/x", "beach-001.jpg"), ("/y", "nothing.jpg"), ("/z", "beach-005.png")]),
  "nothing": pw.smiles([]),
}))""")
        try:
            q = json.loads(out.splitlines()[-1])
        except (ValueError, IndexError):
            q = {}
        case("\"smiling\" goes first when a face smiles; 0, a minus, a word, or already there: the tags as they are; None stays None",
             q.get("two") == ["smiling", "a", "b"] and q.get("zero") == ["a"] and q.get("neg") == ["a"] and q.get("none") is None
             and q.get("has") == ["x", "smiling"] and q.get("notint") == ["a"] and q.get("empty_tags") == ["smiling"], out[-500:])
        case("the tag is \"smiling\"; the Mac is asked 24 photos at a time", q.get("tag") == "smiling" and q.get("batch") == 24, q)
        case("the pretend check gives the table's count, 0 for a list entry or a photo not in the table, and [] for nothing asked",
             q.get("pretend") == [1, 0, 0, 3] and q.get("nothing") == [], q.get("pretend"))
        code, out = s.py("import photo_words as pw; print(pw.smiles([('/x', 'beach-002.jpg')]))", env=s.pc)
        case("\"none\" (a computer with no check): no answer", out.splitlines()[-1:] == ["None"], out)
        code, out = s.py("import photo_words as pw; print(pw.smiles([('/x', 'beach-002.jpg')]))", env=s.broken)
        case("a table that can't be read: no answer", out.splitlines()[-1:] == ["None"], out)
        code, out = s.py("import photo_words as pw; j = pw.SMILE_JS; print(all(w in j for w in ('CIDetectorTypeFace', 'CIDetectorSmile', 'CIDetectorImageOrientation', 'hasSmile', 'CIDetectorAccuracyHigh', 'Orientation')))")
        case("the real check's script asks Core Image's face detector for smiles, with the picture's own turn, at high accuracy", out.splitlines()[-1:] == ["True"], out)

        group("the job tags a smiling photo \"smiling\" first")
        before = s.photos(A)
        code, out = s.cmd("photo_words.py", "tag", A)
        w = s.words(A)
        case("`photo_words.py tag`: 8 of 8 done", code == 0 and len(w) == 8, (code, out[-200:]))
        case("the photo the check sees a smile in: \"smiling\" first, then the classifier's tags",
             w.get(s.n(A, "beach-002.jpg"), {}).get("tags") == ["smiling", "ring", "jewelry", "one person"] and w.get(s.n(A, "beach-005.png"), {}).get("tags") == ["smiling", "cake"], w.get(s.n(A, "beach-002.jpg")))
        case("faces that do not smile, and a photo with no face: no smiling", w.get(s.n(A, "beach-003.jpg"), {}).get("tags") == ["sand", "people"] and w.get(s.n(A, "beach-001.jpg"), {}).get("tags") == ["outdoor", "beach"], w.get(s.n(A, "beach-003.jpg")))
        case("the classifier's own \"smiling\" is kept once, not doubled", w.get(s.n(A, "BEACH-007.JPG"), {}).get("tags") == ["smiling", "dog"], w.get(s.n(A, "BEACH-007.JPG")))
        raw = s.store(A).read_bytes()
        code, out = s.cmd("photo_words.py", "tag", A)
        case("run again: nothing written", code == 0 and s.store(A).read_bytes() == raw)
        case("every photo byte for byte unchanged", s.photos(A) == before)
        # the check not answering only leaves the tag off: a table with tags for Other farm, smiles from "none"
        plain = {k: (v["tags"] if isinstance(v, dict) else v) for k, v in TABLE.items()}
        no_smile_env = dict(s.quick, PHOTO_WORDS_PRETEND=s.file("plain-tags.json", plain))
        code, out = s.cmd("photo_words.py", "tag", B, env=no_smile_env)
        wb = s.words(B)
        case("a table with no smile counts (as a check that saw none): the classifier's tags are recorded, no smiling",
             code == 0 and len(wb) == 9 and wb.get(s.n(B, "beach-002.jpg"), {}).get("tags") == ["ring", "jewelry"] and not any("smiling" in (e.get("tags") or []) for k, e in wb.items() if k != s.n(B, "BEACH-007.JPG")), wb.get(s.n(B, "beach-002.jpg")))
        code, out = s.py("""
import photo_words as pw
calls = []
pw.classify, pw.smiles = (lambda items: [["t"] for _ in items]), (lambda items: calls.append(len(items)) or None)
from pathlib import Path
print(pw.run_job(Path(%r)), calls)""" % str(s.kit(B)), env=s.quick)
        case("inside run_job, a smile check that gives no answer still lets the classifier's tags through (nothing is undone, nothing stops)",
             out.splitlines()[-1].startswith("0 ") and "[9]" in out.splitlines()[-1] or out.splitlines()[-1].startswith("0 ["), out[-300:])

        group("`photo_words.py smiles`: a kit tagged before the smile check")
        later_env = dict(s.quick, PHOTO_WORDS_PRETEND=s.file("later-tags.json", LATER))
        raw_b = s.store(B).read_bytes()
        code, out = s.cmd("photo_words.py", "smiles", B, env=later_env)
        wb = s.words(B)
        case("it adds \"smiling\" first to the photos the Mac sees a smile in now, and says how many", code == 0 and "Done: 3 photos tagged smiling." in out
             and wb.get(s.n(B, "beach-002.jpg"), {}).get("tags") == ["smiling", "ring", "jewelry"] and wb.get(s.n(B, "beach-003.jpg"), {}).get("tags") == ["smiling", "sand"]
             and wb.get(s.n(B, "beach-001.jpg"), {}).get("tags") == ["outdoor", "beach"], (out[-300:], wb.get(s.n(B, "beach-003.jpg"))))
        case("the version before is kept", (s.kit(B) / ".kit" / "photo-words.prev.json").read_bytes() == raw_b)
        raw_b2 = s.store(B).read_bytes()
        code, out = s.cmd("photo_words.py", "smiles", B, env=later_env)
        case("run again: \"Done: 0 photos tagged smiling.\" and nothing written", code == 0 and "Done: 0 photos tagged smiling." in out and s.store(B).read_bytes() == raw_b2, out[-200:])
        code, out = s.cmd("photo_words.py", "smiles", A, env=s.broken)
        case("the Mac not answering: stopped in plain words, exit 1, nothing written", code == 1 and "didn't answer" in out and "Run it again." in out and s.store(A).read_bytes() == raw, out[-200:])
        code, out = s.cmd("photo_words.py", "smiles", A, env=s.pc)
        case("a PC: the PC note, exit 3, nothing written", code == 3 and out.startswith("NOTE:") and s.store(A).read_bytes() == raw, out[-200:])
        case("no place on this computer in what the command says", not s.no_path(out), out)

        group("the vault's run writes into each shoot's own file")
        code, out = s.cmd("vault.py", "ensure", env=s.quiet)
        v = s.vault()
        code, out = s.cmd("vault.py", "relist", env=s.quiet)
        # take the smiles out of Other farm's record again so the vault's run has something to add there
        code, out = s.py("""
import photo_words as pw
from pathlib import Path
def change(photos):
    for e in photos.values():
        if "smiling" in e.get("tags", []): e["tags"].remove("smiling")
print(pw.update(Path(%r), change))""" % str(s.kit(B)), env=s.quick)
        raw_b3 = s.store(B).read_bytes()
        code, out = s.cmd("photo_words.py", "smiles", "My vault", env=later_env)
        wb = s.words(B)
        case("`photo_words.py smiles \"My vault\"`: Other farm's own file gets the smiling tags; the vault keeps no file of tags", code == 0 and "Done:" in out
             and wb.get(s.n(B, "beach-003.jpg"), {}).get("tags") == ["smiling", "sand"] and not (v / ".kit" / "photo-words.json").exists(), (out[-200:], wb.get(s.n(B, "beach-003.jpg"))))
        case("... with Other farm's version before kept", (s.kit(B) / ".kit" / "photo-words.prev.json").read_bytes() == raw_b3)

        group("a kit tagged in version 12 (no smile check then): the job reads it for smiles by itself, no chat")
        code, out = s.py("""
import photo_words as pw
from pathlib import Path
def change(photos):
    for e in photos.values():
        if "smiling" in e.get("tags", []): e["tags"].remove("smiling")
        e.pop("smiles_at", None)
print(pw.update(Path(%r), change))""" % str(s.kit(B)), env=s.quick)
        # the classifier would say something else now ("zz"): the job must NOT ask it again for these, only for smiles
        v13 = {k: {"tags": ["zz"], "smiles": (v.get("smiles", 0) if isinstance(v, dict) else 0)} for k, v in LATER.items()}
        v13_env = dict(s.quick, PHOTO_WORDS_PRETEND=s.file("v13-tags.json", v13))
        code, out = s.py("import json, photo_words as pw; from pathlib import Path; x = pw.survey(Path(%r)); print(json.dumps([x['done'], x['total'], len(x['need']), len(x['smile_only'])]))" % str(s.kit(B)), env=v13_env)
        case("tagged before v36 counts as still to be read (so the page says it is still reading, never a bare 'Nothing matches')",
             out.splitlines()[-1:] == ["[0, 9, 9, 9]"], out[-300:])
        code, out = s.py("import json, photo_words as pw; from pathlib import Path; print(pw.opened(Path(%r)))" % str(s.kit(B)), env=v13_env)
        case("opening it (the library's own trigger) starts the job by itself", out.splitlines()[-1:] == ["True"], out[-300:])
        end = time.time() + 120
        while time.time() < end:
            wb = s.words(B)
            if all(e.get("smiles_at") for e in wb.values()) and len(wb) == 9:
                break
            time.sleep(1)
        wb = s.words(B)
        case("the job adds \"smiling\" where the Mac sees a smile now, keeps every tag as it was (the classifier not asked again), and notes the look",
             wb.get(s.n(B, "beach-003.jpg"), {}).get("tags") == ["smiling", "sand"] and wb.get(s.n(B, "beach-002.jpg"), {}).get("tags") == ["smiling", "ring", "jewelry"]
             and wb.get(s.n(B, "beach-001.jpg"), {}).get("tags") == ["outdoor", "beach"] and not any("zz" in (e.get("tags") or []) for e in wb.values())
             and all(e.get("smiles_at") for e in wb.values()), {k: e.get("tags") for k, e in wb.items()})
        code, out = s.py("import json, photo_words as pw; from pathlib import Path; x = pw.survey(Path(%r)); print(json.dumps([x['done'], x['total'], len(x['need'])]))" % str(s.kit(B)), env=v13_env)
        raw_b4 = s.store(B).read_bytes()
        code2, out2 = s.cmd("photo_words.py", "tag", B, env=v13_env)
        case("then every photo is read, and a run again writes nothing", out.splitlines()[-1:] == ["[9, 9, 0]"] and s.store(B).read_bytes() == raw_b4, (out[-200:], out2[-200:]))

        group("her rule: a smile word also finds \"smiling\"")
        code, out = s.py("""
import json, vault
f, w = vault.found, vault.search_words
print(json.dumps([vault.SMILE_WORDS == ("laugh", "smil", "happy", "grin", "joy"),
  f(w("laughing"), "smiling beach"), f(w("smile"), "a smiling kid"), f(w("happy"), "smiling"), f(w("grin"), "smiling"), f(w("joy"), "smiling"),
  f(w("laughing beach"), "smiling beach"), f(w("laughing dog"), "smiling beach"), f(w("dog"), "smiling"), f(w("smiling"), "smiling"),
  f(w("laughing"), "people laughing"), f(w("happiness"), "smiling"), f(w("joyful"), "smiling")]))   # "happiness" starts with happi, not happy: her list, as it is""")
        try:
            r = json.loads(out.splitlines()[-1])
        except (ValueError, IndexError):
            r = []
        case("vault.found: laugh, smile, happy, grin and joy (and words starting with them) find a photo tagged smiling; the other words must still match; an unrelated word does not",
             r == [True, True, True, True, True, True, True, False, False, True, True, False, True], (r, out[-300:]))
        src = {p.name: p.read_text(encoding="utf-8") for p in (SCRIPTS / "vault_page.py", SCRIPTS / "library_page.py")}
        case("the two pages' scripts carry the same rule (the regex on laugh|smil|happy|grin|joy and 'smiling')",
             all("/^(laugh|smil|happy|grin|joy)/.test(w)" in t and "indexOf('smiling') > -1" in t for t in src.values()))

        group("the post kit page: no \"Describe my photos\" offer (section 3)")
        code, out = s.py("""
import photo_words as pw
from pathlib import Path
import kit
k = Path(%r); rec = kit.load_rec(k)
m, css, tail = pw.page_parts(k, rec)
a = "data-off='1'" in m and "id='pwMore' hidden data-off" in m and "hasAttribute('data-off')" in tail and "id='pwGetting' role='status' hidden" in m
pw.MORE_ON_PAGE = True
m2, _, _ = pw.page_parts(k, rec)
print(pw.__dict__.get("MORE_ON_PAGE"), a, "data-off" not in m2 and "id='pwMore' hidden" in m2)""" % str(s.kit(A)))
        case("MORE_ON_PAGE is off: the offer's box is hidden for good (data-off), the script honours it, her getting-ready line is still there; the switch on puts the offer back",
             out.splitlines()[-1:] == ["True True True"], out[-300:])
        code, out = s.py("import photo_words as pw; print(pw.MORE_ON_PAGE)")
        case("the switch is off in the code as shipped", out.splitlines()[-1:] == ["False"], out)
        s.start()
        code, _, raw_page = s.http("GET", s.kit_page(A))
        page = raw_page.decode("utf-8", "replace")
        case("the post kit page as served: the offer hidden with data-off, the line to copy still in the page for the chat's own way",
             code == 200 and re.search(r"id='pwMore'[^>]*\bhidden data-off='1'", page) is not None and "Describe my photos for Fake beach" in page, page[page.find("id='pw'"):][:300])
    finally:
        s.stop()
        if not a.work:
            shutil.rmtree(work, ignore_errors=True)     # this run's own scratch folder, made a moment ago
    n, bad = core.COUNT[0], core.FAILED
    print(f"\n{n - len(bad)} of {n} passed" + (f"; FAILED: {len(bad)}" if bad else ""))
    for f in bad:
        print("  FAILED: " + f)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
