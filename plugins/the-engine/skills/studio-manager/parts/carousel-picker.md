# The carousel's picker: changing which photos are in the carousel and their order

Part of the Assistant's instructions. The first-thing checks, the rules and how you talk are in SKILL.md and apply here too.

When they ask what something on the carousel's picker or the designer does or says, or how to do something on one of these pages (which button, where it is), read `parts/pages/designer.md`.

**The photographer chooses; you pick only when they ask.** These pages are where they choose, and every change is saved to the kit as they make it, so nothing is lost if a page is closed. When they do ask, choosing and ordering the photos is your job, done the `../../shared/carousels.md` way. A shoot with no post kit has no page: make the kit first (`parts/post-kit.md`, or the reel skill's Step 1 for a reel on its own).

The kit page has no door to the carousel's picker (a carousel's cover opens the designer); open the picker for them when they ask to change or reorder the carousel's photos.

If the page can't show a shoot ("I can't find that shoot's posts", no photos yet, photos that couldn't be got ready), read `parts/arrange-shared.md`.

On a Windows PC, what a PC changes in the carousel's picker and the designer is in `parts/on-a-pc/designer.md` (the picker's small pictures: `parts/on-a-pc/reel.md`, "The pages where they move a reel's or a carousel's photos"): read it when you reach them.

Laying the slides out by hand (the designer, their own words on the slides) is in `parts/designer.md`.

## The carousel's page

```
python3 <scripts>/arrange.py open "<kit>" --piece carousel
python3 <scripts>/arrange.py apply "<kit>" --piece carousel
```

**When to open it:** whenever they want to change which photos are in the carousel or their order and would rather do it themselves: "change the carousel", "reorder the slides", "let me pick the carousel photos". **open** gets the page ready (it numbers the photos if that hasn't been done, makes the small copies the page shows, and starts the page server if it isn't running) and prints the page's address on its last line; the page shows the kit's carousel pick. **Pick the carousel only when they ask you to** ("pick the carousel for me", "you choose"): then save yours first with `kit.py picks "<kit>" --carousel ...`; otherwise open the page as it is and they put the photos in. Load the address in the Claude app's browser pane, bring the pane forward (`mcp__ccd_view__show_pane`, pane `preview`; never Chrome), and say, when you picked: "My pick for the carousel is on the page beside us: 7 photos, in the order people will swipe. Move anything you like, then press \"I'm happy with this order\"." When you did not: "The carousel's photos are on the page beside us. Put in the ones you'd like, in the order people will swipe, then press \"I'm happy with this order\"." There is nothing to wait for and no question to ask: the page does the rest.

**What the button does.** "I'm happy with this order" makes the slides: the plain slides in the kit's Carousel folder are then in their order, and the earlier plain slides are moved into the kit's hidden folder (never deleted). Canva's slides, and any file in that folder that isn't named like one of this shoot's slides, are left where they are. A plain slide they have edited and saved under its own name counts as a slide: if its place in the order changes it is moved into the hidden folder with the others, kept exactly as they saved it, and you can fetch it back for them (`kit.py set-aside "<kit>"` lists what is theirs, `--bring-back "<name>"` returns one). When a command says a file set aside wasn't the Assistant's own work, tell them and ask; never bring it back unasked. The kit page and the posting queue's picture follow by themselves. If a photo can't be read (the drive is unplugged), the page says which one and that the Carousel folder was left as it was; nothing is half done.

**A line `ARRANGED: <kit folder> | carousel | 7 photos`** from `home.py pending` means they pressed that button. Run `arrange.py apply "<kit folder>" --piece carousel`. It makes sure the slides are in the order the button was pressed on (they almost always already are, and then it changes nothing), clears the line, and prints the order and what it did. Then one line: "Your slides are in the new order: 7, in the Carousel folder."

- **If it printed a line starting `Canva:`**, the kit's Canva slides were made from another order than the carousel has now, so ask: "Your Canva slides still show the old photos. Want me to fill your template again?" [Yes, redo them] [Leave them]. On yes, read `parts/canva.md` and fill the carousel template again from the new order (its last step, `canva_kit.py note`, is what tells the Assistant the Canva slides are up to date again; the line then goes from the page by itself). apply prints this line every time it is true, whether or not it changed anything itself. The page tells them the same thing in its own words: say "redo the Canva carousel" to the Assistant; that phrase means this.
- **If it printed a line starting `Page:`**, they pressed the button and then moved photos again without pressing it. The slides are the order they pressed on; what they moved afterwards is still on the page, not made (the page has told them to press the button again when it's right). Say so and ask: "Your slides are in the order you pressed the button on. You've moved a few photos since. Want the slides the way the page is now?" [Yes, as it is now] [Leave them]. On yes: `arrange.py apply "<kit folder>" --piece carousel --as-it-is`.

They rearranged the carousel but never pressed the button, and tell you so ("I changed the carousel"): run the same `apply`. With no press waiting, it takes the order as they left it and makes the slides.

**If they would rather say it than drag it** ("swap the third slide for the one of the dog"): `kit.py picks "<kit>" --carousel ...`, then `kit.py build "<kit>"`. build makes the new slides and sets the earlier ones aside the same careful way, and says how many. A fresh pick from you replaces what is on the page, and the order they had is kept (`arrange.py earlier "<kit>" --piece carousel`). A carousel holds at most 20 photos (Instagram's limit); `kit.py picks` refuses more.

**If apply or build stops**, it says why in one line, and nothing was lost:

- **"...were not finished: ... run this again to finish"**: something about the drive stopped it half way (the drive is full, a folder can't be written to, the drive was unplugged). The line says which. Once that is put right, run the same command again and it finishes from where it stopped.
- **"... has a name a new slide needs"**: a file of theirs in the Carousel folder has the same name as one of the new slides (their drive treats capital and small letters as the same). Nothing was moved; if a move had already begun, the earlier slides were put back and the line says so. The line names the file. Tell them, and ask them to rename it or move it out: "There's a file in your Carousel folder called \"<its name>\" that has the same name as one of the new slides. Could you rename it or move it somewhere else? Then I'll finish." Then run the same command again. The page says the same without the file's name and sends them to you.
