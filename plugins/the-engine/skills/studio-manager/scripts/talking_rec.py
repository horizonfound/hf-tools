#!/usr/bin/env python3
"""A talking reel's record: its script, its cuts and its photos."""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import this_computer
import addons
import arrange
import fresh
import kit as kitmod
import kit_points
import posts
import reel_page
import reels

TALKING = "Talking"
TALK_FIRST = "Talking reel 1"
TALK_WORD = "Talking reel"
TALK_KEEP = ("versions", "current", "v", "rev", "updated", "from")
TALK_LIVE = lambda rec: [k for k in rec if k not in TALK_KEEP]
RECORD, PREV, LOCK = "talking.json", "talking.prev.json", "talking.lock"
WORDS_FILE, WORDS_PREV = "talking-words.json", "talking-words.prev.json"
JOB_LOCK = "talking-job.lock"
LOCK_WAIT = 10.0
LOG = fresh.LOGS / "talking.log"

WORD_FIELDS = ("words", "sentences", "info", "transcribed", "video_key", "how", "ondevice", "quiet")
EDIT_FIELDS = ("cut", "claude_cut", "claude_why", "splits", "speeds", "zooms", "shots", "moves", "photos", "claude_shots",
               "claude_placed", "fixes", "cut_by", "tight", "edges")
FIRST_CUT = True
KEPT_WHEN_REPLACED = ("cut", "shots", "zooms", "splits", "speeds", "fixes", "edges")
FIX_MOST = 80
FIXED_COUNT = "  Words fixed on the page: {n}."
MADE_AGAIN = "made-again"
REPLACED_KEPT = 12

MAX_CUTS, MAX_SPLITS, MAX_RANGES, MAX_SHOTS, MAX_NS = 2000, 500, 500, 500, 30
PAGE_SPEEDS = (1.25, 1.5, 2.0)
WHY_MOST, WHY_LONG = 20, 120
PLACE_SPOTS = ("pip", "circle", "full", "center", "corner")
KEY = reel_page.KEY
PAGE_ID = arrange.PAGE_ID
REV_CHECK = True

NOT_UNDERSTOOD = arrange.NOT_UNDERSTOOD
NEWER = "This was changed somewhere else. Here's the newest."
BUSY = "Something else is saving this shoot's talking reel right now. Try again in a moment."
TROUBLE = "I couldn't get to this shoot's talking reel just now. Nothing was changed. Try again in a moment."
SHOT_KEYS_KEPT = 200
FAR = 10 ** 9

NO_SCRIPT_SHOW = "there's no script for this shoot yet: on the page, add their video and press Edit my video"
NO_SCRIPT = "no script yet"
NO_SCRIPT_MAKE = "Turn your video into a script first."
THEIR_CUTS = "they've already made their own cuts on the page. Ask before replacing them (then run again with --replace)"
THEIR_PHOTOS = "they already have photos placed. Ask before replacing them (then run again with --replace)"
PHOTOS_PLACED = "They already have photos placed: ask before replacing them (then place with --replace)."
RULE_CUT_SHOW = ("Already cut, by rule, the moment the script was made (the warm-up, filler, words said twice, "
                 "restarts). It is yours to improve: your cut file is the WHOLE cut and replaces it, so keep the ones "
                 "you agree with:")
RULE_CUT_NONE = "The first cut by rule found nothing to take out. Your cut replaces it."
EXPORTED_AGAIN = ("NOTE: their talking video was exported again since this script was made, so these word times belong to "
                  "the old file. Ask them to press Edit my video again on the page before you cut")


def _engine():
    return reel_page._reel_module("talking")


def say(msg):
    kitmod.say(msg)


def log(msg):
    try:
        fresh.LOGS.mkdir(parents=True, exist_ok=True)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + str(msg).replace("\n", " / ") + "\n")
    except OSError:
        pass


class Stop(Exception):
    pass


class Busy(Exception):
    pass


class Refused(Exception):
    pass


class Unreadable(Exception):
    pass


def _rev(d):
    v = d.get("rev") if isinstance(d, dict) else None
    return v if type(v) is int and v >= 0 else 0


def _lst(rec, key):
    v = rec.get(key) if isinstance(rec, dict) else None
    return v if isinstance(v, list) else []


def _nfc(s):
    return unicodedata.normalize("NFC", s)


def short_name(kit):
    return reel_page.short_name(Path(kit).name)


def find(words):
    p = Path(words)
    if not (p.is_dir() and (p / ".kit").is_dir()):
        try:
            h = posts.home()
            content = h / posts.CONTENT_NAME if h else None
            if content is not None and content.is_dir():
                want = _nfc(words).strip().casefold()
                hits = [d for d in content.iterdir() if d.is_dir() and not d.name.startswith(".") and (d / ".kit").is_dir()
                        and _nfc(reel_page.short_name(d.name)).strip().casefold() == want]
                if len(hits) == 1:
                    return hits[0]
        except OSError:
            pass
    return kitmod.find_kit(words)


def record_path(kit):
    return Path(kit) / ".kit" / RECORD


def words_path(kit):
    return Path(kit) / ".kit" / WORDS_FILE


def _read_json(p):
    try:
        raw = Path(p).read_bytes()
    except FileNotFoundError:
        return None, False
    except OSError as e:
        log(f"{Path(p).parent.parent.name}: {Path(p).name} could not be read just now ({e.__class__.__name__}: {e})")
        raise Unreadable(TROUBLE)
    try:
        d = json.loads(raw.decode("utf-8"))
    except ValueError:
        return None, True
    return (d if isinstance(d, dict) else None), True


def _slim(kit):
    d, _ = _read_json(record_path(kit))
    return d if d is not None else {"v": 1}


def _words_file(kit):
    d, _ = _read_json(words_path(kit))
    if d is None or not isinstance(d.get("videos"), dict):
        return {"v": 1, "videos": {}}
    return d


def words_for(kit, video, wf=None):
    if not isinstance(video, str) or not video:
        return None
    got = (wf or _words_file(kit))["videos"].get(video)
    return got if isinstance(got, dict) and isinstance(got.get("words"), list) else None


def words_id(key, words):
    raw = json.dumps([key, words], sort_keys=True, ensure_ascii=False)
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]


def _entry_id(entry):
    if not isinstance(entry, dict):
        return None
    got = entry.get("id")
    return got if isinstance(got, str) and got else words_id(entry.get("key"), entry.get("words"))


def _stale_edit(rec, entry, why):
    eid = _entry_id(entry)
    was = rec.get("words_of")
    if eid is None or was is None or was == eid:
        return False
    fresh_edit(rec, why)
    rec["words_of"] = eid
    return True


def fixes_of(rec):
    raw = rec.get("fixes") if isinstance(rec, dict) else None
    out = {}
    for k, v in (raw.items() if isinstance(raw, dict) else ()):
        if isinstance(k, str) and re.fullmatch(r"[0-9]+", k) and isinstance(v, str):
            out[int(k)] = v
    return out


def _join(rec, kept):
    for k in WORD_FIELDS:
        rec.pop(k, None)
    rec["words"], rec["sentences"] = [], []
    if kept:
        words = kept.get("words") or []
        fx = fixes_of(rec)
        if fx and isinstance(words, list):
            words = list(words)
            for i, text in fx.items():
                if i < len(words) and isinstance(words[i], dict) and isinstance(words[i].get("w"), str) and text != words[i]["w"]:
                    words[i] = dict(words[i], w=text, w0=words[i]["w"])
        rec["words"] = words
        rec["sentences"] = kept.get("sentences") or []
        for k in ("info", "transcribed", "how", "ondevice", "quiet"):
            if k in kept:
                rec[k] = kept[k]
        rec["video_key"] = kept.get("key")
    return rec


def load(kit, reel=None):
    rec = _slim(kit)
    if reel is not None and reel != reels.current(rec, TALK_FIRST):
        try:
            reels.switch(rec, reel, TALK_LIVE, TALK_FIRST)
        except reels.Wrong as e:
            raise Stop(str(e))
    return _join(rec, words_for(kit, rec.get("video")))


def _set_aside(p):
    stem = p.name[:-5] if p.name.endswith(".json") else p.name
    base = f"{stem}.damaged-{time.strftime('%Y%m%d-%H%M%S')}"
    for k in range(1, 100):
        dst = p.with_name(base + ("" if k == 1 else f"-{k}") + ".json")
        if not os.path.lexists(dst):
            os.rename(p, dst)
            log(f"{p.parent.parent.name}: {p.name} could not be read; set aside as {dst.name}")
            return dst
    raise OSError("no free name to set the damaged record aside under")


def _same(a, b):
    return json.dumps(a, sort_keys=True, ensure_ascii=False) == json.dumps(b, sort_keys=True, ensure_ascii=False)


QUIET_FIELDS = ("made",)


def change(kit, fn, src=None, stale_why="its script was made again", quiet=False, reel=None):
    kit = Path(kit)
    kitmod.hidden(kit)
    with kitmod._held(kit / ".kit" / LOCK, LOCK_WAIT) as got:
        if got is False:
            raise Busy(BUSY)
        p = record_path(kit)
        d, there = _read_json(p)
        if there and d is None:
            _set_aside(p)
            there = False
        slim = d if d is not None else {"v": 1}
        before = json.loads(json.dumps(slim))
        wf = _words_file(kit)
        back = None
        if reel is not None and reel != reels.current(slim, TALK_FIRST):
            back = reels.current(slim, TALK_FIRST)
            try:
                reels.switch(slim, reel, TALK_LIVE, TALK_FIRST)
            except reels.Wrong as e:
                raise Stop(str(e))
        entry = words_for(kit, slim.get("video"), wf)
        full = _join(slim, entry)
        settled = _stale_edit(full, entry, stale_why)
        if fn(full) is False and not settled:
            if back is not None:
                reels.switch(before, reel, TALK_LIVE, TALK_FIRST)
            return _join(before, words_for(kit, before.get("video"), wf))
        new = {k: v for k, v in full.items() if k not in WORD_FIELDS}
        view = None
        if back is not None:
            view = _join(json.loads(json.dumps(new)), words_for(kit, new.get("video"), wf))
            reels.switch(new, back, TALK_LIVE, TALK_FIRST)
        if _same(new, before):
            return view if view is not None else full
        new["v"] = 1
        own = set(QUIET_FIELDS) | {"v"}
        if quiet and there and all(_same(new.get(k), before.get(k)) for k in (set(new) | set(before)) - own):
            arrange.write_whole(p, new)
            return view if view is not None else _join(dict(new), words_for(kit, new.get("video"), wf))
        new["rev"] = _rev(before) + 1
        new["updated"] = time.time()
        if src is not None:
            new["from"] = src
        else:
            new.pop("from", None)
        if there:
            try:
                reel_page._write_bytes_whole(p.with_name(PREV), p.read_bytes())
            except OSError:
                pass
        arrange.write_whole(p, new)
        return view if view is not None else _join(dict(new), words_for(kit, new.get("video"), wf))


def keep_replaced(rec, why):
    eng = _engine()
    now = {"cut": rec.get("cut") or [], "shots": eng.shots(rec), "zooms": eng.zooms(rec),
           "splits": rec.get("splits") or [], "speeds": rec.get("speeds") or [],
           "fixes": {str(k): v for k, v in sorted(fixes_of(rec).items())}}
    if _lst(rec, "edges"):
        now["edges"] = _lst(rec, "edges")
    if not any(now.values()):
        return False
    lst = [x for x in _lst(rec, "replaced") if isinstance(x, dict)]
    lst.append(dict(now, when=time.strftime("%Y-%m-%d %H:%M:%S"), why=str(why)[:80], video=rec.get("video")))
    rec["replaced"] = lst[-REPLACED_KEPT:]
    return True


def fresh_edit(rec, why):
    keep_replaced(rec, why)
    for k in EDIT_FIELDS:
        rec.pop(k, None)


def switch_video(rec, new):
    old = rec.get("video")
    if old == new:
        return False
    earlier = rec.get("earlier") if isinstance(rec.get("earlier"), dict) else {}
    if isinstance(old, str) and old:
        edit = {k: rec[k] for k in EDIT_FIELDS if k in rec}
        if edit:
            if rec.get("words_of") is not None:
                edit["words_of"] = rec["words_of"]
            earlier[old] = dict(edit, kept=time.strftime("%Y-%m-%d %H:%M:%S"))
    for k in EDIT_FIELDS + ("words_of",):
        rec.pop(k, None)
    back = earlier.pop(new, None) if isinstance(new, str) else None
    if isinstance(back, dict):
        for k in EDIT_FIELDS + ("words_of",):
            if k in back:
                rec[k] = back[k]
    rec["earlier"] = earlier
    rec["video"] = new
    return isinstance(back, dict)


def first_cut_now(rec, entry):
    if not FIRST_CUT or not isinstance(entry, dict) or not isinstance(entry.get("words"), list) or not entry["words"]:
        return False
    if _lst(rec, "cut") or isinstance(rec.get("claude_cut"), list):
        return False
    eng = _engine()
    cut, why = eng.first_cut(entry["words"], entry.get("sentences") or None)
    rec["cut"], rec["claude_cut"], rec["claude_why"] = cut, [list(c) for c in cut], why
    rec["cut_by"] = eng.BY_RULE
    if isinstance(entry.get("quiet"), list) and rec.get("tight") is not False:
        rec["tight"] = True
    return True


def use_video(kit, name, first_cut=False):
    wf = _words_file(kit)

    def fn(rec):
        if rec.get("video") == name:
            return False
        back = switch_video(rec, name)
        entry = words_for(kit, name, wf)
        if entry:
            _stale_edit(rec, entry, "its script was made again")
            rec["words_of"] = _entry_id(entry)
            if first_cut and not back:
                first_cut_now(rec, entry)
        rec["status"] = "ready" if entry else ""
        rec["step"], rec["problem"] = "", ""
    return change(kit, fn)


def _splits_to(eng, had, words):
    old = had.get("words")
    try:
        return isinstance(old, list) and eng.one_by_one(eng.clean(old))[0] == words
    except (KeyError, TypeError, AttributeError, ValueError):
        return False


def _edited_elsewhere(kit, name, eid):
    if eid is None:
        return False
    slim = _slim(kit)
    now = reels.current(slim, TALK_FIRST)
    for vid, d in reels.each(slim, TALK_LIVE, TALK_FIRST):
        for v, e in [(d.get("video"), d)] + list((d.get("earlier") if isinstance(d.get("earlier"), dict) else {}).items()):
            if vid != now and v == name and isinstance(e, dict) and e.get("words_of") == eid and any(e.get(k) for k in EDIT_FIELDS):
                return True
    return False


def put_words(kit, name, key, words, info=None, more=None, again=False, switch=True, first_cut=False):
    kit = Path(kit)
    eng = _engine()
    words = eng.clean(words)
    if first_cut:
        words = eng.one_by_one(words)[0]
    kitmod.hidden(kit)
    with kitmod._held(kit / ".kit" / "talking-words.lock", LOCK_WAIT) as got:
        if got is False:
            raise Busy(BUSY)
        wf = _words_file(kit)
        had = words_for(kit, name, wf)
        if (had and first_cut and had.get("key") == key and had.get("words") != words and _splits_to(eng, had, words)
                and (not again or _edited_elsewhere(kit, name, _entry_id(had)))):
            words = had["words"]
        rewrote = bool(had) and (had.get("words") != words or had.get("key") != key)
        eid = words_id(key, words)
        entry = {"key": key, "id": eid, "words": words, "sentences": eng.sentences(words), "transcribed": time.time()}
        if isinstance(info, dict):
            entry["info"] = info
        for k in ("how", "ondevice", "quiet", "quiet_db"):
            if isinstance(more, dict) and k in more:
                entry[k] = more[k]
        heard_now = False
        if had and not rewrote:
            heard_now = isinstance(entry.get("quiet"), list) and not isinstance(had.get("quiet"), list)
            entry = dict(had, quiet=entry["quiet"], quiet_db=entry.get("quiet_db")) if heard_now else had
        if not had or rewrote or heard_now:
            p = words_path(kit)
            d, there = _read_json(p)
            if there and d is None:
                _set_aside(p)
            elif there:
                try:
                    reel_page._write_bytes_whole(p.with_name(WORDS_PREV), p.read_bytes())
                except OSError:
                    pass
            wf["videos"][name] = entry
            arrange.write_whole(p, wf)

    def fn(rec):
        if rec.get("video") != name:
            if not switch:
                e = rec.get("earlier", {}).get(name) if isinstance(rec.get("earlier"), dict) else None
                if isinstance(e, dict) and (again or (e.get("words_of") is None and rewrote)) and e.get("words_of") != MADE_AGAIN:
                    e["words_of"] = MADE_AGAIN
                    return None
                return False
            switch_video(rec, name)
        was = rec.get("words_of")
        if again or (was is not None and was != eid) or (was is None and rewrote):
            fresh_edit(rec, "Edit my video again")
        rec["words_of"] = eid
        rec["status"], rec["step"], rec["problem"] = "ready", "", ""
        rec.setdefault("captions", True)
        if first_cut:
            first_cut_now(rec, entry)
    return change(kit, fn, stale_why="Edit my video again")


def talking_dir(kit):
    return Path(kit) / TALKING


def talking_ok(kit):
    return reel_page._own_folder(Path(kit), TALKING)


ROLES = {TALKING: "talking", reel_page.FOOTAGE: "footage"}
NOT_IN_KIT = "That video isn't in this post kit any more. Press Choose video to bring it in."


def pointing(kit):
    return kit_points.is_pointing(Path(kit))


def cant_tell(kit):
    return kit_points.why_unreadable(Path(kit)) if pointing(kit) else None


def _kept_facts(kit, key, folder):
    try:
        kept = json.loads((reel_page._folder_work(Path(kit), folder) / "facts.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return kept[key] if isinstance(kept, dict) and isinstance(kept.get(key), dict) else {}


def pointed_videos(kit, folder):
    out = []
    for v in kit_points.videos(Path(kit), ROLES[folder]):
        here = v["state"] == "here"
        fx = reel_page._facts(Path(kit), v["path"], v["key"], folder) if here else _kept_facts(kit, v["key"], folder)
        one = {"key": v["key"], "name": v["name"], "path": Path(v["path"]), "size": v["size"], "facts": fx, "state": v["state"]}
        if not here:
            one["away"] = v["words"]
        out.append(one)
    return out


def points_line(kit, name):
    if not pointing(kit):
        return ""
    why = kit_points.why_unreadable(Path(kit))
    if why:
        return why
    kit_points.forget_drives()
    return kit_points.file_of(Path(kit), vname=name)["words"]


def points_gate(kit, rec, pcs=None):
    eng = _engine()
    pcs = eng.pieces(rec) if pcs is None else pcs
    nums, vids = set(), [rec.get("video")]
    for x, span in zip(eng.shots(rec), eng.shot_spans(rec, pcs)):
        if span is None:
            continue
        if x["v"]:
            vids.append(x["v"])
        else:
            nums.update(x["ns"])
    g = kit_points.check(Path(kit), numbers=sorted(nums), vnames=list(dict.fromkeys(vids)))
    if len(g["stuck"]) == 1:
        x = g["stuck"][0]
        one = kit_points.file_of(Path(kit), n=x.get("n"), vname=x.get("vname"))
        g = dict(g, words=one["words"] or g["words"])
    return g


def list_talks(kit, coming=None):
    if pointing(kit):
        return pointed_videos(kit, TALKING)
    return reel_page.list_videos(Path(kit), coming, folder=TALKING)


def talk_by_key(kit, key, talks=None):
    if not isinstance(key, str) or not KEY.fullmatch(key):
        return None
    return next((v for v in (talks if talks is not None else list_talks(kit)) if v["key"] == key), None)


def talk_by_name(kit, name, talks=None):
    want = _nfc(str(name or "")).casefold()
    return next((v for v in (talks if talks is not None else list_talks(kit)) if _nfc(v["name"]).casefold() == want), None)


def _plain_videos(kit, folder):
    kit = Path(kit)
    if pointing(kit):
        return {_nfc(v["name"]).casefold(): (v["name"], Path(v["path"])) for v in kit_points.videos(kit, ROLES[folder])}
    d = kit / folder
    out = {}
    if not reel_page._own_folder(kit, folder) or not d.is_dir():
        return out
    for f in sorted(reel_page._listing(d)):
        if f.startswith(".") or not f.lower().endswith(reel_page.VIDEO_EXTS):
            continue
        p = d / f
        try:
            if p.is_symlink() or not p.is_file():
                continue
        except OSError:
            continue
        out.setdefault(_nfc(f).casefold(), (f, p))
    return out


def _key_of(p):
    try:
        return reel_page._video().key(p)
    except OSError:
        return None


def _key_in(kit, folder, hit):
    if pointing(kit):
        v = kit_points.video_by_vname(Path(kit), hit[0], ROLES[folder])
        return v["key"] if v else None
    return _key_of(hit[1])


def gone_key(name):
    return hashlib.sha1(("gone|" + _nfc(str(name))).encode("utf-8")).hexdigest()[:12]


def video_state(kit, rec, talks=None):
    name = rec.get("video")
    if not isinstance(name, str) or not name:
        return ""
    if pointing(kit):
        v = kit_points.video_by_vname(Path(kit), name, "talking")
        if v is None:
            return "away" if cant_tell(kit) else "gone"
        if rec.get("words") and rec.get("video_key") and v["key"] != rec["video_key"]:
            return "changed"
        return {"here": "here", "gone": "gone", "changed": "resaved"}.get(v["state"], "away")
    hit = _plain_videos(kit, TALKING).get(_nfc(name).casefold())
    if hit is None:
        return "gone"
    made_from = rec.get("video_key")
    if rec.get("words") and made_from and _key_of(hit[1]) != made_from:
        return "changed"
    return "here"


JOB = "talking-job.json"
JOB_ID = re.compile(r"[0-9a-f]{12}")
JOB_BOOT = 20.0
TALK_HOME = arrange.HOME / "talking"
WORK = TALK_HOME / "work"
TALK_TURN = "turn.lock"
MAX_TALK = 30 * 60
SETUP_LIMIT = 300.0
JOB_GRACE = 30.0
SETUP_TURN_WAIT = 20.0
SAVE_TRIES = 6
COPY_SMALLEST = 1000
WORK_YOUNG = 30.0
LANG = "en-US"
TEST_LIMITS = "ASSISTANT_TEST_TALK_LIMITS"

JOB_WORDS = {
    "ready_video": "Getting your video ready…",
    "to_script": "Turning your words into a script…",
    "not_in_folder": "That video isn't in this shoot's Talking folder.",
    "still_working": "I'm still working on the last one. Give it a minute.",
    "lowspace": "The photo drive is almost full, so I couldn't make the preview.",
    "unreadable": "I couldn't read that video. Try exporting it again as a regular .mov or .mp4.",
    "no_talking": "I couldn't hear any talking in that video.",
}
OUR_JOB_WORDS = {
    "setup": ("Setting up, just this once…",
              ""),
    "asking": ("Your Mac is asking if Assistant Transcriber may use Speech Recognition. Press Allow in that box and "
               "I'll carry on. (It may be behind this window.)",
               ""),
    "no_answer": ("Your Mac asked if Assistant Transcriber may use Speech Recognition, and nobody answered, so I "
                  "stopped. Press Edit my video to try again, and press Allow when the box comes up.",
                  ""),
    "refused": ("Speech Recognition is turned off for Assistant Transcriber, so I can't turn your talking into words "
                "yet. To turn it on: open System Settings, then Privacy & Security, then Speech Recognition, and switch "
                "on Assistant Transcriber. Then press Edit my video again.",
                ""),
    "restricted": ("This Mac doesn't allow Speech Recognition (Screen Time or a work profile is holding it off), so I "
                   "can't turn your talking into words on it.",
                   ""),
    "dictation_off": ("Your Mac's Dictation looks to be turned off, and I need it to turn your talking into words. To "
                      "turn it on: open System Settings, then Keyboard, and switch on Dictation. Then press Edit my "
                      "video again.",
                      ""),
    "servers": ("This Mac can only turn talking into words by sending the sound to Apple, and I won't send your video's "
                "sound anywhere. So I can't make a script on this Mac yet.",
                ""),
    "no_tools": ("Talking reels need one more thing from Apple on this Mac before the first one. Tell the Assistant: "
                 "set up talking reels.",
                 ""),
    "old_tools": ("Apple's tools on this Mac are older than its macOS, so I couldn't finish setting up. Tell the "
                  "Assistant: set up talking reels.",
                  ""),
    "licence": ("Apple's tools on this Mac are waiting for their licence to be accepted, so I couldn't finish setting "
                "up. Tell the Assistant: set up talking reels.",
                ""),
    "setup_failed": ("I couldn't finish setting up talking reels on this Mac. Tell the Assistant: set up talking reels.",
                     ""),
    "old_mac": ("Talking reels need macOS 13 or newer, and this Mac is on an older one.",
                ""),
    "changed": ("This video has changed since its script was made. Press Edit my video to make its script again.",
                ""),
    "too_long": ("That took too long, so I stopped. Nothing of yours was changed. Press Edit my video to try again.",
                 ""),
    "over_30": ("That video is over 30 minutes, which is more than I can turn into a script. Try a shorter one.",
                ""),
    "waited": ("Another video was still being worked on, so I didn't get to yours. Press Edit my video to try again.",
               ""),
    "interrupted": ("I was stopped before the script was finished. Press Edit my video to try again.",
                    ""),
    "failed": ("I couldn't turn the talking into words just now. Press Edit my video to try again.",
               ""),
    "pc": (this_computer.NO_TALKING_PC, ""),
    "pc_addons": (this_computer.TALKING_SETUP_PC, ""),
    "pc_blocked": (this_computer.TALKING_STOPPED_PC, ""),
    "pc_memory": (this_computer.TALKING_MEMORY_PC, ""),
}
APPLE_NOTE = ("The box says speech data will be sent to Apple. Apple puts that sentence on every box like this. I only "
              "ask your Mac to do it by itself, and I stop if it can't.")
COPY_STATES = {"lowspace": "lowspace", "failed": "unreadable", "busy": "waited", "pc": "pc", "hevc_pc": "pc"}


def copy_code(r):
    if "too long" in str(r.get("detail") or ""):
        return "too_long"
    code = COPY_STATES.get(r.get("state"), "unreadable")
    if code == "pc" and addons.needed() and addons.sixty_four():
        return "pc_blocked" if r.get("words") == this_computer.VIDEO_STOPPED_PC else "pc_addons"
    return code


def sound_code(how):
    s = _sound()
    return {s._NO_SOUND: "no_talking", s.NEEDS_ADDON: "pc_addons", s.ADDON_STOPPED: "pc_blocked"}.get(
        how, "too_long" if "too long" in str(how) else "unreadable")


def line_for(code):
    if code in JOB_WORDS:
        return JOB_WORDS[code]
    return OUR_JOB_WORDS.get(code, OUR_JOB_WORDS["failed"])[0]


class JobProblem(Exception):

    def __init__(self, code, detail=""):
        super().__init__(code)
        self.code, self.detail = code, str(detail or "")[:1500]


def _vm():
    return reel_page._video()


def _sound():
    return reel_page._reel_module("sound")


def _transcribe():
    return reel_page._reel_module("transcribe")


def transcriber():
    return _transcribe().pick(TALK_HOME)


def limits(length):
    n = max(0.0, float(length or 0))
    d = {"turn": float(_vm().TURN_WAIT), "setup": SETUP_LIMIT, "ask": float(_transcribe().ASK_WAIT),
         "copy": max(300.0, 8 * n) if addons.needed() else max(120.0, 3 * n), "sound": max(120.0, n), "words": max(300.0, 4 * n), "grace": JOB_GRACE, "spare": 60.0}
    t = os.environ.get(TEST_LIMITS)
    if t:
        try:
            d.update({k: float(v) for k, v in json.loads(t).items() if k in d})
        except (ValueError, TypeError, AttributeError):
            pass
    d["ceiling"] = d["setup"] + d["ask"] + d["copy"] + d["sound"] + d["words"] + d["grace"] + d["spare"]
    return d


def job_path(kit):
    return Path(kit) / ".kit" / JOB


def read_job(kit):
    try:
        j = json.loads(job_path(kit).read_text(encoding="utf-8"))
        return j if isinstance(j, dict) else None
    except (OSError, ValueError):
        return None


def write_job(kit, j):
    arrange.write_whole(job_path(kit), j)


def _fnum(v):
    try:
        return float(v or 0)
    except (TypeError, ValueError):
        return 0.0


def job_running(kit):
    p = Path(kit) / ".kit" / JOB_LOCK
    try:
        if p.is_file():
            with open(p, "a", encoding="utf-8") as f:
                got = this_computer.try_lock(f, shared=True)
                if got is False:
                    return True
                if got:
                    this_computer.unlock(f)
                    return False
    except OSError:
        pass
    j = read_job(kit) or {}
    if j.get("state") != "running":
        return False
    return time.time() < _fnum(j.get("until")) + 60 and arrange._pid_alive(j.get("pid"))


def _starting(j):
    return bool(j) and j.get("state") == "queued" and not j.get("pid") and time.time() - _fnum(j.get("t")) < JOB_BOOT


def settle(kit):
    kit = Path(kit)
    try:
        if _slim(kit).get("status") != "working":
            return False
    except Unreadable:
        return False

    def gone():
        j = read_job(kit) or {}
        until = _fnum(j.get("until"))
        if j.get("state") == "running" and until and time.time() > until + JOB_GRACE:
            return "too_long"
        if job_running(kit) or _starting(j):
            return None
        return "interrupted"

    if gone() is None:
        return False
    done = []

    def fn(rec):
        code = gone()
        if rec.get("status") != "working" or code is None:
            return False
        j = read_job(kit) or {}
        if _landed(rec, j):
            _ready(rec, j)
            code = "landed"
        else:
            _stopped(rec, line_for(code))
        done.append((code, j.get("id")))
    try:
        change(kit, fn)
    except (Busy, Unreadable, OSError):
        return False
    if done:
        j = read_job(kit) or {}
        if j.get("id") == done[0][1] and j.get("state") in ("queued", "running"):
            _job_over(kit, j.get("id"), "done" if done[0][0] == "landed" else "problem")
        log(f"{kit.name}: the job turning its video into words was gone ({done[0][0]}); the record says so now")
        try:
            cleared = clear_stale_work()
            if cleared:
                log(f"cleared the scratch of {len(cleared)} talking job(s) that were stopped part way")
        except Exception:
            pass
    return bool(done)


def _landed(rec, j):
    if not isinstance(j, dict) or not isinstance(j.get("video"), str) or rec.get("video") != j["video"]:
        return False
    began = _fnum(j.get("t0")) or _fnum(j.get("t"))
    return bool(rec.get("words")) and bool(began) and isinstance(j.get("key"), str) and rec.get("video_key") == j["key"] \
        and _fnum(rec.get("transcribed")) >= began


def _ready(rec, j):
    if j.get("again") and any(k in rec for k in EDIT_FIELDS):
        fresh_edit(rec, "Edit my video again")
    rec["words_of"] = words_id(rec.get("video_key"), rec.get("words"))
    rec["status"], rec["step"], rec["problem"] = "ready", "", ""
    rec.setdefault("captions", True)
    first_cut_now(rec, rec)


def _stopped(rec, line):
    rec["status"] = "ready" if rec.get("words") else "problem"
    rec["step"], rec["problem"] = "", str(line)[:300]


def preview_path(kit, key):
    return Path(kit) / ".kit" / TALKING.lower() / str(key) / "preview.mp4"


def preview_for(kit, rec=None):
    kit = Path(kit)
    rec = rec if rec is not None else load(kit)
    name = rec.get("video")
    if not isinstance(name, str) or not name:
        return None
    hit = _plain_videos(kit, TALKING).get(_nfc(name).casefold())
    for key in ((_key_in(kit, TALKING, hit) if hit else None), rec.get("video_key")):
        if isinstance(key, str) and KEY.fullmatch(key) and preview_path(kit, key).is_file():
            return preview_path(kit, key)
    return None


MAKE_WORDS = {
    "no_script": NO_SCRIPT_MAKE,
    "gone": "Your talking video isn't in the Talking folder anymore.",
    "all_cut": "Everything is cut. Bring some words back first.",
    "went_wrong": "Something went wrong making it.",
}
OUR_MAKE_WORDS = {
    "photo_gone": ("A photo in your talking reel isn't in this shoot anymore. Take it off its words or put it back, "
                   "then make it again.",
                   ""),
    "video_gone": ("A video in your talking reel isn't in the Footage folder anymore. Take it off its words or put it "
                   "back, then make it again.",
                   ""),
    "no_capcut": ("I can't find CapCut's projects folder. Is CapCut installed, and has it been opened once?",
                  ""),
    "no_folder": ("I couldn't make the project's folder in CapCut's projects folder. Nothing was written.",
                  ""),
    "no_name": ("I couldn't give the CapCut project its name. Nothing was added to CapCut. Try again.",
                ""),
}
CAPCUT_STOPS = ("no_capcut", "no_folder", "no_name")


def make_line(code):
    if code in MAKE_WORDS:
        return MAKE_WORDS[code]
    if code in OUR_MAKE_WORDS:
        return OUR_MAKE_WORDS[code][0]
    if code in ("working", "making"):
        return JOB_WORDS["still_working"]
    if code == "changed":
        return line_for("changed")
    if code == "trouble":
        return TROUBLE
    return MAKE_WORDS["went_wrong"]


def make_words(kit, code, rec=None):
    if code != "points":
        return make_line(code)
    try:
        return points_gate(kit, rec if rec is not None else load(kit))["words"] or kit_points.WORDS["didnt"]
    except (Unreadable, OSError):
        return TROUBLE


def points_press(kit, code):
    if code != "points":
        return {}
    s = kit_points.status(Path(kit)) or {}
    return {"find": bool(s.get("find")), "accept": bool(s.get("accept"))}


def make_problem(kit, rec=None):
    kit = Path(kit)
    rec = rec if rec is not None else load(kit)
    if job_running(kit) or rec.get("status") == "working":
        return "working"
    if not rec.get("words"):
        return "no_script"
    vs = video_state(kit, rec)
    if vs == "changed":
        return "changed"
    if vs != "here" and not pointing(kit):
        return "gone"
    pcs = _engine().pieces(rec)
    if not pcs:
        return "all_cut"
    if pointing(kit) and not points_gate(kit, rec, pcs)["ok"]:
        return "points"
    return None


def can_make(kit, rec=None):
    code = make_problem(kit, rec)
    return (True, "") if code is None else (False, make_words(kit, code, rec))


SAID_AS_IS = ("no_talking", "over_30")


def facts_problem(f):
    if not isinstance(f, dict) or f.get("refused"):
        return "unreadable"
    if not f.get("has_audio"):
        return "no_talking"
    if _fnum(f.get("length")) > MAX_TALK:
        return "over_30"
    if _fnum(f.get("length")) <= 0:
        return "unreadable"
    return None


_START = threading.Lock()
STILL_SCRIPT = "I'm still turning your video into a script. Give it a minute, then try again."
STILL_MAKING = "I'm still making this reel in CapCut. Give it a minute, then try again."


def talk_fresh(rec):
    return {"captions": True, "photo_mode": ""}


def reel_info(kit):
    return reels.info(_slim(kit), TALK_FIRST)


def which_reel(kit, words):
    slim = _slim(kit)
    if not words:
        return reels.current(slim, TALK_FIRST)
    vid, why = reels.find(slim, words, TALK_FIRST, "talking reel")
    if vid is None:
        raise Stop(why + " Nothing was changed.")
    return vid


def reel_line(kit, vid):
    info = reel_info(kit)
    if len(info["versions"]) < 2:
        return ""
    name = next((v["name"] for v in info["versions"] if v["id"] == vid), "")
    names = ", ".join(f"\"{v['name']}\"" for v in info["versions"])
    return (f"This shoot has {len(info['versions'])} talking reels ({names}). This is \"{name}\""
            + (", the one open on the page." if vid == info["current"] else ", not the one open on the page.")
            + " Each has its own video, cuts and photos; name another with --reel \"<its name>\".")


def version_op(kit, ask):
    kit = Path(kit)
    if not isinstance(ask, dict):
        return _bad()
    with _START, _MAKE_ROUTE:
        if ask.get("op") != "rename":
            try:
                settle(kit)
            except (Unreadable, OSError):
                return 503, {"ok": False, "why": "trouble", "words": TROUBLE}
            if job_running(kit) or _starting(read_job(kit)):
                return 409, {"ok": False, "why": "working", "words": STILL_SCRIPT}
            mj = read_make(kit) or {}
            if make_running(kit) or (mj.get("state") == "queued" and not mj.get("pid") and time.time() - _fnum(mj.get("t")) < JOB_BOOT):
                return 409, {"ok": False, "why": "making", "words": STILL_MAKING}
        out = {}

        def fn(rec):
            for k in WORD_FIELDS:
                rec.pop(k, None)
            try:
                changed = reels.op(rec, ask, TALK_LIVE, talk_fresh, TALK_FIRST, TALK_WORD)
            except reels.Wrong as e:
                raise Refused(str(e) or NOT_UNDERSTOOD)
            out.update(reels.info(rec, TALK_FIRST))
            if not changed:
                return False
            entry = words_for(kit, rec.get("video"))
            _join(rec, entry)
            _stale_edit(rec, entry, "its script was made again")
            return None
        try:
            rec = change(kit, fn)
        except Refused as e:
            return 400, {"ok": False, "words": str(e)}
        except Busy:
            return 503, {"ok": False, "why": "busy", "words": BUSY}
        except (Unreadable, OSError) as e:
            log(f"{kit.name}: a talking reel could not be started, opened or renamed ({e.__class__.__name__}: {e})")
            return 503, {"ok": False, "why": "trouble", "words": TROUBLE}
        out.update(ok=True, rev=_rev(rec))
        return 200, out


OPEN_BROUGHT = True
BROUGHT_MARK = "brought_from"
PASSED_OVER = "passed_over"


def open_brought(kit):
    kit = Path(kit)
    try:
        slim = _slim(kit)
    except (Unreadable, OSError):
        return None
    if not reels.several(slim) or slim.get("video") or slim.get(PASSED_OVER) or slim.get(BROUGHT_MARK):
        return None
    with _START, _MAKE_ROUTE:
        try:
            settle(kit)
            if job_running(kit) or _starting(read_job(kit)) or make_running(kit):
                return None
        except (Unreadable, OSError):
            return None
        got = {}

        def fn(rec):
            if not reels.several(rec) or rec.get("video") or rec.get(PASSED_OVER) or rec.get(BROUGHT_MARK):
                return False
            cur = reels.current(rec, TALK_FIRST)
            to = None
            for v in reels.listed(rec, TALK_FIRST):
                d = reels.data_of(rec, v["id"], TALK_LIVE, TALK_FIRST)
                if v["id"] != cur and isinstance(d.get(BROUGHT_MARK), dict) and isinstance(d.get("video"), str) and d["video"]:
                    to = v["id"]
                    break
            if to is None:
                return False
            for k in WORD_FIELDS:
                rec.pop(k, None)
            rec[PASSED_OVER] = time.strftime("%Y-%m-%d %H:%M:%S")
            reels.switch(rec, to, TALK_LIVE, TALK_FIRST)
            entry = words_for(kit, rec.get("video"))
            _join(rec, entry)
            _stale_edit(rec, entry, "its script was made again")
            got["to"] = to
            return None
        try:
            change(kit, fn)
        except (Busy, Unreadable, OSError, reels.Wrong, Stop) as e:
            log(f"{kit.name}: the brought talking reel could not be opened ({e.__class__.__name__}: {e})")
            return None
        return got.get("to")


def start(kit, video):
    kit = Path(kit)
    tr = transcriber()
    why = tr.why() if tr.name == "none" else tr.cant_start()
    if why:
        return 200, {"ok": False, "why": why, "words": line_for(why)}
    with _START:
        talks = list_talks(kit)
        talk = talk_by_key(kit, video, talks) or talk_by_name(kit, video, talks)
        if talk is None and pointing(kit):
            why = cant_tell(kit)
            return (503, {"ok": False, "why": "trouble", "words": why}) if why else (404, {"ok": False, "why": "gone", "words": NOT_IN_KIT})
        if talk is None:
            return 404, {"ok": False, "why": "gone", "words": JOB_WORDS["not_in_folder"]}
        if job_running(kit) or _starting(read_job(kit)):
            return 409, {"ok": False, "why": "working", "words": JOB_WORDS["still_working"]}
        stuck = points_line(kit, talk["name"])
        if stuck:
            return 200, dict({"ok": False, "why": "points", "words": stuck}, **points_press(kit, "points"))
        bad = facts_problem(talk["facts"])
        if bad:
            return 200, {"ok": False, "why": bad, "words": line_for(bad)}
        name, jid = talk["name"], os.urandom(6).hex()
        try:
            again = bool(words_for(kit, name))
            kitmod.hidden(kit)
            write_job(kit, {"id": jid, "state": "queued", "t": time.time(), "video": name, "key": talk["key"],
                            "again": again, "length": _fnum(talk["facts"].get("length"))})

            def fn(rec):
                if rec.get("video") != name:
                    switch_video(rec, name)
                rec["status"], rec["step"], rec["problem"] = "working", JOB_WORDS["ready_video"], ""
                rec.setdefault("captions", True)
            change(kit, fn)
        except Busy:
            _job_over(kit, jid, "problem")
            return 503, {"ok": False, "why": "busy", "words": BUSY}
        except (Unreadable, OSError) as e:
            log(f"{kit.name}: Edit my video could not start ({e.__class__.__name__}: {e})")
            _job_over(kit, jid, "problem")
            return 503, {"ok": False, "why": "trouble", "words": TROUBLE}
        try:
            fresh.LOGS.mkdir(parents=True, exist_ok=True)
            with open(LOG, "a", encoding="utf-8") as out:
                this_computer.popen_detached([sys.executable, str(HERE / "talking_rec.py"), "job", str(kit), "--id", jid],
                                             stdout=out, stderr=subprocess.STDOUT, **arrange._child_env())
        except OSError as e:
            log(f"{kit.name}: the job could not be started: {e}")
            _job_over(kit, jid, "problem")
            _fail(kit, name, line_for("failed"))
            return 200, {"ok": False, "why": "failed", "words": line_for("failed")}
        return 200, {"ok": True}


def _job_over(kit, jid, state):
    try:
        j = read_job(kit) or {}
        if j.get("id") == jid:
            j.update(state=state, t=time.time())
            write_job(kit, j)
    except OSError:
        pass


def _fail(kit, name, line, j=None):
    def fn(rec):
        if rec.get("video") != name or rec.get("status") != "working":
            return False
        if j is not None and _landed(rec, j):
            _ready(rec, j)
        else:
            _stopped(rec, line)
    try:
        change(kit, fn)
    except (Busy, Unreadable, OSError) as e:
        log(f"{Path(kit).name}: the record could not be told the job stopped ({e.__class__.__name__}); settle() will")


def _step(kit, name, line):
    def fn(rec):
        if rec.get("video") != name or rec.get("status") != "working" or rec.get("step") == line:
            return False
        rec["step"] = line
    try:
        change(kit, fn)
    except (Busy, Unreadable, OSError):
        pass


def _work_alive(d):
    try:
        with open(d / ".lock", "a", encoding="utf-8") as f:
            got = this_computer.try_lock(f)
            if got is False:
                return True
            if got:
                this_computer.unlock(f)
                return False
    except OSError:
        return True
    try:
        o = json.loads((d / "owner.json").read_text(encoding="utf-8"))
        return time.time() < _fnum(o.get("until")) + 60 and arrange._pid_alive(o.get("pid"))
    except (OSError, ValueError, AttributeError):
        return False


LOOK_ID = re.compile(r"(?:listen|face)-[0-9a-f]{8}")
LOOK_OLD = 3600.0


def _hold_work(d, until):
    d.mkdir(parents=True, exist_ok=True)
    wf = None
    try:
        wf = open(d / ".lock", "a", encoding="utf-8")
        this_computer.try_lock(wf)
        (d / "owner.json").write_text(json.dumps({"pid": os.getpid(), "until": until}), encoding="utf-8")
    except OSError:
        pass
    return wf


def _drop_work(d, wf):
    if wf is not None:
        this_computer.unlock(wf)
        wf.close()
    shutil.rmtree(d, ignore_errors=True)


def clear_stale_work():
    out = []
    try:
        names = sorted(os.listdir(WORK))
    except OSError:
        return out
    for n in names:
        d = WORK / n
        try:
            look = LOOK_ID.fullmatch(n)
            if not (look or JOB_ID.fullmatch(n)) or d.is_symlink() or not d.is_dir():
                continue
            if look and not (d / ".lock").exists() and time.time() - d.stat().st_mtime < LOOK_OLD:
                continue
            if time.time() - d.stat().st_mtime < WORK_YOUNG or _work_alive(d):
                continue
            shutil.rmtree(d)
            out.append(n)
        except OSError:
            continue
    return out


BUILD_DIR = re.compile(r"build-(\d+)-[0-9a-f]{6}")


def clear_stale_builds():
    out = []
    try:
        names = sorted(os.listdir(TALK_HOME))
        old = float(_transcribe().BUILD_LIMIT) + 120
    except OSError:
        return out
    for n in names:
        m = BUILD_DIR.fullmatch(n)
        d = TALK_HOME / n
        try:
            if not m or d.is_symlink() or not d.is_dir():
                continue
            if time.time() - d.stat().st_mtime < old or arrange._pid_alive(int(m.group(1))):
                continue
            shutil.rmtree(d)
            out.append(n)
        except (OSError, ValueError):
            continue
    return out


def _copy_usable(p):
    try:
        if Path(p).stat().st_size < COPY_SMALLEST:
            return False
        return _fnum(_vm().facts(p).get("length")) > 0
    except Exception:
        return False


def _set_copy_aside(p):
    p = Path(p)
    base = f"preview.unusable-{time.strftime('%Y%m%d-%H%M%S')}"
    for k in range(1, 100):
        dst = p.with_name(base + ("" if k == 1 else f"-{k}") + ".mp4")
        if not os.path.lexists(dst):
            os.rename(p, dst)
            log(f"{p.parent.parent.parent.parent.name}: the small copy {p.parent.name}/{p.name} was no video; set aside as {dst.name}")
            return dst
    raise OSError("no free name to set the unusable small copy aside under")


def _save_words(kit, name, key, words, info, more, again):
    for k in range(SAVE_TRIES):
        try:
            return put_words(kit, name, key, words, info=info, more=more, again=again, switch=False, first_cut=True)
        except Busy:
            if k == SAVE_TRIES - 1 or time.time() > _UNTIL[0] - 2 * LOCK_WAIT:
                raise
            time.sleep(1.0)


class _Turn:

    def __init__(self, wait):
        self.wait, self.cm, self.ok = wait, None, False

    def __enter__(self):
        try:
            TALK_HOME.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass
        self.cm = kitmod._held(TALK_HOME / TALK_TURN, self.wait)
        self.ok = self.cm.__enter__() is not False
        return self.ok

    def __exit__(self, *a):
        return self.cm.__exit__(*a)


_UNTIL = [0.0]
_JOB_WRITE = threading.Lock()


def _watchdog(kit, jid, name, finished):
    while not finished.wait(0.25):
        if time.time() <= _UNTIL[0]:
            continue
        with _JOB_WRITE:
            if finished.is_set():
                return
            log(f"{Path(kit).name}: the job turning its video into words ran past its limits and was stopped")
            _fail(kit, name, line_for("too_long"))
            _job_over(kit, jid, "problem")
            this_computer.stop_scripts()
            if JOB_ID.fullmatch(str(jid)):
                shutil.rmtree(WORK / jid, ignore_errors=True)
            this_computer.stop_tree(os.getpid())
            os._exit(1)


def measure_quiet(wav, kit=None):
    try:
        got = _sound().quiet_stretches(wav)
    except Exception as e:
        got = None
        log(f"{Path(kit).name if kit else '?'}: the talk's quiet could not be measured ({e.__class__.__name__}: {str(e)[:200]})")
    return got if isinstance(got, dict) and isinstance(got.get("quiet"), list) else None


def _work(kit, j, work, lim):
    vm, name = _vm(), j["video"]
    talk = talk_by_name(kit, name)
    if talk is None:
        raise JobProblem("not_in_folder")
    if talk.get("state", "here") != "here":
        raise JobProblem("points", talk["state"])
    key, f = talk["key"], talk["facts"]
    bad = facts_problem(f)
    if bad:
        raise JobProblem(bad, f.get("refused", ""))
    tr = transcriber()
    if tr.name == "none":
        raise JobProblem(tr.why())

    def say(code):
        _step(kit, name, {"setup": OUR_JOB_WORDS["setup"][0], "asking": OUR_JOB_WORDS["asking"][0]}.get(code, JOB_WORDS["to_script"]))

    asked = time.time()
    with _Turn(lim["turn"]) as mine:
        if not mine:
            raise JobProblem("waited", "another shoot's talking job kept the turn")
        waited = time.time() - asked
        tr.setup(time.time() + lim["setup"], say)
        _step(kit, name, JOB_WORDS["ready_video"])
        with vm.turn(max(0.0, lim["turn"] - waited)) as ok:
            if not ok:
                raise JobProblem("waited", "the computer's video turn didn't come")
            with _JOB_WRITE:
                _UNTIL[0] = time.time() + lim["copy"] + lim["sound"] + lim["ask"] + lim["words"] + lim["grace"] + lim["spare"]
                j["until"] = _UNTIL[0]
                write_job(kit, j)
            pv = preview_path(kit, key)
            if os.path.lexists(pv) and not _copy_usable(pv):
                _set_copy_aside(pv)
            r = vm.preview_copy(talk["path"], pv, f=f, timeout=lim["copy"], wait=0)
            if not r.get("ok"):
                raise JobProblem(copy_code(r), f"the small copy: {r.get('state')} {r.get('detail') or ''}")
            _step(kit, name, JOB_WORDS["to_script"])
            wav, how = _sound().speech_wav(talk["path"], work / "sound.wav", timeout=lim["sound"])
            if wav is None:
                raise JobProblem(sound_code(how), f"the sound: {how}")
            heard = measure_quiet(wav, kit)
            if tr.holds_turn:
                got = tr.run(wav, LANG, time.time() + lim["words"], say)
        if not tr.holds_turn:
            got = tr.run(wav, LANG, time.time() + lim["words"], say)
    words = got.get("words") if isinstance(got, dict) else None
    if not words:
        raise JobProblem("no_talking", "the transcriber gave no words")
    if pointing(kit):
        now = kit_points.video_by_vname(kit, name, "talking") or {}
        if now.get("key") != key or now.get("state") == "changed":
            raise JobProblem("changed", "the video was saved again while its script was being made")
    elif _key_of(talk["path"]) != key:
        raise JobProblem("changed", "the video was exported again while its script was being made")
    j["key"] = key
    more = {"how": got.get("how"), "ondevice": got.get("ondevice")}
    if heard is not None:
        more["quiet"], more["quiet_db"] = heard["quiet"], heard["db"]
    _save_words(kit, name, key, words, {"w": f.get("w"), "h": f.get("h"), "dur": f.get("length")},
                more, bool(j.get("again")))


def cmd_job(kit, jid):
    kit = Path(kit)
    t0 = time.time()
    arrange._own_output()
    try:
        arrange.make_folder(kit / ".kit")
        f = open(kit / ".kit" / JOB_LOCK, "a", encoding="utf-8")
    except OSError:
        f = None
    got = None
    if f is not None:
        end = time.time() + 3.0
        while True:
            got = this_computer.try_lock(f)
            if got is not False or time.time() > end:
                break
            time.sleep(0.05)
    if got is False:
        f.close()
        return 0
    work, wf = WORK / jid, None
    try:
        j = read_job(kit) or {}
        if j.get("id") != jid or j.get("state") != "queued" or not isinstance(j.get("video"), str):
            return 0
        name = j["video"]
        try:
            now = _slim(kit)
            wanted = now.get("status") == "working" and now.get("video") == name
        except Unreadable:
            wanted = True
        if not wanted:
            log(f"{kit.name}: a job started late for {name!r}; the record no longer waits for it, so it did nothing")
            _job_over(kit, jid, "problem")
            return 0
        lim = limits(j.get("length"))
        _UNTIL[0] = t0 + lim["turn"] + lim["ceiling"]
        j.update(state="running", pid=os.getpid(), t0=t0, t=time.time(), until=_UNTIL[0])
        write_job(kit, j)
        this_computer.awake_while()
        finished = threading.Event()
        threading.Thread(target=_watchdog, args=(kit, jid, name, finished), daemon=True).start()
        line = None
        try:
            cleared = clear_stale_work()
            clear_stale_builds()
            if cleared:
                log(f"cleared the scratch of {len(cleared)} talking job(s) that were stopped part way")
            work.mkdir(parents=True, exist_ok=True)
            wf = open(work / ".lock", "a", encoding="utf-8")
            this_computer.try_lock(wf)
            (work / "owner.json").write_text(json.dumps({"pid": os.getpid(), "until": _UNTIL[0], "kit": kit.name}), encoding="utf-8")
            _work(kit, j, work, lim)
        except JobProblem as e:
            line = ("" if e.code in SAID_AS_IS else points_line(kit, name)) or line_for(e.code)
            log(f"{kit.name}: the video could not be turned into words ({e.code}): {e.detail}")
        except (Busy, Unreadable) as e:
            line = str(e)
            log(f"{kit.name}: the video's words could not be saved ({e.__class__.__name__})")
        except Exception as e:
            state = getattr(e, "state", None)
            line = ("" if state in SAID_AS_IS else points_line(kit, name)) or line_for(state if isinstance(state, str) else "failed")
            log(f"{kit.name}: the video could not be turned into words ({e.__class__.__name__}: {state or ''}): "
                f"{getattr(e, 'detail', '') or str(e)[:600]}")
        with _JOB_WRITE:
            finished.set()
            if line:
                _fail(kit, name, line, j)
            _job_over(kit, jid, "problem" if line else "done")
        return 1 if line else 0
    finally:
        if wf is not None:
            try:
                this_computer.unlock(wf)
            except (OSError, ValueError):
                pass
            wf.close()
        if JOB_ID.fullmatch(jid):
            shutil.rmtree(work, ignore_errors=True)
        if f is not None:
            if got:
                this_computer.unlock(f)
            f.close()


def cmd_setup(check=False):
    tr = transcriber()
    rep = tr.report()
    say(f"Turning talking into words on this {this_computer.COMPUTER}: {rep.get('how')}")
    if tr.name == "none":
        say(f"  Not possible here: {line_for(tr.why())}")
        return 1
    if tr.name == "pc-speech":
        return addons.check("talking", out=lambda s: say("  " + s))
    tools = rep.get("tools")
    if isinstance(tools, dict):
        say("  Apple's tools: " + ("found" if tools.get("found") else f"NOT found ({tools.get('why')})"
            if tools.get("found") is not None else "not looked for"))
    if "built" in rep:
        say("  The small app that listens: " + ("built" if rep["built"] else
            ("there, but from an older version: it will be built again" if rep.get("app_there") else "not built yet")))
    perm = rep.get("permission") or {}
    if "permission" in rep:
        say("  Speech Recognition, as last seen: " + (f"{perm.get('state')} ({perm.get('when')})" if perm.get("state") else
            "never asked yet (the Mac asks the first time a video is turned into a script; its box names Assistant "
            "Transcriber and the button is Allow)"))
    if check:
        return 0
    if not tr.needs_setup():
        say("Nothing to set up: it is ready.")
        return 0
    with _Turn(SETUP_TURN_WAIT) as mine:
        if not mine:
            say("STOP: a talking video is being turned into a script right now, and that job does this setup "
                "itself when it is needed. Nothing was done. Run this again once it has finished.")
            return 3
        clear_stale_builds()
        return _setup_now(tr)


def _setup_now(tr):
    if not tr.needs_setup():
        say("Nothing to set up: it is ready.")
        return 0
    try:
        tr.setup(time.time() + SETUP_LIMIT, None)
    except Exception as e:
        state = getattr(e, "state", None)
        log(f"setup: {e.__class__.__name__}: {state or ''}: {getattr(e, 'detail', '') or str(e)[:600]}")
        if state in ("no_tools", "licence", "old_tools", "pc", "old_mac"):
            say(f"STOP: {line_for(state)}")
        else:
            say("STOP: the small app that listens could not be built on this Mac"
                + (" in the time it is given." if state == "too_long" else "."))
            say(f"  The Mac's own words for why are at the end of the talking log: {LOG}")
            say("  Read them, and tell them plainly what is in the way. Running this again with nothing changed will "
                "stop the same way, so don't send them round again; talking reels wait until that is sorted out. "
                "Their photo reel, carousel and stories are not affected.")
        if state == "no_tools":
            say("  Apple's Command Line Tools are not on this Mac. Ask them first; only with their yes, run "
                "`xcode-select --install` (it opens Apple's own install window), wait for it to finish, then run this again.")
        elif state == "licence":
            say("  Apple's licence for its tools has not been accepted on this Mac. Ask them to open Xcode once and "
                "agree, then run this again.")
        elif state == "old_tools":
            say("  Apple's tools are older than this macOS. Ask them to run Software Update (it offers the newer "
                "Command Line Tools), then run this again.")
        return 2
    say("Set up. The first video turned into a script will make the Mac ask once about Speech Recognition (the box "
        "names Assistant Transcriber; the button is Allow).")
    return 0


def folder_mark(kit):
    kit = Path(kit)
    parts = []
    if pointing(kit):
        parts = [[r, v["name"], v["key"], v["state"]] for r in ROLES.values() for v in kit_points.videos(kit, r)] + [cant_tell(kit)]
    for folder in (TALKING, reel_page.FOOTAGE) if not parts else ():
        for _, (name, p) in sorted(_plain_videos(kit, folder).items()):
            try:
                st = p.stat()
                parts.append([folder, name, st.st_size, st.st_mtime_ns, reel_page._just_changed(p)])
            except OSError:
                parts.append([folder, name, None, None])
    parts.append(arrange.sheet_stamp(kit))
    return hashlib.sha1(json.dumps(parts, ensure_ascii=False).encode("utf-8")).hexdigest()[:12]


FACES, FACES_PREV, FACES_LOCK = "talking-faces.json", "talking-faces.prev.json", "talking-faces.lock"
FACE_TIMES = (0.2, 0.45, 0.7)
FACE_EDGE = 640
FACE_WAIT = 3.0
FACE_AGAIN = 60.0
_FACE_BUSY = {}


def _faces_file(kit):
    d, _there = _read_json(Path(kit) / ".kit" / FACES)
    if not isinstance(d, dict) or not isinstance(d.get("videos"), dict):
        d = {"v": 1, "videos": {}}
    return d


def face_known(kit, name, key):
    try:
        e = _faces_file(kit)["videos"].get(name)
    except Unreadable:
        return None
    return e if isinstance(e, dict) and e.get("key") == key and key else None


def look_for_face(kit, name=None, wait=FACE_WAIT, patient=True):
    kit = Path(kit)
    work = held = None
    try:
        if name is None:
            name = _slim(kit).get("video")
        talk = talk_by_name(kit, name) if isinstance(name, str) and name else None
        if talk is None or facts_problem(talk["facts"]) == "unreadable":
            return None
        key, f = talk["key"], talk["facts"]
        known = face_known(kit, talk["name"], key)
        if known is not None:
            return known
        if talk.get("state", "here") != "here":
            return None
        mark = (str(kit), talk["name"])
        if not patient and time.time() - _FACE_BUSY.get(mark, 0.0) < FACE_AGAIN:
            return None
        face = None
        vm = _vm()
        length = _fnum(f.get("length"))
        clear_stale_work()
        work = WORK / ("face-" + os.urandom(4).hex())
        held = _hold_work(work, time.time() + LOOK_OLD)
        r = vm.stills(talk["path"], [length * t for t in FACE_TIMES], work, name="face", edge=FACE_EDGE, f=f, wait=wait)
        if not r.get("ok") and r.get("state") == "busy":
            _FACE_BUSY[mark] = time.time()
            return None
        _FACE_BUSY.pop(mark, None)
        files = [x["file"] for x in (r.get("stills") or []) if isinstance(x, dict) and x.get("file")] if r.get("ok") else []
        files = [str(Path(r["folder"]) / Path(x).name) if not os.path.isabs(str(x)) else str(x) for x in files]
        if files:
            import faces
            found = []
            for got in faces.find(files):
                boxes = (got or {}).get("faces") or []
                if boxes:
                    found.append(max(boxes, key=lambda b: b[2] * b[3]))
            if found:
                found.sort(key=lambda b: b[1])
                face = [round(float(v), 4) for v in found[len(found) // 2]]
        if not files and points_line(kit, talk["name"]):
            return None
        entry = {"key": key, "face": face, "w": f.get("w"), "h": f.get("h"), "at": time.time()}
        kitmod.hidden(kit)
        with kitmod._held(kit / ".kit" / FACES_LOCK, LOCK_WAIT) as got:
            if got is False:
                return None
            p = kit / ".kit" / FACES
            d = _faces_file(kit)
            if p.is_file():
                try:
                    reel_page._write_bytes_whole(p.with_name(FACES_PREV), p.read_bytes())
                except OSError:
                    pass
            d["videos"][talk["name"]] = entry
            arrange.write_whole(p, d)
        return entry
    except Exception as e:
        log(f"{kit.name}: the face in the talking video could not be looked for ({e.__class__.__name__}: {str(e)[:200]})")
        return None
    finally:
        if work is not None:
            _drop_work(work, held)


def circle_for(kit, rec):
    eng = _engine()
    info = rec.get("info") if isinstance(rec.get("info"), dict) else {}
    e = face_known(kit, rec.get("video"), rec.get("video_key")) if isinstance(rec.get("video"), str) else None
    if e:
        return eng.circle_crop(e.get("face"), e.get("w") or info.get("w"), e.get("h") or info.get("h"))
    return eng.circle_crop(None, info.get("w"), info.get("h"))


def has_circle(shots):
    return any(isinstance(x, dict) and x.get("spot") in ("circle", "pip") for x in (shots if isinstance(shots, list) else []))


BOX_FILE = "talking-box.json"


def box_look():
    try:
        v = json.loads((arrange.HOME / BOX_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        v = None
    return _engine().look_clean(v)


def _box_stored():
    try:
        return _engine().look_clean(json.loads((arrange.HOME / BOX_FILE).read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return None


def _write_box(v):
    p = arrange.HOME / BOX_FILE
    if v is None:
        try:
            p.unlink()
        except FileNotFoundError:
            pass
        return
    p.parent.mkdir(parents=True, exist_ok=True)
    arrange.write_whole(p, v)


def box_for(kit, rec):
    eng = _engine()
    info = rec.get("info") if isinstance(rec.get("info"), dict) else {}
    e = face_known(kit, rec.get("video"), rec.get("video_key")) if isinstance(rec.get("video"), str) else None
    if e:
        return eng.box_crop(e.get("face"), e.get("w") or info.get("w"), e.get("h") or info.get("h"))
    return eng.box_crop(None, info.get("w"), info.get("h"))


PAGE_REC = ("cut", "splits", "speeds", "edges", "video", "status", "step", "problem", "transcribed", "claude_cut", "photo_mode", "visual_note",
            "full_edit",
            "cap_pos", "cap_size", "captions", "updated")


def photos_landed(kit):
    if pointing(kit):
        return False
    try:
        return bool(reel_page.relist_if_changed(Path(kit)))
    except Exception as e:
        arrange.log(f"talking page: the Photos folder couldn't be compared with the list ({e.__class__.__name__})")
        return False


def state_for_page(kit, rev=None, mark=None, photos=False):
    kit = Path(kit)
    settle(kit)
    if photos:
        photos_landed(kit)
    working = job_running(kit) or _starting(read_job(kit))
    cant = cant_tell(kit)
    if cant and not kit_points.load(kit):
        return {"ok": False, "why": "trouble", "words": cant, "working": working}
    try:
        slim = _slim(kit)
        now = _rev(slim)
        fmark = folder_mark(kit)
        if rev is not None and rev == now and (mark is None or mark == fmark):
            return {"ok": True, "rev": now, "mark": fmark, "working": working, "step": str(slim.get("step") or "")}
        entry = words_for(kit, slim.get("video"))
    except Unreadable:
        return {"ok": False, "why": "trouble", "words": TROUBLE, "working": working}
    eng = _engine()
    rec = _join(slim, entry)
    coming = []
    talks = list_talks(kit, coming)
    has = bool(rec.get("words"))
    pcs = eng.pieces(rec) if has else []
    foot = _plain_videos(kit, reel_page.FOOTAGE)
    kept = {v["key"]: v["facts"] for v in pointed_videos(kit, reel_page.FOOTAGE)} if foot and pointing(kit) else {}
    shots = []
    for x in eng.shots(rec):
        x = dict(x)
        if x["v"]:
            hit = foot.get(_nfc(x["v"]).casefold())
            key = _key_in(kit, reel_page.FOOTAGE, hit) if hit else None
            x["v"] = {"key": key, "name": hit[0]} if key else {"key": gone_key(x["v"]), "name": x["v"], "gone": True}
            if not key and cant:
                x["v"].pop("gone")
            if key:
                try:
                    fx = kept[key] if key in kept else reel_page._facts(kit, hit[1], key)
                    w, h = int(fx.get("w") or 0), int(fx.get("h") or 0)
                except (OSError, TypeError, ValueError, AttributeError):
                    w = h = 0
                if w > 0 and h > 0:
                    x["v"]["w"], x["v"]["h"] = w, h
        shots.append(x)
    on_sheet = {x["n"] for x in arrange.sheet_rows(kit)}
    photos_gone = sorted({k for x in shots for k in x["ns"] if k not in on_sheet})
    out = {k: rec.get(k) for k in PAGE_REC if k in rec}
    out["me_look"] = box_look()
    if has_circle(shots) and isinstance(rec.get("video"), str) and face_known(kit, rec["video"], rec.get("video_key")) is None:
        look_for_face(kit, rec["video"], patient=False)
    out["made"] = any(isinstance(m, dict) and isinstance(m.get("project"), str) and m["project"] for m in _lst(rec, "made"))
    for k in ("video", "status", "step", "problem"):
        if k in out and not isinstance(out[k], str):
            out[k] = None if k == "video" else ""
    for k in ("transcribed", "updated"):
        if k in out and eng._num(out[k]) is None:
            out.pop(k)
    if "cap_pos" in out and not (isinstance(out["cap_pos"], dict) and all(eng._num(out["cap_pos"].get(k)) is not None for k in ("x", "y"))):
        out["cap_pos"] = None
    out["words"] = [dict({"w": w["w"], "start": w["start"], "end": w["end"]}, **({"w0": w["w0"]} if eng.heard(w) is not None else {}))
                    for w in eng._words(rec)]
    out["sentences"] = eng._sents(rec, out["words"]) if has else []
    out["cut"] = [list(p) for p in (eng._pair(x) for x in _lst(rec, "cut")) if p]
    out["claude_cut"] = rec["claude_cut"] if isinstance(rec.get("claude_cut"), list) else None
    out["captions"] = rec.get("captions") is not False
    out["cut_by"] = eng.BY_RULE if rec.get("cut_by") == eng.BY_RULE and out["claude_cut"] == out["cut"] and not _lst(rec, "edges") else ""
    out["edges"] = [{"w": w, "side": side, "t": t} for (w, side), t in sorted(eng.edges(rec).items())]
    out["cap_size"] = eng._num(rec.get("cap_size")) or 1
    out["photo_mode"] = rec.get("photo_mode") if rec.get("photo_mode") in ("me", "assistant") else ""
    info = rec.get("info") if isinstance(rec.get("info"), dict) else {}
    out["info"] = {"dur": info.get("dur") if info.get("dur") is not None else info.get("length")}
    earlier = rec.get("earlier") if isinstance(rec.get("earlier"), dict) else {}
    out["kept_for"] = sorted(k for k in earlier if isinstance(k, str))
    vers = reels.info(slim, TALK_FIRST)
    try:
        import kit_covers
        gone = kit_covers.away(kit)["talk"]
        vers["versions"] = [v for v in vers["versions"] if v["id"] not in gone or v["id"] == vers["current"]]
    except (Exception, SystemExit):
        pass
    return {"ok": True, "short": short_name(kit), "rev": now, "mark": fmark, "stamp": arrange.sheet_stamp(kit),
            "versions": vers["versions"], "current": vers["current"],
            "photos_gone": photos_gone,
            "folder": talking_dir(kit).is_dir() and talking_ok(kit),
            "videos": [{"key": v["key"], "name": v["name"]} for v in talks],
            "coming": [{"name": c["name"]} for c in coming],
            "working": working, "video_state": video_state(kit, rec), "rec": out,
            "pieces": pcs, "zooms": eng.zooms(rec), "shots": shots,
            "tight": eng.is_tight(rec), "circle": circle_for(kit, rec), "box": box_for(kit, rec),
            "captions": eng.captions(rec) if has else []}


def _no(what):
    raise Refused(what)


def _int(v, what):
    if type(v) is not int:
        _no(what)
    return v


def _number(v, what):
    if type(v) is int:
        if abs(v) > FAR:
            _no(what)
    elif type(v) is not float or v != v or v in (float("inf"), float("-inf")):
        _no(what)
    return float(v)


def _range(r, n, what):
    a, b = _int(r.get("a"), what), _int(r.get("b"), what)
    if not (0 <= a <= b < n):
        _no(what)
    return a, b


def _f_cut(v, ctx):
    if not isinstance(v, list) or len(v) > MAX_CUTS:
        _no("cut")
    out = []
    for x in v:
        if not isinstance(x, list) or len(x) != 2:
            _no("cut")
        a, b = _int(x[0], "cut"), _int(x[1], "cut")
        if not (0 <= a <= b < ctx["n"]):
            _no("cut")
        out.append([a, b])
    return out


def _f_splits(v, ctx):
    if not isinstance(v, list):
        _no("splits")
    out = sorted({_int(x, "splits") for x in v})
    if len(out) > MAX_SPLITS or any(not (0 < x < ctx["n"]) for x in out):
        _no("splits")
    return out


def _f_speeds(v, ctx):
    if not isinstance(v, list) or len(v) > MAX_RANGES:
        _no("speeds")
    out = []
    for r in v:
        if not isinstance(r, dict) or set(r) - {"a", "b", "v"}:
            _no("speeds")
        a, b = _range(r, ctx["n"], "speeds")
        sp = _number(r.get("v"), "speeds")
        if sp == 1.0:
            continue
        if sp not in PAGE_SPEEDS:
            _no("speeds")
        out.append({"a": a, "b": b, "v": sp})
    return out


def _f_zooms(v, ctx):
    if not isinstance(v, list) or len(v) > MAX_RANGES:
        _no("zooms")
    eng = _engine()
    out = []
    for r in v:
        if not isinstance(r, dict) or set(r) - {"a", "b", "kind", "amount", "pace"} or r.get("kind") not in ("punch", "zoom"):
            _no("zooms")
        a, b = _range(r, ctx["n"], "zooms")
        z = {"a": a, "b": b, "kind": r["kind"]}
        if "amount" in r:
            if not isinstance(r["amount"], str) or r["amount"] not in eng.ZOOM_AMOUNT[z["kind"]]:
                _no("zooms")
            if r["amount"] != eng.AMOUNT_DEFAULT:
                z["amount"] = r["amount"]
        if "pace" in r:
            if not isinstance(r["pace"], str) or r["pace"] not in eng.ZOOM_PACE[z["kind"]]:
                _no("zooms")
            if r["pace"] != eng.PACE_DEFAULT[z["kind"]]:
                z["pace"] = r["pace"]
        out.append(z)
    return out


def _f_box(v, what):
    if v is None:
        return None
    if not isinstance(v, dict) or set(v) != {"x", "y", "w"}:
        _no(what)
    x, y, w = (_number(v[k], what) for k in ("x", "y", "w"))
    return {"x": round(min(1.5, max(-0.5, x)), 4), "y": round(min(1.5, max(-0.5, y)), 4), "w": round(min(2.0, max(0.08, w)), 4)}


def _f_shots(v, ctx):
    if not isinstance(v, list) or len(v) > MAX_SHOTS:
        _no("shots")
    out = []
    for r in v:
        if not isinstance(r, dict) or set(r) - {"a", "b", "ns", "v", "from", "spot", "pos", "me"}:
            _no("shots")
        a, b = _range(r, ctx["n"], "shots")
        if r.get("spot") not in PLACE_SPOTS or not isinstance(r["spot"], str):
            _no("shots")
        ns = r.get("ns", [])
        if ns is None:
            ns = []
        if not isinstance(ns, list):
            _no("shots")
        ns = [_int(k, "shots") for k in ns][:MAX_NS]
        if any(k not in ctx["on_sheet"] and k not in ctx["stored_ns"] for k in ns):
            _no("shots")
        frm = r.get("from")
        frm = 0.0 if frm is None else _number(frm, "shots")
        if frm < 0:
            _no("shots")
        vkey, name, given = r.get("v"), None, None
        if isinstance(vkey, dict):
            if set(vkey) - {"key", "name", "gone", "w", "h"}:
                _no("shots")
            given, vkey = vkey.get("name"), vkey.get("key")
            if given is not None and _engine()._video_name(given) is None:
                _no("shots")
        if vkey is not None:
            if not isinstance(vkey, str) or not KEY.fullmatch(vkey):
                _no("shots")
            name = ctx["footage"]().get(vkey)
            if name is None:
                was = ctx["known"]().get(vkey) or given
                cf = _nfc(was).casefold() if isinstance(was, str) else None
                hit = ctx["foot_names"]().get(cf) if cf else None
                if hit:
                    name = hit[0]
                elif cf and cf in ctx["stored_v"]:
                    name = ctx["stored_v"][cf]
                elif ctx.get("cant_tell"):
                    raise Unreadable(ctx["cant_tell"])
                else:
                    continue
            ctx["seen"][vkey] = name
        elif not ns:
            _no("shots")
        out.append({"a": a, "b": b, "ns": [] if name else ns, "v": name, "from": round(frm, 3) if name else 0.0,
                    "spot": r["spot"], "pos": _f_box(r.get("pos"), "shots"), "me": _f_box(r.get("me"), "shots")})
    out.sort(key=lambda x: x["a"])
    if not ctx.get("stored_overlap") and overlapping(out):
        _no("shots")
    return out


def overlapping(shots):
    return any(y["a"] <= x["b"] for x, y in zip(shots, shots[1:]))


def _f_cap_pos(v, ctx):
    if v is None:
        return None
    if not isinstance(v, dict) or set(v) != {"x", "y"}:
        _no("cap_pos")
    return {k: round(min(0.98, max(0.02, _number(v[k], "cap_pos"))), 4) for k in ("x", "y")}


def _f_me_look(v, ctx):
    if v is None:
        return None
    if not isinstance(v, dict) or set(v) - {"shape", "zoom", "dx", "dy", "me"} or v.get("shape") not in _engine().BOX_ASPECT:
        _no("me_look")
    for k in ("zoom", "dx", "dy"):
        if k in v:
            _number(v[k], "me_look")
    if "me" in v:
        _f_box(v["me"], "me_look")
    return _engine().look_clean(v)


def _f_cap_size(v, ctx):
    if v is None or (type(v) in (int, float) and v == 0):
        return 1.0
    return round(min(3.0, max(0.4, _number(v, "cap_size"))), 2)


def _f_fixes(v, ctx):
    if not isinstance(v, dict) or len(v) > ctx["n"]:
        _no("fixes")
    out = {}
    for k, text in v.items():
        if not isinstance(k, str) or not re.fullmatch(r"[0-9]+", k) or not isinstance(text, str):
            _no("fixes")
        i = int(k)
        if i >= ctx["n"] or i in out:
            _no("fixes")
        text = " ".join(text.split())
        if len(text) > FIX_MOST:
            _no("fixes")
        out[i] = text
    return {str(i): text for i, text in sorted(out.items()) if text != ctx["heard"][i]}


MAX_EDGES = 2000


def _f_edges(v, ctx):
    if not isinstance(v, list) or len(v) > MAX_EDGES:
        _no("edges")
    out = {}
    for r in v:
        if not isinstance(r, dict) or set(r) != {"w", "side", "t"} or r["side"] not in ("a", "b"):
            _no("edges")
        w, t = _int(r["w"], "edges"), _number(r["t"], "edges")
        if not (0 <= w < ctx["n"]) or not (0 <= t <= ctx["dur"] + 1):
            _no("edges")
        out[(w, r["side"])] = round(t, 3)
    return [{"w": w, "side": side, "t": t} for (w, side), t in sorted(out.items())]


SAVE_FIELDS = {
    "edges": _f_edges,
    "cut": _f_cut, "splits": _f_splits, "speeds": _f_speeds, "zooms": _f_zooms, "shots": _f_shots,
    "cap_pos": _f_cap_pos, "cap_size": _f_cap_size, "fixes": _f_fixes, "me_look": _f_me_look,
    "captions": lambda v, ctx: v if type(v) is bool else _no("captions"),
    "photo_mode": lambda v, ctx: v if isinstance(v, str) and v in ("me", "assistant", "") else _no("photo_mode"),
    "visual_note": lambda v, ctx: " ".join(v.split())[:400] if isinstance(v, str) else _no("visual_note"),
}
CLEARS = {"zooms": ("moves", {}), "shots": ("photos", {})}


def _bad(words=NOT_UNDERSTOOD, code=400, **more):
    d = {"ok": False, "words": words}
    d.update(more)
    return code, d


def _stored(rec, k):
    eng = _engine()
    if k == "shots":
        return eng.shots(rec) if rec.get("shots") else []
    if k == "zooms":
        return eng.zooms(rec) if rec.get("zooms") else []
    if k == "captions":
        return rec.get("captions") if type(rec.get("captions")) is bool else None
    if k == "photo_mode":
        return rec.get("photo_mode")
    if k == "visual_note":
        return rec.get("visual_note") or ""
    if k == "cap_pos":
        return rec.get(k)
    if k == "cap_size":
        v = rec.get(k)
        return float(v) if type(v) in (int, float) and v else 1.0
    if k == "fixes":
        return {str(i): v for i, v in sorted(fixes_of(rec).items())}
    if k == "me_look":
        return _box_stored()
    return rec.get(k) or []


FULL_EDIT = ("asked", "cut", "place", "done")
NO_VIDEO_TO_EDIT = ("this talking reel has no video yet, so there is nothing to edit (on the page: Edit my video). "
                    "Nothing was changed.")


def set_full_edit(kit, state, reel=None):
    if state not in FULL_EDIT:
        raise Stop("the step is one of: " + ", ".join(FULL_EDIT))

    def fn(rec):
        if state != "asked" and not (isinstance(rec.get("video"), str) and rec["video"]):
            raise Stop(NO_VIDEO_TO_EDIT)
        if isinstance(rec.get("full_edit"), dict) and rec["full_edit"].get("state") == state:
            return False
        rec["full_edit"] = {"state": state, "t": round(time.time())}
        return True
    change(kit, fn, reel=reel)


def full_edit_state(rec):
    v = rec.get("full_edit")
    return v.get("state") if isinstance(v, dict) and v.get("state") in FULL_EDIT else None


def save_from_page(kit, body):
    kit = Path(kit)
    if not isinstance(body, dict) or set(body) - {"kit", "base", "page", "saved"}:
        return _bad()
    base, page, sent = body.get("base"), body.get("page"), body.get("saved")
    if type(base) is not int or base < 0 or not isinstance(page, str) or not PAGE_ID.fullmatch(page):
        return _bad()
    if not isinstance(sent, dict) or not sent or set(sent) - set(SAVE_FIELDS):
        return _bad()
    foot = {}
    cant = cant_tell(kit)
    if cant and not kit_points.load(kit):
        return _bad(cant, 503, why="trouble")

    def footage():
        if "v" not in foot:
            vids = kit_points.videos(kit, "footage") if pointing(kit) else reel_page.list_videos(kit)
            foot["v"] = {v["key"]: v["name"] for v in vids}
        return foot["v"]

    result = {}

    def fn(rec):
        eng = _engine()
        had = eng.shots(rec)
        stored_v = {_nfc(x["v"]).casefold(): x["v"] for x in had if x["v"]}
        keys = rec.get("shot_keys") if isinstance(rec.get("shot_keys"), dict) else {}
        memo = {}

        def known():
            if "k" not in memo:
                memo["k"] = {k: v for k, v in keys.items() if isinstance(k, str) and isinstance(v, str)}
                memo["k"].update({gone_key(n): n for n in stored_v.values()})
            return memo["k"]

        def foot_names():
            if "f" not in memo:
                memo["f"] = _plain_videos(kit, reel_page.FOOTAGE)
            return memo["f"]

        seen = {}
        words = eng._words(rec)
        info = rec.get("info") if isinstance(rec.get("info"), dict) else {}
        dur = eng._num(info.get("dur"))
        ctx = {"dur": dur if dur else (max([w["end"] for w in words] or [0]) + 10), "n": len(words), "heard": [w["w0"] if eng.heard(w) is not None else w["w"] for w in words],
               "on_sheet": {x["n"] for x in arrange.sheet_rows(kit)}, "footage": footage,
               "stored_ns": {k for x in had for k in x["ns"]}, "stored_v": stored_v, "known": known,
               "foot_names": foot_names, "seen": seen, "stored_overlap": overlapping(had), "cant_tell": cant}
        clean = {k: SAVE_FIELDS[k](v, ctx) for k, v in sent.items()}
        rev = _rev(rec)
        if all(_same(_stored(rec, k), v) for k, v in clean.items()):
            result["same"] = True
            return False
        src = rec.get("from") if isinstance(rec.get("from"), dict) else {}
        own = src.get("page") == page and src.get("base") == base
        if REV_CHECK and base != rev and not own:
            result["newer"] = True
            return False
        for k, v in clean.items():
            if k == "edges" and not v:
                rec.pop("edges", None)
                continue
            if k == "me_look":
                _write_box(v)
                continue
            rec[k] = v
            if k in CLEARS:
                rec[CLEARS[k][0]] = dict(CLEARS[k][1])
        if seen:
            both = dict(keys)
            for k, v in seen.items():
                both.pop(k, None)
                both[k] = v
            rec["shot_keys"] = dict(list(both.items())[-SHOT_KEYS_KEPT:])
        return True

    try:
        change(kit, fn, src={"page": page, "base": base})
        if has_circle(sent.get("shots")) and not result.get("newer"):
            look_for_face(kit, patient=False)
    except (Refused, TypeError, ValueError, KeyError, AttributeError, ArithmeticError):
        return _bad()
    except Busy:
        return _bad(BUSY, 503, why="busy")
    except Unreadable:
        return _bad(cant or TROUBLE, 503, why="trouble")
    except OSError as e:
        log(f"{kit.name}: a save from the page could not be written ({e.__class__.__name__}: {e})")
        return _bad(TROUBLE, 503, why="trouble")
    st = state_for_page(kit)
    if not st.get("ok"):
        return _bad(TROUBLE, 503, why="trouble")
    if result.get("newer"):
        return _bad(NEWER, 409, why="newer", state=st)
    return 200, st


def by_rule(rec):
    return (rec.get("cut_by") == _engine().BY_RULE and isinstance(rec.get("claude_cut"), list) and rec["claude_cut"] == _lst(rec, "cut")
            and not _lst(rec, "edges"))


def merge_ranges(pairs):
    out = []
    for a, b in sorted(pairs):
        if out and a <= out[-1][1] + 1:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def _wnum(v):
    if type(v) is int:
        return v
    if type(v) is float and v == v and abs(v) < FAR and v == int(v):
        return int(v)
    if isinstance(v, str) and 0 < len(v.strip()) <= 9 and all(c in "0123456789" for c in v.strip()):
        return int(v.strip())
    return None


def save_cut(kit, given, replace=False, reel=None):
    eng = _engine()
    out = {}

    def fn(rec):
        n = len(eng._words(rec))
        if not n:
            raise Stop(NO_SCRIPT)
        if not isinstance(given, dict) or not isinstance(given.get("cut"), list):
            raise Stop('the file should be {"cut": [[first word, last word], ...], "why": [...]}')
        cuts = []
        for pair in given.get("cut") or []:
            if not isinstance(pair, (list, tuple)) or len(pair) != 2:
                raise Stop("each cut is two word numbers, [first, last]")
            x, y = _wnum(pair[0]), _wnum(pair[1])
            if x is None or y is None or not (0 <= x <= y < n):
                raise Stop(f"{pair[0]}-{pair[1]} isn't a range of word numbers (0 to {n - 1})")
            cuts.append([x, y])
        cuts = merge_ranges(cuts)
        theirs = (bool(rec.get("cut")) or isinstance(rec.get("claude_cut"), list)) and rec.get("claude_cut") != _lst(rec, "cut")
        theirs = theirs or bool(_lst(rec, "edges"))
        if theirs and not replace:
            raise Stop(THEIR_CUTS)
        why = given.get("why")
        why = [str(w)[:WHY_LONG] for w in (why if isinstance(why, list) else [])][:WHY_MOST]
        if theirs and (rec.get("cut") != cuts or _lst(rec, "edges")):
            keep_replaced(rec, "cut --replace")
        rec["cut"], rec["claude_cut"], rec["claude_why"] = cuts, [list(c) for c in cuts], why
        rec.pop("edges", None)
        rec.pop("cut_by", None)
        out["n"], out["secs"] = len(cuts), eng.reel_seconds(eng.pieces(rec))
    change(kit, fn, reel=reel)
    return out["n"], out["secs"]


def post_scope(kit, reel=None):
    try:
        import single_posts
        if not single_posts.is_standing_kit(Path(kit)):
            return None
        return single_posts.scope(Path(kit), "talk", which_reel(kit, reel))
    except (Exception, SystemExit):
        return None


_STOP_WORDS = set("""a an and are as at be been but by can could did do does for from had has have he her here hers him his how i
if in into is it its just like me my of on or our out so some that the their them then there these they this to too up us
very was we were what when where which who why will with you your yours yeah okay ok um uh really actually gonna wanna got
get going know think one two all also about because more most much over than thing things way well want
photo photos picture pictures shoot shoots session video videos editor edit image images talk talking show place describe
happen happened see look example assistant reel post camera""".split())


def _tokens(text):
    out = set()
    for w in re.findall(r"[a-z]+", str(text or "").lower()):
        if len(w) < 3 or w in _STOP_WORDS:
            continue
        for end in ("ing", "ed", "es", "s"):
            if w.endswith(end) and len(w) - len(end) >= 3:
                w = w[:-len(end)]
                break
        out.add(w)
    return out


def _photo_texts(kit, nums):
    import photo_words
    own = photo_words.read(Path(kit))
    by_key = {}
    try:
        content = Path(kit).parent
        for d in content.iterdir():
            if d.is_dir() and not d.name.startswith(".") and d != Path(kit):
                for e in photo_words.read(d).values():
                    if isinstance(e, dict) and e.get("key") and (e.get("words") or e.get("tags")):
                        by_key.setdefault(e["key"], e)
    except OSError:
        pass
    out = {}
    for n in nums:
        e = own.get(str(n)) or {}
        other = by_key.get(e.get("key")) or {}
        out[n] = " ".join([str(e.get("words") or ""), " ".join(e.get("tags") or []),
                           str(other.get("words") or ""), " ".join(other.get("tags") or [])])
    return out


LIBRARY_MOST = 20


def _from_library(kit, words, keep, sents, nums, reel=None):
    try:
        import library_page as L
        import vault
        lib = L.data()
        v = vault.find()
        vrows = {r["n"]: r for r in arrange.sheet_rows(v)} if v is not None else {}
    except (Exception, SystemExit):
        return {}, nums
    cands = [p for p in lib.get("photos") or [] if str(p.get("id", "")).startswith("p") and not p.get("away")]
    all_said = _tokens(" ".join(words[i]["w"] for i in range(len(words)) if keep[i]))
    named = {sh["key"] for sh in lib.get("shoots") or [] if not sh.get("own") and (_tokens(sh.get("name", "")) - {"family", "card", "christmas"}) & all_said}
    if named:
        cands = [p for p in cands if p.get("key") in named]
    ctok = {p["id"]: _tokens(p.get("text", "")) for p in cands}
    chosen, used = {}, set()
    for k, (s0, e0) in enumerate(sents):
        kept_i = [i for i in range(s0, e0 + 1) if keep[i]]
        if not kept_i or k == 0 or len(used) >= LIBRARY_MOST:
            continue
        said = _tokens(" ".join(words[i]["w"] for i in kept_i))
        best, score = None, 0
        for p in cands:
            if p["id"] in used:
                continue
            sc = len(said & ctok[p["id"]])
            if sc > score:
                best, score = p, sc
        if best is not None:
            used.add(best["id"])
            chosen[k] = best["id"]
    if named:
        rest = [p for p in cands if p["id"] not in used]
        for k, (s0, e0) in enumerate(sents):
            if k == 0 or k in chosen or not rest or len(used) >= LIBRARY_MOST or not any(keep[s0:e0 + 1]):
                continue
            p = rest.pop(0)
            used.add(p["id"])
            chosen[k] = p["id"]
    if not chosen:
        return {}, nums
    try:
        code, out = L.add_to_post(Path(kit).name, "talk", list(dict.fromkeys(chosen.values())))
    except (Exception, SystemExit) as e:
        log(f"{Path(kit).name}: library photos couldn't come into the talking post: {e.__class__.__name__}")
        return {}, nums
    if not out.get("ok"):
        return {}, nums
    scope = post_scope(kit, reel)
    rows = arrange.sheet_rows(Path(kit))
    mine = set(scope["photos"]) if scope else set()
    by_name = {Path(r["file"]).name: r["n"] for r in rows if r["n"] in mine}
    pre = {}
    for k, pid in chosen.items():
        r = vrows.get(int(pid[1:]))
        n = by_name.get(Path(r["file"]).name) if r else None
        if n is not None:
            pre[k] = n
    return pre, [r["n"] for r in rows if r["n"] in mine]


def library_into_post(kit, ids, reel=None):
    import library_page as L
    held = []
    items, _left = L.resolve(ids, held)
    away = L.why_held(None, ids, items, held)
    if away:
        raise Stop(away)
    if not items:
        raise Stop("Those aren't in your library any more.")
    code, out = L.add_to_post(Path(kit).name, "talk", [x["id"] for x in items])
    if not out.get("ok"):
        raise Stop(out.get("words") or "That couldn't come in.")
    scope = post_scope(kit, reel)
    mine = set(scope["photos"]) if scope else None
    by_name = {Path(r["file"]).name: r["n"] for r in arrange.sheet_rows(Path(kit)) if mine is None or r["n"] in mine}
    vids = {v["name"]: v for v in footage_list(kit)}
    photos, clips = {}, {}
    for x in items:
        name = Path(x["src"]).name
        if x["kind"] == "photo" and name in by_name:
            photos[x["id"]] = by_name[name]
        elif x["kind"] == "video":
            v = vids.get(name) or next((y for k2, y in vids.items() if k2.startswith(Path(name).stem)), None)
            if v is not None:
                clips[x["id"]] = {"key": v["key"], "name": v["name"], "from": float((x.get("clip") or {}).get("start") or 0)}
    return photos, clips


def place_library_photo(kit, pid, a, b, reel=None):
    import library_page as L
    import vault
    v = vault.find()
    vrow = {r["n"]: r for r in arrange.sheet_rows(v)}.get(int(pid[1:])) if v is not None else None
    if vrow is None:
        raise Stop("That photo isn't in your library any more.")
    code, out = L.add_to_post(Path(kit).name, "talk", [pid])
    if not out.get("ok"):
        raise Stop(out.get("words") or "That photo couldn't come in.")
    scope = post_scope(kit, reel)
    mine = set(scope["photos"]) if scope else None
    by_name = {Path(r["file"]).name: r["n"] for r in arrange.sheet_rows(Path(kit)) if mine is None or r["n"] in mine}
    n = by_name.get(Path(vrow["file"]).name)
    if n is None:
        raise Stop("That photo couldn't come in.")
    eng = _engine()

    def fn(rec):
        words = eng._words(rec)
        if not (0 <= a <= b < len(words)):
            raise Stop("Those words aren't in the script any more.")
        keep = [x for x in eng.shots(rec) if x["b"] < a or x["a"] > b]
        keep.append({"a": a, "b": b, "ns": [n], "v": None, "from": 0.0, "spot": "pip", "pos": None, "me": None})
        rec["shots"], rec["photos"] = sorted(keep, key=lambda x: x["a"]), {}
    change(kit, fn, reel=reel)
    return n


def auto_place(kit, reel=None):
    eng = _engine()
    rec = load(kit, reel)
    words = eng._words(rec)
    if not words or eng.shots(rec):
        return 0
    keep = eng.kept(rec)
    scope = post_scope(kit, reel)
    nums = [r["n"] for r in arrange.sheet_rows(Path(kit))]
    if scope is not None:
        mine = set(scope["photos"])
        nums = [n for n in nums if n in mine]
    idea_nums = [n for n in (rec.get("idea_photos") or []) if type(n) is int]
    if idea_nums and scope is None:
        have = set(nums)
        nums = [n for n in idea_nums if n in have]
    vids = [v for v in footage_list(kit) if not v["refused"] and v["length"] > 0
            and (scope is None or v["name"] in scope["videos"])]
    if not nums and not vids and scope is None:
        return 0
    if rec.get("voiceover"):
        sents = [(s0, e0) for s0, e0 in eng._sents(rec, words)]
        shots, used_v, pi = [], set(), 0
        for k, (s0, e0) in enumerate(sents):
            kept_i = [i for i in range(s0, e0 + 1) if keep[i]]
            if not kept_i:
                continue
            a, b = kept_i[0], kept_i[-1]
            dur = float(words[b]["end"]) - float(words[a]["start"])
            v = next((v for v in vids if v["key"] not in used_v and v["length"] >= dur + 0.3), None) if len(shots) % 3 == 0 else None
            if v is not None:
                used_v.add(v["key"])
                shots.append({"a": a, "b": b, "v": v["key"], "from": 0, "spot": "full"})
            elif nums:
                shots.append({"a": a, "b": b, "ns": [nums[pi % len(nums)]], "spot": "full"})
                pi += 1
            else:
                v = next((v for v in vids if v["length"] >= dur + 0.3), None)
                if v is not None:
                    shots.append({"a": a, "b": b, "v": v["key"], "from": 0, "spot": "full"})
        if not shots:
            return 0
        n, _photos = save_place(kit, {"shots": shots}, replace=False, reel=reel)
        change(kit, lambda r: r.__setitem__("auto_placed", True), reel=reel, quiet=True)
        return n
    texts = _photo_texts(kit, nums)
    pre = {}
    if scope is not None:
        pre, nums = _from_library(kit, words, keep, eng._sents(rec, words), nums, reel)
        texts = _photo_texts(kit, nums)
    ptok = {n: _tokens(t) for n, t in texts.items()}
    vtok = {v["key"]: _tokens(Path(v["name"]).stem.replace("_", " ").replace("-", " ")) for v in vids}
    used_p, used_v, shots = set(), set(), []
    sents = [(s0, e0) for s0, e0 in eng._sents(rec, words)]
    for k, (s0, e0) in enumerate(sents):
        kept_i = [i for i in range(s0, e0 + 1) if keep[i]]
        if not kept_i or k == 0:
            continue
        a, b = kept_i[0], kept_i[-1]
        said = _tokens(" ".join(words[i]["w"] for i in kept_i))
        dur = float(words[b]["end"]) - float(words[a]["start"])
        best, score = None, 0
        if k in pre and pre[k] not in used_p:
            used_p.add(pre[k])
            shots.append({"a": a, "b": b, "ns": [pre[k]], "spot": "pip"})
            continue
        for n in nums:
            if n in used_p:
                continue
            sc = len(said & ptok.get(n, set()))
            if sc > score:
                best, score = ("p", n), sc
        for v in vids:
            if v["key"] in used_v or v["length"] < dur + 0.3:
                continue
            sc = len(said & vtok.get(v["key"], set()))
            if sc > score:
                best, score = ("v", v), sc
        if best is None:
            rest = [n for n in nums if n not in used_p]
            if not rest:
                continue
            best = ("p", rest[0])
        if best[0] == "p":
            used_p.add(best[1])
            shots.append({"a": a, "b": b, "ns": [best[1]], "spot": "pip"})
        else:
            used_v.add(best[1]["key"])
            shots.append({"a": a, "b": b, "v": best[1]["key"], "from": 0, "spot": "pip"})
    if not shots:
        return 0
    n, _photos = save_place(kit, {"shots": shots}, replace=False, reel=reel)
    change(kit, lambda r: r.__setitem__("auto_placed", True), reel=reel, quiet=True)
    return n


def save_place(kit, given, replace=False, reel=None):
    eng = _engine()
    out = {}
    scope = post_scope(kit, reel)

    def fn(rec):
        n = len(eng._words(rec))
        if not n:
            raise Stop(NO_SCRIPT)
        had = eng.shots(rec)
        try:
            shots = _stretches(kit, given, rec, n, eng, scope)
        except Stop:
            if had and not replace:
                raise Stop(THEIR_PHOTOS)
            raise
        if had and not replace:
            if not (rec.get("claude_shots") and (_same(had, shots) or placed_by(rec, had) == "assistant")):
                raise Stop(THEIR_PHOTOS)
        if had and not _same(had, shots):
            keep_replaced(rec, "place --replace")
        rec["shots"], rec["photos"], rec["claude_shots"] = shots, {}, True
        rec["claude_placed"] = shots_mark(shots)
        out["n"], out["photos"] = len(shots), sum(len(x["ns"]) for x in shots)
        out["videos"], out["circle"] = sum(1 for x in shots if x["v"]), has_circle(shots)
    change(kit, fn, reel=reel)
    if out.get("circle"):
        look_for_face(kit)
    save_place.videos = out.get("videos", 0)
    return out["n"], out["photos"]


def shots_mark(shots):
    return hashlib.sha1(json.dumps(shots, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]


def placed_by(rec, shots):
    if not shots or not rec.get("claude_shots") or not isinstance(rec.get("claude_placed"), str):
        return None
    return "assistant" if rec["claude_placed"] == shots_mark(shots) else "changed"


VIDEO_SLACK = 0.05
VIDEO_LEAST = 0.1
SPOT_NAMES = ", ".join(PLACE_SPOTS)
VIDEO_RULES = """Videos too: a stretch may be ONE video from their Footage folder in place of photos:
  {"a": first word, "b": last word, "v": the video's key from the list below, "from": the second it starts at, "spot": "pip"}.
  Choose it by what they SAY, as with photos ("it backs up your photos" gets the backup clip). A file's name is your
  only clue to what is in a video unless they told you, or you looked (the reel skill's footage look): when you can't
  tell which video goes with which words, ask them; never guess (the ideas are theirs). It plays without its
  sound, under their voice, and it must be long enough for the words it covers."""


def footage_list(kit):
    out = []
    points = pointing(kit)
    for v in pointed_videos(kit, reel_page.FOOTAGE) if points else reel_page.list_videos(Path(kit), members=False):
        f = v.get("facts") if isinstance(v.get("facts"), dict) else {}
        out.append({"key": v["key"], "name": v["name"], "length": _fnum(f.get("length")), "refused": bool(f.get("refused"))})
        if points and v.get("away"):
            out[-1]["away"] = v["away"]
    return out


def _footage_for(x, s0, e0, vids):
    v = x.get("v")
    if isinstance(v, dict):
        v = v.get("key") or v.get("name")
    if not isinstance(v, str) or not v.strip():
        raise Stop(f"{s0}-{e0}: \"v\" should be a video's key from the Footage list (`photos` prints it)")
    want = _nfc(v.strip()).casefold()
    hit = next((y for y in vids if y["key"] == v.strip()), None) or next((y for y in vids if _nfc(y["name"]).casefold() == want), None)
    if hit is None:
        raise Stop(f"{s0}-{e0}: {v.strip()[:80]!r} isn't a video in this shoot's Footage folder (`photos` lists them with their keys)")
    if hit.get("away") and hit["length"] <= 0 and not hit["refused"]:
        raise Stop(f"{s0}-{e0}: {hit['name']} hasn't been looked at yet. {hit['away']}")
    if hit["refused"] or hit["length"] <= 0 or _engine()._video_name(hit["name"]) is None:
        raise Stop(f"{s0}-{e0}: {hit['name']} can't be read as a video, so it can't be placed")
    if x.get("ns"):
        raise Stop(f"{s0}-{e0}: a stretch is photos or one video, not both")
    frm = x.get("from", 0)
    frm = 0.0 if frm is None else frm
    if type(frm) not in (int, float) or frm != frm or frm < 0 or frm > FAR:
        raise Stop(f"{s0}-{e0}: \"from\" is the second the video starts at (0 or more)")
    if hit["length"] - float(frm) < VIDEO_LEAST:
        raise Stop(f"{s0}-{e0}: {hit['name']} is {hit['length']:.1f} s long, so it can't start at {float(frm):.1f} s")
    return hit["name"], round(float(frm), 3), hit["length"]


def _stretches(kit, given, rec, n, eng, scope=None):
    if not isinstance(given, dict) or not isinstance(given.get("shots", []), list):
        raise Stop('the file should be {"shots": [{"a": first word, "b": last word, "ns": [photo numbers], "spot": "pip"}, ...]} '
                   '(a video instead of photos: "v": its key, "from": the second it starts at)')
    on_sheet = {x["n"] for x in arrange.sheet_rows(Path(kit))}
    if scope is not None:
        on_sheet &= set(scope["photos"])
    wants_video = any(isinstance(x, dict) and x.get("v") for x in given.get("shots") or [])
    if not on_sheet and not wants_video:
        raise Stop("this shoot has no numbered photo list yet (kit.py sheet makes it)" if scope is None
                   else "this single post has no photos of its own, so place its Footage videos only (\"v\")")
    vids = footage_list(kit) if wants_video else []
    if scope is not None:
        vids = [v for v in vids if v["name"] in scope["videos"]]
    lengths = {}
    keep = eng.kept(rec)
    rows = []
    for x in given.get("shots") or []:
        if not isinstance(x, dict) or _wnum(x.get("a")) is None or _wnum(x.get("b")) is None:
            raise Stop("each stretch needs a first word (a) and a last word (b), as word numbers")
        rows.append(x)
    shots, last = [], -1
    for x in sorted(rows, key=lambda x: _wnum(x["a"])):
        s0, e0 = _wnum(x["a"]), _wnum(x["b"])
        if not (0 <= s0 <= e0 < n) or s0 <= last:
            raise Stop(f"{s0}-{e0} isn't a range of word numbers that follows the one before it")
        if x.get("v"):
            name, frm, length = _footage_for(x, s0, e0, vids)
            if not isinstance(x.get("spot"), str) or x.get("spot") not in PLACE_SPOTS:
                raise Stop(f"{s0}-{e0}: each stretch needs a spot ({SPOT_NAMES})")
            if not any(keep[s0:e0 + 1]):
                raise Stop(f"{s0}-{e0}: every word there is cut, so the video would never show. Cover kept words only")
            shots.append({"a": s0, "b": e0, "ns": [], "v": name, "from": frm, "spot": x["spot"], "pos": None, "me": None})
            lengths[s0] = length
            last = e0
            continue
        raw = x.get("ns") if isinstance(x.get("ns"), list) else []
        ns = [_wnum(v) for v in raw]
        if not ns or None in ns or not isinstance(x.get("spot"), str) or x.get("spot") not in PLACE_SPOTS:
            raise Stop(f"{s0}-{e0}: each stretch needs photo numbers and a spot ({SPOT_NAMES})")
        missing = [k for k in ns if k not in on_sheet]
        if missing:
            raise Stop(f"{s0}-{e0}: photo {missing[0]} isn't one of this shoot's photos (the sheet's numbers are the page's)")
        if not any(keep[s0:e0 + 1]):
            raise Stop(f"{s0}-{e0}: every word there is cut, so the photo would never show. Cover kept words only")
        shots.append({"a": s0, "b": e0, "ns": ns[:MAX_NS], "v": None, "from": 0.0, "spot": x["spot"], "pos": None, "me": None})
        last = e0
    if lengths:
        with_these = dict(rec, shots=shots, photos={})
        spans = eng.shot_spans(with_these, eng.pieces(with_these))
        for x, span in zip(shots, spans):
            if not x["v"] or span is None:
                continue
            have = lengths[x["a"]] - x["from"]
            if have + VIDEO_SLACK < span["dur"]:
                raise Stop(f"{x['a']}-{x['b']}: {x['v']} has {have:.1f} s left from {x['from']:.1f} s, and those words take "
                           f"{span['dur']:.1f} s. Start it earlier, cover fewer words, or use a longer video")
    return shots


def cmd_show(kit, reel=None):
    eng = _engine()
    rec = load(kit, reel)
    words = eng._words(rec)
    if not words:
        raise Stop(NO_SCRIPT_SHOW)
    say(eng.RULES)
    say(f"\n{kit.name}: {rec.get('video')}, {len(words)} words. Each word is number:word (seconds).\n")
    for k, (s, e) in enumerate(eng._sents(rec, words)):
        line = " ".join(f"{i}:{words[i]['w']}" for i in range(s, e + 1))
        say(f"[{k}] {words[s]['start']:.1f}s  {line}")
    cut = [p for p in (eng._pair(x) for x in _lst(rec, "cut")) if p]
    if cut and by_rule(rec):
        say("\n" + RULE_CUT_SHOW + " " + ", ".join(f"{x}-{y}" for x, y in cut))
    elif cut:
        say("\nAlready cut (theirs or yours): " + ", ".join(f"{x}-{y}" for x, y in cut))
    elif by_rule(rec):
        say("\n" + RULE_CUT_NONE)
    if video_state(kit, rec) == "changed":
        say("\n" + EXPORTED_AGAIN + ".")
    return 0


def sheet_line(kit):
    k = str(HERE / "kit.py")
    if this_computer.WINDOWS:
        return f"python {kitmod._pc_arg(Path(k).as_posix())} sheet {kitmod._pc_arg(kit.name)}"
    return f'python3 "{k}" sheet "{kit.name}"'


NO_PHOTOS_HERE = ("This post has no photos (a single post is one video and nothing else), so there is no contact "
                  "sheet: do NOT run kit.py sheet. Place Footage videos only (\"v\"), never \"ns\".")


POST_PHOTOS_HERE = ("This is one single post of the Single posts kit: place ONLY its own photos, by these numbers "
                    "(the page's own; do NOT run kit.py sheet on this kit, and never place another post's photos). "
                    "Number and file, in its Photos folder:")


def no_photos(kit):
    try:
        if arrange.sheet_rows(Path(kit)):
            return False
        if pointing(kit):
            return not cant_tell(kit) and kit_points.count(Path(kit))[0] == 0
        d = kitmod.photos_dir(Path(kit))
        return not d.is_dir() or not kitmod.photo_files(d)
    except (OSError, ValueError, SystemExit):
        return False


def cmd_photos(kit, reel=None):
    eng = _engine()
    rec = load(kit, reel)
    words = eng._words(rec)
    if not words:
        raise Stop(NO_SCRIPT_SHOW)
    say(eng.PHOTO_RULES)
    if rec.get("visual_note"):
        say(f"\nTheir note about the visuals (follow it exactly): \"{rec['visual_note']}\"")
    if rec.get("voiceover"):
        say("\nThis is a VOICEOVER: cover every sentence, the first one too, full screen (spot \"full\"), so they are heard "
            "and never seen: the shoot's clips first, the idea's photos between them.")
    if rec.get("idea_photos"):
        say("\nThis talking reel is from their idea \"" + str(rec.get("idea_title") or "") + "\": lay these photos over what they say, "
            "where each fits (others from the shoot only if the words plainly call for them): "
            + ",".join(str(n) for n in rec["idea_photos"] if type(n) is int))
    if rec.get("auto_placed") and placed_by(rec, eng.shots(rec)) == "assistant":
        say("\nThe page placed photos by matching words; they are the Assistant's own and unchanged, so your place replaces them (no --replace needed).")
    keep = eng.kept(rec)
    say(f"\n{kit.name}: the kept words, by sentence. Each word is number:word.\n")
    for k, (s0, e0) in enumerate(eng._sents(rec, words)):
        line = " ".join(f"{i}:{words[i]['w']}" for i in range(s0, e0 + 1) if keep[i])
        if line:
            say(f"[{k}] {line}")
    scope = post_scope(kit, reel)
    if scope is not None:
        mine = sorted(scope["photos"])
        if mine:
            names = {x["n"]: Path(x["file"]).name for x in arrange.sheet_rows(Path(kit))}
            say("\n" + POST_PHOTOS_HERE)
            for n in mine:
                say(f"  {n}  {names.get(n, '?')}")
        else:
            say("\n" + NO_PHOTOS_HERE)
    elif no_photos(kit):
        say("\n" + NO_PHOTOS_HERE)
    else:
        if pointing(kit):
            g = kit_points.check(kit, vnames=[], strict=False)
            say("\nTheir photos are used where they are: this post kit has no Photos folder, so look at the sheet, never for a folder."
                + ("" if g["ok"] else f" Right now: {g['words']} (Placing photos still works; making the reel needs them.)"))
        else:
            say(f"\nTheir photos: {kitmod.photos_dir(kit)}")
        say("See them on the reel maker's contact sheet (the numbers match the page):")
        say("  " + sheet_line(kit))
    vids = footage_list(kit)
    if scope is not None:
        vids = [v for v in vids if v["name"] in scope["videos"]]
    say("\n" + VIDEO_RULES)
    if vids:
        say("\nTheir Footage videos (key, seconds, name):")
        for v in vids:
            say(f"  {v['key']}  {v['length']:.1f}  {v['name']}" + ("  (can't be read)" if v["refused"] else "")
                + ("  (can't be reached right now; it can still be placed)" if v.get("away") else ""))
    elif pointing(kit):
        say("\n" + (cant_tell(kit) or "This post kit has no videos besides the talking one, so there is none to place."))
    else:
        say("\nTheir Footage folder has no videos, so there is none to place.")
    if eng.shots(rec):
        say("\n" + PHOTOS_PLACED)
    if video_state(kit, rec) == "changed":
        say("\n" + EXPORTED_AGAIN + " or place.")
    return 0


LISTEN_NO = "I couldn't measure the sound of that video, so nothing was changed."
LISTEN_ALREADY = "This talking reel's pauses are already closed by the sound. Nothing to do."
LISTEN_OFF_ALREADY = "This talking reel's pauses are not closed by the sound. Nothing to do."


def cmd_listen(kit, reel=None, off=False):
    eng = _engine()
    rec = load(kit, reel)
    if not eng._words(rec):
        raise Stop(NO_SCRIPT_SHOW)
    name = rec.get("video")
    before = eng.reel_seconds(eng.pieces(rec))
    if off:
        if not eng.is_tight(rec):
            say(LISTEN_OFF_ALREADY)
            return 0

        def undo(r):
            if r.get("tight") is not True:
                return False
            r["tight"] = False
        now = change(kit, undo, reel=reel)
        after = eng.reel_seconds(eng.pieces(now))
        say(f"Done: the pauses the sound had closed play again. The reel was {before:.1f} seconds and is {after:.1f}. "
            "Their cuts, photos and videos are as they were. The page shows it in a few seconds. "
            "To close them by the sound again: listen, without --off.")
        return 0
    if eng.is_tight(rec):
        say(LISTEN_ALREADY)
        return 0
    if not isinstance(rec.get("quiet"), list):
        if job_running(kit):
            raise Stop(STILL_SCRIPT)
        stuck = "" if video_state(kit, rec) == "changed" else points_line(kit, name)
        if stuck:
            raise Stop(stuck)
        if video_state(kit, rec) != "here":
            raise Stop("their talking video is no longer in the Talking folder as it was when its script was made "
                       "(gone, or exported again): ask them to press Edit my video again on the page")
        talk = talk_by_name(kit, name)
        work = WORK / ("listen-" + os.urandom(4).hex())
        heard = held = None
        clear_stale_work()
        try:
            held = _hold_work(work, time.time() + LOOK_OLD)
            with _vm().turn(SETUP_TURN_WAIT) as ok:
                if not ok:
                    raise Stop("this computer is busy with another video just now. Try again in a minute")
                wav, how = _sound().speech_wav(talk["path"], work / "sound.wav")
                if wav is None:
                    log(f"{kit.name}: listen could not get the sound ({how})")
                    if points_line(kit, name):
                        raise Stop(points_line(kit, name))
                    raise Stop(line_for(sound_code(how)) if sound_code(how).startswith("pc_") else LISTEN_NO)
                heard = measure_quiet(wav, kit)
        finally:
            _drop_work(work, held)
        if pointing(kit):
            now = kit_points.video_by_vname(kit, name, "talking") or {}
            if heard is None or now.get("key") != rec.get("video_key") or now.get("state") == "changed":
                raise Stop(points_line(kit, name) or LISTEN_NO)
        elif heard is None or _key_of(talk["path"]) != rec.get("video_key"):
            raise Stop(LISTEN_NO)
        with kitmod._held(kit / ".kit" / "talking-words.lock", LOCK_WAIT) as got:
            if got is False:
                raise Busy(BUSY)
            wf = _words_file(kit)
            e = words_for(kit, name, wf)
            if not e or e.get("key") != rec.get("video_key"):
                raise Stop(LISTEN_NO)
            if not isinstance(e.get("quiet"), list):
                p = words_path(kit)
                try:
                    reel_page._write_bytes_whole(p.with_name(WORDS_PREV), p.read_bytes())
                except OSError:
                    pass
                e["quiet"], e["quiet_db"] = heard["quiet"], heard["db"]
                arrange.write_whole(p, wf)

    def fn(r):
        if r.get("tight") is True:
            return False
        r["tight"] = True
    now = change(kit, fn, reel=reel)
    after = eng.reel_seconds(eng.pieces(now))
    say(f"Done: the pauses are closed by the sound now. The reel was {before:.1f} seconds and is {after:.1f}. "
        "Their cuts, photos and videos are as they were. The page shows it in a few seconds.")
    return 0


def cmd_status(kit, reel=None):
    eng = _engine()
    rec = load(kit, reel)
    words = eng._words(rec)
    talks = list_talks(kit)
    open_reel = reel is None or reel == reel_info(kit)["current"]
    say(f"{kit.name}: talking reel")
    if pointing(kit):
        if talks or not cant_tell(kit):
            say(f"  Talking videos: {len(talks)}" + (", used where they are: " + ", ".join(v["name"] for v in talks) if talks else
                " (none yet: on the page, Choose video)"))
        else:
            say("  " + cant_tell(kit))
    else:
        say(f"  Talking folder: {len(talks)} video{'s' if len(talks) != 1 else ''}" + (": " + ", ".join(v["name"] for v in talks) if talks else
            " (none yet: on the page, Add my video opens the folder)"))
    if not rec.get("video"):
        say("  No video has been turned into a script yet (on the page: Edit my video).")
        return 0
    vs = video_state(kit, rec)
    fe = full_edit_state(rec)
    if fe:
        say("  The full edit: " + {"asked": "asked for on the page (Edit my video): yours to do now",
                                   "cut": "you started it (cutting)", "place": "you started it (placing)",
                                   "done": "done and showing on the page"}[fe] + ".")
    stuck = points_line(kit, rec["video"]) if vs != "changed" else ""
    say(f"  Video: {rec['video']}" + (f". {stuck}" if stuck else {"gone": " (no longer in the Talking folder)",
                                     "changed": " (exported again since its script was made: Edit my video again)"}.get(vs, "")))
    if open_reel and job_running(kit):
        say("  Being turned into a script right now.")
    if rec.get("status") == "problem":
        say(f"  Stopped: {rec.get('problem')}")
    if not words:
        say("  No script yet.")
        return 0
    pcs = eng.pieces(rec)
    cut = _lst(rec, "cut")
    cut_by = "not cut yet" if not isinstance(rec.get("claude_cut"), list) and not cut else (
        "the first cut, made by rule when the script was: yours to improve" if by_rule(rec) else
        "your cut" if rec.get("claude_cut") == cut and not _lst(rec, "edges") else "their own cuts (ask before replacing them)")
    say(f"  Script: {len(words)} words, {sum(eng.kept(rec))} kept, {len(cut)} cuts ({cut_by}).")
    say(f"  The reel: {eng.reel_seconds(pcs):.1f} seconds in {len(pcs)} pieces"
        + (", its pauses closed by the sound." if eng.is_tight(rec) else "."))
    sh = eng.shots(rec)
    say(f"  Photo stretches: {len(sh)}" + {"assistant": " (placed by you)",
                                          "changed": " (changed on the page since you placed them: ask before replacing them)"}.get(placed_by(rec, sh), "")
        + f"; who places them: {rec.get('photo_mode') or 'not chosen'}.")
    fixed = sum(1 for w in words if eng.heard(w) is not None)
    if fixed:
        say(FIXED_COUNT.format(n=fixed))
    kept_for = sorted(k for k in (rec.get("earlier") if isinstance(rec.get("earlier"), dict) else {}) if isinstance(k, str))
    if kept_for:
        say("  Edits kept for other videos: " + ", ".join(kept_for))
    return 0


MAKE_JOB = "talking-make-job.json"
MAKE_JOB_LOCK = "talking-make-job.lock"
MAKE_STATUS = "talking-make-status.json"
TEST_STORE = "ASSISTANT_TEST_TALKING_STORE"
_MAKE_ROUTE = threading.Lock()
_MAKE_WRITE = threading.Lock()


def _maker():
    return kitmod.REEL_PY.parent / "talking_make.py"


def read_make(kit):
    try:
        j = json.loads((Path(kit) / ".kit" / MAKE_JOB).read_text(encoding="utf-8"))
        return j if isinstance(j, dict) else None
    except (OSError, ValueError):
        return None


def write_make(kit, j):
    arrange.write_whole(Path(kit) / ".kit" / MAKE_JOB, j)


def make_running(kit):
    p = Path(kit) / ".kit" / MAKE_JOB_LOCK
    try:
        if p.is_file():
            with open(p, "a", encoding="utf-8") as f:
                got = this_computer.try_lock(f, shared=True)
                if got is False:
                    return True
                if got:
                    this_computer.unlock(f)
                    return False
    except OSError:
        pass
    j = read_make(kit) or {}
    if j.get("state") not in ("queued", "running"):
        return False
    return time.time() - (_fnum(j.get("t0")) or _fnum(j.get("t"))) < reel_page.MAKE_LIMIT + 60 and arrange._pid_alive(j.get("pid"))


def _made_by(kit, jid):
    try:
        st = json.loads((Path(kit) / ".kit" / MAKE_STATUS).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if isinstance(st, dict) and st.get("for") == jid and st.get("ok") and not st.get("dry") and isinstance(st.get("project"), str):
        line = st.get("line")
        return {"project": st["project"], "line": line if isinstance(line, str) and line else f"Made \"{st['project']}\" in CapCut."}
    return None


def make_for_page(kit):
    kit = Path(kit)
    j, running = None, False
    for _ in range(4):
        j = read_make(kit)
        if not j or j.get("state") not in ("queued", "running"):
            break
        running = make_running(kit)
        if read_make(kit) == j:
            break
    if not j or not isinstance(j.get("id"), str) or j.get("state") not in ("queued", "running", "done", "problem"):
        return None
    state, problem = j["state"], j.get("problem")
    words, project = [w for w in (j.get("words") or []) if isinstance(w, str)], j.get("project")
    if state in ("queued", "running"):
        began = _fnum(j.get("t0"))
        late = bool(began) and time.time() - began > reel_page.MAKE_LIMIT + reel_page.JOB_GRACE
        gone = not running and (state == "running" or j.get("pid") or time.time() - _fnum(j.get("t")) > JOB_BOOT)
        if late or gone:
            made = _made_by(kit, j["id"])
            if made:
                state, words, project = "done", [made["line"]], made["project"]
            else:
                state, problem = "problem", MAKE_WORDS["went_wrong"]
    return {"id": j["id"], "state": state, "dry": bool(j.get("dry")), "project": project if state == "done" else None,
            "words": words if state == "done" else [],
            "problem": (problem if isinstance(problem, str) and problem else MAKE_WORDS["went_wrong"]) if state == "problem" else None}


def last_made(kit):
    made = [m for m in _lst(_slim(Path(kit)), "made") if isinstance(m, dict) and isinstance(m.get("project"), str) and m["project"]]
    return made[-1]["project"] if made else None


def note_made(kit, project):
    def fn(rec):
        made = [m for m in _lst(rec, "made") if isinstance(m, dict)]
        made.append({"project": str(project), "when": time.time()})
        rec["made"] = made
    change(kit, fn, quiet=True)


def start_make(kit, dry=False):
    kit = Path(kit)
    try:
        code = make_problem(kit)
    except Unreadable:
        return 503, {"ok": False, "why": "trouble", "words": TROUBLE}
    if code:
        return (409 if code == "working" else 400), dict({"ok": False, "why": code, "words": make_words(kit, code)}, **points_press(kit, code))
    with _MAKE_ROUTE:
        j = read_make(kit) or {}
        if make_running(kit) or (j.get("state") == "queued" and not j.get("pid") and time.time() - _fnum(j.get("t")) < JOB_BOOT):
            return 409, {"ok": False, "why": "making", "words": JOB_WORDS["still_working"], "job": make_for_page(kit)}
        jid = os.urandom(6).hex()
        try:
            kitmod.hidden(kit)
            write_make(kit, {"id": jid, "state": "queued", "t": time.time(), "dry": bool(dry)})
        except OSError as e:
            log(f"{kit.name}: Make it in CapCut could not start ({e.__class__.__name__}: {e})")
            return 503, {"ok": False, "why": "trouble", "words": TROUBLE}
        try:
            fresh.LOGS.mkdir(parents=True, exist_ok=True)
            with open(LOG, "a", encoding="utf-8") as out:
                this_computer.popen_detached([sys.executable, str(HERE / "talking_rec.py"), "make-job", str(kit), "--id", jid],
                                             stdout=out, stderr=subprocess.STDOUT, **arrange._child_env())
        except OSError as e:
            log(f"{kit.name}: the talking reel's job could not be started: {e}")
            try:
                write_make(kit, {"id": jid, "state": "problem", "t": time.time(), "dry": bool(dry), "problem": MAKE_WORDS["went_wrong"]})
            except OSError:
                return 503, {"ok": False, "why": "trouble", "words": TROUBLE}
        return 200, {"ok": True, "job": make_for_page(kit)}


def _make_now(kit, jid, dry, deadline):
    status = kit / ".kit" / MAKE_STATUS
    arrange.write_whole(status, {"for": jid, "pending": True})
    cmd = [sys.executable, str(_maker()), "make", "--kit", str(kit), "--status", str(status)]
    if dry:
        cmd.append("--dry-run")
    if os.environ.get(TEST_STORE):
        cmd += ["--store", os.environ[TEST_STORE], "--ignore-open"]
    left = deadline - time.time()
    if left <= 1:
        return {"state": "problem", "problem": MAKE_WORDS["went_wrong"]}
    try:
        rc, r_out, r_err = reel_page._run_bounded(cmd, left, cwd=str(_maker().parent))
    except subprocess.TimeoutExpired:
        log(f"{kit.name}: the talking reel's maker ran past its time and was stopped")
        made = _made_by(kit, jid)
        return {"state": "done", "words": [made["line"]], "project": made["project"]} if made else \
            {"state": "problem", "problem": MAKE_WORDS["went_wrong"]}
    try:
        st = json.loads(status.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        st = {}
    if not isinstance(st, dict) or st.get("pending") or st.get("for") != jid:
        st = {}
    lines = [w.strip() for w in (r_out or "").splitlines() if w.strip()]
    if rc != 0 or not st.get("ok"):
        log(f"{kit.name}: talking_make.py stopped ({rc}): {((r_out or '') + ' / ' + (r_err or '')).strip()[-600:]}")
        if isinstance(st.get("stop"), str):
            return {"state": "problem", "problem": make_words(kit, st["stop"])}
        stop = next((w for w in lines if w.startswith("STOP")), "")
        said = reel_page._no_path(re.sub(r"^STOP:\s*", "", stop), [kit]) if stop else None
        known = {OUR_MAKE_WORDS[k][0] for k in CAPCUT_STOPS}
        if said not in known and make_problem(kit) == "points":
            return {"state": "problem", "problem": make_words(kit, "points")}
        return {"state": "problem", "problem": said if said in known else MAKE_WORDS["went_wrong"]}
    shown = [x for x in (reel_page._no_path(w, [kit]) for w in lines) if x]
    return {"state": "done", "words": shown, "project": st.get("project") if not dry else None}


def _make_watchdog(kit, jid, deadline, finished):
    if finished.wait(max(0.0, deadline + reel_page.JOB_GRACE - time.time())):
        return
    with _MAKE_WRITE:
        if finished.is_set():
            return
        j = read_make(kit) or {}
        if j.get("id") == jid and j.get("state") in ("queued", "running"):
            made = _made_by(kit, jid)
            if made:
                j.update(state="done", words=[made["line"]], project=made["project"], t=time.time())
            else:
                j.update(state="problem", problem=MAKE_WORDS["went_wrong"], t=time.time())
            try:
                write_make(kit, j)
            except OSError:
                pass
        log(f"{Path(kit).name}: the talking reel's job ran past its time and was stopped")
        for p in list(reel_page._CHILD):
            this_computer.stop_tree(p.pid)
        this_computer.stop_tree(os.getpid())
        os._exit(1)


def cmd_make_job(kit, jid):
    kit = Path(kit)
    t0 = time.time()
    arrange._own_output()
    try:
        arrange.make_folder(kit / ".kit")
        f = open(kit / ".kit" / MAKE_JOB_LOCK, "a", encoding="utf-8")
    except OSError:
        f = None
    got = None
    if f is not None:
        end = time.time() + 3.0
        while True:
            got = this_computer.try_lock(f)
            if got is not False or time.time() > end:
                break
            time.sleep(0.05)
    if got is False:
        f.close()
        return 0
    try:
        j = read_make(kit) or {}
        if j.get("id") != jid or j.get("state") != "queued":
            return 0
        deadline = t0 + reel_page.MAKE_LIMIT
        j.update(pid=os.getpid(), t0=t0, t=time.time())
        write_make(kit, j)
        finished = threading.Event()
        threading.Thread(target=_make_watchdog, args=(kit, jid, deadline, finished), daemon=True).start()
        g = reel_page._hold_make_lock(deadline)
        if g is None:
            with _MAKE_WRITE:
                finished.set()
                j.update(state="problem", problem=MAKE_WORDS["went_wrong"], t=time.time())
                write_make(kit, j)
            log(f"{kit.name}: another reel was being made for the whole of this make's time; nothing was made")
            return 1
        try:
            j.update(state="running", t=time.time())
            write_make(kit, j)
            try:
                res = _make_now(kit, jid, bool(j.get("dry")), deadline)
            except Exception as e:
                log(f"{kit.name}: the talking reel's job failed: {e.__class__.__name__}: {str(e)[:300]}")
                res = {"state": "problem", "problem": MAKE_WORDS["went_wrong"]}
            with _MAKE_WRITE:
                finished.set()
                j.update(res, t=time.time())
                write_make(kit, j)
        finally:
            if g != "none":
                this_computer.unlock(g)
                g.close()
        return 0 if j.get("state") == "done" else 1
    finally:
        if f is not None:
            if got:
                this_computer.unlock(f)
            f.close()


def read_json(path):
    try:
        return json.loads(kitmod.read_their_file(path))
    except (OSError, UnicodeDecodeError) as e:
        raise Stop(f"the file can't be read ({e.__class__.__name__})")
    except ValueError as e:
        raise Stop(f"the file isn't JSON that can be read ({e})")


def main(argv=None):
    this_computer.utf8_output()
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, with_file in (("show", False), ("cut", True), ("photos", False), ("place", True), ("status", False),
                            ("listen", False)):
        s = sub.add_parser(name)
        s.add_argument("shoot", help="the shoot's name as the page wrote it, or a few words of it")
        if with_file:
            s.add_argument("--file", required=True, help="a UTF-8 JSON file (in the scratchpad)")
            s.add_argument("--replace", action="store_true", help="only after they said yes to replacing theirs")
        s.add_argument("--reel", help="when the shoot has several talking reels: the one this is for, by its name "
                                      "(without it: the one being worked on on the page)")
        if name == "listen":
            s.add_argument("--off", action="store_true", help="the way back: the pauses the sound closed play again")
    s = sub.add_parser("editing", help="tell the page where the full edit stands (cut, place, done)")
    s.add_argument("shoot")
    s.add_argument("--step", required=True, choices=("cut", "place", "done"))
    s.add_argument("--reel")
    s = sub.add_parser("setup", help="where turning talking into words stands on this computer, and set it up")
    s.add_argument("--check", action="store_true", help="only say where it stands; set nothing up")
    s = sub.add_parser("job", help="(the Assistant's own) turn a video into words; started by Edit my video")
    s.add_argument("kit")
    s.add_argument("--id", required=True)
    s = sub.add_parser("make-job", help="(the Assistant's own) make the talking reel in CapCut; started by Make it in CapCut")
    s.add_argument("kit")
    s.add_argument("--id", required=True)
    a = ap.parse_args(argv)
    if a.cmd in ("job", "make-job"):
        if not JOB_ID.fullmatch(a.id) or not (Path(a.kit) / ".kit").is_dir():
            return 1
        return cmd_job(Path(a.kit), a.id) if a.cmd == "job" else cmd_make_job(Path(a.kit), a.id)
    fresh.announce()
    if a.cmd == "setup":
        return cmd_setup(a.check)
    kit = find(a.shoot)
    try:
        reel = which_reel(kit, a.reel)
        which = reel_line(kit, reel)
        if which:
            say(which + "\n")
        on_page = reel == reel_info(kit)["current"]
        later = "The page shows {it} when they open that reel (Your talking reels, at the top of the page)."
        if a.cmd == "show":
            return cmd_show(kit, reel)
        if a.cmd == "photos":
            return cmd_photos(kit, reel)
        if a.cmd == "status":
            return cmd_status(kit, reel)
        if a.cmd == "listen":
            return cmd_listen(kit, reel, off=a.off)
        if a.cmd == "editing":
            set_full_edit(kit, a.step, reel)
            say({"cut": "The page now shows that you're editing (cutting).", "place": "The page now shows that you're placing the photos and videos.",
                 "done": "The page now shows the edit."}[a.step])
            return 0
        if a.cmd == "cut":
            n, secs = save_cut(kit, read_json(a.file), a.replace, reel)
            if on_page:
                say(f"Saved: {n} cuts. The reel is now {secs:.1f} seconds of talking. The page shows it in a few seconds.")
            else:
                say(f"Saved: {n} cuts. The reel is now {secs:.1f} seconds of talking. " + later.format(it="it"))
            return 0
        if a.cmd == "place":
            n, m = save_place(kit, read_json(a.file), a.replace, reel)
            nv = int(getattr(save_place, "videos", 0) or 0)
            what = (f"{n} photo stretches, {m} photos" if not nv else
                    f"{n} stretches, {m} photos and {nv} video{'s' if nv != 1 else ''}")
            if on_page:
                say(f"Saved: {what}. The page shows them in a few seconds.")
            else:
                say(f"Saved: {what}. " + later.format(it="them"))
            return 0
    except Stop as e:
        say(f"STOP: {e}")
        return 2
    except (Busy, Unreadable) as e:
        say(f"STOP: {e}")
        return 2
    except OSError as e:
        log(f"{kit.name}: {a.cmd} could not finish ({e.__class__.__name__}: {e})")
        say(f"STOP: {TROUBLE}")
        return 2
    return 1


if __name__ == "__main__":
    sys.exit(main())
