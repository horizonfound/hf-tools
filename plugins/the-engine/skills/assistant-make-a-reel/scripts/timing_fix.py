#!/usr/bin/env python3
"""Round 26: "Fix the timing on my reel for <shoot>[, <reel>][, and follow my note]". Hear the song again, make up to
three test versions they can watch, and keep the one they pick for that song in that shoot.

    python3 timing_fix.py hear "<kit>" [--reel "<name>"]
        the reel's song as the reel engine hears it (tempo, meter, where the bars start, a count-in), the steadiest
        pulses that fit its sounds (each with where its beat 1 falls), their timing note, and whether a timing is kept
    python3 timing_fix.py try "<kit>" [--reel "<name>"] --name A --bpm 150 --one 1.6 [--meter 4] [--vibe beat]
                             [--variation N] [--song-start S]
        a steady beat at that tempo with a bar starting at --one seconds (earlier bars counted back from it), the
        reel planned on it exactly as Make my reel plans (its clips, trim, crops and mix), and a test video in the
        shoot's Reels / Timing tests folder ("<reel> - timing A.mp4", never over an earlier one), made by the Mac's own
        video engine. Prints the cut times. A computer that can't make the video says how to watch on the page.
    python3 timing_fix.py keep "<kit>" [--reel "<name>"] --name A      the one they picked: from now on the page's
        preview and Make my reel cut this song on it, in this shoot only
    python3 timing_fix.py keep "<kit>" [--reel "<name>"] --undo        back to the song as the engine hears it

A trimmed song's times count from its trim's start, here and in --one. The kept beat list is the reel page's
(<kit>/.kit/song-beats/<song id>.json, the whole song's seconds: reel_page.song_beats); the tries are in
<kit>/.kit/timing-tries/. Nothing else changes. Exit codes: 0 done, 1 a problem.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "studio-manager" / "scripts"))
import beats_lite  # noqa: E402
import timing  # noqa: E402

FPS = 30
TRIES = 3
TESTS = "Timing tests"             # <shoot>/Reels/Timing tests
WORK = "timing-work"               # the plan's own working folder, in the kit's hidden one
PLAN_LIMIT, VIDEO_LIMIT = 120, 600     # seconds
BPM_LEAST, BPM_MOST = 20, 300


def _reel(kit_words, reel):
    import reel_page as rp
    kit = rp.kit_mod.find_kit(kit_words)               # ours (v39 fix): a few words or the shown name, as the page's line has it
    vid = None
    if reel:
        vid, why = rp.which_reel(kit, reel)
        if vid is None:
            sys.exit(f"STOP: {why} Nothing was changed.")
    try:
        st = rp.state(kit, vid)
    except rp.RecordUnreadable as e:                   # v26 drive safety (D14, review)
        sys.exit("STOP: " + rp.chat_words(kit, e))
    if st is None:
        sys.exit("STOP: couldn't read this shoot's reel. Nothing was changed.")
    saved = st["saved"] or {}
    s = rp.song_by_id(kit, saved.get("song")) if saved.get("song") else None
    if not s:
        sys.exit("STOP: this reel has no song picked on the page, so there's no timing to fix. Nothing was changed.")
    name = rp.reels.name_of({"versions": st["versions"]}, st["current"], rp.REEL_FIRST)
    return kit, vid, st, saved, s, name


def _sound(kit, s):
    """(the whole song's sound, the file the reel really plays: its trimmed part when it has one, where that begins)."""
    import reel_page as rp
    src, why = rp._audio_of(kit, s)
    if src is None:
        sys.exit(f"STOP: {why or 'that song has no sound that can be read.'} Nothing was changed.")
    song = rp.song_for_reel(kit, s["id"], src)
    return src, song, rp._cut_of(kit, s["id"], src, song)[0]


def _length(path):
    a = beats_lite.decode(str(path))[0]
    return len(a) / beats_lite.SR if a is not None else 0.0


def tries_dir(kit, s):
    return kit / ".kit" / "timing-tries" / s["id"]


def _who(kit, a):
    return f'"{kit.name}"' + (f' --reel "{a.reel}"' if a.reel else "")


def cmd_hear(a):
    import reel_page as rp
    kit, _, st, saved, s, name = _reel(a.kit, a.reel)
    _, song, start = _sound(kit, s)
    g, why = timing.song_grid(str(song))
    if g is None:
        sys.exit(f"STOP: couldn't hear {Path(s['path']).name}: {why}")
    ones = [round(g.T[j], 2) for j in range(len(g.T)) if g.P[j] == 1][:4]
    print(f"{name} ({st['short']}): {Path(s['path']).name}" + (", trimmed (every time here counts from where the trim starts)" if start else ""))
    print(f"  Heard now: {g.tempo:g} BPM, {g.meter} beats a bar, bars start at {ones} s"
          + (", counted in one a bar (a slow song in 3)" if getattr(g, "felt", False) else "")
          + (f", a count-in from {g.countin[0]:.2f} s to the song at {g.countin[1]:.2f} s" if getattr(g, "countin", None) else "")
          + (", a steady pulse found from all its sounds" if getattr(g, "steady", False) else ""))
    a_, _ = beats_lite.decode(str(song))
    bands, _ = beats_lite.envelopes(a_)
    ev = beats_lite._onset_events(beats_lite.onset_strength(bands))
    total = sum(v for _, v in ev) or 1.0
    sc = []
    b = beats_lite.PULSE_LO
    while b <= beats_lite.PULSE_HI + 1e-9:
        fit, ph = beats_lite._pulse_score(ev, total, b)
        sc.append((fit, round(b, 1), ph))
        b += beats_lite.PULSE_STEP
    sc.sort(reverse=True)
    shown = []
    for fit, bpm, ph in sc:
        if all(abs(bpm / x - 1) > 0.04 for _, x, _ in shown):
            shown.append((fit, bpm, ph))
        if len(shown) == 4:
            break
    print("  Steadiest pulses in its sounds (fit, tempo, first beat):")
    for fit, bpm, ph in shown:
        print(f"    {fit:.2f}  {bpm:g} BPM, a beat at {ph:.2f} s")
    note = saved.get("timing_ask")
    print("  Their timing note, word for word: " + (note.strip() if isinstance(note, str) and note.strip() else "(none)"))
    d = rp.song_beats(kit, s)
    print("  Kept timing for this song: " + (f"yes ({float(d.get('bpm') or 0):g} BPM, a bar at {float(d.get('one') or 0) - start:g} s)" if d else "none, the engine hears it itself"))
    me = f'python3 "{Path(__file__).resolve()}"'
    print("Next: listen with their note. Make up to 3 test versions that answer it, each changing only what the note points at "
          "(a count-in heard as the song, a tempo at double or half, beat 1 in the wrong place, a song felt in 3):")
    print(f"  {me} try {_who(kit, a)} --name A --bpm <tempo> --one <seconds where a bar's beat 1 falls> [--meter 3]")
    print("Tell them in a line what each version changes and where the videos are (nothing on the page changes yet). On their pick: "
          f"{me} keep {_who(kit, a)} --name <letter> (--undo goes back). It is for this song in this shoot only: never change the "
          "engine for every song from one note (that needs the before/after check across all songs first).")
    return 0


def beat_list(bpm, one, meter, dur):
    per = 60.0 / bpm
    k0 = -int(one / per + 1e-9)                        # the earliest beat at or after 0, counted back from the bar at --one
    times, pos = [], []
    k = k0
    while one + k * per <= dur:
        t = one + k * per
        if t >= 0:
            times.append(int(round(t * 1000)))
            pos.append(k % meter + 1)
        k += 1
    return {"time": times, "value": pos}


def _ask(kit, vid, st, saved, a):
    """The reel as Make my reel would make it, from the reel's saved choices (reel_page.cmd_make): its photos or clips
    in order, its vibe and its song. (ask, None) or (None, why)."""
    import reel_page as rp
    picks = rp.current_picks(kit, vid)
    footage = saved.get("footage") is True
    broll = footage and rp.style_of(saved) == rp.BROLL_STYLE
    if not picks and not broll:
        return None, "this reel has no photos in it yet."
    vibe = a.vibe or (saved.get("vibe") if saved.get("vibe") in rp.VIBES else rp.default_vibe())
    ask = {"picks": picks, "vibe": vibe, "stamp": st["stamp"], "song": saved["song"], "variation": a.variation}
    if len(st["versions"]) > 1:
        ask["reel"] = st["current"]
    if footage:
        with rp.arrange.locked(rp.lock_path(kit)):
            ms = rp.moments_of(rp.as_reel(rp.load(kit), vid or st["current"]))
        clips = rp.chosen_clips(saved, ms)
        if not clips:
            return None, "footage is on for this reel, but no clips are selected on the page."
        ask.update(footage=rp.style_of(saved), clips=clips)
    if a.song_start is not None:
        ask["song_start"] = a.song_start
    return ask, None


def _shots(kit, res):
    """The plan's pieces with the files behind them, for a video: in play order, or None when one can't be told."""
    try:
        files = {x["n"]: x["file"] for x in json.loads((kit / ".kit" / WORK / "photos.json").read_text(encoding="utf-8"))["photos"]}
    except (OSError, ValueError, KeyError, TypeError):
        files = {}
    clips = {c.get("moment"): c for c in res.get("clip_list") or []}
    out = []
    for p in res["pieces"]:
        one = {"kind": p["kind"], "dur": p["dur"]}
        if p["kind"] == "clip":
            c = clips.get(p.get("id"))
            if not c:
                return None
            one.update(path=c["path"], src=p.get("src") or 0)
        else:
            if p.get("n") not in files:
                return None
            fr = p.get("frame") or {}
            one.update(path=files[p["n"]], fill=p.get("fill", True), x=fr.get("x"), y=fr.get("y"), zoom=fr.get("zoom"))
        out.append(one)
    return out


def _ffmpeg_video(shots, out, song, frm, work):
    """The same video where there is no AVFoundation (a PC), only if this computer already has an ffmpeg. True when made."""
    import pictures
    import this_computer
    import sound
    total = sum(x["dur"] for x in shots)
    for exe, _ in sound._ffmpegs():
        with tempfile.TemporaryDirectory(dir=str(work)) as tmp:
            args, chain = [], []
            for k, x in enumerate(shots):
                src, d, n = x["path"], x["dur"], int(round(x["dur"] * FPS))
                zoom, px, py = float(x.get("zoom") or 1), x.get("x"), x.get("y")
                px, py = 0.5 if px is None else px, 0.5 if py is None else py
                if x["kind"] == "photo":
                    src = os.path.join(tmp, "%03d.jpg" % k)          # upright, whatever the camera wrote
                    if not pictures.make_jpeg(Path(x["path"]), Path(src), 3200, 90):
                        return False
                    args += ["-loop", "1", "-framerate", str(FPS), "-t", "%.4f" % d, "-i", src]
                else:
                    args += ["-ss", "%.3f" % x["src"], "-t", "%.4f" % d, "-i", src]
                w, h = int(round(540 * zoom)) * 2, int(round(960 * zoom)) * 2
                chain.append(f"[{k}:v]scale={w}:{h}:force_original_aspect_ratio=increase,crop=1080:1920:(iw-1080)*{px}:(ih-1920)*{py},"
                             f"setsar=1,fps={FPS},tpad=stop_mode=clone:stop_duration={d:.3f},trim=end_frame={n},setpts=PTS-STARTPTS,format=yuv420p[v{k}]")
            part = out.with_name(f".{out.stem}.part-{os.getpid()}.mp4")
            chain.append("".join(f"[v{k}]" for k in range(len(shots))) + f"concat=n={len(shots)}:v=1:a=0[v]")
            chain.append(f"[{len(shots)}:a]afade=t=out:st={max(0, total - 0.5):.3f}:d=0.5[a]")
            try:
                r = subprocess.run([exe, "-y", "-loglevel", "error", *args, "-ss", f"{frm:.3f}", "-t", f"{total:.3f}", "-i", str(song),
                                    "-filter_complex", ";".join(chain), "-map", "[v]", "-map", "[a]", "-t", f"{total:.3f}", "-c:v", "libx264",
                                    "-preset", "veryfast", "-crf", "20", "-c:a", "aac", "-b:a", "192k", str(part)], capture_output=True, timeout=600)
                if r.returncode == 0 and part.is_file() and this_computer.rename_new(str(part), str(out)):
                    return True
            except (OSError, subprocess.SubprocessError):
                pass
            finally:
                try:
                    part.unlink()                       # our own half-made file
                except OSError:
                    pass
    return False


def _video(kit, name, letter, res):
    """The test version as a video in the shoot's Reels / Timing tests, under a free name (never over one). Its path, or
    None when this computer can't make it."""
    import reel_page as rp
    import video
    shots = _shots(kit, res)
    folder = rp.reels_dir(kit) / TESTS
    if not shots or not res.get("song_file") or not rp.reels_ok(kit) or folder.is_symlink():
        return None
    stem = " ".join(re.sub(r'[/\\:*?"<>|\x00-\x1f]+', " ", name).split()).strip(". ") or "Reel"
    stem = f"{stem[:60].strip()} - timing {letter}"
    frm = float((res.get("song") or {}).get("from") or 0.0)
    work = kit / ".kit" / WORK
    try:
        folder.mkdir(parents=True, exist_ok=True)
        there = {x.name.lower() for x in folder.iterdir()}
    except OSError:
        return None
    k = 1
    while (stem if k == 1 else f"{stem} {k}").lower() + ".mp4" in there:
        k += 1
    out = folder / ((stem if k == 1 else f"{stem} {k}") + ".mp4")
    if video.avfoundation_here():
        r = video.render_reel(shots, out, res["song_file"], frm, timeout=VIDEO_LIMIT, work=work)
        if r.get("ok") and r.get("placed"):
            return out
        rp.arrange.log(f"timing_fix: the test video could not be made: {r.get('state')} {str(r.get('detail') or '')[:200]}")
        return None
    return out if _ffmpeg_video(shots, out, res["song_file"], frm, work) else None


def cmd_try(a):
    import reel_page as rp
    kit, vid, st, saved, s, name = _reel(a.kit, a.reel)
    folder = tries_dir(kit, s)
    have = sorted(p.stem for p in folder.glob("*.json")) if folder.is_dir() else []
    if a.name not in have and len(have) >= TRIES:
        sys.exit(f"STOP: there are already {TRIES} test versions ({', '.join(have)}). Use one of their names again, "
                 f"or ask which lands first. Nothing was changed.")
    if not BPM_LEAST <= a.bpm <= BPM_MOST:
        sys.exit(f"STOP: --bpm is the song's tempo, from {BPM_LEAST} to {BPM_MOST} beats a minute. Nothing was changed.")
    src, song, start = _sound(kit, s)
    whole, length = _length(src), _length(song)
    if not 0 <= a.one < max(length, 0.01):
        sys.exit(f"STOP: --one is a moment in the song, from 0 to {length:.1f} seconds. Nothing was changed.")
    beats = dict(beat_list(a.bpm, a.one + start, a.meter, whole), bpm=a.bpm, one=round(a.one + start, 3), meter=a.meter)
    if len(rp.beats_from(beats, start, start + length)["time"]) < rp.BEATS_LEAST:
        sys.exit(f"STOP: at {a.bpm:g} beats a minute this song has too few beats to cut on. Nothing was changed.")
    ask, why = _ask(kit, vid, st, saved, a)
    if ask is None:
        sys.exit(f"STOP: {why} Nothing was changed.")
    if rp.is_pointing(kit):                    # ours (kit points): the test video is made from the full-size files, so they come first
        with rp.arrange.locked(rp.lock_path(kit)):
            rec = rp.as_reel(rp.load(kit), vid or st["current"])
        why = rp.make_gate(kit, rec, ask)
        if why:
            sys.exit(f"STOP: {why} Nothing was changed.")
    # the very plan Make my reel would make on this beat (its clips, trim, crops, mix and start), and nothing written
    # down until there is one
    res = rp._make(kit, dict(ask, beats=beats), "timing" + os.urandom(4).hex(), time.time(), preview=True, work=WORK, limit=PLAN_LIMIT)
    if res.get("state") != "done" or not res.get("pieces"):
        sys.exit(f"STOP: {res.get('problem') or 'the reel could not be planned on that beat.'} Nothing was changed.")
    rp.arrange.write_whole(folder / (a.name + ".json"), beats)
    frm = float((res.get("song") or {}).get("from") or 0.0)
    print(f"Test version {a.name}: {a.bpm:g} BPM, a bar at {a.one:g} s, {a.meter} beats a bar, {ask['vibe']}.")
    print(f"  Cuts (song time): {[round(frm + float(p['start']), 2) for p in res['pieces']][1:]}")
    out = _video(kit, name, a.name, res)
    if out:
        print(f"  Video: {out}")
    else:
        me = f'python3 "{Path(__file__).resolve()}"'
        print("  No video could be made on this computer. To let them watch it on the reel page instead, under Watch your reel: "
              f"{me} keep {_who(kit, a)} --name {a.name}, then load the page again. Show one version at a time; keep --undo goes back.")
    return 0


def cmd_keep(a):
    import reel_page as rp
    kit, _, _, _, s, name = _reel(a.kit, a.reel)
    song = Path(s["path"]).name
    if a.undo:
        rp.keep_song_beats(kit, s)
        print(f"{song} is cut the way the engine hears it again, in this shoot. The page shows it on the next play.")
        return 0
    beats = rp._read_json(tries_dir(kit, s) / ((a.name or "") + ".json"))
    if not isinstance(beats, dict) or not beats.get("time"):
        sys.exit(f"STOP: there's no test version called \"{a.name}\" for {song}. Nothing was changed.")
    rp.keep_song_beats(kit, s, beats)
    print(f"Kept version {a.name} for {song} in this shoot: \"{name}\" and any reel here on this song cut on it, "
          f"on the page and in Make my reel.")
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(description="Fix the timing on a reel: hear, try, keep.")
    sub = p.add_subparsers(dest="cmd", required=True)
    for c in ("hear", "try", "keep"):
        s = sub.add_parser(c)
        s.add_argument("kit")
        s.add_argument("--reel")
        if c == "try":
            s.add_argument("--name", required=True, choices=list("ABC"))
            s.add_argument("--bpm", type=float, required=True)
            s.add_argument("--one", type=float, required=True, help="seconds into the song where a bar's beat 1 falls")
            s.add_argument("--meter", type=int, default=4, choices=(2, 3, 4, 6))
            s.add_argument("--vibe", choices=list(timing.VIBES))
            s.add_argument("--variation", type=int, default=0, help="which mix (0, the first, is the one the page plays)")
            s.add_argument("--song-start", type=float, help="the part of the song they watched, when it was not the start")
        if c == "keep":
            s.add_argument("--name", choices=list("ABC"))
            s.add_argument("--undo", action="store_true")
    a = p.parse_args(argv)
    if a.cmd == "keep" and not (a.undo or a.name):
        p.error("keep needs --name or --undo")
    return {"hear": cmd_hear, "try": cmd_try, "keep": cmd_keep}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
