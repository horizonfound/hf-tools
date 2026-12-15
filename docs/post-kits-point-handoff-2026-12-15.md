# Handoff: post kits point to photos and videos, they don't copy them

From Dustin, Dec 15, 2026. Agreed with Nicole in #the-engine on Dec 14 (her question 10:38pm, her yes 11:31pm).
Read CLAUDE.md first, as always. This note is the brief for the next build.

## Do not start yet

**Nicole has a new handoff coming.** She asked us to wait for it. Bring her handoff in first, then build this on top, so the two don't have to be merged afterwards. Dustin wants this in **before beta**.

When you start: branch from main (2aa725e, version 21), raise `release.json`, and follow the usual build rule (finish, push, PR, merge, rebuild `dist/The-Assistant.zip`, say what is in it and what is unproven).

## The problem Nicole found

- The **+ New post kit** box copies every full-size edited photo into the post kit's `Photos` folder and every video into its `Footage` folder.
- Her Assistant folder is 43 GB after very little use. 33 GB of that is copies inside 10 post kits (Katie Austin Maternity 6.6 GB, Rachel Family 6.4 GB, and so on). Her newest kit: 76 photos (2 GB) plus videos (2.6 GB), all copies of files she already has.
- At about 4 GB a shoot, 50 shoots a year is about 200 GB of extra copies nobody would expect.

## What is decided

1. **A new post kit points at the photos where they are. Nothing is copied.**
2. **Videos point too.** They are the biggest share of the space.
3. **Small previews stay**, so the post kit, ideas and calendar look normal with the drive unplugged.
4. **A plain message when the full-size files can't be reached**, before anything that needs them (making a reel, Save slides, Save stories, a talking reel). Example: "Your photos for Rachel Family are on G PAPA. Plug it in to keep going."
5. **Find my photos**, for a folder that was moved or renamed: they pick the new folder, the Assistant matches the files by name and size, and points there from then on.
6. **Post kits that already hold copies are left exactly as they are.** No cleanup, nothing deleted (Nicole: "leave my post kits as is").
7. **No dragging into the box.** It was already taken out in Nicole's v37, so there is no drag case to handle. Leave it out.

The model is Lightroom and Premiere: previews of everything, a plain "missing" state, and relinking one folder finds the rest.

## What the code does today (checked on main, 2aa725e)

- `studio-manager/scripts/new_kit_box.py`: for a new post kit, and for + Add photos on a kit, every chosen file is copied with `posts.copy_checked` into `Photos` or `Footage` (`_folders_for`, about line 829; the copy loop about line 1020). For Your library the same box already points (`VAULT_POINTS = True`, `vault.point`).
- `kit.py`: a post kit can already keep its photos somewhere else through `photos_dir` in `kit.json` (`kit.photos_dir()`, about line 240). That is how a kit made from a backed-up shoot, or from the editing queue's Make posts from this shoot, uses the export folder with no copies. About a dozen scripts already read photos through it.
- `vault_points.py` and `vault.py` (`point`, `use`, `keep`): the library's pointing. Each file is remembered by place, size, time, a hash of its first megabyte, and the drive's name and own number. It already has the states and lines for a drive that is unplugged ("This one's on {drive}. Plug it in to use it."), a file that changed, and a file that is gone. `this_computer.drive_of` and `drive_there` tell whether a drive is plugged in.
- **Footage has no pointer.** `reel_page.footage_dir(kit)` is the kit's own `Footage` folder, and `ideas.py`, `library_page.py`, `one_video.py` and `single_posts.py` look there too. Videos are where the new work is.

## Things to work out in the build

- **Choose photos can pick files from several folders**, so one `photos_dir` is not enough for the box. It likely needs a pointer per file, the way the library does it. Choose a folder with everything ticked is the simple case.
- **Unticked files.** A folder with some photos unticked must not bring the unticked ones in just because the kit points at the folder.
- **+ Add photos on an existing kit.** A kit that already holds copies stays as it is; decide whether new files added to it point or copy, and keep photo numbers fixed either way (the v27 rule: no number ever means another photo).
- **Every reader of a kit's photos and videos** has to work with files that live elsewhere: the reel page and footage editor, the talking reel, both designers, ideas and drafts, `steady.py`, the posting queue's grid photo, the home page's photos, the recap. Previews (520 and 1600) are already the kit's own.
- **Find my photos**: match by name and size, say plainly how many were found and how many weren't, and never point at a file that doesn't match. Safe to run twice.
- **Renames.** `rename_shoot.py --files` and a join can rename files a kit points at. The library already has this gap noted (version 12, "a pointed vault file inside a shoot whose files are renamed"); a kit must follow or say so.
- **Single posts and the library** already use hard links or checked copies; leave them alone unless something breaks.
- **A PC**: drive letters change. The Studio File already keeps a drive's name and own number beside its letter; use the same idea.
- **iCloud-only files**: the library already detects and fetches them; reuse that.

## Rules that still hold

- Their photos and videos are only ever read. Nothing of theirs is moved, renamed or deleted by this.
- "Can't read it" is never "it is empty": an unplugged drive must not make a kit look like it has no photos, renumber anything, or drop a reel's picks.
- A photographer never sees a file path; a drive is named ("on G PAPA").
- The know-nothing test for every new line and button. New words are drafts for Dustin and Nicole; say "the Assistant".
- This touches files and records on a drive, so it gets reviewers and a fix round, each fix with a check that fails without it. Tests on pretend kits with a scratch `STUDIO_HOME`, never the real `~/.studio`.

## History this changes

Copying was Dustin's call on Oct 30: he dragged a folder into the drop box, Finder moved it, and his exports folder was empty. Copies made that impossible. The box now uses the computer's own file and folder windows and dragging is gone, so that risk is gone too. Add a dated note in CLAUDE.md where the Oct 30 "copies, never moves" and the v35 "one box for adding photos" notes stand.

## Theirs to decide (build one way, then ask)

- The exact words of the unplugged-drive message and of Find my photos.
- Where Find my photos sits (on the post kit page, on the message itself, or both).
- Whether + Add photos on an older, copied kit points or copies.
- Whether to offer a "Keep a copy" choice on a kit, as the library has on a photo.

## Not part of this

- Nicole's Claude is holding "videos and ideas fixes" for her next handoff. They come with that handoff, not this build.
- Nicole's 39 GB "Assistant Practice" folder is her own Claude's test copies. It is hers to clear; nothing for us to do.
