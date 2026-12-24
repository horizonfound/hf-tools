#!/usr/bin/env python3
"""Video clips on a memory card (Dustin, Nov 11). Photographers shoot behind-the-scenes clips beside their
photos, and some cards hold nothing but video. One place for what the backup needs to know about a clip:

  - which files are clips (by the file's ending, so an older backup's records read the same way)
  - how to say a count in plain words: "212 photos and 6 video clips", "17 video clips", "1 photo"
  - the two folder names a shoot with both gets: Photos and Videos
  - one still picture of a clip, for the report and the contact sheet (a Mac only for now: the reel's video
    helper has no stills on a PC, so there a clip simply shows no picture)

A still is a new small JPEG in the backup's own records. The one thing here that changes a clip is the turn
(rotate, further down): a sideways clip's orientation note is set in the BACKUP COPY only, after it is
verified, with the log written first and the change proved against the card's hash. The card is never changed.
"""
import errno
import json
import os
import shutil
import struct
import subprocess
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import this_computer  # noqa: E402  (the Mac way and the PC way of everything, in one place)
import record_file  # noqa: E402  (v26 drive safety: a record is saved whole, and "can't read it" is never "nothing there")
VIDEO = {".mov", ".mp4", ".m4v", ".mxf", ".avi"}
PHOTOS_FOLDER, VIDEOS_FOLDER = "Photos", "Videos"   # inside a shoot that holds both (Dustin, Nov 11)


def is_clip(file):
    """True for a video file. Takes a path, or a record from the index."""
    if isinstance(file, dict):
        file = file.get("original") or file.get("file") or ""
    return Path(str(file)).suffix.lower() in VIDEO


def count(files):
    """(photos, clips) among these files or index records."""
    files = list(files)
    c = sum(1 for f in files if is_clip(f))
    return len(files) - c, c


def words(photos, clips):
    """A count the way a photographer would say it. Never calls a clip a photo."""
    p = f"{photos:,} photo{'' if photos == 1 else 's'}"
    c = f"{clips:,} video clip{'' if clips == 1 else 's'}"   # "video clips", not "clips" alone (Dustin, Nov 11)
    if photos and clips:
        return f"{p} and {c}"
    return c if clips else p


def words_for(files):
    return words(*count(files))


def recorded(path):
    """(when, how) for a clip whose date the quick reader could not find: when it was recorded as local time
    ("2026-11-07T07:01:11"), and where that came from: "the clip's header" (read wherever it sits in the file) or
    "the file's own time" (what the camera set on the file, kept by the backup). (None, None) when neither is there."""
    from datetime import datetime
    try:
        video = _video()
        t = video.recorded_local(video.facts(path))
        if t and t.year >= 1990:
            return t.isoformat(timespec="seconds"), "the clip's header"
    except Exception:  # noqa: BLE001
        pass
    try:
        t = datetime.fromtimestamp(Path(path).stat().st_mtime)
        if t.year >= 1990:
            return t.isoformat(timespec="seconds"), "the file's own time"
    except (OSError, OverflowError, ValueError):
        pass
    return None, None


def _video():
    """The reel's video helper (assistant-make-a-reel/scripts/video.py), without leaving its folder at the front
    of Python's search list."""
    d = str(HERE.parent.parent / "assistant-make-a-reel" / "scripts")
    saved = list(sys.path)
    if d not in sys.path:
        sys.path.append(d)
    try:
        import video
        return video
    finally:
        sys.path[:] = saved + [x for x in sys.path if x not in saved]


# Which way up a still is (Dustin, Nov 11: "they need to be upright for sure"). A camera turned on its side to film
# a vertical clip often does not record the turn, so the picture comes out lying down. The Mac's own Vision finds
# the people in the still: how far the biggest face is tipped, or, with no face, which way the line from hips to
# neck runs. Only the STILL is ever turned (the Assistant's own small picture); the clip is never changed.
UPRIGHT_JS = r"""
ObjC.import('Vision'); ObjC.import('Foundation');
// argv: how the pictures are to be read (1 as they are, 6 turned a quarter clockwise, 3 half, 8 three quarters),
// then the pictures. For each: its faces [tip in degrees, how sure, how big, how good a picture of the face it is
// (0 to 1: Apple's own face capture quality; eyes shut, looking down or hair across the face score low)], and its
// bodies [neck minus hips, across and up].
function run(argv) {
  var o = parseInt(argv[0]), all = [];
  for (var a = 1; a < argv.length; a++) {
    var out = {faces: [], bodies: []};
    try {
      var url = $.NSURL.fileURLWithPath(argv[a]);
      var h = $.VNImageRequestHandler.alloc.initWithURLOrientationOptions(url, o, $());
      var face = $.VNDetectFaceCaptureQualityRequest.alloc.init;
      var pose = $.VNDetectHumanBodyPoseRequest.alloc.init;
      h.performRequestsError($([face, pose]), Ref());
      var i, r = face.results;
      if (r && !r.isNil()) for (i = 0; i < r.count; i++) {
        var f = r.objectAtIndex(i);
        if (f.roll && !f.roll.isNil()) out.faces.push([f.roll.doubleValue * 57.2958, f.confidence, f.boundingBox.size.width * f.boundingBox.size.height,
          (f.faceCaptureQuality && !f.faceCaptureQuality.isNil()) ? f.faceCaptureQuality.doubleValue : 0]);
      }
      r = pose.results;
      if (r && !r.isNil()) for (i = 0; i < r.count; i++) {
        var p = r.objectAtIndex(i), e = Ref();
        var n = p.recognizedPointForJointNameError('neck_1_joint', e), ro = p.recognizedPointForJointNameError('root', e);
        if (n && !n.isNil() && ro && !ro.isNil() && n.confidence > 0.3 && ro.confidence > 0.3)
          out.bodies.push([n.location.x - ro.location.x, n.location.y - ro.location.y]);
      }
    } catch (err) {}
    all.push(out);
  }
  return JSON.stringify(all);
}
"""
READ_AS = {0: 1, 90: 6, 180: 3, 270: 8}   # a picture that must turn this far clockwise is read by Vision this way


def see(pictures, turn=0):
    """What Vision finds in each picture (read as if already turned `turn` degrees clockwise): a list, one
    {"faces": [[tip, how sure, how big, how good]], "bodies": [[across, up]]} per picture. [] on a PC or when
    anything goes wrong."""
    try:
        r = this_computer.mac_javascript(UPRIGHT_JS, [READ_AS.get(turn, 1), *[str(q) for q in pictures]], timeout=60)
        if not r or r[0] != 0:
            return []
        return json.loads(r[1])
    except Exception:  # noqa: BLE001
        return []


def face_score(seen):
    """How good a picture of a person this is, 0 to 1: Apple's own score for the biggest face that is surely a
    face. 0 with no face (a back to the camera, hair across the face, an empty chair)."""
    faces = [f for f in seen.get("faces", []) if f[1] >= 0.5]
    if not faces:
        return 0.0
    big = max(faces, key=lambda f: f[2])
    return float(big[3]) if len(big) > 3 else 0.0


def is_sure(seen):
    return bool([f for f in seen.get("faces", []) if f[1] >= 0.5] or seen.get("bodies"))


def best_moment(scores):
    """Which of a clip's moments makes the best picture: the highest face score; with nothing to choose between
    them (nobody in any), the middle one. `scores` is one number per moment, in clip order. Returns its place."""
    if not scores:
        return 0
    mid = (len(scores) - 1) / 2
    top = max(scores)
    if top <= 0:
        return len(scores) // 2
    return min((i for i, x in enumerate(scores) if x >= top - 0.02), key=lambda i: abs(i - mid))


def turn_for(seen):
    """How far clockwise (0, 90, 180 or 270 degrees) a picture must turn to stand upright, from what Vision saw in
    it: {"faces": [[tip in degrees, how sure, how big]], "bodies": [[neck minus hips, across and up]]}. 0 whenever
    it cannot tell (nobody in the picture, or a head tipped part way): a picture is never turned on a guess."""
    faces = [f for f in seen.get("faces", []) if f[1] >= 0.5]
    if faces:
        tip = max(faces, key=lambda f: f[2])[0]
        if 60 <= tip <= 120:
            return 90
        if -120 <= tip <= -60:
            return 270
        if abs(tip) >= 150:
            return 180
        return 0
    for dx, dy in seen.get("bodies", [])[:1]:
        if abs(dx) > 2 * abs(dy) and abs(dx) > 0.1:      # the body lies across the picture
            return 90 if dx < 0 else 270
        if dy < 0 and abs(dy) > 2 * abs(dx) and abs(dy) > 0.1:
            return 180
    return 0


def look(picture):
    """(turn, sure) for one picture: how far clockwise it must turn to stand upright, and whether a person was
    found to judge by. (0, False) on a PC, with nobody in the picture, or when anything goes wrong."""
    seen = see([picture])
    if not seen:
        return 0, False
    return turn_for(seen[0]), is_sure(seen[0])


def rotate(picture, turn):
    """Turn one of the Assistant's own stills clockwise by 90, 180 or 270 degrees. True when it was turned."""
    if not turn or not this_computer.MAC:
        return False
    try:
        done = subprocess.run(["sips", "-r", str(turn), str(picture)], capture_output=True, timeout=30)  # pc-ok: a Mac only
        return done.returncode == 0
    except Exception:  # noqa: BLE001
        return False


def turns_file(folder):
    return Path(folder) / "clip-turns.json"


def turns(folder):
    """{still's name: {"turn": 0|90|180|270, "sure": a person was found, "from": how it was decided}} for the clip
    stills in this folder. What has been done to each still, so nothing is ever turned twice."""
    try:
        return json.loads(turns_file(folder).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def note_turn(folder, name, turn, sure, how, **more):
    d = turns(folder)
    d[name] = dict(d.get(name, {}), turn=turn, sure=sure, **{"from": how}, **more)
    tmp = turns_file(folder).with_name(turns_file(folder).name + ".tmp")
    tmp.write_text(json.dumps(d, indent=1), encoding="utf-8")
    this_computer.replace(tmp, turns_file(folder))


def borrow_turns(folder, names):
    """Stills with nobody in them (an empty chair, a back to the camera) take the turn of the nearest clip in
    shooting order where a person was found: the camera was most likely still held the same way. `names` are the
    stills of one group, in shooting order. A still is only ever turned once (clip-turns.json remembers)."""
    d = turns(folder)
    sure = [i for i, n in enumerate(names) if d.get(n, {}).get("sure")]
    for i, n in enumerate(names):
        rec = d.get(n)
        if not rec or rec.get("sure") or rec.get("from") == "the clip beside it" or not sure:
            continue
        near = names[min(sure, key=lambda j: abs(j - i))]
        turn = d[near]["turn"]
        if turn and not rotate(Path(folder) / n, turn):
            continue
        note_turn(folder, n, turn, False, "the clip beside it")


MOMENTS = (0.12, 0.22, 0.32, 0.42, 0.5, 0.58, 0.68, 0.78, 0.88)   # where in a clip a preview may come from


def _grab(video, src, f, times, scratch, name, edge):
    """Stills of the clip at these times, in a scratch folder of its own: ([a picture or None per time], folder)."""
    r = video.stills(src, list(times), scratch, name=name, edge=edge, f=f, wait=120)
    got = (r.get("stills") or []) if r.get("ok") else []
    out = []
    for x in got:
        q = Path(x["file"]) if x.get("file") else None
        if q is not None and not q.is_absolute():
            q = Path(r["folder"]) / q
        out.append(q if q is not None and q.is_file() else None)
    out += [None] * (len(times) - len(out))
    return out, r.get("folder")


def still(src, dst, edge=1000):
    """One still of a clip for the report and the contact sheet, saved as dst (a JPEG): a good moment, standing
    upright. True when it was made. The clip is only read and never changed. Never writes over a file: a dst that
    is there is left and counts as made. False on a PC without its add-on (video.can_look), for a video that cannot be
    read, or when anything at all goes wrong (a picture is a nicety, never a stop).

    A good moment (Dustin, Nov 11: the middle of one clip was someone looking down behind a cup, "not flattering
    at all"): nine moments across the clip are looked at small, and the one where the face makes the best picture
    is kept (Apple's own face score: eyes shut, looking down or a hidden face score low). Nobody in any of them:
    the middle.
    Upright (Dustin, Nov 11): a camera held on its side often does not record the turn. The still is turned by the
    people found in any of those moments; failing that, borrow_turns() goes by the clip beside it."""
    src, dst = Path(src), Path(dst)
    if dst.exists():
        return True
    try:
        video = _video()
        f = video.facts(src)
        length = f.get("length") or 0
        scratch = dst.parent / ".stills"
        name = dst.stem[:40] or "clip"
        times = [length * m for m in MOMENTS] if length >= 3 else [length / 2]
        # (only a Mac has Vision to judge them by: a PC keeps the middle one)
        small, sfolder = _grab(video, src, f, times, scratch, name + " moments", 480) if this_computer.MAC else ([], None)
        have = [(t, q) for t, q in zip(times, small) if q]
        turn, sure, how, score, at = 0, False, "nobody to go by", 0.0, (times[len(times) // 2])
        if have:
            seen = see([q for _, q in have])
            if len(seen) == len(have):
                # which way up: the biggest sure face among the moments decides, else the first body found
                faces = [(max((x for x in sn["faces"] if x[1] >= 0.5), key=lambda x: x[2])[2], turn_for(sn)) for sn in seen
                         if [x for x in sn["faces"] if x[1] >= 0.5]]
                bodies = [turn_for(sn) for sn in seen if not sn["faces"] and sn["bodies"]]
                if faces:
                    turn, sure, how = max(faces)[1], True, "the people in it"
                elif bodies:
                    turn, sure, how = bodies[0], True, "the people in it"
                if turn:                      # judge the faces the right way up
                    again = see([q for _, q in have], turn)
                    seen = again if len(again) == len(have) else seen
                scores = [face_score(sn) for sn in seen]
                i = best_moment(scores)
                at, score = have[i][0], scores[i]
        if sfolder:
            shutil.rmtree(sfolder, ignore_errors=True)
        made, folder = _grab(video, src, f, [at], scratch, name, edge)
        made = made[0]
        if not made:
            if folder:
                shutil.rmtree(folder, ignore_errors=True)
            return False
        if turn:
            rotate(made, turn)
        dst.parent.mkdir(parents=True, exist_ok=True)
        if dst.exists():
            shutil.rmtree(folder, ignore_errors=True)
            return True
        made.replace(dst)
        note_turn(dst.parent, dst.name, turn, sure, how, at=round(at, 2), face=round(score, 2))
        shutil.rmtree(folder, ignore_errors=True)   # our own scratch folder, made a moment ago
        try:
            scratch.rmdir()
        except OSError:
            pass
        return True
    except Exception:  # noqa: BLE001
        return False


# ---------------------------------------------------------------- the clip pages: what happens in each clip
# (Dustin, Nov 11: "look at a frame in the beginning, the middle, and the end, and try to figure out what's going
# on, and then use that information to name what the clip is.") Three frames from each clip, upright, a dozen clips
# to a page, so Claude sees what happens across every clip in one look per page (rule 6: the script does the heavy
# part). Only for groups made of nothing but clips: clips shot with photos take the photo shoot's name.
SHEET_CLIPS_MOST = 96     # clips looked at on one card (8 pages); a group's clips are thinned evenly beyond that
SHEET_PER_PAGE = 12
SHEET_CELL = 240


def _three(video, src, into, name):
    """Three stills of one clip: near the start, the middle, near the end. ([pictures], their folder, its length)."""
    f = video.facts(src)
    length = f.get("length") or 0
    times = [min(1.0, length * 0.1), length / 2, max(0.0, length - max(0.5, min(1.5, length * 0.1)))]
    r = video.stills(src, times, into, name=name, edge=480, f=f, wait=120)
    out = []
    for x in (r.get("stills") or []) if r.get("ok") else []:
        if x.get("file"):
            q = Path(x["file"])
            out.append(q if q.is_absolute() else Path(r["folder"]) / q)
    return out, r.get("folder"), length


def sheets(night):
    """Make the clip pages for a backup: <records>/clip-sheets/clips-p1.png ... and clip-sheets.json (which
    numbered row is which clip). 0 done, 2 nothing to make (no group of only clips, or a PC without its add-on), 1 a
    problem."""
    from where import locate
    import sheet
    root, records = locate(night)
    groups = json.loads((records / "groups.json").read_text(encoding="utf-8"))["groups"]
    only = [g for g in groups if g.get("files") and all(is_clip(f) for f in g["files"])]
    if not only:
        return 2
    try:
        video = _video()
    except Exception:  # noqa: BLE001
        return 1
    if not (this_computer.MAC or video.can_look()):
        return 2
    out_dir = records / "clip-sheets"
    out_dir.mkdir(exist_ok=True)
    per_group = max(2, SHEET_CLIPS_MOST // len(only))
    rows = []
    for g in only:
        files = g["files"]
        if len(files) > per_group:
            step = (len(files) - 1) / (per_group - 1)
            files = [files[round(i * step)] for i in range(per_group)]
        mine = []
        for f in files:
            n = len(rows) + len(mine) + 1
            try:
                pics, folder, length = _three(video, root / f, out_dir, f"{n:03d}")
            except Exception:  # noqa: BLE001
                pics, folder, length = [], None, 0
            turn, sure = 0, False
            for q in (pics[1:2] + pics[:1] + pics[2:]):     # the middle first, then the start, then the end
                turn, sure = look(q)
                if sure:
                    break
            mine.append({"n": n, "file": f, "group": g["id"], "seconds": round(length), "frames": [str(q) for q in pics],
                         "turn": turn if sure else 0, "sure": sure})
        known = [i for i, m in enumerate(mine) if m["sure"]]       # nobody in a clip: stand the way its neighbour does
        for i, m in enumerate(mine):
            if not m["sure"] and known:
                m["turn"] = mine[min(known, key=lambda j: abs(j - i))]["turn"]
            for q in m["frames"]:
                rotate(q, m["turn"])
        rows += mine
    cell, pad, label = SHEET_CELL, 6, 56
    block = label + 3 * (cell + pad)
    tmp = out_dir / ".tmp.bmp"
    pages = []
    for start in range(0, len(rows), SHEET_PER_PAGE):
        chunk = rows[start:start + SHEET_PER_PAGE]
        lines = (len(chunk) + 1) // 2
        W, H = 2 * block + 3 * pad, lines * (cell + pad) + pad
        cv = sheet.Canvas(W, H)
        for j, m in enumerate(chunk):
            x0, y0 = pad + (j % 2) * (block + pad), pad + (j // 2) * (cell + pad)
            cv.rect(x0, y0, label - pad, cell, (40, 40, 40))
            cv.text(x0 + 4, y0 + 10, f"{m['n']:02d}", scale=3, color=(240, 127, 90))
            for k, q in enumerate(m["frames"][:3]):
                t = sheet.thumb(Path(q), cell, tmp)
                if not t:
                    continue
                w, h, rws = t
                x = x0 + label + k * (cell + pad)
                cv.paste(x + max(0, (cell - w) // 2), y0 + max(0, (cell - h) // 2), w, min(h, cell), rws[:cell])
        page = out_dir / f"clips-p{start // SHEET_PER_PAGE + 1}.png"
        sheet.write_png(page, W, H, cv.rows)
        pages.append(str(page))
    if tmp.exists():
        tmp.unlink()
    for m in rows:
        m["frames"] = [Path(q).relative_to(records).as_posix() for q in m["frames"]]
    listed = {"made": len(rows), "of": sum(len(g["files"]) for g in only), "pages": pages, "clips": rows}
    tmpj = out_dir.parent / "clip-sheets.json.tmp"
    tmpj.write_text(json.dumps(listed, indent=1), encoding="utf-8")
    this_computer.replace(tmpj, records / "clip-sheets.json")
    return 0


def sheet_words(records):
    """The lines the backup prints at the look: which page shows which clips, group by group. [] when no pages."""
    try:
        d = json.loads((Path(records) / "clip-sheets.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if not d.get("clips"):
        return []
    out = ["   VIDEO CLIPS: also read " + ("this page" if len(d["pages"]) == 1 else "these pages") + ". Each numbered row is one clip, three frames across it:",
           "   near its start, its middle, near its end."]
    out += [f"      {pg}" for pg in d["pages"]]
    by = {}
    for m in d["clips"]:
        by.setdefault(m["group"], []).append(m)
    for gid, ms in by.items():
        out.append(f"      {gid}: rows {ms[0]['n']:02d} to {ms[-1]['n']:02d}  (" + ", ".join(f"{m['seconds']} s" for m in ms) + ")")
    if d["made"] < d["of"]:
        out.append(f"      ({d['made']} of the card's {d['of']} clips are shown, spread evenly.)")
    out += ["   From the three frames, work out what is going on in each clip (someone talking direct to camera (a talking head), a walk-through,",
            "   setting up, a detail, behind the scenes) and name each shoot of clips for that and the place: \"Garden interview\",",
            "   \"Studio, direct to camera\", \"Venue walk-through\". The recap says what happens in them, in a sentence or two.",
            "   A person talking to the lens is \"direct to camera\" or a \"talking head\", never \"talking takes\".",
            "   A clip that watches someone at work from the outside (photographing a family, setting up) is \"behind the scenes\" or \"B-roll\".",
            "   Say only what the frames show: never a person's name, and never what a clip is about beyond what is on screen."]
    return out



# ---------------------------------------------------------------- sideways clips stand up in the backup copy
# (Dustin, Nov 11: "there's no instance where anybody would ever want them to be left sideways"). A camera held on
# its side to film a vertical clip often does not write the turn into the file, so the clip plays lying down in
# every player. Once the copy on the photographer's drive is verified, the Assistant sets the clip's own
# orientation note: the 36-byte matrix in the video track's header (the same note a phone writes), which every
# player, CapCut, Premiere and Instagram honour. Not one frame is touched or re-encoded, so the picture is exactly
# the camera's. THE CARD IS NEVER CHANGED: only the copy on the drive, and only after it has been verified.
#
# Our way (the order since v26, drive safety D11: prove first, write second): the log (clip-rotations.json) is
# written before the first byte changes. Then the whole file is read ONCE, before anything is written, and two
# hashes are made from that one read: the file as it would be with the card's 36 bytes in the window (which must
# equal the hash the backup took from the card, proving it is the backup's own clip and that nothing else in it
# differs), and the file as it will be with the turn in the window (recorded as its new sha256). Only then are
# the 36 bytes written, and only those 36 are read back; if they ever read back differently, the 36 bytes read just
# before are put back. A file that is not provably the backup's clip is never
# written into. The card's hash is kept beside the new one in the manifest and the index as card_sha256. A turn
# is undone the same way (--undo, or --undo --only "<clip>" for one), byte for byte. Safe to run twice; a run cut
# off part way is finished by the next. One rename, join or turn at a time on this computer (the rename lock).
IDENTITY = struct.pack(">9i", 65536, 0, 0, 0, 65536, 0, 0, 0, 1 << 30)
ROTATIONS = "clip-rotations.json"


def matrix_for(turn, w, h):
    """The track matrix that shows a stored w x h picture turned `turn` degrees clockwise. The form a phone
    writes: (a, b, u, c, d, v, x, y, w), 16.16 fixed except the last column."""
    one, F = 65536, 1 << 30
    if turn == 90:
        a, b, c, d, x, y = 0, one, -one, 0, h * one, 0
    elif turn == 180:
        a, b, c, d, x, y = -one, 0, 0, -one, w * one, h * one
    elif turn == 270:
        a, b, c, d, x, y = 0, -one, one, 0, 0, w * one
    else:
        return IDENTITY
    return struct.pack(">9i", a, b, 0, c, d, 0, x, y, F)


def track_matrix(path):
    """Where a clip keeps its orientation note: {"at": the file offset of the video track's 36-byte matrix,
    "matrix": those bytes, "w", "h": the stored picture size} for the first enabled video track, or None when the
    file is not a video this can read. Only the header is read."""
    video = _video()
    path = Path(path)
    try:
        size = path.stat().st_size
        f = open(path, "rb")
    except OSError:
        return None
    with f:
        moov = None
        first = True
        for kind, s, e in video._file_boxes(f, 0, size):
            if first and kind not in video._TOP_KINDS:
                return None
            first = False
            if s is None:
                return None
            if kind == b"moov":
                moov = (s, e)
                break
        if not moov or moov[1] - moov[0] > video.MOOV_MOST:
            return None
        f.seek(moov[0])
        b = f.read(moov[1] - moov[0])
    if len(b) < moov[1] - moov[0]:
        return None
    fallback = None
    for kind, s, e in video._boxes(b, 0, len(b)):
        if kind != b"trak":
            continue
        da, dz = video._child(b, s, e, b"mdia")
        ha, hz = video._child(b, da, dz, b"hdlr")
        if ha is None or b[ha + 8:ha + 12] != b"vide":
            continue
        ta, tz = video._child(b, s, e, b"tkhd")
        if ta is None:
            continue
        mo = ta + (52 if b[ta] == 1 else 40)
        if mo + 44 > tz:
            continue
        w, h = (x >> 16 for x in struct.unpack_from(">II", b, mo + 36))
        found = {"at": moov[0] + mo, "matrix": bytes(b[mo:mo + 36]), "w": w, "h": h}
        if struct.unpack_from(">I", b, ta)[0] & 1:
            return found
        fallback = fallback or found
    return fallback


def rotations_file(records):
    return Path(records) / ROTATIONS


# Ours, drafts (v26 drive safety): every new line the turning step can say. The Assistant reads these in the chat;
# "owed" is the one a photographer can see on the report.
OUR_WORDS = {
    "busy": "The list of turned video clips is in use right now, so nothing was changed. Try again in a moment.",
    "cant_read": "I can't read this backup's own lists right now, so no video clip was changed. Try again in a moment.",
    "rebuilt": ("The list of turned video clips could not be read, so it was put back together from the backup's own "
                "list of files and the clips themselves. What was there before is kept beside it."),
    "waiting": ("A rename is still at work on this computer, so no video clip was turned this time. Nothing was "
                "changed. The backup carries on."),
    "nothing_waiting": "There is no video clip left to turn.",
    "cant_save": ("The drive would not take what was being saved (it may be full), so the turning stopped there. No "
                  "clip is lost. Make some room and run this again: it picks up where it stopped."),
    "stopped_part_way": ("The backup's lists are in use right now, so the turning stopped part way. No clip is lost. "
                         "Run this again in a moment: it picks up where it stopped."),
    "undo_waiting": ("A rename is still at work on this computer, so no video clip was put back. Nothing was changed. "
                     "Try again in a moment."),
    "part_way": ("This backup's folders are part way through being renamed, joined or put in their place, so no video clip "
                 "was turned this time. Nothing was changed. Once that is finished, run this again."),
    "undo_part_way": ("This backup's folders are part way through being renamed, joined or put in their place, so no video "
                      "clip was put back. Nothing was changed. Once that is finished, run this again."),
    "owed": ("{n} video clip{s} filmed with the camera on its side {were} not turned upright in this backup, because a "
             "rename was at work on this computer at that moment. {they_are} exactly as the camera wrote {them}."),
    "keep_card": ("Keep the card. A clip's copy on the drive is not what the backup checked, so the Assistant changed "
                  "nothing in it. Copying the card again makes a fresh copy."),
    "only_none": "I can't find a video clip called {name} in that backup.",
    "only_not_turned": "{name} was not turned in this backup, so there is nothing to put back.",
    "only_many": "More than one turned video clip is called {name}. Say which one, with its folder:",
    "only_turned": "The clips turned in this backup:",
}
# Why a clip is left as it is (the words after "left as it is", or after PROBLEM)
LINK_WHY = "it is a link to a file kept somewhere else, so it is left as it is"
SIZE_WHY = "not the size the backup recorded, so nothing in it was changed"
TURN_WHY = "the rest of the file does not match the backup's record, so nothing in it was changed"
PLAN_SIZE_WHY = "not the size the backup recorded, so it is left as it is"
HALF_WHY = "the drive did not keep what was written, and the clip could not be put back as it was"
# The reasons that mean the copy on the drive is not the file the backup checked: the card is kept (settle.keep_card asks)
NOT_THE_COPY = (SIZE_WHY, TURN_WHY, PLAN_SIZE_WHY, HALF_WHY)
UNDO_WHY = "it is no longer the clip the backup turned, so nothing in it was changed"
NOTE_WHY = "its orientation note was changed by something else since the backup, so nothing in it was changed"
GONE_WHY = "it is no longer in the backup's folder"
REBUILT_WHY = ("the list that said what was done with it was lost, so it is left exactly as the camera wrote it")
MOVED_WHY = "it changed while it was being checked, so nothing in it was changed"
ASKED_WHY = "put back when asked, so it stays as the camera wrote it"
REFUSED_WHY = "the drive would not let it be changed, so it is exactly as the camera wrote it"
REFUSED_UNDO_WHY = "the drive would not let it be changed, so it is still turned upright. Nothing in it was changed"
PUT_BACK_WHY = "the drive did not keep what was written, so the clip was put back as it was"
REBUILT_HOW = "the backup's own list of files"
# A clip that is the recorded size but no longer the bytes the backup checked (a drive gone bad, or another file
# saved over it) when the backup comes to turn it: nothing is written into it either way. True: it also stays a
# PROBLEM and the step is not finished, as before v26 (the backup never goes on to call that copy checked).
# False: it is marked "left" with the reason and the backup carries on.
FAILED_PROOF_STOPS = True
# A turning log that is lost or can't be read (T42). True: it is put back together from the backup's own list of
# files and the clips themselves (each proved before anything is written), and what was in the unreadable file is
# kept beside it. False: the step stops with the plain line and changes nothing, log included.
REBUILD_LOST_LOG = True


def _read_log(records):
    """(log, how) for a READER (the report, the backup asking "is this step done?"). Never raises. how is "ok",
    "prev" (the log can't be read, the version before can), "missing" (no log yet) or "cant" (it is there and
    can't be read, with nothing good beside it): never the same answer as "nothing there"."""
    try:
        obj, how = record_file.read(rotations_file(records), prev=True, missing={})
        return (obj if isinstance(obj, dict) else {}), how
    except OSError:
        return {}, "cant"


def rotations(records):
    """The turning log as a reader sees it ({} when there is none, or it can't be read). The step itself never
    works from this: it reads through _work_log, which stops or rebuilds when the log can't be read (T42)."""
    return _read_log(records)[0]


def _save_json(path, data):
    """Saved whole (record_file). The turning log keeps its version before beside it (clip-rotations.prev.json);
    the backup's list of files and the index keep one only where their own scripts already do."""
    path = Path(path)
    prev = True if path.name == ROTATIONS else record_file.prev_path(path).exists()
    record_file.write_whole(path, data, prev=prev)


def rotations_done(records):
    """True once the backup's clips have been looked at and every planned turn is checked (or there was nothing
    to turn), so the backup can skip the step. Only the log itself can say so: the version before it is one save
    behind, and may say "done" from before an undo or a later run began (T40)."""
    d, how = _read_log(records)
    return how == "ok" and d.get("status") == "done"


def spelled_on_list(keys):
    """T15 (v26 drive safety): THE one way to look a name up in a backup's list of files, whoever asks (the index, the
    clips, the sort, the settle, a rename, a join, a second copy). Returns a function: a name, as a drive or another
    record spells it, -> the list's own spelling of it, or None. A name that is on the list as written is that
    name. Else the ONE entry that is the same name with its accents spelled another way: a Mac OS Extended or
    exFAT drive hands "S\u00e9ance Zo\u00eb" back in pieces, the card had it whole. Two it could be: None, never a guess."""
    spelled = {}

    def look(name):
        if name in keys:
            return name
        if not name:
            return None
        if not spelled:
            for k in keys:
                spelled.setdefault(this_computer.name_key(k), []).append(k)
        same = spelled.get(this_computer.name_key(name)) or []
        return same[0] if len(same) == 1 else None
    return look


def _turned_by_manifest(records):
    """Which clips the backup's own list of files says are turned (it keeps each turned clip's two fingerprints):
    what the report goes by when the turning log itself can't be read."""
    try:
        m, _how = record_file.read(Path(records) / "manifest.json", missing={})
    except OSError:
        return []
    return [{"original": f, "turn": r["turned"], "status": "checked"} for f, r in (m.get("files") or {}).items()
            if isinstance(r, dict) and r.get("turned") and r.get("card_sha256") and is_clip(f)]


def turned(records):
    """The clips turned upright in this backup, from its log: [{"original", "turn"}]. [] when none."""
    log, how = _read_log(records)
    if how == "cant":
        return _turned_by_manifest(records)
    got = [t for t in log.get("turns", []) if t.get("turn") and t.get("status") == "checked"]
    if got:
        # a clip copied afresh from the card since (backup.py) is as the card has it: its record says so, the log does not
        try:
            files = (record_file.read(Path(records) / "manifest.json", missing={})[0] or {}).get("files") or {}
            got = [t for t in got if not isinstance(files.get(t.get("original")), dict) or files[t["original"]].get("turned")
                   or "card_sha256" in files[t["original"]]]
        except (OSError, AttributeError):
            pass
    return got


def turned_words(records):
    """One plain line for the report, or "" when no clip was turned."""
    n = len(turned(records))
    owed = _owed_words(records)
    if not n:
        return owed
    one = n == 1
    return (f"{n} video clip{'' if one else 's'} {'was' if one else 'were'} filmed with the camera on its side and "
            f"{'has' if one else 'have'} been turned upright in this backup, so {'it plays' if one else 'they play'} the right way up everywhere. "
            "Only the orientation note in the file was changed, not a single frame, and the clip on your memory card is exactly as it was."
            + (" " + owed if owed else ""))


def _owed_words(records):
    """The report's line when the turning step had to be skipped (a rename had the files; N10), or ""."""
    log = rotations(records)
    owed = log.get("owed")
    if not isinstance(owed, dict) or log.get("status") == "done" or not owed.get("clips"):
        return ""
    n = int(owed["clips"])
    one = n == 1
    return OUR_WORDS["owed"].format(n=f"{n:,}", s="" if one else "s", were="was" if one else "were",
                                    they_are="It is" if one else "They are", them="it" if one else "them")


def _owed_on_the_report(night):
    """The records folder of a backup whose report is written and says clips are still owed a turn, else None."""
    try:
        from where import locate
        records = locate(night)[1]
        return records if (records / "report.html").is_file() and _owed_words(records) else None
    except Exception:  # noqa: BLE001  (the step itself says what is wrong with the folder)
        return None


def _turn_of(records, root, rec, sheet_turns, group_of):
    """(turn, how) for one clip: from the clip pages, from its still, or from a fresh look at three frames (a Mac
    only). (None, why) when nothing can be told."""
    orig, cur = rec.get("original") or rec["file"], rec["file"]
    for key in (cur, orig):
        if key in sheet_turns:
            t = sheet_turns[key]
            if t.get("sure"):
                return t["turn"], "the people in it"
            if t.get("turn"):
                return t["turn"], "the clip beside it"
            break                                   # on the pages, but nobody in it: judged below, or borrowed
    gid = group_of.get(cur) or group_of.get(orig)
    if gid:
        name = f"{gid}_{Path(cur).stem}.jpg"
        known = turns(Path(records) / "groups")
        for n in (name, f"{gid}_{Path(orig).stem}.jpg"):
            if n in known and known[n].get("sure"):
                return known[n]["turn"], known[n].get("from", "the people in it")
            if n in known and known[n].get("turn"):
                return known[n]["turn"], known[n].get("from", "the clip beside it")
    if not this_computer.MAC:
        return None, "no way to look on a PC yet"
    try:
        video = _video()
        scratch = Path(records) / ".turn-look"
        pics, folder, _ = _three(video, root / cur, scratch, Path(cur).stem[:40] or "clip")
    except Exception:  # noqa: BLE001
        pics, folder = [], None
    turn, sure = 0, False
    for q in (pics[1:2] + pics[:1] + pics[2:]):
        turn, sure = look(q)
        if sure:
            break
    if folder:
        shutil.rmtree(folder, ignore_errors=True)
    try:
        scratch.rmdir()
    except OSError:
        pass
    if sure:
        return turn, "the people in it"
    return None, "nobody in it to go by"


def _turn_in(matrix, w, h):
    """Which quarter turn this track matrix is (90, 180 or 270), or 0 when it is not one this step writes."""
    for turn in (90, 180, 270):
        if matrix == matrix_for(turn, w, h):
            return turn
    return 0


def _rebuild(records, root, index, files, base):
    """The turning log put back together when it is lost or can't be read (T42). What IS turned is read from the
    drive and the backup's list of files, never taken on trust from an older copy of the log:
      - a clip the list of files says was turned, and whose header carries that turn: "checked", as it was;
      - a clip the list says was turned, whose header carries no turn (an undo that was cut off before it was
        written down): "written", so the run proves it by a full read and finishes it;
      - a clip the list does not call turned but whose header carries one of this step's turns: one full read
        tells the camera's own turn (the file is the backup's, as it is) from a turn of ours that was never
        written down (the backup's file apart from those 36 bytes: "written", proved and finished by the run);
      - a clip whose record shows it was once turned and put back (card_sha256, and no turn now) is left exactly as
        it is, and is not judged again (it must not be turned again because the log that remembered the undo was
        lost);
      - every other clip was never touched, so it is not in the answer: _plan judges it as on a first run, and it
        is proved before a byte is written as every turn is. The one thing taken from the version
        before the lost log (`base`) is which clips were still waiting to be turned, and each of those is proved
        against the card's fingerprint before a byte is written, as every turn is."""
    on_list = spelled_on_list(files)
    base_turns = {on_list(t.get("original")) or t.get("original"): t for t in (base or {}).get("turns", []) if isinstance(t, dict)}
    waiting = (base or {}).get("status") == "turning"
    turns = []
    for r in index.get("photos", []):
        if not is_clip(r):
            continue
        orig, cur = r.get("original") or r["file"], r["file"]
        orig = on_list(orig) or orig                    # (T15) as the backup's list of files spells it
        rec = files.get(orig) or {}
        was = base_turns.get(orig) or {}
        entry = {"file": cur, "original": orig, "turn": 0, "how": was.get("how") or REBUILT_HOW, "status": "left"}
        path = root / cur
        linked = _linked(root, path)
        tm = None if linked else track_matrix(path)
        try:
            size = os.stat(path).st_size
        except OSError:
            size = None
        said = rec.get("turned") if rec.get("card_sha256") else 0
        if tm is None:
            entry["why"] = LINK_WHY if linked else "not a video this can read"
        elif said:
            now = matrix_for(said, tm["w"], tm["h"])
            facts = dict(turn=said, at=tm["at"], was=IDENTITY.hex(), now=now.hex(), size=rec.get("size", size), card_sha256=rec["card_sha256"])
            if tm["matrix"] == now and now != IDENTITY:
                entry.update(facts, status="checked", sha256=rec.get("sha256"))
            elif tm["matrix"] == IDENTITY and now != IDENTITY:
                entry.update(facts, status="written")
            else:
                entry["why"] = UNDO_WHY
        elif tm["matrix"] == IDENTITY:
            if was.get("asked"):
                entry.update(asked=True, why=was.get("why") or ASKED_WHY)
            elif waiting and was.get("status") == "planned" and was.get("turn") and was.get("card_sha256"):
                entry = dict(was, file=cur)             # still waiting its turn: proved before anything is written
            elif "card_sha256" not in rec and not rec.get("turned"):
                continue                                # never turned, never put back: nothing here to protect
            else:
                entry["why"] = REBUILT_WHY
        else:
            turn = _turn_in(tm["matrix"], tm["w"], tm["h"])
            entry["why"] = "already carries a turn of its own, so it is left as it is"
            if turn and rec.get("sha256") and size is not None and size == rec.get("size", size):
                try:
                    real = _hash_two(path, tm["at"], IDENTITY, tm["matrix"])[0]
                except OSError:
                    real = None
                if real != rec["sha256"]:
                    # ours, never written down: or a clip that is not what the backup checked (or would not open),
                    # which the run's own proof finds, says as a PROBLEM and never writes into
                    entry.pop("why")
                    entry.update(turn=turn, at=tm["at"], was=IDENTITY.hex(), now=tm["matrix"].hex(), size=size,
                                 card_sha256=rec["sha256"], status="written")
        if entry.get("status") == "left":
            entry["rebuilt"] = True                     # left as it is, and not judged again by a later run
        turns.append(entry)
    return {"turns": turns, "status": "turning", "rebuilt": datetime.now().isoformat(timespec="seconds")}


def _work_log(records, root, index, files):
    """(log, how) for the step itself. how "ok"; "missing" (a first run: {}); "rebuilt" (the log was lost or
    can't be read, and was put back together from the drive and the list of files: T42). Raises record_file.Busy
    when the log is in use at this moment (nothing is rebuilt over a log that may be perfectly good)."""
    path = rotations_file(records)
    state, obj = record_file.look(path)
    if state == "ok":
        return obj, "ok"
    if state == "busy":
        raise record_file.Busy(path)
    pstate, prev = record_file.look(record_file.prev_path(path))
    if state == "missing" and pstate == "missing" and not any(
            isinstance(r, dict) and r.get("turned") and r.get("card_sha256") for r in files.values()):
        return {}, "missing"
    if not REBUILD_LOST_LOG:
        raise record_file.Unreadable(path)
    return _rebuild(records, root, index, files, prev if pstate == "ok" else None), "rebuilt"


def _plan(night, known=None):
    """(root, records, plan, log, how): plan_rotations' answer, with the log it was planned from. `known`: a dict
    that keeps which way up each clip was found to be, so a second plan a moment later does not look again."""
    known = {} if known is None else known
    from where import locate
    root, records = locate(night)
    index, _h = record_file.read(records / "index.json", prev=False, missing=None)
    manifest, _h = record_file.read(records / "manifest.json", prev=False, missing=None)
    if index is None or manifest is None:
        raise record_file.Unreadable(records / ("index.json" if index is None else "manifest.json"), "not there")
    files = manifest.get("files", {})
    log, how = _work_log(records, root, index, files)
    on_list = spelled_on_list(files)

    def card_name(r):
        """A clip's name on the card, as the backup's list of files spells it (T15): before the sort the index has only
        the drive's own spelling, and the clip was then "no verified record" and left on its side. It is also what the
        index says after the sort, so the log's entry is the same clip's before and after."""
        name = r.get("original") or r["file"]
        return on_list(name) or name
    old = {card_name(t): t for t in log.get("turns", [])}
    sheet_turns = {}
    try:
        for m in json.loads((records / "clip-sheets.json").read_text(encoding="utf-8")).get("clips", []):
            sheet_turns[m["file"]] = m
            sheet_turns.setdefault(card_name(m), m)
    except (OSError, ValueError):
        pass
    group_of = {}
    try:
        for g in json.loads((records / "groups.json").read_text(encoding="utf-8")).get("groups", []):
            for f in g.get("files", []):
                group_of[f] = g["id"]
    except (OSError, ValueError):
        pass
    clip_recs = [r for r in index.get("photos", []) if is_clip(r)]
    if log.get("status") == "undoing":
        # an undo that was cut off: a clip the log still calls "checked" may already hold the card's 36 bytes with
        # the records not yet saying so (version 25 left it that way). It is half way, so it is proved again.
        for r in clip_recs:
            orig = card_name(r)
            o = old.get(orig) or {}
            if o.get("status") == "checked" and o.get("turn") and _window_is(root, root / r["file"], o, "was"):
                o["status"] = "written"

    def kept(orig):
        """An entry that is not judged again: checked; or put back because they asked for that one clip (N9); or
        left by a rebuilt log (T42)."""
        o = old.get(orig) or {}
        return o.get("status") == "checked" or (o.get("status") == "left" and (o.get("asked") or o.get("rebuilt")))

    # the turn each clip gets; a clip nobody could judge takes the turn of the nearest judged clip in its group
    turns_now, groups_order = {}, {}
    for r in clip_recs:
        orig = card_name(r)
        if kept(orig):
            turns_now[orig] = (old[orig]["turn"], old[orig]["how"])
            continue
        if orig not in known:
            looked = _turn_of(records, root, r, sheet_turns, group_of)
            if not (root / r["file"]).is_file():        # moved while it was being looked at: that look says nothing
                turns_now[orig] = looked
            else:
                known[orig] = looked
        if orig in known:
            turns_now[orig] = known[orig]
        groups_order.setdefault(group_of.get(r["file"]) or group_of.get(orig) or "", []).append(orig)
    for gid, origs in groups_order.items():
        sure = [o for o in origs if turns_now[o][0] is not None]
        for i, o in enumerate(origs):
            if turns_now[o][0] is None and sure:
                near = min(sure, key=lambda s: abs(origs.index(s) - i))
                turns_now[o] = (turns_now[near][0], "the clip beside it")
    plan = []
    for r in clip_recs:
        orig = card_name(r)
        if kept(orig):
            plan.append(dict(old[orig], file=r["file"]))   # where the clip is now (the sort and a rename move it)
            continue
        turn, how_turn = turns_now[orig]
        entry = {"file": r["file"], "original": orig, "turn": turn or 0, "how": how_turn, "status": "left"}
        rec = files.get(orig) or {}
        if orig in old and old[orig].get("status") in ("planned", "written"):
            entry = dict(old[orig], file=r["file"])     # finish what an earlier run started, as it planned it
            plan.append(entry)
            continue
        if not turn:
            plan.append(entry)
            continue
        if not rec.get("sha256") or not (rec.get("dest") or {}).get("ok", True):
            entry.update(status="left", why="no verified record in the backup, so it is left as it is")
            plan.append(entry)
            continue
        if _linked(root, root / r["file"]):
            # N10: a clip that is a link (or sits in a folder that is one) leads to a file kept somewhere else; it is never written through
            entry.update(status="left", why=LINK_WHY)
            plan.append(entry)
            continue
        tm = track_matrix(root / r["file"])
        if tm is None:
            entry.update(status="left", why="not a video this can read")
            plan.append(entry)
            continue
        if tm["matrix"] != IDENTITY:
            entry.update(status="left", why="already carries a turn of its own, so it is left as it is")
            plan.append(entry)
            continue
        try:
            size = (root / r["file"]).stat().st_size
        except OSError:
            size = None
        if rec.get("size") is not None and size != rec.get("size"):
            entry.update(status="left", why=PLAN_SIZE_WHY)
            plan.append(entry)
            continue
        try:
            names = (root / r["file"]).stat().st_nlink
        except OSError:
            names = 1
        if names > 1:
            # v36: a library file can be a hard link in a single post (library_page.link_into); writing this one in
            # place would change that post's file too, so a file with a second name is never turned
            entry.update(status="left", why=SECOND_NAME_WHY)
            plan.append(entry)
            continue
        entry.update(status="planned", at=tm["at"], was=tm["matrix"].hex(), now=matrix_for(turn, tm["w"], tm["h"]).hex(),
                     size=size, card_sha256=rec.get("card_sha256") or rec["sha256"])
        plan.append(entry)
    return root, records, plan, log, how


def plan_rotations(night):
    """Which clips need turning, and by how much. Returns (root, records, plan): the log as it will be written,
    with every clip of the backup in it (turn 0 and "left" entries included, so the report can say what was looked
    at). Entries already checked in an earlier run are kept as they are. Raises record_file.Unreadable (an
    OSError) when the backup's own lists can't be read; nothing is changed then."""
    return _plan(night)[:3]


def _hash_two(path, at, was, now, chunk=8 * 1024 * 1024, both=False):
    """One read of the file, two hashes: (the file as it is, the file as it would be with `was` back in the
    window at `at`). Also returns the bytes found in the window.
    With both=True the same one read still makes two hashes, a different pair: the file as it would be with `was`
    in the window, and as it would be with `now` there (the fingerprint it will have once those 36 bytes are
    written, worked out before they are). The answer is then (the file as it is, with `was`, the window, with
    `now`), where "as it is" is whichever of the two the window shows, or None when the window holds neither."""
    import hashlib
    real, asif, asnow = (None if both else hashlib.sha256()), hashlib.sha256(), (hashlib.sha256() if both else None)
    window = b""
    pos = 0
    with open(path, "rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            if real is not None:
                real.update(b)
            end = pos + len(b)
            if at < end and at + len(was) > pos:
                lo, hi = max(at, pos) - pos, min(at + len(was), end) - pos
                window += b[lo:hi]
                asif.update(b[:lo] + was[max(at, pos) - at:min(at + len(was), end) - at] + b[hi:])
                if asnow is not None:
                    asnow.update(b[:lo] + now[max(at, pos) - at:min(at + len(now), end) - at] + b[hi:])
            else:
                asif.update(b)
                if asnow is not None:
                    asnow.update(b)
            pos = end
    if both:
        as_was, as_now = asif.hexdigest(), asnow.hexdigest()
        return (as_was if window == was else as_now if window == now else None), as_was, window, as_now
    return real.hexdigest(), asif.hexdigest(), window


SECOND_NAME_WHY = "the same file has a second name elsewhere (a single post), so it is left as it is"


def _second_name(path):
    """Does this file have a second name (a hard link, as a single post's file from the library is)? Writing it in
    place would change that other name's file too."""
    try:
        return os.stat(path).st_nlink > 1
    except OSError:
        return False


def _linked(root, path):
    """Is this clip a link, or does a folder on the way to it lead out of the backup's own place (N10)? Writing it
    would change a file kept somewhere else, on a memory card perhaps."""
    if os.path.islink(path):
        return True
    try:
        top = os.path.normcase(os.path.realpath(root))
        return os.path.normcase(os.path.commonpath([top, os.path.normcase(os.path.realpath(path))])) != top
    except (OSError, ValueError):       # ValueError: another drive altogether, on a PC
        return True


class _NotOurs(Exception):
    """The file at a clip's name is not provably the backup's own clip. Nothing was written into it."""


class _PutBack(Exception):
    """The 36 bytes did not read back as written. `ok`: the bytes that were there before are back in place.
    `window`: those bytes."""
    def __init__(self, ok, window=b""):
        self.ok, self.window = ok, window
        super().__init__("the orientation note did not read back as written")


class _Refused(Exception):
    """The drive would not let the proved clip be written, and the clip is exactly as it was. `window`: the 36
    bytes it holds."""
    def __init__(self, why, window):
        self.window = window
        super().__init__(why)


def _same_file(st):
    """What must not have moved between the proof and the write."""
    if this_computer.WINDOWS:  # unproven on a real PC: the file number of an open file is not relied on there
        return (st.st_size, st.st_mtime_ns)
    return (st.st_ino, st.st_dev, st.st_size, st.st_mtime_ns)


def _write_window(path, at, data, expect=None, same=None):
    """The one place a clip in a backup's verified copy is written: `data` (36 bytes) at `at`, flushed, and only
    those bytes read back. With `same` (what _same_file said before the proof) and `expect` (the 36 bytes the
    proof found there), nothing is written unless this is still that file with those bytes: _NotOurs. If the
    bytes do not read back as written, the bytes read just before are put back: _PutBack."""
    with open(path, "r+b") as f:
        if same is not None and _same_file(os.fstat(f.fileno())) != same:
            raise _NotOurs(MOVED_WHY)
        f.seek(at)
        before = f.read(len(data))
        if expect is not None and before != expect:
            raise _NotOurs(MOVED_WHY)
        f.seek(at)
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
        f.seek(at)
        found = f.read(len(data))
        if found != data and expect is not None:
            f.seek(at)
            f.write(before)
            f.flush()
            os.fsync(f.fileno())
            f.seek(at)
            raise _PutBack(f.read(len(before)) == before, before)
        return found


def _turn_one(path, t, to_card, mark):
    """Prove first, write second (v26 drive safety, D11 and T40). The clip must be the recorded size, and ONE read
    must show it is the card's file apart from the 36 bytes of its orientation note. Those must hold either the
    card's bytes or the turn, unless this step was already half way with this clip: a write cut off by the power or
    a pulled drive can leave them half written, and everything else is proved. Then mark() is called (it writes
    down that this clip is half way, before the clip or any record changes), and only then are the 36 bytes
    written (to_card False: the turn; True: the card's own),
    and only those 36 are read back. Returns the fingerprint the file has afterwards, worked out in that one read.
    _NotOurs: not provably the backup's clip, nothing written. _PutBack: the write did not hold."""
    was, now = bytes.fromhex(t["was"]), bytes.fromhex(t["now"])
    st = os.lstat(path)
    if t.get("size") is not None and st.st_size != t["size"]:
        raise _NotOurs(SIZE_WHY)
    real, as_was, window, as_now = _hash_two(path, t["at"], was, now, both=True)
    if as_was != t["card_sha256"]:
        raise _NotOurs(UNDO_WHY if to_card else TURN_WHY)
    if window not in (was, now) and (t.get("status") not in ("planned", "written") or len(window) != len(was)):
        raise _NotOurs(NOTE_WHY)
    mark()
    want = was if to_card else now
    if window != want:
        # T2: a clip protected in the camera left a locked copy (backups made before v26). This is the backup's own
        # copy, just proved to be, so its lock mark is taken off; the card's own file is never asked.
        this_computer.clear_lock_mark(path)
        try:
            _write_window(path, t["at"], want, expect=window, same=_same_file(st))
        except OSError as e:
            if e.errno not in (errno.EPERM, errno.EACCES, errno.EROFS):
                raise
            with open(path, "rb") as f:             # refused: only called so once the 36 bytes are seen unchanged
                f.seek(t["at"])
                if f.read(len(window)) != window:
                    raise
            raise _Refused(str(e), window)
    return as_was if to_card else as_now


def _record_hash(records, original, current, new_sha, card_sha, turn):
    """The manifest and the index carry the file's hash as it is now, and the card's beside it."""
    mp = Path(records) / "manifest.json"
    m, _how = record_file.read(mp, prev=False, missing=None)
    ip = Path(records) / "index.json"
    ix, _how = record_file.read(ip, prev=False, missing=None)
    if m is None or ix is None:
        raise record_file.Unreadable(mp if m is None else ip, "not there")
    rec = m.get("files", {}).get(original)
    if rec is not None:
        rec["sha256"], rec["card_sha256"], rec["turned"] = new_sha, card_sha, turn
    _save_json(mp, m)
    for r in ix.get("photos", []):
        if (r.get("original") or r["file"]) == original or r["file"] == current:
            r["sha256"], r["card_sha256"], r["turned"] = new_sha, card_sha, turn
    _save_json(ip, ix)


def _list_twice(records):
    """B6 (review, Dec 24): the list of files is saved once per clip, so the version kept before it was always one clip
    behind: a backup carried on from it had the last clip's card fingerprint for the turned file. After the last clip it is
    saved once more, unchanged, so both say the same. Only where a version before is kept; never stops the step."""
    path = Path(records) / "manifest.json"
    before = record_file.prev_path(path)
    try:
        now = record_file.read(path, prev=False)[0]
        if now is not None and before.exists() and record_file.look(before, wait=0)[1] != now:
            _save_json(path, now)
    except OSError:
        pass


def _on_record_as_turned(records, original):
    try:
        m, _how = record_file.read(Path(records) / "manifest.json", prev=False, missing={})
    except OSError:
        return True
    rec = (m.get("files") or {}).get(original) or {}
    return bool(rec.get("turned")) or "card_sha256" in rec


def _key(name):
    return this_computer.name_key(str(name).replace("\\", "/").strip().strip("/")).casefold()


def _window_is(root, path, t, which):
    """Does the file at a clip's name hold the 36 bytes of its turn (which "now"), or the card's (which "was")?
    Reads only those 36."""
    try:
        if _linked(root, path):
            return False
        with open(path, "rb") as f:
            f.seek(t["at"])
            return f.read(36) == bytes.fromhex(t[which])
    except (OSError, KeyError, ValueError, TypeError):
        return False


def _only(plan, only):
    """The entries `--only "<clip>"` means: by the clip's name today, its name on the card, or either with its
    folder. (hits, turned among them)."""
    want = _key(only)
    hits = [t for t in plan if want in {_key(t["file"]), _key(t["original"]), _key(Path(t["file"]).name), _key(Path(t["original"]).name)}]
    return hits, [t for t in hits if t.get("status") == "written" or (t.get("status") == "checked" and t.get("turn"))]


def _part_way(records):
    """Was a rename, a join, the sort or the putting away of this backup cut off, and is it still to be finished
    (N10, T24, T34)? Then its clips are part way between two places. A turn that ran now would call the ones it can't
    find "left as they are" and the whole step finished, so they would stay on their side for good; and one it did
    turn no longer has the time and the bytes the cut-off work wrote down for it, so the rename that finishes later
    would say the photographer had saved it again. Never raises."""
    try:
        import second_copy                      # here, not at the top: it imports half the Assistant
        if second_copy.join_in_hand(records):
            return True
    except Exception:  # noqa: BLE001  (without it: the two logs below, and every write is proved all the same)
        pass
    records = Path(records)
    state, log = record_file.look(records / "settle-log.json")
    if state == "ok" and log.get("status") in ("planned", "folders moved", "records moving"):
        return True
    if (records / "settled.json").exists():
        return False
    state, log = record_file.look(records / "sort-log.json")
    return state == "ok" and bool(log.get("moves")) and not log.get("finished")


def _skipped(night, undo, waiting, part_way=False):
    """A rename still had the files when the wait ran out (N10), or this backup's own folders are part way between
    two places (part_way). An undo says so and changes nothing. The backup's own turn is skipped for this run with
    one plain line, the log notes the clips as owed (`waiting`: how many the
    look found to turn, None when it could not say), and the backup carries on: it is never a stopped backup. The
    next run of the step turns them, proved as every turn is."""
    if undo:
        print(OUR_WORDS["undo_part_way" if part_way else "undo_waiting"])
        return 1
    print(OUR_WORDS["part_way" if part_way else "nothing_waiting" if waiting == 0 else "waiting"])
    if not waiting:
        return 0
    try:
        from where import locate
        _root, records = locate(night)
        state, log = record_file.look(rotations_file(records))
        if state == "missing":
            log = {}
        # only where no run has written its clips down yet: a log that already holds them says itself which are
        # turned and which are not, and may be the plan of the very program at work (it is not "done" either, so
        # the next run looks again)
        if isinstance(log, dict) and state in ("ok", "missing") and not log.get("turns") and log.get("status") not in ("done", "turning", "undoing"):
            log["owed"] = {"since": datetime.now().isoformat(timespec="seconds"), "clips": waiting}
            _save_json(rotations_file(records), log)
    except Exception:  # noqa: BLE001  (the note is a courtesy; the backup carries on either way)
        pass
    return 0


def _look_first(night):
    """(known, waiting, away): the slow look at which way up each clip is, taken BEFORE the rename lock, so a rename of
    another shoot never waits for it. Only reads. The plan is made again under the lock (the files may have moved),
    with these answers kept. ({}, None, 0) when it can't be done now: then all of it happens under the lock. `away`:
    how many clips known to need a turn are not at their place right now (their folder is part way between two)."""
    known = {}
    try:
        from where import locate
        if record_file.look(rotations_file(locate(night)[1]))[0] not in ("ok", "missing"):
            return {}, None, 0                  # a log to be put back together: read the clips once, not twice
        root, _records, plan = _plan(night, known)[:3]
        away = [t for t in plan if t.get("status") == "left" and t.get("turn") and not t.get("asked") and not os.path.lexists(root / t["file"])]
        return known, len([t for t in plan if t.get("status") in ("planned", "written")]), len(away)
    except (OSError, ValueError, KeyError):
        return known, None, 0


def apply_rotations(night, dry_run=False, undo=False, only=None):
    """Turn the sideways clips of a backup upright (or back, with undo; `only` names one clip to put back).
    Prints one line per clip. 0 done or nothing to do, 1 a problem (the log says which clip, and everything else
    is as it was), 2 `only` names no clip, or more than one.

    One rename, join or turn at a time on this computer (N10): the step takes the rename lock to turn the clips
    and waits its turn as a rename does. A dry run only reads, and takes no lock."""
    if dry_run:
        return _guarded(night, True, undo, only)
    try:
        import join_shoots       # here, not at the top: join_shoots imports this file at its top
        import rename_shoot
        held, wait = join_shoots.held, rename_shoot.RENAME_WAIT
    except Exception:  # noqa: BLE001  (no lock to be had: carry on without one, as before)
        held = None
    if held is None:
        return _guarded(night, False, undo, only)
    known, waiting, away = ({}, None, 0) if undo else _look_first(night)
    with held(wait=wait) as got:
        if not got:
            return _skipped(night, undo, waiting)
        try:
            from where import locate
            between = _part_way(locate(night)[1])
        except (Exception, SystemExit):  # noqa: BLE001  (the step itself says what is wrong with the folder)
            between = False
        if between:
            return _skipped(night, undo, None if waiting is None else waiting + away, part_way=True)
        return _guarded(night, False, undo, only, known)


def _guarded(night, dry_run, undo, only, known=None):
    begun = []                                  # not empty once the first save is made: then "nothing was changed" is not said
    try:
        return _apply(night, dry_run, undo, only, known, begun)
    except record_file.Busy:
        print("STOP: " + OUR_WORDS["stopped_part_way" if begun else "busy"])
        return 1
    except record_file.Unreadable:
        print("STOP: " + OUR_WORDS["stopped_part_way" if begun else "cant_read"])
        return 1
    except OSError as e:
        if e.errno not in (errno.ENOSPC, errno.EDQUOT if hasattr(errno, "EDQUOT") else errno.ENOSPC, errno.EROFS, errno.EIO):
            raise
        print("STOP: " + OUR_WORDS["cant_save"])
        return 1


def _apply(night, dry_run, undo, only, known=None, begun=None):
    root, records, plan, old_log, how = _plan(night, known)
    log_path = rotations_file(records)
    log = dict(old_log, turns=plan, planned=datetime.now().isoformat(timespec="seconds"))
    if how == "rebuilt" and not dry_run:
        print(OUR_WORDS["rebuilt"])
    if undo:
        # a run cut off between its write and its note leaves a clip "planned" that already holds the turn: it is
        # half way, so an undo puts it back too, proved first like every other (T40)
        for t in plan:
            if t.get("status") == "planned" and _window_is(root, root / t["file"], t, "now"):
                t["status"] = "written"
        # a clip an earlier run changed and never proved ("written") is put back too, proved first (T40)
        todo = [t for t in plan if t.get("status") == "written" or (t.get("status") == "checked" and t.get("turn"))]
    else:
        todo = [t for t in plan if t.get("status") in ("planned", "written")]
    if only is not None:
        hits, mine = _only(plan, only)
        if len(mine) > 1 or not hits:
            print(OUR_WORDS["only_many" if hits else "only_none"].format(name=only))
            if not hits:
                print(OUR_WORDS["only_turned"])
            for t in (mine if hits else [x for x in plan if x.get("status") == "checked" and x.get("turn")]):
                print(f"  {t['file']}")
            return 2
        if not mine:
            print(OUR_WORDS["only_not_turned"].format(name=Path(hits[0]["file"]).name))
            return 0
        todo = mine
    if not [t for t in plan if t.get("turn") or t.get("why") == REBUILT_WHY]:
        print("No video clip on this card needs turning." if plan else "No video clips on this card.")
    for t in plan:
        if t.get("turn") and t.get("status") in ("planned", "checked", "written"):
            print(f"{Path(t['file']).name}: turn {t['turn']} ({t['how']})" + (": done" if t["status"] == "checked" and not undo else ""))
        elif t.get("why"):
            print(f"{Path(t['file']).name}: left as it is ({t['why']})")
    if dry_run:
        print(f"Dry run: {len(todo)} clip{'s' if len(todo) != 1 else ''} would be {'put back' if undo else 'turned'}. Nothing changed.")
        return 0

    # clips an earlier run had still to turn: putting ONE clip back never makes the step finished over them
    to_come = {t.get("original") for t in old_log.get("turns", []) if t.get("status") == "planned"} if only is not None else set()

    def unsettled():
        """A clip that was changed and never proved, or that failed its proof: the step is never called finished
        while there is one, by a turn or by an undo (T40). (Version 25 left a "problem" behind on a clip that a
        later run turned and checked: that one is settled.)"""
        return [t for t in log["turns"] if t.get("status") == "written" or (t.get("problem") and t.get("status") not in ("checked", "left"))
                or (t.get("status") == "planned" and t["original"] in to_come)]

    if not todo:
        if not undo:
            log["status"] = "done"
            log.pop("owed", None)
        # (an undo with nothing to put back never marks the step finished, T40: the status stays as it was)
        _save_json(log_path, log)
        return 0
    log["status"] = "undoing" if undo else "turning"
    log.pop("owed", None)
    _save_json(log_path, log)   # the log first, before any byte changes
    if begun is not None:
        begun.append(True)
    problems = 0
    name_of = lambda t: Path(t["file"]).name  # noqa: E731
    for t in todo:
        path = root / t["file"]
        if _linked(root, path):
            # N10: never written through, on any road (a file can be swapped for a link after it was planned). A
            # clip this step has already changed keeps its place in the log, so nothing claims it was put back.
            if t.get("status") == "planned":
                t.update(status="left", why=LINK_WHY)
                t.pop("problem", None)
            else:
                t["held"] = LINK_WHY
            print(f"{name_of(t)}: left as it is ({LINK_WHY})")
            _save_json(log_path, log)
            continue
        if _second_name(path):
            # v36: checked here for EVERY write, turning, undoing and finishing a cut-off run alike (a file can be
            # given a second name after it was planned or turned). Its status is left as it was, so nothing in the
            # records claims a change; the next run looks again.
            t["held"] = SECOND_NAME_WHY
            print(f"{name_of(t)}: left as it is ({SECOND_NAME_WHY})")
            _save_json(log_path, log)
            continue
        t.pop("held", None)
        began = t.get("status")

        def mark(t=t, began=began):
            """This clip is half way from here: written down BEFORE the clip or a record changes, so a run cut off
            anywhere after this is finished (or put back) by the next one, whichever way it was going (T40)."""
            if began == "written":
                return
            t["status"] = "written"
            try:
                _save_json(log_path, log)
            except OSError:
                t["status"] = began             # nothing has changed yet
                raise

        def as_the_card_has_it(why, line, t=t):
            """A turn the drive would not take, on a clip that holds the card's own bytes: left on its side, and the
            records are made to say so where they still called it turned (an undo that was cut off)."""
            if _on_record_as_turned(records, t["original"]):
                _record_hash(records, t["original"], t["file"], t["card_sha256"], t["card_sha256"], 0)
            t.update(status="left", why=why)
            t.pop("problem", None)
            print(line)

        def lists_not_saved(t=t):
            t["problem"] = "the backup's own lists could not be read or saved just now, so this clip is finished by the next run"
            print(f"PROBLEM: {name_of(t)}: {t['problem']}")
            return 1

        def half_written(t=t):
            t.update(status="written", problem=HALF_WHY)
            print(f"PROBLEM: {name_of(t)}: {t['problem']}")
            return 1

        was = bytes.fromhex(t["was"])
        try:
            # prove first, write second (D11): one full read, before the write; only the 36 bytes are read back
            after = _turn_one(path, t, undo, mark)
            if undo:
                if _on_record_as_turned(records, t["original"]):
                    _record_hash(records, t["original"], t["file"], after, t["card_sha256"], 0)
                if only is not None:            # they asked for this one clip: from here no later run turns it again
                    t.update(status="left", turn=0, sha256=after, asked=True, why=ASKED_WHY)
                else:
                    t.update(status="undone", sha256=after, undone=datetime.now().isoformat(timespec="seconds"))
                print(f"{name_of(t)}: put back as the card has it, checked")
            else:
                _record_hash(records, t["original"], t["file"], after, t["card_sha256"], t["turn"])
                t.update(status="checked", sha256=after, checked=datetime.now().isoformat(timespec="seconds"))
                print(f"{name_of(t)}: turned {t['turn']} degrees, checked against the card's record")
            t.pop("problem", None)
        except _NotOurs as e:
            why = str(e)
            t["status"] = began                 # nothing was written
            if began == "written" or (not undo and FAILED_PROOF_STOPS):
                # changed by an earlier run and not provable (T40), or no longer what the backup checked: nothing
                # is written, it stays a problem, and the step is not called finished
                problems += 1
                t["problem"] = why
                print(f"PROBLEM: {name_of(t)}: {why}")
            else:
                # no longer the clip the backup turned (their own newer file at that name): left, and said so
                t.update(status="left", why=why)
                t.pop("problem", None)
                print(f"{name_of(t)}: left as it is ({why})")
        except _Refused as e:
            if undo:
                # exactly as it was before this run; the next --undo tries again
                problems += 1
                t["status"] = began
                print(f"PROBLEM: {name_of(t)}: {REFUSED_UNDO_WHY}")
            elif e.window != was:
                problems += half_written()
            else:
                # the copy is proved to be the card's file, only still on its side: it never holds the backup up
                try:
                    as_the_card_has_it(REFUSED_WHY, f"{name_of(t)}: left as it is ({REFUSED_WHY})")
                except record_file.Unreadable:
                    problems += lists_not_saved()
        except _PutBack as e:
            problems += 1
            if e.ok and undo:
                # the clip is still turned, exactly as it was before this run: the records go on saying so, and
                # the next --undo tries again
                t["status"] = began
                print(f"PROBLEM: {name_of(t)}: {PUT_BACK_WHY}")
            elif e.ok and e.window == was:
                try:
                    as_the_card_has_it(PUT_BACK_WHY, f"PROBLEM: {name_of(t)}: {PUT_BACK_WHY}")
                except record_file.Unreadable:
                    lists_not_saved()
            else:
                half_written()
        except record_file.Unreadable:
            # the clip itself is proved; it is the backup's own lists that could not be read or saved just now
            problems += lists_not_saved()
        except OSError as e:
            if undo and isinstance(e, FileNotFoundError) and root.is_dir() and not os.path.lexists(path):
                # they have taken this clip out of the folder since: nothing to put back, and nothing is claimed
                t["held"] = GONE_WHY
                t.pop("problem", None)
                print(f"{name_of(t)}: left as it is ({GONE_WHY})")
            else:
                problems += 1
                t["problem"] = str(e)
                print(f"PROBLEM: {name_of(t)}: {e}")
        _save_json(log_path, log)
    if undo:
        log["turns"] = [dict(t, status="left", turn=0, how=t.get("how", "")) if t.get("status") == "undone" else t for t in log["turns"]]
        for t in log["turns"]:
            t.pop("undone", None)
    if problems and not undo and any(t.get("problem") in (TURN_WHY, SIZE_WHY) for t in todo):
        print(OUR_WORDS["keep_card"])
    left = unsettled()
    log["status"] = "done with problems" if problems or [t for t in left if t.get("problem")] else ("undoing" if undo and only is None else "turning") if left else "done"
    log["finished"] = datetime.now().isoformat(timespec="seconds")
    _save_json(log_path, log)
    _list_twice(records)
    return 1 if problems else 0


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "upright":
        # A backup whose clip stills were made before stills stood upright: each is made again from its clip (the
        # earlier still is set aside in groups/older/, never deleted). Only groups made of nothing but clips.
        from where import locate
        root, records = locate(sys.argv[2])
        for g in json.loads((records / "groups.json").read_text(encoding="utf-8"))["groups"]:
            if not g.get("files") or not all(is_clip(f) for f in g["files"]):
                continue
            done = []
            for f in g["files"]:
                cam = Path(f).stem.split("_", 2)[-1] if Path(f).stem.count("_") >= 2 else Path(f).stem
                pic = records / "groups" / f"{g['id']}_{cam}.jpg"
                if not pic.exists():
                    continue
                if "face" not in turns(pic.parent).get(pic.name, {}) and (root / f).is_file():
                    (pic.parent / "older").mkdir(exist_ok=True)
                    aside = pic.parent / "older" / pic.name
                    k = 2
                    while aside.exists():
                        aside = pic.parent / "older" / f"{pic.stem} ({k}).jpg"
                        k += 1
                    pic.rename(aside)
                    if not still(root / f, pic):
                        aside.rename(pic)   # could not make a new one: the earlier still goes back
                done.append(pic.name)
            borrow_turns(records / "groups", done)
            for n in done:
                t = turns(records / "groups").get(n, {})
                print(f"{n}: " + (f"turned {t['turn']} degrees" if t.get("turn") else "not turned") + f" ({t.get('from', 'not looked at')}); "
                      f"taken {t.get('at', '?')} s in, face score {t.get('face', '?')}")
    elif len(sys.argv) >= 3 and sys.argv[1] == "rotate":
        # Sideways clips stand up in the backup copy (the card is never changed; the log is written first).
        # --undo puts every turned clip back as the card has it; --undo --only "<clip>" puts one back (N9).
        usage = 'usage: clips.py rotate <a backup> [--dry-run] [--undo [--only "<clip>"]]'
        rest, flags, only = sys.argv[3:], set(), None
        while rest:
            if rest[0] == "--only" and len(rest) > 1 and only is None:
                only, rest = rest[1], rest[2:]
                continue
            flags.add(rest[0])
            rest = rest[1:]
        if flags - {"--dry-run", "--undo"} or (only is not None and ("--undo" not in flags or not only.strip())):
            sys.exit(usage)
        owed = _owed_on_the_report(sys.argv[2])
        code = apply_rotations(sys.argv[2], dry_run="--dry-run" in flags, undo="--undo" in flags, only=only)
        if owed is not None and _owed_on_the_report(sys.argv[2]) is None:
            # the clips a finished backup still owed are turned now, so its report stops saying they are not
            subprocess.run([sys.executable, str(HERE / "report_page.py"), str(owed)], capture_output=True, encoding="utf-8", errors="replace")
        sys.exit(code)
    elif len(sys.argv) == 3 and sys.argv[1] == "sheets":
        code = sheets(sys.argv[2])
        if code == 0:
            from where import locate
            print("\n".join(sheet_words(locate(sys.argv[2])[1])))
        elif code == 2:
            print("No pages to make: no group of only clips, or no stills on this computer yet.")
        sys.exit(code)
    elif len(sys.argv) == 3:
        print("made" if still(sys.argv[1], sys.argv[2]) else "no still")
    else:
        sys.exit("usage: clips.py <video> <still.jpg>   |   clips.py upright <a backup's records>   |   clips.py sheets <a backup>   |   clips.py rotate <a backup> [--dry-run] [--undo [--only \"<clip>\"]]")
