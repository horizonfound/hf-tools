# BUILD PLAN: post kits point, they don't copy (Dec 15, 2026)

Brief: `docs/post-kits-point-handoff-2026-12-15.md`. Branch `v41-build`. Paths below are under `plugins/the-engine/skills/studio-manager/scripts/` unless said. Nothing here has been run; it was checked by reading the code. **Start each lane from the finished state of the v41 fixes** (kit.py, new_kit_box.py, new_kit_box_js.py, ideas.py, talking_rec.py, posting_queue.py, look_closer.py, single_ideas.py carry uncommitted edits).

## 1. Decided (fixed, from the brief)
1. A new post kit points at photos where they are; nothing copied.
2. Videos point too.
3. Small previews stay, so kit, ideas, calendar look normal unplugged.
4. A plain line before anything that needs the full file (Make my reel, Save slides, Save stories, talking reel).
5. Find my photos: pick a folder, match by name and size, point there.
6. Kits that already hold copies are left exactly as they are.
7. No dragging into the box.
Rules: their files are only read; "can't read" is never "empty" (no renumber, no dropped pick, no 0 count); never a path on a page, a drive is named; new words are drafts and say "the Assistant".

## 2. The one idea
**The pointer record owns the photo numbers.** A number is written once, at add time, in the record. `sheet.json` is re-made only from the record, never from a look at a disk. So no state of a drive can retire a number, pull an unticked file in, or drop a pick. Whether a file can be reached is asked only when a full-size file is needed.

Three kinds of kit, told apart by `kit.json` alone, never converted:
- **copied** (no flag): today's, byte for byte unchanged. + Add photos keeps copying.
- **folder** (`photos_dir`): unchanged.
- **pointing** (`"points": true`): every kit the box makes from now on. No `photos_dir`; `Photos` and `Footage` folders are NOT made.

Every new branch sits behind `kit_points.is_pointing(kit)`.

## 3. Records (all in `<kit>/.kit/`)
`kit.json` gains only `"points": true` (`"source": "box"` as today).

**`kit-points.json`** (+ `kit-points.prev.json` kept at every write; lock `kit-points.lock`; written whole via temp + `this_computer.replace`, `\n` line ends):
```json
{"v": 1, "next": 78,
 "points": {"3fa9c1d2e4b7": {
   "id": "3fa9c1d2e4b7", "what": "photo", "n": 12,
   "name": "IMG_0412.jpg", "place": "/Volumes/G PAPA/Exports/Rachel/IMG_0412.jpg",
   "drive": {"name": "G PAPA", "shown": "G PAPA", "id": "…", "rel": "Exports/Rachel/IMG_0412.jpg"},
   "size": 27113004, "mtime": 1765432100, "head": "<sha256 of first MB>",
   "w": 4000, "h": 6000, "way": "tall",
   "added": "2026-12-15T10:00:00", "run": "<box run id>",
   "was": []},
  "77aa…": {"what": "video", "role": "footage", "name": "IMG_0001.MOV",
   "vname": "IMG_0001 (2).MOV", "vkey": "9c1e22ab01ff", "…": "same place/drive/size/mtime/head/added/was"}}}
```
- `id` = `vault_points.new_id(name, size, head, mtime)`; fixed for life (not recomputed after Find or Use the new versions).
- Photo: `n` given once from `next` (new photos of one add in name order); `next` only rises. `w/h/way` measured at add.
- Video: `role` `footage|talking`; `vname` unique in the kit (casefold NFC, `vault_points._free_vname`); `vkey` = `video.key`'s recipe (`sha1("<vname>|size|int(mtime)")[:12]`) **at add, stored, never recomputed**, so `.kit/footage/<vkey>/` survives a relink or a time shift.
- `drive` from `this_computer.drive_of` (null = the computer's own disk or an unlisted place). `place` never reaches a page. `was`: last 12 earlier places.
- `"cloud": true` while only an iCloud placeholder was seen.

**`sheet.json`** for a pointing kit, written ONLY by `kit_points.relist` (prev kept as `sheet.prev.json`):
`{"points": true, "folder": "<kit>/Photos", "photos": [{"n", "file": "<kit>/Photos/<name>", "w", "h", "way", "kp": "<id>"}], "retired": [], "added": [..], "gone": [], "back": []}`.
The row field is `kp` (not the library's `pt`: no library code may mistake it). `file` is a place that is never there, so an untaught reader finds no file and stops; it never reads a stale one. Row order = `n`.

**`kit-points-finds.json`**: `{"runs": [{id, when, by: "find|follow", folder_name, plan: [{id, from, to}], done, found, not_found}]}`, last 20, written BEFORE the record changes.
**`kit-points-warm.json`**: `{state, done, of, videos_done, videos_of}` for the page line.

Lock rule: writers take `kit-points.lock` (`this_computer.try_lock`); never hold it together with `kit.lock`. `relist` releases it before `kit.update_rec` (numbered). A record that is there and can't be read raises `Trouble` for every writer; a damaged one falls back to prev and is kept as `kit-points.damaged-<date>-<pid>.json`. Readers get `{}` plus `why_unreadable()`, and pages keep the list they have.

## 4. Core module: `kit_points.py` (new)
Imports from `vault_points` read-only: `head_hash`, `new_id`, `what_of`, `place_now`, `_where_now`, `_free_vname`, `forget_drives` (a test pins they exist). `vault_points.py` is not edited by core.

States: `here` (ok), `away` (unplugged, `drive` named), `changed`, `gone`, `cloud`. Usable = `here`.

- `is_pointing(kit, rec=None) -> bool`
- `load(kit) -> {id: pt}`; `why_unreadable(kit) -> str|None`; `class Trouble(Exception)`
- `where(kit, pt) -> {"state", "path": Path|None, "drive": str}`. Over `_where_now`: same size, different time → read first MB; equal `head` = `here` (exFAT/time-zone shift is not a re-export). `cloud_only` asked before any read. Gone on an unlisted place gets the combined plug-in-or-find words.
- `row_file(kit, row) -> Path|None` (the resolver for a `kp` row); `with_files(kit, rows)` (real path, or `<kit>/.kit/not-usable/<name>`)
- `count(kit) -> (photos, videos)` from the record; `photo_names(kit)`
- `videos(kit, role="footage") -> [{"kp","name": vname,"key": vkey,"path","size","state","words"}]`; `video_by_vname(kit, vname)`
- `point(kit, paths, role="footage", run="", progress=None) -> {"ok","added","there","photos","videos","cloud","unread":[names],"ids","numbers","words"}`. Refuses links, non-finished kinds, files inside the Assistant folder. Same file twice = `there`. One save.
- `relist(kit) -> {"same","added":[n],"rows"}`. Pure function of the record; refuses to write fewer rows than the list before unless the record truly has fewer.
- `warm(kit, ids=None, progress=None) -> {"photos","videos","waiting":[ids]}`. 520 + 1600 per photo (`arrange.make_one`), video facts; with `background=True` also strips and a 540p copy for EVERY pointed video. Safe twice.
- `check(kit, numbers=None, vnames=None, sizes=None) -> {"ok","state": "ok|away|cloud|changed|gone|mixed","drive","stuck":[{"n"|"vname","what","state","drive"}],"words","find": bool,"accept": bool}`. `forget_drives()` first. Checks only; copies nothing. `sizes` (designer): a photo whose needed 2400/4320 copy is already kept is not stuck.
- `status(kit) -> {"points": true,"state","drive","words","find","accept","warm","photos","videos"}`; cached 3 s; no path, no file name. Carried as `"pts"` in every page's state answer.
- `find(kit, folder) -> {"ok","found","already","not_found","names_missing":[≤5],"words"}`
- `accept_changed(kit) -> {"ok","n","words"}` (Use the new versions: size, time, head re-recorded; same id and number; new small copies, old kept)
- `follow(moves, by="rename") -> {kit: n}`; `pointing_into(folder) -> [{"kit","shown","photos","videos"}]`
- `banner_tag(kit) -> html` (one self-contained strip: line + button; polls status); `BANNER_CSS`
- CLI: `kit_points.py status|check|where "<kit>" <n>|find "<kit>" "<folder>"`.

Routes (no new dispatch line needed: `posting_queue.py` hands only fixed path tuples to `new_kit_box`, so these ride existing paths, handled at the top of `new_kit_box.handle_get/handle_post` before any tray is loaded, same guard): `GET /box-status?points=<kit folder>` → status; `POST /box-open {"what": "find"|"accept", "kit"}` (find opens `this_computer.pick_folder` under `_PICKING`).

Core's edits elsewhere: `arrange.photo_path` (row with `kp` → `row_file`), `arrange.photo_key` (`kp:<id>/<name>`); `kit.sheet` (pointing → `relist`, beside the vault branch); `kit.photo_list`/new `kit.photo_count` from the record; `kit.build`/`rebuild_carousel`/`facts`/`show` go through `check` + `with_files`; kit page: + Add photos drawn for a pointing kit, no Open the Photos folder button, Find my photos in its place, `banner_tag`; `kit_ready`: a pointing kit with a readable record is `ready` whatever the drive does, never `none`; `posts.kits` counts from the record.

## 5. The box (`new_kit_box.py`, `KIT_POINTS = True`)
- `start_run`, mode `kit`: every ticked item with `from == "picked"` → `run["points"]` `[{item, src, kind, size, mtime_ns}]`, logged first; `moves` empty; `_room` counts nothing for them. Only ticked ids are ever used.
- `_ensure_kit`: record with `"points": true, "making": true`; no `Photos`/`Footage` mkdir.
- `finish_run`: `kit_points.point` → `run["pointed"]` logged → `relist` → `warm` (photos + video facts, progress "Getting your photos ready: 12 of 76") → `rec["photos"]` = names, `making` removed → background warm (strips, 540p) with the kit page line. Unreachable at that moment → `unread`, run stays `waiting` (today's pattern); nothing is numbered for a file not pointed.
- Mode `add`: on a pointing kit → same road, next numbers. On a copied kit → copies, exactly as today (`ADD_TO_OLDER_KIT = "copy"`). On a folder kit → refused as today. `add_refusal` lets a pointing kit through.
- Modes `single`, `vault`, `add` on the standing Single posts kit, `_plan_moves`, `copy_run`, `run["moves"]`: untouched.
- Words redrafted on the pointing road only (folder window prompt, Copying n of N, room line).

## 6. Small copies
At add, inside the run, before "done": 520 and 1600 of every photo; each video's facts. Right after, in a background job: strip stills and a 540p copy of every pointed video (also H.264, which has none today). Anything still waiting is retried when a page of that kit opens with the file reachable. Designer 2400/4320 are still made at first Save and need the drive then. iCloud-only: pointed and numbered, no copy until it lands.

## 7. Words (drafts; never a path)
- away: "Your photos for {shoot} are on {drive}. Plug it in to keep going." ("Your videos…", "Your photos and videos…"; some: "{n} of your photos for {shoot} are on {drive}…"; no name: "…are on a drive that isn't plugged in.")
- gone: "The Assistant can't find {n} of your photos for {shoot} where they were. If they're on a drive, plug it in. If you moved or renamed the folder, press Find my photos."
- changed: "{n} photos in {shoot} were saved again since you added them." [Use the new versions]
- cloud: the library's iCloud lines.
- warm cut short: "{n} videos weren't ready before {drive} was unplugged. Plug it in and they'll finish by themselves."
- box done: "Your post kit is ready. Your photos stay where they are: nothing was copied or moved."
- folder window: "Pick the folder with your finished photos and videos. The Assistant uses them where they are. Nothing is copied or moved."
- CapCut made: "CapCut uses your photos and videos where they are. Keep {drive} plugged in while you work in CapCut."
- record: "The Assistant can't read this post kit's record right now. Try again in a moment."
The strip sits under each page's top bar with its button beside the sentence; a gate's words come back in the slot beside the button pressed.

## 8. Find my photos
Button: on the strip when state is gone (small "Moved them? Find my photos" link when away) AND always on the post kit page. Walk the picked folder (`posts.walk` rules; cloud-only never opened), index by (folded name, size). For each point NOT `here`: same name AND same size AND first MB equals `head`. Several: path tail most like the old, else first by name. `changed` points are not touched. Plan logged, then one save: `place`, `drive`, `mtime` replaced, old place onto `was`; `id`, `n`, `vname`, `vkey` unchanged. Then `warm`. Words: "Found 74 of your 76 photos and all 3 videos in {folder name}. 2 photos weren't there, so they stay as they were." / "None of them are in that folder. Nothing was changed." Twice: "Everything is already found. Nothing was changed."

## 9. Renames, a PC, iCloud
- `rename_shoot.py` folder rename and `join_shoots.py`: FOLLOW via `kit_points.follow(moves)` (a point moves only when its place equals the old path exactly and the file at the new has the recorded size; logged first; safe twice; an unreadable kit record is named, never guessed).
- `rename_shoot.py --files`: REFUSED while `pointing_into(folder)` is non-empty (existing `has_kit` words).
- By hand in Finder: gone → Find my photos.
- PC: `drive.id` + `rel` re-find the file under a new letter (`place_now`); shown as "Big Kahuna (E:)". Network share: `drive` null → combined gone line.
- iCloud: `cloud_only` first everywhere; `cloud_fetch` (Mac) at most every 2 min; PC line. No percent.

## 10. NOT touched
Older copied kits and folder kits (a test compares their `.kit` records before/after). Single posts kit, hard links, `link_into`, `one_video.py`. The library's own pointing and copy-on-use. Doors that still copy and stay so: chat "make my posts" (`posts.bring`/sort), `new_shoot.make`. `this_computer.py`, `create_dialog.py`, `edit_queue.py`, `find_exports.py`, `bring_older*.py`. Songs: `<kit>/Music` only for a pointing kit.

## 11. Lanes (disjoint files; lane 0 first, alone, with reviewers + fix round; 1 to 6 in parallel; 7 last)
| Lane | Files | Delivers |
|---|---|---|
| 0 Core | `kit_points.py` (new), `new_kit_box.py`, `new_kit_box_js.py`, `kit.py`, `posts.py`, `arrange.py`, `kit_ready.py`; tests `kit_points_check.py`, `kit_points_box_check.py`, `kit_points_old_kits_check.py`, `new_kit_box_check.py`, `fake_kit.py` (pointing-kit maker) | sections 3 to 8 |
| 1 Reel | `reel_page.py`, `footage.py`, reel skill `reel.py`, `steady.py`, `timing_fix.py`, `capcut.py`; `kit_points_reel_check.py` | `list_videos` branch for Footage and Talking roles (the `_pointed_videos` pattern: kept facts, `away`, key = `vkey`); `/reel-video`, `/reel-strip` serve kit copies when away; `relist_if_changed` never compares a folder; `check` before `_make` (preview too), Save my video, `reel.py make`; `kit_numbers` points branch; `list_songs` skips the photos folder; `steady.py --kit`; vault member listing reads a member's `kit_points.videos`; `"pts"` + strip |
| 2 Talking | `talking_rec.py`, `talking_page.py`, reel skill `talking_make.py`; `kit_points_talking_check.py` | `away` beside `gone` in `video_state`/`make_problem`; `check` before Edit my video and Make; `choose_video` points (role talking) on a pointing kit; Add buttons open the box; strip |
| 3 Designers | `design.py`, `design_js_save.py`, `design_js_core.py`, `design_first.py`; `kit_points_design_check.py` | check-only gate with `sizes` before Save slides/stories, before the photo-marks compare (away is never "exported again"); `_post_photos` skip; strip |
| 4 Ideas | `ideas.py`, `ideas_page.py`, `look_closer.py`, `single_ideas.py`, `photo_words.py`; `kit_points_ideas_check.py` | `footage_clips`/`new_clip_since` from the record (`added`); cards from kit copies when away, no `.done` mark on a card with a photo missing; save never refuses because a drive is out |
| 5 Library members | `vault.py`, `vault_points.py` (`_refuse_place` only), `vault_page.py`, `library_page.py`, `single_posts.py` (`_clip_path`/cover only); `kit_points_library_check.py` | `row_file` member branch; relist twin check record to record; `_signature` watches `kit-points.json`; `clip_count`; `resolve` clip branch; away told from gone |
| 6 Home, queue | `posting_queue.py`, `home_base.py`, `post_kits.py`, `home.py`, `home_photos.py`, `wrapped.py`, `canva_kit.py`; `kit_points_home_queue_check.py` | thumbs and grid tile from the 1600 copy; a cover never popped when away (`Photos/#<n>` for `kp` rows); counts from the list; card pictures via `copy_to_serve` |
| 6b Renames | `rename_shoot.py`, `join_shoots.py`; `kit_points_rename_check.py` | section 9 |
| 7 Last | `tests/kit_points_whole_check.py`, instruction parts, `CLAUDE.md` note, `release.json`, `check-pc.yml` | whole walk; reviewers on 0, 1, 2, 5, 6b; three on the join |

## 12. Tests (pretend kits, scratch `STUDIO_HOME`, `STUDIO_DRIVES_FOR_TESTS`, `STUDIO_CLOUD_FOR_TESTS`, `STUDIO_PICK_FOLDER_FOR_TESTS`, `STUDIO_NO_WINDOWS_FOR_TESTS`; Python 3.12 and Apple's 3.9; each rule's check seen to fail with the guard out)
- Core: drive pulled → no number, count, pick or list changes; unticked never in; two same-name files = two numbers; point twice writes nothing; cut-off run finished; unreadable record stops writers, damaged falls back; `next` never reused; time-only shift = here; re-export = changed, used only after accept; Find never takes a size or head mismatch, twice writes nothing; PC letter change followed; copied and folder kits byte-identical; nothing ever written outside `.kit`; source files' hashes unchanged.
- Each reader lane: every page state and gate with the drive in, pulled, back; words carry the drive name and no path; nothing made from a not-usable row.
- Renames: folder rename and join followed, cut-off follow finished, `--files` refused.
- Whole: one kit through the box, every page in hidden Chrome, drive pulled, gates, drive back, folder renamed by hand, Find twice.

## 13. Open for Dustin and Nicole (built meanwhile)
1. Message and button words → the drafts in section 7.
2. Where Find my photos sits → both (strip and post kit page).
3. + Add photos on an older copied kit → copies.
4. Keep a copy on a kit → not built (`KEEP_A_COPY = False`).
5. A photo saved again under the same name → held as changed until "Use the new versions" (one constant makes it follow).
6. Videos' small copies finish in the background after "done" → or make the box wait.
7. `--files` refused, folder rename and join followed.
8. Chat "make my posts" and `new_shoot.make` still copy.
9. A single post from a library file on another drive is still a full copy.
10. CapCut shows media offline with the drive out (one line says so).
11. Songs beside the photos are no longer listed for a pointing kit.

## 14. Not proven
No real drive, unplug, iCloud file, CapCut or PC. First real test: one Nicole-sized kit from an external drive, drive pulled with every page open.
