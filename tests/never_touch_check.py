#!/usr/bin/env python3
"""Never touch another program: the rule, the hook behind it, and the safe way.

Why: the chat once typed `pkill -f "<name>.py" -n`; on a Mac the trailing -n was read as a second
pattern and every program with "-n" in its command line was stopped (all of a photographer's Chrome
tabs). The plugin's own scripts only ever stop a helper by the exact number they started, but nothing
stopped the chat from typing such a line. Now: a rule in both skills, and a hook (plugins/the-engine/
hooks/) that Claude Code runs before every command the Assistant types and that refuses those lines.

What is checked (standard library only, Python 3.9 and up, a Mac and a PC; no browser, no page
server, nothing of the photographer's touched; --chrome is accepted and changes nothing):
  refuse    40+ commands that must be refused, through the hook's own code and as Claude Code runs it
  allow     40+ ordinary commands that must go ahead, silently (a file named pkill-notes.md, grep pkill,
            echo "killall", a commit message, kill by exact number, a here-document)
  odd       bad JSON, nothing, bytes that are not UTF-8, a huge command, the wrong shapes: go ahead, silently
  launcher  never-touch.sh: no Python, a Python that will not start, a path with a space; an ordinary
            command never starts Python at all
  json      hooks.json is in the shape Claude Code's documentation gives, and names files that are there
  ps1       never-touch.ps1 (the PC's PowerShell tool): run for real only on Windows
  words     the rule is in both skills, the description did not grow, the safe way and the PC line are
            there, and no instruction tells the Assistant to quit, stop or restart another program
  tools     check_plugin.py stops on a broken hooks.json, and build_zip.sh checks the zip carries the hooks

    python3 tests/never_touch_check.py [--only refuse,allow,...] [--chrome]
"""
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = ROOT / "plugins" / "the-engine"
HOOKS = PLUGIN / "hooks"
SM = PLUGIN / "skills" / "studio-manager"
REEL = PLUGIN / "skills" / "assistant-make-a-reel"
WINDOWS = os.name == "nt"

passed = failed = skipped = 0


def check(name, ok, detail=""):
    global passed, failed
    if ok:
        passed += 1
        print("ok   ", name)
    else:
        failed += 1
        print("FAIL ", name, ("-> " + str(detail)[:600]) if detail != "" else "")


def skip(name, why):
    global skipped
    skipped += 1
    print("SKIP ", name, "(" + why + ")")


def load():
    spec = importlib.util.spec_from_file_location("never_touch", str(HOOKS / "never_touch.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def hook_input(command, tool="Bash"):
    """What Claude Code hands a PreToolUse hook on stdin (the documentation's own example, its fields)."""
    return json.dumps({
        "session_id": "abc123", "prompt_id": "550e8400-e29b-41d4-a716-446655440000",
        "transcript_path": "/home/user/.claude/projects/x/transcript.jsonl", "cwd": "/home/user/my-project",
        "permission_mode": "default", "hook_event_name": "PreToolUse", "tool_name": tool,
        "tool_input": {"command": command, "description": "a step", "timeout": 120000, "run_in_background": False},
        "tool_use_id": "toolu_01ABC123"})


HEREDOC_COMMIT = "git commit -m \"$(cat <<'EOF'\nIt's the rule: never pkill, never killall\n\nCo-Authored-By: x\nEOF\n)\""

REFUSE = [
    # the line that did it, and its plain forms
    'pkill -f "serve_report.py" -n',
    'python3 x.py; pkill -f "x.py" -n',
    # ours (v41 fix): a quote or backslash inside the word, which the shell takes out before it runs it
    "pkil\\l Chrome",
    "p'k'ill -f node",
    "k\\ill $(pgrep Chrome)",
    "pkill Chrome",
    'killall "Google Chrome"',
    "killall -9 CapCut",
    "taskkill /IM chrome.exe /F",
    "taskkill.exe /PID 1234 /F",
    "tskill chrome",
    # by a path, behind a wrapper, in the middle of a line
    "/usr/bin/pkill -f foo",
    "sudo pkill -f python",
    "sudo -u root killall Finder",
    "nohup pkill x &",
    "env FOO=1 killall x",
    "FOO=1 pkill x",
    "timeout 5 pkill -f x",
    "command pkill x",
    "exec killall x",
    "cd /tmp && pkill -f x",
    "echo start; killall Finder",
    "true || pkill x",
    "if true; then pkill x; fi",
    "{ pkill x; }",
    "(pkill x)",
    "ls\npkill -f posting_queue.py",
    "xargs pkill < names.txt",
    r"find . -name x -exec pkill y \;",
    # inside another shell, or inside $( )
    'bash -c "pkill -f x"',
    "sh -lc 'killall Lightroom'",
    'eval "pkill x"',
    "echo $(pkill x)",
    "echo `killall x`",
    'echo "now: $(pkill -f x)"',
    "sh <<EOF\npkill -f x\nEOF",
    HEREDOC_COMMIT + " && pkill -f x",
    "cmd /c taskkill /IM x.exe",
    'powershell -Command "Stop-Process -Name chrome"',
    # ours (v22 ci): wmic stops whatever its search finds; through Bash (Git Bash on a PC) too
    "wmic process where \"name='chrome.exe'\" delete",
    "wmic.exe process where name=chrome.exe call terminate",
    "cmd /c wmic process where name=x.exe delete",
    # kill fed by a search
    "kill $(pgrep -f serve_report.py)",
    "kill -9 `pgrep Chrome`",
    'kill -TERM "$(pgrep -f home.py)"',
    "pgrep -f posting_queue | xargs kill",
    "ps aux | grep serve_report | grep -v grep | awk '{print $2}' | xargs kill -9",
    "kill -TERM $(ps aux | grep '[s]erve' | awk '{print $2}')",
    "PID=$(pgrep -f posting_queue.py); kill $PID",
    "PIDS=`pgrep -f foo`; kill -9 $PIDS",
    'export P="$(pidof chrome)" && kill ${P}',
    'for p in $(pgrep -f home.py); do kill "$p"; done',
    "pgrep -f x | while read pid; do kill $pid; done",
    "kill -9 $(lsof -ti:8791)",
    # telling a program to quit
    "osascript -e 'tell application \"Google Chrome\" to quit'",
    "osascript -e 'tell app \"Safari\" to quit'",
    "osascript -e 'quit app \"CapCut\"'",
    "osascript <<EOF\ntell application \"Adobe Lightroom Classic\"\n  quit\nend tell\nEOF",
    "osascript -l JavaScript -e 'Application(\"CapCut\").quit()'",
]

ALLOW = [
    "ls -la",
    'python3 "/Users/x/.claude/plugins/the-engine/skills/studio-manager/scripts/home.py" url',
    'python3 "/p/skills/assistant-make-a-reel/scripts/reel.py" make --kill-switch off',
    # stopping its own, by the exact number
    "kill 12345",
    "kill -9 12345",
    "kill -TERM 12345 12346",
    "kill $PID",
    'kill "$SERVER_PID"',
    "kill %1",
    "kill -0 4321",
    "kill $(cat /tmp/x/server.pid)",
    "python3 serve.py & echo $! > pid.txt; sleep 1; kill \"$(cat pid.txt)\"",
    "python3 serve.py &\nPID=$!\nsleep 2\nkill $PID",
    "ps -p 123 && kill 123",
    # the words, not the deed
    "grep -rn pkill plugins/",
    'grep -rn "kill $(pgrep" docs/ || true',
    'rg "kill \\$\\(pgrep" docs',
    'echo "killall"',
    "echo pkill killall taskkill",
    "cat pkill-notes.md",
    "ls killall.txt taskkill/",
    "./pkill-notes.sh",
    "python3 pkill.py",
    'touch "pkill -f x"',
    'git commit -m "never use pkill, killall or taskkill"',
    "git log --grep=pkill",
    HEREDOC_COMMIT,
    HEREDOC_COMMIT + " && git push",
    "python3 -c \"print('pkill -f x')\"",
    "python3 - <<'PY'\nprint(\"killall Finder\")\nPY",
    "cat <<EOF\npkill -f x\nkill $(pgrep y)\nEOF",
    "cat > notes.md <<'EOF'\nNever run: pkill, killall.\nIt's a rule (really).\nEOF\nls",
    "ls # pkill -f x",
    "man pkill",
    "which killall",
    "command -v pkill",
    "type taskkill",
    "wmic logicaldisk get name,freespace",        # ours (v22 ci): wmic that only reads
    "wmic process list brief",
    'export NOTE="taskkill is not for us"',
    "printf 'tell application \"X\" to quit\\n' > note.txt",
    "echo 'osascript -e \"quit app X\"'",
    # looking is not stopping
    "pgrep -f serve_report.py",
    "pgrep -f x || echo none",
    "ps aux | grep serve",
    "VAR=$(pgrep -f x); echo $VAR",
    "lsof -ti:8791",
    # opening a program, other programs' own words
    "open -a CapCut",
    "osascript -e 'tell application \"Finder\" to activate'",
    "osascript -e 'display notification \"done\"'",
    "docker kill abc",
    "tmux kill-session -t x",
    "curl -s http://127.0.0.1:8801/home > /dev/null 2>&1 &",
    "echo \"$(date) pkill\"",
    "sed -n 1,5p quit-notes.md",
]

PS_REFUSE = [
    "taskkill /IM chrome.exe /F",
    "taskkill.exe /PID 12 /F",
    "python x.py; taskkill /F /IM y.exe",
    "Stop-Process -Name chrome",
    "Stop-Process -ProcessName chrome -Force",
    "kill -Name chrome",
    "spps -n chrome",
    "Get-Process chrome | Stop-Process",
    "Get-Process chrome | Stop-Process -Force",
    "Stop-Process -Id (Get-Process chrome).Id",
    "(Get-Process chrome).Kill()",
    "Get-Process chrome | ForEach-Object { $_.Kill() }",
    "$p = Get-Process chrome; Stop-Process -Id $p.Id",
    "cmd /c taskkill /IM x.exe",
    '& "taskkill.exe" /IM x.exe',
    "Start-Process taskkill -ArgumentList '/IM','x.exe'",
    "wmic process where \"name='chrome.exe'\" delete",
]
PS_ALLOW = [
    "Stop-Process -Id 1234",
    "kill 1234",
    "$id = 55; Stop-Process -Id $id",
    "Get-Process python",
    "Get-Process | Sort-Object CPU",
    'Write-Output "taskkill"',
    'python3 "C:/Users/Jane Doe/.claude/plugins/the-engine/skills/studio-manager/scripts/home.py" url',
    "Select-String -Pattern taskkill -Path notes.md",
    "Get-Content pkill-notes.md",
    'git commit -m "no taskkill, no Stop-Process -Name"',
    "Get-ChildItem",
]

ODD = [
    ("nothing at all", b""),
    ("not JSON", b"pkill -f x"),
    ("JSON cut off", b'{"tool_name": "Bash", "tool_input": {"command": "pkill'),
    ("a list, not an object", b'["pkill -f x"]'),
    ("a bare word", b'"pkill"'),
    ("no tool_input", b'{"tool_name": "Bash"}'),
    ("tool_input is a word", b'{"tool_name": "Bash", "tool_input": "pkill x"}'),
    ("command is a number", b'{"tool_name": "Bash", "tool_input": {"command": 7}}'),
    ("command is a list", b'{"tool_name": "Bash", "tool_input": {"command": ["pkill", "x"]}}'),
    ("command is empty", b'{"tool_name": "Bash", "tool_input": {"command": ""}}'),
    ("another tool's input", b'{"tool_name": "Write", "tool_input": {"command": "pkill x", "content": "killall"}}'),
    ("bytes that are not UTF-8", b'\xff\xfe{"tool_name": "Bash", "tool_input": {"command": "ls \xff kill "}}'),
    ("nulls", b'\x00\x00kill \x00'),
    ("quotes that never close", json.dumps({"tool_name": "Bash", "tool_input": {"command": "echo \"kill $(( ` ' <<EOF"}}).encode()),
    ("only brackets", json.dumps({"tool_name": "Bash", "tool_input": {"command": "((((((((((kill " * 200}}).encode()),
    ("a huge command", json.dumps({"tool_name": "Bash", "tool_input": {"command": "echo " + "kill x " * 400000}}).encode()),
]


def run_py(raw, exe=None):
    p = subprocess.run([exe or sys.executable, str(HOOKS / "never_touch.py")], input=raw, capture_output=True, timeout=60)
    return p.returncode, p.stdout, p.stderr


def sh_exe():
    return shutil.which("sh")


def run_sh(raw, script=None, env=None, sh=None):
    script = Path(script or HOOKS / "never-touch.sh")
    p = subprocess.run([sh or sh_exe(), script.as_posix()], input=raw, capture_output=True, timeout=60, env=env)
    return p.returncode, p.stdout, p.stderr


def run_refuse(nt):
    check("there are 40 or more commands that must be refused", len(REFUSE) >= 40, len(REFUSE))
    wrong = [c for c in REFUSE if nt.verdict(hook_input(c)) is None]
    check("every one of them is refused by the hook's own code (%d)" % len(REFUSE), not wrong, wrong)
    lines = [nt.verdict(hook_input(c)) or "" for c in REFUSE]
    check("each refusal is one plain line that says what to do instead",
          all("\n" not in l and "never touch another program" in l and "exact" in l and "photographer" in l for l in lines),
          [l for l in lines if "exact" not in l][:2])
    check("the line never tells it to try another way, and names no file path",
          all("Do not try another way round." in l and "/" not in l.replace("12345; on", "") for l in lines), lines[:1])
    wrong = []
    for c in REFUSE:
        code, out, err = run_py(hook_input(c).encode("utf-8"))
        if code != 2 or out or not err.strip() or len(err.strip().splitlines()) != 1:
            wrong.append((c, code, out[:80], err[:80]))
    check("run as a program: exit 2, the reason on stderr and nothing on stdout (what Claude Code reads as a refusal)", not wrong, wrong[:3])
    if sh_exe():
        wrong = []
        for c in REFUSE:
            code, out, err = run_sh(hook_input(c).encode("utf-8"))
            if code != 2 or out or len(err.strip().splitlines()) != 1:
                wrong.append((c, code, err[:80]))
        check("through never-touch.sh, as Claude Code starts it: exit 2 and the one line", not wrong, wrong[:3])
    else:
        skip("through never-touch.sh", "no sh on this computer")
    check("the line that did it names pkill", "pkill stops programs by name" in (nt.verdict(hook_input(REFUSE[0])) or ""))
    check("kill fed by a search says so", "fed by a search" in (nt.verdict(hook_input("kill $(pgrep -f x)")) or ""))
    check("an osascript quit says so", "quit" in (nt.verdict(hook_input(REFUSE[-5])) or ""))


def run_allow(nt):
    check("there are 40 or more commands that must go ahead", len(ALLOW) >= 40, len(ALLOW))
    wrong = [c for c in ALLOW if nt.verdict(hook_input(c)) is not None]
    check("every one of them goes ahead by the hook's own code (%d)" % len(ALLOW), not wrong, wrong)
    wrong = []
    for c in ALLOW:
        code, out, err = run_py(hook_input(c).encode("utf-8"))
        if code != 0 or out or err:
            wrong.append((c, code, out[:80], err[:80]))
    check("run as a program: exit 0 and not a word (no decision: Claude Code's own permission flow carries on)", not wrong, wrong[:3])
    if sh_exe():
        wrong = []
        for c in ALLOW:
            code, out, err = run_sh(hook_input(c).encode("utf-8"))
            if code != 0 or out or err:
                wrong.append((c, code, err[:80]))
        check("through never-touch.sh: exit 0 and not a word", not wrong, wrong[:3])
    else:
        skip("through never-touch.sh", "no sh on this computer")
    check("the PowerShell tool's commands are left to never-touch.ps1 (this file reads only Bash)",
          nt.verdict(hook_input("taskkill /IM x.exe", tool="PowerShell")) is None)
    # ours (v22 ci): the PC twin. never-touch.ps1's first look is a regular expression; the same one,
    # read out of the file, must pass every PowerShell line it has to refuse (it let wmic ... delete through)
    ps_text = (HOOKS / "never-touch.ps1").read_text(encoding="utf-8")
    m = re.search(r"\$raw -notmatch '([^']+)'", ps_text)
    pat = m.group(1).replace("(?i)", "") if m else None
    missed = [c for c in PS_REFUSE if not (pat and re.search(pat, hook_input(c, tool="PowerShell"), re.I))]
    check("never-touch.ps1's first look lets every line it must refuse through to the real look (%d)" % len(PS_REFUSE), not missed, missed)
    check("never-touch.ps1 reads only the PowerShell tool's command (another tool's, or Bash's, goes ahead): as never_touch.py reads only Bash's",
          re.search(r"\$tool = \$data\.tool_name", ps_text) is not None
          and re.search(r"if \(\$null -ne \$tool -and -not \(\$tool -is \[string\] -and \$tool -ceq 'PowerShell'\)\) \{ exit 0 \}", ps_text) is not None)


def run_odd(nt):
    wrong = []
    for name, raw in ODD:
        try:
            v = nt.verdict(raw)
        except BaseException as e:      # noqa: B902
            v = "raised " + repr(e)
        if v is not None:
            wrong.append((name, v[:80]))
    check("odd input never raises and never refuses (%d kinds)" % len(ODD), not wrong, wrong)
    wrong = []
    slow = 0
    for name, raw in ODD:
        t = time.time()
        code, out, err = run_py(raw)
        slow = max(slow, time.time() - t)
        if code != 0 or out or err:
            wrong.append((name, code, err[:120]))
    check("run as a program on odd input: exit 0 and not a word", not wrong, wrong[:3])
    check("the slowest odd input took under 10 seconds (the hook's own limit)", slow < 10, round(slow, 2))
    if sh_exe():
        wrong = []
        for name, raw in ODD:
            code, out, err = run_sh(raw)
            if code != 0 or out or err:
                wrong.append((name, code, err[:120]))
        check("through never-touch.sh on odd input: exit 0 and not a word", not wrong, wrong[:3])
    else:
        skip("through never-touch.sh on odd input", "no sh on this computer")
    # a fault of the hook's own lets the command go ahead
    keep = nt.scan
    try:
        def boom(*a, **k):
            raise RuntimeError("a fault of ours")
        nt.scan = boom
        check("a fault inside the hook lets the command go ahead (fail open)", nt.verdict(hook_input("pkill x")) is None)
    finally:
        nt.scan = keep
    check("...and with the fault gone the same command is refused again", nt.verdict(hook_input("pkill x")) is not None)


def _tools_dir(tmp, names=("cat", "dirname", "uname", "printf", "rm", "touch")):
    """A folder to use as the whole PATH: only these everyday tools, so no Python can be found."""
    d = Path(tmp) / "bin"
    d.mkdir()
    for n in names:
        real = shutil.which(n)
        if real:
            os.symlink(real, str(d / n))
    return d


def run_launcher(nt):
    sh = "/bin/sh"
    if WINDOWS or not os.path.exists(sh):
        skip("never-touch.sh's own care (no Python, a broken Python, a path with a space)", "needs a Mac's or Linux's /bin/sh")
        return
    refuse = hook_input('pkill -f "x.py" -n').encode()
    plain = hook_input('python3 "/Users/x/skills/studio-manager/scripts/home.py" url').encode()
    with tempfile.TemporaryDirectory() as tmp:
        tools = _tools_dir(tmp)
        env = {"PATH": str(tools), "HOME": tmp}
        code, out, err = run_sh(refuse, env=env, sh=sh)
        check("no Python on this computer: the command goes ahead, silently (never a wall in front of every command)",
              (code, out, err) == (0, b"", b""), (code, err[:200]))
        # a Python that will not start (the Microsoft Store's stand-in on a PC behaves so), then one that does
        marker = Path(tmp) / "started"
        (tools / "python3").write_text("#!/bin/sh\necho 'Python was not found' >&2\nexit 9\n")
        os.chmod(str(tools / "python3"), 0o755)
        code, out, err = run_sh(refuse, env=env, sh=sh)
        check("a python3 that will not start, and no other: goes ahead, silently", (code, out, err) == (0, b"", b""), (code, err[:200]))
        (tools / "python").write_text("#!/bin/sh\nexec '%s' \"$@\"\n" % sys.executable)
        os.chmod(str(tools / "python"), 0o755)
        code, out, err = run_sh(refuse, env=env, sh=sh)
        check("a python3 that will not start, but a python that does: refused through the second",
              code == 2 and b"never touch another program" in err and b"Python was not found" not in err, (code, err[:200]))
        # an ordinary command never starts Python at all
        (tools / "python3").write_text("#!/bin/sh\ntouch '%s'\nexit 0\n" % marker)
        code, out, err = run_sh(plain, env=env, sh=sh)
        check("an ordinary command (a script in the plugin's own skills folder) never starts Python", code == 0 and not marker.exists(), code)
        code, out, err = run_sh(hook_input("kill 12345").encode(), env=env, sh=sh)
        check("...and a kill does start it (the quick look only lets through what cannot matter)", marker.exists())
        # ours (v41 fix): with no tr on the computer the quick look's own loop takes the quotes out
        (tools / "python3").write_text("#!/bin/sh\nexec '%s' \"$@\"\n" % sys.executable)
        hid = ["pkil\\l Chrome", "p'k'ill -f node", "k\\ill $(pgrep Chrome)", 'p"k"ill x', "kil''lall Finder"]
        bad = [c for c in hid if run_sh(hook_input(c).encode(), env=env, sh=sh)[0] != 2]
        check("a quote or backslash inside the word, and no tr: still refused (%d)" % len(hid), not bad, bad)
        bad = [c for c in hid if run_sh(hook_input(c).encode(), sh=sh)[0] != 2]
        check("...and with tr: still refused", not bad, bad)
        # a Python that prints a reason but does not exit 2 decides nothing
        (tools / "python3").write_text("#!/bin/sh\necho 'Traceback: boom' >&2\nexit 1\n")
        (tools / "python").unlink()
        code, out, err = run_sh(refuse, env=env, sh=sh)
        check("a Python that crashes: goes ahead, and its error is not shown", (code, out, err) == (0, b"", b""), (code, err[:200]))
    # as Claude Code runs a shell-form hook: sh -c "<command>", ${CLAUDE_PLUGIN_ROOT} put in, a space in the path
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "plug ins" / "the engine's copy"
        shutil.copytree(str(HOOKS), str(root / "hooks"))
        cfg = json.loads((HOOKS / "hooks.json").read_text(encoding="utf-8"))
        bash = [g for g in cfg["hooks"]["PreToolUse"] if g["matcher"] == "Bash"][0]["hooks"][0]
        command = bash["command"].replace("${CLAUDE_PLUGIN_ROOT}", str(root).replace("'", "'\\''") if False else str(root))
        # the path has an apostrophe and a space; the command's own double quotes must hold it
        env = dict(os.environ, CLAUDE_PLUGIN_ROOT=str(root))
        p = subprocess.run([sh, "-c", command], input=refuse, capture_output=True, timeout=60, env=env)
        check("hooks.json's own command, run the way Claude Code runs it from a folder with a space and an apostrophe: refused",
              p.returncode == 2 and b"never touch another program" in p.stderr and not p.stdout, (p.returncode, p.stderr[:200]))
        p = subprocess.run([sh, "-c", command], input=plain, capture_output=True, timeout=60, env=env)
        check("...and an ordinary command goes ahead, silently", (p.returncode, p.stdout, p.stderr) == (0, b"", b""), (p.returncode, p.stderr[:200]))
        t = time.time()
        for _ in range(20):
            subprocess.run([sh, "-c", command], input=plain, capture_output=True, timeout=60, env=env)
        each = (time.time() - t) / 20
        check("an ordinary command is held up by well under a quarter of a second (%.0f ms here)" % (each * 1000), each < 0.25, each)
        # the hook's files gone (an update moved the plugin): never a wall
        (root / "hooks" / "never_touch.py").unlink()
        p = subprocess.run([sh, "-c", command], input=refuse, capture_output=True, timeout=60, env=env)
        check("never_touch.py missing: goes ahead, silently", (p.returncode, p.stdout, p.stderr) == (0, b"", b""), (p.returncode, p.stderr[:200]))
    old = "/usr/bin/python3"
    if sys.platform == "darwin" and os.path.exists(old):
        code, out, err = run_py(hook_input(REFUSE[0]).encode(), exe=old)
        code2, out2, err2 = run_py(hook_input(ALLOW[1]).encode(), exe=old)
        check("under the Python a Mac comes with: the same two answers", code == 2 and code2 == 0 and not err2, (code, code2, err2[:200]))
    else:
        skip("under the Python a Mac comes with", "not a Mac with /usr/bin/python3")


def run_json(nt):
    raw = (HOOKS / "hooks.json").read_text(encoding="utf-8")
    try:
        cfg = json.loads(raw)
    except ValueError as e:
        check("hooks.json is JSON", False, e)
        return
    check("hooks.json is JSON with the top-level \"hooks\" key (a file with only the events does not load)",
          isinstance(cfg, dict) and isinstance(cfg.get("hooks"), dict) and set(cfg) <= {"description", "hooks"}, list(cfg))
    events = cfg.get("hooks") or {}
    check("the events are PreToolUse (the only one that can stop a command before it runs) and UserPromptSubmit (the greeting hook, hello.sh)", list(events) == ["PreToolUse", "UserPromptSubmit"], list(events))
    groups = events.get("PreToolUse") or []
    matchers = [g.get("matcher") for g in groups]
    check("one entry for the Bash tool and one for a PC's PowerShell tool, each an exact name",
          matchers == ["Bash", "PowerShell"] and all(re.match(r"^[A-Za-z0-9_|, -]+$", m) for m in matchers), matchers)
    handlers = [h for g in groups for h in g.get("hooks") or []]
    known = {"type", "command", "args", "timeout", "onFailure", "shell", "if", "statusMessage", "async"}
    check("every handler is a command hook with only fields the documentation lists",
          len(handlers) == 2 and all(h.get("type") == "command" and set(h) <= known for h in handlers), handlers)
    check("neither can ever block on its own failure (onFailure is continue, never block), and neither runs in the background",
          all(h.get("onFailure") == "continue" and not h.get("async") for h in handlers), handlers)
    check("each has a short time limit of its own (the default is ten minutes)",
          all(isinstance(h.get("timeout"), int) and 0 < h["timeout"] <= 30 for h in handlers), [h.get("timeout") for h in handlers])
    if len(handlers) != 2:
        return
    bash, ps = handlers
    check("the Bash one is shell form through sh, with the plugin's folder in double quotes (a user folder can have a space)",
          "args" not in bash and bash["command"] == 'sh "${CLAUDE_PLUGIN_ROOT}"/hooks/never-touch.sh', bash)
    check("it does not depend on the file being marked as a program (an upload can lose that mark)", bash["command"].startswith("sh "))
    check("the PowerShell one is exec form: powershell.exe itself, the script as one argument, no profile, no questions",
          ps.get("command") == "powershell.exe" and isinstance(ps.get("args"), list) and ps["args"][-2:] == ["-File", "${CLAUDE_PLUGIN_ROOT}/hooks/never-touch.ps1"]
          and "-NoProfile" in ps["args"] and "-NonInteractive" in ps["args"], ps)
    named = set(re.findall(r"hooks/([A-Za-z0-9_.-]+)", json.dumps(cfg)))
    check("every file hooks.json names is in the plugin, and never_touch.py beside never-touch.sh",
          named == {"never-touch.sh", "never-touch.ps1", "hello.sh"} and all((HOOKS / n).is_file() for n in named | {"never_touch.py"}), named)
    here = sorted(p.name for p in HOOKS.iterdir() if p.name != "__pycache__")
    check("the hooks folder holds those five files and nothing else", here == ["hello.sh", "hooks.json", "never-touch.ps1", "never-touch.sh", "never_touch.py"], here)
    for n in ("never-touch.ps1", "never-touch.sh", "hooks.json"):
        check("%s is plain ASCII (the PowerShell every PC has misreads anything else)" % n, all(b < 127 for b in (HOOKS / n).read_bytes()))
    check("never-touch.sh has no Windows line ends (sh would stop on them)", b"\r" not in (HOOKS / "never-touch.sh").read_bytes())
    run_line_ends()
    sh_text = (HOOKS / "never-touch.sh").read_text(encoding="utf-8")
    # ours (v22 ci): a newer bash (Git Bash on a PC) warns on stderr about a null in $(cat); only on GitHub's
    # Windows machine does the odd-input part see it, so here the read itself must sit in braces sent to /dev/null
    check("never-touch.sh reads its input inside braces whose own stderr goes nowhere (no bash warning can leak)",
          re.search(r"(?m)^\{ input=\$\(cat 2>/dev/null\); \} 2>/dev/null \|\| exit 0$", sh_text) is not None)
    check("never-touch.sh can only end 0 or 2", set(re.findall(r"\bexit (\S+)", sh_text)) == {"0", "2"}, set(re.findall(r"\bexit (\S+)", sh_text)))
    ps_text = (HOOKS / "never-touch.ps1").read_text(encoding="utf-8")
    code_only = "\n".join(l for l in ps_text.splitlines() if not l.strip().startswith("#"))
    check("never-touch.ps1 can only end 0 or 2, and everything is inside one try with a catch that lets the command go",
          set(re.findall(r"\bexit (\S+)", code_only)) == {"0", "2"} and re.search(r"\}\s*catch\s*\{\s*exit 0\s*\}\s*$", code_only.strip()) is not None
          and code_only.strip().startswith("$ErrorActionPreference = 'Stop'\ntry {"))
    py_text = (HOOKS / "never_touch.py").read_text(encoding="utf-8")
    imports = set(re.findall(r"^(?:import|from) ([a-z_]+)", py_text, re.M))
    check("never_touch.py needs nothing but Python's own json, re and sys", imports == {"json", "re", "sys"}, imports)
    check("never_touch.py starts no program and stops none (it only reads a line and answers)",
          not re.search(r"os\.kill|os\.system|subprocess|Popen|signal\.", py_text))
    check("never-touch.sh runs nothing but cat, dirname, uname, xcode-select -p, printf and the Python it found",
          not re.search(r"(?m)^\s*(pkill|killall|taskkill|kill|rm|mv)\b", sh_text))
    check("never-touch.ps1 runs no program and stops none",
          not re.search(r"(?m)^\s*(Stop-Process|taskkill|kill|spps|Start-Process|Remove-Item|&)\s", code_only) and ".Kill()" not in code_only)


def run_line_ends():
    """ours (v22 ci): git on a PC turns LF into CRLF on checkout unless .gitattributes says otherwise, and
    git archive of a sub-folder (build_zip.sh) follows the root .gitattributes only with --worktree-attributes.
    Played here with core.autocrlf=true, which does the same on a Mac."""
    git = shutil.which("git")
    if not git:
        skip("every .sh keeps LF in a PC's clone and in the zip", "no git on this computer")
        return
    attr = subprocess.run([git, "check-attr", "eol", "--", "plugins/the-engine/hooks/never-touch.sh"], cwd=str(ROOT),
                          capture_output=True, text=True).stdout
    check("git keeps never-touch.sh LF on every computer (.gitattributes: *.sh eol=lf)", attr.strip().endswith("eol: lf"), attr)
    zip_text = (ROOT / "tools" / "build_zip.sh").read_text(encoding="utf-8")
    check("build_zip.sh follows .gitattributes for the plugin's folder and refuses a .sh with Windows line ends",
          "git archive --worktree-attributes " in zip_text and "Windows line ends" in zip_text)
    gattr = ROOT / ".gitattributes"
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp) / "repo"
        (repo / "plugins" / "the-engine" / "hooks").mkdir(parents=True)
        shutil.copy(str(HOOKS / "never-touch.sh"), str(repo / "plugins" / "the-engine" / "hooks" / "never-touch.sh"))
        if gattr.is_file():
            shutil.copy(str(gattr), str(repo / ".gitattributes"))
        empty = Path(tmp) / "empty.gitconfig"
        empty.write_text("", encoding="utf-8")
        env = dict(os.environ, GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=str(empty), GIT_AUTHOR_NAME="t",
                   GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")

        def g(cwd, *a):
            return subprocess.run([git] + list(a), cwd=str(cwd), capture_output=True, env=env)
        g(repo, "init", "-q")
        g(repo, "add", "-A")
        g(repo, "commit", "-qm", "a")
        g(tmp, "-c", "core.autocrlf=true", "clone", "-q", str(repo), str(Path(tmp) / "clone"))
        got = Path(tmp) / "clone" / "plugins" / "the-engine" / "hooks" / "never-touch.sh"
        check("a clone by a PC's git (core.autocrlf=true) gets never-touch.sh with LF line ends",
              got.is_file() and b"\r" not in got.read_bytes())
        z = Path(tmp) / "a.zip"
        g(repo, "-c", "core.autocrlf=true", "archive", "--worktree-attributes", "--format=zip", "-o", str(z), "HEAD:plugins/the-engine")
        import zipfile
        try:
            data = zipfile.ZipFile(str(z)).read("hooks/never-touch.sh")
        except Exception:      # noqa: BLE001
            data = b"\r"
        check("...and so does the zip build_zip.sh makes there", b"\r" not in data)


def run_ps1(nt):
    exe = shutil.which("powershell.exe") or shutil.which("powershell") if WINDOWS else None
    if not exe:
        skip("never-touch.ps1, run for real (%d to refuse, %d to let go)" % (len(PS_REFUSE), len(PS_ALLOW)), "only on Windows: PowerShell reads its own commands")
        check("there are PowerShell commands ready for a PC to try", len(PS_REFUSE) >= 15 and len(PS_ALLOW) >= 10)
        return
    cfg = json.loads((HOOKS / "hooks.json").read_text(encoding="utf-8"))
    ps = [g for g in cfg["hooks"]["PreToolUse"] if g["matcher"] == "PowerShell"][0]["hooks"][0]
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "plug ins" / "the engine"
        shutil.copytree(str(HOOKS), str(root / "hooks"))
        args = [exe] + [a.replace("${CLAUDE_PLUGIN_ROOT}", str(root)) for a in ps["args"]]

        def run(raw):
            p = subprocess.run(args, input=raw, capture_output=True, timeout=120)
            return p.returncode, p.stdout, p.stderr
        wrong = []
        for c in PS_REFUSE:
            code, out, err = run(hook_input(c, tool="PowerShell").encode("utf-8"))
            if code != 2 or b"never touch another program" not in err:
                wrong.append((c, code, err[:120]))
        check("never-touch.ps1 refuses every one (%d), exit 2 with the line, from a folder with a space" % len(PS_REFUSE), not wrong, wrong[:4])
        wrong = []
        for c in PS_ALLOW:
            code, out, err = run(hook_input(c, tool="PowerShell").encode("utf-8"))
            if code != 0 or err.strip():
                wrong.append((c, code, err[:120]))
        check("never-touch.ps1 lets every ordinary one go (%d), silently" % len(PS_ALLOW), not wrong, wrong[:4])
        wrong = []
        for name, raw in ODD[:13]:
            code, out, err = run(raw)
            if code != 0:
                wrong.append((name, code, err[:120]))
        check("never-touch.ps1 on odd input: exit 0", not wrong, wrong[:4])
        code, out, err = run(hook_input("taskkill /IM x.exe", tool="Bash").encode("utf-8"))      # ours (v22 ci)
        check("never-touch.ps1 leaves the Bash tool's command to never-touch.sh: exit 0, silently", code == 0 and not err.strip(), (code, err[:120]))


RULE_BITS = [
    "**Never touch another program.**",
    "Never stop, quit, restart, update or change any program on the photographer's computer",
    "their browser, Lightroom, Photoshop, Camera Raw, CapCut, Canva, the Claude app, anything",
    "Never use `pkill`, `killall`, `taskkill`, or `kill` on a process found by searching for a name",
    "Never move, edit or delete another program's files or settings (no lock files, no profile folders)",
    "To stop something the Assistant started, use the Assistant's own command for it, or the exact process number it started",
    "If something looks stuck or frozen, say so in one plain line and let the photographer quit and reopen it themselves",
]
PROGRAMS = (r"CapCut|Lightroom|Photoshop|Camera Raw|Chrome|Safari|Firefox|Edge|browser|Canva|Claude|Finder|File Explorer|Calendar|"
            r"Photos app|Preview|QuickTime|Dropbox|Backblaze|Instagram")


def section(text, heading):
    m = re.search(r"(?m)^" + re.escape(heading) + r"\s*$", text)
    if not m:
        return ""
    rest = text[m.end():]
    n = re.search(r"(?m)^## ", rest)
    return rest[:n.start()] if n else rest


def run_words(nt):
    core = (SM / "SKILL.md").read_text(encoding="utf-8")
    reel = (REEL / "SKILL.md").read_text(encoding="utf-8")
    rules = section(core, "## The rules that nothing may break")
    reel_rules = section(reel, "## The rules")
    for bit in RULE_BITS:
        check("the core's rules that nothing may break say: %s" % bit[:70], bit in rules)
    check("it is a numbered rule there (rule 6), one line", re.search(r"(?m)^6\. \*\*Never touch another program\.\*\*", rules) is not None)
    miss = [b for b in RULE_BITS if b not in reel_rules]
    check("the reel skill's rules say the same, whole (it can be read without the core)", not miss, miss)
    line = [l for l in rules.splitlines() if "Never touch another program" in l]
    reel_line = [l for l in reel_rules.splitlines() if "Never touch another program" in l]
    check("the two are word for word the same rule", len(line) == 1 and len(reel_line) == 1 and line[0].split(" ", 1)[1] == reel_line[0].split(" ", 1)[1])
    check("the rule is short (130 words at most: the instructions are read on every reply)", line and len(line[0].split()) <= 130, len(line[0].split()) if line else 0)
    check("it says what is still fine: opening a program with the Assistant's own command, and what its scripts make for one",
          line and "Opening a program with the Assistant's own command is fine" in line[0] and "a new CapCut project" in line[0])
    m = re.match(r"---\n(.*?)\n---\n", core, re.S)
    desc = re.search(r"(?m)^description: (.*)$", m.group(1)).group(1) if m else ""
    check("the core's description did not grow (1,022 of 1,024 characters before; no word of this rule in it)",
          0 < len(desc) <= 1022 and "program" not in desc.lower() and "kill" not in desc.lower(), len(desc))
    see = section(core, "## When they want to see something")
    check("the safe way is where a page is shown: ask for the page again, a server that stopped answering is replaced, never stop one by name",
          "blank or stuck" in see and "ask for it again" in see and "replaced by a fresh one" in see and "Never stop one by searching for its name" in see)
    pc = (SM / "parts" / "on-a-pc.md").read_text(encoding="utf-8")
    check("the PC part has the PC's own words for it: no taskkill, no Stop-Process -Name, only Stop-Process -Id <number>",
          "no `taskkill`" in pc and "no `Stop-Process -Name`" in pc and "`Stop-Process -Id <number>`" in pc)
    # no instruction tells the Assistant to stop, quit or restart another program
    files = sorted(p for p in PLUGIN.rglob("*.md") if "__pycache__" not in p.parts)
    check("there are instruction files to read (%d)" % len(files), len(files) > 40, len(files))
    typed = []      # a command line that would do it
    told = []       # a sentence that tells the Assistant to
    never = re.compile(r"\b(never|no|not|don't|without)\b", re.I)
    theirs = re.compile(r"\b(they|them|their|themselves|photographer|ask|asks|asked|tell them|says?)\b", re.I)
    for f in files:
        text = f.read_text(encoding="utf-8")
        rel = f.relative_to(PLUGIN).as_posix()
        for n, l in enumerate(text.splitlines(), 1):
            if re.search(r"\b(pkill|killall|taskkill|tskill)\b|Stop-Process|\bkill\s+(-\S+\s+)*[$`]|\|\s*xargs\s+kill|osascript[^\n]*\bquit\b", l) and not never.search(l):
                typed.append("%s:%d %s" % (rel, n, l[:100]))
            if l.lstrip().startswith(">"):
                continue            # a block of words said to the photographer
            for s in re.split(r"(?<=[.!?])\s+(?=[A-Z*`(\[])", l):
                for m in re.finditer(r"(?i)\b(quit|force[ -]quit|close|shut down|restart|relaunch|kill|stop|end)\b[^.\n]{0,25}?\b(%s)\b" % PROGRAMS, s):
                    before = s[:m.start()]
                    quoted = (before.count('"') % 2 == 1) or (before.count("\u201c") > before.count("\u201d"))
                    if quoted or never.search(s) or theirs.search(s):
                        continue        # words said to the photographer, or a thing never done, or a thing they do
                    told.append("%s:%d %s" % (rel, n, s[max(0, m.start() - 60):m.end() + 40]))
    check("no instruction file has a line that stops a program by name, except to say never", not typed, typed[:5])
    check("no instruction tells the Assistant to quit, close, stop or restart another program (the photographer does that)", not told, told[:5])
    for f in (SM / "scripts", REEL / "scripts"):
        hits = []
        for p in sorted(f.glob("*.py")):
            for n, l in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
                code = l.split("#", 1)[0]
                if re.search(r"""["'](pkill|killall)["']|['"]/IM['"]|osascript[^\n]*\bquit\b""", code):
                    hits.append("%s:%d" % (p.name, n))
        check("the scripts in %s stop nothing by name (no pkill, no killall, no taskkill /IM, no osascript quit)" % f.parent.name, not hits, hits[:5])


def run_tools(nt):
    tool = ROOT / "tools" / "check_plugin.py"
    build = (ROOT / "tools" / "build_zip.sh").read_text(encoding="utf-8")
    here = sorted(p.name for p in HOOKS.iterdir() if p.name != "__pycache__")
    check("build_zip.sh will not hand over a zip without each of the hook's files", all(("hooks/" + n) in build for n in here), here)
    check("build_zip.sh still makes the zip from what is committed, the whole plugin folder (so hooks/ rides along)",
          re.search(r"git archive (--worktree-attributes )?--format=zip", build) is not None and "HEAD:plugins/the-engine" in build)
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "the-engine"
        (copy / ".claude-plugin").mkdir(parents=True)
        shutil.copy(str(PLUGIN / ".claude-plugin" / "plugin.json"), str(copy / ".claude-plugin" / "plugin.json"))
        skill = copy / "skills" / "one"
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text("---\nname: one\ndescription: a stand-in skill for this check\n---\nwords\n", encoding="utf-8")
        shutil.copytree(str(HOOKS), str(copy / "hooks"), ignore=shutil.ignore_patterns("__pycache__"))

        def run():
            p = subprocess.run([sys.executable, str(tool), str(copy)], capture_output=True, text=True, timeout=180)
            return p.returncode, p.stdout
        code, out = run()
        check("check_plugin.py is clean on a plugin with the hooks as they are", code == 0 and "CLEAN" in out, out[-400:])
        (copy / "hooks" / "never-touch.ps1").rename(copy / "hooks" / "gone.ps1")
        code, out = run()
        check("...and stops when hooks.json names a file that is not there", code == 1 and "never-touch.ps1, which is not in the plugin" in out, out[-400:])
        (copy / "hooks" / "gone.ps1").rename(copy / "hooks" / "never-touch.ps1")
        good = (copy / "hooks" / "hooks.json").read_text(encoding="utf-8")
        (copy / "hooks" / "hooks.json").write_text(json.dumps(json.loads(good)["hooks"]), encoding="utf-8")
        code, out = run()
        check("...and when the file is only the events, without the \"hooks\" key around them", code == 1 and 'no top-level "hooks" key' in out, out[-400:])
        (copy / "hooks" / "hooks.json").write_text(good.replace('"continue"', '"block"'), encoding="utf-8")
        code, out = run()
        check("...and when a hook is set to block every command if it cannot start", code == 1 and '"onFailure": "block"' in out, out[-400:])
        (copy / "hooks" / "hooks.json").write_text(good[:-20], encoding="utf-8")
        code, out = run()
        check("...and when hooks.json is not JSON", code == 1 and "hooks/hooks.json is not valid JSON" in out, out[-400:])
        (copy / "hooks" / "hooks.json").write_text(good, encoding="utf-8")
        with open(str(copy / "hooks" / "never-touch.ps1"), "ab") as fh:
            fh.write("# caf\u00e9\n".encode("utf-8"))
        code, out = run()
        check("...and when the PowerShell file has a letter outside plain ASCII", code == 1 and "outside plain ASCII" in out, out[-400:])


PARTS = [("refuse", run_refuse), ("allow", run_allow), ("odd", run_odd), ("launcher", run_launcher), ("json", run_json),
         ("ps1", run_ps1), ("words", run_words), ("tools", run_tools)]


def main():
    args = [a for a in sys.argv[1:] if a != "--chrome"]
    only = None
    if "--only" in args:
        only = set(args[args.index("--only") + 1].split(","))
    try:
        nt = load()
    except Exception as e:      # noqa: BLE001
        check("never_touch.py loads", False, repr(e))
        print("0 of 1 passed. 1 FAILED.")
        return 1
    for name, fn in PARTS:
        if only is None or name in only:
            print("--", name)
            try:
                fn(nt)
            except Exception as e:      # noqa: BLE001  (a part that cannot run is a failure, said plainly)
                check("the %s part ran to its end" % name, False, repr(e))
    total = passed + failed
    print("%d of %d passed.%s%s" % (passed, total, (" %d FAILED." % failed) if failed else "", (" %d skipped." % skipped) if skipped else ""))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
