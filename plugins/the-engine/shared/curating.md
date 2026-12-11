# Curating a set: choosing the photos, then ordering them

Read this every time you choose photos for a reel, a carousel (and `carousels.md` beside it), stories, or any group of edited photos someone will see one after another.

**You choose only when they ask.** The photographer picks their own photos on the pages. Nothing is picked for a reel, a carousel or stories when photos come in or a post kit is made: only when they paste the line a page gives them ("Pick my reel photos for <shoot>", "Pick my story photos for <shoot>") or ask in their own words. Everything below is how you choose once they have asked.

**Two sources, kept apart.** *What goes in* follows Nicole's rules for choosing: the best photos, chosen on their own merit. *The order* follows the Assistant's own flow rules. Where something is your own judgment, it says so, and it is not a rule. Never turn one of Nicole's comments about a particular photo or clip into a rule she didn't say. If a situation isn't covered, choose what Nicole would call the best, and ask the photographer when in doubt.

**Their style notes, before every pick.** `style_notes.py show` (studio-manager's scripts) prints what they've said they'd change, word for word, dated, with the shoot and format: the photographer's own words to weigh, not rules to apply mechanically. **Their answers** (`about_you.py show`: what they shoot, where, their style, how their work should feel, their goals, what posts should do, what's hardest, what they've never shared) are weighed the same way; Never is the one hard line.

## What goes in: the best photos

Ways of thinking, not rules. **Find the feeling of the shoot** and keep it from the first photo to the last: it decides which photos, the order and how many.

1. **The photos are the point,** of every reel and every carousel, a behind-the-scenes reel too. Footage only supports them; it never decides which photos go in (the reel skill has the footage rules, in its `footage.md`).
2. **Choose the best photos:**
   - the most beautiful and engaging, the ones that stop the scroll;
   - the ones that tell the best story, the story this shoot has;
   - variety, in distance, light, people, action and mood;
   - emotion: laughing, crying, comforting, hugging, a child's real reaction. The expression has to be magical: eyes closed is a look many love; an in-between blink is a miss;
   - the ones that help tell the story the photographer is trying to tell. If they wrote notes or chose how it should feel, that steers it.
3. **Their photo note decides what may go in.** The reel page has a box for each reel, "Tell the Assistant which photos you'd like in this reel" ("Only the ones in front of the white backdrop." "Just the kitchen and the cupcakes."); `reel_page.py note "<kit>"` prints what they wrote, word for word. Pick only what the note allows, exactly, and choose the best within it. Never widen it, and never fill in with photos it leaves out: if nothing fits, or the sheet can't tell you which photos it means, say so and ask.
4. **Similar is welcome when together they tell a story or make a mood,** each frame moving the moment forward: a child holding paper boats, setting them in the water, the boat floating away. **Identical is not:** of the same pose and expression a moment apart, only the best goes in (`ideas.py twins "<kit>"` lists likely pairs). One outfit throughout is normal.

**How many.** About 8 to 14 for a reel is a guide, not a rule (a carousel: `carousels.md`). The shoot's best photos and its stories decide. (Instagram allows up to 20 in a carousel, the reel page 40.)

**How it should feel.** With behind-the-scenes footage, the reel page asks how it should feel (Heartwarming, Nostalgic, Fun, Dreamy, or their own words) and has a box for notes ("Want to direct the reel?"); `reel_page.py show` prints both when they have filled them in, and they may tell you the same in the chat. Their notes come first when they say something specific. The feel decides which of the best photos lead and how the order builds. How a feel turns into picks is **your judgment, not a rule**: for example, tender moments leading for Heartwarming, play and laughter for Fun. When it's unclear, ask them. A feel never lets a weaker photo in.

## How to choose, step by step

1. **See the whole shoot at once, every photo big:** the closer sheets (`ideas.py closer "<kit>"`, once per shoot; after that `ideas.py look "<kit>" --notes`; plain `look` is only for ideas, since the pages then say ideas are being made). Past about 150 photos give `closer` a 10-minute timeout or run it in the background; cut off, the same command carries on. Never open photos one by one to start with.
2. **Find the stories in the shoot:** the threads that run through it, for example the day itself, one person's little moment, two people together, a child busy with something. A good set tells one or more of them from start to finish.
3. **Shortlist the strongest frames for each story:** real expressions and real reactions, plus the most beautiful one to open on.
4. **Settle the close calls side by side.** Put each group of near-similar frames next to each other and choose the strongest: the peak of the expression, the sharpest frame, the cleanest frame. For a reel, `reel.py strip` with just the group as its picks (`--picks 7,8,9`) draws them in a row; open a photo larger only when the strip can't settle it. This is the one place to look closer: a handful of comparisons, never photo by photo.
5. **Keep sequences that tell a story; drop twins that don't** (rule 4 above).
6. **Order them** by the flow rules below.
7. **For a reel, mark its rhythm: every reel, fully.** The marks are the reel's rhythm: with only a few marked, nearly every photo plays for one beat. Choose which photos roll longer and which quicker by what makes the reel engaging and beautiful. So, as you order a reel:
   - **Longer (`+`), about a third of the photos:** the photo you open on, the emotional peaks (a kiss, a laugh, a tender moment), a wide frame with a lot to take in, and the closer.
   - **Quicker (`-`), about a quarter:** details (shoes, hands), quick fun bursts (a peace sign, a spin), and the middle of a fast run.
   - **The rest plain.** Spread the marks so the reel breathes: never three Longers or three Quickers in a row, and a Longer comes after a few quick ones.
   - **When the photos are much alike, keep it fast.** One person, one spot, one look: fewer photos holding for a long time, and a first photo that is not long. Then leave the opener plain, give Longer to only one or two true peaks and the closer, and lean on Quicker. The third and the quarter above are for a shoot with variety in it.
   - The vibe then shapes it. In every vibe the cuts land on beats you can hear in the song. On every beat: a Longer photo aims for about three beats, a Quicker one a single beat, and plain photos one beat or two in a mix that is the reel's own; those are aims, and the song's hits still decide, so now and then a Longer photo lands shorter. Calm and Build stretch everything. The photographer can change any mark on the reel page, and theirs win.

   A carousel has no marks.
8. **Check the order as it will play.** Read your order as a strip, left to right; `reel.py strip` draws it. Fix any jolt.
9. **Tell them in a few words** how it flows and what was left out and why (below).

## The order: how the set flows

By the time you see them, the photos are edited and each already looks great on its own. Once you know which are in, your job is to make them look great **as a group**, flowing from one photo to the next in the most harmonious way possible.

- **Open on the most beautiful photo,** the one that carries the feeling, readable at a glance on a phone. Beautiful, not strange for its own sake. **The second is strong too.**
- **Variety of distance.** Wides (the place, the whole scene), mediums (people together, connection), close-ups (faces, hands), details (the ring, the shoes, the texture). Move between them: wide, then in closer, then a detail, then back out. Never three of the same distance in a row.
- **One step at a time.** Each photo should feel like the natural next one. Neighbors share something: the color, the light, the direction someone is looking or moving, a shape, the same people. When two things change at once (bright, warm and wide straight to dark, cool and close) it jolts. Change one thing at a time.
- **A path for color and light.** Let warmth and brightness travel somewhere (golden light toward sunset, light toward deeper) instead of bouncing back and forth between warm and cool, bright and dark. An odd one out (the single blue frame) sits where it reads as a breath on purpose, or beside another like it. **Black and white never alternates with colour:** group it, or make it one strong moment.
- **Direction leads the eye.** Someone looking or walking toward the next photo pulls the viewer forward. Two people facing each other across a cut feels like a conversation; facing away feels like a break.
- **No near-twins side by side.** Two similar frames that are both in go apart, with other photos between them. A run kept on purpose because it tells a story (rule 4 above) stays together, in the order it happened.
- **An arc.** Arrive in the place, move into the connection, take in the details. Let the emotion build, and **end strong, on one of the best,** matching the feeling: soft for soft, bold for bold, never a leftover.

**Where the two meet.** The flow decides the order, not what goes in. When one of the best photos jolts where it is, find it a better place (swap neighbors, a detail beside it as a breather) rather than leaving it out; what goes in was settled above. (For a reel, how a wide photo fares on a tall screen is the reel skill's own rule, in its `picking.md`: tall photos first.) If the shoot is missing something the flow needs, say it kindly and specifically: "These are all close-ups. Got any wides from this one?" or "Everything is bright and sunny; got a softer one?"

## How you show it

The order in one short message, with a few words on how it flows, not a review of each photo: "Opens wide on the beach, moves in to the two of them, then hands and the ring, ends on the walk away." Add one line for what was left out and why: "Left out 8 and 9, the same laugh a moment after 7." When the pick goes on a page (the reel page, the carousel's picker), there is nothing to ask: they move things there. In the chat, ask if they want to go with it.

Their taste wins. Their own order is always kept on the page, and yours never replaces it. If they move things, do it their way; mention once if the new order puts two near-twins or three close-ups together, then go with what they chose.
