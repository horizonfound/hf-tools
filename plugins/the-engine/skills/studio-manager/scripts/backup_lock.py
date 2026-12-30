#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import record_file
import this_computer

HOME = Path(os.environ.get("STUDIO_HOME", Path.home() / ".studio"))
LOCK = HOME / "backup.lock"
RUNNING = HOME / "backup.running.json"
JOB_LOCK = HOME / "backup-job.lock"
JOB = HOME / "backup-job.json"

BUSY = "A backup is already running."
BUSY_CARD = "A backup is still running from this card. It won't be long."

_held = []


def _read(path):
    try:
        got = json.loads(Path(path).read_text(encoding="utf-8"))
        return got if isinstance(got, dict) else None
    except (OSError, ValueError):
        return None


def write_whole(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        tmp.write_text(json.dumps(obj, indent=1, ensure_ascii=False), encoding="utf-8")
        this_computer.replace(tmp, path)
    except BaseException:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise


def _try(path, tries=10):
    HOME.mkdir(parents=True, exist_ok=True)
    f = open(path, "a+", encoding="utf-8")
    got = this_computer.try_lock(f)
    for _ in range(tries):
        if got is not False:
            break
        time.sleep(0.1)
        got = this_computer.try_lock(f)
    if got is False:
        f.close()
        return None, False
    return f, got


def held(path, note=None):
    try:
        HOME.mkdir(parents=True, exist_ok=True)
        with open(path, "a+", encoding="utf-8") as f:
            got = this_computer.try_lock(f, shared=True)
            if got:
                this_computer.unlock(f)
                return False
            if got is None:
                info = _read(note) if note else None
                return bool(info) and bool(this_computer.still_running(info.get("pid")))
            return True
    except OSError:
        return False


def take(source=None, name=None):
    f, got = _try(LOCK)
    if got is False:
        return False
    if got is None:
        info = _read(RUNNING)
        if info and info.get("pid") != os.getpid() and this_computer.still_running(info.get("pid")):
            f.close()
            return False
    _held.append(f)
    try:
        write_whole(RUNNING, {"pid": os.getpid(), "source": str(source) if source else None, "name": name,
                              "started": datetime.now().isoformat(timespec="seconds")})
    except OSError:
        pass
    return True


def for_a_step():
    if this_computer.WINDOWS:
        return {}
    fds = []
    for f in _held:
        try:
            fds.append(f.fileno())
        except (OSError, ValueError):
            pass
    return {"pass_fds": tuple(fds)} if fds else {}


def let_go():
    while _held:
        f = _held.pop()
        try:
            this_computer.unlock(f)
            f.close()
        except OSError:
            pass


def running():
    if not held(LOCK, RUNNING):
        return None
    return _read(RUNNING) or {}


def job_running():
    if not held(JOB_LOCK, JOB):
        return None
    return _read(JOB) or {}


STARTING_SECONDS = 30


def job_starting():
    rec = _read(JOB)
    if not rec or rec.get("state") != "running":
        return None
    if (rec.get("private") or {}).get("pid"):
        return None
    try:
        age = (datetime.now() - datetime.fromisoformat(rec.get("started") or "")).total_seconds()
    except (TypeError, ValueError):
        return None
    return rec if -5 <= age <= STARTING_SECONDS else None


def _same(a, b):
    if not a or not b:
        return False
    try:
        return Path(a).resolve() == Path(b).resolve()
    except OSError:
        return str(a) == str(b)


BEING_MADE = "This backup is still being made. Try this again when it's done."


def working_on(studio):
    try:
        job = job_running()
        session = ((job or {}).get("private") or {}).get("session")
        if job is not None and session:
            mine = Path(studio)
            mine = mine.parent.name if mine.name == "_studio" else mine.name
            if mine and mine == Path(session).name:
                return True
    except (OSError, TypeError, ValueError):
        pass
    info = running()
    if info is None:
        return False
    try:
        studio = Path(studio)
        if (studio / "settled.json").exists():
            return False
        name = " ".join(str(info.get("name") or "").split())
        mine = studio.parent.name if studio.name == "_studio" else studio.name
        if name and mine and not (mine == name or mine.endswith(" " + name)):
            return False
    except OSError:
        pass
    return True


def reading_card(card):
    info = running()
    if info is not None and (not info.get("source") or _same(info.get("source"), card)):
        return True
    job = job_running()
    if job is None:
        job = job_starting()
    src = ((job or {}).get("private") or {}).get("source")
    if job is not None and (not src or _same(src, card)):
        return True
    return False


WAITING = HOME / "backup-waiting.json"
WAITING_LOCK = HOME / "backup-waiting.lock"
WAITING_SECONDS = 30 * 60
WAITING_MOST = 8


def _session_of(studio):
    p = Path(str(studio))
    return p.parent if p.name == "_studio" else p


def _fresh_note(n, now=None):
    try:
        age = ((now or datetime.now()) - datetime.fromisoformat(str(n["at"])[:19])).total_seconds()
    except (KeyError, TypeError, ValueError):
        return False
    return -60 <= age <= WAITING_SECONDS


def _notes():
    try:
        state, got = record_file.look(WAITING, dict, 0.3)
    except OSError:
        return []
    if state != "ok":
        return []
    return [n for n in (got.get("waiting") or []) if isinstance(n, dict) and n.get("studio")] if isinstance(got.get("waiting"), list) else []


def _save_notes(notes):
    if notes:
        record_file.write_whole(WAITING, {"waiting": notes[-WAITING_MOST:]}, prev=False, sync=False, indent=1, ensure_ascii=False)
        return
    try:
        WAITING.unlink()
    except OSError:
        pass


def note_waiting(studio, source=None, fingerprint=None, *_rest, **_more):
    try:
        HOME.mkdir(parents=True, exist_ok=True)
        card = None
        if source:
            try:
                import cards
                fp = fingerprint
                if not isinstance(fp, dict) and Path(str(source)).is_dir() and cards.answers(source, limit=10):
                    fp = cards.fingerprint(source)
                card = cards.kept(fp) if isinstance(fp, dict) else None
            except (Exception, SystemExit):
                card = None
        note = {"source": str(source) if source else None, "card": card, "studio": str(studio),
                "session": str(_session_of(studio)), "at": datetime.now().isoformat(timespec="seconds")}
        with record_file.held(WAITING_LOCK, wait=3.0) as got:
            if got is False:
                return False
            keep = [n for n in _notes() if _fresh_note(n) and not _same(n.get("session"), note["session"])]
            _save_notes(keep + [note])
        return True
    except (Exception, SystemExit):
        return False


def clear_waiting(studio=None, source=None, *_rest, **_more):
    try:
        if not WAITING.exists():
            return 0
        with record_file.held(WAITING_LOCK, wait=3.0) as got:
            if got is False:
                return 0
            notes = _notes()

            def by_backup(n):
                return _same(n.get("session"), _session_of(studio)) or _same(n.get("studio"), studio)

            def by_card(n):
                return _same(n.get("source"), card) and not other_card(n)
            card = studio if studio is not None else source
            fresh = []

            def other_card(n):
                if not (isinstance(n.get("card"), dict) and n["card"].get("key")):
                    return False
                import cards
                if not fresh:
                    try:
                        fresh.append(cards.fingerprint(card) if Path(str(card)).is_dir() and cards.answers(card, limit=10) else None)
                    except (Exception, SystemExit):
                        fresh.append(None)
                return isinstance(fresh[0], dict) and not cards.same_card(n["card"], fresh[0])
            if studio is None and source is None:
                gone_ = list(notes)
            else:
                gone_ = [n for n in notes if studio is not None and by_backup(n)] or [n for n in notes if by_card(n)]

            def meant(n):
                return any(n is g for g in gone_)
            keep = [n for n in notes if _fresh_note(n) and not meant(n)]
            gone = len([n for n in notes if meant(n)])
            if len(keep) != len(notes):
                _save_notes(keep)
            return gone
    except (Exception, SystemExit):
        return 0


def _still_waiting(n):
    try:
        for st in (Path(str(n["studio"])), Path(str(n["studio"])) / "_studio"):
            if st.is_dir() and (st / "manifest.json").exists():
                return not (st / "settled.json").exists()
        return False
    except (KeyError, TypeError, OSError):
        return False


def waiting():
    try:
        if not WAITING.exists():
            return []
        return [n for n in _notes() if _fresh_note(n) and _still_waiting(n)]
    except (Exception, SystemExit):
        return []


def waiting_on(source, fingerprint=None):
    try:
        notes = waiting()
        if not notes or not source:
            return None
        fp = fingerprint if isinstance(fingerprint, dict) else None
        asked = fp is not None
        for n in notes:
            if isinstance(n.get("card"), dict) and n["card"].get("key"):
                import cards
                if not asked:
                    asked = True
                    try:
                        if Path(str(source)).is_dir() and cards.answers(source, limit=10):
                            fp = cards.fingerprint(source)
                    except (Exception, SystemExit):
                        fp = None
                if fp is not None and cards.same_card(n["card"], fp):
                    return n
            elif _same(n.get("source"), source):
                return n
        return None
    except (Exception, SystemExit):
        return None


if __name__ == "__main__":
    this_computer.utf8_output()
    busy = running() is not None or job_running() is not None
    print(BUSY if busy else "No backup is running.", flush=True)
    sys.exit(3 if busy else 0)
