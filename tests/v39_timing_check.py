#!/usr/bin/env python3
"""A reel's timing (Nicole's v39) and what was mended in it. Runs on a Mac and on a PC, with nothing installed: no page
server, no browser, no port.

    python tests/v39_timing_check.py [--work <a scratch folder>] [--only engine|fix|marks|talking|words]

In a scratch folder it makes itself (STUDIO_HOME and HOME point there; nothing else is touched). Every song, photo and
post kit is made here.

  engine   a song that opens with silence makes a reel (photos, clips); a soft opening never keeps the first photo on
           for seconds when there are beats to cut on; a reel that ends on a clip never plays past what they trimmed;
           what Watch your reel is told is what Make makes when photos wait for a longer song.
  fix      timing_fix.py hear, try and keep, as the chat runs them: the shoot by the name the page's line has; the try is
           the reel Make would make (clips, trim, crops); a kept timing works for a trimmed song and for a screen
           recording, is left alone when another song takes the file's name, and goes back with --undo, the version
           before kept; on a Mac a real test video, never over an earlier one, with no ffmpeg; with no way to make a
           video, plain words.
  marks    the Longer and Quicker a photographer set stay when the Assistant picks the same photos in the same order.
  talking  a talking clip's end may reach out to where the next clip begins now, after its start was trimmed.
  words    the instructions say what the timing does now.

Every line says PASS, FAIL or SKIP. Exit 1 only when something FAILED; the scratch folder is then kept.
"""
import argparse
import array
import json
import math
import os
import random
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import wave
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "plugins" / "the-engine" / "skills"
SCRIPTS = SKILLS / "studio-manager" / "scripts"
REEL = SKILLS / "assistant-make-a-reel" / "scripts"
FIX = ROOT / "tests" / "fixtures"
results = []


def check(what, ok, detail=""):
    results.append(bool(ok))
    print(("PASS  " if ok else "FAIL  ") + what + (f"   [{str(detail)[:600]}]" if detail != "" and not ok else ""), flush=True)
    return bool(ok)


def skip(what, why):
    print(f"SKIP  {what}   [{why}]", flush=True)


ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
ap.add_argument("--work", help="a scratch folder for this run (made if missing); else a temporary one")
ap.add_argument("--only", choices=("engine", "fix", "marks", "talking", "words"))
A = ap.parse_args()
if A.work:
    Path(A.work).mkdir(parents=True, exist_ok=True)
work = Path(os.path.realpath(tempfile.mkdtemp(prefix="v39 timing ", dir=A.work)))
(work / "studio").mkdir()
(work / "home").mkdir()
os.environ["STUDIO_HOME"] = str(work / "studio")    # before arrange is imported: it reads STUDIO_HOME then
os.environ["HOME"] = str(work / "home")
os.environ["ASSISTANT_TEST_OPEN"] = "front"
os.environ["ASSISTANT_TEST_CAPCUT"] = "1"
os.environ["STUDIO_NO_WINDOWS_FOR_TESTS"] = "1"
os.environ["FACES_PRETEND"] = os.environ.get("FACES_PRETEND") or "{}"
sys.path.insert(0, str(SCRIPTS))
sys.path.append(str(REEL))
import this_computer  # noqa: E402
import arrange  # noqa: E402
import reel_page  # noqa: E402
import reel  # noqa: E402
import video  # noqa: E402

this_computer.utf8_output()
print(f"This is a {this_computer.COMPUTER}, Python {sys.version.split()[0]}.\n", flush=True)
SR = 22050
VIBES = ("beat", "mixed", "calm", "build")


def song(path, dur, bpm, intro=0.0, soft=None, seed=3):
    """A song of drum hits: `intro` seconds before they begin, silent or (soft) with untimed soft notes."""
    n = int(dur * SR)
    a = [0.0] * n
    rnd = random.Random(seed)

    def hit(t, amp, f):
        i0 = int(t * SR)
        for j in range(int(.12 * SR)):
            if 0 <= i0 + j < n:
                a[i0 + j] += amp * math.exp(-j / (.02 * SR)) * (math.sin(2 * math.pi * f * j / SR) + .4 * rnd.uniform(-1, 1))
    t = 0.0
    while soft and t < intro:
        hit(t, soft, 400)
        t += rnd.uniform(.3, 1.3)
    t, k = intro, 0
    while t < dur:
        hit(t, .9 if k % 4 == 0 else .5, 70 if k % 2 == 0 else 180)
        if k % 4 == 2 and rnd.random() < .4:
            hit(t + 30 / bpm, .3, 300)
        t += 60 / bpm
        k += 1
    s = array.array("h", [int(max(-1, min(1, x)) * 30000) for x in a])
    if sys.byteorder == "big":
        s.byteswap()
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(SR)
        w.writeframes(s.tobytes())
    return path


def photos(n):
    return [{"path": f"/x/p{k:03d}.jpg", "w": 1000, "h": 1500} for k in range(n)]


def clip(sec=3.5, src=0.0, length=8.0, name="c"):
    return {"kind": "clip", "path": f"/x/{name}.mov", "src": src, "seconds": sec, "length": length, "w": 1080, "h": 1920}


def plan(items, s, vibe="beat"):
    return reel.plan_reel([dict(x) for x in items], str(s), vibe, 0.0, False, None, 0)


# ---------- engine ----------

def engine():
    d = work / "songs"
    d.mkdir()
    bad = []
    for quiet, sets in ((5, {"a clip and 10 photos": [clip()] + photos(10), "3 clips": [clip(3, name="a"), clip(2.2, name="b"), clip(4, name="d")]}),
                        (10, {"1 photo": photos(1), "10 photos": photos(10), "40 photos": photos(40)})):
        s = song(d / f"silence{quiet}.wav", 60, 120, intro=quiet)
        for what, items in sets.items():
            for v in VIBES:
                p, f = plan(items, s, v)
                if p is None or len(p) != len(items):
                    bad.append((quiet, what, v, f.get("problem") if p is None else len(p)))
    check("a song that opens with 5 or 10 seconds of silence makes a reel, whole, in every vibe", not bad, bad)

    for bpm in (121, 136):
        p, f = plan(photos(10), song(d / f"soft{bpm}.wav", 50, bpm, intro=8, soft=.06, seed=bpm))
        check(f"a soft opening ({bpm} BPM): the first photo is not kept on for seconds (3 at most)", p is not None and p[0]["dur"] <= 3.0,
              p and [x["dur"] for x in p])

    bad = []
    for k in range(14):
        r = random.Random(k)
        s = song(d / f"short{k}.wav", round(r.uniform(9, 14.7), 1), r.randint(80, 145), seed=k)
        items = []
        for q in range(4):
            sec = round(r.uniform(1.2, 3.5), 2)
            items.append(clip(sec, 0.0, sec if q == 3 and k % 2 else sec + 4, "abcd"[q]))
        p, f = plan(items, s)
        if p is None:
            bad.append((k, f.get("problem")))
        elif p[-1]["dur"] > items[-1]["seconds"] + 0.2 + 1 / 30:
            bad.append((k, "the last clip plays %.2f s of its %.2f" % (p[-1]["dur"], items[-1]["seconds"])))
    check("a reel of clips on a short song: never stopped, and the last clip never past where they trimmed it (14 reels)", not bad, bad)

    folder = work / "few"
    folder.mkdir()
    for n in range(1, 9):
        png(folder / f"p{n}.png", (n * 20, 90, 200 - n * 20))
    cj, st = work / "few-clips.json", work / "few-status.json"
    cj.write_text(json.dumps([{"path": str(work / "a.mov"), "src": 0.0, "seconds": 1.5, "w": 1080, "h": 1920, "length": 20.0},
                              {"path": str(work / "b.mov"), "src": 2.0, "seconds": 2.0, "w": 1080, "h": 1920, "length": 20.0}]), encoding="utf-8")
    r = subprocess.run([sys.executable, str(REEL / "reel.py"), "make", "--dry-run", "--folder", str(folder), "--shoot", "Few", "--picks", "c1,1,2,3,4,5,6,7,8,c2",
                        "--song", str(song(d / "six.wav", 6, 120)), "--clips", str(cj), "--status", str(st), "--work", str(work / "few-work")],
                       capture_output=True, encoding="utf-8", errors="replace", timeout=180)
    got = json.loads(st.read_text(encoding="utf-8")) if st.is_file() else {}
    made = json.loads((work / "few-work" / "reel.json").read_text(encoding="utf-8"))["plan"]["photos"] if got.get("ok") else []
    told = [(p["kind"], p.get("c") or p.get("n")) for p in got.get("pieces") or []]
    real = [("clip", 1 if Path(x["path"]).stem == "a" else 2) if x["path"].endswith(".mov") else ("photo", int(Path(x["path"]).stem[1:])) for x in made]
    check("photos that wait for a longer song: Watch your reel is told exactly what Make makes, the closing clip too",
          r.returncode == 0 and len(real) < 10 and real[-1:] == [("clip", 2)] and told == real, (told, real, r.stdout[-300:]))


# ---------- the post kit ----------

KIT = "2026-12-01 Golden hour"


def png(path, rgb, w=180, h=270):
    """A real picture, one colour with a darker top third (which way up it is can be told), written with no add-on."""
    rows = b"".join(b"\x00" + bytes(x // 3 if y < h // 3 else x for x in rgb) * w for y in range(h))

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


COLOURS = [(220, 40, 40), (40, 200, 60), (40, 60, 220), (230, 220, 50), (200, 50, 200), (50, 210, 210), (240, 140, 40), (240, 240, 240)]


def make_kit():
    home = work / "The Assistant"
    r = subprocess.run([sys.executable, str(SCRIPTS / "posts.py"), "setup", "--home", str(home)], capture_output=True, encoding="utf-8", errors="replace")
    check("(a pretend Assistant folder is set up)", r.returncode == 0, (r.stdout + r.stderr)[-300:])
    kit = home / "Your Content" / KIT
    for x in ("Photos", ".kit", "Music", "Footage"):
        (kit / x).mkdir(parents=True)
    rows = []
    for n in range(1, 9):
        f = kit / "Photos" / ("p-%d.png" % n)
        png(f, COLOURS[n - 1])
        rows.append({"n": n, "file": "/a/place/it/was/p-%d.png" % n, "w": 180, "h": 270, "way": "tall"})   # the kit has moved since
    (kit / ".kit" / "kit.json").write_text(json.dumps({"name": "Golden hour", "date": "2026-12-01", "folder": KIT, "source": "drop",
                                                       "photos": [f"p-{n}.png" for n in range(1, 9)]}), encoding="utf-8")
    (kit / ".kit" / "sheet.json").write_text(json.dumps({"folder": str(kit / "Photos"), "photos": rows}), encoding="utf-8")
    return kit


def save(kit, **fields):
    st = reel_page.state(kit)
    code, j = reel_page.save_from_page({"kit": KIT, "stamp": st["stamp"], "base": st["rev"], "page": "0" * 16, "saved": fields})
    if code != 200:
        check("(the reel's choices saved)", False, (code, j, fields))


def sid(kit, name):
    return next((x["id"] for x in reel_page.list_songs(kit) if x["name"] == name), None)


def preview(kit, **more):
    """What Watch your reel plays: (each piece's length, the answer)."""
    st = reel_page.state(kit)
    sv = st["saved"]
    b = {"kit": KIT, "stamp": st["stamp"], "picks": sv["picks"], "song": sv["song"], "vibe": sv["vibe"], "variation": 0}
    b.update(more)
    code, j = reel_page.preview_from_page(b)
    return [round(p["dur"], 2) for p in j.get("pieces") or []], (code, j)


def fix_cmd(*args, **env):
    r = subprocess.run([sys.executable, str(REEL / "timing_fix.py"), *args], capture_output=True, encoding="utf-8", errors="replace",
                       env=dict(os.environ, **env), timeout=400)
    return r.returncode, r.stdout + r.stderr


def files(kit):
    return sorted(str(p.relative_to(kit)) for p in kit.rglob("*") if p.is_file() and "timing" in str(p.relative_to(kit)).lower())


def steady(durs, per):
    """Every photo but the last is a whole number of beats this long (a frame either way)."""
    return bool(durs) and all(abs(x / per - round(x / per)) * per <= 0.045 for x in durs[:-1])


NO_VIDEO = {"ASSISTANT_NO_FFMPEG": "1", video.NO_AV: "1"}


def fix(kit):
    music = kit / "Music"
    song(music / "My song.wav", 30, 103)
    mine = sid(kit, "My song")
    save(kit, song=mine, vibe="beat", mine=True, picks=[{"n": n, "h": ""} for n in range(1, 9)], timing_ask="It misses right at the start.")
    before, _ = preview(kit)
    check("(a reel of 8 photos on a 103 BPM song plays)", len(before) == 8 and not steady(before, 0.75), before)

    # the shoot by the words the page's own line has; --reel carried through
    for words in ("Golden hour", "golden", KIT):
        rc, out = fix_cmd("hear", words)
        check(f"hear \"{words}\" finds the shoot and reads their note out", rc == 0 and "It misses right at the start." in out and "Traceback" not in out, (rc, out[-300:]))
    rc, out = fix_cmd("hear", "Golden hour", "--reel", "Reel 1")
    check("hear --reel: both lines it prints carry that reel", rc == 0 and out.count('--reel "Reel 1"') == 2, out[-500:])
    rc, out = fix_cmd("hear", "No such shoot")
    check("a shoot that isn't there: plain words", rc != 0 and "STOP" in out and "Traceback" not in out, out[-200:])

    for a in (["--bpm", "0", "--one", "0.5"], ["--bpm", "-90", "--one", "0.5"], ["--bpm", "9000", "--one", "0.5"], ["--bpm", "80", "--one", "900"], ["--bpm", "80", "--one", "-1"]):
        rc, out = fix_cmd("try", "Golden hour", "--name", "A", *a, **NO_VIDEO)
        check("try %s: refused in plain words, nothing written" % " ".join(a), rc != 0 and "STOP" in out and "Traceback" not in out and not files(kit), (rc, out[-200:], files(kit)))

    # no way to make a video at all: never a crash, and how to watch it on the page
    rc, out = fix_cmd("try", "Golden hour", "--name", "A", "--bpm", "80", "--one", "0.5", **NO_VIDEO)
    check("try with no way to make a video: done, and it says how to watch on the page", rc == 0 and "Traceback" not in out and "Watch your reel" in out and " keep " in out, (rc, out[-400:]))
    check("a try changes nothing the page plays", preview(kit)[0] == before, preview(kit)[0])
    rc, out = fix_cmd("keep", "Golden hour", "--name", "B")
    check("keep a version that was never tried: refused", rc != 0 and "STOP" in out, out[-200:])
    rc, out = fix_cmd("keep", "Golden hour", "--name", "A")
    kept, _ = preview(kit)
    check("keep A: the page now cuts this song at 80 BPM (0.75 s a beat)", rc == 0 and steady(kept, 0.75) and kept != before, (rc, out, kept))

    # a trimmed song: counted from where the trim starts
    a = 10.2
    reel_page.save_trim(kit, mine, a, 28.0)
    cut = reel_page.song_for_reel(kit, mine, music / "My song.wav")
    if str(cut) == str(music / "My song.wav"):
        skip("a trimmed song", "this computer can't cut a song")
    else:
        d = reel_page.beats_from(reel_page.song_beats(kit, reel_page.song_by_id(kit, mine)), a, 28.0)
        first = min(t for t in d["time"])
        check("a trimmed song: the kept beats are counted from the trim's start, none before it",
              abs((first / 1000 + a - 0.5) / 0.75 - round((first / 1000 + a - 0.5) / 0.75)) < 0.01 and first < 750 and max(d["time"]) <= 17800, (first, d["time"][-1]))
        trimmed, (code, j) = preview(kit)
        check("...and the page's reel on the trimmed song is cut on them", code == 200 and steady(trimmed[1:], 0.75), trimmed)
        rc, out = fix_cmd("try", "Golden hour", "--name", "B", "--bpm", "60", "--one", "0.4", **NO_VIDEO)
        b = json.loads((kit / ".kit" / "timing-tries" / mine / "B.json").read_text(encoding="utf-8")) if rc == 0 else {}
        check("a try on a trimmed song: --one counts from the trim, and is kept in the whole song's seconds", rc == 0 and abs(b.get("one", 0) - (a + 0.4)) < 0.002, (rc, out[-300:], b.get("one")))
        cuts = [float(x) for x in (re.search(r"Cuts \(song time\): \[([^\]]*)\]", out) or [0, ""])[1].split(",") if x.strip()]
        fix_cmd("keep", "Golden hour", "--name", "B")
        durs, (code, j) = preview(kit)
        at = [round(p["start"] + j["song"]["from"], 2) for p in j.get("pieces") or []][1:]
        check("...the cuts it printed are the cuts the page plays once it is kept", cuts and len(cuts) == len(at) and all(abs(x - y) < 0.02 for x, y in zip(cuts, at)), (cuts, at))
        rc, out = fix_cmd("try", "Golden hour", "--name", "C", "--bpm", "20", "--one", "0.1", **NO_VIDEO)
        rc2 = fix_cmd("keep", "Golden hour", "--name", "C")[0]
        durs, _ = preview(kit)
        check("a slow count on a short trimmed song (6 beats) really is used, not quietly left out", rc == 0 and rc2 == 0 and any(x >= 1.4 for x in durs[:-1]), (out[-200:], durs))
        fix_cmd("keep", "Golden hour", "--name", "A")
        reel_page.save_trim(kit, mine)

    # another song under the same file name
    old = (music / "My song.wav").read_bytes()
    song(music / "My song.wav", 31, 120, seed=9)
    other, _ = preview(kit)
    check("another song saved under that name: the old song's timing is left alone", not steady(other, 0.75), other)
    (music / "My song.wav").write_bytes(old)
    check("...and the first song back again: its timing too", steady(preview(kit)[0], 0.75), preview(kit)[0])

    p = reel_page.song_beats_path(kit, mine)
    was = p.read_bytes()
    rc, out = fix_cmd("keep", "Golden hour", "--undo")
    check("keep --undo: the song as it was heard, the timing before kept beside it", rc == 0 and preview(kit)[0] == before and not p.exists()
          and p.with_name(mine + ".prev.json").read_bytes() == was, (rc, out, preview(kit)[0], files(kit)))
    check("--undo twice is harmless", fix_cmd("keep", "Golden hour", "--undo")[0] == 0 and p.with_name(mine + ".prev.json").read_bytes() == was)
    (p.parent / "My song.wav.json").write_bytes(was)        # kept by file name, as Nicole's own copy kept it
    check("a timing kept by the song's file name (Nicole's own copy) is still used", steady(preview(kit)[0], 0.75), preview(kit)[0])
    fix_cmd("keep", "Golden hour", "--undo")
    check("...and --undo takes it off", preview(kit)[0] == before, preview(kit)[0])

    # a screen recording: the page's song is the video, the reel plays its sound
    rec = music / "Screen rec.mov"
    rec.write_bytes((FIX / "click-100bpm.m4a").read_bytes())
    rid = sid(kit, "Screen rec")
    save(kit, song=rid)
    durs, (code, j) = preview(kit)
    if code != 200 or not durs:
        skip("a screen recording", "this computer can't take the sound out of a video: " + str(j.get("problem") or j.get("words")))
    else:
        rc, out = fix_cmd("try", "Golden hour", "--name", "A", "--bpm", "75", "--one", "0.3", **NO_VIDEO)
        rc2, out2 = fix_cmd("keep", "Golden hour", "--name", "A")
        now, _ = preview(kit)
        check("a screen recording: a kept timing is really used", rc == 0 and rc2 == 0 and now != durs and steady(now[1:], 0.8), (durs, now, out[-200:]))
    save(kit, song=mine)
    with_video(kit, before)
    with_clips(kit)


def with_video(kit, before):
    """On a Mac: the test version really is a video, with no ffmpeg anywhere."""
    if not video.avfoundation_here():
        skip("a real test video", "only a Mac makes one with nothing installed")
        return
    bare = {"ASSISTANT_NO_FFMPEG": "1", "PATH": "/usr/bin:/bin:/usr/sbin:/sbin"}
    rc, out = fix_cmd("try", "Golden hour", "--name", "A", "--bpm", "80", "--one", "0.5", **bare)
    tests = kit / "Reels" / "Timing tests"
    made = sorted(x.name for x in tests.iterdir()) if tests.is_dir() else []
    check("try on a Mac with no ffmpeg: a test video in Reels / Timing tests", rc == 0 and made == ["Reel 1 - timing A.mp4"], (rc, out[-400:], made))
    if not made:
        return
    f = video.facts(tests / made[0])
    fix_cmd("keep", "Golden hour", "--name", "A")
    durs, (code, j) = preview(kit)
    check("...1080 x 1920, with sound, exactly as long as the reel", (f["w"], f["h"]) == (1080, 1920) and f["has_audio"] and abs(f["length"] - sum(p["dur"] for p in j["pieces"])) < 0.05,
          (f, sum(durs)))
    at = []
    for p in j["pieces"]:                                   # just after each cut, and just before the next
        at += [(p["start"] + 0.02, p["n"]), (p["start"] + p["dur"] - 0.05, p["n"])]
    end = j["pieces"][-1]
    at[-1] = (end["start"] + end["dur"] - 0.15, end["n"])   # an older macOS gives no still from a video's last two frames
    into = work / "stills"
    into.mkdir()
    got = video.stills(tests / made[0], [t for t, _ in at], into, name="look", edge=320)
    seen = colours(into, got)
    want = [COLOURS[n - 1] for _, n in at]
    ok = len(seen) == len(want) and all(sum(abs(x - y) for x, y in zip(s, w)) < 120 for s, w in zip(seen, want))
    check("...every photo is on screen from its cut to the next one, the right way up (its colour at the bottom)", ok, (list(zip([n for _, n in at], seen)), [x for x in (got or {}).get("stills") or [] if x.get("error")], f))
    h = (tests / made[0]).read_bytes()
    rc, out = fix_cmd("try", "Golden hour", "--name", "A", "--bpm", "80", "--one", "0.9", **bare)
    made = sorted(x.name for x in tests.iterdir())
    check("the same letter tried again: a new video beside the first, the first untouched, nothing left behind",
          rc == 0 and made == ["Reel 1 - timing A 2.mp4", "Reel 1 - timing A.mp4"] and (tests / "Reel 1 - timing A.mp4").read_bytes() == h
          and not [x for x in (kit / ".kit" / "timing-work").iterdir() if x.name.startswith(".")], (made, out[-200:]))
    fix_cmd("keep", "Golden hour", "--undo")
    check("(and the page is as it was)", preview(kit)[0] == before)


def colours(folder, got):
    """The colour low in each still, read with the Mac's own sips (a BMP, in plain Python)."""
    out = []
    for f in sorted(x for x in folder.rglob("*.jpg")):
        b = f.with_suffix(".bmp")
        subprocess.run(["sips", "-s", "format", "bmp", "-z", "16", "9", str(f), "--out", str(b)], capture_output=True)  # pc-ok: a Mac only
        d = b.read_bytes()
        off, w, h, bits = struct.unpack("<I", d[10:14])[0], struct.unpack("<i", d[18:22])[0], struct.unpack("<i", d[22:26])[0], struct.unpack("<H", d[28:30])[0]
        row = ((w * bits + 31) // 32) * 4
        y = 2 if h > 0 else abs(h) - 3                      # near the bottom
        i = off + y * row + (w // 2) * (bits // 8)
        out.append((d[i + 2], d[i + 1], d[i]))
    return out


def with_clips(kit):
    """A Behind the scenes reel: the try has its clips."""
    shutil.copyfile(FIX / "loud-tone-3s.mp4", kit / "Footage" / "clip.mp4")
    p = kit / ".kit" / "reel-page.json"
    rec = json.loads(p.read_text(encoding="utf-8"))
    rec["moments"] = [{"id": "m1-aaaaaa", "video": "Footage/clip.mp4", "start": 0.0, "end": 2.0, "label": "One", "photo": None, "keep": True}]
    rec["saved"].update(footage=True, style="first", kind="bts", sel={"first": ["m1-aaaaaa"]})
    p.write_text(json.dumps(rec), encoding="utf-8")
    rc, out = fix_cmd("try", "Golden hour", "--name", "B", "--bpm", "80", "--one", "0.5", **NO_VIDEO)
    n = len((re.search(r"Cuts \(song time\): \[([^\]]*)\]", out) or [0, ""])[1].split(","))
    check("a Behind the scenes reel: its clip is in the test version, with the 8 photos", rc == 0 and n == 8, (rc, n, out[-300:]))
    if video.avfoundation_here():
        rc, out = fix_cmd("try", "Golden hour", "--name", "B", "--bpm", "80", "--one", "0.5", ASSISTANT_NO_FFMPEG="1")
        v = kit / "Reels" / "Timing tests" / "Reel 1 - timing B.mp4"
        check("...and in its video", rc == 0 and v.is_file() and video.facts(v)["w"] == 1080, (rc, out[-300:]))


# ---------- marks ----------

def order(kit):
    return reel_page.current_picks(kit)


def picks(kit, text):
    r = subprocess.run([sys.executable, str(SCRIPTS / "kit.py"), "picks", str(kit), "--reel", text], capture_output=True, encoding="utf-8", errors="replace")
    return r.returncode, r.stdout + r.stderr


def marks(kit):
    rc, out = picks(kit, "1,2,3,4,5,6")
    check("(the Assistant picks six)", rc == 0 and order(kit) == "1,2,3,4,5,6", (out, order(kit)))
    save(kit, mine=False, picks=[{"n": n, "h": {2: "+", 5: "-"}.get(n, "")} for n in range(1, 7)])
    check("(they press Longer on 2 and Quicker on 5)", order(kit) == "1,2+,3,4,5-,6", order(kit))
    picks(kit, "1,2,3,4,5,6")
    check("the same pick again: their Longer and Quicker stay", order(kit) == "1,2+,3,4,5-,6", order(kit))
    picks(kit, "1+,2,3-,4,5,6")
    check("the same photos picked again with the Assistant's own marks: theirs still stay", order(kit) == "1,2+,3,4,5-,6", order(kit))
    picks(kit, "6,5,4,3,2,1")
    check("another order: the Assistant's pick", order(kit) == "6,5,4,3,2,1", order(kit))
    picks(kit, "6+,5,4-,3,2,1")
    check("fresh marks on a pick they never touched are taken", order(kit) == "6+,5,4-,3,2,1", order(kit))
    theirs = [{"n": n, "h": {2: "+", 5: "-"}.get(n, "")} for n in range(1, 7)]
    save(kit, mine=True, picks=theirs, mine_picks=theirs)
    picks(kit, "1,2,3,4,5,6")
    sv = reel_page.load(kit)["saved"]
    check("on I'll drag them in myself the same photos picked: the pick shows, and their own order waits behind that button, marks and all (as reel-page.md says)",
          order(kit) == "1,2,3,4,5,6" and sv.get("mine") is False and sv.get("mine_picks") == theirs, (order(kit), sv))
    r = subprocess.run([sys.executable, str(SCRIPTS / "reel_page.py"), "reels", str(kit), "--new", "--name", "Second"], capture_output=True, encoding="utf-8", errors="replace")
    vid = next((v["id"] for v in reel_page.state(kit)["versions"] if v["name"] == "Second"), None)
    reel_page.set_assistant_pick(kit, vid, "3,2,1")
    with arrange.locked(reel_page.lock_path(kit)):
        rec = reel_page.load(kit)
        with reel_page.reels.turned(rec, vid, reel_page.REEL_LIVE, reel_page.REEL_FIRST):
            rec["saved"] = dict(rec.get("saved") or {}, mine=False, picks=[{"n": 3, "h": "+"}, {"n": 2, "h": ""}, {"n": 1, "h": ""}])
        reel_page.save(kit, rec)
    reel_page.set_assistant_pick(kit, vid, "3,2,1")
    check("a shoot's second reel: the same", reel_page.current_picks(kit, vid) == "3+,2,1", (reel_page.current_picks(kit, vid), r.stdout))


# ---------- the talking reel's ends by time ----------

def sound(ps, least=0.05, own=None):
    """Are these pieces a reel that can play: none shorter than `least` (or its own in `own`), none into the one before, each after the last."""
    return bool(ps) and all(p["to"] - p["from"] >= (own[p["words"][0]] if own else least) - 1e-6 and p["dur"] > 0 for p in ps) \
        and all(x["to"] <= y["from"] + 1e-6 and x["at"] < y["at"] for x, y in zip(ps, ps[1:]))


def talking_ends():
    import talking
    ws = [{"w": w, "start": a, "end": b} for w, a, b in (("One", 0.2, 0.6), ("two.", 0.6, 1.0), ("Three", 1.0, 1.6), ("four.", 1.6, 2.0))]
    rec = {"words": ws, "sentences": [[0, 1], [2, 3]], "info": {"dur": 3.0}}
    two = [(p["from"], p["to"]) for p in talking.pieces(rec)]
    meet = two[0][1]
    check("(two clips that meet)", len(two) == 2 and meet == two[1][0], two)
    after = [(p["from"], p["to"]) for p in talking.pieces(dict(rec, edges=[{"w": 2, "side": "a", "t": meet + 0.3}]))]
    check("the second clip's start trimmed by 0.3 s", after == [(two[0][0], meet), (round(meet + 0.3, 3), two[1][1])], after)
    roll = [(p["from"], p["to"]) for p in talking.pieces(dict(rec, edges=[{"w": 2, "side": "a", "t": meet + 0.3}, {"w": 1, "side": "b", "t": meet + 0.25}]))]
    check("then the first clip's end dragged out into that room stays where it was let go", roll[0][1] == round(meet + 0.25, 3) and roll[1][0] == round(meet + 0.3, 3), roll)
    over = [(p["from"], p["to"]) for p in talking.pieces(dict(rec, edges=[{"w": 2, "side": "a", "t": meet + 0.3}, {"w": 1, "side": "b", "t": meet + 0.5}]))]
    check("... and never into the second clip (no moment plays twice)", over[0][1] <= over[1][0], over)
    alone = [(p["from"], p["to"]) for p in talking.pieces(dict(rec, edges=[{"w": 1, "side": "b", "t": meet + 0.25}]))]
    check("... nor past where the second clip begins when its start was never moved", alone == two, alone)

    # a clip whose trimmed start no longer fits it (a split, a photo, a zoom or a cut made it shorter): it goes back
    # to its own ends, and the clip before it with it, so no word they kept is squeezed out of the reel
    ws = [{"w": w, "start": a, "end": b} for w, a, b in (("Hello", 4.0, 4.4), ("there.", 4.4, 4.9), ("So", 5.0, 5.6), ("yes", 5.6, 6.2), ("ok.", 6.2, 6.6))]
    rec = {"words": ws, "sentences": [[0, 1], [2, 4]], "info": {"dur": 8.0}, "tight": True, "quiet": [[5.30, 5.60]]}
    moved = [{"w": 2, "side": "a", "t": 5.50}, {"w": 1, "side": "b", "t": 5.48}]
    ps = talking.pieces(dict(rec, edges=moved))
    check("(the two ends moved: each where it was let go)", [(p["from"], p["to"]) for p in ps][:1] == [(3.92, 5.48)] and ps[1]["from"] == 5.5, ps)
    for what, more in (("Split before the next word", {"splits": [3]}), ("a photo over the words after it", {"shots": [{"a": 3, "b": 4, "ns": [1], "spot": "full"}]}),
                       ("a zoom over them", {"zooms": [{"a": 3, "b": 4, "kind": "punch"}]}), ("those words cut", {"cut": [[3, 4]]})):
        ps, own = talking.pieces(dict(rec, edges=moved, **more)), talking.pieces(dict(rec, **more))
        check(f"then {what}: the word left alone still plays whole", sound(ps) and [(p["from"], p["to"]) for p in ps] == [(p["from"], p["to"]) for p in own], ps)
    rnd, bad = random.Random(39), None
    for _ in range(4000):
        n, t, ws = rnd.randint(2, 8), rnd.random(), []
        for _i in range(n):
            e = t + rnd.uniform(0.12, 0.8)
            ws.append({"w": "w", "start": round(t, 3), "end": round(e, 3)})
            t = e + rnd.choice((0, 0, 0.1, 0.4, 1.5))
        quiet = [[round(rnd.uniform(w["start"], w["end"]), 3), w["end"]] for w in ws if rnd.random() < 0.5]   # stretched tails
        quiet = [q for q in quiet if q[1] > q[0]]
        at = sorted({0, *(rnd.randrange(n) for _i in range(2))})
        rec = {"words": ws, "sentences": [[a, b - 1] for a, b in zip(at, at[1:] + [n])], "info": {"dur": round(t + 0.5, 3)}, "quiet": quiet, "tight": rnd.random() < 0.6,
               "splits": [rnd.randrange(n) for _i in range(2)], "cut": [[rnd.randrange(n)] * 2] if rnd.random() < 0.5 else [], "edges": []}
        if not sound(talking.pieces(rec), 0.0):
            continue                                        # only what the moved ends themselves could break
        own = {p["words"][0]: p for p in talking.pieces(rec)}
        for _i in range(3):                                 # a start moved, and the end before it moved up to it
            w = rnd.randrange(n)
            m = max(0.0, rnd.choice((ws[w]["start"], ws[w]["end"])) + rnd.uniform(-0.4, 0.2))
            rec["edges"] += [{"w": w, "side": "a", "t": round(m, 3)}, {"w": rnd.choice((w, max(0, w - 1))), "side": "b", "t": round(max(0.0, m + rnd.uniform(-0.1, 0.1)), 3)}]
        ps = talking.pieces(rec)
        if not sound(ps, 0.0, {p["words"][0]: min(0.05, own[p["words"][0]]["to"] - own[p["words"][0]]["from"]) for p in ps}):
            bad = bad or (rec, ps)
    check("4,000 made-up talks with ends moved every way: no clip under 0.05 s, none plays a moment twice, all in order", bad is None, bad)


# ---------- words ----------

def words():
    def read(*p):
        return SKILLS.joinpath(*p).read_text(encoding="utf-8")
    sv, sk, rp = read("assistant-make-a-reel", "song-and-vibe.md"), read("assistant-make-a-reel", "SKILL.md"), read("studio-manager", "parts", "reel-page.md")
    for name, t in (("song-and-vibe.md", sv), ("the reel skill", sk), ("reel-page.md", rp)):
        check(f"{name}: no start after a silence any more, and Trim named where it was", "under 40 seconds" not in t and "last silent gap" not in t)
        check(f"{name}: nothing says nothing is left out, or that the last photo gets two beats", "nothing is left out" not in t.lower() and "last photo always" not in t)
    check("reel-page.md: their own marks stay only on Let the Assistant choose; on I'll drag them in myself theirs wait",
          "marks and all, when the reel is on Let the Assistant choose (on I'll drag them in myself, yours shows and theirs waits" in rp)
    check("the reel skill's own rule no longer stops at one look at the sheet", "One look at the sheet" not in sk)
    check("the reel skill no longer says no half-beat cuts ever", "No half-beat cuts" not in sk)
    core = read("studio-manager", "SKILL.md")
    check("the reel skill and the core both say what to do with \"Fix the timing on my reel\", and for which reel",
          all(re.search(r'timing_fix\.py hear "<(kit|shoot)>" \[--reel "', t) for t in (sk, core)))
    src = (REEL / "timing_fix.py").read_text(encoding="utf-8")
    check("timing_fix.py never reaches for a bare ffmpeg", '["ffmpeg"' not in src and "_ffmpegs()" in src)


def part(name, fn):
    if A.only in (None, name):
        print(f"\n== {name}", flush=True)
        fn()


part("engine", engine)
if A.only in (None, "fix", "marks"):
    the_kit = make_kit()
    part("marks", lambda: marks(the_kit))
    if A.only is None:
        reel_page.version_from_page({"kit": KIT, "op": "switch", "id": "v1"})
        shutil.rmtree(the_kit / ".kit" / "reels", ignore_errors=True)
        (the_kit / ".kit" / "reel-page.json").unlink()
    part("fix", lambda: fix(the_kit))
part("talking", talking_ends)
part("words", words)
bad = results.count(False)
print(f"\n{len(results) - bad} of {len(results)} passed.")
if bad:
    print(f"The scratch folder is kept: {work}")
else:
    shutil.rmtree(work, ignore_errors=True)
sys.exit(1 if bad else 0)
