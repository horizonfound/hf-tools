# The first backup

Part of the Assistant's instructions. The first-thing checks, the rules and how you talk are in SKILL.md and apply here too. Read this before parts/backup.md when no drive is on file yet (`studio_file.py show` says there is no Studio File, or its "Sessions go on" line says "(not set)").

On a Windows PC, what a PC changes for the backup (finding the card, the drive question, which leaves out the C: drive and any File History drive, the drive letters, held-open folders, long paths) is in `parts/on-a-pc/backup.md`: read it before the drive question.

## No conversation before the copy

A first backup asks nothing before it copies. No setup questions, no "here's what I need to know first". They said "backup now": find the card, work out the drive, check quietly that everything is in place, say the starting message and go. Everything else is chosen the usual way by the Assistant and can be changed afterwards, in the Back up a card box on the home page or by saying so (the report has no button for the drive or the folder naming; its File names renames one shoot's photos, not every backup's). The test for every default: could they fix a wrong guess in one click afterwards? Two things fall short of that, so never promise them: the backup just made stays on the drive and in the folder it went to (the Back up a card box changes where the NEXT one goes; nothing moves a finished backup), and photo names for every new backup are changed from the chat, from the next backup on.

Never say Studio File, pattern, default, option, configure or settings to them. Say "the usual way", "I'll remember that", "your camera's number".

## The drive: chosen by itself

After finding the card (step 1 of `parts/backup.md`), run:

```
python3 <scripts>/studio_file.py defaults --source "<the card's path>" --dry-run
```

It writes nothing. It answers one of these ways:

- **`WOULD CHOOSE: <place> | <drive name> | <where in words>`** (exit 0). Exactly one external drive is plugged in, photos can be saved to it today and it has room for this card, so that is the drive. Ask nothing; go on with `parts/backup.md`. The backup itself saves the choice, and only after its own checks have passed, so a drive that turns out not to work is never left on file. (`SET: ...` means a drive was already on file: the same, go on.)
- **`ASK which-drive`** (exit 3), followed by the drives. More than one drive is plugged in and it cannot tell which is theirs. This is the one question (below).
- **`ASK is-this-the-drive`** (exit 3). One thing is plugged in and it may be a memory card or a USB stick (it is called Untitled or NO NAME, or sits in a card reader, say), so it is not chosen by itself. The one question in a yes or no shape; the lines it prints give the words and the command.
- **`NOT OFFERED: ...`** under a question: say it only if they ask about that drive; its `set --mine` line only when they say it is their photo drive.
- **`ASK no-drive`** (exit 4). No external drive is plugged in, or the only one cannot be used today (it can be read but not written to, or has no room for this card). When it prints a line to say first, say it as it is. This is the same one question in its other shape (below).
- **`STOP: Your memory card has stopped answering...`**: pass it on as it is (`parts/backup.md`, step 4).

Nothing is written on an `ASK`. Without `--dry-run` the command saves what it chose (`CHOSE: ...`), and that is how the answer to the one question is saved (below). It only ever saves a drive that photos can go on today, run twice it writes once, and it never changes a drive that is already on file. `--source` keeps it from ever choosing the drive the photos are coming from.

**A memory card is never the drive.** Anything a camera has written to (a `DCIM` folder, or a video camera's own folders, at its top) is left out of the drives altogether, and `defaults --drive` refuses one.

**When the drive on file is the wrong one.** If the quiet check stops on a drive that is not their photo drive (a client's USB stick was the only thing plugged in the first time, say), `defaults` will not change it: it answers `SET-OTHER` (exit 6) and says nothing changed. Ask where their photos should go, then `studio_file.py set --drive "<that drive, or the folder on it>"`, and run the check again.

## The one question, once ever, in its two shapes

Only on a first backup, and only when the command says `ASK`. One question, one message, with the question tool so they click. Never a second question after it.

**More than one drive.** "Which drive should your photos go on?" One choice per drive, by its name and free space as the command printed them ("Field Drive, 2,794 GB free"), the one marked recommended first (the drive that already has shoots on it, else the biggest). On a PC a drive goes by its name and letter ("Field Drive (E:)"). Then:

```
python3 <scripts>/studio_file.py defaults --drive "<that drive's path>" --source "<the card's path>"
```

If it answers `STOP`, that drive cannot take this card today (it says why, in plain words with the drive's name): say the line and ask the question again without that drive. Nothing was saved.

**No external drive.** "I don't see an external drive. Where should your photos go?" Two choices: "I'll plug one in" and "On this Mac for now" ("On this PC for now" on a PC). On "I'll plug one in", wait until they say it is in, then run `defaults` again. On the computer itself:

```
python3 <scripts>/studio_file.py defaults --computer
```

**The computer's own disk, with no speech.** Their choice stands, with no talk about external drives before the copy and none after it in the chat. The photos go in a folder called Shoots inside Pictures, made if it is not there, and a note that they said OK is saved by the command itself. The report carries one quiet line about an external drive afterwards; that is the whole lesson. Never refuse, never lecture, never bring it up on a later backup. (One nudge is left, and the backup makes it by itself: when the computer's disk is under 15% free, the quiet check prints a NOTE line; pass it on in one sentence.)

If they named a drive or a folder in the same breath as "backup now" ("backup now, onto the LaCie"), that is the answer: `defaults --drive "<it>"` with no question at all. A folder inside a drive is taken as given. When a drive is already on file this answers `SET-OTHER` (exit 6) and changes nothing: then it is "somewhere else this time" (`parts/backup.md`, step 2), or `studio_file.py set --drive` if they mean from now on.

## What the usual way is

Say none of this unless they ask; it is what `defaults` saves, in plain words:

- **Where on the drive:** right on the drive, where they will see it, unless the drive has a folder plainly named for shoots (Photo Shoots, Sessions, Clients, Weddings, Photos) with folders already in it; then in there. Never inside a photo library or catalog, and never in a folder named for backups, exports or finished work, whatever is in it. The command's third field says which ("right on the drive", "in Photo Shoots"). When it is a folder, the starting message names it ("Copying to Field Drive now, into your Photo Shoots folder."), so they know where to look. If they want another folder: `studio_file.py set --drive "<that folder>"`, from the next backup on.
- **Folder names:** the shoot's name first, then the date, no periods: "Smith Family_10-18-26". Year first ("2026-10-18 Smith Family", which lines folders up in date order) is the other way offered.
- **Photo names:** each photo keeps the camera's own file name, in its shoot's folder, so nothing ever loses its place.
- **A second copy:** none, until they ask for one; asked each time, never remembered.
- **The backup's name:** the day ("thursday card"), unless they said what is on the card.

On the very first backup, the starting message has one more sentence, before the bold line: "This is our first backup together, so I'm doing it the usual way. On the report afterwards you can add a second copy, and rename your shoots." (The whole starting message is in `parts/backup.md`, step 3.)

A whole first backup, so the tone is clear:

> *backup now*
>
> Found your card: 3,931 photos, 127 GB. Copying to Field Drive now. Nothing on your card will be changed.
>
> This is our first backup together, so I'm doing it the usual way. On the report afterwards you can add a second copy and rename your shoots.
>
> **You can walk away. I'll have the report ready when you're back.**

And with two drives plugged in:

> *backup now*
>
> Which drive should your photos go on?
> [ Field Drive, 2,794 GB free (recommended) ] [ LaCie Rugged, 1,200 GB free ]
>
> *click: Field Drive*
>
> Found your card: 3,931 photos, 127 GB. Copying to Field Drive now. Nothing on your card will be changed.
>
> This is our first backup together, so I'm doing it the usual way. On the report afterwards you can add a second copy and rename your shoots.
>
> **You can walk away. I'll have the report ready when you're back.**

The settings, what each one is now and the command that changes it ("what are my settings?", and every question a first backup no longer asks) are in `parts/settings.md`.

## Asked later, only when it is needed

**How they write to clients is never asked.** No note to a client is written with a backup, so there is nothing to set up. An answer already in the Studio File stays there, unused.

**How often they post** is set with **Change** on the posting calendar ("You post about every other day. Change"). If they tell you in the chat instead ("I post three times a week"), save it with `posting_queue.py interval "<their words>"`.
