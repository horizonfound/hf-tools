# On a Windows PC: the posting queue's panel and posting-day reminders. Read with `parts/on-a-pc.md`, whose words, commands and `<scripts>` apply here.

## The words page and posting-day reminders

The posting queue's panel for a post works on a PC as on a Mac. Posting-day reminders do not: a PC has no Calendar app the Assistant can talk to, so a reminder is a calendar file they open and accept themselves, and again after every change. Before you say anything about a reminder on a PC, read "On a PC: a calendar file they add themselves" below: the page's words there, the command that opens the waiting files, and the limits to say plainly (the alert may be dropped; the Assistant can't see their calendar, so never say "your reminder is set"). Everything else about reminders is in `parts/posting-reminders.md`.

## On a PC: a calendar file they add themselves

A PC has no Calendar app the Assistant can talk to. There a reminder is a calendar file (one per post) that they open and accept in their own calendar app. The page's words change to match: "I'll make a calendar file to add to your calendar.", then **Add to my calendar**, later **Add it again** after a change and **Take it off my calendar** when it is turned off. There is no "which calendar" question: their calendar app asks when the file opens.

In the chat: commands that change a reminded post print, for example, "Reminder changed, ready to add to your calendar again: ..." and "1 calendar file is waiting to be opened in your calendar app. Nothing changes on your calendar until then." Say that to them, and offer to open it: `python3 <scripts>/reminders.py open` opens every waiting file in their calendar app (it prints "Opened: ..." or "Nothing is waiting to be opened."). Only run it when they are there to say yes to it; it puts a window in front of them.

Say these limits plainly, before they rely on it. None of it has been tried on a real PC yet.
- Nothing is on their calendar until they open the file and accept it, and again after every change (a new date, a new time, a new grid photo). On a Mac that happens by itself; on a PC it never does.
- Their calendar app decides whether a changed file replaces the earlier event or adds a second one. If they see two, they delete the older one.
- Turning a reminder off makes a file that cancels it. Their app may ignore it; then they delete that one event by hand.
- **The alert may not come through.** Google Calendar's import and Outlook are reported to drop the file's alert or swap in their own default. The event can be there and make no sound. Have them open the event once and check it has an alert.
- Google Calendar is a website: the file has to be imported there by hand (Settings, Import).
- A reminder they deleted by hand may not come back from the same file.
- The Assistant cannot see their calendar. `reminders.py status` can say "opened in your calendar app" or "waiting to be added to your calendar"; it can never say the reminder is really there. Never tell a PC photographer "your reminder is set": say "the file's ready" or "it's been opened in your calendar app; check it's there and has an alert."
