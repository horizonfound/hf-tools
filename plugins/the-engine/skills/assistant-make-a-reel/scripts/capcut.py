#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""
import argparse
import contextlib
import copy
import errno
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "studio-manager" / "scripts"))
import record_file
import pictures
import sound
import this_computer
import talking
this_computer.utf8_output()

HERE = Path(__file__).resolve().parent
REF = HERE.parent / "references" / "capcut"
US = 1_000_000
CANVAS = (1080, 1920)
PHOTO_LENGTH = 10_800_000_000
QUIT = "close" if this_computer.WINDOWS else "quit"


def say(msg):
    try:
        print(msg, flush=True)
    except BrokenPipeError:
        pass
    except OSError as e:
        if not (this_computer.WINDOWS and e.errno == errno.EINVAL):
            raise


def uid():
    return str(uuid.uuid4()).upper()


def now_us():
    return int(time.time() * US)


def default_store():
    if sys.platform == "darwin":
        return Path.home() / "Movies" / "CapCut" / "User Data" / "Projects" / "com.lveditor.draft"
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / "CapCut" / "User Data" / "Projects" / "com.lveditor.draft"
    return Path.home() / "CapCut" / "User Data" / "Projects" / "com.lveditor.draft"


def capcut_open():
    try:
        if sys.platform == "darwin":
            r = subprocess.run(["pgrep", "-x", "CapCut"], capture_output=True, encoding="utf-8", errors="replace")
            return r.returncode == 0
        if os.name == "nt":
            r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq CapCut.exe", "/FO", "CSV", "/NH"],
                               capture_output=True, encoding="utf-8", errors="replace", timeout=20,
                               creationflags=0x08000000)
            if r.returncode != 0:
                return None
            return '"capcut.exe"' in (r.stdout or "").lower()
    except (OSError, subprocess.SubprocessError):
        return None
    return None


def _windows_capcut_programs():
    local = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    apps = local / "CapCut" / "Apps"
    out = [apps / "CapCut.exe"]

    def version(p):
        return [int(x) if x.isdigit() else 0 for x in re.split(r"[.\-]", p.parent.name)]
    try:
        out += sorted(apps.glob("*/CapCut.exe"), key=version, reverse=True)
    except OSError:
        pass
    roaming = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
    menu = roaming / "Microsoft" / "Windows" / "Start Menu" / "Programs"
    out += [menu / "CapCut" / "CapCut.lnk", menu / "CapCut.lnk"]
    for pf in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)")):
        if pf:
            out.append(Path(pf) / "CapCut" / "CapCut.exe")
    return out


def launch():
    launch.slow = launch.missing = False
    try:
        if sys.platform == "darwin":
            r = subprocess.run(["open", "-a", "CapCut"], capture_output=True, encoding="utf-8", errors="replace",
                               timeout=20)
            if r.returncode == 0:
                return True, ""
            launch.missing = True
            return False, "CapCut isn't installed on this Mac"
        if os.name == "nt":
            for p in _windows_capcut_programs():
                if p.is_file():
                    os.startfile(str(p))
                    return True, ""
            launch.missing = True
            return False, "I couldn't find CapCut on this PC. Open it from the Start menu"
    except subprocess.TimeoutExpired:
        launch.slow = True
        return False, "CapCut didn't start within 20 seconds; it may still be starting"
    except OSError as e:
        return False, f"CapCut didn't start ({e})"
    return False, "I can't start CapCut on this computer"


launch.slow = launch.missing = False


def _windows_default_font():
    for prog in _windows_capcut_programs():
        if prog.suffix.lower() != ".exe":
            continue
        font = prog.parent / "Resources" / "Font" / "SystemFont" / "en.ttf"
        try:
            if font.is_file():
                return native(font)
        except OSError:
            pass
    return ""


def draft_file_name():
    return "draft_content.json" if os.name == "nt" else "draft_info.json"


def _read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def their_platform(store):
    best = None
    for d in store.iterdir() if store.is_dir() else []:
        for name in ("draft_info.json", "draft_content.json"):
            f = d / name
            if f.is_file():
                try:
                    mt = f.stat().st_mtime
                    if not best or mt > best[0]:
                        best = (mt, f)
                except OSError:
                    pass
    if not best:
        return None
    try:
        d = _read_json(best[1])
        return {k: d[k] for k in ("platform", "last_modified_platform", "version", "new_version") if k in d}
    except (OSError, ValueError, AttributeError, TypeError):
        return None


def _project_drafts(store):
    out = []
    for d in store.iterdir() if store.is_dir() else []:
        if not d.is_dir() or d.name.startswith("."):
            continue
        cands = [d / "draft_info.json", d / "draft_content.json"] + sorted((d / "Timelines").glob("*/draft_info.json"))
        files = [f for f in cands if f.is_file()]
        if files:
            f = max(files, key=lambda f: f.stat().st_mtime)
            out.append((f.stat().st_mtime, d, f))
    return sorted(out, reverse=True)


def capcut_songs(store):
    found, seen = [], set()
    for mt, folder, f in _project_drafts(store):
        try:
            d = _read_json(f)
        except (OSError, ValueError):
            continue
        if not isinstance(d, dict):
            continue
        mats = d.get("materials", {})
        by_id = {x.get("id"): (k, x) for k, v in mats.items() if isinstance(v, list) for x in v if isinstance(x, dict)}
        for t in d.get("tracks", []):
            if t.get("type") != "audio":
                continue
            for seg in t.get("segments", []):
                k, m = by_id.get(seg.get("material_id"), (None, None))
                if k != "audios" or m.get("type") != "music" or not m.get("music_id"):
                    continue
                if m["music_id"] in seen:
                    continue
                seen.add(m["music_id"])
                beats = next((x for r in seg.get("extra_material_refs", [])
                              for kk, x in [by_id.get(r, (None, None))] if kk == "beats"), None)
                found.append({"name": m.get("name") or "Untitled", "seconds": (m.get("duration") or 0) / US,
                              "path": m.get("path", ""), "present": bool(m.get("path")) and Path(m["path"]).is_file(),
                              "project": d.get("name") or folder.name, "folder": folder.name,
                              "material": m, "beats": beats})
    return found


def _jpeg_size(f):
    with open(f, "rb") as fh:
        if fh.read(2) != b"\xff\xd8":
            return None
        orient = 1
        while True:
            b = fh.read(1)
            while b and b != b"\xff":
                b = fh.read(1)
            while b == b"\xff":
                b = fh.read(1)
            if not b:
                return None
            marker = b[0]
            if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
                continue
            seg_len = struct.unpack(">H", fh.read(2))[0]
            data = fh.read(seg_len - 2)
            if marker == 0xE1 and data[:6] == b"Exif\x00\x00":
                orient = _exif_orientation(data[6:]) or 1
            if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                h, w = struct.unpack(">HH", data[1:5])
                return w, h, orient
            if marker == 0xDA:
                return None


def _exif_orientation(t):
    try:
        e = "<" if t[:2] == b"II" else ">"
        off = struct.unpack(e + "I", t[4:8])[0]
        n = struct.unpack(e + "H", t[off:off + 2])[0]
        for i in range(n):
            p = off + 2 + 12 * i
            tag, typ, cnt = struct.unpack(e + "HHI", t[p:p + 8])
            if tag == 0x0112:
                return struct.unpack(e + "H", t[p + 8:p + 10])[0]
    except struct.error:
        return None
    return None


def photo_size(f):
    f = str(f)
    try:
        if f.lower().endswith((".jpg", ".jpeg")):
            r = _jpeg_size(f)
            if r:
                w, h, o = r
                return (h, w) if o in (5, 6, 7, 8) else (w, h)
        if f.lower().endswith(".png"):
            with open(f, "rb") as fh:
                head = fh.read(24)
            if head[:8] == b"\x89PNG\r\n\x1a\n":
                return struct.unpack(">II", head[16:24])
    except OSError:
        pass
    got = pictures.size_of(f)
    return (int(got[0]), int(got[1])) if got else (0, 0)


def cover_scale(w, h):
    if not w or not h:
        return 1.0
    cw, ch = CANVAS
    fit = min(cw / w, ch / h)
    fill = max(cw / w, ch / h)
    return round(fill / fit, 6)


fill_scale = cover_scale


def song_length(path):
    p = str(path)
    d = sound.duration(p)
    if d:
        return float(f"{d:f}")
    if shutil.which("afinfo"):
        try:
            r = subprocess.run(["afinfo", p], capture_output=True, encoding="utf-8", errors="replace", timeout=60)
        except subprocess.TimeoutExpired:
            r = None
        m = re.search(r"estimated duration:\s*([\d.]+)", r.stdout) if r else None
        if m:
            return float(m.group(1))
    if shutil.which("ffprobe"):
        try:
            r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                                "default=nw=1:nk=1", p], capture_output=True, encoding="utf-8", errors="replace", timeout=60)
            return float(r.stdout.strip())
        except (ValueError, subprocess.TimeoutExpired):
            pass
    if p.lower().endswith(".wav"):
        import wave
        try:
            with wave.open(p, "rb") as w:
                return w.getnframes() / w.getframerate()
        except (OSError, EOFError, wave.Error, ZeroDivisionError, RuntimeError, struct.error):
            pass
    return 0.0


def load_parts():
    t = json.loads((REF / "draft_info.template.json").read_text(encoding="utf-8"))
    m = json.loads((REF / "draft_meta_info.template.json").read_text(encoding="utf-8"))
    p = json.loads((REF / "parts.json").read_text(encoding="utf-8"))
    return t, m, p


def tr(start, dur):
    return {"start": int(round(start * US)), "duration": int(round(dur * US))}


def us_f(frames, fps=30.0):
    return int(round(frames * US / fps))


def tr_f(start_f, dur_f, fps=30.0):
    a, b = us_f(start_f, fps), us_f(start_f + dur_f, fps)
    return {"start": a, "duration": b - a}


def _start_draft(plan, parts, platform):
    d = copy.deepcopy(parts[0])
    if platform:
        d.update(copy.deepcopy(platform))
    elif os.name == "nt":
        import platform as _platform
        for k in ("platform", "last_modified_platform"):
            if isinstance(d.get(k), dict):
                d[k] = dict(d[k], os="windows", os_version=_platform.version())
    draft_id = uid()
    d["id"] = draft_id
    d["name"] = plan["name"]
    d["canvas_config"] = {"background": None, "height": CANVAS[1], "ratio": "original", "width": CANVAS[0]}
    return d, draft_id


def _segment(P, mats, material_id, target, source, scale=1.0):
    refs = []
    for ex in P["photo_extras"]:
        item = copy.deepcopy(ex["item"])
        item["id"] = uid()
        mats[ex["list"]].append(item)
        refs.append(item["id"])
    seg = copy.deepcopy(P["photo_segment"])
    seg.update({"id": uid(), "material_id": material_id, "extra_material_refs": refs,
                "target_timerange": target, "source_timerange": source})
    seg["clip"]["scale"] = {"x": scale, "y": scale}
    seg["uniform_scale"] = {"on": True, "value": 1.0}
    return seg


def _text(P, mats, text, target, font=None, size=1.0, color=None, box=None):
    tm = copy.deepcopy(P["text_material"])
    tm["id"] = uid()
    if box:
        tm.update(background_style=BOX_EACH_LINE, background_color=box, check_flag=int(tm.get("check_flag") or 0) | BOX_ON)
    if os.name == "nt" and str(tm.get("font_path", "")).startswith("/Applications/"):
        tm["font_path"] = _windows_default_font()
    content = json.loads(tm["content"])
    style = content["styles"][0]
    style["range"] = [0, len(text)]
    if font:
        tm["font_path"] = font
        style["font"] = {"id": "", "path": font}
    if font or size != 1.0:
        style["size"] = round(float(style.get("size") or 12.0) * size, 3)
    if color:
        style["fill"]["content"]["solid"]["color"] = list(color)
    content["styles"] = [style]
    content["text"] = text
    tm["content"] = json.dumps(content, ensure_ascii=False)
    mats["texts"].append(tm)
    ts = copy.deepcopy(P["text_segment"])
    ts.update({"id": uid(), "material_id": tm["id"], "target_timerange": target})
    return ts


def _finish_meta(meta, draft_id, name, duration, meta_items):
    m = copy.deepcopy(meta)
    m["draft_id"] = draft_id
    m["draft_name"] = name
    m["tm_duration"] = duration
    first = next((x for x in m["draft_materials"] if x["type"] == 0), None)
    if first is not None:
        for it in meta_items:
            first["value"].append({
                "ai_group_type": "", "create_time": it["t"], "duration": it["duration"], "enter_from": 0,
                "extra_info": it["extra_info"], "file_Path": it["file_Path"], "height": it["height"],
                "id": str(uuid.uuid4()), "import_time": it["t"], "import_time_ms": it["t"] * US,
                "item_source": 1, "material_color_tag": "", "md5": "", "metetype": it["metetype"],
                "roughcut_time_range": {"duration": -1, "start": -1},
                "sub_time_range": {"duration": -1, "start": -1}, "type": 0, "width": it["width"]})
    return m


WORDS_SIZE = round(6.1 / (4.6 * 16 / 9), 3)
WORDS_BLACK = (0.078, 0.078, 0.078)
BOX_EACH_LINE = 2
BOX_ON = 16
WORDS_BOX = {"whitebox": "#000000", "blackbox": "#FFFFFF"}


def build(plan, parts, platform):
    draft, meta, P = parts
    d, draft_id = _start_draft(plan, parts, platform)
    mats = d["materials"]
    meta_items = []
    t0 = int(time.time())

    vtrack = copy.deepcopy(P["video_track"])
    vtrack["id"] = uid()
    vtrack["segments"] = []
    end = 0.0
    end_us = 0
    fps = float(d.get("fps") or 30.0)
    for ph in plan["photos"]:
        is_clip = bool(ph.get("clip"))
        w, h = ph.get("w") or 0, ph.get("h") or 0
        if not (w and h) and not is_clip:
            w, h = photo_size(ph["path"])
        mat = copy.deepcopy(P["photo_material"])
        mat.update({"id": uid(), "path": native(ph["path"]), "material_name": Path(ph["path"]).stem,
                    "width": w, "height": h, "duration": PHOTO_LENGTH, "type": "photo"})
        if is_clip:
            mat.update({"type": "video", "duration": int(round(float(ph["length"]) * US)), "has_audio": True})
        mats["videos"].append(mat)
        s = ph.get("scale") or (fill_scale(w, h) if ph.get("fill", True) else 1.0)
        target = tr_f(ph["start_f"], ph["dur_f"], fps) if "start_f" in ph else tr(ph["start"], ph["dur"])
        fr = ph.get("frame") if not is_clip and ph.get("fill", True) and w and h else None
        if fr:
            zoom = max(1.0, min(4.0, float(fr.get("zoom") or 1.0)))
            s = s * zoom
        seg = _segment(P, mats, mat["id"], target, {"start": 0, "duration": target["duration"]}, s)
        if fr:
            seg["clip"]["transform"] = frame_xy(w, h, s, fr)
        if is_clip:
            src_us = int(round(float(ph["src"]) * US))
            have = int(round(float(ph["length"]) * US)) - src_us
            seg["source_timerange"] = {"start": src_us, "duration": target["duration"]}
            if 0 < have < target["duration"] - 1000:
                seg["source_timerange"]["duration"] = have
                _set_speed(seg, mats, have / target["duration"])
            seg["volume"] = 0.0 if plan.get("song") else 1.0
        vtrack["segments"].append(seg)
        end = max(end, ph["start"] + ph["dur"])
        end_us = max(end_us, target["start"] + target["duration"])
        meta_items.append({"duration": int(round(float(ph["length"]) * US)) if is_clip else 5 * US,
                           "extra_info": Path(ph["path"]).name, "file_Path": native(ph["path"]),
                           "height": h, "width": w, "metetype": "video" if is_clip else "photo", "t": t0})
    d["tracks"].append(vtrack)

    hook = plan.get("hook")
    if hook and hook.get("text"):
        hook_us = us_f(hook["dur_f"], fps) if hook.get("dur_f") else int(round(hook.get("dur", 2.5) * US))
        look = hook.get("look") if isinstance(hook.get("look"), dict) else None
        if look is None:
            ts = _text(P, mats, hook["text"], {"start": 0, "duration": min(hook_us, end_us)})
        else:
            hx, hy = _held(look.get("x"), CAP_LIMITS[0], CAP_LIMITS[1], 0.5), _held(look.get("y"), CAP_LIMITS[0], CAP_LIMITS[1], 0.24)
            hs = _held(look.get("size"), SIZE_LIMITS[0], SIZE_LIMITS[1], 1.0)
            ts = _text(P, mats, hook["text"], {"start": 0, "duration": min(hook_us, end_us)}, hook.get("font_file"), WORDS_SIZE,
                       WORDS_BLACK if str(look.get("style")).startswith("black") else None, WORDS_BOX.get(str(look.get("style"))))
            ts["clip"]["transform"] = {"x": round((hx - 0.5) * 2, 6), "y": round((0.5 - hy) * 2, 6)}
            ts["clip"]["scale"] = {"x": hs, "y": hs}
        tt = copy.deepcopy(P["text_track"])
        tt.update({"id": uid(), "segments": [ts]})
        d["tracks"].append(tt)

    texts = [t for t in (plan.get("texts") or []) if isinstance(t, dict) and str(t.get("text") or "").strip()]
    if texts:
        tp = plan.get("text_pos") if isinstance(plan.get("text_pos"), dict) else {}
        tp = {k: _held(tp.get(k), CAP_LIMITS[0], CAP_LIMITS[1], {"x": 0.5, "y": 0.16}[k]) for k in ("x", "y")}
        tsz = _held(plan.get("text_size") or 1, SIZE_LIMITS[0], SIZE_LIMITS[1], 1.0)
        where = {"x": round((tp["x"] - 0.5) * 2, 6), "y": round((0.5 - tp["y"]) * 2, 6)}
        rows = {}
        for t in texts:
            rows.setdefault(int(t.get("row") or 0), []).append(t)
        end_f = int(round(end_us * fps / US)) if end_us else None
        for r in sorted(rows):
            tt = copy.deepcopy(P["text_track"])
            tt.update({"id": uid(), "segments": []})
            for t in sorted(rows[r], key=lambda z: z["start_f"]):
                a_f, d_f = int(t["start_f"]), int(t["dur_f"])
                if end_f is not None:
                    d_f = min(d_f, max(0, end_f - a_f))
                if d_f <= 0:
                    continue
                ts = _text(P, mats, str(t["text"]), tr_f(a_f, d_f, fps), t.get("font_file"), t.get("font_size") or 1.0)
                if ts.get("clip"):
                    ts["clip"]["transform"] = {"x": where["x"], "y": round(where["y"] - r * 0.12 * tsz, 6)}
                    ts["clip"]["scale"] = {"x": tsz, "y": tsz}
                tt["segments"].append(ts)
            if tt["segments"]:
                d["tracks"].append(tt)

    song = plan.get("song")
    if song:
        length = song.get("length") or song_length(song["path"])
        dur = min(end, max(0.0, length - song.get("from", 0.0))) if length else end
        aid = uid()
        refs = []
        if song.get("capcut_material"):
            m = copy.deepcopy(song["capcut_material"])
            m["id"] = aid
            mats["audios"].append(m)
            wanted = ("speeds", "placeholder_infos", "sound_channel_mappings", "vocal_separations")
            for ex in P["photo_extras"]:
                if ex["list"] in wanted:
                    item = copy.deepcopy(ex["item"])
                    item["id"] = uid()
                    mats[ex["list"]].append(item)
                    refs.append(item["id"])
            if song.get("capcut_beats"):
                b = copy.deepcopy(song["capcut_beats"])
                b["id"] = uid()
                mats["beats"].append(b)
                refs.insert(2, b["id"])
        else:
            mats["audios"].append({
                "app_id": 0, "category_id": "", "category_name": "local", "check_flag": 1,
                "copyright_limit_type": "none", "duration": int(round((length or end) * US)), "effect_id": "",
                "formula_id": "", "id": aid, "intensifies_path": "", "is_ai_clone_tone": False,
                "is_text_edit_overdub": False, "is_ugc": False, "local_material_id": aid.lower(),
                "music_id": aid.lower(), "name": Path(song["path"]).name, "path": native(song["path"]), "query": "",
                "request_id": "", "resource_id": "", "search_id": "", "source_from": "", "source_platform": 0,
                "team_id": "", "text_id": "", "tone_category_id": "", "tone_category_name": "", "tone_effect_id": "",
                "tone_effect_name": "", "tone_platform": "", "tone_second_category_id": "",
                "tone_second_category_name": "", "tone_speaker": "", "tone_type": "", "type": "extract_music",
                "video_id": "", "wave_points": []})
            for ex in P["photo_extras"]:
                if ex["list"] in ("speeds", "sound_channel_mappings", "vocal_separations", "loudnesses"):
                    item = copy.deepcopy(ex["item"])
                    item["id"] = uid()
                    mats[ex["list"]].append(item)
                    refs.append(item["id"])
        if song.get("fade_out"):
            fid = uid()
            mats["audio_fades"].append({"fade_in_duration": 0, "fade_out_duration": int(song["fade_out"] * US),
                                        "fade_type": 0, "id": fid, "type": "audio_fade"})
            refs.append(fid)
        aseg = copy.deepcopy(P["photo_segment"])
        src0 = us_f(song["from_f"], fps) if song.get("from_f") is not None else int(round(song.get("from", 0.0) * US))
        a_dur = min(end_us, int(round(dur * US))) if length else end_us
        aseg.update({"id": uid(), "material_id": aid, "extra_material_refs": refs, "clip": None,
                     "hdr_settings": None, "uniform_scale": None, "render_index": 0, "track_render_index": 0,
                     "target_timerange": {"start": 0, "duration": a_dur},
                     "source_timerange": {"start": src0, "duration": a_dur},
                     "volume": 1.0, "enable_lut": False, "enable_adjust": False})
        d["tracks"].append({"attribute": 0, "flag": 0, "id": uid(), "is_default_name": True, "name": "",
                            "segments": [aseg], "type": "audio"})
        meta_items.append({"duration": int(round((length or end) * US)),
                           "extra_info": song.get("name") or Path(song["path"]).name,
                           "file_Path": native(song["path"]), "height": 0, "width": 0, "metetype": "music", "t": t0})

    d["duration"] = end_us
    d["update_time"] = now_us()
    return d, _finish_meta(meta, draft_id, plan["name"], d["duration"], meta_items)


PUNCH = talking.ZOOM_AMOUNT["punch"]["medium"]
ZOOM_TO = talking.ZOOM_AMOUNT["zoom"]["medium"]
ME_DEFAULT = {"x": (50 + CANVAS[0] * 0.36 / 2) / CANVAS[0],
              "y": (CANVAS[1] - 60 - CANVAS[1] * 0.36 / 2) / CANVAS[1], "w": 0.36}
CAP_DEFAULT = {"x": 0.5, "y": 0.71}
MIN_VIDEO_STRETCH = 0.1
SLACK = 1e-3
ZOOM_CLOCK = "video"
ZOOM_STEP = 0.15
ZOOM_MIN_STEPS = 4
ZOOM_MAX_STEPS = 40


CIRCLE_AS = "mask"
MASK_INI = ("Config", "Modules", "complex_video_mask.ini")
MASK_SECTION = "Circle"
ME_CIRCLE = {"x": (50 + CANVAS[0] * talking.ME_CIRCLE_W / 2) / CANVAS[0],
             "y": (CANVAS[1] - 60 - CANVAS[0] * talking.ME_CIRCLE_W / 2) / CANVAS[1],
             "w": talking.ME_CIRCLE_W}
CIRCLE_MASK = {
    "category": "video", "category_id": "", "category_name": "",
    "config": {"aspectRatio": 1.0, "centerX": 0.0, "centerY": 0.0, "expansion": 0.0, "feather": 0.0, "height": 1.0,
               "invert": False, "rotation": 0.0, "roundCorner": 0.0, "width": 1.0},
    "id": "", "name": "Circle", "path": "", "platform": "all", "position_info": "", "resource_id": "",
    "resource_type": "circle", "type": "mask"}


def _qt_unescape(text):
    out, i, n = bytearray(), 0, len(text)
    simple = {"n": 10, "r": 13, "t": 9, "v": 11, "f": 12, "a": 7, "b": 8, "0": 0}
    while i < n:
        c = text[i]
        if c != "\\" or i + 1 >= n:
            out += c.encode("utf-8")
            i += 1
            continue
        e = text[i + 1]
        if e == "x":
            j = i + 2
            while j < n and j < i + 4 and text[j] in "0123456789abcdefABCDEF":
                j += 1
            if j == i + 2:
                out += b"x"
            else:
                out.append(int(text[i + 2:j], 16))
            i = j
        elif e in simple:
            out.append(simple[e])
            i += 2
        else:
            out += e.encode("utf-8")
            i += 2
    return bytes(out)


def _qt_string_after(blob, key):
    k = key.encode("utf-16-be")
    at = blob.find(k)
    if at < 0:
        return None
    j = at + len(k)
    if blob[j:j + 4] != b"\0\0\0\n":
        return None
    size = int.from_bytes(blob[j + 4:j + 8], "big")
    if not (0 < size <= 4096) or j + 8 + size > len(blob):
        return None
    try:
        return blob[j + 8:j + 8 + size].decode("utf-16-be")
    except UnicodeDecodeError:
        return None


def mask_resource(store, section):
    global MASK_SECTION
    was = MASK_SECTION
    try:
        MASK_SECTION = section
        return circle_mask_resource(store)
    finally:
        MASK_SECTION = was


RECT_MASK = dict(CIRCLE_MASK, name="Rectangle", resource_type="rectangle")
BOX_ROUND = 0.12


def box_copy(vw, vh, me, rg):
    cw, ch = CANVAS
    f = fit_scale(vw, vh)
    if not f:
        return 1.0, canvas_xy(me["x"] * cw, me["y"] * ch), None
    across = me["w"] * cw
    scale = across / (f * max(1e-6, float(rg["w"])) * vw)
    px = f * scale
    mx, my = float(rg["x"]) + float(rg["w"]) / 2, float(rg["y"]) + float(rg["h"]) / 2
    cx = me["x"] * cw - (mx - 0.5) * vw * px
    cy = me["y"] * ch - (my - 0.5) * vh * px
    conf = {"centerX": round((mx - 0.5) * 2, 6), "centerY": round((0.5 - my) * 2, 6),
            "width": round(float(rg["w"]), 6), "height": round(float(rg["h"]), 6),
            "aspectRatio": round((float(rg["w"]) * vw) / max(1e-6, float(rg["h"]) * vh), 6)}
    return round(scale, 6), canvas_xy(cx, cy), conf


def circle_mask_resource(store):
    if CIRCLE_AS != "mask":
        return None
    try:
        ini = Path(store).parent.parent.joinpath(*MASK_INI)
        text = ini.read_text(encoding="utf-8", errors="replace")
    except (OSError, ValueError):
        return None
    body, inside = None, False
    for line in text.splitlines():
        t = line.strip()
        if t.startswith("[") and t.endswith("]"):
            inside = t[1:-1] == MASK_SECTION
        elif inside and t.startswith("data="):
            body = t[len("data="):].strip()
            break
    if not body:
        return None
    if len(body) >= 2 and body[0] == '"' and body[-1] == '"':
        body = body[1:-1]
    if not body.startswith("@Variant(") or not body.endswith(")"):
        return None
    blob = _qt_unescape(body[len("@Variant("):-1])
    rid, eid, where = (_qt_string_after(blob, k) for k in ("resourceID", "effectID", "path"))
    if not rid or not rid.isdigit() or not where:
        return None
    if not os.path.isdir(where):
        return None
    return {"resource_id": rid, "effect_id": eid or "", "path": where}


def circle_copy(vw, vh, me, crop):
    cw, ch = CANVAS
    f = fit_scale(vw, vh)
    across = me["w"] * cw
    side = max(1e-6, float(crop["s"])) * vw
    if not f:
        return 1.0, canvas_xy(me["x"] * cw, me["y"] * ch), None
    scale = across / (f * side)
    px = f * scale
    cx = me["x"] * cw - (crop["x"] - 0.5) * vw * px
    cy = me["y"] * ch - (crop["y"] - 0.5) * vh * px
    conf = {"centerX": round((crop["x"] - 0.5) * 2, 6), "centerY": round((0.5 - crop["y"]) * 2, 6),
            "width": round(side / vw, 6), "height": round(side / vh, 6)}
    return round(scale, 6), canvas_xy(cx, cy), conf


def fit_scale(w, h):
    if not w or not h:
        return 0.0
    return min(CANVAS[0] / w, CANVAS[1] / h)


def box_scale(w, h, across):
    f = fit_scale(w, h)
    if not f or not across:
        return 1.0
    return round(across / (w * f), 6)


def frame_xy(w, h, scale, fr):
    cw, ch = CANVAS
    fit = min(cw / w, ch / h)
    W, H = w * fit * scale, h * fit * scale
    x = max(0.0, min(1.0, float(fr.get("x", 0.5))))
    y = max(0.0, min(1.0, float(fr.get("y", 0.5))))
    left, top = -x * (W - cw), -y * (H - ch)
    return canvas_xy(left + W / 2, top + H / 2)


def canvas_xy(cx, cy):
    cw, ch = CANVAS
    return {"x": round((cx - cw / 2) / (cw / 2), 6), "y": round((ch / 2 - cy) / (ch / 2), 6)}


def default_place(spot, w, h):
    if spot == "center":
        return {"x": 0.5, "y": 0.44, "w": 0.704}
    tall = 0.352 * (CANVAS[0] / CANVAS[1]) * (h / w if w and h else 1.0)
    return {"x": 1 - 0.046 - 0.176, "y": 0.073 + tall / 2, "w": 0.352}


BOX_LIMITS = {"x": (-0.5, 1.5), "y": (-0.5, 1.5), "w": (0.08, 2.0)}
CAP_LIMITS = (0.02, 0.98)
SIZE_LIMITS = (0.4, 3.0)


def _held(v, lo, hi, default):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return default
    if v != v or v in (float("inf"), float("-inf")):
        return default
    return min(hi, max(lo, v))


def _held_box(box, default):
    if not isinstance(box, dict):
        return dict(default)
    return {k: _held(box.get(k), BOX_LIMITS[k][0], BOX_LIMITS[k][1], default[k]) for k in ("x", "y", "w")}


def _zoom_times(source, target):
    if ZOOM_CLOCK == "clip":
        return 0, target["duration"]
    return source["start"], source["start"] + source["duration"]


def zoom_keyframes(P, t0, t1, v0, v1, between=()):
    prop = copy.deepcopy(P["scale_keyframe"]["property"])
    prop["id"] = uid()
    for t, v in [(t0, v0)] + list(between) + [(t1, v1)]:
        k = copy.deepcopy(P["scale_keyframe"]["keyframe"])
        k.update({"id": uid(), "time_offset": int(t), "values": [v]})
        prop["keyframe_list"].append(k)
    return [prop]


def zoom_move_frames(z, span, fps):
    secs = talking.zoom_move(z, span / fps)
    if secs <= 0:
        return 0
    return max(1, min(int(span), int(round(secs * fps))))


def zoom_points(za, move, a, b, fps):
    steps = max(ZOOM_MIN_STEPS, min(ZOOM_MAX_STEPS, int(math.ceil(move / fps / ZOOM_STEP))))
    steps = max(1, min(steps, move))
    grid = {za + int(round(i * move / steps)) for i in range(steps + 1)}
    return sorted({a, b} | {f for f in grid if a < f < b})


def zoom_scale(z, f, za, move):
    end = talking.zoom_amount(z)
    if move <= 0 or f >= za + move:
        return end
    return 1.0 + (end - 1.0) * talking.ease((f - za) / move)


def overlay_track(P, segs, k):
    t = copy.deepcopy(P["video_track"])
    t["id"] = uid()
    t["flag"] = 2
    t["segments"] = sorted(segs, key=lambda x: x["target_timerange"]["start"])
    for sg in t["segments"]:
        sg["render_index"] = k + 1
        sg["track_render_index"] = k
    return t


def _set_speed(seg, mats, speed):
    if speed == 1.0:
        return
    seg["speed"] = speed
    for sp in mats.get("speeds", []):
        if sp["id"] in seg["extra_material_refs"]:
            sp["speed"] = speed


def _piece_speed(p):
    try:
        v = float(p.get("speed") or 1.0)
    except (TypeError, ValueError):
        return 1.0
    return v if v > 0 else 1.0


def talking_grid(pieces, fps=30.0, length=0.0):
    out, at = [], 0
    for p in pieces:
        b = max(at + 1, int(round((float(p["at"]) + float(p["dur"])) * fps)))
        if length:
            room = int((float(length) - float(p["from"])) / _piece_speed(p) * fps + 1e-6)
            b = min(b, at + max(1, room))
        out.append((at, b))
        at = b
    return out


def _on_grid(t, pieces, grid):
    for p, (a, b) in zip(pieces, grid):
        s, e = float(p["at"]), float(p["at"]) + float(p["dur"])
        if t <= s + SLACK:
            return a
        if t < e - SLACK:
            return a + int(round((t - s) / (e - s) * (b - a)))
    return grid[-1][1] if grid else 0


def build_talking(plan, parts, platform):
    draft, meta, P = parts
    d, draft_id = _start_draft(plan, parts, platform)
    mats = d["materials"]
    fps = float(d.get("fps") or 30.0)
    cw, ch = CANVAS
    t0 = int(time.time())
    V = plan["video"]
    vw, vh, length = int(V.get("w") or 0), int(V.get("h") or 0), float(V.get("length") or 0)
    pieces = list(plan["pieces"])
    zooms = plan.get("zooms") or []
    grid = talking_grid(pieces, fps, length)
    total = grid[-1][1] if grid else 0
    meta_items, listed = [], set()

    def note(path, w, h, kind, dur_us):
        if native(path) not in listed:
            listed.add(native(path))
            meta_items.append({"duration": dur_us, "extra_info": Path(path).name, "file_Path": native(path),
                               "height": h, "width": w, "metetype": kind, "t": t0})

    def material(path, w, h, video_length=None):
        mat = copy.deepcopy(P["photo_material"])
        mat.update({"id": uid(), "path": native(path), "material_name": Path(path).stem, "width": w, "height": h,
                    "duration": PHOTO_LENGTH, "type": "photo"})
        if video_length is not None:
            mat.update({"type": "video", "duration": int(round(video_length * US)), "has_audio": True})
        mats["videos"].append(mat)
        note(path, w, h, "photo" if video_length is None else "video",
             5 * US if video_length is None else int(round(video_length * US)))
        return mat

    vmat = material(V["path"], vw, vh, length)
    fill = cover_scale(vw, vh)

    def frames(z):
        on = [g for p, g in zip(pieces, grid) if p.get("zoom") == z]
        return min(a for a, _ in on), max(b for _, b in on)

    main = copy.deepcopy(P["video_track"])
    main["id"] = uid()
    main["segments"] = []
    spans = []
    for p, (a, b) in zip(pieces, grid):
        sp = _piece_speed(p)
        target = tr_f(a, b - a, fps)
        source = {"start": int(round(float(p["from"]) * US)), "duration": int(round(target["duration"] * sp))}
        spans.append((target, source, sp))
        seg = _segment(P, mats, vmat["id"], target, source, fill)
        seg["volume"] = 1.0
        _set_speed(seg, mats, sp)
        zi = p.get("zoom")
        z = zooms[zi] if type(zi) is int and 0 <= zi < len(zooms) and isinstance(zooms[zi], dict) else None
        if z and z.get("kind") in ("punch", "zoom"):
            za, zb = frames(zi)
            move = zoom_move_frames(z, zb - za, fps)
            if move <= 0 or a >= za + move:
                s = round(fill * talking.zoom_amount(z), 6)
                seg["clip"]["scale"] = {"x": s, "y": s}
            else:
                t_a, t_b = _zoom_times(source, target)
                pts = [(t_a + int(round((t_b - t_a) * (f - a) / max(1, b - a))), round(fill * zoom_scale(z, f, za, move), 6))
                       for f in zoom_points(za, move, a, b, fps)]
                seg["clip"]["scale"] = {"x": pts[0][1], "y": pts[0][1]}
                seg["common_keyframes"] = zoom_keyframes(P, t_a, t_b, pts[0][1], pts[-1][1], pts[1:-1])
        main["segments"].append(seg)
    d["tracks"].append(main)

    photos, copies = [], []
    build_talking.no_frame = 0
    build_talking.circle = None
    build_talking.box = None
    look = talking.look_clean(plan.get("me_look"))
    box_res = plan.get("box_mask") if isinstance(plan.get("box_mask"), dict) else None
    box_crop = plan.get("box") if isinstance(plan.get("box"), dict) else None
    mask_res = plan.get("circle_mask") if CIRCLE_AS == "mask" and isinstance(plan.get("circle_mask"), dict) else None
    crop = plan.get("circle") if isinstance(plan.get("circle"), dict) else None
    crop = {k: _held(crop.get(k), 0.02, 1.0, talking.CIRCLE_NO_FACE[k]) for k in ("x", "y", "s")} if crop else dict(talking.CIRCLE_NO_FACE)
    for sh in plan.get("shots") or []:
        fa, fb = _on_grid(float(sh["at"]), pieces, grid), _on_grid(float(sh["at"]) + float(sh["dur"]), pieces, grid)
        if fb <= fa:
            continue
        spot = sh.get("spot")

        def placed(w, h, sh=sh, spot=spot):
            if spot in ("full", "pip", "circle"):
                return cover_scale(w, h), None
            box = _held_box(sh.get("pos"), default_place(spot, w, h))
            return box_scale(w, h, box["w"] * cw), canvas_xy(box["x"] * cw, box["y"] * ch)

        v = sh.get("video")
        if v:
            w, h, vlen = int(v.get("w") or 0), int(v.get("h") or 0), float(v.get("length") or 0)
            start = min(max(0.0, float(v.get("from") or 0)), max(0.0, vlen - MIN_VIDEO_STRETCH))
            n = min(fb - fa, max(int(round(MIN_VIDEO_STRETCH * fps)), int((vlen - start) * fps + 1e-6)))
            target = tr_f(fa, n, fps)
            s, xy = placed(w, h)
            seg = _segment(P, mats, material(v["path"], w, h, vlen)["id"], target,
                           {"start": int(round(start * US)), "duration": target["duration"]}, s)
            seg["volume"] = 0.0
            if xy:
                seg["clip"]["transform"] = xy
            photos.append(seg)
        else:
            ps = [x for x in (sh.get("photos") or []) if isinstance(x, dict) and x.get("path")]
            for j, ph in enumerate(ps):
                a = fa + int(round(j * (fb - fa) / len(ps)))
                b = fa + int(round((j + 1) * (fb - fa) / len(ps)))
                if b <= a:
                    build_talking.no_frame += 1
                    continue
                w, h = ph.get("w") or 0, ph.get("h") or 0
                if not (w and h):
                    w, h = photo_size(ph["path"])
                target = tr_f(a, b - a, fps)
                s, xy = placed(w, h)
                seg = _segment(P, mats, material(ph["path"], w, h)["id"], target, {"start": 0, "duration": target["duration"]}, s)
                if xy:
                    seg["clip"]["transform"] = xy
                photos.append(seg)
        if spot in ("pip", "circle") and box_crop is not None:
            me = _held_box(look.get("me"), talking.me_box_default(look["shape"]))
            rg = talking.box_region(box_crop, look, vw, vh)
            lo, hi = float(sh["at"]) - SLACK, float(sh["at"]) + float(sh["dur"]) + SLACK
            for p, (target, source, sp) in zip(pieces, spans):
                if not (float(p["at"]) >= lo and float(p["at"]) + float(p["dur"]) <= hi):
                    continue
                scale, where, conf = box_copy(vw, vh, me, rg)
                if box_res and conf and isinstance(mats.get("common_mask"), list):
                    seg = _segment(P, mats, vmat["id"], dict(target), dict(source), scale)
                    seg["clip"]["transform"] = where
                    mask = copy.deepcopy(CIRCLE_MASK if look["shape"] == "circ" else RECT_MASK)
                    mask["config"].update(conf)
                    if look["shape"] == "circ":
                        mask["config"]["aspectRatio"] = 1.0
                    else:
                        mask["config"]["roundCorner"] = BOX_ROUND
                    mask.update({"id": uid(), "path": native(box_res["path"]), "resource_id": box_res["resource_id"]})
                    mats["common_mask"].append(mask)
                    seg["extra_material_refs"].append(mask["id"])
                    seg["enable_video_mask"] = True
                    build_talking.box = "mask"
                else:
                    seg = _segment(P, mats, vmat["id"], dict(target), dict(source), round(me["w"], 6))
                    seg["clip"]["transform"] = canvas_xy(me["x"] * cw, me["y"] * ch)
                    build_talking.box = build_talking.box or "plain"
                seg["volume"] = 0.0
                _set_speed(seg, mats, sp)
                copies.append(seg)
        elif spot == "pip":
            me = _held_box(sh.get("me"), ME_DEFAULT)
            lo, hi = float(sh["at"]) - SLACK, float(sh["at"]) + float(sh["dur"]) + SLACK
            for p, (target, source, sp) in zip(pieces, spans):
                if float(p["at"]) >= lo and float(p["at"]) + float(p["dur"]) <= hi:
                    seg = _segment(P, mats, vmat["id"], dict(target), dict(source), round(me["w"], 6))
                    seg["clip"]["transform"] = canvas_xy(me["x"] * cw, me["y"] * ch)
                    seg["volume"] = 0.0
                    _set_speed(seg, mats, sp)
                    copies.append(seg)
        elif spot == "circle":
            me = _held_box(sh.get("me"), ME_CIRCLE)
            lo, hi = float(sh["at"]) - SLACK, float(sh["at"]) + float(sh["dur"]) + SLACK
            for p, (target, source, sp) in zip(pieces, spans):
                if not (float(p["at"]) >= lo and float(p["at"]) + float(p["dur"]) <= hi):
                    continue
                scale, where, conf = circle_copy(vw, vh, me, crop)
                if mask_res and conf and isinstance(mats.get("common_mask"), list):
                    seg = _segment(P, mats, vmat["id"], dict(target), dict(source), scale)
                    seg["clip"]["transform"] = where
                    mask = copy.deepcopy(CIRCLE_MASK)
                    mask["config"].update(conf)
                    mask.update({"id": uid(), "path": native(mask_res["path"]), "resource_id": mask_res["resource_id"]})
                    mats["common_mask"].append(mask)
                    seg["extra_material_refs"].append(mask["id"])
                    seg["enable_video_mask"] = True
                    build_talking.circle = "mask"
                else:
                    seg = _segment(P, mats, vmat["id"], dict(target), dict(source), round(me["w"], 6))
                    seg["clip"]["transform"] = canvas_xy(me["x"] * cw, me["y"] * ch)
                    build_talking.circle = build_talking.circle or "square"
                seg["volume"] = 0.0
                _set_speed(seg, mats, sp)
                copies.append(seg)
    k = 1
    for segs in (photos, copies):
        if segs:
            d["tracks"].append(overlay_track(P, segs, k))
            k += 1

    caps = [c for c in (plan.get("captions") or []) if isinstance(c, dict) and str(c.get("text") or "").strip()]
    if caps:
        cp = plan.get("cap_pos") if isinstance(plan.get("cap_pos"), dict) else {}
        cp = {k: _held(cp.get(k), CAP_LIMITS[0], CAP_LIMITS[1], CAP_DEFAULT[k]) for k in ("x", "y")}
        cs = _held(plan.get("cap_size") or 1, SIZE_LIMITS[0], SIZE_LIMITS[1], 1.0)
        where = {"x": round((cp["x"] - 0.5) * 2, 6), "y": round((0.5 - cp["y"]) * 2, 6)}
        starts = []
        for c in caps:
            a = _on_grid(float(c["start"]), pieces, grid)
            if starts and a <= starts[-1][0]:
                a = starts[-1][0] + 1
            if a < total:
                starts.append((a, c))
        tt = copy.deepcopy(P["text_track"])
        tt.update({"id": uid(), "segments": []})
        for i, (a, c) in enumerate(starts):
            b = starts[i + 1][0] if i + 1 < len(starts) else max(a + 1, min(total, _on_grid(float(c["end"]), pieces, grid)))
            ts = _text(P, mats, str(c["text"]), tr_f(a, b - a, fps))
            if ts.get("clip"):
                ts["clip"]["transform"] = dict(where)
                ts["clip"]["scale"] = {"x": cs, "y": cs}
            tt["segments"].append(ts)
        if tt["segments"]:
            d["tracks"].append(tt)

    d["duration"] = us_f(total, fps)
    d["update_time"] = now_us()
    return d, _finish_meta(meta, draft_id, plan["name"], d["duration"], meta_items)

ROOT_ENTRY_KEYS = {
    "cloud_draft_cover": False, "cloud_draft_sync": False, "draft_cloud_last_action_download": False,
    "draft_cloud_purchase_info": "", "draft_cloud_template_id": "", "draft_cloud_tutorial_info": "",
    "draft_cloud_videocut_purchase_info": "", "draft_is_ai_shorts": False, "draft_is_cloud_temp_draft": False,
    "draft_is_infinite_canvas_draft": False, "draft_is_invisible": False, "draft_is_pippit_draft": False,
    "draft_is_web_article_video": False, "draft_new_version": "", "draft_timeline_materials_size": 0,
    "draft_type": "", "draft_web_article_video_enter_from": "", "pippit_avatar_url": "", "pippit_extra_info": "",
    "pippit_id": "", "pippit_user_name": "", "streaming_edit_draft_ready": True, "tm_draft_cloud_completed": "",
    "tm_draft_cloud_entry_id": -1, "tm_draft_cloud_modified": 0, "tm_draft_cloud_parent_entry_id": -1,
    "tm_draft_cloud_space_id": -1, "tm_draft_cloud_user_id": -1, "tm_draft_removed": 0}


def _not_reserved_windows(name):
    return this_computer.unreserved(name)


def folder_name(store, name):
    base = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', " ", name)
    base = re.sub(r"\s+", " ", base).strip().lstrip(".").strip() or "Studio reel"
    if this_computer.WINDOWS:
        base = _not_reserved_windows(base.strip(" .") or "Studio reel")
        base = base[:80].rstrip(" .") or "Studio reel"
    cand, n = base, 2
    while (store / cand).exists():
        cand = f"{base} {n}"
        n += 1
    return cand


def write_json(path, obj, strict=False):
    tmp = path.with_name(path.name + ".studio-tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, allow_nan=not strict), encoding="utf-8")
    try:
        this_computer.replace(tmp, path)
    except OSError:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise


def file_hash(path):
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def native(p):
    return str(p).replace("\\", "/") if os.name == "nt" else str(p)


def _pc_iphone_photos(plan, part, dest):
    if not this_computer.WINDOWS:
        return plan
    made = {}

    def one(ph):
        src = str(ph.get("path") or "")
        if ph.get("clip") or Path(src).suffix.lower() not in pictures.HEIC or not pictures.heic_ok():
            return ph
        if src not in made:
            stem = this_computer.safe_name(Path(src).stem, fallback="photo")
            name, n = stem + ".jpg", 1
            while (part / name).exists():
                n += 1
                name = f"{stem} {n}.jpg"
            made[src] = name if pictures.make_jpeg(src, part / name, 20000, quality=95) else ""
        if not made[src]:
            return ph
        w, h = (ph["w"], ph["h"]) if ph.get("w") and ph.get("h") else photo_size(src)
        return dict(ph, path=native(dest / made[src]), w=w, h=h)

    plan = dict(plan, photos=[one(p) for p in plan.get("photos") or []])
    if plan.get("shots"):
        plan["shots"] = [dict(s, photos=[one(p) for p in s["photos"]]) if isinstance(s.get("photos"), list) else s
                         for s in plan["shots"]]
    return plan


def write(plan, store, ignore_open=False, builder=None):
    made = {}
    try:
        got = _write(plan, store, ignore_open, builder, made)
    except BaseException:
        if not made.get("named"):
            _made(made)
        raise
    _made(made)
    return got


def _write(plan, store, ignore_open, builder, making):
    is_open = False if ignore_open else bool(capcut_open())
    if not store.is_dir():
        say(f"STOP: I can't find CapCut's projects folder ({store}). Is CapCut installed, and has it been opened once?")
        sys.exit(2)
    missing = [p["path"] for p in plan["photos"] if not Path(p["path"]).is_file()]
    if plan.get("song") and not Path(plan["song"]["path"]).is_file():
        missing.append(plan["song"]["path"])
    missing += [str(f) for f in plan.get("files") or [] if not Path(f).is_file()]
    if missing:
        say("STOP: these files are not where the plan says: " + ", ".join(missing[:5]))
        sys.exit(2)

    write.left_to_capcut, write.note = is_open, None
    write.waiting = write.listed = False
    fold = folder_name(store, plan["name"])
    dest = store / fold
    part = store / f".{fold}.making-{os.getpid()}-{uid()[:8]}"
    try:
        part.mkdir()
    except OSError as e:
        say(f"STOP: I couldn't make the project's folder in CapCut's projects folder ({e}). Nothing was written.")
        sys.exit(2)
    song = plan.get("song")
    if song and not song.get("capcut_material"):
        src = Path(song["path"])
        kept = part / src.name
        try:
            shutil.copyfile(src, kept)
            same = kept.stat().st_size == src.stat().st_size and file_hash(kept) == file_hash(src)
        except OSError as e:
            same = False
            say(f"STOP: I couldn't put the song into the CapCut project ({e}).")
        if not same:
            try:
                kept.unlink(missing_ok=True)
                part.rmdir()
            except OSError:
                pass
            say("STOP: the song's copy inside the CapCut project didn't match the original, so I made nothing. Try again.")
            sys.exit(2)
        plan = dict(plan, song=dict(song, path=native(dest / src.name), name=song.get("name") or src.name, original=str(src)))
    first = plan.get("cover") or next((p["path"] for p in plan["photos"] if not p.get("clip")), None)
    plan = _pc_iphone_photos(plan, part, dest)
    try:
        import text_fonts
        plan = text_fonts.carry(plan, part, dest, native)
        draft, meta = (builder or build)(plan, load_parts(), their_platform(store))
        draft["name"] = meta["draft_name"] = fold
        t = now_us()
        meta.update({"draft_fold_path": native(dest), "draft_root_path": native(store),
                     "tm_draft_create": t, "tm_draft_modified": t})
        json.dumps([draft, meta], allow_nan=False)
        entry = dict(ROOT_ENTRY_KEYS)
        entry.update({"draft_cover": native(dest / "draft_cover.jpg"), "draft_fold_path": native(dest), "draft_id": draft["id"],
                      "draft_json_file": native(dest / draft_file_name()), "draft_name": fold,
                      "draft_root_path": native(store), "tm_draft_create": t, "tm_draft_modified": t,
                      "tm_duration": draft["duration"]})
        _making(store, entry, making)
        write_json(part / draft_file_name(), draft)
        write_json(part / "draft_meta_info.json", meta)
    except Exception:
        shutil.rmtree(part, ignore_errors=True)
        raise
    (part / "draft_settings").write_text(
        f"[General]\ndraft_create_time={t // US}\ndraft_last_edit_time={t // US}\nreal_edit_keys=0\nreal_edit_seconds=0\n",
        encoding="utf-8")
    made_cover = part / "draft_cover.jpg"
    if first and pictures.use_sips():
        subprocess.run(["sips", "-Z", "720", "-s", "format", "jpeg", first, "--out", str(made_cover)], capture_output=True)
    elif first and pictures.make_jpeg(first, made_cover, 720):
        pass
    elif first and str(first).lower().endswith((".jpg", ".jpeg")) and os.path.getsize(first) < 4_000_000:
        shutil.copyfile(first, made_cover)
    try:
        if os.path.lexists(dest):
            raise FileExistsError(str(dest))
        os.rename(part, dest)
        making["named"] = True
    except OSError:
        shutil.rmtree(part, ignore_errors=True)
        say("STOP: I couldn't give the CapCut project its name. Nothing was added to CapCut. Try again.")
        sys.exit(2)

    if is_open:
        if this_computer.WINDOWS:
            write.left_to_capcut = False
            if _wait(store, entry):
                write.waiting = True
                write.note = ("CapCut is open, so I didn't touch its list of projects; it may add the reel by itself "
                              "in a moment. If it isn't there, close CapCut and I'll add it.")
            else:
                write.note = (f"CapCut is open, so I didn't touch its list of projects. If the reel isn't in CapCut "
                              f"in a moment, {QUIT} and reopen CapCut.")
        return dest, draft
    listed, write.note = add_to_list(store, [entry])
    write.listed = listed
    if not listed and write.note is None:
        write.waiting = _wait(store, entry)
        write.note = ("I couldn't add the reel to CapCut's list of projects just now (another program had the list "
                      "open), so I left the list as it was."
                      + (" Open CapCut; if the reel isn't at the top, " + QUIT + " CapCut and I'll add it."
                         if write.waiting else f" Open CapCut; if the reel isn't at the top, {QUIT} and reopen CapCut once."))
    return dest, draft


WAITING = "root_meta_info.studio-waiting.json"
WAITING_HINT = ("NOTE: once CapCut is closed, `capcut.py open` adds the waiting reel to CapCut's list of projects "
                "and then starts CapCut.")


def _is_number(t):
    return isinstance(t, (int, float)) and not isinstance(t, bool)


WAITING_TOO = "root_meta_info.studio-waiting-too.json"


def _good(got):
    return [x for x in got if isinstance(x, dict) and x.get("draft_id") and isinstance(x["draft_id"], str)
            and ("tm_draft_create" not in x or _is_number(x["tm_draft_create"]))]


def _waiting_files(store):
    out = []
    for name in (WAITING, WAITING_TOO):
        try:
            got, how = record_file.read(store / name, want=list, missing=[], wait=0.3)
        except OSError:
            continue
        if how != "missing":
            out.append((store / name, _good(got)))
    return out


def _waiting(store, files=None):
    out, seen = [], set()
    for _f, got in _waiting_files(store) if files is None else files:
        for x in got:
            if x["draft_id"] not in seen:
                seen.add(x["draft_id"])
                out.append(x)
    return out


def waiting(store=None):
    return _still(Path(store) if store else default_store())


def _save_list(path, got):
    record_file.write_whole(path, got, prev=True, indent=None, ensure_ascii=False)


def _wait(store, entry):
    with _turn(store):
        for name in (WAITING, WAITING_TOO):
            f = store / name
            try:
                try:
                    got, _how = record_file.read(f, want=list, missing=[])
                except record_file.Busy:
                    continue
                except record_file.Unreadable:
                    got = []
                _save_list(f, [x for x in _good(got) if x.get("draft_id") != entry["draft_id"]] + [entry])
                return True
            except OSError:
                continue
    return False


MAKING = "capcut-making.json"
MAKING_OLD = 3600.0


def _home(store):
    h = os.environ.get("STUDIO_HOME")
    if not h:
        try:
            if Path(store).resolve() != Path(default_store()).resolve():
                return None
        except OSError:
            return None
    h = Path(h) if h else Path.home() / ".studio"
    return h if h.is_dir() else None


@contextlib.contextmanager
def _turn(store):
    home = _home(store)
    if home is None or getattr(_TURN, "held", False):
        yield
        return
    with record_file.held(home / "capcut-list.lock"):
        _TURN.held = True
        try:
            yield
        finally:
            _TURN.held = False


_TURN = threading.local()


def _making(store, entry, making):
    home = _home(store)
    if home is None:
        return
    note = {"store": native(store), "pid": os.getpid(), "t": time.time(), "entry": entry}

    def add(d):
        d["making"] = [x for x in _notes(d) if x["entry"]["draft_id"] != entry["draft_id"]] + [note]
    try:
        record_file.update(home / MAKING, add, wait=3.0, ensure_ascii=False)
        making.update(home=home, ids=[entry["draft_id"]])
    except (OSError, TypeError, ValueError):
        pass


def _made(making):
    if not making.get("ids"):
        return
    ids = set(making["ids"])

    def off(d):
        left = [x for x in _notes(d) if x["entry"]["draft_id"] not in ids]
        if len(left) == len(d.get("making") or []):
            return record_file.SAME
        d["making"] = left
    try:
        record_file.update(making["home"] / MAKING, off, wait=3.0, ensure_ascii=False)
    except (OSError, TypeError, ValueError):
        pass


def _notes(d):
    got = d.get("making") if isinstance(d, dict) else None
    return [x for x in got if isinstance(x, dict) and isinstance(x.get("entry"), dict) and _good([x["entry"]])] if isinstance(got, list) else []


def _cut_off(store):
    home = _home(store)
    if home is None:
        return [], []
    try:
        d, _how = record_file.read(home / MAKING, missing={}, wait=0.3)
    except OSError:
        return [], []
    late, over = [], []
    for x in _notes(d):
        t = x.get("t") if _is_number(x.get("t")) else 0
        if x.get("store") != native(store) or (time.time() - t < MAKING_OLD and this_computer.still_running(x.get("pid")) is not False):
            continue
        e = x["entry"]
        over.append(e["draft_id"])
        try:
            there = _read_json(Path(str(e.get("draft_json_file") or ""))).get("id") == e["draft_id"]
        except (OSError, ValueError, AttributeError):
            there = False
        if there:
            late.append(e)
    return late, over


def _still(store):
    got = _waiting(store)
    if this_computer.WINDOWS:
        have = {x["draft_id"] for x in got}
        got = got + [x for x in _cut_off(store)[0] if x["draft_id"] not in have]
    return got


def _made_when(w):
    t = w.get("tm_draft_create")
    return t if isinstance(t, (int, float)) else 0


def add_to_list(store, entries):
    with _turn(store):
        return _add_to_list(store, entries)


def _add_to_list(store, entries):
    root = store / "root_meta_info.json"
    if root.is_file():
        try:
            r = _read_json(root)
            if not isinstance(r, dict):
                raise ValueError("not a list of projects")
        except (OSError, ValueError):
            return False, ("CapCut's own list of projects is in a form I can't read, so I left it alone. If the "
                           f"reel isn't in CapCut when you open it, {QUIT} and reopen CapCut once.")
        try:
            first_backup = store / "root_meta_info.before-studio.json"
            if not first_backup.exists():
                shutil.copyfile(root, first_backup)
            shutil.copyfile(root, store / "root_meta_info.studio-backup.json")
        except OSError:
            return False, None
    else:
        r = {"all_draft_store": [], "draft_ids": 0, "root_path": native(store)}
    files = _waiting_files(store)
    waiting = _waiting(store, files)
    listed = r.setdefault("all_draft_store", [])
    have = {x.get("draft_id") for x in listed if isinstance(x, dict)}
    mine = {e["draft_id"] for e in entries}
    cut, over = _cut_off(store)
    folds = {x.get("draft_fold_path") for x in listed if isinstance(x, dict)}
    waiting += [w for w in cut if w["draft_id"] not in {x["draft_id"] for x in waiting} and w.get("draft_fold_path") not in folds]
    late = [w for w in waiting if w["draft_id"] not in mine and w["draft_id"] not in have
            and Path(str(w.get("draft_json_file", ""))).is_file()]
    for e in sorted(late, key=_made_when) + list(entries):
        if e["draft_id"] not in have:
            listed.insert(0, e)
            r["draft_ids"] = int(r.get("draft_ids") or 0) + 1
    try:
        write_json(root, r)
    except OSError:
        return False, None
    for f, got in files:
        if got:
            try:
                _save_list(f, [])
            except OSError:
                pass
    _made({"home": _home(store), "ids": [x for x in over if x not in mine]})
    return True, None


OPENED = "Opened CapCut. The newest project is at the top of its list."
OPEN_WORDS = "CapCut is opening. Your newest reel is at the top of your projects."


def open_capcut(store=None, closed=False):
    store = Path(store) if store else default_store()
    added = ""
    open_capcut.added, open_capcut.unsure, open_capcut.running = None, False, False
    told = bool(_still(store))
    if told or _cut_off(store)[0]:
        running = False if closed else capcut_open()
        open_capcut.running = told and running is True
        if running is False:
            ok, why = add_to_list(store, [])
            open_capcut.added = ok
            added = (" The reel that was waiting is in its list now." if ok else
                     " " + (why or "I still couldn't add the waiting reel to CapCut's list of projects."))
        elif running is None:
            open_capcut.unsure = told
    open_capcut.waiting = _still(store)
    ok, why = launch()
    return (True, OPENED + added) if ok else (False, f"STOP: {why}.")


open_capcut.added, open_capcut.unsure, open_capcut.running, open_capcut.waiting = None, False, False, []

STILL_WAITING_UNSURE = ("NOTE: a reel is still waiting to go into CapCut's list of projects. I couldn't tell whether "
                        "CapCut was already open, so I left it (CapCut can undo a change to its list made while it is "
                        f"open). Ask them to {QUIT} CapCut, and once they say it's closed, run `capcut.py open --closed`: "
                        "it adds the waiting reel, then starts CapCut again.")
STILL_WAITING_RUNNING = ("NOTE: a reel is still waiting to go into CapCut's list of projects: CapCut was already open, "
                         f"so I left it. Ask them to {QUIT} CapCut, then run `capcut.py open` again.")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    w = sub.add_parser("where")
    w.add_argument("--store")
    sg = sub.add_parser("songs", help="songs from CapCut's music used in their projects")
    sg.add_argument("--store")
    wr = sub.add_parser("write")
    wr.add_argument("--plan", required=True)
    wr.add_argument("--store")
    wr.add_argument("--ignore-open", action="store_true")
    op = sub.add_parser("open", help="start CapCut (first adding any reel still waiting to its list)")
    op.add_argument("--store")
    op.add_argument("--closed", action="store_true",
                    help="they've said CapCut is closed: add a waiting reel without asking this computer")
    a = ap.parse_args()
    store = Path(a.store).expanduser() if a.store else default_store()
    if a.cmd == "open":
        ok, words = open_capcut(store, closed=a.closed)
        say(words)
        if ok and open_capcut.waiting and open_capcut.unsure:
            say(STILL_WAITING_UNSURE)
        elif ok and open_capcut.waiting and open_capcut.running:
            say(STILL_WAITING_RUNNING)
        sys.exit(0 if ok else 2)
    if a.cmd == "where":
        open_ = capcut_open()
        n = len([p for p in store.iterdir() if p.is_dir() and not p.name.startswith(".")]) if store.is_dir() else 0
        plat = their_platform(store) if store.is_dir() else None
        ver = (plat or {}).get("platform", {}).get("app_version", "unknown")
        say(json.dumps({"store": str(store), "found": store.is_dir(), "projects": n, "capcut_version": ver,
                        "capcut_open": open_}, indent=1))
        return
    if a.cmd == "songs":
        for x in capcut_songs(store):
            say(f"{x['name']}  ({int(x['seconds'] // 60)}:{int(x['seconds'] % 60):02d})  in \"{x['project']}\""
                + ("" if x["present"] else "  (not downloaded right now)"))
        return
    plan = json.loads(Path(a.plan).read_text(encoding="utf-8"))
    dest, draft = write(plan, store, a.ignore_open)
    secs = draft["duration"] / US
    n_cl = sum(1 for p in plan["photos"] if p.get("clip"))
    n = len(plan["photos"]) - n_cl
    what = (f"{n_cl} clip{'s' if n_cl != 1 else ''} and {n} photo{'s' if n != 1 else ''}" if n_cl else f"{n} photos")
    say(f"Made \"{dest.name}\" in CapCut: {what}, {secs:.1f} seconds"
        + (f", on the beat of {plan['song'].get('name') or Path(plan['song']['path']).name}" if plan.get("song") else "")
        + (". Open CapCut and it's at the top of your projects." if write.listed else "."))
    if write.left_to_capcut:
        say(f"CapCut is open, so it will add it to your projects by itself in a moment. If it isn't there, {QUIT} and reopen CapCut.")
    if write.note:
        say(write.note)
    if write.waiting:
        say(WAITING_HINT)


if __name__ == "__main__":
    main()
