# Notes for Nicole on v36 (draft, not sent)

Dec 2, 2026. Your v36 is built into the Assistant on a branch called `v13`, as version 13. Dustin called this the last pass before the beta testers. Everything a photographer sees from your pack is meant to be yours: your words, your order, your screenshots. This note is what is different, what is missing, what nobody has tried, and the questions for you and Dustin.

**The honest state first.** It was built in five parts at once (your library and single posts; the reel page; the designers; the editing queue; the home page, the post kit page, captions and the posting queue). Every part had two reviewers and a round of fixes. Then the five were joined and tried together, three more reviewers read the whole build (31 findings, 6 of them serious), and a last round fixed every serious one and all but two of the rest. A last sweep ran every check twice, once on each of the Mac's two Pythons: 360 runs, and every failure left is either the same on the version before or already fixed. Nobody has seen any of it with their own eyes, not Dustin, not you, and not in the Claude app. Everything ran on pretend shoots with flat-coloured pretend photos in a hidden browser on Dustin's Mac. No real drive, no real photo or video, no CapCut. Nothing has run on a PC or on GitHub's machines yet.

## What is built from your v36

- **§1, the reel card you press always wins.** If the shoot has a reel of that kind it opens; if not, a new one of that kind starts. A reel never turns into another kind.
- **§2, your card order everywhere:** Just photos, Behind the scenes, B-roll, Talking to camera. That includes the New single post box.
- **§3, the "laughing or a kiss" line** is off every post kit page. "Getting your photos ready to search" still shows while it runs.
- **§4, no captions.** Each piece is 1 Make it, 2 Add to my queue. Your lede. Add to my queue never asks about a caption. No Copy caption, Copy my hook or Write my words in the posting queue, and the reminders say nothing of a caption. The chat no longer offers captions or hooks.
- **§5, a brought reel's post follows its reel** in the posting queue, with a one-time repair for a queue already wrong (the Assistant runs it when asked).
- **§6, "+ Add photos and videos"** on the post kit page, and the Reels card's line in your order.
- **§7 and §15, Dustin's version 10 editing queue is back,** with Rename beside Take out of my queue ("Renamed. Your folder keeps its name."), and Delivered opening by itself after the check mark, the card outlined in coral.
- **§8, search finds smiles without the chat.** The Mac's own smile check runs when the library opens or something comes in, and laugh, smile, happy, grin and joy all find "smiling". Photos read before v36 are looked at again for smiles, by themselves. While photos are still being read, the page says so instead of "Nothing matches that yet."
- **§9 and §12, the vault's tiles are your small ones,** no empty "Added to my vault" group, and Use it in a reel carries the clip.
- **§10, Your logo** beside Brand colors in both designers, as yours.
- **§11, the Add stories window** in your final order: Start with (Blank story, One photo per story, Editorial borders), Single stories, Your templates, Starter templates (The full story, Collage story, Sneak peek).
- **§13 and §13b, Your library and single posts,** as your mock-up and screenshots: the library page with tabs, small tiles by shoot, one search, Every shoot ▾, "Or tell the Assistant what to find", Select several, Make a single post with this; + New single post with Drag in your own and Choose from your library; the From your library section on a single post's own page; the Single posts page; the two cards above the post kits; the old My vault's reels, carousels and stories moved into single posts. "Let the Assistant choose" on a single post (reel page and both designers) looks through the whole library. A clip from the library can be the Talking to camera video.
- **§14, §16 and §18, the home page and the Create window:** Post kits first; Build a new post kit and Create a single post on top; your line; "Search your post kits" always there; "Your most recent post kits" (the six worked on last); Back closes the window and steps back inside it.
- **§17, a magnifying glass on every search box.**
- **§19, the posting queue's grid back to its larger size.**

## Different from yours, and why

**Underneath (a photographer never sees these)**
- **Your library is a page, not a post kit.** The old My vault folder stays on the drive as the library's store, so photos keep pointing where they are.
- **Moving the old vault's pieces into single posts** is one step that runs by itself from the post kits page. It writes its plan first, deletes nothing, is safe to run twice, and keeps the version before of every record it touches. It counts as done only when every part of the old vault could be read; a part that can't be read is tried again next time, never taken as "nothing there". It runs again whenever the old vault has a reel it has not moved yet.
- **Hard links, your way, with our rules.** A library file goes into a single post as a second name for the same file, only on the same drive and only when the drive allows it; anywhere else it is a checked copy. Taking a file out of a post removes only the post's name, never the shoot's file. Your note said nothing of ours writes a file in place; one thing did (turning a sideways video clip in a backup). It now leaves alone any file that has a second name.
- **Descriptions written by the Assistant still need a conversation.** The Mac's tags and smiles run by themselves. The Assistant's own descriptions now happen at the start of any conversation, up to 60 photos at a time, with one line saying so. See question 1.
- **Every record the new pages save keeps its version before,** and a record that can't be read for a moment is never taken for an empty one (the library's picks, the brand colors and logos, the reel record, the migration log).

**Your faults we fixed rather than copied**
- An add from a single post's own page had no plan written down, so an add cut off part way was never finished. Ours goes through the box's own run, which is finished by the next one.
- What the Assistant picked in the library was written over with no version before.
- The box said "Copying 0 of 1…" while it was making a link. Ours says "Adding 1 of 2…".
- A library photo that had to be copied (another drive) showed twice in the library. Ours shows it once.
- Your third-round bug ("This single post is one video and has no photos yet" on an empty carousel) is fixed, and an empty single post now opens on one white slide. Before, once Single posts held anything, an empty carousel opened with other single posts' photos in it.
- The New single post box listed the reel kinds as Just photos, Behind the scenes, Talking to camera, B-roll, against your own §2. It follows §2 now. (Maybe a slip on your side; worth a word.)
- Your sample photos would have landed one tile along once Post kits moved first. They are matched to their tiles by name now.
- The reel page: a card pressed when that kind's reel couldn't be opened fell back to the open reel's kind; Use it in a reel started a new reel before looking for the clip, so a gone clip left an empty "Reel N"; a double click made two reels; a reel record that couldn't be read for a moment was replaced by an empty one, losing every reel. All fixed.
- Your logo: a logo whose file went made the whole design (and any template with it) unreadable; a logo that couldn't load was quietly left off the saved slide; the picture's bytes were never checked; up to 8 MB was taken (ours 2 MB, said plainly); brand.json had no version before; Remove and Put it back wrote on every press; Put it back on a logo whose file went left a dead entry. All fixed.
- The editing queue: Rename pressed twice did nothing; a rename back to the folder's own name was kept as a "new" name; the chat couldn't find a shoot by its new name; two shoots could end up with the same name with no word said; a name with "&" showed as "&amp;". All fixed.
- A brought reel's post: yours moved a post when the reel had no CapCut project recorded, which nobody can prove belongs to it. Ours moves a post only when it was made from that reel's own project. Ours also never writes over a thumbnail, keeps the queue's version before, moves the reminder notes along, and on a PC keeps the same calendar event.

**Things a photographer could notice**
- **The Your library card is always on the post kits page,** even before the first post kit. Yours hid it until there was one, while two links pointed there.
- **Back closes the designers' windows and the Back up a card box too,** not only the windows you named.
- **The magnifying glass is a small picture in the page, not your SVG.** Same drawing, same size. The SVG carries an internet address, which every page check forbids.
- **A single post's page is titled with the post's name,** and drops your "You can make several…" sentence, since it has no Your reels bar.
- **The old vault's reel, talking and designer pages now go to Your library,** except a piece that is, or is about to be, a single post. The designers' Shoot menu no longer lists My vault or Single posts.
- **Editorial borders sits under Start with,** as your final order.
- **"Remove the due date"** stays as the only item of a small ⋯ menu on dated cards, and the fold is "Uploaded shoots". (Your §15 asked Dustin to choose; built one way so nothing waited.)
- **The posting grid is at least 564 px wide,** not tied to a line of words, as Dustin suggested.
- **Left out:** Used marks and the AirDrop words (you said not needed), your one-time smile_tags.py (the library's own job does it now), your practice server's wiring.

## Not built

- **A video added to Your library does not show in Clips as a whole video.** Only clips cut on a reel page are listed. The page says so: "A video you add shows in Clips once a clip is made from it on a reel page."
- **Taking a post off the Single posts list,** and carousel, stories and talking single posts in the posting queue.
- **Descriptions with no conversation at all** (see question 1), and smiles on a PC (a PC has no smile check; search there works on tags and names).
- **Retiring the caption code for good.** The words page still answers its address, and the old words code is still in the files, dark. No link reaches it.
- **The talking reel's on-screen Captions step** is untouched (see question 2).
- **Rename on a Delivered or Archived card from the page** (the chat can do it), and a Rename box that survives the page's 4-second refresh.
- **The queue's new name on other pages:** only the editing queue and the home page's queue box use it.
- **Grouping older shoots added to the library** by their own folder name and date (yours puts them in one group too).
- **A chat command for a logo** (the page is the one way).
- **One shared lock for the posting queue and the editing queue across the chat and the pages.** Two changes landing at the very same moment can still lose one. That has been true since October.
- **The newest check, `tests/v36_fix_check.py`, is not in any GitHub job yet.**

## Nobody has tried

- Anyone's hand or eye, on any page, or in the Claude app.
- Hard links on a real external drive (APFS, HFS+, exFAT). The "another drive" case was a test switch, not a second drive.
- The move of your real old My vault reels into single posts, and a vault folder renamed by hand on your drive.
- The smile check across your real 296 photos, and how long the first look takes.
- A library of hundreds or thousands of photos. Nothing is paged; every tile is drawn.
- A real logo file (an SVG, a WebP, a see-through PNG on a real photo, a huge one).
- A real CapCut reel made from a single post or from a library clip, and a real talking video from a library clip.
- A real Calendar, your real posting queue, and the repair on your Aurora post.
- A fresh chat following the new instructions ("Pick from my library: …", the describing step).
- Back with a real mouse button (only the page's own Back was pressed), Safari, a touch screen, a screen reader.
- A PC, and GitHub's machines.

## Questions for you and Dustin

**Your library and single posts**
1. **Descriptions without the chat.** Dustin said descriptions only when asked (Nov 23); you said search must work without the chat (Dec 1). Built: the Mac's tags and smiles run by themselves; the Assistant describes up to 60 more photos at the start of any conversation and says so in one line. Right middle?
2. **Is the talking reel's on-screen Captions step a caption?** It puts their spoken words on screen, one at a time. Your §4 says no captions anywhere. Built: left as it is. Did you mean Instagram captions and hooks only?
3. **Hard links.** Built: your way. A program outside the Assistant that edits a library file in place (Lightroom writing into a JPEG) would change it in every single post that links it. Keep links, or copy?
4. **A video added to the library.** Built: it shows in Clips once a clip is cut from it. Should it show right away as one whole clip?
5. **Taking a post off the Single posts list** (your §13 says it keeps its files). Built: not there. Add it? And should carousel, stories and talking single posts go into the posting queue?
6. **A library photo copied into a single post** (another drive) shows once, under its shoot. Also under "Added in single posts"?
7. **Your line "Your library's own file is used: nothing is copied."** is not true when the post is on another drive and a copy is made. Built: kept. Drop it, or say it only when the two share a drive?
8. **Older shoots added with Add an older shoot** land in one "Added to your library" group, with no shoot name or date (as yours). Group them by the folder they came from?
9. **The old vault's own pages.** Built: they go to Your library now; the vault's "Use it in a reel" routes are kept but nothing links to them, and they still say "vault". Delete them, or leave them dark?

**The reel page**
10. **A card for another kind on the Single posts chooser** shows a plain line ("Each single post is one reel of its own. To make a B-roll reel, start a new single post."). Built: that. Go to the Single posts page instead, or open the box for a new single post of that kind?
11. **A library clip as the Talking to camera video** brings in the clip's WHOLE video (a talking reel is cut from its script). Built: that. Or only the clip's stretch?
12. **"Pick from my library: <their words>"** is now the same line on a single post's page and on the library page; the Assistant tells them apart by the note the post saved. If they change the note after copying, it asks which post. With no note, our draft "Pick from my library for this single post". Fine?
13. **A single post's other lines name the post's reel,** not the post ("Look through my footage for Single posts, Photo reel 2"), because post names can repeat and reel names can't. Fine?
14. **The footage editor opens on the video of the reel's own clips,** for every reel (as your practice copy). Built: every reel. Or only after a library clip?

**The designers**
15. **From 1024 to 1179 px wide,** Your logo's word is left out (its + carries the name), and with four or five brand colors the strip sits 18 to 42 px lower; at exactly 1024 px with six logos, Undo wraps to a second row. At phone width Your logo is one more row. Fine, or should another group give way?
16. **A logo whose file went** keeps its place on the slide, and Save slides stops with a plain line until it is taken off or added again. Right?
17. **"none yet"** shows under Your logo before the first one is added (as under Brand colors). Your screenshot shows nothing there. Match yours?
18. **First numbers:** a logo box at least 20 px, 2 MB at most, 1600 px on its longest side; the logo picture is asked for afresh each time it is drawn, so a gone file is seen. Fine?
19. **Your sets carry no placeholder words now** (The full story's two lines and Gallery delivered's five are gone). That's what you meant?
20. **The retired story sets** (Gallery delivered, Seamless swipe, Grid to full) stay as layouts a set already made from them holds, and My editing queue's fill code stays, unused. Delete, or leave?
21. **A damaged brand record:** the version before stands in, so the one press made just before the damage can drop off (it is kept in the damaged file beside it). Right?

**The editing queue**
22. **Make posts from this shoot** on a Delivered card keeps version 12's flow (a button, and Choose the photos myself when fewer than 3 edited photos match) under version 10's look, where version 10 had a plain link. Keep?
23. **"Remove the due date"** is the only item in the ⋯ menu. A plain link beside Change the date would do the same. Which?
24. **"Uploaded shoots"** is the fold's name again (version 12 called it "Not in your queue" for a day). Confirm?
25. **Rename:** the chat can rename any shoot's name in the queue, the page only a queued one; a name another shoot already has is allowed and then said ("Another shoot is called Lee wedding too, so the two read alike here."). Allow and say it, or refuse?
26. **The queue's name stays in the queue.** The post kit, the posting queue, the report and the backups page still say the shoot's own name. Should the queue's name reach them? And when the folder itself is renamed from the report, should the queue's name be cleared? Built: kept.

**Captions, home and the posting queue**
27. **How far "no captions" goes.** Built: no page, reminder or chat line shows or writes one. The words page still answers its address and the old words records stay on the drive, unread. Retire them for good?
28. **Calendar reminders made before the update** are rewritten without their caption on the first reminders round after it. Keep, or leave the old notes until the post changes?
29. **A brought reel's post moves only when it was made from that reel's own CapCut project.** A post with no project recorded stays (yours moved it), and the repair says it can't tell. Confirm?
30. **"Your most recent post kits"** are the six whose saved work changed last (a reel, a design, a talking reel, a single post, songs). Only opening a kit doesn't count; opening the carousel designer the first time makes an example design, which does. Is that "worked on"?
31. **Back in the Create window:** a step inside it goes back to the list first, then a second Back closes it. Yours closed at once? And every pop-up now takes one Back (the designers' small menus don't). Every pop-up, or only the ones you named?
32. **The posting grid at least 564 px wide.** Confirm 564?
33. **The magnifying glass as a small picture** rather than your SVG (same drawing). Fine?
34. **Our draft words,** all yours to reword (listed by table below).

## Our draft words, by table

- **`library_page.OUR_WORDS`** (about 48): loading, can't reach, the empty library, the group names "Added to your library" and "Added in single posts", the fit line for Talking to camera, the two add buttons, the From your library section's lines, busy, the Talking-first line, "A video you add shows in Clips once a clip is made from it on a reel page.", the still-being-read lines (getting, still_reading), no_vault and no_vault_go ("Your post kits").
- **`single_posts.OUR_WORDS`:** no_match, from_vault ("Made in your old vault"), needs_photo_first ("Carousels start from a photo. Drag one in or tap Choose photos first.", and the Stories one).
- **`new_kit_box.OUR_WORDS`:** post_add_title "Add to this post", post_add_lede, post_add_go, vault_title, vault_lede (with its added sentence about videos), vault_go "Add to my library", linking "Adding {n} of {of}…", pointing "Adding to your library…".
- **`vault_points.OUR_WORDS`:** 14 lines that said "your vault" now say "your library" (added, already_some, already_all, kept, kept_already, keep_say, changed, gone, no_name, busy, not_pointed, no_item, cant_read_points, damaged_points).
- **`vault_page.OUR_WORDS`:** pick_prompt, adding, no_vault; **`vault_page.EVERY_OUR_WORDS`:** kept_note.
- **`post_kits.OUR_WORDS`:** v_small_one, v_opening, v_cant.
- **`reel_page.OUR_WORDS`:** cant_open_kind, single_other_kind, crumb_single_posts, crumb_single_post, lib_pick_plain "Pick from my library for this single post", lib_claude_words, lib_not_single, lib_no_library, lib_nothing, record_unreadable ("This shoot's reels couldn't be read just now. Nothing was changed. Try again in a moment."), lib_design_photos.
- **`talking_page.OUR_WORDS`:** use_cant_link, use_busy, single_short "Single posts, {post}", s1_say_single.
- **`design_page.OUR_WORDS`:** ask_sub_single, ask_sub_single_story, ask_line_lib_plain "Pick from my library for {name}" (ask_line_lib_note is your line).
- **`design.LOGO_OUR_WORDS`:** big (the 2 MB line), size (the picture didn't arrive whole), gone (Put it back on a logo whose file went), disk (a disk that won't take the logo). **`design.BRAND_OUR_WORDS`:** busy. **`D.WORDS.logo.big`** in design_js_brand.py, **`SW.logo`** in design_js_save.py (a logo that can't be read stops Save slides).
- **`edit_queue.OUR_WORDS`:** rename_alike "Another shoot is called {name} too, so the two read alike here." Not in a table: the chat's rename, unqueue and register lines, and the line naming two shoots that read alike. Version 10's own five toast lines are left as Dustin's page shipped them.
- **`home.OUR_WORDS`:** mk_single_post "Create a single post", mk_sub_none "Start something new."
- **`posting_queue.py`:** a tile's title "Click to change its photo · drag to move it", the hint "Click on a post to change the photo it shows in your grid." (yours, shortened), and the shortened reminder lines ask, pc_ask and on3. **`reminders.py`:** one line at the end of the reminder's notes.
- **`kit.KIT_WORDS`:** ready_nocap (reworded, no longer shown); `kit.py told` says "Kept."
- **Chat only, no page shows them:** `bring_older.QUEUE_WORDS` (ten lines for following the queue and the repair) and the "-moved.jpg" thumbnail name; `photo_words.OUR_WORDS` (the smile and status lines) and `photo_words.NOTHING_YET`; `design.OPEN_NOT_A_SHOOT`; `talking_rec.POST_PHOTOS_HERE`; the NONE line of `reel_page.py from-library --which`; two lines in `parts/posting-queue.md` about reminders no longer carrying a caption.
- **Yours, whole:** `library_page.WORDS`, `reel_page.LIB_WORDS` ("Pick from my library: {note}", your library example) and `USE_WORDS`, `D.WORDS.logo`, the stories window's section and set names, `edit_queue.WORDS` (with your three new lines), `home.WORDS` (your five Create window lines), `kit.KIT_WORDS` lede and reel_sub, "+ Add photos and videos".
