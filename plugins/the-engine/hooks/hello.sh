#!/bin/sh
# Started by Claude Code when the person sends a message (hooks.json, UserPromptSubmit).
# A bare greeting ("hi", "morning", "what can you do") is the photographer opening the Assistant, but
# Claude does not always load the skill for a word that short (Dustin's first run, Dec 16: "hi" got plain
# Claude). So for a greeting alone, this prints one line that Claude reads beside the message, telling it
# to open the Assistant when the conversation is only starting ("ready" and "start" are also what people say
# in the middle of a backup: v26 drive safety, N49). Anything else: nothing printed, nothing changed.
#
# Plain sh, no Python: a new Mac with no Python yet must still get the hello (the hello says how to get it).
# It can only ever end 0, silently or with the one line.
LC_ALL=C
export LC_ALL
{ input=$(cat 2>/dev/null); } 2>/dev/null || exit 0
# A greeting is short: anything long is not one, and is never looked at further.
[ "${#input}" -gt 4000 ] && exit 0
case "$input" in *'"prompt"'*) ;; *) exit 0 ;; esac
# The message itself: what follows "prompt":" up to the next quote.
said=${input#*\"prompt\"}
said=${said#*\"}
said=${said%%\"*}
[ "${#said}" -gt 40 ] && exit 0
# Lower case, and only letters kept: "Hi!", "hey there :)" and "Good morning." all match.
if command -v tr >/dev/null 2>&1; then
  word=$(printf '%s' "$said" | tr 'A-Z' 'a-z' | tr -cd 'a-z' 2>/dev/null) || exit 0
else
  exit 0
fi
case "$word" in
  hi|hii|hiii|hey|heyy|heya|hiya|hello|hellothere|hithere|heythere|howdy|yo|sup|whatsup|wassup|morning|goodmorning|gm|afternoon|goodafternoon|evening|goodevening|hiassistant|heyassistant|helloassistant|whatcanyoudo|whatdoyoudo|helpme|imback|ready|letsgo|letsstart|getstarted|start)
    printf '%s\n' "If this is the start of the conversation, the person has just greeted the Assistant (the photographer's Assistant by Horizon Found): before you reply, call the studio-manager skill and follow its first row (\"hi\": read parts/hello.md), so they get the Assistant's own hello and its home page, not a plain reply. If you are in the middle of something with them (a backup, a question you asked), carry on with that instead: their message is about it."
    ;;
esac
exit 0
