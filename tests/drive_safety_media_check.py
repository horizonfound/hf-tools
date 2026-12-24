#!/usr/bin/env python3
"""The media lane of the drive-safety fixes (Dec 23, 2026; docs/drive-safety-fix-plan-2026-12-23.md, "Lane: media"),
batch 1: D14, N35, N36, N37, T14; batch 2: N38, N39, N40, N41, N49; batch 3, the halves of other lanes' fixes: T6, T16, T5, N8, T3, T46; join: the same calls against the other areas' real code
(a real pretend backup, sort, settle and queue; the real kit.py, kit_points.py, sneak_peeks.py, settings). One group per entry, each with the fault it closes and the ordinary day it must
leave alone.

    D14   a reel record that can't be read is never "no reels": put back from the earlier copy, or refused in plain words
    N35   the three small lists of the reel page (song trims, songs off the list, where a photo sits) are never
          rebuilt from nothing, and the copy before is never written over with damaged bytes
    N36   a song's trim is of one song FILE: another song saved under that name is not cut where the old one was
    N37   a recording's sound asked for twice at once is one whole file, never a half file or a twin
    T14   a song or a talking video brought in from another drive is a checked copy that leaves no hidden half file
    N38   a B-roll video that got its name in the Reels folder is told as saved, whatever stopped after
    N39   the sound or the stills left by a listen or a face look that was stopped outright are cleared, never a live one's
    N40   a reel waiting for CapCut's list is never forgotten because the waiting list could not be read
    N41   a CapCut project whose make was cut off after it got its name goes into CapCut's list later, once
    N49   the hello line opens the Assistant only at the start of a conversation
    T6    a backup whose drive comes back under another name is still found in the list of backups (home_base.py)
    T16   settings that can't be read are said as that, never taken for a brand-new photographer (home.py, home_base.py)
    T5    a drive they said is their own is not shown as a memory card that is in (home.py)
    N8    client_note.py asks sneak_peeks.preview_path where a first-look picture is, when that is there
    T3    the new raw kinds: a picture when there is one inside, a blank and never an error when there is not
    T46   reel.py sheet never numbers a shoot's photos again from 1 because the list before can't be read

Everything is pretend: a pretend post kit (tests/fake_kit.py, drawn with the Mac's own sips) copied afresh for each
group, a scratch STUDIO_HOME, self-made tones for songs. No browser, no page server, no port, nothing on the screen,
no drive that is really plugged in. "Another drive" is os.link made to refuse, as a drive with no hard links does.
Every piece of plugin code runs in a small program of its own and answers in JSON.

    python3 tests/drive_safety_media_check.py [--only d14|n35|n36|n37|t14|n38|n39|n40|n41|n49|t6|t16|t5|n8|t3|t46|review|join]

DRIVE_SAFETY_SCRIPTS=<the studio-manager scripts folder of another copy> points the test at that copy (how each
check was seen to fail on the scripts as they were before the change).
"""
import html
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = Path(os.environ.get("DRIVE_SAFETY_SCRIPTS") or ROOT / "plugins" / "the-engine" / "skills" / "studio-manager" / "scripts")
MAC = sys.platform == "darwin"
FAILED, SKIPPED = [], []
KIT_WORDS = "Fake beach"

PRELUDE = f"""
import errno, hashlib, json, math, os, struct, sys, threading, time, wave
from pathlib import Path
from urllib.parse import quote
sys.path.insert(0, {str(SCRIPTS)!r})
sys.dont_write_bytecode = True
KIT = Path(os.environ["T_KIT"]); KD = KIT / ".kit"; WORK = Path(os.environ["T_WORK"])
def out(x):
    print("JSON:" + json.dumps(x, default=str))
def tone(path, hz, secs, rate=22050, amp=0.4):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
        one = b"".join(struct.pack("<h", int(32767 * amp * math.sin(2 * math.pi * hz * i / rate))) for i in range(rate))
        w.writeframes(one * int(secs))
def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def picks_of(p):
    try:
        j = json.loads(Path(p).read_text(encoding="utf-8"))
        return [x["n"] for x in (j.get("saved") or {{}}).get("picks", [])]
    except (OSError, ValueError, AttributeError):
        return None
class Handler:
    '''A stand-in for one request to the page server: no socket, no port.'''
    class server: server_address = ("127.0.0.1", 1)
    def __init__(self):
        import io
        self.headers = {{"Host": "127.0.0.1:1"}}; self.code = None; self.wfile = io.BytesIO(); self.sent = {{}}
    def send_response(self, code, *a): self.code = code
    def send_header(self, k, v): self.sent[k] = v
    def end_headers(self): pass
    def send_error(self, code, *a): self.code = code
    def body(self): return self.wfile.getvalue().decode("utf-8", "replace")
PAGE = "abcdef012345"
def page_save(reel_page, st, picks, base):
    try:
        code, ans = reel_page.save_from_page({{"kit": KIT.name, "stamp": st["stamp"], "base": base, "page": PAGE,
                                              "saved": {{"picks": [{{"n": n, "h": ""}} for n in picks]}}}})
        return [code, ans.get("ok"), ans.get("why"), (ans.get("state") or {{}}).get("put_back")]
    except Exception as e:
        return ["raised", e.__class__.__name__, getattr(e, "damaged", None), None]
"""


if hasattr(sys.stdout, "reconfigure"):      # a PC's own code page has no letter for some names a failure would print
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def check(what, ok, detail=""):
    print(("  ok    " if ok else "  FAIL  ") + what + ("" if ok or not detail else f"\n        {str(detail)[-1500:]}"), flush=True)
    if not ok:
        FAILED.append(what)


def skip(what, why):
    SKIPPED.append(what)
    print(f"  SKIP  {what}   [{why}]", flush=True)


class World:
    """One group's own copy of the pretend kit, and its own STUDIO_HOME."""
    def __init__(self, top, base, name):
        self.work = top / name
        shutil.copytree(base, self.work, symlinks=True)
        for f in list((self.work / "studio").glob("*.json")) + list(self.work.glob("The Assistant/Your Content/*/.kit/*.json")):
            t = f.read_text(encoding="utf-8")
            if str(base) in t:
                f.write_text(t.replace(str(base), str(self.work)), encoding="utf-8")
        self.kit = next(p for p in sorted((self.work / "The Assistant" / "Your Content").iterdir()) if (p / ".kit" / "sheet.json").is_file())
        self.kd = self.kit / ".kit"

    def env(self, more=None):
        e = dict(os.environ)
        for k in ("STUDIO_DRIVES_FOR_TESTS", "STUDIO_FOLDERS_FOR_TESTS", "STUDIO_PICK_FILES_FOR_TESTS", "DRIVE_SAFETY_SCRIPTS"):
            e.pop(k, None)
        e.update({"STUDIO_HOME": str(self.work / "studio"), "STUDIO_NO_WINDOWS_FOR_TESTS": "1", "STUDIO_IDEAS_POPUP_FOR_TESTS": "off",
                  "STUDIO_DRIVES_FOR_TESTS": "[]", "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1",
                  "T_KIT": str(self.kit), "T_WORK": str(self.work)})
        e.update({k: str(v) for k, v in (more or {}).items()})
        return e

    def py(self, code, more=None, timeout=240):
        """Run a few lines against the scripts in a program of their own: (exit code, what it printed, its JSON answer)."""
        r = subprocess.run([sys.executable, "-c", PRELUDE + code], env=self.env(more), capture_output=True, timeout=timeout)
        text = (r.stdout + r.stderr).decode("utf-8", "replace")
        got = None
        for line in text.splitlines():
            if line.startswith("JSON:"):
                try:
                    got = json.loads(line[5:])
                except ValueError:
                    got = None
        return r.returncode, text, got

    def script(self, name, *args, timeout=240):
        r = subprocess.run([sys.executable, str(SCRIPTS / name), *args], env=self.env(), capture_output=True, timeout=timeout)
        return r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace")


def names(folder):
    try:
        return sorted(os.listdir(folder))
    except OSError:
        return []


# ---------------------------------------------------------------- D14

D14_PUT_BACK = """
import reel_page
st = reel_page.state(KIT)
a = [page_save(reel_page, st, [1, 2, 3], 0), page_save(reel_page, st, [3, 2, 1, 5], 1), page_save(reel_page, st, [3, 2, 1, 5, 7], 2)]
ordinary = {"saves": a, "text": (KD / "reel-page.json").read_text(encoding="utf-8"), "prev_picks": picks_of(KD / "reel-page.prev.json"),
            "names": sorted(n for n in os.listdir(KD) if n.startswith("reel-page")), "put_back": reel_page.state(KIT).get("put_back", "absent"),
            "strict_is_load": getattr(reel_page, "load_strict", reel_page.load)(KIT) == reel_page.load(KIT)}
(KD / "reel-page.json").write_bytes(b"")          # what a pulled drive or a power cut can leave: there, nothing in it
st2 = reel_page.state(KIT)
shown = {"picks": [x["n"] for x in (st2["saved"] or {}).get("picks", [])], "rev": st2["rev"], "put_back": st2.get("put_back")}
stale = page_save(reel_page, st, [6], 3)          # a page that was open before: its save is a step behind now
after_stale = picks_of(KD / "reel-page.json")
said_again = reel_page.state(KIT).get("put_back")
fresh = page_save(reel_page, st, [4], st2["rev"])
st3 = reel_page.state(KIT)
out({"ordinary": ordinary, "shown": shown, "stale": stale, "after_stale": after_stale, "said_again": said_again, "fresh": fresh,
     "now": picks_of(KD / "reel-page.json"), "prev": picks_of(KD / "reel-page.prev.json"),
     "prev_bytes": (KD / "reel-page.prev.json").stat().st_size, "put_back_after": st3.get("put_back", "absent"),
     "names": sorted(n for n in os.listdir(KD) if n.startswith("reel-page") and not n.endswith(".lock"))})
"""

D14_NO_PREV = """
import reel_page
st = reel_page.state(KIT)
page_save(reel_page, st, [1, 2, 3], 0)
(KD / "reel-page.prev.json").unlink() if (KD / "reel-page.prev.json").exists() else None
(KD / "reel-page.json").write_bytes(b"{ not a record")
before = sha(KD / "reel-page.json")
res = {"load": reel_page.load(KIT), "readable": reel_page.readable(KIT)}
try:
    reel_page.load_strict(KIT); res["strict"] = "answered"
except Exception as e:
    res["strict"] = [e.__class__.__name__, getattr(e, "damaged", None), getattr(e, "words", None)]
h = Handler(); reel_page.handle_get(h, "/reel-state", "kit=" + quote(KIT.name))
try: res["state_route"] = [h.code, json.loads(h.body())]
except ValueError: res["state_route"] = [h.code, h.body()[:300]]
h = Handler(); reel_page.handle_get(h, "/reel.html", "kit=" + quote(KIT.name) + "&kind=photos")
res["page_route"] = [h.code, h.body()]
res["save"] = page_save(reel_page, st, [5], 1)
res["untouched"] = sha(KD / "reel-page.json") == before
res["names"] = sorted(n for n in os.listdir(KD) if n.startswith("reel-page") and not n.endswith(".lock"))
res["damaged_words"] = reel_page.OUR_WORDS.get("record_damaged"); res["busy_words"] = reel_page.OUR_WORDS.get("record_unreadable")
if os.name != "nt" and os.geteuid() != 0:
    (KD / "reel-page.json").write_text('{"v": 1, "rev": 4}', encoding="utf-8")
    os.chmod(KD / "reel-page.json", 0)
    try:
        reel_page.load_strict(KIT); res["busy"] = "answered"
    except Exception as e:
        res["busy"] = [e.__class__.__name__, getattr(e, "damaged", None), getattr(e, "words", None)]
    os.chmod(KD / "reel-page.json", 0o644)
    (KD / "reel-page.json").write_bytes(b"{ not a record")
out(res)
"""

D14_MISSING = """
import reel_page
st = reel_page.state(KIT)
page_save(reel_page, st, [1, 2, 3], 0); page_save(reel_page, st, [3, 2, 1], 1)
(KD / "reel-page.json").unlink()                  # taken away by hand to start over: the copy before is still beside it
strict = getattr(reel_page, "load_strict", reel_page.load)(KIT)
st2 = reel_page.state(KIT)
out({"strict": strict, "rev": st2["rev"], "picks": (st2["saved"] or {}).get("picks", []), "put_back": st2.get("put_back", "absent"),
     "record_made": (KD / "reel-page.json").exists()})
"""

D14_QUEUE = """
import reel_page, reels, arrange, posting_queue as pq
with arrange.locked(reel_page.lock_path(KIT)):
    rec = reel_page.load(KIT)
    rec.setdefault("made", []).append({"video": "Fake beach B-roll.mp4", "seconds": 4.5, "footage": "broll", "picks": "", "version": reels.FIRST_ID, "when": time.time()})
    reel_page.save(KIT, rec)
got = reel_page.reels_for_kit(KIT)
p = pq.load()
pq.add_for_kit(p, KIT)
def reel_pieces():
    return sorted((x["id"], x["status"], x.get("version")) for x in p["pieces"] if x.get("kind") == "reel")
first = reel_pieces()
(KD / "reel-page.prev.json").unlink() if (KD / "reel-page.prev.json").exists() else None
(KD / "reel-page.json").write_bytes(b"{ not a record")
pq.add_for_kit(p, KIT)
second = reel_pieces()
pages = {}
import home, home_base, wrapped
for name, fn in (("home", lambda: home.page_html()), ("post kits and backups", lambda: home_base.data()), ("recap", lambda: wrapped.data())):
    try:
        fn(); pages[name] = "drawn"
    except Exception as e:
        pages[name] = e.__class__.__name__ + ": " + str(e)[:200]
try:
    import post_kits
    post_kits.data(); pages["post kits"] = "drawn"
except Exception as e:
    pages["post kits"] = e.__class__.__name__ + ": " + str(e)[:200]
out({"reels": [(r["id"], r["made"]) for r in got], "first": first, "second": second, "pages": pages})
"""

D14_IDEAS = """
import reel_page, ideas
st = reel_page.state(KIT)
page_save(reel_page, st, [1, 2, 3], 0); page_save(reel_page, st, [3, 2, 1, 5], 1); page_save(reel_page, st, [3, 2, 1, 5, 7], 2)
(KD / "reel-page.json").write_bytes(b"")
try:
    did = ideas.fill_notes(KIT, "v1", {"why": "Golden light, everyone laughing on the sand", "kind": "photos", "title": "Beach day"})
except Exception as e:
    did = e.__class__.__name__ + ": " + str(e)[:200]
rec = reel_page.load(KIT)
out({"did": did, "picks": picks_of(KD / "reel-page.json"), "note": (rec.get("saved") or {}).get("photo_ask"), "prev": picks_of(KD / "reel-page.prev.json")})
"""


def d14(top, base):
    print("\nD14: a reel record that can't be read is never 'no reels'")
    w = World(top, base, "d14-put-back")
    code, text, got = w.py(D14_PUT_BACK)
    if not got:
        return check("D14: the put-back program ran", False, text)
    o = got["ordinary"]
    check("ordinary day: three saves from the page land (200, 200, 200)", [s[0] for s in o["saves"]] == [200, 200, 200], o["saves"])
    try:
        same_bytes = o["text"] == json.dumps(json.loads(o["text"]), indent=1, ensure_ascii=False)
    except ValueError:
        same_bytes = False
    check("ordinary day: the record is written as it always was (indent 1, whole), the copy before beside it, nothing else",
          same_bytes and o["prev_picks"] == [3, 2, 1, 5] and o["names"] == ["reel-page.json", "reel-page.lock", "reel-page.prev.json"], (o["names"], o["prev_picks"]))
    check("ordinary day: the page's state carries no put-back line, and the strict read answers what load answers",
          o["put_back"] == "absent" and o["strict_is_load"] is True, o)
    check("D14: a record that comes back empty shows the reels from the earlier copy, not an empty page",
          got["shown"]["picks"] == [3, 2, 1, 5], got["shown"])
    check("D14: the page is told, once, in plain words that the last good save was put back",
          isinstance(got["shown"]["put_back"], str) and "put it back" in got["shown"]["put_back"] and "/" not in got["shown"]["put_back"], got["shown"])
    check("D14: a page that was open before is a step behind: its save is refused (409, newer) with the put-back line, and changes nothing",
          got["stale"][0] == 409 and got["stale"][2] == "newer" and isinstance(got["stale"][3], str) and got["after_stale"] == [3, 2, 1, 5], (got["stale"], got["after_stale"]))
    check("D14: a save from the page that has the put-back record lands", got["fresh"][0] == 200 and got["now"] == [4], (got["fresh"], got["now"]))
    check("D14: the copy before is never the damaged bytes: it reads as a record with their reel in it",
          got["prev"] == [3, 2, 1, 5] and got["prev_bytes"] > 2, (got["prev"], got["prev_bytes"]))
    check("D14: the put-back line is said until a save is accepted, then not again", isinstance(got["said_again"], str) and got["put_back_after"] == "absent", (got["said_again"], got["put_back_after"]))

    w = World(top, base, "d14-no-prev")
    code, text, got = w.py(D14_NO_PREV)
    if not got:
        return check("D14: the no-earlier-copy program ran", False, text)
    check("ordinary readers still answer: load() is a new record and readable() is False", got["load"] == {"v": 1} and got["readable"] is False, got)
    check("D14: load_strict raises for a damaged record with no earlier copy (damaged, with its plain line)",
          isinstance(got["strict"], list) and got["strict"][0] == "RecordUnreadable" and got["strict"][1] is True and got["strict"][2] == got["damaged_words"], got["strict"])
    sr = got["state_route"]
    check("D14: the page's state is refused in plain words (409, the line of ours), not drawn as an empty page",
          sr[0] == 409 and isinstance(sr[1], dict) and sr[1].get("ok") is False and sr[1].get("words") == got["damaged_words"], sr)
    check("D14: the reel page itself opens as the plain line, with no file path on it",
          got["damaged_words"] is not None and html.escape(got["damaged_words"]) in got["page_route"][1] and str(w.kit) not in got["page_route"][1]
          and "reel-page.json" not in got["page_route"][1], got["page_route"][1][-600:])
    check("D14: a save is refused and the damaged record is exactly as it was, with nothing new beside it",
          got["save"][0] in ("raised", 409) and got["untouched"] is True and got["names"] == ["reel-page.json"], (got["save"], got["names"]))
    if "busy" in got:
        check("D14: a record that will not open raises too (not damaged: the try-again line)",
              isinstance(got["busy"], list) and got["busy"][0] == "RecordUnreadable" and got["busy"][1] is False and got["busy"][2] == got["busy_words"], got["busy"])
    else:
        skip("D14: a record that will not open", "needs a file mode this computer or this user doesn't have")
    before = (w.kd / "reel-page.json").read_bytes()
    code, text = w.script("reel_page.py", "show", KIT_WORDS)
    check("D14: a chat command stops (exit 2, STOP, the way out named) and changes nothing",
          code == 2 and "STOP:" in text and "set-aside" in text and (w.kd / "reel-page.json").read_bytes() == before, (code, text))
    code, text = w.script("footage.py", "describe", KIT_WORDS, "--file", str(w.work / "no-such-names.json"))
    code2, text2 = w.script("footage.py", "picks", KIT_WORDS)
    check("D14: the footage commands stop on it too (exit 2), and say why", code2 == 2 and "can't be read" in text2 and (w.kd / "reel-page.json").read_bytes() == before, (code2, text2))
    code, text = w.script("reel_page.py", "set-aside", KIT_WORDS)
    aside = [n for n in names(w.kd) if n.startswith("reel-page.damaged-")]
    ok = code == 0 and len(aside) == 1 and (w.kd / aside[0]).read_bytes() == before
    try:
        ok = ok and isinstance(json.loads((w.kd / "reel-page.json").read_text(encoding="utf-8")), dict)
    except (OSError, ValueError):
        ok = False
    check("D14: set-aside (on their yes) keeps the damaged file whole under a name of its own and starts the reel page afresh", ok, (code, text, names(w.kd)))
    code, text = w.script("reel_page.py", "set-aside", KIT_WORDS)
    check("D14: set-aside run twice changes nothing the second time", code == 0 and len([n for n in names(w.kd) if n.startswith("reel-page.damaged-")]) == 1, (code, text, names(w.kd)))
    code, text = w.script("reel_page.py", "show", KIT_WORDS)
    check("D14: the chat commands work again afterwards", code == 0 and "STOP:" not in text, (code, text))

    w = World(top, base, "d14-missing")
    code, text, got = w.py(D14_MISSING)
    check("ordinary day: a record taken away to start over is a new record, even with the copy before beside it (nothing is put back)",
          bool(got) and got["strict"] == {"v": 1} and got["rev"] == 0 and got["picks"] == [] and got["put_back"] == "absent", got or text)

    w = World(top, base, "d14-queue")
    code, text = w.script("reel_page.py", "reels", KIT_WORDS, "--new")
    code, text, got = w.py(D14_QUEUE)
    if not got:
        return check("D14: the queue program ran", False, text)
    first_yellow = any(s == "yellow" for _i, s, _v in got["first"])
    check("ordinary day: a shoot with two reels, the first saved as a video, has that reel in the queue as in progress",
          len(got["reels"]) == 2 and got["reels"][0][1] is True and first_yellow, (got["reels"], got["first"]))
    check("D14: with the reel record unreadable the queue leaves this shoot's reel pieces exactly as they are (never back to not started)",
          first_yellow and got["second"] == got["first"], (got["first"], got["second"]))
    check("ordinary day: the home page, the post kits page and the recap still draw with one shoot's reel record unreadable",
          all(v == "drawn" for v in got["pages"].values()), got["pages"])

    w = World(top, base, "d14-ideas")
    code, text, got = w.py(D14_IDEAS)
    check("D14: an idea's notes written into a reel whose record came back empty go into the earlier copy, never over an empty record",
          bool(got) and got["did"] is True and got["picks"] == [3, 2, 1, 5] and bool(got["note"]) and got["prev"] not in (None, []), got or text)


# ---------------------------------------------------------------- N35

N35 = """
import reel_page
for sid, a, b in (("aaaaaaaaaaaa", 2, 8), ("bbbbbbbbbbbb", 10, 25), ("cccccccccccc", 30, 44)):
    reel_page.save_trim(KIT, sid, a, b)
reel_page.change_song_list(KIT, lambda d: d["off"].update({"aaaaaaaaaaaa": [1000, 1]}))
reel_page.change_song_list(KIT, lambda d: d["off"].update({"bbbbbbbbbbbb": [2000, 2]}))
reel_page.change_song_list(KIT, lambda d: d["names"].update({"cccccccccccc": "First dance"}))
codes = [reel_page.frame_route({"kit": KIT.name, "n": n, "x": 0.2 * n, "y": 0.5, "zoom": 1.5})[0] for n in (1, 2, 3)]
F = ("song-trims.json", "song-list.json", "photo-frames.json")
def text(n):
    try: return (KD / n).read_text(encoding="utf-8")
    except OSError: return None
def loads(n):
    try: return json.loads(text(n))
    except (TypeError, ValueError): return None
ordinary = {"codes": codes, "text": {n: text(n) for n in F}, "prev": {n: loads(n.replace(".json", ".prev.json")) for n in F},
            "names": sorted(n for n in os.listdir(KD) if n.startswith((".song", ".photo-frames")) or "damaged" in n)}
for n in F:
    (KD / n).write_bytes(b"")
reads = {"trims": sorted(reel_page.load_trims(KIT)), "off": sorted(reel_page.load_song_list(KIT).get("off", {})), "frames": sorted(reel_page.load_frames(KIT))}
reel_page.save_trim(KIT, "dddddddddddd", 1, 5)
reel_page.change_song_list(KIT, lambda d: d["names"].update({"dddddddddddd": "New name"}))
code = reel_page.frame_route({"kit": KIT.name, "n": 4, "x": 0.9, "y": 0.5, "zoom": 1.0})[0]
res = {"ordinary": ordinary, "reads": reads, "code": code, "now": {n: loads(n) for n in F}, "prev": {n: loads(n.replace(".json", ".prev.json")) for n in F}}
if os.name != "nt" and os.geteuid() != 0:
    before = sha(KD / "song-trims.json")
    os.chmod(KD / "song-trims.json", 0)
    try:
        reel_page.save_trim(KIT, "eeeeeeeeeeee", 1, 5); res["busy"] = "saved"
    except Exception as e:
        res["busy"] = [e.__class__.__name__, isinstance(e, OSError)]
    h = Handler()
    os.chmod(KD / "song-trims.json", 0o644)
    res["busy_untouched"] = sha(KD / "song-trims.json") == before
out(res)
"""


def n35(top, base):
    print("\nN35: the reel page's three small lists are never rebuilt from nothing")
    w = World(top, base, "n35")
    code, text, got = w.py(N35)
    if not got:
        return check("N35: the program ran", False, text)
    o = got["ordinary"]
    same = all(o["text"][n] is not None and o["text"][n] == json.dumps(json.loads(o["text"][n]), indent=1) for n in o["text"])
    check("ordinary day: each list is saved whole with the same bytes as before (json, indent 1) and no scratch file left",
          same and o["codes"] == [200, 200, 200] and o["names"] == [], (o["codes"], o["names"]))
    check("ordinary day: the list before is kept beside the trims and the song list, as it was",
          sorted(o["prev"]["song-trims.json"] or {}) == ["aaaaaaaaaaaa", "bbbbbbbbbbbb"] and sorted((o["prev"]["song-list.json"] or {}).get("off", {})) == ["aaaaaaaaaaaa", "bbbbbbbbbbbb"], o["prev"])
    r = got["reads"]
    check("N35: a list that comes back empty is read from the copy before it (two trims, two songs off, two photos placed), not as nothing",
          r["trims"] == ["aaaaaaaaaaaa", "bbbbbbbbbbbb"] and r["off"] == ["aaaaaaaaaaaa", "bbbbbbbbbbbb"] and r["frames"] == ["1", "2"], r)
    now, prev = got["now"], got["prev"]
    check("N35: the next trim is added to what was there, not saved over an empty list",
          sorted(now["song-trims.json"] or {}) == ["aaaaaaaaaaaa", "bbbbbbbbbbbb", "dddddddddddd"], now["song-trims.json"])
    check("N35: the next change to the song list keeps the songs that were off the list",
          sorted((now["song-list.json"] or {}).get("off", {})) == ["aaaaaaaaaaaa", "bbbbbbbbbbbb"] and (now["song-list.json"] or {}).get("names", {}).get("dddddddddddd") == "New name", now["song-list.json"])
    check("N35: the next photo moved keeps where the others sit", got["code"] == 200 and sorted(now["photo-frames.json"] or {}) == ["1", "2", "4"], now["photo-frames.json"])
    check("N35: the copy before each list is never written over with the damaged bytes (all three still read)",
          all(isinstance(prev[n], dict) and prev[n] for n in prev), prev)
    if "busy" in got:
        check("N35: a list that will not open stops the change (nothing is saved over it)",
              isinstance(got["busy"], list) and got["busy"][1] is True and got["busy_untouched"] is True, (got["busy"], got.get("busy_untouched")))
    else:
        skip("N35: a list that will not open", "needs a file mode this computer or this user doesn't have")


# ---------------------------------------------------------------- N36

N36 = """
import reel_page
music = KIT / "Music"; music.mkdir(exist_ok=True)
song = music / "First dance.wav"
tone(song, 440, 12)
sid = reel_page.song_id("Music", song.name)
s = reel_page.song_by_id(KIT, sid)
reel_page.save_trim(KIT, sid, 2, 8)
entry = json.loads((KD / "song-trims.json").read_text(encoding="utf-8"))[sid]
cut = reel_page.song_for_reel(KIT, sid, s["path"])
again = reel_page.song_for_reel(KIT, sid, s["path"])
res = {"entry": sorted(entry), "cut": Path(cut).name, "cut_is_song": Path(cut) == song, "cut_sha": sha(cut), "again": Path(again).name,
       "shown": [x.get("trim") for x in reel_page.songs_for_page(KIT)]}
# the same file, only its time changed (copied back from a backup, say): still its trim
t = time.time() + 5; os.utime(song, (t, t))
res["touched"] = [reel_page.song_trim(KIT, sid) is not None, Path(reel_page.song_for_reel(KIT, sid, s["path"])).name]
# an old trim, saved before this, with no facts: applies as before, under the name the cut always had
other = music / "Recessional.wav"; tone(other, 660, 12)
oid = reel_page.song_id("Music", other.name)
d = json.loads((KD / "song-trims.json").read_text(encoding="utf-8")); d[oid] = {"from": 1.0, "to": 6.0, "at": "2026-12-01T10:00:00"}
(KD / "song-trims.json").write_text(json.dumps(d, indent=1), encoding="utf-8")
oldcut = reel_page.song_for_reel(KIT, oid, reel_page.song_by_id(KIT, oid)["path"])
res["old"] = [Path(oldcut).name, oid + "-100-600.m4a"]
# they replace the file with another song of the same name
os.replace(song, WORK / "old First dance.wav")
tone(song, 1320, 14)
s2 = reel_page.song_by_id(KIT, sid)
res["new_shown"] = [x.get("trim") for x in reel_page.songs_for_page(KIT) if x["id"] == sid]
res["new_trim"] = reel_page.song_trim(KIT, sid)
got = reel_page.song_for_reel(KIT, sid, s2["path"])
res["new_file"] = [Path(got).name, Path(got) == song, sha(got) == res["cut_sha"]]
res["cuts"] = sorted(os.listdir(KD / "song-cuts"))
out(res)
"""


def n36(top, base):
    print("\nN36: a trim is of one song file, not of a name")
    if not MAC or not shutil.which("afconvert"):
        return skip("N36: a song's trim", "the cut is made with the Mac's own afconvert here")
    w = World(top, base, "n36")
    code, text, got = w.py(N36)
    if not got:
        return check("N36: the program ran", False, text)
    check("ordinary day: a trimmed song is shown trimmed and its cut is made once and used again",
          got["shown"] and got["shown"][0] is not None and not got["cut_is_song"] and got["cut"] == got["again"], got)
    check("ordinary day: the same song file with only its time changed keeps its trim and its cut", got["touched"] == [True, got["cut"]], got["touched"])
    check("ordinary day: a trim saved before this (no facts) applies as before, its cut under the name it always had", got["old"][0] == got["old"][1], got["old"])
    check("N36: a trim is saved with what tells its song file from another (size, time, a hash of its start)",
          {"size", "time", "head", "from", "to", "at"} <= set(got["entry"]), got["entry"])
    check("N36: another song saved under the same name is shown with no trim", got["new_shown"] == [None] and got["new_trim"] is None, (got["new_shown"], got["new_trim"]))
    check("N36: Listen, the watch step and Make my reel get the new song whole, never the cut made from the old one",
          got["new_file"][1] is True and got["new_file"][2] is False, (got["new_file"], got["cuts"]))


# ---------------------------------------------------------------- N37

N37_MAKE = """
music = KIT / "Music"; music.mkdir(exist_ok=True)
import subprocess
wav = WORK / "long.wav"; tone(wav, 440, int(os.environ.get("T_SECS", "600")), rate=44100)
rec = music / "Screen Recording.mov"
subprocess.run(["afconvert", "-f", "m4af", "-d", "aac", "-b", "32000", str(wav), str(rec)], check=True, capture_output=True)
wav.unlink()
"""

N37_THREADS = N37_MAKE + """
import reel_page
snd = reel_page._reel_module("sound")
s = reel_page.song_by_id(KIT, reel_page.song_id("Music", rec.name))
names = {}
both = threading.Barrier(2)             # both requests alive at the same moment, as two requests at once are
def name(tag):
    both.wait(10)
    names[tag] = Path(snd._scratch(music / "x sound.m4a")).name
    both.wait(10)
ts = [threading.Thread(target=name, args=(i,)) for i in (1, 2)]
[t.start() for t in ts]; [t.join() for t in ts]
res = {}
def ask(tag, delay):
    time.sleep(delay)
    got, why = reel_page.sound_for(KIT, s)
    if got is None:
        res[tag] = [None, why]
        return
    try: dur = round(snd.duration(got), 1)
    except Exception as e: dur = "unreadable"
    res[tag] = [Path(got).name, dur]
a = threading.Thread(target=ask, args=("first", 0.0)); b = threading.Thread(target=ask, args=("second", 0.4))
a.start(); b.start(); a.join(); b.join()
third, _why = reel_page.sound_for(KIT, s)
out({"scratch": names, "res": res, "music": sorted(os.listdir(music)), "third": Path(third).name if third else None,
     "whole": round(snd.duration(rec), 1)})
"""

N37_ONE = """
import reel_page
s = reel_page.song_by_id(KIT, sys.argv[1])
got, why = reel_page.sound_for(KIT, s)
out({"got": Path(got).name if got else None, "why": why})
"""

N37_AFTER = """
import reel_page
snd = reel_page._reel_module("sound")
music = KIT / "Music"
s = reel_page.song_by_id(KIT, reel_page.song_id("Music", "Screen Recording.mov"))
later, _why = reel_page.sound_for(KIT, s)
out({"music": sorted(os.listdir(music)), "later": Path(later).name if later else None, "dur": round(snd.duration(later), 1) if later else None,
     "songs": [x["name"] for x in reel_page.songs_for_page(KIT)]})
"""


def n37(top, base):
    print("\nN37: a recording's sound asked for twice at once is one whole file")
    if not MAC or not shutil.which("afconvert"):
        return skip("N37: a recording's sound", "the pretend recording is made with the Mac's own afconvert")
    w = World(top, base, "n37-threads")
    code, text, got = w.py(N37_THREADS, timeout=400)
    if not got:
        return check("N37: the two-requests program ran", False, text)
    check("N37: each request writes its sound under a scratch name of its own (two threads of one page server never share one)",
          len(set(got["scratch"].values())) == 2, got["scratch"])
    r = got["res"]
    check("N37: two requests at once are both handed the same sound, whole (its full length), never a half file or 'I couldn't'",
          r["first"][0] == "Screen Recording sound.m4a" and r["second"][0] == r["first"][0] and r["first"][1] == r["second"][1]
          and isinstance(r["first"][1], float) and abs(r["first"][1] - got["whole"]) < 1.0, r)
    check("ordinary day: the sound has the name it always had, there is one of it, and nothing hidden is left in the Music folder",
          got["music"] == ["Screen Recording sound.m4a", "Screen Recording.mov"] and got["third"] == "Screen Recording sound.m4a", got["music"])

    w = World(top, base, "n37-two-programs")
    code, text, _ = w.py(N37_MAKE + "\nimport reel_page\nout(reel_page.song_id('Music', rec.name))\n", timeout=400)
    sid = _
    if not sid:
        return check("N37: the two-programs recording was made", False, text)
    ps = [subprocess.Popen([sys.executable, "-c", PRELUDE + N37_ONE, sid], env=w.env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT) for _i in (1, 2)]
    outs = [p.communicate(timeout=400)[0].decode("utf-8", "replace") for p in ps]
    handed = []
    for t in outs:
        for line in t.splitlines():
            if line.startswith("JSON:"):
                handed.append(json.loads(line[5:])["got"])
    code, text, got = w.py(N37_AFTER)
    check("N37: two programs at once (the page and a Make my reel job) are handed the same sound, and no twin 'sound 2' is made",
          handed == ["Screen Recording sound.m4a"] * 2 and bool(got) and got["music"] == ["Screen Recording sound.m4a", "Screen Recording.mov"], (handed, got or text, outs))
    check("ordinary day: asked again later, the sound made before is the one used", bool(got) and got["later"] == "Screen Recording sound.m4a" and isinstance(got["dur"], float), got or text)


# ---------------------------------------------------------------- T14

T14 = """
import shutil, reel_page, talking_page, posts, talking_rec as TR
talk = KIT / "Talking"; talk.mkdir(exist_ok=True)
down = WORK / "Downloads"; down.mkdir()
def choose(f):
    os.environ["STUDIO_PICK_FILES_FOR_TESTS"] = json.dumps([str(f)])
    try:
        code, ans = talking_page.choose_video({"kit": KIT.name})
    except Exception as e:
        return ["raised", False, None, e.__class__.__name__]
    return [code, ans.get("ok"), ans.get("name"), ans.get("words")]
def listing(d):
    return sorted(os.listdir(d))
res = {}
# 1. the same drive: the same file under a second name (a link), as before
a = down / "IMG_0001.MOV"; a.write_bytes(os.urandom(200_000))
res["link"] = choose(a) + [os.path.samefile(a, talk / "IMG_0001.MOV"), listing(talk)]
res["again"] = choose(a) + [listing(talk)]
# from here on "another drive": no hard link can be made (what exFAT, or a second drive, answers)
real_link = os.link
def no_link(src, dst, *x, **k):
    raise OSError(errno.EXDEV, "Cross-device link")
os.link = no_link
# 2. a clean copy across drives
b = down / "IMG_0002.MOV"; b.write_bytes(os.urandom(300_000))
res["copy"] = choose(b) + [(talk / "IMG_0002.MOV").is_file() and sha(talk / "IMG_0002.MOV") == sha(b), listing(talk)]
# a taken name gets its number, decided before the copy
c2 = down / "more"; c2.mkdir(); b2 = c2 / "IMG_0002.MOV"; b2.write_bytes(os.urandom(120_000))
res["taken"] = choose(b2) + [(talk / "IMG_0002 (2).MOV").is_file() and sha(talk / "IMG_0002 (2).MOV") == sha(b2)]
# 3. the copy comes out wrong at the right length (the drive stores other bytes): a stand-in for both ways of copying
c = down / "IMG_0003.MOV"; c.write_bytes(os.urandom(300_000))
import this_computer
real_stat = this_computer.copy_times             # what the copy calls once the bytes are written (T2: times only, no lock)
def bad_stat(src, dst, *x, **k):
    real_stat(src, dst, *x, **k)
    with open(dst, "r+b") as f:
        f.seek(100_000); f.write(b"\\0" * 4096)
this_computer.copy_times = bad_stat
res["wrong"] = choose(c) + [(talk / "IMG_0003.MOV").exists(), listing(talk), listing(KD / "copies-set-aside") if (KD / "copies-set-aside").is_dir() else []]
this_computer.copy_times = real_stat
# 4. the copy can't be finished (a full drive): nothing hidden is left behind
d = down / "IMG_0004.MOV"; d.write_bytes(os.urandom(300_000))
def full_stat(src, dst, *x, **k):
    raise OSError(errno.ENOSPC, "No space left on device")
this_computer.copy_times = full_stat
res["full"] = choose(d) + [listing(talk), sorted(n for n in listing(KD) if n == "bring-in")]
this_computer.copy_times = real_stat
# 5. half-copies an older version left: only one more than a day old, with one name, is taken away, and only when a copy is made
old = talk / ".Old take.MOV.part"; old.write_bytes(b"x" * 5000); t = time.time() - 3 * 86400; os.utime(old, (t, t))
(KD / "bring-in").mkdir(exist_ok=True)
(KD / "bring-in" / ("ab" * 12 + ".part")).write_bytes(b"x" * 5000)      # what a stopped copy of today's leaves
(KD / "bring-in" / "something else.txt").write_bytes(b"theirs")
new = talk / ".Fresh take.MOV.part"; new.write_bytes(b"x" * 5000)
twin = talk / ".Twin.MOV.part"; twin.write_bytes(b"x" * 5000); real_link(twin, WORK / "twin-second-name"); os.utime(twin, (t, t))
theirs = talk / ".notes.part"; theirs.write_bytes(b"theirs"); os.utime(theirs, (t, t))
e = down / "IMG_0005.MOV"; e.write_bytes(os.urandom(50_000))
res["clear"] = choose(e) + [listing(talk), listing(KD / "bring-in")]
# 5b. a locked original (the camera's Protect mark, Finder's Locked): whatever the answer, no locked half-file stays
import stat, this_computer
lk = down / "IMG_0009.MOV"; lk.write_bytes(os.urandom(40_000)); os.chflags(lk, stat.UF_IMMUTABLE)
res["locked"] = choose(lk) + [listing(talk), this_computer.locked_mark(lk), sha(lk)]
os.chflags(lk, 0)
for n in listing(talk):
    this_computer.clear_lock_mark(talk / n)      # so the scratch folder can be cleared
# 6. another copy into this post is still running: told to wait, nothing touched
f = down / "IMG_0006.MOV"; f.write_bytes(os.urandom(50_000))
if hasattr(reel_page, "_bring_hold"):
    held = reel_page._bring_hold(KIT)
    res["busy"] = choose(f) + [(talk / "IMG_0006.MOV").exists()]
    reel_page._bring_release(held)
    res["after_busy"] = choose(f)
res["listed"] = sorted(TR._plain_videos(KIT, "Talking"))
os.link = real_link
out(res)
"""

T14_SONG = """
import shutil, reel_page, posts
content = KIT.parent
def other_kit(name, song, hz):
    k = content / name
    (k / ".kit").mkdir(parents=True); (k / "Music").mkdir()
    rec = json.loads((KD / "kit.json").read_text(encoding="utf-8")); rec["name"] = name; rec["folder"] = name
    (k / ".kit" / "kit.json").write_text(json.dumps(rec), encoding="utf-8")
    tone(k / "Music" / song, hz, 3)
    return k
a = other_kit("2026-11-02 Other shoot", "Golden hour.wav", 440)
b = other_kit("2026-11-03 Third shoot", "Slow morning.wav", 550)
c = other_kit("2026-11-04 Fourth shoot", "Blue hour.wav", 660)
by = {o["name"]: o for o in reel_page.other_songs(KIT)}
res = {"offered": sorted(by)}
code, ans = reel_page.bring_song({"kit": KIT.name, "song": by["Golden hour"]["id"]})
res["link"] = [code, ans.get("words"), os.path.samefile(KIT / "Music" / "Golden hour.wav", a / "Music" / "Golden hour.wav")]
real_link = os.link
def no_link(src, dst, *x, **k):
    raise OSError(errno.ENOTSUP, "Operation not supported")
os.link = no_link
code, ans = reel_page.bring_song({"kit": KIT.name, "song": by["Slow morning"]["id"]})
mine = KIT / "Music" / "Slow morning.wav"
res["copy"] = [code, ans.get("words"), mine.is_file() and sha(mine) == sha(b / "Music" / "Slow morning.wav"),
               mine.is_file() and not os.path.samefile(mine, b / "Music" / "Slow morning.wav"),
               mine.is_file() and int(mine.stat().st_mtime) == int((b / "Music" / "Slow morning.wav").stat().st_mtime)]
import this_computer
real_stat = this_computer.copy_times
def bad_stat(src, dst, *x, **k):
    real_stat(src, dst, *x, **k)
    with open(dst, "r+b") as f:
        f.seek(5000); f.write(b"\\0" * 512)
this_computer.copy_times = bad_stat
code, ans = reel_page.bring_song({"kit": KIT.name, "song": by["Blue hour"]["id"]})
this_computer.copy_times = real_stat
os.link = real_link
res["wrong"] = [code, ans.get("ok"), ans.get("words"), (KIT / "Music" / "Blue hour.wav").exists()]
res["music"] = sorted(os.listdir(KIT / "Music"))
res["theirs"] = [sorted(os.listdir(x / "Music")) for x in (a, b, c)]
out(res)
"""


def t14(top, base):
    print("\nT14: a song or a talking video from another drive is a checked copy that leaves nothing hidden behind")
    w = World(top, base, "t14-video")
    code, text, got = w.py(T14)
    if not got:
        return check("T14: the Choose video program ran", False, text)
    check("ordinary day: a video on the same drive comes in as the same file under a second name (no copy), under its own name",
          got["link"][:3] == [200, True, "IMG_0001.MOV"] and got["link"][4] is True and got["link"][5] == ["IMG_0001.MOV"], got["link"])
    check("T14: the same video chosen again is recognised and used again, no second one (before: that press raised and the page said it didn't work)",
          got["again"][:3] == [200, True, "IMG_0001.MOV"] and got["again"][4] == ["IMG_0001.MOV"], got["again"])
    check("ordinary day: a video from another drive is copied in under its own name, the same bytes, nothing hidden beside it",
          got["copy"][:3] == [200, True, "IMG_0002.MOV"] and got["copy"][4] is True and got["copy"][5] == ["IMG_0001.MOV", "IMG_0002.MOV"], got["copy"])
    check("ordinary day: a taken name gets its number, as before", got["taken"][:3] == [200, True, "IMG_0002 (2).MOV"] and got["taken"][4] is True, got["taken"])
    wr = got["wrong"]
    check("T14: a copy that came out wrong at the right length is refused, never left under the video's name",
          wr[1] is False and wr[4] is False and not any(n.startswith("IMG_0003") or "IMG_0003" in n for n in wr[5]), wr)
    check("T14: that bad copy is kept (never deleted) in the post's hidden set-aside folder, where no page takes it for the video",
          len(wr[6]) == 1 and wr[6][0].startswith("IMG_0003.MOV"), wr[6])
    fu = got["full"]
    check("T14: a copy that can't be finished (a full drive) says so and leaves no hidden half-file behind",
          fu[1] is False and isinstance(fu[3], str) and not any("IMG_0004" in n for n in fu[4]) and fu[5] == [], fu)
    cl = got["clear"]
    check("T14: a half-copy an older version left more than a day ago is taken away the next time a video is copied there",
          cl[1] is True and ".Old take.MOV.part" not in cl[4], cl)
    check("T14: so is what a stopped copy left in the post's own hidden folder, and nothing there that isn't ours",
          cl[5] == ["something else.txt"], cl[5])
    check("T14: one written in the last day, one with a second name, and a file that isn't ours are all left alone",
          {".Fresh take.MOV.part", ".Twin.MOV.part", ".notes.part"} <= set(cl[4]), cl[4])
    lo = got["locked"]
    check("T14: a locked video from another drive leaves no half-file that can't be taken away, and the original keeps its lock",
          not any(n.endswith((".part", ".studio-partial")) and "IMG_0009" in n for n in lo[4]) and lo[5] is True
          and (lo[1] is False or "IMG_0009.MOV" in lo[4]), lo)
    if "busy" in got:
        check("T14: while another copy into this post is still running, Choose video says to wait and touches nothing",
              got["busy"][1] is False and isinstance(got["busy"][3], str) and "still being copied" in got["busy"][3] and got["busy"][4] is False, got["busy"])
        check("T14: and works again once that copy is done", got["after_busy"][:3] == [200, True, "IMG_0006.MOV"], got["after_busy"])
    else:
        check("T14: one copy at a time into a post", False, "no bring-in turn in this copy of the scripts")
    check("T14: the Talking folder lists only whole, checked videos", "img_0003.mov" not in got["listed"] and "img_0004.mov" not in got["listed"] and "img_0002.mov" in got["listed"], got["listed"])

    w = World(top, base, "t14-song")
    code, text, got = w.py(T14_SONG)
    if not got:
        return check("T14: the song program ran", False, text)
    check("ordinary day: a song from another reel on the same drive is the same file, and the page says nothing was copied",
          got["link"][0] == 200 and got["link"][2] is True and "nothing was copied" in (got["link"][1] or ""), got["link"])
    check("T14: a song from a reel on another drive is a checked copy (same bytes, its own file, the original's time kept)",
          got["copy"][0] == 200 and got["copy"][2:] == [True, True, True], got["copy"])
    check("T14: and the page says it was copied (never 'nothing was copied' when something was)",
          "copied it" in (got["copy"][1] or "") and "nothing was copied" not in (got["copy"][1] or ""), got["copy"][1])
    check("T14: a song copy that came out wrong at the right length is refused, with nothing under its name",
          got["wrong"][1] is not True and got["wrong"][3] is False and not any("Blue hour" in n for n in got["music"]), (got["wrong"], got["music"]))
    check("ordinary day: the other reels' own songs are exactly where they were",
          got["theirs"] == [["Golden hour.wav"], ["Slow morning.wav"], ["Blue hour.wav"]], got["theirs"])


# ---------------------------------------------------------------- N38: Save my video, stopped right after the name

N38 = r"""
import shutil, subprocess
import reel_page, arrange, this_computer
MODE = os.environ.get("T_MODE")
def queue():
    st = reel_page.state(KIT)
    code, ans = reel_page.save_video_from_page({"kit": KIT.name, "stamp": st["stamp"], "song": None, "clips": ["u1-111111", "u2-222222"]})
    return code, ans, (reel_page.read_job(KIT) or {}).get("id")
this_computer.popen_detached = lambda *a, **k: None        # the page's route queues the job; this test runs it
def child(mode, jid):
    r = subprocess.run([sys.executable, os.environ["T_CHILD"], mode, str(KIT), jid], capture_output=True, text=True, timeout=300)
    return r.returncode
def look():
    j = reel_page.job_for_page(KIT) or {}
    rec = reel_page.load(KIT)
    return {"state": j.get("state"), "video": j.get("video"), "seconds": j.get("seconds"), "problem": j.get("problem"),
            "reels": sorted(os.listdir(KIT / "Reels")), "made": [m.get("video") for m in rec.get("made") or []],
            "keys": [list(m) for m in rec.get("made") or []], "job": sorted(reel_page.read_job(KIT) or {})}
def reset():
    shutil.rmtree(KIT / "Reels", ignore_errors=True)
    with arrange.locked(reel_page.lock_path(KIT)):
        rec = reel_page.load(KIT); rec.pop("made", None); reel_page.save(KIT, rec)
st = reel_page.state(KIT)
reel_page.save_from_page({"kit": KIT.name, "stamp": st["stamp"], "base": st["rev"], "page": PAGE, "saved": {"kind": "broll"}})
with arrange.locked(reel_page.lock_path(KIT)):
    rec = reel_page.load(KIT)
    rec["moments"] = [{"id": "u1-111111", "video": "Footage/clip.mov", "start": 0.5, "end": 3.0, "label": "One", "photo": None, "keep": True, "by": "you", "named": True},
                      {"id": "u2-222222", "video": "Footage/clip.mov", "start": 3.0, "end": 5.5, "label": "Two", "photo": None, "keep": True, "by": "you", "named": True}]
    reel_page.save(KIT, rec)
got = {}
# the ordinary day, twice: a second press after a save that ended by itself makes another one, as always
got["codes"] = [child("job", queue()[2])]; got["plain"] = look()
c2 = queue(); got["again_said"] = c2[1].get("already"); child("job", c2[2]); got["plain2"] = look()
# stopped the instant the video had its name
reset(); got["killed"] = child("killed", queue()[2]); got["cut"] = look(); got["cut_twice"] = look()
n = queue(); got["press"] = [n[0], n[1].get("already"), (n[1].get("job") or {}).get("state"), look()["reels"]]
with arrange.locked(reel_page.lock_path(KIT)):             # a clip trimmed since: another video, so it is made
    rec = reel_page.load(KIT); rec["moments"][0]["end"] = 2.5; reel_page.save(KIT, rec)
n = queue(); got["other"] = [n[0], n[1].get("already"), (n[1].get("job") or {}).get("state")]
# the record would not save just after: saved all the same, and noted at the next look
reset(); got["nosave"] = child("nosave", queue()[2])
got["nosave_job"] = (reel_page.read_job(KIT) or {}).get("state"); got["noted"] = look()
# something else under that name: never told as saved, never told as nothing
reset(); child("killed", queue()[2]); v = KIT / "Reels" / os.listdir(KIT / "Reels")[0]; v.write_bytes(b"something else"); got["not_ours"] = look()
# they renamed the finished video before the page looked again
reset(); child("killed", queue()[2]); v = KIT / "Reels" / os.listdir(KIT / "Reels")[0]; v.rename(v.with_name("Our film.mp4")); got["renamed"] = look()
# stopped before the name was given: nothing is there, and the page says so
reset(); child("before", queue()[2]); got["before"] = look()
out(got)
"""

N38_CHILD = r"""
import os, sys
sys.path.insert(0, %r)
from pathlib import Path
import reel_page
mode, kit, jid = sys.argv[1], Path(sys.argv[2]), sys.argv[3]
v = reel_page._video(); real = v.render_broll
def stopped(*a, **k):
    if mode == "before":
        os._exit(137)
    real(*a, **k); os._exit(137)
if mode in ("killed", "before"):
    v.render_broll = stopped
if mode == "nosave":
    def no(*a, **k):
        raise OSError(28, "No space left on device")
    reel_page.save = no
sys.exit(reel_page.cmd_job(kit, jid))
"""


def n38(top, base):
    print("N38: Save my video, stopped after the video has its name")
    w = World(top, base, "n38")
    sys.path.insert(0, str(ROOT / "tests"))
    import reel_footage_check as rfc
    clips = rfc.make_clips(w.work / "clips")
    (w.kit / "Footage").mkdir()
    shutil.copy(clips["clip.mov"], w.kit / "Footage" / "clip.mov")
    kid = w.work / "job.py"
    kid.write_text(N38_CHILD % str(SCRIPTS), encoding="utf-8")
    code, text, got = w.py(N38, {"T_CHILD": kid}, timeout=900)
    if not got:
        return check("N38: the program ran", False, text)
    one, two = got["plain"], got["plain2"]
    check("ordinary day: a save ends as saved, noted once", got["codes"] == [0] and one["state"] == "done" and len(one["reels"]) == 1 and one["made"] == one["reels"], one)
    check("ordinary day: the made entry and the job's record hold what they always held",
          one["keys"] == [["video", "picks", "vibe", "footage", "clips", "song", "song_id", "when", "variation", "song_start", "seconds"]]
          and not {"placing", "late", "cut"} & set(one["job"]), (one["keys"], one["job"]))
    check("ordinary day: pressing again after a save that ended by itself makes another video, as before",
          got["again_said"] is None and len(two["reels"]) == 2 and len(two["made"]) == 2, (got["again_said"], two))
    cut = got["cut"]
    check("N38: a job stopped just after the video got its name is told as saved, with its name and length",
          got["killed"] == 137 and cut["state"] == "done" and [cut["video"]] == cut["reels"] and (cut["seconds"] or 0) > 1 and not cut["problem"], cut)
    check("N38: and the made entry is written, once however often it is looked at",
          cut["made"] == cut["reels"] and got["cut_twice"]["made"] == cut["reels"], (cut["made"], got["cut_twice"]["made"]))
    check("N38: pressing Save my video again for the same cut says it is already saved and makes nothing",
          got["press"][0] == 200 and "already saved" in (got["press"][1] or "") and got["press"][2] == "done" and got["press"][3] == cut["reels"], got["press"])
    check("N38: a press for another cut (a clip trimmed since) is a new job, as always", got["other"][:2] == [200, None] and got["other"][2] == "queued", got["other"])
    check("N38: a record that would not save just after the name does not make a saved video 'went wrong'", got["nosave"] == 0 and got["nosave_job"] == "done", (got["nosave"], got["nosave_job"]))
    check("N38: and the video is noted at the next look", got["noted"]["made"] == got["noted"]["reels"] and got["noted"]["state"] == "done", got["noted"])
    no = got["not_ours"]
    check("N38: another file under that name is never told as saved, and never as 'Nothing was saved'",
          no["state"] == "problem" and "can't tell" in (no["problem"] or "") and "Nothing was saved" not in (no["problem"] or "") and no["made"] == [], no)
    rn = got["renamed"]
    check("N38: a finished video they renamed before the page looked is never told as 'Nothing was saved'",
          rn["state"] == "problem" and "can't tell" in (rn["problem"] or "") and rn["reels"] == ["Our film.mp4"], rn)
    check("N38: stopped before the name was given: nothing is in the folder, and the page says nothing was saved, as before",
          got["before"]["state"] == "problem" and "Nothing was saved" in (got["before"]["problem"] or "") and got["before"]["reels"] == [], got["before"])


# ---------------------------------------------------------------- N39: scratch left by a listen or a face look

N39 = r"""
import subprocess
import talking_rec as TR
W = TR.WORK; W.mkdir(parents=True)
week, ten = time.time() - 7 * 86400, time.time() - 600
def folder(n, when, f="sound.wav"):
    d = W / n; d.mkdir(); (d / f).write_bytes(b"x" * 1000); os.utime(d, (when, when)); return d
for n in ("0123456789ab", "listen-1a2b3c4d", "face-5e6f7a8b"):
    folder(n, week)
folder("listen-00000001", ten)                       # no lock in it and ten minutes old: an earlier version may be at work
folder("listen-notours", week); folder("my notes", week)
away = WORK / "away"; away.mkdir(); (away / "sound.wav").write_bytes(b"y")
os.symlink(away, W / "listen-0000000f")
live = subprocess.Popen([sys.executable, "-c", os.environ["T_LIVE"]], stdout=subprocess.PIPE, text=True)
live.stdout.readline()
os.utime(W / "listen-aaaaaaaa", (week, week))
got = {"first": TR.clear_stale_work(), "left": sorted(os.listdir(W)), "away": (away / "sound.wav").exists()}
live.kill(); live.wait()                             # our own child, by its own number: a hard stop
os.utime(W / "listen-aaaaaaaa", (ten, ten))
# the face look itself: it clears what the stopped one left as it starts, holds its own, and leaves nothing
import shutil
(KIT / "Talking").mkdir(exist_ok=True); shutil.copy(os.environ["T_CLIP"], KIT / "Talking" / "talk.mov")
seen = {}
class V:
    def __getattr__(self, n): return getattr(real, n)
    def stills(self, path, at, work, **k):
        os.utime(work, (week, week))
        seen["mine"] = work.name; seen["others"] = sorted(n for n in os.listdir(W) if n.startswith(("listen-a", "face-")) and n != work.name)
        seen["cleared_mine"] = work.name in TR.clear_stale_work()
        return {"ok": True, "folder": str(work), "stills": []}
real = TR._vm(); TR._vm = lambda: V()
TR.look_for_face(KIT, name="talk.mov")
got["seen"] = seen; got["end"] = sorted(os.listdir(W))
# and the listen
TR._vm = lambda: real
class Snd:
    def speech_wav(self, path, to):
        d = Path(to).parent; os.utime(d, (week, week)); seen["listen"] = [d.name, d.is_dir(), d.name in TR.clear_stale_work(), sorted(n for n in os.listdir(W) if n == "face-bbbbbbbb")]
        return None, "test"
folder("face-bbbbbbbb", week)
TR._sound = lambda: Snd()
key = TR._key_of(TR.talk_by_name(KIT, "talk.mov")["path"])
TR.load = lambda kit, reel=None: {"video": "talk.mov", "video_key": key, "words": []}
class Eng:
    def _words(self, rec): return [1]
    def reel_seconds(self, p): return 1.0
    def pieces(self, rec): return []
    def is_tight(self, rec): return False
TR._engine = lambda: Eng()
TR.video_state = lambda kit, rec: "here"
try:
    TR.cmd_listen(KIT)
except BaseException as e:
    seen["listen_end"] = e.__class__.__name__
got["listen_end"] = sorted(os.listdir(W))
out(got)
"""

N39_LIVE = """
import sys, time
sys.path.insert(0, %r)
import talking_rec as TR
d = TR.WORK / "listen-aaaaaaaa"
if hasattr(TR, "_hold_work"):
    held = TR._hold_work(d, time.time() + 3600)
else:
    d.mkdir()
(d / "sound.wav").write_bytes(b"z" * 1000)
print("up", flush=True)
time.sleep(120)
"""


def n39(top, base):
    print("N39: scratch of a listen or a face look that was stopped outright")
    w = World(top, base, "n39")
    sys.path.insert(0, str(ROOT / "tests"))
    import reel_footage_check as rfc
    clips = rfc.make_clips(w.work / "clips")
    code, text, got = w.py(N39, {"T_LIVE": N39_LIVE % str(SCRIPTS), "T_CLIP": clips["clip.mov"]})
    if not got:
        return check("N39: the program ran", False, text)
    check("ordinary day: a dead talking job's scratch is cleared, as before", "0123456789ab" in got["first"], got["first"])
    check("N39: a week-old listen's sound and a face look's stills are cleared", {"listen-1a2b3c4d", "face-5e6f7a8b"} <= set(got["first"]), got["first"])
    check("N39: one that is still running keeps its folder, however old it looks", "listen-aaaaaaaa" in got["left"], got["left"])
    check("N39: a young one with no lock (an earlier version at work), a name that isn't ours and a link are left alone",
          {"listen-00000001", "listen-notours", "my notes", "listen-0000000f"} <= set(got["left"]) and got["away"], got["left"])
    s = got["seen"]
    check("N39: a face look clears, as it starts, what a stopped listen left", s.get("others") == [], s)
    check("N39: and its own folder is held while it works, and gone when it ends", s.get("cleared_mine") is False and s.get("mine") not in got["end"], (s, got["end"]))
    li = s.get("listen") or []
    check("N39: a listen clears a stopped face look's stills as it starts, holds its own folder, and leaves nothing",
          li[1:] == [True, False, []] and li[0] not in got["listen_end"], (li, got["listen_end"]))


# ---------------------------------------------------------------- N40, N41: CapCut's waiting list, and a make cut off

CAP = r"""
import shutil, signal, subprocess
sys.path.insert(0, str(Path(sys.path[0]).parent.parent / "assistant-make-a-reel" / "scripts"))
import capcut
HOME = Path(os.environ["STUDIO_HOME"])
PICS = sorted((KIT / "Photos").glob("*.jpg"))[:3]
def fresh(name):
    s = WORK / name / "store"; s.mkdir(parents=True)
    (s / "Mine").mkdir(); (s / "Mine" / "draft_info.json").write_text("{}")
    (s / "root_meta_info.json").write_text(json.dumps({"all_draft_store": [{"draft_id": "THEIRS", "draft_name": "Mine"}], "draft_ids": 1, "root_path": str(s)}))
    return s
def plan(name="Beach reel"):
    return {"name": name, "photos": [{"path": str(p), "start": i * 1.0, "dur": 1.0} for i, p in enumerate(PICS)], "song": None, "hook": None}
def listed(s): return [x.get("draft_name") for x in json.loads((s / "root_meta_info.json").read_text())["all_draft_store"]]
def ls(s): return sorted(os.listdir(s))
def entry(s, name, i):
    (s / name).mkdir(exist_ok=True); (s / name / "draft_info.json").write_text(json.dumps({"id": i}))
    return {"draft_id": i, "draft_name": name, "tm_draft_create": 1, "draft_json_file": str(s / name / "draft_info.json"), "draft_fold_path": str(s / name)}
def nm(s): return sorted(x["draft_name"] for x in capcut.waiting(s))
def notes():
    try: return len(json.loads((HOME / "capcut-making.json").read_text())["making"])
    except (OSError, ValueError, KeyError): return None
"""

N40 = CAP + r"""
got = {}
for how in ("damaged", "locked"):
    s = fresh(how); W = s / capcut.WAITING
    capcut._wait(s, entry(s, "First", "A1")); capcut._wait(s, entry(s, "Second", "B2"))
    g = {"bytes": W.read_text() == json.dumps(json.loads(W.read_text()), ensure_ascii=False), "before": nm(s)}
    if how == "damaged": W.write_text(W.read_text()[:30])
    else: os.chmod(W, 0)
    g["cant"] = nm(s); g["noted"] = capcut._wait(s, entry(s, "Third", "C3")); os.chmod(W, 0o644); g["after"] = nm(s)
    g["ok"] = capcut.add_to_list(s, [])[0]; g["listed"] = listed(s); g["left"] = nm(s); g["kept"] = [x for x in ls(s) if ".damaged-" in x]
    capcut.add_to_list(s, []); g["twice"] = listed(s)
    got[how] = g
# locked while the list is being added to: what couldn't be read is not emptied
s = fresh("shut"); W = s / capcut.WAITING; capcut._wait(s, entry(s, "First", "A1")); os.chmod(W, 0)
capcut.write(plan(), s, ignore_open=True); os.chmod(W, 0o644)
got["shut"] = nm(s); capcut.add_to_list(s, []); got["shut_listed"] = listed(s)
s = fresh("none"); got["none"] = [capcut.waiting(s), ls(s)]
s = fresh("hand"); (s / capcut.WAITING).write_text(json.dumps([{"draft_id": 5}, "x", entry(s, "Good", "G1")])); got["hand"] = nm(s)
out(got)
"""

N41 = CAP + r"""
CHILD = '''
import json, os, sys, time
from pathlib import Path
for p in json.loads(sys.argv[3]): sys.path.insert(0, p)
import capcut
def stall(*a, **k):
    print("AT", flush=True); time.sleep(120)
if sys.argv[4] == "list": capcut.add_to_list = stall
else: capcut.os.rename = stall
capcut.write(json.loads(sys.argv[1]), Path(sys.argv[2]), ignore_open=True)
'''
def cut(s, where="list", name="Beach reel"):
    p = subprocess.Popen([sys.executable, "-c", CHILD, json.dumps(plan(name)), str(s), json.dumps(sys.path[:3]), where], stdout=subprocess.PIPE, text=True)
    p.stdout.readline(); p.kill(); p.wait()          # our own child, by its own number
got = {}
s = fresh("ord"); d, _ = capcut.write(plan(), s, ignore_open=True)
got["ord"] = [listed(s), ls(s), notes(), sorted(os.listdir(d))]
s = fresh("next"); cut(s); got["cut"] = [listed(s), ls(s)]
capcut.write(plan(), s, ignore_open=True); got["next"] = [listed(s), notes()]
capcut.write(plan("Third"), s, ignore_open=True); got["next2"] = listed(s)
s = fresh("open"); cut(s); capcut.launch = lambda: (True, ""); capcut.capcut_open = lambda: True
got["open_running"] = [capcut.open_capcut(s)[0], capcut.open_capcut.running, capcut.open_capcut.waiting, listed(s)]
capcut.capcut_open = lambda: False
got["open"] = [capcut.open_capcut(s)[0], listed(s), notes()]
s = fresh("self"); cut(s)                            # CapCut listed it by itself meanwhile, under an id of its own
r = json.loads((s / "root_meta_info.json").read_text()); r["all_draft_store"].insert(0, {"draft_id": "ITS-OWN", "draft_name": "Beach reel", "draft_fold_path": str(s / "Beach reel")})
(s / "root_meta_info.json").write_text(json.dumps(r)); capcut.write(plan("Third"), s, ignore_open=True); got["self"] = [listed(s), notes()]
s = fresh("gone"); cut(s); shutil.rmtree(s / "Beach reel"); capcut.write(plan("Third"), s, ignore_open=True); got["gone"] = [listed(s), notes()]
s = fresh("early"); cut(s, "rename"); left = [x for x in ls(s) if ".making-" in x]
capcut.write(plan("Third"), s, ignore_open=True); got["early"] = [listed(s), notes(), len(left), left == [x for x in ls(s) if ".making-" in x]]
s = fresh("fail")
try: capcut.write(plan(), s, ignore_open=True, builder=lambda *a: 1 / 0)
except ZeroDivisionError: pass
got["fail"] = [ls(s), notes()]
# a make still going (another program's note) is not listed by this one
s = fresh("live"); p = subprocess.Popen([sys.executable, "-c", CHILD, json.dumps(plan()), str(s), json.dumps(sys.path[:3]), "list"], stdout=subprocess.PIPE, text=True)
p.stdout.readline(); capcut.write(plan("Third"), s, ignore_open=True); got["live"] = listed(s); p.kill(); p.wait()
out(got)
"""


def n40(top, base):
    print("N40: the list of reels waiting for CapCut")
    code, text, got = World(top, base, "n40").py(N40)
    if not got:
        return check("N40: the program ran", False, text)
    for how, was in (("damaged", ["First", "Third"]), ("locked", ["First", "Second", "Third"])):
        g = got[how]
        check(f"ordinary day ({how} group): the waiting list's bytes are what they were", g["bytes"] and g["before"] == ["First", "Second"], g)
        check(f"N40: a waiting list that is {how} does not lose the reels in it when the next is noted", g["noted"] is True and set(was) <= set(g["after"]), g)
        check(f"N40: and with CapCut closed they all go into its list, once ({how})", g["ok"] and sorted(g["listed"]) == sorted(was + ["Mine"]) and g["left"] == [] and g["twice"] == g["listed"], g)
    check("N40: the damaged list's bytes are kept beside it", len(got["damaged"]["kept"]) == 1, got["damaged"])
    check("N40: a list that would not open while a reel was made is not emptied, and is added the next time", got["shut"] == ["First"] and "First" in got["shut_listed"], (got["shut"], got["shut_listed"]))
    check("ordinary day: nothing waiting is nothing waiting, and looking makes no file", got["none"][0] == [] and got["none"][1] == ["Mine", "root_meta_info.json"], got["none"])
    check("ordinary day: a list edited by hand still gives only the entries that make sense", got["hand"] == ["Good"], got["hand"])


def n41(top, base):
    print("N41: a CapCut project whose make was cut off")
    code, text, got = World(top, base, "n41").py(N41)
    if not got:
        return check("N41: the program ran", False, text)
    o = got["ord"]
    check("ordinary day: a make lists the reel and leaves only what it always left in CapCut's folder",
          o[0] == ["Beach reel", "Mine"] and o[1] == ["Beach reel", "Mine", "root_meta_info.before-studio.json", "root_meta_info.json", "root_meta_info.studio-backup.json"]
          and o[3] == ["draft_cover.jpg", "draft_info.json", "draft_meta_info.json", "draft_settings"], o)
    check("N41: and no note is left behind", o[2] == 0, o[2])
    check("the cut itself: the project is there and CapCut's list does not have it", got["cut"][0] == ["Mine"] and "Beach reel" in got["cut"][1], got["cut"])
    check("N41: the next reel puts the cut-off one in CapCut's list too, the newest on top, and the note is cleared", got["next"] == [["Beach reel 2", "Beach reel", "Mine"], 0], got["next"])
    check("N41: once only", got["next2"] == ["Third", "Beach reel 2", "Beach reel", "Mine"], got["next2"])
    if sys.platform == "darwin":
        check("N41: with CapCut open on a Mac nothing is touched or told (it adds a project by itself)", got["open_running"] == [True, False, [], ["Mine"]], got["open_running"])
    check("N41: `capcut.py open` with CapCut closed adds it", got["open"] == [True, ["Beach reel", "Mine"], 0], got["open"])
    check("N41: a project CapCut has listed by itself is not listed twice", got["self"] == [["Third", "Beach reel", "Mine"], 0], got["self"])
    check("N41: a project they have since taken away is not listed", got["gone"] == [["Third", "Mine"], 0], got["gone"])
    check("N41: a make cut off before its project had its name lists nothing, and CapCut's folder is not tidied", got["early"] == [["Third", "Mine"], 0, 1, True], got["early"])
    check("N41: a make that fails leaves no note", got["fail"] == [["Mine", "root_meta_info.json"], 0], got["fail"])
    check("N41: a make still going is left to itself", got["live"] == ["Third", "Mine"], got["live"])


# ---------------------------------------------------------------- N49: the hello line

def n49(top, base):
    print("N49: the hello line")
    hook = SCRIPTS.parents[2] / "hooks" / "hello.sh"
    def says(t):
        r = subprocess.run(["sh", str(hook)], input=json.dumps({"prompt": t}).encode(), capture_output=True, timeout=20)
        return r.stdout.decode("utf-8") if r.returncode == 0 and not r.stderr else "failed"
    lines = {t: says(t) for t in ("hi", "ready", "Start!", "let's go", "Help me", "get started", "good morning")}
    one = set(lines.values())
    check("N49: the line is for the start of a conversation, and says to carry on when in the middle of something",
          len(one) == 1 and all(t.startswith("If this is the start of the conversation") and "in the middle of something" in t and "carry on" in t for t in one), one)
    check("ordinary day: every greeting still gets the line, naming the skill and its hello", all("studio-manager" in t and "parts/hello.md" in t and t.count("\n") == 1 for t in one), lines)
    check("ordinary day: anything else gets nothing", [says(t) for t in ("backup now", "yes", "Card 2 is in", "ready to swap", "go")] == [""] * 5)


# ---------------------------------------------------------------- T6: the drive under another name

BACKUP = """
import home_base
H = Path(os.environ["STUDIO_HOME"]); D = WORK / "drives"
def rows(*names):
    (WORK / "drives.json").write_text(json.dumps([{"path": str(D / folder), "name": name, "total": 10**12, "free": 10**11, "id": i} for folder, name, i in names]))
def backup(folder, night, shoot, photos=3):
    top = D / folder; rec = top / ".studio" / night
    rec.mkdir(parents=True); (top / shoot).mkdir()
    (rec / "manifest.json").write_text(json.dumps({"finished": "2026-12-01T10:00:00", "problems": [], "files": {"DCIM/a%d.JPG" % n: {"dest": {"ok": True}} for n in range(photos)}}))
    (rec / "settled.json").write_text(json.dumps({"night": night, "session_was": str(top / night), "when": "2026-12-01T10:05:00"}))
    (rec / "shoots.json").write_text(json.dumps({"shoots": [{"id": "s1", "name": shoot, "folder": shoot, "groups": ["g01"], "photos": photos}]}))
    return rec
def row(i, folder, night, shoot, note, day_folder=False):
    top = D / folder
    r = {"id": i, "name": shoot, "shoot": "s1", "status": "waiting", "added": "2026-12-01T10:06:00", "count": 3, "shot": "2026-12-01", "folder": str(top / shoot),
         "studio": str(top / night / "_studio") if day_folder else str(top / ".studio" / night)}
    if note: r["drive"] = {"name": note[0], "shown": note[0], "id": note[1], "rel": (night + "/_studio") if day_folder else ".studio/" + night}
    return r
def seen(*rs):
    # (the queue as edit_queue.py keeps it; only read here)
    q = {"shoots": list(rs)}
    return [[len(g["backups"]), [[b["known"], b["safe"], b["plugged"], b["drive"], [[s["name"], s["found"], s["plugged"], s["drive"]] for s in b["shoots"]]] for b in g["backups"]]] for g in home_base.backups(q)]
"""


def t6(top, base):
    print("T6: a backup whose drive comes back under another name")
    w = World(top, base, "t6")
    code, text, got = w.py(BACKUP + """
rows(("Kahuna", "Kahuna", "ID-1"))
backup("Kahuna", "tuesday card", "Smith")
noted, plain, day = row("a", "Kahuna", "tuesday card", "Smith", ("Kahuna", "ID-1")), row("a", "Kahuna", "tuesday card", "Smith", None), row("a", "Kahuna", "tuesday card", "Smith", ("Kahuna", "ID-1"), True)
r = {"home": [seen(plain), seen(noted), seen(day)]}
os.rename(D / "Kahuna", D / "Kahuna 1"); rows(("Kahuna 1", "Kahuna 1", "ID-1"))
r["renamed"] = [seen(noted), seen(day)]; r["renamed_plain"] = seen(plain)
r["odd_note"] = seen(dict(noted, drive={"name": "Kahuna", "id": "ID-1", "rel": "Smith"}))
rows(); os.rename(D / "Kahuna 1", WORK / "away")
r["away"] = seen(noted)
(D / "Kahuna").mkdir(parents=True); backup("Kahuna", "tuesday card", "Lee"); rows(("Kahuna", "Kahuna", "ID-2"))
other = row("b", "Kahuna", "tuesday card", "Lee", ("Kahuna", "ID-2"))
r["another"] = seen(noted); r["both"] = seen(noted, other)
rows(("Kahuna", "Kahuna", None)); r["no_id"] = seen(other)
out(r)
""", {"STUDIO_DRIVES_FOR_TESTS": w.work / "drives.json"})
    if not got:
        return check("T6: the run", False, text)
    fine = [[1, [[True, True, True, None, [["Smith", True, True, None]]]]]]
    check("ordinary day: a backup on its drive reads the same with a drive note, without one, and before it was put away", got["home"] == [fine] * 3, got["home"])
    check("T6: the same drive under another name: the backup and its shoot are found", got["renamed"] == [fine] * 2, got["renamed"])
    check("a row saved before drive notes is not guessed at", got["renamed_plain"][0][1][0][0] is False and got["renamed_plain"][0][1][0][4][0][1] is False, got["renamed_plain"])
    check("T6: a note of some other folder is never followed", got["odd_note"][0][1][0][0] is False, got["odd_note"])
    check("ordinary day: the drive unplugged is still listed, not found", got["away"][0][1][0][0] is False and got["away"][0][1][0][4][0][:2] == ["Smith", False], got["away"])
    check("T6: another drive at the old path is never taken for it, and its own drive is named", got["another"] == [[1, [[False, None, False, "Kahuna", [["Smith", False, False, "Kahuna"]]]]]], got["another"])
    check("T6: the two drives' backups stay two", sorted(b[4][0][0] + str(b[4][0][1]) for g in got["both"] for b in g[1]) == ["LeeTrue", "SmithFalse"] and len(got["both"]) == 2, got["both"])
    check("a drive whose ID can't be read today is still taken at its path", got["no_id"][0][1][0][4] == [["Lee", True, True, None]], got["no_id"])


# ---------------------------------------------------------------- T16: settings that can't be read

def t16(top, base):
    print("T16: settings that can't be read")
    w = World(top, base, "t16")
    ask = """
import home, home_base, hello_lines, samples, post_kits, create_dialog, studio_file, posting_queue
def why(f):
    try: return f()
    except Exception as e: return e.__class__.__name__
words = studio_file.CANT_READ
hl = Path(os.environ["STUDIO_HOME"]) / "home-hello.json"
before = hl.read_bytes() if hl.exists() else None
page = home.page_html()
out({"stage": home.hello()["stage"], "first": bool((hello_lines.pick(write=False) or {}).get("only")), "line": words in page.replace("&#x27;", "'"), "cant": "cantRead" in page,
     "kits": why(lambda: len(home_base.kits())), "data": [home_base.data().get("problem_kits"), len(home_base.data()["kits"])], "samples": samples.for_home() is None,
     "post_kits": [post_kits.data().get("problem_kits"), len(post_kits.data()["kits"])], "sample_note": "id='sampleNote'" in page,
     "hello_kept": before == (hl.read_bytes() if hl.exists() else None)})
"""
    code, text, good = w.py(ask)
    sf, prev = w.work / "studio" / "studio.json", w.work / "studio" / "studio.prev.json"
    keep = sf.read_bytes()
    check("ordinary day: the home page has no such line, and the post kits are listed", bool(good) and good["stage"] != "settings-unreadable" and not good["cant"] and good["kits"] == 1 and good["data"] == [None, 1]
          and good["post_kits"] == [None, 1], good or text)
    prev.unlink(missing_ok=True)
    sf.write_bytes(b"")
    code, text, got = w.py(ask)
    if not got:
        return check("T16: the pages still draw", False, text)
    check("T16: the chat's hello is not the first-time introduction", got["stage"] == "settings-unreadable", got["stage"])
    check("T16: the page's hello is not the first-time one, and the page says the settings can't be read", not got["first"] and got["line"] and got["cant"], got)
    check("T16: no sample photos, as a brand-new photographer would see", got["samples"] and not got["sample_note"], got)
    check("T16: the post kits are \"can't reach\", never \"none yet\"", got["kits"] == "SettingsUnreadable" and got["data"] == ["SettingsUnreadable", 0] and got["post_kits"] == ["SettingsUnreadable", 0], got)
    check("T16: the hello kept for a visit is not written over meanwhile", got["hello_kept"], got)
    check("nothing was saved over the settings file", sf.read_bytes() == b"")
    sf.unlink()
    (w.work / "studio" / "home-hello.json").unlink(missing_ok=True)
    code, text, new = w.py(ask)
    check("ordinary day: with no settings file at all it is still a first-timer's page", bool(new) and new["stage"] in ("first", "new", "getting-started") and not new["cant"] and new["kits"] == 0, new or text)
    sf.write_bytes(keep)
    code, text, back = w.py("""
import types, posting_queue, studio_file
Path(os.environ["STUDIO_HOME"], "studio.json").write_bytes(b""); studio_file._BAD["version"] = None
src = Path(posting_queue.__file__).read_text(encoding="utf-8")
import ast, textwrap
fn = next(n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.FunctionDef) and n.name == "open_home_folder")
env = dict(vars(posting_queue)); exec(textwrap.dedent("\\n".join(src.splitlines()[fn.lineno - 1:fn.end_lineno])), env)
got = []
env["open_home_folder"](types.SimpleNamespace(answer=got.append))
out(got[0]["words"] == studio_file.CANT_READ or got[0])
""")
    check("T16: Open my Assistant folder says so too, never \"there's no folder yet\"", back is True, back or text)


# ---------------------------------------------------------------- T5: a drive that is theirs

def t5(top, base):
    print("T5: the cards that are in")
    w = World(top, base, "t5")
    code, text, got = w.py("""
import home, studio_file
V = WORK / "vol"; drive, card = V / "Passport", V / "EOS"
for d in (drive, card):
    (d / "DCIM" / "100CANON").mkdir(parents=True)
(drive / "DCIM" / "100CANON" / "IMG_1.JPG").write_bytes(b"x")
for n in (1, 2): (card / "DCIM" / "100CANON" / ("IMG_%d.JPG" % n)).write_bytes(b"x")
def rows(*ds): (WORK / "drives.json").write_text(json.dumps([{"path": str(d), "name": d.name, "total": 10**12, "free": 10**11, "id": "ID-" + d.name} for d in ds]))
r = {}
rows(card); r["card"] = home.card_in()
rows(drive); r["unmarked"] = home.card_in()
why = []; r["marked"] = [studio_file.mark_mine(str(drive), why), why]
r["mine"] = home.card_in()
rows(drive, card); r["both"] = home.card_in()
out(r)
""", {"STUDIO_DRIVES_FOR_TESTS": w.work / "drives.json"})
    if not got:
        return check("T5: the run", False, text)
    check("ordinary day: a card is shown, and so is a drive with camera folders nobody has answered for", got["card"] == {"name": "EOS", "files": 2} and got["unmarked"] == {"name": "Passport", "files": 1}, got)
    check("T5: a drive marked theirs is not a card that is in", got["marked"][0] is True and got["mine"] is None, got)
    check("T5: with a card in beside it, the card is the one shown", got["both"] == {"name": "EOS", "files": 2}, got["both"])


# ---------------------------------------------------------------- N8: the client note's pictures

def n8(top, base):
    print("N8: a first-look picture for the client note")
    w = World(top, base, "n8")
    code, text, got = w.py("""
import client_note, sneak_peeks
st = WORK / "card" / "_studio"; st.mkdir(parents=True)
(st / "manifest.json").write_text(json.dumps({"files": {}}))
(st / "shoots.json").write_text(json.dumps({"shoots": [{"id": "s1", "name": "Red", "groups": []}, {"id": "s2", "name": "Blue", "groups": []}]}))
(st / "sneak-peeks.json").write_text(json.dumps({"picks": [{"shoot": "s1", "file": "Red/IMG_1.CR3"}, {"shoot": "s2", "file": "Blue/IMG_1.CR3"}]}))
def pics(): return [str(Path(client_note.facts(str(WORK / "card"), s)["sneak_peeks"][0]["preview"]).relative_to(st)) for s in ("s1", "s2")]
own = getattr(sneak_peeks, "preview_path", None)
r = {}
if own: del sneak_peeks.preview_path
r["without"] = pics()
sneak_peeks.preview_path = lambda studio, shoot, file: Path(studio) / "sneak-peeks" / shoot / (Path(file).stem + ".jpg")
r["with"] = pics()
sneak_peeks.preview_path = lambda *a: None
r["none"] = pics()
def no(*a): raise ValueError("x")
sneak_peeks.preview_path = no; r["raises"] = pics()
out(r)
""")
    if not got:
        return check("N8: the run", False, text)
    today = ["sneak-peeks/IMG_1.jpg"] * 2
    check("ordinary day: without preview_path the picture is where it always was", got["without"] == today, got)
    check("N8: with preview_path each shoot's own picture is found", got["with"] == ["sneak-peeks/s1/IMG_1.jpg", "sneak-peeks/s2/IMG_1.jpg"], got)
    check("N8: an answer of nothing, or an error, falls back to today's place", got["none"] == today and got["raises"] == today, got)


# ---------------------------------------------------------------- T3: the new raw kinds

RAWS = """
import subprocess, pictures, previews, this_computer
way = pictures.ready()
KINDS = list(this_computer.MORE_RAW)
S = WORK / ("raws" + os.environ.get("ASSISTANT_NO_SIPS", "")); S.mkdir(exist_ok=True)
jpg = next(p for p in (KIT / "Photos").iterdir() if p.suffix.lower() in (".jpg", ".jpeg")).read_bytes()
bad = {"empty": b"", "noise": bytes(range(256)) * 40, "tiff-cut": b"II*\\x00\\x08\\x00\\x00\\x00\\xff\\xff" + b"\\x11\\x87" * 30, "jpeg-cut": b"II*\\x00\\x08\\x00\\x00\\x00\\x00\\x00" + jpg[:400]}
r = {"way": way, "listed": [set(KINDS) <= pictures.RAW, set(KINDS) <= previews.RAW], "made": [], "raised": []}
for k in KINDS:
    for name, b in bad.items():
        f = S / (name + k); f.write_bytes(b)
        try:
            a = pictures.make_jpeg(f, S / "out.jpg", 300); c = pictures.thumb_rows(f, 120); d = pictures.size_of(f); e = list(pictures.embedded_jpegs(f)) if hasattr(pictures, "embedded_jpegs") else pictures.embedded_jpeg(f); g = pictures.why_not(f)
            if a or c: r["made"].append(f.name)
        except Exception as x:
            r["raised"].append([f.name, x.__class__.__name__, str(x)[:80]])
"""


def t3(top, base):
    print("T3: the new raw kinds")
    w = World(top, base, "t3")
    for label, env in (("the Mac's way", {}), ("the PC's way", {"ASSISTANT_NO_SIPS": "1"})):
        code, text, got = w.py(RAWS + """
if os.environ.get("ASSISTANT_NO_SIPS") and way[0]:
    f = S / "whole.fff"; f.write_bytes(b"II*\\x00\\x08\\x00\\x00\\x00\\x00\\x00" + b"\\x00" * 500 + jpg)
    r["inside"] = pictures.make_jpeg(f, S / "whole.jpg", 300)
    h = S / "photo.hif"; h.write_bytes(jpg); r["hif"] = pictures.make_jpeg(h, S / "hif.jpg", 300)
sess = WORK / ("sess" + os.environ.get("ASSISTANT_NO_SIPS", "")); (sess / "Shoot").mkdir(parents=True)
(sess / "Shoot" / "a.JPG").write_bytes(jpg); (sess / "Shoot" / "b.X3F").write_bytes(bad["noise"]); (sess / "Shoot" / "c.gpr").write_bytes(b""); (sess / "Shoot" / "notes.txt").write_text("x")
p = subprocess.run([sys.executable, previews.__file__, str(sess)], capture_output=True, text=True)
r["seen"] = [x.name for x in previews.media_files(sess)]
r["run"] = [p.returncode, sorted(x.name for x in (sess / "_studio" / "previews").glob("*")) if way[0] else None, "Traceback" in p.stderr]
out(r)
""", env)
        if not got:
            check(f"T3: {label}: the run", False, text); continue
        check(f"T3: {label}: every new kind is on both lists", got["listed"] == [True, True], got["listed"])
        check(f"T3: {label}: a file it cannot open is a blank, never an error", not got["raised"] and not got["made"], (got["raised"], got["made"]))
        check(f"T3: {label}: the previews look at the new kinds, and only at photos", got["seen"] == ["a.JPG", "b.X3F", "c.gpr"], got["seen"])
        if not got["way"][0]:
            skip(f"T3: {label}: making a picture", "no Pillow for this Python"); continue
        check(f"T3: {label}: the previews carry on past them", got["run"] == [0, ["a.jpg"], False], got["run"])
        if env:
            check("T3: the PC's way: the picture kept inside a new kind of raw file is found", got["inside"] is True, got["inside"])
            check("ordinary day: a .hif is still opened as a finished picture, as before", got["hif"] is True, got["hif"])


# ---------------------------------------------------------------- T46: the numbered list before

def t46(top, base):
    print("T46: a numbered list that can't be read")
    w = World(top, base, "t46")
    sheet = w.kd / "sheet.json"
    reel = SCRIPTS.parents[1] / "assistant-make-a-reel" / "scripts" / "reel.py"
    def again(before=sheet):
        r = subprocess.run([sys.executable, str(reel), "sheet", "--folder", str(w.kit / "Photos"), "--shoot", "T46", "--no-sheets"] + (["--before", str(before)] if before else []),
                           env=w.env(), capture_output=True, timeout=240)
        return r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace")
    def numbers(f):
        return {x["n"]: Path(x["file"]).name for x in json.loads(Path(f).read_text(encoding="utf-8"))["photos"]}
    first = min((w.kit / "Photos").glob("*.*"), key=lambda p: p.name)
    shutil.copy(first, w.kit / "Photos" / "aaa-later.jpg")                 # a photo added later, first by name
    was = numbers(sheet)
    code, text = w.script("kit.py", "sheet", w.kit.name)
    now = numbers(sheet)
    check("ordinary day: a list that reads keeps every number, and the new photo takes the next", code == 0 and all(now.get(n) == f for n, f in was.items()) and now.get(max(was) + 1) == "aaa-later.jpg", (text, now))
    good = sheet.read_bytes()
    made = [p for p in (w.work / "studio").rglob("photos.json")] + list(w.kd.rglob("photos.json"))
    for label, b in (("empty", b""), ("cut short", good[:len(good) // 2]), ("not a list of photos", b'{"photos": null}')):
        sheet.write_bytes(b)
        kept = {str(p): p.read_bytes() for p in made if p.is_file()}
        code, text = again()
        check(f"T46: {label}: refused in plain words, and nothing was written", code == 2 and "can't be read right now. Nothing was renumbered." in text and "Traceback" not in text
              and sheet.read_bytes() == b and all(Path(p).read_bytes() == x for p, x in kept.items()), (code, text))
    sheet.write_bytes(b"")
    code, text = w.script("kit.py", "sheet", w.kit.name)
    check("T46: the chat's kit.py sheet stops too, and the list on the drive is left as it was", code != 0 and "Traceback" not in text and sheet.read_bytes() == b"", (code, text))
    sheet.write_bytes(good)
    code, text = again(before=None)
    code2, text2 = again(before=w.work / "not-there.json")
    check("ordinary day: with no list before, it numbers from 1", code == 0 and code2 == 0 and "New since" not in text + text2, (text, text2))


# ---------------------------------------------------------------- the review's findings (v26 drive safety)

REVIEW_COPY = """
import builtins, reel_page, talking_page, talking_rec as TR
talk = KIT / "Talking"; talk.mkdir(exist_ok=True); down = WORK / "Down"; down.mkdir()
real_link, real_open = os.link, builtins.open
def no_link(s, d, *a, **k):                       # another drive for what comes in; ordinary links inside the post kit
    if str(s).startswith(str(down)): raise OSError(errno.EXDEV, "Cross-device link")
    return real_link(s, d, *a, **k)
os.link = no_link
def choose(f):
    os.environ["STUDIO_PICK_FILES_FOR_TESTS"] = json.dumps([str(f)])
    code, a = talking_page.choose_video({"kit": KIT.name}); return [code, a.get("ok"), a.get("name"), a.get("words")]
res = {}
# stopped in the instant between the two names, renamed by hand, then another video of the same camera name
a = down / "IMG_0001.MOV"; a.write_bytes(b"A" * 300000)
pid = os.fork()
if pid == 0:
    os.environ["STUDIO_LINK_STOP_FOR_TESTS"] = "IMG_0001.MOV|" + str(WORK / "mark"); choose(a); os._exit(0)
os.waitpid(pid, 0)
res["stopped"] = (WORK / "mark").exists()
os.rename(talk / "IMG_0001.MOV", talk / "Our story.MOV")
h = sha(talk / "Our story.MOV")
(down / "100B").mkdir(); b = down / "100B" / "IMG_0001.MOV"; b.write_bytes(b"B" * 200000)
res["twin"] = choose(b) + [sha(talk / "Our story.MOV") == h, sorted(os.listdir(talk))]
# the copy can't be read back
c = down / "IMG_0002.MOV"; c.write_bytes(os.urandom(300000)); reads = []
def counted(p, mode="r", *x, **k):
    if isinstance(p, (str, Path)) and "r" in mode and "b" in mode:
        reads.append(str(p))
        if BAD and (str(p).startswith(str(talk)) or "bring-in" in str(p)): raise OSError(errno.EIO, "Input/output error")
    return real_open(p, mode, *x, **k)
builtins.open = counted
BAD = True
res["readback"] = choose(c) + [sorted(os.listdir(talk)), sorted(TR._plain_videos(KIT, "Talking")), (KD / "bring-in").exists()]
BAD = False; reads.clear()
res["again"] = choose(c) + [reads.count(str(c))]
builtins.open = real_open
# the original changes while it is copied
d = down / "IMG_0003.MOV"; d.write_bytes(os.urandom(300000))
def moving(p, mode="r", *x, **k):
    if str(p) == str(d) and "b" in mode:
        t = time.time() + 60; os.utime(d, (t, t))
    return real_open(p, mode, *x, **k)
builtins.open = moving
res["moving"] = choose(d) + [(talk / "IMG_0003.MOV").exists()]
builtins.open = real_open
out(res)
"""

REVIEW_SONG = """
import reel_page
k = KIT.parent / "2026-11-02 Other shoot"; (k / ".kit").mkdir(parents=True); (k / "Music").mkdir()
rec = json.loads((KD / "kit.json").read_text(encoding="utf-8")); rec["name"] = rec["folder"] = k.name
(k / ".kit" / "kit.json").write_text(json.dumps(rec), encoding="utf-8")
tone(k / "Music" / "Golden.wav", 440, 20)
reel_page.save_trim(k, reel_page.list_songs(k)[0]["id"], 2, 14)
o = reel_page.other_songs(KIT)
(KD / "song-trims.json").write_text("{}", encoding="utf-8"); os.chmod(KD / "song-trims.json", 0)
try:
    code, a = reel_page.bring_song({"kit": KIT.name, "song": o[0]["id"]}); got = [code, a.get("ok"), a.get("words")]
except Exception as e:
    got = ["raised", False, getattr(e, "words", str(e))]
os.chmod(KD / "song-trims.json", 0o644)
out({"got": got, "music": sorted(os.listdir(KIT / "Music"))})
"""

REVIEW_REEL = """
import shutil, subprocess, reel_page, reels
SC = Path(sys.path[0])
def cmd(n, *a):
    r = subprocess.run([sys.executable, str(SC / n), *a], capture_output=True, text=True); return [r.returncode, r.stdout + r.stderr]
page_save(reel_page, reel_page.state(KIT), [1, 2, 3], 0)
cmd("kit.py", "picks", KIT.name, "--reel", "1,2,3")
reel_page.version_from_page({"kit": KIT.name, "op": "new", "kind": "photos"})
cmd("kit.py", "picks", KIT.name, "--reel", "4,5,6")
st = reel_page.state(KIT); page_save(reel_page, st, [4, 5], st["rev"])
(KIT / "Footage").mkdir(exist_ok=True); shutil.copy(os.environ["T_CLIP"], KIT / "Footage" / "clip.mov")
f = WORK / "m.json"; f.write_text(json.dumps({"moments": [{"video": "clip.mov", "start": 1, "end": 5, "label": "Laughing"}]}), encoding="utf-8")
good, prev = (KD / "reel-page.json").read_bytes(), (KD / "reel-page.prev.json").read_bytes()
def kit_pick(): return json.loads((KD / "kit.json").read_text(encoding="utf-8"))["picks"].get("reel")
def clips():
    rec = reel_page.load(KIT)
    return {v: [m.get("label") for m in reel_page.moments_of(d)] for v, d in reels.each(rec, reel_page.REEL_LIVE, reel_page.REEL_FIRST)}
res = {"open": reels.current(reel_page.load(KIT), reel_page.REEL_FIRST), "before": kit_pick()}
(KD / "reel-page.json").write_bytes(b"")
res["moments"] = cmd("footage.py", "moments", KIT.name, "--file", str(f)) + [clips()]
(KD / "reel-page.json").write_bytes(b""); (KD / "reel-page.prev.json").write_bytes(prev)
res["picks"] = cmd("kit.py", "picks", KIT.name, "--reel", "7,8") + [kit_pick()]
# damaged, and no earlier save
(KD / "reel-page.json").write_bytes(b"{ cut"); (KD / "reel-page.prev.json").unlink()
res["none_picks"] = cmd("kit.py", "picks", KIT.name, "--reel", "7,8") + [kit_pick()]
res["style"] = cmd("style_notes.py", "add", KIT.name, "--format", "reel")
res["timing"] = cmd("../../assistant-make-a-reel/scripts/timing_fix.py", "hear", KIT.name)
res["untouched"] = (KD / "reel-page.json").read_bytes() == b"{ cut"
import words_page
kj = json.loads((KD / "kit.json").read_text(encoding="utf-8")); kj["reel"] = {"project": "Beach reel", "picks": "1,2,3"}
(KD / "kit.json").write_text(json.dumps(kj), encoding="utf-8")
code, a = words_page.add_to_queue({"kit": KIT.name, "piece": "reel"}); res["queue"] = [code, a.get("words"), reel_page.OUR_WORDS["record_damaged"]]
# a drive too full to put the record back, looked at again and again by an open page
for n in list(os.listdir(KD)):
    if n.startswith("reel-page.damaged-"): os.unlink(KD / n)
(KD / "reel-page.json").write_bytes(b'{"v": 1, "sav'); (KD / "reel-page.prev.json").write_bytes(prev)
import arrange
real = arrange.write_whole
def full(p, d, *a, **k):
    if Path(p).name == "reel-page.json": raise OSError(errno.ENOSPC, "No space left on device")
    return real(p, d, *a, **k)
arrange.write_whole = full
for _i in range(5):
    reel_page.handle_get(Handler(), "/reel-state", "kit=" + quote(KIT.name))
arrange.write_whole = real
res["kept"] = len([n for n in os.listdir(KD) if n.startswith("reel-page.damaged-")])
out(res)
"""

REVIEW_MADE = """
import reel_page
page_save(reel_page, reel_page.state(KIT), [1, 2, 3], 0)
HOW = os.environ["T_HOW"]
def fake(cmd, left, cwd=None):                     # reel.py's own answer for a finished project; nothing real is made
    p = Path(cmd[cmd.index("--status") + 1]); d = json.loads(p.read_text(encoding="utf-8"))
    p.write_text(json.dumps({"for": d["for"], "ok": True, "dry": False, "project": "Beach reel", "song": None}), encoding="utf-8")
    if HOW == "busy": os.chmod(KD / "reel-page.json", 0)
    if HOW == "damaged":
        (KD / "reel-page.json").write_bytes(b"")
        if (KD / "reel-page.prev.json").exists(): (KD / "reel-page.prev.json").unlink()
    return 0, "", ""
reel_page._run_bounded = fake
reel_page.this_computer.popen_detached = lambda *a, **k: None
st = reel_page.state(KIT)
code, a = reel_page.start_make({"kit": KIT.name, "stamp": st["stamp"], "picks": [{"n": n, "h": ""} for n in (1, 2, 3)], "vibe": "beat", "song": ""})
ended = reel_page.cmd_job(KIT, (reel_page.read_job(KIT) or {}).get("id"))
os.chmod(KD / "reel-page.json", 0o644)
j = reel_page.job_for_page(KIT) or {}
out({"start": code, "ended": ended, "state": j.get("state"), "project": j.get("project"), "problem": j.get("problem"), "words": j.get("words"),
     "made": [m.get("project") for m in reel_page.load(KIT).get("made") or []],
     "kit": (json.loads((KD / "kit.json").read_text(encoding="utf-8")).get("reel") or {}).get("project")})
"""


def review(top, base):
    print("\nThe review's findings")
    w = World(top, base, "review-copy")
    code, text, got = w.py(REVIEW_COPY)
    if not got:
        return check("T14 review: the copy program ran", False, text)
    tw = got["twin"]
    check("T14 review: a copy stopped between its two names, then renamed by hand, is never written into by the next video of that name",
          got["stopped"] is True and tw[1] is True and tw[4] is True and tw[5] == ["IMG_0001.MOV", "Our story.MOV"], (got["stopped"], tw))
    rb = got["readback"]
    check("T14 review: a copy that can't be read back is never under the video's name, never listed, and leaves nothing",
          rb[1] is False and rb[4] == ["IMG_0001.MOV", "Our story.MOV"] and "img_0002.mov" not in rb[5] and rb[6] is False, rb)
    check("T14 review: choosing it again brings it in under its own name, and reads the original once", got["again"][1:3] == [True, "IMG_0002.MOV"] and got["again"][4] == 1, got["again"])
    check("T14 review: an original that changes while it is copied is not brought in", got["moving"][1] is False and got["moving"][4] is False, got["moving"])

    nomode = os.name == "nt" or os.geteuid() == 0
    if nomode:
        skip("N35 review: a song brought in beside a list that will not open", "needs a file mode this computer or this user doesn't have")
    else:
        w = World(top, base, "review-song")
        code, text, got = w.py(REVIEW_SONG)
        check("N35 review: a song that came in is said to be in, with its trim named as left behind (never 'Nothing was changed')",
              bool(got) and got["got"][:2] == [200, True] and "in this reel's music now" in got["got"][2] and "couldn't come along" in got["got"][2]
              and got["music"] == ["Golden.wav"], got or text)

    w = World(top, base, "review-reel")
    sys.path.insert(0, str(ROOT / "tests"))
    import reel_footage_check as rfc
    code, text, got = w.py(REVIEW_REEL, {"T_CLIP": rfc.make_clips(w.work / "clips")["clip.mov"]})
    if not got:
        return check("D14 review: the which-reel program ran", False, text)
    m = got["moments"]
    check("D14 review: clips from the chat land in the reel being worked on when the record was damaged, and the command says it was put back",
          got["open"] == "v2" and m[0] == 0 and m[2] == {"v2": ["Laughing"], "v1": []} and "NOTE:" in m[1], (got["open"], m))
    check("D14 review: a photo pick from the chat never lands on the first reel in place of the open one",
          got["picks"][0] == 0 and got["picks"][2] == got["before"] == [1, 2, 3], (got["picks"], got["before"]))
    n = got["none_picks"]
    check("D14 review: with no earlier save the pick stops in plain words, nothing changed", n[0] != 0 and "STOP:" in n[1] and "Traceback" not in n[1] and "set-aside" in n[1] and n[2] == [1, 2, 3], n)
    for what, r in (("Here's what I'd change", got["style"]), ("Fix the timing", got["timing"])):
        check(f"D14 review: \"{what}\" stops in plain words on a damaged record", r[0] != 0 and "STOP:" in r[1] and "can't be read" in r[1] and "set-aside" in r[1] and "Traceback" not in r[1], r)
    check("D14 review: and none of them wrote over it", got["untouched"] is True)
    check("D14 review: Add to my queue says why it can't tell", got["queue"][0] == 409 and got["queue"][1] == got["queue"][2], got["queue"])
    check("D14 review: a drive too full to put the record back keeps one copy of the damaged file, not one a look", got["kept"] == 1, got["kept"])

    for how in ("fine", "damaged") + (() if nomode else ("busy",)):
        w = World(top, base, "review-made-" + how)
        code, text, got = w.py(REVIEW_MADE, {"T_HOW": how})
        if not got:
            check(f"D14 review: the make program ran ({how})", False, text)
        elif how == "fine":
            check("ordinary day: a made reel is noted once, with no extra line", got["state"] == "done" and got["made"] == ["Beach reel"] and got["kit"] == "Beach reel"
                  and not any("couldn't note it" in x for x in got["words"]), got)
        else:
            check(f"D14 review: a reel that is in CapCut is told as made when its record can't be noted ({how}), and the kit's own record has it",
                  got["state"] == "done" and got["project"] == "Beach reel" and got["ended"] == 0 and any("couldn't note it" in x for x in got["words"]) and got["kit"] == "Beach reel", got)


# ---------------------------------------------------------------- the joined build: this area's names against the other areas' real ones

JOIN_ROWS = """
import edit_queue, home, home_base, posting_queue, client_note
of_row = getattr(home_base, "records_of_row", None) or (lambda r: home_base.records_today(r["studio"], home_base.note_of(r)))
def seen():
    q = edit_queue.load()
    b = [b for g in home_base.backups(q) for b in g["backups"]]
    return {"backups": [[x["known"], x["safe"], x["plugged"], sorted([s["name"], s["found"], s["count"]] for s in x["shoots"])] for x in b],
            "home": (home.facts().get("backup") or {}).get("state"), "home_words": (home.facts().get("backup") or {}).get("words"), "row": [of_row(r) is not None for r in q["shoots"] if r.get("studio")]}
"""


def join_backup(top):
    """The real backup, sort, settle and queue (night.py), then this area's readers of it: the list of backups, the
    home card, the client note, the pictures. Nothing stands in but the drives."""
    sys.path.insert(0, str(ROOT / "tests"))
    from datetime import datetime, timedelta
    import backup_job_check as B
    work = top / "join"
    work.mkdir()
    base, home, env = B.world(work, "computer")
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    listing, drives = base / "drives.json", base / "drives"
    def ids(**by):                 # which pretend drives are plugged in, by name: their own IDs
        listing.write_text(json.dumps([{"path": str(drives / n.replace("_", " ")), "name": n.replace("_", " "), "shown": n.replace("_", " "), "total": 4 * 10**12,
                                        "free": 2 * 10**12, "system": False, "removable": False, "id": i} for n, i in by.items()]), encoding="utf-8")
    ids(G_PAPA="ID-1", LaCie="ID-L")
    day = datetime(2026, 6, 4, 9)
    card = base / "card"
    B.card_at(card, [(day, 5)], first_number=1)
    B.card_at(card, [(day + timedelta(days=2), 5)], first_number=1, folder="DCIM/101CANON", housekeeping=False)     # the same camera names, another shoot
    dest = drives / "G PAPA" / "WORK"
    dest.mkdir()
    def script(name, *args, more=None):
        r = subprocess.run([sys.executable, str(SCRIPTS / name), *map(str, args)], capture_output=True, env=dict(os.environ, **env, **(more or {})), timeout=400)
        return r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace")
    def ask(code):
        r = subprocess.run([sys.executable, "-c", PRELUDE.replace('Path(os.environ["T_KIT"])', "Path('/nowhere')").replace('Path(os.environ["T_WORK"])', "Path('/nowhere')") + JOIN_ROWS + code],
                           capture_output=True, env=dict(os.environ, **env, STUDIO_IDEAS_POPUP_FOR_TESTS="off"), timeout=300)
        text = (r.stdout + r.stderr).decode("utf-8", "replace")
        return next((json.loads(x[5:]) for x in text.splitlines() if x.startswith("JSON:")), {"_raw": text[-1500:]})
    code, text = script("night.py", "--source", card, "--dest", dest, "--by-time", "--no-second", "--name", "thursday card", "--date", "2026-06-06")
    rec = next(iter(sorted((dest / ".studio").glob("*"))), None) if (dest / ".studio").is_dir() else None
    if code != 0 or rec is None:
        return check("join: the real backup ran to its end", False, (code, text))
    good = ask("out(seen())")
    fine = [True, True, True]
    check("ordinary day (real backup, queue and settle): one backup, checked, both shoots found, the home card says safe",
          good.get("backups") and len(good["backups"]) == 1 and good["backups"][0][:3] == fine and [x[1:] for x in good["backups"][0][3]] == [[True, 5], [True, 5]]
          and good["home"] == "safe" and good["row"] == [True, True], good)
    rows = json.loads((home / "queue.json").read_text(encoding="utf-8"))["shoots"]
    check("the rows the queue itself wrote carry the drive note this area reads", all((r.get("drive") or {}).get("id") == "ID-1" for r in rows), rows)

    # D6, D13: a manifest that says something was never copied is never "every photo checked"
    mf = rec / "manifest.json"
    whole = mf.read_bytes()
    for key, val in (("unlisted", ["DCIM/102CANON"]), ("not_here", ["IMG_0009.JPG"])):
        m = json.loads(whole.decode("utf-8"))
        m[key] = val
        mf.write_text(json.dumps(m), encoding="utf-8")
        got = ask("import backup_popup, name_shoots\nr = seen(); r['recent'] = backup_popup.recent_backups(); r['line'] = name_shoots.facts(%r); out(r)" % str(rec))
        check(f"D6/D13: a backup whose records hold \"{key}\" is never called checked: Your backups, the home card, the box's list",
              got.get("backups") and got["backups"][0][1] is False and got["home"] == "look" and "could be read" in str(got["home_words"]) and [x["checked"] for x in got["recent"]] == [False], got)
        check(f"D6/D13: and the Name your shoots page doesn't say safe either (\"{key}\")", "safe to format" not in json.dumps(got.get("line")).lower(), got.get("line"))
        m[key] = []
        mf.write_text(json.dumps(m), encoding="utf-8")
        check(f"ordinary day: an empty \"{key}\" list changes nothing", ask("out(seen())").get("backups", [[None, None]])[0][1] is True)
    mf.write_bytes(whole)

    # T24: the settle found photos on the drive that no longer match the card, so the backup was not put away
    sl, sd = rec / "settle-log.json", rec / "settled.json"
    keep_sl, keep_sd = sl.read_bytes(), sd.read_bytes()
    sl.write_text(json.dumps(dict(json.loads(keep_sl.decode("utf-8")), damaged=["one.JPG"])), encoding="utf-8")
    sd.unlink()
    status = """
a = home_base.backup_status(%r)
r = seen()
r['st'] = a
out(r)""" % str(rec)
    got = ask(status)
    check("T24: a backup with damaged photos on the drive is never checked, whoever asks home_base (its manifest alone still says all is well)",
          got.get("st") and got["st"]["safe"] is False and "Keep the card" in got["st"].get("words", "") and got["home"] == "look" and got["backups"][0][1] is False, got)
    sl.write_bytes(keep_sl)
    sd.write_bytes(keep_sd)
    got = ask(status)
    check("ordinary day: put away again, the answer is exactly the five it always was", got.get("st") == {"known": True, "safe": True, "second": False, "sample": False, "folder": False}, got)

    # the note's due date and pictures, from the queue's and the first look's own functions
    shoots = json.loads((rec / "shoots.json").read_text(encoding="utf-8"))["shoots"]
    sids = [x["id"] for x in shoots]
    name0 = next(r["name"] for r in rows if r["shoot"] == sids[0])
    script("edit_queue.py", "undo", name0)             # out of Uploaded shoots, into the queue
    code, text = script("edit_queue.py", "due", name0, "2027-01-09")
    files = {sid: next(str(p.relative_to(dest)) for p in sorted((dest / x["folder"]).glob("*.JPG"))) for sid, x in zip(sids, shoots)}
    check("two shoots of the pretend card share a camera name", len({Path(f).name for f in files.values()}) == 1, files)
    (rec / "sneak-peeks.json").write_text(json.dumps({"picks": [{"shoot": k, "file": f} for k, f in files.items()]}), encoding="utf-8")
    code2, text2 = script("sneak_peeks.py", "--night", rec)
    got = ask("r = {}\nfor s in %r:\n    f = client_note.facts(%r, s); r[s] = [f.get('due'), f['sneak_peeks'][0]['preview']]\nout(r)" % (sids, str(rec)))
    pics = [Path(got[k][1]) for k in sids] if all(k in got for k in sids) else []
    check("N8 (the real sneak_peeks.py): each shoot's note names its own picture, and both are there",
          len(pics) == 2 and pics[0] != pics[1] and all(p.is_file() for p in pics) and pics[0].read_bytes() != pics[1].read_bytes(), (got, code2, text2))
    check("N43 (the real queue): the note knows the day the shoot is due, and only that shoot's", [got.get(k, [0])[0] for k in sids] == ["2027-01-09", None], (got, code, text))
    if (home / "queue.json").is_file():
        q = json.loads((home / "queue.json").read_text(encoding="utf-8"))
        keep = (home / "queue.json").read_bytes()
        for r in q["shoots"]:
            r["studio"] = r["studio"].replace("/WORK/", "/work/")          # the older list: typed with other capitals
        (home / "queue.json").write_text(json.dumps(q), encoding="utf-8")
        if Path(str(rec).replace("/WORK/", "/work/")).is_dir():
            got = ask("out([client_note.facts(%r, s).get('due') for s in %r])" % (str(rec), sids))
            check("N43: also when the list has the backup's place in other capitals", got == ["2027-01-09", None], got)
        (home / "queue.json").write_bytes(keep)

    # T6 with the queue's own rows: the drive under another name, a new drive with everything copied across, another drive
    os.rename(drives / "G PAPA", drives / "G PAPA 1")
    ids(G_PAPA_1="ID-1")
    moved = ask("out(seen())")
    check("T6 (real rows): the same drive under another name is found", moved.get("backups") == good["backups"] and moved["home"] == "safe", moved)
    os.rename(drives / "G PAPA 1", drives / "G PAPA")
    ids(G_PAPA="ID-NEW")
    clone = ask("out(dict(seen(), queue=[edit_queue.studio_now(r) is not None for r in edit_queue.load()['shoots']]))")
    check("T6: a new drive under the old name with this very backup on it: its shoots are found, here as in the editing queue",
          clone.get("queue") == [True, True] and clone["backups"] == [[True, None, True, good["backups"][0][3]]] and clone["row"] == [True, True], clone)
    check("T6: and it is never called checked, since what was copied across was never read back", clone.get("home") == "unknown", clone)
    keep_sh = {n: (rec / n).read_bytes() for n in ("shoots.json",)}
    sh = json.loads(keep_sh["shoots.json"].decode("utf-8"))
    for x in sh["shoots"]:
        x["folder"] = "Somebody else"
    (rec / "shoots.json").write_text(json.dumps(sh), encoding="utf-8")
    other = ask("out(dict(seen(), queue=[edit_queue.studio_now(r) is not None for r in edit_queue.load()['shoots']]))")
    check("T6: another drive with another backup at that place is still never taken for it, here as in the queue",
          other.get("queue") == [False, False] and other["row"] == [False, False] and other["home"] != "safe" and all(b[1] is not True for b in other["backups"]), other)
    ids(G_PAPA="ID-1")

    # a backup record that can't be read never stops the report
    for what, b in (("empty", b""), ("half a file", keep_sh["shoots.json"][:40]), ("not the right shape", b"[]")):
        (rec / "shoots.json").write_bytes(b)
        got = ask("import report_page\nout([client_note.shoot_names(Path(%r)), report_page.client_notes(Path(%r)) is not None, client_note.due_for(Path(%r), %r)])" % (str(rec), str(rec), str(rec), sids[0]))
        check(f"the report's note part still draws when the shoots' record is {what}", isinstance(got, list) and got[0] == {}, got)
    (rec / "shoots.json").write_bytes(keep_sh["shoots.json"])


def join_kit(top, base):
    """The post kit's numbered list and the reel record, against the real kit.py."""
    w = World(top, base, "join-kit")
    sheet = w.kd / "sheet.json"
    good = sheet.read_bytes()
    ask = """
import kit, kit_ready, design, reel_page, talking_page
a = kit_ready.look(KIT)
st, h = [], Handler()
reel_page.handle_get(h, "/reel-state", "kit=" + quote(KIT.name))
out({"unread": kit.list_unread(KIT), "look": a, "route": [h.code, json.loads(h.body()).get("words")], "line": getattr(kit_ready, "DAMAGED", kit_ready.FAILED), "relist": reel_page.relist_if_changed(KIT)})
"""
    code, text, got = w.py(ask)
    check("ordinary day: a list that reads is ready", bool(got) and got["look"] == {"state": "ready", "words": ""} and got["unread"] is False and got["route"][0] == 200, got or text)
    for what, b in (("empty", b""), ("cut short", good[:len(good) // 2]), ("not a list of photos", b'{"photos": null}')):
        sheet.write_bytes(b)
        code, text, got = w.py(ask)
        check(f"T46: a photo list that is {what}: the page says to tell the Assistant (never 'Try again in a moment'), its own re-list does nothing, and nothing is written",
              bool(got) and "Tell the Assistant" in got["line"] and got["relist"] is False and got["unread"] is True and got["look"] == {"state": "failed", "words": got["line"]} and got["route"] == [404, got["line"]] and sheet.read_bytes() == b, got or text)
        for name, args in (("reel_page.py", ["open"]), ("design.py", ["open"]), ("talking_page.py", ["open"]), ("design.py", ["story-note"])):
            code, text = w.script(name, *args, w.kit.name)
            check(f"T46: {name} {args[0]} stops with the kit's own words, once ({what})",
                  code != 0 and text.count("STOP:") == 1 and "Nothing was renumbered" in text and "couldn't number" not in text and "Traceback" not in text and sheet.read_bytes() == b, (code, text))
    sheet.write_bytes(good)
    # D14, the last look: kit.py picks for a later reel, when the reel record goes bad between its own look and the save
    code, text, got = w.py("""
import reel_page, reels, kit
reel_page.state(KIT)
import subprocess
r = subprocess.run([sys.executable, str(Path(kit.__file__).with_name("reel_page.py")), "reels", KIT.name, "--new"], capture_output=True)
st = reel_page.load(KIT); ids = [v["id"] for v in reels.listed(st, reel_page.REEL_FIRST)]
real = reel_page.sync
def bad(k, *a, **b): raise reel_page.RecordUnreadable(KD / "reel-page.json", damaged=True)
reel_page.sync = bad
try: reel_page.set_assistant_pick(KIT, ids[-1], "1,2,3"); ans = "answered"
except Exception as e: ans = [e.__class__.__name__, reel_page.chat_words(KIT, e) if isinstance(e, reel_page.RecordUnreadable) else str(e)]
reel_page.sync = real
out({"ids": ids, "ans": ans, "said": r.stdout.decode(), "ok": reel_page.set_assistant_pick(KIT, ids[-1], "1,2,3")[0]})
""")
    # v26 drive safety: RecordUnreadable, not a ValueError: kit.py picks then says the way out of a damaged record too (drive_safety_kits_check holds its half)
    check("D14: a pick for a later reel is refused as a record that can't be read, with the way out, and lands on an ordinary day",
          bool(got) and len(got["ids"]) == 2 and got["ans"][0] == "RecordUnreadable" and "can't be read" in got["ans"][1] and "set-aside" in got["ans"][1] and got["ok"] == 3, got or text)


def join_small(top, base):
    """Single post ideas, the older folder button, settings that can't be saved, share folder, a locked original."""
    w = World(top, base, "join-small")
    code, text, got = w.py("""
import json as _j, single_ideas, single_posts
k = single_posts.standing_kit(make=True)
rec = k / ".kit" / "kit.json"; keep = rec.read_bytes()
r = {"made": k.name}
real = single_posts._mended
rec.write_bytes(b""); single_posts._mended = lambda kit: False       # (its own way of writing it again is out of reach today)
r["bad"] = single_ideas.save_batch({"ideas": []})
r["untouched"] = rec.read_bytes() == b""
rec.write_bytes(keep); single_posts._mended = real
r["words"] = single_posts.OUR_WORDS["kit_unread"]
out(r)
""")
    check("single post ideas: when the Single posts kit can't be read, its own words are said, never \"is the photo drive plugged in?\"",
          bool(got) and got["bad"] == [None, got["words"]] and got["untouched"], got or text)

    code, text, got = w.py("""
import types, ast, textwrap, posting_queue, studio_file, posts
src = Path(posting_queue.__file__).read_text(encoding="utf-8")
fn = next(n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.FunctionDef) and n.name == "pick_folder")
env = dict(vars(posting_queue)); exec(textwrap.dedent("\\n".join(src.splitlines()[fn.lineno - 1:fn.end_lineno])), env)
def press():
    got = []; env["pick_folder"](types.SimpleNamespace(answer=got.append)); return got[0]
r = {"fine": press()}
posts.bring = lambda *a, **k: None
r["stopped"] = press()
os.environ["STUDIO_OWN_DISK_FREE_FOR_TESTS"] = "1000"
r["full"] = press(); r["line"] = studio_file.own_disk_full()
out(r)
""", {"STUDIO_PICK_FOLDER_FOR_TESTS": str(base_photos(w))})
    check("ordinary day: the folder button copies the finished photos in", bool(got) and got["fine"]["ok"] is True and got["fine"]["words"].startswith("Copied "), got or text)
    check("T22: when the copy stopped and the computer's own disk is full, that is what it says; any other stop as before",
          bool(got) and got["full"] == {"ok": False, "words": got["line"]} and got["line"] and got["stopped"]["words"].startswith("Something stopped the copy"), got or text)

    sf = w.work / "studio" / "studio.json"
    keep = sf.read_bytes()
    prev = w.work / "studio" / "studio.prev.json"
    keep_prev = prev.read_bytes() if prev.exists() else None
    prev.unlink(missing_ok=True)
    sf.write_bytes(b"{ not settings")
    reel = SCRIPTS.parents[1] / "assistant-make-a-reel" / "scripts" / "reel.py"
    for name, args in (("client_note.py", ["setup", "--tone", "warm"]), (str(reel), ["capcut-ok"])):
        r = subprocess.run([sys.executable, str(SCRIPTS / name), *args], env=w.env(), capture_output=True, timeout=120)
        text = (r.stdout + r.stderr).decode("utf-8", "replace")
        check(f"D3: {Path(name).name} {args[0]} with settings that can't be read stops in plain words and saves nothing over them",
              r.returncode != 0 and "STOP:" in text and "Traceback" not in text and sf.read_bytes() == b"{ not settings", (r.returncode, text))
    code, text, got = w.py("import wrapped, studio_file\nout([wrapped.share_folder(), studio_file.CANT_READ])")
    check("T16: Save this one to share says the settings can't be read, never \"set up first\"", bool(got) and got[0] == [None, got[1]], got or text)
    sf.write_bytes(keep)
    if keep_prev is not None:
        prev.write_bytes(keep_prev)
    r = [w.script("client_note.py", "setup", "--tone", "warm"), subprocess.run([sys.executable, str(reel), "capcut-ok"], env=w.env(), capture_output=True).returncode]
    d = json.loads(sf.read_text(encoding="utf-8"))
    check("ordinary day: both are saved in the settings as before", r[0][0] == 0 and r[1] == 0 and d.get("capcut_music_noted") is True and (d.get("note") or {}).get("tone"), (r, d))

    code, text, got = w.py("""
import stat, reel_page, this_computer
src = WORK / "away" / "Song.wav"; src.parent.mkdir(); src.write_bytes(os.urandom(200_000)); os.utime(src, (1.6e9, 1.6e9))
os.chflags(src, stat.UF_IMMUTABLE)
dest = KIT / "Music" / "Song.wav"; dest.parent.mkdir(exist_ok=True)
r = {}
try: reel_page._copy_over(src, dest, KIT); r["ok"] = True
except Exception as e: r["ok"] = str(e)
r.update(same=dest.is_file() and sha(dest) == sha(src), locked=this_computer.locked_mark(dest) if dest.is_file() else None, source=this_computer.locked_mark(src),
         time=dest.is_file() and int(dest.stat().st_mtime) == 1600000000)
os.chflags(src, 0)
out(r)
""") if MAC else (0, "", None)
    check("T2 (the real copy_times): a locked original comes in as an ordinary copy with its own time, and keeps its lock",
          bool(got) and got == {"ok": True, "same": True, "locked": False, "source": True, "time": True}, got or text)


def base_photos(w):
    """A folder of finished photos outside the Assistant folder, for the folder button."""
    f = w.work / "Exports"
    f.mkdir(exist_ok=True)
    for p in sorted((w.kit / "Photos").iterdir())[:2]:
        shutil.copy(p, f / p.name)
    return f


def join_points(top):
    """A post kit that points at its files (the real kit_points and new_kit_box): a look never reads the files' first
    megabyte, and whatever is about to use one still does."""
    tgt = top / "join-points"
    r = subprocess.run([sys.executable, str(ROOT / "tests" / "fake_kit.py"), str(tgt), "--points", "--photos", "8"], capture_output=True,
                       env=dict(os.environ, STUDIO_NO_WINDOWS_FOR_TESTS="1", PYTHONDONTWRITEBYTECODE="1"), timeout=300)
    said = (r.stdout + r.stderr).decode("utf-8", "replace")
    kit = next((x[5:].strip() for x in said.splitlines() if x.startswith("Kit: ")), None)
    if r.returncode != 0 or not kit:
        return check("N23: the pretend kit that points was made", False, said)
    code = PRELUDE + """
import kit_points, reel_page
nums = [x["n"] for x in json.loads((KD / "sheet.json").read_text())["photos"]]
real, asked = kit_points.check, []
def watch(*a, **k):
    asked.append(k.get("strict", True)); return real(*a, **k)
kit_points.check = watch
r = {"look": reel_page.points_gate(KIT, nums, strict=False), "use": reel_page.points_gate(KIT, nums), "asked": list(asked)}
# the bytes changed at the same size and time (what only the first megabyte can tell)
src = next(q for q in WORK.joinpath("Originals").rglob("*") if q.is_file() and q.suffix.lower() in (".jpg", ".jpeg"))
st = src.stat(); b = bytearray(src.read_bytes()); b[len(b) // 2] ^= 255; src.write_bytes(bytes(b)); os.utime(src, ns=(st.st_atime_ns, st.st_mtime_ns))
kit_points._HEAD_AT.clear()                 # (one make reads each file once; this is a later one)
r["after"] = [reel_page.points_gate(KIT, nums, strict=False), reel_page.points_gate(KIT, nums)]
out(r)
"""
    env = dict(os.environ, STUDIO_HOME=str(tgt / "studio"), STUDIO_NO_WINDOWS_FOR_TESTS="1", STUDIO_DRIVES_FOR_TESTS="[]", T_KIT=kit, T_WORK=str(tgt),
               STUDIO_KIT_POINTS_NO_JOB_FOR_TESTS="1", PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1")
    r = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, timeout=200)
    text = (r.stdout + r.stderr).decode("utf-8", "replace")
    got = next((json.loads(x[5:]) for x in text.splitlines() if x.startswith("JSON:")), None)
    check("ordinary day: every photo of a kit that points passes both a look and a use", bool(got) and got["look"] == "" and got["use"] == "" and got["asked"] == [False, True], got or text)
    check("N23: a file whose bytes changed at the same size and time is stopped before it is used; a look alone reads no file",
          bool(got) and got["after"][0] == "" and got["after"][1] != "", got or text)
    listing = subprocess.run([sys.executable, str(SCRIPTS / "talking_rec.py"), "photos", Path(kit).name], env=env, capture_output=True, timeout=120)
    check("the chat's list of photos for a talking reel still answers for a kit that points", b"Traceback" not in listing.stdout + listing.stderr, (listing.stdout + listing.stderr).decode("utf-8", "replace"))


def join(top, base):
    print("The joined build: this area's calls against the other areas' real code")
    join_backup(top)
    join_kit(top, base)
    join_small(top, base)
    join_points(top)


GROUPS = {"d14": d14, "n35": n35, "n36": n36, "n37": n37, "t14": t14, "n38": n38, "n39": n39, "n40": n40, "n41": n41, "n49": n49, "t6": t6, "t16": t16, "t5": t5, "n8": n8, "t3": t3, "t46": t46, "review": review, "join": join}


def main():
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    if only and only not in GROUPS:
        raise SystemExit("--only takes one of: " + ", ".join(GROUPS))
    if not MAC or not shutil.which("sips"):
        print("SKIP: the pretend post kit is drawn with the Mac's own sips (tests/fake_kit.py); nothing was run.")
        return 0
    real_home = Path.home() / ".studio"
    before = sorted(os.listdir(real_home)) if real_home.is_dir() else None
    top = Path(tempfile.mkdtemp(prefix="hf-media-safety-", dir="/private/tmp"))
    try:
        base = top / "base"
        r = subprocess.run([sys.executable, str(ROOT / "tests" / "fake_kit.py"), str(base), "--photos", "8"], capture_output=True,
                           env=dict(os.environ, STUDIO_NO_WINDOWS_FOR_TESTS="1", PYTHONDONTWRITEBYTECODE="1"), timeout=300)
        if r.returncode != 0:
            print((r.stdout + r.stderr).decode("utf-8", "replace")[-2000:])
            raise SystemExit("the pretend post kit could not be made")
        for name, fn in GROUPS.items():
            if only in (None, name):
                fn(top, base)
    finally:
        shutil.rmtree(top, ignore_errors=True)          # the test's own scratch folder under /private/tmp
    after = sorted(os.listdir(real_home)) if real_home.is_dir() else None
    check("the real ~/.studio lists the same files before and after", before == after, (before, after))
    print(f"\n{'FAILED: ' + str(len(FAILED)) if FAILED else 'OK'}   ({len(SKIPPED)} skipped)")
    for f in FAILED:
        print("  - " + f)
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
