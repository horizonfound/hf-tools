"""The greeting hook (plugins/the-engine/hooks/hello.sh): a bare greeting gets the one line that tells
Claude to open the Assistant; anything else gets nothing. Dustin's first run, Dec 16: "hi" got plain Claude."""
import json, pathlib, shutil, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
HOOK = ROOT / "plugins/the-engine/hooks/hello.sh"
fails = []

def run(prompt):
    sh = shutil.which("sh")
    if not sh:
        return None
    body = json.dumps({"session_id": "t", "cwd": "/x", "hook_event_name": "UserPromptSubmit", "prompt": prompt})
    r = subprocess.run([sh, str(HOOK)], input=body.encode(), capture_output=True, timeout=20)
    if r.returncode != 0:
        fails.append(f"exit {r.returncode} for {prompt!r}")
    if r.stderr.strip():
        fails.append(f"stderr for {prompt!r}: {r.stderr[:200]!r}")
    return r.stdout.decode("utf-8", "replace")

if not shutil.which("sh"):
    print("SKIP: no sh here"); sys.exit(0)
for p in ["hi", "Hi!", "hello", "Hey there :)", "Good morning.", "morning", "what's up?", "What can you do?", "HI"]:
    out = run(p)
    if "studio-manager" not in out or "parts/hello.md" not in out:
        fails.append(f"no nudge for greeting {p!r}")
for p in ["backup now", "make my posts", "hi, can you make my posts from the beach shoot please",
          "this is not a greeting at all", "", "high", "his reel", "say \"hi\" to Nicole"]:
    if run(p).strip():
        fails.append(f"nudge for non-greeting {p!r}")
for raw in [b"", b"not json", b'{"prompt": 5}', b"x" * 10000]:
    r = subprocess.run([shutil.which("sh"), str(HOOK)], input=raw, capture_output=True, timeout=20)
    if r.returncode != 0 or r.stdout.strip() or r.stderr.strip():
        fails.append(f"odd input {raw[:20]!r} not silent")
hooks = json.loads((ROOT / "plugins/the-engine/hooks/hooks.json").read_text(encoding="utf-8"))
ups = hooks["hooks"].get("UserPromptSubmit") or []
if not any("hello.sh" in h.get("command", "") for e in ups for h in e.get("hooks", [])):
    fails.append("hooks.json does not start hello.sh on UserPromptSubmit")
desc = (ROOT / "plugins/the-engine/skills/studio-manager/SKILL.md").read_text(encoding="utf-8").split("\n")[2]
if "bare hi" not in desc:
    fails.append("the skill's description no longer names a bare hi")
for f in fails:
    print("FAIL:", f)
print("OK" if not fails else f"{len(fails)} failed")
sys.exit(1 if fails else 0)
