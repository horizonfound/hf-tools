#!/usr/bin/env python3
"""Check the plugin the way Claude's own uploader does, BEFORE anyone is handed a file.

Why this exists (Nov 5, 2026): Nicole's first upload was refused with
"Skill 'skills/studio-manager': field 'description' in SKILL.md must be at most 1024 characters".
The description was 1,026. Nobody had ever checked. This script checks every rule we know of,
and build_zip.sh will not make the upload file unless it passes.

    python3 tools/check_plugin.py            check plugins/the-engine as it is on disk
    python3 tools/check_plugin.py <folder>   check another copy (an unpacked zip, say)

Exit 0: clean. Exit 1: something to fix (listed as STOP). NOTE lines are worth a look but do not
stop a build.

What is proven and what is caution: the 1,024 limit on a skill's description is PROVEN (it is Claude's
own error text). The other header rules (no angle brackets, no colon-then-space inside the text, name
matches its folder) come from Claude's published rules for skills or from how strict readers of these
headers behave; Claude's uploader did not complain about them on Nov 5, but they cost nothing to keep.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT / "plugins" / "the-engine"

DESC_MAX = 1024          # seen in Claude's own error message, Nov 5
DESC_COMFORT = 950       # leave room: a one-word edit should never tip it over
NAME_OK = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
BIG_FILE = 5 * 1024 * 1024
stops, notes = [], []


def frontmatter(path):
    text = path.read_text(encoding="utf-8")
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    if not m:
        stops.append(f"{rel(path)}: no header block at the top (it must start with a line of ---, then name and description, then ---)")
        return None
    fields = {}
    for n, line in enumerate(m.group(1).split("\n"), 2):
        if not line.strip():
            continue
        if "\t" in line:
            stops.append(f"{rel(path)} line {n}: a tab in the header")
        key, sep, value = line.partition(":")
        if not sep or not re.match(r"^[A-Za-z_-]+$", key):
            stops.append(f"{rel(path)} line {n}: header line is not 'word: text' ({line[:50]!r})")
            continue
        value = value.strip()
        fields[key] = value
        if ": " in value or value.endswith(":"):
            stops.append(f"{rel(path)}: '{key}' has a colon followed by a space inside its text; a strict reader stops there. Reword without the colon.")
        if "<" in value or ">" in value:
            stops.append(f"{rel(path)}: '{key}' has an angle bracket (< or >); Claude's rules forbid them in a header. Write the words out.")
        if " #" in value:
            stops.append(f"{rel(path)}: '{key}' has ' #' in it; everything after it would be dropped as a comment")
        if value[:1] in "\"'[{>|*&!%@`":
            stops.append(f"{rel(path)}: '{key}' starts with {value[:1]!r}, which has a special meaning in a header")
    return fields


def rel(p):
    try:
        return str(Path(p).relative_to(PLUGIN))
    except ValueError:
        return str(p)


def main():
    if not PLUGIN.is_dir():
        print(f"STOP: no plugin folder at {PLUGIN}")
        return 1
    # the manifest
    man = PLUGIN / ".claude-plugin" / "plugin.json"
    if not man.is_file():
        stops.append(".claude-plugin/plugin.json is missing (Claude: 'The archive must contain a .claude-plugin/plugin.json manifest')")
    else:
        try:
            d = json.loads(man.read_text(encoding="utf-8"))
            if not NAME_OK.match(str(d.get("name", ""))):
                stops.append(f"plugin.json: name {d.get('name')!r} must be lowercase words joined by hyphens")
            if not d.get("description"):
                stops.append("plugin.json: no description")
            if "version" in d:
                notes.append(f"plugin.json has a fixed version ({d['version']}). An installed copy only updates when that text changes; it was taken out on Nov 5 on purpose.")
        except ValueError as e:
            stops.append(f"plugin.json is not valid JSON: {e}")
    # skills
    skills = sorted((PLUGIN / "skills").glob("*/SKILL.md")) if (PLUGIN / "skills").is_dir() else []
    if not skills:
        stops.append("no skills found (skills/<name>/SKILL.md)")
    for s in skills:
        f = frontmatter(s)
        if f is None:
            continue
        folder = s.parent.name
        name, desc = f.get("name", ""), f.get("description", "")
        if not name:
            stops.append(f"{rel(s)}: no name")
        elif name != folder:
            stops.append(f"{rel(s)}: name is {name!r} but its folder is {folder!r}; they must match")
        if name and (not NAME_OK.match(name) or len(name) > 64):
            stops.append(f"{rel(s)}: name {name!r} must be lowercase letters, numbers and hyphens, 64 at most")
        if re.search(r"claude|anthropic", name):
            stops.append(f"{rel(s)}: a skill name may not contain 'claude' or 'anthropic'")
        if not desc:
            stops.append(f"{rel(s)}: no description")
        n = max(len(desc), len(desc.encode("utf-8")))
        if n > DESC_MAX:
            stops.append(f"{rel(s)}: description is {n} characters; the limit is {DESC_MAX}. THIS is what refused Nicole's upload on Nov 5.")
        elif n > DESC_COMFORT:
            notes.append(f"{rel(s)}: description is {n} characters, close to the {DESC_MAX} limit")
    # commands
    for c in sorted((PLUGIN / "commands").glob("*.md")) if (PLUGIN / "commands").is_dir() else []:
        f = frontmatter(c)
        if f is not None and not f.get("description"):
            stops.append(f"{rel(c)}: no description")
    # the look-up files (Dec 3): the parts name parts/pages/<page>.md, and the reel skill names its pages.md;
    # each one named must be in the plugin, so the upload file always carries them
    for md in sorted((PLUGIN / "skills").rglob("*.md")) if (PLUGIN / "skills").is_dir() else []:
        text = md.read_text(encoding="utf-8")
        skill_dir = next((q for q in md.parents if (q / "SKILL.md").is_file()), md.parent)
        for page in sorted(set(re.findall(r"parts/pages/([A-Za-z0-9_-]+\.md)", text))):
            if not (PLUGIN / "skills" / "studio-manager" / "parts" / "pages" / page).is_file():
                stops.append(f"{rel(md)}: names parts/pages/{page}, which is not in the plugin")
        if "${CLAUDE_SKILL_DIR}/pages.md" in text and not (skill_dir / "pages.md").is_file():
            stops.append(f"{rel(md)}: names ${{CLAUDE_SKILL_DIR}}/pages.md, which is not in {rel(skill_dir)}")
    # every instruction file named anywhere (Dec 3, the split by moment): parts/<part>.md, parts/on-a-pc/<topic>.md,
    # parts/pages/<page>.md, the reel skill's own files beside its SKILL.md, and shared/<file>.md. A part that was split
    # or renamed must leave no pointer behind, or Claude reads a file that is not there.
    named_in = sorted(p for p in PLUGIN.rglob("*") if p.suffix in (".md", ".py") and p.is_file() and "__pycache__" not in p.parts)
    sm, reel = PLUGIN / "skills" / "studio-manager", PLUGIN / "skills" / "assistant-make-a-reel"
    for src in named_in:
        text = src.read_text(encoding="utf-8")
        skill_dir = next((q for q in src.parents if (q / "SKILL.md").is_file()), None)
        wanted = set()
        for m in re.finditer(r"(?<![A-Za-z0-9_.-])parts/((?:on-a-pc/|pages/)?[A-Za-z0-9_-]+\.md)\b", text):
            wanted.add((f"parts/{m.group(1)}", sm / "parts" / m.group(1)))
        for m in re.finditer(r"(?:\.\./)?assistant-make-a-reel/([A-Za-z0-9_-]+\.md)\b", text):
            wanted.add((f"assistant-make-a-reel/{m.group(1)}", reel / m.group(1)))
        for m in re.finditer(r"\$\{CLAUDE_SKILL_DIR\}/([A-Za-z0-9_-]+\.md)\b", text):
            if skill_dir is not None:
                wanted.add((f"${{CLAUDE_SKILL_DIR}}/{m.group(1)}", skill_dir / m.group(1)))
        for m in re.finditer(r"(?<![A-Za-z0-9_.-])shared/([A-Za-z0-9_-]+\.md)\b", text):
            wanted.add((f"shared/{m.group(1)}", PLUGIN / "shared" / m.group(1)))
        for name, target in sorted(wanted):
            if not target.is_file():
                stops.append(f"{rel(src)}: names {name}, which is not in the plugin")
    # the hooks (Dec 15): hooks/hooks.json is what stops the chat from typing pkill and its like. It must be JSON in the
    # shape Claude Code reads (a top-level "hooks" key holding the event map; a file with only the event map does not
    # load), and every file of the plugin it names must be there, so the upload file always carries them.
    hooks_file = PLUGIN / "hooks" / "hooks.json"
    if (PLUGIN / "hooks").is_dir() and not hooks_file.is_file():
        stops.append("hooks/ has no hooks.json; Claude Code reads the hooks from hooks/hooks.json")
    if hooks_file.is_file():
        try:
            hd = json.loads(hooks_file.read_text(encoding="utf-8"))
            events = hd.get("hooks") if isinstance(hd, dict) else None
            if not isinstance(events, dict) or not events:
                stops.append('hooks/hooks.json: no top-level "hooks" key holding the events; Claude Code does not load the file without it')
                events = {}
            for event, groups in events.items():
                if not isinstance(groups, list):
                    stops.append(f"hooks/hooks.json: {event} must be a list")
                    continue
                for g in groups:
                    handlers = g.get("hooks") if isinstance(g, dict) else None
                    if not isinstance(handlers, list) or not handlers:
                        stops.append(f'hooks/hooks.json: a {event} entry has no "hooks" list')
                        continue
                    for h in handlers:
                        if not isinstance(h, dict) or h.get("type") != "command" or not isinstance(h.get("command"), str) or not h.get("command"):
                            stops.append(f'hooks/hooks.json: a {event} hook is not {{"type": "command", "command": "..."}}')
                            continue
                        if "args" in h and not (isinstance(h["args"], list) and all(isinstance(a, str) for a in h["args"])):
                            stops.append(f'hooks/hooks.json: "args" of a {event} hook must be a list of words')
                        if h.get("onFailure") == "block":
                            stops.append(f'hooks/hooks.json: a {event} hook sets "onFailure": "block"; a hook of ours that cannot start must never stop every command')
                        words = [h["command"]] + [a for a in h.get("args") or [] if isinstance(a, str)]
                        for w in words:
                            for m in re.finditer(r'\$\{CLAUDE_PLUGIN_ROOT\}"?/([A-Za-z0-9_./-]+)', w):
                                if not (PLUGIN / m.group(1)).is_file():
                                    stops.append(f"hooks/hooks.json: names {m.group(1)}, which is not in the plugin")
        except ValueError as e:
            stops.append(f"hooks/hooks.json is not valid JSON: {e}")
        for ps in sorted((PLUGIN / "hooks").glob("*.ps1")):
            if any(b > 126 for b in ps.read_bytes()):
                stops.append(f"{rel(ps)}: a letter outside plain ASCII; the PowerShell every PC has misreads such a file")
    # files
    total = count = 0
    for p in sorted(PLUGIN.rglob("*")):
        if p.is_symlink():
            stops.append(f"{rel(p)}: a symbolic link; an upload cannot carry one")
            continue
        if not p.is_file() or "__pycache__" in p.parts or p.name == ".DS_Store":
            continue
        size = p.stat().st_size
        total += size
        count += 1
        if size > BIG_FILE:
            notes.append(f"{rel(p)}: {size / 1e6:.1f} MB, a large file to carry in a plugin")
        if p.suffix in (".zip", ".pdf", ".mp4", ".mov", ".mp3", ".wav", ".psd"):
            notes.append(f"{rel(p)}: a {p.suffix} file inside the plugin; does it need to ship to every photographer?")
    if (PLUGIN / "bin").exists():
        stops.append("a top-level bin/ folder; Claude rejects it. Scripts belong in a skill's scripts/ folder.")
    # every script must load under the Python a new Mac comes with (3.9), when this Mac has it
    old = Path("/usr/bin/python3")
    scripts = sorted(PLUGIN.rglob("*.py"))
    if old.exists() and scripts:
        code = ("import sys\nbad=[]\nfor f in sys.argv[1:]:\n    try: compile(open(f,encoding='utf-8').read(), f, 'exec')\n"
                "    except SyntaxError as e: bad.append(f'{f}: line {e.lineno}: {e.msg}')\nprint('\\n'.join(bad))")
        try:
            out = subprocess.run([str(old), "-c", code] + [str(s) for s in scripts], capture_output=True, text=True, timeout=120)
            ver = subprocess.run([str(old), "--version"], capture_output=True, text=True, timeout=20).stdout.strip()
            for line in out.stdout.strip().split("\n"):
                if line.strip():
                    stops.append(f"does not load under the Mac's own {ver}: {line.replace(str(PLUGIN) + '/', '')}")
            if out.returncode != 0 and not out.stdout.strip():
                notes.append(f"could not run the old-Python check ({out.stderr.strip()[:120]})")
        except (OSError, subprocess.SubprocessError) as e:
            notes.append(f"could not run the old-Python check ({e})")
    for n in notes:
        print("NOTE:", n)
    for s in stops:
        print("STOP:", s)
    print(f"{len(skills)} skills, {count} files, {total / 1e6:.1f} MB.", "CLEAN: safe to build the upload file." if not stops else f"{len(stops)} thing(s) to fix first.")
    return 1 if stops else 0


if __name__ == "__main__":
    sys.exit(main())
