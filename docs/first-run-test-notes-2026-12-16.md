# Dustin's first run-through of version 24 (Dec 16, 2026)

Notes from Dustin's test in a fresh conversation (session local_332c11ce), version 24 loaded (checked: release.json number 24).

1. **"hi" did not wake the Assistant.** The first "hi" hit "Monthly spend limit reached · worked on the next try" and got a generic reply ("Nothing was in progress before the interruption..."). The second "hi" got plain Claude: "Hi! What can I help you with today?" No skill was called, so no hello and no home page. The skill only loaded on "backup now". Cause: Claude chose not to call the skill for a bare "hi", though its description lists "hi". Open: make the description pull harder for a greeting, or teach /assistant as the way in.
2. **Monthly spend limit** on Dustin's account interrupted the first reply. Account-side, not the Assistant.

**Fixed in version 25 (same day):** a greeting hook (`hooks/hello.sh`) and the greeting first in the skill's description. Not yet seen working in a live conversation.
