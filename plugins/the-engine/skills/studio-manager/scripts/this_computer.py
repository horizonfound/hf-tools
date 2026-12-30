#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

WINDOWS = os.name == "nt"
MAC = sys.platform == "darwin"

COMPUTER = "PC" if WINDOWS else ("Mac" if MAC else "computer")
FILES_APP = "File Explorer" if WINDOWS else ("Finder" if MAC else "the file manager")
APP_BAR = "the taskbar" if WINDOWS else "the Dock"
COPY_KEY = "Ctrl" if WINDOWS else "Option"

if WINDOWS:
    os.environ.setdefault("PYTHONUTF8", "1")


def utf8_output():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def strftime(when, fmt):
    def number(m):
        return str(int(when.strftime("%" + m.group(1))))
    return when.strftime(re.sub(r"(?<!%)%-([dmHIMSjy])", number, fmt))


def disk(path):
    try:
        u = shutil.disk_usage(str(path))
        return u.total, u.free
    except (OSError, ValueError):
        return None


def free_bytes(path):
    d = disk(path)
    return d[1] if d else None


def hide(path):
    try:
        if MAC:
            subprocess.run(["chflags", "hidden", str(path)], check=False, capture_output=True)
        elif WINDOWS:
            subprocess.run(["attrib", "+h", str(path)], check=False, capture_output=True)
    except OSError:
        pass


_RESERVED = {"CON", "PRN", "AUX", "NUL"} | {f"COM{i}" for i in range(1, 10)} | {f"LPT{i}" for i in range(1, 10)}


def not_reserved(name):
    return unreserved(name)


def unreserved(name):
    name = str(name)
    head, dot, rest = name.partition(".")
    word = head.rstrip()
    if word.strip().upper() not in _RESERVED:
        return name
    return word + "_" + head[len(word):] + dot + rest


def drive_words(path):
    parts = Path(path).parts
    if len(parts) > 2 and parts[1] == "Volumes":
        return parts[2]
    drive = os.path.splitdrive(str(path))[0]
    if WINDOWS and re.fullmatch(r"[A-Za-z]:", drive):
        return f"the drive that was {drive.upper()}"
    return None


def drive_called(path):
    if WINDOWS:
        try:
            row, _ = _volume_at(path)
        except (OSError, ValueError):
            row = None
        if row is not None:
            return None if row.get("system") else (row.get("shown") or row.get("name"))
    return drive_words(path)


def safe_name(name, limit=80, fallback="Untitled"):
    name = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', " ", str(name))
    name = re.sub(r"\s+", " ", name).strip(" .")[:limit].strip(" .")
    if not name:
        return fallback
    return unreserved(name)


def keep_awake():
    if not WINDOWS:
        return False
    try:
        import ctypes
        ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001
        return bool(ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED))
    except Exception:
        return False


def awake_command(cmd):
    if MAC and Path("/usr/bin/caffeinate").exists():
        return ["/usr/bin/caffeinate", "-i", *cmd]
    keep_awake()
    return list(cmd)


def awake_while(pid=None):
    pid = os.getpid() if pid is None else int(pid)
    if MAC and Path("/usr/bin/caffeinate").exists():
        try:
            return subprocess.Popen(["/usr/bin/caffeinate", "-i", "-w", str(pid)], stdin=subprocess.DEVNULL,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            return None
    keep_awake()
    return None


def popen_detached(cmd, **kw):
    if WINDOWS:
        CREATE_NO_WINDOW, CREATE_NEW_PROCESS_GROUP = 0x08000000, 0x00000200
        kw["creationflags"] = kw.get("creationflags", 0) | CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP
        kw.setdefault("stdin", subprocess.DEVNULL)
        kw.setdefault("close_fds", True)
    else:
        kw.setdefault("start_new_session", True)
    return subprocess.Popen(cmd, **kw)


def replace(src, dst, tries=25):
    for i in range(tries):
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            if not WINDOWS or i == tries - 1:
                raise
            time.sleep(0.01 * (i + 1))


class HeldOpen(PermissionError):
    words = ("Something has a photo in this folder open (Lightroom, or a folder window). Close it and say go: "
             "nothing is lost, and running it again finishes the job.")

    def __init__(self, src, dst, cause):
        self.src, self.dst, self.cause = str(src), str(dst), cause
        self.winerror = getattr(cause, "winerror", None)
        super().__init__(13, f"another program has it open, so it could not be moved: {src} -> {dst} ({cause})")


def _patient(step, what, wait):
    deadline = time.monotonic() + wait
    pause = 0.05
    while True:
        try:
            return step()
        except PermissionError as e:
            left = deadline - time.monotonic()
            if left <= 0:
                raise HeldOpen(what[0], what[1], e) from e
            time.sleep(min(pause, left))
            pause = min(pause * 2, 0.5)


def rename(src, dst, wait=6.0):
    if not WINDOWS:
        return os.rename(src, dst)
    return _patient(lambda: os.rename(src, dst), (src, dst), wait)


def rmdir(path, wait=6.0):
    if not WINDOWS:
        return os.rmdir(path)
    return _patient(lambda: os.rmdir(path), (path, path), wait)


def rename_new(src, dst, tries=25):
    if WINDOWS:
        for i in range(tries):
            try:
                os.rename(src, dst)
                return True
            except FileExistsError:
                return False
            except PermissionError:
                if i == tries - 1:
                    raise
                time.sleep(0.01 * (i + 1))
    try:
        os.link(src, dst)
    except FileExistsError:
        return False
    except OSError:
        if os.path.lexists(dst):
            return False
        os.rename(src, dst)
        return True
    _link_stop_for_tests(dst)
    os.unlink(src)
    return True


def _link_stop_for_tests(dst):
    part, _, marker = (os.environ.get("STUDIO_LINK_STOP_FOR_TESTS") or "").partition("|")
    if part and marker and part in str(dst) and not os.path.exists(marker):
        with open(marker, "w", encoding="utf-8") as f:
            f.write("stopped here once")
        os._exit(9)


def same_file_twice(a, b):
    try:
        sa, sb = os.lstat(a), os.lstat(b)
    except OSError:
        return False
    import stat as _stat
    return (_stat.S_ISREG(sa.st_mode) and sa.st_ino != 0 and (sa.st_ino, sa.st_dev) == (sb.st_ino, sb.st_dev)
            and sa.st_nlink >= 2 and str(a) != str(b))


def drop_old_name(old, new):
    if not same_file_twice(old, new):
        return False
    os.unlink(old)
    return True


def try_lock(f, shared=False):
    if WINDOWS:
        import errno
        import msvcrt
        try:
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            return True
        except OSError as e:
            if e.errno in (errno.EACCES, getattr(errno, "EDEADLOCK", errno.EDEADLK)):
                return False
            return None
    try:
        import fcntl
    except ImportError:
        return None
    try:
        fcntl.flock(f, (fcntl.LOCK_SH if shared else fcntl.LOCK_EX) | fcntl.LOCK_NB)
        return True
    except BlockingIOError:
        return False
    except OSError:
        return None


def unlock(f):
    try:
        if WINDOWS:
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_UN)
    except (OSError, ImportError):
        pass


def still_running(pid):
    if type(pid) is not int or pid <= 0:
        return False
    if WINDOWS:
        try:
            import ctypes
            from ctypes import wintypes
            k32 = ctypes.WinDLL("kernel32", use_last_error=True)
            k32.OpenProcess.restype = wintypes.HANDLE
            k32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
            k32.GetExitCodeProcess.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD))
            k32.CloseHandle.argtypes = (wintypes.HANDLE,)
            h = k32.OpenProcess(0x1000, False, pid)
            if not h:
                err = ctypes.get_last_error()
                if err == 87:
                    return False
                if err == 5:
                    return True
                return None
            try:
                code = wintypes.DWORD()
                if not k32.GetExitCodeProcess(h, ctypes.byref(code)):
                    return None
                return code.value == 259
            finally:
                k32.CloseHandle(h)
        except Exception:
            return None
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return None


def stop_tree(pid):
    if type(pid) is not int or pid <= 0:
        return False
    if WINDOWS:
        try:
            exe = os.path.join(os.environ.get("SystemRoot") or r"C:\Windows", "System32", "taskkill.exe")
            subprocess.run([exe if os.path.isfile(exe) else "taskkill", "/T", "/F", "/PID", str(pid)],
                           capture_output=True, timeout=30, creationflags=0x08000000)
            return True
        except (OSError, subprocess.SubprocessError):
            return False
    import signal
    try:
        if os.getpgid(pid) == pid:
            os.killpg(pid, signal.SIGKILL)
        else:
            os.kill(pid, signal.SIGKILL)
        return True
    except OSError:
        return False


def memory_free():
    if not WINDOWS:
        return None
    try:
        import ctypes

        class _Status(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_uint32), ("dwMemoryLoad", ctypes.c_uint32)] + [
                (n, ctypes.c_uint64) for n in ("total", "free", "commit_total", "commit_free", "virtual_total", "virtual_free", "more")]

        s = _Status()
        s.dwLength = ctypes.sizeof(s)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s)):
            return None
        return int(min(s.free, s.commit_free))
    except (OSError, AttributeError, ValueError):
        return None


_PC_HOUSEKEEPING ={"thumbs.db", "ehthumbs.db", "ehthumbs_vista.db", "desktop.ini"}


def housekeeping_file(name):
    name = str(name)
    if name.startswith("."):
        return True
    return WINDOWS and name.lower() in _PC_HOUSEKEEPING


WINDOWS_FILE_LIMIT = 259
WINDOWS_FOLDER_LIMIT = 247
_LONG_PATHS = []


def long_paths_on():
    if not WINDOWS:
        return True
    if not _LONG_PATHS:
        on = False
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\FileSystem") as key:
                value, kind = winreg.QueryValueEx(key, "LongPathsEnabled")
            on = kind == winreg.REG_DWORD and bool(value)
        except (OSError, ImportError):
            on = False
        _LONG_PATHS.append(on)
    return _LONG_PATHS[0]


def _places(t):
    return len(t.encode("utf-16-le", "surrogatepass")) // 2


def _too_long(path, folder, python_only):
    s = str(path)
    long_form = s.startswith("\\\\?\\")
    if long_form:
        if python_only:
            return False
        s = s[4:]
    s = os.path.abspath(s)
    if any(_places(part) > 255 for part in re.split(r"[\\/]+", s) if part):
        return True
    if python_only and long_paths_on():
        return False
    return _places(s) > (WINDOWS_FOLDER_LIMIT if folder else WINDOWS_FILE_LIMIT)


def path_too_long(path, folder=False):
    if not WINDOWS:
        return False
    return _too_long(path, folder, python_only=False)


def records_path_too_long(path, folder=False):
    if not WINDOWS:
        return False
    return _too_long(path, folder, python_only=True)


def same_place(a, b):
    if WINDOWS:
        return os.path.normcase(os.path.normpath(str(a))) == os.path.normcase(os.path.normpath(str(b)))
    return str(a) == str(b)


def _mac_volumes():
    out = []
    root = Path("/Volumes")
    if not root.is_dir():
        return out
    try:
        boot = os.stat("/").st_dev
    except OSError:
        boot = None
    for v in sorted(root.iterdir(), key=lambda p: p.name.lower()):
        d = disk(v)
        if not d:
            continue
        try:
            system = v.name in ("Macintosh HD", "Recovery") or os.stat(v).st_dev == boot
        except OSError:
            system = False
        out.append({"path": str(v), "name": v.name, "shown": v.name, "total": d[0], "free": d[1],
                    "system": system, "removable": None, "id": None})
    return out


def _windows_volumes():
    out = []
    try:
        import ctypes
        import string
        k = ctypes.windll.kernel32
        mask = k.GetLogicalDrives()
        sysdrive = (os.environ.get("SystemDrive") or "C:").upper()
        for i, letter in enumerate(string.ascii_uppercase):
            if not mask & (1 << i):
                continue
            root = f"{letter}:\\"
            kind = k.GetDriveTypeW(ctypes.c_wchar_p(root))
            if kind not in (2, 3):
                continue
            label = ctypes.create_unicode_buffer(261)
            fs = ctypes.create_unicode_buffer(261)
            serial = ctypes.c_ulong(0)
            old = k.SetErrorMode(1)
            try:
                ok = k.GetVolumeInformationW(ctypes.c_wchar_p(root), label, 261, ctypes.byref(serial), None, None, fs, 261)
            finally:
                k.SetErrorMode(old)
            d = disk(root) if ok else None
            if not d:
                continue
            name = label.value.strip() or ("Card" if kind == 2 else "Drive")
            out.append({"path": root, "name": name, "shown": f"{name} ({letter}:)", "total": d[0], "free": d[1],
                        "system": f"{letter}:" == sysdrive, "removable": kind == 2,
                        "id": f"{serial.value:08X}", "format": fs.value})
    except Exception:
        pass
    return out


def _pretend_volumes():
    where = os.environ.get("STUDIO_DRIVES_FOR_TESTS")
    if not where:
        return None
    import json
    try:
        rows = json.loads(Path(where).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    out = []
    for r in rows if isinstance(rows, list) else []:
        if not isinstance(r, dict) or not r.get("path"):
            continue
        name = str(r.get("name") or Path(str(r["path"])).name)
        row = {"path": str(r["path"]), "name": name, "shown": str(r.get("shown") or name),
               "total": int(r.get("total") or 0), "free": int(r.get("free") or 0),
               "system": bool(r.get("system")), "removable": r.get("removable"), "id": r.get("id")}
        for extra in ("format", "device", "read_only"):
            if r.get(extra) is not None:
                row[extra] = r[extra]
        out.append(row)
    return out


def volumes():
    pretend = _pretend_volumes()
    if pretend is not None:
        return pretend
    if WINDOWS:
        return _windows_volumes()
    if MAC:
        return _mac_volumes()
    return []


_KEEP_ANSWER = 60.0
_KEEP_FAILED = 5.0
_KEEP_NO_BIRTH = 2.0
_REMOVABLE = {}
_DISKUTIL = {"timed_out": False}


def _drive_key(vol):
    path = str(vol.get("path") or "")
    try:
        st = os.stat(path)
        return (path, st.st_dev, vol.get("total"), getattr(st, "st_birthtime", None))
    except OSError:
        return (path, None, vol.get("total"), None)


def _remembered(cache, key):
    hit = cache.get(key)
    if hit is None:
        return False, None
    when, got, kind = hit
    keep = {"answer": _KEEP_ANSWER, "failed": _KEEP_FAILED, "no-birth": _KEEP_NO_BIRTH}.get(kind, _KEEP_FAILED)
    if time.monotonic() - when > keep:
        cache.pop(key, None)
        return False, None
    return True, got


def _remember(cache, key, got, answered):
    if len(cache) > 200:
        cache.clear()
    if not answered:
        kind = "answer" if _DISKUTIL["timed_out"] else "failed"
    elif not (len(key) > 3 and key[3]):
        kind = "no-birth"
    else:
        kind = "answer"
    cache[key] = (time.monotonic(), got, kind)


def _diskutil(path):
    _DISKUTIL["timed_out"] = False
    try:
        import plistlib
        r = subprocess.run(["diskutil", "info", "-plist", str(path)], capture_output=True, timeout=_DISKUTIL_LIMIT)
        if r.returncode == 0:
            d = plistlib.loads(r.stdout)
            return d if isinstance(d, dict) else None
    except subprocess.TimeoutExpired:
        _DISKUTIL["timed_out"] = True
    except Exception:
        pass
    return None


_DISKUTIL_LIMIT = 10


def removable(vol):
    if vol.get("removable") is not None or not MAC or _pretend_volumes() is not None:
        return vol.get("removable")
    key = _drive_key(vol)
    known, got = _remembered(_REMOVABLE, key)
    if known:
        return got
    got = None
    d = _diskutil(vol.get("path") or "")
    if d is not None:
        named = " ".join(str(d.get(k) or "") for k in ("MediaName", "IORegistryEntryName")).lower()
        if str(d.get("BusProtocol") or "") == "Secure Digital" or "card reader" in named or "cardreader" in named:
            got = True
    _remember(_REMOVABLE, key, got, d is not None)
    return got


def cards():
    out = []
    for v in volumes():
        try:
            if not v["system"] and (Path(v["path"]) / "DCIM").is_dir():
                out.append(v)
        except OSError:
            pass
    return out


def volume_by_name(name):
    want = str(name).strip().strip("/\\").lower()
    if not want:
        return None
    for v in volumes():
        letter = v["path"].rstrip("\\/").lower() if WINDOWS else None
        if want in (v["name"].lower(), v["shown"].lower()) or (letter and want in (letter, letter.rstrip(":"))):
            return v
    return None


def volume_id(path):
    if not WINDOWS:
        return None
    drive = os.path.splitdrive(os.path.abspath(str(path)))[0].upper()
    for v in volumes():
        if v["path"].upper().startswith(drive):
            return v["id"]
    return None


def drive_root(letter_or_path):
    s = str(letter_or_path)
    if WINDOWS and re.fullmatch(r"[A-Za-z]:", s.strip()):
        return Path(s.strip() + "\\")
    return Path(s)


_WINDOWS_FOLDERS = {"Pictures": "My Pictures", "Desktop": "Desktop", "Music": "My Music", "Documents": "Personal",
                    "Videos": "My Video", "Downloads": "{374DE290-123F-4565-9164-39C4925E467B}"}


def known_folder(name):
    pretend = os.environ.get("STUDIO_FOLDERS_FOR_TESTS")
    if pretend:
        return Path(pretend) / name
    if WINDOWS:
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as key:
                value, _ = winreg.QueryValueEx(key, _WINDOWS_FOLDERS.get(name, name))
            p = Path(os.path.expandvars(value))
            if p.is_dir():
                return p
        except Exception:
            pass
    return Path.home() / name


def no_windows():
    return bool(os.environ.get("STUDIO_NO_WINDOWS_FOR_TESTS"))


TRASH_WORD = "the Recycle Bin" if WINDOWS else "the Trash"
TRASH_BACK = ("open the Recycle Bin in File Explorer and choose Restore" if WINDOWS
              else "open the Trash in Finder and choose Put Back")
CANT_TRASH = f"I couldn't move that to {TRASH_WORD}."
TRASH_GONE = "That isn't where it was anymore."
TRASH_LINK = "That's a link to somewhere else, so it stays where it is."
TRASH_OUTSIDE = "That isn't in the folder it should be in, so it stays where it is."
TRASH_NO_BIN = f"That drive has no {TRASH_WORD.split(' ', 1)[1]} to put it in, so it stays where it is."
TRASH_LONG = f"That name is too long for Windows to move it to {TRASH_WORD}, so it stays where it is."

_SEPS = "/\\" if WINDOWS else "/"


def trash_for_tests():
    return os.environ.get("STUDIO_TRASH_FOR_TESTS") or ""


def _within(parent, folder):
    if WINDOWS:
        parent, folder = os.path.normcase(parent), os.path.normcase(folder)
    return parent == folder or parent.startswith(folder.rstrip(_SEPS) + os.sep)


def _trash_place(path):
    try:
        if MAC:
            here = os.stat(path).st_dev
            if here == os.stat(Path.home()).st_dev:
                return "" if os.path.isdir(Path.home() / ".Trash") else TRASH_NO_BIN
            top = os.path.dirname(path)
            while True:
                up = os.path.dirname(top)
                if up == top or os.stat(up).st_dev != here:
                    break
                top = up
            return "" if os.path.isdir(os.path.join(top, ".Trashes")) else TRASH_NO_BIN
        if WINDOWS:
            drive = os.path.splitdrive(os.path.abspath(path))[0]
            if not drive:
                return TRASH_NO_BIN
            return "" if os.path.isdir(os.path.join(drive + os.sep, "$Recycle.Bin")) else TRASH_NO_BIN
    except OSError:
        return TRASH_NO_BIN
    return CANT_TRASH


def trash_check(path, inside):
    path, inside = str(path), str(inside)
    if not (os.path.isabs(path) and os.path.isabs(inside)) or path[-1] in _SEPS:
        return False, TRASH_OUTSIDE
    if any(part in (".", "..") for part in re.split(r"[\\/]" if WINDOWS else "/", path)):
        return False, TRASH_OUTSIDE
    if not os.path.lexists(path):
        return False, TRASH_GONE
    if os.path.islink(path):
        return False, TRASH_LINK
    if os.path.islink(inside.rstrip(_SEPS) or inside) or not os.path.isdir(inside):
        return False, TRASH_OUTSIDE
    try:
        folder = os.path.realpath(inside)
        parent = os.path.realpath(os.path.dirname(path))
    except OSError:
        return False, TRASH_OUTSIDE
    if not _within(parent, folder):
        return False, TRASH_OUTSIDE
    if path_too_long(path, folder=os.path.isdir(path)):
        return False, TRASH_LONG
    if trash_for_tests():
        return True, ""
    if no_windows():
        return False, CANT_TRASH
    why = _trash_place(path)
    if why:
        return False, why
    return True, ""


def _trash_mac(path):
    script = ["on run argv",
              "set f to POSIX file (item 1 of argv) as alias",
              'tell application "Finder"',
              "set t to delete f",
              "return POSIX path of (t as alias)",
              "end tell",
              "end run"]
    cmd = ["osascript"]
    for line in script:
        cmd += ["-e", line]
    r = subprocess.run(cmd + [path], capture_output=True, encoding="utf-8", errors="replace", timeout=30)
    out = (r.stdout or "").strip()
    return r.returncode == 0 and ("/.Trash/" in out or "/.Trashes/" in out)


def _recycle(path):
    import ctypes
    from ctypes import wintypes

    class SHFILEOPSTRUCTW(ctypes.Structure):
        if ctypes.sizeof(ctypes.c_void_p) == 4:
            _pack_ = 1
        _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT), ("pFrom", wintypes.LPCWSTR),
                    ("pTo", wintypes.LPCWSTR), ("fFlags", ctypes.c_ushort), ("fAnyOperationsAborted", wintypes.BOOL),
                    ("hNameMappings", ctypes.c_void_p), ("lpszProgressTitle", wintypes.LPCWSTR)]

    FO_DELETE, FOF_SILENT, FOF_NOCONFIRMATION, FOF_ALLOWUNDO, FOF_NOERRORUI = 3, 0x4, 0x10, 0x40, 0x400
    buf = ctypes.create_unicode_buffer(path + "\0")
    op = SHFILEOPSTRUCTW()
    op.hwnd = None
    op.wFunc = FO_DELETE
    op.pFrom = ctypes.cast(buf, wintypes.LPCWSTR)
    op.pTo = None
    op.fFlags = FOF_ALLOWUNDO | FOF_NOCONFIRMATION | FOF_SILENT | FOF_NOERRORUI
    op.fAnyOperationsAborted = False
    op.hNameMappings = None
    op.lpszProgressTitle = None
    sh = ctypes.windll.shell32.SHFileOperationW
    sh.argtypes = [ctypes.POINTER(SHFILEOPSTRUCTW)]
    sh.restype = ctypes.c_int
    code = sh(ctypes.byref(op))
    return code if code else (1 if op.fAnyOperationsAborted else 0)


def _trash_pc(path):
    return _recycle(os.path.abspath(path)) == 0


def _into_test_trash(path, folder):
    folder = str(folder)
    os.makedirs(folder, exist_ok=True)
    name = os.path.basename(path)
    stem, ext = os.path.splitext(name) if os.path.isfile(path) else (name, "")
    dst, n = os.path.join(folder, name), 2
    while os.path.lexists(dst):
        dst = os.path.join(folder, f"{stem} {n}{ext}")
        n += 1
    rename(path, dst)
    return dst


def trash(path, inside):
    ok, words = trash_check(path, inside)
    if not ok:
        return False, words
    path = str(path)
    try:
        if trash_for_tests():
            _into_test_trash(path, trash_for_tests())
        elif no_windows():
            return False, CANT_TRASH
        elif MAC:
            if not _trash_mac(path):
                return False, CANT_TRASH
        elif WINDOWS:
            if not _trash_pc(path):
                return False, CANT_TRASH
        else:
            return False, CANT_TRASH
    except (OSError, subprocess.SubprocessError, ValueError, AttributeError):
        return False, CANT_TRASH
    if os.path.lexists(path):
        return False, CANT_TRASH
    return True, ""


def trash_many(paths, inside):
    seen, todo = set(), []
    for p in paths:
        p = str(p)
        if p not in seen:
            seen.add(p)
            todo.append(p)
    for p in todo:
        ok, words = trash_check(p, inside)
        if not ok:
            return False, words, [], todo
    moved = []
    for i, p in enumerate(todo):
        ok, words = trash(p, inside)
        if not ok:
            return False, words, moved, todo[i:]
        moved.append(p)
    return True, "", moved, []


def pick_folder(prompt):
    if no_windows():
        chosen = os.environ.get("STUDIO_PICK_FOLDER_FOR_TESTS")
        return (chosen, "") if chosen else (None, "cancelled")
    try:
        if MAC:
            script = ('tell application "System Events" to activate\n'
                      f'set f to choose folder with prompt "{prompt}"\n'
                      'POSIX path of f')
            r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=300)
            folder = r.stdout.strip()
            if r.returncode == 0 and folder:
                return folder, ""
            return None, "cancelled" if "-128" in (r.stderr or "") else "the folder window did not open"
        if WINDOWS:
            ps = ("Add-Type -AssemblyName System.Windows.Forms; "
                  "$d = New-Object System.Windows.Forms.FolderBrowserDialog; "
                  "$d.Description = $env:ASSISTANT_PICK_PROMPT; $d.ShowNewFolderButton = $false; "
                  "$top = New-Object System.Windows.Forms.Form; $top.TopMost = $true; "
                  "if ($d.ShowDialog($top) -eq 'OK') { "
                  "Write-Output ('::folder::' + [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($d.SelectedPath))) "
                  "} else { Write-Output '::cancelled::' }")
            env = dict(os.environ, ASSISTANT_PICK_PROMPT=prompt)
            r = subprocess.run(["powershell", "-NoProfile", "-STA", "-Command", ps], capture_output=True,
                               timeout=300, env=env)
            return _picked(r.returncode, r.stdout)
    except (OSError, subprocess.SubprocessError):
        pass
    return None, "the folder window did not open"


_B64_LINE = re.compile(r"[A-Za-z0-9+/]*={0,2}")


def _picked(code, out, file=False):
    import base64
    out = out or b""
    if out[:2] in (b"\xff\xfe", b"\xfe\xff") or b"\x00" in out[:64]:
        text = out.decode("utf-16", "replace")
    else:
        text = out.decode("utf-8", "replace")
    text = text.replace("\ufeff", "")
    if "::cancelled::" in "".join(text.split()):
        return None, "cancelled"
    if code == 0 and "::folder::" in text:
        lines = text.split("::folder::", 1)[1].splitlines() or [""]
        got = []
        for i, line in enumerate(lines):
            line = line.strip()
            if not _B64_LINE.fullmatch(line) or (i and not line):
                break
            got.append(line)
            if line.endswith("="):
                break
        try:
            folder = base64.b64decode("".join(got), validate=True).decode("utf-8")
        except ValueError:
            folder = ""
        if file == "many":
            many = [f for f in folder.splitlines() if f and Path(f).is_file()]
            if many:
                return many, ""
        elif folder and (Path(folder).is_file() if file else Path(folder).is_dir()):
            return folder, ""
    return None, "the folder window did not open"


VIDEO_PICKS = ("mov", "mp4", "m4v")


def pick_file(prompt, endings=VIDEO_PICKS):
    endings = tuple(e for e in endings if isinstance(e, str) and e.isalnum())
    if no_windows():
        chosen = os.environ.get("STUDIO_PICK_FILE_FOR_TESTS")
        return (chosen, "") if chosen else (None, "cancelled")
    try:
        if MAC:
            kinds = ", ".join('"%s"' % e for e in endings)
            script = ('tell application "System Events" to activate\n'
                      f'set f to choose file with prompt "{prompt}"' + (f" of type {{{kinds}}}" if kinds else "") + "\n"
                      'POSIX path of f')
            r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=300)
            chosen = r.stdout.strip()
            if r.returncode == 0 and chosen:
                return chosen, ""
            return None, "cancelled" if "-128" in (r.stderr or "") else "the file window did not open"
        if WINDOWS:
            ps = ("Add-Type -AssemblyName System.Windows.Forms; "
                  "$d = New-Object System.Windows.Forms.OpenFileDialog; "
                  "$d.Title = $env:ASSISTANT_PICK_PROMPT; $d.Filter = $env:ASSISTANT_PICK_FILTER; $d.Multiselect = $false; "
                  "$top = New-Object System.Windows.Forms.Form; $top.TopMost = $true; "
                  "if ($d.ShowDialog($top) -eq 'OK') { "
                  "Write-Output ('::folder::' + [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($d.FileName))) "
                  "} else { Write-Output '::cancelled::' }")
            stars = ";".join("*." + e for e in endings) or "*.*"
            env = dict(os.environ, ASSISTANT_PICK_PROMPT=prompt, ASSISTANT_PICK_FILTER=f"Videos ({stars})|{stars}")
            r = subprocess.run(["powershell", "-NoProfile", "-STA", "-Command", ps], capture_output=True,
                               timeout=300, env=env)
            got, why = _picked(r.returncode, r.stdout, file=True)
            return got, ("the file window did not open" if why and why != "cancelled" else why)
    except (OSError, subprocess.SubprocessError):
        pass
    return None, "the file window did not open"


PHOTO_PICKS = ("jpg", "jpeg", "heic", "png", "webp")


def pick_files(prompt, endings=PHOTO_PICKS + VIDEO_PICKS):
    endings = tuple(e for e in endings if isinstance(e, str) and e.isalnum())
    if no_windows():
        chosen = os.environ.get("STUDIO_PICK_FILES_FOR_TESTS")
        if chosen:
            try:
                got = [f for f in json.loads(chosen) if isinstance(f, str) and f]
            except ValueError:
                got = []
            if got:
                return got, ""
        return None, "cancelled"
    try:
        if MAC:
            kinds = ", ".join('"%s"' % e for e in endings)
            script = ('tell application "System Events" to activate\n'
                      f'set fs to choose file with prompt "{prompt}"' + (f" of type {{{kinds}}}" if kinds else "")
                      + " with multiple selections allowed\n"
                      'set out to ""\n'
                      "repeat with f in fs\n"
                      "set out to out & POSIX path of f & linefeed\n"
                      "end repeat\n"
                      "out")
            r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=600)
            got = [f for f in (r.stdout or "").splitlines() if f.strip()]
            if r.returncode == 0 and got:
                return got, ""
            return None, "cancelled" if "-128" in (r.stderr or "") else "the file window did not open"
        if WINDOWS:
            ps = ("Add-Type -AssemblyName System.Windows.Forms; "
                  "$d = New-Object System.Windows.Forms.OpenFileDialog; "
                  "$d.Title = $env:ASSISTANT_PICK_PROMPT; $d.Filter = $env:ASSISTANT_PICK_FILTER; $d.Multiselect = $true; "
                  "$top = New-Object System.Windows.Forms.Form; $top.TopMost = $true; "
                  "if ($d.ShowDialog($top) -eq 'OK') { "
                  "Write-Output ('::folder::' + [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes(($d.FileNames -join \"`n\")))) "
                  "} else { Write-Output '::cancelled::' }")
            stars = ";".join("*." + e for e in endings) or "*.*"
            env = dict(os.environ, ASSISTANT_PICK_PROMPT=prompt, ASSISTANT_PICK_FILTER=f"Photos and videos ({stars})|{stars}")
            r = subprocess.run(["powershell", "-NoProfile", "-STA", "-Command", ps], capture_output=True,
                               timeout=600, env=env)
            got, why = _picked(r.returncode, r.stdout, file="many")
            return got, ("the file window did not open" if why and why != "cancelled" else why)
    except (OSError, subprocess.SubprocessError):
        pass
    return None, "the file window did not open"


_CANT_ASK_REVOKED = ("0x80092012", "0x80092013", "crypt_e_no_revocation_check", "crypt_e_revocation_offline",
                     "cert_trust_revocation_status_unknown", "cert_trust_is_offline_revocation")
_WITHDRAWN = ("0x80092010", "crypt_e_revoked", "cert_trust_is_revoked")


def _as_text(b):
    if b is None:
        return ""
    return b.decode("utf-8", "replace") if isinstance(b, (bytes, bytearray)) else str(b)


def _rewinder(src):
    if src is None or (isinstance(src, int) and src < 0):
        return None
    try:
        if isinstance(src, int):
            pos = os.lseek(src, 0, os.SEEK_CUR)
            return lambda: os.lseek(src, pos, os.SEEK_SET)
        pos = src.tell()
        return lambda: src.seek(pos)
    except (AttributeError, OSError, ValueError):
        return False


def cant_ask_revoked(code, err):
    err = _as_text(err).lower()
    return WINDOWS and code in (35, 60) and any(m in err for m in _CANT_ASK_REVOKED) and not any(m in err for m in _WITHDRAWN)


def run_curl(cmd, **kw):
    if not WINDOWS or isinstance(cmd, (str, bytes)):
        return subprocess.run(cmd, **kw)
    cmd = list(cmd)
    check = kw.pop("check", False)
    rewind = _rewinder(kw.get("stdin"))
    r = subprocess.run(cmd, **kw)
    err = _as_text(r.stderr).lower()
    if (r.returncode in (35, 60) and any(m in err for m in _CANT_ASK_REVOKED)
            and not any(m in err for m in _WITHDRAWN) and rewind is not False):
        try:
            if rewind:
                rewind()
            again = subprocess.run(cmd[:1] + ["--ssl-revoke-best-effort"] + cmd[1:], **kw)
        except (OSError, ValueError):
            again = None
        if again is not None and not (again.returncode == 2
                                      and "ssl-revoke-best-effort" in _as_text(again.stderr).lower()):
            r = again
    if check:
        r.check_returncode()
    return r


SET_UP_PC = "One free add-on fixes that. Tell the Assistant: set up my PC."
NO_PREVIEW = ("I can't play this video on this PC yet, so it can't give you a clip here. " + SET_UP_PC)
HEVC_HELP = ("This video is in the iPhone's High Efficiency format (HEVC), which I can't play on this PC yet, so it "
             "can't give you a clip here. " + SET_UP_PC)
VIDEO_STOPPED_PC = ("Windows won't let the add-on that reads videos run, so I can't play this one or look through it "
                    "here. A video saved in H.264 (an iPhone set to Most Compatible) plays without it.")
NO_LOOK_STOPPED_PC = ("Windows won't let the add-on that reads videos run on this PC, so I can't look through your videos for "
                      "you. Find the moments yourself below: play a video, then press Start here and End here.")
NO_STILLS_STOPPED_PC = ("Windows won't let the add-on that reads videos run on this PC, so I can't take stills from a video here.")
NO_LOOK_PC = ("On this PC I can't look through your videos for you yet. " + SET_UP_PC + " Or find the moments yourself "
              "below: play a video or drag along its timeline, then press Start here and End here.")
WATCH_PC_HTML = ("Play your footage, or drag along the timeline to find a moment. Then make your clips with "
                 "<b>Start here</b> and <b>End here</b>, and press <b>Add clip</b>.")
NOT_LOOKED_PC_HTML = ("Make your clips in step 1: play a video, press <b>Start here</b> and <b>End here</b>, then "
                      "<b>Add clip</b>. Or choose <b>Just photos</b>.")
MOMENTS_PC = "Your clips show up here: the ones you add with Start here and End here."
NO_NAMES_PC = ("I can't take stills from a video on this PC yet, so I can't see your clips to name them here. One free "
               "add-on fixes that: \"set up my PC\".")
NO_LOOK_CHAT = ("I can't take stills from a video on this PC yet, so I can't look through footage here. One free add-on "
                "fixes that: \"set up my PC\".")

NO_VIDEO_PC = ("Saving a finished video isn't on a PC yet: it needs a part only a Mac has today. Make this one in "
               "CapCut works here, and your words go with it.")

NO_TALKING_PC = ("Talking reels need a 64-bit PC, and this one (or its Python) is 32-bit. Your photo reel, carousel and "
                 "stories all work here.")
TALKING_SETUP_PC = ("Turning your talking into a script needs a free add-on on this PC first (about 600 MB, just once). "
                    "Tell the Assistant: set up talking reels.")
TALKING_SETUP_SAY = "Set up talking reels"
TALKING_STOPPED_PC = ("Windows won't let the add-on that turns talking into words run on this PC, so I can't make a script "
                      "here. Your photo reel, carousel and stories all work.")
TALKING_MEMORY_PC = ("This PC is low on memory just now. Close a few programs, then press Edit my video again.")

NO_TAGS_PC = ("On a PC, search finds your photos by shoot name and by anything the Assistant has described. "
              "To have them described, copy this into the chat:")

_SCRIPTS = set()
_SCRIPTS_LOCK = threading.Lock()


def mac_javascript(script, args=(), timeout=120, pass_fds=()):
    if not MAC:
        return None
    p = subprocess.Popen(["osascript", "-l", "JavaScript", "-e", script, *[str(a) for a in args]],
                         stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         encoding="utf-8", errors="replace", pass_fds=tuple(pass_fds))
    with _SCRIPTS_LOCK:
        _SCRIPTS.add(p)
    try:
        try:
            out, err = p.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            p.kill()
            p.communicate()
            raise
        except BaseException:
            p.kill()
            p.wait()
            raise
        return p.returncode, out, err
    finally:
        with _SCRIPTS_LOCK:
            _SCRIPTS.discard(p)


def run_program(cmd, timeout, cwd=None):
    kw = {"creationflags": 0x08000000 | 0x00004000} if WINDOWS else {}
    p = subprocess.Popen([str(c) for c in cmd], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         cwd=cwd, **kw)
    with _SCRIPTS_LOCK:
        _SCRIPTS.add(p)
    try:
        try:
            out, err = p.communicate(timeout=timeout)
        except BaseException:
            p.kill()
            p.communicate()
            raise
        return p.returncode, out, (err or b"").decode("utf-8", "replace")
    finally:
        with _SCRIPTS_LOCK:
            _SCRIPTS.discard(p)


def stop_scripts():
    with _SCRIPTS_LOCK:
        running = list(_SCRIPTS)
    for p in running:
        try:
            p.kill()
            p.wait(timeout=5)
        except Exception:
            pass


def open_local(url, timeout=1):
    import urllib.request
    return urllib.request.build_opener(urllib.request.ProxyHandler({})).open(url, timeout=timeout)


_DRIVE_IDS = {}


def _drive_id(vol):
    if vol.get("id"):
        return str(vol["id"])
    if not MAC or _pretend_volumes() is not None:
        return None
    key = _drive_key(vol)
    known, got = _remembered(_DRIVE_IDS, key)
    if known:
        return got
    d = _diskutil(vol["path"])
    got = (d.get("VolumeUUID") or None) if d is not None else None
    _remember(_DRIVE_IDS, key, got, d is not None)
    return got


def _under(path, root):
    p, r = os.path.abspath(str(path)), os.path.abspath(str(root)).rstrip("/\\")
    a, b = (p.lower(), r.lower()) if WINDOWS else (p, r)
    if a == b:
        return ""
    if a.startswith(b + os.sep) or (WINDOWS and a.startswith(b + "/")):
        return p[len(r) + 1:].replace("\\", "/")
    return None


def drive_of(path):
    best, rel = None, None
    for v in volumes():
        got = _under(path, v["path"])
        if got is not None and (best is None or len(str(v["path"])) > len(str(best["path"]))):
            best, rel = v, got
    if best is None or best.get("system"):
        return None
    return {"name": best["name"], "shown": best["shown"], "id": _drive_id(best), "rel": rel}


def drive_there(drive, strict=False):
    if not isinstance(drive, dict):
        return None
    name = str(drive.get("name") or "")
    for v in volumes():
        if v.get("system"):
            continue
        if drive.get("id"):
            vid = _drive_id(v)
            if vid:
                if str(vid) == str(drive["id"]):
                    return str(v["path"])
                continue
            if strict:
                continue
        if name and v["name"] == name:
            return str(v["path"])
    return None


def _under_spelled(path, root, loose=False):
    got = _under(path, root)
    if got is not None or WINDOWS:
        return got
    p, r = os.path.abspath(str(path)), os.path.abspath(str(root)).rstrip("/")
    pp, rp = p.split("/"), r.split("/")
    if len(pp) < len(rp):
        return None
    a, b = [name_key(x) for x in pp[:len(rp)]], [name_key(x) for x in rp]
    if a != b:
        if not loose or [x.casefold() for x in a] != [x.casefold() for x in b]:
            return None
        try:
            if not os.path.samefile("/".join(pp[:len(rp)]) or "/", r or "/"):
                return None
        except OSError:
            return None
    return "/".join(pp[len(rp):])


def _volume_at(path):
    rows = volumes()
    for loose in (False, True):
        for spell in (lambda x: os.path.abspath(str(x)), lambda x: os.path.realpath(str(x))):
            best, rel = None, None
            for v in rows:
                got = _under_spelled(spell(path), spell(v["path"]), loose)
                if got is not None and (best is None or len(str(v["path"])) > len(str(best["path"]))):
                    best, rel = v, got
            if best is not None:
                return best, rel
        if WINDOWS:
            break
    return None, None


def _mount_of(path):
    try:
        p = os.path.realpath(str(path))
        while not os.path.exists(p):
            up = os.path.dirname(p)
            if up == p:
                return None
            p = up
        while not os.path.ismount(p):
            up = os.path.dirname(p)
            if up == p:
                break
            p = up
        return p
    except OSError:
        return None


def drive_id(path):
    row, _ = _volume_at(path)
    if row is None or row.get("system"):
        return None
    try:
        return _drive_id(row)
    except Exception:
        return None


def copy_times(src, dst):
    try:
        st = os.stat(src)
        os.utime(dst, ns=(st.st_atime_ns, st.st_mtime_ns))
        return True
    except (OSError, ValueError, OverflowError):
        return False


_UF_IMMUTABLE = 0x00000002
_FILE_ATTRIBUTE_READONLY = 0x1


def locked_mark(path):
    try:
        st = os.lstat(path)
        if WINDOWS:
            return bool(getattr(st, "st_file_attributes", 0) & _FILE_ATTRIBUTE_READONLY)
        return bool(getattr(st, "st_flags", 0) & _UF_IMMUTABLE)
    except OSError:
        return False


def clear_lock_mark(path):
    if not locked_mark(path):
        return False
    try:
        if WINDOWS:
            import stat as _stat
            os.chmod(path, _stat.S_IREAD | _stat.S_IWRITE)
        else:
            os.chflags(path, os.lstat(path).st_flags & ~_UF_IMMUTABLE)
    except (OSError, AttributeError):
        return False
    return not locked_mark(path)


def flush_drive(path):
    p = str(path)
    if MAC:
        try:
            import ctypes
            import ctypes.util
            libc = ctypes.CDLL(ctypes.util.find_library("c"), use_errno=True)
            libc.sync_volume_np.argtypes = [ctypes.c_char_p, ctypes.c_int]
            if libc.sync_volume_np(os.fsencode(p), 0x01 | 0x02) == 0:
                return True
        except Exception:
            pass
    try:
        fd = os.open(p, os.O_RDWR if WINDOWS else os.O_RDONLY)
    except OSError:
        return False
    try:
        if MAC:
            try:
                import fcntl
                fcntl.fcntl(fd, fcntl.F_FULLFSYNC)
                return True
            except (OSError, ImportError, AttributeError):
                pass
        try:
            os.fsync(fd)
            return True
        except OSError:
            return False
    finally:
        try:
            os.close(fd)
        except OSError:
            pass


def read_past_memory(f):
    if not MAC:
        return False
    try:
        import fcntl
        fcntl.fcntl(f.fileno(), fcntl.F_NOCACHE, 1)
        return True
    except (OSError, ImportError, AttributeError, ValueError):
        return False


FAT_FILE_LIMIT = 4 * 1024 ** 3 - 1
_DISK_FACTS = {}


def _disk_facts(path):
    mount = _mount_of(path)
    if not mount:
        return {}
    d = disk(mount)
    key = _drive_key({"path": mount, "total": d[0] if d else None})
    known, got = _remembered(_DISK_FACTS, key)
    if known:
        return got
    info = _diskutil(mount)
    got = {}
    if info is not None:
        stores = sorted({re.sub(r"s\d+$", "", str(x.get("APFSPhysicalStore") or ""))
                         for x in (info.get("APFSPhysicalStores") or []) if isinstance(x, dict)} - {""})
        got = {"format": str(info.get("FilesystemName") or info.get("FilesystemType") or ""),
               "device": "+".join(stores) or str(info.get("ParentWholeDisk") or "")}
    _remember(_DISK_FACTS, key, got, info is not None)
    return got


def _is_fat(fmt):
    f = str(fmt or "").lower().replace("-", "").replace(" ", "").replace("_", "")
    return bool(f) and "exfat" not in f and (f.startswith("fat") or "msdos" in f or f.endswith("fat32") or f.endswith("fat16"))


def file_limit(path):
    try:
        row, _ = _volume_at(path)
        fmt = row.get("format") if row else None
        if fmt is None and MAC and _pretend_volumes() is None:
            fmt = _disk_facts(path).get("format")
        return FAT_FILE_LIMIT if _is_fat(fmt) else None
    except Exception:
        return None


def read_only(path):
    try:
        if _pretend_volumes() is not None:
            row, _ = _volume_at(path)
            if row is not None and row.get("read_only") is not None:
                return bool(row["read_only"])
        if WINDOWS:
            import ctypes
            root = os.path.splitdrive(os.path.abspath(str(path)))[0] + "\\"
            flags = ctypes.c_ulong(0)
            k = ctypes.windll.kernel32
            old = k.SetErrorMode(1)
            try:
                ok = k.GetVolumeInformationW(ctypes.c_wchar_p(root), None, 0, None, None, ctypes.byref(flags), None, 0)
            finally:
                k.SetErrorMode(old)
            return bool(flags.value & 0x00080000) if ok else None
        st = os.statvfs(str(path))
        return bool(st.f_flag & getattr(os, "ST_RDONLY", 1))
    except Exception:
        return None


def same_device(a, b):
    try:
        if _pretend_volumes() is not None:
            ra, rb = _volume_at(a)[0], _volume_at(b)[0]
            if ra is None or rb is None:
                return None
            if ra["path"] == rb["path"]:
                return True
            if ra.get("device") is None or rb.get("device") is None:
                return None
            return ra["device"] == rb["device"]
        if not MAC:
            return None
        ma, mb = _mount_of(a), _mount_of(b)
        if not ma or not mb:
            return None
        if ma == mb:
            return True
        da, db = _disk_facts(ma).get("device"), _disk_facts(mb).get("device")
        if not da or not db:
            return None
        return da == db
    except Exception:
        return None


def name_key(name):
    import unicodedata
    return unicodedata.normalize("NFC", str(name))


def listing(folder):
    try:
        return set(os.listdir(str(folder)))
    except OSError:
        return None


def same_entry(a, b, names=None):
    na, nb = os.path.basename(str(a).rstrip("/\\")), os.path.basename(str(b).rstrip("/\\"))
    if names is None:
        names = listing(os.path.dirname(str(a).rstrip("/\\")) or ".")
    if names is None:
        return False

    def fold(n):
        return name_key(n).casefold()

    def listed(n):
        if n in names:
            return n
        same = [x for x in names if name_key(x) == name_key(n)]
        return same[0] if len(same) == 1 else None
    if fold(na) != fold(nb):
        return False
    ea, eb = listed(na), listed(nb)
    if ea is not None and eb is not None:
        return ea == eb
    if ea is not None or eb is not None:
        return True
    return len([x for x in names if fold(x) == fold(na)]) == 1


def own_disk_full(folder, need=50 * 1024 * 1024):
    pretend = os.environ.get("STUDIO_OWN_DISK_FREE_FOR_TESTS")
    if pretend:
        try:
            free = int(pretend)
        except ValueError:
            free = None
    else:
        try:
            p = os.path.abspath(str(folder))
            while not os.path.isdir(p):
                up = os.path.dirname(p)
                if up == p:
                    break
                p = up
            free = free_bytes(p)
        except OSError:
            free = None
    if free is None or free >= need:
        return None
    return OWN_DISK_FULL


OWN_DISK_FULL = f"Your {COMPUTER}'s own disk is full. Free some space, then try again."

MORE_RAW = (".3fr", ".fff", ".iiq", ".x3f", ".erf", ".mef", ".mos", ".mrw", ".kdc", ".dcr", ".srf", ".sr2", ".rwl",
            ".gpr", ".nrw", ".hif")
MORE_VIDEO = ()


_SF_DATALESS = 0x40000000
_RECALL = 0x00400000 | 0x00040000


def _cloud_pretend():
    where = os.environ.get("STUDIO_CLOUD_FOR_TESTS")
    if not where:
        return None
    import json
    try:
        d = json.loads(Path(where).read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def cloud_stub(path):
    p = Path(str(path))
    try:
        stub = p.with_name("." + p.name + ".icloud")
        return stub if stub.is_file() else None
    except OSError:
        return None


def cloud_only(path):
    pretend = _cloud_pretend()
    if pretend is not None:
        return str(path) in [str(x) for x in pretend.get("cloud") or []]
    try:
        st = os.stat(str(path))
    except OSError:
        return cloud_stub(path) is not None
    if MAC:
        return bool(getattr(st, "st_flags", 0) & _SF_DATALESS)
    if WINDOWS:
        return bool(getattr(st, "st_file_attributes", 0) & _RECALL)
    return False


def cloud_percent(path):
    pretend = _cloud_pretend()
    if pretend is not None:
        n = (pretend.get("percent") or {}).get(str(path))
        return int(n) if isinstance(n, (int, float)) and 0 <= n <= 100 else None
    return None


def online():
    pretend = _cloud_pretend()
    if pretend is not None:
        return not pretend.get("offline")
    if not MAC:
        return None
    try:
        import subprocess
        r = subprocess.run(["/usr/sbin/scutil", "-r", "icloud.com"], capture_output=True, encoding="utf-8",
                           errors="replace", timeout=5)
        out = (r.stdout or "").strip().lower()
        if not out:
            return None
        return "reachable" in out and "not reachable" not in out
    except Exception:
        return None


def cloud_fetch(path):
    pretend = _cloud_pretend()
    if pretend is not None:
        try:
            with open(os.environ["STUDIO_CLOUD_FOR_TESTS"] + ".asked", "a", encoding="utf-8") as f:
                f.write(str(path) + "\n")
        except OSError:
            pass
        return not pretend.get("offline")
    if not MAC:
        return False
    try:
        import subprocess
        tool = Path("/usr/bin/brctl")
        if not tool.is_file():
            return False
        target = cloud_stub(path) or path
        r = subprocess.run([str(tool), "download", str(target)], capture_output=True, timeout=20)
        return r.returncode == 0
    except Exception:
        return False


def _gb(n):
    return f"{n / 1e12:.1f} TB" if n >= 1e12 else f"{n / 1e9:.0f} GB"


def main():
    from datetime import datetime
    utf8_output()
    print(f"This is a {COMPUTER}. Python {sys.version.split()[0]}. Text goes out as {sys.stdout.encoding}.")
    print("A date in words:", strftime(datetime(2026, 11, 6, 9, 5), "%A, %B %-d, %Y at %-I:%M %p"))
    vols = volumes()
    print(f"Drives plugged in: {len(vols)}")
    for v in vols:
        kind = "this computer's own disk" if v["system"] else ("a card or removable drive" if v["removable"] else "a drive")
        print(f"  {v['shown']}: {_gb(v['total'])}, {_gb(v['free'])} free, {kind}")
    c = cards()
    print("Memory card in: " + (", ".join(v["shown"] for v in c) if c else "none"))
    print("Pictures folder:", known_folder("Pictures"))
    home = disk(Path.home())
    print("Room where your home folder is:", _gb(home[1]) + " free" if home else "could not ask")
    for tool, what in (("sips", "the Mac's picture tool"), ("afconvert", "the Mac's sound tool"), ("ffmpeg", "ffmpeg"),
                       ("curl", "curl"), ("powershell", "PowerShell")):
        print(f"  {what}: {'here' if shutil.which(tool) else 'not here'}")
    try:
        import PIL
        print("  Pillow (pictures on a PC):", PIL.__version__)
    except ImportError:
        print("  Pillow (pictures on a PC): not here")
    if WINDOWS:
        import addons
        for name, what in (("pillow-heif", "iPhone photos on a PC"), ("imageio-ffmpeg", "videos on a PC")):
            print(f"  {name} ({what}): {addons.version(name) or 'not here'}")
    print("A name made safe:", safe_name('Card 10:30 / "aux". '), "|", safe_name("CON"))


def main_trash(path):
    utf8_output()
    path = os.path.abspath(path)
    ok, words = trash(path, os.path.dirname(path))
    print(f"In {TRASH_WORD} now. To get it back, {TRASH_BACK}." if ok else f"Not moved: {words}")
    return 0 if ok else 1


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "trash":
        sys.exit(main_trash(sys.argv[2]))
    main()
