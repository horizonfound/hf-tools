#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""
import brand
import html
import os
import re
import json
import sys
from datetime import datetime
from pathlib import Path
import this_computer
import pictures
import clips
this_computer.utf8_output()

WORDS = {
    "why_days": "Since these were {n} days, I put them in {n} separate folders. You can name them in the boxes below.",
    "look_right": "Does everything look right? If so, add it to your editing queue.",
    "open_folder": "Open this folder",
    "peeks": ("I picked {n} photos that could be great sneak peeks to send your client. "
              "They're marked 'sneak peek' in Lightroom, if you want to do a quick edit on them."),
    "start": "Open your folder to start editing.",
    "unplugged": "This one's on {drive}. Plug it in to open it.",
    "moved": "I can't find this folder anymore. If you moved or renamed it in {files_app}, tell the Assistant where it went.",
}
OUR_WORDS = {
    "in_folder": "What was in the folder",
    "why_shoots": "Since these looked like {n} different shoots, I put them in {n} separate folders. You can name them in the boxes below.",
    "peeks_picked": "I picked {n} photos that could be great sneak peeks to send your client.",
    "peeks_none": ("They're the ones shown here. They aren't marked in Lightroom: to mark this kind of photo "
                   "(a JPEG, for one) I'd have to write inside it, and I never change your photos."),
    "peeks_some": ("{k} of them are marked 'sneak peek' in Lightroom, if you want to do a quick edit on them. "
                   "The others are a kind of photo I'd have to write inside to mark, and I never change your photos."),
    "first_look": "A first look at your shoot.",
    "first_look_eyebrow": "A first look",
    "peeks_change": "Not feeling them? Just say what you'd rather see.",
    "come_back": "When your edits are done, come back to your home base to start creating your content.",
    "opening": "Opening it...",
    "not_live": "Ask the Assistant to show the report, and this will work.",
    "not_running": "The Assistant is not running right now. Ask the Assistant to show the report, then try again.",
    "no_shoot": "I couldn't find that shoot's folder.",
    "note_button": "Write a note to my client",
    "note_how": "Copy this into the chat:",
    "note_line": "Write a note for the {name} shoot",
    "copy": "Copy",
    "copied": "Copied. Paste it in the chat.",
    "copy_cant": "I couldn't copy it for you. Select the line and copy it yourself.",
}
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
OUR_V35 = {
    "two_shoots": "They looked like {n} different shoots, so each one has its own folder.",
    "one_ask_many": "Put all {n} in one folder?",
    "together_plain": "They\u2019re together in one folder.",
    "one_done_left": ("\u2713 Done. Your photos are in one folder now. {folders} still there, because {it} something in "
                      "it that I didn't put there. Nothing in it was touched."),
    "one_left": ("{folders} still there, because {it} something in it that I didn't put there. Your photos are not in "
                 "it any more, and nothing in it was touched."),
    "one_working": "Putting them in one folder...",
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
SHOW_PICKER = False
SHOW_PICKS = True


def why_folders_v35(shoots, groups):
    if len(shoots) < 2 or not all(s.get("folder") for s in shoots):
        return ""
    per = [sorted({groups[g]["start"][:10] for g in s.get("groups", []) if g in groups}) for s in shoots]
    by_day = all(len(d) == 1 for d in per) and len({d[0] for d in per}) == len(shoots)
    return (V35["two_days"] if by_day else OUR_V35["two_shoots"]).format(n=len(shoots))


def together_line(shoot, groups):
    if not shoot.get("joined"):
        return ""
    days = {groups[g]["start"][:10] for g in shoot.get("groups", []) if g in groups}
    return V35["together"] if len(days) > 1 else OUR_V35["together_plain"]


def join_left(studio):
    try:
        log = json.loads((Path(studio) / "join-log.json").read_text(encoding="utf-8"))
        from where import locate
        root, _ = locate(studio)
        there = set(os.listdir(root))
    except Exception:
        return []
    out = []
    for entry in log.get("joins") or []:
        for f in (entry.get("left") or []) if isinstance(entry, dict) else []:
            if isinstance(f, str) and f in there and (Path(root) / f).is_dir() and f not in out:
                out.append(f)
    return out


def left_words(folders, key="one_left"):
    names = folders[0] if len(folders) == 1 else ", ".join(folders[:-1]) + " and " + folders[-1]
    one = len(folders) == 1
    return OUR_V35[key].format(folders=names + (" is" if one else " are"), it="it has" if one else "each has")


def file_base(name):
    try:
        import rename_shoot
        return rename_shoot.file_base(name)
    except Exception:
        return ""


NUMBER_WORDS = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve")


def count_word(n):
    return NUMBER_WORDS[n] if 0 <= n < len(NUMBER_WORDS) else f"{n:,}"


def why_folders(shoots, groups):
    if len(shoots) < 2 or not all(s.get("folder") for s in shoots):
        return ""
    per = [sorted({groups[g]["start"][:10] for g in s.get("groups", []) if g in groups}) for s in shoots]
    by_day = all(len(d) == 1 for d in per) and len({d[0] for d in per}) == len(shoots)
    return (WORDS["why_days"] if by_day else OUR_WORDS["why_shoots"]).format(n=count_word(len(shoots)))


PEEKS_ARE_MARKED = False
NOTE_BUTTON = False
NOTE_CARD = False


def peeks_words(n, marked):
    if not PEEKS_ARE_MARKED:
        return OUR_WORDS["first_look"]
    if marked >= n:
        return WORDS["peeks"].format(n=count_word(n))
    first = OUR_WORDS["peeks_picked"].format(n=count_word(n))
    if marked <= 0:
        return first + " " + OUR_WORDS["peeks_none"]
    return first + " " + OUR_WORDS["peeks_some"].format(k=count_word(marked).capitalize())


def peeks_line(n, marked, tail=""):
    e = html.escape
    first, _, rest = peeks_words(n, marked).partition(". ")
    first = first.rstrip(".")
    return f"<b>{e(first)}.</b>" + (" " + e(rest) if rest else "") + (" " + e(tail) if tail else "")


def closing_html(photos=True, wrap=True):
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
NEXT_CSS = """
.next-step{font:400 16.5px/1.55 var(--sans);color:var(--ink-2);background:var(--sun-l);border-radius:var(--r);padding:1.1rem 1.4rem;margin:.4rem 0 1.6rem;text-wrap:pretty}
.next-step b{color:var(--ink);font-weight:600}
"""
CSS += NEXT_CSS
CSS += """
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
 function put(n,i){const j=slots.indexOf(n);if(j===i)return;if(j>=0){slots[j]=slots[i];slots[i]=n;}else slots[i]=n;draw();}
 function takeOut(n){const j=slots.indexOf(n);if(j>=0){slots[j]=null;draw();}}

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
 i.addEventListener('focus',()=>{if(i.value){i.dataset.was=i.value;if(i.dataset.hint===undefined)i.dataset.hint=i.placeholder;i.placeholder=i.value;i.value='';i.classList.add('hint');}});
 i.addEventListener('blur',ev=>{if(ev.relatedTarget&&ev.relatedTarget.dataset&&ev.relatedTarget.dataset.shoot===i.id)return;
  if(i.dataset.was!==undefined){i.value=i.dataset.was;i.placeholder=i.dataset.hint||'';i.classList.remove('hint');}});});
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
function niceDate(iso){const d=new Date(iso+'T12:00:00');return d.toLocaleDateString('en-US',{weekday:'short',month:'short',day:'numeric'})}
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
window.E3_SAVED=function(){const box=document.getElementById('edit3'),wd=document.getElementById('e3-words');if(!box||!wd)return;
 const W=JSON.parse(wd.textContent),qs=[...box.querySelectorAll('.queue')];if(!qs.length||!qs.every(q=>q.querySelector('.queued')))return;
 const t=document.getElementById('e3t'),many=box.dataset.many==='1',b=t.querySelector('.e3bridge');
 const head=document.createElement('b');head.className='e3done';
 const due=qs[0].dataset.due,name=(document.querySelector("input[name='"+qs[0].dataset.shoot+"']")||{}).value||'';
 head.textContent=many||!due||!name?W.done_many:W.done_one.replace('{name}',name).replace('{due}',niceDate(due));
 const sp=document.createElement('span');sp.textContent=W.go;
 [...t.children].forEach(c=>{if(c!==b)c.remove();});t.insertBefore(sp,b);t.insertBefore(head,sp);if(b)b.hidden=false;};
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
    return Path(f).stem.endswith(stem) or camera_stems(studio).get(f, "\0").endswith(stem)


MAKE_PICTURES = True


def big_preview(studio, g, p):
    big = studio / "groups" / "big" / p
    if big.exists():
        return f"groups/big/{p}"
    if not MAKE_PICTURES:
        return None
    stem = p[:-4].split("_", 1)[-1]
    try:
        from where import locate
        root, _ = locate(studio)
    except Exception:
        return None
    src = next((root / f for f in g.get("files", []) if came_as(studio, f, stem)), None)
    if not src or not src.is_file():
        return None
    if not pictures.ready()[0]:
        return None
    big.parent.mkdir(parents=True, exist_ok=True)
    return f"groups/big/{p}" if pictures.make_jpeg(src, big, 2000, 82) else None


def clip_stills(studio, g, most=3):
    files = g.get("files", [])
    if g.get("previews") or not files or not all(clips.is_clip(f) for f in files):
        return
    try:
        from where import locate
        root, _ = locate(studio)
    except Exception:
        return
    if len(files) > most:
        step = (len(files) - 1) / (most - 1)
        files = [files[round(i * step)] for i in range(most)]
    made = []
    for f in files:
        stem = Path(f).stem
        m = re.match(r"^.+?_\d{4}_(.+)$", stem)
        cam = camera_stems(studio).get(f)
        name = f"{g['id']}_{cam or (m.group(1) if m else stem)}.jpg"
        if (studio / "groups" / name).exists() or (MAKE_PICTURES and (root / f).is_file() and clips.still(root / f, studio / "groups" / name)):
            made.append(name)
    if MAKE_PICTURES:
        clips.borrow_turns(studio / "groups", made)
    g["previews"], g["clip_previews"] = made, list(made)


def peek_picture(studio, shoot_id, file):
    from rename_shoot import peek_picture as find
    return find(studio, shoot_id, file)


def peeks_by_shoot(studio):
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
    e = html.escape
    W = W or OUR_WORDS
    return (f"<span class='copy-row'><span class='copy-text'>{e(line)}</span>"
            f"<button type='button' class='copy-line' data-copied='{e(W['copied'])}' data-cant='{e(W['copy_cant'])}'>{e(W['copy'])}</button>"
            "<span class='copy-said' role='status' aria-live='polite'></span></span>")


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
    e = html.escape
    if not note or not (note.get("body") or note.get("to")):
        return None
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
    photos = clips_ = 0
    for g in gs:
        if "photos" in g and "clips" in g:
            photos, clips_ = photos + g["photos"], clips_ + g["clips"]
        else:
            a, b = clips.count(g.get("files", []))
            photos, clips_ = photos + a, clips_ + b
    return photos, clips_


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
    want = {clips.PHOTOS_FOLDER, clips.VIDEOS_FOLDER}
    seen = {Path(f).parts[1] for g in s.get("groups", []) if g in groups for f in groups[g].get("files", []) if len(Path(f).parts) > 2}
    return want <= seen


def today_iso():
    return datetime.now().date().isoformat()


def peek_marks(studio):
    try:
        from sneak_peeks import NO_SIDECAR
    except Exception:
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
        if shown[sid] <= 6 and f.suffix.lower() not in NO_SIDECAR:
            out[sid] = out.get(sid, 0) + 1
    return out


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
    "p_plain": "Open the folder and start editing whenever you're ready. When your photos are finished, come back and make your posts.",
    "p_plain_many": "Open a folder and start editing whenever you're ready. When your photos are finished, come back and make your posts.",
    "open_it": "Open the folder",
    "see": "See my editing queue",
    "change": "Change the date",
}


def step3_html(rows, photos=True):
    e = html.escape
    many = len(rows) > 1
    all_in = brand.EDITING_QUEUE and bool(rows) and all(r[3] is not None for r in rows)
    if not brand.EDITING_QUEUE:
        plain = E3["p_plain_many"] if many else E3["p_plain"]
        head = f"<b>{e(E3['q'])}</b><span>{e(plain if photos else plain.replace('When your photos are finished', 'When your edits are done'))}</span>"
    elif all_in:
        one = (E3["done_one"].format(name=rows[0][1], due=nice_date(rows[0][3])) if rows[0][3] else E3["done_one_nodate"].format(name=rows[0][1]))
        head = (f"<b class='e3done'>{e(E3['done_many'] if many else one)}</b>"
                f"<span>{e(E3['go'])}</span>")
    else:
        head = f"<b>{e(E3['q'])}</b><span>{e(E3['p_many'] if many else E3['p'])}</span>"
    bridge = f"<span class='e3bridge'{'' if all_in else ' hidden'}>{e(E3['bridge_many'] if many else E3['bridge'])}</span>"
    bridge = bridge if brand.EDITING_QUEUE else ""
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
        q = q if brand.EDITING_QUEUE else ""
        o = (f"<div class='open-row' data-shoot='{e(sid)}'><button class='open-shoot' type='button' title='Open this folder in {this_computer.FILES_APP}'>"
             f"{e(E3['open_it'])} <span aria-hidden='true'>↗</span></button><span class='open-state' aria-live='polite'></span></div>") if filed else ""
        lines.append(f"<div class='e3row' data-shoot='{e(sid)}'>" + (f"<b class='e3name'>{e(name)}</b>" if many else "") + q + o + "</div>")
    return (f"<div class='e3' id='edit3' data-many='{1 if many else 0}'><div class='e3step'><span class='e3n'>3</span>"
            f"<div class='e3t' id='e3t'>{head}{bridge}</div></div><div class='e3rows'>{''.join(lines)}</div></div>"
            "<script type='application/json' id='e3-words'>" + json.dumps(E3).replace("</", "<\\/") + "</script>")


def shoots_section(studio, closing=True):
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
    e3rows = []
    inq = set()
    queued = {}
    try:
        import edit_queue
        import rename_shoot
        q, note = edit_queue.load(), rename_shoot.queue_note(edit_queue, studio)
        for s in shoots:
            for x in rename_shoot.queue_rows(edit_queue, q, studio, s.get("id"), note):
                if x.get("shoot") and edit_queue.is_waiting(x):
                    queued[x["shoot"]] = x.get("due")
                    inq.add(x["shoot"])
                    break
    except (Exception, SystemExit):
        pass

    try:
        a_folder = json.loads((studio / "manifest.json").read_text(encoding="utf-8")).get("source_kind") == "folder"
    except (OSError, ValueError, AttributeError):
        a_folder = False
    over = e(OUR_WORDS["in_folder"]) if a_folder else "What's on the card"
    why = why_folders_v35(shoots, groups)
    joined = together_line(shoots[0], groups) if n == 1 and shoots else ""
    out = [f"<div class='wrap'><div class='shoots-head'><span class='eyebrow'>{over}</span>",
           f"<h2 class='h2'>{n} shoot{'s' if n != 1 else ''}, <span class='swap'>{total}</span>, across {len(days)} day{'s' if len(days) != 1 else ''} of shooting.</h2>"]
    if why:
        ask = V35["one_ask"] if n == 2 else OUR_V35["one_ask_many"].format(n=n)
        out.append(f"<p class='lede why-folders'>{e(why)}</p>"
                   "<div class='together' id='together'>"
                   f"<button type='button' class='tg-pill tg-open'>{e(V35['one_instead'])}</button>"
                   f"<span class='tg-ask' hidden>{e(ask)} <button type='button' class='tg-pill coral tg-yes'>{e(V35['one_yes'])}</button> "
                   f"<button type='button' class='fl-link tg-no'>{e(V35['cancel'])}</button></span>"
                   "<span class='tg-state' role='status' aria-live='polite'></span></div>")
    elif joined:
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
        if len(mine) >= 6:
            pics = [(p, None) for p in mine[:6]]
            rest = []
        elif len(mine) >= 3:
            pics = [(p, None) for p in mine[:3]]
            rest = mine[3:6]
        else:
            pics = [(p, g) for g in gs for p in g.get("previews", [])]
            if pics and all(p in g.get("clip_previews", []) for p, g in pics):
                score = clips.turns(studio / "groups")
                pics = sorted(pics, key=lambda pg: -(score.get(pg[0], {}).get("face") or 0))[:3]
            elif len(pics) > 3:
                pics = [pics[len(pics) // 2], pics[0], pics[-1]]
            rest = []
        lenses = sorted({l for g in gs for l in g.get("lenses", [])})
        bodies = max(g["bodies"] for g in gs)
        val = names.get(s["id"]) or s.get("name") or s.get("suggested", "")
        n_photos, n_clips = counts[s["id"]]
        how_many = clips.words(n_photos, n_clips)

        def img(p, g):
            if g is None:
                return f"<img src='sneak-peeks/{e(p)}' alt=''>"
            if is_still(p, g):
                return f"<img src='groups/{e(p)}' alt='A still from a video clip. Click to play the clip.'>"
            big = big_preview(studio, g, p)
            return f"<img src='groups/{e(p)}' alt=''" + (f" data-big='{e(big)}'" if big else "") + ">"

        def is_still(p, g):
            return g is not None and p in g.get("clip_previews", [])

        def clip_of(p, g):
            cam = p[:-4].split("_", 1)[-1]
            return next((f for f in g.get("files", []) if clips.is_clip(f) and came_as(studio, f, cam)), "")

        def tile(j, p, g):
            rot = f"style='--rot:{ROTS[j % len(ROTS)]}deg'"
            if is_still(p, g):
                return (f"<div class='ph clip' data-play='{e(clip_of(p, g))}' data-shoot='{e(s['id'])}' {rot} role='button' tabindex='0' "
                        f"title='Play this video clip'>{img(p, g)}</div>")
            return f"<div class='ph' data-g='{e(s['id'])}' {rot} title='Click to see it bigger'>{img(p, g)}</div>"
        out.append("<article class='shoot'><div class='top'>")
        out.append("<div class='gal'>")
        out.append(f"<div class='pics{' six' if len(pics) == 6 else ''}'>" + "".join(
            tile(j, p, g) for j, (p, g) in enumerate(pics))
            + ("" if pics else f"<div class='novid'>Video clips don't show a picture here yet.<br>{'All ' + format(n_clips, ',') + ' are' if n_clips > 1 else 'It is'} in the folder, copied and checked.</div>"
               if n_clips and not n_photos else "")
            + f"<span class='chip f-sun' style='--rot:-5deg;top:-1.55rem;left:-.7rem'>{how_many}</span>"
            + "</div>")
        if n_clips:
            shown = sum(1 for p, g in pics if is_still(p, g))
            link = (f"<button class='all-clips' type='button'>See all {n_clips:,} video clips <span aria-hidden='true'>\u2197</span></button>"
                    if n_clips > 1 else "")
            hint = "Click a picture to play that clip." if shown else ""
            if link or hint:
                out.append(f"<div class='clips-row' data-shoot='{e(s['id'])}'>{link}"
                           + (f"<span class='clips-hint'>{hint}</span>" if hint else "") + "<span class='clips-state' aria-live='polite'></span></div>")
        out.append("</div>")
        out.append("<div class='copy'>")
        if n > 1:
            out.append(f"<span class='n'>{i:02d}</span>")
        out.append("<div class='meta'>"
                   f"<span class='tag sun'>{e(day(start))}</span>"
                   + (f"<span class='tag ocean'>{bodies} cameras</span>" if bodies > 1 else "")
                   + "".join(f"<span class='tag'>{e(l)}</span>" for l in lenses[:2]) + "</div>")
        out.append(f"<p class='recap'>{e(s.get('recap', ''))}</p>")
        out.append(f"<div class='name'><label for='{s['id']}'>{e(V35['folder_name'])}</label>"
                   f"<div class='field'><span class='pen'>&#9998;</span>"
                   f"<input id='{s['id']}' name='{s['id']}' value='{e(val)}' title='{e(val)}' placeholder='{e(V35['folder_ph'])}' autocomplete='off'>"
                   f"<button class='go' type='button' data-shoot='{e(s['id'])}'>{e(V35['rename'])}</button></div>"
                   f"<span class='state' data-for='{e(s['id'])}' role='status' aria-live='polite'></span>"
                   + ((f"<small class='in-two'>" + e(OUR_V35["in_two"]).format(photos=f"<b>{clips.PHOTOS_FOLDER}</b>", videos=f"<b>{clips.VIDEOS_FOLDER}</b>") + "</small>"
                       if both_folders(s, groups) else "") + "</div>"
                      if s.get("folder") else
                      f"<small>Blank means it's filed as <b>{e(s.get('suggested', ''))}</b> until you say otherwise.</small></div>"))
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
        if STEP3 and closing:
            e3rows.append((s["id"], " ".join(str(s.get("name") or s.get("suggested") or "").split()) or s["id"], bool(s.get("folder")), queued.get(s["id"]) or ("" if s["id"] in inq else None)))
        if s.get("folder") and not (STEP3 and closing):
            out.append(f"<div class='open-row' data-shoot='{e(s['id'])}'><button class='open-shoot' type='button' "
                       f"title='Open this folder in {this_computer.FILES_APP}'>{e(WORDS['open_folder'])} <span aria-hidden='true'>↗</span></button>"
                       "<span class='open-state' aria-live='polite'></span></div>")
        due = queued.get(s["id"])
        if brand.EDITING_QUEUE and not (STEP3 and closing):
          out.append(f"<div class='queue' data-shoot='{e(s['id'])}'>"
                   + (f"<span class='queued'>In your editing queue, due <b>{e(nice_date(due))}</b>. <button class='change' type='button'>Change the date</button> <a class='show-queue' href='#'>Show my editing queue <span aria-hidden='true'>↗</span></a></span>" if due
                      else f"<span class='q-ask'>{e(WORDS['look_right'])}</span><button class='add' type='button'>Add to my editing queue</button>")
                   + f"<span class='pick' hidden><label>Due <input type='date' min='{e(today_iso())}'></label><button class='save' type='button' disabled>Save</button><button class='never' type='button'>Never mind</button></span>"
                   "<span class='qstate'></span></div>")
        filed_as = " ".join(str(s.get("name") or s.get("suggested") or "").split())
        if NOTE_BUTTON and filed_as and not (notes.get(s["id"]) or {}).get("body"):
            out.append(f"<div class='note-ask' data-shoot='{e(s['id'])}'>"
                       f"<button class='note-open' type='button'>{e(OUR_WORDS['note_button'])}</button>"
                       f"<span class='note-how' hidden><span class='how-q'>{e(OUR_WORDS['note_how'])}</span>"
                       f"{copy_row(OUR_WORDS['note_line'].format(name=filed_as))}</span></div>")
        out.append("</div></div>")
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
    out.append("</div>")
    if closing and STEP3:
        out.append(step3_html(e3rows, photos=any(a for a, _ in counts.values())))
    elif closing:
        out.append(closing_html(photos=any(a for a, _ in counts.values()), wrap=False))
    open_words = json.dumps({k: OUR_WORDS[k] for k in ("opening", "not_live", "not_running", "no_shoot")}).replace("</", "<\\/")
    v35 = dict(V35, **OUR_V35)
    v35_words = json.dumps({k: v35[k] for k in ("files_will", "files_type", "files_working", "files_cant", "files_not_live", "folder_working",
                                                 "one_working", "one_cant", "one_not_live")}).replace("</", "<\\/")
    return "\n".join(out), ((PICKER if SHOW_PICKER else "") + SCRIPT.replace("__OPEN_WORDS__", open_words).replace("__V35__", v35_words)
                            + CLIPS_SCRIPT + COPY_SCRIPT)


def write_page(session_dir):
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
