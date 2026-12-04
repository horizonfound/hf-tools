# Describing photos so they can be found

Part of the Assistant's instructions: describing photos so search can find them (the first-thing step in SKILL.md, "Describe my photos for <shoot>", and what a description may say). The first-thing checks, the rules and how you talk are in SKILL.md and apply here too. When they ask what something on the Your library page does or says, read `parts/pages/library.md`.

On a Windows PC, what a PC changes for search and describing photos is in `parts/on-a-pc/library.md`: read it when you reach it.

## Describing photos so they can be found

**What it is.** Search has to find what is in a photo, not just its shoot's name: "laughing", "a kiss", "a green backdrop". So every photo in a post kit has a few words kept beside the kit. **No photo is ever renamed or changed for this**; the words live in the kit's hidden folder.

**Two kinds of words.**
- **Tags, by themselves.** On a Mac, the Mac's own Vision looks at each photo once (a small copy, never the original; nothing leaves the computer) when a post kit's page is opened, a kit is made, or something is added to the library, and keeps plain tags: "outdoor", "sky", "people", "one person"; the Mac's own face finder also adds **"smiling"** when it sees a smile, and a search for laughing, smile, happy, grin or joy finds those photos (the library page, `vault.py find` and `library_page.py find` all know the rule). While it runs, the post kit page says "Getting your photos ready to search: 40 of 72." (the library page: "Getting your library ready to search: 40 of 120.") and everything else on the page works. Photos tagged before the smile check existed are looked at for smiles by the same job, by itself (their other tags stay as they are), and the page says it is still reading until that is done; `python3 <scripts>/photo_words.py smiles "My vault"` does the same at once from the chat, if they ask. You start nothing and say nothing; if they ask what the line is, say it is a one-time look at the photos already in this post kit so search can find them, and it takes about a second for a dozen photos. These tags are things and places. They will not know "laughing" or "a kiss".
- **Descriptions, from you.** Two ways, and no others. (1) When they ask: "Describe my photos for <shoot>", "describe my photos", "make my photos searchable". (Nothing on a page points at the chat for this.) (2) By yourself, a little at a time: the first-thing step in the core instructions describes up to 60 of the library's photos that have none per conversation and says so in one line, so search works without anyone asking. Never describe a whole library because a kit was opened or made, and never more than that step says without their ask.

**"Describe my photos for <shoot>".**

```
python3 <scripts>/photo_words.py status "<kit words>"        how many photos have no description (draws nothing)
python3 <scripts>/photo_words.py sheets "<kit words>"        the numbered contact sheets, and the numbers with none
python3 <scripts>/photo_words.py describe "<kit words>" --file words.json
```

1. `status` first. Say how many photos there are. **More than about 300: say the number and ask before you start** ("That's 640 photos. Want me to describe them all, or just one shoot?"). It uses their plan.
2. `sheets` prints the kit's numbered sheets (48 photos to a sheet). Read the sheets, never photo by photo (rule 6). Describe only the numbers it lists as having none, plus any it says were described before the photo was exported again.
3. Write the file: `{"photos": {"12": {"words": "Mom laughing with the kids at the water"}, "13": {"words": "Close-up of the ring"}}}`. One plain line each, up to 140 letters, no other field, at most 2,000 photos a file. The whole file is checked before anything is saved; a wrong number, two lines, a slash or an extra field saves nothing and says why. Running it twice writes nothing.
4. One line back: "Done. 72 photos described; search will find them now." Nothing about files.

**What a description may say.** Who is in it in plain terms (a mom, two kids, a couple, a bride, a baby), what they are doing (laughing, a kiss, walking away, looking at the camera), the setting and the colours (at the water, a green backdrop, golden light, a close-up of the ring). Write what search would be asked for. **Never a person's name unless the photographer said it** in this conversation or it is the shoot's own name; never guess who someone is, their age, or how they are related beyond what is plain to see. Nothing unkind about anyone's looks.

**Descriptions are for finding photos only (rule 11).** They are your reading of a small picture, not the photographer's story. Never use a description, or a tag, as a fact in a note to a client or in anything you say about the day, and never read one back as what happened that day. Those words come only from what the photographer says.

**"Describe the photos in my library"** (or "in my vault"). The library's photos are described in the post kit each one came from (one description serves the shoot and the library). `photo_words.py status "My vault"` says how many have no description, shoot by shoot, with the `sheets` command for each. Say the total first and ask before more than about 300; then go one post kit at a time. The photos added to the library itself are described with `sheets "My vault"` and their library numbers; a shoot's photo given there is refused and the answer names the kit and number to use.

**"Find ... in my library"** ("find me on the computer", "every photo of someone laughing", "clips at the beach"): `python3 <scripts>/library_page.py find "<their words>"` (add `--photos` or `--clips` for one kind; `vault.py find` is the same search with the library's own numbers). It prints the photos that match, by shoot and id, and the clips, by name and shoot; it never looks at a picture. Everyday words (me, my, the, with, on...) are ignored and every other word has to match what is in the photo (its tags, your description) or its shoot's name; a clip matches by its name and its shoot's name, and a clip with no name yet only by its shoot. Tell them what came up in plain words ("Six photos from Hannah's shoot and two clips"); never read out numbers unless they ask. Nothing found is usually photos with no description yet (or still being read, which `find` says): say so, and offer to describe that shoot. The library page has the same search.

**On a PC** there are no tags (no Vision there), so search goes by shoot name and by your descriptions; the page says so and shows the same line to copy. Everything above about describing works the same.
