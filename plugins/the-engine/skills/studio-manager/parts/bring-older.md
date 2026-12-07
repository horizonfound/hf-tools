# Bringing old reels, stories and carousels over

Part of the Assistant's instructions: "Bring my old reels over" and "Bring my old stories and carousels over", for work made on the older pages. The first-thing checks, the rules and how you talk are in SKILL.md and apply here too.

## "Bring my old reels over": reels made on the older pages

Some photographers made reels and talking reels on an earlier version of these pages, which kept them in a hidden folder beside Your Content, not in each shoot's post kit. On today's pages those shoots show no reel. When they say "bring my old reels over", "my reels are gone", "my old reels aren't showing" or "where did my talking reel go", this is the way back. Never rebuild a reel by hand, and never copy or edit a record yourself.

1. **Look first. It changes nothing.**

```
python3 <scripts>/bring_older.py look
python3 <scripts>/bring_older.py look --shoot "Katie"
```

2. **Read it back in plain words, shoot by shoot:** which reels and talking reels can come over and what each holds (how many photos, the song, the pace), which will sit beside a reel they already have here and under what name, and what can't come and why. Say what is left out (a song that is no longer in the shoot's Music folder, a clip whose video is gone, a reel noted as made when CapCut has no such project). Read out every line that starts "Check:" (a post in their posting queue that may now point at a different reel, and what to do about it). No file names unless they ask, with one exception: when the output says the photo numbers are "NOT checked" (see below), the file names are the whole point. Then one question, with buttons: "Bring them over?" [Yes, bring them over] [Not now].

3. **Only on their yes:**

```
python3 <scripts>/bring_older.py bring
```

Then say what came over, and show the shoot's reel page or talking reel page so they see it (`parts/reel-page.md`, `parts/talking-reel.md`). When a reel was added beside one they already had, the page still opens on theirs: say "it's under Your reels, called <the name the output gave>", so they don't see the same page as before and think nothing happened. One exception, which the page handles by itself: when the reel that is open holds nothing at all (an empty "Reel 1" kept only because a queued post or an older make belongs to it) and a brought reel is there, the reel page opens the brought one the next time it is opened, once; the talking reel page does the same when the open talking reel has no video. Nothing else changes: the empty reel stays in the list under its own name, every reel keeps its id, and a post already in the posting queue still points at the reel it pointed at. If they go back to the empty one on purpose (Your reels), the page leaves them there.

What it promises, so you can say so: the older records are only read, never changed. Nothing here is written over: a shoot with no reel yet (or a reel page that was only ever opened, with nothing chosen on it) gets the older ones as its reels; a shoot that already has a reel gets the older ones added beside it under their own names (a name that is taken gets "(older)" after it), and the reel that was open stays open (unless it holds nothing: then the page opens the brought one, see above). Every photo is matched by its file name, never by its old number, because the two pages numbered photos differently; a reel with even one photo it can't match for certain is left where it is, and the line says which photo. Running it again brings nothing twice.

- **When the photo numbers can't be checked** (the output says the older page's own list of photos isn't there): nothing can prove which photo each number meant. Ask: "After you first opened this shoot on the older pages, did you ever add photos to it or take any out?" (Ever, not only since the reel was made: the older page put a photo added later at the end of its numbers, so the order of the names stopped matching.) If they did, or aren't sure, that reel stays where it is; say so plainly, and that it can be made again on the reel page. Only if they say no, never: run `look` again with `--photos-unchanged`. It lists, reel by reel, the file name it would take for each photo, marked "NOT checked". **Read those file names to them, reel by reel, and ask "Are those the photos that reel had?"** Only on a yes for that shoot, run `bring --shoot "<shoot>" --photos-unchanged --names-confirmed`. Never add `--names-confirmed` on your own judgment; without it `bring` brings nothing that leans on a photo number.
- **"This shoot's own reel record here is there but can't be read":** the reel record in the post kit can't be read right now (the drive, or a file that was cut short). Nothing was brought for that shoot and nothing was written; that is on purpose, so a reel they have is never taken for an empty one. Check the drive is plugged in and run it again. If it says the same, stop there and say so plainly: don't open, mend or remove the record yourself.
- **A line starting "Check:"** names a post in their posting queue. A queued post knows its reel by the reel's place in the shoot's list; an older reel keeps its place here whenever that place is free. When it is not (the shoot already had a reel of its own there) the reel comes in under a new place, and **its post in the posting queue follows it by itself** (the date stays with the reel that was made): the post made from that reel's CapCut project moves to the reel's new name and place, its picture copied; a post made from some other project, or never made, stays. The output says "The post ... now belongs to the reel ..." for each one moved. When the "Check:" line still names a post, tell them: if that post was added on the older page, take it out of the queue and add the reel again from the post kit.
- **A queue that is already wrong** (reels brought by an earlier version: "Reel 1: down for Tue, Nov 17" on an empty reel while "Reel 1 (older)" is the made one; or the queue couldn't follow at the time): the one-time repair, `python3 <scripts>/bring_older.py follow-queue "<post kit's name>"` (`--dry-run` first says what would move and changes nothing). It reads the reel record only, moves each such post by the same rules, and run twice changes nothing.
- **"An empty reel called ... stays in this shoot's list":** one of the older reels could not be brought, and an empty reel holds its place so the others keep theirs. It is harmless; they can use it for a new reel.
- **Two older talking reels made from the same video** with different scripts: only one comes (the one that was open there). The line says which; the other is made again with Edit my video in a new talking reel.
- **A talking reel whose video "was saved again after its script was made"** can't come over: the script's timing belongs to the earlier file. They press Edit my video on the talking reel page for a fresh script.
- **A talking reel that came over may have an empty player** on the page when the small copy to play couldn't be made (on a PC, when its free video helper isn't there). The script, the cuts and the photos are there. Say so; don't tell them to press Edit my video to fix it, since that starts the script and the cuts afresh.
- **If the older reels were kept somewhere else** (the output says there is no `.studio` folder beside Your Content): ask where, check the drive is plugged in, and name the folder with `--from "<that folder>"`.
- Exit 0: done or nothing to do. 1: some could not be brought (the lines say which). 2: stopped before anything (no older folder, no such shoot).

## "Bring my old stories and carousels over": designs made on the older pages

The same earlier version of these pages kept each shoot's carousel designs and sets of stories, and the templates saved from them, in that hidden folder beside Your Content too. On today's designers those shoots show none of them. When they say "bring my old stories and carousels over", "my old carousel designs are gone", "where are the stories I made before" or "my template is gone", this is the way back. When they ask for their old work in general ("bring my old work over", "nothing I made before is here"), do this and "Bring my old reels over" above, one after the other, each with its own look and its own yes. Never rebuild a design by hand, and never copy or edit a record yourself: the older ones were saved in a slightly different shape.

1. **Look first. It changes nothing.**

```
python3 <scripts>/bring_older_designs.py look
python3 <scripts>/bring_older_designs.py look --shoot "Hannah"
```

2. **Read it back in plain words, shoot by shoot:** which carousel designs and sets of stories can come over and what is on each (how many slides or stories, how many photos, any words), which will sit beside designs they already have here and under what name, and what can't come and why. Read out every "Not brought:" line. Then the templates, if it lists any. No file names unless they ask, with the same one exception as the reels: when the output says the photo numbers are "NOT checked". Then one question, with buttons: "Bring them over?" [Yes, bring them over] [Not now].

3. **Only on their yes:**

```
python3 <scripts>/bring_older_designs.py bring
```

Then say what came over, and show the shoot's carousel designer or stories designer so they see it (`parts/designer.md`, `parts/stories-designer.md`). When a design was added beside ones they already had, the page still opens on theirs: say "it's under My designs (My story sets for stories), called <the name the output gave>", so they don't see the same page as before and think nothing happened.

What it promises, so you can say so: the older records are only read, never changed. Nothing here is written over: every design that comes is added beside whatever the shoot has, under its own name (a name that is taken gets "(older)" after it), and no design, template or saved slide of theirs is touched. Every photo is matched by its file name, never by its old number. Running it again brings nothing twice.

- **A design that comes over is not saved yet.** It can be opened and changed, and Save slides (Save stories) makes a new set from it. The slides and stories they saved before are still in the shoot's Carousel and Stories folders, exactly as they were; nothing says which of them a design made, so never tell them a brought design "is" one of those sets.
- **"That frame comes over empty":** the older design used a photo that is no longer among the shoot's photos. Everything else on the design came; that one frame is empty, and the designer says a photo was dropped when it opens. If they put the photo back in the shoot's Photos folder, they drop it into the frame themselves.
- **"Can't be brought", with a reason:** a design that would not look the same here is left where it is, never bent to fit: more slides than a carousel holds (20; stories 40), something on it today's designer has no place for, a photo number the older page's own list doesn't have. Say which design and why in plain words, and that it can be laid out again in the designer. Don't open, mend or copy the older record yourself.
- **When the photo numbers can't be checked** (the output says the older page's own list of photos isn't there): the same two steps as the reels. Ask: "After you first opened this shoot on the older pages, did you ever add photos to it or take any out?" If they did, or aren't sure, the designs with photos on them stay where they are (a design with only words still comes). Only if they say no, never: `look --shoot "<shoot>" --photos-unchanged`, read the file names it lists for each design back to them, and only on their yes run `bring --shoot "<shoot>" --photos-unchanged --names-confirmed`. Never add `--names-confirmed` on your own judgment. One yes is for one shoot: always name the shoot with `--shoot`, one shoot at a time. If `--names-confirmed` would cover more than one shoot, bring stops ("STOP: --names-confirmed is their yes to ONE shoot's photo names") and changes nothing; do each shoot by itself, reading its own names back first.
- **"The older page's list of this shoot's photos is there but can't be read":** the older list is on the drive but damaged or cut short. That is not the same as no list: name order is not offered, and `--photos-unchanged` does nothing for that shoot. The designs with photos stay where they are (a design with only words still comes). Check the drive and run it again; if it says the same, say so plainly.
- **"This shoot's own numbered list of photos here is there but can't be read":** the post kit's own list of photos can't be read right now. Nothing at all is brought for that shoot and its photos are not numbered again, on purpose (new numbers would change what its reels and designs mean). Check the drive is plugged in and run it again. If it says the same, stop there and say so plainly; never number the shoot again yourself to get past it.
- **"Comes over as one more":** an older design by the same file name was brought before, and the one there now is not the same (they changed it on the older pages afterwards, or this is another older folder, named with `--from`). It is added beside the one brought before; nothing is replaced. Say so, so two alike designs don't surprise them.
- **"One of this shoot's own carousel designs here is there but can't be read":** a design in the post kit can't be read right now (the drive, or a file that was cut short). Nothing was brought for that shoot's carousel designs (or its stories) and nothing was written; that is on purpose. Check the drive is plugged in and run it again. If it says the same, stop there and say so plainly.
- **A template** comes over as a template of theirs: it is under Your templates in + New design (+ Add stories for a story template), in every shoot. With `--shoot` the templates wait for a run without it.
