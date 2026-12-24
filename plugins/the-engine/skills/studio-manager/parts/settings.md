# Their settings: "what are my settings?" and where each old question lives now

Part of the Assistant's instructions. The first-thing checks, the rules and how you talk are in SKILL.md and apply here too. A backup itself is in `parts/backup.md`; the first backup in `parts/first-backup-setup.md`.

## "What are my settings?"

`python3 <scripts>/studio_file.py glance` prints how a backup is done for them as a few short plain lines (where the photos go, that a second copy is asked for after each backup, how folders and photos are named). Say those lines as they are, one per line. It is never shown before a backup and never asked about; it is only the answer when they ask. To change one, they say so, and the table below has the command for each; a change counts from the next backup on.

## Where each old question lives now

| Was asked before the copy | Where it lives now |
|---|---|
| Which drive, where on it | Chosen by itself (one question at most). The Back up a card box on the home page changes it for the next backup (its Change link; the report has no button for this); from the chat ("put my photos on the LaCie from now on", or a different folder on the same drive): `studio_file.py set --drive "<the drive, or the folder on it>"`. Nothing moves a backup already made. A drive refused for a camera folder at its top: `parts/stops.md`. |
| A second copy? | Not asked, and never remembered: the second drive is asked each time. **Make a second copy** on the report makes one of that backup afterwards, with the same shoot folders and photo names as the photo drive; from the chat it is `second_copy.py` (`parts/second-copy.md`, "A second copy, after the backup"). There is no setting for every backup any more: if they ask for one ("copy my shoots to a second drive too"), say it is asked each time, on the report. Never a cloud folder (Dropbox, Google Drive, iCloud): raw files are far too big to sync. |
| How shoot folders are named | Not asked. The Back up a card box on the home page shows how folders are named, with a Change link that offers the two ways (the report has no button for this; `parts/report-changes.md`, "How shoot folders are named"). When they say they name them another way: `studio_file.py set --offered 2` (year first, "2026-10-18 Smith Family"; `--offered 1` is the usual way, "Smith Family_10-18-26"), or for their own way ask them to paste the name of one past shoot folder, read back what `studio_file.py pattern "<it>"` gives, and on yes `studio_file.py set --example "<it>"`. From the next backup on. |
| Photo names | Told nowhere. Photos keep the camera's names. Named for the shoot instead (Smith_0001_IMG_4471.CR2): `studio_file.py set --file-names shoot`, from the next backup on; `--file-names original` goes back. |
| How they write to clients | Never asked. A backup comes with no note to the client. |
| How often they post | Set with **Change** on the posting calendar ("You post about every other day. Change"). Never asked by you before a backup. |
| How many memory cards | Not asked. Every card is its own "backup now"; **Back up the next card** on a backup's report starts the next card and puts it on the same report; two finished backups are put on one report from the chat (`parts/report-changes.md`), and when they say this card continues the last one, the two are joined (`parts/backup.md`). **Eject my card** is a button at the end of every backup. |
| What's on the card? | Not asked. The name box and Rename on the report; What they say without being asked is still used and kept. |
| "Same as usual?" | Not asked. `studio_file.py glance` is the answer to "what are my settings?". |
| Phone taps for several cards | Only when they ask ("set up phone taps"): `phone_setup.py url`. The ordinary tap at the end of a backup stays. |
