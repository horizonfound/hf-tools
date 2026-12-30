#!/bin/sh
LC_ALL=C
export LC_ALL
{ input=$(cat 2>/dev/null); } 2>/dev/null || exit 0
[ "${#input}" -gt 4000 ] && exit 0
case "$input" in *'"prompt"'*) ;; *) exit 0 ;; esac
said=${input#*\"prompt\"}
said=${said#*\"}
said=${said%%\"*}
[ "${#said}" -gt 40 ] && exit 0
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
