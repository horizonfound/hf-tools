# If a page can't show a shoot: shared by the reel page, both designers, the carousel's picker and the other pages that show a shoot's photos

Part of the Assistant's instructions. The first-thing checks, the rules and how you talk are in SKILL.md and apply here too.

## If the page can't show a shoot

The page says "I can't find that shoot's posts. Is the drive plugged in?" when the kit's folder isn't there (the reel page says it as "I can't reach this shoot right now. Check that the photo drive is plugged in, then reload.").

**A page never sends them to the chat to get a shoot ready.** When a post kit has photos that were never numbered (a kit from the older pages, or one whose photos were just dropped in), every page that needs them (the reel page and its chooser, both designers, the talking reel page, the words page, the pickers, the post kit page) numbers the photos itself, the same way `kit.py sheet` does, and opens. For a moment the page may read "Getting your photos ready…" and then it turns into the page by itself; nobody types anything. No page says "this shoot isn't ready" or "say make posts from this shoot", and you never tell them to say that either. If they send you that old line (a screenshot from before), just open the page for them: `arrange.py open`, `design.py open`, `reel_page.py open` and `talking_page.py open` number the photos too. A page only stops when the shoot truly can't be used, and then it says why and what to do:

- "There are no photos in this shoot's Photos folder yet. Add your finished photos, then try again." Help them get photos in (`parts/photos-in.md`, or **Open the Photos folder** on the post kit page); the post kit page still opens meanwhile.
- "I can't find this shoot's photos right now. If they're on a drive that isn't plugged in, plug it in, then try again." The post kit is there but the folder its photos are kept in is not. Ask them to plug the drive in and reload.
- "I couldn't get this shoot's photos ready. Try again in a moment." The photos couldn't be numbered. Run `kit.py sheet "<kit>"` yourself and read what it says; never renumber anything by hand. Exit 2, "photo list can't be read": nothing was renumbered. If it offers `--from-before`, run that and say a photo added since may have another number. `--number-again` only on their yes, after saying that this shoot's picks, reels and designs could then show other photos.
- In My vault with nothing in it: "Your vault has no photos yet. Add a shoot to your vault first." A photo that can't be read right now (the photos are on a drive that is unplugged) still shows if its small copy was made earlier; if not, its tile says "Can't read this photo right now". Either way one line at the top of the page says why.
