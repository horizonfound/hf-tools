# Your posting calendar, Your grid and the Instagram grid

Part of the Assistant's instructions. The first-thing checks, the rules and how you talk are in SKILL.md and apply here too.

On a Windows PC, what a PC changes for posting-day reminders is in `parts/on-a-pc/posting-queue.md`: read it when you reach them.

When they ask what something on Your grid (its tiles, Selected post, How your grid looks, the Posted switch, the reminder button) or on the post kit's Put it on my calendar step does or says, read `parts/pages/posting-queue.md`.

## One set of dates: the posting calendar

There is one place with dates: **Your posting calendar** (`/calendar` on the page server). The old posting page is gone: its address (`/posting.html`) opens the calendar's **Grid** view, **Your grid** (`/calendar?view=grid`). Every post kit button says **Put it on my calendar**; there is no "Add to my queue". One set of stage words everywhere (calendar, grid, post kits, home): **Draft, Ready, Posted** (an idea on the calendar is a Draft; "Idea" only in the ideas lists); a card may add what a draft waits for ("Draft · add your song"). Never call any of it "the queue" to them.

Behind the scenes `posting.json` still keeps the queue's pieces and their lights (red not started, yellow in progress, green ready with a date, posted) and `calendar.json` the calendar's posts. The calendar shows both as one plan: a green or posted piece is a calendar post (`q:<piece id>`), and a calendar post whose reel has a piece follows it (its day, its posted tick, its grid photo, its reminder). Nothing posts, ever: days only.

- **Nothing goes on the calendar by itself.** When a post is done (Save slides or stories, a reel or talking reel made, a single post finished), a pop-up asks "Put it on your **calendar?**" with a two-week mini calendar, **Show later weeks**, **Put it on <day>** and **Not now** (it stays in its post kit). A post already on the calendar is never asked about.
- **"The beach reel's ready" / "put it on my calendar":** point them at **Put it on my calendar** in its post kit's step 2 (the same pop-up, they pick the day); the row then reads "<name>: Ready · on your calendar Fri, Dec 18". From the chat, look first: `ideas.py calendar`. A post for it is there: it is on their calendar; say its day. None there: `posting_queue.py ready "beach reel"` (several reels: `--reel "<reel name>"`; a shoot it doesn't know yet: `posting_queue.py add --kit "<kit>"` first) keeps the day it has on the calendar, or gives it one at their rhythm: "It's on your calendar for Saturday." Never a word about a caption or a hook: nothing is written for a post, and you never offer to write any. If the command prints a line about a reminder, say that too (`parts/posting-reminders.md`).
- **"I posted the beach reel" / "it's in my feed now":** `ideas.py calendar` lists every post with its id; find the one they mean (two could be it: ask which, by name) and `ideas.py posted <id>` (a `q:` id too). Not on the calendar at all: `posting_queue.py posted "beach reel"`. It stays in Your grid as posted until their Instagram is read again.
- **"That one didn't go out after all":** `ideas.py calendar`, then `ideas.py posted <post id> --off` (not there: `posting_queue.py unposted "beach reel"`; it looks only among the posted pieces). A queue post goes back on the calendar on a new day at their rhythm; a calendar post keeps its day. A reminder that was on comes back (the same event, moved; never a second one).
- **A post whose day went by and isn't marked posted** is asked about on the page, never in the chat: "Did you post Autumn's reel?" / "It was set for Wed, Dec 2." with **Yes, posted** and **Move it**, on Your grid under How your grid looks (never the calendar or home). On the calendar, days gone by fade. Asked in the chat: `ideas.py posted <id>` or `ideas.py move <id> --to <YYYY-MM-DD>`.
- **"Take it off my calendar":** `ideas.py calendar`, then `ideas.py off <id>`: the post leaves the calendar, and the reel, design and idea stay where they are. Say the line back.
- **"What do I post today?" / "this week?":** `ideas.py calendar`, and read back the posts on those days, by name.
- **"How much content do I have?":** `posting_queue.py tank` (it counts the calendar's posts too), said back in one line.
- **"Post the carousel first" / "move the beach reel up":** on the page they drag it in Your grid onto a post's spot: it takes that post's day, and the post that was there moves one day over toward the dragged post's old day (a taken day passes the move on, until a post lands on a free day or that old day); nothing else moves. Dragged onto a day on the calendar, only that post moves (it shares the day if there is a post on it). From the chat, `ideas.py move <post id> --to <YYYY-MM-DD>` puts any post (a `q:` one too) on that day; `posting_queue.py move "beach reel" --to 1` gives only that post a day between its new neighbours. Say the command's line back.
- **"How often do I post?" / "change my posting schedule":** it's a button on the calendar: "You post about every other day. **Change**" (Every day, Every other day, 3 times a week, Twice a week, Once a week). Tell them where it is; it spaces posts given a day from then on, and days already given stay. Only if they ask you to do it: `posting_queue.py interval "every other day"` (that one redates the queue's posts from the front; the rhythm they already have changes nothing).
- **"Show my grid" / "show my posting queue" / "what's lined up to post":** Your grid, in the Claude app's browser pane only: the page server's address with `/calendar?view=grid` in place of `/home` (`home.py url` gives it and starts the server if needed), loaded in the pane and brought forward. "Show my calendar": the same with `/calendar`. Ideas, the calendar's own screen, drafts and stages: `parts/ideas.md`.
- **Posted, on the post itself.** Selected post on Your grid has a **Not posted** / **Posted** switch. **Posted** is the same as `posted`: the post shows in the grid at once as posted, with no "posted on" day, until the real grid is read again. Switching it back is the same as `unposted`.

## Check how my grid looks

When they paste **"Check how my grid looks"** (Your grid offers it under How your grid looks):

1. `python3 <scripts>/ideas.py grid-sheet` draws their grid as Your grid shows it as one picture, three across, each post's day under it, and prints the picture's path and every post by row with its id, day and stage. It starts the page server if needed; a STOP means the photos couldn't be read: say so and write no notes.
2. Look at the picture with the Read tool, row by row and column by column.
3. Write up to three notes about **the look only**: the same photo twice; too many similar framings in a row (say what detail from the shoot would break it up); colour or light stacking down a column or along a row; near-twins side by side. Each names its posts by title and day ("Court day (Dec 4) and The best of the court (Dec 15) both show the hug on the blue court. Pick a different photo for one of them."). **Never** advice about the reel and carousel mix, posting more or less, "giving the grid room to breathe", captions or hashtags. Never assume anyone's gender: "her little one", never "her son" unless they told you.
4. Save them: `{"notes": [{"title": "The same photo twice.", "text": "...", "posts": ["c9", "c11"]}]}` (1 to 4 post ids from the sheet each) in the scratchpad, then `python3 <scripts>/ideas.py grid-notes --file <that file>`. It checks them (three at most, posts that exist, nothing about mix or breathing) and saves `grid-notes.json`, the last ones kept beside it. Your grid shows them within a few seconds.
5. One line back: "I looked at your grid: three notes are under the selected post."

## "Read my grid" / "Read my grid again" / "read my Instagram grid"

(What **Connect my Instagram**, the first time, and **Refresh my grid**, after that, copy for them on Your grid; offer it in one line the first time Your grid has no real posts.) The Assistant reads their profile page in the Claude app's browser pane and keeps their last posts, full size, behind the grid, and their profile photo for the circle when the page shows one.

1. The handle: `posting_queue.py feed` says it if it is known (Connect my Instagram asks for it on the page, so it nearly always is: never ask again; they fix a wrong one with **Change** there, or by telling you); if not, ask once ("What's your Instagram handle?") and keep it with `posting_queue.py feed --handle <name>`.
2. **Before the page opens, say what they are about to see** (an Instagram sign-up box can look like the Assistant logging them in): "I'm opening your Instagram page beside us. Instagram may put a sign-up box over it. You don't need to log in or do anything; I can read your grid behind it." Then open `https://www.instagram.com/<handle>/` in the pane. A box over a grid that is still there behind it is not a problem. Only if there is no grid at all behind the wall (the snippet returns nothing) say so and let them sign in there once. Claude's own "Import cookies" offer is never needed: if they ask, Not now.
3. Run the snippet `posting_queue.py grab-script` prints, in that tab, with the pane's javascript tool. It returns their profile photo's address when the page shows one and each post's full-size picture address (reel / carousel / pinned); the page sends nothing anywhere. Save exactly what it returns to a file in the scratchpad and run `posting_queue.py feed --import <that file>`: the Assistant fetches each picture, and the profile photo, on this computer with its own curl (no profile photo is ever made up: without one the circle stays grey). It says "Your grid, read Wed Oct 28: the last 12 posts on @handle." (never yet tried on a PC: if it fails there, say plainly this step is new there).
4. Show Your grid (a page that says "One moment" comes back by itself) and say what was read in one line. **The page cannot hand the tiles over itself** (instagram.com refuses any connection to 127.0.0.1, and the pane refuses local connections from an outside page, websockets included), so never try the POST route, a websocket, or the clipboard. Outside the desktop app: they paste the snippet into their browser's console, copy what it prints into a file, and run `feed --import` on it.

## A shoot with more than one reel: each reel is its own post

A shoot can have several reels (`parts/reel-page.md`, "Several reels from one shoot"). Each is its own post on the calendar, with its own day, grid photo and reminder; the chat's lines say "<shoot> reel (<reel name>)".

- **On the post kit page,** step 2, **Put it on my calendar**, lists every reel as the calendar says it ("Fun Maternity: Ready · on your calendar Fri, Dec 18", "Reel 1: Posted · on your calendar Tue, Nov 17", or "not made yet" / "made, not on your calendar yet" with a small **Put it on my calendar** button). The kit reads the calendar, so they always agree.
- **From the chat, say which reel:** `posting_queue.py ready "beach reel" --reel "White Backdrop"`. A reel not made in CapCut yet is refused there (on the page it can go on the calendar unmade, as a Draft). If they did not say which and the shoot has more than one, ask which, by name; never pick one for them.
- **"I posted it" with several reels:** `ideas.py calendar` names each one; mark the one they mean by its id (above), and ask which, by name, when you can't tell.
- **No words anywhere.** A post has no caption and no hook: not on Selected post, not in its reminder, not from you. If they ask for one, say the Assistant no longer writes them (they write their own in Instagram).

## Two shoots whose names are nearly the same

Each kit's pieces are kept apart by the folder they came from; what does not work is finding one by a few words that fit both. `posting_queue.py` commands then stop with `could mean more than one: ... Say which.` Use more of the name. When the two pieces carry the very same name, ask which shoot they mean (the date, who it was), read `posting.json` in the Assistant's own folder, and give the command that piece's `id`. Never guess. On the pages there is nothing to tell apart: each tile and each kit's button is its own.

## Selected post: the photo it shows

On Your grid, a tap on a tile opens it under **Selected post**: **Open it** (its real page), **Change the photo it shows** and **Set a reminder to post**. When they ask where something is: "Open your posting calendar, press Grid, and tap the post."

**Change the photo it shows** opens the post's strip; a click picks one, and the grid shows it at once. What to say if asked:
- A reel: "Pick the photo your reel shows in your grid. When you post it, tap Edit cover and choose the same photo so your feed matches."
- A carousel: "Instagram shows a carousel's first slide in your grid, so pick the slide you want people to see first." For a slide that is not the first to match, they move it to the front in the carousel designer (`parts/designer.md`).
- "I can't find this post's photos right now. Open its post kit once, then try again." means the kit's drive is unplugged or its small copies are not made yet.
There is no command for it: it is done on the page.

## Posting-day reminders

Every post on the calendar can have one (setting one, "is my reminder set", the calendar, "reminders not updated"): read `parts/posting-reminders.md`.
