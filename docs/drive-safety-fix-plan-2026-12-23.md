# Drive-safety fix plan (Dec 23, 2026)

The plan the builders work from. It answers `docs/drive-safety-inspection-2026-12-22.md`, entry by entry: all 125 (D1 to D24, T1 to T51, N1 to N50). Nothing is built yet. Section 4 is the part for Dustin and Nicole.

In this file `R/` means `reference-private/drive-safety-repros-2026-12-22/` (the proof scripts, on Dustin's Mac only). Script names are in `plugins/the-engine/skills/studio-manager/scripts/` unless a path is given.

## 1. How each entry was decided

Dustin's words: "if they seem like reasonable fixes to you, and are not going to have any negative effect on the rest of the program, then fix them."

- **FIX** when the change stops a file of theirs being lost or written over; stops the Assistant saying safe, checked, copied or made when that is not proven (or makes it true); lets a stuck state finish or be got out of in plain words; saves a record whole, or reads "can't read it" as different from "nothing there"; or adds a refusal in a chat command where a page already refuses. **And** on an ordinary day, with nothing wrong, a photographer sees and gets exactly what they do today: same pages, same words, same folders, same file names, same records for work already saved.
- **LEAVE** when the entry says the choice is theirs and the choices look different every day; when the fix would change words Nicole wrote that are not false; when it changes where files go, how they are named, or what a button does on an ordinary day; when it cannot be proven on pretend data and a wrong version would be worse than today; or when the cost is out of proportion to a "needs bad luck twice" note.
- **PARTLY** when a safe half can be fixed and the rest is theirs. Each says which half.
- A "safe" line of Nicole's is only replaced in the faulty case, by a truthful line of ours. Her line stays wherever it is true.
- Where a fix has a price a photographer could feel (time, a new question, a new refusal), the entry says so under **Price**.

**Counts** (each entry is counted once, under the lane that owns most of it):

| Lane | FIX | PARTLY | LEAVE | All |
|---|---|---|---|---|
| foundation | 9 | 3 | 3 | 15 |
| copy | 16 | 3 | 0 | 19 |
| job | 8 | 0 | 0 | 8 |
| sort | 6 | 0 | 0 | 6 |
| rename | 14 | 1 | 0 | 15 |
| second | 7 | 3 | 0 | 10 |
| bytes | 4 | 2 | 0 | 6 |
| points | 7 | 1 | 1 | 9 |
| library | 2 | 0 | 1 | 3 |
| kits | 15 | 2 | 1 | 18 |
| media | 9 | 1 | 2 | 12 |
| words | 3 | 0 | 1 | 4 |
| **All** | **100** | **16** | **9** | **125** |

**Rules every lane keeps.** Work on branch `v26-drive-safety`; never stash, checkout, reset, restore, clean, commit or push (the lead commits). Every command that runs plugin code sets `STUDIO_HOME` to a scratch folder, `STUDIO_NO_WINDOWS_FOR_TESTS=1` and `STUDIO_IDEAS_POPUP_FOR_TESTS=off`; never the real `~/.studio`, never `/Volumes`, CapCut, Calendar or ports 8790 to 8799; drives are pretend ones (`STUDIO_DRIVES_FOR_TESTS`). Chrome tests one at a time under the lock and the guard. Never stop a program by name. Both Pythons pass (3.12 and Apple's 3.9); `tools/check_pc.py` and `tools/check_plugin.py` stay clean. The memory card is never written to; nothing of the photographer's is deleted or written over. Every new line a photographer can see is plain words, a draft, and goes in that file's own table of our words (`OUR_WORDS` where the file has one).

**Tests.** Each lane writes ONE new test file of its own, `tests/drive_safety_<lane>_check.py`, with a check per fixed entry that fails without the fix, **and a check per entry for the ordinary day** (the thing under "Stays the same" still happens), and keeps every existing test green. Which existing tests a lane may bring in line, and when, is in section 5. No lane edits `.github/workflows/check-pc.yml`: the lead adds the twelve steps at the end.

**A fix must be safe to meet old records.** Every new field in a record is read with a default, so a backup, kit or list saved by version 25 or earlier opens exactly as it does today. The same for work in hand when the update lands: a job record with no lock mark is judged by its number, as today (T51); a waiting file with no facts noted is finished as today (N22); a card key with no listing part is compared the old way (D9); a Studio File with no drive ID is "the same drive" (T8).

---

## 2. What the foundation builds

Built first, alone, so the other lanes can code against it. Lane files: `this_computer.py`, `studio_file.py`, `where.py`, `fresh.py`, `finder.py`, and one new module, `record_file.py`.

**Why the module is not called `records`.** That word is already a parameter or a local name in functions the lanes will edit (`clips.rotations(records)`, `settle.backup_hashes(records)`, `backup.whole_records(records)`, several in `backup_popup.py`), where `records.read(...)` would be a call on a folder path and fail only when that line runs. Every script writes `import record_file`. The foundation's test searches the scripts for a call spelled `records.read(`, `records.look(`, `records.update(` or `records.write_whole(` and fails on any.

### Already there: reuse, do not copy

| What | Where | Use it for |
|---|---|---|
| `this_computer.replace(src, dst, tries=25)` | this_computer.py | putting a finished scratch file in place (patient on a PC) |
| `this_computer.rename`, `rmdir`, `HeldOpen` | this_computer.py | every move on the same drive |
| `this_computer.rename_new(src, dst)`, `same_file_twice`, `drop_old_name` | this_computer.py | giving a copy its real name, never over a file |
| `this_computer.try_lock(f)`, `unlock(f)` | this_computer.py | every lock (the computer lets go when the holder dies) |
| `this_computer.drive_of(path)` gives `{"name","shown","id","rel"}`; `drive_there(drive)` gives where it is today | this_computer.py | knowing a drive again by its own ID (post kits and the library already do) |
| `this_computer.cloud_only(path)`, `cloud_stub(path)` | this_computer.py | a file whose bytes are only in iCloud |
| `this_computer.cards()` | this_computer.py | the memory cards that are in (unchanged; see `studio_file.cards_in` below) |
| `studio_file.card_above(path)`, `looks_like_card(top)` | studio_file.py | the memory-card test **in the three places that ask it today**, and nowhere new (see `is_card` below) |
| `studio_file.on_internal_disk(path)` | studio_file.py | "is this on the computer's own disk?" (it already knows the tests' pretend drives) |
| `posts.copy_checked(src, dst, aside=None)`, `set_bad_copy_aside` | posts.py | a checked copy of one finished file |
| `backup.ours_to_redo(rec, dst)`, `backup.identity(path)` | backup.py | "is this my own failed copy, or someone's file?" |
| `kit.update_rec(kit, change)`, `kit._held(lock, wait)` | kit.py | the kit record under its lock |
| The whole-file writers already in place: `arrange.write_whole`, `sort.write_whole`, `second_copy.write_whole`, `kit.save_rec`, `kit._write_text_whole`, `kit_points._write_whole` and `_keep_prev`, `vault._write_whole`, `new_shoot._write_whole`, `reel_page._write_bytes_whole`, `report_page.put_whole`, `posting_queue.write_whole` | their files | **They stay as they are.** They are already whole-or-nothing. A lane only moves one of them onto `record_file` when it is changing that record's reading anyway. |
| The set-aside helpers already in `kit_points`, `vault_points`, `vault`, `design`, `ideas` and `photo_words` | their files | **They stay as they are**, with the names they give. New code uses `record_file.set_aside`. Both name patterns go in `parts/where-things-live.md`. |

What is missing today, and is built here: one writer that also keeps the version before; one reader that tells "not there" from "in use this instant" from "damaged"; a drive's own ID for the saved photo drive on a Mac; a narrow card test for the new refusals; a write test that writes nothing; and a few small marks and measures.

### New module: `record_file.py`

Plain Python, imports only `this_computer`. The same on a Mac and a PC.

- **`record_file.write_whole(path, obj, *, prev=False, sync=True, patient=True, indent=1, ensure_ascii=True, end_with_newline=False)`**
  Writes `json.dumps(obj, indent=indent, ensure_ascii=ensure_ascii)` (plus one `\n` when `end_with_newline`) to a scratch file of its own beside the record, named `.<name>.<pid>.<thread id>.tmp`. The scratch file is opened **in text mode, exactly as `Path.write_text(text, encoding="utf-8")` opens it**, so a PC writes its own line ends as every writer it replaces does, and **the bytes of the real file are exactly what the caller's `write_text(json.dumps(...))` writes today** on both computers (pass the same `indent` and `ensure_ascii` the old line had). When `sync`, the scratch file is flushed to the drive. Then it is put in place with `this_computer.replace` (which waits a moment for a reader on a PC). On any failure its own scratch file is removed (patiently on a PC, as `second_copy.write_whole` does today), the real file is exactly as it was, and the error is passed on. Returns `True`.
  `prev=True`: just before the swap, if the file on the drive now reads as a record, its bytes are kept whole as `record_file.prev_path(path)`. The version before is itself written whole (scratch name, then put in place). A file that is there and does **not** read as a record is never copied into the version before: it is set aside (`record_file.set_aside`) first.
  `sync=False` is for a record written thousands of times in one run (the backup's list during the copy): still a scratch name and a swap, no flush each time.
  `patient=False` is for those same per-file saves: one try at the swap. If the drive or another program refuses it at that instant, the scratch file is removed, the record stays as it was, **nothing is raised** and it returns `False`; the caller's next save carries the change. Only a save that must land (the first of a run, the one about once a minute, the last) is `patient=True` and may raise.
- **`record_file.write_text_whole(path, text, *, prev=False, sync=True, patient=True)`**: the same for text (a `.md`, a page).
- **`record_file.prev_path(path)`**: `manifest.json` gives `manifest.prev.json` (the pattern `talking.prev.json`, `vault.prev.json` and `post-words.prev.json` already follow). A record with an earlier-copy name of its own keeps that name by passing `prev=<Path>`.
- **`record_file.look(path, want=dict, wait=1.0)`** returns `(state, obj)` and never raises. Four states:
  `"ok"` and the record.
  `"missing"` and `None`: no file of that name.
  `"busy"` and `None`: the file is there and could not be opened, even after trying again for about a second (a PC refuses a file for an instant while another program is putting a new one in place; this project has met that three times).
  `"damaged"` and `None`: the file was opened and its contents are positively not a record: not JSON, not a `want`, or empty or cut short and still so after the same second of trying again (an older writer that saves in place shows an empty file for an instant; a file that stays empty was cut off).
  `record_file.cant_read(state)` is `True` for `"busy"` and `"damaged"`.
- **`record_file.read(path, *, prev=True, missing=None, prev_if_missing=False, want=dict, wait=1.0)`** returns `(obj, how)`:
  `how == "ok"`; `"missing"` (obj is `missing`); `"prev"` (the file is **damaged** and the version before is good: obj is the version before, and the caller says so where it matters).
  It raises **`record_file.Unreadable`** (a subclass of `OSError`; `.path`, and `.words`, a plain draft line: "One of the Assistant's records can't be read right now. Nothing was changed.") when the file is damaged and there is no good version before, or when `prev=False` and it is damaged.
  It raises **`record_file.Busy`** (a subclass of `Unreadable`, so one `except` catches both; `.words`: "One of the Assistant's records is in use right now. Nothing was changed. Try again in a moment.") when the file is still busy after the wait. **A busy file never falls back to the version before**: that copy is one save old, and a caller that saved it back would lose the newest save.
  `prev_if_missing=True` also uses a good version before when the file itself is missing.
- **`record_file.set_aside(path)`**: gives a damaged file the name `<stem>.damaged-<YYYYMMDD-HHMMSS>-<pid><suffix>` beside itself with `this_computer.rename_new` (never over a file). Returns the new path, or `None` when it could not. Never deletes.
- **`record_file.held(lock_file, wait=10.0)`**: a `with` block; yields `"held"`, `"none"` (this drive has no locks: carry on, as today) or `False` (something else kept it longer than `wait`). The same behaviour as `kit._held`, in one place for new code.
- **`record_file.update(path, change, *, lock=None, wait=10.0, prev=True, missing=None, **dumps)`**: read, change, write as one step under `lock` (default: `<path>.lock`). Returns `(obj, how)`.
  The lock: on `"held"` or `"none"` it carries on (as `kit._held`'s callers do); on `False` it raises `record_file.Busy` and saves nothing. It never saves unlocked because it got tired of waiting.
  The read: `"ok"` hands `change` the record. `"missing"` hands it `missing` when given, else `{}`. A **damaged** file with a good version before is set aside first, `change` is handed the version before, and `how` is `"prev"`. A damaged file with no version before raises `Unreadable`. A **busy** file raises `Busy`: `update` waits, then stops; it never saves anything over a file it merely could not open.
  The lock is held only for read, change, save. `change` must not copy pictures, start a program or wait on anything.

The rule every lane applies with these: **a record that is there and can't be read is never treated as empty, and nothing is saved over it.** Use the version before (only for a damaged file) and say so, or stop in plain words.

**One more rule, for a log that is written BEFORE files move** (`sort-log.json`, `settle-log.json`, `rename-log.json`, the join log, `clip-rotations.json`, `box-adds.json`). Its version before is one write behind by design, and the write it misses can be the plan of the move in hand. So when such a log can't be read, the step **stops with the plain line**. It may carry on from the version before only after looking at where the files really are and finding that the version before agrees with the drive; then it says so. It never quietly carries on from an older plan.

### `this_computer.py`: added

All never raise unless said. "Pretend" means the tests' drives (`STUDIO_DRIVES_FOR_TESTS`); a pretend row may now also carry `"format"`, `"device"` and `"read_only"`, and `_pretend_volumes` passes them through.

- **`copy_times(src, dst)`**: gives `dst` the access and modified times of `src` and nothing else: no lock, no hidden mark, no archive mark, no permissions (the copy gets the ordinary permissions of a new file). `True` when set, `False` when the drive refused (never an error: a time that can't be set is not a failed copy). Mac and PC the same (`os.utime` with nanoseconds). This replaces `shutil.copystat` in every copy of a photographer's file (T2, T28).
- **`locked_mark(path)`**: does this file carry the camera's Protect mark? A Mac: the "Locked" flag (`UF_IMMUTABLE`). A PC: the read-only attribute. `False` when it can't be told.
- **`clear_lock_mark(path)`**: takes that mark off **one of the Assistant's own copies** so it can be moved. `True` when it had the mark and it is gone. A Mac: `os.chflags` without the flag. A PC: the read-only attribute cleared. Never called on the card or on a file the Assistant did not make.
- **`flush_drive(path)`**: asks the drive that holds `path` to put everything it has been handed onto the disk itself. A Mac: the full flush (`F_FULLFSYNC`) on a file of ours on that drive; a drive that refuses the full flush gets the ordinary one (`os.fsync`) instead, never an error. A PC: the ordinary one, unproven. `True` when either was done. It prints nothing; the caller prints one line before calling it, since on a slow drive it can take a while (D7).
- **`read_past_memory(f)`**: for an open file, asks the computer not to answer reads from its memory (a Mac: `F_NOCACHE`). `True` when set; a PC: `False` (not built). Used only by the switched-off real read-back (D7).
- **`file_limit(path)`**: the biggest single file the drive at `path` can hold, in bytes, or `None` when there is no limit worth saying. FAT32 gives 4 GB less one byte. A Mac asks `diskutil` once per drive; a PC reads the format `volumes()` already has; pretend rows use `"format"`.
- **`drive_id(path)`**: the own ID of the drive a folder is on (a Mac: the volume UUID; a PC: the volume's number; pretend: the row's `id`), or `None` on the computer's own disk or when it can't be told. Public form of today's `_drive_id`; `cards.volume_uuid` may call it. Asked at most once per drive per run (and see "the remembered answers" below).
- **`read_only(path)`**: is the drive at `path` one the computer can only read? `True`, `False`, or `None` when it can't be told. A Mac and a PC each ask the computer (this is the one place that may: `tools/check_pc.py` forbids the Mac's call anywhere else); pretend rows use `"read_only"`. Writes nothing.
- **`same_device(a, b)`**: are two folders on one physical device (two partitions of one drive)? `True`, `False`, or `None` when the computer can't say (a PC: always `None` for now). A Mac asks `diskutil` for each volume's whole disk. Pretend rows use `"device"`.
- **`listing(folder)`**: the exact names in a folder, as the drive lists them (a `set`), or `None` when it can't be listed.
- **`same_entry(a, b, names=None)`**: do two spellings name ONE entry in their folder? It asks the drive: `True` when only one of the two spellings is listed (a drive that ignores capitals, or one accent spelled two ways); `False` when both are listed as separate files. Never decided by spelling alone (D21). `names` is a `listing(folder)` the caller already has: a rename of 4,000 files lists each folder **once per run** and passes it in, never once per file.
- **`name_key(name)`**: one spelling of a name for comparing a folder listing with a record (accents joined, NFC). For comparing only; never used to rename.
- **`own_disk_full(folder, need=50 * 1024 * 1024)`**: plain words when the disk `folder` is on has less than `need` free ("Your Mac's own disk is full. Free some space and say go."; "PC" on a PC), else `None`. When `folder` does not exist yet (a first-timer), it asks about the nearest folder above it that does.
- **`MORE_RAW`**: the one list of raw photo kinds being added (T3): `.3fr`, `.fff`, `.iiq`, `.x3f`, `.erf`, `.mef`, `.mos`, `.mrw`, `.kdc`, `.dcr`, `.srf`, `.sr2`, `.rwl`, `.gpr`, `.nrw`, `.hif`. Every list of photo kinds in every lane adds this tuple and nothing of its own, so they can never disagree. **`MORE_VIDEO = ()`**: empty; no video kind is added in this round (T3). If the joined check shows a later step choking on one of the raw kinds, the lead takes it out here, in one place.
- **The remembered answers** (`_REMOVABLE`, `_DRIVE_IDS`) are kept per (path, the drive's device number, its size) and forgotten after 60 seconds, so another drive at the same path never gets the first drive's answers (N19).
- `rename_new` and `cards()` are unchanged. `rename_new`'s note gains one line: a caller that writes to a `.studio-partial` name must take any leftover of that name away first (D24; done in `posts.copy_checked`, kits lane).

### `studio_file.py`: changed and added

- **`load()`** never raises and never returns `{}` for a file that is damaged while a good version before exists: it returns the version before (`studio.prev.json`). A file that is only busy is tried again for about a second (`record_file.look`); if it is still busy, `load()` hands back the version before so a page can still draw. **`state()`** says how the last read went: `"ok"`, `"none"` (no Studio File: a first-timer), `"prev"` (the file was damaged; read from the version before), `"busy"` (in use at that moment; read from the version before, for looking only), `"unreadable"` (there, can't be read, no version before; `load()` then returns `{}` as today). **`cant_read()`** is `True` for `"busy"` and `"unreadable"`; it is the one thing a lane asks before it treats "no Studio File" as a first-timer or changes a setting.
- **`save(sf)`** writes `studio.json` and `studio-file.md` whole, keeping the version before. It raises **`studio_file.Unreadable`** (an `OSError`; `.words` is `studio_file.CANT_READ`) when `cant_read()` is true: a Studio File that could not be read is never saved over, and settings read from the version before while the real file was busy are never saved back over the newer file. A later `load()` that reads the real file clears it.
- **`peek()`**: a read with no side effect at all (no one-time naming switch saved). For look-only commands (N44).
- **`CANT_READ`**: the plain draft line ("I can't read your settings right now, so I haven't changed anything. Tell the Assistant.").

**The memory-card tests. There are two, on purpose.**

- **`card_above(path)` and `looks_like_card(top)` are unchanged, and are asked only where they are asked today**: `set_backup_place`, a drive named for the first backup in `choose_defaults`, and `second_copy.preflight`. `card_above` walks up from a folder and calls it a card if any folder above it, up to the top of the drive, holds a camera folder. That is right for "may photos be put here?", and wrong for anything else: a card copied by hand into a folder on a drive, a backup's own day folder before it is sorted, an older second copy in the card's layout, and a camera folder dragged into Pictures all answer "card". The one change: each of those three places also honours `mine` (below), through **`card_for_place(path)`** (`card_above`, and `None` when that drive is marked mine).
- **`is_card(path)`** is the test for **every new place** (D4's refusal in `set_drive`, `night.py` and `backup.py`; N4; the kits and second halves). It answers the top of the memory card a path is on, or `None`. It is a card only when **all** of these hold:
  the path is on a plugged-in drive that is not the computer's own disk (`on_internal_disk` is false);
  the **top of that drive** looks like a card (`looks_like_card(top)`); a camera folder part way down a drive never counts;
  the drive is not marked mine;
  the drive is not one the Assistant already uses (`in_use(top)`).
- **`in_use(top)`**: `True` when that drive is the saved photo drive or second drive in the Studio File, or holds an Assistant folder, or holds the hidden records (`.studio`) of at least one finished backup. A look at the top of the drive only; nothing written.
- **`card_like_in_use(path)`**: the top of the drive when its top looks like a card, it is in use, and it is not marked mine; else `None`. This is the "ask once" case: a photo drive that works today and has a stray camera folder at its top. **It is never a dead stop.** `night.py` run from the chat asks the one yes-or-no question for it once (the existing `ASK is-this-the-drive` answer, with the reason line), and a yes marks it mine. A backup started from the home page carries on exactly as today.
- **`CARD_WORDS`**: "That is a memory card. Photos belong on a drive that never gets formatted." (the line the home page box already says).
- **`cards_in()`**: `this_computer.cards()` without any drive marked mine. `studio_file.py cards` prints this list. The job and media lanes use it where they list the cards that are in.

**Saving a drive.**

- **`set_drive(d, key, path, why=None)`**: still the one way a drive is saved, still returns `True` or `False`. New: it refuses a memory card (`is_card`), and when `why` is a list the plain reason is appended to it. On a Mac it now keeps the drive's facts beside the path too. **An explicit save always saves the drive's facts again, also when the path is the one already on file.**
- **`set_backup_place(..., picked=False)`**: unchanged, except that with `picked=True` (they chose the drive or folder in this opening of the box, or said it in the chat) the drive's facts are saved again even when it answers `"same"`.
- **Drive facts on a Mac.** `keep_drive_facts(d, key)` saves `<key>_label`, `<key>_id` and `<key>_rel` (the folder's place on that drive) on a Mac as it does on a PC. **`learn_drive_facts(key)`** adds them to a Studio File that has a path and no ID yet, only when called (by a backup that has just passed its checks), never on a plain read.
- **`drive_today(d, key)`** returns `{"state", "path", "name", "words"}`:
  `"same"`: the saved ID is the drive at the saved path; **or there is no ID on file; or today's ID can't be read** (the Mac's disk tool is slow or silent). "Can't tell" is always `"same"`, as today: it never stops a backup.
  `"elsewhere"`: that drive is plugged in under another name or letter; `path` is the saved folder where it is today.
  `"other"`: a different drive is at the saved path and the saved one is not plugged in; `words` says so.
  `"away"`: nothing there.
  Its questions to the computer are asked once per drive per run.
- **`drive_moved(d, key)`**: on a PC exactly as today. On a Mac it now returns words for `"other"` and `None` otherwise.
- **`follow_drive(key)`**: when the state is `"elsewhere"`, saves the path the drive has today (through `set_drive`, with a note) and returns it; else `None`.

**The list of drives, and the two marks.**

- **`drives()`** rows keep **`maybe_card`** meaning exactly what it means today (the computer itself names a card reader or a card slot). Rows gain **`blank_name`**: `True` when the drive is called Untitled or NO NAME (with or without a number), holds nothing that looks like shoots, and they have not answered for it. A drive marked mine is listed like any other, camera folder or not.
- **Two marks, two jobs.** Both are lists of `{"id","name"}` in the Studio File, known by the drive's own ID; a drive with no ID of its own cannot be marked, and the command says so.
  **`drives.asked`**, set by `mark_asked(path)`: "we asked about this drive and they said yes". It only stops the same question being asked again. It never makes a card a drive: `is_card` ignores it, and the mark is dropped the moment that drive shows camera folders at its top.
  **`drives.mine`**, set by `mark_mine(path)` and **`studio_file.py set --mine "<drive>"`**: "this drive is mine even though it has camera folders". It is accepted only when the drive has camera folders at its top at that moment (otherwise nothing needs it, and the command says so). It is the only mark `is_card`, `card_for_place`, `cards_in`, `drives()` and `eject_card` honour. **`mine(path)`** asks. A card's ID changes when it is formatted, so a yes never outlives a format.

**The rest.**

- **`can_write(folder, probe=True)`**: `probe=False` writes nothing: it asks whether the folder can be written (`os.access`) and whether the drive is read-only (`this_computer.read_only`). `cannot_use(place, need, found, probe=True)` passes it on. `choose_defaults` only makes the real test file on the one place it is about to use: never on a drive it is only listing for a question, never on a `maybe_card` or `blank_name` drive nobody has answered for (N3).
- **`ASSISTANT_NAMES`** and **`CONTENT_NAMES`**: the folder names `posts.py` uses today ("The Assistant", "The Studio"; "Your Content", "Your content", "Content"), as constants here so `find_existing` needs nothing from the kits lane. The foundation's test holds them equal to `posts.py`'s.
- **`find_existing()`**: a look, nothing written, **at the top of each drive `drives()` lists and nowhere deeper** (never Time Machine, never a network drive, never a walk). For each: an Assistant folder that is already there (one of `ASSISTANT_NAMES` holding one of `CONTENT_NAMES` or `.studio`) and how many backups' records are at the drive's top. **`studio_file.py found`** prints it; **`adopt(place=None, home=None)`** writes what they said yes to (T16). **`FOUND_WORDS`**: one plain draft line for a page that meets this ("I found an Assistant folder on Big Kahuna from before. Say hi to the Assistant and it will pick it up."), so a page press never ends in silence.
- **`own_disk_full()`**: `this_computer.own_disk_full(HOME)`.

### `where.py`: changed and added

- **`locate(arg)`**: with **one** set of records that could answer for a day folder, today's answer stands, unchanged. Only when **two or more** could answer does it choose among them, by the day folder's name and its place relative to the records folder as written inside the records (`session_was`), compared with `this_computer.name_key` and `same_place`, **never by the drive's mount path or letter** (so the same drive under another name still agrees). Among several that agree: the newest by the time written in its own marker (`settled.json`'s `when`, else the manifest's `finished`), else by the file's time (D19).
- **`where.drive_note(path)`**: `this_computer.drive_of(path)`, for a list that remembers where a backup is.
- **`where.today(path, drive=None)`**: where that folder is today: the path itself when it is there; else, when `drive` is a note and that drive is plugged in elsewhere, the same place on it; else `None`.

### `fresh.py`: added

- **`fresh.hold(reason)`**: a `with` block (or `hold()` / `release()`): while any hold is open, a page server does not start over for an update. The request that noticed the update is answered by the code already running; the server starts over when the last hold closes (or after ten minutes). For work in hand that a restart would forget (N17).

`finder.py`: no change planned.

### Names the code lanes promise each other

The code lanes build at the same time, so these are fixed here. Each caller uses the name guarded (use it when it is there, behave as today when it is not).

| Name | Lane that builds it | What it answers |
|---|---|---|
| `second_copy.not_in_place(root, studio)` | second | `(gone, total)` when it could look. **`None`** when the backup's list of files is unreadable or empty. Never `(0, 0)` for "can't tell". |
| `second_copy.join_in_hand(studio)` | second | `True` when a join or a rename of this backup is under way or was cut off; else `False`. |
| `second_copy.changed_in_place(root, studio, card=None)` | second | `{"saved_again": n, "damaged": n}`, or `None` when it can't tell (D8). |
| `night.photos_gone(...)` | copy | passes those answers on; an error is `None`, never `(0, 0)`. |
| `cards.load()` | job | the same shape as today; never raises. |
| `cards.state()` | job | `"ok"`, `"none"` (no list yet), `"prev"` (read from the version before), `"unreadable"`. |
| `cards.check(root, prefer=None)` | job | `(fingerprint, held)` as today; with the list unreadable it is `(fingerprint, None)` and `cards.state()` says why. |
| `cards.repoint(was, now)` | job | read, change, save under the card list's lock; the version before kept; never raises; returns how many rows moved. Needs no card in the reader. |
| `cards.same_card(stored, fresh)` | job | compares a stored card key with a fresh fingerprint **in the stored key's own form** (D9). |
| `edit_queue.update(change)` | kits | read, change, save `queue.json` under `queue.lock`; the page is rewritten after, outside the lock. |
| `sneak_peeks.preview_path(studio, shoot_id, file)` | bytes | where a first-look picture is, under the new name or the old one (N8). |
| `rename_shoot.standing(studio)` | rename | what still stands from a rename that was finished later (D12). |
| `reel_page.load_strict(kit)` | media | the reel record, or the earlier copy, or raises; `reel_page.load` answers as today (D14). |

**The lines `night.py` prints for the home page's job.** `backup_job.py` learns what `night.py` decided from the start of its printed lines. The starts live in one constant, `night.SAYS`, and `backup_job` keeps the same six strings (a check in the joined run holds the two equal).

| Outcome | The line starts with | Exit |
|---|---|---|
| This card is already backed up, photos in place | `This card is already safe` (unchanged, word for word) | 0 |
| This backup is finished and put away | `This backup is finished and settled` (unchanged) | 0 |
| Backed up, but copies on the drive are damaged (D8) | `This card was backed up, but` | 0, nothing put in the card list |
| The backup's list of files can't be read (D17) | `I can't tell whether this card is already backed up` | 2, nothing copied |
| A join or rename of that backup is half done (T34) | `A rename or join of this backup has to finish first` | 2, nothing copied |
| A folder on the card could not be read (D6) | `Keep the card: not everything on it could be read` | 0 at the end of the run; the card is not put in the card list |

---
## 3. The lanes

Each entry: the decision, the fix, the proof script, what must stay byte for byte the same, the price if any, and what it needs from another lane. An entry that spans lanes appears once, under the lane that owns most of it; the other lanes carry their part under "Halves from other lanes".

### Lane: foundation

Files: `this_computer.py`, `studio_file.py`, `where.py`, `fresh.py`, `finder.py`, new `record_file.py`. Everything in section 2 is this lane's to build, with these entries.

#### D4. From the chat, a backup, the photo drive or the Assistant folder can be put onto another memory card — FIX
- **Fix:** `studio_file.set_drive` refuses a memory card (`is_card`) with `CARD_WORDS`, so `set --drive`, `set --second`, the first backup's own choice and the report's options all refuse in the one place a drive is saved; `main()` prints the reason. `is_card` is the narrow test of section 2: the **top of the drive** looks like a card. A folder that only has a camera folder in it or above it part way down a drive, anything on the computer's own disk, a drive marked mine and a drive the Assistant already uses are never "a memory card" to it. A saved photo drive that has a stray camera folder at its top is never a dead stop: `night.py` in the chat asks the one yes-or-no question for it once (`card_like_in_use`), and a yes marks it mine. On a Mac the photo drive's own ID is saved beside its path (`keep_drive_facts`), and `drive_moved` says so when another drive is at that path today (route 4; see T8).
- **Proof:** `R/copy-core/verify/a1_repro.sh`, `R/computer-layer/verify/c2/repro_c2.py`, `R/gap-paths-that-stop-being-true/verify/p1_card_as_place.py`, `R/gap-what-people-are-told-to-do/verify/w4.sh`. The foundation's test also holds the other direction, on pretend drives: a camera folder inside Pictures, and one inside a shoot folder on a drive, leave `is_card` answering `None` for the folders beside them; a camera folder at a pretend drive's top answers that top; a saved drive with a stray camera folder at its top still backs up (one question in the chat, none from the home page).
- **Stays the same:** a real drive is saved exactly as today; on a PC the Studio File's bytes are unchanged. On a Mac it gains `session_label`, `session_id`, `session_rel` the next time a drive is saved or a backup passes its checks. The three places that ask `card_above` today ask it still.
- **Price:** a new refusal, only when the top of the drive named is a memory card. One yes-or-no question, once, in the chat, for someone whose saved photo drive has a camera folder at its top.
- **Needs:** copy (the backup's own check, before its test file), kits (where posts live, the Assistant folder), words.

#### D5. A second, blank memory card can be chosen as the photo drive unasked, and is offered for the second copy — PARTLY
- **Fix (the safe half):** `drives()` rows keep `maybe_card` as today (the computer itself names a card reader) and gain `blank_name` (called Untitled or NO NAME, nothing on it that looks like shoots, nobody has answered for it). In `choose_defaults`, a lone candidate that is `maybe_card` (as today) **or `blank_name`** gives the existing one yes-or-no question (`ask-sure`) instead of being chosen. A yes is remembered by the drive's ID with `mark_asked`, so it is asked once; that mark never makes a card a drive (section 2). For the second copy the list of drives stays as it is today: a drive the computer names as a card reader is shown with one plain line and one press to confirm (the second lane's half); a drive that is only blank by name is offered exactly as today.
- **Left:** asking about every small, empty drive (256 GB or smaller with nothing on it that looks like shoots). It would catch a blank card with a name of its own in a reader the Mac does not name, which this half still misses. It would also ask about every new small SSD, and today's 512 GB and 1 TB cards are bigger than the line anyway. Theirs; see section 4.
- **Proof:** `R/card-never-written/verify/a2_blank_card_chosen.py` (second copy: `a2b_second_copy_onto_blank_card.py`, `R/second-copy/verify/a10.sh`).
- **Stays the same:** one named drive is chosen with nothing asked, as today; the drives listed on Make a second copy.
- **Price:** one yes-or-no question, once ever, on a first backup when the only other thing plugged in is called Untitled or NO NAME, or sits in a card reader. One extra press, once, on Make a second copy for a drive that sits in a card reader.
- **Needs:** second (the panel's line and press, and its refusal without the press), words (the question's wording is already in `ask_words`).

#### D19. Two backups sharing a day-folder name: the second card's finishing steps run on the first card's records — FIX
- **Fix:** `where.locate` chooses among records only when two or more sets could answer for the day folder, and then by what is written inside the records (the day folder's name and its place beside the records folder), never by the drive's mount path or letter (section 2). So a settled card B is never answered with card A's records, and a drive that comes back under another name is still found.
- **Proof:** `R/sort-settle/verify/s8_two_backups_one_day_name.py`, then `s8b_already_safe_from_the_other_cards_records.py`. The foundation's test adds: one set of records, with the drive at another path and the day folder typed in other capitals, locates exactly as today.
- **Stays the same:** one backup per day name locates exactly as today, whatever the drive is called (`tests/` that settle and locate must not change).
- **Needs:** copy (never hand a new card a day name whose records folder already exists).

#### T5. A drive or folder with a DCIM folder at its top is treated as a memory card everywhere — PARTLY
- **Fix (the safe half):** a way out, and the reason said. After their yes (`studio_file.py set --mine "<drive>"`) that drive, known by its own ID, is a drive, camera folder or not: `is_card`, `card_for_place` (the three places that ask the old test), `cards_in()` (the lists of cards that are in), `drives()` (the list of drives to choose from) and `eject_card` all honour the mark. The mark is `drives.mine`, kept apart from D5's `drives.asked` (section 2), and is only accepted while the drive really has camera folders at its top. Where a drive is refused or left off a list because it looks like a card, `ask_words` and `cannot_use` say why in one plain draft line ("Big Kahuna has a camera folder (DCIM) at its top, so I'm treating it as a memory card. If it is your photo drive, say so.").
- **Left:** working out by itself that a big drive with a stray DCIM folder is not a card (by size, or "camera folders and little else"); a wrong guess the other way is a real card taken for a drive, which is the loss in D4 and D5. Also left: a camera folder dragged into Pictures on the computer's own disk still makes the three old places refuse a folder beside it, as today (the mark goes by a drive's ID and the computer's own disk has none). The new checks do not have this fault. Mending the old three means changing an answer today's tests and the second copy lean on; it is one line once someone has run it against them.
- **Proof:** `R/computer-layer/verify/c3/repro_c3.py`.
- **Stays the same:** every card is still a card; nothing is asked of anyone whose drive has no DCIM folder.
- **Needs:** job (`backup_popup.py`'s card list uses `cards_in`; `eject_card.is_card` keeps its own test and adds "and not mine"), media (`home.py`'s card list uses `cards_in`), words (when to offer the yes).

#### T6. The photo drive comes back under another name: earlier backups read as missing, the same card is copied again — PARTLY
- **Fix (the safe half):** from now on a drive is known by its own ID. `drive_today` and `follow_drive` let the saved photo drive be found under a new name and the Studio File follow it. `where.drive_note` and `where.today` let every list that remembers a backup's place find it on the same drive under another name. A row with no note gets one the next time its list is saved while the path is there (never on a plain read).
- **Left:** a list row written before this fix whose drive is never again seen at its old path. Nothing proves which drive it was, so nothing is guessed. Theirs: a "the drive is here now" answer in the chat.
- **Proof:** `R/gap-paths-that-stop-being-true/verify/p3_drive_back_under_another_path.py`.
- **Stays the same:** a drive at its usual path behaves exactly as today; a row's `folder` / path field keeps its meaning (the note is an extra field).
- **Needs:** job (`cards.py` sessions, Your backups), kits (`edit_queue.py` rows), rename (`join_shoots.py`'s list of other backups), media (`home_base.py`).

#### T8. On a Mac the saved photo drive is only a path: another drive at that path gets the backup — FIX
- **Fix:** the Mac half of `keep_drive_facts`, `learn_drive_facts`, `drive_today` and `drive_moved` (section 2). A different drive at the saved path stops the backup before anything is written, as a PC already does, with a Mac wording of ours ("The drive called Extreme SSD that is plugged in today is not the one your photos go on. Plug that one in. If this is your new drive, pick it again in the box, or tell the Assistant."). Two rules keep it from becoming a dead end. **"Can't tell" is never a stop:** when either drive's ID is missing or can't be read today, the answer is `"same"`, as today. **An explicit pick is their yes:** picking the drive in the home page box and pressing Start, or `set --drive` in the chat, always saves the drive's facts again, also when the path is the one already on file, so a new drive bought to replace the old one under the same name is taken on the first pick.
- **Proof:** `R/gap-paths-that-stop-being-true/verify/p2_path_names_another_drive.py`, `R/computer-layer/verify/c5/repro_c5.sh`. The foundation's test adds: after the stop, the same drive picked again is saved and the next start goes through; an ID that can't be read today is `"same"`.
- **Stays the same:** a Studio File with no ID on file (every one today) behaves as today until a backup has passed its checks once and learned the ID; a PC is untouched.
- **Price:** about a tenth of a second per backup (one question to the Mac about the drive, asked once per run); a new stop only when the drive at that path is positively a different drive and they have not picked it.
- **Needs:** copy (`night.py` calls `learn_drive_facts` and `follow_drive`), job (`backup_popup.py` Start, and `picked=True` when they chose the drive in this opening of the box).

#### T16. With the Assistant's home lost, a second "The Assistant" folder is made and everything built is listed nowhere — FIX
- **Fix:** `find_existing()`, `studio_file.py found` and `adopt()` (section 2): with no Studio File, the Assistant can look at the top of each plugged-in drive, say what it found ("an Assistant folder with 14 post kits and 9 backups on Big Kahuna") and, on their yes, use it. Nothing is adopted unasked. The look is only the top of each drive `drives()` lists and the folder names the Assistant itself uses: never a walk, never Time Machine or a network drive. A page that meets this (+ A new shoot, the box) says `FOUND_WORDS`, one plain line that sends them to the chat for the yes.
- **Proof:** `R/gap-assistant-home-full-disk-and-cleanups/verify/v_h2.py` (the hand way back it replaces: `v_h2b.py`).
- **Stays the same:** a brand-new photographer with nothing on their drives sees and is asked exactly what they are today.
- **Price:** one question, only for someone whose settings are gone and whose drive already holds the Assistant's work.
- **Needs:** kits (never make a second Assistant folder on a drive that has one; the scan that lists old backups), points (the box's line), words (when to run `found`).

#### T20. The Studio File is saved in place, and one that can't be read is taken for "no Studio File" — FIX
- **Fix:** `load`, `state`, `save`, `peek`, `Unreadable` and `CANT_READ` as in section 2. The file is saved whole with the version before kept; a reader in the instant of a save sees the old file or the new one, never an empty one; an unreadable file falls back to the version before and is never saved over.
- **Proof:** `R/computer-layer/verify/c1/repro_c1.py`, `R/backup-job/verify/a9.py`, `R/bring-older/verify/b1_studio_file.py` (`b1_race.py`), `R/every-delete/verify/a3_studio_file_ledger.py`, `R/gap-paths-that-stop-being-true/verify/p5_studio_file_cut_short.py`, `R/gap-update-mid-flight-and-old-records/verify/a2_studio_file_cut_short.py`, `R/gap-assistant-home-full-disk-and-cleanups/verify/v_h5.py`, `R/sort-settle/verify/s7_studio_file_unreadable.py`, `R/rename/verify/r8.py`, `R/join-report/verify/a8.py`.
- **Stays the same:** the bytes of `studio.json` and `studio-file.md` for the same settings. One new file beside them: `studio.prev.json`.
- **Needs:** every lane that treats "no Studio File" as a first-timer asks `studio_file.cant_read()` first (true when `state()` is `"unreadable"` or `"busy"`; where a half below says "when `state()` is `"unreadable"`", it means this): copy (`night.py`), job (`backup_job.ensure_naming`), sort and rename (never drop the folder pattern), kits (`posts.home`, `new_shoot`, `find_exports`, `edit_queue`), rename (`report_options.py`).

#### T22. The Mac's own disk is full: a backup copies everything, then stops with a Python error — FIX
- **Fix:** `this_computer.own_disk_full` and `studio_file.own_disk_full()` (section 2): one cheap question each command asks before it starts.
- **Proof:** `R/gap-assistant-home-full-disk-and-cleanups/verify/v_h3.py`.
- **Stays the same:** nothing is said or slowed when there is room.
- **Price:** a new stop, before anything is copied, when the computer's own disk has under 50 MB free.
- **Needs:** copy (`night.py`), job (`backup_job.start`, in place of "couldn't start, try again"), second, kits, points (each says the line instead of dying; each lane's section carries its half).

#### N3. Working out which drive to use writes a test file onto drives nobody has chosen — FIX
- **Fix:** `can_write(probe=False)` (with `this_computer.read_only`) and the `choose_defaults` rule in section 2: a look that writes nothing for every drive that is only being listed or asked about; the real test file only on the place about to be used, and never on a `maybe_card` or `blank_name` drive nobody has answered for.
- **Proof:** `R/computer-layer/verify/c4/repro_c4.py`, `R/card-never-written/verify/a4_write_test_before_asking.py`.
- **Stays the same:** the answers (`CHOSE`, `WOULD CHOOSE`, the questions, the skipped lines) for writable and read-only drives.

#### N17. A page server starts over for an update without asking whether work is in hand — FIX
- **Fix:** `fresh.hold` (section 2); `fresh.restart` waits for open holds, and the request that noticed the update is answered by the code already running.
- **Proof:** `R/computer-layer/verify/c8/repro_c8.py`.
- **Stays the same:** a server with nothing in hand starts over exactly as today.
- **Needs:** rename (`serve_report.py` holds while renames wait their turn).

#### N19. A drive's ID and "is it a card" answer are remembered per path for as long as a page server runs — FIX
- **Fix:** the remembered answers are kept per (path, device number, size) and for 60 seconds (section 2).
- **Proof:** `R/kit-points/verify/kp7.py` (`kp7b.py`), `R/computer-layer/verify/c6/repro_c6.py`.
- **Stays the same:** the answers themselves. **Price:** one more question to the Mac per drive per minute on a busy page.

#### N20. The Trash helper has two faults waiting for its first caller — LEAVE
- Nothing calls it today, the PC half can only be proven on a real PC, and the real Trash may not be touched in a test. See section 4.
- **Proof:** `R/computer-layer/verify/c9/repro_c9.py`.

#### N21. FAT32 and exFAT refuse a just-made accented name unless spelled exactly — LEAVE
- No step of the Assistant trips on it, and it clears when the drive is plugged in again. Nothing to fix. See section 4.
- **Proof:** `R/gap-fat32-names-and-file-times/verify/f8_matrix.py`, `f8_plugin.sh`, `f8_remount.py`.

#### N47. A page server whose plugin folder was removed by an update ends itself — LEAVE
- It comes back the moment they say anything, and a fix sits in the restart path every page leans on. See section 4.
- **Proof:** `R/gap-update-mid-flight-and-old-records/verify/a6_folder_removed_restart.py`.

#### Halves from other lanes
- **T2, T28 (copy):** `copy_times`, `locked_mark`, `clear_lock_mark`.
- **D7 (copy), N28 (kits):** `flush_drive`. **D7 (copy):** `read_past_memory`.
- **T32 (copy):** `file_limit`.
- **N18 (second):** `same_device`.
- **D21 (rename):** `same_entry`, `listing`. **T15, N15, N25:** `name_key`.
- **T19, T21, T38, T42, N29, N35, N40 and every "can't read is not empty" entry:** `record_file`.
- **N44 (kits):** `studio_file.peek()`.
- **T3 (copy):** `this_computer.MORE_RAW` and `MORE_VIDEO`, the one list every lane's photo kinds read.
- **N6 (sort):** nothing from this lane any more: the settle catches the computer's real refusal instead of asking `can_write`.

---

### Lane: copy

Files: `backup.py`, `night.py`, `index.py`, `groups.py`.

#### D6. A folder on the card that cannot be listed is skipped without a word — FIX
- **Fix:** in `backup.inventory`, give `os.walk` an `onerror` that records every folder it could not list (new `backup.inventory_full(root)` returning files, skipped and unlisted; `inventory` stays a two-value wrapper for its other callers). The filter for dot folders and the folders skipped on purpose runs **before** anything is recorded, so `.Trashes` and `.Spotlight-V100` on a card never raise it. An unlisted folder is told truthfully and **does not jam the backup**: the manifest gains `unlisted` (the folders, as the card names them), the line is at the top of the report ("I couldn't read the folder DCIM/101CANON on the card, so nothing in it was copied."), the headline is "Keep the card: not everything on it could be read", and nothing anywhere says "All N files" or safe to format. `backup.whole_records` answers no, so the card is never put in the card list and Eject stays refused. But the copy counts as finished for what it could read, so the shoots are sorted and shown, the way a sample backup's are. For "Back up a folder instead", a folder the computer will not list (the Photos library, a privacy-protected folder) is a named "left out, could not be read" line beside N1's, and the backup finishes.
- **Proof:** `R/backup-job/verify/a5.py`, `R/card-never-written/verify/a1_unlistable_folder.py` (`a1b_folder_drops_out_for_a_moment.py`), `R/gap-what-people-are-told-to-do/verify/w1.sh`. The lane's test adds: a folder backup with one unlistable folder inside is sorted and its report names the folder.
- **Stays the same:** a card that lists fully: the same manifest, report and exit code.
- **Price:** a backup that today says "All N files... safe to format" with a folder missing now says "Keep the card" and names the folder. Nothing that sorts today stops sorting.
- **Needs:** job (`cards.files_on` and the fingerprint, so a card listed only in part is never put in the card list; the home card's words), rename (the report's headline and line, from `unlisted`).

#### D7. The read-back that "verifies" each copy is answered from the Mac's memory — PARTLY
- **Fix (the safe half):** before the verdict is written, `backup.main` prints one line ("Making sure everything is written to Big Kahuna...") and calls `this_computer.flush_drive(dest)` once (and for a second destination), so a drive that is still holding data in its own cache has been told to write it before "safe to format" is said. A drive that refuses the full flush gets the ordinary one; it is never an error. Also build the real read-back, **switched off**: `READ_BACK_FROM_DRIVE = False` at the top of `backup.py`; when `True`, `copy_with_hash` writes and reads back with `read_past_memory` and a full flush between. The builder measures both costs (the flush after a large copy, and the real read-back) on a slow disk image and writes the numbers in the constant's note and in the lane's report.
- **Left:** switching the real read-back on (roughly doubles the copy time, since today's read-back costs almost nothing) or softening the report's "checked against the card, byte for byte". Both change what every backup looks like.
- **Proof:** `R/copy-core/verify/a2_repro.py`, `R/every-delete/verify/a4_readback_from_memory.py`, `R/card-never-written/verify/a5_readback_from_memory.py` (with the switch on, the changed bytes must be caught).
- **Stays the same:** with the switch off, every byte of the copy, the manifest and the report.
- **Price:** a wait at the end of a copy while the drive writes down what it was handed: a second or so on an SSD, possibly much longer after a full card onto a USB hard drive. Not measured yet; the builder's number goes in the lane's report, and the line printed before it keeps the home page's progress moving.
- **Needs:** foundation (`flush_drive`, `read_past_memory`), second (the same one flush before its copy is recorded as made). The kits lane's N28 is the same flush for copies into a post kit.

#### D8. "Already backed up" only checks that files with the right names exist — PARTLY
- **Fix (the safe half):** in `night.py`'s card-list branch, also ask `second_copy.changed_in_place` (the second lane's; the card is in at that moment). It tells two things apart. **Saved again by them** (the size differs and the file's time is later than the card's file: an edit saved in place, ordinary for a JPEG, DNG or TIFF shooter) is treated exactly as today: "This card is already safe". **Damaged** (the size differs and the time is the same as the card's file, or the copy is empty) is never called safe: our line ("This card was backed up, but 2 of its photos on your drive are damaged: they are not the size they were copied at, and nobody saved them. Say 'copy it again' for a fresh copy."), exit 0, nothing put in the card list.
- **Left:** copying the card again by itself; a "Check them again" button; one added true sentence when photos were saved again ("2 have been edited since"); and Nicole's "Done. Every photo checked." for a card that was already backed up and whose files were not read today.
- **Proof:** `R/backup-job/verify/a3.py`. The lane's test adds: a photo edited and saved in place still reads "already safe", word for word.
- **Stays the same:** an already backed-up card whose files are all there, at their sizes or saved again by the photographer: the same lines, word for word.
- **Needs:** second (`changed_in_place`), job (the home card's words for the damaged case), words (D3's answer for each case).

#### D13. Backing up a folder that holds iCloud stub files reports every file safe — FIX
- **Fix:** only the hidden stand-in files of older macOS are in question: a `.<name>.icloud` stub cannot be read as the photo. In `backup.inventory_full`, each such stub is counted as "a photo that is not on this computer", not as a hidden system file, and is not copied. Any such file is a line at the top of the report naming how many and the first few (the manifest's new `not_here` list), and the report never says "All N files". **A file the Mac only flags as kept in iCloud is read and copied exactly as today**: reading it makes the Mac fetch it, and the copy is checked like any other. Only if that read fails is the file named as not on this computer. The question is never asked at all when the source is a memory card.
- **Proof:** `R/gap-fat32-names-and-file-times/verify/f3_repro.sh`. The lane's test adds: a folder with a file flagged cloud-only (the tests' pretend flag) is copied whole and says "All N files".
- **Stays the same:** a folder with no `.icloud` stub file, including one in iCloud Drive on a current Mac; every memory card.
- **Needs:** kits (`posts.py`'s look, the same rule), library (`vault_points.py`), rename (the page shows the line from `not_here`).

#### D16. A backup that carries on after a cut-off trusts the size of every file it had already recorded — FIX
- **Fix:** in `backup.run_copy`, when the run is carrying on an unfinished copy (the manifest has no `finished`, or has problems), a file recorded as checked is read again and compared with its recorded fingerprint before it is counted, and the entry is marked `reread` (with the time) so a second Try again does not read it again. On a mismatch, whose file is it? If the copy's modified time still equals the card file's, nobody saved it: it is our own bad copy, so it is set aside beside the records (`_studio/set-aside/<its path>.studio-mismatch`, never deleted, never written over), the card's file is copied afresh, and the report says so. If the time differs, it is theirs (an edit saved since): it is left where it is and reported as "exists and differs", exactly as today, and T30's flag deals with it after their yes. A finished backup run a second time still skips every file on its size, as today.
- **Proof:** `R/copy-core/verify/a3_repro.sh`, `R/card-never-written/verify/a3_resume_trusts_size.py`, `R/interrupted/verify/v1_resume_trusts_size.py`, `R/gap-what-people-are-told-to-do/verify/w2.sh`. The lane's test adds: a copy they saved again since is not moved; a second retry reads nothing twice.
- **Stays the same:** a backup that was never cut off; a finished backup run again (skips all, rewrites nothing).
- **Price:** the first carrying-on after a stop, of any kind (a cut-off, or a problem such as one bad file on the card), reads once more what was already copied: a few minutes for half of a full card. Later retries read only what has not been read again.
- **Needs:** words (the "checked, not copied again" line is then true).

#### D17. When a finished backup's list of files cannot be read, the card is called already safe — FIX
- **Fix:** in `night.py` (the card-list branch and `folder_for`), read the held backup's manifest with `record_file.read` first (patient; the version before, `manifest.prev.json`, when the file is damaged). `second_copy.not_in_place` answering `None` (the list unreadable or empty) and `night.photos_gone` meeting an error are "can't tell", and "can't tell" is never "safe" **and never "copy the card again by itself"**: the run says our line ("I can't tell whether this card is already backed up: that backup's list of files can't be read right now. Nothing was copied. Say 'copy it again' for a fresh copy."), exits 2 and copies nothing. `night.py --again` is the way out and already exists. A join or rename half done is a different answer with its own line (T34, in this lane's halves).
- **Proof:** `R/copy-core/verify/a4_repro.sh`, `R/backup-job/verify/a6.py`, `R/second-copy/verify/a3.sh`, `R/interrupted/verify/v2_unreadable_manifest_already_safe.py`.
- **Stays the same:** a readable list with every photo in place: "This card is already safe", as today.
- **Price:** a new stop in that fault, where today the card is wrongly called safe. From the home page the card shows a problem with that line; the fresh copy is asked for in the chat.
- **Needs:** second (the three answers), job (the home card's line, from `night.SAYS`).

#### T2. A photo protected in the camera makes a locked copy, and the backup can never be sorted — FIX
- **Fix:** in `backup.copy_with_hash`, replace `shutil.copystat` with `this_computer.copy_times`: only the times are copied. A file that is locked on the card gets `"locked": true` on its manifest entry, so the mark is not lost.
- **Proof:** `R/copy-core/verify/a5_repro.sh`, `R/gap-fat32-names-and-file-times/verify/f1_repro.sh`, `R/changes-bytes/verify/c2.py`, `R/library-links/verify/L2/run_backup.py`, `R/library-links/verify/L1_locked.py`.
- **Stays the same:** the copy's bytes and times; every manifest entry of an unlocked file.
- **Price:** a photographer who uses Protect will find the copies on the drive no longer show as Locked in Finder (today those backups cannot be sorted at all). Someone who marks keepers with Protect and picks the locked files in another program loses that way of finding them on the copy; the report says how many were protected, not which (naming them is in section 4). The copies also get the ordinary permissions of a new file, not the card's; nothing reads those.
- **Needs:** foundation (`copy_times`, `locked_mark`), sort and bytes (backups already made with locked copies), kits and points (their copies), rename (the report's one line).

#### T3. Raw and video files of kinds the Assistant does not list are called "not photos" and hidden — PARTLY
- **Fix (the safe half):** the raw photo kinds the Assistant lacks join their shoot. There are several lists of "what is a photo" (`index.MEDIA` and `backup.MEDIA` here; `report_page.MEDIA`, which `shoot_report` also reads; `peek_sheets.PHOTO`; the home card's kinds; `pictures.RAW` and `previews.RAW`), so they are widened **together, from one tuple**, `this_computer.MORE_RAW` (section 2); no lane adds a kind of its own. `index.py` dates any of them the reader cannot date by the file's own time (as a HEIC already is, with `taken_from` saying so). **The condition:** this lane's test shows, on pretend files of those kinds, that the whole road (index, groups, previews, the contact sheet, the by-time picks, the sort, the report, the settle) leaves a file it cannot open with a blank picture and no error, on the Mac way and the PC way; the joined check runs it again with every lane in. A kind that fails is taken out of `MORE_RAW` by the lead, in that one place.
- **Left:** the video kinds `.mts` and `.m2ts` (`MORE_VIDEO` stays empty: stills, clip pages and turning cannot be proven on pretend files of those kinds); and where everything else from the card goes (the camera's own small files, voice memos): a folder they can see, or the hidden one as now.
- **Proof:** `R/copy-core/verify/a9_repro.sh` (`a9b_repro.sh`), `R/sort-settle/verify/s6_unlisted_kinds.py`. The proof runs through the report and the sort, not only the index: the report must never say of a file now in its shoot folder that it "isn't a photo".
- **Stays the same:** every kind already on a list: same index, same folders, same names.
- **Needs:** foundation (`MORE_RAW`), rename (`report_page.MEDIA`), bytes (`peek_sheets.PHOTO`), job (the home card's kinds), media (`pictures.RAW`, `previews.RAW`), sort (its "not a photo" words).

#### T15. A folder with an accented name, backed up to a drive that is not APFS, can never be sorted — FIX
- **Fix:** in `index.build`, look each listed file up in the manifest by `this_computer.name_key` (both sides), so a name the drive spells another way still finds its fingerprint; the index keeps the name as the drive lists it.
- **Proof:** `R/copy-core/verify/a8_repro.sh`, `R/gap-fat32-names-and-file-times/verify/f4_repro.sh`. The proof must run the whole road, since the steps after the sort compare exact names: sort, settle, `not_in_place`, one rename, one second copy, and the same card put in again (it must read "already safe", not be copied a second time).
- **Stays the same:** the index of any backup whose names have one spelling.
- **Needs:** sort (the same lookup where it reads the manifest). Second and rename each carry a half to build **if that whole-road run shows they fail**: compare by `this_computer.name_key` / `same_entry` in `second_copy._is_file_exactly` and `rename_shoot.on_disk`.

#### T19. The backup's own records are saved in place, so a stop at the wrong instant leaves one empty — FIX
- **Fix (this lane's part, (a) and the readers):** every `write_text(json.dumps(...))` of a record in `backup.py`, `night.py`, `index.py` and `groups.py` goes through `record_file.write_whole` with the same `indent`. **The per-file save during the copy never stops the copy:** it uses `sync=False, patient=False`; a save the drive or another program refuses at that instant (a virus checker or the home page's progress reader on a PC) is carried by the next file's save. Only the saves at the start of a run, about once a minute, and at the end are patient and may stop the run in plain words; those also keep the version before of the manifest. Every place that reads a record to decide something (`night.py`'s `another_card`, step 1, the sort check; `backup.main`; `index.build`) reads with `record_file.read`, uses the version before when the file is damaged, and on `Unreadable` says a plain line and exits 2 instead of a Python error.
- **Proof:** `R/copy-core/verify/a10_repro.sh` (`a10_killloop.py`), `R/every-delete/verify/a2_half_saved_records.py`, `R/interrupted/verify/v5_copy_cut_in_manifest_write.py` (`v5b_named_way_out.py`). The lane's test adds: with `manifest.json` held open by a second process on the PC route, the copy finishes.
- **Stays the same:** the bytes of `manifest.json`, `index.json`, `groups.json`, on a Mac and on a PC. One new file in a backup's records: `manifest.prev.json`.
- **Needs:** sort ((b), the settle and sort logs), rename ((c), the rename log and names).

#### T23. A backup can say Done while its shoots were never put on Your backups — FIX
- **Fix:** in `night.py`, check the result of the last step (`edit_queue.py register`); when it fails say so in plain words and exit 1 rather than "Done". A queue that is only busy at that moment (the kits lane's lock, N42) is not a failure: `register` waits its turn, and if it still cannot get in, `night.py` notes that the step is owed (`register_owed` in the backup's records), ends as it does today, and the next run that looks at this backup does it. Run the same step in the "already safe" branch and the "finishing the settle" branch, so a later look adds what was missed; **never under `--check`**, which only looks.
- **Proof:** `R/gap-assistant-home-full-disk-and-cleanups/verify/v_h4.py`.
- **Stays the same:** the lines of a backup whose last step works.

#### T28. A healthy file whose "archive" mark is off stops the copy at that file — FIX
- **Fix:** the same change as T2 (`copy_times` copies no marks and never raises), so a mark that can't be set is never a failed copy.
- **Proof:** `R/copy-core/verify/a6_repro.sh`, `R/gap-fat32-names-and-file-times/verify/f2_repro.sh`.
- **Stays the same:** as T2. **Needs:** kits (`posts.py`'s copy and its words).

#### T29. After a bad file stops the copy, removing it from the card makes the copy say all safe while the sort refuses — FIX
- **Fix:** in `backup.main`, after the copy, a manifest entry that is not checked and whose file is no longer on the card moves to a new list, `no_longer_on_card` (with its note), and out of `files`. **Only when the card's listing completed without an error** (the same flag D6 adds): a card that answered badly for a moment never has good files marked as gone; that run changes no labels and says the card could not be read fully. The report names it ("1 file that would not copy is no longer on the card."). The copy and the sorter then count the same files.
- **Proof:** `R/copy-core/verify/a7_repro.sh`.
- **Stays the same:** any manifest whose files are all still on the card.

#### T30. A backup that meets a changed copy says "check it by hand" for ever — FIX
- **Fix:** a new flag, `backup.py --set-aside-differing` (passed through by `night.py`): for each file recorded as "exists and differs", the file on the drive is moved to `_studio/set-aside/<its path>` (never deleted, checked by its identity after the move), the card's file is copied and checked, and both are named in the report. Run only after their yes.
- **Proof:** `R/gap-what-people-are-told-to-do/verify/w5.sh`.
- **Stays the same:** without the flag, exactly today's stop and words.
- **Price:** their changed file ends up in a set-aside folder; the report and the Assistant say where.
- **Needs:** words (what to ask, and the command).

#### T31. A folder with the backup's name that holds their own photos gets the card copied into it — FIX
- **Fix:** in `night.folder_for`, a folder of that name with no backup records is the backup's own only when it is empty, or holds nothing but `_studio` and `.studio-partial` files. Otherwise it is theirs: with no name given the card takes the next free name; with a name they gave it stops ("You already have a folder called 2026-12-22 Smith Wedding with files in it. Give this backup another name.").
- **Proof:** `R/copy-core/verify/a11_repro.sh`.
- **Stays the same:** a backup carrying on in its own half-made folder.
- **Price:** a new stop for a named chat backup that would land in a folder of theirs.

#### T32. A video clip over 4 GB can never be backed up to a FAT32 drive, and the words never say why — FIX
- **Fix:** in `night.preflight` and `backup.main`, compare the biggest file with `this_computer.file_limit(dest)`; when it will not fit, stop before anything is copied ("Extreme is formatted in a way that can't hold a file over 4 GB, and one clip on this card is 6 GB. Pick another drive.").
- **Proof:** `R/gap-fat32-names-and-file-times/verify/f5_repro.sh`.
- **Stays the same:** every drive with no such limit. **Needs:** foundation (`file_limit`), second (the same check).

#### T41. After a clip is turned, the "is this the same card?" check says it is a different card — FIX
- **Fix:** in `backup.not_this_card`, compare the card's file with the card's own fingerprint (`card_sha256` when the entry has one, else `sha256`).
- **Proof:** `R/changes-bytes/verify/c4.py`.
- **Stays the same:** every backup with no turned clip.

#### N1. "Back up a folder instead" skips linked folders, dot folders and `_studio`, and still says "All N files" — FIX
- **Fix:** `backup.inventory_full` also returns the folders it left out on purpose and any link that points nowhere. For a folder backup, the ones that could hold their files (linked folders, dot folders of their own) are kept in the manifest (`left_out`) and said in the report ("3 folders inside it were left out: ..."). The computer's own housekeeping folders (`.Spotlight-V100`, `.fseventsd`, `.Trashes`, `$RECYCLE.BIN` and the like) and the Assistant's own (`_studio`, `.studio`) are never named: they are not theirs. A link that points nowhere is a note, never a problem that repeats for ever.
- **Proof:** `R/copy-core/verify/a12_repro.sh`, `R/card-never-written/verify/a6_folder_leaves_out.py`. The lane's test adds: a folder backup taken from the top of a drive names none of the computer's own folders.
- **Stays the same:** every card; a folder with none of these. **Needs:** rename (the page shows the line).

#### N5. A file name of 241 characters or more stops a folder backup — FIX
- **Fix:** in `backup.copy_with_hash`, when the name plus `.studio-partial` would be too long for the drive, the scratch name is a short one of ours that still ends `.studio-partial`.
- **Proof:** `R/gap-fat32-names-and-file-times/verify/f6_repro.sh`.
- **Stays the same:** the scratch name of every shorter file (the home page's progress looks for that ending).

#### Halves from other lanes
- **D4 (foundation):** in `night.preflight`, ask `studio_file.is_card(dest)` (and of a second place) before the test file is written; stop with `CARD_WORDS`. In `backup.main`, the same before anything is made. `is_card` is the top-of-drive test, so a backup's own day folder and a hand-copied card folder never trip it. When `studio_file.card_like_in_use(dest)` answers (a saved drive with a stray camera folder at its top), a chat run asks the one question (`ASK is-this-the-drive`) once; a run started by the home page (`--by-time`) carries on as today.
- **D19 (foundation):** in `night.folder_for`, a day name whose records folder already exists in the hidden records (settled or not) is never handed to another card: take the next free name.
- **T8, T6 (foundation):** `night.py` asks `studio_file.drive_today` for the saved drive: `"elsewhere"` is followed (`follow_drive`, one plain line), `"other"` stops, `"same"` (which includes "can't tell") carries on; after the checks pass it calls `learn_drive_facts("session")`.
- **T20 (foundation):** `night.py` never runs the first backup's own choice when `studio_file.state()` is `"unreadable"`: it stops with `CANT_READ`.
- **T22 (foundation):** `night.py` asks `studio_file.own_disk_full()` first.
- **T4 (job):** during the read-back in `copy_with_hash`, tell the progress file every few seconds (a `beat` number in `Progress`), so reading counts as progress.
- **T21 (job):** in `night.py`, a look on the drive for a finished backup of this very card, **only when the card list cannot be trusted this run** (`cards.state()` is `"none"`, `"prev"` or `"unreadable"`, or the list is empty); with a good card list the path is exactly today's and nothing more is read. The look goes through at most the 20 newest finished backups in the place the card is going (`.studio/*/`), reading each one's small `card-key.json` note where it has one (written from now on by every backup: the card's key, file count and total size) and the big list only for one whose count and size match. A match needs all of: `backup.whole_records` true, a list of files that is not empty, nothing left uncopied, the same count and total size as the card before anything is hashed, `backup.not_this_card` passing, every photo in place, and the backup put away. Then it is put in the card list and called already safe. Under `--check` it only looks.
- **T33 (job):** `night.py` calls `backup_lock.note_waiting` as it exits for the Assistant's look (exit 4 or 7) and `backup_lock.clear_waiting` when it carries on. Guarded, so the lanes can build at once.
- **T34 (second):** at both places `night.py` asks whether a backup's photos are in place (`folder_for` and the card-list branch): when `second_copy.join_in_hand(studio)` is true, print the line from `night.SAYS` ("A rename or join of this backup has to finish first. Nothing was copied. Finish it, then say backup now."), exit 2, copy nothing. When the answer is `None` (can't tell), D17's line and exit 2; never a fresh copy. `photos_gone` stops turning an error into `(0, 0)`.
- **The lines for the home page (job):** the six outcomes in section 2's table are printed from one constant, `night.SAYS`; "This card is already safe" and "This backup is finished and settled" are unchanged, word for word.

---
### Lane: job

Files: `backup_job.py`, `backup_lock.py`, `backup_popup.py`, `backups_page.py`, `cards.py`, `eject_card.py`, `next_card.py`.

#### D9. A card with new photos can be taken for one already backed up when all its files are the same size — FIX
- **Fix:** `cards.fingerprint` also takes one hash over every file's path and size on the card (`listing`), kept **beside** the key, in the fingerprint and in the card list's row. **`cards.key()` stays exactly as it is**, so every card already in the list is found, and a job stopped before the update is still matched to its card. One new helper, `cards.same_card(stored, fresh)`, makes every comparison in the stored key's own form: when both sides have `listing` it must agree; when the stored side has none (saved by version 25 or earlier) the comparison is the old one, and then the names on the card are compared with the names in that backup's list of files before the card is called known. Any name the backup does not have means "not this backup". Every place that compares a stored key with a fresh one uses it: `cards.check`, T9's Try again, D18, `backup_popup.other_card_in`, the next-card note.
- **Proof:** `R/backup-job/verify/a4.py`. The lane's test adds a job record and a card list written by the code on `main`: Try again still knows its card, and no known card reads as unknown.
- **Stays the same:** every card already in the list is still known; `cards.json` rows already saved are not rewritten.
- **Price:** none worth saying (the listing is already read).

#### D18. A page backup that died before it copied anything can be shown as Done — FIX
- **Fix:** only on the road the finding is about: a job that **died without recording its own finish** (`backup_job.left_alone` and the card-list fallback in `facts_of`). There the fallback counts as Done only when the backup it names is inside the place this job was started for, was made from this job's card (`cards.same_card`), and its photos are in place (`second_copy.not_in_place` says none missing; `None` or a join in hand is "can't tell", never Done). Otherwise the job reads as a problem, with Try again. **A job whose own record reached done keeps its Done view exactly as today**, whatever is culled or renamed afterwards, and nothing new is read each time the home card is drawn.
- **Proof:** `R/backup-job/verify/a1.py`, `R/backup-job/verify/a2.py`. The lane's test adds: finish a backup, delete one photo from its shoot folder, and the home card still says her Done words.
- **Stays the same:** a job that finished: the same Done card, her words whole, also after they cull or rename.

#### T4. A page backup is stopped by its own watchdog while one very large file is read back — FIX
- **Fix:** in `backup_job.Job.progress`, a change in the progress file's `beat` (written by the copy while it reads a file back) counts as movement, so the five quiet minutes only run when nothing at all is happening. One draft line in `backup_job.OUR_WORDS` for the stop that remains: it says the chat's "backup now" will carry it on.
- **Proof:** `R/backup-job/verify/a7.py`, `R/two-at-once/verify/a1_watchdog.py`.
- **Stays the same:** the watchdog still stops a copy where neither side answers; the page's progress numbers.
- **Needs:** copy (the beat). Until copy lands, nothing changes.

#### T9. Try again with another card in the reader quietly starts a new backup — FIX
- **Fix:** in `backup_popup.again` (and `backup_job.start` when it resumes), fingerprint the card in the reader and compare it with the stopped job's `card_key` through `cards.same_card` (so a job stopped before this update still knows its card). When it is another card, start nothing and say so ("The card in the reader isn't the one whose backup stopped. Put that card back in and press Try again, or start a new backup for this one."). When the stopped job has no key (its list was cut short), carry on only if the half-made folder's own records match this card (`backup.not_this_card`).
- **Proof:** `R/backup-job/verify/a8.py`.
- **Stays the same:** Try again with the same card.
- **Price:** a new refusal, only with a different card in.

#### T21. If the Assistant forgets which cards it has backed up, the same card is copied again in full — FIX
- **Fix:** `cards.load` reads through `record_file.read` (a damaged list falls back to `cards.prev.json`, and is never taken for an empty one); it keeps its shape and never raises, and new `cards.state()` says how the list was read. `cards.save` and `cards.register` go through `record_file.update` under one lock, keeping the version before. New **`cards.repoint(was, now)`** moves a backup's rows to its new records folder under the same lock; it needs no card in the reader (`cards.register` fingerprints the card, so the settle cannot use it once the card is out) and never raises. When the list can't be read, `cards.check` answers `(fingerprint, None)` and `cards.state()` says `"unreadable"`; callers treat that as "not known, look on the drive", never as "known".
- **Proof:** `R/gap-assistant-home-full-disk-and-cleanups/verify/v_h1.py`, `R/backup-job/verify/a10.py`, `R/sort-settle/verify/s5_ledger_emptied.py`.
- **Stays the same:** the bytes of `cards.json` for the same list; what `cards.load()` and `cards.check()` hand their callers in `second_copy.py`, `report_options.py`, `edit_queue.py` and `settle.py`. One new file: `cards.prev.json`.
- **Price:** none on an ordinary backup. Only when the card list was lost or put back from its version before does the copy lane look through up to 20 past backups on the drive before it copies (seconds).
- **Needs:** copy (the look on the drive, only when `cards.state()` is not `"ok"`), sort (`settle.py` calls `cards.repoint`).

#### T33. A chat backup waiting for the Assistant's look is taken over by a backup started from the home page — FIX
- **Fix:** `backup_lock.note_waiting(studio, source)` writes a small note in the home (`backup-waiting.json`: the card's path and key, the backup's folder, when) and `clear_waiting` removes it; a note older than 30 minutes is ignored (the look takes a few minutes; after that the page finishes the backup itself, as it does today). `backup_job.start` and `backup_popup`'s Start read it: for the same card they start nothing and say our line ("This card's backup is waiting on the Assistant. Say 'backup now' to the Assistant and it will finish it."). Any conversation carries it on, so the line works when the first chat was closed.
- **Proof:** `R/two-at-once/verify/a3_chat_gap.py`.
- **Stays the same:** every start with no chat backup waiting.
- **Price:** a new refusal for up to 30 minutes after a chat backup stopped for its look and was never carried on; the line says how to carry on.
- **Needs:** copy (`night.py` writes and clears the note).

#### N2. With two cards in, Done says "safe to format your card" without saying which — FIX
- **Fix:** in `backup_popup`'s done view and `backups_page.py`'s Done bar, when more than one memory card is plugged in at that moment, add our line under hers naming the card that was backed up ("That is the card called EOS_DIGITAL. The other card has not been backed up."). When the page cannot tell whether the card in the slot is the one it backed up, it says so rather than assuming.
- **Proof:** `R/backup-job/verify/a11.py`, `R/card-never-written/verify/a7_cannot_tell_which_card.py`.
- **Stays the same:** one card in: her Done words, nothing added.

#### N7. A backup stopped by an update mid-run says "See the report" when no report was written — FIX
- **Fix:** in `backup_popup` (and the home card's words in `backup_job`), the See the report link is offered only when the report's file is there; otherwise only Try again.
- **Proof:** `R/gap-update-mid-flight-and-old-records/verify/a7_plugin_removed_mid_backup.py`.
- **Stays the same:** every stop that has a report.

#### Halves from other lanes
- **D6 (copy):** `cards.files_on` notes any folder it could not list; `cards.fingerprint` then returns `partial: true`, `cards.register` refuses a partial fingerprint, and `eject_card.backed_up` answers no for one. For a backup whose manifest has `unlisted`, the home card and the Done bar never say "Safe to format your card": they say the copy lane's line ("Keep the card: not everything on it could be read.") with See the report.
- **D8, D17, T34 (copy):** the home card's lines for the outcomes in section 2's table, read from `night.SAYS` (`backup_job.OUR_WORDS`). "Every photo checked" is never said for the damaged case, the can't-tell case or the join case; each uses the copy lane's line. The unchanged case, and a card whose photos were only saved again, keep today's words.
- **T5 (foundation):** `backup_popup.py`'s list of cards is `studio_file.cards_in()` (a drive marked mine is not a card to back up). `eject_card.is_card` keeps its own strict test (a drive of its own with DCIM at the top, never a folder on another drive) and only adds "and not marked mine".
- **T6 (foundation):** `cards.register` keeps `where.drive_note` with each session; `cards.check` and `backups_page.py` find a backup through `where.today`.
- **T8 (foundation):** `backup_popup`'s Start asks `studio_file.drive_today` and shows its words instead of starting when the state is `"other"` **and they did not pick the drive in this opening of the box**. When they did pick it, that is their yes: the place is saved with `picked=True` (the new drive's facts) and the backup starts.
- **T20 (foundation):** `backup_job.ensure_naming` leaves the Studio File alone when `state()` is `"unreadable"` and the box says `CANT_READ`.
- **T22 (foundation):** `backup_job.start` asks `own_disk_full()` and says that line.
- **D2 (second):** `backups_page.py` asks only `second_copy.status(studio, quick=True)` for each row (one look at the copy's top folders, remembered per drive for a minute; never the full names-and-sizes look, never the backup's whole list of files). It shows "Two copies" as today unless that says the drive is plugged in and none of the copy is there; then it shows the second lane's line.
- **T3 (copy):** the home card's own list of photo kinds adds `this_computer.MORE_RAW`.

---

### Lane: sort

Files: `sort.py`, `settle.py`.

#### T24. A settle that gets cut off can never finish once anything in the shoot folders has changed — FIX
- **Fix:** in `settle.finish`, a file on the log's identity list that is gone is recorded as a note ("deleted or moved since the backup": the same words the rename's finishing pass uses), not a problem; the computer's own housekeeping files (`this_computer.housekeeping_file`) are never on the list and never counted; a file that is there with a different identity is read in full: matching the backup's fingerprint passes, anything else is a note that it was saved again since. The settle then finishes and the notes go in `settled.json` and on the report.
- **Proof:** `R/sort-settle/verify/s1_settle_cut_off_then_changed.py` (`s1b_ds_store.py`).
- **Stays the same:** a settle that is not cut off, or cut off with nothing changed: the same moves, log and records.
- **Price:** none; a wrong "problem" becomes a truthful note.

#### T25. After one "both or neither exist" stop, a cut-off settle keeps saying STOP for ever — FIX
- **Fix:** in `settle.main`, each run starts its problem list afresh and keeps what earlier runs said under `earlier` in the log, so a run that does finish the moves ends clean. The settle takes the lock a rename takes (`join_shoots.held`) for its moves, so the two can never cross. That lock is **one for the whole computer** (`shoot-files.lock`), and a rename of any backup can hold it for minutes, so the settle waits its turn as a rename does (`rename_shoot.RENAME_WAIT`, 120 seconds). If the wait runs out, nothing has moved: the settle says a plain line and ends with exit 3 ("not now, run it again"; new for `settle.py`, and the builder checks that `night.py` passes it up as its own 3, which the home page's job and the chat's instructions already run again). A settle started by a job that already holds the lock passes `join_shoots.LOCK_HELD`, as Name your shoots does.
- **Proof:** `R/sort-settle/verify/s2_stop_sticks.py`, `R/gap-paths-that-stop-being-true/verify/p6_settle_cut_then_wrong_path.py`, `R/two-at-once/verify/a2_settle_vs_rename.py`. The lane's test adds: a settle that meets a rename of another backup waits and then finishes.
- **Stays the same:** a real standing problem is found again on every run and still stops it; a settle with no rename running takes the lock at once and is as fast as today.

#### T26. A sort that was cut off can never be finished once the folder naming has changed — FIX
- **Fix:** in `sort.py`, the finishing run takes its destinations from the plan already written in `sort-log.json` (and the naming noted in `started_as`), never from a new plan made with today's naming. A log from before version 9 that has no plan to read falls back to today's behaviour and says in plain words that the naming must be put back.
- **Proof:** `R/gap-update-mid-flight-and-old-records/verify/a1_sort_cutoff_naming_change.py`.
- **Stays the same:** a fresh sort; a cut-off sort finished with the naming unchanged.

#### T27. With shoot-named photos, a RAW and its JPEG that share one sidecar crash the sort after it has started moving — FIX
- **Fix:** in `sort.make_plan`, a sidecar is planned once in both naming modes (it travels with the first photo of its pair, as it does with camera names), and `check_plan` refuses any plan that names one source twice, before the first move.
- **Proof:** `R/sort-settle/verify/s3_shared_sidecar_shoot_names.py`.
- **Stays the same:** every plan with camera names (the default); shoot-named plans with no shared sidecar.

#### T49. Queue rows and an older-style post kit made while a backup was in its day folder are not followed when it is put away — FIX
- **Fix:** at the end of `settle.py`, after the records move, call `edit_queue.py follow-settle --from "<day folder>" --to "<records>"` (the kits lane's new command) and check its result; a failure is a plain line and a note in the settle log that the next run retries.
- **Proof:** `R/gap-update-mid-flight-and-old-records/verify/a3_left_together_then_settled.py`.
- **Stays the same:** a settle with no queue row pointing at the day folder.
- **Needs:** kits (`follow-settle`).

#### N6. If the place shoots move up into can't be written, the settle ends in a Python error — FIX
- **Fix:** no new gate (a look that writes nothing could be wrong the other way and refuse a settle that would have worked). The settle catches the computer's real refusal at its first move, before anything has moved, and says the plain line ("I can't write to Big Kahuna right now, so the shoots stay together in their backup folder. Nothing was moved."), exit 6, with the log saying nothing was started.
- **Proof:** `R/interrupted/verify/v8_settle_place_unwritable.py`.
- **Stays the same:** a settle into a writable place.

#### Halves from other lanes
- **T2 (copy):** in `sort.py`'s moves, a file the drive will not rename because it carries the lock mark is unlocked (`this_computer.clear_lock_mark`, only on the backup's own copy) and tried once more; if it still will not move, stop with plain words naming the photo, never a Python error. Works for backups made before the fix.
- **T3 (copy):** `sort.py`'s line for what it set aside says "files the Assistant doesn't know how to show" where it says "aren't a photo or a video clip" (ours); its own test for "is this a photo?" reads the index, so the new kinds follow by themselves.
- **T15 (copy):** where `sort.make_plan` looks a file up in the manifest, compare by `this_computer.name_key`.
- **T19 (copy), parts (b):** every in-place save of `settle-log.json`, `sort-log.json`, the manifest in `settle.finish`, and `settled.json` goes through `record_file.write_whole` (the log with `sync=False` between moves and synced at each phase); every read that decides something uses `record_file.read` and says a plain line on `Unreadable`. **These two logs are written before files move, so section 2's rule for such logs applies:** when the log can't be read the step stops with the plain line and nothing moved; it carries on from the version before only after checking where the files really are against it, and says so. Proof: `R/sort-settle/verify/s4_records_written_in_place.py`, `R/interrupted/verify/v3_settle_cut_in_record_write.py`, `R/two-at-once/verify/a6b_manifest_cut.py`.
- **T20 (foundation):** `sort.py` and `settle.py` stop with `studio_file.CANT_READ` when `state()` is `"unreadable"`, rather than sorting with no naming.
- **T21 (job):** `settle.py` re-points the card list through `cards.repoint(was, now)` (guarded: today's `cards.load()` / `cards.save()` when the function is not there yet). It is still a convenience: a failure is one plain line, never a failed settle.
- **D12 (rename):** `settle.gates` tells a rename that is half done from one that finished with a note (the rename lane's `rename_shoot.standing(studio)`).

---

### Lane: rename

Files: `rename_shoot.py`, `name_shoots.py`, `join_shoots.py`, `report_options.py`, `shoot_report.py`, `serve_report.py`, `report_page.py`, `first_look.py`.

#### D10. The one report for a shoot on several cards can say "safe to format" for a card whose copy never finished — FIX
- **Fix:** in `shoot_report.facts`, `all_good` also needs the card's manifest to say `finished` and not be a sample (the same test `report_page` uses for one card). `link` reads each manifest with `record_file.read` and says so when a card's backup is unfinished; the shoot's page shows that card as "Not finished: keep this card" (ours).
- **Proof:** `R/join-report/verify/a1.py`.
- **Stays the same:** a shoot whose cards all finished: the same page.

#### D12. A check that fails at the end of a rename is said once and then dropped — FIX
- **Fix:** in `rename_shoot.finish_unfinished`, a move finished later that fails its check keeps its problem in the log entry (`standing`) until a later run proves the file (identity or full read against the backup's fingerprint) or the photographer's own edit is recognised (the file was saved again: a note, not a problem). New `rename_shoot.standing(studio)` returns what still stands. `name_shoots.job_state` and the page say that line every time, never "All set" over it. A rename that finished with only notes no longer blocks a second copy.
- **Proof:** `R/rename/verify/r4.py` (`r4b.py`), `R/join-report/verify/a6.py`.
- **Stays the same:** a rename that is not cut off; a clean finish.
- **Needs:** second (its "is a rename unfinished?" check uses `standing`), sort (`settle.gates`).

#### D21. On a drive that tells capital letters apart, a rename that only changes capitals writes over a different file — FIX
- **Fix:** in `rename_shoot.case_twin` and wherever a "capitals only" rename is planned, ask the drive (`this_computer.same_entry`) instead of comparing spellings. When both spellings are separate files, it is a clash: stop before the first move, as any other name clash does. Each folder is listed **once per run** (`this_computer.listing`) and the answer for every file comes from that list, so a capitals-only File names Rename of 4,000 photos ("garcia" to "Garcia") lists the folder once, not 4,000 times.
- **Proof:** `R/rename/verify/r3.py`, `R/second-copy/verify/a12b.sh`.
- **Stays the same:** a capitals-only rename on an ordinary drive (Big Kahuna, APFS as shipped, exFAT), and how long it takes.
- **Needs:** second (the same test in its own renames on the second drive).

#### T13. File names Rename, and a join, leave other editing programs' sidecars behind under the old names — PARTLY
- **Fix (the safe half):** in `rename_shoot.plan_rename` (files) and `join_shoots.make_plan`, carry along every file in the shoot folder whose name is the photo's whole name plus one more ending (`IMG_4472.JPG.dop`, `IMG_4472.CR3.xmp`, `IMG_4472.CR3.pp3`), the same way the Assistant's own sidecars already travel: found from the folder's listing, checked by their own hash before and after. A join no longer refuses for them.
- **Left:** a button or command that gives a shoot's files their camera names back, and what to do with programs that keep edits in a folder of their own (Capture One).
- **Proof:** `R/rename/verify/r7.py`, `R/join-report/verify/a10.py`.
- **Stays the same:** a shoot with no such files: the same plan, log and names.

#### T18. One photo deleted while a join is half done jams that backup for good — FIX
- **Fix:** in `join_shoots.carry_out` and `look_again`, a source that is missing and is not at its destination either is recorded as culled ("deleted or moved since the backup") and the join carries on, as `rename_shoot`'s finishing pass already does.
- **Proof:** `R/join-report/verify/a5.py`.
- **Stays the same:** a join with every file present.

#### T35. When a cut-off rename is finished later, any folder that carries the new name is taken for the shoot's own — FIX
- **Fix:** in `rename_shoot.finish_unfinished`, the folder counts as moved only when the old folder is gone **and** the folder of the new name holds this shoot's files (at least one by identity or fingerprint). A finish that would mark every file gone is refused: stop, change nothing, say the plain line.
- **Proof:** `R/rename/verify/r2.py`, `R/join-report/verify/a2b.py`.
- **Stays the same:** finishing a rename that really was cut off after its folder moved.

#### T36. A folder rename the drive refuses can never be dropped — FIX
- **Fix:** a rename that failed before anything moved is recorded as `refused` in the log (with the reason), not as unfinished; `finish_unfinished` and `join_shoots.unfinished` skip a refused entry. The page says the plain reason once.
- **Proof:** `R/rename/verify/r5.py`.
- **Stays the same:** a rename cut off after a move is still finished first.

#### T37. If the join log cannot be read, a half-done join is forgotten and its photos are called deleted — FIX
- **Fix:** `join_shoots.read_json` for the log uses `record_file.read`: unreadable with no version before means stop, keep the file, say the plain line. `make_plan` refuses a new join while a "(joining)" folder is there. `write_json` keeps the version before.
- **Proof:** `R/join-report/verify/a4.py`.
- **Stays the same:** the join log's bytes; a join with a readable log.

#### N4. The report's page server is allowed to open a Finder window on the memory card — FIX
- **Fix:** in `serve_report.py`'s open routes, a folder that `studio_file.is_card` says is on a memory card is not on the list of folders it may open. `is_card` is the top-of-drive test: the backup's own folder on the photo drive opens as today whether or not it is sorted yet (an unsorted one holds the card's DCIM folder), and so does every folder on a photo drive the Assistant already uses.
- **Proof:** `R/card-never-written/verify/a8_open_route_allows_card.py`. The lane's test adds: Open photo folder still opens the folder of a backup that could not be sorted.
- **Stays the same:** every button on the report (none asks for the card).

#### N11. A dry run is not "touch nothing" — FIX
- **Fix:** `rename_shoot.work` and `join_shoots.join` with `dry` never call `finish_unfinished`; they say "a cut-off rename is waiting; a real run finishes it first" and show the plan. The rename's dry run also makes the "a copy is still running" check.
- **Proof:** `R/rename/verify/r6.py`, `R/join-report/verify/a11.py`, `R/gap-what-people-are-told-to-do/verify/w6.py`.
- **Stays the same:** a real run.

#### N12. A shoot name that starts with a dash ("-Kim") can never be saved — FIX
- **Fix:** `name_shoots.run_job` and `serve_report.Renames` pass the name as `--name=<name>` so it is never read as a switch; `rename_shoot.main` accepts it.
- **Proof:** `R/rename/verify/r9.py`.
- **Stays the same:** every other name.

#### N13. If the naming job's process dies while its rename is still running, a second rename can run beside it — FIX
- **Fix:** `name_shoots.job_running` and `being_made` also ask whether the rename lock (`join_shoots.held`, one for the whole computer) is taken, so a rename that outlived its starter still counts as running.
- **Proof:** `R/rename/verify/r10a.py`, `r10b.py`.
- **Stays the same:** one naming job at a time, as today.

#### N14. Linking another card while one card's drive is unplugged drops that card from the shoot's report — FIX
- **Fix:** `shoot_report.link` and `read(heal=True)` keep a card they cannot see today (marked "drive not plugged in"), and drop one only when asked (`unlink`).
- **Proof:** `R/join-report/verify/a7.py` (`a7p.py`).
- **Stays the same:** linking with every drive in.

#### N15. A shoot with an accented name can never be joined from the report's button on a Mac OS Extended drive — FIX
- **Fix:** `join_shoots.fold` and `named_like` compare by `this_computer.name_key`, and the "already a folder of that name" test asks the drive (`same_entry`).
- **Proof:** `R/join-report/verify/a9.py`.
- **Stays the same:** joins of unaccented names.

#### N16. A rename or join done while the Assistant's home cannot be saved leaves Your backups and the queue showing old names — FIX
- **Fix:** `rename_shoot` and `join_shoots.update_queue` note in their log when the queue could not be told (`queue_told: false`), and the next rename, join or `edit_queue.py register` for that backup tells it. Before the first move both ask `studio_file.own_disk_full()` and stop with that line when the home has no room.
- **Proof:** `R/gap-assistant-home-full-disk-and-cleanups/verify/v_h6.py`.
- **Stays the same:** a rename with the home writable.

#### Halves from other lanes
- **T19 (copy), part (c):** every in-place save of `rename-log.json`, `names.json`, and the index and shoots records in `rename_shoot.py` goes through `record_file.write_whole` with the same bytes, the log keeping its version before; readers use `record_file.read` and say a plain line on `Unreadable`. **The rename log and the join log are written before files move, so section 2's rule for such logs applies:** unreadable means stop with the plain line; the version before is used only after the files' real places have been checked against it. `name_shoots` never says "Nothing is lost. Press Save the names to try again" over an unreadable log: it says the log can't be read. Proof: `R/rename/verify/r1.py`, `R/join-report/verify/a3.py`, `R/interrupted/verify/v4_rename_cut_in_record_write.py`, `R/gap-update-mid-flight-and-old-records/verify/a5_rename_log_cut_short.py`.
- **T20 (foundation):** `rename_shoot`, `name_shoots` and `report_options` stop with `studio_file.CANT_READ` when `state()` is `"unreadable"`; `report_options` never saves over it.
- **T6 (foundation):** `join_shoots.listing` of other backups finds them through `where.today`.
- **N17 (foundation):** `serve_report.Renames` holds `fresh.hold("renames")` while renames wait their turn.
- **D6, D13, N1, T2, T29 (copy):** `report_page.py` shows the copy lane's new lines from the manifest (`unlisted`, with the headline "Keep the card: not everything on it could be read" in place of "safe to format", as a sample backup's headline is replaced today; `not_here`; `left_out`; how many photos were protected in the camera; `no_longer_on_card`), each only when its list is not empty. `shoot_report.py` treats a card with `unlisted` as not safe to format. Draft words in `report_page.OUR_V35`.
- **T3 (copy):** `report_page.MEDIA` (which `shoot_report` reads too) adds `this_computer.MORE_RAW`, so the report never says of a file that now sits in its shoot folder that it "isn't a photo or a video clip".
- **D2, D22, T1 (second):** `report_page.py` and `serve_report.py` show what `second_copy.status` says and never keep a "made" line of their own. One backup's report may ask for the full look (`quick=False`); it is that one backup's files only.
- **N8 (bytes):** every place that reads or moves a first-look picture finds it through `sneak_peeks.preview_path(studio, shoot_id, file)` (guarded: today's `sneak-peeks/<name>.jpg` when the function is not there): `rename_shoot.py`, `join_shoots.py`, `report_page.py`, `name_shoots.py` and `first_look.py`. A rename or a join carries a picture along from wherever it is. Proof: rename a shoot and join two after the pictures are made; the report shows every picture.
- **D16, T30 (copy):** `report_page.py` names anything in the manifest's `set_aside` list ("1 earlier copy that did not match was kept aside").
- **N42 (kits):** the three places in this lane that read, change and save the editing queue by themselves (`rename_shoot.update_queue`, `join_shoots.update_queue`, and `serve_report.py`'s Add to my editing queue) call `edit_queue.update(change)`, so a rename or a join finishing while a press lands on the queue page loses neither. Guarded: today's `edit_queue.load()` / `save()` when the function is not there yet.
- **T15 (copy):** only if the copy lane's whole-road run shows a rename refusing a shoot whose names the drive spells another way: `rename_shoot.on_disk` compares by `this_computer.name_key` / `same_entry`.
- **D5 (foundation):** `report_page.py`'s Make a second copy panel shows the second lane's one line and confirm press beside a drive in a card reader (`serve_report.py` passes the press on); words in `report_page.OUR_WORDS`.

---
### Lane: second

File: `second_copy.py`.

#### D2. Once a second copy is recorded as made, it is called made for good and can never be made again — PARTLY
- **Fix (the safe half):** `status(studio, quick=False)`, `has_second` and `preflight`. When the recorded second drive is plugged in (found by its ID, see T7), the copy is looked for **where the copy's own record says its files are**: its own layout (an older copy is in the card's layout) and its own current names (a copy that is behind on a rename has the old ones), never the photo drive's names. There are two looks. The **quick** one (`quick=True`: are the copy's own top folders there, one question each, remembered per drive for a minute) is all Your backups asks, for every row. The **full** one (names and sizes of that one backup's files) is made on that backup's own report and when Make a second copy is pressed. Three answers, three lines of ours: all there (made, as today); some missing ("3 of the 4,000 photos in your second copy on LaCie are no longer there." and Make a second copy copies just those); none there ("Your second copy is no longer on LaCie." and Make a second copy works again, on that drive or another). The old entry is kept in the record under `earlier`. With the drive not plugged in, a replacement is allowed only from the chat after a plain yes: `second_copy.py --replace-lost` (the old drive's entry is kept under `earlier`, never forgotten).
- **Left:** what Your backups says when the second drive is simply not plugged in ("Two copies", as today, or "Two copies (second drive not plugged in)"): that label is seen every day.
- **Proof:** `R/second-copy/verify/a2.sh`, `R/gap-update-mid-flight-and-old-records/verify/a4_two_copies_after_second_gone.py`. The lane's test adds: a copy in the card's layout and a copy behind on a rename both read "made"; Your backups with 40 backups reads no backup's list of files.
- **Stays the same:** a second copy that is on its drive; a second drive that is unplugged.
- **Price:** Your backups: one look at a few folder names per backup with a second copy, once a minute, while that drive is plugged in (well under a second in all). One backup's report: a look at that backup's file names on the second drive each time the report is built (a second or two for thousands of photos on a USB hard drive).
- **Needs:** job (`backups_page.py` asks the quick look only), rename (the report), words (when to offer `--replace-lost`).

#### D15. A second copy that stopped part way is carried on by trusting file sizes — FIX
- **Fix:** in `copy_all`, when the record says the earlier run did not end cleanly (no `finished`, or it stopped), every file already recorded as checked is read again against its fingerprint before it is skipped. A copy that fails its read-back is never left under the photo's real name: it is set aside (`set_aside_unchecked`, never deleted) and copied afresh.
- **Proof:** `R/second-copy/verify/a5.sh`.
- **Stays the same:** a second copy made in one go; a finished copy asked for again.
- **Price:** carrying on after a stop re-reads what was already copied (minutes).

#### D20. A file on the second drive that the copy did not make can be written over with no comparison — FIX
- **Fix:** the "not found on your drive" note records `"left": None` and `"ours": false` for that file. `backup.ours_to_redo` is only believed for a record that says a copy of ours was really started there; for any other record a file already at the destination is compared with the backup's fingerprint: identical is counted, different is a problem that names it and is never written over.
- **Proof:** `R/second-copy/verify/a1.sh` (`a1b.sh`).
- **Stays the same:** redoing the copy's own failed file.

#### D22. On a second drive that renumbers files, a copied file that failed its proof is flagged once and then forgotten — FIX
- **Fix:** in `align` and `proved`, a file that could not be proved marks its record not checked (`ok: false`, with the note). The copy is then not "done": `status` names the photo, the follow never says "every one checked", and Make a second copy re-copies that one file (the unproved one is set aside first).
- **Proof:** `R/second-copy/verify/a4.sh`.
- **Stays the same:** a follow on APFS, Mac OS Extended, exFAT or FAT32, where the path is never reached.

#### T1. A shoot they have already culled or edited cannot get a second copy that counts — PARTLY
- **Fix (the safe half):** the line for a photo that is no longer in its shoot folder says what is true and does not read like a loss ("1 photo has been deleted or moved from your drive since the backup, so there was nothing to copy. The other 10 are copied and checked."), in `second_copy.py`'s own words table.
- **Left:** whether such a copy counts as made ("Two copies ... of the 10 photos still on your drive"), and the same for a photo an editing program saved over. The entry says this one is theirs.
- **Proof:** `R/second-copy/verify/a9.sh`.
- **Stays the same:** what counts as made; every refusal.

#### T7. A second copy is known only by its drive's path — FIX
- **Fix:** `preflight` writes the second drive's own ID, name and the copy's place on that drive into `second-copy.json` (`drive`: from `this_computer.drive_of`). `status`, `copy_all`, `follow` and `behind_how` find the drive with `this_computer.drive_there` first, so a copy on "LaCie 1" is the same copy. A record with no ID learns it the first time the recorded path is there and holds the copy's recorded files. Before `align` renames a whole folder it requires that the copy's recorded files are in it (at least one by identity or fingerprint), so another drive of the same name is never touched.
- **Proof:** `R/gap-paths-that-stop-being-true/verify/p4_second_copy_drive_renamed.py`, `R/second-copy/verify/a8.sh`.
- **Stays the same:** a second drive at its usual path; the record's other fields.

#### T34. A backup started while a join is moving that backup's photos copies the whole card again — FIX
- **Fix:** three distinct answers, written in section 2's table so the copy and job lanes code against them. `not_in_place(root, studio)` returns `(gone, total)` when it could look, and **`None`** when the backup's list of files is unreadable or empty. New **`join_in_hand(studio)`** is `True` when the backup's join log or rename log shows one under way or cut off (`join_shoots.half_done`, `rename_shoot.standing`). While a join is in hand, `not_in_place` looks for each file at both its old and its planned place, so nothing is counted gone that is only half way. The callers (`night.py` in two places, `backup_job.facts_of`) say the join must finish first, or that they can't tell, and copy nothing.
- **Proof:** `R/two-at-once/verify/a6a_join_vs_backup.py`.
- **Stays the same:** the answer for a backup with no join in hand.
- **Needs:** copy (both call sites in `night.py`; its halves carry the lines), job (D18's caller).

#### T38. If the second copy's own record cannot be read, the copy disowns its folders — FIX
- **Fix:** `read_json` for `second-copy.json` uses `record_file.read`: unreadable falls back to the version before, then to the second drive's own copy of the record (`keep_mirror_record`); with none of those, stop with a plain line and write nothing. `write_whole` keeps the version before. `status` never says made from a record it could not read.
- **Proof:** `R/second-copy/verify/a6.sh`.
- **Stays the same:** the record's bytes.

#### T39. If the second drive drops out while the copy is taking new names, the copy's list of its own folders is emptied — FIX
- **Fix:** in `Names` and `align`, a folder is dropped from the copy's list only when the drive was listed successfully and the folder is truly not there; a listing that fails stops the follow with "the drive stopped answering" and the list as it was.
- **Proof:** `R/second-copy/verify/a7b.sh`.
- **Stays the same:** a follow with the drive in.

#### N18. Two volumes on one physical drive count as two places — PARTLY
- **Fix (the safe half):** in `preflight` and `offered_drives`, a place that `this_computer.same_device` says is the same physical drive as the photos (another partition) is refused and not offered ("That is the same drive as your photos, under a second name. A copy there would not be a second place.").
- **Left:** a disk image kept on the photo drive (it looks like a separate drive to the Mac); needs a real test.
- **Proof:** `R/second-copy/verify/a11.sh`.
- **Stays the same:** two separate drives; a PC (cannot tell yet).
- **Needs:** foundation (`same_device`).

#### Halves from other lanes
- **D5 (foundation):** `offered_drives` keeps today's list. A row gains `confirm: true` when `studio_file.drives()` says `maybe_card` (the computer itself names a card reader) and that drive is not marked asked or mine; the panel shows one plain line beside it ("LEXAR is in a card reader. Use it for your second copy only if it is a drive you never format.") and the press on it is their yes (`studio_file.mark_asked`). `preflight` refuses such a drive only while nobody has said yes, with that line. A drive whose top looks like a card is never listed and always refused, as today. A drive that is only called Untitled or NO NAME, or is small and empty, is offered and copied to exactly as today. Draft words in `second_copy.py`'s own table.
- **D7 (copy):** one `this_computer.flush_drive(place)` before the copy is recorded as made.
- **D8, D17 (copy):** new `changed_in_place(root, studio, card=None)`: of the backup's files that are a different size from the record, how many were **saved again** (the file's time is later than the card's file, or than the time on record when the card is out) and how many are **damaged** (the time is unchanged, or the file is empty); `None` when it can't tell. And `not_in_place` returns `None` for "can't tell" (T34 above), never `(0, 0)`.
- **D12 (rename):** the "is a rename unfinished?" check uses `rename_shoot.standing`, so a rename that finished with a note no longer blocks a second copy, and one that is half done still does.
- **D21 (rename):** `fold` and the capitals-only test in `align` ask the drive (`this_computer.same_entry`); two separate files stop the follow before the first move.
- **T22 (foundation):** `preflight` asks `own_disk_full()`.
- **T32 (copy):** `preflight` compares the biggest file with `this_computer.file_limit(place)` and says the drive is the reason.
- **T15 (copy):** only if the copy lane's whole-road run shows a second copy, or the "already safe" look, failing on a name the drive spells another way: `_is_file_exactly` compares by `this_computer.name_key` and asks the drive (`same_entry`).

---

### Lane: bytes

Files: `clips.py`, `sneak_peeks.py`, `peek_sheets.py`.

#### D11. Finishing a cut-off clip turn, or undoing one, writes 36 bytes before proving — FIX
- **Fix:** in `clips.apply_rotations` (and the undo), prove first, write second, **with the one full read the step already makes moved in front of the write**: the file must be the recorded size, and one read (`_hash_two`) must show it is the card's file apart from those 36 bytes (or, for an undo, the turned file exactly); the same pass gives the fingerprint the file will have afterwards. If not, write nothing and mark the clip "left", with the reason. Then the 36 bytes are written and only those 36 are read back; if they ever do not match, the 36 bytes read just before are put back and the clip is marked "left". The project's own test for "a clip changed since" gets a case whose bytes differ from what would be written.
- **Proof:** `R/changes-bytes/verify/c1_undo.py` (`c1_resume.py`), `R/every-delete/verify/a1_clip_turn.py`.
- **Stays the same:** a turned clip's bytes, the log and the manifest for a clip that passes.
- **Price:** none: one full read of each sideways clip, as today, now before the write instead of after it. (The first plan read each clip twice; a long ceremony clip is tens of GB, and the second read would have added minutes of silence to a home-page backup.)

#### T40. When a clip fails its proof during turning, it has already been changed — FIX
- **Fix:** D11's order makes this unreachable for new runs. For a log left by the old order (a clip marked "written" that fails its proof), the next run reads the file, and when it is the card's file apart from the 36 bytes it finishes or undoes it properly; otherwise it marks the clip "left" and says so. The step is never marked finished while any clip is half way, and `--undo` never marks it finished either.
- **Proof:** `R/changes-bytes/verify/c3.py` (`c3b.py`).
- **Stays the same:** as D11.

#### T42. If the clip-turning log cannot be read, it is taken as "no log" and written over — FIX
- **Fix:** `clips.rotations` reads with `record_file.read`; unreadable with no version before stops the step with a plain line and keeps the file. `_save_json` becomes `record_file.write_whole(prev=True)`. A lost log is rebuilt from the manifest, which still holds each turned clip's two fingerprints (`sha256` and `card_sha256`).
- **Proof:** `R/changes-bytes/verify/c5.py`.
- **Stays the same:** the log's bytes.

#### N8. First-look pictures are named by the photo's name alone — PARTLY
- **Fix (the safe half):** `sneak_peeks.py` writes a shoot's first-look pictures under that shoot's own folder (`_studio/sneak-peeks/<shoot id>/<name>`) when two shoots of the backup share a photo name; otherwise exactly where they go today. New `sneak_peeks.preview_path(studio, shoot_id, file)` is the one way to find a picture, under the new name or the old, for every script that reads or moves one.
- **Left:** the four weak spots in the switched-off Lightroom keyword code (`MARK_IN_LIGHTROOM = False`): to be fixed before it is ever switched back on.
- **Proof:** `R/changes-bytes/verify/c8.py`.
- **Stays the same:** every backup whose shoots do not share a photo name.
- **Needs:** rename (`rename_shoot.py`, `join_shoots.py`, `report_page.py`, `name_shoots.py` and `first_look.py` find pictures through `preview_path`), media (`client_note.py`, the same).

#### N9. A clip can be turned on a guess, and the only undo is every clip at once — PARTLY
- **Fix (the safe half):** `clips.py rotate --undo --only "<clip>"` puts one clip back, with the same proof as the full undo.
- **Left:** whether a clip should be turned on a guess at all (a person lying down, or the turn borrowed from the clip beside it). Needs real footage to judge.
- **Proof:** `R/changes-bytes/verify/c6.py`.
- **Stays the same:** which clips are turned.
- **Needs:** words (how the Assistant undoes one clip).

#### N10. The clip-turning step takes no lock and follows a link — FIX
- **Fix:** `clips.py rotate` takes the rename lock (`join_shoots.held`, one for the whole computer; imported inside the function, since `join_shoots` imports `clips` at its top) for its run, and waits its turn as a rename does (`RENAME_WAIT`). If a rename of some backup still has it when the wait runs out, turning is **skipped for this run with one plain line and the backup carries on**; it is never a stopped backup. The log notes the clips as owed, and the next run that finds them owed turns them, if the builder shows on pretend clips that a turn after the sort is proven the same way; otherwise they stay as the camera wrote them and the report's line says how many were left. A run started by a job that already holds the lock passes `LOCK_HELD`. A clip that is a link is never written (checked with `lstat` beside the existing second-name guard) and is marked "left".
- **Proof:** `R/changes-bytes/verify/c7_race.py`, `c7_symlink.py`.
- **Stays the same:** a turn run by the backup itself, with nothing else running.

#### Halves from other lanes
- **T2 (copy):** `clips.apply_rotations` clears the lock mark on the backup's own copy of a clip before it writes (`this_computer.clear_lock_mark`) and says a plain line if the drive still refuses, never a Python error.
- **T19 (copy):** `peek_sheets.py` and `sneak_peeks.py` save their records (`peek-sheets.json`, `sneak-peeks.json`, `picks-log.json`) through `record_file.write_whole` with the same bytes.
- **T19 (copy):** `clip-rotations.json` is written before bytes change, so section 2's rule for such logs applies to T42: unreadable means stop; the version before only after the clips themselves have been checked against it.
- **T3 (copy):** `peek_sheets.PHOTO` adds `this_computer.MORE_RAW`; `clips.VIDEO` is unchanged (`MORE_VIDEO` is empty).

---

### Lane: points

Files: `kit_points.py`, `new_kit_box.py`, `new_kit_box_js.py`.

#### T11. Find my photos says "Found" for files that only share a name — PARTLY
- **Fix (the safe half):** nothing that changes what a press does today. Before `kit_points.find` or `accept_changed` (Use the new versions) changes a point, the point it replaces is kept in the record (`was`), and new `kit_points.py back "<kit>"` puts the last press back. And the words become true: a file taken on its name alone (another size) is never counted under "Found"; the line says what happened ("3 files here have the same names as photos in this post kit but are a different size. I've taken them as saved again. If they are different photos, tell the Assistant and it will put this back.").
- **Left:** whether a same-named file of another size should be taken at all, and on what proof. The first plan's rule (take it only when the date the photo was taken matches) cannot be applied: the old file is the one that is missing, and a point keeps its place, size, time and first megabyte, not a date taken. Already on their list from version 22. Also left: showing the old and new pictures side by side and asking.
- **Proof:** `R/kit-points/verify/kp1.py` (the fixed behaviour is the true words and the way back; the adoption itself still happens).
- **Stays the same:** which files Find my photos takes, by name, size and first megabyte or by name alone, exactly as today.
- **Needs:** words (how the Assistant undoes a press).

#### T12. A post kit can point straight at photos on a memory card — LEAVE
- This is hole 32 on the owners' own list of flow holes, marked for discussion, and its fix is a choice between two things a photographer would see: refuse the press ("back the card up first"), or allow it with a plain warning that formatting the card empties the post kit. No page refuses this today, so it is not a missing guard in a chat command; it would turn a press that works into a refusal on three pages. See section 4.
- If they choose the refusal, it is built on `studio_file.is_card` (the top-of-drive test, never the folder walk, so photos in a hand-copied card folder on their own drive can still be chosen), in `new_kit_box.py`, `kit_points.find` / `point` and `vault_points`, and the line names what to do next on the page.
- **Proof:** `R/kit-points/verify/kp4.py`, `R/library-links/verify/L6_card.py`.

#### T43. A pointing kit whose record is missing, or unreadable with its earlier copy, is dead until repaired by hand — FIX
- **Fix:** in `kit_points.load` / `_state`, a good earlier copy is used when the main file is missing as well as when it is damaged. New `kit_points.py repair "<kit>"`: when both are bad, rebuild the record from the kit's numbered list (`sheet.json`, which carries each photo's number and where it was), keeping every number; anything it cannot place is listed, never guessed. The bad files are set aside, never deleted.
- **Proof:** `R/kit-points/verify/kp2.py`.
- **Stays the same:** a kit whose record reads.
- **Needs:** words (the Assistant's instruction for that page line).

#### T44. If the kit's drive drops out for an instant as an Add starts, the record starts again at photo 1 — FIX
- **Fix:** in `kit_points._for_write` / `point`, the record is read again under the lock just before saving; a record that should be there (`_should_be_there`) and is not stops the add with the existing plain line. A new photo never takes a number that the numbered list, or the record's `next`, already used.
- **Proof:** `R/kit-points/verify/kp3.py`.
- **Stays the same:** an add with the drive steady.

#### T51. A post kit copy cut off by a restart is treated as still running while another program has the old job's number — FIX
- **Fix:** the box's job in `new_kit_box.py` holds a real lock file for its run (`this_computer.try_lock`, let go by the computer when the job dies), and its record says so (`lock: true`); "is it still running?" asks the lock, not the number. **A job record with no lock mark was started by an older version** (an update can land mid-job) and is judged the old way, by its number, so a job that is really running is never taken for dead and finished a second time beside itself.
- **Proof:** `R/gap-assistant-home-full-disk-and-cleanups/verify/v_h7.py`. The lane's test adds a job record written by the code on `main` with its process alive: it reads as running.
- **Stays the same:** a job that is running; the job's record apart from the one new field.
- **Needs:** kits (the same in `new_shoot.py`).

#### N22. A box run left waiting for a file is finished later with whatever file is at that path — FIX
- **Fix:** in `new_kit_box.py`'s finishing of a logged run, each waiting file must still be the one that was chosen (size, time and first megabyte noted in the log when it was chosen); a different file is marked "changed" and left out, with a line. Only a run of the same kit finishes it. A waiting file logged by an older version has no such facts noted: it is finished exactly as today.
- **Proof:** `R/kit-points/verify/kp5.py`.
- **Stays the same:** a waiting run whose files are as chosen; a run logged before this version.

#### N23. The check before full-size files are used trusts size and whole-second time — FIX
- **Fix:** in `kit_points.check` / `file_of` at the moment a full-size file is about to be used (Make my reel, Save slides, Save stories), also compare the first megabyte (`_same_head`) with the point's. A mismatch is "changed", as any saved-again photo is.
- **Proof:** `R/kit-points/verify/kp6.py`, `R/library-links/verify/L4_changed.py`.
- **Stays the same:** pages that only look (no extra read there).
- **Price:** one megabyte read per photo at Make time (well under a second for a reel).
- **Needs:** library (`vault_points.use`).

#### N24. When a kit's damaged record falls back to the earlier copy, a video added in the last save vanishes without a word — FIX
- **Fix:** when `kit_points.load` falls back, it compares what the earlier copy holds with the kit's numbered list and video list and keeps a note in the record's state (`fell_back`: what is missing). The kit page and the chat say it once ("This post kit's list was repaired from an earlier copy. 1 video you added last isn't in it: add it again.").
- **Proof:** `R/kit-points/verify/kp8.py`.
- **Stays the same:** a kit whose record reads.

#### N25. A move the Assistant makes is followed only when the old place matches letter for letter — FIX
- **Fix:** in `kit_points._moved_keeping` / `follow`, compare places with `this_computer.name_key` on both sides.
- **Proof:** `R/kit-points/verify/kp9.py`.
- **Stays the same:** every move already followed.

#### Halves from other lanes
- **T2 (copy):** where `new_kit_box.py` copies a file itself, only times are copied (`this_computer.copy_times`); a locked library file never leaves a locked half-copy: its part file is unlocked and removed on failure, and the other ticked photos carry on.
- **T22 (foundation):** the box asks `own_disk_full()` before its tray and staging are made.
- **T16 (foundation):** when the box would make an Assistant folder and `studio_file.find_existing()` shows one already on a plugged-in drive, it makes nothing and says `studio_file.FOUND_WORDS`.
- **T19 (copy):** `box-adds.json` is written before files are copied or pointed at, so section 2's rule for such logs applies to it.
- **T46 (kits):** `kit_points.relist` is unchanged; it already owns the numbers of a pointing kit.

---

### Lane: library

Files: `vault.py`, `vault_points.py`, `vault_page.py`, `library_page.py`, `single_posts.py`, `one_video.py`.

#### T50. After the clock changes, every library photo on a FAT32 drive reads "changed since you added it" — FIX
- **Fix:** in `vault_points._where_now` / `where`, when the size is the same and only the time differs, compare the first megabyte (`head_hash`) with the point's; the same means unchanged, and the point's time is brought up to date at the next save. This is the second check pointing post kits already have.
- **Proof:** `R/gap-fat32-names-and-file-times/verify/f7_repro.sh`.
- **Stays the same:** a photo that really was saved again still reads "changed".
- **Price:** one megabyte read per photo whose time moved.

#### N26. If the Single posts kit's record can't be read for a moment, a second kit "Single posts 2" is made — FIX
- **Fix:** in `single_posts.standing_kit` / `standing_kits`, a folder that carries the standing kit's mark, or is named for it and has a record that is there and can't be read, is the standing kit: wait and read again, then stop with a plain line. A second one is made only when no such folder exists.
- **Proof:** `R/library-links/verify/L3_second_kit.py`.
- **Stays the same:** the first Single posts kit is made exactly as today.

#### N27. A library file, song or talking video brought in on the same drive is their own file under a second name — LEAVE
- Already on the owners' list since version 13 (links or copies). See section 4.
- **Proof:** `R/library-links/verify/L5_same_file.py`, `R/every-delete/verify/a5_link_or_copy.py`.

#### Halves from other lanes
- **D13 (copy):** `vault_points.point` already asks about iCloud; it also counts a hidden `.name.icloud` stub as a photo that is not on this computer, never as nothing.
- **N23 (points):** `vault_points.use` compares the first megabyte before a full-size file is used.
- **T2 (copy):** where `single_posts.py` / `library_page.link_into` falls back to a copy, a locked file's failed half-copy is unlocked and removed, and the rest carry on.

---
### Lane: kits

Files: `posts.py`, `new_shoot.py`, `kit.py`, `arrange.py`, `canva_kit.py`, `find_exports.py`, `edit_queue.py`, `bring_older.py`, `bring_older_designs.py`.

#### D1. The drop box's closing line says "clear it out whenever you like" when things in it were never copied — FIX
- **Fix:** in `posts.sorted_words` and the look's "already copied" line, "clear it out whenever you like" is said only when every file in the drop box (packages such as a Photos library counted as one thing) has a copy whose fingerprint is in the log and whose copy is still there at that size. Otherwise the line ends by naming what is still only in the drop box ("Still only in the drop box: 14 photos from another shoot, 1 Photoshop file, 1 RAW file, a Photos library. Keep those."), and never says clear it.
- **Proof:** `R/gap-what-people-are-told-to-do/verify/w3.sh` (`w3b.sh`).
- **Stays the same:** the line when everything dropped was copied and checked.
- **Needs:** words (`parts/photos-in.md`'s sample line).

#### D23. A cut-off drop-box sort is called done for copies that were never read back — FIX
- **Fix:** in `posts.finish_unfinished`, a copy is marked done only with a fingerprint: the source is read and compared, or, with the source gone, the copy's own hash equals the one the log wrote when it was first copied. A copy with neither stays not done, and the closing words say plainly which copies could not be checked and that the originals are not in the drop box any more; the "Every copy was checked" and "still in the drop box" sentences are said only when true.
- **Proof:** `R/kit-copies/verify/a1b_a2_cutoff.py`.
- **Stays the same:** a sort that runs through; a cut-off sort finished with the drop box as it was.

#### D24. A leftover partial name is written through into a file they have since moved — FIX
- **Fix:** in `posts.copy_checked`, before writing to `<name>.studio-partial`, any leftover of exactly that name is taken away first (only the name is removed: when it is a second name for a file they moved, their file keeps its contents under its other name); and when the real name is there and the leftover is its twin (`this_computer.same_file_twice`), the leftover name is dropped (`drop_old_name`). The new copy is always a new file.
- **Proof:** `R/computer-layer/verify/c7/repro_c7.py`.
- **Stays the same:** every copy with no leftover.

#### T10. Picking the same export folder again from the chat pours new photos into the first shoot's kit — FIX
- **Fix:** in `new_shoot.make`, when `earlier_run` finds the folder was used before, each same-named photo is compared with what was copied (size, then fingerprint) before it is skipped. If any differ, or there are names the kit does not have, nothing is copied: it stops and prints the two choices for the Assistant to ask ("new edits of the same shoot" runs again with `--add`; "a different shoot" runs with `--name`).
- **Proof:** `R/kit-copies/verify/a3_same_folder.py`.
- **Stays the same:** picking the same, unchanged folder again goes back to its shoot, as today; the page's box (it points) is untouched.
- **Price:** a second pick of a folder reads its photos once to compare; one question when they differ.
- **Needs:** words.

#### T45. One photo that "did not match" in a drop-box sort can never be brought in — FIX
- **Fix:** in `posts.plan`, destination names are compared the way the drive compares them (`this_computer.name_key`, capitals folded), so two photos whose names differ only in capitals get two names (the second takes a free name, "-2" before its ending). A retry under another name reuses the copies already checked instead of copying the shoot again.
- **Proof:** `R/kit-copies/verify/a1_twins.py`.
- **Stays the same:** every drop with no such twins.

#### T46. A post kit's photos are numbered again from 1 when its numbered list can't be read — FIX
- **Fix:** in `kit.py`'s `sheet` command, `sheet.json` is looked at with `record_file.look` first: there and unreadable means stop ("This post kit's photo list can't be read right now. Nothing was renumbered."), exit 2, and the version before (`sheet.prev.json`, now kept at every re-list) is offered. `bring_older.py`'s `Numbers` does the same instead of numbering afresh.
- **Proof:** `R/gap-reel-media-files/verify/m7_repro.py`, `R/bring-older/verify/b2_renumber.py`.
- **Stays the same:** a first list (no file) numbers from 1; a readable list keeps every number.
- **Needs:** media (`reel.py sheet` refuses an unreadable `--before`).

#### T47. A Make posts press cut off between making the kit's folder and writing its record leaves that shoot refused — FIX
- **Fix:** in `kit.py`'s start-from-a-backup, a folder of that name that is completely empty (or holds only an empty `.kit`) is an unfinished kit of ours and is finished; any other folder is refused as today.
- **Proof:** `R/bring-older/verify/b6_cut_off_kit.py`.
- **Stays the same:** the refusal for a folder with anything in it.

#### T48. Renaming the Your Content folder by hand makes the Assistant quietly start an empty one — FIX
- **Fix:** in `posts.need_home` and `new_shoot.ensure_home`, when the Assistant folder is there, Your Content is not, and the Assistant's own records **in this home, for this Assistant folder** name post kits (the new-shoots log kept in that folder, and rows of the posting queue and the kit archive whose kits were in that very folder), nothing is made: stop and say so ("Your post kits folder, Your Content, isn't where it was inside The Assistant. If you renamed or moved it, put it back, or tell the Assistant where it is.").
- **Proof:** `R/gap-paths-that-stop-being-true/verify/p7_your_content_renamed.py`.
- **Stays the same:** a first-timer with no kits gets the folder made as today; the old "Content" and "Your content" spellings are still renamed in place.
- **Price:** a new stop, only when the folder vanished and kits are on record for that folder. Someone who moved their content somewhere else on purpose and told the Assistant (the Studio File names the new place) is not stopped.

#### N28. Copies into a post kit are read back with nothing flushed first — PARTLY
- **Fix (the safe half):** `posts.do_sort`, `posts.bring` and `new_shoot.make` call `this_computer.flush_drive` once before they say done (the same one flush the backup makes under D7).
- **Left:** reading a copy again later, or a real from-the-drive read-back (the same choice as D7).
- **Proof:** `R/kit-copies/verify/a4_count_fsync.py`, `a4_never_reread.py`.
- **Stays the same:** the copies. **Price:** a short wait at the end while the drive writes down what it was handed (see D7's price).

#### N29. The drop log, the new-shoots log and a picker's saved order are read as empty when they can't be read — FIX
- **Fix:** `posts.read_log` / `write_log`, `new_shoot.read_log` / `write_log` and `arrange.py`'s saved order use `record_file.read` and `record_file.write_whole(prev=True)`: unreadable falls back to the version before, and with none the command stops in plain words rather than saving over it.
- **Proof:** `R/kit-copies/verify/a5_record_file.py` (`a5_inproc.py`, `a5_locked.py`).
- **Stays the same:** the bytes of each record.

#### N30. A fresh Canva export, or a new carousel order, moves their own files into a hidden folder — PARTLY
- **Fix (the safe half):** when `canva_kit.set_aside_older` or `kit.rebuild_carousel` sets aside a file that is not byte for byte what the Assistant wrote (their retouched slide, a Finder duplicate), it says so in its output and on the kit's record (`set_aside_theirs`), and new `kit.py set-aside "<kit>" [--bring-back "<name>"]` lists those files and puts one back in the Carousel folder under a free name.
- **Left:** whether a file of theirs should stay in the Carousel folder instead of being set aside (it changes what is in that folder after every re-order).
- **Proof:** `R/kit-copies/verify/a6_set_aside.py` (`a6_inproc.py`).
- **Stays the same:** what is set aside, and where.
- **Needs:** words (the instruction that today says "you can fetch it back for them" with no command).

#### N31. Finishing a cut-off drop-box sort wipes the kit's record — FIX
- **Fix:** in `posts.finish_unfinished` / `write_kits`, a kit that already has a record is updated through `kit.update_rec` (only the photo list and source fields), never written afresh.
- **Proof:** `R/interrupted/verify/v6_drop_sort_finish_wipes_kit_record.py` (`v6b.py`).
- **Stays the same:** a new kit's first record.

#### N32. A chat "bring" killed part way starts again in a second folder — FIX
- **Fix:** `posts.bring` writes where it is copying to in its log before the first copy, and a later bring of the same folder carries on there (`stopped_brings`), skipping copies whose fingerprints are already in the log.
- **Proof:** `R/interrupted/verify/v7_bring_killed_then_again.py`.
- **Stays the same:** a bring that runs through.

#### N33. Three older writers of a kit's record save a copy read without the kit's lock — FIX
- **Fix:** the builder finds the three with the proof script and moves each to `kit.update_rec` (read, change one field, save, all under the lock). The writer that carries on without the lock after 10 seconds reads the record again just before it saves and changes only its own field. `canva_kit.note` goes the same way.
- **Proof:** `R/two-at-once/verify/a5_kit_rec_race.py`, `a5b_lock_timeout.py`.
- **Stays the same:** the record's bytes for the same change.

#### N34. Make posts says "Found N edited photos" for every photo in the folder it takes — LEAVE
- On the owners' list already (holes 17 and 19; version 12's "theirs to confirm"). See section 4.
- **Proof:** `R/bring-older/verify/b8_found_n.py`.

#### N42. The editing queue's record has no lock between programs — FIX
- **Fix:** every change to `queue.json` becomes read, change, save under one lock. New `edit_queue.update(change)` does it (`record_file.update` with `queue.lock`, the version before kept, `prev=False` on the read: **an unreadable queue stops, as today**, with "could not be read. Nothing changed.", and is never quietly replaced by its version before). Every command and every press on the page in `edit_queue.py` goes through it, and it is exported for the three writers in the rename lane. **The lock is held only for read, change, save**: copying thumbnails, making a post kit and rewriting the page all happen outside it. A busy lock waits its turn (up to a minute for `register`, the backup's last step; ten seconds for a press), then says busy in plain words; it never saves unlocked, and a busy queue never fails a backup (T23: the step is noted as owed and done by the next look). `edit_queue.save()` called without the lock keeps working, for any caller that was missed.
- **Proof:** `R/bring-older/verify/b5_queue_race.py`, `R/two-at-once/verify/a4_queue_race.py`. The lane's test adds: a press while `register` is copying thumbnails is answered at once.
- **Stays the same:** `queue.json`'s bytes for the same change; an unreadable queue still stops with "could not be read. Nothing changed."
- **Needs:** rename (`rename_shoot.update_queue`, `join_shoots.update_queue`, `serve_report.py`'s Add to my editing queue call `edit_queue.update`), copy (T23's owed step).

#### N43. One backup can sit in the queue twice when its path is typed with different capitals — FIX
- **Fix:** `edit_queue.existing` and `build_entry` compare a backup's place with `this_computer.same_place` (and by its drive note, see T6), so one backup has one set of rows; a rename updates every row of that backup.
- **Proof:** `R/gap-paths-that-stop-being-true/verify/p8_two_spellings.py` (`p8b_rows_after.py`).
- **Stays the same:** rows already saved (nothing is merged or removed by itself).

#### N44. The reels' look-only command can rename the content folder and rewrite the Studio File — FIX
- **Fix:** `bring_older.py look` and `bring_older_designs.py look` read with `studio_file.peek()` and a look-only form of `posts.home` (new `posts.home(look=True)`: finds the folder under any of its three spellings and renames nothing).
- **Proof:** `R/bring-older/verify/b7_look_writes.py`.
- **Stays the same:** `bring`, and every other caller of `posts.home`.

#### Halves from other lanes
- **D4 (foundation):** `posts.setup` / `named_place` and `new_shoot.ensure_home` refuse a place on a memory card (`studio_file.is_card`, the top-of-drive test) with `CARD_WORDS`. A folder on their own drive or on the computer is never refused for having a camera folder near it.
- **D13 (copy):** `posts.walk` / `look` count a hidden `.name.icloud` stub as "a photo that is not on this computer" in the look's summary, never as nothing. A file the Mac only flags as kept in iCloud is looked at and copied exactly as today; only if reading it fails is it named as not on this computer.
- **T2, T28 (copy):** `posts.copy_checked` copies only times (`this_computer.copy_times`), unlocks and removes its own part file on any failure, and `posts.could_not` says a locked file in plain words.
- **T6 (foundation):** `edit_queue.build_entry` keeps `where.drive_note` on each row; `folder_of`, `open_folder`, `make_posts` and `nights_known` find a backup through `where.today`. A scan never adds a backup that is already there under another path.
- **T16 (foundation):** `new_shoot.ensure_home` and `posts.setup` never make a second Assistant folder when `studio_file.find_existing()` shows one on a plugged-in drive: the chat commands stop and print the question; a page press (+ A new shoot) makes nothing and says `studio_file.FOUND_WORDS`. `edit_queue.py scan` can be pointed at an adopted place.
- **T20 (foundation):** `posts.home`, `new_shoot`, `find_exports` and `edit_queue` stop with `studio_file.CANT_READ` when `state()` is `"unreadable"`.
- **T22 (foundation):** `posts.do_sort`, `posts.bring`, `new_shoot.make` and `kit.py`'s start ask `studio_file.own_disk_full()` before the first copy and say that line instead of dying.
- **T49 (sort):** new `edit_queue.py follow-settle --from --to`: rows (and a kit made from a backup, its `night` field through `kit.update_rec`) that point at the day folder are moved to the settled records.
- **T51 (points):** `new_shoot.py`'s job holds a real lock file; `_alive` asks the lock.
- **D14 (media):** `arrange.py` reads a reel record it is going to save with `reel_page.load_strict` (guarded): "there and unreadable" is not ready, never a blank record to save.
- **T14 (media):** `posts.copy_checked` is the helper the media lane calls; D24's fix covers its leftover. It still refuses to write over a file; choosing a free name, or reusing the same video, stays the caller's job.
- **N16 (rename):** `edit_queue.py register` tells the queue about any rename its backup's log says was not told.

---

### Lane: media

Files: every script in `plugins/the-engine/skills/assistant-make-a-reel/scripts`, plus `reel_page.py`, `reels.py`, `footage.py`, `talking_rec.py`, `talking_page.py`, `talking_js_*.py`, `design.py`, `design_*.py`, `wrapped.py`, `home.py`, `home_base.py`, `ideas.py`, `posting_queue.py`, `reminders.py`, `words.py`, and any script in no other lane (among them `plugins/the-engine/hooks/hello.sh`).

#### D14. A reel record that comes back empty is replaced by a blank one, and its earlier copy is overwritten too — FIX
- **Fix:** **`reel_page.load()` answers exactly as it does today**: it is read by more than a dozen scripts in four lanes (the home page, the post kits page, the recap, the posting queue), and one shoot's unreadable reel record must never break a list ("one odd record never blanks a list"). New **`reel_page.load_strict(kit)`** falls back to the earlier copy (and the page says once, in a draft line, that the reel was put back from the last good save) and, with no good earlier copy, raises `RecordUnreadable`. The reel page's own routes use it and answer the plain line instead of drawing an empty shoot. Every **writer** uses it: `reel_page.save` (a damaged file is set aside first and is never copied into the earlier copy), `footage.py`'s writers (through `reel_page.save`), and `arrange.py`. Lists and counts that use `load()` treat a record that is there and unreadable as "can't tell" for that one shoot (new `reel_page.readable(kit)` says which), never as "no reels".
- **Proof:** `R/gap-reel-media-files/verify/m1_repro.py`. The lane's test adds: with one shoot's reel record unreadable, the home page, the post kits page and the recap still draw.
- **Stays the same:** `reel-page.json`'s bytes; a one-reel shoot's record byte for byte; what `load()` hands every reader.
- **Needs:** kits (`arrange.py`'s reader and writer use `load_strict`).

#### T14. Bringing a talking video or a song in from another drive leaves a hidden half-copy and checks by size only — FIX
- **Fix:** the copy in `talking_page.py` (Choose video) and the two in `reel_page.py` (a song, a recording) use `posts.copy_checked` (hash while writing, read back, never over a file), remove their own part file on any failure, and say "copied" when the file was copied. **The page's answers stay today's:** the same video chosen again is recognised and reused, and a name that is taken gets "name (2)", both decided before `copy_checked` is called. A part file left by an older version, matching our exact pattern in that folder, is cleared the next time that page copies there **only when no copy that is still running holds it** (the running copy holds a lock on it; a leftover with no lock and more than a day old is the only kind cleared), so a second press of Choose video during a 10 GB copy never removes the first one's file.
- **Proof:** `R/gap-reel-media-files/verify/m5_repro.py`, `R/library-links/verify/L7_size_only.py`, `R/every-delete/verify/a5_link_or_copy.py`, `R/gap-update-mid-flight-and-old-records/verify/a8_restart_mid_copy.py`.
- **Stays the same:** a file on the same drive is still linked, not copied (N27, theirs); the names files get.
- **Price:** bringing a big talking video or a song in from another drive takes about twice as long as today: the video is read while it is copied, the copy is read back, and the page waits for both. Nothing changes for a file on the same drive.

#### N35. The song list, song trims and photo crops are rebuilt from empty when their file can't be read — FIX
- **Fix:** each of the three is read with `record_file.read` and saved with `record_file.write_whole(prev=True)` in `reel_page.py`: unreadable falls back to the copy beside it, and an unreadable file is never copied over that copy.
- **Proof:** `R/gap-reel-media-files/verify/m2_repro.py`.
- **Stays the same:** each file's bytes and its earlier copy's name.

#### N36. A trimmed song's cut is remembered by the song's name — FIX
- **Fix:** a trim also keeps the song file's size and first-megabyte hash; a different file under the same name has no trim (the page shows the whole song). A trim saved before this fix (name only) applies as today and gains the two facts the next time it is saved.
- **Proof:** `R/gap-reel-media-files/verify/m3_repro.py`.
- **Stays the same:** every trim on an unchanged song.

#### N37. Two requests for a recording's sound at the same moment share one scratch name — FIX
- **Fix:** in `reel_page.sound_for` (and `sound.py` where it names the scratch file), the scratch name carries the process and thread, and the finished sound takes its real name with `this_computer.rename_new`; the request that loses the race uses the winner's file.
- **Proof:** `R/gap-reel-media-files/verify/m4_repro.py`.
- **Stays the same:** the sound file's name and bytes.

#### N38. Save my video can say "Nothing was saved" when the video is already in the Reels folder — FIX
- **Fix:** in `reel_page._make_video`, when the step after the rename fails, the job looks in the Reels folder for the file it just named; if it is there and reads as a whole video, the job ends as saved (the made entry is written then). A second press for the same cut says it is already saved.
- **Proof:** `R/gap-reel-media-files/verify/m6_repro.py`.
- **Stays the same:** a save that works; her saved line.

#### N39. A killed "listen" or face look leaves the sound of their talk, or stills, in the scratch folder — FIX
- **Fix:** each of those jobs clears, as it starts, scratch of its own exact name pattern in its own scratch folder that no running job holds (the same rule the existing clean-ups follow; never through a link).
- **Proof:** `R/gap-reel-media-files/verify/m8_repro.py`.
- **Stays the same:** a job that ends by itself still clears its own scratch at once.

#### N40. A reel waiting to be added to CapCut's list is forgotten when the waiting list can't be read — FIX
- **Fix:** `capcut.waiting` and its writer use `record_file.read` / `record_file.write_whole(prev=True)`; an unreadable list falls back to the copy before, and with none the new reel is noted in a fresh file beside it while the unreadable one is set aside, never dropped.
- **Proof:** `R/bring-older/verify/b3_b4_capcut.py`.
- **Stays the same:** CapCut's own files; the waiting list's bytes.

#### N41. A CapCut project can be left made but listed nowhere — PARTLY
- **Fix (the safe half):** only in the Assistant's own home. `capcut.py` notes a reel on **our** waiting list before it starts writing the project, and clears the note at every ending, so a make that is cut off is finished or listed by the next reel or by `capcut.py open`. Adding to CapCut's list skips a project that is already on it. **Nothing in CapCut's own folder is removed, and the order in which the project's files and CapCut's list are written does not change.**
- **Left:** the small leftovers of a cut-off make inside CapCut's folder (clearing them, or reordering what a make writes there, cannot be proven without real CapCut, which no test may touch, and a wrong version, a project listed twice or a list CapCut will not read, is worse than a project left unlisted); and a list of CapCut's with a shape the Assistant does not know, which is left alone as today.
- **Proof:** `R/bring-older/verify/b3_b4_capcut.py`.
- **Stays the same:** every project file written (`tests/capcut_even.py` byte for byte), and everything in CapCut's folder.

#### N45. Everything the Assistant remembers that is not a photo lives only on the computer's own disk — LEAVE
- A design choice, and a way to save and bring it back is a new feature. See section 4.
- **Proof:** `R/gap-assistant-home-full-disk-and-cleanups/verify/v_h8.py`.

#### N46. A few things in the home grow for ever — LEAVE
- Small, years to matter, and the fix is a delete. See section 4.
- **Proof:** `R/gap-assistant-home-full-disk-and-cleanups/verify/v_h9.py`.

#### N49. The hello hook treats "ready", "start", "let's go" and "help me" as greetings — FIX
- **Fix:** in `plugins/the-engine/hooks/hello.sh`, reword the one printed line so it only opens a hello when the conversation is just starting ("If this is the start of the conversation ... If you are in the middle of something with them, carry on with that."). **The list of greetings stays as it is**: a first message of "start" or "ready" still opens the Assistant, which is what version 25 was for, and the reworded line by itself stops the nudge in the middle of a backup. `tests/hello_hook_check.py` changes only where it holds the old line word for word.
- **Proof:** `R/gap-what-people-are-told-to-do/verify/w9_w10.py`.
- **Stays the same:** every word that opens the Assistant today.

#### Halves from other lanes
- **T6 (foundation):** `home_base.py`'s list of backups finds each through `where.today`, so a drive under another name still shows its shoots.
- **T16 (foundation):** `home.py` and `home_base.py` treat `studio_file.state() == "unreadable"` as "settings can't be read", never as a brand-new photographer.
- **T5 (foundation):** `home.py`'s list of the cards that are in is `studio_file.cards_in()` (guarded), so a photographer's own drive marked mine is not shown as a card to back up.
- **N8 (bytes):** `client_note.py` finds a first-look picture through `sneak_peeks.preview_path` (guarded).
- **T3 (copy):** `pictures.RAW` and `previews.RAW` add `this_computer.MORE_RAW` (three of the kinds are already there); a file of a new kind that the picture tool cannot open gives a blank picture, never an error.
- **T46 (kits):** `reel.py sheet` refuses when `--before` names a list that is there and can't be read (exit 2, plain line), instead of numbering from 1.
- **N42 (kits):** nothing to do: the posting queue already has its cross-program lock.

---

### Lane: words

Files: `plugins/the-engine/skills/**/SKILL.md`, `parts/**/*.md`, the reel skill's `.md` files, `docs/SETUP-GUIDE*.md`. Built last, from what the code lanes really built. History and reasons stay out of the parts.

**The word budget.** The shipped instructions are 135,621 words today (counted the way `tests/v39_words_check.py` counts: every `.md` under `plugins/`), against a ceiling of 136,000: 379 words of room, which this lane's entries cannot fit into. So it is decided here: **the lead raises the ceiling in `tests/v39_words_check.py` to 137,500**, with the reason in the test's comment as versions 40 to 42 did, and this lane may add **at most 1,700 words in all**:
- **The core `SKILL.md`: at most 80 words** (it is read on every reply and spends the photographer's plan): one row in its table for the new part below, one sentence ("never move, rename, delete or repair their files or the Assistant's records by hand"), and N50's short rule. The lane reports the count.
- **One new look-up part, `parts/stops.md`: at most 700 words.** Read only when a command stops, ends in an error, or says something the part in hand does not cover. T17's list of stops and their commands lives here, with the wording for D4, D5, T5, T8 and T16's stops and questions.
- **The parts read at that moment** (`backup.md`, `backup-from-home.md`, `settings.md`, `second-copy.md`, `kit-points.md`, `photos-in.md`, `new-kit-box.md`): at most 800 words between them, for D3, D8, D16, T30, T4, T9, T33, D11, N9, D2, T10, T11, T43, N11 and N30.
- **`parts/where-things-live.md`: at most 120 words.**
`tools/measure_instructions.py` is run before and after for three moments (saying hi, backup now, making a reel); none may grow by more than 150 words, and the numbers go in the lane's report. `docs/SETUP-GUIDE*.md` are not shipped instructions and are not counted.

#### D3. Asked "is my card safe to format?", the Assistant is told to go by the report — FIX
- **Fix:** in `parts/backup.md` and `parts/backup-from-home.md` (and one pointer line in `parts/hello.md`): to answer that question, find the card that is in (`studio_file.py cards`), run `night.py --check --source "<card>"`, and go by what it says. "This card is already safe": say yes (photos they have edited and saved since still count; that is the same answer). "This card was backed up, but ... damaged": say no, name how many, and offer a fresh copy; never start one unasked. "I can't tell ...", or a rename or join that has to finish first: say that, never yes. With no card in, say which backup and which day the report is about, and that it can only speak for the card as it was then. The phone tap's last sentence says "safe to format" only when a memory card was the source and the backup ended clean.
- **Proof:** `R/gap-what-people-are-told-to-do/verify/w8.py`.
- **Stays the same:** what is said right after a clean card backup.
- **Price:** a few seconds for the check before the answer.

#### T17. Several stops leave the Assistant with a shell, a log of every move, and no instruction — FIX
- **Fix:** one sentence in the core `SKILL.md` and one row in its table; the rest in the new look-up part `parts/stops.md`, read only when something stops. The sentence: a Python error, or the same stop twice, means say its last line in plain words, stop, and send it to Horizon Found; never move, rename, delete or repair files or records by hand. The part: each named stop gets its command where a lane built one (a changed copy: `--set-aside-differing` after their yes; a backup whose list can't be read: "copy it again" only when they ask; a refused folder rename: nothing to do, say the reason; an edited slide: `kit.py set-aside --bring-back`; a kit record that can't be read: `kit_points.py repair`; two cards on one report by mistake: `shoot_report.py unlink`; a drive with camera folders that is theirs: `studio_file.py set --mine` after their yes) or the plain line "this one needs Horizon Found" where none exists (taking a joined shoot apart; a same-named folder in the way of a settle).
- **Proof:** `R/gap-what-people-are-told-to-do/verify/w7.py`.
- **Stays the same:** every instruction for a run that works; what is read on a reply where nothing stopped (the core grows by a sentence and a table row).
- **Needs:** copy, rename, kits, points (the commands named).

#### N48. The hooks stop only "stop a program by name" — LEAVE
- The report proposes no fix; a hook that refuses deletes on a photo drive would also refuse the Assistant's own clean-ups. See section 4.
- **Proof:** `R/gap-what-people-are-told-to-do/verify/w9_w10.py`.

#### N50. On a Mac the photographer's own words are passed inside double quotes on the command line — FIX
- **Fix:** one short rule in the core, and **the examples in the parts stay in double quotes** (single quotes would break on the commonest names there are, "Kim's Wedding" and "Dustin's Drive", and dozens of examples the project's checks hold word for word would have to change). The rule: when what they said holds a dollar sign, a backtick, a backslash or a double quote, pass it through the command's `--text-file` / `--file` form, or in single quotes; a value that starts with a dash is given as `--name=<value>`. `parts/on-a-pc.md` keeps its own PowerShell rule.
- **Proof:** `R/gap-what-people-are-told-to-do/verify/w11.sh`.
- **Stays the same:** what each command does; every example as written.

#### Halves from other lanes
- **D1 (kits):** `parts/photos-in.md`'s sample closing line says "clear it" only when the command's own output does.
- **D2 (second):** when a second drive is lost or dead: ask, then `second_copy.py --replace-lost`; never without their yes.
- **D4, D5, T5 (foundation), in `parts/stops.md` and `settings.md`:** never name a memory card as a place; the one yes-or-no question for a drive called Untitled or NO NAME or sitting in a card reader; the one question for a saved drive with a camera folder at its top; `studio_file.py set --mine` only after they say it is their drive.
- **D8, D17 (copy):** what to say when an already backed-up card's copies are damaged, or its backup's list can't be read, and that "copy it again" is theirs to ask for (`night.py --again`).
- **D11, N9 (bytes):** `parts/backup.md`'s line on turned clips; undoing one clip.
- **D16, T30 (copy):** what "checked, not copied again" means now; the changed-copy stop and `--set-aside-differing`, only after their yes.
- **T4, T9, T33, T34 (job, copy):** the chat's "backup now" finishes a page backup that stopped on a long clip, and one that is waiting on the Assistant's look; a different card in the reader; a rename or join that has to finish first.
- **T10 (kits):** the question for a re-used export folder.
- **T11, T43 (points):** `kit_points.py back` (when they say the files Find my photos took are different photos) and `repair`.
- **T16 (foundation):** with no settings and an Assistant folder already on a drive, or when they say a page told them one was found: `studio_file.py found`, read it back, adopt on their yes.
- **N11 (rename):** a dry run changes nothing now; say what it found waiting.
- **N30 (kits):** `kit.py set-aside`.
- **`parts/where-things-live.md`:** the new files (`manifest.prev.json`, `studio.prev.json`, `cards.prev.json`, `card-key.json`, `backup-waiting.json`, a backup's `set-aside` folder, `drives.mine` and `drives.asked`, the drive facts on a Mac, `.damaged-` files beside the older set-aside names).
- **`docs/SETUP-GUIDE.md` and `docs/SETUP-GUIDE-PC.md`:** one line each: photos marked Protect in the camera are backed up like any other, and the copies are not locked.

---
## 4. Left for Dustin and Nicole

Nothing below is being built. Each line says why it was left and what you would be choosing between. The first group matters most.

### Choices that change what a photographer sees every day

- **D7, the read-back (the left half).** Today each copy is "checked" by reading it back, and the Mac answers that read from its memory, not from the drive. Being fixed now: the drive is told to write everything down before "safe to format" is said. Left for you: **(a)** turn on the real read-back from the drive, which is built and switched off; it roughly doubles how long the copy takes (a 7-minute card becomes about 14); or **(b)** keep the speed and soften the report's "checked against the card, byte for byte"; or **(c)** leave both as they are. The same choice covers copies into a post kit (N28).
- **D8, an already backed-up card whose photos changed (the left half).** Being fixed: when copies on the drive are **damaged** (a different size, and nobody saved them), the Assistant no longer calls that card "already safe". A photo they **edited and saved** since still counts, as today. Left: should it copy a card with damaged copies again by itself, offer a "Check them again" button, or only say so (built)? Should it add "2 have been edited since" when photos were saved again? And Nicole's "Done. Every photo checked." for a card that was already backed up and not read today: keep, or reword for that case?
- **D2, "Two copies" with the second drive unplugged (the left half).** Being fixed: when the second drive is plugged in and the copy is not on it, it is not called made and can be made again. Left: with the drive simply not plugged in, should Your backups say "Two copies" (today) or "Two copies (second drive not plugged in)"?
- **T12, photos chosen straight off a memory card for a post kit or the library.** Hole 32 on your list. Today the press works and nothing warns; after the card is formatted the post kit's full-size photos are gone. Nothing is built. Choosing between: **(a)** refuse the press and say "back the card up first, then choose them from your drive"; **(b)** allow it with a plain warning that formatting the card empties the post kit; **(c)** as (a) or (b), and also never say "safe to format" while a post kit points at the card. Whichever you pick goes by the top of the drive, so photos in a card folder copied by hand onto their own drive can always be chosen.
- **D5, a blank card nothing gives away (the left half).** Being fixed: a lone drive called Untitled or NO NAME, or one in a card reader, is asked about once instead of being chosen; a drive in a card reader needs one press to confirm on Make a second copy. Left: asking about every small empty drive too (256 GB or smaller). It would catch a blank card with a name of its own in a reader the Mac does not name; it would also ask every photographer with a new small SSD, and today's 512 GB and 1 TB cards are bigger than the line.
- **T1, a second copy of a shoot they have already culled or edited.** Being fixed: the line no longer reads like a lost photo. Left: does a copy of "the 10 photos still on your drive" count as made (Two copies), or stay not made as today? And the same question for a photo an editing program saved over.
- **T3, files the Assistant has no name for (the left half).** Being fixed: the raw kinds it did not list now join their shoot. Left: where everything else from the card goes (camera index files, voice memos): the hidden records folder as now, or a folder they can see in the shoot.
- **T13, other editing programs' sidecars (the left half).** Being fixed: they travel with the photo on a File names Rename and a join. Left: a "give these files their camera names back" button; and programs that keep edits in their own folder (Capture One).
- **T2, which photos were protected in the camera.** Being fixed: a protected photo is backed up and sorted like any other, the copy is not locked, and the report says how many were protected. Left: should the report (or a keyword) name which ones, for someone who marks keepers with Protect and picks the locked files in another program?
- **T3, video kinds the Assistant does not list** (`.mts`, `.m2ts`). Left with the camera's other files for now: stills, clip pages and turning cannot be proven on pretend files of those kinds.
- **T11, Find my photos (the left half).** Being fixed: the words are truthful (a file taken on its name alone is said to be "taken as saved again", not "Found"), and one press can be put back. Left: whether a same-named file of another size should be taken at all, and on what proof (on your list since version 22; the first idea, matching the date taken, cannot work because the missing file's date was never kept); and showing old and new pictures side by side before Use the new versions.
- **N30, their own files in the Carousel folder (the left half).** Being fixed: the Assistant says when it set a file of theirs aside and can bring it back. Left: should a file of theirs stay in the Carousel folder instead of being set aside when the slides are re-made?
- **N34, "Found N edited photos".** Already on your list (holes 17 and 19, and version 12). The line counts every photo in the folder it takes, though only three had to match; for a RAW+JPEG shooter that folder can be the backup's own. Choosing between: ask before taking a folder, raise the number that must match, or leave it.
- **N27, linked not copied.** Already on your list since version 13. A library file, song or talking video on the same drive is their own file under a second name. Editing it in place in another app edits the original. Choosing between: links (no extra space, as now) or real copies (double the space).
- **N45, the Assistant's memory lives only on the computer.** Due dates, the posting queue and calendar, brand answers, templates, logos and the card list have no copy on the photo drive. Choosing between: leave it; a "save my Assistant" and "bring it back" pair of commands; or a quiet copy kept on the photo drive. A new feature either way. (T16's fix covers the worst of it: post kits, the library and past backups are found again.)

### Things that need a real test before anyone decides

- **T5, a photo drive with a stray DCIM folder (the left half).** Being fixed: the Assistant says why it thinks the drive is a card, and a "this is my drive" answer sticks everywhere. Left: guessing by itself (by size, or "camera folders and little else"); a wrong guess the other way treats a real card as a drive. Needs real cards and readers. Also left: a camera folder dragged into Pictures on the computer's own disk still makes the home page box and the second copy refuse a folder beside it, as today; one line to mend, once it has been run against today's tests.
- **T6, the photo drive under another name (the left half).** Being fixed: from now on every list knows a drive by its own ID. Left: rows saved before the fix whose drive never shows up at its old path again; nothing proves which drive they were on. Choosing between: leave them, or a chat answer "the drive is here now" that re-points them on your word.
- **N9, a clip turned on a guess (the left half).** Being fixed: one clip can be undone. Left: whether a clip should be turned when the only clue is a person lying down or the clip beside it. Needs real footage.
- **N18, two volumes on one drive (the left half).** Being fixed: another partition of the photo drive is refused for a second copy. Left: a disk image kept on the photo drive, which the Mac shows as a separate drive.
- **N41, CapCut's own folder (the left half).** Being fixed, in the Assistant's own home only: a reel is noted as waiting before its project is written, so a cut-off make is listed by the next one. Left: small leftovers of a cut-off make inside CapCut's folder, and a list of CapCut's in a shape the Assistant does not know. Neither can be proven without real CapCut; it needs a project folder from the CapCut version in question.
- **N20, the Trash helper.** Nothing calls it today. Its PC half can only be proven on a real PC and no test may touch the real Trash. Fix it when something first needs it.

### Notes left as they are

- **N8, the switched-off Lightroom keyword code (the left half).** Four weak spots wait in code that is off (`MARK_IN_LIGHTROOM = False`). To be fixed before it is ever switched back on.
- **N21, FAT32 and exFAT refusing a just-made accented name.** No step of the Assistant trips on it and it clears when the drive is plugged in again.
- **N46, things that grow in the Assistant's home** (logs, old Instagram tiles, queue thumbnails). Small, and the fix is a delete; years before it matters.
- **N47, a page server that ends itself after an update removed its folder.** Saying anything to the Assistant brings it back; a fix sits in the restart path every page leans on.
- **N48, nothing stops the Assistant's own shell from deleting or moving files.** The report proposes no fix. A hook that refused every delete on a photo drive would also stop the Assistant's own set-asides and clean-ups. T17's new section in the instructions is the guard that is being added.

### Fixed, but you would notice (the prices)

- **New questions, each asked once:** on a first backup, when the only other thing plugged in is called Untitled or NO NAME or sits in a card reader, "Should your photos go on Untitled?" (D5). In the chat, for someone whose saved photo drive has a camera folder at its top, "Is Big Kahuna your photo drive?" (D4, T5). One for someone whose settings are gone but whose drive already holds an Assistant folder (T16).
- **One extra press, once:** Make a second copy onto a drive that sits in a card reader asks them to confirm it is a drive they never format (D5).
- **New refusals, each with plain words and only in the faulty case:** the top of a memory card named as the photo drive, second drive or Assistant folder (D4); a different drive at the usual drive's path on a Mac, until they pick it (T8); Try again with a different card in the reader (T9); a home-page backup, for up to 30 minutes, while the chat's backup of the same card waits (T33); a clip over 4 GB onto a drive that can't hold it (T32); a named chat backup that would land in a folder of theirs (T31); a second copy onto another partition of the same drive (N18); Your Content gone while post kits are on record for that very folder (T48); the computer's own disk full (T22); a card whose backup's list of files can't be read, or whose backup has a rename or join half done: "I can't tell", nothing copied, where today it says already safe or copies the card again (D17, T34).
- **Said differently, only in the faulty case:** a card with a folder that could not be read is backed up, sorted and shown, and says "Keep the card: not everything on it could be read" where today it says safe to format (D6). An already backed-up card whose copies are damaged is no longer called already safe (D8); one whose photos they edited and saved is, as today. With two cards in, one line of ours under Nicole's Done words names the card that was backed up (N2); with one card in, nothing is added.
- **Slower, only after something went wrong:** the first carrying-on of a stopped backup or second copy reads once more what was already copied, a few minutes for half a full card (D15, D16). Later retries do not read it again.
- **Slower, a little, on an ordinary day:** a wait at the end of every copy while the drive writes down what it was handed (D7, N28): a second or so on an SSD, possibly much longer after a full card onto a USB hard drive; **not measured yet**, the builder's numbers come with the build. A big talking video or song brought in from another drive takes about twice as long, because it is now checked (T14). One backup's report looks at its second copy's file names when it is built, a second or two (D2).
- **Protect in the camera:** the copies on the drive are no longer locked (T2). Today those backups cannot be sorted at all.
- **The instructions grow by up to 1,700 words** (the ceiling in the project's check moves from 136,000 to 137,500). Almost all of it is in parts read only when something stops; the part read on every reply grows by at most 80 words.

---

## 5. Order

1. **Foundation first, alone.** Everything in section 2. Its own test (`tests/drive_safety_foundation_check.py`) and every existing test must pass on both Pythons before any lane starts. Its report lists the final names of everything in section 2, with any change from this plan.
2. **Then every code lane at once:** copy, job, sort, rename, second, bytes, points, library, kits, media. No file is in two lanes. Where a lane calls something another lane is adding, it calls it guarded (use it when it is there, behave as today when it is not), so the lanes can be built and tested apart:
   - job's watchdog (T4) reads copy's `beat`; job's refusal (T33) reads the note copy's `night.py` writes through job's own `backup_lock`.
   - copy's "already safe" branch and `folder_for` (D8, D17, T34) call second's `changed_in_place`, `join_in_hand` and the three answers of `not_in_place`; job's D18 calls the same. Copy and job share the six lines in `night.SAYS` (section 2's table).
   - sort's T21 half calls job's `cards.repoint`; copy's T21 half reads job's `cards.state()`.
   - rename's N42 half calls kits' `edit_queue.update`; rename's and media's N8 halves call bytes' `sneak_peeks.preview_path`.
   - every lane's list of photo kinds reads foundation's `this_computer.MORE_RAW` (T3).
   - sort's T49 calls kits' `edit_queue.py follow-settle`; sort and second use rename's `rename_shoot.standing` (D12).
   - bytes' N10 and sort's T25 use rename's lock (`join_shoots.held`, already there; one for the whole computer, so both wait their turn and neither stops a backup when the wait runs out).
   - media's T14 calls kits' `posts.copy_checked` (already there; D24 and T2 change it underneath).
3. **Then the joined check, by the lead:** every lane's new test, the whole existing suite on both Pythons, `tools/check_pc.py`, `tools/check_plugin.py`, and the proof scripts in `R/` that still run (each should now show the fixed behaviour). Here too: T3's whole-road run with every lane in (a kind that fails comes out of `MORE_RAW`); T15's whole-road run; the check that `night.SAYS` and `backup_job`'s copy of the six lines are equal. The twelve new tests are added to `.github/workflows/check-pc.yml` here. **Before the words lane starts, the lead raises the ceiling in `tests/v39_words_check.py` to 137,500** and writes the reason in its comment.
4. **Words last,** from what was really built: the command names, flags and lines in the lanes' reports, not from this plan, and inside the word budget in the words lane's section.

**Who may change an existing test.** A fix changes a few things existing tests hold on purpose. Each existing test belongs to the lane whose script it mainly drives. A lane may change an old expectation **only where its entry's "Stays the same" does not cover it**, marks the changed line with the entry's id, and lists it in its report. Any other test that goes red is a fault in the fix, not in the test.
- **foundation:** `glance_check.py`, and any test that compares the Studio File's bytes on a Mac (the drive's facts appear only after an explicit save or a backup that passed its checks) or lists the Assistant's home (`studio.prev.json`).
- **copy:** `backup_zero_check.py`, `backup_safety.py` (the "already safe" line is unchanged and must stay green as written; the flush's wait; `manifest.prev.json` and `card-key.json` in a backup's records).
- **job:** `backup_job_check.py`, `backup_popup_check.py` (the write test's file, which is no longer made on drives that are only listed; the card list in the box), `eject_check.py`.
- **rename:** `name_shoots_check.py` ("Nothing is lost" is no longer said over a log that can't be read), `join_shoots_check.py`, `report_options_check.py`, `shoot_report_check.py`, `file_names_check.py`.
- **second:** `second_copy_check.py`, `second_copy_fixes_check.py` (the one confirm press for a drive in a card reader; `not_in_place`'s `None`).
- **bytes:** `clips_check.py` (D11's changed-clip case), `peek_check.py`.
- **media:** `hello_hook_check.py` (only where it holds the old printed line word for word).
- **words:** `skill_text_check.py` (only for a line this lane reworded; no example changes its quotes).
- **the lead, at the joined check:** tests that cross lanes (`nov23_whole_check.py`, `nov23_review_fixes_check.py`, `pc_smoke.py`, `v35_whole_check.py`, the `v41_*_check.py` files, `kit_points_whole_check.py`), any test that lists a backup's records folder, and the ceiling line in `v39_words_check.py`.

**Entries that wait on another lane** (their own lane's part can be built at once; the fix is whole only when both land): D4 and D5 (foundation, then copy, second, kits, words); D8 and D17 (copy with second); D12 (rename, then second and sort); T2 (foundation, then copy, sort, bytes, kits, points); T4 (copy with job); T6 (foundation, then job, kits, rename, media); T19 (foundation, then copy, sort, rename); T20 and T22 (foundation, then every lane that asks); T21 (job with copy and sort); T33 (job with copy); T34 (second with copy and job); T3 (foundation, then copy, rename, bytes, job, media); T46 (kits with media); T49 (sort with kits); T51 (points with kits); N8 (bytes with rename and media); N42 (kits with rename); D3, T17 and N50 (words, after all code).

**Before anyone trusts it with a real card,** the report's four cheap real-world checks still stand, and none of them can be done on pretend data: one card with a photo marked Protect in the camera (T2); one long video clip from the home page onto a USB hard drive (T4); a drive pulled mid-copy and plugged back in (D15, D16, T7, T19); a second card left in the reader (D4, D5).

---

## 6. Objections weighed and kept

Two critics read the first plan. Every "must" was applied, and almost every "should" and note; the entries above carry them. These are the places where the plan did **not** do exactly what an objection asked, one line each with the reason.

- **The old card test (`card_above`) "kept exactly".** Its three call sites are unchanged and it is asked nowhere new, as asked. One thing was still added to those three: they honour the "this drive is mine" mark (`card_for_place`). Without it T5 has no way out at all on the home page box, which is the whole of T5's safe half.
- **"Nothing on the computer's own disk is a card" for the old three places.** Asked for by one critic for `is_card` (done) and tempting for the old test too. Kept as it is there: today's tests and the second copy lean on that answer, and several tests use plain folders on the computer's disk as pretend cards. It is in T5's left half as a one-line mend to try against them.
- **T12 "if it is built anyway".** Not built. It is hole 32 on the owners' list and the fix is a choice between two things a photographer sees; section 4 carries the choices and the condition (top of the drive, never the folder walk).
- **D5, the second copy's list.** One critic asked that a drive the computer calls a card reader be left out or refused; the other that every doubtful drive be shown with a press to confirm. Built: a drive in a card reader is shown with one line and one press (leaving it off would give someone whose real drive sits in such an enclosure no way forward on the page); a drive that is only called Untitled or NO NAME, or is small and empty, is offered exactly as today.
- **D5 is now PARTLY, and T12 is now LEAVE,** so the counts moved from 102 / 15 / 8 to 100 / 16 / 9, though one objection said to keep the count. Both moves come from the critics' own objections; all 125 ids are still here once each.
- **How long a reader waits for a busy file.** One critic said about a second, the other about half a second. Built: about a second (`wait=1.0`, a parameter), which covers both; a caller in a hurry may pass less.
- **The module's name.** One objection offered an agreed alias (`import records as rec_file`) or a new name. The new name was taken (`record_file`): an alias still leaves `records` as a module name that a local variable hides without an error.
- **D17 and T34, "can't tell means stop, never copy afresh".** Applied. Kept in mind: the home page has no "copy it again" button, so from there the way out is in the chat, and the first plan's "copy the card again under the next name" would have had no dead end. The stop was chosen because a wrong "can't tell" (a join half done, a file busy for a moment) would otherwise copy a whole card for nothing; the price is written under D17.
- **T3, "limit it to kinds every list already agrees on".** The other choice offered was taken: one list (`this_computer.MORE_RAW`) that every lane reads, proven on the whole road, with the lead able to take a kind out in one place. Limiting it would have fixed nothing: no list has these kinds today. The video kinds are left.
- **T22 and D7 in the kits lane.** The objection offered "add the half or strike it". The T22 half was added (four commands ask before their first copy); for D7 the kits lane already flushes under N28, and the two sections now say so in the same words.
- **N41, "leave it whole or keep it to our own home".** The half in the Assistant's own home was kept; everything inside CapCut's folder was left.
- **T11, "unless the builder shows a date taken is already kept".** Not taken up: a point keeps no date taken (checked in `kit_points.py`), so there is nothing to show. The adoption rule is left whole for the owners.
- **T33, "consider letting a second press on Start take it over".** Not done: a second press taking the waiting backup over is the very fault T33 describes. The wait was shortened instead, from two hours to 30 minutes, and the line now says "say backup now", which any conversation can act on.
- **T21, the look on the drive "when the card list is newer than the finished backups".** Not used as a trigger: nothing on the drive says how new the list should be. The look runs when the list is missing, empty, unreadable or was put back from its version before, which are the cases that can be known, and is capped at the 20 newest backups.
- **D11, no second full read.** Applied as asked (one full read, now before the write; only the 36 bytes read back after). To be clear about what that proves: the fingerprint recorded for the turned clip is worked out in that one pass, not read from the drive after the write. It rests on the read just before and on a 36-byte write in place touching nothing else, which is also what today's order rests on in reverse.
- **The word ceiling.** Of the two choices offered (raise it, or name a place to trim), raising it was taken, to 137,500, because trimming working instructions to make room for fault-case wording risks the ordinary day. Almost all of the new words are in a part read only when something stops.
- **N2, T2 and T48 "carry a product choice".** Kept as fixes: each only adds a true line, or a stop, in the faulty case. They are now listed with their conditions in section 4, and T48 counts only post kits on record for that very folder.

---

## 7. The foundation as built (this wins over section 2 where they differ)

Written by the lead from the foundation builder's and its fix round's reports, after the foundation was reviewed. Every lane reads this before coding against section 2.

### The names, as they are in the code now

FINAL. Names are the plan's unless marked (added) or (CHANGED in the review round). Nothing below raises unless it says so.

== record_file.py (`import record_file`; imports only this_computer; same on a Mac and a PC) ==
- UNREADABLE_WORDS, BUSY_WORDS: plain draft lines. SAME: sentinel (added).
- class Unreadable(OSError): Unreadable(path, why=""); .path, .why, .words. class Busy(Unreadable): the file would not open, or a lock was held past the wait. Both are OSError.
- prev_path(path) -> "<stem>.prev<suffix>" beside it.
- look(path, want=dict, wait=1.0) -> (state, obj). state "ok" | "missing" | "busy" (there, would not open) | "damaged" (empty, cut short, not JSON, wrong kind, a folder). obj is None unless "ok". want may be list or None. Good and missing files answer at once; empty, cut-short or busy ones are looked at again for `wait` seconds.
- cant_read(state) -> True for "busy" and "damaged".
- read(path, *, prev=True, missing=None, prev_if_missing=True, want=dict, wait=1.0) -> (obj, how). (CHANGED: prev_if_missing now defaults to True.) how "ok"; "missing" (no file AND no good version before; obj is `missing`); "prev" (the file is damaged OR missing and the version before is good). Raises Busy when busy (never falls back), Unreadable when damaged with no good version before or prev=False. Pass prev_if_missing=False only for a record the Assistant itself takes away on purpose and saves with a version before.
- set_aside(path) -> the new Path "<stem>.damaged-<YYYYMMDD-HHMMSS>-<pid><suffix>" or None. It MOVES the file. Nothing in record_file calls it before a save any more; do not call it before a save.
- write_whole(path, obj, *, prev=False, sync=True, patient=True, indent=1, ensure_ascii=True, end_with_newline=False) -> True. Same bytes as Path.write_text(json.dumps(...), encoding="utf-8"). Written under ".<name>.<pid>.<thread>.tmp", flushed, swapped in. The parent folder must exist. patient=True: an OSError is passed on, real file untouched, no scratch left. patient=False: returns False instead. With prev (True or a Path) (CHANGED): a good existing file is kept as the version before; a DAMAGED existing file is never moved, its bytes are copied to a .damaged-... name and then replaced by the swap, and if they can't be copied the save raises OSError with nothing changed; a file that is there and WILL NOT OPEN raises Busy (False with patient=False). prev=False is a blind save.
- write_text_whole(path, text, *, prev=False, sync=True, patient=True): the same for text.
- held(lock_file, wait=10.0): context manager; yields "held", "none" (no locks on this drive) or False.
- update(path, change, *, lock=None, wait=10.0, prev=True, fall_back=True, missing=None, want=dict, prev_if_missing=True, **dumps) -> (obj, how). (CHANGED: prev_if_missing added; `missing` default; TypeError.) Under the lock (default "<name>.lock"): read, change(obj), save. change may mutate and return None, return a new object, or return record_file.SAME (nothing written). No file and no good version before: change gets `missing`, else a new want() ([] for want=list, {} for dict), how "missing". Damaged, or missing beside a good version before: with fall_back=True change gets the version before (how "prev"); with fall_back=False (added) or prev=False a damaged file raises Unreadable, and with fall_back=False a file missing beside a good version before raises Unreadable too. Busy file or lock not had: Busy, nothing saved. What is saved must be a `want`, else TypeError before anything is written. **dumps go to write_whole.

== this_computer.py ==
- drive_id(path) -> str or None (Mac volume UUID, PC volume number, pretend row "id"; None on the computer's own disk). A path in other capitals, or with its accent typed the other way, finds its drive on a Mac.
- drive_there(drive, strict=False): strict=True (added) never matches a note that has an id by name alone.
- copy_times(src, dst) -> bool: access and modified times only.
- locked_mark(path) -> bool; clear_lock_mark(path) -> bool, only on the Assistant's own copies.
- flush_drive(path) -> bool: Mac syncs that whole volume and waits; PC flushes only when path is a FILE. Prints nothing.
- read_past_memory(f) -> bool (Mac only).
- FAT_FILE_LIMIT; file_limit(path) -> that for a FAT32 drive, else None.
- read_only(path) -> True / False / None. same_device(a, b) -> True / False / None (PC: None).
- name_key(name); listing(folder) -> set or None; same_entry(a, b, names=None) -> bool.
- own_disk_full(folder, need=50 MB) -> OWN_DISK_FULL words or None. Tests only: STUDIO_OWN_DISK_FREE_FOR_TESTS.
- MORE_RAW, MORE_VIDEO = ().
- Pretend drive rows may carry "format", "device", "read_only".
- Internal, for tests: _KEEP_ANSWER 60, _KEEP_FAILED 5, _KEEP_NO_BIRTH 2, _DISKUTIL_LIMIT 10; the caches hold (when, answer, kind) with kind "answer" | "failed" | "no-birth". _under is unchanged; _under_spelled(path, root, loose=False) and _volume_at(path) are internal.

== studio_file.py ==
- load() -> dict, never raises; the version before when the file is damaged or missing beside it. When the file could not be read it hands back a marked dict that save() refuses. peek(): the same, no side effect.
- state() -> "ok" | "none" (no file and no version before) | "prev" (damaged, or missing beside a good version before) | "busy" | "unreadable". cant_read() -> True for busy / unreadable.
- save(sf, afresh=False) (CHANGED: afresh added, adopt()'s alone). Raises studio_file.Unreadable (an OSError; .words == CANT_READ) when sf is a marked dict or cant_read() is true; record_file.Busy when the file will not open at that moment; studio_file.NotSaved (added, an OSError) when the computer refuses the save, the file then exactly as it was. A mirror (studio-file.md) that can't be written raises nothing.
- PREV = <home>/studio.prev.json. CANT_READ, CARD_WORDS, FOUND_WORDS (names no drive), OUR_WORDS (draft table; new key "trouble"), ASSISTANT_NAMES, CONTENT_NAMES.
- own_disk_full() -> words or None.
- is_card(path) -> the TOP of the card or None: the test for every new place. card_like_in_use(path) -> Path or None (looks like a card, already in use, not marked mine: the one question). in_use(top, sf=None) -> bool; the saved path does not count when the ID on file differs from the drive there today. card_for_place(path): the old test, None when marked mine. card_above, looks_like_card unchanged. card_folder_at(top), card_line(top) (added).
- mine(path, sf=None), asked(path, sf=None) -> bool. mark_mine(path, why=None), mark_asked(path, why=None) -> True, or False with the reason appended to `why`.
- cards_in(): this_computer.cards() without drives marked mine.
- can_write(folder, probe=True); cannot_use(place, need=None, found=None, probe=True): probe=False writes nothing. cannot_use returns card_line for a card and makes no test file on a card_like_in_use drive.
- drives(): rows carry "blank_name"; a card-like drive is listed only when marked mine.
- set_drive(d, key, path, why=None) -> bool. (CHANGED) False with CARD_WORDS in `why` for a card, AND False with card_line(top) in `why` for a card_like_in_use drive. Always pass `why`.
- keep_drive_facts(d, key, was=None) (CHANGED: was added). Mac: <key>_label, _id, _rel when the ID is readable; left as they are when the path is `was` and the ID can't be read today. PC as before. learn_drive_facts(key="session") -> True when saved (Mac only).
- drive_today(d, key) -> {"state": "same" | "elsewhere" | "other" | "away", "path", "name", "words"}; never raises. follow_drive(key="session") -> new path or None. drive_moved(d, key): PC as before; Mac returns the words for "other".
- set_backup_place(place, source=None, need=None, computer=False, picked=False): picked=True saves the drive's facts again even for "same".
- choose_defaults(...): ask results carry "left_off"; ask_words(state, found=(), skipped=(), left_off=()).
- find_existing(); found_words(found=None); adopt(place=None, home=None) -> {"state": "saved" | "same" | "stop", ...}.
- Commands: `studio_file.py found`; `adopt [--home P] [--place P]`; `set --mine "<drive path or name>"`. A refused save prints the not_saved or disk-full line; other trouble prints the neutral line; a cut-off output ends quietly.

== where.py ==
- locate(arg): same signature (D19). drive_note(path) -> {"name","shown","id","rel"} or None. today(path, drive=None) -> Path or None; when the note has an ID and the drive at the path today has a different readable ID, the path is not the answer.

== fresh.py (unchanged in this round) ==
- hold(reason="") -> object with .release(), usable as `with fresh.hold("renames"):`. holding() -> list. HOLD_LONGEST = 600.0.

### Notes for the other lanes, from the fix round (the newest)

- ALL LANES, LOUD, a default changed: record_file.read() now has prev_if_missing=True (the plan's section 2, line 87, says False). A record that is missing beside a good version before reads as that version, how 'prev'. If your record is one the Assistant itself deletes when its work is done (a job note, next-card.json, a waiting list) and you save it with prev=True, pass prev_if_missing=False to read() and update(), or save it with prev=False.
- ALL LANES, LOUD, update() changed: new keyword prev_if_missing=True; with no file, `change` gets want() ([] for want=list); a change that hands back the wrong kind is a TypeError; fall_back=False on a record that is missing beside a good version before raises Unreadable. The plan's line 94 signature is out of date.
- ALL LANES: write_whole(prev=True or a Path) can now raise record_file.Busy when the file is there and will not open (False with patient=False), and OSError when a damaged file's bytes can't be kept aside. Catch OSError or check the return. Never call record_file.set_aside() before a save: it moves the file and brings back the fault this round closed.
- ALL LANES, tests: a test that plays a first-timer by deleting studio.json must delete studio.prev.json too (tests/backup_popup_check.py needed it). The same goes for any record you start saving with prev=True.
- ALL LANES: studio_file.save() refuses settings that load() handed back while the file could not be read, even after a later good read. Load again and change that. save() may raise studio_file.NotSaved (an OSError) when the computer refuses the save.
- ALL LANES: studio_file.set_drive() now also returns False for a drive whose top looks like a card and that the Assistant already uses (not marked mine). Pass a `why` list and show why[0]: it carries the reason and the way out.
- JOB lane and LEAD, must land together with the foundation: backup_popup.py line 1257 calls set_backup_place without picked=True. Until it passes picked=True when the drive or folder was chosen in that opening of the box, the Mac's stop line 'pick it again in the box' does nothing and only the chat (`set --drive`) clears it. If the job lane's half does not land, cut OUR_WORDS['other_session'] and ['other_second'] to 'tell the Assistant'. Worth one joined check: stop, pick again in the box, next start goes through.
- SECOND lane: as the builder said, use studio_file.card_for_place in second_copy.preflight and pass `why` to set_drive.
- COPY lane: unchanged from the builder's notes (pass left_off to ask_words, learn_drive_facts, follow_drive, is_card on --dest and --second, own_disk_full, cant_read). keep_drive_facts has a new optional third argument, was; set_drive passes it for you.
- KITS / POINTS lanes: this_computer._under is unchanged on purpose (kit_points.py calls it). The spelling tolerance is only in _volume_at, so drive_id, is_card and keep_drive_facts have it; drive_of and where.drive_note do not.
- LEAD: tests/library_links_check.py's ALLOWED list now names this_computer.py. Every later lane that adds os.utime(, "r+b" or .truncate( to a script must add itself there with its reason, or GitHub's Mac job fails. Run that test with every lane.
- LEAD: add tests/drive_safety_foundation_check.py to .github/workflows/check-pc.yml (a Mac for sure). Changed tests to commit: tests/library_links_check.py, tests/backup_popup_check.py, tests/skill_text_check.py. Section 2 of docs/drive-safety-fix-plan-2026-12-23.md needs the new read() default and update() signature. Nothing was committed.
- LEAD, to know: a save killed at the wrong instant leaves a hidden scratch file (.studio.json.<pid>.<thread>.tmp) that nothing sweeps, and may leave more than one studio.damaged-... copy of the same damaged file. Harmless litter.
- WORDS lane: one new draft line, studio_file.OUR_WORDS['trouble']. where-things-live should say a studio.damaged-... file is a copy, and that the damaged file itself stays in place until the next save.
- Builder's and reviewers' scratch copies are untouched. The builder's five files as I received them: /private/tmp/claude-501/s/362006796943/scratchpad/fixes/foundation-fix/builder/.

### Notes for the other lanes, from the first build (still true unless the fix round's notes say otherwise)

- ALL LANES: three names differ from the plan or were added. (1) record_file.update has an extra keyword fall_back=True; 'keep the version before but stop on an unreadable record' is prev=True, fall_back=False. (2) record_file.SAME: return it from `change` to save nothing. (3) FOUND_WORDS is a constant that names no drive ('on one of your drives'); studio_file.found_words() gives the line naming the drive.
- ALL LANES: studio_file.save(), set_offered() and anything that saves the Studio File can now raise studio_file.Unreadable (an OSError). Ask studio_file.cant_read() after load() and say studio_file.CANT_READ, or catch OSError. Never treat load() == {} as a first-timer without state() == 'none'.
- ALL LANES: record_file.write_whole(patient=False) returns False on ANY OSError (writing the scratch file or swapping it in); check the return. write_whole needs the parent folder to exist. mark_mine / mark_asked return True/False with the reason appended to a `why` list.
- COPY lane (night.py, backup.py): choose_defaults ask results carry 'left_off'; night.py prints ask_words itself, so pass got.get('left_off', ()) as the 4th argument or the NOT OFFERED way-out line is lost on the backup's own path (studio_file.py defaults already prints it). Call learn_drive_facts('session') once a backup has passed its checks, follow_drive('session') when drive_today says 'elsewhere', and ask is_card / card_like_in_use on --dest and --second (proof p1: `night.py --dest <card>` still copies onto a card; that door is yours). own_disk_full() and cant_read() are one line each at the start. A plain folder left at an unplugged drive's path still reads as 'same' (proof p2 case B).
- COPY lane: flush_drive on a PC only flushes when handed a FILE (pass the manifest); on a Mac it syncs the whole volume and can take a while, so print your one line first. read_past_memory(f) must be set on the open file before the read-back. Use copy_times in place of shutil.copystat.
- SECOND lane: second_copy.preflight still calls card_above directly; switch it to studio_file.card_for_place so a drive marked mine is not refused, and pass a `why` list to set_drive (it now refuses a card and says why). Use drive_today(d, 'second') / OUR_WORDS['other_second'] for the second drive.
- JOB / KITS / any lane with a list that remembers where a backup is (card ledger, queue.json, backup-job.json): store where.drive_note(path) beside the path and ask where.today(path, note). A row with no note is never guessed at. where.today matches by the drive's ID only.
- SORT / SETTLE / RENAME lanes: use this_computer.listing(folder) once per folder and same_entry(a, b, names) per file; name_key for comparing a record's name with a listing. clear_lock_mark only on our own copies. where.locate needs no change in callers.
- PAGES lane (serve_report.py): wrap work kept only in memory (renames waiting their turn) in fresh.hold('renames'); the restart for an update then happens on the first page request after the last hold closes.
- WORDS / INSTRUCTIONS lane: new commands for the parts: `studio_file.py found` (a look; prints FOUND lines and the adopt command), `studio_file.py adopt --home "<path>" --place "<path>"` (only on their yes; with an unreadable Studio File and no version before it sets that file aside and starts the settings from what was found: this is the way out of the CANT_READ dead end, and it is my addition), `studio_file.py set --mine "<drive>"` (only after THEY say the drive is theirs). where-things-live should name studio.prev.json, studio.damaged-*.json, drives.mine, drives.asked and session_label/_id/_rel. Every new line of words is a draft in studio_file.OUR_WORDS, CANT_READ, CARD_WORDS, FOUND_WORDS, this_computer.OWN_DISK_FULL, record_file.UNREADABLE_WORDS / BUSY_WORDS.
- LEAD: tests/drive_safety_foundation_check.py is in no GitHub job; add it to .github/workflows/check-pc.yml (Mac for sure; on Windows several groups skip themselves and the rest is untried). tests/skill_text_check.py has one changed line. Nothing was committed. Scratch copies of the five files as they are on main are in /private/tmp/claude-501/s/362006796943/scratchpad/fixes/foundation/old/.
- LEAD, a behaviour to know before the other lanes land: on a Mac, night.py already stops on drive_moved()'s new 'other' words (exit 2, before anything is copied). That only happens once a Studio File has the drive's ID, which today is only after a drive is saved again (learn_drive_facts is not called by anything yet).

### What the foundation changed that a photographer could notice

- A new small file sits beside the Studio File in the Assistant's home: studio.prev.json (the settings as they were before the last save). A damaged Studio File is kept as studio.damaged-<date>-<pid>.json, never deleted.
- On a Mac the Studio File gains session_label, session_id, session_rel (and second_*) beside the saved drive the next time a drive is saved, when the drive's ID can be read; drives.mine and drives.asked lists may appear. The plain-words mirror (studio-file.md) is unchanged on a Mac. A PC's Studio File is unchanged.
- Saving a memory card as the photo drive or second drive is refused from every door (`set --drive`, `set --second`, the report's next drive, the box, the first backup's choice) with 'That is a memory card. Photos belong on a drive that never gets formatted.'
- A drive with a camera folder (DCIM) at its top is no longer listed by studio_file.drives() unless marked mine (it was already refused when chosen); the first-backup question now carries a quiet NOT OFFERED line for it with the way out.
- A lone drive called Untitled / NO NAME / Untitled 2 with nothing of theirs on it now gets the one yes-or-no question ('Should your photos go on Untitled?') where before it was chosen unasked. Asked once per drive.
- With several drives plugged in, or one that is only being asked about, and in every dry run, no .studio-write-test file is made on any drive any more. A drive that can only be read is still named as not offered.
- On a Mac, a backup now stops before anything is written when a different drive sits at the saved path and the saved drive is not plugged in: 'The drive called <name> that is plugged in today is not the one your photos go on. Plug that one in. If this is your new drive, pick it again in the box, or tell the Assistant.' (night.py already stops on drive_moved's words; this is live now, before the copy lane lands.) Only once the Studio File has that drive's ID on file.
- `studio_file.py set`, `defaults` and the box's writer stop with 'I can't read your settings right now, so I haven't changed anything. Tell the Assistant.' when the Studio File is there and unreadable with no version before; before, they saved a new file over it and every other setting was lost. Any other script that calls studio_file.save() in that state now gets an OSError.
- A studio_file.py command whose save the computer refuses prints 'STOP: I couldn't save that just now, so your settings are as they were. Try again in a moment.' (or the disk-full line) instead of a Python error.
- `studio_file.py cards` no longer lists a drive marked mine.
- where.locate on a day folder two backups shared now leads to the backup put away last. A page server no longer starts over for an update while something holds it (nothing holds it yet).
- The Mac's disk tool is asked about each drive at most once a minute per process instead of once per run: a page server that runs for days notices a swapped drive, and asks a little more often.

And from the fix round:

- Different from the builder's version: `set --drive` or `set --second` on a drive the Assistant already uses that has a camera folder (DCIM) at its top now stops with 'X has a camera folder (DCIM) at its top, so I'm treating it as a memory card. If it is your photo drive, say so.' and the `set --mine` way out. The builder's version saved it. After their yes it saves as before.
- A memory card that sits at the same path as the saved photo drive (both called Untitled) is refused from every door, and nothing is written to it.
- A damaged Studio File stays under its own name until the next save lands; a copy of it appears as studio.damaged-<date>-<pid>.json. A save that fails or is cut off no longer leaves the computer looking like a first-timer's.
- A Studio File that is missing while studio.prev.json is still there comes back from the version before. Someone who deletes studio.json by hand to start over must delete studio.prev.json too.
- With a damaged Studio File, a page waits about a second once, not a second per read (the home page was about 16 seconds a draw).
- A studio_file.py command piped into `head` ends quietly instead of printing 'I couldn't save that just now, so your settings are as they were' after it had saved. Trouble that is not a refused save prints 'Something on this computer got in the way just now. Tell the Assistant.' (a draft).
- A drive path typed in other capitals, or with an accent typed as one letter, is recognised on a Mac: a card is refused, a drive keeps its ID, and `set --mine` works.
- The Mac's disk tool is asked about a memory card (or any drive whose top folder reports no creation time) every 2 seconds of use instead of once a minute, about a tenth of a second each. A disk tool that hangs is asked once a minute instead of every 5 seconds.
- The saved drive's ID is no longer forgotten when the Mac can't say the drive's ID at the moment of a save, so the stop for 'a different drive at this path' stays on.
- A save over a record that is there and will not open is now refused when a version before is kept; before, it saved blind.
- Everything in the builder's own list of behaviour changes still holds, except the first line here.

### Not tried

- Nothing ran on Windows or GitHub. New PC paths are written, not proven: the 3-second wait before a save is stopped by a file that will not open, the quiet end on a closed output (a PC raises another error for a closed pipe and gets the neutral line), and _copy_aside through a PC's rename.
- No real card, card reader or drive. The 'no creation time' rule was tested by faking the Mac's answer for one folder. Whether a real exFAT photo drive reports no creation time for its top folder (and so gets asked every 2 seconds) is not known.
- A real Mac disk tool that hangs: only a stand-in script that sleeps.
- The full-disk proof part B (the Studio File on a full disk) did not reach zero bytes free in my run, so that save went through; part A did reach zero and held. The refused-save path is covered by stand-ins in the test.
- The three failures called 'the same on main' (pc_smoke's dead proxy, shoot_report's queue-url, phone_setup's two) were not rerun on main by me; I rely on the builder and the second reviewer.
- Chrome tests other than backup_popup_check, report_options_check, second_copy_check and report_v26_check; the whole test suite was not swept (about 50 files, listed).
- The first reviewer's e4 (two savers), e6 (two real FAT images), e7 and e10 were not rerun; e10 looks at the real drives and I did not run it. The second reviewer's scripts were not rerun.
- A path in other capitals on a drive that tells capitals apart (a case-sensitive volume): the samefile check is there for it, untested.
- Nobody's hand or eye, and no fresh chat following the new stop on `set --drive` or the new lines. This fix round had no reviewer of its own.
