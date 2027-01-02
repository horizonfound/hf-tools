#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""
import html
import json
import os
import time
from pathlib import Path

import first_time
import record_file

KINDS = ("bts", "broll", "photos")
STEPS = ("asked", "watch", "photos", "build", "done")
STALE = 60 * 60
LOVED_MAX = 20

WORDS = {
    "sim_set": "Set it up", "sim_watch": "Watch it and make it yours",
    "sim_videos": "Your videos", "sim_add_videos": "+ Add videos", "sim_no_videos": "No videos yet.",
    "sim_song": "Your song", "sim_add_song": "+ Add a song",
    "sim_who": "Who's making this reel?", "sim_a_b": "The Assistant makes it for me",
    "sim_a_bts": "It watches your videos, picks the best moments and photos, and puts them on your song. Then you change anything you like.",
    "sim_a_broll": "It watches your videos, picks the best moments, and puts them on your song. Then you change anything you like.",
    "sim_m_b": "I'll make it myself",
    "sim_m_bts": "You pick the moments from your videos, pick your photos, and put them in any order.",
    "sim_m_broll": "You pick the moments from your videos and put them in any order.",
    "sim_note": "What do you want this reel to be?", "sim_opt": "Optional, but it helps a lot.",
    "sim_blank_bts": "Leave it blank and I'll tell the story of your shoot, from getting ready to the finished photos.",
    "sim_blank_broll": "Leave it blank and I'll tell the story of your shoot, from start to finish.",
    "sim_note_bts": "For example: Tell the story of the whole shoot from start to finish. Show the behind the scenes and how much fun we had.",
    "sim_note_broll": "For example: Tell the story of the whole day from start to finish, and show how much fun we had. End on the one where we're all laughing.",
    "sim_go": "Make my reel for me", "sim_go_m": "Start picking",
    "sim_plan_b": "This one uses more of your Claude plan.",
    "sim_plan": "The Assistant has to watch {n} ({total}), so it takes a while and uses more of your plan than most things here. To use less, add only the videos you'd really want in it, or make it yourself.",
    "sim_plan_seen": "The Assistant already found moments in this shoot, so this time should be quicker and use less of your plan.",
    "sim_plan_n1": "1 video", "sim_plan_n": "{n} videos",
    "sim_need_video": "Add your videos first.", "sim_need_song": "Pick a song first, or choose No song.",
    "sim_copy_say": "Copy this and paste it into the chat. That's what starts it.",
    "sim_broll_line": "Edit my B-roll for {short}", "sim_broll_note": ", and follow my note",
    "sim_wait": "Your reel shows up here.",
    "wt_asked": "Paste it into the chat to start.", "wt_asked_s": "I'll get going as soon as you do. This page updates by itself.",
    "wt_watch": "I'm watching your videos.", "wt_photos": "I'm choosing your photos.", "wt_build": "I'm putting it on your song.",
    "wt_go": "This takes a while, so go do something else and come back. Your reel will be right here.",
    "wt_of": "Video {n} of {of}",
    "wt_1": "Watch your videos", "wt_2_bts": "Choose your photos", "wt_2_broll": "Choose the best moments", "wt_3": "Put it on your song",
    "wt_love": "Want to help while you wait?", "wt_love_s": "Tap the photos you love most, and I'll use the ones that fit.",
    "wt_demo_why": "This is where the Assistant says what it opened with and why.",
    "wt_loved": "{n} picked", "wt_stop": "Stop waiting", "wt_ready": "Your reel is ready. Press play to watch it.",
    "sim_why": "How I put it together",
    "tl_none": "Click a photo or video to change it. Drag it to move it, or drag its edge to make it longer or shorter.", "tl_add_p": "+ Add photos", "tl_add_v": "+ Add video",
    "ln_back": "Back on the beat", "ln_back_s": "Let the song decide how long this one is",
    "sl_say": "Slide the box to choose which part of this video plays.", "sl_whole": "The whole video is playing. Drag its edge on the timeline to make it shorter, and you can choose which part plays.",
    "sl_early": "A little earlier", "sl_late": "A little later",
    "tl_here": "New ones go here", "tl_del": "Delete", "tl_del_say": "Take this out of your reel",
    "all_ph": "Your photos", "all_ph_say": "The ones in your reel, in order. Drag to move them.",
    "all_swap": "Tap the photo you want instead.", "all_cancel": "Never mind",
    "pv_mix": "Try different timing",
    "tl_photo": "Photo",
    "sim_empty_c": "Pick your video moments", "sim_empty_c_s": "The few seconds you want from each video.",
    "sim_empty_p": "Pick your photos", "sim_empty_p_s": "They go in the order you tap them.",
    "sim_need_p": "Now add at least one photo, and your reel plays.", "sim_need_c": "Now add a video moment, and your reel plays.",
    "sim_here": "Add here", "sim_up": "Move up", "sim_down": "Move down", "sim_trim": "Trim clip", "sim_out": "Delete",
    "sim_photo": "1 photo", "sim_photos_n": "{n} photos", "sim_add_ph": "Add photos",
    "ph_swap": "Swap", "ph_long": "Longer", "ph_quick": "Quicker", "ph_crop": "Crop", "ph_out": "Delete",
    "pk_more": "+ Add more photos from my computer",
    "pk_full": "Your reel has {max} videos in it, which is the most it can hold. Take one out to add this.",
    "sim_more": "Clips from your videos", "sim_more_say": "Every clip you make is saved here. Click one to watch it, and click its name to change it. Press + Add or drag it onto your timeline.",
    "sim_none": "", "sim_add": "+ Add", "sim_added": "Added at {t}. Drag it to move it.",
    "sim_own": "All your videos", "sim_own_s": "Move your mouse across one to flip through it. Click when you see a part you like.",
    "vt_in": "{n} in your reel", "vt_cl": "1 clip", "vt_cls": "{n} clips",
    "vt_say0": "Click where you want your clip to start.", "vt_say1": "Now click where it should end. Or press Play, and press End here when it gets there.", "vt_say2": "Drag the sides to change it, or slide it over. Then add it.",
    "vt_drag": "You can also drag the big picture right onto your timeline.", "vt_play": "Play", "vt_stop": "Stop", "vt_end": "End here", "vt_add": "Add to clips", "vt_addt": "Add to timeline", "vt_over": "Clear", "vt_say3": "It's in your clips. Add it to your timeline too, or press Clear to cut another one.", "stay_add": "Add", "rt_b": "Put it back on the beat", "rt_n": "Use this after you add, move or stretch things.", "mix_n": "Same order, with a new rhythm.", "part_n": "Another part starts the song at a different spot.", "part_h": "Starts the song at a different spot.", "bk_b": "Undo", "bk_n": "Puts back the timing you had before.", "tm_n": "Try a new rhythm, or fix the beat after you change things.", "tm_row": "Timing", "rt_s": "Your clips keep their length, and your photos move so everything lands on the beat.", "rt_s_p": "Lets go of any lengths you set by hand, so everything lands on the beat.", "rt_done": "Everything is back on the beat. Your clips kept their length.", "rt_done_p": "Everything is back on the beat.", "rt_same": "Everything is already on the beat.", "stay_ctl": "Song, pace and text", "stay_ctl_b": "Song and text", "stay_ctl_s": "", "vt_close": "Close", "vt_secs": "{s} seconds",
    "vt_c0": "Click to start your clip here", "vt_c1": "Click to end your clip here", "vt_own": "Clips from this video", "vt_zin": "Zoom in", "vt_zout": "Zoom out",
    "vt_wait": "This video is still getting ready.", "vt_ok": "✓ Added", "vt_done": "✓ Added to your timeline. It's in your clips too.", "vt_done1": "✓ Added to your timeline.", "vt_kept": "✓ Added to your clips.",
    "vt_dup": "That one is already in your clips.", "vt_dupt": "That one is already in your reel.", "vt_need": "First click where it starts and where it ends.", "vt_k1": "In your reel", "vt_k2": "In your clips",
    "nm_set": "Click to name it", "nm_change": "Click to change the name", "nm_ph": "Name this clip", "fv_out": "Remove this clip", "fv_gone": "Removed from your clips.",
    "sim_own_added": "It's on your timeline. Pick another, or scroll up to see it.",
    "sim_mine_order": "My own order", "sim_mine_order_s": "Your reel plays exactly the way your timeline shows. Try any style. You can always come back to this one.",
    "sim_aside": " This style uses fewer videos, so {n} came out. Press Undo or another style to get them back.",
    "sim_undo": "Undo", "sim_redo": "Redo", "sim_undo_k": "Undo (Command Z)", "sim_redo_k": "Redo (Shift Command Z)", "tm_say": "Timings you've tried", "tl_tall": "Drag to make the timeline taller or shorter", "sim_words": "Add words", "sim_wrong": "Is something off?",
    "sim_text_undo": "Undo text", "sim_text_redo": "Redo text",
    "sim_sum_c": "{n} clip", "sim_sum_cs": "{n} clips",
    "pv_style": "Order", "ord_first": "One clip opens the reel, then your photos.", "ord_backforth": "Your clips spread out between your photos.", "ord_bookends": "A clip at the start and the end, with your photos in the middle.", "ord_reveal": "You taking the photo, then the photo.", "ord_mine": "Just the way you arranged your timeline.", "style_first_b": "Video first", "style_first_s": "One video moment opens the reel, then your photos.",
    "style_reveal_b": "The reveal", "style_reveal_s": "You taking the photo, then the photo itself. Needs moments matched to a photo.",
    "style_backforth_b": "Back and forth", "style_backforth_s": "Your clips spread out between your photos.",
    "style_bookends_b": "Video at both ends", "style_bookends_s": "Video opens and closes the reel, with your photos in the middle.",
    "vids_ready": "",
    "lede_bts": "Your videos and your finished photos, cut on your song.",
    "lede_broll": "Your videos cut on your song, with no photos.",
    "pv_marks_tail": ". Those stay that way at any pace.",
    "sim_a_photos": "It picks your strongest photos, puts them in order, and cuts them on your song. Then you change anything you like.",
    "sim_m_photos": "You pick your photos and put them in any order.",
    "sim_blank_photos": "Leave it blank and I'll pick from the whole shoot.",
    "sim_note_photos": "For example: Only the ones on the basketball court, and end on the big hug.",
    "sim_go_photos": "Pick my photos for me",
    "sim_empty_p1": "Pick your photos",
    "lede_photos": "Your finished photos, cut on your song.",
    "tl_none_p": "Click a photo to change it. Drag it to move it, or drag its edge to make it longer or shorter.",
    "stay_photos": "All your photos", "stay_photos_s": "Drag one onto the timeline, or tap it to add it.",
    "stay_clips": "Your clips", "stay_clips_s": "Drag one onto the timeline, or press + Add.",
    "stay_videos": "All your videos", "stay_videos_s": "Click a video to cut a new clip from it.",
    "pace_beat": "Quick. They change right on the beat.", "pace_mixed": "Some stay up longer, some go by quick.", "pace_calm": "Slower, so each one stays up longer.", "pace_build": "Starts slow, then speeds up.",
    "font_looks": "Simple", "tx_label": "Text", "tx_click": "Click your text here or on the timeline to change it.",
    "fb_a": "Tell me what to change", "fb_a_s": "I'll remember it for next time.", "fb_m": "Is the timing off?", "fb_m_s": "",
    "make": "Make it in CapCut",
}


def _file(kit):
    return Path(kit) / ".kit" / "reel-editing.json"


def _all(kit):
    try:
        return record_file.read(_file(kit), missing={}, wait=0.3)[0]
    except OSError:
        return {}


def _change(kit, reel, fn):
    f, got = _file(kit), {}

    def change(d):
        got["out"] = fn(dict(d.get(reel)) if isinstance(d.get(reel), dict) else {})
        if got["out"] is None:
            return record_file.SAME
        d[reel] = got["out"]
        return d
    for last in (False, True):
        try:
            record_file.update(f, change, lock=f.with_name("reel-editing.lock"))
            break
        except record_file.Busy:
            raise
        except record_file.Unreadable:
            if last or record_file.set_aside(f) is None:
                raise
    return got["out"]


def _when(one):
    t = one.get("t")
    return float(t) if type(t) in (int, float) and t == t else 0.0


def _current(kit, words):
    import reel_page
    import reels
    if words:
        return reel_page._reel_or_stop(kit, words)
    return reels.current(reel_page.load(kit), reel_page.REEL_FIRST)


def editing(kit, reel):
    one = _all(kit).get(reel)
    if not isinstance(one, dict):
        return None
    going = one.get("step") in STEPS[:-1] and time.time() - _when(one) < STALE
    return {"step": one.get("step") if going else "done" if one.get("step") == "done" else None, "n": one.get("n"), "of": one.get("of"),
            "loved": one.get("loved") or [], "why": one.get("why") or "", "id": one.get("id")}


def going(kit, reel):
    e = editing(kit, reel)
    return bool(e and e["step"] in STEPS[:-1])


def progress(kit, reel, n, of):
    reel = reel or _current(kit, None)
    if going(kit, reel):
        _change(kit, reel, lambda o: dict(o, step="watch", n=n, of=of, t=time.time()))


def finished(kit, reel, why=None):
    had = _all(kit).get(reel)
    if not isinstance(had, dict) and not why:
        return []
    text = " ".join(str(why).split())[:600] if why else None
    try:
        _change(kit, reel, lambda o: dict(o, step="done", t=time.time(), **({"why": text} if text else {})))
    except OSError:
        print("  (The page's waiting screen could not be told it is finished. If it still shows, they press Stop waiting.)")
    return [n for n in (had or {}).get("loved") or [] if isinstance(n, int)]


def cmd_editing(kit, a):
    reel = _current(kit, a.reel)
    if reel is None:
        return 1
    if a.step == "done":
        finished(kit, reel)
    elif a.step != "watch" and (_all(kit).get(reel) or {}).get("stopped"):
        print("They pressed Stop waiting, so the page shows no waiting screen now. Go on with the edit.")
        return 0
    else:
        try:
            _change(kit, reel, lambda o: dict(o if o.get("step") in STEPS[:-1] else {"loved": [], "id": str(int(time.time()))}, step=a.step, t=time.time()))
        except OSError:
            print("The page's waiting screen could not be told just now. Nothing else is wrong: go on with the edit.")
            return 0
    loved = (editing(kit, reel) or {}).get("loved") or []
    print(f"The page now shows: {a.step}." + (f" They tapped photos they love: {', '.join(map(str, loved))}." if loved else ""))
    return 0


def from_page(body):
    import arrange
    import reel_page
    import reels
    kit = arrange.kit_by_name(body.get("kit"))
    if kit is None:
        return reel_page._bad(reel_page.CANT_FIND, 404)
    if set(body) - {"kit", "reel", "do", "loved"} or body.get("do") not in ("ask", "love", "stop"):
        return reel_page._bad()
    rec = reel_page.load(kit)
    reel = body.get("reel") or reels.current(rec, reel_page.REEL_FIRST)
    if reel not in [v["id"] for v in reels.listed(rec, reel_page.REEL_FIRST)]:
        return reel_page._bad()
    if body["do"] == "ask":
        if not going(kit, reel):
            _change(kit, reel, lambda o: {"step": "asked", "t": time.time(), "loved": [], "id": str(int(time.time()))})
    elif body["do"] == "stop":
        _change(kit, reel, lambda o: dict(o, step=None, stopped=True))
    else:
        nums = body.get("loved")
        on_sheet = {x["n"] for x in arrange.sheet_rows(kit)}
        if not isinstance(nums, list) or len(nums) > LOVED_MAX or any(type(n) is not int or n not in on_sheet for n in nums):
            return reel_page._bad()
        if going(kit, reel):
            _change(kit, reel, lambda o: dict(o, loved=list(dict.fromkeys(nums))))
    return 200, {"ok": True, "editing": editing(kit, reel)}


CSS = r"""
#simOld{display:none!important}
.sn{display:inline-grid;place-items:center;width:28px;height:28px;border-radius:50%;background:var(--ink);color:#fff;font:700 13px/1 var(--sans);margin-right:.6rem;vertical-align:2px}
.siml{font:600 15px/1.35 var(--sans);margin:1.3rem 0 .5rem}.siml small{font:400 13.5px/1.35 var(--sans);color:var(--ink-2)}
#simSet h2+.siml{margin-top:.8rem}
.simrow{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:.8rem;align-items:center}
.simrow .btn.main{background:var(--paper);color:var(--ink);border:1.5px solid var(--line);box-shadow:none;margin:0}
.simrow .btn.main:hover{border-color:var(--coral-2)}
.simrow .vlist{margin:0}.simnone{border:1.5px dashed var(--line);border-radius:14px;padding:.95rem 1rem;color:var(--ink-2);font-size:14.5px}
.simrow .songpick{margin:0;flex-wrap:wrap}.simrow .songpick select{max-width:100%}
.simwho{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:.8rem}
.simwho .opt{display:block;margin:0;height:100%;width:100%;max-width:none;padding:1rem 1.1rem}.simwho .opt b{font-size:16px}
#simNote{background:#FDF1EA;border:1.5px solid #F0C3AE;border-radius:16px;padding:1rem 1.1rem 1.1rem;margin-top:1rem}#simNote[hidden]{display:none}#simNote .siml{margin:0;font-size:16.5px}#simNote .siml em{font-style:normal;color:#C24E22}#simNote .simblank{margin:.2rem 0 .7rem;font-size:14px;line-height:1.45;color:var(--ink)}
#simNote textarea{display:block;width:100%;box-sizing:border-box;font:400 15px/1.45 var(--sans);color:var(--ink);background:var(--paper);border:1.5px solid var(--line);border-radius:13px;padding:.75rem .9rem;resize:vertical}#simNote textarea:focus{outline:none;border-color:var(--coral-2)}
#simNote textarea[hidden],#simNote #directOkRow,#simNote #photoAskOkRow{display:none!important}
.simplan{display:flex;gap:.7rem;background:#FFF7E8;border:1px solid #F1E0BC;border-radius:13px;padding:.8rem 1rem;margin-top:1rem;font-size:14px;line-height:1.45;color:var(--ink)}
.simplan b{display:block;margin-bottom:1px}
#simGo{margin-top:1.1rem;font-size:16px;padding:.95rem 1.6rem}
#simNeed{display:inline-block;margin-left:.8rem;color:var(--coral-2);font-size:14px}
#simCard{margin-top:1rem;background:var(--ink);color:#fff;border-radius:16px;padding:1rem 1.1rem}
#simCard p{margin:0 0 .6rem;color:#fff}#simCard .line{display:flex;gap:.8rem;align-items:center;justify-content:space-between;background:#fff;color:var(--ink);margin:0;border:0;border-radius:12px;padding:.6rem .6rem .6rem 1rem;font:500 15.5px/1.35 var(--sans)}#simCard .line .btn{flex:none}
#simWait{color:var(--ink-2);margin:.2rem 0 0}
#simBusy{text-align:center;padding:1.2rem .5rem .6rem}
#simBusy h3{font:600 24px/1.2 var(--sans);letter-spacing:-.01em;margin:.9rem 0 .3rem}#simBusy .go{color:var(--ink-2);font-size:15.5px;margin:0 auto;max-width:34em}
.wtfan{position:relative;height:172px;width:260px;margin:0 auto}
.wtfan img{position:absolute;left:50%;top:0;width:112px;height:160px;margin-left:-56px;object-fit:cover;border-radius:12px;box-shadow:0 8px 22px rgba(31,36,48,.2);transition:transform .9s cubic-bezier(.3,.7,.2,1),opacity .9s;background:var(--sand-l)}
.wtsteps{display:flex;gap:.6rem;justify-content:center;flex-wrap:wrap;margin:1.2rem 0 0;padding:0;list-style:none}
.wtsteps li{display:flex;align-items:center;gap:.45rem;border:1.5px solid var(--line);border-radius:999px;padding:.5rem .95rem;font:500 14px/1.2 var(--sans);color:var(--ink-2)}
.wtsteps li.on{border-color:var(--coral-2);background:var(--coral-l);color:var(--ink);font-weight:600}.wtsteps li.ok{color:#2F7D4F;border-color:#BFDCC9}.wtsteps li.ok::before{content:"✓";font-weight:700}
.wtbar{height:6px;border-radius:3px;background:var(--line);max-width:340px;margin:1rem auto 0;overflow:hidden}.wtbar i{display:block;height:100%;width:0;background:var(--coral-2);border-radius:3px;transition:width .8s}
.wtlove{border-top:1px solid var(--line);margin-top:1.6rem;padding-top:1.1rem;text-align:left}
.wtlove .g{display:grid;grid-template-columns:repeat(auto-fill,minmax(78px,1fr));gap:8px;max-height:312px;overflow:auto;margin-top:.7rem}
.wtlove .g button{position:relative;border:0;padding:0;background:var(--sand-l);border-radius:9px;overflow:hidden;cursor:pointer;aspect-ratio:3/4}.wtlove .g img{width:100%;height:100%;object-fit:cover;display:block;transition:transform .25s}
.wtlove .g button:hover img{transform:scale(1.05)}
.wtlove .g button::after{content:"♡";position:absolute;right:6px;top:3px;font-size:20px;line-height:1;color:#fff;text-shadow:0 1px 4px rgba(0,0,0,.6)}.wtlove .g button.on::after{content:"♥";color:#F07F5A}.wtlove .g button.on{box-shadow:0 0 0 3px var(--coral-2)}
.wtstop{border:0;background:none;color:var(--ink-2);text-decoration:underline;text-underline-offset:3px;font:400 13.5px/1 var(--sans);cursor:pointer;margin-top:1.2rem}
#simReady{background:#EAF5EE;color:#215C39;border-radius:13px;padding:.8rem 1rem;font-weight:600;font-size:15px;margin:.2rem 0 1rem}
#watch .wgrid{grid-template-columns:auto minmax(0,1fr)}@media (max-width:720px){#watch .wgrid{grid-template-columns:1fr}}
#pvMake,#pvUndo,#pvRedo,#pvMixSay{display:none!important}
.simsay{font-size:13.5px;line-height:1.4;color:var(--ink-2);margin:.35rem 0 .3rem}
#simWhy{background:#FBF9F5;border-radius:13px;padding:.85rem 1rem;margin:0 0 1.1rem;font-size:14.5px;line-height:1.5}#simWhy b{display:block;margin-bottom:2px}
.txdock.siminline{position:sticky;top:0;z-index:30;display:block;box-shadow:none;background:#F3F1EB;border-radius:18px;padding:14px 16px 12px;margin-top:1.3rem}
.txdock.siminline .in{max-width:none}.txdock.siminline .track{margin-top:10px;border-radius:14px}
.txdock.siminline .inner{padding-top:2px}.txdock.siminline .lane{margin:0}.txdock.siminline #txRows{min-height:0}.txdock.siminline #txRows:not(:has(.tb)){display:none}
.txdock.siminline .lane.pcs{height:112px;margin:4px 0 8px}
.txdock.siminline .pc{height:104px;top:4px;padding:0;border-radius:9px;background-color:#ddd;background-size:auto 100%;background-repeat:repeat-x;box-shadow:none;touch-action:none;cursor:grab;transition:opacity .15s}
.txdock.siminline .pc img{display:none}.txdock.siminline .pc.ph{background-size:cover;background-position:center 30%;background-repeat:no-repeat}
.txdock.siminline .pc span{display:none}
.txdock.siminline .pc.cl span{display:block;position:absolute;left:0;right:0;bottom:0;background:linear-gradient(transparent,rgba(20,22,28,.78));color:#fff;font:600 11.5px/1.25 var(--sans);padding:16px 8px 6px 8px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.txdock.siminline .pc.cl{outline:2.5px solid #E58A66;outline-offset:-2.5px}
.txdock.siminline .pc .bdg{position:absolute;left:4px;top:4px;background:rgba(31,36,48,.82);color:#fff;font:600 9.5px/1 var(--sans);font-style:normal;border-radius:4px;padding:3px 4px;pointer-events:none}
.txdock.siminline .pc.cl .bdg{background:#D9603A}
.txdock.siminline .pc.pick{outline:3.5px solid #1F2430;outline-offset:-1px;z-index:3}
.txdock.siminline .pc.lift{opacity:.3}
.txdock.siminline .lane.pcs{height:134px}.txdock.siminline .lane.pcs .pc,.txdock.siminline .plusend{top:24px!important}.txdock.siminline .ruler{cursor:pointer}
.txdock.siminline .addln{position:absolute;top:18px;height:114px;width:4px;margin-left:-4px;border-radius:2px;background:#2F8F5B;z-index:6;pointer-events:none}
.txdock.siminline .addtag{position:absolute;top:0;height:20px;border:0;border-radius:10px;background:#2F8F5B;color:#fff;font:600 11px/20px var(--sans);padding:0 9px;cursor:pointer;z-index:6;white-space:nowrap}
#simSlip{margin-top:10px}#simSlip p{display:flex;align-items:center;gap:6px;margin:0 0 6px;font-size:13.5px;color:var(--ink-2)}#simSlip p button{width:28px;height:28px;border-radius:50%;border:1px solid rgba(31,36,48,.14);background:#fff;font:600 16px/1 var(--sans);color:var(--ink);cursor:pointer;padding:0 0 2px}#simSlip p button:first-of-type{margin-left:auto}
#simSlip .film{position:relative;height:62px;border-radius:10px;overflow:hidden;background:#ddd;cursor:pointer;touch-action:none;user-select:none}#simSlip .pics{display:flex;height:100%}#simSlip .pics img{flex:1 1 0;min-width:0;height:100%;object-fit:cover;pointer-events:none}
#simSlip .film i{position:absolute;top:0;bottom:0;background:rgba(243,241,235,.72);pointer-events:none}#simSlip .dl{left:0}#simSlip .dr{right:0}#simSlip .box{position:absolute;top:0;bottom:0;border:3px solid #D9603A;border-radius:9px;cursor:grab;box-sizing:border-box}#simSlip .box:active{cursor:grabbing}
.txdock.siminline .xout{position:absolute;right:13px;top:3px;width:24px;height:24px;border:0;border-radius:50%;background:#1F2430;color:#fff;font:600 16px/22px var(--sans);text-align:center;cursor:pointer;padding:0;z-index:4;box-shadow:0 0 0 1.5px #fff}.txdock.siminline .xout:hover{background:#C8431B}
.txdock.siminline .pc.pick .bdg{display:none}
.txdock.siminline .plusend{position:absolute;top:4px;height:104px;width:58px;border:2px dashed #CFC6B8;border-radius:9px;background:#FBF9F5;color:#8a8478;font:400 26px/1 var(--sans);cursor:pointer}.txdock.siminline .plusend:hover{border-color:#D9603A;color:#D9603A;background:var(--coral-l)}
.txdock.siminline .dropat{position:absolute;top:18px;height:116px;width:5px;margin-left:-3px;border-radius:3px;background:#D9603A;z-index:9;pointer-events:none;box-shadow:0 0 0 3px rgba(217,96,58,.25)}
#simBar{display:flex;gap:.45rem;align-items:center;min-height:40px;margin-top:8px;font-size:14px;color:var(--ink-2);flex-wrap:wrap}#simBar b{color:var(--ink);font-weight:600;margin-right:.3rem}
#simBar button{border:1px solid rgba(31,36,48,.14);border-radius:999px;background:#fff;color:var(--ink);font:600 13px/1 var(--sans);padding:.5rem .8rem;cursor:pointer}#simBar button:hover{border-color:#D9603A}#simBar button.on{background:var(--ink);color:#fff}#simBar button.del{color:#B23A14;border-color:#E9B9A5}#simBar .sp{margin-left:auto}
.simghost{position:fixed;z-index:200;width:62px;height:88px;border-radius:9px;background-size:cover;background-position:center;box-shadow:0 10px 26px rgba(0,0,0,.4);pointer-events:none;transform:rotate(-3deg)}
body.simdrag,body.simdrag *{cursor:grabbing!important;user-select:none!important}
.simempty{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:.8rem}.simempty button{text-align:left;border:1.5px dashed #D8B9A8;border-radius:15px;background:#FFFBF8;padding:1.1rem;cursor:pointer;font:400 14px/1.4 var(--sans);color:var(--ink-2)}
.simempty button b{display:block;font:600 16px/1.3 var(--sans);color:var(--ink);margin-bottom:2px}.simempty button:hover{border-color:var(--coral-2)}.simempty button.ok{border-style:solid;border-color:#BFDCC9;background:#F4FAF6}
.simhint{color:var(--coral-2);font-size:14.5px;font-weight:600;margin:.8rem 0 0}
.simfound{display:grid;grid-template-columns:repeat(auto-fill,minmax(118px,1fr));gap:.8rem;margin-top:.6rem}
.simfound>div{position:relative;touch-action:none;font-size:12.5px;line-height:1.35;color:var(--ink-2);cursor:pointer}
.simfound .pi{position:relative;display:block}.simfound img,.simfound video{width:100%;aspect-ratio:3/4;object-fit:cover;border-radius:11px;display:block;background:#222;margin-bottom:.35rem}
.simfound button{position:absolute;right:7px;top:7px;z-index:2;border:0;border-radius:999px;background:#fff;color:var(--ink);font:700 12.5px/1 var(--sans);padding:.42rem .65rem;cursor:pointer;box-shadow:0 1px 5px rgba(0,0,0,.25)}
.simfound button:hover{background:var(--coral-l)}.simfound .fx{right:auto;left:7px;background:rgba(20,22,28,.72);color:#fff;font-size:15px;padding:.2rem .5rem .28rem}.simfound .fx:hover{background:#C8431B}
.nm{border-bottom:1.5px dotted #B9AFA0;cursor:text}.nm:hover{border-color:var(--coral-2);color:var(--ink)}.nmin{width:100%;box-sizing:border-box;font:500 13px/1.3 var(--sans);border:1.5px solid var(--coral-2);border-radius:7px;padding:4px 6px;background:#fff;color:var(--ink)}#simBar .nmin{width:240px}
.simtoast button{margin-left:.8rem;border:0;background:none;color:#F7B59C;font:700 14.5px/1 var(--sans);text-decoration:underline;cursor:pointer}
#simOff details{border:0;box-shadow:none;background:none;margin:0 0 1rem;padding:0}#simOff details>summary{pointer-events:none;list-style:none}#simOff details>summary::-webkit-details-marker{display:none}#simOff details>summary::before,#simOff details>summary::after{display:none}
#simSay{color:#2F7D4F;font-weight:600;font-size:13.5px;min-height:1.2em;margin:.4rem 0 0}
.simd{border-top:1px solid var(--line);margin-top:1.1rem;padding-top:.2rem}
.simd>summary{cursor:pointer;font:600 15px/1.3 var(--sans);padding:.75rem 0;list-style:none}.simd>summary::-webkit-details-marker{display:none}
.simd>summary::before{content:"";display:inline-block;width:7px;height:7px;border:solid var(--coral-2);border-width:0 2px 2px 0;transform:rotate(-45deg);margin:0 .7rem 2px .1rem;transition:transform .15s}.simd[open]>summary::before{transform:rotate(45deg)}
#simEd .clist,#simEd .cl-head{display:none}
.simd>summary small{font:400 13.5px/1.35 var(--sans);color:var(--ink-2);margin-left:.35rem}
#simPh .reelstick{position:static;margin:0;padding:.3rem 3px .5rem;max-height:52vh;box-shadow:none;border:0}#simPh .tip{margin:.2rem 0 .8rem}#simPh .addph{margin:.7rem 0 .4rem}#simPh #all{max-height:430px;overflow:auto;padding:3px}#simPh.swap #all .pick.in{pointer-events:none}#simPh .tile .crop{z-index:2}
#simSwap{display:flex;gap:.8rem;align-items:center;background:var(--coral-l);border-radius:12px;padding:.6rem .9rem;font-weight:600;font-size:14.5px;margin-bottom:.7rem}#simSwap[hidden]{display:none}#simSwap button{border:0;background:none;text-decoration:underline;font:500 13.5px/1 var(--sans);cursor:pointer;color:var(--ink)}
#simMore .simfound{margin-top:.2rem}
.simd{scroll-margin-top:330px}@media (max-height:760px){.simd{scroll-margin-top:200px}}.txdock.siminline.stuck{box-shadow:0 0 0 1px rgba(31,36,48,.07),rgba(31,36,48,.3) 0 14px 24px -16px}
.txdock.siminline.stuck::before{content:"";position:absolute;left:-6px;right:-6px;top:-13px;height:13px;background:var(--paper);z-index:-1}
@media (max-height:760px){.txdock.siminline.stuck{padding:8px 16px 6px;box-shadow:rgba(31,36,48,.28) 0 12px 22px -14px}
.txdock.siminline.stuck #simSlip,.txdock.siminline.stuck #simBar:not(:has(b)),.txdock.siminline.stuck #txRows{display:none}.txdock.siminline.stuck #simBar{margin-top:4px;min-height:34px}
.txdock.siminline.stuck .track{margin-top:6px}.txdock.siminline.stuck .lane.pcs{height:92px;margin-bottom:4px}.txdock.siminline.stuck .pc,.txdock.siminline.stuck .plusend{height:66px}
.txdock.siminline.stuck .addln,.txdock.siminline.stuck .dropat{height:74px}}
.simtoast{position:fixed;left:50%;bottom:92px;transform:translateX(-50%);z-index:220;background:var(--ink);color:#fff;font:600 14.5px/1.35 var(--sans);border-radius:12px;padding:.75rem 1.1rem;max-width:min(90vw,30rem);box-shadow:0 8px 26px rgba(0,0,0,.3)}.simtoast[hidden]{display:none}
.vtiles{display:grid;grid-template-columns:repeat(auto-fill,minmax(112px,1fr));gap:.7rem;margin-top:.5rem}
.vt{position:relative;display:flex;flex-direction:column;justify-content:flex-start;align-self:start;border:0;background:none;padding:0;text-align:left;cursor:pointer;font:400 12.5px/1.35 var(--sans);color:var(--ink-2);min-width:0}
.vt .pic{position:relative;display:block;width:100%;aspect-ratio:3/4;border-radius:11px;overflow:hidden;background:#222;margin-bottom:.3rem}.vt .pic img{width:100%;height:100%;object-fit:cover;display:block}
.vt .len,.vt .inn{position:absolute;bottom:6px;border-radius:6px;padding:3px 6px;font:600 11px/1 var(--sans);color:#fff;background:rgba(20,22,28,.72)}.vt .len{right:6px}.vt .inn{left:6px;top:6px;bottom:auto;background:#118C46}
.vtl{position:absolute;top:0;bottom:0;width:2px;margin-left:-1px;background:#fff;box-shadow:0 0 3px rgba(0,0,0,.55);pointer-events:none;opacity:0}.vt:hover .vtl,.vtopen .show:hover .vtl,.vtopen .film:hover .vtl{opacity:1}.vt.on .pic{box-shadow:0 0 0 3px var(--coral-2)}.vt:focus-visible .pic{outline:3px solid var(--coral-2);outline-offset:2px}
.vtopen{grid-column:1/-1;display:grid;grid-template-columns:240px minmax(0,1fr);gap:1.1rem;background:#F3F1EB;border-radius:16px;padding:1rem;}
.vtopen .show{position:relative;height:330px;border-radius:12px;overflow:hidden;background:#222;cursor:grab;touch-action:none}.vtopen .show video,.vtopen .show img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;pointer-events:none}
.vtopen p{margin:0 0 .7rem;font-size:14px;line-height:1.4;color:var(--ink-2)}.vtopen .film{position:relative;height:84px;background:#ddd;border-radius:10px;cursor:pointer;touch-action:none;user-select:none;margin:0}
.vtopen .pics{display:flex;height:100%;border-radius:10px;overflow:hidden}.vtopen .pics img{flex:1 1 0;min-width:0;height:100%;object-fit:cover;pointer-events:none}
.vtopen .fw{overflow-x:auto;overflow-y:hidden;padding:4px 14px 6px}.vtopen .film .was{position:absolute;top:0;bottom:0;background:rgba(255,206,43,.3);border-bottom:11px solid #FFC61A;box-shadow:inset 0 0 0 1.5px #FFC61A;pointer-events:none}.vtopen .film .was.in{background:rgba(22,199,96,.3);border-color:#12C45B;box-shadow:inset 0 0 0 1.5px #12C45B}
.vtopen .key{display:flex;gap:1rem;font-size:12.5px;color:var(--ink-2);margin:.35rem 0 0 14px;align-items:center;min-height:26px}.vtopen .key i{display:inline-block;width:12px;height:12px;border-radius:3px;background:#FFC61A;margin-right:5px;vertical-align:-1px}.vtopen .key i.in{background:#12C45B}.vtopen .key .zz{margin-left:auto;display:flex;gap:5px}.vtopen .key button{width:26px;height:26px;border-radius:50%;border:1px solid rgba(31,36,48,.14);background:#fff;font:600 15px/1 var(--sans);cursor:pointer;color:var(--ink);padding:0}.vtopen .key button:disabled{opacity:.35}
.vtopen .box.live{border:0;background:rgba(217,96,58,.45);border-left:4px solid #D9603A;pointer-events:none;border-radius:2px}
.vtown{grid-column:1/-1}.vtown .siml{margin:0 0 .5rem}.vtown .simfound{margin:0}
.simfound .tag{position:absolute;left:7px;top:7px;z-index:2;background:#118C46;color:#fff;border-radius:6px;padding:4px 7px;font:600 11px/1 var(--sans)}.simfound .ln{position:absolute;right:6px;bottom:calc(.35rem + 6px);background:rgba(20,22,28,.72);color:#fff;border-radius:6px;padding:3px 6px;font:600 11px/1 var(--sans);pointer-events:none}
.simfound .fresh .pi img{box-shadow:0 0 0 4px #FFC61A}.vt .cls{position:absolute;left:6px;bottom:6px;background:#FFC61A;color:#1F2430;border-radius:6px;padding:3px 6px;font:600 11px/1 var(--sans)}
.vtopen .box{position:absolute;top:-2px;bottom:-2px;border:3px solid #D9603A;border-left:0;border-right:0;opacity:.75;z-index:1;cursor:grab;box-sizing:border-box}.vtopen .gr{position:absolute;top:-3px;bottom:-3px;width:14px;background:#D9603A;cursor:ew-resize;touch-action:none}.vtopen .gr.l{left:-14px;border-radius:8px 0 0 8px}.vtopen .gr.r{right:-14px;border-radius:0 8px 8px 0}
.vtopen .box.on{opacity:1;z-index:2;box-shadow:0 0 0 1px rgba(255,255,255,.8)}.vtopen .box .no,.vtopen .box .rm{position:absolute;top:-25px;height:20px;border:0;border-radius:10px;font:600 11px/20px var(--sans);padding:0 7px;color:#fff;background:#D9603A}.vtopen .box .no{left:-14px;pointer-events:none}.vtopen .box .rm{left:12px;background:#1F2430;cursor:pointer}.vtopen .show .hintp{position:absolute;left:8px;right:8px;bottom:8px;background:rgba(20,22,28,.72);color:#fff;border-radius:8px;padding:6px 8px;font:600 12px/1.3 var(--sans);text-align:center;pointer-events:none}
.vtopen .gr::after{content:"";position:absolute;left:6px;top:35%;bottom:35%;width:2px;background:#fff;border-radius:1px}
.vtopen .line{display:flex;gap:.6rem;align-items:center;flex-wrap:wrap;margin-top:1rem}.vtopen .line b{font:600 14px/1 var(--sans);color:var(--ink)}.vtopen .line .btn{margin:0}.vtopen .vtx{margin-left:auto;border:0;background:none;text-decoration:underline;font:500 13.5px/1 var(--sans);color:var(--ink-2);cursor:pointer}
@media (max-width:640px){.vtopen{grid-template-columns:1fr}.vtopen .show{height:260px;width:190px}}
.txdock.simoff,.make.simoff{display:none!important}.txdock .lab{display:none}.txdock .pc span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.make .in .btn{white-space:nowrap}.make .simbtns{display:flex;gap:.6rem;align-items:center}
#ftClips,#ftClipsM{max-width:none;margin:6px 0 20px;box-shadow:none}#ftClips .fts,#ftClipsM .fts{grid-template-columns:repeat(2,minmax(0,1fr))}#ftClips + .fthow,#ftClipsM + .fthow{margin:0 0 14px}
@media (max-width:760px){#ftClips .fts,#ftClipsM .fts{grid-template-columns:1fr}}
@media (prefers-reduced-motion:reduce){.wtfan img,.wtbar i{transition:none}}
"""


def on(kind, vault, pc):
    if os.environ.get("STUDIO_SEVEN_STEPS_FOR_TESTS"):
        return False
    return kind in KINDS and not vault and not pc


def _how(kind):
    photos, broll = kind == "photos", kind == "broll"
    things = "photos" if photos else "video moments" if broll else "photos and video moments"
    one = "photo" if photos else "video" if broll else "photo or video"
    tabs = "All your photos" if photos else "Your clips or All your videos" if broll else "All your photos, Your clips or All your videos"
    pace = ["Pick the pace.", "On every beat is quick, Calm gives each " + one + " more time, and Build starts slow and speeds up. A little of everything mixes quick and slow. They all change on the beat of your song."]
    if broll:
        pace = ["Save it.", "When you love it, press Save my video and it's ready to post. Press Make it in CapCut if you want to add more there."]
    text = (["Add text.", "Type your words beside your video. They stay up the whole reel. Drag them on the video to move them."] if broll else
            ["Add text.", "Press + Add text and type right on your video. Click your words any time to change them, drag them to move them, and press Delete to take them off. Drag their ends on the timeline to keep them up longer."])
    longer = ("Click a video on the timeline and press Trim clip to change how long it plays." if broll else
              "Click a photo on the timeline and press Longer or Quicker. It stays on the beat." + ("" if photos else " For a video, press Trim clip.") + " Changed a lot? Press Put it back on the beat and every cut lands on the beat again.")
    again = "Tell me in the chat what you'd change about the " + ("clips" if broll else "photos") + " or the timing, and I'll fix it. I remember what you like, so my picks get closer to your style every time."
    a = first_time.block("You chose \u201cThe Assistant makes it for me.\u201d It chooses your " + things + " and puts them on your song. Then you can change anything you want.", [
        ["Watch it.", "Press play. Your timeline stays at the bottom the whole time, so you can always see your reel."],
        ["Not happy with it?", again],
        ["Change it yourself.", "Drag a " + one + " on the timeline to move it, or click it to " + ("take it out." if broll else "swap it, crop it or take it out.") + " To add one, drag it onto the timeline from " + tabs + "."],
        *([["Change how long one plays.", longer], text, pace] if broll else [pace, ["Keep one up longer.", longer], text])], "", ident="ftClips", page="clips")
    m = first_time.block(["You chose \u201cI'll make it myself.\u201d You choose every " + one + " and the order they go in. The Assistant doesn't pick anything for this one.",
                          "Changed your mind? Scroll up to step 1 and press \u201cThe Assistant makes it for me.\u201d"], [
        ["Choose your " + things + ".", ("Tap the ones you want in All your photos, or drag them down onto the timeline." if photos else
                                         "Click a video in All your videos to cut the part you want" + (", then add it to your timeline." if broll else ". Add photos from All your photos."))],
        ["Put them in order.", "Drag them around on the timeline. Press the \u00d7 to take one out, and Undo if you change your mind."],
        *([["Change how long one plays.", longer], text] if broll else [pace, ["Keep one up longer.", longer], text]),
        ["Watch it.", "Press play any time. Your timeline stays at the bottom, so you can keep changing things while you watch. If the timing feels off, tell me in the chat and I'll fix it."], *([pace] if broll else [])], "", ident="ftClipsM", page="clips")
    return a + m


def section(w, kind):
    e = html.escape
    photos = kind == "photos"
    broll = kind == "broll"
    what = "photo" if photos else "video" if broll else "photo or video"
    how = _how(kind)
    return (
        "<section class='step' id='simSet'><h2><span class='sn'>1</span>" + e(w["sim_set"]) + "</h2>"
        + ("" if photos else "<div class='siml'>" + e(w["sim_videos"]) + "</div><div class='simrow'><div id='simVids'><div class='simnone' id='simNoVid'>" + e(w["sim_no_videos"]) + "</div></div><div id='simVidAdd'></div></div><div id='simVidSay'></div>") +
        "<div class='siml'>" + e(w["sim_song"]) + "</div><div class='simrow'><div id='simSong'></div><div id='simSongAdd'></div></div><div id='simSongMore'></div>"
        "<div class='siml'>" + e(w["sim_who"]) + "</div><div class='simwho'>"
        "<button class='opt' type='button' id='simA'><b>" + e(w["sim_a_b"]) + "</b><span>" + e(w["sim_a_" + kind]) + "</span></button>"
        "<button class='opt' type='button' id='simM'><b>" + e(w["sim_m_b"]) + "</b><span>" + e(w["sim_m_" + kind]) + "</span></button></div>"
        "<div id='simNote'><div class='siml'>" + e(w["sim_note"]) + " <em>" + e(w["sim_opt"]) + "</em></div><p class='simblank'>" + e(w["sim_blank_" + kind]) + "</p></div>"
        "<div class='simplan' id='simPlan' hidden><div><b id='simPlanB'></b><span id='simPlanS'></span></div></div>"
        "<button class='btn main' type='button' id='simGo'>" + e(w["sim_go_photos" if photos else "sim_go"]) + "</button><span id='simNeed' role='status'></span>"
        "<div id='simCard' hidden><p>" + e(w["sim_copy_say"]) + "</p></div></section>"
        "<template id='simHow'>" + how + "</template>")


def wrap(steps, w, kind):
    return section(w, kind) + "<div id='simOld'></div>" + steps


LAYOUT_JS = r"""
(function(){
  var $ = function(id){ return document.getElementById(id); }, W = JSON.parse($('reelData').textContent).words, KIND = JSON.parse($('reelData').textContent).kind, B = KIND === 'broll', P = KIND === 'photos';
  var old = $('simOld'), mv = function(id, to){ var e = $(id); if (e && to) to.appendChild(e); return e; }, el = function(t, c, x){ var e = document.createElement(t); if (c) e.className = c; if (x) e.textContent = x; return e; };
  if (!P) { mv('vlist', $('simVids')); mv('addFootage', $('simVidAdd')).textContent = W.sim_add_videos; mv('footWaiting', $('simVidSay')); }
  mv('songPick', $('simSong')); mv('addMusic', $('simSongAdd')).textContent = W.sim_add_song;
  ['waiting', 'renRow', 'trimBox'].forEach(function(id){ mv(id, $('simSongMore')); });
  var card = $('simCard'), nb = $('simNote');
  if (B) { mv('askIn', nb); $('askIn').placeholder = W.sim_note_broll; card.appendChild($('pasteWords').parentNode); }
  else if (P) { ['photoAskIn', 'photoAskOkRow', 'photoAskSaved'].forEach(function(id){ mv(id, nb); }); $('photoAskIn').placeholder = W.sim_note_photos; card.appendChild($('photoPaste').parentNode); }
  else { ['directIn', 'directOkRow', 'directSaved'].forEach(function(id){ mv(id, nb); }); $('directIn').placeholder = W.sim_note_bts; card.appendChild($('directPaste').parentNode); }
  $(B ? 'askIn' : P ? 'photoAskIn' : 'directIn').rows = 3;
  var w = $('watch'), h = w.querySelector('h2'); h.innerHTML = '<span class="sn">2</span>'; h.appendChild(document.createTextNode(W.sim_watch));
  var oh = document.querySelector('.oshint b'); if (oh) oh.textContent = W.make;
  ['pvSayBroll', 'pvSayReel'].forEach(function(id){ if ($(id)) old.appendChild($(id)); });
  var wait = el('p', 'say', W.sim_wait); wait.id = 'simWait'; h.after(wait);
  var busy = el('div'); busy.id = 'simBusy'; busy.hidden = true; wait.after(busy);
  var ready = el('div', '', W.wt_ready); ready.id = 'simReady'; ready.hidden = true; busy.after(ready);
  var how = $('simHow').content.cloneNode(true), body = el('div'); body.id = 'simBody'; ready.after(how); w.appendChild(body); body.appendChild(w.querySelector('.wgrid'));
  if ($('pvPace')) { var ps = el('p', 'simsay'); ps.id = 'simPaceSay'; $('pvPace').after(ps); }
  if ($('pvStyle')) { var ss = el('p', 'simsay'); ss.id = 'simStyleSay'; $('pvStyle').after(ss); }
  var lines = el('div'); lines.id = 'simLines'; body.appendChild(lines);
  var why = el('div'); why.id = 'simWhy'; why.hidden = true; body.insertBefore(why, body.firstChild);
  function drawer(id, title){ var d = el('details', 'simd'); d.id = id; d.appendChild(el('summary', '', title)); body.appendChild(d); return d; }
  var said = el('p'); said.id = 'simSay'; said.setAttribute('role', 'status'); body.appendChild(said);
  if (!B) { var ph = drawer('simPh', W.all_ph); ph.open = true; ph.firstChild.appendChild(el('small', '', W.all_ph_say)); var tip = $('step1').querySelector('.tip'); if (tip) ph.appendChild(tip); ['reelSel', 'reelStick'].forEach(function(id){ mv(id, ph); }); var aph = $('addPhotos').parentNode; ph.appendChild(aph); var sw = el('div'); sw.id = 'simSwap'; sw.hidden = true; ph.appendChild(sw); mv('allBox', ph); $('allBox').open = true; }
  var more = drawer('simMore', W.sim_more); more.open = true; more.firstChild.appendChild(el('small', '', W.sim_more_say)); var fnd = el('div', 'simfound'); fnd.id = 'simFound'; more.appendChild(fnd);
  var ed = drawer('simEd', W.sim_own); ed.open = true; ed.firstChild.appendChild(el('small', '', W.sim_own_s)); var vt = el('div', 'vtiles'); vt.id = 'simTiles'; ed.appendChild(vt); old.appendChild($('ed')); mv('undoNote', ed); if (P) { old.appendChild(more); old.appendChild(ed); }
  if (!B && $('timingBox')) { var f = drawer('simOff', W.sim_wrong); mv('timingBox', f); mv('likesBox', f); f.addEventListener('toggle', function(){ ['timingBox', 'likesBox'].forEach(function(id){ if ($(id)) $(id).open = true; }); }); }
  mv('pvSaved', body);
  ['step0', 'step1', 'step3', 'stepDirect', 'stepStyle', 'step4'].forEach(function(id){ var s = $(id); if (s) old.appendChild(s); });
  old.after(w);
})();
"""

PAGE_JS = r"""
(function(){
  'use strict';
  var R = window.Reel, W = R.words, $ = R.$, esc = R.esc, fill = R.fill, B = R.kind === 'broll', P = R.kind === 'photos', C = R.clipsNow;
  function cho(){ return P ? [] : C.chosen(); } function cput(a, b){ if (!P) C.put(a, b); } function crest(x){ if (!P) C.restore(x); }
  if (!$('simSet') || !C) return;
  var SMOOTH = matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth';
  R.txMin = 36;
  var DP = null, FULL = null, KEEP = null, SWAP = null, atEnd = false, moved = false, HINT = null;
  var who = null, back = [], cur = 0, LAY = null, last = [], own = false, pend = null, ED = null, wasGoing = null, key = function(){ return 'simwho:' + R.kit + ':' + R.kind; };
  var still = function(id){ return '/reel-moment-still?' + R.q + '&id=' + encodeURIComponent(id); };
  var small = function(n){ return R.pv.photoSrc(n).replace('size=l', 'size=s'); };
  function mk(tag, cls, txt){ var e = document.createElement(tag); if (cls) e.className = cls; if (txt != null) e.textContent = txt; return e; }
  function open(id){ var d = $(id); if (!d) return; if (R.stay) { R.stay(id); return; } if ('open' in d) d.open = true; if (dock && dock.style.display !== 'none' && $('simBody').contains(d)) d.style.scrollMarginTop = (dock.offsetHeight + 40) + 'px'; d.scrollIntoView({behavior: SMOOTH, block: 'start'}); }
  function clock(t){ t = Math.max(0, Math.floor(t + 0.05)); return Math.floor(t / 60) + ':' + ('0' + t % 60).slice(-2); }
  function name(m){ return !m ? W.a_moment : /^Your pick at /.test(m.label || '') ? W.not_named : (m.label || W.a_moment); }
  function moment(id){ return C.all().filter(function(x){ return x.id === id; })[0]; }
  R.clipLook = function(id){ return {src: still(id), name: name(moment(id))}; };

  function setWho(x, keep){
    who = x; $('simA').classList.toggle('on', x === 'a'); $('simM').classList.toggle('on', x === 'm');
    $('simNote').hidden = x !== 'a'; $('simGo').textContent = x === 'a' ? P ? W.sim_go_photos : W.sim_go : W.sim_go_m; if (x !== 'a') $('simCard').hidden = true;
    $('simNeed').textContent = '';
    if (keep) { try { sessionStorage.setItem(key(), x); } catch (e) {} }
    planNote(); seen();
  }
  function mmss(t){ var m = Math.floor(t / 60), s = Math.round(t % 60); return m ? m + ' minute' + (m === 1 ? '' : 's') + (m < 5 && s ? ' ' + s + ' seconds' : '') : s + ' seconds'; }
  function planNote(){
    var vs = C.videos(), tot = vs.reduce(function(a, v){ return a + (v.length || 0); }, 0), looked = C.all().some(function(m){ return m.by !== 'you'; });
    $('simPlan').hidden = P || who !== 'a' || !vs.length; $('simPlanB').textContent = looked ? '' : W.sim_plan_b;
    $('simPlanS').textContent = looked ? W.sim_plan_seen : fill(W.sim_plan, {n: vs.length === 1 ? W.sim_plan_n1 : fill(W.sim_plan_n, {n: vs.length}), total: mmss(tot)});
  }
  $('simA').onclick = function(){ setWho('a', true); }; $('simM').onclick = function(){ var sv = ((R.state() || {}).saved || {}).sel; setWho('m', true); if (!LAY && !back.length && !photos().length && (!sv || !Object.keys(sv).length) && cho().length) { cput(B ? R.style() : 'backforth', []); all(); } };
  $('simGo').onclick = function(){
    $('simNeed').textContent = '';
    if (!P && !C.videos().length) { $('simNeed').textContent = W.sim_need_video; return; }
    if (R.song() === null && !(P && who === 'a')) { $('simNeed').textContent = W.sim_need_song; return; }
    if (who === 'm') { seen(); $('watch').scrollIntoView({behavior: SMOOTH}); return; }
    $('simCard').hidden = false; $('simCard').scrollIntoView({behavior: SMOOTH, block: 'nearest'});
  };
  function say(o){ if (SHOW) { if (o.do === 'stop') { location.hash = ''; location.reload(); } return Promise.resolve(); } return R.post('/reel-editing', R.withReel(Object.assign({kit: R.kit}, o))).then(function(r){ if (r.j && r.j.ok) takeEditing(r.j.editing); }).catch(function(){}); }
  if (!P) $(B ? 'copyLine' : 'copyDirect').addEventListener('click', function(){ R.flush().then(function(){ say({do: 'ask'}); }); });

  var loved = [], fanAt = 0, fanT = null;
  function waiting(){ return !!ED && !!ED.step && ED.step !== 'done'; }
  function takeEditing(e){
    var was = wasGoing; ED = e || null; wasGoing = waiting();
    if (waiting()) busy(); else { $('simBusy').hidden = true; clearInterval(fanT); fanT = null; }
    if (was && ED && ED.step === 'done') { $('simReady').hidden = false; $('simCard').hidden = true; $('watch').scrollIntoView({behavior: SMOOTH}); }
    $('simWhy').hidden = waiting() || !(ED && ED.why); if (ED && ED.why) { $('simWhy').textContent = ''; $('simWhy').appendChild(mk('b', '', W.sim_why)); $('simWhy').appendChild(document.createTextNode(ED.why)); }
    seen();
  }
  function fanSrcs(){ var ps = ((R.state() || {}).photos || []).filter(function(p){ return p.have !== false; }).map(function(p){ return small(p.n); });
    var vs = []; C.videos().forEach(function(v){ (v.strip || []).forEach(function(s, i){ if (i % 3 === 1) vs.push(R.clips.stripUrl(v.key, s.n)); }); });
    return ED && (ED.step === 'photos' || ED.step === 'build') && ps.length ? ps : vs.length ? vs : ps; }
  function fan(){ var f = $('wtFan'); if (!f) return; var src = fanSrcs(); if (!src.length) return;
    var pos = ['translateX(-74px) rotate(-9deg) scale(.86)', 'none', 'translateX(74px) rotate(9deg) scale(.86)', 'translateX(150px) rotate(16deg) scale(.7)'];
    if (!f.children.length) for (var i = 0; i < 4; i++) { var im = mk('img'); im.alt = ''; im.src = src[(fanAt + i) % src.length]; f.appendChild(im); }
    else { var gone = f.firstChild; f.appendChild(gone); fanAt++; gone.src = src[(fanAt + 3) % src.length]; }
    [].forEach.call(f.children, function(im, i){ im.style.transform = pos[i]; im.style.opacity = i === 3 ? 0 : 1; im.style.zIndex = [1, 3, 2, 0][i]; }); }
  function busy(){
    var b = $('simBusy'), s = ED.step, at = {asked: -1, watch: 0, photos: 1, build: 2}[s];
    if (b.dataset.id !== String(ED.id)) {
      b.dataset.id = String(ED.id); loved = (ED.loved || []).slice(); $('simReady').hidden = true;
      b.innerHTML = '<div class="wtfan" id="wtFan" aria-hidden="true"></div><h3 id="wtH" role="status"></h3><p class="go" id="wtGo"></p><div class="wtbar" id="wtBar"><i></i></div><ol class="wtsteps">' +
        [W.wt_1, B ? W.wt_2_broll : W.wt_2_bts, W.wt_3].map(function(t){ return '<li>' + esc(t) + '</li>'; }).join('') + '</ol>' +
        (B ? '' : '<div class="wtlove"><div class="siml" style="margin-top:0">' + esc(W.wt_love) + ' <small>' + esc(W.wt_love_s) + ' <b id="wtN"></b></small></div><div class="g" id="wtG"></div></div>') + '<button class="wtstop" id="wtStop" type="button">' + esc(W.wt_stop) + '</button>';
      $('wtStop').onclick = function(){ say({do: 'stop'}); };
      if (!B) { var g = $('wtG'); ((R.state() || {}).photos || []).forEach(function(p){ var t = mk('button', loved.indexOf(p.n) >= 0 ? 'on' : ''); t.type = 'button'; t.setAttribute('aria-pressed', loved.indexOf(p.n) >= 0); var im = mk('img'); im.loading = 'lazy'; im.alt = ''; im.src = small(p.n); t.appendChild(im);
        t.onclick = function(){ var i = loved.indexOf(p.n); if (i >= 0) loved.splice(i, 1); else if (loved.length < 20) loved.push(p.n); t.classList.toggle('on', loved.indexOf(p.n) >= 0); t.setAttribute('aria-pressed', loved.indexOf(p.n) >= 0); count(); clearTimeout(busy.t); busy.t = setTimeout(function(){ say({do: 'love', loved: loved}); }, 500); }; g.appendChild(t); }); }
    }
    function count(){ if ($('wtN')) $('wtN').textContent = loved.length ? fill(W.wt_loved, {n: loved.length}) : ''; } count();
    if (s !== 'asked') $('simCard').hidden = true;
    b.hidden = false; $('wtH').textContent = s === 'photos' && B ? W.wt_build : W['wt_' + s]; $('wtGo').textContent = s === 'asked' ? W.wt_asked_s : W.wt_go + (s === 'watch' && ED.of ? ' ' + fill(W.wt_of, {n: ED.n, of: ED.of}) + '.' : '');
    $('wtBar').style.visibility = s === 'asked' ? 'hidden' : ''; $('wtBar').firstChild.style.width = (s === 'asked' ? 0 : s === 'watch' ? 4 + 51 * (ED.of ? ED.n / ED.of : 0) : s === 'photos' ? 68 : 88) + '%';
    [].forEach.call(b.querySelectorAll('.wtsteps li'), function(li, i){ li.className = i < at ? 'ok' : i === at ? 'on' : ''; });
    fanAt = fanAt || 0; if (!fanT) { fan(); fanT = setInterval(function(){ if (!document.hidden) fan(); }, 2400); }
  }

  var SHOW = location.hash === '#waiting';
  function demo(){
    var n = Math.max(1, C.videos().length), t = Date.now(), steps = [['asked', 6000]], i, at = 0, loved0 = [];
    for (i = 1; i <= n; i++) steps.push(['watch', Math.max(350, 14000 / n), i]); steps.push(['photos', 7000], ['build', 6000], ['done', 0]);
    if (n <= 1 && !C.videos().length) { setTimeout(demo, 800); return; }
    (function next(){ var s = steps[at++]; if (!s) return; takeEditing({id: 'show' + t, step: s[0], n: s[2], of: n, loved: loved0, why: ED && ED.why || W.wt_demo_why}); if (at === 1) $('watch').scrollIntoView(); setTimeout(next, s[1]); })();
  }

  function photos(){ return B ? [] : R.order(); }
  function valid(l){ if (!Array.isArray(l)) return false; var a = cho().map(function(x){ return 'c:' + x; }).concat(photos().map(function(p){ return 'p:' + p.n; })), n = {}; l.forEach(function(x){ n[x] = (n[x] || 0) + 1; });
    return Object.keys(n).length === a.length && a.every(function(x){ return n[x] === 1 || n[x] === 2 && x[0] === 'c' && !B; }); }
  function clipsIn(s){ return s.filter(function(x, i){ return x[0] === 'c' && s.indexOf(x) === i; }).map(function(x){ return x.slice(2); }); }
  function fromPlan(){ var p = DP || R.pv.plan(), two = R.style() === 'bookends'; if (!p) return null; var s = []; p.pieces.forEach(function(x, i){ var k = x.kind === 'photo' ? 'p:' + x.n : 'c:' + x.id; if (s.indexOf(k) < 0 || two && k[0] === 'c' && i === p.pieces.length - 1) s.push(k); }); return s; }
  function between(n, p){ if (!n) return []; var w = [], i, all_ = 0, far = 0, done = 0, g = []; for (i = 0; i < n; i++) w.push(i === n - 1 ? 15 : i % 2 ? 13 : 8); w.forEach(function(x){ all_ += x; }); w.forEach(function(x){ far += x; var to = Math.floor((2 * p * far + all_) / (2 * all_)); g.push(to - done); done = to; }); while (p >= n && g.indexOf(0) >= 0) { g[g.indexOf(0)]++; g[g.indexOf(Math.max.apply(null, g))]--; } return g; }
  function seq(){
    if (LAY && valid(LAY)) return LAY.slice();
    if (HINT && valid(HINT)) return HINT.slice();
    var s = fromPlan(); if (s && valid(s)) return s;
    var cs = cho().map(function(x){ return 'c:' + x; }), ps = photos().map(function(p){ return 'p:' + p.n; }), out = [];
    if (B || !cs.length) return cs.concat(ps);
    if (R.style() === 'backforth') { var many = between(cs.length, ps.length); cs.forEach(function(c, i){ out.push(c); out = out.concat(ps.splice(0, many[i])); }); return out.concat(ps); }
    return R.style() === 'bookends' ? [cs[0]].concat(ps, cs.length > 1 ? cs.slice(1) : cs) : cs.concat(ps);
  }
  var HIST = [], REDO = [], lastAt = 0, going_ = false, task_ = false;
  function undoUi(){ if ($('simUndo')) $('simUndo').disabled = !HIST.length; if ($('simRedo')) $('simRedo').disabled = !REDO.length; }
  R.step = function(k){ if (going_) return; var n = performance.now(); if (HIST.length && (task_ || n - lastAt < 30)) HIST[HIST.length - 1].push(k); else HIST.push([k]); lastAt = n; task_ = true; setTimeout(function(){ task_ = false; }, 0);
    REDO = []; if (HIST.length > 80) HIST.shift(); undoUi(); };
  R.lastStep = function(){ var g = HIST[HIST.length - 1]; return g ? g.join() : ''; };
  R.unstep = function(k){ var g = HIST[HIST.length - 1]; if (!g || k && (going_ || g[g.length - 1] !== k)) return; g.pop(); if (!g.length) HIST.pop(); undoUi(); };
  function run_(from, to, how){ going_ = true; try { while (from.length) { var g = from.pop(), did_ = []; g.slice().reverse().forEach(function(k){ if (how[k]()) did_.push(k); }); if (did_.length) { to.push(did_); break; } } } finally { going_ = false; lastAt = 0; task_ = false; } undoUi(); }
  function forget(){ back = []; fwd = []; if (R.pvForget) R.pvForget(); var n = R.txPast ? R.txPast() : 0, h = []; HIST.forEach(function(g){ g.forEach(function(k){ if (k === 'tx') h.push(['tx']); }); }); HIST = n ? h.slice(-n) : []; REDO = []; lastAt = 0; undoUi(); }
  function goBack(){ run_(HIST, REDO, {sim: unwind, tx: function(){ return R.txBack && R.txBack(); }, pv: function(){ return R.pvBack && R.pvBack(); }}); }
  function goFwd(){ run_(REDO, HIST, {sim: rewind, tx: function(){ return R.txFwd && R.txFwd(); }, pv: function(){ return R.pvFwd && R.pvFwd(); }}); }
  document.addEventListener('keydown', function(e){ var k = (e.key || '').toLowerCase(), a = document.activeElement || {}; if (!(e.metaKey || e.ctrlKey) || e.altKey || k !== 'z' && k !== 'y' || k === 'y' && e.metaKey) return; if ((/INPUT|TEXTAREA/.test(a.tagName || '') && a.type !== 'range') || a.isContentEditable) return; e.preventDefault(); if (k === 'y' || e.shiftKey) goFwd(); else goBack(); });
  var fwd = []; function did(fn, re){ back.push({u: fn, r: re}); fwd = []; if (back.length > 60) back.shift(); undoUi(); if (R.step) R.step('sim'); }
  function unwind(){ var x = back.pop(); if (!x) return false; var r = x.r || cap(); x.u(); fwd.push({u: x.u, r: r}); return true; }
  function rewind(){ var x = fwd.pop(); if (!x) return false; x.r(); back.push(x); return true; }
  function cap(){ var c = C.snap(), o = photos(), l = LAY ? LAY.slice() : null, fu = FULL, ke = KEEP, ln = R.lens.all(), sq = seq(); return (function(){ HINT = sq; own = true; FULL = fu; KEEP = ke; crest(c); if (!B) R.putOrder(o); LAY = l; own = false; R.lens.put(ln); known(); R.save(); all(); early(); }); }
  function remember(){ did(cap()); }
  function put(s){
    own = true; HINT = null; FULL = null; R.lens.only(s); R.pv.stop(); $('simReady').hidden = true;
    var marks = {}; photos().forEach(function(p){ marks[p.n] = p.h || ''; });
    cput(R.style(), clipsIn(s));
    if (!B) { R.putOrder(s.filter(function(x){ return x[0] === 'p'; }).map(function(x){ var n = +x.slice(2); return {n: n, h: marks[n] || ''}; })); LAY = s.slice(); KEEP = {st: R.style(), s: s.slice()}; }
    own = false; known(); R.save(); all(); early();
  }
  function edit(fn){ var s = seq(), t = s.slice(); fn(t); if (JSON.stringify(s) === JSON.stringify(t)) return; remember(); put(t); }
  function insert(keys, at){ edit(function(s){ keys = keys.filter(function(k){ return s.indexOf(k) < 0; }); s.splice.apply(s, [at == null ? s.length : at, 0].concat(keys)); }); }
  function keyAt(i){ var p = DP || R.pv.plan(), x = p && p.pieces[i]; return !x ? null : x.kind === 'photo' ? 'p:' + x.n : 'c:' + x.id; }
  function pieceOf(k){ var p = DP || R.pv.plan(); if (!p) return -1; for (var i = 0; i < p.pieces.length; i++) if (keyAt(i) === k) return i; return -1; }
  function spot(){ var s = seq(); if (atEnd) return s.length; var i = picked ? s.indexOf(picked) : -1; if (i >= 0) return i + 1; if (!DP) return s.length; if (!moved) return Math.min(1, s.length);
    var t = R.txNow(), n = 0; DP.pieces.forEach(function(p, j){ if (t > p.start + p.dur / 2) n = j + 1; }); return n >= DP.pieces.length ? s.length : atPiece(n); }

  var dock = document.querySelector('.txdock'), picked = null, want = null;
  dock.classList.add('siminline'); $('simBody').insertBefore(dock, $('simLines'));
  var barEl = mk('div'); barEl.id = 'simBar'; $('txTrack').before(barEl); var hintEl = dock.querySelector('.hint'); if (hintEl) hintEl.style.display = 'none';
  function lines(){
    var box = $('simLines'), cs = cho().length, ps = photos().length, h = '';
    { var q = document.querySelector('.txcol > p'); if (q) q.style.display = !B && document.querySelector('#txRows .tb') ? '' : 'none'; }
    last = seq();
    if (P) { if (!ps) h = '<div class="simempty"><button type="button" data-first="photos"><b>' + esc(W.sim_empty_p1) + '</b>' + esc(W.sim_empty_p_s) + '</button></div>'; }
    else if (!cs || (!B && !ps)) h = '<div class="simempty"><button type="button" data-first="clips" class="' + (cs ? 'ok' : '') + '"><b>' + (cs ? '✓ ' : B ? '' : '1. ') + esc(W.sim_empty_c) + '</b>' + esc(W.sim_empty_c_s) + '</button>' +
      (B ? '' : '<button type="button" data-first="photos" class="' + (ps ? 'ok' : '') + '"><b>' + (ps ? '✓ ' : '2. ') + esc(W.sim_empty_p) + '</b>' + esc(W.sim_empty_p_s) + '</button>') + '</div>' + (cs && !B ? '<p class="simhint">' + esc(W.sim_need_p) + '</p>' : ps ? '<p class="simhint">' + esc(W.sim_need_c) + '</p>' : '');
    if (box.dataset.h !== h) { box.dataset.h = h; box.innerHTML = h; box.querySelectorAll('[data-first]').forEach(function(b){ b.onclick = function(){ if (b.dataset.first === 'clips' && !C.videos().length) { $('simNeed').textContent = W.sim_need_video; toast(W.sim_need_video); return; } open(b.dataset.first === 'clips' ? left().length ? 'simMore' : 'simEd' : 'allBox'); }; }); }
    tools();
  }
  R.txDrawn = function(plan){
    DP = plan; if (R.framed) plan.pieces.forEach(function(p){ if (p.kind === 'photo' && p.frame) R.framed(p.n, p.frame); });
    var lane = $('txPcs'), hs = {}; photos().forEach(function(p){ hs[p.n] = p.h; });
    lane.querySelectorAll('.pc').forEach(function(e){
      var i = +e.dataset.i, p = plan.pieces[i], wide = R.txX(i)[1] - R.txX(i)[0], k = p.kind === 'photo' ? 'p:' + p.n : 'c:' + p.id, b = null; e.dataset.k = k;
      e.style.backgroundImage = 'url("' + (p.kind === 'photo' ? small(p.n) : R.lens.of(k).s != null && frameAt(p.key, p.src + p.dur / 2) || still(p.id)) + '")'; e.classList.toggle('pick', k === picked); if (p.kind === 'photo' && p.frame) e.style.backgroundPosition = p.frame.x * 100 + '% ' + p.frame.y * 100 + '%';
      if (p.kind !== 'photo') b = mk('i', 'bdg', '▶ ' + p.dur.toFixed(1) + ' s'); else if (hs[p.n] && wide >= 50) b = mk('i', 'bdg', hs[p.n] === '+' ? W.ph_long : W.ph_quick); if (R.lens.of(k).d && p.kind === 'photo') b = mk('i', 'bdg', p.dur.toFixed(1) + ' s'); if (b) e.appendChild(b);
      e.title = p.kind === 'photo' ? W.tl_photo : name(moment(p.id));
      e.addEventListener('pointerdown', function(ev){ if (ev.button) return; lift(ev, [k], e); });
      e.addEventListener('click', function(){ choose(k); pickAt = i; });
    });
    var n = plan.pieces.length, b2 = mk('button', 'plusend', '+'); b2.type = 'button'; b2.title = W.tl_here; b2.setAttribute('aria-label', W.tl_here); b2.style.left = (n ? R.txX(n - 1)[1] + 6 : 10) + 'px';
    b2.onclick = function(e){ e.stopPropagation(); choose(null); atEnd = true; flag(); open(B ? left().length ? 'simMore' : 'simEd' : 'allBox'); }; lane.appendChild(b2);
    marks(); flag();
    $('txInner').style.width = (parseFloat($('txInner').style.width) + 66) + 'px';
  };
  function atPiece(i){ var s = seq(), k = keyAt(i), n = k ? s.indexOf(k) : -1; if (k && s[i] === k) return i; if (k && i > 0 && pieceOf(k) !== i) n = -1; return n < 0 ? (i === 0 ? 0 : s.length) : n; }
  function marks(){ $('txPcs').querySelectorAll('.pc').forEach(function(e){ var on = e.dataset.k === picked, x = e.querySelector('.xout'); e.classList.toggle('pick', on); if (x && !on) x.remove();
    if (on && !x) { x = mk('button', 'xout', '×'); x.type = 'button'; x.title = W.tl_del_say; x.setAttribute('aria-label', W.tl_del_say); x.onpointerdown = function(ev){ ev.stopPropagation(); }; x.onclick = function(ev){ ev.stopPropagation(); pickAt = +e.dataset.i; takeOut(); }; e.appendChild(x); } }); }
  function flag(){
    var lane = $('txPcs'), old = lane.querySelectorAll('.addln,.addtag'); old.forEach(function(e){ e.remove(); }); if (!DP || !DP.pieces.length || R.pv.playing()) return;
    var s = seq(), at = spot(), k = s[at], i = k ? pieceOf(k) : -1, n = DP.pieces.length, x = i >= 0 ? R.txX(i)[0] : R.txX(n - 1)[1] + 2, ln = mk('i', 'addln'), tg = mk('button', 'addtag', '+ ' + W.tl_here);
    ln.style.left = Math.max(9, x) + 'px'; tg.type = 'button'; tg.onclick = function(e){ e.stopPropagation(); open(B ? left().length ? 'simMore' : 'simEd' : 'allBox'); }; lane.appendChild(ln); lane.appendChild(tg); tg.style.left = Math.max(8, x - tg.offsetWidth / 2) + 'px'; }
  R.txSought = function(){ moved = true; atEnd = false; if (picked) choose(null); else flag(); };
  R.txHome = function(){ moved = false; atEnd = false; setTimeout(function(){ R.txSeek0(); flag(); }, 0); };
  var trimOn = null, pickAt = -1; function choose(k){ picked = k; pickAt = -1; if (k !== trimOn) trimOn = null; if (k) { atEnd = false; moved = true; } if (document.activeElement && document.activeElement !== document.body && /SELECT|INPUT/.test(document.activeElement.tagName)) document.activeElement.blur(); marks(); tools(); flag(); }
  var slEl = mk('div'), SL = {}; slEl.id = 'simSlip'; slEl.hidden = true; $('txTrack').after(slEl);
  function vid(k){ return C.videos().filter(function(v){ return v.key === k; })[0] || {}; }
  function frameAt(k, t){ var b = null; (vid(k).strip || []).forEach(function(x){ if (!b || Math.abs(x.t - t) < Math.abs(b.t - t)) b = x; }); return b ? R.clips.stripUrl(k, b.n) : ''; }
  function slip(p){
    if (SL.drag) return; var len = p && p.kind !== 'photo' ? +vid(p.key).length || 0 : 0; if (!len) { slEl.hidden = true; SL = {}; return; }
    var sg = [p.id, p.key, p.src, p.dur, (vid(p.key).strip || []).length].join(); slEl.hidden = false; if (SL.sg === sg) return;
    var same = SL.id === p.id, room = len - p.dur, span = Math.min(len, Math.max(10, p.dur * 4));
    if (!same || SL.span !== span) { SL = {w0: p.src + p.dur / 2 - span / 2}; } SL.id = p.id; SL.sg = sg; SL.p = p; SL.len = len; SL.span = span; SL.s = p.src; see();
    slEl.textContent = ''; if (room < 0.1) { slEl.appendChild(mk('p', '', W.sl_whole)); return; }
    var top = mk('p', '', W.sl_say), film = mk('div', 'film'), box = mk('div', 'box');
    [['‹', -0.1, W.sl_early], ['›', 0.1, W.sl_late]].forEach(function(z){ var b = mk('button', '', z[0]); b.type = 'button'; b.title = z[2]; b.setAttribute('aria-label', z[2]); b.onclick = function(){ slid(SL.s + z[1]); }; top.appendChild(b); });
    slEl.appendChild(top); slEl.appendChild(film); film.appendChild(mk('div', 'pics')); film.appendChild(mk('i', 'dl')); film.appendChild(mk('i', 'dr')); film.appendChild(box); SL.film = film; pics(); boxAt();
    film.onpointerdown = function(ev){
      if (ev.button) return; ev.preventDefault(); R.pv.stop(); var r = film.getBoundingClientRect(), T = function(x){ return SL.w0 + (x - r.left) / r.width * SL.span; }, t0 = T(ev.clientX), s0 = SL.s, off = t0 >= SL.s && t0 <= SL.s + p.dur ? t0 - SL.s : p.dur / 2, x = ev.clientX, x0 = x, on = off === p.dur / 2 && !(t0 >= SL.s && t0 <= SL.s + p.dur), tm = null; SL.drag = true;
      function to(){ if (!on) return; var push = x < r.left + 6 ? -1 : x > r.right - 6 ? 1 : 0; if (push) { SL.w0 = Math.max(0, Math.min(len - SL.span, SL.w0 + push * SL.span / 80)); pics(); }
        SL.s = Math.max(0, Math.min(room, T(Math.max(r.left, Math.min(r.right, x))) - off)); boxAt(); R.pv.frame(p.key, SL.s); }
      function mv(e){ if (e.buttons === 0) { end(e); return; } x = e.clientX; if (Math.abs(x - x0) > 2) on = true; to(); }
      function end(e){ if (!SL.drag) return; SL.drag = false; clearInterval(tm); removeEventListener('pointermove', mv); removeEventListener('pointerup', end); removeEventListener('pointercancel', end); if (e.type === 'pointercancel') { SL.s = s0; boxAt(); return; } if (Math.abs(SL.s - s0) >= 0.02) slid(SL.s); }
      addEventListener('pointermove', mv); addEventListener('pointerup', end); addEventListener('pointercancel', end); tm = setInterval(function(){ if (x < r.left + 6 || x > r.right - 6) to(); }, 40); to();
    };
    function slid(s){ s = Math.max(0, Math.min(room, s)); remember(); R.lens.set('c:' + p.id, {s: s}); R.lens.draw(); R.save(); choose('c:' + p.id); }
  }
  function see(){ if (SL.s < SL.w0) SL.w0 = SL.s - SL.span * 0.1; if (SL.s + SL.p.dur > SL.w0 + SL.span) SL.w0 = SL.s + SL.p.dur - SL.span * 0.9; SL.w0 = Math.max(0, Math.min(SL.len - SL.span, SL.w0)); }
  function pics(){ var n = Math.max(6, Math.round((SL.film.clientWidth || 640) / 46)), h = ''; for (var i = 0; i < n; i++) h += '<img alt="" draggable="false" src="' + esc(frameAt(SL.p.key, SL.w0 + (i + 0.5) / n * SL.span)) + '">'; var g = SL.film.querySelector('.pics'); if (g.dataset.h !== h) { g.dataset.h = h; g.innerHTML = h; } }
  function boxAt(){ var a = (SL.s - SL.w0) / SL.span * 100, w = SL.p.dur / SL.span * 100, f = SL.film, b = f.querySelector('.box'); b.style.left = a + '%'; b.style.width = w + '%'; f.querySelector('.dl').style.width = Math.max(0, a) + '%'; f.querySelector('.dr').style.left = Math.min(100, a + w) + '%'; }
  R.txWill = function(){ remember(); };
  R.frDid = function(fn, re){ did(fn, re); };
  R.txDid = function(k){ R.save(); choose(k); };
  R.resetTiming = function(){
    var s = seq(); if (!s.length || !R.pv.plan()) return; var was = JSON.stringify(R.lens.all()), secs = function(){ var p = R.pv.plan(); return p ? p.pieces.map(function(x){ return x.dur.toFixed(2); }).join() : ''; }, d0 = secs();
    remember(); s.filter(function(k, i){ return s.indexOf(k) === i; }).forEach(function(k){ var o = R.lens.of(k); if (k[0] === 'p') { if (o.d) R.lens.set(k, {d: null}); return; } var m = moment(k.slice(2)); if (m) R.lens.set(k, {b: o.d || o.b || m.end - m.start, d: null}); });
    if (JSON.stringify(R.lens.all()) === was) { back.pop(); R.unstep(); toast(W.rt_same); return; }
    choose(null); R.pv.stop(); R.save(); var n = 0, t = setInterval(function(){ var w = $('pvWords').textContent; if (++n > 60) { clearInterval(t); return; } if (n < 3 || w === W.pv_working) return; clearInterval(t); toast(secs() === d0 ? W.rt_same : P ? W.rt_done_p : W.rt_done); }, 150);
  };
  function onBeat(){ var k = picked; remember(); R.lens.set(k, {d: null}); R.save(); tools(); }
  function tools(){
    var has1 = picked && seq().indexOf(picked) >= 0, i = has1 ? pieceOf(picked) : -1, p = i >= 0 ? (DP || R.pv.plan()).pieces[i] : null; barEl.textContent = ''; if (!has1) picked = null;
    function add(t, fn, on, c){ var b = mk('button', c || (on ? 'on' : ''), t); b.type = 'button'; b.onclick = fn; barEl.appendChild(b); }
    if (!p) barEl.appendChild(mk('span', '', P ? W.tl_none_p : W.tl_none));
    else if (p.kind === 'photo') { var n = p.n, h = (photos().filter(function(x){ return x.n === n; })[0] || {}).h || ''; barEl.appendChild(mk('b', '', W.tl_photo + ' · ' + p.dur.toFixed(1) + ' s'));
      add(W.ph_swap, function(){ swapping(n); }); add(W.ph_long, function(){ hold(n, h === '+' ? '' : '+'); }, h === '+'); add(W.ph_quick, function(){ hold(n, h === '-' ? '' : '-'); }, h === '-');
      if (R.lens.of(picked).d) add(W.ln_back, onBeat); add(W.ph_crop, function(){ R.pv.stop(); R.frPoint(); }); add(W.ph_out, takeOut, false, 'del'); }
    else { var nb = mk('b'); barEl.appendChild(nb); namer(nb, p.id); barEl.appendChild(mk('span', '', p.dur.toFixed(1) + ' s')); add(W.sim_trim, function(){ trimOn = trimOn === picked ? null : picked; tools(); }, trimOn === picked); if (R.lens.of(picked).d) add(W.ln_back, onBeat); add(W.sim_out, takeOut, false, 'del'); }
    slip(trimOn && trimOn === picked ? p : null); var g = mk('span', 'sp'); barEl.appendChild(g); if (!B) add(W.tl_add_p, function(){ open('allBox'); }); if (!P) add(W.tl_add_v, function(){ open(left().length ? 'simMore' : 'simEd'); });
  }
  R.txTextOn = function(){ if (picked) choose(null); };
  function takeOut(){ var k = picked, i = pickAt; if (!k) return; picked = null; moved = true; edit(function(s){ s.splice(s[i] === k ? i : s.indexOf(k), 1); }); }
  document.addEventListener('keydown', function(e){ if ((e.key !== 'Delete' && e.key !== 'Backspace') || !picked && !(R.stay && VT) || /INPUT|TEXTAREA|SELECT/.test((document.activeElement || {}).tagName || '') && (document.activeElement || {}).type !== 'range') return; e.preventDefault(); if (R.stay && VT) { VT.clear(); return; } takeOut(); });
  function lift(ev, keys, from, quiet){
    var x0 = ev.clientX, y0 = ev.clientY, on = false, ghost = null, bar = null, at = null, tr = $('txTrack'), lane = $('txPcs'), sc = null;
    function where(x, y){ var r = tr.getBoundingClientRect(); if (y < r.top - (quiet ? 0 : 60) || y > r.bottom + (quiet ? 0 : 40) || !DP) return null; var ps = lane.querySelectorAll('.pc'), i = 0; ps.forEach(function(e){ var q = e.getBoundingClientRect(); if (x > q.left + q.width / 2) i = +e.dataset.i + 1; }); return i; }
    function move(e){
      if (!on) { if (Math.abs(e.clientX - x0) + Math.abs(e.clientY - y0) < 7) return; on = true; R.pv.stop(); document.body.classList.add('simdrag'); ghost = mk('div', 'simghost'); if (quiet) ghost.style.display = 'none'; ghost.style.backgroundImage = keys[1] ? 'url("' + keys[1] + '")' : keys[0][0] === 'p' ? 'url("' + small(+keys[0].slice(2)) + '")' : 'url("' + still(keys[0].slice(2)) + '")'; document.body.appendChild(ghost); from.classList.add('lift'); bar = mk('div', 'dropat'); lane.appendChild(bar); }
      e.preventDefault(); ghost.style.left = (e.clientX - 31) + 'px'; ghost.style.top = (e.clientY - 60) + 'px'; at = where(e.clientX, e.clientY); if (quiet) onTL = at != null; bar.style.display = at == null ? 'none' : '';
      if (at != null) { var ps = lane.querySelectorAll('.pc'), q = ps[Math.min(at, ps.length - 1)]; bar.style.left = (at < ps.length ? parseFloat(q.style.left) - 1 : parseFloat(q.style.left) + parseFloat(q.style.width) + 2) + 'px'; }
      var r = tr.getBoundingClientRect(); clearInterval(sc); sc = null; var v = e.clientX < r.left + 40 ? -12 : e.clientX > r.right - 40 ? 12 : 0; if (v && at != null) sc = setInterval(function(){ tr.scrollLeft += v; }, 16);
    }
    function up(e){
      removeEventListener('pointermove', move); removeEventListener('pointerup', up); removeEventListener('pointercancel', up); clearInterval(sc); if (quiet) setTimeout(function(){ onTL = false; }, 0);
      if (!on) return; document.body.classList.remove('simdrag'); ghost.remove(); bar.remove(); from.classList.remove('lift');
      var eat = function(c){ c.stopPropagation(); c.preventDefault(); }; addEventListener('click', eat, true); setTimeout(function(){ removeEventListener('click', eat, true); }, 0);
      if (e.type === 'pointercancel' || at == null) return; var i = atPiece(at), k = keys[0];
      if ((typeof k === 'function' || k[0] === 'c' && seq().indexOf(k) < 0) && full()) return;
      if (typeof k === 'function') { var nx = seq()[i]; k().then(function(id){ if (!id) return; var s = seq(), j = nx ? s.indexOf(nx) : -1; insert(['c:' + id], j < 0 ? s.length : j); flash('c:' + id); }); return; }
      edit(function(s){ var was = from.dataset.i != null && s[+from.dataset.i] === k ? +from.dataset.i : s.indexOf(k); if (was >= 0) { s.splice(was, 1); if (was < i) i--; } s.splice(i, 0, k); }); choose(k);
    }
    addEventListener('pointermove', move); addEventListener('pointerup', up); addEventListener('pointercancel', up);
  }
  function early(){
    var pl = R.pv.plan();
    var p = pl && DP ? DP : pl; if (!p) return; var by = {}; p.pieces.forEach(function(x){ by[x.kind === 'photo' ? 'p:' + x.n : 'c:' + x.id] = x; });
    var t = 0, sq = seq(), slots = P && sq.length === p.pieces.length ? p.pieces.map(function(x, i){ return x.dur; }) : null, ps = sq.map(function(k, i){ var x = Object.assign({}, by[k] || (k[0] === 'p' ? {kind: 'photo', n: +k.slice(2), dur: 0.9} : look(k.slice(2))), {start: t}), o = R.lens.of(k); if (slots && !Object.keys(R.lens.all()).length) x.dur = slots[i]; if (o.d) x.dur = o.d; if (o.s != null) x.src = o.s; t += x.dur; return x; });
    if (!ps.length || (P ? !photos().length : !B && (!cho().length || !photos().length))) return;
    var j = Object.assign({}, p, {pieces: ps, length: t}); R.pv.put(j); var at = tp(j); R.pv.show(at || 0);
  }
  function look(id){ var m = moment(id) || {}; return {kind: 'clip', id: id, dur: Math.min(2.5, Math.max(0.5, (m.end - m.start) || 2.5)), key: m.key, src: m.start}; }
  function flash(k){ choose(k); want = k; }
  function hold(n, h){ remember(); var l = LAY; own = true; R.putOrder(photos().map(function(p){ return p.n === n ? {n: n, h: h} : p; })); own = false; LAY = l || seq(); known(); R.save(); all(); }
  function mark(i){ cur = i; }

  function left(){ var ids = cho(); return C.all().filter(function(m){ return ids.indexOf(m.id) < 0; }); }
  var lastPh = null, PREV = null, tapAt = false, onTL = false;
  function sigPh(){ return JSON.stringify(photos().map(function(p){ return [p.n, p.h || '']; })); }
  function snapAll(){ return {c: C.snap(), o: photos(), s: seq(), l: LAY ? LAY.slice() : null, fu: FULL, ke: KEEP, ln: R.lens.all()}; }
  function known(){ if (B) return; lastPh = sigPh(); PREV = snapAll(); }
  function theirs(){
    if (B || own || lastPh === null) return;
    if (onTL && sigPh() !== lastPh) { own = true; R.putOrder(PREV.o); own = false; return; }
    if (sigPh() === lastPh) { PREV = snapAll(); return; }
    var was = PREV, s = was.s.slice(), now = photos().map(function(p){ return 'p:' + p.n; }), old = was.o.map(function(p){ return 'p:' + p.n; }), more = now.filter(function(k){ return old.indexOf(k) < 0; }), gone = old.filter(function(k){ return now.indexOf(k) < 0; });
    var sw = SWAP && more.length ? 'p:' + SWAP : null, at = spotIn(s); if (SWAP) swapping(null);
    if (sw && s.indexOf(sw) >= 0) { s[s.indexOf(sw)] = more[0]; more = [more[0]]; }
    else {
      gone.forEach(function(k){ var i = s.indexOf(k); s.splice(i, 1); if (i < at) at--; });
      if (more.length && tapAt) s.splice.apply(s, [at, 0].concat(more));
      else more.forEach(function(k){ var i = now.indexOf(k), b = now[i - 1], a = now[i + 1]; s.splice(b ? s.indexOf(b) + 1 : a && s.indexOf(a) >= 0 ? s.indexOf(a) : 0, 0, k); });
      if (!more.length && !gone.length) { var q = now.slice(); s = s.map(function(k){ return k[0] === 'p' ? q.shift() : k; }); }
      else if (more.length && !tapAt) { var order = now.filter(function(k){ return s.indexOf(k) >= 0; }); s = s.map(function(k){ return k[0] === 'p' ? order.shift() : k; }); }
    }
    did(function(){ HINT = was.s; own = true; FULL = was.fu; KEEP = was.ke; crest(was.c); R.putOrder(was.o); LAY = was.l; own = false; R.lens.put(was.ln); known(); R.save(); all(); early(); });
    if (gone.indexOf(picked) >= 0) picked = null; put(s); if (more.length) flash(more[more.length - 1]);
  }
  function spotIn(s){ if (atEnd) return s.length; var i = picked ? s.indexOf(picked) : -1; if (i >= 0) return i + 1; if (!DP) return s.length; if (!moved) return Math.min(1, s.length); var t = R.txNow(), n = 0; DP.pieces.forEach(function(p, j){ if (t > p.start + p.dur / 2) n = j + 1; }); if (n >= DP.pieces.length) return s.length; var j = s.indexOf(keyAt(n)); return j < 0 ? s.length : j; }
  var save0 = R.save; R.save = function(){ if (!own) theirs(); save0.apply(this, arguments); if (!own) known(); };
  if (!B) $('simPh').addEventListener('pointerdown', function(ev){
    var t = ev.target.closest('.tile,.pick'); tapAt = !!(t && t.classList.contains('pick') || ev.target.closest('#allSel')); if (!t || ev.button || ev.target.closest('button') || ev.pointerType === 'touch') return;
    var x0 = ev.clientX, y0 = ev.clientY; addEventListener('pointermove', function mv(e){ if (Math.abs(e.clientX - x0) + Math.abs(e.clientY - y0) > 6) { tapAt = false; removeEventListener('pointermove', mv, true); } if (!e.buttons) removeEventListener('pointermove', mv, true); }, true);
    lift(ev, ['p:' + t.dataset.n], t, true);
  }, true);
  function swapping(n){ SWAP = n; var b = $('simSwap'); $('simPh').classList.toggle('swap', !!n); b.hidden = !n; b.textContent = ''; if (!n) return; b.appendChild(mk('span', '', W.all_swap)); var c = mk('button', '', W.all_cancel); c.type = 'button'; c.onclick = function(){ swapping(null); }; b.appendChild(c); open('allBox'); }

  var foundSig = '', PLAY = null, FRESH = null;
  function clipList(k){ var a = C.all().filter(function(m){ return !k || m.key === k; }), y = a.filter(function(m){ return m.by === 'you'; }), n = a.filter(function(m){ return m.by !== 'you'; }); return k ? a.sort(function(p, q){ return p.start - q.start; }) : y.sort(function(p, q){ return (parseInt(q.id.slice(1), 10) || 0) - (parseInt(p.id.slice(1), 10) || 0); }).concat(n); }
  function sigOf(ls){ var ids = cho(); return JSON.stringify(ls.map(function(m){ return [m.id, m.label, m.start, m.end, ids.indexOf(m.id) >= 0, m.id === FRESH]; })); }
  function cards(box, ls){
    var ids = cho(); if (PLAY && box.contains(PLAY.e)) quiet(); box.textContent = '';
    ls.forEach(function(m){
      var e = mk('div', m.id === FRESH ? 'fresh' : ''), used = ids.indexOf(m.id) >= 0, pi = mk('span', 'pi simplay'), im = mk('img'); e.dataset.mid = m.id; im.alt = ''; im.src = still(m.id); im.draggable = false; pi.appendChild(im); pi.appendChild(mk('span', 'ln', sec(m.end - m.start) + ' s')); e.appendChild(pi);
      if (used) e.appendChild(mk('span', 'tag', '✓ ' + W.vt_k1));
      else { var a = mk('button', 'fa', W.sim_add), x = mk('button', 'fx', '×'); a.type = x.type = 'button'; a.title = W.vt_addt; x.title = W.fv_out; x.setAttribute('aria-label', W.fv_out); e.appendChild(a); e.appendChild(x);
        a.onclick = function(ev){ ev.stopPropagation(); addMoment(m.id); }; x.onclick = function(ev){ ev.stopPropagation(); R.clips.remove(m.id).then(function(undo){ all(); if (undo) toast(W.fv_gone, function(){ undo().then(all); }); }); }; }
      var nh = mk('span', 'nh'); e.appendChild(nh); namer(nh, m.id); box.appendChild(e);
      e.onclick = function(ev){ if (!ev.target.closest('.nh')) peek(e, m); };
      e.addEventListener('pointerdown', function(ev){ if (ev.button || used || ev.target.closest('button,.nh')) return; lift(ev, ['c:' + m.id], e); });
    });
  }
  function found(){ if (P) return; var ls = clipList(), s = sigOf(ls); if (s === foundSig || document.activeElement && document.activeElement.classList.contains('nmin')) return; foundSig = s; $('simMore').hidden = !ls.length; cards($('simFound'), ls); if (VT) VT.draw(); }
  function namer(host, id){
    var m = moment(id), none = !m || !m.label || /^Your pick at /.test(m.label), sp = mk('span', 'nm', none ? W.nm_set : m.label); sp.title = W.nm_change; sp.tabIndex = 0; sp.setAttribute('role', 'button'); host.textContent = ''; host.appendChild(sp);
    sp.onkeydown = function(e){ if (e.key === 'Enter') { e.preventDefault(); sp.onclick(e); } };
    sp.onclick = function(e){ e.stopPropagation(); var inp = mk('input', 'nmin'), over = false; inp.type = 'text'; inp.maxLength = 80; inp.placeholder = W.nm_ph; inp.value = none ? '' : m.label; host.textContent = ''; host.appendChild(inp); inp.focus(); inp.select();
      function end(keep){ if (over) return; over = true; var t = inp.value.trim(); if (!keep || !t || !none && t === m.label) { namer(host, id); return; } R.clips.name(id, t).then(function(ok){ if (!ok) toast(W.didnt_work || ''); if (document.activeElement) document.activeElement.blur(); foundSig = ''; all(); if (DP) { R.txDrawn(DP); tools(); } if (host.isConnected) namer(host, id); }); }
      inp.onkeydown = function(k){ k.stopPropagation(); if (k.key === 'Enter') end(true); if (k.key === 'Escape') end(false); }; inp.onblur = function(){ end(true); }; inp.onclick = inp.onpointerdown = function(k){ k.stopPropagation(); }; };
  }
  function full(){ if (cho().length < R.clips.most) return false; toast(fill(W.pk_full, {max: R.clips.most})); return true; }
  var toastEl = mk('div', 'simtoast'), toastT = null; toastEl.hidden = true; toastEl.setAttribute('role', 'status'); document.body.appendChild(toastEl);
  function toast(t, undo){ toastEl.textContent = t; if (undo) { var b = mk('button', '', W.sim_undo); b.type = 'button'; b.onclick = function(){ toastEl.hidden = true; undo(); }; toastEl.appendChild(b); } toastEl.hidden = false; clearTimeout(toastT); toastT = setTimeout(function(){ toastEl.hidden = true; }, undo ? 9000 : 5000); }
  function addMoment(id){ if (full()) return; insert(['c:' + id], spot()); flash('c:' + id); toast(W.vt_done1); }
  function quiet(){ if (!PLAY) return; var p = PLAY; PLAY = null; p.v.pause(); p.v.removeAttribute('src'); p.v.load(); p.v.remove(); p.e.querySelector('img').hidden = false; p.e.querySelector('.pi').classList.add('simplay'); }
  function peek(e, m){
    var mine_ = PLAY && PLAY.e === e; quiet(); R.pv.stop(); if (VT) VT.v.pause(); if (mine_) return; var pi = e.querySelector('.pi'), v = mk('video'); v.muted = true; v.playsInline = true; v.src = R.clips.videoUrl(m.key); PLAY = {e: e, v: v};
    v.onloadedmetadata = function(){ v.currentTime = m.start; v.play().catch(function(){}); }; v.ontimeupdate = function(){ if (PLAY && PLAY.v === v && v.currentTime >= m.end) quiet(); }; v.onended = function(){ if (PLAY && PLAY.v === v) quiet(); };
    pi.classList.remove('simplay'); pi.querySelector('img').hidden = true; pi.insertBefore(v, pi.firstChild);
  }
  document.addEventListener('play', function(e){ if (PLAY && e.target !== PLAY.v) quiet(); if (VT && e.target !== VT.v) VT.v.pause(); }, true);

  var tiles = $('simTiles'), VT = null, tileSig = '';
  function sec(x){ return (Math.round(x * 10) / 10).toFixed(1); }
  function drawTiles(){
    if (P) return;
    var ids = cho(), all_ = C.all(), used = {}, nm = {}, cn = {}; all_.forEach(function(m){ cn[m.key] = (cn[m.key] || 0) + 1; if (ids.indexOf(m.id) >= 0) used[m.key] = (used[m.key] || 0) + 1; if (m.by !== 'you' && m.label && !nm[m.key]) nm[m.key] = m.label; });
    var vs = C.videos(), s = JSON.stringify(vs.map(function(v){ return [v.key, (v.strip || []).length, v.preview, v.length]; }));
    $('simEd').hidden = !vs.length;
    if (s !== tileSig) {
      tileSig = s; var keep = VT && vs.some(function(v){ return v.key === VT.key; }) ? VT.el : null; if (keep) keep.remove(); else shut(); tiles.textContent = '';
      vs.forEach(function(v){
        var t = mk('button', 'vt'), pic = mk('span', 'pic'), im = mk('img'); t.type = 'button'; t.dataset.vk = v.key; im.alt = ''; im.draggable = false; var first = frameAt(v.key, (v.length || 0) * 0.4); if (first) im.src = first; pic.appendChild(im);
        pic.appendChild(mk('span', 'len', clock(v.length || 0))); var b = mk('i', 'vtl'), at = null; pic.appendChild(b); t.appendChild(pic); t.appendChild(mk('span', 'cap'));
        t.onpointermove = function(e){ if (e.pointerType === 'touch') return; var r = pic.getBoundingClientRect(), f = Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)), u = frameAt(v.key, f * (v.length || 0)); at = f * (v.length || 0); if (u && im.getAttribute('src') !== u) im.src = u; b.style.left = f * 100 + '%'; };
        t.onpointerleave = function(){ at = null; if (first) im.src = first; };
        t.onclick = function(e){ var r = pic.getBoundingClientRect(), x = e.detail ? Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)) * (v.length || 0) : null; if (VT && VT.key === v.key) { if (x == null) shut(); else VT.start(x); } else show(v, t, x); }; tiles.appendChild(t);
      });
      if (keep) place();
    }
    tiles.querySelectorAll('.vt').forEach(function(t){ var k = t.dataset.vk, n = used[k] || 0, i = t.querySelector('.inn'), w = n ? fill(W.vt_in, {n: n}) : ''; if (!n) { if (i) i.remove(); } else { if (!i) { i = mk('span', 'inn'); t.querySelector('.pic').appendChild(i); } if (i.textContent !== w) i.textContent = w; }
      var q = t.querySelector('.cls'), cw = cn[k] ? cn[k] === 1 ? W.vt_cl : fill(W.vt_cls, {n: cn[k]}) : ''; if (!cw) { if (q) q.remove(); } else { if (!q) { q = mk('span', 'cls'); t.querySelector('.pic').appendChild(q); } if (q.textContent !== cw) q.textContent = cw; }
      var c = t.querySelector('.cap'), x = nm[k] || ''; if (c.textContent !== x) c.textContent = x; t.setAttribute('aria-label', (x || (vid(k).name || '')) + ', ' + clock(vid(k).length || 0) + (w ? ', ' + w : '')); t.classList.toggle('on', !!VT && VT.key === k); });
  }
  document.addEventListener('keydown', function(e){ if (e.key === 'Escape' && VT && R.stay) shut(); });
  function shut(){ if (!VT) return; if ($('vtMod') && !$('vtMod').hidden) { var inside = $('vtMod').contains(document.activeElement), home_ = tiles.querySelector('.vt[data-vk="' + CSS.escape(VT.key) + '"]'); $('vtMod').hidden = true; if (inside && home_) home_.focus({preventScroll: true}); } VT.v.pause(); VT.v.removeAttribute('src'); VT.v.load(); VT.el.remove(); VT = null; tiles.querySelectorAll('.vt.on').forEach(function(t){ t.classList.remove('on'); }); }
  function place(){ if (R.stay) { var m = $('vtMod'); if (!m) { m = mk('div'); m.id = 'vtMod'; m.setAttribute('role', 'dialog'); m.setAttribute('aria-modal', 'true'); m.setAttribute('aria-label', W.sim_own); m.addEventListener('pointerdown', function(e){ if (e.target === m) shut(); }); document.body.appendChild(m); } if (VT.el.parentNode !== m) m.appendChild(VT.el); m.hidden = false; return; } var ts = [].slice.call(tiles.querySelectorAll('.vt')), i = ts.findIndex(function(t){ return t.dataset.vk === VT.key; }); if (i < 0) return; VT.el.remove(); var y = ts[i].offsetTop, j = i; while (ts[j + 1] && ts[j + 1].offsetTop === y) j++; ts[j].after(VT.el); }
  addEventListener('resize', function(){ if (VT) { place(); VT.pics(); } });
  function show(v, t, from){
    var y0 = t.getBoundingClientRect().top; shut(); quiet(); R.pv.stop(); if (v.preview !== 'ready' || !v.length) { toast(v.words || W.vt_wait); return; }
    var len = +v.length, least = Math.min(R.clips.least, len), a = null, b = null, cur_ = from != null ? from : 0, want_ = null, Z = 1, ZM = Math.max(1, Math.min(40, len / 5)), ownSig = '', busy_ = false;
    var el = mk('div', 'vtopen'), sh = mk('div', 'show'), im = mk('img'), ve = mk('video'), sl = mk('i', 'vtl'), hp = mk('span', 'hintp'), side = mk('div'), say_ = mk('p'), fw = mk('div', 'fw'), film = mk('div', 'film'), pcs = mk('div', 'pics'), fl = mk('i', 'vtl'), key_ = mk('div', 'key'), own_ = mk('div', 'vtown'), ownT = mk('div', 'siml', W.vt_own), ownG = mk('div', 'simfound');
    im.alt = ''; ve.muted = true; ve.playsInline = true; ve.preload = 'auto'; ve.src = R.clips.videoUrl(v.key); [im, ve, sl, hp].forEach(function(e){ sh.appendChild(e); }); hp.hidden = true; el.appendChild(sh); el.appendChild(side); el.appendChild(own_); own_.appendChild(ownT); own_.appendChild(ownG);
    say_.setAttribute('role', 'status'); [say_, fw, key_].forEach(function(e){ side.appendChild(e); }); fw.appendChild(film); film.appendChild(pcs); film.appendChild(fl); fl.style.zIndex = 3;
    [['in', W.vt_k1], ['', W.vt_k2]].forEach(function(k){ var q = mk('span'); q.appendChild(mk('i', k[0])); q.appendChild(document.createTextNode(k[1])); key_.appendChild(q); });
    var zz = mk('span', 'zz'), zo = mk('button', '', '−'), zi = mk('button', '', '+'); zo.type = zi.type = 'button'; zo.title = W.vt_zout; zi.title = W.vt_zin; zo.setAttribute('aria-label', W.vt_zout); zi.setAttribute('aria-label', W.vt_zin); zz.appendChild(zo); zz.appendChild(zi); if (len > 20) key_.appendChild(zz);
    zo.onclick = function(){ zoomTo(Z / 2); }; zi.onclick = function(){ zoomTo(Z * 2); };
    var ln = mk('div', 'line'), keep = mk('button', 'btn main', W.vt_add), add = mk('button', 'btn main', W.vt_addt), pl = mk('button', 'btn', W.vt_play), ov = mk('button', 'btn', W.vt_over), sc = mk('b'), x = mk('button', 'vtx', W.vt_close); [keep, add, pl, ov, x].forEach(function(q){ q.type = 'button'; }); [keep, add, pl, ov, sc, x].forEach(function(q){ ln.appendChild(q); }); side.appendChild(ln); var hint = mk('p', '', W.vt_drag); hint.style.margin = '.9rem 0 0'; side.appendChild(hint);
    VT = {key: v.key, el: el, v: ve, start: function(at){ ve.pause(); a = at; b = null; draw(); seek(at); }, draw: draw, now: function(){ return [a, b]; }, pics: pics_, clear: function(){ ve.pause(); a = b = null; draw(); }};
    if (from != null) a = from; place(); t.classList.add('on'); pics_(); draw(); seek(cur_);
    function pics_(){ var n = Math.min(300, Math.max(6, Math.round((film.clientWidth || 600) / 46))), h = ''; for (var i = 0; i < n; i++) h += '<img alt="" draggable="false" src="' + esc(frameAt(v.key, (i + 0.5) / n * len)) + '">'; pcs.innerHTML = h; }
    function zoomTo(z){ Z = Math.max(1, Math.min(ZM, z)); film.style.width = Z * 100 + '%'; zo.disabled = Z <= 1; zi.disabled = Z >= ZM; pics_(); var m = b != null ? (a + b) / 2 : a != null ? a : cur_; fw.scrollLeft = m / len * film.clientWidth - fw.clientWidth / 2; } zo.disabled = true;
    function range(){ return a == null ? null : b != null ? [a, b] : [Math.min(a, cur_), Math.max(a, cur_)]; }
    function pick(at){ if (a == null || b != null) { a = at; b = null; } else { var lo = Math.min(a, at), hi = Math.max(a, at); if (hi - lo < least) { hi = Math.min(len, lo + least); lo = Math.max(0, hi - least); } a = lo; b = hi; } ve.pause(); draw(); seek(at); }
    function band(x0, x1, c){ var w = mk('i', 'was' + c); w.style.left = x0 / len * 100 + '%'; w.style.width = Math.max(0, x1 - x0) / len * 100 + '%'; film.appendChild(w); }
    function draw(){
      film.querySelectorAll('.box,.was').forEach(function(e){ e.remove(); }); var ids = cho(), mine_ = clipList(v.key);
      mine_.forEach(function(m){ if (ids.indexOf(m.id) < 0) band(m.start, m.end, ''); }); mine_.forEach(function(m){ if (ids.indexOf(m.id) < 0) return; var o = R.lens.of('c:' + m.id), p = DP && DP.pieces.filter(function(q){ return q.id === m.id; })[0], s0 = o.s != null ? o.s : m.start; band(m.start, m.end, ''); band(s0, s0 + (p ? p.dur : o.d || m.end - m.start), ' in'); });
      if (a != null) { var q = mk('div', b == null ? 'box live' : 'box on'); if (b != null) { q.appendChild(mk('div', 'gr l')); q.appendChild(mk('div', 'gr r')); } film.appendChild(q); }
      size(); var g = sigOf(mine_); if (g !== ownSig) { ownSig = g; cards(ownG, mine_); } own_.hidden = !mine_.length;
    }
    function size(){ var q = film.querySelector('.box'), r = range(); if (q && r) { q.style.left = r[0] / len * 100 + '%'; q.style.width = (r[1] - r[0]) / len * 100 + '%'; }
      var full_ = b != null; add.disabled = !full_ || busy_; var in_ = full_ && kept_ && Math.abs(kept_[0] - a) < 0.02 && Math.abs(kept_[1] - b) < 0.02; keep.disabled = !full_ || busy_ || in_; ov.disabled = a == null; say_.textContent = a == null ? W.vt_say0 : in_ ? W.vt_say3 : full_ ? W.vt_say2 : W.vt_say1; hp.textContent = a != null && !full_ ? W.vt_c1 : W.vt_c0; sc.textContent = r && r[1] - r[0] >= 0.05 ? fill(W.vt_secs, {s: sec(r[1] - r[0])}) : ''; playUi(); }
    function playUi(){ var tx = ve.paused ? W.vt_play : a != null && b == null ? W.vt_end : W.vt_stop; if (pl.textContent !== tx) pl.textContent = tx; pl.classList.toggle('main', tx === W.vt_end); }
    function go_(at){ try { ve.currentTime = Math.max(0, Math.min(len - 0.05, at)); } catch (e) {} }
    function lines_(){ sl.style.left = fl.style.left = cur_ / len * 100 + '%'; if (a != null && b == null) size(); }
    function seek(at){ cur_ = Math.max(0, Math.min(len, at)); var u = frameAt(v.key, cur_); if (u && im.getAttribute('src') !== u) im.src = u; lines_(); if (ve.seeking) want_ = cur_; else go_(cur_); }
    ve.onloadedmetadata = function(){ go_(cur_); }; ve.onseeked = function(){ if (want_ != null) { var w = want_; want_ = null; go_(w); } };
    ve.ontimeupdate = function(){ if (ve.paused) return; cur_ = ve.currentTime; lines_(); if (b != null && cur_ >= b) { ve.pause(); seek(a); } };
    ve.onplay = ve.onpause = playUi; ve.onended = function(){ if (a != null && b == null && len - a >= least) { b = len; draw(); } };
    pl.onclick = function(){ if (!ve.paused) { var at = ve.currentTime; ve.pause(); if (a != null && b == null) pick(at); return; } quiet(); R.pv.stop(); go_(a != null ? a : cur_ >= len - 0.2 ? 0 : cur_); ve.play().catch(function(){}); };
    ov.onclick = function(){ ve.pause(); a = b = null; draw(); }; x.onclick = shut;
    function at_(e, box){ var r = box.getBoundingClientRect(); return Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)) * len; }
    [sh, film].forEach(function(box){
      box.addEventListener('pointermove', function(e){ if (e.buttons || e.pointerType === 'touch' || !ve.paused) return; if (box === sh) hp.hidden = false; seek(at_(e, box)); });
      box.addEventListener('pointerleave', function(e){ hp.hidden = true; if (!e.buttons && a != null && ve.paused) seek(a); });
    });
    film.onpointerdown = function(ev){
      if (ev.button) return; ev.preventDefault(); ve.pause(); var q = ev.target.closest('.box.on'), t0 = at_(ev, film); if (!q) { pick(t0); return; }
      var how = ev.target.classList.contains('gr') ? ev.target.classList.contains('l') ? 'l' : 'r' : 'm', a0 = a, b0 = b, x0 = ev.clientX;
      function mv(e){ if (e.buttons === 0) { up(); return; } var d = (e.clientX - x0) / film.getBoundingClientRect().width * len; if (how === 'm') { a = Math.max(0, Math.min(len - (b0 - a0), a0 + d)); b = a + b0 - a0; } else if (how === 'l') a = Math.max(0, Math.min(b0 - least, a0 + d)); else b = Math.max(a0 + least, Math.min(len, b0 + d)); size(); seek(how === 'r' ? b : a); }
      function up(){ removeEventListener('pointermove', mv); removeEventListener('pointerup', up); removeEventListener('pointercancel', up); }
      addEventListener('pointermove', mv); addEventListener('pointerup', up); addEventListener('pointercancel', up);
    };
    function make(){
      var had = C.all().filter(function(m){ return m.key === v.key && Math.abs(m.start - a) < 0.15 && Math.abs(m.end - b) < 0.15; })[0]; if (had) return Promise.resolve({id: had.id, had: true});
      busy_ = true; size(); return R.clips.add(v.key, a, b - a).then(function(r){ busy_ = false; if (!r.id) toast(r.words); size(); return r; });
    }
    var kept_; function did_(btn, id){ if (btn === keep) kept_ = [a, b]; else a = b = null; ve.pause(); FRESH = id; foundSig = ''; draw(); all(); var tx = btn && btn.textContent; if (btn) { btn.textContent = W.vt_ok; btn.style.background = '#118C46'; btn.style.opacity = 1; } setTimeout(function(){ if (btn) { btn.textContent = tx; btn.style.background = btn.style.opacity = ''; } if (FRESH === id) { FRESH = null; foundSig = ''; found(); } }, 2500); }
    keep.onclick = function(){ if (b == null) return; make().then(function(r){ if (!r.id) return; if (r.had) { toast(W.vt_dup); return; } toast(W.vt_kept); did_(keep, r.id); }); };
    add.onclick = function(){ if (b == null || full()) return; var s0 = seq(), nx = s0[spot()]; make().then(function(r){ if (!r.id) return; var k = 'c:' + r.id, q = seq(), j = nx ? q.indexOf(nx) : -1; if (q.indexOf(k) >= 0) { toast(W.vt_dupt); return; } insert([k], j < 0 ? q.length : j); flash(k); toast(r.had ? W.vt_done1 : W.vt_done); did_(add, r.id); }); };
    sh.addEventListener('pointerdown', function(ev){ if (ev.button) return; var was_ = !ve.paused; if (was_) cur_ = ve.currentTime; else if (ev.pointerType !== 'touch') cur_ = at_(ev, sh); ve.pause(); var at = cur_, x0 = ev.clientX, y0 = ev.clientY, far = false;
      function mv(e){ if (!far && Math.abs(e.clientX - x0) + Math.abs(e.clientY - y0) >= 7) { far = true; if (b == null) toast(W.vt_need); } } function up(){ removeEventListener('pointermove', mv); removeEventListener('pointerup', up); removeEventListener('pointercancel', up); if (!far) pick(at); }
      addEventListener('pointermove', mv); addEventListener('pointerup', up); addEventListener('pointercancel', up);
      if (b != null) lift(ev, [function(){ return make().then(function(r){ if (!r.id) return null; if (cho().indexOf(r.id) >= 0) { toast(W.vt_dupt); return null; } toast(r.had ? W.vt_done1 : W.vt_done); setTimeout(function(){ if (VT && VT.v === ve) did_(null, r.id); }, 0); return r.id; }); }, frameAt(v.key, (a + b) / 2)], sh); });
    if (R.stay) { VT.pics(); x.focus({preventScroll: true}); return; }
    scrollBy(0, t.getBoundingClientRect().top - y0); var bt = side.getBoundingClientRect().bottom - innerHeight + 90, top_ = dock.style.display === 'none' ? 40 : dock.offsetHeight + 40; if (bt > 0) scrollBy({top: Math.min(bt, t.getBoundingClientRect().top - top_), behavior: SMOOTH});
  }

  var mark0 = mk('i'); mark0.style.cssText = 'display:block;height:0'; dock.before(mark0);
  var under = -1;
  function stick(){ if (R.stay) return; var u = parseFloat(getComputedStyle(document.documentElement).paddingTop) || 0; if (u !== under) { under = u; dock.style.top = (u + 10) + 'px'; } var on = mark0.getBoundingClientRect().top < under + 9 && dock.style.display !== 'none'; if (on === dock.classList.contains('stuck')) return; if (!on) { dock.classList.remove('stuck'); dock.style.marginBottom = ''; return; } var h = dock.offsetHeight; dock.classList.add('stuck'); dock.style.marginBottom = Math.max(0, h - dock.offsetHeight) + 'px'; }
  addEventListener('scroll', stick, {passive: true}); addEventListener('resize', stick);

  if ($('pvStyle')) { var ob = mk('button', '', W.sim_mine_order); ob.type = 'button'; ob.id = 'simOwnB'; ob.hidden = true; ob.onclick = function(){ if (LAY && valid(LAY) || !KEEP) return; var k = KEEP; remember(); cput(k.st, clipsIn(k.s).filter(moment)); put(k.s.filter(function(x){ return x[0] === 'p' || moment(x.slice(2)); })); }; $('pvStyle').appendChild(ob); }
  document.querySelectorAll('[data-pv-style]').forEach(function(b){ var f = b.onclick; b.onclick = function(){ remember(); var ids = FULL || clipsIn(seq()); if (!KEEP) KEEP = LAY ? {st: R.style(), s: LAY.slice()} : null; LAY = null; FULL = ids; f.call(b); cput(b.dataset.pvStyle, ids.slice(0, C.max())); all(); }; });
  document.querySelectorAll('[data-pv-vibe]').forEach(function(b){ var f = b.onclick; b.onclick = function(){ var was = R.vibe(); f.call(b); did(function(){ R.setVibe(was); }, function(){ R.setVibe(b.dataset.pvVibe); }); all(); }; });
  function said(){
    if (!B) { var tx = !!document.querySelector('#txRows .tb'), tf2 = document.querySelector('.txfont'), mr = $('pvMake').parentNode; if (tf2) tf2.style.display = tx ? '' : 'none'; mr.style.display = 'none'; if (mr.nextElementSibling && mr.nextElementSibling.matches('.say')) mr.nextElementSibling.style.display = tx ? '' : 'none'; }
    oldText();
    if ($('simPaceSay')) $('simPaceSay').textContent = W['pace_' + R.vibe()] || '';
    if (!$('simStyleSay')) return; var mine = !!(LAY && valid(LAY)); $('simOwnB').hidden = !mine && !KEEP; $('simOwnB').classList.toggle('on', mine);
    document.querySelectorAll('[data-pv-style]').forEach(function(b){ b.classList.toggle('on', !mine && b.dataset.pvStyle === R.style()); if (b.dataset.pvStyle === 'reveal') b.hidden = !C.all().some(function(m){ return m.photo; }); });
    $('simStyleSay').textContent = R.stay && mine ? W.ord_mine : mine ? W.sim_mine_order_s : ((R.stay && W['ord_' + R.style()]) || W['style_' + R.style() + '_s'] || '') + (FULL && FULL.length > cho().length ? fill(W.sim_aside, {n: FULL.length - cho().length}) : '');
  }
  var row = $('txPlay').parentNode, zoom = row.querySelector('.txzoom'), un = mk('button', 'sbtn', W.sim_undo); un.type = 'button'; un.id = 'simUndo'; un.disabled = true;
  un.onclick = function(){ goBack(); }; row.insertBefore(un, zoom); var re_ = mk('button', 'sbtn', W.sim_redo); re_.type = 'button'; re_.id = 'simRedo'; re_.disabled = true; re_.onclick = function(){ goFwd(); }; row.insertBefore(re_, zoom); un.title = W.sim_undo_k; re_.title = W.sim_redo_k;
  $('txUndo').textContent = W.sim_text_undo; $('txRedo').textContent = W.sim_text_redo;
  if (B) { ['txAdd', 'txUndo', 'txRedo'].forEach(function(id){ $(id).style.display = 'none'; }); oldText(); var hn = document.querySelector('.txdock .hint'); if (hn) hn.style.display = 'none'; }
  function oldText(){ if (!B) return; var tx = !!document.querySelector('#txRows .tb'), f = document.querySelector('.txfont'); $('txRows').parentNode.style.display = tx ? '' : 'none'; if (f) f.style.display = tx ? '' : 'none'; }
  function textUndo(){ var none = $('txUndo').disabled && $('txRedo').disabled; $('txUndo').style.display = $('txRedo').style.display = none ? 'none' : ''; }
  new MutationObserver(textUndo).observe($('txUndo'), {attributes: true, attributeFilter: ['disabled']}); textUndo();
  var bar = document.querySelector('.make .in'), mkB = $('makeBtn');
  if (B && $('pvSaveVid') && !$('pvSaveVid').hidden) { var g = mk('div', 'simbtns'); bar.appendChild(g); mkB.classList.remove('main'); g.appendChild(mkB); g.appendChild($('pvSaveVid')); }

  function hadKey(){ return 'simhad:' + R.kit + ':' + R.kind + ':' + ((R.state() || {}).current || ''); }
  function has(){ return P ? photos().length > 0 : cho().length > 0 && (B || photos().length > 0); }
  var shown_ = '';
  function seen(){
    if (has()) { try { sessionStorage.setItem(hadKey(), '1'); } catch (e) {} } var had_ = HIST.length + REDO.length > 0; try { had_ = had_ || sessionStorage.getItem(hadKey()) === '1'; } catch (e) {}
    var w = waiting(), on = !w && (has() || who === 'm' || had_ || cho().length > 0 && !!LAY), back_ = on && !has() && HIST.length + REDO.length > 0;
    $('simWait').hidden = on || w; $('simBody').style.display = on ? '' : 'none';
    var gr = $('simBody').querySelector('.wgrid'); gr.style.display = has() || R.stay ? '' : 'none'; gr.classList.toggle('bare', !has());
    if (back_ && DP && DP.pieces.length) tp(DP = {pieces: [], length: 0});
    var make = document.querySelector('.make'); if (make) make.style.display = on && has() ? '' : 'none'; dock.style.display = on && has() || back_ ? '' : 'none';
    if (R.sizeUp && shown_ !== (shown_ = on + '/' + has())) R.sizeUp();
    [['ftClips', 'a'], ['ftClipsM', 'm']].forEach(function(x){ var ft = $(x[0]); if (window.FTSYNC && on && has() && who === x[1]) window.FTSYNC(ft, false); else { ft.hidden = true; if (ft.nextElementSibling) ft.nextElementSibling.hidden = true; } }); if (R.whoNow) R.whoNow(who);
    if ($('simNoVid')) $('simNoVid').hidden = C.videos().length > 0;
  }
  function sum(){ var c = cho().length, n = photos().length, s = R.song();
    $('sum').innerHTML = '<b>' + esc((P ? '' : fill(c === 1 ? W.sim_sum_c : W.sim_sum_cs, {n: c})) + (B ? '' : (P ? '' : ' · ') + (n === 1 ? W.sim_photo : fill(W.sim_photos_n, {n: n})))) + '</b> · ' + esc(s === null ? W.sum_no_song_yet : s === '' ? W.sum_no_song : (R.songName() || W.sum_no_song_yet)); }
  function settle(){
    if (own || !R.state()) return; if (!B && lastPh !== null && sigPh() !== lastPh) return;
    var now = cho().map(function(x){ return 'c:' + x; }).concat(photos().map(function(p){ return 'p:' + p.n; })), base = LAY || last;
    if (!base.length && !pendingAdd) return; if (LAY && valid(LAY)) return; if (!LAY && !pendingAdd) return;
    var s = base.filter(function(k){ return now.indexOf(k) >= 0; }), more = now.filter(function(k){ return s.indexOf(k) < 0; });
    s.splice.apply(s, [pend == null || pend > s.length ? s.length : pend, 0].concat(more)); pend = null; pendingAdd = false;
    if (more.length) $('simSay').textContent = ''; own = true; cput(R.style(), clipsIn(s)); LAY = B ? null : s; own = false; R.save(); if (more.length) setTimeout(function(){ $('edSay').textContent = W.sim_own_added; }, 50);
  }
  var pendingAdd = false; $('edAdd').addEventListener('click', function(){ if (!$('edAdd').textContent) return; pendingAdd = true; pend = spot(); last = seq(); remember(); }, true);
  function all(){ settle(); sum(); found(); drawTiles(); said(); planNote(); seen(); if (!own) lines(); }
  var was = R.changed; R.changed = function(){ was.apply(this, arguments); if (!own) all(); };
  var extra = R.makeExtra; R.makeExtra = function(){ var o = extra(); if (!B && !P && LAY && valid(LAY)) o.layout = LAY.slice(); return o; };
  var fitted = false, zr = $('txZ'); zr.min = 14; zr.addEventListener('input', function(e){ if (e.isTrusted) fitted = true; });
  function fit(j){ var wd = $('txTrack').clientWidth || 680; if (fitted || !j.length) return; zr.value = Math.max(30, Math.min(200, Math.floor((wd - 96 - R.txMin * j.pieces.length) / j.length))); zr.dispatchEvent(new Event('input')); }
  var tp = R.txPlan, tt = R.txTime, tq = R.txPiece;
  R.txPlan = function(j){ DP = j; HINT = null; if (!own && !B && lastPh !== null && sigPh() === lastPh) known(); var r = tp(j); fit(j); all(); if (want) { var wi = pieceOf(want), we = $('txPcs').querySelector('.pc[data-i="' + wi + '"]'); if (we) { var tr = $('txTrack'), l = parseFloat(we.style.left); if (l < tr.scrollLeft || l > tr.scrollLeft + tr.clientWidth - 80) tr.scrollLeft = l - tr.clientWidth / 2; we.click(); r = wi; } want = null; } return r; };
  R.txTime = function(t){ if (picked) choose(null); moved = true; atEnd = false; if (document.querySelector('.addtag')) flag(); tt(t); var ps = R.pv.plan().pieces, i = ps.length - 1; while (i > 0 && t < ps[i].start - 0.001) i--; if (i !== cur) mark(i); };
  R.txPiece = function(i){ tq(i); mark(i); };
  var ts = R.txStop; R.txStop = function(){ ts(); if (DP) flag(); };
  C.on(function(){ all(); });
  function near(){ document.querySelector('.make').classList.toggle('simoff', $('watch').getBoundingClientRect().top > innerHeight * 0.6); }
  addEventListener('scroll', near, {passive: true}); addEventListener('resize', near); near();
  R.part({
    fields: function(){ return B || P ? {} : {layout: LAY && valid(LAY) ? LAY.slice() : null}; },
    adopt: function(st, first){
      if (first) { var k = null; try { k = sessionStorage.getItem(key()); } catch (e) {} setWho(k || 'a'); }
      var l = (st.saved || {}).layout; LAY = Array.isArray(l) && l.length ? l.slice() : null; if (LAY && !valid(LAY)) { var inn = cho().map(function(x){ return 'c:' + x; }).concat(photos().map(function(p){ return 'p:' + p.n; })); LAY = LAY.filter(function(x){ return inn.indexOf(x) >= 0; }); if (!valid(LAY)) LAY = null; }
      if (!first || !KEEP) { KEEP = LAY ? {st: R.style(), s: LAY.slice()} : null; FULL = null; }
      if (!first) forget();
      known(); all(); if (SHOW) { if (first) demo(); return; } takeEditing(st.editing);
    },
    follow: function(st){ known(); if (!SHOW) takeEditing(st.editing); all(); }
  });
})();
"""

STAY_CSS = r"""
html.stay .txdock.siminline{position:fixed!important;left:0;right:0;top:auto!important;bottom:var(--under,0px);margin:0!important;border-radius:0;padding:10px 24px 10px;z-index:30;box-shadow:0 -6px 20px -12px rgba(31,36,48,.3)}
html.stay .txdock.siminline.away{display:none!important}
html.stay .txdock.siminline::before{display:none}
html.stay .txdock .row{flex-wrap:nowrap;gap:8px;min-height:38px}html.stay .txdock .time{min-width:104px;white-space:nowrap}
html.stay .txdock .row #simBar{margin:0;min-height:0;flex-wrap:nowrap;gap:6px;border-left:1px solid rgba(31,36,48,.14);padding-left:10px;white-space:nowrap}html.stay .txdock .row #simBar:empty{display:none}
html.stay #simBar .sp,html.stay #simBar .sp~button,html.stay #simBar>span{display:none}html.stay #simBar b{font-size:13px;margin-right:2px}
html.stay .txdock .txzoom input{width:80px}html.stay .txdock .track{margin-top:6px}
html.stay .txdock #makeBtn{margin:0 0 0 8px;padding:.7rem 1.15rem;font-size:14px;white-space:nowrap;flex:none}
html.stay .make{display:none!important}
html.stay #simPh .tip,html.stay #reelStick,html.stay #reelSel,html.stay #simPh>summary,html.stay #simMore>summary,html.stay #simEd>summary,html.stay #allBox>summary,html.stay #simPh>.addph{display:none!important}
html.stay #simPanel{border-top:0;min-width:0}html.stay #simPanel .simd{border:0;margin:0;padding:0}html.stay #simPanel .simd:not(.show){display:none!important}
#simTabs{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin:0 0 10px}#simTabs b{font:600 15.5px/1.3 var(--sans)}#simTabs small{font:400 13.5px/1.35 var(--sans);color:var(--ink-2)}
#simTabs .tb_{border:1.5px solid var(--line);background:#fff;color:var(--ink);border-radius:999px;font:600 13.5px/1 var(--sans);padding:.58rem .95rem;cursor:pointer}#simTabs .tb_.on{background:var(--ink);border-color:var(--ink);color:#fff}
#simTabs .btn{margin-left:auto}
html.stay #simPanel .simscroll{height:var(--panel,320px);overflow:auto;padding:3px;scrollbar-gutter:stable}
html.stay #simPh #all{max-height:none;overflow:visible;margin-top:0;padding:0}html.stay #simPh #all .pick{cursor:grab}
html.stay #watch .pvphone{width:auto;height:var(--phone,430px)}
html.stay #watch .wgrid{margin-top:.5rem}html.stay #simSwap{margin-bottom:10px}
html.stay #simBody .simsay{margin:.2rem 0 .1rem}
html.stay[data-lay="1"] #simPanel{margin-top:12px}html.stay[data-lay="1"] .wrap{max-width:1360px}html.stay[data-lay="1"] .wctl #pvWords{display:none}html.stay[data-lay="1"] #simSide{align-self:center}html.stay #simTabs{flex-wrap:nowrap;margin-bottom:8px}html.stay #simTabs small{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}html.stay #simTabs .btn{flex:none;margin:0 0 0 auto}html.stay #simTabs .tb_{flex:none}html.stay #simMore .simfound,html.stay #simEd .vtiles{display:grid;grid-template-columns:repeat(var(--vcols,5),minmax(0,1fr));gap:9px;margin:0}html.stay #simMore .simfound img,html.stay #simMore .simfound video,html.stay #simEd .vt .pic{aspect-ratio:9/16;border-radius:11px;margin-bottom:.3rem}html.stay #simMore .simfound>div,html.stay #simEd .vt{font-size:12.5px;line-height:1.3}html.stay #simMore .simfound .tag{white-space:nowrap;font-size:10.5px;padding:.3rem .42rem;max-width:calc(100% - 8px);box-sizing:border-box;overflow:hidden}html.stay #simMore .simfound .nh,html.stay #simEd .vt .cap{display:block;min-height:1.3em;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}html.stay #simMore .simfound button,html.stay #simEd .vt .inn,html.stay #simMore .simfound .in,html.stay #simMore .simfound .inr{white-space:nowrap}
html.stay.small #simMore .simfound button{font-size:10.5px;padding:.3rem .42rem;right:4px;top:4px}html.stay.small #simMore .simfound .fx{right:auto;left:4px;font-size:13px;padding:.1rem .4rem .2rem}html.stay.small #simEd .vt .inn{font-size:10px}html.stay #simPh #all{grid-template-columns:repeat(var(--vcols,5),minmax(0,1fr))!important;gap:9px!important}html.stay #simPh #all .pick{aspect-ratio:9/16;height:auto;border-radius:11px;overflow:hidden}html.stay #simPh #all .pick img{width:100%;height:100%;object-fit:cover}html.stay.small #simMore .simfound .tag{left:4px;top:4px;font-size:10px;padding:.28rem .36rem}
html.stay.small .wctl{gap:5px 8px!important;margin:0 0 10px!important;padding:0 0 10px!important;border-bottom:1px solid var(--line)!important}html.stay.small .wctl .chips button,html.stay.small .wctl .btn.small,html.stay.small #simText .sbtn,html.stay.small #simText .txc{font-size:12.5px;padding:6px 11px;min-height:0;line-height:1.15}html.stay.small .wctl #pvSong{font-size:13px;padding:5px 26px 5px 11px;height:auto}html.stay.small #simText{margin:0}html.stay.small #simText .tf input{padding:5px 11px;font-size:13px;width:150px}html.stay.small #pvStyleBox{margin:0!important;gap:8px!important}html.stay.small #osBox textarea{height:36px;padding:7px 11px}
html.stay.small #simTabs{margin-bottom:8px}html.stay.small #simTabs .tb_{font-size:12.5px;padding:.48rem .8rem}html.stay.small #simTabs .btn{font-size:12.5px;padding:.42rem .8rem}html.stay.small #watch .wgrid{column-gap:18px}
html.stay[data-lay="2"] #simBody>.wgrid{grid-template-columns:auto minmax(0,1fr)}
html.stay[data-lay="2"] #simSide{display:flex;flex-direction:column;min-width:0}
html.stay .wctl{display:grid;grid-template-columns:50px minmax(0,1fr);align-items:center;gap:9px 8px;margin:0}
html.stay[data-lay="2"] .wctl{margin:0 0 12px;padding-bottom:12px;border-bottom:1px solid var(--line)}
html.stay .wctl>.wl,html.stay .wctl #pvStyleBox .wl{margin:0}html.stay .wctl>.wrow,html.stay .wctl .chips{margin:0;flex-wrap:wrap}html.stay .wctl #pvMixSay{display:none}html.stay #pvPace,html.stay #pvStyle{align-items:center}html.stay #simBody #pvPace .simsay,html.stay #simBody #pvStyle .simsay{margin:0 0 0 4px;font-size:13.5px}
html.stay .wctl #pvStyleBox{display:grid;grid-template-columns:50px minmax(0,1fr);align-items:center;gap:8px;grid-column:1/-1}
html.stay .wctl #pvSong{max-width:230px}html.stay .wctl>.wrow:empty{display:none}html.stay .wctl>p,html.stay .wctl>.txfont{grid-column:1/-1;margin:0}html.stay[data-lay="2"] .wctl #pvWords{display:none}
html.stay #watch{position:relative}html.stay #watch .fthow{position:absolute;right:20px;top:22px;margin:0}
html.stay #allBox{border:0;margin:0;padding:0;background:none;box-shadow:none}
html.stay[data-lay="2"] .wrap{max-width:1360px}
html.stay[data-lay="2"] #watch{padding-bottom:16px}
#fontBtn{display:inline-flex;align-items:center;gap:8px;max-width:190px}#fontBtn::after{content:"";width:6px;height:6px;border:solid currentColor;border-width:0 1.5px 1.5px 0;transform:rotate(45deg) translate(-2px,-2px)}
#fontPick{position:fixed;z-index:400;width:270px;max-height:min(440px,70vh);overflow:auto;background:#fff;border:1px solid var(--line);border-radius:16px;box-shadow:0 16px 44px rgba(31,36,48,.28);padding:8px}#fontPick[hidden]{display:none}
#fontPick h5{font:700 11px/1 var(--sans);letter-spacing:.06em;text-transform:uppercase;color:var(--ink-2);margin:14px 10px 6px}#fontPick h5:first-child{margin-top:8px}
#fontPick .f{display:block;width:100%;text-align:left;border:0;background:none;border-radius:9px;padding:8px 10px;font-size:18px;line-height:1.25;color:var(--ink);cursor:pointer}#fontPick .f:hover{background:#F3F1EB}#fontPick .f.on{background:var(--coral-l);color:#C24E22}
#simText #txFont{display:none!important}html.stay .txfont>.wl{display:none}html.stay #simText{display:flex;align-items:center;gap:7px;flex-wrap:wrap;min-width:0}
#simText .tf{display:none;align-items:center;gap:7px;flex-wrap:wrap}#simText .tf.on{display:flex}#simText .tf input{border:1.5px solid var(--coral-2);border-radius:999px;padding:7px 13px;font:500 14px/1.2 var(--sans);width:190px;background:#fff;color:var(--ink)}
#simText .sbtn,#simText .txc{background:#fff;border:1.5px solid var(--line);border-radius:999px;padding:7px 13px;font:600 13.5px/1.1 var(--sans);color:var(--ink);cursor:pointer;white-space:nowrap}#simText .txc{background:#F3F1EB;max-width:150px;overflow:hidden;text-overflow:ellipsis}#simText .sbtn:hover,#simText .txc:hover{border-color:var(--coral-2)}
#simText #txFont{border:1.5px solid var(--line);border-radius:999px;padding:6px 10px;font:600 13.5px/1.2 var(--sans);background:#fff;min-width:0;width:auto}#simText .sbtn:disabled{opacity:.4}
html.stay #simFb>details{border:0;margin:0 0 14px;padding:0;background:none;box-shadow:none}html.stay #simFb>details>summary{pointer-events:none;list-style:none;padding:.2rem 0;font:600 15px/1.3 var(--sans)}html.stay #simFb>details>summary::-webkit-details-marker{display:none}html.stay #simFb>details>summary::before,html.stay #simFb>details>summary::after{display:none}
html.stay #simFb.mine #likesBox{display:none}html.stay #simFb:not(.mine) #likesBox[hidden]{display:block!important}
html.stay .wctl #osBox{grid-column:1/-1;display:grid;grid-template-columns:50px minmax(0,1fr) auto;align-items:center;gap:8px}html.stay #osBox .wl{margin:0}html.stay #osBox .oshint{display:none}html.stay #osBox textarea{width:100%;box-sizing:border-box;margin:0;min-height:0;height:44px}html.stay #osBox .wrow.os{margin:0;flex-wrap:nowrap}
@keyframes songpeek{0%,60%{box-shadow:0 0 0 4px rgba(217,96,58,.35)}100%{box-shadow:0 0 0 4px rgba(217,96,58,0)}}#simSong.look{animation:songpeek 1.8s;border-radius:14px}
#vtMod{position:fixed;left:0;right:0;top:var(--over,0px);bottom:var(--dock,240px);z-index:45;background:rgba(31,36,48,.55);display:grid;place-items:center;padding:12px}#vtMod[hidden]{display:none}
#vtMod .vtopen{width:min(1060px,100%);height:min(620px,100%);box-sizing:border-box;grid-template-columns:auto minmax(0,1fr);grid-template-rows:auto minmax(0,1fr);gap:0 20px;background:#fff;border-radius:18px;padding:16px;box-shadow:0 20px 60px rgba(0,0,0,.35);position:relative;overflow:hidden}
#vtMod .vtopen .show{grid-row:1/3;grid-column:1;height:100%;width:auto;min-height:0;aspect-ratio:9/16;max-width:38vw}#vtMod .vtopen>div:nth-child(2){grid-column:2;min-width:0}#vtMod .vtown{grid-column:2;grid-row:2;overflow:auto;min-height:0;margin-top:12px}#vtMod .vtown .siml{margin:0 0 6px}#vtMod .vtown .simfound{grid-template-columns:repeat(auto-fill,minmax(92px,1fr));margin:0}
#vtMod .vtx{position:absolute;right:14px;top:12px;margin:0;text-decoration:none;border:1px solid var(--line);border-radius:999px;padding:8px 13px;font-weight:600;color:var(--ink);background:#fff}#vtMod .vtopen p[role=status]{padding-right:80px;min-height:2.8em}#vtMod .line{margin-top:10px}#vtMod .line .btn{padding:.6rem 1rem;font-size:14px}
@media (max-height:760px){#vtMod{padding:8px}#vtMod .vtopen{padding:12px}#vtMod .vtopen .film{height:62px}#vtMod .line+p{display:none}#vtMod .vtopen p[role=status]{min-height:0}}
#tlGrip{position:absolute;left:0;right:0;top:-5px;height:12px;cursor:ns-resize;touch-action:none;z-index:12}#tlGrip::after{content:"";position:absolute;left:50%;top:7px;width:44px;height:4px;margin-left:-22px;border-radius:2px;background:#CFC6B8}#tlGrip:hover::after,#tlGrip.on::after{background:#D9603A}
html.stay .txdock.siminline .lane.pcs{height:calc(var(--ph,104px) + 28px)!important}html.stay .txdock.siminline .lane.pcs .pc,html.stay .txdock.siminline .plusend{height:var(--ph,104px)!important}html.stay .txdock.siminline .addln,html.stay .txdock.siminline .dropat{height:calc(var(--ph,104px) + 8px)!important}
html.stay #simBody .wctl .rownote{display:block;margin:0 0 0 4px;font-size:13.5px}html.stay.narrow #simBody .wctl .rownote{font-size:12px;margin:0;flex-basis:100%}html.stay .wctl>.wrow{align-items:center}#tmBack[hidden]{display:none!important}
html.stay.narrow .wrap{padding-left:12px;padding-right:12px}html.stay.narrow #watch{padding-left:14px;padding-right:14px}html.stay.narrow[data-lay="2"] #watch .wgrid{column-gap:14px}
html.stay.narrow .wctl{grid-template-columns:40px minmax(0,1fr);gap:5px 6px}html.stay.narrow .wctl #pvStyleBox{grid-template-columns:40px minmax(0,1fr);gap:6px}html.stay.narrow .wctl .wl{font-size:10px}html.stay.narrow .wctl .chips,html.stay.narrow .wctl .wrow,html.stay.narrow #simText{gap:5px}
html.stay.narrow .wctl .chips button,html.stay.narrow .wctl .btn.small,html.stay.narrow #simText .sbtn,html.stay.narrow #simText .txc{font-size:12px;padding:6px 9px;min-height:0;line-height:1.15}html.stay.narrow .wctl #pvSong{max-width:150px;font-size:12.5px;padding:6px 24px 6px 10px;height:auto}html.stay.narrow #simText .tf input{width:120px;padding:5px 10px;font-size:13px}html.stay.narrow #simBody #pvPace .simsay,html.stay.narrow #simBody #pvStyle .simsay{font-size:12px;margin:0;flex-basis:100%}
html.stay.narrow #simTabs{gap:5px}html.stay.narrow #simTabs .tb_{font-size:12px;padding:.5rem .7rem}html.stay.narrow #simTabs small{display:none}
html.stay.tiny #watch .wgrid{grid-template-columns:minmax(0,1fr)!important}html.stay.tiny #watch .txcol{justify-self:center}html.stay.tiny #simTabs{flex-wrap:wrap!important}html.stay.tiny .txdock .row{flex-wrap:wrap}html.stay.tiny .txdock .txzoom{display:none}html.stay.tiny .txdock #makeBtn{margin-left:auto}html.stay.tiny .txdock.siminline{padding-left:12px;padding-right:12px}
html.stay .wrap{padding-bottom:0}html.stay #watch{margin-bottom:0}html.stay #result:empty{display:none}
html.stay .txdock .play,html.stay .txdock .sbtn{flex:none;white-space:nowrap}
html.stay.short #watch{padding-bottom:10px!important}html.stay #simSay:empty{display:none}html.stay.small #simCtl .wctl{border:0!important;margin:0!important;padding:6px 2px!important;row-gap:14px!important}html.stay.small #simTabs small{display:none}html.stay.short .txdock.siminline .lane.pcs{margin:0 0 2px}html.stay.short .txdock.siminline .lane.pcs .pc,html.stay.short .txdock.siminline .plusend{height:56px}html.stay.short .txdock.siminline .addln{height:64px}html.stay.short .txdock.siminline .dropat{height:64px}html.stay.short .txdock.siminline{padding-top:5px;padding-bottom:5px}html.stay.short .txdock .track{margin-top:3px}html.stay.short .txdock .row{min-height:34px}html.stay.short .txdock .play{width:34px;height:34px}html.stay.short .txdock #makeBtn{padding:.55rem 1rem}
html.stay #watch .txcol>p{display:none!important}html.stay.short #watch{padding-top:10px}html.stay.short #watch h2{font-size:17px;margin:0}html.stay.short #watch h2 .sn{width:24px;height:24px}html.stay.short #watch .fthow{top:13px}html.stay.short .wctl{row-gap:6px}html.stay.short[data-lay="2"] .wctl{margin-bottom:8px;padding-bottom:8px}html.stay.short #simTabs{margin-bottom:6px}
html.stay.slim .frpill span{display:none}html.stay.slim .frpill{padding:5px 6px}
@media (max-width:1180px){html.stay .txdock .txzoom input{display:none}html.stay #simBar b{max-width:170px;overflow:hidden;text-overflow:ellipsis}}
html.stay #simLines:empty{display:none}
html.stay .wgrid.bare{grid-template-columns:minmax(0,1fr)!important}html.stay .wgrid.bare .txcol,html.stay .wgrid.bare .wctl{display:none!important}
html.stay.narrow .wctl #osBox{grid-template-columns:40px minmax(0,1fr)}html.stay.narrow #osBox .wrow.os{grid-column:2}
html.stay.tiny #watch .fthow{position:static;margin:0 0 8px}
"""

STAY_JS = r"""
(function(){
  'use strict';
  var R = window.Reel, W = R.words, $ = R.$, P = R.kind === 'photos', B = R.kind === 'broll', H = document.documentElement;
  var dock = document.querySelector('.txdock'), body = $('simBody'); if (!dock || !body) return;
  var SMOOTH = matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth';
  H.classList.add('stay'); H.dataset.lay = H.dataset.lay || '1';
  document.body.appendChild(dock); dock.style.marginBottom = '';
  var row = $('txPlay').parentNode, zoom = row.querySelector('.txzoom'), mk = $('makeBtn').closest('.simbtns') || $('makeBtn');
  row.insertBefore($('simBar'), zoom); row.appendChild(mk); row.insertBefore($('simUndo'), $('simBar')); row.insertBefore($('simRedo'), $('simBar')); var mr_ = $('pvMix').parentNode; $('pvPart').after($('pvMix')); if (!mr_.querySelector('button:not([style*=none]):not(#pvUndo):not(#pvRedo)')) mr_.style.display = 'none';
  var grid = body.querySelector('.wgrid'), ctl = grid.querySelector('.wctl'), panel = document.createElement('div'), tabs = document.createElement('div'), side = document.createElement('div');
  panel.id = 'simPanel'; tabs.id = 'simTabs'; side.id = 'simSide'; panel.appendChild(tabs); grid.after(panel); grid.appendChild(side); side.appendChild(ctl);
  [].forEach.call(ctl.querySelectorAll('p.say.sm'), function(q){ if (q.textContent === W.tx_capcut) q.remove(); }); if ($('osBox')) $('osBox').querySelector('.wl').textContent = W.tx_label;
  if (!B && $('txFont')) {
    var tl = document.createElement('span'), tx = document.createElement('div'), list = document.createElement('span'), fbx = document.querySelector('.txfont'), fnote = fbx && fbx.parentNode.querySelector('.txfont ~ p.say.sm'); tl.className = 'wl'; tl.textContent = W.tx_label; tx.id = 'simText'; list.id = 'txList'; list.style.display = 'contents';
    ctl.appendChild(tl); ctl.appendChild(tx); tx.appendChild($('txAdd')); tx.appendChild(list); tx.appendChild($('txTf')); $('txTf').insertBefore($('txFont'), $('txDel')); $('txUndo').style.display = $('txRedo').style.display = 'none'; if (fbx) fbx.style.display = 'none';
    var sep = row.querySelector('.sep'); if (sep) sep.style.display = 'none';

    R.txTexts = function(ls, on){ list.textContent = ''; ls.forEach(function(x, i){ if (i === on) return; var b = document.createElement('button'); b.type = 'button'; b.className = 'txc'; b.textContent = x; b.title = W.tx_click; b.onclick = function(){ R.txPickText(i); }; list.appendChild(b); }); };
    if (R.txPickText) R.txPickText(-1, true);
    fonts();
  }
  if ($('simPaceSay')) $('pvPace').appendChild($('simPaceSay')); if ($('simStyleSay')) $('pvStyle').appendChild($('simStyleSay'));
  function fonts(){
    var F = window.REEL_FONTS || {groups: [], yours: []}, loaded = {}, all_ = {}, btn = document.createElement('button'), box = document.createElement('div'), full = false, LOOK = {clean: W.tx_clean || 'Clean', bold: W.tx_bold || 'Bold', type: W.tx_type || 'Typewriter', hand: W.tx_hand || 'Handwritten'};
    btn.type = 'button'; btn.setAttribute('aria-haspopup', 'true'); btn.setAttribute('aria-expanded', 'false'); btn.id = 'fontBtn'; btn.className = 'sbtn'; box.id = 'fontPick'; box.hidden = true; $('txFont').after(btn); document.body.appendChild(box);
    var css = document.createElement('style'); css.textContent = [].concat.apply([], F.groups.map(function(g){ return g.fonts; })).map(function(f){ return '@font-face{font-family:"' + f.name + '";src:url("/reel-font?f=' + f.file + '") format("truetype");font-display:swap}'; }).join(''); document.head.appendChild(css);
    R.fontNow = function(n){ btn.textContent = LOOK[n] || n; btn.style.fontFamily = LOOK[n] ? '' : '"' + n + '"'; };
    function pick(n){ $('txFont').value = n; if ($('txFont').value !== n) { $('txFont').add(new Option(n, n)); $('txFont').value = n; } $('txFont').onchange({target: $('txFont')}); fold_(true); }
    function fold_(home){ if (box.hidden) return; box.hidden = true; btn.setAttribute('aria-expanded', 'false'); if (home) btn.focus({preventScroll: true}); }
    function build(){
      box.textContent = ''; var seen_ = {};
      function head(t){ var h = document.createElement('h5'); h.textContent = t; box.appendChild(h); }
      function one(n, label, css){ if (seen_[n]) return; seen_[n] = 1; var b = document.createElement('button'); b.type = 'button'; b.className = 'f' + ($('txFont').value === n ? ' on' : ''); b.textContent = label; if (css) b.style.fontFamily = css; b.onclick = function(){ pick(n); }; box.appendChild(b); }
      head(W.font_looks); one('clean', LOOK.clean, '"Helvetica Neue",Arial'); one('bold', LOOK.bold.toUpperCase(), '"Helvetica Neue",Arial'); box.lastChild.style.fontWeight = 900; one('type', LOOK.type, '"American Typewriter","Courier New"'); one('hand', LOOK.hand, '"Snell Roundhand",cursive');
      F.groups.forEach(function(g){ head(g.name); g.fonts.forEach(function(f){ one(f.name, f.nick ? f.nick : f.name, '"' + f.name + '"'); }); });
    }
    btn.onclick = function(){ if (!box.hidden) { fold_(); return; } build(); box.hidden = false; btn.setAttribute('aria-expanded', 'true'); var r = btn.getBoundingClientRect(); box.style.left = Math.max(8, Math.min(innerWidth - 284, r.left)) + 'px'; box.style.top = Math.max(8, Math.min(innerHeight - box.offsetHeight - 70, r.bottom + 6)) + 'px'; var now_ = box.querySelector('.f.on') || box.querySelector('.f'); if (now_) now_.focus({preventScroll: true}); };
    document.addEventListener('pointerdown', function(e){ if (!box.hidden && !box.contains(e.target) && e.target !== btn) fold_(); }, true); document.addEventListener('keydown', function(e){ if (e.key === 'Escape') fold_(box.contains(document.activeElement)); });
    R.fontNow($('txFont').value || 'clean');
  }
  var parts = [['simPh', W.stay_photos, W.stay_photos_s], ['simMore', W.stay_clips, W.stay_clips_s], ['simEd', W.stay_videos, W.stay_videos_s]].filter(function(x){ return $(x[0]) && body.contains($(x[0])); });
  var box = document.createElement('div'); box.className = 'simscroll'; panel.appendChild(box); if ($('simSwap')) panel.insertBefore($('simSwap'), box);
  if (!B && $('timingBox')) { var away_ = document.createElement('div'); away_.hidden = true; document.body.appendChild(away_); ['likesBox', 'timingBox', 'simOff'].forEach(function(id){ if ($(id)) away_.appendChild($(id)); }); }
  if (false) { var fb = document.createElement('div'); fb.id = 'simFb'; fb.className = 'simd'; fb.appendChild($('likesBox')); fb.appendChild($('timingBox')); if ($('simOff')) $('simOff').remove(); panel.appendChild(fb); parts.push(['simFb', W.fb_a, W.fb_a_s]); }
  parts.forEach(function(x){ if ('open' in $(x[0])) $(x[0]).open = true; box.appendChild($(x[0])); });
  R.whoNow = function(w){ var f = $('simFb'); if (!f) return; var m = w === 'm'; f.classList.toggle('mine', m); var b = tabs.querySelector('[data-p=simFb]'); b.textContent = m ? W.fb_m : W.fb_a; parts.forEach(function(x){ if (x[0] === 'simFb') x[2] = m ? W.fb_m_s : W.fb_a_s; }); $('timingBox').open = $('likesBox').open = true; if (on === 'simFb') say.textContent = m ? W.fb_m_s : W.fb_a_s; };
  var add = $('addPhotos'), say = document.createElement('small'), on = parts[0][0];
  if (parts.length > 1) parts.forEach(function(x){ var b = document.createElement('button'); b.type = 'button'; b.className = 'tb_'; b.dataset.p = x[0]; b.textContent = x[1]; b.onclick = function(){ show(x[0]); }; tabs.appendChild(b); });
  else { var h = document.createElement('b'); h.textContent = parts[0][1]; tabs.appendChild(h); }
  var small = false, av = null; tabs.appendChild(say); if (add && !B) tabs.appendChild(add);
  if (!P && $('addFootage')) { av = document.createElement('button'); av.type = 'button'; av.className = 'btn small'; av.textContent = W.sim_add_videos; av.onclick = function(){ $('addFootage').click(); }; tabs.appendChild(av); }
  function fold(x){ small = x; H.classList.toggle('small', x); H.dataset.lay = x ? '2' : '1'; }
  function show(id){ on = id; parts.forEach(function(x){ $(x[0]).classList.toggle('show', x[0] === id); if (x[0] === id) say.textContent = x[2]; }); tabs.querySelectorAll('.tb_').forEach(function(b){ b.classList.toggle('on', b.dataset.p === id); b.setAttribute('aria-pressed', b.dataset.p === id); }); if (add) add.style.display = id === 'simPh' ? '' : 'none'; if (av) av.style.display = id === 'simPh' ? 'none' : ''; box.scrollTop = 0; }
  show(on);
  R.stay = function(id){ var p = id === 'allBox' ? 'simPh' : id; if (parts.some(function(x){ return x[0] === p; })) show(p); var r = $('watch').getBoundingClientRect(); if (r.top > 120 || r.top < -400) $('watch').scrollIntoView({behavior: SMOOTH}); };
  ['simWhy'].forEach(function(id){ if ($(id)) body.appendChild($(id)); });
  var grip = document.createElement('div'); grip.id = 'tlGrip'; grip.title = W.tl_tall; dock.appendChild(grip); grip.tabIndex = 0; grip.setAttribute('role', 'separator'); grip.setAttribute('aria-orientation', 'horizontal'); grip.setAttribute('aria-label', W.tl_tall);
  var want = 0; function tall(n){ want = n; size(); } try { want = +localStorage.getItem('reel-tl-tall') || 0; } catch (e) {}
  grip.onpointerdown = function(ev){ ev.preventDefault(); var y0 = ev.clientY, h0 = parseFloat(getComputedStyle(H).getPropertyValue('--ph')) || 104, n = 0; grip.classList.add('on'); grip.setPointerCapture(ev.pointerId);
    grip.onpointermove = function(e){ n = Math.round(Math.max(40, Math.min(innerHeight * 0.34, h0 + y0 - e.clientY))); tall(n); }; grip.onpointerup = grip.onpointercancel = function(){ grip.onpointermove = null; grip.classList.remove('on'); if (n) try { localStorage.setItem('reel-tl-tall', n); } catch (e) {} }; };
  grip.onkeydown = function(e){ if (e.key !== 'ArrowUp' && e.key !== 'ArrowDown') return; e.preventDefault(); var n = Math.round(Math.max(40, Math.min(innerHeight * 0.34, (parseFloat(getComputedStyle(H).getPropertyValue('--ph')) || 104) + (e.key === 'ArrowUp' ? 10 : -10)))); tall(n); try { localStorage.setItem('reel-tl-tall', n); } catch (x) {} };
  grip.ondblclick = function(){ tall(0); try { localStorage.removeItem('reel-tl-tall'); } catch (e) {} };
  function note(rowEl, rest){ var p = document.createElement('p'); p.className = 'simsay rownote'; p.textContent = rest; p.dataset.rest = rest; rowEl.appendChild(p); return p; }
  function says(b, name, words, p){ b.textContent = name; b.setAttribute('aria-description', words); ['pointerenter', 'focus'].forEach(function(k){ b.addEventListener(k, function(){ p.textContent = words; }); }); ['pointerleave', 'blur'].forEach(function(k){ b.addEventListener(k, function(){ p.textContent = p.dataset.rest; }); }); return b; }
  function fresh(id){ var b = document.createElement('button'); b.type = 'button'; b.className = 'btn small'; b.id = id; return b; }
  var tr = document.createElement('div'), tl_ = document.createElement('span'), rt = fresh('rtBtn'), bk = fresh('tmBack'), trail = [], mixed = $('pvMix').onclick;
  tr.className = 'wrow'; tr.id = 'tmRow'; tl_.className = 'wl'; tl_.textContent = W.tm_row; $('pvPart').parentNode.after(tl_, tr); tr.appendChild($('pvMix')); tr.appendChild(bk); tr.appendChild(rt); bk.hidden = true; var n1 = note($('pvPart').parentNode, W.part_n), n2 = note(tr, W.tm_n); says($('pvPart'), W.pv_part, W.part_h, n1); says($('pvMix'), W.pv_mix, W.mix_n, n2); says(bk, W.bk_b, W.bk_n, n2); says(rt, W.rt_b, W.rt_n, n2);
  rt.onclick = function(){ R.resetTiming(); };
  $('pvMix').onclick = function(){ trail.push(R.timing.now()); mixed.call(this); back_(); }; bk.onclick = function(){ if (!trail.length) return; var was = trail[trail.length - 1]; if (R.lastStep() === 'pv') $('simUndo').click(); if (R.timing.now() !== was) R.timing.go(was); back_(); };
  function back_(){ while (trail.length && trail[trail.length - 1] === R.timing.now()) trail.pop(); bk.hidden = !trail.length; }
  R.tmForget = function(){ trail = []; back_(); };
  new MutationObserver(back_).observe($('pvMixSay'), {childList: true, characterData: true, subtree: true});
  function size(){
    var bar = $('mkb'), under = bar ? bar.offsetHeight : 0, top = parseFloat(getComputedStyle(H).paddingTop) || 0, dh = dock.offsetHeight || 226, lay = H.dataset.lay;
    H.style.setProperty('--over', top + 'px'); H.style.setProperty('--under', under + 'px'); H.classList.toggle('short', innerHeight - under - top < 1150); dh = dock.offsetHeight || dh;
    fold(innerHeight - under - top < 1150 || innerWidth < 1000); var tiny = innerWidth < 700; H.classList.toggle('tiny', tiny); if (tiny) lay = H.dataset.lay = '1'; [[add, 'w'], [av, 'w']].forEach(function(z){ var q = z[0]; if (!q) return; if (!q.dataset.w) q.dataset.w = q.textContent; var v = innerWidth < 800 ? '+ ' + W.stay_add : q.dataset.w; if (q.textContent !== v) q.textContent = v; }); var cap_ = Math.round(Math.max(44, (innerHeight - under - top) * (small ? 0.16 : 0.3))); H.style.setProperty('--ph', Math.min(want || (small ? 56 : 104), cap_) + 'px'); dh = dock.offsetHeight || dh; lay = H.dataset.lay;
    var nar = innerWidth < 1000; if (H.classList.contains('narrow') !== nar || !size.once) { size.once = 1; H.classList.toggle('narrow', nar); }
    var below = Math.max(0, $('watch').getBoundingClientRect().bottom - (lay === '2' ? grid : panel).getBoundingClientRect().bottom);
    var head = grid.getBoundingClientRect().top - $('watch').getBoundingClientRect().top, room = innerHeight - under - top - dh - Math.min(head, 110) - Math.min(90, below) - 12;
    if (lay === '2') { if (panel.parentNode !== side) side.appendChild(panel); var ph = Math.round(Math.max(230, Math.min(room, grid.offsetWidth * 0.42 * 16 / 9))); H.style.setProperty('--phone', ph + 'px');
      var pn = Math.max(120, Math.max(ph, Math.min(room, ph + 60)) - ctl.offsetHeight - 10 - tabs.offsetHeight - 8); H.style.setProperty('--panel', pn + 'px'); H.style.setProperty('--tile', Math.round(Math.max(64, Math.min(110, (pn / 3 - 7) / 1.5 - 1))) + 'px'); H.style.setProperty('--vtile', Math.round(Math.max(74, Math.min(120, (pn / 2.2 - 32) / 1.34))) + 'px'); }
    else { if (panel.parentNode !== body) grid.after(panel); var p1 = Math.round(Math.max(210, Math.min(560, Math.max(room * 0.54, ctl.offsetHeight + (small ? tabs.offsetHeight + 12 : 4))))), pan = Math.max(130, room - p1 - (small ? 10 : tabs.offsetHeight + 20));
      H.style.setProperty('--phone', p1 + 'px'); H.style.setProperty('--panel', pan + 'px'); H.style.setProperty('--tile', Math.round(Math.max(66, Math.min(118, (pan / 2.5 - 7) / 1.5))) + 'px'); H.style.setProperty('--vtile', Math.round(Math.max(78, Math.min(132, (pan / 1.75 - 34) / 1.34))) + 'px'); }
    if (tiny) { H.style.setProperty('--phone', '320px'); H.style.setProperty('--panel', '340px'); H.style.setProperty('--tile', '74px'); }
    var bw = box.clientWidth, bh = parseFloat(H.style.getPropertyValue('--panel')) || 300, one = (bh / (lay === '1' ? 1.75 : 2.1) - 9) * 9 / 16; H.style.setProperty('--vcols', Math.max(4, Math.min(16, Math.floor((bw + 9) / 67), Math.round((bw + 9) / (one + 9)))));
    H.classList.toggle('slim', $('pvPhone').offsetWidth < 210);
    document.body.style.paddingBottom = (dh + under + 10) + 'px'; H.style.setProperty('--dock', (dh + under) + 'px'); $('watch').style.scrollMarginTop = (top + 6) + 'px'; near(); if (size.ready) { clearTimeout(still_); still_ = setTimeout(settle_, 250); } if (placed && resizing) put_();
  }
  var gone_ = true; ['wheel', 'touchmove', 'keydown', 'pointerdown'].forEach(function(k){ addEventListener(k, function(){ gone_ = true; }, {capture: true, passive: true}); }); if ($('pvSaveVid')) $('pvSaveVid').addEventListener('click', function(){ gone_ = false; }, true);
  if ($('pvSaved')) new MutationObserver(function(){ setTimeout(function(){ var e = $('pvSaved'), b = e.getBoundingClientRect(), top_ = dock.getBoundingClientRect().top, over_ = b.bottom + 12 - top_; if (e.textContent && dock.offsetHeight && over_ > 0 && !(gone_ && b.top >= top_)) scrollBy({top: over_, behavior: 'instant'}); }, 30); }).observe($('pvSaved'), {childList: true, characterData: true, subtree: true});
  var placed = false, resizing = false, rz_ = null;
  function off_(){ return $('watch').getBoundingClientRect().top - (parseFloat(getComputedStyle(H).paddingTop) || 0) - 2; }
  function put_(){ var d = off_(); if (Math.abs(d) > 2) scrollBy({top: d, behavior: 'instant'}); }
  addEventListener('resize', function(){ resizing = true; clearTimeout(rz_); rz_ = setTimeout(function(){ size(); if (placed) put_(); resizing = false; }, 260); }, true);
  addEventListener('scroll', function(){ if (!resizing) placed = Math.abs(off_()) < 14; }, {passive: true});
  var still_ = null, down_ = false, lastY = scrollY, way = 1; addEventListener('pointerdown', function(){ down_ = true; }, true); ['pointerup', 'pointercancel'].forEach(function(k){ addEventListener(k, function(){ down_ = false; }, true); });
  function settle_(){ if (down_ || way < 0) return; var r = $('watch').getBoundingClientRect(), t = parseFloat(getComputedStyle(H).paddingTop) || 0, end = innerHeight - (parseFloat(H.style.getPropertyValue('--dock')) || 0), d = r.top - t - 2; if (r.height > end - t + 30 || d < 3 || d > (end - t) * 0.6) return; d = Math.min(d, H.scrollHeight - innerHeight - scrollY); if (d > 2) scrollBy({top: d, behavior: SMOOTH}); }
  addEventListener('scroll', function(){ if (Math.abs(scrollY - lastY) > 1) way = scrollY > lastY || H.scrollHeight - innerHeight - scrollY < 3 ? 1 : -1; lastY = scrollY; clearTimeout(still_); still_ = setTimeout(settle_, 200); }, {passive: true});
  function near(){ dock.classList.toggle('away', $('watch').getBoundingClientRect().top > innerHeight * 0.62); dock.classList.add('on'); }
  R.sizeUp = size;
  R.layTo = function(n){ H.dataset.lay = n; size(); dispatchEvent(new Event('resize')); };
  new MutationObserver(size).observe(tabs, {childList: true, subtree: true});
  addEventListener('scroll', near, {passive: true}); addEventListener('resize', size); new ResizeObserver(size).observe(dock); new ResizeObserver(size).observe(ctl); size(); size.ready = 1; setTimeout(size, 600);
})();
"""
