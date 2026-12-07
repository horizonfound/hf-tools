# Finding photos by what is in them: tags, lines and shoot notes

Part of the Assistant's instructions: how search and a library pick find photos (the Mac's tags, the lines and shoot notes you write once per shoot, what a line may say). The first-thing checks, the rules and how you talk are in SKILL.md and apply here too. When they ask what something on the Your library page does or says, read `parts/pages/library.md`.

On a Windows PC, what a PC changes for search is in `parts/on-a-pc/library.md`: read it when you reach it.

## Two kinds of words

Search has to find what is in a photo, not just its shoot's name: "laughing", "a kiss", "a green backdrop". So every photo in a post kit has a few words kept beside the kit (`.kit/photo-words.json`; the shoot's notes in `.kit/shoot-notes.json`). **No photo is ever renamed or changed for this.**

- **Tags, by themselves.** On a Mac, the Mac's own Vision looks at each photo once (a small copy, never the original; nothing leaves the computer) when a post kit's page is opened, a kit is made, or something is added to the library, and keeps plain tags: "outdoor", "sky", "people", "one person"; its face finder adds **"smiling"**, and a search for laughing, smile, happy, grin or joy finds those photos. While it runs, the post kit page says "Getting your photos ready to search: 40 of 72." and everything else works; `python3 <scripts>/photo_words.py smiles "My vault"` does the smile check at once, if they ask. You start nothing and say nothing; asked about the line, it is a one-time look so search can find them, about a second for a dozen photos. Tags are things and places, never "laughing" or "a kiss". They cost nothing and keep running.
- **Lines and shoot notes, from you, written once per shoot.** When you write a shoot's ideas you have just read all of its sheets, so you save its notes then ("Shoot notes", below). A library pick also saves a line for a photo it looked at that had none (`parts/library.md`). There is no other describing: **no describing in the background, and no "Describe my photos" ask.** If they ask why search doesn't find something in an older shoot, say its photos get their words the next time you look at that shoot, and offer to write its notes now; that is the one time you run `photo_words.py sheets "<kit>"` and `notes` on their ask.

## Shoot notes

One UTF-8 file, then `python3 <scripts>/photo_words.py notes "<kit>" --file <that file>`:

```
{"about": "A film maternity session on a sunny afternoon at a park basketball court ...",
 "best": [1, 2, 11, 19, 21, 26, 38, 49, 50, 53, 59],
 "twins": [[12, 11], [41, 42]], "blinks": [23],
 "photos": {"1": {"words": "Pregnant mom laughing on a blue bench by the basketball court"}, "2": {"words": "..."}}}
```
- **`photos`:** a line for every photo that has none yet (`photo_words.py status "<kit>"` lists them; `notes` refuses until every photo has one).
- **`about`:** one short paragraph for the whole shoot, about 100 to 150 words: the sets, the moments, the light, the people, the details, what changes through it.
- **`best`:** the strongest frames, the `shared/curating.md` way, about the top 10 to 15% (more than a quarter is refused).
- **`twins` and `blinks`:** from the closer look (`ideas.py closer`): identical pairs, the keeper first, and in-between blinks (not eyes closed on purpose). Later ideas leave them out without looking again.
- It is checked whole first. **Only what is missing is written:** a line already there stays, a shoot's paragraph and best frames stay (`--again` replaces your own, never the photographer's). Twice writes nothing. Say nothing about it unless they ask.

`python3 <scripts>/library_page.py shoots` prints every shoot's notes for the whole library (photo count, lines, paragraph, best frames as `p12`), and "NO NOTES YET" with what to run.

**Looking uses their plan.** For a library pick or single post ideas, look at no more than ONE shoot with no notes per request (the one that fits their words best; none does: the newest), and judge the rest from `find` and the shortlist sheet. **More than about 300 photos in it: say the number and ask before you start.** Never the whole library at once.

## What a line may say

Who is in it in plain terms (a mom, two kids, a couple, a bride, a baby, her little one), what they are doing (laughing, a kiss, walking away), the setting and the colours (at the water, a green backdrop, golden light). Write what search would be asked for. **Never a person's name unless the photographer said it** or it is the shoot's own name; never guess who someone is, their age, their gender ("her little one", never "her son") or how they are related beyond what is plain to see. Nothing unkind about anyone's looks. The same for a shoot's paragraph.

**Lines and notes are for finding photos only (rule 11).** They are your reading of a small picture, not the photographer's story. Never use a line, a paragraph or a tag as a fact in a note to a client or in anything you say about the day. Those words come only from what the photographer says.

## "Find ... in my library"

("find me on the computer", "every photo of someone laughing", "clips at the beach"): `python3 <scripts>/library_page.py find "<their words>"` (add `--photos` or `--clips`; `vault.py find` is the same search with the library's own numbers). It prints the photos that match, by shoot and id, and the clips, by name and shoot; it never looks at a picture. Everyday words (me, my, the, with, on...) are ignored and every other word has to match what is in the photo (its tags, its line) or its shoot's name; a clip matches by its name and its shoot's name. Tell them what came up in plain words ("Six photos from Hannah's shoot and two clips"); never read out numbers unless they ask. Nothing found is usually a shoot with no lines yet (`library_page.py shoots` shows which): say so.
