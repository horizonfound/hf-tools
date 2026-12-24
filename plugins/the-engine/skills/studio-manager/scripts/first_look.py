#!/usr/bin/env python3
"""The shoots section of the morning report: what came off the card as
shoots, each with a few previews, a short recap, and a name to give it.
report_page.py includes it between the numbers and the "where" card, so
there is one page, not two. Talking is the way to fill the names in (the
Claude app has the mic); the boxes are there for a spelling.

Reads _studio/groups.json (the time-gap groups and their previews) and
_studio/shoots.json (which groups Claude merged into one shoot, a recap, a
suggested name, and the folder once sorted). Names they lock in are kept
in _studio/names.json by serve_report.py and shown filled in next time.

    python3 first_look.py "<session folder>"     writes a one-line page that just opens report.html
"""
import html
import os
import re
import json
import sys
from datetime import datetime
from pathlib import Path
import this_computer  # noqa: E402  (the Mac way and the PC way of everything, in one place)
import pictures  # noqa: E402  (every small picture, on a Mac or a PC)
import clips  # noqa: E402  (which files are video, and how to say a count)
this_computer.utf8_output()

# The report's words from Nicole's notes of Nov 13 (section 2), whole where she gave a line. A {n} is a
# count in words ("two", "six"). OUR_WORDS are ours, where hers has no line: drafts for Dustin and Nicole.
WORDS = {
    # why a card that held more than one shoot is in more than one folder, when each shoot was its own day
    "why_days": "Since these were {n} days, I put them in {n} separate folders. You can name them in the boxes below.",
    "look_right": "Does everything look right? If so, add it to your editing queue.",
    "open_folder": "Open this folder",
    # (Nicole's Nov 13 line, kept for the record; not shown since Nov 23: no sneak peeks to send, no Lightroom mark)
    "peeks": ("I picked {n} photos that could be great sneak peeks to send your client. "
              "They're marked 'sneak peek' in Lightroom, if you want to do a quick edit on them."),
    "start": "Open your folder to start editing.",
    # the two lines the Back up a card screen already says in place of a dead button (her v26 home base)
    "unplugged": "This one's on {drive}. Plug it in to open it.",
    "moved": "I can't find this folder anymore. If you moved or renamed it in {files_app}, tell the Assistant where it went.",
}
OUR_WORDS = {
    # over the shoots when a folder was backed up, not a memory card (Nov 23 review)
    "in_folder": "What was in the folder",
    # the same line when the shoots were not one a day (told apart by the breaks between them and one look
    # at the pictures): never "days" when it was not days
    "why_shoots": "Since these looked like {n} different shoots, I put them in {n} separate folders. You can name them in the boxes below.",
    # sneak peeks that got no mark (a JPEG, HEIC, DNG, TIFF or PNG keeps its keywords inside the photo, which
    # the Assistant never writes into), and a shoot where only some did
    "peeks_picked": "I picked {n} photos that could be great sneak peeks to send your client.",
    "peeks_none": ("They're the ones shown here. They aren't marked in Lightroom: to mark this kind of photo "
                   "(a JPEG, for one) I'd have to write inside it, and I never change your photos."),
    "peeks_some": ("{k} of them are marked 'sneak peek' in Lightroom, if you want to do a quick edit on them. "
                   "The others are a kind of photo I'd have to write inside to mark, and I never change your photos."),
    # Since Nov 23 (Nicole: "keep sneak peek out and give the 6 photos but it can say something like a first look
    # at your shoot"): the six photos are a first look, nothing more. No keyword in Lightroom, no note to send.
    "first_look": "A first look at your shoot.",
    "first_look_eyebrow": "A first look",
    "peeks_change": "Not feeling them? Just say what you'd rather see.",   # Dustin's line of Nov 5, kept for the two buttons
    # (since Nov 22, v30: the home page has no Make posts from a shoot button any more, so the line names the four
    # photo tiles that are there; before it named that old button)
    # (since Dec 1, v35: her own words for the next step, V35["come_back"] below; this key says the same so
    # every place that reads it says hers)
    "come_back": "When your edits are done, come back to your home base to start creating your content.",
    "opening": "Opening it...",
    "not_live": "Ask the Assistant to show the report, and this will work.",
    "not_running": "The Assistant is not running right now. Ask the Assistant to show the report, then try again.",
    "no_shoot": "I couldn't find that shoot's folder.",
    # a note to the client is asked for in the chat, never written during the backup (Dustin, Nov 19): the
    # button shows the line to copy, right there. {name} is the shoot's name, as text.
    "note_button": "Write a note to my client",
    "note_how": "Copy this into the chat:",
    "note_line": "Write a note for the {name} shoot",
    "copy": "Copy",
    "copied": "Copied. Paste it in the chat.",
    "copy_cant": "I couldn't copy it for you. Select the line and copy it yourself.",
}
# Nicole's v35 (Nov 30 to Dec 1, section 7): Dustin's report design with her fixes. Her words, whole. {n} is a
# number as she writes it there ("2 different days").
V35 = {
    "two_days": "They were taken on {n} different days, so each one has its own folder.",
    "one_instead": "Put them in one folder instead",
    "one_ask": "Put both in one folder?",
    "one_yes": "Yes, put them together",
    "cancel": "Cancel",
    "one_done": "\u2713 Done. They're in one folder now.",
    "together": "They were taken on different days, and they\u2019re together in one folder.",
    "folder_name": "Folder name",
    "folder_ph": "Type a new folder name",
    "folder_saved": "\u2713 Saved. The folder is renamed.",
    "file_names": "File names",
    "rename": "Rename",
    "save": "Save",
    "files_will": "Your files will be named {example}",
    "files_saved": "\u2713 Saved. {n} files renamed.",
    "files_saved_one": "\u2713 Saved. 1 file renamed.",
    "start": "Open your folder to start editing.",
    "come_back": "When your edits are done, come back to your home base to start creating your content.",
}
# ... and ours beside them, where hers has no line (drafts for Dustin and Nicole)
OUR_V35 = {
    "two_shoots": "They looked like {n} different shoots, so each one has its own folder.",
    "one_ask_many": "Put all {n} in one folder?",
    "together_plain": "They\u2019re together in one folder.",
    # a joined-away shoot's folder that is still on the drive because something of theirs is in it: said beside
    # the Done line and on the page afterwards, so "one folder" is never said over two (review of Dec 1)
    "one_done_left": ("\u2713 Done. Your photos are in one folder now. {folders} still there, because {it} something in "
                      "it that I didn't put there. Nothing in it was touched."),
    "one_left": ("{folders} still there, because {it} something in it that I didn't put there. Your photos are not in "
                 "it any more, and nothing in it was touched."),
    "one_working": "Putting them in one folder...",
    # the check at the end of the join found files that are not the ones the backup took (R3): never "nothing was lost"
    "one_unproved_one": ("They're in one folder now, but 1 file could not be matched with the backup. "
                         "Keep your memory card as it is, and tell the Assistant."),
    "one_unproved": ("They're in one folder now, but {n} files could not be matched with the backup. "
                     "Keep your memory card as it is, and tell the Assistant."),
    "one_cant": "That didn't work just now. Tell the Assistant and it'll sort it out.",
    "one_not_live": "Ask the Assistant to show the report, and this button will work.",
    "folder_working": "Renaming the folder...",
    "folder_same": "Already called that.",
    "files_working": "Renaming your files...",
    "files_same": "Your files are already named that.",
    "files_type": "Type a name first. Letters and numbers work best.",
    "files_aria": "Name your files",
    "files_cant": "Could not reach the Assistant. Tell the Assistant the name in the chat instead.",
    "files_not_live": "Open this page through the Assistant to rename here, or just tell the Assistant the name.",
    "in_two": "Inside its folder, your photos are in {photos} and your video clips in {videos}.",
}
SHOW_PICKER = False        # True puts the Show me more grid's script back on the page (its buttons are gone since v35)
SHOW_PICKS = True          # a backup that has six first-look picks (an older one, or one made from the chat) shows them as
                           # its collage, as her screenshot 07 does; the line and the two buttons under them are gone.
                           # False: every shoot shows three previews.


def why_folders_v35(shoots, groups):
    """Her line for why a card is in several folders ("They were taken on 2 different days, so each one has its
    own folder."), used only when that is what happened (every shoot on a day of its own); any other split gets
    ours, which claims no days. "" when it is one shoot or nothing is filed yet."""
    if len(shoots) < 2 or not all(s.get("folder") for s in shoots):
        return ""
    per = [sorted({groups[g]["start"][:10] for g in s.get("groups", []) if g in groups}) for s in shoots]
    by_day = all(len(d) == 1 for d in per) and len({d[0] for d in per}) == len(shoots)
    return (V35["two_days"] if by_day else OUR_V35["two_shoots"]).format(n=len(shoots))


def together_line(shoot, groups):
    """For a backup whose shoots were put in one folder (join_shoots keeps the joined-away shoots under "joined"):
    her line when its groups span more than one day, ours when they do not. "" for a shoot nothing was joined into."""
    if not shoot.get("joined"):
        return ""
    days = {groups[g]["start"][:10] for g in shoot.get("groups", []) if g in groups}
    return V35["together"] if len(days) > 1 else OUR_V35["together_plain"]


def join_left(studio):
    """The folders of shoots that were joined away and are STILL on the drive, because something the Assistant did
    not put there is in them (join_shoots keeps them under "left" in its log). By name only, as the drive lists
    them now; [] when there are none, when the drive is unplugged, or when nothing was joined."""
    try:
        log = json.loads((Path(studio) / "join-log.json").read_text(encoding="utf-8"))
        from where import locate
        root, _ = locate(studio)
        there = set(os.listdir(root))
    except Exception:  # noqa: BLE001  (nothing to say is the safe answer)
        return []
    out = []
    for entry in log.get("joins") or []:
        for f in (entry.get("left") or []) if isinstance(entry, dict) else []:
            if isinstance(f, str) and f in there and (Path(root) / f).is_dir() and f not in out:
                out.append(f)
    return out


def left_words(folders, key="one_left"):
    """The line for those folders ("Shoot 2_07-13-26 is still there, because it has something in it ...")."""
    names = folders[0] if len(folders) == 1 else ", ".join(folders[:-1]) + " and " + folders[-1]
    one = len(folders) == 1
    return OUR_V35[key].format(folders=names + (" is" if one else " are"), it="it has" if one else "each has")


def file_base(name):
    """What the File names box starts with: the shoot's name the way a file can carry it (rename_shoot.file_base)."""
    try:
        import rename_shoot
        return rename_shoot.file_base(name)
    except Exception:  # noqa: BLE001  (the box then starts empty)
        return ""


NUMBER_WORDS = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve")


def count_word(n):
    """A small count in words, as a person writes it in a sentence ("two days"); past twelve, the number."""
    return NUMBER_WORDS[n] if 0 <= n < len(NUMBER_WORDS) else f"{n:,}"


def why_folders(shoots, groups):
    """The line that says why a card is in several folders, or "" when it is one shoot or nothing is filed yet.
    Nicole's line speaks of days, so it is used only when that is what happened: every shoot on one day of its
    own. Any other split (two shoots in one day, a shoot across midnight) gets the line that claims no days."""
    if len(shoots) < 2 or not all(s.get("folder") for s in shoots):
        return ""
    per = [sorted({groups[g]["start"][:10] for g in s.get("groups", []) if g in groups}) for s in shoots]
    by_day = all(len(d) == 1 for d in per) and len({d[0] for d in per}) == len(shoots)
    return (WORDS["why_days"] if by_day else OUR_WORDS["why_shoots"]).format(n=count_word(len(shoots)))


PEEKS_ARE_MARKED = False   # True brings back the Nov 13 words about sneak peeks and the Lightroom keyword
NOTE_BUTTON = False        # True brings back "Write a note to my client" on each shoot (taken out Nov 23)
NOTE_CARD = False          # True shows a note an older backup had written, as a card under its shoot (taken out Nov 23;
                           # the note itself stays in the backup's records, and `client_note.py show` still prints it)


def peeks_words(n, marked):
    """What the sneak peeks are for, true to this shoot: n picks, of which `marked` are a kind of photo that gets
    the 'sneak peek' keyword beside it. All of them: Nicole's line. None (JPEG shooters) or some: said so."""
    if not PEEKS_ARE_MARKED:
        return OUR_WORDS["first_look"]
    if marked >= n:
        return WORDS["peeks"].format(n=count_word(n))
    first = OUR_WORDS["peeks_picked"].format(n=count_word(n))
    if marked <= 0:
        return first + " " + OUR_WORDS["peeks_none"]
    return first + " " + OUR_WORDS["peeks_some"].format(k=count_word(marked).capitalize())


def peeks_line(n, marked, tail=""):
    """peeks_words as the page shows it: the first sentence in bold, the rest plain, then `tail` (the line that
    leads into Pick again and Show me more, where those buttons are)."""
    e = html.escape
    first, _, rest = peeks_words(n, marked).partition(". ")
    first = first.rstrip(".")
    return f"<b>{e(first)}.</b>" + (" " + e(rest) if rest else "") + (" " + e(tail) if tail else "")


def closing_html(photos=True, wrap=True):
    """The next step, said once under the shoots: open the folder and start editing, and (when there are photos)
    where to come back to when the edits are done. In place of the old chat line about a reel. wrap=False inside
    the shoots section, which is already as wide as the page's column."""
    e = html.escape
    line = ("<p class='next-step'><b>" + e(V35["start"]) + "</b>" + (" " + e(V35["come_back"]) if photos else "") + "</p>")
    return f"<div class='wrap'>{line}</div>" if wrap else line


CSS = """
.talk{display:grid;grid-template-columns:auto 1fr;gap:1.1rem;align-items:center;background:var(--sun-l);border-radius:var(--r);padding:1.3rem 1.5rem;margin:1.8rem 0 0}
.talk .mic{width:54px;height:54px;border-radius:50%;background:var(--coral);color:#fff;display:grid;place-items:center;flex:none}
.talk .mic svg{width:24px;height:24px}
.talk h3{font:600 18px/1.25 var(--sans);letter-spacing:-.015em;margin-bottom:.25rem}
.talk p{color:var(--ink-2);font-size:15px}
.talk .eg{font:400 17px/1.4 var(--sans);color:var(--ink);margin-top:.35rem}
.shoots-head{display:grid;gap:.5rem;padding-top:clamp(2rem,4vw,3rem)}
.shoots-head .h2{font:600 clamp(28px,3.6vw,44px)/1.05 var(--sans);letter-spacing:-.03em;text-wrap:balance}
.shoots{display:grid;gap:1.5rem;padding:1.6rem 0 1rem}
.shoot{display:grid;gap:clamp(.8rem,1.6vw,1.1rem);background:var(--paper);border-radius:var(--r);padding:clamp(1.2rem,2.6vw,2rem)}
.shoot .top{display:grid;grid-template-columns:1.05fr 1fr;gap:clamp(1.2rem,3vw,2.4rem);align-items:center}
.shoot:nth-child(even) .top{grid-template-columns:1fr 1.05fr}
.shoot:nth-child(even) .gal{order:2}
.gal{display:grid;gap:1.2rem;align-content:start}.gal .peeks-line{padding:0 .3rem}
.pics.six{grid-template-columns:repeat(3,1fr);grid-template-rows:repeat(3,1fr);aspect-ratio:1/1.05;gap:.6rem}
.pics.six .ph:first-child{grid-row:1/3;grid-column:1/3}
.shoot:nth-child(even) .pics.six .ph:first-child{grid-column:2/4}
.more{display:grid;gap:.6rem}
.more .row{display:grid;grid-template-columns:repeat(5,1fr);gap:clamp(.6rem,1.6vw,1.1rem);padding:.6rem 0 .4rem;align-items:end}
.more .ph{border-radius:18px;overflow:hidden;aspect-ratio:4/5;background:var(--sand-l);transform:rotate(var(--rot,0deg));transition:transform .6s var(--ease),box-shadow .6s var(--ease)}
.more .ph:nth-child(2n){margin-bottom:1.1rem}
.more .ph:hover{transform:rotate(0) translateY(-6px);box-shadow:var(--shadow);z-index:1}
.more img{width:100%;height:100%;object-fit:cover;display:block}
.more .line{font-size:14px;color:var(--ink-2);margin:0}.more .line b{color:var(--ink)}
.shoot .note{margin:0}
.peeks-line{font-size:14px;color:var(--ink-2);margin:0;line-height:1.5}.peeks-line b{color:var(--ink)}
@media(max-width:900px){.pics.six{aspect-ratio:auto}}
.pics{position:relative;display:grid;grid-template-columns:1.35fr 1fr;grid-template-rows:1fr 1fr;gap:.7rem;aspect-ratio:5/4}
.pics .ph{border-radius:20px;overflow:hidden;background:var(--sand-l);transform:rotate(var(--rot,0deg));transition:transform .6s var(--ease),box-shadow .6s var(--ease)}
.pics .ph:first-child{grid-row:1/3}
.pics .ph:hover{transform:rotate(0) translateY(-6px);box-shadow:var(--shadow);z-index:1}
.pics img{width:100%;height:100%;object-fit:cover}
.pics .chip{z-index:2}
.pics .ph.clip{position:relative}
.pics .ph.clip::after{content:'';position:absolute;left:50%;top:50%;width:56px;height:56px;margin:-28px 0 0 -28px;border-radius:50%;background:rgba(20,22,28,.55);pointer-events:none}
.pics .ph.clip::before{content:'';position:absolute;left:50%;top:50%;z-index:1;margin:-11px 0 0 -7px;border-style:solid;border-width:11px 0 11px 18px;border-color:transparent transparent transparent #fff;pointer-events:none}
.pics .ph.clip{cursor:pointer}
.clips-row{display:flex;flex-wrap:wrap;align-items:baseline;gap:.4rem 1rem;padding:0 .3rem;font:500 14.5px/1.4 var(--sans)}
.clips-row .all-clips{color:var(--coral-2,#b9542f);font-weight:600;background:none;border:0;padding:0;cursor:pointer;font:inherit;font-weight:600;text-decoration:underline;text-underline-offset:3px}
.clips-row .clips-hint{color:var(--soft,#7a7067)}
.clips-row .clips-state{flex-basis:100%;color:var(--ink);min-height:1.2em}
.shoot .novid{display:grid;place-items:center;text-align:center;aspect-ratio:5/4;border-radius:20px;background:var(--sand-l);color:var(--soft,#7a7067);font:500 15px/1.4 var(--sans);padding:1.5rem;position:relative}
.copy{display:grid;gap:.9rem}
.copy .n{font:600 40px/1 var(--sans);letter-spacing:-.03em;font-variant-numeric:tabular-nums;color:var(--coral-2)}
.copy .meta{display:flex;flex-wrap:wrap;gap:.45rem}
.tag{font:500 12px/1 var(--sans);padding:.5rem .8rem;border-radius:999px;background:var(--cream)}
.tag.sun{background:var(--sun-l)}.tag.ocean{background:var(--ocean-l)}
.recap{font-size:16.5px;line-height:1.55;color:var(--ink-2);max-width:32em;text-wrap:pretty}
.name{display:grid;gap:.45rem}
.name label{font:600 11px/1.3 var(--sans);letter-spacing:.14em;text-transform:uppercase;color:var(--coral-2)}
.name .field{position:relative;display:flex;gap:.6rem;align-items:stretch}
.name .field input{flex:1;min-width:0}
.name .go{flex:none;border:0;border-radius:18px;padding:0 1.3rem;background:var(--coral);color:#fff;font:600 16px/1 var(--sans);cursor:pointer;box-shadow:0 10px 24px -18px rgba(240,127,90,.9);transition:transform .3s var(--ease),opacity .3s}
.name .go:hover{transform:translateY(-1px)}
.name .go:disabled{opacity:.45;cursor:default;transform:none}
.name .state{font-size:13px;color:var(--ink-2);min-height:1.2em}.name .state.on{color:var(--ink)}.name .state.bad{color:#b4472e}
.name .pen{position:absolute;left:1.05rem;top:50%;transform:translateY(-50%);color:var(--coral);font-size:20px;pointer-events:none}
.name input{text-overflow:ellipsis;font:600 clamp(17px,1.7vw,21px)/1.2 var(--sans);letter-spacing:-.01em;color:var(--ink);background:var(--paper);border:2px dashed var(--coral);border-radius:18px;padding:.75rem 1rem .75rem 2.9rem;width:100%;outline:none;cursor:text;box-shadow:0 10px 24px -18px rgba(240,127,90,.8);transition:border-color .3s,background .3s,box-shadow .3s}
.name input:hover{background:var(--sun-l)}
.name input:focus{border-style:solid;border-color:var(--coral);background:var(--paper);box-shadow:0 0 0 4px rgba(240,127,90,.18)}
.name input::placeholder{color:#9AA0AB;font-weight:400;font-style:italic;font-family:var(--sans);font-size:.72em;letter-spacing:0}
.name input.hint::placeholder{color:#B9BEC8;font-weight:600;font-style:normal;font-size:1em;letter-spacing:-.02em}
.name small{color:var(--ink-2);font-size:13px}.name small b{color:var(--ink);font-weight:600}
.queue{display:flex;flex-wrap:wrap;align-items:center;gap:.6rem .8rem;margin-top:.9rem;font-size:14px;color:var(--ink-2)}
.queue .add{font:600 14px/1 var(--sans);padding:.7rem 1.1rem;border-radius:999px;border:1.5px solid var(--coral);background:transparent;color:var(--coral-2);cursor:pointer;transition:background .2s,color .2s}
.queue .add:hover{background:var(--coral);color:#fff}
.queue .queued b{color:var(--ink)}
.queue .q-ask{display:block;width:100%;font:500 14.5px/1.45 var(--sans);color:var(--ink)}
.note-ask{display:flex;flex-wrap:wrap;align-items:center;gap:.5rem .8rem;margin-top:.7rem;font-size:14px;color:var(--ink-2)}
.note-ask .note-open{font:500 13.5px var(--sans);background:none;border:0;color:var(--ink-2);cursor:pointer;text-decoration:underline;text-underline-offset:3px;padding:0}
.note-ask .note-open:hover{color:var(--coral-2)}
.note-ask .note-how{display:flex;flex-wrap:wrap;align-items:center;gap:.45rem .6rem;flex-basis:100%}
.note-ask .note-how[hidden]{display:none}
.note-ask .how-q{font:600 13px/1.3 var(--sans);color:var(--ink)}
.copy-row{display:inline-flex;flex-wrap:wrap;align-items:center;gap:.45rem .6rem;max-width:100%}
.copy-text{font:500 14px/1.4 var(--sans);color:var(--ink);background:var(--sun-l);border-radius:12px;padding:.45rem .75rem;user-select:all;-webkit-user-select:all;overflow-wrap:anywhere}
.copy-line{font:600 13px/1 var(--sans);padding:.55rem .9rem;border-radius:999px;border:1.5px solid var(--ink);background:var(--paper);color:var(--ink);cursor:pointer}
.copy-line:hover{background:var(--ink);color:var(--paper)}
.copy-said{font-size:13px;color:var(--ink-2)}
.open-row{display:flex;flex-wrap:wrap;align-items:center;gap:.5rem .8rem;margin-top:.2rem}
.open-row .open-shoot{font:600 14px/1 var(--sans);padding:.7rem 1.1rem;border-radius:999px;border:1.5px solid var(--ink);background:var(--paper);color:var(--ink);cursor:pointer;transition:background .2s,color .2s}
.open-row .open-shoot:hover{background:var(--ink);color:var(--paper)}
.open-row .open-state{flex-basis:100%;font-size:13px;color:var(--ink);min-height:1.2em;overflow-wrap:anywhere}
.queue .change,.queue .never{font:500 13px var(--sans);background:none;border:0;color:var(--ink-2);cursor:pointer;text-decoration:underline;text-underline-offset:3px;padding:0}
.queue .change:hover,.queue .never:hover{color:var(--coral-2)}
.queue .queued{display:block;width:100%}
.queue .show-queue{display:inline-flex;align-items:center;gap:.35rem;font:600 12.5px/1 var(--sans);color:var(--coral-2);text-decoration:none;margin:.7rem 0 0;padding:.42rem .75rem;border:1.5px solid rgba(212,100,63,.45);border-radius:999px;white-space:nowrap;transition:background .2s,color .2s,border-color .2s}
.queue .show-queue:hover{background:var(--coral);border-color:var(--coral);color:#fff}
.queue .pick{display:inline-flex;flex-wrap:wrap;align-items:center;gap:.6rem;background:var(--sun-l);border-radius:16px;padding:.55rem .8rem;animation:pop .4s var(--ease)}
.queue .pick[hidden]{display:none}
.queue .pick label{display:inline-flex;align-items:center;gap:.45rem;font:600 13px/1 var(--sans);color:var(--ink-2)}
.queue input[type=date]{font:500 14px var(--sans);border:1.5px solid var(--ink);border-radius:999px;padding:.4rem .8rem;background:var(--paper);color:var(--ink)}
.queue .save{font:600 13px/1 var(--sans);padding:.55rem .9rem;border-radius:999px;border:1.5px solid var(--coral);background:var(--coral);color:#fff;cursor:pointer}
.queue .save:disabled{opacity:.4;cursor:default}
.queue .qstate{font-size:13px;min-height:1.2em}.queue .qstate.bad{color:#b4472e}
@keyframes pop{from{opacity:0;transform:translateY(-6px)}to{opacity:1;transform:none}}
.peeks-wrap{display:grid;gap:.6rem;padding:0 .3rem}.peeks-act{display:flex;gap:.5rem;flex-wrap:wrap}
.pk{font:600 13px/1 var(--sans);padding:.5rem .9rem;border-radius:999px;border:1.5px solid var(--ink);background:var(--paper);color:var(--ink);cursor:pointer}
.pk.send,.pk.use{background:var(--coral);border-color:var(--coral);color:#fff}.pk:disabled{opacity:.4;cursor:default}
.peeks-ask{display:flex;flex-wrap:wrap;gap:.5rem;align-items:center;background:var(--sun-l);border-radius:16px;padding:.6rem .8rem;animation:pop .4s var(--ease)}.peeks-ask[hidden]{display:none}
.peeks-ask input{flex:1 1 16em;font:500 14px var(--sans);border:1.5px solid var(--sand);border-radius:10px;padding:.5rem .7rem;background:var(--paper)}
.peeks-more{background:var(--sun-l);border-radius:16px;padding:.8rem;animation:pop .4s var(--ease)}.peeks-more[hidden]{display:none}
.peeks-more .hint{margin:0 0 .6rem;font-size:13px;color:var(--ink-2)}
.peeks-more .cands{display:grid;grid-template-columns:repeat(auto-fill,minmax(110px,1fr));gap:.5rem}
.peeks-more .cand{position:relative;border-radius:10px;overflow:hidden;aspect-ratio:1;background:var(--sand-l);cursor:pointer;outline:3px solid transparent;transition:outline-color .2s}
.peeks-more .cand img{width:100%;height:100%;object-fit:cover;display:block}
.peeks-more .cand.on{outline-color:var(--coral)}.peeks-more .cand .k{position:absolute;top:.35rem;left:.35rem;min-width:1.4rem;height:1.4rem;border-radius:999px;background:var(--coral);color:#fff;font:700 12px/1.4rem var(--sans);text-align:center;display:none;padding:0 .3rem}
.peeks-more .cand.on .k{display:block}
.peeks-more .cand .now{position:absolute;left:.35rem;bottom:.35rem;font:600 10.5px/1 var(--sans);letter-spacing:.01em;background:rgba(31,36,48,.78);color:#fff;padding:4px 7px;border-radius:999px;pointer-events:none}
.peeks-more .cand{transition:outline-color .2s,opacity .25s}.peeks-more .cands.full .cand:not(.on){opacity:.42}
.peeks-more .pfoot .n.warn{color:var(--coral-2);font-weight:600}.peeks-more .pk[hidden]{display:none}
.peeks-more .pfoot{display:flex;flex-wrap:wrap;gap:.5rem;align-items:center;margin-top:.7rem;font-size:13px;color:var(--ink-2)}
.peeks-more .hint b{color:var(--ink)}
.peeks-more .slots{display:grid;grid-template-columns:repeat(3,1fr);gap:.5rem;margin:.1rem 0 1rem}
.peeks-more .slot{position:relative;aspect-ratio:1;border-radius:12px;background:rgba(255,255,255,.6);outline:2px dashed rgba(31,36,48,.22);outline-offset:-2px;display:grid;place-items:center;transition:transform .15s}
.peeks-more .slot .cand{position:absolute;inset:0;aspect-ratio:auto;border-radius:12px}
.peeks-more .slot>.k{position:absolute;top:.35rem;left:.35rem;min-width:1.4rem;height:1.4rem;border-radius:999px;background:rgba(31,36,48,.45);color:#fff;font:700 12px/1.4rem var(--sans);text-align:center;padding:0 .3rem}
.peeks-more .slot .empty{font-size:12.5px;line-height:1.3;color:var(--ink-2);text-align:center;padding:1.2rem .6rem 0}
.peeks-more .slot.over{outline:3px solid #E9B93B;outline-offset:2px;transform:scale(.95)}
.peeks-more .cand{cursor:grab;touch-action:none;user-select:none;-webkit-user-select:none;outline:0}
.peeks-more .cand img{pointer-events:none;-webkit-user-drag:none}
.peeks-more .cand .k{display:block}
.peeks-more .cand.dragging{opacity:.28}
.peeks-more .cand:hover{box-shadow:0 0 0 3px var(--coral)}
.peeks-more .cands{grid-template-columns:repeat(auto-fill,minmax(128px,1fr));border-radius:12px;max-height:60vh;overflow:auto;padding:3px}
.peeks-more .cands.over{outline:2px dashed var(--coral);outline-offset:3px}
.peeks-more .plabel{margin:0 0 .5rem;font:600 12.5px/1.2 var(--sans);color:var(--ink);display:flex;gap:.5rem;align-items:center;flex-wrap:wrap}
.peeks-more .plabel .c{font-weight:400;color:var(--ink-2)}
.peeks-more .lk{margin-left:auto;border:0;background:none;padding:0;font:600 12.5px/1.2 var(--sans);color:var(--coral-2);text-decoration:underline;cursor:pointer}
body.pk-drag,body.pk-drag *{cursor:grabbing!important}
.pk-lift{position:fixed;left:0;top:0;z-index:9999;pointer-events:none;border-radius:12px;overflow:hidden;box-shadow:0 0 0 3px #fff,0 24px 48px -12px rgba(31,36,48,.55)}
.pk-lift img{width:100%;height:100%;object-fit:cover;display:block}
.pkbig{position:fixed;inset:0;z-index:9998;background:rgba(20,22,28,.84);display:none;place-items:center;padding:3vh 6vw}
.pkbig.on{display:grid}
.pkbig .box{position:relative;display:grid;gap:.8rem;justify-items:center}
.pkbig img{max-width:min(88vw,900px);max-height:72vh;border-radius:14px;display:block;background:#222}
.pkbig .acts{display:flex;flex-wrap:wrap;gap:.4rem;align-items:center;justify-content:center;color:#fff;font:500 14px/1.2 var(--sans)}
.pkbig .acts .sep{margin-left:.7rem;opacity:.75}
.pkbig .pk{background:#fff;border-color:#fff}
.pkbig .pk.spot{min-width:2.3rem;padding:.5rem 0}
.pkbig .pk.spot.cur{background:var(--coral);border-color:var(--coral);color:#fff;opacity:1}
.pkbig .pk.out{margin-left:.7rem;background:transparent;color:#fff}
.pkbig .x,.pkbig .nav{position:absolute;border:0;background:rgba(255,255,255,.94);color:#1F2430;width:2.5rem;height:2.5rem;border-radius:999px;font-size:1.5rem;line-height:1;cursor:pointer}
.pkbig .x{top:-.9rem;right:-.9rem}.pkbig .nav{top:calc(36vh - 1.25rem)}.pkbig .prev{left:-3.2rem}.pkbig .next{right:-3.2rem}
.peeks-more .cand .now{white-space:nowrap}
@media(max-width:700px){.pkbig .prev{left:-.6rem}.pkbig .next{right:-.6rem}}
.peeks-state{font-size:13px;color:var(--ink-2);min-height:1.2em;margin:0}.peeks-state.bad{color:#b4472e}.peeks-state.on{color:var(--ink)}
.save{display:flex;flex-wrap:wrap;align-items:center;gap:1rem;padding:1.2rem 0 .6rem}
.btn{display:inline-flex;align-items:center;gap:1.1rem;padding:.7rem .7rem .7rem 1.9rem;border-radius:999px;background:var(--coral);color:#fff;font:600 22px/1 var(--sans);letter-spacing:-.01em;border:1.5px solid var(--coral);cursor:pointer;box-shadow:0 18px 36px -20px rgba(240,127,90,.9);transition:transform .35s var(--ease),box-shadow .35s var(--ease)}
.btn:hover{transform:translateY(-2px);box-shadow:var(--shadow)}
.btn .arr{width:48px;height:48px;border-radius:50%;background:var(--paper);color:var(--coral);display:grid;place-items:center;font-size:22px}
.toast{font-size:14px;color:var(--ink-2);min-height:1.2em}
.undo{font-size:13px;color:var(--ink-2);max-width:40em;margin-bottom:1.5rem}
@media(max-width:900px){.shoot .top,.shoot:nth-child(even) .top{grid-template-columns:1fr}.shoot:nth-child(even) .pics{order:0}.talk{grid-template-columns:1fr}.more .row{grid-template-columns:repeat(3,1fr)}}
@media(max-width:600px){.more .row{grid-template-columns:repeat(2,1fr)}}
"""
# v35: the two-folders-or-one line and the File names box, in the report's own look (look.py's colours and font)
CSS += """
.shoots-head .h2{text-wrap:initial}.shoots-head .lede{max-width:none}
.together{display:flex;gap:12px;align-items:center;flex-wrap:wrap;margin:.4rem 0 0;font-size:15px}
.together [hidden]{display:none}
.tg-pill{font:600 14px/1 var(--sans);border-radius:999px;padding:11px 17px;cursor:pointer;border:1.5px solid var(--ink);background:var(--paper);color:var(--ink);white-space:nowrap}
.tg-pill:hover{background:var(--ink);color:#fff}
.tg-pill.coral{background:var(--coral);border-color:var(--coral);color:#fff;box-shadow:0 14px 28px -18px rgba(240,127,90,.9)}
.tg-pill.coral:hover{background:var(--coral-2);border-color:var(--coral-2)}
.tg-pill:disabled{opacity:.45;cursor:default}
.tg-ask{display:inline-flex;gap:10px;align-items:center;flex-wrap:wrap}
.tg-state{font-size:14.5px;color:var(--ink-2)}.tg-state.ok,.fl-state.ok,.name .state.ok{color:#2f7d57;font-weight:600}.tg-state.bad,.fl-state.bad{color:#b4472e}
.fl-link{background:none;border:0;padding:0;font:600 14px/1 var(--sans);text-decoration:underline;text-underline-offset:3px;cursor:pointer;color:var(--ink)}
.files{display:grid;gap:6px}
.files [hidden]{display:none}
.fl-lab{display:block;font:600 11px/1.3 var(--sans);letter-spacing:.14em;text-transform:uppercase;color:var(--coral-2)}
.fl-val{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
.fl-val code{font:500 15px/1.3 var(--sans);background:var(--sun-l);padding:6px 10px;border-radius:10px;overflow-wrap:anywhere}
.fl-ed{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.fl-ed input{flex:1;min-width:190px;font:500 17px/1.2 var(--sans);padding:11px 14px;border:1.5px solid var(--coral);border-radius:14px;background:#fff;color:var(--ink);outline:0}
.fl-note{margin:0;font-size:13.5px;color:var(--ink-2);overflow-wrap:anywhere}.fl-state{min-height:1.2em}
.name small.in-two{display:block}
"""
# the next-step line's look, on its own so the shoot's page (several cards) can wear it too
NEXT_CSS = """
.next-step{font:400 16.5px/1.55 var(--sans);color:var(--ink-2);background:var(--sun-l);border-radius:var(--r);padding:1.1rem 1.4rem;margin:.4rem 0 1.6rem;text-wrap:pretty}
.next-step b{color:var(--ink);font-weight:600}
"""
CSS += NEXT_CSS
CSS += """
/* v41: step 3, Ready to edit? (under the shoots, after the report's steps 1 and 2) */
.e3{background:var(--paper);border-radius:22px;box-shadow:0 18px 40px -30px rgba(31,36,48,.45);padding:18px 24px;margin:.6rem 0 1.6rem;display:grid;grid-template-columns:minmax(0,1fr) auto;gap:14px 20px;align-items:center}
.e3[data-many='1']{grid-template-columns:1fr}
.e3step{display:grid;grid-template-columns:34px minmax(0,1fr);gap:16px;align-items:center}
.e3n{width:30px;height:30px;border-radius:50%;background:var(--coral);color:#fff;display:grid;place-items:center;font:700 14px/1 var(--sans)}
.e3t b{display:block;font:600 19px/1.25 var(--sans);margin-bottom:4px;color:var(--ink)}
.e3t b.e3done{color:#2f7d57}
.e3t span{display:block;font-size:14px;color:var(--ink-2);line-height:1.45}
.e3t .e3bridge{margin-top:6px;color:var(--ink)}.e3t .e3bridge[hidden]{display:none}
.e3rows{display:grid;gap:10px;max-width:360px;justify-self:end}
.e3[data-many='1'] .e3rows{max-width:none;justify-self:stretch}
.e3 .qstate:not(.bad){display:none}
.e3row .queue{justify-content:flex-end;text-align:right}
.e3[data-many='1'] .e3row .queue{justify-content:flex-start;text-align:left}
.e3[data-many='1'] .e3rows{padding-left:50px}
.e3row{display:flex;flex-wrap:wrap;gap:8px 10px;align-items:center;justify-content:flex-end}
.e3[data-many='1'] .e3row{justify-content:flex-start;border-top:1px solid var(--line);padding-top:10px}
.e3name{font:600 15px var(--sans);margin-right:auto}
.e3row .queue{display:flex;flex-wrap:wrap;gap:8px;align-items:center;width:auto;margin:0}
.e3row .queue .queued{display:inline;width:auto;font-size:14px}
.e3row .queue .qstate:empty{display:none}
.e3row .open-row{margin:0}.e3row .open-row .open-state{flex-basis:auto}.e3row .open-row .open-state:empty{display:none}
@media (max-width:640px){.e3{grid-template-columns:1fr}.e3rows{padding-left:50px;max-width:none;justify-self:stretch}.e3row,.e3row .queue{justify-content:flex-start;text-align:left}}
"""

PICKER = r"""<script>
// "Show me more" (Dustin, Nov 5, third pass). Your six sit in numbered spots, in order. Drag one to move it,
// drag a photo from below onto a spot to swap it in, drag one out to empty its spot. Click any photo to see it
// big; from there it can be put in a spot or taken out without dragging at all.
window.peekPicker=function(more,id,d,say){
 if(more._ac)more._ac.abort();if(more._big)more._big.remove();
 const ac=more._ac=new AbortController(),sig={signal:ac.signal};
 const E=(t,c,h)=>{const e=document.createElement(t);if(c)e.className=c;if(h!=null)e.innerHTML=h;return e;};
 let photos=d.photos.slice(),by={};const index=()=>{by={};photos.forEach(p=>{by[p.n]=p;});};index();
 const start=(d.picked||[]).filter(n=>by[n]).slice(0,6);while(start.length<6)start.push(null);
 let slots=start.slice(),showingAll=!d.from_shortlist;
 const pool=()=>photos.filter(p=>!slots.includes(p.n));
 const changed=()=>slots.join()!==start.join();
 more.innerHTML='';
 const hint=E('p','hint'),row=E('div','slots'),lab=E('p','plabel'),grid=E('div','cands'),foot=E('div','pfoot');
 hint.innerHTML='<b>Your six, in order.</b> Drag one to move it. Drag a photo from below onto a spot to swap it in. Click any photo to see it big.';
 foot.innerHTML='<button class="pk use" type="button">Use these</button><button class="pk reset" type="button">Put it back the way it was</button><button class="pk cancel2" type="button">Never mind</button><span class="n"></span>';
 more.append(hint,row,lab,grid,foot);
 const tile=(n,k)=>{const t=E('div','cand');t.dataset.n=n;t.innerHTML='<img src="'+by[n].preview+'" alt="" draggable="false">'+(k?'<span class="k">'+k+'</span>':'')+(k===1?'<span class="now">the big one</span>':'');return t;};
 function draw(){
  row.innerHTML='';
  slots.forEach((n,i)=>{const s=E('div','slot');s.dataset.i=i;if(n!=null)s.appendChild(tile(n,i+1));else s.innerHTML='<span class="k">'+(i+1)+'</span><span class="empty">Drag a photo here</span>';row.appendChild(s);});
  grid.innerHTML='';pool().forEach(p=>grid.appendChild(tile(p.n,0)));
  const extra=d.moments&&d.moments>photos.length&&!showingAll;
  lab.innerHTML=(showingAll?'Every moment from this shoot':'The others I narrowed it to')+' <span class="c">'+pool().length+'</span>'+(extra?'<button class="lk all" type="button">See every moment ('+d.moments+')</button>':'');
  const a=lab.querySelector('.all');if(a)a.addEventListener('click',loadAll);
  const empty=slots.indexOf(null),nn=foot.querySelector('.n');
  nn.textContent=empty>=0?'Spot '+(empty+1)+' is empty. Drag a photo into it.':(changed()?'Happy with these? Press Use these.':'These are the six on the report now.');
  foot.querySelector('.use').disabled=empty>=0||!changed();foot.querySelector('.reset').hidden=!changed();
 }
 async function loadAll(){
  try{const r=await fetch('peeks-more?shoot='+encodeURIComponent(id)+'&all=1',{cache:'no-store'});if(!r.ok)throw 0;const x=await r.json();photos=x.photos;index();showingAll=true;draw();}
  catch(e){foot.querySelector('.n').textContent='Could not load them all right now.';}}
 // photo n into spot i: from below, whatever was there goes back below; from another spot, the two trade places
 function put(n,i){const j=slots.indexOf(n);if(j===i)return;if(j>=0){slots[j]=slots[i];slots[i]=n;}else slots[i]=n;draw();}
 function takeOut(n){const j=slots.indexOf(n);if(j>=0){slots[j]=null;draw();}}

 // dragging, drawn by the page itself (the app's pane and the browser's own drag do not get along)
 let dg=null;
 const clearMarks=()=>{row.querySelectorAll('.over').forEach(o=>o.classList.remove('over'));grid.classList.remove('over');};
 more.addEventListener('pointerdown',e=>{const t=e.target.closest('.cand');if(!t||e.button)return;dg={t,n:+t.dataset.n,x:e.clientX,y:e.clientY,on:false,to:null};e.preventDefault();},sig);
 document.addEventListener('pointermove',e=>{if(!dg)return;
  if(!dg.on){if(Math.hypot(e.clientX-dg.x,e.clientY-dg.y)<7)return;dg.on=true;const r=dg.t.getBoundingClientRect();dg.ox=dg.x-r.left;dg.oy=dg.y-r.top;
   dg.lift=E('div','pk-lift','<img src="'+by[dg.n].preview+'" alt="">');dg.lift.style.width=r.width+'px';dg.lift.style.height=r.height+'px';document.body.appendChild(dg.lift);
   dg.t.classList.add('dragging');document.body.classList.add('pk-drag');}
  dg.lift.style.transform='translate('+(e.clientX-dg.ox)+'px,'+(e.clientY-dg.oy)+'px) scale(1.06)';
  const u=document.elementFromPoint(e.clientX,e.clientY),s=u&&u.closest('.slot'),g=u&&u.closest('.cands'),from=slots.indexOf(dg.n);
  clearMarks();dg.to=null;
  if(s&&row.contains(s)&&+s.dataset.i!==from){s.classList.add('over');dg.to=+s.dataset.i;}
  else if(g===grid&&from>=0){grid.classList.add('over');dg.to='out';}
 },sig);
 const drop=cancel=>{if(!dg)return;const x=dg;dg=null;document.body.classList.remove('pk-drag');clearMarks();
  if(!x.on){if(!cancel)openBig(x.n);return;}
  x.lift.remove();x.t.classList.remove('dragging');
  if(cancel||x.to==null)return;if(x.to==='out')takeOut(x.n);else put(x.n,x.to);};
 document.addEventListener('pointerup',()=>drop(false),sig);
 document.addEventListener('pointercancel',()=>drop(true),sig);
 window.addEventListener('blur',()=>drop(true),sig);

 // seeing one big, and moving it without dragging
 const big=more._big=E('div','pkbig','<div class="box"><button class="x" type="button" aria-label="Close">&#215;</button><button class="nav prev" type="button" aria-label="Previous">&#8249;</button><img alt=""><button class="nav next" type="button" aria-label="Next">&#8250;</button><div class="acts"></div></div>');
 document.body.appendChild(big);
 let at=null;
 const order=()=>slots.filter(n=>n!=null).concat(pool().map(p=>p.n));
 const spots=cur=>[0,1,2,3,4,5].map(k=>'<button class="pk spot'+(k===cur?' cur':'')+'" type="button" data-k="'+k+'"'+(k===cur?' disabled':'')+'>'+(k+1)+'</button>').join('');
 const closeBig=()=>big.classList.remove('on');
 function openBig(n){at=n;const i=slots.indexOf(n);big.querySelector('img').src=by[n].preview;
  big.querySelector('.acts').innerHTML=i>=0
   ?'<span>Number '+(i+1)+' of your six'+(i===0?', the big one':'')+'.</span><span class="sep">Move it to spot</span>'+spots(i)+'<button class="pk out" type="button">Take it out</button>'
   :'<span>Not one of your six.</span><span class="sep">Put it in spot</span>'+spots(-1);
  big.classList.add('on');}
 big.addEventListener('click',e=>{const b=e.target.closest('button');
  if(!b){if(e.target===big)closeBig();return;}
  if(b.classList.contains('x'))closeBig();
  else if(b.classList.contains('nav')){const o=order(),i=o.indexOf(at);openBig(o[(i+(b.classList.contains('next')?1:-1)+o.length)%o.length]);}
  else if(b.classList.contains('out')){takeOut(at);openBig(at);}
  else if(b.classList.contains('spot')){put(at,+b.dataset.k);openBig(at);}});
 document.addEventListener('keydown',e=>{if(!big.classList.contains('on'))return;
  if(e.key==='Escape'){e.stopPropagation();closeBig();}else if(e.key==='ArrowRight')big.querySelector('.next').click();else if(e.key==='ArrowLeft')big.querySelector('.prev').click();},sig);

 foot.querySelector('.reset').addEventListener('click',()=>{slots=start.slice();draw();});
 foot.querySelector('.cancel2').addEventListener('click',()=>{closeBig();more.hidden=true;});
 foot.querySelector('.use').addEventListener('click',async()=>{
  try{const r=await fetch('peeks-choose',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({shoot:id,nums:slots})});if(!r.ok)throw 0;
   closeBig();more.hidden=true;say('Saving your picks...','on');
   const t=setInterval(async()=>{try{const q=await fetch('picks-status',{cache:'no-store'});const all=await q.json();const s2=all[id];if(!s2)return;say(s2.line,s2.state==='problem'?'bad':'on');
    if(s2.state==='done'||s2.state==='problem'){clearInterval(t);if(s2.state==='done')setTimeout(()=>location.reload(),1200);}}catch(e){}},1200);}
  catch(e){say('Could not reach the Assistant. Tell the Assistant in the chat instead.','bad');}});
 draw();
};
</script>"""

SCRIPT = """<script>
(()=>{
const OPEN_WORDS=__OPEN_WORDS__;
const V=__V35__;
const live=location.protocol.startsWith('http');
const stateEl=id=>document.querySelector('[data-for="'+id+'"]');
// what a rename did is said right under the box it was asked in, and stays there when the report reloads itself
function show(id,st){const el=stateEl(id);if(!el)return;const files=id.indexOf('files:')===0;
 el.textContent=st.line||'';el.className=(files?'fl-note fl-state':'state')+(st.state==='problem'?' bad':(st.state==='done'?(st.ok?' ok':' on'):''));
 const busy=(st.state==='queued'||st.state==='running');
 if(files){const w=el.closest('.files');if(w){w.querySelectorAll('button').forEach(b=>{b.disabled=busy});}}
 else{const b=document.querySelector('.go[data-shoot="'+id+'"]');if(b)b.disabled=busy;}}
async function rename(id){const inp=document.getElementById(id);const name=inp.value.trim()||(inp.dataset.was||'').trim();
 if(name){inp.value=name;inp.dataset.was=name;inp.placeholder=inp.dataset.hint||inp.placeholder;inp.classList.remove('hint');inp.blur();}
 if(!name){show(id,{state:'problem',line:'Type a name first.'});return;}
 if(!live){show(id,{state:'problem',line:V.files_not_live});return;}
 try{const r=await fetch('rename',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({shoot:id,name})});
  if(!r.ok)throw 0;show(id,{state:'queued',line:V.folder_working});poll();}
 catch(e){show(id,{state:'problem',line:V.files_cant});}}
let timer=null;
async function poll(){if(timer)return;timer=setInterval(async()=>{try{const r=await fetch('rename-status',{cache:'no-store'});const st=await r.json();let busy=false;
 for(const id in st){show(id,st[id]);if(st[id].state==='queued'||st[id].state==='running')busy=true;}
 if(!busy){clearInterval(timer);timer=null;}}catch(e){}},1500);}
document.querySelectorAll('.name .go').forEach(b=>{b.addEventListener('mousedown',ev=>ev.preventDefault());b.addEventListener('click',()=>rename(b.dataset.shoot));});
document.querySelectorAll('.name input').forEach(i=>{i.addEventListener('keydown',ev=>{if(ev.key==='Enter'){ev.preventDefault();rename(i.id);}});
 // click in: the box clears and the current name waits underneath in grey; type to replace it, click away to keep it (Dustin, Oct 28)
 i.addEventListener('focus',()=>{if(i.value){i.dataset.was=i.value;if(i.dataset.hint===undefined)i.dataset.hint=i.placeholder;i.placeholder=i.value;i.value='';i.classList.add('hint');}});
 // click away without pressing Rename (or Enter): back to the name it had, typed or not. Only Rename makes a name stick.
 i.addEventListener('blur',ev=>{if(ev.relatedTarget&&ev.relatedTarget.dataset&&ev.relatedTarget.dataset.shoot===i.id)return;
  if(i.dataset.was!==undefined){i.value=i.dataset.was;i.placeholder=i.dataset.hint||'';i.classList.remove('hint');}});});
// File names (Nicole, v35): one example of how this shoot's files are named, and a Rename link that opens a box with
// its own Save and Cancel. What they will be called is shown as they type; nothing is renamed until Save.
const fileBase=v=>{let b=(v||'').normalize('NFKD').replace(/[̀-ͯ]/g,'').replace(/[^A-Za-z0-9_-]+/g,'-');
 const trim=x=>x.replace(/^[-_]+|[-_]+$/g,'');return trim(trim(b).slice(0,60));};
document.querySelectorAll('.files').forEach(w=>{
 const id=w.dataset.shoot,suf=w.dataset.suffix||'',val=w.querySelector('.fl-val'),ed=w.querySelector('.fl-ed'),inp=ed.querySelector('input'),
  pv=w.querySelector('.fl-pv'),st=w.querySelector('.fl-state');
 const draw=()=>{const b=fileBase(inp.value);pv.textContent=b?V.files_will.replace('{example}',b+'_0001'+suf):V.files_type;};
 const open=on=>{val.hidden=on;ed.hidden=!on;pv.hidden=!on;if(on){st.textContent='';st.className='fl-note fl-state';inp.value=inp.dataset.start||'';draw();inp.focus();inp.select();}};
 const save=async()=>{const b=fileBase(inp.value);if(!b){draw();inp.focus();return;}
  if(!live){open(false);show('files:'+id,{state:'problem',line:V.files_not_live});return;}
  try{const r=await fetch('rename-files',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({shoot:id,name:inp.value})});
   if(!r.ok)throw 0;open(false);show('files:'+id,{state:'queued',line:V.files_working});poll();}
  catch(e){open(false);show('files:'+id,{state:'problem',line:V.files_cant});}};
 w.querySelector('.fl-open').addEventListener('click',()=>open(true));
 w.querySelector('.fl-cancel').addEventListener('click',()=>open(false));
 w.querySelector('.fl-save').addEventListener('click',save);
 inp.addEventListener('input',draw);
 inp.addEventListener('keydown',ev=>{if(ev.key==='Enter'){ev.preventDefault();save();}if(ev.key==='Escape'){ev.preventDefault();open(false);}});
});
// Two folders or one (Nicole, v35): "Put them in one folder instead" asks first, then the Assistant puts every shoot
// of this backup in one folder (join_shoots.py); what happened, or why not, is said right beside the button.
(()=>{const t=document.getElementById('together');if(!t)return;
 const open=t.querySelector('.tg-open'),ask=t.querySelector('.tg-ask'),st=t.querySelector('.tg-state');let jt=null;
 const say=(line,cls)=>{st.textContent=line||'';st.className='tg-state'+(cls?' '+cls:'');};
 const showJoin=j=>{if(!j||!j.state||j.state==='none')return false;const busy=(j.state==='queued'||j.state==='running');
  say(j.line,j.state==='done'?'ok':(j.state==='problem'?'bad':''));
  if(open){open.hidden=busy||j.state==='done';open.disabled=busy;}if(ask)ask.hidden=true;return busy;};
 const watch=()=>{clearTimeout(jt);jt=setTimeout(async()=>{try{const r=await fetch('join-status',{cache:'no-store'});if(showJoin(await r.json()))watch();}catch(e){watch();}},1200);};
 if(open){open.addEventListener('click',()=>{if(!live){say(V.one_not_live,'bad');return;}say('');open.hidden=true;ask.hidden=false;});
  t.querySelector('.tg-no').addEventListener('click',()=>{ask.hidden=true;open.hidden=false;});
  t.querySelector('.tg-yes').addEventListener('click',async()=>{ask.hidden=true;say(V.one_working);
   try{const r=await fetch('join-all',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});const j=await r.json();
    if(!r.ok||!j.ok){say(j.words||V.one_cant,'bad');open.hidden=false;return;}watch();}
   catch(e){say(V.one_cant,'bad');open.hidden=false;}});}
 if(live)fetch('join-status',{cache:'no-store'}).then(r=>r.json()).then(j=>{if(showJoin(j))watch();}).catch(()=>{});
})();
if(live)poll();
// the editing queue button: a calendar opens right there, they pick a date, it saves (Dustin, Oct 28)
function niceDate(iso){const d=new Date(iso+'T12:00:00');return d.toLocaleDateString('en-US',{weekday:'short',month:'short',day:'numeric'})}
// "Show my editing queue": ask the Assistant for the queue page's address (it starts the page if it isn't up) and open it
async function wireShow(a,st){if(!a)return;a.addEventListener('click',async ev=>{ev.preventDefault();
  if(!location.protocol.startsWith('http')){st.textContent='Ask the Assistant to show your editing queue.';st.className='qstate bad';return;}
  try{const r=await fetch('queue-url',{cache:'no-store'});const d=await r.json();if(!d.url)throw 0;(window.top||window).location.href=d.url;}
  catch(e){st.textContent='Could not open the queue page. Ask the Assistant to show your editing queue.';st.className='qstate bad';}});}
document.querySelectorAll('.queue .show-queue').forEach(a=>wireShow(a,a.closest('.queue').querySelector('.qstate')));
document.querySelectorAll('.queue').forEach(q=>{
 const id=q.dataset.shoot,pick=q.querySelector('.pick'),inp=q.querySelector('input'),save=q.querySelector('.save'),st=q.querySelector('.qstate');
 const open=()=>{pick.hidden=false;const a=q.querySelector('.add');if(a)a.hidden=true;inp.focus();try{inp.showPicker()}catch(e){}};
 const close=()=>{pick.hidden=true;const a=q.querySelector('.add');if(a)a.hidden=false;};
 q.querySelectorAll('.add,.change').forEach(b=>b.addEventListener('click',open));
 q.querySelector('.never').addEventListener('click',close);
 inp.addEventListener('input',()=>{save.disabled=!inp.value});
 save.addEventListener('click',async()=>{if(!inp.value)return;
  if(!location.protocol.startsWith('http')){st.textContent='Open this page through the Assistant to add it, or just tell the Assistant.';st.className='qstate bad';return;}
  save.disabled=true;
  try{const r=await fetch('queue',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({shoot:id,due:inp.value})});
   if(!r.ok)throw 0;const d=await r.json();
   const was=q.querySelector('.queued');if(was)was.remove();const a=q.querySelector('.add');if(a)a.remove();const k=q.querySelector('.q-ask');if(k)k.remove();
   pick.hidden=true;
   const span=document.createElement('span');span.className='queued';span.innerHTML='In your editing queue, due <b>'+niceDate(d.due)+'</b>. <button class="change" type="button">Change the date</button> <a class="show-queue" href="#">Show my editing queue <span aria-hidden="true">↗</span></a>';
   q.insertBefore(span,pick);span.querySelector('.change').addEventListener('click',open);wireShow(span.querySelector('.show-queue'),st);
   st.textContent=d.words||'';st.className='qstate';q.dataset.due=d.due||'';if(window.E3_SAVED)window.E3_SAVED();}
  catch(e){st.textContent='Could not add it. Tell the Assistant instead.';st.className='qstate bad';save.disabled=false;}});
});
// v41: step 3's heading follows the queue: every shoot in it, and it says what comes next
window.E3_SAVED=function(){const box=document.getElementById('edit3'),wd=document.getElementById('e3-words');if(!box||!wd)return;
 const W=JSON.parse(wd.textContent),qs=[...box.querySelectorAll('.queue')];if(!qs.length||!qs.every(q=>q.querySelector('.queued')))return;
 const t=document.getElementById('e3t'),many=box.dataset.many==='1',b=t.querySelector('.e3bridge');
 const head=document.createElement('b');head.className='e3done';
 const due=qs[0].dataset.due,name=(document.querySelector("input[name='"+qs[0].dataset.shoot+"']")||{}).value||'';
 head.textContent=many||!due||!name?W.done_many:W.done_one.replace('{name}',name).replace('{due}',niceDate(due));
 const sp=document.createElement('span');sp.textContent=W.go;
 [...t.children].forEach(c=>{if(c!==b)c.remove();});t.insertBefore(sp,b);t.insertBefore(head,sp);if(b)b.hidden=false;};
// "Open this folder" on each shoot (Nicole, Nov 13): the report's server opens that shoot's own folder, worked out
// from the backup's records by the shoot's id (the page never has a place on the drive), and what happened is
// said right under the button.
document.querySelectorAll('.open-row').forEach(row=>{const b=row.querySelector('.open-shoot'),st=row.querySelector('.open-state');
 b.addEventListener('click',async()=>{
  if(!live){st.textContent=OPEN_WORDS.not_live;return;}
  st.textContent=OPEN_WORDS.opening;
  try{const r=await fetch('open-shoot?shoot='+encodeURIComponent(row.dataset.shoot),{cache:'no-store'});if(!r.ok)throw 0;const j=await r.json();st.textContent=j.words||(j.ok?'':OPEN_WORDS.no_shoot);}
  catch(e){st.textContent=OPEN_WORDS.not_running;}});});
})();
</script>"""

MIC = ("<svg viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'>"
       "<rect x='9' y='3' width='6' height='11' rx='3'/><path d='M5 11a7 7 0 0 0 14 0M12 18v3M8 21h8'/></svg>")
ROTS = [-2.5, 2, -1.5]


def day(iso):
    return this_computer.strftime(datetime.fromisoformat(iso), "%A, %B %-d, %Y")



_CAMERA = {}


def camera_stems(studio):
    """{a photo's place now: the name the camera gave it, without its ending}, from the index (which keeps each
    photo's place on the card beside where it is now). A picture made for the report is named for the camera's
    name, so a photo is found again by it whatever its file has been renamed to since (v35: File names Rename
    gives Smith_0001.CR2, with no camera name inside). Read once per records folder and build."""
    key = str(studio)
    try:
        stamp = (studio / "index.json").stat().st_mtime_ns
    except OSError:
        return {}
    if _CAMERA.get(key, (None,))[0] != stamp:
        try:
            photos = json.loads((studio / "index.json").read_text(encoding="utf-8")).get("photos", [])
        except (OSError, ValueError, AttributeError):
            photos = []
        _CAMERA[key] = (stamp, {p["file"]: Path(p.get("original") or p["file"]).stem for p in photos if isinstance(p, dict) and p.get("file")})
    return _CAMERA[key][1]


def came_as(studio, f, stem):
    """Is `f` the photo or clip a picture named for `stem` was made from? By its file name (the camera's name is
    in it, or is it), or by the name the camera gave it, from the records."""
    return Path(f).stem.endswith(stem) or camera_stems(studio).get(f, "\0").endswith(stem)


def big_preview(studio, g, p):
    """A sharp copy (2000 px) of a group preview for the report's click-to-enlarge view, made once from
    the photo itself into groups/big/ (the Mac's own sips; on a PC the JPEG the camera stored in the RAW,
    which for a few cameras is smaller than 2000 px). Returns the path to use, or None when the photo is
    not reachable (drive unplugged) or cannot be read here: the page then just shows the small preview bigger."""
    big = studio / "groups" / "big" / p
    if big.exists():
        return f"groups/big/{p}"
    stem = p[:-4].split("_", 1)[-1]  # "g01_062422_2111.jpg" -> "062422_2111", the camera's name kept in the file name
    try:
        from where import locate
        root, _ = locate(studio)
    except Exception:  # noqa: BLE001
        return None
    src = next((root / f for f in g.get("files", []) if came_as(studio, f, stem)), None)
    if not src or not src.is_file():
        return None
    if not pictures.ready()[0]:
        return None
    big.parent.mkdir(parents=True, exist_ok=True)
    return f"groups/big/{p}" if pictures.make_jpeg(src, big, 2000, 82) else None


def clip_stills(studio, g, most=3):
    """For a group of nothing but video clips that has no pictures yet (a backup made before clips got stills, or
    one whose stills could not be made at the time): a still from up to `most` of its clips, made once into
    groups/ and found again by name after that. Fills g["previews"] and g["clip_previews"] for this page only;
    the records are not rewritten. Nothing when the drive is unplugged or on a PC (no stills there yet)."""
    files = g.get("files", [])
    if g.get("previews") or not files or not all(clips.is_clip(f) for f in files):
        return
    try:
        from where import locate
        root, _ = locate(studio)
    except Exception:  # noqa: BLE001
        return
    if len(files) > most:
        step = (len(files) - 1) / (most - 1)
        files = [files[round(i * step)] for i in range(most)]
    made = []
    for f in files:
        stem = Path(f).stem
        m = re.match(r"^.+?_\d{4}_(.+)$", stem)   # the camera's own name, so a rename finds the same still again
        cam = camera_stems(studio).get(f)          # ... from the records, whatever the file is called now (v35)
        name = f"{g['id']}_{cam or (m.group(1) if m else stem)}.jpg"
        if (studio / "groups" / name).exists() or ((root / f).is_file() and clips.still(root / f, studio / "groups" / name)):
            made.append(name)
    clips.borrow_turns(studio / "groups", made)   # a still with nobody in it stands the way its neighbour does
    g["previews"], g["clip_previews"] = made, list(made)


def peek_picture(studio, shoot_id, file):
    """Where the first-look picture of one pick is (N8, v26 drive safety: rename_shoot.peek_picture, which asks
    sneak_peeks.preview_path when it is there)."""
    from rename_shoot import peek_picture as find
    return find(studio, shoot_id, file)


def peeks_by_shoot(studio):
    """{shoot id: [previews, by their place inside sneak-peeks/]} of the sneak peeks that have a preview, in the order they were picked."""
    out = {}
    pj = studio / "sneak-peeks.json"
    if not pj.exists() and (studio / "picks.json").exists():
        pj = studio / "picks.json"
    if not pj.exists():
        return out
    try:
        picks = json.loads(pj.read_text(encoding="utf-8")).get("picks", [])
    except ValueError:
        return out
    for pk in picks:
        pic = peek_picture(studio, pk.get("shoot"), pk["file"])
        if pic.exists():
            out.setdefault(pk.get("shoot", ""), []).append(pic.relative_to(studio / "sneak-peeks").as_posix())
    return out


def copy_row(line, W=None):
    """A line to copy into the chat, with its Copy button and what the press did right beside it. The line is
    text only (a shoot's name with <b> or quotes in it stays text). COPY_SCRIPT does the copying."""
    e = html.escape
    W = W or OUR_WORDS
    return (f"<span class='copy-row'><span class='copy-text'>{e(line)}</span>"
            f"<button type='button' class='copy-line' data-copied='{e(W['copied'])}' data-cant='{e(W['copy_cant'])}'>{e(W['copy'])}</button>"
            "<span class='copy-said' role='status' aria-live='polite'></span></span>")


# One listener for every Copy button of this kind on the page, and for "Write a note to my client" (which only
# shows its line). The app's pane refuses the newer clipboard call and honours the older one from a click
# (checked Oct 30), so the older one is tried first. On the page once, however many scripts carry it.
COPY_SCRIPT = """<script>
(function(){
  if(window.__copyLine) return; window.__copyLine=true;
  document.addEventListener('click',function(ev){
    var t=ev.target&&ev.target.closest?ev.target:null; if(!t) return;
    var o=t.closest('.note-open');
    if(o){ var how=o.parentNode.querySelector('.note-how'); if(how) how.hidden=!how.hidden; return; }
    var b=t.closest('.copy-line'); if(!b) return;
    var row=b.closest('.copy-row'), text=row.querySelector('.copy-text').textContent, said=row.querySelector('.copy-said'), ok=false;
    function tell(good){ said.textContent=good?b.dataset.copied:b.dataset.cant; }
    var ta=document.createElement('textarea'); ta.value=text; ta.setAttribute('readonly','');
    ta.style.position='fixed'; ta.style.top='0'; ta.style.opacity='0'; document.body.appendChild(ta); ta.select();
    try{ ok=document.execCommand('copy'); }catch(e){ ok=false; }
    document.body.removeChild(ta);
    if(ok) tell(true);
    else if(navigator.clipboard&&navigator.clipboard.writeText) navigator.clipboard.writeText(text).then(function(){ tell(true); },function(){ tell(false); });
    else tell(false);
  });
})();
</script>"""


def note_card(note):
    """The note to the client as a card with Copy buttons; None when there is nothing to show."""
    e = html.escape
    if not note or not (note.get("body") or note.get("to")):
        return None
    # the label sits above the box, in the report's coral, a touch larger than an eyebrow (Dustin, Oct 28)
    out = ["<div class='note-wrap'><span class='eyebrow note-label'>Note to your client</span>", "<article class='note'>"]
    out.append("<div class='to'>" + (f"<span>To {e(note['to'])}</span>" if note.get("to") else "<span>[Name] still to fill in</span>") + "</div>")
    if note.get("body"):
        if note.get("subject"):
            out.append(f"<div class='subj'>{e(note['subject'])}</div>")
        out.append(f"<pre class='body'>{e(note['body'].rstrip())}</pre>")
        out.append("<div class='row'><button class='copy' data-what='body'>Copy the note</button>"
                   + ("<button class='copy sub' data-what='subject'>Copy the subject</button>" if note.get("subject") else "")
                   + "<span class='did'></span></div>")
    else:
        out.append("<p class='empty'>Not written yet. Say “write the note for this one” and it'll be here.</p>")
    out.append("</article></div>")
    return "\n".join(out)


def tally(gs):
    """(photos, clips) in these groups. Older records have no count of clips, so the files are counted."""
    photos = clips_ = 0
    for g in gs:
        if "photos" in g and "clips" in g:
            photos, clips_ = photos + g["photos"], clips_ + g["clips"]
        else:
            a, b = clips.count(g.get("files", []))
            photos, clips_ = photos + a, clips_ + b
    return photos, clips_


# A click on a clip's still plays the clip in the computer's own video player; "See all N video clips" opens their
# folder. Both ask the report's server (a page cannot open a file itself), and what happened is said right under the
# pictures. Opened as a plain file, with no server, the line says how to get there instead.
CLIPS_SCRIPT = """<script>(()=>{
const say=(row,m)=>{const t=row&&row.querySelector('.clips-state');if(t)t.textContent=m||''};
const rowOf=id=>document.querySelector(".clips-row[data-shoot='"+id+"']");
const ask=async(row,url)=>{
 if(!location.protocol.startsWith('http')){say(row,'Ask the Assistant to show the report, and this will work.');return}
 try{const r=await fetch(url,{cache:'no-store'});const j=await r.json();say(row,j.words||(j.ok?'':'Could not open it.'))}
 catch(e){say(row,'The Assistant is not running right now. Ask the Assistant to show the report, then try again.')}};
document.querySelectorAll('.ph.clip[data-play]').forEach(p=>{
 const go=()=>{const row=rowOf(p.dataset.shoot);say(row,'Opening it...');ask(row,'play?file='+encodeURIComponent(p.dataset.play))};
 p.addEventListener('click',go);p.addEventListener('keydown',ev=>{if(ev.key==='Enter'||ev.key===' '){ev.preventDefault();go()}})});
document.querySelectorAll('.clips-row .all-clips').forEach(b=>b.addEventListener('click',()=>{
 const row=b.closest('.clips-row');say(row,'Opening the folder...');ask(row,'open-clips?shoot='+encodeURIComponent(row.dataset.shoot))}));
})();</script>"""


def nice_date(iso):
    d = datetime.fromisoformat(iso)
    return d.strftime("%a, %b ") + str(d.day)


def both_folders(s, groups):
    """True when this shoot's photos and clips were filed in Photos and Videos inside its folder."""
    want = {clips.PHOTOS_FOLDER, clips.VIDEOS_FOLDER}
    seen = {Path(f).parts[1] for g in s.get("groups", []) if g in groups for f in groups[g].get("files", []) if len(Path(f).parts) > 2}
    return want <= seen


def today_iso():
    return datetime.now().date().isoformat()


def peek_marks(studio):
    """{shoot id: how many of its sneak peeks (those with a preview) are a kind of photo that gets the 'sneak
    peek' keyword in a small file beside it}. A JPEG, HEIC, DNG, TIFF or PNG gets none (sneak_peeks.py never
    writes into a photo), so Lightroom shows no mark on it and the report must not say it does."""
    try:
        from sneak_peeks import NO_SIDECAR
    except Exception:  # noqa: BLE001
        NO_SIDECAR = {".jpg", ".jpeg", ".heic", ".heif", ".dng", ".tif", ".tiff", ".png"}
    out = {}
    pj = studio / "sneak-peeks.json"
    if not pj.exists() and (studio / "picks.json").exists():
        pj = studio / "picks.json"
    try:
        picks = json.loads(pj.read_text(encoding="utf-8")).get("picks", [])
    except (OSError, ValueError):
        return out
    shown = {}
    for pk in picks:
        f, sid = Path(str(pk.get("file", ""))), pk.get("shoot", "")
        if not peek_picture(studio, sid, f).exists():
            continue
        shown[sid] = shown.get(sid, 0) + 1
        if shown[sid] <= 6 and f.suffix.lower() not in NO_SIDECAR:   # the report shows the first six
            out[sid] = out.get(sid, 0) + 1
    return out


# v41 (Nicole, Dec 14, her approved mock-up "ready to edit (Dec 14)"): after the card steps 1 and 2 and the shoots,
# step 3, "Ready to edit?", is the one place to add each shoot to the editing queue and open its folder. Once added,
# it says where the path goes next: the editing queue offers to make the posts when the shoot is delivered.
STEP3 = True
E3 = {
    "q": "Ready to edit?",
    "p": "Add it to your editing queue so you don't miss its due date, then open the folder and start.",
    "p_many": "Add each shoot to your editing queue so you don't miss its due date, then open its folder and start.",
    "done_one": "\u2713 {name} is in your editing queue, due {due}.",
    "done_one_nodate": "\u2713 {name} is in your editing queue.",
    "no_date": "In your editing queue, no due date yet.",
    "add_date": "Add a due date",
    "done_many": "\u2713 Your shoots are in your editing queue.",
    "go": "Open the folder and start editing whenever you're ready.",
    "bridge": "When you've delivered it, tick it off in your editing queue, and it'll offer to make your posts.",
    "bridge_many": "When you've delivered a shoot, tick it off in your editing queue, and it'll offer to make its posts.",
    "add": "Add to my editing queue",
    "open_it": "Open the folder",      # (not "open": tools/check_pc.py reads that as the Mac's open command)
    "see": "See my editing queue",
    "change": "Change the date",
}


def step3_html(rows):
    """Step 3 under the shoots: rows are (shoot id, its name, filed in a folder, due date or None). The queue and
    folder buttons keep their classes and data-shoot, so the page's script works them as it always has."""
    e = html.escape
    many = len(rows) > 1
    all_in = bool(rows) and all(r[3] is not None for r in rows)
    if all_in:
        one = (E3["done_one"].format(name=rows[0][1], due=nice_date(rows[0][3])) if rows[0][3] else E3["done_one_nodate"].format(name=rows[0][1]))
        head = (f"<b class='e3done'>{e(E3['done_many'] if many else one)}</b>"
                f"<span>{e(E3['go'])}</span>")
    else:
        head = f"<b>{e(E3['q'])}</b><span>{e(E3['p_many'] if many else E3['p'])}</span>"
    bridge = f"<span class='e3bridge'{'' if all_in else ' hidden'}>{e(E3['bridge_many'] if many else E3['bridge'])}</span>"
    lines = []
    for sid, name, filed, due in rows:
        q = (f"<div class='queue' data-shoot='{e(sid)}'>"
             + (f"<span class='queued'>In your editing queue, due <b>{e(nice_date(due))}</b>. <button class='change' type='button'>{e(E3['change'])}</button> "
                f"<a class='show-queue' href='#'>{e(E3['see'])} <span aria-hidden='true'>↗</span></a></span>" if due
                else f"<span class='queued'>{e(E3['no_date'])} <button class='change' type='button'>{e(E3['add_date'])}</button> "
                f"<a class='show-queue' href='#'>{e(E3['see'])} <span aria-hidden='true'>↗</span></a></span>" if due == ""
                else f"<button class='add' type='button'>{e(E3['add'])}</button>")
             + f"<span class='pick' hidden><label>Due <input type='date' min='{e(today_iso())}'></label><button class='save' type='button' disabled>Save</button><button class='never' type='button'>Never mind</button></span>"
             "<span class='qstate'></span></div>")
        o = (f"<div class='open-row' data-shoot='{e(sid)}'><button class='open-shoot' type='button' title='Open this folder in {this_computer.FILES_APP}'>"
             f"{e(E3['open_it'])} <span aria-hidden='true'>↗</span></button><span class='open-state' aria-live='polite'></span></div>") if filed else ""
        lines.append(f"<div class='e3row' data-shoot='{e(sid)}'>" + (f"<b class='e3name'>{e(name)}</b>" if many else "") + q + o + "</div>")
    return (f"<div class='e3' id='edit3' data-many='{1 if many else 0}'><div class='e3step'><span class='e3n'>3</span>"
            f"<div class='e3t' id='e3t'>{head}{bridge}</div></div><div class='e3rows'>{''.join(lines)}</div></div>"
            "<script type='application/json' id='e3-words'>" + json.dumps(E3).replace("</", "<\\/") + "</script>")


def shoots_section(studio, closing=True):
    """(html, script) for the shoots, or None when the card has not been grouped and decided yet.
    Each shoot is one block that builds downward: three photos framing the recap and the name box, then the
    rest of its sneak peeks in a row, then the note to the client (Dustin, Oct 28). closing=False leaves out
    the next-step line under the shoots (one card of a shoot: the shoot's page says it once for every card)."""
    if not (studio / "groups.json").exists() or not (studio / "shoots.json").exists():
        return None
    groups = {g["id"]: g for g in json.loads((studio / "groups.json").read_text(encoding="utf-8"))["groups"]}
    shoots = json.loads((studio / "shoots.json").read_text(encoding="utf-8"))["shoots"]
    names = json.loads((studio / "names.json").read_text(encoding="utf-8")) if (studio / "names.json").exists() else {}
    e = html.escape
    counts = {s["id"]: tally([groups[g] for g in s["groups"] if g in groups]) for s in shoots}
    total = clips.words(sum(a for a, _ in counts.values()), sum(b for _, b in counts.values()))
    days = sorted({groups[g]["start"][:10] for s in shoots for g in s["groups"]})
    named = sum(1 for s in shoots if names.get(s["id"]))
    filed = all(s.get("folder") for s in shoots)
    n = len(shoots)
    peeks = peeks_by_shoot(studio)
    try:
        from client_note import all_notes
        notes = all_notes(studio)
    except ImportError:
        notes = {}
    e3rows = []   # v41: step 3's rows (shoot id, name, filed, due: the date, "" in the queue with no date, None not in it)
    inq = set()
    queued = {}   # shoot id -> due date (ISO), for shoots already in the editing queue
    try:
        import edit_queue
        import rename_shoot
        q, note = edit_queue.load(), rename_shoot.queue_note(edit_queue, studio)
        for s in shoots:
            for x in rename_shoot.queue_rows(edit_queue, q, studio, s.get("id"), note):      # N43: the same backup, however its place is typed
                if x.get("shoot") and edit_queue.is_waiting(x):
                    queued[x["shoot"]] = x.get("due")
                    inq.add(x["shoot"])
                    break
    except (Exception, SystemExit):  # noqa: BLE001  the queue is a convenience; the report still builds without it (a damaged list stops load())
        pass

    try:
        a_folder = json.loads((studio / "manifest.json").read_text(encoding="utf-8")).get("source_kind") == "folder"
    except (OSError, ValueError, AttributeError):
        a_folder = False
    over = e(OUR_WORDS["in_folder"]) if a_folder else "What's on the card"
    why = why_folders_v35(shoots, groups)   # why there are several folders, true to how the card was split
    joined = together_line(shoots[0], groups) if n == 1 and shoots else ""
    out = [f"<div class='wrap'><div class='shoots-head'><span class='eyebrow'>{over}</span>",
           f"<h2 class='h2'>{n} shoot{'s' if n != 1 else ''}, <span class='swap'>{total}</span>, across {len(days)} day{'s' if len(days) != 1 else ''} of shooting.</h2>"]
    if why:
        # two folders or one (Nicole, v35): her sentence, and one button that asks first
        ask = V35["one_ask"] if n == 2 else OUR_V35["one_ask_many"].format(n=n)
        out.append(f"<p class='lede why-folders'>{e(why)}</p>"
                   "<div class='together' id='together'>"
                   f"<button type='button' class='tg-pill tg-open'>{e(V35['one_instead'])}</button>"
                   f"<span class='tg-ask' hidden>{e(ask)} <button type='button' class='tg-pill coral tg-yes'>{e(V35['one_yes'])}</button> "
                   f"<button type='button' class='fl-link tg-no'>{e(V35['cancel'])}</button></span>"
                   "<span class='tg-state' role='status' aria-live='polite'></span></div>")
    elif joined:
        # the shoots of this backup were put in one folder: said, with the line that says the button did it
        still = join_left(studio)
        out.append(f"<p class='lede why-folders'>{e(joined)}</p>"
                   + (f"<p class='lede tg-left'>{e(left_words(still))}</p>" if still else "")
                   + "<div class='together' id='together'><span class='tg-state' role='status' aria-live='polite'></span></div>")
    elif not filed:
        out.append("<p class='lede'>Give each one a name and it is filed, named and ready for you.</p>")
    out.append("</div><div class='shoots'>")
    for i, s in enumerate(shoots, 1):
        gs = [groups[g] for g in s["groups"]]
        start = gs[0]["start"]
        for g in gs:
            clip_stills(studio, g)
        mine = peeks.get(s["id"], []) if SHOW_PICKS else []
        if len(mine) >= 6:   # the six sneak peeks as one mosaic: the hero, two beside it, three under
            pics = [(p, None) for p in mine[:6]]
            rest = []
        elif len(mine) >= 3:   # fewer than six: three frame the card, the rest go in a row under it
            pics = [(p, None) for p in mine[:3]]
            rest = mine[3:6]
        else:                # not picked yet: three previews spread across the shoot
            pics = [(p, g) for g in gs for p in g.get("previews", [])]
            if pics and all(p in g.get("clip_previews", []) for p, g in pics):
                # stills from clips: the three where the face makes the best picture, the best one biggest
                # (Dustin, Nov 11: the preview "should at least look semi-decent")
                score = clips.turns(studio / "groups")
                pics = sorted(pics, key=lambda pg: -(score.get(pg[0], {}).get("face") or 0))[:3]
            elif len(pics) > 3:  # the hero from the middle of the shoot, two more spread out
                pics = [pics[len(pics) // 2], pics[0], pics[-1]]
            rest = []
        lenses = sorted({l for g in gs for l in g.get("lenses", [])})
        bodies = max(g["bodies"] for g in gs)
        # the box always shows the shoot's current name (locked in, or the suggested one it was filed under), so
        # clicking clears it and shows that name underneath in grey (Dustin, Oct 28: a fresh backup showed an empty box)
        val = names.get(s["id"]) or s.get("name") or s.get("suggested", "")
        n_photos, n_clips = counts[s["id"]]
        how_many = clips.words(n_photos, n_clips)

        def img(p, g):
            if g is None:
                return f"<img src='sneak-peeks/{e(p)}' alt=''>"
            if is_still(p, g):   # a still from a video clip: shown as it is (there is no bigger photo behind it)
                return f"<img src='groups/{e(p)}' alt='A still from a video clip. Click to play the clip.'>"
            big = big_preview(studio, g, p)
            return f"<img src='groups/{e(p)}' alt=''" + (f" data-big='{e(big)}'" if big else "") + ">"

        def is_still(p, g):
            return g is not None and p in g.get("clip_previews", [])

        def clip_of(p, g):
            """The clip a still came from, as the records spell it (the still's name ends with the camera's name)."""
            cam = p[:-4].split("_", 1)[-1]
            return next((f for f in g.get("files", []) if clips.is_clip(f) and came_as(studio, f, cam)), "")

        def tile(j, p, g):
            rot = f"style='--rot:{ROTS[j % len(ROTS)]}deg'"
            if is_still(p, g):   # a still from a clip: a click plays the clip (it has a play mark on it, so it must)
                return (f"<div class='ph clip' data-play='{e(clip_of(p, g))}' data-shoot='{e(s['id'])}' {rot} role='button' tabindex='0' "
                        f"title='Play this video clip'>{img(p, g)}</div>")
            return f"<div class='ph' data-g='{e(s['id'])}' {rot} title='Click to see it bigger'>{img(p, g)}</div>"
        out.append("<article class='shoot'><div class='top'>")
        out.append("<div class='gal'>")   # the gallery, with the sneak-peeks line under it (Dustin, Oct 28)
        out.append(f"<div class='pics{' six' if len(pics) == 6 else ''}'>" + "".join(
            tile(j, p, g) for j, (p, g) in enumerate(pics))
            + ("" if pics else f"<div class='novid'>Video clips don't show a picture here yet.<br>{'All ' + format(n_clips, ',') + ' are' if n_clips > 1 else 'It is'} in the folder, copied and checked.</div>"
               if n_clips and not n_photos else "")
            + f"<span class='chip f-sun' style='--rot:-5deg;top:-1.55rem;left:-.7rem'>{how_many}</span>"
            + "</div>")   # no "outfits or breaks" chip: a nice touch, not needed (Dustin, Oct 28)
        if n_clips:
            # the line that says what a click on a clip's picture did, right under the pictures; with several clips,
            # a way to reach them all. (v35: no "Open the folder this video clip is in" for a lone clip: it is in the
            # shoot's own folder, and the link made it sound as if it were somewhere else.)
            shown = sum(1 for p, g in pics if is_still(p, g))
            link = (f"<button class='all-clips' type='button'>See all {n_clips:,} video clips <span aria-hidden='true'>\u2197</span></button>"
                    if n_clips > 1 else "")
            hint = "Click a picture to play that clip." if shown else ""
            if link or hint:
                out.append(f"<div class='clips-row' data-shoot='{e(s['id'])}'>{link}"
                           + (f"<span class='clips-hint'>{hint}</span>" if hint else "") + "<span class='clips-state' aria-live='polite'></span></div>")
        out.append("</div>")   # gal
        out.append("<div class='copy'>")
        if n > 1:        # 01 / 02 only when there are two or more shoots (v35)
            out.append(f"<span class='n'>{i:02d}</span>")
        out.append("<div class='meta'>"
                   f"<span class='tag sun'>{e(day(start))}</span>"
                   + (f"<span class='tag ocean'>{bodies} cameras</span>" if bodies > 1 else "")
                   + "".join(f"<span class='tag'>{e(l)}</span>" for l in lenses[:2]) + "</div>")
        out.append(f"<p class='recap'>{e(s.get('recap', ''))}</p>")
        # Folder name (v35): Dustin's name field exactly, her label, no "Filed as..." line; Rename renames the folder
        # and nothing else, and says so right under the box
        out.append(f"<div class='name'><label for='{s['id']}'>{e(V35['folder_name'])}</label>"
                   f"<div class='field'><span class='pen'>&#9998;</span>"
                   f"<input id='{s['id']}' name='{s['id']}' value='{e(val)}' title='{e(val)}' placeholder='{e(V35['folder_ph'])}' autocomplete='off'>"
                   f"<button class='go' type='button' data-shoot='{e(s['id'])}'>{e(V35['rename'])}</button></div>"
                   f"<span class='state' data-for='{e(s['id'])}' role='status' aria-live='polite'></span>"
                   + ((f"<small class='in-two'>" + e(OUR_V35["in_two"]).format(photos=f"<b>{clips.PHOTOS_FOLDER}</b>", videos=f"<b>{clips.VIDEOS_FOLDER}</b>") + "</small>"
                       if both_folders(s, groups) else "") + "</div>"
                      if s.get("folder") else
                      f"<small>Blank means it's filed as <b>{e(s.get('suggested', ''))}</b> until you say otherwise.</small></div>"))
        # File names (v35): one example of how this shoot's files are named now, and a Rename link that opens a box
        # with its own Save and Cancel. Only for a shoot that is filed in its folder.
        first_file = next((Path(f).name for g in gs for f in g.get("files", [])), "")
        if s.get("folder") and first_file:
            sid = e(s["id"])
            out.append(f"<div class='files' data-shoot='{sid}' data-suffix='{e(Path(first_file).suffix)}'>"
                       f"<span class='fl-lab'>{e(V35['file_names'])}</span>"
                       f"<div class='fl-val'><code>{e(first_file)}</code><button type='button' class='fl-link fl-open'>{e(V35['rename'])}</button></div>"
                       f"<div class='fl-ed' hidden><input type='text' maxlength='60' aria-label='{e(OUR_V35['files_aria'])}' data-start='{e(file_base(val))}' autocomplete='off'>"
                       f"<button type='button' class='tg-pill coral fl-save'>{e(V35['save'])}</button>"
                       f"<button type='button' class='fl-link fl-cancel'>{e(V35['cancel'])}</button></div>"
                       "<p class='fl-note fl-pv' hidden></p>"
                       f"<p class='fl-note fl-state' data-for='files:{sid}' role='status' aria-live='polite'></p></div>")
        if STEP3 and closing:      # v41: the folder and the editing queue are step 3, under the shoots
            e3rows.append((s["id"], " ".join(str(s.get("name") or s.get("suggested") or "").split()) or s["id"], bool(s.get("folder")), queued.get(s["id"]) or ("" if s["id"] in inq else None)))
        # the shoot's own folder, right here with the shoot (Nicole, Nov 13), once it is filed in one
        if s.get("folder") and not (STEP3 and closing):
            out.append(f"<div class='open-row' data-shoot='{e(s['id'])}'><button class='open-shoot' type='button' "
                       f"title='Open this folder in {this_computer.FILES_APP}'>{e(WORDS['open_folder'])} <span aria-hidden='true'>↗</span></button>"
                       "<span class='open-state' aria-live='polite'></span></div>")
        # the editing queue, one button: click, pick a date on the calendar, done (Dustin, Oct 28)
        due = queued.get(s["id"])
        if not (STEP3 and closing):
          out.append(f"<div class='queue' data-shoot='{e(s['id'])}'>"
                   + (f"<span class='queued'>In your editing queue, due <b>{e(nice_date(due))}</b>. <button class='change' type='button'>Change the date</button> <a class='show-queue' href='#'>Show my editing queue <span aria-hidden='true'>↗</span></a></span>" if due
                      else f"<span class='q-ask'>{e(WORDS['look_right'])}</span><button class='add' type='button'>Add to my editing queue</button>")
                   + f"<span class='pick' hidden><label>Due <input type='date' min='{e(today_iso())}'></label><button class='save' type='button' disabled>Save</button><button class='never' type='button'>Never mind</button></span>"
                   "<span class='qstate'></span></div>")
        # a note to the client: a button that shows the line to copy into the chat, right there; no form
        # (Dustin, Nov 19). Not shown once a note for this shoot is written (its card is below).
        filed_as = " ".join(str(s.get("name") or s.get("suggested") or "").split())
        if NOTE_BUTTON and filed_as and not (notes.get(s["id"]) or {}).get("body"):
            out.append(f"<div class='note-ask' data-shoot='{e(s['id'])}'>"
                       f"<button class='note-open' type='button'>{e(OUR_WORDS['note_button'])}</button>"
                       f"<span class='note-how' hidden><span class='how-q'>{e(OUR_WORDS['note_how'])}</span>"
                       f"{copy_row(OUR_WORDS['note_line'].format(name=filed_as))}</span></div>")
        out.append("</div></div>")   # copy, top
        if mine:
            out.append("<div class='more'>")
            if rest:
                out.append("<div class='row'>" + "".join(
                    f"<div class='ph' data-g='{e(s['id'])}' style='--rot:{ROTS[(j + 3) % len(ROTS)]}deg' title='Click to see it bigger'><img src='sneak-peeks/{e(p)}' alt=''></div>"
                    for j, p in enumerate(rest)) + "</div>")
            out.append("</div>")
        card = note_card(notes.get(s["id"])) if NOTE_CARD else None
        if card:
            out.append(card)
        out.append("</article>")
    out.append("</div>")   # no how-to paragraph under the shoots: not needed (Dustin, Oct 28)
    if closing and STEP3:
        out.append(step3_html(e3rows))
    elif closing:
        out.append(closing_html(photos=any(a for a, _ in counts.values()), wrap=False))
    open_words = json.dumps({k: OUR_WORDS[k] for k in ("opening", "not_live", "not_running", "no_shoot")}).replace("</", "<\\/")
    v35 = dict(V35, **OUR_V35)
    v35_words = json.dumps({k: v35[k] for k in ("files_will", "files_type", "files_working", "files_cant", "files_not_live", "folder_working",
                                                 "one_working", "one_cant", "one_not_live")}).replace("</", "<\\/")
    # (PICKER, the Show me more grid, is no longer on the page: v35. It stays in this file for the routes that
    # still answer, and SHOW_PICKER puts it back.)
    return "\n".join(out), ((PICKER if SHOW_PICKER else "") + SCRIPT.replace("__OPEN_WORDS__", open_words).replace("__V35__", v35_words)
                            + CLIPS_SCRIPT + COPY_SCRIPT)


def write_page(session_dir):
    """Kept so older links still work: first-look.html now just opens the report."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from where import locate
    _, studio = locate(session_dir)
    page = studio / "first-look.html"
    page.write_text("<!doctype html><meta http-equiv='refresh' content='0; url=report.html'><a href='report.html'>The report</a>", encoding="utf-8")
    return page


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: first_look.py <session folder>")
    print(write_page(sys.argv[1]))
