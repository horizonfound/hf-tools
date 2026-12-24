#!/usr/bin/env python3
"""Everything that is different between a Mac and a Windows PC, in one place.

The Assistant was built on a Mac. Wherever a script needs something the two computers do differently
(how much room a drive has, which drives are plugged in, hiding a folder, writing "October 4" without
a zero, keeping the computer awake, starting a page server that stays up), it asks here, and this file
knows both ways. A script should never call a Mac-only tool itself. docs/pc-readiness-2026-11-06.md
is the list this file works through.

Nothing here has run on a real PC yet (Nov 6, 2026). The Mac side is what the scripts did before,
moved here unchanged. Every Windows branch is written from Microsoft's and Python's documentation and
fails quietly to a safe answer: an empty list, None, False. Never a guess.

    python3 this_computer.py          prints what it can see: a quick health check for a new computer
    python3 this_computer.py trash <path>   by hand only: moves that one file or folder to the computer's own Trash

The one rule on things of the photographer's (Nov 17): nothing of theirs is ever deleted. The only way anything of
theirs leaves its place is trash() here, which puts it in the computer's own Trash (Finder's on a Mac, the Recycle
Bin on a PC), where they can put it back themselves. No script calls os.remove, os.unlink, shutil.rmtree or rm on
anything of theirs, and no script writes a Trash of its own.

Not called platform.py on purpose: that name would hide Python's own module from every script here.
"""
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

# Words a photographer sees.
COMPUTER = "PC" if WINDOWS else ("Mac" if MAC else "computer")
FILES_APP = "File Explorer" if WINDOWS else ("Finder" if MAC else "the file manager")
APP_BAR = "the taskbar" if WINDOWS else "the Dock"
COPY_KEY = "Ctrl" if WINDOWS else "Option"

if WINDOWS:
    # Scripts started by other scripts (the page servers, a rename from the report) read and write UTF-8
    # whatever this PC's own default is. Read by Python when a process starts, so it reaches children only.
    os.environ.setdefault("PYTHONUTF8", "1")


# ---------------------------------------------------------------- text

def utf8_output():
    """Whatever a script prints goes out as UTF-8, so a name with an accent or an emoji in a caption never
    stops it. A Mac already does this; a PC uses an older code page for output unless told."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001  (a stream that was replaced, or closed)
            pass


# ---------------------------------------------------------------- dates in words

def strftime(when, fmt):
    """when.strftime(fmt), where %-d, %-I, %-m, %-H, %-M, %-S, %-j and %-y (the number without a leading
    zero) work on every computer. Windows does not know the %- spelling, so the number is put in here."""
    def number(m):
        return str(int(when.strftime("%" + m.group(1))))
    return when.strftime(re.sub(r"(?<!%)%-([dmHIMSjy])", number, fmt))


# ---------------------------------------------------------------- room on a drive

def disk(path):
    """(total bytes, free bytes) for the drive a folder is on, or None if it cannot be asked."""
    try:
        u = shutil.disk_usage(str(path))
        return u.total, u.free
    except (OSError, ValueError):
        return None


def free_bytes(path):
    d = disk(path)
    return d[1] if d else None


# ---------------------------------------------------------------- hiding the Assistant's own folders

def hide(path):
    """Out of sight in Finder or File Explorer. The name does not change, so every script still finds it.
    On a Mac a name starting with a dot is hidden already; on a PC nothing is hidden unless marked."""
    try:
        if MAC:
            subprocess.run(["chflags", "hidden", str(path)], check=False, capture_output=True)
        elif WINDOWS:
            subprocess.run(["attrib", "+h", str(path)], check=False, capture_output=True)
    except OSError:
        pass


# ---------------------------------------------------------------- names Windows refuses

_RESERVED = {"CON", "PRN", "AUX", "NUL"} | {f"COM{i}" for i in range(1, 10)} | {f"LPT{i}" for i in range(1, 10)}


def not_reserved(name):
    """The older name for unreserved(), kept so nothing that calls it breaks. It used to put the underscore at
    the very end ("aux.jpg_", "Nul. Family_"), which Windows still reads as AUX and NUL; now it is the same as
    unreserved(): "aux_.jpg", "Nul_. Family"."""
    return unreserved(name)


def unreserved(name):
    """The name, with an underscore straight after a word Windows keeps for itself, before any dot: "CON" ->
    "CON_", "Nul. Family" -> "Nul_. Family", "aux.jpg" -> "aux_.jpg". Windows reads a reserved word followed by
    a dot and anything at all as that word ("NUL.txt" is NUL), so an underscore at the very end would not help
    a name with a dot in it. Every other name comes back exactly as it was. The same on both computers, so a
    drive can move between them."""
    name = str(name)
    head, dot, rest = name.partition(".")
    word = head.rstrip()
    if word.strip().upper() not in _RESERVED:
        return name
    return word + "_" + head[len(word):] + dot + rest


def drive_words(path):
    """How to say which drive a folder is on when it is not there ("Plug in Big Kahuna"), or None."""
    parts = Path(path).parts
    if len(parts) > 2 and parts[1] == "Volumes":
        return parts[2]
    drive = os.path.splitdrive(str(path))[0]
    if WINDOWS and re.fullmatch(r"[A-Za-z]:", drive):
        return f"the drive that was {drive.upper()}"
    return None


def drive_called(path):
    """What to call the drive a folder is on while it IS plugged in: its name, "My Passport (E:)" on a PC, where
    drive_words can only say "the drive that was E:" (the words for one that has gone). None on the computer's own
    disk. A Mac: exactly drive_words, since a drive's name is in the path there."""
    if WINDOWS:   # unproven on a real PC
        try:
            row, _ = _volume_at(path)
        except (OSError, ValueError):
            row = None
        if row is not None:
            return None if row.get("system") else (row.get("shown") or row.get("name"))
    return drive_words(path)


def safe_name(name, limit=80, fallback="Untitled"):
    """A folder or file name every Mac, PC and cloud drive accepts: none of  \\ / : * ? " < > |  or control
    characters, no dot or space at the end, not one of the few names Windows keeps for itself (CON, AUX,
    NUL, COM1...), and not too long. The same on both computers, so a drive can move between them."""
    name = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', " ", str(name))
    name = re.sub(r"\s+", " ", name).strip(" .")[:limit].strip(" .")
    if not name:
        return fallback
    return unreserved(name)


# ---------------------------------------------------------------- staying awake

def keep_awake():
    """Ask a PC not to doze off while this process is working (it stops asking when the process ends).
    Like the Mac's caffeinate, it cannot stop a closed lid. On a Mac the long steps run under caffeinate
    instead (awake_command). True if the PC was asked."""
    if not WINDOWS:
        return False
    try:
        import ctypes
        ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001
        return bool(ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED))
    except Exception:  # noqa: BLE001
        return False


def awake_command(cmd):
    """The command to run for a long step so the computer stays awake through it."""
    if MAC and Path("/usr/bin/caffeinate").exists():
        return ["/usr/bin/caffeinate", "-i", *cmd]
    keep_awake()
    return list(cmd)


def awake_while(pid=None):
    """Keep the computer awake for as long as process `pid` lives (this process when none is given): for a long
    job that is already running and must stay the leader of its own process group, so awake_command (which puts
    caffeinate in front of it) will not do. A Mac: `caffeinate -i -w <pid>`, which ends by itself when that
    process does. A PC: keep_awake(). Like both, it cannot stop a closed lid. Returns the helper it started
    (a Mac) or None. Never raises."""
    pid = os.getpid() if pid is None else int(pid)
    if MAC and Path("/usr/bin/caffeinate").exists():
        try:
            return subprocess.Popen(["/usr/bin/caffeinate", "-i", "-w", str(pid)], stdin=subprocess.DEVNULL,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            return None
    keep_awake()
    return None


# ---------------------------------------------------------------- a server that outlives its starter

def popen_detached(cmd, **kw):
    """Start a process (a page's little server) that keeps running after the command that started it ends."""
    if WINDOWS:
        # unproven on a real PC. CREATE_NO_WINDOW gives the server a console of its own with no window, apart
        # from its starter's, so closing the starter's window does not end it; CREATE_NEW_PROCESS_GROUP keeps a
        # Ctrl+C there from reaching it. Not DETACHED_PROCESS (no console at all): then every helper the server
        # runs later (a rename from the report, the report rebuilt) would get a new console, which Windows shows
        # as a black window that flashes up, and closing that window would end the rename part way. Microsoft:
        # CREATE_NO_WINDOW "is ignored ... if used with ... DETACHED_PROCESS", so never the two together.
        CREATE_NO_WINDOW, CREATE_NEW_PROCESS_GROUP = 0x08000000, 0x00000200
        kw["creationflags"] = kw.get("creationflags", 0) | CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP
        kw.setdefault("stdin", subprocess.DEVNULL)
        kw.setdefault("close_fds", True)
    else:
        kw.setdefault("start_new_session", True)
    return subprocess.Popen(cmd, **kw)


# ---------------------------------------------------------------- saving over a file someone is reading

def replace(src, dst, tries=25):
    """os.replace that waits a moment on a PC when another program has the file open right then (a page
    server reading a list while a command saves it; the virus checker reading a file just written). A Mac
    never refuses. After about three seconds the refusal is passed on, never swallowed."""
    for i in range(tries):
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            if not WINDOWS or i == tries - 1:
                raise
            time.sleep(0.01 * (i + 1))


# ---------------------------------------------------------------- moving a file or folder on the same drive

class HeldOpen(PermissionError):
    """A PC would not move a file or a folder because another program has something in it open (Lightroom,
    a File Explorer window, the virus checker). Nothing moved in that one step. `words` is what to tell the
    photographer; str() keeps the details (which file, what Windows said) for the log and for Claude."""
    words = ("Something has a photo in this folder open (Lightroom, or a folder window). Close it and say go: "
             "nothing is lost, and running it again finishes the job.")

    def __init__(self, src, dst, cause):
        self.src, self.dst, self.cause = str(src), str(dst), cause
        self.winerror = getattr(cause, "winerror", None)
        super().__init__(13, f"another program has it open, so it could not be moved: {src} -> {dst} ({cause})")


def _patient(step, what, wait):
    """Run step(); on a PC, a refusal because something has the file open is tried again for `wait`
    seconds before it is passed on as HeldOpen. Any other error goes straight through, untouched."""
    # unproven on a real PC: written from Python's and Microsoft's documentation. A file or folder another
    # program holds open gives ERROR_SHARING_VIOLATION (32) or ERROR_ACCESS_DENIED (5), which Python raises
    # as PermissionError. "Already exists" is FileExistsError and "not there" FileNotFoundError: never retried.
    deadline = time.monotonic() + wait
    pause = 0.05
    while True:
        try:
            return step()
        except PermissionError as e:
            left = deadline - time.monotonic()
            if left <= 0:
                raise HeldOpen(what[0], what[1], e) from e
            time.sleep(min(pause, left))  # the last try comes right at the deadline
            pause = min(pause * 2, 0.5)


def rename(src, dst, wait=6.0):
    """Move a file or a folder to a new name on the same drive. On a Mac this is exactly os.rename.

    A PC refuses while another program has a file there open: Lightroom, a File Explorer window showing it,
    the virus checker reading a file just written. Most of those let go within a second, so the move is tried
    again for a few seconds; then HeldOpen (a PermissionError) is raised, which the callers turn into plain
    words. Every caller writes its log before it moves anything, so running it again finishes the job.

    It adds no "is something already there" check of its own: the callers check before they move, and a name
    that differs only in upper and lower case (a rename on a drive that ignores case) must go straight
    through. On a PC a name that is already there is refused by Windows itself (FileExistsError, passed on)."""
    if not WINDOWS:
        return os.rename(src, dst)
    return _patient(lambda: os.rename(src, dst), (src, dst), wait)


def rmdir(path, wait=6.0):
    """Take down an empty folder. On a Mac exactly os.rmdir. On a PC a folder window or a command window
    sitting in it can hold it for a moment, so that is tried again for a few seconds, then raised as HeldOpen.
    A folder with anything in it is refused on both, as before (OSError, never HeldOpen)."""
    if not WINDOWS:
        return os.rmdir(path)
    return _patient(lambda: os.rmdir(path), (path, path), wait)


def rename_new(src, dst, tries=25):
    """Give a finished file its real name, never taking a name that is already in use (one could appear between
    a check and the rename). True when it has the name; False when something else already had it: then nothing
    moved, and src is still under its own name for the caller to deal with.

    A Mac: a hard link (which never takes a name that is there) and then the old name is dropped; on a drive with
    no links (exFAT, FAT, some network drives) the name is checked and then renamed. A plain os.rename on a Mac
    would quietly replace a file that is there. (Moved here from posts.into_place, Nov 6; unchanged.)
    A PC: os.rename, which Windows refuses onto a name that is there (FileExistsError). A virus checker still
    reading the new file gets a few short waits (about three seconds in all) before its refusal is passed on.
    A caller that writes to a ".studio-partial" name first must take any leftover of that name away before it
    writes (it may be a second name for a file they have since moved; see posts.copy_checked)."""
    if WINDOWS:
        # unproven on a real PC. os.rename there is MoveFileEx without "replace".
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
        os.link(src, dst)                        # a Mac: a link never takes a name that is already there
    except FileExistsError:
        return False
    except OSError:                              # a drive with no links (exFAT, FAT, some network drives)
        if os.path.lexists(dst):
            return False
        os.rename(src, dst)
        return True
    _link_stop_for_tests(dst)
    os.unlink(src)                               # the same file is under its real name now; only the old name goes
    return True


def _link_stop_for_tests(dst):
    """For the tests only (never a photographer's computer): STUDIO_LINK_STOP_FOR_TESTS="<part of the new
    name>|<a marker file>" ends the program on the spot between the link and the unlink of rename_new, once, as a
    kill at that instant would: the file is then under both names."""
    part, _, marker = (os.environ.get("STUDIO_LINK_STOP_FOR_TESTS") or "").partition("|")
    if part and marker and part in str(dst) and not os.path.exists(marker):
        with open(marker, "w", encoding="utf-8") as f:
            f.write("stopped here once")
        os._exit(9)


def same_file_twice(a, b):
    """True when a and b are two NAMES of one and the same file on a drive (one file, two links): what
    rename_new leaves when it is killed between giving the file its new name and dropping the old one. Never
    true for one name spelled two ways on a drive that ignores capital letters (that is one link)."""
    try:
        sa, sb = os.lstat(a), os.lstat(b)
    except OSError:
        return False
    import stat as _stat
    return (_stat.S_ISREG(sa.st_mode) and sa.st_ino != 0 and (sa.st_ino, sa.st_dev) == (sb.st_ino, sb.st_dev)
            and sa.st_nlink >= 2 and str(a) != str(b))


def drop_old_name(old, new):
    """Finish a rename_new that was cut off: when `old` and `new` are two names of the same file, the old name
    goes (the file itself stays, under its new name). True when it did. Nothing else is ever unlinked here."""
    if not same_file_twice(old, new):
        return False
    os.unlink(old)
    return True


def try_lock(f, shared=False):
    """Try once, without waiting, to lock an open lock file so that no other program of the Assistant's can
    hold it at the same time. True: held. False: something else holds it right now. None: this computer or
    this drive has no such locks (carry on without one, as before). The computer lets go of the lock by itself
    if the holder dies.

    A Mac (and Linux): fcntl.flock, exclusive or shared, exactly the call the scripts made before Nov 6.
    A PC: msvcrt.locking on the file's first byte. Windows has no shared lock there, so a shared ask is an
    exclusive try; whoever asks only to look (is a job at work?) must let go at once with unlock(f)."""
    if WINDOWS:
        # unproven on a real PC. msvcrt.locking locks bytes from the file's current place, so go to the start;
        # locking past the end of an empty file is allowed. EACCES means another handle holds that byte.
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
    """Let go of a lock taken with try_lock. Never raises: closing the file lets go of it as well."""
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
    """Is the program with this number still running? True, False, or None when this computer can't say.
    A Mac: os.kill(pid, 0), which asks and changes nothing (a program it may not signal is still running).
    A PC: never os.kill there (signal 0 is Ctrl+C on Windows); the process is opened just to read whether it
    has ended (OpenProcess + GetExitCodeProcess, which is 259, STILL_ACTIVE, while it runs)."""
    if type(pid) is not int or pid <= 0:
        return False
    if WINDOWS:
        # unproven on a real PC.
        try:
            import ctypes
            from ctypes import wintypes
            k32 = ctypes.WinDLL("kernel32", use_last_error=True)
            k32.OpenProcess.restype = wintypes.HANDLE
            k32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
            k32.GetExitCodeProcess.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD))
            k32.CloseHandle.argtypes = (wintypes.HANDLE,)
            h = k32.OpenProcess(0x1000, False, pid)          # PROCESS_QUERY_LIMITED_INFORMATION
            if not h:
                err = ctypes.get_last_error()
                if err == 87:                                # ERROR_INVALID_PARAMETER: no such process
                    return False
                if err == 5:                                 # ERROR_ACCESS_DENIED: it exists, someone else's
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
    """Stop a program and every program it started, at once (a reel's job that ran past its time). The program
    must be one started by popen_detached (or one that is its own group). A Mac: when pid leads its own process
    group (popen_detached starts a new session), the whole group is sent SIGKILL; otherwise only pid. A PC:
    Windows' own taskkill /T /F, which follows the programs a program started (unproven on a real PC; written from
    Microsoft's documentation). Never raises; True when asked, False when it couldn't be."""
    if type(pid) is not int or pid <= 0:
        return False
    if WINDOWS:
        try:
            exe = os.path.join(os.environ.get("SystemRoot") or r"C:\Windows", "System32", "taskkill.exe")
            subprocess.run([exe if os.path.isfile(exe) else "taskkill", "/T", "/F", "/PID", str(pid)],
                           capture_output=True, timeout=30, creationflags=0x08000000)   # CREATE_NO_WINDOW
            return True
        except (OSError, subprocess.SubprocessError):
            return False
    import signal
    try:
        if os.getpgid(pid) == pid:
            os.killpg(pid, signal.SIGKILL)  # pc-ok: the Mac branch; a PC took taskkill above
        else:
            os.kill(pid, signal.SIGKILL)  # pc-ok: the Mac branch
        return True
    except OSError:
        return False


def memory_free():
    """A PC: how many bytes of memory are free for one more program right now (the less of what is really free and what
    Windows will still hand out). None on a Mac, and when Windows won't say."""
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
    """A file the computer itself leaves in folders, never a photo: Finder's .DS_Store and the other files
    whose names start with a dot; on a PC also File Explorer's Thumbs.db and desktop.ini."""
    name = str(name)
    if name.startswith("."):
        return True
    return WINDOWS and name.lower() in _PC_HOUSEKEEPING  # unproven on a real PC


# ---------------------------------------------------------------- how long a path may be

WINDOWS_FILE_LIMIT = 259    # MAX_PATH is 260, and Windows counts the closing character it adds
WINDOWS_FOLDER_LIMIT = 247  # a folder has to leave room for a short name inside it (MAX_PATH - 12, less the same one)
_LONG_PATHS = []


def long_paths_on():
    """True when this computer takes paths longer than 260 characters. A Mac always does. A PC does only when
    long paths have been switched on (an administrator's setting: LongPathsEnabled, Windows 10 and 11; Python
    itself has been ready for them since 3.6). Read once. Only the Assistant's own hidden files rely on it
    (records_path_too_long); photos and shoot folders are held to 260 whatever it says (path_too_long)."""
    if not WINDOWS:
        return True
    if not _LONG_PATHS:
        on = False
        try:  # unproven on a real PC
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\FileSystem") as key:
                value, kind = winreg.QueryValueEx(key, "LongPathsEnabled")
            on = kind == winreg.REG_DWORD and bool(value)
        except (OSError, ImportError):
            on = False
        _LONG_PATHS.append(on)
    return _LONG_PATHS[0]


def _places(t):
    """How many places Windows counts in a path: it counts in UTF-16, where an emoji takes two."""
    return len(t.encode("utf-16-le", "surrogatepass")) // 2


def _too_long(path, folder, python_only):
    # unproven on a real PC
    s = str(path)
    long_form = s.startswith("\\\\?\\")
    if long_form:
        if python_only:
            return False  # a path written in Windows' long form is exempt from the limit, for Python
        s = s[4:]  # for File Explorer it is the same path, and just as long
    s = os.path.abspath(s)
    if any(_places(part) > 255 for part in re.split(r"[\\/]+", s) if part):
        return True  # one name longer than 255: too long on every drive Windows knows
    if python_only and long_paths_on():
        return False
    return _places(s) > (WINDOWS_FOLDER_LIMIT if folder else WINDOWS_FILE_LIMIT)


def path_too_long(path, folder=False):
    """True when, on a PC, a photo or folder at this path could not be opened, moved or deleted in File
    Explorer: longer than 260 characters for a file or 248 for a folder (counting the drive and every folder
    on the way), or any one name in it longer than 255. This holds even where long paths have been switched on
    (LongPathsEnabled, which Python's own installers offer to set): that setting helps only programs written
    for it, and File Explorer is not one of them (Lightroom is unproven). So it is used for everything a
    photographer will open: their shoot folders and photos. A Mac: never (as before)."""
    if not WINDOWS:
        return False
    return _too_long(path, folder, python_only=False)


def records_path_too_long(path, folder=False):
    """The same check for the Assistant's own hidden files (a backup's records, its previews), which only the
    Assistant's scripts open: there, long paths switched on is enough. A Mac: never."""
    if not WINDOWS:
        return False
    return _too_long(path, folder, python_only=True)


def same_place(a, b):
    """Two paths name the same place: on a PC upper and lower case and the kind of slash do not matter
    ("e:\\photos" and "E:/Photos"); on a Mac the text has to match, as before."""
    if WINDOWS:  # unproven on a real PC
        return os.path.normcase(os.path.normpath(str(a))) == os.path.normcase(os.path.normpath(str(b)))
    return str(a) == str(b)


# ---------------------------------------------------------------- drives and memory cards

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
            kind = k.GetDriveTypeW(ctypes.c_wchar_p(root))      # 2 removable (card readers), 3 fixed
            if kind not in (2, 3):
                continue                                        # network drives, discs, anything odd
            label = ctypes.create_unicode_buffer(261)
            fs = ctypes.create_unicode_buffer(261)
            serial = ctypes.c_ulong(0)
            old = k.SetErrorMode(1)                             # no "insert a disk" window for an empty reader
            try:
                ok = k.GetVolumeInformationW(ctypes.c_wchar_p(root), label, 261, ctypes.byref(serial), None, None, fs, 261)
            finally:
                k.SetErrorMode(old)
            d = disk(root) if ok else None
            if not d:
                continue                                        # an empty card reader
            name = label.value.strip() or ("Card" if kind == 2 else "Drive")
            out.append({"path": root, "name": name, "shown": f"{name} ({letter}:)", "total": d[0], "free": d[1],
                        "system": f"{letter}:" == sysdrive, "removable": kind == 2,
                        "id": f"{serial.value:08X}", "format": fs.value})
    except Exception:  # noqa: BLE001  (never let a drive listing stop a script)
        pass
    return out


def _pretend_volumes():
    """The tests' switch for the drives: STUDIO_DRIVES_FOR_TESTS names a JSON file holding a list of pretend
    volumes in the shape volumes() returns. With it set, volumes() gives that list and nothing else, so a test
    never looks at the drives really plugged in. Only a test sets it. A file that cannot be read is no drives at
    all (never the real ones). None when the switch is not set. A row may also carry "format" ("FAT32",
    "exFAT"...: file_limit), "device" (the physical drive it is on: same_device) and "read_only" (read_only)."""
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
        for extra in ("format", "device", "read_only"):     # only when the test gave one: a row is otherwise as before
            if r.get(extra) is not None:
                row[extra] = r[extra]
        out.append(row)
    return out


def volumes():
    """Every drive plugged in right now. Each: path (where its files start), name (what they called it),
    shown (how to say it to them: "Big Kahuna" on a Mac, "Big Kahuna (E:)" on a PC), total and free
    bytes, system (the computer's own disk), removable (True, False, or None when the Mac cannot say),
    id (the volume's own number on a PC, which changes when a card is formatted)."""
    pretend = _pretend_volumes()
    if pretend is not None:
        return pretend
    if WINDOWS:
        return _windows_volumes()
    if MAC:
        return _mac_volumes()
    return []


# What a Mac was asked about a drive is remembered, so a page does not ask diskutil on every request. Each answer is
# kept under the drive's path, ITS DEVICE NUMBER, ITS SIZE and when its top folder was made, and for a minute: a
# page server runs for days, and another drive at the same path (a second "Untitled", a card in the reader a hard
# drive just left) must never get the first drive's answers.
#   A drive whose top folder has NO creation time (a FAT or exFAT memory card: the Mac says 0) cannot be told
#   from the next card of the same size in the same reader, since the Mac hands that one the same device number:
#   its answers are kept only for a couple of seconds, enough for one command's burst of asks and far less than
#   the time it takes to swap a card.
#   An ask that failed quickly (a busy drive) is remembered for a few seconds, so it is asked again. An ask that
#   ran into diskutil's own time limit is remembered for the full minute: a drive the tool hangs on must not
#   stall a page on every request.
_KEEP_ANSWER = 60.0
_KEEP_FAILED = 5.0
_KEEP_NO_BIRTH = 2.0
_REMOVABLE = {}
_DISKUTIL = {"timed_out": False}     # did the last ask of diskutil run into its time limit?


def _drive_key(vol):
    path = str(vol.get("path") or "")
    try:
        st = os.stat(path)
        return (path, st.st_dev, vol.get("total"), getattr(st, "st_birthtime", None))
    except OSError:
        return (path, None, vol.get("total"), None)


def _remembered(cache, key):
    """(True, the answer) when one is remembered and still fresh; (False, None) otherwise."""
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
    """Remember what diskutil said about a drive (see the note above _KEEP_ANSWER for how long). `answered`:
    did it answer at all. Call it right after the ask: it reads whether that ask ran into the time limit."""
    if len(cache) > 200:
        cache.clear()
    if not answered:
        kind = "answer" if _DISKUTIL["timed_out"] else "failed"     # a hang is not asked again for a minute
    elif not (len(key) > 3 and key[3]):
        kind = "no-birth"                # no creation time: the next card in the reader would look the same
    else:
        kind = "answer"
    cache[key] = (time.monotonic(), got, kind)


def _diskutil(path):
    """What the Mac says about the drive mounted at `path` (a dict), or None when it did not answer.
    _DISKUTIL["timed_out"] says afterwards whether it ran into its time limit (see _remember)."""
    _DISKUTIL["timed_out"] = False
    try:
        import plistlib
        r = subprocess.run(["diskutil", "info", "-plist", str(path)], capture_output=True, timeout=_DISKUTIL_LIMIT)  # pc-ok: only a Mac asks
        if r.returncode == 0:
            d = plistlib.loads(r.stdout)
            return d if isinstance(d, dict) else None
    except subprocess.TimeoutExpired:
        _DISKUTIL["timed_out"] = True
    except Exception:  # noqa: BLE001
        pass
    return None


_DISKUTIL_LIMIT = 10     # seconds one ask of diskutil may take


def removable(vol):
    """Is this drive (a row of volumes()) removable media: a memory card in a reader, or a USB stick? True,
    False, or None when the computer cannot say. A PC says so in volumes() itself. A Mac is asked here, one
    drive at a time and only when it matters (asking every drive on every volumes() call would slow each page):
    `diskutil info` names the bus ("Secure Digital" for a Mac's own card slot) and the device ("... Card Reader"
    for most readers on a cable). Either one: True. Anything else: None, since a Mac cannot tell a reader it does
    not name from a drive (its "RemovableMedia" is no help: Dustin's RAID says True to it, seen Nov 19). So on a
    Mac a blank card in a reader that does not call itself one is still taken for a drive: a named gap.
    Remembered per drive (_drive_key) for a minute. unproven on a real card reader."""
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
    """Memory cards in right now: a drive with a DCIM folder at the top. The same list on both computers."""
    out = []
    for v in volumes():
        try:
            if not v["system"] and (Path(v["path"]) / "DCIM").is_dir():
                out.append(v)
        except OSError:
            pass
    return out


def volume_by_name(name):
    """The drive they mean when they say its name ("Big Kahuna", "E:", "Big Kahuna (E:)"), or None."""
    want = str(name).strip().strip("/\\").lower()
    if not want:
        return None
    for v in volumes():
        letter = v["path"].rstrip("\\/").lower() if WINDOWS else None
        if want in (v["name"].lower(), v["shown"].lower()) or (letter and want in (letter, letter.rstrip(":"))):
            return v
    return None


def volume_id(path):
    """A PC's own number for the drive a folder is on, or None. (A Mac's comes from diskutil, in cards.py.)"""
    if not WINDOWS:
        return None
    drive = os.path.splitdrive(os.path.abspath(str(path)))[0].upper()
    for v in volumes():
        if v["path"].upper().startswith(drive):
            return v["id"]
    return None


def drive_root(letter_or_path):
    """"E:" means the top of drive E. Python reads a bare "E:" as "wherever I last was on E", which is
    never what a photographer means, so a bare letter gets its slash here."""
    s = str(letter_or_path)
    if WINDOWS and re.fullmatch(r"[A-Za-z]:", s.strip()):
        return Path(s.strip() + "\\")
    return Path(s)


# ---------------------------------------------------------------- Pictures, Desktop, Downloads, Music

_WINDOWS_FOLDERS = {"Pictures": "My Pictures", "Desktop": "Desktop", "Music": "My Music", "Documents": "Personal",
                    "Videos": "My Video", "Downloads": "{374DE290-123F-4565-9164-39C4925E467B}"}


def known_folder(name):
    """Where Pictures, Desktop, Downloads, Music or Documents really is. On a PC, Windows often moves
    these into OneDrive, so they are asked for rather than assumed to sit in the home folder."""
    pretend = os.environ.get("STUDIO_FOLDERS_FOR_TESTS")   # only a test sets it: Pictures and the rest live in there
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
        except Exception:  # noqa: BLE001
            pass
    return Path.home() / name


# ---------------------------------------------------------------- the tests' switch: no windows

def no_windows():
    """True only inside a test (STUDIO_NO_WINDOWS_FOR_TESTS set): nothing may then show on the screen or start
    another program. A folder window, the folder picker, a video player, CapCut and the report and queue page
    servers all answer without opening anything (finder.py, pick_folder below, serve_report.py,
    posting_queue.open_capcut), so a test that presses a button's route by mistake, or because a guard was
    taken out, never puts a window on someone's screen or leaves a folder picker waiting."""
    return bool(os.environ.get("STUDIO_NO_WINDOWS_FOR_TESTS"))


# ---------------------------------------------------------------- the computer's own Trash: the one door out

# The one rule: nothing of the photographer's is ever deleted. The only way anything of theirs leaves its place
# is trash() below, which puts it in the computer's own Trash (Finder's on a Mac, the Recycle Bin on a PC), where
# they can put it back themselves. Never os.remove, os.unlink, shutil.rmtree or rm; never a hidden folder of ours
# in place of the real Trash (Nicole's v27, "Remove this song (two taps, to the Trash)", settled Nov 17).
#
# Words a photographer sees. TRASH_BACK on a Mac is Nicole's own line (v25: "open the Trash in Finder and choose
# Put Back"); the PC line and the rest are ours (drafts for Nicole).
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
    """The tests' switch: the folder named in STUDIO_TRASH_FOR_TESTS, or "". With it set, trash() moves the item
    into that folder instead of the computer's own Trash (a name already there gets " 2", " 3", ...), so a test
    proves the whole behaviour and no test ever touches the real Trash. Honoured anywhere, like
    STUDIO_NO_WINDOWS_FOR_TESTS: only a test sets it. Inside a test that set no_windows() but not this, trash()
    refuses outright, so the real Trash is never reached from a test by mistake."""
    return os.environ.get("STUDIO_TRASH_FOR_TESTS") or ""


def _within(parent, folder):
    """True when the real folder `parent` is `folder` or somewhere under it (case and slashes as same_place)."""
    if WINDOWS:  # unproven on a real PC
        parent, folder = os.path.normcase(parent), os.path.normcase(folder)
    return parent == folder or parent.startswith(folder.rstrip(_SEPS) + os.sep)


def _trash_place(path):
    """"" when the drive this path is on has a Trash the item can go to; else the words why not. The computer's own
    Trash call would otherwise, on a drive with none (a memory card, some network drives), either ask a question
    in a box nobody sees or delete the item outright, and neither may ever happen.
    A Mac: on the disk the home folder is on, ~/.Trash; on any other drive, .Trashes at the top of that drive
    (macOS makes it when the drive is mounted). A PC: $Recycle.Bin at the top of the drive. Anything else: no."""
    try:
        if MAC:
            here = os.stat(path).st_dev
            if here == os.stat(Path.home()).st_dev:
                return "" if os.path.isdir(Path.home() / ".Trash") else TRASH_NO_BIN
            top = os.path.dirname(path)
            while True:                                   # up to the top of this drive: the last folder on the same device
                up = os.path.dirname(top)
                if up == top or os.stat(up).st_dev != here:
                    break
                top = up
            return "" if os.path.isdir(os.path.join(top, ".Trashes")) else TRASH_NO_BIN
        if WINDOWS:
            # unproven on a real PC [check on a PC: a shoot on the C: drive, one on an external NTFS drive, and a
            # file on an exFAT card, which must be refused]
            drive = os.path.splitdrive(os.path.abspath(path))[0]
            if not drive:
                return TRASH_NO_BIN
            return "" if os.path.isdir(os.path.join(drive + os.sep, "$Recycle.Bin")) else TRASH_NO_BIN
    except OSError:
        return TRASH_NO_BIN
    return CANT_TRASH


def trash_check(path, inside):
    """Only looks; moves nothing. (True, "") when `path` may go to the Trash, else (False, the plain words why not).
    `inside` is the one folder the caller is allowed to take things from (a shoot's Music folder, the drop box):
    the item must sit in it, or in a folder under it, by its real place on the disk. Refused: a path that is not
    there, a link of any kind (nothing is ever followed to its target), `inside` itself or anything outside it, a
    folder `inside` that is itself a link, a path with "." or ".." in it (never normalised into something else),
    on a PC a path too long for Windows to move, and a drive with no Trash. Every caller that moves several
    things runs this on every one of them before the first move (trash_many does)."""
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
        return True, ""                                   # the tests' own folder: no drive to ask about
    if no_windows():
        return False, CANT_TRASH                          # a test that named no trash folder never reaches the real one
    why = _trash_place(path)
    if why:
        return False, why
    return True, ""


def _trash_mac(path):
    """Finder's own delete, through osascript (the same route finder.py opens folders by): the item goes to the
    Trash with Put Back working. The path is handed in as an argument, never pasted into the script, so a quote
    or an accent in a name cannot change the script. True when Finder says it is in the Trash: its answer is the
    item's new place, which has to be inside a .Trash or .Trashes folder, so an item Finder removed outright (it
    never should: _trash_place looked first) is never called ok."""
    script = ["on run argv",
              "set f to POSIX file (item 1 of argv) as alias",
              'tell application "Finder"',
              "set t to delete f",
              "return POSIX path of (t as alias)",
              "end tell",
              "end run"]
    cmd = ["osascript"]  # pc-ok: the Mac branch
    for line in script:
        cmd += ["-e", line]
    r = subprocess.run(cmd + [path], capture_output=True, encoding="utf-8", errors="replace", timeout=30)
    out = (r.stdout or "").strip()
    return r.returncode == 0 and ("/.Trash/" in out or "/.Trashes/" in out)


def _recycle(path):
    """Windows' own move to the Recycle Bin (SHFileOperationW with FO_DELETE and FOF_ALLOWUNDO), with no box shown
    and no question asked; Restore works in the Recycle Bin. 0 when Windows did it. Nothing is installed (her
    suggestion of a downloaded helper for this would be an install). The path must be a full one without the \\\\?\\ long form,
    which this call does not understand, and ends in two NULs as the call wants."""
    # unproven on a real PC [check on a PC: a file and a folder each land in the Recycle Bin with Restore]
    import ctypes
    from ctypes import wintypes

    class SHFILEOPSTRUCTW(ctypes.Structure):
        if ctypes.sizeof(ctypes.c_void_p) == 4:
            _pack_ = 1                                    # Windows packs this struct on 32-bit, not on 64-bit
        _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT), ("pFrom", wintypes.LPCWSTR),
                    ("pTo", wintypes.LPCWSTR), ("fFlags", ctypes.c_ushort), ("fAnyOperationsAborted", wintypes.BOOL),
                    ("hNameMappings", ctypes.c_void_p), ("lpszProgressTitle", wintypes.LPCWSTR)]

    FO_DELETE, FOF_SILENT, FOF_NOCONFIRMATION, FOF_ALLOWUNDO, FOF_NOERRORUI = 3, 0x4, 0x10, 0x40, 0x400
    buf = ctypes.create_unicode_buffer(path + "\0")       # one NUL here, one more from the buffer: double-NUL-terminated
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
    """The tests' Trash: the item is moved whole into `folder` under its own name, or "<name> 2", "<name> 3", ...
    (before a file's extension) when that name is already there, with this_computer.rename, never a copy.
    The new place is returned."""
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
    """Move one file or folder of the photographer's to the computer's own Trash: Finder's on a Mac (through
    Finder, so Put Back works), the Recycle Bin on a PC (Restore works). (True, "") when it is there; (False, the
    plain words) when it was refused or could not be moved, and then it is exactly where it was. Never a delete.
    `inside` is the folder it must be in (see trash_check): a path anywhere else is refused before anything runs.
    One item at a time: a caller with several checks every one first, then moves (trash_many).
    With the tests' switch (trash_for_tests) the item goes into that folder instead."""
    ok, words = trash_check(path, inside)
    if not ok:
        return False, words
    path = str(path)
    try:
        if trash_for_tests():
            _into_test_trash(path, trash_for_tests())
        elif no_windows():
            return False, CANT_TRASH                      # a test that named no trash folder never reaches the real one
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
    if os.path.lexists(path):                             # still there: never called done
        return False, CANT_TRASH
    return True, ""


def trash_many(paths, inside):
    """Several items to the Trash, together: every path is checked first, and one refusal means nothing moves.
    Then each goes in turn; the first that cannot be moved stops the rest. (ok, words, moved, left): `moved` is
    what is in the Trash now, `left` what is still where it was (all of them when ok is False and moved is
    empty). The caller says which moved in its own words. A path given twice counts once."""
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


# ---------------------------------------------------------------- the folder picker

def pick_folder(prompt):
    """The computer's own "choose a folder" window. (path, "") when they chose one, (None, "cancelled") when
    they closed it, (None, why) when the window could not be shown."""
    if no_windows():
        # inside a test no window is ever shown. STUDIO_PICK_FOLDER_FOR_TESTS (only a test sets it) is the folder
        # the test "chose"; without it the answer is as if the window was closed.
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
            # unproven on a real PC [check on a PC with a folder named "Café “shoot” 🌊"]. The folder comes back
            # as base64 of its UTF-8 bytes (A-Z, a-z, 0-9, + / =), never as the name itself: Windows PowerShell 5.1
            # writes to a pipe in the console's old code page unless told otherwise, and accounts differ on what
            # telling it does (UTF-8, or UTF-8 with a byte-order mark in front). Those few letters read the same in
            # every code page, so an accent, a curly quote or an emoji in a folder's name comes back exactly.
            # The prompt goes in through the environment, which Windows keeps in Unicode, so it needs none of this.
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


_B64_LINE = re.compile(r"[A-Za-z0-9+/]*={0,2}")      # one line of base64, as PowerShell writes it


def _picked(code, out, file=False):
    """What a PC's folder window answered, from Windows PowerShell's output as bytes: (folder, "") when they
    chose one that is there, (None, "cancelled") when they closed it, else (None, "the folder window did not
    open"). A byte-order mark in front, the output in UTF-16, the line broken in two, or a line PowerShell
    printed after it (a warning) are all read the same. file=True: the same for the file window (pick_file), whose
    answer must be a file that is there."""
    import base64
    out = out or b""
    if out[:2] in (b"\xff\xfe", b"\xfe\xff") or b"\x00" in out[:64]:
        text = out.decode("utf-16", "replace")
    else:
        text = out.decode("utf-8", "replace")
    text = text.replace("\ufeff", "")                     # no byte-order mark, wherever it landed
    if "::cancelled::" in "".join(text.split()):
        return None, "cancelled"
    if code == 0 and "::folder::" in text:
        # The base64 is the rest of the marker's line, and the lines straight after it that are made only of
        # base64's own letters (one long line broken in two). The first line with anything else in it, or an
        # empty one, ends it, so a warning PowerShell printed after it is never read as part of the folder.
        lines = text.split("::folder::", 1)[1].splitlines() or [""]
        got = []
        for i, line in enumerate(lines):
            line = line.strip()
            if not _B64_LINE.fullmatch(line) or (i and not line):
                break
            got.append(line)
            if line.endswith("="):                        # the padding: the base64 ends here
                break
        try:
            folder = base64.b64decode("".join(got), validate=True).decode("utf-8")
        except ValueError:                                # not base64, or not UTF-8 (both are ValueErrors)
            folder = ""
        if file == "many":                               # pick_files: one file to a line; only files that are there
            many = [f for f in folder.splitlines() if f and Path(f).is_file()]
            if many:
                return many, ""
        elif folder and (Path(folder).is_file() if file else Path(folder).is_dir()):
            return folder, ""
    return None, "the folder window did not open"


VIDEO_PICKS = ("mov", "mp4", "m4v")       # the videos the reel pages play (reel_page.VIDEO_EXTS; a test holds them equal)


def pick_file(prompt, endings=VIDEO_PICKS):
    """The computer's own "choose a file" window, for ONE file (v33: "Just one video"), showing only files with one
    of `endings` (letters and digits only). (path, "") when they chose one, (None, "cancelled") when they closed
    it, (None, why) when the window could not be shown. The file is only named here: nothing is opened or read."""
    endings = tuple(e for e in endings if isinstance(e, str) and e.isalnum())
    if no_windows():
        # inside a test no window is ever shown. STUDIO_PICK_FILE_FOR_TESTS (only a test sets it) is the file the
        # test "chose"; without it the answer is as if the window was closed.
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
            # unproven on a real PC [check on a PC with a video named "Café “talk” 🌊.mp4"]. The answer comes back
            # the way pick_folder's does (base64 of its UTF-8 bytes; see there for why).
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


PHOTO_PICKS = ("jpg", "jpeg", "heic", "png", "webp")     # finished photos (posts.PHOTO; a test holds them equal)


def pick_files(prompt, endings=PHOTO_PICKS + VIDEO_PICKS):
    """The computer's own "choose files" window for ANY NUMBER of files (Nicole's v35: "add 1 photo, 10 photos ...
    just like you would in Lightroom"), showing only files with one of `endings`. (list of paths, "") when they
    chose some, (None, "cancelled") when they closed it, (None, why) when the window could not be shown. The files
    are only named here: nothing is opened or read. The paths stay on this computer's side; no page is given one."""
    endings = tuple(e for e in endings if isinstance(e, str) and e.isalnum())
    if no_windows():
        # inside a test no window is ever shown. STUDIO_PICK_FILES_FOR_TESTS (only a test sets it) is a JSON list
        # of the files the test "chose"; without it the answer is as if the window was closed.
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
            # unproven on a real PC. The answer comes back the way pick_folder's does (base64 of UTF-8 bytes; see
            # there for why), every file on a line of its own inside it.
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


# ---------------------------------------------------------------- curl, the same way on both computers

# How Windows' own curl.exe (Schannel) says it could not ASK whether a site's certificate has been withdrawn:
# CRYPT_E_NO_REVOCATION_CHECK (0x80092012) and CRYPT_E_REVOCATION_OFFLINE (0x80092013), and the same two as
# Windows' certificate-chain check names them. Older curl.exe prints only the number ("Unknown error
# (0x80092012)"), newer the name as well, so both are looked for. Never CRYPT_E_REVOKED (0x80092010): a
# certificate that HAS been withdrawn always stops, the first time and every time.
_CANT_ASK_REVOKED = ("0x80092012", "0x80092013", "crypt_e_no_revocation_check", "crypt_e_revocation_offline",
                     "cert_trust_revocation_status_unknown", "cert_trust_is_offline_revocation")
_WITHDRAWN = ("0x80092010", "crypt_e_revoked", "cert_trust_is_revoked")   # any of these: never a second try


def _as_text(b):
    if b is None:
        return ""
    return b.decode("utf-8", "replace") if isinstance(b, (bytes, bytearray)) else str(b)


def _rewinder(src):
    """How to send stdin again from where it started: a function, None when there is nothing to send again
    (no stdin, PIPE, DEVNULL, or input= which subprocess sends anew each time), or False when it can't be."""
    if src is None or (isinstance(src, int) and src < 0):
        return None
    try:
        if isinstance(src, int):                        # a raw file descriptor
            pos = os.lseek(src, 0, os.SEEK_CUR)
            return lambda: os.lseek(src, pos, os.SEEK_SET)
        pos = src.tell()
        return lambda: src.seek(pos)
    except (AttributeError, OSError, ValueError):
        return False


def cant_ask_revoked(code, err):
    """A PC's curl that stopped only because it couldn't ask whether a site's certificate was withdrawn (see run_curl)."""
    err = _as_text(err).lower()
    return WINDOWS and code in (35, 60) and any(m in err for m in _CANT_ASK_REVOKED) and not any(m in err for m in _WITHDRAWN)


def run_curl(cmd, **kw):
    """Run a curl command (cmd[0] is the curl program, as the caller found it) and return exactly what
    subprocess.run(cmd, **kw) returns: a CompletedProcess, with .args the command that ran last.

    A Mac (and Linux): exactly subprocess.run(cmd, **kw). Nothing added, nothing run twice.

    A PC (unproven on a real PC): Windows' own curl.exe asks each site's certificate issuer whether the
    certificate has been withdrawn, and on a network that blocks that question (some offices, schools, hotels)
    it stops with exit 35 and CRYPT_E_NO_REVOCATION_CHECK or CRYPT_E_REVOCATION_OFFLINE, though nothing is wrong
    with the site. Then, and only then, it is run once more with --ssl-revoke-best-effort (curl 7.70 on: skips
    that one question only when it can't be asked; a withdrawn certificate still stops it, and the certificate
    is still checked in every other way). A curl.exe older than 7.70 (Windows 10 1803 came with 7.55; Windows
    Update has brought newer ones since) refuses that option at once (exit 2, "is unknown", nothing sent), and
    then the first try's own answer is the one returned: curl's reason, for the caller's plain words. It is never
    run with --ssl-no-revoke, which turns the question off altogether, withdrawn certificates included: that is a
    security call for Dustin, not made here (the review of Nov 6). Any other failure is returned as it came,
    never tried again.

    The reason is read from curl's own error line, so pass -S (or leave out -s) and capture stderr
    (capture_output=True, or stderr=subprocess.PIPE); without it there is no second try. A stdin that is a file
    is put back where it started before a second try (a stream that can't be gets none); input= is sent anew.
    check=True raises only for the try returned. timeout= applies to each try. cmd is a list; a command given
    as one string is run as it is, once."""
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
        # an old curl.exe that doesn't know the option sent nothing and said only that: the first answer stands
        if again is not None and not (again.returncode == 2
                                      and "ssl-revoke-best-effort" in _as_text(again.stderr).lower()):
            r = again
    if check:
        r.check_returncode()
    return r


# ---------------------------------------------------------------- video: the Mac's own AVFoundation

# Words a photographer sees on a PC about behind-the-scenes footage (drafts, for Nicole). A PC takes stills from a
# video and makes the small copy a page plays with one free add-on (imageio-ffmpeg: addons.py, video.can_look()),
# which the chat offers once and adds only on a yes. Every line below shows only while that add-on isn't there: a
# video the page can play as it is (H.264, the iPhone's Most Compatible) then plays with no strip of stills under it
# and gives clips; anything else can't be played, and the Assistant can't look through any of them.
SET_UP_PC = "One free add-on fixes that. Tell the Assistant: set up my PC."
NO_PREVIEW = ("I can't play this video on this PC yet, so it can't give you a clip here. " + SET_UP_PC)
# An iPhone records in its High Efficiency format (HEVC) unless set to Most Compatible.
HEVC_HELP = ("This video is in the iPhone's High Efficiency format (HEVC), which I can't play on this PC yet, so it "
             "can't give you a clip here. " + SET_UP_PC)
# The add-on is there and Windows itself won't let it start (its app control, or a virus checker)
VIDEO_STOPPED_PC = ("Windows won't let the add-on that reads videos run, so I can't play this one or look through it "
                    "here. A video saved in H.264 (an iPhone set to Most Compatible) plays without it.")
# The same, where there is no one video: in place of the three lines below that say "set up my PC"
NO_LOOK_STOPPED_PC = ("Windows won't let the add-on that reads videos run on this PC, so I can't look through your videos for "
                      "you. Find the moments yourself below: play a video, then press Start here and End here.")
NO_STILLS_STOPPED_PC = ("Windows won't let the add-on that reads videos run on this PC, so I can't take stills from a video here.")
# In place of the reel page's "copy this into the chat so I can look through it" line and its Copy button.
# (Since her v27, Nov 17, the moments are made on the footage editor: Start here and End here on the timeline.)
NO_LOOK_PC = ("On this PC I can't look through your videos for you yet. " + SET_UP_PC + " Or find the moments yourself "
              "below: play a video or drag along its timeline, then press Start here and End here.")
# In place of her line under "Your footage" ("...use the ones your assistant found, or make your own with Start
# here and End here."): nobody finds moments for them there yet, and the timeline has no pictures along it
WATCH_PC_HTML = ("Play your footage, or drag along the timeline to find a moment. Then make your clips with "
                 "<b>Start here</b> and <b>End here</b>, and press <b>Add clip</b>.")
# In place of her "I haven't looked through your footage yet" box when Make my reel is pressed with no moments
NOT_LOOKED_PC_HTML = ("Make your clips in step 1: play a video, press <b>Start here</b> and <b>End here</b>, then "
                      "<b>Add clip</b>. Or choose <b>Just photos</b>.")
# In place of her "Your clips show up here: the moments I find, and the ones you add."
MOMENTS_PC = "Your clips show up here: the ones you add with Start here and End here."
# The chat, asked to name their clips on a PC (footage.py picks needs stills)
NO_NAMES_PC = ("I can't take stills from a video on this PC yet, so I can't see your clips to name them here. One free "
               "add-on fixes that: \"set up my PC\".")
# What the chat's footage look says on a PC, where it can't take stills
NO_LOOK_CHAT = ("I can't take stills from a video on this PC yet, so I can't look through footage here. One free add-on "
                "fixes that: \"set up my PC\".")

# Save my video (Nicole's v27, B-roll): the finished video is made by the Mac's own AVFoundation; nothing on a PC
# can cut and join video with nothing installed, so the button answers with this and makes nothing. Ours (hers
# has no PC): a draft for Nicole to reword.
NO_VIDEO_PC = ("Saving a finished video isn't on a PC yet: it needs a part only a Mac has today. Make this one in "
               "CapCut works here, and your words go with it.")

# Talking reels on a PC need free add-ons (addons.py: the basics, a speech program and its model), offered once in the
# chat and added only on a yes. The first line is the one PC where they can't be made at all (32-bit); the others are
# what Edit my video answers while something is missing or in the way. Ours (hers has no PC): drafts for Nicole.
NO_TALKING_PC = ("Talking reels need a 64-bit PC, and this one (or its Python) is 32-bit. Your photo reel, carousel and "
                 "stories all work here.")
TALKING_SETUP_PC = ("Turning your talking into a script needs a free add-on on this PC first (about 600 MB, just once). "
                    "Tell the Assistant: set up talking reels.")
TALKING_SETUP_SAY = "Set up talking reels"       # what the page's Copy button copies
TALKING_STOPPED_PC = ("Windows won't let the add-on that turns talking into words run on this PC, so I can't make a script "
                      "here. Your photo reel, carousel and stories all work.")
TALKING_MEMORY_PC = ("This PC is low on memory just now. Close a few programs, then press Edit my video again.")

# Photo tags (v29): a Mac's own Vision says what is in a photo ("outdoor", "people", "beach"), so search finds it.
# A PC has no such part, so there are no tags there: search goes by the shoot's name and by what your assistant
# has described. On the post kit page in place of the Mac's quiet line. Ours (hers has no PC): a draft for Nicole.
NO_TAGS_PC = ("On a PC, search finds your photos by shoot name and by anything the Assistant has described. "
              "To have them described, copy this into the chat:")

_SCRIPTS = set()                 # the JavaScript programs running now (so a server that starts over stops them)
_SCRIPTS_LOCK = threading.Lock()


def mac_javascript(script, args=(), timeout=120, pass_fds=()):
    """Run a JavaScript for Automation script (the Mac's own scripting, which reaches AVFoundation, the Mac's video
    parts) with these arguments: the script's run(argv) gets them as text. (exit code, what it printed, its error
    lines), or None on a computer that has no such thing (a PC: video.py names that gap in plain words). A run past
    `timeout` seconds is stopped and raises subprocess.TimeoutExpired. pass_fds: open files the program keeps
    while it runs (video.py hands it the computer-wide video lock, so the lock is held for as long as the program
    lives, even past the end of the Python that started it). Every program running is known to stop_scripts()."""
    if not MAC:
        return None
    p = subprocess.Popen(["osascript", "-l", "JavaScript", "-e", script, *[str(a) for a in args]],  # pc-ok: the Mac branch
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
    """Run a program that reads or makes a video (a PC's add-on) and wait for it: (exit code, what it printed, as bytes,
    its error lines, as text). Nothing is typed to it, no window shows, and on a PC it steps aside for whatever they
    are doing. A run past `timeout` seconds is stopped and raises subprocess.TimeoutExpired. Known to stop_scripts()."""
    kw = {"creationflags": 0x08000000 | 0x00004000} if WINDOWS else {}        # CREATE_NO_WINDOW, below-normal priority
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
    """Stop every JavaScript program this process started that is still running (a page server calls this before it
    starts over with newer code: exec keeps this process's number, so a program left running would carry on with
    nobody to take its answer). Never raises."""
    with _SCRIPTS_LOCK:
        running = list(_SCRIPTS)
    for p in running:
        try:
            p.kill()
            p.wait(timeout=5)
        except Exception:  # noqa: BLE001  (best effort, on the way out)
            pass


# ---------------------------------------------------------------- this computer's own pages

def open_local(url, timeout=1):
    """Open one of the Assistant's own pages on this computer (http://127.0.0.1:<port>/...), never through a
    proxy, as urllib.request.urlopen would otherwise. Python's own opener takes the computer's proxy settings
    (on a PC from Windows' settings, where '<local>' leaves 127.0.0.1 out: only names with no dot count), and a
    proxy can't see this computer's own pages, so "is that page server up?" would always say no and another
    server would be started. With no proxy set (a Mac, and a PC at home) it is exactly urlopen(url, timeout)."""
    import urllib.request
    return urllib.request.build_opener(urllib.request.ProxyHandler({})).open(url, timeout=timeout)


# ---------------------------------------------------------------- which drive a file is on (to know it again)
#
# The vault points at files where they are (Nicole's v35, section 4), so it has to know a drive again after it
# was unplugged: its name, and its own number where the computer has one (a PC's volume serial; a Mac's volume
# UUID, asked of diskutil once per drive). The tests' pretend drives (STUDIO_DRIVES_FOR_TESTS) carry their own.

_DRIVE_IDS = {}


def _drive_id(vol):
    """A drive's own number: what volumes() says (a PC, a pretend drive), else a Mac's volume UUID. None when the
    computer cannot say. Remembered per drive (_drive_key: its place, its device number, its size) for a minute;
    an ask that failed is asked again a few seconds later."""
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
    """The part of `path` after `root` (forward slashes), or None when it is not inside it."""
    p, r = os.path.abspath(str(path)), os.path.abspath(str(root)).rstrip("/\\")
    a, b = (p.lower(), r.lower()) if WINDOWS else (p, r)
    if a == b:
        return ""
    if a.startswith(b + os.sep) or (WINDOWS and a.startswith(b + "/")):
        return p[len(r) + 1:].replace("\\", "/")
    return None


def drive_of(path):
    """The drive a file is on, to know it again later: {"name", "shown", "id", "rel": the file's place on that
    drive}. None for a file on the computer's own disk (it is never "unplugged"), or on no drive volumes() lists."""
    best, rel = None, None
    for v in volumes():
        got = _under(path, v["path"])
        if got is not None and (best is None or len(str(v["path"])) > len(str(best["path"]))):
            best, rel = v, got
    if best is None or best.get("system"):
        return None
    return {"name": best["name"], "shown": best["shown"], "id": _drive_id(best), "rel": rel}


def drive_there(drive, strict=False):
    """Where that drive is plugged in right now (the folder its files start at), or None. By its own number when
    both sides have one (so a second drive with the same name is not taken for it), else by its name.
    strict=True: a note that carries a number is only ever matched by that number, so a drive whose own number
    can't be read today is never taken for it by its name alone (where.today, studio_file.drive_today)."""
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


# ---------------------------------------------------------------- more about a drive (drive safety, Dec 23)
#
# All of these never raise. "Pretend" means the tests' drives (STUDIO_DRIVES_FOR_TESTS).

def _under_spelled(path, root, loose=False):
    """_under for a path that may be SPELLED another way than the drive spells itself (the chat retypes names):
    an accent typed as one letter where the drive has letter + accent, or the other way round, always counts;
    with loose=True other capitals count too, but only when the folder so spelled really IS the drive's top
    folder (os.path.samefile: a drive that tells capitals apart keeps its two names apart). The part of the path
    after the drive is handed back as the path spells it. A Mac only; a PC's _under already ignores capitals,
    and its drives are letters."""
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
    """(the row of volumes() a path is on, the path's place on that drive), or (None, None). The longest match
    wins; a path spelled through a link (a Mac's /tmp) is tried as given and then by its real place; a path
    spelled with its accents the other way matches too, and, only when nothing else does, one spelled in other
    capitals (see _under_spelled)."""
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
    """The top of the drive a folder is on, as the computer mounts it (the folder itself when it is one), or None."""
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
    """The own ID of the drive a folder is on (a Mac: the volume UUID; a PC: the volume's number; pretend: the
    row's "id"), or None on the computer's own disk or when it can't be told. Asked of the Mac at most once per
    drive per minute (see _drive_key)."""
    row, _ = _volume_at(path)
    if row is None or row.get("system"):
        return None
    try:
        return _drive_id(row)
    except Exception:  # noqa: BLE001
        return None


def copy_times(src, dst):
    """Give dst the access and modified times of src and NOTHING else: no lock, no hidden mark, no archive mark,
    no permissions (the copy keeps the ordinary permissions of a new file). True when set; False when the drive
    refused (never an error: a time that can't be set is not a failed copy). The same on a Mac and a PC.
    This is what a copy of a photographer's file uses in place of shutil.copystat, which also copied the
    camera's Protect mark onto the copy (so the copy could never be moved)."""
    try:
        st = os.stat(src)
        os.utime(dst, ns=(st.st_atime_ns, st.st_mtime_ns))
        return True
    except (OSError, ValueError, OverflowError):
        return False


_UF_IMMUTABLE = 0x00000002       # a Mac: Finder's "Locked" (what a FAT card's read-only mark shows up as)
_FILE_ATTRIBUTE_READONLY = 0x1   # a PC


def locked_mark(path):
    """Does this file carry the camera's Protect mark? A Mac: the "Locked" flag. A PC: the read-only attribute.
    False when it can't be told. Looks only; changes nothing."""
    try:
        st = os.lstat(path)
        if WINDOWS:  # unproven on a real PC
            return bool(getattr(st, "st_file_attributes", 0) & _FILE_ATTRIBUTE_READONLY)
        return bool(getattr(st, "st_flags", 0) & _UF_IMMUTABLE)
    except OSError:
        return False


def clear_lock_mark(path):
    """Take the Protect mark off ONE OF THE ASSISTANT'S OWN COPIES so it can be moved or renamed. True when it
    had the mark and it is gone now. Never called on the memory card or on a file the Assistant did not make."""
    if not locked_mark(path):
        return False
    try:
        if WINDOWS:  # unproven on a real PC: clearing the read-only attribute is chmod with the write bit
            import stat as _stat
            os.chmod(path, _stat.S_IREAD | _stat.S_IWRITE)
        else:
            os.chflags(path, os.lstat(path).st_flags & ~_UF_IMMUTABLE)
    except (OSError, AttributeError):
        return False
    return not locked_mark(path)


def flush_drive(path):
    """Ask the drive that holds `path` to put everything it has been handed onto the disk itself, and wait for it.
    `path` is a folder or a file of the Assistant's own on that drive (a backup's records folder). Nothing is
    written by this. True when a flush was done. It prints nothing: the caller prints one line first, since on a
    slow drive it can take a while.
    A Mac: that one volume is synced in full (sync_volume_np: every file's data, then the drive's own cache);
    if the Mac refuses that, the full flush (F_FULLFSYNC) on `path`; a drive that refuses the full flush gets
    the ordinary one (os.fsync) instead, never an error.
    A PC: the ordinary flush, and only when `path` is a file (Windows flushes through a file opened for
    writing). unproven on a real PC."""
    p = str(path)
    if MAC:
        try:
            import ctypes
            import ctypes.util
            libc = ctypes.CDLL(ctypes.util.find_library("c"), use_errno=True)
            libc.sync_volume_np.argtypes = [ctypes.c_char_p, ctypes.c_int]
            if libc.sync_volume_np(os.fsencode(p), 0x01 | 0x02) == 0:      # SYNC_VOLUME_FULLSYNC | SYNC_VOLUME_WAIT
                return True
        except Exception:  # noqa: BLE001  (an older macOS without it: the next way)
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
    """For an open file: ask the computer not to answer reads of it from its own memory, so a read-back really
    comes from the drive (a Mac: F_NOCACHE). True when set. A PC: False (not built)."""
    if not MAC:
        return False
    try:
        import fcntl
        fcntl.fcntl(f.fileno(), fcntl.F_NOCACHE, 1)
        return True
    except (OSError, ImportError, AttributeError, ValueError):
        return False


FAT_FILE_LIMIT = 4 * 1024 ** 3 - 1     # the biggest single file a FAT32 drive can hold
_DISK_FACTS = {}


def _disk_facts(path):
    """A Mac: {"format", "device"} for the drive `path` is on, from diskutil, remembered per drive for a minute.
    {} when the Mac did not answer."""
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
    """The biggest single file the drive at `path` can hold, in bytes, or None when there is no limit worth
    saying. FAT32 (and older FAT) gives 4 GB less one byte. A Mac asks diskutil once per drive; a PC reads the
    format volumes() already has; a pretend row uses "format"."""
    try:
        row, _ = _volume_at(path)
        fmt = row.get("format") if row else None
        if fmt is None and MAC and _pretend_volumes() is None:
            fmt = _disk_facts(path).get("format")
        return FAT_FILE_LIMIT if _is_fat(fmt) else None
    except Exception:  # noqa: BLE001
        return None


def read_only(path):
    """Is the drive at `path` one the computer can only read (a drive formatted for Windows on a Mac, one that
    came back read-only after a bad eject)? True, False, or None when it can't be told. Writes nothing. A
    pretend row uses "read_only". The one place that may ask the Mac this (tools/check_pc.py)."""
    try:
        if _pretend_volumes() is not None:
            row, _ = _volume_at(path)
            if row is not None and row.get("read_only") is not None:
                return bool(row["read_only"])
        if WINDOWS:  # unproven on a real PC
            import ctypes
            root = os.path.splitdrive(os.path.abspath(str(path)))[0] + "\\"
            flags = ctypes.c_ulong(0)
            k = ctypes.windll.kernel32
            old = k.SetErrorMode(1)
            try:
                ok = k.GetVolumeInformationW(ctypes.c_wchar_p(root), None, 0, None, None, ctypes.byref(flags), None, 0)
            finally:
                k.SetErrorMode(old)
            return bool(flags.value & 0x00080000) if ok else None      # FILE_READ_ONLY_VOLUME
        st = os.statvfs(str(path))  # pc-ok: a PC returned above
        return bool(st.f_flag & getattr(os, "ST_RDONLY", 1))
    except Exception:  # noqa: BLE001
        return None


def same_device(a, b):
    """Are two folders on ONE physical device (the same drive, or two partitions of it)? True, False, or None
    when the computer can't say (a PC: always None for now). A Mac asks diskutil for each volume's whole disk.
    Pretend rows use "device"."""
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
    except Exception:  # noqa: BLE001
        return None


def name_key(name):
    """One spelling of a name, for comparing a folder listing with a record: accents joined (NFC), so "é" typed as
    one letter and "é" as the drive spells it (e + an accent, on a Mac OS Extended drive) compare equal. For
    comparing only; never used to rename."""
    import unicodedata
    return unicodedata.normalize("NFC", str(name))


def listing(folder):
    """The exact names in a folder, as the drive lists them (a set), or None when it can't be listed."""
    try:
        return set(os.listdir(str(folder)))
    except OSError:
        return None


def same_entry(a, b, names=None):
    """Do two spellings name ONE entry in their folder? a and b are two paths (or names) in the same folder.
    It asks the drive, never the spelling alone: True when only one of the two spellings is listed (a drive
    that ignores capitals, or one accent spelled two ways), or both resolve to the same listed name; False when
    both are listed as separate files, when the two names are not spellings of one name at all, or when the
    folder can't be listed. `names` is a listing(folder) the caller already has: a rename of 4,000 files lists
    each folder ONCE per run and passes it in, never once per file."""
    na, nb = os.path.basename(str(a).rstrip("/\\")), os.path.basename(str(b).rstrip("/\\"))
    if names is None:
        names = listing(os.path.dirname(str(a).rstrip("/\\")) or ".")
    if names is None:
        return False

    def fold(n):
        return name_key(n).casefold()

    def listed(n):                       # the listed name this spelling is: exactly, or with its accents joined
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
        return True                      # only one of the two spellings is listed: the other names no other file
    return len([x for x in names if fold(x) == fold(na)]) == 1


def own_disk_full(folder, need=50 * 1024 * 1024):
    """Plain words when the disk `folder` is on has less than `need` bytes free; None when there is room (or it
    can't be asked). When `folder` does not exist yet (a first-timer), the nearest folder above it that does is
    asked. For the tests only: STUDIO_OWN_DISK_FREE_FOR_TESTS=<bytes> is taken as what is free."""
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


OWN_DISK_FULL = f"Your {COMPUTER}'s own disk is full. Free some space, then try again."      # ours, a draft

# The raw photo kinds the Assistant's lists lacked (drive safety, T3). EVERY list of photo kinds adds this tuple and
# nothing of its own, so they can never disagree; if a later step chokes on one, it comes out here, in one place.
MORE_RAW = (".3fr", ".fff", ".iiq", ".x3f", ".erf", ".mef", ".mos", ".mrw", ".kdc", ".dcr", ".srf", ".sr2", ".rwl",
            ".gpr", ".nrw", ".hif")
MORE_VIDEO = ()        # no video kind is added in this round


# ---------------------------------------------------------------- a file that is only in the cloud
#
# Many phone originals live only in iCloud: the Mac keeps a placeholder (the file is listed with its real size,
# and its bytes come down the first time something reads it), or, on older systems, a small ".<name>.icloud"
# stub beside where the file would be. Reading a placeholder makes the Mac download it, so nothing of ours may
# read one by accident: cloud_only() is asked first. On a PC, OneDrive and iCloud for Windows mark a placeholder
# with a file attribute; that is detected and nothing more (unproven on a real PC).
# The tests' switch: STUDIO_CLOUD_FOR_TESTS names a JSON file {"cloud": [paths], "offline": bool, "percent":
# {path: n}}; a fetch asked for is written beside it as "<that file>.asked" (one path a line).

_SF_DATALESS = 0x40000000               # macOS: "this file's bytes are not on this computer"
_RECALL = 0x00400000 | 0x00040000       # Windows: FILE_ATTRIBUTE_RECALL_ON_DATA_ACCESS, _RECALL_ON_OPEN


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
    """The ".<name>.icloud" stub a Mac may keep in place of a file that is only in iCloud, or None."""
    p = Path(str(path))
    try:
        stub = p.with_name("." + p.name + ".icloud")
        return stub if stub.is_file() else None
    except OSError:
        return None


def cloud_only(path):
    """Is this file only a placeholder here, its bytes in iCloud (or OneDrive)? Never reads the file."""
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
    """How much of a file being fetched is here, 0 to 100, or None when the computer does not say. Today only
    the tests' switch says: a Mac gives no number through anything this script may ask with nothing installed."""
    pretend = _cloud_pretend()
    if pretend is not None:
        n = (pretend.get("percent") or {}).get(str(path))
        return int(n) if isinstance(n, (int, float)) and 0 <= n <= 100 else None
    return None


def online():
    """Can this computer reach the internet right now? True, False, or None when it cannot say. A Mac is asked
    for what it already knows (scutil reads its own network state; nothing is sent anywhere). unproven offline."""
    pretend = _cloud_pretend()
    if pretend is not None:
        return not pretend.get("offline")
    if not MAC:
        return None
    try:
        import subprocess
        r = subprocess.run(["/usr/sbin/scutil", "-r", "icloud.com"], capture_output=True, encoding="utf-8",  # pc-ok: the Mac branch
                           errors="replace", timeout=5)
        out = (r.stdout or "").strip().lower()
        if not out:
            return None
        return "reachable" in out and "not reachable" not in out
    except Exception:  # noqa: BLE001
        return None


def cloud_fetch(path):
    """Ask the computer to bring a cloud-only file down, in the background; returns at once. True when it was
    asked. A Mac: its own `brctl download` (part of macOS). Never reads the file itself. A PC: not built (False).
    unproven on a real iCloud placeholder."""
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
        r = subprocess.run([str(tool), "download", str(target)], capture_output=True, timeout=20)  # pc-ok: the Mac branch
        return r.returncode == 0
    except Exception:  # noqa: BLE001
        return False


# ---------------------------------------------------------------- a quick look, for a new computer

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
    """By hand only (the hand test of the Trash helper): one file or folder, from the folder it sits in."""
    utf8_output()
    path = os.path.abspath(path)
    ok, words = trash(path, os.path.dirname(path))
    print(f"In {TRASH_WORD} now. To get it back, {TRASH_BACK}." if ok else f"Not moved: {words}")
    return 0 if ok else 1


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "trash":
        sys.exit(main_trash(sys.argv[2]))
    main()
