#!/usr/bin/env python3
"""Your library (Nicole's v36, section 13 and 13b with its rounds, Dec 1; her approved mock-up).

"My vault" stops being a post kit and becomes Your library: every photo and clip from every shoot, plus anything they
add, in one place to search. Only SINGLE POSTS draw from it. Post kits are unchanged.

UNDER THE HOOD the library IS the vault's catalog (vault.catalog: the vault's numbered list of references to every
shoot's photos, every shoot's clips, and what was added to the vault itself, pointed at where it is), plus the photos
that were dragged into single posts (the standing Single posts kit's own Photos), shown as their own group. Nothing
here writes a shoot.

ONE ID PER THING, the same on the page, in the chat's command and in the box (never a path):
    p<n>                      a photo by its number on the vault's list
    s:<standing kit>:<n>      a photo dragged into a single post (the standing Single posts kit's own list)
    c:<shoot folder>:<clip>   a clip, by its shoot's folder name ("" for one added to the library itself) and its id

MAKING A SINGLE POST FROM THE LIBRARY goes through the one box that adds files (new_kit_box.py, mode "single"): a tray
is filled with the library items (resolve(): the files where they are now), and the box's own detached job puts them
in the standing Single posts kit and opens the post's page (single_posts.finish). A library file is POINTED to there
with a HARD LINK (new_kit_box._link: the same file on the drive under a second name; no second copy, no extra space;
taking it out of the post never touches the shoot's file). Only on the same drive, and only when the drive makes the
link; anywhere else it is the box's usual checked copy. The kit's record of the move says "linked": true. Why a file
in the kit at all: the reel page and the designers read a single post's photos and videos from the standing kit's own
folders (single_posts.scope).

THE CONTRACT the other lanes code against (the plan, "The contract between the lanes"):
    section_html(kit_folder, piece, kind) -> str    the From your library section (its styles, its script), self
                                                     contained; saves through POST /single-library-add {kit, piece, ids}
    link_into(kit_folder, ids, sub, piece=None) -> [{name, linked, from_id, from_ids}] library files into the standing kit's
                                                     Photos / Footage / Talking, as links where they can be, checked
                                                     copies otherwise, never over a file; the plan is in the box's log
                                                     first. piece ("talk:<id>", "reel:<id>", "design:<id>") joins them to
                                                     that single post, now and when a cut-off run is finished; with no
                                                     piece they are nobody's (the caller joins them), never the open reel's
    (section_html's script sends piece "reel:<the reel the page shows>"; POST /single-library-add refuses a page a
     step behind with 409 {why: "newer"})
    is_standing(kit_folder) -> bool                  the one kit allowed an empty numbered list

Routes (posting_queue.py hands them over; every POST behind arrange.guard, every GET only for this server's own page):
    GET  /library               the page
    GET  /library-data          {ok, vault, shoots, photos, clips, everyday, reading}: names, numbers and ids only
    GET  /library-picks         what the Assistant last picked for them: {ok, words, ids, at}
    POST /library-make {kind, ids}         a single post from these: {ok, tray} (the page follows /box-status?tray=)
    POST /box-library  {tray, ids}         (through new_kit_box.handle_post) library items into a box's tray
    POST /single-library-add {kit, piece, ids}   from a single post's own page: into THAT post, as links; the answer
                                           {ok, added: [names], photos: [numbers], clips: [ids], words}
    POST /single-empty {kind}              a new single post with nothing in it yet: {ok, url}

Commands (for the chat; the instructions are in parts/library.md, "Your library"):
    library_page.py find "<words>" [--photos | --clips]   what matches, with the ids the page and pick use
    library_page.py pick --for "<their words>" p12 p15 "c:2026-09-23 Hannah:m1-3fa2c1" ...
                        mark these chosen on the page ("The Assistant picked 8 photos for ..."); also takes plain
                        vault numbers (12 15 20-24)
    library_page.py pick --clear
    library_page.py status          how far the library's photos have been read for search (the tag run)

Faults of hers fixed rather than copied (her practice copy, Dec 1): an add from a post's own page copied under the
box's lock with no plan in any log, so a cut-off add was finished by nobody (ours goes through the box's own run:
the plan in box-adds.json first, finished by the next run, safe twice); what the Assistant picked was written over
with no version before (ours keeps library-picks.prev.json); a bare "Nothing matches that yet." while the photos were
still being read (section 8: ours says so); a search needed the chat before "laughing" found anything (the tag run
starts by itself when the library is opened or something comes in). Python 3.9, standard library only. A PC: the
same, without smiles (no Core Image there; the page says nothing of it, the search still works on tags and names).
"""
import argparse
import html
import json
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import addons  # noqa: E402
import studio_file  # noqa: E402
import this_computer  # noqa: E402
import vault  # noqa: E402

HOME = Path(os.environ.get("STUDIO_HOME", Path.home() / ".studio"))
PICKS = "library-picks.json"
PICKS_PREV = "library-picks.prev.json"
IDS_MOST = 400
POST_CAP = 40000
GET_ROUTES = ("/library", "/library-data", "/library-picks")
POST_ROUTES = ("/library-make", "/box-library", "/single-library-add", "/single-empty")
KINDS = ("photos", "bts", "broll", "talking", "carousel", "stories")
PHOTO_ONLY = ("photos", "carousel", "stories")
VIDEO_EXTS = (".mov", ".mp4", ".m4v")
LINK_WAIT = 120.0                       # seconds an add from a post's own page waits for the box's lock

# Hers, from the approved mock-up and v36 section 13, whole.
WORDS = {
    "crumb": "Your library",
    "h1": "Your <em>library.</em>",
    "lede": "Every photo and clip you have, from every shoot, plus anything you add. Make a single post from any of it.",   # round 8 (Nicole's mock-up, Dec 3)
    "clips": "Clips",
    "photos": "Photos",
    "select": "Select several",
    "select_done": "Done selecting",
    "add": "+ Add to my library",
    # round 8 (Nicole, Dec 3: "if the search bar is not going to work, there shouldn't be a search bar"): no search box
    # on Your library or in From your library; finding is "Or tell the Assistant what to find"
    "every_shoot": "Every shoot",
    "ask": "Or tell the Assistant what to find",
    "ask_p": "It looks through everything in your library and picks the best ones. They show up chosen here, and you can tap any off or add your own.",
    "ask_ph": "For example: “My 10 best photos of moms laughing, from any shoot.” or “Behind the scenes clips of me at the beach.”",
    "ask_then": "Then copy this into the chat:",
    "ask_line": "Pick from my library",
    "copy": "Copy",
    "copied": "Copied",
    "picked": "The Assistant picked {what} for “{words}”. Tap any to take it off, or tap others to add them.",
    "nothing": "Nothing matches that yet.",
    "make_one": "Make a single post with this",
    "make_one_p": "It opens as a new single post, with this already in. Anything else from your library can be added there.",
    "make_many": "Make a single post with these",
    "clear": "Clear",
    "what": "What do you want to make?",
    "k_photos": "Just photos", "k_photos_s": "Your photos on the beat of your song.",
    "k_bts": "Behind the scenes", "k_bts_s": "Your clips and photos together.",
    "k_broll": "B-roll", "k_broll_s": "Only clips, cut on the beat.",
    "k_talking": "Talking to camera", "k_talking_s": "You talk, and photos go with what you say.",
    "k_carousel": "Carousel", "k_carousel_s": "Slides people swipe through.",
    "k_stories": "Stories", "k_stories_s": "A set of Instagram stories.",
    "in_post": "In this post: {what}.",
    "fit_photos": "Just photos uses only the photos, so the clips wait in your library.",
    "fit_photo_kinds": "Carousels and stories hold photos, so the clips wait in your library.",
    "fit_broll": "B-roll is only clips, so the photos wait in your library.",
    "cancel": "Cancel",
    "make_it": "Make it",
    "g_reel": "A reel", "g_or": "Or",                                  # v37: the kinds in two groups, like + New single post
    "make_my": "Make my {what}",                                       # v37: the button, once a kind is picked
    "what_photos": "photo reel", "what_bts": "behind the scenes reel", "what_broll": "B-roll reel",
    "what_talking": "talking reel", "what_carousel": "carousel", "what_stories": "stories",
    "choose_title": "Choose from your library",
    "add_to_post": "Add to my post",
    "chosen": "{n} chosen",
    "close": "Close",
    "seconds": "{n} seconds",
    # section 8 and 13 ("Also needed"): the library's own progress line, and never a bare "Nothing matches that yet."
}

# Ours, every one a draft for Dustin and Nicole (the reason beside each).
OUR_WORDS = {
    "tab_title": "Your library",                                        # the browser tab
    "loading": "Loading your library…",                                 # before the first answer
    "cant_reach": "I can't reach your library right now.",             # the data route failed
    "none_yet": "Your library is empty so far. Every post kit you make joins it by itself, and + Add to my library brings in older shoots.",   # no shoot has a photo or clip
    "no_vault": "Your library isn't set up yet. Press + Add to my library on Your library and it's made for you.",   # ours (v42): no vault folder yet (Open my library is off Your post kits now; + Add to my library makes it)
    "lib_away": "Your library is on a drive that isn't plugged in. Plug it in to see it.",   # ours (v42): the photo drive is away (was the first-time how-to, or "not set up yet")
    "no_vault_go": "Your post kits",                                    # where that line points
    # v42 (Nicole, Dec 15, her approved mock-up): the first-time how-to (first_time.py's look), her words
    "ft_lead": ["As photographers, our photos and videos live in a million different places: old shoots in different folders, behind the scenes on your phone, clips from different shoots saved all over.",
                "Your library brings it all into one place. You link your folders, and they stay right where they are, so it doesn’t take up space on your drive. Then whenever you want to make a single post, everything is here, and you don’t have to go searching for it.",
                "Every single post is made from what’s in your library. You can start one right here, or from the Single posts page."],
    "ft_steps": [["Link your folders.", "Press + Add to my library and choose a folder. Your post kits are already in your library, so you don’t need to add them."],
                 ["Find what you want to post.", "Choose a shoot from the list to see its photos and videos. Or, under “Or tell the Assistant what to find,” type what you’re looking for, and I’ll find it for you."],
                 ["Know what you want to post? Make a single post.", "Tap the photos and videos you want, then press Make a single post and choose a reel, carousel or stories."],
                 ["Not sure what to post? Get ideas.", "Open your single post ideas from the Single posts page, and I’ll come up with ideas made from everything in your library."]],
    "ft_note": "These steps go away once your library has photos in it.",
    "added_group": "Added to your library",                             # the group for what was added to the library itself (hers said "Added to my vault")
    "singles_group": "Added in single posts",                           # the group for photos dragged into single posts
    "pick_first": "Pick what you want to make first.",                 # Make it with no kind
    "need_photo": "{what} needs at least one photo. Choose a photo too, or pick another.",   # a photo kind with no photo chosen
    "need_video": "{what} needs a clip. Choose a clip too, or pick another.",               # B-roll or Talking with no clip chosen
    "fit_talking": "Talking to camera uses one video, so the other clips wait in your library.",   # her fit lines have no talking one
    "making": "Making your single post…",                               # after Make it
    "opening": "Opening it now…",                                       # the job is done
    "didnt": "That didn't work. Try again in a moment.",               # anything that failed
    "not_running": "The Assistant isn't running right now. Ask the Assistant to show your library.",   # the page opened as a file
    "gone_some": "{n} of those aren't in your library anymore, so they were left out.",   # an id that names nothing now
    "away": "This one isn't where it was right now (its drive may be unplugged), so it can't go in a post yet.",   # a pointed file away
    "one_clip": "1 clip", "many_clips": "{n} clips", "one_photo": "1 photo", "many_photos": "{n} photos",   # the counts in her bar
    "and": " and ",                                                     # between the two counts
    "getting_clip": "Getting this clip ready to play…",                 # a shoot's video needs its small copy first
    "getting_photo": "Getting this photo ready…",                       # version 14: a photo with no post kit of its own has its big copy made the first time it is opened big (the pickers' own line, arrange_page)
    "cant_play": "This clip can't be played here right now. It is still in its shoot.",   # it never came
    "add_shoot": "Add an older shoot (a folder)",                       # + Add to my library, the first way
    "add_files": "Add photos or clips",                                 # + Add to my library, the second way (the box)
    "add_say": "Your library points to them where they are: nothing is moved, and nothing is copied until you use one.",   # under the two
    "videos_wait": "A video you add shows in Clips once a clip is made from it on a reel page.",   # under the add row: Clips lists clips, not whole videos (review, Dec 2: a video added showed nowhere and nothing said why)
    "add_picking": "Pick the folder in the window that just opened…",  # while the folder window is up
    "photo_of": "A photo from {shoot}",                                 # a photo tile's name for a screen reader
    "tray_h": "From your library",                                      # the section on a single post's own page
    "tray_p": "Every shoot, plus anything you added. Tick what you want, then Add to my post. Your library's own file is used: nothing is copied.",   # under the section's heading: what it is and that a link, not a copy, goes in
    "tray_go": "Add to my post",                                        # the section's one button (her Add to my post, kept as the button's name)
    "tray_adding": "Adding…",                                           # on the button while the link is made
    "tray_added_photos": "In. It's at the end of your photos above.",   # the designer took them with no reload
    "tray_tap": "Tap a photo to put it in.",                           # v37: one tap
    "tray_talk_p": "Drag a photo onto your script to put it with those words. Or tap it to add it to your post.",   # v37: the talking page
    "tray_going": "Putting it in…",          # ours (v37): the tray says it is working after the tap
    "tray_added": "In. Your post is opening again with it…",            # the reel page opens again in place
    "tray_clips": "Clips", "tray_photos": "Photos",                     # the section's name when a page has both
    "tray_none": "Nothing in your library yet.",                      # the section with an empty library
    "busy": "Something is being added right now. Try again in a moment.",   # the box's lock is held
    "for_talking": "Choose the video you'll talk in (and any photos to go with it), then press Make a single post with these.",   # /library?for=talking
    "prev": "Back through your library",                                # v37: ‹ on a photo opened big
    "next": "Forward through your library",                             # v37: ›
    "of": "{i} of {n}",                                                 # v37: under it
    "back": "Back",                                                     # ← Back on the two windows
    "single_posts": "Single posts",                                     # a dragged-in photo's search text carries it
    "reading_pc": "",                                                   # a PC: nothing is said of smiles
    "add_started": "Your library is being added to in the background. It shows here as it comes in.",   # a folder add running
    "locked": ("{n} of these {are} locked on your {computer}, so {they} couldn't be brought in. "   # T2 (v26 drive safety): locked on the computer, so neither linked nor copied in
               "Unlock {them} (in {files}, Get Info, untick Locked) and add {them} again."),
    "locked_pc": ("{n} of these {are} marked read-only on your {computer}, so {they} couldn't be brought in. "    # T2: the same, in a PC's words
                  "Untick Read-only (in {files}, Properties) and add {them} again."),
}


def say(msg):
    try:
        print(msg, flush=True)
    except (BrokenPipeError, OSError, ValueError):
        pass


def _now():
    return datetime.now().isoformat(timespec="seconds")


def _nice_day(iso):
    import vault_page
    return vault_page._nice_day(iso)


# ---------------------------------------------------------------- the contract

def _standing():
    try:
        import single_posts
        return single_posts.standing_kits()
    except (Exception, SystemExit) as e:  # noqa: BLE001  (the library shows without that group)
        say(f"library: the Single posts kit couldn't be read ({e.__class__.__name__})")
        return []


def is_standing(kit_folder):
    """The one kit allowed an empty numbered list: the standing Single posts kit, by its folder name (a page's word,
    never a path)."""
    try:
        import arrange
        import single_posts
        kit = arrange.kit_by_name(kit_folder) if isinstance(kit_folder, str) else Path(kit_folder)
        return kit is not None and single_posts.is_standing_kit(kit)
    except (Exception, SystemExit):  # noqa: BLE001
        return False


def section_html(kit_folder, piece, kind):
    """The From your library section a single post's own page drops in: its styles and one inline script (the
    designer lets no script be loaded by address). `piece` is "photos" or "clips"; `kind` the reel kind, or
    "carousel" / "stories" (the designers). The script fills the mount it comes with (a div the lane places where
    the section belongs) and saves through POST /single-library-add {kit, piece, ids}."""
    where = "design" if kind in ("carousel", "stories") else "reel"
    piece = "clips" if piece == "clips" else "photos"
    reel = ""
    if where == "reel":
        try:                                    # the reel this page shows, so Add goes into IT and no other window's
            import arrange
            import reel_page
            import reels
            kit = arrange.kit_by_name(kit_folder) if isinstance(kit_folder, str) else Path(kit_folder)
            if kit is not None:
                reel = str(reels.current(reel_page.load(kit), reel_page.REEL_FIRST) or "")
        except (Exception, SystemExit):  # noqa: BLE001  (then it sends "reel": the open one, as before)
            reel = ""
    return (f"<div class='libtray-mount' data-piece='{piece}'></div>"
            + single_tray_part(where, kind, kit_folder, piece, reel=reel))


def link_into(kit_folder, ids, sub, piece=None):
    """Library files into the standing Single posts kit's `sub` folder ("Photos", "Footage" or "Talking"): a hard
    link where the drive makes one (the same file, a second name), a checked copy otherwise, never over a file that
    is there. The plan goes into the box's own log (box-adds.json) before a byte moves, so a run cut off is finished
    by the next box run, and the same ids twice add nothing twice. Returns [{name, linked, from_id}] for what is in
    now (a file that could not be reached is left out, and the log says so). Lane R calls it for the talking video.

    Whose files they are is written in the run before the plan: `piece` ("talk:<id>", "reel:<id>", "design:<id>",
    a single post's piece) joins them to that post, now and when a cut-off run is finished later; with no piece the
    run is marked a library link ("library") and NOBODY's, so finishing it never puts the files on whichever post is
    open at that moment (the caller joins them)."""
    import arrange
    import kit as kit_mod
    import new_kit_box as B
    import new_shoot
    import single_posts as SP
    if sub not in SP.FOLDERS:
        raise B.Trouble(OUR_WORDS["didnt"])
    kit = arrange.kit_by_name(kit_folder) if isinstance(kit_folder, str) else Path(kit_folder)
    if kit is None or not SP.is_standing_kit(kit):
        raise B.Trouble(B.OUR_WORDS["no_kit"])
    if piece is not None and SP.post_of_piece(kit, piece) is None:
        raise B.Trouble(SP.OUR_WORDS["gone"])          # a piece that is no single post's: nothing is linked for it
    held = []
    items, _left = resolve(ids, held, use=True)         # N23: about to be linked or copied: the first megabyte is asked too
    if held:                                            # ours (kit points): one is on a drive that isn't plugged in: said, and nothing is put in
        raise B.Trouble(vault.stuck_words([x["at"] for x in held]))
    if not items:
        return []
    full = studio_file.own_disk_full()                  # T22 (v26 drive safety): the tray and the notes go on the computer's own disk
    if full:
        raise B.Trouble(full)
    out = []
    with kit_mod._held(B.LOCK, LINK_WAIT) as got:
        if got is False:
            raise B.Trouble(OUR_WORDS["busy"])
        try:
            h, _there = new_shoot.where_home()
        except new_shoot.Trouble as t:                  # its own plain line (T20, T48), before a tray is made
            raise B.Trouble(str(t))
        with B._TRAY:
            tray = B.tray_new("add", kit.name)
            into_tray(tray, items)
            B.tray_save(tray)
        # room first: a file that can't be linked here (another drive, no links) is copied in full
        try:
            B._room(kit, sum(it.get("size") or 0 for it in tray["items"] if not B._may_link(it.get("src"), kit)))
        except B.Trouble:
            B._clear_tray(B.tray_dir(tray["id"]))
            raise
        log = B.read_log(h)
        run = {"id": tray["id"], "mode": "add", "started": _now(), "status": "copying", "moves": [], "kit": kit.name,
               "name": SP.WORDS["h1_plain"], "ask": {"make": None, "kind": None, "piece": piece, "into": sub, "library": True}}
        log["runs"].append(run)
        B._plan_moves(run, tray["items"], kit, {"photo": sub, "video": sub})
        B.write_log(h, log)                     # the plan first, before a byte is moved
        got, locked = _past_locked(B, h, log, run, kit, lambda: B.copy_run(h, log, run, lambda **k: None))
        copied, there, bad, gone = got or (0, 0, [], [])
        if locked:                              # T2: more than one pass: what is in is counted from the plan itself
            there = sum(1 for m in run["moves"] if m.get("done") and m.get("there"))
            copied = sum(1 for m in run["moves"] if m.get("done")) - there
        if piece is not None and (copied or there):
            SP.added(kit, run, join_reel=False)
        if sub == "Photos" and (copied or there) and (copied or _unlisted(kit, run)):
            # (the join's rehearsal) only when a photo is new to the kit's list: run twice, nothing is numbered again
            # (numbering again made a new list stamp, so the post's reel record changed with nothing added)
            B._number(kit, "add")
        if piece is not None and (copied or there):
            SP.join_reel_of(kit, run)
        run["status"] = "problems" if bad else ("waiting" if gone else "done")
        run["finished"] = _now()
        if locked:
            _close_locked(run, locked)
        B.write_log(h, log)
        B._clear_tray(B.tray_dir(tray["id"]))
        by_item = {it["id"]: it for it in tray["items"]}
        for m in run["moves"]:
            if not m.get("done"):
                continue
            it = by_item.get(m.get("item")) or {}
            lib = list(m.get("lib") or it.get("lib") or [])
            # (v36 fix round) every library id the move carries: two clips cut from one video are one file and one
            # move, and each clip must reach the caller (from_id stays the first, as before)
            out.append({"name": m["dst"], "linked": bool(m.get("linked")), "from_id": lib[0] if lib else "",
                        "from_ids": [str(x) for x in lib if x]})
    if locked:                                  # T2: said, never passed over; with nothing in at all it is the answer
        line = _locked_words(len(locked))
        if not out:
            raise B.Trouble(line)
        say("library: " + line)
    return out


def _locked_words(n):
    one = n == 1
    return OUR_WORDS["locked_pc" if this_computer.WINDOWS else "locked"].format(
        n=n, are="is" if one else "are", they="it" if one else "they", them="it" if one else "them",
        computer=this_computer.COMPUTER, files=this_computer.FILES_APP)


def _partials(kit, run):
    """The half-copy names (posts.copy_checked's "<name>.studio-partial") in the folders this run puts files into,
    as they are right now: {(folder, name)}. Only names are read."""
    out = set()
    for into in {str(m.get("into") or "") for m in run.get("moves") or []}:
        try:
            out |= {(into, n) for n in os.listdir(kit / into) if n.endswith(".studio-partial")}
        except OSError:
            pass
    return out


def _half_copy_of(m):
    return str(m["into"]), str(m["dst"]) + ".studio-partial"


def _past_locked(B, h, log, run, kit, step):
    """Do `step` (the box's own copy_run or finish_run on this run) and get past files that are LOCKED on the
    computer (T2, v26 drive safety: the camera's Protect mark, or Locked in Finder). Such a file can't be given a
    second name, so it is copied; the copy took the lock with it, could then be neither given its real name nor
    taken away again, and every press stopped there for good.

    First, a locked half-copy an earlier try left for a file of this plan is taken away (whichever version left
    it, and whether or not the original has been unlocked since). Then, when the step stops on a half-copy this run
    has just made, that half-copy is taken away too, its line is moved out of the plan into the run's own "locked"
    list (so the log never says it was unticked, or done), and the rest carry on. Both only through
    vault_points.drop_locked_half_copy, which removes nothing but a byte-for-byte copy of our own. Any other stop
    is passed on exactly as it came. Call it with the box's lock held.

    Returns (what the step answered, or None when no line is left to copy; the lines left out). On an ordinary day
    the step runs once and this only reads the names in the folder."""
    import vault_points
    was = _partials(kit, run)
    if was:
        for m in run["moves"]:
            at = _half_copy_of(m)
            if at in was and vault_points.drop_locked_half_copy(kit / at[0] / at[1], m["src"]):
                was.discard(at)
    locked = []
    while True:
        try:
            got = step()
            break
        except B.Trouble:
            m = next((x for x in run["moves"] if not x.get("done") and not x.get("skip")
                      and vault_points.drop_locked_half_copy(kit.joinpath(*_half_copy_of(x)), x["src"])), None)
            if m is None:
                raise
            if _half_copy_of(m) in was:
                was.discard(_half_copy_of(m))   # an earlier try's, under a name this run only now chose: once more
                continue
            locked.append(m)
            run["moves"] = [x for x in run["moves"] if x is not m]
            run.setdefault("locked", []).append({"src": m["src"], "dst": m["dst"]})
            if not run["moves"]:
                got = None
                break
    return got, locked


def _close_locked(run, locked):
    """The run is over and these lines were left out (T2): its status says so. (One that still waits for a file on a
    drive that isn't plugged in keeps "waiting": a later run looks for it again.) Said only at the very end: a run
    cut off before that is still "copying", and the next box run finishes what is in."""
    if run.get("status") != "waiting":
        run["status"] = "problems"
    run["problems"] = (list(run.get("problems") or []) + [Path(str(m["dst"])).name for m in locked])[:50]
    run["finished"] = _now()


def _unlisted(kit, run):
    """Is a photo this run placed (or found already there) missing from the kit's numbered list? Only read."""
    try:
        import arrange
        listed = {Path(x["file"]).name.casefold() for x in arrange.sheet_rows(kit)}
    except (Exception, SystemExit):  # noqa: BLE001  (can't tell: number, as before)
        return True
    return any(m.get("done") and str(m.get("dst") or "").casefold() not in listed for m in run.get("moves") or [])


# ---------------------------------------------------------------- what is in the library

def reading(v):
    """How far the library's photos have been read for search (the tag run on the vault, photo_words.py): {done,
    total, running, can}. Zeros when it can't be told."""
    try:
        import photo_words
        s = photo_words.state(v)
        return {"done": int(s.get("done") or 0), "total": int(s.get("total") or 0), "running": bool(s.get("running")), "can": bool(s.get("can"))}
    except (Exception, SystemExit):  # noqa: BLE001
        return {"done": 0, "total": 0, "running": False, "can": False}


def start_reading(v):
    """The library's own tag run (section 8, "Library search must work without the chat"): started when the library
    is opened or something comes in, unless it is running or there is nothing to read. Never raises."""
    try:
        import photo_words
        return photo_words.opened(v)
    except (Exception, SystemExit):  # noqa: BLE001
        return False


def data():
    """What the page (and the From your library section) draws and searches. Shoots newest first, what was added to
    the library first of all; every photo and clip with its id; text folded the way search compares it (vault.fold).
    Never a path."""
    v = vault.find()
    if v is None:
        import ideas
        away = ideas.shoots_away()     # ours (v42): the drive with Your Content isn't plugged in: said, not the how-to
        return {"ok": True, "none": True, "away": away, "shoots": [], "photos": [], "clips": [], "everyday": sorted(vault.EVERYDAY),
                "reading": {"done": 0, "total": 0, "running": False, "can": False}}
    import vault_page
    vault.mended(v)                         # its own small record, when it is damaged or gone (Dec 24); nothing on an ordinary day
    vault_page._bring_up_to_date(v)
    start_reading(v)
    cat = vault.catalog(v)
    shoots = []
    for s in cat["shoots"]:
        if not (s["photos"] or s["clips"]):
            continue
        own = s["group"] == "added"
        shoots.append({"key": s["kit"], "name": OUR_WORDS["added_group"] if own else s["name"], "date": "" if own else _nice_day(s["date"]),
                       "iso": "9999" if own else str(s["date"] or ""), "own": own})
    photos = []
    for p in cat["photos"]:
        one = {"id": "p%d" % p["n"], "key": p["kit"], "pk": v.name, "n": p["n"], "words": p.get("words") or "", "text": vault.fold(p["text"])}
        if p.get("pt"):
            one["pt"] = p["pt"]                     # v35: a photo the library points at: "points", or "kept" (a full copy is kept)
        if p.get("at"):
            one["away"] = True
            one["at"] = p["at"]                     # {"s": state, "w": her line, "l": the small label}; never a path
        photos.append(one)
    clips = [{"id": "c:" + vault.clip_out_key(c["kit"], c["id"]), "key": c["kit"], "cid": c["id"], "label": c["label"],
              "named": bool(c["named"]), "start": c["start"], "end": c["end"], "len": round(float(c["end"]) - float(c["start"]), 1),
              "text": vault.fold(c["text"]),
              **({"away": True, "at": c["at"]} if c.get("at") else {})} for c in cat["clips"]]      # ours (kit points): its video can't be used right now
    # what was dragged into single posts is in the library too (Nicole: "if you drag a file in, yes, it gets saved
    # to your library"): the standing Single posts kit's own photos, as one group. A photo that is a link to a file
    # the library already has (a single post made from it) is shown once, where it is.
    try:
        import arrange
        import kit as kit_mod
        import photo_words
        for i, kit in enumerate(_standing()):
            rows = arrange.sheet_rows(kit)
            if not rows:
                continue
            key = "sp:" + kit.name
            words = photo_words.read(kit)
            name = OUR_WORDS["singles_group"] + (" %d" % (i + 1) if i else "")
            group = {"key": key, "name": name, "date": "", "iso": "9998", "own": True}
            rec = kit_mod.load_rec(kit)
            from_lib = _from_library(kit)
            out_now = _places_away(v) if from_lib else frozenset()
            for x in rows:
                f = arrange.photo_path(kit, rec, x)
                try:
                    if f is None:
                        continue
                    names = f.stat().st_nlink
                except OSError:
                    continue
                src = from_lib.get(f.name.casefold())
                if src is not None and (_is_file(src) or names > 1 or os.path.realpath(src) in out_now):
                    # came from the library (a link, or a checked copy where no link could be made) and the library
                    # still has it (its file is there, or the link's other name is, renamed in its shoot): shown once,
                    # where it is. Its library file gone (and no other name): shown here, so it is never in no group.
                    # A photo dragged in, or linked from one Single posts kit into another, is never hidden by its links.
                    continue
                w = words.get(str(x["n"])) or {}
                text = " ".join(t for t in (photo_words.text_of(w), OUR_WORDS["single_posts"]) if t)
                photos.append({"id": "s:%s:%d" % (kit.name, x["n"]), "key": key, "pk": kit.name, "n": x["n"],
                               "words": str(w.get("words") or ""), "text": vault.fold(text)})
                if group is not None:
                    shoots.append(group)
                    group = None
    except (Exception, SystemExit) as e:  # noqa: BLE001  (that group is a nicety; the library shows without it)
        say(f"library: the single posts' own photos couldn't be listed ({e.__class__.__name__})")
    shoots.sort(key=lambda s: s["iso"], reverse=True)
    for s in shoots:
        s.pop("iso", None)
    return {"ok": True, "vault": v.name, "shoots": shoots, "photos": photos, "clips": clips, "everyday": sorted(vault.EVERYDAY),
            "reading": reading(v)}


def _places_away(v):
    """ours (kit points): where the shoots' pointed files are that can't be reached only because a drive isn't plugged
    in, or that are waiting in iCloud: still the library's, so a single post's copy of one is not listed beside it."""
    out = set()
    try:
        import kit_points
        for m in vault.members(v):
            if not vault.points_at(m["path"]):
                continue
            for pt in kit_points.load(m["path"]).values():
                if pt["what"] == "photo" and kit_points.where(m["path"], pt)["state"] in ("away", "cloud"):
                    out.add(os.path.realpath(pt["place"]))
    except (Exception, SystemExit):  # noqa: BLE001  (a nicety: it would show twice, never go missing)
        pass
    return out


def _is_file(p):
    try:
        return Path(p).is_file()
    except (OSError, ValueError):
        return False


def _from_library(kit):
    """The names in the standing kit's Photos that came FROM the library (the box's own log: a move with "lib" ids into
    this kit), folded for a case-blind drive, each with the library file it came from (the log's own record, never a
    page's). Empty when the log can't be read."""
    try:
        import new_kit_box as B
        import new_shoot
        h, _there = new_shoot.where_home()
        out = {}
        for run in B.read_log(h).get("runs") or []:
            if run.get("kit") != Path(kit).name:
                continue
            for m in run.get("moves") or []:
                if m.get("lib") and m.get("done") and m.get("into") in ("Photos", None) and m.get("dst") and isinstance(m.get("src"), str):
                    out[str(m["dst"]).casefold()] = m["src"]
        return out
    except (Exception, SystemExit):  # noqa: BLE001
        return {}


ID_P = re.compile(r"p([0-9]{1,6})")


def _clip_item(i, mom, src, name):
    import reel_page
    label = " ".join(str(mom.get("label") or "").split())
    named = bool(label) and not label.startswith(reel_page.PICK_AT)
    return {"id": i, "kind": "video", "src": src, "name": name,
            "clip": {"start": round(float(mom["start"]), 2), "end": round(float(mom["end"]), 2),
                     "label": label if named else "", "named": named}}


def _not_the_one(v, row):
    """N23 (v26 drive safety). A photo the library POINTS at, about to be USED where it is (linked or copied into a
    single post): is the file there still the one that was added? Its size and whole-second time say so already
    (that is how resolve found it); here its first megabyte is asked too (vault_points.for_use), so a photo saved
    again at the same size within the same second is held like any saved-again photo. A photo of a post kit that
    points is asked the same way, by that kit's own record (vault.member_at, strict). Returns None when it may be
    used, else what to say ({"s", "w", "l", "d"}, as the other held items carry). One megabyte read. Every other
    photo (the library's own, a copied shoot's) is none of this function's business."""
    import vault_points
    try:
        if row.get("kit") != vault.OWN:
            return vault.member_at(v, row, ask=True, strict=True)
        if not isinstance(row.get("pt"), str):
            return None
        pt = vault_points.load(v).get(row["pt"])
        if pt is None:
            return None                                 # (no file is ever found for one of these: resolve says it is lost)
        w = vault_points.for_use(v, pt)
        if w["state"] in vault_points.USABLE:
            return None
        return {"s": w["state"], "w": vault_points.line(v, pt, w, ask=True), "l": vault_points.label(w), "d": w["drive"]}
    except (OSError, KeyError, TypeError, ValueError, AttributeError):
        return None


def resolve(ids, held=None, use=False):
    """The library items these ids name, as files where they are right now. Returns (items, left): each item
    {"id", "kind": "photo" | "video", "src": a Path, "name", "clip": {start, end, label, named} or None}; `left`
    counts the ids that name nothing usable now (gone, away, not of our shape). Never trusts a path from a page:
    every place comes from the vault's list, a kit's own list or a shoot's own reel record. For the Assistant's own
    use only: nothing here reaches a page.

    ours (kit points): one that IS in the library and can't be used only as it stands right now (its drive isn't plugged
    in, it is in iCloud, it was saved again or moved) is never "not in your library anymore". It counts in `left` as
    before; given a list as `held`, each is added there as an item with "src" None and "at": {"s": state, "w": the
    plain line, "l", "d"} (vault.stuck_words makes one line of several), so the caller can stop and say it.

    `use` (N23, v26 drive safety): the caller is about to USE these files at full size (link or copy them into a single
    post). A photo the library POINTS at is then also asked for its first megabyte, and one that is not the file that
    was added is held as "changed" (and counts in `left`). A caller that only looks leaves it off and nothing more is
    read. A photo or a video of a post kit that points is asked the same way, by that kit's own record."""
    import arrange
    import kit as kit_mod
    import kit_points
    import new_shoot
    import reel_page
    import vault_points
    v = vault.find()
    kit_points.forget_drives()                          # a press or a command: which drives are plugged in is asked afresh
    items, left = [], 0
    vrows = None
    standing = {k.name: k for k in _standing()}
    srows = {}
    for i in ids:
        if not isinstance(i, str) or len(i) > 400:
            left += 1
            continue
        try:
            m = ID_P.fullmatch(i)
            if m:
                if v is None:
                    left += 1
                    continue
                if vrows is None:
                    vrows = {x["n"]: x for x in vault._rows(v / ".kit" / "sheet.json")}
                row = vrows.get(int(m.group(1)))
                f = vault.row_file(v, row) if row else None
                other = _not_the_one(v, row) if use and f is not None and f.is_file() else None
                if f is None or not f.is_file() or other:
                    left += 1
                    at = other or (vault.member_at(v, row, ask=True) if row else None)
                    pt = vault_points.load(v).get(row["pt"]) if row and not at and isinstance(row.get("pt"), str) else None
                    if pt is not None:                  # a photo the library itself points at: the library's own line
                        w = vault_points.where(v, pt)
                        at = {"s": w["state"], "w": vault_points.line(v, pt, w, ask=True), "l": vault_points.label(w), "d": w["drive"]}
                    elif row and not at and vault_points.lost_ids(v, [row]):
                        at = dict(vault_points.lost_at(), d=None)
                    if at and held is not None:
                        held.append({"id": i, "kind": "photo", "src": None, "name": Path(row["file"]).name, "clip": None, "at": at})
                    continue
                items.append({"id": i, "kind": "photo", "src": f.resolve(), "name": f.name, "clip": None})
                continue
            if i.startswith("s:"):
                folder, _, n = i[2:].rpartition(":")
                kit = standing.get(folder)
                if kit is None or not n.isdigit():
                    left += 1
                    continue
                if folder not in srows:
                    srows[folder] = {x["n"]: x for x in arrange.sheet_rows(kit)}
                row = srows[folder].get(int(n))
                f = arrange.photo_path(kit, kit_mod.load_rec(kit), row) if row else None
                if f is None:
                    left += 1
                    continue
                items.append({"id": i, "kind": "photo", "src": f.resolve(), "name": f.name, "clip": None})
                continue
            if i.startswith("c:") and v is not None:
                member, _, cid = i[2:].rpartition(":")
                mom, _vname = reel_page.source_clip(v, member, cid)
                home = v if member == "" else reel_page.vault_member(v, member)
                if home is None:
                    left += 1
                    continue
                # (v36 fix round) a clip's video is named in its reel record with or without "Footage/" in front
                # (both are written: the footage editor's clips have the bare name); it is in the kit's Footage
                # either way, as reel_page.shoot_clip and vault._clips_of read it. Before, a bare name was looked
                # for beside the kit's folders and the clip was "gone"
                rel = re.sub(r"^Footage/", "", str(mom["video"]).replace("\\", "/"))
                if member and vault.points_at(home):
                    # ours (kit points): the shoot points at its videos: its record says where this one is right now
                    pt = vault.video_point(home, rel)
                    at = vault._point_at(home, pt, ask=True, strict=use)     # N23 (v26 drive safety)
                    f = None if at else kit_points.where(home, pt)["path"]
                    if f is None or f.suffix.lower() not in VIDEO_EXTS:
                        left += 1
                        if at and held is not None:
                            held.append(dict(_clip_item(i, mom, None, Path(rel).name), at=at))
                        continue
                    f = f.resolve()
                    items.append(_clip_item(i, mom, f, f.name))
                    continue
                f = (Path(home) / "Footage" / rel).resolve()
                if not new_shoot._inside(f.parent, Path(home).resolve()) or not f.is_file() or f.suffix.lower() not in VIDEO_EXTS:
                    left += 1
                    continue
                items.append(_clip_item(i, mom, f, f.name))
                continue
        except (Exception, SystemExit):  # noqa: BLE001  (one that can't be read is left out, never a stop)
            pass
        left += 1
    return items, left


def why_held(kind, ids, items, held):
    """ours (kit points): the plain line when something this post would hold can't be used right now, else "". What this
    kind would leave in the library anyway (a clip for a carousel) stops nothing."""
    if not held:
        return ""
    at = {i: k for k, i in reversed(list(enumerate(ids))) if isinstance(i, str)}
    both = sorted(list(items) + list(held), key=lambda x: at.get(x["id"], 0))
    kept = both if kind is None else fit(kind, both)[0]
    return vault.stuck_words([x["at"] for x in kept if x.get("at")])


def fit(kind, items):
    """What of these can go in a single post of this kind (her lines say what waits in the library): photo kinds
    take photos; B-roll takes clips; Talking to camera takes the photos and ONE video; behind the scenes takes
    everything. Returns (kept, the line or "")."""
    photos = [x for x in items if x["kind"] == "photo"]
    videos = [x for x in items if x["kind"] == "video"]
    if kind in PHOTO_ONLY:
        line = "" if not videos else WORDS["fit_photos"] if kind == "photos" else WORDS["fit_photo_kinds"]
        return photos, line
    if kind == "broll":
        return videos, WORDS["fit_broll"] if photos else ""
    if kind == "talking":
        first = videos[0]["src"] if videos else None
        more = any(x["src"] != first for x in videos)
        return photos + [x for x in videos if x["src"] == first], OUR_WORDS["fit_talking"] if more else ""
    return list(items), ""


def need_line(kind, items):
    import new_kit_box
    want = new_kit_box.NEEDS.get(kind)
    what = WORDS["k_" + kind]
    if want == "photo" and not any(x["kind"] == "photo" for x in items):
        return OUR_WORDS["need_photo"].format(what=what)
    if want == "video" and not any(x["kind"] == "video" for x in items):
        return OUR_WORDS["need_video"].format(what=what)
    return ""


def into_tray(tray, items):
    """Put library items in a box's tray, under the box's own rules (new_kit_box.py): one tray item per file (two
    clips of one video share it, each clip kept), marked "library" so the page labels it and the copy points to it
    with a link. Returns how many came in. Each carries its first megabyte's mark, as a file picked in the box does
    (N22, v26 drive safety): one that has to be waited for (its drive goes before its turn) is known again, never
    taken for another file saved in its place; and one chosen again after it was saved again is that file from now on."""
    import new_kit_box as B
    until = time.monotonic() + B.HEAD_SECONDS
    now = set()
    by_src = {it.get("src"): it for it in tray["items"] if it.get("from") == "library"}
    n = 0
    for x in items:
        src = str(x["src"])
        try:
            st = Path(src).stat()
        except OSError:
            continue
        have = by_src.get(src)
        if have is None:
            if len(tray["items"]) >= B.TRAY_MOST:
                break
            have = {"id": B._new_item_id(tray), "name": x["name"], "kind": x["kind"], "size": st.st_size, "mtime_ns": st.st_mtime_ns,
                    "src": src, "from": "library", "lib": [x["id"]], "rel": "", "ready": True, "head": B._head_now(src, until)}
            tray["items"].append(have)
            by_src[src] = have
            now.add(src)
            n += 1
        else:
            if src not in now:                  # (two clips of one video, chosen together, are one look)
                B._chosen_again(tray, have, src, st, until)
                now.add(src)
            if x["id"] not in have.setdefault("lib", []):
                have["lib"].append(x["id"])
                n += 1
        if x.get("clip"):
            clips = have.setdefault("clips", [])
            if not any(c["start"] == x["clip"]["start"] and c["end"] == x["clip"]["end"] for c in clips):
                clips.append(dict(x["clip"], lib=x["id"]))      # v40: which library clip it is (an idea's text names it)
    return n


def make(kind, ids, plan=None):
    """POST /library-make: a single post of this kind from these library items, through the box's own detached
    job (new_kit_box.run_job). (status, answer). Round 9: `plan` (a single post idea's Make this only: the photos'
    order, Longer/Quicker, the layouts) rides with the box's ask to single_posts.finish; a pick they made themselves
    on the page has none and opens as it always did."""
    import new_kit_box as B
    if kind not in KINDS:
        return 400, {"ok": False, "words": OUR_WORDS["pick_first"]}
    if kind == "talking" and not addons.talking_possible():
        return 200, {"ok": False, "words": this_computer.NO_TALKING_PC}
    held = []
    items, left = resolve(ids, held, use=True)          # N23
    why = why_held(kind, ids, items, held)
    if why:                                             # ours (kit points): before anything is started or written
        return 200, {"ok": False, "words": why}
    left -= len(held)
    kept, _line = fit(kind, items)
    need = need_line(kind, kept)
    if need:
        return 200, {"ok": False, "words": need}
    full = studio_file.own_disk_full()                  # T22 (v26 drive safety): said before a tray is made
    if full:
        return 200, {"ok": False, "words": full}
    with B._TRAY:
        tray = B.tray_new("single")
        into_tray(tray, kept)
        ticked = [it["id"] for it in tray["items"]]
        tray["ask"] = {"ticked": ticked, "name": None, "make": None, "kind": kind}
        if isinstance(plan, dict):
            tray["ask"]["plan"] = plan
        B.tray_save(tray)
        B.job_write(tray["id"], state="working", words=OUR_WORDS["making"], done=0, of=0, name="")
        try:
            B._start_job(tray["id"])
        except OSError:
            B.job_write(tray["id"], state="stopped", words=OUR_WORDS["didnt"])
            return 200, {"ok": False, "words": OUR_WORDS["didnt"]}
    words = OUR_WORDS["gone_some"].format(n=left) if left else ""
    return 200, {"ok": True, "tray": tray["id"], "words": words}


def add_to_post(kit_name, piece, ids):
    """POST /single-library-add: library items straight into the single post whose page is open (its From your
    library section). Through the box's own run (new_kit_box.start_run and finish_run, mode "add" on the standing
    kit): the plan in the box's log first, each file a link to the library's own (a checked copy only where a link
    can't be made), the kit's list made again by the one writer, and the files join THAT single post
    (single_posts.added; a clip becomes a clip of its reel, a photo joins its order). Only what the post's kind
    holds goes in. Safe twice: the same ids again are "already there". A file that is locked on the computer and could
    not be copied is left out and said, and the others go in (T2: _past_locked). (status, answer)."""
    import arrange
    import kit as kit_mod
    import new_kit_box as B
    import new_shoot
    import single_posts as SP
    kit = arrange.kit_by_name(kit_name)
    if kit is None or not SP.is_standing_kit(kit):
        return 404, {"ok": False, "words": OUR_WORDS["didnt"]}
    shown = None
    if isinstance(piece, str) and piece.startswith("reel:"):
        # the reel the page shows ("reel:<id>", written into its section when it was drawn): only when it is still
        # the open one, as the reel page's own saves are; a window a step behind is told so and given the newest
        shown = piece[len("reel:"):]
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", shown):
            return 400, {"ok": False, "words": OUR_WORDS["didnt"]}
        piece = "reel"
    piece_now = SP.piece_now(kit, None if piece == "reel" else piece)
    if shown is not None and piece_now != "reel:" + shown:
        import reel_page
        return 409, {"ok": False, "why": "newer", "words": reel_page.OUR_WORDS["newer"]}
    post = SP.post_of_piece(kit, piece_now)
    if post is None:
        return 404, {"ok": False, "words": SP.OUR_WORDS["gone"]}
    before = {SP._fold(str(n)) for n in (post.get("photos") or []) + (post.get("videos") or [])}
    held = []
    items, left = resolve(ids, held, use=True)          # N23
    why = why_held(None if post["kind"] == "talking" else post["kind"], ids, items, held)
    if why:                                             # ours (kit points): before anything is put in
        return 200, {"ok": False, "words": why}
    left -= len(held)
    kept, line = (list(items), "") if post["kind"] == "talking" else fit(post["kind"], items)   # v37: clips over a talking video
    if not kept:
        words = " ".join(t for t in (OUR_WORDS["gone_some"].format(n=left) if left else "", line) if t)
        return 200, {"ok": True, "added": [], "photos": [], "clips": [], "words": words}
    full = studio_file.own_disk_full()                  # T22 (v26 drive safety): said before a tray is made
    if full:
        return 200, {"ok": False, "words": full}
    with kit_mod._held(B.LOCK, LINK_WAIT) as got:
        if got is False:
            return 200, {"ok": False, "words": OUR_WORDS["busy"]}
        with B._TRAY:
            tray = B.tray_new("add", kit.name)
            tray["piece"] = piece_now
            into_tray(tray, kept)
            tray["ask"] = {"ticked": [it["id"] for it in tray["items"]], "name": None, "make": None, "kind": None}
            B.tray_save(tray)
        try:
            h, log, run = B.start_run(tray, tray["ask"])
            waits = []

            def finish():
                try:
                    B.finish_run(h, log, run)
                except B.Waiting as w:
                    waits.append(str(w))
            _got, locked = _past_locked(B, h, log, run, kit, finish)
            if locked:                                  # T2: the others are in; with none at all it is the answer
                _close_locked(run, locked)
                B.write_log(h, log)
                waits.append(_locked_words(len(locked)))
                if not any(m.get("done") for m in run["moves"]):
                    raise B.Trouble(" ".join(waits))
            line = " ".join(t for t in [line] + waits if t)
        except (B.Trouble, Exception, SystemExit) as e:  # noqa: BLE001
            B._clear_tray(B.tray_dir(tray["id"]))
            return 200, {"ok": False, "words": str(e) if isinstance(e, (B.Trouble, new_shoot.Trouble)) else OUR_WORDS["didnt"]}
        B._clear_tray(B.tray_dir(tray["id"]))
    # what joined THIS post: a file new to its lists, whether the kit already had it (given to another single post)
    # or it came in now; one this post already had is not counted again
    try:
        mine = next((p for p in SP.load_posts(kit)["posts"] if p["id"] == post["id"]), post)
    except SP.Trouble:
        mine = post
    now = {SP._fold(str(n)) for n in (mine.get("photos") or []) + (mine.get("videos") or [])}
    done = [m for m in run["moves"] if m.get("done") and SP._fold(str(m["dst"])) in now - before]
    nums = SP._numbers(kit, [m["dst"] for m in done if m["into"] == "Photos"])
    clip_ids = [i for m in done if m["into"] != "Photos" for i in (m.get("lib") or []) if i.startswith("c:")]
    words = " ".join(t for t in (OUR_WORDS["gone_some"].format(n=left) if left else "", line) if t)
    if nums:                                           # v37: their small copies now, so no page shows them black
        try:
            arrange.make_previews(kit)
        except Exception as e:  # noqa: BLE001  (the pages make them later)
            say(f"library: small copies of the added photos weren't made yet: {e.__class__.__name__}")
    if nums and piece_now.startswith("reel:"):
        _into_reel_order(kit, nums)                    # v37: one tap: the photos go straight into the reel's order too
    return 200, {"ok": True, "added": [m["dst"] for m in done], "photos": nums, "clips": clip_ids, "words": words}


def _into_reel_order(kit, nums):
    """v37 (Nicole, Dec 2): photos added from the library join the open reel's own order, at the end, when they are arranging it
    themselves (I'll drag them in myself). Under the reel record's lock, the counter one higher, the version before kept."""
    import time as _t
    import arrange
    import reel_page as RP
    try:
        with arrange.locked(RP.lock_path(kit)):
            rec, rows, stamp = RP.sync(kit)
            sv = rec.get("saved") if isinstance(rec.get("saved"), dict) else None
            if not sv or not sv.get("mine"):
                return
            have = {x.get("n") for x in (sv.get("picks") or []) if isinstance(x, dict)}
            add = [{"n": n, "h": ""} for n in nums if n not in have]
            if not add:
                return
            sv["picks"] = list(sv.get("picks") or []) + add
            sv["mine_picks"] = list(sv.get("mine_picks") or sv.get("picks")[:-len(add)] or []) + add
            sv["updated"] = _t.time()
            rec["rev"] = int(rec.get("rev") or 0) + 1
            rec.pop("from", None)
            if rows:
                RP._stamp_names(rec, rows, stamp)
            RP.save(kit, rec)
    except Exception as e:  # noqa: BLE001  (they are in the post either way; they can drag them in)
        say(f"library: added photos couldn't join the reel's order: {e.__class__.__name__}")


def make_empty(kind):
    """POST /single-empty: a new single post with nothing in it yet, to fill from the library on its own page."""
    import single_posts as SP
    try:
        return 200, {"ok": True, "url": SP.make_empty(kind)}
    except (SP.Trouble, Exception, SystemExit) as e:  # noqa: BLE001
        return 200, {"ok": False, "words": str(e) if isinstance(e, SP.Trouble) else OUR_WORDS["didnt"]}


def box_library(tray_id, ids):
    """POST /box-library: library items into an open box (a new single post, or + Add on a single post's own page).
    (status, answer: the tray as the box draws it)."""
    import new_kit_box as B
    with B._TRAY:
        tray = B.tray_load(tray_id)
        if tray is None:
            return 200, {"ok": False, "gone": True, "words": B.OUR_WORDS["gone"]}
        if not B.library_ok(tray) or isinstance(tray.get("ask"), dict):
            return 400, {"ok": False, "words": OUR_WORDS["didnt"]}
        full = studio_file.own_disk_full()              # T22 (v26 drive safety): the tray is on the computer's own disk
        if full:
            return 200, {"ok": False, "words": full}
        held = []
        items, left = resolve(ids, held, use=True)      # N23: into the box's tray is on its way into a post
        into_tray(tray, items)
        B.tray_save(tray)
        left -= len(held)                               # ours (kit points): away is never "not in your library anymore"
        note = " ".join(t for t in (OUR_WORDS["gone_some"].format(n=left) if left else "", vault.stuck_words([x["at"] for x in held])) if t)
        return 200, B.tray_for_page(tray, note)


# ---------------------------------------------------------------- what the Assistant picked (the chat's way)

def picks_path():
    return HOME / PICKS


def read_picks():
    try:
        d = json.loads(picks_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"ok": True, "words": "", "ids": [], "at": ""}
    if not isinstance(d, dict):
        return {"ok": True, "words": "", "ids": [], "at": ""}
    ids = [i for i in d.get("ids") or [] if isinstance(i, str)][:IDS_MOST]
    return {"ok": True, "words": str(d.get("words") or "")[:300], "ids": ids, "at": str(d.get("at") or "")}


def write_picks(words, ids):
    """The version before is kept as library-picks.prev.json (hers wrote over it)."""
    HOME.mkdir(parents=True, exist_ok=True)
    p = picks_path()
    try:
        if p.is_file():
            vault._write_whole(HOME / PICKS_PREV, json.loads(p.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        pass
    vault._write_whole(p, {"words": words, "ids": ids, "at": _now()})


def _ids_from_args(args):
    """Ids as the chat gives them, one per argument: our own ids (p12, s:<kit>:<n>, c:<shoot>:<clip id>), or plain
    vault numbers ("12", "20-24", "20 to 24", "12, 15")."""
    out = []
    for a in args:
        a = str(a).strip()
        if re.fullmatch(r"p[0-9]{1,6}", a) or re.fullmatch(r"s:.+:[0-9]{1,6}", a) or re.fullmatch(r"c:.*:[mu][0-9]{1,4}-[0-9a-f]{6}", a):
            out.append(a)
            continue
        for lo, hi, one in re.findall(r"([0-9]{1,6})\s*(?:-|to)\s*([0-9]{1,6})|([0-9]{1,6})", a):
            if one:
                out.append("p%d" % int(one))
            else:
                lo, hi = sorted((int(lo), int(hi)))
                out += ["p%d" % n for n in range(lo, min(hi, lo + IDS_MOST) + 1)]
    seen, uniq = set(), []
    for i in out:
        if i not in seen:
            seen.add(i)
            uniq.append(i)
    return uniq[:IDS_MOST]


# ---------------------------------------------------------------- the page

CSS = r"""
.makerow{margin:1rem 0 0}
.tabs .right{margin-left:auto;display:flex;gap:6px;flex-wrap:wrap}
.shootsel{font:600 14px/1 var(--sans);padding:11px 36px 11px 14px;border-radius:14px;border:1.5px solid var(--line);background:var(--paper) url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='8'%3E%3Cpath d='M1 1l5 5 5-5' fill='none' stroke='%23555' stroke-width='1.8'/%3E%3C/svg%3E") no-repeat right 14px center;color:var(--ink);-webkit-appearance:none;appearance:none;max-width:260px;cursor:pointer}
.ask{border:1.5px solid var(--line);border-radius:14px;background:var(--paper);padding:10px 14px;margin:.5rem 0}
.ask summary{font:600 14px/1.3 var(--sans);cursor:pointer;color:var(--ink)}
.ask textarea{width:100%;box-sizing:border-box;font:500 14px/1.4 var(--sans);padding:10px 12px;border-radius:12px;border:1.5px solid var(--line);background:var(--cream);color:var(--ink);resize:vertical}
.askline{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.askline span{flex:1;min-width:200px;font:500 14px/1.4 var(--sans);background:var(--cream);border:1.5px solid var(--line);border-radius:10px;padding:9px 12px;overflow-wrap:anywhere}
.picked{font:600 14px/1.4 var(--sans);color:var(--ink);background:var(--coral-l);border-radius:12px;padding:10px 14px;margin:.4rem 0}
.picked[hidden]{display:none}
.tools{justify-content:flex-start}
.tools .shootsel{flex:0 0 auto;min-width:260px}
.grid{padding-bottom:6rem;align-items:start}
/* every picture a box of a fixed shape (padding, not aspect-ratio), so a tile can never be squashed to a strip */
.t .im{aspect-ratio:auto;height:0;padding-top:177.78%}
.t.ph .im{padding-top:125%}
.t.vaway img{opacity:.45}
.t .atl{position:absolute;left:6px;right:6px;bottom:6px;font:600 11px/1.25 var(--sans);color:#fff;background:rgba(20,22,30,.72);padding:3px 6px;border-radius:6px;text-align:center;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.vacts{display:flex;gap:8px;flex-wrap:wrap}
.t .im img{position:absolute;left:0;top:0;width:100%;height:100%}
.inpost .pc{aspect-ratio:auto;height:96px}
.inpost .pc.ph{aspect-ratio:auto;height:68px}
.t.sel .im{box-shadow:0 0 0 3px var(--coral)}
.t .tick{position:absolute;right:5px;top:5px;width:22px;height:22px;border-radius:50%;background:rgba(255,255,255,.9);border:1.5px solid rgba(0,0,0,.15);font:700 12px/20px var(--sans);text-align:center;color:var(--ink)}
.t.sel .tick{background:var(--coral);border-color:var(--coral);color:#fff}
.tray{position:fixed;left:50%;bottom:18px;transform:translateX(-50%);display:flex;align-items:center;gap:10px;background:var(--ink);color:#fff;border-radius:999px;padding:8px 8px 8px 20px;box-shadow:var(--shadow);max-width:calc(100% - 32px);flex-wrap:wrap;z-index:30}
.tray[hidden]{display:none}
.tray span{font:600 14px/1.2 var(--sans)}
.tray .clear{background:none;border:0;color:#c9ccd4;font:600 13px/1 var(--sans);cursor:pointer;padding:8px}
.addrow .btn{cursor:pointer}
h2.wt{font:600 22px/1.2 var(--display);margin:0 0 .3rem}
.mbox{display:block;max-width:760px}
.kinds{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:8px;margin:.8rem 0}
/* v37: A reel (four across), then Or (Carousel, Stories) */
.kinds.grouped{display:block}
.kinds .klab{font:700 12px/1 var(--sans);letter-spacing:.06em;text-transform:uppercase;color:var(--ink-2);margin:.9rem 0 .45rem}
.kinds .klab:first-child{margin-top:.2rem}
.kinds .krow{display:grid;grid-template-columns:repeat(4,1fr);gap:8px}
.kinds .krow.two{grid-template-columns:repeat(4,1fr)}
@media(max-width:640px){.kinds .krow,.kinds .krow.two{grid-template-columns:repeat(2,1fr)}}
.kind{border:1.5px solid var(--line);background:var(--paper);border-radius:14px;padding:12px;text-align:left;cursor:pointer;font:inherit;color:inherit}
.kind b{display:block;font:600 14.5px/1.25 var(--sans)}
.kind small{display:block;color:var(--ink-2);font-size:12px;margin-top:4px;line-height:1.35}
.kind.on{border-color:var(--coral);background:var(--coral-l)}
.inpost{display:flex;gap:6px;flex-wrap:wrap;min-height:20px;margin:.4rem 0}
.inpost .pc{position:relative;width:54px;aspect-ratio:9/16;border-radius:8px;overflow:hidden;background:var(--sand-l)}
.inpost .pc.ph{aspect-ratio:4/5}
.inpost .pc img{width:100%;height:100%;object-fit:cover;display:block}
.inpost .pc.off{opacity:.35}
.foot{display:flex;gap:.6rem;align-items:center;justify-content:flex-end;margin-top:1rem;flex-wrap:wrap}
.foot .msg{margin-right:auto}
.vback{position:absolute;left:14px;top:10px;border:0;background:none;padding:0;font:600 13px/1 var(--sans);color:var(--ink);cursor:pointer;text-decoration:underline;text-underline-offset:3px;z-index:2}
.vbox.hasback{padding-top:2.2rem}
/* v37: back and forward through the library, and photos bigger and whole */
#view .vbox{max-width:900px}
#view .vx{z-index:3}  /* ours (v18 fix): a wide photo's stage came after the close button and covered it */
.vstage{position:relative;flex:none;max-width:100%}
/* ours (v41 fix): the photo's box has its size before the photo arrives (its big copy can take a moment to be made),
   so nothing beside or under it moves when it comes in: a press on Keep a copy or Make a single post lands where it was aimed */
#view .vmedia.ph{width:min(480px,calc(100vw - 64px));max-width:none;height:min(72vh,640px);aspect-ratio:auto;background:transparent}
#view .vmedia.ph img{width:100%;max-width:100%;height:100%;object-fit:contain;border-radius:14px}
.vnav{position:absolute;top:50%;transform:translateY(-50%);width:42px;height:42px;border-radius:50%;border:0;background:rgba(255,255,255,.92);box-shadow:0 2px 10px rgba(0,0,0,.25);font:500 26px/1 var(--sans);color:var(--ink);cursor:pointer;display:flex;align-items:center;justify-content:center;padding:0 0 3px;z-index:2}
.vnav:hover{background:#fff}.vnav[disabled]{opacity:0;pointer-events:none}
.vprev{left:10px}.vnext{right:10px}
.vcount{display:block;color:var(--ink-2);font-size:12px;margin-top:2px}
.forline{font:600 14px/1.4 var(--sans);background:var(--coral-l);border-radius:12px;padding:10px 14px;margin:.4rem 0}
.forline[hidden]{display:none}
"""

PAGE_JS = r"""
(function(){
'use strict';
var W = JSON.parse(document.getElementById('lib-words').textContent);
var $ = function(id){ return document.getElementById(id); };
var live = location.protocol.indexOf('http') === 0;
var OWN = '~own';   // v37: the menu's value for "Added to your library", whose key is "" like Every shoot's
function keyOf(v){ return v === OWN ? '' : v; }
var shown = [];   // v37: what the grid shows, in its order: ‹ and › go through it
var D = null, kind = 'clips', only = '', selecting = false, picked = [], viewing = null, making = null, mkind = '', tries = {};
// /library?for=talking: from + New single post › Talking to camera › Choose from your library (its video comes first)
var FOR = /[?&]for=talking(&|$)/.test(location.search) ? 'talking' : '';
function el(tag, cls, text){ var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
function fill(t, o){ return String(t).replace(/\{(\w+)\}/g, function(m, k){ return (o && k in o) ? o[k] : m; }); }
function many(n){ return Number(n).toLocaleString('en-US'); }
function fold(t){ return String(t || '').normalize('NFKD').toLowerCase().replace(/[̀-ͯ]/g, '').replace(/[^\p{L}\p{N}]+/gu, ' '); }
function words(q){ var out = []; fold(q).split(' ').forEach(function(w){ if (w && D.everyday.indexOf(w) < 0 && out.indexOf(w) < 0) out.push(w); }); return out; }
// her rule (section 8): a smile word also finds "smiling" (vault.found has the same rule)
function hit(it, ws){ return ws.every(function(w){ return it.text.indexOf(w) > -1 || (/^(laugh|smil|happy|grin|joy)/.test(w) && it.text.indexOf('smiling') > -1); }); }
function shootOf(k){ for (var i = 0; i < D.shoots.length; i++) if (D.shoots[i].key === k) return D.shoots[i]; return {key: k, name: k, date: ''}; }
function byId(id){ var l = D.photos.concat(D.clips); for (var i = 0; i < l.length; i++) if (l[i].id === id) return l[i]; return null; }
function isClip(it){ return it.id.charAt(0) === 'c'; }
function mmss(len){ var s = Math.max(1, Math.round(len)); return Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0'); }
function stillUrl(c){ return '/reel-vault-still?kit=' + encodeURIComponent(D.vault) + '&from=' + encodeURIComponent(c.key) + '&id=' + encodeURIComponent(c.cid); }
function photoUrl(p, size){ return '/kit-photo?kit=' + encodeURIComponent(p.pk) + '&n=' + p.n + '&size=' + size; }
function picUrl(it){ return isClip(it) ? stillUrl(it) : photoUrl(it, 's'); }
function picture(src, key){
  var img = el('img'); img.alt = ''; img.loading = 'lazy'; img.src = src;
  img.onerror = function(){ tries[key] = (tries[key] || 0) + 1;
    if (tries[key] > 12 || !img.isConnected) { img.onerror = null; img.style.visibility = 'hidden'; return; }
    setTimeout(function(){ if (img.isConnected) img.src = src + '&again=' + tries[key]; }, 1500); };
  return img;
}
function countWords(ids){
  var c = 0, p = 0; ids.forEach(function(i){ if (i.charAt(0) === 'c') c++; else p++; });
  var parts = []; if (c) parts.push(c === 1 ? W.one_clip : fill(W.many_clips, {n: c})); if (p) parts.push(p === 1 ? W.one_photo : fill(W.many_photos, {n: p}));
  return parts.join(W.and);
}
// round 8: nothing about searching shows on the page (the Mac's tags still run underneath, for the chat's find)
function stillReading(){ var r = D && D.reading; return !!(r && r.can && (r.running || r.done < r.total)); }
function nothingLine(){ return W.nothing; }
function tile(it){
  var clip = isClip(it), s = shootOf(it.key), sel = picked.indexOf(it.id) > -1;
  var b = el('button', 't' + (clip ? '' : ' ph') + (sel ? ' sel' : '')); b.type = 'button'; b.dataset.id = it.id;
  var im = el('div', 'im'); im.appendChild(picture(picUrl(it), it.id));
  if (selecting) im.appendChild(el('span', 'tick', sel ? '✓' : ''));
  if (clip) { if (it.away) { b.classList.add('vaway'); if (it.at && it.at.l) im.appendChild(el('span', 'atl', it.at.l)); else im.appendChild(el('span', 'len', mmss(it.len))); } else im.appendChild(el('span', 'len', mmss(it.len))); b.appendChild(im); b.appendChild(el('b', '', it.label)); b.appendChild(el('small', '', s.name)); }
  else { if (it.away) { b.classList.add('vaway'); if (it.at && it.at.l) im.appendChild(el('span', 'atl', it.at.l)); } b.dataset.n = it.n; b.appendChild(im); b.appendChild(el('small', '', s.name)); b.setAttribute('aria-label', it.words || fill(W.photo_of, {shoot: s.name})); }
  b.setAttribute('aria-pressed', selecting ? String(sel) : 'false');
  b.addEventListener('click', function(){
    if (!selecting) { openView(it); return; }
    var i = picked.indexOf(it.id); if (i > -1) picked.splice(i, 1); else picked.push(it.id);
    render(); tray();
  });
  return b;
}
function render(){
  if (!D) return;
  $('tClips').textContent = W.clips + ' ' + many(D.clips.length);
  $('tPhotos').textContent = W.photos + ' ' + many(D.photos.length);
  $('tClips').classList.toggle('on', kind === 'clips'); $('tPhotos').classList.toggle('on', kind === 'photos');
  $('tClips').setAttribute('aria-pressed', kind === 'clips'); $('tPhotos').setAttribute('aria-pressed', kind === 'photos');
  // the shoots, newest first, in one drop-down (Nicole: "what happens when they start having like 50 things here?")
  var sel = $('shoot'), opts = [['', W.every_shoot]].concat(D.shoots.map(function(s){ return [s.key === '' ? OWN : s.key, s.name + (s.date ? ' · ' + s.date : '')]; }));
  var sig = JSON.stringify(opts);
  if (sel.dataset.sig !== sig) { sel.textContent = ''; opts.forEach(function(o){ var op = el('option', '', o[1]); op.value = o[0]; sel.appendChild(op); }); sel.dataset.sig = sig; }
  if (only && !D.shoots.some(function(s){ return s.key === keyOf(only); })) only = '';
  sel.value = only;
  var all = kind === 'clips' ? D.clips : D.photos;
  var list = all.filter(function(it){ return !only || it.key === keyOf(only); });   // round 8: the shoot picker alone
  var grid = $('grid'); grid.textContent = ''; shown = [];
  // v42: the first-time how-to says it (was W.none_yet); ours (v42): once it has gone, the empty line is back
  if (!firstTime(!D.shoots.length) && !D.shoots.length) grid.appendChild(el('p', 'empty', W.none_yet));
  if (!D.shoots.length) return;
  if (!list.length) { grid.appendChild(el('p', 'empty', nothingLine())); return; }
  D.shoots.forEach(function(s){
    var mine = list.filter(function(it){ return it.key === s.key; });
    if (!mine.length) return;
    shown = shown.concat(mine);
    grid.appendChild(el('h3', 'month', s.date ? s.name + ' · ' + s.date : s.name));
    mine.forEach(function(it){ grid.appendChild(tile(it)); });
  });
}
function tray(){
  $('tray').hidden = !picked.length;
  $('trayT').textContent = countWords(picked);
}
function setSelecting(on){
  selecting = on; $('selMode').textContent = on ? W.select_done : W.select;
  if (!on) { picked = []; $('pickedSay').hidden = true; }
  tray(); render();
}
// v42 (Nicole, Dec 15, her approved mock-up): the first time (nothing in the library yet), the how-to in place of
// the lede, the "tell the Assistant" box and the empty line; it goes once the library has photos in it
function firstTime(on){
  // v42 round 2: also the first time the page is opened with things in it, until Got it or a later visit (first_time.py)
  var showing = window.FTSYNC ? window.FTSYNC($('ftLib'), on) : false;
  var l = document.querySelector('header.head .lede'); if (l) l.hidden = showing;
  var a = $('ask'); if (a) a.hidden = on;
  return showing;
}
// ours (v42): after Got it, the page draws itself again (an empty library then says so in its own line)
window.FT_AFTER = function(){ var l = document.querySelector('header.head .lede'); if (l) l.hidden = false;
  if (D) render(); else if (!$('grid').children.length) $('grid').appendChild(el('p', 'empty', W.none_yet)); };
function load(then){
  return fetch('/library-data', {cache: 'no-store'}).then(function(r){ return r.json(); }).then(function(j){
    if (!j || !j.ok) throw new Error('no');
    if (j.none) {
      // v42 (Nicole, Dec 15): no library yet is the first time: the how-to, and + Add to my library makes it
      // (Open my library is off Your post kits now, so the old line pointing there is gone)
      // ours (v42): the photo drive not plugged in is said, and doesn't count as seeing the how-to; once the
      // how-to has gone, the empty line (+ Add to my library makes the library)
      $('grid').textContent = ''; D = null;
      if (j.away) { var ft = $('ftLib'); if (ft) ft.hidden = true; $('grid').appendChild(el('p', 'empty', W.lib_away)); return; }
      if (!firstTime(true)) $('grid').appendChild(el('p', 'empty', W.none_yet));
      return;
    }
    D = j; render(); if (then) then();
  }).catch(function(){ if (!D) { $('grid').textContent = ''; $('grid').appendChild(el('p', 'empty', live ? W.cant_reach : W.not_running)); } });
}
// the library's own reading for search: while it runs, the page asks again and redraws as the words come in
var readTimer = null;
function watchReading(){
  if (readTimer) clearTimeout(readTimer);
  if (!D || !live || !stillReading()) return;
  readTimer = setTimeout(function(){ load(watchReading); }, 4000);
}
// ---- the windows and Back (Nicole, Dec 1: "if there's multiple pop-ups, you should have the ability to go back").
// Each window that opens takes one entry in the history; the browser's or the mouse's Back, and the Back button,
// close the top window. A window closed any other way takes its entry off again.
var winOn = false, ignorePop = 0;
function winOpen(){ if (winOn) { try { history.replaceState({lib: 1}, ''); } catch (e) {} return; } try { history.pushState({lib: 1}, ''); winOn = true; } catch (e) {} }
function winGone(){ if (!winOn) return; winOn = false; if (history.state && history.state.lib) { ignorePop++; history.back(); } }
function hideAll(){ shutView(); $('make').hidden = true; }
window.addEventListener('popstate', function(){ if (ignorePop) { ignorePop--; return; } if (winOn) { winOn = false; hideAll(); } });
function leave(url){ if (winOn && history.state && history.state.lib) { winOn = false; location.replace(url); } else location.href = url; }
// ---- tap one to open it (a clip plays), then Make a single post with this
var pollClip = null;
function shutView(){
  if (pollClip) { clearTimeout(pollClip); pollClip = null; }
  var v = $('vmedia').querySelector('video'); if (v) { try { v.pause(); } catch (e) {} v.removeAttribute('src'); }
  $('vmedia').textContent = ''; $('view').hidden = true; viewing = null;
}
function closeView(){ shutView(); winGone(); }
function closeMake(){ $('make').hidden = true; winGone(); }
function openView(it){
  shutView(); viewing = it; winOpen();
  var clip = isClip(it), s = shootOf(it.key), m = $('vmedia');
  m.className = 'vmedia' + (clip ? '' : ' ph'); $('vnote').textContent = '';
  $('vlabel').textContent = clip ? it.label : s.name;
  $('vmeta').textContent = [s.date && clip ? s.name : '', s.date, clip ? fill(W.seconds, {n: Math.max(1, Math.round(it.len))}) : ''].filter(Boolean).join(' · ');
  $('vdesc').textContent = clip ? '' : (it.words || '');
  $('vmake').disabled = !!it.away; if (it.away) $('vnote').textContent = (it.at && it.at.w) || W.away;
  else if (it.pt === 'kept') $('vnote').textContent = W.kept_note;
  $('vkeep').hidden = !(!clip && it.pt === 'points' && !it.away); $('vkeep').disabled = false; $('vkeep').title = W.keep_say;
  // ours (kit points): its drive may be back since this page was drawn: looked at again as it is opened
  if (it.away && !it.looked) { it.looked = 1; load(function(){ var now = byId(it.id); if (viewing === it && now && !now.away) openView(now); }); }
  if (clip) {
    m.appendChild(picture(stillUrl(it), 'v' + it.id));
    var asked = 0, mine = it;
    (function ask(){
      fetch('/vault-clip?id=' + encodeURIComponent(it.key + ':' + it.cid), {cache: 'no-store'}).then(function(r){ return r.json(); }).then(function(j){
        if (viewing !== mine) return;
        if (j.ok && j.play) {
          var v = document.createElement('video'); v.muted = true; v.autoplay = true; v.playsInline = true; v.setAttribute('playsinline', ''); v.preload = 'auto';
          v.src = '/reel-video?kit=' + encodeURIComponent(D.vault) + '&key=' + encodeURIComponent(j.key) + '#t=' + it.start + ',' + it.end;
          v.addEventListener('loadedmetadata', function(){ try { v.currentTime = it.start; } catch (e) {} });
          v.addEventListener('timeupdate', function(){ if (v.currentTime >= it.end || v.currentTime < it.start - 0.3) { v.currentTime = it.start; var p = v.play(); if (p && p.catch) p.catch(function(){}); } });
          m.textContent = ''; m.appendChild(v); $('vnote').textContent = it.away ? (it.at && it.at.w) || W.away : '';
          var p = v.play(); if (p && p.catch) p.catch(function(){});
        } else if (j.ok && j.wait && asked++ < 60) { $('vnote').textContent = W.getting_clip; pollClip = setTimeout(ask, 1500); }
        else $('vnote').textContent = (j && j.words) || (it.away ? (it.at && it.at.w) || W.away : W.cant_play);
      }).catch(function(){ if (viewing === mine) $('vnote').textContent = it.away ? (it.at && it.at.w) || W.away : W.cant_play; });
    })();
  } else {
    // version 14: a photo with no post kit of its own has its big copy made the first time it is opened, so a
    // slower answer says so under it (not for one that arrives at once, and never over a line already there)
    var big = el('img'), mine = it; big.alt = it.words || '';
    var waitLine = setTimeout(function(){ if (viewing === mine && !$('vnote').textContent) $('vnote').textContent = W.getting_photo; }, 400);
    var settled = function(){ clearTimeout(waitLine); if (viewing === mine && $('vnote').textContent === W.getting_photo) $('vnote').textContent = ''; };
    big.onload = settled;
    big.onerror = function(){ settled(); big.onerror = null; big.src = photoUrl(it, 's'); };
    big.src = photoUrl(it, 'l');
    m.appendChild(big);
  }
  var at = -1; for (var i = 0; i < shown.length; i++) if (shown[i].id === it.id) { at = i; break; }
  $('vprev').disabled = at < 1; $('vnext').disabled = at < 0 || at >= shown.length - 1;
  $('vcount').textContent = at > -1 && shown.length > 1 ? fill(W.of, {i: at + 1, n: shown.length}) : '';
  $('view').hidden = false; if (!stepping) $('vx').focus();
}
var stepping = false;
function step(d){
  if (!viewing || $('view').hidden) return;
  var at = -1; for (var i = 0; i < shown.length; i++) if (shown[i].id === viewing.id) { at = i; break; }
  var to = shown[at + d]; if (at < 0 || !to) return;
  stepping = true; openView(to); stepping = false;
}
$('vprev').addEventListener('click', function(){ step(-1); });
$('vnext').addEventListener('click', function(){ step(1); });
(function(){ var x0 = null; var m = $('vmedia');
  m.addEventListener('touchstart', function(e){ x0 = e.touches[0].clientX; }, {passive: true});
  m.addEventListener('touchend', function(e){ if (x0 === null) return; var dx = e.changedTouches[0].clientX - x0; x0 = null; if (Math.abs(dx) > 40) step(dx > 0 ? -1 : 1); });
})();
// ---- What do you want to make? (no "Add your photos and videos" step: they already chose in the library)
var KINDS = ['photos', 'bts', 'broll', 'talking', 'carousel', 'stories'];
function fitLine(k, ids){
  var c = ids.filter(function(i){ return i.charAt(0) === 'c'; }), p = ids.length - c.length;
  if ((k === 'carousel' || k === 'stories') && c.length) return W.fit_photo_kinds;
  if (k === 'photos' && c.length) return W.fit_photos;
  if (k === 'broll' && p) return W.fit_broll;
  if (k === 'talking' && c.length > 1) return W.fit_talking;
  return '';
}
function goesIn(k, id){
  var c = id.charAt(0) === 'c';
  if (k === 'carousel' || k === 'stories' || k === 'photos') return !c;
  if (k === 'broll') return c;
  if (k === 'talking' && c) { var first = making.filter(function(i){ return i.charAt(0) === 'c'; })[0]; return id === first; }
  return true;
}
function drawMake(){
  var box = $('kinds'); box.textContent = ''; box.classList.add('grouped');
  var rowReel = el('div', 'krow'), rowOr = el('div', 'krow two');
  box.appendChild(el('p', 'klab', W.g_reel)); box.appendChild(rowReel); box.appendChild(el('p', 'klab', W.g_or)); box.appendChild(rowOr);
  KINDS.forEach(function(k){
    var b = el('button', 'kind' + (mkind === k ? ' on' : '')); b.type = 'button'; b.dataset.kind = k;
    b.setAttribute('aria-pressed', String(mkind === k));
    if (k === 'talking' && W.no_talking) { b.disabled = true; b.title = W.talking_pc; }
    b.appendChild(el('b', '', W['k_' + k])); b.appendChild(el('small', '', W['k_' + k + '_s']));
    b.addEventListener('click', function(){ mkind = k; drawMake(); });
    (k === 'carousel' || k === 'stories' ? rowOr : rowReel).appendChild(b);
  });
  $('makeIt').textContent = mkind ? fill(W.make_my, {what: W['what_' + mkind]}) : W.make_it;
  var ip = $('inpost'); ip.textContent = '';
  making.forEach(function(id){ var it = byId(id); if (!it) return;
    var pc = el('span', 'pc' + (isClip(it) ? '' : ' ph') + (mkind && !goesIn(mkind, id) ? ' off' : '')); pc.appendChild(picture(picUrl(it), 'm' + id)); ip.appendChild(pc); });
  var say = fill(W.in_post, {what: countWords(making)});
  if (mkind) { var f = fitLine(mkind, making); if (f) say += ' ' + f; }
  $('inpostSay').textContent = say;
}
function startMake(ids){
  making = ids.slice(); mkind = FOR || ''; $('mkSay').textContent = ''; $('makeIt').disabled = false;
  drawMake(); $('make').hidden = false; winOpen();
}
function follow(tid){
  var n = 0;
  (function tick(){
    fetch('/box-status?tray=' + tid, {cache: 'no-store'}).then(function(r){ return r.json(); }).then(function(j){
      if (j && j.state === 'done' && j.go) { $('mkSay').textContent = W.opening; leave(j.go); return; }
      if (j && (j.state === 'stopped' || j.state === 'taken' || j.state === 'none')) { $('mkSay').textContent = j.words || W.didnt; $('makeIt').disabled = false; return; }
      if (j && j.words) $('mkSay').textContent = j.words;
      if (n++ < 400) setTimeout(tick, 600);
    }).catch(function(){ if (n++ < 400) setTimeout(tick, 1200); });
  })();
}
$('makeIt').addEventListener('click', function(){
  if (!mkind) { $('mkSay').textContent = W.pick_first; return; }
  if (!live) { $('mkSay').textContent = W.not_running; return; }
  $('makeIt').disabled = true; $('mkSay').textContent = W.making;
  fetch('/library-make', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({kind: mkind, ids: making})})
    .then(function(r){ return r.json(); }).then(function(j){
      if (j && j.ok && j.tray) { if (j.words) $('mkSay').textContent = j.words; follow(j.tray); return; }
      $('mkSay').textContent = (j && j.words) || W.didnt; $('makeIt').disabled = false;
    }).catch(function(){ $('mkSay').textContent = W.didnt; $('makeIt').disabled = false; });
});
$('vmake').addEventListener('click', function(){ if (!viewing) return; var id = viewing.id; shutView(); startMake([id]); });
$('vkeep').addEventListener('click', function(){
  if (!viewing || isClip(viewing)) return;
  var mine = viewing; $('vkeep').disabled = true; $('vnote').textContent = W.keeping;
  fetch('/vault-keep', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({n: mine.n})})
    .then(function(r){ return r.json(); }).then(function(j){
      if (viewing !== mine) return;
      $('vnote').textContent = (j && j.words) || W.didnt;
      if (j && j.kept) { $('vkeep').hidden = true; load(); } else $('vkeep').disabled = false;
    }).catch(function(){ if (viewing === mine) { $('vnote').textContent = W.didnt; $('vkeep').disabled = false; } });
});
$('trayMake').addEventListener('click', function(){ if (picked.length) startMake(picked); });
$('trayClear').addEventListener('click', function(){ picked = []; $('pickedSay').hidden = true; tray(); render(); });
function closeTop(){ if (!$('make').hidden) closeMake(); else if (!$('view').hidden) closeView(); }
document.querySelectorAll('[data-close],[data-back]').forEach(function(b){ b.addEventListener('click', function(){ if (b.closest('#view')) closeView(); else closeMake(); }); });
$('vx').addEventListener('click', closeView);
document.querySelectorAll('.view').forEach(function(v){ v.addEventListener('mousedown', function(e){ if (e.target === v) { if (v.id === 'view') closeView(); else closeMake(); } }); });
document.addEventListener('keydown', function(e){ if (e.key === 'Escape') closeTop();
  else if ((e.key === 'ArrowLeft' || e.key === 'ArrowRight') && !$('view').hidden && $('make').hidden) { e.preventDefault(); step(e.key === 'ArrowLeft' ? -1 : 1); } });
// ---- tabs, search, the one drop-down, Select several
$('tClips').addEventListener('click', function(){ kind = 'clips'; render(); });
$('tPhotos').addEventListener('click', function(){ kind = 'photos'; render(); });
$('shoot').addEventListener('change', function(){ only = $('shoot').value; render(); });
$('selMode').addEventListener('click', function(){ setSelecting(!selecting); });
// ---- + Add to my library: an older shoot (a folder), or photos and clips (the box, in the library's words)
$('add').addEventListener('click', function(){ var r = $('addRow'); r.hidden = !r.hidden; $('add').setAttribute('aria-expanded', String(!r.hidden)); });
$('addShoot').addEventListener('click', function(){
  var b = $('addShoot'); b.disabled = true; $('addWent').textContent = W.add_picking;
  fetch('/vault-add', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{}'}).then(function(r){ return r.json(); }).then(function(j){
    $('addWent').textContent = j.words || '';
    if (j.ok && j.state === 'working') (function f(){ fetch('/vault-add-status', {cache: 'no-store'}).then(function(r){ return r.json(); }).then(function(s){
      $('addWent').textContent = s.words || ''; if (s.state === 'working') setTimeout(f, 1200); else { b.disabled = false; load(watchReading); } }); })();
    else b.disabled = false;
  }).catch(function(){ $('addWent').textContent = W.not_running; b.disabled = false; });
});
$('addFiles').addEventListener('click', function(){ if (window.open_new_kit_box) window.open_new_kit_box({mode: 'vault'}); });
// ---- Or tell the Assistant what to find: the line to copy carries their words
function askLine(){ var t = $('askT').value.trim(); return W.ask_line + (t ? ': ' + t : ''); }
$('askT').addEventListener('input', function(){ $('askLine').textContent = askLine(); });
$('askCopy').addEventListener('click', function(){
  var t = askLine(), done = function(){ $('askCopy').textContent = W.copied; setTimeout(function(){ $('askCopy').textContent = W.copy; }, 1500); };
  if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(t).then(done, function(){ fallback(t); done(); }); else { fallback(t); done(); }
});
function fallback(t){ var a = el('textarea'); a.value = t; a.style.position = 'fixed'; a.style.opacity = '0'; document.body.appendChild(a); a.select(); try { document.execCommand('copy'); } catch (e) {} a.remove(); }
// the Assistant's picks (library_page.py pick): shown chosen, once each time it picks
var seenAt = '';
try { seenAt = localStorage.getItem('libraryPicksSeen') || ''; } catch (e) {}
function checkPicks(){
  if (!D || !live) return;
  fetch('/library-picks', {cache: 'no-store'}).then(function(r){ return r.json(); }).then(function(j){
    if (!j || !j.ok || !j.at || j.at === seenAt || !j.ids.length) return;
    seenAt = j.at; try { localStorage.setItem('libraryPicksSeen', seenAt); } catch (e) {}
    var ids = j.ids.filter(function(i){ return byId(i); }); if (!ids.length) return;
    picked = ids; selecting = true; $('selMode').textContent = W.select_done;
    var clipsOnly = ids.every(function(i){ return i.charAt(0) === 'c'; }); kind = clipsOnly ? 'clips' : (ids.some(function(i){ return i.charAt(0) === 'c'; }) && kind === 'clips' ? 'clips' : 'photos');
    $('ask').open = false; $('pickedSay').hidden = false;
    $('pickedSay').textContent = fill(W.picked, {what: countWords(ids), words: j.words || W.ask_line});
    render(); tray();
    var first = $('grid').querySelector('.t.sel'); if (first) first.scrollIntoView({block: 'center', behavior: 'smooth'});
  }).catch(function(){});
}
load(function(){ checkPicks(); watchReading(); if (FOR) { $('forLine').hidden = false; if (!selecting) setSelecting(true); } });
setInterval(function(){ if (!document.hidden) checkPicks(); }, 4000);
window.addEventListener('focus', checkPicks);
})();
"""


def _keep_words():
    """Keep a copy and its lines (v35, vault_points.py's words, so the library says what See everything in it said)."""
    import vault_page
    import vault_points
    return {"keep": vault_points.WORDS["keep"], "keep_say": vault_points.OUR_WORDS["keep_say"],
            "kept_note": vault_page.EVERY_OUR_WORDS["kept_note"], "keeping": vault_page.EVERY_OUR_WORDS["keeping"]}


def _words_json():
    w = {k: re.sub(r"</?em>", "", v) for k, v in WORDS.items()}
    w.update(OUR_WORDS)
    w.update(_keep_words())
    w["no_talking"] = not addons.talking_possible()
    w["talking_pc"] = this_computer.NO_TALKING_PC
    return json.dumps(w, ensure_ascii=True).replace("<", "\\u003c")


def page_html():
    import first_time
    import brand
    import home_base
    import look
    import new_kit_box
    import vault_page
    e = html.escape
    H, O = WORDS, OUR_WORDS
    trail = [(H["crumb"], None)]
    body = (
        f"<header class='head'><h1>{H['h1']}</h1><p class='lede'>{e(H['lede'])}</p></header>"
        + first_time.block(O["ft_lead"], O["ft_steps"], O["ft_note"], ident="ftLib", page="library") +
        "<div class='tabs'>"
        f"<button class='tab on' type='button' id='tClips' aria-pressed='true'>{e(H['clips'])}</button>"
        f"<button class='tab' type='button' id='tPhotos' aria-pressed='false'>{e(H['photos'])}</button>"
        f"<span class='right'><button class='btn' type='button' id='selMode'>{e(H['select'])}</button>"
        f"<button class='btn' type='button' id='add' aria-expanded='false' aria-controls='addRow'>{e(H['add'])}</button></span></div>"
        "<div class='addrow' id='addRow' hidden>"
        f"<button class='btn' type='button' id='addShoot'>{e(O['add_shoot'])}</button>"
        f"<button class='btn' type='button' id='addFiles'>{e(O['add_files'])}</button>"
        f"<p class='msg'>{e(O['add_say'])}</p><p class='msg' id='videosWait'>{e(O['videos_wait'])}</p><p class='went' id='addWent' role='status'></p></div>"
        "<div class='tools'>"
        f"<select id='shoot' class='shootsel' aria-label='{e(H['every_shoot'], quote=True)}'></select></div>"
        f"<details class='ask' id='ask'><summary>{e(H['ask'])}</summary>"
        f"<p class='msg' style='margin:.2rem 0 .5rem'>{e(H['ask_p'])}</p>"
        f"<textarea id='askT' rows='2' placeholder='{e(H['ask_ph'], quote=True)}'></textarea>"
        f"<p class='msg' style='margin:.6rem 0 .3rem'>{e(H['ask_then'])}</p>"
        f"<div class='askline'><span id='askLine'>{e(H['ask_line'])}</span><button class='btn small' type='button' id='askCopy'>{e(H['copy'])}</button></div></details>"
        "<p class='picked' id='pickedSay' hidden></p>"
        f"<p class='forline' id='forLine' hidden>{e(O['for_talking'])}</p>"
        f"<div class='grid' id='grid'><p class='empty'>{e(O['loading'])}</p></div>"
        # a photo or clip, opened
        "<div class='view' id='view' hidden><div class='vbox' role='dialog' aria-modal='true' aria-labelledby='vlabel'>"   # v37: ‹ › instead of ← Back
        f"<button class='vx' type='button' id='vx' aria-label='{e(H['close'], quote=True)}'>&times;</button>"
        "<div class='vstage'><div class='vmedia' id='vmedia'></div>"
        f"<button class='vnav vprev' type='button' id='vprev' aria-label='{e(O['prev'], quote=True)}'>&lsaquo;</button>"
        f"<button class='vnav vnext' type='button' id='vnext' aria-label='{e(O['next'], quote=True)}'>&rsaquo;</button></div>"
        "<div class='vinfo'><b id='vlabel'></b><small id='vmeta'></small><small class='vcount' id='vcount'></small><p class='desc' id='vdesc'></p>"
        f"<div class='vacts'><button class='btn solid' type='button' id='vmake'>{e(H['make_one'])}</button>"
        f"<button class='btn' type='button' id='vkeep' hidden>{e(_keep_words()['keep'])}</button></div>"
        f"<p class='msg'>{e(H['make_one_p'])}</p><p class='msg' id='vnote'></p></div></div></div>"
        # What do you want to make?
        "<div class='view' id='make' hidden><div class='vbox mbox hasback' role='dialog' aria-modal='true' aria-labelledby='mkT'>"
        f"<button class='vback' type='button' data-back>&larr; {e(O['back'])}</button>"
        f"<button class='vx' type='button' data-close aria-label='{e(H['close'], quote=True)}'>&times;</button>"
        f"<h2 class='wt' id='mkT'>{e(H['what'])}</h2><div class='kinds' id='kinds'></div>"
        "<div class='inpost' id='inpost'></div><p class='msg' id='inpostSay'></p>"
        f"<div class='foot'><p class='msg' id='mkSay' role='status'></p><button class='btn' type='button' data-close>{e(H['cancel'])}</button>"
        f"<button class='btn solid' type='button' id='makeIt'>{e(H['make_it'])}</button></div></div></div>"
        f"<div class='tray' id='tray' hidden><span id='trayT'></span><button class='btn coral' type='button' id='trayMake'>{e(H['make_many'])}</button>"
        f"<button class='clear' type='button' id='trayClear'>{e(H['clear'])}</button></div>")
    script = (f"<script type='application/json' id='lib-words'>{_words_json()}</script>"
              f"{new_kit_box.script_tag()}<script>{PAGE_JS}</script>")
    return ("<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>{e(brand.title(O['tab_title']))}</title><style>{look.head_css()}{home_base.CSS}{vault_page.EVERY_CSS}{CSS}{first_time.CSS}"
            "header.head .lede[hidden],#ask[hidden]{display:none}</style></head><body>"
            f"<div class='wrap'><div class='bar'>{look.crumbs(trail)}{brand.bar()}</div>{body}</div>{first_time.script_tag()}{script}</body></html>")


# ---------------------------------------------------------------- "From your library" on a single post's own page

# Nicole, Dec 1: "if you press carousels and you press choose from your library ... it should open the library in the
# carousel single post page. It shouldn't be a drop down." So the library is a part of the post's own page: the
# designers' photo tray (Lane D) and the reel page's footage and photos steps (Lane R) drop in section_html(). The
# shoots are folds, shut (the first open when they arrive from the box with ?library=1); a search and a shoot
# drop-down; tick, then Add to my post (POST /single-library-add). Every picture is a box of a fixed shape (padding,
# not aspect-ratio), so a tile can never be squashed to a strip.

TRAY_CSS = r"""
.ltray{margin:14px 0 4px;padding:12px 14px;border:1px solid var(--line,#d8d3cb);border-radius:12px;background:var(--panel,var(--paper,#F5F3EF))}
.ltray h3{margin:0;font:700 15px/1.2 var(--sans,Helvetica,Arial,sans-serif)}
.ltray .lp{margin:4px 0 10px;font-size:13px;line-height:1.4;color:var(--soft,var(--ink-2,#6E6A64))}
.ltray .ltools{display:flex;gap:8px;flex-wrap:wrap}
.ltray .ltools select{font:400 14px/1.2 var(--sans,Helvetica,Arial,sans-serif);padding:9px 11px;border:1px solid var(--line,#d8d3cb);border-radius:10px;background:#fff;color:var(--ink,#111)}
.ltray .ltools select{max-width:240px;min-width:220px}
.ltray details{border-top:1px solid var(--line,#d8d3cb);margin-top:8px}
.ltray details:first-of-type{margin-top:10px}
.ltray summary{display:flex;gap:8px;align-items:center;cursor:pointer;list-style:none;padding:9px 2px;font:600 14px/1.2 var(--sans,Helvetica,Arial,sans-serif)}
.ltray summary::-webkit-details-marker{display:none}
.ltray summary::before{content:'\203A';font-size:19px;line-height:1;width:12px;color:var(--soft,#6E6A64);transition:transform .2s}
.ltray details[open]>summary::before{transform:rotate(90deg)}
.ltray summary small{font-weight:500;font-size:12.5px;color:var(--soft,var(--ink-2,#6E6A64))}
.ltray summary .hit{margin-left:auto;font:600 12px/1 var(--sans,Helvetica,Arial,sans-serif);color:var(--accent-d,#b84a28);border:1px solid var(--accent,#D9603A);border-radius:999px;padding:3px 8px}
.ltray .lgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(76px,1fr));gap:6px;align-items:start;padding:0 0 10px}
.ltray .lt{display:block;width:100%;border:0;padding:0;margin:0;background:none;cursor:pointer;text-align:left;font:inherit;color:inherit}
.ltray .lbox{position:relative;width:100%;height:0;padding-top:177.78%;border-radius:8px;overflow:hidden;background:#cfc9bf}
.ltray .lbox.ph{padding-top:125%}
.ltray .lbox img{position:absolute;left:0;top:0;width:100%;height:100%;object-fit:cover;display:block}
.ltray .lbox .ltk{position:absolute;right:4px;top:4px;width:20px;height:20px;border-radius:50%;border:1.5px solid #fff;background:rgba(0,0,0,.25);font:700 12px/17px var(--sans,Helvetica,Arial,sans-serif);color:#fff;text-align:center}
.ltray .lt.laway img{opacity:.45}
.ltray .lbox .lat{position:absolute;left:3px;right:3px;bottom:3px;font:600 10px/1.25 var(--sans,Helvetica,Arial,sans-serif);color:#fff;background:rgba(20,22,30,.74);border-radius:5px;padding:2px 4px;text-align:center;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.ltray .lt.on .lbox{box-shadow:inset 0 0 0 3px var(--accent,#D9603A)}
.ltray .lt.on .ltk{background:var(--accent,#D9603A);border-color:var(--accent,#D9603A)}
.ltray .lbox .llen{position:absolute;left:4px;bottom:4px;background:rgba(0,0,0,.6);color:#fff;font-size:10px;padding:2px 4px;border-radius:3px}
.ltray .lt b{display:block;margin-top:3px;font:500 10.5px/1.25 var(--sans,Helvetica,Arial,sans-serif);overflow:hidden;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical}
.ltray .lfoot{display:flex;gap:10px;align-items:center;justify-content:flex-end;margin-top:8px;position:sticky;bottom:70px;background:inherit;padding:6px 0}
.ltray .lfoot span{margin-right:auto;font-size:13px;color:var(--soft,var(--ink-2,#6E6A64))}
.ltray .lfoot button{border:0;border-radius:999px;background:var(--accent,#D9603A);color:#fff;padding:10px 16px;font:700 14px/1 var(--sans,Helvetica,Arial,sans-serif);cursor:pointer}
.ltray .lfoot button:disabled{opacity:.45;cursor:default}
.ltray .lsay{margin:6px 0 0;font-size:13px;color:var(--ink,#111)}
.ltray .lsay:empty{display:none}
.ltray .lnone{font-size:13px;color:var(--soft,#6E6A64)}
"""

TRAY_JS = r"""
(function(){
'use strict';
var C = window.LIB_TRAY_CONF; if (!C) return; window.LIB_TRAY_CONF = null;
var W = C.words, D = null, tries = {};
var WANT = /[?&]library=1(&|$)/.test(location.search);       // read now: the page may tidy its address once it starts
function el(tag, cls, text){ var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
function fill(t, o){ return String(t).replace(/\{(\w+)\}/g, function(m, k){ return (o && k in o) ? o[k] : m; }); }
function fold(t){ return String(t || '').normalize('NFKD').toLowerCase().replace(/[̀-ͯ]/g, '').replace(/[^\p{L}\p{N}]+/gu, ' '); }
function pic(src, key){ var img = el('img'); img.alt = ''; img.loading = 'lazy'; img.src = src;
  img.onerror = function(){ tries[key] = (tries[key] || 0) + 1; if (tries[key] > 10 || !img.isConnected) { img.onerror = null; img.style.visibility = 'hidden'; return; }
    setTimeout(function(){ if (img.isConnected) img.src = src + '&again=' + tries[key]; }, 1500); }; return img; }
function mount(what){
  // the lane's own mount for this piece (section_html), else her ids on the pages as they stood
  var m = document.querySelector('.libtray-mount[data-piece="' + what + '"]:not([data-done])');
  if (m) { m.dataset.done = '1'; return m; }
  if (C.where === 'design') return document.getElementById('tray');
  return document.getElementById(what === 'clips' ? 'step0' : 'step1');
}
var P = [{what: C.piece || (C.where === 'design' ? 'photos' : 'photos')}];
P.forEach(function(p){ p.at = mount(p.what); });
P = P.filter(function(p){ return p.at; });
if (!P.length) return;
var others = document.querySelectorAll('.ltray').length;
P.forEach(function(p){
  var box = el('section', 'ltray'); box.id = 'libTray' + (p.what === 'clips' ? 'Clips' : '');
  box.appendChild(el('h3', '', W.tray_h + ((others || C.both) ? ': ' + (p.what === 'clips' ? W.tray_clips : W.tray_photos) : '')));
  box.appendChild(el('p', 'lp', C.where === 'talk' ? W.tray_talk_p : W.tray_p));   // v37
  var tools = el('div', 'ltools'), sel = el('select');   // round 8: no search box, the shoot picker only
  sel.setAttribute('aria-label', W.every_shoot);
  tools.appendChild(sel); box.appendChild(tools);
  var folds = el('div', 'lfolds'); folds.appendChild(el('p', 'lnone', W.loading)); box.appendChild(folds);
  var foot = el('div', 'lfoot'), n = el('span'), go = el('button', '', W.tray_go); go.type = 'button'; go.disabled = true;
  foot.appendChild(n); foot.appendChild(go); box.appendChild(foot);
  go.hidden = true;                                  // v37: one tap puts a photo in (no Add to my post)
  var say = el('p', 'lsay'); say.setAttribute('role', 'status'); box.appendChild(say);
  p.at.appendChild(box);
  p.sel = sel; p.folds = folds; p.n = n; p.go = go; p.say = say; p.box = box; p.chosen = []; p.open = {};
  sel.addEventListener('change', function(){ draw(p); });
  go.addEventListener('click', function(){ add(p); });
});
function stillReading(){ var r = D && D.reading; return !!(r && r.can && (r.running || r.done < r.total)); }
function draw(p){
  if (!D) return;
  var list = p.what === 'clips' ? D.clips : D.photos;
  if (!p.sel.options.length) { var o = el('option', '', W.every_shoot); o.value = ''; p.sel.appendChild(o);
    D.shoots.forEach(function(s){ if (!list.some(function(it){ return it.key === s.key; })) return;
      var op = el('option', '', s.name + (s.date ? ' · ' + s.date : '')); op.value = s.key === '' ? '~own' : s.key; p.sel.appendChild(op); }); }   // v37: "" is Every shoot's value
  var only = p.sel.value, on = !!only;
  p.folds.textContent = '';
  D.shoots.forEach(function(s){
    var all = list.filter(function(it){ return it.key === s.key; });
    if (!all.length || (only && s.key !== (only === '~own' ? '' : only))) return;
    var mine = all;
    if (on && !mine.length) return;
    var d = el('details'), sm = el('summary');
    sm.appendChild(el('span', '', s.name)); sm.appendChild(el('small', '', (s.date ? s.date + ' · ' : '') + all.length));
    if (on) sm.appendChild(el('span', 'hit', String(mine.length)));
    d.appendChild(sm);
    d.open = on || !!p.open[s.key];
    d.addEventListener('toggle', function(){ if (!on) p.open[s.key] = d.open; if (d.open && !d.dataset.built) build(); });
    var g = el('div', 'lgrid'); d.appendChild(g);
    function build(){
      d.dataset.built = '1';
      mine.forEach(function(it){
        var clip = p.what === 'clips', b = el('button', 'lt' + (p.chosen.indexOf(it.id) > -1 ? ' on' : '')); b.type = 'button';
        var bx = el('div', 'lbox' + (clip ? '' : ' ph'));
        bx.appendChild(pic(clip ? '/reel-vault-still?kit=' + encodeURIComponent(D.vault) + '&from=' + encodeURIComponent(it.key) + '&id=' + encodeURIComponent(it.cid)
                                : '/kit-photo?kit=' + encodeURIComponent(it.pk) + '&n=' + it.n + '&size=s', it.id));
        bx.appendChild(el('span', 'ltk', p.chosen.indexOf(it.id) > -1 ? '✓' : ''));
        if (clip) { var t = Math.max(1, Math.round(it.len)); bx.appendChild(el('span', 'llen', '▶ ' + Math.floor(t / 60) + ':' + String(t % 60).padStart(2, '0'))); }
        b.appendChild(bx);
        if (clip) b.appendChild(el('b', '', it.label));
        b.title = clip ? it.label : (it.words || s.name);
        if (it.away) { b.classList.add('laway'); if (it.at && it.at.l) bx.appendChild(el('span', 'lat', it.at.l)); }
        b.setAttribute('aria-pressed', String(p.chosen.indexOf(it.id) > -1));
        if (C.where === 'talk' && !clip) {            // v37: drag a photo onto a sentence of the talking script
          b.draggable = !it.away;
          b.addEventListener('dragstart', function(e){ e.dataTransfer.setData('text/x-lib', it.id); e.dataTransfer.effectAllowed = 'copy'; document.body.classList.add('libdrag'); });
          b.addEventListener('dragend', function(){ document.body.classList.remove('libdrag'); });
        }
        b.addEventListener('click', function(){
          if (it.away) {                               // ours (kit points): said, never put in; looked at again, since its drive may be back
            p.say.textContent = (it.at && it.at.w) || W.away;
            fetch('/library-data', {cache: 'no-store'}).then(function(r){ return r.json(); }).then(function(j){
              if (!j || !j.ok || j.none) return;
              var now = (clip ? j.clips : j.photos).filter(function(x){ return x.id === it.id; })[0];
              if (now && !now.away) { D = j; p.say.textContent = ''; P.forEach(function(q){ draw(q); }); p.chosen.push(it.id); draw(p); clearTimeout(p.autoT); p.autoT = setTimeout(function(){ add(p); }, 900); }
            }).catch(function(){});
            return;
          }
          var i = p.chosen.indexOf(it.id); if (i > -1) p.chosen.splice(i, 1); else p.chosen.push(it.id);
          var onNow = p.chosen.indexOf(it.id) > -1; b.classList.toggle('on', onNow); b.querySelector('.ltk').textContent = onNow ? '✓' : '';
          b.setAttribute('aria-pressed', String(onNow)); count(p);
          clearTimeout(p.autoT); p.autoT = setTimeout(function(){ add(p); }, 900);   // v37: in a moment later (several taps go together)
        });
        g.appendChild(b);
      });
    }
    if (d.open) build();
    p.folds.appendChild(d);
  });
  if (!p.folds.firstChild) p.folds.appendChild(el('p', 'lnone', list.length ? W.nothing : W.tray_none));
  count(p);
}
function count(p){ p.n.textContent = p.chosen.length ? W.tray_going : W.tray_tap; p.go.disabled = !p.chosen.length; }   // v37
function piece(){
  if (C.where === 'talk') return 'talk';                // v37: a talking single post
  if (C.where !== 'design') return C.reel ? 'reel:' + C.reel : 'reel';
  var d = window.Designer; return d && d.design ? 'design:' + d.design.id : '';
}
function again(){
  try { sessionStorage.setItem('libTrayScroll', String(window.scrollY)); } catch (e) {}
  var u = location.pathname + location.search.replace(/([?&])library=1(&|$)/, '$1').replace(/[?&]$/, '');
  location.replace(u + (u.indexOf('?') > -1 ? '&' : '?') + 'library=1');
}
function add(p){
  var pc = piece(); if (!pc || !p.chosen.length) return;
  p.go.disabled = true; p.say.textContent = W.tray_adding;
  fetch('/single-library-add', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({kit: C.kit, piece: pc, ids: p.chosen.slice()})})
    .then(function(r){ return r.json(); }).then(function(j){
      if (j && j.why === 'newer') { p.say.textContent = j.words || W.didnt; setTimeout(again, 1500); return; }   // another reel is open now: this page is a step behind
      if (!j || !j.ok) { p.say.textContent = (j && j.words) || W.didnt; count(p); return; }
      p.chosen = []; draw(p);
      var added = (j.added || []).length;
      var D2 = window.Designer;
      if (C.where === 'design' && D2 && D2.takePhotos) {
        // the designer takes the new photos the way + Add photos does (D.takePhotos): at the end of the tray, nothing reloaded
        fetch('/design-state?' + D2.Q + D2.KQ + '&design=' + encodeURIComponent(D2.design.id), {cache: 'no-store'})
          .then(function(r){ return r.json(); }).then(function(s){
            var fresh = D2.takePhotos(s);
            if (fresh && fresh.length) { p.say.textContent = (j.words ? j.words + ' ' : '') + W.tray_added_photos; return; }
            if (!added) { p.say.textContent = j.words || ''; return; }
            p.say.textContent = W.tray_added; D2.save.flush().then(function(){ again(); });
          }).catch(function(){ again(); });
        return;
      }
      if (!added) { p.say.textContent = j.words || ''; return; }
      p.say.textContent = W.tray_added; setTimeout(again, 300);
    }).catch(function(){ p.say.textContent = W.didnt; count(p); });
}
fetch('/library-data', {cache: 'no-store'}).then(function(r){ return r.json(); }).then(function(j){
  if (!j || !j.ok || j.none) { P.forEach(function(p){ p.folds.textContent = ''; p.folds.appendChild(el('p', 'lnone', j && j.away ? W.lib_away : j && j.none ? W.no_vault : W.cant_reach)); }); return; }   // ours (v42): the drive away is said
  D = j;
  P.forEach(function(p){ var list = p.what === 'clips' ? D.clips : D.photos; var first = D.shoots.filter(function(s){ return list.some(function(it){ return it.key === s.key; }); })[0];
    if (first && WANT) p.open[first.key] = true; draw(p); });
  var y = null; try { y = sessionStorage.getItem('libTrayScroll'); sessionStorage.removeItem('libTrayScroll'); } catch (e) {}
  if (y !== null) setTimeout(function(){ window.scrollTo(0, +y); }, 400);
  else if (WANT && !others) [700, 1800].forEach(function(t){ setTimeout(function(){ P[0].box.scrollIntoView({block: 'start', behavior: t > 1000 ? 'smooth' : 'auto'}); }, t); });
}).catch(function(){ P.forEach(function(p){ p.folds.textContent = ''; p.folds.appendChild(el('p', 'lnone', W.cant_reach)); }); });
})();
"""


def single_tray_part(where, kind, kit_name, piece="photos", both=False, reel=""):
    """What a single post's own page adds for "From your library": where "design" (the designers) or "reel" (the
    reel page), the post's kind, the Single posts kit's folder name, which piece ("photos" or "clips"). Styles and
    one inline script (the designer lets no script be loaded by address). The styles are the same for every
    section on a page; a page with two sections gets them twice, harmlessly."""
    w = {k: re.sub(r"</?em>", "", v) for k, v in WORDS.items()}
    w.update(OUR_WORDS)
    conf = json.dumps({"where": where, "kind": kind, "kit": kit_name, "piece": piece, "both": both, "reel": reel, "words": w},
                      ensure_ascii=True).replace("<", "\\u003c")
    return ("<style>" + TRAY_CSS + "</style><script>window.LIB_TRAY_CONF=" + conf + ";"
            + TRAY_JS.replace("</script", "<\\/script") + "</script>")


# ---------------------------------------------------------------- routes

def _send(handler, obj, code=200):
    import new_kit_box
    return new_kit_box._send(handler, obj, code)


def handle_get(handler, path, query):
    import arrange
    import new_kit_box
    try:
        if not arrange.our_host(handler):
            return _send(handler, {"ok": False}, 403)
        if path == "/library":
            return arrange._send_page(handler, page_html())
        if new_kit_box._cross_site(handler):
            return _send(handler, {"ok": False}, 403)
        if path == "/library-data":
            return _send(handler, data())
        if path == "/library-picks":
            return _send(handler, read_picks())
        return _send(handler, {"ok": False}, 404)
    except (Exception, SystemExit) as e:  # noqa: BLE001
        say(f"library: GET {path} failed: {e.__class__.__name__}: {str(e)[:200]}")
        return _send(handler, {"ok": False, "words": OUR_WORDS["didnt"]}, 500)


def _ids_ok(ids):
    return isinstance(ids, list) and 0 < len(ids) <= IDS_MOST and all(isinstance(i, str) and 1 <= len(i) <= 400 for i in ids)


def handle_post(handler, path, query):
    """POST /library-make, /single-library-add, /single-empty, each behind arrange.guard (this server's own page
    only). (POST /box-library comes through new_kit_box.handle_post, which has checked the body.)"""
    import arrange
    import new_kit_box
    try:
        refused = arrange.guard(handler, "application/json", POST_CAP, path)
        if refused is None and new_kit_box._cross_site(handler):
            refused = (403, arrange.NOT_UNDERSTOOD)
        if refused:
            arrange._drain(handler)
            return _send(handler, {"ok": False, "words": refused[1]}, refused[0])
        n = int(handler.headers.get("Content-Length"))
        try:
            body = json.loads(handler.rfile.read(n).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return _send(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)
        if path == "/library-make":
            if not isinstance(body, dict) or set(body) != {"kind", "ids"} or not _ids_ok(body["ids"]):
                return _send(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)
            code, out = make(body["kind"], body["ids"])
            return _send(handler, out, code)
        if path == "/single-library-add":
            if (not isinstance(body, dict) or set(body) != {"kit", "piece", "ids"} or not _ids_ok(body["ids"])
                    or not isinstance(body["kit"], str) or not isinstance(body["piece"], str) or len(body["piece"]) > 80):
                return _send(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)
            code, out = add_to_post(body["kit"], body["piece"], body["ids"])
            return _send(handler, out, code)
        if path == "/single-empty":
            if not isinstance(body, dict) or set(body) != {"kind"} or body["kind"] not in KINDS:
                return _send(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 400)
            code, out = make_empty(body["kind"])
            return _send(handler, out, code)
        return _send(handler, {"ok": False, "words": arrange.NOT_UNDERSTOOD}, 404)
    except (Exception, SystemExit) as e:  # noqa: BLE001
        say(f"library: POST {path} failed: {e.__class__.__name__}: {str(e)[:200]}")
        return _send(handler, {"ok": False, "words": OUR_WORDS["didnt"]}, 500)


# ---------------------------------------------------------------- commands

ALL_MOST = 300          # (v36 fix round) `find --all` lists at most this many of each, newest shoots first as the page


def ensured():
    """ours (v39 fix): the library for a command that needs it, made when there is none yet (a first-time photographer
    who asks for ideas before ever opening Your library). It copies nothing. A command only, never a page load."""
    try:
        v, made = vault.ensure()
        if made:
            vault.relist(v, quick=True)
        return v
    except (vault.Trouble, OSError):
        return None


def _no_library_line(away):
    """ours (v42): what a command says when there is no library to read (Open my library is off Your post kits now)."""
    if away:
        return "The library isn't there right now: the drive with Your Content isn't plugged in. Ask them to plug it in."
    return ("The library couldn't be made (the Assistant folder isn't set up yet). "
            "They can press + Add to my library on Your library, which makes it.")


def _held_note(x):
    """ours (kit points): what `find` adds to a line whose file can't be used right now (its drive, say)."""
    return f" | can't be used right now: {x['at']['w']}" if x.get("at") else ""


def cmd_find(query, photos=True, clips=True, every=False):
    ensured()
    d = data()
    if d.get("none"):
        say(_no_library_line(d.get("away")))
        return 2
    names = {s["key"]: s["name"] for s in d["shoots"]}
    pw = vault.search_words(query)
    cw = vault.search_words(query, clips=True)
    # ours (v40 fix): each clip's line also names its video file and its seconds in it, so the steadiest seconds
    # steady.py prints by video file ("1. IMG_1234.MOV: steadiest 0.4-2.4 s") can be matched to the clip ids an idea
    # must use. A file name only, in the chat only: never a path, and the page's own data is unchanged.
    where = {}
    if clips:
        try:
            v_ = vault.find()
            for c in vault.catalog(v_, photos=False)["clips"] if v_ is not None else ():
                if c.get("video"):
                    where["c:" + vault.clip_out_key(c["kit"], c["id"])] = " | in %s, %g-%g s" % (c["video"], c["start"], c["end"])
        except (Exception, SystemExit):  # noqa: BLE001  (the lines are simply as they were)
            where = {}
    r = d.get("reading") or {}
    if r.get("can") and (r.get("running") or r.get("done", 0) < r.get("total", 0)):
        say("Still reading the library's photos for search: %d of %d. A word may find more in a few minutes." % (r.get("done", 0), r.get("total", 0)))
    if every:
        # (v36 fix round) a pick with no words to search by ("Pick from my library for this single post"): the whole
        # library, one line each (text only: what it is, never a picture), so the shortlist can be made from it
        if photos:
            say(f"Photos in the library: {len(d['photos'])}" + (f" (the first {ALL_MOST} listed)" if len(d["photos"]) > ALL_MOST else ""))
            for p in d["photos"][:ALL_MOST]:
                say(f"  {p['id']} | {names.get(p['key'], p['key'])} | {p['words'][:160]}{_held_note(p)}")
        if clips:
            say(f"Clips in the library: {len(d['clips'])}" + (f" (the first {ALL_MOST} listed)" if len(d["clips"]) > ALL_MOST else ""))
            for c in d["clips"][:ALL_MOST]:
                say(f"  {c['id']} | {names.get(c['key'], c['key'])} | {c['label']} | {c['len']:g} s{where.get(c['id'], '')}{_held_note(c)}")
        say("Mark the best ones chosen on the page: library_page.py pick --for \"<their words>\" <ids>")
        return 0
    if photos:
        got = [p for p in d["photos"] if vault.found(pw, p["text"])] if pw else []
        say(f"Photos matching \"{' '.join(pw)}\": {len(got)}" if pw else "Photos: no word to search by. (find --all lists the whole library.)")
        for p in got:
            say(f"  {p['id']} | {names.get(p['key'], p['key'])} | {p['words'][:160]}{_held_note(p)}")
    if clips:
        got = [c for c in d["clips"] if vault.found(cw, c["text"])] if cw else []
        say(f"Clips matching \"{' '.join(cw)}\": {len(got)}" if cw else "Clips: no word to search by. (find --all lists the whole library.)")
        for c in got:
            say(f"  {c['id']} | {names.get(c['key'], c['key'])} | {c['label']} | {c['len']:g} s{where.get(c['id'], '')}{_held_note(c)}")
    say("Mark the best ones chosen on the page: library_page.py pick --for \"<their words>\" <ids>")
    return 0


def cmd_pick(words, args, clear=False):
    if clear:
        write_picks("", [])
        say("Cleared what the Assistant picked.")
        return 0
    ids = _ids_from_args(args)
    if not ids:
        say("STOP: give the ids to mark (p12, c:<shoot>:<clip id>, or vault numbers).")
        return 2
    d = data()
    known = {x["id"] for x in d.get("photos", []) + d.get("clips", [])}
    good = [i for i in ids if i in known]
    bad = [i for i in ids if i not in known]
    if not good:
        say("STOP: none of those are in the library.")
        return 1
    write_picks(" ".join(str(words or "").split())[:300], good)
    say(f"Marked {len(good)} chosen on Your library page" + (f" ({len(bad)} not in the library: {', '.join(bad[:5])})" if bad else "") + ".")
    say("The page shows them chosen within a few seconds (it checks while it is open).")
    say("Now save what you saw on the sheets, for every photo you looked at that has no description yet: "
        "library_page.py describe --file words.json   ({\"photos\": {\"p240\": {\"words\": \"...\"}}})")   # v37
    return 0


def cmd_describe(file):
    """v37 (Nicole, Dec 2): save what the Assistant saw while it picked, so the library's search finds it next time
    without anyone asking. The file is keyed by the library's own ids, the ones find and pick use: {"photos": {"p240":
    {"words": "..."}, "12": {...}, "s:<kit>:3": {...}}}. Each description goes to the post kit the photo came from
    (photo_words.describe there, with that kit's own number), a photo added to the library itself to the library, a
    photo dragged into a single post to the Single posts kit. Every group is checked before anything is saved: one
    wrong id or line saves nothing. No photo is touched or renamed."""
    import json
    import tempfile
    import arrange
    import kit as kit_mod
    import photo_words
    try:
        d = json.loads(Path(file).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as e:
        say(f"STOP: couldn't read the file ({e.__class__.__name__}). Nothing was saved.")
        return 2
    if not isinstance(d, dict) or not isinstance(d.get("photos"), dict) or not d["photos"] or set(d) - {"photos"}:
        say('STOP: the file needs {"photos": {"<library id>": {"words": "..."}}}. Nothing was saved.')
        return 2
    v = vault.find()
    if v is None:
        say("STOP: the library isn't set up yet. Nothing was saved.")
        return 2
    rows = {r["n"]: r for r in arrange.sheet_rows(v)}
    groups, bad = {}, []                            # kit's folder name -> {"<its number>": {"words": ...}}
    for k, w in d["photos"].items():
        ids = _ids_from_args([k])
        i = ids[0] if len(ids) == 1 else ""
        if i.startswith("p") and int(i[1:]) in rows:
            r = rows[int(i[1:])]
            member = r.get("kit")
            if isinstance(member, str) and member and r.get("src"):
                groups.setdefault(member, {})[str(r["src"])] = w
            else:
                groups.setdefault(v.name, {})[str(r["n"])] = w
        elif i.startswith("s:"):
            kit_name, n = i[2:].rsplit(":", 1)
            groups.setdefault(kit_name, {})[n] = w
        else:
            bad.append(str(k))
    if bad:
        say(f"STOP: not in the library: {', '.join(bad[:5])}. Nothing was saved.")
        return 2
    kits = {}
    for name, photos in groups.items():
        try:
            kit = kit_mod.find_kit(name)
        except SystemExit:
            say(f"STOP: the post kit {name} couldn't be found. Nothing was saved.")
            return 2
        own, others = photo_words._own_rows(kit)
        try:
            photo_words.check_words({"photos": photos}, own, others)
        except photo_words.Wrong as e:
            say(f"STOP: {e} Nothing was saved.")
            return 2
        kits[name] = (kit, photos)
    saved, code = 0, 0
    for name, (kit, photos) in kits.items():
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as t:
            json.dump({"photos": photos}, t)
        try:
            c, lines = photo_words.describe(kit, t.name)
        finally:
            Path(t.name).unlink(missing_ok=True)
        if c != 0:
            code = c
            for line in lines:
                say(line)
        else:
            saved += len(photos)
    if code == 0:
        say(f"Saved {saved} descriptions, each with its own post kit. No photo was touched or renamed. Search finds them now.")
    return code


def cmd_shoots():
    """Round 7 (Nicole, Dec 3: a library search must cost a fraction of the plan): every shoot in the library with its
    notes, written once at idea time (photo_words.py notes): its photo count, how many photos have a line, its
    paragraph and its best frames by the library's own ids (p<n>, as find prints them and vault.py relist --only
    takes them). A shoot with no notes yet says so, with the two commands that give it notes. Reads only; never
    looks at a picture."""
    import arrange
    import photo_words
    v = ensured()
    if v is None:
        import ideas
        say(_no_library_line(ideas.shoots_away()))
        return 2
    try:
        import vault_page
        vault_page._bring_up_to_date(v)
    except (Exception, SystemExit):  # noqa: BLE001  (the list as it is still reads)
        pass
    rows = arrange.sheet_rows(v)
    lib = {}
    for r in rows:
        if isinstance(r.get("kit"), str) and r["kit"] and type(r.get("src")) is int:
            lib[(r["kit"], r["src"])] = r["n"]
        else:
            lib[("", r["n"])] = r["n"]
    groups = [(m["path"], m["name"], m["date"], m["folder"]) for m in vault.members(v) if m["photos"]]
    own = [r for r in rows if not (isinstance(r.get("kit"), str) and r["kit"])]
    if own:
        groups.append((v, OUR_WORDS["added_group"], "", ""))
    with_notes, total, blocks = 0, 0, []
    for path, name, day, folder in groups:
        kit_rows = arrange.sheet_rows(path) if folder else own
        n = len(kit_rows)
        total += n
        words = photo_words.read(path)
        lined = sum(1 for r in kit_rows if (words.get(str(r["n"])) or {}).get("words"))
        notes = photo_words.read_notes(path)
        head = f"== {name}" + (f" ({_nice_day(day)})" if day else "") + f" · {n} photo{'' if n == 1 else 's'} · {lined} with a line"
        if notes.get("about") and notes.get("best"):
            with_notes += 1
            best = [lib.get((folder, b) if folder else ("", b)) for b in notes["best"]]
            best = ", ".join(f"p{b}" for b in best if b)
            blocks.append([head + (f" · folder \"{folder}\"" if folder else ""), "   " + notes["about"],
                           "   Best: " + (best or "(not in the library's list yet)")])
        else:
            words_for = folder or v.name
            look = (f"photo_words.py sheets \"{words_for}\"" if folder else
                    f"vault.py relist --sheets --only \"{photo_words.spans([r['n'] for r in kit_rows]).replace(', ', ',')}\" (only these photos, never the whole library)")
            blocks.append([head + " · NO NOTES YET", f"   Look at its sheets once and write its notes: {look},"
                           f" then photo_words.py notes \"{words_for}\" --file notes.json (parts/ideas.md, step 5 of Give me ideas)."])
    say(f"YOUR LIBRARY: {len(groups)} shoots, {total} photos; {with_notes} with notes"
        + (f", {len(groups) - with_notes} with none yet" if with_notes < len(groups) else "") + ".")
    for b in blocks:
        for line in b:
            say(line)
    say("THEN: choose the shoots that fit, narrow with library_page.py find \"<words>\" --photos, and look at only a shortlist:"
        " vault.py relist --sheets --only \"p12, p40, ...\" (generous, up to about 48). Choose by looking, never from words alone.")
    return 0


def cmd_status():
    """How far the library's photos have been read for search, and whether this computer can read them."""
    v = vault.find()
    if v is None:
        say("The library isn't set up yet (no vault).")
        return 2
    r = reading(v)
    if not r["can"]:
        say("This computer can't look at photos to tag them (a PC): search goes by the Assistant's descriptions and shoot names.")
    say("Read for search: %d of %d photos%s." % (r["done"], r["total"], " (reading now)" if r["running"] else ""))
    if r["can"] and not r["running"] and r["done"] < r["total"]:
        say("Started: " + ("yes" if start_reading(v) else "no (nothing to do, or it is already running)"))
    return 0


def main():
    this_computer.utf8_output()
    ap = argparse.ArgumentParser(description="Your library: find, and mark what the Assistant picked")
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("find")
    f.add_argument("words", nargs="?", default="")
    f.add_argument("--all", dest="every", action="store_true", help="list the whole library (a pick with no words)")
    g = f.add_mutually_exclusive_group()
    g.add_argument("--photos", action="store_true")
    g.add_argument("--clips", action="store_true")
    p = sub.add_parser("pick")
    p.add_argument("--for", dest="words", default="")
    p.add_argument("--clear", action="store_true")
    p.add_argument("ids", nargs="*")
    sub.add_parser("status")
    sub.add_parser("shoots")          # round 7: every shoot's notes, the whole library at once
    de = sub.add_parser("describe")   # v37: save what the Assistant saw while it picked
    de.add_argument("--file", required=True)
    a = ap.parse_args()
    if a.cmd == "describe":
        return cmd_describe(a.file)
    if a.cmd == "find":
        return cmd_find(a.words, photos=not a.clips, clips=not a.photos, every=a.every)
    if a.cmd == "status":
        return cmd_status()
    if a.cmd == "shoots":
        return cmd_shoots()
    return cmd_pick(a.words, a.ids, a.clear)


if __name__ == "__main__":
    sys.exit(main())
