#!/bin/sh
# Started by Claude Code before every command the Assistant types into the Bash tool (hooks.json).
# It hands the command to never_touch.py, which refuses one that would stop a program by its name
# (pkill, killall, taskkill, kill fed by a search, wmic ... delete, osascript telling an app to quit).
#
# This file can only ever end two ways: 2 (refused, the reason on stderr) or 0 (go ahead).
# No Python on this computer, a Python that will not start, odd input: the command goes ahead, silently.
# Most commands never start Python at all: the quick look below lets them straight through.
LC_ALL=C
export LC_ALL
# ours (v22 ci): the braces keep the shell's own words off stderr. A newer bash (Git Bash on a PC) says
# "warning: command substitution: ignored null byte" when the input holds a null; the hook must stay silent.
{ input=$(cat 2>/dev/null); } 2>/dev/null || exit 0
# ours (v41 fix): the shell runs p'k'ill and pkil\l as pkill, so the quick look also reads a copy with every
# quote and backslash taken out. tr does it in one go; where there is no tr, a plain loop does.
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
  # A Mac that has never had Apple's command line tools shows an install window when its own
  # python3 is touched: never bring that up from here.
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
