# Two cards on one report, how shoot folders are named, and where the next backup goes

Part of the Assistant's instructions: three things from "What the report lets them change" that are not buttons on the report and are said to you instead. The first-thing checks, the rules and how you talk are in SKILL.md and apply here too. The rest of the report (each shoot, renaming, File names, Another card) is in `parts/after-the-report.md`; "what are my settings?" is in `parts/settings.md`.

**Two finished backups that are one shoot ("this shoot was on two cards", after both are backed up).** When both cards are already backed up, you link them with the command below, and the report becomes the shoot's page: the verdict for every card on top, then each card's own report under it.
- It joins the reports only. "Each card's photos stay in their own folders." Say that if they expect one folder; nothing can merge two cards' photos into one folder today.
- From the chat ("this shoot was on two cards", "the wedding was on both of those cards", "put those two backups on one report"), the older card first:

```
python3 <scripts>/shoot_report.py link "<card 1's backup>" "<card 2's backup>"
```

  Then show the report of either one; it is the shoot's page now. A card that is still to be backed up: `parts/backup.md` (`night.py --with`).
- **"I picked the wrong card", "take those two apart":** `python3 <scripts>/shoot_report.py unlink "<the backup that does not belong>"`. It takes that card off the shoot's report; the other cards stay together (or, when one is left, it is a backup with its own report again). Records and pages only: no photo or folder is touched, and the record before is kept. Then show the report again (a report server already running needs stopping first). There is no button for this on the page.

**How shoot folders are named ("change how my shoots are named").** The Back up a card box on the home page shows how folders are named with a Change link (the two ways: "Black-sand beach_11-19-26", the usual way, and "2026-11-19 Black-sand beach"), and they can say it to you:
- When they say it ("change how my shoots are named", "I name my folders differently"): ask one thing, "Paste the name of one of your past shoot folders, just as it is on your drive." Read back what `studio_file.py pattern "<it>"` gives ("So Smith Family on Oct 18 would be 'Smith Family - 10.18.26'. That right?"), and on yes `studio_file.py set --example "<it>"`. If they would rather pick: `studio_file.py set --offered 1` (the name first, then the date: "Smith Family_10-18-26", the usual way) or `--offered 2` (the year first: "2026-10-18 Smith Family"). The command prints "Shoot folders look like: ..."; read that back so they hear which one they got.
- That changes the next backup on. To bring a backup they already have into the new shape, rename each of its shoots to the name it already has: `rename_shoot.py "<backup>" --shoot s1 --name "<its name now>"`; the folder moves to the new shape and nothing else changes. Only when they ask for it.
- **Photos keep the camera's own names when they are backed up.** Nothing needs setting for that. Renaming files happens only when they choose it: File names on the report, or the command in `parts/after-the-report.md` ("File names"), one shoot at a time. A photographer who wants every new backup's photos named for the shoot instead (Smith_0001_IMG_4471.CR2) can say so: `studio_file.py set --file-names shoot`, from the next backup on; `--file-names original` goes back. Two photos of one shoot with the same camera name (two cameras, a counter that went round) are never put on top of each other: the later one gets "-2" before its ending (IMG_0001-2.CR2), and the sorter says how many.

**Where the next backup goes ("use a different drive next time").** The Back up a card box on the home page shows where backups go, with a Change link that picks a drive and a folder on it, and they can say it to you (below). The photos from a backup already made stay where they are. Nothing is moved, ever: no button and no command moves a finished backup to another drive, so never say one will.
- From the chat ("use a different drive from now on", "put my photos on the LaCie next time"): `studio_file.py drives` to find the one they named, then `studio_file.py set --drive "<that drive, or its shoot folder>"`. Say the same line back: the next backup goes there, this one stays where it is.
- A drive an earlier version saved for second copies is no longer set apart: it can be chosen for the next backup like any other drive.
