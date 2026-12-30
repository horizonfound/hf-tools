#!/usr/bin/env python3
"""What is in each photo, in words, so search can find it."""
import argparse
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qs

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import this_computer

HOME = Path(os.environ.get("STUDIO_HOME", Path.home() / ".studio"))
STORE = "photo-words.json"
PREV = "photo-words.prev.json"
LOCK = "photo-words.lock"
JOB = "photo-words-job.json"
JOB_LOCK = "photo-words-job.lock"
TURN = "photo-words.lock"
TAG_MIN = 0.3
TAGS_MOST = 12
BATCH = 12
WORDS_MAX = 140
FILE_MOST = 2000
STARTING_FOR = 20.0
TURN_WAIT = 1800.0
ASK_ABOVE = 300
PRETEND = "PHOTO_WORDS_PRETEND"
MORE_ON_PAGE = False
PAUSE = "STUDIO_PHOTO_WORDS_PAUSE_FOR_TESTS"
GET_ROUTES = ("/photo-words-state",)
ONE_PERSON, PEOPLE = "one person", "people"

WORDS = {
    "getting": "Getting your photos ready to search: {done} of {total}.",
}
OUR_WORDS = {
    "more": "Want search to find more, like \"laughing\" or \"a kiss\"? Copy this into the chat:",
    "line": "Describe my photos for {shoot}",
    "line_vault": "Describe the photos in my vault",
    "copy": "Copy",
    "copied": "Copied. Paste it into the chat.",
    "not_copied": "Couldn't copy that. Select the line and copy it yourself.",
}

TAGS_JS = r"""
ObjC.import('Vision'); ObjC.import('Foundation'); ObjC.import('AppKit'); ObjC.import('CoreImage');
function run(argv) {
  var least = parseFloat(argv[0]), sure = parseFloat(argv[1]), all = [];
  for (var a = 2; a < argv.length; a++) {
    var out = {tags: [], faces: 0, ok: false};
    try {
      var url = $.NSURL.fileURLWithPath(argv[a]);
      var o = 1;
      var ci = $.CIImage.imageWithContentsOfURL(url);
      if (ci && !ci.isNil()) {
        var p = ci.properties;
        if (p && !p.isNil()) { var v = p.objectForKey('Orientation'); if (v && !v.isNil()) o = v.intValue; }
      }
      if (!(o >= 1 && o <= 8)) o = 1;
      var hd = $.VNImageRequestHandler.alloc.initWithURLOrientationOptions(url, o, $());
      var rc = $.VNClassifyImageRequest.alloc.init;
      var rf = $.VNDetectFaceRectanglesRequest.alloc.init;
      out.ok = !!hd.performRequestsError($([rc, rf]), Ref());
      var r = rc.results;
      if (r && !r.isNil()) for (var i = 0; i < r.count; i++) {
        var c = r.objectAtIndex(i);
        if (c.confidence > least) out.tags.push([ObjC.unwrap(c.identifier), c.confidence]);
      }
      var f = rf.results;
      if (f && !f.isNil()) for (var j = 0; j < f.count; j++) if (f.objectAtIndex(j).confidence > sure) out.faces++;
    } catch (err) { out.ok = false; }
    all.push(out);
  }
  return JSON.stringify(all);
}
"""


SMILE_JS = r"""
ObjC.import('Foundation'); ObjC.import('CoreImage');
function run(argv) {
  var out = [];
  var det = $.CIDetector.detectorOfTypeContextOptions($.CIDetectorTypeFace, $(), $.NSDictionary.dictionaryWithObjectForKey($.CIDetectorAccuracyHigh, $.CIDetectorAccuracy));
  for (var a = 0; a < argv.length; a++) {
    var s = 0;
    try {
      var ci = $.CIImage.imageWithContentsOfURL($.NSURL.fileURLWithPath(argv[a]));
      var o = 1; var p = ci.properties; if (p && !p.isNil()) { var v = p.objectForKey('Orientation'); if (v && !v.isNil()) o = v.intValue; }
      if (!(o >= 1 && o <= 8)) o = 1;
      var fo = $.NSDictionary.dictionaryWithObjectsForKeys($([$.NSNumber.numberWithBool(true), $.NSNumber.numberWithInt(o)]), $([$.CIDetectorSmile, $.CIDetectorImageOrientation]));
      var fs = det.featuresInImageOptions(ci, fo);
      for (var k = 0; k < fs.count; k++) if (fs.objectAtIndex(k).hasSmile) s++;
      out.push(s);
    } catch (err) { out.push(-1); }
  }
  return JSON.stringify(out);
}
"""
SMILE_TAG = "smiling"
SMILE_BATCH = 24


def smiles(items):
    items = [(str(p), str(name)) for p, name in items]
    if not items:
        return []
    pretend = os.environ.get(PRETEND)
    if pretend:
        if pretend == "none":
            return None
        try:
            table = json.loads(Path(pretend).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        if not isinstance(table, dict):
            return None
        out = []
        for _p, name in items:
            got = table.get(name)
            n = got.get("smiles", 0) if isinstance(got, dict) else 0
            out.append(int(n) if isinstance(n, int) else 0)
        return out
    try:
        r = this_computer.mac_javascript(SMILE_JS, [p for p, _ in items], timeout=30 + 4 * len(items))
        if not r or r[0] != 0:
            return None
        got = json.loads(r[1])
        if not isinstance(got, list) or len(got) != len(items):
            return None
        return [int(n) if isinstance(n, int) else -1 for n in got]
    except Exception:
        return None


def with_smiles(tags, n):
    if tags is None or not isinstance(n, int) or n <= 0 or SMILE_TAG in tags:
        return tags
    return [SMILE_TAG] + list(tags)


class Wrong(ValueError):
    pass


def say(msg):
    try:
        print(msg, flush=True)
    except (BrokenPipeError, OSError):
        pass


def now_iso():
    return datetime.now().isoformat(timespec="seconds")


def _arrange():
    import arrange
    return arrange


def _kit():
    import kit as kit_mod
    return kit_mod


def here():
    pretend = os.environ.get(PRETEND)
    if pretend:
        return pretend != "none"
    return bool(this_computer.MAC)


def auto():
    if os.environ.get(PRETEND):
        return True
    return not (this_computer.no_windows() or os.environ.get("STUDIO_HOME"))


def clean_tags(labels, faces=0):
    out = []
    pairs = []
    for x in labels or []:
        if isinstance(x, (list, tuple)) and len(x) == 2 and isinstance(x[0], str):
            try:
                pairs.append((x[0], float(x[1])))
            except (TypeError, ValueError):
                continue
        elif isinstance(x, str):
            pairs.append((x, 1.0))
    pairs.sort(key=lambda p: -p[1])
    for label, _sure in pairs:
        t = " ".join(label.replace("_", " ").lower().split())
        if re.fullmatch(r"[a-z0-9][a-z0-9 ]{0,39}", t) and t not in out:
            out.append(t)
        if len(out) >= TAGS_MOST:
            break
    try:
        n = int(faces or 0)
    except (TypeError, ValueError):
        n = 0
    who = ONE_PERSON if n == 1 else PEOPLE if n >= 2 else None
    if who and who not in out:
        out.append(who)
    return out


def classify(items):
    items = [(str(p), str(name)) for p, name in items]
    if not items:
        return []
    pretend = os.environ.get(PRETEND)
    if pretend:
        if pretend == "none":
            return None
        try:
            table = json.loads(Path(pretend).read_text(encoding="utf-8"))
            if not isinstance(table, dict):
                return None
        except (OSError, ValueError):
            return None
        out = []
        for _p, name in items:
            got = table.get(name, [])
            if got is None:
                out.append(None)
            elif isinstance(got, dict):
                out.append(clean_tags(got.get("tags"), got.get("faces")))
            else:
                out.append(clean_tags(got if isinstance(got, list) else []))
        return out
    try:
        import faces
        r = this_computer.mac_javascript(TAGS_JS, [TAG_MIN, faces.CONFIDENCE, *[p for p, _ in items]], timeout=30 + 4 * len(items))
        if not r or r[0] != 0:
            return None
        got = json.loads(r[1])
        if not isinstance(got, list) or len(got) != len(items):
            return None
        return [clean_tags(d.get("tags"), d.get("faces")) if isinstance(d, dict) and d.get("ok") else None for d in got]
    except Exception:
        return None


def store_path(kit):
    return Path(kit) / ".kit" / STORE


def _entry(e):
    if not isinstance(e, dict) or not isinstance(e.get("key"), str):
        return None
    out = {"key": e["key"]}
    if isinstance(e.get("tags"), list) and isinstance(e.get("tags_at"), str):
        out["tags"] = [t for t in e["tags"] if isinstance(t, str) and t][:TAGS_MOST + 1]
        out["tags_by"] = str(e.get("tags_by") or "mac")
        out["tags_at"] = e["tags_at"]
        if e.get("unread") is True:
            out["unread"] = True
        if isinstance(e.get("smiles_at"), str) and e["smiles_at"]:
            out["smiles_at"] = e["smiles_at"]
    if isinstance(e.get("words"), str) and e["words"].strip():
        out["words"] = e["words"]
        out["words_by"] = str(e.get("words_by") or "assistant")
        out["words_at"] = str(e.get("words_at") or "")
        out["words_key"] = str(e.get("words_key") or "")
    return out


def _entries(raw):
    try:
        d = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None
    photos = d.get("photos") if isinstance(d, dict) else None
    if not isinstance(photos, dict):
        return None
    out = {}
    for k, e in photos.items():
        e = _entry(e)
        if isinstance(k, str) and k.isdigit() and e is not None:
            out[k] = e
    return out


def read(kit):
    try:
        return _entries(store_path(kit).read_bytes()) or {}
    except OSError:
        return {}


def update(kit, change):
    arrange = _arrange()
    kit = Path(kit)
    with arrange.locked(kit / ".kit" / LOCK):
        p = store_path(kit)
        try:
            was = p.read_bytes()
        except FileNotFoundError:
            was = None
        before = _entries(was) if was is not None else {}
        damaged = before is None
        if damaged:
            try:
                before = _entries(p.with_name(PREV).read_bytes()) or {}
            except FileNotFoundError:
                before = {}
            stamp = f"{datetime.now().strftime('%Y%m%d-%H%M%S')}-{os.getpid()}"
            tmp = p.with_name(f".{p.stem}.damaged-{stamp}.tmp")
            try:
                tmp.write_bytes(was)
                for i in range(1, 100):
                    if this_computer.rename_new(tmp, p.with_name(f"{p.stem}.damaged-{stamp}{'' if i == 1 else f'-{i}'}{p.suffix}")):
                        break
                else:
                    tmp.unlink()
            except BaseException:
                try:
                    tmp.unlink()
                except OSError:
                    pass
                raise
        after = json.loads(json.dumps(before))
        change(after)
        after = {k: e for k, e in ((k, _entry(e)) for k, e in after.items()) if e is not None}
        if after == before and not damaged:
            return False
        if was is not None and not damaged:
            prev = p.with_name(PREV)
            tmp = prev.with_name(f".{prev.name}.{os.getpid()}.tmp")
            try:
                tmp.write_bytes(was)
                this_computer.replace(tmp, prev)
            except BaseException:
                try:
                    tmp.unlink()
                except OSError:
                    pass
                raise
        arrange.write_whole(p, {"v": 1, "photos": {k: after[k] for k in sorted(after, key=int)}})
        return True


def text_of(entry):
    if not entry:
        return ""
    return " ".join(list(entry.get("tags") or []) + ([entry["words"]] if entry.get("words") else []))


def _home(kit, row):
    kit = Path(kit)
    member = row.get("kit")
    if not isinstance(member, str) or member == "":
        return kit, str(row["n"])
    if "/" in member or "\\" in member or "\x00" in member or member.startswith("."):
        return None
    d = kit.parent / member
    src = row.get("src")
    try:
        if type(src) is not int or src < 1 or d.is_symlink() or not (d / ".kit" / "kit.json").is_file():
            return None
    except OSError:
        return None
    return d, str(src)


def pointed(kit, row):
    try:
        home, theirs = _arrange().copy_home(kit, row)
        if not isinstance(theirs.get("kp"), str):
            return None
        import kit_points
        if not kit_points.is_pointing(home):
            return None
        pt = kit_points.load(home).get(theirs["kp"])
        return home, theirs, f"kp-{theirs['kp']}-{pt['size']}-{str(pt.get('head') or '')[:12]}" if pt is not None else ""
    except (OSError, KeyError, TypeError, ValueError):
        return None


def pointed_copy(kit, row):
    arrange = _arrange()
    p = pointed(kit, row)
    if p is None:
        return None
    try:
        return arrange.earlier_copy(p[0], p[1], arrange.SIZES["l"]) or arrange.earlier_copy(p[0], p[1], arrange.SIZES["s"])
    except (OSError, KeyError, TypeError, ValueError):
        return None


def _key_now(kit, row, src):
    p = pointed(kit, row)
    if p is not None:
        return p[2]
    try:
        return _arrange()._key(src) if src is not None else ""
    except OSError:
        return ""


def survey(kit):
    arrange = _arrange()
    kit = Path(kit)
    rec = _kit().load_rec(kit)
    stores = {}
    out = {"total": 0, "done": 0, "described": 0, "need": [], "nowords": [], "stale": [], "smile_only": set(), "kept": set()}
    smile_here = here()
    for row in arrange.sheet_rows(kit):
        home = _home(kit, row)
        if home is None:
            continue
        hk, num = home
        if str(hk) not in stores:
            stores[str(hk)] = read(hk)
        e = stores[str(hk)].get(num)
        src = arrange.photo_path(kit, rec, row)
        point = pointed(kit, row)
        if point is not None:
            key = point[2]
            out["total"] += 1
            if src is None and key:
                src = pointed_copy(kit, row)
                if src is not None:
                    out["kept"].add((str(hk), num))
            tagged = bool(e and e.get("tags_at")) and (not key or e.get("key") == key)
            smiled = tagged and (not smile_here or bool(e.get("smiles_at") or e.get("unread")))
            if smiled or (tagged and (src is None or not key)):
                out["done"] += 1
            elif src is not None and key:
                out["need"].append((row, src, key, hk, num))
                if tagged:
                    out["smile_only"].add((str(hk), num))
            if e and e.get("words"):
                out["described"] += 1
                if key and e.get("words_key") and e["words_key"] != key:
                    out["stale"].append(row["n"])
            else:
                out["nowords"].append(row["n"])
            continue
        key = None
        if src is not None:
            try:
                key = arrange._key(src)
            except OSError:
                key = None
        if key is None:
            if e and e.get("tags_at"):
                out["total"] += 1
                out["done"] += 1
                if e.get("words"):
                    out["described"] += 1
            continue
        out["total"] += 1
        if e and e.get("key") == key and e.get("tags_at"):
            if not smile_here or e.get("smiles_at") or e.get("unread"):
                out["done"] += 1
            else:
                out["need"].append((row, src, key, hk, num))
                out["smile_only"].add((str(hk), num))
        else:
            out["need"].append((row, src, key, hk, num))
        if e and e.get("words"):
            out["described"] += 1
            if e.get("words_key") and e["words_key"] != key:
                out["stale"].append(row["n"])
        else:
            out["nowords"].append(row["n"])
    return out


def _job_file(kit):
    return Path(kit) / ".kit" / JOB


def _job_read(kit):
    try:
        d = json.loads(_job_file(kit).read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _job_write(kit, **facts):
    try:
        _arrange().write_whole(_job_file(kit), dict(facts, at=time.time()))
    except OSError:
        pass


def _held_by_another(lock_file):
    try:
        f = open(lock_file, "ab")
    except OSError:
        return False
    try:
        got = this_computer.try_lock(f)
        if got:
            this_computer.unlock(f)
        return got is False
    finally:
        f.close()


def running(kit):
    kit = Path(kit)
    if not (kit / ".kit").is_dir():
        return False
    if _held_by_another(kit / ".kit" / JOB_LOCK):
        return True
    j = _job_read(kit)
    try:
        return j.get("state") == "starting" and time.time() - float(j.get("at") or 0) < STARTING_FOR
    except (TypeError, ValueError):
        return False


def state(kit):
    can = here()
    if running(kit):
        j = _job_read(kit)
        done, total = j.get("done"), j.get("total")
        if type(done) is int and type(total) is int and 0 <= done <= total:
            return {"done": done, "total": total, "running": True, "can": can, "described": 0}
        s = survey(kit)
        return {"done": s["done"], "total": s["total"], "running": True, "can": can, "described": s["described"]}
    s = survey(kit)
    return {"done": s["done"], "total": s["total"], "running": False, "can": can, "described": s["described"]}


def start(kit, done=0, total=0):
    kit = Path(kit)
    if running(kit):
        return False
    try:
        logs = HOME / "logs"
        logs.mkdir(parents=True, exist_ok=True)
        _job_write(kit, state="starting", done=done, total=total)
        with open(logs / "photo-words.log", "ab") as out:
            this_computer.popen_detached([sys.executable, str(HERE / "photo_words.py"), "job", str(kit)],
                                         stdin=subprocess.DEVNULL, stdout=out, stderr=out)
        return True
    except OSError:
        return False


def opened(kit):
    try:
        if not auto() or not here() or running(kit):
            return False
        s = survey(kit)
        if not s["need"]:
            return False
        return start(kit, s["done"], s["total"])
    except (Exception, SystemExit):
        return False


def run_job(kit):
    arrange = _arrange()
    kit = Path(kit)
    if not (kit / ".kit" / "kit.json").is_file():
        return 2
    try:
        mine = open(kit / ".kit" / JOB_LOCK, "ab")
    except OSError:
        return 2
    turn = None
    try:
        if this_computer.try_lock(mine) is False:
            return 0
        s = survey(kit)
        done, total = s["done"], s["total"]
        _job_write(kit, state="working", done=done, total=total, pid=os.getpid())
        if not s["need"] or not here():
            _job_write(kit, state="done", done=done, total=total)
            return 0
        try:
            HOME.mkdir(parents=True, exist_ok=True)
            turn = open(HOME / TURN, "ab")
        except OSError:
            turn = None
        end = time.time() + TURN_WAIT
        while turn is not None:
            got = this_computer.try_lock(turn)
            if got or got is None:
                break
            if time.time() > end:
                _job_write(kit, state="stopped", done=done, total=total)
                return 1
            time.sleep(0.5)
        rec = _kit().load_rec(kit)
        try:
            pause = float(os.environ.get(PAUSE) or 0)
        except ValueError:
            pause = 0.0
        need = s["need"]
        smile_only = s["smile_only"]
        kept = s["kept"]
        for i in range(0, len(need), BATCH):
            batch = need[i:i + BATCH]
            look, results = [], {}
            for j, (row, src, key, _hk, _num) in enumerate(batch):
                copy = None
                if (str(_hk), _num) in kept:
                    look.append((j, src, arrange.photo_name(row)))
                    continue
                try:
                    got = arrange.make_one(kit, row, arrange.SIZES["s"], src, rec)
                    if got == "later":
                        results[j] = "later"
                        continue
                    p = arrange.preview_file(kit, row, arrange.SIZES["s"], src)
                    copy = p if p.is_file() else None
                except OSError:
                    copy = None
                if copy is None and pointed(kit, row) is not None and arrange.photo_path(kit, rec, row) is None:
                    copy = pointed_copy(kit, row)
                    if copy is None:
                        results[j] = "later"
                        continue
                if copy is None:
                    results[j] = "later" if (str(_hk), _num) in smile_only else None
                else:
                    look.append((j, copy, src.name))
            smiled = {}
            if look:
                fresh = [x for x in look if (str(batch[x[0]][3]), batch[x[0]][4]) not in smile_only]
                got = classify([(p, name) for _j, p, name in fresh])
                if got is None:
                    _job_write(kit, state="stopped", done=done, total=total)
                    return 1
                sm = smiles([(p, name) for _j, p, name in look])
                if sm is not None:
                    smiled = {j: n for (j, _p, _name), n in zip(look, sm)}
                for (j, _p, _name), tags in zip(fresh, got):
                    results[j] = with_smiles(tags, smiled.get(j))
                for j, _p, _name in look:
                    if (str(batch[j][3]), batch[j][4]) in smile_only:
                        results[j] = ("smile", smiled[j]) if j in smiled else "later"
            by_home = {}
            for j, (row, _src, key, hk, num) in enumerate(batch):
                if results.get(j, "later") == "later":
                    continue
                by_home.setdefault(str(hk), (hk, []))[1].append((num, key, results[j]))
            at = now_iso()
            for hk, found in by_home.values():
                def change(photos, found=found, smiled_now=bool(smiled)):
                    for num, key, tags in found:
                        e = dict(photos.get(num) or {})
                        if isinstance(tags, tuple):
                            n = tags[1]
                            if isinstance(n, int) and n > 0 and isinstance(e.get("tags"), list) and SMILE_TAG not in e["tags"]:
                                e["tags"] = [SMILE_TAG] + e["tags"]
                            e["smiles_at"] = at
                            photos[num] = e
                            continue
                        e.update(key=key, tags=tags or [], tags_by="mac", tags_at=at)
                        e.pop("unread", None)
                        e.pop("smiles_at", None)
                        if smiled_now:
                            e["smiles_at"] = at
                        if tags is None:
                            e["unread"] = True
                        photos[num] = e
                try:
                    update(hk, change)
                except (OSError, arrange.Busy):
                    pass
            done = min(total, done + sum(1 for j in range(len(batch)) if results.get(j, "later") != "later"))
            _job_write(kit, state="working", done=done, total=total, pid=os.getpid())
            if pause:
                time.sleep(pause)
        s = survey(kit)
        _job_write(kit, state="done", done=s["done"], total=s["total"])
        return 0
    finally:
        for f in (turn, mine):
            if f is not None:
                try:
                    this_computer.unlock(f)
                except (OSError, ValueError):
                    pass
                f.close()


CSS = """
.pw{max-width:760px;margin:0 0 1.1rem}
.pw [hidden]{display:none!important}
.pw .getting{font-size:13.5px;color:var(--ink-2);margin:0;display:flex;align-items:center;gap:.5rem}
.pw .getting::before{content:'';width:8px;height:8px;border-radius:50%;background:var(--coral,#D4643F);flex:none;animation:pwb 1.2s ease-in-out infinite}
@keyframes pwb{0%,100%{opacity:.25}50%{opacity:1}}
@media (prefers-reduced-motion:reduce){.pw .getting::before{animation:none}}
.pw .more p{font-size:13px;color:var(--ink-2);margin:0 0 .35rem}
.pw .copyrow{display:flex;flex-wrap:wrap;align-items:center;gap:.5rem}
.pw .copyrow code{font:500 13px/1.3 var(--sans);background:#fff;border:1px solid var(--line);border-radius:8px;padding:.4rem .65rem;user-select:all}
.pw .copyrow .went{margin:0;min-height:0}
"""

SCRIPT = r"""
(function(){
  var box = document.getElementById('pw'); if (!box) return;
  var W = JSON.parse(document.getElementById('pw-words').textContent);
  var kit = document.body.getAttribute('data-kit');
  var getting = document.getElementById('pwGetting'), more = document.getElementById('pwMore'), went = document.getElementById('pwWent');
  var timer = null;
  function show(s){
    if (s && s.running && s.total > 0){
      getting.textContent = W.getting.replace('{done}', s.done).replace('{total}', s.total);
      getting.hidden = false; more.hidden = true; return;
    }
    getting.hidden = true; getting.textContent = '';
    var ready = s && s.total > 0 && s.described < s.total && (!s.can || s.done >= s.total);
    more.hidden = !ready || more.hasAttribute('data-off');
  }
  function ask(){
    fetch('/photo-words-state?kit=' + encodeURIComponent(kit), {cache: 'no-store'}).then(function(r){ return r.ok ? r.json() : null; }).then(function(s){
      if (!s || !s.ok){ show(null); return; }
      show(s);
      if (s.running) timer = setTimeout(ask, 1500);
    }).catch(function(){ show(null); });
  }
  document.getElementById('pwCopy').addEventListener('click', function(){
    var text = document.getElementById('pwLine').textContent, ok = false;
    try {
      var t = document.createElement('textarea'); t.value = text; t.setAttribute('readonly', ''); t.style.position = 'fixed'; t.style.opacity = '0';
      document.body.appendChild(t); t.select(); ok = document.execCommand('copy'); document.body.removeChild(t);
    } catch (e) { ok = false; }
    if (ok) { went.textContent = W.copied; return; }
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text).then(function(){ went.textContent = W.copied; }, function(){ went.textContent = W.not_copied; });
    else went.textContent = W.not_copied;
  });
  ask();
})();
"""


def page_parts(kit, rec):
    import html as html_mod
    vault = isinstance(rec, dict) and rec.get("vault") is True
    name = str(rec.get("name") or Path(kit).name) if isinstance(rec, dict) else Path(kit).name
    line = OUR_WORDS["line_vault"] if vault else OUR_WORDS["line"].format(shoot=name)
    more = OUR_WORDS["more"] if here() else this_computer.NO_TAGS_PC
    words = {"getting": WORDS["getting"], "copied": OUR_WORDS["copied"], "not_copied": OUR_WORDS["not_copied"]}
    hid = "" if MORE_ON_PAGE else " data-off='1'"
    markup = ("<div class='pw' id='pw'><p class='getting' id='pwGetting' role='status' hidden></p>"
              f"<div class='more' id='pwMore' hidden{hid}><p>{html_mod.escape(more)}</p>"
              f"<div class='copyrow'><code id='pwLine'>{html_mod.escape(line)}</code>"
              f"<button class='go small' type='button' id='pwCopy'>{html_mod.escape(OUR_WORDS['copy'])}</button>"
              "<span class='went' id='pwWent' role='status'></span></div></div></div>")
    tail = ("<script type='application/json' id='pw-words'>"
            + json.dumps(words, ensure_ascii=True).replace("<", "\\u003c") + f"</script><script>{SCRIPT}</script>")
    return markup, CSS, tail


def _answer(handler, obj, code=200):
    body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
    try:
        handler.send_response(code)
        handler.send_header("Content-Type", "application/json; charset=utf-8")
        handler.send_header("Content-Length", str(len(body)))
        handler.send_header("Cache-Control", "no-store")
        handler.send_header("X-Content-Type-Options", "nosniff")
        handler.end_headers()
        handler.wfile.write(body)
    except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
        pass


def handle_get(handler, path, query):
    try:
        arrange = _arrange()
        if not arrange.our_host(handler) or (handler.headers.get("Sec-Fetch-Site") or "").strip().lower() == "cross-site":
            return _answer(handler, {"ok": False}, 403)
        try:
            q = parse_qs(query or "", keep_blank_values=True)
        except ValueError:
            return _answer(handler, {"ok": False}, 404)
        names = q.get("kit") or []
        kit = arrange.kit_by_name(names[0]) if len(names) == 1 else None
        if path != "/photo-words-state" or kit is None or set(q) - {"kit"}:
            return _answer(handler, {"ok": False}, 404)
        return _answer(handler, dict(state(kit), ok=True))
    except (Exception, SystemExit) as e:
        try:
            print(f"photo_words: GET {path} failed: {e.__class__.__name__}: {str(e)[:200]}", flush=True)
        except (BrokenPipeError, OSError):
            pass
        try:
            _answer(handler, {"ok": False}, 500)
        except (Exception, SystemExit):
            pass


def spans(nums):
    nums = sorted(set(nums))
    out, i = [], 0
    while i < len(nums):
        j = i
        while j + 1 < len(nums) and nums[j + 1] == nums[j] + 1:
            j += 1
        out.append(str(nums[i]) if j == i else f"{nums[i]} to {nums[j]}" if j > i + 1 else f"{nums[i]}, {nums[j]}")
        i = j + 1
    return ", ".join(out)


def _s(n, one="photo", many="photos"):
    return f"{n:,} {one if n == 1 else many}"


def _own_rows(kit):
    own, others = [], {}
    for row in _arrange().sheet_rows(kit):
        member = row.get("kit")
        if isinstance(member, str) and member != "":
            others.setdefault(member, []).append(row)
        else:
            own.append(row)
    return own, others


def check_words(d, own, others=None):
    others = others or {}
    if not isinstance(d, dict) or not isinstance(d.get("photos"), dict) or not d["photos"] or set(d) - {"photos"}:
        raise Wrong('the file needs {"photos": {"<photo number>": {"words": "..."}}}, one short description for each photo.')
    if len(d["photos"]) > FILE_MOST:
        raise Wrong(f"that's more than {FILE_MOST:,} photos in one file.")
    known = {row["n"] for row in own}
    elsewhere = {row["n"]: (member, row.get("src")) for member, rows in others.items() for row in rows}
    out = {}
    for k, w in d["photos"].items():
        if not isinstance(k, str) or not re.fullmatch(r"[1-9][0-9]{0,6}", k):
            raise Wrong(f"\"{str(k)[:40]}\" isn't a photo number (they are the numbers on the sheet, like 12).")
        n = int(k)
        if n in elsewhere:
            member, src = elsewhere[n]
            raise Wrong(f"photo {n} is in the post kit \"{member}\" (its number there is {src}): describe it there, "
                        f"with photo_words.py sheets \"{member}\".")
        if n not in known:
            raise Wrong(f"there is no photo numbered {n} on this kit's list. Run sheets again and use the numbers it shows.")
        if not isinstance(w, dict):
            raise Wrong(f"photo {n} needs {{\"words\": \"...\"}}.")
        if set(w) - {"words"}:
            raise Wrong(f"photo {n} has a field I don't know ({', '.join(sorted(set(w) - {'words'}))[:60]}). Each photo takes \"words\" only.")
        words = w.get("words")
        if not isinstance(words, str) or not words.strip():
            raise Wrong(f"photo {n} needs its words: one short plain line of what is in it.")
        if "\n" in words.strip() or "\r" in words.strip():
            raise Wrong(f"the words for photo {n} run over more than one line: one short line.")
        words = " ".join(words.split())
        if "/" in words or "\\" in words or any(ord(c) < 32 or ord(c) == 127 for c in words):
            raise Wrong(f"the words for photo {n} have a slash or a mark that isn't plain words. Plain words only, never a file's name or place.")
        if len(words) > WORDS_MAX:
            raise Wrong(f"the words for photo {n} are longer than {WORDS_MAX} letters ({len(words)}): keep it to one short line.")
        out[k] = words
    return out


def describe(kit, file):
    arrange = _arrange()
    try:
        d = json.loads(Path(file).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as e:
        return 2, [f"STOP: couldn't read the file ({e.__class__.__name__}). Nothing was saved."]
    own, others = _own_rows(kit)
    try:
        words = check_words(d, own, others)
    except Wrong as e:
        return 2, [f"STOP: {e} Nothing was saved."]
    rec = _kit().load_rec(kit)
    keys = {}
    for row in own:
        if str(row["n"]) in words:
            keys[str(row["n"])] = _key_now(kit, row, arrange.photo_path(kit, rec, row))
    at = now_iso()
    changed = []

    def change(photos):
        for k, text in words.items():
            e = dict(photos.get(k) or {})
            key = keys.get(k) or e.get("key") or ""
            if e.get("words") == text and (not keys.get(k) or e.get("words_key") == keys[k]):
                continue
            if e.get("words") and str(e.get("words_by") or "assistant") != "assistant":
                continue
            if not e.get("key"):
                e["key"] = key
            e.update(words=text, words_by="assistant", words_at=at, words_key=key)
            photos[k] = e
            changed.append(int(k))
    try:
        wrote = update(kit, change)
    except arrange.Busy:
        return 2, ["STOP: this kit's photo words are being written right now. Try again in a moment. Nothing was saved."]
    except OSError as e:
        return 2, [f"STOP: couldn't save ({e.__class__.__name__}). Is the drive plugged in? Nothing was saved."]
    if not wrote:
        return 0, [f"Every one of these {_s(len(words), 'description', 'descriptions')} was already saved. Nothing was written."]
    same = len(words) - len(changed)
    return 0, [f"Saved {_s(len(changed), 'description', 'descriptions')}" + (f" ({same} already the same)" if same else "")
               + ". No photo was touched or renamed. Search finds them now."]


NOTES = "shoot-notes.json"
NOTES_PREV = "shoot-notes.prev.json"
NOTES_LOCK = "shoot-notes.lock"
ABOUT_WORDS = (60, 230)
ABOUT_MAX = 1600
BEST_SHARE = 0.25


def notes_path(kit):
    return Path(kit) / ".kit" / NOTES


def read_notes(kit):
    try:
        d = json.loads(notes_path(kit).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(d, dict):
        return {}
    out = {}
    if isinstance(d.get("about"), str) and d["about"].strip():
        out.update(about=d["about"], about_by=str(d.get("about_by") or "assistant"), about_at=str(d.get("about_at") or ""))
    if isinstance(d.get("best"), list) and d["best"] and all(type(n) is int for n in d["best"]):
        out.update(best=list(d["best"]), best_at=str(d.get("best_at") or ""))
    if d.get("closer_at"):
        out.update(twins=[list(t) for t in d.get("twins") or [] if isinstance(t, list) and len(t) == 2],
                   blinks=[n for n in d.get("blinks") or [] if type(n) is int], closer_at=str(d["closer_at"]))
    return out


def _plain(text, what):
    if "/" in text or "\\" in text or any(ord(c) < 32 or ord(c) == 127 for c in text):
        raise Wrong(f"{what} has a slash or a mark that isn't plain words. Plain words only, never a file's name or place.")
    return text


def check_notes(d, own, others=None, need_about=True):
    others = others or {}
    if not isinstance(d, dict) or not d or set(d) - {"about", "best", "photos", "twins", "blinks"}:
        raise Wrong('the file needs {"about": "a short paragraph about the shoot", "best": [12, 30, 41], '
                    '"photos": {"<photo number>": {"words": "..."}}}, and after a closer look "twins": [[12, 11]] '
                    'and "blinks": [23], and nothing else.')
    about = d.get("about")
    if about is None or (isinstance(about, str) and not about.strip()):
        if need_about:
            raise Wrong("the shoot needs its paragraph (\"about\"): about 100 to 150 words on the whole shoot.")
        about = None
    else:
        if not isinstance(about, str):
            raise Wrong("\"about\" is the shoot's paragraph, in words.")
        if re.search(r"\n\s*\n", about.strip()):
            raise Wrong("\"about\" is one short paragraph, not several.")
        about = " ".join(about.split())
        _plain(about, "the shoot's paragraph")
        n = len(about.split())
        if not ABOUT_WORDS[0] <= n <= ABOUT_WORDS[1] or len(about) > ABOUT_MAX:
            raise Wrong(f"the shoot's paragraph is {n} words; keep it to about 100 to 150 (the sets, the moments, the light, "
                        "the people, the details, what changes through it).")
    known = {row["n"] for row in own}
    elsewhere = {row["n"]: (member, row.get("src")) for member, rows in others.items() for row in rows}
    best = d.get("best")
    if best is None:
        if need_about:
            raise Wrong("the shoot needs its best frames (\"best\"): the strongest photos' numbers, about the top 10 to 15%.")
    else:
        if not isinstance(best, list) or not best:
            raise Wrong("\"best\" is a list of the strongest photos' numbers, like [12, 30, 41].")
        out = []
        for b in best:
            if isinstance(b, str) and re.fullmatch(r"[1-9][0-9]{0,6}", b.strip()):
                b = int(b.strip())
            if type(b) is not int:
                raise Wrong(f"\"{str(b)[:40]}\" in best isn't a photo number (the numbers on the sheet, like 12).")
            if b in elsewhere:
                member, src = elsewhere[b]
                raise Wrong(f"photo {b} is in the post kit \"{member}\" (its number there is {src}): mark it best there.")
            if b not in known:
                raise Wrong(f"there is no photo numbered {b} on this kit's list. Run sheets again and use the numbers it shows.")
            if b in out:
                raise Wrong(f"photo {b} is in best twice.")
            out.append(b)
        most = max(3, -(-int(len(known) * BEST_SHARE * 100) // 100))
        if len(out) > most:
            raise Wrong(f"{len(out)} best frames out of {_s(len(known))}: the best are about the top 10 to 15% "
                        f"(here about {max(1, round(len(known) * 0.1))} to {max(1, round(len(known) * 0.15))}), never more than {most}.")
        best = out
    words = {}
    if d.get("photos") not in (None, {}):
        words = check_words({"photos": d["photos"]}, own, others)
    closer = None
    if "twins" in d or "blinks" in d:
        tw, bl = d.get("twins") or [], d.get("blinks") or []
        if not isinstance(tw, list) or not all(isinstance(t, list) and len(t) == 2 and all(type(n) is int for n in t) and t[0] != t[1] for t in tw):
            raise Wrong("\"twins\" is a list of pairs, the one to keep first: [[12, 11], [42, 41]].")
        if not isinstance(bl, list) or not all(type(n) is int for n in bl):
            raise Wrong("\"blinks\" is a list of photo numbers caught mid-blink: [23, 40].")
        for n in [n for t in tw for n in t] + bl:
            if n not in known:
                raise Wrong(f"there is no photo numbered {n} on this kit's list (in twins or blinks).")
        closer = {"twins": tw, "blinks": sorted(set(bl))}
    return about, best, words, closer


def save_notes(kit, file, again=False):
    arrange = _arrange()
    kit = Path(kit)
    try:
        d = json.loads(Path(file).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as e:
        return 2, [f"STOP: couldn't read the file ({e.__class__.__name__}). Nothing was saved."]
    own, others = _own_rows(kit)
    if not own:
        return 2, ["STOP: this shoot's photos aren't numbered yet (kit.py sheet first). Nothing was saved."]
    notes = read_notes(kit)
    need = not (notes.get("about") and notes.get("best"))
    try:
        about, best, words, closer = check_notes(d, own, others, need_about=need or again)
    except Wrong as e:
        return 2, [f"STOP: {e} Nothing was saved."]
    try:
        cur = _entries(store_path(kit).read_bytes()) or {}
    except FileNotFoundError:
        cur = {}
    except OSError as e:
        return 2, [f"STOP: couldn't read this shoot's photo lines ({e.__class__.__name__}). Nothing was saved."]
    have = {k for k, e in cur.items() if e.get("words")}
    left = [row["n"] for row in own if str(row["n"]) not in have and str(row["n"]) not in words]
    if left:
        return 2, [f"STOP: every photo of the shoot needs its line, and {_s(len(left))} still {'has' if len(left) == 1 else 'have'} "
                   f"none ({spans(left)}). Add them to \"photos\". Nothing was saved."]
    rec = _kit().load_rec(kit)
    keys = {}
    for row in own:
        k = str(row["n"])
        if k in words and k not in have:
            keys[k] = _key_now(kit, row, arrange.photo_path(kit, rec, row))
    at = now_iso()
    added, kept = [], [k for k in words if k in have]

    def change(photos):
        added[:] = []
        for k, text in words.items():
            e = dict(photos.get(k) or {})
            if e.get("words"):
                continue
            key = keys.get(k) or e.get("key") or ""
            if not e.get("key"):
                e["key"] = key
            e.update(words=text, words_by="assistant", words_at=at, words_key=key)
            photos[k] = e
            added.append(int(k))
    try:
        if any(k not in have for k in words):
            update(kit, change)
    except arrange.Busy:
        return 2, ["STOP: this shoot's photo lines are being written right now. Try again in a moment. Nothing was saved."]
    except OSError as e:
        return 2, [f"STOP: couldn't save ({e.__class__.__name__}). Is the drive plugged in? Nothing was saved."]
    said = []
    try:
        with arrange.locked(kit / ".kit" / NOTES_LOCK):
            p = notes_path(kit)
            try:
                was = p.read_bytes()
            except FileNotFoundError:
                was = None
            try:
                old = json.loads(was.decode("utf-8")) if was is not None else {}
                if not isinstance(old, dict):
                    raise ValueError
            except (ValueError, UnicodeDecodeError):
                return 2, [f"STOP: this shoot's notes file can't be read as it is; nothing was changed in it."
                           + (f" ({_s(len(added), 'photo line', 'photo lines')} were saved.)" if added else "")]
            new = dict(old)
            mine = str(old.get("about_by") or "assistant") == "assistant"
            if about and (not old.get("about") or (again and mine)):
                if old.get("about") != about:
                    new.update(about=about, about_by="assistant", about_at=at)
                    said.append("its paragraph")
            elif about and old.get("about") and old.get("about") != about:
                said.append("KEPT: the paragraph already saved" + ("" if mine else " (the photographer's own)"))
            if best and (not old.get("best") or (again and mine)):
                if old.get("best") != best:
                    new.update(best=best, best_at=at)
                    said.append(f"{_s(len(best), 'best frame', 'best frames')}")
            elif best and old.get("best") and old.get("best") != best:
                said.append("KEPT: the best frames already saved")
            if closer is not None and (not old.get("closer_at") or (again and mine)):
                if (old.get("twins"), old.get("blinks")) != (closer["twins"], closer["blinks"]) or not old.get("closer_at"):
                    new.update(closer, closer_at=at)
                    said.append("what the closer look saw (" + _s(len(closer["twins"]), "twin", "twins") + ", "
                                + _s(len(closer["blinks"]), "blink", "blinks") + ")")
            elif closer is not None and (old.get("twins"), old.get("blinks")) != (closer["twins"], closer["blinks"]):
                said.append("KEPT: the closer look already saved")
            if new != old:
                new["v"] = 1
                if was is not None:
                    prev = p.with_name(NOTES_PREV)
                    tmp = prev.with_name(f".{prev.name}.{os.getpid()}.tmp")
                    tmp.write_bytes(was)
                    this_computer.replace(tmp, prev)
                arrange.write_whole(p, {k: new[k] for k in ("v", "about", "about_by", "about_at", "best", "best_at", "twins", "blinks", "closer_at") if k in new})
    except arrange.Busy:
        return 2, ["STOP: this shoot's notes are being written right now. Try again in a moment."
                   + (f" ({_s(len(added), 'photo line', 'photo lines')} were saved.)" if added else "")]
    except OSError as e:
        return 2, [f"STOP: couldn't save the shoot's notes ({e.__class__.__name__})."
                   + (f" ({_s(len(added), 'photo line', 'photo lines')} were saved.)" if added else "")]
    wrote = [x for x in said if not x.startswith("KEPT")]
    lines = []
    if added or wrote:
        lines.append("Saved " + ", ".join(([_s(len(added), 'photo line', 'photo lines')] if added else []) + wrote)
                     + " for this shoot. " + ("Its one photo has" if len(own) == 1 else f"Every one of its {_s(len(own))} has") + " a line now. No photo was touched or renamed.")
    else:
        lines.append("This shoot already has all of these notes. Nothing was written.")
    if kept:
        lines.append(f"Kept {_s(len(kept), 'line', 'lines')} already saved for photo{'s' if len(kept) != 1 else ''} {spans([int(k) for k in kept])} (never replaced).")
    lines += [x for x in said if x.startswith("KEPT")]
    return 0, lines


def smiles_again(kit):
    arrange = _arrange()
    rec = _kit().load_rec(kit)
    todo = []
    for row in arrange.sheet_rows(kit):
        home = _home(kit, row)
        src = arrange.photo_path(kit, rec, row)
        if home is not None and src is None:
            small = pointed_copy(kit, row)
            if small is not None:
                todo.append((home, small, arrange.photo_name(row)))
        if home is None or src is None:
            continue
        try:
            arrange.make_one(kit, row, arrange.SIZES["s"], src, rec)
            p = arrange.preview_file(kit, row, arrange.SIZES["s"], src)
        except OSError:
            continue
        if p.is_file():
            todo.append((home, p, src.name))
    lines = [f"{len(todo):,} photos to look at"]
    hits, looked = {}, {}
    for i in range(0, len(todo), SMILE_BATCH):
        part = todo[i:i + SMILE_BATCH]
        got = smiles([(p, name) for _h, p, name in part])
        if got is None:
            lines.append("This computer didn't answer; stopped part way. Run it again.")
            return 1, lines
        for (home, _p, _n), n in zip(part, got):
            if isinstance(n, int) and n >= 0:
                looked.setdefault(str(home[0]), set()).add(str(home[1]))
            if isinstance(n, int) and n > 0:
                hits.setdefault(str(home[0]), set()).add(str(home[1]))
    total = 0
    at = now_iso()
    for hk in sorted(set(hits) | set(looked)):
        nums = hits.get(hk, set())
        seen = looked.get(hk, set())
        added = []
        def change(photos, nums=nums, seen=seen, added=added):
            added[:] = []
            for k in nums:
                e = photos.get(k)
                if e and isinstance(e.get("tags"), list) and e.get("tags_at") and SMILE_TAG not in e["tags"]:
                    e["tags"].insert(0, SMILE_TAG)
                    added.append(k)
            for k in seen:
                e = photos.get(k)
                if e and e.get("tags_at") and not e.get("smiles_at"):
                    e["smiles_at"] = at
        try:
            update(hk, change)
        except (OSError, arrange.Busy):
            lines.append(f"{Path(hk).name}: busy or away; its photos are tried next time")
            continue
        total += len(added)
    lines.append(f"Done: {total:,} photos tagged smiling.")
    return 0, lines


NOTHING_YET = "Nothing to describe: there is no library yet (no Assistant folder, or Your library hasn't been opened)."


def status_lines(kit):
    kit = Path(kit)
    rec = _kit().load_rec(kit)
    s = survey(kit)
    lines = []
    if isinstance(rec, dict) and rec.get("vault") is True:
        own, others = _own_rows(kit)
        own_n = {r["n"] for r in own}
        missing_own = [n for n in s["nowords"] if n in own_n]
        todo = []
        for member in sorted(others):
            ns = {r["n"] for r in others[member]}
            miss = [n for n in s["nowords"] if n in ns]
            if miss:
                todo.append((member, len(miss), len(ns)))
        total = len(missing_own) + sum(m for _, m, _ in todo)
        lines.append(f"In the vault: {_s(s['total'])}, {total:,} with no description yet"
                     + (f", in {_s(len(todo), 'post kit', 'post kits')}" + (" and the vault's own photos" if missing_own else "") if todo else "") + ".")
        for member, miss, n in todo:
            lines.append(f"  {member}: {miss:,} of {_s(n)} with no description  ->  photo_words.py sheets \"{member}\"")
        if missing_own:
            lines.append(f"  Added to the vault itself: {_s(len(missing_own))} with no description (numbers {spans(missing_own)})"
                         f"  ->  photo_words.py sheets \"{kit.name}\"")
        if total > ASK_ABOVE:
            lines.append(f"That is more than {ASK_ABOVE}: say how many, and ask before describing them all.")
    else:
        lines.append(f"{_s(s['total'])} on the list, {len(s['nowords']):,} with no description yet"
                     + (f" (numbers {spans(s['nowords'])})" if s["nowords"] else "") + ".")
    if s["stale"]:
        lines.append(f"Described before the photo was exported again (worth another look): {spans(s['stale'])}.")
    if not here():
        lines.append("NOTE: " + this_computer.NO_TAGS_PC.split(" To have them described")[0])
    elif s["need"]:
        lines.append(f"This computer's own tags: {s['done']:,} of {s['total']:,} photos done so far.")
    return lines


def main():
    this_computer.utf8_output()
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("status", "sheets", "state", "tag", "smiles"):
        sub.add_parser(name).add_argument("words")
    de = sub.add_parser("describe")
    de.add_argument("words")
    de.add_argument("--file", required=True)
    no = sub.add_parser("notes")
    no.add_argument("words")
    no.add_argument("--file", required=True)
    no.add_argument("--again", action="store_true")
    sub.add_parser("job").add_argument("kit")
    a = ap.parse_args()
    if a.cmd == "job":
        try:
            return run_job(Path(a.kit))
        except (Exception, SystemExit) as e:
            say(f"{now_iso()} photo words job stopped: {e.__class__.__name__}: {str(e)[:200]}")
            _job_write(Path(a.kit), state="stopped", done=0, total=0)
            return 1
    try:
        import fresh
        fresh.announce()
    except Exception:
        pass
    kit_mod = _kit()
    if a.cmd == "status" and " ".join(str(a.words).split()).casefold() in ("my vault", "your library", "my library", "library"):
        try:
            import posts
            import vault
            v = vault.find() if posts.home() is not None else None
        except (Exception, SystemExit):
            v = None
        if v is None:
            say(NOTHING_YET)
            return 0
        a.words = v.name
    kit = kit_mod.find_kit(a.words)
    if a.cmd == "state":
        say(json.dumps(state(kit)))
        return 0
    if a.cmd == "tag":
        if not here():
            say("NOTE: " + this_computer.NO_TAGS_PC.split(" To have them described")[0])
            return 3
        code = run_job(kit)
        s = survey(kit)
        say(f"This computer's own tags: {s['done']:,} of {_s(s['total'])} done." + ("" if code == 0 else " It stopped part way; run it again."))
        return code
    if a.cmd == "status":
        for line in status_lines(kit):
            say(line)
        return 0
    if a.cmd == "smiles":
        if not here():
            say("NOTE: " + this_computer.NO_TAGS_PC.split(" To have them described")[0])
            return 3
        code, lines = smiles_again(kit)
        for line in lines:
            say(line)
        return code
    if a.cmd == "sheets":
        code = kit_mod.sheet(kit)
        if code != 0:
            return code
        for line in status_lines(kit):
            say(line)
        say("Describe from the sheets, never photo by photo. Then save them with:  photo_words.py describe \""
            + kit.name + "\" --file words.json   ({\"photos\": {\"12\": {\"words\": \"...\"}}}, one plain line each, up to "
            + str(WORDS_MAX) + " letters)")
        return 0
    if a.cmd == "notes":
        code, lines = save_notes(kit, a.file, again=a.again)
        for line in lines:
            say(line)
        return code
    if a.cmd == "describe":
        code, lines = describe(kit, a.file)
        for line in lines:
            say(line)
        return code
    return 2


if __name__ == "__main__":
    sys.exit(main())
