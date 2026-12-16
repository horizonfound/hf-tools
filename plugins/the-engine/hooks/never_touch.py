# -*- coding: utf-8 -*-
"""The seat belt behind the rule "never touch another program".

Claude Code runs this before every command the Assistant types into the Bash tool (hooks.json,
PreToolUse; never-touch.sh starts it). It reads the hook's JSON on stdin and refuses, with exit 2
and one plain line on stderr, a command that would stop a program found by its name:

  pkill, killall, taskkill, tskill      whatever follows them
  kill fed by a search                  kill $(pgrep ...), pgrep ... | xargs kill, PID=$(pgrep ...); kill $PID
  osascript telling an app to quit      'tell application "X" to quit', 'quit app "X"'
  wmic ... delete / call terminate      stops whatever its search finds (Git Bash on a PC)

Everything else goes ahead (exit 0, nothing printed): kill 12345, kill $PID from a pid the Assistant
kept, grep pkill, echo "killall", a file called pkill-notes.md, a commit message that says pkill.
Only what the shell would RUN is looked at, never the words inside quotes.

It is a seat belt, not a wall: a command hidden inside a script file or a python -c is not seen.
On ANY trouble of its own (odd input, a fault here) it allows the command and says nothing.
Standard library only; runs on Python 3.9.
"""
import json
import re
import sys

MOST = 1000000          # a command longer than this is let through unread (no delay, ever)
DEPTH = 6

FLAT = {"pkill", "killall", "killall5", "taskkill", "tskill"}
SEARCH = {"pgrep", "pidof", "ps", "tasklist", "lsof", "top", "pstree", "fuser", "wmic"}
SHELLS = {"sh", "bash", "zsh", "dash", "ksh", "ash", "fish"}
KEYWORDS = {"if", "then", "else", "elif", "fi", "do", "done", "while", "until", "!", "{", "}", "time",
            "case", "esac", "in", "function", "select", "coproc"}
# wrappers that run the command after them: name -> options of theirs that take a value
WRAPPERS = {
    "sudo": {"-u", "-g", "-C", "-h", "-p", "-U", "-r", "-t", "-T", "-D", "-R"},
    "doas": {"-u", "-C"},
    "env": {"-u", "-S", "-C", "-P"},
    "nohup": set(), "builtin": set(), "setsid": set(), "stdbuf": set(), "noglob": set(), "nocorrect": set(),
    "exec": {"-a"},
    "nice": {"-n"}, "ionice": {"-c", "-n", "-p"},
    "caffeinate": {"-t", "-w"},
    "timeout": {"-s", "-k", "--signal", "--kill-after"}, "gtimeout": {"-s", "-k", "--signal", "--kill-after"},
    "arch": {"-arch", "-e", "-d"},
    "xargs": {"-I", "-n", "-P", "-L", "-s", "-E", "-d", "-J", "-R", "-S", "-a", "-i", "-l", "-e"},
    "winpty": set(), "command": set(), "time": {"-o", "-f"}, "watch": {"-n", "-d"},
}
# the ways an AppleScript (or its JavaScript twin) tells a program to quit
QUIT = re.compile(r"""\bto\s+quit\b | \bquit\s+(app|application|every|the\s+app|it\b|me\b) | ^\s*quit\s*(saving\b.*)?$
                      | \.quit\s*\(""", re.I | re.X | re.M)
WMIC_ENDS = {"delete", "terminate"}                                          # ours (v22 ci)
WMIC_STOP = re.compile(r"\bwmic(\.exe)?\b.*\b(delete|terminate)\b", re.I | re.S)    # ours (v22 ci)
PS_STOP = re.compile(r"\b(taskkill|tskill|pkill|killall)(\.exe)?\b|\b(stop-process|spps)\b(?![^|;]*\s-id\b)", re.I)


class Word(object):
    __slots__ = ("text", "subs", "raw_vars")

    def __init__(self):
        self.text = ""        # the word as the program would get it (substitutions left out)
        self.subs = []        # the commands inside $( ) and backticks in this word
        self.raw_vars = []    # names of the $variables in this word


class Cmd(object):
    __slots__ = ("words", "piped", "heredoc")

    def __init__(self, piped):
        self.words = []
        self.piped = piped    # True when this command reads the one before it through a |
        self.heredoc = None


def _closing(s, i):
    """s[i] is just past a '$(' or '(': the index of its closing ')', quotes and nesting followed."""
    depth = 1
    n = len(s)
    while i < n:
        c = s[i]
        if c == "\\":
            i += 2
            continue
        if c == "'":
            j = s.find("'", i + 1)
            i = n if j < 0 else j + 1
            continue
        if c == '"':
            i += 1
            while i < n and s[i] != '"':
                i += 2 if s[i] == "\\" else 1
            i += 1
            continue
        if c == "<" and s[i:i + 2] == "<<" and s[i:i + 3] != "<<<":     # a here-document: its body is not code
            m = re.match(r"<<(-?)[ \t]*(['\"]?)([^\s'\"<>|&;()]+)\2", s[i:i + 300])
            if m:
                eol = s.find("\n", i)
                while eol >= 0:
                    nxt = s.find("\n", eol + 1)
                    line = s[eol + 1:(n if nxt < 0 else nxt)]
                    if (line.lstrip("\t") if m.group(1) else line) == m.group(3):
                        break
                    eol = nxt
                if eol >= 0:
                    i = eol + 1 + len(line)
                    continue
            i += 2
            continue
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return n


def _tick(s, i):
    """s[i] is just past a backtick: the index of the closing one."""
    n = len(s)
    while i < n:
        if s[i] == "\\":
            i += 2
            continue
        if s[i] == "`":
            return i
        i += 1
    return n


def _var(s, i, word):
    """s[i] is '$' (not followed by '('): note the variable's name, return the index after it."""
    n = len(s)
    j = i + 1
    if j < n and s[j] == "{":
        k = s.find("}", j)
        k = n if k < 0 else k
        m = re.match(r"[#!]?([A-Za-z_][A-Za-z0-9_]*)", s[j + 1:k])
        if m:
            word.raw_vars.append(m.group(1))
        word.text += s[i:k + 1]
        return k + 1
    m = re.match(r"[A-Za-z_][A-Za-z0-9_]*", s[j:j + 200])
    if m:
        word.raw_vars.append(m.group(0))
        word.text += "$" + m.group(0)
        return j + len(m.group(0))
    word.text += "$"
    return j


def lex(s):
    """The simple commands in a shell line, in order. Each: its words, whether it is fed by a pipe,
    and the text of a here-document handed to it."""
    cmds = []
    cur = Cmd(False)
    word = None
    skip_next = False          # the next word is where a > or < points: not an argument
    waiting = []               # here-documents asked for on this line: (Cmd, delimiter, strip tabs)
    want_delim = None          # set right after a << : the next word is the delimiter
    n = len(s)
    i = 0

    def end_word():
        nonlocal word, skip_next, want_delim
        if word is None:
            return
        w, word = word, None
        if want_delim is not None:
            waiting.append((cur, w.text, want_delim))
            want_delim = None
            return
        if skip_next:
            skip_next = False
            for sub in w.subs:           # > $(pkill x) still runs it
                cur.words.append(_only_subs(sub))
            return
        cur.words.append(w)

    def end_cmd(piped_next):
        nonlocal cur
        end_word()
        if cur.words or cur.heredoc is not None:
            cmds.append(cur)
        cur = Cmd(piped_next)

    while i < n:
        c = s[i]
        if c == "\n":
            end_cmd(False)
            i += 1
            while waiting:               # the here-documents' bodies start on the next line
                owner, delim, strip = waiting.pop(0)
                body = []
                while i < n:
                    j = s.find("\n", i)
                    j = n if j < 0 else j
                    line = s[i:j]
                    i = j + 1
                    if (line.lstrip("\t") if strip else line) == delim:
                        break
                    body.append(line)
                owner.heredoc = "\n".join(body)
            continue
        if c in " \t\r":
            end_word()
            i += 1
            continue
        if c == "\\":
            if i + 1 < n and s[i + 1] == "\n":
                i += 2
                continue
            if word is None:
                word = Word()
            word.text += s[i + 1:i + 2]
            i += 2
            continue
        if c == "'":
            j = s.find("'", i + 1)
            j = n if j < 0 else j
            if word is None:
                word = Word()
            word.text += s[i + 1:j]
            i = j + 1
            continue
        if c == '"':
            if word is None:
                word = Word()
            i += 1
            while i < n and s[i] != '"':
                d = s[i]
                if d == "\\" and i + 1 < n:
                    word.text += s[i + 1]
                    i += 2
                elif d == "$" and s[i + 1:i + 2] == "(":
                    j = _closing(s, i + 2)
                    word.subs.append(s[i + 2:j])
                    i = j + 1
                elif d == "`":
                    j = _tick(s, i + 1)
                    word.subs.append(s[i + 1:j].replace("\\`", "`"))
                    i = j + 1
                elif d == "$":
                    i = _var(s, i, word)
                else:
                    word.text += d
                    i += 1
            i += 1
            continue
        if c == "$" and s[i + 1:i + 2] == "(":
            j = _closing(s, i + 2)
            if word is None:
                word = Word()
            word.subs.append(s[i + 2:j])
            i = j + 1
            continue
        if c == "$" and s[i + 1:i + 2] in ("'", '"'):      # $'...' and $"..."
            i += 1
            continue
        if c == "$":
            if word is None:
                word = Word()
            i = _var(s, i, word)
            continue
        if c == "`":
            j = _tick(s, i + 1)
            if word is None:
                word = Word()
            word.subs.append(s[i + 1:j].replace("\\`", "`"))
            i = j + 1
            continue
        if c in "<>" and s[i + 1:i + 2] == "(":            # <( ) and >( ) run what is inside
            j = _closing(s, i + 2)
            if word is None:
                word = Word()
            word.subs.append(s[i + 2:j])
            i = j + 1
            continue
        if c in "<>":
            if word is not None and word.text.isdigit() and not word.subs:
                word = None                                 # the 2 of 2>
            end_word()
            if s[i:i + 3] == "<<<":
                i += 3
                skip_next = True
                continue
            if s[i:i + 2] == "<<":
                i += 2
                strip = s[i:i + 1] == "-"
                if strip:
                    i += 1
                want_delim = strip
                continue
            i += 1
            while i < n and s[i] in "<>|&":
                i += 1
            skip_next = True
            continue
        if c == "&":
            if s[i + 1:i + 2] == ">":                       # &> file
                end_word()
                i += 2
                if s[i:i + 1] == ">":
                    i += 1
                skip_next = True
                continue
            end_cmd(False)
            i += 2 if s[i + 1:i + 2] == "&" else 1
            continue
        if c == "|":
            if s[i + 1:i + 2] == "|":
                end_cmd(False)
                i += 2
            else:
                end_cmd(True)
                i += 2 if s[i + 1:i + 2] == "&" else 1
            continue
        if c in ";()":
            end_cmd(False)
            i += 1
            continue
        if c == "#" and word is None:                       # a comment, to the end of the line
            j = s.find("\n", i)
            i = n if j < 0 else j
            continue
        if word is None:
            word = Word()
        word.text += c
        i += 1
    end_cmd(False)
    return cmds


def _only_subs(sub):
    w = Word()
    w.subs = [sub]
    return w


def _name(text):
    t = text.replace("\\", "/").rsplit("/", 1)[-1].lower()
    return t[:-4] if t.endswith(".exe") else t


def _is_assign(text):
    return re.match(r"[A-Za-z_][A-Za-z0-9_]*\+?=", text) is not None


def resolve(words):
    """(name of the program really run, its arguments) for one simple command's words; (None, []) if none.
    Leading NAME=value, shell keywords and wrappers like sudo, env, nohup and xargs are passed over."""
    i = 0
    n = len(words)
    for _ in range(40):
        while i < n and (not words[i].text or _is_assign(words[i].text) or words[i].text in KEYWORDS):
            if not words[i].text and not _is_assign(words[i].text) and (words[i].subs):
                # a word that is only $(...): what it prints is the program; the inside is checked apart
                pass
            i += 1
        if i >= n:
            return None, []
        name = _name(words[i].text)
        if name not in WRAPPERS:
            return name, words[i + 1:]
        takes = WRAPPERS[name]
        i += 1
        if name == "command":
            if i < n and words[i].text in ("-v", "-V"):     # only asks where it is
                return None, []
        while i < n and (words[i].text.startswith("-") or (name == "env" and _is_assign(words[i].text))):
            t = words[i].text
            i += 1
            if t == "--":
                break
            if t in takes and i < n:
                i += 1
        if name in ("timeout", "gtimeout") and i < n:       # the length of time
            i += 1
    return None, []


class Found(Exception):
    def __init__(self, what, kind):
        Exception.__init__(self, what)
        self.what = what
        self.kind = kind


def _searches(text, depth):
    """True when this shell text runs a search for processes (pgrep, ps, pidof, ...)."""
    if depth > DEPTH:
        return False
    for cmd in lex(text):
        name, _args = resolve(cmd.words)
        if name in SEARCH:
            return True
        for w in cmd.words:
            for sub in w.subs:
                if _searches(sub, depth + 1):
                    return True
    return False


def scan(text, depth=0, tainted=None):
    """Raises Found for the first thing in this shell text that would stop a program found by name."""
    if depth > DEPTH:
        return
    tainted = set() if tainted is None else tainted
    cmds = lex(text)
    fed_by_search = False                  # an earlier command of this pipeline searched for processes
    for cmd in cmds:
        if not cmd.piped:
            fed_by_search = False
        words = cmd.words
        for w in words:                    # whatever runs inside $( ) runs
            for sub in w.subs:
                scan(sub, depth + 1, tainted)
        # NAME=$(pgrep ...), export NAME=$(...), for NAME in $(pgrep ...): NAME now holds found processes
        texts = [w.text for w in words]
        for k, w in enumerate(words):
            m = re.match(r"([A-Za-z_][A-Za-z0-9_]*)\+?=", w.text)
            if m and any(_searches(sub, depth + 1) for sub in w.subs):
                tainted.add(m.group(1))
        if "for" in texts:
            k = texts.index("for")
            if k + 2 < len(words) and texts[k + 2] == "in":
                rest = words[k + 3:]
                if any(_searches(sub, depth + 1) for w in rest for sub in w.subs) or \
                        any(v in tainted for w in rest for v in w.raw_vars):
                    tainted.add(texts[k + 1])
                words = []                  # "for x in ..." itself runs nothing
        name, args = resolve(words)
        if name in ("read", "mapfile", "readarray") and fed_by_search:
            for a in args:
                if not a.text.startswith("-") and re.match(r"[A-Za-z_][A-Za-z0-9_]*$", a.text):
                    tainted.add(a.text)
        if name in FLAT:
            raise Found(name, "name")
        if name == "kill":
            if fed_by_search:
                raise Found("kill", "search")
            for a in args:
                if any(_searches(sub, depth + 1) for sub in a.subs):
                    raise Found("kill", "search")
                if any(v in tainted for v in a.raw_vars):
                    raise Found("kill", "search")
        if name == "osascript":
            scripts = []
            for k, a in enumerate(args):
                if a.text == "-e" and k + 1 < len(args):
                    scripts.append(args[k + 1].text)
            if cmd.heredoc:
                scripts.append(cmd.heredoc)
            whole = "\n".join(scripts)
            if QUIT.search(whole):
                raise Found("osascript", "quit")
        if name in SHELLS or name == "eval":
            inner = None
            if name == "eval":
                inner = " ".join(a.text for a in args)
                for a in args:
                    for sub in a.subs:
                        scan(sub, depth + 1, tainted)
            else:
                for k, a in enumerate(args):
                    t = a.text
                    if t.startswith("-") and not t.startswith("--") and "c" in t[1:] and k + 1 < len(args):
                        inner = args[k + 1].text
                        break
                if inner is None and cmd.heredoc:
                    inner = cmd.heredoc
            if inner:
                scan(inner, depth + 1, tainted)
        # ours (v22 ci): wmic process where "name='chrome.exe'" delete (or ... call terminate) stops what
        # its search finds; never-touch.ps1 refused it on the PowerShell tool, this file let it through Bash
        if name == "wmic" and any(a.text.lower() in WMIC_ENDS for a in args):
            raise Found("wmic", "wmic")
        if name in ("cmd", "powershell", "pwsh"):
            joined = " ".join(a.text for a in args)
            m = PS_STOP.search(joined)
            if m:
                raise Found((m.group(1) or m.group(3)).lower(), "name")
            if WMIC_STOP.search(joined):                            # ours (v22 ci)
                raise Found("wmic", "wmic")
        if name == "find":
            for k, a in enumerate(args):
                if a.text in ("-exec", "-execdir", "-ok", "-okdir") and k + 1 < len(args):
                    inner, _a = resolve(args[k + 1:])
                    if inner in FLAT:
                        raise Found(inner, "name")
        if name in SEARCH:
            fed_by_search = True
        elif name is not None and not cmd.piped:
            fed_by_search = False


def line_for(found):
    if found.kind == "quit":
        did = "it tells another program to quit (osascript)"
    elif found.kind == "wmic":                                                  # ours (v22 ci)
        did = "it stops programs found by a search (wmic), and that can be someone else's program"
    elif found.kind == "search":
        did = "it stops whatever a search for processes finds (kill fed by a search), and that can be someone else's program"
    else:
        did = "%s stops programs by name, and that can close the photographer's browser or editor" % found.what
    return ("Not run, by the Assistant's rule \"never touch another program\": " + did + ". "
            "Stop only something you started yourself, with the Assistant's own command for it or its exact "
            "process number (kill 12345; on a PC, Stop-Process -Id 12345). If a program looks stuck, tell the "
            "photographer in one plain line and let them quit and reopen it. Do not try another way round.")


def verdict(raw):
    """None to let the command run, or the one line that says why not. Never raises."""
    try:
        if isinstance(raw, bytes):
            raw = raw.decode("utf-8", "replace")
        data = json.loads(raw)
        if not isinstance(data, dict):
            return None
        if data.get("tool_name") not in (None, "Bash"):
            return None
        tool_input = data.get("tool_input")
        command = tool_input.get("command") if isinstance(tool_input, dict) else None
        if not isinstance(command, str) or not command or len(command) > MOST:
            return None
        try:
            scan(command)
        except Found as f:
            return line_for(f)
        return None
    except BaseException:                      # a fault of ours never stops their command
        return None


def main():
    try:
        raw = sys.stdin.buffer.read(MOST * 8 + 1)
    except BaseException:
        return 0
    line = verdict(raw)
    if line is None:
        return 0
    try:
        sys.stderr.write(line + "\n")
        sys.stderr.flush()
    except BaseException:
        pass
    return 2


if __name__ == "__main__":
    sys.exit(main())
