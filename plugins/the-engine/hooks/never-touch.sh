#!/bin/sh
LC_ALL=C
export LC_ALL
{ input=$(cat 2>/dev/null); } 2>/dev/null || exit 0
look=$input
case "$look" in
  *[\\\'\"]*)
    if command -v tr >/dev/null 2>&1; then
      look=$(printf '%s' "$input" | tr -d "\\\\\"'" 2>/dev/null) || look=$input
    else
      while :; do
        case "$look" in
          *[\\\'\"]*) look=${look%%[\\\'\"]*}${look#*[\\\'\"]} ;;
          *) break ;;
        esac
      done
    fi ;;
esac
case "$input$look" in
  *kill[!a-zA-Z0-9_-]*|*killall*|*[Qq][Uu][Ii][Tt]*|*[Ss]top-[Pp]rocess*|*[Ww][Mm][Ii][Cc]*) ;;
  *) exit 0 ;;
esac
dir=$(dirname "$0" 2>/dev/null) || exit 0
script="$dir/never_touch.py"
[ -f "$script" ] || exit 0
for py in python3 python py; do
  where=$(command -v "$py" 2>/dev/null) || continue
  if [ "$where" = /usr/bin/python3 ] && [ "$(uname 2>/dev/null)" = Darwin ]; then
    xcode-select -p >/dev/null 2>&1 || continue
  fi
  why=$(printf '%s' "$input" | "$py" -I "$script" 2>&1 >/dev/null)
  code=$?
  if [ "$code" = 2 ] && [ -n "$why" ]; then
    printf '%s\n' "$why" >&2
    exit 2
  fi
  [ "$code" = 0 ] && exit 0
done
exit 0
