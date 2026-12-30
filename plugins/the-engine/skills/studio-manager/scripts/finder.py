#!/usr/bin/env python3
"""The Assistant, by Horizon Found."""
import subprocess
import sys
import time
import this_computer
this_computer.utf8_output()

BEHIND_WORDS = ", behind this window. Click {app} in {bar} to see it."


def behind_words():
    return BEHIND_WORDS.format(app=this_computer.FILES_APP, bar=this_computer.APP_BAR)


_ACTIVATE = [
    "on run argv",
    "set f to POSIX file (item 1 of argv) as alias",
    'tell application "Finder"',
    "set w to missing value",
    "try",
    "set w to first Finder window whose target is f",
    "end try",
    "if w is missing value then set w to make new Finder window to f",
    "activate",
    "try",
    "if collapsed of w then set collapsed of w to false",
    "set index of w to 1",
    "end try",
    "end tell",
    'tell application "System Events" to set frontmost of process "Finder" to true',
    "end run",
]


def finder_in_front():
    try:
        r = subprocess.run(["osascript", "-e", 'tell application "System Events" to get name of first process whose frontmost is true'],
                           capture_output=True, encoding="utf-8", errors="replace", timeout=10)
        return r.stdout.strip() == "Finder"
    except (OSError, subprocess.TimeoutExpired):
        return True


def open_folder(path):
    path = str(path)
    if this_computer.no_windows():
        return True, ""
    if sys.platform == "darwin":
        cmd = ["osascript"]
        for line in _ACTIVATE:
            cmd += ["-e", line]
        try:
            r = subprocess.run(cmd + [path], capture_output=True, encoding="utf-8", errors="replace", timeout=15)
            if r.returncode == 0:
                for _ in range(2):
                    if finder_in_front():
                        return True, ""
                    time.sleep(0.4)
                    subprocess.run(["osascript", "-e", 'tell application "Finder" to activate'], capture_output=True, timeout=15)
                return True, "" if finder_in_front() else "behind"
        except (OSError, subprocess.TimeoutExpired):
            pass
        try:
            r = subprocess.run(["open", path], capture_output=True, encoding="utf-8", errors="replace", timeout=15)
            return r.returncode == 0, (r.stderr or "").strip()
        except (OSError, subprocess.TimeoutExpired) as e:
            return False, str(e)
    if sys.platform == "win32":
        import os
        path = os.path.normpath(path)
        if not os.path.isdir(path):
            return False, "that folder is not there"
        try:
            os.startfile(path)
            return True, ""
        except OSError as e:
            return False, str(e)
    try:
        subprocess.run(["xdg-open", path], check=False, timeout=15)
        return True, ""
    except (OSError, subprocess.TimeoutExpired) as e:
        return False, str(e)


def open_file(path):
    path = str(path)
    if this_computer.no_windows():
        return True, ""
    if sys.platform == "win32":
        import os
        path = os.path.normpath(path)
        if not os.path.isfile(path):
            return False, "that file is not there"
        try:
            os.startfile(path)
            return True, ""
        except OSError as e:
            return False, str(e)
    cmd = ["open", path] if sys.platform == "darwin" else ["xdg-open", path]
    try:
        r = subprocess.run(cmd, capture_output=True, encoding="utf-8", errors="replace", timeout=15)
        return r.returncode == 0, (r.stderr or "").strip()
    except (OSError, subprocess.TimeoutExpired) as e:
        return False, str(e)


if __name__ == "__main__":
    ok, why = open_folder(sys.argv[1])
    print(("opened, behind the app in front" if why == "behind" else "opened") if ok else f"could not open: {why}")
    sys.exit(0 if ok else 1)
