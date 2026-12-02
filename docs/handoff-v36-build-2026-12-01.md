# Building Nicole's v36 (version 13, Dec 1 to 2, 2026)

Dustin, Dec 1: "new handoff in slack" and "this will likely be the final pass before handing off to beta testers."
Her pack: `reference-private/nicole-handoff-v36-2026-12-01/The Assistant - handoff v36/` (data only, never run,
never pushed): her notes (19 sections), 26 changed files as they are in her practice copy, the same files as
version 12 sent them (checked: byte for byte main's), one diff per file, 8 screenshots, the approved library mock-up.

Same rule as every build: **identical for the photographer (her words whole, the same behaviour), our way
underneath.** Her practice copy is working code to read and copy from where it is sound; her faults are fixed and
listed, never copied. Nothing of hers is run. Every line of ours that a photographer can see is a draft for her,
listed in that file's `OUR_WORDS` (or the nearest such table).

Because this is the last pass before beta, EVERY lane gets two reviewers and a fix round, and the joined build a
whole-build review. Each fix comes with a check that fails without it.

## Lanes (worktrees `hf-tools-v36-<letter>`, branches `v36-<letter>` cut from `v13`; merged back into `v13`)

Files are owned by one lane each. A lane that needs another lane's file sends a one-line note in its report and
the join applies it (posting_queue.py's dispatch tuples are the one shared spot: each lane adds its own route
names there on lines marked `# v36 <lane>`; the join takes the union).

### Lane L: Your library and single posts (§3, §8, §13, §13b and its rounds, §12's empty groups on the library side, §6's home_base words)
Owns: `library_page.py` (new), `single_posts.py`, `new_kit_box.py`, `new_kit_box_js.py`, `post_kits.py`,
`vault_page.py`, `vault.py`, `photo_words.py`, `home_base.py`, `vault_points.py` if needed; the instructions
`parts/post-kit.md` (library and single posts), `parts/where-things-live.md`, `parts/photos-in.md`, the core
`SKILL.md`'s table rows ("Pick from my library", "what's in my library"); new tests.
Builds: the library page as hers (`/library`, tabs, counts, small tiles by shoot, one search, "Every shoot ▾",
"Or tell the Assistant what to find", Select several, the bottom bar, tap to play or see big, Make a single post
with this, + Add to my library: an older shoot (points, never copies) or photos and clips through the box in
library words, no Used marks); "What do you want to make?" (six kinds, her fit lines); + New single post (step 1
the six, step 2 Drag in your own beside Choose from your library; Choose from your library makes the post at once
and opens its page; `only`/`kind` from where it was opened); the From your library section HTML and script that
the reel page and the designers drop in (the CONTRACT below); the Single posts page as hers; the post kits page's
two cards (Your library, Single posts) above the kits, with the My vault row and the vault's post kit page gone;
`/vault-open` and `/vault.html` lead to `/library`; the "laughing or a kiss" line off every post kit page (§3);
search finds smiles (the Mac's Core Image smile check in the tag run, `SMILE_TAG`, her synonym rule in
`vault.found` and in the page's script), the library's own tag run on intake with "Getting your library ready to
search: 40 of 120." and never a bare "Nothing matches that yet." when photos are not yet read (§8); the
photos-dragged-into-single-posts group ("Added in single posts") and no photo shown twice; the standing Single
posts kit allowed an empty list (`kit_ready` says so for that kit only); moving the old "My vault" post kit's
reels, carousels and stories into single posts (ONE migration command, `single_posts.py bring-vault`, run by
`post_kits.py`'s page the first time it finds a My vault kit with pieces: plan first, log first, never deletes,
safe twice, the version before of every record kept; the My vault kit's folder stays as the library's store);
`library_page.py find` / `pick --for` / `pick --clear` for the chat, and the instructions that say when to run
them.
Descriptions without the chat (§8, §13 "needed"): the Mac side runs by itself on intake (tags and smiles, with the
progress line). Claude's written descriptions cannot run without a conversation, so the core's first-thing checks
gain ONE step: when the library has photos with no description, describe up to 60 of them (three contact sheets of
20, `photo_words.py sheets`) and say so in one line ("I read 60 more of your library's photos for search while we
talked."); the rest wait for the next conversation. **Owner question (Dustin, Nov 23: descriptions only when
asked; Nicole, Dec 1: search must work without the chat): built as this middle way.**
Hard links: a library file goes into the Single posts kit as a hard link (her way; tried on her 2.4 GB videos).
Our rules: only on the same volume (compare `st_dev`), only when `os.link` succeeds, else the box's checked copy;
the kit's record notes `"linked": true` on the file; taking a file out of a post unlinks only the kit's name,
never the shoot's; a file that was linked is never written in place by anything of ours (grep every writer); the
test proves the inode is shared and that removing the post's name leaves the shoot's file byte for byte.
Not built, named: Whisper-like descriptions; the AirDrop route is the box (a file from the phone is a file).

### Lane R: the reel page, vault clips, the talking video from the library (§1, §2, §9, §12, §13's reel-page hooks and the talking clip)
Owns: `reel_page.py`, `talking_page.py`, `talking_rec.py` (only if the talking video from the library needs it),
`reels.py` if needed, `footage.py` if needed; `parts/arrange.md`'s reel-page bullets; the reel skill's lines;
new tests.
Builds: the card she presses always wins (open that kind's reel if the shoot has one, else start a new reel of that
kind; never turn a reel into another kind; `&kind=` beats the open reel's kind); her card order everywhere (Just
photos, Behind the scenes, B-roll, Talking to camera; a single post with no photo still shows only the kinds it can
be, in that order); Use it in a reel from the library carries the clip (`&use=<shoot folder>:<clip id>`; all four
cards show; Behind the scenes and B-roll open a NEW reel with the clip already under Your clips through
`add_from`, the footage player on that clip's video; her line); no empty "Added to my vault" group (a small line
with + Add clips / + Add photos instead); the From your library section on a single post's footage step (clips)
and photos step (photos), through Lane L's contract, the page reopening in place with the clips in Your clips and
the photos at the end of the order; the path for a single post says the post, not "Single posts post kit"; the
`bare` line (the standing Single posts kit is never "a single post with no photo"); the "Let the Assistant choose"
line on a single post's page says "Pick from my library: …" and the reel skill says how to answer it (through
`library_page.py find` then `pick`); a library clip of the photographer talking as the Talking to camera video
(Choose from your library sends them to Your library set up for it; the clip is linked, not copied, into the
Single posts kit's Talking folder through Lane L's `link_into`, and the talking page takes it).
A brought reel's queue date (§5) is Lane H's (bring_older.py).

### Lane D: the designers (§10, §11, §12's vault tray, §13's designer hooks, §17's designer search)
Owns: `design.py`, `design_page.py`, every `design_js_*.py`, `design_first.py` if needed; `parts/arrange.md`'s
designer bullets; new tests.
Builds: Your logo beside Brand colors in both designers (her way: PNG/JPG/WebP/SVG, drawn to a PNG of at most
1600 px by the page, `POST /design-logo {add}`, saved as `<studio>/brand-logos/<id>.png`, listed in `brand.json`
under `logos` up to 6, never written over; a click puts it on the slide or story centered a third wide; drag and
corner-size; Undo; × keeps the file under `logos_removed` with Put it back; a `logo` block drawn whole, see-through
kept, on the strip, in the preview and in saved slides and stories; not a frame: Fill, the pick and templates
leave it alone). Our rules: the server checks the bytes are a PNG of the said size before writing; a name only
ever made by us; 2 MB cap after the page's resize, said in plain words; the logo's share of the saved slide is the
page's and the file's alike (the save test compares pixels as the designer's saves always have).
The Add stories window laid out like the carousel's, in her final order (Start with: Blank story, One photo per
story, Editorial borders; Single stories: One with a border, Two up, Three strips, Four, Six, Nine, Twelve, Playful
mosaic, Mood board, Overlapping collage; Your templates; Starter templates: The full story, Collage story, Sneak
peek); My editing queue, Gallery delivered, Seamless swipe and Grid to full no longer offered (a set made from one
before keeps its layout; the fill code for the queue stays, unused). The vault tray: the empty group hidden; for a
single post the tray shows the post's own photos with "All N photos" counting them; the From your library section
under the tray on a single post's page (Lane L's contract), photos appearing at the end with no reload
(`D.takePhotos`); the standing Single posts kit allowed an empty design (`_waits_for_library`, `_empty_state`:
every other kit exactly as it was); the magnifying glass on the designers' vault search (§17, Lane H's
`look.SEARCH_MAG`, used by name; a stand-in until the join).

### Lane Q: the editing queue (§7, §15)
Owns: `edit_queue.py`; `parts/editing-queue.md`; new tests.
Builds: Dustin's version 10 page back (the code is in git history: `git show before-v35-tag-or-commit:…`; her
practice keeps version 12's back end with V10_CSS / V10_SCRIPT / `page_html`, version 12's page as
`page_html_v35`), with Rename beside Take out of my queue (a box in the card with Save and Cancel, Enter and Esc,
"Renamed. Your folder keeps its name.", kept as `shown` in queue.json, the backup's own name never changed,
typing the original back clears it), and Delivered opening after the check (the fold opens, scrolls to the card,
outlines it in coral a moment). Her note for Dustin's call, built one way: "Remove the due date" stays as a
button in the ⋯ menu as version 12 had it (nothing is lost); the big due-date block is gone with the v35 page;
"Uploaded shoots" is the name. The search box there already draws its own glass (`data-nomag`).

### Lane H: home, the Create window, the post kit page, captions off, the posting queue, bring_older (§4, §5, §6, §14, §16, §17, §18, §19)
Owns: `home.py`, `create_dialog.py`, `look.py`, `posting_queue.py` (its own changes; other lanes add route
lines), `kit.py`, `bring_older.py`, `words.py` and `words_page.py` only if needed, `parts/post-kit.md`'s caption
lines, `parts/words.md`, `parts/posting-queue.md`, `parts/hello.md`, the core's rows for words; new tests.
Builds: no captions anywhere (the words step and Write my words gone from every post kit page; the lede "Make your
reel, carousel or stories, then add it to your posting queue"; Add to my queue never asks the caption question;
no Copy caption / Copy my hook / Write my words on a post; the reminder lines without captions; the chat never
offers a caption or hook: `parts/words.md` retired to a stub that says so, the core's rows gone, the Captions
tile code left as it is since v34 already took it off the page); the posting queue's grid back to its size
(`min-width: min(564px, 100%)`, not tied to a line of words); a brought reel's post follows its reel
(`bring_older.follow_queue`, her way, with our rules: the queue saved whole under its lock, the thumbnail copied
never moved, a post moved only when the CapCut project is that reel's, run twice changes nothing, and a one-time
repair for a queue already wrong, `bring_older.py follow-queue "<kit>"`, that the instructions name); "+ Add
photos and videos" on the post kit page and the Reels card's line in her order (§6); the Create window (§14, §16,
§18): "Build a new post kit" and "Create a single post" on top, "Start something new, or pick a post kit.",
"Search your post kits" always there, "Your most recent post kits" as the 6 worked-on-last (`worked` from the
newest change in the kit's `.kit` folder), "Search to find any of your N post kits.", My vault and Single posts
no longer rows, Your library reached through Create a single post (`new_kit_box` with `only`/`kind`, Lane L's),
Back working (one history entry, × drops it, Back inside a step goes to the list, `onBack` from the box); the
tiles in her order (Post kits, Reels, Carousels, Stories); the magnifying glass on every search
(`look.SEARCH_MAG` in `look.BASE`, `home.HOME_LOOK`, with `data-nomag` where a page draws its own).

## The contract between the lanes (fixed before any lane starts; a lane codes against a stand-in until the join)

- `library_page.py` (Lane L) gives:
  - `section_html(kit_folder, piece, kind) -> str` : the From your library section (HTML and its script, self
    contained, same-page-only saves through `POST /single-library-add {kit, piece, ids}`); `piece` is `"photos"`
    or `"clips"`; `kind` the reel kind or `"carousel"` / `"stories"`. Lane R puts it in the footage and photos steps
    of a single post's reel page; Lane D under the tray of a single post's design. Its answer: `{ok, added:
    [names], photos: [numbers], clips: [ids]}`; the designers take the photos with `D.takePhotos`, the reel page
    reopens in place.
  - `link_into(kit_folder, ids, sub) -> [{name, linked: bool, from_id}]` : places library files into the standing
    Single posts kit's `Photos` / `Footage` / `Talking` folder as hard links where they can be, checked copies
    otherwise, never over a file; Lane R calls it for the talking video (`sub="Talking"`).
  - `is_standing(kit_folder) -> bool` : the one kit allowed an empty list.
  - Ids: `p<n>`, `s:<standing kit>:<n>`, `c:<shoot folder>:<clip id>`.
- `look.SEARCH_MAG` (Lane H): the one rule; Lane D references it by name.
- `new_kit_box` (Lane L) takes `only` (`"reel"`) and `kind` (`"carousel"` / `"stories"`) and `onBack` from Lane
  H's Create window; the page-side function name is `NewKitBox.open(o)` as version 12 has it.
- `posting_queue.py` dispatch: each lane adds its GET/POST names to the existing tuples on lines marked
  `# v36 <lane>`.
- Tests: each lane's new tests set a scratch `STUDIO_HOME`, `STUDIO_NO_WINDOWS_FOR_TESTS=1`, never port 8790 to
  8792 or 8799, run one hidden Chrome at a time under `tests/guard.py` and `/usr/bin/lockf` on the shared lock, and
  are named in the lane's report so the join adds them to `.github/workflows/check-pc.yml` (no lane edits it).

## Not built on purpose (owners' call)
- Her idea of "Used" marks (she said not needed) and the AirDrop words (a file from the phone comes through the box).
- A search inside the chat for clips by what is said in them.

## Owner questions, gathered at the join
Each lane lists its own in its report; the join writes them into `docs/nicole-v36-notes-2026-12-02.md` (not
sent; rule 10) and the CLAUDE.md section.
