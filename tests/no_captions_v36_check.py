#!/usr/bin/env python3
"""No captions anywhere (Nicole's v36, section 4, Dec 1: "We're no longer doing captions at all"): the lines a page
of the posting side shows never send a photographer to write a caption.

    python3 tests/no_captions_v36_check.py [--before-join]

Reads the words tables of the pages that end in "it's in your posting queue" (the reel page's queue lines, Lane R's
file) and the post kit's and posting queue's own (Lane H's), as text; nothing is served or run. The one known line,
the reel page's q_in ("... Write its caption in your post kit whenever you're ready."), is Lane R's to change: Lane
H's fix round asked for it as an exact edit. With --before-join a hit in another lane's file is said as WAIT and
does not fail (that is how it runs on Lane H's own branch); without it (the join, and GitHub) every hit FAILS.
Every line says PASS, WAIT or FAIL; exit 1 only when something FAILED. Python 3.9, standard library only.
"""
import os
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "plugins" / "the-engine" / "skills" / "studio-manager" / "scripts"
os.environ.setdefault("STUDIO_HOME", tempfile.mkdtemp(prefix="no-captions-v36-"))
os.environ["STUDIO_NO_WINDOWS_FOR_TESTS"] = "1"
sys.path.insert(0, str(SCRIPTS))

BEFORE_JOIN = "--before-join" in sys.argv[1:]
RESULTS = []
OURS = {"kit", "posting_queue"}          # Lane H's files; anything else is another lane's


def case(name, ok, detail=""):
    RESULTS.append(ok)
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "   [%s]" % str(detail)[:600]), flush=True)


def lines_of(mod, tables):
    out = []
    for t in tables:
        for k, v in (getattr(mod, t, None) or {}).items():
            if isinstance(v, str):
                out.append(("%s.%s[%r]" % (mod.__name__, t, k), v))
    return out


def main():
    import reel_page
    import kit
    # the reel page: every line of its queue step (toq_*, q_*) as the page draws it
    reel_q = [(n, v) for n, v in lines_of(reel_page, ("WORDS", "OUR_WORDS")) if re.search(r"\['(toq_|q_)", n)]
    # the post kit: the lines its queue box draws (the older words boxes' lines are kept unused, so only these)
    kit_q = [(n, v) for n, v in lines_of(kit, ("KIT_WORDS", "OUR_KIT_WORDS")) if re.search(r"\['(lede|reel_sub|carousel_sub|ready|made_ready|in_queue|add_photos|which_reel)", n)]
    hits = [(n, v) for n, v in reel_q + kit_q if "caption" in v.lower() or "hook" in v.lower()]
    case("the lines were read (the reel page's queue step and the post kit's)", len(reel_q) >= 3 and len(kit_q) >= 3, (len(reel_q), len(kit_q)))
    mine = [(n, v) for n, v in hits if n.split(".")[0] in OURS]
    case("Lane H's own pages: no queue line names a caption or a hook", not mine, mine)
    theirs = [(n, v) for n, v in hits if n.split(".")[0] not in OURS]
    if theirs and BEFORE_JOIN:
        for n, v in theirs:
            print("WAIT  %s still says: %s  (another lane's file; asked for as an exact edit at the join)" % (n, v), flush=True)
    else:
        case("every other page's queue line says nothing of a caption either (the reel page's q_in: \"It's in your posting queue: {label}{going}.\")", not theirs, theirs)
    bad = [ok for ok in RESULTS if not ok]
    print("\n%d of %d passed.%s" % (len(RESULTS) - len(bad), len(RESULTS), (" FAILED: %d" % len(bad)) if bad else ""), flush=True)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
