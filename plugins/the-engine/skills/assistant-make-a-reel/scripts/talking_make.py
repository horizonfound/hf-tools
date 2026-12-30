#!/usr/bin/env python3
"""A talking reel, made in CapCut."""
import argparse
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent.parent / "studio-manager" / "scripts"))
import this_computer
import arrange
import kit as kitmod
import kit_points
import reel_page
import talking_rec
import capcut
import talking
import video

PLAN_FILE = "talking-make.json"
MAKE_LOCK = "talking-make.lock"
MAKE_LOCK_WAIT = 2.0
QUIT = capcut.QUIT
MADE_LISTED = "Made \"{project}\" in CapCut. Open CapCut and it's at the top of your projects."
MADE_OPEN = ("Made \"{project}\" in CapCut. CapCut is open, so it will show up in your projects in a moment; "
             "if it isn't there, " + QUIT + " and reopen CapCut.")
MADE_ONLY = "Made \"{project}\" in CapCut."
DRY_PLAN = ("Plan: {pieces} pieces of talking, {secs:.1f} seconds, {photos} photos, {videos} videos, {zooms} zooms, "
            "{sped} sped-up pieces, {captions} caption lines.")
DRY_DONE = "Dry run: nothing made in CapCut."
BOX_PLAIN = ("One thing: your corner box came into CapCut as a small copy of your whole video, not framed on you. "
             "In CapCut, click that small clip, then Mask, and pick Rectangle or Circle to frame it.")
CIRCLE_SQUARE = ("One thing: your circle came into CapCut as a small square of you, not a circle. In CapCut, click "
                 "that small clip of you, then Mask, then Circle.")


def say(msg):
    capcut.say(msg)


class Stop(Exception):

    def __init__(self, code):
        super().__init__(code)
        self.code = code


def _shown_size(path, f=None):
    f = f if isinstance(f, dict) and f.get("w") else video.facts(path)
    return int(f.get("w") or 0), int(f.get("h") or 0), float(f.get("length") or 0)


def stretches(rec, pcs):
    shots = talking.shots(rec)
    owner = {}
    for k, x in enumerate(shots):
        for i in range(max(0, x["a"]), x["b"] + 1):
            owner[i] = k
    out, run = [], None
    for p in pcs:
        k = owner.get(p["words"][0])
        if run is not None and run[0] == k:
            run[2] = p
            continue
        if run is not None and run[0] is not None:
            out.append(run)
        run = [k, p, p]
    if run is not None and run[0] is not None:
        out.append(run)
    return [(shots[k], {"at": a["at"], "dur": round(b["at"] + b["dur"] - a["at"], 3)}) for k, a, b in out]


def _sheet_damaged(kit):
    f = Path(kit) / ".kit" / "sheet.json"
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return False
    except (OSError, ValueError):
        return True
    return not (isinstance(d, dict) and isinstance(d.get("photos"), list))


def _pointed(kit, name):
    got = kit_points.file_of(Path(kit), vname=name)
    if got["path"] is None:
        raise Stop("points")
    return Path(got["path"])


def plan_for(kit, rec=None):
    kit = Path(kit)
    rec = rec if rec is not None else talking_rec.load(kit)
    code = talking_rec.make_problem(kit, rec)
    if code:
        raise Stop(code)
    hit = talking_rec._plain_videos(kit, talking_rec.TALKING).get(talking_rec._nfc(rec["video"]).casefold())
    if hit is None:
        raise Stop("gone")
    points = talking_rec.pointing(kit)
    src = _pointed(kit, rec["video"]) if points else hit[1]
    try:
        vw, vh, length = _shown_size(src)
    except (OSError, video.NotAVideo):
        raise Stop("points" if points and talking_rec.points_line(kit, rec["video"]) else "gone")
    pcs = talking.pieces(rec)
    if not pcs:
        raise Stop("all_cut")
    files = [str(src)]
    kit_rec = kitmod.load_rec(kit)
    rows = {x["n"]: x for x in arrange.sheet_rows(kit)}
    if kit_rec.get("vault") is True:
        try:
            import vault
            vault.use(kit, sorted({n for x, _span in stretches(rec, pcs) if not x.get("v") for n in x["ns"]}))
        except (Exception, SystemExit):
            pass
    footage = None
    shots, cover = [], None
    for x, span in stretches(rec, pcs):
        one = {"at": span["at"], "dur": span["dur"], "spot": x["spot"], "pos": x["pos"], "me": x["me"]}
        if x.get("v"):
            if points:
                footage = talking_rec.pointed_videos(kit, reel_page.FOOTAGE) if footage is None else footage
                v = next((f for f in footage if f["name"] == x["v"]), None)
                _pointed(kit, x["v"])
            else:
                footage = reel_page.list_videos(kit) if footage is None else footage
                v = reel_page.video_by_name(kit, x["v"], footage)
            if v is None or (v.get("facts") or {}).get("refused"):
                raise Stop("video_gone")
            try:
                w, h, vlen = _shown_size(v["path"], v.get("facts"))
            except (OSError, video.NotAVideo):
                raise Stop("points" if points and talking_rec.points_line(kit, x["v"]) else "video_gone")
            one["video"] = {"path": str(v["path"]), "w": w, "h": h, "length": vlen, "from": float(x.get("from") or 0)}
            files.append(str(v["path"]))
        else:
            one["photos"] = []
            for n in x["ns"]:
                row = rows.get(n)
                p = arrange.photo_path(kit, kit_rec, row) if row else None
                if p is None and points and row:
                    raise Stop("points")
                if p is None:
                    raise Stop("trouble" if _sheet_damaged(kit) else "photo_gone")
                w, h = int(row.get("w") or 0), int(row.get("h") or 0)
                if not (w and h):
                    w, h = capcut.photo_size(p)
                one["photos"].append({"path": str(p), "w": w, "h": h})
                files.append(str(p))
                cover = cover or str(p)
            if not one["photos"]:
                continue
        shots.append(one)
    caps = talking.captions(rec) if rec.get("captions", True) is not False else None
    cp = rec.get("cap_pos")
    cp = {"x": float(cp["x"]), "y": float(cp["y"])} if isinstance(cp, dict) and all(talking._num(cp.get(k)) is not None for k in ("x", "y")) else None
    plan = {"name": f"{talking_rec.short_name(kit)} talking reel", "photos": [], "song": None, "hook": None,
            "files": sorted(set(files)), "cover": cover,
            "video": {"path": str(src), "w": vw, "h": vh, "length": length},
            "pieces": [{k: p[k] for k in ("from", "to", "speed", "zoom", "sentence", "at", "dur")} for p in pcs],
            "zooms": talking.zooms(rec), "shots": shots, "captions": caps,
            "cap_pos": cp, "cap_size": float(talking._num(rec.get("cap_size")) or 1)}
    if points:
        used = stretches(rec, pcs)
        plan["used"] = {"numbers": sorted({n for x, _s in used if not x.get("v") for n in x["ns"]}),
                        "vnames": [rec["video"]] + sorted({x["v"] for x, _s in used if x.get("v")})}
    if any(x["spot"] == "circle" for x in shots):
        talking_rec.look_for_face(kit, rec.get("video"))
        plan["circle"] = talking_rec.circle_for(kit, rec)
        plan["circle_mask"] = None
    if any(x["spot"] in ("pip", "circle") for x in shots):
        talking_rec.look_for_face(kit, rec.get("video"))
        plan["box"] = talking_rec.box_for(kit, rec)
        plan["me_look"] = talking_rec.box_look()
        plan["box_mask"] = None
    return plan


def plan_facts(plan):
    return {"pieces": len(plan["pieces"]), "secs": round(talking.reel_seconds(plan["pieces"]), 3),
            "photos": sum(len(x.get("photos") or []) for x in plan["shots"]),
            "videos": sum(1 for x in plan["shots"] if x.get("video")), "zooms": len(plan["zooms"]),
            "sped": sum(1 for p in plan["pieces"] if p.get("speed", 1.0) != 1.0), "captions": len(plan["captions"] or [])}


def write_status(a, **what):
    if not getattr(a, "status", None):
        return
    f = Path(a.status)
    tmp = f.with_name(f".{f.name}.{os.getpid()}.tmp")
    if f.suffix.lower() != ".json":
        return
    try:
        old = json.loads(f.read_text(encoding="utf-8"))
        if not isinstance(old, dict) or not (isinstance(old.get("for"), str) or {"ok", "dry", "stop"} <= set(old)):
            return
        mine = {"for": old["for"]} if isinstance(old.get("for"), str) else {}
    except FileNotFoundError:
        mine = {}
    except (OSError, ValueError):
        return
    try:
        tmp.write_text(json.dumps(dict({"ok": False, "dry": bool(a.dry_run), "project": None, "plan": None, "stop": None},
                                       **mine, **what), indent=1), encoding="utf-8")
        this_computer.replace(tmp, f)
    except OSError:
        try:
            tmp.unlink()
        except OSError:
            pass


def made_line(project):
    w = capcut.write
    if w.left_to_capcut:
        return MADE_OPEN.replace("{project}", project)
    if w.listed:
        return MADE_LISTED.replace("{project}", project)
    return MADE_ONLY.replace("{project}", project) + (" " + w.note if w.note else "")


def _trouble(a, kit, what, e, code="trouble"):
    talking_rec.log(f"{kit.name}: the talking reel's {what} ({e.__class__.__name__}: {str(e)[:300]})")
    try:
        if talking_rec.pointing(kit) and talking_rec.make_problem(kit) == "points":
            code = "points"
    except Exception:
        pass
    write_status(a, stop=code)
    say("STOP: " + talking_rec.make_words(kit, code))
    return 2


def cmd_make(a):
    kit = talking_rec.find(a.kit)
    try:
        plan = plan_for(kit)
    except Stop as e:
        write_status(a, stop=e.code)
        say("STOP: " + talking_rec.make_words(kit, e.code))
        return 2
    except Exception as e:
        return _trouble(a, kit, "plan could not be made", e)
    facts = plan_facts(plan)
    if a.dry_run:
        say(DRY_PLAN.format(**facts))
        say(DRY_DONE)
        write_status(a, ok=True, plan=facts)
        return 0
    with kitmod._held(kit / ".kit" / MAKE_LOCK, MAKE_LOCK_WAIT) as got:
        if got is False:
            write_status(a, stop="making")
            say("STOP: " + talking_rec.make_line("making"))
            return 2
        try:
            arrange.write_whole(kit / ".kit" / PLAN_FILE, plan)
        except OSError:
            pass
        store = Path(a.store).expanduser() if a.store else capcut.default_store()
        if "circle" in plan:
            plan["circle_mask"] = capcut.circle_mask_resource(store)
        if "box" in plan:
            plan["box_mask"] = capcut.mask_resource(store, "Circle" if plan["me_look"]["shape"] == "circ" else "Rectangle")
        try:
            dest, draft = capcut.write(plan, store, a.ignore_open, builder=capcut.build_talking)
        except Exception as e:
            return _trouble(a, kit, "project could not be written", e, "went_wrong")
        line = made_line(dest.name)
        circle = getattr(capcut.build_talking, "circle", None)
        if circle == "square":
            line += " " + CIRCLE_SQUARE
        if getattr(capcut.build_talking, "box", None) == "plain":
            line += " " + BOX_PLAIN
        if talking_rec.pointing(kit):
            used = list(plan["used"]["vnames"])
            more = kit_points.capcut_words(kit, numbers=plan["used"]["numbers"], vnames=used)
            line += " " + more if more else ""
        no_frame = int(getattr(capcut.build_talking, "no_frame", 0) or 0)
        if no_frame:
            talking_rec.log(f"{kit.name}: \"{dest.name}\": {no_frame} photo(s) had no frame to be on (more photos than frames on their words)")
        write_status(a, ok=True, project=dest.name, line=line, plan=facts, listed=bool(capcut.write.listed),
                     left_to_capcut=bool(capcut.write.left_to_capcut), waiting=bool(capcut.write.waiting), photos_no_frame=no_frame,
                     circle=circle)
        try:
            talking_rec.note_made(kit, dest.name)
        except (talking_rec.Busy, talking_rec.Unreadable, OSError) as e:
            talking_rec.log(f"{kit.name}: \"{dest.name}\" is in CapCut, but the record could not note it ({e.__class__.__name__})")
        say(line)
        return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("make")
    m.add_argument("--kit", required=True, help="the shoot's folder, its name, or a few words of it")
    m.add_argument("--dry-run", action="store_true")
    m.add_argument("--status", help="write what happened here as a small JSON, for the page's job")
    m.add_argument("--store", help="another CapCut projects folder (tests)")
    m.add_argument("--ignore-open", action="store_true", help="tests only: treat CapCut as closed")
    a = ap.parse_args(argv)
    return cmd_make(a)


if __name__ == "__main__":
    sys.exit(main())
