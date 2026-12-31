# Making stories: the stories designer

Part of the Assistant's instructions. The first-thing checks, the rules and how you talk are in SKILL.md and apply here too.

When they ask what something on the stories designer does or says, or how to do something on one of these pages (which button, where it is), read `parts/pages/stories-designer.md`.

**The photographer chooses; you pick only when they ask.** These pages are where they choose, and every change is saved to the kit as they make it, so nothing is lost if a page is closed. Nothing is picked for a reel, a carousel or stories until they ask for it, by pasting the line a page gives them or in their own words. When they do ask, choosing and ordering the photos is your job, done the way `../../shared/curating.md` says. A shoot with no post kit has no page: make the kit first (`parts/post-kit.md`, or the reel skill's Step 1 for a reel on its own).

The plain stories `kit.py build` makes (one photo each) are changed the same way; the stories they make themselves are in the stories designer.

If the page can't show a shoot ("I can't find that shoot's posts", no photos yet, photos that couldn't be got ready), read `parts/arrange-shared.md`.

On a Windows PC, what a PC changes in the stories designer is in `parts/on-a-pc/designer.md`: read it when you reach it.

## Making stories: the stories designer

The designer has a second shape for Instagram stories: each box is one 9:16 story, and they make the stories themselves on the computer instead of on their phone. It is theirs to drive, like the carousel's designer: you open it and step back. **A shoot's stories come in sets**, the way a carousel has designs: each set has a name, "My story sets" lists this shoot's sets, and "+ New set of stories" starts another beside the ones they have. A set they made is never replaced by a new one. A shoot whose stories were made before sets has them as its first set, just as they were.

**When to open it.** "Make my stories", "lay out my stories", "design my stories", "add text to my stories", "put words on my stories", or anything else that means they want to make the stories themselves. They can get there without you: the kit page's **+ New stories** starts a set (**Make my stories →** on a post kit with nothing made yet), a press on a set's cover there opens that one, and Stories is in the shoot's row at the top of the designer. A shoot with no post kit has no designer; make the kit first (`parts/post-kit.md`).

```
python3 <scripts>/design.py open "<kit>" --kind stories [--design <id>]
python3 <scripts>/design.py show "<kit>" --kind stories
python3 <scripts>/design.py took "<kit folder>" --kind stories
python3 <scripts>/design.py tidy "<kit>" --kind stories
python3 <scripts>/design.py story-note "<kit>" [--design <id>]
python3 <scripts>/design.py story-fill "<kit>" --photos 3,8,12 [--design <id>] [--replace]
```

(`story-note` and `story-fill` are `design.py note` and `design.py fill` with `--kind stories`, the carousel's two commands in `parts/designer.md` spelled for stories; either spelling works.)

**open** gets the page ready (it numbers the photos if that hasn't been done, makes the small copies the page shows, and starts the page server if it isn't running) and prints the page's address on its last line. With no `--design` it opens the set that was changed last; `--design <id>` opens one set by its id (`show` lists every set with its id and name). Load it in the Claude app's browser pane and bring the pane forward (never Chrome). If the line above the address starts `NEW:`, the shoot had no stories yet, and the page opens on its "Add stories" window; say: "Your stories are on the page beside us. Pick how the first one starts: a blank story, one photo per story, or one of the layouts. Press \"+ Add stories\" any time to add more after the last one." If it starts `THEIRS:`, say: "Your stories are on the page beside us, just as you left them." There is nothing to wait for and no question to ask.

**What the page does by itself.** "+ Add stories" puts what they pick after their last story and never replaces anything. Any words on a story are theirs to write, and you never fill them in. **Gallery delivered, Seamless swipe, Grid to full and My editing queue are no longer offered**; a set made from one of them before opens exactly as it was, and nothing in the window fills itself from the editing queue. If they ask for one of those by name, say it is no longer in the window and point at what is nearest (The full story, or the single stories). Adding, removing and moving a story, Undo and Redo, Save just this story and the rest are theirs to do on the page, as in the carousel's designer. "Save stories" puts the whole set in the kit's Stories folder, named after the set ("Beach stories - 01.jpg", "... - 02.jpg"). **Nothing made earlier is replaced:** the plain stories, Canva's stories, anything they put in that folder and every set saved before stay where they are, and a set saved again after a change is a new set beside the first ("Beach stories (2) - 01.jpg"). The kit page then shows the set that was saved last as the stories, whichever set it came from. Everything else (saving as they work, "Already saved as ...", a photo exported again, a save cut off part way, "Too many unfinished saves", fonts and brand colors, Save as template, which keeps a story's templates apart from a carousel's, + Add photos and its numbers) works as it does in the carousel's designer: read `parts/designer-shared.md` (works the same for stories with `--kind stories`), with `--kind stories` on each command. A story saved on its own is listed by `design.py show "<kit>" --kind stories` as "Story 3 on its own".

**Fonts and Your logo** (beside Brand colors; the page is the one way, no chat command): `parts/designer-shared.md`.

Before any pick, read their style notes (`style_notes.py show`) and their answers (`about_you.py show`; curating.md).

**"Pick my story photos for <shoot>"** (and "..., and follow my note") is the line the page gives them to copy, from **"Let the Assistant choose the photos"** beside the photos' heading. The box there has "Tell the Assistant what you want", which is optional; what they type is kept with the set, and the line ends ", and follow my note" only when they wrote one. Choosing and ordering the photos is your job (rule 11); the note is theirs and outranks your taste. On a single post's stories designer the line is "Pick from my library: ..." instead, and it goes the library way: the reel skill's "Pick from my library, for a single post" (`../assistant-make-a-reel/library-and-vault.md`), never `story-note` or `story-fill` on the Single posts kit. Elsewhere, do it in this order:

1. `design.py story-note "<kit>"`. It prints **THEIR NOTE** word for word (or that there is none), the **SET** it is about with its id (the set they pressed Copy on, or changed, last, unless you name another with `--design`; with several sets it lists them, and if you can't tell which one they mean, ask one short question), and the **FRAMES** in the order they are filled, each with the story it is on ("stories 1 to 3" is one frame lying across three stories), whether it wants a tall or a wide photo or takes any, and the photo it already has.
2. `kit.py sheet "<kit>"`, then `ideas.py closer "<kit>"` and read every sheet (once per shoot; after that `ideas.py look "<kit>" --notes` prints what was seen), with `../../shared/curating.md` in mind: the best photos on their own merit, and a good mix that reads as a story from the first tap to the last (the most beautiful first, wide, then closer, a detail, ending strong on one of the best; no twins). Never photo by photo (the core's rule 4). Follow their note first: "start with the big laugh, then the details" decides the order. If the note asks for something you can't find in the photos, say so in a line and pick the nearest; never pretend.
3. Give each frame a photo of the shape it wants (a tall frame a tall photo; the wide frame of Seamless swipe one wide photo that can stand being cut in three).
   **No frames, or PLAIN** (`note` says so: only full photos, one to a story): choose layouts instead from `ideas.py layouts --kind stories` (wide photos in wide frames, an opener, a closer), as a file, and run `design.py story-fill "<kit>" --layouts <file> --design <id>` (`--replace` on a PLAIN set; its words stay). `--photos` alone there is laid out by rule.
   **"Here's what I'd change..." about the layouts, on a set you laid out:** new layouts the same way, `design.py story-fill "<kit>" --layouts <file> --design <id> --replace` (their words and logo stay).
4. `design.py story-fill "<kit>" --photos N,N,N --design <id>`, the numbers in the frames' order. It fills the **empty** frames (a set with no frame: step 3). `--replace` puts your pick into every frame: only when they asked you to choose again. It refuses a pick that doesn't fit (too many photos, a number not on the sheet, a photo twice, or already in the set) and changes nothing then; the very same command again answers `SAME:`; the set before your pick is kept beside it.
5. Check it: `ideas.py proof "<kit>" --design <id> --stories`; fix a cut face with `--replace`. The open page shows your pick by itself. If the page is not open, or it has not changed after a moment, run `design.py open "<kit>" --kind stories --design <id>` and load the address in the pane. Then say one or two lines, not a list of numbers: "Your stories are filled in beside us: six photos, opening wide on the lake, in close for the laugh, ending on the walk back. Move anything you like."

**You never touch the words.** `story-fill` changes photos only: it never adds, changes or removes a text box, and neither do you. If their note asks for words on a story ("put the date on the first one"), fill the photos and say: "I've put the photos in. The words are yours: click a story and press + Add text."

**The words on a story are theirs.** The same rule as on a slide: you never put words on a story, never write a line for one, and never suggest a name, a date or a moment they did not give you. "Behind the scenes" or "sneak peek" is theirs to type. If they ask what a story should say, ask what they want to say; they type it on the story themselves. Stories get no written words from you (`parts/words.md`), and there are no story lines waiting anywhere.

**Canva is a separate finish.** Filling their Canva template (`parts/canva.md`) still starts from the kit's plain photos, never from laid-out slides. They can use either, or both; each leaves the other's slides alone.
