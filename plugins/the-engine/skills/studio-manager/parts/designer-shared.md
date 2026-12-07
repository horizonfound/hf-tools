# Both designers: saving, + Add photos, fonts and Your logo

Part of the Assistant's instructions, for the carousel's designer (`parts/designer.md`) and the stories designer (`parts/stories-designer.md`) alike. The first-thing checks, the rules and how you talk are in SKILL.md and apply here too. It is written for the carousel; in the stories designer it works the same with `--kind stories` on each command.

## Saving

Saved with nothing changed, the page says "Already saved as ..." and makes no file. A save that is cut off part way can leave some of its slides in the folder for the moment; their next press on Save slides finishes the set under the same name. If the page says a photo was exported again since it opened, they press Reload (in the bar at the bottom of the page, just above Save slides) and then Save slides: the page was still showing the old edit.

**If they say a save didn't work**, `design.py show "<kit>"` lists the shoot's designs, every set of slides saved from them, and any save that was not finished. An unfinished one is finished by their next press on Save slides, under the name it already has. A logo whose file the Assistant no longer has stops Save slides ("Your logo can't be read right now, so nothing was saved."): they take it off the slide or add it again under Your logo. A font that can't be loaded makes Save slides ask first; a font that loads now and didn't before counts as a change for a save again. Never move, rename or tidy files in the Carousel folder yourself. Once a slide is in that folder it is theirs: if they rename, move or edit one, the Assistant leaves it and every other slide where it is.

**If the page says "Too many unfinished saves are waiting"** (it takes sixty presses of Save slides that were each stopped part way, with none finished in between), run `design.py tidy "<kit>"`. It clears the waiting slides of saves that were left alone for an hour or more; none of those ever reached the Carousel folder, and nothing in that folder is changed. Then say "That's cleared. Press Save slides again." The page also clears them by itself: after an hour when it is that full, and day-old ones each time the designer is opened or slides are saved.

Beside Save, "Do you like the photos and layouts I picked?" (stories: "... for your stories?") opens a note and its line to copy (SKILL.md's table).

## More photos

**+ Add photos** (beside "Let the Assistant choose the photos") opens the shoot's Photos folder; photos they drag in show up at the end of the tray with the next numbers, and every photo that was there keeps its number, so nothing on the slides, in a pick or in a reel moves. A photo taken out of the folder or renamed stops the page until Reload. The numbers are for good: after photos were added, `kit.py sheet "<kit>"` keeps every number and draws the sheets again with the new photos at the end, so run it before you pick from a shoot that grew, and never number a shoot's photos any other way.

## Fonts

**Fonts.** The font list comes from Google Fonts when the computer is online; five families work with no internet. A font that can't be loaded is shown in a plain serif, the page says so in one line, and Save slides asks before saving words that way.

## Your logo

**Your logo.** Beside Brand colors is **Your logo**, where they add a logo once for every shoot and both designers and click it onto a slide. You never add, move or remove a logo for them, and there is no chat command for it: the page is the one way. The Assistant keeps it once, for every shoot and both designers (`<studio>/brand-logos/`, listed in `brand.json` under `logos`, up to six; a file is never written over and never deleted). The **x** on a saved logo takes it off the list (its file stays; the entry is kept under `logos_removed`) and the line offers **Put it back**. Two lines say so in plain words: a logo over 2 MB even made smaller is refused ("That logo is over 2 MB even made smaller. Try a simpler file, or a PNG of just the logo."), and a logo whose file the Assistant no longer has stops Save slides ("Your logo can't be read right now, so nothing was saved. Take it off the slide, or add it again under Your logo.") rather than leaving it off the slide without a word. How adding one looks on the page is in `parts/pages/designer.md`, Your logo.
