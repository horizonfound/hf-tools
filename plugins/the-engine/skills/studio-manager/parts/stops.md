# When something stops, and "is my card safe to format?"

SKILL.md's checks, rules and way of talking apply here too.

## "Is my card safe to format?"

**Never answer from memory or a past backup's report.** Find the card that is in now (`studio_file.py cards`), run `night.py --check --source "<card>"`, and go by what it prints. A card that ejected is not a yes. Two cards in: check each.

- **"This card is already safe"**, or "This backup is finished and settled" ending "The card is in the ledger.", with no "Keep the card" line after it: yes. Name the drive and day. (A second copy still to be made: still yes; say so.)
- **Anything else: "Keep the card."** Then why, in one line: "PREFLIGHT OK" (this card, or something on it, isn't backed up: offer the backup); its photos are no longer on the drive, or not where the backup put them; "Picking up where the backup left off" (not finished: run it); damaged copies; "I can't tell"; a rename or join to finish; a sample; "not everything on it could be read"; any STOP or question.
- **No card in:** say which backup you know of and its day, and that you can only tell with the card in.

## When something stops

Say its line first. If it says "say go" or "try again", clear the cause and run the very same command once more. The same stop twice, a program error, or a line with no way on here or in your part: change nothing more, say what is known, say this one needs Horizon Found, and keep the card. Say "nothing is lost" only when the line does.

**Never, to get past a stop:** move, rename, copy or delete a file of theirs with the shell; edit, delete or swap a record; undo moves by hand from a log; write to, eject or format a card; use a flag below without the yes it names.

| The line | The one way on |
|---|---|
| "I can't tell whether this card is already backed up" | The same command once more; then `--again` (a whole fresh copy) only when they ask |
| "This card was backed up, but ..." damaged; "no longer match what came off the card" | Keep the card. With it in, offer a fresh copy; on their yes, `night.py --source "<card>" --again`, with a new `--name` if that backup had one. Card already formatted: Horizon Found |
| files "no longer on your drive", "no longer where the backup put" them | Read the names out. If they took them out themselves, nothing is wrong. If not, keep the card; the same backup again copies it afresh |
| "A rename or join of this backup has to finish first" | `join_shoots.py "<backup>" --finish`, then the command again |
| "already exists at the destination and is different" | Name the files. Ask: move the drive's copy aside and use the card's? On a yes, `--set-aside-differing`; then say it is kept with the backup's records |
| "You already have a folder called"; a file over 4 GB | Another name; another drive |
| "Should your photos go on ...?" | On their yes, the command its `Yes:` line prints (mostly `studio_file.py defaults --drive "<drive>"`), then the command again |
| "has a camera folder (DCIM) at its top" | Only when they say it is their own drive, never a card: `studio_file.py set --mine "<drive>"`, then the command again |
| "is not the one your photos go on" | They plug theirs in. If this is their new one: `studio_file.py set --drive "<it>"` |
| "I can't read your settings"; an Assistant folder found from before | `studio_file.py found`, read it back, and on their yes the `adopt` line it prints; then `edit_queue.py scan --place "<the backups' place>"`. A second folder only if they ask: `posts.py setup --where "<place>" --another` |
| "Your Assistant folder isn't there right now", or a folder "should be at" a place and isn't | They plug its drive in. When the line, or `studio_file.py found`, names it elsewhere: on their yes that it is the same one, `posts.py setup --home "<that folder>"` |
| Your Content isn't where it was | They put it back in the Assistant folder under that name. Deleted on purpose: `posts.py setup --home "<the Assistant folder>"` |
| "own disk is full" | They free space |
| "I can't read my own note", "one of my own notes", "own records can't be read" | Keep the card. Once more at most, then Horizon Found |
| "could not be matched", "STILL NEEDS A LOOK" | `rename_shoot.py "<backup>" --standing` names the file. Look with them; `join_shoots.py "<backup>" --finish` checks it again |
| "The record of ... is damaged" or missing (a post kit) | Say what a fresh one won't know (the line after it lists that); only on a yes `kit.py mend "<kit>"`, and read its line back |
| the posting queue "could not be read", "can't be read right now" | Once more. When it says there is no earlier save: say the line-up and its dates go, the post kits stay; only on a yes `posting_queue.py set-aside` |
| "LOST TRACK", or the library's "lost track of where this one is" | `vault.py show` says which. On their yes, `vault.py add "<the folder it names>"` again: same numbers, and any clips from that go |
| a damaged reel record with no earlier save | Say its reels must be chosen again; only on a yes `reel_page.py set-aside "<kit>"` |

No command moves their folder out of the way (they rename it) or takes a joined shoot apart (Horizon Found).
