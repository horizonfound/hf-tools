#!/usr/bin/env python3
"""Round 26: "Fix the timing on my reel for <shoot>[, <reel>][, and follow my note]". Hear the song again, make up to
three test versions they can watch, and keep the one they pick for that song in that shoot.

    python3 timing_fix.py hear "<kit>" [--reel "<name>"]
        the reel's song as the reel engine hears it (tempo, meter, where the bars start, a count-in), the steadiest
        pulses that fit its sounds (each with where its beat 1 falls), their timing note, and whether a timing is kept
    python3 timing_fix.py try "<kit>" [--reel "<name>"] --name A --bpm 150 --one 1.6 [--meter 4] [--vibe beat]
        a steady beat at that tempo with a bar starting at --one seconds (earlier bars counted back from it), the
        reel planned on it exactly as Make my reel plans, and a test video in the shoot's Reels / Timing tests folder
        ("<reel> - timing A.mp4"). Prints the cut times.
    python3 timing_fix.py keep "<kit>" [--reel "<name>"] --name A      the one they picked: from now on the page's
        preview and Make my reel cut this song on it, in this shoot only
    python3 timing_fix.py keep "<kit>" [--reel "<name>"] --undo        back to the song as the engine hears it

The kept beat list is <kit>/.kit/song-beats/<song file name>.json (reel.py reads it, as it reads CapCut's own beat
marks); the tries are in <kit>/.kit/timing-tries/. Nothing else changes. Exit codes: 0 done, 1 a problem.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "studio-manager" / "scripts"))
import beats_lite  # noqa: E402
import timing  # noqa: E402

FPS = 30
TRIES = 3


def _reel(kit_name, reel):
    import arrange
    import reel_page
    kit = arrange.kit_by_name(kit_name)
    if kit is None:
        sys.exit(f"STOP: there's no shoot called \"{kit_name}\" in Your Content. Nothing was changed.")
    vid = None
    if reel:
        vid, why = reel_page.which_reel(kit, reel)
        if vid is None:
            sys.exit(f"STOP: {why} Nothing was changed.")
    st = reel_page.state(kit, vid)
    if st is None:
        sys.exit("STOP: couldn't read this shoot's reel. Nothing was changed.")
    saved = st["saved"] or {}
    s = reel_page.song_by_id(kit, saved.get("song")) if saved.get("song") else None
    if not s:
        sys.exit("STOP: this reel has no song picked on the page, so there's no timing to fix. Nothing was changed.")
    name = reel_page.reels.name_of({"versions": st["versions"]}, st["current"], reel_page.REEL_FIRST)
    return kit, vid, st, saved, Path(s["path"]), name


def kept_path(kit, song):
    return kit / ".kit" / "song-beats" / (song.name + ".json")


def cmd_hear(a):
    kit, _, st, saved, song, name = _reel(a.kit, a.reel)
    g, why = timing.song_grid(str(song))
    if g is None:
        sys.exit(f"STOP: couldn't hear {song.name}: {why}")
    ones = [round(g.T[j], 2) for j in range(len(g.T)) if g.P[j] == 1][:4]
    print(f"{name} ({st['short']}): {song.name}")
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
        s, ph = beats_lite._pulse_score(ev, total, b)
        sc.append((s, round(b, 1), ph))
        b += beats_lite.PULSE_STEP
    sc.sort(reverse=True)
    shown = []
    for s, bpm, ph in sc:
        if all(abs(bpm / x - 1) > 0.04 for _, x, _ in shown):
            shown.append((s, bpm, ph))
        if len(shown) == 4:
            break
    print("  Steadiest pulses in its sounds (fit, tempo, first beat):")
    for s, bpm, ph in shown:
        print(f"    {s:.2f}  {bpm:g} BPM, a beat at {ph:.2f} s")
    note = saved.get("timing_ask")
    print("  Their timing note, word for word: " + (note.strip() if isinstance(note, str) and note.strip() else "(none)"))
    k = kept_path(kit, song)
    print(f"  Kept timing for this song: {'yes (' + k.name + ')' if k.is_file() else 'none, the engine hears it itself'}")
    me = f'python3 "{Path(__file__).resolve()}"'
    print("Next: listen with their note. Make up to 3 test versions that answer it, each changing only what the note points at "
          "(a count-in heard as the song, a tempo at double or half, beat 1 in the wrong place, a song felt in 3):")
    print(f"  {me} try \"{kit.name}\"{' --reel ' + chr(34) + a.reel + chr(34) if a.reel else ''} --name A --bpm <tempo> --one <seconds where a bar's beat 1 falls> [--meter 3]")
    print("Tell them in a line what each version changes and where the videos are (nothing on the page changes yet). On their pick: "
          f"{me} keep \"{kit.name}\" --name <letter> (--undo goes back). It is for this song in this shoot only: never change the "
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


def cmd_try(a):
    import arrange
    import reel as reel_mod
    import reel_page
    kit, vid, st, saved, song, name = _reel(a.kit, a.reel)
    folder = kit / ".kit" / "timing-tries" / song.name
    have = sorted(p.stem for p in folder.glob("*.json")) if folder.is_dir() else []
    if a.name not in have and len(have) >= TRIES:
        sys.exit(f"STOP: there are already {TRIES} test versions ({', '.join(have)}). Use one of their names again, "
                 f"or ask which lands first. Nothing was changed.")
    dur = beats_lite.decode(str(song))[0]
    dur = len(dur) / beats_lite.SR if dur is not None else 0
    folder.mkdir(parents=True, exist_ok=True)
    bf = folder / (a.name + ".json")
    arrange.write_whole(bf, dict(beat_list(a.bpm, a.one, a.meter, dur), bpm=a.bpm, one=a.one, meter=a.meter))
    picks = reel_page.current_picks(kit, vid)
    rows = {r["n"]: r for r in arrange.sheet_rows(kit)}
    photos, hints = [], []
    for t in [x for x in picks.split(",") if x and x[0].isdigit()]:
        n = int(t.rstrip("+-"))
        if n in rows:
            photos.append({"path": rows[n]["file"], "w": rows[n].get("w") or 0, "h": rows[n].get("h") or 0})
            hints.append(t[-1] if t[-1] in "+-" else None)
    if not photos:
        sys.exit("STOP: this reel has no photos in it yet. Nothing was changed.")
    vibe = a.vibe or (saved.get("vibe") if saved.get("vibe") in timing.VIBES else "beat")
    pieces, facts = reel_mod.plan_reel(photos, str(song), vibe, 0.0, False, hints, 0, str(bf))
    if pieces is None:
        sys.exit(facts.get("problem") or "STOP: couldn't plan the reel on that beat.")
    frm = float(facts.get("song_from") or facts.get("from") or 0.0)
    out = kit / "Reels" / "Timing tests" / f"{name} - timing {a.name}.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = tempfile.mkdtemp()
    lst = os.path.join(tmp, "list.txt")
    with open(lst, "w") as f:
        for p in pieces:
            f.write(f"file '{p['path']}'\nduration {p['dur_f'] / FPS:.6f}\n")
        f.write(f"file '{pieces[-1]['path']}'\n")
    total = sum(p["dur_f"] for p in pieces) / FPS
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst,
                    "-ss", f"{frm:.3f}", "-t", f"{total:.3f}", "-i", str(song),
                    "-filter_complex", f"[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps={FPS},format=yuv420p[v];"
                                       f"[1:a]afade=t=out:st={max(0, total - 0.5):.3f}:d=0.5[a]",
                    "-map", "[v]", "-map", "[a]", "-t", f"{total:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                    "-c:a", "aac", "-b:a", "192k", str(out)], check=True)
    shutil.rmtree(tmp, ignore_errors=True)
    cuts = [round(frm + p["start_f"] / FPS, 2) for p in pieces][1:]
    print(f"Test version {a.name}: {a.bpm:g} BPM, a bar at {a.one:g} s, {a.meter} beats a bar, {vibe}.")
    print(f"  Cuts (song time): {cuts}")
    print(f"  Video: {out}")
    return 0


def cmd_keep(a):
    import arrange
    kit, _, _, _, song, name = _reel(a.kit, a.reel)
    k = kept_path(kit, song)
    if a.undo:
        if k.is_file():
            k.unlink()
        print(f"{song.name} is cut the way the engine hears it again, in this shoot. The page shows it on the next play.")
        return 0
    src = kit / ".kit" / "timing-tries" / song.name / ((a.name or "") + ".json")
    if not src.is_file():
        sys.exit(f"STOP: there's no test version called \"{a.name}\" for {song.name}. Nothing was changed.")
    k.parent.mkdir(parents=True, exist_ok=True)
    arrange.write_whole(k, json.loads(src.read_text(encoding="utf-8")))
    print(f"Kept version {a.name} for {song.name} in this shoot: \"{name}\" and any reel here on this song cut on it, "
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
        if c == "keep":
            s.add_argument("--name", choices=list("ABC"))
            s.add_argument("--undo", action="store_true")
    a = p.parse_args(argv)
    if a.cmd == "keep" and not (a.undo or a.name):
        p.error("keep needs --name or --undo")
    return {"hear": cmd_hear, "try": cmd_try, "keep": cmd_keep}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
