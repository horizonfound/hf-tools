# Drive-safety inspection of The Assistant (Dec 22, 2026)

For Dustin and Nicole, for the record. **Nothing was fixed.** This is a list for the two of you to read together and decide what gets fixed, and in what order.

## The short version

- **No inspector found a way for the memory card being backed up to be changed, renamed or deleted.** A whole pretend backup, run twice, with a second copy and an eject, left the pretend card the same in every name, size, time and byte. One caution: a *second* memory card that is plugged in at the same time can be written to (D4, D5 and note N3).
- What did turn up falls into two kinds. A few ways a photographer could be **told a card is safe when it is not**, or have a file of theirs written over. And many ways a backup, rename or second copy can get **stuck for good** with nothing lost.
- **190 findings stood.** Several inspectors often found the same thing from different sides, so merged they are **125 entries**: 7 where something of theirs can be lost or written over, 17 where they are told "safe" or "checked" and it is not true, 51 where something gets stuck or stranded, and 50 smaller notes.
- **Nothing here ran on a real memory card, a real drive, or a PC.** Every card and drive was a small pretend folder or a small disk image on Dustin's Mac. See the last section.

## What was inspected, and how

**What:** every part of the Assistant that touches photos on a drive. The copy and check, the backup started from the home page, sorting and putting shoots away, renaming, joining shoots and the several-cards report, the second copy, the steps that change bytes (turning sideways video clips, the first-look pictures), post kits that point at photos, the library and its linked files, post kits that copy, how the Assistant knows drives and cards, bringing older work over, CapCut's list, and the editing queue.

**How:**
1. **16 inspectors.** Twelve each took one area. Four each took one way of failing across every area: every place a file is deleted or written over (about 788 places in the code), "the card is never written to", being cut off part way, and two things running at once.
2. **A skeptic for every finding.** The skeptic first looked for a guard the inspector had missed, then tried to make the fault happen on pretend cards and drives, and gave its own severity and odds. Where the skeptic's severity differs from the inspector's, the skeptic's is used here.
3. **A critic's second round.** A critic read the first round and named six gaps. Six more inspectors took those: reel and media files, paths that stop being true (a drive renamed or back under another name), an update landing mid-task and records written by older versions, FAT32 and exFAT drives (names and file times), what the instructions tell the Assistant and the photographer to do, and the Assistant's own home folder (lost, full disk, clean-ups).

That is 22 lanes in all. None failed.

## The counts

| | Findings as reported | After merging duplicates |
|---|---|---|
| Something of theirs lost or written over ("loss") | 12 | 7 |
| Told safe or checked when it is not ("false-safe") | 28 | 17 |
| Stuck or stranded, nothing lost ("strand") | 80 | 51 |
| Smaller notes | 70 | 50 |
| **Total that stood** | **190** | **125** |

By the skeptic's verdict:

| Verdict | As reported | After merging |
|---|---|---|
| Made to happen on pretend cards and drives | 183 | 120 |
| Holds on paper, but the last step could not be faked | 7 | 5 |
| Unverified | 0 | 0 |
| Thrown out whole | 0 | 0 |

No finding was thrown out whole. About twenty were **narrowed**: a part refuted, a trigger corrected, or "for good" found to be overstated. Those are in "Thrown out" near the end.

**A caution about "made to happen."** In many entries the *result* was made to happen with the Assistant's own code, but the *cause* was put there by hand: a file emptied to stand in for a power cut, a few bytes changed to stand in for a failing drive, a folder locked to stand in for a card that will not read. Each entry says which.

## The same few roots keep coming up

Most of the 125 entries grow from six roots. Fixing a root clears many entries at once.

1. **Records are saved by emptying the file and writing it again, and a record that can't be read is taken for "nothing there."** A stop at the wrong instant leaves a record empty; the next step then acts as if nothing had ever been set up, and often saves that emptiness back. (T19, T20, T21, D14, D17, and many notes.)
2. **"Checked" and "safe" are said on thinner proof than the words claim.** A file's size, a file's name, or a read answered from the computer's memory. (D1, D2, D6 to D10, D15 to D18.)
3. **On a Mac a drive is known only by its name and path.** Another drive of the same name is taken for it; the same drive under a new name is a stranger. (D4, T6, T7, T8.)
4. **A card file's lock and other marks are copied onto the copy.** A photo protected in the camera then jams the sort. (T2, T28.)
5. **The chat's commands lack guards the pages have.** The home page refuses a memory card as the place for photos; three chat commands do not. (D4.)
6. **A stop that can never clear, and no instruction for it.** Several stops repeat on every try, and the instructions give the Assistant nothing to do but "run it again." (T17, T24, T25, T30, T36.)

## How to read the entries

- **D1, D2...** are the ones that matter most: loss or false-safe. **T1, T2...** are stuck or stranded. **N1...** are notes.
- "The list of files the backup keeps" is `manifest.json`, the backup's own record of every file and a fingerprint of its contents. "The card list" is `cards.json`, the Assistant's list of cards it has already backed up.
- "Saved in place" means a file is emptied and then written again, so a stop in between leaves it empty or half written.
- "Found by" names the inspector's lane and its own number, so each entry can be traced back.
- Code file names are in `plugins/the-engine/skills/studio-manager/scripts/` unless a line says otherwise.
- "The 100 holes" is `docs/product-flow-holes-2026-12-17.md`.
- The repro scripts were copied to `reference-private/drive-safety-repros-2026-12-22/` on Dustin's Mac (a folder that is never pushed to GitHub), one folder per inspector. Only the scripts were kept, not the pretend cards and drives they build.

---

# The ones that matter most

Ordered by how likely they are to be met, and at equal odds, a loss ahead of a false "safe." None of these 24 is in the 100 holes; where part of one is already written down somewhere, the entry says so.

### D1. The drop box's closing line says "clear it out whenever you like" when photos and working files in it were never copied.

- **Kind:** false-safe. **Verdict:** made to happen.
- **How it happens:** They drag a folder into Drop a shoot here. On the same drive Finder *moves* it, so the drop box now holds the only copy. The folder has two shoots plus a Photoshop file, a TIFF, a RAW and a screenshot. The Assistant sorts "just the beach one."
- **What they end up with:** Three beach photos are copied. The line still ends: "Every copy was checked against the original. What you dropped is still in the drop box... or clear it out whenever you like." The other shoot's photos, the Photoshop file, the TIFF, the RAW, the screenshot and a Photos library exist only in the drop box. If they clear it, those are gone. A second form: after everything was sorted, one copy was cut to 10 bytes and a Photos library left in the drop box, and the look still said "Everything in the drop box has already been copied... You can clear the drop box whenever you like." That check goes by name, size and file time, and whether a file of that name exists.
- **How likely:** plausible. Any drop that holds more than the finished photos being sorted. Less everyday now that the folder picker and the pointing box are the first ways in.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/gap-what-people-are-told-to-do/verify/w3.sh` (second form: `w3b.sh` beside it).
- **Proposed fix:** Say "clear it" only when every file in the drop box, libraries included, has a checked copy. Otherwise end by listing what is still only there. Change the instructions' sample line the same way.
- *Found by told-to-do W3. Code: posts.py:873-884, 353-355, 347, 249; parts/photos-in.md:18.*

### D2. Once a second copy is recorded as made, it is called made for good and can never be made again, even when the second drive is wiped, lost or dead.

- **Kind:** false-safe. **Verdict:** made to happen.
- **How it happens:** A second copy finishes. Later the second drive fails, is lost, or is wiped. They plug in a new drive, or the wiped one under its old name, and press Make a second copy.
- **What they end up with:** On the wiped drive: "This backup already has a second copy, on LaCie. Nothing to do," with not one file on it. On a new drive: "...I keep one second copy of a backup." Refused, for good. Your backups keeps saying "Two copies." They believe they have two copies, have one, and no button makes a real second one.
- **How likely:** plausible. Backup drives die and get replaced, and that is the moment the button matters most.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/second-copy/verify/a2.sh` and `reference-private/drive-safety-repros-2026-12-22/gap-update-mid-flight-and-old-records/verify/a4_two_copies_after_second_gone.py`.
- **Proposed fix:** When asked again, or when the second drive is plugged in, look at it (names and sizes at least). If the files are not there, say so, and let a new second copy be made on the drive they pick. With the drive unplugged say "Two copies (second drive not plugged in)."
- **On record?** Half. CLAUDE.md's version 10 note lists "a second copy whose files are gone is still called made" as known and left. That a replacement copy is refused for good is not written anywhere. Not in the 100 holes.
- *Found by second-copy A2, update-mid-flight A4. Code: second_copy.py:1255-1260, 1304-1308, 1859-1875, 1936-1939; backups_page.py:512-514.*

### D3. Asked "is my card safe to format?", the instructions tell the Assistant to go by the report, which is about a past backup and not the card that is in.

- **Kind:** false-safe. **Verdict:** holds on paper. The instruction and the data were shown; what the Assistant would really answer in a live chat could not be simulated.
- **How it happens:** They back up a card, shoot more on it (or swap to a second card; cameras give every card the same name), and ask in the chat whether the card is safe to format.
- **What they end up with:** The last report says "The card is safe to format when you're ready." After three new photos were written to the pretend card, the report said exactly the same and the three photos were nowhere on the drive. Only one command notices (`night.py --check`), and no instruction names it for this question. Also: the "done" phone tap ends "Card is safe to format" with no condition, even when a folder was backed up.
- **How likely:** plausible. Shooting more on a card after backing it up, then asking before formatting, is ordinary. A model may well notice the report's date and check the card anyway.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/gap-what-people-are-told-to-do/verify/w8.py`.
- **Proposed fix:** Change the instruction: find the card, run the check, and say safe only when it answers "This card is already safe." With no card in, say which backup the report is about. Make the tap's last sentence depend on a card having been the source.
- *Found by told-to-do W8. Code: parts/hello.md:48; parts/backup.md:67; parts/backup-from-home.md:30; night.py:648-670; eject_card.py:60-72.*

### D4. From the chat, a backup, the usual photo drive, or the Assistant folder can be put onto another memory card, and the first card is then called safe to format.

- **Kind:** loss. **Verdict:** made to happen, four times over, by four inspectors.
- **How it happens:** Any of these, all reachable from the chat's own instructions. (1) "Put this one on the other card": the backup is run with the second card as the place. (2) A card is named as the photo drive and saved (`studio_file.py set --drive`); every later backup then goes there, and so does the Assistant folder that + A new shoot makes unasked. (3) A card is named as where posts should live (`posts.py setup --where`). (4) On a Mac the saved photo drive is only a path such as `/Volumes/Untitled`; the drive is unplugged and a card with the same name is in a second slot.
- **What they end up with:** The second card gets a small test file, then the whole backup, its shoot folders and its hidden records. The report says the first card is safe to format. Its only copy now sits on a card that will itself be formatted in a camera. The second card's own photos are not changed. Rule 1 (a memory card is never written to) is broken for that card.
- **How likely:** rare. It takes the chat handing a card's path to a command: two cards in at once, and the photographer naming the card. Route (4) needs bad luck twice. The home page box and `defaults --drive` both refuse a card ("That is a memory card. Photos belong on a drive that never gets formatted."), and the drive list never offers a card a camera has written to.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/copy-core/verify/a1_repro.sh`, `reference-private/drive-safety-repros-2026-12-22/computer-layer/verify/c2/repro_c2.py`, `reference-private/drive-safety-repros-2026-12-22/gap-paths-that-stop-being-true/verify/p1_card_as_place.py`, `reference-private/drive-safety-repros-2026-12-22/gap-what-people-are-told-to-do/verify/w4.sh`. Not tried with real cards.
- **Proposed fix:** Ask the existing memory-card check in the three places that lack it: where a drive is saved, in the backup's quiet check before its test file is written, and where the Assistant folder is set up. On a Mac, save the photo drive's own ID beside its path and stop when the drive at that path today is a different one, as a PC already does.
- *Found by copy-core A1, computer-layer C2, paths P1, told-to-do W4. Code: night.py:250-275, 742-744; backup.py:433-436; studio_file.py:421-422, 448-458, 1004-1010; posts.py:179-222; new_shoot.py:184-226; parts/first-backup-setup.md:31-33, 55; parts/backup.md:23; parts/report-changes.md:22; parts/settings.md:13.*

### D5. On a first backup, a second memory card that has no camera folders yet can be chosen as the photo drive with nobody asked, and the same kind of card is offered for the second copy.

- **Kind:** loss. **Verdict:** made to happen (with pretend drives the Mac could not tell were removable).
- **How it happens:** First backup ever, no drive on file, on a Mac. Besides the card being backed up, the only other thing plugged in is a card or stick of 8 GB or more with no DCIM folder at its top (new, or formatted on the computer), in a reader the Mac does not name as a card reader. They say "backup now."
- **What they end up with:** With no question: "First backup: your photos go to Untitled, right on the drive." The shoot is copied and sorted onto the second card, that card is saved as where every later backup goes, and the first card is called safe to format. Separately, Make a second copy lists such a card by name and accepts it, even when the computer does flag it as removable ("Second copy made on Untitled: 11 files, every one checked").
- **How likely:** rare. A card formatted in a camera usually has DCIM and is left out.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/card-never-written/verify/a2_blank_card_chosen.py` (second copy: `a2b_second_copy_onto_blank_card.py` beside it, and `reference-private/drive-safety-repros-2026-12-22/second-copy/verify/a10.sh`). Which real readers name themselves is unknown.
- **Proposed fix:** Never choose a drive unasked without positive proof it is a drive. Ask the one yes/no question whenever the lone candidate is empty, small, has a default name (Untitled, NO NAME), or the Mac reports it as removable. Leave possible cards off the second copy's list, or mark them.
- **On record?** CLAUDE.md names "the Mac card-reader gap" under Not built. Not in the 100 holes.
- *Found by card-never-written A2, second-copy A10. Code: studio_file.py:202, 255-265, 343, 353, 739-746; this_computer.py:603-604, 707; night.py:624; second_copy.py:343-361, 1329-1333.*

### D6. A folder on the card that cannot be listed is skipped without a word, and the card is still called safe to format.

- **Kind:** false-safe. **Verdict:** made to happen, by three inspectors. A locked folder stood in for a card's read error; both take the same silent path in the code.
- **How it happens:** A card has two camera folders. When the backup lists the card, one folder will not list: a damaged folder on the card, or a reader or cable that drops out for a moment.
- **What they end up with:** The photos in that folder are never copied and never mentioned. In the runs, 4 of 9 photos were copied; the report said "All 5 files have been safely backed up and verified. Every one was checked against the card, byte for byte" and "safe to format." Your backups shows it as checked, the card goes in the card list, and Eject my card is allowed. Worse form: the folder fails only while the list is taken and reads fine afterwards. The card is then recorded as a whole 10-file card, and the next "backup now" says "This card is already safe: 10 files backed up... Nothing to do" with 5 photos never copied.
- **How likely:** rare. But Dustin's own reader dropped off USB every 16 seconds on Nov 11, and this is exactly the day the photographer most needs the truth.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/backup-job/verify/a5.py`, `reference-private/drive-safety-repros-2026-12-22/card-never-written/verify/a1_unlistable_folder.py` (worse form: `a1b_folder_drops_out_for_a_moment.py` beside it), `reference-private/drive-safety-repros-2026-12-22/gap-what-people-are-told-to-do/verify/w1.sh`.
- **Proposed fix:** When listing the card, record every folder that could not be listed. Any such folder is a problem at the top of the report, the backup is "not finished," nothing says safe to format, and the card is not put in the card list.
- **On record?** No. Hole 1 in the 100 holes is a damaged *file*, which stops loudly. A damaged *folder* passes silently.
- *Found by backup-job A5, card-never-written A1, told-to-do W1. Code: backup.py:80, 600-620; cards.py:48; night.py:799, 837; report_page.py:1318-1362; eject_card.py:59-70.*

### D7. The read-back that "verifies" each copy is answered from the Mac's memory, not from the drive.

- **Kind:** false-safe. **Verdict:** made to happen on disk images, with the fault put in by hand. A real failing drive, cable or hub was not tried.
- **How it happens:** Each file is written, then read back at once to check it. A file read straight after being written comes from the computer's memory. So a write that goes wrong after it leaves the computer (a bad cable or hub, a failing drive, a drive bumped with data still in its own cache) is not seen.
- **What they end up with:** The report says every file was checked against the card byte for byte and the card is safe to format, while a file on the drive is not the file on the card. In the runs, a few bytes of a just-written photo were changed in the pretend drive itself, between the write and the read-back: the backup reported no problem. After the pretend drive was taken out and put back, the copy no longer matched the card. Measured separately: 100% of a just-written file was still in memory at the read-back. Nothing later reads the files again (the sort, the settle and a rename prove a file by its number on the drive, not its contents). The card is also read only once.
- **How likely:** rare for harm, since it needs faulty hardware. But the gap is there on every backup: the check the report describes as against the drive is, day to day, a check against memory. The two real runs in October matched an independent check afterwards, so healthy hardware is fine.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/copy-core/verify/a2_repro.py`, `reference-private/drive-safety-repros-2026-12-22/every-delete/verify/a4_readback_from_memory.py`, `reference-private/drive-safety-repros-2026-12-22/card-never-written/verify/a5_readback_from_memory.py`.
- **Proposed fix:** Make the read-back come from the drive: force the file fully out to the drive and read it back with the memory cache switched off, or read every file back in a second pass after the whole card is copied. Until then, soften the report's words to what was really compared. The same shape is in the second copy and in copies into a post kit.
- *Found by copy-core A2, every-delete A4, card-never-written A5. Code: backup.py:48-71, 195-222, 600; posts.py:653-693; second_copy.py:1653-1668.*

### D8. "Already backed up" only checks that files with the right names exist, then says every photo was checked and the card is safe to format.

- **Kind:** false-safe. **Verdict:** made to happen.
- **How it happens:** A card is backed up. Later one photo on the drive ends up empty and another is saved over. The same card goes back in before it was formatted.
- **What they end up with:** Nothing is read or compared. The home card says "This card was already backed up, so there was nothing to copy" under "Done. Every photo checked," with safe to format. The chat says "This card is already safe." The only good copy of those two photos is the card. To be fair: the first backup had truthfully said safe; this is a missed second chance to catch damage.
- **How likely:** rare. A copy on the drive has to be damaged or saved over while the card is still unformatted.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/backup-job/verify/a3.py`.
- **Proposed fix:** Before saying already safe, at least compare each file's size with the size on record, and copy again when any differs. For an "already backed up" result, do not say "Every photo checked" unless the files were read today; say when it was backed up and offer "Check them again."
- *Found by backup-job A3. Code: second_copy.py:519-543; night.py:648-670; backup_popup.py:1024-1030.*

### D9. A card with new photos can be taken for one already backed up when all its files are the same size.

- **Kind:** false-safe. **Verdict:** made to happen on a pretend card. **Unproven on a real camera card.**
- **How it happens:** A camera that writes every photo at one fixed size (uncompressed raw on some Sony, Nikon, Fuji and Leica bodies), with the camera's own small index folders beside DCIM. Back the card up. In the camera, delete two photos and take two new ones. Put the card in.
- **What they end up with:** The Assistant recognises a card by its file count, total size and a sample of six files. Count and total do not move, and five of the six sampled files are not photos. So: "This card is already safe," Done, safe to format, and the two new photos are on the card only.
- **How likely:** rare, and limited to some cameras. If a real camera rewrites one of its index files on every shot, it cannot happen on that camera; that could not be checked. Canon (compressed raw, JPEG) cannot hit it. If it does happen it is the worst kind here: new photos only on a card called safe.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/backup-job/verify/a4.py`.
- **Proposed fix:** Make the card's fingerprint cover every file's name and size, not six files. The full list is already taken, so it costs no extra reading.
- *Found by backup-job A4. Code: cards.py:60-90; night.py:648-670.*

### D10. The one report for a shoot on several cards can say "safe to format" for a card whose copy never finished.

- **Kind:** false-safe. **Verdict:** made to happen.
- **How it happens:** Card 2's copy is cut off part way. The two cards are then put on one report from the chat (the documented `shoot_report.py link`).
- **What they end up with:** The shoot's page says "All 8 files on both cards, safely backed up and verified" and "The cards are safe to format when you're ready," when only 4 of card 2's 14 files were ever copied. The page counts only the files the copy had reached. The single-card report does the same sum, but nothing builds one for an unfinished backup.
- **How likely:** rare. One card's copy cut off or paused, and the Assistant asked in the chat to join the cards before that card is run again. The report's own button does not offer an unfinished backup.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/join-report/verify/a1.py`.
- **Proposed fix:** Call a card good only when its backup says finished, has no problems, is not a sample, and every file is checked. Have the link command refuse or say so for a backup that is not whole.
- *Found by join-report A1. Code: shoot_report.py:133-165, 243-262, 286, 317-321; backup.py:188, 586-587; report_page.py:1321.*

### D11. Finishing a cut-off clip turn, or undoing one, writes 36 bytes into whatever file has that name now, and only checks afterwards.

- **Kind:** loss. **Verdict:** made to happen, by two inspectors.
- **How it happens:** Two roads. (1) Undo: sideways clips were turned in a backup; later they save over one of those clips under the same name (a trim or rotate with Replace); then they ask to undo the turning. (2) Cut-off: the turning step is cut off with later clips still planned, and a different file is at one of those names when the backup is run again.
- **What they end up with:** 36 bytes in the middle of their newer file are written over, at the place the old file kept its orientation note. In a different file that place can be picture data. In one run Apple's own tool then reported the video track as switched off; a 20-byte file grew to 16,835 bytes. The run says PROBLEM but does not put the bytes back, and they were never read, so they cannot be. The clip is left marked "written," so later runs write the same place again. On road (2) the backup also can never get past this step.
- **How likely:** rare. Road (1) needs a turned clip saved over under the same name, then an undo. Road (2) needs bad luck twice. The card is never touched.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/changes-bytes/verify/c1_undo.py` (also `c1_resume.py` beside it) and `reference-private/drive-safety-repros-2026-12-22/every-delete/verify/a1_clip_turn.py`. The project's own test for "a clip changed since: refused, nothing written" passes only because the bytes it writes happen to equal what is already there.
- **Proposed fix:** Prove first, write second. Before any write: the file must be the recorded size, and one read must show it is the card's file apart from those 36 bytes. If not, write nothing and mark the clip "left." If a write ever fails its read-back, put the bytes back.
- *Found by changes-bytes C1, every-delete A1. Code: clips.py:668-693, 761-777, 803-805, 825-866; night.py:890-893; parts/backup.md:59.*

### D12. A check that fails at the end of a rename is said once and then dropped: the page says "Nothing is lost," the next press says "All set," and the backup can never get a second copy.

- **Kind:** false-safe. **Verdict:** made to happen.
- **How it happens:** A rename is cut off and finished later, on a shoot where a backed-up JPEG, DNG or TIFF has been saved over since (ordinary editing for a JPEG shooter).
- **What they end up with:** Finishing a cut-off rename checks each file against the backup's fingerprint. The edited file fails. The page says "This stopped before it was done. Nothing is lost. Press Save the names to try again." They press again: "All set." The line naming the file ("could not verify...") only ever reaches a log. So a real mismatch and a harmless edit look the same, and both are waved through. And from then on Make a second copy is refused for good with "One of this backup's shoots is part way through being renamed," which is not true and which the Assistant has no command for.
- **How likely:** rare on a Mac (a rename cut off, plus a photo saved over in place). Plausible on a PC, where a rename stops part way whenever a program holds a photo open.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/rename/verify/r4.py` (the second-copy refusal: `r4b.py` beside it) and `reference-private/drive-safety-repros-2026-12-22/join-report/verify/a6.py`. A rename that is *not* cut off passes the same edited file correctly.
- **Proposed fix:** Keep a rename that ended with a failed check visible until someone has looked, naming the files. When finishing, prove a moved file by its number on the drive, or its size and date, before reading contents, and record "changed by you since the backup" as a note, not a problem. Do not say "Nothing is lost" for a stop caused by a failed check. Let the second copy tell "half done" from "done with a note."
- *Found by rename R4, join-report A6. Code: rename_shoot.py:415-442, 921-928, 961-976, 1015-1021; name_shoots.py:122, 791-796, 895-902; join_shoots.py:843-845; settle.py:150-161; second_copy.py:1310-1318.*

### D13. Backing up a folder that holds iCloud stub files reports every file safe while the photos that are only in iCloud were never copied.

- **Kind:** false-safe. **Verdict:** made to happen with hand-made stub files. A real iCloud file was not tried.
- **How it happens:** "Back up a folder instead" on a folder in iCloud Drive (or Desktop or Documents kept in iCloud) on macOS 13 or older, which keeps a small hidden stand-in file for each photo not downloaded.
- **What they end up with:** "All 4 files have been safely backed up and verified," and the four missing photos are counted as "4 hidden Mac system files left behind, as they should be." Half the folder was never copied and nothing names it. Bringing finished photos into a post kit skips the same stubs without a word.
- **How likely:** rare. Older macOS only, and never a memory card, so nothing gets formatted on the strength of it. The harm is believing the drive holds the whole folder.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/gap-fat32-names-and-file-times/verify/f3_repro.sh`.
- **Proposed fix:** Count such stubs as photos that are not on this computer. Name them at the top of the report and never say "all files" while any exist.
- *Found by fat32 F3. Code: backup.py:80-87, 600-605; posts.py:249-252; vault_points.py:686; this_computer.py:1558-1581.*

### D14. A reel record that comes back empty after a pulled drive is replaced by a blank one on the next click, and the last good earlier copy is overwritten too.

- **Kind:** loss, of the Assistant's record of their reel work. **No photo, song or video file is touched.** **Verdict:** made to happen; the empty record was made by hand.
- **How it happens:** A shoot's reel record is left empty or half written (a drive pulled or power lost right after a save). They open the reel page and click anything.
- **What they end up with:** The page opens looking like a brand-new shoot. The first click writes a near-empty record, and the one earlier copy kept beside it is overwritten with the empty bytes. Every reel of that shoot is gone from the Assistant: photo order, Longer and Quicker marks, clips they cut and named, text on screen, the list of reels made. CapCut projects already made stay in CapCut.
- **How likely:** rare. It needs the one piece of bad luck; after that the very next click does it, every time.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/gap-reel-media-files/verify/m1_repro.py`.
- **Proposed fix:** Do what the talking reel's record already does: stop when the record is there and can't be read, set a damaged one aside, and never write a damaged file into the earlier copy. Better, start again from the earlier copy and say so.
- *Found by reel-media M1. Code: reel_page.py:1209-1216, 1255-1283, 1688, 3844, 4407, 5009-5018, 5357-5365, 5832; footage.py:776-814; arrange.py:282-297.*

### D15. A second copy that stopped part way is carried on by trusting file sizes, and then says "every one checked."

- **Kind:** false-safe. **Verdict:** holds on paper. The size-only skip was shown; what a pulled drive really leaves behind could not be simulated.
- **How it happens:** The second drive is pulled or loses power while the copy runs. The last files written are on record as checked, but what is on the drive under those names is the right size with wrong bytes. They press Make a second copy to carry on.
- **What they end up with:** Files recorded before the stop are skipped on size alone and the run ends "Second copy made... every one checked." Also: when a read-back does fail, the bad copy is left under the photo's real name among the good ones until the next run.
- **How likely:** rare. A pulled drive is plausible; that it leaves a full-size file with wrong bytes already recorded as checked is the unlikely part.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/second-copy/verify/a5.sh`.
- **Proposed fix:** When a copy is carried on after a stop that was not clean, read the already-recorded files against their fingerprints before skipping them.
- *Found by second-copy A5. Code: second_copy.py:1567-1570, 1594-1596, 1668-1671; backup.py:56-71.*

### D16. A backup that carries on after being cut off trusts the size of every file it had already recorded, and still says each was "checked against the card, byte for byte."

- **Kind:** false-safe. **Verdict:** made to happen, by four inspectors. The damage itself was put in by hand; no real power cut or pulled drive was tried.
- **How it happens:** A copy is cut off part way. One file recorded just before the cut is left on the drive at its full length with wrong bytes (what an unclean stop can leave). The same backup is run again, or Try again is pressed.
- **What they end up with:** The second run skips that file on its size, finishes, and says all files were verified and the card is safe to format. If the whole file is blank it has no date, so it is set aside in the hidden records folder and the shoot is one photo short. If only part is damaged, it sits in the shoot folder among the good ones. A later "backup now" says "This card is already safe." The instructions also tell the Assistant to say "photos already copied are checked, not copied again."
- **How likely:** needs bad luck twice: a cut-off, and an already-checked photo coming back the right size with wrong bytes.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/copy-core/verify/a3_repro.sh`, `reference-private/drive-safety-repros-2026-12-22/card-never-written/verify/a3_resume_trusts_size.py`, `reference-private/drive-safety-repros-2026-12-22/interrupted/verify/v1_resume_trusts_size.py`, `reference-private/drive-safety-repros-2026-12-22/gap-what-people-are-told-to-do/verify/w2.sh`.
- **Proposed fix:** On any run that carries on an earlier one, read the already-recorded files again and compare them with their recorded fingerprints before counting them. The card is still in, so a mismatch can simply be copied again. Until then drop "checked" from the instruction's line.
- *Found by copy-core A3, card-never-written A3, interrupted I1, told-to-do W2. Code: backup.py:196-200, 600, 620; night.py:793-803; parts/backup.md:47; parts/backup-from-home.md:9; parts/hello.md:45.*

### D17. When a finished backup's list of files cannot be read, the card is called already safe without one photo being looked for.

- **Kind:** false-safe. **Verdict:** made to happen, by four inspectors. The list was damaged by hand.
- **How it happens:** A finished, put-away backup. Its list of files is empty or damaged, and its photos are no longer where the backup put them. The same card goes in again.
- **What they end up with:** From the chat: "This card is already safe: 8 files backed up... Nothing to do," with no photo of that card on the drive. From the page: "This card was already backed up, so there was nothing to copy" with "Something needs a look: see the report" (the page does not say safe to format). Either way the card is never copied again. With the list readable, the same state is caught correctly ("8 of its 8 files are no longer where the backup put them... Copying the card again"). The guard added Nov 23 treats "cannot tell" as "nothing is missing."
- **How likely:** needs bad luck twice: the list damaged and the photos gone. One failing photo drive could cause both.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/copy-core/verify/a4_repro.sh`, `reference-private/drive-safety-repros-2026-12-22/backup-job/verify/a6.py`, `reference-private/drive-safety-repros-2026-12-22/second-copy/verify/a3.sh`, `reference-private/drive-safety-repros-2026-12-22/interrupted/verify/v2_unreadable_manifest_already_safe.py`.
- **Proposed fix:** Treat "cannot tell" as "not safe." If the list cannot be read or names no files, never say already safe: say the records can't be read and copy the card afresh under the next free name.
- *Found by copy-core A4, backup-job A6, second-copy A3, interrupted I2. Code: night.py:312-321, 648-670; second_copy.py:519-535.*

### D18. A backup started from the home page that died before it copied anything can be shown as Done, on a drive that holds none of the photos.

- **Kind:** false-safe. **Verdict:** made to happen, both forms.
- **How it happens:** Form 1: a card was backed up earlier to one drive. Today the same card is sent to a different drive from the box, and the job dies in its first seconds (computer off, app quit). Form 2: the job for card A dies before copying; card B is then backed up the same day from the chat; card A goes back in and the home page is opened for the first time since.
- **What they end up with:** "Done. Every photo checked," safe to format, with the new drive and folder named as where the photos are. Nothing is there. A dead job looks for records to decide what to say, and falls back to the card's *old* backup (form 1) or picks up the *other card's* backup of the same day name (form 2). Nothing checks that the records are in this job's place, belong to this card, or that the photos are there.
- **How likely:** needs bad luck twice (form 2, three things). The window is the first seconds of a backup, longer if the first file is a long video clip.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/backup-job/verify/a1.py` and `reference-private/drive-safety-repros-2026-12-22/backup-job/verify/a2.py`.
- **Proposed fix:** Call a dead job done only when the records found are inside the place this job was started for, were made from this job's card, and the photos are where they say. Otherwise say it stopped and offer Try again.
- *Found by backup-job A1, A2. Code: backup_job.py:224-237, 311-354, 835-844, 871; backup_popup.py:983-1037.*

### D19. When two backups in one place share a day-folder name, the second card's finishing steps run on the first card's records, and the first card can then be called already safe with its photos gone.

- **Kind:** false-safe (the inspector called it a note; the skeptic drove the whole chain and raised it). **Verdict:** made to happen.
- **How it happens:** Card A's backup is left with its last step never finished (see T24). Card B is backed up the same day and gets the same automatic day name.
- **What they end up with:** Card B is copied and put away correctly. But the steps after that (first look, report, Your shoots) run on card A's records. Card B's own report is never rebuilt and its shoot is missing from Your shoots. Both cards' lines in the card list now point at card B's records. Later, with card A's shoot folder gone from the drive and card A put in again: "This card is already safe... Nothing to do," because the check looked at card B's photos.
- **How likely:** needs bad luck twice. The wrong-report half is plausible once a backup is stuck that way; the false "already safe" needs card A's photos gone as well.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/sort-settle/verify/s8_two_backups_one_day_name.py`, then `reference-private/drive-safety-repros-2026-12-22/sort-settle/verify/s8b_already_safe_from_the_other_cards_records.py`.
- **Proposed fix:** When more than one set of records could answer for a day-folder path, go by the path written inside the records first. Never hand a new card a day-folder name whose records folder already exists.
- *Found by sort-settle S8. Code: where.py:62-75; settle.py:189-193, 304-307; night.py:349-358, 652.*

### D20. A file on the second drive that the copy did not make can be written over with no comparison.

- **Kind:** loss. **Verdict:** made to happen.
- **How it happens:** (1) Make a second copy while one photo is not where the records say on the photo drive; the run notes it as "not found." (2) Before the next run, a file with that photo's name appears in the copy's shoot folder on the second drive (they drag the photo, or their edited version, there by hand to "fix" it). (3) The photo is back on the photo drive; they press Make a second copy again.
- **What they end up with:** Their file on the second drive is replaced by the backup's version without being compared, and nothing says so. The run ends "Second copy made... every one checked." Their bytes are nowhere on either drive.
- **How likely:** needs bad luck twice. What gets written over is most likely a copy they dragged there themselves.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/second-copy/verify/a1.sh` (a second road: `a1b.sh` beside it).
- **Proposed fix:** Record "nothing of ours is there" in the "not found" note, and never let a record without that mark count as the copy's own file to redo: compare instead.
- *Found by second-copy A1. Code: second_copy.py:1574-1580, 1597; backup.py:56-69, 151-162.*

### D21. On a drive that tells capital letters apart, a rename that only changes capitals writes over a different file.

- **Kind:** loss. **Verdict:** made to happen, on the photo drive and on the second drive.
- **How it happens:** Only on a drive formatted "Case-sensitive" (uncommon; some network drives). On the photo drive: a shoot's files are named `garcia_0001.JPG`..., a file of theirs called `Garcia_0001.JPG` is in the same folder, and they press File names Rename and type "Garcia." On the second drive: the same pattern when the second copy follows such a rename.
- **What they end up with:** The Assistant treats two names that differ only in capitals as one file, which is true on an ordinary drive and false on this kind. Their own file is replaced by the backed-up photo and is gone. The run says "5 of 5 checked... All done." On the second drive, four of their files were replaced while the message said the copy "has the same folders and names again."
- **How likely:** needs bad luck twice (really three things). Cannot happen on an ordinary Mac drive or exFAT.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/rename/verify/r3.py` and `reference-private/drive-safety-repros-2026-12-22/second-copy/verify/a12b.sh`.
- **Proposed fix:** Decide "same file" by asking the drive, not by spelling. If both spellings are there as separate files, it is a file in the way and the rename stops before the first move.
- *Found by rename R3, second-copy A12. Code: rename_shoot.py:171-174, 211-224, 290-307, 390-395, 954; second_copy.py:567-574, 901-905, 931-945; this_computer.py:260-273.*

### D22. On a second drive that renumbers files when they are renamed, a copied file that failed its proof is flagged once and then forgotten.

- **Kind:** false-safe. **Verdict:** holds on paper. The forgetting is real and was shown, but only with the drive's behaviour simulated. On a Mac with APFS, Mac OS Extended, exFAT and FAT32 the path is not reached.
- **How it happens:** A shoot is renamed and the second copy follows. On a drive where a file's number does not survive a rename (reported for some PC and network drives), each file is read in full, and one file's bytes are not the backup's.
- **What they end up with:** First: "1 file could not be proved the same after the move." About 20 seconds later the report runs the follow again by itself, finds every name already right, and says the copy "has the same folders and names again... every one checked." The one piece of evidence that a second-copy photo is damaged is gone.
- **How likely:** needs bad luck twice, and not on a Mac.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/second-copy/verify/a4.sh`.
- **Proposed fix:** When a file is unproved, mark its record not ok, so the copy is no longer "done," the report names the photo, and Make a second copy re-copies it.
- *Found by second-copy A4. Code: second_copy.py:604-619, 793-804, 953-956, 1166-1177, 1567-1570; serve_report.py:632-642.*

### D23. A cut-off drop-box sort is called done, with "Every copy was checked against the original," for copies that were never read back.

- **Kind:** false-safe. **Verdict:** made to happen; the broken copies were placed by hand.
- **How it happens:** A chat "make my posts" sort is cut off. They drag the dropped folder back out of the drop box (the product's own advice for a folder moved in by accident). The sort is run again.
- **What they end up with:** Every photo whose name is in the kit is marked done without being compared with anything. "Done. Copied 3 photos... Every copy was checked against the original. What you dropped is still in the drop box." Two of the three copies were half files, and the drop box was empty. Both sentences are untrue even when the copies happen to be whole. Originals untouched.
- **How likely:** needs bad luck twice. Chat drop-box route only.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/kit-copies/verify/a1b_a2_cutoff.py`.
- **Proposed fix:** Never mark a copy done without a fingerprint. With the source gone, leave it not done and say plainly that the copies could not be checked.
- *Found by kit-copies A2. Code: posts.py:738-749, 881-883, 898-904.*

### D24. A stop in the instant a copy is given its real name leaves the photo under two names, and a later copy of the same name writes through the leftover into a file they have since moved.

- **Kind:** loss (the inspector called it a note; the skeptic rated it by kind). **Verdict:** made to happen.
- **How it happens:** A copy into a post kit is stopped in a window of microseconds. The Photos folder then holds `A.jpg` and `A.jpg.studio-partial`, two names for one file. They later move `A.jpg` elsewhere on the same drive, export the photo again, and add it again.
- **What they end up with:** The new copy is written through the leftover name, so the file they moved away now holds the new export in place of its own contents.
- **How likely:** needs bad luck three times. The backup itself is not affected.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/computer-layer/verify/c7/repro_c7.py`.
- **Proposed fix:** Before writing to a partial name, remove any leftover of that name; and when the real name is there, clear a leftover that is its twin.
- *Found by computer-layer C7. Code: this_computer.py:307-318; posts.py:660-668.*

---

# Stuck or stranded, nothing lost

In every entry here the photos are still on the drive and the card is untouched. What goes wrong is that something can never finish, or the Assistant loses track of where things are, and it takes work by hand to get out. All were made to happen unless an entry says otherwise. Ordered roughly by how likely they are to be met.

### T1. A shoot they have already culled or edited cannot get a second copy that counts.

- **How:** The second copy is offered on the report, after the backup. Before pressing it they delete a few rejects from the shoot folder. Or an editing program saves into a JPEG, DNG or TIFF, with the card already out.
- **They end up with:** After a delete, every press ends "1 photo could not be found on your drive, so it was not copied. 10 of 11 files are copied and checked so far." The copy is never called made, and the wording reads like a lost photo. The card being in does not help. After an edit with the card out: "this backup can't get a checked second copy any more," and not one photo is copied.
- **How likely:** everyday for the delete. Plausible for the edit with JPEG, DNG or TIFF shooters.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/second-copy/verify/a9.sh`. The edit half is already a written decision (v29); the delete half is not on record.
- **Fix (theirs to decide):** Copy and check everything that can be, then call the copy made "of the N photos still on your drive as backed up," naming what was deleted or changed.
- *Found by second-copy A9. Code: second_copy.py:160-163, 1383-1402, 1571-1580, 1706-1729.*

### T2. A photo or clip protected (locked) in the camera makes a copy that is locked too, and the backup can then never be sorted.

- **How:** Any card with one photo marked Protect in the camera. On a Mac that mark arrives as "Locked," and the backup copies the lock onto its copy along with the file's times.
- **They end up with:** The copy and check pass and the report says safe to format (true). Then sorting stops with a Python error at the first locked photo, on every try: a few photos in the shoot folder, the rest still in the card's folders. A locked sideways clip stops the clip-turning step the same way. The locked copies cannot be renamed or deleted until unlocked by hand. The same root jams the library: a locked photo ticked for a single post leaves a locked half-copy behind and fails for good, taking the unlocked photos ticked after it with it.
- **How likely:** plausible, and every time for a photographer who uses Protect to mark keepers. Four inspectors hit it. Rated the most likely stuck state to be met in beta. Worth a real-card check first.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/copy-core/verify/a5_repro.sh`, `reference-private/drive-safety-repros-2026-12-22/gap-fat32-names-and-file-times/verify/f1_repro.sh`, `reference-private/drive-safety-repros-2026-12-22/changes-bytes/verify/c2.py`, `reference-private/drive-safety-repros-2026-12-22/library-links/verify/L2/run_backup.py`, `reference-private/drive-safety-repros-2026-12-22/library-links/verify/L1_locked.py`. The Protect mark was set by hand in a small card image (FAT32 and exFAT), not by a real camera.
- **Fix:** Copy only the file's times, never its lock or hidden marks. Have the sorter say a locked file in plain words, and unlock the Assistant's own copies. Say on the report how many photos were locked in the camera.
- *Found by copy-core A5, changes-bytes C2, library-links L1 and L2, fat32 F1. Code: backup.py:69-70; sort.py:479-494; clips.py:771, 862-866; night.py:890-892; posts.py:666, 679-687; new_kit_box.py:1053, 1111-1121; this_computer.py:271-272.*

### T3. Raw and video files of kinds the Assistant does not list are copied, called "not photos," and put in the hidden records folder.

- **How:** The card holds Hasselblad .3FR, Phase One .IIQ, Sigma .X3F, Canon or Sony HEIF photos named .HIF, AVCHD .MTS or .MXF video, voice memos, and others.
- **They end up with:** All copied and checked, and the report says safe to format. The shoot folder holds only the kinds on the list. The rest sit in a hidden folder Finder does not show. The report does say so, in words that call raw photos "files that aren't a photo or a video clip," and no button opens that folder. A card of only such files is never sorted at all.
- **How likely:** plausible: every card for those shooters, never for common Canon, Sony, Nikon or Fuji formats.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/copy-core/verify/a9_repro.sh`, `reference-private/drive-safety-repros-2026-12-22/sort-settle/verify/s6_unlisted_kinds.py`.
- **Fix:** Keep anything from the card where they can see it, widen the list, and date an unknown file by the file's own time so it joins its shoot.
- **On record:** close to hole 14 in the 100 holes (photos with no date are hidden). Whole file kinds are new.
- *Found by copy-core A9, sort-settle S6. Code: index.py:25-26, 49; sort.py:286-288, 513-519, 552-553; settle.py:247.*

### T4. A backup started from the home page is stopped by its own watchdog while one very large file is read back, and Try again stops at the same file every time.

- **How:** The card holds one file whose read-back takes over 5 minutes: roughly a 30 to 45 GB video clip onto an ordinary USB hard drive. The watchdog counts only printed lines and files still being written, and a read-back is neither.
- **They end up with:** "Your memory card or your drive has stopped answering, so I stopped the backup," which is not true. Try again reads the file twice in silence and is stopped again. The chat's "backup now" has no watchdog and finishes it, but nothing says so.
- **How likely:** never for stills. Plausible for anyone who records long takes (a 40-minute ceremony in 4K).
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/backup-job/verify/a7.py`, `reference-private/drive-safety-repros-2026-12-22/two-at-once/verify/a1_watchdog.py`. Shown with the timings scaled down, not with a real 30 GB file.
- **Fix:** Let reading count as progress. Say on the page that the chat's "backup now" will finish it.
- *Found by backup-job A7, two-at-once A1. Code: backup_job.py:62-65, 581-598, 684-702, 797-812; backup.py:56-71, 197-230.*

### T5. Any drive or folder with a DCIM folder at its top is treated as a memory card everywhere.

- **How:** They once dragged a card's DCIM folder onto the top of their photo drive (a common habit), or into Pictures.
- **They end up with:** Their photo drive is never offered: "I don't see an external drive," and naming it gets "That is a memory card." The same drive is listed as a card that is in, and can show in the Back up a card box as *the* card. Nothing explains why.
- **How likely:** plausible.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/computer-layer/verify/c3/repro_c3.py`.
- **Fix:** Call something a card only when it is removable or small, or has camera folders and little else. For a big drive with a stray DCIM folder, ask, and let a yes stick.
- *Found by computer-layer C3. Code: studio_file.py:201-203, 255-285, 343; this_computer.py:715-724; backup_popup.py:344-355.*

### T6. When the photo drive comes back under another name, every earlier backup reads as missing, and the same card is copied again in full.

- **How:** The drive is renamed in Finder, or the Mac mounts it as "Big Kahuna 1" after it was pulled without ejecting, or a PC gives it another letter. They pick the drive again.
- **They end up with:** Every earlier shoot shows as "isn't where it used to be" though it is right there: no Open folder, no Rename, no report; Make posts says "I can't find the backup." Queue rows with due dates can never be opened. On a later day the same unformatted card is copied again in full beside the first copy. A scan adds old shoots a second time. Nothing lets them say "the drive is here now."
- **How likely:** plausible for the dead rows; the full second copy is rarer.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/gap-paths-that-stop-being-true/verify/p3_drive_back_under_another_path.py`.
- **Fix:** Record each backup as (the drive's own ID, the path on that drive), as pointing post kits already do, and find the drive among those plugged in.
- **On record:** relatives of holes 4, 20 and 99; the whole drive changing its path is new.
- *Found by paths P3. Code: cards.py:117-127, 144-146; edit_queue.py:459-460, 495-497, 541-552; home_base.py:341-352; join_shoots.py:540-543.*

### T7. A second copy is known only by its drive's path: under a new name it can never be finished or brought in line, and another drive of the same name gets its folders renamed.

- **How:** (a) A second copy stops part way and its drive comes back as "LaCie 1." (b) A finished copy's drive is renamed, then a shoot is renamed. (c) Two drives share a name (a rotated clone), and a shoot is renamed.
- **They end up with:** (a) "Press Make a second copy to carry on," and pressing is refused every time: "LaCie 1 already has a folder called... that isn't part of this second copy." The folder is its own. (b) "Plug LaCie in and it will catch up" for good, with the drive plugged in. (c) A folder on the other drive, which the Assistant never made, is renamed, while the real copy is left behind and the report says all is in line.
- **How likely:** plausible for (a) and (b); rare for (c).
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/gap-paths-that-stop-being-true/verify/p4_second_copy_drive_renamed.py`, `reference-private/drive-safety-repros-2026-12-22/second-copy/verify/a8.sh`.
- **Fix:** Keep the second drive's own ID in the record and find it by that. Before renaming a whole folder, require that the copy's recorded files are in it.
- *Found by paths P4, second-copy A8. Code: second_copy.py:819-900, 1097, 1151-1159, 1218-1219, 1304-1308, 1351-1361, 1480-1486.*

### T8. On a Mac the saved photo drive is only a path, so when that path names another drive today, the backup goes there without a word.

- **How:** Two drives with the same factory name (Extreme SSD, My Passport, Untitled). Only the second is plugged in, or both in the other order.
- **They end up with:** The card is copied, checked, sorted and called safe on the other drive, with nothing saying it is a different drive. Over time shoots are split across two drives. In one run the "other drive" was the second-copy drive.
- **How likely:** rare (computer-layer rated a matched pair of drives plausible).
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/gap-paths-that-stop-being-true/verify/p2_path_names_another_drive.py`, `reference-private/drive-safety-repros-2026-12-22/computer-layer/verify/c5/repro_c5.sh`.
- **Fix:** Keep the drive's own ID on a Mac too (the code already reads it for post kits) and check it before any copy.
- *Found by paths P2, computer-layer C5. Code: studio_file.py:404-423, 456; night.py:264-275, 596, 742-744; backup_popup.py:1174-1178; this_computer.py:603-604.*

### T9. Try again does not always carry on the stopped backup: with another card in the reader it quietly starts a new one and leaves the half-copy behind.

- **How:** Card 1's backup stops part way. Card 1 comes out, card 2 goes in (same name, same path). They press Try again. Or: same card, but the stop cut the list of files short.
- **They end up with:** Card 2 is backed up as "tuesday card 2" and the home card turns to Done. The message that card 1's backup stopped is gone, and its half-copy folder sits on the drive listed nowhere. Nothing says card 1 still needs backing up.
- **How likely:** plausible for the card swap.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/backup-job/verify/a8.py`.
- **Fix:** On Try again, check the card in the reader is the stopped job's card first, and say so when it is not.
- **On record:** hole 3 describes it for "another day"; this is the same day, from Try again itself.
- *Found by backup-job A8. Code: backup_job.py:516-520, 858-867; backup_popup.py:1084-1120; night.py:361-384.*

### T10. Picking the same export folder again from the chat skips every photo whose name was copied before, and pours the rest into the first shoot's kit.

- **How:** One export folder reused for every client (Export-1.jpg, Export-2.jpg...), or a shoot exported again over the same names. The chat's whole-folder command is run on it.
- **They end up with:** "This folder made... before: going back to it." Same-named photos are neither copied nor compared; new names join the first client's kit. Two clients in one kit, and nothing says the new photos were left out.
- **How likely:** plausible, but only from the chat's whole-folder command; the page's box points instead.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/kit-copies/verify/a3_same_folder.py`.
- **Fix:** Before skipping, compare the file with what was copied. If they differ, ask: a new shoot, or new edits?
- *Found by kit-copies A3. Code: new_shoot.py:399-412, 538-562.*

### T11. Find my photos says "Found" for files that only share a name, and after Use the new versions the kit is stuck on the wrong photos.

- **How:** A pointing kit's photos have moved. They press Find my photos and pick a folder holding other photos under the same camera names (another client's exports), then press Use the new versions as the line tells them to.
- **They end up with:** "Found all 3 photos... saved again since you added them." After the press, photos 1 to 3 of the Smith kit are the Jones photos in every reel and design. Picking the right folder afterwards: "Everything is already found." No undo.
- **How likely:** plausible.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/kit-points/verify/kp1.py`.
- **Fix:** Never count a name-only match as found. Show old and new pictures side by side and ask. Add a way back.
- *Found by kit-points KP1. Code: kit_points.py:1491-1510, 1598-1623, 1650-1654, 1712-1726.*

### T12. A post kit, or the library, can point straight at photos on a memory card.

- **How:** They choose photos on the card in + New post kit, + Add to my library, or Find my photos.
- **They end up with:** The kit is made with no warning. Nothing is written to the card. After the card is formatted the full-size files are gone. With the reformatted card in, the kit says "Plug it in" while it is plugged in, or offers the new shoot's photos as "saved again."
- **How likely:** plausible for a JPEG shooter in a hurry.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/kit-points/verify/kp4.py`, `reference-private/drive-safety-repros-2026-12-22/library-links/verify/L6_card.py`.
- **Fix:** When a chosen file is on a card, stop and offer to back the card up first.
- **On record:** hole 32. What happens after a format, and the library and Find my photos roads, are new.
- *Found by kit-points KP4, library-links L6. Code: kit_points.py:989-1003, 1575-1590; new_kit_box.py:501-540; vault_points.py:616-631, 643-786.*

### T13. File names Rename, and a join, carry Lightroom-style sidecars but leave every other editing program's sidecars behind under the old names.

- **How:** They edit in DxO, darktable, RawTherapee, Capture One or similar, then press File names Rename on a shoot they have started editing.
- **They end up with:** Photos become Garcia_0002.JPG while the edit files stay as IMG_4472.JPG.dop. Their editor shows the photos as unedited until each sidecar is renamed by hand, and no button gives the camera names back. A join refuses and tells them to "move them out," which separates edits from photos the same way.
- **How likely:** plausible to rare. Photos keep camera names by default, so most never rename files.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/rename/verify/r7.py`, `reference-private/drive-safety-repros-2026-12-22/join-report/verify/a10.py`. Only the naming patterns were used, not the real programs.
- **Fix:** Carry along every file whose name starts with the photo's name, or refuse with a plain line. Offer "give these files their camera names back."
- *Found by rename R7, join-report A10. Code: rename_shoot.py:47-49, 254-311; join_shoots.py:87-88, 342-348, 370-377.*

### T14. Bringing a talking video or a song in from another drive leaves a hidden half-copy when it fails, and checks the copy by size only.

- **How:** Choose video on the talking reel page with the video on the Mac and Your Content on the photo drive. The drive fills, is pulled, or the app closes (or restarts for an update) during the copy.
- **They end up with:** A hidden ".part" file, possibly gigabytes, stays in the shoot's folder. Finder does not show it and nothing clears it; on a full drive it keeps the drive full. A finished copy is compared by length only. For a song the page says "nothing was copied" when it was. On the same drive the file is linked, not copied (see N27).
- **How likely:** plausible; the cross-drive case is everyday.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/gap-reel-media-files/verify/m5_repro.py`, `reference-private/drive-safety-repros-2026-12-22/library-links/verify/L7_size_only.py`, `reference-private/drive-safety-repros-2026-12-22/every-delete/verify/a5_link_or_copy.py`, `reference-private/drive-safety-repros-2026-12-22/gap-update-mid-flight-and-old-records/verify/a8_restart_mid_copy.py`.
- **Fix:** Use the checked-copy helper the post kits use, remove the part file on any failure, and say "copied" when it was.
- *Found by reel-media M5, library-links L7, every-delete A5, update-mid-flight A8. Code: talking_page.py:760-779; reel_page.py:1001, 2588-2606, 2638-2653.*

### T15. A folder with an accented name, backed up from the Mac's own disk to a drive that is not APFS, copies fine and then can never be sorted.

- **How:** "Back up a folder instead" on a folder such as "Séance Zoë," onto a Mac OS Extended drive (Big Kahuna is one), exFAT or FAT32.
- **They end up with:** "All files safely backed up and verified," then on every run "...has no verified record... Nothing sorted." The drive spells the accent differently from the backup's list.
- **How likely:** rare for English names. The skeptic corrected the trigger: a name typed in Finder works; it needs a name that came from a zip, a sync service, a PC or a phone. Cards are never affected.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/copy-core/verify/a8_repro.sh`, `reference-private/drive-safety-repros-2026-12-22/gap-fat32-names-and-file-times/verify/f4_repro.sh`.
- **Fix:** Compare names in one spelling wherever a folder listing meets a record.
- *Found by copy-core A8, fat32 F4. Code: index.py:48-52; backup.py:186-189; sort.py:278-281.*

### T16. With the Assistant's home lost, the next backup goes somewhere else, a second "The Assistant" folder is made unasked, and their post kits, library and past backups are listed nowhere.

- **How:** A new or wiped Mac set up clean, so `~/.studio` is gone.
- **They end up with:** It greets them as brand new. Your backups is empty. The next backup goes "right on the drive" instead of the folder they picked. A new post kit makes a second The Assistant folder (in Pictures, if that comes first). Everything they built is still on the drive, unseen. A hand way back exists with three commands, but no instruction tells the Assistant to use it.
- **How likely:** rare for one photographer, plausible across all of them over time.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/gap-assistant-home-full-disk-and-cleanups/verify/v_h2.py` (the way back: `v_h2b.py` beside it).
- **Fix:** With no Studio File, look on plugged-in drives for an existing Assistant folder and backup records, and offer to use them. Never make a second Assistant folder on a drive that has one.
- *Found by assistant-home H2. Code: studio_file.py:121-133, 683-768; new_shoot.py:183-226; posts.py:117-133; edit_queue.py:720-744; home_base.py:439-520.*

### T17. Several stops leave the Assistant with a shell, a log of every move, and no instruction.

- **How:** A script ends in a Python error; a settle says "both or neither exist"; a same-named folder is already there; they ask to take a joined shoot apart, or want an edited slide back.
- **They end up with:** The same stop on every run. The instructions say only "run it again," "offer to sort it out," or "you can fetch it back for them," with no command. The Assistant is the one holding a shell, so a hand move or delete on the photo drive is the likely next step. The only guard is rule 2 in words.
- **How likely:** each alone is rare; together, plausible over a beta.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/gap-what-people-are-told-to-do/verify/w7.py` (one stuck state made to happen; the rest by reading the instructions).
- **Fix:** One short section in the core: "a Python error, or the same stop twice: say its last line, stop, send it to Horizon Found; never repair files or records yourself." Give each named stop a command or a plain "this needs us."
- *Found by told-to-do W7. Code: settle.py:262-264, 353-377; night.py:1004-1006; parts/backup.md:47, 53, 60, 62; parts/after-the-report.md:108; parts/where-things-live.md:29; parts/carousel-picker.md:26.*

### T18. One photo deleted while a join is half done jams that backup for good.

- **How:** A join is cut off after some moves. Before it is run again they delete one photo that had not moved yet (ordinary culling).
- **They end up with:** Every later rename, join or naming job first tries to finish the join and stops with "missing: ... Run this again to finish it." It never finishes. Most photos sit in a folder called "<name> (joining)," and a second copy is refused.
- **How likely:** plausible on a PC (a join stops exactly when Lightroom has a photo open); rare on a Mac.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/join-report/verify/a5.py`.
- **Fix:** Treat a missing source as culled and carry on, as the rename's finishing pass already does.
- *Found by join-report A5. Code: join_shoots.py:581-589, 683-685, 705-706, 836; rename_shoot.py:1082-1084.*

### T19. The backup's own records are saved in place, so a stop at the wrong instant leaves one empty, and every later step stops on it.

This is one root seen in three places by ten inspectors' findings.

- **(a) The list of files, during the copy.** It is rewritten after every single file, thousands of times a backup. Killed at random on a pretend card of tiny files, it was left empty about once in 55 to 75 tries. Then: from the chat the same card is quietly copied again in full as "tuesday card 2," and the first copy is left behind unsorted; with a name given, "I can't read its records. Give this card its own name" on every run.
- **(b) The settle's log and the list of files, while shoots are put away.** Every later "backup now" ends in a Python error. The shoot folders may already have moved while the records have not.
- **(c) The rename log and the backup's index, during a rename.** On a full drive the rename log, holding every rename ever made on that backup, went from 3,385 bytes to nothing. Every later rename, join and second copy of that backup then fails with a Python error, and the naming page says "Nothing is lost. Press Save the names to try again" for ever.
- **How likely:** rare. A force-quit, power cut, pulled or full drive at the instant of a save. With real photos the window during the copy is smaller than in the tiny-file test. (c) needs the photo drive within a few KB to a few MB of full.
- **Proof:** (a) `reference-private/drive-safety-repros-2026-12-22/copy-core/verify/a10_repro.sh`, `reference-private/drive-safety-repros-2026-12-22/every-delete/verify/a2_half_saved_records.py`, `reference-private/drive-safety-repros-2026-12-22/interrupted/verify/v5_copy_cut_in_manifest_write.py`. (b) `reference-private/drive-safety-repros-2026-12-22/sort-settle/verify/s4_records_written_in_place.py`, `reference-private/drive-safety-repros-2026-12-22/interrupted/verify/v3_settle_cut_in_record_write.py`, `reference-private/drive-safety-repros-2026-12-22/two-at-once/verify/a6b_manifest_cut.py`. (c) `reference-private/drive-safety-repros-2026-12-22/rename/verify/r1.py`, `reference-private/drive-safety-repros-2026-12-22/join-report/verify/a3.py`, `reference-private/drive-safety-repros-2026-12-22/interrupted/verify/v4_rename_cut_in_record_write.py`, `reference-private/drive-safety-repros-2026-12-22/gap-update-mid-flight-and-old-records/verify/a5_rename_log_cut_short.py`. In most, the stop was forced at that instant or the file emptied by hand.
- **Fix:** Save every one of these through the whole-or-nothing writer the sorter already has (scratch name, then swap), keep the version before, and have each reader fall back to it and say plain words instead of crashing.
- *Found by copy-core A10, every-delete A2, interrupted I3, I4, I5, sort-settle S4, two-at-once A6 (second half), rename R1, join-report A3, update-mid-flight A5. Code: backup.py:505, 540, 558; night.py:359-383, 794; settle.py:147-158, 237-245, 296, 334, 348, 364, 370; rename_shoot.py:362, 371, 405, 434, 818-834, 913; sort.py:142, 463, 491-495; index.py:94; groups.py:119; join_shoots.py:839.*

### T20. The Studio File is saved in place, and one that can't be read is treated as "no Studio File," so one bad save forgets the drive, the naming and where the post kits live.

Seven inspectors found this from seven sides.

- **How:** The Mac's own disk is full, or a save is cut off, or (shown without any power cut) another of the Assistant's programs reads the file in the instant it is empty during a save. Then anything saves: a setting, Start in the box, Make posts, the naming or next-drive option on a report.
- **They end up with:** The file is rewritten holding only the one thing just saved. The photo drive, the folder on it, their naming, where the Assistant folder is, their export folder and their notes are gone, with no earlier copy. The next backup behaves like a first backup and may pick a different place. Make posts quietly makes a second The Assistant folder in Pictures, and every existing post kit stops showing. While the file is unreadable, a sort or rename quietly drops their folder pattern ("Shoot 1_06-04-26" becomes "Shoot 1"). The page says "Saved."
- **How likely:** rare. Needs the file left empty or cut short first. No photo is touched.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/computer-layer/verify/c1/repro_c1.py`, `reference-private/drive-safety-repros-2026-12-22/backup-job/verify/a9.py`, `reference-private/drive-safety-repros-2026-12-22/bring-older/verify/b1_studio_file.py` (the read-while-saving race: `b1_race.py` beside it), `reference-private/drive-safety-repros-2026-12-22/every-delete/verify/a3_studio_file_ledger.py`, `reference-private/drive-safety-repros-2026-12-22/gap-paths-that-stop-being-true/verify/p5_studio_file_cut_short.py`, `reference-private/drive-safety-repros-2026-12-22/gap-update-mid-flight-and-old-records/verify/a2_studio_file_cut_short.py`, `reference-private/drive-safety-repros-2026-12-22/gap-assistant-home-full-disk-and-cleanups/verify/v_h5.py`, `reference-private/drive-safety-repros-2026-12-22/sort-settle/verify/s7_studio_file_unreadable.py`, `reference-private/drive-safety-repros-2026-12-22/rename/verify/r8.py`, `reference-private/drive-safety-repros-2026-12-22/join-report/verify/a8.py`.
- **Fix:** Save through a scratch file and a swap, keep the version before, and make reading tell "not there" from "there but unreadable." On unreadable: use the version before, and refuse to save over it or to make a new Assistant folder.
- *Found by computer-layer C1, backup-job A9, bring-older B1, every-delete A3, paths P5, update-mid-flight A2, assistant-home H5, and as notes sort-settle S7, rename R8, join-report A8. Code: studio_file.py:123-146, 571-608, 808-809; backup_job.py:206-221; posts.py:117-133, 212-222; new_shoot.py:185-226; find_exports.py:269-273; edit_queue.py:646-666; report_options.py:211-217; sort.py:236-249; rename_shoot.py:201-205.*

### T21. If the Assistant forgets which cards it has backed up, a card that was never formatted is copied again in full beside the first copy.

- **How:** The card list is saved in place like the Studio File, read as empty when it can't be read, and then saved back that way. Or the Assistant's home is lost or put back from an older copy. An already backed-up card goes in again on another day.
- **They end up with:** The whole card is copied again into new shoot folders beside the old ones: another 126 GB for a full card. Eject my card refuses the card as not backed up. Never a false "safe." On the same day it is caught, because the folder name still matches.
- **How likely:** needs bad luck twice.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/gap-assistant-home-full-disk-and-cleanups/verify/v_h1.py`, `reference-private/drive-safety-repros-2026-12-22/backup-job/verify/a10.py`, `reference-private/drive-safety-repros-2026-12-22/sort-settle/verify/s5_ledger_emptied.py`.
- **Fix:** Before copying a card the list does not know, compare it with the finished backups on the drive. Save the list whole, keep the version before, and set a damaged one aside instead of saving over it.
- *Found by assistant-home H1 and H5, backup-job A10, sort-settle S5, every-delete A3. Code: cards.py:91-103, 106-127, 137-148; night.py:329-386, 588-624; settle.py:299-310.*

### T22. When the Mac's own disk is full, a backup copies and checks the whole card, then stops with a Python error every time, and nothing says the disk is full.

- **How:** The startup disk has no room; the photo drive has plenty. "backup now," or Start in the box.
- **They end up with:** Every file copied and verified, then a raw error before sorting. Photos sit unsorted in a dated card folder with no report. Trying again on a later day copies the whole card again and dies again; in the run, two stranded full copies were left before room was made. From the box: "The backup couldn't start. Try again in a moment," for ever. A second copy, a new post kit, a queue add all die the same way.
- **How likely:** rare (macOS warns loudly well before zero).
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/gap-assistant-home-full-disk-and-cleanups/verify/v_h3.py`.
- **Fix:** One check at the start of every command: is there room on the Mac's own disk? If not: "Your Mac's own disk is full. Free some space and say go."
- *Found by assistant-home H3. Code: night.py:831-837; cards.py:101-103; backup_lock.py:66-80; backup_job.py:449-553; second_copy.py:300-316.*

### T23. A backup can say Done while its shoots were never put on Your backups, and later tries never add them.

- **How:** The Assistant's home can't be written for a moment at the backup's last step, the one that lists the new shoots.
- **They end up with:** Photos copied, checked, sorted, put away; the chat says Done. The shoots are missing from Your backups, so the report, the folder button and Make posts can't be found for them. The card in again says "already safe" and still does not list them. Only a hand-run scan adds them.
- **How likely:** needs bad luck twice.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/gap-assistant-home-full-disk-and-cleanups/verify/v_h4.py`.
- **Fix:** Check that step's result and say so; re-run it in the "already safe" branch.
- *Found by assistant-home H4. Code: night.py:598-610, 1010; edit_queue.py:486; home_base.py:439-520.*

### T24. A settle that gets cut off can never finish once anything in the shoot folders has changed.

- **How:** The last step of a backup (moving shoot folders up) is cut off after its plan is written. Before it is run again one reject is deleted, an editor rewrites a sidecar, or Finder rewrites its own hidden `.DS_Store` file in a shoot folder.
- **They end up with:** Every later run ends "not where it should be after the move" or "not the same file after the move." The backup is never marked put away and the card is never "already safe." This state also sets up D19.
- **How likely:** rare on a Mac (the step takes a second or two); plausible on a PC, where it stops by design when a folder is held open.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/sort-settle/verify/s1_settle_cut_off_then_changed.py` (Finder's file: `s1b_ds_store.py` beside it).
- **Fix:** When finishing, check only what the settle itself did; a file they have since deleted or saved again is named on the report, not a reason to refuse for good.
- *Found by sort-settle S1. Code: settle.py:194, 208-210, 268-299, 333-335; night.py:681-683, 1004-1006.*

### T25. After one "both or neither exist" stop, a cut-off settle keeps saying STOP for ever, even on the run where it does move the folder.

- **How:** Three roads to the same stuck state. A settle is cut off and a same-named folder is in the way for one try. Or it is tried once while the drive is under another path. Or a rename lands between the settle's check and its moves (the two share no lock).
- **They end up with:** Later runs really do move the shoot folder, then print the old STOP and fail. The old problem lines are saved in the log and never cleared. Records stay behind saying the photos are in the day folder, so the folder buttons and renaming look in the wrong place.
- **How likely:** needs bad luck twice on a Mac; more likely on a PC (untested).
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/sort-settle/verify/s2_stop_sticks.py`, `reference-private/drive-safety-repros-2026-12-22/gap-paths-that-stop-being-true/verify/p6_settle_cut_then_wrong_path.py`, `reference-private/drive-safety-repros-2026-12-22/two-at-once/verify/a2_settle_vs_rename.py` (the order was forced with pauses).
- **Fix:** Start each run with an empty problem list. Work out places from where the log is found today. Have the settle hold the same lock a rename takes.
- *Found by sort-settle S2, paths P6, two-at-once A2. Code: settle.py:142-160, 208-210, 231-250, 296, 333-370; rename_shoot.py:1047-1073.*

### T26. A sort that was cut off can never be finished once the folder naming has changed.

- **How:** A backup stops while sorting. Before the retry the naming changes: Change in the box, the naming option on a report, or an update's own one-time naming switch.
- **They end up with:** Every try: "STOP, nothing moved: missing: ..." Half the photos in the old-named folder, half in the card's folders. Putting the naming back finishes it, except for a sort cut off before version 9, which nothing in the product can finish.
- **How likely:** needs bad luck twice. The update road only bites Dustin's and Nicole's drives today.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/gap-update-mid-flight-and-old-records/verify/a1_sort_cutoff_naming_change.py`.
- **Fix:** Finish a cut-off sort from the folder names in its own log.
- *Found by update-mid-flight A1. Code: sort.py:199-216, 236-249, 294-304; night.py:931-940.*

### T27. With shoot-named photos, a RAW and its JPEG that share one sidecar crash the sort after it has started moving files.

- **How:** They chose shoot names for photos (chat only). What is backed up holds RAW+JPEG pairs with one `.xmp` each.
- **They end up with:** A Python error after three moves, then "STOP, nothing moved: missing: ...xmp" on every run.
- **How likely:** rare (camera names are the default).
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/sort-settle/verify/s3_shared_sidecar_shoot_names.py`.
- **Fix:** Plan a sidecar once whichever naming is in use.
- *Found by sort-settle S3. Code: sort.py:268-285, 297-304, 473.*

### T28. A healthy file whose "archive" mark is off stops the copy at that file on every run.

- **How:** A file on a FAT32 or exFAT card or drive has its archive mark cleared (Windows backup tools do this on purpose).
- **They end up with:** The file is copied whole and correct, then "would not copy" and stop. Later files are never copied. Same on every run. For finished photos the words blame the Mac's privacy settings, the wrong trail.
- **How likely:** rare. No camera is known to leave the mark off.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/copy-core/verify/a6_repro.sh`, `reference-private/drive-safety-repros-2026-12-22/gap-fat32-names-and-file-times/verify/f2_repro.sh`.
- **Fix:** Same as T2 (copy times only). Never let a failure to set a mark count as a failed copy.
- *Found by copy-core A6, fat32 F2. Code: backup.py:69-71, 151-162, 215-220; posts.py:584-592, 679.*

### T29. After a bad file stops the copy, removing that file from the card makes the copy say all safe while the sort refuses for good.

- **How:** One file fails to copy. They delete it from the card and try again.
- **They end up with:** "All 5 files safely backed up and verified" (true of the five left), then "the backup is not fully verified (1 files unchecked)... Nothing sorted" on every run.
- **How likely:** rare.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/copy-core/verify/a7_repro.sh`.
- **Fix:** Set aside records for files no longer on the card, so the copy and the sorter look at the same files.
- *Found by copy-core A7. Code: backup.py:188, 215-220; sort.py:226-231; night.py:795.*

### T30. A backup that meets a changed copy says "check it by hand" for ever, and nothing says what that means.

- **How:** A backup stops part way. Before the rerun, a photo already copied changes size (opened and saved, or written into by an app).
- **They end up with:** Every run: "...already exists at the destination and is different. Not overwritten; check it by hand." The only ways out are a hand delete on the photo drive (which rule 2 forbids the Assistant) or a full re-copy under another name. No instruction covers the line.
- **How likely:** rare.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/gap-what-people-are-told-to-do/verify/w5.sh`.
- **Fix:** A command that sets the differing file aside, copies the card's file afresh, and says so.
- *Found by told-to-do W5. Code: backup.py:201-214; report_page.py:1343-1345; parts/backup.md:47, 62.*

### T31. If a folder with the backup's name already exists and holds their own photos, the card is copied into it and can never be sorted.

- **How:** They already have "2026-12-22 Smith Wedding" and name a chat backup "Smith Wedding" the same day.
- **They end up with:** The card's folders land inside theirs, and the sort stops on their photos every run. Their photos are unchanged.
- **How likely:** needs bad luck twice.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/copy-core/verify/a11_repro.sh`.
- **Fix:** Never start a backup inside a folder that already holds files; take the next free name.
- *Found by copy-core A11. Code: night.py:347-350; index.py:48-52; sort.py:278-281.*

### T32. A video clip over 4 GB can never be backed up or second-copied to a FAT32 drive, and the words never say the drive is the reason.

- **How:** A FAT32 photo drive or second drive, and one clip of 4 GB or more.
- **They end up with:** "would not copy (File too large)" and the files after it never copied; 4 GB written again on every try. The second copy says "stopped answering part way... Is it still plugged in?"
- **How likely:** rare.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/gap-fat32-names-and-file-times/verify/f5_repro.sh` (the error was forced on a small file; no real 4 GB clip).
- **Fix:** Compare the biggest file with what the drive can hold before copying, and say so.
- *Found by fat32 F5. Code: backup.py:56-71, 215-220, 508-526; second_copy.py:148, 1653-1667.*

### T33. While a chat backup waits for the Assistant's look, a backup started from the home page on the same card takes it over.

- **How:** "backup now" in the chat; in the minute the Assistant reads the contact sheet, they press Back up a card and Start.
- **They end up with:** Usual timing: the page sorts everything as "Shoot 1," the Assistant's names are dropped, and a stray folder appears. Unlucky timing: every run after that ends in a Python error until a record is fixed by hand.
- **How likely:** the mild result plausible, the stuck one rare.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/two-at-once/verify/a3_chat_gap.py`.
- **Fix:** Leave a "waiting for the look" note the home page reads.
- **On record:** hole 10 has the same blind spot, not this takeover.
- *Found by two-at-once A3. Code: night.py:562, 869-872, 896-897, 919-923; backup_lock.py:197-226.*

### T34. A backup of an already backed-up card, started while a join is moving that backup's photos, copies the whole card again.

- **How:** "backup now" with a card that is already safe, during the seconds a join is under way, or after a join was cut off.
- **They end up with:** "1 of its 8 files is no longer where the backup put them... Copying the card again." A wasted full copy. (A rename in flight is handled correctly.)
- **How likely:** needs bad luck twice.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/two-at-once/verify/a6a_join_vs_backup.py`.
- **Fix:** Have the "are the photos still there" check read the join's log, or wait for a join to end.
- *Found by two-at-once A6 (first half). Code: second_copy.py:412-416, 519-535; night.py:312-321, 650-656.*

### T35. When a cut-off rename is finished later, any folder that happens to carry the new name is taken for the shoot's own.

- **How:** A folder rename stops before the folder moves. Then another folder gets that name: made by hand, or card 2's half of the same wedding.
- **They end up with:** The next rename "finishes" the old one without moving anything. The shoot's records now point at the other folder, and its photos are written off as "deleted or moved since the backup." The real photos sit untouched in the old folder, which no page knows. A later rename can then rename the *other* backup's folder and call it checked.
- **How likely:** needs bad luck twice; a two-card wedding on a PC is the believable case.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/rename/verify/r2.py`, `reference-private/drive-safety-repros-2026-12-22/join-report/verify/a2b.py`.
- **Fix:** Count the folder as moved only when the old one is gone and the new one holds this shoot's files. Never finish with every file marked gone.
- *Found by rename R2, join-report A2. Code: rename_shoot.py:203-228, 376-417, 939-950, 961-990, 1002-1021.*

### T36. A folder rename the drive refuses can never be dropped: every later rename and join of that backup retries it first and stops.

- **How:** One shoot's folder is locked, or a network drive says no.
- **They end up with:** "The rename stopped part way on something unexpected," then the same for any other shoot of that backup. The Assistant has no command to give the rename up.
- **How likely:** rare.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/rename/verify/r5.py`.
- **Fix:** Record a rename that failed before anything moved as refused, not unfinished.
- *Found by rename R5. Code: rename_shoot.py:383-404, 856-867, 940-960, 1082; join_shoots.py:71, 846, 898.*

### T37. If the join log cannot be read, a half-done join is forgotten and its photos are called deleted.

- **How:** A join is cut off and its log comes back damaged (the damage was made by hand). A new join is run under another name.
- **They end up with:** "No join is waiting to be finished." The new join ends "Joined," leaves the already-moved photos in the "(joining)" folder known to no record, and replaces the log.
- **How likely:** needs bad luck twice (really three things).
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/join-report/verify/a4.py`.
- **Fix:** When the log exists and can't be read, stop loudly and keep it; refuse a new join while a "(joining)" folder is there.
- *Found by join-report A4. Code: join_shoots.py:110-129, 281-288, 802-808, 827-856, 923-925.*

### T38. If the second copy's own record cannot be read, the copy disowns its folders and can never be carried on.

- **How:** The record on the photo drive is left empty (emptied by hand in the test).
- **They end up with:** Part-way copy: "already has a folder called... that isn't part of this second copy," every time. Finished copy: it stops following renames without a word, and the report still says made.
- **How likely:** rare.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/second-copy/verify/a6.sh`.
- **Fix:** Tell "not there" from "unreadable," keep the version before, and fall back to the second drive's own copy of the record.
- *Found by second-copy A6. Code: second_copy.py:210-235, 1045-1053, 1090-1096, 1296, 1351-1361, 1480-1489.*

### T39. If the second drive drops out while the copy is taking new names, the copy's list of its own folders is emptied.

- **How:** A shoot's files are renamed; the second drive is unplugged during the seconds the copy follows.
- **They end up with:** With the drive back: "a folder called... is already there that isn't part of the copy," for good. The second drive is left with a mix of old and new photo names.
- **How likely:** rare.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/second-copy/verify/a7b.sh`.
- **Fix:** Only drop a folder from the list when the drive was listed successfully and the folder is truly absent.
- *Found by second-copy A7. Code: second_copy.py:567-579, 896-898, 993-994, 1022-1023, 1351-1361.*

### T40. When a clip fails its proof during turning, it has already been changed, nothing records that, and an undo then hides it.

- **How:** A sideways clip's copy no longer matches the backup's record when the turning step reaches it.
- **They end up with:** "PROBLEM," correctly, but the clip's orientation note is already changed and stays changed. Every run stops at this step. Running the undo then marks the step finished, and the backup carries on with that clip not matching its record while the report still reads "checked byte for byte."
- **How likely:** needs bad luck twice.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/changes-bytes/verify/c3.py` (also `c3b.py` beside it).
- **Fix:** Same as D11: prove before writing. Never mark the step done while any clip is half way.
- *Found by changes-bytes C3. Code: clips.py:796-798, 816-819, 836-866; night.py:890-892.*

### T41. After a clip is turned, the "is this the same card?" check says it is a different card.

- **How:** A card of mostly video, backed up with "copy it again" or as a `--sample` test.
- **They end up with:** With a name: "already holds a backup made from a different memory card," which is untrue. With no name: the whole card copied again into a new folder each run.
- **How likely:** rare (but Dustin and Nicole do run sample backups).
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/changes-bytes/verify/c4.py`.
- **Fix:** Compare against the card's own fingerprint, which is kept beside the turned one.
- *Found by changes-bytes C4. Code: backup.py:310-316; clips.py:786; night.py:367, 660.*

### T42. If the clip-turning log cannot be read, it is taken as "no log" and written over, and the record of what was turned is gone.

- **How:** The log is damaged (by hand in the test) when the step or an undo runs.
- **They end up with:** A new log saying nothing was turned. The report stops saying which clips differ from the card, and undo does nothing.
- **How likely:** needs bad luck twice.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/changes-bytes/verify/c5.py`.
- **Fix:** Stop on an unreadable log; keep the version before; rebuild from the list of files, which still holds it.
- *Found by changes-bytes C5. Code: clips.py:561-589, 651, 706-709, 801, 816-819.*

### T43. A pointing kit whose record file is missing, or unreadable along with its earlier copy, is dead until repaired by hand.

- **How:** The record is gone or both copies are empty (set by hand; a pulled drive is the claimed road).
- **They end up with:** Every page: "This post kit's record of its photos isn't where it should be... Tell the Assistant." The Assistant has no instruction and no repair command. A good earlier copy beside a *missing* file is never used.
- **How likely:** rare.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/kit-points/verify/kp2.py`.
- **Fix:** Use the earlier copy when the main file is missing; rebuild from the photo list when both are bad.
- *Found by kit-points KP2. Code: kit_points.py:297-304, 359-361, 436-453, 464-477, 500-514.*

### T44. If the kit's own drive drops out for an instant as an Add starts, the kit's record starts again at photo 1.

- **How:** A window of milliseconds on a flaky drive.
- **They end up with:** New photos take numbers the first photos already have. The page's own cure ("pick the same photos again") makes it permanent.
- **How likely:** needs bad luck twice.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/kit-points/verify/kp3.py`.
- **Fix:** Look again just before saving; never give a lost photo a number in use.
- *Found by kit-points KP3. Code: kit_points.py:342-349, 436-440, 973-974, 1069-1082; kit.py:1016-1032.*

### T45. One photo that "did not match" in a drop-box sort can never be brought in, and every retry makes another full copy of the shoot.

- **How:** A dropped folder holds two photos whose names differ only in capitals in two subfolders (a camera JPEG beside a Lightroom export).
- **They end up with:** "...did not match the original after copying" (untrue). The kit is made missing that photo; sorting under another name copies the whole shoot again and stops the same way.
- **How likely:** rare; chat drop-box route only.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/kit-copies/verify/a1_twins.py`.
- **Fix:** Compare names the way the drive does, and bring a clashing photo in under a free name.
- *Found by kit-copies A1. Code: posts.py:559-564, 612-623, 660-661, 910-913, 945-948.*

### T46. A post kit's photos are numbered again from 1 when its numbered list can't be read, so every pick and design shows other photos.

- **How:** A copying kit's list is unreadable (by hand in the test). The chat runs the numbering command (Step 1 of every reel), or brings older reels over.
- **They end up with:** "Done," and numbers now mean other photos in reel picks, carousel and story designs. The pages themselves refuse to renumber; these two chat commands do not.
- **How likely:** needs bad luck twice.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/gap-reel-media-files/verify/m7_repro.py`, `reference-private/drive-safety-repros-2026-12-22/bring-older/verify/b2_renumber.py`.
- **Fix:** Refuse to number when a list is there and unreadable; keep the list before.
- *Found by reel-media M7, bring-older B2. Code: kit.py:558-580; assistant-make-a-reel/scripts/reel.py:237-247; bring_older.py:228-266, 1133-1146; arrange.py:331-341; kit_ready.py:249-252.*

### T47. A Make posts press cut off between making the kit's folder and writing its record leaves that shoot refused for good.

- **They end up with:** An empty folder, and "There's already a folder called... that isn't a post kit" on every press.
- **How likely:** needs bad luck twice.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/bring-older/verify/b6_cut_off_kit.py`.
- **Fix:** Treat a completely empty folder of that name as an unfinished kit and finish it.
- *Found by bring-older B6. Code: kit.py:494-505; edit_queue.py:665-671, 690-694.*

### T48. Renaming the Your Content folder by hand makes the Assistant quietly start an empty one.

- **They end up with:** Every post kit vanishes from the pages ("Nothing in Content yet"). The same shoot picked again becomes a second kit of the same name, and queued posts open the new, empty kit.
- **How likely:** rare.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/gap-paths-that-stop-being-true/verify/p7_your_content_renamed.py`.
- **Fix:** When Your Content is missing but the Assistant's records name kits, stop and say so.
- **On record:** hole 63 covers one kit's folder renamed; this is the folder above them.
- *Found by paths P7. Code: posts.py:117-133, 230-240; new_shoot.py:404-410.*

### T49. Queue rows and an older-style post kit made while a backup was still in its day folder are not followed when it is put away later.

- **How:** A chat backup "left together" because a same-named folder was there (one shoot on two cards named alike), queued with a due date, then settled.
- **They end up with:** The shoot shows twice; the row with the due date points nowhere; Make posts says "I can't find the backup."
- **How likely:** rare.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/gap-update-mid-flight-and-old-records/verify/a3_left_together_then_settled.py`.
- **Fix:** Have the settle update the queue and such a kit for the folders it moves.
- *Found by update-mid-flight A3. Code: where.py:45-76; edit_queue.py:459-460, 525-552, 618-641; settle.py:386-388.*

### T50. After the clock changes, every library photo kept on a FAT32 drive reads "changed since you added it" and is not used.

- **How:** The library points at photos on a FAT32 drive. FAT32 keeps clock time with no time zone, so every file's time shifts when the Mac's offset does: travel, and each daylight-saving change.
- **They end up with:** Nothing changed, and all of them refuse until added again (or the clock changes back). Post kits that point are fine; they have a second check.
- **How likely:** rare to set up, then certain. The clock was not changed; file times were moved one hour by hand.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/gap-fat32-names-and-file-times/verify/f7_repro.sh`.
- **Fix:** Give the library the same second check the pointing kits have.
- *Found by fat32 F7. Code: vault_points.py:94, 384, 444; kit_points.py:575.*

### T51. A post kit copy cut off by a restart is treated as still running for as long as some other program has the old job's number.

- **They end up with:** The kit stays part made with no photo list. Each look says the drive "can't be reached right now" though it is there. It finishes only when that number is free.
- **How likely:** needs bad luck twice.
- **Proof:** `reference-private/drive-safety-repros-2026-12-22/gap-assistant-home-full-disk-and-cleanups/verify/v_h7.py`.
- **Fix:** Use a real lock for these jobs, as the backup and second copy do.
- *Found by assistant-home H7. Code: new_shoot.py:435-462; new_kit_box.py:391, 776, 1634.*

---

# Smaller notes

One line each. All were made to happen unless a line says "on paper." None loses a photo.

**The backup and the card**

- **N1.** "Back up a folder instead" skips linked folders, folders whose names start with a dot, any folder called `_studio`, and still says "All N files... safely backed up." A link that points nowhere stops the backup for good. Cards hold none of these. (copy-core A12, card-never-written A6)
- **N2.** With two cards in, the box backs up one and Done says "safe to format your card" without saying which (on record: hole 2). On paper only: when the page cannot tell whether the card in the slot is the one it backed up, it assumes it is. (backup-job A11, card-never-written A7)
- **N3.** Working out which drive to use writes a 2-byte test file onto drives nobody has chosen yet, including one the code itself suspects is a memory card, and does so in the "nothing is written" check. Removed at once; never the card being backed up. (computer-layer C4, card-never-written A4)
- **N4.** The report's page server is allowed to open a Finder window on the memory card itself, though no button asks for it. (card-never-written A8)
- **N5.** A file with a name of 241 characters or more stops a folder backup, because the Assistant's own temporary ending makes the name too long. It stops loudly and names the file. (fat32 F6)
- **N6.** If the place shoots move up into can't be written, the settle ends in a Python error instead of plain words. Nothing moves; it finishes once the place is writable. (interrupted I8)
- **N7.** A backup stopped because the Assistant was updated mid-run says "See the report" when no report was written. Try again finishes it. (update-mid-flight A7)
- **N8.** The first-look pictures are named by the photo's name alone, so two shoots that share camera file names show one shoot's pictures under the other's name on the report. Chat backups only. Four weak spots also wait in the switched-off Lightroom keyword code. (changes-bytes C8)
- **N9.** A clip can be turned on a guess (a person lying down, or the clip beside it), and the only undo is every clip at once. Not tried on real footage. (changes-bytes C6)
- **N10.** The clip-turning step takes no lock and follows a link: run by hand beside a rename it leaves false "problem" lines behind, and a clip that is a link is written through. (changes-bytes C7)

**Rename, join, the several-cards report**

- **N11.** A dry run is not "touch nothing": it first finishes any cut-off rename or join for real, and the rename's dry run skips the "a copy is still running" stop. (rename R6, join-report A11, told-to-do W6)
- **N12.** A one-word shoot name that starts with a dash ("-Kim") can never be saved from the naming page or Your backups; the page just says "try again." (rename R9)
- **N13.** If the naming job's own process dies while the rename it started is still running, a second rename can run beside it and each can write over the other's log. (A second copy started mid-rename is correctly refused.) (rename R10)
- **N14.** Linking another card while one card's drive is unplugged quietly drops that card from the shoot's report. Linking it again repairs it. (join-report A7)
- **N15.** A shoot with an accented name (Zoë) can never be joined from the report's button on a Mac OS Extended drive, and the reason given is wrong. The chat can do it under another name. (join-report A9)
- **N16.** A rename or join done while the Assistant's home cannot be saved changes the folders correctly but leaves Your backups and the queue showing old names and a shoot that no longer exists. (assistant-home H6)
- **N17.** A page server starts over for an update without asking whether work is in hand, so renames waiting their turn on the report are forgotten with no word. (computer-layer C8)

**The second copy and drives**

- **N18.** Two volumes on one physical drive (two partitions, or a disk image kept on the photo drive) count as two places, so "two copies" can sit on one device. (second-copy A11)
- **N19.** A drive's own number and its "is it a card" answer are remembered per path for as long as a page server runs, so a different drive at the same path gets the first drive's answers. (kit-points KP7, computer-layer C6)
- **N20.** The Trash helper has two faults waiting for its first caller: on a PC it can delete outright and say "in the Recycle Bin"; on a Mac it can say "not moved" for something that did go. Nothing calls it today. On paper for the PC half. (computer-layer C9)
- **N21.** On this macOS, FAT32 and exFAT refuse to rename or remove a just-made accented name unless it is spelled exactly as written, while saying the file exists. No step of the Assistant trips on it today. (fat32 F8)

**Post kits and the library**

- **N22.** A box run left waiting for a file is finished later, by any unrelated box run, with whatever file is at that path by then. (kit-points KP5)
- **N23.** The check before full-size files are used trusts a file's size and whole-second time, so a different file with the same two numbers passes as the photo; a library photo saved again in the same second goes into a single post unnoticed. (kit-points KP6, library-links L4)
- **N24.** When a kit's record is damaged and the earlier copy takes over, a video added in the last save vanishes without a word. (kit-points KP8)
- **N25.** A move the Assistant itself makes is followed only when the old place matches the kit's record letter for letter, so an accent spelled the other way is not followed. Find my photos puts it right. (kit-points KP9)
- **N26.** If the Single posts kit's record can't be read for a moment, a second kit "Single posts 2" is made and new single posts go there. (library-links L3)
- **N27.** A library file, song or talking video brought in on the same drive is the photographer's own file under a second name, not a copy, and nothing says so. Editing it in place with another app edits the original, which can be a backup's verified copy. A choice already on the owners' list from version 13. (library-links L5, every-delete A5)
- **N28.** Copies into a post kit are read back with nothing flushed to the drive first, and a copy once marked done is never read again. On paper for the pulled-drive part. (kit-copies A4)
- **N29.** The drop log, the new-shoots log and a picker's saved order are each read as empty when they can't be read, then saved over with no earlier copy. (kit-copies A5)
- **N30.** A fresh Canva export, or a new carousel order, moves the photographer's own files (a Finder duplicate, a retouched slide) out of the Carousel folder into a hidden folder with no button to it. Nothing deleted. (kit-copies A6)
- **N31.** Finishing a cut-off drop-box sort writes the kit's record afresh, wiping picks and the name given in between. (interrupted I6)
- **N32.** Bringing a folder of finished photos in from the chat, killed part way, starts again in a second folder, and the kit then holds some photos twice. (interrupted I7)
- **N33.** Three older writers of a kit's record save a copy read without the kit's lock, so they can put back an older value; and one writer carries on without the lock after 10 seconds. (two-at-once A5)
- **N34.** Make posts says "Found N edited photos" for every photo in the folder it takes, though only three had to match; for RAW+JPEG shooters the folder it takes is the backup's own shoot folder. On record: holes 17 and 19. (bring-older B8)

**Reels, songs, CapCut**

- **N35.** The song list, song trims and photo crops are each rebuilt from empty when their file can't be read, and the copy kept beside them is overwritten too. (reel-media M2)
- **N36.** A trimmed song's cut is remembered by the song's name, so a different song saved under the same name keeps playing the old cut. (reel-media M3)
- **N37.** Two requests for a screen recording's sound at the same moment share one scratch name: one gets a half-written sound, the other is told there is none. A retry works. (reel-media M4)
- **N38.** Save my video can say "Nothing was saved" when the video is already in the Reels folder; pressing again makes a second copy. (reel-media M6)
- **N39.** A killed "listen" or face look leaves the sound of their talk, or stills, in the Assistant's scratch folder for good. (reel-media M8)
- **N40.** A reel waiting to be added to CapCut's list is forgotten when the waiting list can't be read as the next reel is noted. (bring-older B3)
- **N41.** A CapCut project can be left made but listed nowhere, with small leftovers in CapCut's folder, when a make is cut off or CapCut's list has an unexpected shape. No project of theirs is touched. (bring-older B4)

**The editing queue and the Assistant's home**

- **N42.** The editing queue's record has no lock between programs, so a click on the queue page can be saved over by a backup finishing or a chat command at the same moment. (bring-older B5, two-at-once A4)
- **N43.** One backup can sit in the queue twice when its path is typed with different capitals, and a rename then updates only one row. (paths P8)
- **N44.** The reels' look-only command says "nothing is changed" but can rename the content folder and rewrite the Studio File. (bring-older B7)
- **N45.** Everything the Assistant remembers that is not a photo (due dates, the posting queue and calendar, brand answers, templates, logos, the card list) lives only on the computer's own disk, with no copy on the photo drive and no way to save or bring it back. (assistant-home H8)
- **N46.** A few things in the home grow for ever: logs, old Instagram tiles, queue thumbnails, a scratch file from a cut-off save. Small; years to matter. (assistant-home H9)
- **N47.** On a Mac, a page server whose plugin folder was removed by an update ends itself on the next page request. Saying anything to the Assistant brings it back. (update-mid-flight A6)

**What the instructions and hooks do**

- **N48.** The hooks stop only "stop a program by name." Nothing stops the Assistant's own shell from deleting, moving or erasing on the photo drive, the card or its home. Rules 1 and 2 rest on the instructions' words alone. Stated for the record; no fix proposed. (told-to-do W9)
- **N49.** The hello hook treats "ready," "start," "let's go" and "help me" as greetings, so those answers in the middle of a backup nudge Claude toward a hello. (told-to-do W10)
- **N50.** On a Mac the instructions pass the photographer's own words inside double quotes on the command line, where "$450 minis" loses the "$4," a backtick runs something, and a leading dash stops the command. (told-to-do W11)

---

# Tried and held

Things inspectors tried to break that held up. These are the reassuring ones.

1. **The card is never changed.** A whole pretend backup the page's way, the same command a second time, a second copy read from the card, a report rebuild and an eject attempt left the pretend card identical in every name, size, time, mark and byte, folders included.
2. **The card is only ever opened for reading.** Every step after the copy (index, previews, sorting, contact sheets, the live pictures during the copy) reads the verified copy on the drive, never the card.
3. **About 788 places in the code change a file.** No place was found that deletes, moves or writes over a photo on a memory card. Nothing reaches the Trash any more. Every delete that was opened targets a scratch file the same run made, or a folder of the Assistant's own in a hidden place.
4. **A backup onto the same card, or inside the folder being copied, is refused** before even the test file is written, including through a link.
5. **A different file already at the destination is compared and never written over,** run after run. Names that differ only in capitals on an ordinary drive are compared, never overwritten.
6. **A finished backup run a second time** skips every file and rewrites nothing.
7. **Being cut off between moves is survived everywhere it was tried.** The settle killed after each of its 5 moves, the sort at 7 points, a files rename after each of 6 moves, a join after each of 11 moves: the next run finished every time, with every file on the drive exactly once.
8. **A sort that finds one changed byte** in a photo it had already moved says "hash mismatch after the move," and the settle then refuses.
9. **Two photos with the same camera name** from two card folders become `IMG_0001.CR3` and `IMG_0001-2.CR3`, the sidecar follows its twin, and nothing lands on anything.
10. **The "same file" proof is sound** (a file's number, size and time on the drive). It held through a rename, a move and an unplug on APFS, Mac OS Extended, exFAT and FAT32. Where it can't be used, the file is read in full; nothing passes without one or the other.
11. **Two backups at once are refused,** as is Start pressed twice. Every lock is one the computer drops when its holder dies, so a crash leaves nothing locked. No pair of locks is ever taken in opposite orders.
12. **Eject my card refuses** while a backup or second copy is reading the card, refuses anything that is not a memory card, and refuses a card without a fully checked backup.
13. **A sample backup is never called safe** and never goes in the card list. "Safe to format" is never said for a folder backup or a sample, on any page.
14. **The folder browser in the Back up a card box** refuses links, packages such as a Photos library, "..", plain files and names in other capitals. + New folder never accepts an existing folder or anything outside the drive.
15. **The second copy's refusals held:** onto the photo drive, inside a shoot folder, onto a card that has camera folders, a drive that is not there. A copy killed part way never counted as made, and the backup's list of files changes once, at the very end.
16. **Clip turning's proof is right** at the very start, the very end and across block edges of a file (60 cases). Turning twice changes nothing; undoing twice leaves every clip byte for byte as the card has it. A clip with a second name is never written.
17. **Nothing in the Assistant writes a linked file in place.** Taking a photo out of a single post, Remove from my library and Put it back write only records.
18. **Post kits that point:** nothing is written to the chosen folder or to a card. With the drive unplugged the kit says "away" and names the drive, and no photo number moves. Find my photos never takes a link or a file inside the Assistant's own folders.
19. **A copy never takes a name in use,** including one that differs only in capitals or in how an accent is stored (tried on drives with and without hard links).
20. **The clean-ups only remove the Assistant's own scratch,** by exact name pattern in one folder, never through a link. A wrong clock makes them clear scratch early or late; none can reach a photo.
21. **Records written by older versions work.** A backup made by version 9 was renamed, joined and second-copied by today's code with no double prefix. A version 10 join cut at each of six points was finished by today's.
22. **An update landing mid-backup did no harm:** with the plugin folder removed, the copy finished and was checked and Try again finished the rest; with files replaced in place, the backup ended done.
23. **The queue, the posting queue and the page job's record survived every full-disk and read-only run unchanged.** An unreadable queue stops with "could not be read. Nothing changed."
24. **CapCut:** a new reel never lands on an existing project, a list of theirs that can't be read is left byte for byte, and a copy of their list is kept before every change.
25. **The pages never send a path.** A shoot is an id or a name; another website cannot press the Assistant's buttons.
26. **The instructions hold where they speak:** look first and bring only on a yes; `--replace` only after a yes in this conversation; never delete or move anything to make a second copy pass; "never move or rename anything by hand" in six places.

---

# Thrown out

**No finding was thrown out whole.** These parts were refuted or narrowed by the skeptics. Each names the guard that stops it.

- **A second copy started in the middle of a rename** (rename R10, first half): refused. The second copy asks whether any rename is unfinished, and a rename writes its log entry before its first move.
- **A rename of files in flight makes a backup think photos are gone** (two-at-once A6): no. The rename log is written before the moves and the "are they still there" check follows it. Only a *join* in flight trips it (T34).
- **A join's "not the same file" note sticks for good** (join-report A6, join half): on an ordinary drive the next run clears it by itself.
- **Two reels made at once lose one from CapCut's list** (bring-older B4, last part): the pages and the chat's make command hold one computer-wide lock first.
- **A library photo saved again goes into a single post unnoticed** (library-links L4): an ordinary save-again is caught. Only "same size and same second" slips through (N23).
- **Lost record changes when a turn runs beside a rename** (changes-bytes C7): none survived; the rename re-reads the index just before saving.
- **A page-started backup clashing with a folder of the same name** (update-mid-flight A3, first trigger): its placeholder names cannot clash. Only a chat backup does (T49).
- **An accented folder name typed in Finder** (fat32 F4, copy-core A8): works. It needs a name that arrived from a zip, a sync service or a PC (T15).
- **The FAT32 and exFAT accent refusal** (fat32 F8): after the drive is unplugged and plugged back in, every spelling works, and no step of the Assistant trips on it.
- **"Can never be copied afresh"** (sort-settle S1): "copy it again" does make a fresh full copy.
- **"For good"** was overstated in three places: a sort after a naming change finishes once the naming is put back (except pre-version-9); a named backup with an unreadable list finishes under a new name; a sort run while the Studio File was unreadable finishes once it reads again.
- **"The only record of the fingerprints is gone"** (sort-settle S4, interrupted I3 and I4): the index and the sort log each still hold them.
- **A finished backup's list cut short by the Assistant's own save** (backup-job A6): cannot happen that way; it needs outside damage.
- **The failed-proof forgetting on a Mac** (second-copy A4): on APFS, Mac OS Extended, exFAT and FAT32 the path is never reached (D22).
- **"Cannot tell which card"** (card-never-written A7): the real code could not be got into that state today (N2).
- **"No way back after the home is lost"** (assistant-home H2): three existing commands bring kits and backups back by hand (T16).
- **Two severities came down:** Find my photos (kit-points KP1) and the same export folder (kit-copies A3) were reported as false-safe and judged stuck-not-lost, since no file of theirs is changed and nothing is called safe.

---

# Not looked at, and not proven

**The standing truth.** Nothing here ran on a real memory card, a real card reader, a real external drive, or a PC. Every card and drive was a small folder or a small disk image inside a scratch folder on Dustin's Mac. Every power cut, pulled cable, failing drive and full disk was stood in for by hand: a file emptied or cut short, a few bytes changed, a folder locked, one of the inspection's own processes stopped. The entries say where.

**Before anyone trusts it with a real card,** these are the cheap real-world checks the findings point to: one card with a photo marked Protect in the camera (T2); one long video clip from the home page onto a USB hard drive (T4); a drive pulled mid-copy and plugged back in (D16, T7, T19); a second card left in the reader (D4, D5).

**Not tried at all**

- **Windows.** Every PC branch was read, not run: drive letters, held-open files, the Recycle Bin, PC locks, CapCut for Windows.
- **Real cameras.** Whether Protect sets exactly the mark that was set by hand; which devices leave the archive mark off; whether a real Sony, Nikon or Fuji rewrites its index files on every shot (decides D9).
- **Real sizes.** A real 30 GB clip, a real 4 GB clip on FAT32, thousands of real photos, how often a real stop lands inside a record's save.
- **Real iCloud files,** other cloud drives, older macOS, and mostly Apple's own Python 3.9 (most runs used 3.12).
- **Page servers and browsers.** None was started, by the rules. So page routes and page scripts were read, not driven, and what the home page and Your backups say for many of the stuck states was not seen.
- **The Mac's own Vision** on real footage (N9), the real folder and file windows, the real Trash, the real Finder.
- **A live conversation.** Whether the Assistant really answers as the instructions tell it (D3), and whether the desktop app runs the plugin's hooks at all.
- **What macOS itself writes to a card when it mounts** (its hidden index and trash folders, access dates). That is outside the code; the report's line "Your memory card is exactly as it was" does not account for it.

**Looked at only in part**

- **Two things at once.** Mostly reasoned from the code. Only the settle-versus-rename and chat-versus-page cases were run, with the order forced.
- **A full disk when the photos are on the Mac's own disk** ("On this Mac for now"), where the backup's in-place records share the full disk. The inspector named this the most important gap in its area.
- **Code not read in full:** the box's drag-in and staging routes; the inside of how a pointing kit adds, relists and warms up; how the second copy lines up names after a rename; the library's own scripts beyond the calls traced; the naming page's job; large parts of the reel page, the talking reel record and the CapCut builders; the designers; all page scripts; and about 470 of the 788 file-changing places, which were cleared from the line alone (a scratch file, a lock, a log) without opening the code around them.
- **Most of the Assistant's small records in its home** (the calendar, ideas, home hellos, templates, brand colours, reminders and others) were not traced writer by writer.
- **The readers of a pointing kit's photos** were not audited for what a page saves when the kit's record reads as empty for a moment.
- **Noticed and not chased:** a card that returns a short read with no error (the copy would match what was read); a drive that stops answering altogether (nothing has a time limit there); the Canva notes written without the kit's lock.

**Lanes that failed:** none. All 22 reported.

**What the inspection itself touched, for the record**

- One skeptic's script, on its first run, called the Assistant's "which drive" check without the pretend-drives switch. The Assistant's own write test then made and removed a 2-byte `.studio-write-test` file at the top of **the two real drives plugged in, Big Kahuna and TETHER**. It was checked afterwards: no such file is left on either, and nothing else there was read or written. The script was corrected. (This is N3 happening for real.)
- One line of another script asked Python to work out a path under the real drives folder (a read of the name only, nothing written). It was taken out.
- One command listed the names in the real `~/.studio` folder (a read). Nothing there was opened or changed; it was compared before and after several runs and was the same.
- Running the Assistant's scripts refreshed Python's own ignored cache files inside the project. Git status is as it was. No file in the project was created or edited by the inspection, apart from this report.
- The repro scripts and their pretend cards and drives are in `reference-private/drive-safety-repros-2026-12-22/`, one folder per lane, mostly under `verify/`. Some need their small disk image attached again before they will rerun; the notes beside each script say which. **That folder can be cleared by a restart.**
