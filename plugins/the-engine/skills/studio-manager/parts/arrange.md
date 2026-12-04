# Changing the photos on a page: which part to read for each page, and the ARRANGED lines

Part of the Assistant's instructions. The first-thing checks, the rules and how you talk are in SKILL.md and apply here too.

When they ask what something on the reel page, the vault's or a single post's reel page, the carousel's picker, the designer or the stories designer does or says, or how to do something on one of these pages (which button, where it is), read `parts/pages/reel-page.md` (the reel page, the vault's and a single post's reel page), `parts/pages/designer.md` (the carousel's picker and the designer) or `parts/pages/stories-designer.md` (the stories designer). A reel opened from Your posting calendar carries the idea's banner and **Matches the idea** on a vibe; what it shows is in `parts/pages/ideas.md`, "What a tap on a calendar post opens".

**The photographer chooses; you pick only when they ask.** These pages are where they choose, and every change is saved to the kit as they make it, so nothing is lost if a page is closed. Nothing is picked for a reel, a carousel or stories until they ask for it, by pasting the line a page gives them or in their own words. When they do ask, choosing and ordering the photos is your job, done the way `shared/curating.md` says. A shoot with no post kit has no page: make the kit first (`parts/post-kit.md`, or the reel skill's Step 1 for a reel on its own).

**Each piece has its own page.**
- **The reel: the reel page** (`reel_page.py`). The reel's photos in the order it plays (their own, or your pick once they have asked for one), the song, the vibe, and **Make my reel**, which makes the CapCut project there and then. Read `parts/reel-page.md`; for the vault's or a single post's reel page, `parts/reel-page-vault-and-single.md`.
- **The carousel: the carousel's picker** (`arrange.py --piece carousel`). The carousel's photos in the order people swipe (theirs, or your pick when they asked for one); "I'm happy with this order" makes the slides. Read `parts/carousel-picker.md`, "The carousel's page".
- **The carousel's designer**, where they lay the slides out by hand and add their own words ("lay out my carousel", "design my carousel", "add text to my slides"): read `parts/designer.md`, "Laying out the slides: the designer". A single post is one slide made there ("make a single post").
- **The stories designer**, the same page made for Instagram stories ("make my stories", "lay out my stories", "design my stories", "add text to my stories", and the line its page gives them, "pick my story photos for <shoot>"): read `parts/stories-designer.md`.

The plain singles `kit.py build` makes (the Singles folder) have no page of their own; they are changed by saying it, and you run `kit.py picks` again (a single post they lay out themselves is made in the designer, "A single post" in `parts/designer.md`). The plain stories `kit.py build` makes (one photo each) are changed the same way; the stories they make themselves are in the stories designer. (The older reel picker, `arrange.py --piece reel`, still works if you run it by name, but nothing links to it and you don't open it.)

They can also get to the reel page without you: the kit page's Reels card ("Create my reels →", or "Create another reel →" once any reel of the shoot is made) opens it. The kit page has no door to the carousel's picker (its Carousel card opens the designer); open the picker for them when they ask to change or reorder the carousel's photos. A post kit being made opens only the kit page (`parts/post-kit.md`): never a picker or the reel page in the same breath, and never a pick.

## A line ARRANGED from `home.py pending`

**A line `ARRANGED: <kit folder> | reel | 12 photos`** from `home.py pending` comes only from the older reel picker, opened by name. Run `arrange.py apply "<kit folder>" --piece reel` (it puts their order into the kit as the reel's pick and clears the line), then `reel_page.py open "<kit folder>"`, load it in the pane, and say: "Your order is on the reel page beside us. Add your song, pick the vibe, and press Make my reel."

**A line `ARRANGED: <kit folder> | carousel | 7 photos`** from `home.py pending`: read `parts/carousel-picker.md`, "The carousel's page", and do what it says for that line (`arrange.py apply`, the `Canva:` and `Page:` lines, and what to do if apply stops).

**A line `ARRANGED: <kit folder> | design | 7 slides | Beach carousel 1`** from `home.py pending` means they pressed Save slides. The parts are the kit's folder name, the word `design`, how many slides, and the name the set was saved under. There is nothing for you to make: the slides are already in the Carousel folder. Say one line, "Your 7 slides are saved in the Carousel folder as \"Beach carousel 1\". Nothing was replaced.", and run `design.py took "<kit folder>"`, which clears the line. Give it the kit's folder name exactly as the line has it; that works even if they have renamed the shoot's folder since. Never run `arrange.py apply` for a `design` line. A second save before you have said so leaves one line, naming the newest set.

**A line `ARRANGED: <kit folder> | stories | 6 stories | Beach stories`** from `home.py pending` means they pressed Save stories. There is nothing for you to make. Say one line, "Your 6 stories are saved in the Stories folder as \"Beach stories\". Nothing was replaced.", and run `design.py took "<kit folder>" --kind stories`, which clears the line. Give it the kit's folder name exactly as the line has it.

## If the page can't show a shoot

If the page can't show a shoot ("I can't find that shoot's posts", no photos yet, photos that couldn't be got ready), read `parts/arrange-shared.md`.
