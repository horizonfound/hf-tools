**The Assistant: holes in the flow, for discussion (Dec 17)**

There are 100 holes below, and 11 of them are blockers: something gets lost, or the photographer has no way forward. Three suspected holes were dropped because nobody could show them happening, and holes that came up in more than one area are listed once.

## Backing up

**1. One damaged file on the card means the backup never finishes** [blocker]
If they back up a card with one file the reader can't read, then the copy stops there and every file after it is never copied. Nothing gets sorted, and Try again stops on the same file every time. The report tells them to "fix what's below, run it again", which a photographer can't do.
Fix: Offer "Finish without these N files". It sorts and lists everything else, names the missing files in plain words, and never calls the card safe to format.

**2. With two cards in, the box quietly backs up only one** [blocker]
If two different cards are in at once (for example CFexpress and SD, both called EOS_DIGITAL), then the box shows one with no choice. They may format the other believing it was backed up.
Fix: When two cards are in, list both in the box with a choice, including "both, one after the other".

**3. A half-finished backup, tried again on another day, copies the whole card again and leaves the half-copy behind** [blocker]
If a backup is cut off on Monday and they try again on Wednesday (or back up any other card in between), then the whole card is copied again under a new name. Monday's half-copy stays on the drive: unsorted, listed nowhere, possibly tens of GB.
Fix: Before copying, look for an unfinished backup of this card on the drive and carry it on. Show unfinished backups on Your backups with "Carry on".

**4. Renaming or moving a shoot folder in Finder breaks it, and the help it offers doesn't exist** [confusing]
If they rename "Shoot 1_12-17-26" in Finder (the placeholder name invites it), then Open folder, Rename and joining all say "tell the Assistant where it went". The Assistant has no way to do that and can only say "move it back".
Fix: Add "Find it again": they pick the folder, the Assistant checks the photos are the right ones, and the records point at the new place.

**5. Pressing "Back up the next card" with card 1 still in quietly uses up the link** [confusing]
If they press it and then Start before swapping cards, then card 1 reads "already backed up" and the link is spent. Card 2 then gets a report of its own. There is no Eject button on any page.
Fix: Use the link only when a new card is really copied. In the box, say "This is the card you just backed up; swap in the next one". Add Eject to the Done bar and the report.

**6. A shoot on 3 or more cards has no way to add the third card from its page** [confusing]
If they open a two-card shoot's report to add card 3, then there is no "Back up the next card" and no "Ready to edit?" step.
Fix: Put the next-steps box once at the top of the shoot's page.

**7. The two halves of a two-card shoot can't be given the same name** [confusing]
If they name card 1's shoot "Smith Wedding" and then try the same name on card 2's, then the second is refused because the folder exists. The wedding stays in two differently named folders.
Fix: Let that rename join the photos into one folder. Until then, suggest "Smith Wedding, card 2" instead of refusing.

**8. Renaming a shoot after they've started editing breaks Lightroom Classic, with no warning** [confusing]
If they import into Lightroom Classic and later rename the shoot or its files from the report, then Lightroom shows the photos as missing and they think their edits are gone.
Fix: When the shoot is in the editing queue or older than a day, warn about Lightroom in the rename box.

**9. Mini sessions back to back become one shoot, and nothing can split them** [confusing]
If they back up a mini-session day from the home page, then the whole day becomes one "Shoot 1", because the page only splits on four quiet hours. There is no Split button. The chat's "backup now" would have split it.
Fix: Add "Split this shoot" on the report, using the breaks the backup already finds.

**10. A backup started from the chat doesn't show on the home page** [confusing]
If they say "backup now" and then look at the home page, then the Back up a card card shows nothing, or an older backup's Done or Try again. Pressing Start just says "A backup is already running". There is no Done bar, no "Card 2 is in" and no second copy for a chat backup.
Fix: Have every backup write the same progress record, whoever started it, and have the home card show the newest.

**11. "Back up the next card" pressed, then card 2 done in the chat, leaves the link waiting for the wrong card** [confusing]
If they press the button and then do card 2 in the chat, then card 2 gets its own report. Any other card backed up from the page in the next two hours is offered as part of the first shoot.
Fix: Have the chat check for that waiting link and use it or clear it.

**12. Culling by deleting, then putting the same card back in, copies the whole card again** [confusing]
If they delete rejects from the shoot folder and later put the unformatted card back in, then the whole card is copied again as "card 2" and every reject comes back. Nothing says why.
Fix: Say "This card is backed up. N photos you deleted are still on the card. Copy just those back?"

**13. Your backups says nearly every shoot is "Waiting to be edited"** [confusing]
If they back up shoots they never put in the queue, then every one of them reads "Waiting to be edited", so that filter shows almost everything.
Fix: Show "Not in your queue" with an Add button for shoots that aren't in the queue.

**14. Photos with no date are hidden** [confusing]
If some photos have no date (a camera clock never set, screenshots), then they go into the backup's hidden records folder. They can't find them, and Lightroom never sees them.
Fix: Put them in a visible "No date" folder beside the shoots, with an Open button on the report.

**15. A second copy covers one card, though the report says to make it once every card is in** [confusing]
If they press "Make a second copy" on a two-card shoot, then only one card is copied. They believe the whole wedding is on the second drive.
Fix: On a linked shoot, one press copies every card, and the report says "Two copies" only when all of them are done.

**16. The chat's closing line describes names that no longer happen** [cosmetic]
If a chat backup finishes, then it says the shoots are "named by date for now", which is no longer true.
Fix: Change the line to "You can rename any shoot on the report."

## The editing queue

**17. "Make posts from this shoot" uses the unedited camera JPEGs** [blocker]
If they shoot JPEG or RAW+JPEG, then the shoot's own folder of unedited camera JPEGs beats their export folder. The post kit is made from all 2,000 unedited frames, and the page calls them "edited photos". Pressing the button again can't undo it.
Fix: Never count a photo the backup itself copied as an edit.

**18. "I'm done with X" in the chat can use a different folder from the one they confirmed, and can repoint an existing kit** [blocker]
If the Assistant asks "Those the ones?" and they answer, then the command that follows looks for exports again and may take another folder. It can also switch an existing kit to different photos, which breaks that kit's reels and designs.
Fix: Make the kit from the folder they confirmed, and never change a kit that already exists.

**19. A shared export folder becomes one client's post kit** [confusing]
If all their exports go into one folder, then three matching photos are enough for the whole folder to become the Smiths' kit, other clients included. It keeps growing as they export more.
Fix: Use a folder only when most of its photos belong to the shoot. Otherwise use just the photos that match, or ask.

**20. Kits made by "Make posts from this shoot" don't have the version 22 protections** [confusing]
If they unplug the drive or rename the shoot, then this kind of kit breaks in ways a kit from + New post kit doesn't.
Fix: Make these kits the pointing kind too.

**21. With the photo drive unplugged, Make posts is a dead end** [confusing]
If the drive is out but the exports are on the laptop, then it says "Plug it in" and offers no "Choose the photos myself".
Fix: Offer "Choose the photos myself" there too.

**22. After "Choose the photos myself", the kit isn't tied to the shoot** [confusing]
If they pick the photos by hand, then the box doesn't know which shoot it's for. The shoot's button keeps saying it can't find the photos, and a later chat may make a second kit.
Fix: Open the box with the shoot already filled in, tie the kit to the shoot, and remember where they exported.

**23. Two shoots with the same folder name share one kit** [confusing]
If two shoots in different places have the same folder name, then Make posts on the second one opens the first one's kit.
Fix: Give the second shoot its own kit under the next free name.

**24. The next chat after "Make posts" goes through the done-editing questions again** [confusing]
If they ticked a shoot off on the page and made its posts, then the next "hi" opens by offering to make posts for it again. It may also repoint the kit.
Fix: Leave out shoots that already have a kit.

**25. A shoot added by name can't be joined to its backup** [confusing]
If they add "Garcia family" before the shoot and then back up the card, then the queue holds two records for one shoot, with nothing to join them.
Fix: Add "This is <named shoot>" on the backed-up record.

**26. A name changed in the queue doesn't reach the post kit** [confusing]
If they rename "Shoot 1" to "The Garcias" in the queue, then Make posts says "The Garcias" but opens a kit called "Shoot 1".
Fix: Give the kit the queue's name.

**27. Shoots that are "just for me" can't get posts from the page** [confusing]
If a shoot never went in the queue, then the page has no Make posts button for it. Only the chat can do it, and nothing tells them that.
Fix: Put Make posts on every backed-up shoot.

**28. Marking delivered in the chat (or pressing Later) leaves no reminder about posts** [confusing]
If they say "the gallery's delivered", then nothing offers to make posts, now or later, though the report promised it would.
Fix: Offer it straight away, and show "delivered, no posts yet" on the home page.

**29. A shoot added by mistake can't be removed** [cosmetic]
If a name was misread from a screenshot, then it can only be moved into Uploaded shoots, which says every shoot there was backed up.
Fix: Let a shoot with no backup be removed (hidden, not deleted).

**30. The report needs a due date before it adds a shoot to the queue** [cosmetic]
If they don't know the due date yet, then Save stays greyed out.
Fix: Add "Add without a date".

## Post kits

**31. Renaming or joining shoots breaks CapCut projects already made from them** [blocker]
If they make a reel and then rename the shoot before exporting, then CapCut can't find the photos. Nothing warned them.
Fix: Before moving a folder, check for reels made from it in CapCut and warn them, or ask first.

**32. A post kit can point straight at a memory card** [blocker]
If they pick clips or photos off the card for a kit, then the card is still called "safe to format". After they format it, the kit's files are gone.
Fix: Spot a card when files are chosen and offer to back it up or copy the files. Don't say "safe to format" while a kit uses the card.

**33. A photo deleted at the source warns forever** [confusing]
If they delete rejects from the export folder, then every page says the photos can't be found, forever. There is no way to take them out of the kit.
Fix: Add "Take these out of the post kit".

**34. With the Assistant folder's drive unplugged, + New post kit refuses at the very end** [confusing]
If the Assistant folder is on the photo drive and that drive is out, then they choose everything, press Make, and are refused without the drive being named.
Fix: Check when the box opens and name the drive. Longer term, keep kit records on the computer itself.

**35. The same folder can become two post kits** [confusing]
If they make a kit from a folder that already has one, then nothing tells them.
Fix: Offer "Open Hannah" or "Make another anyway".

**36. Lightroom re-exports under a new name are never noticed** [confusing]
If Lightroom saves a re-edit as "IMG_1234-2", then the kit keeps the old edit and says nothing.
Fix: Spot the -2 or -Edit names and offer "Use the new versions".

**37. A kit has no button to open the folder its photos are in** [confusing]
If they want to get to their photos from the kit, then they find only "Find my photos", always showing, which says "Everything is already found".
Fix: Add "Open where my photos are", and show Find my photos only when something is missing.

**38. Three kinds of post kit behave differently depending on how they were made** [confusing]
If they make kits from the chat, from + New post kit and from the queue, then deleting, re-exporting, adding photos and unplugging the drive each give a different result, and they can't tell which kind a kit is.
Fix: Make every new kit the same kind.

**39. Archiving is handled differently in different places** [confusing]
If they archive a kit, then its finished posts drop out of the calendar's "Posts you've made", while its unmade ideas still show under "Ideas waiting".
Fix: Use one rule, and say what archiving hides when they press it.

## Reels

**40. "Ask the Assistant to make it instead" goes in a circle** [blocker]
If Make my reel fails and they ask the chat, then the chat runs the same step, fails the same way, and tells the Assistant "Ask the Assistant to make it instead". Nobody learns what went wrong.
Fix: Give the chat the real reason, and only suggest the chat when it can do something different.

**41. CapCut projects kept somewhere else, or a newer CapCut, look like "Is CapCut installed?"** [blocker]
If their CapCut saves projects on another drive, or their CapCut is newer than the one we tested, then the make fails with the wrong question or says "It's in CapCut" when it isn't.
Fix: Ask once where CapCut keeps its projects and remember it. Warn when the CapCut version is newer than any we've tested.

**42. On a PC there may be no way to get a reel out at all** [blocker]
If CapCut for Windows won't open our project, then nothing else works: Save my video is Mac only. The PC check in the instructions only runs for reels made from the chat.
Fix: Test one project in CapCut for Windows before beta. Have a fallback ready.

**43. On a PC, Trim this song says "Trimmed" but the reel uses the whole song** [confusing]
If a PC trims a song, then the cut fails quietly and the glitch at the start stays in.
Fix: Use the add-on's own cutter, and only say "Trimmed" when the cut really worked.

**44. A removed song can't come back** [confusing]
If they remove a song and the Undo line goes, then it stays hidden, even when the same file is dragged in again. It also drops out of "Songs from your other reels" on every shoot.
Fix: Add a "Removed songs" list with "Put it back".

**45. Dragging a song into the Music folder moves it out of their own library** [confusing]
If the song and the Assistant folder are on the same drive, then the drag moves the file instead of copying it. The same goes for footage on older kits.
Fix: Add a "Choose a song" file window that copies.

**46. Making the reel again throws away CapCut styling, without saying so** [confusing]
If they style the reel in CapCut and then press Make my reel again, then they get a fresh, plain project. The calendar now follows the plain one.
Fix: Warn before making the new project.

**47. Text on screen looks different in CapCut and in saved videos** [confusing]
If they choose a font, it doesn't carry into CapCut, and B-roll's Save my video leaves out the text timeline altogether.
Fix: Say so beside the font menu and under the button, or carry both through.

**48. "Fix the timing" is kept for one shoot only** [confusing]
If they reuse a song they fixed, then the next shoot gets the wrong timing again.
Fix: Carry the fixed timing along with the song.

**49. Re-exporting a talking video loses the edit** [confusing]
If they trim the video in QuickTime after cutting it, then their cuts and photos are replaced and can't be brought back.
Fix: Carry the edit over where the words still match.

**50. A reel card can open an idea's draft instead of a new reel** [confusing]
If an idea already made a draft reel of that kind, then pressing that kind of reel opens the draft, and their changes go into it.
Fix: Ask "Open the idea's draft, or start a new reel?"

**51. A CapCut project deleted in CapCut still counts as made** [confusing]
If they delete or rename the project in CapCut, then the calendar still says Ready.
Fix: Check CapCut's projects, and offer to make it again.

**52. The saved B-roll video uses the folder's name, not the kit's new name** [cosmetic]
Fix: Use the kit's shown name.

**53. "Songs from your other reels" is in name order, not newest first** [cosmetic]
Fix: Sort by date.

**54. Builder wording ("Tell Dustin", a "Use" button that is gone) can reach photographers** [cosmetic]
Fix: Reword those lines.

## Carousels and stories

**55. Saving one slide marks the whole carousel Ready** [confusing]
If they save just slide 3, then the calendar says the carousel is ready while the kit page says it isn't.
Fix: Count a single saved slide as a test, not a carousel.

**56. Changes made after saving don't show up, and nothing says so** [confusing]
If they edit a design after Save slides, or re-edit a photo and press "Use the new versions", then the saved slides keep the old version and the calendar still says Ready.
Fix: Show "Changed since you saved" on the button, the kit card and the calendar, and offer to save again.

**57. Stories have no "Put it on my calendar" on the kit page** [confusing]
If they press Not now after Save stories, then the promised "anytime" has no button on the kit page.
Fix: Give the Stories card the same calendar step as the Carousel card.

**58. Moving the saved slides in Finder makes the kit say they were never made** [confusing]
If they drag the slides out to send them, then the kit says "no slides saved yet" while the calendar says Ready.
Fix: Say "Your saved slides were moved", with Save again and Open the folder.

**59. The kit page only shows the newest carousel** [confusing]
If they save a second design, or a one-slide post, then the carousel already on the calendar disappears from the kit page without a warning.
Fix: List every saved carousel and set of stories, each with its own calendar status.

**60. Reordering in the chat switches the kit back to plain slides** [confusing]
If they reorder with the carousel picker, then the kit shows plain slides while the calendar still points at the laid-out design.
Fix: Keep the laid-out set, or ask first.

**61. "Do you like the photos I picked?" shows on designs they built themselves** [cosmetic]
Fix: Show it only on designs the Assistant filled.

**62. The instructions mention a Carousel / Stories switch that is gone** [cosmetic]
Fix: Point at the shoot row in the top bar.

## Ideas, calendar and posting

**63. Renaming a post kit folder in Finder leaves ghost posts that still remind them** [blocker]
If they rename a kit's folder, then its posts vanish from the calendar without a word, but still hold their days and still send "post it today" reminders. There is nothing to tap.
Fix: Show "Can't find the X post kit" with Find it and Take it off, and take its reminders off too.

**64. "Ready" doesn't mean ready to post, and nothing explains the last step** [confusing]
If a reel has a CapCut project, or slides are saved, then it is "Ready" and gets a "post it today" reminder. It may still be unstyled and unexported. Nothing on the calendar, the grid or the reminder says to export it, or how to get it to the phone.
Fix: Add a "Get it ready to post" step (export from CapCut, or open the Carousel folder, then send it to your phone), and a stage for "made, not exported".

**65. On posting day the calendar opens the editor, not the finished post** [confusing]
If they tap a carousel on posting day, then the designer opens, sometimes on the wrong design. Nothing says which saved set to send.
Fix: Open a view of the saved set with Open the folder, and keep the editor behind an Edit button.

**66. "Did you post it?" only offers Yes or Move** [confusing]
If an idea they never made goes past its day, then they have to fib "posted" or move it forever.
Fix: Add "Skip it", and ask "Still want to post this?" for posts that were never made.

**67. "Did you post it?" only appears on Your grid** [confusing]
If they use the Calendar view or the home page, then they never see it, and home can say "Nothing on your calendar yet" over missed posts.
Fix: Show "N posts to check" on the calendar and on home.

**68. "Put it on your calendar?" can't pick a day this week** [confusing]
If they finish a post on a Tuesday, then the small calendar starts next Monday.
Fix: Start it on today's week.

**69. Stories take up a whole posting day** [confusing]
If stories are on Thursday, then no feed post can go that day, and the spacing pushes feed posts later.
Fix: Let a feed post share a day with stories.

**70. Stories can't get a reminder** [confusing]
If they want one, there is no button for stories.
Fix: Add Set a reminder to the calendar's ⋯ menu.

**71. Reminders fire for posts that were never made** [confusing]
If a reminded idea was never made, then the phone still says "post it today", with no warning beforehand.
Fix: Send "finish it, it's set for tomorrow" instead when it isn't Ready.

**72. "It's ready" in the chat with no posting rhythm leaves the post without a day** [confusing]
Fix: Pick the next free day and say which.

**73. A post dated from the chat can land on a day that already has an idea** [confusing]
Fix: Treat days with ideas as taken.

**74. Changing the rhythm works differently on the page and in the chat** [confusing]
Fix: Use one rule for both.

**75. On a PC, moving or posting leaves old reminders on the old day** [confusing]
Fix: After the change, prompt "Update N reminders in your calendar".

**76. Reminders have to be set one at a time and are never offered** [confusing]
Fix: After a batch is placed, offer once: a reminder for each, at the same time.

**77. Your grid can show one post twice** [cosmetic]
Fix: Match by the posting day before adding a tile.

**78. A trend moved weeks later gives no warning that it's gone stale** [cosmetic]
Fix: Say "This trend may have faded by then".

## Library and single posts

**79. A whole folder can't be taken back out of the library** [confusing]
If they add the wrong or a private folder, then it can only come out one photo at a time.
Fix: Add "Take this folder or shoot out", with Put it back.

**80. The "never share" answer isn't used where photos are picked automatically** [confusing]
If they said "never my kids' faces", then the monthly recap stories (made to share) and the first example carousel never check it.
Fix: Respect it there, or narrow the promise to the chat's picks.

**81. Videos added to the library never show** [confusing]
If they add a folder of videos, then nothing appears in Clips. The chat says they're listed, and the one way to use them is hidden.
Fix: Show every video as a whole clip.

**82. Videos used in a single post aren't saved to the library, though the box says they are** [confusing]
Fix: Add them, or change the line.

**83. Linking a folder only takes what is in it that day** [confusing]
If they export more into a linked folder, then the new photos never appear.
Fix: Look again for new files when the library opens, or change the word "link".

**84. The same "Pick from my library" words can fill an old single post** [confusing]
If the words match an old post's note, then the photos go into that post, not the library page.
Fix: Make the two lines different.

**85. "Nothing is copied" isn't true across drives** [confusing]
Fix: Say when a file is copied.

**86. A library clip used for a talking post brings in the whole long video** [confusing]
Fix: Carry the clip's start and end into the talking reel.

**87. The "photos you've never shared" answer is never acted on** [confusing]
Fix: Offer once to add the folders it names.

**88. After finishing the get-to-know-you, the answers can only be reached from the chat, and new questions never reach them** [confusing]
Fix: Add a lasting "Your answers" link, and offer new questions gently.

**89. A single post made by mistake can't be removed** [confusing]
Fix: Add "Remove this single post" (to the Trash, after asking).

**90. The chat still says "vault" and names an old button** [cosmetic]
Fix: Change the words to "library" and "+ Add to my library".

## Over time and across computers

**91. A chat backup stops for good if the chat goes away** [confusing]
If the plan runs out or the app is closed partway, then the backup waits for a look that never comes, and nothing anywhere says so. Saying "backup now" again does pick it up, but nothing tells them to.
Fix: At the start of every conversation, check for an unfinished backup and finish it before anything else.

**92. A stopped backup disappears from the home page after 48 hours** [confusing]
Fix: Keep it showing until they try again or close it.

**93. Two conversations on different versions keep switching the pages between old and new** [confusing]
Fix: Never let an older version take the pages back.

**94. A long-running conversation never gets updates, while new conversations get asked almost daily** [confusing]
Fix: Check again once a conversation is a day old. Make "Not now" quiet every newer version for its two days.

**95. Someone who works on the pages is treated as brand new in the chat** [confusing]
Fix: Judge "first time" from what they've really made.

**96. The hello says "a card is in, say backup now" for a card that is already being backed up, or already is** [confusing]
Fix: Check the card first and say where its backup stands.

**97. Old button presses and saved orders are answered first, even days later** [confusing]
Fix: Ignore anything older than a few hours unless they bring it up.

**98. Ideas that stop partway disappear without a word** [confusing]
Fix: Say "It didn't finish; paste the line again", and save progress as it goes.

**99. On a PC, Try again uses yesterday's drive letters** [confusing]
Fix: Find the drives by name, as Start already does.

**100. Closing the laptop lid during a "walk away" backup puts it to sleep, and the card gets blamed** [confusing]
Fix: Add "Leave your laptop open and plugged in" to the walk-away line, and name sleep when it was the cause.

## Questions for you and Nicole

1. Should a backup be allowed to finish without a few unreadable files? The card would stay "not safe to format" and the missing files would be named.
2. Should the chat and the home page give the same backup? Right now one splits by Claude's look and the other by 4-hour gaps, and only the chat picks six first-look photos. Mini sessions depend on this.
3. What does "Ready" mean on the calendar: made, or exported? Should the product walk them through getting a post onto their phone?
4. Should stories take up a posting day?
5. Should every new post kit point at the photos where they are, including Make posts from this shoot and the chat's "make my posts"?
6. "Nothing is deleted" vs. tidying up: may people remove a single post, a queue entry added by mistake, or a whole folder from the library?
7. Should the "never share" answer apply to photos the Assistant picks by itself (recaps, the first example carousel), or should the promise be narrowed?
8. Should the Assistant folder live on the photo drive (today's default) or on the computer itself, so post kits keep working with the drive unplugged?

## Evidence (for Claude)

1. backup.py:215-219 (break on copy error), :190-192; night.py:829-830; backup_job.py:515-520; report_page.py:1342-1346, :1371.
2. backup_popup.py:345-356; home.py:233; parts/backup.md step 1.
3. night.py:531, :329-345, :837; backup_job.py:515-519, :841-866.
4. home_base.py:87; backups_page.py:321, :603; parts/after-the-report.md:20.
5. backup_job.py:527; night.py:648-667, :850; backup_popup.py:345-356, :763.
6. shoot_report.py:265-350; report_page.py:1391; backups_page.py:448; backup_popup.py:70.
7. name_shoots.py:656-658; rename_shoot.py:212; parts/after-the-report.md:41.
8. backups_page.py:579-626; no Lightroom warning in name_shoots.py, backups_page.py or join_shoots.py.
9. night.py:443-445, :502; parts/backup-from-home.md:19; no split script.
10. backup_popup.py:70-71, :942-948, :985, :1049, :1394-1395; night.py:551; backup_lock.py:151-155.
11. next_card.py:95-130; backup_job.py:527; parts/backup.md:52.
12. night.py:651-656, :371-377; parts/backup-from-home.md:30.
13. backups_page.py:64-69, :517, :316.
14. backup_job.py:99; settle.py:92, :218.
15. report_page.py:350-352, :1391, :1417; shoot_report.py:253-261.
16. parts/backup.md:62; night.py:444.
17. index.py:25; find_exports.py:90-104, :107-123, :156-191, :238-244; backup.py:70; edit_queue.py:645-674.
18. parts/post-kit.md:14-16; kit.py:3555-3560, :476-483, :491-505.
19. edit_queue.py:97, :657-664; kit.py:502-505, :346; find_exports.py:240-244.
20. kit.py:502-505, :247-248, :356-363; post_kits.py:533, :556.
21. edit_queue.py:575, :630-640; find_exports.py:61-73.
22. edit_queue.py:1857-1868, :578-599; find_exports.py:269-273.
23. kit.py:491-496; edit_queue.py:666-673.
24. SKILL.md:18; edit_queue.py:2538-2546, :2202-2213.
25. edit_queue.py:747-756, :459-461, :2325-2350; serve_report.py:1020-1036.
26. edit_queue.py:179-205, :623, :902; kit.py:477-478.
27. edit_queue.py:1786-1789, :2209-2212; parts/post-kit.md:9-16.
28. edit_queue.py:2392, :2541; parts/editing-queue.md:26; first_look.py:912-913.
29. edit_queue.py:274-278, :1777.
30. first_look.py:628, :943; serve_report.py:1024-1031.
31. rename_shoot.py:633-660; capcut.py:520; parts/kit-points.md:7 (CapCut's relink behaviour unproven).
32. kit_points.py:953 (no card check); eject_card.py:50-63, :111-113.
33. kit_points.py:164-165, :1408-1425, :1999-2011.
34. new_kit_box.py:1463; new_shoot.py:83, :184-198.
35. kit_points.py:1834 (pointing_into, unused by new_kit_box.py).
36. kit_points.py:166, :557-577, :1035-1060.
37. kit.py:3275-3278; posting_queue.py:3034-3048.
38. new_kit_box.py:118-119, :247; kit.py:3275-3278.
39. ideas.py:3308-3316, :2132-2157; post_kits.py:99.
40. reel_page.py:568, :571, :4687-4694, :4710-4715, :4993, :10925-10937; parts/reel-page.md:68.
41. capcut.py:97-106, :1398-1400, :1688; reel_page.py:4808.
42. capcut.py:210-212; parts/on-a-pc/reel.md:13, :16.
43. reel_page.py:2276-2307, :2322, :2436-2438; addons.py:323.
44. reel_page.py:2465-2492, :2508-2519, :2567-2570.
45. reel_page.py:498, :5551-5582, :330 (talking videos already use a file window: talking_page.py:521).
46. reel_page.py:1929-1950, :4795-4803.
47. capcut.py:463-478, :564-590; reel_page.py:855, :5303-5321.
48. timing_fix.py:14-19; reel_page.py:2334-2339, bring_song (~2605-2655).
49. talking_rec.py:202, :815-830 (no restore command).
50. reel_page.py:5801-5852; ideas.py:3690-3700.
51. reel_page.py:1929-1950; ideas.py:1935.
52. reel_page.py:5176-5184, :4800.
53. reel_page.py:2547-2556.
54. reel_page.py:10895, :11319, :11399.
55. design.py:2020-2021, :2620-2623, :2808-2828, :2095; ideas.py:1490-1503, :1553.
56. ideas.py:1553-1554; design_js_save.py:24, :97-98, :313, :322; kit_points.accept_changed (~1699-1747).
57. kit.py:3241, :3248-3249; ideas_page.py:1091.
58. kit.py:1215-1228, :2817-2824; ideas.py:1553.
59. design.py:2560-2571; kit.py:1215-1226, :2856-2866.
60. kit.py:1203-1205, :1396-1399; ideas.py:4795-4797.
61. design_page.py:365, :603, :620-628.
62. parts/stories-designer.md (~line 19); design_page.py:504-505.
63. ideas.py:1439-1443, :1772-1775, :1903, :1446-1454, :2244-2254; arrange.py:306-326; posting_queue.py:1626-1628; reminders.py:386.
64. ideas.py:1539-1540, :1935, :3336; reel_page.py:558; posting_queue.py:2468; reminders.py:263-264; words_page.py:140-141, :222-227 (unlinked); home.py:389.
65. ideas.py:4795-4797, :4814-4818, :1506-1515; design.py:2981-2982.
66. ideas.py:1896-1897, :2705-2720; ideas_page.py:914-922, :525, :837-856.
67. home.py:1736, :1752-1754, :1776-1796; ideas.py:1899; ideas_page.py:776, :828, :910.
68. ideas.py:3259-3277; ideas_page.py:1090, :1164.
69. ideas.py:3283-3293, :2244-2254, :2811-2833; ideas_page.py:878, :1151.
70. ideas_page.py:878, :1231, :1314, :846-849; parts/posting-reminders.md:9, :16.
71. posting_queue.py:1619-1623; reminders.py:212-213; ideas.py:1852-1869.
72. posting_queue.py:172, :835-840, :3714-3716; parts/posting-queue.md:15.
73. posting_queue.py:852-870 (read from the code, not run).
74. ideas.py:2794-2808; posting_queue.py:3646-3660.
75. ideas_page.py:810, :1414-1425; posting_queue.py:1821-1850.
76. ideas.py:2290-2296; ideas_page.py:1314.
77. ideas.py:2082-2117.
78. ideas.py:2323-2353; ideas_page.py:271, :2226.
79. vault.py:2157-2162, :270; parts/library.md:29.
80. about_you.py:87-89, :550; about_you is not imported by wrapped.py, design_first.py or home_photos.
81. library_page.py:181, :404-408; vault.py:1592-1615; reel_page.py:3240-3280; parts/library.md:33.
82. new_kit_box_js.py:747; library_page.py:411-446; vault.py:279-280.
83. library_page.py:153-157; vault.py:23, :749, :895 (no rescan).
84. reel_page.py:738, library_post (~11252-11266); library_page.py:107.
85. library_page.py:186, :302-306.
86. library_page.fit talking branch (~634-638); single_posts.py:510-533 (unproven on a long video).
87. about_you.py:83-86; parts/single-post-ideas.md:11-13.
88. about_you.py:218-225, :276-286; home.py:1970.
89. single_posts.py:121-137; new_kit_box.py:1565-1584.
90. vault.py:1039-1055, :1917-1922; parts/library.md:19; library_page.py:100, :182.
91. night.py:896-919, :648-692; SKILL.md:18-24; home_base.py:439-450.
92. backup_popup.py:70-71, :985, :1048-1049; backup_job.py:515-519.
93. fresh.py:59-85, :130-142; parts/updates.md.
94. SKILL.md:22; updates.py later()/waiting(); parts/updates.md step 1.
95. home.py:158-168, :72; parts/hello.md:33-35.
96. home.py:226-240; parts/hello.md:25-35.
97. SKILL.md:24; arrange.py:1325-1340; home.py:158-176.
98. ideas.py:83-90, :1301-1323.
99. backup_popup.py:1084-1112; night.py:740-743, :254.
100. this_computer.py:153, :177; parts/backup.md:33; backup_job.py:90-91.

Dropped as not shown: "saved slides may land on the phone in the wrong order" (no device test), "Pick from my library for <post name> is ambiguous" (single_posts.py:377-382 already gives unique names), and "quitting Claude on a PC ends a backup" (unknown, not observed). The PC one should stay on the PC beta test list.