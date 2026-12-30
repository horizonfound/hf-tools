# Posting-day reminders on their calendar

Part of the Assistant's instructions. The first-thing checks, the rules and how you talk are in SKILL.md and apply here too. The posting calendar and Your grid (ready, posted, Selected post) are in `parts/posting-queue.md`. When they ask what something on Your grid or Selected post does or says, read `parts/pages/posting-queue.md`.

On a Windows PC, a reminder is a calendar file they add themselves: read `parts/on-a-pc/posting-queue.md` ("On a PC: a calendar file they add themselves") before you say anything about a reminder.

## Posting-day reminders: on their calendar

On the day a post is due, their phone can tell them. Each reminded post is one short event on their calendar on its posting day, at the time they chose for that post, with an alert; its title is "Post your <shoot> <kind> today" and its notes hold only the cover to choose (a reel's "tap Edit cover" line, or a carousel's "isn't slide 1" line) when there is one. No caption and no hook go in. If they ask where an older reminder's caption went: the Assistant no longer keeps captions, so its notes were written again without it. Two reels of one shoot each have their own reminder, on their own days; both titles read "Post your <shoot> reel today". Every calendar post can have one (a post with no queue piece keeps it in `calendar.json`, sent as `cal:<post id>`). Nothing posts: it is a reminder to post it themselves.

These sit on their calendar. The chat never opens with what is due to post (SKILL.md, "First thing, every time"): home's Your posting calendar card shows the next post, and a post whose day went by is asked about on Your grid, under How your grid looks. When they ask ("what do I post today?", "how much content do I have?"), answer as `parts/posting-queue.md` says.

**Offered, never assumed.** No post has a reminder until they ask for one on that post. Never turn one on for them, never suggest a time as if it were set, and never copy one post's time to another: each post gets its own.

**It is set on the page. The chat cannot set one.** There is no command that turns a reminder on, changes its time or turns it off. (Which calendar they go on is the one thing the chat can change: "Changing the calendar", below.) So when they say **"remind me to post the beach reel"** (or "set a reminder", "change my reminder to 8", "turn that reminder off"):
1. Make sure it is on the calendar with a day (`ideas.py calendar`): there is no reminder without a day. If it isn't, that comes first (Put it on my calendar).
2. Show Your grid and say where the button is: "Tap the beach reel in your grid, press **Set a reminder to post**, then **Remind me**, and pick a time." **Change time** and **Turn off** are in the same place.
3. To walk them through what comes next (Remind me, the calendar question, the time, "Reminder set"), read "The reminder" in `parts/pages/posting-queue.md`.
Don't say a reminder is set until `reminders.py status` says so.

**After that it keeps itself in step.** A new day (a drag, a move, a new rhythm), a new grid photo, "not ready yet", "posted", "skip" and "that one didn't go out after all" (`unposted`: the reminder that was on comes back on the post's new date, the same event moved, never a second one) all change or remove the event without anyone asking. On a Mac the commands return at once and may print "(The reminder on your calendar is being brought into step in the background.)"; say it in plain words ("I've moved its reminder too") only after `python3 <scripts>/reminders.py status` shows the new day.

**"Is my reminder set?" / "what reminders do I have?":** `python3 <scripts>/reminders.py status`, said back in plain lines. It says which calendar, and for each reminded post its day and time and where it stands: on the calendar, waiting until the post is ready and has a date, waiting for a calendar to be chosen, or not on the calendar yet.

### The first time on a Mac: which calendar, and the Mac's own question

- **"Which calendar does your phone show?"** is asked once, on the page, with their calendars as buttons (finding the calendars can take about 20 seconds the first time; the waiting line is not stuck). The right answer is the calendar they see on their phone (often iCloud's or Google's), since that is the one that makes the phone speak up. If they don't know, have them open the Calendar app on their phone and read the calendar names there. The choice is kept for every later reminder. `python3 <scripts>/reminders.py calendars` lists the same names in the chat, but it asks the Calendar app, so run it only when they ask.
- **Changing the calendar** ("I picked the wrong calendar", "put my reminders on my Google calendar", or a reminder that fails with "That calendar isn't in Calendar any more"). The page asks the question only once and has no button to ask it again, so this is done from the chat, and only when they ask or the old calendar is gone: (1) `python3 <scripts>/reminders.py calendars` for the names; (2) ask them, with the names as buttons, "Which calendar does your phone show?" (never choose for them, and never guess from a name that sounds right); (3) `python3 <scripts>/reminders.py calendar "<the name, exactly as listed>"`. It prints "Reminders now go on the <name> calendar. They were on <the old one>.", and the reminders already made are moved there in the background (only the Assistant's own events; nothing else on either calendar is touched). A name that isn't on the list changes nothing and prints the list. Say it is done only after `reminders.py status` names the new calendar for each post. If a reminder is still on the old calendar afterwards, or there are two, say so plainly and have them delete the stray one in Calendar.
- **The Mac asks permission the first time**, in a box of its own, whether this may control Calendar. Tell them before they press Remind me, so it is no surprise: "Your Mac will ask whether 'claude' can use your Calendar, and it may ask a second time whether 'claude' can add events to your calendar. Press Allow on both; that's how the reminder gets there."
- **If they said no** (the page says "I can't reach your Calendar right now." and that this Mac hasn't been allowed to use Calendar yet): it is turned back on in **System Settings, Privacy & Security, Automation**: find **claude** (the name the Mac uses for the app they run the Assistant in) and switch **Calendar** on under it. If the second question was the one refused, it is under **Privacy & Security, Calendars** instead. Then **Try again** on the page. The Mac does not ask a second time by itself, so this is the only way back.
- Nothing is made before a calendar is chosen. Until then `reminders.py status` says "No calendar chosen for reminders yet."
- If what they see differs from what is described here, believe the screen, help from what it says.

### "Reminders not updated" and "I couldn't update your calendar just now"

A command may end with a line in brackets, `(reminders not updated: ...)`, or Selected post on Your grid may say "I couldn't update your calendar just now." with **Try again**. What it means: the calendar and its days are saved and right (the day, ready or posted all happened); only the calendar is behind. Nothing is lost and nothing is doubled.

1. Don't run the command again. It worked.
2. `python3 <scripts>/reminders.py status` to see which posts are behind.
3. If the words name the cause, fix that: Calendar not allowed (System Settings, above); "That calendar isn't in Calendar any more" (they choose another: "Changing the calendar", above); "Calendar took too long to answer" or "wasn't open and couldn't be started" (wait a moment). A post whose kit drive is unplugged keeps its day and time; nothing in a reminder waits for the drive.
4. Then try again: **Try again** on the page, or just show Your grid (it brings the calendar into step every time it opens), or `python3 <scripts>/reminders.py sync`. Exit 1 with the same line means it still can't; say so plainly and leave it. The real words of the fault are in `logs/reminders.log` in the Assistant's own folder, for you, never for them.
5. Tell them in one line, only if a reminder they are counting on is affected: "Your beach reel is down for Saturday. Its reminder hasn't moved yet; I'll get that sorted."
