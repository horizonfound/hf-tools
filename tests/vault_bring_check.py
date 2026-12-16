#!/usr/bin/env python3
"""The old My vault post kit's reels, talking reels and designs become single posts (Nicole's v36, section 13;
single_posts.py bring-vault), our way: plan first, log first, nothing moved or copied, safe twice.

    python3 tests/vault_bring_check.py [--work <a folder under /private/tmp>]

  * a vault with a photo reel, a talking reel (a record with its video) and a carousel design of theirs, and the
    Assistant's own untouched first design (which is not theirs and is not brought);
  * --dry-run lists the plan and writes nothing;
  * bring-vault: the plan is in the vault's hidden brought-to-singles.json before the posts, each piece becomes a post
    in the standing Single posts kit with "home" the vault's folder and a deterministic id, and no file of the vault
    moved or changed; the version before of single-posts.json kept;
  * run again: nothing added, nothing changed; bring_vault_if_needed does nothing once done;
  * the Single posts page lists them ("Made in your old vault"), and each opens on the vault's own page;
  * the vault's folder renamed by hand: a brought post still opens and renames the vault's own reel (found by its mark),
    never the standing kit's reel of the same id; the vault gone: open and rename refuse and write nothing.

Every line says PASS, FAIL or SKIP; exit 1 only when something FAILED. Python 3.9, standard library only. A Mac
(the pretend photos are drawn with sips); elsewhere SKIP, exit 0.
"""
import argparse
import hashlib
import json
import os
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPTS = ROOT / "plugins" / "the-engine" / "skills" / "studio-manager" / "scripts"
sys.path.insert(0, str(HERE))
import vault_core_check as core  # noqa: E402
from vault_core_check import A, B, case, group, tree  # noqa: E402


def skip(line):
    print("SKIP  " + line)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def standing(s):
    for d in sorted(s.content.iterdir()):
        try:
            if json.loads((d / ".kit" / "kit.json").read_text()).get("singles") is True:
                return d
        except (OSError, ValueError):
            pass
    return None


def posts_of(kit):
    return json.loads((kit / ".kit" / "single-posts.json").read_text(encoding="utf-8")).get("posts") or []


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--work")
    ap.add_argument("--port", type=int, default=9946)
    a = ap.parse_args()
    if not Path("/usr/bin/sips").exists():
        skip("the pretend photos are drawn with the Mac's own sips: nothing to run on this computer")
        return 0
    work = Path(a.work).resolve() if a.work else Path(tempfile.mkdtemp(prefix="hf-bring-", dir="/private/tmp"))
    if Path("/private/tmp") not in work.parents:
        print("STOP: --work must be under /private/tmp.")
        return 2
    run = work / time.strftime("run-%H%M%S")
    (run / "home").mkdir(parents=True)
    s = core.Run(run, a.port)
    s.env.update(STUDIO_FIRST_DESIGN_FOR_TESTS="plain", PHOTO_WORDS_PRETEND="none", FACES_PRETEND="none")
    os.environ.update(s.env)
    sys.path.insert(0, str(SCRIPTS))
    import design
    import single_posts as SP
    import vault

    group("(two shoots and the vault, with pieces of theirs in it)")
    s.fake(s.target, "Fake beach", 8)
    s.fake(s.target, "Other farm", 8)
    code, out = s.cmd("vault.py", "ensure")
    case("the vault is made", code == 0, out[-200:])
    v = s.vault()
    code, out = s.cmd("vault.py", "relist")
    rows = s.rows()
    case("its list has the two shoots' photos", len(rows) == 16, len(rows))
    # a photo reel of theirs (a pick), as the reel page would have saved it
    (v / ".kit" / "reel-page.json").write_text(json.dumps({"v": 1, "saved": {"kind": "photos", "picks": [{"n": rows[0]["n"], "h": ""}, {"n": rows[1]["n"], "h": ""}], "mine": True},
                                                            "moments": [], "rev": 3}), encoding="utf-8")
    # a talking reel with its video, as hers held it
    (v / "Talking").mkdir(exist_ok=True)
    (v / "Talking" / "talk.mov").write_bytes(os.urandom(4000))
    (v / ".kit" / "talking.json").write_text(json.dumps({"v": 1, "video": "talk.mov", "rev": 2}), encoding="utf-8")
    # the Assistant's own first design (untouched), then a design of theirs: a new one, changed (rev 1)
    design.ensure_design(v, design.CAROUSEL)
    code2, j2 = design.new_design(v, kind=design.CAROUSEL, name="Favorites")
    theirs = j2["design"]["id"] if code2 == 200 else None
    if theirs:
        f = design.design_path(v, theirs, design.CAROUSEL)
        d = json.loads(f.read_text(encoding="utf-8"))
        d["rev"] = 1
        d.pop("made_by", None)
        f.write_text(json.dumps(d), encoding="utf-8")
    all_designs = design.list_designs(v, design.CAROUSEL)
    case("the vault holds the Assistant's untouched first design and one of theirs", theirs is not None and len(all_designs) >= 2
         and any(design.untouched(v, x, design.CAROUSEL) for x in all_designs), [(x["id"], x.get("rev"), x.get("made_by")) for x in all_designs])
    before_vault = {k: h for k, h in tree(v).items() if "brought-to-singles" not in k}

    group("the plan: --dry-run writes nothing")
    code, out = s.cmd("single_posts.py", "bring-vault", "--dry-run")
    untouched_id = next(x["id"] for x in all_designs if design.untouched(v, x, design.CAROUSEL))
    case("`single_posts.py bring-vault --dry-run` lists what would be brought: the reel, the talking reel, the design of theirs, not the untouched one",
         code == 0 and "Would bring 3" in out and " reel v1:" in out and " talk v1:" in out and (" design %s:" % theirs) in out and untouched_id not in out, out[-600:])
    case("... and wrote nothing: no log, no Single posts kit", not (v / ".kit" / "brought-to-singles.json").exists() and standing(s) is None)
    plan = SP.bring_vault(dry_run=True)
    case("bring_vault(dry_run=True): found 3, brought 0, the plan with deterministic ids", plan["found"] == 3 and plan["brought"] == 0
         and sorted(x["id"] for x in plan["plan"]) == sorted(["vault:reel:v1", "vault:talk:v1", "vault:design:" + theirs]), plan)
    case("the untouched first design is not in the plan", all(x["ref"] != all_designs[-1]["id"] or x["ref"] == theirs for x in plan["plan"]), plan["plan"])

    group("bring-vault, for real")
    pre = SP.standing_kit(make=True)                # the standing kit exists first, with an empty record, so there is a version before to keep
    SP.save_posts(pre, {"v": 1, "posts": []})
    case("the standing Single posts kit can be made first (its record is written by the first post)", pre is not None and standing(s) == pre
         and (pre / ".kit" / "single-posts.json").is_file())
    os.environ["STUDIO_BRING_VAULT_UNREAD_FOR_TESTS"] = "1"     # a part of the vault that cannot be read just now
    got = SP.bring_vault()
    os.environ.pop("STUDIO_BRING_VAULT_UNREAD_FOR_TESTS", None)
    kit = standing(s)
    case("brought 3, nothing already; the standing Single posts kit is made", got["found"] == 3 and got["brought"] == 3 and got["already"] == 0 and kit is not None, got)
    log0 = json.loads((v / ".kit" / "brought-to-singles.json").read_text(encoding="utf-8"))
    case("with a part that could not be read, the log is NOT marked done (never taken for 'nothing there')", got.get("whole") is False and "done" not in log0, sorted(log0))
    case("... so the post kits page's next look runs it again; this time every part reads and it is done, nothing brought twice",
         SP.bring_vault_if_needed() is False and "done" in json.loads((v / ".kit" / "brought-to-singles.json").read_text(encoding="utf-8")) and len(posts_of(kit)) == 3)
    case("... and the log's version before is kept beside it (brought-to-singles.prev.json)", (v / ".kit" / "brought-to-singles.prev.json").is_file()
         and "done" not in json.loads((v / ".kit" / "brought-to-singles.prev.json").read_text(encoding="utf-8")))
    log = json.loads((v / ".kit" / "brought-to-singles.json").read_text(encoding="utf-8"))
    case("the log in the vault's hidden folder: the plan, when it was planned, what was brought, done", set(log) >= {"plan", "planned", "brought", "done", "vault"}
         and sorted(log["brought"]) == sorted(x["id"] for x in plan["plan"]), sorted(log))
    posts = posts_of(kit)
    case("three posts in single-posts.json, each with home = the vault's folder, from_vault, its kind and the piece's id, no files",
         len(posts) == 3 and all(p.get("home") == v.name and p.get("from_vault") is True and p["photos"] == [] and p["videos"] == [] for p in posts)
         and {p["kind"] for p in posts} == {"photos", "talking", "carousel"}
         and all((p.get("reel") == "v1") if p["kind"] == "photos" else (p.get("talk") == "v1") if p["kind"] == "talking" else (p.get("design") == theirs) for p in posts), posts)
    after_vault = {k: h for k, h in tree(v).items() if "brought-to-singles" not in k}
    case("nothing in the vault's folder moved or changed (only the log is new)", after_vault == before_vault,
         sorted(k for k in set(after_vault) | set(before_vault) if after_vault.get(k) != before_vault.get(k))[:6])
    case("the version before of single-posts.json is kept", (kit / ".kit" / "single-posts.prev.json").is_file())
    pages = [SP.page_for(kit, p) for p in posts]
    case("each opens on the vault's own page (its kit in the address), by kind", all("kit=My%20vault" in u for u in pages)
         and any("/reel.html" in u and "kind=photos" in u for u in pages) and any("/talking.html" in u for u in pages) and any("/design.html" in u and "design=" + theirs in u for u in pages), pages)
    # twice
    h1 = sha(kit / ".kit" / "single-posts.json")
    got2 = SP.bring_vault()
    case("run again: found 3, brought 0, already 3; the record byte for byte as it was", got2["brought"] == 0 and got2["already"] == 3 and sha(kit / ".kit" / "single-posts.json") == h1, got2)
    case("bring_vault_if_needed does nothing once the log says done", SP.bring_vault_if_needed() is False and sha(kit / ".kit" / "single-posts.json") == h1)
    code, out = s.cmd("single_posts.py", "bring-vault")
    case("the command, run again, says the same in plain words", code == 0 and "Found 3" in out and "0 brought" in out and "3 already there" in out and "Nothing was moved or deleted." in out, out[-300:])

    group("the Single posts page and the chat's list")
    listed = SP.all_posts()
    case("the page's list has the three, each with 'Made in your old vault' as its note and no file count of its own",
         len(listed) == 3 and all(x.get("files") is None and x.get("note") == "Made in your old vault" for x in listed)
         and {x["name"] for x in listed} == {p["name"] for p in posts}, listed[:1])
    html = SP.page_html()
    # v42 (Nicole, Dec 15): the card draws it as its own line under the date (.from); the page has no libcard now
    case("the page draws the note on the card, under its date (v42)", "p.note" in html and 'class="from"' in html and "libcard" not in html)
    code, out = s.cmd("single_posts.py", "list")
    case("`single_posts.py list` names them", code == 0 and all(p["name"] in out for p in posts), out[-400:])
    # a post with home is opened on the home kit, never the standing one
    pid = next(p["id"] for p in posts if p["kind"] == "photos")
    ok, url = SP.open_post(pid)
    case("open_post on a brought post gives the vault's page (its reel made the open one there)", ok is True and "kit=My%20vault" in str(url), url)

    group("a brought post when the vault's folder is renamed by hand, or is gone (review, Dec 2)")
    import reel_page
    import reels
    own_url = SP.make_empty("photos")               # the standing kit's own photo reel post: its reel is v1 too
    own = next(p for p in posts_of(kit) if not p.get("home") and p["kind"] == "photos")
    def standing_reels():
        return [(x["id"], x["name"]) for x in reels.listed(reel_page.load(kit), reel_page.REEL_FIRST)]
    before_own = standing_reels()
    case("the standing kit's own photo post has reel " + str(own.get("reel")) + ", the same id as the brought reel's", own.get("reel") == "v1" and "kit=Single" in own_url, (own, own_url))
    moved = v.parent / "My old vault"
    os.rename(v, moved)                              # renamed by hand in Finder
    ok, url = SP.open_post(pid)
    case("open_post on the brought post finds the vault by its mark, under its new name, never the standing kit",
         ok is True and "kit=My%20old%20vault" in str(url) and "Single" not in str(url), url)
    ok, words, _n = SP.rename_post(pid, "Renamed migrated")
    vault_reels = [(x["id"], x["name"]) for x in reels.listed(reel_page.load(moved), reel_page.REEL_FIRST)]
    case("rename_post renames the vault's own reel, and the standing kit's reels are as they were", ok is True and ("v1", "Renamed migrated") in vault_reels
         and standing_reels() == before_own, (vault_reels, standing_reels(), before_own))
    away = run / "moved away"
    os.rename(moved, away)                           # the vault gone from Your Content (its drive unplugged, or moved)
    rec_before = sha(kit / ".kit" / "single-posts.json")
    ok, words = SP.open_post(pid)
    case("with the vault gone, open_post refuses in plain words and opens nothing else", ok is False and words == SP.OUR_WORDS["cant_open"], (ok, words))
    ok, words, _n = SP.rename_post(pid, "Another name")
    case("... and rename_post refuses, writing nothing: the standing kit's reels and the posts record as they were",
         ok is False and standing_reels() == before_own and sha(kit / ".kit" / "single-posts.json") == rec_before, (ok, words, standing_reels()))
    os.rename(away, moved)

    print()
    n_fail = len(core.FAILED)
    print("%d of %d passed%s" % (core.COUNT[0] - n_fail, core.COUNT[0], "" if not n_fail else "; FAILED: %d" % n_fail))
    for f in core.FAILED:
        print("  FAILED:", f)
    return 1 if n_fail else 0


if __name__ == "__main__":
    sys.exit(main())
