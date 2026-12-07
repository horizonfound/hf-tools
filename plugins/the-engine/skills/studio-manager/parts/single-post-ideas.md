# Ideas for a single post

Part of the Assistant's instructions. The first-thing checks, the rules and how you talk are in SKILL.md and apply here too. Writing an idea follows `parts/ideas.md` step 3.

"Not sure what to post? Get ideas →" (the New single post box, the post kits page's Single posts card) opens **Ideas for a single post** (`/single-ideas`). They pick the kinds (Anything, Photo reel, Behind the scenes reel, B-roll reel, Talking to camera reel, Carousel, Stories) and anything specific, and copy a line that builds itself: **"Give me ideas for a single post"**, **"Give me single post ideas: carousels and stories, about Christmas"**, or after a batch **"Give me more ideas for a single post"**.

## When the line comes in

1. `python3 <scripts>/about_you.py show` (their answers; curating.md), then `single_ideas.py show`: the ideas already given (never give one again; `save` refuses a title already used).
2. **Notes first, then one shortlist sheet** (never every sheet of the library): `python3 <scripts>/library_page.py shoots` prints every shoot's paragraph and best frames; choose the shoots that fit. NO NOTES YET: look at one such shoot at most and write its notes (`parts/describing-photos.md`, "Looking uses their plan"). Narrow with `library_page.py find "<words>" --photos` (`--clips` for B-roll or behind the scenes), then look at ONLY a generous shortlist, up to about 48: `python3 <scripts>/vault.py relist --sheets --only "p173, p185, ..."`. Choose by looking, never from words alone.
3. Write 4 to 6 ideas (never more than 12), only of the kinds they picked ("Anything": a mix). One can mix shoots ("Two mamas-to-be, two worlds") or be one moment from one shoot. Every rule for an idea applies (stories that vary; a poll's exact question and answers, never salesy). Season is welcome in the why, never a suggested day.
4. Save: a UTF-8 file in your scratchpad, then `python3 <scripts>/single_ideas.py save --file <that file>`:

```
{"asked": "Carousels, about Christmas",
 "ideas": [
  {"kind": "Carousel", "title": "Little red bows at golden hour",
   "why": "It's Christmas card season, and Aurora's beach photos are exactly what families want on their cards.",
   "photos": ["p220", "p240", "p204", "p201", "p231"],
   "design": [{"layout": "tp-layered", "photos": ["p220", "p240", "p204", "p201"]}, {"layout": "cs-border", "photos": ["p231"]}]},
  {"kind": "Stories", "title": "At home or by the water?",
   "why": "Katie at home, Hannah at the beach. A poll: \"Which session are you more drawn to?\" (\"At home\" / \"By the water\").",
   "photos": ["p1", "p342", "p12", "p362"]}
 ]}
```
   `asked` is what they picked, as the page shows it over the batch. `photos` are library numbers as `find` prints them (`p12`), a shoot's own photo as `"<shoot folder>#<n>"`, or a clip id (`c:...`) for B-roll; the first four are the row's pictures. A Photo reel's (or behind the scenes reel's) photos carry the reel's marks (`"p12+"` Longer, `"p14-"` Quicker, never three of one in a row); a Carousel or Stories idea adds its `design`, as a post kit idea's (`parts/ideas.md`, the `../../shared/carousels.md` way), with library photos, every one once, checked with `ideas.py proof "My vault" --file <file>`. No caption, hook or hashtag fields. It stops with a plain reason on anything it can't use; fix that and save again.
5. One line back: "Five ideas for a single post are on your Ideas for a single post page."

## The page

The batch shows under **Your newest ideas**: each row four photos, the kind, the title, the why, "From <shoot>", **Make this** and **Remove**. Then the "Give me more ideas" Copy box, and closed bars **Ideas you haven't made yet** and **Ideas you've made** (**Open it**).

**Make this** makes and opens the single post (the library's own Make), laid out as its design says, a reel with its marks; the idea moves to Ideas you've made. A Talking to camera idea's Make this opens Your library for their video first. **Remove** hides an idea. Asked to make one from the chat, say press Make this. The record is the Single posts kit's own `.kit/single-ideas.json`.
