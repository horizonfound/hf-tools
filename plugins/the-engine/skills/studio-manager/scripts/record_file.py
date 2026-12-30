#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""
import contextlib
import json
import os
import threading
import time
from datetime import datetime
from pathlib import Path
import this_computer

UNREADABLE_WORDS = "One of the Assistant's records can't be read right now. Nothing was changed."
BUSY_WORDS = ("One of the Assistant's records is in use right now. Nothing was changed. "
              "Try again in a moment.")

SAME = object()


class Unreadable(OSError):
    words = UNREADABLE_WORDS

    def __init__(self, path, why=""):
        self.path = Path(path)
        self.why = why
        super().__init__(f"{self.words} ({self.path}{': ' + why if why else ''})")


class Busy(Unreadable):
    words = BUSY_WORDS


def prev_path(path):
    path = Path(path)
    return path.with_name(path.stem + ".prev" + path.suffix)


def _prev_for(path, prev):
    return prev_path(path) if prev is True else Path(prev)


def _scratch(path):
    return path.with_name(f".{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")


def _drop(tmp):
    for i in range(40 if this_computer.WINDOWS else 1):
        try:
            os.unlink(tmp)
            return
        except FileNotFoundError:
            return
        except OSError:
            time.sleep(0.05 * (i + 1) if i < 10 else 0.5)


def _is(obj, want):
    return want is None or isinstance(obj, want)


def _look(path, want, wait, text=False):
    path = str(path)
    deadline = time.monotonic() + max(0.0, wait or 0.0)
    pause = 0.03
    while True:
        state, obj, raw = "busy", None, None
        try:
            with open(path, "rb") as f:
                raw = f.read()
        except (FileNotFoundError, NotADirectoryError):
            return "missing", None, None
        except IsADirectoryError:
            return "damaged", None, None
        except OSError:
            raw = None
        if raw is not None:
            state = "damaged"
            if text:
                try:
                    obj = raw.decode("utf-8")
                    if obj:
                        return "ok", obj, raw
                except UnicodeDecodeError:
                    return "damaged", None, raw
            elif raw.strip():
                try:
                    obj = json.loads(raw.decode("utf-8-sig"))
                except ValueError:
                    obj = None
                else:
                    if _is(obj, want):
                        return "ok", obj, raw
                    return "damaged", None, raw
        left = deadline - time.monotonic()
        if left <= 0:
            return state, None, raw
        time.sleep(min(pause, left))
        pause = min(pause * 2, 0.2)


def look(path, want=dict, wait=1.0):
    state, obj, _ = _look(path, want, wait)
    return state, obj


def cant_read(state):
    return state in ("busy", "damaged")


def read(path, *, prev=True, missing=None, prev_if_missing=True, want=dict, wait=1.0):
    state, obj = look(path, want, wait)
    if state == "ok":
        return obj, "ok"
    if state == "busy":
        raise Busy(path)
    if prev and (state == "damaged" or prev_if_missing):
        pstate, pobj = look(_prev_for(path, prev), want, min(wait, 0.3))
        if pstate == "ok":
            return pobj, "prev"
    if state == "missing":
        return missing, "missing"
    raise Unreadable(path)


def set_aside(path):
    path = Path(path)
    for there in _aside_names(path):
        try:
            if this_computer.rename_new(str(path), str(there)):
                return there
        except OSError:
            return None
    return None


def _aside_names(path):
    stamp = f"{datetime.now():%Y%m%d-%H%M%S}-{os.getpid()}"
    for n in ("", "-2", "-3", "-4", "-5"):
        yield path.with_name(f"{path.stem}.damaged-{stamp}{n}{path.suffix}")


def _copy_aside(path, raw, sync=True):
    path = Path(path)
    tmp = path.with_name(f".{path.name}.aside.{os.getpid()}.{threading.get_ident()}.tmp")
    try:
        with open(tmp, "wb") as f:
            f.write(raw)
            if sync:
                f.flush()
                os.fsync(f.fileno())
        for there in _aside_names(path):
            if this_computer.rename_new(str(tmp), str(there)):
                return there
    except BaseException:
        _drop(tmp)
        raise
    _drop(tmp)
    raise OSError(f"no free name to keep the damaged file under ({path})")


def _keep_prev(path, prev, want, sync, text):
    state, _, raw = _look(path, want, 3.0 if this_computer.WINDOWS else 1.0, text=text)
    if state == "damaged":
        if raw:
            _copy_aside(path, raw, sync)
        return
    if state == "busy":
        raise Busy(path)
    if state != "ok":
        return
    keep = _prev_for(path, prev)
    tmp = _scratch(keep)
    try:
        with open(tmp, "wb") as f:
            f.write(raw)
            if sync:
                f.flush()
                os.fsync(f.fileno())
        this_computer.replace(str(tmp), str(keep), tries=60 if this_computer.WINDOWS else 25)
    except OSError:
        _drop(tmp)


def _write(path, text, prev, sync, patient, want, as_text):
    path = Path(path)
    tmp = _scratch(path)
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(text)
            if sync:
                f.flush()
                os.fsync(f.fileno())
        if prev:
            _keep_prev(path, prev, want, sync, as_text)
        if patient:
            this_computer.replace(str(tmp), str(path), tries=60 if this_computer.WINDOWS else 25)
        else:
            os.replace(str(tmp), str(path))
    except OSError:
        _drop(tmp)
        if patient:
            raise
        return False
    except BaseException:
        _drop(tmp)
        raise
    return True


def write_whole(path, obj, *, prev=False, sync=True, patient=True, indent=1, ensure_ascii=True, end_with_newline=False):
    text = json.dumps(obj, indent=indent, ensure_ascii=ensure_ascii) + ("\n" if end_with_newline else "")
    return _write(path, text, prev, sync, patient, (dict, list), False)


def write_text_whole(path, text, *, prev=False, sync=True, patient=True):
    return _write(path, str(text), prev, sync, patient, None, True)


@contextlib.contextmanager
def held(lock_file, wait=10.0):
    try:
        f = open(lock_file, "ab")
    except OSError:
        f = None
    got = "held"
    end = time.monotonic() + wait
    while f is not None:
        mine = this_computer.try_lock(f)
        if mine:
            break
        if mine is False:
            if time.monotonic() > end:
                got = False
                break
            time.sleep(0.05)
            continue
        f.close()
        f = None
    if f is None:
        got = "none"
    try:
        yield got
    finally:
        if f is not None:
            if got:
                this_computer.unlock(f)
            f.close()


def update(path, change, *, lock=None, wait=10.0, prev=True, fall_back=True, missing=None, want=dict,
           prev_if_missing=True, **dumps):
    path = Path(path)
    lock = Path(lock) if lock else path.with_name(path.name + ".lock")
    with held(lock, wait) as got:
        if got is False:
            raise Busy(path, "its lock was held")
        state, obj = look(path, want)
        how = "ok"
        if state == "busy":
            raise Busy(path)
        if state in ("missing", "damaged"):
            pstate, pobj = "missing", None
            if prev and (state == "damaged" or prev_if_missing):
                pstate, pobj = look(_prev_for(path, prev), want, 0.3)
            if pstate == "ok" and fall_back:
                obj, how = pobj, "prev"
            elif state == "damaged":
                raise Unreadable(path)
            elif pstate == "ok":
                raise Unreadable(path, "it is missing, and its version before is there")
            else:
                if missing is not None:
                    obj = missing
                else:
                    obj = want() if want in (dict, list) else {}
                how = "missing"
        new = change(obj)
        if new is SAME:
            return obj, how
        if new is not None:
            obj = new
        if not _is(obj, want):
            raise TypeError(f"record_file.update: {path.name} holds a {getattr(want, '__name__', want)}, "
                            f"and the change handed back a {type(obj).__name__}")
        write_whole(path, obj, prev=prev, **dumps)
        return obj, how
