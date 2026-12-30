#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""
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
import this_computer
import record_file
VIDEO = {".mov", ".mp4", ".m4v", ".mxf", ".avi"}
PHOTOS_FOLDER, VIDEOS_FOLDER = "Photos", "Videos"


def is_clip(file):
    if isinstance(file, dict):
        file = file.get("original") or file.get("file") or ""
    return Path(str(file)).suffix.lower() in VIDEO


def count(files):
    files = list(files)
    c = sum(1 for f in files if is_clip(f))
    return len(files) - c, c


def words(photos, clips):
    p = f"{photos:,} photo{'' if photos == 1 else 's'}"
    c = f"{clips:,} video clip{'' if clips == 1 else 's'}"
    if photos and clips:
        return f"{p} and {c}"
    return c if clips else p


def words_for(files):
    return words(*count(files))


def recorded(path):
    from datetime import datetime
    try:
        video = _video()
        t = video.recorded_local(video.facts(path))
        if t and t.year >= 1990:
            return t.isoformat(timespec="seconds"), "the clip's header"
    except Exception:
        pass
    try:
        t = datetime.fromtimestamp(Path(path).stat().st_mtime)
        if t.year >= 1990:
            return t.isoformat(timespec="seconds"), "the file's own time"
    except (OSError, OverflowError, ValueError):
        pass
    return None, None


def _video():
    d = str(HERE.parent.parent / "assistant-make-a-reel" / "scripts")
    saved = list(sys.path)
    if d not in sys.path:
        sys.path.append(d)
    try:
        import video
        return video
    finally:
        sys.path[:] = saved + [x for x in sys.path if x not in saved]


UPRIGHT_JS = r"""
ObjC.import('Vision'); ObjC.import('Foundation');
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
READ_AS = {0: 1, 90: 6, 180: 3, 270: 8}


def see(pictures, turn=0):
    try:
        r = this_computer.mac_javascript(UPRIGHT_JS, [READ_AS.get(turn, 1), *[str(q) for q in pictures]], timeout=60)
        if not r or r[0] != 0:
            return []
        return json.loads(r[1])
    except Exception:
        return []


def face_score(seen):
    faces = [f for f in seen.get("faces", []) if f[1] >= 0.5]
    if not faces:
        return 0.0
    big = max(faces, key=lambda f: f[2])
    return float(big[3]) if len(big) > 3 else 0.0


def is_sure(seen):
    return bool([f for f in seen.get("faces", []) if f[1] >= 0.5] or seen.get("bodies"))


def best_moment(scores):
    if not scores:
        return 0
    mid = (len(scores) - 1) / 2
    top = max(scores)
    if top <= 0:
        return len(scores) // 2
    return min((i for i, x in enumerate(scores) if x >= top - 0.02), key=lambda i: abs(i - mid))


def turn_for(seen):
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
        if abs(dx) > 2 * abs(dy) and abs(dx) > 0.1:
            return 90 if dx < 0 else 270
        if dy < 0 and abs(dy) > 2 * abs(dx) and abs(dy) > 0.1:
            return 180
    return 0


def look(picture):
    seen = see([picture])
    if not seen:
        return 0, False
    return turn_for(seen[0]), is_sure(seen[0])


def rotate(picture, turn):
    if not turn or not this_computer.MAC:
        return False
    try:
        done = subprocess.run(["sips", "-r", str(turn), str(picture)], capture_output=True, timeout=30)
        return done.returncode == 0
    except Exception:
        return False


def turns_file(folder):
    return Path(folder) / "clip-turns.json"


def turns(folder):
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


MOMENTS = (0.12, 0.22, 0.32, 0.42, 0.5, 0.58, 0.68, 0.78, 0.88)


def _grab(video, src, f, times, scratch, name, edge):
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
        small, sfolder = _grab(video, src, f, times, scratch, name + " moments", 480) if this_computer.MAC else ([], None)
        have = [(t, q) for t, q in zip(times, small) if q]
        turn, sure, how, score, at = 0, False, "nobody to go by", 0.0, (times[len(times) // 2])
        if have:
            seen = see([q for _, q in have])
            if len(seen) == len(have):
                faces = [(max((x for x in sn["faces"] if x[1] >= 0.5), key=lambda x: x[2])[2], turn_for(sn)) for sn in seen
                         if [x for x in sn["faces"] if x[1] >= 0.5]]
                bodies = [turn_for(sn) for sn in seen if not sn["faces"] and sn["bodies"]]
                if faces:
                    turn, sure, how = max(faces)[1], True, "the people in it"
                elif bodies:
                    turn, sure, how = bodies[0], True, "the people in it"
                if turn:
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
        shutil.rmtree(folder, ignore_errors=True)
        try:
            scratch.rmdir()
        except OSError:
            pass
        return True
    except Exception:
        return False


SHEET_CLIPS_MOST = 96
SHEET_PER_PAGE = 12
SHEET_CELL = 240


def _three(video, src, into, name):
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
    from where import locate
    import sheet
    root, records = locate(night)
    groups = json.loads((records / "groups.json").read_text(encoding="utf-8"))["groups"]
    only = [g for g in groups if g.get("files") and all(is_clip(f) for f in g["files"])]
    if not only:
        return 2
    try:
        video = _video()
    except Exception:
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
            except Exception:
                pics, folder, length = [], None, 0
            turn, sure = 0, False
            for q in (pics[1:2] + pics[:1] + pics[2:]):
                turn, sure = look(q)
                if sure:
                    break
            mine.append({"n": n, "file": f, "group": g["id"], "seconds": round(length), "frames": [str(q) for q in pics],
                         "turn": turn if sure else 0, "sure": sure})
        known = [i for i, m in enumerate(mine) if m["sure"]]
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


IDENTITY = struct.pack(">9i", 65536, 0, 0, 0, 65536, 0, 0, 0, 1 << 30)
ROTATIONS = "clip-rotations.json"


def matrix_for(turn, w, h):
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
LINK_WHY = "it is a link to a file kept somewhere else, so it is left as it is"
SIZE_WHY = "not the size the backup recorded, so nothing in it was changed"
TURN_WHY = "the rest of the file does not match the backup's record, so nothing in it was changed"
PLAN_SIZE_WHY = "not the size the backup recorded, so it is left as it is"
HALF_WHY = "the drive did not keep what was written, and the clip could not be put back as it was"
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
FAILED_PROOF_STOPS = True
REBUILD_LOST_LOG = True


def _read_log(records):
    try:
        obj, how = record_file.read(rotations_file(records), prev=True, missing={})
        return (obj if isinstance(obj, dict) else {}), how
    except OSError:
        return {}, "cant"


def rotations(records):
    return _read_log(records)[0]


def _save_json(path, data):
    path = Path(path)
    prev = True if path.name == ROTATIONS else record_file.prev_path(path).exists()
    record_file.write_whole(path, data, prev=prev)


def rotations_done(records):
    d, how = _read_log(records)
    return how == "ok" and d.get("status") == "done"


def spelled_on_list(keys):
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
    try:
        m, _how = record_file.read(Path(records) / "manifest.json", missing={})
    except OSError:
        return []
    return [{"original": f, "turn": r["turned"], "status": "checked"} for f, r in (m.get("files") or {}).items()
            if isinstance(r, dict) and r.get("turned") and r.get("card_sha256") and is_clip(f)]


def turned(records):
    log, how = _read_log(records)
    if how == "cant":
        return _turned_by_manifest(records)
    got = [t for t in log.get("turns", []) if t.get("turn") and t.get("status") == "checked"]
    if got:
        try:
            files = (record_file.read(Path(records) / "manifest.json", missing={})[0] or {}).get("files") or {}
            got = [t for t in got if not isinstance(files.get(t.get("original")), dict) or files[t["original"]].get("turned")
                   or "card_sha256" in files[t["original"]]]
        except (OSError, AttributeError):
            pass
    return got


def turned_words(records):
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
    log = rotations(records)
    owed = log.get("owed")
    if not isinstance(owed, dict) or log.get("status") == "done" or not owed.get("clips"):
        return ""
    n = int(owed["clips"])
    one = n == 1
    return OUR_WORDS["owed"].format(n=f"{n:,}", s="" if one else "s", were="was" if one else "were",
                                    they_are="It is" if one else "They are", them="it" if one else "them")


def _owed_on_the_report(night):
    try:
        from where import locate
        records = locate(night)[1]
        return records if (records / "report.html").is_file() and _owed_words(records) else None
    except Exception:
        return None


def _turn_of(records, root, rec, sheet_turns, group_of):
    orig, cur = rec.get("original") or rec["file"], rec["file"]
    for key in (cur, orig):
        if key in sheet_turns:
            t = sheet_turns[key]
            if t.get("sure"):
                return t["turn"], "the people in it"
            if t.get("turn"):
                return t["turn"], "the clip beside it"
            break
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
    except Exception:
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
    for turn in (90, 180, 270):
        if matrix == matrix_for(turn, w, h):
            return turn
    return 0


def _rebuild(records, root, index, files, base):
    on_list = spelled_on_list(files)
    base_turns = {on_list(t.get("original")) or t.get("original"): t for t in (base or {}).get("turns", []) if isinstance(t, dict)}
    waiting = (base or {}).get("status") == "turning"
    turns = []
    for r in index.get("photos", []):
        if not is_clip(r):
            continue
        orig, cur = r.get("original") or r["file"], r["file"]
        orig = on_list(orig) or orig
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
                entry = dict(was, file=cur)
            elif "card_sha256" not in rec and not rec.get("turned"):
                continue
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
                    entry.pop("why")
                    entry.update(turn=turn, at=tm["at"], was=IDENTITY.hex(), now=tm["matrix"].hex(), size=size,
                                 card_sha256=rec["sha256"], status="written")
        if entry.get("status") == "left":
            entry["rebuilt"] = True
        turns.append(entry)
    return {"turns": turns, "status": "turning", "rebuilt": datetime.now().isoformat(timespec="seconds")}


def _work_log(records, root, index, files):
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
        for r in clip_recs:
            orig = card_name(r)
            o = old.get(orig) or {}
            if o.get("status") == "checked" and o.get("turn") and _window_is(root, root / r["file"], o, "was"):
                o["status"] = "written"

    def kept(orig):
        o = old.get(orig) or {}
        return o.get("status") == "checked" or (o.get("status") == "left" and (o.get("asked") or o.get("rebuilt")))

    turns_now, groups_order = {}, {}
    for r in clip_recs:
        orig = card_name(r)
        if kept(orig):
            turns_now[orig] = (old[orig]["turn"], old[orig]["how"])
            continue
        if orig not in known:
            looked = _turn_of(records, root, r, sheet_turns, group_of)
            if not (root / r["file"]).is_file():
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
            plan.append(dict(old[orig], file=r["file"]))
            continue
        turn, how_turn = turns_now[orig]
        entry = {"file": r["file"], "original": orig, "turn": turn or 0, "how": how_turn, "status": "left"}
        rec = files.get(orig) or {}
        if orig in old and old[orig].get("status") in ("planned", "written"):
            entry = dict(old[orig], file=r["file"])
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
            entry.update(status="left", why=SECOND_NAME_WHY)
            plan.append(entry)
            continue
        entry.update(status="planned", at=tm["at"], was=tm["matrix"].hex(), now=matrix_for(turn, tm["w"], tm["h"]).hex(),
                     size=size, card_sha256=rec.get("card_sha256") or rec["sha256"])
        plan.append(entry)
    return root, records, plan, log, how


def plan_rotations(night):
    return _plan(night)[:3]


def _hash_two(path, at, was, now, chunk=8 * 1024 * 1024, both=False):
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
    try:
        return os.stat(path).st_nlink > 1
    except OSError:
        return False


def _linked(root, path):
    if os.path.islink(path):
        return True
    try:
        top = os.path.normcase(os.path.realpath(root))
        return os.path.normcase(os.path.commonpath([top, os.path.normcase(os.path.realpath(path))])) != top
    except (OSError, ValueError):
        return True


class _NotOurs(Exception):
    pass


class _PutBack(Exception):
    def __init__(self, ok, window=b""):
        self.ok, self.window = ok, window
        super().__init__("the orientation note did not read back as written")


class _Refused(Exception):
    def __init__(self, why, window):
        self.window = window
        super().__init__(why)


def _same_file(st):
    if this_computer.WINDOWS:
        return (st.st_size, st.st_mtime_ns)
    return (st.st_ino, st.st_dev, st.st_size, st.st_mtime_ns)


def _write_window(path, at, data, expect=None, same=None):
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
        this_computer.clear_lock_mark(path)
        try:
            _write_window(path, t["at"], want, expect=window, same=_same_file(st))
        except OSError as e:
            if e.errno not in (errno.EPERM, errno.EACCES, errno.EROFS):
                raise
            with open(path, "rb") as f:
                f.seek(t["at"])
                if f.read(len(window)) != window:
                    raise
            raise _Refused(str(e), window)
    return as_was if to_card else as_now


def _record_hash(records, original, current, new_sha, card_sha, turn):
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
    try:
        if _linked(root, path):
            return False
        with open(path, "rb") as f:
            f.seek(t["at"])
            return f.read(36) == bytes.fromhex(t[which])
    except (OSError, KeyError, ValueError, TypeError):
        return False


def _only(plan, only):
    want = _key(only)
    hits = [t for t in plan if want in {_key(t["file"]), _key(t["original"]), _key(Path(t["file"]).name), _key(Path(t["original"]).name)}]
    return hits, [t for t in hits if t.get("status") == "written" or (t.get("status") == "checked" and t.get("turn"))]


def _part_way(records):
    try:
        import second_copy
        if second_copy.join_in_hand(records):
            return True
    except Exception:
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
        if isinstance(log, dict) and state in ("ok", "missing") and not log.get("turns") and log.get("status") not in ("done", "turning", "undoing"):
            log["owed"] = {"since": datetime.now().isoformat(timespec="seconds"), "clips": waiting}
            _save_json(rotations_file(records), log)
    except Exception:
        pass
    return 0


def _look_first(night):
    known = {}
    try:
        from where import locate
        if record_file.look(rotations_file(locate(night)[1]))[0] not in ("ok", "missing"):
            return {}, None, 0
        root, _records, plan = _plan(night, known)[:3]
        away = [t for t in plan if t.get("status") == "left" and t.get("turn") and not t.get("asked") and not os.path.lexists(root / t["file"])]
        return known, len([t for t in plan if t.get("status") in ("planned", "written")]), len(away)
    except (OSError, ValueError, KeyError):
        return known, None, 0


def apply_rotations(night, dry_run=False, undo=False, only=None):
    if dry_run:
        return _guarded(night, True, undo, only)
    try:
        import join_shoots
        import rename_shoot
        held, wait = join_shoots.held, rename_shoot.RENAME_WAIT
    except Exception:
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
        except (Exception, SystemExit):
            between = False
        if between:
            return _skipped(night, undo, None if waiting is None else waiting + away, part_way=True)
        return _guarded(night, False, undo, only, known)


def _guarded(night, dry_run, undo, only, known=None):
    begun = []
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
        for t in plan:
            if t.get("status") == "planned" and _window_is(root, root / t["file"], t, "now"):
                t["status"] = "written"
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

    to_come = {t.get("original") for t in old_log.get("turns", []) if t.get("status") == "planned"} if only is not None else set()

    def unsettled():
        return [t for t in log["turns"] if t.get("status") == "written" or (t.get("problem") and t.get("status") not in ("checked", "left"))
                or (t.get("status") == "planned" and t["original"] in to_come)]

    if not todo:
        if not undo:
            log["status"] = "done"
            log.pop("owed", None)
        _save_json(log_path, log)
        return 0
    log["status"] = "undoing" if undo else "turning"
    log.pop("owed", None)
    _save_json(log_path, log)
    if begun is not None:
        begun.append(True)
    problems = 0
    name_of = lambda t: Path(t["file"]).name
    for t in todo:
        path = root / t["file"]
        if _linked(root, path):
            if t.get("status") == "planned":
                t.update(status="left", why=LINK_WHY)
                t.pop("problem", None)
            else:
                t["held"] = LINK_WHY
            print(f"{name_of(t)}: left as it is ({LINK_WHY})")
            _save_json(log_path, log)
            continue
        if _second_name(path):
            t["held"] = SECOND_NAME_WHY
            print(f"{name_of(t)}: left as it is ({SECOND_NAME_WHY})")
            _save_json(log_path, log)
            continue
        t.pop("held", None)
        began = t.get("status")

        def mark(t=t, began=began):
            if began == "written":
                return
            t["status"] = "written"
            try:
                _save_json(log_path, log)
            except OSError:
                t["status"] = began
                raise

        def as_the_card_has_it(why, line, t=t):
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
            after = _turn_one(path, t, undo, mark)
            if undo:
                if _on_record_as_turned(records, t["original"]):
                    _record_hash(records, t["original"], t["file"], after, t["card_sha256"], 0)
                if only is not None:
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
            t["status"] = began
            if began == "written" or (not undo and FAILED_PROOF_STOPS):
                problems += 1
                t["problem"] = why
                print(f"PROBLEM: {name_of(t)}: {why}")
            else:
                t.update(status="left", why=why)
                t.pop("problem", None)
                print(f"{name_of(t)}: left as it is ({why})")
        except _Refused as e:
            if undo:
                problems += 1
                t["status"] = began
                print(f"PROBLEM: {name_of(t)}: {REFUSED_UNDO_WHY}")
            elif e.window != was:
                problems += half_written()
            else:
                try:
                    as_the_card_has_it(REFUSED_WHY, f"{name_of(t)}: left as it is ({REFUSED_WHY})")
                except record_file.Unreadable:
                    problems += lists_not_saved()
        except _PutBack as e:
            problems += 1
            if e.ok and undo:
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
            problems += lists_not_saved()
        except OSError as e:
            if undo and isinstance(e, FileNotFoundError) and root.is_dir() and not os.path.lexists(path):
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
                        aside.rename(pic)
                done.append(pic.name)
            borrow_turns(records / "groups", done)
            for n in done:
                t = turns(records / "groups").get(n, {})
                print(f"{n}: " + (f"turned {t['turn']} degrees" if t.get("turn") else "not turned") + f" ({t.get('from', 'not looked at')}); "
                      f"taken {t.get('at', '?')} s in, face score {t.get('face', '?')}")
    elif len(sys.argv) >= 3 and sys.argv[1] == "rotate":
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
