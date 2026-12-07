#!/usr/bin/env python3
"""How many words of instructions Claude reads in each everyday moment, before vs now.

Usage:  python3 measure.py                      (e3ef740 against the files on disk)
        python3 measure.py BEFORE NOW           (each a git ref, or WORKTREE)
        python3 measure.py ... --repo /path/to/hf-tools

Words are counted the way `wc -w` counts them. "~Tokens" is characters / 4, a rough guide.
The Read tool reads a whole file, so a moment costs every file it opens, in full.
Every moment reads the core (studio-manager/SKILL.md) first.
Which files each moment reads comes from the core's "Read the part before you act" table
and the pointers inside each file that every such moment follows (not the "when they ask"
ones). BEFORE lists follow the table at e3ef740; NOW lists follow the table as it is now.
If the table or the pointers change, change MOMENTS below to match.
"""
import argparse, os, subprocess, sys

PLUGIN = "plugins/the-engine"
CORE = "skills/studio-manager/SKILL.md"
P = "skills/studio-manager/parts/"
PC = P + "on-a-pc/"
PG = P + "pages/"
R = "skills/assistant-make-a-reel/"
REEL = R + "SKILL.md"
CUR = "shared/curating.md"

def p(*names):
    return [P + n + ".md" for n in names]

# (moment, files read at BEFORE, files read NOW, note). None for NOW means the same files.
MOMENTS = [
    ("Saying hi", p("hello"), None, ""),
    ("Backup now (chat)", p("backup", "sneak-peeks"), None, "sneak-peeks.md: exit 7, every chat backup with photos"),
    ("Backup now, first ever", p("first-backup-setup", "backup", "sneak-peeks"), None, "no drive on file yet"),
    ("Is my backup done? (home page)", p("backup"), p("backup-from-home"), ""),
    ("What are my settings?", p("backup"), p("settings"), ""),
    ("Coming back to the report", p("after-the-report"), None, ""),
    ("Make a second copy", p("after-the-report"), p("second-copy"), ""),
    ("Two cards / naming / next drive", p("after-the-report"), p("report-changes"), ""),
    ("Note to a client", p("client-note"), None, ""),
    ("Editing queue", p("editing-queue"), None, ""),
    ("Done editing / a post kit", p("post-kit"), None, ""),
    ("Make my posts", p("photos-in", "post-kit"), None, "photos-in.md sends to post-kit.md"),
    ("One video, no shoot", p("photos-in"), p("single-posts"), ""),
    ("+ New single post / my single posts", p("post-kit"), p("single-posts"), ""),
    ("+ New post kit box", p("photos-in"), p("new-kit-box"), ""),
    ("Post kits page / rename a kit", p("post-kit"), p("post-kits-page"), ""),
    ("Your library", p("post-kit"), p("library"), ""),
    ("Pick from my library (library page)", p("post-kit") + [CUR], p("library") + [CUR], ""),
    ("Pick from my library (single post)", [REEL, CUR], [REEL, R + "library-and-vault.md", CUR], ""),
    ("Find in my library, make it searchable", p("post-kit"), p("describing-photos"), ""),
    ("Bring my old reels over", p("post-kit"), p("bring-older"), ""),
    ("Canva", p("canva"), None, ""),
    ("Making a reel (opening the page)", [REEL] + p("arrange"), [REEL] + p("reel-page"), ""),
    ("Making a reel, with your pick", [REEL, CUR] + p("arrange"), [REEL, R + "picking.md", CUR] + p("reel-page"),
     "Step 2 (picking.md) reads curating.md"),
    ("Save my video / B-roll", [REEL] + p("arrange"), [REEL, R + "clips-and-broll.md"] + p("reel-page"), ""),
    ("Look through my footage", [REEL] + p("arrange"), [REEL, R + "footage.md"] + p("reel-page"), ""),
    ("Name my clips", [REEL], [REEL, R + "footage.md"], ""),
    ("Edit my reel (direction)", [REEL, CUR], [REEL, R + "edit-my-reel.md", R + "picking.md", CUR], ""),
    ("Talking reel, cut", p("talking-reel"), None, ""),
    ("Talking reel, cut and place", p("talking-reel") + [CUR], None, "placing reads curating.md 'every time'"),
    ("Set up talking reels", p("talking-reel"), p("talking-reel-setup"), ""),
    ("Change the carousel (picker)", p("arrange"), p("carousel-picker"), ""),
    ("Carousel designer", p("arrange"), p("designer"), ""),
    ("Carousel designer, with your pick", p("arrange") + [CUR], p("designer") + [CUR, "shared/carousels.md"], ""),
    ("Stories designer", p("arrange"), p("stories-designer"), ""),
    ("Stories designer, with your pick", p("arrange") + [CUR], p("stories-designer") + [CUR], ""),
    ("Your logo", p("arrange"), p("designer-shared"), ""),
    ("ARRANGED line (carousel)", p("arrange"), p("arrange", "carousel-picker"), ""),
    ("Ideas and calendar", p("ideas"), None, "'Give me ideas', the calendar"),
    ("Single post ideas", p("ideas"), p("single-post-ideas"), ""),
    ("Update my answers", p("hello"), p("about-you"), ""),
    ("Ideas: make drafts (photos)", p("ideas") + [REEL, CUR], p("ideas") + [REEL, R + "picking.md", CUR],
     "reel skill Step 2 and curating.md"),
    ("Ideas: make drafts (with footage)", p("ideas") + [REEL, CUR],
     p("ideas") + [REEL, R + "picking.md", R + "footage.md", CUR], "a behind-the-scenes or B-roll idea"),
    ("Posting queue", p("posting-queue"), None, ""),
    ("Posting-day reminders", p("posting-queue"), p("posting-reminders"), ""),
    ("Monthly recap / Your year", p("hello"), None, ""),
    ("On a PC, saying hi", p("on-a-pc", "hello"), None, "on-a-pc.md once per conversation on a PC"),
    ("On a PC, backup now", p("on-a-pc", "backup", "sneak-peeks"),
     p("on-a-pc") + [PC + "backup.md"] + p("backup", "sneak-peeks"), ""),
    ("On a PC, making a reel", p("on-a-pc") + [REEL] + p("arrange"),
     p("on-a-pc") + [PC + "reel.md", REEL] + p("reel-page"), ""),
]
# Read only when something prints or is asked for.
EXTRAS = [
    ("Update is waiting (added to any moment)", p("updates"), None),
    ("Library photos read for search (once a conversation)", p("post-kit"), p("describing-photos")),
    ("Where a file is kept", p("where-things-live"), None),
]
# "What does this button / line do?" Before: the part that held the page's tour. Now: its look-up file.
LOOKUPS = [
    ("Home page, tiles, Back up a card box", p("hello"), [PG + "home.md"]),
    ("Done bar, home card", p("backup"), [PG + "backup.md"]),
    ("Backup report", p("after-the-report"), [PG + "report.md"]),
    ("Editing queue page", p("editing-queue"), [PG + "editing-queue.md"]),
    ("Post kit page", p("post-kit"), [PG + "post-kit.md"]),
    ("Single posts", p("post-kit"), [PG + "single-posts.md"]),
    ("Your library", p("post-kit"), [PG + "library.md"]),
    ("New post kit box", p("photos-in"), [PG + "photos-in.md"]),
    ("Reel page", p("arrange"), [PG + "reel-page.md"]),
    ("Reel page: song, footage, watch, B-roll", [REEL], [R + "pages.md"]),
    ("Carousel picker and designer", p("arrange"), [PG + "designer.md"]),
    ("Stories designer", p("arrange"), [PG + "stories-designer.md"]),
    ("Talking reel page", p("talking-reel"), [PG + "talking-reel.md"]),
    ("Posting queue page", p("posting-queue"), [PG + "posting-queue.md"]),
    ("Ideas pop-up, posting calendar", p("ideas"), [PG + "ideas.md"]),
]


def reader(ref, repo):
    if ref == "WORKTREE":
        def read(path):
            full = os.path.join(repo, PLUGIN, path)
            return open(full, encoding="utf-8").read() if os.path.exists(full) else None
    else:
        def read(path):
            r = subprocess.run(["git", "-C", repo, "show", f"{ref}:{PLUGIN}/{path}"],
                               capture_output=True, text=True)
            return r.stdout if r.returncode == 0 else None
    return read


def words(t):
    return len(t.split()) if t else 0


def shipped(ref, repo):
    """Every instruction file Claude could be sent to: both skills' own .md files (not the
    reel skill's references/), every part (with pages/ and on-a-pc/), and shared/."""
    if ref == "WORKTREE":
        base = os.path.join(repo, PLUGIN)
        rel = []
        for d, _, fs in os.walk(base):
            for f in fs:
                rel.append(os.path.relpath(os.path.join(d, f), base))
    else:
        out = subprocess.run(["git", "-C", repo, "ls-tree", "-r", "--name-only", ref, PLUGIN],
                             capture_output=True, text=True).stdout.split()
        rel = [o[len(PLUGIN) + 1:] for o in out]
    keep = []
    for r in rel:
        if not r.endswith(".md"):
            continue
        if r == CORE or r.startswith(P) or r.startswith("shared/"):
            keep.append(r)
        elif r.startswith(R) and "/" not in r[len(R):]:
            keep.append(r)
    return sorted(keep)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("before", nargs="?", default="e3ef740")
    ap.add_argument("now", nargs="?", default="WORKTREE")
    ap.add_argument("--repo", default="/Users/dustindamron/Projects/hf-tools")
    a = ap.parse_args()
    caches = {}
    def getter(ref):
        read = reader(ref, a.repo)
        cache = caches.setdefault(ref, {})
        def get(path):
            if path not in cache:
                cache[path] = read(path)
                if cache[path] is None:
                    print(f"MISSING at {ref}: {path}", file=sys.stderr)
            return cache[path] or ""
        return get
    gb, gn = getter(a.before), getter(a.now)
    cb, cn = words(gb(CORE)), words(gn(CORE))

    def cost(get, core, files):
        return core + sum(words(get(f)) for f in files)

    def short(f):
        for pre, tag in ((PG, "pages/"), (PC, "on-a-pc/"), (P, ""), (R, "reel/"), ("shared/", "shared/")):
            if f.startswith(pre):
                return tag + f[len(pre):]
        return f

    def pct(b, n):
        return f"{(n - b) * 100 / b:+.0f}%" if b else "new"

    print(f"Instructions read per moment: BEFORE = {a.before}, NOW = {a.now}")
    print(f"Core (studio-manager/SKILL.md), read every time: {cb:,} words before, {cn:,} now ({pct(cb, cn)})\n")
    W = 38
    print(f"{'Moment (core included)':{W}} {'Before':>7} {'Now':>7} {'Change':>7} {'~Tok now':>8}  Files read now, after the core (words)")
    print("-" * 140)
    tb = tn = 0
    for name, fb, fn, note in MOMENTS:
        fn = fb if fn is None else fn
        b, n = cost(gb, cb, fb), cost(gn, cn, fn)
        tb += b; tn += n
        tok = (len(gn(CORE)) + sum(len(gn(f)) for f in fn)) // 4
        files = ", ".join(f"{short(f)} {words(gn(f)):,}" for f in fn)
        print(f"{name:{W}} {b:>7,} {n:>7,} {pct(b, n):>7} {tok:>8,}  {files}")
        if note:
            print(f"{'':{W}} {'':>7} {'':>7} {'':>7} {'':>8}    ({note})")
    print("-" * 140)
    k = len(MOMENTS)
    print(f"{'Average over ' + str(k) + ' moments':{W}} {tb // k:>7,} {tn // k:>7,} {pct(tb, tn):>7}")

    print("\nRead only sometimes (on top of a moment; the core not counted again):")
    for name, fb, fn in EXTRAS:
        fn = fb if fn is None else fn
        b = sum(words(gb(f)) for f in fb); n = sum(words(gn(f)) for f in fn)
        print(f"  {name:{W - 2}} {b:>7,} {n:>7,} {pct(b, n):>7}  {', '.join(short(f) for f in fn)}")

    print("\nLook-ups: 'what does this button do?' on a page (core included).")
    print("  Before: the part that held that page's tour. Now: the page's own look-up file.")
    lb = ln = 0
    for name, fb, fn in LOOKUPS:
        b, n = cost(gb, cb, fb), cost(gn, cn, fn)
        lb += b; ln += n
        print(f"  {name:{W - 2}} {b:>7,} {n:>7,} {pct(b, n):>7}  {', '.join(short(f) for f in fn)}")
    print(f"  {'Average over ' + str(len(LOOKUPS)) + ' look-ups':{W - 2}} {lb // len(LOOKUPS):>7,} {ln // len(LOOKUPS):>7,} {pct(lb, ln):>7}")

    def totals(ref, get):
        files = shipped(ref, a.repo)
        groups = {}
        for f in files:
            if f.startswith(PG) or f == R + "pages.md":
                g = "look-up files (parts/pages/, reel/pages.md)"
            elif f.startswith(PC) or f == P + "on-a-pc.md":
                g = "PC files (on-a-pc.md, parts/on-a-pc/)"
            elif f.startswith("shared/"):
                g = "shared/"
            elif f.startswith(R):
                g = "reel skill (SKILL.md and its own files)"
            elif f == CORE:
                g = "core (SKILL.md)"
            else:
                g = "parts (the rest)"
            c = groups.setdefault(g, [0, 0])
            c[0] += 1; c[1] += words(get(f))
        return files, groups

    fb_, gbk = totals(a.before, gb)
    fn_, gnw = totals(a.now, gn)
    print("\nShipped instruction files (everything Claude could be sent to; reel references/ left out):")
    print(f"  {'Group':44} {'Before':>14} {'Now':>14}")
    for g in ["core (SKILL.md)", "parts (the rest)", "look-up files (parts/pages/, reel/pages.md)",
              "PC files (on-a-pc.md, parts/on-a-pc/)", "reel skill (SKILL.md and its own files)", "shared/"]:
        b = gbk.get(g, [0, 0]); n = gnw.get(g, [0, 0])
        print(f"  {g:44} {b[1]:>7,} ({b[0]:>2}) {n[1]:>7,} ({n[0]:>2})")
    sb = sum(v[1] for v in gbk.values()); sn = sum(v[1] for v in gnw.values())
    print(f"  {'Total, words (files)':44} {sb:>7,} ({len(fb_):>2}) {sn:>7,} ({len(fn_):>2})  {pct(sb, sn)}")

    print("\nEvery file now, for scale:")
    for f in fn_:
        print(f"  {words(gn(f)):>7,}  {f}")


if __name__ == "__main__":
    main()
