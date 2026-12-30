#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""
import argparse
import contextlib
import copy
import hashlib
import json
import os
import re
import subprocess
import sys
import threading
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import this_computer

MINUTES = 15
DEFAULT_TIME = "18:00"
TIMEOUT = 120
TIME = re.compile(r"([01]\d|2[0-3]):[0-5]\d")
DAY = re.compile(r"\d{4}-\d{2}-\d{2}")
FIELDS = ("event_uid", "event_sig", "event_cal")
PIECE_KEYS = ("id", "shoot_name", "kind", "status", "date", "cover", "kit", "n", "remind_on", "remind_time", "away") + FIELDS
SKIP_CALENDARS = {"birthdays", "united states holidays", "us holidays", "holidays", "siri suggestions",
                  "scheduled reminders"}
HEX_NAME = re.compile(r"[0-9a-f]{24,}|[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}", re.I)
FILE_CALENDAR = "calendar file"
NO_CAPTION = "No caption yet. Write it on your words page in the post kit."
KIND_WORDS = {"reel": "reel", "carousel": "carousel", "single": "single post"}
AWAY = "away-"
WHY = {"kit": "its post kit isn't plugged in right now", "words": "its words couldn't be read just now"}
BACK = {"kit": "Plug its drive in and it will be made.", "words": "It will be tried again next time."}
PC_GAPS = (
    "Nothing is on your calendar until you open the calendar file and accept it in your calendar app, and again after every change.",
    "Your calendar app decides whether a changed file replaces the earlier event or adds a second one.",
    "Your calendar app may ignore the file that turns a reminder off; then delete that one event by hand.",
    "The alert may be dropped or swapped for your calendar app's own default: Google Calendar's import and Outlook are reported to do this, so the event can be there with no sound at its time.",
    "Google Calendar is a website: the file has to be imported there by hand (Settings, Import).",
    "A reminder deleted by hand may not come back from the same file (Google's import skips one it has seen).",
    "The Assistant cannot see your calendar, so it cannot tell whether a reminder is really there.",
)
_ONE_SYNC = threading.Lock()


class CalendarProblem(Exception):
    pass


STOPPED_HERE = "Something on this computer got in the way. Tell the Assistant and it'll sort it out."
PASSES = 3


def say(msg):
    try:
        print(msg, flush=True)
    except BrokenPipeError:
        pass
    except OSError as e:
        import errno
        if not (this_computer.WINDOWS and e.errno == errno.EINVAL):
            raise


def home():
    return Path(os.environ.get("STUDIO_HOME", Path.home() / ".studio"))


def notes_dir():
    return home() / "reminders"


def _write_whole(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    try:
        if isinstance(data, bytes):
            tmp.write_bytes(data)
        else:
            tmp.write_text(data, encoding="utf-8")
        this_computer.replace(tmp, path)
    except BaseException:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise


def _read_json(path, empty):
    try:
        got = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return empty
    return got if isinstance(got, type(empty)) else empty


def time_words(t):
    if not t or not TIME.fullmatch(str(t)):
        return ""
    h, m = (int(v) for v in t.split(":"))
    ap = "pm" if h >= 12 else "am"
    h12 = h % 12 or 12
    if h == 12 and m == 0:
        return "noon"
    return f"{h12}{':%02d' % m if m else ''} {ap}"


def day_words(iso):
    try:
        d = date.fromisoformat(str(iso))
    except ValueError:
        return str(iso or "")
    return this_computer.strftime(d, "%a, %b %-d")


def when_words(iso, t):
    return f"{day_words(iso)} at {time_words(t)}"


def piece_words(x):
    return f"{x.get('shoot_name') or 'your'} {KIND_WORDS.get(x.get('kind'), x.get('kind') or 'post')}" + (f" {x['n']}" if x.get("n") else "")


def title(piece):
    return f"Post your {piece_words(piece)} today"


def words_piece(piece):
    if piece.get("kind") == "reel":
        return "reel"
    if piece.get("kind") == "carousel" or str(piece.get("id") or "").endswith("-carousel"):
        return "carousel"
    return None


_REEL_LATER = re.compile(r"-reel-(v[1-9][0-9]{0,3})$")


def words_reel(piece):
    if piece.get("kind") != "reel":
        return None
    m = _REEL_LATER.search(str(piece.get("id") or ""))
    return m.group(1) if m else None


def first_slide(cover):
    nums = re.findall(r"\d+", Path(str(cover).replace("\\", "/")).stem)
    return bool(nums) and int(nums[-1]) == 1


def _clean(text):
    text = str(text or "").replace("\r\n", "\n").replace("\r", "\n")
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)


def picked_hook(w):
    hooks, picked = w.get("hooks"), w.get("picked")
    if not isinstance(hooks, list) or not isinstance(picked, list) or not picked:
        return ""
    i = picked[0]
    if isinstance(i, bool) or not isinstance(i, int) or not 0 <= i < len(hooks):
        return ""
    return _clean(hooks[i]).strip()


def notes(piece, words_record=None):
    lines = []
    if piece.get("kind") == "reel":
        if piece.get("cover"):
            lines += ["When you post, tap Edit cover and choose the photo you picked for your grid."]
    elif piece.get("kind") == "carousel" and piece.get("cover") and not first_slide(piece["cover"]):
        lines += ["Your grid photo isn't slide 1: move it to the front before you post."]
    return "\n".join(lines)


def signature(cal, day, t, ttl, nts):
    return hashlib.sha1(json.dumps([cal, day, t, ttl, nts]).encode("utf-8")).hexdigest()[:16]


class KitAway(Exception):
    pass


def words_for(piece):
    which = words_piece(piece)
    if not piece.get("kit") or not which:
        return {}
    kit = Path(piece["kit"])
    if not kit.is_dir():
        raise KitAway(str(kit))
    import words as words_mod
    try:
        return words_mod.read_of(words_mod.load(kit), which, words_reel(piece))
    except words_mod.Stop:
        return {}


def snapshot(p):
    r = p.get("remind") if isinstance(p.get("remind"), dict) else {}
    return {"remind": {"calendar": r.get("calendar"), "time": r.get("time")},
            "pieces": [copy.deepcopy({k: x[k] for k in PIECE_KEYS if k in x}) for x in p.get("pieces") or [] if isinstance(x, dict) and x.get("id")]}


def _time_of(x, cfg):
    for t in (x.get("remind_time"), cfg.get("time"), DEFAULT_TIME):
        if t and TIME.fullmatch(str(t)):
            return t
    return DEFAULT_TIME


def real_day(day):
    if not DAY.fullmatch(str(day or "")):
        return False
    try:
        date.fromisoformat(str(day))
    except ValueError:
        return False
    return True


def when_sig(cal, day, t, ttl):
    return signature(cal, day, t, ttl, "")[:11]


def wanted(p, need_calendar=True, words=None):
    words = words or (lambda x: {})
    cfg = p.get("remind") if isinstance(p.get("remind"), dict) else {}
    cal = cfg.get("calendar") if need_calendar else FILE_CALENDAR
    out = {}
    for x in p.get("pieces") or []:
        if not (x.get("remind_on") and x.get("status") == "green" and x.get("date") and cal):
            continue
        if not real_day(x["date"]):
            out[x["id"]] = {"skip": "date"}
            continue
        t = _time_of(x, cfg)
        ttl = title(x)
        try:
            nts, why = notes(x, words(x)), None
        except KitAway:
            why = "kit"
        except Exception:
            why = "words"
        if why:
            out[x["id"]] = {"away": True, "why": why, "cal": cal, "date": x["date"], "time": t, "title": ttl}
            continue
        out[x["id"]] = {"cal": cal, "date": x["date"], "time": t, "title": ttl, "notes": nts,
                        "sig": signature(cal, x["date"], t, ttl, nts)}
    return out


def plan(p, need_calendar=True, words=None, made=None, force=False):
    want = wanted(p, need_calendar, words)
    made = made or {}
    acts = []
    for x in p.get("pieces") or []:
        pid, w = x["id"], want.get(x["id"])
        if x.get("away"):
            continue
        uid, cal_was = x.get("event_uid"), x.get("event_cal")
        note = made.get(pid) if isinstance(made.get(pid), dict) else {}
        if not uid and note.get("uid"):
            uid, cal_was = note["uid"], note.get("cal")
            known = False
        else:
            known = True
        name = piece_words(x)
        if w and w.get("skip"):
            acts.append({"do": "leave", "id": pid, "name": name, "why": w["skip"], "made": bool(uid)})
            continue
        if w and w.get("away"):
            if not uid:
                acts.append({"do": "leave", "id": pid, "name": name, "why": w["why"], "made": False})
                continue
            at = cal_was or w["cal"]
            ws = when_sig(at, w["date"], w["time"], w["title"])
            in_step = (note.get("uid") == uid and note.get("when") == ws) or x.get("event_sig") == AWAY + ws
            if in_step and known and not force:
                acts.append({"do": "leave", "id": pid, "name": name, "why": w["why"], "made": True})
            else:
                acts.append({"do": "move", "id": pid, "name": name, "uid": uid, "cal": at, "date": w["date"],
                             "time": w["time"], "title": w["title"], "sig": AWAY + ws, "why": w["why"]})
            continue
        if w:
            if uid and cal_was and cal_was != w["cal"]:
                acts.append({"do": "remove", "id": pid, "name": name, "uid": uid, "cal": cal_was, "then": "make"})
                uid = None
            if not uid:
                acts.append(dict(w, do="make", id=pid, name=name, uid=""))
            elif force or not known or w["sig"] != x.get("event_sig"):
                acts.append(dict(w, do="update", id=pid, name=name, uid=uid))
        elif uid and x.get("status") != "posted":
            acts.append({"do": "remove", "id": pid, "name": name, "uid": uid,
                         "cal": cal_was or (p.get("remind") or {}).get("calendar") or ""})
    return acts


MAC_SET = r'''
on run argv
  set {calName, uidIn, y, mo, dd, hh, mi, mins, ttl, nts, keepNotes} to argv
  set d to current date
  set day of d to 1
  set year of d to (y as integer)
  set month of d to (mo as integer)
  set day of d to (dd as integer)
  set hours of d to (hh as integer)
  set minutes of d to (mi as integer)
  set seconds of d to 0
  set dEnd to d + (mins as integer) * minutes
  tell application "Calendar"
    set c to first calendar whose name is calName
    set e to missing value
    if uidIn is not "" then
      set found to (every event of c whose uid is uidIn)
      if (count of found) > 0 then set e to item 1 of found
    end if
    if e is missing value then
      if keepNotes is "keep" then return ""
      set e to make new event at end of events of c with properties {summary:ttl, start date:d, end date:dEnd, description:nts}
      make new display alarm at end of display alarms of e with properties {trigger interval:0}
    else
      if d > (end date of e) then
        set end date of e to dEnd
        set start date of e to d
      else
        set start date of e to d
        set end date of e to dEnd
      end if
      set summary of e to ttl
      if keepNotes is not "keep" then set description of e to nts
    end if
    return uid of e
  end tell
end run
'''
MAC_REMOVE = r'''
on run argv
  set {calName, uidIn} to argv
  if uidIn is "" then return "gone"
  tell application "Calendar"
    if not (exists calendar calName) then return "gone"
    set es to (every event of calendar calName whose uid is uidIn)
    if (count of es) is 0 then return "gone"
    repeat with e in es
      delete e
    end repeat
  end tell
  return "removed"
end run
'''
MAC_LIST_MARK = "----writable----"
MAC_LIST = r'''
tell application "Calendar"
  set ns to name of every calendar
  set ws to writable of every calendar
end tell
set out to ""
repeat with n in ns
  set out to out & (n as text) & linefeed
end repeat
set out to out & "----writable----" & linefeed
repeat with w in ws
  set out to out & (w as text) & linefeed
end repeat
return out
'''


def pair_calendars(text):
    rows = [r.strip() for r in str(text).replace("\r", "\n").split("\n")]
    if MAC_LIST_MARK not in rows:
        raise CalendarProblem("Calendar's answer couldn't be read.")
    cut = rows.index(MAC_LIST_MARK)
    names, writable = rows[:cut], [r for r in rows[cut + 1:] if r]
    while names and not names[-1]:
        names.pop()
    if len(names) != len(writable):
        raise CalendarProblem("Calendar's answer couldn't be read.")
    out = []
    for n, w in zip(names, writable):
        if w.lower() != "true" or not n or n.lower() in SKIP_CALENDARS or HEX_NAME.fullmatch(n) or n in out:
            continue
        out.append(n)
    return out


def _problem_words(err):
    e = str(err or "").strip()
    low = e.lower()
    if "-1743" in e or "not authorized" in low or "not allowed" in low:
        return ("This Mac hasn't been allowed to use Calendar yet. Open System Settings, Privacy & Security, "
                "Automation, and turn on Calendar for the app you run the Assistant in.")
    if "-1712" in e or "timed out" in low:
        return "Calendar took too long to answer."
    if "-1728" in e or "can\u2019t get calendar" in low or "can't get calendar" in low or "can\u2019t get first calendar" in low or "can't get first calendar" in low:
        return "That calendar isn't in Calendar any more."
    if "-600" in e or "isn\u2019t running" in low or "isn't running" in low:
        return "Calendar wasn't open and couldn't be started."
    return ("Calendar said no: " + e[:160]) if e else "Calendar said no."


def _calendar_running():
    r = subprocess.run(["pgrep", "-x", "Calendar"], capture_output=True)
    return r.returncode == 0


def _osascript(script, args=(), timeout=TIMEOUT):
    if not this_computer.MAC:
        raise CalendarProblem("The Calendar app is on a Mac only.")
    try:
        if not _calendar_running():
            subprocess.run(["open", "-g", "-a", "Calendar"], capture_output=True, timeout=30)
            end = time.time() + 15
            while time.time() < end and not _calendar_running():
                time.sleep(0.5)
            time.sleep(3)
        r = subprocess.run(["osascript", "-", *[str(a) for a in args]], input=script, capture_output=True,
                           encoding="utf-8", errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        raise CalendarProblem("Calendar took too long to answer.")
    except OSError as e:
        sys.stderr.write(f"reminders: Calendar couldn't be asked ({type(e).__name__}: {e})\n")
        raise CalendarProblem("Calendar couldn't be asked.")
    if r.returncode != 0:
        raise CalendarProblem(_problem_words(r.stderr))
    return r.stdout.strip()


class MacCalendar:
    name = "mac"
    needs_calendar = True
    opens_files = False

    def __init__(self, run=None):
        self.run = run or _osascript

    def calendars(self):
        return pair_calendars(self.run(MAC_LIST, ()))

    def set(self, piece_id, cal, uid, day, t, ttl, nts, keep_notes=False):
        if not real_day(day):
            raise CalendarProblem("That posting date isn't a real day.")
        y, mo, dd = (int(v) for v in day.split("-"))
        hh, mi = (int(v) for v in t.split(":"))
        if keep_notes and not uid:
            return None
        got = str(self.run(MAC_SET, (cal, uid or "", y, mo, dd, hh, mi, MINUTES, _clean(ttl), _clean(nts),
                                     "keep" if keep_notes else ""))).strip()
        if not got:
            if keep_notes:
                return None
            raise CalendarProblem("Calendar didn't say which event it made.")
        return got

    def remove(self, piece_id, cal, uid):
        if uid and cal:
            self.run(MAC_REMOVE, (cal, uid))


def ics_escape(text):
    return _clean(text).replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n").replace("\t", " ")


def ics_fold(line):
    out, cur, room = [], b"", 75
    for ch in line:
        b = ch.encode("utf-8")
        if len(cur) + len(b) > room:
            out.append(cur)
            cur, room = b" ", 75
        cur += b
    out.append(cur)
    return out


def steady_uid(piece_id):
    return "post-" + hashlib.sha1(str(piece_id).encode("utf-8")).hexdigest()[:20] + "@the-assistant.horizonfound"


def ics_bytes(uid, seq, day, t, ttl, nts, cancel=False, stamp=None):
    start = datetime.strptime(f"{day} {t}", "%Y-%m-%d %H:%M")
    end = start + timedelta(minutes=MINUTES)
    stamp = stamp or datetime.now(timezone.utc)
    rows = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Horizon Found//The Assistant//EN", "CALSCALE:GREGORIAN",
            "METHOD:CANCEL" if cancel else "METHOD:PUBLISH",
            "BEGIN:VEVENT",
            "UID:" + uid,
            "DTSTAMP:" + stamp.strftime("%Y%m%dT%H%M%SZ"),
            f"SEQUENCE:{int(seq)}",
            "DTSTART:" + start.strftime("%Y%m%dT%H%M%S"),
            "DTEND:" + end.strftime("%Y%m%dT%H%M%S"),
            "SUMMARY:" + ics_escape(ttl),
            "DESCRIPTION:" + ics_escape(nts),
            "STATUS:CANCELLED" if cancel else "STATUS:CONFIRMED",
            "TRANSP:TRANSPARENT"]
    if not cancel:
        rows += ["BEGIN:VALARM", "ACTION:DISPLAY", "DESCRIPTION:" + ics_escape(ttl), "TRIGGER:PT0M", "END:VALARM"]
    rows += ["END:VEVENT", "END:VCALENDAR"]
    return b"".join(part + b"\r\n" for row in rows for part in ics_fold(row))


def open_file(path):
    if this_computer.WINDOWS:
        os.startfile(str(path))
        return
    raise CalendarProblem("Opening a calendar file is set up for a PC only.")


class CalendarFiles:
    name = "file"
    needs_calendar = False
    opens_files = True

    def __init__(self, folder=None, opener=None, clock=None):
        self.folder = Path(folder) if folder else None
        self.opener = opener or open_file
        self.clock = clock or time.time

    def _dir(self):
        return self.folder or notes_dir()

    def _state(self):
        return _read_json(self._dir() / "state.json", {})

    def _save(self, st):
        _write_whole(self._dir() / "state.json", json.dumps(st, indent=1, ensure_ascii=False))

    def _next(self, st, uid):
        by_clock = max(0, int(self.clock()) - 1767225600)
        return max(by_clock, int((st.get(uid) or {}).get("seq") or 0) + 1)

    def calendars(self):
        return []

    def file_for(self, piece_id, ttl):
        tag = hashlib.sha1(str(piece_id).encode("utf-8")).hexdigest()[:6]
        return this_computer.safe_name(f"{ttl} ({tag})", limit=70, fallback=f"Reminder ({tag})") + ".ics"

    def set(self, piece_id, cal, uid, day, t, ttl, nts, keep_notes=False):
        st = self._state()
        uid = uid if uid and isinstance(st.get(uid), dict) else steady_uid(piece_id)
        if keep_notes:
            was = st.get(uid)
            if not isinstance(was, dict) or was.get("cancelled") or not isinstance(was.get("notes"), str):
                return None
            nts = was["notes"]
        seq = self._next(st, uid)
        old = (st.get(uid) or {}).get("file")
        name = old or self.file_for(piece_id, ttl)
        _write_whole(self._dir() / name, ics_bytes(uid, seq, day, t, ttl, nts))
        st[uid] = {"id": piece_id, "seq": seq, "file": name, "date": day, "time": t, "title": ttl, "notes": nts, "opened": None,
                   "cancelled": False, "ever_opened": bool((st.get(uid) or {}).get("ever_opened"))}
        self._save(st)
        return uid

    def remove(self, piece_id, cal, uid):
        st = self._state()
        e = st.get(uid)
        if not isinstance(e, dict) or e.get("cancelled"):
            return
        seq = self._next(st, uid)
        if not e.get("ever_opened"):
            try:
                (self._dir() / e["file"]).unlink()
            except OSError:
                pass
            st[uid] = dict(e, seq=seq, cancelled=True, opened=seq)
        else:
            _write_whole(self._dir() / e["file"], ics_bytes(uid, seq, e["date"], e["time"], e["title"],
                                                           "This reminder was turned off.", cancel=True))
            st[uid] = dict(e, seq=seq, cancelled=True, opened=None)
        self._save(st)

    def waiting(self):
        out = []
        for uid, e in sorted(self._state().items(), key=lambda kv: (kv[1].get("date") or "", kv[0])):
            if isinstance(e, dict) and e.get("opened") != e.get("seq") and (self._dir() / str(e.get("file"))).is_file():
                out.append({"id": e.get("id"), "uid": uid, "file": str(self._dir() / e["file"]), "title": e.get("title"), "cancel": bool(e.get("cancelled")),
                            "again": bool(e.get("ever_opened"))})
        return out

    def handed(self):
        return {e.get("id") for e in self._state().values()
                if isinstance(e, dict) and e.get("ever_opened") and not e.get("cancelled") and e.get("opened") == e.get("seq")}

    def open_waiting(self):
        opened = []
        for w in self.waiting():
            try:
                self.opener(w["file"])
            except Exception as e:
                plain = str(e)[:200] if isinstance(e, CalendarProblem) and str(e).strip() else "That calendar file couldn't be opened."
                return {"opened": opened, "problem": plain, "detail": f"{type(e).__name__}: {e}"[:300]}
            st = self._state()
            if isinstance(st.get(w["uid"]), dict):
                st[w["uid"]]["opened"] = st[w["uid"]].get("seq")
                st[w["uid"]]["ever_opened"] = True
                self._save(st)
            opened.append(w)
        return {"opened": opened, "problem": None}


PRETEND = "pretend.json"
PRETEND_ONLY = "The pretend calendar is for tests only: it needs a practice STUDIO_HOME with reminders/pretend.json in it."


def pretend_config():
    env = os.environ.get("STUDIO_HOME")
    if not env:
        return None
    try:
        if Path(env).resolve() == (Path.home() / ".studio").resolve():
            return None
        cfg = json.loads((Path(env) / "reminders" / PRETEND).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return cfg if isinstance(cfg, dict) else None


def pretend_log(*what):
    try:
        with open(notes_dir() / "pretend-calls.log", "a", encoding="utf-8") as fh:
            fh.write(json.dumps(list(what), ensure_ascii=False) + "\n")
    except OSError:
        pass


class PretendCalendar:
    name = "pretend"
    needs_calendar = True
    opens_files = False

    def _cfg(self):
        cfg = pretend_config()
        if cfg is None:
            raise CalendarProblem(PRETEND_ONLY)
        return cfg

    def _book(self):
        return _read_json(notes_dir() / "pretend-calendar.json", {})

    def _slow(self, cfg, slow="sleep", fail="fail"):
        if cfg.get(slow):
            time.sleep(float(cfg[slow]))
        if cfg.get(fail):
            raise CalendarProblem(str(cfg[fail]))

    def calendars(self):
        cfg = self._cfg()
        pretend_log("list")
        self._slow(cfg, "list_sleep", "list_fail")
        return [str(n) for n in cfg.get("calendars") or []]

    def set(self, piece_id, cal, uid, day, t, ttl, nts, keep_notes=False):
        cfg = self._cfg()
        pretend_log("set", piece_id, cal, uid or "", day, t)
        self._slow(cfg)
        book = self._book()
        if keep_notes:
            if not uid or uid not in book:
                return None
            nts = book[uid].get("notes")
        if not uid or uid not in book:
            uid = "pretend-%d-%s" % (len(book) + 1, hashlib.sha1(f"{piece_id}{time.time()}".encode("utf-8")).hexdigest()[:8])
        book[uid] = {"id": piece_id, "cal": cal, "date": day, "time": t, "title": ttl, "notes": nts}
        _write_whole(notes_dir() / "pretend-calendar.json", json.dumps(book, indent=1, ensure_ascii=False))
        return uid

    def remove(self, piece_id, cal, uid):
        cfg = self._cfg()
        pretend_log("remove", piece_id, cal, uid or "")
        self._slow(cfg)
        book = self._book()
        if uid in book:
            del book[uid]
            _write_whole(notes_dir() / "pretend-calendar.json", json.dumps(book, indent=1, ensure_ascii=False))


def _pretend_opener(path):
    cfg = pretend_config() or {}
    pretend_log("open", Path(path).name)
    if cfg.get("opener") == "fail":
        raise CalendarProblem("That calendar file couldn't be opened.")


def default_backend():
    which = os.environ.get("REMINDERS_BACKEND", "").strip().lower()
    if which == "none":
        return None
    if which == "pretend":
        if pretend_config() is None:
            raise CalendarProblem(PRETEND_ONLY)
        return PretendCalendar()
    if which == "file" or (which != "mac" and not this_computer.MAC):
        if (pretend_config() or {}).get("opener"):
            return CalendarFiles(opener=_pretend_opener)
        return CalendarFiles()
    return MacCalendar()


def calendars(backend=None):
    backend = backend or default_backend()
    if backend is None:
        return []
    try:
        return list(backend.calendars())
    except CalendarProblem:
        raise
    except Exception as e:
        sys.stderr.write(f"reminders: the calendar list couldn't be read ({type(e).__name__}: {e})\n")
        raise CalendarProblem("Calendar couldn't be asked.")


def set_calendar(p, name, backend=None):
    name = str(name or "")
    if not name or name not in calendars(backend):
        raise ValueError("no such calendar")
    if not isinstance(p.get("remind"), dict):
        p["remind"] = {}
    p["remind"]["calendar"] = name
    return p


def set_reminder(p, piece_id, when):
    x = next((y for y in p.get("pieces") or [] if y.get("id") == piece_id), None)
    if x is None:
        raise ValueError("no such post")
    if when is None or when == "":
        x["remind_on"] = False
        return x
    if not isinstance(when, str) or not TIME.fullmatch(when):
        raise ValueError("bad time")
    if not isinstance(p.get("remind"), dict):
        p["remind"] = {}
    p["remind"]["time"] = when
    x["remind_on"], x["remind_time"] = True, when
    return x


def _made():
    return _read_json(notes_dir() / "made.json", {})


def _note_made(pid, uid=None, cal=None, when=None):
    try:
        m = _made()
        if uid:
            m[pid] = {"uid": uid, "cal": cal, "when": when}
        else:
            m.pop(pid, None)
        _write_whole(notes_dir() / "made.json", json.dumps(m, indent=1, ensure_ascii=False))
    except Exception:
        pass


def sync(p, backend=None, force=False, words=None):
    res = {"changed": False, "changes": {}, "did": [], "problem": None, "note": None, "to_open": []}
    try:
        snap = snapshot(p)
        if backend is None:
            backend = default_backend()
        if backend is None:
            return res
        acts = plan(snap, need_calendar=getattr(backend, "needs_calendar", True), words=words, made=_made(), force=force)
    except Exception as e:
        return _stopped(res, e)
    by_id = {x["id"]: x for x in snap["pieces"]}
    files = bool(getattr(backend, "opens_files", False))
    for a in acts:
        pid = a["id"]
        was = by_id[pid].get("event_uid")
        try:
            if a["do"] == "leave":
                res["did"].append(_left_words(a))
            elif a["do"] == "remove":
                backend.remove(pid, a["cal"], a["uid"])
                _note_made(pid)
                res["changes"][pid] = {"was": was, "event_uid": None, "event_sig": None, "event_cal": None}
                if not a.get("then"):
                    res["did"].append(_did_words("remove", a, files, backend))
            elif a["do"] == "move":
                uid = backend.set(pid, a["cal"], a["uid"], a["date"], a["time"], a["title"], None, keep_notes=True)
                if uid is None:
                    _note_made(pid)
                    res["changes"][pid] = {"was": was, "event_uid": None, "event_sig": None, "event_cal": None}
                    res["did"].append(_left_words(dict(a, made=False)))
                else:
                    _note_made(pid, uid, a["cal"], when_sig(a["cal"], a["date"], a["time"], a["title"]))
                    res["changes"][pid] = {"was": was, "event_uid": uid, "event_sig": a["sig"], "event_cal": a["cal"]}
                    res["did"].append(_did_words("move", a, files, backend))
            else:
                uid = backend.set(pid, a["cal"], a["uid"], a["date"], a["time"], a["title"], a["notes"])
                _note_made(pid, uid, a["cal"], when_sig(a["cal"], a["date"], a["time"], a["title"]))
                res["changes"][pid] = {"was": was, "event_uid": uid, "event_sig": a["sig"], "event_cal": a["cal"]}
                res["did"].append(_did_words(a["do"], a, files, backend))
        except Exception as e:
            _stopped(res, e)
            break
    res["changed"] = bool(res["changes"])
    try:
        if getattr(backend, "opens_files", False):
            res["to_open"] = backend.waiting()
    except Exception:
        pass
    return res


def _left_words(a):
    if a.get("why") == "date":
        return (f"({a['name']}: its posting date can't be read, so its reminder is left as it is.)" if a.get("made")
                else f"({a['name']}: its posting date can't be read, so no reminder is made for it.)")
    why = WHY.get(a.get("why"), WHY["kit"])
    if a.get("made"):
        return f"({a['name']}: {why}, so its reminder is left as it is.)"
    return f"({a['name']}: no reminder made yet, because {why}. {BACK.get(a.get('why'), BACK['kit'])})"


def _did_words(do, a, files, backend=None):
    if do == "remove":
        if not files:
            return f"Reminder removed: {a['name']}."
        try:
            cancel = any(w.get("id") == a["id"] and w.get("cancel") for w in backend.waiting())
        except Exception:
            cancel = False
        return f"Reminder turned off: {a['name']}." + (" A calendar file is ready that takes it off your calendar." if cancel else "")
    when = when_words(a["date"], a["time"])
    if do == "move":
        tail = f" ({WHY.get(a.get('why'), WHY['kit']).capitalize()}, so what's inside is as it was.)"
        return (f"Reminder moved, ready to add to your calendar again: {a['name']}, {when}." if files
                else f"Reminder moved: {a['name']}, {when}.") + tail
    if files:
        return (f"Reminder ready to add to your calendar: {a['name']}, {when}." if do == "make"
                else f"Reminder changed, ready to add to your calendar again: {a['name']}, {when}.")
    return f"Reminder {'set' if do == 'make' else 'updated'}: {a['name']}, {when}."


def _stopped(res, e):
    if isinstance(e, subprocess.TimeoutExpired):
        plain = detail = "Calendar took too long to answer."
    elif isinstance(e, CalendarProblem) and str(e).strip():
        plain = detail = str(e).strip()
    else:
        plain = STOPPED_HERE
        detail = f"{type(e).__name__}: {e}" if str(e).strip() else type(e).__name__
    res["problem"] = plain[:200]
    res["detail"] = detail[:300]
    res["note"] = f"(reminders not updated: {res['detail'][:200]})"
    res["changed"] = bool(res["changes"])
    return res


def merge(p, changes):
    changed, strays = False, []
    pieces = {x.get("id"): x for x in p.get("pieces") or [] if isinstance(x, dict)}
    for pid, c in (changes or {}).items():
        x = pieces.get(pid)
        if x is None or x.get("event_uid") != c.get("was"):
            if c.get("event_uid") and (x is None or x.get("event_uid") != c["event_uid"]):
                strays.append({"id": pid, "uid": c["event_uid"], "cal": c.get("event_cal")})
            continue
        for k in FIELDS:
            if c.get(k) is None:
                if k in x:
                    del x[k]
                    changed = True
            elif x.get(k) != c[k]:
                x[k] = c[k]
                changed = True
    return changed, strays


def forget(strays, backend=None):
    backend = backend or default_backend()
    for s in strays or []:
        try:
            if backend is not None:
                backend.remove(s["id"], s.get("cal") or "", s["uid"])
            if (_made().get(s["id"]) or {}).get("uid") == s["uid"]:
                _note_made(s["id"])
        except Exception as e:
            return str(e)[:200] or type(e).__name__
    return None


@contextlib.contextmanager
def _one_at_a_time():
    if not _ONE_SYNC.acquire(False):
        yield False
        return
    f = None
    try:
        try:
            notes_dir().mkdir(parents=True, exist_ok=True)
            f = open(notes_dir() / "sync.lock", "ab")
        except OSError:
            f = None
        if f is not None and this_computer.try_lock(f) is False:
            yield False
            return
        yield True
    finally:
        if f is not None:
            this_computer.unlock(f)
            f.close()
        _ONE_SYNC.release()


def run(load, save, lock=None, backend=None, force=False, words=None):
    lock = lock or contextlib.nullcontext()
    with _one_at_a_time() as mine:
        if not mine:
            return {"changed": False, "changes": {}, "did": [], "problem": None, "note": None, "to_open": [], "busy": True}
        total = None
        for n in range(PASSES):
            try:
                with lock:
                    snap = snapshot(load())
            except (Exception, SystemExit) as e:
                res = _stopped({"changed": False, "changes": {}, "did": [], "problem": None, "note": None, "to_open": []}, e)
                return res if total is None else _add_pass(total, res)
            if n:
                try:
                    b = backend if backend is not None else default_backend()
                    todo = b is not None and any(a.get("do") != "leave" for a in plan(
                        snap, need_calendar=getattr(b, "needs_calendar", True), words=words, made=_made()))
                except Exception:
                    todo = False
                if not todo:
                    break
            res = sync(snap, backend, force=force and not n, words=words)
            if res["changes"]:
                strays = []
                try:
                    with lock:
                        fresh = load()
                        changed, strays = merge(fresh, res["changes"])
                        if changed:
                            save(fresh)
                except (Exception, SystemExit) as e:
                    _stopped(res, e)
                if strays:
                    forget(strays, backend if backend is not None else default_backend())
            total = res if total is None else _add_pass(total, res)
            if not res["changes"] or res.get("problem"):
                break
        return total


def _add_pass(total, res):
    for pid, c in (res.get("changes") or {}).items():
        was = total["changes"][pid]["was"] if pid in total["changes"] else c.get("was")
        total["changes"][pid] = dict(c, was=was)
    total["did"] = list(total.get("did") or []) + list(res.get("did") or [])
    total["changed"] = bool(total["changes"])
    for k in ("problem", "note", "to_open"):
        total[k] = res.get(k)
    if res.get("detail"):
        total["detail"] = res["detail"]
    else:
        total.pop("detail", None)
    return total


def open_waiting(backend=None):
    backend = backend or default_backend()
    if backend is None or not getattr(backend, "opens_files", False):
        return {"opened": [], "problem": None}
    return backend.open_waiting()


def status_lines(p, backend=None):
    backend = backend if backend is not None else default_backend()
    cfg = p.get("remind") if isinstance(p.get("remind"), dict) else {}
    need = getattr(backend, "needs_calendar", True)
    lines = []
    if need:
        lines.append(f"Reminders go on the {cfg['calendar']} calendar." if cfg.get("calendar") else "No calendar chosen for reminders yet.")
    else:
        lines.append("On this computer a reminder is a calendar file to open in your calendar app.")
    handed = set()
    if not need:
        try:
            handed = set(backend.handed())
        except Exception:
            pass
    on = [x for x in p.get("pieces") or [] if x.get("remind_on")]
    if not on:
        lines.append("No post has a reminder.")
    for x in on:
        t = _time_of(x, cfg)
        name = piece_words(x)
        if x.get("status") == "posted":
            lines.append(f"{name}: posted.")
        elif x.get("status") != "green" or not x.get("date"):
            lines.append(f"{name}: reminder at {time_words(t)}, waiting until it's ready to post and has a date.")
        elif need and not cfg.get("calendar"):
            lines.append(f"{name}: {when_words(x['date'], t)}, waiting for a calendar to be chosen.")
        elif not real_day(x["date"]):
            lines.append(f"{name}: its posting date can't be read, so it has no reminder.")
        elif x.get("event_uid") and need:
            lines.append(f"{name}: {when_words(x['date'], t)}, on the {x.get('event_cal')} calendar.")
        elif x.get("event_uid"):
            lines.append(f"{name}: {when_words(x['date'], t)}, " + ("opened in your calendar app." if x.get("id") in handed
                                                                    else "waiting to be added to your calendar."))
        else:
            lines.append(f"{name}: {when_words(x['date'], t)}, not on the calendar yet.")
    return lines


class _Names:
    def __init__(self, names):
        self.names = list(names)

    def calendars(self):
        return self.names


def choose_calendar(name, backend, queue):
    if backend is None or not getattr(backend, "needs_calendar", True):
        say("There are no calendars to choose from on this computer: a reminder is a calendar file, and your calendar app asks which calendar when it opens.")
        return 0
    try:
        names = calendars(backend)
    except CalendarProblem as e:
        say(f"(calendars not read: {e})")
        return 1
    want = str(name or "").strip()
    match = want if want in names else None
    if match is None:
        close = [n for n in names if n.strip().lower() == want.lower()]
        match = close[0] if len(close) == 1 else None
    if match is None:
        say(f"No calendar called \"{want}\" was found. Nothing was changed.")
        say("The calendars a reminder can go on:\n" + "\n".join(names) if names else "No calendar a reminder could go on was found.")
        return 1
    try:
        with queue.queue_lock():
            p = queue.load()
            was = (p.get("remind") or {}).get("calendar") if isinstance(p.get("remind"), dict) else None
            if was == match:
                say(f"Reminders already go on the {match} calendar. Nothing was changed.")
                return 0
            set_calendar(p, match, backend=_Names(names))
            queue.save(p)
    except queue.QueueBusy:
        say("The posting queue is busy with something else right now. Nothing was changed. Try again in a moment.")
        return 1
    say(f"Reminders now go on the {match} calendar." + (f" They were on {was}." if was else ""))
    queue.calendar_in_step()
    return 0


def main(argv=None):
    this_computer.utf8_output()
    ap = argparse.ArgumentParser(description="Posting-day reminders on their calendar.")
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("status")
    sub.add_parser("calendars")
    s = sub.add_parser("sync")
    s.add_argument("--all", action="store_true", help="send every reminder again, changed or not")
    sub.add_parser("open")
    c = sub.add_parser("calendar")
    c.add_argument("name")
    a = ap.parse_args(argv)
    if not a.cmd:
        ap.print_help()
        return 2
    backend = default_backend()
    if a.cmd == "calendars":
        if backend is None or not getattr(backend, "needs_calendar", True):
            say("There are no calendars to choose from on this computer: a reminder is a calendar file, and your calendar app asks which calendar when it opens.")
            return 0
        try:
            names = calendars(backend)
        except CalendarProblem as e:
            say(f"(calendars not read: {e})")
            return 1
        say("\n".join(names) if names else "No calendar a reminder could go on was found.")
        return 0
    if a.cmd == "open":
        got = open_waiting(backend)
        for w in got["opened"]:
            say(f"Opened: {w['title']}" + (" (turned off)" if w["cancel"] else ""))
        if got["problem"]:
            say(f"(not opened: {got['problem']})")
            return 1
        if not got["opened"]:
            say("Nothing is waiting to be opened.")
        return 0
    import posting_queue as queue
    if a.cmd == "calendar":
        return choose_calendar(a.name, backend, queue)
    if a.cmd == "status":
        try:
            p = queue._remind_load()
        except Exception as e:
            say(f"(reminders not read: {e}. Try again in a moment.)")
            return 1
        for line in status_lines(p, backend):
            say(line)
        return 0
    res = run(queue._remind_load, queue._remind_save, queue.CAL_AND_QUEUE_LOCK, backend, force=a.all)
    if res.get("busy"):
        say("Another reminders check is running right now. Nothing else was done.")
        return 0
    for line in res["did"]:
        say(line)
    if res["note"]:
        say(res["note"])
        return 1
    files = bool(getattr(backend, "opens_files", False))
    if not res["did"]:
        say("No reminder has changed since last time." if files else "Every reminder is already in step. Nothing was sent to the calendar.")
    if res["to_open"]:
        k = len(res["to_open"])
        say(f"{k} calendar file{' is' if k == 1 else 's are'} waiting to be opened in your calendar app. Nothing is on your calendar until then.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
