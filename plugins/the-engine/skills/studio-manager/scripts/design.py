#!/usr/bin/env python3
"""The carousel designer's records, rules and routes: a page where the photographer lays out carousel slides.

Photos sit as frames on a strip of slides, with text boxes, brand colors, saved designs and templates, and
"Save slides" puts the finished slides in the kit's Carousel folder. The page itself is design_page.py; it is
served by the page server (posting_queue.py), which hands every request for it to handle_get / handle_post
here. This file holds no page code.

    python3 design.py open "beach" [--design <id>]     get the page ready and print its address
    python3 design.py show "beach"                     the shoot's designs and the sets of slides saved from them
    python3 design.py commit "<kit>" --design <id> --set <token> [--rev N]
                                                       put a staged set of slides into the Carousel folder (the
                                                       page's Save slides runs this, as a process of its own)
    python3 design.py took "beach"                     Claude has told them about the save: clear the waiting line
                                                       (the kit name exactly as the line gives it also works when the
                                                       folder has been renamed since)
    python3 design.py tidy "beach"                     clear the waiting slides of saves that were never finished
    every command takes --kind stories for the stories designer (below); without it, the carousel's
    python3 design.py note "beach" [--design <id>]     "Pick my carousel photos for <shoot>" (Nicole's v27): the note
                                                       they wrote for the assistant, and the frames of the design
                                                       that is to be filled
    python3 design.py fill "beach" --photos 3,8,12 [--design <id>] [--replace]
                                                       put the assistant's pick into that design's frames, in order
    python3 design.py story-note "beach" [--design <id>]
                                                       "Pick my story photos for <shoot>": the same for a set of
                                                       stories (note --kind stories)
    python3 design.py story-fill "beach" --photos 3,8,12 [--design <id>] [--replace]
                                                       put the assistant's pick into that set's frames (fill --kind stories)

THE STORIES DESIGNER (?kind=stories on the page, --kind stories on a command; Nicole's v19). The same page and the
same rules for Instagram stories: each box is one 9:16 story (1080 by 1920), a set holds 1 to 40, "+ Add stories"
adds after the last story and never replaces, her layouts, text with a look (Plain, Box, Neon), her story
fonts, and "Save stories" puts the set in the kit's Stories folder as "<set name> - 01.jpg", then "<set name>
(2) - 01.jpg" (decision 17). Every difference between the two kinds is in KINDS. A carousel's records,
names and slides are exactly as they were; a story's are kept apart from them in every folder below.

SETS OF STORIES (Nicole's v26, Nov 13; this replaces the Nov 6 "one stories design a shoot"). A shoot's stories are
designs like a carousel's: each set has a name, the page has "My story sets" and "+ New set of stories", and a set
is opened by its id. The first visit still makes one empty white set ("<Shoot> stories") and opens on "Add
stories"; the next is "<Shoot> stories 2". A shoot that had its one stories design before v26 has it as its first
set, in the same file, untouched. The kit's card shows the set SAVED last (kit.json "stories_set"), and, while no
stories are saved, a small picture of the set CHANGED last, exactly as a carousel's designs do.
  * "Let my assistant choose the photos": the note they write for the assistant is kept with the set of stories, or
    the carousel design, as "ask" (hers: v26 on stories, v27 on carousels too)
    (text, up to 600 letters, never part of the layout, so it never changes a saved story). The chat's side is
    story-note (reads the note and the set's frames) and story-fill (puts the assistant's pick in the frames);
    with no set named they take the set Copy was pressed on, or that was changed, last (Copy notes a time with
    the set, "asked", through POST /design-asked: nothing else about the set changes). story-fill is safe to run
    twice: the same pick again writes nothing, and a photo already in the set is never put in a second time;
    choosing photos is the assistant's job, the words on a story are the photographer's (rule 11).
  * Her story templates come first among the layouts, in her order, with her placeholder words: Gallery delivered
    (4), My editing queue (1; no photo; its list is filled on the page from GET /design-queue, the editing queue's
    waiting shoots in order, as named), The full story (10), Seamless swipe (6).

THE FIRST DESIGN IS AN EXAMPLE (Nicole, Nov 23). The first visit to a shoot with no carousel design makes one laid
out like a magazine story: a mix of layouts, no head cut, no words. The rules are design_first.py's (shapes, and on
a Mac the faces in the small copies; never looked at by eye); ensure_design is the only caller (new_design's
first=True), the record keeps how it was made as "example", and if the rules ever fail the old one-photo-per-slide
design is made instead. An existing design is never rebuilt; a design asked for with no layout ("+ New design",
One photo per slide) is as it always was; the vault's first design is blank; stories start with one empty story.
MY VAULT'S TRAY (Nicole, Nov 23): in the vault both designers group the photos by shoot, as the vault's reel page
does (design_js_vault.py, put on the page only for the vault by design_page.page_html(vault=True)).

Rules this file keeps:
  * Everything the page knows is on disk, saved as they work, with a counter (rev). A reload, a server that
    starts over or a new port loses nothing. Nothing that matters is in the browser's storage.
  * A page names a shoot only by its kit folder NAME, a photo only by its NUMBER on the kit's numbered list,
    a design or template only by an id this file made. No route takes a path or a file name, and no answer
    contains one. The browser only ever gets JPEG copies the Assistant made (arrange.py's /kit-photo).
  * Nothing is deleted or written over. There is no way to delete a design or a template. The version of a
    design before the last save is kept beside it. Finished slides wait in the kit's hidden folder until every
    one has arrived, and go into the Carousel folder as a whole set, under a name chosen from what is in that
    folder and written down BEFORE the first file moves. A save that was cut off is finished under the same
    name by the next try. A second save makes a new set beside the first. The plain slides, Canva's slides
    and anything else in that folder are never touched. Once a slide of a set has been put in the Carousel
    folder, what happens to it there is the photographer's business: a slide they rename, move or change is
    left as it is, and no other slide is moved because of it. A set that could not be finished part way is
    put back to wait, and a slide that came back that way is never cleared (it is set aside, see below).
    The only files ever cleared are slides that never reached the Carousel folder, from saves nobody finished.
  * "Already saved" is said only when saving now would make the very same slides: the same layout, under the
    same name, from the same edit of every photo, with the same fonts, and every file still in the folder.
  * kit.json is written only by commands (this file's commit, run as a process of its own), never by a
    server thread.
  * Every POST goes through arrange.guard (Host, Origin, Content-Type, Content-Length) and is checked field
    by field. Unknown keys are dropped. A font name must match FONT before it is kept.
  * Nothing here exits the process outside main(): a server thread must never bring the server down.

Records (<kit> is the shoot's folder in Your Content; <studio> is STUDIO_HOME, ~/.studio unless set):
  <kit>/.kit/designs/<id>.json           one design: {v, id, name, updated, t, rev, stamp, names, state, from, dropped}
  <kit>/.kit/designs/<id>.prev.json      that design as it was before its last save
  <kit>/.kit/designs/<id>.preview.jpg    a small picture of that design's first slides, for the post kit's card
                                         while no slides are saved (Nicole's v24). The Assistant's own: drawn by
                                         the designer's page after a good save and when a design opens, replaced
                                         each time, never counted or listed as a design, nothing of theirs
  <kit>/.kit/designs/earlier/<id> <YYYY-MM-DD>.json
                                         that design as it stood at the end of that day (kept when the first
                                         change of a later day comes in; one a day at most)
  <kit>/.kit/designs/sets/<id>-<token>.json
                                         one press of Save slides: the set's name, its files and their hashes, and
                                         the layout that made it. Written "moving" before the first file moves,
                                         "done" when the set is whole, "undone" when it had to be put back. "n"
                                         numbers the kit's saves in the order they were written down. "drawn" is
                                         what the slides were drawn from (each photo's mark, fonts that fell back
                                         to Georgia); "theirs" names slides the photographer changed by hand after
                                         they were put in; "back" names slides an undone set took back to staging.
  <kit>/.kit/design-staging/<id>-<token>/slide-NN.jpg
                                         slides that have arrived and are waiting for their set
  <kit>/.kit/design-slides-older/<when> <set name>/<the slide's name>
                                         slides of a set that could not be finished, which had already been in
                                         the Carousel folder: set aside here a day later, never cleared
  <kit>/.kit/design.lock                 held for every read-change-write of a design
  <kit>/.kit/slides.lock                 kit.py's own: held while files go into the Carousel folder
  <kit>/.kit/kit.json                    "carousel_set" (the newest laid-out set) and "laid_out" (every one)
  <studio>/design-templates/<id>.json    a template: a layout with empty frames, shared by every shoot
  <studio>/design-templates/<id>.prev.json   that template as it was before its last rename
  <studio>/brand.json                    the brand colors, shared by every shoot
  <studio>/design-fonts.json             fonts they loaded by name ("Yours")
  <studio>/design-text-style.json        the look of the text used last, per kind (ours, v42)
  <studio>/arrange-waiting.json          arrange.py's list: a line for Claude after a save (piece "design"; stories: "stories")
Stories keep the same records in their own places: <kit>/.kit/story-designs/ (with sets/ and earlier/ inside it),
<kit>/.kit/story-staging/, <kit>/.kit/story-slides-older/, <kit>/.kit/stories.lock (held while files go into the
Stories folder), kit.json "stories_set" and "stories_laid_out" (kit.stories_shown reads them), and
<studio>/story-templates/ (kept apart from a carousel's). The brand colors and "Yours" are shared by both.

On a PC (the PC pass of Nov 6; every line of it unproven on a real PC until GitHub's Windows machine runs
tests/pc_design.py). Everything the two computers do differently is asked of this_computer.py, or of the helpers in
arrange.py and kit.py that ask it; nothing here does a Mac-only thing itself:
  * text out (this_computer.utf8_output), records saved over a file that may be open (arrange.write_whole ->
    this_computer.replace), a slide given its name without ever taking one (kit.place -> this_computer.rename_new:
    a Mac's hard link, a look and a rename where the drive has no links, Windows' own refusing rename), the locks
    (arrange.locked and kit._held -> this_computer.try_lock), the commit started with no window
    (this_computer.popen_detached), this computer's own page asked for with no proxy (this_computer.open_local).
  * names: a saved slide's name is made by this_computer.safe_name (none of the characters Windows refuses, no
    dot or space at the end, never CON, AUX, NUL...), the same on both computers so a drive can move between them.
  * how long a path may be: a PC opens nothing past 260 characters. A slide whose full address in the Carousel
    folder would pass that (this_computer.path_too_long), or a kit too deep in folders for the designer's own
    hidden files where long paths are off (records_path_too_long), is refused in plain words BEFORE anything is
    staged or written (name_too_long, too_deep). A Mac has no such limit and measures nothing.
  * no record holds a path: a save's record names its files by name only, so there is no slash to get wrong.

Python 3.9, standard library only.
"""
import argparse
import errno
import hashlib
import json
import math
import os
import random
import re
import socket
import struct
import zlib
import subprocess
import sys
import threading
import time
import unicodedata
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qs, quote

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import this_computer  # noqa: E402
import arrange  # noqa: E402
import kit as kit_mod  # noqa: E402
import posts  # noqa: E402
import design_first  # noqa: E402
import kit_ready  # noqa: E402  (v32: a kit with no numbered list gets one made by the page; no line sends them to the chat)

HOME = arrange.HOME                     # STUDIO_HOME, as every other script resolves it
TEMPLATES = HOME / "design-templates"
BRAND = HOME / "brand.json"
FONTS_FILE = HOME / "design-fonts.json"
TEXT_STYLE_FILE = HOME / "design-text-style.json"   # ours (v42): the look of the text used last, one per kind
FONT_DIR = HERE.parent.parent.parent / "shared" / "fonts"      # the font files the plugin carries

# ---------- the decisions, each in one place ----------
W, H = 1080, 1350                       # one slide, the shape Instagram shows in the feed (4:5)
SLIDES_MIN, SLIDES_MAX = 1, 20         # decision 12 (Nicole, Nov 6): one slide on its own is a single post
MAX_BLOCKS = 80                         # photos and text boxes together, in one design
MAX_TEXTS = 40
TEXT_MAX = 2000                         # letters in one text box
TEXT_TOTAL = 20000                      # letters in all of a design's text boxes together
NAME_MAX = 80                           # letters in a design's or a template's name
FRAME_MIN = 60                          # the smallest a photo frame may be, each way
TEXT_W_MIN = 80                         # the narrowest a text box may be
TEXT_H_MAX = 13500                      # a text box's height is worked out by the page from its lines
ON_STRIP = 40                           # at least this much of every block stays on the strip
XY_MAX = 100000                         # nothing sane is further from the strip than this
ZOOM = (1, 25)                          # a photo inside its frame: the page's slider and wheel reach 3; the Crop window (hers, v27) up
                                        # to 25, a box 4% of the photo, which is as far as her window goes (its MIN of .04)
SIZE = (8, 600)                         # text size, in strip pixels
LS = (-20, 200)                         # letter spacing, in strip pixels
LH = (0.5, 3)                           # line height, as a multiple of the size
BORDER = (1, 200)                       # a frame's border, in strip pixels
ALIGN = ("left", "center", "right")
WEIGHTS = (400, 700)
BRAND_MAX = 16
YOURS_MAX = 60                          # fonts kept under "Yours"
DESIGNS_MAX = 200                       # designs in one shoot
TEMPLATES_MAX = 200
DEFAULT_SLIDES = 5                      # a blank design
SEED_MOST = 8                           # one photo per slide when the shoot has no carousel order yet
DEFAULT_TEXT = "Your words here"
DEFAULT_FONT = "Playfair Display"
FALLBACK_FONT = "Georgia"               # what text is drawn in when its font can't be loaded
GOOGLE_CSS = "https://fonts.googleapis.com/css2"
OPEN_NEW = "NEW: this shoot had no design, so one was made just now, with one photo on each slide."
OPEN_NEW_EXAMPLE = ("NEW: this shoot had no design, so one was made just now as an EXAMPLE: {n} with a mix of layouts ({kinds}), "
                    "no words on it. It was laid out by rule from the photos' shapes and where the faces are, so that no head is cut; "
                    "nobody has looked at it by eye. Everything on it can be changed.")
OPEN_NEW_EXAMPLE_WHOLE = ("NEW: this shoot had no design, so one was made just now as an EXAMPLE: {n} with a mix of layouts ({kinds}), "
                          "no words on it. Nothing on this {pc} can look for faces, so every photo is shown whole rather than cut into "
                          "by guesswork; nobody has looked at it by eye. Everything on it can be changed.")
# how the Assistant names a layout of the example in that line (design_first.py's kinds)
EXAMPLE_KINDS = {"full": "a photo filling its slide", "pair": "two photos together", "spread": "a photo across two slides",
                 "border": "a photo with a border", "inset": "a smaller bordered photo", "closer": "a small photo on a quiet last slide"}
OPEN_NEW_BLANK = "BLANK: the vault had no design, so a blank one was made just now. Nothing is on it until they put photos on, or ask you to."
OPEN_THEIRS = "THEIRS: this design was already here. It is as they left it."
SET_NAME = "{base} - slide {i:02d}.jpg"         # a saved slide's file name in the Carousel folder
SET_AGAIN = "{base} ({k})"                      # the same design saved again: "<name> (2)", "<name> (3)". In brackets,
                                                # because a design's own name often ends in a number
                                                # ("Beach carousel 1"), and "Beach carousel 1 2" reads like a mistake
# Stories (decision 17: the carousel's pattern): "<short> stories - 01.jpg", then "<short> stories (2) - 01.jpg"
STORY_SET_NAME = "{base} - {i:02d}.jpg"
STORY_SET_AGAIN = "{base} ({k})"
# "Save just this slide" (hers, v27; Nicole, Nov 15: "I just want to save number 3"): one slide saved beside the
# design's newest set, never over anything: "<the set's name> - slide 03 updated.jpg", then "updated 2", "updated 3"...
# (a story's: "<the set's name> - 03 updated.jpg"). The set's name is the design's own last finished set (hers guessed
# it from the folder's prefixes, which can pick another set after a rename by hand).
ONE_NAME = "{base} - slide {i:02d} updated.jpg"
ONE_AGAIN = "{base} - slide {i:02d} updated {k}.jpg"
STORY_ONE_NAME = "{base} - {i:02d} updated.jpg"
STORY_ONE_AGAIN = "{base} - {i:02d} updated {k}.jpg"
STORY_HANDLE_FALLBACK = "yourname"      # decision 18: the name in the stories preview when their handle isn't known
STORY_SAFE = (250, 340)                 # Instagram's name and buttons at the top of a story, its reply bar at the bottom
LOOKS = ("plain", "box", "neon")        # a story's text: plain, on a box behind each line, or neon (stories only)
ASK_MAX = 600                           # letters in the note for the assistant ("Tell your assistant what you want"; hers)
QUEUE_MOST = 12                         # "My editing queue": this many shoots are named, then "+ n more" (hers)
QUEUE_NAMES = 400                       # the most names GET /design-queue hands a page (it only ever shows 12 and a count)
POST_CAP = 262144                       # bytes in a JSON save
SMALL_CAP = 4096                        # bytes in the small JSON posts (a color, a font name, a commit)
SLIDE_CAP = 12 * 1024 * 1024            # bytes in one finished slide
SLIDE_MIN = 1000
PREVIEW_CAP = 1024 * 1024               # bytes in a design's small preview picture (this route's own cap, not a slide's)
PREVIEW_MIN = 200
PREVIEW_MOST = {"carousel": 6, "stories": 4}        # hers: the first 6 slides, or the first 4 stories
PREVIEW_SCALE = {"carousel": 0.2, "stories": 0.15}  # hers: a slide at 20% (216 by 270), a story at 15% (162 by 288)
PREVIEW_GAP = 6                         # white, between one slide and the next
STAGING_KEEP = 86400.0                  # seconds a set that never finished arriving is kept before it is cleared
STAGING_MOST = 60                       # unfinished sets waiting in one kit
STAGING_PRESSED = 3600.0                # when that many are waiting, ones left alone for an hour are cleared too
COMMIT_CAP = 16384                      # bytes in a commit (it says which photos and fonts the slides were drawn from)
COMMIT_WAIT = 60.0                      # seconds the page's Save slides waits for the set to be placed
# A PC only (too_deep): as long as the names made here and by the page get. An id is a letter, the time and four
# of chance (13 today, 14 from the year 2059); the page's name for a press is the same length.
LONGEST_ID = "d" + "0" * 13
LONGEST_TOKEN = "s" + "0" * 13

NOT_FRAMES = ("text", "logo")                           # the kinds of block that are not a photo frame
ID = re.compile(r"[a-z][a-z0-9]{5,23}")                 # a design or template id, made here
TOKEN = re.compile(r"[a-z0-9]{8,24}")                   # the name a page gives one press (a save, a new design)
COLOR = re.compile(r"#[0-9a-fA-F]{6}")
FONT = re.compile(r"[A-Za-z0-9]+(?: [A-Za-z0-9]+)*")    # a font family's name: letters, digits, single spaces
FONT_MAX = 50
STAGED = re.compile(r"slide-(\d\d)\.jpg")

# The page is allowed to load one thing from the internet: Google's font stylesheets and font files, for
# the words on the slides. No script from anywhere, ever. The browser is told so, and keeps to it.
PAGE_CSP = ("default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline' https://fonts.googleapis.com; "
            "font-src 'self' https://fonts.gstatic.com; img-src 'self' blob: data:; connect-src 'self'; "
            "base-uri 'none'; form-action 'none'; frame-ancestors 'none'")

# ---------- words a photographer can see (arrange.py's are used where they already say it) ----------
CANT_FIND = arrange.CANT_FIND
CANT_REACH = arrange.CANT_REACH
NOT_UNDERSTOOD = arrange.NOT_UNDERSTOOD
PHOTOS_CHANGED = arrange.PHOTOS_CHANGED
SAVED_WORD = "Saved"
NEWER = "This design was changed somewhere else. Here's the newest."
NO_DESIGN = "I can't find that design. Reload the page to see this shoot's designs."
TOO_MANY_DESIGNS = "This shoot already has 200 designs. Open one of them and change it instead."
TOO_MANY_BLOCKS = "A design holds up to 80 photos and text boxes. Remove one first."
TEXT_TOO_LONG = "That's more words than one text box holds. Shorten it, or add another text box."
FONT_BAD = "That doesn't look like a font's name. Use letters, numbers and spaces only."
NAME_BAD = "Give it a name, up to 80 letters."
ASK_BAD = "That note is longer than fits. Keep it under 600 letters."
TEMPLATE_EMPTY = "Add some photos or text first, then save it as a template."
TEMPLATE_SAVED = "Saved \"{name}\" to your templates. You'll find it under + New design, in any shoot."
NO_TEMPLATE = "I can't find that template. Close this window and open it again."
TOO_MANY_TEMPLATES = "You have 200 templates, which is as many as fit."
BRAND_FULL = "You've saved 16 brand colors, which is as many as fit. Take one off first."
YOURS_FULL = "Your font list is full. The font still works in this design."
SLIDE_AGAIN = "Something went wrong while the slides were being sent. Nothing was added to your Carousel folder. Press Save slides again."
SLIDES_WAITING = "Too many unfinished saves are waiting. Tell the Assistant and it'll sort it out."
SAVED_SET = "Saved {n} slides in your Carousel folder, named \"{base}\". Nothing was replaced."
SAVED_ONE = "Saved 1 slide in your Carousel folder, named \"{base}\". Nothing was replaced."
ALREADY = "Already saved as \"{base}\". Change something to save a new set."
MISSING = "Not every slide arrived. Nothing was added to your Carousel folder. Press Save slides to try again."
CHANGED = "The design changed while its slides were being made. Nothing was added to your Carousel folder. Press Save slides again."
STILL = "Still saving your slides. One moment."
BUSY = "Your slides are being changed by something else right now. Try again in a moment."
TRY_AGAIN = "The Assistant is busy with this shoot right now. Try again in a moment."
NOT_FINISHED = "Couldn't finish saving your slides. Nothing was lost. Press Save slides again and it will finish."
IN_THE_WAY = "Couldn't save the slides: a file in your Carousel folder has a name one of them needs. Nothing was replaced. Press Save slides again."
DRIVE = "Couldn't save the slides: {why}. Nothing was lost. Press Save slides again once that is put right."
CANT_SAVE = "Your changes can't be saved right now: {why}. They'll be saved by themselves once that is put right."
# Save just this slide (hers, v27): her saved line, whole (the page puts its Open folder button after it), and why one
# was not saved, said inside her "Stopped: <why>. Nothing was overwritten.": each a clause with no full stop (ours).
SAVED_SINGLE = "Saved slide {i} as \"{file}\", in the {shoot} folder under {folder}. Nothing else was changed."
ONE_WHY = {"changed": "the design changed while the slide was being made, so press it again",
           "missing": "the slide didn't arrive whole, so press it again",
           "photos": "a photo on it was exported again since this page opened, so press Reload first",
           "clash": "a file in your Carousel folder took the name it needed, so press it again",
           "redo": "the slide went missing on its way in, so press it again",
           "busy": "your slides are being changed by something else right now, so try again in a moment",
           "still": "it is still being saved, one moment",
           "design": "that design isn't here any more, so reload the page",
           "slide": "that slide isn't in this design any more",
           "waiting": "too many unfinished saves are waiting, so tell the Assistant and it'll sort it out",
           "drive": "couldn't save it ({why}), and nothing was lost, so press it again once that is put right"}
CANT_KEEP = "That couldn't be saved: {why}."
PHOTO_NEWER = ("A photo on these slides was exported again since this page opened, so no slides were made. "
               "Nothing was added to your Carousel folder. Press Reload, then Save slides again.")
# A PC only (a Mac has no such limit and never says these). The limit is said in kit.py's own words (LONG_WORDS).
LONG_NAME = ("Couldn't save the slides: with this design's name, a slide's own name would be too long for this {pc} "
             "to open ({limit}). Nothing was added to your Carousel folder. Give the design a shorter name, then "
             "press Save slides again.")
LONG_FOLDER = ("Couldn't save the slides: this shoot's folder sits too deep in other folders for this {pc} to open "
               "a slide in it ({limit}). Nothing was added to your Carousel folder. Tell the Assistant and it'll sort it out.")
TOO_DEEP = ("This shoot's folder sits too deep in other folders for this {pc} to keep a design of its slides "
            "({limit}). Moving {where} nearer the top of the drive, or a shorter name for this shoot's folder, puts "
            "it right. Nothing was changed.")
WHY_WORDS = {"many": TOO_MANY_BLOCKS, "long": TEXT_TOO_LONG, "font": FONT_BAD, "name": NAME_BAD}

# ---------- the fonts ----------
# Nicole's list, in her three groups; the second item is the weights Google has for the family ("" = one
# weight only). Fraunces is added because the plugin carries it. A family the plugin carries as files is
# served by the Assistant itself (OWN_FACES), so it works with no internet and draws the same every time.
FONT_GROUPS = [
    ("Serif", [("Playfair Display", "400;700"), ("Cormorant Garamond", "400;700"), ("Libre Baskerville", "400;700"),
               ("DM Serif Display", ""), ("Bodoni Moda", "400;700"), ("Lora", "400;700"), ("EB Garamond", "400;700"),
               ("Cinzel", "400;700"), ("Italiana", ""), ("Old Standard TT", "400;700"), ("Abril Fatface", ""),
               ("Fraunces", "")]),
    ("Sans", [("Montserrat", "400;700"), ("Inter", "400;700"), ("Poppins", "400;700"), ("Raleway", "400;700"),
              ("Josefin Sans", "400;700"), ("Work Sans", "400;700"), ("DM Sans", "400;700"), ("Tenor Sans", ""),
              ("Syne", "400;700"), ("Space Grotesk", "400;700"), ("Bebas Neue", ""), ("Oswald", "400;700")]),
    ("Script", [("Great Vibes", ""), ("Allura", ""), ("Pinyon Script", ""), ("Dancing Script", "400;700"),
                ("Homemade Apple", ""), ("La Belle Aurore", ""), ("Caveat", "400;700")]),
]
# (family, the weight the page asks for, style, the file in shared/fonts without its .ttf). 700 is the
# heaviest file the plugin carries for that family (a SemiBold where there is no Bold).
OWN_FACES = [
    ("Cormorant Garamond", 400, "normal", "CormorantGaramond-Regular"),
    ("Cormorant Garamond", 400, "italic", "CormorantGaramond-Italic"),
    ("Cormorant Garamond", 700, "normal", "CormorantGaramond-SemiBold"),
    ("Cormorant Garamond", 700, "italic", "CormorantGaramond-SemiBoldItalic"),
    ("DM Sans", 400, "normal", "DMSans-Regular"),
    ("DM Sans", 700, "normal", "DMSans-SemiBold"),
    ("Fraunces", 400, "normal", "Fraunces-Regular"),
    ("Fraunces", 400, "italic", "Fraunces-Italic"),
    ("Inter", 400, "normal", "Inter-Regular"),
    ("Inter", 700, "normal", "Inter-Bold"),
    ("Montserrat", 400, "normal", "Montserrat-Regular"),
    ("Montserrat", 700, "normal", "Montserrat-SemiBold"),
    # decision 19: Figtree, the stories' Classic font that every new story text starts in. Listed now, used only
    # once its two files are in shared/fonts (a face whose file is missing is never offered or served): until
    # then it comes from Google Fonts like the other story fonts.
    ("Figtree", 400, "normal", "Figtree-Regular"),
    ("Figtree", 700, "normal", "Figtree-Bold"),
]
OWN_FILES = tuple(f[3] for f in OWN_FACES)      # the only names /design-font-file answers to
# The stories designer's own fonts, first in its list: Google Fonts that feel like Instagram's story fonts (Nicole's
# list, v19), each with its Instagram style as a nickname ("Classic · Figtree"). Decision 19 was to carry Figtree in
# the plugin; no Figtree file was on this Mac or in the handoff when stories were built, so it comes from Google like
# the rest, and with no internet its words show in Georgia with the page's usual line. Its two lines are in
# OWN_FACES already: putting Figtree-Regular.ttf and Figtree-Bold.ttf (OFL, Google Fonts' static files) in
# shared/fonts is all it takes.
STORY_FONTS = [("Figtree", "400;700", "Classic"), ("Archivo Narrow", "400;700", "Modern"), ("Yellowtail", "", "Neon"),
               ("Courier Prime", "400;700", "Typewriter"), ("Anton", "", "Strong"), ("DM Serif Display", "", "Editor"),
               ("Bebas Neue", "", "Poster"), ("Playfair Display", "400;700", "Elegant"), ("Fredoka", "400;700", "Bubble"),
               ("Caveat", "400;700", "Handwritten"), ("Lora", "400;700", "Literature")]
STORY_FONT_GROUP = "Story fonts"
# A new text box in a story: Classic, bold, size 72, line height 1.3, black on a white box (hers).
STORY_TEXT = {"font": "Figtree", "size": 72, "weight": 700, "color": "#111111", "look": "box", "boxColor": "#ffffff", "lh": 1.3}


def say(msg):
    try:
        print(msg, flush=True)
    except BrokenPipeError:
        pass
    except UnicodeEncodeError:          # an output that can't spell a name and could not be set to UTF-8: spell it out instead
        try:
            print(str(msg).encode("ascii", "backslashreplace").decode("ascii"), flush=True)
        except (OSError, ValueError):
            pass
    except OSError as e:
        # A PC only (as arrange.py's and kit.py's say): Windows reports a reader that has gone away as "invalid
        # argument" (EINVAL), not as a broken pipe. It happens here for real: the page server stops waiting for a
        # commit after a minute (COMMIT_WAIT) and the commit, still at work, then prints into a closed pipe. The
        # work goes on, as it does on a Mac. A Mac raises anything else, as before.
        if not (this_computer.WINDOWS and e.errno == errno.EINVAL):   # unproven on a real PC
            raise


def now_iso():
    return datetime.now().isoformat(timespec="seconds")


def _test_stop(name):
    """For the tests only: stop dead at a named point, the way a power cut or a kill would.
    DESIGN_TEST_STOP names the point ("after-journal", "after-2" = two files placed, "after-record");
    DESIGN_TEST_STOP_ONCE (a file to make) limits it to one time."""
    if os.environ.get("DESIGN_TEST_STOP") != name:
        return
    once = os.environ.get("DESIGN_TEST_STOP_ONCE")
    if once:
        if os.path.exists(once):
            return
        Path(once).write_text(name, encoding="utf-8")
    os._exit(9)


def new_id(prefix):
    """An id made here, never by a page: a letter, the time, and four letters or digits of chance."""
    n, s = int(time.time() * 1000), ""
    while n:
        n, r = divmod(n, 36)
        s = "0123456789abcdefghijklmnopqrstuvwxyz"[r] + s
    return prefix + s + "".join(random.choice("0123456789abcdefghijklmnopqrstuvwxyz") for _ in range(4))


# ---------- names ----------

TURNERS = set("\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069\u061c\ufeff")   # marks that turn the reading direction, and the byte-order mark


def _unseen(c):
    """A character nobody can see (a zero-width mark, a direction mark): Unicode's "format" kind."""
    return unicodedata.category(c) == "Cf"


def _writable(s):
    """Can this text be written to a file at all? Half of a two-part character (a lone surrogate, which only a
    made-up request can send: the page's own boxes never cut a letter in half) cannot be written as UTF-8."""
    try:
        s.encode("utf-8")
        return True
    except UnicodeEncodeError:
        return False


def clean_name(v):
    """A design's or a template's name as it is kept: one line, no control characters, 1 to 80 letters.
    Marks that turn the reading direction are dropped (they come along when a name is pasted, and can make a
    name read differently from what is stored), and so is anything unseen at either end. None when it is not
    a usable name (one that could never be written to a file among them)."""
    if not isinstance(v, str) or not _writable(v):
        return None
    s = unicodedata.normalize("NFC", v)
    s = "".join(" " if (ord(c) < 32 or ord(c) == 127) else c for c in s if c not in TURNERS)
    s = re.sub(r"\s+", " ", s).strip()
    while s and (_unseen(s[0]) or _unseen(s[-1])):
        s = (s[1:] if _unseen(s[0]) else s[:-1]).strip()
    return s if 1 <= len(s) <= NAME_MAX else None


def clean_ask(v):
    """The note for the assistant ("Tell your assistant what you want") as it is kept: text, no control characters
    but a new line, the marks that turn the reading direction dropped, nothing unseen at either end, up to 600
    letters. "" is no note. None when it is not a note at all (not text, too long, or not writable)."""
    if not isinstance(v, str) or not _writable(v):
        return None
    s = unicodedata.normalize("NFC", v).replace("\r\n", "\n").replace("\r", "\n")
    s = "".join(" " if ((ord(c) < 32 and c != "\n") or ord(c) == 127) else c for c in s if c not in TURNERS).strip()
    while s and (_unseen(s[0]) or _unseen(s[-1])):
        s = (s[1:] if _unseen(s[0]) else s[:-1]).strip()
    return s if len(s) <= ASK_MAX else None


def safe_base(name, kind="carousel"):
    """A design's name as the start of a file name that any drive, a Mac and a PC will take: no slash, colon,
    star, question mark, quote, angle bracket or bar; no dot or space at either end; not one of the names
    Windows keeps for itself; and never the words "(Canva)", which canva_kit.py takes for a Canva slide.
    No character nobody can see either: a drive like Big Kahuna leaves those out when it compares two names,
    so a name that differs from a saved set's only by one of them could never be given a file."""
    s = unicodedata.normalize("NFC", str(name))
    s = re.sub(r"\(canva\)", " ", s, flags=re.I)
    s = "".join(" " if ord(c) == 127 else c for c in s if not _unseen(c))
    # The rest is the one rule every script shares (this_computer.safe_name): the characters Windows refuses and
    # the control characters become a space, no dot or space at either end, at most 80 letters, and a word Windows
    # keeps for itself gets an underscore before any dot ("aux_.txt", "Con_"). The same on both computers.
    fallback = "Stories" if kind == "stories" else "Carousel"
    base = this_computer.safe_name(s, limit=NAME_MAX, fallback=fallback)
    if len(base) > NAME_MAX:
        # That underscore is added after the cut to 80, so "con." and 76 more letters came out 81 long, and the same
        # rule run over it again gave 80: a name that did not settle, and a save whose own record (_journal_ok) was
        # then not known as one. Cut one letter shorter, the underscore fits and the name stays what it is.
        base = this_computer.safe_name(s, limit=NAME_MAX - 1, fallback=fallback)
    return base


def kit_bg(rec):
    """The kit's slide background ('FFFFFF' in the kit record) the way a design keeps a color."""
    v = str(rec.get("slide_background") or kit_mod.PAD_WHITE).lstrip("#")
    return "#" + v.lower() if re.fullmatch(r"[0-9a-fA-F]{6}", v) else "#ffffff"


# ---------- checking a design's layout, field by field ----------

def _num(v, lo, hi, places=2):
    """A plain finite number within lo..hi, rounded; None for anything else (a word, true, NaN, too big)."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    try:
        if not math.isfinite(v) or v < lo or v > hi:
            return None
        r = round(float(v), places)
    except (OverflowError, ValueError, TypeError):
        return None
    return int(r) if r == int(r) else r


def _clamped(v, lo, hi, places):
    """A plain finite number brought inside lo..hi; None if it is not a finite number at all."""
    n = _num(v, -1e9, 1e9, places)
    if n is None:
        return None
    n = max(lo, min(hi, n))
    return int(n) if n == int(n) else n


def _color(v):
    return v.lower() if isinstance(v, str) and COLOR.fullmatch(v) else None


def font_ok(v):
    return isinstance(v, str) and len(v) <= FONT_MAX and bool(FONT.fullmatch(v))


def _on_strip(x, y, w, h, slides, k=None):
    sw, sh = (k["w"], k["h"]) if k else (W, H)
    return x + w >= ON_STRIP and x <= slides * sw - ON_STRIP and y + h >= ON_STRIP and y <= sh - ON_STRIP


def _photo_block(b, slides, on_sheet, template, k=None):
    k = k or KINDS[CAROUSEL]
    out = {"id": b["id"]}
    n = b.get("n")
    if n is not None:
        if template or type(n) is not int or n < 1 or n > 999999 or (on_sheet is not None and n not in on_sheet):
            return None, "photo"
    out["n"] = n
    x, y = _num(b.get("x"), -XY_MAX, XY_MAX), _num(b.get("y"), -XY_MAX, XY_MAX)
    w, h = _num(b.get("w"), FRAME_MIN, slides * k["w"]), _num(b.get("h"), FRAME_MIN, k["h"])
    if None in (x, y, w, h) or not _on_strip(x, y, w, h, slides, k):
        return None, "frame"
    out.update(x=x, y=y, w=w, h=h)
    ox, oy = _clamped(b.get("ox", 0.5), 0, 1, 4), _clamped(b.get("oy", 0.5), 0, 1, 4)
    zoom = _clamped(b.get("zoom", 1), ZOOM[0], ZOOM[1], 3)
    if None in (ox, oy, zoom):
        return None, "crop"
    out.update(ox=ox, oy=oy, zoom=zoom)
    if b.get("border") is not None:
        bd = b["border"]
        if not isinstance(bd, dict):
            return None, "border"
        bw, bc = _num(bd.get("w"), BORDER[0], BORDER[1]), _color(bd.get("color"))
        if bw is None or bc is None:
            return None, "border"
        out["border"] = {"w": bw, "color": bc}
    if b.get("slot") is not None:
        if type(b["slot"]) is not int or not 1 <= b["slot"] <= 999:
            return None, "slot"
        out["slot"] = b["slot"]
    return out, None


def _text_block(b, slides, k=None):
    k = k or KINDS[CAROUSEL]
    text = b.get("text")
    if not isinstance(text, str):
        return None, "text"
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    if any((ord(c) < 32 and c != "\n") or ord(c) == 127 for c in text) or not _writable(text):
        return None, "text"
    if len(text) > TEXT_MAX:
        return None, "long"
    if not font_ok(b.get("font")):
        return None, "font"
    size = _num(b.get("size"), SIZE[0], SIZE[1])
    ls, lh = _num(b.get("ls", 0), LS[0], LS[1]), _num(b.get("lh", 1.15), LH[0], LH[1], 3)
    color = _color(b.get("color"))
    weight, italic, upper, al = b.get("weight", 400), b.get("italic", False), b.get("upper", False), b.get("al", "center")
    if (None in (size, ls, lh, color) or type(weight) is not int or weight not in WEIGHTS or type(italic) is not bool
            or type(upper) is not bool or al not in ALIGN or not isinstance(al, str)):
        return None, "style"
    x, y = _num(b.get("x"), -XY_MAX, XY_MAX), _num(b.get("y"), -XY_MAX, XY_MAX)
    w, h = _num(b.get("w"), TEXT_W_MIN, slides * k["w"]), _num(b.get("h"), 1, TEXT_H_MAX)
    if None in (x, y, w, h) or not _on_strip(x, y, w, h, slides, k):
        return None, "frame"
    out = {"id": b["id"], "type": "text", "text": text, "font": b["font"], "size": size, "weight": weight,
           "italic": italic, "upper": upper, "al": al, "ls": ls, "lh": lh, "color": color,
           "x": x, "y": y, "w": w, "h": h}
    if k["looks"]:
        # A story's text may have a look (Plain, Box, Neon) and a box color. Only a story keeps them: on a
        # carousel these keys are dropped like any other unknown key, so its records and slides stay as they were.
        look, box = b.get("look"), b.get("boxColor")
        if look is not None:
            if not isinstance(look, str) or look not in LOOKS:
                return None, "style"
            out["look"] = look
        if box is not None:
            if _color(box) is None:
                return None, "style"
            out["boxColor"] = _color(box)
    return out, None


def validate_state(state, on_sheet=None, template=False, kind="carousel"):
    """A design's layout, checked field by field. Returns (the clean layout, None) or (None, a short reason).
    The clean layout holds only the keys this file knows; every number is finite, in range and rounded.
    on_sheet, when given, is the set of photo numbers on the kit's list: a photo must be one of them.
    template: every frame must be empty (a template holds no photo). kind: "carousel" (4:5 slides, 1 to 20) or
    "stories" (9:16 stories, 1 to 40; text may carry a look); anything else is refused."""
    k = KINDS.get(kind) if isinstance(kind, str) else None
    if k is None or not isinstance(state, dict):
        return None, "shape"
    slides = state.get("slides")
    if type(slides) is not int or not k["slides"][0] <= slides <= k["slides"][1]:
        return None, "slides"
    bg = _color(state.get("bg"))
    if bg is None:
        return None, "bg"
    blocks = state.get("blocks")
    if not isinstance(blocks, list):
        return None, "shape"
    if len(blocks) > MAX_BLOCKS:
        return None, "many"
    out, seen, texts, letters = [], set(), 0, 0
    for b in blocks:
        if not isinstance(b, dict):
            return None, "block"
        if type(b.get("id")) is not int or not 1 <= b["id"] <= 1000000 or b["id"] in seen:
            return None, "id"
        seen.add(b["id"])
        kind = b.get("type")
        if kind == "text":
            clean, why = _text_block(b, slides, k)
            if clean is not None:
                texts += 1
                letters += len(clean["text"])
                if texts > MAX_TEXTS:
                    return None, "many"
                if letters > TEXT_TOTAL:
                    return None, "long"
        elif kind is None or kind == "photo":
            clean, why = _photo_block(b, slides, on_sheet, template, k)
        elif kind == "logo":                    # their logo (Nicole's v36, section 10): drawn whole, never a photo frame
            clean, why = _logo_block(b, slides, k)
        else:
            return None, "block"
        if clean is None:
            return None, why
        out.append(clean)
    return {"slides": slides, "bg": bg, "blocks": out}, None


def to_template(state):
    """A layout with its photos taken out, for use with any shoot: every frame is empty and back to the
    middle of its crop, "slot" numbers the frames in reading order (left to right, then top to bottom),
    text boxes are kept as they are, the order (which is the stacking) is kept, ids are 1 to N."""
    frames = [b for b in state["blocks"] if b.get("type") not in NOT_FRAMES]
    slot = {b["id"]: i for i, b in enumerate(sorted(frames, key=lambda b: (b["x"], b["y"])), 1)}
    blocks = []
    for i, b in enumerate(state["blocks"], 1):
        c = dict(b)
        if b.get("type") not in NOT_FRAMES:
            c.update(n=None, ox=0.5, oy=0.5, zoom=1, slot=slot[b["id"]])
        c["id"] = i
        blocks.append(c)
    return {"slides": state["slides"], "bg": state["bg"], "blocks": blocks}


# ---------- the two kinds of design: a carousel's slides, and stories ----------
# The stories designer (?kind=stories, Nicole's v19) is the same page and the same rules in a second shape. Every
# difference between the two is here, in one place; a function that cares takes kind ("carousel" or "stories").
CAROUSEL, STORIES = "carousel", "stories"
KINDS = {
    CAROUSEL: {"kind": CAROUSEL, "w": W, "h": H, "slides": (SLIDES_MIN, SLIDES_MAX), "folder": "Carousel",
               "designs": "designs", "staging": "design-staging", "older": "design-slides-older",
               "templates": TEMPLATES, "templates_lock": "design-templates.lock", "slides_lock": "slides.lock",
               "set_name": SET_NAME, "set_again": SET_AGAIN, "one_name": ONE_NAME, "one_again": ONE_AGAIN, "fallback": "Carousel", "word": "carousel",
               "piece": "design", "rec_set": "carousel_set", "rec_all": "laid_out", "one_design": False,
               "safe": None, "looks": False, "blank_slides": DEFAULT_SLIDES},
    STORIES: {"kind": STORIES, "w": 1080, "h": 1920, "slides": (1, 40), "folder": "Stories",
              "designs": "story-designs", "staging": "story-staging", "older": "story-slides-older",
              "templates": HOME / "story-templates", "templates_lock": "story-templates.lock", "slides_lock": "stories.lock",
              "set_name": STORY_SET_NAME, "set_again": STORY_SET_AGAIN, "one_name": STORY_ONE_NAME, "one_again": STORY_ONE_AGAIN, "fallback": "Stories", "word": "stories",
              "piece": "stories", "rec_set": "stories_set", "rec_all": "stories_laid_out", "one_design": False,
              "safe": STORY_SAFE, "looks": True, "blank_slides": 1},
}


def K(kind):
    """A kind's settings. Anything that is not a kind's name is the carousel (every caller has checked it first)."""
    return KINDS.get(kind) if isinstance(kind, str) and kind in KINDS else KINDS[CAROUSEL]


def kind_ok(v):
    """The kind a page or a command named: "" or None is the carousel; an unknown word is None (refused)."""
    if v in (None, ""):
        return CAROUSEL
    return v if isinstance(v, str) and v in KINDS else None


def story_words(s):
    """A carousel's line in a story's words (decision 20: "story" for her "slide", and the Stories folder)."""
    s = s.replace("+ New design", "+ Add stories").replace("Carousel folder", "Stories folder")
    s = re.sub(r"\bslides\b", "stories", s)
    s = re.sub(r"\bSlides\b", "Stories", s)
    s = re.sub(r"\bslide\b", "story", s)
    s = re.sub(r"\bSlide\b", "Story", s)
    return s


def KW(kind, s, **fill):
    """A line a photographer sees, in the words of the kind they are working on. The line is turned into a story's
    words first and only then filled in, so what goes into it (a shoot's or a set's name, a folder, a drive's own
    words) is never changed: a shoot called "Slide Rock park" keeps its name in a story's line."""
    t = story_words(s) if kind == STORIES else s
    return t.format(**fill) if fill else t


def _layouts(raw, kind="carousel"):
    """Layouts written as (id, name, slides, background, frames, texts) as templates: frames in the order they are
    stacked and filled, no photo in any of them."""
    out = []
    for sid, name, slides, bg, frames, texts in raw:
        blocks = []
        for i, f in enumerate(frames, 1):
            blocks.append(dict(f, id=len(blocks) + 1, n=None, ox=0.5, oy=0.5, zoom=1, slot=i))
        for t in texts:
            blocks.append(dict(t, id=len(blocks) + 1))
        clean, _ = validate_state({"slides": slides, "bg": bg, "blocks": blocks}, template=True, kind=kind)
        if clean is not None:
            out.append({"id": sid, "name": name, "template": clean})
    return out


def _F(x, y, w, h):
    return {"x": x, "y": y, "w": w, "h": h}


def _starters():
    """The starter templates, in the order of Nicole's designer (her v22, Nov 10): her five from her own template
    ideas first (layout only, no words), then the six of the first eleven she kept. Film strip, Side by side, Big and
    small, Title slide and Four-photo grid are no longer offered (hers); a design that was made from one of them is
    a design like any other and holds its own layout, so it opens and saves as it always did."""
    m, F = 70, _F
    half_h = H / 2 - 1.5 * m
    raw = [
        ("tp-postcard", "Postcard collage", 9, "#f6f1e7",
         [F(0, 0, 1080, 1350), F(1534, 176, 562, 594), F(1151, 878, 361, 405), F(2160, 0, 1080, 1350), F(3413, 68, 907, 405),
          F(3316, 878, 551, 472), F(4320, 0, 1080, 1350), F(5400, 351, 432, 418), F(6026, 0, 454, 634), F(5724, 837, 454, 459),
          F(6480, 0, 1080, 1350), F(7787, 432, 626, 675), F(8640, 0, 1080, 1350)], []),
        ("tp-layered", "Layered trio", 3, "#ffffff",
         [F(0, 400, 1560, 950), F(1685, 40, 1385, 970), F(880, 70, 545, 605), F(975, 740, 855, 610)], []),
        ("tp-overlay-frames", "Overlay, column and frames", 5, "#f4f1ec",
         [F(0, 0, 1080, 1350), F(283, 353, 499, 644), F(1080, 0, 1594, 1350), F(2751, 141, 412, 403), F(2751, 589, 412, 403),
          F(3390, 190, 780, 865), F(4470, 190, 780, 865)], []),
        ("tp-seam-editorial", "Across the seam into a collage", 5, "#f2f0ec",
         [F(324, 266, 1511, 772), F(2510, 230, 560, 860), F(3240, 0, 487, 721), F(3780, 62, 425, 608), F(3727, 721, 557, 629),
          F(4454, 190, 786, 954)], []),
        ("tp-gallery", "Gallery walk", 5, "#ffffff",
         [F(295, 354, 507, 701), F(1080, 0, 1080, 1350), F(2160, 0, 1080, 1350), F(3443, 228, 549, 953), F(4059, 228, 549, 953),
          F(4667, 228, 549, 953)], []),
        ("st-story", "Story mix", 7, "#f4efe6",
         [F(0, 0, W, H), F(W, 0, 2 * W, H), F(3 * W + m, m, W - 2 * m, half_h), F(3 * W + m, H / 2 + m / 2, W - 2 * m, half_h),
          F(4 * W + 90, 120, 600, 900), F(4 * W + 750, 560, 660, 660), F(5 * W + 470, 170, 520, 780), F(6 * W, 0, W, H)], []),
        ("st-pano", "Panorama opener", 5, "#ffffff", [F(0, 0, W, H), F(W, 0, 2 * W, H), F(3 * W, 0, W, H), F(4 * W, 0, W, H)], []),
        ("st-stack", "Stacked horizontals", 4, "#ffffff",
         [F(0, 0, W, H), F(W + m, m, W - 2 * m, half_h), F(W + m, H / 2 + m / 2, W - 2 * m, half_h),
          F(2 * W + m, m, W - 2 * m, half_h), F(2 * W + m, H / 2 + m / 2, W - 2 * m, half_h), F(3 * W, 0, W, H)], []),
        ("st-peek", "Seam peek", 5, "#e9e1d6",
         [F(0, 0, W, H), F(W + 90, 200, 640, 960), F(2 * W - 300, 520, 600, 600), F(2 * W + 420, 150, 560, 840),
          F(3 * W, 0, W, H), F(4 * W, 0, W, H)], []),
        ("st-border", "Editorial borders", 5, "#ffffff", [F(k * W + 90, 110, 900, 1130) for k in range(5)], []),
        ("st-wide3", "One wide across three", 3, "#ffffff", [F(0, 0, 3 * W, H)], []),
    ]
    return _layouts(raw)


def _singles():
    """The carousel's single slides (hers, v22): each is one slide, added after the last one by "+ Add slides" (or a
    one-slide design of its own from "+ New design"). Her eight, with her frames and backgrounds."""
    m, g, F = 70, 24, _F

    def grid(cols, rows):
        cw, ch = (W - (cols - 1) * g) / cols, (H - (rows - 1) * g) / rows
        return [F(c * (cw + g), r * (ch + g), cw, ch) for r in range(rows) for c in range(cols)]

    half_h = H / 2 - 1.5 * m
    raw = [
        ("cs-border", "One with a border", 1, "#ffffff", [F(90, 110, 900, 1130)], []),
        ("cs-2t", "Two stacked", 1, "#ffffff", [F(m, m, W - 2 * m, half_h), F(m, H / 2 + m / 2, W - 2 * m, half_h)], []),
        ("cs-three", "Three across", 1, "#ebe9e5", [F(0, 460, 308, 336), F(355, 460, 344, 336), F(742, 460, 338, 336)], []),
        ("cs-4", "Four", 1, "#ffffff", grid(2, 2), []),
        ("cs-9", "Nine", 1, "#ffffff", grid(3, 3), []),
        ("cs-mosaic", "Playful mosaic", 1, "#f2efe8",
         [F(251, 175, 193, 268), F(462, 51, 189, 392), F(668, 88, 172, 172), F(668, 277, 253, 391), F(382, 460, 269, 412),
          F(668, 685, 253, 194), F(617, 897, 304, 287)], []),
        ("cs-mood", "Mood board", 1, "#dcdad5",
         [F(213, 315, 223, 319), F(463, 225, 232, 234), F(453, 472, 287, 310), F(176, 634, 264, 376), F(463, 787, 196, 293),
          F(697, 672, 168, 302)], []),
        ("cs-overlap", "Overlapping collage", 1, "#d6d4cc",
         [F(92, 101, 312, 312), F(433, 101, 309, 312), F(301, 342, 356, 231), F(694, 481, 271, 269), F(226, 575, 674, 450),
          F(756, 993, 258, 256)], []),
    ]
    return _layouts(raw)


STARTERS = _starters()
SINGLES = _singles()


QUEUE_TITLE = "My editing queue"
QUEUE_PLACE = "Your editing queue"              # where the list goes, until the page fills it in (hers)
QUEUE_CLOSING = "If your shoot is on here, your gallery is on its way."
QUEUE_EMPTY = "Nothing in your editing queue right now"
QUEUE_CANT = "I can't reach your editing queue right now."


def _story_text(x, y, w, text=DEFAULT_TEXT, **more):
    """A text box of one of her story templates (her ST): Classic, bold, 72, black on a white box, centered, unless
    told otherwise. Its height is its lines as written; the page sets it right from the real lines when it is added."""
    t = {"type": "text", "text": text, "font": STORY_TEXT["font"], "size": STORY_TEXT["size"], "weight": STORY_TEXT["weight"],
         "italic": False, "upper": False, "al": "center", "ls": 0, "lh": STORY_TEXT["lh"], "color": STORY_TEXT["color"],
         "look": STORY_TEXT["look"], "boxColor": STORY_TEXT["boxColor"], "x": x, "y": y, "w": w}
    t.update(more)
    t["h"] = round((text.count("\n") + 1) * t["size"] * t["lh"])
    return t


def _story_templates():
    """The stories designer's whole sets of stories, added at once like a carousel's starters (Nicole's v36, section 11).
    Hers from v26 (Gallery delivered, now with no words; The full story; Seamless swipe) and four new sets of Dec 1
    (Collage story, Grid to full, Editorial borders, Sneak peek). Which of them the window OFFERS is _story_starters
    (Dec 1: Gallery delivered, Seamless swipe and Grid to full are no longer offered; Editorial borders sits in Start
    with). "My editing queue" is no longer a template at all (hers: "remove my editing queue from the templates"); a set
    made from it, or from any set no longer offered, is a set like any other and keeps its layout. Its fill code
    (queue_names, GET /design-queue, the page's fillQueue) stays, unused."""
    w, h, F = KINDS[STORIES]["w"], KINDS[STORIES]["h"], _F
    cw, ch = (w - 12) / 2, (h - 12) / 2
    four = [F(c * (cw + 12) + 6 * w, r * (ch + 12), cw, ch) for r in range(2) for c in range(2)]

    def grid(k, cols, rows, g=12):
        gw, gh = (w - (cols - 1) * g) / cols, (h - (rows - 1) * g) / rows
        return [F(k * w + c * (gw + g), r * (gh + g), gw, gh) for r in range(rows) for c in range(cols)]

    def moved(k, frames):
        return [F(f["x"] + k * w, f["y"], f["w"], f["h"]) for f in frames]

    raw = [
        ("sg-delivered", "Gallery delivered", 4, "#f6f1e7",
         [F(0, 0, w, h),
          F(w, 0, w, 620), F(w, 650, w, 620), F(w, 1300, w, 620),
          F(2 * w + 90, 260, 900, 1150),
          F(3 * w + 60, 330, 465, 700), F(3 * w + 555, 330, 465, 700)], []),
        ("sg-full", "The full story", 10, "#f6f1e7",
         [F(0, 0, w, h),
          F(w, 0, w, 950), F(w, 970, w, 950),
          F(2 * w + 90, 250, 900, 1300),
          F(3 * w, 0, w, 630), F(3 * w, 645, w, 630), F(3 * w, 1290, w, 630),
          F(4 * w, 0, w, h),
          F(5 * w, 0, w, 1250), F(5 * w + 560, 1060, 440, 560)]
         + four +
         [F(7 * w, 0, w, h),
          F(8 * w, 0, 535, h), F(8 * w + 545, 0, 535, h),
          F(9 * w + 140, 250, 800, 1000)], []),
        ("sg-seamless", "Seamless swipe", 6, "#ffffff",
         [F(0, 0, 3 * w, h),
          F(3 * w + 90, 300, 900, 1200),
          F(4 * w, 0, w, h),
          F(5 * w, 0, w, 950), F(5 * w, 970, w, 950)], []),
        # her four new sets (Dec 1), from her own story layouts; the three collages are STORY_COLLAGES below
        ("sg-collage-set", "Collage story", 5, "#f2efe8",
         [F(0, 0, w, h)] + moved(1, STORY_COLLAGES["sg-mosaic"]) + moved(2, STORY_COLLAGES["sg-mood"]) + moved(3, STORY_COLLAGES["sg-overlap"]) + [F(4 * w, 0, w, h)], []),
        ("sg-grid-full", "Grid to full", 4, "#ffffff",
         grid(0, 3, 3) + grid(1, 2, 2) + grid(2, 1, 2) + [F(3 * w, 0, w, h)], []),
        ("sg-borders", "Editorial borders", 5, "#ffffff",
         [F(k * w + 90, 260, 900, 1400) for k in range(5)], []),
        ("sg-peek", "Sneak peek", 4, "#e9e1d6",
         [F(90, 260, 900, 1400), F(w, 0, w, 630), F(w, 645, w, 630), F(w, 1290, w, 630),
          F(2 * w, 0, w, h), F(3 * w + 60, 330, 465, 700), F(3 * w + 555, 330, 465, 700), F(3 * w + 60, 1060, 960, 560)], []),
    ]
    return _layouts(raw, STORIES)


# her three story collages (v27, Nov 17): the carousel's Playful mosaic, Mood board and Overlapping collage, scaled by
# her onto one story, her numbers exactly; single stories since v36, and the middle of her Collage story set
STORY_COLLAGES = {
    "sg-mosaic": [_F(91, 366, 259, 360), _F(374, 200, 254, 526), _F(650, 250, 231, 231), _F(650, 503, 339, 525), _F(266, 749, 361, 553),
                  _F(650, 1051, 339, 260), _F(582, 1335, 408, 385)],
    "sg-mood": [_F(94, 360, 324, 567), _F(457, 200, 337, 416), _F(442, 639, 417, 551), _F(40, 927, 383, 668), _F(457, 1199, 284, 521),
                _F(796, 995, 244, 537)],
    "sg-overlap": [_F(40, 200, 338, 413), _F(410, 200, 335, 413), _F(267, 519, 386, 306), _F(693, 703, 294, 356), _F(185, 828, 731, 596),
                   _F(760, 1381, 280, 339)],
}
# the sets the Add stories window no longer offers (Nicole, Dec 1: "it doesn't work", "just not a good template"); a set
# made from one of them before is a set like any other and keeps its layout
STORY_SETS_GONE = ("sg-delivered", "sg-seamless", "sg-grid-full")
# the one set the window shows under Start with, beside Blank story and One photo per story (Nicole, Dec 1)
STORY_TOP = ("sg-borders",)


def queue_names():
    """The shoots waiting in the editing queue, in the queue's own order, each as the photographer named it: what
    "My editing queue" is filled from. None when the queue can't be read right now. Reads only; never raises."""
    try:
        import edit_queue
        out = []
        q = edit_queue.load()
        # One odd record (not a record at all, or a date that is not text) is left out or read as undated, so it
        # never blanks the whole list: the sort in edit_queue.waiting would stop on it.
        tidy = []
        for s in (q.get("shoots") if isinstance(q.get("shoots"), list) else []):
            if not isinstance(s, dict):
                continue
            s = dict(s)
            for key in ("due", "added"):
                if key in s and not isinstance(s[key], str):
                    s[key] = ""
            tidy.append(s)
        for s in edit_queue.waiting(dict(q, shoots=tidy)):
            name = clean_name(str(s.get("name") or "")[:NAME_MAX]) if isinstance(s.get("name"), str) else None
            if name:
                out.append(name)
        return out
    except (Exception, SystemExit):  # noqa: BLE001
        return None


def _story_singles():
    """The stories designer's SINGLE STORIES (Nicole's v36, section 11): small cards across the top like the carousel's
    single slides, one story each. One with a border, then her grids (v19), edge to edge, 12 px apart, then her three
    collages (v27). (Nicole, Dec 1: no "One photo" here; One photo per story already does that.)"""
    w, h, g, F = KINDS[STORIES]["w"], KINDS[STORIES]["h"], 12, _F
    raw = [("sg-border1", "One with a border", 1, "#ffffff", [F(90, 260, 900, 1400)], [])]
    for sid, name, cols, rows in (("sg-2", "Two up", 1, 2), ("sg-3", "Three strips", 1, 3),
                                  ("sg-4", "Four", 2, 2), ("sg-6", "Six", 2, 3), ("sg-9", "Nine", 3, 3), ("sg-12", "Twelve", 3, 4)):
        cw, ch = (w - (cols - 1) * g) / cols, (h - (rows - 1) * g) / rows
        raw.append((sid, name, 1, "#ffffff", [F(c * (cw + g), r * (ch + g), cw, ch) for r in range(rows) for c in range(cols)], []))
    raw += [
        ("sg-mosaic", "Playful mosaic", 1, "#f2efe8", list(STORY_COLLAGES["sg-mosaic"]), []),
        ("sg-mood", "Mood board", 1, "#dcdad5", list(STORY_COLLAGES["sg-mood"]), []),
        ("sg-overlap", "Overlapping collage", 1, "#d6d4cc", list(STORY_COLLAGES["sg-overlap"]), []),
    ]
    return _layouts(raw, STORIES)


def _story_starters():
    """The stories designer's starter templates: whole sets only (the single stories are their own row). The sets no
    longer offered (STORY_SETS_GONE) are left out; Editorial borders is among them here and the page draws it under
    Start with (STORY_TOP)."""
    return [t for t in _story_templates() if t["id"] not in STORY_SETS_GONE]


STORY_STARTERS = _story_starters()
KINDS[CAROUSEL]["starters"] = STARTERS
KINDS[STORIES]["starters"] = STORY_STARTERS
KINDS[CAROUSEL]["singles"] = SINGLES
KINDS[STORIES]["singles"] = _story_singles()   # her single stories (v36), like the carousel's single slides
KINDS[STORIES]["top"] = list(STORY_TOP)          # the set shown under Start with
KINDS[CAROUSEL]["top"] = []


# ---------- where a kit's designs are ----------

def designs_dir(kit, kind=CAROUSEL):
    return kit / ".kit" / K(kind)["designs"]


def design_path(kit, did, kind=CAROUSEL):
    return designs_dir(kit, kind) / f"{did}.json"


def prev_path(kit, did, kind=CAROUSEL):
    return designs_dir(kit, kind) / f"{did}.prev.json"


def preview_path(kit, did, kind=CAROUSEL):
    """A design's small picture for the post kit. Its name ends .jpg, so nothing that lists or counts designs
    (every one of them reads names ending .json) ever sees it."""
    return designs_dir(kit, kind) / f"{did}.preview.jpg"


def sets_dir(kit, kind=CAROUSEL):
    return designs_dir(kit, kind) / "sets"


def staging_dir(kit, kind=CAROUSEL):
    return kit / ".kit" / K(kind)["staging"]


def design_lock(kit):
    return kit / ".kit" / "design.lock"


# ---------- a PC only: how long a path may be ----------

def _scratch_of(path):
    """A record's scratch name, as long as arrange.write_whole's gets on a PC (a process's number of up to seven
    digits, a thread's of up to ten)."""
    return path.with_name(f".{path.name}.{'0' * 7}.{'0' * 10}.tmp")


def too_deep(kit, kind=CAROUSEL):
    """A PC with long paths off (Windows' own setting): plain words when this kit sits too deep in folders for the
    designer's own hidden files, else None. The longest of them are a slide waiting under its scratch name, a
    save's record and a day's earlier copy of a design while each is being written. Asked before a design is made
    or changed and before a slide is staged, so nothing is ever left half written. A Mac: None, nothing measured."""
    if not this_computer.WINDOWS:
        return None
    waiting = f"{LONGEST_ID}-{LONGEST_TOKEN}"          # unproven on a real PC
    own = [staging_dir(kit, kind) / waiting / f".part-{'0' * 7}-{'0' * 10}-slide-00.jpg",
           _scratch_of(sets_dir(kit, kind) / f"{waiting}.json"),
           _scratch_of(designs_dir(kit, kind) / "earlier" / f"{LONGEST_ID} 0000-00-00.json")]
    if not any(this_computer.records_path_too_long(f) for f in own):
        return None
    try:
        h = posts.home()
        where = f"your \"{h.name}\" folder" if h else "the folder your posts are kept in"
    except (Exception, SystemExit):  # noqa: BLE001
        where = "the folder your posts are kept in"
    return KW(kind, TOO_DEEP, pc=this_computer.COMPUTER, limit=kit_mod.LONG_WORDS, where=where)


def name_too_long(kit, name, base=None, kind=CAROUSEL, file=None):
    """A PC only: plain words when a slide saved from a design of this name could not be opened in File Explorer
    (its full address in the Carousel folder would pass 260 characters, long paths on or not), else None. base is
    the set's name when it has been chosen already; otherwise it is worked out as a save would (free_base). file:
    one slide's own file name (Save just this slide), measured instead of the set's first. When even the shortest
    name would not fit, the words say it is the folder, not the name. A Mac: None."""
    if not this_computer.WINDOWS:
        return None
    k = K(kind)
    car = kit / k["folder"]                             # unproven on a real PC
    base = base if base is not None else free_base(kit, name, kind)
    if not this_computer.path_too_long(car / (file if file else k["set_name"].format(base=base, i=1))):
        return None
    shortest = this_computer.path_too_long(car / k["set_name"].format(base="C", i=1))
    return KW(kind, LONG_FOLDER if shortest else LONG_NAME, pc=this_computer.COMPUTER, limit=kit_mod.LONG_WORDS)


def cant_save(kit, name, base=None, kind=CAROUSEL, file=None):
    """(why, plain words) when a PC could not take this design's slides at all ("deep": the kit's own hidden
    files; "long": a slide's name in the Carousel folder), else None. A Mac: always None."""
    if not this_computer.WINDOWS:
        return None
    words = too_deep(kit, kind)
    if words:
        return "deep", words
    words = name_too_long(kit, name, base, kind, file)
    return ("long", words) if words else None


def _read_json(path):
    """A record as a dict, or None when it is not there or is not one. A PC only (unproven on a real PC): a record
    that is being saved over at this very instant (this_computer.replace, in another thread or by the commit) can
    refuse to be opened for a moment; it is asked for again a few times, a tenth of a second in all, before it
    counts as not there. A Mac reads once, as before."""
    tries = 5 if this_computer.WINDOWS else 1
    for i in range(tries):
        try:
            d = json.loads(Path(path).read_text(encoding="utf-8"))
            return d if isinstance(d, dict) else None
        except PermissionError:
            if i == tries - 1:
                return None
            time.sleep(0.01 * (i + 1))
        except (OSError, ValueError, RecursionError):
            return None
    return None


def load_design(kit, did, kind=CAROUSEL):
    """One design, or None when it is not there or can't be trusted (its layout is checked on the way in,
    so nothing a hand or another program wrote into the file reaches a page unchecked)."""
    if not isinstance(did, str) or not ID.fullmatch(did):
        return None
    d = _read_json(design_path(kit, did, kind))
    if not d or d.get("id") != did or type(d.get("rev")) is not int or d["rev"] < 0:
        return None
    state, _ = validate_state(d.get("state"), kind=kind)
    name = clean_name(d.get("name"))
    if state is None or name is None:
        return None
    d["state"], d["name"] = state, name
    for k in ("ask", "likes"):          # the note for the assistant; round 26: what they'd change ("likes"). Text only, or none
        if k in d:
            v = clean_ask(d.get(k))
            if v:
                d[k] = v
            else:
                d.pop(k, None)
    return d


def list_designs(kit, kind=CAROUSEL):
    """Every design of this shoot, newest first."""
    out = []
    for f in sorted(kit_mod._listing(designs_dir(kit, kind))):
        if f.endswith(".json") and ID.fullmatch(f[:-5]):
            d = load_design(kit, f[:-5], kind)
            if d:
                out.append(d)
    out.sort(key=lambda d: (float(d.get("t") or 0), d["id"]), reverse=True)
    return out


def count_designs(kit, kind=CAROUSEL):
    return sum(1 for f in kit_mod._listing(designs_dir(kit, kind)) if f.endswith(".json") and ID.fullmatch(f[:-5]))


def untouched(kit, d, kind=CAROUSEL, saved=None):
    """A design the Assistant made by itself on a first visit (or design.py open) that nobody has changed or saved
    slides from since: one photo per slide from the carousel's order, or one empty white story. It is kept on disk
    (the page needs a record to save into), but to the photographer it is not "a saved design" yet: her page saves
    nothing until the first change, so the kit's cards and the shoot menu leave it out, and the stories page shows
    no "Saved" for it. saved: the designs that have a set saved from them, when the caller has them already."""
    if not (isinstance(d, dict) and d.get("made_by") == "assistant" and d.get("rev") == 0 and not d.get("from")):
        return False
    if saved is None:
        saved = _designs_with_sets(kit, kind)
    return d.get("id") not in saved


def _designs_with_sets(kit, kind=CAROUSEL):
    return {j["design"] for j in _journals(kit, kind) if j.get("state") in ("done", "moving")}


def count_worked_on(kit, kind=CAROUSEL):
    """The designs a photographer would call theirs: every design file (as count_designs counts them, so one that
    can't be read still counts) but one the Assistant made that nobody has changed or saved slides from."""
    saved = _designs_with_sets(kit, kind)
    return count_designs(kit, kind) - sum(1 for d in list_designs(kit, kind) if untouched(kit, d, kind, saved))


def _names_for(state, rows):
    """File names for the photos a layout uses, so a re-made numbered list can find the same photos again.
    Kept in the design's record; never sent to a page."""
    name_of = {x["n"]: arrange.photo_key(x) for x in rows}
    used = sorted({b["n"] for b in state["blocks"] if b.get("type") != "text" and b.get("n") is not None})
    return {str(n): name_of[n] for n in used if n in name_of}


def _store(kit, d, old=None, kind=CAROUSEL):
    """Write a design whole (a temp file, then a rename). The version before goes beside it first, and the
    first change of a day also keeps that version under the day's date. With the design lock held."""
    if old is not None:
        arrange.write_whole(prev_path(kit, d["id"], kind), old)
        day = datetime.now().strftime("%Y-%m-%d")
        if str(old.get("updated") or "")[:10] != day:
            # the day goes into a file's name, and "updated" is read from a file a hand could have changed: only
            # its digits and dashes are used (a slash there would make folders, a colon stops a PC)
            was = re.sub(r"[^0-9-]", "", str(old.get("updated") or "")[:10]) or "undated"
            keep = designs_dir(kit, kind) / "earlier" / f"{d['id']} {was}.json"
            if not keep.exists():
                arrange.write_whole(keep, old)
    d["v"] = 1
    d["updated"], d["t"] = now_iso(), round(time.time(), 3)
    arrange.write_whole(design_path(kit, d["id"], kind), d)
    return d


def _sync(kit, d, rows, stamp, kind=CAROUSEL):
    """With the design lock held: bring a design in line with the kit's numbered list. When the list has
    been re-made since the design was saved, every photo is found again by its file name; a photo that is
    no longer in the shoot leaves an empty frame, and the design's "dropped" says how many."""
    if d.get("stamp") == stamp:
        return d
    if not d.get("stamp"):
        d["stamp"] = stamp
        return d
    if not rows:
        # only the standing Single posts kit gets here with no photo on its list (_waits_for_library): a list with
        # nothing on it never empties a design's frames; they are found again by name once photos are listed
        return d
    old = json.loads(json.dumps(d))
    n_of = {}
    for x in rows:
        n_of.setdefault(arrange.photo_key(x), x["n"])
    was = d.get("names") if isinstance(d.get("names"), dict) else {}
    dropped = 0
    for b in d["state"]["blocks"]:
        if b.get("type") == "text" or b.get("n") is None:
            continue
        nm = was.get(str(b["n"]))
        new_n = n_of.get(nm) if nm else None
        if new_n is None:
            b.update(n=None, ox=0.5, oy=0.5, zoom=1)
            dropped += 1
        else:
            b["n"] = new_n
    d["stamp"], d["names"] = stamp, _names_for(d["state"], rows)
    if d["state"] != old["state"]:
        # a frame's photo moved to another number or is gone: a change of the layout, so the counter moves and no open
        # page's save is taken over it
        d["rev"] = int(d["rev"]) + 1
        d["dropped"] = dropped
        d.pop("from", None)             # no open page has seen this layout
    # else: photos joined the list and every one on it kept its number (her v27 + Add photos, A7): not a change of the
    # layout, so the counter stays, an open page's unsaved change is still taken, and the page is not made to take the
    # design afresh (which would clear its Undo and move the tray under their hands); only the stamp is written down
    return _store(kit, d, old, kind)


def seed_state(rec, nums, rows):
    """One photo per slide, filling it, in the carousel's order (or the first few photos when the shoot has
    no carousel order yet), on the kit's slide background."""
    on_sheet = {x["n"] for x in rows}
    nums = [n for n in nums if n in on_sheet][:SLIDES_MAX]
    if not nums and rec.get("singles") is not True:
        # the first few photos of the shoot; never in the standing Single posts kit, whose photos are every OTHER single
        # post's: a single post started with none opens on one white slide (her section 13; the fix round of v36)
        nums = [x["n"] for x in rows[:SEED_MOST]]
    blocks = [{"id": i + 1, "n": n, "x": i * W, "y": 0, "w": W, "h": H, "ox": 0.5, "oy": 0.5, "zoom": 1, "slot": i + 1}
              for i, n in enumerate(nums)]
    return {"slides": max(SLIDES_MIN, min(SLIDES_MAX, len(nums))), "bg": kit_bg(rec), "blocks": blocks}


def next_name(shoot_name, designs, stem=None, kind=CAROUSEL):
    """"<Shoot name> carousel 1", then 2, 3: the first not taken. With stem ("<a design's name> copy"), that
    name, then "<stem> 2". Sets of stories: "<Shoot name> stories", then "<Shoot name> stories 2", 3..."""
    taken = {kit_mod._fold(d["name"]) for d in designs}
    if stem is not None:
        stem = stem[:NAME_MAX - 4].rstrip()
        k, name = 1, stem
        while kit_mod._fold(name) in taken:
            k += 1
            name = f"{stem} {k}"
        return name
    word = K(kind)["word"]
    room = NAME_MAX - len(f" {word} 999")
    base = clean_name(str(shoot_name)[:NAME_MAX]) or "My"
    if len(base) > room:
        # a long shoot name is cut at the end of a word, not in the middle of one (the design's name becomes
        # the slides' file name)
        cut = base[:room + 1].rsplit(" ", 1)[0] if " " in base[:room + 1] else base[:room]
        base = (cut if len(cut) >= room // 2 else base[:room]).rstrip(" ,;:-") or base[:room].rstrip()
    if kind == STORIES:
        name, k = f"{base} {word}", 1
        while kit_mod._fold(name) in taken:
            k += 1
            name = f"{base} {word} {k}"
        return name
    k = 1
    while kit_mod._fold(f"{base} {word} {k}") in taken:
        k += 1
    return f"{base} {word} {k}"


def carousel_order(kit):
    """The carousel's order as it is now (the picker's, which follows the kit's own pick). [] if none."""
    _, p = arrange.sync(kit, "carousel")
    return list(p["now"]["nums"]) if p else []


def blank_story():
    """A shoot's stories before anything is added: one empty white story (hers: white by default)."""
    return {"slides": 1, "bg": "#ffffff", "blocks": []}


def new_design(kit, state=None, name=None, token=None, copy=None, kind=CAROUSEL, first=False):
    """Make a NEW design; it never takes the place of another. Returns (status, answer).
      state  a layout to start from (checked here); left out, it is one photo per slide (stories: one empty story)
      copy   the id of a design of this shoot to make a copy of, as it is stored
      first  only from ensure_design: the shoot's very first carousel design, which is laid out as an example (Nicole,
             Nov 23; design_first.py). Everywhere else a design with no layout sent is one photo per slide, as it was
      token  the name the page gave this press: the same token again gives the same design back, so a press
             whose answer was lost does not leave two
    Stories come in sets (Nicole's v26): each "+ New set of stories" is a design of its own, like a carousel's."""
    rows, stamp = _rows_or_empty(kit)
    if stamp is None:
        return 404, {"ok": False, "words": kit_ready.words(kit)}
    deep = too_deep(kit, kind)              # a PC only: nothing is written into a kit too deep for it
    if deep:
        return 409, {"ok": False, "why": "deep", "words": deep}
    with arrange.locked(design_lock(kit)):
        designs = list_designs(kit, kind)
        if token is not None:
            for d in designs:
                if d.get("made_by") == token:
                    return 200, {"ok": True, "design": _design_for_page(kit, d, kind), "designs": _design_list(kit, designs, d["id"], kind)}
        if len(designs) >= DESIGNS_MAX or count_designs(kit, kind) >= DESIGNS_MAX:
            return 409, {"ok": False, "why": "full", "words": TOO_MANY_DESIGNS}
        rec = kit_mod.load_rec(kit)
        shoot = rec.get("name") or kit.name
        stem, example = None, None
        if copy is not None:
            src = load_design(kit, copy, kind)
            if src is None:
                return 404, {"ok": False, "why": "design", "words": NO_DESIGN}
            src = _sync(kit, src, rows, stamp, kind)
            state, stem = src["state"], f"{src['name']} copy"
        elif state is None:
            if kind == STORIES:
                state = blank_story()
            elif rec.get("vault") is True:
                # the vault (v29): nothing is picked until they ask, so its first carousel design is blank
                state = {"slides": SLIDES_MIN, "bg": kit_bg(rec), "blocks": []}
            else:
                if first and not design_first.plain_for_tests():
                    # the shoot's first design: an example laid out by rule (a mix of layouts, no head cut). Anything
                    # going wrong there is never the photographer's trouble: the plain one-photo-per-slide design is made
                    try:
                        state, example = design_first.first_state(kit, rec, carousel_order(kit), rows, kit_bg(rec))
                        if state is not None and validate_state(state, {x["n"] for x in rows}, kind=kind)[0] is None:
                            state, example = None, None
                    except (Exception, SystemExit) as e:  # noqa: BLE001
                        arrange.log(f"first design: the example couldn't be laid out: {e.__class__.__name__}: {str(e)[:160]}")
                        state, example = None, None
                if state is None:
                    state = seed_state(rec, carousel_order(kit), rows)
        clean, why = validate_state(state, {x["n"] for x in rows}, kind=kind)
        if clean is None:
            return 400, {"ok": False, "why": why, "words": WHY_WORDS.get(why, NOT_UNDERSTOOD)}
        if name is not None:
            name = clean_name(name)
            if name is None:
                return 400, {"ok": False, "why": "name", "words": NAME_BAD}
        else:
            name = next_name(shoot, designs, stem, kind)
        did = new_id("d")
        while design_path(kit, did, kind).exists():
            did = new_id("d")
        d = {"id": did, "name": name, "rev": 0, "stamp": stamp, "names": _names_for(clean, rows), "state": clean,
             "made": now_iso(), "made_by": token or "assistant"}
        if example:
            d["example"] = example      # how the first design was laid out (design_first.py): for the Assistant's own line, never a page's
        _store(kit, d, kind=kind)
        designs = [d] + designs
        return 200, {"ok": True, "design": _design_for_page(kit, d, kind), "designs": _design_list(kit, designs, did, kind)}


def ensure_design(kit, kind=CAROUSEL):
    """The first visit to a shoot with no design makes one: an example laid out by rule from the carousel's order
    (Nicole, Nov 23: design_first.py; stories: one empty white story, and the page opens on Add stories; the vault:
    a blank one). Returns the newest design, or None when the shoot is not ready."""
    with arrange.locked(design_lock(kit)):
        designs = list_designs(kit, kind)
        if designs:
            return designs[0]
        code, out = new_design(kit, kind=kind, first=True)
        return load_design(kit, out["design"]["id"], kind) if code == 200 else None


def save_from_page(body):
    """One save from the designer page: the layout and the name of one design. Returns (status, answer).
    The counter is this file's alone: an accepted change makes it one higher. A page sends "base" (the
    counter it was last told) and "page" (the name it gave itself when it loaded). A change is taken only
    from a page that has seen the stored design: base is the stored counter, or the stored design is that
    same page's own last save from that same base (its answer never arrived). Anything else is told there
    is something newer, and given it. Sending exactly what is stored is always fine and writes nothing."""
    kit = arrange.kit_by_name(body.get("kit"))
    if kit is None:
        return 404, {"ok": False, "words": CANT_FIND}
    kind = kind_ok(body.get("kind"))
    if kind is None:
        return 400, {"ok": False, "why": "kind", "words": NOT_UNDERSTOOD}
    did, page, base = body.get("design"), body.get("page"), body.get("base")
    if not isinstance(did, str) or not ID.fullmatch(did):
        return 400, {"ok": False, "why": "design", "words": NOT_UNDERSTOOD}
    if not isinstance(page, str) or not arrange.PAGE_ID.fullmatch(page) or type(base) is not int or base < 0:
        return 400, {"ok": False, "why": "page", "words": NOT_UNDERSTOOD}
    rows, stamp = _rows_or_empty(kit)
    if stamp is None:
        return 404, {"ok": False, "words": kit_ready.words(kit)}
    deep = too_deep(kit, kind)              # a PC only
    if deep:
        return 409, {"ok": False, "why": "deep", "words": deep}
    with arrange.locked(design_lock(kit)):
        d = load_design(kit, did, kind)
        if d is None:
            return 404, {"ok": False, "why": "design", "words": NO_DESIGN}
        d = _sync(kit, d, rows, stamp, kind)
        if body.get("stamp") != stamp:
            return 409, {"ok": False, "why": "photos", "words": PHOTOS_CHANGED, "design": _design_for_page(kit, d, kind)}
        name = d["name"]
        if "name" in body:
            name = clean_name(body.get("name"))
            if name is None:
                return 400, {"ok": False, "why": "name", "words": NAME_BAD}
        state, why = validate_state(body.get("state"), {x["n"] for x in rows}, kind=kind)
        if state is None:
            return 400, {"ok": False, "why": why, "words": WHY_WORDS.get(why, NOT_UNDERSTOOD)}
        # The note for the assistant rides with the set of stories or the carousel design ("ask"; hers, v26 and
        # v27). It is never part of the layout, so it changes no saved story or slide and no "Already saved".
        ask = d.get("ask") or ""
        if "ask" in body:
            ask = clean_ask(body.get("ask"))
            if ask is None:
                # too long is theirs to put right; anything else (not text at all) was never a note
                return 400, {"ok": False, "why": "ask", "words": ASK_BAD if isinstance(body.get("ask"), str) and _writable(body.get("ask")) else NOT_UNDERSTOOD}
        # round 26: "Do you like the photos and layouts I picked?" rides the same way, as "likes" (with when it changed)
        likes = d.get("likes") or ""
        if "likes" in body:
            likes = clean_ask(body.get("likes"))
            if likes is None:
                return 400, {"ok": False, "why": "ask", "words": ASK_BAD if isinstance(body.get("likes"), str) and _writable(body.get("likes")) else NOT_UNDERSTOOD}
        same = state == d["state"] and name == d["name"] and ask == (d.get("ask") or "") and likes == (d.get("likes") or "")
        src = d.get("from") if isinstance(d.get("from"), dict) else {}
        own = src.get("page") == page and src.get("base") == base
        if not same and base != d["rev"] and not own:
            return 409, {"ok": False, "why": "newer", "words": NEWER, "design": _design_for_page(kit, d, kind)}
        if not same:
            old = json.loads(json.dumps(d))
            d.update(name=name, state=state, rev=d["rev"] + 1, stamp=stamp, names=_names_for(state, rows))
            d["from"] = {"page": page, "base": base}
            d.pop("dropped", None)
            if ask:
                d["ask"] = ask
            else:
                d.pop("ask", None)
            if likes != (old.get("likes") or ""):
                d["likes_t"] = round(time.time(), 3)
            if likes:
                d["likes"] = likes
            else:
                d.pop("likes", None)
            _store(kit, d, old, kind)
        info = set_info(kit, d, kind)
        return 200, {"ok": True, "words": SAVED_WORD, "rev": d["rev"], "updated": d.get("updated"), "t": d.get("t"),
                     "set": info, "unfinished": _unfinished(kit, did, kind), "marks": photo_marks(kit, d["state"], rows)}


# ---------- the small picture of a design, for the post kit (Nicole's v24) ----------
# The designer's page draws the design's first slides small, side by side, and sends the picture here after each
# good save and when a design opens. The post kit's Carousel (or Stories) card shows it while no slides are saved.
# It is one hidden file of the Assistant's own beside the design, written whole and replaced each time. Nothing in
# the Carousel or Stories folder, kit.json, the design or its counter is touched for it.

def preview_shape(slides, kind=CAROUSEL):
    """(width, height) of a design's preview picture: up to 6 slides at 216 by 270 (stories: up to 4 at 162 by
    288), 6 px of white between one and the next."""
    k = K(kind)
    n = max(1, min(int(slides), PREVIEW_MOST[k["kind"]]))
    w, h = round(k["w"] * PREVIEW_SCALE[k["kind"]]), round(k["h"] * PREVIEW_SCALE[k["kind"]])
    return n * w + (n - 1) * PREVIEW_GAP, h


def preview_ok(data, slides, kind=CAROUSEL):
    """Is this the preview of a design of that many slides: a JPEG from its first two bytes to its last two, no
    bigger than PREVIEW_CAP, whose own header says exactly the right shape? (A header check: the picture is not
    decoded. It is only ever served as image/jpeg with nosniff, into an <img>.)"""
    return (isinstance(data, (bytes, bytearray)) and PREVIEW_MIN <= len(data) <= PREVIEW_CAP
            and data[:2] == b"\xff\xd8" and data[-2:] == b"\xff\xd9" and jpeg_size(data) == preview_shape(slides, kind))


def keep_preview(kit, did, rev, data, kind=CAROUSEL):
    """Keep the small picture the page drew of a design. Returns (status, answer). Taken only when the design is
    there, the page drew it from the newest layout (rev is the stored counter), the design has something on it
    (hers: nothing is shown of a blank design; the Assistant's own first design counts once it is opened), and
    the picture is a whole JPEG of exactly the right shape. Written whole under a scratch name, then put in
    place; the same picture again writes nothing. The design, its counter and everything else are only read."""
    if not isinstance(did, str) or not ID.fullmatch(did) or type(rev) is not int or rev < 0:
        return 400, {"ok": False, "why": "preview", "words": NOT_UNDERSTOOD}
    if not isinstance(data, (bytes, bytearray)) or not PREVIEW_MIN <= len(data) <= PREVIEW_CAP:
        return 400, {"ok": False, "why": "picture", "words": NOT_UNDERSTOOD}
    deep = too_deep(kit, kind)              # a PC only (the preview's own name is shorter than the ones measured)
    if deep:
        return 409, {"ok": False, "why": "deep", "words": deep}
    with arrange.locked(design_lock(kit)):
        d = load_design(kit, did, kind)
        if d is None:
            return 404, {"ok": False, "why": "design", "words": NO_DESIGN}
        if rev != d["rev"]:
            return 409, {"ok": False, "why": "changed", "words": NEWER}
        if not d["state"]["blocks"]:
            return 409, {"ok": False, "why": "empty", "words": NOT_UNDERSTOOD}
        if not preview_ok(data, d["state"]["slides"], kind):
            return 400, {"ok": False, "why": "picture", "words": NOT_UNDERSTOOD}
        dst = preview_path(kit, did, kind)
        if kit_mod._has(dst.parent, dst.name):
            try:
                if dst.read_bytes() == bytes(data):
                    return 200, {"ok": True, "same": True}
            except OSError:
                pass
        tmp = dst.with_name(f".{dst.name}.{os.getpid()}.{threading.get_ident()}.tmp")
        try:
            with open(tmp, "wb") as f:
                f.write(data)
                f.flush()
                try:
                    os.fsync(f.fileno())
                except OSError:
                    pass
            this_computer.replace(tmp, dst)     # a Mac: os.replace; a PC waits a moment while a reader has it open
        except BaseException:
            try:
                tmp.unlink()                    # our own scratch copy, never the picture that is there
            except OSError:
                pass
            raise
    return 200, {"ok": True, "same": False}


def preview_shown(d):
    """May this design's picture be shown? Only while the design has something on it. The page sends no picture
    of a blank design, so a design emptied after its picture was kept would otherwise go on showing slides that
    are no longer in it. The picture file is left where it is; a design filled again gets a new one."""
    try:
        return bool(d["state"]["blocks"])
    except (KeyError, TypeError):
        return False


def newest_preview(kit, kind=CAROUSEL):
    """The design the post kit previews, as hers: among the designs that have a preview picture, the one whose
    DESIGN was changed last. {"id", "name", "updated", "v"} or None. "v" is the picture's own time (it goes in the
    picture's address, so a browser never shows an older one). One thing hers lacks: a design that has since been
    emptied is passed over (preview_shown), so its old picture is never shown of a design with nothing on it.
    Reads only; never raises."""
    try:
        folder = designs_dir(kit, kind)
        names = set(kit_mod._listing(folder))
        for d in list_designs(kit, kind):           # newest first
            name = f"{d['id']}.preview.jpg"
            if name not in names or not preview_shown(d):
                continue
            try:
                st = (folder / name).stat()
            except OSError:
                continue
            if not PREVIEW_MIN <= st.st_size <= PREVIEW_CAP:
                continue
            return {"id": d["id"], "name": d["name"], "updated": d.get("updated"), "v": int(st.st_mtime * 1000)}
    except (Exception, SystemExit):  # noqa: BLE001
        pass
    return None


# ---------- templates, brand colors, fonts: shared by every shoot ----------

def _load_template(tid, kind=CAROUSEL):
    d = _read_json(K(kind)["templates"] / f"{tid}.json")
    if not d or d.get("id") != tid:
        return None
    tpl, _ = validate_state(d.get("template"), template=True, kind=kind)
    name = clean_name(d.get("name"))
    if tpl is None or name is None:
        return None
    return {"id": tid, "name": name, "from": clean_name(d.get("from")) or "", "made": str(d.get("made") or "")[:19],
            "made_by": d.get("made_by"), "template": tpl}


def list_templates(kind=CAROUSEL):
    """Their own templates, newest first. A story's templates are kept apart from a carousel's (hers)."""
    out = []
    for f in sorted(kit_mod._listing(K(kind)["templates"])):
        if f.endswith(".json") and ID.fullmatch(f[:-5]):
            t = _load_template(f[:-5], kind)
            if t:
                out.append(t)
    out.sort(key=lambda t: (t["made"], t["id"]), reverse=True)
    return out


def _templates_for_page(ts):
    return [{k: t[k] for k in ("id", "name", "from", "made", "template")} for t in ts]


def save_template(name, state, from_name="", token=None, kind=CAROUSEL):
    """"Save as template": the layout with its photos taken out, kept for every shoot. Returns (status, answer)."""
    name = clean_name(name)
    if name is None:
        return 400, {"ok": False, "why": "name", "words": NAME_BAD}
    clean, why = validate_state(state, kind=kind)
    if clean is None:
        return 400, {"ok": False, "why": why, "words": WHY_WORDS.get(why, NOT_UNDERSTOOD)}
    if not clean["blocks"]:
        return 400, {"ok": False, "why": "empty", "words": TEMPLATE_EMPTY}
    folder = K(kind)["templates"]
    with arrange.locked(HOME / K(kind)["templates_lock"]):
        ts = list_templates(kind)
        if token is not None:
            for t in ts:
                if t.get("made_by") == token:
                    return 200, {"ok": True, "words": KW(kind, TEMPLATE_SAVED, name=t["name"]), "template": _templates_for_page([t])[0],
                                 "templates": _templates_for_page(ts)}
        if len(ts) >= TEMPLATES_MAX:
            return 409, {"ok": False, "why": "full", "words": TOO_MANY_TEMPLATES}
        tid = new_id("t")
        while (folder / f"{tid}.json").exists():
            tid = new_id("t")
        t = {"v": 1, "id": tid, "name": name, "from": clean_name(from_name) or "", "made": now_iso(),
             "made_by": token or "assistant", "template": to_template(clean)}
        arrange.write_whole(folder / f"{tid}.json", t)
        ts = list_templates(kind)
        return 200, {"ok": True, "words": KW(kind, TEMPLATE_SAVED, name=name), "template": _templates_for_page([_load_template(tid, kind)])[0],
                     "templates": _templates_for_page(ts)}


def template_prev_path(tid, kind=CAROUSEL):
    """Where a template as it was before its last rename is kept (never listed as a template: its name is no id)."""
    return K(kind)["templates"] / f"{tid}.prev.json"


def rename_template(tid, name, kind=CAROUSEL):
    """"Rename" on a card under Your templates (hers, v22): the template's name and nothing else. The file as it was
    is kept beside it first (<id>.prev.json), the layout is never touched, and a template can only be named by an
    id this file made. The same name again changes nothing. Returns (status, answer)."""
    if not isinstance(tid, str) or not ID.fullmatch(tid):
        return 400, {"ok": False, "why": "template", "words": NOT_UNDERSTOOD}
    name = clean_name(name)
    if name is None:
        return 400, {"ok": False, "why": "name", "words": NAME_BAD}
    folder = K(kind)["templates"]
    with arrange.locked(HOME / K(kind)["templates_lock"]):
        path = folder / f"{tid}.json"
        if f"{tid}.json" not in kit_mod._listing(folder) or _load_template(tid, kind) is None:
            return 404, {"ok": False, "why": "template", "words": NO_TEMPLATE}
        old = _read_json(path)
        if clean_name(old.get("name")) != name:
            arrange.write_whole(template_prev_path(tid, kind), old)
            new = dict(old)
            new["name"], new["renamed"] = name, now_iso()
            arrange.write_whole(path, new)
        ts = list_templates(kind)
        return 200, {"ok": True, "words": "", "template": _templates_for_page([_load_template(tid, kind)])[0],
                     "templates": _templates_for_page(ts)}


BRAND_OUR_WORDS = {
    # ours (drafts for Nicole): hers read a brand record it could not open as an empty one and saved over it, so every
    # brand color and logo went from the list at the next press; ours stops instead, and says so
    "busy": "I can't open your brand colors and logos right now, so nothing was changed. Try again in a moment.",
}


def _brand_read():
    """(record, why): the brand record and how it was found, so a record that can't be read is never taken for an
    empty one (the fix round of v36, Lane D). why: "" read; "none" no record yet ({}); "busy" there but it could not
    be opened just now (None: the caller writes nothing); "damaged" there and not a record (half written, or not
    JSON): the version before (brand.prev.json) stands in for it, or {} when that can't be read either."""
    if not os.path.lexists(BRAND):
        return {}, "none"
    tries = 5 if this_computer.WINDOWS else 1
    text = None
    for i in range(tries):
        try:
            text = BRAND.read_text(encoding="utf-8")
            break
        except FileNotFoundError:
            return {}, "none"
        except UnicodeDecodeError:
            text = ""                   # bytes that are not words: damaged, not busy
            break
        except OSError:
            if i == tries - 1:
                return None, "busy"
            time.sleep(0.01 * (i + 1))
    try:
        d = json.loads(text)
    except (ValueError, RecursionError):
        d = None
    if isinstance(d, dict):
        return d, ""
    return (_read_json(BRAND.with_name("brand.prev.json")) or {}), "damaged"


def _brand_aside():
    """A damaged brand.json kept beside it under a dated name before anything is written in its place (never over a
    file). False when it could not be kept: then nothing is written."""
    try:
        raw = BRAND.read_bytes()
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S") + f"-{os.getpid()}"
        tmp = BRAND.with_name(f".brand.damaged-{stamp}.tmp")
        tmp.write_bytes(raw)
        for i in range(1, 100):
            if this_computer.rename_new(tmp, BRAND.with_name(f"brand.damaged-{stamp}{'' if i == 1 else f'-{i}'}.json")):
                return True
        tmp.unlink()                    # our own scratch copy
    except OSError:
        pass
    return False


def _brand_busy():
    """Nothing written. No list in the answer: what the page shows stays as it was (a list read now would be empty)."""
    return 503, {"ok": False, "why": "busy", "words": BRAND_OUR_WORDS["busy"]}


def _write_brand(d, why=""):
    """brand.json written whole. The version before is kept beside it (brand.prev.json) only when it read as a
    record: a record that could not be read is never copied over the one version that could bring it back (the fix
    round of v36). A damaged one is kept aside first (brand.damaged-<date>.json), and its brand.prev.json, which
    the new record was made from, is left as it was."""
    if why == "damaged":
        if not _brand_aside():
            return False
    elif why == "kept":
        pass                            # kept aside already (a logo's add); its brand.prev.json is what d was made from
    else:
        before = _read_json(BRAND) if BRAND.is_file() else None
        if isinstance(before, dict):
            try:
                arrange.write_whole(BRAND.with_name("brand.prev.json"), before)
            except (OSError, ValueError):
                pass
    arrange.write_whole(BRAND, d)
    return True


def _brand_now():
    """The brand record as the pages read it: a damaged one shows the version before; one that can't be opened, {}."""
    return _brand_read()[0] or {}


def load_brand():
    """The brand colors, in the order they were saved."""
    d = _brand_now()
    out = []
    for c in d.get("colors") if isinstance(d.get("colors"), list) else []:
        c = _color(c)
        if c and c not in out:
            out.append(c)
    return out[:BRAND_MAX]


def change_brand(add=None, remove=None):
    """Save one brand color, or take one off the list (it is kept in the file under "removed", with the day).
    Returns (status, answer)."""
    color = _color(add if add is not None else remove)
    if color is None or (add is not None and remove is not None):
        return 400, {"ok": False, "why": "color", "words": NOT_UNDERSTOOD}
    with arrange.locked(HOME / "brand.lock"):
        d, why = _brand_read()
        if d is None:
            return _brand_busy()     # can't be opened just now: nothing is written over it
        colors = load_brand()
        removed = [x for x in (d.get("removed") if isinstance(d.get("removed"), list) else []) if isinstance(x, dict)]
        if add is not None and color not in colors:
            if len(colors) >= BRAND_MAX:
                return 409, {"ok": False, "why": "full", "words": BRAND_FULL, "colors": colors}
            colors.append(color)
        elif remove is not None and color in colors:
            colors.remove(color)
            removed = (removed + [{"color": color, "at": now_iso()}])[-200:]
        else:
            return 200, {"ok": True, "colors": colors}
        d.update(v=1, colors=colors, removed=removed, updated=now_iso())
        if not _write_brand(d, why):
            return _brand_busy()
        return 200, {"ok": True, "colors": colors}


# ---------- their logo (Nicole's v36, section 10): kept once, for every shoot, beside the brand colors ----------
# The page turns the file they picked (PNG, JPG, WebP or SVG) into a PNG of at most LOGO_SIDE px on its longest side
# and sends it with its size; the Assistant checks the bytes ARE a PNG of exactly that size, no bigger than LOGO_BYTES,
# before anything is written, names the file itself, never writes over one, and lists it in brand.json under "logos".
# The x on the page takes a logo off the list; the file stays, the entry is kept under "logos_removed", and Put it
# back puts it back. A logo on a slide is a block {"type": "logo", "logo": "<id>", x, y, w, h}: drawn whole inside its
# box, never cropped, see-through parts kept; not a photo frame, so Fill, the pick and a template's frames leave it be.
LOGOS = HOME / "brand-logos"
LOGO_MAX = 6                            # hers: up to 6
LOGO_SIDE = 1600                        # hers: the page's resize, the longest side
LOGO_BYTES = 2 * 1024 * 1024            # ours: 2 MB after the page's resize (hers took up to 8 MB posts)
LOGO_CAP = LOGO_BYTES * 4 // 3 + 4096   # the POST that carries it (the PNG as base64, and the size)
LOGO_MIN = 20                           # the smallest a logo block may be, each way (hers)
LOGO_ID = re.compile(r"lg[0-9a-f]{12}")
LOGO_OUR_WORDS = {
    # ours (drafts for Nicole): hers had one line for every refusal ("That file isn't a picture I can use...")
    "big": "That logo is over 2 MB even made smaller. Try a simpler file, or a PNG of just the logo.",      # the 2 MB cap, said plainly
    "size": "That picture didn't arrive whole. Try adding your logo again.",                                 # the bytes are not the PNG the page said
    "gone": "That logo's file isn't there anymore, so it can't be put back. Add it again with +.",           # Put it back on a logo whose file went (the fix round)
    "disk": "I couldn't save your logo on this computer just now. Check there's room, then try again.",      # the logos folder can't be written (a full or locked disk)
}
LOGO_FULL = "You've saved 6 logos, which is as many as fit. Take one off first."          # hers
LOGO_BAD = "That file isn't a picture I can use. Try a PNG or JPG of your logo."          # hers


def _png_whole(raw):
    """(w, h) when raw is a whole PNG (the signature, an IHDR first, every chunk in place, IEND last), else None."""
    if len(raw) < 33 or raw[:8] != b"\x89PNG\r\n\x1a\n" or raw[12:16] != b"IHDR":
        return None
    w, h = struct.unpack(">II", raw[16:24])
    if not (0 < w <= LOGO_SIDE and 0 < h <= LOGO_SIDE):
        return None
    at, last = 8, b""
    while at + 12 <= len(raw):
        n = struct.unpack(">I", raw[at:at + 4])[0]
        kind, data, crc = raw[at + 4:at + 8], raw[at + 8:at + 8 + n], raw[at + 8 + n:at + 12 + n]
        if len(crc) != 4 or struct.unpack(">I", crc)[0] != (zlib.crc32(kind + data) & 0xffffffff):
            return None                                     # a damaged chunk: not a picture to keep
        last = kind
        at += 12 + n
    return (w, h) if at == len(raw) and last == b"IEND" else None


def load_logos():
    """Their logos, in the order they were saved: [{id, w, h}], only ones whose file is here."""
    d = _brand_now()
    out = []
    for x in d.get("logos") if isinstance(d.get("logos"), list) else []:
        if not (isinstance(x, dict) and isinstance(x.get("id"), str) and LOGO_ID.fullmatch(x["id"])):
            continue
        w, h = x.get("w"), x.get("h")
        if type(w) is int and type(h) is int and w > 0 and h > 0 and (LOGOS / (x["id"] + ".png")).is_file():
            out.append({"id": x["id"], "w": w, "h": h})
    return out[:LOGO_MAX]


def change_logo(add=None, remove=None, back=None, w=None, h=None):
    """Keep a new logo (a PNG as a data address, with the size the page drew it at), take one off the list (the
    file stays; its entry goes under "logos_removed"), or put one back. Returns (status, answer). Nothing is ever
    written over; a name is only ever made here."""
    import base64
    import secrets
    with arrange.locked(HOME / "brand.lock"):
        d, why = _brand_read()
        if d is None:
            return _brand_busy()      # can't be opened just now: nothing is written over it
        logos = [x for x in (d.get("logos") if isinstance(d.get("logos"), list) else []) if isinstance(x, dict)]
        gone = [x for x in (d.get("logos_removed") if isinstance(d.get("logos_removed"), list) else []) if isinstance(x, dict)]
        if add is not None:
            if len(load_logos()) >= LOGO_MAX:
                return 409, {"ok": False, "why": "full", "words": LOGO_FULL, "logos": load_logos()}
            head = "data:image/png;base64,"
            if not isinstance(add, str) or not add.startswith(head):
                return 400, {"ok": False, "why": "bad", "words": LOGO_BAD, "logos": load_logos()}
            if len(add) > LOGO_CAP:
                return 413, {"ok": False, "why": "big", "words": LOGO_OUR_WORDS["big"], "logos": load_logos()}
            try:
                raw = base64.b64decode(add[len(head):], validate=True)
            except (ValueError, TypeError):
                return 400, {"ok": False, "why": "bad", "words": LOGO_BAD, "logos": load_logos()}
            if len(raw) > LOGO_BYTES:
                return 413, {"ok": False, "why": "big", "words": LOGO_OUR_WORDS["big"], "logos": load_logos()}
            size = _png_whole(raw)
            if size is None:
                return 400, {"ok": False, "why": "bad", "words": LOGO_BAD, "logos": load_logos()}
            if type(w) is not int or type(h) is not int or (w, h) != size:
                return 400, {"ok": False, "why": "size", "words": LOGO_OUR_WORDS["size"], "logos": load_logos()}
            if why == "damaged":
                if not _brand_aside():                  # the damaged record kept aside BEFORE a file of ours is made
                    return _brand_busy()
                why = "kept"
            try:
                arrange.make_folder(LOGOS)
            except OSError:
                return 507, {"ok": False, "why": "disk", "words": LOGO_OUR_WORDS["disk"], "logos": load_logos()}
            lid = "lg" + secrets.token_hex(6)
            while (LOGOS / (lid + ".png")).exists() or any(x.get("id") == lid for x in logos + gone):
                lid = "lg" + secrets.token_hex(6)
            tmp = LOGOS / f".{lid}.{os.getpid()}.tmp"
            try:
                tmp.write_bytes(raw)
                this_computer.replace(tmp, LOGOS / (lid + ".png"))
            except BaseException as e:
                try:
                    tmp.unlink()
                except OSError:
                    pass
                if isinstance(e, OSError):
                    # a full or locked disk, or a file where the folder should be: said plainly, nothing listed
                    return 507, {"ok": False, "why": "disk", "words": LOGO_OUR_WORDS["disk"], "logos": load_logos()}
                raise
            logos.append({"id": lid, "w": size[0], "h": size[1], "at": now_iso()})
        elif isinstance(remove, str) and LOGO_ID.fullmatch(remove):
            if not any(x.get("id") == remove for x in logos):
                return 200, {"ok": True, "logos": load_logos()}           # already off the list: nothing to write
            gone = (gone + [dict(x, removed=now_iso()) for x in logos if x.get("id") == remove])[-50:]
            logos = [x for x in logos if x.get("id") != remove]
        elif isinstance(back, str) and LOGO_ID.fullmatch(back):
            again = [x for x in gone if x.get("id") == back][-1:]
            if not again or any(x.get("id") == back for x in logos):
                return 200, {"ok": True, "logos": load_logos()}
            if not (LOGOS / (back + ".png")).is_file():
                # its file went since it was taken off (the fix round of v36): it would go back on the list and never
                # show, with no x to take it off again, so it stays under logos_removed and the page says why
                return 409, {"ok": False, "why": "gone", "words": LOGO_OUR_WORDS["gone"], "logos": load_logos()}
            if len(load_logos()) >= LOGO_MAX:
                return 409, {"ok": False, "why": "full", "words": LOGO_FULL, "logos": load_logos()}
            logos.append({k: v for k, v in again[0].items() if k != "removed"})
            gone = [x for x in gone if x.get("id") != back]
        else:
            return 400, {"ok": False, "why": "logo", "words": NOT_UNDERSTOOD, "logos": load_logos()}
        d.update(v=1, logos=logos, logos_removed=gone, updated=now_iso())
        if not _write_brand(d, why):
            return _brand_busy()
    return 200, {"ok": True, "logos": load_logos()}


def _logo_block(b, slides, k=None):
    """A logo on the strip: its id (the shape of one, never a path; whether the file is here is the page's to
    find out when it draws it, so a design never becomes unreadable because a logo file went), its box."""
    k = k or KINDS[CAROUSEL]
    lid = b.get("logo")
    if not (isinstance(lid, str) and LOGO_ID.fullmatch(lid)):
        return None, "logo"
    x, y = _num(b.get("x"), -XY_MAX, XY_MAX), _num(b.get("y"), -XY_MAX, XY_MAX)
    w, h = _num(b.get("w"), LOGO_MIN, slides * k["w"]), _num(b.get("h"), LOGO_MIN, k["h"])
    if None in (x, y, w, h) or not _on_strip(x, y, w, h, slides, k):
        return None, "frame"
    return {"id": b["id"], "type": "logo", "logo": lid, "x": x, "y": y, "w": w, "h": h}, None


def _get_logo(handler, q):
    """A logo's picture, by its id only."""
    lid = _one(q, "id") or ""
    p = LOGOS / (lid + ".png")
    if not LOGO_ID.fullmatch(lid) or not p.is_file():
        return handler.send_error(404)
    raw = p.read_bytes()
    if _png_whole(raw) is None:
        return handler.send_error(404)
    handler.send_response(200)
    handler.send_header("Content-Type", "image/png")
    handler.send_header("Content-Length", str(len(raw)))
    handler.send_header("Cache-Control", "no-cache")      # asked again each time it is drawn: a file that went is then seen to be gone
    handler.send_header("X-Content-Type-Options", "nosniff")
    handler.end_headers()
    handler.wfile.write(raw)


def load_yours():
    """Fonts they loaded by name, newest first."""
    d = _read_json(FONTS_FILE) or {}
    out = []
    for f in d.get("fonts") if isinstance(d.get("fonts"), list) else []:
        if font_ok(f) and f not in out:
            out.append(f)
    return out[:YOURS_MAX]


def add_font(name):
    """Keep a font they loaded by name under "Yours". Returns (status, answer)."""
    if not font_ok(name):
        return 400, {"ok": False, "why": "font", "words": FONT_BAD}
    curated = {f for _, fs in FONT_GROUPS for f, _ in fs} | {f[0] for f in STORY_FONTS}
    with arrange.locked(HOME / "design-fonts.lock"):
        yours = load_yours()
        if name in curated or name in yours:
            return 200, {"ok": True, "yours": yours}
        if len(yours) >= YOURS_MAX:
            return 409, {"ok": False, "why": "full", "words": YOURS_FULL, "yours": yours}
        yours = [name] + yours
        arrange.write_whole(FONTS_FILE, {"v": 1, "fonts": yours, "updated": now_iso()})
        return 200, {"ok": True, "yours": yours}


# ours (v42): + Add text starts with the look of the text used last (her v42). Hers kept the last look in the
# browser's own storage; ours keeps it on this computer beside "Yours" fonts, one per kind (a carousel's look never
# becomes a story's first text), checked as a text box's look is checked. Only the look: never words or a place.
TEXT_STYLE_KEYS = ("font", "size", "weight", "italic", "upper", "al", "ls", "lh", "color", "look", "boxColor", "w")


def _clean_text_style(style, kind):
    """A look sent by the page, checked by the very rules a text box's look is checked by. The look or None."""
    k = KINDS.get(kind) if isinstance(kind, str) else None
    if k is None or not isinstance(style, dict) or set(style) - set(TEXT_STYLE_KEYS):
        return None
    b = dict(style)
    b.update({"id": 1, "type": "text", "text": "Aa", "x": 0, "y": 0, "h": 100})
    b.setdefault("w", 820)
    clean, why = _text_block(b, 1, k)
    if why:
        return None
    return {key: clean[key] for key in TEXT_STYLE_KEYS if key in clean}


def load_text_style(kind=CAROUSEL):
    d = _read_json(TEXT_STYLE_FILE) or {}
    return _clean_text_style(d.get(kind), kind) if isinstance(d, dict) else None


def save_text_style(kind, style):
    """Keep the look of the text used last for this kind. Returns (status, answer). Unchanged: nothing written."""
    kind = kind_ok(kind)
    clean = _clean_text_style(style, kind) if kind else None
    if clean is None:
        return 400, {"ok": False, "why": "style"}
    with arrange.locked(HOME / "design-fonts.lock"):
        d = _read_json(TEXT_STYLE_FILE)
        d = d if isinstance(d, dict) else {}
        if d.get(kind) == clean:
            return 200, {"ok": True}
        d = {key: v for key, v in d.items() if key in (CAROUSEL, STORIES)}
        d.update({"v": 1, kind: clean, "updated": now_iso()})
        arrange.write_whole(TEXT_STYLE_FILE, d)
    return 200, {"ok": True}


def fonts_for_page(kind=CAROUSEL):
    have = {f[3] for f in OWN_FACES if (FONT_DIR / f"{f[3]}.ttf").is_file()}      # only faces whose file is here
    own = {f[0] for f in OWN_FACES if f[3] in have}
    groups = [{"name": g, "fonts": [{"name": n, "weights": w, "own": n in own} for n, w in fs]} for g, fs in FONT_GROUPS]
    if kind == STORIES:
        # her story fonts first, each with its Instagram style beside it ("Classic · Figtree"); then the rest
        groups = [{"name": STORY_FONT_GROUP, "fonts": [{"name": n, "weights": w, "own": n in own, "nick": nick}
                                                       for n, w, nick in STORY_FONTS]}] + groups
    return {
        "groups": groups,
        "yours": load_yours(),
        "faces": [{"family": fam, "weight": wt, "style": st, "file": key} for fam, wt, st, key in OWN_FACES if key in have],
        "default": STORY_TEXT["font"] if kind == STORIES else DEFAULT_FONT, "fallback": FALLBACK_FONT, "google": GOOGLE_CSS,
        "pattern": "^" + FONT.pattern + "$", "max": FONT_MAX,
        "nicks": {n: nick for n, _, nick in STORY_FONTS} if kind == STORIES else {},
        "last": load_text_style(kind),          # ours (v42): the look of the text used last, or None
    }


# ---------- the sets of slides saved from a design ----------

def _journal_path(kit, did, token, kind=CAROUSEL):
    return sets_dir(kit, kind) / f"{did}-{token}.json"


def _journal_ok(j, kind=CAROUSEL):
    """Is this a record of a save that this file wrote, with names it can act on?"""
    k = K(kind)
    try:
        if not (ID.fullmatch(j["design"]) and TOKEN.fullmatch(j["token"]) and j["state"] in ("moving", "done", "undone")):
            return False
        base, files = j["base"], j["files"]
        if (not isinstance(base, str) or base != safe_base(base, kind) or not isinstance(files, list)
                or not k["slides"][0] <= len(files) <= k["slides"][1]):
            return False
        if j.get("one") is not None:
            # one slide on its own (Save just this slide): the slide's number, which time round, one file under its own name
            one, again = j["one"], j.get("again")
            if (type(one) is not int or not 1 <= one <= k["slides"][1] or type(again) is not int or again < 1 or len(files) != 1
                    or files[0]["staged"] != f"slide-{one:02d}.jpg" or files[0]["final"] != one_name(base, one, again, kind)):
                return False
        else:
            for i, f in enumerate(files, 1):
                if f["staged"] != f"slide-{i:02d}.jpg" or f["final"] != k["set_name"].format(base=base, i=i):
                    return False
        for f in files:
            if not re.fullmatch(r"[0-9a-f]{64}", f["sha256"]):
                return False
        return validate_state(j["layout"], kind=kind)[0] is not None
    except (KeyError, TypeError, AttributeError):
        return False


_checked = {}                           # a save's record -> its size and time when it was last found good


def _journal(kit, did, token, kind=CAROUSEL):
    """One save's record, or None when it is not there or is not one this file wrote. The check of a record
    is remembered for as long as the file is unchanged, so a shoot with many saved sets stays quick to save in."""
    p = _journal_path(kit, did, token, kind)
    try:
        st = p.stat()
    except OSError:
        return None
    sig = (st.st_size, st.st_mtime_ns)
    j = _read_json(p)
    if not j:
        return None
    if _checked.get(str(p)) != sig:
        if not _journal_ok(j, kind):
            return None
        if len(_checked) > 5000:
            _checked.clear()
        _checked[str(p)] = sig
    return j if j.get("design") == did and j.get("token") == token else None


def _journals(kit, kind=CAROUSEL):
    out = []
    for f in sorted(kit_mod._listing(sets_dir(kit, kind))):
        m = re.fullmatch(r"([a-z][a-z0-9]{5,23})-([a-z0-9]{8,24})\.json", f)
        if m:
            j = _journal(kit, m.group(1), m.group(2), kind)
            if j:
                out.append(j)
    return out


def _order(j):
    """Where a save stands among the kit's saves: each is numbered, one higher than the last, when it is
    written down (with the slides lock held), so "the newest" never rests on two clocks reading the same second."""
    return (j.get("n") if type(j.get("n")) is int else 0, str(j.get("finished") or j.get("at") or ""))


def last_done(kit, did, kind=CAROUSEL):
    """The newest whole set saved from this design, or None. A slide saved on its own is not a set."""
    done = [j for j in _journals(kit, kind) if j["design"] == did and j["state"] == "done" and j.get("one") is None]
    return max(done, key=_order) if done else None


def _set_there(kit, j, kind=CAROUSEL):
    """Is every slide of this set in the Carousel folder (a story's: the Stories folder): its name in the folder's
    own listing, and a file of the size written down (so another design's slides under the same names are not
    taken for this one's)?"""
    car = kit / K(kind)["folder"]
    have = kit_mod._names(car)
    for f in j["files"]:
        real = have.get(kit_mod._nf(f["final"]))
        if real is None:
            return False
        try:
            if type(f.get("size")) is int and os.path.getsize(car / real) != f["size"]:
                return False
        except OSError:
            return False
    return True


# ---------- ours (kit points): a post kit that POINTS at its photos where they are (kit_points.py) ----------
# The designers draw on the kit's own small copies, so everything but Save slides / Save stories goes on as ever with a
# drive unplugged. Three things are asked of the kit's record instead of the disk:
#   * a photo's mark: from the record, never from the file. A drive that is out, a file found again in another folder or
#     a time that shifted is the same photo; only Use the new versions (the record's own word) makes it another edit, so
#     "exported again" is never said because a drive is out.
#   * the gate before slides are drawn (_post_need): the page sends the copies it is about to draw from, and one whose
#     copy of that size is already kept doesn't need its file.
#   * the gate before slides go into the folder (_points_stop): by then they are drawn, so a drive pulled meanwhile
#     stops nothing; a photo saved again and not looked at yet does.

def _points(kit):
    """kit_points for a kit that points, else None: every new branch here sits behind this."""
    try:
        if not kit_mod.is_pointing(kit):
            return None
    except (OSError, ValueError, AttributeError, TypeError):
        return None
    import kit_points
    return kit_points


def _points_marks(kp, kit, rows):
    """{number: mark} for the photos the record knows. One it can't name is left out, never guessed."""
    pts, out = kp.load(kit), {}
    for x in rows:
        pt = pts.get(x.get("kp"))
        if pt is None:
            continue
        was = [v for v in (pt.get("versions") or []) if isinstance(v, dict)]
        of = f"{pt['id']}|{was[-1].get('until') or len(was) if was else ''}"
        out[x["n"]] = hashlib.sha1(of.encode("utf-8")).hexdigest()[:8]
    return out


def _on_slides(state):
    return sorted({b["n"] for b in state["blocks"] if b.get("type") != "text" and type(b.get("n")) is int})


def _points_gate(kit, need):
    """The gate for what slides are about to be drawn from. need: {photo number: [the copies' sizes]}. kit_points.check's
    answer: ok when every file can be read now, or the very copies that are needed are already kept."""
    kp = _points(kit)
    if kp is None or not need:
        return {"ok": True, "words": "", "find": False, "accept": False, "state": "ok"}
    got = None
    for i in range(max(len(v) for v in need.values())):     # one photo may be drawn large on one slide and small on another
        sizes = {n: sorted(v, reverse=True)[min(i, len(v) - 1)] for n, v in need.items()}
        got = kp.check(kit, numbers=sorted(need), vnames=[], sizes=sizes)
        if not got["ok"]:
            return got
    return got


def _points_stop(kit, state):
    """The gate before a set that is already drawn goes into the folder: the plain words, or "". A photo whose small
    copy is kept is never in the way because its drive is out; one that was saved again (the slides are of the version
    before), or a record that can't be read, is."""
    kp = _points(kit)
    nums = _on_slides(state) if kp is not None else []
    if not nums:
        return ""
    got = kp.check(kit, numbers=nums, vnames=[], sizes=arrange.SIZES["s"])
    return "" if got["ok"] else got["words"]


def photo_marks(kit, state, rows=None, rec=None):
    """{a photo's number, as text: the mark of that photo as it is on the drive now}, for the photos a layout
    uses. The mark is the one the page is given with each photo (arrange.state_for_page's "v"): it changes
    when the photo is exported again under the same name. It is how a save knows which edit of a photo its
    slides were drawn from."""
    used = sorted({b["n"] for b in state["blocks"] if b.get("type") != "text" and b.get("n") is not None})
    if not used:
        return {}
    rows = rows if rows is not None else arrange.sheet_rows(kit)
    rec = rec if rec is not None else kit_mod.load_rec(kit)
    kp = _points(kit)
    if kp is not None:                  # ours (kit points): the record's word, whatever the drive does
        marks = _points_marks(kp, kit, rows)
        return {str(n): marks[n] for n in used if n in marks}
    by = {x["n"]: x for x in rows}
    listings, out = {}, {}
    for n in used:
        row, mark = by.get(n), ""
        if row is not None:
            try:
                mark = arrange.photo_mark(kit, row, arrange.photo_path(kit, rec, row), listings)
            except OSError:
                mark = arrange.photo_mark(kit, row, None, listings)
        out[str(n)] = mark          # the same mark the page is given (arrange.page_photos), as it always was
    return out


def drawn_ok(v):
    """What a page says a set of slides was drawn from, checked: {"photos": {number: mark}, "fell": [fonts that
    could not be loaded, so their words were drawn in Georgia]}. None when it is not that."""
    if not isinstance(v, dict):
        return None
    photos, fell = v.get("photos"), v.get("fell", [])
    if not isinstance(photos, dict) or len(photos) > MAX_BLOCKS or not isinstance(fell, list) or len(fell) > MAX_TEXTS:
        return None
    for k, m in photos.items():
        if not (isinstance(k, str) and re.fullmatch(r"[0-9]{1,6}", k) and isinstance(m, str) and re.fullmatch(r"[0-9a-f]{0,8}", m)):
            return None
    if not all(font_ok(f) for f in fell):
        return None
    return {"photos": {k: photos[k] for k in sorted(photos)}, "fell": sorted(set(fell))}


def _fell(j):
    d = j.get("drawn") if isinstance(j.get("drawn"), dict) else {}
    return sorted(f for f in (d.get("fell") or []) if font_ok(f))


def _same_as(kit, d, j, drawn=None, kind=CAROUSEL):
    """Would saving this design now make the very slides of set j again? Only when the layout is the one that
    made them, the design still has the name they were saved under, every photo on them is the same edit of
    that photo (a photo exported again since is a change), the same fonts were missing then as now (when the
    page says which are, in drawn), and every one of the set's files is still in the Carousel folder."""
    if j["layout"] != d["state"]:
        return False
    if kit_mod._fold(safe_base(d["name"], kind)) != kit_mod._fold(safe_base(j.get("name") or "", kind)):
        return False
    was = j.get("drawn") if isinstance(j.get("drawn"), dict) else None
    if was is None or was.get("photos") != photo_marks(kit, d["state"]):
        return False
    if drawn is not None and sorted(drawn.get("fell") or []) != _fell(j):
        return False
    return _set_there(kit, j, kind)


def set_info(kit, d, kind=CAROUSEL):
    """What the page needs to know about the last set saved from a design: its name, how many slides, when,
    "same" (pressing Save slides would make nothing new: see _same_as) and "fell" (the fonts that could not
    be loaded when it was saved; the page knows which can't be loaded now, and a difference is a change)."""
    j = last_done(kit, d["id"], kind)
    if not j:
        return None
    same = _same_as(kit, d, j, kind=kind)
    return {"base": j["base"], "count": len(j["files"]), "at": j.get("finished") or j.get("at"), "same": same,
            "fell": _fell(j), "words": KW(kind, ALREADY, base=j["base"]) if same else ""}


def _unfinished(kit, did, kind=CAROUSEL):
    """Is a save of this design written down and not finished (it was cut off part way)?"""
    return any(j["design"] == did and j["state"] == "moving" for j in _journals(kit, kind))


def jpeg_size(data):
    """(width, height) from a JPEG's own header, or None."""
    if data[:2] != b"\xff\xd8":
        return None
    i = 2
    while i + 4 <= len(data):
        if data[i] != 0xFF:
            i += 1
            continue
        m = data[i + 1]
        if m == 0xFF:
            i += 1
            continue
        if m in (0xD8, 0x01) or 0xD0 <= m <= 0xD7:
            i += 2
            continue
        n = struct.unpack(">H", data[i + 2:i + 4])[0]
        if m in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            if i + 9 > len(data):
                return None
            h, w = struct.unpack(">HH", data[i + 5:i + 9])
            return w, h
        if m == 0xDA or n < 2:
            return None
        i += 2 + n
    return None


def slide_ok(data, kind=CAROUSEL):
    """Is this one finished slide: a whole JPEG whose own header says 1080 by 1350 (a story: 1080 by 1920)?"""
    k = K(kind)
    return (SLIDE_MIN <= len(data) <= SLIDE_CAP and data[:2] == b"\xff\xd8" and data[-2:] == b"\xff\xd9"
            and jpeg_size(data) == (k["w"], k["h"]))


def stage_slide(kit, did, token, i, of, data, kind=CAROUSEL):
    """One finished slide from the page, into the kit's hidden staging folder and nowhere else. Returns
    (status, answer). The same slide sent again (its answer was lost) is fine; a different picture for a
    slide that has already arrived is refused, and the page starts a new set."""
    if not slide_ok(data, kind):
        return 400, {"ok": False, "why": "slide", "words": NOT_UNDERSTOOD}
    d = load_design(kit, did, kind)
    if d is None:
        return 404, {"ok": False, "why": "design", "words": NO_DESIGN}
    if of != d["state"]["slides"]:
        return 409, {"ok": False, "why": "changed", "words": KW(kind, CHANGED)}
    cant = cant_save(kit, d["name"], kind=kind)     # a PC only: a slide that could never be opened is not taken in at all
    if cant:
        return 409, {"ok": False, "why": cant[0], "words": cant[1]}
    root = staging_dir(kit, kind)
    folder = root / f"{did}-{token}"
    if not kit_mod._has(root, folder.name) and len(waiting_sets(kit, kind)) >= STAGING_MOST:
        tidy(kit, STAGING_PRESSED, wait=2.0, kind=kind)     # unfinished saves nobody came back to are cleared first
        if len(waiting_sets(kit, kind)) >= STAGING_MOST:
            return 503, {"ok": False, "why": "waiting", "words": SLIDES_WAITING}
    j = _journal(kit, did, token, kind)
    if j and j["state"] in ("moving", "done"):
        return 409, {"ok": False, "why": "again", "words": KW(kind, SLIDE_AGAIN)}     # this set is already on its way in
    arrange.make_folder(folder)
    dst = folder / f"slide-{i:02d}.jpg"
    sha = hashlib.sha256(data).hexdigest()
    if not kit_mod._has(folder, dst.name):
        tmp = folder / f".part-{os.getpid()}-{threading.get_ident()}-{dst.name}"
        with open(tmp, "wb") as f:
            f.write(data)
            f.flush()
            try:
                os.fsync(f.fileno())
            except OSError:
                pass
        if not kit_mod.place(tmp, dst):
            try:
                tmp.unlink()            # our own scratch file; the slide that is there stays
            except OSError:
                pass
    if kit_mod._sha(dst) != sha:
        return 409, {"ok": False, "why": "again", "words": KW(kind, SLIDE_AGAIN)}
    have = sum(1 for n in kit_mod._listing(folder) if STAGED.fullmatch(n))
    return 200, {"ok": True, "i": i, "of": of, "have": have}


def staged_ok(kit, did, token, count, kind=CAROUSEL):
    """Does staging hold exactly slide-01 to slide-<count> for this set, each a whole slide?"""
    folder = staging_dir(kit, kind) / f"{did}-{token}"
    have = sorted(n for n in kit_mod._listing(folder) if STAGED.fullmatch(n))
    if have != [f"slide-{i:02d}.jpg" for i in range(1, count + 1)]:
        return False
    for n in have:
        try:
            if not slide_ok((folder / n).read_bytes(), kind):
                return False
        except OSError:
            return False
    return True


def free_base(kit, name, kind=CAROUSEL):
    """The set's name: the design's name made safe for a file, or that name with (2), (3)... after it. The first
    for which the Carousel folder's own listing holds no file that starts "<name> - slide ", compared the way
    a drive that ignores capitals and keeps accents its own way would compare them. (A story's: the Stories
    folder, and "<name> - ".)"""
    kk = K(kind)
    base0 = safe_base(name, kind)
    taken = [kit_mod._fold(n) for n in kit_mod._listing(kit / kk["folder"])]
    k = 1
    while True:
        base = base0 if k == 1 else kk["set_again"].format(base=base0, k=k)
        prefix = kit_mod._fold(kk["set_name"].split("{i")[0].format(base=base))
        if not any(t.startswith(prefix) for t in taken):
            return base
        k += 1


def one_name(base, i, k, kind=CAROUSEL):
    """A slide saved on its own: "<base> - slide 03 updated.jpg", and "updated 2", "updated 3"... for the kth time."""
    kk = K(kind)
    return kk["one_name"].format(base=base, i=i) if k == 1 else kk["one_again"].format(base=base, i=i, k=k)


def free_one(kit, base, i, kind=CAROUSEL):
    """(the file name, which time round) for slide i saved on its own beside the set named base: the first of
    "... updated", "... updated 2", ... that the folder's own listing has no file for, compared as free_base compares."""
    taken = {kit_mod._fold(n) for n in kit_mod._listing(kit / K(kind)["folder"])}
    k = 1
    while True:
        name = one_name(base, i, k, kind)
        if kit_mod._fold(name) not in taken:
            return name, k
        k += 1


SET_FOLDER = re.compile(r"([a-z][a-z0-9]{5,23})-([a-z0-9]{8,24})")


def waiting_sets(kit, kind=CAROUSEL):
    """The sets of slides waiting in the kit's hidden staging folder: only folders this file names."""
    root = staging_dir(kit, kind)
    return sorted(n for n in kit_mod._listing(root) if SET_FOLDER.fullmatch(n) and (root / n).is_dir() and not (root / n).is_symlink())


def kept_dir(kit, j, kind=CAROUSEL):
    """Where slides that had been in the Carousel folder, and were put back because their set could not be
    finished, are set aside for good: a folder named for when that happened and the name the set had."""
    last = ([x for x in (j.get("undone") or []) if isinstance(x, dict)] or [{}])[-1]
    when = re.sub(r"[^0-9T-]", "", str(last.get("at") or j.get("finished") or ""))[:17] or "undated"
    return kit / ".kit" / K(kind)["older"] / f"{when} {safe_base(last.get('base') or j['base'], kind)}"


def _sweep_staging(kit, keep=STAGING_KEEP, kind=CAROUSEL):
    """With the slides lock held: slides that arrived for a set that never finished arriving, and were never
    put into the Carousel folder, are the Assistant's own scratch. A day after the last one arrived they are
    cleared, so abandoned saves do not eat the drive. Only folders this file names, only files named like a
    staged slide or a scratch file, never a set that is written down as on its way in. A slide that HAD been
    in the Carousel folder (its set could not be finished, and it was put back) is never cleared: it is set
    aside in the kit's hidden design-slides-older folder, under the name it had. Returns how many sets went."""
    root = staging_dir(kit, kind)
    went = 0
    for name in waiting_sets(kit, kind):
        m = SET_FOLDER.fullmatch(name)
        folder = root / name
        j = _journal(kit, m.group(1), m.group(2), kind)
        if j and j["state"] == "moving":
            continue
        try:
            old = time.time() - folder.stat().st_mtime > keep
        except OSError:
            continue
        if not old and not (j and j["state"] == "done"):
            continue
        back = set(j.get("back") or []) if j and j["state"] == "undone" else set()
        final_of = {f["staged"]: f["final"] for f in j["files"]} if j else {}
        for f in sorted(kit_mod._listing(folder)):
            p = folder / f
            if not ((STAGED.fullmatch(f) or f.startswith(".part-")) and p.is_file() and not p.is_symlink()):
                continue
            try:
                if f in back and f in final_of:
                    dst = kept_dir(kit, j, kind)
                    arrange.make_folder(dst)
                    kit_mod._move_one(p, dst / final_of[f])     # never over another file; if it can't go, it stays here
                else:
                    p.unlink()
            except OSError:
                pass
        try:
            os.rmdir(folder)
            went += 1
        except OSError:
            pass
    return went


def tidy(kit, keep=STAGING_KEEP, wait=0.0, kind=CAROUSEL):
    """Clear the waiting slides of saves that were never finished (see _sweep_staging), if nothing else is
    changing this kit's slides right now. Returns how many sets were cleared, or None when it could not look."""
    if not waiting_sets(kit, kind):
        return 0
    try:
        lock_file = kit / ".kit" / K(kind)["slides_lock"]   # kit.py's own lock (stories: the designer's own); staging is beside it
        with kit_mod._held(lock_file, wait) as mine:
            return _sweep_staging(kit, keep, kind) if mine else None
    except (OSError, arrange.Busy):
        return None


def _saved_words(j, kind=CAROUSEL):
    """"Saved N slides ...": N is how many of the set are in the folder under their names (a slide the
    photographer has since renamed, moved or changed is theirs, and is not counted)."""
    n = len(j["files"]) - len(j.get("theirs") or [])
    return KW(kind, SAVED_ONE if n == 1 else SAVED_SET, n=n, base=j["base"])


def _result(state, j=None, why="", words="", **more):
    out = {"state": state, "base": j["base"] if j else "", "count": len(j["files"]) if j else 0, "why": why, "words": words}
    out.update(more)
    return out


def _undo(kit, j, why, blocked="", kind=CAROUSEL):
    """A set that cannot be finished under its name (a file turned up in the Carousel folder under a name
    one of its slides needs, or a staged slide is gone or is not the one written down) is put back: every
    slide of it already in the Carousel folder goes back to staging, known by its hash. Nothing is deleted,
    nothing is written over, and the record ends as "undone". The next try picks a name afresh. This is only
    ever done to a set that was still PART WAY in (see _finish): the slides it takes back are written down
    ("back"), and the day-old clearing of staging sets those aside instead of clearing them."""
    car = kit / K(kind)["folder"]
    stag = staging_dir(kit, kind) / f"{j['design']}-{j['token']}"
    arrange.make_folder(stag)
    back = set(j.get("back") or [])
    for f in j["files"]:
        if kit_mod._has(car, f["final"]) and not kit_mod._has(stag, f["staged"]) and kit_mod._sha(car / f["final"]) == f["sha256"]:
            back.add(f["staged"])       # written down in the record below: this slide has been in the Carousel folder
            j["back"] = sorted(back)
            arrange.write_whole(_journal_path(kit, j["design"], j["token"], kind), j)
            kit_mod._move_one(car / f["final"], stag / f["staged"])
    undone = list(j.get("undone") or []) + [{"base": j["base"], "why": why, "blocked_by": blocked, "at": now_iso()}]
    j.update(state="undone", undone=undone[-10:], finished=now_iso(), back=sorted(back))
    arrange.write_whole(_journal_path(kit, j["design"], j["token"], kind), j)
    arrange.log(f"design set {j['base']!r} for {kit.name} was put back ({why})")
    return _result("problem", j, why=why, words=KW(kind, IN_THE_WAY if why == "clash" else NOT_FINISHED))


def _finish(kit, j, kind=CAROUSEL):
    """Carry out (or finish) the save written down in a record: every staged slide to its name in the
    Carousel folder, never over another file, each checked by its hash; then the kit's record, the kit page,
    the posting queue's picture and the line for Claude. Safe to run any number of times. Trouble with the
    drive itself is raised (OSError) and leaves the record saying "moving", for the next run."""
    if j.get("one") is not None:
        return _finish_one(kit, j, kind)
    kk = K(kind)
    car = kit / kk["folder"]
    stag = staging_dir(kit, kind) / f"{j['design']}-{j['token']}"
    car.mkdir(exist_ok=True)
    seen = {}

    def placed_before(k):
        """Had slide k already been put in the Carousel folder by an earlier run of this same save? Slides go
        in in order and leave staging only by going in, so: its staged copy is not in staging, and either a
        later slide of the set is in the Carousel folder, or no slide of the set is left in staging at all and
        at least one is in the folder. Then whatever has happened to slide k since is the photographer's own
        doing in their own folder (renamed, moved, edited), and no other slide is moved because of it."""
        if "left" not in seen:
            seen["left"] = {kit_mod._nf(n) for n in kit_mod._listing(stag)}
            names = kit_mod._names(car)
            seen["there"] = set()
            for i, x in enumerate(j["files"], 1):
                real = names.get(kit_mod._nf(x["final"]))
                try:
                    if real is not None and kit_mod._sha(car / real) == x["sha256"]:
                        seen["there"].add(i)
                except OSError:
                    pass
        left = {x["staged"] for x in j["files"]} & seen["left"]
        if j["files"][k - 1]["staged"] in left:
            return False
        return any(i > k for i in seen["there"]) or (not left and bool(seen["there"]))

    theirs = list(j.get("theirs") or [])         # slides the photographer has since renamed, moved or changed
    for k, f in enumerate(j["files"], 1):
        got = kit_mod._move_one(stag / f["staged"], car / f["final"])
        if got == "there" and kit_mod._sha(car / f["final"]) != f["sha256"]:
            got = "different"           # a file has that name, and it is not the slide this save made
        elif got == "moved" and kit_mod._sha(car / f["final"]) != f["sha256"]:
            got = "clash"
        if got in ("gone", "different") and placed_before(k):
            if f["final"] not in theirs:
                theirs.append(f["final"])
            got = "theirs"
        if got in ("clash", "different"):
            return _undo(kit, j, "clash", f["final"], kind)
        if got == "gone":
            return _undo(kit, j, "redo", kind=kind)
        _test_stop(f"after-{k}")
    if theirs:
        j["theirs"] = theirs
    files = [f["final"] for f in j["files"]]
    entry = {"kind": "laid-out", "base": j["base"], "files": files, "saved": j["at"], "design": j["design"],
             "token": j["token"], "name": j.get("name") or j["base"]}

    all_key, set_key = kk["rec_all"], kk["rec_set"]      # "laid_out" and "carousel_set"; a story's: "stories_..."

    def note(rec):
        sets = [x for x in (rec.get(all_key) or []) if isinstance(x, dict)]
        if not any(x.get("design") == j["design"] and x.get("token") == j["token"] for x in sets):
            sets.append({k: entry[k] for k in ("base", "files", "saved", "design", "token")})
        rec[all_key] = sets
        rec[set_key] = entry

    rec = kit_mod.load_rec(kit)
    if rec.get(set_key) != entry or not any(isinstance(x, dict) and x.get("token") == j["token"] and x.get("design") == j["design"]
                                            for x in rec.get(all_key) or []):
        kit_mod.update_rec(kit, note)
    _test_stop("after-record")
    j.update(state="done", finished=j.get("finished") if j.get("state") == "done" else now_iso())
    arrange.write_whole(_journal_path(kit, j["design"], j["token"], kind), j)
    _test_stop("after-done")
    for nicety in (kit_mod.write_page, kit_mod._refresh_posting):
        try:
            nicety(kit)                 # the kit is already right; any trouble here is left for the next time
        except (Exception, SystemExit) as e:  # noqa: BLE001
            arrange.log(f"design set for {kit.name}: {nicety.__name__} failed: {e.__class__.__name__}: {str(e)[:160]}")
    try:
        arrange.add_waiting(kit.name, kit_mod.load_rec(kit).get("name") or kit.name, kk["piece"], len(files), base=j["base"])
    except (arrange.Busy, OSError) as e:
        arrange.log(f"design set for {kit.name}: the line for Claude could not be written ({e.__class__.__name__})")
    try:
        os.rmdir(stag)                  # our own staging folder, empty now (left alone if anything is still in it)
    except OSError:
        pass
    arrange.log(f"design set {j['base']!r} for {kit.name}: {len(files) - len(theirs)} slides are in the {kk['folder']} folder"
                + (f" ({len(theirs)} more were renamed, moved or changed by hand since they were put there; left as they are)" if theirs else ""))
    return _result("done", j, words=_saved_words(j, kind))


def _finish_one(kit, j, kind=CAROUSEL):
    """Carry out (or finish) a single slide's save (Save just this slide, hers, v27): the one staged slide to its own
    name in the Carousel folder, never over another file, checked by its hash. Nothing else: not the kit's record
    (which set the kit page shows is unchanged), not the posting queue's picture, no line for Claude (hers tells
    nobody; the page says it). Safe to run any number of times; a cut-off save is finished by the next commit."""
    kk = K(kind)
    car = kit / kk["folder"]
    stag = staging_dir(kit, kind) / f"{j['design']}-{j['token']}"
    car.mkdir(exist_ok=True)
    f = j["files"][0]
    got = kit_mod._move_one(stag / f["staged"], car / f["final"])
    if got in ("moved", "there"):
        try:
            if kit_mod._sha(car / f["final"]) != f["sha256"]:
                got = "clash"           # a file has that name, and it is not the slide this save made
        except OSError:
            got = "gone"
    if got == "clash":
        res = _undo(kit, j, "clash", f["final"], kind)
    elif got == "gone":
        res = _undo(kit, j, "redo", kind=kind)
    else:
        j.update(state="done", finished=j.get("finished") if j.get("state") == "done" else now_iso())
        arrange.write_whole(_journal_path(kit, j["design"], j["token"], kind), j)
        _test_stop("after-done")
        try:
            os.rmdir(stag)              # our own staging folder, empty now (left alone if anything is still in it)
        except OSError:
            pass
        arrange.log(f"design slide {j['one']} of {j['base']!r} for {kit.name} is in the {kk['folder']} folder as {f['final']!r} (on its own)")
        return _result("done", j, words=_one_words(kit, j, kind), file=f["final"], slide=j["one"])
    res["words"] = KW(kind, ONE_WHY[res["why"]])
    res.update(slide=j["one"])
    return res


def _one_words(kit, j, kind=CAROUSEL):
    """Her saved line for a single slide: the slide's number, its file name, the shoot's short name and the folder."""
    return KW(kind, SAVED_SINGLE, i=j["one"], file=j["files"][0]["final"], shoot=kit_mod.short_name(kit.name), folder=K(kind)["folder"])


def _is_shown(kit, j, rec=None, kind=CAROUSEL):
    """Is this saved set the one the kit page and the posting queue show as the carousel now (a story's: as the
    stories)? Reads only."""
    rec = rec if rec is not None else kit_mod.load_rec(kit)
    key = K(kind)["rec_set"]
    cs = rec.get(key) if isinstance(rec.get(key), dict) else {}
    shown = kit_mod.stories_shown(kit, rec) if kind == STORIES else kit_mod.carousel_shown(kit, rec)
    return shown["kind"] == "laid-out" and cs.get("design") == j["design"] and cs.get("token") == j["token"]


def _show_again(kit, j, kind=CAROUSEL):
    """Save slides was pressed on a design whose slides are already saved, and the kit is showing other
    slides as its carousel (a new order from the picker put the plain ones back, another design was saved
    since, or a Canva carousel was fetched): this set is the one shown again. No file is made, moved or
    changed; only the kit's record says which set is shown, and the kit page and the posting queue's picture
    follow. Run by the commit command (a process of its own), with the slides lock held."""
    files = [f["final"] for f in j["files"]]
    entry = {"kind": "laid-out", "base": j["base"], "files": files, "saved": j["at"], "design": j["design"],
             "token": j["token"], "name": j.get("name") or j["base"]}
    if _is_shown(kit, j, kind=kind):
        return False                    # it is the set shown already: nothing is written

    def note(r):
        r[K(kind)["rec_set"]] = dict(entry, shown=now_iso())

    kit_mod.update_rec(kit, note)
    for nicety in (kit_mod.write_page, kit_mod._refresh_posting):
        try:
            nicety(kit)
        except (Exception, SystemExit) as e:  # noqa: BLE001
            arrange.log(f"design set for {kit.name}: {nicety.__name__} failed: {e.__class__.__name__}: {str(e)[:160]}")
    arrange.log(f"design set {j['base']!r} for {kit.name} is the carousel shown again")
    return True


def commit(kit, did, token, rev=None, drawn=None, kind=CAROUSEL, one=None):
    """Put a staged set of slides into the Carousel folder (one: that one slide on its own, Save just this slide).
    One run at a time for a kit's Carousel folder, across processes (kit.py's slides lock, which the plain-slide
    maker holds too). Returns {"state": "done" | "already" | "problem", "base", "count", "why", "words"}
    (a single slide's "done" also names its "file"). Never raises for trouble with the drive: that is a problem
    in plain words, and nothing is lost."""
    def trouble(what, **fill):
        words = KW(kind, ONE_WHY[what], **fill) if one is not None else KW(kind, DRIVE if what == "drive" else BUSY, **fill)
        return _result("problem", why=what, words=words)

    try:
        lock_file = kit_mod.hidden(kit) / K(kind)["slides_lock"]
    except OSError as e:
        return trouble("drive", why=kit_mod._plain_os(e))
    with kit_mod._held(lock_file, kit_mod.SLIDES_WAIT) as mine:
        if not mine:
            return trouble("busy")
        try:
            return _commit(kit, did, token, rev, drawn, kind, one)
        except arrange.Busy:
            return trouble("busy")
        except OSError as e:
            arrange.log(f"design commit for {kit.name} stopped: {e.__class__.__name__}: {str(e)[:160]}")
            return trouble("drive", why=kit_mod._plain_os(e))


def _vault_use(kit, state):
    """My vault only (v35): the photos on these slides that the vault only POINTS at get their full, checked copy
    in the vault now that they are used (vault.use: twice copies nothing). Returns the plain line when one of
    them can't be used as it is right now (its drive away, in iCloud, changed, gone), else "". Any other post
    kit: "" and nothing is done."""
    try:
        if kit_mod.load_rec(kit).get("vault") is not True:
            return ""
        used = sorted({b["n"] for b in state["blocks"] if b.get("type") != "text" and type(b.get("n")) is int})
        if not used:
            return ""
        import vault
        got = vault.use(kit, used)
        return "" if got["ok"] else str(got["words"])
    except (OSError, ValueError, KeyError, TypeError):
        return ""


def _commit(kit, did, token, rev, drawn=None, kind=CAROUSEL, one=None):
    """With the slides lock held. In order: finish any save an earlier run was cut off in (under the name it
    had written down); clear old scratch; if this very set is already in, say so again; refuse if the design
    has changed since the slides were drawn, or a photo on them was exported again since the page that drew
    them opened (drawn, when the page says what it drew from); if saving now would make the very slides of
    the design's last set again (_same_as), make nothing new; refuse unless every slide has arrived; choose
    the name from the folder's own listing; write everything down, with what the slides were drawn from;
    then move the files."""
    finished_now = []
    for j in _journals(kit, kind):
        if j["state"] == "moving":
            if _finish(kit, j, kind)["state"] == "done":
                finished_now.append((j["design"], j["token"]))
    _sweep_staging(kit, kind=kind)
    d = load_design(kit, did, kind)
    if d is None:
        return _result("problem", why="design", words=KW(kind, ONE_WHY["design"]) if one is not None else NO_DESIGN)
    mine = _journal(kit, did, token, kind)
    if one is not None:
        return _commit_one(kit, d, token, rev, drawn, mine, one, kind)
    if mine and mine["state"] == "done":
        return _result("done", mine, words=_saved_words(mine, kind))
    if rev is not None and rev != d["rev"]:
        return _result("problem", why="changed", words=KW(kind, CHANGED))
    stop = _points_stop(kit, d["state"])        # ours (kit points): before the marks, so a drive that is out is never "exported again"
    if stop:
        return _result("problem", why="points", words=stop)
    marks = photo_marks(kit, d["state"])
    if drawn is not None and drawn["photos"] != marks:
        return _result("problem", why="photos", words=KW(kind, PHOTO_NEWER))
    stuck = _vault_use(kit, d["state"])            # after the marks are read: a copy under another name is still this photo
    if stuck:
        return _result("problem", why="vault", words=stuck)
    last = last_done(kit, did, kind)
    if last and _same_as(kit, d, last, drawn, kind):
        if (last["design"], last["token"]) in finished_now:
            return _result("done", last, words=_saved_words(last, kind))
        _show_again(kit, last, kind)
        return _result("already", last, words=KW(kind, ALREADY, base=last["base"]))
    count = d["state"]["slides"]
    if not staged_ok(kit, did, token, count, kind):
        return _result("problem", why="missing", words=KW(kind, MISSING))
    stag = staging_dir(kit, kind) / f"{did}-{token}"
    base = free_base(kit, d["name"], kind)
    cant = cant_save(kit, d["name"], base, kind)    # a PC only, before anything is written down or moved
    if cant:
        return _result("problem", why=cant[0], words=cant[1])
    files = []
    for i in range(1, count + 1):
        p = stag / f"slide-{i:02d}.jpg"
        files.append({"staged": p.name, "final": K(kind)["set_name"].format(base=base, i=i), "size": p.stat().st_size, "sha256": kit_mod._sha(p)})
    j = {"v": 1, "n": 1 + max([_order(x)[0] for x in _journals(kit, kind)] or [0]),
         "design": did, "token": token, "name": d["name"], "rev": d["rev"], "stamp": d.get("stamp"), "base": base,
         "state": "moving", "files": files, "layout": d["state"], "at": now_iso(),
         "drawn": {"photos": marks, "fell": sorted((drawn or {}).get("fell") or [])},
         "undone": list((mine or {}).get("undone") or [])}
    if kind == STORIES:
        j["kind"] = STORIES
    arrange.write_whole(_journal_path(kit, did, token, kind), j)    # written down BEFORE the first file moves
    _test_stop("after-journal")
    return _finish(kit, j, kind)


def _commit_one(kit, d, token, rev, drawn, mine, i, kind=CAROUSEL):
    """With the slides lock held: one slide (the ith, from 1) of the design into the Carousel folder on its own,
    beside the design's newest set, under "<the set's name> - slide 0i updated.jpg" ("updated 2"... when that is
    taken), never over anything. The set's name is the design's own last finished set; with none yet, the design's
    name made safe. Refused if the design has changed since the slide was drawn, a photo on it was exported again,
    or the slide is not in staging whole. Everything is written down before the file moves; nothing in the kit's
    record changes."""
    did = d["id"]
    if mine and mine["state"] == "done":
        return _result("done", mine, words=_one_words(kit, mine, kind), file=mine["files"][0]["final"], slide=mine["one"])
    if rev is not None and rev != d["rev"]:
        return _result("problem", why="changed", words=KW(kind, ONE_WHY["changed"]))
    if not 1 <= i <= d["state"]["slides"]:
        return _result("problem", why="slide", words=KW(kind, ONE_WHY["slide"]))
    stop = _points_stop(kit, d["state"])        # ours (kit points)
    if stop:
        return _result("problem", why="points", words=stop)
    marks = photo_marks(kit, d["state"])
    if drawn is not None and drawn["photos"] != marks:
        return _result("problem", why="photos", words=KW(kind, ONE_WHY["photos"]))
    stuck = _vault_use(kit, d["state"])            # My vault (v35): what it only points at is copied in, or says why not
    if stuck:
        return _result("problem", why="vault", words=stuck)
    stag = staging_dir(kit, kind) / f"{did}-{token}"
    p = stag / f"slide-{i:02d}.jpg"
    try:
        whole = kit_mod._has(stag, p.name) and slide_ok(p.read_bytes(), kind)
    except OSError:
        whole = False
    if not whole:
        return _result("problem", why="missing", words=KW(kind, ONE_WHY["missing"]))
    last = last_done(kit, did, kind)
    base = last["base"] if last else safe_base(d["name"], kind)
    name, k = free_one(kit, base, i, kind)
    cant = cant_save(kit, d["name"], base, kind, file=name)      # a PC only, before anything is written down or moved
    if cant:
        return _result("problem", why=cant[0], words=cant[1])
    files = [{"staged": p.name, "final": name, "size": p.stat().st_size, "sha256": kit_mod._sha(p)}]
    j = {"v": 1, "n": 1 + max([_order(x)[0] for x in _journals(kit, kind)] or [0]),
         "design": did, "token": token, "name": d["name"], "rev": d["rev"], "stamp": d.get("stamp"), "base": base,
         "one": i, "again": k, "state": "moving", "files": files, "layout": d["state"], "at": now_iso(),
         "drawn": {"photos": marks, "fell": sorted((drawn or {}).get("fell") or [])},
         "undone": list((mine or {}).get("undone") or [])}
    if kind == STORIES:
        j["kind"] = STORIES
    arrange.write_whole(_journal_path(kit, did, token, kind), j)    # written down BEFORE the file moves
    _test_stop("after-journal")
    return _finish_one(kit, j, kind)


# ---------- what the page is given ----------

def _design_for_page(kit, d, kind=CAROUSEL):
    out = {"id": d["id"], "name": d["name"], "rev": d["rev"], "updated": d.get("updated"), "t": d.get("t"),
           "state": d["state"], "dropped": int(d.get("dropped") or 0), "set": set_info(kit, d, kind),
           "unfinished": _unfinished(kit, d["id"], kind), "untouched": untouched(kit, d, kind)}
    out["ask"] = d.get("ask") or ""         # the note for the assistant (both kinds); text, shown in a box only as text
    out["likes"] = d.get("likes") or ""     # round 26: what they'd change about the pick (both kinds), shown only as text
    return out


def _design_list(kit, designs, open_id=None, kind=CAROUSEL):
    done = {}
    for j in _journals(kit, kind):
        if j["state"] == "done" and (j["design"] not in done or _order(j) > done[j["design"]][0]):
            done[j["design"]] = (_order(j), j["base"])
    return [{"id": d["id"], "name": d["name"], "slides": d["state"]["slides"], "updated": d.get("updated"), "t": d.get("t"),
             "rev": d["rev"], "open": d["id"] == open_id, "set": done.get(d["id"], (None, None))[1]} for d in designs]


OPEN_NOT_A_SHOOT = ("That isn't a shoot to lay out. A single post's carousel or stories opens from the Single posts "
                    "page (single_posts.py list, then design.py open \"Single posts\" --design <its design id>); a new "
                    "one is made with + New single post (new_kit_box.py single carousel|stories <photos>). Your "
                    "library makes nothing itself. Nothing was made.")


def not_a_shoot(rec):
    """(v36 fix round) Kits the shoot menu leaves out (section 13): Your library (the old My vault kit: nothing is
    made in it since Dec 1; the older tests' switch keeps it) and the standing Single posts kit (each single post
    is its own piece there, opened from the Single posts page)."""
    if not isinstance(rec, dict):
        return False
    if rec.get("vault") is True and not os.environ.get("STUDIO_VAULT_EVERY_FOR_TESTS"):
        return True
    try:
        import single_posts
        return bool(single_posts.is_standing(rec))
    except (Exception, SystemExit):  # noqa: BLE001
        return False


def shoots_for_page(open_kit=None):
    """Every shoot that has a post kit, for the shoot menu: its folder name (which is how a page names it),
    the name they gave it, how many photos, how many designs."""
    out = []
    try:
        h = posts.home()
        names = sorted(os.listdir(h / posts.CONTENT_NAME)) if h else []
    except (Exception, SystemExit):  # noqa: BLE001
        names = []
    for name in names:
        k = arrange.kit_by_name(name)
        if k is None:
            continue
        try:
            rec = kit_mod.load_rec(k)
        except (OSError, ValueError):
            continue
        if kit_mod.is_single(rec):
            continue                    # a single post (v33: one video, no photos) is not a shoot to lay out
        if not_a_shoot(rec):
            continue
        out.append({"kit": k.name, "name": posts.shown_name(rec, k.name), "photos": len(arrange.sheet_rows(k)),
                    "designs": count_worked_on(k), "story_designs": count_worked_on(k, STORIES),
                    "open": open_kit is not None and k.name == open_kit.name})
    out.sort(key=lambda s: s["kit"], reverse=True)          # folders start with the date: newest first
    return out


LIMITS = {"slides": [SLIDES_MIN, SLIDES_MAX], "blocks": MAX_BLOCKS, "texts": MAX_TEXTS, "text": TEXT_MAX,
          "text_total": TEXT_TOTAL, "name": NAME_MAX, "frame_min": FRAME_MIN, "text_w_min": TEXT_W_MIN,
          "text_h_max": TEXT_H_MAX, "on_strip": ON_STRIP, "zoom": list(ZOOM), "size": list(SIZE), "ls": list(LS),
          "lh": list(LH), "border": list(BORDER), "brand": BRAND_MAX, "slide_bytes": SLIDE_CAP, "save_bytes": POST_CAP,
          "w": W, "h": H}


def limits_for(kind=CAROUSEL):
    """The numbers a page goes by, for one kind. The carousel's are LIMITS exactly as they always were; a story's
    are the same with its own size, how many stories a set may hold, where Instagram's own buttons sit, and its
    kind. The page is given these twice: written into it (design_page.py: the scripts read W and H from them
    before anything is drawn) and with every state."""
    out = dict(LIMITS)
    if kind == STORIES:
        k = KINDS[STORIES]
        out.update(slides=list(k["slides"]), w=k["w"], h=k["h"], kind=STORIES, safe=list(k["safe"]))
    return out


def story_handle():
    """The name the stories preview shows at the top: their Instagram handle from the grid they had read
    (~/.studio/feed.json, posting_queue.py), else "yourname" (decision 18). Never anyone else's."""
    f = _read_json(HOME / "feed.json") or {}
    h = str(f.get("handle") or "").lstrip("@")
    return h if re.fullmatch(r"[A-Za-z0-9._]{1,30}", h) else STORY_HANDLE_FALLBACK


def _standing(kit):
    """The standing Single posts kit (v35): the ONE kit allowed an empty numbered list (library_page.is_standing).
    Never raises."""
    try:
        import library_page
        return bool(library_page.is_standing(Path(kit).name))
    except (Exception, SystemExit):  # noqa: BLE001
        return False


def _waits_for_library(kit):
    """The standing Single posts kit with no photo on its list yet (Nicole's v36, section 13): a single post started from
    "Choose from your library" opens its designer empty, with "From your library" under the tray, so here an empty list
    is not a stop. Every other kit is exactly as it was.

    The list must be TRULY empty: sheet.json read whole as a record whose "photos" is an empty list. One that can't be
    read (half written, damaged, the wrong shape, refused for a moment) is a stop here as for every other kit, never
    taken for an empty one: the designer would otherwise empty every frame of the open single post and save it so
    (the fix round of v36, Lane D)."""
    try:
        if not _standing(kit):
            return False
        d = json.loads((Path(kit) / ".kit" / "sheet.json").read_text(encoding="utf-8"))
        return isinstance(d, dict) and isinstance(d.get("photos"), list) and not d["photos"]
    except (OSError, ValueError, AttributeError, RecursionError):
        return False


def _empty_state(kit):
    """What arrange.state_for_page would say for a list with no photo on it, for the standing Single posts kit only
    (_waits_for_library); None for every other kit, as before."""
    if arrange.sheet_rows(kit) or not _waits_for_library(kit):
        return None
    stamp = arrange.sheet_stamp(kit)
    if not stamp:
        return None
    rec = kit_mod.load_rec(kit)
    return {"ok": True, "name": rec.get("name") or Path(kit).name, "piece": "carousel", "stamp": stamp, "rev": 0, "total": 0,
            "photos": [], "first": {"nums": [], "marks": []}, "now": {"nums": [], "marks": []}, "previews": {"made": 0, "of": 0},
            "kit_page": kit_mod.rec_path(kit).is_file()}


def _rows_or_empty(kit):
    """(rows, stamp) when the designer may go on: a list with photos on it, or the standing kit's empty one."""
    rows, stamp = arrange.sheet_rows(kit), arrange.sheet_stamp(kit)
    if (not rows and not _waits_for_library(kit)) or not stamp:
        return None, None
    return rows, stamp


def state_for_page(kit, want=None, kind=CAROUSEL):
    """Everything the designer page draws from, in one answer. No path and no file name is in it. None when
    the shoot's numbered list can't be read right now. The first visit to a shoot with no design makes one
    (stories: one empty white set). want: the design (or the set of stories) to open; the newest when it is not there."""
    empty_ok = _waits_for_library(kit)
    st = arrange.state_for_page(kit, "carousel") if arrange.sheet_rows(kit) else _empty_state(kit)
    if st is None:
        return None
    rows, stamp = arrange.sheet_rows(kit), arrange.sheet_stamp(kit)
    if (not rows and not empty_ok) or stamp != st["stamp"]:
        return None                     # the list was re-made between two looks: the page asks again
    if kit_mod.load_rec(kit).get("singles") is True and count_designs(kit, kind) == 0:
        return None                     # the standing Single posts kit: a design is only ever a single post's, never made by a visit
    with arrange.locked(design_lock(kit)):          # held only for the designs themselves
        if ensure_design(kit, kind) is None:
            return None
        designs = [_sync(kit, d, rows, stamp, kind) for d in list_designs(kit, kind)]
    designs.sort(key=lambda d: (float(d.get("t") or 0), d["id"]), reverse=True)
    d = next((x for x in designs if x["id"] == want), None)
    fell_back = want is not None and d is None
    d = d or designs[0]
    rec = kit_mod.load_rec(kit)
    story = kind == STORIES
    out = {
        "ok": True, "kit": kit.name, "name": st["name"], "stamp": stamp, "total": st["total"],
        "photos": st["photos"], "previews": st["previews"], "sizes": dict(arrange.SIZES),
        # the photos frames are filled from first: the carousel's picks; a story takes the photos in number order (hers)
        "carousel": [] if story else [n for n in st["now"]["nums"]], "slide_bg": "#ffffff" if story else kit_bg(rec),
        "design": _design_for_page(kit, d, kind), "fell_back": fell_back,
        "designs": _design_list(kit, designs, d["id"], kind),
        "templates": _templates_for_page(list_templates(kind)), "starters": K(kind)["starters"], "singles": K(kind)["singles"],
        "top": list(K(kind)["top"]),            # v36: the starter sets the window shows under Start with (a story's Editorial borders)
        "brand": {"colors": load_brand(), "max": BRAND_MAX, "logos": load_logos(), "logos_max": LOGO_MAX},
        "fonts": fonts_for_page(kind), "shoots": shoots_for_page(kit), "limits": limits_for(kind),
        "blank": blank_story() if story else {"slides": DEFAULT_SLIDES, "bg": kit_bg(rec), "blocks": []},
        "text": dict(STORY_TEXT, text=DEFAULT_TEXT) if story else {"text": DEFAULT_TEXT, "font": DEFAULT_FONT},
        "kit_page": st["kit_page"],
    }
    if story:
        out["kind"] = STORIES
        out["handle"] = story_handle()
    kp = _points(kit)
    if kp is not None:
        # ours (kit points): each photo's mark from the record (as photo_marks), and how the kit stands
        marks = _points_marks(kp, kit, rows)
        out["photos"] = [dict(x, v=marks.get(x["n"], x["v"])) for x in out["photos"]]
        out["pts"] = kp.status(kit)
    if rec.get("singles") is True:
        # the standing Single posts kit (v35, single_posts.py): every single post is a design of its own in ONE post
        # kit, so the tray shows the photos of the single post this design is, not every single post's. Only what
        # the page draws: a save is still checked against the whole numbered list.
        try:
            import single_posts
            own = single_posts.scope(kit, "design", d["id"])
        except (Exception, SystemExit):  # noqa: BLE001
            own = None
        out["single_post"] = True       # the page: + Add photos opens the box for THIS single post; no other design to go to
        try:
            # (v36 fix round) the post's own name, for the line Let the Assistant choose gives with no note
            mine = single_posts.own_post(single_posts.load_posts(kit)["posts"], "design", d["id"])
            out["post_name"] = str((mine or {}).get("name") or "")
        except (Exception, SystemExit):  # noqa: BLE001
            out["post_name"] = ""
        if own is not None:
            out["photos"] = [x for x in out["photos"] if x.get("n") in own["photos"]]
            out["designs"] = [x for x in out["designs"] if x.get("id") == d["id"]]      # one single post, one design
            out["total"] = len(out["photos"])       # the tray's "All N photos" counts this post's own (her fault, v35: it said every single post's)
    return out


# ---------- the routes ----------

def _one(q, key):
    v = q.get(key, [""])
    return v[0] if v else ""


def _send_page(handler, text, csp=True):
    out = text.encode("utf-8")
    handler.send_response(200)
    handler.send_header("Content-Type", "text/html; charset=utf-8")
    handler.send_header("Cache-Control", "no-store")
    if csp:
        handler.send_header("Content-Security-Policy", PAGE_CSP)
    handler.send_header("Content-Length", str(len(out)))
    handler.end_headers()
    handler.wfile.write(out)


def _get_page(handler, q):
    import design_page
    kind = kind_ok(_one(q, "kind"))
    if kind is None:
        return _send_page(handler, design_page.plain_page(NOT_UNDERSTOOD))
    kit = arrange.kit_by_name(_one(q, "kit"))
    if kit is None:
        return _send_page(handler, design_page.plain_page(CANT_FIND))
    # Nicole's v32: a kit with photos and no numbered list yet gets its list made here and now, and the designer
    # opens (her "Getting your photos ready…" while it does); never "say make posts from this shoot"
    cross = (handler.headers.get("Sec-Fetch-Site") or "").strip().lower() == "cross-site"
    instead = kit_ready.page_instead(kit, design_page.plain_page, cross_site=cross, opens_without=_waits_for_library(kit))
    if instead is not None:
        return _send_page(handler, instead)
    st = arrange.state_for_page(kit, "carousel") if arrange.sheet_rows(kit) else _empty_state(kit)
    if st is None:
        return _send_page(handler, design_page.plain_page(kit_ready.words(kit, start=False)))
    to_make = any(not x["have"] and not x["missing"] for x in st["photos"])
    if to_make:
        # a PC without Pillow, or a kit too deep in folders for a PC: said so, as the pickers say it, rather than
        # "getting your photos ready" for ever. A Mac: never (arrange.cant_make).
        cant = arrange.cant_make(kit, arrange.sheet_rows(kit))
        if cant:
            return _send_page(handler, design_page.plain_page(cant[1] + " Tell the Assistant and it'll sort it out."))
    deep = too_deep(kit, kind)          # a PC only: the designer's own files would not fit either
    if deep:
        return _send_page(handler, design_page.plain_page(deep + " Tell the Assistant and it'll sort it out."))
    if st["previews"]["made"] < st["previews"]["of"] and to_make:
        arrange.start_previews(kit)
    tidy(kit, kind=kind)                # day-old slides of saves that were never finished (the Assistant's own scratch)
    try:
        in_vault = kit_mod.load_rec(kit).get("vault") is True      # My vault: its tray is grouped by shoot (Nov 23)
    except (OSError, ValueError):
        in_vault = False
    page = design_page.page_html(kit.name, kind, vault=in_vault, idea=_one(q, "idea") or None)
    kp = _points(kit)
    if kp is not None:
        # ours (kit points): the strip under the top bar, and the box that adds photos (there is no Photos folder to
        # open). Written INTO the page, as a single post's is (PAGE_CSP lets no script be loaded by address).
        import new_kit_box_js
        box = "<script>" + new_kit_box_js.script().replace("</script", "<\\/script") + "</script>"
        page = page.replace("<header class='head'>", kp.banner_tag(kit) + "<header class='head'>", 1)
        page = page.replace("<script>window.DESIGN_LIMITS=", box + "<script>window.DESIGN_LIMITS=", 1)
    _send_page(handler, page)


def _get_state(handler, q):
    kind = kind_ok(_one(q, "kind"))
    if kind is None:
        return arrange._send_json(handler, {"ok": False, "why": "kind", "words": NOT_UNDERSTOOD}, 400)
    kit = arrange.kit_by_name(_one(q, "kit"))
    if kit is None:
        return arrange._send_json(handler, {"ok": False, "words": CANT_FIND}, 404)
    want = _one(q, "design")
    deep = too_deep(kit, kind)          # a PC only: the first look would make a design, and it could not be written
    if deep:
        return arrange._send_json(handler, {"ok": False, "why": "deep", "words": deep}, 409)
    st = state_for_page(kit, want if ID.fullmatch(want) else None, kind)
    if st is None:
        return arrange._send_json(handler, {"ok": False, "words": kit_ready.words(kit)}, 404)
    if want and not ID.fullmatch(want):
        st["fell_back"] = True
    arrange._send_json(handler, st)


def _get_font(handler, q):
    key = _one(q, "f")
    if key not in OWN_FILES:
        return handler.send_error(404)
    try:
        data = (FONT_DIR / f"{key}.ttf").read_bytes()
    except OSError:
        return handler.send_error(404)
    handler.send_response(200)
    handler.send_header("Content-Type", "font/ttf")
    handler.send_header("Content-Length", str(len(data)))
    handler.send_header("Cache-Control", "private, max-age=604800")
    handler.end_headers()
    handler.wfile.write(data)


def _get_preview(handler, q):
    """A design's small picture, for the post kit's card: by the kit's folder name and the design's id, never a path."""
    kind = kind_ok(_one(q, "kind"))
    did = _one(q, "design")
    kit = arrange.kit_by_name(_one(q, "kit")) if kind is not None and ID.fullmatch(did) else None
    if kit is None:
        return handler.send_error(404)
    dst = preview_path(kit, did, kind)
    try:
        if not kit_mod._has(dst.parent, dst.name) or not preview_shown(load_design(kit, did, kind)):
            return handler.send_error(404)      # no picture, no design, or a design emptied since its picture
        data = dst.read_bytes()
    except OSError:
        return handler.send_error(404)
    if not PREVIEW_MIN <= len(data) <= PREVIEW_CAP or data[:2] != b"\xff\xd8":
        return handler.send_error(404)
    handler.send_response(200)
    handler.send_header("Content-Type", "image/jpeg")
    handler.send_header("Content-Length", str(len(data)))
    handler.send_header("Cache-Control", "no-cache")
    handler.send_header("X-Content-Type-Options", "nosniff")
    handler.end_headers()
    handler.wfile.write(data)


def _get_queue(handler):
    """What "My editing queue" is filled from: the names of the shoots waiting in the editing queue, in its order.
    Names only, as text; no id, no date, no folder. {"ok": False, words} when the queue can't be read."""
    names = queue_names()
    if names is None:
        return arrange._send_json(handler, {"ok": False, "words": QUEUE_CANT}, 503)
    arrange._send_json(handler, {"ok": True, "names": names[:QUEUE_NAMES], "count": len(names)})


GET_PATHS = ("/design.html", "/design-state", "/design-font-file", "/design-preview", "/design-queue", "/design-logo")
POST_PATHS = ("/design", "/design-new", "/design-template", "/design-brand", "/design-font", "/design-slide", "/design-commit", "/design-photos",
              "/design-preview", "/design-asked", "/design-logo")


def handle_get(handler, path, query):
    """Every GET for the designer. Whatever goes wrong, the server answers and stays up."""
    try:
        if not arrange.our_host(handler):
            return handler.send_error(403)
        q = parse_qs(query or "", keep_blank_values=True)
        if path == "/design.html":
            return _get_page(handler, q)
        if path == "/design-state":
            # The first look at a shoot makes its first design, so this is not a question another website
            # may put to the Assistant through someone's browser (the browser says where a request came from).
            if (handler.headers.get("Sec-Fetch-Site") or "").strip().lower() == "cross-site":
                return arrange._send_json(handler, {"ok": False, "words": NOT_UNDERSTOOD}, 403)
            return _get_state(handler, q)
        if path == "/design-font-file":
            return _get_font(handler, q)
        if path == "/design-preview":
            return _get_preview(handler, q)
        if path == "/design-logo":
            # their logo, for the Assistant's own page only (the fix round of v36): another website that learned an
            # id is told there is nothing there, as /design-queue refuses it
            if (handler.headers.get("Sec-Fetch-Site") or "").strip().lower() == "cross-site":
                return handler.send_error(404)
            return _get_logo(handler, q)
        if path == "/design-queue":
            # the names of their clients' shoots: for the Assistant's own page only, never another website's ask
            if (handler.headers.get("Sec-Fetch-Site") or "").strip().lower() == "cross-site":
                return arrange._send_json(handler, {"ok": False, "words": NOT_UNDERSTOOD}, 403)
            return _get_queue(handler)
        return handler.send_error(404)
    except (Exception, SystemExit) as e:  # noqa: BLE001
        arrange.log(f"GET {path} failed: {e.__class__.__name__}: {str(e)[:200]}")
        try:
            if path in ("/design-font-file", "/design-preview", "/design-logo"):
                handler.send_error(404)
            elif path.endswith(".html"):
                import design_page
                _send_page(handler, design_page.plain_page(arrange.trouble_words(e, CANT_FIND)))
            else:
                arrange._send_json(handler, {"ok": False, "words": TRY_AGAIN if isinstance(e, arrange.Busy) else arrange.trouble_words(e)}, 500)
        except (Exception, SystemExit):  # noqa: BLE001
            pass


def _json_body(handler, path, cap):
    """The body of a JSON POST as a dict, after the guard. None when it was refused (and answered)."""
    try:
        handler.connection.settimeout(arrange.BODY_WAIT)    # a body that never arrives must not hold a thread for ever
    except (OSError, AttributeError):
        pass
    bad = arrange.guard(handler, "application/json", cap, path)
    if bad:
        arrange._drain(handler)
        arrange._send_json(handler, {"ok": False, "words": bad[1]}, bad[0])
        return None
    raw = handler.rfile.read(int(handler.headers.get("Content-Length").strip()))
    try:
        body = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError, RecursionError):
        body = None
    if not isinstance(body, dict):
        arrange._send_json(handler, {"ok": False, "words": NOT_UNDERSTOOD}, 400)
        return None
    return body


def _token(body):
    """The name the page gave this press, or False when it sent one that is not a token."""
    t = body.get("token")
    if t is None:
        return None
    return t if isinstance(t, str) and TOKEN.fullmatch(t) else False


def _post_new(body):
    kit = arrange.kit_by_name(body.get("kit"))
    if kit is None:
        return 404, {"ok": False, "words": CANT_FIND}
    kind = kind_ok(body.get("kind"))
    if kind is None:
        return 400, {"ok": False, "why": "kind", "words": NOT_UNDERSTOOD}
    if kit_mod.load_rec(kit).get("singles") is True:
        # the standing Single posts kit (v35): a design made from a page there would be no single post's (filled with
        # every single post's photos, and never listed on the Single posts page). + Single post is the way.
        import single_posts
        return 409, {"ok": False, "why": "single", "words": single_posts.OUR_WORDS["one_piece"]}
    token = _token(body)
    copy = body.get("copy")
    if token is False or (copy is not None and (not isinstance(copy, str) or not ID.fullmatch(copy))):
        return 400, {"ok": False, "why": "token", "words": NOT_UNDERSTOOD}
    if copy is not None and "state" in body:
        return 400, {"ok": False, "why": "shape", "words": NOT_UNDERSTOOD}
    if "stamp" in body and body.get("stamp") != arrange.sheet_stamp(kit):
        return 409, {"ok": False, "why": "photos", "words": PHOTOS_CHANGED}
    return new_design(kit, state=body.get("state") if "state" in body else None,
                      name=body.get("name") if "name" in body else None, token=token, copy=copy, kind=kind)


def _need_ok(v):
    """What a page says its slides are drawn from: {"<photo number>": [sizes]} -> {n: [sizes]}, or None."""
    if not isinstance(v, dict) or len(v) > MAX_BLOCKS:
        return None
    sizes, out = set(arrange.SIZES.values()), {}
    for k, got in v.items():
        if not re.fullmatch(r"[0-9]{1,6}", k) or not isinstance(got, list) or not 1 <= len(got) <= len(sizes):
            return None
        if not all(type(x) is int and x in sizes for x in got):
            return None
        out[int(k)] = sorted(set(got))
    return out


def _post_need(kit, body):
    """ours (kit points): the page asks, before it draws a slide, whether the files its slides need can be read
    ("need": the copies it will draw from). Makes nothing. The words, and which buttons belong beside them."""
    need = _need_ok(body.get("need"))
    if need is None:
        return 400, {"ok": False, "why": "need", "words": NOT_UNDERSTOOD}
    got = _points_gate(kit, need)
    out = {"ok": got["ok"], "words": got["words"], "state": got["state"], "find": "", "accept": ""}
    if not got["ok"]:
        import kit_points
        out["find"] = kit_points.WORDS["find"] if got["find"] else ""
        out["accept"] = kit_points.WORDS["accept"] if got["accept"] else ""
    return 200, {"ok": True, "gate": out}


def _post_photos(body):
    """+ Add photos (hers, v27): the page asks, every few seconds while its line is showing, whether photos have joined
    the shoot's Photos folder. The folder is compared with the numbered list and, when it differs, the list is made
    again by the one writer (kit.py sheet, through the reel page's relist_if_changed: Lane A's rule, at most once every
    4 seconds a kit, a photo still being copied in waited for), so every photo keeps its number and new ones take the
    next (A7). The answer is the list's stamp, how many joined and their numbers, and "kept": whether every photo on the
    list before is still on it under the same number (a photo gone or renamed is not: the page then asks for a Reload,
    as it always has). Nothing is drawn (no contact sheet: the chat's sheets are re-made by the next kit.py sheet).
    No path, no file name in the answer."""
    kit = arrange.kit_by_name(body.get("kit"))
    if kit is None:
        return 404, {"ok": False, "words": CANT_FIND}
    if kind_ok(body.get("kind")) is None:
        return 400, {"ok": False, "why": "kind", "words": NOT_UNDERSTOOD}
    if "need" in body:
        return _post_need(kit, body)
    before = {x["n"]: arrange.photo_name(x) for x in arrange.sheet_rows(kit)}
    if not before and not _waits_for_library(kit):
        return 404, {"ok": False, "words": kit_ready.words(kit)}
    relisted = False
    try:
        kp = _points(kit)
        if kp is not None:
            relisted = not kp.relist(kit)["same"]       # ours (kit points): the list is the record's; no folder is compared with it
        else:
            import reel_page
            relisted = bool(reel_page.relist_if_changed(kit))
    except (Exception, SystemExit) as e:  # noqa: BLE001
        arrange.log(f"design photos: the Photos folder couldn't be compared with the list: {e.__class__.__name__}: {str(e)[:160]}")
    after = {x["n"]: arrange.photo_name(x) for x in arrange.sheet_rows(kit)}
    stamp = arrange.sheet_stamp(kit)
    if (not after and not _waits_for_library(kit)) or not stamp:
        return 404, {"ok": False, "words": kit_ready.words(kit)}
    added = sorted(n for n in after if n not in before)
    kept = all(after.get(n) == name for n, name in before.items())
    out = {"ok": True, "stamp": stamp, "added": len(added), "kept": kept, "relisted": relisted}
    if added:
        out["first"], out["last"] = added[0], added[-1]
    return 200, out


def _post_asked(body):
    """Copy was pressed in "Let my assistant choose" on a set of stories or a carousel design: note WHICH one they
    asked about, so the chat's commands take that one and not merely the one changed last (the line they paste names
    no set or design). Only a time is written into its own record ("asked"): the layout, the counter, the name, the
    note, "t" and the version kept beside it are all as they were. Safe to press any number of times."""
    kit = arrange.kit_by_name(body.get("kit"))
    if kit is None:
        return 404, {"ok": False, "words": CANT_FIND}
    kind = kind_ok(body.get("kind"))
    if kind is None:
        return 400, {"ok": False, "why": "kind", "words": NOT_UNDERSTOOD}
    did = body.get("design")
    if not isinstance(did, str) or not ID.fullmatch(did):
        return 400, {"ok": False, "why": "design", "words": NOT_UNDERSTOOD}
    deep = too_deep(kit, kind)               # a PC only
    if deep:
        return 409, {"ok": False, "why": "deep", "words": deep}
    with arrange.locked(design_lock(kit)):
        d = _read_json(design_path(kit, did, kind))
        if load_design(kit, did, kind) is None or not isinstance(d, dict):
            return 404, {"ok": False, "why": "design", "words": NO_DESIGN}
        d["asked"] = round(time.time(), 3)
        arrange.write_whole(design_path(kit, did, kind), d)
    return 200, {"ok": True}


def _asked_or_changed(d):
    """When a set of stories was last changed, or last asked about with Copy, whichever is later: the chat's
    commands take the set this is newest for."""
    def num(v):
        return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else 0.0
    return max(num(d.get("t")), num(d.get("asked")))


def _arg(text):
    """A value for a command line the assistant is handed, quoted so it can be run as pasted: plain double quotes
    for an ordinary name; a name with a quote, a $, a backtick or a backslash in it is quoted the shell's own way."""
    text = str(text)
    if this_computer.WINDOWS:
        return kit_mod._pc_arg(text)
    if not set('"$`\\!').intersection(text):
        return f'"{text}"'
    return "'" + text.replace("'", "'\"'\"'") + "'"


def _pick_there(frames, nums):
    """Are these photos already in the frames, in this order (other frames between them or not)? Then the pick was
    made before, and making it again must change nothing."""
    have = iter(b.get("n") for b in frames)
    return bool(nums) and all(any(n == x for x in have) for n in nums)


def _post_template(body):
    kit = arrange.kit_by_name(body.get("kit"))
    if kit is None:
        return 404, {"ok": False, "words": CANT_FIND}
    kind = kind_ok(body.get("kind"))
    if kind is None:
        return 400, {"ok": False, "why": "kind", "words": NOT_UNDERSTOOD}
    token = _token(body)
    if token is False:
        return 400, {"ok": False, "why": "token", "words": NOT_UNDERSTOOD}
    if "rename" in body:
        # "Rename" on one of their own templates: its id and the new name, nothing else (a layout sent along is refused)
        if "state" in body or token is not None:
            return 400, {"ok": False, "why": "shape", "words": NOT_UNDERSTOOD}
        return rename_template(body.get("rename"), body.get("name"), kind)
    try:
        shoot = kit_mod.load_rec(kit).get("name") or kit.name
    except (OSError, ValueError):
        shoot = kit.name
    return save_template(body.get("name"), body.get("state"), shoot, token, kind)


def _post_brand(body):
    if ("add" in body) == ("remove" in body):
        return 400, {"ok": False, "why": "color", "words": NOT_UNDERSTOOD}
    return change_brand(add=body.get("add") if "add" in body else None, remove=body.get("remove") if "remove" in body else None)


def _post_slide(handler, query):
    try:
        handler.connection.settimeout(arrange.BODY_WAIT)
    except (OSError, AttributeError):
        pass
    bad = arrange.guard(handler, "image/jpeg", SLIDE_CAP, "/design-slide")
    if bad:
        arrange._drain(handler)
        return arrange._send_json(handler, {"ok": False, "words": bad[1]}, bad[0])
    n = int(handler.headers.get("Content-Length").strip())
    data = handler.rfile.read(n)
    q = parse_qs(query or "", keep_blank_values=True)
    kind = kind_ok(_one(q, "kind"))
    if kind is None:
        return arrange._send_json(handler, {"ok": False, "why": "kind", "words": NOT_UNDERSTOOD}, 400)
    kit = arrange.kit_by_name(_one(q, "kit"))
    if kit is None:
        return arrange._send_json(handler, {"ok": False, "words": CANT_FIND}, 404)
    did, token, i_txt, of_txt = _one(q, "design"), _one(q, "set"), _one(q, "i"), _one(q, "of")
    if (len(data) != n or not ID.fullmatch(did) or not TOKEN.fullmatch(token)
            or not re.fullmatch(r"[0-9]{1,2}", i_txt) or not re.fullmatch(r"[0-9]{1,2}", of_txt)):
        return arrange._send_json(handler, {"ok": False, "why": "slide", "words": NOT_UNDERSTOOD}, 400)
    i, of = int(i_txt), int(of_txt)
    lo, hi = K(kind)["slides"]
    if not lo <= of <= hi or not 1 <= i <= of:
        return arrange._send_json(handler, {"ok": False, "why": "slide", "words": NOT_UNDERSTOOD}, 400)
    code, out = stage_slide(kit, did, token, i, of, data, kind)
    arrange._send_json(handler, out, code)


def _post_preview(handler, query):
    """The designer's small picture of a design (copied from the slide route's guard, with a cap of its own:
    a body over PREVIEW_CAP is refused before a byte of it is read)."""
    try:
        handler.connection.settimeout(arrange.BODY_WAIT)
    except (OSError, AttributeError):
        pass
    bad = arrange.guard(handler, "image/jpeg", PREVIEW_CAP, "/design-preview")
    if bad:
        arrange._drain(handler)
        return arrange._send_json(handler, {"ok": False, "words": bad[1]}, bad[0])
    n = int(handler.headers.get("Content-Length").strip())
    data = handler.rfile.read(n)
    q = parse_qs(query or "", keep_blank_values=True)
    kind = kind_ok(_one(q, "kind"))
    if kind is None:
        return arrange._send_json(handler, {"ok": False, "why": "kind", "words": NOT_UNDERSTOOD}, 400)
    kit = arrange.kit_by_name(_one(q, "kit"))
    if kit is None:
        return arrange._send_json(handler, {"ok": False, "words": CANT_FIND}, 404)
    did, rev_txt = _one(q, "design"), _one(q, "rev")
    if len(data) != n or not ID.fullmatch(did) or not re.fullmatch(r"[0-9]{1,9}", rev_txt):
        return arrange._send_json(handler, {"ok": False, "why": "preview", "words": NOT_UNDERSTOOD}, 400)
    code, out = keep_preview(kit, did, int(rev_txt), data, kind)
    arrange._send_json(handler, out, code)


# by name, so a computer whose Python lacks one of these (EDQUOT is not everywhere) still starts
DRIVE_TROUBLE = tuple(getattr(errno, n) for n in ("ENOSPC", "EDQUOT", "EACCES", "EPERM", "EROFS", "ENOENT", "ENOTDIR", "EIO", "ENXIO")
                      if hasattr(errno, n))
HELD_OWN = ("something on this {pc} is holding one of the Assistant's own files for a moment (a sync or backup "
            "program, or the virus checker)")
HELD_OWN_MAYBE = ("something on this {pc} may be holding one of the Assistant's own files for a moment (a sync or "
                  "backup program, or the virus checker); if it stays this way, its folder can't be written to")


def _drive_words(path, e, kind=CAROUSEL):
    """What a page is told when the drive would not take what one of the designer's routes had to write.
    Slides (/design-slide, /design-commit) are pictures in the photographer's own folders: kit.py's words, as the
    slide maker says them. Every other route writes only the Assistant's own hidden records (a design, a
    template, the brand colors, the font list), so on a PC a record another program holds for longer than
    this_computer.replace waits is said as that: there is no picture, and nothing the photographer could close.
    A Mac never refuses that way, and gets kit.py's words for everything, as before."""
    slides = path in ("/design-slide", "/design-commit")
    winerror = getattr(e, "winerror", None) if this_computer.WINDOWS else None      # a Mac: always None
    if not slides and (isinstance(e, this_computer.HeldOpen) or winerror in (5, 32, 33)):   # unproven on a real PC
        why = (HELD_OWN_MAYBE if winerror == 5 else HELD_OWN).format(pc=this_computer.COMPUTER)
    else:
        why = kit_mod._plain_os(e)
    return KW(kind, DRIVE if slides else CANT_SAVE if path == "/design" else CANT_KEEP, why=why)


_STATUS = {"changed": 409, "missing": 400, "busy": 503, "still": 503, "design": 404, "clash": 409, "redo": 409, "drive": 500,
           "photos": 409, "points": 409, "long": 409, "deep": 409, "slide": 400}


def _answer_for(res, kind=CAROUSEL):
    if res["state"] in ("done", "already"):
        out = {"ok": True, "already": res["state"] == "already", "base": res["base"], "count": res["count"], "words": res["words"]}
        if res.get("file"):
            out["file"], out["slide"] = res["file"], res.get("slide")     # a single slide's own name (never a path)
        return 200, out
    return _STATUS.get(res.get("why"), 500), {"ok": False, "why": res.get("why") or "problem", "words": res.get("words") or KW(kind, NOT_FINISHED)}


def _post_commit(body):
    """Save slides, the last step: every slide has arrived in staging; now the set goes into the Carousel
    folder. The quick answers are given here (this very set is already in; the design has changed; nothing
    new to make; a slide is missing). The moving itself is done by a process of its own (design.py commit),
    because it writes the kit's record, and this waits for it for up to a minute. Safe to send twice."""
    kit = arrange.kit_by_name(body.get("kit"))
    if kit is None:
        return 404, {"ok": False, "words": CANT_FIND}
    kind = kind_ok(body.get("kind"))
    if kind is None:
        return 400, {"ok": False, "why": "kind", "words": NOT_UNDERSTOOD}
    lo, hi = K(kind)["slides"]
    did, token, rev, count, one = body.get("design"), body.get("set"), body.get("rev"), body.get("count"), body.get("one")
    if (not isinstance(did, str) or not ID.fullmatch(did) or not isinstance(token, str) or not TOKEN.fullmatch(token)
            or type(rev) is not int or rev < 0 or (count is not None and (type(count) is not int or not lo <= count <= hi))
            or (one is not None and (type(one) is not int or not 1 <= one <= hi))):
        return 400, {"ok": False, "why": "commit", "words": NOT_UNDERSTOOD}
    drawn = None
    if "drawn" in body:                 # what the page drew the slides from: each photo's mark, and fonts that fell back
        drawn = drawn_ok(body.get("drawn"))
        if drawn is None:
            return 400, {"ok": False, "why": "commit", "words": NOT_UNDERSTOOD}
    d = load_design(kit, did, kind)
    if d is None:
        return 404, {"ok": False, "why": "design", "words": NO_DESIGN}
    moving = any(j["state"] == "moving" for j in _journals(kit, kind))
    if not moving and one is not None:
        # Save just this slide (hers, v27): the quick answers for one slide, then the same command with --one
        mine = _journal(kit, did, token, kind)
        if mine and mine["state"] == "done" and mine.get("one") == one:
            return _answer_for(_result("done", mine, words=_one_words(kit, mine, kind), file=mine["files"][0]["final"], slide=one), kind)
        if rev != d["rev"] or (count is not None and count != d["state"]["slides"]):
            return _answer_for(_result("problem", why="changed", words=KW(kind, ONE_WHY["changed"])), kind)
        if one > d["state"]["slides"]:
            return _answer_for(_result("problem", why="slide", words=KW(kind, ONE_WHY["slide"])), kind)
        stop = _points_stop(kit, d["state"])            # ours (kit points)
        if stop:
            return _answer_for(_result("problem", why="points", words=stop), kind)
        if drawn is not None and drawn["photos"] != photo_marks(kit, d["state"]):
            return _answer_for(_result("problem", why="photos", words=KW(kind, ONE_WHY["photos"])), kind)
        stag = staging_dir(kit, kind) / f"{did}-{token}"
        try:
            whole = kit_mod._has(stag, f"slide-{one:02d}.jpg") and slide_ok((stag / f"slide-{one:02d}.jpg").read_bytes(), kind)
        except OSError:
            whole = False
        if not whole:
            return _answer_for(_result("problem", why="missing", words=KW(kind, ONE_WHY["missing"])), kind)
        cant = cant_save(kit, d["name"], kind=kind)     # a PC only (the commit asks again, with the file's own name)
        if cant:
            return _answer_for(_result("problem", why=cant[0], words=cant[1]), kind)
    elif not moving:
        mine = _journal(kit, did, token, kind)
        if mine and mine["state"] == "done":
            return _answer_for(_result("done", mine, words=_saved_words(mine, kind)), kind)
        if rev != d["rev"] or (count is not None and count != d["state"]["slides"]):
            return _answer_for(_result("problem", why="changed", words=KW(kind, CHANGED)), kind)
        stop = _points_stop(kit, d["state"])            # ours (kit points)
        if stop:
            return _answer_for(_result("problem", why="points", words=stop), kind)
        if drawn is not None and drawn["photos"] != photo_marks(kit, d["state"]):
            return _answer_for(_result("problem", why="photos", words=KW(kind, PHOTO_NEWER)), kind)
        last = last_done(kit, did, kind)
        if last and _same_as(kit, d, last, drawn, kind):
            if _is_shown(kit, last, kind=kind):
                return _answer_for(_result("already", last, words=KW(kind, ALREADY, base=last["base"])), kind)
            # already saved, but the kit is showing other slides as its carousel: the commit below makes
            # this set the one shown again (it writes the kit's record, so it is a process of its own)
        elif not staged_ok(kit, did, token, d["state"]["slides"], kind):
            return _answer_for(_result("problem", why="missing", words=KW(kind, MISSING)), kind)
        else:
            cant = cant_save(kit, d["name"], kind=kind)     # a PC only (the commit asks again, with the name it chooses)
            if cant:
                return _answer_for(_result("problem", why=cant[0], words=cant[1]), kind)
    cmd = [sys.executable, str(HERE / "design.py"), "commit", str(kit), "--design", did, "--set", token, "--rev", str(rev)]
    if kind != CAROUSEL:
        cmd += ["--kind", kind]
    if one is not None:
        cmd += ["--one", str(one)]
    if drawn is not None:
        cmd += ["--drawn", json.dumps(drawn)]       # plain ASCII, whatever the names in the design
    # Started the way arrange.py starts its slide job (this_computer.popen_detached). A Mac: start_new_session,
    # exactly as before. A PC: no window (the page server has none of its own, and a command started from it would
    # open a black one for a moment at every Save slides) and a process group of its own; unproven on a real PC.
    try:
        arrange.HOME.mkdir(parents=True, exist_ok=True)
        p = this_computer.popen_detached(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    except OSError as e:
        arrange.log(f"the design commit could not be started: {e}")
        return _answer_for(_result("problem", why="drive", words=KW(kind, NOT_FINISHED)), kind)
    try:
        out, _ = p.communicate(timeout=COMMIT_WAIT)
    except subprocess.TimeoutExpired:
        return _answer_for(_result("problem", why="still", words=KW(kind, STILL)), kind)     # it is left to finish; the page asks again
    res = None
    for line in reversed((out or b"").decode("utf-8", "replace").splitlines()):
        if line.startswith("RESULT: "):
            try:
                res = json.loads(line[8:])
            except ValueError:
                res = None
            break
    if not isinstance(res, dict) or res.get("state") not in ("done", "already", "problem"):
        arrange.log(f"design commit for {kit.name} gave no result (exit {p.returncode}): {(out or b'')[-300:]!r}")
        # The command stopped without saying how it went. The record on the drive is what is true: if it says
        # this very set is in, it is in, and saying "couldn't finish" would not be true.
        mine = _journal(kit, did, token, kind)
        if mine and mine["state"] == "done" and mine.get("one") is not None:
            res = _result("done", mine, words=_one_words(kit, mine, kind), file=mine["files"][0]["final"], slide=mine["one"])
        elif mine and mine["state"] == "done":
            res = _result("done", mine, words=_saved_words(mine, kind))
        elif one is not None:
            res = _result("problem", why="redo", words=KW(kind, ONE_WHY["redo"]))
        else:
            res = _result("problem", why="drive", words=KW(kind, NOT_FINISHED))
    return _answer_for(res, kind)


def handle_post(handler, path, query):
    """Every POST for the designer. Whatever goes wrong, the server answers and stays up."""
    kind = CAROUSEL                     # whose words a drive's trouble is said in (a story's, once that is known)
    try:
        if path == "/design-slide":
            kind = kind_ok(_one(parse_qs(query or "", keep_blank_values=True), "kind")) or CAROUSEL
            return _post_slide(handler, query)
        if path == "/design-preview":
            kind = kind_ok(_one(parse_qs(query or "", keep_blank_values=True), "kind")) or CAROUSEL
            return _post_preview(handler, query)
        if path not in POST_PATHS:
            return handler.send_error(404)
        body = _json_body(handler, path, POST_CAP if path in ("/design", "/design-new", "/design-template")
                          else COMMIT_CAP if path == "/design-commit" else LOGO_CAP if path == "/design-logo" else SMALL_CAP)
        if body is None:
            return None
        kind = kind_ok(body.get("kind")) or CAROUSEL
        if path == "/design":
            code, out = save_from_page(body)
        elif path == "/design-new":
            code, out = _post_new(body)
        elif path == "/design-template":
            code, out = _post_template(body)
        elif path == "/design-brand":
            code, out = _post_brand(body)
        elif path == "/design-logo":
            code, out = change_logo(add=body.get("add"), remove=body.get("remove"), back=body.get("back"), w=body.get("w"), h=body.get("h"))
        elif path == "/design-font" and "lastStyle" in body:
            code, out = save_text_style(body.get("kind"), body.get("lastStyle"))    # ours (v42)
        elif path == "/design-font":
            code, out = add_font(body.get("add"))
        elif path == "/design-asked":
            code, out = _post_asked(body)
        elif path == "/design-photos":
            code, out = _post_photos(body)
        else:
            code, out = _post_commit(body)
        arrange._send_json(handler, out, code)
    except (Exception, SystemExit) as e:  # noqa: BLE001
        if isinstance(e, OSError) and e.errno in DRIVE_TROUBLE and not isinstance(e, (ConnectionError, socket.timeout)):
            # The Assistant was reached; it is the drive that would not take the change (full, locked, unplugged).
            # Said as what it is, with "why": "drive", so the page shows these words and not "trying again".
            arrange.log(f"POST {path} could not write: {e.__class__.__name__}: {str(e)[:200]}")
            words = _drive_words(path, e, kind)
            try:
                arrange._send_json(handler, {"ok": False, "why": "drive", "words": words}, 500)
            except (Exception, SystemExit):  # noqa: BLE001
                pass
            return
        arrange.log(f"POST {path} failed: {e.__class__.__name__}: {str(e)[:200]}")
        try:
            arrange._send_json(handler, {"ok": False, "words": TRY_AGAIN if isinstance(e, arrange.Busy) else arrange.trouble_words(e)}, 500)
        except (Exception, SystemExit):  # noqa: BLE001
            pass


# ---------- the commands (Claude's; these may stop with a message) ----------

def page_address(kit, did=None, kind=CAROUSEL):
    """The designer's address on the page server, which is started if it isn't running (as arrange.py does)."""
    import home
    u = home.url()
    if not u:
        return None
    base = u.rsplit("/", 1)[0]
    # Never through a proxy (this_computer.open_local, as arrange.page_address): a proxy can't see this computer's
    # own pages, so every try would fail. With no proxy set this is exactly what it was.
    for _ in range(40):                 # a server that is starting over is gone for a moment: wait for it
        try:
            if b"<title>One moment</title>" not in this_computer.open_local(base + "/home", timeout=3).read(700):
                break
        except Exception:  # noqa: BLE001
            pass
        time.sleep(0.25)
    return (f"{base}/design.html?kit={quote(kit.name)}" + (f"&kind={STORIES}" if kind == STORIES else "")
            + (f"&design={did}" if did else ""))


OPEN_NEW_STORIES = "NEW: this shoot had no stories yet. The page opens on Add stories, so they can pick how the first one starts."
OPEN_THEIRS_STORIES = "THEIRS: this shoot's stories were already here. They are as they left them."


# ---------- "Pick my story photos for <shoot>" / "Pick my carousel photos for <shoot>": the chat's side of Let my
# assistant choose (Nicole's v26 for stories, her v27 for carousels too) ----------
# The page saves the note they wrote with the set of stories or the carousel design ("ask") and gives them a line to
# paste in the chat. `note` reads the note and the frames; `fill` puts the assistant's pick into the frames. story-note
# and story-fill are the same two commands spelled for stories (--kind stories), kept so the v26 instructions still
# run as written. Choosing and ordering photos is the assistant's job (rule 11); the words on a story or a slide stay
# the photographer's, so nothing here touches a text box.

def _frames_in_order(state):
    """A layout's photo frames in the order they are filled: by slot, then left to right, then top to bottom (the
    page's own order, DesignPlan.holes; on a carousel that is slide by slide, since the slides lie left to right)."""
    fr = [b for b in state["blocks"] if b.get("type") not in NOT_FRAMES]
    return sorted(fr, key=lambda b: (b.get("slot") or 0, b["x"], b["y"], b["id"]))


def _shape_wanted(b):
    ar = b["w"] / b["h"]
    return "wide" if ar > 1.15 else "tall" if ar < 0.9 else "any"       # DesignPlan.RULES.wide and .tall


def _where(b, slides, w, kind=STORIES):
    """Which story (slide) a frame is on, in words: "story 2", or "stories 1 to 3" for a frame that lies across
    several (the first and the last it covers a real part of)."""
    one, many = ("story", "stories") if kind == STORIES else ("slide", "slides")
    eps = w * 0.02                       # a frame that only just pokes into the next one is not "across" it
    first = max(0, min(slides - 1, int(math.floor((b["x"] + eps) / w))))
    last = max(first, min(slides - 1, int(math.ceil((b["x"] + b["w"] - eps) / w)) - 1))
    return f"{one} {first + 1}" if last == first else f"{many} {first + 1} to {last + 1}"


def _ask_design(kit, did=None, kind=STORIES):
    """The set of stories, or the carousel design, a chat command is about: the one named, else the one they pressed
    Copy on, or changed, last (the line they paste names none). (design, every design of that kind)."""
    rows, stamp = arrange.sheet_rows(kit), arrange.sheet_stamp(kit)
    if not rows or not stamp:
        return None, []
    with arrange.locked(design_lock(kit)):
        if ensure_design(kit, kind) is None:
            return None, []
        designs = [_sync(kit, d, rows, stamp, kind) for d in list_designs(kit, kind)]
    designs.sort(key=lambda d: (_asked_or_changed(d), d["id"]), reverse=True)
    if did is not None:
        return next((d for d in designs if d["id"] == did), None), designs
    return designs[0], designs


def _story_set(kit, did=None):
    return _ask_design(kit, did, STORIES)


def _no_id(did, kind):
    return (f"this shoot has no set of stories with the id {did}. (design.py show --kind stories lists them.)" if kind == STORIES
            else f"this shoot has no design with the id {did}. (design.py show lists them.)")


def _fill_cmd(kind):
    return "story-fill" if kind == STORIES else "fill"


def _cant_number(kit):
    """Why a kit has no numbered list, for the chat. A kit that points says what its record says."""
    if _points(kit) is not None:
        return kit_ready.words(kit, start=False)
    return "couldn't number this shoot's photos. Are they where the kit says they are?"


def cmd_note(kit, did=None, kind=STORIES):
    """Print what the assistant picks from: their note, and the frames of the set of stories (carousel design) that
    is to be filled. Changes nothing but what opening the page would (a shoot with no stories yet gets its one empty
    set; a shoot with no carousel design yet gets its first, one photo a slide)."""
    if not arrange.sheet_rows(kit):
        if kit_mod.sheet(kit) != 0 or not arrange.sheet_rows(kit):
            if not kit_mod.list_unread(kit):        # (T46: a list that can't be read: kit.sheet has just said so, and the way on)
                say("STOP: " + _cant_number(kit))
            return 1
    deep = too_deep(kit, kind)
    if deep:
        say(f"STOP: {deep}")
        return 1
    d, designs = _ask_design(kit, did, kind)
    if d is None:
        say(f"STOP: {_no_id(did, kind)}" if did and designs else "STOP: couldn't read this shoot's numbered list. Nothing was changed.")
        return 1
    rec = kit_mod.load_rec(kit)
    st = d["state"]
    k = KINDS[kind]
    unit = KW(kind, "slide")
    units = lambda n: KW(kind, "slides") if n != 1 else unit  # noqa: E731
    what = "SET" if kind == STORIES else "DESIGN"
    things = "sets of stories" if kind == STORIES else "designs"
    say(f"{rec.get('name') or kit.name}  ({kit.name})" + ("  stories" if kind == STORIES else ""))
    if len(designs) > 1:
        say(f"This shoot has {len(designs)} {things}. The one they asked about with Copy, or changed, last is used unless you name another with --design:")
        for x in designs:
            say(f"  {x['id']}  \"{x['name']}\"  {x['state']['slides']} {units(x['state']['slides'])}" + ("  <- this one" if x["id"] == d["id"] else ""))
    say(f"{what}: \"{d['name']}\"  (--design {d['id']})  {st['slides']} {units(st['slides'])}")
    ask = d.get("ask") or ""
    if ask:
        say("THEIR NOTE (their words; follow it): " + ask.replace("\n", " / "))
    else:
        say("THEIR NOTE: none. Pick a good mix from the shoot.")
    frames = _frames_in_order(st)
    empty = [b for b in frames if b.get("n") is None]
    if not frames:
        room = k["slides"][1] - (0 if (not st["blocks"] and st["slides"] <= 1) else st["slides"])
        say(f"FRAMES: none yet. {_fill_cmd(kind)} makes one {unit} for each photo you pick, each filling its {unit} (room for {room}).")
    else:
        say(f"FRAMES: {len(frames)} ({len(empty)} empty). {_fill_cmd(kind)} puts your photos into the EMPTY frames in this order"
            + (" (--replace: into every frame, in this order):" if len(empty) < len(frames) else ":"))
        for i, b in enumerate(frames, 1):
            say(f"  {i:>2}  {_where(b, st['slides'], k['w'], kind)}  " + ("takes any photo" if _shape_wanted(b) == "any" else f"wants a {_shape_wanted(b)} photo")
                + ("" if b.get("n") is None else f"  has photo {b['n']}"))
    texts = [b for b in st["blocks"] if b.get("type") == "text"]
    if texts:
        say(f"WORDS: {len(texts)} text box{'es' if len(texts) != 1 else ''} on these {KW(kind, 'slides')}. They are the photographer's: never change, add or suggest them.")
    say(f"PHOTOS: {len(arrange.sheet_rows(kit))} in this shoot, numbered as on the kit's sheet (kit.py sheet {_arg(kit.name)}).")
    plain = is_plain(st)
    if plain:
        say(f"PLAIN: this {'set' if kind == STORIES else 'design'} is only full photos, one to a {unit} (never leave it so: Nicole, Dec 3). "
            "Lay it out with your own layouts: --layouts <file> --replace.")
    if kind == STORIES:
        say(f"LAYOUTS: ideas.py layouts --kind {_ikind(kind)} lists them. When there are no frames, or it is plain, choose layouts that make it "
            "exciting (mixed sizes, a layered or overlapping set, a photo stretched across two slides, an opener that stops the scroll, a closer) "
            f"and give them as a file: design.py {_fill_cmd(kind)} {_arg(kit.name)} --layouts <file> --design {d['id']}" + (" --replace" if plain or frames else ""))
    else:
        # ours (v40 fix): since v40 a carousel the Assistant lays out may use only full slides and Four (layout_state
        # refuses the rest), and this line still told it to choose layered, overlapping and two-slide layouts: every
        # carousel pick began with a refusal. A carousel is told what it may use; stories are told what they were.
        import ideas
        may = " and ".join('"' + x + '"' for x in ideas.OUR_CAROUSEL_LAYOUTS)
        say(f"LAYOUTS: a carousel you lay out uses only {may} (one photo to a slide, and four photos, two on top and two below): "
            "full slides with a Four now and then, an opener that stops the scroll, a closer. When there are no frames, or it is plain, "
            f"give them as a file: design.py {_fill_cmd(kind)} {_arg(kit.name)} --layouts <file> --design {d['id']}" + (" --replace" if plain or frames else ""))
    if frames and not plain:
        say(f"THEN, to fill its own frames: design.py {_fill_cmd(kind)} {_arg(kit.name)} --photos N,N,N --design {d['id']}")
    else:
        say(f"THEN: design.py {_fill_cmd(kind)} {_arg(kit.name)} --layouts <file> --design {d['id']}" + (" --replace" if frames else "")
            + "   (with --photos alone, the photos are laid out by rule, never one flat photo after another)")
    return 0


def cmd_story_note(kit, did=None):
    return cmd_note(kit, did, STORIES)


# ---------- round 9 (Nicole, Dec 3: "there's nothing exciting about any of these carousels... You just did a really
# bad job at placing it all together"): when the Assistant chooses the photos it chooses the layouts too ----------

def _ikind(kind):
    return "stories" if kind == STORIES else "carousel"


def layout_state(kind, parts, rows):
    """Claude's layouts, [{"layout": id or name, "photos": [n, ...]}, ...] in slide order, as a state of this designer
    (ideas.design_state: the same layouts, checks and words as ideas.py draft --design). ValueError(why)."""
    import ideas
    why = ideas.our_carousel_layouts(_ikind(kind), parts)     # v40 (Nicole, Dec 11): only full slides and Four
    if why:
        raise ValueError(why)
    return ideas.design_state(_ikind(kind), parts, {x["n"]: x for x in rows})


def auto_layout(kind, nums):
    """The designer's sets and single slides chosen by rule for these photos in this order (ideas.auto_design), so a
    fill the Assistant makes is never one flat photo after another. None when the rule can't take every photo."""
    import ideas
    parts = ideas.auto_design(_ikind(kind), list(nums))
    return parts if parts and sum(len(p["photos"]) for p in parts) == len(nums) else None


def is_plain(st):
    """A design that is only full photos, one to a slide (the first example, or a single post as the box made it)."""
    k = None
    fr = [b for b in (st.get("blocks") or []) if b.get("type") not in NOT_FRAMES]     # ours (v39 fix): a logo is no frame
    if not fr:
        return False
    w = max(b["w"] for b in fr)
    h = max(b["h"] for b in fr)
    return all(b["w"] == w and b["h"] == h and b["y"] == 0 and b["x"] % w == 0 for b in fr) and len({b["x"] for b in fr}) == len(fr)


def fill(kit, nums, did=None, replace=False, kind=STORIES, layouts=None):
    """Put the assistant's pick into a set's (design's) frames, in order. Returns (status, words, design).
    Safe to run twice: photos that already sit in the frames in this order are "same" and nothing is written; a
    photo that is already in the design is refused rather than put in a second time (unless replace).
    Empty frames are filled in their own order (every frame, with replace); a design with no frame at all gets one
    story (slide) for each photo, each filling it (on an empty design they become its stories, otherwise they go
    after the last one). Nothing is taken out, no text box is touched, the version before is kept beside the design,
    and the counter goes up by one so an open page sees there is something newer. The same pick again changes nothing."""
    rows, stamp = arrange.sheet_rows(kit), arrange.sheet_stamp(kit)
    if not rows or not stamp:
        return "problem", "couldn't read this shoot's numbered list. Nothing was changed.", None
    on_sheet = {x["n"] for x in rows}
    new = None
    if layouts is not None:
        # round 9: the layouts Claude chose; the photos are the layouts' own, in their order
        try:
            new = layout_state(kind, layouts, rows)
        except ValueError as e:
            return "problem", f"the layouts don't fit: {e}. Nothing was changed.", None
        given = [n for p_ in layouts for n in p_["photos"]]
        if nums and list(nums) != given:
            return "problem", "--photos and the layouts' photos differ: give the photos in the layouts only. Nothing was changed.", None
        nums = given
    if not nums:
        return "problem", "give the photos you picked: --photos 3,8,12", None
    bad = [n for n in nums if n not in on_sheet]
    if bad:
        return "problem", f"no photo numbered {', '.join(str(n) for n in bad)} in this shoot (it has {len(rows)}). Nothing was changed.", None
    twice = sorted({n for n in nums if nums.count(n) > 1})
    if twice:
        return "problem", f"photo {', '.join(str(n) for n in twice)} is in your pick more than once. Give each photo once. Nothing was changed.", None
    k = KINDS[kind]
    w, h = k["w"], k["h"]
    unit = KW(kind, "slide")
    units = KW(kind, "slides")
    with arrange.locked(design_lock(kit)):
        if ensure_design(kit, kind) is None:
            return "problem", "couldn't read this shoot's numbered list. Nothing was changed.", None
        designs = sorted(list_designs(kit, kind), key=lambda d: (_asked_or_changed(d), d["id"]), reverse=True)
        d = next((x for x in designs if x["id"] == did), None) if did is not None else designs[0]
        if d is None:
            return "problem", _no_id(did, kind), None
        d = _sync(kit, d, rows, stamp, kind)
        st = json.loads(json.dumps(d["state"]))
        frames = _frames_in_order(st)
        if new is None and not frames:
            parts = auto_layout(kind, nums)     # round 9: never one flat photo after another when the Assistant fills
            if parts is not None:
                new = layout_state(kind, parts, rows)
        if new is not None and frames and not replace:
            return "problem", (f"\"{d['name']}\" already has its frames ({len(frames)}). Fill them without --layouts, or add --replace to lay "
                               f"it out with your layouts in their place (its text boxes stay as they are). Nothing was changed."), None
        if new is not None:
            # ours (v39 fix): their words AND their logo stay, on top of the new photos, in their own order
            kept = [b for b in st["blocks"] if b.get("type") in NOT_FRAMES]
            fresh = not st["blocks"] and st["slides"] <= 1
            start = 0 if (fresh or frames) else st["slides"]
            if frames:
                st["blocks"] = list(kept)        # --replace: the photo frames give way to the layouts; words are never touched
            if start + new["slides"] > k["slides"][1]:
                holder = "a set holds" if kind == STORIES else "a carousel holds"
                return "problem", (f"{holder} up to {k['slides'][1]} {units}, and these layouts need {new['slides']}"
                                   + (f" after its {start}" if start else "") + ". Nothing was changed."), None
            if len(st["blocks"]) + len(new["blocks"]) > MAX_BLOCKS:
                return "problem", TOO_MANY_BLOCKS + " Nothing was changed.", None
            top = max([b["id"] for b in st["blocks"]] or [0])
            for i, b in enumerate(new["blocks"]):
                nb = dict(b, id=top + i + 1, slot=i + 1)
                nb["x"] = b["x"] + start * w
                st["blocks"].append(nb)
            if frames:
                st["blocks"] = st["blocks"][len(kept):] + kept
            need = max([int((b["x"] + b["w"] - 1) // w) + 1 for b in kept] or [0])
            st["slides"] = max(start + new["slides"], need if frames else 0, 1)
            if fresh and new.get("bg"):
                st["bg"] = st.get("bg") or new["bg"]
            did_what = (f"laid out {len(nums)} photo{'s' if len(nums) != 1 else ''} with "
                        + (f"{len(layouts)} layout{'s' if len(layouts) != 1 else ''}" if layouts is not None else "the designer's layouts")
                        + f" over {new['slides']} {units if new['slides'] != 1 else unit}")
            left = 0
        elif not frames:
            fresh = not st["blocks"] and st["slides"] <= 1
            start = 0 if fresh else st["slides"]
            if start + len(nums) > k["slides"][1]:
                holder = "a set holds" if kind == STORIES else "a carousel holds"
                return "problem", (f"{holder} up to {k['slides'][1]} {units}, and this one has {start}: there is room for "
                                   f"{k['slides'][1] - start} more photos, and you gave {len(nums)}. Nothing was changed."), None
            if len(st["blocks"]) + len(nums) > MAX_BLOCKS:
                return "problem", TOO_MANY_BLOCKS + " Nothing was changed.", None
            top = max([b["id"] for b in st["blocks"]] or [0])
            for i, n in enumerate(nums):
                st["blocks"].append({"id": top + i + 1, "n": n, "x": (start + i) * w, "y": 0, "w": w, "h": h, "ox": 0.5, "oy": 0.5,
                                     "zoom": 1, "slot": i + 1})
            st["slides"] = start + len(nums)
            did_what = f"made {len(nums)} {units if len(nums) != 1 else unit}, one photo each"
            left = 0
        else:
            targets = frames if replace else [b for b in frames if b.get("n") is None]
            if not replace:
                # Safe to run twice: when these photos already sit in the frames in this order, the pick was made
                # before (the first answer was lost, or cut off), and nothing is written.
                if _pick_there(frames, nums):
                    return "same", f"\"{d['name']}\" already holds exactly that pick. Nothing was changed.", d
                there = sorted({b["n"] for b in frames if b.get("n") is not None}.intersection(nums))
                if there:
                    return "problem", (f"photo {', '.join(str(n) for n in there)} {'is' if len(there) == 1 else 'are'} already in \"{d['name']}\". "
                                       "Give only photos that are not in it yet, or add --replace to put your whole pick "
                                       "into the frames in order. Nothing was changed."), None
            if not targets:
                more = "+ Add stories" if kind == STORIES else "+ Add slides, or Take the photo out on a frame,"
                return "problem", (f"every frame in \"{d['name']}\" already has a photo ({len(frames)}). Add --replace to put your "
                                   f"pick in their place, or have them press {more} for more room. Nothing was changed."), None
            if len(nums) > len(targets):
                return "problem", (f"\"{d['name']}\" has {len(targets)} {'frames' if replace else 'empty frames'} and you gave "
                                   f"{len(nums)} photos. Give {len(targets)} at the most. Nothing was changed."), None
            for b, n in zip(targets, nums):
                if b.get("n") != n:
                    b.update(n=n, ox=0.5, oy=0.5, zoom=1)
            left = len(targets) - len(nums)
            did_what = f"put {len(nums)} photo{'s' if len(nums) != 1 else ''} into its frames"
        clean, why = validate_state(st, on_sheet, kind=kind)
        if clean is None:
            return "problem", f"that pick does not fit this {'set' if kind == STORIES else 'design'} ({why}). Nothing was changed.", None
        if clean == d["state"]:
            return "same", f"\"{d['name']}\" already holds exactly that pick. Nothing was changed.", d
        old = json.loads(json.dumps(d))
        d.update(state=clean, rev=d["rev"] + 1, stamp=stamp, names=_names_for(clean, rows))
        d.pop("from", None)             # no open page has seen this layout: its next save is told there is something newer
        d.pop("dropped", None)
        d["filled_by"] = "assistant"
        _store(kit, d, old, kind)
    words = f"\"{d['name']}\": {did_what}." + (f" {left} frame{'s' if left != 1 else ''} left {'as ' + ('it was' if left == 1 else 'they were') if replace else 'empty'}." if left else "")
    return "done", words, d


def story_fill(kit, nums, did=None, replace=False):
    return fill(kit, nums, did, replace, STORIES)


def _read_layouts(text):
    """--layouts as JSON, or a file of it (a file always works, on a PC too). ValueError(why)."""
    t = str(text or "").strip()
    try:
        parts = json.loads(t) if t.startswith("[") else json.loads(Path(t).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as e:
        raise ValueError(f"couldn't read the layouts ({e.__class__.__name__}): give them as JSON, or a file of it")
    return parts


def cmd_fill(kit, photos, did=None, replace=False, kind=STORIES, layouts=None):
    try:
        nums = [int(x) for x in re.split(r"[,\s]+", str(photos or "").strip()) if x]
    except ValueError:
        say("STOP: --photos takes the photos' numbers from the kit's sheet, like 3,8,12.")
        return 2
    parts = None
    if layouts:
        try:
            parts = _read_layouts(layouts)
        except ValueError as e:
            say(f"STOP: {e}. Nothing was changed.")
            return 2
    elif not nums:
        say("STOP: give --photos 3,8,12 (into the frames) or --layouts <file> (your layouts with their photos).")
        return 2
    deep = too_deep(kit, kind)
    if deep:
        say(f"STOP: {deep}")
        return 1
    state, words, d = fill(kit, nums, did, replace, kind, parts)
    if state == "problem":
        say("STOP: " + words)
        return 1
    say(("FILLED: " if state == "done" else "SAME: ") + words)
    say(f"The version before is kept beside the {'set' if kind == STORIES else 'design'}. No words were added or changed.")
    say(f"SHOW IT: design.py open {_arg(kit.name)}{' --kind stories' if kind == STORIES else ''} --design {d['id']}   (an open page shows it by itself within a few seconds)")
    return 0


def cmd_story_fill(kit, photos, did=None, replace=False):
    return cmd_fill(kit, photos, did, replace, STORIES)


def cmd_open(kit, did=None, kind=CAROUSEL):
    listed = arrange.kit_by_name(kit.name)
    if listed is None or listed.resolve() != kit.resolve():
        say(f"STOP: \"{kit.name}\" isn't in {posts.CONTENT_NAME}, so the page can't show it.")
        return 1
    if did is None and not_a_shoot(kit_mod.load_rec(kit)):
        # (v36 fix round) the standing Single posts kit (each single post's design is opened by its own id, from the
        # Single posts page) or Your library (nothing is made in it since Dec 1): a design opened with no id would
        # be a new one belonging to no single post, filled with other posts' photos
        say("STOP: " + OPEN_NOT_A_SHOOT)
        return 1
    if arrange.single_without_photos(kit) and not kit_mod.photo_files(kit_mod.photos_dir(kit)):
        say("STOP: " + arrange.SINGLE_NO_PHOTOS)    # a single post with no photo: nothing to lay out, said plainly
        return 1
    if not arrange.sheet_rows(kit):
        if kit_mod.sheet(kit) != 0 or not arrange.sheet_rows(kit):
            if not kit_mod.list_unread(kit):        # (T46: a list that can't be read: kit.sheet has just said so, and the way on)
                say("STOP: " + _cant_number(kit))
            return 1
    got = arrange.make_previews(kit)
    # The four below are arrange.cmd_open's own, word for word, and only ever come from a PC (no Pillow yet, a kit
    # too deep in folders, copies the virus checker kept busy, a full drive). A Mac never gets them.
    if got.get("cant"):
        say(f"STOP: {got['cant']} " + ("Run this again once it is added." if got.get("cant_kind") == "addon"
                                       else "Run this again once that is done."))
        return 1
    deep = too_deep(kit, kind)
    if deep:
        say(f"STOP: {deep}")
        return 1
    kp = _points(kit)
    if kp is not None:
        # ours (kit points): a file that can't be reached is said as what it is, and it keeps nothing from opening
        words = (kp.status(kit) or {}).get("words") or ""
        if words:
            say(f"({words} The page opens all the same, from the small copies; only saving needs the photos themselves.)")
        got["missing"] = 0
    if got["missing"] or got["failed"]:
        say(f"({got['missing'] + got['failed']} of {got['of']} photos couldn't be read right now; the page will say so.)")
        if got.get("why"):
            say(f"({got['why']})")
    if got.get("later") and got.get("full"):
        say(f"({got['later']} of {got['of']} photos weren't ready yet: the drive this post kit is on is full. Once "
            "there's some room on it, opening the page again makes them.)")
    elif got.get("later"):
        say(f"({got['later']} of {got['of']} photos weren't ready yet: something on this {this_computer.COMPUTER} kept "
            "their copies busy, most often the virus checker. The page makes them when it opens.)")
    if did is not None and load_design(kit, did, kind) is None:
        say(f"STOP: this shoot has no design with the id {did}. (design.py show lists them.)")
        return 1
    had = count_designs(kit, kind)
    d = load_design(kit, did, kind) if did else ensure_design(kit, kind)
    if d is None:
        say("STOP: couldn't read this shoot's numbered list. Nothing was changed.")
        return 1
    addr = page_address(kit, d["id"], kind)
    if not addr:
        say("STOP: couldn't start the page server.")
        return 2
    if kind == STORIES:
        n, sets = len(d["state"]["blocks"]), count_designs(kit, kind)
        say((f"{sets} sets of stories for this shoot. " if sets > 1 else "")
            + f"Opening this shoot's stories, \"{d['name']}\" ({d['state']['slides']} stor{'ies' if d['state']['slides'] != 1 else 'y'}, "
            f"{n} thing{'s' if n != 1 else ''} on them).")
        say(OPEN_NEW_STORIES if not d["state"]["blocks"] and sets <= 1 else OPEN_THEIRS_STORIES)
        say(addr)
        return 0
    n = count_designs(kit)
    say(f"{n} design{'s' if n != 1 else ''} for this shoot. Opening \"{d['name']}\" ({d['state']['slides']} slides).")
    # which of the two things to tell the photographer (parts/designer.md): a design made this minute with one
    # photo on each slide, or one they have already worked on
    if had == 0 and n >= 1 and not d["state"]["blocks"]:
        say(OPEN_NEW_BLANK)             # the vault: nothing is picked until they ask, so its first design is blank
    else:
        ex = d.get("example") if had == 0 and n >= 1 and isinstance(d.get("example"), dict) else None
        if ex:
            kinds = []
            for k in ex.get("kinds") or []:
                if EXAMPLE_KINDS.get(k) and EXAMPLE_KINDS[k] not in kinds:
                    kinds.append(EXAMPLE_KINDS[k])
            line = OPEN_NEW_EXAMPLE if ex.get("looked") else OPEN_NEW_EXAMPLE_WHOLE
            k = d["state"]["slides"]
            say(line.format(n=f"{k} slide{'s' if k != 1 else ''}", kinds=", ".join(kinds), pc=this_computer.COMPUTER))
        else:
            say(OPEN_NEW if had == 0 and n >= 1 else OPEN_THEIRS)
    say(addr)
    return 0


def cmd_show(kit, kind=CAROUSEL):
    kk = K(kind)
    rec = kit_mod.load_rec(kit)
    say(f"{rec.get('name') or kit.name}  ({kit.name})" + ("  stories" if kind == STORIES else ""))
    designs = list_designs(kit, kind)
    if not designs:
        say("  No designs yet. (design.py open makes the first one.)" if kind == CAROUSEL
            else "  No stories yet. (design.py open --kind stories makes them.)")
    for d in designs:
        frames = [b for b in d["state"]["blocks"] if b.get("type") not in NOT_FRAMES]
        texts = sum(1 for b in d["state"]["blocks"] if b.get("type") == "text")
        say(f"  {d['id']}  \"{d['name']}\"  {d['state']['slides']} {KW(kind, 'slides')}, {len(frames)} photo frame{'s' if len(frames) != 1 else ''}"
            f" ({sum(1 for b in frames if b.get('n') is None)} empty), {texts} text box{'es' if texts != 1 else ''}; changed {d.get('updated')}, counter {d['rev']}")
        if d.get("ask"):
            say(f"      note for the assistant: {d['ask'].replace(chr(10), ' / ')}")
    for j in sorted(_journals(kit, kind), key=lambda j: str(j.get("at") or "")):
        what = {"done": "saved", "moving": KW(kind, "NOT FINISHED (the next Save slides, or design.py commit, finishes it)"), "undone": "put back, not saved"}[j["state"]]
        if j.get("one") is not None:
            # Save just this slide (hers, v27): one slide beside the set, nothing of the kit's record changed by it
            say(f"  {KW(kind, 'Slide')} {j['one']} on its own: \"{j['files'][0]['final']}\", from design {j['design']}, {j.get('finished') or j.get('at')}: {what}")
            continue
        say(f"  {KW(kind, 'Slides')}: \"{j['base']}\", {len(j['files'])} {KW(kind, 'slides')}, from design {j['design']}, {j.get('finished') or j.get('at')}: {what}")
    cs = rec.get(kk["rec_set"])
    if isinstance(cs, dict) and cs.get("kind") == "laid-out":
        say(KW(kind, "  The newest laid-out set is \"{base}\" ({n} slides), in the Carousel folder.", base=cs.get('base'), n=len(cs.get('files') or [])))
    held = waiting_sets(kit, kind)
    if held:
        say(KW(kind, f"  {len(held)} unfinished save{'s' if len(held) != 1 else ''} left slides waiting (hidden, never put in the Carousel folder). "
                     f"They clear themselves a day later; design.py tidy clears the ones left alone for an hour now."))
    for w in arrange.waiting():
        if w["kit"] == kit.name and w["piece"] == kk["piece"]:
            say("  Waiting for Claude: " + arrange.waiting_line(w))
    return 0


def cmd_tidy(kit, kind=CAROUSEL):
    """Clear the waiting slides of saves that were never finished and have been left alone for an hour. None
    of them was ever in the Carousel folder; a set that is on its way in is never touched."""
    before = len(waiting_sets(kit, kind))
    got = tidy(kit, STAGING_PRESSED, wait=kit_mod.SLIDES_WAIT, kind=kind)
    if got is None:
        say(KW(kind, "STOP: this shoot's slides are being changed by something else right now. Nothing was cleared. Try again in a moment."))
        return 2
    left = len(waiting_sets(kit, kind))
    say(KW(kind, f"Cleared the waiting slides of {got} unfinished save{'s' if got != 1 else ''} (none had reached the Carousel folder; nothing in it was changed)."
           if got else "Nothing to clear." if not before else "Nothing was old enough to clear."))
    if left:
        say(KW(kind, f"{left} still waiting: started within the last hour, or on the way in. Save slides works again once fewer than {STAGING_MOST} are waiting."))
    return 0


def took_by_name(words, kind=CAROUSEL):
    """Clear the line for Claude by the kit name on the line itself, even when no folder has that name any
    more (the shoot's folder was renamed after its slides were saved). Returns how many were cleared."""
    return arrange.took(words, K(kind)["piece"])


def took_for(kit, kind=CAROUSEL):
    """Clear this kit's line, and any design line left under a name no folder has any more whose shoot is
    this one (the folder was renamed after the save)."""
    piece = K(kind)["piece"]
    n = arrange.took(kit.name, piece)
    try:
        shoot = kit_mod.load_rec(kit).get("name") or kit.name
    except (OSError, ValueError):
        shoot = kit.name
    for w in arrange.waiting():
        if w["piece"] == piece and w["kit"] != kit.name and w.get("name") == shoot and arrange.kit_by_name(w["kit"]) is None:
            n += arrange.took(w["kit"], piece)
    return n


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    kinds = dict(choices=list(KINDS), default=CAROUSEL, help="carousel (the default) or stories (the stories designer)")
    o = sub.add_parser("open"); o.add_argument("words"); o.add_argument("--design"); o.add_argument("--kind", **kinds)
    sh = sub.add_parser("show"); sh.add_argument("words"); sh.add_argument("--kind", **kinds)
    c = sub.add_parser("commit"); c.add_argument("words"); c.add_argument("--design", required=True); c.add_argument("--set", required=True)
    c.add_argument("--rev", type=int, help="the design's counter when the slides were drawn; a design changed since is refused")
    c.add_argument("--drawn", help="what the page drew the slides from, as it sent it (the page server passes this on)")
    c.add_argument("--one", type=int, help="Save just this slide: only slide N (from 1), beside the design's newest set, under its own name")
    c.add_argument("--kind", **kinds)
    tk = sub.add_parser("took"); tk.add_argument("words"); tk.add_argument("--kind", **kinds)
    td = sub.add_parser("tidy"); td.add_argument("words"); td.add_argument("--kind", **kinds)
    nt = sub.add_parser("note", help="their note and the frames to fill, for a carousel (the default) or stories"); nt.add_argument("words"); nt.add_argument("--design")
    nt.add_argument("--kind", **kinds)
    fl = sub.add_parser("fill", help="the assistant's pick into the empty frames, for a carousel (the default) or stories"); fl.add_argument("words")
    fl.add_argument("--photos", default=""); fl.add_argument("--design"); fl.add_argument("--kind", **kinds)
    fl.add_argument("--replace", action="store_true", help="put the pick into every frame, in order, not only the empty ones")
    fl.add_argument("--layouts", help="round 9: your layouts with their photos, as JSON or a file: [{\"layout\": \"tp-layered\", \"photos\": [12, 3, 40, 7]}, ...]")
    sn = sub.add_parser("story-note", help="note --kind stories"); sn.add_argument("words"); sn.add_argument("--design")
    sf = sub.add_parser("story-fill", help="fill --kind stories"); sf.add_argument("words"); sf.add_argument("--photos", default=""); sf.add_argument("--design")
    sf.add_argument("--replace", action="store_true", help="put the pick into every frame, in order, not only the empty ones")
    sf.add_argument("--layouts", help="round 9: your layouts with their photos, as JSON or a file")
    a = ap.parse_args()
    # A design's or a shoot's name, in any alphabet, never stops a report on a PC. Belt and braces: importing
    # arrange (and posts, fresh, home) has already done this, so taking this line out changes no output.
    this_computer.utf8_output()
    import fresh
    fresh.announce()                       # this folder is where the Assistant's code is now (see fresh.py)

    if a.cmd == "took" and took_by_name(a.words, a.kind):     # the name on the line, whether or not a folder still has it
        say("Cleared.")
        return 0
    kit = kit_mod.find_kit(a.words)
    try:
        if a.cmd == "open":
            return cmd_open(kit, a.design, a.kind)
        if a.cmd == "show":
            return cmd_show(kit, a.kind)
        if a.cmd == "tidy":
            return cmd_tidy(kit, a.kind)
        if a.cmd in ("note", "fill", "story-note", "story-fill"):
            kind = STORIES if a.cmd.startswith("story-") else a.kind
            if a.design is not None and not ID.fullmatch(a.design):
                say("STOP: --design is the id design.py show" + (" --kind stories" if kind == STORIES else "") + " lists.")
                return 2
            return cmd_note(kit, a.design, kind) if a.cmd in ("note", "story-note") else cmd_fill(kit, a.photos, a.design, a.replace, kind, a.layouts)
        if a.cmd == "took":
            n = took_for(kit, a.kind)
            say("Cleared." if n else "Nothing was waiting for that one.")
            return 0
        if a.cmd == "commit":
            if not ID.fullmatch(a.design) or not TOKEN.fullmatch(a.set):
                say("STOP: --design and --set are the ids the page uses (design.py show lists the designs).")
                return 2
            drawn = None
            if a.drawn is not None:
                try:
                    drawn = drawn_ok(json.loads(a.drawn))
                except ValueError:
                    drawn = None
                if drawn is None:
                    say("STOP: --drawn is not what a page sends.")
                    return 2
            if a.one is not None and not 1 <= a.one <= K(a.kind)["slides"][1]:
                say("STOP: --one is a slide's number, from 1.")
                return 2
            res = commit(kit, a.design, a.set, a.rev, drawn, a.kind, a.one)
            if res["state"] == "done" and res.get("file"):
                say(KW(a.kind, "Slide {i} on its own: \"{file}\" is in the Carousel folder. Nothing was replaced, and nothing else was changed.", i=res.get('slide'), file=res['file']))
            elif res["state"] == "done":
                say(KW(a.kind, "Slides: {n} slides are in the Carousel folder, named \"{base}\". Nothing was replaced.", n=res['count'], base=res['base']))
            elif res["state"] == "already":
                say(KW(a.kind, "Slides: already saved as \"{base}\". Nothing was changed.", base=res['base']))
            else:
                say(KW(a.kind, "STOP: the slides were not saved ({why}). ", why=res.get('why')) + str(res.get('words')))
            say("RESULT: " + json.dumps(res))
            return 0 if res["state"] != "problem" else 1
    except arrange.Busy:
        say("STOP: this shoot's designs are being written by something else right now. Nothing was changed. Try again in a moment.")
        return 2
    except kit_mod.RecordUnread:
        raise                                   # its own plain line and the way on (kit._plain_stop)
    except OSError as e:
        say(f"STOP: {kit_mod._plain_os(e)}. Nothing was lost. Run this again once that is put right.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
